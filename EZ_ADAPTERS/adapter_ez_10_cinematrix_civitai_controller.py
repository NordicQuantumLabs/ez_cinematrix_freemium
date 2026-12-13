# -*- coding: utf-8 -*-
from ..EZ_ENGINES.engine_ez_10_cinematrix_civitai_controller import _get_suite_root, get_civitai_cache_dir, get_civitai_credentials_path, _get_asset_url_registry_path, load_asset_url_registry, register_asset_download_metadata, verify_civitai_license_status, load_civitai_api_key, save_civitai_api_key, purge_civitai_cache, classify_modality_from_metadata, inspect_safetensors_modality, _find_local_asset_full_path, ensure_civitai_asset_local, enforce_modality_lock, _normalize_arch_key, resolve_architecture_companions, download_architecture_companions, cache_civitai_media_thumbnail, _resolve_sort_label, _resolve_period_label, query_civitai_catalog, fetch_civitai_model_details, _get_recipes_file, load_civitai_recipes, save_civitai_recipe, delete_civitai_recipe, _find_sidecar_preview, scan_local_comfyui_assets, download_civitai_asset_to_comfyui, build_civitai_controller_specs, register_civitai_promptserver_routes, CACHE_TTL_DAYS, CACHE_TTL_SECONDS, IMAGE_BASE_MODELS, VIDEO_BASE_MODELS, CIVITAI_SORT_PRESETS, CIVITAI_PERIOD_PRESETS, CIVITAI_DOMAIN_PRESETS, CIVITAI_MODALITY_PRESETS, COMPANION_ARCH_PROFILES

import hashlib
import json
import os
import re
import struct
import time
import urllib.parse
import urllib.request
from pathlib import Path
import folder_paths
import torch

_ARCH_KEY_TO_DISPLAY = {
    'KREA2': 'KREA2',
    'MOSS_IMAGE': 'MOSS-Image',
    'ANIMA': 'Anima',
    'FLUX': 'Flux.1 D',
    'QWEN_IMAGE': 'Qwen-Image',
    'SDXL': 'SDXL 1.0',
    'PONY': 'Pony',
    'ILLUSTRIOUS': 'Illustrious',
}

_ARCH_LORA_MISMATCH_TOKENS = {
    'MOSS_IMAGE': ('krea', 'snofs', 'raw_to_turbo', 'qwen_image', 'qwen-image', 'flux', 'chroma', 'schnell', 'sdxl', 'pony', 'illustrious', 'ilxl', 'dmd2', 'minimax', 'circlestone'),
    'ANIMA': ('krea', 'snofs', 'raw_to_turbo', 'moss', 'qwen_image', 'qwen-image', 'flux', 'chroma', 'schnell', 'sdxl', 'pony', 'illustrious', 'ilxl', 'dmd2', 'minimax'),
    'KREA2': ('moss', 'circlestone', 'sdxl', 'pony', 'illustrious', 'ilxl', 'dmd2'),
    'FLUX': ('krea', 'raw_to_turbo', 'moss', 'circlestone', 'sdxl', 'pony', 'illustrious', 'ilxl'),
    'SDXL': ('krea', 'raw_to_turbo', 'moss', 'circlestone', 'flux', 'qwen_image'),
    'PONY': ('krea', 'raw_to_turbo', 'moss', 'circlestone', 'flux', 'qwen_image'),
    'ILLUSTRIOUS': ('krea', 'raw_to_turbo', 'moss', 'circlestone', 'flux', 'qwen_image'),
}


def _detect_live_ez03_image_selection(bus: dict = None) -> dict:
    """Inspects live ComfyUI PromptServer graph (or bus) to read EZ [03]'s active local image UNet and remote_hub_mode."""
    info = {'unet_name': '', 'clip_type': '', 'remote_hub_mode': 'local_priority', 'source': ''}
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
                    if not isinstance(n_def, dict):
                        continue
                    ct = str(n_def.get('class_type', '') or '')
                    if 'EZCinematrixImageModelAndLoraSplitter' in ct or '03_Cinematrix' in ct:
                        n_in = n_def.get('inputs') if isinstance(n_def.get('inputs'), dict) else {}
                        u_val = n_in.get('unet_name', '')
                        c_val = n_in.get('clip_type', '')
                        r_val = n_in.get('remote_hub_mode', 'local_priority')
                        if isinstance(u_val, str) and u_val.strip() and u_val.strip() != 'None':
                            info['unet_name'] = u_val.strip()
                        if isinstance(c_val, str) and c_val.strip():
                            info['clip_type'] = c_val.strip()
                        if isinstance(r_val, str) and r_val.strip():
                            info['remote_hub_mode'] = r_val.strip()
                        info['source'] = 'live_graph'
                        break
    except Exception:
        pass
    if (not info['unet_name']) and isinstance(bus, dict):
        b_unet = str(bus.get('active_image_unet') or '').strip()
        b_arch = str(bus.get('active_image_arch') or '').strip()
        if b_unet and b_unet != 'None':
            info['unet_name'] = b_unet
            info['clip_type'] = b_arch or info['clip_type']
            info['source'] = 'bus'
    return info


