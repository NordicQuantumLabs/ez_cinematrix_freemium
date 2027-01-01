# -*- coding: utf-8 -*-
from ..EZ_ENGINES.engine_ez_02_cinematrix_qwenvl_timeline import _verify_cinematrix_license_active, _resolve_dropdown_custom_or_random, _resolve_dynamic_prompt_wildcards, discover_dynamic_vlm_models, _tensor_to_pil_and_b64, _resolve_local_vlm_path, _run_local_transformers_vlm, release_local_vlm_hot_cache, _parse_subject_age_years, _build_age_authority_profile, _apply_age_override_to_text, _normalize_qwenvl_two_block_output, sanitize_modern_dit_negative_prompt, execute_qwenvl_story_compiler, _resolve_audio_soundtrack_mode, _resolve_content_rating_tier, _is_intentional_camera_movement_requested, _resolve_3axis_director_directives, _analyze_scene_cast_and_extras, resolve_scene_continuity_mode, MASTER_DURATION_PRESETS, STYLE_TARGET_PRESETS, CAMERA_ZOOM_PRESETS, LIGHTING_AMBIENT_PRESETS, SUBJECT_AGE_PRESETS, AGE_DIFFERENCE_PRESETS, CAMERA_MOVEMENT_PRESETS, AUDIO_SOUNDTRACK_MODE_PRESETS, CONTENT_RATING_MODE_PRESETS, SUBJECT_STANCE_POSTURE_PRESETS, BODY_CHOREOGRAPHY_PRESETS, CAMERA_TRAJECTORY_ARC_PRESETS, BACKGROUND_EXTRAS_CROWD_PRESETS, SCENE_CONTINUITY_MODES
from ..EZ_ENGINES.engine_ez_multi_prompt_sequencer import parse_multi_prompt_queue, build_scene_seed

import base64
import gc
import hashlib
import hmac
import json
import os
import random
import re
import struct
import time
import urllib.request
import zlib
from datetime import datetime
from pathlib import Path
import torch
import folder_paths
import comfy.model_management

_ACTIVE_QWENVL_SCENE_STATE: dict = {}

