# -*- coding: utf-8 -*-
import torch
from ..EZ_ENGINES.engine_ez_12_cinematrix_suno_music_studio import (
    SUNO_SOURCE_MODES,
    ACESTEP_BACKEND_MODES,
    SUNO_TAIL_EXTENSION_MODES,
    SUNO_AUDIO_FOLDER_MODES,
    SUNO_PERFORMANCE_MODES,
    SUNO_DURATION_SYNC_MODES,
    SUNO_MODEL_PRESETS,
    SUNO_LYRICS_MV_PROMPT_MODES,
    REVOICE_MODES,
    discover_cinematrix_sound_packs,
    discover_local_acestep_checkpoints,
    discover_local_acestep_loras,
    discover_local_audio_files,
    discover_local_audio_folders,
)
from ..EZ_ADAPTERS.adapter_ez_12_cinematrix_suno_music_studio import EzCinematrixSunoMusicStudioAdapter


class EZCinematrixSunoMusicVideoStudio:
    """🎵 [ZONE 12] Suno URL/ID Auto-Lyrics & Audio Fetcher, ACE-Step 1.5 Local Engine & Beat-Sync Studio."""

    @classmethod
    def INPUT_TYPES(cls):
        audio_choices = discover_local_audio_files()
        audio_folder_choices = discover_local_audio_folders()
        sound_pack_choices = discover_cinematrix_sound_packs()
        acestep_ckpt_choices = discover_local_acestep_checkpoints(include_autodownload=True)
        acestep_lora_choices = discover_local_acestep_loras()
        return {
            'required': {
                'source_mode': (SUNO_SOURCE_MODES, {'default': SUNO_SOURCE_MODES[0]}),
                'performance_mode': (SUNO_PERFORMANCE_MODES, {'default': SUNO_PERFORMANCE_MODES[0]}),
                'duration_sync_mode': (SUNO_DURATION_SYNC_MODES, {'default': SUNO_DURATION_SYNC_MODES[0]}),
                'suno_song_url_or_id': (
                    'STRING',
                    {
                        'default': '',
                        'multiline': False,
                    },
                ),
                'local_audio_file': (audio_choices, {'default': audio_choices[0]}),
                'custom_audio_path': (
                    'STRING',
                    {
                        'default': '',
                        'multiline': False,
                        'tooltip': 'Path to either a single audio file (.wav/.mp3/.flac) OR an entire folder of speech/audio clips.',
                    },
                ),
                'start_offset_sec': ('FLOAT', {'default': 0.0, 'min': 0.0, 'max': 86400.0, 'step': 0.5}),
                'custom_duration_sec': ('FLOAT', {'default': 20.0, 'min': 1.0, 'max': 86400.0, 'step': 1.0}),
                'suno_model': (SUNO_MODEL_PRESETS, {'default': SUNO_MODEL_PRESETS[0]}),
                'song_style_tags': (
                    'STRING',
                    {
                        'default': 'dark cyberpunk synthwave, powerful female vocals, heavy sub-bass, 124 bpm',
                        'multiline': False,
                    },
                ),
                'instrumental_only': ('BOOLEAN', {'default': False}),
                'suno_api_endpoint': (
                    'STRING',
                    {'default': 'https://api.sunoapi.org/api/v1/generate', 'multiline': False},
                ),
                'suno_api_key': ('STRING', {'default': '', 'multiline': False}),
                'lyrics_or_prompt': (
                    'STRING',
                    {
                        'default': '',
                        'multiline': True,
                    },
                ),
            },
            'optional': {
                'cinematrix_bus': ('MINIMAX_GUIDE',),
                'lyrics_to_mv_prompt_mode': (
                    SUNO_LYRICS_MV_PROMPT_MODES,
                    {'default': SUNO_LYRICS_MV_PROMPT_MODES[0]},
                ),
                'local_audio_folder': (
                    audio_folder_choices,
                    {
                        'default': audio_folder_choices[0],
                        'tooltip': 'Select an entire folder of audio/speech files (e.g. voice clips) instead of a single file. You can also paste a folder path into custom_audio_path.',
                    },
                ),
                'audio_folder_mode': (
                    SUNO_AUDIO_FOLDER_MODES,
                    {
                        'default': SUNO_AUDIO_FOLDER_MODES[0],
                        'tooltip': 'Choose whether to concatenate all audio clips in the folder seamlessly, pick one clip by index, or shuffle clip order.',
                    },
                ),
                'audio_folder_clip_index': (
                    'INT',
                    {
                        'default': 0,
                        'min': 0,
                        'max': 100000,
                        'step': 1,
                        'tooltip': 'Clip index when using Select Single Clip by Index (or shuffle seed in Shuffle mode).',
                    },
                ),
                'audio_folder_gap_sec': (
                    'FLOAT',
                    {
                        'default': 0.35,
                        'min': 0.0,
                        'max': 10.0,
                        'step': 0.05,
                        'tooltip': 'Natural silence pause (seconds) inserted between concatenated clips when loading an audio folder.',
                    },
                ),
                'revoice_mode': (
                    REVOICE_MODES,
                    {
                        'default': REVOICE_MODES[0],
                        'tooltip': 'Keep 40Hz lip-sync and syllable cadence locked to the Suno/speech track while replacing the audible voice/sound timbre with a Sound Pack (<Audio 1>) and/or Audio LoRA.',
                    },
                ),
                'sound_pack_name': (
                    sound_pack_choices,
                    {
                        'default': sound_pack_choices[0],
                        'tooltip': 'Select a Sound Pack voice/SFX reference (<Audio 1>) to replace the Suno vocal timbre while keeping lip-sync locked to the Suno waveform.',
                    },
                ),
                'revoice_timbre_strength': (
                    'FLOAT',
                    {
                        'default': 0.96,
                        'min': 0.0,
                        'max': 1.0,
                        'step': 0.02,
                        'tooltip': 'Strength of vocal timbre replacement (0.96 replaces output voice timbre while retaining 40Hz phoneme lip-sync guidance).',
                    },
                ),
                'sound_pack_audio': ('AUDIO',),
                'bgm_underlay_volume_db': (
                    'FLOAT',
                    {
                        'default': -14.0,
                        'min': -42.0,
                        'max': -3.0,
                        'step': 0.5,
                        'tooltip': 'Cinema BGM underlay bed volume in dB (default -14.0 dB, paired with gentle mid-band dialogue ducking in EZ [08]) when mixed underneath H3 spoken dialogue & foley SFX.',
                    },
                ),
                'acestep_backend_mode': (
                    ACESTEP_BACKEND_MODES,
                    {
                        'default': ACESTEP_BACKEND_MODES[0],
                        'tooltip': '🎹 ACE-Step 1.5 Local Music Engine: Auto uses Suno first and falls back to local offline ComfyUI ACE-Step 1.5 checkpoints when offline or without API key; Local Only runs 100% offline.',
                    },
                ),
                'tail_extension_mode': (
                    SUNO_TAIL_EXTENSION_MODES,
                    {
                        'default': SUNO_TAIL_EXTENSION_MODES[0],
                        'tooltip': '🎼 Musical Tail Extension: Beat-Phase / ACE-Step Musical Outpaint locks loop splices to exact bar/beat autocorrelation phase (or ACE-Step outpainting) so music never jumps mid-beat.',
                    },
                ),
                'acestep_checkpoint': (
                    acestep_ckpt_choices,
                    {
                        'default': acestep_ckpt_choices[0],
                        'tooltip': '🎹 ACE-Step 1.5 / v1 Model Selector: Supports both AIO checkpoints (models/checkpoints/ace_step_1.5_turbo_aio.safetensors) and Split 1.5 setups (models/diffusion_models/acestep_v1.5_turbo.safetensors + DualCLIP + VAE), plus 1-click official HuggingFace Auto-Download.',
                    },
                ),
                'acestep_lora_name': (
                    acestep_lora_choices,
                    {
                        'default': acestep_lora_choices[0],
                        'tooltip': '🎤 Optional ACE-Step Vocal / Genre Style LoRA from models/loras (downloaded via EZ [10] AUDIO mode or placed locally).',
                    },
                ),
                'acestep_lora_strength': (
                    'FLOAT',
                    {
                        'default': 0.85,
                        'min': -2.0,
                        'max': 2.0,
                        'step': 0.05,
                        'tooltip': 'Strength applied to the optional ACE-Step Vocal/Style LoRA.',
                    },
                ),
            },
        }

    RETURN_TYPES = ('AUDIO', 'STRING', 'STRING', 'FLOAT', 'MINIMAX_GUIDE', 'STRING')
    RETURN_NAMES = ('suno_audio', 'beat_timeline_prompt', 'fetched_lyrics', 'detected_bpm', 'cinematrix_bus', 'music_video_prompt')
    FUNCTION = 'execute_suno_studio'
    OUTPUT_NODE = True
    CATEGORY = 'EZ_Cinematrix_Core/12_Suno_Music_Studio'

    @classmethod
    def VALIDATE_INPUTS(cls, **kwargs):
        return True

    @torch.inference_mode()
    def execute_suno_studio(
        self,
        source_mode,
        performance_mode,
        duration_sync_mode,
        suno_song_url_or_id='',
        local_audio_file='',
        custom_audio_path='',
        start_offset_sec=0.0,
        custom_duration_sec=20.0,
        suno_model='chirp-v4 (Suno v4 Studio)',
        song_style_tags='',
        lyrics_or_prompt='',
        instrumental_only=False,
        suno_api_endpoint='https://api.sunoapi.org/api/v1/generate',
        suno_api_key='',
        cinematrix_bus=None,
        lyrics_to_mv_prompt_mode=SUNO_LYRICS_MV_PROMPT_MODES[0],
        local_audio_folder='',
        audio_folder_mode=SUNO_AUDIO_FOLDER_MODES[0],
        audio_folder_clip_index=0,
        audio_folder_gap_sec=0.35,
        revoice_mode=REVOICE_MODES[0],
        sound_pack_name='None (Use Audio LoRA / Prompt Timbre Only)',
        revoice_timbre_strength=0.96,
        sound_pack_audio=None,
        bgm_underlay_volume_db=-14.0,
        acestep_backend_mode=ACESTEP_BACKEND_MODES[0],
        tail_extension_mode=SUNO_TAIL_EXTENSION_MODES[0],
        acestep_checkpoint='Auto (Detect Local ACE-Step 1.5 / v1 Checkpoint)',
        acestep_lora_name='None (No ACE-Step LoRA)',
        acestep_lora_strength=0.85,
        **_extra_kwargs,
    ):
        return EzCinematrixSunoMusicStudioAdapter.run_suno_studio(
            source_mode=source_mode,
            performance_mode=performance_mode,
            duration_sync_mode=duration_sync_mode,
            local_audio_file=local_audio_file,
            suno_song_url_or_id=suno_song_url_or_id,
            custom_audio_path=custom_audio_path,
            start_offset_sec=start_offset_sec,
            custom_duration_sec=custom_duration_sec,
            suno_model=suno_model,
            song_style_tags=song_style_tags,
            lyrics_or_prompt=lyrics_or_prompt,
            instrumental_only=instrumental_only,
            suno_api_endpoint=suno_api_endpoint,
            suno_api_key=suno_api_key,
            cinematrix_bus=cinematrix_bus,
            lyrics_to_mv_prompt_mode=lyrics_to_mv_prompt_mode,
            local_audio_folder=local_audio_folder,
            audio_folder_mode=audio_folder_mode,
            audio_folder_clip_index=audio_folder_clip_index,
            audio_folder_gap_sec=audio_folder_gap_sec,
            revoice_mode=revoice_mode,
            sound_pack_name=sound_pack_name,
            revoice_timbre_strength=revoice_timbre_strength,
            sound_pack_audio=sound_pack_audio,
            bgm_underlay_volume_db=bgm_underlay_volume_db,
            acestep_backend_mode=acestep_backend_mode,
            tail_extension_mode=tail_extension_mode,
            acestep_checkpoint=acestep_checkpoint,
            acestep_lora_name=acestep_lora_name,
            acestep_lora_strength=acestep_lora_strength,
        )


NODE_SUITE_VERSION = 'v1.0 Freemium'
NODE_CLASS_MAPPINGS = {'EZCinematrixSunoMusicVideoStudio': EZCinematrixSunoMusicVideoStudio}
NODE_DISPLAY_NAME_MAPPINGS = {
    'EZCinematrixSunoMusicVideoStudio': '🎵 EZ [12] Audio, Music & Media Studio (Suno • YouTube • Mic • ACE-Step) — Freemium v1.0'
}