def _is_anima_asset_name(low: str) -> bool:
    if 'animatediff' in low or 'inanime' in low:
        return False
    return bool(re.search(r'(?:^|[/\\\s_\-.])anima(?:[/\\\s_\-.]|$|v\d|\d)', low) or 'circlestone' in low)


def _is_asset_incompatible_with_arch(asset_name: str, target_arch_key: str, is_turbo: bool = False) -> bool:
    raw = str(asset_name or '').strip()
    if not raw or raw == 'None':
        return False
    low = raw.lower()
    t_key = str(target_arch_key or '').upper()
    is_anima_asset = _is_anima_asset_name(low)
    if t_key == 'MOSS_IMAGE':
        if is_turbo:
            return ('moss' not in low)
        return ('moss' not in low) and (is_anima_asset or any(tok in low for tok in _ARCH_LORA_MISMATCH_TOKENS['MOSS_IMAGE']))
    if t_key == 'ANIMA':
        if is_turbo:
            return not is_anima_asset
        return (not is_anima_asset) and any(tok in low for tok in _ARCH_LORA_MISMATCH_TOKENS['ANIMA'])
    if is_anima_asset:
        return True
    bad_toks = _ARCH_LORA_MISMATCH_TOKENS.get(t_key, ())
    if not bad_toks:
        return False
    if t_key == 'KREA2' and 'krea' in low:
        return False
    if t_key == 'FLUX' and 'flux' in low and 'krea' not in low:
        return False
    return any(tok in low for tok in bad_toks)


