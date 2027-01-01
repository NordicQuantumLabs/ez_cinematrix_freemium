# -*- coding: utf-8 -*-
from ..EZ_ENGINES.engine_ez_04_cinematrix_krea2_sampler import _sigma_schedule, _percent_schedule_index, _nearest_schedule_index, build_three_stage_sigma_triplet, _zero_out_conditioning, attach_native_reference_latents_to_conditioning, _maybe_upscale_latent, _create_empty_krea2_latent, _apply_tier_optimized_native_controlnet, _evict_stage1_controlnet_from_vram, apply_normalized_attention_guidance, attach_nag_model_wrapper, sample_stage_with_sigmas, _gaussian_blur_2d, _capsule_sdf_2d, _detect_skeletal_keypoints_rcnn, _compute_neural_anatomy_zones, compute_downscaled_latent_anatomy_zones, _render_anatomy_preview_bhwc, _stabilize_latent_anatomy_outliers, _anchor_original_style_latent, _anchor_orc_tusk_mouth_latent, _apply_2d_cel_and_ink_stylization_bchw, _detect_crimson_orc_reference_bhwc, _apply_frequency_separation_polish, _compose_multi_reference_canvas, _build_slot1_pose_background_preserve_noise_mask, _prepare_slot3_wardrobe_swap_canvas_and_mask, _compute_face_foreground_occlusion_shield_bchw, _apply_zero_ghost_slot2_face_identity_swap_bhwc, _run_krea2_adetailer_face_refine_pass_bhwc, _compute_krea2_generation_signature, _try_load_cached_krea2_keyframe, _store_cached_krea2_keyframe, _resolve_pipeline_video_model_metadata, _sanitize_bus_for_video_handoff, _resolve_date_subfolder_path, _resolve_metadata_export_policy, _format_metadata_as_text, build_comfy_and_civitai_pnginfo, UPSCALE_METHODS, DATE_FOLDER_FORMAT_PRESETS, METADATA_SAVE_MODE_PRESETS, METADATA_STORAGE_PRESETS, _KEYPOINT_RCNN_CACHE, _KREA2_KEYFRAME_VAULT
from ..EZ_ENGINES.engine_ez_multi_prompt_sequencer import build_scene_seed, get_or_encode_cached_conditioning, offload_conditioning_to_cpu

import os
import math
import gc
import json
import torch
import comfy.model_management
import comfy.sample
import comfy.samplers
import comfy.utils
import latent_preview
import nodes

def _clamp_sdxl_4ch_resolution_pair(width: int, height: int, max_area: int = 1380000, target_area: int = 1100000) -> tuple:
    w_in = int(width or 0)
    h_in = int(height or 0)
    if w_in <= 0 or h_in <= 0 or (w_in * h_in) <= int(max_area):
        return (w_in, h_in, False)
    scale = math.sqrt(float(target_area) / float(max(1, w_in * h_in)))
    w_clamped = max(512, int(round((float(w_in) * scale) / 16.0) * 16))
    h_clamped = max(512, int(round((float(h_in) * scale) / 16.0) * 16))
    return (w_clamped, h_clamped, True)


def _is_flux_dedistilled_name_04(unet_name: str = '') -> bool:
    u_low = os.path.basename(str(unet_name or '').replace('\\', '/')).lower()
    return any((tk in u_low for tk in ('dedistill', 'de-distill', 'de_distill', 'undistill', 'chroma', 'cfg-flux', 'cfg_flux')))


def _inject_flux_guidance_into_cond(cond, guidance: float = 3.5):
    """Attach native FluxGuidance scalar into positive conditioning metadata when missing (required for standard guidance-distilled Flux.1 Dev at CFG 1.0)."""
    if not isinstance(cond, (list, tuple)) or not cond:
        return cond
    out = []
    g_val = float(guidance or 3.5)
    for item in cond:
        if isinstance(item, (list, tuple)) and len(item) >= 2:
            d_new = dict(item[1]) if isinstance(item[1], dict) else {}
            if d_new.get('guidance') is None or float(d_new.get('guidance') or 0.0) <= 0.0:
                d_new['guidance'] = g_val
            out.append([item[0], d_new])
        else:
            out.append(item)
    return out


_HUMAN_SUBJECT_HINT_RE_04 = None
def _prompt_has_human_subject_04(prompt_text: str, raw_user_text: str = '', has_char_lora: bool = False, has_person_ref: bool = False, is_non_human_bus: bool = False) -> bool:
    global _HUMAN_SUBJECT_HINT_RE_04
    if has_char_lora or has_person_ref:
        return True
    if is_non_human_bus:
        return False
    raw_u = str(raw_user_text or '').strip()
    target_txt = raw_u if raw_u else str(prompt_text or '').strip()
    if not target_txt:
        return False
    if _HUMAN_SUBJECT_HINT_RE_04 is None:
        import re as _re_h04
        _HUMAN_SUBJECT_HINT_RE_04 = _re_h04.compile(
            r'(?i)\b(?:woman|women|man|men|girl|girls|boy|boys|person|people|human|humans|portrait|face|faces|character|characters|'
            r'warrior|knight|elf|orc|wizard|mage|witch|samurai|ninja|soldier|queen|king|princess|prince|lady|gentleman|hero|heroine|'
            r'model|dancer|singer|couple|child|teen|adult|elder|vampire|demon|angel|mermaid|cyborg|android|humanoid|astronaut|pilot|'
            r'detective|doctor|nurse|chef|artist|athlete|student|teacher|bride|groom|mother|father|daughter|son|sister|brother|crowd|'
            r'she|her|hers|he|him|his|1girl|1boy|2girls|2boys|solo\s+female|solo\s+male|'
            r'kvinna|kvinnor|flicka|pojke|karaktär|krigare|ansikte|porträtt|människa|personer)\b'
        )
    return bool(_HUMAN_SUBJECT_HINT_RE_04.search(target_txt))


def _build_keyframe_model_file_tag(active_image_unet: str = '', img_arch: str = 'krea2') -> str:
    """Build a concise, filesystem-safe model identifier for saved EZ [04] keyframe/preview filenames (never hardcoded to Krea2)."""
    import re as _re_mt
    arch_low = str(img_arch or 'krea2').strip().lower()
    arch_fallback = {
        'krea2': 'Krea2',
        'flux': 'Flux',
        'moss_image': 'MOSS',
        'anima': 'Anima',
        'illustrious': 'Illustrious',
        'pony': 'Pony',
        'sdxl': 'SDXL',
        'minimax_image': 'MiniMax',
        'qwen_image': 'QwenImage',
    }.get(arch_low, _re_mt.sub(r'[^a-zA-Z0-9_-]+', '', arch_low).title() or 'Image')
    raw_u = str(active_image_unet or '').strip()
    if not raw_u or raw_u.lower() == 'none':
        return arch_fallback
    base = os.path.basename(raw_u.replace('\\', '/'))
    stem = _re_mt.sub(r'\.(?:safetensors|sft|gguf|ckpt|pt|pth|bin)$', '', base, flags=_re_mt.IGNORECASE)
    stem_trimmed = _re_mt.sub(r'(?:[-_](?:fp8_e4m3fn_scaled|fp8_e4m3fn|fp8_e5m2|fp8|bf16|fp16|fp32|nvfp4|int8|q8_0|q6_k|q5_k_m|q4_k_m|q4_0))+$', '', stem, flags=_re_mt.IGNORECASE)
    use_stem = stem_trimmed if len(stem_trimmed) >= 3 else stem
    clean = _re_mt.sub(r'[^a-zA-Z0-9_-]+', '_', use_stem).strip('_-')
    clean = _re_mt.sub(r'_+', '_', clean)
    if not clean:
        return arch_fallback
    if len(clean) > 40:
        clean = clean[:40].rstrip('_-')
    return clean or arch_fallback


def _apply_beginner_multi_arch_sampler_autopilot(
    img_arch: str,
    style_low: str,
    stage1_steps: int,
    stage1_cfg: float,
    stage1_sampler_name: str,
    stage1_scheduler: str,
    stage2_steps: int,
    stage2_cfg: float,
    handoff_percent: float,
    final_width: int,
    final_height: int,
    is_baked_img_turbo: bool = False,
    is_sdxl_dmd2: bool = False,
    is_flux_schnell: bool = False,
    has_flux_turbo_lora: bool = False,
    has_moss_turbo_lora: bool = False,
    has_anima_turbo: bool = False,
    is_flux_dedistilled: bool = False,
) -> dict:
    arch = str(img_arch or 'krea2').strip().lower()
    s1_steps = int(stage1_steps)
    s1_cfg = float(stage1_cfg)
    s1_sampler = str(stage1_sampler_name or 'euler')
    s1_sched = str(stage1_scheduler or 'beta')
    s2_steps = int(stage2_steps)
    s2_cfg = float(stage2_cfg)
    ho_pct = float(handoff_percent)
    fw = int(final_width or 0)
    fh = int(final_height or 0)
    log_msg = ''
    is_sdxl_arch = arch in ('illustrious', 'pony', 'sdxl')
    if is_sdxl_arch:
        (fw_new, fh_new, did_clamp_res) = _clamp_sdxl_4ch_resolution_pair(fw, fh)
        if did_clamp_res:
            fw, fh = fw_new, fh_new
        if is_sdxl_dmd2:
            if s1_steps > 14 or s1_cfg > 2.2 or s1_sched in ('beta', 'simple') or s2_steps > 0:
                s1_steps = min(12, max(6, s1_steps if s1_steps <= 14 else 8))
                s1_cfg = 1.2 if s1_cfg > 2.2 else s1_cfg
                s2_steps = 0
                ho_pct = 100.0
                if s1_sched in ('beta', 'simple'):
                    s1_sampler = 'euler_ancestral'
                    s1_sched = 'normal'
                log_msg = f'[EZ-04-MULTIARCH-DMD2] ⚡ {arch.upper()} + DMD2/Lightning 4ch -> Single-Stage ({s1_steps} steg, CFG {s1_cfg:.2f}, {s1_sampler}/{s1_sched}, {fw}x{fh}).'
        elif s1_steps >= 40 or (s1_steps > 12 and s1_cfg <= 3.8) or s1_sched == 'beta' or s2_steps > 0:
            is_user_low_turbo = (s1_steps <= 12) and (s1_cfg <= 2.2)
            s1_steps = 28 if (s1_steps >= 40) else s1_steps
            target_cfg = 4.5 if arch == 'illustrious' else (5.5 if arch == 'pony' else 5.0)
            if (not is_user_low_turbo) and (s1_cfg <= 3.8 or s1_cfg > 7.5):
                s1_cfg = target_cfg
            s2_steps = 0
            ho_pct = 100.0
            if s1_sched == 'beta' or (s1_sampler == 'euler' and s1_sched in ('beta', 'simple')):
                s1_sampler = 'dpmpp_2m_sde' if arch == 'sdxl' else 'euler_ancestral'
                s1_sched = 'karras'
            log_msg = f'[EZ-04-MULTIARCH-AUTO] 🎨 {arch.upper()} 4ch -> Optimal Single-Stage ({s1_steps} steg, CFG {s1_cfg:.1f}, {s1_sampler}/{s1_sched}, {fw}x{fh}).'
        elif did_clamp_res:
            log_msg = f'[EZ-04-MULTIARCH-RES] 📐 {arch.upper()} 4ch -> Skalar ner upplösning till optimal {fw}x{fh} (~1.1 MP) mot kontrastbränning.'
    elif arch == 'flux':
        if is_flux_dedistilled and (not has_flux_turbo_lora):
            if s1_steps >= 45 or s1_steps < 14 or s1_cfg <= 1.5 or s1_cfg > 6.5 or s2_steps > 0 or s1_sched == 'beta':
                if s1_steps >= 45 or s1_steps < 14:
                    s1_steps = 28
                if s1_cfg <= 1.5:
                    s1_cfg = 3.5
                elif s1_cfg > 6.5:
                    s1_cfg = 4.5
                s1_sampler = 'euler' if s1_sched == 'beta' else s1_sampler
                s1_sched = 'simple' if s1_sched == 'beta' else s1_sched
                s2_steps = 0
                ho_pct = 100.0
                log_msg = f'[EZ-04-FLUX-DEDISTILLED] 🎨 FLUX.1 Dedistilled/Chroma -> Real-CFG Single-Stage ({s1_steps} steg, CFG {s1_cfg:.1f}, {s1_sampler}/{s1_sched}).'
        elif is_flux_schnell:
            if s1_steps > 6 or s1_cfg > 1.2 or s2_steps > 0 or s1_sched == 'beta':
                s1_steps = 4
                s1_cfg = 1.0
                s1_sampler = 'euler'
                s1_sched = 'simple'
                s2_steps = 0
                ho_pct = 100.0
                log_msg = f'[EZ-04-FLUX-SCHNELL] ⚡ FLUX.1 Schnell -> Single-Stage ({s1_steps} steg, CFG {s1_cfg:.1f}, {s1_sampler}/{s1_sched}).'
        elif has_flux_turbo_lora:
            if s1_steps > 12 or s1_cfg > 1.35 or s2_steps > 0 or s1_sched == 'beta':
                s1_steps = 8
                s1_cfg = 1.0
                s1_sampler = 'euler'
                s1_sched = 'simple'
                s2_steps = 0
                ho_pct = 100.0
                log_msg = f'[EZ-04-FLUX-TURBO] ⚡ FLUX.1 + Turbo-LoRA -> Single-Stage ({s1_steps} steg, CFG {s1_cfg:.1f}, {s1_sampler}/{s1_sched}).'
        elif s1_steps >= 40 or s1_cfg >= 2.0 or s2_steps > 0 or s1_sched == 'beta':
            s1_steps = 24 if (s1_steps >= 40) else s1_steps
            s1_cfg = 1.0 if s1_cfg >= 2.0 else s1_cfg
            s1_sampler = 'euler' if s1_sched == 'beta' else s1_sampler
            s1_sched = 'simple' if s1_sched == 'beta' else s1_sched
            s2_steps = 0
            ho_pct = 100.0
            log_msg = f'[EZ-04-FLUX-AUTO] ⚡ FLUX.1 Dev -> Optimal Single-Stage ({s1_steps} steg, CFG {s1_cfg:.1f}, {s1_sampler}/{s1_sched}, FluxGuidance=3.5).'
    elif arch == 'moss_image':
        if has_moss_turbo_lora:
            if s1_steps > 12 or s1_cfg > 1.35 or s2_steps > 0 or s1_sched == 'beta' or s1_sampler != 'euler':
                s1_steps = min(10, max(4, s1_steps if s1_steps <= 10 else 8))
                s1_cfg = 1.0
                s1_sampler = 'euler'
                s1_sched = 'simple' if s1_sched == 'beta' else s1_sched
                s2_steps = 0
                ho_pct = 100.0
                log_msg = f'[EZ-04-MOSS-TURBO] ⚡ MOSS-IMAGE 5B + DMD Turbo -> Single-Stage ({s1_steps} steg, CFG {s1_cfg:.1f}, {s1_sampler}/{s1_sched}, AuraFlow Shift 5.0).'
        elif s1_cfg > 6.5 or s2_steps > 0 or s1_sched == 'beta' or s1_sampler != 'euler':
            if s1_steps > 12 and (s1_cfg <= 1.5 or s1_cfg > 6.5):
                s1_cfg = 3.0
            s1_sampler = 'euler'
            s1_sched = 'simple' if s1_sched == 'beta' else s1_sched
            s2_steps = 0
            ho_pct = 100.0
            log_msg = f'[EZ-04-MOSS-IMAGE] 🧬 MOSS-IMAGE 5B -> Optimal Single-Stage ({s1_steps} steg, CFG {s1_cfg:.1f}, {s1_sampler}/{s1_sched}, AuraFlow Shift 5.0 + SLG L22).'
    elif arch == 'anima':
        avail_samplers = tuple(getattr(getattr(comfy.samplers, 'KSampler', None), 'SAMPLERS', ('er_sde', 'euler_ancestral', 'euler')) or ('er_sde', 'euler_ancestral', 'euler'))
        anima_best_sampler = 'er_sde' if 'er_sde' in avail_samplers else ('euler_ancestral' if 'euler_ancestral' in avail_samplers else 'euler')
        if has_anima_turbo:
            if s1_steps > 12 or s1_cfg > 1.35 or s2_steps > 0 or s1_sched in ('beta', 'karras'):
                s1_steps = min(10, max(4, s1_steps if s1_steps <= 10 else 8))
                s1_cfg = 1.0
                s1_sampler = anima_best_sampler
                s1_sched = 'simple' if s1_sched in ('beta', 'karras') else s1_sched
                s2_steps = 0
                ho_pct = 100.0
                log_msg = f'[EZ-04-ANIMA-TURBO] ⚡ ANIMA Turbo -> Single-Stage ({s1_steps} steg, CFG {s1_cfg:.1f}, {s1_sampler}/{s1_sched}, Flow Shift 3.0).'
        elif s1_steps < 20 or s1_steps >= 40 or s1_cfg <= 3.0 or s1_cfg > 7.0 or s2_steps > 0 or s1_sched in ('beta', 'karras') or s1_sampler == 'euler':
            if s1_steps < 20 or s1_steps >= 40:
                s1_steps = 28
            if s1_cfg <= 3.0 or s1_cfg > 7.0:
                s1_cfg = 4.5
            if s1_sampler in ('euler', 'dpmpp_2m') or s1_sched in ('beta', 'karras'):
                s1_sampler = anima_best_sampler
            if s1_sched in ('beta', 'karras'):
                s1_sched = 'simple'
            s2_steps = 0
            ho_pct = 100.0
            log_msg = f'[EZ-04-ANIMA] ✨ ANIMA Cosmos-DiT 16ch -> Optimal Single-Stage ({s1_steps} steg, CFG {s1_cfg:.1f}, {s1_sampler}/{s1_sched}, Flow Shift 3.0).'
    elif arch == 'minimax_image':
        if s1_steps > 12 or s1_cfg > 1.25 or s2_steps > 0 or s1_sched == 'beta' or s1_sampler != 'euler':
            s1_steps = min(12, max(4, s1_steps if s1_steps <= 12 else 6))
            s1_cfg = 1.0
            s1_sampler = 'euler'
            s1_sched = 'simple'
            s2_steps = 0
            ho_pct = 100.0
            log_msg = f'[EZ-04-MINIMAX-IMAGE] 🖼️ MINIMAX-H3 IMAGE 24ch -> Optimal Single-Stage ({s1_steps} steg, CFG {s1_cfg:.1f}, {s1_sampler}/{s1_sched}).'
    elif arch == 'qwen_image':
        if not is_baked_img_turbo and (s1_steps >= 40 or s2_steps > 0 or s1_sched == 'beta'):
            s1_steps = 24 if s1_steps >= 40 else s1_steps
            s1_cfg = 2.5 if s1_cfg >= 2.8 else s1_cfg
            s1_sched = 'simple' if s1_sched == 'beta' else s1_sched
            s2_steps = 0
            ho_pct = 100.0
            log_msg = f'[EZ-04-QWEN-AUTO] 🎨 QWEN-IMAGE -> Optimal Single-Stage ({s1_steps} steg, CFG {s1_cfg:.1f}, {s1_sampler}/{s1_sched}).'
    elif is_baked_img_turbo and style_low not in ('cartoonish', 'anime'):
        target_s1_t = min(8, max(7, s1_steps if s1_steps <= 10 else 8))
        if s1_cfg > 1.35 or s1_steps > 10 or s1_sched == 'beta':
            log_msg = f'[EZ-04-TURBO-GUARD] ⚡ Inbakad Krea 2 Turbo aktiv -> Justerar automatiskt CFG ({s1_cfg:.2f} -> 1.00), steg ({s1_steps} -> {target_s1_t}) och scheduler ({s1_sched} -> simple) för skarp mikrotextur.'
        s1_cfg = min(1.15, s1_cfg) if s1_cfg <= 1.35 else 1.0
        s2_cfg = min(1.15, s2_cfg) if s2_cfg <= 1.35 else 1.0
        s1_steps = target_s1_t
        if s1_sched == 'beta':
            s1_sched = 'simple'
        if s2_steps > 0:
            s2_steps = min(6, max(5, s2_steps))
    return {
        'stage1_steps': s1_steps,
        'stage1_cfg': s1_cfg,
        'stage1_sampler_name': s1_sampler,
        'stage1_scheduler': s1_sched,
        'stage2_steps': s2_steps,
        'stage2_cfg': s2_cfg,
        'handoff_percent': ho_pct,
        'final_width': fw,
        'final_height': fh,
        'log_msg': log_msg,
    }


