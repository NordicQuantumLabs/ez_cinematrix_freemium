# -*- coding: utf-8 -*-
import torch
from ..EZ_ENGINES.engine_ez_16_cinematrix_scene_coverage import (
    COVERAGE_ANGLE_PRESETS,
    COVERAGE_AXIS_RULES,
    REVOICE_MODES,
    discover_cinematrix_sound_packs,
)
from ..EZ_ADAPTERS.adapter_ez_16_cinematrix_scene_coverage import EzCinematrixSceneCoverageAdapter


class EZCinematrixSceneCoverageAndAngles:
    """🎥 [ZONE 16] Turn One AI Shot Into Full Scene Coverage: Close-Up Inserts, Reverse OTS, Low/High Angles & Sound Pack Re-Dub."""

    @classmethod
    def INPUT_TYPES(cls):
        sound_pack_choices = discover_cinematrix_sound_packs()
        return {
            'required': {
                'source_video_frames': ('IMAGE',),
                'coverage_preset': (COVERAGE_ANGLE_PRESETS, {'default': COVERAGE_ANGLE_PRESETS[0]}),
                'focus_subject_or_action': (
                    'STRING',
                    {
                        'default': 'character eyes, subtle emotional expression, and environmental light reflections',
                        'multiline': True,
                    },
                ),
                'slice_start_sec': ('FLOAT', {'default': 0.0, 'min': 0.0, 'max': 3600.0, 'step': 0.1}),
                'target_duration_sec': ('FLOAT', {'default': 3.75, 'min': 1.0, 'max': 20.0, 'step': 0.25}),
                'source_fps': ('FLOAT', {'default': 24.0, 'min': 8.0, 'max': 120.0, 'step': 1.0}),
                'target_width': ('INT', {'default': 832, 'min': 256, 'max': 2048, 'step': 16}),
                'target_height': ('INT', {'default': 480, 'min': 256, 'max': 2048, 'step': 16}),
                'axis_continuity_rule': (COVERAGE_AXIS_RULES, {'default': COVERAGE_AXIS_RULES[0]}),
                'exact_av_clock_snap': ('BOOLEAN', {'default': True}),
            },
            'optional': {
                'cinematrix_bus': ('MINIMAX_GUIDE',),
                'source_video_audio': ('AUDIO',),
                'character_ref_1': ('IMAGE',),
                'character_ref_2': ('IMAGE',),
                'revoice_mode': (REVOICE_MODES, {'default': REVOICE_MODES[0]}),
                'sound_pack_name': (sound_pack_choices, {'default': sound_pack_choices[0]}),
                'revoice_timbre_strength': ('FLOAT', {'default': 0.96, 'min': 0.0, 'max': 1.0, 'step': 0.02}),
                'sound_pack_audio': ('AUDIO',),
                'video_clip': ('CLIP',),
                'video_vae': ('VAE',),
                'audio_vae': ('VAE',),
            },
        }

    RETURN_TYPES = ('IMAGE', 'STRING', 'MINIMAX_GUIDE', 'AUDIO', 'CONDITIONING', 'LATENT', 'STRING')
    RETURN_NAMES = (
        'budgeted_ref_video',
        'coverage_camera_prompt',
        'cinematrix_bus',
        'reference_or_soundpack_audio',
        'direct_ref2va_positive',
        'direct_ref2va_latent',
        'silicon_budget_report_json',
    )
    FUNCTION = 'execute_coverage'
    CATEGORY = 'EZ_Cinematrix_Core/16_Scene_Coverage_Angles'

    @classmethod
    def VALIDATE_INPUTS(cls, **kwargs):
        return True

    @torch.inference_mode()
    def execute_coverage(
        self,
        source_video_frames,
        coverage_preset=COVERAGE_ANGLE_PRESETS[0],
        focus_subject_or_action='',
        slice_start_sec=0.0,
        target_duration_sec=3.75,
        source_fps=24.0,
        target_width=832,
        target_height=480,
        axis_continuity_rule=COVERAGE_AXIS_RULES[0],
        exact_av_clock_snap=True,
        cinematrix_bus=None,
        source_video_audio=None,
        character_ref_1=None,
        character_ref_2=None,
        revoice_mode=REVOICE_MODES[0],
        sound_pack_name='None (Use Audio LoRA / Prompt Timbre Only)',
        revoice_timbre_strength=0.96,
        sound_pack_audio=None,
        video_clip=None,
        video_vae=None,
        audio_vae=None,
        **_extra_kwargs,
    ):
        return EzCinematrixSceneCoverageAdapter.run_scene_coverage(
            source_video_frames=source_video_frames,
            coverage_preset=coverage_preset,
            focus_subject_or_action=focus_subject_or_action,
            slice_start_sec=slice_start_sec,
            target_duration_sec=target_duration_sec,
            source_fps=source_fps,
            target_width=target_width,
            target_height=target_height,
            axis_continuity_rule=axis_continuity_rule,
            exact_av_clock_snap=exact_av_clock_snap,
            revoice_mode=revoice_mode,
            sound_pack_name=sound_pack_name,
            revoice_timbre_strength=revoice_timbre_strength,
            source_video_audio=source_video_audio,
            character_ref_1=character_ref_1,
            character_ref_2=character_ref_2,
            sound_pack_audio=sound_pack_audio,
            cinematrix_bus=cinematrix_bus,
            video_clip=video_clip,
            video_vae=video_vae,
            audio_vae=audio_vae,
        )


NODE_SUITE_VERSION = 'v1.0 Freemium'
NODE_CLASS_MAPPINGS = {'EZCinematrixSceneCoverageAndAngles': EZCinematrixSceneCoverageAndAngles}
NODE_DISPLAY_NAME_MAPPINGS = {
    'EZCinematrixSceneCoverageAndAngles': '🎥 EZ [16] Cinematrix Scene Coverage & Camera Angles — Freemium v1.0'
}
