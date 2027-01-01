# -*- coding: utf-8 -*-
from ..EZ_ENGINES.engine_ez_08_cinematrix_cinema_vault import list_dynamic_upscale_models, list_dynamic_1x_detailer_models, list_dynamic_rife_models, _resolve_vault_frame_rate, _resolve_vault_quality_crf, _resolve_ffmpeg_binary, _vault_gaussian_blur_2d, _vault_capsule_sdf_2d, _compute_vault_anatomy_zones, _render_vault_anatomy_preview, _apply_vault_frequency_polish, _decode_single_vae_chunk, _normalize_single_audio_tensor_to_np, _suppress_vocal_formant_chatter_in_sfx, _decode_audio_latent_to_wav, _encode_video_with_pyav, _encode_video_with_ffmpeg, _apply_real_upscale_model, _is_seedvr2_upscale_selection, _apply_seedvr2_temporal_upscaler, _execute_optical_flow_rife_interpolation, _resolve_vault_date_subfolder, decode_and_postprocess_cinema_stream, FRAME_RATE_PRESETS, QUALITY_CRF_PRESETS, VAULT_DATE_FOLDER_FORMAT_PRESETS, METADATA_SAVE_MODE_PRESETS, METADATA_STORAGE_PRESETS, CINEMA_AUDIO_MASTERING_PROFILES, _VAULT_KEYPOINT_CACHE
from ..EZ_ENGINES.engine_ez_multi_prompt_sequencer import (
    extract_and_save_last_frame_from_tensor,
    extract_character_frames_backward_from_tensor,
    extract_character_tags_from_prompt,
    load_or_init_project_manifest,
    record_scene_checkpoint,
)

import gc
import os
import shutil
import subprocess
import wave
from datetime import datetime
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
import torch
import folder_paths
import comfy.model_management
import comfy.utils

