# -*- coding: utf-8 -*-
from ..EZ_ENGINES.engine_ez_10_cinematrix_civitai_controller import _get_suite_root, get_civitai_cache_dir, get_civitai_credentials_path, _get_asset_url_registry_path, load_asset_url_registry, register_asset_download_metadata, verify_civitai_license_status, load_civitai_api_key, save_civitai_api_key, purge_civitai_cache, classify_modality_from_metadata, inspect_safetensors_modality, _find_local_asset_full_path, ensure_civitai_asset_local, enforce_modality_lock, _normalize_arch_key, resolve_architecture_companions, download_architecture_companions, cache_civitai_media_thumbnail, _resolve_sort_label, _resolve_period_label, query_civitai_catalog, fetch_civitai_model_details, _get_recipes_file, load_civitai_recipes, save_civitai_recipe, delete_civitai_recipe, _find_sidecar_preview, scan_local_comfyui_assets, download_civitai_asset_to_comfyui, download_acestep_official_bundle, build_civitai_controller_specs, register_civitai_promptserver_routes, CACHE_TTL_DAYS, CACHE_TTL_SECONDS, IMAGE_BASE_MODELS, VIDEO_BASE_MODELS, AUDIO_BASE_MODELS, ACESTEP_AUTODOWNLOAD_PRESETS, CIVITAI_SORT_PRESETS, CIVITAI_PERIOD_PRESETS, CIVITAI_DOMAIN_PRESETS, CIVITAI_MODALITY_PRESETS, COMPANION_ARCH_PROFILES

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
    'MINIMAX_IMAGE': 'MiniMax-H3 Image',
    'ANIMA': 'Anima',
    'FLUX': 'Flux.1 D',
    'QWEN_IMAGE': 'Qwen-Image',
    'SDXL': 'SDXL 1.0',
    'PONY': 'Pony',
    'ILLUSTRIOUS': 'Illustrious',
}

