# -*- coding: utf-8 -*-
from ..EZ_ENGINES.engine_ez_08_cinematrix_cinema_vault import list_dynamic_upscale_models, list_dynamic_1x_detailer_models, list_dynamic_rife_models, _resolve_vault_frame_rate, _resolve_vault_quality_crf, _resolve_ffmpeg_binary, _vault_gaussian_blur_2d, _vault_capsule_sdf_2d, _compute_vault_anatomy_zones, _render_vault_anatomy_preview, _apply_vault_frequency_polish, _decode_single_vae_chunk, _normalize_single_audio_tensor_to_np, _decode_audio_latent_to_wav, _encode_video_with_pyav, _encode_video_with_ffmpeg, _apply_real_upscale_model, _is_seedvr2_upscale_selection, _apply_seedvr2_temporal_upscaler, _execute_optical_flow_rife_interpolation, _resolve_vault_date_subfolder, decode_and_postprocess_cinema_stream, FRAME_RATE_PRESETS, QUALITY_CRF_PRESETS, VAULT_DATE_FOLDER_FORMAT_PRESETS, METADATA_SAVE_MODE_PRESETS, METADATA_STORAGE_PRESETS, _VAULT_KEYPOINT_CACHE
from ..EZ_ADAPTERS.adapter_ez_08_cinematrix_cinema_vault import EzCinematrixVaultAdapter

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