def _has_moss_edit_capability_04(active_unet: str = '', active_loras=None, active_turbo: str = '') -> bool:
    """Returns True ONLY when the active MOSS-Image UNet or an active non-zero LoRA is explicitly trained for native reference_latents editing (prevents transparent double-exposure ghosting on standard T2I MOSS checkpoints)."""
    edit_tokens = ('edit', 'kontext', 'ostris', 'instruct', 'refmod', 'inpaint', 'i2i_edit', 'imgedit')
    names = [str(active_unet or ''), str(active_turbo or '')]
    if isinstance(active_loras, (list, tuple)):
        for item in active_loras:
            if isinstance(item, (list, tuple)) and len(item) >= 1:
                lname = str(item[0] or '').strip()
                lstr = float(item[1]) if len(item) >= 2 and item[1] is not None else 1.0
                if lname and lname.lower() != 'none' and abs(lstr) > 1e-04:
                    names.append(lname)
            elif isinstance(item, str) and item.strip() and item.strip().lower() != 'none':
                names.append(item)
    joined = ' '.join(names).lower()
    return any(tok in joined for tok in edit_tokens)


def _detect_wardrobe_or_body_edit_request_04(prompt_text: str = '', raw_user_text: str = '', has_slot3_clothing: bool = False) -> bool:
    if has_slot3_clothing:
        return True
    import re
    joined = f'{raw_user_text or ""} {prompt_text or ""}'.strip()
    if not joined:
        return False
    return bool(re.search(
        r'(?i)(?:'
        r'\b(?:no|without|missing|not\s+wearing|wearing\s+no|remove|removing|takes?\s+off|taking\s+off|pull(?:s|ing)?\s+(?:off|down)|strip(?:s|ping)?(?:\s+off)?|drop(?:s|ping)?)\s+'
        r'(?:her\s+|his\s+|their\s+|the\s+|any\s+)?(?:pants|trousers|jeans|shorts|skirt|underwear|panties|briefs|bra|shirt|top|clothes|clothing|dress|leggings|tights|socks|shoes|armor|outfit)\b'
        r'|\b(?:pantsless|pantyless|panty[-\s]?less|bottomless|topless|shirtless|naked|nude|nudity|undressed|unclothed|commando|bare\s+(?:legs|butt|ass|bottom|pelvis|torso|chest|breasts|skin|thighs))\b'
        r'|\b(?:utan|inga|tar\s+av(?:\s+sig)?|drar\s+(?:av|ner)|kl[äa]r\s+av(?:\s+sig)?|byter(?:\s+till)?)\s+(?:byx\w*|jeans|shorts|kjol\w*|trosor\w*|kalsong\w*|underbyx\w*|kl[äa]d\w*|tr[öo]j\w*|skjort\w*|bh)\b'
        r'|\b(?:naken|nakna|halvnaken|avkl[äa]dd\w*|bar\s+(?:underkropp|[öo]verkropp|rumpa|ben|hud)|byxl[öo]s\w*|trosor\s+och\s+bh|underkl[äa]der|bikini|lingerie|swimsuit)\b'
        r'|\b(?:change(?:s|d|ing)?|replace(?:s|d|ing)?|swap(?:s|ped|ping)?)\s+(?:her\s+|his\s+|their\s+|the\s+)?(?:outfit|clothes|clothing|wardrobe|pants|jeans|skirt|dress|shirt|top|armor)\b'
        r')',
        joined,
    ))


def _resolve_slot1_edit_freedom_04(
    raw_ui_denoise: float,
    style_low: str,
    slot1_strength: float = 1.0,
    has_wardrobe_edit: bool = False,
    has_slot2_single_identity: bool = False,
    has_vid_scene: bool = False,
    dock_lock_str: float = 0.78,
) -> dict:
    ui_d = max(0.08, min(1.0, float(raw_ui_denoise)))
    s1_s = max(0.0, min(1.0, float(slot1_strength if slot1_strength is not None else 0.85)))
    lock_mult = max(0.0, min(1.30, float(dock_lock_str or 0.78) / 0.78))
    is_2d = str(style_low or '').strip().lower() in ('anime', 'cartoonish')
    if has_wardrobe_edit:
        eff_denoise = max(ui_d, 0.72) if ui_d >= 0.50 else ui_d
    elif is_2d:
        eff_denoise = max(0.76, min(0.90, ui_d + 0.04)) if ui_d >= 0.65 else ui_d
    else:
        eff_denoise = ui_d
    if has_slot2_single_identity or has_wardrobe_edit or eff_denoise >= 0.72 or s1_s <= 0.15:
        body_anchor_strength = 0.0
    else:
        denoise_decay = max(0.0, min(1.0, (0.72 - eff_denoise) / 0.32))
        base_anc = 0.32 if is_2d else (0.26 if style_low == 'semi-real' else (0.34 if style_low == 'original' else 0.28))
        if has_vid_scene:
            base_anc = 0.14 if is_2d else 0.16
        body_anchor_strength = round(base_anc * lock_mult * s1_s * denoise_decay, 4)
    return {
        'eff_denoise': round(eff_denoise, 4),
        'body_anchor_strength': float(body_anchor_strength),
        'disable_body_anchor': bool(body_anchor_strength <= 0.01),
        'has_wardrobe_edit': bool(has_wardrobe_edit),
    }


