# -*- coding: utf-8 -*-
from ..EZ_ENGINES.engine_ez_07_cinematrix_joint_av_sampler import BLACKWELL_H3_ACCELERATION_MODES, HYPERFLOW_SAMPLER_NAME, build_ez07_sampler_choices, is_hyperflow_active_for_sampling, attach_hyperflow_two_time_step_wrapper, decode_ez07_synced_audio_output, attach_h3_reference_token_kv_cache, attach_audio_safe_h3_residual_cache_wrapper, _is_nested_av_latent, _unpack_av_tensors, _repack_av_tensors, _offload_completed_chunk_to_cpu, _resolve_audio_time_dim, _slice_tensor_along_dim, _slice_av_temporal_window, _compute_audio_overlap_steps, _inject_overlap_into_av_window, _build_av_overlap_noise_mask, _stabilize_3d_video_latent_outliers, _blend_and_cat_av_windows, _project_5d_latent_to_rgb_u8, _emit_minipyav_live_video_preview, _inject_handoff_into_5d_cond_tensor, _slice_conditioning_for_window, _ez_head_chunked_sdpa, _install_sage_attention_oom_guard, _decode_handoff_frame_from_accum, _rebuild_window_h3_conditioning, _attach_temporal_continuity_lock, _sample_single_temporal_window, resolve_preset_coupled_temporal_rigidity, execute_temporal_chunked_sampling
from ..EZ_ENGINES.engine_ez_adaptive_token_hourglass import TOKEN_HOURGLASS_MODES
from ..EZ_ADAPTERS.adapter_ez_07_cinematrix_joint_av_sampler import EzCinematrixTemporalSamplerAdapter

import gc
import torch
import comfy.model_management
import comfy.sample
import comfy.samplers
import comfy.utils
import latent_preview

