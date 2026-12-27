# -*- coding: utf-8 -*-
from ..EZ_ADAPTERS.adapter_ez_13_cinematrix_omni_reference_loader import (
    EzCinematrixOmniReferenceLoaderAdapter,
    SLOT1_FOCUS_MODES,
    SLOT1_INPAINT_MODES,
    SLOT2_FOCUS_MODES,
    SLOT3_FOCUS_MODES,
    SLOT4_FOCUS_MODES,
    SLOT5_FOCUS_MODES,
    SLOT5_DURATION_MODES,
    SLOT5_REF_VIDEO_COMBINE_MODES,
    TARGET_FORMAT_MODES,
    list_comfy_input_images,
    list_comfy_input_videos,
    H3_REFPACK_ROLE_FILTERS,
    H3_REFPACK_STEP_CURVES,
    list_h3_refpacks,
)


class EZCinematrixOmniReferenceLoader:
    """EZ [13] Cinematrix Omni-Reference Load Image & Control Studio — Freemium v1.0.
    Unified 5-Slot Reference Image & Video Loader with neural KeypointRCNN 17-joint pose + Sobel/DoG maps,
    BiRefNet/MaskRCNN/PNG-alpha foreground matting, ReActor ONNX + Krea2 ADetailer identity routing,
    pure Qwen3-VL outfit & environment guidance, neural-first DepthAnything/MiDaS depth maps,
    3D-VAE Latent Motion Capture Reference Video, and BExplains-Compatible Multi-Slot RefPacks."""

    @classmethod
    def INPUT_TYPES(cls):
        input_files = list_comfy_input_images(include_none=True)
        video_files = list_comfy_input_videos(include_none=True)
        refpack_files = list_h3_refpacks(include_none=True)
        return {
            'required': {
                'rubrik_slot_1': (
                    [
                        '═══ 🎯 [1] MAIN IMAGE / INPAINT / KEYPOINT-17J / CANNY / MATTE ═══',
                        '═══ 🎯 [1] MAIN IMAGE / INPAINT / POSE / CANNY / TEMPORALNET ═══',
                    ],
                    {'default': '═══ 🎯 [1] MAIN IMAGE / INPAINT / KEYPOINT-17J / CANNY / MATTE ═══'},
                ),
                'slot1_master_image': (input_files, {'image_upload': True}),
                'slot1_focus_mode': (SLOT1_FOCUS_MODES, {'default': SLOT1_FOCUS_MODES[0]}),
                'slot1_strength': ('FLOAT', {'default': 1.0, 'min': -100.0, 'max': 100.0, 'step': 0.05}),
                'slot1_inpaint_mask_mode': (SLOT1_INPAINT_MODES, {'default': SLOT1_INPAINT_MODES[0]}),
                'slot1_feather_radius': ('FLOAT', {'default': 12.0, 'min': 0.0, 'max': 500.0, 'step': 1.0}),
                'rubrik_slot_2': (
                    [
                        '═══ 👤 [2] PERSON / REACTOR ONNX / KREA2 ADETAILER FACE-PASS ═══',
                        '═══ 👤 [2] PERSON / REACTOR FACE-ID / ADETAILER / LIVEPORTRAIT ═══',
                    ],
                    {'default': '═══ 👤 [2] PERSON / REACTOR ONNX / KREA2 ADETAILER FACE-PASS ═══'},
                ),
                'slot2_person_image': (input_files, {'default': 'None'}),
                'slot2_focus_mode': (SLOT2_FOCUS_MODES, {'default': SLOT2_FOCUS_MODES[0]}),
                'slot2_identity_strength': ('FLOAT', {'default': 1.0, 'min': -100.0, 'max': 100.0, 'step': 0.05}),
                'slot2_adetailer_denoise': ('FLOAT', {'default': 0.32, 'min': 0.05, 'max': 0.85, 'step': 0.01}),
                'rubrik_slot_3': (
                    [
                        '═══ 👗 [3] OUTFIT / QWEN3-VL OUTFIT & MATERIAL GUIDE (ZERO COLLAGE) ═══',
                        '═══ 👗 [3] OUTFIT / OOTDIFFUSION / LAYERDIFFUSION GARMENT ═══',
                    ],
                    {'default': '═══ 👗 [3] OUTFIT / QWEN3-VL OUTFIT & MATERIAL GUIDE (ZERO COLLAGE) ═══'},
                ),
                'slot3_clothing_image': (input_files, {'default': 'None'}),
                'slot3_focus_mode': (SLOT3_FOCUS_MODES, {'default': SLOT3_FOCUS_MODES[0]}),
                'slot3_ootd_strength': ('FLOAT', {'default': 0.95, 'min': -100.0, 'max': 100.0, 'step': 0.05}),
                'slot3_preserve_neck_and_hands': ('BOOLEAN', {'default': True}),
                'rubrik_slot_4': (
                    [
                        '═══ 🌆 [4] BACKGROUND / DEPTH-ANYTHING / MIDAS / VLM ENVIRONMENT GUIDE ═══',
                        '═══ 🌆 [4] BACKGROUND / DEPTH-ANYTHING / MIDAS / CONTROLNET TILE ═══',
                    ],
                    {'default': '═══ 🌆 [4] BACKGROUND / DEPTH-ANYTHING / MIDAS / VLM ENVIRONMENT GUIDE ═══'},
                ),
                'slot4_background_image': (input_files, {'default': 'None'}),
                'slot4_focus_mode': (SLOT4_FOCUS_MODES, {'default': SLOT4_FOCUS_MODES[0]}),
                'slot4_depth_and_tile_strength': ('FLOAT', {'default': 0.90, 'min': -100.0, 'max': 100.0, 'step': 0.05}),
                'slot4_horizon_relight_match': ('FLOAT', {'default': 0.55, 'min': -100.0, 'max': 100.0, 'step': 0.05}),
                'rubrik_slot_5': (
                    ['═══ 🎬 [5] REFERENCE VIDEO / MOTION CAPTURE & KINETIC GUIDE ═══'],
                    {'default': '═══ 🎬 [5] REFERENCE VIDEO / MOTION CAPTURE & KINETIC GUIDE ═══'},
                ),
                'slot5_reference_video': (video_files, {'default': 'None', 'tooltip': 'Select a reference video (.mp4, .mkv, .webp, .mov, .webm, .gif) from ComfyUI/input or ComfyUI/output to drive character motion (MoCap). Routed automatically via cinematrix_bus to EZ [06]!'}),
                'slot5_start_offset_sec': ('FLOAT', {'default': 0.0, 'min': 0.0, 'max': 86400.0, 'step': 0.5, 'tooltip': 'Start offset in seconds inside the reference video (.mp4, .mkv, .webp) where motion and audio extraction begins (just like Suno start offset).'}),
                'slot5_duration_mode': (SLOT5_DURATION_MODES, {'default': SLOT5_DURATION_MODES[0], 'tooltip': 'Controls how many seconds are read from the reference video. Default: Follow Master Duration [02] / [06] automatically!'}),
                'slot5_duration_seconds': ('FLOAT', {'default': 0.0, 'min': 0.0, 'max': 86400.0, 'step': 0.5, 'tooltip': '0.0 = Follow Master Duration [02] / [06] automatically! Enter seconds (>0) to manually control reference clip length in seconds instead of frames.'}),
                'slot5_focus_mode': (SLOT5_FOCUS_MODES, {'default': SLOT5_FOCUS_MODES[0]}),
                'slot5_motion_strength': ('FLOAT', {'default': 0.65, 'min': -100.0, 'max': 100.0, 'step': 0.05, 'tooltip': 'Controls how strongly the reference video drives 5D motion vectors in EZ [06] & EZ [07].'}),
                'target_width': ('INT', {'default': 1248, 'min': 64, 'max': 16384, 'step': 16}),
                'target_height': ('INT', {'default': 832, 'min': 64, 'max': 16384, 'step': 16}),
            },
            'optional': {
                'opt_slot1_image': ('IMAGE',),
                'opt_slot1_mask': ('MASK',),
                'opt_slot2_person': ('IMAGE',),
                'opt_slot3_clothing': ('IMAGE',),
                'opt_slot4_background': ('IMAGE',),
                'opt_slot5_video': ('IMAGE',),
                'opt_slot5_video_2': ('IMAGE',),
                'opt_slot5_video_3': ('IMAGE',),
                'opt_slot5_video_4': ('IMAGE',),
                'cinematrix_bus': ('MINIMAX_GUIDE',),
                'slot5_reference_video_2': (
                    video_files,
                    {
                        'default': 'None',
                        'tooltip': 'Optional 2nd reference video clip stitched into Slot #5 motion guide (great for long-form multi-clip choreography).',
                    },
                ),
                'slot5_reference_video_3': (
                    video_files,
                    {
                        'default': 'None',
                        'tooltip': 'Optional 3rd reference video clip stitched into Slot #5 motion guide.',
                    },
                ),
                'slot5_reference_video_4': (
                    video_files,
                    {
                        'default': 'None',
                        'tooltip': 'Optional 4th reference video clip stitched into Slot #5 motion guide.',
                    },
                ),
                'slot5_ref_video_paths': (
                    'STRING',
                    {
                        'default': '',
                        'multiline': True,
                        'tooltip': 'Optional extra reference video file paths or folder path (one per line) to stitch sequentially into Slot #5 alongside your primary reference video.',
                    },
                ),
                'slot5_ref_video_combine_mode': (
                    SLOT5_REF_VIDEO_COMBINE_MODES,
                    {
                        'default': SLOT5_REF_VIDEO_COMBINE_MODES[0],
                        'tooltip': 'Controls how multiple Slot #5 reference videos are stitched across your master timeline.',
                    },
                ),
                'slot5_timeline_entry_sec': (
                    'FLOAT',
                    {
                        'default': 0.0,
                        'min': 0.0,
                        'max': 86400.0,
                        'step': 0.5,
                        'tooltip': 'Timestamp in the master video (seconds) where the reference video [5] action/motion enters (0.0 = from the start; e.g. 10.0 = normal speech/vocals 0-10s then the reference action enters at 10s).',
                    },
                ),
                'h3_refpack_file': (
                    refpack_files,
                    {
                        'default': 'None',
                        'tooltip': 'BExplains-Compatible RefPack (.safetensors from models/refpacks/ or legacy models/refmods/). Loads multi-slot character/outfit/location/item/style/voice latents into MiniMax-H3 without LoRA training. Build new packs with EZ [15] RefPack Builder.',
                    },
                ),
                'h3_refpack_role_filter': (
                    H3_REFPACK_ROLE_FILTERS,
                    {
                        'default': 'ALL',
                        'tooltip': 'Filter which roles inside a multi-slot RefPack are injected (ALL, character, character+voice, character+outfit, outfit, location, item, style, audio). Combine freely with the individual h3_refpack_use_* toggles below.',
                    },
                ),
                'h3_refpack_use_character': (
                    'BOOLEAN',
                    {
                        'default': True,
                        'tooltip': 'Enable/disable character & subject identity slots from the active RefPack across RGB hydration (EZ [02]/[04]) and 5D MiniMax-H3 latent conditioning (EZ [06]/[07]).',
                    },
                ),
                'h3_refpack_use_outfit': (
                    'BOOLEAN',
                    {
                        'default': True,
                        'tooltip': 'Enable/disable outfit/wardrobe slots from the active RefPack. Turn OFF to change clothes freely via text prompt or Slot #3 while keeping character, location, and voice locked.',
                    },
                ),
                'h3_refpack_use_location': (
                    'BOOLEAN',
                    {
                        'default': True,
                        'tooltip': 'Enable/disable location/background environment slots from the active RefPack. Turn OFF to place your character in a new setting via text prompt or Slot #4.',
                    },
                ),
                'h3_refpack_use_item': (
                    'BOOLEAN',
                    {
                        'default': True,
                        'tooltip': 'Enable/disable prop/item slots from the active RefPack.',
                    },
                ),
                'h3_refpack_use_style': (
                    'BOOLEAN',
                    {
                        'default': True,
                        'tooltip': 'Enable/disable visual style/aesthetic slots from the active RefPack.',
                    },
                ),
                'h3_refpack_use_voice': (
                    'BOOLEAN',
                    {
                        'default': True,
                        'tooltip': 'Enable/disable voice/audio reference latents from the active RefPack in MiniMax-H3 audio-visual generation.',
                    },
                ),
                'h3_refpack_disabled_slots': (
                    'STRING',
                    {
                        'default': '',
                        'multiline': False,
                        'tooltip': 'Optional comma-separated slot labels or keys to mute individually inside multi-character RefPacks (e.g. "character_2, character_3" to keep only character_1 active).',
                    },
                ),
                'h3_refpack_strength': (
                    'FLOAT',
                    {
                        'default': 1.0,
                        'min': 0.0,
                        'max': 1.5,
                        'step': 0.05,
                        'tooltip': 'Blur-based RefPack strength (0.0-1.5). Below 1.0 softens latents smoothly via Gaussian blur with zero color/contrast collapse.',
                    },
                ),
                'h3_refpack_copies': (
                    'INT',
                    {
                        'default': 1,
                        'min': 1,
                        'max': 4,
                        'step': 1,
                        'tooltip': 'Attention-buffer copy count (1-4). More copies tighten character/identity lock in MiniMax-H3.',
                    },
                ),
                'h3_refpack_b_file': (
                    refpack_files,
                    {
                        'default': 'None',
                        'tooltip': 'Optional second RefPack (B) for A/B axis blending together with h3_refpack_axis.',
                    },
                ),
                'h3_refpack_axis': (
                    'FLOAT',
                    {
                        'default': 0.0,
                        'min': -1.0,
                        'max': 1.0,
                        'step': 0.05,
                        'tooltip': 'A/B blend when h3_refpack_b_file is selected: -1.0 = 100% Pack A, 0.0 = 50/50 mix, +1.0 = 100% Pack B.',
                    },
                ),
                'h3_refpack_step_curve': (
                    H3_REFPACK_STEP_CURVES,
                    {
                        'default': 'constant',
                        'tooltip': 'Step schedule (start_percent/end_percent or decay_3stage) controlling when RefPack latents anchor sampling.',
                    },
                ),
                'h3_refpack_prompt_hint': (
                    'STRING',
                    {
                        'default': '',
                        'multiline': False,
                        'tooltip': 'Optional prompt hint override prepended when this RefPack is active (leave empty to use the hint stored inside the RefPack metadata).',
                    },
                ),
                'target_format_mode': (
                    TARGET_FORMAT_MODES,
                    {
                        'default': TARGET_FORMAT_MODES[0],
                        'tooltip': 'Auto Format automatically detects portrait/landscape/square aspect ratio from Slot 1 (or Slot 5 video) so your image is never cropped or stretched. Switch to Manual to force target_width × target_height.',
                    },
                ),
            },
        }

    @classmethod
    def VALIDATE_INPUTS(cls, **kwargs):
        return True

    @classmethod
    def IS_CHANGED(cls, **kwargs):
        import hashlib
        import json
        import os
        try:
            import folder_paths
            in_dir = folder_paths.get_input_directory()
        except Exception:
            in_dir = ''
        sig_parts = []
        for k_s in (
            'slot1_master_image',
            'slot2_person_image',
            'slot3_clothing_image',
            'slot4_background_image',
            'slot5_reference_video',
            'slot5_reference_video_2',
            'slot5_reference_video_3',
            'slot5_reference_video_4',
            'h3_refpack_file',
            'h3_refpack_b_file',
            'h3_refmod_file',
            'h3_refmod_b_file',
            'h3_refpack_role_filter',
            'h3_refpack_use_character',
            'h3_refpack_use_outfit',
            'h3_refpack_use_location',
            'h3_refpack_use_item',
            'h3_refpack_use_style',
            'h3_refpack_use_voice',
            'h3_refpack_disabled_slots',
            'h3_refpack_strength',
            'h3_refpack_copies',
            'h3_refpack_axis',
            'h3_refpack_step_curve',
            'h3_refpack_prompt_hint',
        ):
            v_s = str(kwargs.get(k_s, '') or '').strip()
            sig_parts.append(f'{k_s}={v_s}')
            if v_s and v_s.lower() != 'none' and in_dir:
                cand_p = os.path.join(in_dir, v_s)
                if os.path.isfile(cand_p):
                    try:
                        st = os.stat(cand_p)
                        sig_parts.append(f'mt:{st.st_mtime_ns}:{st.st_size}')
                    except Exception:
                        pass
        try:
            from ..EZ_ENGINES.engine_ez_h3_refpack import resolve_refpack_file_path
            for rp_k in ('h3_refpack_file', 'h3_refpack_b_file', 'h3_refmod_file', 'h3_refmod_b_file'):
                rp_v = str(kwargs.get(rp_k, '') or '').strip()
                if rp_v and rp_v.lower() != 'none':
                    rp_p = resolve_refpack_file_path(rp_v)
                    if rp_p is not None and rp_p.is_file():
                        st_rp = rp_p.stat()
                        sig_parts.append(f'rp:{rp_p.name}:{st_rp.st_mtime_ns}:{st_rp.st_size}')
        except Exception:
            pass
        try:
            from ..EZ_ENGINES.engine_ez_13_cinematrix_omni_reference_loader import (
                _detect_active_graph_refpack_builder_15,
                _detect_graph_switchboard_14_bypass_flags,
            )
            sb14_ic = _detect_graph_switchboard_14_bypass_flags()
            sig_parts.append(
                f"sb14:rp={int(bool(sb14_ic.get('bypass_refpack_builder', False)))}:omni={int(bool(sb14_ic.get('bypass_omni_reference', False)))}"
            )
            live_15 = {} if bool(sb14_ic.get('bypass_refpack_builder', False)) else _detect_active_graph_refpack_builder_15()
            if isinstance(live_15, dict) and live_15.get('active'):
                sig_parts.append('ez15:' + json.dumps(live_15, sort_keys=True, default=str))
                for sf_name in (live_15.get('slot_files') or {}).values():
                    if sf_name and in_dir:
                        sf_p = os.path.join(in_dir, str(sf_name))
                        if os.path.isfile(sf_p):
                            st_sf = os.stat(sf_p)
                            sig_parts.append(f'ez15_mt:{sf_name}:{st_sf.st_mtime_ns}:{st_sf.st_size}')
        except Exception:
            pass
        return hashlib.sha256('|'.join(sig_parts).encode('utf-8')).hexdigest()

    RETURN_TYPES = ('IMAGE', 'MASK', 'IMAGE', 'IMAGE', 'IMAGE', 'IMAGE', 'MINIMAX_GUIDE', 'IMAGE')
    RETURN_NAMES = (
        'master_composite_image',
        'inpaint_mask',
        'person_reactor_image',
        'clothing_ootd_image',
        'background_depth_image',
        'control_maps_preview',
        'cinematrix_bus',
        'reference_motion_video',
    )
    FUNCTION = 'execute'
    CATEGORY = 'EZ_Cinematrix_Core/13_Omni_Reference'

    def execute(
        self,
        rubrik_slot_1,
        slot1_master_image,
        slot1_focus_mode,
        slot1_strength,
        slot1_inpaint_mask_mode,
        slot1_feather_radius,
        rubrik_slot_2,
        slot2_person_image,
        slot2_focus_mode,
        slot2_identity_strength,
        slot2_adetailer_denoise,
        rubrik_slot_3,
        slot3_clothing_image,
        slot3_focus_mode,
        slot3_ootd_strength,
        slot3_preserve_neck_and_hands,
        rubrik_slot_4,
        slot4_background_image,
        slot4_focus_mode,
        slot4_depth_and_tile_strength,
        slot4_horizon_relight_match,
        rubrik_slot_5='═══ 🎬 [5] REFERENCE VIDEO / MOTION CAPTURE & KINETIC GUIDE ═══',
        slot5_reference_video='None',
        slot5_start_offset_sec=0.0,
        slot5_duration_mode=SLOT5_DURATION_MODES[0],
        slot5_duration_seconds=0.0,
        slot5_focus_mode=SLOT5_FOCUS_MODES[0],
        slot5_motion_strength=0.65,
        slot5_max_frames=0,
        target_width=1248,
        target_height=832,
        opt_slot1_image=None,
        opt_slot1_mask=None,
        opt_slot2_person=None,
        opt_slot3_clothing=None,
        opt_slot4_background=None,
        opt_slot5_video=None,
        cinematrix_bus=None,
        slot5_timeline_entry_sec=0.0,
        h3_refpack_file='None',
        h3_refpack_role_filter='ALL',
        h3_refpack_strength=None,
        h3_refpack_copies=None,
        h3_refpack_b_file='None',
        h3_refpack_axis=None,
        h3_refpack_step_curve=None,
        h3_refpack_prompt_hint=None,
        h3_refmod_file='None',
        h3_refmod_strength=1.0,
        h3_refmod_copies=1,
        h3_refmod_b_file='None',
        h3_refmod_axis=0.0,
        h3_refmod_step_curve='constant',
        h3_refmod_save_name='',
        h3_refmod_prompt_hint='',
        target_format_mode=TARGET_FORMAT_MODES[0],
        slot5_reference_video_2='None',
        slot5_reference_video_3='None',
        slot5_reference_video_4='None',
        slot5_ref_video_paths='',
        slot5_ref_video_combine_mode=SLOT5_REF_VIDEO_COMBINE_MODES[0],
        opt_slot5_video_2=None,
        opt_slot5_video_3=None,
        opt_slot5_video_4=None,
        h3_refpack_use_character=True,
        h3_refpack_use_outfit=True,
        h3_refpack_use_location=True,
        h3_refpack_use_item=True,
        h3_refpack_use_style=True,
        h3_refpack_use_voice=True,
        h3_refpack_disabled_slots='',
    ):
        return EzCinematrixOmniReferenceLoaderAdapter.run_omni_reference_studio(
            rubrik_slot_1=rubrik_slot_1,
            slot1_master_image=slot1_master_image,
            slot1_focus_mode=slot1_focus_mode,
            slot1_strength=slot1_strength,
            slot1_inpaint_mask_mode=slot1_inpaint_mask_mode,
            slot1_feather_radius=slot1_feather_radius,
            rubrik_slot_2=rubrik_slot_2,
            slot2_person_image=slot2_person_image,
            slot2_focus_mode=slot2_focus_mode,
            slot2_identity_strength=slot2_identity_strength,
            slot2_adetailer_denoise=slot2_adetailer_denoise,
            rubrik_slot_3=rubrik_slot_3,
            slot3_clothing_image=slot3_clothing_image,
            slot3_focus_mode=slot3_focus_mode,
            slot3_ootd_strength=slot3_ootd_strength,
            slot3_preserve_neck_and_hands=slot3_preserve_neck_and_hands,
            rubrik_slot_4=rubrik_slot_4,
            slot4_background_image=slot4_background_image,
            slot4_focus_mode=slot4_focus_mode,
            slot4_depth_and_tile_strength=slot4_depth_and_tile_strength,
            slot4_horizon_relight_match=slot4_horizon_relight_match,
            rubrik_slot_5=rubrik_slot_5,
            slot5_reference_video=slot5_reference_video,
            slot5_start_offset_sec=slot5_start_offset_sec,
            slot5_duration_mode=slot5_duration_mode,
            slot5_duration_seconds=slot5_duration_seconds,
            slot5_focus_mode=slot5_focus_mode,
            slot5_motion_strength=slot5_motion_strength,
            slot5_max_frames=slot5_max_frames,
            slot5_timeline_entry_sec=slot5_timeline_entry_sec,
            target_width=target_width,
            target_height=target_height,
            opt_slot1_image=opt_slot1_image,
            opt_slot1_mask=opt_slot1_mask,
            opt_slot2_person=opt_slot2_person,
            opt_slot3_clothing=opt_slot3_clothing,
            opt_slot4_background=opt_slot4_background,
            opt_slot5_video=opt_slot5_video,
            cinematrix_bus=cinematrix_bus,
            h3_refpack_file=h3_refpack_file,
            h3_refpack_role_filter=h3_refpack_role_filter,
            h3_refpack_strength=h3_refpack_strength,
            h3_refpack_copies=h3_refpack_copies,
            h3_refpack_b_file=h3_refpack_b_file,
            h3_refpack_axis=h3_refpack_axis,
            h3_refpack_step_curve=h3_refpack_step_curve,
            h3_refpack_prompt_hint=h3_refpack_prompt_hint,
            h3_refmod_file=h3_refmod_file,
            h3_refmod_strength=h3_refmod_strength,
            h3_refmod_copies=h3_refmod_copies,
            h3_refmod_b_file=h3_refmod_b_file,
            h3_refmod_axis=h3_refmod_axis,
            h3_refmod_step_curve=h3_refmod_step_curve,
            h3_refmod_save_name=h3_refmod_save_name,
            h3_refmod_prompt_hint=h3_refmod_prompt_hint,
            target_format_mode=target_format_mode,
            slot5_reference_video_2=slot5_reference_video_2,
            slot5_reference_video_3=slot5_reference_video_3,
            slot5_reference_video_4=slot5_reference_video_4,
            slot5_ref_video_paths=slot5_ref_video_paths,
            slot5_ref_video_combine_mode=slot5_ref_video_combine_mode,
            opt_slot5_video_2=opt_slot5_video_2,
            opt_slot5_video_3=opt_slot5_video_3,
            opt_slot5_video_4=opt_slot5_video_4,
            h3_refpack_use_character=h3_refpack_use_character,
            h3_refpack_use_outfit=h3_refpack_use_outfit,
            h3_refpack_use_location=h3_refpack_use_location,
            h3_refpack_use_item=h3_refpack_use_item,
            h3_refpack_use_style=h3_refpack_use_style,
            h3_refpack_use_voice=h3_refpack_use_voice,
            h3_refpack_disabled_slots=h3_refpack_disabled_slots,
        )


NODE_SUITE_VERSION = 'v1.0 Freemium'
NODE_CLASS_MAPPINGS = {
    'EZCinematrixOmniReferenceLoader': EZCinematrixOmniReferenceLoader,
}
NODE_DISPLAY_NAME_MAPPINGS = {
    'EZCinematrixOmniReferenceLoader': '🖼️ EZ [13] Cinematrix Omni-Reference Load Image & Control Studio — Freemium v1.0',
}
