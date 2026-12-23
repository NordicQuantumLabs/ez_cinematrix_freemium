# -*- coding: utf-8 -*-
from ..EZ_ENGINES.engine_ez_16_cinematrix_scene_coverage import (
    COVERAGE_ANGLE_PRESETS,
    COVERAGE_AXIS_RULES,
    REVOICE_MODES,
    discover_cinematrix_sound_packs,
    execute_scene_coverage_and_camera_angles,
)


class EzCinematrixSceneCoverageAdapter:
    """Adapter for EZ [16] Cinematrix Scene Coverage & Camera Angles (Freemium + PRO)."""

    @staticmethod
    def run_scene_coverage(
        source_video_frames,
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
        source_video_audio=None,
        character_ref_1=None,
        character_ref_2=None,
        sound_pack_audio=None,
        cinematrix_bus=None,
        video_clip=None,
        video_vae=None,
        audio_vae=None,
    ):
        return execute_scene_coverage_and_camera_angles(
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
            cinematrix_bus=cinematrix_bus if isinstance(cinematrix_bus, dict) else None,
            video_clip=video_clip,
            video_vae=video_vae,
            audio_vae=audio_vae,
        )
