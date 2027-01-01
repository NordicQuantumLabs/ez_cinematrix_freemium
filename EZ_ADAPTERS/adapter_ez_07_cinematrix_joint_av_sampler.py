# -*- coding: utf-8 -*-
from ..EZ_ENGINES.engine_ez_07_cinematrix_joint_av_sampler import BLACKWELL_H3_ACCELERATION_MODES, HYPERFLOW_SAMPLER_NAME, build_ez07_sampler_choices, is_hyperflow_active_for_sampling, attach_hyperflow_two_time_step_wrapper, decode_ez07_synced_audio_output, attach_h3_reference_token_kv_cache, attach_audio_safe_h3_residual_cache_wrapper, _is_nested_av_latent, _unpack_av_tensors, _repack_av_tensors, _offload_completed_chunk_to_cpu, _resolve_audio_time_dim, _slice_tensor_along_dim, _slice_av_temporal_window, _compute_audio_overlap_steps, _inject_overlap_into_av_window, _build_av_overlap_noise_mask, _stabilize_3d_video_latent_outliers, _blend_and_cat_av_windows, _project_5d_latent_to_rgb_u8, _emit_minipyav_live_video_preview, _inject_handoff_into_5d_cond_tensor, _slice_conditioning_for_window, _ez_head_chunked_sdpa, _install_sage_attention_oom_guard, _decode_handoff_frame_from_accum, _rebuild_window_h3_conditioning, _attach_temporal_continuity_lock, _sample_single_temporal_window, resolve_preset_coupled_temporal_rigidity, execute_temporal_chunked_sampling
from ..EZ_ENGINES.engine_ez_adaptive_token_hourglass import TOKEN_HOURGLASS_MODES

import gc
import torch
import comfy.model_management
import comfy.sample
import comfy.samplers
import comfy.utils
import latent_preview