class EzCinematrixThreeStageAdapter:
    """Adapter executing Krea 2 3-stage sampling (Stage 1 -> Bislerp Upscale -> Stage 2 Turbo -> Stage 3 Polish) and VAE keyframe decoding."""

    @staticmethod
    def run_three_stage(stage1_model, stage2_model, image_vae, source_image, seed, handoff_percent, stage3_handoff_percent, stage1_steps, stage1_cfg, stage1_sampler_name, stage1_scheduler, stage2_steps, stage2_cfg, stage2_sampler_name, stage2_scheduler, final_width, final_height, upscale_method, positive=None, negative=None, image_clip=None, krea2_image_prompt='', adaptive_negative_prompt='', save_keyframe_to_disk=True, save_metadata='Save With Metadata (With_Metadata/)', date_folder_format='YYYY-MM-DD', metadata_storage='Embedded + JSON & Text (.json + .txt)', seed_mode='auto_from_bus_or_local', i2i_denoise=0.75, enable_frequency_polish=False, skin_blur_radius=3.5, skin_texture_strength=1.08, skin_polish_opacity=0.65, anatomy_dock=None, cinematrix_bus=None, image_negative_prompt='', enable_nag=False, nag_scale=3.5, nag_tau=2.5, nag_alpha=0.25, enable_face_detailer=True, face_detailer_denoise=0.36, **_extra_kwargs):
        from datetime import datetime
        from pathlib import Path
        import numpy as np
        from PIL import Image, ImageDraw, ImageFont, PngImagePlugin
        import folder_paths
        bus = dict(cinematrix_bus) if isinstance(cinematrix_bus, dict) else {}
        dock_cfg = dict(anatomy_dock) if isinstance(anatomy_dock, dict) else dict(bus.get('anatomy_dock', {})) if isinstance(bus.get('anatomy_dock'), dict) else {}
        dock_cfg['enable_face_detailer'] = bool(enable_face_detailer)
        dock_cfg['face_detailer_denoise'] = round(float(face_detailer_denoise if face_detailer_denoise is not None else 0.36), 3)
        if dock_cfg:
            bus['anatomy_dock'] = dock_cfg
        tier_prof = dict(bus.get('hardware_tier_profile', {})) if isinstance(bus.get('hardware_tier_profile'), dict) else {}
        tile_sz = int(tier_prof.get('tile_size', 512) or 512)
        aggressive_purge = bool(tier_prof.get('aggressive_vram_purge', True))
        master_seed = int(bus.get('canvas_seed', bus.get('master_seed', seed)))
        qwen_seed = int(bus.get('qwenvl_seed', master_seed))
        sync_all = bool(bus.get('sync_all_seeds', False)) or str(bus.get('seed_sync_mode', '')).lower().startswith('sync_all')
        mode_low = str(seed_mode or 'auto_from_bus_or_local').lower()
        if 'sync_with_master' in mode_low:
            eff_seed = master_seed
        elif 'sync_with_qwenvl' in mode_low:
            eff_seed = qwen_seed
        elif 'use_local' in mode_low:
            eff_seed = int(seed)
        else:
            eff_seed = master_seed if sync_all or int(seed) == 0 else int(seed)
        mp_q_04 = bus.get('multi_prompt_queue') if isinstance(bus.get('multi_prompt_queue'), dict) else {}
        mp_items_04 = list(mp_q_04.get('compiled_items') or []) if mp_q_04.get('active') else []
        if len(mp_items_04) >= 2 and not bool(bus.get('_in_mp_batch_item_04', False)):
            use_three_phase_04 = bool(image_clip is not None and image_vae is not None)
            _sb14_mp = {}
            try:
                from ..EZ_ENGINES.engine_ez_13_cinematrix_omni_reference_loader import _detect_graph_switchboard_14_bypass_flags
                _sb14_mp = _detect_graph_switchboard_14_bypass_flags()
            except Exception:
                _sb14_mp = {}
            mp_rp_bypassed = bool(bus.get('bypass_refpack_builder', False) or _sb14_mp.get('bypass_refpack_builder', False))
            total_mp_04 = len(mp_items_04)
            shared_vae_enc_cache_04 = {}
            card_specs_04 = []
            for mp_idx, mp_it in enumerate(mp_items_04, start=1):
                sc_num = int(mp_it.get('index', mp_idx) or mp_idx)
                sc_tag = f'S{sc_num:02d}'
                it_seed = build_scene_seed(eff_seed, sc_num, mp_q_04.get('global_seed_step', 'increment'), int(mp_it.get('seed_offset', 0) or 0))
                it_bus = dict(bus)
                it_bus['_in_mp_batch_item_04'] = True
                it_bus['multi_prompt_item_tag'] = sc_tag
                it_bus['multi_prompt_item_index'] = sc_num
                it_bus['multi_prompt_item_total'] = total_mp_04
                it_bus['multi_prompt_keep_vram_hot'] = (mp_idx < total_mp_04)
                it_bus['_mp_shared_vae_enc_cache'] = shared_vae_enc_cache_04
                it_bus['krea2_image_prompt'] = str(mp_it.get('b1') or '')
                it_bus['raw_user_scene_input'] = str(mp_it.get('prompt') or '')
                it_bus['image_negative_prompt'] = str(mp_it.get('img_neg') or image_negative_prompt or '')
                it_bus['adaptive_negative_prompt'] = str(mp_it.get('vid_neg') or adaptive_negative_prompt or '')
                sc_rp_file = str(mp_it.get('refpack_file') or 'Follow [13]').strip()
                sc_cont_mode = str(mp_it.get('continuity_mode') or 'standalone').strip().lower()
                if mp_rp_bypassed or sc_rp_file.lower() == 'none' or sc_cont_mode == 'standalone':
                    it_bus.pop('h3_refpack_spec', None)
                    it_bus.pop('h3_refmod_spec', None)
                elif sc_rp_file and sc_rp_file.lower() != 'follow [13]':
                    existing_rm = dict(it_bus.get('h3_refmod_spec') or {}) if isinstance(it_bus.get('h3_refmod_spec'), dict) else {}
                    existing_rm['file'] = sc_rp_file
                    existing_rm['role_filter'] = str(mp_it.get('refpack_role_filter') or 'ALL')
                    it_bus['h3_refmod_spec'] = existing_rm
                card_specs_04.append({
                    'mp_idx': mp_idx,
                    'sc_num': sc_num,
                    'sc_tag': sc_tag,
                    'it_seed': it_seed,
                    'it_bus': it_bus,
                    'mp_it': mp_it,
                    'cached_result': None,
                    'enc': None,
                    'sampled': None,
                })

            def _call_item_04(spec_c, *, phase_tag='', pos_in=None, neg_in=None, keep_hot=True):
                c_bus = dict(spec_c['it_bus'])
                c_bus['multi_prompt_keep_vram_hot'] = bool(keep_hot)
                if phase_tag:
                    c_bus['_mp_phase_04'] = phase_tag
                else:
                    c_bus.pop('_mp_phase_04', None)
                enc_info = spec_c.get('enc')
                if isinstance(enc_info, dict):
                    c_bus['pre_encoded_pos_cond'] = enc_info['positive']
                    c_bus['pre_encoded_neg_cond'] = enc_info['negative']
                    c_bus['pre_encoded_pos_str'] = enc_info['eff_pos_str']
                    c_bus['pre_encoded_neg_str'] = enc_info['eff_neg_str']
                    c_bus['pre_encoded_arch'] = enc_info['img_arch_04']
                    c_bus['_mp_flux_guidance_already_applied'] = bool(enc_info.get('flux_guidance_applied', False))
                samp_info = spec_c.get('sampled')
                if phase_tag == 'decode_and_save' and isinstance(samp_info, dict):
                    c_bus['_mp_deferred_s3_samples'] = samp_info['s3_samples_cpu']
                    c_bus['_mp_deferred_moss_wh'] = samp_info['moss_final_upscale_wh']
                mp_it_c = spec_c['mp_it']
                return EzCinematrixThreeStageAdapter.run_three_stage(
                    stage1_model=stage1_model,
                    stage2_model=stage2_model,
                    image_vae=image_vae,
                    source_image=source_image,
                    seed=spec_c['it_seed'],
                    handoff_percent=handoff_percent,
                    stage3_handoff_percent=stage3_handoff_percent,
                    stage1_steps=stage1_steps,
                    stage1_cfg=stage1_cfg,
                    stage1_sampler_name=stage1_sampler_name,
                    stage1_scheduler=stage1_scheduler,
                    stage2_steps=stage2_steps,
                    stage2_cfg=stage2_cfg,
                    stage2_sampler_name=stage2_sampler_name,
                    stage2_scheduler=stage2_scheduler,
                    final_width=final_width,
                    final_height=final_height,
                    upscale_method=upscale_method,
                    positive=pos_in,
                    negative=neg_in,
                    image_clip=image_clip,
                    krea2_image_prompt=str(mp_it_c.get('b1') or ''),
                    adaptive_negative_prompt=str(mp_it_c.get('vid_neg') or adaptive_negative_prompt or ''),
                    save_keyframe_to_disk=save_keyframe_to_disk,
                    save_metadata=save_metadata,
                    date_folder_format=date_folder_format,
                    metadata_storage=metadata_storage,
                    seed_mode='use_local_image_seed',
                    i2i_denoise=i2i_denoise,
                    enable_frequency_polish=enable_frequency_polish,
                    skin_blur_radius=skin_blur_radius,
                    skin_texture_strength=skin_texture_strength,
                    skin_polish_opacity=skin_polish_opacity,
                    anatomy_dock=anatomy_dock,
                    cinematrix_bus=c_bus,
                    image_negative_prompt=str(mp_it_c.get('img_neg') or image_negative_prompt or ''),
                    enable_nag=enable_nag,
                    nag_scale=nag_scale,
                    nag_tau=nag_tau,
                    nag_alpha=nag_alpha,
                    enable_face_detailer=enable_face_detailer,
                    face_detailer_denoise=face_detailer_denoise,
                    **_extra_kwargs,
                )

            batch_imgs_04 = []
            all_ui_04 = []
            batch_paths_04 = []
            last_stage3_04 = None
            last_bus_04 = dict(bus)
            last_anat_04 = None
            ref_hw_04 = None

            if use_three_phase_04:
                print(f"[EZ-04-3PHASE] 🚀 3-Fas VRAM-Låst Batch för {total_mp_04} bilder (1× CLIP/T5 -> 1× UNet -> 1× VAE — ZERO UNet/VAE-omladdning)...")
                # === PHASE 1: ENCODE ALL N PROMPTS ONCE WHILE TEXT ENCODER STAYS HOT ===
                encoded_any_04 = False
                for spec_c in card_specs_04:
                    p1_res = _call_item_04(spec_c, phase_tag='encode_only', pos_in=None, neg_in=None, keep_hot=True)
                    if isinstance(p1_res, dict) and p1_res.get('mp_phase') == 'encode_only':
                        spec_c['enc'] = p1_res
                        encoded_any_04 = True
                    else:
                        spec_c['cached_result'] = p1_res
                pending_specs_04 = [c for c in card_specs_04 if c['cached_result'] is None and isinstance(c.get('enc'), dict)]
                if encoded_any_04 and pending_specs_04:
                    if hasattr(comfy.model_management, 'unload_all_models'):
                        comfy.model_management.unload_all_models()
                    if hasattr(comfy.model_management, 'soft_empty_cache'):
                        comfy.model_management.soft_empty_cache()

                # === PHASE 2: SAMPLE ALL N LATENTS BACK-TO-BACK WITH UNET PINNED IN VRAM ===
                if pending_specs_04:
                    print(f"[EZ-04-3PHASE] 🎨 FAS 2/3: Samplar {len(pending_specs_04)}/{total_mp_04} latenter i följd med UNet låst i VRAM (0× T5/VAE-swap)...")
                    for p2_i, spec_c in enumerate(pending_specs_04, start=1):
                        print(f"[EZ-04-MULTI-PROMPT] 🖼️ Samplar kort {spec_c['sc_tag']} ({p2_i}/{len(pending_specs_04)}) | seed={spec_c['it_seed']} | {str(spec_c['mp_it'].get('prompt') or '')[:90]}")
                        p2_res = _call_item_04(
                            spec_c,
                            phase_tag='sample_only',
                            pos_in=spec_c['enc']['positive'],
                            neg_in=spec_c['enc']['negative'],
                            keep_hot=True,
                        )
                        if isinstance(p2_res, dict) and p2_res.get('mp_phase') == 'sample_only':
                            spec_c['sampled'] = p2_res
                        else:
                            spec_c['cached_result'] = p2_res
                    if hasattr(comfy.model_management, 'unload_all_models'):
                        comfy.model_management.unload_all_models()
                    if hasattr(comfy.model_management, 'soft_empty_cache'):
                        comfy.model_management.soft_empty_cache()

                # === PHASE 3: VAE DECODE + UPSCALE + POLISH + SAVE ALL N IMAGES ONCE ===
                decode_specs_04 = [c for c in card_specs_04 if c['cached_result'] is None and isinstance(c.get('sampled'), dict)]
                if decode_specs_04:
                    print(f"[EZ-04-3PHASE] 🧩 FAS 3/3: VAE-avkodar och sparar {len(decode_specs_04)}/{total_mp_04} bilder med VAE fast i VRAM...")
                for spec_c in card_specs_04:
                    if spec_c['cached_result'] is not None:
                        it_res = spec_c['cached_result']
                    else:
                        is_last_card_04 = (spec_c['mp_idx'] == total_mp_04)
                        it_res = _call_item_04(
                            spec_c,
                            phase_tag='decode_and_save',
                            pos_in=spec_c['enc']['positive'],
                            neg_in=spec_c['enc']['negative'],
                            keep_hot=(not is_last_card_04),
                        )
                    (it_img, it_lat, it_bus_out, it_anat) = it_res['result']
                    if isinstance(it_img, torch.Tensor) and it_img.ndim == 4 and it_img.shape[0] > 0:
                        if ref_hw_04 is None:
                            ref_hw_04 = (int(it_img.shape[1]), int(it_img.shape[2]))
                        elif (int(it_img.shape[1]), int(it_img.shape[2])) != ref_hw_04:
                            it_img = torch.nn.functional.interpolate(it_img.permute(0, 3, 1, 2), size=ref_hw_04, mode='bilinear', align_corners=False).permute(0, 2, 3, 1)
                        batch_imgs_04.append(it_img)
                    it_saved = str(it_bus_out.get('keyframe_saved_path', '') if isinstance(it_bus_out, dict) else '')
                    if it_saved:
                        batch_paths_04.append(it_saved)
                    for u_entry in ((it_res.get('ui') or {}).get('ez_images') or []):
                        u_cp = dict(u_entry)
                        u_cp.update({
                            'scene_tag': spec_c['sc_tag'],
                            'scene_index': spec_c['sc_num'],
                            'scene_total': total_mp_04,
                            'prompt_preview': str(spec_c['mp_it'].get('prompt') or '')[:140],
                            'seed': int(spec_c['it_seed']),
                            'saved_path': it_saved,
                        })
                        all_ui_04.append(u_cp)
                    last_stage3_04 = it_lat
                    last_bus_04 = dict(it_bus_out) if isinstance(it_bus_out, dict) else last_bus_04
                    last_anat_04 = it_anat
            else:
                print(f"[EZ-04-MULTI-PROMPT] 🚀 Kör {total_mp_04} prompter i sekvens...")
                for spec_c in card_specs_04:
                    print(f"[EZ-04-MULTI-PROMPT] 🖼️ Genererar kort {spec_c['sc_tag']} ({spec_c['mp_idx']}/{total_mp_04}) | seed={spec_c['it_seed']} | {str(spec_c['mp_it'].get('prompt') or '')[:90]}")
                    it_res = _call_item_04(spec_c, phase_tag='', pos_in=None, neg_in=None, keep_hot=(spec_c['mp_idx'] < total_mp_04))
                    (it_img, it_lat, it_bus_out, it_anat) = it_res['result']
                    if isinstance(it_img, torch.Tensor) and it_img.ndim == 4 and it_img.shape[0] > 0:
                        if ref_hw_04 is None:
                            ref_hw_04 = (int(it_img.shape[1]), int(it_img.shape[2]))
                        elif (int(it_img.shape[1]), int(it_img.shape[2])) != ref_hw_04:
                            it_img = torch.nn.functional.interpolate(it_img.permute(0, 3, 1, 2), size=ref_hw_04, mode='bilinear', align_corners=False).permute(0, 2, 3, 1)
                        batch_imgs_04.append(it_img)
                    it_saved = str(it_bus_out.get('keyframe_saved_path', '') if isinstance(it_bus_out, dict) else '')
                    if it_saved:
                        batch_paths_04.append(it_saved)
                    for u_entry in ((it_res.get('ui') or {}).get('ez_images') or []):
                        u_cp = dict(u_entry)
                        u_cp.update({
                            'scene_tag': spec_c['sc_tag'],
                            'scene_index': spec_c['sc_num'],
                            'scene_total': total_mp_04,
                            'prompt_preview': str(spec_c['mp_it'].get('prompt') or '')[:140],
                            'seed': int(spec_c['it_seed']),
                            'saved_path': it_saved,
                        })
                        all_ui_04.append(u_cp)
                    last_stage3_04 = it_lat
                    last_bus_04 = dict(it_bus_out) if isinstance(it_bus_out, dict) else last_bus_04
                    last_anat_04 = it_anat

            batched_tensor_04 = torch.cat(batch_imgs_04, dim=0) if batch_imgs_04 else torch.zeros((1, max(64, int(final_height or 512)), max(64, int(final_width or 512)), 3))
            for _tmp_k in ('_in_mp_batch_item_04', 'multi_prompt_keep_vram_hot', '_mp_phase_04', '_mp_deferred_s3_samples', '_mp_deferred_moss_wh', '_mp_shared_vae_enc_cache', '_mp_i2i_vae_cache_hit', '_mp_flux_guidance_already_applied'):
                last_bus_04.pop(_tmp_k, None)
            last_bus_04['multi_prompt_batch_paths'] = batch_paths_04
            last_bus_04['multi_prompt_batch_count'] = len(batch_imgs_04)
            last_bus_04['keyframe_image'] = batched_tensor_04
            return {'ui': {'ez_images': all_ui_04}, 'result': (batched_tensor_04, last_stage3_04, last_bus_04, last_anat_04)}
        rating_tier = str(bus.get('content_rating_tier', '') or '').strip().lower()
        if not rating_tier:
            raw_rm = str(bus.get('content_rating_mode', 'Uncensored')).lower()
            rating_tier = 'sfw' if raw_rm.startswith('sfw') else ('nsfw_explicit' if 'explicit' in raw_rm else 'uncensored_action')
        is_nsfw = (rating_tier != 'sfw')
        import re
        raw_style = str(bus.get('style_target', '') or '').strip().lower()
        try:
            from .adapter_ez_02_cinematrix_qwenvl_timeline import _ACTIVE_QWENVL_SCENE_STATE
            if isinstance(_ACTIVE_QWENVL_SCENE_STATE, dict):
                q_st = str(_ACTIVE_QWENVL_SCENE_STATE.get('style_target', '') or '').strip().lower()
                if q_st:
                    raw_style = q_st
        except Exception:
            pass
        try:
            from server import PromptServer
            ps = getattr(PromptServer, 'instance', None)
            pq = getattr(ps, 'prompt_queue', None) if ps is not None else None
            running = getattr(pq, 'currently_running', None) if pq is not None else None
            if isinstance(running, dict) and len(running) > 0:
                active_item = next(iter(running.values()))
                p_graph = active_item[2] if isinstance(active_item, (list, tuple)) and len(active_item) > 2 and isinstance(active_item[2], dict) else None
                if isinstance(p_graph, dict):
                    for n_def in p_graph.values():
                        if isinstance(n_def, dict) and ('QwenVL' in str(n_def.get('class_type', '')) or 'EZ_02' in str(n_def.get('class_type', ''))):
                            n_in = n_def.get('inputs') if isinstance(n_def.get('inputs'), dict) else {}
                            cand_st = str(n_in.get('style_target', '') or '').strip().lower()
                            if cand_st and not isinstance(n_in.get('style_target'), list) and cand_st not in ('random', 'custom'):
                                raw_style = cand_st
                            break
        except Exception:
            pass
        if not raw_style:
            p_low = str(krea2_image_prompt or '').lower()
            for st_cand in ('dark-fantasy-real', 'dark-fantasy-cgi', 'dark-fantasy', 'cinematic-film-35mm', 'unreal-engine-5', 'semi-real', 'cartoonish', 'anime', 'realism'):
                if st_cand in p_low or st_cand.replace('-', ' ') in p_low:
                    raw_style = st_cand
                    break
        style_low = 'original' if (not raw_style or raw_style.startswith('original')) else raw_style
        bus['style_target'] = style_low
        style_slug = re.sub(r'[^a-zA-Z0-9_-]+', '_', style_low).strip('_-') or 'original'
        from ..EZ_ENGINES.engine_ez_02_cinematrix_qwenvl_timeline import (
            _parse_subject_age_years,
            _build_age_authority_profile,
            _has_explicit_facial_metal_request,
            _scrub_unrequested_facial_metal,
            _extract_prompt_morphology_profile,
            _scrub_leaked_reference_slot_meta_from_image_prompt,
            _inject_character_identity_sheet_into_prompt,
            _merge_custom_and_auto_negative_guards,
            get_negative_prompt_entry,
            sanitize_modern_dit_negative_prompt,
        )
        neg_fb_04 = get_negative_prompt_entry('IMAGE_NEGATIVE', 'fallback')
        neg_sfw_04 = get_negative_prompt_entry('IMAGE_NEGATIVE', 'sfw_extra') if rating_tier == 'sfw' else ''
        default_core_neg = ', '.join([p for p in (neg_sfw_04, neg_fb_04) if p])
        eff_pos_str = str(krea2_image_prompt or bus.get('krea2_image_prompt', '') or '').strip()
        trig_words = str(bus.get('image_trigger_words', '') or '').strip()
        if eff_pos_str and trig_words and (trig_words.lower() not in eff_pos_str.lower()):
            eff_pos_str = f'{trig_words}, {eff_pos_str}'.strip(', ')
        if eff_pos_str:
            eff_pos_str = _scrub_leaked_reference_slot_meta_from_image_prompt(eff_pos_str, strip_subject_xml_tags=True)
        wants_face_metal = _has_explicit_facial_metal_request(eff_pos_str)
        _sb14_04 = {}
        try:
            from ..EZ_ENGINES.engine_ez_13_cinematrix_omni_reference_loader import _detect_graph_switchboard_14_bypass_flags
            _sb14_04 = _detect_graph_switchboard_14_bypass_flags()
        except Exception:
            _sb14_04 = {}
        bypass_omni_04 = bool(bus.get('bypass_omni_reference', False) or _sb14_04.get('bypass_omni_reference', False))
        bypass_refpack_04 = bool(bus.get('bypass_refpack_builder', False) or _sb14_04.get('bypass_refpack_builder', False))
        is_explicit_01_t2i_04 = bool(bus.get('canvas_01_executed', False)) and str(bus.get('canvas_01_generation_mode', '') or '').strip().upper().startswith('T2I')
        _raw_omni_04 = {} if bypass_omni_04 else (dict(bus.get('omni_reference_bundle')) if isinstance(bus.get('omni_reference_bundle'), dict) else {})
        _cand_rp_04 = (
            _raw_omni_04.get('h3_refmod_spec')
            if isinstance(_raw_omni_04.get('h3_refmod_spec'), dict)
            else (
                bus.get('h3_refpack_spec')
                if isinstance(bus.get('h3_refpack_spec'), dict)
                else (bus.get('h3_refmod_spec') if isinstance(bus.get('h3_refmod_spec'), dict) else None)
            )
        )
        _keep_explicit_ez13_rp_04 = bool(
            (not bypass_omni_04)
            and isinstance(_cand_rp_04, dict)
            and bool(_cand_rp_04.get('explicit_ez13_refpack', False))
            and not bool(_cand_rp_04.get('auto_bridged_from_ez15', False))
            and (
                str(_cand_rp_04.get('file', 'None') or 'None').strip() not in ('', 'None')
                or str(_cand_rp_04.get('file_b', 'None') or 'None').strip() not in ('', 'None')
            )
        )
        _scrub_refpack_04 = bool(bypass_refpack_04 and not _keep_explicit_ez13_rp_04)
        if bypass_refpack_04:
            bus['bypass_refpack_builder'] = True
        if _scrub_refpack_04:
            bus.pop('h3_refpack_spec', None)
            bus.pop('h3_refmod_spec', None)
        if _scrub_refpack_04 and _raw_omni_04:
            _raw_omni_04['h3_refpack_spec'] = None
            _raw_omni_04['h3_refmod_spec'] = None
            _raw_omni_04['t2i_free_refpack_mode'] = False
            if bool(_raw_omni_04.get('slot1_from_refpack', False)):
                _raw_omni_04['master_composite_image'] = None
                _raw_omni_04['raw_slot1_fullres'] = None
                _raw_omni_04['clean_slot1_image'] = None
                _raw_omni_04['slot1_character_ref_image'] = None
                _raw_omni_04['has_slot1_image'] = False
                _raw_omni_04['slot1_from_refpack'] = False
            if bool(_raw_omni_04.get('slot2_from_refpack', False)):
                _raw_omni_04['slot2_person_image'] = None
                _raw_omni_04['slot2_raw_fullres_image'] = None
                _raw_omni_04['slot2_face_crop'] = None
                _raw_omni_04['slot2_from_refpack'] = False
                bus['ref_image_2_person'] = None
                bus['has_ref_image_2'] = False
            if bool(_raw_omni_04.get('slot3_from_refpack', False)):
                _raw_omni_04['slot3_clothing_image'] = None
                _raw_omni_04['slot3_raw_image'] = None
                _raw_omni_04['slot3_from_refpack'] = False
                bus['ref_image_3_clothing'] = None
                bus['has_ref_image_3'] = False
            if bool(_raw_omni_04.get('slot4_from_refpack', False)):
                _raw_omni_04['slot4_background_image'] = None
                _raw_omni_04['slot4_from_refpack'] = False
                bus['ref_image_4_background'] = None
                bus['has_ref_image_4'] = False
            bus['omni_reference_bundle'] = _raw_omni_04
        _rp_spec_04 = None if _scrub_refpack_04 else (_raw_omni_04.get('h3_refmod_spec') if isinstance(_raw_omni_04.get('h3_refmod_spec'), dict) else (bus.get('h3_refmod_spec') if isinstance(bus.get('h3_refmod_spec'), dict) else None))
        has_t2i_refpack_04 = False
        if not _scrub_refpack_04:
            if bool(_raw_omni_04.get('t2i_free_refpack_mode', False)):
                has_t2i_refpack_04 = True
            elif _rp_spec_04 and str(_rp_spec_04.get('file', 'None')) not in ('', 'None'):
                try:
                    from ..EZ_ENGINES.engine_ez_h3_refpack import is_refpack_entry_enabled
                    has_t2i_refpack_04 = any(
                        is_refpack_entry_enabled(
                            r_vis,
                            role_filter=str(_rp_spec_04.get('role_filter', 'ALL') or 'ALL'),
                            enabled_roles=_rp_spec_04.get('enabled_roles') if isinstance(_rp_spec_04.get('enabled_roles'), dict) else None,
                            disabled_slots=_rp_spec_04.get('disabled_slots', ''),
                        )
                        for r_vis in ('character', 'outfit', 'location', 'item', 'style')
                    )
                except Exception:
                    has_t2i_refpack_04 = True
        eff_suppress_01_t2i_04 = bool(is_explicit_01_t2i_04 and not has_t2i_refpack_04)
        omni_probe_04 = {} if (bypass_omni_04 or eff_suppress_01_t2i_04) else _raw_omni_04
        ref_probe_04 = None if eff_suppress_01_t2i_04 else (source_image if (isinstance(source_image, torch.Tensor) and source_image.numel() > 0 and float(source_image.detach().abs().max().item()) > 1e-04) else (omni_probe_04.get('raw_slot1_fullres') if isinstance(omni_probe_04.get('raw_slot1_fullres'), torch.Tensor) else (omni_probe_04.get('master_composite_image') if isinstance(omni_probe_04.get('master_composite_image'), torch.Tensor) else (omni_probe_04.get('slot2_person_image') if isinstance(omni_probe_04.get('slot2_person_image'), torch.Tensor) else bus.get('ingest_image')))))
        raw_user_04 = str(bus.get('raw_user_scene_input', '') or '').strip()
        morph_04 = _extract_prompt_morphology_profile(raw_user_04 if raw_user_04 else eff_pos_str)
        has_orc_tusks_04 = bool(morph_04['has_tusks'])
        if not has_orc_tusks_04 and eff_pos_str:
            eff_pos_str = re.sub(r'(?i)^Featuring\s+a\s+orc\s+warrior\s+with\s+deep\s+crimson-red\s+skin\s+and\s+two\s+sharp\s+protruding\s+white\s+lower-jaw\s+tusks[^,]*,\s*', '', eff_pos_str).strip()
        is_crimson_orc_ref_04 = bool(morph_04['has_orc'] or morph_04['has_tusks']) and _detect_crimson_orc_reference_bhwc(ref_probe_04)
        has_other_species_04 = bool(morph_04['has_boar'] or morph_04['has_dragon'] or morph_04['has_ogre_troll'] or morph_04['has_human'])
        ref_subj_04 = 'warrior' if has_other_species_04 else 'orc warrior'
        if is_crimson_orc_ref_04 and eff_pos_str and morph_04['feat_desc']:
            eff_pos_str = re.sub(
                r'(?i)\b(?:female\s+)?elf\b',
                f"{ref_subj_04} with deep crimson-red skin and {morph_04['feat_desc']}",
                eff_pos_str,
            )
        age_diff_04 = str(bus.get('age_difference', '') or '').strip().lower()
        is_single_subj_04 = ('single subject' in age_diff_04) or age_diff_04.startswith(('none', 'single'))
        has_multi_cast_04 = (not is_single_subj_04) and (int(bus.get('main_cast_count', 1) or 1) >= 2)
        if not wants_face_metal and eff_pos_str:
            eff_pos_str = _scrub_unrequested_facial_metal(eff_pos_str, eff_pos_str)
        raw_age_04 = str(bus.get('subject_1_age', '') or '').strip()
        if not raw_age_04:
            try:
                from .adapter_ez_02_cinematrix_qwenvl_timeline import _ACTIVE_QWENVL_SCENE_STATE
                if isinstance(_ACTIVE_QWENVL_SCENE_STATE, dict):
                    raw_age_04 = str(_ACTIVE_QWENVL_SCENE_STATE.get('subject_1_age', '') or '').strip()
            except Exception:
                pass
        if not raw_age_04 and eff_pos_str:
            m_age_p = re.search(r'(?i)\b(\d{1,2}[-\s]?year[-\s]?old)\b', eff_pos_str)
            if m_age_p:
                raw_age_04 = m_age_p.group(1)
        age_years = int(bus.get('subject_1_age_num') or _parse_subject_age_years(raw_age_04 or '25-year-old'))
        age_prof_04 = _build_age_authority_profile(raw_age_04 or f'{age_years}-year-old', has_orc_tusks=has_orc_tusks_04, allow_facial_metal=wants_face_metal, style_target=style_low, tusk_descriptor=morph_04['feat_desc'])
        bus['subject_1_age'] = age_prof_04['age_label']
        bus['subject_1_age_num'] = age_years
        img_arch_04 = str(bus.get('active_image_arch') or getattr(stage1_model, '_ez_image_arch', 'krea2') or 'krea2').strip().lower()
        _inner_m_04 = getattr(stage1_model, 'model', None)
        _inner_cls_04 = type(_inner_m_04).__name__.lower() if _inner_m_04 is not None else ''
        if _inner_cls_04 in ('sdxl', 'sdxlrefiner', 'sdxl_refiner') and img_arch_04 not in ('illustrious', 'pony', 'sdxl'):
            _u04_low = os.path.basename(str(bus.get('active_image_unet', '') or '').replace('\\', '/')).lower()
            img_arch_04 = 'illustrious' if any((ik in _u04_low for ik in ('illustrious', 'ilxl', 'noob', 'wai', 'hassaku', 'oneobsession', 'obsessed'))) else ('pony' if any((pk in _u04_low for pk in ('pony', 'pdxl'))) else 'sdxl')
            bus['active_image_arch'] = img_arch_04
            print(f'[EZ-04-ARCH-TRUTH] 🛡️ Laddad modell är SDXL ({type(_inner_m_04).__name__}) -> växlar sampler-arkitektur till "{img_arch_04}".')
        is_sdxl_arch_04 = img_arch_04 in ('illustrious', 'pony', 'sdxl')
        if eff_pos_str:
            pos_head_low = eff_pos_str[:180].lower()
            if style_low == 'anime' and '2d japanese' not in pos_head_low and 'anime screencap' not in pos_head_low and not is_sdxl_arch_04:
                eff_pos_str = f'Authentic flat 2D Japanese TV anime cel-shaded keyframe screenshot (anime screencap, flat color, cel shading), crisp black ink lineart outlines, discrete 2-tone flat cel shadows without 3D gradients, flat 2D anime eyes, {eff_pos_str}'
            elif style_low == 'cartoonish' and '2d western cartoon' not in pos_head_low and 'cel-shaded cartoon' not in pos_head_low and not is_sdxl_arch_04:
                eff_pos_str = f'Authentic flat 2D Western cartoon cel-shaded animation frame, bold black ink outlines, discrete flat 2D cel color fills without 3D gradients, {eff_pos_str}'
            elif style_low == 'realism' and morph_04['has_fantasy_anatomy'] and 'live-action practical-effects' not in eff_pos_str[:220].lower() and not is_sdxl_arch_04:
                eff_pos_str = f'RAW unretouched 35mm ARRI Alexa 65 live-action cinema photograph with real biological skin epidermis, natural subsurface scattering, and real physical bone structure (strictly live-action camera photography, never a 2D painting or illustration), {eff_pos_str}'
            feat_04 = morph_04['feat_desc']
            if is_crimson_orc_ref_04 and feat_04 and 'crimson-red skin' not in eff_pos_str[:320].lower() and 'deep red skin' not in eff_pos_str[:320].lower():
                eff_pos_str = f'Featuring a {ref_subj_04} with deep crimson-red skin and {feat_04}, {eff_pos_str}'
            elif has_orc_tusks_04 and feat_04 and 'tusk' not in eff_pos_str[:320].lower() and 'boar' not in eff_pos_str[:320].lower():
                eff_pos_str = f'Featuring {feat_04}, {eff_pos_str}'
        explicit_img_neg_in = str(image_negative_prompt or '').strip()
        bus_img_neg_04 = str(bus.get('image_negative_prompt', '') or '').strip()
        bus_vid_neg_04 = str(bus.get('video_negative_prompt', '') or bus.get('adaptive_negative_prompt', '') or '').strip()
        bus_univ_img_guards_04 = str(bus.get('universal_continuity_img_guards', '') or '').strip()
        wired_adapt_neg = str(adaptive_negative_prompt or '').strip()
        if explicit_img_neg_in:
            eff_neg_str = _merge_custom_and_auto_negative_guards(explicit_img_neg_in, bus_univ_img_guards_04, strip_audio_video=True, max_terms=0)
        elif bus_img_neg_04 and (not wired_adapt_neg or wired_adapt_neg == bus_vid_neg_04):
            eff_neg_str = bus_img_neg_04
        else:
            eff_neg_str = _merge_custom_and_auto_negative_guards(wired_adapt_neg or bus_img_neg_04 or default_core_neg, bus_univ_img_guards_04, strip_audio_video=True, max_terms=0)
        if not has_orc_tusks_04 and eff_neg_str:
            eff_neg_str = re.sub(r'(?i)\([^()]*missing\s+tusks[^()]*\),\s*', '', eff_neg_str).strip()
        eff_neg_str = re.sub(r'(?i)\bmale\s+orc\s+face\b', 'masculine male jaw', eff_neg_str)
        has_human_subj_04 = _prompt_has_human_subject_04(
            eff_pos_str,
            raw_user_04,
            has_char_lora=bool(bus.get('has_character_lora', False)),
            has_person_ref=(ref_probe_04 is not None),
            is_non_human_bus=bool(bus.get('is_non_human_subject', False)),
        )
        age_neg_clean_04 = sanitize_modern_dit_negative_prompt(age_prof_04['neg_tokens'], strip_audio_video=True, strip_cjk=True, max_terms=6) if has_human_subj_04 else ''
        if age_neg_clean_04 and age_neg_clean_04[:20].lower() not in eff_neg_str.lower():
            eff_neg_str = f'{age_neg_clean_04}, {eff_neg_str}'
        if has_orc_tusks_04 and 'missing tusks' not in eff_neg_str[:260].lower():
            orc_skin_neg = 'tan human skin, brown human skin, peach human skin, elf without tusks, ' if is_crimson_orc_ref_04 else ''
            base_tusk_neg = sanitize_modern_dit_negative_prompt(morph_04['neg_guard'], strip_audio_video=True, strip_cjk=True) if morph_04['neg_guard'] else 'missing tusks, no tusks, mouth without tusks, hidden tusks, human teeth without tusks'
            eff_neg_str = f'{orc_skin_neg}{base_tusk_neg}, {eff_neg_str}'
        eff_neg_head_04 = eff_neg_str[:260].lower()
        style_neg_04 = get_negative_prompt_entry('STYLE_NEGATIVES', style_low)
        if style_neg_04:
            style_probe_04 = style_neg_04.split(',')[0].strip().lower()
            if style_probe_04 and style_probe_04 not in eff_neg_head_04:
                eff_neg_str = f'{style_neg_04}, {eff_neg_str}' if eff_neg_str else style_neg_04
        # Always strip SD1.5 (:1.6–:1.95) weight inflation, audio/camera-motion noise, and CJK Wan spam for Krea 2 / Flux / MOSS / Qwen-Image
        has_custom_img_neg_04 = bool(explicit_img_neg_in or bus.get('custom_image_negative_override_active'))
        eff_neg_term_budget_04 = 0 if is_sdxl_arch_04 else (76 if has_custom_img_neg_04 else 56)
        eff_neg_str = sanitize_modern_dit_negative_prompt(eff_neg_str, strip_audio_video=True, strip_cjk=True, max_terms=eff_neg_term_budget_04)
        bus['krea2_image_prompt'] = eff_pos_str
        bus['image_negative_prompt'] = eff_neg_str
        if not bus.get('adaptive_negative_prompt'):
            bus['adaptive_negative_prompt'] = eff_neg_str
        omni_b = {} if bypass_omni_04 else (bus.get('omni_reference_bundle') if isinstance(bus.get('omni_reference_bundle'), dict) else {})
        has_vid_scene_04 = bool(omni_b.get('has_video_scene_template', False)) and not is_explicit_01_t2i_04
        s5_two_p_04 = bool(omni_b.get('s5_has_two_people', False))
        sat_str_04 = float(bus.get('color_saturation_strength', dock_cfg.get('color_saturation_strength', 0.80)) or 0.80)
        bus['color_saturation_strength'] = sat_str_04
        dock_cfg['color_saturation_strength'] = sat_str_04
        dock_cfg['s5_has_two_people'] = s5_two_p_04
        def _valid_px_04(t_cand):
            return t_cand if (isinstance(t_cand, torch.Tensor) and t_cand.numel() > 0 and float(t_cand.detach().abs().max().item()) > 1e-04) else None
        has_active_inpaint_mask = (not eff_suppress_01_t2i_04) and bool(omni_b.get('has_inpaint_mask', False)) and _valid_px_04(omni_b.get('inpaint_mask')) is not None
        has_direct_src = (not is_explicit_01_t2i_04) and (_valid_px_04(source_image) is not None)
        has_omni_src = (not is_explicit_01_t2i_04) and bool(omni_b.get('active') and omni_b.get('has_image_slots', True) and not omni_b.get('suppressed_by_01_t2i', False)) and (_valid_px_04(omni_b.get('master_composite_image')) is not None or _valid_px_04(omni_b.get('raw_slot1_fullres')) is not None)
        has_omni_extra_refs_04 = (not eff_suppress_01_t2i_04) and bool(omni_b.get('active') and not omni_b.get('suppressed_by_01_t2i', False)) and any(_valid_px_04(omni_b.get(rk)) is not None for rk in ('slot2_person_image', 'slot3_clothing_image', 'slot4_background_image'))
        char_sheet_04 = bus.get('character_identity_sheet') if isinstance(bus.get('character_identity_sheet'), dict) else {}
        if (not has_direct_src) and (not has_omni_src) and char_sheet_04.get('summary') and (not bool(bus.get('is_non_human_subject', False))) and eff_pos_str:
            eff_pos_str = _inject_character_identity_sheet_into_prompt(eff_pos_str, char_sheet_04, user_scene_input=raw_user_04)
            bus['krea2_image_prompt'] = eff_pos_str
        is_t2i_mode = eff_suppress_01_t2i_04 or (
            str(bus.get('generation_mode', 'I2I') or 'I2I').upper().startswith('T2I')
            and not bool(bus.get('has_source_image', False))
            and not has_direct_src
            and not has_omni_src
            and not has_omni_extra_refs_04
            and not has_active_inpaint_mask
            and not has_vid_scene_04
        )
        if is_t2i_mode:
            raw_src = None
            ref_p = None
            ref_p_full = None
            ref_c = None
            ref_bg = None
        else:
            omni_src_cand = _valid_px_04(omni_b.get('master_composite_image')) if _valid_px_04(omni_b.get('master_composite_image')) is not None else _valid_px_04(omni_b.get('raw_slot1_fullres'))
            raw_src = source_image if has_direct_src else (omni_src_cand if (has_omni_src and omni_src_cand is not None) else _valid_px_04(bus.get('ingest_image')))
            ref_p = _valid_px_04(omni_b.get('slot2_person_image')) if (omni_b.get('active') and _valid_px_04(omni_b.get('slot2_person_image')) is not None) else _valid_px_04(bus.get('ref_image_2_person'))
            ref_p_full = _valid_px_04(omni_b.get('slot2_raw_fullres_image')) if _valid_px_04(omni_b.get('slot2_raw_fullres_image')) is not None else ref_p
            ref_c = _valid_px_04(omni_b.get('slot3_clothing_image')) if (omni_b.get('active') and _valid_px_04(omni_b.get('slot3_clothing_image')) is not None) else _valid_px_04(bus.get('ref_image_3_clothing'))
            ref_bg = _valid_px_04(omni_b.get('slot4_background_image')) if (omni_b.get('active') and _valid_px_04(omni_b.get('slot4_background_image')) is not None) else _valid_px_04(bus.get('ref_image_4_background'))
        s2_focus_04 = str(omni_b.get('slot2_focus_mode', '') or '').strip().lower()
        s2_id_str_04 = float(omni_b.get('slot2_identity_strength', 0.88) or 0.88)
        s2_ad_denoise_04 = float(omni_b.get('slot2_adetailer_denoise', 0.32) or 0.32)
        eff_src_img = _valid_px_04(raw_src) if not is_t2i_mode else None
        same_s1_s2_04 = bool(omni_b.get('same_s1_s2', False))
        if (not same_s1_s2_04) and eff_src_img is not None and ref_p_full is not None:
            try:
                import torch.nn.functional as _F_s12
                _s1_chk = eff_src_img[:1, :, :, :3].detach().cpu().float().permute(0, 3, 1, 2)
                _s2_chk = ref_p_full[:1, :, :, :3].detach().cpu().float().permute(0, 3, 1, 2)
                _s1_sm = _F_s12.interpolate(_s1_chk, size=(64, 64), mode='bilinear', align_corners=False)
                _s2_sm = _F_s12.interpolate(_s2_chk, size=(64, 64), mode='bilinear', align_corners=False)
                if float((_s1_sm - _s2_sm).abs().mean().item()) < 0.018:
                    same_s1_s2_04 = True
                    print('[EZ-04-SLOT2-SELF-GUARD] 🛡️ Slot #1 och Slot #2 innehåller exakt samma bild -> Stänger av redundant Slot #2 FaceSwap & decouple-override (0% självkollision).')
            except Exception:
                pass
        has_slot2_single_identity_04 = bool(ref_p is not None and (not same_s1_s2_04) and not has_multi_cast_04 and 'dual_subject' not in s2_focus_04)
        s3_ootd_str = float(omni_b.get('slot3_ootd_strength', 0.85) or 0.85)
        s3_pres_nh = bool(omni_b.get('slot3_preserve_neck_and_hands', True))
        s4_relight = float(omni_b.get('slot4_horizon_relight_match', 0.55) or 0.55) if (ref_bg is not None) else 0.0
        active_unet_probe_04 = str(bus.get('active_image_unet') or getattr(stage1_model, '_ez_active_image_unet', '') or '')
        is_flux_dedistilled_04 = bool(img_arch_04 == 'flux' and (bus.get('flux_dedistilled_active', False) or getattr(stage1_model, '_ez_flux_dedistilled_active', False) or _is_flux_dedistilled_name_04(active_unet_probe_04)))
        is_baked_img_turbo = bool((not is_flux_dedistilled_04) and (bus.get('baked_in_image_turbo', False) or getattr(stage1_model, '_ez_baked_in_turbo', False)))
        is_sdxl_dmd2_04 = bool(is_sdxl_arch_04 and (bus.get('sdxl_dmd2_active', False) or getattr(stage1_model, '_ez_sdxl_dmd2_active', False) or getattr(stage1_model, '_ez_baked_sdxl_turbo', False)))
        is_flux_schnell_04 = bool(img_arch_04 == 'flux' and (not is_flux_dedistilled_04) and (bus.get('flux_schnell_active', False) or getattr(stage1_model, '_ez_flux_schnell_active', False)))
        has_flux_turbo_04 = bool(img_arch_04 == 'flux' and (bus.get('flux_turbo_lora_active', False) or getattr(stage1_model, '_ez_flux_turbo_lora_active', False)))
        has_moss_turbo_04 = bool(img_arch_04 == 'moss_image' and (bus.get('moss_dmd_turbo_active', False) or getattr(stage1_model, '_ez_moss_dmd_turbo_active', False)))
        has_anima_turbo_04 = bool(img_arch_04 == 'anima' and (bus.get('anima_turbo_active', False) or getattr(stage1_model, '_ez_anima_turbo_active', False)))
        auto_cfg_04 = _apply_beginner_multi_arch_sampler_autopilot(
            img_arch=img_arch_04,
            style_low=style_low,
            stage1_steps=stage1_steps,
            stage1_cfg=stage1_cfg,
            stage1_sampler_name=stage1_sampler_name,
            stage1_scheduler=stage1_scheduler,
            stage2_steps=stage2_steps,
            stage2_cfg=stage2_cfg,
            handoff_percent=handoff_percent,
            final_width=final_width,
            final_height=final_height,
            is_baked_img_turbo=is_baked_img_turbo,
            is_sdxl_dmd2=is_sdxl_dmd2_04,
            is_flux_schnell=is_flux_schnell_04,
            has_flux_turbo_lora=has_flux_turbo_04,
            has_moss_turbo_lora=has_moss_turbo_04,
            has_anima_turbo=has_anima_turbo_04,
            is_flux_dedistilled=is_flux_dedistilled_04,
        )
        stage1_steps = auto_cfg_04['stage1_steps']
        stage1_cfg = auto_cfg_04['stage1_cfg']
        stage1_sampler_name = auto_cfg_04['stage1_sampler_name']
        stage1_scheduler = auto_cfg_04['stage1_scheduler']
        stage2_steps = auto_cfg_04['stage2_steps']
        stage2_cfg = auto_cfg_04['stage2_cfg']
        handoff_percent = auto_cfg_04['handoff_percent']
        final_width = auto_cfg_04['final_width']
        final_height = auto_cfg_04['final_height']
        if auto_cfg_04['log_msg']:
            print(auto_cfg_04['log_msg'])
        krea_sig = _compute_krea2_generation_signature(bus=bus, eff_pos_str=eff_pos_str, style_low=style_low, rating_tier=rating_tier, eff_seed=eff_seed, seed_mode=seed_mode, handoff_percent=handoff_percent, stage3_handoff_percent=stage3_handoff_percent, stage1_steps=stage1_steps, stage1_cfg=stage1_cfg, stage1_sampler_name=stage1_sampler_name, stage1_scheduler=stage1_scheduler, stage2_steps=stage2_steps, stage2_cfg=stage2_cfg, stage2_sampler_name=stage2_sampler_name, stage2_scheduler=stage2_scheduler, final_width=final_width, final_height=final_height, upscale_method=upscale_method, i2i_denoise=i2i_denoise, enable_frequency_polish=enable_frequency_polish, skin_blur_radius=skin_blur_radius, skin_texture_strength=skin_texture_strength, skin_polish_opacity=skin_polish_opacity, dock_cfg=dock_cfg, ref_tensors=(eff_src_img, ref_p, ref_c, ref_bg))
        cached_hit = _try_load_cached_krea2_keyframe(krea_sig, force_reuse_latest=('reuse_latest' in mode_low))
        if cached_hit is not None:
            (c_img, c_s3, c_anat, c_ui, c_fname, c_seed) = cached_hit
            print(f'[EZ-KREA2-CACHE] ⚡ Ingen ändring i Krea 2-parametrar ({c_fname or "RAM"}) -> Hoppar över bildgenerering och skickar senaste bilden direkt till MiniMax!')
            vid_meta_cache = _resolve_pipeline_video_model_metadata(bus)
            prev_kf_meta = dict(_KREA2_KEYFRAME_VAULT.get('krea2_saved_metadata') or {})
            if prev_kf_meta:
                prev_kf_meta.update({k: v for k, v in vid_meta_cache.items() if v})
                if bus.get('h3_video_timeline_prompt'):
                    prev_kf_meta['h3_video_timeline_prompt'] = str(bus.get('h3_video_timeline_prompt'))
                bus['krea2_saved_metadata'] = prev_kf_meta
            sc_cached = str(_KREA2_KEYFRAME_VAULT.get('keyframe_sidecar_path') or '')
            if sc_cached and Path(sc_cached).exists() and prev_kf_meta:
                try:
                    Path(sc_cached).write_text(json.dumps(prev_kf_meta, indent=2, ensure_ascii=False), encoding='utf-8')
                    bus['keyframe_sidecar_path'] = sc_cached
                except Exception:
                    pass
            bus['keyframe_ready'] = True
            bus['keyframe_image'] = c_img
            if c_fname:
                bus['keyframe_filename'] = c_fname
            bus['image_sampler_seed'] = int(c_seed or eff_seed)
            bus = _sanitize_bus_for_video_handoff(bus)
            return {'ui': {'ez_images': c_ui}, 'result': (c_img, c_s3, bus, c_anat)}
        prev_style_key = getattr(stage1_model, '_ez_applied_style_age_key', None) if stage1_model is not None else None
        did_rebuild_04 = False
        try:
            from ..EZ_ENGINES.engine_ez_03_cinematrix_image_lora_splitter import rebuild_models_for_style_target
            (stage1_model, stage2_model, image_clip) = rebuild_models_for_style_target(stage1_model, stage2_model, image_clip, style_low, age_years=age_years, has_orc_tusks=has_orc_tusks_04)
            did_rebuild_04 = (prev_style_key is not None and getattr(stage1_model, '_ez_applied_style_age_key', None) != prev_style_key)
        except Exception:
            pass
        def _cond_feat_dim_04(c_obj):
            try:
                if isinstance(c_obj, (list, tuple)) and c_obj and isinstance(c_obj[0], (list, tuple)) and c_obj[0]:
                    t0 = c_obj[0][0]
                    if hasattr(t0, 'shape') and len(t0.shape) >= 1:
                        return int(t0.shape[-1])
            except Exception:
                pass
            return 0

        def _cond_has_pooled_04(c_obj) -> bool:
            try:
                if isinstance(c_obj, (list, tuple)) and c_obj and isinstance(c_obj[0], (list, tuple)) and len(c_obj[0]) >= 2 and isinstance(c_obj[0][1], dict):
                    return c_obj[0][1].get('pooled_output') is not None
            except Exception:
                pass
            return False

        def _cond_matches_arch_04(c_obj, arch_tag: str) -> bool:
            if c_obj is None:
                return False
            a_low = str(arch_tag or '').strip().lower()
            if a_low in ('sdxl', 'pony', 'illustrious') and not _cond_has_pooled_04(c_obj):
                return False
            fdim = _cond_feat_dim_04(c_obj)
            if fdim <= 0:
                return True
            if a_low == 'krea2':
                return fdim == 30720
            if a_low == 'anima':
                return fdim not in (30720, 4096, 5120)
            if a_low == 'moss_image':
                return fdim not in (30720, 1024, 5120)
            if a_low == 'minimax_image':
                return fdim not in (30720, 1024, 4096)
            if a_low in ('sdxl', 'pony', 'illustrious'):
                return fdim not in (30720, 4096, 5120)
            if a_low == 'flux':
                return fdim != 30720
            return True

        pre_pos_str = str(bus.get('pre_encoded_pos_str', '') or '').strip()
        pre_neg_str = str(bus.get('pre_encoded_neg_str', '') or '').strip()
        pre_enc_arch_04 = str(bus.get('pre_encoded_arch', '') or '').strip().lower()
        pre_arch_ok_04 = (not pre_enc_arch_04) or (pre_enc_arch_04 == img_arch_04)
        if image_clip is not None and (did_rebuild_04 or (not pre_arch_ok_04) or (eff_pos_str and eff_pos_str != pre_pos_str) or (positive is not None and not _cond_matches_arch_04(positive, img_arch_04))):
            positive = None
        if image_clip is not None and (did_rebuild_04 or (not pre_arch_ok_04) or (eff_neg_str and eff_neg_str != pre_neg_str) or (negative is not None and not _cond_matches_arch_04(negative, img_arch_04))):
            negative = None
        if positive is None and not did_rebuild_04 and pre_arch_ok_04 and bus.get('pre_encoded_pos_cond') is not None and (not eff_pos_str or pre_pos_str == eff_pos_str):
            cand_pos = bus.get('pre_encoded_pos_cond')
            if _cond_matches_arch_04(cand_pos, img_arch_04):
                positive = cand_pos
        if negative is None and not did_rebuild_04 and pre_arch_ok_04 and bus.get('pre_encoded_neg_cond') is not None and (not eff_neg_str or pre_neg_str == eff_neg_str):
            cand_neg = bus.get('pre_encoded_neg_cond')
            if _cond_matches_arch_04(cand_neg, img_arch_04):
                negative = cand_neg
        if image_clip is not None and (positive is None or negative is None):
            raw_clip_cache = getattr(image_clip, '_ez_cond_cache', None)
            clip_arch_tag_04 = str(getattr(image_clip, '_ez_clip_arch', '') or '').strip().lower()
            clip_cache = raw_clip_cache if (isinstance(raw_clip_cache, dict) and ((not clip_arch_tag_04) or clip_arch_tag_04 == img_arch_04)) else None
            clip_ns_04 = (img_arch_04, str(bus.get('active_image_unet', '') or ''), getattr(image_clip, '_ez_clip_ns', None) or id(image_clip))
            style_cache_tag = getattr(stage1_model, '_ez_applied_style_age_key', style_low)
            pos_key = ('pos', clip_ns_04, style_cache_tag, eff_pos_str)
            neg_key = ('neg', clip_ns_04, style_cache_tag, eff_neg_str)
            cache_key = (clip_ns_04, style_cache_tag, eff_pos_str, eff_neg_str)
            did_encode = False
            shared_ns_04 = f"{img_arch_04}|{str(bus.get('active_image_unet', '') or '')}|{style_cache_tag}"
            if positive is None:
                cand_p = None
                if isinstance(clip_cache, dict) and pos_key in clip_cache:
                    cand_p = clip_cache[pos_key]
                elif isinstance(clip_cache, dict) and cache_key in clip_cache:
                    cand_p = clip_cache[cache_key][0]
                if cand_p is not None and _cond_matches_arch_04(cand_p, img_arch_04):
                    positive = cand_p
                else:
                    if isinstance(clip_cache, dict):
                        clip_cache.pop(pos_key, None)
                        clip_cache.pop(cache_key, None)
                    (positive, pos_shared_hit) = get_or_encode_cached_conditioning(
                        image_clip,
                        eff_pos_str,
                        namespace=shared_ns_04,
                        role='pos',
                        validator=lambda c_v: _cond_matches_arch_04(c_v, img_arch_04),
                        offload_cpu=True,
                    )
                    if isinstance(clip_cache, dict) and _cond_matches_arch_04(positive, img_arch_04):
                        clip_cache[pos_key] = positive
                    if not pos_shared_hit:
                        did_encode = True
            if negative is None:
                cand_n = None
                if isinstance(clip_cache, dict) and neg_key in clip_cache:
                    cand_n = clip_cache[neg_key]
                elif isinstance(clip_cache, dict) and cache_key in clip_cache:
                    cand_n = clip_cache[cache_key][1]
                if cand_n is not None and _cond_matches_arch_04(cand_n, img_arch_04):
                    negative = cand_n
                else:
                    if isinstance(clip_cache, dict):
                        clip_cache.pop(neg_key, None)
                        clip_cache.pop(cache_key, None)
                    (negative, neg_shared_hit) = get_or_encode_cached_conditioning(
                        image_clip,
                        eff_neg_str,
                        namespace=shared_ns_04,
                        role='neg',
                        validator=lambda c_v: _cond_matches_arch_04(c_v, img_arch_04),
                        offload_cpu=True,
                    )
                    if isinstance(clip_cache, dict) and _cond_matches_arch_04(negative, img_arch_04):
                        clip_cache[neg_key] = negative
                    if not neg_shared_hit:
                        did_encode = True
            if isinstance(clip_cache, dict) and positive is not None and negative is not None and _cond_matches_arch_04(positive, img_arch_04) and _cond_matches_arch_04(negative, img_arch_04):
                clip_cache[cache_key] = (positive, negative)
            if did_encode and str(bus.get('_mp_phase_04') or '').strip().lower() != 'encode_only' and hasattr(comfy.model_management, 'soft_empty_cache'):
                comfy.model_management.soft_empty_cache()
        if positive is None or negative is None:
            raise ValueError('Anslut antingen (image_clip + krea2_image_prompt) eller (positive + negative) till EZ [04] Keyframe Sampler.')
        if is_sdxl_arch_04 and (not _cond_has_pooled_04(positive) or not _cond_has_pooled_04(negative)):
            raise ValueError(
                f'[EZ-04-SDXL-COND-GUARD] Laddad modell "{os.path.basename(str(bus.get("active_image_unet", "") or ""))}" är SDXL/Illustrious och kräver Dual CLIP-L/G (pooled_output), '
                f'men fick conditioning utan pooled_output (t.ex. från Qwen/Anima-encoder). Kontrollera att checkpointen laddas med sin inbakade SDXL-CLIP eller clip_l + clip_g.'
            )
        flux_guidance_applied_04 = bool(bus.get('_mp_flux_guidance_already_applied', False))
        if (not flux_guidance_applied_04) and img_arch_04 == 'flux' and (not is_flux_dedistilled_04) and (not is_flux_schnell_04) and float(stage1_cfg) <= 1.35:
            positive = _inject_flux_guidance_into_cond(positive, guidance=3.5)
            flux_guidance_applied_04 = True
            print('[EZ-04-FLUX-GUIDANCE] 🎯 Injicerade nativ FluxGuidance=3.5 i positive conditioning för skarp Flux.1 Dev-följsamhet vid CFG 1.0.')
        _mp_phase_04 = str(bus.get('_mp_phase_04') or '').strip().lower()
        if _mp_phase_04 == 'encode_only':
            return {
                'mp_phase': 'encode_only',
                'positive': offload_conditioning_to_cpu(positive),
                'negative': offload_conditioning_to_cpu(negative),
                'eff_pos_str': eff_pos_str,
                'eff_neg_str': eff_neg_str,
                'img_arch_04': img_arch_04,
                'flux_guidance_applied': flux_guidance_applied_04,
            }
        slot2_free_t2i_canvas_04 = (
            (not is_t2i_mode)
            and bool(omni_b.get('active'))
            and (
                (omni_b.get('has_slot1_or_slot4_canvas') is False)
                or bool(omni_b.get('t2i_free_refpack_mode', False))
                or (is_explicit_01_t2i_04 and has_t2i_refpack_04 and not has_direct_src and not has_omni_src)
            )
            and (not has_active_inpaint_mask)
            and (not has_vid_scene_04)
            and (ref_p is not None or ref_c is not None or ref_bg is not None)
        )
        has_extra_refs = any(isinstance(x, torch.Tensor) and x.ndim >= 3 and float(x.abs().max().item()) > 1e-04 for x in (ref_p, ref_c, ref_bg))
        if slot2_free_t2i_canvas_04:
            has_real_i2i = False
            print('[EZ-04-SLOT2-FREE-CANVAS] 🧍 Fri T2I-komposition med aktivt RefPack / Slot #2 Identitet -> Startar ren fri T2I-scenkomposition (Denoise 1.0, noll närbildslås) och förankrar karaktärsansiktet i High-Res Face-Pass.')
        else:
            has_real_i2i = (isinstance(eff_src_img, torch.Tensor) and eff_src_img.ndim >= 3 and (float(eff_src_img.abs().max().item()) > 1e-04)) or has_extra_refs
        base_w = int(bus.get('base_width', 0) or 0)
        base_h = int(bus.get('base_height', 0) or 0)
        if base_w <= 0 or base_h <= 0:
            if isinstance(eff_src_img, torch.Tensor) and eff_src_img.ndim >= 3:
                base_h = int(eff_src_img.shape[-3])
                base_w = int(eff_src_img.shape[-2])
            else:
                (base_w, base_h) = (1248, 832)
        if is_sdxl_arch_04:
            (base_w, base_h, _) = _clamp_sdxl_4ch_resolution_pair(base_w, base_h)
        single_stage_mode = int(stage2_steps) <= 0 or float(handoff_percent) >= 99.9
        active_s2_turbo_name = str(bus.get('active_turbo_lora', '') or '').strip()
        s2_t_low = active_s2_turbo_name.lower()
        is_dmd2_or_lcm_04 = bool(is_sdxl_dmd2_04 or any((tk in s2_t_low for tk in ('dmd2', 'lcm', 'lightning', 'hyper', '4step', '8step'))))
        has_s2_turbo = bool(is_baked_img_turbo or is_flux_schnell_04 or has_flux_turbo_04 or (active_s2_turbo_name and active_s2_turbo_name != 'None' and (is_dmd2_or_lcm_04 or style_low not in ('cartoonish', 'anime'))))
        eff_s2_cfg = float(stage2_cfg) if has_s2_turbo else (max(3.2, float(stage1_cfg), float(stage2_cfg)) if style_low in ('cartoonish', 'anime') else float(stage2_cfg))
        eff_nag_on_04 = bool(enable_nag) and float(nag_scale or 1.0) > 1.001
        if eff_nag_on_04 and img_arch_04 == 'moss_image' and float(stage1_cfg) > 1.35:
            eff_nag_on_04 = False
            print(f'[EZ-04-MOSS-NAG-GUARD] 🛡️ Pausar NAG vid MOSS-Image CFG {float(stage1_cfg):.1f} + SLG L22 för att förhindra dubbel-negativ urtvättning/ghosting (NAG körs automatiskt vid MOSS DMD CFG 1.0).')
        elif eff_nag_on_04 and img_arch_04 == 'anima' and float(stage1_cfg) > 1.35:
            eff_nag_on_04 = False
            print(f'[EZ-04-ANIMA-NAG-GUARD] 🛡️ Pausar NAG vid Anima CFG {float(stage1_cfg):.1f} (nativ negativ prompt är redan fullt aktiv vid CFG > 1.35).')
        elif eff_nag_on_04 and img_arch_04 in ('flux', 'illustrious', 'pony', 'sdxl', 'qwen_image') and float(stage1_cfg) > 1.35:
            eff_nag_on_04 = False
            print(f'[EZ-04-NAG-CFG-GUARD] 🛡️ Pausar NAG vid {img_arch_04.upper()} CFG {float(stage1_cfg):.1f} (nativ negativ prompt via riktig CFG är redan fullt aktiv).')
        nag_kw_04 = {
            'enable_nag': eff_nag_on_04,
            'nag_scale': float(nag_scale or 3.5),
            'nag_tau': float(nag_tau or 2.5),
            'nag_alpha': float(nag_alpha or 0.25),
            'nag_sigma_floor': 0.28 if img_arch_04 == 'moss_image' else 0.08,
        }
        if eff_nag_on_04:
            print(f"[EZ-04-NAG] 🎯 Normalized Attention Guidance AKTIV (scale={nag_kw_04['nag_scale']:.2f}, tau={nag_kw_04['nag_tau']:.2f}, alpha={nag_kw_04['nag_alpha']:.2f}, floor={nag_kw_04['nag_sigma_floor']:.2f}) -> Negativ prompt verkar även vid CFG 1.0 utan hudfläckar!")
        s2_neg = _zero_out_conditioning(negative) if (math.isclose(eff_s2_cfg, 1.0) and not eff_nag_on_04) else negative
        moss_final_upscale_wh = None
        is_native_edit_arch_04 = False
        needs_clean_multi_ref_synthesis_04 = False
        raw_s1_clean_04 = None
        has_raw_s1_clean_04 = False
        slot1_str_04 = 0.85
        if _mp_phase_04 == 'decode_and_save' and bus.get('_mp_deferred_s3_samples') is not None:
            stage3_out = {'samples': bus.get('_mp_deferred_s3_samples')}
            moss_final_upscale_wh = bus.get('_mp_deferred_moss_wh')
        elif has_real_i2i:
            eff_final_w = int(final_width) if int(final_width) > 0 else int(bus.get('final_width', base_w) or base_w)
            eff_final_h = int(final_height) if int(final_height) > 0 else int(bus.get('final_height', base_h) or base_h)
            if is_sdxl_arch_04:
                (eff_final_w, eff_final_h, _) = _clamp_sdxl_4ch_resolution_pair(eff_final_w, eff_final_h)
            i2i_w = max(64, int(round(float(eff_final_w) / 16.0) * 16))
            i2i_h = max(64, int(round(float(eff_final_h) / 16.0) * 16))
            c01_explicit_ar_04 = bool(bus.get('canvas_01_executed', False)) and not str(bus.get('aspect_ratio', '') or '').strip().lower().startswith(('match', 'auto'))
            if omni_b.get('active') and isinstance(omni_b.get('master_composite_image'), torch.Tensor):
                from ..EZ_ENGINES.engine_ez_13_cinematrix_omni_reference_loader import resize_bhwc
                full_s1 = omni_b.get('raw_slot1_fullres')
                use_raw_s1 = (not has_extra_refs and not has_vid_scene_04 and isinstance(full_s1, torch.Tensor) and float(full_s1.abs().max().item()) > 1e-04)
                src_tensor = full_s1 if use_raw_s1 else omni_b['master_composite_image']
                respect_c01_ar_04 = c01_explicit_ar_04 and (omni_b.get('has_slot1_image') is False)
                if (not respect_c01_ar_04) and isinstance(src_tensor, torch.Tensor) and src_tensor.ndim >= 3 and int(src_tensor.shape[-3]) >= 16 and int(src_tensor.shape[-2]) >= 16:
                    src_aspect = float(src_tensor.shape[-2]) / max(1.0, float(src_tensor.shape[-3]))
                    ui_aspect = float(i2i_w) / max(1.0, float(i2i_h))
                    if abs(math.log(max(0.05, ui_aspect) / max(0.05, src_aspect))) > 0.08:
                        mp_area = float(i2i_w * i2i_h)
                        i2i_w = max(64, int(round(math.sqrt(mp_area * src_aspect) / 16.0) * 16))
                        i2i_h = max(64, int(round(math.sqrt(mp_area / src_aspect) / 16.0) * 16))
                if img_arch_04 == 'moss_image' and (i2i_w * i2i_h) > 1_500_000:
                    moss_final_upscale_wh = (i2i_w, i2i_h)
                    m_sc = math.sqrt(1_310_720.0 / float(max(1, i2i_w * i2i_h)))
                    i2i_w = max(256, int(round((float(i2i_w) * m_sc) / 16.0) * 16))
                    i2i_h = max(256, int(round((float(i2i_h) * m_sc) / 16.0) * 16))
                src_bhwc = resize_bhwc(src_tensor, i2i_w, i2i_h)
            else:
                ref_probe = eff_src_img if (isinstance(eff_src_img, torch.Tensor) and eff_src_img.ndim >= 3) else (ref_bg if isinstance(ref_bg, torch.Tensor) else ref_p)
                if isinstance(ref_probe, torch.Tensor) and ref_probe.ndim >= 3 and int(ref_probe.shape[-3]) >= 16 and int(ref_probe.shape[-2]) >= 16:
                    src_aspect = float(ref_probe.shape[-2]) / max(1.0, float(ref_probe.shape[-3]))
                    ui_aspect = float(i2i_w) / max(1.0, float(i2i_h))
                    if abs(math.log(max(0.05, ui_aspect) / max(0.05, src_aspect))) > 0.08:
                        mp_area = float(i2i_w * i2i_h)
                        i2i_w = max(64, int(round(math.sqrt(mp_area * src_aspect) / 16.0) * 16))
                        i2i_h = max(64, int(round(math.sqrt(mp_area / src_aspect) / 16.0) * 16))
                if img_arch_04 == 'moss_image' and (i2i_w * i2i_h) > 1_500_000:
                    moss_final_upscale_wh = (i2i_w, i2i_h)
                    m_sc = math.sqrt(1_310_720.0 / float(max(1, i2i_w * i2i_h)))
                    i2i_w = max(256, int(round((float(i2i_w) * m_sc) / 16.0) * 16))
                    i2i_h = max(256, int(round((float(i2i_h) * m_sc) / 16.0) * 16))
                src_bhwc = _compose_multi_reference_canvas(eff_src_img, ref_p, ref_c, ref_bg, target_w=i2i_w, target_h=i2i_h, ootd_strength=s3_ootd_str, preserve_neck_and_hands=s3_pres_nh, horizon_relight_match=s4_relight)
            inp_mask = omni_b.get('inpaint_mask') if omni_b.get('has_inpaint_mask') else bus.get('outpaint_mask')
            has_explicit_inp_mask_04 = bool(isinstance(inp_mask, torch.Tensor) and float(inp_mask.detach().abs().max().item()) > 0.02)
            has_slot3_clothing_swap_04 = bool(
                ref_c is not None
                and isinstance(ref_c, torch.Tensor)
                and float(ref_c.detach().abs().max().item()) > 1e-04
                and not bool((omni_b.get('same_s1_s3', False) or omni_b.get('slot3_same_as_slot1', False)) if isinstance(omni_b, dict) else False)
            )
            vae_src_bhwc = src_bhwc
            _vae_cache_04 = bus.get('_mp_shared_vae_enc_cache')
            _vae_cache_key_04 = None
            enc_lat = None
            if isinstance(_vae_cache_04, dict) and isinstance(vae_src_bhwc, torch.Tensor):
                try:
                    _vae_cache_key_04 = (
                        id(image_vae),
                        tuple(int(d) for d in vae_src_bhwc.shape),
                        round(float(vae_src_bhwc.float().mean().item()), 6),
                        round(float(vae_src_bhwc.float().std().item()), 6),
                    )
                    enc_lat = _vae_cache_04.get(_vae_cache_key_04)
                except Exception:
                    enc_lat = None
            if enc_lat is not None:
                bus['_mp_i2i_vae_cache_hit'] = True
            else:
                bus['_mp_i2i_vae_cache_hit'] = False
                try:
                    enc_lat = image_vae.encode(vae_src_bhwc)
                except Exception:
                    enc_lat = image_vae.encode_tiled(vae_src_bhwc, tile_x=tile_sz, tile_y=tile_sz)
                if isinstance(_vae_cache_04, dict) and _vae_cache_key_04 is not None and isinstance(enc_lat, torch.Tensor):
                    _vae_cache_04[_vae_cache_key_04] = enc_lat.detach().cpu()
            expects_5d_lat_04 = (img_arch_04 == 'anima')
            try:
                if int(getattr(stage1_model.get_model_object('latent_format'), 'latent_dimensions', 2) or 2) == 3:
                    expects_5d_lat_04 = True
            except Exception:
                pass
            if expects_5d_lat_04:
                if enc_lat.ndim == 4:
                    enc_lat = enc_lat.unsqueeze(2)
                elif enc_lat.ndim == 5 and int(enc_lat.shape[2]) > 1:
                    enc_lat = enc_lat[:, :, :1, :, :]
            elif enc_lat.ndim == 5:
                enc_lat = enc_lat[:, :, 0, :, :]
            enc_lat_cpu = enc_lat.detach().cpu()
            latent_input = {'samples': enc_lat_cpu}
            if hasattr(comfy.model_management, 'soft_empty_cache'):
                comfy.model_management.soft_empty_cache()
            co_star_t2i_mask = None
            if has_explicit_inp_mask_04:
                m_t = inp_mask.detach().cpu().float()
                if m_t.ndim == 2:
                    m_t = m_t.unsqueeze(0)
                if int(m_t.shape[-2]) != i2i_h or int(m_t.shape[-1]) != i2i_w:
                    m_t = torch.nn.functional.interpolate(m_t.unsqueeze(1), size=(i2i_h, i2i_w), mode='bilinear', align_corners=False).squeeze(1)
                latent_input['noise_mask'] = m_t
            raw_ui_denoise = max(0.08, min(1.0, float(i2i_denoise)))
            has_s1_img_04_pre = bool(omni_b.get('has_slot1_image', True)) if isinstance(omni_b, dict) else True
            s1_s4_comp_04 = bool(omni_b.get('slot1_slot4_composited', False)) if isinstance(omni_b, dict) else False
            s1_s4_pure_bg_04 = bool(omni_b.get('slot1_slot4_pure_bg_fallback', False)) if isinstance(omni_b, dict) else False
            raw_s1_clean_04 = omni_b.get('raw_slot1_fullres') if isinstance(omni_b, dict) else None
            has_raw_s1_clean_04 = bool(isinstance(raw_s1_clean_04, torch.Tensor) and raw_s1_clean_04.ndim >= 3 and float(raw_s1_clean_04.detach().abs().max().item()) > 1e-04)
            needs_clean_multi_ref_synthesis_04 = bool(
                (not has_explicit_inp_mask_04)
                and (
                    has_slot3_clothing_swap_04
                    or (ref_bg is not None and has_s1_img_04_pre and not s1_s4_comp_04 and not s1_s4_pure_bg_04)
                )
            )
            s4_dt_04 = max(0.0, min(1.0, float(omni_b.get('slot4_depth_and_tile_strength', 0.70) if (isinstance(omni_b, dict) and omni_b.get('slot4_depth_and_tile_strength') is not None) else 0.70)))
            s4_denoise_cap_04 = round(max(0.54, min(0.98, 0.98 - 0.42 * s4_dt_04)), 3)
            s4_denoise_floor_04 = round(max(0.45, 0.78 - 0.30 * s4_dt_04), 3) if s1_s4_comp_04 else round(max(0.45, 0.68 - 0.22 * s4_dt_04), 3)
            slot4_owns_bg_latent_04 = bool(ref_bg is not None and ((not has_s1_img_04_pre) or s1_s4_comp_04 or s1_s4_pure_bg_04))
            slot1_str_04 = float(omni_b.get('slot1_strength', 0.85) if (isinstance(omni_b, dict) and omni_b.get('slot1_strength') is not None) else 0.85)
            has_wardrobe_edit_04 = _detect_wardrobe_or_body_edit_request_04(
                prompt_text=eff_pos_str,
                raw_user_text=raw_user_04,
                has_slot3_clothing=(ref_c is not None),
            )
            dock_lock_str = float(dock_cfg.get('reference_face_lock_strength', 0.78)) if isinstance(dock_cfg, dict) else 0.78
            s1_freedom_04 = _resolve_slot1_edit_freedom_04(
                raw_ui_denoise=raw_ui_denoise,
                style_low=style_low,
                slot1_strength=slot1_str_04,
                has_wardrobe_edit=has_wardrobe_edit_04,
                has_slot2_single_identity=has_slot2_single_identity_04,
                has_vid_scene=has_vid_scene_04,
                dock_lock_str=dock_lock_str,
            )
            if has_multi_cast_04:
                if slot4_owns_bg_latent_04 and not has_wardrobe_edit_04:
                    eff_rf_denoise = min(max(s4_denoise_floor_04, raw_ui_denoise), s4_denoise_cap_04)
                    print(f'[EZ-04-SLOT4-BG-LOCK] 🛡️ Slot #4 Referens (styrka={s4_dt_04:.2f}) + Multi-Cast (s1_s4_comp={s1_s4_comp_04}, pure_bg={s1_s4_pure_bg_04}) -> Denoise {eff_rf_denoise:.2f} (cap={s4_denoise_cap_04:.2f}).')
                else:
                    eff_rf_denoise = max(0.78, min(1.0, raw_ui_denoise))
            elif has_slot2_single_identity_04:
                if slot4_owns_bg_latent_04 and not has_wardrobe_edit_04:
                    eff_rf_denoise = min(max(s4_denoise_floor_04, raw_ui_denoise), s4_denoise_cap_04)
                    print(f'[EZ-04-SLOT4-BG-LOCK] 🛡️ Slot #4 Referens (styrka={s4_dt_04:.2f}) + Slot #2 Karaktär (s1_s4_comp={s1_s4_comp_04}, pure_bg={s1_s4_pure_bg_04}) -> Denoise {eff_rf_denoise:.2f} (cap={s4_denoise_cap_04:.2f}).')
                elif eff_src_img is not None and raw_ui_denoise <= 0.62 and not has_wardrobe_edit_04:
                    eff_rf_denoise = raw_ui_denoise
                    print(f'[EZ-04-SLOT2-DECOUPLE] 🛡️ Slot #1 + Slot #2 aktiv med låg i2i_denoise ({eff_rf_denoise:.2f}) -> Bevarar Slot #1 pose/komposition och låser ansikte via ReActor + ADetailer.')
                else:
                    eff_rf_denoise = max(raw_ui_denoise, min(0.88, 0.72 + 0.12 * min(1.0, max(0.0, s2_id_str_04))))
                    print(f'[EZ-04-SLOT2-DECOUPLE] 🛡️ Slot #2 Karaktärsidentitet aktiv -> Frikopplar Slot #1-ansiktslås (Denoise {eff_rf_denoise:.2f}, 0% latent-blend/ghosting).')
            elif slot4_owns_bg_latent_04 and not has_wardrobe_edit_04:
                eff_rf_denoise = min(max(s4_denoise_floor_04, raw_ui_denoise), s4_denoise_cap_04)
                print(f'[EZ-04-SLOT4-BG-LOCK] 🛡️ Slot #4 Referensstyrka={s4_dt_04:.2f} (s1_s4_comp={s1_s4_comp_04}, pure_bg={s1_s4_pure_bg_04}) -> Naturlig bakgrundsintegration (Denoise {eff_rf_denoise:.2f}, cap={s4_denoise_cap_04:.2f}).')
            elif has_vid_scene_04:
                eff_rf_denoise = max(0.08, min(0.96, s1_freedom_04['eff_denoise']))
            else:
                eff_rf_denoise = float(s1_freedom_04['eff_denoise'])
            if has_slot3_clothing_swap_04 and raw_ui_denoise >= 0.45:
                eff_rf_denoise = max(eff_rf_denoise, min(0.92, round(0.80 + 0.12 * float(s3_ootd_str if s3_ootd_str is not None else 0.85), 3)))
            if has_wardrobe_edit_04:
                print(f'[EZ-04-SLOT1-WARDROBE-EDIT] 🔓 Kläd-/kroppsändring aktiv (slot3_swap={has_slot3_clothing_swap_04}) -> Frisläpper Slot #1 torso/underkropp-latentlås (Denoise {eff_rf_denoise:.2f}, body_anchor=0.00).')
            elif style_low == 'original' and raw_ui_denoise > 0.58:
                print(f'[EZ-04-SLOT1-DENOISE] 🎚️ Respekterar användarens i2i_denoise={eff_rf_denoise:.2f} i original-läge (body_anchor={s1_freedom_04["body_anchor_strength"]:.2f}).')
            ref_lat_zones = compute_downscaled_latent_anatomy_zones(src_bhwc, int(enc_lat_cpu.shape[-2]), int(enc_lat_cpu.shape[-1]), dock_cfg=dock_cfg) if 'noise_mask' not in latent_input else {}
            if has_slot2_single_identity_04 and 'noise_mask' not in latent_input and eff_src_img is not None and ref_bg is None and raw_ui_denoise > 0.62 and (not has_wardrobe_edit_04) and (img_arch_04 not in ('moss_image', 'minimax_image')):
                latent_input['noise_mask'] = _build_slot1_pose_background_preserve_noise_mask(
                    src_bhwc,
                    s1_subject_mask=omni_b.get('slot1_subject_mask'),
                    ref_lat_zones=ref_lat_zones,
                    target_h=i2i_h,
                    target_w=i2i_w,
                    slot1_strength=slot1_str_04,
                )
            face_m_lat = None if has_slot2_single_identity_04 else (ref_lat_zones.get('face') if isinstance(ref_lat_zones, dict) else None)
            torso_m_lat = None if (has_slot2_single_identity_04 or has_wardrobe_edit_04) else (ref_lat_zones.get('torso') if isinstance(ref_lat_zones, dict) else None)
            mouth_m_lat = ref_lat_zones.get('mouth') if (has_orc_tusks_04 and not has_slot2_single_identity_04 and isinstance(ref_lat_zones, dict)) else None
            anat_core_lat = ref_lat_zones.get('anat_core') if isinstance(ref_lat_zones, dict) else None
            prop_blood_lat = ref_lat_zones.get('prop_blood') if isinstance(ref_lat_zones, dict) else None
            is_2d_style = style_low in ('anime', 'cartoonish')
            anc_str = float(s1_freedom_04['body_anchor_strength'])
            eff_face_anc_lat = face_m_lat if (anc_str > 0.01 and not has_slot2_single_identity_04 and not has_vid_scene_04 and age_years <= 35 and not is_2d_style) else None
            if 'noise_mask' not in latent_input and anc_str > 0.01 and (not is_sdxl_arch_04) and (not has_slot2_single_identity_04) and (not has_wardrobe_edit_04) and (img_arch_04 not in ('moss_image', 'minimax_image', 'anima')):
                latent_input['reactor_ref_latent'] = enc_lat_cpu
                latent_input['reactor_struct_weight'] = min(0.30, anc_str * 0.85)
                latent_input['reactor_struct_mask'] = (torch.clamp(1.0 - co_star_t2i_mask, 0.0, 1.0) if isinstance(co_star_t2i_mask, torch.Tensor) else anat_core_lat)
                latent_input['reactor_2d_style'] = bool(is_2d_style)
                latent_input['reactor_focus_mode'] = str(omni_b.get('slot1_focus_mode', '') or '')
                if has_orc_tusks_04 and isinstance(mouth_m_lat, torch.Tensor):
                    latent_input['reactor_mouth_mask'] = mouth_m_lat
            native_ref_lats_04 = []
            is_native_edit_arch_04 = False
            if img_arch_04 in ('moss_image', 'minimax_image'):
                active_u_04_chk = str(bus.get('active_image_unet') or getattr(stage1_model, '_ez_active_image_unet', '') or '')
                active_l_04_chk = bus.get('active_style_loras') if bus.get('active_style_loras') else list(getattr(stage1_model, '_ez_active_style_loras', []) or [])
                active_t_04_chk = str(bus.get('active_turbo_lora') or '')
                has_moss_edit_04 = True if img_arch_04 == 'minimax_image' else _has_moss_edit_capability_04(active_u_04_chk, active_l_04_chk, active_t_04_chk)
                if img_arch_04 == 'moss_image' and not has_moss_edit_04:
                    if slot4_owns_bg_latent_04 and (not has_wardrobe_edit_04) and 'noise_mask' not in latent_input:
                        eff_rf_denoise = min(max(s4_denoise_floor_04, raw_ui_denoise), s4_denoise_cap_04)
                        print(f'[EZ-04-SLOT4-BG-LOCK] 🛡️ MOSS-Image Slot #4 referens (styrka={s4_dt_04:.2f}, multi_cast={has_multi_cast_04}, s1_s4_comp={s1_s4_comp_04}, pure_bg={s1_s4_pure_bg_04}, denoise={eff_rf_denoise:.2f}).')
                    print(f'[EZ-04-MOSS-T2I-I2I] 🛡️ MOSS-Image T2I-modell utan Edit-LoRA -> kör ren SDEdit I2I utan reference_latents (denoise={eff_rf_denoise:.2f}, {i2i_w}x{i2i_h}, 0% transparent ghosting).')
                    if moss_final_upscale_wh is not None:
                        print(f'[EZ-04-MOSS-SPEED] ⚡ MOSS-Image 5B snabb-sampling {i2i_w}x{i2i_h} -> skarp slutuppskalning till {moss_final_upscale_wh[0]}x{moss_final_upscale_wh[1]}.')
                else:
                    is_native_edit_arch_04 = True
                    from ..EZ_ENGINES.engine_ez_13_cinematrix_omni_reference_loader import resize_bhwc

                    def _encode_native_ref_lat_04(ref_img_t):
                        rw_in = int(ref_img_t.shape[-2]) if ref_img_t.ndim >= 3 else i2i_w
                        rh_in = int(ref_img_t.shape[-3]) if ref_img_t.ndim >= 3 else i2i_h
                        if img_arch_04 == 'moss_image':
                            max_ref_px = 589824.0
                            ref_ar = float(max(16, rw_in)) / float(max(16, rh_in))
                            target_px = min(float(max(1, rw_in * rh_in)), max_ref_px)
                            rw = max(256, int(round(math.sqrt(target_px * ref_ar) / 16.0) * 16))
                            rh = max(256, int(round(math.sqrt(target_px / ref_ar) / 16.0) * 16))
                        else:
                            rw, rh = i2i_w, i2i_h
                        r_bhwc = resize_bhwc(ref_img_t, rw, rh)
                        r_lat = image_vae.encode(r_bhwc)
                        if r_lat.ndim == 5:
                            r_lat = r_lat[:, :, 0, :, :]
                        return r_lat.detach().cpu()

                    used_composite_src_04 = bool(omni_b.get('active') and isinstance(omni_b.get('master_composite_image'), torch.Tensor) and has_extra_refs)
                    if img_arch_04 == 'moss_image':
                        primary_ref_t = raw_s1_clean_04 if (used_composite_src_04 and has_raw_s1_clean_04) else src_bhwc
                        try:
                            native_ref_lats_04.append(_encode_native_ref_lat_04(primary_ref_t))
                        except Exception:
                            native_ref_lats_04.append(enc_lat_cpu)
                    else:
                        if used_composite_src_04 and has_raw_s1_clean_04:
                            try:
                                native_ref_lats_04.append(_encode_native_ref_lat_04(raw_s1_clean_04))
                            except Exception:
                                native_ref_lats_04.append(enc_lat_cpu)
                        else:
                            native_ref_lats_04.append(enc_lat_cpu)
                    ref_p_unpadded = omni_b.get('slot2_raw_fullres_image') if (isinstance(omni_b, dict) and isinstance(omni_b.get('slot2_raw_fullres_image'), torch.Tensor)) else ref_p
                    ref_c_unpadded = omni_b.get('slot3_raw_image') if (isinstance(omni_b, dict) and isinstance(omni_b.get('slot3_raw_image'), torch.Tensor)) else ref_c
                    extra_candidates_04 = [ref_p_unpadded, ref_c_unpadded]
                    if s1_s4_comp_04 or s1_s4_pure_bg_04 or needs_clean_multi_ref_synthesis_04 or not (img_arch_04 == 'moss_image' and used_composite_src_04 and not has_raw_s1_clean_04):
                        extra_candidates_04.append(ref_bg)
                    for extra_ref_t in extra_candidates_04:
                        if isinstance(extra_ref_t, torch.Tensor) and extra_ref_t.ndim >= 3 and float(extra_ref_t.abs().max().item()) > 1e-04:
                            try:
                                native_ref_lats_04.append(_encode_native_ref_lat_04(extra_ref_t))
                            except Exception:
                                pass
                    h3_rm_spec_04 = None if bypass_refpack_04 else (bus.get('h3_refmod_spec') if isinstance(bus.get('h3_refmod_spec'), dict) else None)
                    rm_curve_04 = 'constant'
                    rm_lats_04 = []
                    if img_arch_04 == 'minimax_image' and h3_rm_spec_04:
                        try:
                            from ..EZ_ENGINES.engine_ez_h3_refmod import resolve_h3_refmod_bundle
                            rm_res_04 = resolve_h3_refmod_bundle(h3_rm_spec_04, vae=image_vae, source_images=src_bhwc, arch='minimax_image')
                            rm_lats_04 = list(rm_res_04.get('latents') or [])
                            rm_curve_04 = str(rm_res_04.get('step_curve', 'constant') or 'constant')
                            if rm_lats_04 and rm_curve_04 == 'constant':
                                native_ref_lats_04.extend(rm_lats_04)
                        except Exception:
                            rm_lats_04 = []
                            rm_curve_04 = 'constant'
                    (positive, negative) = attach_native_reference_latents_to_conditioning(
                        positive,
                        negative,
                        native_ref_lats_04,
                        img_arch=img_arch_04,
                        ref_latents_method='index_timestep_zero_text_start',
                    )
                    if img_arch_04 == 'minimax_image' and rm_lats_04 and rm_curve_04 != 'constant':
                        try:
                            from ..EZ_ENGINES.engine_ez_h3_refmod import inject_h3_refmods_into_conditioning
                            positive = inject_h3_refmods_into_conditioning(positive, rm_lats_04, step_curve=rm_curve_04, is_video=False)
                            negative = inject_h3_refmods_into_conditioning(negative, rm_lats_04, step_curve=rm_curve_04, is_video=False)
                        except Exception:
                            pass
                    s2_neg = _zero_out_conditioning(negative) if (math.isclose(eff_s2_cfg, 1.0) and not eff_nag_on_04) else negative
                    if img_arch_04 == 'moss_image' and 'noise_mask' not in latent_input and (needs_clean_multi_ref_synthesis_04 or raw_ui_denoise >= 0.68 or has_wardrobe_edit_04 or len(native_ref_lats_04) >= 2):
                        latent_input = _create_empty_krea2_latent(stage1_model, i2i_w, i2i_h)
                        eff_rf_denoise = 1.0
                        print(f'[EZ-04-MOSS-I2I] ✨ MOSS-Image Clean Native Edit-I2I aktiv ({len(native_ref_lats_04)} ref-latenter <=0.59MP, {i2i_w}x{i2i_h}, index_timestep_zero_text_start, rent brus denoise=1.0, 0% dubbel-exponering).')
                    elif img_arch_04 == 'moss_image':
                        print(f'[EZ-04-MOSS-I2I] ✨ MOSS-Image Hybrid I2I+Edit aktiv ({len(native_ref_lats_04)} ref-latenter <=0.59MP, {i2i_w}x{i2i_h}, index_timestep_zero_text_start, denoise={eff_rf_denoise:.2f}, 0% reactor-blend).')
                    elif img_arch_04 == 'minimax_image' and 'noise_mask' not in latent_input and (needs_clean_multi_ref_synthesis_04 or eff_rf_denoise >= 0.72 or (has_wardrobe_edit_04 and eff_rf_denoise >= 0.58)):
                        latent_input = _create_empty_krea2_latent(stage1_model, i2i_w, i2i_h)
                        eff_rf_denoise = 1.0
                        print(f'[EZ-04-MINIMAX-I2I] 🖼️ MiniMax-H3 Image Clean Native Reference Edit aktiv ({len(native_ref_lats_04)} ref-latenter, rent brus denoise=1.0 -> full promptkontroll över kläder/pose!).')
                    else:
                        print(f'[EZ-04-MINIMAX-I2I] 🖼️ MiniMax-H3 Image Native Reference I2I aktiv ({len(native_ref_lats_04)} ref-latenter, denoise={eff_rf_denoise:.2f}).')
                    if moss_final_upscale_wh is not None:
                        print(f'[EZ-04-MOSS-SPEED] ⚡ MOSS-Image 5B snabb-sampling {i2i_w}x{i2i_h} (ref-latenter <= 0.59 MP) -> skarp slutuppskalning till {moss_final_upscale_wh[0]}x{moss_final_upscale_wh[1]}.')
            if (not is_native_edit_arch_04) and needs_clean_multi_ref_synthesis_04 and 'noise_mask' not in latent_input:
                latent_input = _create_empty_krea2_latent(stage1_model, i2i_w, i2i_h)
                eff_rf_denoise = 1.0
                anc_str = 0.0
                eff_face_anc_lat = None
                print(f'[EZ-04-CLEAN-MULTIREF-SYNTH] ✨ Zero-Collage Multi-Ref Syntes aktiv ({img_arch_04}, slot3_outfit={has_slot3_clothing_swap_04}, slot4_env={ref_bg is not None}, {i2i_w}x{i2i_h}, denoise=1.00) -> 100% enhetlig anatomi & miljö utan 2D-urklipp eller noise_mask-skarvar!')
            elif (not is_native_edit_arch_04) and s1_s4_comp_04 and 'noise_mask' not in latent_input:
                bg_nm_floor_04 = max(0.35, min(1.0, 1.05 - 0.70 * s4_dt_04))
                s1_fg_m_04 = omni_b.get('slot1_subject_mask') if isinstance(omni_b, dict) else None
                if bg_nm_floor_04 < 0.95 and isinstance(s1_fg_m_04, torch.Tensor) and s1_fg_m_04.ndim >= 2:
                    try:
                        fm_4d = s1_fg_m_04.detach().cpu().float()
                        if fm_4d.ndim == 2:
                            fm_4d = fm_4d.unsqueeze(0).unsqueeze(0)
                        elif fm_4d.ndim == 3:
                            fm_4d = fm_4d.unsqueeze(1)
                        fm_res = torch.nn.functional.interpolate(fm_4d, size=(i2i_h, i2i_w), mode='bilinear', align_corners=False)
                        k_dil = max(7, (min(i2i_h, i2i_w) // 24) | 1)
                        fm_halo = torch.nn.functional.max_pool2d(fm_res, kernel_size=k_dil, stride=1, padding=k_dil // 2)
                        fm_soft = torch.nn.functional.avg_pool2d(fm_halo, kernel_size=k_dil, stride=1, padding=k_dil // 2).clamp(0.0, 1.0)
                        relight_nm = torch.clamp(bg_nm_floor_04 + (1.0 - bg_nm_floor_04) * fm_soft[:, 0, :, :], bg_nm_floor_04, 1.0)
                        latent_input['noise_mask'] = relight_nm
                        print(f'[EZ-04-SLOT4-RELIGHT-MASK] 🌆 Slot #4 referensstyrka={s4_dt_04:.2f} -> Slider-styrd relighting noise_mask (bakgrund={bg_nm_floor_04:.2f}, förgrund+skarv=1.00, 0% photoshop-klistermärke).')
                    except Exception:
                        pass
            omni_b_cn = ({**omni_b, 'slot1_focus_mode': 'OpenPose_Depth_Scene_Only'} if has_slot2_single_identity_04 else omni_b)
            if (not is_native_edit_arch_04) and needs_clean_multi_ref_synthesis_04:
                (s1_pos_cn, s1_neg_cn, active_cnet) = (positive, negative, None)
            else:
                (s1_pos_cn, s1_neg_cn, active_cnet) = _apply_tier_optimized_native_controlnet(stage1_model, positive, negative, image_vae, src_bhwc, omni_b=omni_b_cn, tier_profile=tier_prof, co_star_t2i_mask=co_star_t2i_mask, style_low=style_low, wardrobe_edit_active=(has_wardrobe_edit_04 or eff_rf_denoise >= 0.78))
            if (img_arch_04 in ('moss_image', 'minimax_image') or aggressive_purge) and not (_mp_phase_04 == 'sample_only' and bool(bus.get('_mp_i2i_vae_cache_hit', False))):
                if hasattr(comfy.model_management, 'unload_all_models'):
                    comfy.model_management.unload_all_models()
                if hasattr(comfy.model_management, 'soft_empty_cache'):
                    comfy.model_management.soft_empty_cache()
                gc.collect()
                if img_arch_04 == 'moss_image':
                    print('[EZ-04-MOSS-VRAM] 🧹 Evakuerade Text Encoder/VAE/Depth ur VRAM före MOSS-Image 5B sampling (100% VRAM-residens, 0% PCIe-thrashing).')
            tusk_w_s1 = 0.52 if is_2d_style else 0.58
            tusk_w_s2 = 0.42 if is_2d_style else 0.52
            tusk_w_s3 = 0.28 if is_2d_style else 0.58
            min_s1_single = 1
            min_s1_triplet = 2
            min_s2_triplet = 1
            if single_stage_mode:
                s1_sig = _sigma_schedule(stage1_model, max(min_s1_single, int(stage1_steps)), stage1_sampler_name, stage1_scheduler, denoise=eff_rf_denoise)
                try:
                    s1_out = sample_stage_with_sigmas(stage1_model, eff_seed, stage1_cfg, stage1_sampler_name, stage1_scheduler, s1_pos_cn, s1_neg_cn, latent_input, s1_sig, disable_noise=False, tier_profile=tier_prof, **nag_kw_04)
                finally:
                    _evict_stage1_controlnet_from_vram(active_cnet, tier_profile=tier_prof)
                if anc_str > 0.01 and 'noise_mask' not in latent_input and img_arch_04 not in ('moss_image', 'minimax_image', 'anima'):
                    if not is_2d_style:
                        s1_out = _anchor_original_style_latent(s1_out, enc_lat_cpu, anchor_strength=anc_str * 0.45, face_mask_lat=eff_face_anc_lat, torso_mask_lat=torso_m_lat, mouth_mask_lat=mouth_m_lat, prop_blood_mask_lat=prop_blood_lat, anat_core_mask_lat=anat_core_lat, co_star_t2i_mask_lat=co_star_t2i_mask, dock_cfg=dock_cfg, ref_lat_zones=ref_lat_zones)
                    if has_orc_tusks_04 and isinstance(mouth_m_lat, torch.Tensor):
                        s1_out = _anchor_orc_tusk_mouth_latent(s1_out, enc_lat_cpu, mouth_mask_lat=mouth_m_lat, style_low=style_low, stage_weight=tusk_w_s3, co_star_t2i_mask_lat=co_star_t2i_mask)
                stage3_out = _stabilize_latent_anatomy_outliers(s1_out, dock_cfg=dock_cfg, anatomy_mask_lat=anat_core_lat, ref_lat_zones=ref_lat_zones)
            else:
                raw_s1_ho = float(handoff_percent)
                min_s1_ho = 56.0 if style_low == 'original' else (58.0 if is_2d_style else 52.0)
                eff_s1_ho = max(min_s1_ho, raw_s1_ho) if (raw_s1_ho < min_s1_ho and float(eff_s2_cfg) <= 1.35) else raw_s1_ho
                eff_s3_ho = max(eff_s1_ho + 12.0, float(stage3_handoff_percent))
                eff_s3_ho = min(98.0, eff_s3_ho)
                (s1_sig, s2_sig, s3_sig) = build_three_stage_sigma_triplet(
                    stage1_model,
                    stage2_model,
                    max(min_s1_triplet, int(stage1_steps)),
                    max(min_s2_triplet, int(stage2_steps)),
                    stage1_sampler_name,
                    stage1_scheduler,
                    stage2_sampler_name,
                    stage2_scheduler,
                    eff_s1_ho,
                    eff_s3_ho,
                    denoise=eff_rf_denoise,
                )
                print(f'[EZ-KREA2-3STAGE] 🎨 I2I Steg 1/3 (Raw 0% -> {eff_s1_ho:.0f}% | {max(1, len(s1_sig)-1)} stp @ {stage1_sampler_name}/{stage1_scheduler}, CFG {stage1_cfg})')
                try:
                    s1_out = sample_stage_with_sigmas(stage1_model, eff_seed, stage1_cfg, stage1_sampler_name, stage1_scheduler, s1_pos_cn, s1_neg_cn, latent_input, s1_sig, disable_noise=False, tier_profile=tier_prof, **nag_kw_04)
                finally:
                    _evict_stage1_controlnet_from_vram(active_cnet, tier_profile=tier_prof)
                if anc_str > 0.01 and 'noise_mask' not in latent_input:
                    s1_anc_mult = 0.0 if is_2d_style else (0.82 if style_low == 'original' else 0.45)
                    if s1_anc_mult > 0.01:
                        s1_out = _anchor_original_style_latent(s1_out, enc_lat_cpu, anchor_strength=anc_str * s1_anc_mult, face_mask_lat=eff_face_anc_lat, torso_mask_lat=torso_m_lat, mouth_mask_lat=None if is_2d_style else mouth_m_lat, prop_blood_mask_lat=prop_blood_lat, anat_core_mask_lat=anat_core_lat, co_star_t2i_mask_lat=co_star_t2i_mask, dock_cfg=dock_cfg, ref_lat_zones=ref_lat_zones)
                    if has_orc_tusks_04 and isinstance(mouth_m_lat, torch.Tensor):
                        s1_out = _anchor_orc_tusk_mouth_latent(s1_out, enc_lat_cpu, mouth_mask_lat=mouth_m_lat, style_low=style_low, stage_weight=tusk_w_s1, co_star_t2i_mask_lat=co_star_t2i_mask)
                print(f'[EZ-KREA2-3STAGE] ⚡ I2I Steg 2/3 (Turbo {eff_s1_ho:.0f}% -> {eff_s3_ho:.0f}% | {max(1, len(s2_sig)-1)} stp @ {stage2_sampler_name}/{stage2_scheduler}, CFG {eff_s2_cfg})')
                s2_out = sample_stage_with_sigmas(stage2_model, eff_seed, eff_s2_cfg, stage2_sampler_name, stage2_scheduler, positive, s2_neg, s1_out, s2_sig, disable_noise=True, tier_profile=tier_prof, **nag_kw_04)
                if has_orc_tusks_04 and 'noise_mask' not in latent_input and isinstance(mouth_m_lat, torch.Tensor):
                    s2_out = _anchor_orc_tusk_mouth_latent(s2_out, enc_lat_cpu, mouth_mask_lat=mouth_m_lat, style_low=style_low, stage_weight=tusk_w_s2, co_star_t2i_mask_lat=co_star_t2i_mask)
                s2_out = _stabilize_latent_anatomy_outliers(s2_out, dock_cfg=dock_cfg, anatomy_mask_lat=anat_core_lat, ref_lat_zones=ref_lat_zones)
                print(f'[EZ-KREA2-3STAGE] 💎 I2I Steg 3/3 (Polish {eff_s3_ho:.0f}% -> 100% | {max(1, len(s3_sig)-1)} stp @ {stage1_sampler_name}/{stage1_scheduler}, CFG {stage1_cfg})')
                s3_out = sample_stage_with_sigmas(stage1_model, eff_seed, stage1_cfg, stage1_sampler_name, stage1_scheduler, positive, negative, s2_out, s3_sig, disable_noise=True, tier_profile=tier_prof, **nag_kw_04)
                if anc_str > 0.01 and 'noise_mask' not in latent_input:
                    s3_anc_mult = 0.0 if is_2d_style else (0.50 if style_low == 'original' else 0.18)
                    if s3_anc_mult > 0.01:
                        s3_out = _anchor_original_style_latent(s3_out, enc_lat_cpu, anchor_strength=anc_str * s3_anc_mult, face_mask_lat=eff_face_anc_lat, torso_mask_lat=torso_m_lat, mouth_mask_lat=mouth_m_lat, prop_blood_mask_lat=prop_blood_lat, anat_core_mask_lat=anat_core_lat, co_star_t2i_mask_lat=co_star_t2i_mask, dock_cfg=dock_cfg, ref_lat_zones=ref_lat_zones)
                    if has_orc_tusks_04 and isinstance(mouth_m_lat, torch.Tensor):
                        s3_out = _anchor_orc_tusk_mouth_latent(s3_out, enc_lat_cpu, mouth_mask_lat=mouth_m_lat, style_low=style_low, stage_weight=tusk_w_s3, co_star_t2i_mask_lat=co_star_t2i_mask)
                stage3_out = _stabilize_latent_anatomy_outliers(s3_out, dock_cfg=dock_cfg, anatomy_mask_lat=anat_core_lat, ref_lat_zones=ref_lat_zones)
        else:
            if _mp_phase_04 != 'sample_only':
                if hasattr(comfy.model_management, 'unload_all_models'):
                    comfy.model_management.unload_all_models()
                if hasattr(comfy.model_management, 'soft_empty_cache'):
                    comfy.model_management.soft_empty_cache()
            if slot2_free_t2i_canvas_04 and img_arch_04 in ('moss_image', 'minimax_image'):
                active_u_t2i_chk = str(bus.get('active_image_unet') or getattr(stage1_model, '_ez_active_image_unet', '') or '')
                active_l_t2i_chk = bus.get('active_style_loras') if bus.get('active_style_loras') else list(getattr(stage1_model, '_ez_active_style_loras', []) or [])
                active_t_t2i_chk = str(bus.get('active_turbo_lora') or '')
                if img_arch_04 == 'minimax_image' or _has_moss_edit_capability_04(active_u_t2i_chk, active_l_t2i_chk, active_t_t2i_chk):
                    from ..EZ_ENGINES.engine_ez_13_cinematrix_omni_reference_loader import resize_bhwc
                    free_ref_lats_04 = []
                    ref_p_free = omni_b.get('slot2_raw_fullres_image') if (isinstance(omni_b, dict) and isinstance(omni_b.get('slot2_raw_fullres_image'), torch.Tensor)) else ref_p
                    ref_c_free = omni_b.get('slot3_raw_image') if (isinstance(omni_b, dict) and isinstance(omni_b.get('slot3_raw_image'), torch.Tensor)) else ref_c
                    for cand_free_t in (ref_p_free, ref_c_free):
                        if isinstance(cand_free_t, torch.Tensor) and cand_free_t.ndim >= 3 and float(cand_free_t.abs().max().item()) > 1e-04:
                            try:
                                rw_f = int(cand_free_t.shape[-2])
                                rh_f = int(cand_free_t.shape[-3])
                                if img_arch_04 == 'moss_image':
                                    ar_f = float(max(16, rw_f)) / float(max(16, rh_f))
                                    px_f = min(float(max(1, rw_f * rh_f)), 589824.0)
                                    rw_f = max(256, int(round(math.sqrt(px_f * ar_f) / 16.0) * 16))
                                    rh_f = max(256, int(round(math.sqrt(px_f / ar_f) / 16.0) * 16))
                                else:
                                    rw_f = max(64, int(round(float(final_width or base_w) / 16.0) * 16))
                                    rh_f = max(64, int(round(float(final_height or base_h) / 16.0) * 16))
                                f_lat = image_vae.encode(resize_bhwc(cand_free_t, rw_f, rh_f))
                                if f_lat.ndim == 5:
                                    f_lat = f_lat[:, :, 0, :, :]
                                free_ref_lats_04.append(f_lat.detach().cpu())
                            except Exception:
                                pass
                    if free_ref_lats_04:
                        (positive, negative) = attach_native_reference_latents_to_conditioning(
                            positive,
                            negative,
                            free_ref_lats_04,
                            img_arch=img_arch_04,
                            ref_latents_method='index_timestep_zero_text_start',
                        )
                        s2_neg = _zero_out_conditioning(negative) if (math.isclose(eff_s2_cfg, 1.0) and not eff_nag_on_04) else negative
                        print(f'[EZ-04-FREE-REF-T2I] 👗 Injicerade {len(free_ref_lats_04)} fria Person/Outfit-referenslatenter i {img_arch_04} T2I.')
            min_s1_t2i = 1
            upscale_requested = int(final_width) > 0 and int(final_height) > 0 and (int(final_width) != int(base_w) or int(final_height) != int(base_h))
            if single_stage_mode:
                ss_max_px = 1_500_000 if img_arch_04 == 'moss_image' else 2_359_296
                target_fw = max(64, int(round(float(final_width) / 16.0) * 16)) if int(final_width) > 0 else base_w
                target_fh = max(64, int(round(float(final_height) / 16.0) * 16)) if int(final_height) > 0 else base_h
                ss_w = target_fw if (int(final_width) > 0 and target_fw * target_fh <= ss_max_px) else base_w
                ss_h = target_fh if (int(final_height) > 0 and target_fw * target_fh <= ss_max_px) else base_h
                if img_arch_04 == 'moss_image' and int(final_width) > 0 and int(final_height) > 0 and (target_fw * target_fh) > ss_max_px:
                    moss_final_upscale_wh = (target_fw, target_fh)
                    m_sc_t2i = math.sqrt(1_310_720.0 / float(max(1, target_fw * target_fh)))
                    ss_w = max(256, int(round((float(target_fw) * m_sc_t2i) / 16.0) * 16))
                    ss_h = max(256, int(round((float(target_fh) * m_sc_t2i) / 16.0) * 16))
                    print(f'[EZ-04-MOSS-SPEED] ⚡ MOSS-Image 5B T2I snabb-sampling {ss_w}x{ss_h} -> skarp slutuppskalning till {target_fw}x{target_fh}.')
                elif int(final_width) > 0 and int(final_height) > 0 and (ss_w != target_fw or ss_h != target_fh):
                    moss_final_upscale_wh = (target_fw, target_fh)
                    print(f'[EZ-04-PIXEL-UPSCALE] 💎 Single-Stage {img_arch_04.upper()} samplar skarpt vid {ss_w}x{ss_h} -> ren pixel-uppskalning till {target_fw}x{target_fh} efter VAE-avkodning (noll latent-bislerp rutmönster).')
                s1_run_sig = _sigma_schedule(stage1_model, max(min_s1_t2i, int(stage1_steps)), stage1_sampler_name, stage1_scheduler, denoise=1.0)
                if (not bypass_refpack_04) and img_arch_04 == 'minimax_image' and isinstance(bus.get('h3_refmod_spec'), dict):
                    try:
                        from ..EZ_ENGINES.engine_ez_h3_refmod import resolve_h3_refmod_bundle, inject_h3_refmods_into_conditioning
                        rm_t2i_04 = resolve_h3_refmod_bundle(bus['h3_refmod_spec'], vae=image_vae, source_images=None)
                        if rm_t2i_04.get('latents'):
                            positive = inject_h3_refmods_into_conditioning(positive, rm_t2i_04['latents'], step_curve=rm_t2i_04.get('step_curve', 'constant'), is_video=False)
                            negative = inject_h3_refmods_into_conditioning(negative, rm_t2i_04['latents'], step_curve=rm_t2i_04.get('step_curve', 'constant'), is_video=False)
                            print(f"[EZ-04-H3-REFMOD] 🧬 Injicerade {len(rm_t2i_04['latents'])} MiniMaxH3Mod RefMod-latenter i MiniMax-Image T2I (curve={rm_t2i_04.get('step_curve', 'constant')}).")
                    except Exception:
                        pass
                latent_input = _create_empty_krea2_latent(stage1_model, ss_w, ss_h)
                stage1_out = sample_stage_with_sigmas(stage1_model, eff_seed, stage1_cfg, stage1_sampler_name, stage1_scheduler, positive, negative, latent_input, s1_run_sig, disable_noise=False, tier_profile=tier_prof, **nag_kw_04)
                stage3_out = _stabilize_latent_anatomy_outliers(stage1_out, dock_cfg=dock_cfg)
            elif is_baked_img_turbo and upscale_requested:
                s1_full_steps = max(6, min(8, int(stage1_steps)))
                hr_refine_steps = max(4, min(6, int(stage2_steps)))
                s1_run_sig = _sigma_schedule(stage1_model, s1_full_steps, stage1_sampler_name, 'simple', denoise=1.0)
                latent_input = _create_empty_krea2_latent(stage1_model, base_w, base_h)
                print(f'[EZ-KREA2-TURBO-HR] 🎨 T2I Steg 1/2 (Full Base {base_w}x{base_h} | {s1_full_steps} stp @ {stage1_sampler_name}/simple, CFG {stage1_cfg})')
                stage1_out = sample_stage_with_sigmas(stage1_model, eff_seed, stage1_cfg, stage1_sampler_name, 'simple', positive, negative, latent_input, s1_run_sig, disable_noise=False, tier_profile=tier_prof, **nag_kw_04)
                (stage2_input, did_upscale) = _maybe_upscale_latent(stage1_model, stage1_out, final_width, final_height, upscale_method)
                hr_sig = _sigma_schedule(stage2_model, hr_refine_steps, stage2_sampler_name, 'simple', denoise=0.45)
                print(f'[EZ-KREA2-TURBO-HR] 💎 T2I Steg 2/2 (Hires-Refine {final_width}x{final_height} | {max(1, len(hr_sig)-1)} stp @ denoise=0.45 {stage2_sampler_name}/simple, CFG {eff_s2_cfg})')
                stage2_out = sample_stage_with_sigmas(stage2_model, eff_seed + 17, eff_s2_cfg, stage2_sampler_name, 'simple', positive, s2_neg, stage2_input, hr_sig, disable_noise=False, tier_profile=tier_prof, **nag_kw_04)
                stage3_out = _stabilize_latent_anatomy_outliers(stage2_out, dock_cfg=dock_cfg)
            else:
                (s1_sig, s2_sig, s3_sig) = build_three_stage_sigma_triplet(stage1_model, stage2_model, stage1_steps, stage2_steps, stage1_sampler_name, stage1_scheduler, stage2_sampler_name, stage2_scheduler, handoff_percent, stage3_handoff_percent, denoise=1.0)
                s1_run_sig = s1_sig.clone()
                if upscale_requested:
                    s1_run_sig[-1] = 0.0
                latent_input = _create_empty_krea2_latent(stage1_model, base_w, base_h)
                print(f'[EZ-KREA2-3STAGE] 🎨 T2I Steg 1/3 (Raw 0% -> {float(handoff_percent):.0f}% | {max(1, len(s1_run_sig)-1)} stp @ {stage1_sampler_name}/{stage1_scheduler}, CFG {stage1_cfg})')
                stage1_out = sample_stage_with_sigmas(stage1_model, eff_seed, stage1_cfg, stage1_sampler_name, stage1_scheduler, positive, negative, latent_input, s1_run_sig, disable_noise=False, tier_profile=tier_prof, **nag_kw_04)
                (stage2_input, did_upscale) = _maybe_upscale_latent(stage1_model, stage1_out, final_width, final_height, upscale_method)
                stage2_disable_noise = not did_upscale
                print(f'[EZ-KREA2-3STAGE] ⚡ T2I Steg 2/3 (Turbo {float(handoff_percent):.0f}% -> {float(stage3_handoff_percent):.0f}% | {max(1, len(s2_sig)-1)} stp @ {stage2_sampler_name}/{stage2_scheduler}, CFG {eff_s2_cfg}, Bislerp={did_upscale})')
                stage2_out = sample_stage_with_sigmas(stage2_model, eff_seed, eff_s2_cfg, stage2_sampler_name, stage2_scheduler, positive, s2_neg, stage2_input, s2_sig, disable_noise=stage2_disable_noise, tier_profile=tier_prof, **nag_kw_04)
                stage2_out = _stabilize_latent_anatomy_outliers(stage2_out, dock_cfg=dock_cfg)
                print(f'[EZ-KREA2-3STAGE] 💎 T2I Steg 3/3 (Polish {float(stage3_handoff_percent):.0f}% -> 100% | {max(1, len(s3_sig)-1)} stp @ {stage1_sampler_name}/{stage1_scheduler}, CFG {stage1_cfg})')
                stage3_out = sample_stage_with_sigmas(stage1_model, eff_seed, stage1_cfg, stage1_sampler_name, stage1_scheduler, positive, negative, stage2_out, s3_sig, disable_noise=True, tier_profile=tier_prof, **nag_kw_04)
        s3_samples = stage3_out['samples']
        if _mp_phase_04 == 'sample_only':
            return {
                'mp_phase': 'sample_only',
                's3_samples_cpu': s3_samples.detach().cpu(),
                'moss_final_upscale_wh': moss_final_upscale_wh,
            }
        if _mp_phase_04 != 'decode_and_save':
            if hasattr(comfy.model_management, 'unload_all_models'):
                comfy.model_management.unload_all_models()
            if hasattr(comfy.model_management, 'soft_empty_cache'):
                comfy.model_management.soft_empty_cache()
        try:
            decoded_image = image_vae.decode(s3_samples)
        except Exception:
            if aggressive_purge:
                comfy.model_management.soft_empty_cache()
            decoded_image = image_vae.decode_tiled(s3_samples, tile_x=tile_sz, tile_y=tile_sz)
        if decoded_image.ndim == 5:
            decoded_image = decoded_image.reshape(-1, decoded_image.shape[-3], decoded_image.shape[-2], decoded_image.shape[-1])
        decoded_image = torch.clamp(decoded_image.detach().cpu().float(), 0.0, 1.0)
        if moss_final_upscale_wh is not None and decoded_image.ndim >= 3 and (int(decoded_image.shape[-2]) != int(moss_final_upscale_wh[0]) or int(decoded_image.shape[-3]) != int(moss_final_upscale_wh[1])):
            try:
                from ..EZ_ENGINES.engine_ez_13_cinematrix_omni_reference_loader import resize_bhwc
                decoded_image = torch.clamp(resize_bhwc(decoded_image, int(moss_final_upscale_wh[0]), int(moss_final_upscale_wh[1])), 0.0, 1.0)
            except Exception:
                pass
        did_s2_face_swap_04 = False
        slot2_explicit_user_input_04 = (
            bool(omni_b.get('slot2_explicit_user_input', True))
            and not bool(omni_b.get('slot2_from_refpack', False))
            and not bool(omni_b.get('t2i_free_refpack_mode', False))
        )
        if (
            slot2_explicit_user_input_04
            and has_slot2_single_identity_04
            and ref_p_full is not None
            and s2_id_str_04 > 0.05
            and ('reactor' in s2_focus_04 or 'faceid' in s2_focus_04 or 'identity' in s2_focus_04 or not s2_focus_04)
        ):
            (decoded_image, did_s2_face_swap_04) = _apply_zero_ghost_slot2_face_identity_swap_bhwc(
                decoded_image,
                ref_p_full,
                identity_strength=s2_id_str_04,
                dock_cfg=dock_cfg,
            )
        explicit_s2_ad_04 = bool(s2_ad_denoise_04 > 0.05 and (not same_s1_s2_04) and (has_slot2_single_identity_04 or (ref_p_full is not None and 'adetailer' in s2_focus_04)))
        auto_face_detailer_04 = bool(enable_face_detailer) and has_human_subj_04 and float(face_detailer_denoise if face_detailer_denoise is not None else 0.36) > 0.05 and (style_low not in ('cartoonish',))
        if explicit_s2_ad_04 or auto_face_detailer_04:
            eff_ad_denoise_04 = (
                max(float(s2_ad_denoise_04), float(face_detailer_denoise or 0.36) if did_s2_face_swap_04 else float(s2_ad_denoise_04))
                if explicit_s2_ad_04
                else float(face_detailer_denoise if face_detailer_denoise is not None else 0.36)
            )
            if did_s2_face_swap_04 and (has_moss_turbo_04 or is_baked_img_turbo or is_sdxl_dmd2_04 or has_flux_turbo_04 or has_anima_turbo_04):
                eff_ad_denoise_04 = min(eff_ad_denoise_04, 0.24)
            decoded_image = _run_krea2_adetailer_face_refine_pass_bhwc(
                decoded_image,
                stage1_model=stage1_model,
                image_vae=image_vae,
                positive=positive,
                negative=negative,
                eff_seed=eff_seed,
                stage1_steps=stage1_steps,
                stage1_cfg=stage1_cfg,
                stage1_sampler_name=stage1_sampler_name,
                stage1_scheduler=stage1_scheduler,
                adetailer_denoise=eff_ad_denoise_04,
                tier_profile=tier_prof,
                dock_cfg=dock_cfg,
                only_when_small_or_swapped=(not explicit_s2_ad_04),
                was_face_swapped=bool(did_s2_face_swap_04),
                max_face_height_ratio=0.34,
                nag_kwargs=nag_kw_04,
            )
        anatomy_preview_img = decoded_image.clone()
        allow_skin_polish = bool(enable_frequency_polish) and (style_low not in ('cartoonish', 'anime', 'original', 'semi-real'))
        if allow_skin_polish and float(skin_polish_opacity) > 0.01:
            try:
                if style_low == 'semi-real':
                    eff_blur_r = min(max(float(skin_blur_radius), 1.8), 2.6)
                    eff_tex_s = max(float(skin_texture_strength), 1.02)
                elif age_years <= 20:
                    eff_blur_r = min(max(float(skin_blur_radius), 1.8), 2.5)
                    eff_tex_s = max(float(skin_texture_strength), 1.04)
                elif age_years <= 29:
                    eff_blur_r = min(float(skin_blur_radius), 2.5)
                    eff_tex_s = max(float(skin_texture_strength), 1.06)
                else:
                    eff_blur_r = min(float(skin_blur_radius), 2.4)
                    eff_tex_s = max(float(skin_texture_strength), 1.24)
                (decoded_image, anatomy_preview_img) = _apply_frequency_separation_polish(decoded_image, blur_radius=eff_blur_r, texture_strength=eff_tex_s, mix_opacity=float(skin_polish_opacity), dock_cfg=dock_cfg)
            except Exception:
                pass
        stage3_out = {'samples': s3_samples.detach().cpu()}
        ui_images = []
        saved_kf_path = ''
        if decoded_image.shape[0] > 0:
            now_dt = datetime.now()
            ts_now = now_dt.strftime('%Y%m%d_%H%M%S')
            arr_u8 = np.clip(decoded_image[0].numpy() * 255.0, 0, 255).astype(np.uint8)
            pure_pil = Image.fromarray(arr_u8)
            vid_meta_04 = _resolve_pipeline_video_model_metadata(bus)
            active_img_unet = str(bus.get('active_image_unet') or getattr(stage1_model, '_ez_active_image_unet', '') or '')
            active_img_loras = bus.get('active_style_loras') if bus.get('active_style_loras') else list(getattr(stage1_model, '_ez_active_style_loras', []) or [])
            model_file_tag_04 = _build_keyframe_model_file_tag(active_img_unet, img_arch_04)
            kf_meta_payload = {
                'generator': 'EZ Cinematrix Studio v3.5 // Node [04] Multi-Arch Keyframe Sampler',
                'timestamp': now_dt.strftime('%Y-%m-%d %H:%M:%S'),
                'style_target': style_low,
                'seed': int(eff_seed),
                'seed_mode': str(seed_mode),
                'resolution': f'{pure_pil.width}x{pure_pil.height}',
                'i2i_denoise': round(float(i2i_denoise), 3),
                'handoff_percent': round(float(handoff_percent), 2),
                'stage3_handoff_percent': round(float(stage3_handoff_percent), 2),
                'stage1': {'steps': int(stage1_steps), 'cfg': float(stage1_cfg), 'sampler': str(stage1_sampler_name), 'scheduler': str(stage1_scheduler)},
                'stage2': {'steps': int(stage2_steps), 'cfg': float(eff_s2_cfg), 'sampler': str(stage2_sampler_name), 'scheduler': str(stage2_scheduler)},
                'upscale_method': str(upscale_method),
                'enable_frequency_polish': bool(enable_frequency_polish),
                'subject_1_age': str(bus.get('subject_1_age', '')),
                'active_image_unet': active_img_unet,
                'active_style_loras': active_img_loras,
                'video_model': str(vid_meta_04.get('active_video_unet', '')),
                'active_video_unet': str(vid_meta_04.get('active_video_unet', '')),
                'video_unet_fl2va': str(vid_meta_04.get('video_unet_fl2va', '')),
                'video_unet_ref2va': str(vid_meta_04.get('video_unet_ref2va', '')),
                'video_clip_name': str(vid_meta_04.get('video_clip_name', '')),
                'video_vae_name': str(vid_meta_04.get('video_vae_name', '')),
                'audio_vae_name': str(vid_meta_04.get('audio_vae_name', '')),
                'active_video_loras': vid_meta_04.get('active_video_loras', []),
                'video_turbo_lora': str(vid_meta_04.get('video_turbo_lora', '')),
                'krea2_image_prompt': eff_pos_str,
                'h3_video_timeline_prompt': str(bus.get('h3_video_timeline_prompt', '') or ''),
                'image_negative_prompt': eff_neg_str,
                'adaptive_negative_prompt': eff_neg_str,
                'nag_enabled': bool(eff_nag_on_04),
                'nag_scale': round(float(nag_kw_04['nag_scale']), 2),
                'nag_tau': round(float(nag_kw_04['nag_tau']), 2),
                'nag_alpha': round(float(nag_kw_04['nag_alpha']), 2),
            }
            hidden_prompt_04 = _extra_kwargs.get('comfy_prompt') if _extra_kwargs.get('comfy_prompt') is not None else _extra_kwargs.get('prompt')
            hidden_extra_png_04 = _extra_kwargs.get('extra_pnginfo')
            hidden_uid_04 = _extra_kwargs.get('unique_id')
            turbo_spec_04 = getattr(stage2_model, '_ez_turbo_spec', None) or getattr(stage1_model, '_ez_turbo_spec', None)
            extra_turbo_04 = None
            if isinstance(turbo_spec_04, (list, tuple)) and len(turbo_spec_04) >= 2:
                t_name_04 = str(turbo_spec_04[0] or '').strip()
                t_str_04 = float(turbo_spec_04[1] or 0.0)
                if t_name_04 and t_name_04.lower() != 'none' and abs(t_str_04) > 1e-05 and (int(stage2_steps) > 0 or bool(auto_cfg_04.get('log_msg'))):
                    extra_turbo_04 = (t_name_04, t_str_04)
            eff_meta_denoise_04 = 1.0 if bool(is_t2i_mode) else round(float(i2i_denoise), 3)
            runtime_ov_04 = {
                'seed': int(eff_seed),
                'handoff_percent': round(float(handoff_percent), 2),
                'stage1_steps': int(stage1_steps),
                'stage1_cfg': float(stage1_cfg),
                'stage1_sampler_name': str(stage1_sampler_name),
                'stage1_scheduler': str(stage1_scheduler),
                'stage2_steps': int(stage2_steps),
                'stage2_cfg': float(eff_s2_cfg),
                'final_width': int(pure_pil.width),
                'final_height': int(pure_pil.height),
            }
            meta_pol_04 = _resolve_metadata_export_policy(save_metadata, metadata_storage)
            png_info_04 = None
            if meta_pol_04['save_with_meta']:
                (png_info_04, _meta_bundle_04) = build_comfy_and_civitai_pnginfo(
                    positive_prompt=eff_pos_str,
                    negative_prompt=eff_neg_str,
                    steps=int(stage1_steps),
                    sampler_name=str(stage1_sampler_name),
                    scheduler=str(stage1_scheduler),
                    cfg_scale=float(stage1_cfg),
                    seed=int(eff_seed),
                    width=int(pure_pil.width),
                    height=int(pure_pil.height),
                    model_name=active_img_unet,
                    lora_entries=active_img_loras,
                    extra_turbo_lora=extra_turbo_04,
                    denoise=eff_meta_denoise_04,
                    cinematrix_payload=kf_meta_payload,
                    hidden_prompt=hidden_prompt_04,
                    hidden_extra_pnginfo=hidden_extra_png_04,
                    unique_id=hidden_uid_04,
                    sync_ez04_widgets=True,
                    autopilot_applied=bool(auto_cfg_04.get('log_msg')),
                    runtime_overrides=runtime_ov_04,
                    prefer_video_model_inference=False,
                    model_folder_categories=('diffusion_models', 'unet', 'checkpoints'),
                )
            bus['krea2_saved_metadata'] = kf_meta_payload
            mp_tag_04 = str(bus.get('multi_prompt_item_tag') or '').strip()
            mp_tag_seg_04 = f'{mp_tag_04}_' if mp_tag_04 else ''
            if save_keyframe_to_disk:
                base_out_dir = Path(folder_paths.get_output_directory())
                target_out_dir = _resolve_date_subfolder_path(base_out_dir, date_folder_format, now_dt=now_dt)
                out_stem = f'EZ_{model_file_tag_04}_Keyframe_{mp_tag_seg_04}{style_slug}_{ts_now}_{int(eff_seed) % 10000}'
                out_fname = f'{out_stem}.png'
                if meta_pol_04['save_with_meta']:
                    with_meta_dir = target_out_dir / meta_pol_04['with_meta_dirname']
                    with_meta_dir.mkdir(parents=True, exist_ok=True)
                    with_meta_path = with_meta_dir / out_fname
                    if meta_pol_04['embed_in_file'] and png_info_04 is not None:
                        pure_pil.save(str(with_meta_path), pnginfo=png_info_04)
                    else:
                        pure_pil.save(str(with_meta_path))
                    if meta_pol_04['write_txt_sidecar']:
                        try:
                            txt_sidecar = with_meta_dir / f'{out_stem}.txt'
                            txt_sidecar.write_text(_format_metadata_as_text(kf_meta_payload), encoding='utf-8')
                            bus['keyframe_txt_sidecar_path'] = str(txt_sidecar)
                        except Exception:
                            pass
                    if meta_pol_04['write_json_sidecar']:
                        try:
                            meta_sidecar = with_meta_dir / f'{out_stem}.metadata.json'
                            meta_sidecar.write_text(json.dumps(kf_meta_payload, indent=2, ensure_ascii=False), encoding='utf-8')
                            bus['keyframe_sidecar_path'] = str(meta_sidecar)
                        except Exception:
                            pass
                    saved_kf_path = str(with_meta_path)
                if meta_pol_04['save_without_meta']:
                    without_meta_dir = target_out_dir / meta_pol_04['without_meta_dirname']
                    without_meta_dir.mkdir(parents=True, exist_ok=True)
                    clean_kf_path = without_meta_dir / out_fname
                    pure_pil.save(str(clean_kf_path))
                    bus['keyframe_without_metadata_path'] = str(clean_kf_path)
                    if not saved_kf_path:
                        saved_kf_path = str(clean_kf_path)
                bus['keyframe_filename'] = out_fname
                bus['keyframe_saved_path'] = saved_kf_path
            temp_dir = Path(folder_paths.get_temp_directory())
            temp_dir.mkdir(parents=True, exist_ok=True)
            prev_fname = f'EZ_{model_file_tag_04}_Preview_{mp_tag_seg_04}{style_slug}_{ts_now}_{int(eff_seed) % 10000}.png'
            prev_pil = pure_pil.copy()
            try:
                draw = ImageDraw.Draw(prev_pil)
                (pw, ph) = prev_pil.size
                dock_tag = 'DOCK: OVERRIDE' if dock_cfg else 'ANATOMY: AUTO'
                polish_tag = f'FREQ-POLISH: ON ({dock_tag})' if enable_frequency_polish else f'FREQ-POLISH: OFF ({dock_tag})'
                arch_hud_lbl = 'KREA 2' if img_arch_04 == 'krea2' else img_arch_04.upper()
                mp_hud_seg = f'{mp_tag_04} // ' if mp_tag_04 else ''
                info_txt = f'EZ [04] {mp_hud_seg}{arch_hud_lbl} // STYLE: {style_slug.upper()} // {pw}x{ph} // SEED: {eff_seed} // {polish_tag}'
                font_obj = None
                font_sz = max(22, int(pw * 0.024))
                for cand_sz in range(font_sz, 13, -2):
                    for f_name in ('consolab.ttf', 'arialbd.ttf', 'segoeuib.ttf', 'DejaVuSans-Bold.ttf', 'DejaVuSansMono-Bold.ttf'):
                        try:
                            font_obj = ImageFont.truetype(f_name, cand_sz)
                            break
                        except Exception:
                            continue
                    if font_obj is None:
                        try:
                            font_obj = ImageFont.load_default(size=cand_sz)
                        except Exception:
                            font_obj = ImageFont.load_default()
                    bbox = draw.textbbox((0, 0), info_txt, font=font_obj)
                    if (bbox[2] - bbox[0]) <= (pw - 28):
                        font_sz = cand_sz
                        break
                    font_obj = None
                if font_obj is None:
                    font_obj = ImageFont.load_default(size=18)
                bbox = draw.textbbox((0, 0), info_txt, font=font_obj)
                txt_h = max(16, bbox[3] - bbox[1])
                bar_h = max(36, int(txt_h * 1.85))
                draw.rectangle([(0, ph - bar_h), (pw, ph)], fill=(10, 12, 18))
                draw.line([(0, ph - bar_h), (pw, ph - bar_h)], fill=(0, 240, 255), width=max(2, int(ph * 0.002)))
                txt_y = ph - bar_h + max(4, (bar_h - txt_h) // 2) - bbox[1]
                draw.text((14, txt_y), info_txt, fill=(0, 240, 255), font=font_obj)
            except Exception:
                pass
            if meta_pol_04['save_with_meta'] and meta_pol_04['embed_in_file'] and png_info_04 is not None:
                prev_pil.save(str(temp_dir / prev_fname), pnginfo=png_info_04)
            else:
                prev_pil.save(str(temp_dir / prev_fname))
            anat_fname = f'EZ_{model_file_tag_04}_Anatomy_{style_slug}_{ts_now}_{int(eff_seed) % 10000}.png'
            try:
                if isinstance(anatomy_preview_img, torch.Tensor) and anatomy_preview_img.ndim == 4 and (anatomy_preview_img.shape[0] > 0):
                    a_u8 = np.clip(anatomy_preview_img[0].numpy() * 255.0, 0, 255).astype(np.uint8)
                    Image.fromarray(a_u8).save(str(temp_dir / anat_fname))
            except Exception:
                pass
            k_meta = {'filename': prev_fname, 'anatomy_png': anat_fname, 'subfolder': '', 'type': 'temp'}
            ui_images.append(k_meta)
            try:
                from server import PromptServer
                if getattr(PromptServer, 'instance', None) is not None:
                    PromptServer.instance.send_sync('ez_cinematrix_krea2_ready', k_meta)
            except Exception:
                pass
        if (not bool(bus.get('multi_prompt_keep_vram_hot', False))) and (aggressive_purge or not bool(tier_prof.get('persistent_vram_weights', False))):
            loaded_list = getattr(comfy.model_management, 'current_loaded_models', None)
            if isinstance(loaded_list, list):
                while len(loaded_list) > 0:
                    lm = loaded_list.pop()
                    try:
                        lm.currently_used = False
                        lm.model_unload()
                    except Exception:
                        pass
            if hasattr(comfy.model_management, 'unload_all_models'):
                comfy.model_management.unload_all_models()
            comfy.model_management.soft_empty_cache()
            gc.collect()
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        _store_cached_krea2_keyframe(krea_sig=krea_sig, decoded_image=decoded_image, stage3_out=stage3_out, anatomy_preview_img=anatomy_preview_img, ui_images=ui_images, keyframe_path=saved_kf_path, eff_seed=eff_seed)
        _KREA2_KEYFRAME_VAULT['krea2_saved_metadata'] = dict(bus.get('krea2_saved_metadata') or {})
        _KREA2_KEYFRAME_VAULT['keyframe_sidecar_path'] = str(bus.get('keyframe_sidecar_path') or '')
        bus['keyframe_ready'] = True
        bus['keyframe_image'] = decoded_image
        bus['image_sampler_seed'] = int(eff_seed)
        bus = _sanitize_bus_for_video_handoff(bus)
        return {'ui': {'ez_images': ui_images}, 'result': (decoded_image, stage3_out, bus, anatomy_preview_img)}
