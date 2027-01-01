# -*- coding: utf-8 -*-
import json
import math
import types as _ez_types
try:
    import torch
    import torch.nn.functional as F
except ImportError:
    torch = _ez_types.SimpleNamespace(Tensor=type("_EzTensorStub", (), {}), float32="float32", float16="float16", bfloat16="bfloat16", int8="int8", cuda=None)
    F = None

from .engine_ez_01_cinematrix_canvas_ingest import (
    probe_live_system_memory_and_silicon,
    compute_dynamic_ref2va_token_budget,
)
from .engine_ez_h3_av_revoice_and_clock import (
    REVOICE_MODES,
    snap_h3_native_frames,
    snap_h3_exact_av_clock_frames,
    h3_frames_to_exact_audio_ticks,
    discover_cinematrix_sound_packs,
    load_sound_pack_reference_audio,
    build_prompt_sound_pack_directive,
)

COVERAGE_ANGLE_PRESETS = [
    'close_up_insert (Close-Up Insert on Detail / Object / Face)',
    'reverse_angle_ots (Reverse Angle / Over-The-Shoulder 180-Axis Safe)',
    'low_angle_hero (Low-Angle Hero / Dramatic Upward Framing)',
    'high_angle_overhead (High-Angle / Overhead Bird-Eye Perspective)',
    'wide_establishing (Wide Establishing / Full Spatial Environment)',
    'follow_motion_tracking (Follow Motion / Lateral Steadicam Track)',
    'reaction_close_up (Tight 85mm Emotional Reaction Portrait)',
    'redub_voice_swap_0px (Zero-Pixel Re-Dub / Sound Pack Voice Swap)',
]

COVERAGE_AXIS_RULES = [
    'lock_180_degree_axis (Maintain Screen-Left / Screen-Right Eyeline Continuity)',
    'allow_creative_axis_cross (Intentional Dramatic Axis Shift)',
]


def _normalize_image_batch_bhwc(img_tensor: torch.Tensor) -> torch.Tensor:
    if not isinstance(img_tensor, torch.Tensor):
        raise ValueError('source_video_frames must be a valid ComfyUI IMAGE tensor [F, H, W, C].')
    t = img_tensor.detach().cpu().float()
    if t.ndim == 3:
        t = t.unsqueeze(0)
    if t.ndim != 4:
        raise ValueError(f'Expected 4D IMAGE tensor [F, H, W, C], received shape {tuple(t.shape)}.')
    if int(t.shape[-1]) not in (1, 3, 4) and int(t.shape[1]) in (1, 3, 4):
        t = t.permute(0, 2, 3, 1).contiguous()
    if int(t.shape[-1]) == 1:
        t = t.repeat(1, 1, 1, 3)
    elif int(t.shape[-1]) > 3:
        t = t[..., :3]
    return torch.clamp(t, 0.0, 1.0).contiguous()