class EzCinematrixTemporalSamplerAdapter:
    """Adapter managing temporal sampling, continuity stitching, and optional 2x latent upscale."""

    @staticmethod
    def run_sampler(active_video_model, positive, negative, latent_video_audio, seed, steps, cfg, sampler_name, scheduler, denoise, enable_latent_2x_upscale, seed_mode='auto_from_bus_or_local', previous_segment_latent=None, anatomy_dock=None, cinematrix_bus=None, enable_nag=False, nag_scale=3.0, nag_tau=2.5, nag_alpha=0.25, blackwell_h3_acceleration='Auto (Safe Joint-AV Turbo)', token_hourglass_mode=TOKEN_HOURGLASS_MODES[0], hourglass_face_protection=0.20, **_extra_kwargs):
        bus = dict(cinematrix_bus) if isinstance(cinematrix_bus, dict) else {}
        if isinstance(anatomy_dock, dict):
            bus['anatomy_dock'] = dict(anatomy_dock)
        active_dock = dict(anatomy_dock) if isinstance(anatomy_dock, dict) else dict(bus.get('anatomy_dock', {})) if isinstance(bus.get('anatomy_dock'), dict) else {}
        lat_seed_bus = dict(latent_video_audio.get('seed_bus', {})) if isinstance(latent_video_audio, dict) and isinstance(latent_video_audio.get('seed_bus'), dict) else {}
        merged_seed_bus = {**lat_seed_bus, **bus}
        master_seed = int(merged_seed_bus.get('canvas_seed', merged_seed_bus.get('master_seed', seed)) or seed)
        image_seed = int(merged_seed_bus.get('image_sampler_seed', master_seed) or master_seed)
        qwen_seed = int(merged_seed_bus.get('qwenvl_seed', master_seed) or master_seed)
        sync_all = bool(merged_seed_bus.get('sync_all_seeds', False)) or str(merged_seed_bus.get('seed_sync_mode', '')).lower().startswith('sync_all')
        mode_low = str(seed_mode or 'auto_from_bus_or_local').lower()
        if 'sync_with_master' in mode_low:
            eff_seed = master_seed
        elif 'sync_with_image' in mode_low:
            eff_seed = image_seed
        elif 'sync_with_qwenvl' in mode_low:
            eff_seed = qwen_seed
        elif 'use_local' in mode_low:
            eff_seed = int(seed)
        else:
            eff_seed = master_seed if sync_all or int(seed) == 0 else int(seed)
        tier_prof = dict(bus.get('hardware_tier_profile', {})) if isinstance(bus.get('hardware_tier_profile'), dict) else {}
        sw_suno_off_07 = bool(bus.get('bypass_suno_music', False)) or (isinstance(latent_video_audio, dict) and bool(latent_video_audio.get('bypass_suno_music', False)))
        cand_suno_raw = bus.get('suno_music_studio') or (latent_video_audio.get('suno_music_studio') if isinstance(latent_video_audio, dict) else None)
        has_active_suno_07 = (not sw_suno_off_07) and isinstance(cand_suno_raw, dict) and bool(cand_suno_raw.get('active', False))
        aud_mode = str(bus.get('audio_soundtrack_mode') or (latent_video_audio.get('audio_soundtrack_mode') if isinstance(latent_video_audio, dict) else '') or '').strip().lower()
        is_explicit_speech_bgm_07 = aud_mode.startswith('sfx_speech_and_bgm_underlay')
        is_suno_bypassed = sw_suno_off_07 or (
            (bool(bus.get('suno_bypassed', False)) or (isinstance(latent_video_audio, dict) and bool(latent_video_audio.get('suno_bypassed', False))))
            and not has_active_suno_07
            and not aud_mode.startswith(('bgm_with_vocals', 'instrumental_bgm', 'sfx_speech_and_bgm_underlay', 'auto'))
        )
        suno_cfg = dict(cand_suno_raw) if (has_active_suno_07 and not is_suno_bypassed) else None
        s_mod_07 = str((suno_cfg or {}).get('audio_modality', '')).upper()
        s_is_speech_or_ref_07 = (s_mod_07 == 'SPOKEN_WORD') or bool((suno_cfg or {}).get('is_reference_video_audio', False))
        s_wired_07 = (not is_suno_bypassed) and bool(bus.get('suno_wired_active', False) or (latent_video_audio.get('suno_wired_active', False) if isinstance(latent_video_audio, dict) else False) or (suno_cfg or {}).get('suno_wired_active', False))
        _suno_bgm_underlay_07 = bool(
            (not sw_suno_off_07)
            and (not s_is_speech_or_ref_07)
            and (
                is_explicit_speech_bgm_07
                or bool(bus.get('bgm_underlay_mix_mode', False))
                or (isinstance(latent_video_audio, dict) and bool(latent_video_audio.get('bgm_underlay_mix_mode', False)))
                or bool((suno_cfg or {}).get('bgm_underlay_mix_mode', False))
            )
        )
        suno_mode_disallows_music = (
            (not _suno_bgm_underlay_07)
            and (
                (aud_mode.startswith('sfx_only') and not s_is_speech_or_ref_07 and not s_wired_07)
                or ((aud_mode.startswith('sfx_and_speech') or ('no_music' in aud_mode and not aud_mode.startswith('sfx_only'))) and not s_is_speech_or_ref_07 and not s_wired_07)
            )
        )
        if isinstance(suno_cfg, dict) and suno_cfg.get('active'):
            s_inst_07 = bool(suno_cfg.get('instrumental_only', False)) or s_mod_07 == 'INSTRUMENTAL_MUSIC'
            s_allows_bgm_07 = s_inst_07 or (not bool(suno_cfg.get('wants_lipsync', True))) or s_wired_07 or bool(suno_cfg.get('is_reference_video_audio', False)) or _suno_bgm_underlay_07
            if suno_mode_disallows_music or (aud_mode.startswith('instrumental_bgm') and not s_allows_bgm_07):
                suno_cfg = None
                is_suno_bypassed = True
                _suno_bgm_underlay_07 = False
            elif _suno_bgm_underlay_07:
                suno_cfg['wants_lipsync'] = False
                suno_cfg['bgm_underlay_mix_mode'] = True
                aud_mode = 'sfx_speech_and_bgm_underlay' if is_explicit_speech_bgm_07 else 'sfx_and_speech'
            elif aud_mode.startswith('instrumental_bgm'):
                suno_cfg['wants_lipsync'] = False
        if (not isinstance(suno_cfg, dict) or not suno_cfg.get('active')) and (not is_suno_bypassed):
            try:
                from ..EZ_ENGINES.engine_ez_12_cinematrix_suno_music_studio import resolve_or_preexecute_active_suno_packet
                resolved_suno = resolve_or_preexecute_active_suno_packet(bus)
                if isinstance(resolved_suno, dict) and resolved_suno.get('active'):
                    r_mod_07 = str(resolved_suno.get('audio_modality', '')).upper()
                    r_inst_07 = bool(resolved_suno.get('instrumental_only', False)) or r_mod_07 == 'INSTRUMENTAL_MUSIC'
                    r_allows_bgm_07 = r_inst_07 or (not bool(resolved_suno.get('wants_lipsync', True))) or bool(resolved_suno.get('suno_wired_active', False)) or bool(resolved_suno.get('is_reference_video_audio', False)) or _suno_bgm_underlay_07
                    if not (aud_mode.startswith('instrumental_bgm') and not r_allows_bgm_07):
                        suno_cfg = dict(resolved_suno)
                        suno_cfg['suno_wired_active'] = True
                        if _suno_bgm_underlay_07 and r_mod_07 != 'SPOKEN_WORD':
                            suno_cfg['wants_lipsync'] = False
                            suno_cfg['bgm_underlay_mix_mode'] = True
                            aud_mode = 'sfx_speech_and_bgm_underlay' if is_explicit_speech_bgm_07 else 'sfx_and_speech'
                        elif aud_mode.startswith('instrumental_bgm'):
                            suno_cfg['wants_lipsync'] = False
                        s_wired_07 = True
                        is_suno_bypassed = False
                        bus['suno_bypassed'] = False
                        bus['suno_wired_active'] = True
                        bus['suno_music_studio'] = dict(suno_cfg)
                        if r_mod_07 == 'SPOKEN_WORD':
                            aud_mode = 'sfx_and_speech'
                        elif (not _suno_bgm_underlay_07) and (aud_mode.startswith(('sfx_only', 'sfx_and_speech')) or ('no_music' in aud_mode)):
                            aud_mode = 'bgm_with_vocals' if bool(suno_cfg.get('wants_lipsync', False)) else 'instrumental_bgm'
            except Exception:
                pass
        if not isinstance(suno_cfg, dict) or not suno_cfg.get('active'):
            is_suno_bypassed = True
            _suno_bgm_underlay_07 = False
        if isinstance(latent_video_audio, dict):
            latent_video_audio = dict(latent_video_audio)
            if aud_mode:
                latent_video_audio['audio_soundtrack_mode'] = aud_mode
            latent_video_audio['suno_bypassed'] = bool(is_suno_bypassed)
            latent_video_audio['suno_wired_active'] = bool(s_wired_07 and not is_suno_bypassed)
            if isinstance(suno_cfg, dict) and suno_cfg.get('active') and not is_suno_bypassed:
                latent_video_audio['suno_music_studio'] = dict(suno_cfg)
                latent_video_audio['bgm_underlay_mix_mode'] = bool(_suno_bgm_underlay_07 or suno_cfg.get('bgm_underlay_mix_mode', False))
                if isinstance(latent_video_audio.get('ez_continuation_ctx'), dict):
                    latent_video_audio['ez_continuation_ctx']['suno_music_studio'] = dict(suno_cfg)
                    latent_video_audio['ez_continuation_ctx']['suno_wired_active'] = bool(s_wired_07)
                    latent_video_audio['ez_continuation_ctx']['bgm_underlay_mix_mode'] = bool(_suno_bgm_underlay_07 or suno_cfg.get('bgm_underlay_mix_mode', False))
            else:
                latent_video_audio.pop('suno_music_studio', None)
                latent_video_audio.pop('bgm_underlay_mix_mode', None)
        eff_h3_accel = str(blackwell_h3_acceleration or bus.get('blackwell_h3_acceleration') or BLACKWELL_H3_ACCELERATION_MODES[0]).strip()
        eff_hg_mode = str(token_hourglass_mode or bus.get('token_hourglass_mode') or TOKEN_HOURGLASS_MODES[0]).strip()
        eff_hg_face = float(hourglass_face_protection if hourglass_face_protection is not None else bus.get('hourglass_face_protection', 0.20))
        eff_ez17_hg_hint = str(bus.get('ez17_hourglass_pass_hint') or (latent_video_audio.get('ez17_hourglass_pass_hint') if isinstance(latent_video_audio, dict) else '') or '').strip().lower()
        resolved_a_vae_07 = (
            bus.get('audio_vae_obj')
            or (latent_video_audio.get('audio_vae_obj') if isinstance(latent_video_audio, dict) else None)
            or ((latent_video_audio.get('ez_continuation_ctx') or {}).get('audio_vae') if isinstance(latent_video_audio, dict) and isinstance(latent_video_audio.get('ez_continuation_ctx'), dict) else None)
        )
        (out_lat, ticket_str) = execute_temporal_chunked_sampling(model=active_video_model, positive=positive, negative=negative, latent_dict=latent_video_audio, seed=eff_seed, steps=steps, cfg=cfg, sampler_name=sampler_name, scheduler=scheduler, denoise=denoise, enable_latent_2x_upscale=enable_latent_2x_upscale, previous_latent_opt=previous_segment_latent, tier_profile=tier_prof, anatomy_cfg=active_dock, enable_nag=bool(enable_nag), nag_scale=float(nag_scale), nag_tau=float(nag_tau), nag_alpha=float(nag_alpha), blackwell_h3_acceleration=eff_h3_accel, token_hourglass_mode=eff_hg_mode, hourglass_face_protection=eff_hg_face, ez17_hourglass_pass_hint=eff_ez17_hg_hint)
        if isinstance(out_lat, dict):
            if aud_mode:
                out_lat['audio_soundtrack_mode'] = aud_mode
            out_lat['suno_bypassed'] = bool(is_suno_bypassed)
            out_lat['suno_wired_active'] = bool(s_wired_07 and not is_suno_bypassed)
            if isinstance(suno_cfg, dict) and suno_cfg.get('active') and not is_suno_bypassed:
                out_lat['suno_music_studio'] = dict(suno_cfg)
                out_lat['bgm_underlay_mix_mode'] = bool(_suno_bgm_underlay_07 or suno_cfg.get('bgm_underlay_mix_mode', False))
                bus['suno_music_studio'] = dict(suno_cfg)
                bus['suno_wired_active'] = bool(s_wired_07)
                bus['bgm_underlay_mix_mode'] = bool(_suno_bgm_underlay_07 or suno_cfg.get('bgm_underlay_mix_mode', False))
            else:
                out_lat.pop('suno_music_studio', None)
                out_lat.pop('bgm_underlay_mix_mode', None)
                bus.pop('suno_music_studio', None)
                bus.pop('bgm_underlay_mix_mode', None)
            prev_vmeta = dict(latent_video_audio.get('ez_vault_metadata', {})) if isinstance(latent_video_audio, dict) and isinstance(latent_video_audio.get('ez_vault_metadata'), dict) else {}
            m_vmeta = getattr(active_video_model, '_ez_video_model_meta', None) if active_video_model is not None else None
            if isinstance(m_vmeta, dict):
                for mk, mv in m_vmeta.items():
                    if mv and not prev_vmeta.get(mk):
                        prev_vmeta[mk] = mv
                    if mv and not bus.get(mk):
                        bus[mk] = mv
            prev_vmeta.update({
                'video_sampler_seed': int(eff_seed),
                'video_seed_mode': str(seed_mode),
                'video_steps': int(steps),
                'video_cfg': float(cfg),
                'video_nag_enabled': bool(enable_nag),
                'video_nag_scale': float(nag_scale),
                'video_nag_tau': float(nag_tau),
                'video_nag_alpha': float(nag_alpha),
                'video_sampler_name': str(sampler_name),
                'video_scheduler': str(scheduler),
                'video_denoise': float(denoise),
                'enable_latent_2x_upscale': bool(enable_latent_2x_upscale),
                'blackwell_h3_acceleration': eff_h3_accel,
                'token_hourglass_mode': eff_hg_mode,
                'hourglass_face_protection': float(eff_hg_face),
                'ez17_hourglass_pass_hint': eff_ez17_hg_hint,
                'canvas_seed': int(master_seed),
                'qwenvl_seed': int(qwen_seed),
                'image_sampler_seed': int(image_seed),
                'continuity_ticket': str(ticket_str),
            })
            for bk in ('video_model', 'active_video_unet', 'video_unet_fl2va', 'video_unet_ref2va', 'video_clip_name', 'video_clip_type', 'video_vae_name', 'audio_vae_name', 'active_video_loras', 'video_turbo_lora', 'turbo_video_strength', 'turbo_audio_strength', 'shift_video', 'shift_audio', 'active_image_unet', 'active_style_loras', 'krea2_image_prompt', 'h3_video_timeline_prompt', 'image_negative_prompt', 'video_negative_prompt', 'adaptive_negative_prompt', 'style_target', 'subject_1_age', 'keyframe_filename', 'krea2_saved_metadata'):
                if bus.get(bk) and not prev_vmeta.get(bk):
                    prev_vmeta[bk] = bus.get(bk)
            out_lat['ez_vault_metadata'] = prev_vmeta
        bus['suno_bypassed'] = bool(is_suno_bypassed)
        if aud_mode:
            bus['audio_soundtrack_mode'] = aud_mode
        bus['continuity_ticket'] = ticket_str
        bus['video_sampler_seed'] = int(eff_seed)
        bus['video_nag_enabled'] = bool(enable_nag)
        bus['video_nag_scale'] = float(nag_scale)
        bus['video_nag_tau'] = float(nag_tau)
        bus['video_nag_alpha'] = float(nag_alpha)
        bus['blackwell_h3_acceleration'] = eff_h3_accel
        bus['token_hourglass_mode'] = eff_hg_mode
        bus['hourglass_face_protection'] = float(eff_hg_face)
        synced_audio_07 = decode_ez07_synced_audio_output(out_lat, audio_vae=resolved_a_vae_07, bus=bus)
        bus['synced_audio'] = synced_audio_07
        return (out_lat, ticket_str, bus, synced_audio_07)
