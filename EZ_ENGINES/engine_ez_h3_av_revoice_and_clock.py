# -*- coding: utf-8 -*-
import json
import math
import os
import struct
import wave
from pathlib import Path
import types as _ez_types
try:
    import numpy as np
except ImportError:
    np = None
try:
    import torch
    import torch.nn.functional as F
    _HAS_REAL_TORCH = True
except ImportError:
    _HAS_REAL_TORCH = False
    torch = _ez_types.SimpleNamespace(Tensor=type("_EzTensorStub", (), {}), float32="float32", float16="float16", bfloat16="bfloat16", int8="int8", cuda=None)
    F = None

REVOICE_MODES = [
    'off_keep_source_voice (Off — Keep Original Suno / Speech Voice)',
    'joint_revoice_1pass (Joint 1-Pass Re-Voice — Suno Lip-Sync + Sound Pack / Audio LoRA Timbre)',
    'redub_freeze_video_0px (Zero-Pixel Re-Dub — Freeze Video 100% + Swap Voice Timbre)',
]


def snap_h3_native_frames(frames: int) -> int:
    """Snaps frame count to MiniMax-H3 native 1-4-4-4-4 period: 5 + 17*k (22, 39, 56, 73, 90, 107, 124...)."""
    f_val = max(5, int(frames or 39))
    k_val = max(0, int(round(float(f_val - 5) / 17.0)))
    return int(5 + 17 * k_val)


def snap_h3_exact_av_clock_frames(frames: int, allow_short_22: bool = False) -> int:
    """
    Snaps frame count to the exact common LCM boundary of 24 fps H3 video (5 + 17*m)
    and 40 Hz H3 audio ticks (round(F * 40 / 24) == F * 5 / 3 integer):
      39 + 51*k -> 39, 90, 141, 192, 243, 294, 345...
    Every value satisfies both (F - 5) % 17 == 0 and (F * 40) % 24 == 0 with zero drift.
    """
    f_val = max(5, int(frames or 90))
    if allow_short_22 and f_val <= 28:
        return 22
    k_val = max(0, int(round(float(f_val - 39) / 51.0)))
    return int(39 + 51 * k_val)


def h3_frames_to_exact_audio_ticks(frames: int, fps: float = 24.0, tick_hz: float = 40.0) -> int:
    """Computes 40 Hz audio latent tick count corresponding to video frame count."""
    return max(1, int(round(float(max(1, int(frames))) * float(tick_hz) / max(1.0, float(fps)))))


def compute_tight_3tick_audio_feather_curve(overlap_ticks: int = 3, device='cpu', dtype=torch.float32):
    """
    Builds a tight 3-tick (75 ms @ 40 Hz) equal-power / raised-cosine crossfade curve
    preventing end-of-phrase syllable swallowing across multi-window joins.
    """
    n_t = max(1, min(6, int(overlap_ticks or 3)))
    if not _HAS_REAL_TORCH or not hasattr(torch, "linspace"):
        if n_t == 1:
            return [0.5]
        return [round(0.5 - 0.5 * math.cos((float(i) / float(n_t - 1)) * math.pi), 6) for i in range(n_t)]
    if n_t == 1:
        return torch.tensor([0.5], device=device, dtype=dtype)
    idx = torch.linspace(0.0, 1.0, steps=n_t, device=device, dtype=torch.float32)
    curve = 0.5 - 0.5 * torch.cos(idx * math.pi)
    return curve.to(dtype=dtype)


