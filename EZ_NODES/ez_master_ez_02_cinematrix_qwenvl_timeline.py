# -*- coding: utf-8 -*-
from ..EZ_ENGINES.engine_ez_02_cinematrix_qwenvl_timeline import _verify_cinematrix_license_active, _resolve_dropdown_custom_or_random, discover_dynamic_vlm_models, _tensor_to_pil_and_b64, _resolve_local_vlm_path, _run_local_transformers_vlm, _normalize_qwenvl_two_block_output, execute_qwenvl_story_compiler, _resolve_audio_soundtrack_mode, _resolve_content_rating_tier, _analyze_scene_cast_and_extras, _detect_subject_taxonomy_and_species_lock, resolve_scene_continuity_mode, MASTER_DURATION_PRESETS, STYLE_TARGET_PRESETS, CAMERA_ZOOM_PRESETS, LIGHTING_AMBIENT_PRESETS, SUBJECT_AGE_PRESETS, AGE_DIFFERENCE_PRESETS, CAMERA_MOVEMENT_PRESETS, AUDIO_SOUNDTRACK_MODE_PRESETS, CONTENT_RATING_MODE_PRESETS, SUBJECT_STANCE_POSTURE_PRESETS, BODY_CHOREOGRAPHY_PRESETS, CAMERA_TRAJECTORY_ARC_PRESETS, BACKGROUND_EXTRAS_CROWD_PRESETS, SCENE_CONTINUITY_MODES
from ..EZ_ADAPTERS.adapter_ez_02_cinematrix_qwenvl_timeline import EzCinematrixQwenVLAdapter

import base64
import gc
import hashlib
import hmac
import json
import os
import random
import re
import struct
import urllib.request
import zlib
from datetime import datetime
from pathlib import Path
import torch
import folder_paths
import comfy.model_management