class EzCinematrixQwenVLAdapter:
    """Adapter managing Qwen3-VL prompt splitting, dropdown/random/custom resolution, dynamic cast/extras, and VRAM reclamation."""

    @staticmethod
    def run_compiler(user_input: str, vlm_model_name: str, master_duration: str, style_target: str, subject_1_age: str, age_difference: str, camera_movement: str, lm_studio_endpoint: str, vram_cleanup_after: bool, camera_zoom: str='medium-shot', lighting_ambient: str='auto', custom_subject_1_age: str='', custom_age_difference: str='', custom_camera_movement: str='', custom_style_or_lighting: str='', custom_duration_seconds: float=0.0, compiler_seed: int=42, seed_mode: str='auto_from_bus_or_local', content_rating_mode: str=CONTENT_RATING_MODE_PRESETS[0], audio_soundtrack_mode: str=AUDIO_SOUNDTRACK_MODE_PRESETS[0], subject_stance_posture: str=SUBJECT_STANCE_POSTURE_PRESETS[0], body_choreography_preset: str=BODY_CHOREOGRAPHY_PRESETS[0], camera_trajectory_arc: str=CAMERA_TRAJECTORY_ARC_PRESETS[0], background_extras_crowd: str=BACKGROUND_EXTRAS_CROWD_PRESETS[0], reference_image=None, cinematrix_bus=None, custom_negative_prompt: str='', scene_continuity_mode: str=SCENE_CONTINUITY_MODES[0], custom_image_negative_prompt: str='', custom_video_negative_prompt: str='', multi_prompt_queue_json: str=''):
        bus = dict(cinematrix_bus) if isinstance(cinematrix_bus, dict) else {}
        master_seed = int(bus.get('canvas_seed', bus.get('master_seed', compiler_seed)))
        sync_all = bool(bus.get('sync_all_seeds', False)) or str(bus.get('seed_sync_mode', '')).lower().startswith('sync_all')
        mode_low = str(seed_mode or 'auto_from_bus_or_local').lower()
        if 'sync_with_master' in mode_low:
            eff_seed = master_seed
        elif 'use_local' in mode_low:
            eff_seed = int(compiler_seed)
        else:
            eff_seed = master_seed if sync_all or int(compiler_seed) == 0 else int(compiler_seed)
        _sb14_early_02 = {}
        try:
            from ..EZ_ENGINES.engine_ez_13_cinematrix_omni_reference_loader import _detect_graph_switchboard_14_bypass_flags
            _sb14_early_02 = _detect_graph_switchboard_14_bypass_flags()
        except Exception:
            _sb14_early_02 = {}
        is_sb14_image_only_02 = bool(
            bus.get('image_only_krea2_studio', False)
            or bus.get('bypass_minimax_video', False)
            or _sb14_early_02.get('image_only_krea2_studio', False)
            or _sb14_early_02.get('bypass_minimax_video', False)
        )
        raw_user_template_02 = str(user_input or '').strip()
        eff_mp_queue_json_02 = str(multi_prompt_queue_json or '')
        if eff_mp_queue_json_02.strip().startswith('{'):
            try:
                _parsed_ctrl_02 = json.loads(eff_mp_queue_json_02)
                if isinstance(_parsed_ctrl_02, dict) and isinstance(_parsed_ctrl_02.get('ez_sequencer_scene_ctx'), dict):
                    _seq_ctx_02 = dict(_parsed_ctrl_02['ez_sequencer_scene_ctx'])
                    bus['ez_sequencer_scene_ctx'] = _seq_ctx_02
                    if bool(_seq_ctx_02.get('post_stitch_bgm_expected', False)):
                        bus['post_stitch_bgm_expected'] = True
                    if 'hero_char_refpack_all_windows' in _seq_ctx_02:
                        bus['hero_char_refpack_all_windows'] = bool(_seq_ctx_02.get('hero_char_refpack_all_windows', False))
                    if 'story_timeline_lock' in _seq_ctx_02:
                        bus['story_timeline_lock'] = bool(_seq_ctx_02.get('story_timeline_lock', True))
                    if not _parsed_ctrl_02.get('scenes'):
                        eff_mp_queue_json_02 = ''
            except Exception:
                pass
        if not bool(bus.get('_in_mp_compile_02', False)):
            dur_m_02 = re.search(r'(\d+(?:\.\d+)?)', str(master_duration or '10'))
            def_dur_02 = float(custom_duration_seconds) if (str(master_duration).strip().lower() == 'custom' and float(custom_duration_seconds or 0.0) > 0.0) else (float(dur_m_02.group(1)) if dur_m_02 else 10.0)
            mp_q_02 = parse_multi_prompt_queue(
                raw_queue_json=eff_mp_queue_json_02,
                fallback_text=raw_user_template_02,
                default_duration_sec=def_dur_02,
                default_mode='image_batch',
            )
            req_vlm_mode_02 = str(mp_q_02.get('vlm_compile_mode') or 'auto').strip().lower()
            bus['_mp_vlm_compile_mode'] = req_vlm_mode_02
            if mp_q_02.get('active') and len(mp_q_02.get('enabled_scenes') or []) >= 2:
                is_img_batch_02 = (
                    str(mp_q_02.get('mode', 'image_batch')) == 'image_batch'
                    or is_sb14_image_only_02
                    or bool(mp_q_02.get('from_inline_delimiters', False))
                )
                if is_img_batch_02:
                    enabled_list_02 = mp_q_02['enabled_scenes']
                    if req_vlm_mode_02 == 'direct_bypass':
                        eff_batch_vlm_mode = 'direct_bypass'
                    elif req_vlm_mode_02 == 'full_timeline':
                        eff_batch_vlm_mode = 'full_timeline'
                    else:
                        eff_batch_vlm_mode = 'compact_image_only'
                    mode_banner = (
                        'Direct Bypass (0s VLM)'
                        if eff_batch_vlm_mode == 'direct_bypass' else
                        ('Compact Image-Only VLM (~220 tokens + Hot VRAM Cache)' if eff_batch_vlm_mode == 'compact_image_only' else 'Full Timeline VLM (Hot VRAM Cache)')
                    )
                    print(f"[EZ-02-MULTI-PROMPT] 📋 Kompilerar {len(enabled_list_02)} sekventiella prompter i batch-kö [{mode_banner}]...")
                    compiled_items_02 = []
                    first_res_02 = None
                    try:
                        for sc_pos, sc_card in enumerate(enabled_list_02, start=1):
                            sc_seed = build_scene_seed(eff_seed, sc_pos, mp_q_02.get('global_seed_step', 'increment'), int(sc_card.get('seed_offset', 0) or 0))
                            sc_bus_in = dict(bus)
                            sc_bus_in['_in_mp_compile_02'] = True
                            sc_is_last = (sc_pos == len(enabled_list_02))
                            sc_bus_in['_mp_keep_vlm_hot'] = (not sc_is_last) and (eff_batch_vlm_mode != 'direct_bypass')
                            sc_bus_in['_mp_vlm_compile_mode'] = eff_batch_vlm_mode
                            sc_img_neg = str(sc_card.get('negative_override') or '').strip() or custom_image_negative_prompt
                            (sc_b1, sc_b2, sc_neg, sc_bus_out) = EzCinematrixQwenVLAdapter.run_compiler(
                                user_input=str(sc_card.get('prompt') or ''),
                                vlm_model_name=vlm_model_name,
                                master_duration=master_duration,
                                style_target=style_target,
                                subject_1_age=subject_1_age,
                                age_difference=age_difference,
                                camera_movement=camera_movement,
                                lm_studio_endpoint=lm_studio_endpoint,
                                vram_cleanup_after=(vram_cleanup_after if sc_is_last else False),
                                camera_zoom=camera_zoom,
                                lighting_ambient=lighting_ambient,
                                custom_subject_1_age=custom_subject_1_age,
                                custom_age_difference=custom_age_difference,
                                custom_camera_movement=custom_camera_movement,
                                custom_style_or_lighting=custom_style_or_lighting,
                                custom_duration_seconds=custom_duration_seconds,
                                compiler_seed=sc_seed,
                                seed_mode='use_local_compiler_seed',
                                content_rating_mode=content_rating_mode,
                                audio_soundtrack_mode=audio_soundtrack_mode,
                                subject_stance_posture=subject_stance_posture,
                                body_choreography_preset=body_choreography_preset,
                                camera_trajectory_arc=camera_trajectory_arc,
                                background_extras_crowd=background_extras_crowd,
                                reference_image=reference_image,
                                cinematrix_bus=sc_bus_in,
                                custom_negative_prompt=custom_negative_prompt,
                                scene_continuity_mode=scene_continuity_mode,
                                custom_image_negative_prompt=sc_img_neg,
                                custom_video_negative_prompt=custom_video_negative_prompt,
                                multi_prompt_queue_json='',
                            )
                            compiled_items_02.append({
                                'id': str(sc_card.get('id') or f'scene_{sc_pos:02d}'),
                                'index': sc_pos,
                                'prompt': str(sc_card.get('prompt') or ''),
                                'b1': str(sc_b1),
                                'b2': str(sc_b2),
                                'img_neg': str(sc_bus_out.get('image_negative_prompt', sc_neg) if isinstance(sc_bus_out, dict) else sc_neg),
                                'vid_neg': str(sc_bus_out.get('video_negative_prompt', sc_neg) if isinstance(sc_bus_out, dict) else sc_neg),
                                'refpack_file': str(sc_card.get('refpack_file') or 'Follow [13]'),
                                'refpack_role_filter': str(sc_card.get('refpack_role_filter') or 'ALL'),
                                'continuity_mode': str(sc_card.get('continuity_mode') or 'standalone'),
                                'duration_sec': float(sc_card.get('duration_sec') or def_dur_02),
                                'seed_offset': int(sc_card.get('seed_offset') or 0),
                                'seed': int(sc_seed),
                            })
                            if first_res_02 is None:
                                first_res_02 = (sc_b1, sc_b2, sc_neg, sc_bus_out)
                    finally:
                        if vram_cleanup_after:
                            release_local_vlm_hot_cache(verbose=False)
                    if first_res_02 is not None:
                        (fb1, fb2, fneg, fbus) = first_res_02
                        fbus = dict(fbus) if isinstance(fbus, dict) else {}
                        fbus.pop('_in_mp_compile_02', None)
                        fbus.pop('_mp_keep_vlm_hot', None)
                        mp_q_02['compiled_items'] = compiled_items_02
                        fbus['multi_prompt_queue'] = mp_q_02
                        fbus['sequencer_project_id'] = str(mp_q_02.get('project_id') or '')
                        return (fb1, fb2, fneg, fbus)
            elif mp_q_02.get('active'):
                bus['multi_prompt_queue'] = mp_q_02
                bus['sequencer_project_id'] = str(mp_q_02.get('project_id') or '')
        wc_rng_02 = random.Random(int(eff_seed) ^ 0x5A17D7A1)
        (user_input, wc_n_u) = _resolve_dynamic_prompt_wildcards(user_input, wc_rng_02)
        (custom_subject_1_age, wc_n_1) = _resolve_dynamic_prompt_wildcards(custom_subject_1_age, wc_rng_02)
        (custom_age_difference, wc_n_2) = _resolve_dynamic_prompt_wildcards(custom_age_difference, wc_rng_02)
        (custom_camera_movement, wc_n_3) = _resolve_dynamic_prompt_wildcards(custom_camera_movement, wc_rng_02)
        (custom_style_or_lighting, wc_n_4) = _resolve_dynamic_prompt_wildcards(custom_style_or_lighting, wc_rng_02)
        (custom_negative_prompt, wc_n_5) = _resolve_dynamic_prompt_wildcards(custom_negative_prompt, wc_rng_02)
        (custom_image_negative_prompt, wc_n_6) = _resolve_dynamic_prompt_wildcards(custom_image_negative_prompt, wc_rng_02)
        (custom_video_negative_prompt, wc_n_7) = _resolve_dynamic_prompt_wildcards(custom_video_negative_prompt, wc_rng_02)
        wc_total_02 = wc_n_u + wc_n_1 + wc_n_2 + wc_n_3 + wc_n_4 + wc_n_5 + wc_n_6 + wc_n_7
        if wc_total_02 > 0:
            bus['wildcard_template_prompt'] = raw_user_template_02
            print(f"[EZ-QWEN3-VL] 🎲 Dynamic Prompt Wildcards lösta ({wc_total_02} slumpval | seed={eff_seed}): {str(user_input)[:260]}")
        _sb14_02 = {}
        try:
            from ..EZ_ENGINES.engine_ez_13_cinematrix_omni_reference_loader import _detect_graph_switchboard_14_bypass_flags
            _sb14_02 = _detect_graph_switchboard_14_bypass_flags()
        except Exception:
            _sb14_02 = {}
        bypass_omni_02 = bool(bus.get('bypass_omni_reference', False) or _sb14_02.get('bypass_omni_reference', False))
        bypass_refpack_02 = bool(bus.get('bypass_refpack_builder', False) or _sb14_02.get('bypass_refpack_builder', False))
        if bypass_refpack_02:
            bus['bypass_refpack_builder'] = True
            bus.pop('h3_refpack_spec', None)
            bus.pop('h3_refmod_spec', None)
        omni_b = {} if bypass_omni_02 else (dict(bus.get('omni_reference_bundle')) if isinstance(bus.get('omni_reference_bundle'), dict) else {})
        if bypass_refpack_02 and omni_b:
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
        is_explicit_01_t2i = bool(bus.get('canvas_01_executed', False)) and str(bus.get('canvas_01_generation_mode', '') or '').strip().upper().startswith('T2I')
        is_t2i_bus = is_explicit_01_t2i or (str(bus.get('generation_mode', 'I2I') or 'I2I').upper().startswith('T2I') and not bool(bus.get('has_source_image', False)))
        has_vid_scene = bool(omni_b.get('has_video_scene_template', False)) and not is_explicit_01_t2i
        s5_raw_focus_02 = str(omni_b.get('slot5_focus_mode') or bus.get('slot5_focus_mode') or '')
        s5_raw_focus_low_02 = s5_raw_focus_02.strip().lower()
        s5_is_strict_action_02 = s5_raw_focus_low_02.startswith('action_only_choreography_override') or s5_raw_focus_low_02.startswith('vlm_action_and_event_to_prompt_only')
        s1_char_crop = omni_b.get('slot1_character_ref_image')
        s5_scene_tmpl = omni_b.get('slot5_scene_template_image')
        def _valid_px_02(t_cand):
            return t_cand if (isinstance(t_cand, torch.Tensor) and t_cand.numel() > 0 and float(t_cand.detach().abs().item() if t_cand.numel() == 1 else t_cand.detach().abs().max().item()) > 1e-04) else None
        raw_s5_strip_02 = _valid_px_02(omni_b.get('slot5_motion_strip_image'))
        raw_s5_kf_02 = _valid_px_02(omni_b.get('slot5_action_keyframes') if omni_b.get('slot5_action_keyframes') is not None else bus.get('slot5_action_keyframes'))
        has_s5_motion_only = bool(
            (omni_b.get('slot5_motion_only_guide', False) and not has_vid_scene)
            or s5_is_strict_action_02
            or (raw_s5_kf_02 is not None)
            or (raw_s5_strip_02 is not None)
        )
        s5_motion_strip = raw_s5_strip_02 if has_s5_motion_only else None
        s5_action_keyframes = raw_s5_kf_02 if has_s5_motion_only else None
        s5_kin_telemetry = dict(omni_b.get('slot5_kinematic_telemetry') or bus.get('slot5_kinematic_telemetry') or {}) if has_s5_motion_only else {}
        s5_entry_sec = max(0.0, float(omni_b.get('slot5_timeline_entry_sec', bus.get('slot5_timeline_entry_sec', 0.0)) or 0.0)) if has_s5_motion_only else 0.0
        s5_actual_dur_02 = max(0.0, float(omni_b.get('slot5_actual_duration_sec', bus.get('slot5_actual_duration_sec', s5_kin_telemetry.get('actual_clip_duration_sec', 0.0))) or 0.0)) if has_s5_motion_only else 0.0
        s5_focus_mode_02 = s5_raw_focus_02 if has_s5_motion_only else ''
        has_direct_ref = _valid_px_02(reference_image) is not None
        if is_explicit_01_t2i:
            eff_ref_img = None
            eff_ref2 = None
            eff_ref3 = None
            eff_ref4 = None
        else:
            eff_ref2 = _valid_px_02(omni_b.get('slot2_person_image')) if (omni_b.get('active') and _valid_px_02(omni_b.get('slot2_person_image')) is not None) else _valid_px_02(bus.get('ref_image_2_person'))
            eff_ref3 = _valid_px_02(omni_b.get('slot3_clothing_image')) if (omni_b.get('active') and _valid_px_02(omni_b.get('slot3_clothing_image')) is not None) else _valid_px_02(bus.get('ref_image_3_clothing'))
            raw_ref4 = _valid_px_02(omni_b.get('slot4_background_image')) if (omni_b.get('active') and _valid_px_02(omni_b.get('slot4_background_image')) is not None) else _valid_px_02(bus.get('ref_image_4_background'))
            has_s1_omni_02 = bool(omni_b.get('has_slot1_image', True)) if omni_b.get('active') else True
            has_own_01_src_02 = bool(bus.get('has_direct_01_source_image', False))
            raw_s1_clean_02 = _valid_px_02(omni_b.get('raw_slot1_fullres')) if (omni_b.get('active') and has_s1_omni_02 and not omni_b.get('suppressed_by_01_t2i', False)) else None
            omni_aux_only_02 = bool(omni_b.get('active') and (not has_s1_omni_02) and (not has_vid_scene) and (not has_own_01_src_02))
            if omni_aux_only_02:
                eff_ref_img = None
            elif raw_s1_clean_02 is not None and (not has_own_01_src_02) and (not has_vid_scene) and (not is_t2i_bus):
                eff_ref_img = raw_s1_clean_02
            elif has_direct_ref and not is_t2i_bus:
                eff_ref_img = reference_image
            elif has_vid_scene and _valid_px_02(s1_char_crop) is not None and not s5_is_strict_action_02:
                eff_ref_img = s1_char_crop
            elif omni_b.get('active') and (not has_s1_omni_02) and raw_ref4 is not None:
                eff_ref_img = None
            elif omni_b.get('active') and omni_b.get('has_image_slots', True) and not omni_b.get('suppressed_by_01_t2i', False) and _valid_px_02(omni_b.get('master_composite_image')) is not None and not is_t2i_bus:
                eff_ref_img = omni_b.get('master_composite_image')
            else:
                eff_ref_img = _valid_px_02(bus.get('ingest_image')) if not is_t2i_bus else None
            eff_ref4 = raw_ref4 if raw_ref4 is not None else (s5_scene_tmpl if (has_vid_scene and (not s5_is_strict_action_02) and _valid_px_02(s5_scene_tmpl) is not None and _valid_px_02(s1_char_crop) is not None) else None)
        has_any_ref = any(_valid_px_02(x) is not None for x in (eff_ref_img, eff_ref2, eff_ref3, eff_ref4))
        suno_switchboard_off = bool(bus.get('bypass_suno_music', False))
        raw_bus_suno = bus.get('suno_music_studio') if isinstance(bus.get('suno_music_studio'), dict) else {}
        suno_explicit_bypass = suno_switchboard_off or (bool(bus.get('suno_bypassed', False)) and not bool(raw_bus_suno.get('active', False)))
        suno_cfg = dict(raw_bus_suno) if (not suno_switchboard_off and bool(raw_bus_suno.get('active', False))) else {}
        aud_sel_low = str(audio_soundtrack_mode or '').strip().lower()
        is_explicit_speech_bgm_02 = aud_sel_low.startswith('sfx_speech_and_bgm_underlay')
        bus['audio_soundtrack_mode'] = audio_soundtrack_mode
        if not suno_cfg.get('active') and (not suno_switchboard_off) and (not suno_explicit_bypass or aud_sel_low.startswith(('bgm_with_vocals', 'instrumental_bgm', 'sfx_speech_and_bgm_underlay', 'auto'))):
            try:
                from ..EZ_ENGINES.engine_ez_12_cinematrix_suno_music_studio import resolve_or_preexecute_active_suno_packet
                resolved_suno = resolve_or_preexecute_active_suno_packet(bus)
                if isinstance(resolved_suno, dict) and resolved_suno.get('active'):
                    suno_cfg = dict(resolved_suno)
                    suno_cfg['suno_wired_active'] = True
                    suno_explicit_bypass = False
                    bus['suno_music_studio'] = suno_cfg
                    bus['suno_wired_active'] = True
                    bus['suno_bypassed'] = False
                elif bus.get('suno_bypassed'):
                    suno_explicit_bypass = True
            except Exception:
                pass
        s5_focus_all_02 = str(omni_b.get('slot5_focus_mode') or bus.get('slot5_focus_mode') or '').strip().lower()
        s5_prompt_or_frame_02 = bool(omni_b.get('slot5_prompt_only_zero_latent', bus.get('slot5_prompt_only_zero_latent', False))) or bool(omni_b.get('slot5_action_only_override', bus.get('slot5_action_only_override', False))) or s5_focus_all_02.startswith('vlm_action_and_event_to_prompt_only') or s5_focus_all_02.startswith('action_only_choreography_override') or ('first_video_frame_only' in s5_focus_all_02)
        s5_vocal_focus_02 = ('facial_and_vocal' in s5_focus_all_02) and (not s5_prompt_or_frame_02)
        allow_ref_vid_aud_02 = bool(suno_cfg.get('is_reference_video_audio', False)) and (not s5_prompt_or_frame_02) and (s5_vocal_focus_02 or aud_sel_low.startswith(('sfx_and_speech', 'sfx_speech_and_bgm_underlay', 'bgm_with_vocals')))
        suno_mod_02 = str(suno_cfg.get('audio_modality', '')).upper()
        suno_is_inst_02 = bool(suno_cfg.get('instrumental_only', False)) or suno_mod_02 == 'INSTRUMENTAL_MUSIC'
        suno_is_speech_or_ref_02 = (suno_mod_02 == 'SPOKEN_WORD') or allow_ref_vid_aud_02
        suno_wired_active = (not suno_explicit_bypass) and bool(bus.get('suno_wired_active', False) or suno_cfg.get('suno_wired_active', False)) and bool(suno_cfg.get('active', False))
        suno_allows_bgm_02 = suno_is_inst_02 or (not bool(suno_cfg.get('wants_lipsync', True))) or suno_wired_active or allow_ref_vid_aud_02 or is_explicit_speech_bgm_02
        if (
            not suno_cfg.get('active')
            or suno_explicit_bypass
            or (bool(suno_cfg.get('is_reference_video_audio', False)) and not allow_ref_vid_aud_02)
            or (aud_sel_low.startswith('sfx_only') and not suno_wired_active and not allow_ref_vid_aud_02)
            or (aud_sel_low.startswith('sfx_and_speech') and (not is_explicit_speech_bgm_02) and not suno_wired_active and not suno_is_speech_or_ref_02)
            or (aud_sel_low.startswith('instrumental_bgm') and not suno_allows_bgm_02)
        ):
            suno_cfg = {}
            bus['suno_bypassed'] = True
            bus.pop('suno_music_studio', None)
            bus.pop('suno_wired_active', None)
            bus.pop('suno_direct_audio', None)
            if not is_explicit_speech_bgm_02:
                bus.pop('bgm_underlay_mix_mode', None)
        elif is_explicit_speech_bgm_02:
            suno_cfg['wants_lipsync'] = False
            suno_cfg['bgm_underlay_mix_mode'] = True
            bus['bgm_underlay_mix_mode'] = True
            bus['suno_music_studio'] = suno_cfg
            bus['suno_wired_active'] = bool(suno_wired_active)
            bus['suno_bypassed'] = False
        elif aud_sel_low.startswith('instrumental_bgm'):
            suno_cfg['wants_lipsync'] = False
            if suno_is_inst_02:
                suno_cfg['instrumental_only'] = True
            bus['suno_music_studio'] = suno_cfg
            bus['suno_wired_active'] = bool(suno_wired_active)
            bus['suno_bypassed'] = False
        else:
            bus['suno_music_studio'] = suno_cfg
            bus['suno_wired_active'] = bool(suno_wired_active)
            bus['suno_bypassed'] = False
        eff_user_input = str(user_input or '').strip()
        if omni_b.get('active') and omni_b.get('prompt_directives') and not (is_explicit_01_t2i and omni_b.get('slot5_reference_video') is None):
            raw_dir_txt = str(omni_b['prompt_directives']).strip()
            if raw_dir_txt:
                eff_user_input = f"{eff_user_input}\n\n{raw_dir_txt}".strip()
        eff_master_dur = master_duration
        eff_custom_dur = float(custom_duration_seconds or 0.0)
        eff_zoom = camera_zoom
        eff_cam_move = camera_movement
        eff_audio_arg = 'sfx_and_speech_no_music' if is_explicit_speech_bgm_02 else audio_soundtrack_mode
        bgm_underlay_02 = bool(is_explicit_speech_bgm_02)
        if not suno_cfg.get('active') and (suno_explicit_bypass or bus.get('suno_bypassed')):
            if aud_sel_low.startswith('auto'):
                eff_audio_arg = AUDIO_SOUNDTRACK_MODE_PRESETS[0]
        elif suno_cfg.get('active'):
            s_mod = str(suno_cfg.get('audio_modality', 'VOCAL_SONG')).upper()
            s_perf_low = str(suno_cfg.get('performance_mode', '') or '').strip().lower()
            raw_u_str_02 = str(user_input or '')
            raw_u_sing_req = bool(re.search(r'(?i)\b(?:sings?|singing|lip[-\s]?sync(?:s|ing)?|sjunger|sång|läppsynk)\b', raw_u_str_02))
            raw_u_has_speech_02 = (not raw_u_sing_req) and (
                is_explicit_speech_bgm_02
                or aud_sel_low.startswith('sfx_and_speech')
                or bool(re.search(
                    r'(?is)<d>.*?</d>|\b(?:says|speaks|whispers|asks|replies|continues|monologue|dialogue|säger|viskar|talar|frågar|fortsätter|monolog)\b|["“«„][^"”»\n]{3,200}["”»“]',
                    raw_u_str_02,
                ))
            )
            bgm_underlay_02 = bool(
                is_explicit_speech_bgm_02
                or (
                    raw_u_has_speech_02
                    and s_mod != 'SPOKEN_WORD'
                    and (
                        s_mod == 'INSTRUMENTAL_MUSIC'
                        or bool(suno_cfg.get('instrumental_only', False))
                        or ('cinematic_story_soundtrack' in s_perf_low)
                        or ('mood & pacing' in s_perf_low)
                        or ('rhythm_and_dance' in s_perf_low)
                        or (not bool(suno_cfg.get('wants_lipsync', True)))
                        or aud_sel_low.startswith('auto')
                    )
                )
            )
            if bgm_underlay_02:
                eff_audio_arg = 'sfx_and_speech_no_music'
                suno_cfg['wants_lipsync'] = False
                suno_cfg['bgm_underlay_mix_mode'] = True
                bus['suno_music_studio'] = suno_cfg
                bus['audio_soundtrack_mode'] = 'sfx_speech_and_bgm_underlay' if is_explicit_speech_bgm_02 else eff_audio_arg
                bus['bgm_underlay_mix_mode'] = True
            elif aud_sel_low.startswith(('auto', 'sfx_only', 'sfx_and_speech')):
                if s_mod == 'SPOKEN_WORD':
                    eff_audio_arg = 'sfx_and_speech_no_music'
                elif s_mod == 'INSTRUMENTAL_MUSIC' or not bool(suno_cfg.get('wants_lipsync', True)):
                    eff_audio_arg = 'instrumental_bgm_no_vocals'
                else:
                    eff_audio_arg = 'bgm_with_vocals'
                bus['audio_soundtrack_mode'] = eff_audio_arg
            elif aud_sel_low.startswith('bgm_with_vocals') and (s_mod == 'INSTRUMENTAL_MUSIC' or not bool(suno_cfg.get('wants_lipsync', True))) and not raw_u_sing_req:
                eff_audio_arg = 'instrumental_bgm_no_vocals'
                bus['audio_soundtrack_mode'] = eff_audio_arg
            suno_mv_mode = str(suno_cfg.get('lyrics_to_mv_prompt_mode', 'Auto') or 'Auto').strip().lower()
            suno_mv_prompt = str(suno_cfg.get('music_video_prompt') or '').strip()
            raw_u_trimmed = raw_u_str_02.strip()
            has_s5_choreo_02 = bool(has_s5_motion_only or has_vid_scene or bgm_underlay_02)
            if suno_mv_mode.startswith('always') and suno_mv_prompt and (not bgm_underlay_02):
                if not raw_u_trimmed and not has_s5_choreo_02:
                    if has_any_ref:
                        eff_user_input = (
                            f"Preserve the exact character identity, face, species, and outfit from the provided reference image(s) while staging this music video narrative:\n"
                            f"{suno_mv_prompt}\n\n{eff_user_input}"
                        ).strip()
                    else:
                        eff_user_input = f"{suno_mv_prompt}\n\n{eff_user_input}".strip()
                elif suno_mv_prompt[:48].lower() not in eff_user_input.lower():
                    eff_user_input = f"{eff_user_input}\n\n[SUNO LYRICS MUSIC-VIDEO STORYBOARD]:\n{suno_mv_prompt}".strip()
                if (not has_s5_choreo_02) and has_any_ref and 'reference image' not in eff_user_input.lower() and 'reference slot' not in eff_user_input.lower():
                    eff_user_input = (
                        f"Preserve the exact character identity, face, species, and outfit from the provided reference image(s) while staging this music video narrative:\n"
                        f"{eff_user_input}"
                    ).strip()
            elif (not has_s5_choreo_02) and (not suno_mv_mode.startswith('off')) and suno_mv_prompt:
                if not raw_u_trimmed:
                    if has_any_ref:
                        eff_user_input = (
                            f"Preserve the exact character identity, face, species, and outfit from the provided reference image(s) while staging this music video narrative:\n"
                            f"{suno_mv_prompt}\n\n{eff_user_input}"
                        ).strip()
                    else:
                        eff_user_input = f"{suno_mv_prompt}\n\n{eff_user_input}".strip()
                if has_any_ref and 'reference image' not in eff_user_input.lower() and 'reference slot' not in eff_user_input.lower():
                    eff_user_input = (
                        f"Preserve the exact character identity, face, species, and outfit from the provided reference image(s) while staging this music video narrative:\n"
                        f"{eff_user_input}"
                    ).strip()
            elif (not has_s5_choreo_02) and has_any_ref and not raw_u_trimmed:
                eff_user_input = f"Preserve the exact character identity, face, outfit, environment, and visual composition from the provided reference image(s) while synchronizing motion to the music.\n\n{eff_user_input}".strip()
            elif (not has_s5_choreo_02) and has_any_ref and 'reference image' not in eff_user_input.lower() and 'reference slot' not in eff_user_input.lower():
                eff_user_input = (
                    f"Preserve the exact character identity, face, species, and outfit from the provided reference image(s) while staging this music video narrative:\n"
                    f"{eff_user_input}"
                ).strip()
            if bool(suno_cfg.get('lock_video_duration')) and float(suno_cfg.get('duration_sec', 0.0) or 0.0) > 0.0:
                eff_custom_dur = float(suno_cfg['duration_sec'])
                eff_master_dur = 'custom'
            if suno_cfg.get('wants_lipsync') and not has_any_ref:
                if str(eff_zoom or '').lower() in ('extreme-wide-establishing', ''):
                    eff_zoom = 'medium-shot'
                if any(k in str(eff_cam_move or '').lower() for k in ('orbit', '360', 'low-angle', 'drone', 'whip-pan', 'dolly-in')):
                    eff_cam_move = 'steady locked-off cinema lens maintaining constant camera distance'
        slot2_dual = bool(omni_b.get('slot2_is_dual_subject', False))
        clean_custom_neg = str(custom_negative_prompt or '').strip()
        clean_custom_img_neg = str(custom_image_negative_prompt or '').strip()
        clean_custom_vid_neg = str(custom_video_negative_prompt or '').strip()
        eff_cont_mode_raw = str(scene_continuity_mode or SCENE_CONTINUITY_MODES[0]).strip()
        resolved_cont_sig = resolve_scene_continuity_mode(
            scene_continuity_mode=eff_cont_mode_raw,
            user_scene_input=eff_user_input,
            subject_stance_posture=subject_stance_posture,
            body_choreography_preset=body_choreography_preset,
            camera_trajectory_arc=camera_trajectory_arc,
        )
        dir_3ax_sig = _resolve_3axis_director_directives(subject_stance_posture, body_choreography_preset, camera_trajectory_arc, user_scene_input=eff_user_input, background_extras_crowd=background_extras_crowd, slot2_is_dual_subject=slot2_dual, age_difference=age_difference)
        suno_music_summary = ''
        eff_aud_low_02 = str(eff_audio_arg or '').strip().lower()
        suppress_suno_summary_02 = bool(
            bgm_underlay_02
            or eff_aud_low_02.startswith(('sfx_speech_and_bgm_underlay', 'sfx_and_speech', 'sfx_only'))
        )
        if suno_cfg.get('active') and (not suppress_suno_summary_02):
            s_bpm_val = float(suno_cfg.get('bpm') or suno_cfg.get('detected_bpm') or 0.0)
            s_style_raw = str(suno_cfg.get('style_prompt') or suno_cfg.get('tags') or suno_cfg.get('genre') or suno_cfg.get('title') or '').strip()
            s_style_short = re.sub(r'\s+', ' ', s_style_raw)[:96].strip(' ,;:-')
            if s_bpm_val > 0.0 and s_style_short:
                suno_music_summary = f'{int(round(s_bpm_val))} BPM {s_style_short}'
            elif s_bpm_val > 0.0:
                suno_music_summary = f'{int(round(s_bpm_val))} BPM electronic/cinematic rhythm'
            elif s_style_short:
                suno_music_summary = s_style_short
        rp_spec_02 = (omni_b.get('h3_refpack_spec') if isinstance(omni_b, dict) else None) or bus.get('h3_refpack_spec')
        rp_hint_02 = str((rp_spec_02 or {}).get('prompt_hint', '') if isinstance(rp_spec_02, dict) else '').strip()
        img_sig_parts = [
            'v205_clean_prose_scene_priority_newlines_img',
            str(eff_user_input).strip(),
            str(style_target).strip().lower(),
            str(eff_zoom).strip().lower(),
            str(lighting_ambient).strip().lower(),
            str(subject_1_age).strip().lower(),
            str(age_difference).strip().lower(),
            str(content_rating_mode).strip().lower(),
            ('i2i_initial_pose' if has_any_ref else str(subject_stance_posture).strip().lower()),
            str(background_extras_crowd).strip().lower(),
            str(resolved_cont_sig).strip().lower(),
            str(custom_subject_1_age).strip(),
            str(custom_age_difference).strip(),
            str(custom_style_or_lighting).strip(),
            str(slot2_dual),
            clean_custom_neg,
            clean_custom_img_neg,
            rp_hint_02,
            str(bus.get('_mp_vlm_compile_mode') or 'auto').strip().lower(),
            str(bool(is_sb14_image_only_02)),
        ]
        for ref_t in (eff_ref_img, eff_ref2, eff_ref3, eff_ref4):
            if isinstance(ref_t, torch.Tensor) and ref_t.numel() > 0:
                img_sig_parts.append(f'{tuple(ref_t.shape)}:{float(ref_t.float().mean().item()):.5f}')
            else:
                img_sig_parts.append('none')
        if eff_ref_img is None and (s5_motion_strip is not None or s5_action_keyframes is not None):
            img_sig_parts.append(
                f's5_b1:{s5_focus_mode_02.strip().lower()}:{float(s5_entry_sec):.2f}:'
                + (f'{tuple(s5_motion_strip.shape)}:{float(s5_motion_strip.float().mean().item()):.5f}' if s5_motion_strip is not None else 'nom5')
                + ':'
                + (f'{tuple(s5_action_keyframes.shape)}:{float(s5_action_keyframes.float().mean().item()):.5f}' if s5_action_keyframes is not None else 'nokf')
            )
        img_config_sig = hashlib.sha256('|'.join(img_sig_parts).encode('utf-8')).hexdigest()[:24]
        allow_cam_move_sig = _is_intentional_camera_movement_requested(camera_movement, custom_camera_movement, user_input) or bool(dir_3ax_sig['force_camera_move']) or (resolved_cont_sig != 'locked_stage_environment')
        s5_div_sig = float((s5_kin_telemetry.get('cross_slot_geometry') or {}).get('cross_slot_pose_divergence', 0.0) or 0.0)
        vid_sig_parts = [
            'v205_clean_prose_scene_priority_newlines_vid',
            img_config_sig,
            str(eff_master_dur).strip().lower(),
            f'{float(eff_custom_dur):.2f}',
            str(eff_cam_move).strip().lower(),
            str(custom_camera_movement).strip(),
            str(subject_stance_posture).strip().lower(),
            str(body_choreography_preset).strip().lower(),
            str(camera_trajectory_arc).strip().lower(),
            str(background_extras_crowd).strip().lower(),
            str(eff_cont_mode_raw).strip().lower(),
            str(resolved_cont_sig).strip().lower(),
            str(bool(allow_cam_move_sig)),
            str(eff_audio_arg).strip().lower(),
            str(suno_cfg.get('audio_hash', '') if isinstance(suno_cfg, dict) else ''),
            suno_music_summary,
            (f'{tuple(s5_motion_strip.shape)}:{float(s5_motion_strip.float().mean().item()):.5f}:{s5_div_sig:.3f}' if s5_motion_strip is not None else f'no_s5_motion_strip:{s5_div_sig:.3f}'),
            (f'kf:{tuple(s5_action_keyframes.shape)}:{float(s5_action_keyframes.float().mean().item()):.5f}' if s5_action_keyframes is not None else 'no_s5_kf'),
            f'{float(s5_entry_sec):.2f}:{float(s5_actual_dur_02):.2f}:{s5_focus_mode_02.strip().lower()}',
            clean_custom_neg,
            clean_custom_vid_neg,
        ]
        full_qwen_sig = hashlib.sha256('|'.join(vid_sig_parts).encode('utf-8')).hexdigest()[:24]
        qwen_cache_path = Path(folder_paths.get_temp_directory()) / 'ez_qwenvl_last_cache.json'
        if not getattr(EzCinematrixQwenVLAdapter, '_last_img_sig', None) and qwen_cache_path.exists():
            try:
                disk_qc = json.loads(qwen_cache_path.read_text(encoding='utf-8'))
                EzCinematrixQwenVLAdapter._last_img_sig = disk_qc.get('img_sig')
                EzCinematrixQwenVLAdapter._last_full_sig = disk_qc.get('full_sig')
                EzCinematrixQwenVLAdapter._last_b1 = disk_qc.get('b1', '')
                EzCinematrixQwenVLAdapter._last_b2 = disk_qc.get('b2', '')
                EzCinematrixQwenVLAdapter._last_neg = disk_qc.get('neg', '')
                EzCinematrixQwenVLAdapter._last_meta = disk_qc.get('meta', {})
            except Exception:
                pass
        use_locked_seed = ('use_local' in mode_low or 'sync_with' in mode_low)
        if (not use_locked_seed) and getattr(EzCinematrixQwenVLAdapter, '_last_full_sig', None) == full_qwen_sig and getattr(EzCinematrixQwenVLAdapter, '_last_b1', '') and getattr(EzCinematrixQwenVLAdapter, '_last_b2', ''):
            b1 = EzCinematrixQwenVLAdapter._last_b1
            b2 = EzCinematrixQwenVLAdapter._last_b2
            resolved_meta = dict(getattr(EzCinematrixQwenVLAdapter, '_last_meta', {}) or {})
            neg = str(resolved_meta.get('video_negative_prompt') or EzCinematrixQwenVLAdapter._last_neg or clean_custom_vid_neg or clean_custom_neg or '').strip()
            print('[EZ-QWENVL-CACHE] ⚡ Ingen ändring i prompt/kamera/ljud -> Återanvänder cachad Qwen3-VL tidslinje direkt!')
        else:
            eff_item_vlm_mode = str(bus.get('_mp_vlm_compile_mode') or 'auto').strip().lower()
            use_direct_bypass_02 = (eff_item_vlm_mode == 'direct_bypass')
            use_compact_img_02 = (
                eff_item_vlm_mode == 'compact_image_only'
                or (eff_item_vlm_mode == 'auto' and is_sb14_image_only_02)
            )
            use_hot_vlm_02 = bool(bus.get('_mp_keep_vlm_hot', False)) or (not bool(vram_cleanup_after))
            (b1, b2, neg, resolved_meta) = execute_qwenvl_story_compiler(user_scene_input=eff_user_input, vlm_model_name=vlm_model_name, master_duration=eff_master_dur, style_target=style_target, subject_1_age=subject_1_age, age_difference=age_difference, camera_movement=eff_cam_move, lm_studio_endpoint=lm_studio_endpoint, vram_cleanup_after=vram_cleanup_after, camera_zoom=eff_zoom, lighting_ambient=lighting_ambient, custom_subject_1_age=custom_subject_1_age, custom_age_difference=custom_age_difference, custom_camera_movement=custom_camera_movement, custom_style_or_lighting=custom_style_or_lighting, custom_duration_seconds=eff_custom_dur, compiler_seed=eff_seed, reference_image=eff_ref_img, content_rating_mode=content_rating_mode, ref_image_2_person=eff_ref2, ref_image_3_clothing=eff_ref3, ref_image_4_background=eff_ref4, slot2_is_dual_subject=slot2_dual, audio_soundtrack_mode=eff_audio_arg, subject_stance_posture=subject_stance_posture, body_choreography_preset=body_choreography_preset, camera_trajectory_arc=camera_trajectory_arc, background_extras_crowd=background_extras_crowd, custom_negative_prompt=clean_custom_neg, scene_continuity_mode=eff_cont_mode_raw, ref_motion_strip=s5_motion_strip, slot5_kinematic_telemetry=s5_kin_telemetry, slot5_timeline_entry_sec=s5_entry_sec, suno_music_summary=suno_music_summary, slot5_actual_duration_sec=s5_actual_dur_02, custom_image_negative_prompt=clean_custom_img_neg, custom_video_negative_prompt=clean_custom_vid_neg, slot5_focus_mode=s5_focus_mode_02, ref_motion_keyframes=s5_action_keyframes, image_only_compact=use_compact_img_02, keep_vlm_hot=use_hot_vlm_02, direct_bypass_vlm=use_direct_bypass_02, refpack_prompt_hint=rp_hint_02)
            if (not use_locked_seed) and getattr(EzCinematrixQwenVLAdapter, '_last_img_sig', None) == img_config_sig and getattr(EzCinematrixQwenVLAdapter, '_last_b1', ''):
                b1 = EzCinematrixQwenVLAdapter._last_b1
            else:
                EzCinematrixQwenVLAdapter._last_img_sig = img_config_sig
                EzCinematrixQwenVLAdapter._last_b1 = b1
            pass_a_st_02 = str((resolved_meta or {}).get('slot5_pass_a_status', 'not_active') or 'not_active')
            can_cache_run_02 = pass_a_st_02 not in ('vlm_refused', 'vlm_error_fallback', 'vlm_parse_fallback', 'gguf_no_vision_projector', 'pending')
            if can_cache_run_02:
                EzCinematrixQwenVLAdapter._last_full_sig = full_qwen_sig
                EzCinematrixQwenVLAdapter._last_b2 = b2
                EzCinematrixQwenVLAdapter._last_neg = neg
                EzCinematrixQwenVLAdapter._last_meta = dict(resolved_meta or {})
                try:
                    qwen_cache_path.parent.mkdir(parents=True, exist_ok=True)
                    qwen_cache_path.write_text(json.dumps({'img_sig': img_config_sig, 'full_sig': full_qwen_sig, 'b1': b1, 'b2': b2, 'neg': neg, 'meta': resolved_meta}, ensure_ascii=False), encoding='utf-8')
                except Exception:
                    pass
        if suno_cfg.get('active') and not bool(suno_cfg.get('lock_video_duration')):
            try:
                from ..EZ_ENGINES.engine_ez_12_cinematrix_suno_music_studio import reslice_suno_packet_to_duration
                suno_cfg = reslice_suno_packet_to_duration(suno_cfg, float(resolved_meta.get('duration_seconds', 20.0) or 20.0))
                if bool(bus.get('bgm_underlay_mix_mode', False)):
                    suno_cfg['wants_lipsync'] = False
                    suno_cfg['bgm_underlay_mix_mode'] = True
                bus['suno_music_studio'] = suno_cfg
            except Exception:
                pass
        is_locked_stage_suno = str(resolved_meta.get('resolved_scene_continuity_mode', resolved_cont_sig)).strip().lower() == 'locked_stage_environment'
        meta_aud_02 = str(resolved_meta.get('audio_soundtrack_mode', '') or '').strip().lower()
        is_suno_spoken_02 = str(suno_cfg.get('audio_modality', '')).upper() == 'SPOKEN_WORD'
        if suno_cfg.get('active') and suno_cfg.get('wants_lipsync') and meta_aud_02 in ('bgm_with_vocals', 'sfx_and_speech') and not (clean_custom_vid_neg or clean_custom_neg):
            if meta_aud_02 == 'bgm_with_vocals':
                neg = re.sub(
                    r'(?i)\b(?:open\s+mouth\s+singing|spoken\s+voiceover\s+narration|spoken\s+dialogue|lead\s+vocals|song\s+lyrics|musical\s+ballad|singing|vocals|lyrics|choir|ballad|opera|chanting|voiceover)\b\s*,?\s*',
                    '',
                    str(neg or ''),
                )
            else:
                neg = re.sub(
                    r'(?i)\b(?:spoken\s+voiceover\s+narration|spoken\s+dialogue|voiceover)\b\s*,?\s*',
                    '',
                    str(neg or ''),
                )
            p_follow_02 = bool(resolved_meta.get('prompted_posture_follow_active', False))
            allows_turn_02 = bool(resolved_meta.get('allows_turn_or_rear_view', False))
            s5_bridge_02 = bool(resolved_meta.get('slot5_pose_bridge_active', False)) or p_follow_02
            s5_follow_02 = bool(resolved_meta.get('slot5_requires_framing_follow', False)) or p_follow_02
            eff_entry_idx_02 = int(resolved_meta.get('slot5_entry_shot_idx', 0) or 0) if bool(resolved_meta.get('slot5_requires_framing_follow', False)) else int(resolved_meta.get('prompted_posture_entry_shot_idx', 0) or 0)
            s5_entry_num_02 = eff_entry_idx_02 + 1
            if 'text-to-speech monologue' not in neg.lower():
                if is_locked_stage_suno and not (s5_bridge_02 or allows_turn_02):
                    neg = f'spoken narration, text-to-speech monologue, turned back, spinning around, jumping out of frame, walking away from camera, rear view, {neg}'
                elif is_locked_stage_suno:
                    neg = f'spoken narration, text-to-speech monologue, jumping out of frame, {neg}'
                else:
                    neg = f'spoken narration, text-to-speech monologue, {neg}'
            neg = sanitize_modern_dit_negative_prompt(neg, strip_audio_video=False, strip_cjk=True)
            if is_locked_stage_suno and not has_any_ref and 'facing the camera' not in b1.lower():
                verb_b1 = 'speaking' if is_suno_spoken_02 else 'singing'
                b1 = f'{b1} Framed as a front-facing medium close-up portrait facing the camera directly with clear mouth visibility {verb_b1} naturally toward the lens.'.strip()
            if is_locked_stage_suno and 'conditioned 32kHz' not in b2:
                shot_nums = sorted({int(m_s) for m_s in re.findall(r'\[Shot\s+(\d+)\]', b2, flags=re.IGNORECASE)})
                lip_verb = 'speaks with natural phoneme articulation' if is_suno_spoken_02 else 'sings naturally'
                lip_cue_static = f'Maintaining the constant camera distance and anatomical proportions of <Picture 1> without unrequested zoom-in cuts, <Subject 1> {lip_verb} in synchronization with the conditioned 32kHz audio waveform (keeping lips naturally closed in silent pauses).'
                lip_cue_follow = f'Preserving <Subject 1>\'s exact facial identity and room continuity from <Picture 1> while smoothly tracking <Subject 1>\'s shifting 3D center-of-mass framing without jump cuts, <Subject 1> {lip_verb} in synchronization with the conditioned 32kHz audio waveform (keeping lips naturally closed in silent pauses).'
                for s_num in shot_nums:
                    s_tag = f'[Shot {s_num}]'
                    if s_tag in b2:
                        eff_lip_cue = lip_cue_follow if (s5_follow_02 and s_num >= s5_entry_num_02) else lip_cue_static
                        b2 = b2.replace(s_tag + '\n', f'{s_tag}\n{eff_lip_cue} ', 1)
            if '[Overall Soundscape]' in b2:
                snd_line = (
                    'Clear, natural studio dialogue and authentic vocal articulation locked strictly to the conditioned 32kHz spoken audio waveform (zero non-diegetic music and zero synthetic TTS narration).'
                    if is_suno_spoken_02 else
                    'Clear, upfront studio lead vocals and expressive singing locked strictly to the conditioned 32kHz Suno audio waveform (zero spoken TTS narration).'
                )
                b2 = re.sub(
                    r'(\[Overall Soundscape\]\s*\n)([^\n]+)',
                    lambda m: f"{m.group(1)}{snd_line}",
                    b2,
                    count=1,
                )
        if suno_cfg.get('active') and suno_cfg.get('lock_video_duration') and float(suno_cfg.get('duration_sec', 0.0) or 0.0) > 0.0:
            resolved_meta['duration_seconds'] = float(suno_cfg['duration_sec'])
            resolved_meta['master_duration'] = f"{int(round(float(suno_cfg['duration_sec'])))}-second"
        resolved_meta['allow_camera_movement'] = bool(resolved_meta.get('allow_camera_movement', allow_cam_move_sig))
        resolved_meta['scene_continuity_mode'] = str(resolved_meta.get('scene_continuity_mode', eff_cont_mode_raw))
        resolved_meta['resolved_scene_continuity_mode'] = str(resolved_meta.get('resolved_scene_continuity_mode', resolved_cont_sig))
        img_neg_out = str(resolved_meta.get('image_negative_prompt') or sanitize_modern_dit_negative_prompt(neg, strip_audio_video=True, strip_cjk=True)).strip()
        vid_neg_out = str(neg or resolved_meta.get('video_negative_prompt') or '').strip()
        resolved_meta['image_negative_prompt'] = img_neg_out
        resolved_meta['video_negative_prompt'] = vid_neg_out
        if not resolved_meta.get('auto_image_negative_prompt'):
            resolved_meta['auto_image_negative_prompt'] = img_neg_out
        if not resolved_meta.get('auto_video_negative_prompt'):
            resolved_meta['auto_video_negative_prompt'] = vid_neg_out
        bus.update({
            'raw_user_scene_input': str(user_input or '').strip(),
            'user_scene_input': str(eff_user_input or '').strip(),
            'requested_audio_soundtrack_mode': str(audio_soundtrack_mode or '').strip(),
            'ez02_story_duration_seconds': float(resolved_meta.get('duration_seconds', 20.0) or 20.0),
            'ez02_master_duration': str(resolved_meta.get('master_duration', '') or ''),
            'krea2_image_prompt': b1,
            'krea2_image_config_sig': img_config_sig,
            'h3_video_timeline_prompt': b2,
            'adaptive_negative_prompt': vid_neg_out,
            'image_negative_prompt': img_neg_out,
            'video_negative_prompt': vid_neg_out,
            'qwenvl_seed': int(eff_seed),
            **resolved_meta,
        })
        if suno_cfg.get('active'):
            bus['suno_music_studio'] = suno_cfg
            bus['suno_wired_active'] = bool(suno_wired_active or suno_cfg.get('suno_wired_active', False))
            bus['suno_bypassed'] = False
        _ACTIVE_QWENVL_SCENE_STATE.clear()
        _ACTIVE_QWENVL_SCENE_STATE.update({
            'style_target': str(resolved_meta.get('style_target', style_target) or 'realism'),
            'subject_1_age': str(resolved_meta.get('subject_1_age', '') if 'subject_1_age' in resolved_meta else (subject_1_age or '25-year-old')),
            'subject_1_age_num': int(resolved_meta.get('subject_1_age_num', _parse_subject_age_years(subject_1_age)) or 25),
            'is_non_human_subject': bool(resolved_meta.get('is_non_human_subject', False)),
            'krea2_image_prompt': b1,
            'h3_video_timeline_prompt': b2,
            'duration_seconds': float(resolved_meta.get('duration_seconds', 20.0) or 20.0),
            'master_duration': str(resolved_meta.get('master_duration', '') or ''),
            'krea2_image_config_sig': img_config_sig,
            'adaptive_negative_prompt': vid_neg_out,
            'image_negative_prompt': img_neg_out,
            'video_negative_prompt': vid_neg_out,
            'content_rating_tier': str(resolved_meta.get('content_rating_tier', 'uncensored_action')),
        })
        EzCinematrixQwenVLAdapter._last_executed_bus_snapshot = {
            k_snap: v_snap
            for k_snap, v_snap in bus.items()
            if not isinstance(v_snap, torch.Tensor)
        }
        EzCinematrixQwenVLAdapter._last_executed_monotonic = time.monotonic()
        return (b1, b2, vid_neg_out, bus)