def build_linear_context_noise_ramp(
    held_latent_steps: int,
    seam_at_end: bool = True,
    min_seam_noise: float = 0.0,
    max_far_noise: float = 0.92,
    device='cpu',
    dtype=torch.float32,
    start_noise: float = None,
    end_noise: float = None,
):
    """
    Constructs a linear context_noise ramp across held continuation latent steps:
      - 0.0 right at the seam frame (locking pixel/color continuity across the cut)
      - ramping linearly up to ~0.92 at the far end of the held window so high-frequency
        skin/detail accumulation and color drift cannot compound across extensions.
    """
    n_steps = max(1, int(held_latent_steps or 1))
    if start_noise is not None and end_noise is not None:
        v0 = max(0.0, min(0.99, float(start_noise)))
        v1 = max(0.0, min(0.99, float(end_noise)))
        vals = [v0] if n_steps == 1 else [round(v0 + (v1 - v0) * (float(i) / float(n_steps - 1)), 6) for i in range(n_steps)]
        if _HAS_REAL_TORCH and hasattr(torch, "tensor"):
            return torch.tensor(vals, device=device, dtype=dtype)
        return vals
    lo = max(0.0, min(1.0, float(min_seam_noise)))
    hi = max(lo, min(0.99, float(max_far_noise)))
    if not _HAS_REAL_TORCH or not hasattr(torch, "linspace"):
        if n_steps == 1:
            return [lo]
        a_v, b_v = (hi, lo) if seam_at_end else (lo, hi)
        return [round(a_v + (b_v - a_v) * (float(i) / float(n_steps - 1)), 6) for i in range(n_steps)]
    if n_steps == 1:
        return torch.tensor([lo], device=device, dtype=dtype)
    if seam_at_end:
        ramp = torch.linspace(hi, lo, steps=n_steps, device=device, dtype=torch.float32)
    else:
        ramp = torch.linspace(lo, hi, steps=n_steps, device=device, dtype=torch.float32)
    return ramp.to(dtype=dtype)


def compute_linked_continuation_lora_damping(
    base_strength: float,
    continuation_index: int = 0,
    is_detail_or_realism_lora: bool = True,
    damping_factor: float = 0.5,
    is_linked_continuation: bool = None,
    is_realism_or_detail_lora: bool = None,
) -> float:
    """
    Halves detail/realism LoRA strength on linked continuation segments (continuation_index >= 1)
    so repeated multi-shot conditioning never over-bakes harsh contrast or plastic skin texture.
    """
    s_val = float(base_strength or 0.0)
    eff_cont = (1 if is_linked_continuation else 0) if is_linked_continuation is not None else int(continuation_index or 0)
    eff_real = bool(is_realism_or_detail_lora) if is_realism_or_detail_lora is not None else bool(is_detail_or_realism_lora)
    if eff_cont <= 0 or not eff_real:
        return s_val
    damp = max(0.15, min(1.0, float(damping_factor or 0.5)))
    return round(s_val * damp, 4)


def _candidate_sound_pack_dirs() -> list:
    dirs = []
    try:
        import folder_paths
        models_root = Path(folder_paths.models_dir)
        input_root = Path(folder_paths.get_input_directory())
        for sub in (
            models_root / 'sound_packs',
            models_root / 'audio_packs',
            models_root / 'refpacks',
            models_root / 'voices',
            input_root / 'sound_packs',
            input_root / 'voices',
        ):
            dirs.append(sub)
    except Exception:
        dirs = []
    here = Path(__file__).resolve().parent
    for rel_cand in (
        here.parent.parent.parent.parent / 'refpacks',
        Path.cwd() / 'refpacks',
        Path.cwd() / 'FOUNDRY_WORKSPACE' / 'SOUND_PACKS',
    ):
        dirs.append(rel_cand)
    unique_dirs = []
    seen = set()
    for d in dirs:
        try:
            rk = str(d.resolve()).lower()
        except Exception:
            rk = str(d).lower()
        if rk not in seen:
            seen.add(rk)
            unique_dirs.append(d)
    return unique_dirs