class EzCinematrixCivitaiControllerAdapter:
    """Adapter routing strictly type-locked Image (KREA2/MOSS-Image/Anima/Flux/SDXL) and Video (MiniMax H3/Wan/LTXV) specs."""

    @staticmethod
    def execute_controller(controller_modality, civitai_domain, sort_by, time_period, image_architecture, image_unet_name, image_style_lora_1, image_style_strength_1, image_style_lora_2, image_style_strength_2, image_style_lora_3, image_style_strength_3, image_turbo_lora, image_turbo_strength, video_architecture, video_unet_fl2va, video_lora_1, video_lora_1_strength, video_lora_2, video_lora_2_strength, video_lora_3, video_lora_3_strength, video_turbo_lora, video_turbo_strength, image_style_lora_4='None', image_style_strength_4=0.4, enable_image_lora_1=True, enable_image_lora_2=True, enable_image_lora_3=True, enable_image_lora_4=True, enable_image_turbo_lora=True, video_lora_4='None', video_lora_4_strength=0.35, enable_video_lora_1=True, enable_video_lora_2=True, enable_video_lora_3=True, enable_video_lora_4=True, enable_video_turbo_lora=True, trigger_words='', active_recipe_name='None', auto_purge_30d_cache=True, cinematrix_bus=None):
        bus = dict(cinematrix_bus) if isinstance(cinematrix_bus, dict) else {}
        live_03 = _detect_live_ez03_image_selection(bus)
        is_03_hub_override = str(live_03.get('remote_hub_mode') or 'local_priority').strip().lower().startswith('hub_override')
        live_03_unet = str(live_03.get('unet_name') or '').strip()
        live_03_clip = str(live_03.get('clip_type') or '').strip()
        if (not is_03_hub_override) and (live_03_unet or live_03_clip):
            arch_03_key = _normalize_arch_key(f'{live_03_unet} {live_03_clip}', 'IMAGE')
            arch_10_key = _normalize_arch_key(str(image_architecture or 'KREA2'), 'IMAGE')
            if arch_03_key != arch_10_key:
                synced_arch_disp = _ARCH_KEY_TO_DISPLAY.get(arch_03_key, arch_03_key)
                print(
                    f'[EZ-10-ARCH-SYNC] 🔄 [03] använder "{live_03_unet or live_03_clip}" ({arch_03_key}) i local_priority -> '
                    f'Synkar automatiskt [10] från gammal "{image_architecture}" ({arch_10_key}) till "{synced_arch_disp}" och spärrar inkompatibla {arch_10_key}-inställningar!'
                )
                image_architecture = synced_arch_disp
                if str(image_unet_name or 'None').strip() not in ('', 'None') and _normalize_arch_key(str(image_unet_name), 'IMAGE') != arch_03_key:
                    image_unet_name = live_03_unet if live_03_unet else 'None'
                if _is_asset_incompatible_with_arch(image_style_lora_1, arch_03_key):
                    image_style_lora_1 = 'None'
                    enable_image_lora_1 = False
                if _is_asset_incompatible_with_arch(image_style_lora_2, arch_03_key):
                    image_style_lora_2 = 'None'
                    enable_image_lora_2 = False
                if _is_asset_incompatible_with_arch(image_style_lora_3, arch_03_key):
                    image_style_lora_3 = 'None'
                    enable_image_lora_3 = False
                if _is_asset_incompatible_with_arch(image_style_lora_4, arch_03_key):
                    image_style_lora_4 = 'None'
                    enable_image_lora_4 = False
                if _is_asset_incompatible_with_arch(image_turbo_lora, arch_03_key, is_turbo=True):
                    image_turbo_lora = 'None'
                    enable_image_turbo_lora = False
                if str(active_recipe_name or 'None').strip() not in ('', 'None'):
                    active_recipe_name = 'None'
        (img_m_spec, img_l_spec, vid_m_spec, vid_l_spec, trig_out) = build_civitai_controller_specs(controller_modality=controller_modality, civitai_domain=civitai_domain, sort_by=sort_by, time_period=time_period, image_architecture=image_architecture, image_unet_name=image_unet_name, image_style_lora_1=image_style_lora_1, image_style_strength_1=image_style_strength_1, image_style_lora_2=image_style_lora_2, image_style_strength_2=image_style_strength_2, image_style_lora_3=image_style_lora_3, image_style_strength_3=image_style_strength_3, image_turbo_lora=image_turbo_lora, image_turbo_strength=image_turbo_strength, video_architecture=video_architecture, video_unet_fl2va=video_unet_fl2va, video_lora_1=video_lora_1, video_lora_1_strength=video_lora_1_strength, video_lora_2=video_lora_2, video_lora_2_strength=video_lora_2_strength, video_lora_3=video_lora_3, video_lora_3_strength=video_lora_3_strength, video_turbo_lora=video_turbo_lora, video_turbo_strength=video_turbo_strength, image_style_lora_4=image_style_lora_4, image_style_strength_4=image_style_strength_4, enable_image_lora_1=enable_image_lora_1, enable_image_lora_2=enable_image_lora_2, enable_image_lora_3=enable_image_lora_3, enable_image_lora_4=enable_image_lora_4, enable_image_turbo_lora=enable_image_turbo_lora, video_lora_4=video_lora_4, video_lora_4_strength=video_lora_4_strength, enable_video_lora_1=enable_video_lora_1, enable_video_lora_2=enable_video_lora_2, enable_video_lora_3=enable_video_lora_3, enable_video_lora_4=enable_video_lora_4, enable_video_turbo_lora=enable_video_turbo_lora, trigger_words=trigger_words, active_recipe_name=active_recipe_name, auto_purge_30d_cache=auto_purge_30d_cache)
        act_img_l = [str(it[0]) for it in (img_l_spec.get('style_loras') or []) if isinstance(it, (list, tuple)) and len(it) >= 1 and str(it[0] or '').strip() not in ('', 'None')]
        act_vid_l = [str(it[0]) for it in (vid_l_spec.get('video_loras') or []) if isinstance(it, (list, tuple)) and len(it) >= 1 and str(it[0] or '').strip() not in ('', 'None')]
        if act_img_l or act_vid_l or str(img_m_spec.get('unet_name') or 'None') != 'None' or str(vid_m_spec.get('video_unet_fl2va') or 'None') != 'None':
            print(f"[EZ-10-HUB] ⚡ Aktiva val i [10] Recipe Hub ({image_architecture}) -> Bild-LoRAs={act_img_l or 'Inga'} | Video-LoRAs={act_vid_l or 'Inga'} (OBS: [03]/[05] skyddar lokala val som standard via local_priority).")
        bus['civitai_image_model_spec'] = img_m_spec
        bus['civitai_image_lora_spec'] = img_l_spec
        bus['civitai_video_model_spec'] = vid_m_spec
        bus['civitai_video_lora_spec'] = vid_l_spec
        if trig_out:
            bus['civitai_trigger_words'] = trig_out
        return (img_m_spec, img_l_spec, vid_m_spec, vid_l_spec, trig_out, bus)