_VIDEO_ARCH_KEY_TO_DISPLAY = {
    'MINIMAX_H3': 'MiniMax H3',
    'WAN': 'Wan 2.1',
    'LTXV': 'LTXV',
    'HUNYUAN_VIDEO': 'Hunyuan Video',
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


def _extract_running_prompt_graph() -> dict:
    try:
        from server import PromptServer
        ps = getattr(PromptServer, 'instance', None)
        pq = getattr(ps, 'prompt_queue', None) if ps is not None else None
        running = getattr(pq, 'currently_running', None) if pq is not None else None
        if isinstance(running, dict) and len(running) > 0:
            active_item = next(iter(running.values()))
            p_graph = active_item[2] if isinstance(active_item, (list, tuple)) and len(active_item) > 2 and isinstance(active_item[2], dict) else None
            if isinstance(p_graph, dict):
                return p_graph
    except Exception:
        pass
    return {}


def _is_scalar_widget_val(val) -> bool:
    return val is not None and not isinstance(val, (list, tuple, dict))


def _detect_live_ez03_image_selection(bus: dict = None) -> dict:
    """Inspects live ComfyUI PromptServer graph (or bus) to read EZ [03]'s active local image UNet, LoRAs, Turbo, and remote_hub_mode."""
    info = {
        'unet_name': '',
        'raw_unet_name': 'None',
        'has_unet_input': False,
        'clip_type': '',
        'remote_hub_mode': 'local_priority',
        'source': '',
        'has_lora_inputs': False,
        'style_loras': {},
        'style_strengths': {},
        'style_enables': {},
        'turbo_lora': None,
        'turbo_strength': None,
        'enable_turbo_lora': None,
    }
    p_graph = _extract_running_prompt_graph()
    if p_graph:
        for n_def in p_graph.values():
            if not isinstance(n_def, dict):
                continue
            ct = str(n_def.get('class_type', '') or '')
            if 'EZCinematrixImageModelAndLoraSplitter' in ct or '03_Cinematrix' in ct:
                n_in = n_def.get('inputs') if isinstance(n_def.get('inputs'), dict) else {}
                u_val = n_in.get('unet_name', '')
                c_val = n_in.get('clip_type', '')
                r_val = n_in.get('remote_hub_mode', 'local_priority')
                if 'unet_name' in n_in and _is_scalar_widget_val(u_val):
                    info['has_unet_input'] = True
                    info['raw_unet_name'] = str(u_val or 'None').strip() or 'None'
                if isinstance(u_val, str) and u_val.strip() and u_val.strip() != 'None':
                    info['unet_name'] = u_val.strip()
                if isinstance(c_val, str) and c_val.strip():
                    info['clip_type'] = c_val.strip()
                if isinstance(r_val, str) and r_val.strip():
                    info['remote_hub_mode'] = r_val.strip()
                for idx in range(1, 5):
                    lk = f'style_lora_{idx}'
                    sk = f'style_strength_{idx}'
                    ek = f'enable_style_lora_{idx}'
                    if lk in n_in and _is_scalar_widget_val(n_in.get(lk)):
                        info['style_loras'][idx] = str(n_in.get(lk) or 'None').strip() or 'None'
                        info['has_lora_inputs'] = True
                    if sk in n_in and _is_scalar_widget_val(n_in.get(sk)):
                        try:
                            info['style_strengths'][idx] = float(n_in.get(sk))
                        except Exception:
                            pass
                    if ek in n_in and _is_scalar_widget_val(n_in.get(ek)):
                        info['style_enables'][idx] = bool(n_in.get(ek))
                if 'turbo_acceleration_lora_LOCKED' in n_in and _is_scalar_widget_val(n_in.get('turbo_acceleration_lora_LOCKED')):
                    info['turbo_lora'] = str(n_in.get('turbo_acceleration_lora_LOCKED') or 'None').strip() or 'None'
                    info['has_lora_inputs'] = True
                if 'turbo_strength' in n_in and _is_scalar_widget_val(n_in.get('turbo_strength')):
                    try:
                        info['turbo_strength'] = float(n_in.get('turbo_strength'))
                    except Exception:
                        pass
                if 'enable_turbo_lora' in n_in and _is_scalar_widget_val(n_in.get('enable_turbo_lora')):
                    info['enable_turbo_lora'] = bool(n_in.get('enable_turbo_lora'))
                info['source'] = 'live_graph'
                break
    if (not info['unet_name']) and isinstance(bus, dict):
        b_unet = str(bus.get('active_image_unet') or '').strip()
        b_arch = str(bus.get('active_image_arch') or '').strip()
        if b_unet and b_unet != 'None':
            info['unet_name'] = b_unet
            info['clip_type'] = b_arch or info['clip_type']
            info['source'] = 'bus'
    return info


def _detect_live_ez05_video_selection(bus: dict = None) -> dict:
    """Inspects live ComfyUI PromptServer graph (or bus) to read EZ [05]'s active local video UNet, LoRAs, Turbo, and remote_hub_mode."""
    info = {
        'video_unet_fl2va': '',
        'raw_video_unet': 'None',
        'has_vunet_input': False,
        'clip_type': '',
        'remote_hub_mode': 'local_priority',
        'source': '',
        'has_lora_inputs': False,
        'video_loras': {},
        'video_strengths': {},
        'video_enables': {},
        'video_turbo_lora': None,
        'turbo_video_strength': None,
        'enable_video_turbo_lora': None,
    }
    p_graph = _extract_running_prompt_graph()
    if p_graph:
        for n_def in p_graph.values():
            if not isinstance(n_def, dict):
                continue
            ct = str(n_def.get('class_type', '') or '')
            if 'EZCinematrixVideoEngineAndLoraStack' in ct or 'EZCinematrixVideoLoRAStack' in ct or 'EZCinematrixDualVideoAudioLoraStack' in ct or '05_Cinematrix' in ct:
                n_in = n_def.get('inputs') if isinstance(n_def.get('inputs'), dict) else {}
                u_val = n_in.get('video_unet_fl2va', '')
                c_val = n_in.get('clip_type', '')
                r_val = n_in.get('remote_hub_mode', 'local_priority')
                if 'video_unet_fl2va' in n_in and _is_scalar_widget_val(u_val):
                    info['has_vunet_input'] = True
                    info['raw_video_unet'] = str(u_val or 'None').strip() or 'None'
                if isinstance(u_val, str) and u_val.strip() and u_val.strip() != 'None':
                    info['video_unet_fl2va'] = u_val.strip()
                if isinstance(c_val, str) and c_val.strip():
                    info['clip_type'] = c_val.strip()
                if isinstance(r_val, str) and r_val.strip():
                    info['remote_hub_mode'] = r_val.strip()
                for idx in range(1, 5):
                    lk = f'video_lora_{idx}'
                    sk = f'lora_{idx}_video_strength'
                    ek = f'enable_video_lora_{idx}'
                    if lk in n_in and _is_scalar_widget_val(n_in.get(lk)):
                        info['video_loras'][idx] = str(n_in.get(lk) or 'None').strip() or 'None'
                        info['has_lora_inputs'] = True
                    if sk in n_in and _is_scalar_widget_val(n_in.get(sk)):
                        try:
                            info['video_strengths'][idx] = float(n_in.get(sk))
                        except Exception:
                            pass
                    if ek in n_in and _is_scalar_widget_val(n_in.get(ek)):
                        info['video_enables'][idx] = bool(n_in.get(ek))
                if 'video_turbo_lora_LOCKED' in n_in and _is_scalar_widget_val(n_in.get('video_turbo_lora_LOCKED')):
                    info['video_turbo_lora'] = str(n_in.get('video_turbo_lora_LOCKED') or 'None').strip() or 'None'
                    info['has_lora_inputs'] = True
                if 'turbo_video_strength' in n_in and _is_scalar_widget_val(n_in.get('turbo_video_strength')):
                    try:
                        info['turbo_video_strength'] = float(n_in.get('turbo_video_strength'))
                    except Exception:
                        pass
                if 'enable_video_turbo_lora' in n_in and _is_scalar_widget_val(n_in.get('enable_video_turbo_lora')):
                    info['enable_video_turbo_lora'] = bool(n_in.get('enable_video_turbo_lora'))
                info['source'] = 'live_graph'
                break
    if (not info['video_unet_fl2va']) and isinstance(bus, dict):
        b_vunet = str(bus.get('active_video_unet') or bus.get('video_unet_fl2va') or '').strip()
        b_vclip = str(bus.get('video_clip_type') or '').strip()
        if b_vunet and b_vunet != 'None':
            info['video_unet_fl2va'] = b_vunet
            info['clip_type'] = b_vclip or info['clip_type']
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
    def execute_controller(controller_modality, civitai_domain, sort_by, time_period, image_architecture, image_unet_name, image_style_lora_1, image_style_strength_1, image_style_lora_2, image_style_strength_2, image_style_lora_3, image_style_strength_3, image_turbo_lora, image_turbo_strength, video_architecture, video_unet_fl2va, video_lora_1, video_lora_1_strength, video_lora_2, video_lora_2_strength, video_lora_3, video_lora_3_strength, video_turbo_lora, video_turbo_strength, image_style_lora_4='None', image_style_strength_4=0.4, enable_image_lora_1=True, enable_image_lora_2=True, enable_image_lora_3=True, enable_image_lora_4=True, enable_image_turbo_lora=True, video_lora_4='None', video_lora_4_strength=0.35, enable_video_lora_1=True, enable_video_lora_2=True, enable_video_lora_3=True, enable_video_lora_4=True, enable_video_turbo_lora=True, trigger_words='', active_recipe_name='None', auto_purge_30d_cache=True, cinematrix_bus=None, acestep_auto_download='None (Keep Current Local ACE-Step Models)'):
        bus = dict(cinematrix_bus) if isinstance(cinematrix_bus, dict) else {}
        live_03 = _detect_live_ez03_image_selection(bus)
        is_03_hub_override = str(live_03.get('remote_hub_mode') or 'local_priority').strip().lower().startswith('hub_override')
        live_03_unet = str(live_03.get('unet_name') or '').strip()
        live_03_clip = str(live_03.get('clip_type') or '').strip()
        if (not is_03_hub_override) and (live_03.get('source') == 'live_graph' or live_03_unet or live_03_clip or live_03.get('has_lora_inputs')):
            arch_03_key = _normalize_arch_key(f'{live_03_unet} {live_03_clip}', 'IMAGE') if (live_03_unet or live_03_clip) else _normalize_arch_key(str(image_architecture or 'KREA2'), 'IMAGE')
            arch_10_key = _normalize_arch_key(str(image_architecture or 'KREA2'), 'IMAGE')
            synced_arch_disp = _ARCH_KEY_TO_DISPLAY.get(arch_03_key, arch_03_key)
            if live_03.get('source') == 'live_graph':
                eff_03_unet = str(live_03.get('raw_unet_name') or 'None').strip() if live_03.get('has_unet_input') else (live_03_unet or 'None')
                if arch_03_key != arch_10_key or str(image_unet_name or 'None').strip() != eff_03_unet:
                    print(
                        f'[EZ-10-LIVE-SYNC] 🔄 Speglar aktiva val från [03] (local_priority): UNet="{eff_03_unet}" | Arkitektur="{synced_arch_disp}"'
                    )
                if live_03_unet or live_03_clip:
                    image_architecture = synced_arch_disp
                if live_03.get('has_unet_input'):
                    image_unet_name = eff_03_unet
                elif live_03_unet:
                    image_unet_name = live_03_unet
                s_loras_03 = live_03.get('style_loras') or {}
                s_strs_03 = live_03.get('style_strengths') or {}
                s_ens_03 = live_03.get('style_enables') or {}
                if 1 in s_loras_03:
                    image_style_lora_1 = s_loras_03[1]
                if 1 in s_strs_03:
                    image_style_strength_1 = s_strs_03[1]
                if 1 in s_ens_03:
                    enable_image_lora_1 = s_ens_03[1]
                if 2 in s_loras_03:
                    image_style_lora_2 = s_loras_03[2]
                if 2 in s_strs_03:
                    image_style_strength_2 = s_strs_03[2]
                if 2 in s_ens_03:
                    enable_image_lora_2 = s_ens_03[2]
                if 3 in s_loras_03:
                    image_style_lora_3 = s_loras_03[3]
                if 3 in s_strs_03:
                    image_style_strength_3 = s_strs_03[3]
                if 3 in s_ens_03:
                    enable_image_lora_3 = s_ens_03[3]
                if 4 in s_loras_03:
                    image_style_lora_4 = s_loras_03[4]
                if 4 in s_strs_03:
                    image_style_strength_4 = s_strs_03[4]
                if 4 in s_ens_03:
                    enable_image_lora_4 = s_ens_03[4]
                if live_03.get('turbo_lora') is not None:
                    image_turbo_lora = live_03['turbo_lora']
                if live_03.get('turbo_strength') is not None:
                    image_turbo_strength = live_03['turbo_strength']
                if live_03.get('enable_turbo_lora') is not None:
                    enable_image_turbo_lora = live_03['enable_turbo_lora']
                if str(active_recipe_name or 'None').strip() not in ('', 'None'):
                    active_recipe_name = 'None'
            elif arch_03_key != arch_10_key:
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

        live_05 = _detect_live_ez05_video_selection(bus)
        is_05_hub_override = str(live_05.get('remote_hub_mode') or 'local_priority').strip().lower().startswith('hub_override')
        live_05_vunet = str(live_05.get('video_unet_fl2va') or '').strip()
        live_05_clip = str(live_05.get('clip_type') or '').strip()
        if (not is_05_hub_override) and (live_05.get('source') == 'live_graph' or live_05_vunet or live_05_clip or live_05.get('has_lora_inputs')):
            arch_05_key = _normalize_arch_key(f'{live_05_vunet} {live_05_clip}', 'VIDEO') if (live_05_vunet or live_05_clip) else _normalize_arch_key(str(video_architecture or 'MiniMax H3'), 'VIDEO')
            arch_10_vkey = _normalize_arch_key(str(video_architecture or 'MiniMax H3'), 'VIDEO')
            synced_varch_disp = _VIDEO_ARCH_KEY_TO_DISPLAY.get(arch_05_key, 'MiniMax H3')
            if live_05.get('source') == 'live_graph':
                eff_05_vunet = str(live_05.get('raw_video_unet') or 'None').strip() if live_05.get('has_vunet_input') else (live_05_vunet or 'None')
                if arch_05_key != arch_10_vkey or str(video_unet_fl2va or 'None').strip() != eff_05_vunet:
                    print(
                        f'[EZ-10-LIVE-SYNC] 🔄 Speglar aktiva val från [05] (local_priority): Video-UNet="{eff_05_vunet}" | Arkitektur="{synced_varch_disp}"'
                    )
                if live_05_vunet or live_05_clip:
                    video_architecture = synced_varch_disp
                if live_05.get('has_vunet_input'):
                    video_unet_fl2va = eff_05_vunet
                elif live_05_vunet:
                    video_unet_fl2va = live_05_vunet
                v_loras_05 = live_05.get('video_loras') or {}
                v_strs_05 = live_05.get('video_strengths') or {}
                v_ens_05 = live_05.get('video_enables') or {}
                if 1 in v_loras_05:
                    video_lora_1 = v_loras_05[1]
                if 1 in v_strs_05:
                    video_lora_1_strength = v_strs_05[1]
                if 1 in v_ens_05:
                    enable_video_lora_1 = v_ens_05[1]
                if 2 in v_loras_05:
                    video_lora_2 = v_loras_05[2]
                if 2 in v_strs_05:
                    video_lora_2_strength = v_strs_05[2]
                if 2 in v_ens_05:
                    enable_video_lora_2 = v_ens_05[2]
                if 3 in v_loras_05:
                    video_lora_3 = v_loras_05[3]
                if 3 in v_strs_05:
                    video_lora_3_strength = v_strs_05[3]
                if 3 in v_ens_05:
                    enable_video_lora_3 = v_ens_05[3]
                if 4 in v_loras_05:
                    video_lora_4 = v_loras_05[4]
                if 4 in v_strs_05:
                    video_lora_4_strength = v_strs_05[4]
                if 4 in v_ens_05:
                    enable_video_lora_4 = v_ens_05[4]
                if live_05.get('video_turbo_lora') is not None:
                    video_turbo_lora = live_05['video_turbo_lora']
                if live_05.get('turbo_video_strength') is not None:
                    video_turbo_strength = live_05['turbo_video_strength']
                if live_05.get('enable_video_turbo_lora') is not None:
                    enable_video_turbo_lora = live_05['enable_video_turbo_lora']
                if str(active_recipe_name or 'None').strip() not in ('', 'None'):
                    active_recipe_name = 'None'
            elif arch_05_key != arch_10_vkey:
                video_architecture = synced_varch_disp
                if live_05_vunet:
                    video_unet_fl2va = live_05_vunet
                if str(active_recipe_name or 'None').strip() not in ('', 'None'):
                    active_recipe_name = 'None'

        (img_m_spec, img_l_spec, vid_m_spec, vid_l_spec, trig_out) = build_civitai_controller_specs(controller_modality=controller_modality, civitai_domain=civitai_domain, sort_by=sort_by, time_period=time_period, image_architecture=image_architecture, image_unet_name=image_unet_name, image_style_lora_1=image_style_lora_1, image_style_strength_1=image_style_strength_1, image_style_lora_2=image_style_lora_2, image_style_strength_2=image_style_strength_2, image_style_lora_3=image_style_lora_3, image_style_strength_3=image_style_strength_3, image_turbo_lora=image_turbo_lora, image_turbo_strength=image_turbo_strength, video_architecture=video_architecture, video_unet_fl2va=video_unet_fl2va, video_lora_1=video_lora_1, video_lora_1_strength=video_lora_1_strength, video_lora_2=video_lora_2, video_lora_2_strength=video_lora_2_strength, video_lora_3=video_lora_3, video_lora_3_strength=video_lora_3_strength, video_turbo_lora=video_turbo_lora, video_turbo_strength=video_turbo_strength, image_style_lora_4=image_style_lora_4, image_style_strength_4=image_style_strength_4, enable_image_lora_1=enable_image_lora_1, enable_image_lora_2=enable_image_lora_2, enable_image_lora_3=enable_image_lora_3, enable_image_lora_4=enable_image_lora_4, enable_image_turbo_lora=enable_image_turbo_lora, video_lora_4=video_lora_4, video_lora_4_strength=video_lora_4_strength, enable_video_lora_1=enable_video_lora_1, enable_video_lora_2=enable_video_lora_2, enable_video_lora_3=enable_video_lora_3, enable_video_lora_4=enable_video_lora_4, enable_video_turbo_lora=enable_video_turbo_lora, trigger_words=trigger_words, active_recipe_name=active_recipe_name, auto_purge_30d_cache=auto_purge_30d_cache, acestep_auto_download=acestep_auto_download)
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