def slice_and_budget_reference_video(
    source_video_frames: torch.Tensor,
    slice_start_sec: float = 0.0,
    target_duration_sec: float = 3.75,
    source_fps: float = 24.0,
    target_width: int = 832,
    target_height: int = 480,
    num_ref_images: int = 0,
    exact_av_clock_snap: bool = True,
    live_probe_override: dict = None,
) -> dict:
    """
    Slices a source video tensor [F, H, W, 3] at [slice_start_sec, slice_start_sec + target_duration_sec],
    snaps output generation length to the exact MiniMax-H3 AV clock (39 + 51k frames), and dynamically
    scales/strides <Video 1> according to live host VRAM & system RAM (zero hardcoded GPU thresholds).
    """
    frames_bhwc = _normalize_image_batch_bhwc(source_video_frames)
    total_src_frames = int(frames_bhwc.shape[0])
    src_h = int(frames_bhwc.shape[1])
    src_w = int(frames_bhwc.shape[2])
    fps = max(1.0, float(source_fps or 24.0))

    raw_target_frames = max(17, int(round(max(0.75, float(target_duration_sec or 3.75)) * fps)))
    gen_frames = (
        snap_h3_exact_av_clock_frames(raw_target_frames)
        if bool(exact_av_clock_snap)
        else snap_h3_native_frames(raw_target_frames)
    )
    snapped_dur_sec = float(gen_frames) / 24.0

    f_start = max(0, min(total_src_frames - 1, int(round(max(0.0, float(slice_start_sec or 0.0)) * fps))))
    slice_span = max(2, int(round(snapped_dur_sec * fps)))
    f_end = min(total_src_frames, f_start + slice_span)
    sliced = frames_bhwc[f_start:f_end]
    if int(sliced.shape[0]) < 2:
        sliced = frames_bhwc[:min(total_src_frames, 2)]
        if int(sliced.shape[0]) == 1:
            sliced = sliced.repeat(2, 1, 1, 1)

    eff_w = max(256, (int(target_width or src_w) // 16) * 16)
    eff_h = max(256, (int(target_height or src_h) // 16) * 16)

    probe = dict(live_probe_override) if isinstance(live_probe_override, dict) else probe_live_system_memory_and_silicon()
    budget = compute_dynamic_ref2va_token_budget(
        gen_width=eff_w,
        gen_height=eff_h,
        gen_frames=gen_frames,
        ref_video_count=1,
        ref_image_count=max(0, int(num_ref_images)),
        live_probe=probe,
    )

    stride = max(1, int(budget.get('ref_video_frame_stride', 1)))
    max_ref_frames = max(8, int(budget.get('ref_video_max_frames', 97)))
    strided = sliced[::stride]
    if int(strided.shape[0]) > max_ref_frames:
        idx = torch.linspace(0, int(strided.shape[0]) - 1, steps=max_ref_frames).round().long()
        strided = strided.index_select(0, idx)
    if int(strided.shape[0]) < 2:
        strided = sliced[:2]

    max_long = max(256, int(budget.get('ref_video_max_long_edge', 768)))
    cur_long = max(int(strided.shape[1]), int(strided.shape[2]))
    if cur_long > max_long:
        scale = float(max_long) / float(cur_long)
        ref_h = max(128, (int(round(int(strided.shape[1]) * scale)) // 16) * 16)
        ref_w = max(128, (int(round(int(strided.shape[2]) * scale)) // 16) * 16)
        chw = strided.permute(0, 3, 1, 2).contiguous()
        resized = F.interpolate(chw, size=(ref_h, ref_w), mode='bilinear', align_corners=False)
        budgeted_ref_video = torch.clamp(resized.permute(0, 2, 3, 1).contiguous(), 0.0, 1.0)
    else:
        ref_h = max(128, (int(strided.shape[1]) // 16) * 16)
        ref_w = max(128, (int(strided.shape[2]) // 16) * 16)
        if ref_h != int(strided.shape[1]) or ref_w != int(strided.shape[2]):
            chw = strided.permute(0, 3, 1, 2).contiguous()
            resized = F.interpolate(chw, size=(ref_h, ref_w), mode='bilinear', align_corners=False)
            budgeted_ref_video = torch.clamp(resized.permute(0, 2, 3, 1).contiguous(), 0.0, 1.0)
        else:
            budgeted_ref_video = strided.contiguous()

    return {
        'sliced_fullres_frames': sliced,
        'budgeted_ref_video': budgeted_ref_video,
        'slice_start_frame': int(f_start),
        'slice_end_frame': int(f_end),
        'gen_frames': int(gen_frames),
        'gen_audio_ticks_40hz': h3_frames_to_exact_audio_ticks(gen_frames),
        'gen_duration_sec': round(snapped_dur_sec, 4),
        'gen_width': int(eff_w),
        'gen_height': int(eff_h),
        'ref_video_width': int(budgeted_ref_video.shape[2]),
        'ref_video_height': int(budgeted_ref_video.shape[1]),
        'ref_video_frames': int(budgeted_ref_video.shape[0]),
        'token_budget': budget,
    }


def _slice_comfy_audio_window(audio_dict: dict, start_sec: float, duration_sec: float) -> dict:
    if not isinstance(audio_dict, dict) or not isinstance(audio_dict.get('waveform'), torch.Tensor):
        return None
    wf = audio_dict['waveform'].detach().cpu().float()
    sr = max(8000, int(audio_dict.get('sample_rate', 32000) or 32000))
    if wf.ndim == 1:
        wf = wf.view(1, 1, -1)
    elif wf.ndim == 2:
        wf = wf.unsqueeze(0)
    total_samples = int(wf.shape[-1])
    s0 = max(0, min(total_samples, int(round(max(0.0, float(start_sec)) * sr))))
    req = max(1600, int(round(max(0.5, float(duration_sec)) * sr)))
    seg = wf[..., s0:min(total_samples, s0 + req)].contiguous()
    if int(seg.shape[-1]) < req:
        seg = F.pad(seg, (0, req - int(seg.shape[-1])))
    out_slice = {'waveform': seg, 'sample_rate': sr}
    if audio_dict.get('ez_audio_origin'):
        out_slice['ez_audio_origin'] = str(audio_dict['ez_audio_origin'])
    if audio_dict.get('bgm_underlay_volume_db') is not None:
        out_slice['bgm_underlay_volume_db'] = float(audio_dict['bgm_underlay_volume_db'])
    return out_slice


def build_coverage_camera_angle_prompt(
    coverage_preset: str,
    focus_subject_or_action: str = '',
    axis_continuity_rule: str = COVERAGE_AXIS_RULES[0],
    num_ref_pictures: int = 0,
    sound_pack_name: str = '',
    has_ref_audio_1: bool = False,
    revoice_mode: str = REVOICE_MODES[0],
) -> str:
    preset_key = str(coverage_preset or COVERAGE_ANGLE_PRESETS[0]).split(' ', 1)[0].strip().lower()
    axis_locked = str(axis_continuity_rule or '').lower().startswith('lock_180')
    axis_clause = (
        'strictly obey the 180-degree camera line from <Video 1> so screen-left/screen-right spatial geography, eyelines, lighting key direction, wardrobe, and weather remain 100% continuous'
        if axis_locked
        else 'deliberately cross the camera axis for heightened dramatic tension while preserving 100% of the environment, wardrobe, lighting key, and motion continuity from <Video 1>'
    )
    pic_clause = ''
    if int(num_ref_pictures) == 1:
        pic_clause = ' Lock exact facial identity, skin texture, and costume details to <Picture 1>.'
    elif int(num_ref_pictures) >= 2:
        tags = ', '.join(f'<Picture {i + 1}>' for i in range(min(4, int(num_ref_pictures))))
        pic_clause = f' Lock exact character identities, facial geometry, and costume details to {tags}.'

    focus_clean = str(focus_subject_or_action or '').strip()
    focus_clause = f' Primary shot focus: {focus_clean}.' if focus_clean else ''

    angle_templates = {
        'close_up_insert': (
            f'Immediate hard-cut camera angle change from <Video 1> into an intimate 85mm cinema prime macro/close-up insert shot with shallow f/1.4 bokeh; '
            f'do NOT repeat the wide camera framing of <Video 1>, {axis_clause}.{pic_clause}{focus_clause}'
        ),
        'reverse_angle_ots': (
            f'Immediate hard-cut reverse-angle Over-The-Shoulder (OTS) 50mm anamorphic shot of the same live moment in <Video 1>, '
            f'foreground shoulder softly defocused in frame edge while capturing the opposite viewpoint; {axis_clause}.{pic_clause}{focus_clause}'
        ),
        'low_angle_hero': (
            f'Immediate hard-cut low-angle 28mm cinema lens hero shot looking upward at the subject during the exact ongoing action of <Video 1>, '
            f'commanding vertical depth and dramatic sky/ceiling perspective; {axis_clause}.{pic_clause}{focus_clause}'
        ),
        'high_angle_overhead': (
            f'Immediate hard-cut high-angle crane / overhead bird-eye 35mm composition looking down over the exact live scene and subject choreography in <Video 1>; '
            f'{axis_clause}.{pic_clause}{focus_clause}'
        ),
        'wide_establishing': (
            f'Immediate hard-cut wide 21mm anamorphic establishing master shot revealing the full surrounding architectural and environmental geography around the ongoing action of <Video 1>; '
            f'{axis_clause}.{pic_clause}{focus_clause}'
        ),
        'follow_motion_tracking': (
            f'Dynamic lateral Steadicam tracking shot moving smoothly alongside the subject action from <Video 1> with rich foreground/background parallax; '
            f'{axis_clause}.{pic_clause}{focus_clause}'
        ),
        'reaction_close_up': (
            f'Immediate hard-cut tight 85mm emotional reaction close-up portrait capturing subtle micro-expressions, breathing, eye catchlights, and lip nuance synchronized to the live moment in <Video 1>; '
            f'{axis_clause}.{pic_clause}{focus_clause}'
        ),
        'redub_voice_swap_0px': (
            f'Preserve the exact visual framing, camera motion, and 40Hz lip articulation of <Video 1> while re-synthesizing the audible vocal timbre cleanly.{pic_clause}{focus_clause}'
        ),
    }
    base_prompt = angle_templates.get(preset_key, angle_templates['close_up_insert'])
    eff_revoice = 'redub_freeze_video_0px' if preset_key == 'redub_voice_swap_0px' else str(revoice_mode or REVOICE_MODES[0])
    if (not eff_revoice.lower().startswith('off')) or has_ref_audio_1:
        base_prompt = build_prompt_sound_pack_directive(
            base_prompt=base_prompt,
            sound_pack_name=sound_pack_name,
            has_ref_audio_1=has_ref_audio_1,
            revoice_mode=eff_revoice,
        )
    return base_prompt.strip()


def execute_scene_coverage_and_camera_angles(
    source_video_frames: torch.Tensor,
    coverage_preset: str = COVERAGE_ANGLE_PRESETS[0],
    focus_subject_or_action: str = '',
    slice_start_sec: float = 0.0,
    target_duration_sec: float = 3.75,
    source_fps: float = 24.0,
    target_width: int = 832,
    target_height: int = 480,
    axis_continuity_rule: str = COVERAGE_AXIS_RULES[0],
    exact_av_clock_snap: bool = True,
    revoice_mode: str = REVOICE_MODES[0],
    sound_pack_name: str = 'None (Use Audio LoRA / Prompt Timbre Only)',
    revoice_timbre_strength: float = 0.96,
    source_video_audio: dict = None,
    character_ref_1: torch.Tensor = None,
    character_ref_2: torch.Tensor = None,
    sound_pack_audio: dict = None,
    cinematrix_bus: dict = None,
    video_clip=None,
    video_vae=None,
    audio_vae=None,
) -> tuple:
    """
    Executes EZ [16] Cinematrix Scene Coverage & Camera Angles (Available in both Freemium & PRO).
    Produces VRAM-budgeted <Video 1>, optional Sound Pack <Audio 1> re-voicing, compiled 3D camera prompt,
    updated cinematrix_bus for EZ [06]/[07]/[08], and optional direct Ref2VA CONDITIONING + LATENT.
    """
    ref_imgs = []
    for cand in (character_ref_1, character_ref_2):
        if isinstance(cand, torch.Tensor):
            norm_im = _normalize_image_batch_bhwc(cand)
            ref_imgs.append(norm_im[0:1])

    eff_src_frames_16 = (
        source_video_frames
        if isinstance(source_video_frames, torch.Tensor)
        else torch.zeros((1, 128, 128, 3), dtype=torch.float32)
    )
    slice_plan = slice_and_budget_reference_video(
        source_video_frames=eff_src_frames_16,
        slice_start_sec=slice_start_sec,
        target_duration_sec=target_duration_sec,
        source_fps=source_fps,
        target_width=target_width,
        target_height=target_height,
        num_ref_images=len(ref_imgs),
        exact_av_clock_snap=exact_av_clock_snap,
    )
    budgeted_ref_vid = slice_plan['budgeted_ref_video']
    gen_dur_sec = float(slice_plan['gen_duration_sec'])
    sliced_vid_audio = _slice_comfy_audio_window(source_video_audio, slice_start_sec, gen_dur_sec)

    preset_key = str(coverage_preset or COVERAGE_ANGLE_PRESETS[0]).split(' ', 1)[0].strip().lower()
    is_zero_px_redub = preset_key == 'redub_voice_swap_0px'
    eff_revoice_mode = 'redub_freeze_video_0px (Zero-Pixel-Change Video Lock + Full Sound Pack Voice Re-Dub)' if is_zero_px_redub else str(revoice_mode or REVOICE_MODES[0])
    revoice_active = not eff_revoice_mode.lower().startswith('off')

    resolved_sp_audio = None
    if revoice_active or (isinstance(sound_pack_audio, dict) and isinstance(sound_pack_audio.get('waveform'), torch.Tensor)):
        resolved_sp_audio = load_sound_pack_reference_audio(
            sound_pack_name=str(sound_pack_name or ''),
            direct_audio=sound_pack_audio,
            target_sr=32000,
        )
    if not (
        isinstance(resolved_sp_audio, dict)
        and isinstance(resolved_sp_audio.get('waveform'), torch.Tensor)
        and int(resolved_sp_audio['waveform'].numel()) >= 64
    ):
        resolved_sp_audio = None

    has_real_source_video_16 = (
        isinstance(source_video_frames, torch.Tensor)
        and source_video_frames.ndim == 4
        and int(source_video_frames.shape[0]) >= 2
        and float(source_video_frames.detach().abs().max().item()) > 1e-05
    )
    bus = dict(cinematrix_bus) if isinstance(cinematrix_bus, dict) else {}
    upstream_02_prompt_16 = str(bus.get('h3_video_timeline_prompt') or bus.get('timeline_prompt') or '').strip()
    passthrough_upstream_02_16 = bool(
        (not has_real_source_video_16)
        and (not revoice_active)
        and (resolved_sp_audio is None)
        and upstream_02_prompt_16
        and not bool(bus.get('qwenvl_02_bypassed', False))
        and not bool(bus.get('bypass_qwenvl_compiler', False))
    )
    if passthrough_upstream_02_16 and isinstance(source_video_audio, dict) and isinstance(source_video_audio.get('waveform'), torch.Tensor):
        sliced_vid_audio = dict(source_video_audio)

    compiled_prompt = (
        upstream_02_prompt_16
        if passthrough_upstream_02_16
        else build_coverage_camera_angle_prompt(
            coverage_preset=coverage_preset,
            focus_subject_or_action=focus_subject_or_action,
            axis_continuity_rule=axis_continuity_rule,
            num_ref_pictures=len(ref_imgs),
            sound_pack_name=str(sound_pack_name or ''),
            has_ref_audio_1=bool(resolved_sp_audio is not None),
            revoice_mode=eff_revoice_mode,
        )
    )

    if passthrough_upstream_02_16:
        out_ref_vid_16 = _normalize_image_batch_bhwc(eff_src_frames_16)[:1]
        bus['coverage_active'] = False
        bus['coverage_passthrough_ez02'] = True
        bus.pop('coverage_ref_video', None)
        bus.pop('master_prompt_override', None)
    else:
        out_ref_vid_16 = budgeted_ref_vid
        bus['coverage_active'] = True
        bus['coverage_passthrough_ez02'] = False
        bus['coverage_preset'] = preset_key
        bus['coverage_free_3d_camera'] = not is_zero_px_redub
        bus['coverage_ref_video'] = budgeted_ref_vid
        if sliced_vid_audio is not None:
            bus['coverage_ref_video_audio'] = sliced_vid_audio
        bus['coverage_compiled_prompt'] = compiled_prompt
        bus['master_prompt_override'] = compiled_prompt
        bus['width'] = int(slice_plan['gen_width'])
        bus['height'] = int(slice_plan['gen_height'])
        bus['duration_seconds'] = round(gen_dur_sec, 4)
        bus['exact_frame_count'] = int(slice_plan['gen_frames'])
        bus['coverage_token_budget'] = dict(slice_plan['token_budget'])

    if revoice_active:
        bus['revoice_timbre_swap_active'] = True
        bus['revoice_mode'] = eff_revoice_mode
        bus['revoice_timbre_strength'] = float(max(0.0, min(1.0, float(revoice_timbre_strength or 0.96))))
        if resolved_sp_audio is not None:
            bus['sound_pack_ref_audio'] = resolved_sp_audio
        suno_pkt = dict(bus.get('suno_music_studio')) if isinstance(bus.get('suno_music_studio'), dict) else {}
        if suno_pkt:
            suno_pkt['revoice_timbre_swap_active'] = True
            suno_pkt['revoice_mode'] = eff_revoice_mode
            suno_pkt['revoice_timbre_strength'] = float(max(0.0, min(1.0, float(revoice_timbre_strength or 0.96))))
            suno_pkt['sound_pack_name'] = str(sound_pack_name or '')
            if resolved_sp_audio is not None:
                suno_pkt['sound_pack_ref_audio'] = resolved_sp_audio
            bus['suno_music_studio'] = suno_pkt

    direct_cond = []
    direct_latent = {
        'samples': torch.zeros(
            (
                1,
                16,
                max(1, ((int(slice_plan['gen_frames']) - 1) // 4) + 1),
                max(8, int(slice_plan['gen_height']) // 8),
                max(8, int(slice_plan['gen_width']) // 8),
            ),
            dtype=torch.float32,
        ),
        'coverage_ref_video': None if passthrough_upstream_02_16 else budgeted_ref_vid,
        'revoice_timbre_swap_active': bool(revoice_active),
        'revoice_mode': eff_revoice_mode,
        'revoice_timbre_strength': float(max(0.0, min(1.0, float(revoice_timbre_strength or 0.96)))),
    }
    if resolved_sp_audio is not None:
        direct_latent['sound_pack_ref_audio'] = resolved_sp_audio

    if (not passthrough_upstream_02_16) and video_clip is not None and video_vae is not None and audio_vae is not None:
        try:
            from comfy_extras.nodes_minimax_h3 import MiniMaxH3ReferenceToVideo
            ref_batch = torch.cat(ref_imgs, dim=0) if ref_imgs else None
            ref_vids_arg = [budgeted_ref_vid]
            ref_vid_auds_arg = [sliced_vid_audio] if sliced_vid_audio is not None else None
            ref_auds_arg = [resolved_sp_audio] if resolved_sp_audio is not None else None
            h3_out = MiniMaxH3ReferenceToVideo.execute(
                video_clip,
                video_vae,
                audio_vae,
                compiled_prompt,
                int(slice_plan['gen_width']),
                int(slice_plan['gen_height']),
                int(slice_plan['gen_frames']),
                'match',
                ref_batch,
                ref_vids_arg,
                ref_vid_auds_arg,
                ref_auds_arg,
            )
            if h3_out is not None and len(h3_out) >= 2:
                direct_cond = h3_out[0]
                if isinstance(h3_out[1], dict):
                    direct_latent.update(h3_out[1])
        except Exception:
            direct_cond = []

    report_payload = {
        'node': 'EZ [16] Scene Coverage & Camera Angles',
        'coverage_preset': preset_key,
        'free_3d_camera_unpinned_f0': not is_zero_px_redub,
        'slice_frames': [int(slice_plan['slice_start_frame']), int(slice_plan['slice_end_frame'])],
        'gen_resolution': f"{slice_plan['gen_width']}x{slice_plan['gen_height']}",
        'gen_frames_39_plus_51k': int(slice_plan['gen_frames']),
        'gen_audio_ticks_40hz': int(slice_plan['gen_audio_ticks_40hz']),
        'gen_duration_sec': float(slice_plan['gen_duration_sec']),
        'budgeted_ref_video_shape': list(out_ref_vid_16.shape),
        'revoice_active': bool(revoice_active),
        'revoice_mode': eff_revoice_mode,
        'sound_pack_loaded': bool(resolved_sp_audio is not None),
        'dynamic_silicon_budget': slice_plan['token_budget'],
    }
    report_json = json.dumps(report_payload, indent=2, ensure_ascii=False)
    if resolved_sp_audio is not None:
        out_audio = dict(resolved_sp_audio)
        out_audio.setdefault('ez_audio_origin', 'sound_pack_16')
    elif sliced_vid_audio is not None:
        out_audio = sliced_vid_audio
    else:
        out_audio = {
            'waveform': torch.zeros((1, 2, max(1600, int(round(gen_dur_sec * 32000)))), dtype=torch.float32),
            'sample_rate': 32000,
            'ez_audio_origin': 'silent_fallback_16',
        }
    return (out_ref_vid_16, compiled_prompt, bus, out_audio, direct_cond, direct_latent, report_json)