def discover_cinematrix_sound_packs() -> list:
    """
    Discovers available Sound Packs & Voice Reference Packs (.wav/.flac/.mp3/.ogg and
    RefPack .safetensors containing voice/audio tensors). Always returns 'None' at index 0.
    """
    found = []
    seen_labels = set()
    audio_exts = {'.wav', '.flac', '.mp3', '.ogg', '.m4a'}
    for base_d in _candidate_sound_pack_dirs():
        if not base_d.exists() or not base_d.is_dir():
            continue
        for fp in sorted(base_d.rglob('*')):
            if not fp.is_file():
                continue
            ext = fp.suffix.lower()
            rel_name = fp.relative_to(base_d).as_posix()
            if ext in audio_exts:
                lbl = f'{base_d.name}/{rel_name}'
                if lbl not in seen_labels:
                    seen_labels.add(lbl)
                    found.append(lbl)
            elif ext in ('.safetensors', '.sft'):
                try:
                    with open(fp, 'rb') as fh:
                        h_len = struct.unpack('<Q', fh.read(8))[0]
                        if 0 < h_len <= 16 * 1024 * 1024:
                            hdr = json.loads(fh.read(h_len).decode('utf-8', errors='ignore'))
                            has_aud = any(
                                ('voice' in str(k).lower() or 'audio' in str(k).lower())
                                for k in hdr.keys()
                                if k != '__metadata__'
                            )
                            if has_aud:
                                lbl = f'{base_d.name}/{rel_name}'
                                if lbl not in seen_labels:
                                    seen_labels.add(lbl)
                                    found.append(lbl)
                except Exception:
                    continue
    return ['None'] + sorted(found)