class EzCinematrixVaultAdapter:
    """Adapter handling VAE decoding, RIFE optical-flow interpolation, Neural Anatomy Frequency Skin Polish, and FFmpeg H.264/H.265/AV1 + Audio export."""

    @staticmethod
    def finalize_vault(sampled_video_latent, video_vae, frame_rate, enable_2x_frame_interpolation, enable_rtx_lanczos_2x, upscale_model_name, filename_prefix, save_frames_to_disk, codec='H.264', container='MP4', bit_depth='Auto', quality=18, pingpong=False, save_metadata='Save With Metadata (With_Metadata/)', date_folder_format='YYYY-MM-DD', save_first_and_last_frame=False, crop_to_audio=False, audio_codec='Auto', audio_bitrate='192k', enable_frequency_polish=False, skin_blur_radius=2.5, skin_texture_strength=1.06, skin_polish_opacity=0.55, rife_model='rife49.pth', rife_multiplier='2x', rife_strength=1.0, detailer_1x_model_name='None', audio_vae=None, anatomy_dock=None, cinematrix_bus=None, custom_frame_rate=24.0, custom_quality_crf=18, suno_audio=None, seedvr2_resolution=1080, seedvr2_batch_size=9, seedvr2_color_correction='wavelet', seedvr2_blocks_to_swap=-1, auto_download_missing_models=True, metadata_storage='Embedded + JSON & Text (.json + .txt)', cinema_audio_profile='Auto (Follow Prompt & Scene)', cinema_room_mix=0.55, **_extra_kwargs):
        bus = dict(cinematrix_bus) if isinstance(cinematrix_bus, dict) else {}
        dock_cfg = dict(anatomy_dock) if isinstance(anatomy_dock, dict) else dict(bus.get('anatomy_dock', {})) if isinstance(bus.get('anatomy_dock'), dict) else {}
        sat_str_08 = float(bus.get('color_saturation_strength', (sampled_video_latent.get('color_saturation_strength', 0.80) if isinstance(sampled_video_latent, dict) else 0.80)) or 0.80)
        style_08 = str(bus.get('style_target') or (sampled_video_latent.get('style_target') if isinstance(sampled_video_latent, dict) else '') or dock_cfg.get('style_target') or 'realism').strip()
        dock_cfg['color_saturation_strength'] = sat_str_08
        dock_cfg['style_target'] = style_08
        bus['anatomy_dock'] = dock_cfg
        bus_aud_mode = str(bus.get('audio_soundtrack_mode') or (sampled_video_latent.get('audio_soundtrack_mode') if isinstance(sampled_video_latent, dict) else '') or '').strip().lower()
        bus_req_aud_mode = str(bus.get('requested_audio_soundtrack_mode') or (sampled_video_latent.get('requested_audio_soundtrack_mode') if isinstance(sampled_video_latent, dict) else '') or '').strip().lower()
        sw_suno_off = bool(bus.get('bypass_suno_music', False)) or (isinstance(sampled_video_latent, dict) and bool(sampled_video_latent.get('bypass_suno_music', False)))
        bus_suno_cand = dict(bus.get('suno_music_studio', {})) if isinstance(bus.get('suno_music_studio'), dict) else {}
        lat_suno_cand = dict(sampled_video_latent.get('suno_music_studio', {})) if isinstance(sampled_video_latent, dict) and isinstance(sampled_video_latent.get('suno_music_studio'), dict) else {}
        lat_has_active_suno = (
            (not sw_suno_off)
            and isinstance(sampled_video_latent, dict)
            and (not bool(sampled_video_latent.get('suno_bypassed', False)))
            and (
                bool(lat_suno_cand.get('active'))
                or (
                    isinstance(sampled_video_latent.get('suno_direct_audio'), dict)
                    and isinstance(sampled_video_latent['suno_direct_audio'].get('waveform'), torch.Tensor)
                    and float(sampled_video_latent['suno_direct_audio']['waveform'].abs().max().item()) > 1e-04
                )
            )
        )
        bus_explicit_suno_off = (
            sw_suno_off
            or (isinstance(sampled_video_latent, dict) and bool(sampled_video_latent.get('suno_bypassed', False)))
            or (bool(bus.get('suno_bypassed', False)) and not lat_has_active_suno)
        )
        suno_wire_origin_08 = str(suno_audio.get('ez_audio_origin', '') or '').strip().lower() if isinstance(suno_audio, dict) else ''
        explicit_wire_suno = (
            (not sw_suno_off)
            and (suno_wire_origin_08 not in ('ez12_bgm_bypassed', 'ez17_silent_passthrough'))
            and isinstance(suno_audio, dict)
            and isinstance(suno_audio.get('waveform'), torch.Tensor)
            and float(suno_audio['waveform'].abs().max().item()) > 1e-04
        )
        eff_direct_aud = suno_audio if explicit_wire_suno else (sampled_video_latent.get('suno_direct_audio') if (isinstance(sampled_video_latent, dict) and isinstance(sampled_video_latent.get('suno_direct_audio'), dict) and isinstance(sampled_video_latent['suno_direct_audio'].get('waveform'), torch.Tensor)) else (bus.get('suno_direct_audio') if (isinstance(bus.get('suno_direct_audio'), dict) and isinstance(bus['suno_direct_audio'].get('waveform'), torch.Tensor)) else None))
        has_direct_suno = (explicit_wire_suno) or ((not bus_explicit_suno_off) and isinstance(eff_direct_aud, dict) and isinstance(eff_direct_aud.get('waveform'), torch.Tensor) and float(eff_direct_aud['waveform'].abs().max().item()) > 1e-04)
        is_suno_bypassed = False if explicit_wire_suno else bus_explicit_suno_off
        if is_suno_bypassed:
            raw_suno_cfg = {}
        elif bus_suno_cand.get('active'):
            raw_suno_cfg = bus_suno_cand
        elif lat_suno_cand.get('active'):
            raw_suno_cfg = lat_suno_cand
        else:
            raw_suno_cfg = bus_suno_cand if bus_suno_cand else lat_suno_cand
        suno_mod_08 = str(raw_suno_cfg.get('audio_modality', '')).upper()
        suno_is_inst = bool(raw_suno_cfg.get('instrumental_only', False)) or suno_mod_08 == 'INSTRUMENTAL_MUSIC'
        suno_ref_auth_08 = bool(raw_suno_cfg.get('is_reference_video_audio', False)) and (
            bool(raw_suno_cfg.get('explicit_ref_audio_authorized', False))
            or not bus_aud_mode.startswith(('sfx_only', 'instrumental_bgm'))
        )
        suno_is_speech_or_ref = (suno_mod_08 == 'SPOKEN_WORD') or suno_ref_auth_08
        suno_wired_08 = (not is_suno_bypassed) and bool(bus.get('suno_wired_active', False) or (sampled_video_latent.get('suno_wired_active', False) if isinstance(sampled_video_latent, dict) else False) or raw_suno_cfg.get('suno_wired_active', False))
        suno_allows_bgm_08 = suno_is_inst or (not bool(raw_suno_cfg.get('wants_lipsync', True))) or suno_wired_08 or suno_ref_auth_08 or explicit_wire_suno
        suno_perf_low_08 = str(raw_suno_cfg.get('performance_mode', '') or '').strip().lower()
        revoice_active_08_adp = bool(
            bus.get('revoice_timbre_swap_active', False)
            or raw_suno_cfg.get('revoice_timbre_swap_active', False)
            or (isinstance(sampled_video_latent, dict) and sampled_video_latent.get('revoice_timbre_swap_active', False))
        )
        bgm_underlay_08 = bool(
            (not is_suno_bypassed)
            and (not bool(raw_suno_cfg.get('suno_bgm_bypassed', False)))
            and (raw_suno_cfg.get('active') or has_direct_suno)
            and (not suno_is_speech_or_ref)
            and (
                bool(bus.get('bgm_underlay_mix_mode', False))
                or bool(raw_suno_cfg.get('bgm_underlay_mix_mode', False))
                or bool(sampled_video_latent.get('bgm_underlay_mix_mode', False) if isinstance(sampled_video_latent, dict) else False)
                or bus_aud_mode.startswith('sfx_speech_and_bgm_underlay')
                or bus_req_aud_mode.startswith('sfx_speech_and_bgm_underlay')
                or (
                    revoice_active_08_adp
                    and (suno_is_inst or ('cinematic_story_soundtrack' in suno_perf_low_08) or ('mood & pacing' in suno_perf_low_08) or (not bool(raw_suno_cfg.get('wants_lipsync', True))) or explicit_wire_suno)
                )
                or (
                    (bus_aud_mode.startswith('sfx_and_speech') or ('no_music' in bus_aud_mode and not bus_aud_mode.startswith('sfx_only')))
                    and (suno_is_inst or ('cinematic_story_soundtrack' in suno_perf_low_08) or ('mood & pacing' in suno_perf_low_08) or (not bool(raw_suno_cfg.get('wants_lipsync', True))) or explicit_wire_suno)
                )
            )
        )
        aud_forbids_suno = (
            (bool(raw_suno_cfg.get('is_reference_video_audio', False)) and not suno_ref_auth_08 and not explicit_wire_suno)
            or (bus_aud_mode.startswith('sfx_only') and not suno_is_speech_or_ref and not suno_wired_08 and not explicit_wire_suno)
            or ((bus_aud_mode.startswith('sfx_and_speech') or ('no_music' in bus_aud_mode and not bus_aud_mode.startswith('sfx_only'))) and not suno_is_speech_or_ref and not suno_wired_08 and not explicit_wire_suno and not bgm_underlay_08)
        )
        aud_rejects_vocal_suno = bus_aud_mode.startswith('instrumental_bgm') and (not suno_allows_bgm_08)
        skip_suno_mux = is_suno_bypassed or aud_forbids_suno or aud_rejects_vocal_suno or (not raw_suno_cfg.get('active') and not has_direct_suno)
        if skip_suno_mux and not explicit_wire_suno:
            has_direct_suno = False
        suno_cfg = {} if skip_suno_mux else raw_suno_cfg
        if isinstance(sampled_video_latent, dict):
            sampled_video_latent = dict(sampled_video_latent)
            sampled_video_latent['bgm_underlay_mix_mode'] = bool(bgm_underlay_08 and not skip_suno_mux)
            if bgm_underlay_08 and not skip_suno_mux:
                sampled_video_latent['audio_soundtrack_mode'] = 'sfx_and_speech'
            elif suno_cfg.get('active') or has_direct_suno:
                if suno_mod_08 == 'SPOKEN_WORD' or (suno_ref_auth_08 and not bus_aud_mode.startswith('bgm_with_vocals')):
                    sampled_video_latent['audio_soundtrack_mode'] = 'sfx_and_speech'
                elif suno_is_inst or bus_aud_mode.startswith('instrumental_bgm'):
                    sampled_video_latent['audio_soundtrack_mode'] = 'instrumental_bgm'
                else:
                    sampled_video_latent['audio_soundtrack_mode'] = 'bgm_with_vocals'
            else:
                sampled_video_latent['audio_soundtrack_mode'] = bus_aud_mode or 'sfx_only'
            if skip_suno_mux or (not suno_cfg.get('active') and not has_direct_suno):
                sampled_video_latent.pop('suno_music_studio', None)
                sampled_video_latent.pop('suno_direct_audio', None)
            else:
                if suno_cfg.get('active'):
                    sampled_video_latent['suno_music_studio'] = suno_cfg
                if has_direct_suno:
                    sampled_video_latent['suno_direct_audio'] = eff_direct_aud
        tier_prof = dict(bus.get('hardware_tier_profile', {})) if isinstance(bus.get('hardware_tier_profile'), dict) else {}
        eff_fps = _resolve_vault_frame_rate(frame_rate, custom_frame_rate)
        lat_fps = float(sampled_video_latent.get('frame_rate', 0.0) or bus.get('frame_rate', 0.0) or 0.0) if isinstance(sampled_video_latent, dict) else float(bus.get('frame_rate', 0.0) or 0.0)
        if lat_fps > 1.0 and str(frame_rate).strip().lower() != 'custom' and abs(eff_fps - 24.0) < 0.01 and abs(lat_fps - eff_fps) > 0.5:
            eff_fps = lat_fps
        eff_crf = _resolve_vault_quality_crf(quality, custom_quality_crf)
        v_fsm = getattr(video_vae, 'first_stage_model', video_vae)
        a_fsm = getattr(audio_vae, 'first_stage_model', audio_vae) if audio_vae is not None else None
        v_is_aud = 'audio' in (str(getattr(v_fsm, '__class__', type(v_fsm)).__name__) + '.' + str(getattr(v_fsm, '__class__', type(v_fsm)).__module__)).lower()
        a_is_aud = 'audio' in (str(getattr(a_fsm, '__class__', type(a_fsm)).__name__) + '.' + str(getattr(a_fsm, '__class__', type(a_fsm)).__module__)).lower() if a_fsm is not None else False
        if v_is_aud:
            if audio_vae is not None and (not a_is_aud):
                print('[EZ-VAULT] 🔄 Detekterade korskopplade VAE-kablar (video_vae <-> audio_vae) i EZ [08] — växlar automatiskt!')
                (video_vae, audio_vae) = (audio_vae, video_vae)
            else:
                bus_v_vae = bus.get('video_vae_obj') or (sampled_video_latent.get('video_vae_obj') if isinstance(sampled_video_latent, dict) else None)
                if bus_v_vae is not None:
                    print('[EZ-VAULT] 🛡️ Detekterade MiniMaxH3AudioVAE på video_vae-ingången i EZ [08] — återställer rätt MiniMaxH3VideoVAE automatiskt!')
                    if audio_vae is None or not a_is_aud:
                        audio_vae = video_vae
                    video_vae = bus_v_vae
        if audio_vae is None or not ('audio' in (str(getattr(getattr(audio_vae, 'first_stage_model', audio_vae), '__class__', type(audio_vae)).__name__)).lower()):
            bus_a_vae = bus.get('audio_vae_obj') or (sampled_video_latent.get('audio_vae_obj') if isinstance(sampled_video_latent, dict) else None)
            if bus_a_vae is not None:
                audio_vae = bus_a_vae
        vae_vmeta = getattr(video_vae, '_ez_video_model_meta', None) or getattr(audio_vae, '_ez_video_model_meta', None)
        if isinstance(vae_vmeta, dict):
            for vk, vv in vae_vmeta.items():
                if vv and not bus.get(vk):
                    bus[vk] = vv
        vault_meta_from_bus = {
            k: bus[k]
            for k in (
                'video_model',
                'active_video_unet',
                'video_unet_fl2va',
                'video_unet_ref2va',
                'video_clip_name',
                'video_clip_type',
                'video_vae_name',
                'audio_vae_name',
                'active_video_loras',
                'video_turbo_lora',
                'turbo_video_strength',
                'turbo_audio_strength',
                'shift_video',
                'shift_audio',
                'active_image_unet',
                'active_style_loras',
                'krea2_image_prompt',
                'h3_video_timeline_prompt',
                'image_negative_prompt',
                'video_negative_prompt',
                'adaptive_negative_prompt',
                'style_target',
                'subject_1_age',
                'canvas_seed',
                'qwenvl_seed',
                'image_sampler_seed',
                'video_sampler_seed',
                'video_steps',
                'video_cfg',
                'video_sampler_name',
                'video_scheduler',
                'video_denoise',
                'keyframe_filename',
                'krea2_saved_metadata',
            )
            if k in bus and bus[k] is not None
        }
        hidden_prompt_08 = _extra_kwargs.get('comfy_prompt') if _extra_kwargs.get('comfy_prompt') is not None else _extra_kwargs.get('prompt')
        hidden_extra_png_08 = _extra_kwargs.get('extra_pnginfo')
        hidden_uid_08 = _extra_kwargs.get('unique_id')
        (frames_out, fps_out, path_out, ui_images, anatomy_preview, synced_audio_out) = decode_and_postprocess_cinema_stream(sampled_video_latent=sampled_video_latent, video_vae=video_vae, frame_rate=eff_fps, enable_2x_frame_interpolation=enable_2x_frame_interpolation, enable_rtx_lanczos_2x=enable_rtx_lanczos_2x, filename_prefix=filename_prefix, save_frames_to_disk=save_frames_to_disk, tier_profile=tier_prof, audio_vae=audio_vae, codec=codec, container=container, bit_depth=bit_depth, quality=eff_crf, pingpong=pingpong, save_metadata=save_metadata, date_folder_format=date_folder_format, save_first_and_last_frame=save_first_and_last_frame, crop_to_audio=crop_to_audio, audio_codec=audio_codec, audio_bitrate=audio_bitrate, enable_frequency_polish=enable_frequency_polish, skin_blur_radius=skin_blur_radius, skin_texture_strength=skin_texture_strength, skin_polish_opacity=skin_polish_opacity, dock_cfg=dock_cfg, custom_frame_rate=custom_frame_rate, custom_quality_crf=custom_quality_crf, upscale_model_name=upscale_model_name, rife_model=rife_model, rife_multiplier=rife_multiplier, rife_strength=rife_strength, detailer_1x_model_name=detailer_1x_model_name, vault_metadata=vault_meta_from_bus, seedvr2_resolution=seedvr2_resolution, seedvr2_batch_size=seedvr2_batch_size, seedvr2_color_correction=seedvr2_color_correction, seedvr2_blocks_to_swap=seedvr2_blocks_to_swap, auto_download_missing_models=auto_download_missing_models, metadata_storage=metadata_storage, cinema_audio_profile=cinema_audio_profile, cinema_room_mix=cinema_room_mix, return_synced_audio=True, comfy_prompt=hidden_prompt_08, extra_pnginfo=hidden_extra_png_08, unique_id=hidden_uid_08)
        last_frame_png_08 = ''
        staged_inp_08 = ''
        char_frames_08 = {}
        char_bank_08 = {}
        try:
            temp_lf_dir = Path(folder_paths.get_temp_directory())
            lf_name = f"EZ_LastFrame_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')[:19]}.png"
            last_frame_png_08 = extract_and_save_last_frame_from_tensor(frames_out, temp_lf_dir / lf_name)
            seq_pid_08 = str(bus.get('sequencer_project_id') or '').strip()
            seq_sid_08 = str(bus.get('sequencer_scene_id') or '').strip()
            if seq_pid_08 and seq_sid_08:
                raw_scene_p_08 = str(bus.get('raw_user_scene_input') or bus.get('user_scene_input') or '')
                tag_meta_08 = extract_character_tags_from_prompt(raw_scene_p_08)
                existing_bank_08 = {}
                try:
                    _, _cur_m_08 = load_or_init_project_manifest(seq_pid_08)
                    existing_bank_08 = _cur_m_08.get('character_bank') if isinstance(_cur_m_08.get('character_bank'), dict) else {}
                except Exception:
                    existing_bank_08 = {}
                slot2_seed_08 = ''
                try:
                    omni_b_08 = bus.get('omni_references') if isinstance(bus.get('omni_references'), dict) else {}
                    s2_fn_08 = str(omni_b_08.get('slot2_person_filename') or omni_b_08.get('slot1_master_filename') or '').strip()
                    if s2_fn_08 and s2_fn_08.lower() != 'none':
                        cand_s2_08 = Path(folder_paths.get_input_directory()) / s2_fn_08
                        if cand_s2_08.is_file():
                            slot2_seed_08 = str(cand_s2_08)
                except Exception:
                    slot2_seed_08 = ''
                if tag_meta_08.get('active_characters'):
                    char_frames_08 = extract_character_frames_backward_from_tensor(
                        frames_bhwc=frames_out,
                        out_dir=temp_lf_dir,
                        project_id=seq_pid_08,
                        scene_id=seq_sid_08,
                        active_characters=tag_meta_08.get('active_characters'),
                        existing_character_bank=existing_bank_08,
                        character_labels=tag_meta_08.get('character_labels'),
                        seed_slot2_image_path=slot2_seed_08,
                        fps=float(fps_out or 24.0),
                    )
                ckpt_08 = record_scene_checkpoint(
                    project_id=seq_pid_08,
                    scene_id=seq_sid_08,
                    scene_index=int(bus.get('sequencer_scene_index') or 1),
                    prompt=raw_scene_p_08,
                    video_path=str(path_out or ''),
                    last_frame_path=last_frame_png_08,
                    duration_sec=float(bus.get('ez02_story_duration_seconds') or 0.0),
                    seed=int(bus.get('video_sampler_seed') or bus.get('canvas_seed') or 0),
                    character_frames=char_frames_08,
                    active_characters=tag_meta_08.get('active_characters'),
                    seed_slot2_image_path=slot2_seed_08,
                )
                staged_inp_08 = str((ckpt_08.get('scene') or {}).get('staged_input_name') or '')
                char_bank_08 = ckpt_08.get('character_bank') if isinstance(ckpt_08.get('character_bank'), dict) else {}
        except Exception:
            pass
        if isinstance(ui_images, list) and len(ui_images) > 0 and isinstance(ui_images[0], dict):
            ui_images[0]['video_path'] = str(path_out or '')
            if last_frame_png_08:
                ui_images[0]['last_frame_path'] = last_frame_png_08
            if staged_inp_08:
                ui_images[0]['staged_input_name'] = staged_inp_08
            if char_bank_08:
                ui_images[0]['character_bank'] = char_bank_08
        bus.update({'final_fps': fps_out, 'last_saved_path': path_out, 'last_frame_path': last_frame_png_08, 'sequencer_staged_input_name': staged_inp_08, 'sequencer_character_bank': char_bank_08, 'upscale_model_selected': upscale_model_name, 'seedvr2_active': _is_seedvr2_upscale_selection(upscale_model_name), 'detailer_1x_model_selected': detailer_1x_model_name, 'rife_model': rife_model, 'rife_multiplier': rife_multiplier, 'rife_strength': float(rife_strength), 'vault_codec': codec, 'vault_container': container, 'vault_quality': int(eff_crf), 'date_folder_format': date_folder_format, 'vault_metadata_mode': str(save_metadata), 'vault_metadata_storage': str(metadata_storage), 'cinema_audio_profile': str(cinema_audio_profile), 'cinema_room_mix': float(cinema_room_mix), 'synced_audio': synced_audio_out})
        return {'ui': {'ez_video': ui_images, 'gifs': ui_images}, 'result': (frames_out, fps_out, path_out, bus, anatomy_preview, synced_audio_out)}
