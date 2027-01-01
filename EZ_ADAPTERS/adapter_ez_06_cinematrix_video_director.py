# -*- coding: utf-8 -*-
from ..EZ_ENGINES.engine_ez_06_cinematrix_video_director import MASTER_DURATION_PRESETS, MOTION_PHYSICS_MODES, SUBJECT_STANCE_POSTURE_PRESETS, BODY_CHOREOGRAPHY_PRESETS, CAMERA_TRAJECTORY_ARC_PRESETS, TEMPORAL_WINDOW_HORIZON_MODES, SCENE_CONTINUITY_MODES, H3_PHASE_LOCK_CYCLE_MODES, KINEMATIC_MOTION_PROTOTYPES, resolve_effective_motion_physics_mode, resolve_effective_window_horizon_seconds, resolve_scene_continuity_mode, resolve_h3_phase_lock_config, extract_editorial_scenecut_window_indices, _resolve_content_rating_tier, _scrub_unrequested_genital_hallucinations, _scrub_sfx_vocal_triggers, _apply_3axis_window_directives_to_acts, _build_director_preset_and_species_authority, _deconflict_vocal_negative_prompt, _normalize_nested_subject_tags_06, project_video_kinematic_conditioning, _synthesize_start_mid_end_keyframes, _resolve_window_fl2va_start_mid_end, _extract_latent_motion_capture_deltas, _extract_chronological_shot_prompts, _build_reference_video_audio_packet, build_temporal_director_conditioning_and_latent


import re
import math
import gc
import random
import torch
import comfy.utils
import comfy.model_management