def _read_wav_file_to_tensor(file_path: Path, target_sr: int = 32000) -> dict:
    with wave.open(str(file_path), 'rb') as wf:
        n_ch = max(1, int(wf.getnchannels()))
        samp_w = int(wf.getsampwidth())
        sr = max(8000, int(wf.getframerate()))
        n_frames = int(wf.getnframes())
        raw_b = wf.readframes(n_frames)
    if samp_w == 2:
        arr = np.frombuffer(raw_b, dtype=np.int16).astype(np.float32) / 32768.0
    elif samp_w == 4:
        arr = np.frombuffer(raw_b, dtype=np.int32).astype(np.float32) / 2147483648.0
    elif samp_w == 1:
        arr = (np.frombuffer(raw_b, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    else:
        return {}
    if n_ch > 1:
        arr = arr.reshape(-1, n_ch).T
    else:
        arr = arr.reshape(1, -1)
    t_wav = torch.from_numpy(arr.copy()).unsqueeze(0).float()
    if sr != target_sr and t_wav.shape[-1] > 16:
        new_len = max(64, int(round(float(t_wav.shape[-1]) * float(target_sr) / float(sr))))
        t_wav = F.interpolate(t_wav, size=new_len, mode='linear', align_corners=False)
        sr = target_sr
    return {'waveform': t_wav.contiguous(), 'sample_rate': int(sr)}


def load_sound_pack_reference_audio(
    sound_pack_name: str = 'None',
    direct_audio: dict = None,
    target_sr: int = 32000,
    max_ref_seconds: float = 12.0,
) -> dict:
    """
    Resolves a Sound Pack / Voice Pack into a clean ComfyUI AUDIO dict {'waveform': [1, C, N], 'sample_rate': sr}
    ready to be passed as <Audio 1> (ref_audios) into MiniMaxH3ReferenceToVideo.
    """
    if isinstance(direct_audio, dict) and isinstance(direct_audio.get('waveform'), torch.Tensor) and direct_audio['waveform'].numel() >= 256:
        w_in = direct_audio['waveform'].detach().cpu().float()
        if w_in.ndim == 2:
            w_in = w_in.unsqueeze(0)
        elif w_in.ndim == 1:
            w_in = w_in.view(1, 1, -1)
        sr_in = max(8000, int(direct_audio.get('sample_rate', target_sr) or target_sr))
        if sr_in != target_sr and w_in.shape[-1] > 16:
            new_n = max(64, int(round(float(w_in.shape[-1]) * float(target_sr) / float(sr_in))))
            w_in = F.interpolate(w_in, size=new_n, mode='linear', align_corners=False)
            sr_in = target_sr
        max_n = int(round(max(1.5, float(max_ref_seconds)) * float(sr_in)))
        if w_in.shape[-1] > max_n:
            w_in = w_in[..., :max_n].contiguous()
        return {'waveform': w_in.contiguous(), 'sample_rate': int(sr_in), 'source_label': 'direct_sound_pack_audio'}

    sp_str = str(sound_pack_name or '').strip()
    if not sp_str or sp_str == 'None':
        return {}

    resolved_path = None
    cand_direct = Path(sp_str)
    if cand_direct.is_file():
        resolved_path = cand_direct
    else:
        for base_d in _candidate_sound_pack_dirs():
            if not base_d.exists():
                continue
            stripped = sp_str[len(base_d.name) + 1:] if sp_str.startswith(base_d.name + '/') else sp_str
            cand_p = base_d / stripped
            if cand_p.is_file():
                resolved_path = cand_p
                break
    if resolved_path is None or not resolved_path.is_file():
        return {}

    ext = resolved_path.suffix.lower()
    loaded = {}
    if ext == '.wav':
        try:
            loaded = _read_wav_file_to_tensor(resolved_path, target_sr=target_sr)
        except Exception:
            loaded = {}
    if not loaded and ext in ('.wav', '.mp3', '.flac', '.ogg', '.m4a'):
        try:
            import torchaudio
            (w_ta, sr_ta) = torchaudio.load(str(resolved_path))
            w_ta = w_ta.unsqueeze(0).float()
            if int(sr_ta) != target_sr and w_ta.shape[-1] > 16:
                new_n = max(64, int(round(float(w_ta.shape[-1]) * float(target_sr) / float(sr_ta))))
                w_ta = F.interpolate(w_ta, size=new_n, mode='linear', align_corners=False)
                sr_ta = target_sr
            loaded = {'waveform': w_ta.contiguous(), 'sample_rate': int(sr_ta)}
        except Exception:
            loaded = {}
    if not loaded and ext in ('.safetensors', '.sft'):
        try:
            import safetensors.torch
            sd = safetensors.torch.load_file(str(resolved_path), device='cpu')
            for wk in ('voice_waveform', 'audio_waveform', 'voice.waveform', 'audio.waveform'):
                if isinstance(sd.get(wk), torch.Tensor) and sd[wk].numel() >= 256:
                    wt = sd[wk].detach().cpu().float()
                    if wt.ndim == 1:
                        wt = wt.view(1, 1, -1)
                    elif wt.ndim == 2:
                        wt = wt.unsqueeze(0)
                    loaded = {'waveform': wt.contiguous(), 'sample_rate': int(target_sr)}
                    break
        except Exception:
            loaded = {}
    if isinstance(loaded.get('waveform'), torch.Tensor):
        sr_f = int(loaded.get('sample_rate', target_sr) or target_sr)
        max_n = int(round(max(1.5, float(max_ref_seconds)) * float(sr_f)))
        w_f = loaded['waveform']
        if w_f.shape[-1] > max_n:
            w_f = w_f[..., :max_n].contiguous()
        peak = float(w_f.abs().max().item()) if w_f.numel() > 0 else 0.0
        if peak > 1e-05:
            w_f = (w_f / peak) * 0.88
        return {
            'waveform': w_f.contiguous(),
            'sample_rate': sr_f,
            'source_label': resolved_path.name,
            'source_path': str(resolved_path),
        }
    return {}


def compute_40hz_phoneme_syllable_envelope(
    waveform: torch.Tensor,
    sample_rate: int = 32000,
    target_ticks: int = 150,
) -> dict:
    """
    Extracts a 40 Hz vocal syllable energy curve and consonant-attack onset curve from a source
    speech or Suno vocal waveform so lip-sync timing stays locked to exact phoneme boundaries.
    """
    n_ticks = max(1, int(target_ticks or 1))
    if not isinstance(waveform, torch.Tensor) or waveform.numel() < 32:
        ones = torch.ones((n_ticks,), dtype=torch.float32)
        zeros = torch.zeros((n_ticks,), dtype=torch.float32)
        return {'voiced_envelope': ones, 'onset_envelope': zeros, 'voiced_ratio': 1.0}

    w = waveform.detach().cpu().float()
    if w.ndim == 3:
        w = w.mean(dim=(0, 1))
    elif w.ndim == 2:
        w = w.mean(dim=0)
    else:
        w = w.reshape(-1)

    sr = max(8000, int(sample_rate or 32000))
    samples_per_tick = max(16, int(round(float(sr) / 40.0)))
    req_len = n_ticks * samples_per_tick
    if int(w.numel()) < req_len:
        w = F.pad(w, (0, req_len - int(w.numel())))
    elif int(w.numel()) > req_len:
        w = w[:req_len]

    frames = w.view(n_ticks, samples_per_tick)
    rms = torch.sqrt(torch.mean(frames ** 2, dim=-1) + 1e-08)
    p95 = float(torch.quantile(rms, 0.95).item()) if n_ticks >= 4 else float(rms.max().item())
    norm_rms = torch.clamp(rms / max(1e-04, p95), 0.0, 1.0)

    # Smooth 3-tick (75 ms) vocal nucleus envelope
    sm_rms = F.avg_pool1d(norm_rms.view(1, 1, -1), kernel_size=3, stride=1, padding=1).view(-1)[:n_ticks]
    voiced_env = torch.clamp((sm_rms - 0.07) / 0.38, 0.0, 1.0)

    # Positive first-difference detects plosive/consonant attacks (p/t/k/b/d/s)
    diff = torch.zeros_like(norm_rms)
    if n_ticks >= 2:
        diff[1:] = torch.clamp(norm_rms[1:] - norm_rms[:-1], min=0.0)
    max_d = float(diff.max().item()) if n_ticks >= 2 else 0.0
    onset_env = torch.clamp(diff / max(0.08, max_d), 0.0, 1.0) if max_d > 1e-05 else torch.zeros_like(norm_rms)

    voiced_ratio = float((voiced_env > 0.18).float().mean().item())
    return {
        'voiced_envelope': voiced_env.contiguous(),
        'onset_envelope': onset_env.contiguous(),
        'voiced_ratio': round(voiced_ratio, 4),
    }


def build_phoneme_locked_revoice_masks(
    video_mask_template: torch.Tensor,
    audio_latent_template: torch.Tensor,
    source_waveform: torch.Tensor = None,
    sample_rate: int = 32000,
    revoice_mode: str = 'joint_revoice_1pass',
    timbre_swap_strength: float = 0.96,
    silence_mask_floor: float = 0.14,
    audio_time_dim: int = -1,
) -> dict:
    """
    Builds synchronized NestedTensor-ready (video_mask, audio_mask) tensors for Sovereign Phoneme-Locked Re-Voicing:
      - 'off_keep_source_voice': audio_mask = 0.0 (locks original Suno/speech audio 100%).
      - 'joint_revoice_1pass': video_mask = active generation mask; audio_mask follows 40 Hz phoneme envelope
        (low in silent gaps to preserve exact pauses/phrasing, slightly anchored on consonant attacks for razor
        lip-sync, high ~0.96 on voiced vowels so Sound Pack <Audio 1> + Audio-Branch LoRA replace voice timbre).
      - 'redub_freeze_video_0px': video_mask = 0.0 (freezes 100% of existing video pixels with zero visual drift!)
        while audio_mask runs the 40 Hz phoneme-locked re-voicing curve.
    """
    mode_low = str(revoice_mode or '').strip().lower()
    vm = video_mask_template.clone().detach().cpu().float()
    t_dim = int(audio_time_dim) if int(audio_time_dim) >= 0 else (int(audio_latent_template.ndim) - 1)
    n_ticks = max(1, int(audio_latent_template.shape[t_dim]))
    am_shape = [1] * int(audio_latent_template.ndim)
    am_shape[t_dim] = n_ticks

    is_freeze_video = mode_low.startswith('redub_freeze_video') or ('0px' in mode_low) or ('freeze_video' in mode_low)
    is_revoice_active = is_freeze_video or mode_low.startswith('joint_revoice') or ('revoice' in mode_low and not mode_low.startswith('off'))

    if not is_revoice_active:
        am = torch.zeros(am_shape, dtype=torch.float32, device='cpu')
        return {
            'video_mask': vm,
            'audio_mask': am,
            'revoice_active': False,
            'video_frozen': False,
            'mean_audio_mask': 0.0,
            'voiced_ratio': 0.0,
        }

    if is_freeze_video:
        vm = torch.zeros_like(vm)

    ceil_v = max(0.55, min(0.995, float(timbre_swap_strength or 0.96)))
    floor_v = max(0.02, min(0.45, float(silence_mask_floor or 0.14)))
    env_info = compute_40hz_phoneme_syllable_envelope(source_waveform, sample_rate=sample_rate, target_ticks=n_ticks)
    voiced_c = env_info['voiced_envelope']
    onset_c = env_info['onset_envelope']

    # Voiced syllables open mask to ceil_v (~0.96) for full timbre swap; consonant attacks dip slightly (~0.11)
    # so plosive phoneme timing from the encoded [12] latent anchors exact syllable boundaries.
    consonant_anchor_dip = 0.11 * onset_c * voiced_c
    curve_1d = torch.clamp(floor_v + (ceil_v - floor_v) * voiced_c - consonant_anchor_dip, min=floor_v, max=ceil_v)

    view_shape = [1] * int(audio_latent_template.ndim)
    view_shape[t_dim] = n_ticks
    am = curve_1d.view(*view_shape).contiguous()

    return {
        'video_mask': vm,
        'audio_mask': am,
        'revoice_active': True,
        'video_frozen': bool(is_freeze_video),
        'mean_audio_mask': round(float(am.mean().item()), 4),
        'voiced_ratio': float(env_info['voiced_ratio']),
    }


def build_prompt_sound_pack_directive(
    base_prompt: str,
    has_sound_pack_audio: bool = None,
    revoice_mode: str = 'off',
    sound_pack_name: str = '',
    has_ref_audio_1: bool = None,
) -> str:
    """
    Appends an explicit MiniMax-H3 <Audio 1> vocal timbre binding clause when a Sound Pack reference
    waveform is supplied so H3 locks vocal identity to <Audio 1> without altering visual tags.
    """
    p_txt = str(base_prompt or '').strip()
    m_low = str(revoice_mode or '').strip().lower()
    eff_has_sp = bool(has_ref_audio_1) if has_ref_audio_1 is not None else bool(has_sound_pack_audio)
    if not eff_has_sp and str(sound_pack_name or '').strip() and not str(sound_pack_name).strip().lower().startswith('none'):
        eff_has_sp = True
    if not eff_has_sp or m_low.startswith('off'):
        return p_txt
    if '<audio 1>' in p_txt.lower():
        return p_txt
    sp_lbl = str(sound_pack_name or '').strip()
    sp_hint = f' ({sp_lbl})' if (sp_lbl and not sp_lbl.lower().startswith('none')) else ''
    clause = (
        f'Render the voice and vocal timbre matching the exact acoustic identity and resonance of <Audio 1>{sp_hint} '
        'while keeping mouth articulation strictly synchronized to the conditioned syllable rhythm.'
    )
    if '[Overall Soundscape]' in p_txt:
        return p_txt.replace('[Overall Soundscape]\n', f'[Overall Soundscape]\n{clause} ', 1)
    return f'{p_txt}\n\n{clause}'.strip()
