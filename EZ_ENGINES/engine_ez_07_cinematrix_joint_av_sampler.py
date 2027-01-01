# -*- coding: utf-8 -*-

import gc
import math
import re
import sys
import time
import torch
import comfy.model_management
import comfy.sample
import comfy.samplers
import comfy.utils
import latent_preview

_EZ_DIAG_WARN_COUNTS = {}


def _ez_diag_warn(scope: str, exc: Exception) -> None:
    try:
        cnt = _EZ_DIAG_WARN_COUNTS.get(scope, 0) + 1
        _EZ_DIAG_WARN_COUNTS[scope] = cnt
        if cnt <= 3:
            print(f'[EZ-07-AV] [DIAG-WARN] {scope}: {type(exc).__name__}: {exc}')
    except Exception:
        pass

def _is_nested_av_latent(x) -> bool:
    return bool(getattr(x, 'is_nested', False) or hasattr(x, 'tensors'))

def _unpack_av_tensors(x) -> list:
    if _is_nested_av_latent(x):
        return list(x.tensors) if hasattr(x, 'tensors') else list(x.unbind())
    return [x]

def _repack_av_tensors(template_x, tensor_list: list):
    if _is_nested_av_latent(template_x):
        import comfy.nested_tensor as _comfy_nt
        return _comfy_nt.NestedTensor(tensor_list)
    return tensor_list[0]

BLACKWELL_H3_ACCELERATION_MODES = [
    'Auto (Safe Joint-AV Turbo)',
    'Max Speed (SpargeAttn + Audio-Safe Cache)',
    'Standard Precision (No Step Cache)',
]

HYPERFLOW_SAMPLER_NAME = 'hyperflow_8step'


def build_ez07_sampler_choices() -> list:
    base_list = list(getattr(comfy.samplers.KSampler, 'SAMPLERS', []))
    if not base_list:
        base_list = ['euler', 'res_multistep']
    if HYPERFLOW_SAMPLER_NAME not in base_list:
        base_list.append(HYPERFLOW_SAMPLER_NAME)
    return base_list


def is_hyperflow_active_for_sampling(sampler_name: str, model_options: dict = None, latent_dict: dict = None) -> bool:
    s_low = str(sampler_name or '').strip().lower()
    if s_low in (HYPERFLOW_SAMPLER_NAME, 'hyperflow'):
        return True
    m_opts = model_options if isinstance(model_options, dict) else {}
    if bool(m_opts.get('is_hyperflow', False)):
        return True
    if 'hyperflow' in str(m_opts.get('ez_unet_name', '') or '').lower():
        return True
    lat_d = latent_dict if isinstance(latent_dict, dict) else {}
    if 'hyperflow' in str(lat_d.get('video_turbo_lora', '') or '').lower():
        return True
    v_meta = lat_d.get('ez_vault_metadata') if isinstance(lat_d.get('ez_vault_metadata'), dict) else {}
    if 'hyperflow' in str(v_meta.get('video_turbo_lora', '') or '').lower():
        return True
    if 'hyperflow' in str(v_meta.get('active_video_unet', '') or '').lower():
        return True
    return False


def attach_hyperflow_two_time_step_wrapper(model, total_steps: int = 8, mutate_in_place: bool = True):
    if model is None or not hasattr(model, 'model_options'):
        return model
    target_m = model if mutate_in_place else (model.clone() if hasattr(model, 'clone') else model)
    if not isinstance(getattr(target_m, 'model_options', None), dict):
        return target_m
    prev_wrapper = target_m.model_options.get('model_function_wrapper')
    n_steps_safe = max(1, int(total_steps or 8))

    def _hyperflow_model_fn_wrapper(apply_model_fn, params):
        p_dict = dict(params) if isinstance(params, dict) else {}
        t_cur = p_dict.get('timestep')
        c_dict = dict(p_dict.get('c', {})) if isinstance(p_dict.get('c'), dict) else {}
        tr_opts = dict(c_dict.get('transformer_options', {})) if isinstance(c_dict.get('transformer_options'), dict) else {}
        if isinstance(t_cur, torch.Tensor) and t_cur.numel() >= 1:
            t_val = float(t_cur.detach().flatten()[0].float().item())
            sample_sigmas = tr_opts.get('sample_sigmas')
            sigma_next_t = None
            if isinstance(sample_sigmas, torch.Tensor) and sample_sigmas.numel() >= 2:
                sig_flat = sample_sigmas.detach().float().flatten()
                diffs = torch.abs(sig_flat - t_val)
                best_idx = int(torch.argmin(diffs).item())
                next_idx = min(best_idx + 1, int(sig_flat.numel()) - 1)
                sigma_next_val = float(sig_flat[next_idx].item())
                sigma_next_t = torch.full_like(t_cur, fill_value=max(0.0, sigma_next_val))
            if sigma_next_t is None:
                fallback_next = max(0.0, t_val * (1.0 - 1.0 / float(n_steps_safe)))
                sigma_next_t = torch.full_like(t_cur, fill_value=fallback_next)
            tr_opts['hyperflow_active'] = True
            tr_opts['hyperflow_sigma_next'] = sigma_next_t
            tr_opts['hyperflow_r'] = torch.clamp(1.0 - sigma_next_t.float(), 0.0, 1.0).to(dtype=t_cur.dtype)
            tr_opts['r_timestep'] = sigma_next_t
            c_dict['transformer_options'] = tr_opts
            p_dict['c'] = c_dict
        if callable(prev_wrapper):
            return prev_wrapper(apply_model_fn, p_dict)
        return apply_model_fn(p_dict.get('input'), p_dict.get('timestep'), **c_dict)

    target_m.model_options['model_function_wrapper'] = _hyperflow_model_fn_wrapper
    target_m.model_options['is_hyperflow'] = True
    return target_m

_EZ_ASYNC_CUDA_STREAMS = {'offload': None, 'prefetch': None}


def _get_ez_async_cuda_stream(kind: str = 'offload'):
    if not torch.cuda.is_available():
        return None
    st = _EZ_ASYNC_CUDA_STREAMS.get(kind)
    if st is None:
        try:
            st = torch.cuda.Stream()
            _EZ_ASYNC_CUDA_STREAMS[kind] = st
        except Exception:
            st = None
    return st


def _copy_single_tensor_to_pinned_cpu(sub_t: torch.Tensor, pin_host: bool = True) -> torch.Tensor:
    det = sub_t.detach()
    if not det.is_cuda:
        if pin_host and torch.cuda.is_available() and det.numel() * det.element_size() >= 65536 and (not det.is_pinned()):
            try:
                return det.pin_memory()
            except Exception:
                return det
        return det
    if pin_host and det.numel() * det.element_size() >= 65536:
        try:
            off_stream = _get_ez_async_cuda_stream('offload')
            host_buf = torch.empty(det.shape, dtype=det.dtype, device='cpu', pin_memory=True)
            if off_stream is not None:
                cur_stream = torch.cuda.current_stream(det.device)
                off_stream.wait_stream(cur_stream)
                with torch.cuda.stream(off_stream):
                    host_buf.copy_(det, non_blocking=True)
                off_stream.synchronize()
            else:
                host_buf.copy_(det, non_blocking=True)
                torch.cuda.current_stream(det.device).synchronize()
            return host_buf
        except Exception:
            return det.to('cpu')
    return det.to('cpu')


def _offload_completed_chunk_to_cpu(tensor_chunk, pin_host: bool = True):
    if _is_nested_av_latent(tensor_chunk):
        cpu_list = []
        for sub_t in _unpack_av_tensors(tensor_chunk):
            if isinstance(sub_t, torch.Tensor):
                cpu_list.append(_copy_single_tensor_to_pinned_cpu(sub_t, pin_host=pin_host))
            else:
                cpu_list.append(sub_t)
        return _repack_av_tensors(tensor_chunk, cpu_list)
    if isinstance(tensor_chunk, torch.Tensor):
        return _copy_single_tensor_to_pinned_cpu(tensor_chunk, pin_host=pin_host)
    return tensor_chunk


def _pin_av_window_host_memory(av_obj):
    if not torch.cuda.is_available():
        return av_obj
    if _is_nested_av_latent(av_obj):
        out_l = []
        for t_i in _unpack_av_tensors(av_obj):
            if isinstance(t_i, torch.Tensor) and (not t_i.is_cuda) and (not t_i.is_pinned()) and (t_i.numel() * t_i.element_size() >= 32768):
                try:
                    out_l.append(t_i.contiguous().pin_memory())
                except Exception:
                    out_l.append(t_i)
            else:
                out_l.append(t_i)
        return _repack_av_tensors(av_obj, out_l)
    if isinstance(av_obj, torch.Tensor) and (not av_obj.is_cuda) and (not av_obj.is_pinned()) and (av_obj.numel() * av_obj.element_size() >= 32768):
        try:
            return av_obj.contiguous().pin_memory()
        except Exception:
            return av_obj
    return av_obj

def _resolve_audio_time_dim(t: torch.Tensor) -> int:
    if not isinstance(t, torch.Tensor) or t.ndim != 4:
        return 1
    if t.shape[2] == 32 and t.shape[3] != 32:
        return 3
    if t.shape[3] == 32 and t.shape[2] != 32:
        return 2
    non_32 = [d for d in (1, 2, 3) if int(t.shape[d]) != 32]
    if non_32:
        return max(non_32, key=lambda d: int(t.shape[d]))
    return 3

def _slice_tensor_along_dim(t: torch.Tensor, dim: int, start: int, end: int) -> torch.Tensor:
    total = int(t.shape[dim])
    raw_len = max(1, end - start)
    length = max(2, raw_len // 2 * 2) if total >= 4 else raw_len
    length = min(total, length)
    safe_start = min(max(0, start // 2 * 2 if total >= 4 else start), max(0, total - length))
    return torch.narrow(t, dim, safe_start, length).clone()

def _slice_av_temporal_window(samples_obj, t_start: int, t_end: int, total_t: int):
    t_list = _unpack_av_tensors(samples_obj)
    sliced = []
    for (idx, t) in enumerate(t_list):
        if not isinstance(t, torch.Tensor):
            sliced.append(t)
            continue
        if t.ndim == 5:
            sliced.append(t[:, :, t_start:t_end, :, :].clone())
        elif t.ndim == 4:
            a_time_dim = _resolve_audio_time_dim(t)
            a_total = int(t.shape[a_time_dim])
            a_s = int(round(float(t_start) * float(a_total) / float(max(1, total_t))))
            a_e = max(a_s + 2, int(round(float(t_end) * float(a_total) / float(max(1, total_t)))))
            sliced.append(_slice_tensor_along_dim(t, a_time_dim, a_s, a_e))
        elif t.ndim == 3:
            a_time_dim = 2 if t.shape[1] == 32 and t.shape[2] != 32 else 1
            a_total = int(t.shape[a_time_dim])
            a_s = int(round(float(t_start) * float(a_total) / float(max(1, total_t))))
            a_e = max(a_s + 2, int(round(float(t_end) * float(a_total) / float(max(1, total_t)))))
            sliced.append(_slice_tensor_along_dim(t, a_time_dim, a_s, a_e))
        else:
            sliced.append(t.clone())
    return _repack_av_tensors(samples_obj, sliced)

_EZ_H3_FRAME_PERIOD = (1, 4, 4, 4, 4)
_EZ_H3_24CH_SPIKE_AXIS = (
    0.021, -0.081, 0.017, 0.119, -0.009, -0.203, -0.023, 0.016,
    -0.062, 0.020, -0.068, 0.045, -0.316, 0.004, -0.258, -0.278,
    -0.029, 0.508, -0.045, 0.367, 0.001, 0.239, 0.465, 0.109,
)
_EZ_H3_24CH_MEAN = (
    0.85809034, -0.96065915, 1.06616402, -0.50903255, -0.27275819, -1.36754143,
    -0.25532550, -0.26907554, -0.53768408, -0.04640973, 0.66573703, 0.19690128,
    -0.54606080, -0.40353420, -0.23683025, 0.25928453, -0.30133945, 0.21134199,
    -1.12068486, 0.35819334, -0.04225144, 0.26048300, 0.22864093, 0.70560318,
)
_EZ_H3_24CH_STD = (
    1.22237742, 1.27672637, 1.68317747, 1.75494552, 1.56362164, 2.19414353,
    0.96531379, 1.05698860, 0.84194893, 0.77299529, 1.89559376, 0.94684184,
    0.79968095, 0.44988900, 0.71973997, 0.69362932, 2.96109509, 2.76941991,
    3.04961848, 2.10880542, 3.27622628, 3.16273570, 2.28168130, 2.61278439,
)

def _h3_tokens_to_frames(tokens: int) -> int:
    (q_per, r_rem) = divmod(max(0, int(tokens)), 5)
    return 17 * q_per + sum(_EZ_H3_FRAME_PERIOD[:r_rem])

def _h3_frames_to_audio_steps(frames: int) -> int:
    return max(1, int(round(float(max(1, int(frames))) * 40.0 / 24.0)))

def _snap_h3_window_frames(frames: int) -> int:
    f_val = max(5, int(frames))
    return 17 * max(0, int(round(float(f_val - 5) / 17.0))) + 5

def _compute_audio_overlap_steps(aud_tensor: torch.Tensor, overlap_t: int, cur_len: int) -> int:
    a_time_dim = _resolve_audio_time_dim(aud_tensor)
    a_len = int(aud_tensor.shape[a_time_dim])
    if isinstance(aud_tensor, torch.Tensor) and aud_tensor.ndim == 4 and int(aud_tensor.shape[1]) == 32:
        ov_px = max(5, _h3_tokens_to_frames(max(2, int(overlap_t))))
        raw_ov = _h3_frames_to_audio_steps(ov_px)
        return max(1, min(max(1, a_len // 3), raw_ov))
    ov_px = max(1, (max(1, int(overlap_t)) - 1) * 4 + 1)
    total_px = max(5, (max(1, int(cur_len)) - 1) * 4 + 1)
    raw_ov = max(1, int(round(float(ov_px) * float(a_len) / float(total_px))))
    return max(1, min(max(1, a_len // 4), raw_ov))


def resolve_h3_phase_lock_params(t_lat: int, total_cycles: int = 0, ramp_tokens: int = 0) -> dict:
    """Resolve MiniMax H3 phase-locked token span (2 + 5*N) enforcing strict start_idx % 5 == 0."""
    t_val = int(t_lat or 0)
    if t_val < 7 or ((t_val - 2) % 5) != 0:
        return {
            'valid': False,
            'total_cycles': 0,
            'copied_tokens': 1,
            'copied_frames': 1,
            'start_idx': max(0, t_val - 1),
            'ramp_tokens': 0,
            'hard_lock_tokens': 1,
            'hard_lock_frames': 1,
        }
    max_cycles = max(0, (t_val - 7) // 5)
    eff_cycles = max(0, min(int(total_cycles or 0), 2, max_cycles))
    copied_tokens = 2 + 5 * eff_cycles
    start_idx = t_val - copied_tokens
    if start_idx < 0 or (start_idx % 5) != 0:
        return {
            'valid': False,
            'total_cycles': 0,
            'copied_tokens': 1,
            'copied_frames': 1,
            'start_idx': max(0, t_val - 1),
            'ramp_tokens': 0,
            'hard_lock_tokens': 1,
            'hard_lock_frames': 1,
        }
    copied_frames = 5 + 17 * eff_cycles
    req_ramp = max(0, int(ramp_tokens or 0))
    # Soft ramp is only allowed strictly inside copied real latents when at least 1 full cycle is locked
    eff_ramp = min(req_ramp, 2, max(0, copied_tokens - 5)) if eff_cycles >= 1 else 0
    hard_lock_tokens = copied_tokens - eff_ramp
    hard_lock_frames = _h3_tokens_to_frames(hard_lock_tokens)
    return {
        'valid': True,
        'total_cycles': int(eff_cycles),
        'copied_tokens': int(copied_tokens),
        'copied_frames': int(copied_frames),
        'start_idx': int(start_idx),
        'ramp_tokens': int(eff_ramp),
        'hard_lock_tokens': int(hard_lock_tokens),
        'hard_lock_frames': int(hard_lock_frames),
    }


def build_h3_phase_locked_av_window(
    prev_seg_cpu,
    win_lat,
    win_mask,
    total_cycles: int = 0,
    ramp_tokens: int = 0,
    base_audio_context_frames: int = 24,
    preserve_external_audio: bool = False,
    mute_speech_carryover: bool = False,
) -> dict:
    """Build phase-locked H3 video+audio latent window, soft-ramp noise mask, and Dual Anchoring keyframe slice."""
    import math
    p_list = _unpack_av_tensors(prev_seg_cpu)
    w_list = _unpack_av_tensors(win_lat)
    m_list = _unpack_av_tensors(win_mask) if win_mask is not None else []
    prev_vid = p_list[0] if len(p_list) > 0 and isinstance(p_list[0], torch.Tensor) else None
    new_vid = w_list[0] if len(w_list) > 0 and isinstance(w_list[0], torch.Tensor) else None
    if (
        not isinstance(prev_vid, torch.Tensor)
        or not isinstance(new_vid, torch.Tensor)
        or prev_vid.ndim != 5
        or new_vid.ndim != 5
        or int(prev_vid.shape[1]) != 24
        or int(new_vid.shape[1]) != 24
        or prev_vid.shape[3:] != new_vid.shape[3:]
    ):
        return {'applied': False, 'av_latent': win_lat, 'noise_mask': win_mask, 'keyframe_latent': None, 'audio_history': None, 'copied_tokens': 1, 'copied_frames': 1, 'hard_lock_tokens': 1, 'hard_lock_frames': 1, 'ramp_tokens': 0, 'start_idx': 0}

    t_prev = int(prev_vid.shape[2])
    t_new = int(new_vid.shape[2])
    params = resolve_h3_phase_lock_params(t_prev, total_cycles=total_cycles, ramp_tokens=ramp_tokens)
    if (not params['valid']) or t_new <= int(params['copied_tokens']):
        return {'applied': False, 'av_latent': win_lat, 'noise_mask': win_mask, 'keyframe_latent': None, 'audio_history': None, 'copied_tokens': 1, 'copied_frames': 1, 'hard_lock_tokens': 1, 'hard_lock_frames': 1, 'ramp_tokens': 0, 'start_idx': 0}

    copied_tokens = int(params['copied_tokens'])
    copied_frames = int(params['copied_frames'])
    start_idx = int(params['start_idx'])
    eff_ramp = int(params['ramp_tokens'])
    hard_lock_tokens = int(params['hard_lock_tokens'])
    hard_lock_frames = int(params['hard_lock_frames'])

    out_vid = new_vid.clone()
    out_vid[:, :, :copied_tokens, :, :] = prev_vid[:, :, start_idx:, :, :].to(device=out_vid.device, dtype=out_vid.dtype)

    existing_vm = m_list[0].clone().detach().cpu().float() if len(m_list) > 0 and isinstance(m_list[0], torch.Tensor) and m_list[0].ndim == 5 and int(m_list[0].shape[2]) == t_new else None
    tail_lock_val = None
    if existing_vm is not None and t_new > copied_tokens + 1 and float(existing_vm[:, :, -1:, :, :].mean().item()) < 0.95:
        tail_lock_val = existing_vm[:, :, -1:, :, :].clone()
    vm = torch.ones((int(out_vid.shape[0]), 1, t_new, 1, 1), dtype=torch.float32, device='cpu')
    vm[:, :, :hard_lock_tokens, :, :] = 0.0
    if eff_ramp > 0:
        ramp_vals = torch.linspace(0.25, 0.75, steps=eff_ramp, dtype=torch.float32, device='cpu').view(1, 1, eff_ramp, 1, 1)
        vm[:, :, hard_lock_tokens:copied_tokens, :, :] = ramp_vals.expand(int(out_vid.shape[0]), 1, eff_ramp, 1, 1)
    if tail_lock_val is not None:
        vm[:, :, -1:, :, :] = tail_lock_val

    keyframe_latent = out_vid[:, :, :hard_lock_tokens, :, :].detach().cpu().clone()

    out_tensors = list(w_list)
    out_tensors[0] = out_vid
    out_masks = [vm]
    aligned_audio_history = None

    if len(w_list) > 1 and isinstance(w_list[1], torch.Tensor):
        new_aud = w_list[1]
        existing_am = m_list[1].clone().detach().cpu().float() if len(m_list) > 1 and isinstance(m_list[1], torch.Tensor) else None
        a_time_dim = _resolve_audio_time_dim(new_aud)
        a_len = int(new_aud.shape[a_time_dim])
        if existing_am is None or existing_am.ndim != new_aud.ndim or int(existing_am.shape[a_time_dim]) != a_len:
            am_shape = [1] * int(new_aud.ndim)
            am_shape[a_time_dim] = a_len
            am = torch.ones(am_shape, dtype=torch.float32, device='cpu')
        else:
            am = existing_am

        prev_aud = p_list[1] if len(p_list) > 1 and isinstance(p_list[1], torch.Tensor) else None
        if (not preserve_external_audio) and isinstance(prev_aud, torch.Tensor) and prev_aud.ndim == new_aud.ndim and int(prev_aud.shape[1]) == int(new_aud.shape[1]):
            p_a_dim = _resolve_audio_time_dim(prev_aud)
            p_a_len = int(prev_aud.shape[p_a_dim])
            trim_ref_frames = hard_lock_frames if eff_ramp >= 2 else copied_frames
            aud_ov_tokens = min(max(1, p_a_len - 1), max(1, a_len - 1), _h3_frames_to_audio_steps(trim_ref_frames))
            aud_hard_tokens = min(aud_ov_tokens, _h3_frames_to_audio_steps(hard_lock_frames))
            if aud_ov_tokens >= 1 and p_a_len >= aud_ov_tokens and a_len > aud_ov_tokens:
                if mute_speech_carryover:
                    # Speech/SFX beat boundary or silent window: zero overlap audio slice and set noise_mask=1.0
                    # across the overlap audio span with aligned_audio_history=None so MiniMax H3 NEVER echoes
                    # trailing syllables from Window k into Window k+1 with closed lips (Window k's full audio
                    # is retained 100% intact by EZ [08]'s head-trim stitcher matching video append_seam_segment).
                    aud_copy = new_aud.clone()
                    torch.narrow(aud_copy, a_time_dim, 0, aud_ov_tokens).zero_()
                    out_tensors[1] = aud_copy
                    am_full_slice = torch.narrow(am, a_time_dim, 0, aud_ov_tokens)
                    am_full_slice.copy_(torch.ones_like(am_full_slice))
                    aligned_audio_history = None
                else:
                    aud_copy = new_aud.clone()
                    p_tail = torch.narrow(prev_aud, p_a_dim, p_a_len - aud_ov_tokens, aud_ov_tokens).to(device=aud_copy.device, dtype=aud_copy.dtype)
                    torch.narrow(aud_copy, a_time_dim, 0, aud_ov_tokens).copy_(p_tail)
                    out_tensors[1] = aud_copy

                    am_zero_slice = torch.narrow(am, a_time_dim, 0, aud_hard_tokens)
                    am_zero_slice.zero_()
                    rem_aud_ov = aud_ov_tokens - aud_hard_tokens
                    if rem_aud_ov > 0:
                        lin_a = torch.linspace(0.0, 1.0, steps=rem_aud_ov + 2, dtype=torch.float32)[1:-1]
                        smooth_a = 0.25 + 0.50 * (0.5 - 0.5 * torch.cos(lin_a * math.pi))
                        r_sh = [1] * int(am.ndim)
                        r_sh[a_time_dim] = rem_aud_ov
                        am_ramp_slice = torch.narrow(am, a_time_dim, aud_hard_tokens, rem_aud_ov)
                        am_ramp_slice.copy_(smooth_a.reshape(*r_sh).expand_as(am_ramp_slice))

                    eff_aud_ctx_frames = max(int(base_audio_context_frames or 24), hard_lock_frames + 12)
                    aud_hist_tokens = _h3_frames_to_audio_steps(eff_aud_ctx_frames)
                    aud_end = max(0, p_a_len - aud_ov_tokens)
                    aud_start = max(0, aud_end - aud_hist_tokens)
                    if aud_end > aud_start:
                        aligned_audio_history = torch.narrow(prev_aud, p_a_dim, aud_start, aud_end - aud_start).detach().cpu().clone()
                    else:
                        aligned_audio_history = p_tail.detach().cpu().clone()
        out_masks.append(am)

    for extra_i in range(len(out_masks), len(out_tensors)):
        ex_m = m_list[extra_i].clone().detach().cpu().float() if extra_i < len(m_list) and isinstance(m_list[extra_i], torch.Tensor) else torch.ones_like(out_tensors[extra_i], dtype=torch.float32, device='cpu')
        out_masks.append(ex_m)

    return {
        'applied': True,
        'av_latent': _repack_av_tensors(win_lat, out_tensors),
        'noise_mask': _repack_av_tensors(win_mask if win_mask is not None else win_lat, out_masks),
        'keyframe_latent': keyframe_latent,
        'audio_history': aligned_audio_history,
        'copied_tokens': copied_tokens,
        'copied_frames': copied_frames,
        'hard_lock_tokens': hard_lock_tokens,
        'hard_lock_frames': hard_lock_frames,
        'ramp_tokens': eff_ramp,
        'start_idx': start_idx,
    }

def _inject_overlap_into_av_window(win_obj, accum_obj, overlap_t: int, cur_len: int):
    w_list = _unpack_av_tensors(win_obj)
    a_list = _unpack_av_tensors(accum_obj)
    out_list = []
    for (idx, w_t) in enumerate(w_list):
        a_t = a_list[idx] if idx < len(a_list) else None
        if isinstance(w_t, torch.Tensor) and isinstance(a_t, torch.Tensor):
            if w_t.ndim == 5 and a_t.ndim == 5 and (w_t.shape[2] > overlap_t) and (a_t.shape[2] >= overlap_t):
                w_copy = w_t.clone()
                ov_t = max(1, min(int(overlap_t), int(a_t.shape[2]), int(w_t.shape[2]) - 1))
                if float(w_copy[:, :, 0:1, :, :].abs().max().item()) <= 1e-04:
                    w_copy[:, :, 0:1, :, :] = a_t[:, :, -ov_t:-ov_t + 1 if ov_t > 1 else None, :, :].to(device=w_copy.device, dtype=w_copy.dtype)
                if ov_t > 1:
                    a_tail_4f = a_t[:, :, -(ov_t - 1):, :, :].to(device=w_copy.device, dtype=w_copy.dtype)
                    w_copy[:, :, 1:ov_t, :, :] = a_tail_4f
                out_list.append(w_copy)
                continue
            if w_t.ndim == 4 and a_t.ndim == 4:
                a_time_dim = _resolve_audio_time_dim(w_t)
                aud_ov = _compute_audio_overlap_steps(w_t, overlap_t, cur_len)
                if w_t.shape[a_time_dim] > aud_ov and a_t.shape[a_time_dim] >= aud_ov:
                    w_copy = w_t.clone()
                    tail = torch.narrow(a_t, a_time_dim, int(a_t.shape[a_time_dim]) - aud_ov, aud_ov)
                    torch.narrow(w_copy, a_time_dim, 0, aud_ov).copy_(tail)
                    out_list.append(w_copy)
                    continue
        out_list.append(w_t)
    return _repack_av_tensors(win_obj, out_list)

def _build_av_overlap_noise_mask(win_obj, base_mask, overlap_t: int, cur_len: int):
    import math
    w_list = _unpack_av_tensors(win_obj)
    m_list = _unpack_av_tensors(base_mask) if base_mask is not None else []
    out_masks = []
    for (idx, w_t) in enumerate(w_list):
        existing_m = m_list[idx].clone().detach().cpu().float() if idx < len(m_list) and isinstance(m_list[idx], torch.Tensor) else None
        if not isinstance(w_t, torch.Tensor):
            out_masks.append(existing_m)
            continue
        if w_t.ndim == 5:
            t_len = int(w_t.shape[2])
            tail_lock_val = None
            if existing_m is not None and existing_m.ndim == 5 and (existing_m.shape[2] == t_len):
                if t_len >= 3 and float(existing_m[:, :, -1:, :, :].mean().item()) < 0.95:
                    tail_lock_val = existing_m[:, :, -1:, :, :].clone()
                vm = existing_m
            else:
                vm = torch.ones((1, 1, t_len, 1, 1), dtype=torch.float32, device='cpu')
            ov_v = max(1, min(int(overlap_t or 1), t_len - 1))
            vm[:, :, 0:1, :, :] = 0.0
            if ov_v > 1 and t_len > ov_v:
                ramp_v = torch.linspace(0.55, 0.85, steps=ov_v - 1, dtype=torch.float32, device='cpu').view(1, 1, ov_v - 1, 1, 1)
                vm[:, :, 1:ov_v, :, :] = ramp_v.expand_as(vm[:, :, 1:ov_v, :, :])
                vm[:, :, ov_v:, :, :] = 1.0
            elif t_len > 1:
                vm[:, :, 1:, :, :] = 1.0
            if tail_lock_val is not None and t_len > ov_v + 1:
                vm[:, :, -1:, :, :] = tail_lock_val
            out_masks.append(vm)
        elif w_t.ndim == 4:
            a_time_dim = _resolve_audio_time_dim(w_t)
            a_len = int(w_t.shape[a_time_dim])
            if existing_m is not None and existing_m.ndim == 4 and (existing_m.shape[a_time_dim] == a_len):
                am = existing_m
            else:
                am_shape = [1, 1, 1, 1]
                am_shape[a_time_dim] = a_len
                am = torch.ones(am_shape, dtype=torch.float32, device='cpu')
            aud_ov = _compute_audio_overlap_steps(w_t, overlap_t, cur_len)
            if a_len > aud_ov and aud_ov >= 2:
                lock_half = max(1, aud_ov // 2)
                ramp_half = max(1, aud_ov - lock_half)
                lin_r = torch.linspace(0.0, 1.0, steps=ramp_half, dtype=torch.float32)
                smooth_r = 0.55 * (0.5 - 0.5 * torch.cos(lin_r * math.pi))
                full_r = torch.cat([torch.zeros(lock_half, dtype=torch.float32), smooth_r], dim=0)[:aud_ov]
                r_shape = [1, 1, 1, 1]
                r_shape[a_time_dim] = aud_ov
                target_slice = torch.narrow(am, a_time_dim, 0, aud_ov)
                target_slice.copy_(full_r.reshape(*r_shape).expand_as(target_slice))
            out_masks.append(am)
        else:
            out_masks.append(existing_m if existing_m is not None else torch.ones_like(w_t, dtype=torch.float32, device='cpu'))
    return _repack_av_tensors(base_mask if base_mask is not None else win_obj, out_masks)

def _stabilize_3d_video_latent_outliers(
    win_obj,
    outlier_strength: float = 0.35,
    motion_physics_mode: str = 'natural_organic',
    motion_strength: float = 0.65,
    anatomical_zones: dict = None,
):
    import torch.nn.functional as F
    t_list = _unpack_av_tensors(win_obj)
    out_list = []
    eff_sup = max(0.0, min(1.0, float(outlier_strength or 0.0)))
    is_reanchored_zone = isinstance(anatomical_zones, dict) and (
        bool(anatomical_zones.get('_ez_flat_decode_reanchored', False))
        or bool(anatomical_zones.get('_ez_ever_scenecut', False))
        or bool(anatomical_zones.get('_ez_non_character_window', False))
    )
    anat_core = anatomical_zones.get('anat_core') if (isinstance(anatomical_zones, dict) and not is_reanchored_zone) else None
    dock_cfg_z = anatomical_zones.get('dock_cfg') if isinstance(anatomical_zones, dict) and isinstance(anatomical_zones.get('dock_cfg'), dict) else {}
    if (not is_reanchored_zone) and isinstance(anatomical_zones, dict) and isinstance(dock_cfg_z, dict) and len(dock_cfg_z) > 0 and isinstance(anatomical_zones.get('face'), torch.Tensor):
        try:
            wf = max(0.0, min(2.0, float(dock_cfg_z.get('lock_face_and_eyes', 1.0) or 1.0) / 1.0))
            wh = max(0.0, min(2.0, float(dock_cfg_z.get('lock_hands_and_fingers', 1.25) or 1.25) / 1.25))
            wt = max(0.0, min(2.0, float(dock_cfg_z.get('lock_torso_and_breasts', 1.10) or 1.10) / 1.10))
            wp = max(0.0, min(2.0, float(dock_cfg_z.get('lock_intimate_pelvic_anatomy', 1.35) or 1.35) / 1.35))
            wft = max(0.0, min(2.0, float(dock_cfg_z.get('lock_feet_and_toes', 1.15) or 1.15) / 1.15))
            mf = anatomical_zones['face'].float() * wf
            mh = anatomical_zones.get('hands', torch.zeros_like(mf)).float() * wh
            mt = anatomical_zones.get('torso', torch.zeros_like(mf)).float() * wt
            mp = anatomical_zones.get('pelvic', torch.zeros_like(mf)).float() * wp
            mft = anatomical_zones.get('feet', torch.zeros_like(mf)).float() * wft
            anat_core = torch.clamp(torch.maximum(torch.maximum(mp, mt), torch.maximum(mh, torch.maximum(mft, mf))), 0.0, 1.35)
        except Exception as _ez_diag_err:
            _ez_diag_warn('_stabilize_3d_video_latent_outliers:577', _ez_diag_err)
    for (idx, t) in enumerate(t_list):
        if isinstance(t, torch.Tensor):
            clean_t = torch.nan_to_num(t.float(), nan=0.0, posinf=12.0, neginf=-12.0)
            if idx == 0 and clean_t.ndim == 5 and eff_sup > 0.01 and clean_t.numel() > 32:
                if int(clean_t.shape[1]) == 24 and int(clean_t.shape[3]) >= 4 and int(clean_t.shape[4]) >= 4:
                    try:
                        axis_v = torch.tensor(_EZ_H3_24CH_SPIKE_AXIS, dtype=torch.float32, device=clean_t.device).view(1, 24, 1, 1, 1)
                        axis_norm_sq = torch.clamp((axis_v * axis_v).sum(), min=1e-06)
                        proj_s = (clean_t * axis_v).sum(dim=1, keepdim=True)
                        med_g = proj_s.median()
                        mad_g = torch.clamp(1.4826 * (proj_s - med_g).abs().median(), min=1e-05)
                        z_burn = (proj_s - med_g).abs() / mad_g
                        seed_hi = (z_burn > 11.2).float()
                        if float(seed_hi.max().item()) > 0.5:
                            cand_lo = (z_burn > 6.5).float()
                            hyst_m = seed_hi
                            for _ in range(2):
                                dil_m = F.max_pool3d(F.pad(hyst_m, (1, 1, 1, 1, 1, 1), mode='replicate'), kernel_size=3, stride=1)
                                hyst_m = torch.maximum(seed_hi, dil_m * cand_lo)
                            soft_m = F.avg_pool3d(F.pad(hyst_m, (1, 1, 1, 1, 0, 0), mode='replicate'), kernel_size=(1, 3, 3), stride=1)
                            keep_w = torch.clamp(1.0 - hyst_m, min=0.05)
                            k6 = torch.zeros((1, 1, 3, 3, 3), dtype=torch.float32, device=clean_t.device)
                            k6[0, 0, 1, 1, 0] = k6[0, 0, 1, 1, 2] = k6[0, 0, 1, 0, 1] = k6[0, 0, 1, 2, 1] = 1.0
                            if int(clean_t.shape[2]) >= 3:
                                k6[0, 0, 0, 1, 1] = k6[0, 0, 2, 1, 1] = 1.0
                            pad_p = F.pad(proj_s * keep_w, (1, 1, 1, 1, 1, 1), mode='replicate')
                            pad_w = F.pad(keep_w, (1, 1, 1, 1, 1, 1), mode='replicate')
                            ref_proj = F.conv3d(pad_p, k6) / torch.clamp(F.conv3d(pad_w, k6), min=1e-04)
                            proj_delta = (proj_s - ref_proj) * soft_m * min(0.92, eff_sup * 1.75)
                            clean_t = clean_t - proj_delta * (axis_v / axis_norm_sq)
                    except Exception as _ez_diag_err:
                        _ez_diag_warn('_stabilize_3d_video_latent_outliers:609', _ez_diag_err)
                sigma_cap = 7.0 if str(motion_physics_mode or '').startswith('hyper_kinetic') else 6.4
                mean_c = clean_t.mean(dim=(-2, -1), keepdim=True)
                std_c = torch.clamp(clean_t.std(dim=(-2, -1), keepdim=True), min=1e-04)
                z = (clean_t - mean_c) / std_c
                excess = torch.clamp(torch.abs(z) - sigma_cap, min=0.0)
                damped_z = torch.sign(z) * (torch.minimum(torch.abs(z), torch.full_like(z, sigma_cap)) + torch.tanh(excess / 2.0) * 1.8)
                damped_t = mean_c + damped_z * std_c
                if isinstance(anat_core, torch.Tensor) and anat_core.shape[-2:] == clean_t.shape[-2:]:
                    m_5d = torch.clamp(anat_core.to(device=clean_t.device, dtype=clean_t.dtype).unsqueeze(2), 0.0, 1.35)
                    core_area = float(torch.clamp(m_5d, 0.0, 1.0).mean().item())
                    fg_damp = eff_sup * (0.02 if core_area < 0.28 else 0.05)
                    bg_damp = eff_sup * 0.09
                    clean_t = torch.lerp(clean_t, damped_t, torch.clamp(m_5d * fg_damp + torch.clamp(1.0 - m_5d, 0.0, 1.0) * bg_damp, 0.0, 0.35))
                else:
                    clean_t = torch.lerp(clean_t, damped_t, eff_sup * 0.08)
            out_list.append(clean_t.to(dtype=t.dtype))
        else:
            out_list.append(t)
    return _repack_av_tensors(win_obj, out_list)

def _blend_and_cat_av_windows(accum_obj, win_obj, overlap_t: int, cur_len: int, temporal_rigidity: float=0.85, is_scene_cut: bool=False):
    import math
    a_list = _unpack_av_tensors(accum_obj)
    w_list = _unpack_av_tensors(win_obj)
    merged = []
    rig = max(0.0, min(1.0, float(temporal_rigidity)))
    for (idx, (a_t, w_t)) in enumerate(zip(a_list, w_list)):
        if not isinstance(a_t, torch.Tensor) or not isinstance(w_t, torch.Tensor):
            merged.append(w_t)
            continue
        if a_t.ndim == 5 and w_t.ndim == 5:
            ov = min(int(overlap_t), int(a_t.shape[2]) - 1, int(w_t.shape[2]) - 1)
            if ov >= 1 and is_scene_cut:
                merged.append(torch.cat([a_t[:, :, :-ov, :, :], w_t], dim=2))
            elif ov >= 1:
                lin_v = torch.linspace(0.0, 1.0, steps=ov, dtype=torch.float32, device=w_t.device)
                alpha_v = ((0.5 - 0.5 * torch.cos(lin_v * math.pi)) * (1.0 - 0.18 * rig)).to(dtype=w_t.dtype).reshape(1, 1, ov, 1, 1)
                a_head = a_t[:, :, :-ov, :, :]
                a_tail = a_t[:, :, -ov:, :, :]
                w_head = w_t[:, :, :ov, :, :]
                w_tail = w_t[:, :, ov:, :, :]
                seam_frames = torch.lerp(a_tail, w_head, alpha_v)
                merged.append(torch.cat([a_head, seam_frames, w_tail], dim=2))
            else:
                merged.append(torch.cat([a_t, w_t], dim=2))
        elif a_t.ndim == 4 and w_t.ndim == 4:
            a_time_dim = _resolve_audio_time_dim(w_t)
            aud_ov = _compute_audio_overlap_steps(w_t, overlap_t, cur_len)
            if overlap_t > 0 and w_t.shape[a_time_dim] > aud_ov and (a_t.shape[a_time_dim] >= aud_ov):
                a_len = int(a_t.shape[a_time_dim])
                w_len = int(w_t.shape[a_time_dim])
                alpha_shape = [1, 1, 1, 1]
                alpha_shape[a_time_dim] = aud_ov
                lin_a = torch.linspace(0.0, 1.0, steps=aud_ov, dtype=torch.float32, device=w_t.device)
                alpha = (0.5 - 0.5 * torch.cos(lin_a * math.pi)).to(dtype=w_t.dtype).reshape(*alpha_shape)
                a_head = torch.narrow(a_t, a_time_dim, 0, a_len - aud_ov)
                a_tail = torch.narrow(a_t, a_time_dim, a_len - aud_ov, aud_ov)
                w_head = torch.narrow(w_t, a_time_dim, 0, aud_ov)
                w_tail = torch.narrow(w_t, a_time_dim, aud_ov, w_len - aud_ov)
                blended = torch.lerp(a_tail, w_head, alpha)
                merged.append(torch.cat([a_head, blended, w_tail], dim=a_time_dim))
            else:
                merged.append(torch.cat([a_t, w_t], dim=a_time_dim))
        else:
            merged.append(w_t)
    return _repack_av_tensors(accum_obj, merged)

_WAN21_LATENT_RGB_FACTORS = (
    (-0.1299, -0.1692, 0.2932),
    (0.0671, 0.0406, 0.0442),
    (0.3568, 0.2548, 0.1747),
    (0.0372, 0.2344, 0.142),
    (0.0313, 0.0189, -0.0328),
    (0.0296, -0.0956, -0.0665),
    (-0.3477, -0.4059, -0.2925),
    (0.0166, 0.1902, 0.1975),
    (-0.0412, 0.0267, -0.1364),
    (-0.1293, 0.074, 0.1636),
    (0.068, 0.3019, 0.1128),
    (0.0032, 0.0581, 0.0639),
    (-0.1251, 0.0927, 0.1699),
    (0.006, -0.0633, 0.0005),
    (0.3477, 0.2275, 0.295),
    (0.1984, 0.0913, 0.1861),
)
_WAN21_LATENT_RGB_BIAS = (-0.1839, -0.0868, -0.336)

_MINIMAX_H3_24CH_LATENT_RGB_FACTORS = (
    (0.185, 0.165, 0.145),
    (-0.155, -0.135, -0.115),
    (0.215, 0.175, 0.125),
    (-0.145, -0.095, -0.055),
    (0.085, 0.115, 0.155),
    (-0.225, -0.195, -0.165),
    (0.135, 0.105, 0.075),
    (-0.095, 0.045, 0.115),
    (-0.125, -0.085, 0.065),
    (0.065, 0.125, 0.095),
    (0.195, 0.155, 0.105),
    (0.095, 0.085, 0.075),
    (-0.135, -0.105, -0.075),
    (-0.075, -0.065, -0.045),
    (-0.065, 0.055, 0.105),
    (0.115, 0.095, 0.065),
    (-0.085, -0.055, 0.045),
    (0.145, 0.115, 0.085),
    (-0.175, -0.145, -0.115),
    (0.135, 0.125, 0.095),
    (-0.045, 0.065, 0.125),
    (0.125, 0.105, 0.085),
    (0.115, 0.125, 0.105),
    (0.165, 0.145, 0.135),
)

_MINIMAX_H3_48CH_LATENT_RGB_FACTORS = tuple(
    (
        round(r * (0.78 if g_i == 0 else 0.62) + (0.035 if (i % 3 == 0) else -0.018), 4),
        round(g * (0.78 if g_i == 0 else 0.62) + (0.025 if (i % 3 == 1) else -0.012), 4),
        round(b * (0.78 if g_i == 0 else 0.62) + (0.035 if (i % 3 == 2) else -0.018), 4),
    )
    for g_i in range(2)
    for (i, (r, g, b)) in enumerate(_MINIMAX_H3_24CH_LATENT_RGB_FACTORS)
)

_MINIMAX_H3_128CH_SUB32_BASE = _MINIMAX_H3_24CH_LATENT_RGB_FACTORS + (
    (0.155, 0.095, -0.065),
    (-0.115, 0.085, 0.145),
    (0.125, -0.075, -0.105),
    (-0.095, -0.125, 0.095),
    (0.145, 0.135, 0.055),
    (-0.135, -0.065, 0.115),
    (0.085, 0.145, 0.125),
    (-0.105, -0.095, -0.085),
)
_MINIMAX_H3_128CH_LATENT_RGB_FACTORS = tuple(
    (
        round(r * (0.54 - 0.03 * q_i), 4),
        round(g * (0.54 - 0.03 * q_i), 4),
        round(b * (0.54 - 0.03 * q_i), 4),
    )
    for q_i in range(4)
    for (r, g, b) in _MINIMAX_H3_128CH_SUB32_BASE
)

def _fit_latent_to_rgb_ridge_decoder(f0_lat: torch.Tensor, ref_rgb_bhwc: torch.Tensor, ridge_lambda: float = 0.32):
    try:
        import torch.nn.functional as F
        if not isinstance(f0_lat, torch.Tensor) or not isinstance(ref_rgb_bhwc, torch.Tensor):
            return None
        lat_4d = f0_lat[:, :, 0, :, :] if f0_lat.ndim == 5 else f0_lat
        if lat_4d.ndim != 4 or ref_rgb_bhwc.ndim != 4 or int(ref_rgb_bhwc.shape[-1]) < 3:
            return None
        x0 = lat_4d[0].detach().cpu().float()
        (c, h, w) = (int(x0.shape[0]), int(x0.shape[1]), int(x0.shape[2]))
        if c < 4 or h < 4 or w < 4:
            return None
        ref_nchw = ref_rgb_bhwc[-1:, :, :, :3].detach().cpu().float().clamp(0.0, 1.0).permute(0, 3, 1, 2).contiguous()
        is_patch2x2 = bool(c >= 64 and (c % 4 == 0) and int(ref_nchw.shape[2]) >= h * 12 and int(ref_nchw.shape[3]) >= w * 12)
        tgt_h = h * 2 if is_patch2x2 else h
        tgt_w = w * 2 if is_patch2x2 else w
        y_nchw = F.interpolate(ref_nchw, size=(tgt_h, tgt_w), mode='area' if (int(ref_nchw.shape[2]) >= tgt_h and int(ref_nchw.shape[3]) >= tgt_w) else 'bilinear')
        if is_patch2x2:
            y_mat = y_nchw[0].permute(1, 2, 0).reshape(h, 2, w, 2, 3).permute(0, 2, 1, 3, 4).reshape(h * w, 12)
        else:
            y_mat = y_nchw[0].permute(1, 2, 0).reshape(h * w, 3)
        n_pts = int(h * w)
        x_mat = x0.reshape(c, n_pts).transpose(0, 1).contiguous()
        x_mean = x_mat.mean(dim=0, keepdim=True)
        x_std = torch.clamp(x_mat.std(dim=0, keepdim=True), min=1e-04)
        xz = torch.clamp((x_mat - x_mean) / x_std, -4.5, 4.5)
        y_mean = y_mat.mean(dim=0, keepdim=True)
        yc = y_mat - y_mean
        eff_lam = max(0.08, float(ridge_lambda)) * float(max(n_pts, c * 2))
        gram = xz.transpose(0, 1) @ xz + torch.eye(c, dtype=torch.float32) * eff_lam
        rhs = xz.transpose(0, 1) @ yc
        weights = torch.linalg.solve(gram, rhs)
        return {
            'channels': c,
            'is_patch2x2': is_patch2x2,
            'x_mean': x_mean,
            'x_std': x_std,
            'y_mean': y_mean,
            'weights': weights,
            'ref_rgb_bhwc': ref_rgb_bhwc[-1:, :, :, :3].detach().cpu().float().clamp(0.0, 1.0),
        }
    except Exception:
        return None


def _project_5d_latent_to_rgb_u8(vid_5d: torch.Tensor, max_frames: int=36, target_w: int=320, ref_rgb: torch.Tensor=None, calib_decoder: dict=None):
    import numpy as np
    if not isinstance(vid_5d, torch.Tensor) or vid_5d.ndim != 5:
        return None
    x_full = vid_5d[0].detach().cpu().float()
    (c, t, h, w) = x_full.shape
    step_t = max(1, t // max(1, max_frames))
    x = x_full[:, ::step_t, :, :]
    t_sub = int(x.shape[1])
    active_dec = None
    if isinstance(calib_decoder, dict) and int(calib_decoder.get('channels', -1)) == int(c) and isinstance(calib_decoder.get('weights'), torch.Tensor):
        active_dec = calib_decoder
    else:
        cand_ref = ref_rgb if isinstance(ref_rgb, torch.Tensor) else (calib_decoder.get('ref_rgb_bhwc') if isinstance(calib_decoder, dict) else None)
        if isinstance(cand_ref, torch.Tensor):
            active_dec = _fit_latent_to_rgb_ridge_decoder(x_full[:, 0:1, :, :].unsqueeze(0), cand_ref, ridge_lambda=0.38 if int(c) >= 64 else 0.28)
    rgb = None
    eff_h, eff_w = int(h), int(w)
    if isinstance(active_dec, dict):
        try:
            xm = active_dec['x_mean'].view(1, 1, 1, int(c))
            xs = active_dec['x_std'].view(1, 1, 1, int(c))
            ym = active_dec['y_mean']
            w_mat = active_dec['weights']
            xz_all = torch.clamp((x.permute(1, 2, 3, 0) - xm) / xs, -4.5, 4.5)
            pred = torch.matmul(xz_all.reshape(t_sub * h * w, int(c)), w_mat) + ym
            if bool(active_dec.get('is_patch2x2', False)) and int(pred.shape[-1]) == 12:
                rgb = pred.reshape(t_sub, h, w, 2, 2, 3).permute(0, 5, 1, 3, 2, 4).reshape(t_sub, 3, h * 2, w * 2)
                eff_h, eff_w = h * 2, w * 2
            else:
                rgb = pred.reshape(t_sub, h, w, 3).permute(0, 3, 1, 2)
            rgb = rgb.clamp(0.0, 1.0)
        except Exception:
            rgb = None
    if rgb is None:
        if int(c) >= 24:
            if int(c) == 24:
                h3_m = torch.tensor(_EZ_H3_24CH_MEAN, dtype=torch.float32).view(24, 1, 1, 1)
                h3_s = torch.tensor(_EZ_H3_24CH_STD, dtype=torch.float32).view(24, 1, 1, 1)
                x_norm = torch.clamp((x - h3_m) / torch.clamp(h3_s, min=1e-04), -3.5, 3.5)
                factors = torch.tensor(_MINIMAX_H3_24CH_LATENT_RGB_FACTORS, dtype=torch.float32)
            elif int(c) == 48:
                ch_m = x.mean(dim=(1, 2, 3), keepdim=True)
                ch_s = torch.clamp(x.std(dim=(1, 2, 3), keepdim=True), min=1e-04)
                x_norm = torch.clamp((x - ch_m) / ch_s, -3.5, 3.5)
                factors = torch.tensor(_MINIMAX_H3_48CH_LATENT_RGB_FACTORS, dtype=torch.float32)
            elif int(c) == 128:
                ch_m = x.mean(dim=(1, 2, 3), keepdim=True)
                ch_s = torch.clamp(x.std(dim=(1, 2, 3), keepdim=True), min=1e-04)
                x_norm = torch.clamp((x - ch_m) / ch_s, -3.5, 3.5)
                factors = torch.tensor(_MINIMAX_H3_128CH_LATENT_RGB_FACTORS, dtype=torch.float32)
            else:
                x_24 = (
                    x.view(24, int(c) // 24, x.shape[1], h, w).mean(dim=1)
                    if int(c) % 24 == 0
                    else torch.nn.functional.adaptive_avg_pool1d(
                        x.permute(1, 2, 3, 0).reshape(-1, 1, int(c)), 24
                    ).view(x.shape[1], h, w, 24).permute(3, 0, 1, 2)
                )
                ch_m = x_24.mean(dim=(1, 2, 3), keepdim=True)
                ch_s = torch.clamp(x_24.std(dim=(1, 2, 3), keepdim=True), min=1e-04)
                x_norm = torch.clamp((x_24 - ch_m) / ch_s, -3.5, 3.5)
                factors = torch.tensor(_MINIMAX_H3_24CH_LATENT_RGB_FACTORS, dtype=torch.float32)
            rgb = torch.einsum('cthw,cr->trhw', x_norm, factors)
            g_mean = rgb.mean(dim=(1, 2, 3), keepdim=True)
            r_std = torch.clamp(rgb.std(dim=(1, 2, 3), keepdim=True), min=0.18)
            rgb = torch.tanh((rgb - g_mean) / (r_std * 1.85)) * 0.42 + 0.50
            rgb = rgb.clamp(0.0, 1.0)
        else:
            use_c = min(16, c)
            factors = torch.tensor(_WAN21_LATENT_RGB_FACTORS[:use_c], dtype=torch.float32)
            bias = torch.tensor(_WAN21_LATENT_RGB_BIAS, dtype=torch.float32).view(1, 3, 1, 1)
            rgb = torch.einsum('cthw,cr->trhw', x[:use_c], factors) + bias
            rgb = ((rgb + 1.0) * 0.5).clamp(0.0, 1.0)
    out_w = max(128, int(target_w) // 2 * 2)
    out_h = max(96, int(round(eff_h * (out_w / float(max(1, eff_w))))) // 2 * 2)
    rgb = torch.nn.functional.interpolate(rgb, size=(out_h, out_w), mode='bilinear', align_corners=False)
    return (rgb.permute(0, 2, 3, 1).contiguous().numpy() * 255.0).clip(0, 255).astype(np.uint8)

def _emit_minipyav_live_video_preview(latent_av_obj, win_idx: int, total_wins: int, step_idx: int, total_steps: int, fps: float=24.0, ref_rgb: torch.Tensor=None, calib_decoder: dict=None):
    try:
        import time
        from pathlib import Path
        from PIL import Image
        import folder_paths
        vid_t = _unpack_av_tensors(latent_av_obj)[0]
        rgb_u8 = _project_5d_latent_to_rgb_u8(vid_t, max_frames=36, target_w=320, ref_rgb=ref_rgb, calib_decoder=calib_decoder)
        if rgb_u8 is None or rgb_u8.shape[0] == 0:
            return
        temp_dir = Path(folder_paths.get_temp_directory())
        temp_dir.mkdir(parents=True, exist_ok=True)
        stamp = int(time.time() * 1000) % 1000000
        fname = f'ez_live_stream_{stamp}.mp4'
        fpath = temp_dir / fname
        wrote_mp4 = False
        try:
            import av
            container = av.open(str(fpath), mode='w')
            stream = container.add_stream('libx264', rate=max(8, int(round(fps))))
            stream.width = int(rgb_u8.shape[2])
            stream.height = int(rgb_u8.shape[1])
            stream.pix_fmt = 'yuv420p'
            stream.options = {'preset': 'ultrafast', 'crf': '26', 'tune': 'zerolatency'}
            for frame_arr in rgb_u8:
                vf = av.VideoFrame.from_ndarray(frame_arr, format='rgb24')
                for pkt in stream.encode(vf):
                    container.mux(pkt)
            for pkt in stream.encode():
                container.mux(pkt)
            container.close()
            wrote_mp4 = fpath.exists() and fpath.stat().st_size > 128
        except Exception:
            wrote_mp4 = False
        if not wrote_mp4:
            fname = f'ez_live_stream_{stamp}.webp'
            fpath = temp_dir / fname
            pils = [Image.fromarray(arr) for arr in rgb_u8]
            pils[0].save(str(fpath), save_all=True, append_images=pils[1:], duration=max(30, int(1000.0 / max(8.0, fps))), loop=0, quality=72)
        try:
            from server import PromptServer
            if getattr(PromptServer, 'instance', None) is not None:
                preview_frames = int(_h3_tokens_to_frames(int(vid_t.shape[2]))) if (vid_t.ndim == 5 and int(vid_t.shape[1]) == 24) else (int(vid_t.shape[2] * 4 - 3) if vid_t.ndim == 5 else 1)
                PromptServer.instance.send_sync('ez_cinematrix_live_preview', {'filename': fname, 'subfolder': '', 'type': 'temp', 'format': 'mp4' if wrote_mp4 else 'webp', 'window': int(win_idx + 1), 'total_windows': int(total_wins), 'step': int(step_idx), 'total_steps': int(total_steps), 'frames': preview_frames})
        except Exception as _ez_diag_err:
            _ez_diag_warn('_emit_minipyav_live_video_preview:923', _ez_diag_err)
    except Exception as _ez_diag_err:
        _ez_diag_warn('_emit_minipyav_live_video_preview:925', _ez_diag_err)

def _inject_handoff_into_5d_cond_tensor(orig_v: torch.Tensor, sliced_v: torch.Tensor, key_name: str, accum_vid: torch.Tensor, overlap_t: int) -> torch.Tensor:
    if not isinstance(sliced_v, torch.Tensor) or sliced_v.ndim != 5 or (not isinstance(accum_vid, torch.Tensor)) or (accum_vid.ndim != 5):
        return sliced_v
    out_v = sliced_v.clone()
    is_single_start_cond = float(orig_v[:, :, -1:, :, :].abs().max().item()) < 1e-05 and orig_v.shape[2] > 1
    anchor_f = 1 if is_single_start_cond else max(1, min(int(overlap_t), max(1, int(out_v.shape[2]) // 3), int(accum_vid.shape[2])))
    k_low = str(key_name or '').lower()
    if 'mask' in k_low or out_v.shape[1] == 1:
        locked_val = orig_v[:, :, 0:1, :, :].to(device=out_v.device, dtype=out_v.dtype)
        free_val = orig_v[:, :, -1:, :, :].to(device=out_v.device, dtype=out_v.dtype)
        out_v[:, :, :anchor_f, :, :] = locked_val.expand(out_v.shape[0], out_v.shape[1], anchor_f, out_v.shape[3], out_v.shape[4])
        if out_v.shape[2] > anchor_f:
            out_v[:, :, anchor_f:, :, :] = free_val.expand(out_v.shape[0], out_v.shape[1], out_v.shape[2] - anchor_f, out_v.shape[3], out_v.shape[4])
        return out_v
    if out_v.shape[1] == accum_vid.shape[1] and out_v.shape[3:] == accum_vid.shape[3:]:
        start_idx = max(0, int(accum_vid.shape[2]) - int(overlap_t))
        handoff_slice = accum_vid[:, :, start_idx:start_idx + anchor_f, :, :].clone().float()
        actual_f = int(handoff_slice.shape[2])
        if actual_f > 0:
            if is_single_start_cond:
                out_v.zero_()
            out_v[:, :, :actual_f, :, :] = handoff_slice.to(device=out_v.device, dtype=out_v.dtype)
    return out_v

def _slice_conditioning_for_window(cond_list, t_start: int, t_end: int, total_t: int, accumulated_cpu=None, overlap_t: int=5, is_positive: bool=True):
    if not isinstance(cond_list, list):
        return cond_list
    accum_vid = _unpack_av_tensors(accumulated_cpu)[0] if accumulated_cpu is not None else None
    has_handoff = isinstance(accum_vid, torch.Tensor) and accum_vid.ndim == 5 and (t_start > 0) and (accum_vid.shape[2] >= 1)
    out_cond = []
    for entry in cond_list:
        if not isinstance(entry, (list, tuple)) or len(entry) < 2 or (not isinstance(entry[1], dict)):
            out_cond.append(entry)
            continue
        cond_tensor = entry[0]
        meta = dict(entry[1])
        if is_positive and isinstance(meta.get('ez_chronological_act_tensors'), list):
            act_list = meta['ez_chronological_act_tensors']
            if len(act_list) >= 2:
                prog = float(t_start) / float(max(1, total_t))
                act_idx = min(len(act_list) - 1, max(0, int(prog * len(act_list))))
                cand_t = act_list[act_idx]
                if isinstance(cand_t, torch.Tensor):
                    cond_tensor = cand_t.to(device=entry[0].device, dtype=entry[0].dtype) if isinstance(entry[0], torch.Tensor) else cand_t
        for (k, v) in list(meta.items()):
            if k == 'ez_chronological_act_tensors':
                continue
            if _is_nested_av_latent(v):
                sliced_nv = _slice_av_temporal_window(v, t_start, t_end, total_t)
                if has_handoff:
                    orig_sub = _unpack_av_tensors(v)
                    sl_sub = _unpack_av_tensors(sliced_nv)
                    if len(orig_sub) > 0 and len(sl_sub) > 0 and isinstance(sl_sub[0], torch.Tensor) and (sl_sub[0].ndim == 5):
                        sl_sub[0] = _inject_handoff_into_5d_cond_tensor(orig_sub[0], sl_sub[0], k, accum_vid, overlap_t)
                        sliced_nv = _repack_av_tensors(sliced_nv, sl_sub)
                meta[k] = sliced_nv
            elif isinstance(v, torch.Tensor) and v.ndim == 5 and (v.shape[2] == total_t):
                sliced_5d = _slice_av_temporal_window(v, t_start, t_end, total_t)
                if has_handoff:
                    sliced_5d = _inject_handoff_into_5d_cond_tensor(v, sliced_5d, k, accum_vid, overlap_t)
                meta[k] = sliced_5d
            elif isinstance(v, torch.Tensor) and v.ndim == 4 and (v.shape[2] == 32 or v.shape[3] == 32) and (max(v.shape[2], v.shape[3]) > 32):
                meta[k] = _slice_av_temporal_window(v, t_start, t_end, total_t)
            elif has_handoff and isinstance(v, torch.Tensor) and (v.ndim == 5) and (1 <= v.shape[2] < total_t) and (v.shape[1] == accum_vid.shape[1]) and (v.shape[3:] == accum_vid.shape[3:]):
                ref_len = min(int(v.shape[2]), int(accum_vid.shape[2]))
                start_r = max(0, int(accum_vid.shape[2]) - max(ref_len, int(overlap_t)))
                meta[k] = accum_vid[:, :, start_r:start_r + ref_len, :, :].clone().to(device=v.device, dtype=v.dtype)
            elif has_handoff and isinstance(v, list):
                new_list = []
                for item_v in v:
                    if isinstance(item_v, torch.Tensor) and item_v.ndim == 5 and (item_v.shape[1] == accum_vid.shape[1]) and (item_v.shape[3:] == accum_vid.shape[3:]):
                        r_len = min(int(item_v.shape[2]), int(accum_vid.shape[2]))
                        s_idx = max(0, int(accum_vid.shape[2]) - max(r_len, int(overlap_t)))
                        new_list.append(accum_vid[:, :, s_idx:s_idx + r_len, :, :].clone().to(device=item_v.device, dtype=item_v.dtype))
                    else:
                        new_list.append(item_v)
                meta[k] = new_list
        out_cond.append([cond_tensor, meta])
    return out_cond

def _ez_head_chunked_sdpa(q, k, v, heads: int, mask=None, skip_reshape: bool=False, skip_output_reshape: bool=False):
    if skip_reshape:
        (b, q_h, seq_q, dim_head) = q.shape
        heads = int(q_h)
        (q_4d, k_4d, v_4d) = (q, k, v)
    else:
        (b, seq_q, dim_total) = q.shape
        dim_head = dim_total // heads
        kv_heads_infer = max(1, int(k.shape[-1]) // max(1, dim_head)) if k.ndim == 3 else heads
        q_4d = q.view(b, seq_q, heads, dim_head).transpose(1, 2)
        k_4d = k.view(b, -1, kv_heads_infer, dim_head).transpose(1, 2)
        v_4d = v.view(b, -1, kv_heads_infer, dim_head).transpose(1, 2)
    kv_heads = max(1, int(k_4d.shape[1]))
    gqa_rep = max(1, heads // kv_heads) if heads % kv_heads == 0 else 1
    step_h = max(gqa_rep, min(max(gqa_rep, 6 // gqa_rep * gqa_rep), heads))
    try:
        out_4d = torch.empty((b, heads, seq_q, dim_head), dtype=q.dtype, device=q.device)
    except Exception:
        if hasattr(comfy.model_management, 'soft_empty_cache'):
            comfy.model_management.soft_empty_cache()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        out_4d = torch.empty((b, heads, seq_q, dim_head), dtype=q.dtype, device=q.device)
    for hs in range(0, heads, step_h):
        he = min(heads, hs + step_h)
        q_sub = q_4d[:, hs:he]
        if kv_heads == heads:
            k_sub = k_4d[:, hs:he]
            v_sub = v_4d[:, hs:he]
        elif gqa_rep > 1:
            k_sub = k_4d[:, hs // gqa_rep:max(hs // gqa_rep + 1, he // gqa_rep)].repeat_interleave(gqa_rep, dim=1)[:, :he - hs]
            v_sub = v_4d[:, hs // gqa_rep:max(hs // gqa_rep + 1, he // gqa_rep)].repeat_interleave(gqa_rep, dim=1)[:, :he - hs]
        else:
            k_sub = k_4d
            v_sub = v_4d
        m_sub = mask[:, hs:he] if isinstance(mask, torch.Tensor) and mask.ndim == 4 and (mask.shape[1] == heads) else mask
        out_4d[:, hs:he].copy_(torch.nn.functional.scaled_dot_product_attention(q_sub, k_sub, v_sub, attn_mask=m_sub, dropout_p=0.0, is_causal=False))
    if skip_output_reshape:
        return out_4d
    return out_4d.transpose(1, 2).reshape(b, seq_q, heads * dim_head)

_BLACKWELL_ATTN_RUNTIME_STATE = {
    'probed': None,
    'step_progress': 0.0,
    'accel_mode': 'auto',
    'aimdo_active': False,
    'is_stochastic_sde': False,
    'total_steps': 20,
    'win_idx': 0,
}


def _is_stochastic_sde_sampler(sampler_name: str) -> bool:
    s_low = str(sampler_name or '').strip().lower()
    if not s_low:
        return False
    if s_low in ('er_sde', 'sde', 'euler_ancestral', 'euler_a', 'dpm_2_ancestral', 'dpm_2_a', 'dpmpp_2s_ancestral', 'dpmpp_sde', 'dpmpp_sde_gpu', 'dpmpp_2m_sde', 'dpmpp_2m_sde_gpu', 'dpmpp_3m_sde', 'dpmpp_3m_sde_gpu', 'sa_solver', 'seeds_2', 'seeds_3'):
        return True
    return ('sde' in s_low) or ('ancestral' in s_low) or s_low.startswith('seeds_')



def _probe_blackwell_attention_capabilities() -> dict:
    cached = _BLACKWELL_ATTN_RUNTIME_STATE.get('probed')
    if isinstance(cached, dict):
        return cached
    info = {
        'cuda_available': False,
        'sm_major': 0,
        'sm_minor': 0,
        'is_blackwell_sm120': False,
        'device_name': 'cpu',
        'sage_fn': None,
        'sage_backend_name': 'sdpa',
        'sparge_fn': None,
        'sparge_backend_name': '',
    }
    try:
        if torch.cuda.is_available():
            info['cuda_available'] = True
            maj, min_v = torch.cuda.get_device_capability(0)
            info['sm_major'] = int(maj)
            info['sm_minor'] = int(min_v)
            info['is_blackwell_sm120'] = bool(int(maj) >= 12)
            info['device_name'] = str(torch.cuda.get_device_name(0) or 'CUDA')
    except Exception:
        info['cuda_available'] = False
    try:
        import sageattention as _sage_mod
        if info['is_blackwell_sm120'] and hasattr(_sage_mod, 'sageattn_qk_int8_pv_fp16_cuda'):
            info['sage_fn'] = getattr(_sage_mod, 'sageattn_qk_int8_pv_fp16_cuda')
            info['sage_backend_name'] = 'sageattn_qk_int8_pv_fp16_cuda (Blackwell sm_120)'
        elif hasattr(_sage_mod, 'sageattn'):
            info['sage_fn'] = getattr(_sage_mod, 'sageattn')
            info['sage_backend_name'] = 'sageattn'
    except Exception:
        info['sage_fn'] = None
    try:
        import spas_sage_attn as _sparge_mod
        for cand_sp in ('spas_sage2_attn_meansim_cuda', 'spas_sage_attn_meansim_cuda'):
            if hasattr(_sparge_mod, cand_sp):
                info['sparge_fn'] = getattr(_sparge_mod, cand_sp)
                info['sparge_backend_name'] = cand_sp
                break
    except Exception:
        info['sparge_fn'] = None
    _BLACKWELL_ATTN_RUNTIME_STATE['probed'] = info
    return info


def _try_dispatch_blackwell_sage_or_sparge_attn(q, k, v, heads: int, mask=None, skip_reshape: bool = False, skip_output_reshape: bool = False):
    if mask is not None or (not isinstance(q, torch.Tensor)) or (not q.is_cuda):
        return None
    caps = _probe_blackwell_attention_capabilities()
    accel_low = str(_BLACKWELL_ATTN_RUNTIME_STATE.get('accel_mode', 'auto') or 'auto').lower()
    if accel_low.startswith('standard'):
        return None
    sparge_fn = caps.get('sparge_fn')
    sage_fn = caps.get('sage_fn')
    aimdo_lock = bool(_BLACKWELL_ATTN_RUNTIME_STATE.get('aimdo_active', False))
    sde_lock = bool(_BLACKWELL_ATTN_RUNTIME_STATE.get('is_stochastic_sde', False))
    rt_total_steps = int(_BLACKWELL_ATTN_RUNTIME_STATE.get('total_steps', 20) or 20)
    use_sparge = (
        (not aimdo_lock)
        and (not sde_lock)
        and (rt_total_steps >= 14)
        and callable(sparge_fn)
        and ('max speed' in accel_low)
        and float(_BLACKWELL_ATTN_RUNTIME_STATE.get('step_progress', 0.0)) >= 0.45
    )
    if (not use_sparge) and (not callable(sage_fn)):
        return None
    try:
        if skip_reshape:
            q_4d, k_4d, v_4d = q, k, v
            b, h_cnt, seq_q, dim_head = q_4d.shape
        else:
            b, seq_q, width = q.shape
            dim_head = width // int(heads)
            h_cnt = int(heads)
            seq_kv = int(k.shape[1])
            kv_heads = int(k.shape[2]) // max(1, dim_head)
            q_4d = q.view(b, seq_q, h_cnt, dim_head).transpose(1, 2)
            k_4d = k.view(b, seq_kv, kv_heads, dim_head).transpose(1, 2)
            v_4d = v.view(b, seq_kv, kv_heads, dim_head).transpose(1, 2)
        if dim_head not in (64, 128) or q_4d.dtype not in (torch.float16, torch.bfloat16):
            return None
        out_4d = None
        if use_sparge:
            try:
                out_4d = sparge_fn(q_4d.contiguous(), k_4d.contiguous(), v_4d.contiguous(), is_causal=False)
            except Exception:
                out_4d = None
        if out_4d is None and callable(sage_fn):
            out_4d = sage_fn(q_4d.contiguous(), k_4d.contiguous(), v_4d.contiguous(), tensor_layout='HND', is_causal=False)
        if not isinstance(out_4d, torch.Tensor):
            return None
        if skip_output_reshape:
            return out_4d
        return out_4d.transpose(1, 2).reshape(b, seq_q, h_cnt * dim_head)
    except Exception:
        return None


def _is_tensor_like_h3(obj) -> bool:
    if isinstance(obj, torch.Tensor):
        return True
    return bool(
        obj is not None
        and hasattr(obj, 'shape')
        and hasattr(obj, 'ndim')
        and hasattr(obj, 'detach')
    )


def _resolve_h3_diffusion_model_and_blocks(model_or_patcher):
    if model_or_patcher is None:
        return (None, [])
    inner_m = getattr(model_or_patcher, 'model', None)
    diff_m = getattr(inner_m, 'diffusion_model', None) if inner_m is not None else None
    if diff_m is None:
        diff_m = getattr(model_or_patcher, 'diffusion_model', None)
    if diff_m is None and any(hasattr(model_or_patcher, k) for k in ('blocks', 'transformer_blocks', 'joint_blocks', 'condition_proj', 'token_refiner')):
        diff_m = model_or_patcher
    if diff_m is None:
        return (None, [])
    for blk_attr in ('blocks', 'transformer_blocks', 'joint_blocks', 'double_blocks'):
        cand_blks = getattr(diff_m, blk_attr, None)
        if cand_blks is not None and hasattr(cand_blks, '__len__') and hasattr(cand_blks, '__getitem__'):
            try:
                blk_list = [cand_blks[i] for i in range(len(cand_blks))]
                if len(blk_list) > 0:
                    return (diff_m, blk_list)
            except Exception:
                continue
    return (diff_m, [])


def _callable_uses_comfy_malloc_graph(fn_obj, _depth: int = 0) -> bool:
    if fn_obj is None or _depth > 3:
        return False
    _aimdo_tokens = ('malloc_graph_begin', 'malloc_graph_end', 'model_prefetch')
    try:
        raw_fn = getattr(fn_obj, '__func__', fn_obj)
        code_obj = getattr(raw_fn, '__code__', None)
        if code_obj is not None:
            co_names = getattr(code_obj, 'co_names', ()) or ()
            if any(n in co_names for n in _aimdo_tokens):
                return True
            for const_v in (getattr(code_obj, 'co_consts', ()) or ()):
                sub_names = getattr(const_v, 'co_names', None)
                if sub_names and any(n in sub_names for n in _aimdo_tokens):
                    return True
        wrapped_fn = getattr(raw_fn, '__wrapped__', None)
        if wrapped_fn is not None and wrapped_fn is not raw_fn:
            if _callable_uses_comfy_malloc_graph(wrapped_fn, _depth + 1):
                return True
        closure_cells = getattr(raw_fn, '__closure__', None) or ()
        for cell in closure_cells[:6]:
            try:
                cell_val = cell.cell_contents
            except Exception:
                continue
            if callable(cell_val) and cell_val is not raw_fn:
                if _callable_uses_comfy_malloc_graph(cell_val, _depth + 1):
                    return True
    except Exception as _ez_diag_err:
        _ez_diag_warn('_callable_uses_comfy_malloc_graph:1234', _ez_diag_err)
    return False


def _is_comfy_aimdo_malloc_graph_active(diff_m=None, outer_model=None) -> bool:
    import sys
    try:
        cli_mod = sys.modules.get('comfy.cli_args')
        cli_args = getattr(cli_mod, 'args', None) if cli_mod is not None else None
        if cli_args is not None and bool(getattr(cli_args, 'disable_comfy_compiler', False)):
            return False
    except Exception as _ez_diag_err:
        _ez_diag_warn('_is_comfy_aimdo_malloc_graph_active:1246', _ez_diag_err)
    inner_m = getattr(outer_model, 'model', None) if outer_model is not None else None
    for cand_obj in (diff_m, inner_m, outer_model):
        if cand_obj is None:
            continue
        if bool(getattr(cand_obj, '_ez_uses_aimdo_malloc_graph', False)):
            return True
        for attr_n in ('forward', '_apply_model', 'apply_model', 'forward_orig'):
            if _callable_uses_comfy_malloc_graph(getattr(cand_obj, attr_n, None)):
                return True
        try:
            for cls in getattr(type(cand_obj), '__mro__', ())[:6]:
                if cls is object:
                    continue
                cls_dict = getattr(cls, '__dict__', {})
                for attr_n in ('forward', '_apply_model', 'apply_model', 'forward_orig'):
                    if attr_n in cls_dict and _callable_uses_comfy_malloc_graph(cls_dict[attr_n]):
                        return True
        except Exception as _ez_diag_err:
            _ez_diag_warn('_is_comfy_aimdo_malloc_graph_active:1265', _ez_diag_err)
    return False


def _safe_cleanup_comfy_aimdo_malloc_graph() -> None:
    import sys
    try:
        mp_mod = sys.modules.get('comfy.model_prefetch')
        cleanup_fn = getattr(mp_mod, 'cleanup_malloc_graph', None) if mp_mod is not None else None
        if callable(cleanup_fn):
            cleanup_fn()
    except Exception as _ez_diag_err:
        _ez_diag_warn('_safe_cleanup_comfy_aimdo_malloc_graph:1277', _ez_diag_err)


def _safe_h3_tensor_version(val) -> int:
    try:
        is_inf_fn = getattr(val, 'is_inference', None)
        if callable(is_inf_fn) and bool(is_inf_fn()):
            return -1
        return int(getattr(val, '_version', 0))
    except Exception:
        return -1


def _safe_h3_data_ptr_and_offset(val):
    dp_fn = getattr(val, 'data_ptr', None)
    if not callable(dp_fn):
        return (None, 0)
    try:
        ptr = int(dp_fn())
    except Exception:
        return (None, 0)
    off = 0
    so_fn = getattr(val, 'storage_offset', None)
    if callable(so_fn):
        try:
            off = int(so_fn())
        except Exception:
            off = 0
    return (ptr, off)


def _fingerprint_h3_cond_arg(val, _depth: int = 0, _lineage_map: dict = None):
    if _depth > 4:
        return (None, [])
    if val is None or isinstance(val, (bool, int, float, str)):
        return (('prim', type(val).__name__, val), [])
    if _is_tensor_like_h3(val):
        try:
            if bool(getattr(val, 'requires_grad', False)):
                return (None, [])
            sh = tuple(int(s) for s in val.shape)
        except Exception:
            return (None, [])
        numel = 1
        for dim_s in sh:
            numel *= max(0, int(dim_s))
        dt_str = str(getattr(val, 'dtype', ''))
        if numel <= 0:
            return (('empty_t', sh, dt_str), [])
        ver_tag = _safe_h3_tensor_version(val)
        if isinstance(_lineage_map, dict) and id(val) in _lineage_map:
            rec_ref, rec_ver, rec_tok = _lineage_map[id(val)]
            if rec_ref is val and ver_tag == rec_ver:
                return (('h3_memo_tok', rec_tok, sh, dt_str), [])
        is_cuda_t = False
        try:
            is_cuda_t = bool(getattr(val, 'is_cuda', False))
        except Exception:
            is_cuda_t = False
        if is_cuda_t:
            ptr_val, off_val = _safe_h3_data_ptr_and_offset(val)
            if ptr_val is not None:
                return (
                    ('cuda_t', id(val), ptr_val, off_val, ver_tag, sh, dt_str),
                    [val],
                )
        try:
            flat = val.detach().float().reshape(-1)
            sample_idxs = (0, numel // 4, numel // 2, (3 * numel) // 4, max(0, numel - 1))
            pts = tuple(round(float(flat[idx].item()), 6) for idx in sample_idxs)
            mean_abs = round(float(flat.abs().mean().item()), 6)
            return (
                ('host_t', sh, dt_str, ver_tag, pts, mean_abs),
                [],
            )
        except Exception:
            return (None, [])
    if isinstance(val, (tuple, list)):
        if len(val) > 16:
            return (None, [])
        items_fp = []
        refs = []
        for item in val:
            sub_fp, sub_refs = _fingerprint_h3_cond_arg(item, _depth + 1, _lineage_map)
            if sub_fp is None:
                return (None, [])
            items_fp.append(sub_fp)
            refs.extend(sub_refs)
        return (('seq', type(val).__name__, tuple(items_fp)), refs)
    if isinstance(val, dict):
        if len(val) > 16:
            return (None, [])
        kv_fp = []
        refs = []
        for k in sorted(val.keys(), key=lambda x: str(x)):
            if not isinstance(k, (str, int)):
                return (None, [])
            sub_fp, sub_refs = _fingerprint_h3_cond_arg(val[k], _depth + 1, _lineage_map)
            if sub_fp is None:
                return (None, [])
            kv_fp.append((k, sub_fp))
            refs.extend(sub_refs)
        return (('dict', tuple(kv_fp)), refs)
    return (None, [])


def _clone_cached_h3_output(out_obj):
    if _is_tensor_like_h3(out_obj):
        det = out_obj.detach()
        return det.clone() if hasattr(det, 'clone') else det
    if isinstance(out_obj, tuple):
        return tuple(_clone_cached_h3_output(x) for x in out_obj)
    if isinstance(out_obj, list):
        return [_clone_cached_h3_output(x) for x in out_obj]
    return out_obj


def _extract_h3_token_span(tensor_x, seq_dim: int, start_idx: int, end_idx: int):
    if int(seq_dim) == 0:
        return tensor_x[int(start_idx):int(end_idx)]
    return tensor_x[:, int(start_idx):int(end_idx), :]


def _extract_h3_ref_sentinel_rows(tensor_x, seq_dim: int, ref_start: int, ref_end: int):
    ref_len = max(1, int(ref_end) - int(ref_start))
    n_pts = min(8, ref_len)
    denom = max(1, n_pts - 1)
    offsets = sorted({(k * (ref_len - 1)) // denom for k in range(n_pts)})
    slices = [
        _extract_h3_token_span(tensor_x, seq_dim, int(ref_start) + off, int(ref_start) + off + 1)
        for off in offsets
    ]
    return torch.cat(slices, dim=int(seq_dim)).detach().float().clone()


def _max_reduce_h3_dim(tensor_x, dim: int):
    if hasattr(tensor_x, 'amax'):
        return tensor_x.amax(dim=dim)
    m_res = tensor_x.max(dim=dim)
    if hasattr(m_res, 'values'):
        return m_res.values
    if isinstance(m_res, (tuple, list)):
        return m_res[0]
    return m_res


def _discover_contiguous_invariant_ref_span(x_prev, x_cur, tol: float = 1e-05):
    if (not _is_tensor_like_h3(x_prev)) or (not _is_tensor_like_h3(x_cur)):
        return None
    if tuple(int(s) for s in x_prev.shape) != tuple(int(s) for s in x_cur.shape):
        return None
    ndim = int(x_cur.ndim)
    if ndim not in (2, 3):
        return None
    seq_dim = 0 if ndim == 2 else 1
    seq_len = int(x_cur.shape[seq_dim])
    if seq_len < 16:
        return None
    diff = (x_cur.detach().float() - x_prev.detach().float()).abs()
    row_d = _max_reduce_h3_dim(diff, -1)
    if int(getattr(row_d, 'ndim', 1)) == 2:
        row_d = _max_reduce_h3_dim(row_d, 0)
    inv_flags = None
    try:
        le_mask = row_d <= float(tol)
        if hasattr(le_mask, 'detach'):
            le_mask = le_mask.detach()
        if hasattr(le_mask, 'cpu'):
            le_mask = le_mask.cpu()
        if hasattr(le_mask, 'tolist'):
            raw_list = le_mask.tolist()
            if isinstance(raw_list, list) and len(raw_list) == seq_len:
                inv_flags = [bool(v) for v in raw_list]
    except Exception:
        inv_flags = None
    if inv_flags is None:
        try:
            inv_flags = [float(row_d[i].item()) <= float(tol) for i in range(seq_len)]
        except Exception:
            return None
    best_s = 0
    best_e = 0
    cur_s = None
    for idx, is_inv in enumerate(inv_flags):
        if is_inv:
            if cur_s is None:
                cur_s = idx
        elif cur_s is not None:
            if (idx - cur_s) > (best_e - best_s):
                best_s, best_e = (cur_s, idx)
            cur_s = None
    if cur_s is not None and (seq_len - cur_s) > (best_e - best_s):
        best_s, best_e = (cur_s, seq_len)
    best_len = int(best_e - best_s)
    if best_len < 8 or best_len >= seq_len:
        return None
    return (int(seq_dim), int(best_s), int(best_e))


def _project_noisy_and_splice_ref_qkv(
    orig_qkv_fn,
    tensor_x,
    call_args: tuple,
    call_kwargs: dict,
    seq_dim: int,
    ref_start: int,
    ref_end: int,
    cached_qkv_ref,
):
    seq_len = int(tensor_x.shape[seq_dim])
    qkv_ref = cached_qkv_ref
    if hasattr(qkv_ref, 'to') and (
        getattr(qkv_ref, 'device', None) != getattr(tensor_x, 'device', None)
        or getattr(qkv_ref, 'dtype', None) != getattr(tensor_x, 'dtype', None)
    ):
        qkv_ref = qkv_ref.to(device=tensor_x.device, dtype=tensor_x.dtype)
    if int(ref_start) <= 0 and int(ref_end) >= seq_len:
        return qkv_ref
    if int(ref_start) <= 0:
        x_noisy = _extract_h3_token_span(tensor_x, seq_dim, int(ref_end), seq_len)
        qkv_noisy = orig_qkv_fn(x_noisy, *call_args, **call_kwargs)
        return torch.cat([qkv_ref, qkv_noisy], dim=int(seq_dim))
    if int(ref_end) >= seq_len:
        x_noisy = _extract_h3_token_span(tensor_x, seq_dim, 0, int(ref_start))
        qkv_noisy = orig_qkv_fn(x_noisy, *call_args, **call_kwargs)
        return torch.cat([qkv_noisy, qkv_ref], dim=int(seq_dim))
    x_head = _extract_h3_token_span(tensor_x, seq_dim, 0, int(ref_start))
    x_tail = _extract_h3_token_span(tensor_x, seq_dim, int(ref_end), seq_len)
    x_noisy = torch.cat([x_head, x_tail], dim=int(seq_dim))
    qkv_noisy = orig_qkv_fn(x_noisy, *call_args, **call_kwargs)
    noisy_total = seq_len - (int(ref_end) - int(ref_start))
    qkv_head = _extract_h3_token_span(qkv_noisy, seq_dim, 0, int(ref_start))
    qkv_tail = _extract_h3_token_span(qkv_noisy, seq_dim, int(ref_start), noisy_total)
    return torch.cat([qkv_head, qkv_ref, qkv_tail], dim=int(seq_dim))


def attach_h3_reference_token_kv_cache(
    model,
    total_steps: int = 8,
    acceleration_mode: str = 'Auto (Safe Joint-AV Turbo)',
    is_vocal_or_lipsync_active: bool = False,
    sampler_name: str = '',
    is_continuation_window: bool = False,
    nag_active: bool = False,
):
    mode_low = str(acceleration_mode or 'Auto (Safe Joint-AV Turbo)').strip().lower()
    t_steps = max(1, int(total_steps or 1))
    if mode_low.startswith('standard') or 'no step cache' in mode_low or t_steps < 2:
        return {
            'enabled': False,
            'reason': 'standard_precision' if (mode_low.startswith('standard') or 'no step cache' in mode_low) else 'single_step',
            'token_refiner_hits': 0,
            'token_refiner_misses': 0,
            'condition_proj_hits': 0,
            'condition_proj_misses': 0,
            'block0_ref_kv_hits': 0,
            'block0_ref_kv_full': 0,
            'deep_block_ref_kv_hits': 0,
            'sentinel_invalidations': 0,
            'discovered_ref_spans': {},
            'set_active_step_context': lambda *a, **kw: None,
            'cleanup': lambda: None,
        }

    (diff_m, dit_blocks) = _resolve_h3_diffusion_model_and_blocks(model)
    if diff_m is None:
        return {
            'enabled': False,
            'reason': 'no_diffusion_model',
            'token_refiner_hits': 0,
            'token_refiner_misses': 0,
            'condition_proj_hits': 0,
            'condition_proj_misses': 0,
            'block0_ref_kv_hits': 0,
            'block0_ref_kv_full': 0,
            'deep_block_ref_kv_hits': 0,
            'sentinel_invalidations': 0,
            'discovered_ref_spans': {},
            'set_active_step_context': lambda *a, **kw: None,
            'cleanup': lambda: None,
        }

    prior_cleanup = getattr(diff_m, '_ez_h3_ref_kv_cleanup', None)
    if callable(prior_cleanup):
        try:
            prior_cleanup()
        except Exception as _ez_diag_err:
            _ez_diag_warn('attach_h3_reference_token_kv_cache:1564', _ez_diag_err)

    is_max_speed = 'max speed' in mode_low
    is_sde_solver = _is_stochastic_sde_sampler(sampler_name)
    warmup_steps = max(2, int(math.ceil(0.25 * float(t_steps))))
    detail_tail_steps = max(2, int(math.ceil(0.15 * float(t_steps))))
    cooldown_start_step = max(warmup_steps + 1, t_steps - detail_tail_steps)
    aimdo_active = bool(_is_comfy_aimdo_malloc_graph_active(diff_m, outer_model=model))
    # When NAG is active, the inner NAG wrapper calls apply_model_fn TWICE per timestep with the exact
    # same noisy latent x_in (positive & negative text passes). Wrapping block-0 QKV would falsely detect
    # the entire noisy video+audio latent span as invariant reference tokens, corrupting NAG pred_neg and
    # allocating giant extra Block-0 GPU clones on 16 GB cards. Keep safe token_refiner/condition_proj caching only.
    skip_qkv_hooks = bool(aimdo_active or nag_active)
    enable_deep_stride2 = bool(
        (not skip_qkv_hooks)
        and (not is_sde_solver)
        and (not bool(is_continuation_window))
        and is_max_speed
        and t_steps >= 6
        and (not bool(is_vocal_or_lipsync_active))
    )

    restorers = []
    cond_lru_caches = {'token_refiner': [], 'condition_proj': []}
    branch_states = {}
    runtime_ctx = {
        'active_branch': ('standalone',),
        'explicit_step_idx': None,
        'standalone_calls': 0,
        'in_forward_depth': 0,
        'closed': False,
    }
    telem = {
        'enabled': True,
        'mode': str(acceleration_mode),
        'aimdo_malloc_graph_guard': bool(aimdo_active),
        'deep_stride2_enabled': bool(enable_deep_stride2),
        'token_refiner_hits': 0,
        'token_refiner_misses': 0,
        'condition_proj_hits': 0,
        'condition_proj_misses': 0,
        'block0_ref_kv_hits': 0,
        'block0_ref_kv_full': 0,
        'deep_block_ref_kv_hits': 0,
        'sentinel_invalidations': 0,
        'discovered_ref_spans': {},
    }

    def _set_active_step_context(branch_key, step_idx: int = None):
        runtime_ctx['active_branch'] = branch_key if branch_key is not None else ('standalone',)
        runtime_ctx['explicit_step_idx'] = int(step_idx) if step_idx is not None else None

    def _set_forward_depth_delta(delta: int):
        runtime_ctx['in_forward_depth'] = max(0, int(runtime_ctx.get('in_forward_depth', 0)) + int(delta))

    emitted_lineage_map = {}
    emitted_lineage_ring = []
    lineage_seq = {'next': 1}

    def _emit_tracked_cond_clone(stored_obj, tok_id):
        cloned = _clone_cached_h3_output(stored_obj)

        def _track_leaf(leaf, sub_idx: int):
            if _is_tensor_like_h3(leaf):
                while len(emitted_lineage_ring) >= 8:
                    old_id = emitted_lineage_ring.pop(0)
                    emitted_lineage_map.pop(old_id, None)
                lid = id(leaf)
                emitted_lineage_map[lid] = (leaf, _safe_h3_tensor_version(leaf), (tok_id, sub_idx))
                emitted_lineage_ring.append(lid)

        if _is_tensor_like_h3(cloned):
            _track_leaf(cloned, 0)
        elif isinstance(cloned, (tuple, list)):
            for s_i, it_c in enumerate(cloned):
                _track_leaf(it_c, s_i)
        return cloned

    def _wrap_static_cond_module(mod_obj, mod_label: str):
        if mod_obj is None or not callable(getattr(mod_obj, 'forward', None)):
            return
        orig_fwd = getattr(mod_obj, '_ez_orig_cond_forward', None) or mod_obj.forward
        lru_list = cond_lru_caches[mod_label]
        hit_key = f'{mod_label}_hits'
        miss_key = f'{mod_label}_misses'

        def _memoized_cond_forward(*c_args, **c_kwargs):
            if (
                runtime_ctx['closed']
                or (aimdo_active and int(runtime_ctx.get('in_forward_depth', 0)) > 0)
                or (hasattr(torch, 'is_grad_enabled') and torch.is_grad_enabled())
            ):
                return orig_fwd(*c_args, **c_kwargs)
            try:
                args_fp, refs_a = _fingerprint_h3_cond_arg(c_args, 0, emitted_lineage_map)
                kw_fp, refs_k = _fingerprint_h3_cond_arg(c_kwargs, 0, emitted_lineage_map) if c_kwargs else (('empty_kw',), [])
            except Exception:
                args_fp, kw_fp, refs_a, refs_k = (None, None, [], [])
            if args_fp is None or kw_fp is None:
                telem[miss_key] = int(telem[miss_key]) + 1
                return orig_fwd(*c_args, **c_kwargs)
            full_key = (args_fp, kw_fp)
            for idx_e, entry in enumerate(lru_list):
                if entry['key'] == full_key:
                    if idx_e != len(lru_list) - 1:
                        lru_list.append(lru_list.pop(idx_e))
                    telem[hit_key] = int(telem[hit_key]) + 1
                    return _emit_tracked_cond_clone(entry['out'], entry['tok'])
            out_val = orig_fwd(*c_args, **c_kwargs)
            telem[miss_key] = int(telem[miss_key]) + 1
            try:
                if _is_tensor_like_h3(out_val) or isinstance(out_val, (tuple, list)):
                    if len(lru_list) >= 4:
                        lru_list.pop(0)
                    tok_id = (mod_label, int(lineage_seq['next']))
                    lineage_seq['next'] = int(lineage_seq['next']) + 1
                    stored_copy = _clone_cached_h3_output(out_val)
                    lru_list.append({
                        'key': full_key,
                        'tok': tok_id,
                        'out': stored_copy,
                        'refs': refs_a + refs_k,
                    })
                    return _emit_tracked_cond_clone(stored_copy, tok_id)
            except Exception as _ez_diag_err:
                _ez_diag_warn('_memoized_cond_forward:1689', _ez_diag_err)
            return out_val

        mod_obj._ez_orig_cond_forward = orig_fwd
        mod_obj.forward = _memoized_cond_forward
        restorers.append((mod_obj, 'forward', orig_fwd, '_ez_orig_cond_forward'))

    _wrap_static_cond_module(getattr(diff_m, 'token_refiner', None), 'token_refiner')
    _wrap_static_cond_module(getattr(diff_m, 'condition_proj', None), 'condition_proj')

    def _resolve_block_qkv_module(blk_obj):
        for attn_name in ('attn', 'self_attn', 'vid_attn', 'joint_attn'):
            attn_mod = getattr(blk_obj, attn_name, None)
            if attn_mod is None:
                continue
            for qkv_name in ('qkv_proj', 'qkv', 'to_qkv', 'wqkv'):
                qkv_mod = getattr(attn_mod, qkv_name, None)
                if qkv_mod is not None and callable(getattr(qkv_mod, 'forward', None)):
                    return qkv_mod
        return None

    for blk_idx, blk_obj in (enumerate(dit_blocks) if (not skip_qkv_hooks) else ()):
        if blk_idx > 0 and (not enable_deep_stride2):
            break
        qkv_mod = _resolve_block_qkv_module(blk_obj)
        if qkv_mod is None:
            if blk_idx == 0:
                break
            continue
        orig_qkv_fwd = getattr(qkv_mod, '_ez_orig_qkv_forward', None) or qkv_mod.forward

        def _make_qkv_wrapper(b_idx: int, orig_fn):
            def _wrapped_qkv_forward(x_in, *q_args, **q_kwargs):
                if (
                    runtime_ctx['closed']
                    or (not _is_tensor_like_h3(x_in))
                    or int(getattr(x_in, 'ndim', 0)) not in (2, 3)
                    or bool(getattr(x_in, 'requires_grad', False))
                    or (hasattr(torch, 'is_grad_enabled') and torch.is_grad_enabled())
                ):
                    return orig_fn(x_in, *q_args, **q_kwargs)

                b_key = runtime_ctx['active_branch']
                b_st = branch_states.get(b_key)
                if b_st is None:
                    b_st = {
                        'b0_calls': 0,
                        'cur_step': 0,
                        'total_shape': None,
                        'span': None,
                        'sentinel_x': None,
                        'b0_qkv_ref': None,
                        'prev_b0_x': None,
                        'prev_b0_qkv': None,
                        'deep_qkv_ref': {},
                        'discovery_exhausted': False,
                    }
                    branch_states[b_key] = b_st

                cur_shape = tuple(int(s) for s in x_in.shape)
                if b_idx == 0:
                    exp_step = runtime_ctx['explicit_step_idx']
                    if exp_step is not None:
                        b_st['cur_step'] = int(exp_step)
                    else:
                        b_st['cur_step'] = int(b_st['b0_calls'])
                    b_st['b0_calls'] = int(b_st['b0_calls']) + 1

                    if b_st['span'] is not None:
                        seq_dim, r_start, r_end = b_st['span']
                        sentinel_ok = (cur_shape == b_st['total_shape'])
                        if sentinel_ok and b_st['sentinel_x'] is not None:
                            try:
                                cur_sent = _extract_h3_ref_sentinel_rows(x_in, seq_dim, r_start, r_end)
                                sent_diff = float(_max_reduce_h3_dim((cur_sent - b_st['sentinel_x']).abs().reshape(-1), 0).item())
                                if sent_diff > 1e-04:
                                    sentinel_ok = False
                            except Exception:
                                sentinel_ok = False
                        if sentinel_ok and b_st['b0_qkv_ref'] is not None:
                            telem['block0_ref_kv_hits'] = int(telem['block0_ref_kv_hits']) + 1
                            return _project_noisy_and_splice_ref_qkv(
                                orig_fn, x_in, q_args, q_kwargs, seq_dim, r_start, r_end, b_st['b0_qkv_ref']
                            )
                        telem['sentinel_invalidations'] = int(telem['sentinel_invalidations']) + 1
                        b_st['span'] = None
                        b_st['sentinel_x'] = None
                        b_st['b0_qkv_ref'] = None
                        b_st['deep_qkv_ref'].clear()
                        b_st['discovery_exhausted'] = False
                        b_st['prev_b0_x'] = None
                        b_st['prev_b0_qkv'] = None

                    if (not b_st['discovery_exhausted']) and b_st['prev_b0_x'] is not None:
                        if tuple(int(s) for s in b_st['prev_b0_x'].shape) == cur_shape:
                            span = _discover_contiguous_invariant_ref_span(b_st['prev_b0_x'], x_in, tol=1e-05)
                            if span is not None and b_st['prev_b0_qkv'] is not None:
                                seq_dim, r_start, r_end = span
                                qkv_ref = _extract_h3_token_span(b_st['prev_b0_qkv'], seq_dim, r_start, r_end).detach().clone()
                                b_st['span'] = span
                                b_st['total_shape'] = cur_shape
                                b_st['sentinel_x'] = _extract_h3_ref_sentinel_rows(x_in, seq_dim, r_start, r_end)
                                b_st['b0_qkv_ref'] = qkv_ref
                                b_st['prev_b0_x'] = None
                                b_st['prev_b0_qkv'] = None
                                telem['discovered_ref_spans'][str(b_key)] = {
                                    'seq_dim': int(seq_dim),
                                    'ref_start': int(r_start),
                                    'ref_end': int(r_end),
                                    'ref_tokens': int(r_end - r_start),
                                    'total_tokens': int(cur_shape[seq_dim]),
                                }
                                telem['block0_ref_kv_hits'] = int(telem['block0_ref_kv_hits']) + 1
                                return _project_noisy_and_splice_ref_qkv(
                                    orig_fn, x_in, q_args, q_kwargs, seq_dim, r_start, r_end, qkv_ref
                                )
                            b_st['discovery_exhausted'] = True
                            b_st['prev_b0_x'] = None
                            b_st['prev_b0_qkv'] = None
                        else:
                            b_st['prev_b0_x'] = None
                            b_st['prev_b0_qkv'] = None

                    full_qkv = orig_fn(x_in, *q_args, **q_kwargs)
                    telem['block0_ref_kv_full'] = int(telem['block0_ref_kv_full']) + 1
                    if not b_st['discovery_exhausted']:
                        b_st['prev_b0_x'] = x_in.detach().clone()
                        b_st['prev_b0_qkv'] = full_qkv.detach().clone()
                        b_st['total_shape'] = cur_shape
                    return full_qkv

                if (
                    enable_deep_stride2
                    and b_st['span'] is not None
                    and cur_shape == b_st['total_shape']
                ):
                    seq_dim, r_start, r_end = b_st['span']
                    ref_len = int(r_end - r_start)
                    c_step = int(b_st['cur_step'])
                    in_mid_window = (c_step >= warmup_steps and c_step < cooldown_start_step)
                    if ref_len >= 128 and in_mid_window:
                        cached_deep = b_st['deep_qkv_ref'].get(b_idx)
                        if cached_deep is not None and (c_step % 2) == 1:
                            telem['deep_block_ref_kv_hits'] = int(telem['deep_block_ref_kv_hits']) + 1
                            return _project_noisy_and_splice_ref_qkv(
                                orig_fn, x_in, q_args, q_kwargs, seq_dim, r_start, r_end, cached_deep
                            )
                        full_deep = orig_fn(x_in, *q_args, **q_kwargs)
                        b_st['deep_qkv_ref'][b_idx] = _extract_h3_token_span(full_deep, seq_dim, r_start, r_end).detach().clone()
                        return full_deep
                return orig_fn(x_in, *q_args, **q_kwargs)

            return _wrapped_qkv_forward

        qkv_mod._ez_orig_qkv_forward = orig_qkv_fwd
        qkv_mod.forward = _make_qkv_wrapper(blk_idx, orig_qkv_fwd)
        restorers.append((qkv_mod, 'forward', orig_qkv_fwd, '_ez_orig_qkv_forward'))

    def _cleanup_ref_kv_cache():
        if runtime_ctx['closed']:
            return
        runtime_ctx['closed'] = True
        for (obj_r, attr_r, orig_r, tag_r) in reversed(restorers):
            try:
                setattr(obj_r, attr_r, orig_r)
                if hasattr(obj_r, tag_r):
                    delattr(obj_r, tag_r)
            except Exception as _ez_diag_err:
                _ez_diag_warn('_cleanup_ref_kv_cache:1857', _ez_diag_err)
        restorers.clear()
        for lru_l in cond_lru_caches.values():
            lru_l.clear()
        emitted_lineage_map.clear()
        emitted_lineage_ring.clear()
        for bst in branch_states.values():
            bst['deep_qkv_ref'].clear()
            bst['b0_qkv_ref'] = None
            bst['sentinel_x'] = None
            bst['prev_b0_x'] = None
            bst['prev_b0_qkv'] = None
        branch_states.clear()
        if hasattr(diff_m, '_ez_h3_ref_kv_cleanup'):
            try:
                delattr(diff_m, '_ez_h3_ref_kv_cleanup')
            except Exception as _ez_diag_err:
                _ez_diag_warn('_cleanup_ref_kv_cache:1874', _ez_diag_err)

    diff_m._ez_h3_ref_kv_cleanup = _cleanup_ref_kv_cache
    telem['set_active_step_context'] = _set_active_step_context
    telem['set_forward_depth_delta'] = _set_forward_depth_delta
    telem['cleanup'] = _cleanup_ref_kv_cache
    return telem


def attach_audio_safe_h3_residual_cache_wrapper(
    model,
    total_steps: int,
    acceleration_mode: str = 'Auto (Safe Joint-AV Turbo)',
    is_vocal_or_lipsync_active: bool = False,
    mutate_in_place: bool = True,
    sampler_name: str = '',
    is_continuation_window: bool = False,
    nag_active: bool = False,
):
    mode_low = str(acceleration_mode or 'Auto (Safe Joint-AV Turbo)').strip().lower()
    t_steps = max(1, int(total_steps or 1))
    if mode_low.startswith('standard') or 'no step cache' in mode_low:
        return (model, {'enabled': False, 'reason': 'standard_precision', 'cleanup': lambda: None})
    is_max_speed = 'max speed' in mode_low
    is_sde_solver = _is_stochastic_sde_sampler(sampler_name)
    min_req_steps = 6 if is_max_speed else 8
    if t_steps < min_req_steps:
        return (model, {'enabled': False, 'reason': f'steps_below_{min_req_steps}', 'cleanup': lambda: None})

    base_rel_l1_thr = 0.095 if is_max_speed else 0.062
    # Keep tight vocal/continuation residual threshold across all SDE and continuation windows
    # so silent continuation windows never suddenly loosen by 2.4x into 8x8 patchify checkerboards.
    use_tight_guard = bool(is_vocal_or_lipsync_active or is_sde_solver or is_continuation_window)
    eff_rel_l1_thr = base_rel_l1_thr * (0.42 if use_tight_guard else 1.0)
    aud_rel_l1_thr = base_rel_l1_thr * (0.38 if use_tight_guard else 0.78)
    # Stochastic SDE solvers (er_sde, *sde*, ancestral) inject independent Wiener noise every step;
    # deterministic residual step-skipping must remain 0 skips while keeping static token_refiner/condition_proj memoization.
    max_consec_skips = 0 if is_sde_solver else (2 if (is_max_speed and t_steps >= 12 and not use_tight_guard) else 1)
    warmup_steps = max(2, int(math.ceil(0.25 * float(t_steps))))
    detail_tail_steps = max(2, int(math.ceil(0.15 * float(t_steps))))
    cooldown_start_step = max(warmup_steps + 1, t_steps - detail_tail_steps)

    target_m = model if bool(mutate_in_place) else model.clone()
    existing_m_opts = getattr(target_m, 'model_options', None)
    prior_wrapper = existing_m_opts.get('model_function_wrapper') if isinstance(existing_m_opts, dict) else None

    class _EZBlock0EarlyExitHit(Exception):
        """Internal Block-0 early-exit signal short-circuiting deep DiT blocks."""

    def _local_is_tensor(obj) -> bool:
        return isinstance(obj, torch.Tensor) or bool(
            obj is not None and hasattr(obj, 'shape') and hasattr(obj, 'ndim') and hasattr(obj, 'detach')
        )

    def _local_resolve_blocks(m_cand):
        resolver_fn = globals().get('_resolve_h3_diffusion_model_and_blocks')
        if callable(resolver_fn):
            return resolver_fn(m_cand)
        if m_cand is None:
            return (None, [])
        inner = getattr(m_cand, 'model', None)
        dm = getattr(inner, 'diffusion_model', None) if inner is not None else getattr(m_cand, 'diffusion_model', None)
        if dm is None and any(hasattr(m_cand, k) for k in ('blocks', 'transformer_blocks', 'joint_blocks')):
            dm = m_cand
        if dm is None:
            return (None, [])
        for attr_n in ('blocks', 'transformer_blocks', 'joint_blocks', 'double_blocks'):
            blks = getattr(dm, attr_n, None)
            if blks is not None and hasattr(blks, '__len__') and hasattr(blks, '__getitem__') and len(blks) > 0:
                return (dm, [blks[i] for i in range(len(blks))])
        return (dm, [])

    (diff_m_res, dit_blocks_res) = _local_resolve_blocks(target_m)
    aimdo_active = bool(_is_comfy_aimdo_malloc_graph_active(diff_m_res, outer_model=target_m))
    ref_kv_fn = globals().get('attach_h3_reference_token_kv_cache')
    ref_kv_telem = (
        ref_kv_fn(
            target_m,
            total_steps=t_steps,
            acceleration_mode=acceleration_mode,
            is_vocal_or_lipsync_active=is_vocal_or_lipsync_active,
            sampler_name=sampler_name,
            is_continuation_window=is_continuation_window,
            nag_active=bool(nag_active),
        )
        if (callable(ref_kv_fn) and diff_m_res is not None)
        else {
            'enabled': False,
            'reason': 'unavailable',
            'aimdo_malloc_graph_guard': bool(aimdo_active),
            'set_active_step_context': lambda *a, **kw: None,
            'set_forward_depth_delta': lambda *a, **kw: None,
            'cleanup': lambda: None,
        }
    )

    use_block0_probe = bool(
        (not aimdo_active)
        and (not is_sde_solver)
        and (max_consec_skips > 0)
        and len(dit_blocks_res) >= 2
        and callable(getattr(dit_blocks_res[0], 'forward', None))
        and not bool(getattr(diff_m_res, '_forward_hooks', None))
        and not bool(getattr(dit_blocks_res[0], '_forward_hooks', None))
    )
    blk0_obj = dit_blocks_res[0] if use_block0_probe else None
    orig_blk0_fwd = None
    probe_ctx = {
        'mode': 'idle',
        'prev_b0_delta': None,
        'accum_drift': 0.0,
        'eff_thr': float(eff_rel_l1_thr),
        'cand_accum': 0.0,
        'captured_b0_delta': None,
        'measured_b0_rel_l1': None,
    }

    if use_block0_probe and blk0_obj is not None:
        orig_blk0_fwd = getattr(blk0_obj, '_ez_orig_blk0_probe_fwd', None) or blk0_obj.forward

        def _extract_primary_hidden(val_obj):
            if _local_is_tensor(val_obj):
                return val_obj
            if isinstance(val_obj, (tuple, list)):
                for it in val_obj:
                    if _local_is_tensor(it):
                        return it
            return None

        def _ez_blk0_residual_probe_forward(*b_args, **b_kwargs):
            p_mode = probe_ctx['mode']
            if p_mode == 'idle':
                return orig_blk0_fwd(*b_args, **b_kwargs)
            h_in = _extract_primary_hidden(b_args[0]) if len(b_args) > 0 else _extract_primary_hidden(b_kwargs.get('x', b_kwargs.get('hidden_states')))
            h_in_snap = h_in.detach().clone() if _local_is_tensor(h_in) else None
            b0_out = orig_blk0_fwd(*b_args, **b_kwargs)
            h_out = _extract_primary_hidden(b0_out)
            if h_in_snap is None or (not _local_is_tensor(h_out)) or tuple(int(s) for s in h_in_snap.shape) != tuple(int(s) for s in h_out.shape):
                return b0_out
            cur_delta = h_out.detach() - h_in_snap
            if p_mode == 'check_early_exit':
                prev_d = probe_ctx['prev_b0_delta']
                if _local_is_tensor(prev_d) and tuple(int(s) for s in prev_d.shape) == tuple(int(s) for s in cur_delta.shape):
                    p_f32 = prev_d.to(device=cur_delta.device, dtype=torch.float32) if hasattr(prev_d, 'to') else prev_d.float()
                    c_f32 = cur_delta.float()
                    denom = float(p_f32.abs().mean().item()) + 1e-05
                    b0_rel_l1 = float((c_f32 - p_f32).abs().mean().item()) / denom
                    probe_ctx['measured_b0_rel_l1'] = b0_rel_l1
                    cand_acc = float(probe_ctx['accum_drift']) + b0_rel_l1
                    if cand_acc <= float(probe_ctx['eff_thr']):
                        probe_ctx['cand_accum'] = cand_acc
                        raise _EZBlock0EarlyExitHit()
            probe_ctx['captured_b0_delta'] = cur_delta.clone()
            return b0_out

        blk0_obj._ez_orig_blk0_probe_fwd = orig_blk0_fwd
        blk0_obj.forward = _ez_blk0_residual_probe_forward

    cache_telemetry = {
        'enabled': True,
        'mode': str(acceleration_mode),
        'min_req_steps': int(min_req_steps),
        'aimdo_malloc_graph_guard': bool(aimdo_active),
        'block0_probe_active': bool(use_block0_probe),
        'vocal_guard': bool(is_vocal_or_lipsync_active),
        'threshold_video': round(float(eff_rel_l1_thr), 5),
        'threshold_audio': round(float(aud_rel_l1_thr), 5),
        'warmup_steps': int(warmup_steps),
        'cooldown_start_step': int(cooldown_start_step),
        'max_consec_skips': int(max_consec_skips),
        'full_evals': 0,
        'cached_hits': 0,
        'block0_early_exits': 0,
        'block0_probe_misses': 0,
        'last_sigma_scale': 1.0,
        'ref_kv_cache': ref_kv_telem,
        'branches': {},
    }

    def _reconstruct_sigma_scaled_av(cur_in_list: list, prev_res_list: list, sig_cur: float, sig_anchor: float) -> tuple:
        sigma_scale = (
            max(0.05, min(1.0, float(sig_cur) / float(sig_anchor)))
            if (0.0 < float(sig_cur) < float(sig_anchor) and float(sig_anchor) > 1e-05)
            else 1.0
        )
        approx_out = []
        for t_cur, r_prev in zip(cur_in_list, prev_res_list):
            if _local_is_tensor(t_cur) and _local_is_tensor(r_prev) and tuple(int(s) for s in t_cur.shape) == tuple(int(s) for s in r_prev.shape):
                r_cast = r_prev.to(device=t_cur.device, dtype=t_cur.dtype) if hasattr(r_prev, 'to') and hasattr(t_cur, 'device') else r_prev
                approx_out.append(t_cur + r_cast * float(sigma_scale))
            else:
                approx_out.append(t_cur)
        return (approx_out, float(sigma_scale))

    def _invoke_inner(apply_model_fn, params_dict: dict):
        set_fwd_delta = ref_kv_telem.get('set_forward_depth_delta') if isinstance(ref_kv_telem, dict) else None
        if callable(set_fwd_delta):
            set_fwd_delta(1)
        try:
            if callable(prior_wrapper) and not getattr(prior_wrapper, '_ez_h3_res_cache', False):
                return prior_wrapper(apply_model_fn, params_dict)
            return apply_model_fn(params_dict['input'], params_dict['timestep'], **params_dict.get('c', {}))
        except _EZBlock0EarlyExitHit:
            _safe_cleanup_comfy_aimdo_malloc_graph()
            raise
        except Exception:
            if aimdo_active:
                _safe_cleanup_comfy_aimdo_malloc_graph()
            raise
        finally:
            if callable(set_fwd_delta):
                set_fwd_delta(-1)

    def _ez_h3_audio_safe_residual_cache_wrapper(apply_model_fn, params: dict):
        if not bool(cache_telemetry.get('enabled', True)):
            return _invoke_inner(apply_model_fn, params)
        input_x = params.get('input')
        t_sig = params.get('timestep')
        in_list = _unpack_av_tensors(input_x)
        vid_in = in_list[0] if len(in_list) > 0 and _local_is_tensor(in_list[0]) else None
        if vid_in is None:
            return _invoke_inner(apply_model_fn, params)
        aud_in = in_list[1] if len(in_list) > 1 and _local_is_tensor(in_list[1]) else None
        sig_val = float(t_sig.flatten()[0].detach().cpu().item()) if _local_is_tensor(t_sig) and hasattr(t_sig, 'flatten') and t_sig.numel() > 0 else (
            float(t_sig.detach().cpu().item()) if _local_is_tensor(t_sig) else float(t_sig or 0.0)
        )
        cond_tag = tuple(int(x) for x in (params.get('cond_or_uncond') or ()))
        b_key = (cond_tag, tuple(int(s) for s in vid_in.shape))
        branches = cache_telemetry['branches']
        b_state = branches.get(b_key)
        if b_state is None or sig_val > float(b_state.get('last_sigma', -1.0)) + 1e-04:
            b_state = {
                'step_idx': 0,
                'last_sigma': sig_val,
                'consec_skips': 0,
                'accum_drift': 0.0,
                'prev_vid_in': None,
                'prev_aud_in': None,
                'prev_sigma': sig_val,
                'last_full_sigma': sig_val,
                'prev_residuals': None,
                'prev_b0_delta': None,
            }
            branches[b_key] = b_state
        elif abs(sig_val - float(b_state['last_sigma'])) > 1e-06:
            b_state['step_idx'] = int(b_state['step_idx']) + 1
            b_state['last_sigma'] = sig_val

        cur_step = int(b_state['step_idx'])
        set_ref_ctx = ref_kv_telem.get('set_active_step_context') if isinstance(ref_kv_telem, dict) else None
        if callable(set_ref_ctx):
            set_ref_ctx(b_key, cur_step)

        can_consider_cache = (
            cur_step >= warmup_steps
            and cur_step < cooldown_start_step
            and int(b_state['consec_skips']) < max_consec_skips
            and b_state['prev_residuals'] is not None
            and _local_is_tensor(b_state['prev_vid_in'])
            and tuple(int(s) for s in b_state['prev_vid_in'].shape) == tuple(int(s) for s in vid_in.shape)
            and len(b_state['prev_residuals']) == len(in_list)
        )

        aud_ok = True
        if can_consider_cache and aud_in is not None and _local_is_tensor(b_state['prev_aud_in']) and tuple(int(s) for s in b_state['prev_aud_in'].shape) == tuple(int(s) for s in aud_in.shape):
            try:
                p_aud = b_state['prev_aud_in'].to(device=aud_in.device, dtype=torch.float32) if hasattr(b_state['prev_aud_in'], 'to') and hasattr(aud_in, 'device') else b_state['prev_aud_in'].float()
                c_aud = aud_in.detach().float()
                a_denom = float(p_aud.abs().mean().item()) + 1e-05
                a_rel_l1 = float((c_aud - p_aud).abs().mean().item()) / a_denom
                if a_rel_l1 > aud_rel_l1_thr:
                    aud_ok = False
            except Exception:
                aud_ok = False

        if can_consider_cache and aud_ok and use_block0_probe and _local_is_tensor(b_state.get('prev_b0_delta')):
            probe_ctx['mode'] = 'check_early_exit'
            probe_ctx['prev_b0_delta'] = b_state['prev_b0_delta']
            probe_ctx['accum_drift'] = float(b_state['accum_drift'])
            probe_ctx['eff_thr'] = float(eff_rel_l1_thr)
            probe_ctx['cand_accum'] = 0.0
            probe_ctx['captured_b0_delta'] = None
            probe_ctx['measured_b0_rel_l1'] = None
            try:
                full_out = _invoke_inner(apply_model_fn, params)
                cache_telemetry['block0_probe_misses'] = int(cache_telemetry['block0_probe_misses']) + 1
            except _EZBlock0EarlyExitHit:
                (approx_list, sig_scale) = _reconstruct_sigma_scaled_av(
                    in_list, b_state['prev_residuals'], sig_val, float(b_state['last_full_sigma'])
                )
                b_state['consec_skips'] = int(b_state['consec_skips']) + 1
                b_state['accum_drift'] = float(probe_ctx['cand_accum'])
                b_state['prev_vid_in'] = vid_in.detach().clone()
                if aud_in is not None:
                    b_state['prev_aud_in'] = aud_in.detach().clone()
                b_state['prev_sigma'] = sig_val
                cache_telemetry['last_sigma_scale'] = round(float(sig_scale), 6)
                cache_telemetry['cached_hits'] = int(cache_telemetry['cached_hits']) + 1
                cache_telemetry['block0_early_exits'] = int(cache_telemetry['block0_early_exits']) + 1
                return _repack_av_tensors(input_x, approx_list)
            finally:
                probe_ctx['mode'] = 'idle'

            out_list = _unpack_av_tensors(full_out)
            if len(out_list) == len(in_list):
                b_state['prev_residuals'] = [
                    (o_t.detach() - x_t.detach()) if (_local_is_tensor(o_t) and _local_is_tensor(x_t) and tuple(int(s) for s in o_t.shape) == tuple(int(s) for s in x_t.shape)) else None
                    for (o_t, x_t) in zip(out_list, in_list)
                ]
            if _local_is_tensor(probe_ctx['captured_b0_delta']):
                b_state['prev_b0_delta'] = probe_ctx['captured_b0_delta']
            b_state['prev_vid_in'] = vid_in.detach().clone()
            b_state['prev_aud_in'] = aud_in.detach().clone() if aud_in is not None else None
            b_state['prev_sigma'] = sig_val
            b_state['last_full_sigma'] = sig_val
            b_state['consec_skips'] = 0
            b_state['accum_drift'] = 0.0
            cache_telemetry['full_evals'] = int(cache_telemetry['full_evals']) + 1
            return full_out

        if can_consider_cache and aud_ok and (not use_block0_probe):
            try:
                p_vid = b_state['prev_vid_in'].to(device=vid_in.device, dtype=torch.float32) if hasattr(b_state['prev_vid_in'], 'to') and hasattr(vid_in, 'device') else b_state['prev_vid_in'].float()
                c_vid = vid_in.detach().float()
                v_denom = float(p_vid.abs().mean().item()) + 1e-05
                v_rel_l1 = float((c_vid - p_vid).abs().mean().item()) / v_denom
                s_prev = float(b_state['prev_sigma'])
                s_rel = abs(sig_val - s_prev) / (abs(s_prev) + 0.20)
                step_drift = 0.68 * v_rel_l1 + 0.32 * s_rel
                cand_accum = float(b_state['accum_drift']) + step_drift
                if cand_accum <= eff_rel_l1_thr:
                    (approx_list, sig_scale) = _reconstruct_sigma_scaled_av(
                        in_list, b_state['prev_residuals'], sig_val, float(b_state['last_full_sigma'])
                    )
                    b_state['consec_skips'] = int(b_state['consec_skips']) + 1
                    b_state['accum_drift'] = cand_accum
                    b_state['prev_vid_in'] = vid_in.detach().clone()
                    if aud_in is not None:
                        b_state['prev_aud_in'] = aud_in.detach().clone()
                    b_state['prev_sigma'] = sig_val
                    cache_telemetry['last_sigma_scale'] = round(float(sig_scale), 6)
                    cache_telemetry['cached_hits'] = int(cache_telemetry['cached_hits']) + 1
                    return _repack_av_tensors(input_x, approx_list)
            except Exception:
                b_state['consec_skips'] = 0

        if use_block0_probe:
            probe_ctx['mode'] = 'record_full'
            probe_ctx['captured_b0_delta'] = None
        try:
            full_out = _invoke_inner(apply_model_fn, params)
        finally:
            probe_ctx['mode'] = 'idle'
        if max_consec_skips > 0:
            out_list = _unpack_av_tensors(full_out)
            if len(out_list) == len(in_list):
                b_state['prev_residuals'] = [
                    (o_t.detach() - x_t.detach()) if (_local_is_tensor(o_t) and _local_is_tensor(x_t) and tuple(int(s) for s in o_t.shape) == tuple(int(s) for s in x_t.shape)) else None
                    for (o_t, x_t) in zip(out_list, in_list)
                ]
            if use_block0_probe and _local_is_tensor(probe_ctx['captured_b0_delta']):
                b_state['prev_b0_delta'] = probe_ctx['captured_b0_delta']
            b_state['prev_vid_in'] = vid_in.detach().clone()
            b_state['prev_aud_in'] = aud_in.detach().clone() if aud_in is not None else None
        else:
            b_state['prev_residuals'] = None
            b_state['prev_b0_delta'] = None
            b_state['prev_vid_in'] = None
            b_state['prev_aud_in'] = None
        b_state['prev_sigma'] = sig_val
        b_state['last_full_sigma'] = sig_val
        b_state['consec_skips'] = 0
        b_state['accum_drift'] = 0.0
        cache_telemetry['full_evals'] = int(cache_telemetry['full_evals']) + 1
        return full_out

    def _cleanup_residual_and_ref_caches():
        cache_telemetry['enabled'] = False
        probe_ctx['mode'] = 'idle'
        probe_ctx['prev_b0_delta'] = None
        probe_ctx['captured_b0_delta'] = None
        if use_block0_probe and blk0_obj is not None and orig_blk0_fwd is not None:
            try:
                blk0_obj.forward = orig_blk0_fwd
                if hasattr(blk0_obj, '_ez_orig_blk0_probe_fwd'):
                    delattr(blk0_obj, '_ez_orig_blk0_probe_fwd')
            except Exception as _ez_diag_err:
                _ez_diag_warn('_cleanup_residual_and_ref_caches:2261', _ez_diag_err)
        if isinstance(ref_kv_telem, dict) and callable(ref_kv_telem.get('cleanup')):
            try:
                ref_kv_telem['cleanup']()
            except Exception as _ez_diag_err:
                _ez_diag_warn('_cleanup_residual_and_ref_caches:2266', _ez_diag_err)
        cache_telemetry['branches'].clear()

    cache_telemetry['cleanup'] = _cleanup_residual_and_ref_caches
    _ez_h3_audio_safe_residual_cache_wrapper._ez_h3_res_cache = True
    if hasattr(target_m, 'set_model_unet_function_wrapper'):
        target_m.set_model_unet_function_wrapper(_ez_h3_audio_safe_residual_cache_wrapper)
    elif isinstance(existing_m_opts, dict):
        existing_m_opts['model_function_wrapper'] = _ez_h3_audio_safe_residual_cache_wrapper
    return (target_m, cache_telemetry)


def _install_sage_attention_oom_guard(model=None, acceleration_mode: str = 'Auto (Safe Joint-AV Turbo)'):
    import sys
    try:
        (diff_m_guard, _) = _resolve_h3_diffusion_model_and_blocks(model)
        _BLACKWELL_ATTN_RUNTIME_STATE['accel_mode'] = str(acceleration_mode or 'Auto (Safe Joint-AV Turbo)')
        _BLACKWELL_ATTN_RUNTIME_STATE['step_progress'] = 0.0
        _BLACKWELL_ATTN_RUNTIME_STATE['aimdo_active'] = bool(_is_comfy_aimdo_malloc_graph_active(diff_m_guard, outer_model=model))
        caps = _probe_blackwell_attention_capabilities()
        if torch.cuda.is_available():
            vram_gb = torch.cuda.get_device_properties(0).total_memory / 1024.0 ** 3
            if vram_gb < 20.0:
                cur_res = int(getattr(comfy.model_management, 'EXTRA_RESERVED_VRAM', 0) or 0)
                comfy.model_management.EXTRA_RESERVED_VRAM = min(max(cur_res, 400 * 1024 * 1024), 600 * 1024 * 1024)
        import comfy.ldm.modules.attention as comfy_attn
        orig_opt = getattr(comfy_attn, '_ez_true_orig_opt', None) or getattr(comfy_attn, 'optimized_attention', None)
        orig_pt = getattr(comfy_attn, '_ez_true_orig_pt', None) or getattr(comfy_attn, 'attention_pytorch', None)
        if callable(orig_opt) and (not getattr(orig_opt, '_ez_oom_guarded_v3', False)):
            comfy_attn._ez_true_orig_opt = orig_opt
            if callable(orig_pt) and (not getattr(orig_pt, '_ez_oom_guarded_v3', False)):
                comfy_attn._ez_true_orig_pt = orig_pt

            def _guarded_optimized_attention(q, k, v, heads, mask=None, attn_precision=None, skip_reshape=False, skip_output_reshape=False, **kwargs):
                try:
                    fast_out = _try_dispatch_blackwell_sage_or_sparge_attn(
                        q, k, v, int(heads), mask=mask, skip_reshape=skip_reshape, skip_output_reshape=skip_output_reshape
                    )
                    if fast_out is not None:
                        return fast_out
                    return comfy_attn._ez_true_orig_opt(q, k, v, heads, mask=mask, attn_precision=attn_precision, skip_reshape=skip_reshape, skip_output_reshape=skip_output_reshape, **kwargs)
                except torch.cuda.OutOfMemoryError:
                    if torch.cuda.is_available():
                        torch.cuda.empty_cache()
                    return _ez_head_chunked_sdpa(q, k, v, int(heads), mask=mask, skip_reshape=skip_reshape, skip_output_reshape=skip_output_reshape)
                except Exception:
                    if callable(comfy_attn._ez_true_orig_pt):
                        return comfy_attn._ez_true_orig_pt(q, k, v, heads, mask=mask, attn_precision=attn_precision, skip_reshape=skip_reshape, skip_output_reshape=skip_output_reshape, **kwargs)
                    return _ez_head_chunked_sdpa(q, k, v, int(heads), mask=mask, skip_reshape=skip_reshape, skip_output_reshape=skip_output_reshape)
            _guarded_optimized_attention._ez_oom_guarded = True
            _guarded_optimized_attention._ez_oom_guarded_v2 = True
            _guarded_optimized_attention._ez_oom_guarded_v3 = True
            comfy_attn.optimized_attention = _guarded_optimized_attention
            for (mod_name, mod_obj) in list(sys.modules.items()):
                if mod_obj is not None and mod_name.startswith('comfy.ldm'):
                    if hasattr(mod_obj, 'optimized_attention'):
                        setattr(mod_obj, 'optimized_attention', _guarded_optimized_attention)
        return caps
    except Exception:
        return {}

def _decode_handoff_frame_from_accum(accumulated_cpu, video_vae, overlap_t: int=1, tile_sz: int=512, master_first_frame=None, seg_pixel_frames: int=481, anatomical_zones: dict=None, allow_camera_movement: bool=False, pro_focus_seam_active: bool=True, continuity_mode: str='locked_stage_environment', win_rear_view: bool=False, win_state_shifted: bool=False):
    if accumulated_cpu is None or video_vae is None:
        return None
    try:
        vid_t = _unpack_av_tensors(accumulated_cpu)[0]
        if not isinstance(vid_t, torch.Tensor) or vid_t.ndim != 5 or vid_t.shape[2] < 1:
            return None
        comfy.model_management.soft_empty_cache()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        tail_start = max(0, int(vid_t.shape[2]) - min(2, int(vid_t.shape[2])))
        tail_lat = vid_t[:, :, tail_start:, :, :].clone()
        fsm = getattr(video_vae, 'first_stage_model', None)
        if hasattr(fsm, 'latents_mean') and getattr(fsm.latents_mean, 'ndim', 0) >= 2 and int(fsm.latents_mean.shape[1]) > 0:
            exp_ch = int(fsm.latents_mean.shape[1])
            if tail_lat.shape[1] > exp_ch:
                tail_lat = tail_lat[:, :exp_ch]
            elif tail_lat.shape[1] < exp_ch:
                pad_s = list(tail_lat.shape)
                pad_s[1] = exp_ch - tail_lat.shape[1]
                tail_lat = torch.cat([tail_lat, torch.zeros(pad_s, dtype=tail_lat.dtype, device=tail_lat.device)], dim=1)
        with torch.no_grad():
            try:
                dec = video_vae.decode(tail_lat)
            except Exception:
                comfy.model_management.soft_empty_cache()
                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
                dec = video_vae.decode_tiled(tail_lat, tile_x=int(tile_sz or 512), tile_y=int(tile_sz or 512))
        del tail_lat
        if isinstance(dec, torch.Tensor) and dec.numel() > 0:
            if dec.ndim == 5:
                dec = dec[0]
            dec = torch.clamp(dec.detach().cpu().float(), 0.0, 1.0)
            was_post_scenecut = isinstance(anatomical_zones, dict) and bool(anatomical_zones.get('_ez_post_scenecut_fresh', False))
            if isinstance(anatomical_zones, dict):
                anatomical_zones['_ez_handoff_reanchored'] = False
                anatomical_zones['_ez_flat_decode_reanchored'] = False
                anatomical_zones['_ez_post_scenecut_fresh'] = False
                anatomical_zones['_ez_handoff_trim_px'] = 0
            dec_all = dec
            dec = dec_all[-1:].clone()
            if int(dec_all.shape[0]) >= 3:
                try:
                    tail_window = dec_all[-min(4, int(dec_all.shape[0])):-1, :, :, :3]
                    d_mean = dec[:, :, :, :3].mean(dim=(1, 2), keepdim=True)
                    d_std = torch.clamp(dec[:, :, :, :3].std(dim=(1, 2), keepdim=True), min=1e-04)
                    r_mean = tail_window.mean(dim=(1, 2), keepdim=True).mean(dim=0, keepdim=True)
                    r_std = torch.clamp(tail_window.std(dim=(1, 2), keepdim=True).mean(dim=0, keepdim=True), min=1e-04)
                    tail_matched = torch.clamp((dec[:, :, :, :3] - d_mean) * torch.clamp(r_std / d_std, 1.00, 1.03) + r_mean, 0.0, 1.0)
                    dec[:, :, :, :3] = torch.lerp(dec[:, :, :, :3], tail_matched, 0.16)
                except Exception as _ez_diag_err:
                    _ez_diag_warn('_decode_handoff_frame_from_accum:2379', _ez_diag_err)
            mf_aligned = None
            if isinstance(master_first_frame, torch.Tensor) and master_first_frame.ndim == 4 and master_first_frame.numel() > 16:
                try:
                    mf_raw = master_first_frame[-1:, :, :, :3].detach().cpu().float()
                    if int(mf_raw.shape[1]) != int(dec.shape[1]) or int(mf_raw.shape[2]) != int(dec.shape[2]):
                        mf_aligned = comfy.utils.common_upscale(mf_raw.movedim(-1, 1), int(dec.shape[2]), int(dec.shape[1]), 'lanczos', 'center').movedim(1, -1)
                    else:
                        mf_aligned = mf_raw
                except Exception:
                    mf_aligned = None
            cont_mode_norm = str(continuity_mode or 'locked_stage_environment').strip().lower()
            w0_anchor = anatomical_zones.get('_ez_w0_rgb_anchor') if isinstance(anatomical_zones, dict) else None
            prev_anchor = anatomical_zones.get('_ez_prev_rgb_anchor') if isinstance(anatomical_zones, dict) else None
            has_prev_anchor = isinstance(prev_anchor, torch.Tensor) and prev_anchor.ndim == 4 and prev_anchor.numel() > 16
            has_w0_anchor = isinstance(w0_anchor, torch.Tensor) and w0_anchor.ndim == 4 and w0_anchor.numel() > 16
            w0_cand = w0_anchor if has_w0_anchor else mf_aligned
            if was_post_scenecut and not has_prev_anchor:
                ref_src = None
            elif (not was_post_scenecut) and isinstance(w0_cand, torch.Tensor):
                ref_src = w0_cand
            elif has_prev_anchor:
                ref_src = prev_anchor
            else:
                ref_src = None if win_rear_view else w0_cand
            if isinstance(ref_src, torch.Tensor):
                try:
                    import torch.nn.functional as F
                    rf = ref_src[-1:, :, :, :3].detach().cpu().float()
                    if int(rf.shape[1]) != int(dec.shape[1]) or int(rf.shape[2]) != int(dec.shape[2]):
                        rf = comfy.utils.common_upscale(rf.movedim(-1, 1), int(dec.shape[2]), int(dec.shape[1]), 'lanczos', 'center').movedim(1, -1)
                    dec_rgb = dec[:, :, :, :3].float()
                    dec_std_val = float(dec_rgb.std().item())
                    if dec_std_val < 0.012:
                        dec[:, :, :, :3] = rf.clone()
                        if isinstance(anatomical_zones, dict):
                            anatomical_zones['_ez_handoff_reanchored'] = True
                            anatomical_zones['_ez_flat_decode_reanchored'] = True
                    else:
                        luma_w = torch.tensor([0.299, 0.587, 0.114], dtype=dec_rgb.dtype, device=dec_rgb.device).view(1, 1, 1, 3)
                        d_y = (dec_rgb * luma_w).sum(dim=-1, keepdim=True)
                        r_y = (rf * luma_w).sum(dim=-1, keepdim=True)
                        d_y_m = d_y.mean(dim=(1, 2), keepdim=True)
                        r_y_m = r_y.mean(dim=(1, 2), keepdim=True)
                        d_y_s = torch.clamp(d_y.std(dim=(1, 2), keepdim=True), min=1e-04)
                        r_y_s = torch.clamp(r_y.std(dim=(1, 2), keepdim=True), min=1e-04)
                        d_chr = dec_rgb - d_y
                        r_chr = rf - r_y
                        d_chr_m = d_chr.mean(dim=(1, 2), keepdim=True)
                        r_chr_m = r_chr.mean(dim=(1, 2), keepdim=True)
                        d_chr_s = torch.clamp(d_chr.std(dim=(1, 2), keepdim=True), min=1e-04)
                        r_chr_s = torch.clamp(r_chr.std(dim=(1, 2), keepdim=True), min=1e-04)
                        luma_std_ratio = (
                            torch.clamp(r_y_s / d_y_s, 0.88, 1.12)
                            if (float(d_y_s.mean().item()) > 0.025 and float(r_y_s.mean().item()) > 0.025)
                            else torch.ones_like(d_y_s)
                        )
                        chr_std_ratio = (
                            torch.clamp(r_chr_s / d_chr_s, 0.90, 1.10)
                            if (float(d_chr_s.mean().item()) > 0.015 and float(r_chr_s.mean().item()) > 0.015)
                            else torch.ones_like(d_chr_s)
                        )
                        luma_delta = torch.clamp(r_y_m - d_y_m, -0.035, 0.035) * 0.55
                        chr_delta = torch.clamp(r_chr_m - d_chr_m, -0.025, 0.025) * 0.50
                        y_corr = (d_y - d_y_m) * (1.0 + (luma_std_ratio - 1.0) * 0.45) + d_y_m + luma_delta
                        chr_corr = (d_chr - d_chr_m) * (1.0 + (chr_std_ratio - 1.0) * 0.40) + d_chr_m + chr_delta
                        dec[:, :, :, :3] = torch.clamp(y_corr + chr_corr, 0.0, 1.0)
                except Exception as _ez_diag_err:
                    _ez_diag_warn('_decode_handoff_frame_from_accum:2447', _ez_diag_err)
            if isinstance(anatomical_zones, dict):
                anatomical_zones['_ez_prev_rgb_anchor'] = dec[:, :, :, :3].detach().cpu().clone()
            comfy.model_management.soft_empty_cache()
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
            return dec
    except Exception as dec_exc:
        print(f'[EZ-SAMPLER-07] Handoff frame decode notice: {dec_exc}')
        return None
    return None

_EXTERIOR_NON_CHAR_PROMPT_REGEX = re.compile(
    r'(?i)\b(?:'
    r'aerial\s+(?:tracking|pursuit|drone|establishing|wide|shot|view)|'
    r'high[\s-]+altitude\s+(?:aerial|pursuit|tracking|traffic|corridor|skyway)|'
    r'drone\s+(?:tracking|pursuit|establishing|wide|shot)|'
    r'extreme\s+wide\s+(?:establishing|aerial|exterior|cityscape)|'
    r'zero\s+foreground\s+human\s+limbs|'
    r'enclosed\s+exterior\s+chassis|'
    r'sealed\s+(?:tinted|reflective)\s+canopy'
    r')\b'
)
_FOREGROUND_CHAR_OVERRIDE_REGEX = re.compile(
    r'(?i)\b(?:'
    r'medium[\s-]+close|close[\s-]+up|over[\s-]+the[\s-]+shoulder|'
    r'speaking|singing|lip[\s-]*sync|cockpit\s+interior|cabin\s+interior|'
    r'behind\s+the\s+steering\s+wheel|hands?\s+on\s+(?:the\s+)?(?:yoke|controls|wheel)'
    r')\b'
)

def _is_exterior_non_character_window_prompt(prompt_txt: str) -> bool:
    s = str(prompt_txt or '').strip()
    if not s or not _EXTERIOR_NON_CHAR_PROMPT_REGEX.search(s):
        return False
    lead_clause = s[:360]
    if _FOREGROUND_CHAR_OVERRIDE_REGEX.search(lead_clause) and 'zero foreground human limbs' not in s.lower():
        return False
    return True

def _strip_scenecut_leadin_transition_clause(txt: str) -> str:
    s_clean = str(txt or '').strip()
    if not s_clean:
        return s_clean
    s_clean = re.sub(
        r'(?i)^\s*(?:continuing\s+(?:seamlessly\s+)?from\s+shot\s+\d+\s*,\s*)?(?:the\s+camera\s+(?:cuts|shifts|switches|transitions|snaps|jumps|moves|pushes|pulls|zooms)\s+(?:immediately\s+|sharply\s+|abruptly\s+|directly\s+)?(?:in\s+)?to\s+|(?:hard|smash|abrupt|quick|sharp)?\s*cut\s+to\s+)',
        '',
        s_clean,
    ).strip()
    s_clean = re.sub(r'(?i)^\s*continuing\s+(?:seamlessly\s+)?from\s+shot\s+\d+\s*,\s*', '', s_clean).strip()
    if s_clean and s_clean[0].islower():
        s_clean = s_clean[0].upper() + s_clean[1:]
    return s_clean

def _rebuild_window_h3_conditioning(cont_ctx: dict, handoff_img, cur_len: int, t_start: int, total_t: int, is_editorial_scenecut: bool=False, allow_ref2va_cut: bool=True, post_rear_reentry: bool=False):
    if not isinstance(cont_ctx, dict):
        return (None, None, None, None)
    video_clip = cont_ctx.get('video_clip')
    video_vae = cont_ctx.get('video_vae')
    audio_vae = cont_ctx.get('audio_vae')
    video_arch = str(cont_ctx.get('video_arch', 'minimax_h3') or 'minimax_h3').lower()
    if video_clip is None or video_vae is None:
        return (None, None, None, None)
    try:
        comfy.model_management.soft_empty_cache()
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        w = max(64, int(round(float(cont_ctx.get('width', 736) or 736) / 32.0) * 32))
        h = max(64, int(round(float(cont_ctx.get('height', 512) or 512) / 32.0) * 32))
        prod_mode = str(cont_ctx.get('production_mode', 'I2VA') or 'I2VA')
        cont_mode_win = str(cont_ctx.get('resolved_scene_continuity_mode', 'locked_stage_environment') or 'locked_stage_environment').strip().lower()
        act_list = cont_ctx.get('act_prompts') if isinstance(cont_ctx.get('act_prompts'), list) else []
        if act_list and int(t_start) < len(act_list):
            act_str = str(act_list[max(0, int(t_start))] or '').strip()
        elif act_list:
            act_str = str(act_list[-1] or '').strip()
        else:
            act_str = str(cont_ctx.get('timeline_prompt', '') or '').strip()
        win_scales_list = cont_ctx.get('window_shot_scales') if isinstance(cont_ctx.get('window_shot_scales'), list) else []
        cur_win_scale = str(win_scales_list[int(t_start)] or '').strip() if 0 <= int(t_start) < len(win_scales_list) else ''
        is_non_char_win = (cur_win_scale in ('exterior_vehicle_or_aerial', 'environment_cutaway')) or _is_exterior_non_character_window_prompt(act_str)
        state_shift_flags = cont_ctx.get('window_state_shift_flags') if isinstance(cont_ctx.get('window_state_shift_flags'), list) else []
        win_state_shifted = bool(state_shift_flags[int(t_start)]) if (1 <= int(t_start) < len(state_shift_flags)) else False
        rear_flags_cond = cont_ctx.get('window_rear_view_flags') if isinstance(cont_ctx.get('window_rear_view_flags'), list) else []
        cur_win_rear_cond = bool(rear_flags_cond[int(t_start)]) if (0 <= int(t_start) < len(rear_flags_cond)) else False
        vl_handoff_flags = cont_ctx.get('window_vl_handoff_flags') if isinstance(cont_ctx.get('window_vl_handoff_flags'), list) else None
        if vl_handoff_flags is not None and (1 <= int(t_start) < len(vl_handoff_flags)):
            win_vl_state_shifted = bool(vl_handoff_flags[int(t_start)]) or bool(cur_win_rear_cond)
        elif int(t_start) >= 1:
            act_body_vl = re.sub(r'(?is)\[Constraints\].*$', ' ', act_str.split('[Continuity', 1)[0])
            act_body_vl = re.sub(r'(?i)\b(?:unless\s+(?:explicitly\s+)?(?:removed|adjusted|taken\s+off)|without\s+removing|never\s+removed|zero\s+wardrobe)\b', ' ', act_body_vl)
            win_vl_state_shifted = bool(cur_win_rear_cond) or bool(re.search(
                r'(?i)\b(?:kneels?\s+down|drops?\s+to\s+(?:her|his|their)\s+knees|crouches?\s+down|sits?\s+down|lies?\s+(?:down|back)|reclines?|turns?\s+around|turning\s+around|spins?\s+around|walks?\s+away|rear[-\s]?view|from\s+behind|unbuttons?|unzips?|takes?\s+off\s+(?:her|his|their)|slips?\s+off\s+(?:her|his|their)|pulls?\s+(?:off|down)\s+(?:her|his|their)|removes?\s+(?:her|his|their)|undress(?:es|ing)?|klär\s+av|tar\s+av|established\s+(?:intimate\s+|graceful\s+)?close[-\s]?up|same\s+unbroken\s+close[-\s]?up|steady\s+unbroken\s+close[-\s]?up|zero\s+unrequested\s+zoom[-\s]?out)\b',
                str(act_str or ''),
            ))
        else:
            win_vl_state_shifted = False
        seen_rear_prior_cond = any((bool(rear_flags_cond[ri]) for ri in range(0, min(int(t_start), len(rear_flags_cond)))))
        eff_post_rear_reentry = bool(post_rear_reentry or (int(t_start) >= 1 and seen_rear_prior_cond and (not cur_win_rear_cond) and (not is_editorial_scenecut) and (not is_non_char_win)))
        frame_in = None
        if (not is_editorial_scenecut) and isinstance(handoff_img, torch.Tensor) and handoff_img.ndim == 4:
            nchw_all = handoff_img[-1:, :, :, :3].movedim(-1, 1)
            frame_in = comfy.utils.common_upscale(nchw_all, w, h, 'lanczos', 'center').movedim(1, -1).detach().cpu()
        master_kf_in = cont_ctx.get('first_frame_in')
        if isinstance(master_kf_in, torch.Tensor) and master_kf_in.ndim == 4:
            nchw_m = master_kf_in[-1:, :, :, :3].movedim(-1, 1)
            master_kf_in = comfy.utils.common_upscale(nchw_m, w, h, 'lanczos', 'center').movedim(1, -1).detach().cpu()
        else:
            master_kf_in = None
        if int(t_start) >= 1 and (not is_editorial_scenecut) and isinstance(frame_in, torch.Tensor) and isinstance(master_kf_in, torch.Tensor) and frame_in.shape == master_kf_in.shape:
            try:
                fh_c, fw_c = int(frame_in.shape[1]), int(frame_in.shape[2])
                cy0, cy1 = max(0, fh_c // 8), max(1, fh_c - fh_c // 8)
                cx0, cx1 = max(0, fw_c // 8), max(1, fw_c - fw_c // 8)
                pose_l1 = float((frame_in[:, cy0:cy1, cx0:cx1, :3].float() - master_kf_in[:, cy0:cy1, cx0:cx1, :3].float()).abs().mean().item())
                if pose_l1 >= 0.032:
                    win_state_shifted = True
                vl_l1_thr = 0.115 if re.search(r'(?i)\b(?:close[-\s]?up|push[-\s]?in|dolly[-\s]?in|zoom[-\s]?in)\b', str(act_str or '')) else 0.165
                if pose_l1 >= vl_l1_thr:
                    win_vl_state_shifted = True
            except Exception as _ez_diag_err:
                _ez_diag_warn('_rebuild_window_h3_conditioning:2569', _ez_diag_err)
        r2_in = cont_ctx.get('r2_in')
        r3_in = cont_ctx.get('r3_in')
        r4_in = cont_ctx.get('r4_in')
        pro_routing = cont_ctx.get('pro_speaker_routing') if isinstance(cont_ctx.get('pro_speaker_routing'), dict) else {}
        if bool(pro_routing.get('active', False)) and bool(pro_routing.get('has_second_person_ref', False)) and isinstance(r2_in, torch.Tensor) and r2_in.ndim == 4:
            win_sp_ids = pro_routing.get('window_speaker_ids') if isinstance(pro_routing.get('window_speaker_ids'), list) else []
            cut_indices = pro_routing.get('scenecut_window_indices') if isinstance(pro_routing.get('scenecut_window_indices'), list) else []
            cur_sp_id = int(win_sp_ids[int(t_start)]) if 0 <= int(t_start) < len(win_sp_ids) else 0
            is_pro_cut = int(t_start) in cut_indices
            if cur_sp_id == 1:
                nchw_r2 = r2_in[-1:, :, :, :3].movedim(-1, 1)
                r2_scaled = comfy.utils.common_upscale(nchw_r2, w, h, 'lanczos', 'center').movedim(1, -1).detach().cpu()
                master_kf_in = r2_scaled
                if (not is_editorial_scenecut) and (is_pro_cut or frame_in is None):
                    frame_in = r2_scaled
            elif cur_sp_id == 0 and is_pro_cut and (not is_editorial_scenecut) and isinstance(master_kf_in, torch.Tensor):
                frame_in = master_kf_in
        pre_cache = cont_ctx.get('pre_encoded_clip_cache') if isinstance(cont_ctx.get('pre_encoded_clip_cache'), dict) else {}

        class _CachedClipProxy:

            def __init__(self, real_clip, cache_map, master_kf_tensor=None, handoff_kf_tensor=None):
                self._real = real_clip
                self._cache = cache_map
                self._master_kf = master_kf_tensor
                self._handoff_kf = handoff_kf_tensor if isinstance(handoff_kf_tensor, torch.Tensor) else master_kf_tensor
                self._pending_cache_key = None
                self._last_key_str = None
                self._last_tok_kwargs = {}

            def tokenize(self, text, **kwargs):
                key_str = str(text or '').strip()
                self._last_key_str = key_str
                win_act_key = f'__EZ_WIN_ACT_{max(0, int(t_start))}__'
                handoff_shifted = False
                if int(t_start) >= 1 and (not is_editorial_scenecut) and isinstance(self._handoff_kf, torch.Tensor):
                    if prod_mode.startswith('REF2VA'):
                        handoff_shifted = True
                    elif cont_mode_win != 'locked_stage_environment' or (not isinstance(self._master_kf, torch.Tensor)) or is_non_char_win or win_vl_state_shifted:
                        handoff_shifted = True
                    else:
                        handoff_shifted = False
                if (not is_editorial_scenecut) and (not handoff_shifted) and (not eff_post_rear_reentry) and cont_mode_win == 'locked_stage_environment' and key_str in self._cache:
                    self._pending_cache_key = None
                    return {'__ez_cached_key__': key_str}
                if key_str == act_str or (act_str and act_str in key_str):
                    if is_editorial_scenecut:
                        cand_keys = (f'{win_act_key}_scenecut',)
                    elif eff_post_rear_reentry:
                        cand_keys = (f'{win_act_key}_reentry',)
                    elif handoff_shifted or cont_mode_win != 'locked_stage_environment':
                        cand_keys = (f'{win_act_key}_rolling',)
                    elif int(t_start) >= 1:
                        cand_keys = (win_act_key, act_str)
                    else:
                        cand_keys = (win_act_key, act_str, '__EZ_WIN_ACT_0__', '__EZ_MASTER_KF_COND__')
                    for fallback_k in cand_keys:
                        if fallback_k in self._cache:
                            self._pending_cache_key = None
                            return {'__ez_cached_key__': fallback_k}
                tok_kw = dict(kwargs)
                has_img = any((k in tok_kw and tok_kw[k] is not None for k in ('images', 'image', 'vl_images')))
                is_pure_aux_text = (not has_img) and bool(key_str) and (key_str != act_str) and not (act_str and act_str in key_str)
                if is_pure_aux_text:
                    pure_k = f'__EZ_PURE_TEXT__::{key_str}'
                    if pure_k in self._cache:
                        self._pending_cache_key = None
                        return {'__ez_cached_key__': pure_k}
                    if key_str in self._cache:
                        self._pending_cache_key = None
                        return {'__ez_cached_key__': key_str}
                if has_img and (not prod_mode.startswith('REF2VA')):
                    if is_editorial_scenecut:
                        # Prefer tight face identity crop on FL2VA character cuts so Frame 0's street/room background NEVER leaks into the new scene
                        fc_vl = cont_ctx.get('anat_face_crop')
                        if (not is_non_char_win) and isinstance(fc_vl, torch.Tensor) and fc_vl.ndim == 4 and fc_vl.numel() > 16:
                            target_vl_img = fc_vl
                        else:
                            target_vl_img = self._master_kf
                    elif cont_mode_win == 'locked_stage_environment' and (not is_non_char_win) and (self._master_kf is not None):
                        target_vl_img = self._master_kf if eff_post_rear_reentry else (self._handoff_kf if (win_vl_state_shifted and self._handoff_kf is not None) else self._master_kf)
                    else:
                        use_handoff_vl = (handoff_shifted or int(t_start) >= 1) and (self._handoff_kf is not None) and (not eff_post_rear_reentry)
                        target_vl_img = self._handoff_kf if use_handoff_vl else self._master_kf
                    if target_vl_img is not None:
                        for img_k in ('images', 'image', 'vl_images'):
                            if img_k in tok_kw and tok_kw[img_k] is not None:
                                tok_kw[img_k] = [target_vl_img] if isinstance(tok_kw[img_k], (list, tuple)) else target_vl_img
                self._last_tok_kwargs = dict(tok_kw)
                if key_str == act_str or (act_str and act_str in key_str):
                    if is_editorial_scenecut:
                        self._pending_cache_key = f'{win_act_key}_scenecut'
                    elif eff_post_rear_reentry:
                        self._pending_cache_key = f'{win_act_key}_reentry'
                    elif handoff_shifted or cont_mode_win != 'locked_stage_environment':
                        self._pending_cache_key = f'{win_act_key}_rolling'
                    else:
                        self._pending_cache_key = win_act_key
                elif is_pure_aux_text:
                    self._pending_cache_key = f'__EZ_PURE_TEXT__::{key_str}'
                else:
                    self._pending_cache_key = f'{key_str}_rolling_{max(0, int(t_start))}' if handoff_shifted else key_str
                return self._real.tokenize(text, **tok_kw)

            def encode_from_tokens_scheduled(self, tokens, **kwargs):
                if isinstance(tokens, dict) and '__ez_cached_key__' in tokens:
                    cached_cond = self._cache.get(tokens['__ez_cached_key__'])
                    if isinstance(cached_cond, list):
                        cloned = []
                        for item in cached_cond:
                            if isinstance(item, (list, tuple)) and len(item) >= 2:
                                t_c = item[0].clone() if isinstance(item[0], torch.Tensor) else item[0]
                                m_c = {mk: mv.clone() if isinstance(mv, torch.Tensor) else mv for (mk, mv) in (item[1].items() if isinstance(item[1], dict) else [])}
                                cloned.append([t_c, m_c])
                            else:
                                cloned.append(item)
                        return cloned
                encoded_res = self._real.encode_from_tokens_scheduled(tokens, **kwargs)
                if self._pending_cache_key and isinstance(encoded_res, list):
                    cpu_cached = [[it[0].detach().cpu() if isinstance(it[0], torch.Tensor) else it[0], {mk: _offload_completed_chunk_to_cpu(mv) for (mk, mv) in (it[1].items() if isinstance(it[1], dict) else [])}] if isinstance(it, (list, tuple)) and len(it) >= 2 else it for it in encoded_res]
                    self._cache[self._pending_cache_key] = cpu_cached
                    if int(t_start) <= 0 and cont_mode_win == 'locked_stage_environment' and self._last_key_str:
                        self._cache[self._last_key_str] = cpu_cached
                    if int(t_start) <= 0 and cont_mode_win == 'locked_stage_environment' and (self._last_key_str == act_str or (act_str and act_str in str(self._last_key_str or ''))):
                        self._cache['__EZ_MASTER_KF_COND__'] = cpu_cached
                        self._cache['__EZ_WIN_ACT_0__'] = cpu_cached
                        if len(act_list) >= 2:
                            for (act_i, raw_act_p) in enumerate(act_list):
                                cand_raw = str(raw_act_p or '').strip()
                                w_key = f'__EZ_WIN_ACT_{act_i}__'
                                if not cand_raw or w_key in self._cache:
                                    continue
                                try:
                                    cand_txt = self._last_key_str.replace(act_str, cand_raw, 1) if (act_str and act_str in str(self._last_key_str or '')) else cand_raw
                                    sub_tok = self._real.tokenize(cand_txt, **self._last_tok_kwargs)
                                    sub_enc = self._real.encode_from_tokens_scheduled(sub_tok, **kwargs)
                                    if isinstance(sub_enc, list):
                                        sub_cpu = [[it[0].detach().cpu() if isinstance(it[0], torch.Tensor) else it[0], {mk: _offload_completed_chunk_to_cpu(mv) for (mk, mv) in (it[1].items() if isinstance(it[1], dict) else [])}] if isinstance(it, (list, tuple)) and len(it) >= 2 else it for it in sub_enc]
                                        self._cache[w_key] = sub_cpu
                                        self._cache[cand_raw] = sub_cpu
                                        self._cache[cand_txt] = sub_cpu
                                except Exception as _ez_diag_err:
                                    _ez_diag_warn('encode_from_tokens_scheduled:2712', _ez_diag_err)
                    self._pending_cache_key = None
                return encoded_res

            def __getattr__(self, name):
                return getattr(self._real, name)
        clip_proxy = _CachedClipProxy(video_clip, pre_cache, master_kf_tensor=master_kf_in, handoff_kf_tensor=frame_in)
        if video_arch == 'minimax_h3':
            win_pixel_frames = _snap_h3_window_frames(int(cur_len) if int(cur_len) >= 22 else _h3_tokens_to_frames(int(cur_len)))
        else:
            win_pixel_frames = int(cur_len) if int(cur_len) >= 65 else max(5, (int(cur_len) - 1) * 4 + 1)
            win_pixel_frames = max(5, (win_pixel_frames - 1) // 4 * 4 + 1)
        win_motion_mode = str(cont_ctx.get('motion_physics_mode', 'natural_organic') or 'natural_organic')
        win_motion_str = float(cont_ctx.get('motion_transfer_strength', 0.65) or 0.65)
        win_is_nsfw = bool(cont_ctx.get('is_nsfw', True))
        prev_zones_pre = cont_ctx.get('anatomical_latent_zones') if isinstance(cont_ctx.get('anatomical_latent_zones'), dict) else None
        if isinstance(prev_zones_pre, dict):
            prev_zones_pre['_ez_non_character_window'] = bool(is_non_char_win)
            if is_editorial_scenecut:
                prev_zones_pre['_ez_ever_scenecut'] = True
        if isinstance(frame_in, torch.Tensor) and frame_in.ndim == 4:
            try:
                from .engine_ez_04_cinematrix_krea2_sampler import compute_downscaled_latent_anatomy_zones
                prev_zones = cont_ctx.get('anatomical_latent_zones') if isinstance(cont_ctx.get('anatomical_latent_zones'), dict) else {}
                prev_reanchored = bool(prev_zones.get('_ez_handoff_reanchored', False))
                prev_ever_cut = bool(prev_zones.get('_ez_ever_scenecut', False)) or bool(is_editorial_scenecut)
                master_rgb_stats = prev_zones.get('zone_rgb_stats')
                master_hf_stats = prev_zones.get('zone_hf_stats')
                master_face_crop = prev_zones.get('face_crop_bhwc')
                master_torso_crop = prev_zones.get('torso_crop_bhwc')
                master_pelvic_crop = prev_zones.get('pelvic_crop_bhwc')
                new_zones = compute_downscaled_latent_anatomy_zones(frame_in, max(8, h // 16), max(8, w // 16))
                if isinstance(new_zones, dict):
                    new_zones['_ez_handoff_reanchored'] = prev_reanchored
                    new_zones['_ez_ever_scenecut'] = prev_ever_cut
                    new_zones['_ez_non_character_window'] = bool(is_non_char_win)
                    if not (prev_ever_cut or prev_reanchored or is_non_char_win):
                        if isinstance(master_rgb_stats, dict):
                            new_zones['zone_rgb_stats'] = master_rgb_stats
                        if isinstance(master_hf_stats, dict):
                            new_zones['zone_hf_stats'] = master_hf_stats
                        if isinstance(master_face_crop, torch.Tensor):
                            new_zones['face_crop_bhwc'] = master_face_crop
                        if isinstance(master_torso_crop, torch.Tensor):
                            new_zones['torso_crop_bhwc'] = master_torso_crop
                        if isinstance(master_pelvic_crop, torch.Tensor):
                            new_zones['pelvic_crop_bhwc'] = master_pelvic_crop
                    cont_ctx['anatomical_latent_zones'] = new_zones
            except Exception as _ez_diag_err:
                _ez_diag_warn('_rebuild_window_h3_conditioning:2761', _ez_diag_err)
        from .engine_ez_06_cinematrix_video_director import project_video_kinematic_conditioning, _resolve_window_fl2va_start_mid_end
        relay_anchors = cont_ctx.get('keyframe_relay_anchors') if isinstance(cont_ctx.get('keyframe_relay_anchors'), list) else []
        (win_start_kf, win_mid_kf, win_end_kf) = _resolve_window_fl2va_start_mid_end(
            relay_anchors,
            seg_idx=int(t_start),
            total_wins=int(total_t),
            handoff_img=frame_in if frame_in is not None else master_kf_in,
        )
        has_explicit_fl2va_end = bool(cont_ctx.get('has_explicit_fl2va_end', False)) and (not is_editorial_scenecut)
        eff_start_in = None if is_editorial_scenecut else (frame_in if frame_in is not None else (win_start_kf if win_start_kf is not None else master_kf_in))
        use_dual_anchor_win = bool(has_explicit_fl2va_end) and (not is_editorial_scenecut)
        eff_end_in = (win_end_kf if win_end_kf is not None else (master_kf_in if master_kf_in is not None else eff_start_in)) if (eff_start_in is not None and use_dual_anchor_win) else None
        if video_arch in ('wan22', 'wan21'):
            import comfy_extras.nodes_wan as nodes_wan
            pos_raw = clip_proxy.encode_from_tokens_scheduled(clip_proxy.tokenize(act_str))
            neg_str = str(cont_ctx.get('negative_prompt', '') or '').strip()
            neg_raw = clip_proxy.encode_from_tokens_scheduled(clip_proxy.tokenize(neg_str))
            (pos_raw, neg_raw) = project_video_kinematic_conditioning(
                video_clip,
                pos_raw,
                neg_raw,
                motion_physics_mode=win_motion_mode,
                motion_strength=win_motion_str,
                video_arch=video_arch,
                is_nsfw=win_is_nsfw,
            )
            if video_arch == 'wan22' and hasattr(nodes_wan, 'Wan22ImageToVideoLatent'):
                wan_lat = nodes_wan.Wan22ImageToVideoLatent.execute(video_vae, w, h, win_pixel_frames, 1, eff_start_in)[0]
                return (pos_raw, neg_raw, _offload_completed_chunk_to_cpu(wan_lat['samples']), wan_lat.get('noise_mask'))
            elif hasattr(nodes_wan, 'WanImageToVideo'):
                wan_res = nodes_wan.WanImageToVideo.execute(pos_raw, neg_raw, video_vae, w, h, win_pixel_frames, 1, eff_start_in, eff_end_in)
                w_d = wan_res[2]
                return (wan_res[0], wan_res[1], _offload_completed_chunk_to_cpu(w_d['samples']), w_d.get('noise_mask'))
        from comfy_extras.nodes_minimax_h3 import MiniMaxH3ImageToVideo
        h3_res = None
        used_fallback_kf_for_cut = False
        if 'has_true_ref2va_unet' in cont_ctx:
            has_true_ref2va_ctx = bool(cont_ctx.get('has_true_ref2va_unet', False))
        else:
            cand_r_ctx = cont_ctx.get('video_model_ref2va')
            r_opts_ctx = getattr(cand_r_ctx, 'model_options', {}) if cand_r_ctx is not None and isinstance(getattr(cand_r_ctx, 'model_options', None), dict) else {}
            d_spec_ctx = r_opts_ctx.get('ez_deferred_ref2va_spec') if isinstance(r_opts_ctx.get('ez_deferred_ref2va_spec'), dict) else {}
            r_name_ctx = str(d_spec_ctx.get('ref_path') or r_opts_ctx.get('ez_unet_name') or '').strip().lower()
            has_true_ref2va_ctx = (cand_r_ctx is not None) and (any(tok in r_name_ctx for tok in ('ref2va', 'r2va', 'ref_to_video', 'reference')) and ('fl2va' not in r_name_ctx) if r_name_ctx else True)
        can_use_ref2va_cut = bool(allow_ref2va_cut) and is_editorial_scenecut and has_true_ref2va_ctx and (cont_ctx.get('video_model_ref2va') is not None or prod_mode.startswith('REF2VA')) and (audio_vae is not None)
        can_use_ref2va_reentry = bool(allow_ref2va_cut) and eff_post_rear_reentry and has_true_ref2va_ctx and (cont_ctx.get('video_model_ref2va') is not None or prod_mode.startswith('REF2VA')) and (audio_vae is not None) and isinstance(eff_start_in, torch.Tensor) and isinstance(master_kf_in, torch.Tensor)
        if ((prod_mode.startswith('REF2VA') and has_true_ref2va_ctx) or can_use_ref2va_cut or can_use_ref2va_reentry) and audio_vae is not None:
            try:
                from comfy_extras.nodes_minimax_h3 import MiniMaxH3ReferenceToVideo
                def _norm_ref_hw(im_t):
                    if not isinstance(im_t, torch.Tensor) or im_t.ndim != 4:
                        return None
                    if int(im_t.shape[1]) == h and int(im_t.shape[2]) == w and int(im_t.shape[3]) == 3:
                        return im_t[-1:, :, :, :3].detach().cpu()
                    nchw_r = im_t[-1:, :, :, :3].movedim(-1, 1)
                    return comfy.utils.common_upscale(nchw_r, w, h, 'lanczos', 'center').movedim(1, -1).detach().cpu()
                anat_torso_win = cont_ctx.get('anat_torso_crop')
                eff_outfit_ref_win = (
                    anat_torso_win
                    if (isinstance(anat_torso_win, torch.Tensor) and anat_torso_win.ndim == 4 and isinstance(r3_in, torch.Tensor))
                    else (None if isinstance(master_kf_in, torch.Tensor) else r3_in)
                )
                eff_loc_ref_win = (
                    r4_in
                    if (is_non_char_win or (not isinstance(master_kf_in, torch.Tensor) and not isinstance(eff_start_in, torch.Tensor)))
                    else None
                )
                if is_editorial_scenecut:
                    cut_candidates = (r4_in, master_kf_in) if (is_non_char_win and isinstance(r4_in, torch.Tensor)) else (master_kf_in, r2_in, eff_outfit_ref_win)
                    raw_refs = [im for im in cut_candidates if isinstance(im, torch.Tensor)]
                else:
                    raw_refs = [eff_start_in]
                    if int(t_start) > 0 and ((not win_state_shifted) or eff_post_rear_reentry) and isinstance(master_kf_in, torch.Tensor):
                        raw_refs.append(master_kf_in)
                    for extra_r in (r2_in, eff_outfit_ref_win, eff_loc_ref_win):
                        if isinstance(extra_r, torch.Tensor):
                            raw_refs.append(extra_r)
                ref_list = [rn for rn in (_norm_ref_hw(im) for im in raw_refs) if isinstance(rn, torch.Tensor)]
                ref_batch = torch.cat(ref_list, dim=0) if ref_list else None
                cut_ref_act_clean = _strip_scenecut_leadin_transition_clause(act_str) if is_editorial_scenecut else act_str
                if is_editorial_scenecut and is_non_char_win:
                    eff_ref_act = (
                        f"Adopt ONLY the exact visual medium, rendering aesthetic, linework/shading style, and color palette from <Picture 1> without depicting the reference character's standing body, legs, face, or handheld props in this exterior wide/aerial scene: {cut_ref_act_clean}"
                    )
                elif eff_post_rear_reentry and len(ref_list) >= 2:
                    eff_ref_act = (
                        f"<Picture 1> anchors the seamless starting body posture and current lower-body state at frame 0, while <Picture 2> strictly locks 100% of the character's exact frontal face, non-morphed ethnicity, eye geometry, iris color, eyeglasses, tattoos, hair, and upper top as the character faces the camera: {act_str}"
                    )
                else:
                    eff_ref_act = (
                        f'<Picture 1> (from [Shot 1]) is referenced ONLY for character identity, attire, and exact visual rendering medium — opening frame begins immediately in this new camera framing and composition: {cut_ref_act_clean}'
                        if (is_editorial_scenecut and '<picture 1>' not in cut_ref_act_clean.lower())
                        else cut_ref_act_clean
                    )
                h3_res = MiniMaxH3ReferenceToVideo.execute(clip_proxy, video_vae, audio_vae, eff_ref_act, w, h, win_pixel_frames, 'match', ref_batch, None, None, None)
            except Exception:
                h3_res = None
        unbind_cut_f0_lock = False
        if h3_res is None:
            if is_editorial_scenecut:
                cut_fl_act_clean = _strip_scenecut_leadin_transition_clause(act_str)
                if isinstance(master_kf_in, torch.Tensor):
                    try:
                        if is_non_char_win:
                            eff_cut_act = (
                                f"Adopt ONLY the exact visual medium, rendering aesthetic, linework/shading style, and color palette from the reference image without depicting the reference character's standing body, legs, face, or handheld props in this exterior wide/aerial scene: {cut_fl_act_clean}"
                                if 'without depicting the reference character' not in cut_fl_act_clean.lower()
                                else cut_fl_act_clean
                            )
                        else:
                            eff_cut_act = (
                                f'Immediate hard-cut opening frame already composed in the new camera framing below (do NOT start from or repeat the reference image pose or wide layout; preserve ONLY character identity, hair, attire, and exact visual rendering medium from the reference image): {cut_fl_act_clean}'
                                if 'immediate hard-cut opening frame' not in cut_fl_act_clean.lower()
                                else cut_fl_act_clean
                            )
                        cut_id_ref_img = master_kf_in
                        if not is_non_char_win:
                            fc_cut_07 = cont_ctx.get('anat_face_crop')
                            if isinstance(fc_cut_07, torch.Tensor) and fc_cut_07.ndim == 4 and fc_cut_07.numel() > 16:
                                cut_id_ref_img = fc_cut_07
                        h3_res = MiniMaxH3ImageToVideo.execute(clip_proxy, video_vae, eff_cut_act, w, h, win_pixel_frames, cut_id_ref_img, None)
                        if h3_res is not None:
                            unbind_cut_f0_lock = True
                    except Exception:
                        h3_res = None
                if h3_res is None:
                    try:
                        h3_res = MiniMaxH3ImageToVideo.execute(clip_proxy, video_vae, act_str, w, h, win_pixel_frames, None, None)
                    except Exception:
                        h3_res = None
                if h3_res is None and isinstance(master_kf_in, torch.Tensor):
                    used_fallback_kf_for_cut = True
                    h3_res = MiniMaxH3ImageToVideo.execute(clip_proxy, video_vae, act_str, w, h, win_pixel_frames, master_kf_in, None)
            else:
                h3_res = MiniMaxH3ImageToVideo.execute(clip_proxy, video_vae, act_str, w, h, win_pixel_frames, eff_start_in, eff_end_in)
        pos_c = h3_res[0]
        lat_d = h3_res[1]
        lat_s = lat_d['samples'] if isinstance(lat_d, dict) and 'samples' in lat_d else lat_d
        n_mask = lat_d.get('noise_mask') if isinstance(lat_d, dict) else None
        if unbind_cut_f0_lock:
            if isinstance(pos_c, list):
                pos_c = [
                    [it[0], {mk: mv for (mk, mv) in (it[1].items() if isinstance(it[1], dict) else []) if mk != 'minimax_keyframes'}]
                    if isinstance(it, (list, tuple)) and len(it) >= 2 else it
                    for it in pos_c
                ]
            if hasattr(lat_s, 'tensors'):
                try:
                    from comfy.nested_tensor import NestedTensor
                    lat_s = NestedTensor([torch.zeros_like(t_sub) if isinstance(t_sub, torch.Tensor) else t_sub for t_sub in lat_s.tensors])
                except Exception as _ez_diag_err:
                    _ez_diag_warn('_rebuild_window_h3_conditioning:2913', _ez_diag_err)
            elif isinstance(lat_s, torch.Tensor):
                lat_s = torch.zeros_like(lat_s)
            n_mask = None
        if used_fallback_kf_for_cut and isinstance(n_mask, torch.Tensor) and n_mask.ndim == 5 and int(n_mask.shape[2]) >= 1:
            n_mask = n_mask.clone()
            n_mask[:, :, 0:1, :, :] = torch.clamp(n_mask[:, :, 0:1, :, :], min=0.92)
        if isinstance(n_mask, torch.Tensor) and n_mask.ndim == 5 and int(n_mask.shape[2]) >= 3 and eff_end_in is not None:
            n_mask = n_mask.clone()
            end_min_noise = 0.28 if has_explicit_fl2va_end else 0.45
            n_mask[:, :, -1:, :, :] = torch.clamp(n_mask[:, :, -1:, :, :], min=end_min_noise)
        if video_arch == 'minimax_h3':
            try:
                from comfy.nested_tensor import NestedTensor
                t_existing = list(lat_s.tensors) if hasattr(lat_s, 'tensors') else ([lat_s] if isinstance(lat_s, torch.Tensor) else [])
                if len(t_existing) == 1 and isinstance(t_existing[0], torch.Tensor):
                    vid_5d = t_existing[0]
                    aud_t_len = _h3_frames_to_audio_steps(win_pixel_frames)
                    aud_4d = torch.zeros((int(vid_5d.shape[0]), 32, 2, aud_t_len), dtype=vid_5d.dtype, device=vid_5d.device)
                    lat_s = NestedTensor([vid_5d, aud_4d])
                    if isinstance(n_mask, torch.Tensor):
                        am_4d = torch.ones((int(vid_5d.shape[0]), 1, 1, aud_t_len), dtype=n_mask.dtype, device=n_mask.device)
                        n_mask = NestedTensor([n_mask, am_4d])
            except Exception as _ez_diag_err:
                _ez_diag_warn('_rebuild_window_h3_conditioning:2937', _ez_diag_err)
        pos_meta = dict(pos_c[0][1]) if pos_c and len(pos_c[0]) > 1 and isinstance(pos_c[0][1], dict) else {}
        win_vocal_flags_rb = cont_ctx.get('window_vocal_flags')
        if not isinstance(win_vocal_flags_rb, list) or not win_vocal_flags_rb:
            try:
                from .engine_ez_06_cinematrix_video_director import _compute_window_vocal_flags
                s_cfg_rb = cont_ctx.get('suno_music_studio')
                ext_voc_rb = bool(isinstance(s_cfg_rb, dict) and s_cfg_rb.get('active') and s_cfg_rb.get('wants_lipsync', True))
                win_vocal_flags_rb = _compute_window_vocal_flags(
                    list(cont_ctx.get('act_prompts') or []),
                    is_vocal_scene=bool(cont_ctx.get('is_vocal_scene', False)),
                    audio_soundtrack_mode=str(cont_ctx.get('audio_soundtrack_mode', '') or ''),
                    has_continuous_external_vocals=ext_voc_rb,
                )
            except Exception:
                win_vocal_flags_rb = []
        win_is_vocal_rb = (
            bool(win_vocal_flags_rb[int(t_start)])
            if (isinstance(win_vocal_flags_rb, list) and 0 <= int(t_start) < len(win_vocal_flags_rb))
            else bool(cont_ctx.get('is_vocal_scene', False))
        )
        neg_str = str(cont_ctx.get('negative_prompt', '') or '').strip()
        if (not win_is_vocal_rb) and neg_str:
            try:
                from .engine_ez_06_cinematrix_video_director import _build_silent_window_negative_prompt
                neg_str = _build_silent_window_negative_prompt(neg_str)
            except Exception as _ez_diag_err:
                _ez_diag_warn('_rebuild_window_h3_conditioning:2964', _ez_diag_err)
        if is_non_char_win:
            ext_anti_limb = 'exposed human legs under vehicle, dangling legs beneath car or aircraft, person riding on roof of vehicle, giant human torso sticking out of vehicle roof, human limbs fused to vehicle hull, flying backwards'
            if 'exposed human legs under vehicle' not in neg_str.lower():
                neg_str = f'{neg_str}, {ext_anti_limb}'.strip(', ')
        if neg_str and (float(cont_ctx.get('active_cfg', 1.0)) > 1.001 or bool(cont_ctx.get('enable_nag', False))):
            try:
                from .engine_ez_02_cinematrix_qwenvl_timeline import sanitize_modern_dit_negative_prompt, _is_closeup_face_framing
                cam_z_win = str(cont_ctx.get('camera_zoom', '') or '')
                u_scene_win = str(cont_ctx.get('user_scene_input', '') or '')
                if _is_closeup_face_framing(cam_z_win, u_scene_win) and not re.search(r'(?i)\b(?:hands?|fingers?|arms?|legs?|feet|full[-\s]?body|standing|walking|dancing|holding|reaching|gesturing|händer|fingrar|armar|ben)\b', u_scene_win):
                    neg_str = re.sub(
                        r'(?i)\b(?:missing\s+arm|vanishing\s+limb|detached\s+hand|floating\s+hand|disconnected\s+limbs?|severed\s+limb|disappearing\s+limbs?|missing\s+limb|floating\s+body\s+part|fused\s+fingers|melted\s+hands|amorphous\s+lace\s+blob\s+hands|mutated\s+wrists|black\s+void\s+background|solid\s+black\s+background)\b\s*,?\s*',
                        '',
                        neg_str,
                    ).strip(' ,')
                neg_str = sanitize_modern_dit_negative_prompt(neg_str, strip_audio_video=False, strip_cjk=True, max_terms=64) or neg_str
            except Exception as _ez_diag_err:
                _ez_diag_warn('_rebuild_window_h3_conditioning:2982', _ez_diag_err)
            raw_neg = clip_proxy.encode_from_tokens_scheduled(clip_proxy.tokenize(neg_str))
            neg_c = [[item[0], {**pos_meta, **(dict(item[1]) if len(item) > 1 and isinstance(item[1], dict) else {})}] for item in raw_neg]
        else:
            neg_c = [[torch.zeros_like(t[0]), dict(t[1])] for t in pos_c]
        try:
            from .engine_ez_06_cinematrix_video_director import project_video_kinematic_conditioning
            (pos_c, neg_c) = project_video_kinematic_conditioning(
                video_clip,
                pos_c,
                neg_c,
                motion_physics_mode=win_motion_mode,
                motion_strength=win_motion_str,
                video_arch=video_arch,
                is_nsfw=win_is_nsfw,
            )
        except Exception as _ez_diag_err:
            _ez_diag_warn('_rebuild_window_h3_conditioning:2999', _ez_diag_err)
        if video_arch == 'minimax_h3' and not is_non_char_win:
            rm_bundle_win = cont_ctx.get('h3_refpack_bundle') or cont_ctx.get('h3_refmod_bundle')
            if isinstance(rm_bundle_win, dict) and (rm_bundle_win.get('latents') or rm_bundle_win.get('audio_latent') is not None):
                try:
                    from .engine_ez_h3_refpack import inject_h3_refpacks_into_conditioning
                    rm_curve_win = str(rm_bundle_win.get('step_curve', 'constant') or 'constant')
                    raw_mm_win = list(rm_bundle_win.get('minimax_refs') or [])
                    has_frame_anchor_win = isinstance(eff_start_in, torch.Tensor) or isinstance(master_kf_in, torch.Tensor)
                    if has_frame_anchor_win and raw_mm_win:
                        filtered_mm_win = [
                            m for m in raw_mm_win
                            if not (isinstance(m, dict) and m.get('kind') != 'audio' and str(m.get('role') or '').lower() == 'location')
                        ]
                        # On continuation windows (t_start >= 1) with a live handoff frame, cap duplicate visual RefPack copies
                        # to 1 per unique slot so copies=3 never overpowers the overlap seam and causes a ghost-dissolve face jump.
                        if int(t_start) >= 1 and (not is_editorial_scenecut) and isinstance(frame_in, torch.Tensor):
                            dedup_mm_win = []
                            seen_slot_keys = set()
                            for m in filtered_mm_win:
                                if not isinstance(m, dict):
                                    continue
                                if m.get('kind') == 'audio':
                                    dedup_mm_win.append(m)
                                    continue
                                base_k = re.sub(r'__copy\d+$', '', str(m.get('key') or m.get('slot_label') or m.get('role') or ''))
                                if base_k in seen_slot_keys:
                                    continue
                                seen_slot_keys.add(base_k)
                                dedup_mm_win.append(m)
                            rm_mm_win = dedup_mm_win
                        else:
                            rm_mm_win = filtered_mm_win
                        rm_lats_win = [
                            m['latent'] for m in rm_mm_win
                            if isinstance(m, dict) and m.get('kind') != 'audio' and isinstance(m.get('latent'), torch.Tensor)
                        ]
                    else:
                        rm_mm_win = list(rm_bundle_win.get('minimax_refs') or []) if rm_bundle_win.get('minimax_refs') is not None else None
                        rm_lats_win = list(rm_bundle_win.get('latents') or [])
                    rm_aud_win = rm_bundle_win.get('audio_latent')
                    has_ded_voice_lora_win = bool((cont_ctx or {}).get('has_dedicated_voice_lora', False))
                    if (not win_is_vocal_rb) or has_ded_voice_lora_win:
                        if isinstance(rm_mm_win, list):
                            rm_mm_win = [m for m in rm_mm_win if not (isinstance(m, dict) and m.get('kind') == 'audio')]
                        rm_aud_win = None
                    if rm_lats_win or rm_aud_win is not None:
                        rm_mm_neg_win = [m for m in rm_mm_win if not (isinstance(m, dict) and m.get('kind') == 'audio')] if isinstance(rm_mm_win, list) else rm_mm_win
                        pos_c = inject_h3_refpacks_into_conditioning(
                            pos_c,
                            rm_lats_win,
                            step_curve=rm_curve_win,
                            is_video=True,
                            minimax_refs=rm_mm_win,
                            audio_latent=rm_aud_win,
                        )
                        # Keep RefPack/Sound Pack audio_latent out of neg_c so NAG/CFG sharpens rather than cancels voice identity
                        if rm_lats_win or rm_mm_neg_win:
                            neg_c = inject_h3_refpacks_into_conditioning(
                                neg_c,
                                rm_lats_win,
                                step_curve=rm_curve_win,
                                is_video=True,
                                minimax_refs=rm_mm_neg_win,
                                audio_latent=None,
                            )
                except Exception as _ez_diag_err:
                    _ez_diag_warn('_rebuild_window_h3_conditioning:3065', _ez_diag_err)
        lat_s_clean = _sanitize_minimax_patchify_tree(_offload_completed_chunk_to_cpu(lat_s))
        lat_v_clean = _unpack_av_tensors(lat_s_clean)[0]
        win_target_hw = (
            (int(lat_v_clean.shape[-2]), int(lat_v_clean.shape[-1]))
            if (isinstance(lat_v_clean, torch.Tensor) and lat_v_clean.ndim == 5 and int(lat_v_clean.shape[-2]) > 4 and int(lat_v_clean.shape[-1]) > 4)
            else None
        )
        pos_off = [[t[0].detach().cpu() if isinstance(t[0], torch.Tensor) else t[0], {mk: _offload_completed_chunk_to_cpu(mv) for (mk, mv) in (it_m.items() if isinstance(it_m, dict) else [])}] for (t, it_m) in ((it, it[1] if len(it) > 1 else {}) for it in pos_c)]
        neg_off = [[t[0].detach().cpu() if isinstance(t[0], torch.Tensor) else t[0], {mk: _offload_completed_chunk_to_cpu(mv) for (mk, mv) in (it_m.items() if isinstance(it_m, dict) else [])}] for (t, it_m) in ((it, it[1] if len(it) > 1 else {}) for it in neg_c)]
        out_tuple = (
            _sanitize_minimax_patchify_tree(pos_off, target_hw=win_target_hw),
            _sanitize_minimax_patchify_tree(neg_off, target_hw=win_target_hw),
            lat_s_clean,
            _align_noise_mask_to_target_hw(_offload_completed_chunk_to_cpu(n_mask), win_target_hw) if n_mask is not None else None,
        )
        comfy.model_management.soft_empty_cache()
        gc.collect()
        return out_tuple
    except Exception:
        return (None, None, None, None)

def _prism_extract_latent_channel_spectrum(kf_lat: torch.Tensor) -> dict:
    if not isinstance(kf_lat, torch.Tensor) or kf_lat.ndim != 5 or kf_lat.shape[2] < 1:
        return {}
    try:
        with torch.no_grad():
            f0 = kf_lat[0, :, 0, :, :].detach().cpu().float()
            c_dim = int(f0.shape[0])
            flat_c = f0.reshape(c_dim, -1)
            mean_c = flat_c.mean(dim=1, keepdim=True)
            centered = flat_c - mean_c
            u_mat, s_vec, _ = torch.linalg.svd(centered, full_matrices=False)
            n_pix = max(1.0, math.sqrt(float(flat_c.shape[1])))
            return {
                'u_basis': u_mat.detach().cpu(),
                'sigma_ref': (s_vec / n_pix).detach().cpu(),
                'mean_c': mean_c.detach().cpu(),
            }
    except Exception:
        return {}


def _prism_restore_latent_spectral_energy(v_frames: torch.Tensor, prism_spec: dict, blend_weight: float = 0.045) -> torch.Tensor:
    if not isinstance(v_frames, torch.Tensor) or v_frames.ndim != 5 or not isinstance(prism_spec, dict):
        return v_frames
    u_basis = prism_spec.get('u_basis')
    sigma_ref = prism_spec.get('sigma_ref')
    if not isinstance(u_basis, torch.Tensor) or not isinstance(sigma_ref, torch.Tensor):
        return v_frames
    try:
        with torch.no_grad():
            b_sz, c_sz, t_sz, h_sz, w_sz = v_frames.shape
            if int(u_basis.shape[0]) != c_sz or t_sz < 1:
                return v_frames
            orig_dt = v_frames.dtype
            vf = v_frames.float()
            u_dev = u_basis.to(device=vf.device, dtype=torch.float32)
            s_ref_dev = sigma_ref.to(device=vf.device, dtype=torch.float32).view(1, c_sz, 1, 1)
            flat_sp = vf.reshape(b_sz, c_sz, t_sz, h_sz * w_sz)
            m_sp = flat_sp.mean(dim=-1, keepdim=True)
            centered_sp = flat_sp - m_sp
            proj = torch.einsum('dc,bctk->bdtk', u_dev.t(), centered_sp)
            cur_sigma = torch.sqrt(torch.clamp((proj * proj).mean(dim=-1, keepdim=True), min=1e-7))
            gain = torch.clamp(s_ref_dev / cur_sigma, 0.96, 1.07)
            proj_cal = proj * gain
            rebuilt = (torch.einsum('cd,bdtk->bctk', u_dev, proj_cal) + m_sp).reshape(b_sz, c_sz, t_sz, h_sz, w_sz)
            return torch.lerp(vf, rebuilt, float(blend_weight)).to(dtype=orig_dt)
    except Exception:
        return v_frames


def _inject_h3_native_latent_tail_keyframes(pos_cond, neg_cond, prev_seg_cpu, overlap_t: int, master_lat_stats: dict = None, force_tail_replace: bool = False, act_cond_override: torch.Tensor = None, act_cond_meta_override: dict = None, keyframe_latent_override: torch.Tensor = None, audio_history_override: torch.Tensor = None, suppress_audio_tail_kf: bool = False):
    if prev_seg_cpu is None or not isinstance(pos_cond, list):
        return (pos_cond, neg_cond)
    try:
        prev_list = _unpack_av_tensors(prev_seg_cpu)
        prev_vid = prev_list[0] if len(prev_list) > 0 and isinstance(prev_list[0], torch.Tensor) else None
        prev_aud = prev_list[1] if len(prev_list) > 1 and isinstance(prev_list[1], torch.Tensor) else None
        if not isinstance(prev_vid, torch.Tensor) or prev_vid.ndim != 5 or int(prev_vid.shape[1]) != 24 or int(prev_vid.shape[2]) < 1:
            return (pos_cond, neg_cond)
        use_dual_phase_kf = isinstance(keyframe_latent_override, torch.Tensor) and keyframe_latent_override.ndim == 5 and int(keyframe_latent_override.shape[1]) == 24 and int(keyframe_latent_override.shape[2]) >= 1
        tail_v = keyframe_latent_override.clone().detach().cpu() if use_dual_phase_kf else prev_vid[:, :, -1:, :, :].clone().detach().cpu()
        tail_a = None
        if not suppress_audio_tail_kf:
            if isinstance(audio_history_override, torch.Tensor) and audio_history_override.numel() > 0:
                tail_a = audio_history_override.clone().detach().cpu()
            elif isinstance(prev_aud, torch.Tensor) and prev_aud.ndim == 4 and int(prev_aud.shape[1]) == 32:
                a_dim = _resolve_audio_time_dim(prev_aud)
                a_len = int(prev_aud.shape[a_dim])
                ov_a = min(max(1, a_len - 1), _h3_frames_to_audio_steps(1))
                if ov_a >= 1 and a_len > ov_a:
                    tail_a = torch.narrow(prev_aud, a_dim, a_len - ov_a, ov_a).clone().detach().cpu()

        def _patch_cond_keyframes(c_list, is_pos: bool = False):
            if not isinstance(c_list, list):
                return c_list
            patched = []
            for item in c_list:
                if not isinstance(item, (list, tuple)) or len(item) < 2 or not isinstance(item[1], dict):
                    patched.append(item)
                    continue
                md = dict(item[1])
                raw_kfs = md.get('minimax_keyframes')
                if is_pos and isinstance(act_cond_meta_override, dict):
                    for (mk, mv) in act_cond_meta_override.items():
                        if mk != 'minimax_keyframes':
                            md[mk] = mv.clone() if isinstance(mv, torch.Tensor) else mv
                if isinstance(raw_kfs, (list, tuple)):
                    existing_kf0 = next((dict(k) for k in raw_kfs if isinstance(k, dict) and int(k.get('resolved_frame_index', -1)) == 0 and isinstance(k.get('latent'), torch.Tensor)), None)
                    keep_end_kfs = bool((master_lat_stats or {}).get('has_explicit_fl2va_end', False))
                    new_kfs = [dict(k) for k in raw_kfs if isinstance(k, dict) and int(k.get('resolved_frame_index', -1)) != 0] if keep_end_kfs else []
                    is_locked_tail_env = str((master_lat_stats or {}).get('continuity_mode', 'locked_stage_environment')).strip().lower() == 'locked_stage_environment'
                    if use_dual_phase_kf and force_tail_replace:
                        # Dual Latent Anchoring: exact phase-locked hard_lock_tokens match noise_mask == 0.0 identically
                        kf0_lat = tail_v.clone()
                    elif not force_tail_replace and existing_kf0 is not None and isinstance(existing_kf0.get('latent'), torch.Tensor) and existing_kf0['latent'].shape == tail_v.shape:
                        enc_lat = existing_kf0['latent'].detach().cpu().float()
                        ref_m_src = (master_lat_stats or {}).get('kf_mean' if is_locked_tail_env else 'prev_win_mean', (master_lat_stats or {}).get('init_mean' if is_locked_tail_env else 'mean'))
                        ref_s_src = (master_lat_stats or {}).get('kf_std' if is_locked_tail_env else 'prev_win_std', (master_lat_stats or {}).get('init_std' if is_locked_tail_env else 'std'))
                        if isinstance(ref_m_src, torch.Tensor) and isinstance(ref_s_src, torch.Tensor):
                            m_mean = ref_m_src.to(device=enc_lat.device, dtype=torch.float32)
                            m_std = ref_s_src.to(device=enc_lat.device, dtype=torch.float32)
                            if float(m_std.mean().item()) > 0.05:
                                e_mean = enc_lat.mean(dim=(2, 3, 4), keepdim=True)
                                e_std = torch.clamp(enc_lat.std(dim=(2, 3, 4), keepdim=True), min=1e-04)
                                m_blend_e = 0.18 if is_locked_tail_env else 0.08
                                e_matched = (enc_lat - e_mean) * torch.clamp(m_std / e_std, 0.94, 1.08) + torch.lerp(e_mean, m_mean, m_blend_e)
                                enc_lat = torch.lerp(enc_lat, e_matched, 0.24 if is_locked_tail_env else 0.14)
                        prism_spec_kf = (master_lat_stats or {}).get('prism_spec')
                        if is_locked_tail_env and isinstance(prism_spec_kf, dict) and prism_spec_kf:
                            enc_lat = _prism_restore_latent_spectral_energy(enc_lat, prism_spec_kf, blend_weight=0.14)
                        kf0_lat = enc_lat.to(dtype=tail_v.dtype)
                    else:
                        kf0_lat = tail_v.clone()
                        ref_m_src = (master_lat_stats or {}).get('init_mean' if is_locked_tail_env else 'prev_win_mean', (master_lat_stats or {}).get('mean'))
                        ref_s_src = (master_lat_stats or {}).get('init_std' if is_locked_tail_env else 'prev_win_std', (master_lat_stats or {}).get('std'))
                        if isinstance(ref_m_src, torch.Tensor) and isinstance(ref_s_src, torch.Tensor):
                            m_mean = ref_m_src.to(device=kf0_lat.device, dtype=torch.float32)
                            m_std = ref_s_src.to(device=kf0_lat.device, dtype=torch.float32)
                            if float(m_std.mean().item()) > 0.05:
                                k_f = kf0_lat.float()
                                k_mean = k_f.mean(dim=(2, 3, 4), keepdim=True)
                                k_std = torch.clamp(k_f.std(dim=(2, 3, 4), keepdim=True), min=1e-04)
                                m_blend_k = 0.26 if is_locked_tail_env else 0.12
                                k_matched = (k_f - k_mean) * torch.clamp(m_std / k_std, 0.88, 1.08) + torch.lerp(k_mean, m_mean, m_blend_k)
                                kf0_lat = torch.lerp(k_f, k_matched, 0.36 if is_locked_tail_env else 0.28).to(dtype=tail_v.dtype)
                    kf0_entry = {'resolved_frame_index': 0, 'latent': kf0_lat}
                    if tail_a is not None and not bool((master_lat_stats or {}).get('suno_active', False)):
                        kf0_entry['audio_latent'] = tail_a.clone()
                    new_kfs.insert(0, kf0_entry)
                    md['minimax_keyframes'] = new_kfs
                tok_t = act_cond_override.clone().to(device=item[0].device, dtype=item[0].dtype) if (is_pos and isinstance(act_cond_override, torch.Tensor) and isinstance(item[0], torch.Tensor) and act_cond_override.ndim == item[0].ndim) else item[0]
                patched.append([tok_t, md])
            return patched

        return (_patch_cond_keyframes(pos_cond, is_pos=True), _patch_cond_keyframes(neg_cond, is_pos=False) if isinstance(neg_cond, list) else neg_cond)
    except Exception:
        return (pos_cond, neg_cond)

def _scale_audio_anchor_to_model_space(model, suno_aud_cpu: torch.Tensor, sample_vid_shape=None):
    if not isinstance(suno_aud_cpu, torch.Tensor) or suno_aud_cpu.numel() <= 16:
        return (suno_aud_cpu, False)
    base_m = getattr(model, 'model', None)
    if base_m is not None and hasattr(base_m, 'process_latent_in') and callable(base_m.process_latent_in):
        try:
            nt_cls = None
            try:
                from comfy.nested_tensor import NestedTensor as _ComfyNT
                nt_cls = _ComfyNT
            except Exception:
                nt_cls = None
            if nt_cls is not None:
                v_sh = tuple(sample_vid_shape) if (isinstance(sample_vid_shape, (tuple, list)) and len(sample_vid_shape) == 5) else (1, 24, 5, 4, 4)
                dummy_v = torch.zeros(v_sh, dtype=suno_aud_cpu.dtype, device=suno_aud_cpu.device)
                nt_in = nt_cls((dummy_v, suno_aud_cpu))
                nt_out = base_m.process_latent_in(nt_in)
                out_list = _unpack_av_tensors(nt_out)
                if len(out_list) > 1 and isinstance(out_list[1], torch.Tensor) and out_list[1].shape == suno_aud_cpu.shape:
                    scaled_a = out_list[1].detach().cpu().float()
                    if torch.isfinite(scaled_a).all():
                        return (scaled_a, True)
        except Exception as _ez_diag_err:
            _ez_diag_warn('_scale_audio_anchor_to_model_space:3248', _ez_diag_err)
    lf = None
    if hasattr(model, 'get_model_object'):
        try:
            lf = model.get_model_object('latent_format')
        except Exception:
            lf = None
    if lf is None and base_m is not None:
        lf = getattr(base_m, 'latent_format', None)
    if lf is not None:
        for fn_name in ('audio_process_in', 'process_audio_in'):
            fn = getattr(lf, fn_name, None)
            if callable(fn):
                try:
                    scaled_a = fn(suno_aud_cpu.float()).detach().cpu().float()
                    if isinstance(scaled_a, torch.Tensor) and scaled_a.shape == suno_aud_cpu.shape and torch.isfinite(scaled_a).all():
                        return (scaled_a, True)
                except Exception as _ez_diag_err:
                    _ez_diag_warn('_scale_audio_anchor_to_model_space:3266', _ez_diag_err)
        aud_lf = getattr(lf, 'audio_latent_format', None)
        if aud_lf is not None and hasattr(aud_lf, 'process_in') and callable(aud_lf.process_in):
            try:
                scaled_a = aud_lf.process_in(suno_aud_cpu.float()).detach().cpu().float()
                if isinstance(scaled_a, torch.Tensor) and scaled_a.shape == suno_aud_cpu.shape and torch.isfinite(scaled_a).all():
                    return (scaled_a, True)
            except Exception as _ez_diag_err:
                _ez_diag_warn('_scale_audio_anchor_to_model_space:3274', _ez_diag_err)
    return (suno_aud_cpu.detach().cpu().float(), False)


def _snapshot_model_options_07(model):
    if model is None:
        return None
    m_opts = getattr(model, 'model_options', None)
    if not isinstance(m_opts, dict):
        return None
    snap = {}
    for k, v in m_opts.items():
        if isinstance(v, dict):
            sub = {}
            for sk, sv in v.items():
                if isinstance(sv, dict):
                    sub[sk] = dict(sv)
                elif isinstance(sv, list):
                    sub[sk] = list(sv)
                else:
                    sub[sk] = sv
            snap[k] = sub
        elif isinstance(v, list):
            snap[k] = list(v)
        else:
            snap[k] = v
    return snap


def _restore_model_options_07(model, saved_opts) -> None:
    if model is None or not isinstance(saved_opts, dict):
        return
    m_opts = getattr(model, 'model_options', None)
    if isinstance(m_opts, dict):
        m_opts.clear()
        m_opts.update(saved_opts)
    else:
        try:
            model.model_options = dict(saved_opts)
        except Exception as _ez_diag_err:
            _ez_diag_warn('_restore_model_options_07:3314', _ez_diag_err)


def _cleanup_ephemeral_loaded_patcher(ephemeral_patcher, long_lived_parent=None) -> int:
    if ephemeral_patcher is None or ephemeral_patcher is long_lived_parent:
        return 0
    cleaned = 0
    try:
        loaded_list = getattr(comfy.model_management, 'current_loaded_models', None)
        if isinstance(loaded_list, list):
            for idx in range(len(loaded_list) - 1, -1, -1):
                lm = loaded_list[idx]
                try:
                    lm_model = getattr(lm, 'model', None)
                except Exception:
                    lm_model = None
                if lm_model is ephemeral_patcher:
                    try:
                        if hasattr(lm, 'model_unload') and callable(lm.model_unload):
                            lm.model_unload()
                    except Exception as _ez_diag_err:
                        _ez_diag_warn('_cleanup_ephemeral_loaded_patcher:3335', _ez_diag_err)
                    try:
                        loaded_list.pop(idx)
                    except Exception as _ez_diag_err:
                        _ez_diag_warn('_cleanup_ephemeral_loaded_patcher:3339', _ez_diag_err)
                    cleaned += 1
    except Exception:
        pass
    return cleaned


def _attach_temporal_continuity_lock(
    model,
    accum_so_far,
    overlap_t: int,
    cur_len: int,
    temporal_rigidity: float = 0.85,
    suno_audio_anchor=None,
    master_lat_stats: dict = None,
    viseme_env_win=None,
    mocap_deltas_win=None,
    motion_physics_mode: str = 'natural_organic',
    motion_strength: float = 0.65,
    anatomical_zones: dict = None,
    win_start_latent=None,
    win_mid_latent=None,
    win_end_latent=None,
    allow_camera_movement: bool = False,
    mutate_in_place: bool = False,
):
    has_suno_aud = isinstance(suno_audio_anchor, torch.Tensor) and suno_audio_anchor.numel() > 16
    has_viseme = isinstance(viseme_env_win, torch.Tensor) and ((viseme_env_win.ndim == 2 and viseme_env_win.shape[0] >= 4) or (viseme_env_win.ndim == 5 and viseme_env_win.shape[1] >= 4))
    has_mocap = isinstance(mocap_deltas_win, torch.Tensor) and mocap_deltas_win.ndim == 5
    is_vocal_mode = has_suno_aud or has_viseme or str(motion_physics_mode or '').startswith('expressive_vocal')
    accum_vid = _unpack_av_tensors(accum_so_far)[0] if accum_so_far is not None else None
    ov = max(1, int(overlap_t or 1))
    has_accum_ov = isinstance(accum_vid, torch.Tensor) and accum_vid.ndim == 5 and int(accum_vid.shape[2]) >= ov
    has_master_stats = (
        isinstance(master_lat_stats, dict)
        and isinstance(master_lat_stats.get('mean'), torch.Tensor)
        and isinstance(master_lat_stats.get('std'), torch.Tensor)
        and float(master_lat_stats['std'].float().mean().item()) > 0.05
    )
    if model is None or (not has_suno_aud and not has_viseme and not has_mocap and not has_accum_ov and not has_master_stats):
        return model
    try:
        raw_suno_cpu = suno_audio_anchor.detach().cpu().clone() if has_suno_aud else None
        ref_v_shape = tuple(win_start_latent.shape) if (isinstance(win_start_latent, torch.Tensor) and win_start_latent.ndim == 5) else None
        if raw_suno_cpu is not None:
            suno_aud_cpu, suno_aud_scaled_exact = _scale_audio_anchor_to_model_space(model, raw_suno_cpu, sample_vid_shape=ref_v_shape)
        else:
            suno_aud_cpu, suno_aud_scaled_exact = (None, False)
        vis_cpu = viseme_env_win.detach().cpu().float() if has_viseme else None
        mocap_cpu = mocap_deltas_win.detach().cpu().float() if has_mocap else None
        accum_tail_cpu = accum_vid[:, :, -ov:, :, :].detach().cpu().clone() if has_accum_ov else None
        m_mean_cpu = master_lat_stats['mean'].detach().cpu().float() if has_master_stats else None
        m_std_cpu = master_lat_stats['std'].detach().cpu().float() if has_master_stats else None
        kf_lat_cpu = master_lat_stats.get('master_kf_latent') if isinstance(master_lat_stats, dict) else None
        if isinstance(kf_lat_cpu, torch.Tensor) and float(kf_lat_cpu.float().abs().max().item()) <= 1e-04:
            kf_lat_cpu = None
        f0_win_cpu = (
            win_start_latent.detach().cpu().float()
            if isinstance(win_start_latent, torch.Tensor) and win_start_latent.ndim == 5 and float(win_start_latent.float().abs().max().item()) > 1e-04
            else kf_lat_cpu
        )
        f_mid_win_cpu = (
            win_mid_latent.detach().cpu().float()
            if isinstance(win_mid_latent, torch.Tensor) and win_mid_latent.ndim == 5 and float(win_mid_latent.float().abs().max().item()) > 1e-04
            else f0_win_cpu
        )
        f_end_win_cpu = (
            win_end_latent.detach().cpu().float()
            if isinstance(win_end_latent, torch.Tensor) and win_end_latent.ndim == 5 and float(win_end_latent.float().abs().max().item()) > 1e-04
            else f0_win_cpu
        )
        is_reanchored_lock = isinstance(anatomical_zones, dict) and (
            bool(anatomical_zones.get('_ez_flat_decode_reanchored', False))
            or bool(anatomical_zones.get('_ez_ever_scenecut', False))
            or bool(anatomical_zones.get('_ez_non_character_window', False))
        )
        anat_core_cpu = anatomical_zones.get('anat_core') if (isinstance(anatomical_zones, dict) and not is_reanchored_lock) else None
        anat_head_cpu = (anatomical_zones.get('face') if isinstance(anatomical_zones.get('face'), torch.Tensor) else anatomical_zones.get('anat_head')) if (isinstance(anatomical_zones, dict) and not is_reanchored_lock) else None
        anat_torso_cpu = anatomical_zones.get('torso') if (isinstance(anatomical_zones, dict) and not is_reanchored_lock) else None
        anat_pelvic_cpu = anatomical_zones.get('pelvic') if (isinstance(anatomical_zones, dict) and not is_reanchored_lock) else None
        rig_box_info = anatomical_zones.get('skeletal_rig') if isinstance(anatomical_zones, dict) and isinstance(anatomical_zones.get('skeletal_rig'), dict) else {}
        head_box_norm = rig_box_info.get('head_box_norm', (0.04, 0.22, 0.42, 0.78))
        anat_ref_lat = f0_win_cpu if isinstance(f0_win_cpu, torch.Tensor) else kf_lat_cpu
        anat_mean_cpu = None
        anat_std_cpu = None
        if isinstance(anat_ref_lat, torch.Tensor) and isinstance(anat_core_cpu, torch.Tensor) and anat_ref_lat.ndim == 5 and anat_core_cpu.ndim == 4 and (anat_ref_lat.shape[3:] == anat_core_cpu.shape[2:]):
            w_mask = torch.clamp(anat_core_cpu.unsqueeze(2).float(), 0.0, 1.0)
            w_sum = torch.clamp(w_mask.sum(dim=(2, 3, 4), keepdim=True), min=1e-04)
            if float(w_mask.max().item()) > 0.05:
                anat_mean_cpu = (anat_ref_lat.float() * w_mask).sum(dim=(2, 3, 4), keepdim=True) / w_sum
                anat_var_cpu = ((anat_ref_lat.float() - anat_mean_cpu) ** 2 * w_mask).sum(dim=(2, 3, 4), keepdim=True) / w_sum
                anat_std_cpu = torch.sqrt(torch.clamp(anat_var_cpu, min=1e-05))
        has_explicit_traj = (
            isinstance(f0_win_cpu, torch.Tensor)
            and isinstance(f_end_win_cpu, torch.Tensor)
            and f0_win_cpu.shape == f_end_win_cpu.shape
            and float((f_end_win_cpu - f0_win_cpu).abs().mean().item()) > 0.02
        )
        prism_spec_cpu = master_lat_stats.get('prism_spec') if isinstance(master_lat_stats, dict) and isinstance(master_lat_stats.get('prism_spec'), dict) else None
        rig = max(0.0, min(1.0, float(temporal_rigidity)))
        m_str = max(0.1, min(1.5, float(motion_strength or 0.65)))
        m_opts_lock = getattr(model, 'model_options', {}) if hasattr(model, 'model_options') and isinstance(getattr(model, 'model_options'), dict) else {}
        is_turbo_lock = bool(m_opts_lock.get('has_turbo_lora', False)) or bool(m_opts_lock.get('unet_has_baked_turbo', False))
        cloned_m = model if bool(mutate_in_place) else model.clone()

        def _ez_overlap_post_cfg_anchor(args):
            denoised = args.get('denoised')
            sigma = args.get('sigma')
            if denoised is None:
                return denoised
            try:
                sig_val = float(sigma.flatten()[0].item()) if isinstance(sigma, torch.Tensor) and sigma.numel() > 0 else float(sigma or 0.0)
                d_list = _unpack_av_tensors(denoised)
                modified = False
                cond_den = args.get('cond_denoised')
                taper_sig_ceil = 0.38 if is_vocal_mode else 0.60
                taper_max_w = 0.72 if is_vocal_mode else 0.88
                if is_turbo_lock and cond_den is not None and sig_val < taper_sig_ceil:
                    c_list = _unpack_av_tensors(cond_den)
                    if len(c_list) > 0 and len(d_list) > 0 and isinstance(c_list[0], torch.Tensor) and isinstance(d_list[0], torch.Tensor) and c_list[0].shape == d_list[0].shape:
                        u_turbo = max(0.0, min(1.0, (taper_sig_ceil - sig_val) / taper_sig_ceil))
                        taper_w = taper_max_w * (0.5 - 0.5 * math.cos(u_turbo * math.pi))
                        if taper_w > 0.005:
                            d_list[0] = torch.lerp(d_list[0], c_list[0].to(device=d_list[0].device, dtype=d_list[0].dtype), taper_w)
                            modified = True
                if len(d_list) > 0 and isinstance(d_list[0], torch.Tensor) and d_list[0].ndim == 5:
                    v_den = d_list[0]
                    is_h3_24c = (int(v_den.shape[1]) == 24)
                    is_ref2va_lock = str((master_lat_stats or {}).get('production_mode', '')).upper().startswith('REF2VA')
                    single_ref_w0 = is_ref2va_lock and not bool((master_lat_stats or {}).get('has_explicit_extra_refs', False))
                    if (not is_h3_24c) or is_ref2va_lock or (accum_tail_cpu is not None):
                        f0_ramp = _smooth_c1_sigma_ramp(sig_val, 0.02, 0.14)
                        if accum_tail_cpu is not None and v_den.shape[3:] == accum_tail_cpu.shape[3:] and f0_ramp > 0.001:
                            a_dev = accum_tail_cpu.to(device=v_den.device, dtype=v_den.dtype)
                            v_den = v_den.clone()
                            if is_h3_24c and is_ref2va_lock:
                                base_f0_gain = 0.36 * max(0.28, rig)
                            elif is_h3_24c:
                                base_f0_gain = 0.14 * max(0.25, rig)
                            else:
                                base_f0_gain = 0.24
                            w_f0 = min(0.42, base_f0_gain * min(1.0, max(0.22, sig_val))) * f0_ramp
                            # For H3 phase-locked overlaps (ov >= 2), a_dev[:, :, 0:1] is the phase-0 start of the copied span (never -1:)
                            phase0_ref = a_dev[:, :, 0:1, :, :] if (is_h3_24c and int(a_dev.shape[2]) >= 2) else a_dev[:, :, -1:, :, :]
                            v_den[:, :, 0:1, :, :] = torch.lerp(v_den[:, :, 0:1, :, :], phase0_ref, w_f0)
                            d_list[0] = v_den
                            modified = True
                            ov_ramp = _smooth_c1_sigma_ramp(sig_val, 0.08, 0.28)
                            if (not is_h3_24c or is_ref2va_lock) and ov >= 2 and v_den.shape[2] > ov and ov_ramp > 0.001:
                                w_ov = min(0.24, (0.10 + 0.08 * min(1.0, sig_val)) * rig) * ov_ramp
                                v_den[:, :, 1:ov, :, :] = torch.lerp(v_den[:, :, 1:ov, :, :], a_dev[:, :, 1:ov, :, :], w_ov)
                                d_list[0] = v_den
                                modified = True
                        elif single_ref_w0 and isinstance(f0_win_cpu, torch.Tensor) and f0_win_cpu.ndim == 5 and v_den.shape[1] == f0_win_cpu.shape[1] and v_den.shape[3:] == f0_win_cpu.shape[3:]:
                            w0_ramp = _smooth_c1_sigma_ramp(sig_val, 0.26, 0.52)
                            if w0_ramp > 0.001:
                                f0_dev = f0_win_cpu.to(device=v_den.device, dtype=v_den.dtype)
                                v_den = v_den.clone()
                                w_w0 = min(0.26, 0.24 * min(1.0, sig_val) * max(0.28, rig)) * w0_ramp
                                v_den[:, :, 0:1, :, :] = torch.lerp(v_den[:, :, 0:1, :, :], f0_dev[:, :, 0:1, :, :], w_w0)
                                d_list[0] = v_den
                                modified = True
                    mc_ramp = _smooth_c1_sigma_ramp(sig_val, 0.28, 0.54)
                    if mocap_cpu is not None and v_den.shape[2] > 1 and mc_ramp > 0.001:
                        v_den = d_list[0].clone() if not modified else d_list[0]
                        t_mc = min(int(v_den.shape[2]) - 1, int(mocap_cpu.shape[2]))
                        if t_mc >= 1 and mocap_cpu.shape[3:] == v_den.shape[3:]:
                            mc_ch = min(int(v_den.shape[1]), int(mocap_cpu.shape[1]))
                            mc_dev = mocap_cpu[:, :mc_ch, :t_mc, :, :].to(device=v_den.device, dtype=v_den.dtype)
                            fg_mc = (mc_dev.abs().amax(dim=(1, 2), keepdim=True) > 1e-06).to(dtype=mc_dev.dtype)
                            fg_mc_sum = torch.clamp(fg_mc.sum(dim=(-2, -1), keepdim=True), min=1.0)
                            mc_mean_fg = (mc_dev * fg_mc).sum(dim=(-2, -1), keepdim=True) / fg_mc_sum
                            mc_dev = (mc_dev - mc_mean_fg) * fg_mc
                            eff_m_str = min(0.72, m_str) if kf_lat_cpu is not None else m_str
                            mc_gain = (0.068 if is_h3_24c else 0.095) * eff_m_str * min(1.0, sig_val) * mc_ramp
                            v_den[:, :mc_ch, 1:1 + t_mc, :, :] = v_den[:, :mc_ch, 1:1 + t_mc, :, :] + mc_dev * mc_gain
                            d_list[0] = v_den
                            modified = True
                if len(d_list) > 1 and isinstance(d_list[1], torch.Tensor):
                    a_den = d_list[1]
                    aud_ramp = _smooth_c1_sigma_ramp(sig_val, 0.002, 0.03)
                    if suno_aud_cpu is not None and aud_ramp > 0.001 and suno_aud_cpu.shape == a_den.shape:
                        suno_dev = suno_aud_cpu.to(device=a_den.device, dtype=a_den.dtype)
                        if suno_aud_scaled_exact:
                            d_list[1] = torch.lerp(a_den, suno_dev, 0.98 * aud_ramp)
                            modified = True
                        else:
                            a_std_live = float(a_den.float().std().item())
                            s_std_live = float(suno_dev.float().std().item())
                            if s_std_live > 1e-05 and a_std_live > 1e-05:
                                ratio = s_std_live / a_std_live
                                if 0.35 <= ratio <= 2.85:
                                    d_list[1] = torch.lerp(a_den, suno_dev, 0.92 * aud_ramp)
                                    modified = True
                                else:
                                    suno_matched = (suno_dev.float() - suno_dev.float().mean()) * (a_std_live / s_std_live) + a_den.float().mean()
                                    d_list[1] = torch.lerp(a_den, suno_matched.to(dtype=a_den.dtype), 0.85 * aud_ramp)
                                    modified = True
                if modified:
                    return _repack_av_tensors(denoised, d_list)
            except Exception as _ez_diag_err:
                _ez_diag_warn('_ez_overlap_post_cfg_anchor:3540', _ez_diag_err)
            return denoised
        if hasattr(cloned_m, 'set_model_sampler_post_cfg_function'):
            cloned_m.set_model_sampler_post_cfg_function(_ez_overlap_post_cfg_anchor)
        return cloned_m
    except Exception:
        return model


def _smooth_c1_sigma_ramp(sig_val: float, sig_low: float, sig_high: float) -> float:
    if sig_val <= sig_low:
        return 0.0
    if sig_val >= sig_high:
        return 1.0
    u = (sig_val - sig_low) / max(1e-06, sig_high - sig_low)
    return float(0.5 - 0.5 * math.cos(u * math.pi))


def _detect_latent_solver_static_collapse(vid_5d: torch.Tensor, ref_hf_std: torch.Tensor = None) -> bool:
    if not isinstance(vid_5d, torch.Tensor) or vid_5d.ndim != 5 or vid_5d.numel() < 64:
        return False
    try:
        import torch.nn.functional as F
        vf = vid_5d.detach().cpu().float()
        if not bool(torch.isfinite(vf).all().item()):
            return True
        g_std = float(vf.std().item())
        if g_std > 4.60 or g_std < 1e-05:
            return True
        extreme_frac = float((vf.abs() > 9.5).float().mean().item())
        if extreme_frac > 0.015:
            return True
        b, c, t, h, w = vf.shape
        if h < 4 or w < 4:
            return False
        body_v = vf[:, :, 1:, :, :] if t > 2 else vf
        bt = int(body_v.shape[2])
        v2d = body_v.permute(0, 2, 1, 3, 4).reshape(b * bt, c, h, w)
        lf2d = F.avg_pool2d(F.pad(v2d, (1, 1, 1, 1), mode='reflect'), kernel_size=3, stride=1)
        hf_5d = (v2d - lf2d).reshape(b, bt, c, h, w).permute(0, 2, 1, 3, 4)
        cur_hf_val = float(hf_5d.std().item())
        if isinstance(ref_hf_std, torch.Tensor) and ref_hf_std.numel() > 0:
            ref_val = max(0.05, float(ref_hf_std.detach().cpu().float().mean().item()))
            if cur_hf_val > max(1.65, 2.45 * ref_val):
                return True
        elif cur_hf_val > 2.15:
            return True
        if bt >= 6:
            seg_third = max(2, bt // 3)
            head_hf = max(0.05, float(hf_5d[:, :, :seg_third, :, :].std().item()))
            tail_hf = float(hf_5d[:, :, -seg_third:, :, :].std().item())
            if tail_hf > max(1.45, 2.35 * head_hf):
                return True
        return False
    except Exception:
        return False


def _match_visual_latent_hw_no_fpad(lat_t: torch.Tensor, target_hw: tuple) -> torch.Tensor:
    if not (isinstance(lat_t, torch.Tensor) and target_hw is not None and len(target_hw) == 2):
        return lat_t
    th, tw = int(target_hw[0]), int(target_hw[1])
    cur_h, cur_w = int(lat_t.shape[-2]), int(lat_t.shape[-1])
    if (cur_h, cur_w) == (th, tw):
        return lat_t
    t_out = lat_t
    if cur_w + 1 == tw:
        t_out = torch.cat([t_out, t_out[..., -1:]], dim=-1)
        cur_w = tw
    if cur_h + 1 == th:
        t_out = torch.cat([t_out, t_out[..., -1:, :]], dim=-2)
        cur_h = th
    if (cur_h, cur_w) == (th, tw):
        return t_out
    if t_out.ndim == 5:
        b_sz, c_sz, t_sz, h_sz, w_sz = [int(d) for d in t_out.shape]
        flat_4d = t_out.float().permute(0, 2, 1, 3, 4).reshape(b_sz * t_sz, c_sz, h_sz, w_sz)
        interp_4d = torch.nn.functional.interpolate(flat_4d, size=(th, tw), mode='bilinear', align_corners=False)
        return interp_4d.reshape(b_sz, t_sz, c_sz, th, tw).permute(0, 2, 1, 3, 4).to(dtype=lat_t.dtype)
    if t_out.ndim == 4:
        return torch.nn.functional.interpolate(t_out.float(), size=(th, tw), mode='bilinear', align_corners=False).to(dtype=lat_t.dtype)
    return t_out


def _align_noise_mask_to_target_hw(mask_obj, target_hw: tuple):
    if mask_obj is None or target_hw is None:
        return mask_obj
    if getattr(mask_obj, 'is_nested', False) or hasattr(mask_obj, 'tensors'):
        t_list = list(mask_obj.tensors) if hasattr(mask_obj, 'tensors') else list(mask_obj.unbind())
        if t_list and isinstance(t_list[0], torch.Tensor):
            t_list[0] = _align_noise_mask_to_target_hw(t_list[0], target_hw)
        return _repack_av_tensors(mask_obj, t_list)
    if isinstance(mask_obj, torch.Tensor) and mask_obj.ndim in (4, 5):
        mh, mw = int(mask_obj.shape[-2]), int(mask_obj.shape[-1])
        if (mh > 1 or mw > 1) and (mh, mw) != (int(target_hw[0]), int(target_hw[1])):
            return _match_visual_latent_hw_no_fpad(mask_obj, target_hw)
    return mask_obj


def _sync_minimax_ref_dict_dims(d_out: dict, orig_dict: dict = None) -> dict:
    lat_t = d_out.get('latent')
    if not (isinstance(lat_t, torch.Tensor) and lat_t.ndim in (4, 5)):
        return d_out
    if str(d_out.get('kind', '') or '').strip().lower() == 'audio':
        return d_out
    if int(lat_t.shape[1]) not in (16, 20, 24, 32, 36, 48, 64, 128) or int(lat_t.shape[-2]) <= 4 or int(lat_t.shape[-1]) <= 4:
        return d_out
    new_lh = int(lat_t.shape[-2])
    new_lw = int(lat_t.shape[-1])
    new_lt = int(lat_t.shape[2]) if lat_t.ndim == 5 else 1
    orig_lat = orig_dict.get('latent') if isinstance(orig_dict, dict) else None
    old_lh = int(orig_lat.shape[-2]) if isinstance(orig_lat, torch.Tensor) and orig_lat.ndim in (4, 5) else None
    old_lw = int(orig_lat.shape[-1]) if isinstance(orig_lat, torch.Tensor) and orig_lat.ndim in (4, 5) else None
    if 'latent_h' in d_out:
        d_out['latent_h'] = new_lh
    if 'latent_w' in d_out:
        d_out['latent_w'] = new_lw
    if 'latent_t' in d_out and isinstance(d_out['latent_t'], int):
        d_out['latent_t'] = new_lt
    if 'latent_shape' in d_out:
        shp_l = [int(x) for x in lat_t.shape]
        d_out['latent_shape'] = tuple(shp_l) if isinstance(d_out['latent_shape'], tuple) else shp_l
    for hk in ('h', 'height'):
        if hk in d_out and isinstance(d_out[hk], int):
            if old_lh is not None and d_out[hk] == old_lh * 8:
                d_out[hk] = new_lh * 8
            elif old_lh is None or d_out[hk] == old_lh or (d_out[hk] % 2 != 0 and d_out[hk] + 1 == new_lh):
                d_out[hk] = new_lh
    for wk in ('w', 'width'):
        if wk in d_out and isinstance(d_out[wk], int):
            if old_lw is not None and d_out[wk] == old_lw * 8:
                d_out[wk] = new_lw * 8
            elif old_lw is None or d_out[wk] == old_lw or (d_out[wk] % 2 != 0 and d_out[wk] + 1 == new_lw):
                d_out[wk] = new_lw
    for th_k in ('token_h', 'patch_h', 'grid_h'):
        if th_k in d_out and isinstance(d_out[th_k], int):
            d_out[th_k] = new_lh // 2
    for tw_k in ('token_w', 'patch_w', 'grid_w'):
        if tw_k in d_out and isinstance(d_out[tw_k], int):
            d_out[tw_k] = new_lw // 2
    for nt_k in ('num_tokens', 'video_tokens'):
        if nt_k in d_out and isinstance(d_out[nt_k], int):
            d_out[nt_k] = new_lt * (new_lh // 2) * (new_lw // 2)
    return d_out


def _sanitize_minimax_patchify_tree(obj, target_hw=None):
    if getattr(obj, 'is_nested', False) or hasattr(obj, 'tensors'):
        t_list = [_sanitize_minimax_patchify_tree(t, target_hw=target_hw) for t in (list(obj.tensors) if hasattr(obj, 'tensors') else list(obj.unbind()))]
        return _repack_av_tensors(obj, t_list)
    if isinstance(obj, torch.Tensor):
        if obj.ndim in (4, 5) and int(obj.shape[1]) in (16, 20, 24, 32, 36, 48, 64, 128) and int(obj.shape[-2]) > 4 and int(obj.shape[-1]) > 4 and ((int(obj.shape[-2]) % 2 != 0) or (int(obj.shape[-1]) % 2 != 0)):
            t_out = obj
            if int(t_out.shape[-1]) > 0 and (int(t_out.shape[-1]) % 2 != 0):
                t_out = torch.cat([t_out, t_out[..., -1:]], dim=-1)
            if int(t_out.shape[-2]) > 0 and (int(t_out.shape[-2]) % 2 != 0):
                t_out = torch.cat([t_out, t_out[..., -1:, :]], dim=-2)
            return t_out
        return obj
    if isinstance(obj, dict):
        d_out = {k: _sanitize_minimax_patchify_tree(v, target_hw=target_hw) for (k, v) in obj.items()}
        if 'latent' in d_out:
            _sync_minimax_ref_dict_dims(d_out, obj)
        if target_hw is not None and 'minimax_keyframes' in d_out and isinstance(d_out['minimax_keyframes'], (list, tuple)):
            kf_out = []
            for kf_it in d_out['minimax_keyframes']:
                if isinstance(kf_it, dict) and isinstance(kf_it.get('latent'), torch.Tensor) and str(kf_it.get('kind', '') or '').strip().lower() != 'audio':
                    kf_c = dict(kf_it)
                    kf_c['latent'] = _match_visual_latent_hw_no_fpad(kf_c['latent'], target_hw)
                    _sync_minimax_ref_dict_dims(kf_c, kf_it)
                    kf_out.append(kf_c)
                elif isinstance(kf_it, torch.Tensor) and kf_it.ndim in (4, 5) and int(kf_it.shape[-2]) > 4 and int(kf_it.shape[-1]) > 4:
                    kf_out.append(_match_visual_latent_hw_no_fpad(kf_it, target_hw))
                else:
                    kf_out.append(kf_it)
            d_out['minimax_keyframes'] = tuple(kf_out) if isinstance(d_out['minimax_keyframes'], tuple) else kf_out
        return d_out
    if isinstance(obj, list):
        return [_sanitize_minimax_patchify_tree(x, target_hw=target_hw) for x in obj]
    if isinstance(obj, tuple):
        return tuple((_sanitize_minimax_patchify_tree(x, target_hw=target_hw) for x in obj))
    return obj

def _sample_single_temporal_window(
    model,
    noise_w,
    steps,
    cfg,
    sampler_name,
    scheduler,
    positive,
    negative,
    latent_w,
    denoise,
    noise_mask_w,
    disable_pbar,
    seed,
    win_idx: int = 0,
    total_wins: int = 1,
    accum_so_far=None,
    overlap_t: int = 2,
    temporal_rigidity: float = 0.85,
    suno_audio_anchor=None,
    master_lat_stats: dict = None,
    viseme_env_win=None,
    mocap_deltas_win=None,
    motion_physics_mode: str = 'natural_organic',
    motion_strength: float = 0.65,
    anatomical_zones: dict = None,
    allow_camera_movement: bool = False,
    tier_profile: dict = None,
    early_cut_cfg_anchor: bool = False,
    early_guard_cfg: bool = False,
    preview_ref_rgb: torch.Tensor = None,
    preview_calib_decoder: dict = None,
    enable_nag: bool = False,
    nag_scale: float = 3.0,
    nag_tau: float = 2.5,
    nag_alpha: float = 0.25,
    blackwell_h3_acceleration: str = 'Auto (Safe Joint-AV Turbo)',
    is_vocal_scene_active: bool = False,
    no_model_music: bool = False,
    token_hourglass_mode: str = 'Balanced (Full-Res Final 25% + Face Lock)',
    hourglass_face_protection: float = 0.20,
    ez17_hourglass_pass_hint: str = '',
    refpack_active: bool = False,
    pixel_w: int = 0,
    pixel_h: int = 0,
    hourglass_telemetry_out: list = None,
):
    latent_w = _pin_av_window_host_memory(_sanitize_minimax_patchify_tree(latent_w))
    noise_w = _pin_av_window_host_memory(_sanitize_minimax_patchify_tree(noise_w))
    lat_v = _unpack_av_tensors(latent_w)[0]
    target_hw = (
        (int(lat_v.shape[-2]), int(lat_v.shape[-1]))
        if (isinstance(lat_v, torch.Tensor) and lat_v.ndim == 5 and int(lat_v.shape[-2]) > 4 and int(lat_v.shape[-1]) > 4)
        else None
    )
    positive = _sanitize_minimax_patchify_tree(positive, target_hw=target_hw)
    negative = _sanitize_minimax_patchify_tree(negative, target_hw=target_hw)
    noise_mask_w = _align_noise_mask_to_target_hw(noise_mask_w, target_hw)
    cur_t_len = int(lat_v.shape[2]) if isinstance(lat_v, torch.Tensor) and lat_v.ndim == 5 else 21
    f0_win = lat_v[:, :, 0:1, :, :].detach().cpu().float() if isinstance(lat_v, torch.Tensor) and lat_v.ndim == 5 and lat_v.shape[2] >= 1 else None
    f_end_win = lat_v[:, :, -1:, :, :].detach().cpu().float() if isinstance(lat_v, torch.Tensor) and lat_v.ndim == 5 and lat_v.shape[2] >= 2 and float(lat_v[:, :, -1:, :, :].detach().abs().max().item()) > 1e-04 else f0_win
    f_mid_win = (0.5 * (f0_win + f_end_win)) if (isinstance(f0_win, torch.Tensor) and isinstance(f_end_win, torch.Tensor)) else f0_win
    orig_m_opts = _snapshot_model_options_07(model)
    active_m = model
    base_cb = None
    rescue_cb = None
    res_cache_telemetry = None
    hourglass_telemetry = None
    prev_fp16_acc = getattr(torch.backends.cuda.matmul, 'allow_fp16_accumulation', False) if hasattr(torch.backends, 'cuda') and hasattr(torch.backends.cuda, 'matmul') else False
    raw_sample_fn = getattr(comfy.sample.sample, '_multigpu_original', getattr(comfy.sample.sample, '__wrapped__', comfy.sample.sample))
    try:
        active_m = _attach_temporal_continuity_lock(
            model,
            accum_so_far if win_idx > 0 else None,
            overlap_t=overlap_t,
            cur_len=cur_t_len,
            temporal_rigidity=temporal_rigidity,
            suno_audio_anchor=suno_audio_anchor,
            master_lat_stats=master_lat_stats,
            viseme_env_win=viseme_env_win,
            mocap_deltas_win=mocap_deltas_win,
            motion_physics_mode=motion_physics_mode,
            motion_strength=motion_strength,
            anatomical_zones=anatomical_zones,
            win_start_latent=f0_win,
            win_mid_latent=f_mid_win,
            win_end_latent=f_end_win,
            allow_camera_movement=allow_camera_movement,
            mutate_in_place=True,
        )
        pre_m_opts_nag = getattr(active_m, 'model_options', {}) if hasattr(active_m, 'model_options') and isinstance(getattr(active_m, 'model_options'), dict) else {}
        is_distilled_for_nag = (
            bool(pre_m_opts_nag.get('has_turbo_lora', False))
            or bool(pre_m_opts_nag.get('unet_has_baked_turbo', False))
            or bool(pre_m_opts_nag.get('ez_has_turbo_lora', False))
            or bool(pre_m_opts_nag.get('ez_has_baked_turbo', False))
            or (int(steps) <= 12 and float(cfg) <= 1.25)
        )
        is_sde_for_nag = _is_stochastic_sde_sampler(sampler_name)
        # Never over-extrapolate the 8-step DMD distilled audio head at 2.5x-2.65x (prevents broadband static/hiss),
        # but allow a dedicated 2.15x cap when no_model_music=True so NAG actively suppresses MiniMax H3's piano/synth prior at CFG=1.0.
        if bool(no_model_music):
            eff_audio_nag_cap = 2.15 if (is_distilled_for_nag or is_sde_for_nag) else 2.35
        else:
            eff_audio_nag_cap = 1.35 if (is_distilled_for_nag or is_sde_for_nag) else 1.65
        user_nag_on = bool(enable_nag) and float(nag_scale or 1.0) > 1.001
        auto_audio_only_nag = bool(no_model_music) and (not user_nag_on) and (float(cfg or 1.0) <= 1.25)
        if user_nag_on or auto_audio_only_nag:
            try:
                from .engine_ez_04_cinematrix_krea2_sampler import attach_nag_model_wrapper
                if user_nag_on:
                    eff_vid_nag_scale = float(nag_scale)
                    eff_vid_nag_alpha = float(nag_alpha)
                    eff_aud_nag_scale = min(float(nag_scale), float(eff_audio_nag_cap)) if bool(no_model_music) else 0.0
                    eff_aud_nag_alpha = max(float(nag_alpha or 0.25), 0.38) if bool(no_model_music) else 0.0
                    eff_aud_nag_ceil = 1.00 if bool(no_model_music) else 0.80
                    if bool(no_model_music) and int(win_idx) == 0:
                        print(f'[EZ-SAMPLER-07] 🔇 Full-Step Anti-Music Audio NAG aktiv (steg 1-{int(steps)}, audio_scale={eff_aud_nag_scale:.2f}, audio_alpha={eff_aud_nag_alpha:.2f}, video Step-1 låst vid ceil=0.80).')
                else:
                    eff_vid_nag_scale = 1.0
                    eff_vid_nag_alpha = 0.0
                    eff_aud_nag_scale = 2.05
                    eff_aud_nag_alpha = 0.42
                    eff_aud_nag_ceil = 1.00
                    if int(win_idx) == 0:
                        print(f'[EZ-SAMPLER-07] 🔇 Auto Full-Step Audio-Only Anti-Music NAG aktiv vid CFG={float(cfg or 1.0):.2f} (steg 1-{int(steps)}, audio_scale={eff_aud_nag_scale:.2f}, alpha={eff_aud_nag_alpha:.2f} — videoströmmen helt orörd).')
                active_m = attach_nag_model_wrapper(
                    active_m,
                    negative,
                    enable_nag=True,
                    nag_scale=eff_vid_nag_scale,
                    nag_tau=float(nag_tau or 2.5),
                    nag_alpha=eff_vid_nag_alpha,
                    nag_sigma_floor=0.10 if bool(no_model_music) else 0.12,
                    audio_nag_scale_cap=eff_audio_nag_cap,
                    nag_sigma_ceil=0.80,
                    protect_anchor_frames=1,
                    mutate_in_place=True,
                    audio_nag_scale=eff_aud_nag_scale,
                    audio_nag_alpha=eff_aud_nag_alpha,
                    audio_nag_sigma_ceil=eff_aud_nag_ceil,
                )
            except Exception as nag_err:
                print(f'[EZ-SAMPLER-07] ⚠️ NAG wrapper fallback notice: {nag_err}')
        vocal_guard_active = bool(
            is_vocal_scene_active
            or suno_audio_anchor is not None
            or viseme_env_win is not None
            or str(motion_physics_mode or '').startswith('expressive_vocal')
        )
        nag_is_active_07 = bool(user_nag_on or auto_audio_only_nag)
        (active_m, res_cache_telemetry) = attach_audio_safe_h3_residual_cache_wrapper(
            active_m,
            total_steps=int(steps),
            acceleration_mode=blackwell_h3_acceleration,
            is_vocal_or_lipsync_active=vocal_guard_active,
            mutate_in_place=True,
            sampler_name=str(sampler_name or ''),
            is_continuation_window=(int(win_idx) >= 1),
            nag_active=nag_is_active_07,
        )
        try:
            from .engine_ez_adaptive_token_hourglass import attach_adaptive_token_hourglass_wrapper
            _hg_opts_07 = getattr(active_m, 'model_options', {}) if hasattr(active_m, 'model_options') and isinstance(getattr(active_m, 'model_options'), dict) else {}
            _hg_arch_07 = str(_hg_opts_07.get('ez_video_arch', 'minimax_h3') or 'minimax_h3')
            _hg_lh = int(target_hw[0]) if isinstance(target_hw, tuple) else 0
            _hg_lw = int(target_hw[1]) if isinstance(target_hw, tuple) else 0
            (active_m, hourglass_telemetry) = attach_adaptive_token_hourglass_wrapper(
                active_m,
                token_hourglass_mode=str(token_hourglass_mode or 'Balanced (Full-Res Final 25% + Face Lock)'),
                face_protection_ratio=float(hourglass_face_protection if hourglass_face_protection is not None else 0.20),
                video_arch=_hg_arch_07,
                latent_t=int(cur_t_len),
                latent_h=_hg_lh,
                latent_w=_hg_lw,
                pixel_w=int(pixel_w or 0),
                pixel_h=int(pixel_h or 0),
                anatomical_zones=anatomical_zones,
                refpack_active=bool(refpack_active),
                is_vocal_or_lipsync_active=vocal_guard_active,
                ez17_pass_hint=str(ez17_hourglass_pass_hint or ''),
                step_progress_fn=lambda: float(_BLACKWELL_ATTN_RUNTIME_STATE.get('step_progress', 0.0) or 0.0),
                is_aimdo_active=bool(_BLACKWELL_ATTN_RUNTIME_STATE.get('aimdo_active', False)),
                total_steps=int(steps),
            )
            if isinstance(hourglass_telemetry, dict) and hourglass_telemetry.get('enabled') and int(win_idx) == 0:
                _hg_cfg = hourglass_telemetry.get('config') or {}
                print(
                    f"[EZ-SAMPLER-07] ⏳ Adaptive Token Hourglass active ({_hg_cfg.get('video_arch', 'minimax_h3')} · "
                    f"waist blocks {_hg_cfg.get('waist_start', 0)}..{_hg_cfg.get('waist_end', 0)}/{_hg_cfg.get('num_blocks', 0)} · "
                    f"-{hourglass_telemetry.get('token_reduction_pct', 0.0):.1f}% bg tokens · "
                    f"{hourglass_telemetry.get('protected_token_pct', 0.0):.1f}% face/detail locked · "
                    f"full-res tail >= {int(round(float(_hg_cfg.get('step_cutoff_progress', 0.75)) * 100))}%)."
                )
        except Exception as _hg_err:
            print(f'[EZ-SAMPLER-07] ⚠️ Adaptive Token Hourglass fail-open notice: {_hg_err}')
            hourglass_telemetry = None
        try:
            from .engine_ez_01_cinematrix_canvas_ingest import enforce_cinematrix_thermal_shield
            enforce_cinematrix_thermal_shield(
                f'MiniMax-Win{win_idx + 1}/{total_wins}-Start',
                tier_profile=tier_profile,
                force_inter_stage_pause=True,
            )
        except Exception:
            enforce_cinematrix_thermal_shield = None
        m_opts_win = getattr(active_m, 'model_options', {}) if hasattr(active_m, 'model_options') and isinstance(getattr(active_m, 'model_options'), dict) else {}
        is_hyperflow_win = is_hyperflow_active_for_sampling(sampler_name, m_opts_win, None)
        if is_hyperflow_win:
            active_m = attach_hyperflow_two_time_step_wrapper(active_m, total_steps=int(steps), mutate_in_place=True)
            m_opts_win = getattr(active_m, 'model_options', {}) if hasattr(active_m, 'model_options') and isinstance(getattr(active_m, 'model_options'), dict) else {}
        is_user_low_step_run = (int(steps) <= 12) and (float(cfg) <= 1.25)
        is_h3_turbo_win = (str(m_opts_win.get('ez_video_arch', '')) == 'minimax_h3') and (bool(m_opts_win.get('unet_has_baked_turbo', False)) or bool(m_opts_win.get('has_turbo_lora', False)) or is_hyperflow_win or is_user_low_step_run)
        user_fp16_pref = bool(m_opts_win.get('enable_fp16_accumulation', True))
        is_low_step_multistep = (int(steps) <= 10) and ('multistep' in str(sampler_name or '').lower())
        if str(sampler_name or '').strip().lower() in (HYPERFLOW_SAMPLER_NAME, 'hyperflow'):
            eff_sampler_name = 'euler'
        elif (not is_h3_turbo_win) and (not is_user_low_step_run) and int(win_idx) >= 4 and int(total_wins) >= 6 and is_low_step_multistep:
            eff_sampler_name = 'euler'
        else:
            eff_sampler_name = sampler_name
        eff_steps = max(1, int(steps))
        use_fp16_acc = (int(win_idx) == 0) and user_fp16_pref and (is_h3_turbo_win or (not is_low_step_multistep))
        base_cb = latent_preview.prepare_callback(active_m, eff_steps)
        _BLACKWELL_ATTN_RUNTIME_STATE['step_progress'] = 0.0
        _BLACKWELL_ATTN_RUNTIME_STATE['is_stochastic_sde'] = bool(_is_stochastic_sde_sampler(eff_sampler_name))
        _BLACKWELL_ATTN_RUNTIME_STATE['total_steps'] = int(eff_steps)
        _BLACKWELL_ATTN_RUNTIME_STATE['win_idx'] = int(win_idx)

        def _ez_av_callback(step, x0, x, total_steps):
            _BLACKWELL_ATTN_RUNTIME_STATE['step_progress'] = float(step + 1) / float(max(1, int(total_steps)))
            if callable(enforce_cinematrix_thermal_shield):
                enforce_cinematrix_thermal_shield(
                    f'MiniMax-Win{win_idx + 1}/{total_wins}-Step{step + 1}/{total_steps}',
                    tier_profile=tier_profile,
                    step_idx=int(step),
                    total_steps=int(total_steps),
                )
            if callable(base_cb):
                try:
                    v0 = _unpack_av_tensors(x0)[0]
                    frame_4d = v0[:, :, v0.shape[2] // 2, :, :] if isinstance(v0, torch.Tensor) and v0.ndim == 5 else v0
                    base_cb(step, frame_4d, x, total_steps)
                except Exception as _ez_diag_err:
                    _ez_diag_warn('_ez_av_callback:3923', _ez_diag_err)
            if step == total_steps - 1 or (step > 0 and step % max(2, total_steps // 2) == 0):
                _emit_minipyav_live_video_preview(x0, win_idx, total_wins, step + 1, total_steps, ref_rgb=preview_ref_rgb, calib_decoder=preview_calib_decoder)

        if hasattr(torch.backends, 'cuda') and hasattr(torch.backends.cuda, 'matmul'):
            torch.backends.cuda.matmul.allow_fp16_accumulation = bool(use_fp16_acc)
        has_live_neg = (
            isinstance(negative, list)
            and len(negative) > 0
            and isinstance(negative[0], (list, tuple))
            and isinstance(negative[0][0], torch.Tensor)
            and float(negative[0][0].detach().float().abs().max().item()) > 1e-05
        )
        out_w = None
        has_audio_sync_anchor = suno_audio_anchor is not None
        is_distilled_active_m = bool(
            m_opts_win.get('has_turbo_lora', False)
            or m_opts_win.get('unet_has_baked_turbo', False)
            or m_opts_win.get('ez_has_turbo_lora', False)
            or m_opts_win.get('ez_has_baked_turbo', False)
            or is_user_low_step_run
        )
        allow_dual_cfg_guard = (not is_distilled_active_m) and (
            bool(early_cut_cfg_anchor) or (bool(early_guard_cfg) and float(cfg) > 1.05)
        )
        if allow_dual_cfg_guard and float(cfg) <= (1.25 if bool(early_guard_cfg) else 1.15) and int(eff_steps) >= 12 and has_live_neg:
            try:
                anchor_steps = min(2, max(1, int(eff_steps) // 6))
                guard_cfg_val = max(float(cfg), 2.08) if bool(early_cut_cfg_anchor) else max(float(cfg), 1.85)
                post_guard_cfg = min(float(cfg), 1.05) if (bool(early_guard_cfg) and not bool(early_cut_cfg_anchor) and float(cfg) > 1.15) else float(cfg)
                mid_w = raw_sample_fn(active_m, noise_w, eff_steps, guard_cfg_val, eff_sampler_name, scheduler, positive, negative, latent_w, denoise=denoise, disable_noise=False, start_step=0, last_step=anchor_steps, force_full_denoise=False, noise_mask=noise_mask_w, callback=_ez_av_callback, disable_pbar=disable_pbar, seed=seed)
                if has_audio_sync_anchor and mid_w is not None:
                    orig_lat_list = _unpack_av_tensors(latent_w)
                    mid_list = _unpack_av_tensors(mid_w)
                    if len(orig_lat_list) > 1 and len(mid_list) > 1 and isinstance(orig_lat_list[1], torch.Tensor) and isinstance(mid_list[1], torch.Tensor) and orig_lat_list[1].shape == mid_list[1].shape:
                        mid_list[1] = orig_lat_list[1].to(device=mid_list[1].device, dtype=mid_list[1].dtype).clone()
                        mid_w = _sanitize_minimax_patchify_tree(_repack_av_tensors(mid_w, mid_list))
                zero_noise_w = _sanitize_minimax_patchify_tree(_repack_av_tensors(noise_w, [torch.zeros_like(t_n) if isinstance(t_n, torch.Tensor) else t_n for t_n in _unpack_av_tensors(noise_w)]))
                out_w = raw_sample_fn(active_m, zero_noise_w, eff_steps, post_guard_cfg, eff_sampler_name, scheduler, positive, negative, mid_w, denoise=denoise, disable_noise=True, start_step=anchor_steps, last_step=eff_steps, force_full_denoise=True, noise_mask=noise_mask_w, callback=_ez_av_callback, disable_pbar=disable_pbar, seed=seed)
            except Exception:
                out_w = None
        if out_w is None:
            out_w = raw_sample_fn(active_m, noise_w, eff_steps, cfg, eff_sampler_name, scheduler, positive, negative, latent_w, denoise=denoise, disable_noise=False, start_step=None, last_step=None, force_full_denoise=True, noise_mask=noise_mask_w, callback=_ez_av_callback, disable_pbar=disable_pbar, seed=seed)
        cand_vid_w = _unpack_av_tensors(out_w)[0]
        ref_hf_w = (master_lat_stats or {}).get('w0_hf_std') if isinstance(master_lat_stats, dict) else None
        if _detect_latent_solver_static_collapse(cand_vid_w, ref_hf_w):
            print(f'[EZ-SAMPLER-07] 🛡️ Solver static collapse detected in Window {win_idx + 1}/{total_wins}; re-sampling cleanly with Euler FP32...')
            if isinstance(res_cache_telemetry, dict):
                res_cache_telemetry['enabled'] = False
                _cleanup_rc_rescue = res_cache_telemetry.get('cleanup')
                if callable(_cleanup_rc_rescue):
                    _cleanup_rc_rescue()
            if hasattr(torch.backends, 'cuda') and hasattr(torch.backends.cuda, 'matmul'):
                torch.backends.cuda.matmul.allow_fp16_accumulation = False
            rescue_steps = max(1, int(steps))
            rescue_seed = int(seed) + 7919
            rescue_noise = _sanitize_minimax_patchify_tree(comfy.sample.prepare_noise(latent_w, rescue_seed, None))
            rescue_cb = latent_preview.prepare_callback(active_m, rescue_steps)

            def _ez_rescue_callback(step, x0, x, total_steps):
                if callable(rescue_cb):
                    try:
                        v0_r = _unpack_av_tensors(x0)[0]
                        f4_r = v0_r[:, :, v0_r.shape[2] // 2, :, :] if isinstance(v0_r, torch.Tensor) and v0_r.ndim == 5 else v0_r
                        rescue_cb(step, f4_r, x, total_steps)
                    except Exception as _ez_diag_err:
                        _ez_diag_warn('_ez_rescue_callback:3989', _ez_diag_err)
                if step == total_steps - 1:
                    _emit_minipyav_live_video_preview(x0, win_idx, total_wins, step + 1, total_steps, ref_rgb=preview_ref_rgb, calib_decoder=preview_calib_decoder)
            out_w = raw_sample_fn(active_m, rescue_noise, rescue_steps, cfg, 'euler', scheduler, positive, negative, latent_w, denoise=denoise, disable_noise=False, start_step=None, last_step=None, force_full_denoise=True, noise_mask=noise_mask_w, callback=_ez_rescue_callback, disable_pbar=disable_pbar, seed=rescue_seed)
    finally:
        if isinstance(hourglass_telemetry, dict):
            if isinstance(hourglass_telemetry_out, list):
                hourglass_telemetry_out.append({k: v for (k, v) in hourglass_telemetry.items() if k != 'cleanup'})
            _cleanup_hg_fin = hourglass_telemetry.get('cleanup')
            if callable(_cleanup_hg_fin):
                _cleanup_hg_fin()
        if isinstance(res_cache_telemetry, dict):
            _cleanup_rc_fin = res_cache_telemetry.get('cleanup')
            if callable(_cleanup_rc_fin):
                _cleanup_rc_fin()
        if hasattr(torch.backends, 'cuda') and hasattr(torch.backends.cuda, 'matmul'):
            torch.backends.cuda.matmul.allow_fp16_accumulation = prev_fp16_acc
        _restore_model_options_07(model, orig_m_opts)
        _cleanup_ephemeral_loaded_patcher(active_m, model)
        base_cb = None
        rescue_cb = None
        res_cache_telemetry = None
        hourglass_telemetry = None
        active_m = None
    return _offload_completed_chunk_to_cpu(out_w)

def resolve_preset_coupled_temporal_rigidity(
    temporal_rigidity: float,
    continuity_mode: str = '',
    subject_stance_posture: str = '',
    body_choreography_preset: str = '',
    motion_physics_mode: str = '',
) -> float:
    base_rig = max(0.25, min(1.0, float(temporal_rigidity)))
    cont_low = str(continuity_mode or '').strip().lower()
    st_low = str(subject_stance_posture or '').strip().lower()
    ch_low = str(body_choreography_preset or '').strip().lower()
    ph_low = str(motion_physics_mode or '').strip().lower()
    eff_rig = base_rig
    if cont_low == 'continuous_one_shot':
        eff_rig = min(eff_rig, 0.60)
    elif cont_low == 'hollywood_multi_scene_cuts':
        eff_rig = min(eff_rig, 0.70)
    if (
        any(ch_low.startswith(k) for k in ('nsfw_rhythmic_intimate', 'dance_sensual_club', 'dance_music_video', 'running_action', 'combat_heavy'))
        or ph_low == 'hyper_kinetic_unnatural'
    ):
        eff_rig = min(eff_rig, 0.46)
    elif (
        any(ch_low.startswith(k) for k in ('nsfw_sensual_solo', 'catwalk_runway', 'combat_guard', 'story_multi_act'))
        or any(st_low.startswith(k) for k in ('kneeling_crouching', 'sitting_', 'reclining_', 'lying_', 'nsfw_solo', 'nsfw_threesome', 'nsfw_orgy'))
        or ph_low == 'stylized_2d_sakuga'
    ):
        eff_rig = min(eff_rig, 0.56)
    elif ph_low.startswith('expressive_vocal'):
        eff_rig = min(eff_rig, 0.58)
    return float(eff_rig)


def execute_temporal_chunked_sampling(model, positive, negative, latent_dict: dict, seed: int, steps: int, cfg: float, sampler_name: str, scheduler: str, denoise: float, enable_latent_2x_upscale: bool, previous_latent_opt=None, tier_profile: dict=None, anatomy_cfg: dict=None, enable_nag: bool=False, nag_scale: float=3.0, nag_tau: float=2.5, nag_alpha: float=0.25, blackwell_h3_acceleration: str='Auto (Safe Joint-AV Turbo)', token_hourglass_mode: str='Balanced (Full-Res Final 25% + Face Lock)', hourglass_face_protection: float=0.20, ez17_hourglass_pass_hint: str=''):
    if hasattr(comfy.model_management, 'throw_exception_if_processing_interrupted'):
        comfy.model_management.throw_exception_if_processing_interrupted()
    _install_sage_attention_oom_guard(model=model, acceleration_mode=blackwell_h3_acceleration)
    hourglass_window_reports = []
    prof = dict(tier_profile) if isinstance(tier_profile, dict) else dict(latent_dict.get('hardware_tier_profile', {})) if isinstance(latent_dict.get('hardware_tier_profile'), dict) else {}
    anat = dict(anatomy_cfg) if isinstance(anatomy_cfg, dict) else {}
    is_auto_dock = str(anat.get('autopilot_mode', 'auto')).lower().startswith('auto')
    outlier_suppression = 0.35 if is_auto_dock else max(0.28, float(anat.get('latent_outlier_suppression', 0.35)))
    temporal_rigidity = float(anat.get('temporal_identity_rigidity', 0.88))
    is_licensed = bool(prof.get('is_licensed', True))
    m_opts = getattr(model, 'model_options', {}) if hasattr(model, 'model_options') and isinstance(getattr(model, 'model_options'), dict) else {}
    has_turbo_lora = bool(m_opts.get('has_turbo_lora', False)) or bool(m_opts.get('unet_has_baked_turbo', False))
    unet_baked_turbo = bool(m_opts.get('unet_has_baked_turbo', False))
    unet_baked_turbo_verified = bool(m_opts.get('unet_baked_turbo_verified', False))
    has_external_turbo_lora = bool(m_opts.get('has_external_turbo_lora', False))
    cum_lora_gain = float(m_opts.get('cumulative_lora_vis_gain', 0.0) or 0.0)
    is_hyperflow_run = is_hyperflow_active_for_sampling(sampler_name, m_opts, latent_dict)
    is_turbo_run = has_turbo_lora or is_hyperflow_run or int(steps) <= 12
    if is_hyperflow_run and float(cfg) >= 1.5:
        print(f'[EZ-SAMPLER-07] ⚡ HyperFlow (t, r) aktiv med CFG {float(cfg):.2f} -> sänker automatiskt till 1.00 för destillerad HyperFlow-konsistens.')
        cfg = 1.0
    elif unet_baked_turbo_verified and float(cfg) >= 1.5:
        print(f'[EZ-SAMPLER-07] ⚡ Filverifierad inbakad Turbo/PDD-UNet detekterad med CFG {float(cfg):.2f} -> sänker automatiskt till 1.05 (förhindrar destillerings-översaturering).')
        cfg = 1.05
    elif has_external_turbo_lora and float(cfg) >= 2.2:
        cfg = 1.05
    elif unet_baked_turbo_verified and cum_lora_gain >= 0.45 and float(cfg) > 1.10:
        cfg = 1.05
    steps = max(1, int(steps))
    print(f'[EZ-SAMPLER-07] 🎯 Kör exakt användarval: steps={steps} | cfg={float(cfg):.2f} | sampler={sampler_name} | scheduler={scheduler} | baked_turbo_verified={bool(unet_baked_turbo_verified)} | turbo_lora={bool(has_external_turbo_lora)} | hyperflow={bool(is_hyperflow_run)}')
    if float(denoise) < 0.999:
        denoise = 1.0
    orig_input_model = model
    shift_override_model = None
    materialized_ref2va_cut_model = None
    if is_hyperflow_run and float(m_opts.get('shift_video', 5.0) or 5.0) < 9.0 and str(m_opts.get('ez_video_arch', 'minimax_h3')) == 'minimax_h3':
        try:
            from comfy_extras.nodes_minimax_h3 import MiniMaxH3SigmaShift
            s_out_hf = MiniMaxH3SigmaShift.execute(model, 12.0, 3.0)
            shifted_hf = s_out_hf[0] if isinstance(s_out_hf, (tuple, list)) or hasattr(s_out_hf, '__getitem__') else s_out_hf
            if shifted_hf is not None and shifted_hf is not orig_input_model:
                shift_override_model = shifted_hf
                model = shifted_hf
                if hasattr(model, 'model_options') and isinstance(model.model_options, dict):
                    model.model_options['shift_video'] = 12.0
                    model.model_options['shift_audio'] = 3.0
                    model.model_options['is_hyperflow'] = True
        except Exception as _ez_diag_err:
            _ez_diag_warn('execute_temporal_chunked_sampling:4089', _ez_diag_err)
    elif (not is_hyperflow_run) and is_turbo_run and float(m_opts.get('shift_video', 5.0)) > 7.0 and str(m_opts.get('ez_video_arch', 'minimax_h3')) == 'minimax_h3':
        try:
            from comfy_extras.nodes_minimax_h3 import MiniMaxH3SigmaShift
            s_out = MiniMaxH3SigmaShift.execute(model, 5.0, 3.0)
            shifted_m = s_out[0] if isinstance(s_out, (tuple, list)) or hasattr(s_out, '__getitem__') else s_out
            if shifted_m is not None and shifted_m is not orig_input_model:
                shift_override_model = shifted_m
                model = shifted_m
        except Exception as _ez_diag_err:
            _ez_diag_warn('execute_temporal_chunked_sampling:4099', _ez_diag_err)
    upscale_chunk_t = max(4, int(prof.get('upscale_chunk_t', 8) or 8))
    aggressive_purge = bool(prof.get('aggressive_vram_purge', not is_licensed))
    inter_window_purge = bool(prof.get('inter_window_vram_purge', False))
    cont_ctx = dict(latent_dict.get('ez_continuation_ctx')) if isinstance(latent_dict.get('ez_continuation_ctx'), dict) else {}
    cont_ctx['active_cfg'] = float(cfg)
    cont_ctx['enable_nag'] = bool(enable_nag) and float(nag_scale or 1.0) > 1.001
    active_motion_mode = str(latent_dict.get('motion_physics_mode', cont_ctx.get('motion_physics_mode', 'natural_organic')) or 'natural_organic')
    raw_phys_init_07 = str(cont_ctx.get('raw_motion_physics_mode', latent_dict.get('raw_motion_physics_mode', '')) or '').strip().lower()
    aud_mode_init_07 = str(latent_dict.get('audio_soundtrack_mode') or cont_ctx.get('audio_soundtrack_mode') or '').strip().lower()
    raw_prompt_init_07 = str(cont_ctx.get('raw_timeline_prompt') or cont_ctx.get('timeline_prompt') or '').strip()
    has_dialogue_init_07 = bool(
        not aud_mode_init_07.startswith(('sfx_only', 'instrumental_bgm'))
        and re.search(r'(?is)<\s*d\s*>[^<]{2,}<\s*/\s*d\s*>', raw_prompt_init_07)
    )
    if has_dialogue_init_07 or bool(cont_ctx.get('is_vocal_scene')) or bool(latent_dict.get('is_vocal_scene')):
        if has_dialogue_init_07:
            cont_ctx['is_vocal_scene'] = True
        if active_motion_mode == 'natural_organic' and (not raw_phys_init_07 or raw_phys_init_07.startswith('auto')):
            active_motion_mode = 'expressive_vocal_mocap'
    active_motion_strength = float(latent_dict.get('motion_transfer_strength', cont_ctx.get('motion_transfer_strength', 0.65)) or 0.65)
    full_mocap_deltas = latent_dict.get('mocap_latent_deltas') if isinstance(latent_dict.get('mocap_latent_deltas'), torch.Tensor) else cont_ctx.get('mocap_latent_deltas')
    active_anat_zones = latent_dict.get('anatomical_latent_zones') if isinstance(latent_dict.get('anatomical_latent_zones'), dict) else cont_ctx.get('anatomical_latent_zones')
    if isinstance(active_anat_zones, dict) and isinstance(anat, dict) and len(anat) > 0:
        active_anat_zones = dict(active_anat_zones)
        active_anat_zones['dock_cfg'] = dict(anat)
    if aggressive_purge or not bool(prof.get('persistent_vram_weights', False)):
        if hasattr(comfy.model_management, 'unload_all_models'):
            comfy.model_management.unload_all_models()
        comfy.model_management.soft_empty_cache()
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    raw_samples = _offload_completed_chunk_to_cpu(latent_dict['samples'])
    base_noise_mask = latent_dict.get('noise_mask', None)
    is_h3_arch = str(m_opts.get('ez_video_arch', cont_ctx.get('video_arch', 'minimax_h3'))).lower() == 'minimax_h3'
    if is_h3_arch:
        try:
            from comfy.nested_tensor import NestedTensor
            u_raw = _unpack_av_tensors(raw_samples)
            if len(u_raw) == 1 and isinstance(u_raw[0], torch.Tensor) and u_raw[0].ndim == 5:
                v_5d = u_raw[0]
                v_px = _h3_tokens_to_frames(int(v_5d.shape[2]))
                a_t = _h3_frames_to_audio_steps(v_px)
                a_4d = torch.zeros((int(v_5d.shape[0]), 32, 2, a_t), dtype=v_5d.dtype, device=v_5d.device)
                raw_samples = NestedTensor([v_5d, a_4d])
                if isinstance(base_noise_mask, torch.Tensor):
                    am_4d = torch.ones((int(v_5d.shape[0]), 1, 1, a_t), dtype=base_noise_mask.dtype, device=base_noise_mask.device)
                    base_noise_mask = NestedTensor([base_noise_mask, am_4d])
        except Exception as _ez_diag_err:
            _ez_diag_warn('execute_temporal_chunked_sampling:4149', _ez_diag_err)
    fixed_samples = comfy.sample.fix_empty_latent_channels(model, raw_samples)
    batch_inds = latent_dict.get('batch_index', None)
    disable_pbar = not comfy.utils.PROGRESS_BAR_ENABLED
    raw_overlap = int(latent_dict.get('overlap_frames', 8))
    if is_h3_arch:
        raw_cycles_in = latent_dict.get('h3_total_cycles', cont_ctx.get('h3_total_cycles', None))
        if raw_cycles_in is None:
            h3_total_cycles = 0 if raw_overlap < 14 else (1 if raw_overlap < 31 else 2)
        else:
            h3_total_cycles = max(0, min(2, int(raw_cycles_in)))
        h3_soft_ramp_tokens = max(0, min(2, int(latent_dict.get('h3_soft_ramp_tokens', cont_ctx.get('h3_soft_ramp_tokens', 0)) or 0)))
        overlap_t = 2 + 5 * h3_total_cycles
    else:
        h3_total_cycles = 0
        h3_soft_ramp_tokens = 0
        overlap_t = max(1, min(3, max(1, (raw_overlap + 3) // 4)))
    primary_vid_t = _unpack_av_tensors(fixed_samples)[0]
    total_t = int(primary_vid_t.shape[2]) if isinstance(primary_vid_t, torch.Tensor) and primary_vid_t.ndim == 5 else 1
    num_macro_segments = max(1, int(cont_ctx.get('num_macro_segments', 1) or 1))
    seg_pixel_frames = int(cont_ctx.get('macro_segment_frames', latent_dict.get('total_frames', 243 if is_h3_arch else 241)) or (243 if is_h3_arch else 241))
    if (float(cfg) > 1.001 or (bool(enable_nag) and float(nag_scale or 1.0) > 1.001)) and cont_ctx.get('video_clip') is not None and str(cont_ctx.get('negative_prompt', '') or '').strip():
        try:
            if isinstance(negative, list) and len(negative) > 0 and isinstance(negative[0][0], torch.Tensor) and (float(negative[0][0].abs().max().item()) < 1e-06):
                v_clip = cont_ctx['video_clip']
                neg_str = str(cont_ctx['negative_prompt']).strip()
                try:
                    from .engine_ez_02_cinematrix_qwenvl_timeline import sanitize_modern_dit_negative_prompt
                    neg_str = sanitize_modern_dit_negative_prompt(neg_str, strip_audio_video=False, strip_cjk=True, max_terms=64) or neg_str
                except Exception as _ez_diag_err:
                    _ez_diag_warn('execute_temporal_chunked_sampling:4179', _ez_diag_err)
                raw_neg = v_clip.encode_from_tokens_scheduled(v_clip.tokenize(neg_str))
                pos_meta = dict(positive[0][1]) if positive and len(positive[0]) > 1 and isinstance(positive[0][1], dict) else {}
                negative = [[item[0].detach().cpu(), {**pos_meta, **(dict(item[1]) if len(item) > 1 and isinstance(item[1], dict) else {})}] for item in raw_neg]
        except Exception as _ez_diag_err:
            _ez_diag_warn('execute_temporal_chunked_sampling:4184', _ez_diag_err)
    def _slice_mocap_deltas_for_window(mocap_5d, vid_t_5d, seg_i: int, n_wins: int, eff_ov_t: int):
        req_dt = max(1, int(vid_t_5d.shape[2]) - 1)
        tot_dt = int(mocap_5d.shape[2])
        if n_wins <= 1 or tot_dt <= 1:
            return mocap_5d
        fps_mc = max(1.0, float(latent_dict.get('frame_rate', cont_ctx.get('frame_rate', 24.0)) or 24.0))
        tot_px_mc = float(cont_ctx.get('total_target_frames', latent_dict.get('total_frames', 0)) or 0)
        if int(vid_t_5d.shape[1]) == 24:
            win_px_mc = max(5, int(seg_pixel_frames) if int(seg_pixel_frames) >= 22 else _h3_tokens_to_frames(int(vid_t_5d.shape[2])))
            ov_px_mc = _h3_tokens_to_frames(int(eff_ov_t)) if int(eff_ov_t) >= 2 else 1
        else:
            win_px_mc = max(5, (int(vid_t_5d.shape[2]) - 1) * 4 + 1)
            ov_px_mc = max(4, (max(1, int(eff_ov_t)) - 1) * 4 + 1) if int(eff_ov_t) > 1 else 4
        stride_px_mc = max(1, win_px_mc - ov_px_mc)
        tot_dur_mc = max(float(win_px_mc), tot_px_mc if tot_px_mc >= float(win_px_mc) else float((n_wins - 1) * stride_px_mc + win_px_mc)) / fps_mc
        w_start_s = float(seg_i * stride_px_mc) / fps_mc
        w_end_s = min(tot_dur_mc, w_start_s + float(win_px_mc) / fps_mc)
        f0 = max(0.0, min(1.0, w_start_s / max(1e-04, tot_dur_mc)))
        f1 = max(f0, min(1.0, w_end_s / max(1e-04, tot_dur_mc)))
        d0 = min(max(0, int(round(f0 * float(tot_dt)))), max(0, tot_dt - 1))
        d1 = min(tot_dt, max(d0 + 1, int(round(f1 * float(tot_dt)))))
        if tot_dt >= req_dt and (d1 - d0) < req_dt:
            d1 = min(tot_dt, d0 + req_dt)
            d0 = max(0, d1 - req_dt)
        return mocap_5d[:, :, d0:d1, :, :]

    def _inject_suno_audio_latent_conditioning(av_lat_obj, mask_obj, seg_i: int=0, n_wins: int=1, eff_ov_t: int=1):
        latent_dict.pop('_ez_active_suno_audio_latent', None)
        latent_dict.pop('_ez_active_viseme_envelope', None)
        latent_dict.pop('_ez_active_mocap_deltas', None)
        t_list = _unpack_av_tensors(av_lat_obj)
        vid_t = t_list[0] if len(t_list) > 0 and isinstance(t_list[0], torch.Tensor) else None
        if isinstance(full_mocap_deltas, torch.Tensor) and full_mocap_deltas.ndim == 5 and isinstance(vid_t, torch.Tensor) and vid_t.ndim == 5 and vid_t.shape[2] >= 2:
            try:
                import torch.nn.functional as F
                req_dt = max(1, int(vid_t.shape[2]) - 1)
                mc_slice = _slice_mocap_deltas_for_window(full_mocap_deltas, vid_t, seg_i=seg_i, n_wins=n_wins, eff_ov_t=eff_ov_t)
                if mc_slice.shape[2:] != (req_dt, int(vid_t.shape[3]), int(vid_t.shape[4])):
                    mc_slice = F.interpolate(mc_slice.float(), size=(req_dt, int(vid_t.shape[3]), int(vid_t.shape[4])), mode='trilinear', align_corners=False)
                latent_dict['_ez_active_mocap_deltas'] = mc_slice.detach().cpu().float()
            except Exception as _ez_diag_err:
                _ez_diag_warn('_inject_suno_audio_latent_conditioning:4226', _ez_diag_err)
        s_cfg = latent_dict.get('suno_music_studio') or cont_ctx.get('suno_music_studio')
        a_vae = latent_dict.get('audio_vae_obj') or cont_ctx.get('audio_vae')
        aud_mode_07 = str(latent_dict.get('audio_soundtrack_mode') or (cont_ctx or {}).get('audio_soundtrack_mode') or '').strip().lower()
        if not isinstance(s_cfg, dict) or not s_cfg.get('active') or a_vae is None or not _is_nested_av_latent(av_lat_obj):
            return (av_lat_obj, mask_obj)
        s_mod_07 = str(s_cfg.get('audio_modality', '')).upper()
        s_is_inst_07 = bool(s_cfg.get('instrumental_only', False)) or s_mod_07 == 'INSTRUMENTAL_MUSIC'
        s_ref_auth_07 = bool(s_cfg.get('is_reference_video_audio', False)) and (
            bool(s_cfg.get('explicit_ref_audio_authorized', False))
            or not aud_mode_07.startswith(('sfx_only', 'instrumental_bgm'))
        )
        s_is_speech_or_ref_07 = (s_mod_07 == 'SPOKEN_WORD') or s_ref_auth_07
        s_explicit_bypass_07 = bool(latent_dict.get('bypass_suno_music', False)) or (
            bool(latent_dict.get('suno_bypassed', False) or (cont_ctx or {}).get('suno_bypassed', False))
            and not bool(s_cfg.get('active', False))
        )
        s_wired_07 = (not s_explicit_bypass_07) and bool(latent_dict.get('suno_wired_active', False) or (cont_ctx or {}).get('suno_wired_active', False) or s_cfg.get('suno_wired_active', False))
        s_allows_bgm_07 = s_is_inst_07 or (not bool(s_cfg.get('wants_lipsync', True))) or s_wired_07 or s_ref_auth_07
        s_is_bgm_underlay_07 = bool(
            aud_mode_07.startswith('sfx_speech_and_bgm_underlay')
            or latent_dict.get('bgm_underlay_mix_mode', False)
            or (cont_ctx or {}).get('bgm_underlay_mix_mode', False)
            or s_cfg.get('bgm_underlay_mix_mode', False)
            or (
                (aud_mode_07.startswith('sfx_and_speech') or ('no_music' in aud_mode_07 and not aud_mode_07.startswith('sfx_only')))
                and (s_is_inst_07 or 'cinematic_story_soundtrack' in str(s_cfg.get('performance_mode', '') or '').lower() or not bool(s_cfg.get('wants_lipsync', True)))
                and not s_is_speech_or_ref_07
            )
        )
        if (
            s_explicit_bypass_07
            or s_is_bgm_underlay_07
            or (bool(s_cfg.get('is_reference_video_audio', False)) and not s_ref_auth_07)
            or (aud_mode_07.startswith('sfx_only') and not s_wired_07 and not s_ref_auth_07)
            or ((aud_mode_07.startswith('sfx_and_speech') or ('no_music' in aud_mode_07 and not aud_mode_07.startswith('sfx_only'))) and not s_wired_07 and not s_is_speech_or_ref_07)
            or (aud_mode_07.startswith('instrumental_bgm') and not s_allows_bgm_07)
        ):
            return (av_lat_obj, mask_obj)
        if len(t_list) < 2 or not isinstance(t_list[0], torch.Tensor) or not isinstance(t_list[1], torch.Tensor):
            return (av_lat_obj, mask_obj)
        use_vocal_cond = (
            bool(s_cfg.get('wants_lipsync', False))
            or s_is_speech_or_ref_07
            or str(active_motion_mode or '').startswith('expressive_vocal')
        ) and not s_is_inst_07
        vocal_w32 = s_cfg.get('vocal_cond_waveform_32k') if use_vocal_cond else None
        wave_32k = vocal_w32 if (isinstance(vocal_w32, torch.Tensor) and vocal_w32.numel() >= 512) else s_cfg.get('waveform_32k')
        used_pre_isolated_vocal = isinstance(vocal_w32, torch.Tensor) and vocal_w32.numel() >= 512
        if not isinstance(wave_32k, torch.Tensor) or wave_32k.numel() < 512:
            return (av_lat_obj, mask_obj)
        try:
            import torch.nn.functional as F
            vid_t = t_list[0]
            aud_tmpl = t_list[1]
            w_3d = wave_32k.detach().cpu().float()
            if w_3d.ndim == 2:
                w_3d = w_3d.unsqueeze(0)
            n_tot = int(w_3d.shape[-1])
            sr_32k = int(s_cfg.get('sample_rate_32k', 32000) or 32000)
            fps_val = max(1.0, float(latent_dict.get('frame_rate', cont_ctx.get('frame_rate', 24.0)) or 24.0))
            if vid_t.ndim == 5 and int(vid_t.shape[1]) == 24:
                win_px_frames = max(5, int(seg_pixel_frames) if int(seg_pixel_frames) >= 22 else _h3_tokens_to_frames(int(vid_t.shape[2])))
                ov_px_stride = _h3_tokens_to_frames(int(eff_ov_t)) if int(eff_ov_t) >= 2 else 1
            else:
                win_px_frames = max(5, (int(vid_t.shape[2]) - 1) * 4 + 1) if vid_t.ndim == 5 else int(seg_pixel_frames)
                ov_px_stride = max(4, (max(1, int(eff_ov_t)) - 1) * 4 + 1) if int(eff_ov_t) > 1 else 4
            stride_px_frames = max(1, win_px_frames - ov_px_stride)
            start_sec = float(seg_i * stride_px_frames) / fps_val
            win_dur_sec = float(win_px_frames) / fps_val
            vis_4d = s_cfg.get('viseme_envelope_4d')
            vis_active_pct = 0.0
            if isinstance(vis_4d, torch.Tensor) and vis_4d.ndim == 2 and vis_4d.shape[0] >= 4 and vid_t.ndim == 5:
                v_f0 = max(0, int(round(start_sec * fps_val)))
                v_f1 = v_f0 + win_px_frames
                tot_vf = int(vis_4d.shape[1])
                if v_f0 >= tot_vf:
                    v_f0 = max(0, tot_vf - win_px_frames)
                    v_f1 = tot_vf
                v_seg = vis_4d[:4, v_f0:min(tot_vf, v_f1)].detach().cpu().float()
                if v_seg.shape[1] >= 2:
                    vis_active_pct = float((v_seg[0] > 0.14).float().mean().item()) * 100.0
                    v_lat_env = F.interpolate(v_seg.unsqueeze(0), size=int(vid_t.shape[2]), mode='linear', align_corners=False).squeeze(0)
                    latent_dict['_ez_active_viseme_envelope'] = v_lat_env.detach().cpu()
            s0 = max(0, int(round(start_sec * sr_32k)))
            req_samples = max(1600, int(round(win_dur_sec * sr_32k)))
            s1 = s0 + req_samples
            if s0 >= n_tot:
                s0 = max(0, n_tot - req_samples)
                s1 = s0 + req_samples
            seg_w = w_3d[:, :, s0:min(n_tot, s1)].contiguous()
            if int(seg_w.shape[-1]) < req_samples:
                seg_w = F.pad(seg_w, (0, req_samples - int(seg_w.shape[-1])))
            if use_vocal_cond and (not used_pre_isolated_vocal) and int(seg_w.shape[-1]) >= 256:
                try:
                    n_sw = int(seg_w.shape[-1])
                    mid_sw = 0.5 * (seg_w[:, 0:1, :] + seg_w[:, 1:2, :]) if int(seg_w.shape[1]) >= 2 else seg_w[:, 0:1, :]
                    spec_sw = torch.fft.rfft(mid_sw, dim=-1)
                    freqs_sw = torch.fft.rfftfreq(n_sw, d=1.0 / float(sr_32k))
                    if int(seg_w.shape[1]) >= 2:
                        side_sw = 0.5 * (seg_w[:, 0:1, :] - seg_w[:, 1:2, :])
                        spec_side = torch.fft.rfft(side_sw, dim=-1)
                        mp = spec_sw.real ** 2 + spec_sw.imag ** 2
                        sp = spec_side.real ** 2 + spec_side.imag ** 2
                        spec_sw = spec_sw * torch.clamp(mp / (mp + 1.35 * sp + 1e-12), 0.18, 1.0)
                    hp_sw = 0.12 + 0.88 * (0.5 - 0.5 * torch.cos(torch.clamp((freqs_sw - 120.0) / 140.0, 0.0, 1.0) * math.pi))
                    pres_sw = (0.5 - 0.5 * torch.cos(torch.clamp((freqs_sw - 900.0) / 600.0, 0.0, 1.0) * math.pi)) * (0.5 - 0.5 * torch.cos(torch.clamp((5600.0 - freqs_sw) / 1200.0, 0.0, 1.0) * math.pi))
                    lp_sw = 1.0 - 0.65 * (0.5 - 0.5 * torch.cos(torch.clamp((freqs_sw - 7500.0) / 4000.0, 0.0, 1.0) * math.pi))
                    vox_sw = torch.fft.irfft(spec_sw * (hp_sw * (1.0 + 0.50 * pres_sw) * lp_sw).view(1, 1, -1), n=n_sw, dim=-1)
                    wk = max(65, int(round(0.050 * float(sr_32k))) | 1)
                    er = torch.sqrt(F.avg_pool1d(vox_sw ** 2, kernel_size=wk, stride=1, padding=wk // 2)[..., :n_sw] + 1e-08)
                    gw = torch.clamp((er - 0.006) / 0.014, 0.0, 1.0)
                    eg = 1.0 + (torch.clamp(0.18 / (er + 0.025), 0.65, 3.0) - 1.0) * gw
                    vox_sw = torch.tanh((vox_sw * eg) * 1.10) * 0.92
                    seg_w = vox_sw.repeat(1, int(seg_w.shape[1]), 1).contiguous()
                except Exception as _ez_diag_err:
                    _ez_diag_warn('_inject_suno_audio_latent_conditioning:4342', _ez_diag_err)
            try:
                if float(torch.sqrt(torch.mean(seg_w ** 2)).item()) < 1e-04:
                    seg_w = torch.zeros_like(seg_w)
            except Exception as _ez_diag_err:
                _ez_diag_warn('_inject_suno_audio_latent_conditioning:4347', _ez_diag_err)
            enc_a = None
            for cand_in in ({'waveform': seg_w, 'sample_rate': int(s_cfg.get('sample_rate_32k', 32000) or 32000)}, seg_w.movedim(1, -1).unsqueeze(1).contiguous(), seg_w.movedim(1, -1).contiguous(), seg_w):
                try:
                    raw_e = a_vae.encode(cand_in)
                    if isinstance(raw_e, dict) and 'samples' in raw_e:
                        raw_e = raw_e['samples']
                    if isinstance(raw_e, torch.Tensor) and raw_e.numel() > 16:
                        enc_a = raw_e.detach().cpu().float()
                        break
                except Exception:
                    continue
            fsm = getattr(a_vae, 'first_stage_model', None)
            if enc_a is None and fsm is not None and hasattr(fsm, 'encode'):
                try:
                    if hasattr(a_vae, 'patcher') and a_vae.patcher is not None:
                        comfy.model_management.load_model_gpu(a_vae.patcher)
                    v_dev = getattr(a_vae, 'device', comfy.model_management.get_torch_device())
                    v_dt = getattr(a_vae, 'vae_dtype', torch.float32)
                    for fsm_in in (seg_w.movedim(1, -1).contiguous().to(device=v_dev, dtype=v_dt), seg_w.to(device=v_dev, dtype=v_dt)):
                        try:
                            with torch.no_grad():
                                r_out = fsm.encode(fsm_in)
                            if hasattr(r_out, 'mode') and callable(r_out.mode):
                                r_out = r_out.mode()
                            elif hasattr(r_out, 'sample') and callable(r_out.sample):
                                r_out = r_out.sample()
                            elif isinstance(r_out, (tuple, list)) and len(r_out) > 0:
                                r_out = r_out[0]
                            elif isinstance(r_out, dict):
                                r_out = r_out.get('samples', r_out.get('latent', None))
                            if isinstance(r_out, torch.Tensor) and r_out.numel() > 16:
                                if hasattr(a_vae, 'process_latent_in') and callable(a_vae.process_latent_in):
                                    try:
                                        r_out = a_vae.process_latent_in(r_out)
                                    except Exception as _ez_diag_err:
                                        _ez_diag_warn('_inject_suno_audio_latent_conditioning:4383', _ez_diag_err)
                                enc_a = r_out.detach().cpu().float()
                                break
                        except Exception:
                            continue
                except Exception as _ez_diag_err:
                    _ez_diag_warn('_inject_suno_audio_latent_conditioning:4389', _ez_diag_err)
            if enc_a is None or aud_tmpl.ndim not in (3, 4):
                return (av_lat_obj, mask_obj)
            if aud_tmpl.ndim == 3:
                while enc_a.ndim > 3 and enc_a.shape[0] == 1:
                    enc_a = enc_a.squeeze(0)
                while enc_a.ndim < 3:
                    enc_a = enc_a.unsqueeze(0)
                if enc_a.shape[1] != aud_tmpl.shape[1] and enc_a.shape[2] == aud_tmpl.shape[1]:
                    enc_a = enc_a.transpose(1, 2).contiguous()
                if enc_a.shape[1] == aud_tmpl.shape[1] and enc_a.shape[2] != aud_tmpl.shape[2]:
                    enc_a = F.interpolate(enc_a, size=int(aud_tmpl.shape[2]), mode='linear', align_corners=False)
                elif enc_a.shape[2] == aud_tmpl.shape[2] and enc_a.shape[1] != aud_tmpl.shape[1]:
                    enc_a = F.interpolate(enc_a.transpose(1, 2), size=int(aud_tmpl.shape[1]), mode='linear', align_corners=False).transpose(1, 2).contiguous()
                elif enc_a.shape[1:] != aud_tmpl.shape[1:]:
                    enc_a = F.interpolate(enc_a.unsqueeze(1), size=(int(aud_tmpl.shape[1]), int(aud_tmpl.shape[2])), mode='bilinear', align_corners=False).squeeze(1)
            else:
                while enc_a.ndim > 4 and enc_a.shape[0] == 1:
                    enc_a = enc_a.squeeze(0)
                if enc_a.ndim == 2:
                    enc_a = enc_a.unsqueeze(0)
                if enc_a.ndim == 3:
                    if enc_a.shape[1] != aud_tmpl.shape[1] and enc_a.shape[2] == aud_tmpl.shape[1]:
                        enc_a = enc_a.transpose(1, 2).contiguous()
                    if aud_tmpl.shape[2] == 1:
                        enc_a = enc_a.unsqueeze(2)
                    elif aud_tmpl.shape[3] == 1:
                        enc_a = enc_a.unsqueeze(3)
                    else:
                        enc_a = enc_a.unsqueeze(2)
                while enc_a.ndim < 4:
                    enc_a = enc_a.unsqueeze(0)
                if enc_a.shape[1] != aud_tmpl.shape[1] and enc_a.shape[-1] == aud_tmpl.shape[1]:
                    enc_a = enc_a.movedim(-1, 1).contiguous()
                if enc_a.shape[2] == aud_tmpl.shape[3] and enc_a.shape[3] == aud_tmpl.shape[2] and (aud_tmpl.shape[2] != aud_tmpl.shape[3]):
                    enc_a = enc_a.transpose(2, 3).contiguous()
                if enc_a.shape[1] > aud_tmpl.shape[1]:
                    enc_a = enc_a[:, :aud_tmpl.shape[1]]
                elif enc_a.shape[1] < aud_tmpl.shape[1]:
                    enc_a = F.pad(enc_a, (0, 0, 0, 0, 0, int(aud_tmpl.shape[1] - enc_a.shape[1])))
                if enc_a.shape[2:] != aud_tmpl.shape[2:]:
                    if aud_tmpl.shape[2] == 1 and enc_a.shape[2] == 1:
                        enc_a = F.interpolate(enc_a.squeeze(2), size=int(aud_tmpl.shape[3]), mode='linear', align_corners=False).unsqueeze(2)
                    elif aud_tmpl.shape[3] == 1 and enc_a.shape[3] == 1:
                        enc_a = F.interpolate(enc_a.squeeze(3), size=int(aud_tmpl.shape[2]), mode='linear', align_corners=False).unsqueeze(3)
                    else:
                        enc_a = F.interpolate(enc_a, size=(int(aud_tmpl.shape[2]), int(aud_tmpl.shape[3])), mode='bilinear', align_corners=False)
            enc_a = torch.nan_to_num(enc_a, nan=0.0, posinf=20.0, neginf=-20.0)
            a_std = float(enc_a.std().item())
            if a_std > 25.0:
                enc_a = enc_a * (8.0 / a_std)
            t_list[1] = enc_a.to(device=aud_tmpl.device, dtype=aud_tmpl.dtype)
            latent_dict['_ez_active_suno_audio_latent'] = enc_a.detach().cpu().clone()
            av_lat_obj = _repack_av_tensors(av_lat_obj, t_list)
            m_list = _unpack_av_tensors(mask_obj) if mask_obj is not None else []
            if len(m_list) > 0 and isinstance(m_list[0], torch.Tensor) and m_list[0].ndim == 5 and (m_list[0].shape[2] == vid_t.shape[2]):
                vm = m_list[0].clone().detach().cpu().float()
            else:
                vm = torch.ones((1, 1, int(vid_t.shape[2]), 1, 1), dtype=torch.float32, device='cpu')
            a_time_dim = _resolve_audio_time_dim(aud_tmpl)
            am_shape = [1] * int(aud_tmpl.ndim)
            am_shape[a_time_dim] = int(aud_tmpl.shape[a_time_dim])
            am = torch.zeros(am_shape, dtype=torch.float32, device='cpu')
            mask_obj = _repack_av_tensors(av_lat_obj, [vm, am])
            vox_tag = 'Vocal-Isolated 32kHz' if use_vocal_cond else 'Full-Mix 32kHz'
            print(f'[EZ-SAMPLER-07] 🎙️ Kodade in {vox_tag} vokal-latent + 4D Viseme Envelope i Joint AV DiT (Fönster {seg_i + 1}/{n_wins}, t={start_sec:.2f}s..{start_sec + win_dur_sec:.2f}s, shape={tuple(enc_a.shape)}, std={a_std:.2f}, vox_act={vis_active_pct:.0f}%, fysik={active_motion_mode})!')
        except Exception as aud_err:
            print(f'[EZ-SAMPLER-07] Suno audio-latent conditioning notice: {aud_err}')
        return (av_lat_obj, mask_obj)

    master_lat_stats = {}
    try:
        kf_init = None
        if isinstance(positive, list) and len(positive) > 0 and isinstance(positive[0], (list, tuple)) and len(positive[0]) > 1 and isinstance(positive[0][1], dict):
            raw_kfs0 = positive[0][1].get('minimax_keyframes')
            if isinstance(raw_kfs0, (list, tuple)) and len(raw_kfs0) > 0 and isinstance(raw_kfs0[0], dict) and isinstance(raw_kfs0[0].get('latent'), torch.Tensor):
                cand_kf = raw_kfs0[0]['latent'].float().detach().cpu()
                if cand_kf.ndim == 5 and float(cand_kf.abs().max().item()) > 1e-04:
                    kf_init = cand_kf[:, :, 0:1, :, :]
        if kf_init is None and isinstance(cont_ctx, dict) and isinstance(cont_ctx.get('ref2va_w0_kf_latent'), torch.Tensor):
            cand_r0 = cont_ctx['ref2va_w0_kf_latent'].float().detach().cpu()
            if cand_r0.ndim == 5 and float(cand_r0.abs().max().item()) > 1e-04:
                kf_init = cand_r0[:, :, 0:1, :, :]
        if kf_init is None and isinstance(primary_vid_t, torch.Tensor) and primary_vid_t.ndim == 5 and primary_vid_t.shape[2] >= 1:
            cand_p = primary_vid_t[:, :, 0:1, :, :].float().detach().cpu()
            if float(cand_p.abs().max().item()) > 1e-04:
                kf_init = cand_p
        if kf_init is not None:
            master_lat_stats['kf_mean'] = kf_init.mean(dim=(2, 3, 4), keepdim=True)
            master_lat_stats['kf_std'] = torch.clamp(kf_init.std(dim=(2, 3, 4), keepdim=True), min=1e-04)
            master_lat_stats['mean'] = master_lat_stats['kf_mean'].clone()
            master_lat_stats['std'] = master_lat_stats['kf_std'].clone()
            master_lat_stats['master_kf_latent'] = kf_init
            master_lat_stats['prism_spec'] = _prism_extract_latent_channel_spectrum(kf_init)
        master_lat_stats['production_mode'] = str(latent_dict.get('production_mode', (cont_ctx or {}).get('production_mode', 'I2VA')) or 'I2VA')
        master_lat_stats['has_explicit_extra_refs'] = bool((cont_ctx or {}).get('has_explicit_extra_refs', False))
        master_lat_stats['allow_camera_movement'] = bool((cont_ctx or {}).get('allow_camera_movement', latent_dict.get('allow_camera_movement', False)))
    except Exception as _ez_diag_err:
        _ez_diag_warn('execute_temporal_chunked_sampling:4487', _ez_diag_err)
    init_ref_rgb_preview = (cont_ctx or {}).get('first_frame_in') if isinstance(cont_ctx, dict) else None
    preview_calib_decoder = _fit_latent_to_rgb_ridge_decoder(master_lat_stats.get('master_kf_latent'), init_ref_rgb_preview) if isinstance(init_ref_rgb_preview, torch.Tensor) else None
    allow_cam_global = bool((cont_ctx or {}).get('allow_camera_movement', latent_dict.get('allow_camera_movement', False)))
    active_cont_global = str((cont_ctx or {}).get('resolved_scene_continuity_mode') or latent_dict.get('resolved_scene_continuity_mode') or 'locked_stage_environment').strip().lower()
    stance_global = str((cont_ctx or {}).get('subject_stance_posture', latent_dict.get('subject_stance_posture', '')) or '').strip()
    choreo_global = str((cont_ctx or {}).get('body_choreography_preset', latent_dict.get('body_choreography_preset', '')) or '').strip()
    eff_temporal_rigidity = resolve_preset_coupled_temporal_rigidity(
        temporal_rigidity,
        continuity_mode=active_cont_global,
        subject_stance_posture=stance_global,
        body_choreography_preset=choreo_global,
        motion_physics_mode=active_motion_mode,
    )
    macro_segment_latents = []
    segment_overlap_frames_list = []
    eff_final_h3_ov_tokens = overlap_t
    eff_final_h3_ov_frames = _h3_tokens_to_frames(overlap_t) if is_h3_arch else max(1, (overlap_t - 1) * 4 + 1)
    try:
        if not isinstance(primary_vid_t, torch.Tensor) or primary_vid_t.ndim != 5 or (num_macro_segments <= 1 and total_t <= (72 if is_h3_arch else 65)):
            (fixed_samples, base_noise_mask) = _inject_suno_audio_latent_conditioning(fixed_samples, base_noise_mask, seg_i=0, n_wins=1, eff_ov_t=overlap_t)
            noise = comfy.sample.prepare_noise(fixed_samples, seed, batch_inds)
            sampled_cpu = _sample_single_temporal_window(
                model,
                noise,
                steps,
                cfg,
                sampler_name,
                scheduler,
                positive,
                negative,
                fixed_samples,
                denoise,
                base_noise_mask,
                disable_pbar,
                seed,
                win_idx=0,
                total_wins=1,
                overlap_t=overlap_t,
                temporal_rigidity=eff_temporal_rigidity,
                suno_audio_anchor=latent_dict.get('_ez_active_suno_audio_latent'),
                master_lat_stats=master_lat_stats,
                viseme_env_win=latent_dict.get('_ez_active_viseme_envelope'),
                mocap_deltas_win=latent_dict.get('_ez_active_mocap_deltas'),
                motion_physics_mode=active_motion_mode,
                motion_strength=active_motion_strength,
                anatomical_zones=active_anat_zones,
                allow_camera_movement=allow_cam_global,
                tier_profile=prof,
                early_guard_cfg=bool((not is_turbo_run) and 1.05 < float(cfg) <= 1.15),
                preview_ref_rgb=init_ref_rgb_preview,
                preview_calib_decoder=preview_calib_decoder,
                enable_nag=bool(enable_nag),
                nag_scale=float(nag_scale),
                nag_tau=float(nag_tau),
                nag_alpha=float(nag_alpha),
                blackwell_h3_acceleration=blackwell_h3_acceleration,
                is_vocal_scene_active=bool(cont_ctx.get('is_vocal_scene') or latent_dict.get('is_vocal_scene')),
                token_hourglass_mode=token_hourglass_mode,
                hourglass_face_protection=float(hourglass_face_protection),
                ez17_hourglass_pass_hint=str(ez17_hourglass_pass_hint or ''),
                refpack_active=bool(cont_ctx.get('h3_refpack_bundle') or cont_ctx.get('h3_refmod_bundle') or (isinstance(cont_ctx.get('h3_refpack_spec'), dict) and cont_ctx['h3_refpack_spec'].get('enabled'))),
                pixel_w=int(cont_ctx.get('width', latent_dict.get('width', 0)) or 0),
                pixel_h=int(cont_ctx.get('height', latent_dict.get('height', 0)) or 0),
                hourglass_telemetry_out=hourglass_window_reports,
            )
            sampled_cpu = _stabilize_3d_video_latent_outliers(
                sampled_cpu,
                outlier_strength=outlier_suppression,
                motion_physics_mode=active_motion_mode,
                motion_strength=active_motion_strength,
                anatomical_zones=active_anat_zones,
            )
            _emit_minipyav_live_video_preview(sampled_cpu, 0, 1, steps, steps, ref_rgb=init_ref_rgb_preview, calib_decoder=preview_calib_decoder)
        else:
            total_wins = max(2, num_macro_segments)
            prev_seg_cpu = None
            stitched_accum_cpu = None
            master_kf = cont_ctx.get('first_frame_in') if cont_ctx else None
            stale_cache_detected = False
            active_cont_mode = str((cont_ctx or {}).get('resolved_scene_continuity_mode') or latent_dict.get('resolved_scene_continuity_mode') or 'locked_stage_environment').strip().lower()
            has_slot5_cut_auth_07 = bool(
                (cont_ctx or {}).get('has_slot5_ref_video', latent_dict.get('has_slot5_ref_video', False))
                or bool((cont_ctx or {}).get('slot5_cross_slot_geometry'))
                or float((cont_ctx or {}).get('slot5_actual_duration_sec', 0.0) or 0.0) > 0.0
            )
            editorial_cut_set = set(int(x) for x in ((cont_ctx or {}).get('editorial_scenecut_indices') or latent_dict.get('editorial_scenecut_indices') or []))
            if isinstance(cont_ctx, dict):
                try:
                    from .engine_ez_06_cinematrix_video_director import _extract_chronological_shot_prompts, extract_editorial_scenecut_window_indices, _apply_3axis_window_directives_to_acts, _scrub_sfx_vocal_triggers, _scrub_unrequested_genital_hallucinations, _classify_window_shot_scale, _deconflict_vocal_negative_prompt, _compute_universal_window_state_shift_flags, _compute_window_vl_handoff_flags
                    old_acts = list(cont_ctx.get('act_prompts') or [])
                    raw_src = str(cont_ctx.get('raw_timeline_prompt') or cont_ctx.get('timeline_prompt') or '').strip()
                    is_ref_mode = str(cont_ctx.get('production_mode', '')).startswith('REF2VA') and bool(cont_ctx.get('has_true_ref2va_unet', True))
                    s_cfg_check = latent_dict.get('suno_music_studio') or cont_ctx.get('suno_music_studio')
                    if isinstance(s_cfg_check, dict) and bool(s_cfg_check.get('active')):
                        master_lat_stats['suno_active'] = True
                    aud_mode_chk_07 = str(latent_dict.get('audio_soundtrack_mode') or cont_ctx.get('audio_soundtrack_mode') or '').strip().lower()
                    has_dialogue_tags_07 = bool(
                        not aud_mode_chk_07.startswith(('sfx_only', 'instrumental_bgm'))
                        and re.search(r'(?is)<\s*d\s*>[^<]{2,}<\s*/\s*d\s*>', raw_src)
                    )
                    is_vocal_run = (
                        bool(cont_ctx.get('is_vocal_scene'))
                        or bool(latent_dict.get('is_vocal_scene'))
                        or has_dialogue_tags_07
                        or str(active_motion_mode).startswith('expressive_vocal')
                        or (isinstance(s_cfg_check, dict) and bool(s_cfg_check.get('active')) and bool(s_cfg_check.get('wants_lipsync', True)))
                    )
                    raw_phys_07 = str(cont_ctx.get('raw_motion_physics_mode', latent_dict.get('raw_motion_physics_mode', '')) or '').strip().lower()
                    if is_vocal_run and active_motion_mode == 'natural_organic' and (not raw_phys_07 or raw_phys_07.startswith('auto')):
                        active_motion_mode = 'expressive_vocal_mocap'
                    allow_cam_move_run = bool(cont_ctx.get('allow_camera_movement', latent_dict.get('allow_camera_movement', False))) or (active_cont_mode != 'locked_stage_environment')
                    master_lat_stats['allow_camera_movement'] = allow_cam_move_run
                    allow_cam_global = allow_cam_move_run
                    master_lat_stats['has_explicit_fl2va_end'] = bool(cont_ctx.get('has_explicit_fl2va_end', False))
                    is_nsfw_run = bool(cont_ctx.get('is_nsfw', True))
                    rating_tier_run = str(cont_ctx.get('rating_tier', 'uncensored_action' if is_nsfw_run else 'sfw') or '').strip().lower()
                    stance_run = str(cont_ctx.get('subject_stance_posture', latent_dict.get('subject_stance_posture', '')) or '').strip()
                    choreo_run = str(cont_ctx.get('body_choreography_preset', latent_dict.get('body_choreography_preset', '')) or '').strip()
                    arc_run = str(cont_ctx.get('camera_trajectory_arc', latent_dict.get('camera_trajectory_arc', '')) or '').strip()
                    if rating_tier_run != 'sfw' and (stance_run.lower().startswith('nsfw_') or choreo_run.lower().startswith('nsfw_')):
                        rating_tier_run = 'nsfw_explicit'
                    user_scene_run = str(cont_ctx.get('user_scene_input') or raw_src).strip()
                    cur_neg_ctx = str(cont_ctx.get('negative_prompt', '') or '')
                    has_stale_vocal_neg = bool(is_vocal_run and re.search(r'(?i)\b(?:open\s+mouth\s+singing|lead\s+vocals|song\s+lyrics|musical\s+ballad)\b', cur_neg_ctx))
                    vocal_mode_shifted = bool(is_vocal_run != bool(cont_ctx.get('is_vocal_scene'))) or has_stale_vocal_neg
                    if is_vocal_run and cur_neg_ctx:
                        cleaned_neg_ctx = _deconflict_vocal_negative_prompt(cur_neg_ctx, is_vocal_active=True, inject_vocal_antifreeze=True)
                        if cleaned_neg_ctx != cur_neg_ctx:
                            cont_ctx['negative_prompt'] = cleaned_neg_ctx
                            stale_cache_detected = True
                    san_ver_str = str(cont_ctx.get('sanitizer_version', '') or '').strip()
                    is_modern_san_ver = san_ver_str.startswith(('v149_', 'v150_', 'v151_'))
                    already_sanitized = is_modern_san_ver and bool(old_acts) and (not vocal_mode_shifted)
                    cam_dirty_clause = '' if allow_cam_move_run else r'dolly-in|push-in|zoom-in|'
                    nsfw_dirty_clause = '' if is_nsfw_run else r'vulva|vagina|labia|pussy|clit|penis|cock|dick|loincloth\s+shifts|loincloth\s+parts|'
                    dirty_pat = rf'(?i)(?<!no\s)(?<!zero\s)(?<!zero\scamera\s)(?<!no\scamera\s)(?<!without\s)(?<!unrequested\s)\b(?:{cam_dirty_clause}{nsfw_dirty_clause}at\s+6\.5s|at\s+13\.5s|Act\s*1\s*\(0\.0s|maintaining\s+her\s+exact\s+initial\s+stance)\b|(?:<<\s*(?:Main[_\s-]*)?Subject\s*\d+|<\s*the\s+protagonist\s*\d+)'
                    has_dirty_act = (not already_sanitized) and any((re.search(dirty_pat, str(a)) for a in old_acts))
                    if (not old_acts or not already_sanitized or has_dirty_act) and raw_src:
                        src_for_acts = _scrub_unrequested_genital_hallucinations(raw_src, '') if rating_tier_run == 'sfw' else raw_src
                        aud_mode_run_07 = str(latent_dict.get('audio_soundtrack_mode') or (cont_ctx or {}).get('audio_soundtrack_mode') or '').strip().lower()
                        bgm_ul_run_07 = bool(
                            aud_mode_run_07.startswith(('sfx_and_speech', 'sfx_speech_and_bgm_underlay'))
                            or latent_dict.get('bgm_underlay_mix_mode', False)
                            or (cont_ctx or {}).get('bgm_underlay_mix_mode', False)
                            or (isinstance(s_cfg_check, dict) and s_cfg_check.get('bgm_underlay_mix_mode', False))
                        )
                        if (not is_vocal_run) and (not bgm_ul_run_07):
                            src_for_acts = _scrub_sfx_vocal_triggers(src_for_acts, user_scene_run)
                        dur_est_run = float(max(1, total_wins) * float(cont_ctx.get('window_horizon_seconds', 5.0) or 5.0))
                        entry_s_run = float(cont_ctx.get('slot5_timeline_entry_sec', 0.0) or 0.0)
                        cg_run = cont_ctx.get('slot5_cross_slot_geometry')
                        cam_zoom_run = str(cont_ctx.get('camera_zoom', latent_dict.get('camera_zoom', '')) or '').strip()
                        has_kf_run = (cont_ctx.get('first_frame_in') is not None) or (str((cont_ctx or {}).get('production_mode') or latent_dict.get('production_mode') or '').strip().upper() != 'T2VA')
                        style_target_run = str(latent_dict.get('style_target') or (cont_ctx or {}).get('style_target') or (latent_dict.get('ez_vault_metadata') or {}).get('style_target') or '').strip()
                        has_id_anchor_run = bool(
                            cont_ctx.get('has_true_ref2va_unet', False)
                            or cont_ctx.get('h3_refpack_bundle')
                            or (isinstance(cont_ctx.get('h3_refpack_spec'), dict) and bool(cont_ctx['h3_refpack_spec'].get('enabled', False)))
                        )
                        try:
                            from .engine_ez_06_cinematrix_video_director import _prompt_requests_diegetic_music as _ez06_wants_music
                            prompt_wants_music_run_07 = bool(_ez06_wants_music(src_for_acts, user_scene_run))
                        except Exception:
                            prompt_wants_music_run_07 = False
                        no_model_music_run_07 = bool((bgm_ul_run_07 or aud_mode_run_07.startswith(('sfx_and_speech', 'sfx_speech_and_bgm_underlay', 'sfx_only'))) and (not prompt_wants_music_run_07))
                        cont_ctx['no_model_music'] = bool(no_model_music_run_07)
                        cont_ctx['prompt_wants_diegetic_music'] = bool(prompt_wants_music_run_07)
                        fresh_acts = _extract_chronological_shot_prompts(src_for_acts, num_windows=total_wins, is_ref2va=is_ref_mode, is_vocal_override=is_vocal_run, user_scene_input=user_scene_run, allow_camera_movement=allow_cam_move_run, subject_stance_posture=stance_run, scene_continuity_mode=active_cont_mode, rating_tier=rating_tier_run, slot5_cross_slot_geometry=cg_run, slot5_timeline_entry_sec=entry_s_run, duration_seconds=dur_est_run, camera_zoom=cam_zoom_run, has_keyframe_image=has_kf_run, style_target=style_target_run, has_identity_anchor_pack=has_id_anchor_run, no_model_music=no_model_music_run_07)
                        if fresh_acts:
                            editorial_cut_set = set(extract_editorial_scenecut_window_indices(fresh_acts, active_cont_mode, allow_slot5_camera_cuts=has_slot5_cut_auth_07))
                            fresh_acts = [re.sub(r'(?i)\[\s*(?:SCENE[\s_-]*CUT|HARD[\s_-]*CUT|SMASH[\s_-]*CUT|MATCH[\s_-]*CUT)\s*\]\s*', '', str(a or '')).strip() for a in fresh_acts]
                            fresh_acts = _apply_3axis_window_directives_to_acts(fresh_acts, subject_stance_posture=stance_run, body_choreography_preset=choreo_run, camera_trajectory_arc=arc_run, motion_physics_mode=str(cont_ctx.get('raw_motion_physics_mode', '')), resolved_physics_mode=active_motion_mode, continuity_mode=active_cont_mode)
                            vid_trigs_run = [str(t).strip() for t in (cont_ctx.get('vid_char_trigs') or []) if str(t or '').strip()]
                            if vid_trigs_run:
                                trig_pref_run = ', '.join(vid_trigs_run)
                                fresh_acts = [(f'{trig_pref_run}, {a}' if all(vt.lower() not in str(a).lower() for vt in vid_trigs_run) else a) for a in fresh_acts]
                            stale_cache_detected = True
                            cont_ctx['act_prompts'] = fresh_acts
                            cont_ctx['is_vocal_scene'] = bool(is_vocal_run)
                            cont_ctx['window_shot_scales'] = [_classify_window_shot_scale(a, i, total_wins, continuity_mode=active_cont_mode) for (i, a) in enumerate(fresh_acts)]
                            cont_ctx['window_state_shift_flags'] = _compute_universal_window_state_shift_flags(fresh_acts, bus_state_flags=cont_ctx.get('window_state_shift_flags'), entry_sec=entry_s_run, duration_sec=dur_est_run, cross_slot_geometry=cg_run)
                            cont_ctx['window_vl_handoff_flags'] = _compute_window_vl_handoff_flags(fresh_acts, rear_flags=cont_ctx.get('window_rear_view_flags'), entry_sec=entry_s_run, duration_sec=dur_est_run, cross_slot_geometry=cg_run)
                            cont_ctx['window_framing_follow_flags'] = [bool('Smooth Center-of-Mass Framing Follow' in str(a)) for a in fresh_acts]
                            cont_ctx['editorial_scenecut_indices'] = sorted(editorial_cut_set)
                            cont_ctx['sanitizer_version'] = 'v150_no_music_and_clean_seam_guard'
                            cont_ctx['pre_encoded_clip_cache'] = {}
                    from .engine_ez_06_cinematrix_video_director import _compute_window_vocal_flags
                    cur_acts_07 = list(cont_ctx.get('act_prompts') or [])
                    if cur_acts_07 and (stale_cache_detected or not isinstance(cont_ctx.get('window_vocal_flags'), list) or len(cont_ctx.get('window_vocal_flags')) != len(cur_acts_07)):
                        ext_voc_07 = bool(isinstance(s_cfg_check, dict) and s_cfg_check.get('active') and s_cfg_check.get('wants_lipsync', True))
                        cont_ctx['window_vocal_flags'] = _compute_window_vocal_flags(
                            cur_acts_07,
                            is_vocal_scene=bool(is_vocal_run),
                            audio_soundtrack_mode=aud_mode_chk_07,
                            has_continuous_external_vocals=ext_voc_07,
                        )
                except Exception as _ez_diag_err:
                    _ez_diag_warn('execute_temporal_chunked_sampling:4678', _ez_diag_err)
            eff_temporal_rigidity = resolve_preset_coupled_temporal_rigidity(
                temporal_rigidity,
                continuity_mode=active_cont_mode,
                subject_stance_posture=str((cont_ctx or {}).get('subject_stance_posture', stance_global) or ''),
                body_choreography_preset=str((cont_ctx or {}).get('body_choreography_preset', choreo_global) or ''),
                motion_physics_mode=active_motion_mode,
            )
            materialized_ref2va_cut_model = None
            primary_m_opts = getattr(model, 'model_options', {}) if model is not None and isinstance(getattr(model, 'model_options', None), dict) else {}
            primary_unet_low = str(primary_m_opts.get('ez_unet_name', '') or '').lower()
            style_run_low = str(latent_dict.get('style_target') or (cont_ctx or {}).get('style_target') or (latent_dict.get('ez_vault_metadata') or {}).get('style_target') or '').strip().lower()
            prod_run_upper = str((cont_ctx or {}).get('production_mode') or latent_dict.get('production_mode') or 'I2VA').strip().upper()
            master_lat_stats['continuity_mode'] = active_cont_mode
            has_seen_rear_win = False
            for seg_idx in range(total_wins):
                if hasattr(comfy.model_management, 'throw_exception_if_processing_interrupted'):
                    comfy.model_management.throw_exception_if_processing_interrupted()
                eff_win_ov = overlap_t
                applied_win_ov_frames = 0 if seg_idx == 0 else (_h3_tokens_to_frames(overlap_t) if is_h3_arch else max(1, (overlap_t - 1) * 4 + 1))
                is_editorial_scenecut_win = (seg_idx >= 1) and ((active_cont_mode == 'hollywood_multi_scene_cuts') or has_slot5_cut_auth_07) and (int(seg_idx) in editorial_cut_set)
                win_vocal_list_07 = (cont_ctx or {}).get('window_vocal_flags') if isinstance((cont_ctx or {}).get('window_vocal_flags'), list) else []
                cur_win_is_vocal = (
                    bool(win_vocal_list_07[int(seg_idx)])
                    if (0 <= int(seg_idx) < len(win_vocal_list_07))
                    else bool((cont_ctx or {}).get('is_vocal_scene') or latent_dict.get('is_vocal_scene'))
                )
                win_active_model = model
                use_ref2va_for_this_cut = False
                use_ref2va_for_reentry = False
                post_rear_reentry_win = False
                if seg_idx == 0:
                    win_rear_w0 = (cont_ctx or {}).get('window_rear_view_flags') if isinstance((cont_ctx or {}).get('window_rear_view_flags'), list) else []
                    if len(win_rear_w0) > 0 and bool(win_rear_w0[0]):
                        has_seen_rear_win = True
                    if isinstance(cont_ctx, dict):
                        has_neg_w0 = bool(str(cont_ctx.get('negative_prompt', '') or '').strip())
                        cont_ctx['active_cfg'] = float(cfg) if is_turbo_run else (max(float(cfg), 2.05) if has_neg_w0 else float(cfg))
                    if stale_cache_detected and master_kf is not None:
                        (h3_p0, h3_n0, h3_l0, h3_m0) = _rebuild_window_h3_conditioning(cont_ctx, master_kf, seg_pixel_frames, 0, total_wins)
                        if h3_p0 is not None and h3_n0 is not None and (h3_l0 is not None):
                            positive = h3_p0
                            negative = h3_n0
                            fixed_samples = comfy.sample.fix_empty_latent_channels(model, h3_l0)
                            base_noise_mask = h3_m0
                    win_pos = positive
                    win_neg = negative
                    win_lat = fixed_samples
                    win_mask = base_noise_mask
                else:
                    eff_win_ov = max(1, overlap_t)
                    if isinstance(cont_ctx.get('anatomical_latent_zones'), dict):
                        active_anat_zones = cont_ctx['anatomical_latent_zones']
                    win_follow_list = (cont_ctx or {}).get('window_framing_follow_flags') if isinstance((cont_ctx or {}).get('window_framing_follow_flags'), list) else []
                    win_follow_cam = bool(win_follow_list[int(seg_idx)]) if (0 <= int(seg_idx) < len(win_follow_list)) else False
                    allow_cam_win = bool((cont_ctx or {}).get('allow_camera_movement', latent_dict.get('allow_camera_movement', False))) or (active_cont_mode != 'locked_stage_environment') or win_follow_cam
                    pro_rt = cont_ctx.get('pro_speaker_routing') if isinstance(cont_ctx.get('pro_speaker_routing'), dict) else {}
                    has_valid_2p = bool(pro_rt.get('active', False)) and bool(pro_rt.get('has_second_person_ref', False)) and isinstance(cont_ctx.get('r2_in'), torch.Tensor)
                    pro_cuts = pro_rt.get('scenecut_window_indices') if (has_valid_2p and isinstance(pro_rt.get('scenecut_window_indices'), list)) else []
                    pro_sp_ids = pro_rt.get('window_speaker_ids') if (has_valid_2p and isinstance(pro_rt.get('window_speaker_ids'), list)) else []
                    is_pro_scenecut_win = int(seg_idx) in pro_cuts
                    cur_win_sp = int(pro_sp_ids[int(seg_idx)]) if 0 <= int(seg_idx) < len(pro_sp_ids) else 0
                    eff_master_for_win = cont_ctx.get('r2_in') if (has_valid_2p and cur_win_sp == 1) else master_kf
                    pro_seam_flag = bool((cont_ctx or {}).get('pro_focus_seam_active', latent_dict.get('pro_focus_seam_active', True)))
                    def _try_materialize_ref2va_win_model(for_scenecut: bool = False):
                        nonlocal materialized_ref2va_cut_model
                        cand_ref_h = cont_ctx.get('video_model_ref2va')
                        if cand_ref_h is None or cont_ctx.get('audio_vae') is None or str(cont_ctx.get('video_arch', 'minimax_h3')).lower() != 'minimax_h3':
                            return None
                        pre_r_opts = getattr(cand_ref_h, 'model_options', {}) if isinstance(getattr(cand_ref_h, 'model_options', None), dict) else {}
                        def_spec = pre_r_opts.get('ez_deferred_ref2va_spec') if isinstance(pre_r_opts.get('ez_deferred_ref2va_spec'), dict) else {}
                        c_ref_low = str(def_spec.get('ref_path') or pre_r_opts.get('ez_unet_name') or '').lower()
                        is_true_r = (any(tok in c_ref_low for tok in ('ref2va', 'r2va', 'ref_to_video', 'reference')) and ('fl2va' not in c_ref_low)) if c_ref_low else bool(cont_ctx.get('has_true_ref2va_unet', False))
                        is_omni_or_styled_ref = any(tok in c_ref_low for tok in ('dasiwa', '10eros', 'eros', 'graviton', 'hybrid', 'omni', 'singularity', 'pikaflex', 'anime', 'toon'))
                        s_mismatch = (
                            (not for_scenecut)
                            and (not prod_run_upper.startswith('REF2VA'))
                            and (
                                style_run_low in ('anime', 'cartoonish')
                                or style_run_low in ('semi-real', 'semi_real', 'semireal', '2d', 'illustration', 'stylized', 'painterly')
                                or any(tok in primary_unet_low for tok in ('singularity', 'pikaflex', 'anime', 'toon'))
                            )
                            and (not is_omni_or_styled_ref)
                        )
                        if not (is_true_r and (not s_mismatch)):
                            return None
                        if materialized_ref2va_cut_model is None:
                            try:
                                from .engine_ez_05_cinematrix_video_lora_stack import materialize_deferred_ref2va_model
                                materialized_ref2va_cut_model = materialize_deferred_ref2va_model(cand_ref_h)
                            except Exception:
                                materialized_ref2va_cut_model = cand_ref_h
                        return materialized_ref2va_cut_model
                    if is_editorial_scenecut_win:
                        handoff_img = None
                        if isinstance(active_anat_zones, dict):
                            active_anat_zones['_ez_handoff_reanchored'] = True
                            active_anat_zones['_ez_ever_scenecut'] = True
                            active_anat_zones['_ez_post_scenecut_fresh'] = True
                            active_anat_zones['_ez_handoff_trim_px'] = 0
                            active_anat_zones.pop('_ez_prev_rgb_anchor', None)
                        mat_cut_m = _try_materialize_ref2va_win_model(for_scenecut=True)
                        if mat_cut_m is not None:
                            win_active_model = mat_cut_m
                            use_ref2va_for_this_cut = True
                    elif is_pro_scenecut_win and isinstance(eff_master_for_win, torch.Tensor):
                        handoff_img = eff_master_for_win
                        if isinstance(active_anat_zones, dict):
                            active_anat_zones['_ez_handoff_reanchored'] = True
                            active_anat_zones['_ez_ever_scenecut'] = True
                            active_anat_zones['_ez_handoff_trim_px'] = 0
                    else:
                        try:
                            from .engine_ez_01_cinematrix_canvas_ingest import enforce_cinematrix_thermal_shield
                            sh_state = enforce_cinematrix_thermal_shield(f'MiniMax-Handoff-Decode-Win{seg_idx + 1}', tier_profile=prof, force_inter_stage_pause=True)
                            rt_ov = sh_state.get('runtime_overrides') if isinstance(sh_state, dict) and isinstance(sh_state.get('runtime_overrides'), dict) else {}
                            if rt_ov.get('tile_size'):
                                cont_ctx['tile_size'] = int(rt_ov['tile_size'])
                            if rt_ov.get('inter_window_vram_purge') is not None:
                                inter_window_purge = bool(rt_ov['inter_window_vram_purge'])
                            if rt_ov.get('upscale_chunk_t'):
                                upscale_chunk_t = max(2, int(rt_ov['upscale_chunk_t']))
                        except Exception as _ez_diag_err:
                            _ez_diag_warn('execute_temporal_chunked_sampling:4800', _ez_diag_err)
                        win_shift_list = (cont_ctx or {}).get('window_state_shift_flags') if isinstance((cont_ctx or {}).get('window_state_shift_flags'), list) else []
                        win_rear_list = (cont_ctx or {}).get('window_rear_view_flags') if isinstance((cont_ctx or {}).get('window_rear_view_flags'), list) else []
                        cur_win_shifted = bool(win_shift_list[int(seg_idx)]) if (0 <= int(seg_idx) < len(win_shift_list)) else False
                        cur_win_rear = bool(win_rear_list[int(seg_idx)]) if (0 <= int(seg_idx) < len(win_rear_list)) else False
                        post_rear_reentry_win = bool(has_seen_rear_win and (not cur_win_rear))
                        if cur_win_rear:
                            has_seen_rear_win = True
                        handoff_img = _decode_handoff_frame_from_accum(prev_seg_cpu, cont_ctx.get('video_vae'), overlap_t=eff_win_ov, tile_sz=int(cont_ctx.get('tile_size', 512) or 512), master_first_frame=eff_master_for_win, seg_pixel_frames=seg_pixel_frames, anatomical_zones=active_anat_zones, allow_camera_movement=allow_cam_win, pro_focus_seam_active=pro_seam_flag, continuity_mode=active_cont_mode, win_rear_view=cur_win_rear, win_state_shifted=cur_win_shifted)
                        if post_rear_reentry_win and (prod_run_upper.startswith(('REF2VA', 'I2VA', 'FL2VA')) or bool((cont_ctx or {}).get('has_true_ref2va_unet', False))) and isinstance(handoff_img, torch.Tensor) and isinstance(eff_master_for_win, torch.Tensor):
                            mat_reentry_m = _try_materialize_ref2va_win_model()
                            if mat_reentry_m is not None:
                                win_active_model = mat_reentry_m
                                use_ref2va_for_reentry = True
                    win_m_opts_pre = getattr(win_active_model, 'model_options', {}) if win_active_model is not None and isinstance(getattr(win_active_model, 'model_options', None), dict) else {}
                    win_is_distilled_pre = (
                        bool(win_m_opts_pre.get('has_turbo_lora', False))
                        or bool(win_m_opts_pre.get('unet_has_baked_turbo', False))
                        or bool(win_m_opts_pre.get('ez_has_turbo_lora', False))
                        or bool(win_m_opts_pre.get('ez_has_baked_turbo', False))
                        or (int(steps) <= 12 and float(cfg) <= 1.25)
                    )
                    eff_cfg_for_cond = float(cfg)
                    if isinstance(cont_ctx, dict):
                        cont_ctx['active_cfg'] = eff_cfg_for_cond
                    flat_decode_reanchored = bool(active_anat_zones.get('_ez_flat_decode_reanchored', False)) if isinstance(active_anat_zones, dict) else False
                    this_win_breaks_prev_tail = bool(is_editorial_scenecut_win) or bool(is_pro_scenecut_win) or bool(flat_decode_reanchored)
                    (h3_pos, h3_neg, h3_lat, h3_mask) = _rebuild_window_h3_conditioning(cont_ctx, None if is_editorial_scenecut_win else (handoff_img if handoff_img is not None else eff_master_for_win), seg_pixel_frames, seg_idx, total_wins, is_editorial_scenecut=is_editorial_scenecut_win, allow_ref2va_cut=bool(use_ref2va_for_this_cut or use_ref2va_for_reentry or (prod_run_upper.startswith('REF2VA') and bool(cont_ctx.get('has_true_ref2va_unet', False)))), post_rear_reentry=post_rear_reentry_win)
                    if isinstance(cont_ctx.get('anatomical_latent_zones'), dict):
                        active_anat_zones = cont_ctx['anatomical_latent_zones']
                        if is_pro_scenecut_win or is_editorial_scenecut_win:
                            active_anat_zones['_ez_handoff_reanchored'] = True
                            active_anat_zones['_ez_ever_scenecut'] = True
                    if h3_pos is not None and h3_neg is not None and (h3_lat is not None):
                        win_pos = h3_pos
                        win_neg = h3_neg
                        win_lat = comfy.sample.fix_empty_latent_channels(win_active_model, h3_lat)
                        win_mask = h3_mask
                        win_vid_0 = _unpack_av_tensors(win_lat)[0]
                        seg_v_t = int(win_vid_0.shape[2]) if isinstance(win_vid_0, torch.Tensor) and win_vid_0.ndim == 5 else total_t
                        is_h3_win = isinstance(win_vid_0, torch.Tensor) and win_vid_0.ndim == 5 and int(win_vid_0.shape[1]) == 24
                        if not this_win_breaks_prev_tail:
                            if is_h3_win:
                                s_cfg_pl = latent_dict.get('suno_music_studio') or cont_ctx.get('suno_music_studio')
                                aud_mode_pl = str(latent_dict.get('audio_soundtrack_mode') or (cont_ctx or {}).get('audio_soundtrack_mode') or '').strip().lower()
                                bgm_ul_pl = bool(
                                    aud_mode_pl.startswith('sfx_speech_and_bgm_underlay')
                                    or latent_dict.get('bgm_underlay_mix_mode', False)
                                    or (cont_ctx or {}).get('bgm_underlay_mix_mode', False)
                                    or (isinstance(s_cfg_pl, dict) and s_cfg_pl.get('bgm_underlay_mix_mode', False))
                                )
                                preserve_ext_aud_pl = bool(isinstance(s_cfg_pl, dict) and s_cfg_pl.get('active')) and not bool(latent_dict.get('bypass_suno_music', False)) and not bgm_ul_pl
                                is_dry_speech_or_sfx_pl = (not preserve_ext_aud_pl) and (not aud_mode_pl.startswith(('bgm_with_vocals', 'instrumental_bgm', 'singing', 'music_video')))
                                mute_carry_pl = bool((not cur_win_is_vocal) or is_dry_speech_or_sfx_pl)
                                pl_res = build_h3_phase_locked_av_window(
                                    prev_seg_cpu=prev_seg_cpu,
                                    win_lat=win_lat,
                                    win_mask=win_mask,
                                    total_cycles=h3_total_cycles,
                                    ramp_tokens=h3_soft_ramp_tokens,
                                    base_audio_context_frames=24,
                                    preserve_external_audio=preserve_ext_aud_pl,
                                    mute_speech_carryover=mute_carry_pl,
                                )
                                if bool(pl_res.get('applied', False)):
                                    win_lat = pl_res['av_latent']
                                    win_mask = pl_res['noise_mask']
                                    eff_win_ov = int(pl_res['copied_tokens'])
                                    applied_win_ov_frames = int(pl_res['copied_frames'])
                                    eff_final_h3_ov_tokens = eff_win_ov
                                    eff_final_h3_ov_frames = applied_win_ov_frames
                                    (win_pos, win_neg) = _inject_h3_native_latent_tail_keyframes(
                                        win_pos,
                                        win_neg,
                                        prev_seg_cpu,
                                        eff_win_ov,
                                        master_lat_stats=master_lat_stats,
                                        force_tail_replace=True,
                                        keyframe_latent_override=pl_res.get('keyframe_latent'),
                                        audio_history_override=pl_res.get('audio_history'),
                                        suppress_audio_tail_kf=mute_carry_pl,
                                    )
                                    print(f"[EZ-SAMPLER-07] 🔒 H3 Phase-Locked Window {seg_idx + 1}/{total_wins}: start_idx={pl_res['start_idx']} (%5==0), copied={pl_res['copied_tokens']}t ({pl_res['copied_frames']}f), hard_lock={pl_res['hard_lock_tokens']}t, ramp={pl_res['ramp_tokens']}t, dual_kf=ON, ext_aud={preserve_ext_aud_pl}, vocal={cur_win_is_vocal}, mute_carry={mute_carry_pl}")
                                else:
                                    eff_win_ov = 1
                                    applied_win_ov_frames = 1
                                    (win_pos, win_neg) = _inject_h3_native_latent_tail_keyframes(win_pos, win_neg, prev_seg_cpu, 1, master_lat_stats=master_lat_stats, force_tail_replace=False, suppress_audio_tail_kf=mute_carry_pl)
                            else:
                                aud_mode_fb1 = str(latent_dict.get('audio_soundtrack_mode') or (cont_ctx or {}).get('audio_soundtrack_mode') or '').strip().lower()
                                mute_carry_fb1 = bool((not cur_win_is_vocal) or (not aud_mode_fb1.startswith(('bgm_with_vocals', 'instrumental_bgm', 'singing', 'music_video'))))
                                (win_pos, win_neg) = _inject_h3_native_latent_tail_keyframes(win_pos, win_neg, prev_seg_cpu, 1, master_lat_stats=master_lat_stats, force_tail_replace=False, suppress_audio_tail_kf=mute_carry_fb1)
                                win_lat = _inject_overlap_into_av_window(win_lat, prev_seg_cpu, eff_win_ov, seg_v_t)
                                win_mask = _build_av_overlap_noise_mask(win_lat, win_mask, eff_win_ov, seg_v_t)
                        else:
                            applied_win_ov_frames = 0
                    else:
                        win_pos = positive
                        win_neg = negative
                        win_lat = fixed_samples
                        win_mask = base_noise_mask
                        win_vid_0 = _unpack_av_tensors(win_lat)[0]
                        seg_v_t = int(win_vid_0.shape[2]) if isinstance(win_vid_0, torch.Tensor) and win_vid_0.ndim == 5 else total_t
                        is_h3_win = isinstance(win_vid_0, torch.Tensor) and win_vid_0.ndim == 5 and int(win_vid_0.shape[1]) == 24
                        if not this_win_breaks_prev_tail:
                            if is_h3_win:
                                s_cfg_pl = latent_dict.get('suno_music_studio') or cont_ctx.get('suno_music_studio')
                                aud_mode_pl = str(latent_dict.get('audio_soundtrack_mode') or (cont_ctx or {}).get('audio_soundtrack_mode') or '').strip().lower()
                                bgm_ul_pl = bool(
                                    aud_mode_pl.startswith('sfx_speech_and_bgm_underlay')
                                    or latent_dict.get('bgm_underlay_mix_mode', False)
                                    or (cont_ctx or {}).get('bgm_underlay_mix_mode', False)
                                    or (isinstance(s_cfg_pl, dict) and s_cfg_pl.get('bgm_underlay_mix_mode', False))
                                )
                                preserve_ext_aud_pl = bool(isinstance(s_cfg_pl, dict) and s_cfg_pl.get('active')) and not bool(latent_dict.get('bypass_suno_music', False)) and not bgm_ul_pl
                                is_dry_speech_or_sfx_pl = (not preserve_ext_aud_pl) and (not aud_mode_pl.startswith(('bgm_with_vocals', 'instrumental_bgm', 'singing', 'music_video')))
                                mute_carry_pl = bool((not cur_win_is_vocal) or is_dry_speech_or_sfx_pl)
                                pl_res = build_h3_phase_locked_av_window(
                                    prev_seg_cpu=prev_seg_cpu,
                                    win_lat=win_lat,
                                    win_mask=win_mask,
                                    total_cycles=h3_total_cycles,
                                    ramp_tokens=h3_soft_ramp_tokens,
                                    base_audio_context_frames=24,
                                    preserve_external_audio=preserve_ext_aud_pl,
                                    mute_speech_carryover=mute_carry_pl,
                                )
                                if bool(pl_res.get('applied', False)):
                                    win_lat = pl_res['av_latent']
                                    win_mask = pl_res['noise_mask']
                                    eff_win_ov = int(pl_res['copied_tokens'])
                                    applied_win_ov_frames = int(pl_res['copied_frames'])
                                    eff_final_h3_ov_tokens = eff_win_ov
                                    eff_final_h3_ov_frames = applied_win_ov_frames
                                    (win_pos, win_neg) = _inject_h3_native_latent_tail_keyframes(
                                        win_pos,
                                        win_neg,
                                        prev_seg_cpu,
                                        eff_win_ov,
                                        master_lat_stats=master_lat_stats,
                                        force_tail_replace=True,
                                        keyframe_latent_override=pl_res.get('keyframe_latent'),
                                        audio_history_override=pl_res.get('audio_history'),
                                        suppress_audio_tail_kf=mute_carry_pl,
                                    )
                                else:
                                    eff_win_ov = 1
                                    applied_win_ov_frames = 1
                                    (win_pos, win_neg) = _inject_h3_native_latent_tail_keyframes(win_pos, win_neg, prev_seg_cpu, 1, master_lat_stats=master_lat_stats, force_tail_replace=False, suppress_audio_tail_kf=mute_carry_pl)
                                    win_lat = _inject_overlap_into_av_window(win_lat, prev_seg_cpu, eff_win_ov, seg_v_t)
                                    win_mask = _build_av_overlap_noise_mask(win_lat, win_mask, eff_win_ov, seg_v_t)
                            else:
                                aud_mode_fb2 = str(latent_dict.get('audio_soundtrack_mode') or (cont_ctx or {}).get('audio_soundtrack_mode') or '').strip().lower()
                                mute_carry_fb2 = bool((not cur_win_is_vocal) or (not aud_mode_fb2.startswith(('bgm_with_vocals', 'instrumental_bgm', 'singing', 'music_video'))))
                                (win_pos, win_neg) = _inject_h3_native_latent_tail_keyframes(win_pos, win_neg, prev_seg_cpu, 1, master_lat_stats=master_lat_stats, force_tail_replace=False, suppress_audio_tail_kf=mute_carry_fb2)
                                win_lat = _inject_overlap_into_av_window(win_lat, prev_seg_cpu, eff_win_ov, seg_v_t)
                                win_mask = _build_av_overlap_noise_mask(win_lat, win_mask, eff_win_ov, seg_v_t)
                        else:
                            applied_win_ov_frames = 0
                        win_pos = _slice_conditioning_for_window(win_pos, 1, seg_v_t + 1, seg_v_t, accumulated_cpu=None if this_win_breaks_prev_tail else prev_seg_cpu, overlap_t=eff_win_ov, is_positive=True)
                        win_neg = _slice_conditioning_for_window(win_neg, 1, seg_v_t + 1, seg_v_t, accumulated_cpu=None if this_win_breaks_prev_tail else prev_seg_cpu, overlap_t=eff_win_ov, is_positive=False)
                (win_lat, win_mask) = _inject_suno_audio_latent_conditioning(win_lat, win_mask, seg_i=seg_idx, n_wins=total_wins, eff_ov_t=eff_win_ov)
                win_m_opts = getattr(win_active_model, 'model_options', {}) if win_active_model is not None and isinstance(getattr(win_active_model, 'model_options', None), dict) else {}
                if (not cur_win_is_vocal) and latent_dict.get('_ez_active_suno_audio_latent') is None:
                    silent_cand_m = win_m_opts.get('ez_silent_window_model')
                    if silent_cand_m is not None:
                        fp8_swap_unsafe = False
                        try:
                            from .engine_ez_05_cinematrix_video_lora_stack import _model_has_low_mantissa_fp8_weights
                            fp8_swap_unsafe = bool(_model_has_low_mantissa_fp8_weights(win_active_model))
                        except Exception:
                            fp8_swap_unsafe = False
                        if not fp8_swap_unsafe:
                            win_active_model = silent_cand_m
                            win_m_opts = getattr(win_active_model, 'model_options', {}) if isinstance(getattr(win_active_model, 'model_options', None), dict) else win_m_opts
                            print(f'[EZ-SAMPLER-07] 🔇 Silent Window {seg_idx + 1}/{total_wins}: Voice-only LoRA & RefPack voice tokens muted for non-dialogue shot.')
                win_is_distilled = (
                    bool(win_m_opts.get('has_turbo_lora', False))
                    or bool(win_m_opts.get('unet_has_baked_turbo', False))
                    or bool(win_m_opts.get('ez_has_turbo_lora', False))
                    or bool(win_m_opts.get('ez_has_baked_turbo', False))
                    or (int(steps) <= 12 and float(cfg) <= 1.25)
                )
                win_steps = max(1, int(steps))
                win_cfg = float(cfg)
                win_seed = int(seed) + seg_idx
                win_noise = comfy.sample.prepare_noise(win_lat, win_seed, batch_inds)
                sampled_win_cpu = _sample_single_temporal_window(
                    win_active_model,
                    win_noise,
                    win_steps,
                    win_cfg,
                    sampler_name,
                    scheduler,
                    win_pos,
                    win_neg,
                    win_lat,
                    denoise,
                    win_mask,
                    disable_pbar,
                    win_seed,
                    win_idx=seg_idx,
                    total_wins=total_wins,
                    accum_so_far=prev_seg_cpu if not (seg_idx > 0 and this_win_breaks_prev_tail) else None,
                    overlap_t=eff_win_ov,
                    temporal_rigidity=eff_temporal_rigidity,
                    suno_audio_anchor=latent_dict.get('_ez_active_suno_audio_latent'),
                    master_lat_stats=master_lat_stats,
                    viseme_env_win=latent_dict.get('_ez_active_viseme_envelope'),
                    mocap_deltas_win=latent_dict.get('_ez_active_mocap_deltas'),
                    motion_physics_mode=active_motion_mode,
                    motion_strength=active_motion_strength,
                    anatomical_zones=active_anat_zones,
                    allow_camera_movement=allow_cam_global,
                    tier_profile=prof,
                    early_cut_cfg_anchor=bool(is_editorial_scenecut_win and (not win_is_distilled) and float(win_cfg) > 1.25 and int(win_steps) > 12),
                    early_guard_cfg=bool((not win_is_distilled) and int(win_steps) > 12 and 1.05 < float(win_cfg) <= 1.15),
                    preview_ref_rgb=handoff_img if (seg_idx >= 1 and isinstance(handoff_img, torch.Tensor)) else master_kf,
                    preview_calib_decoder=preview_calib_decoder,
                    enable_nag=bool(enable_nag),
                    nag_scale=float(nag_scale),
                    nag_tau=float(nag_tau),
                    nag_alpha=float(nag_alpha),
                    blackwell_h3_acceleration=blackwell_h3_acceleration,
                    is_vocal_scene_active=bool(cur_win_is_vocal),
                    no_model_music=bool(
                        cont_ctx.get('no_model_music')
                        if (isinstance(cont_ctx, dict) and ('no_model_music' in cont_ctx))
                        else (
                            str(latent_dict.get('audio_soundtrack_mode') or (cont_ctx or {}).get('audio_soundtrack_mode') or '').strip().lower().startswith(('sfx_and_speech', 'sfx_speech_and_bgm_underlay', 'sfx_only'))
                            and (not bool((cont_ctx or {}).get('prompt_wants_diegetic_music', False)))
                        )
                    ),
                    token_hourglass_mode=token_hourglass_mode,
                    hourglass_face_protection=float(hourglass_face_protection),
                    ez17_hourglass_pass_hint=str(ez17_hourglass_pass_hint or ''),
                    refpack_active=bool((cont_ctx or {}).get('h3_refpack_bundle') or (cont_ctx or {}).get('h3_refmod_bundle') or (isinstance((cont_ctx or {}).get('h3_refpack_spec'), dict) and (cont_ctx or {})['h3_refpack_spec'].get('enabled'))),
                    pixel_w=int((cont_ctx or {}).get('width', latent_dict.get('width', 0)) or 0),
                    pixel_h=int((cont_ctx or {}).get('height', latent_dict.get('height', 0)) or 0),
                    hourglass_telemetry_out=hourglass_window_reports,
                )
                sampled_win_cpu = _stabilize_3d_video_latent_outliers(
                    sampled_win_cpu,
                    outlier_strength=outlier_suppression,
                    motion_physics_mode=active_motion_mode,
                    motion_strength=active_motion_strength,
                    anatomical_zones=active_anat_zones,
                )
                if seg_idx == 0:
                    try:
                        import torch.nn.functional as F
                        v0_stat = _unpack_av_tensors(sampled_win_cpu)[0]
                        if isinstance(v0_stat, torch.Tensor) and v0_stat.ndim == 5 and int(v0_stat.shape[2]) > 2:
                            v0_body = v0_stat[:, :, 1:, :, :].float()
                            head_slice = v0_body[:, :, :min(6, int(v0_body.shape[2])), :, :]
                            m_all = v0_body.mean(dim=(2, 3, 4), keepdim=True)
                            s_all = torch.clamp(v0_body.std(dim=(2, 3, 4), keepdim=True), min=1e-04)
                            m_head = head_slice.mean(dim=(2, 3, 4), keepdim=True)
                            s_head = torch.clamp(head_slice.std(dim=(2, 3, 4), keepdim=True), min=1e-04)
                            master_lat_stats['mean'] = (0.75 * m_head + 0.25 * m_all).detach().cpu()
                            master_lat_stats['std'] = (0.75 * s_head + 0.25 * s_all).detach().cpu()
                            master_lat_stats['prev_win_mean'] = master_lat_stats['mean'].clone()
                            master_lat_stats['prev_win_std'] = master_lat_stats['std'].clone()
                            b0, c0, t0, h0, w0 = v0_body.shape
                            v0_2d = v0_body.permute(0, 2, 1, 3, 4).reshape(b0 * t0, c0, h0, w0)
                            v0_lf = F.avg_pool2d(F.pad(v0_2d, (1, 1, 1, 1), mode='reflect'), kernel_size=3, stride=1)
                            v0_hf = (v0_2d - v0_lf).reshape(b0, t0, c0, h0, w0).permute(0, 2, 1, 3, 4)
                            master_lat_stats['w0_hf_std'] = torch.clamp(v0_hf.std(dim=(2, 3, 4), keepdim=True), min=1e-04).detach().cpu()
                            master_lat_stats['init_mean'] = master_lat_stats['mean'].clone()
                            master_lat_stats['init_std'] = master_lat_stats['std'].clone()
                            if not isinstance(master_lat_stats.get('master_kf_latent'), torch.Tensor):
                                master_lat_stats['master_kf_latent'] = v0_stat[:, :, 0:1, :, :].float().detach().cpu()
                            master_lat_stats['prev_tail_latent'] = v0_stat[:, :, -1:, :, :].float().detach().cpu()
                            if isinstance(active_anat_zones, dict) and '_ez_w0_rgb_anchor' not in active_anat_zones:
                                if isinstance(master_kf, torch.Tensor) and master_kf.ndim == 4 and master_kf.numel() > 16:
                                    active_anat_zones['_ez_w0_rgb_anchor'] = master_kf[-1:, :, :, :3].detach().cpu().float().clone()
                                    active_anat_zones['_ez_prev_rgb_anchor'] = active_anat_zones['_ez_w0_rgb_anchor'].clone()
                                elif cont_ctx and cont_ctx.get('video_vae') is not None:
                                    mid_i = min(int(v0_stat.shape[2]) - 1, max(1, int(v0_stat.shape[2]) // 3))
                                    w0_mid_lat = _repack_av_tensors(sampled_win_cpu, [v0_stat[:, :, :mid_i + 1, :, :]])
                                    w0_rgb_ref = _decode_handoff_frame_from_accum(w0_mid_lat, cont_ctx.get('video_vae'), overlap_t=1, tile_sz=int(cont_ctx.get('tile_size', 512) or 512), master_first_frame=None, seg_pixel_frames=seg_pixel_frames, anatomical_zones=None)
                                    if isinstance(w0_rgb_ref, torch.Tensor) and w0_rgb_ref.numel() > 16:
                                        active_anat_zones['_ez_w0_rgb_anchor'] = w0_rgb_ref.detach().cpu()
                                        active_anat_zones['_ez_prev_rgb_anchor'] = w0_rgb_ref.detach().cpu().clone()
                    except Exception as _ez_diag_err:
                        _ez_diag_warn('execute_temporal_chunked_sampling:5077', _ez_diag_err)
                elif seg_idx >= 1 and isinstance(master_lat_stats.get('w0_hf_std'), torch.Tensor):
                    try:
                        cur_list_hf = _unpack_av_tensors(sampled_win_cpu)
                        vk = cur_list_hf[0] if len(cur_list_hf) > 0 and isinstance(cur_list_hf[0], torch.Tensor) else None
                        if isinstance(vk, torch.Tensor) and vk.ndim == 5 and int(vk.shape[2]) > 2:
                            prism_spec_win = master_lat_stats.get('prism_spec')
                            if (not is_editorial_scenecut_win) and active_cont_mode == 'locked_stage_environment' and isinstance(prism_spec_win, dict) and prism_spec_win:
                                vk_restored = vk.clone()
                                vk_restored[:, :, 1:, :, :] = _prism_restore_latent_spectral_energy(vk[:, :, 1:, :, :], prism_spec_win, blend_weight=0.06)
                                cur_list_hf[0] = vk_restored
                                sampled_win_cpu = _repack_av_tensors(sampled_win_cpu, cur_list_hf)
                                vk = vk_restored
                            vk_body = vk[:, :, 1:, :, :].float()
                            cur_mean = vk_body.mean(dim=(2, 3, 4), keepdim=True).detach().cpu()
                            cur_std = torch.clamp(vk_body.std(dim=(2, 3, 4), keepdim=True), min=1e-04).detach().cpu()
                            master_lat_stats['prev_win_mean'] = cur_mean
                            master_lat_stats['prev_win_std'] = cur_std
                            master_lat_stats['prev_tail_latent'] = vk[:, :, -1:, :, :].float().detach().cpu()
                            if is_editorial_scenecut_win:
                                master_lat_stats['mean'] = cur_mean.clone()
                                master_lat_stats['std'] = cur_std.clone()
                                master_lat_stats['init_mean'] = cur_mean.clone()
                                master_lat_stats['init_std'] = cur_std.clone()
                                if isinstance(active_anat_zones, dict) and cont_ctx and cont_ctx.get('video_vae') is not None:
                                    mid_cut_i = min(int(vk.shape[2]) - 1, max(1, int(vk.shape[2]) // 3))
                                    cut_mid_lat = _repack_av_tensors(sampled_win_cpu, [vk[:, :, :mid_cut_i + 1, :, :]])
                                    cut_rgb_ref = _decode_handoff_frame_from_accum(cut_mid_lat, cont_ctx.get('video_vae'), overlap_t=1, tile_sz=int(cont_ctx.get('tile_size', 512) or 512), master_first_frame=None, seg_pixel_frames=seg_pixel_frames, anatomical_zones=None)
                                    if isinstance(cut_rgb_ref, torch.Tensor) and cut_rgb_ref.numel() > 16:
                                        active_anat_zones['_ez_w0_rgb_anchor'] = cut_rgb_ref.detach().cpu()
                                        active_anat_zones['_ez_prev_rgb_anchor'] = cut_rgb_ref.detach().cpu().clone()
                    except Exception as _ez_diag_err:
                        _ez_diag_warn('execute_temporal_chunked_sampling:5109', _ez_diag_err)
                macro_segment_latents.append((sampled_win_cpu, int(seg_pixel_frames)))
                segment_overlap_frames_list.append(int(applied_win_ov_frames if seg_idx >= 1 else 0))
                prev_seg_cpu = sampled_win_cpu
                if stitched_accum_cpu is None:
                    stitched_accum_cpu = sampled_win_cpu
                else:
                    cur_v_len = int(_unpack_av_tensors(sampled_win_cpu)[0].shape[2])
                    stitched_accum_cpu = _blend_and_cat_av_windows(stitched_accum_cpu, sampled_win_cpu, eff_win_ov, cur_v_len, temporal_rigidity=eff_temporal_rigidity, is_scene_cut=bool(is_editorial_scenecut_win))
                _emit_minipyav_live_video_preview(stitched_accum_cpu if stitched_accum_cpu is not None else sampled_win_cpu, seg_idx, total_wins, steps, steps, ref_rgb=master_kf, calib_decoder=preview_calib_decoder)
                del win_lat, win_noise
                if inter_window_purge or bool(prof.get('inter_window_vram_purge', False)):
                    comfy.model_management.soft_empty_cache()
                    if torch.cuda.is_available():
                        torch.cuda.empty_cache()
                else:
                    gc.collect()
            sampled_cpu = stitched_accum_cpu if stitched_accum_cpu is not None else (macro_segment_latents[0][0] if macro_segment_latents else fixed_samples)
    finally:
        cand_ref_parent = cont_ctx.get('video_model_ref2va') if isinstance(cont_ctx, dict) else None
        if materialized_ref2va_cut_model is not None and materialized_ref2va_cut_model is not orig_input_model and materialized_ref2va_cut_model is not cand_ref_parent:
            _cleanup_ephemeral_loaded_patcher(materialized_ref2va_cut_model, orig_input_model)
        if shift_override_model is not None and shift_override_model is not orig_input_model:
            _cleanup_ephemeral_loaded_patcher(shift_override_model, orig_input_model)
        materialized_ref2va_cut_model = None
        shift_override_model = None
    if isinstance(previous_latent_opt, dict) and 'samples' in previous_latent_opt:
        prev_s = _offload_completed_chunk_to_cpu(previous_latent_opt['samples'])
        prev_vid = _unpack_av_tensors(prev_s)[0]
        if isinstance(prev_vid, torch.Tensor) and prev_vid.ndim == 5 and (prev_vid.shape[2] > 1) and isinstance(primary_vid_t, torch.Tensor) and (prev_vid.shape[3:] == primary_vid_t.shape[3:]):
            prev_m = previous_latent_opt.get('ez_macro_segment_latents')
            if isinstance(prev_m, list) and len(prev_m) > 0:
                macro_segment_latents = list(prev_m) + (macro_segment_latents if macro_segment_latents else [(sampled_cpu, int(seg_pixel_frames))])
            else:
                macro_segment_latents = [(prev_s, int(previous_latent_opt.get('total_frames', seg_pixel_frames)))] + (macro_segment_latents if macro_segment_latents else [(sampled_cpu, int(seg_pixel_frames))])
    if enable_latent_2x_upscale and len(macro_segment_latents) <= 1:
        s_list = _unpack_av_tensors(sampled_cpu)
        vid_s = s_list[0]
        if isinstance(vid_s, torch.Tensor) and vid_s.ndim == 5:
            (b, c, t, h, w) = vid_s.shape
            use_h3_norm = (int(c) == 24)
            h3_m = torch.tensor(_EZ_H3_24CH_MEAN, dtype=torch.float32, device=vid_s.device).view(1, 24, 1, 1) if use_h3_norm else None
            h3_s = torch.tensor(_EZ_H3_24CH_STD, dtype=torch.float32, device=vid_s.device).view(1, 24, 1, 1) if use_h3_norm else None
            up_chunks = []
            for ts in range(0, t, upscale_chunk_t):
                te = min(t, ts + upscale_chunk_t)
                sub = vid_s[:, :, ts:te, :, :].permute(0, 2, 1, 3, 4).reshape(b * (te - ts), c, h, w)
                if use_h3_norm:
                    sub_n = (sub.float() - h3_m) / h3_s
                    up_n = comfy.utils.common_upscale(sub_n, w * 2, h * 2, 'bislerp', 'disabled')
                    up_sub = (up_n * h3_s + h3_m).to(dtype=vid_s.dtype).reshape(b, te - ts, c, h * 2, w * 2).permute(0, 2, 1, 3, 4)
                else:
                    up_sub = comfy.utils.common_upscale(sub, w * 2, h * 2, 'bislerp', 'disabled').reshape(b, te - ts, c, h * 2, w * 2).permute(0, 2, 1, 3, 4)
                up_chunks.append(up_sub.detach().cpu())
            s_list[0] = torch.cat(up_chunks, dim=2)
            sampled_cpu = _repack_av_tensors(sampled_cpu, s_list)
        elif isinstance(vid_s, torch.Tensor) and vid_s.ndim == 4:
            (b, c, h, w) = vid_s.shape
            s_list[0] = comfy.utils.common_upscale(vid_s, w * 2, h * 2, 'bislerp', 'disabled').detach().cpu()
            sampled_cpu = _repack_av_tensors(sampled_cpu, s_list)
    if aggressive_purge or not bool(prof.get('persistent_vram_weights', False)):
        if hasattr(comfy.model_management, 'unload_all_models'):
            comfy.model_management.unload_all_models()
        comfy.model_management.soft_empty_cache()
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    out_latent = latent_dict.copy()
    if isinstance(active_anat_zones, dict) and active_anat_zones and not bool(active_anat_zones.get('_ez_ever_scenecut', False)):
        out_latent['ez_character_identity_anchor'] = {
            'skeletal_rig': dict(active_anat_zones.get('skeletal_rig', {})) if isinstance(active_anat_zones.get('skeletal_rig'), dict) else {},
            'zone_rgb_stats': dict(active_anat_zones.get('zone_rgb_stats', {})) if isinstance(active_anat_zones.get('zone_rgb_stats'), dict) else {},
            'zone_hf_stats': dict(active_anat_zones.get('zone_hf_stats', {})) if isinstance(active_anat_zones.get('zone_hf_stats'), dict) else {},
            'face_crop_bhwc': active_anat_zones['face_crop_bhwc'].detach().cpu().to(dtype=torch.float16) if isinstance(active_anat_zones.get('face_crop_bhwc'), torch.Tensor) else None,
            'torso_crop_bhwc': active_anat_zones['torso_crop_bhwc'].detach().cpu().to(dtype=torch.float16) if isinstance(active_anat_zones.get('torso_crop_bhwc'), torch.Tensor) else None,
            'pelvic_crop_bhwc': active_anat_zones['pelvic_crop_bhwc'].detach().cpu().to(dtype=torch.float16) if isinstance(active_anat_zones.get('pelvic_crop_bhwc'), torch.Tensor) else None,
        }
    elif isinstance(active_anat_zones, dict) and bool(active_anat_zones.get('_ez_ever_scenecut', False)):
        out_latent['ez_character_identity_anchor'] = {}
    if isinstance((cont_ctx or {}).get('window_vocal_flags'), list):
        out_latent['window_vocal_flags'] = list(cont_ctx['window_vocal_flags'])
    if isinstance(cont_ctx, dict):
        if 'post_stitch_bgm_expected' in cont_ctx:
            out_latent['post_stitch_bgm_expected'] = bool(cont_ctx['post_stitch_bgm_expected'])
        if 'hero_char_refpack_all_windows' in cont_ctx:
            out_latent['hero_char_refpack_all_windows'] = bool(cont_ctx['hero_char_refpack_all_windows'])
        if 'story_timeline_lock' in cont_ctx:
            out_latent['story_timeline_lock'] = bool(cont_ctx['story_timeline_lock'])
    out_latent.pop('ez_continuation_ctx', None)
    out_latent['samples'] = sampled_cpu
    if len(macro_segment_latents) >= 2:
        out_latent['ez_macro_segment_latents'] = macro_segment_latents
        out_latent['ez_overlap_t'] = int(eff_final_h3_ov_tokens)
        out_latent['ez_overlap_frames'] = int(eff_final_h3_ov_frames)
        if len(segment_overlap_frames_list) == len(macro_segment_latents):
            out_latent['ez_segment_overlaps'] = list(segment_overlap_frames_list)
    final_vid_t = _unpack_av_tensors(sampled_cpu)[0]
    frame_cnt = int(latent_dict.get('total_frames', final_vid_t.shape[2] if isinstance(final_vid_t, torch.Tensor) and final_vid_t.ndim == 5 else 1))
    ticket = f'EZ_H3_TICKET_SEED_{seed}_FRAMES_{frame_cnt}'
    if hourglass_window_reports:
        try:
            from .engine_ez_adaptive_token_hourglass import format_hourglass_ticket_badge
            hg_badge = format_hourglass_ticket_badge(hourglass_window_reports[-1])
            if hg_badge:
                ticket = f'{ticket}_{hg_badge}'
            out_latent['ez_hourglass_telemetry'] = dict(hourglass_window_reports[-1])
        except Exception:
            pass
    return (out_latent, ticket)


def decode_ez07_synced_audio_output(out_latent: dict, audio_vae=None, bus: dict = None) -> dict:
    from pathlib import Path
    import tempfile
    import numpy as np

    def _silent_aud_07(sr_val: int = 32000) -> dict:
        return {
            'waveform': torch.zeros((1, 2, 1024), dtype=torch.float32),
            'sample_rate': max(8000, int(sr_val or 32000)),
        }

    def _normalize_comfy_audio_dict(cand_aud: dict, fallback_sr: int = 32000) -> dict:
        wf = cand_aud.get('waveform')
        sr_c = max(8000, int(cand_aud.get('sample_rate', fallback_sr) or fallback_sr))
        if not isinstance(wf, torch.Tensor) or wf.numel() == 0:
            return _silent_aud_07(sr_c)
        wt = torch.nan_to_num(wf.detach().cpu().float(), nan=0.0, posinf=0.0, neginf=0.0)
        if wt.ndim == 1:
            wt = wt.unsqueeze(0).repeat(2, 1).unsqueeze(0)
        elif wt.ndim == 2:
            if wt.shape[0] <= 8 and wt.shape[1] > 8:
                wt = wt.unsqueeze(0)
            else:
                wt = wt.T.unsqueeze(0)
        elif wt.ndim >= 4:
            wt = wt.reshape(1, int(wt.shape[1]) if wt.shape[1] <= 8 else 2, -1)
        if wt.shape[1] == 1:
            wt = wt.repeat(1, 2, 1)
        return {'waveform': wt.contiguous(), 'sample_rate': sr_c}

    lat_d = out_latent if isinstance(out_latent, dict) else {}
    bus_d = bus if isinstance(bus, dict) else {}
    eff_a_vae = audio_vae or lat_d.get('audio_vae_obj') or bus_d.get('audio_vae_obj')
    samples_raw = lat_d.get('samples')
    s_list = _unpack_av_tensors(samples_raw) if samples_raw is not None else []
    aud_lat = s_list[1] if len(s_list) > 1 and isinstance(s_list[1], torch.Tensor) else None
    macro_segs = lat_d.get('ez_macro_segment_latents') if isinstance(lat_d.get('ez_macro_segment_latents'), list) else None

    if eff_a_vae is not None and (aud_lat is not None or (macro_segs and len(macro_segs) >= 2)):
        try:
            from .engine_ez_08_cinematrix_cinema_vault import (
                _decode_audio_latent_to_wav,
                _decode_single_audio_chunk_safe,
                _wav_file_to_comfy_audio_dict,
            )
            if macro_segs and len(macro_segs) >= 2:
                aud_wins_07 = []
                for seg_entry in macro_segs:
                    if isinstance(seg_entry, (list, tuple)) and len(seg_entry) >= 2:
                        u_l = _unpack_av_tensors(seg_entry[0])
                        if len(u_l) > 1 and isinstance(u_l[1], torch.Tensor):
                            aud_wins_07.append((u_l[1], int(seg_entry[1] or 121)))
                if len(aud_wins_07) >= 2:
                    tmp_fd, tmp_wav_str = tempfile.mkstemp(prefix='ez07_sync_', suffix='.wav')
                    try:
                        import os as _os_tmp
                        _os_tmp.close(tmp_fd)
                    except Exception as _ez_diag_err:
                        _ez_diag_warn('decode_ez07_synced_audio_output:5262', _ez_diag_err)
                    tmp_wav_p = Path(tmp_wav_str)
                    try:
                        ok_w = _decode_audio_latent_to_wav(
                            eff_a_vae,
                            aud_lat,
                            tmp_wav_p,
                            audio_win_latents=aud_wins_07,
                            overlap_t=int(lat_d.get('ez_overlap_t', 2) or 2),
                            overlap_frames=int(lat_d.get('ez_overlap_frames', 0) or 0),
                            segment_overlaps=lat_d.get('ez_segment_overlaps'),
                            window_vocal_flags=lat_d.get('window_vocal_flags'),
                            native_fps=float(lat_d.get('frame_rate', bus_d.get('frame_rate', 24.0)) or 24.0),
                            audio_soundtrack_mode=str(lat_d.get('audio_soundtrack_mode') or bus_d.get('audio_soundtrack_mode') or 'sfx_and_speech'),
                            cinema_audio_profile='Off (Raw H3 Output)',
                        )
                        if ok_w and tmp_wav_p.exists():
                            return _wav_file_to_comfy_audio_dict(tmp_wav_p, target_sr=48000)
                    finally:
                        if tmp_wav_p.exists():
                            try:
                                tmp_wav_p.unlink()
                            except Exception:
                                pass
            if aud_lat is not None:
                (arr_np, sr_dec) = _decode_single_audio_chunk_safe(eff_a_vae, aud_lat, default_sr=32000)
                if isinstance(arr_np, np.ndarray) and arr_np.size >= 16:
                    arr_2d = arr_np if arr_np.ndim == 2 else np.stack([arr_np, arr_np], axis=-1)
                    wf_out = torch.from_numpy(np.ascontiguousarray(arr_2d.T, dtype=np.float32)).unsqueeze(0)
                    return {'waveform': wf_out, 'sample_rate': max(8000, int(sr_dec or 32000))}
        except Exception as dec_07_err:
            print(f'[EZ-SAMPLER-07] ⚠️ Audio-VAE direktavkodning för synced_audio misslyckades: {dec_07_err}')

    suno_dir = lat_d.get('suno_direct_audio') if isinstance(lat_d.get('suno_direct_audio'), dict) else (bus_d.get('suno_direct_audio') if isinstance(bus_d.get('suno_direct_audio'), dict) else None)
    if isinstance(suno_dir, dict) and isinstance(suno_dir.get('waveform'), torch.Tensor) and not bool(lat_d.get('suno_bypassed', False)):
        return _normalize_comfy_audio_dict(suno_dir, fallback_sr=48000)
    return _silent_aud_07(32000)