class EZCinematrixQwenVLTimelineCompiler:
    """🔮 [ZONE 2] Qwen3-VL Autoprompt Enhancer, Dynamic Cast & Background Extras (Statister) Selector & Instant VRAM Cleaner."""

    @classmethod
    def INPUT_TYPES(cls):
        vlm_choices = discover_dynamic_vlm_models()
        seed_mode_choices = ['auto_from_bus_or_local', 'use_local_compiler_seed', 'sync_with_master_seed_01']
        rating_choices = list(CONTENT_RATING_MODE_PRESETS)
        extras_choices = BACKGROUND_EXTRAS_CROWD_PRESETS + ['random']
        return {'required': {'user_input': ('STRING', {'default': 'A cinematic warrior standing in a neon rain courtyard.', 'multiline': True}), 'content_rating_mode': (rating_choices, {'default': rating_choices[0], 'tooltip': '3 modes: (1) Uncensored Artistic / Action (no censorship of action/combat/wardrobe, while preventing unrequested explicit hallucinations), (2) SFW (family-safe attire), (3) NSFW Explicit Adult / Erotic (active adult mode & full anatomy).'}), 'audio_soundtrack_mode': (AUDIO_SOUNDTRACK_MODE_PRESETS, {'default': AUDIO_SOUNDTRACK_MODE_PRESETS[0], 'tooltip': 'Select video audio mode: SFX Only (no music), SFX & Dialogue (no music), Instrumental BGM (no vocals), Music & Vocals (Lip-Sync), Dialogue + SFX & Background Music [12] (-24 dB static cinema bed), or Auto from Prompt / Suno [12].'}), 'vlm_model_name': (vlm_choices, {'default': vlm_choices[0]}), 'master_duration': (MASTER_DURATION_PRESETS + ['random', 'custom'], {'default': '20-second'}), 'style_target': (STYLE_TARGET_PRESETS + ['random', 'custom'], {'default': 'original', 'tooltip': "Choose 'original' for standard I2I/I2V preserving the source image style, or a specific style to engage the Native Krea 2 Style-Embedding Projector."}), 'camera_zoom': (CAMERA_ZOOM_PRESETS + ['random', 'custom'], {'default': 'medium-shot'}), 'lighting_ambient': (LIGHTING_AMBIENT_PRESETS + ['random', 'custom'], {'default': 'auto'}), 'subject_1_age': (SUBJECT_AGE_PRESETS + ['random', 'custom'], {'default': SUBJECT_AGE_PRESETS[0]}), 'age_difference': (AGE_DIFFERENCE_PRESETS + ['random', 'custom'], {'default': 'same age'}), 'camera_movement': (CAMERA_MOVEMENT_PRESETS + ['random', 'custom'], {'default': CAMERA_MOVEMENT_PRESETS[0]}), 'subject_stance_posture': (SUBJECT_STANCE_POSTURE_PRESETS + ['random'], {'default': SUBJECT_STANCE_POSTURE_PRESETS[0], 'tooltip': 'Universal 3-Axis Director Axis 1: Subject Posture & Group/Crowd/Multi-Act Composition.'}), 'body_choreography_preset': (BODY_CHOREOGRAPHY_PRESETS + ['random'], {'default': BODY_CHOREOGRAPHY_PRESETS[0], 'tooltip': 'Universal 3-Axis Director Axis 2: Body Motion & Choreography.'}), 'camera_trajectory_arc': (CAMERA_TRAJECTORY_ARC_PRESETS + ['random'], {'default': CAMERA_TRAJECTORY_ARC_PRESETS[0], 'tooltip': 'Universal 3-Axis Director Axis 3: Camera Trajectory, Elevation Arc & 180° Outro Track ➔ Follow.'}), 'custom_subject_1_age': ('STRING', {'default': '', 'tooltip': "Custom value when subject_1_age is set to 'custom' (e.g. '28-year-old')."}), 'custom_age_difference': ('STRING', {'default': '', 'tooltip': "Custom value when age_difference is set to 'custom' (e.g. '7 years older')."}), 'custom_camera_movement': ('STRING', {'default': '', 'tooltip': "Custom camera motion when camera_movement is set to 'custom'."}), 'custom_style_or_lighting': ('STRING', {'default': '', 'tooltip': "Custom style or lighting when style_target/lighting_ambient is set to 'custom'."}), 'custom_duration_seconds': ('FLOAT', {'default': 0.0, 'min': 0.0, 'max': 86400.0, 'step': 1.0}), 'compiler_seed': ('INT', {'default': 42, 'min': 0, 'max': 9007199254740991, 'step': 1, 'control_after_generate': True}), 'seed_mode': (seed_mode_choices, {'default': seed_mode_choices[0]}), 'lm_studio_endpoint': ('STRING', {'default': 'http://127.0.0.1:1234/v1/chat/completions'}), 'vram_cleanup_after': ('BOOLEAN', {'default': True})}, 'optional': {'reference_image': ('IMAGE',), 'cinematrix_bus': ('MINIMAX_GUIDE',), 'background_extras_crowd': (extras_choices, {'default': extras_choices[0], 'tooltip': 'Background Extras & Crowd Density: Auto from Prompt (adds fitting background extras for combat, bar, street, studio, or solo), No Extras (main cast only), Few Extras (2-4), Bar/Tavern, Busy Street, Arena/Battle, TV Studio Audience, or Group.'}), 'scene_continuity_mode': (SCENE_CONTINUITY_MODES, {'default': SCENE_CONTINUITY_MODES[0], 'tooltip': '🎬 Scene & Continuity Mode (100% Prompt-Driven): Auto from Prompt, Locked Stage & Environment (Music Video / Studio / Dialogue), Continuous One-Shot (unbroken tracking shot through shifting environments), or Hollywood Multi-Scene Cuts (editorial cuts across acts & locations with identity lock).'}), 'custom_negative_prompt': ('STRING', {'default': '', 'multiline': False, 'tooltip': 'Legacy shared manual Negative Prompt (leave empty for automatic generation or use the dedicated Image/Video tabs inside [🛡️ NEGATIVE PROMPT]).'}), 'custom_image_negative_prompt': ('STRING', {'default': '', 'multiline': False, 'tooltip': 'Optional manual Negative Prompt strictly for IMAGE (EZ [04] Krea 2 / Flux / MOSS — concise, weight-free, no audio/camera terms).'}), 'custom_video_negative_prompt': ('STRING', {'default': '', 'multiline': False, 'tooltip': 'Optional manual Negative Prompt strictly for VIDEO (EZ [06]/[07] MiniMax H3 — focused on motion, anatomy, camera & audio).'}), 'multi_prompt_queue_json': ('STRING', {'default': '', 'multiline': False, 'tooltip': 'Optional Multi-Prompt & Scene Sequencer queue JSON (managed by the [MULTI-PROMPT QUEUE] UI panel or inline --- separators in user_input).'})}}

    @classmethod
    def VALIDATE_INPUTS(cls, **kwargs):
        return True

    RETURN_TYPES = ('STRING', 'STRING', 'STRING', 'MINIMAX_GUIDE', 'STRING', 'STRING')
    RETURN_NAMES = ('krea2_image_prompt', 'h3_video_timeline_prompt', 'adaptive_negative_prompt', 'cinematrix_bus', 'image_negative_prompt', 'video_negative_prompt')
    FUNCTION = 'compile_timeline'
    OUTPUT_NODE = True
    CATEGORY = 'EZ_Cinematrix_Core/02_QwenVL_Prompt'

    @torch.inference_mode()
    def compile_timeline(self, user_input, vlm_model_name, master_duration, style_target, camera_zoom, lighting_ambient, subject_1_age, age_difference, camera_movement, content_rating_mode=CONTENT_RATING_MODE_PRESETS[0], audio_soundtrack_mode=AUDIO_SOUNDTRACK_MODE_PRESETS[0], subject_stance_posture=SUBJECT_STANCE_POSTURE_PRESETS[0], body_choreography_preset=BODY_CHOREOGRAPHY_PRESETS[0], camera_trajectory_arc=CAMERA_TRAJECTORY_ARC_PRESETS[0], custom_subject_1_age='', custom_age_difference='', custom_camera_movement='', custom_style_or_lighting='', custom_duration_seconds=0.0, compiler_seed=42, seed_mode='auto_from_bus_or_local', lm_studio_endpoint='http://127.0.0.1:1234/v1/chat/completions', vram_cleanup_after=True, reference_image=None, cinematrix_bus=None, background_extras_crowd=BACKGROUND_EXTRAS_CROWD_PRESETS[0], scene_continuity_mode=SCENE_CONTINUITY_MODES[0], custom_negative_prompt='', custom_image_negative_prompt='', custom_video_negative_prompt='', multi_prompt_queue_json='', **_extra_kwargs):
        (b1, b2, neg, bus) = EzCinematrixQwenVLAdapter.run_compiler(user_input=user_input, vlm_model_name=vlm_model_name, master_duration=master_duration, style_target=style_target, subject_1_age=subject_1_age, age_difference=age_difference, camera_movement=camera_movement, lm_studio_endpoint=lm_studio_endpoint, vram_cleanup_after=vram_cleanup_after, camera_zoom=camera_zoom, lighting_ambient=lighting_ambient, custom_subject_1_age=custom_subject_1_age, custom_age_difference=custom_age_difference, custom_camera_movement=custom_camera_movement, custom_style_or_lighting=custom_style_or_lighting, custom_duration_seconds=custom_duration_seconds, compiler_seed=compiler_seed, seed_mode=seed_mode, content_rating_mode=content_rating_mode, audio_soundtrack_mode=audio_soundtrack_mode, subject_stance_posture=subject_stance_posture, body_choreography_preset=body_choreography_preset, camera_trajectory_arc=camera_trajectory_arc, background_extras_crowd=background_extras_crowd, reference_image=reference_image, cinematrix_bus=cinematrix_bus, custom_negative_prompt=custom_negative_prompt, scene_continuity_mode=scene_continuity_mode, custom_image_negative_prompt=custom_image_negative_prompt, custom_video_negative_prompt=custom_video_negative_prompt, multi_prompt_queue_json=multi_prompt_queue_json)
        img_neg = str(bus.get('image_negative_prompt', neg) if isinstance(bus, dict) else neg)
        vid_neg = str(bus.get('video_negative_prompt', neg) if isinstance(bus, dict) else neg)
        auto_neg = str(bus.get('auto_generated_negative_prompt', vid_neg) if isinstance(bus, dict) else vid_neg)
        auto_img_neg = str(bus.get('auto_image_negative_prompt', img_neg) if isinstance(bus, dict) else img_neg)
        auto_vid_neg = str(bus.get('auto_video_negative_prompt', vid_neg) if isinstance(bus, dict) else vid_neg)
        mp_q_ui = bus.get('multi_prompt_queue') if isinstance(bus, dict) and isinstance(bus.get('multi_prompt_queue'), dict) else {}
        mp_count = len(mp_q_ui.get('compiled_items') or mp_q_ui.get('enabled_scenes') or []) if mp_q_ui.get('active') else 0
        return {'ui': {'ez_qwen_prompts': [{'b1': str(b1), 'b2': str(b2), 'neg': str(vid_neg), 'auto_neg': auto_neg, 'img_neg': img_neg, 'auto_img_neg': auto_img_neg, 'vid_neg': vid_neg, 'auto_vid_neg': auto_vid_neg, 'multi_prompt_count': int(mp_count), 'multi_prompt_mode': str(mp_q_ui.get('mode', ''))}]}, 'result': (b1, b2, vid_neg, bus, img_neg, vid_neg)}
NODE_SUITE_VERSION = 'v1.0 Freemium'
NODE_CLASS_MAPPINGS = {'EZCinematrixQwenVLTimelineCompiler': EZCinematrixQwenVLTimelineCompiler}
NODE_DISPLAY_NAME_MAPPINGS = {'EZCinematrixQwenVLTimelineCompiler': '🔮 EZ [02] Cinematrix Qwen3-VL Timeline Compiler & VRAM Cleaner — Freemium v1.0'}