class EzCinematrixDirectorAdapter:
    """Adapter routing I2VA/T2VA/REF2VA modes, keyframe anchoring, kinematic motion physics, reference video audio lip-sync, and continuity metadata."""

    @staticmethod
    def compile_guide(video_model_fl2va, video_clip, video_vae, production_mode, timeline_prompt, negative_prompt, video_width, video_height, duration_seconds, frame_rate, overlap_frames, master_duration='20-second', motion_physics_mode=MOTION_PHYSICS_MODES[0], motion_transfer_strength=0.65, subject_stance_posture=SUBJECT_STANCE_POSTURE_PRESETS[0], body_choreography_preset=BODY_CHOREOGRAPHY_PRESETS[0], camera_trajectory_arc=CAMERA_TRAJECTORY_ARC_PRESETS[0], video_model_ref2va=None, audio_vae=None, keyframe_image=None, ref_image_2_person=None, ref_image_3_clothing=None, ref_image_4_background=None, reference_motion_video=None, reference_video_audio=None, cinematrix_bus=None, temporal_window_horizon=TEMPORAL_WINDOW_HORIZON_MODES[0], scene_continuity_mode=SCENE_CONTINUITY_MODES[0], video_negative_prompt='', h3_phase_lock_cycles=H3_PHASE_LOCK_CYCLE_MODES[0], h3_soft_ramp_tokens=0):
        bus = dict(cinematrix_bus) if isinstance(cinematrix_bus, dict) else {}
        tier_prof = dict(bus.get('hardware_tier_profile', {})) if isinstance(bus.get('hardware_tier_profile'), dict) else {}
        if isinstance(cinematrix_bus, dict) and 'duration_seconds' in bus and float(bus['duration_seconds']) > 0.0:
            eff_duration = float(bus['duration_seconds'])
            resolved_master_dur = str(bus.get('master_duration', f'{int(round(eff_duration))}-second'))
        else:
            md_str = str(master_duration or '20-second').strip().lower()
            if md_str == 'custom' and float(duration_seconds) > 0.0:
                eff_duration = float(duration_seconds)
                resolved_master_dur = f'{int(round(eff_duration))}-second'
            elif md_str == 'random':
                picked = random.choice(MASTER_DURATION_PRESETS)
                m_r = re.search('(\\d+(?:\\.\\d+)?)', picked)
                eff_duration = float(m_r.group(1)) if m_r else 20.0
                resolved_master_dur = picked
            else:
                m_d = re.search('(\\d+(?:\\.\\d+)?)', md_str)
                if m_d and (abs(float(duration_seconds) - 20.0) < 0.0001 or abs(float(duration_seconds) - float(m_d.group(1))) < 0.0001):
                    eff_duration = float(m_d.group(1))
                    resolved_master_dur = str(master_duration)
                else:
                    eff_duration = float(duration_seconds) if float(duration_seconds) > 0.0 else 20.0
                    resolved_master_dur = f'{int(round(eff_duration))}-second'
        has_02_master = isinstance(cinematrix_bus, dict) and not bool(bus.get('qwenvl_02_bypassed', False))
        bus_stance = str(bus.get('subject_stance_posture', '') or '').strip()
        bus_choreo = str(bus.get('body_choreography_preset', '') or '').strip()
        bus_arc = str(bus.get('camera_trajectory_arc', '') or '').strip()
        bus_cont_mode = str(bus.get('scene_continuity_mode', '') or '').strip()
        bus_resolved_cont = str(bus.get('resolved_scene_continuity_mode', '') or '').strip()
        eff_stance = str(subject_stance_posture or '').strip()
        if has_02_master and bus_stance and not bus_stance.lower().startswith('auto_from_prompt'):
            eff_stance = bus_stance
        elif (not eff_stance or eff_stance.lower().startswith('auto_from_prompt')) and bus_stance:
            eff_stance = bus_stance
        elif eff_stance.lower() == 'random':
            eff_stance = random.choice(SUBJECT_STANCE_POSTURE_PRESETS[1:])
        eff_choreo = str(body_choreography_preset or '').strip()
        if has_02_master and bus_choreo and not bus_choreo.lower().startswith('auto_from_prompt'):
            eff_choreo = bus_choreo
        elif (not eff_choreo or eff_choreo.lower().startswith('auto_from_prompt')) and bus_choreo:
            eff_choreo = bus_choreo
        elif eff_choreo.lower() == 'random':
            eff_choreo = random.choice(BODY_CHOREOGRAPHY_PRESETS[1:])
        eff_arc = str(camera_trajectory_arc or '').strip()
        if has_02_master and bus_arc and not bus_arc.lower().startswith('follow_02'):
            eff_arc = bus_arc
        elif (not eff_arc or eff_arc.lower().startswith('follow_02')) and bus_arc:
            eff_arc = bus_arc
        elif eff_arc.lower() == 'random':
            eff_arc = random.choice(CAMERA_TRAJECTORY_ARC_PRESETS[1:])
        eff_cont_mode = str(scene_continuity_mode or SCENE_CONTINUITY_MODES[0]).strip()
        if (not eff_cont_mode or eff_cont_mode.lower().startswith('auto_from_prompt')) and bus_cont_mode and not bus_cont_mode.lower().startswith('auto_from_prompt'):
            eff_cont_mode = bus_cont_mode
        elif eff_cont_mode.lower().startswith('auto_from_prompt') and has_02_master and bus_resolved_cont in ('locked_stage_environment', 'continuous_one_shot', 'hollywood_multi_scene_cuts'):
            eff_cont_mode = bus_resolved_cont
        elif eff_cont_mode.lower() == 'random':
            eff_cont_mode = random.choice(SCENE_CONTINUITY_MODES[1:])
        bus['subject_stance_posture'] = eff_stance
        bus['body_choreography_preset'] = eff_choreo
        bus['camera_trajectory_arc'] = eff_arc
        bus['scene_continuity_mode'] = eff_cont_mode
        _raw_tl_06 = str(timeline_prompt or '').strip()
        _bus_tl_06 = str(bus.get('h3_video_timeline_prompt', '') or '').strip()
        _ez17_orig_06 = str(bus.get('ez17_original_ez02_prompt', '') or '').strip()
        if (
            bool(bus.get('ez17_complement_polish_active', False))
            and _bus_tl_06
            and (not _raw_tl_06 or (_ez17_orig_06 and _raw_tl_06 == _ez17_orig_06))
        ):
            _selected_tl_06 = _bus_tl_06
        else:
            _selected_tl_06 = _raw_tl_06 or _bus_tl_06
        eff_pos = _normalize_nested_subject_tags_06(_selected_tl_06)
        has_multi_cast_06 = int(bus.get('main_cast_count', 1) or 1) >= 2 or bool(bus.get('has_background_extras', False)) or bool(re.search(r'(?i)(?:<\s*(?:main[_\s-]*)?subject\s*2\s*>|\bcharacter\s*2\b|\btwo[-\s]?shot\b|\binterview(?:ing)?\b)', eff_pos))
        is_crowd_scene = has_multi_cast_06 or bool(bus.get('is_multi_subject_crowd', False)) or any(eff_stance.lower().startswith(k) for k in ('standing_social', 'epic_battlefield', 'nsfw_threesome', 'nsfw_orgy'))
        is_outro_follow = eff_arc.lower().startswith('outro_track_to_follow')
        user_scene_in_06 = str(bus.get('user_scene_input') or eff_pos).strip()
        resolved_cont_06 = resolve_scene_continuity_mode(eff_cont_mode, user_scene_in_06, eff_stance, eff_choreo, eff_arc)
        force_3ax_cam = (resolved_cont_06 != 'locked_stage_environment') or (bool(eff_arc.strip()) and not eff_arc.lower().startswith(('follow_02', 'auto'))) or eff_stance.lower().startswith('story_vehicle') or eff_choreo.lower().startswith(('running_action', 'catwalk_runway', 'story_multi_act'))
        rating_tier = str(bus.get('content_rating_tier', '') or '').strip().lower()
        if not rating_tier:
            rating_tier = _resolve_content_rating_tier(str(bus.get('content_rating_mode', 'Uncensored')), eff_pos, eff_stance, eff_choreo)
        elif rating_tier != 'sfw' and (eff_stance.lower().startswith('nsfw_') or eff_choreo.lower().startswith('nsfw_')):
            rating_tier = 'nsfw_explicit'
        is_nsfw = (rating_tier != 'sfw')
        style_low = str(bus.get('style_target', '') or '').strip().lower()
        from ..EZ_ENGINES.engine_ez_02_cinematrix_qwenvl_timeline import (
            get_negative_prompt_entry,
            sanitize_modern_dit_negative_prompt,
        )
        neg_fb_06 = get_negative_prompt_entry('VIDEO_NEGATIVE', 'fallback')
        neg_sfw_06 = get_negative_prompt_entry('VIDEO_NEGATIVE', 'sfw_extra') if rating_tier == 'sfw' else ''
        default_core_neg = ', '.join([p for p in (neg_sfw_06, neg_fb_06) if p])
        if rating_tier == 'sfw':
            eff_pos = _scrub_unrequested_genital_hallucinations(eff_pos, '')
        bus_vid_neg = str(bus.get('video_negative_prompt') or '').strip()
        bus_img_neg = str(bus.get('image_negative_prompt') or '').strip()
        raw_vid_in = str(video_negative_prompt or '').strip()
        raw_legacy_in = str(negative_prompt or '').strip()
        if raw_vid_in:
            eff_neg = raw_vid_in
        elif raw_legacy_in:
            eff_neg = bus_vid_neg if (bus_vid_neg and bus_img_neg and raw_legacy_in == bus_img_neg) else raw_legacy_in
        else:
            eff_neg = bus_vid_neg or str(bus.get('adaptive_negative_prompt') or default_core_neg).strip()
        try:
            v_arch_06 = str(bus.get('video_arch') or bus.get('ez_video_arch') or '').strip().lower()
            eff_neg = sanitize_modern_dit_negative_prompt(eff_neg, strip_audio_video=False, strip_cjk=(v_arch_06 not in ('wan21', 'wan22')), max_terms=64) or default_core_neg
        except Exception:
            pass
        bus['video_negative_prompt'] = eff_neg
        bus['adaptive_negative_prompt'] = eff_neg
        allow_cam_move = bool(bus.get('allow_camera_movement', False)) or bool(force_3ax_cam)
        if not allow_cam_move and 'allow_camera_movement' not in bus:
            try:
                from ..EZ_ENGINES.engine_ez_02_cinematrix_qwenvl_timeline import _is_intentional_camera_movement_requested
                allow_cam_move = _is_intentional_camera_movement_requested(str(bus.get('camera_movement', '')), '', eff_pos)
            except Exception:
                allow_cam_move = False
        bypass_omni_06 = bool(bus.get('bypass_omni_reference', False))
        is_explicit_01_t2i_06 = bool(bus.get('canvas_01_executed', False)) and str(bus.get('canvas_01_generation_mode', '') or '').strip().upper().startswith('T2I')
        omni_b = {} if bypass_omni_06 else (bus.get('omni_reference_bundle') if isinstance(bus.get('omni_reference_bundle'), dict) else {})
        suno_raw_06 = bus.get('suno_music_studio') if isinstance(bus.get('suno_music_studio'), dict) else {}
        suno_cfg = dict(suno_raw_06) if (not bus.get('bypass_suno_music') and bool(suno_raw_06.get('active', False))) else {}
        bus_aud_mode = str(bus.get('audio_soundtrack_mode', '') or '').strip().lower()
        req_aud_mode_06 = str(bus.get('requested_audio_soundtrack_mode', '') or '').strip().lower()
        is_explicit_speech_bgm_06 = (
            bus_aud_mode.startswith('sfx_speech_and_bgm_underlay')
            or req_aud_mode_06.startswith('sfx_speech_and_bgm_underlay')
            or bool(bus.get('bgm_underlay_mix_mode', False))
        )
        ref_aud_origin_06 = (
            str(reference_video_audio.get('ez_audio_origin', '') or '').strip().lower()
            if isinstance(reference_video_audio, dict)
            else ''
        )
        ref_aud_matches_suno_06 = False
        if (
            isinstance(reference_video_audio, dict)
            and isinstance(reference_video_audio.get('waveform'), torch.Tensor)
            and isinstance(suno_raw_06.get('waveform_32k'), torch.Tensor)
        ):
            rw_06 = reference_video_audio['waveform']
            sw_06 = suno_raw_06['waveform_32k']
            if rw_06 is sw_06 or (
                tuple(rw_06.shape) == tuple(sw_06.shape)
                and int(rw_06.numel()) >= 64
                and float((rw_06.detach().cpu().float().flatten()[:256] - sw_06.detach().cpu().float().flatten()[:256]).abs().max().item()) < 1e-05
            ):
                ref_aud_matches_suno_06 = True
        has_real_bus_sp_06 = (
            bool(bus.get('revoice_timbre_swap_active', False))
            and isinstance(bus.get('sound_pack_ref_audio'), dict)
            and isinstance(bus['sound_pack_ref_audio'].get('waveform'), torch.Tensor)
        )
        bus_suno_off_06 = bool(bus.get('bypass_suno_music', False)) or (
            bool(bus.get('suno_bypassed', False))
            and not bool(suno_cfg.get('active', False))
            and not bus_aud_mode.startswith(('bgm_with_vocals', 'instrumental_bgm', 'sfx_speech_and_bgm_underlay', 'auto'))
            and not is_explicit_speech_bgm_06
        )
        ref_is_suno12_wire_06 = (ref_aud_origin_06 == 'suno_12')
        ref_suno12_is_bgm_or_non_lipsync_06 = bool(
            ref_is_suno12_wire_06
            and (not has_real_bus_sp_06)
            and (
                bus_suno_off_06
                or is_explicit_speech_bgm_06
                or bus_aud_mode.startswith(('sfx_only', 'sfx_and_speech', 'sfx_speech_and_bgm_underlay', 'instrumental_bgm'))
                or bool(bus.get('bgm_underlay_mix_mode', False))
                or bool(suno_cfg.get('bgm_underlay_mix_mode', False))
                or bool(bus.get('pro_timeline_passthrough_ez02', False))
            )
        )
        ignore_suno_or_bgm_wire_on_ref_06 = bool(
            ref_aud_origin_06 in ('silent_fallback_16', 'ez17_bgm_underlay', 'ez17_passthrough_bgm')
            or ref_suno12_is_bgm_or_non_lipsync_06
            or (
                bool(suno_cfg.get('active', False))
                and (not has_real_bus_sp_06)
                and ref_aud_origin_06 != 'sound_pack_16'
                and (
                    ref_is_suno12_wire_06
                    or ref_aud_matches_suno_06
                    or bool(bus.get('pro_timeline_passthrough_ez02', False))
                    or is_explicit_speech_bgm_06
                    or bool(suno_cfg.get('bgm_underlay_mix_mode', False))
                )
            )
        )
        eff_direct_ref_in_06 = None if ignore_suno_or_bgm_wire_on_ref_06 else reference_video_audio
        has_direct_ref_aud = (
            isinstance(eff_direct_ref_in_06, dict)
            and isinstance(eff_direct_ref_in_06.get('waveform'), torch.Tensor)
            and float(eff_direct_ref_in_06['waveform'].detach().abs().max().item()) > 1e-04
        )
        if not suno_cfg.get('active') and not has_direct_ref_aud and not bus_suno_off_06:
            try:
                from ..EZ_ENGINES.engine_ez_12_cinematrix_suno_music_studio import resolve_or_preexecute_active_suno_packet
                resolved_suno = resolve_or_preexecute_active_suno_packet(bus, eff_duration)
                if isinstance(resolved_suno, dict) and resolved_suno.get('active'):
                    suno_cfg = dict(resolved_suno)
                    suno_cfg['suno_wired_active'] = True
                    bus['suno_music_studio'] = suno_cfg
                    bus['suno_wired_active'] = True
                    bus['suno_bypassed'] = False
                    if (
                        eff_direct_ref_in_06 is not None
                        and not bool(bus.get('revoice_timbre_swap_active', False))
                        and ref_aud_origin_06 != 'sound_pack_16'
                        and (
                            ref_aud_origin_06 in ('suno_12', 'ez17_bgm_underlay', 'ez17_passthrough_bgm')
                            or bool(bus.get('pro_timeline_passthrough_ez02', False))
                            or is_explicit_speech_bgm_06
                        )
                    ):
                        eff_direct_ref_in_06 = None
                        has_direct_ref_aud = False
            except Exception:
                pass
        if (
            not suno_cfg.get('active')
            and not bus_suno_off_06
            and (ref_is_suno12_wire_06 or ref_aud_origin_06 in ('ez17_bgm_underlay', 'ez17_passthrough_bgm'))
            and (is_explicit_speech_bgm_06 or bus_aud_mode.startswith(('instrumental_bgm', 'sfx_speech_and_bgm_underlay')) or ref_aud_origin_06 in ('ez17_bgm_underlay', 'ez17_passthrough_bgm'))
            and isinstance(reference_video_audio, dict)
            and isinstance(reference_video_audio.get('waveform'), torch.Tensor)
            and float(reference_video_audio['waveform'].detach().abs().max().item()) > 1e-04
        ):
            try:
                bgm_wire_pkt_06 = _build_reference_video_audio_packet(reference_video_audio, eff_duration, float(frame_rate or 24.0))
            except Exception:
                bgm_wire_pkt_06 = None
            if isinstance(bgm_wire_pkt_06, dict) and bgm_wire_pkt_06.get('active'):
                bgm_wire_pkt_06['is_reference_video_audio'] = False
                bgm_wire_pkt_06['explicit_ref_audio_authorized'] = False
                bgm_wire_pkt_06['wants_lipsync'] = False
                bgm_wire_pkt_06['bgm_underlay_mix_mode'] = True
                bgm_wire_pkt_06['audio_modality'] = 'INSTRUMENTAL_MUSIC'
                bgm_wire_pkt_06['instrumental_only'] = True
                bgm_wire_pkt_06['suno_wired_active'] = True
                if reference_video_audio.get('bgm_underlay_volume_db') is not None:
                    bgm_wire_pkt_06['bgm_underlay_volume_db'] = float(reference_video_audio['bgm_underlay_volume_db'])
                suno_cfg = bgm_wire_pkt_06
                bus['suno_music_studio'] = suno_cfg
                bus['suno_wired_active'] = True
                bus['suno_bypassed'] = False
                print("[EZ-06-AUDIO-GUARD] 🎵 Suno [12]-kabel via bypassad [16] klassades säkert som BGM-underlay (wants_lipsync=False) — H3 genererar ren dialog/SFX medan [08] mixar BGM!")
        eff_s5_focus_early_06 = str(bus.get('slot5_focus_mode') or omni_b.get('slot5_focus_mode') or '').strip().lower()
        s5_prompt_or_frame_06 = (
            bool(bus.get('slot5_prompt_only_zero_latent', omni_b.get('slot5_prompt_only_zero_latent', False)))
            or eff_s5_focus_early_06.startswith('vlm_action_and_event_to_prompt_only')
            or eff_s5_focus_early_06.startswith('action_only_choreography_override')
            or ('first_video_frame_only' in eff_s5_focus_early_06)
        )
        s5_vocal_focus_06 = ('facial_and_vocal' in eff_s5_focus_early_06) and (not s5_prompt_or_frame_06)
        phys_vocal_06 = str(motion_physics_mode or '').strip().lower().startswith('expressive_vocal')
        aud_requests_speech_or_vocal_06 = bus_aud_mode.startswith(('sfx_and_speech', 'sfx_speech_and_bgm_underlay', 'bgm_with_vocals'))
        allow_slot5_bus_audio_06 = (not s5_prompt_or_frame_06) and (s5_vocal_focus_06 or phys_vocal_06 or aud_requests_speech_or_vocal_06)
        if bool(suno_cfg.get('is_reference_video_audio', False)) and not (has_direct_ref_aud or allow_slot5_bus_audio_06):
            suno_cfg = {}
            bus['suno_bypassed'] = True
            bus.pop('suno_music_studio', None)
            bus.pop('suno_direct_audio', None)
        eff_ref_aud = (
            eff_direct_ref_in_06
            if has_direct_ref_aud
            else (
                (
                    bus.get('reference_video_audio')
                    if isinstance(bus.get('reference_video_audio'), dict) and isinstance(bus['reference_video_audio'].get('waveform'), torch.Tensor)
                    else omni_b.get('slot5_reference_audio')
                )
                if (allow_slot5_bus_audio_06 and not suno_cfg.get('active'))
                else None
            )
        )
        ref_is_bgm_only_packet_06 = (ref_aud_origin_06 in ('ez17_bgm_underlay', 'ez17_passthrough_bgm'))
        wants_vocal_mocap = phys_vocal_06 or (eff_ref_aud is not None and not ref_is_bgm_only_packet_06)
        early_s5_entry_06 = max(0.0, float(bus.get('slot5_timeline_entry_sec', omni_b.get('slot5_timeline_entry_sec', 0.0)) or 0.0))
        if has_direct_ref_aud or (not suno_cfg.get('active') and eff_ref_aud is not None):
            try:
                ref_aud_pkt = _build_reference_video_audio_packet(eff_ref_aud, eff_duration, float(frame_rate or 24.0), timeline_entry_sec=early_s5_entry_06)
            except TypeError:
                ref_aud_pkt = _build_reference_video_audio_packet(eff_ref_aud, eff_duration, float(frame_rate or 24.0))
            if isinstance(ref_aud_pkt, dict) and ref_aud_pkt.get('active'):
                if ref_is_bgm_only_packet_06:
                    ref_aud_pkt['is_reference_video_audio'] = False
                    ref_aud_pkt['explicit_ref_audio_authorized'] = False
                    ref_aud_pkt['wants_lipsync'] = False
                    ref_aud_pkt['bgm_underlay_mix_mode'] = True
                    if isinstance(eff_direct_ref_in_06, dict) and eff_direct_ref_in_06.get('bgm_underlay_volume_db') is not None:
                        ref_aud_pkt['bgm_underlay_volume_db'] = float(eff_direct_ref_in_06['bgm_underlay_volume_db'])
                    eff_ref_aud = None
                else:
                    ref_aud_pkt['explicit_ref_audio_authorized'] = True
                    bus['reference_video_audio'] = eff_ref_aud
                suno_cfg = ref_aud_pkt
                bus['suno_music_studio'] = suno_cfg
                bus['suno_bypassed'] = False
        bus_suno_off_06 = bool(bus.get('bypass_suno_music', False)) or (
            bool(bus.get('suno_bypassed', False))
            and not bool(suno_cfg.get('active', False))
        )
        s_mod_06 = str(suno_cfg.get('audio_modality', '')).upper()
        s_perf_low_06 = str(suno_cfg.get('performance_mode', '') or '').strip().lower()
        s_auth_ref_06 = bool(suno_cfg.get('is_reference_video_audio', False)) and bool(suno_cfg.get('explicit_ref_audio_authorized', False) or has_direct_ref_aud or allow_slot5_bus_audio_06)
        s_is_speech_or_ref_06 = (s_mod_06 == 'SPOKEN_WORD') or s_auth_ref_06
        suno_wired_active_06 = (not bus_suno_off_06) and bool(bus.get('suno_wired_active', False) or suno_cfg.get('suno_wired_active', False)) and bool(suno_cfg.get('active', False))
        has_prompt_speech_06 = bool(
            is_explicit_speech_bgm_06
            or bus_aud_mode.startswith('sfx_and_speech')
            or re.search(
                r'(?is)<d>.*?</d>|\b(?:says|speaks|whispers|asks|replies|continues|monologue|dialogue|säger|viskar|talar|frågar|fortsätter|monolog)\b|["“«„][^"”»\n]{3,200}["”»“]',
                f'{user_scene_in_06}\n{eff_pos}',
            )
        )
        bgm_underlay_06 = bool(
            (not bus_suno_off_06)
            and (not s_is_speech_or_ref_06)
            and (
                is_explicit_speech_bgm_06
                or bool(bus.get('bgm_underlay_mix_mode', False))
                or bool(suno_cfg.get('bgm_underlay_mix_mode', False))
                or (
                    bool(suno_cfg.get('active', False))
                    and has_prompt_speech_06
                    and (
                        bool(suno_cfg.get('instrumental_only', False))
                        or s_mod_06 == 'INSTRUMENTAL_MUSIC'
                        or ('cinematic_story_soundtrack' in s_perf_low_06)
                        or ('mood & pacing' in s_perf_low_06)
                        or ('rhythm_and_dance' in s_perf_low_06)
                        or (not bool(suno_cfg.get('wants_lipsync', True)))
                    )
                )
            )
        )
        suno_explicitly_off = bus_suno_off_06 or (
            (not bgm_underlay_06)
            and (
                bus_aud_mode.startswith('sfx_only')
                or bus_aud_mode.startswith('sfx_and_speech')
                or ('no_music' in bus_aud_mode)
            )
            and not suno_wired_active_06
            and not s_is_speech_or_ref_06
        )
        if suno_cfg.get('active'):
            s_inst_06 = bool(suno_cfg.get('instrumental_only', False)) or s_mod_06 == 'INSTRUMENTAL_MUSIC'
            s_allows_bgm_06 = s_inst_06 or (not bool(suno_cfg.get('wants_lipsync', True))) or suno_wired_active_06 or s_auth_ref_06 or bgm_underlay_06
            if suno_explicitly_off or (bool(suno_cfg.get('is_reference_video_audio', False)) and not s_auth_ref_06) or (bus_aud_mode.startswith('instrumental_bgm') and not s_allows_bgm_06 and not wants_vocal_mocap):
                suno_cfg = {}
                bus['suno_bypassed'] = True
                bgm_underlay_06 = False
        if suno_cfg.get('active') and bgm_underlay_06:
            suno_cfg['wants_lipsync'] = False
            suno_cfg['bgm_underlay_mix_mode'] = True
            bus['bgm_underlay_mix_mode'] = True
            bus['suno_music_studio'] = suno_cfg
            bus_aud_mode = 'sfx_and_speech'
            bus['audio_soundtrack_mode'] = bus_aud_mode
            if is_explicit_speech_bgm_06:
                bus['requested_audio_soundtrack_mode'] = 'sfx_speech_and_bgm_underlay'
            eff_pos = re.sub(r'(?is)\[Non-Diegetic Music\][\s\S]*$', '', eff_pos).strip()
            eff_pos = re.sub(r'(?is)\[SUNO\s+RHYTHMIC[^\]]*\][\s\S]*?(?=\n\[|$)', '', eff_pos).strip()
            if (not raw_vid_in) and (not raw_legacy_in):
                cfg_aud_neg_06 = str(get_negative_prompt_entry('AUDIO_AND_CAMERA_GUARDS', 'audio_sfx_and_speech') or '').strip(' ,')
                first_aud_tok_06 = cfg_aud_neg_06.split(',')[0].strip().lower() if cfg_aud_neg_06 else ''
                eff_neg_lead_chk = str(eff_neg or '').strip().lower()[:180]
                if cfg_aud_neg_06 and first_aud_tok_06 and (first_aud_tok_06 not in eff_neg_lead_chk):
                    eff_neg = f"{cfg_aud_neg_06}, {str(eff_neg or '').strip(' ,')}".strip(' ,')
                    bus['video_negative_prompt'] = eff_neg
                    bus['adaptive_negative_prompt'] = eff_neg
        elif suno_cfg.get('active'):
            if s_mod_06 == 'SPOKEN_WORD' or (s_auth_ref_06 and not bus_aud_mode.startswith('bgm_with_vocals')):
                bus_aud_mode = 'sfx_and_speech'
                bus['audio_soundtrack_mode'] = bus_aud_mode
                eff_pos = re.sub(r'(?is)\[Non-Diegetic Music\][\s\S]*$', '', eff_pos).strip()
            elif bus_aud_mode.startswith(('sfx_only', 'sfx_and_speech', 'auto')) or ('no_music' in bus_aud_mode) or not bus_aud_mode:
                bus_aud_mode = 'bgm_with_vocals' if (suno_cfg.get('wants_lipsync') or wants_vocal_mocap) else 'instrumental_bgm'
                bus['audio_soundtrack_mode'] = bus_aud_mode
        elif wants_vocal_mocap and (bus_aud_mode.startswith(('sfx_only', 'sfx_and_speech', 'sfx_speech_and_bgm_underlay', 'auto')) or ('no_music' in bus_aud_mode) or not bus_aud_mode):
            bus_aud_mode = 'sfx_and_speech' if not bus_aud_mode.startswith('bgm_with_vocals') else 'bgm_with_vocals'
            bus['audio_soundtrack_mode'] = bus_aud_mode
        if (bus_aud_mode.startswith(('sfx_only', 'sfx_and_speech', 'sfx_speech_and_bgm_underlay', 'auto')) or ('no_music' in bus_aud_mode) or not bus_aud_mode) and (not suno_cfg.get('active') or bgm_underlay_06):
            if not suno_cfg.get('active'):
                suno_cfg = {}
            if is_explicit_speech_bgm_06:
                bus_aud_mode = 'sfx_speech_and_bgm_underlay'
            eff_pos = re.sub(r'(?is)\[Non-Diegetic Music\][\s\S]*$', '', eff_pos).strip()
            eff_pos = re.sub(r'(?is)\[SUNO\s+RHYTHMIC[^\]]*\][\s\S]*?(?=\n\[|$)', '', eff_pos).strip()
            if bus_aud_mode.startswith('sfx_only') and not wants_vocal_mocap:
                eff_pos = _scrub_sfx_vocal_triggers(eff_pos, user_scene_in_06)
            if (not raw_vid_in) and (not raw_legacy_in):
                cfg_aud_key_06 = 'audio_sfx_and_speech' if (wants_vocal_mocap or bgm_underlay_06 or bus_aud_mode.startswith(('sfx_and_speech', 'sfx_speech_and_bgm_underlay'))) else 'audio_sfx_only'
                cfg_aud_neg_06 = str(get_negative_prompt_entry('AUDIO_AND_CAMERA_GUARDS', cfg_aud_key_06) or '').strip(' ,')
                first_aud_tok_06 = cfg_aud_neg_06.split(',')[0].strip().lower() if cfg_aud_neg_06 else ''
                eff_neg_lead_chk = str(eff_neg or '').strip().lower()[:180]
                if cfg_aud_neg_06 and first_aud_tok_06 and (first_aud_tok_06 not in eff_neg_lead_chk):
                    eff_neg = f"{cfg_aud_neg_06}, {str(eff_neg or '').strip(' ,')}".strip(' ,')
                    bus['video_negative_prompt'] = eff_neg
                    bus['adaptive_negative_prompt'] = eff_neg
        elif bus_aud_mode.startswith('instrumental_bgm') and not wants_vocal_mocap:
            if suno_cfg.get('active'):
                suno_cfg['wants_lipsync'] = False
            eff_pos = _scrub_sfx_vocal_triggers(eff_pos, user_scene_in_06)
        if suno_cfg.get('active'):
            if wants_vocal_mocap and not bgm_underlay_06:
                suno_cfg['wants_lipsync'] = True
            if bool(suno_cfg.get('lock_video_duration')) and float(suno_cfg.get('duration_sec', 0.0) or 0.0) > 0.0:
                eff_duration = float(suno_cfg['duration_sec'])
                resolved_master_dur = f'{int(round(eff_duration))}-second'
            elif not suno_cfg.get('is_reference_video_audio'):
                try:
                    from ..EZ_ENGINES.engine_ez_12_cinematrix_suno_music_studio import reslice_suno_packet_to_duration
                    suno_cfg = reslice_suno_packet_to_duration(suno_cfg, eff_duration)
                    if bgm_underlay_06:
                        suno_cfg['wants_lipsync'] = False
                        suno_cfg['bgm_underlay_mix_mode'] = True
                    bus['suno_music_studio'] = suno_cfg
                except Exception:
                    pass
            p_inj_06 = str(suno_cfg.get('prompt_injection') or '').strip()
            if bgm_underlay_06:
                p_inj_06 = ''
                suno_cfg['prompt_injection'] = ''
            elif not bool(suno_cfg.get('wants_lipsync', False)):
                p_inj_06 = (
                    f"[SUNO RHYTHMIC BEAT SYNC — {suno_cfg.get('bpm', 124.0)} BPM]\n"
                    f"Synchronize rhythmic body cadence, weight shifts, and choreography timing naturally to the conditioned {suno_cfg.get('bpm', 124.0)} BPM audio beat while keeping lips naturally relaxed without singing."
                )
                suno_cfg['prompt_injection'] = p_inj_06
            elif p_inj_06 and resolved_cont_06 != 'locked_stage_environment':
                p_inj_06 = (
                    f"[SUNO RHYTHMIC & VOCAL TIMING SYNC — {suno_cfg.get('audio_modality', 'VOCAL_SONG')} // {suno_cfg.get('bpm', 124.0)} BPM]\n"
                    "Synchronize on-camera vocal phrasing and natural mouth articulation to the conditioned 32kHz audio waveform while keeping lips naturally closed during silent or instrumental beats."
                )
                suno_cfg['prompt_injection'] = p_inj_06
            if p_inj_06 and 'SUNO' not in eff_pos and not bus_aud_mode.startswith('sfx_only') and not bgm_underlay_06:
                if not (bus_aud_mode.startswith('instrumental_bgm') and bool(suno_cfg.get('wants_lipsync', False))):
                    eff_pos = f"{eff_pos}\n\n{p_inj_06}".strip()
        has_dialogue_tags_06 = bool(
            not bus_aud_mode.startswith(('sfx_only', 'instrumental_bgm'))
            and re.search(
                r'(?is)<d>\s*(?:\[[^\]]+\]\s*)?[^<]{2,}?</d>|\bopen[-\s]?mouth\s+lip[-\s]?sync\s+matching\s+the\s+<d>\s+dialogue\b',
                eff_pos,
            )
        )
        is_vocal_active_06 = bool(
            ((suno_cfg.get('active') and bool(suno_cfg.get('wants_lipsync', False))) and not bgm_underlay_06)
            or wants_vocal_mocap
            or bus_aud_mode == 'bgm_with_vocals'
            or has_dialogue_tags_06
        )
        if is_vocal_active_06 and (not raw_vid_in) and (not raw_legacy_in):
            eff_neg = _deconflict_vocal_negative_prompt(eff_neg, is_vocal_active=True, inject_vocal_antifreeze=True)
            bus['video_negative_prompt'] = eff_neg
            bus['adaptive_negative_prompt'] = eff_neg
        _sb14_06 = {}
        try:
            from ..EZ_ENGINES.engine_ez_13_cinematrix_omni_reference_loader import _detect_graph_switchboard_14_bypass_flags
            _sb14_06 = _detect_graph_switchboard_14_bypass_flags()
        except Exception:
            _sb14_06 = {}
        bypass_omni_06 = bool(bus.get('bypass_omni_reference', False) or _sb14_06.get('bypass_omni_reference', False))
        bypass_refpack_06 = bool(bus.get('bypass_refpack_builder', False) or _sb14_06.get('bypass_refpack_builder', False))
        _cand_rp_06 = (
            omni_b.get('h3_refmod_spec')
            if isinstance(omni_b, dict) and isinstance(omni_b.get('h3_refmod_spec'), dict)
            else (
                bus.get('h3_refpack_spec')
                if isinstance(bus.get('h3_refpack_spec'), dict)
                else (bus.get('h3_refmod_spec') if isinstance(bus.get('h3_refmod_spec'), dict) else None)
            )
        )
        _keep_explicit_ez13_rp_06 = bool(
            (not bypass_omni_06)
            and isinstance(_cand_rp_06, dict)
            and bool(_cand_rp_06.get('explicit_ez13_refpack', False))
            and not bool(_cand_rp_06.get('auto_bridged_from_ez15', False))
            and (
                str(_cand_rp_06.get('file', 'None') or 'None').strip() not in ('', 'None')
                or str(_cand_rp_06.get('file_b', 'None') or 'None').strip() not in ('', 'None')
            )
        )
        if bypass_refpack_06:
            bus['bypass_refpack_builder'] = True
        if bypass_refpack_06 and not _keep_explicit_ez13_rp_06:
            bus.pop('h3_refpack_spec', None)
            bus.pop('h3_refmod_spec', None)
            if isinstance(omni_b, dict) and omni_b:
                omni_b = dict(omni_b)
                omni_b['h3_refpack_spec'] = None
                omni_b['h3_refmod_spec'] = None
                omni_b['t2i_free_refpack_mode'] = False
                if bool(omni_b.get('slot1_from_refpack', False)):
                    omni_b['master_composite_image'] = None
                    omni_b['raw_slot1_fullres'] = None
                    omni_b['clean_slot1_image'] = None
                    omni_b['slot1_character_ref_image'] = None
                    omni_b['has_slot1_image'] = False
                    omni_b['slot1_from_refpack'] = False
                if bool(omni_b.get('slot2_from_refpack', False)):
                    omni_b['slot2_person_image'] = None
                    omni_b['slot2_raw_fullres_image'] = None
                    omni_b['slot2_face_crop'] = None
                    omni_b['slot2_from_refpack'] = False
                    bus['ref_image_2_person'] = None
                    bus['has_ref_image_2'] = False
                if bool(omni_b.get('slot3_from_refpack', False)):
                    omni_b['slot3_clothing_image'] = None
                    omni_b['slot3_raw_image'] = None
                    omni_b['slot3_from_refpack'] = False
                    bus['ref_image_3_clothing'] = None
                    bus['has_ref_image_3'] = False
                if bool(omni_b.get('slot4_from_refpack', False)):
                    omni_b['slot4_background_image'] = None
                    omni_b['slot4_from_refpack'] = False
                    bus['ref_image_4_background'] = None
                    bus['has_ref_image_4'] = False
                bus['omni_reference_bundle'] = omni_b
        def _valid_ref_img(t_cand):
            return t_cand if isinstance(t_cand, torch.Tensor) and t_cand.ndim == 4 and float(t_cand.detach().abs().max().item()) > 1e-04 else None
        prod_upper = str(production_mode or 'I2VA').strip().upper()
        use_bus_extra_refs = prod_upper.startswith('REF2VA')
        direct_kf_06 = _valid_ref_img(keyframe_image) if _valid_ref_img(keyframe_image) is not None else _valid_ref_img(bus.get('keyframe_image'))
        if direct_kf_06 is not None:
            eff_kf = direct_kf_06
        elif is_explicit_01_t2i_06:
            eff_kf = None
        else:
            omni_kf_cand = None
            if omni_b.get('active') and omni_b.get('has_image_slots', True) and not omni_b.get('suppressed_by_01_t2i', False):
                omni_kf_cand = _valid_ref_img(omni_b.get('master_composite_image')) if _valid_ref_img(omni_b.get('master_composite_image')) is not None else _valid_ref_img(omni_b.get('raw_slot1_fullres'))
            eff_kf = _valid_ref_img(bus.get('ingest_image')) if _valid_ref_img(bus.get('ingest_image')) is not None else omni_kf_cand
        if is_explicit_01_t2i_06:
            eff_ref2 = _valid_ref_img(ref_image_2_person)
            eff_ref3 = _valid_ref_img(ref_image_3_clothing)
            eff_ref4 = _valid_ref_img(ref_image_4_background)
        else:
            bus_or_omni_r2 = _valid_ref_img(bus.get('ref_image_2_person')) if _valid_ref_img(bus.get('ref_image_2_person')) is not None else _valid_ref_img(omni_b.get('slot2_person_image'))
            bus_or_omni_r3 = _valid_ref_img(bus.get('ref_image_3_clothing')) if _valid_ref_img(bus.get('ref_image_3_clothing')) is not None else _valid_ref_img(omni_b.get('slot3_clothing_image'))
            bus_or_omni_r4 = _valid_ref_img(bus.get('ref_image_4_background')) if _valid_ref_img(bus.get('ref_image_4_background')) is not None else _valid_ref_img(omni_b.get('slot4_background_image'))
            eff_ref2 = _valid_ref_img(ref_image_2_person) if _valid_ref_img(ref_image_2_person) is not None else (bus_or_omni_r2 if (use_bus_extra_refs or eff_kf is None) else None)
            eff_ref3 = _valid_ref_img(ref_image_3_clothing) if _valid_ref_img(ref_image_3_clothing) is not None else (bus_or_omni_r3 if (use_bus_extra_refs or eff_kf is None) else None)
            eff_ref4 = _valid_ref_img(ref_image_4_background) if _valid_ref_img(ref_image_4_background) is not None else (bus_or_omni_r4 if (use_bus_extra_refs or eff_kf is None) else None)
        raw_w = float(video_width or 1152)
        raw_h = float(video_height or 640)
        if eff_kf is not None and int(eff_kf.shape[1]) >= 64 and int(eff_kf.shape[2]) >= 64:
            kf_ar = float(eff_kf.shape[2]) / float(max(1, int(eff_kf.shape[1])))
            req_ar = raw_w / max(1.0, raw_h)
            is_default_res = (int(round(raw_w)) in (768, 832, 1152) and int(round(raw_h)) in (512, 576, 640))
            if is_default_res or abs(req_ar - kf_ar) > 0.08:
                base_area = 1152.0 * 640.0 if (int(round(raw_w)) == 768 and int(round(raw_h)) == 512) else max(768.0 * 512.0, raw_w * raw_h)
                target_area = min(1152.0 * 640.0, max(768.0 * 512.0, base_area))
                raw_h = math.sqrt(target_area / max(0.25, min(4.0, kf_ar)))
                raw_w = raw_h * kf_ar
        if raw_w * raw_h > 1216 * 672:
            scale_cap = math.sqrt((1152.0 * 640.0) / max(1.0, raw_w * raw_h))
            raw_w = raw_w * scale_cap
            raw_h = raw_h * scale_cap
        aligned_w = max(64, int(round(raw_w / 32.0) * 32))
        aligned_h = max(64, int(round(raw_h / 32.0) * 32))
        v_cls = str(getattr(getattr(video_vae, 'first_stage_model', video_vae), '__class__', type(video_vae)).__name__).lower()
        a_cls = str(getattr(getattr(audio_vae, 'first_stage_model', audio_vae), '__class__', type(audio_vae)).__name__).lower() if audio_vae is not None else ''
        if 'audio' in v_cls:
            if audio_vae is not None and 'audio' not in a_cls:
                (video_vae, audio_vae) = (audio_vae, video_vae)
            elif bus.get('video_vae_obj') is not None:
                if audio_vae is None:
                    audio_vae = video_vae
                video_vae = bus['video_vae_obj']
        if audio_vae is None and bus.get('audio_vae_obj') is not None:
            audio_vae = bus['audio_vae_obj']
        has_direct_ref_vid = isinstance(reference_motion_video, torch.Tensor) and reference_motion_video.ndim == 4 and int(reference_motion_video.shape[0]) >= 2
        allow_bus_ref_vid = (prod_upper == 'FL2VA') or bool(bus.get('has_reference_motion_video', False)) or isinstance(omni_b.get('slot5_reference_video'), torch.Tensor)
        eff_ref_vid = (
            reference_motion_video
            if has_direct_ref_vid
            else (
                (
                    bus.get('reference_motion_video')
                    if isinstance(bus.get('reference_motion_video'), torch.Tensor) and int(bus['reference_motion_video'].shape[0]) >= 2
                    else omni_b.get('slot5_reference_video')
                )
                if allow_bus_ref_vid
                else None
            )
        )
        s5_vpath = str(bus.get('slot5_video_path') or omni_b.get('slot5_video_path') or '').strip()
        s5_follow_master = bool(bus.get('slot5_follow_master_duration', omni_b.get('slot5_follow_master_duration', True)))
        s5_loaded_dur = float(bus.get('slot5_loaded_duration_sec', omni_b.get('slot5_duration_seconds', 0.0)) or 0.0)
        s5_actual_dur = max(0.0, float(bus.get('slot5_actual_duration_sec', omni_b.get('slot5_actual_duration_sec', 0.0)) or 0.0))
        s5_clip_exhausted = bool(bus.get('slot5_clip_exhausted', omni_b.get('slot5_clip_exhausted', False)))
        eff_s5_focus_mode = str(bus.get('slot5_focus_mode') or omni_b.get('slot5_focus_mode') or '')
        eff_s5_entry_sec = max(0.0, float(bus.get('slot5_timeline_entry_sec', omni_b.get('slot5_timeline_entry_sec', 0.0)) or 0.0))
        s5_prompt_only_zero_lat = bool(bus.get('slot5_prompt_only_zero_latent', omni_b.get('slot5_prompt_only_zero_latent', False))) or str(eff_s5_focus_mode or '').strip().lower().startswith('vlm_action_and_event_to_prompt_only')
        s5_action_only_zero_lat = bool(bus.get('slot5_action_only_override', omni_b.get('slot5_action_only_override', False))) or str(eff_s5_focus_mode or '').strip().lower().startswith('action_only_choreography_override')
        s5_strict_action_zero_lat = bool(s5_prompt_only_zero_lat or s5_action_only_zero_lat)
        s5_state_flags_bus = list(bus.get('slot5_window_state_shift_flags') or [])
        s5_cross_geom_bus = dict(
            bus.get('slot5_cross_slot_geometry')
            or ((omni_b.get('slot5_kinematic_telemetry') or {}).get('cross_slot_geometry') if isinstance(omni_b.get('slot5_kinematic_telemetry'), dict) else {})
            or {}
        )
        target_s5_slice_dur = max(1.0, float(eff_duration) - eff_s5_entry_sec) if eff_s5_entry_sec > 0.0 else float(eff_duration)
        already_at_clip_eof = bool(s5_clip_exhausted and s5_actual_dur > 0.15 and target_s5_slice_dur >= s5_actual_dur - 0.1)
        if s5_strict_action_zero_lat:
            if eff_ref_vid is not None:
                print(f"[EZ-06-SLOT5-ZERO-LATENT] 🛡️ Strict Action/Prompt-Only aktivt ({eff_s5_focus_mode or 'Action_Only'}) -> nollar 3DVAE referensvideo-latent (0% bakgrunds- eller utseendeläckage från Slot #5; Slot #4-bakgrund & nyckelbild bevaras 100%).")
            eff_ref_vid = None
        elif not has_direct_ref_vid and allow_bus_ref_vid and s5_follow_master and s5_vpath and (not already_at_clip_eof) and abs(s5_loaded_dur - target_s5_slice_dur) > 0.5:
            try:
                from ..EZ_ENGINES.engine_ez_13_cinematrix_omni_reference_loader import load_video_frames_from_slot, get_last_slot5_decoded_meta
                s5_off = float(bus.get('slot5_start_offset_sec', omni_b.get('slot5_start_offset_sec', 0.0)) or 0.0)
                re_v, _ = load_video_frames_from_slot(s5_vpath, max_frames=0, target_w=768, target_h=768, start_offset_sec=s5_off, target_duration_sec=target_s5_slice_dur)
                if isinstance(re_v, torch.Tensor) and re_v.ndim == 4 and int(re_v.shape[0]) >= 2:
                    eff_ref_vid = re_v
                    bus['reference_motion_video'] = re_v
                    bus['slot5_loaded_duration_sec'] = float(target_s5_slice_dur)
                    s5_dec_meta = get_last_slot5_decoded_meta()
                    re_actual = float(s5_dec_meta.get('actual_duration_sec', 0.0) or 0.0)
                    if re_actual > 0.15:
                        s5_actual_dur = re_actual
                        s5_clip_exhausted = bool(s5_dec_meta.get('clip_exhausted', s5_clip_exhausted))
                        bus['slot5_actual_duration_sec'] = float(s5_actual_dur)
                        bus['slot5_clip_exhausted'] = bool(s5_clip_exhausted)
                        bus['slot5_timeline_exit_sec'] = float(eff_s5_entry_sec + s5_actual_dur)
            except Exception:
                pass
        eff_motion_str = float(motion_transfer_strength)
        if math.isclose(eff_motion_str, 0.65) and 'slot5_motion_strength' in bus:
            eff_motion_str = float(bus['slot5_motion_strength'])
        s5_allows_turn_bus = (
            bool(bus.get('allows_turn_or_rear_view', False))
            or bool(s5_cross_geom_bus.get('allows_turn_or_rear_view', False))
            or any(
                bool(re.search(r'(?i)\b(?:180|turns?\s+around|turning\s+around|back\s+(?:turned|to\s+(?:the\s+)?camera)|rear[-\s]?view|from\s+behind|facing\s+away)\b', str(ev.get('event_text', '') if isinstance(ev, dict) else ev)))
                for ev in (bus.get('slot5_window_events') or [])
            )
        )
        eff_horizon_mode = str(temporal_window_horizon or TEMPORAL_WINDOW_HORIZON_MODES[0]).strip()
        h3_refmod_spec_06 = None if bypass_refpack_06 else (
            bus.get('h3_refpack_spec')
            if isinstance(bus.get('h3_refpack_spec'), dict)
            else (bus.get('h3_refmod_spec') if isinstance(bus.get('h3_refmod_spec'), dict) else None)
        )
        (active_m, pos_c, neg_c, lat_d, fps_out) = build_temporal_director_conditioning_and_latent(video_model_fl2va=video_model_fl2va, video_model_ref2va=video_model_ref2va, video_clip=video_clip, video_vae=video_vae, production_mode=production_mode, timeline_prompt=eff_pos, negative_prompt=eff_neg, video_width=aligned_w, video_height=aligned_h, duration_seconds=eff_duration, frame_rate=frame_rate, overlap_frames=overlap_frames, keyframe_image=eff_kf, audio_vae=audio_vae, tier_profile=tier_prof, ref_image_2_person=eff_ref2, ref_image_3_clothing=eff_ref3, ref_image_4_background=eff_ref4, motion_physics_mode=motion_physics_mode, motion_transfer_strength=eff_motion_str, reference_motion_video=eff_ref_vid, reference_video_audio=eff_ref_aud, style_target=style_low, is_nsfw=is_nsfw, allow_camera_movement=allow_cam_move, subject_stance_posture=eff_stance, body_choreography_preset=eff_choreo, camera_trajectory_arc=eff_arc, rating_tier=rating_tier, temporal_window_horizon=eff_horizon_mode, slot5_focus_mode=eff_s5_focus_mode, user_scene_input=user_scene_in_06, scene_continuity_mode=eff_cont_mode, slot5_timeline_entry_sec=eff_s5_entry_sec, slot5_window_state_shift_flags=s5_state_flags_bus, slot5_cross_slot_geometry=s5_cross_geom_bus, slot5_allows_turn_or_rear=s5_allows_turn_bus, slot5_actual_duration_sec=s5_actual_dur, h3_refmod_spec=h3_refmod_spec_06, h3_phase_lock_cycles=h3_phase_lock_cycles, h3_soft_ramp_tokens=h3_soft_ramp_tokens, cinematrix_bus=bus)
        eff_neg = str((lat_d.get('ez_continuation_ctx') or {}).get('negative_prompt') or eff_neg).strip()
        bus['video_negative_prompt'] = eff_neg
        bus['adaptive_negative_prompt'] = eff_neg
        bus['raw_motion_physics_mode'] = str(motion_physics_mode or '')
        bus['is_non_human_subject'] = bool(lat_d.get('is_non_human_subject', bus.get('is_non_human_subject', False)))
        if hasattr(comfy.model_management, 'unload_all_models'):
            comfy.model_management.unload_all_models()
        if hasattr(comfy.model_management, 'soft_empty_cache'):
            comfy.model_management.soft_empty_cache()
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        sat_str_06 = float(bus.get('color_saturation_strength', 0.80) or 0.80)
        vm_meta_06 = {}
        for m_cand in (video_model_fl2va, video_model_ref2va, video_vae, audio_vae, active_m):
            cand_d = getattr(m_cand, '_ez_video_model_meta', None) if m_cand is not None else None
            if isinstance(cand_d, dict) and cand_d:
                vm_meta_06 = dict(cand_d)
                break
        if not vm_meta_06:
            try:
                from .adapter_ez_05_cinematrix_video_lora_stack import EzCinematrixVideoLoaderAdapter
                if isinstance(getattr(EzCinematrixVideoLoaderAdapter, '_last_video_model_meta', None), dict):
                    vm_meta_06 = dict(EzCinematrixVideoLoaderAdapter._last_video_model_meta)
            except Exception:
                pass
        for vk in ('video_model', 'active_video_unet', 'video_unet_fl2va', 'video_unet_ref2va', 'video_clip_name', 'video_clip_type', 'video_vae_name', 'audio_vae_name', 'active_video_loras', 'video_turbo_lora', 'turbo_video_strength', 'turbo_audio_strength', 'shift_video', 'shift_audio'):
            if bus.get(vk) and not vm_meta_06.get(vk):
                vm_meta_06[vk] = bus[vk]
        eff_prod_06 = str(lat_d.get('production_mode') or production_mode)
        is_ref2va_mode = eff_prod_06.upper().startswith('REF2VA') and (video_model_ref2va is not None)
        chosen_v_unet = str(vm_meta_06.get('video_unet_ref2va') if is_ref2va_mode and str(vm_meta_06.get('video_unet_ref2va', 'None')) not in ('', 'None') else (vm_meta_06.get('video_unet_fl2va') or vm_meta_06.get('active_video_unet') or ''))
        if chosen_v_unet:
            vm_meta_06['active_video_unet'] = chosen_v_unet
            vm_meta_06['video_model'] = chosen_v_unet
        if active_m is not None and vm_meta_06:
            try:
                setattr(active_m, '_ez_video_model_meta', dict(vm_meta_06))
            except Exception:
                pass
        eff_suno_wired_06 = bool(suno_cfg.get('active')) and bool(suno_wired_active_06 or suno_cfg.get('suno_wired_active', False))
        bus.update({**vm_meta_06, 'production_mode': eff_prod_06, 'requested_production_mode': str(production_mode), 'video_width': int(aligned_w), 'video_height': int(aligned_h), 'master_duration': resolved_master_dur, 'duration_seconds': eff_duration, 'frame_rate': fps_out, 'overlap_frames': int(lat_d.get('overlap_frames', overlap_frames)), 'h3_phase_lock_cycles': str(h3_phase_lock_cycles or H3_PHASE_LOCK_CYCLE_MODES[0]), 'h3_total_cycles': int(lat_d.get('h3_total_cycles', 0)), 'h3_soft_ramp_tokens': int(lat_d.get('h3_soft_ramp_tokens', 0)), 'h3_overlap_tokens': int(lat_d.get('h3_overlap_tokens', 2)), 'h3_overlap_frames': int(lat_d.get('h3_overlap_frames', 5)), 'video_vae_obj': video_vae, 'audio_vae_obj': audio_vae, 'audio_soundtrack_mode': bus_aud_mode or 'sfx_only', 'suno_bypassed': not bool(suno_cfg.get('active')), 'suno_wired_active': eff_suno_wired_06, 'motion_physics_mode': lat_d.get('motion_physics_mode', 'natural_organic'), 'motion_transfer_strength': float(lat_d.get('motion_transfer_strength', eff_motion_str)), 'allow_camera_movement': bool(lat_d.get('allow_camera_movement', allow_cam_move)), 'subject_stance_posture': eff_stance, 'body_choreography_preset': eff_choreo, 'camera_trajectory_arc': eff_arc, 'scene_continuity_mode': eff_cont_mode, 'resolved_scene_continuity_mode': str(lat_d.get('resolved_scene_continuity_mode', resolved_cont_06)), 'editorial_scenecut_indices': list(lat_d.get('editorial_scenecut_indices', [])), 'temporal_window_horizon': eff_horizon_mode, 'window_horizon_seconds': float(lat_d.get('window_horizon_seconds', 5.0)), 'pro_focus_seam_active': bool(lat_d.get('pro_focus_seam_active', True)), 'is_multi_subject_crowd': bool(is_crowd_scene), 'color_saturation_strength': sat_str_06})
        lat_d['video_vae_obj'] = video_vae
        lat_d['audio_vae_obj'] = audio_vae
        lat_d['audio_soundtrack_mode'] = bus_aud_mode or 'sfx_only'
        lat_d['suno_bypassed'] = not bool(suno_cfg.get('active'))
        lat_d['suno_wired_active'] = eff_suno_wired_06
        lat_d['allow_camera_movement'] = bool(lat_d.get('allow_camera_movement', allow_cam_move))
        lat_d['subject_stance_posture'] = eff_stance
        lat_d['body_choreography_preset'] = eff_choreo
        lat_d['camera_trajectory_arc'] = eff_arc
        lat_d['scene_continuity_mode'] = eff_cont_mode
        lat_d['resolved_scene_continuity_mode'] = str(lat_d.get('resolved_scene_continuity_mode', resolved_cont_06))
        lat_d['temporal_window_horizon'] = eff_horizon_mode
        lat_d['is_multi_subject_crowd'] = bool(is_crowd_scene)
        lat_d['color_saturation_strength'] = sat_str_06
        if suno_cfg.get('active'):
            lat_d['suno_music_studio'] = suno_cfg
            lat_d['bgm_underlay_mix_mode'] = bool(bgm_underlay_06 or suno_cfg.get('bgm_underlay_mix_mode', False))
            bus['bgm_underlay_mix_mode'] = bool(bgm_underlay_06 or suno_cfg.get('bgm_underlay_mix_mode', False))
            if isinstance(lat_d.get('ez_continuation_ctx'), dict):
                lat_d['ez_continuation_ctx']['suno_music_studio'] = suno_cfg
                lat_d['ez_continuation_ctx']['suno_wired_active'] = eff_suno_wired_06
                lat_d['ez_continuation_ctx']['bgm_underlay_mix_mode'] = bool(bgm_underlay_06 or suno_cfg.get('bgm_underlay_mix_mode', False))
            if eff_ref_aud is not None:
                lat_d['suno_direct_audio'] = eff_ref_aud
                bus['suno_direct_audio'] = eff_ref_aud
            else:
                lat_d.pop('suno_direct_audio', None)
                bus.pop('suno_direct_audio', None)
        else:
            lat_d.pop('suno_music_studio', None)
            lat_d.pop('suno_direct_audio', None)
            lat_d.pop('bgm_underlay_mix_mode', None)
            bus.pop('suno_music_studio', None)
            if not is_explicit_speech_bgm_06:
                bus.pop('bgm_underlay_mix_mode', None)
        lat_d['seed_bus'] = {'canvas_seed': bus.get('canvas_seed', bus.get('master_seed', 0)), 'qwenvl_seed': bus.get('qwenvl_seed', 0), 'image_sampler_seed': bus.get('image_sampler_seed', 0), 'seed_sync_mode': bus.get('seed_sync_mode', ''), 'sync_all_seeds': bool(bus.get('sync_all_seeds', False))}
        kf_saved = dict(bus.get('krea2_saved_metadata', {})) if isinstance(bus.get('krea2_saved_metadata'), dict) else {}
        if kf_saved and vm_meta_06:
            kf_saved.update(vm_meta_06)
            bus['krea2_saved_metadata'] = kf_saved
        lat_d['ez_vault_metadata'] = {
            **vm_meta_06,
            'active_image_unet': str(bus.get('active_image_unet') or kf_saved.get('active_image_unet') or ''),
            'active_style_loras': bus.get('active_style_loras') if bus.get('active_style_loras') else kf_saved.get('active_style_loras', []),
            'krea2_image_prompt': str(bus.get('krea2_image_prompt', '') or ''),
            'h3_video_timeline_prompt': eff_pos,
            'image_negative_prompt': str(bus.get('image_negative_prompt') or kf_saved.get('image_negative_prompt') or ''),
            'video_negative_prompt': eff_neg,
            'adaptive_negative_prompt': eff_neg,
            'style_target': style_low,
            'subject_1_age': str(bus.get('subject_1_age', '') or ''),
            'camera_zoom': str(bus.get('camera_zoom', '') or ''),
            'lighting_ambient': str(bus.get('lighting_ambient', '') or ''),
            'camera_movement': str(bus.get('camera_movement', '') or ''),
            'master_duration': str(bus.get('master_duration', '') or ''),
            'production_mode': str(eff_prod_06),
            'requested_production_mode': str(production_mode),
            'motion_physics_mode': str(motion_physics_mode),
            'keyframe_filename': str(bus.get('keyframe_filename', '') or ''),
            'krea2_saved_metadata': kf_saved,
        }
        return (active_m, pos_c, neg_c, lat_d, fps_out, bus)