class EZCinematrixCinemaVaultPostAndCombine:
    """💾 [ZONE 8] Cinema Vault Decoder, Neural Anatomy Skin Polish, RIFE Optical-Flow Interpolation & FFmpeg Multi-Codec Video/Audio Archiver."""

    @classmethod
    def INPUT_TYPES(cls):
        upscale_choices = list_dynamic_upscale_models()
        detailer_choices = list_dynamic_1x_detailer_models()
        rife_choices = list_dynamic_rife_models()
        return {'required': {'sampled_video_latent': ('LATENT',), 'video_vae': ('VAE',), 'frame_rate': (FRAME_RATE_PRESETS, {'default': FRAME_RATE_PRESETS[2]}), 'custom_frame_rate': ('FLOAT', {'default': 24.0, 'min': 1.0, 'max': 240.0, 'step': 0.5}), 'codec': (['H.264', 'H.265 (HEVC)', 'AV1', 'VP9', 'ProRes 422', 'Animated WebP'], {'default': 'H.264'}), 'container': (['MP4', 'MKV', 'MOV', 'WEBM', 'WEBP'], {'default': 'MP4'}), 'bit_depth': (['Auto', '8-bit (yuv420p)', '10-bit (yuv420p10le)'], {'default': 'Auto'}), 'quality': (QUALITY_CRF_PRESETS, {'default': QUALITY_CRF_PRESETS[3]}), 'custom_quality_crf': ('INT', {'default': 19, 'min': 0, 'max': 51, 'step': 1}), 'pingpong': ('BOOLEAN', {'default': False}), 'save_metadata': (METADATA_SAVE_MODE_PRESETS, {'default': METADATA_SAVE_MODE_PRESETS[0], 'tooltip': 'Choose whether the video (+ first/last frame) is saved in With_Metadata/, Without_Metadata/ (clean without embedded metadata), or both folders.'}), 'date_folder_format': (VAULT_DATE_FOLDER_FORMAT_PRESETS, {'default': 'YYYY-MM-DD'}), 'save_first_and_last_frame': ('BOOLEAN', {'default': False}), 'crop_to_audio': ('BOOLEAN', {'default': False}), 'audio_codec': (['Auto', 'AAC', 'Opus', 'FLAC', 'WAV (PCM)', 'Mute'], {'default': 'Auto'}), 'audio_bitrate': (['128k', '192k', '256k', '320k'], {'default': '192k'}), 'enable_2x_frame_interpolation': ('BOOLEAN', {'default': False}), 'rife_model': (rife_choices, {'default': rife_choices[0]}), 'rife_multiplier': (['2x', '3x', '4x'], {'default': '2x'}), 'rife_strength': ('FLOAT', {'default': 1.0, 'min': -100.0, 'max': 100.0, 'step': 0.05, 'tooltip': 'RIFE / Optical-Flow motion compensation strength (1.0 = full optical flow warp, 0.0 = off).'}), 'enable_rtx_lanczos_2x': ('BOOLEAN', {'default': False}), 'upscale_model_name': (upscale_choices, {'default': 'None', 'tooltip': 'Select SeedVR2 (temporal video diffusion upscale) or Spandrel 4x/2x model. The SeedVR2 controls below activate when a SeedVR2 model is selected.'}), 'detailer_1x_model_name': (detailer_choices, {'default': 'None'}), 'seedvr2_resolution': ('INT', {'default': 1080, 'min': 256, 'max': 8192, 'step': 16, 'tooltip': 'SeedVR2 shortest side in pixels (1080 = Full HD 1920x1080 for 16:9). Active only when a SEEDVR2 model is chosen in upscale_model_name.'}), 'seedvr2_batch_size': ('INT', {'default': 9, 'min': 1, 'max': 129, 'step': 4, 'tooltip': 'SeedVR2 temporal 4n+1 window size (5, 9, 13, 17...). 9 is optimal for 16 GB VRAM.'}), 'seedvr2_color_correction': (['wavelet', 'lab', 'wavelet_adaptive', 'adain', 'hsv', 'none'], {'default': 'wavelet', 'tooltip': 'Color lock to the MiniMax H3 original (wavelet/lab eliminates color drift).'}), 'seedvr2_blocks_to_swap': ('INT', {'default': -1, 'min': -1, 'max': 100, 'step': 1, 'tooltip': '-1 = Auto hardware profile via SafeTensors header (0 for 3B FP8 on 16GB, 20 for 7B FP8 on 16GB).'}), 'auto_download_missing_models': ('BOOLEAN', {'default': True, 'tooltip': 'Automatically verifies and downloads selected but locally missing RIFE, SeedVR2 (.safetensors + 3D-VAE), and upscale models matched to your hardware.'}), 'enable_frequency_polish': ('BOOLEAN', {'default': False}), 'skin_blur_radius': ('FLOAT', {'default': 2.5, 'min': 0.0, 'max': 100.0, 'step': 0.1}), 'skin_texture_strength': ('FLOAT', {'default': 1.06, 'min': -100.0, 'max': 100.0, 'step': 0.02}), 'skin_polish_opacity': ('FLOAT', {'default': 0.55, 'min': -100.0, 'max': 100.0, 'step': 0.05}), 'filename_prefix': ('STRING', {'default': '30FPS/Vids/EZ_Cinematrix'}), 'save_frames_to_disk': ('BOOLEAN', {'default': True, 'tooltip': 'Saves the final video (MP4/MKV/MOV/WebP) to disk. (Controls video file export — use save_first_and_last_frame to also export PNG stills.)'}), 'metadata_storage': (METADATA_STORAGE_PRESETS, {'default': METADATA_STORAGE_PRESETS[3], 'tooltip': 'Choose where metadata is stored: embedded inside the video file, as a .txt sidecar only, or both embedded and .txt/.json sidecars.'})}, 'optional': {'audio_vae': ('VAE',), 'suno_audio': ('AUDIO',), 'anatomy_dock': ('ANATOMY_DOCK',), 'cinematrix_bus': ('MINIMAX_GUIDE',)}}

    @classmethod
    def VALIDATE_INPUTS(cls, **kwargs):
        return True

    RETURN_TYPES = ('IMAGE', 'FLOAT', 'STRING', 'MINIMAX_GUIDE', 'IMAGE')
    RETURN_NAMES = ('video_frames', 'final_fps', 'saved_output_path', 'cinematrix_bus', 'anatomy_mask_preview')
    FUNCTION = 'execute_vault'
    OUTPUT_NODE = True
    CATEGORY = 'EZ_Cinematrix_Core/08_Cinema_Vault'

    @torch.inference_mode()
    def execute_vault(self, sampled_video_latent, video_vae, frame_rate=FRAME_RATE_PRESETS[2], custom_frame_rate=24.0, enable_2x_frame_interpolation=False, rife_model='rife49.pth', rife_multiplier='2x', rife_strength=1.0, enable_rtx_lanczos_2x=False, upscale_model_name='None', detailer_1x_model_name='None', filename_prefix='30FPS/Vids/EZ_Cinematrix', save_frames_to_disk=True, codec='H.264', container='MP4', bit_depth='Auto', quality=QUALITY_CRF_PRESETS[3], custom_quality_crf=19, pingpong=False, save_metadata='Save With Metadata (With_Metadata/)', date_folder_format='YYYY-MM-DD', save_first_and_last_frame=False, crop_to_audio=False, audio_codec='Auto', audio_bitrate='192k', enable_frequency_polish=False, skin_blur_radius=2.5, skin_texture_strength=1.06, skin_polish_opacity=0.55, audio_vae=None, suno_audio=None, anatomy_dock=None, cinematrix_bus=None, seedvr2_resolution=1080, seedvr2_batch_size=9, seedvr2_color_correction='wavelet', seedvr2_blocks_to_swap=-1, auto_download_missing_models=True, metadata_storage='Embedded + JSON & Text (.json + .txt)', **_extra_kwargs):
        from ..EZ_ADAPTERS import adapter_ez_08_cinematrix_cinema_vault as _adp_mod_08
        live_vault_cls = getattr(_adp_mod_08, 'EzCinematrixVaultAdapter', EzCinematrixVaultAdapter)
        call_kwargs = {'sampled_video_latent': sampled_video_latent, 'video_vae': video_vae, 'frame_rate': frame_rate, 'enable_2x_frame_interpolation': enable_2x_frame_interpolation, 'enable_rtx_lanczos_2x': enable_rtx_lanczos_2x, 'upscale_model_name': upscale_model_name, 'detailer_1x_model_name': detailer_1x_model_name, 'filename_prefix': filename_prefix, 'save_frames_to_disk': save_frames_to_disk, 'codec': codec, 'container': container, 'bit_depth': bit_depth, 'quality': quality, 'pingpong': pingpong, 'save_metadata': save_metadata, 'date_folder_format': date_folder_format, 'save_first_and_last_frame': save_first_and_last_frame, 'crop_to_audio': crop_to_audio, 'audio_codec': audio_codec, 'audio_bitrate': audio_bitrate, 'enable_frequency_polish': enable_frequency_polish, 'skin_blur_radius': skin_blur_radius, 'skin_texture_strength': skin_texture_strength, 'skin_polish_opacity': skin_polish_opacity, 'rife_model': rife_model, 'rife_multiplier': rife_multiplier, 'rife_strength': rife_strength, 'audio_vae': audio_vae, 'anatomy_dock': anatomy_dock, 'cinematrix_bus': cinematrix_bus, 'custom_frame_rate': custom_frame_rate, 'custom_quality_crf': custom_quality_crf, 'suno_audio': suno_audio, 'seedvr2_resolution': seedvr2_resolution, 'seedvr2_batch_size': seedvr2_batch_size, 'seedvr2_color_correction': seedvr2_color_correction, 'seedvr2_blocks_to_swap': seedvr2_blocks_to_swap, 'auto_download_missing_models': auto_download_missing_models, 'metadata_storage': metadata_storage}
        return live_vault_cls.finalize_vault(**call_kwargs)
NODE_SUITE_VERSION = 'v1.0 Freemium'
NODE_CLASS_MAPPINGS = {'EZCinematrixCinemaVaultPostAndCombine': EZCinematrixCinemaVaultPostAndCombine}
NODE_DISPLAY_NAME_MAPPINGS = {'EZCinematrixCinemaVaultPostAndCombine': '💾 EZ [08] Cinematrix Cinema Vault, 2x Interpolation & RTX Refiner — Freemium v1.0'}