class EZCinematrixJointAVTemporalSampler:
    """⚡ [ZONE 7] MiniMax H3 Joint Video+Audio Temporal Sampler, Continuity Stitcher & 3D Latent Upscaler."""

    @classmethod
    def INPUT_TYPES(cls):
        seed_mode_choices = ['auto_from_bus_or_local', 'use_local_video_seed', 'sync_with_master_seed_01', 'sync_with_image_seed_04', 'sync_with_qwenvl_seed_02']
        samplers_list = build_ez07_sampler_choices()
        def_sampler = 'res_multistep' if 'res_multistep' in samplers_list else samplers_list[0] if samplers_list else 'euler'
        sched_list = list(comfy.samplers.KSampler.SCHEDULERS)
        def_sched = 'simple' if 'simple' in sched_list else sched_list[0] if sched_list else 'normal'
        return {'required': {'active_video_model': ('MODEL',), 'positive': ('CONDITIONING',), 'negative': ('CONDITIONING',), 'latent_video_audio': ('LATENT',), 'seed': ('INT', {'default': 860481191328700, 'min': 0, 'max': 9007199254740991, 'step': 1, 'control_after_generate': True}), 'seed_mode': (seed_mode_choices, {'default': seed_mode_choices[0]}), 'steps': ('INT', {'default': 8, 'min': 1, 'max': 500}), 'cfg': ('FLOAT', {'default': 1.0, 'min': -100.0, 'max': 100.0, 'step': 0.1}), 'sampler_name': (samplers_list, {'default': def_sampler}), 'scheduler': (sched_list, {'default': def_sched}), 'denoise': ('FLOAT', {'default': 1.0, 'min': 0.05, 'max': 1.0, 'step': 0.05}), 'enable_latent_2x_upscale': ('BOOLEAN', {'default': False}), 'enable_nag': ('BOOLEAN', {'default': False, 'tooltip': '🛡️ Optional NAG (Normalized Attention Guidance) for Video: Enables clean, burn-free negative guidance even at CFG 1.0 (8-step DMAD / 4-step LightX2V) to prevent vanishing limbs and artifacts without dark skin blotches.'}), 'nag_scale': ('FLOAT', {'default': 3.0, 'min': -100.0, 'max': 100.0, 'step': 0.25, 'tooltip': 'NAG strength for video (recommended 2.5-4.0 at CFG 1.0; audio track is automatically softened to protect vocals/music).'}), 'nag_tau': ('FLOAT', {'default': 2.5, 'min': 0.0, 'max': 100.0, 'step': 0.1, 'tooltip': 'NAG L1 norm ceiling (tau) preventing contrast/color burn during negative guidance (default 2.5).'}), 'nag_alpha': ('FLOAT', {'default': 0.25, 'min': -100.0, 'max': 100.0, 'step': 0.05, 'tooltip': 'NAG blend factor alpha between positive and norm-clamped negative guidance (default 0.25).'})}, 'optional': {'previous_segment_latent': ('LATENT',), 'anatomy_dock': ('ANATOMY_DOCK',), 'cinematrix_bus': ('MINIMAX_GUIDE',), 'blackwell_h3_acceleration': (BLACKWELL_H3_ACCELERATION_MODES, {'default': BLACKWELL_H3_ACCELERATION_MODES[0], 'tooltip': '⚡ Blackwell / MiniMax H3 Acceleration: Auto enables RTX 50-series SageAttention 2.2+, lossless Reference-Token KV & Conditioning Cache, and audio-protected Block-0 FBCache (>=8 steps) without harming 40Hz lip-sync; Max Speed enables warmup-gated SpargeAttn + stride-2 deep Ref-KV + >=6-step Block-0 cache; Standard Precision disables step & Ref-KV caching.'}), 'token_hourglass_mode': (TOKEN_HOURGLASS_MODES, {'default': TOKEN_HOURGLASS_MODES[0], 'tooltip': '⏳ Clean-Room Adaptive Token Hourglass (MiniMax H3, Wan 2.2, LTX-2.3): Merges redundant background video tokens in middle DiT blocks with residual delta unpooling, strict 40 Hz audio isolation, and EZ [09]/RefPack face lock. Balanced disables compression on the final 25% of steps for native micro-detail sharpness; stacks cleanly with Block Sparse Attention and auto-switches on EZ [17] Draft vs Master Finish.'}), 'hourglass_face_protection': ('FLOAT', {'default': 0.20, 'min': 0.0, 'max': 0.65, 'step': 0.05, 'tooltip': 'Fraction of spatial 2x2 cells kept at 100% native token resolution for faces, eyes, mouths, and hands (0.20 recommended; automatically boosted during 40 Hz vocal/lip-sync scenes).'})}}

    @classmethod
    def VALIDATE_INPUTS(cls, **kwargs):
        return True

    RETURN_TYPES = ('LATENT', 'STRING', 'MINIMAX_GUIDE', 'AUDIO')
    RETURN_NAMES = ('sampled_video_latent', 'continuity_ticket', 'cinematrix_bus', 'synced_audio')
    FUNCTION = 'sample_temporal'
    CATEGORY = 'EZ_Cinematrix_Core/07_Video_Samplers'

    @torch.inference_mode()
    def sample_temporal(self, active_video_model, positive, negative, latent_video_audio, seed, steps, cfg, sampler_name, scheduler, denoise, enable_latent_2x_upscale, enable_nag=False, nag_scale=3.0, nag_tau=2.5, nag_alpha=0.25, seed_mode='auto_from_bus_or_local', previous_segment_latent=None, anatomy_dock=None, cinematrix_bus=None, blackwell_h3_acceleration='Auto (Safe Joint-AV Turbo)', token_hourglass_mode=TOKEN_HOURGLASS_MODES[0], hourglass_face_protection=0.20, **_extra_kwargs):
        return EzCinematrixTemporalSamplerAdapter.run_sampler(active_video_model=active_video_model, positive=positive, negative=negative, latent_video_audio=latent_video_audio, seed=seed, steps=steps, cfg=cfg, sampler_name=sampler_name, scheduler=scheduler, denoise=denoise, enable_latent_2x_upscale=enable_latent_2x_upscale, seed_mode=seed_mode, previous_segment_latent=previous_segment_latent, anatomy_dock=anatomy_dock, cinematrix_bus=cinematrix_bus, enable_nag=enable_nag, nag_scale=nag_scale, nag_tau=nag_tau, nag_alpha=nag_alpha, blackwell_h3_acceleration=blackwell_h3_acceleration, token_hourglass_mode=token_hourglass_mode, hourglass_face_protection=hourglass_face_protection)
NODE_SUITE_VERSION = 'v1.0 Freemium'
NODE_CLASS_MAPPINGS = {'EZCinematrixJointAVTemporalSampler': EZCinematrixJointAVTemporalSampler}
NODE_DISPLAY_NAME_MAPPINGS = {'EZCinematrixJointAVTemporalSampler': '⚡ EZ [07] Cinematrix Joint AV Temporal Sampler & Continuity Stitcher — Freemium v1.0'}
