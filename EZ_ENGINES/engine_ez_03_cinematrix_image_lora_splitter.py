# -*- coding: utf-8 -*-

import json
import math
import os
import re
import gc
import torch
import folder_paths
import comfy.sd
import comfy.utils
import comfy.model_management
import comfy.model_sampling
import comfy.ops
_H4_BASE = ((1.0, 1.0, 1.0, -1.0), (1.0, 1.0, -1.0, 1.0), (1.0, -1.0, 1.0, 1.0), (-1.0, 1.0, 1.0, 1.0))
_CONVROT_HADAMARD_CACHE = {}
_IMAGE_CLIP_COND_CACHE = {}

def _get_convrot_hadamard_matrix(group_size: int, device, dtype=torch.float32):
    grp = int(group_size or 256)
    if grp < 4:
        return None
    key = (grp, str(device), str(dtype))
    if key in _CONVROT_HADAMARD_CACHE:
        return _CONVROT_HADAMARD_CACHE[key]
    h4 = torch.tensor(_H4_BASE, dtype=torch.float32, device=device)
    h = h4
    while h.shape[0] < grp:
        h = torch.kron(h, h4)
    if h.shape[0] != grp:
        return None
    h = (h / math.sqrt(float(grp))).to(dtype=dtype)
    _CONVROT_HADAMARD_CACHE[key] = h
    return h

def _is_anima_name(path_str: str) -> bool:
    p_low = str(path_str or '').replace('\\', '/').lower()
    if not p_low or 'animatediff' in p_low or 'inanime' in p_low:
        return False
    return bool(re.search(r'(?:^|[/\s_\-.])anima(?:[/\s_\-.]|$|v\d|\d)', p_low) or 'circlestone' in p_low)


def _is_minimax_image_name(path_str: str) -> bool:
    p_low = str(path_str or '').replace('\\', '/').lower()
    if not p_low:
        return False
    b_low = os.path.basename(p_low)
    has_mm_token = ('minimax' in p_low or 'hailuo' in p_low or bool(re.search(r'(?:^|[/\s_\-.])h3(?:[/\s_\-.]|$|\d)', p_low)))
    if not has_mm_token:
        return False
    has_img_marker = ('image' in p_low or bool(re.search(r'(?:^|[/\s_\-.])(?:img|t2i|i2i)(?:[/\s_\-.]|$)', p_low)))
    if not has_img_marker:
        return False
    non_img_unet_base_tokens = (
        'fl2va', 'ref2va', 'i2va', 't2va', 't2v', 'i2v', 's2v', 'video',
        '_vae', 'vae.', 'video_vae', 'audio_vae', 'image_vae',
        'text_encoder', 'qwen3vl', 'qwen3-vl', 'qwen3_vl', 'mmproj',
        'image_pe', 'image-pe', '_pe_', '-pe-',
    )
    if any((tok in b_low for tok in non_img_unet_base_tokens)):
        return False
    if any((vt in p_low for vt in ('fl2va', 'ref2va', 'i2va', 't2va', 'audio_vae', 'video_vae', 'image_vae'))):
        return False
    return True


def _is_non_unet_or_video_only_for_image(rel_name: str) -> bool:
    r_low = str(rel_name or '').replace('\\', '/').lower()
    b_low = os.path.basename(r_low)
    if b_low.endswith('.json') or any(tag in b_low for tag in ('_ez_fp8_e4m3fn_cache', '_ez_fp16_vae_cache', '_ez_hadamard_v2_fp8', '_ez_hadamard_v2_fp16_vae')):
        return True
    is_minimax_img_name = _is_minimax_image_name(r_low)
    try:
        from .engine_ez_05_cinematrix_video_lora_stack import _inspect_safetensors_header, _resolve_candidate_model_path
        full_p = _resolve_candidate_model_path(rel_name)
        if full_p and full_p.lower().endswith(('.safetensors', '.sft')):
            sig = _inspect_safetensors_header(full_p)
            if sig['role'] in ('lora', 'vae', 'text_encoder'):
                return True
            if sig['role'] == 'image_unet':
                return False
            if sig['role'] == 'video_unet':
                if is_minimax_img_name:
                    return False
                return True
    except Exception:
        pass
    if any((k in b_low for k in ('qwen3vl', 'qwen3-vl', 'qwen3_vl', 'qwen2.5-vl', 'qwen-vl', 'qwen_vl', 'qwen_3_06b', 'qwen3_06b', 'qwen_3_0.6b', 'qwen3.5_9b', 'qwen3_5_9b', 'huihui', 't5xxl', 'umt5', 'clip_l', 'clip_g', 'llava', 'mmproj', 'florence', 'text_encoder', '_vae', 'video_vae', 'audio_vae', 'image_vae'))):
        return True
    if b_low in ('ae.safetensors', 'ae.sft', 'qwen_image_vae.safetensors', 'wan_2.1_vae.safetensors', 'wan_2.2_vae.safetensors', 'sdxl_vae.safetensors'):
        return True
    if is_minimax_img_name:
        return False
    if _is_anima_name(r_low) and not any((nt in b_low for nt in ('_vae', 'vae.', 'text_encoder', 'clip_', 'lora'))):
        return False
    is_explicit_img_name = any((ik in b_low for ik in ('krea', 'flux', 'sdxl', 'qwen_image', 'qwen-image', 'moss_image', 'moss-image', 'mossimage')))
    if is_explicit_img_name and not any((vk in b_low for vk in ('t2v', 'i2v', 'fl2va', 'ref2va', 'video'))):
        return False
    video_dir_segs = {
        'video', 'videos', 'wan', 'wan2.1', 'wan2.2', 'wan21', 'wan22', 'ltx', 'ltxv', 'ltx2', 'ltx-2', 'ltx_2',
        'hunyuan_video', 'hunyuanvideo', 'hunyuan-video', 'minimax_video', 'skyreels', 'cogvideo', 'framepack',
        'mochi', 'animatediff', 'svd',
    }
    dir_parts = r_low.split('/')[:-1]
    if any((seg in video_dir_segs for seg in dir_parts)):
        return True
    video_name_tokens = (
        'minimax', 'fl2va', 'ref2va', 'i2va', 't2va', 'hailuo', 'wan2', 'wan_', 'wan-', 'wan14b',
        'ltxv', 'ltx2', 'ltx-2', 'ltx_2', 'ltx-video', 'ltx_video',
        'hunyuan_video', 'hunyuanvideo', 'hunyuan-video', 'skyreels', 'cogvideo', 'framepack',
        'mochi', 'vid_', 'animatediff', 'svd_xt', 'cosmos_video', 'cosmos-transfer', 'cosmos_predict', 'cosmos-predict',
    )
    if any((vk in b_low for vk in video_name_tokens)):
        return True
    if re.search(r'(?:^|[\s_\-.])(?:h3|wan|ltx|svd|t2v|i2v|s2v|flf2v|ti2v)(?:[\s_\-.]|$|\d)', b_low):
        return True
    return False


def _is_flux_dedistilled_unet(unet_name: str, unet_path: str = '') -> bool:
    """Returns True when a Flux UNet/checkpoint is explicitly dedistilled / Chroma / CFG-enabled (requires real CFG 3.0-4.0, never Schnell/baked-turbo CFG 1.0)."""
    joined = f"{os.path.basename(str(unet_name or '').replace(chr(92), '/'))} {os.path.basename(str(unet_path or '').replace(chr(92), '/'))}".lower()
    return any((tk in joined for tk in ('dedistill', 'de-distill', 'de_distill', 'undistill', 'chroma', 'cfg-flux', 'cfg_flux')))


def _inspect_image_unet_file_baked_turbo(file_path: str) -> dict:
    """
    Zero-weight-load safetensors header inspector for image UNets/checkpoints:
      1. Explicit `__metadata__` baked-turbo / distillation markers (ignoring 'dedistill'/'undistill').
      2. Structural Flux Schnell check (Flux double_blocks present WITHOUT guidance_in embedding, excluding Dedistilled Flux / Chroma).
    Never guesses from arbitrary filenames.
    """
    res = {'detected': False, 'verified': False, 'source': 'none', 'reason': ''}
    p = str(file_path or '').strip()
    if not p or not os.path.isfile(p) or not p.lower().endswith(('.safetensors', '.sft')):
        return res
    is_dedistilled_name = _is_flux_dedistilled_unet(p, p)
    try:
        import struct as _st
        st_info = os.stat(p)
        if st_info.st_size < 16:
            return res
        with open(p, 'rb') as fh:
            h_len = _st.unpack('<Q', fh.read(8))[0]
            if h_len <= 0 or h_len > 64 * 1024 * 1024:
                return res
            hdr = json.loads(fh.read(h_len).decode('utf-8', errors='ignore'))
        if not isinstance(hdr, dict):
            return res
        meta = hdr.get('__metadata__')
        if isinstance(meta, dict) and meta:
            for ek in ('ez_baked_turbo', 'baked_turbo', 'is_distilled', 'distilled', 'cfg_distilled', 'is_turbo'):
                ev = meta.get(ek)
                if (isinstance(ev, bool) and ev) or (isinstance(ev, str) and ev.strip().lower() in ('1', 'true', 'yes', 'on')):
                    if is_dedistilled_name and ek not in ('ez_baked_turbo', 'baked_turbo'):
                        continue
                    return {'detected': True, 'verified': True, 'source': 'safetensors_metadata', 'reason': f'metadata:{ek}'}
            meta_tokens = ('baked_turbo', 'cfgdistill', 'dmd2', 'lightning', 'hyper8', 'schnell', 'distill', '4step', '8step', 'turbo')
            for pk in ('ez_merge_sources', 'ez_merged_loras', 'modelspec.title', 'modelspec.description', 'ss_base_model_version', 'recipe', 'comment'):
                pv = str(meta.get(pk, '') or '').lower()
                if not pv:
                    continue
                if any((dk in pv for dk in ('dedistill', 'de-distill', 'de_distill', 'undistill', 'chroma'))):
                    is_dedistilled_name = True
                pv_clean = re.sub(r'(?:de[-_]?|un)distill\w*', '', pv)
                if pv_clean and any((tk in pv_clean for tk in meta_tokens)):
                    return {'detected': True, 'verified': True, 'source': 'safetensors_metadata', 'reason': f'metadata:{pk}'}
        # Structural Flux Schnell check: Flux double_blocks without guidance_in and without Krea2/Qwen keys
        # Note: Dedistilled Flux and Chroma also omit guidance_in because they use real CFG instead of FluxGuidance!
        has_flux_double = any('double_blocks.0.' in str(k) for k in hdr.keys())
        has_guidance_in = any('guidance_in.' in str(k) for k in hdr.keys())
        has_img_in_flux = any(str(k).endswith('img_in.weight') for k in hdr.keys())
        if (not is_dedistilled_name) and has_flux_double and has_img_in_flux and (not has_guidance_in):
            img_in_k = next((k for k in hdr.keys() if str(k).endswith('img_in.weight')), None)
            t_in = hdr.get(img_in_k) if img_in_k else None
            sh = t_in.get('shape') if isinstance(t_in, dict) else None
            if isinstance(sh, (list, tuple)) and len(sh) >= 2 and int(sh[1]) == 64:
                return {'detected': True, 'verified': True, 'source': 'safetensors_flux_schnell_struct', 'reason': 'FLUX.1 Schnell (no guidance_in)'}
    except Exception:
        return res
    return res


def _is_baked_krea2_turbo_unet(unet_name: str, unet_path: str = '') -> bool:
    p_use = str(unet_path or '').strip()
    if (not p_use) and unet_name and str(unet_name) != 'None':
        try:
            p_use = str(
                folder_paths.get_full_path('diffusion_models', unet_name)
                or folder_paths.get_full_path('unet', unet_name)
                or folder_paths.get_full_path('checkpoints', unet_name)
                or ''
            )
        except Exception:
            p_use = ''
    if p_use:
        probe = _inspect_image_unet_file_baked_turbo(p_use)
        return bool(probe.get('verified', False))
    return False


_LORA_ROLE_HEADER_CACHE = {}
_LORA_TRIGGER_DETAIL_CACHE = {}
_GENERIC_TAG_STOPWORDS = {
    '1girl', '1boy', 'solo', 'woman', 'man', 'girl', 'boy', 'female', 'male',
    'portrait', 'upper body', 'lower body', 'full body', 'cowboy shot',
    'looking at viewer', 'realistic', 'photorealistic', 'photo', 'photograph',
    'masterpiece', 'best quality', 'highres', 'absurdres', 'newest', 'anime',
    'white background', 'simple background', 'standing', 'sitting', 'smile',
    'long hair', 'short hair', 'blush', 'open mouth', 'closed eyes', 'outdoors',
    'indoors', 'day', 'night', 'breasts', 'large breasts', 'medium breasts',
    'small breasts', 'nude', 'nsfw', 'sfw', 'cleavage', 'dress', 'shirt',
    'score_9', 'score_8_up', 'score_7_up', 'score_6_up', 'source_anime',
}


def parse_lora_trigger_config(raw_config) -> dict:
    """Parse per-slot LoRA trigger toggle config JSON/dict into {slot_key: {'enabled': bool, 'trigger': str}}."""
    parsed = {}
    if isinstance(raw_config, dict):
        src = raw_config
    elif isinstance(raw_config, str):
        txt = raw_config.strip()
        if not txt or txt == '{}':
            return {}
        try:
            src = json.loads(txt)
        except Exception:
            return {}
    else:
        return {}
    if not isinstance(src, dict):
        return {}
    for k, v in src.items():
        sk = str(k or '').strip().lower()
        if not sk:
            continue
        if isinstance(v, bool):
            parsed[sk] = {'enabled': v, 'trigger': ''}
        elif isinstance(v, dict):
            en = bool(v.get('enabled', True))
            tr = str(v.get('custom') or v.get('trigger') or '').strip(' ,;')
            parsed[sk] = {'enabled': en, 'trigger': tr}
        elif isinstance(v, str):
            parsed[sk] = {'enabled': True, 'trigger': v.strip(' ,;')}
    return parsed


def _split_trigger_phrases(raw_val) -> list:
    """Normalize string or list of trigger phrases into a deduplicated list."""
    out = []
    seen = set()
    items = []
    if isinstance(raw_val, (list, tuple)):
        for it in raw_val:
            if isinstance(it, str):
                items.append(it)
    elif isinstance(raw_val, str):
        # Keep comma-separated trigger groups intact if short, or split cleanly on newlines/semicolons/commas
        txt = raw_val.strip()
        if txt:
            if txt.startswith('[') and txt.endswith(']'):
                try:
                    j_arr = json.loads(txt)
                    if isinstance(j_arr, list):
                        items.extend([str(x) for x in j_arr if str(x or '').strip()])
                except Exception:
                    items.append(txt)
            else:
                for chunk in txt.replace('\r', '\n').replace(';', '\n').split('\n'):
                    for part in chunk.split(','):
                        p_s = part.strip(' ,;')
                        if p_s:
                            items.append(p_s)
    for cand in items:
        c_s = str(cand or '').strip(' ,;')
        if not c_s or len(c_s) > 120:
            continue
        c_low = c_s.lower()
        if c_low in ('none', 'null', 'n/a', 'na', '[]', '{}'):
            continue
        if c_low not in seen:
            seen.add(c_low)
            out.append(c_s)
    return out


def _read_sidecar_lora_triggers(resolved_path: str) -> tuple:
    """Read Civitai / sidecar trigger words (.civitai.info, .json, .metadata.json, .txt) next to a LoRA file."""
    if not resolved_path or not os.path.isfile(resolved_path):
        return ([], '', '')
    stem, _ext = os.path.splitext(resolved_path)
    json_cands = [
        stem + '.civitai.info',
        resolved_path + '.civitai.info',
        stem + '.json',
        stem + '.metadata.json',
        resolved_path + '.metadata.json',
        stem + '.cm-info.json',
    ]
    for jp in json_cands:
        if not os.path.isfile(jp):
            continue
        try:
            with open(jp, 'r', encoding='utf-8', errors='ignore') as fh:
                data = json.load(fh)
            if not isinstance(data, dict):
                continue
            civitai_sub = data.get('civitai') if isinstance(data.get('civitai'), dict) else {}
            arch_hint = str(
                data.get('baseModel')
                or civitai_sub.get('baseModel')
                or data.get('base_model')
                or ''
            ).strip()
            for raw_cand in (
                data.get('trainedWords'),
                civitai_sub.get('trainedWords'),
                data.get('trigger_words'),
                data.get('triggerWords'),
                data.get('trigger_word'),
                data.get('activation text'),
                data.get('activation_text'),
            ):
                trigs = _split_trigger_phrases(raw_cand)
                if trigs:
                    return (trigs, 'civitai_sidecar', arch_hint)
        except Exception:
            continue
    txt_cand = stem + '.txt'
    if os.path.isfile(txt_cand):
        try:
            if os.path.getsize(txt_cand) <= 8192:
                with open(txt_cand, 'r', encoding='utf-8', errors='ignore') as fh:
                    trigs = _split_trigger_phrases(fh.read())
                if trigs:
                    return (trigs[:8], 'sidecar_txt', '')
        except Exception:
            pass
    return ([], '', '')


def read_lora_trigger_words_detailed(lora_name: str, lora_path: str = '') -> dict:
    """
    Zero-weight-load forensic trigger word reader for ComfyUI LoRA loaders ([03] Image & [05] Video).
    Inspects sidecar .civitai.info/.json/.txt, SafeTensors __metadata__, Kohya ss_tag_frequency,
    and ss_dataset_dirs, cached by (path, mtime, size).
    """
    raw_name = str(lora_name or '').strip()
    if not raw_name or raw_name == 'None':
        return {
            'lora_name': raw_name or 'None',
            'found': False,
            'primary_trigger': '',
            'triggers': [],
            'source': 'none',
            'trigger_free': False,
            'lora_role': 'none',
            'arch_family': '',
        }
    resolved_p = str(lora_path or '').strip()
    if not resolved_p and hasattr(folder_paths, 'get_full_path'):
        try:
            resolved_p = str(folder_paths.get_full_path('loras', raw_name) or '')
        except Exception:
            resolved_p = ''

    ckey = None
    if resolved_p and os.path.isfile(resolved_p):
        try:
            st_i = os.stat(resolved_p)
            stem_p = os.path.splitext(resolved_p)[0]
            sc_mtime = 0
            for sc_ext in ('.civitai.info', '.json', '.metadata.json', '.txt'):
                sc_f = stem_p + sc_ext
                if os.path.isfile(sc_f):
                    sc_mtime = max(sc_mtime, int(os.stat(sc_f).st_mtime_ns))
            ckey = (resolved_p, int(st_i.st_mtime_ns), int(st_i.st_size), sc_mtime)
            if ckey in _LORA_TRIGGER_DETAIL_CACHE:
                cached = dict(_LORA_TRIGGER_DETAIL_CACHE[ckey])
                cached['lora_name'] = raw_name
                return cached
        except Exception:
            ckey = None

    meta = {}
    if resolved_p and os.path.isfile(resolved_p) and resolved_p.lower().endswith(('.safetensors', '.sft')):
        try:
            import struct as _st
            st_i = os.stat(resolved_p)
            hkey = (resolved_p, int(st_i.st_mtime_ns), int(st_i.st_size))
            if hkey in _LORA_ROLE_HEADER_CACHE:
                meta = _LORA_ROLE_HEADER_CACHE[hkey]
            elif st_i.st_size >= 16:
                with open(resolved_p, 'rb') as fh:
                    h_len = _st.unpack('<Q', fh.read(8))[0]
                    if 0 < h_len <= 32_000_000 and (8 + h_len <= st_i.st_size):
                        h_obj = json.loads(fh.read(h_len).decode('utf-8', errors='ignore'))
                        if isinstance(h_obj, dict) and isinstance(h_obj.get('__metadata__'), dict):
                            meta = dict(h_obj['__metadata__'])
                _LORA_ROLE_HEADER_CACHE[hkey] = meta
        except Exception:
            meta = {}

    sidecar_trigs, sidecar_src, sidecar_arch = _read_sidecar_lora_triggers(resolved_p)
    ez_role = str(meta.get('ez_lora_role') or meta.get('modelspec.usage_hint') or '').strip().lower()
    arch_fam = str(
        meta.get('ez_arch_family')
        or meta.get('modelspec.architecture')
        or meta.get('ss_base_model_version')
        or sidecar_arch
        or ''
    ).strip().lower()
    trig_free_meta = str(meta.get('ez_trigger_free_always_on') or '').strip().lower() in ('true', '1', 'yes')

    triggers = []
    source = 'none'
    if trig_free_meta:
        source = 'trigger_free'
    else:
        # 1. Explicit metadata keys
        for mk in (
            'ez_trigger_word',
            'modelspec.trigger_phrase',
            'trigger_word',
            'trigger_words',
            'activation_text',
            'ss_trigger_word',
            'trainedWords',
            'civitai_trained_words',
        ):
            if meta.get(mk):
                meta_trigs = _split_trigger_phrases(meta.get(mk))
                if meta_trigs:
                    triggers.extend(meta_trigs)
                    source = 'safetensors_meta'
                    break
        # 2. Sidecar .civitai.info / .json / .txt
        if sidecar_trigs:
            if not triggers:
                source = sidecar_src
            for st_t in sidecar_trigs:
                if all(st_t.lower() != ex.lower() for ex in triggers):
                    triggers.append(st_t)
        # 3. Kohya ss_tag_frequency top tags
        if 'ss_tag_frequency' in meta:
            try:
                tf_obj = json.loads(meta['ss_tag_frequency']) if isinstance(meta['ss_tag_frequency'], str) else meta['ss_tag_frequency']
                tag_totals = {}
                max_dir_imgs = 0
                if isinstance(tf_obj, dict):
                    for sub_d in tf_obj.values():
                        if isinstance(sub_d, dict):
                            dir_max = max([int(v) for v in sub_d.values() if isinstance(v, (int, float))] or [0])
                            max_dir_imgs += dir_max
                            for tk_k, tk_v in sub_d.items():
                                k_clean = str(tk_k or '').strip()
                                if k_clean and isinstance(tk_v, (int, float)):
                                    tag_totals[k_clean] = tag_totals.get(k_clean, 0) + int(tk_v)
                if tag_totals:
                    ranked = sorted(tag_totals.items(), key=lambda kv: (-kv[1], len(kv[0])))
                    min_cnt = max(2, int(0.45 * max_dir_imgs)) if max_dir_imgs >= 4 else 1
                    for cand_t, cnt_t in ranked[:12]:
                        c_low = cand_t.lower().strip()
                        if cnt_t >= min_cnt and c_low not in _GENERIC_TAG_STOPWORDS and len(c_low) <= 48:
                            if all(c_low != ex.lower() for ex in triggers):
                                triggers.append(cand_t)
                                if source == 'none':
                                    source = 'ss_tag_frequency'
                            if len(triggers) >= 8:
                                break
            except Exception:
                pass
        # 4. Fallback: Kohya ss_dataset_dirs folder name (e.g. "10_sks_aria")
        if (not triggers) and ('ss_dataset_dirs' in meta):
            try:
                dd_obj = json.loads(meta['ss_dataset_dirs']) if isinstance(meta['ss_dataset_dirs'], str) else meta['ss_dataset_dirs']
                if isinstance(dd_obj, dict):
                    import re as _re_dd
                    for d_key in dd_obj.keys():
                        d_clean = _re_dd.sub(r'^\d+[_\-\s]+', '', str(d_key or '').strip()).strip()
                        if d_clean and d_clean.lower() not in _GENERIC_TAG_STOPWORDS and d_clean.lower() not in ('img', 'images', 'train', 'dataset', 'data', 'reg'):
                            triggers.append(d_clean)
                            source = 'dataset_dir'
                            break
            except Exception:
                pass

    primary = triggers[0] if triggers else ''
    result = {
        'lora_name': raw_name,
        'found': bool(primary),
        'primary_trigger': primary,
        'triggers': triggers[:8],
        'source': source,
        'trigger_free': bool(trig_free_meta),
        'lora_role': ez_role or 'general',
        'arch_family': arch_fam,
    }
    if ckey is not None:
        if len(_LORA_TRIGGER_DETAIL_CACHE) > 512:
            _LORA_TRIGGER_DETAIL_CACHE.clear()
        _LORA_TRIGGER_DETAIL_CACHE[ckey] = dict(result)
    return result


def inspect_image_lora_role_and_trigger(lora_name: str, lora_path: str = '') -> dict:
    raw_name = str(lora_name or '').strip()
    if not raw_name or raw_name == 'None':
        return {'is_character_lora': False, 'trigger_word': '', 'triggers': [], 'trigger_source': 'none', 'lora_role': 'none', 'arch_family': ''}
    norm_rel = raw_name.replace('\\', '/').lower()
    base_low = os.path.basename(norm_rel)
    anatomy_name_tokens = (
        'anatomy', 'anat_', '_anat', '_vag', 'vag_', 'vulva', 'labia', 'vagina', 'genital',
        'penis', 'glute', 'posterior', 'buttock', 'breast', 'boob', 'nipple', 'areola', 'underboob',
    )
    is_anatomy_by_name = any((tok in base_low for tok in anatomy_name_tokens))
    non_char_style_tokens = (
        'realism', 'realistic', 'photoreal', 'photoslider', 'photo_slider', 'skin_detail',
        'skindetail', 'skin-detail', 'pores', 'raw_photo', '35mm', 'dslr', 'amateur_photo',
        'detailer', 'ultra_real', 'ultrareal', 'real_3d', 'real3d', 'goodgirl', 'snofs',
        '2d_anime', 'anime_screencap', 'screencap', 'cartoon', 'manga', 'cel_shad', 'cel-shad',
        'celshad', 'lineart', 'ghibli', 'flat_color', 'flatline', 'bring_back_flat',
        'turbo', 'dmd2', 'lightning', 'hyper', 'schnell', 'slider', 'lighting', 'background',
        'mystic_skin', 'jiggle', 'style_lora', '_style',
    ) + anatomy_name_tokens
    is_explicit_non_char = any((tok in base_low for tok in non_char_style_tokens))
    char_name_tokens = (
        'char_', '_char', '-char', 'character', 'karaktar', 'karaktär',
        'person_', '_person', 'identity', 'portrait_id',
        'characters/', 'char/', 'people/', 'celebrity/',
    )
    is_char_by_name = (not is_explicit_non_char) and any((tok in norm_rel for tok in char_name_tokens))
    resolved_p = str(lora_path or '').strip()
    if not resolved_p:
        try:
            resolved_p = folder_paths.get_full_path('loras', raw_name) or ''
        except Exception:
            resolved_p = ''
    meta = {}
    if resolved_p and os.path.isfile(resolved_p) and resolved_p.lower().endswith(('.safetensors', '.sft')):
        try:
            import struct as _struct
            st_size = os.path.getsize(resolved_p)
            if st_size >= 16:
                with open(resolved_p, 'rb') as fh:
                    hdr_len = _struct.unpack('<Q', fh.read(8))[0]
                    if 0 < hdr_len <= 32_000_000 and (8 + hdr_len <= st_size):
                        hdr_obj = json.loads(fh.read(hdr_len).decode('utf-8', errors='ignore'))
                        if isinstance(hdr_obj, dict) and isinstance(hdr_obj.get('__metadata__'), dict):
                            meta = hdr_obj['__metadata__']
        except Exception:
            meta = {}
    ez_role = str(meta.get('ez_lora_role') or meta.get('modelspec.usage_hint') or meta.get('lora_role') or '').strip().lower()
    arch_fam = str(meta.get('ez_arch_family') or meta.get('modelspec.architecture') or meta.get('ss_base_model_version') or '').strip().lower()
    trig_free_meta = str(meta.get('ez_trigger_free_always_on') or '').strip().lower() in ('true', '1', 'yes')
    trig = ''
    trigger_source = 'none'
    triggers_list = []
    if trig_free_meta:
        trigger_source = 'trigger_free'
    else:
        for mk in (
            'ez_trigger_word', 'modelspec.trigger_phrase', 'trigger_word',
            'trigger_words', 'ss_trigger_word', 'activation_text',
        ):
            raw_mv = meta.get(mk)
            if raw_mv:
                parts_m = _split_trigger_phrases(raw_mv)
                if parts_m:
                    triggers_list.extend(parts_m)
                    if not trig:
                        trig = parts_m[0]
                        trigger_source = 'safetensors_meta'
        if not trig and resolved_p:
            sc_trigs, sc_src, sc_arch = _read_sidecar_lora_triggers(resolved_p)
            if sc_arch and not arch_fam:
                arch_fam = sc_arch.lower()
            if sc_trigs:
                triggers_list.extend(sc_trigs)
                trig = sc_trigs[0]
                trigger_source = sc_src
        if not trig and meta.get('ss_tag_frequency'):
            try:
                tf_obj = json.loads(meta['ss_tag_frequency']) if isinstance(meta['ss_tag_frequency'], str) else meta['ss_tag_frequency']
                if isinstance(tf_obj, dict):
                    counts = {}
                    for _ds, tags in tf_obj.items():
                        if isinstance(tags, dict):
                            for tk, cnt in tags.items():
                                t_clean = str(tk or '').strip().lower()
                                if t_clean and t_clean not in _GENERIC_TAG_STOPWORDS and len(t_clean) >= 2:
                                    counts[t_clean] = counts.get(t_clean, 0) + int(cnt or 0)
                    if counts:
                        sorted_tags = [k for k, _v in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))]
                        if sorted_tags:
                            trig = sorted_tags[0]
                            trigger_source = 'ss_tag_frequency'
                            triggers_list.extend(sorted_tags[:6])
            except Exception:
                pass
        if not trig and meta.get('ss_dataset_dirs'):
            try:
                import re as _re
                ds_obj = json.loads(meta['ss_dataset_dirs']) if isinstance(meta['ss_dataset_dirs'], str) else meta['ss_dataset_dirs']
                if isinstance(ds_obj, dict):
                    for d_key in ds_obj.keys():
                        d_clean = _re.sub(r'^\d+_', '', str(d_key or '').strip()).strip()
                        if d_clean and d_clean.lower() not in _GENERIC_TAG_STOPWORDS and len(d_clean) >= 2:
                            trig = d_clean
                            trigger_source = 'dataset_dir'
                            triggers_list.append(d_clean)
                            break
            except Exception:
                pass
    dedup_trigs = []
    seen_t = set()
    for t_item in triggers_list:
        tl = str(t_item or '').strip().lower()
        if tl and tl not in seen_t:
            seen_t.add(tl)
            dedup_trigs.append(str(t_item).strip())
    non_char_roles = ('style', 'motion', 'action', 'concept', 'slider', 'turbo', 'anatomy')
    has_foundry_char_trig = (bool(trig and trigger_source == 'safetensors_meta') or trig_free_meta) and (ez_role not in non_char_roles) and (not is_anatomy_by_name)
    is_char = bool(
        (not is_anatomy_by_name)
        and (
            ez_role in ('character', 'person', 'identity', 'karaktar')
            or has_foundry_char_trig
            or (is_char_by_name and ez_role not in non_char_roles)
        )
    )
    resolved_role = 'character' if is_char else ('anatomy' if (ez_role == 'anatomy' or is_anatomy_by_name) else (ez_role or ('style_or_slider' if is_explicit_non_char else 'general')))
    return {
        'is_character_lora': is_char,
        'trigger_word': trig,
        'triggers': dedup_trigs[:8],
        'trigger_source': trigger_source,
        'trigger_free_always_on': trig_free_meta,
        'lora_role': resolved_role,
        'arch_family': arch_fam,
    }


def _classify_image_unet_architecture(unet_name: str, clip_type_str: str = 'krea2', unet_path: str = '') -> tuple:
    u_path_low = str(unet_name or '').replace('\\', '/').lower()
    u_low = os.path.basename(u_path_low)
    ct_low = str(clip_type_str or 'krea2').strip().lower()
    pony_tokens = ('pony', 'pdxl', 'autismmix', 'cyberrealistic_pony', 'cyberrealisticpony', 'ponyxl', 'pony_v6', 'pony-v6', 'prefect_pony', 'everclear_pony')
    ilxl_tokens = ('illustrious', 'ilxl', 'il-noob', 'il_noob', 'noobai', 'noob', 'wainsfw', 'wai-nsfw', 'wai_nsfw', 'wai-illustrious', 'wai_illustrious', 'wai-ani', 'inanime', 'arblend', 'hassaku', 'novaanime', 'nova_anime', 'miaomiao', 'amanatsu', 'cyberillustrious', 'prefect', 'obsessed', 'oneobsession')
    sdxl_tokens = ('sdxl', 'juggernaut', 'realvis', 'lustify', 'bigasp', 'dreamshaperxl', 'albedobase', 'zavychromaxl', 'copaxtimeless', 'epicrealismxl')
    if u_low and u_low != 'none':
        try:
            from .engine_ez_05_cinematrix_video_lora_stack import _inspect_safetensors_header, _resolve_candidate_model_path
            full_p = (
                unet_path
                or (folder_paths.get_full_path('diffusion_models', unet_name) if hasattr(folder_paths, 'get_full_path') else None)
                or (folder_paths.get_full_path('unet', unet_name) if hasattr(folder_paths, 'get_full_path') else None)
                or (folder_paths.get_full_path('checkpoints', unet_name) if hasattr(folder_paths, 'get_full_path') else None)
                or _resolve_candidate_model_path(unet_name)
            )
            if full_p and os.path.exists(full_p):
                hdr = _inspect_safetensors_header(full_p)
                hdr_arch = str(hdr.get('arch', '') or '').lower()
                if hdr_arch == 'illustrious':
                    return (False, True, False, True)
                if hdr_arch == 'pony':
                    return (True, False, False, True)
                if hdr_arch == 'sdxl':
                    if any((ik in u_low for ik in ilxl_tokens)):
                        return (False, True, False, True)
                    if any((pk in u_low for pk in pony_tokens)):
                        return (True, False, False, True)
                    return (False, False, True, True)
                if hdr_arch in ('anima', 'moss_image', 'minimax_image', 'qwen_image'):
                    return (False, False, False, False)
        except Exception:
            pass
    is_explicit_dit_base = any((dk in u_low for dk in ('krea', 'flux', 'qwen', 'chroma', 'schnell', 'moss', 'minimax'))) or _is_anima_name(u_low)
    base_is_pony = (not is_explicit_dit_base) and any((pk in u_low for pk in pony_tokens))
    base_is_ilxl = (not is_explicit_dit_base) and (not base_is_pony) and any((ik in u_low for ik in ilxl_tokens))
    base_is_sdxl = (not is_explicit_dit_base) and (not base_is_pony) and (not base_is_ilxl) and any((sk in u_low for sk in sdxl_tokens))
    if base_is_pony or base_is_ilxl or base_is_sdxl:
        return (base_is_pony, base_is_ilxl, base_is_sdxl, True)
    is_explicit_dit = is_explicit_dit_base or _is_anima_name(u_path_low) or (ct_low == 'anima')
    is_pony = (not is_explicit_dit) and (ct_low == 'pony' or any((pk in u_path_low for pk in pony_tokens)))
    is_illustrious = (not is_explicit_dit) and (not is_pony) and (ct_low == 'illustrious' or any((ik in u_path_low for ik in ilxl_tokens)))
    is_sdxl_base = (not is_explicit_dit) and (not is_pony and not is_illustrious) and (ct_low in ('sdxl', 'stable_diffusion') or any((sk in u_path_low for sk in sdxl_tokens)))
    is_sdxl_any = bool(is_pony or is_illustrious or is_sdxl_base)
    return (is_pony, is_illustrious, is_sdxl_base, is_sdxl_any)


def _resolve_canonical_image_arch_tag(unet_name: str, clip_type_str: str = 'krea2', unet_path: str = '') -> str:
    u_path_low = str(unet_name or '').replace('\\', '/').lower()
    u_low = os.path.basename(u_path_low)
    ct_low = str(clip_type_str or 'krea2').strip().lower()
    if u_low and u_low != 'none':
        try:
            from .engine_ez_05_cinematrix_video_lora_stack import _inspect_safetensors_header, _resolve_candidate_model_path
            full_p = (
                unet_path
                or (folder_paths.get_full_path('diffusion_models', unet_name) if hasattr(folder_paths, 'get_full_path') else None)
                or (folder_paths.get_full_path('unet', unet_name) if hasattr(folder_paths, 'get_full_path') else None)
                or (folder_paths.get_full_path('checkpoints', unet_name) if hasattr(folder_paths, 'get_full_path') else None)
                or _resolve_candidate_model_path(unet_name)
            )
            if full_p and os.path.exists(full_p):
                hdr = _inspect_safetensors_header(full_p)
                hdr_arch = str(hdr.get('arch', '') or '').lower()
                if hdr_arch in ('illustrious', 'pony', 'sdxl'):
                    return hdr_arch
                if hdr_arch == 'anima':
                    return 'anima'
                if hdr_arch == 'moss_image' or 'moss' in hdr_arch:
                    return 'moss_image'
                if hdr_arch in ('minimax_image', 'minimax_h3_image'):
                    return 'minimax_image'
                if hdr_arch == 'qwen_image':
                    return 'qwen_image'
                if hdr_arch in ('flux', 'chroma') and not any((kk in u_path_low for kk in ('krea', 'musebystableyogi', 'snofssexnudes'))):
                    return 'flux'
        except Exception:
            pass
    is_krea_base = any((kk in u_low for kk in ('krea', 'musebystableyogi', 'snofssexnudes')))
    is_anima_base = (not is_krea_base) and _is_anima_name(u_low)
    is_moss_base = (not is_krea_base) and (not is_anima_base) and any((mk in u_low for mk in ('moss_image', 'moss-image', 'mossimage', 'moss_sft', 'moss-sft', 'moss_base', 'moss-base', 'moss_5b', 'moss-5b')))
    is_minimax_img_base = (not is_krea_base) and (not is_anima_base) and (not is_moss_base) and _is_minimax_image_name(u_low)
    is_qwen_base = (not is_krea_base) and (not is_anima_base) and (not is_moss_base) and (not is_minimax_img_base) and any((qk in u_low for qk in ('qwen_image', 'qwen-image', 'qwenimage')))
    is_flux_base = (not is_krea_base) and (not is_anima_base) and (not is_moss_base) and (not is_minimax_img_base) and (not is_qwen_base) and any((fk in u_low for fk in ('flux1', 'flux.1', 'flux-dev', 'flux_dev', 'flux-schnell', 'flux_schnell', 'schnell', 'chroma', 'shuttle', 'pixelwave_flux', 'acorn_is_spinning', 'flux')))
    if is_krea_base:
        return 'krea2'
    if is_anima_base:
        return 'anima'
    if is_moss_base:
        return 'moss_image'
    if is_minimax_img_base:
        return 'minimax_image'
    if is_qwen_base:
        return 'qwen_image'
    if is_flux_base:
        return 'flux'
    (is_pony, is_illustrious, is_sdxl_base, is_sdxl_any) = _classify_image_unet_architecture(unet_name, clip_type_str, unet_path=unet_path)
    if is_illustrious:
        return 'illustrious'
    if is_pony:
        return 'pony'
    if is_sdxl_base or is_sdxl_any:
        return 'sdxl'
    is_krea_name = any((kk in u_path_low for kk in ('krea', 'musebystableyogi', 'snofssexnudes')))
    is_anima_name = (not is_krea_name) and _is_anima_name(u_path_low)
    is_moss_name = (not is_krea_name) and (not is_anima_name) and (
        u_path_low.startswith('moss/')
        or any((mk in u_path_low for mk in ('moss_image', 'moss-image', 'mossimage', 'moss_sft', 'moss-sft', 'moss_base', 'moss-base', '/moss/', 'moss_5b', 'moss-5b')))
    )
    is_minimax_img_name = (not is_krea_name) and (not is_anima_name) and (not is_moss_name) and (
        _is_minimax_image_name(u_path_low)
        or any((mk in u_path_low for mk in ('minimax_image', 'minimax-image', 'minimax_h3_image', 'minimax-h3-image')))
    )
    is_qwen_name = (not is_krea_name) and (not is_anima_name) and (not is_moss_name) and (not is_minimax_img_name) and any((qk in u_path_low for qk in ('qwen_image', 'qwen-image', 'qwenimage')))
    is_flux_name = (not is_krea_name) and (not is_anima_name) and (not is_moss_name) and (not is_minimax_img_name) and (not is_qwen_name) and any((fk in u_path_low for fk in ('flux1', 'flux.1', 'flux-dev', 'flux_dev', 'flux-schnell', 'flux_schnell', 'schnell', 'chroma', 'shuttle', 'pixelwave_flux', 'acorn_is_spinning', 'flux')))
    if is_krea_name:
        return 'krea2'
    if is_anima_name:
        return 'anima'
    if is_moss_name:
        return 'moss_image'
    if is_minimax_img_name:
        return 'minimax_image'
    if is_qwen_name:
        return 'qwen_image'
    if is_flux_name:
        return 'flux'
    if ct_low == 'anima':
        return 'anima'
    if ct_low == 'moss_image':
        return 'moss_image'
    if ct_low in ('minimax_image', 'minimax_h3_image'):
        return 'minimax_image'
    if ct_low == 'flux':
        return 'flux'
    if ct_low == 'qwen_image':
        return 'qwen_image'
    return 'krea2'


def _resolve_flux_dual_clip_paths(clip_name: str, prefer_fp8_t5: bool = True, vram_gib_override: float = None) -> list:
    all_clips = [c for c in list_dynamic_clip_encoders() if c and c != 'None']
    t5_cands = sorted(
        [c for c in all_clips if any((tk in c.lower() for tk in ('t5xxl', 'umt5'))) and '32b' not in c.lower()],
        key=lambda x: (0 if ('t5xxl' in x.lower() and 'umt5' not in x.lower()) else 1, 0 if 'fp8_e4m3fn_scaled' in x.lower() else (1 if 'fp8' in x.lower() else 2), len(x)),
    )
    fp8_t5_cands = [c for c in t5_cands if 'fp8' in c.lower()]
    clip_l_cands = sorted(
        [c for c in all_clips if ('clip_l' in c.lower() or 'vit-l' in c.lower()) and 't5' not in c.lower()],
        key=lambda x: (0 if os.path.basename(x).lower() == 'clip_l.safetensors' else 1, len(x)),
    )
    vram_gib = 0.0
    if vram_gib_override is not None:
        try:
            vram_gib = float(vram_gib_override)
        except Exception:
            vram_gib = 0.0
    else:
        try:
            if torch.cuda.is_available():
                vram_gib = float(torch.cuda.get_device_properties(0).total_memory) / float(1024 ** 3)
        except Exception:
            vram_gib = 0.0
    should_prefer_fp8 = bool(prefer_fp8_t5 and fp8_t5_cands and (vram_gib <= 0.0 or vram_gib <= 18.5))
    chosen_rel = []
    c_low = str(clip_name or '').lower()
    if clip_name and clip_name != 'None' and not any((bad in c_low for bad in ('qwen', 'krea', '32b', 'minimax', 'sdxl', 'pony', 'illustrious'))):
        if 't5' in c_low:
            if clip_l_cands:
                chosen_rel.append(clip_l_cands[0])
            eff_t5_choice = clip_name
            if should_prefer_fp8 and 'fp8' not in c_low:
                eff_t5_choice = fp8_t5_cands[0]
                vram_lbl = f'{vram_gib:.1f} GB' if vram_gib > 0.0 else '<=16 GB'
                print(f'[EZ-03-FLUX-FP8-T5] ⚡ Auto-valde {eff_t5_choice} (~4.9 GB) istället för {clip_name} (~9.3 GB FP16) på {vram_lbl} GPU för ~2x snabbare T5↔Flux VRAM-växling!')
            chosen_rel.append(eff_t5_choice)
        elif 'clip_l' in c_low or 'vit-l' in c_low:
            chosen_rel.append(clip_name)
            if t5_cands:
                chosen_rel.append(fp8_t5_cands[0] if should_prefer_fp8 else t5_cands[0])
        else:
            chosen_rel.append(clip_name)
    if not chosen_rel:
        if clip_l_cands and t5_cands:
            chosen_rel = [clip_l_cands[0], fp8_t5_cands[0] if should_prefer_fp8 else t5_cands[0]]
        elif t5_cands:
            chosen_rel = [fp8_t5_cands[0] if should_prefer_fp8 else t5_cands[0]]
        elif clip_l_cands:
            chosen_rel = [clip_l_cands[0]]
        elif clip_name and clip_name != 'None':
            chosen_rel = [clip_name]
    resolved_paths = []
    for rel_c in chosen_rel:
        cp = folder_paths.get_full_path('text_encoders', rel_c) or folder_paths.get_full_path('clip', rel_c)
        if cp and cp not in resolved_paths:
            resolved_paths.append(cp)
    return resolved_paths


def _resolve_sdxl_dual_clip_paths(clip_name: str = '') -> list:
    all_clips = [c for c in list_dynamic_clip_encoders() if c and c != 'None']
    bad_toks = ('qwen', 'krea', 't5xxl', 'umt5', '32b', '9b', '06b', '0.6b', 'anima', 'moss', 'minimax', 'clip_vision', 'siglip', 'vision')
    clip_l_cands = sorted(
        [c for c in all_clips if any((lk in c.lower() for lk in ('clip_l', 'vit-l', 'vit_l'))) and not any((bk in c.lower() for bk in bad_toks + ('clip_g', 'bigg', 'big_g')))],
        key=lambda x: (0 if os.path.basename(x).lower() == 'clip_l.safetensors' else 1, len(x)),
    )
    clip_g_cands = sorted(
        [c for c in all_clips if any((gk in c.lower() for gk in ('clip_g', 'bigg', 'big_g', 'openclip_g', 'sdxl_clip_g'))) and not any((bk in c.lower() for bk in bad_toks))],
        key=lambda x: (0 if os.path.basename(x).lower() == 'clip_g.safetensors' else 1, len(x)),
    )
    chosen_rel = []
    if clip_l_cands and clip_g_cands:
        chosen_rel = [clip_l_cands[0], clip_g_cands[0]]
    elif clip_g_cands and clip_name and clip_name != 'None' and not any((bk in str(clip_name).lower() for bk in bad_toks)):
        chosen_rel = [clip_name, clip_g_cands[0]] if clip_name != clip_g_cands[0] else [clip_g_cands[0]]
    resolved_paths = []
    for rel_c in chosen_rel:
        cp = folder_paths.get_full_path('text_encoders', rel_c) or folder_paths.get_full_path('clip', rel_c)
        if cp and cp not in resolved_paths:
            resolved_paths.append(cp)
    return resolved_paths


def _detect_loaded_model_arch_truth(base_model, unet_name: str, fallback_arch: str) -> str:
    inner_m = getattr(base_model, 'model', None)
    if inner_m is None:
        return fallback_arch
    cls_low = type(inner_m).__name__.lower()
    u_low = os.path.basename(str(unet_name or '').replace('\\', '/')).lower()
    if cls_low in ('sdxl', 'sdxlrefiner', 'sdxl_refiner') or (cls_low == 'basemodel' and hasattr(inner_m, 'encode_adm') and getattr(getattr(inner_m, 'latent_format', None), 'latent_channels', 0) == 4):
        ilxl_tokens = ('illustrious', 'ilxl', 'il-noob', 'il_noob', 'noobai', 'noob', 'wainsfw', 'wai-nsfw', 'wai_nsfw', 'wai-illustrious', 'wai_illustrious', 'hassaku', 'novaanime', 'nova_anime', 'miaomiao', 'amanatsu', 'cyberillustrious', 'prefect', 'obsessed', 'oneobsession')
        pony_tokens = ('pony', 'pdxl', 'autismmix', 'ponyxl')
        if fallback_arch in ('illustrious', 'pony', 'sdxl'):
            return fallback_arch
        if any((ik in u_low for ik in ilxl_tokens)):
            return 'illustrious'
        if any((pk in u_low for pk in pony_tokens)):
            return 'pony'
        return 'sdxl'
    if 'anima' in cls_low:
        return 'anima'
    if 'moss' in cls_low:
        return 'moss_image'
    if 'minimax' in cls_low:
        return 'minimax_image'
    if 'qwenimage' in cls_low or 'qwen_image' in cls_low:
        return 'qwen_image'
    return fallback_arch


def _is_lora_sd_compatible_with_arch(lora_sd: dict, is_sdxl_family: bool) -> bool:
    if not isinstance(lora_sd, dict) or not lora_sd:
        return False
    sample_keys = [str(k).lower() for k in list(lora_sd.keys())[:96]]
    has_sdxl_keys = any(('lora_unet_input_blocks' in k or 'lora_unet_down_blocks' in k or 'lora_unet_middle_block' in k or 'lora_unet_output_blocks' in k or 'lora_te1_' in k or 'lora_te2_' in k or 'input_blocks.' in k or 'down_blocks.' in k) for k in sample_keys)
    has_dit_keys = any(('double_blocks' in k or 'single_blocks' in k or 'transformer_blocks' in k or 'joint_blocks' in k or 'lora_unet_double_blocks' in k or 'lora_unet_single_blocks' in k) for k in sample_keys)
    if is_sdxl_family and has_dit_keys and not has_sdxl_keys:
        return False
    if (not is_sdxl_family) and has_sdxl_keys and not has_dit_keys:
        return False
    return True


ANIMA_28_TO_40_BLOCK_MAP = {
    0: 0, 1: 1, 2: 3, 3: 4, 4: 6, 5: 7, 6: 9, 7: 10,
    8: 12, 9: 13, 10: 15, 11: 16, 12: 18, 13: 19, 14: 20,
    15: 22, 16: 23, 17: 25, 18: 26, 19: 28, 20: 29, 21: 31,
    22: 32, 23: 34, 24: 35, 25: 37, 26: 38, 27: 39,
}
_ANIMA_DIT_BLOCK_KEY_RE = re.compile(r'(?P<prefix>(?:^|[._])blocks)(?P<sep>[._])(?P<idx>\d+)(?P<tail>[._])')


class _AnimaRemappedLoraDict(dict):
    """Dict subclass marking an Anima 28->40 remapped LoRA state dict so double-remapping is impossible."""
    _ez_anima_29b_remapped = True


def _get_anima_model_num_blocks(target_model) -> int:
    if target_model is None:
        return 0
    inner = getattr(target_model, 'model', None)
    dm = getattr(inner, 'diffusion_model', None) if inner is not None else None
    m_cfg = getattr(inner, 'model_config', None) if inner is not None else None
    cfg_cls = str(getattr(m_cfg, '__class__', type(m_cfg)).__name__).lower() if m_cfg is not None else ''
    explicit_arch = str(getattr(target_model, '_ez_image_arch', '') or '').strip().lower()
    is_anima_obj = bool(
        explicit_arch == 'anima'
        or 'anima' in cfg_cls
        or (dm is not None and hasattr(dm, 'llm_adapter'))
    )
    if not is_anima_obj:
        return 0
    blocks_attr = getattr(dm, 'blocks', None) if dm is not None else None
    if blocks_attr is not None:
        try:
            n_blk = len(blocks_attr)
            if n_blk > 0:
                return int(n_blk)
        except Exception:
            pass
    u_cfg = getattr(m_cfg, 'unet_config', None) if m_cfg is not None else None
    if isinstance(u_cfg, dict) and int(u_cfg.get('num_blocks', 0) or 0) > 0:
        return int(u_cfg['num_blocks'])
    return int(getattr(target_model, '_ez_anima_num_blocks', 0) or 0)


def _remap_anima_lora_sd_for_target_model(lora_sd: dict, target_model, lora_name: str = '') -> dict:
    """
    Native ComfyUI-Anima-2.9B-loraPatch implementation:
    When loading a 28-block Anima LoRA onto a 40-block Anima-2.9B UNet, dynamically remaps
    main DiT block indices (0..27 -> ANIMA_28_TO_40_BLOCK_MAP) while preserving llm_adapter.blocks.*
    and leaving native 40-block LoRAs untouched.
    """
    if not isinstance(lora_sd, dict) or not lora_sd:
        return lora_sd
    if getattr(lora_sd, '_ez_anima_29b_remapped', False):
        return lora_sd
    target_blocks = _get_anima_model_num_blocks(target_model)
    if target_blocks != 40:
        return lora_sd
    max_dit_idx = -1
    has_dit_block_keys = False
    for raw_k in lora_sd.keys():
        ks = str(raw_k)
        k_low = ks.lower()
        if 'llm_adapter' in k_low:
            continue
        m = _ANIMA_DIT_BLOCK_KEY_RE.search(ks)
        if m is not None:
            has_dit_block_keys = True
            idx_val = int(m.group('idx'))
            if idx_val > max_dit_idx:
                max_dit_idx = idx_val
    if (not has_dit_block_keys) or max_dit_idx < 0 or max_dit_idx > 27:
        return lora_sd
    remapped = _AnimaRemappedLoraDict()
    remapped_count = 0
    for raw_k, val in lora_sd.items():
        ks = str(raw_k)
        if 'llm_adapter' in ks.lower():
            remapped[raw_k] = val
            continue
        def _repl_blk(match_obj):
            old_i = int(match_obj.group('idx'))
            new_i = ANIMA_28_TO_40_BLOCK_MAP.get(old_i, old_i)
            return f"{match_obj.group('prefix')}{match_obj.group('sep')}{new_i}{match_obj.group('tail')}"
        new_k = _ANIMA_DIT_BLOCK_KEY_RE.sub(_repl_blk, ks, count=1)
        if new_k != ks:
            remapped_count += 1
        remapped[new_k] = val
    if remapped_count > 0:
        lbl = os.path.basename(str(lora_name)) if lora_name else 'Anima LoRA'
        print(f'[EZ-03-ANIMA-2.9B] 🔄 Remappade 28-blocks Anima-LoRA -> 40-blocks Anima-2.9B ({remapped_count} nycklar): {lbl}')
    return remapped


def _detect_anima_block_count_from_sd(state_dict: dict, key_prefix: str = '') -> int:
    if not isinstance(state_dict, dict):
        return 0
    pref = str(key_prefix or '')
    blk_pref = f'{pref}blocks.'
    max_idx = -1
    for k in state_dict.keys():
        ks = str(k)
        if 'llm_adapter' in ks.lower():
            continue
        if ks.startswith(blk_pref):
            rest = ks[len(blk_pref):]
            dot_pos = rest.find('.')
            if dot_pos > 0:
                idx_s = rest[:dot_pos]
                if idx_s.isdigit():
                    idx_v = int(idx_s)
                    if idx_v > max_idx:
                        max_idx = idx_v
    return (max_idx + 1) if max_idx >= 0 else 0


def _ensure_anima_29b_blocks_and_lora_compat() -> bool:
    """
    Idempotent runtime integration of ComfyUI-Anima-2.9B-blocksPatch & ComfyUI-Anima-2.9B-loraPatch:
      1. Patches comfy.model_detection.detect_unet_config so 40-block Anima-2.9B checkpoints
         preserve num_blocks=40 instead of truncating to 28 on older ComfyUI builds.
      2. Patches comfy.sd.load_lora_for_models so both EZ [03] and standalone ComfyUI LoRA loaders
         automatically remap 28-block Anima LoRAs onto 40-block Anima-2.9B models.
    """
    patched_any = False
    try:
        import importlib as _il
        md_mod = _il.import_module('comfy.model_detection')
        orig_detect = getattr(md_mod, 'detect_unet_config', None)
        if callable(orig_detect) and not getattr(orig_detect, '_ez_anima_29b_blocks_patched', False):
            def _ez_anima_29b_detect_unet_config(state_dict, key_prefix, metadata=None, *args, **kwargs):
                cfg = orig_detect(state_dict, key_prefix, metadata=metadata, *args, **kwargs)
                if isinstance(cfg, dict) and isinstance(state_dict, dict):
                    has_llm_adp = any('llm_adapter.' in str(k) for k in state_dict.keys())
                    is_anima_cfg = (str(cfg.get('image_model', '') or '').lower() == 'anima') or has_llm_adp
                    if is_anima_cfg:
                        actual_blocks = _detect_anima_block_count_from_sd(state_dict, key_prefix)
                        cur_blocks = int(cfg.get('num_blocks', 0) or 0)
                        if actual_blocks > max(28, cur_blocks):
                            cfg['num_blocks'] = actual_blocks
                            print(f'[EZ-ANIMA-2.9B-BLOCKS] 🧬 Upptäckte {actual_blocks}-blocks Anima-2.9B UNet (uppgraderade num_blocks {cur_blocks or 28} -> {actual_blocks}).')
                return cfg
            setattr(_ez_anima_29b_detect_unet_config, '_ez_anima_29b_blocks_patched', True)
            setattr(_ez_anima_29b_detect_unet_config, '_ez_orig_fn', orig_detect)
            md_mod.detect_unet_config = _ez_anima_29b_detect_unet_config
            patched_any = True
    except Exception:
        pass
    try:
        orig_load_lora = getattr(comfy.sd, 'load_lora_for_models', None)
        if callable(orig_load_lora) and not getattr(orig_load_lora, '_ez_anima_29b_lora_patched', False):
            def _ez_anima_29b_load_lora_for_models(model, clip, lora, strength_model, strength_clip, *args, **kwargs):
                eff_lora = _remap_anima_lora_sd_for_target_model(lora, model) if (model is not None and isinstance(lora, dict)) else lora
                return orig_load_lora(model, clip, eff_lora, strength_model, strength_clip, *args, **kwargs)
            setattr(_ez_anima_29b_load_lora_for_models, '_ez_anima_29b_lora_patched', True)
            setattr(_ez_anima_29b_load_lora_for_models, '_ez_orig_fn', orig_load_lora)
            comfy.sd.load_lora_for_models = _ez_anima_29b_load_lora_for_models
            patched_any = True
    except Exception:
        pass
    return patched_any



def list_dynamic_image_models():
    models = []
    for k in ('diffusion_models', 'unet', 'checkpoints', 'unet_gguf'):
        if k in folder_paths.folder_names_and_paths:
            models.extend(folder_paths.get_filename_list(k))
    cleaned = sorted((m for m in set(models) if not _is_non_unet_or_video_only_for_image(m)))
    return cleaned if cleaned else ['None']

def list_dynamic_clip_encoders():
    clips = []
    for k in ('text_encoders', 'clip', 'clip_gguf'):
        if k in folder_paths.folder_names_and_paths:
            clips.extend(folder_paths.get_filename_list(k))
    cleaned = sorted(set(clips))
    return cleaned if cleaned else ['None']

def list_dynamic_vaes():
    vaes = folder_paths.get_filename_list('vae') if 'vae' in folder_paths.folder_names_and_paths else []
    cleaned = sorted((v for v in set(vaes) if not any((tag in str(v).lower() for tag in ('_ez_fp16_vae_cache', '_ez_hadamard_v2_fp16_vae')))))
    return cleaned if cleaned else ['None']

def list_dynamic_loras_by_role(lock_turbo_only: bool=False):
    all_loras = sorted(set(folder_paths.get_filename_list('loras'))) if 'loras' in folder_paths.folder_names_and_paths else []
    if not lock_turbo_only:
        return ['None'] + all_loras
    turbo_keywords = ('turbo', 'step', 'distill', 'hyper', 'lcm', 'lightning', 'dmd', 'fast')
    turbo_filtered = [l for l in all_loras if any((tok in l.lower() for tok in turbo_keywords))]
    if turbo_filtered:
        return ['None'] + turbo_filtered
    return ['None'] + all_loras

def _detect_image_model_family(model) -> str:
    if model is None:
        return 'unknown'
    explicit_arch = str(getattr(model, '_ez_image_arch', '') or '').strip().lower()
    if explicit_arch == 'anima':
        return 'anima'
    if explicit_arch == 'moss_image':
        return 'moss_image'
    if explicit_arch in ('minimax_image', 'minimax_h3_image'):
        return 'minimax_image'
    m_cfg = getattr(getattr(model, 'model', None), 'model_config', None)
    cfg_cls = str(getattr(m_cfg, '__class__', type(m_cfg)).__name__).lower()
    if 'anima' in cfg_cls:
        return 'anima'
    if 'moss' in cfg_cls:
        return 'moss_image'
    if 'minimax' in cfg_cls:
        return 'minimax_image'
    if 'flux' in cfg_cls or 'krea' in cfg_cls or 'chroma' in cfg_cls:
        return 'flux'
    if 'sd3' in cfg_cls or 'auraflow' in cfg_cls or 'wan' in cfg_cls or 'qwen' in cfg_cls or 'lumina' in cfg_cls:
        return 'sd3_flow'
    if 'sdxl' in cfg_cls or 'xl' in cfg_cls:
        return 'sdxl'
    return 'sd_unet'

def _apply_moss_skip_layer_guidance_patch(model, skip_layer_idx: int = 22):
    """Applies official MOSS-Image Skip Layer Guidance (SLG layer 22 during uncond pass) when ComfyUI SLG node is installed."""
    if model is None:
        return model
    idx_i = int(skip_layer_idx)
    patched = model
    slg_applied = False
    try:
        import importlib as _il
        slg_mod = _il.import_module('comfy_extras.nodes_slg')
        if hasattr(slg_mod, 'SkipLayerGuidanceDiTSimple'):
            slg_cls = slg_mod.SkipLayerGuidanceDiTSimple
            if hasattr(slg_cls, 'execute'):
                res = slg_cls.execute(patched, double_layers='', single_layers=str(idx_i), start_percent=0.0, end_percent=1.0)
                patched = res[0] if isinstance(res, (tuple, list)) and res else (getattr(res, 'args', [patched])[0] if hasattr(res, 'args') else patched)
                slg_applied = True
            else:
                slg_inst = slg_cls()
                fn = getattr(slg_inst, getattr(slg_cls, 'FUNCTION', 'skip_guidance'), None)
                if callable(fn):
                    res = fn(patched, double_layers='', single_layers=str(idx_i), start_percent=0.0, end_percent=1.0)
                    patched = res[0] if isinstance(res, (tuple, list)) and res else patched
                    slg_applied = True
        elif hasattr(slg_mod, 'SkipLayerGuidanceDiT'):
            slg_inst = slg_mod.SkipLayerGuidanceDiT()
            fn = getattr(slg_inst, getattr(slg_mod.SkipLayerGuidanceDiT, 'FUNCTION', 'skip_guidance'), None)
            if callable(fn):
                res = fn(patched, double_layers='', single_layers=str(idx_i), scale=3.0, start_percent=0.0, end_percent=1.0, rescaling_scale=0.0)
                patched = res[0] if isinstance(res, (tuple, list)) and res else patched
                slg_applied = True
    except Exception:
        slg_applied = False
    setattr(patched, '_ez_moss_slg_layer', idx_i)
    setattr(patched, '_ez_moss_slg_applied', bool(slg_applied))
    return patched

def apply_krea2_dynamic_shift_patch(model, sampling_mode: str, width: int, height: int, manual_shift: float):
    if sampling_mode == 'bypass' or model is None:
        return model
    arch_fam = _detect_image_model_family(model)
    if arch_fam in ('sdxl', 'sd_unet', 'minimax_image'):
        return model
    if arch_fam == 'anima':
        shift_val = float(manual_shift) if sampling_mode == 'manual' else 3.0
        aura_cls = getattr(comfy.model_sampling, 'ModelSamplingAuraFlow', None)
        sd3_cls = getattr(comfy.model_sampling, 'ModelSamplingSD3', None)
        flow_base = aura_cls if aura_cls is not None else sd3_cls
        if flow_base is not None:
            class ModelSamplingAnimaImage(flow_base, comfy.model_sampling.CONST):
                _ez_anima_flow_shift = True
            ms_obj = ModelSamplingAnimaImage(model.model.model_config)
            ms_obj.set_parameters(shift=max(1.0, shift_val))
            cloned = model.clone()
            cloned.add_object_patch('model_sampling', ms_obj)
            setattr(cloned, '_ez_anima_flow_shift', float(max(1.0, shift_val)))
            return cloned
        return model
    if arch_fam == 'moss_image':
        shift_val = float(manual_shift) if sampling_mode == 'manual' else 5.0
        aura_cls = getattr(comfy.model_sampling, 'ModelSamplingAuraFlow', None)
        sd3_cls = getattr(comfy.model_sampling, 'ModelSamplingSD3', None)
        flow_base = aura_cls if aura_cls is not None else sd3_cls
        if flow_base is not None:
            class ModelSamplingMossImage(flow_base, comfy.model_sampling.CONST):
                _ez_moss_flow_shift = True
            ms_obj = ModelSamplingMossImage(model.model.model_config)
            ms_obj.set_parameters(shift=max(1.0, shift_val))
            cloned = model.clone()
            cloned.add_object_patch('model_sampling', ms_obj)
            setattr(cloned, '_ez_moss_flow_shift', float(max(1.0, shift_val)))
            return cloned
        return model
    if sampling_mode == 'raw_dynamic':
        (min_tokens, max_tokens) = (256.0, 6400.0)
        (min_shift, max_shift) = (0.5, 1.15)
        sw = math.ceil(max(64, int(width)) / 16.0) * 16.0
        sh = math.ceil(max(64, int(height)) / 16.0) * 16.0
        img_tokens = sw * sh / 256.0
        slope = (max_shift - min_shift) / (max_tokens - min_tokens)
        shift_val = slope * img_tokens + (min_shift - slope * min_tokens)
    elif sampling_mode == 'turbo_fixed':
        shift_val = 1.15 if arch_fam == 'flux' else 3.0
    else:
        shift_val = float(manual_shift)
    if arch_fam == 'sd3_flow' and hasattr(comfy.model_sampling, 'ModelSamplingSD3'):
        class ModelSamplingUniversalFlow(comfy.model_sampling.ModelSamplingSD3, comfy.model_sampling.CONST):
            _ez_flow_shift = True
        ms_obj = ModelSamplingUniversalFlow(model.model.model_config)
        ms_obj.set_parameters(shift=max(1.0, shift_val))
    else:
        class ModelSamplingKrea2(comfy.model_sampling.ModelSamplingFlux, comfy.model_sampling.CONST):
            _ez_krea2_shift = True
        ms_obj = ModelSamplingKrea2(model.model.model_config)
        ms_obj.set_parameters(shift=shift_val)
    cloned = model.clone()
    cloned.add_object_patch('model_sampling', ms_obj)
    return cloned

def _parse_comfy_quant_tensor(cq_tensor) -> dict:
    if not isinstance(cq_tensor, torch.Tensor):
        return {}
    try:
        raw_bytes = bytes((b for b in cq_tensor.detach().cpu().to(dtype=torch.uint8).view(-1).tolist() if b != 0))
        return json.loads(raw_bytes.decode('utf-8', errors='ignore').strip())
    except Exception:
        return {}

def _pre_dequantize_convrot_state_dict(sd: dict, metadata: dict=None, model_path: str='') -> bool:
    if not isinstance(sd, dict):
        return False
    meta_layers = {}
    if isinstance(metadata, dict) and '_quantization_metadata' in metadata:
        try:
            parsed_qm = json.loads(metadata['_quantization_metadata']) if isinstance(metadata['_quantization_metadata'], str) else metadata['_quantization_metadata']
            if isinstance(parsed_qm, dict):
                meta_layers = parsed_qm.get('layers', parsed_qm)
        except Exception:
            meta_layers = {}
    import importlib as _il
    try:
        q_ops_mod = _il.import_module('comfy.quant_ops')
    except Exception:
        q_ops_mod = getattr(comfy, 'quant_ops', None)
    native_algos = set(getattr(q_ops_mod, 'QUANT_ALGOS', {}).keys()) | {
        'float8_e4m3fn', 'float8_e5m2', 'int8_tensorwise', 'int8_blockwise',
        'nvfp4', 'mxfp8', 'asym_w4a8_int8', 'w6a8_int8', 'convrot_w4a4',
    }
    file_name_has_convrot = 'convrot' in os.path.basename(str(model_path or '')).lower()
    use_bf16 = hasattr(comfy.model_management, 'should_use_bf16') and comfy.model_management.should_use_bf16()
    fallback_fp16_dtype = torch.bfloat16 if use_bf16 else torch.float16
    vram_gb = 16.0
    if torch.cuda.is_available():
        try:
            vram_gb = float(torch.cuda.get_device_properties(0).total_memory) / (1024.0 ** 3)
        except Exception:
            vram_gb = 16.0
    allow_fp8_cast = bool(vram_gb < 28.0)
    fp8_dtype = getattr(torch, 'float8_e4m3fn', fallback_fp16_dtype) if allow_fp8_cast else fallback_fp16_dtype
    fp16_keep_tokens = (
        'patch_embedding', 'img_in', 'txt_in', 'final_layer', 'proj_out',
        'norm', 'time_in', 'vector_in', 'guidance_in', 'modulation', 'adaln', 'embed',
    )
    calc_dev = comfy.model_management.get_torch_device() if torch.cuda.is_available() else torch.device('cpu')
    weight_keys = [k for k in list(sd.keys()) if k.endswith('.weight') or k == 'weight']
    modified = False
    for w_key in weight_keys:
        w_t = sd.get(w_key, None)
        if not isinstance(w_t, torch.Tensor):
            continue
        prefix = w_key[:-6]
        layer_name = prefix[:-1] if prefix.endswith('.') else prefix
        cq_key = prefix + 'comfy_quant'
        q_cfg = _parse_comfy_quant_tensor(sd.get(cq_key, None))
        if not q_cfg and isinstance(meta_layers, dict):
            q_cfg = meta_layers.get(layer_name, {}) if isinstance(meta_layers.get(layer_name), dict) else {}
        q_fmt = str(q_cfg.get('format', '') or '').lower()
        scale_t = None
        for sc_suffix in ('weight_scale', 'scale_weight', 'weight.scale', 'scale'):
            if prefix + sc_suffix in sd and isinstance(sd[prefix + sc_suffix], torch.Tensor):
                scale_t = sd[prefix + sc_suffix]
                break
        has_rot_tensor = any((prefix + rs in sd for rs in ('hadamard_matrix', 'rot_matrix', 'rotation_matrix', 'hadamard')))
        layer_has_hadamard = (
            bool(q_cfg.get('convrot', False))
            or ('convrot' in q_fmt and q_fmt != 'convrot_w4a4')
            or ('hadamard' in q_fmt)
            or has_rot_tensor
            or (file_name_has_convrot and q_cfg.get('convrot') is not False and 'rowwise' not in q_fmt and 'tensorwise' not in q_fmt and scale_t is not None)
        )
        unsupported_fmt = bool(q_fmt and q_fmt not in native_algos)
        layer_needs_dequant = layer_has_hadamard or ('rowwise' in q_fmt) or unsupported_fmt
        if not layer_needs_dequant:
            continue
        try:
            w_fp32 = w_t.detach().to(device=calc_dev, dtype=torch.float32)
        except Exception:
            calc_dev = torch.device('cpu')
            w_fp32 = w_t.detach().to(device=calc_dev, dtype=torch.float32)
        if isinstance(scale_t, torch.Tensor):
            sc = scale_t.detach().to(device=calc_dev, dtype=torch.float32)
            if sc.ndim == 1 and w_fp32.ndim >= 2 and (sc.numel() == w_fp32.shape[0]):
                sc = sc.reshape(w_fp32.shape[0], *[1] * (w_fp32.ndim - 1))
            elif sc.ndim == 2 and w_fp32.ndim > 2 and (sc.shape[0] == w_fp32.shape[0]):
                sc = sc.reshape(sc.shape[0], sc.shape[1], *[1] * (w_fp32.ndim - 2))
            w_fp32 = w_fp32 * sc
        explicit_rot = False
        for rot_suffix in ('hadamard_matrix', 'rot_matrix', 'rotation_matrix', 'hadamard'):
            rot_t = sd.get(prefix + rot_suffix, None)
            if isinstance(rot_t, torch.Tensor) and rot_t.ndim == 2 and (rot_t.shape[0] == rot_t.shape[1]):
                blk = int(rot_t.shape[0])
                rmat = rot_t.detach().to(device=calc_dev, dtype=torch.float32)
                if w_fp32.ndim == 2 and blk > 0 and (w_fp32.shape[1] % blk == 0):
                    w_fp32 = (w_fp32.reshape(w_fp32.shape[0], -1, blk) @ rmat.T).reshape(w_fp32.shape)
                    explicit_rot = True
                elif w_fp32.ndim == 4 and blk > 0:
                    flat_in = int(w_fp32.shape[1] * w_fp32.shape[2] * w_fp32.shape[3])
                    if flat_in % blk == 0:
                        w_fp32 = (w_fp32.reshape(w_fp32.shape[0], -1, blk) @ rmat.T).reshape(w_fp32.shape)
                        explicit_rot = True
                break
        if not explicit_rot and layer_has_hadamard and (w_fp32.ndim >= 2):
            grp = int(q_cfg.get('convrot_groupsize') or q_cfg.get('group_size') or 256)
            flat_in = int(w_fp32.shape[1]) if w_fp32.ndim == 2 else int(w_fp32[0].numel())
            if grp >= 4 and flat_in % grp == 0:
                h_mat = _get_convrot_hadamard_matrix(grp, calc_dev, torch.float32)
                if h_mat is not None:
                    w_fp32 = (w_fp32.reshape(w_fp32.shape[0], -1, grp) @ h_mat).reshape(w_fp32.shape)
        w_key_low = w_key.lower()
        use_fp8_for_layer = (
            allow_fp8_cast
            and w_fp32.ndim == 2
            and w_fp32.numel() >= 65536
            and not any((tok in w_key_low for tok in fp16_keep_tokens))
        )
        if use_fp8_for_layer:
            sd[w_key] = torch.clamp(w_fp32, -448.0, 448.0).to(device='cpu', dtype=fp8_dtype)
        else:
            sd[w_key] = w_fp32.to(device='cpu', dtype=fallback_fp16_dtype)
        for aux_suffix in ('comfy_quant', 'weight_scale', 'scale_weight', 'weight.scale', 'scale', 'input_scale', 'scale_input', 'hadamard_matrix', 'rot_matrix', 'rotation_matrix', 'hadamard'):
            sd.pop(prefix + aux_suffix, None)
        modified = True
    if modified:
        for k in [k for k in list(sd.keys()) if k.endswith('.comfy_quant') or k in ('last.down.weight', 'last.up.weight')]:
            sd.pop(k, None)
        if isinstance(metadata, dict):
            metadata.pop('_quantization_metadata', None)
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    return modified

def _dequantize_rowwise_module_fallback(module, _load_from_state_dict, state_dict, prefix, local_metadata, strict, missing_keys, unexpected_keys, error_msgs):
    w_key = prefix + 'weight'
    b_key = prefix + 'bias'
    w_t = state_dict.get(w_key, None)
    if not isinstance(w_t, torch.Tensor):
        w_t = getattr(module, 'weight', None)
    scale_t = None
    for sc_suffix in ('weight_scale', 'scale_weight', 'weight.scale', 'scale'):
        if prefix + sc_suffix in state_dict:
            scale_t = state_dict[prefix + sc_suffix]
            break
    if scale_t is None:
        for sc_attr in ('weight_scale', 'scale_weight', 'scale'):
            cand_sc = getattr(module, sc_attr, None)
            if isinstance(cand_sc, torch.Tensor):
                scale_t = cand_sc
                break
    q_cfg = _parse_comfy_quant_tensor(state_dict.get(prefix + 'comfy_quant', None))
    deq_weight = None
    if isinstance(w_t, torch.Tensor):
        w_fp32 = w_t.detach().to(dtype=torch.float32)
        if isinstance(scale_t, torch.Tensor):
            sc = scale_t.detach().to(device=w_fp32.device, dtype=torch.float32)
            if sc.ndim == 1 and w_fp32.ndim >= 2 and (sc.numel() == w_fp32.shape[0]):
                sc = sc.reshape(w_fp32.shape[0], *[1] * (w_fp32.ndim - 1))
            elif sc.ndim == 2 and w_fp32.ndim > 2 and (sc.shape[0] == w_fp32.shape[0]):
                sc = sc.reshape(sc.shape[0], sc.shape[1], *[1] * (w_fp32.ndim - 2))
            w_fp32 = w_fp32 * sc
        grp = int(q_cfg.get('convrot_groupsize') or q_cfg.get('group_size') or 256)
        flat_in = int(w_fp32.shape[1]) if w_fp32.ndim == 2 else (int(w_fp32[0].numel()) if w_fp32.ndim >= 3 else 0)
        if w_fp32.ndim >= 2 and grp >= 4 and (flat_in % grp == 0):
            h_mat = _get_convrot_hadamard_matrix(grp, w_fp32.device, torch.float32)
            if h_mat is not None:
                w_fp32 = (w_fp32.reshape(w_fp32.shape[0], -1, grp) @ h_mat).reshape(w_fp32.shape)
        fp8_dt = getattr(torch, 'float8_e4m3fn', torch.float16)
        deq_weight = torch.clamp(w_fp32, -448.0, 448.0).to(dtype=fp8_dt) if w_fp32.ndim == 2 else w_fp32.to(dtype=torch.float16)
        state_dict[w_key] = deq_weight
    for k in list(state_dict.keys()):
        if k.startswith(prefix) and k not in (w_key, b_key):
            suffix = k[len(prefix):]
            if '.' not in suffix or suffix.startswith('weight.'):
                state_dict.pop(k, None)
    deq_bias = None
    if b_key in state_dict and isinstance(state_dict[b_key], torch.Tensor):
        b_t = state_dict[b_key].detach()
        if not b_t.is_floating_point():
            b_t = b_t.to(dtype=torch.float16)
            state_dict[b_key] = b_t
        deq_bias = b_t
    if hasattr(module, '_parameters') and isinstance(module._parameters, dict):
        for pk in list(module._parameters.keys()):
            if pk not in ('weight', 'bias'):
                module._parameters.pop(pk, None)
    if hasattr(module, '_buffers') and isinstance(module._buffers, dict):
        for bk in list(module._buffers.keys()):
            if bk not in ('weight', 'bias'):
                module._buffers.pop(bk, None)
    module.is_quantized = False
    module.quant_format = None
    module.comfy_cast_weights = True
    if not hasattr(module, 'weight_function'):
        module.weight_function = []
    if not hasattr(module, 'bias_function'):
        module.bias_function = []
    manual_ops = getattr(comfy.ops, 'manual_cast', None) or getattr(comfy.ops, 'disable_weight_init', None)
    base_cls = getattr(manual_ops, type(module).__name__, None) if manual_ops is not None else None
    if base_cls is not None:
        try:
            module.__class__ = base_cls
        except Exception:
            if hasattr(base_cls, 'forward_comfy_cast_weights'):
                module.forward_comfy_cast_weights = base_cls.forward_comfy_cast_weights.__get__(module, type(module))
            if hasattr(base_cls, 'forward'):
                module.forward = base_cls.forward.__get__(module, type(module))
    try:
        _load_from_state_dict(state_dict, prefix, local_metadata, False, missing_keys, unexpected_keys, error_msgs)
    except Exception:
        pass
    if deq_weight is not None:
        module.__dict__.pop('weight', None)
        if hasattr(module, '_parameters') and isinstance(module._parameters, dict):
            module._parameters['weight'] = torch.nn.Parameter(deq_weight, requires_grad=False)
        else:
            setattr(module, 'weight', torch.nn.Parameter(deq_weight, requires_grad=False))
    if deq_bias is not None:
        module.__dict__.pop('bias', None)
        if hasattr(module, '_parameters') and isinstance(module._parameters, dict):
            module._parameters['bias'] = torch.nn.Parameter(deq_bias, requires_grad=False)
        else:
            setattr(module, 'bias', torch.nn.Parameter(deq_bias, requires_grad=False))
    elif getattr(module, 'bias', None) is None and hasattr(module, '_parameters') and isinstance(module._parameters, dict):
        module._parameters.setdefault('bias', None)
    for rm_key in list(missing_keys):
        if rm_key.startswith(prefix):
            missing_keys.remove(rm_key)
    for err_item in list(error_msgs):
        if prefix in str(err_item):
            error_msgs.remove(err_item)

def _ensure_int8_convrot_quant_compat(tier_profile: dict=None):
    prof = dict(tier_profile) if isinstance(tier_profile, dict) else {}
    try:
        cur_lqm = getattr(comfy.ops, '_load_quantized_module', None)
        if callable(cur_lqm) and getattr(cur_lqm, '_ez_int8_rowwise_patched', False):
            for cell in (getattr(cur_lqm, '__closure__', None) or ()):
                cell_val = getattr(cell, 'cell_contents', None)
                if callable(cell_val) and (not getattr(cell_val, '_ez_int8_rowwise_patched', False)):
                    comfy.ops._load_quantized_module = cell_val
                    break
        if hasattr(torch, 'set_float32_matmul_precision'):
            torch.set_float32_matmul_precision(str(prof.get('matmul_precision', 'high')))
        if hasattr(torch.backends, 'cudnn'):
            setattr(torch.backends.cudnn, 'benchmark', bool(prof.get('cudnn_benchmark', True)))
        if hasattr(torch.backends, 'cuda'):
            if hasattr(torch.backends.cuda, 'matmul'):
                setattr(torch.backends.cuda.matmul, 'allow_tf32', bool(prof.get('allow_tf32', True)))
                setattr(torch.backends.cuda.matmul, 'allow_fp16_accumulation', bool(prof.get('allow_fp16_accum', True)))
            if hasattr(torch.backends.cuda, 'enable_flash_sdp'):
                torch.backends.cuda.enable_flash_sdp(True)
            if hasattr(torch.backends.cuda, 'enable_mem_efficient_sdp'):
                torch.backends.cuda.enable_mem_efficient_sdp(True)
        cur_ltf = getattr(comfy.utils, 'load_torch_file', None)
        orig_ltf = getattr(comfy.utils, '_ez_true_orig_load_torch_file', None)
        if orig_ltf is None and callable(cur_ltf):
            if getattr(cur_ltf, '_ez_safe_ltf_patched', False):
                for cell in (getattr(cur_ltf, '__closure__', None) or ()):
                    c_val = getattr(cell, 'cell_contents', None)
                    if callable(c_val) and (not getattr(c_val, '_ez_safe_ltf_patched', False)):
                        orig_ltf = c_val
                        break
            if orig_ltf is None:
                orig_ltf = cur_ltf
            comfy.utils._ez_true_orig_load_torch_file = orig_ltf
        if callable(orig_ltf) and (not getattr(cur_ltf, '_ez_safe_ltf_v3', False)):

            def _verify_safetensors_complete(fpath: str) -> bool:
                import struct as _st
                try:
                    fsize = os.path.getsize(fpath)
                    if fsize < 16:
                        return False
                    with open(fpath, 'rb') as fh:
                        h_len = _st.unpack('<Q', fh.read(8))[0]
                        if h_len <= 0 or h_len > 100_000_000 or (8 + h_len > fsize):
                            return False
                        h_obj = json.loads(fh.read(h_len).decode('utf-8'))
                    max_end = 0
                    if isinstance(h_obj, dict):
                        for (tk, tv) in h_obj.items():
                            if tk != '__metadata__' and isinstance(tv, dict):
                                offs = tv.get('data_offsets')
                                if isinstance(offs, (list, tuple)) and len(offs) >= 2:
                                    if int(offs[1]) > max_end:
                                        max_end = int(offs[1])
                    return fsize >= (8 + h_len + max_end)
                except Exception:
                    return False

            def _find_intact_fallback_ckpt(broken_path: str) -> str:
                from pathlib import Path as _P
                bp = _P(str(broken_path))
                stem_low = bp.stem.lower()
                is_minimax = any(k in stem_low for k in ('minimax', 'h3', 'vid_', 'wan', 'ltx', 'hunyuan')) and not any(dk in stem_low for dk in ('krea', 'flux', 'qwen'))
                is_krea = 'krea' in stem_low or 'flux' in stem_low
                try:
                    bad_quarantine = bp.with_suffix(bp.suffix + '.corrupt_part')
                    if bp.exists() and not bad_quarantine.exists():
                        os.replace(str(bp), str(bad_quarantine))
                        print(f'[EZ-SELF-HEAL] 🛡️ Isolerade avbruten/korrupt modellfil: {bp.name} -> {bad_quarantine.name}')
                except Exception:
                    pass
                secondary_candidates = []
                for folder_k in ('diffusion_models', 'unet', 'checkpoints'):
                    if folder_k not in folder_paths.folder_names_and_paths:
                        continue
                    for cand_rel in folder_paths.get_filename_list(folder_k):
                        cand_full = folder_paths.get_full_path(folder_k, cand_rel)
                        if not cand_full or str(cand_full) == str(broken_path) or str(cand_full).endswith('.corrupt_part'):
                            continue
                        if str(cand_full).lower().endswith(('.safetensors', '.sft')) and not _verify_safetensors_complete(cand_full):
                            continue
                        c_low = str(cand_rel).lower()
                        if (is_minimax and ('minimax' in c_low or 'h3' in c_low)) or (is_krea and ('krea' in c_low or 'flux' in c_low)):
                            print(f'[EZ-SELF-HEAL] ✅ Automatisk fallback till intakt modell: {cand_rel}')
                            return str(cand_full)
                        if is_minimax and any(vk in c_low for vk in ('wan', 'ltx', 'hunyuan', 'mochi', 'vid_', 'video')):
                            secondary_candidates.append((cand_rel, cand_full))
                if secondary_candidates:
                    chosen_rel, chosen_full = secondary_candidates[0]
                    print(f'[EZ-SELF-HEAL] ✅ Automatisk sekundär fallback till intakt videomodell: {chosen_rel}')
                    return str(chosen_full)
                return str(broken_path)

            def _ez_safe_load_torch_file(ckpt, safe_load=False, device=None, return_metadata=False, **kwargs):
                import struct as _st
                ckpt_str = str(ckpt)
                if ckpt_str.lower().endswith(('.safetensors', '.sft')) and os.path.exists(ckpt_str):
                    if not _verify_safetensors_complete(ckpt_str):
                        ckpt_str = _find_intact_fallback_ckpt(ckpt_str)
                        ckpt = ckpt_str
                try:
                    return orig_ltf(ckpt, safe_load=safe_load, device=device, return_metadata=return_metadata, **kwargs)
                except Exception as first_err:
                    if 'extends past the end of the file' in str(first_err) or 'incomplete metadata' in str(first_err) or 'SafetensorError' in type(first_err).__name__:
                        healed = _find_intact_fallback_ckpt(str(ckpt))
                        if healed != str(ckpt) and os.path.exists(healed):
                            return orig_ltf(healed, safe_load=safe_load, device=device, return_metadata=return_metadata, **kwargs)
                        raise RuntimeError(f'[EZ-SAFE-LOADER] Modellfilen "{ckpt}" är ofullständigt nedladdad (korrupt safetensors). Radera eller ladda ner filen på nytt.') from first_err
                    if hasattr(comfy.model_management, 'unload_all_models'):
                        comfy.model_management.unload_all_models()
                    if hasattr(comfy.model_management, 'soft_empty_cache'):
                        comfy.model_management.soft_empty_cache()
                    gc.collect()
                    if torch.cuda.is_available():
                        torch.cuda.empty_cache()
                    try:
                        return orig_ltf(ckpt, safe_load=safe_load, device=device, return_metadata=return_metadata, **kwargs)
                    except Exception:
                        pass
                    if ckpt_str.lower().endswith(('.safetensors', '.sft')):
                        import safetensors.torch
                        meta_out = {}
                        with open(ckpt_str, 'rb') as fh:
                            raw_bytes = fh.read()
                        if len(raw_bytes) > 8:
                            try:
                                h_len = _st.unpack('<Q', raw_bytes[:8])[0]
                                h_obj = json.loads(raw_bytes[8:8 + h_len].decode('utf-8'))
                                if isinstance(h_obj, dict) and isinstance(h_obj.get('__metadata__'), dict):
                                    meta_out = h_obj['__metadata__']
                            except Exception:
                                meta_out = {}
                        sd_out = safetensors.torch.load(raw_bytes)
                        del raw_bytes
                        return (sd_out, meta_out) if return_metadata else sd_out
                    pl_load = torch.load(ckpt_str, map_location=device or 'cpu', weights_only=False)
                    if isinstance(pl_load, dict) and 'state_dict' in pl_load:
                        pl_load = pl_load['state_dict']
                    return (pl_load, {}) if return_metadata else pl_load
            _ez_safe_load_torch_file._ez_safe_ltf_patched = True
            _ez_safe_load_torch_file._ez_safe_ltf_v2 = True
            _ez_safe_load_torch_file._ez_safe_ltf_v3 = True
            comfy.utils.load_torch_file = _ez_safe_load_torch_file
    except Exception:
        pass

def _load_diffusion_model_convrot_safe(unet_path: str, tier_profile: dict=None, model_options: dict=None):
    from pathlib import Path
    from .engine_ez_05_cinematrix_video_lora_stack import _inspect_safetensors_header
    _ensure_int8_convrot_quant_compat(tier_profile)
    m_opts = dict(model_options) if isinstance(model_options, dict) else None
    p_orig = Path(str(unet_path))
    for cache_tag in ('_ez_fp8_e4m3fn_cache', '_ez_hadamard_v2_fp8'):
        if p_orig.stem.endswith(cache_tag):
            cand_orig = p_orig.with_name(p_orig.name.replace(cache_tag, ''))
            if cand_orig.exists():
                p_orig = cand_orig
                unet_path = str(cand_orig)
    for stale_tag in ('_ez_fp8_e4m3fn_cache', '_ez_hadamard_v2_fp8'):
        stale_cache = p_orig.with_name(f'{p_orig.stem}{stale_tag}.safetensors')
        if stale_cache.exists():
            try:
                stale_cache.unlink()
            except Exception:
                pass
    hdr_info = _inspect_safetensors_header(str(unet_path))
    if not hdr_info.get('needs_convrot_dequant', False):
        try:
            if m_opts is not None:
                return comfy.sd.load_diffusion_model(str(unet_path), model_options=m_opts)
            return comfy.sd.load_diffusion_model(str(unet_path))
        except Exception:
            pass
    try:
        loaded = comfy.utils.load_torch_file(unet_path, return_metadata=True)
        (sd, metadata) = loaded if isinstance(loaded, tuple) and len(loaded) == 2 else (loaded, None)
    except TypeError:
        sd = comfy.utils.load_torch_file(unet_path)
        metadata = None
    was_dequantized = _pre_dequantize_convrot_state_dict(sd, metadata=metadata, model_path=unet_path)
    if was_dequantized:
        if m_opts is not None:
            try:
                return comfy.sd.load_diffusion_model_state_dict(sd, model_options=m_opts)
            except TypeError:
                pass
        return comfy.sd.load_diffusion_model_state_dict(sd)
    try:
        if m_opts is not None:
            return comfy.sd.load_diffusion_model_state_dict(sd, model_options=m_opts, metadata=metadata)
        return comfy.sd.load_diffusion_model_state_dict(sd, metadata=metadata)
    except TypeError:
        if m_opts is not None:
            try:
                return comfy.sd.load_diffusion_model_state_dict(sd, model_options=m_opts)
            except TypeError:
                pass
        return comfy.sd.load_diffusion_model_state_dict(sd)

_PRISM_IMAGE_LORA_CACHE: dict = {}


def _ez_prism_denoise_and_orthogonalize_lora_sd(
    lora_sd: dict,
    primary_basis_map: dict = None,
    is_primary: bool = False,
    is_turbo: bool = False,
    tail_threshold: float = 0.06,
    orth_strength: float = 0.65,
    cache_id: str = '',
) -> dict:
    if not isinstance(lora_sd, dict) or not lora_sd:
        return lora_sd
    if cache_id and cache_id in _PRISM_IMAGE_LORA_CACHE and primary_basis_map is None:
        return _PRISM_IMAGE_LORA_CACHE[cache_id]
    out_sd = dict(lora_sd)
    down_suffixes = ('.lora_down.weight', '.lora_a.weight', '_lora.down.weight')
    up_map = {
        '.lora_down.weight': '.lora_up.weight',
        '.lora_a.weight': '.lora_b.weight',
        '_lora.down.weight': '_lora.up.weight',
    }
    processed_pairs = 0
    try:
        with torch.no_grad():
            for k_down, v_down in list(lora_sd.items()):
                if not isinstance(v_down, torch.Tensor) or v_down.ndim != 2:
                    continue
                matched_sfx = next((sfx for sfx in down_suffixes if str(k_down).endswith(sfx)), None)
                if not matched_sfx:
                    continue
                stem = str(k_down)[:-len(matched_sfx)]
                k_up = stem + up_map[matched_sfx]
                v_up = lora_sd.get(k_up)
                if not isinstance(v_up, torch.Tensor) or v_up.ndim != 2:
                    continue
                r_dim, d_in = int(v_down.shape[0]), int(v_down.shape[1])
                d_out, r_up = int(v_up.shape[0]), int(v_up.shape[1])
                if r_dim != r_up or r_dim < 2 or r_dim > min(d_in, d_out):
                    continue
                orig_dt = v_down.dtype
                orig_dev = v_down.device
                a_f32 = v_down.detach().to(device='cpu', dtype=torch.float32)
                b_f32 = v_up.detach().to(device='cpu', dtype=torch.float32)
                modified_pair = False
                if isinstance(primary_basis_map, dict) and (not is_primary) and (stem in primary_basis_map):
                    u_prin, v_prin = primary_basis_map[stem]
                    if isinstance(u_prin, torch.Tensor) and u_prin.shape[0] == d_out:
                        proj_u = torch.matmul(u_prin, torch.matmul(u_prin.t(), b_f32))
                        b_f32 = b_f32 - float(orth_strength) * proj_u
                        modified_pair = True
                    if isinstance(v_prin, torch.Tensor) and v_prin.shape[0] == d_in and (not is_turbo):
                        proj_v = torch.matmul(torch.matmul(a_f32, v_prin), v_prin.t())
                        a_f32 = a_f32 - (float(orth_strength) * 0.55) * proj_v
                        modified_pair = True
                if (not is_turbo) or is_primary:
                    qb, rb = torch.linalg.qr(b_f32, mode='reduced')
                    qa, ra = torch.linalg.qr(a_f32.t(), mode='reduced')
                    core = torch.matmul(rb, ra.t())
                    u_c, s_vals, vh_c = torch.linalg.svd(core, full_matrices=False)
                    s_max = float(s_vals[0].item()) if s_vals.numel() > 0 else 0.0
                    if s_max > 1e-8:
                        if isinstance(primary_basis_map, dict) and (is_primary or stem not in primary_basis_map):
                            top_k = max(1, min(16, int((s_vals >= 0.22 * s_max).sum().item())))
                            u_p = torch.matmul(qb, u_c[:, :top_k]).detach()
                            v_p = torch.matmul(qa, vh_c[:top_k, :].t()).detach()
                            primary_basis_map[stem] = (u_p, v_p)
                        if not is_turbo and float(tail_threshold) > 0.0:
                            keep_m = s_vals >= (float(tail_threshold) * s_max)
                            if not bool(keep_m.any()):
                                keep_m[0] = True
                            if not bool(keep_m.all()):
                                e_orig = float(torch.linalg.norm(s_vals).item())
                                s_clean = torch.where(keep_m, s_vals, torch.zeros_like(s_vals))
                                e_clean = float(torch.linalg.norm(s_clean).item())
                                if e_clean > 1e-8 and e_orig > e_clean:
                                    s_clean = s_clean * (e_orig / e_clean)
                                sqrt_s = torch.sqrt(torch.clamp(s_clean, min=0.0))
                                b_f32 = torch.matmul(qb, u_c) * sqrt_s.unsqueeze(0)
                                a_f32 = sqrt_s.unsqueeze(1) * torch.matmul(vh_c, qa.t())
                                modified_pair = True
                if modified_pair:
                    out_sd[k_down] = a_f32.to(device=orig_dev, dtype=orig_dt)
                    out_sd[k_up] = b_f32.to(device=orig_dev, dtype=orig_dt)
                    processed_pairs += 1
    except Exception:
        return lora_sd
    if cache_id and processed_pairs > 0 and primary_basis_map is None:
        if len(_PRISM_IMAGE_LORA_CACHE) >= 12:
            _PRISM_IMAGE_LORA_CACHE.pop(next(iter(_PRISM_IMAGE_LORA_CACHE)), None)
        _PRISM_IMAGE_LORA_CACHE[cache_id] = out_sd
    return out_sd


def _strip_crossbase_dora_scale_for_unet(lora_sd: dict, unet_name: str = '', is_stacked_multi: bool = False) -> dict:
    if not isinstance(lora_sd, dict) or not lora_sd:
        return lora_sd
    has_dora = any(str(k).lower().endswith('.dora_scale') for k in lora_sd.keys())
    if not has_dora:
        return lora_sd
    u_low = str(unet_name or '').lower()
    cross_or_quant_tokens = (
        'int8', 'convrot', 'fp8', 'fp4', 'nf4', 'turbo', 'schnell', 'lightning', 'dmd2', 'hyper',
        'lustify', 'juggernaut', 'realvis', 'wai', 'illustrious', 'pony', 'noob', 'prism', 'merged', 'baked',
    )
    if is_stacked_multi or any(tok in u_low for tok in cross_or_quant_tokens):
        return {k: v for k, v in lora_sd.items() if not str(k).lower().endswith('.dora_scale')}
    return lora_sd


def _cap_stacked_image_lora_headroom(ordered_loras: list, is_baked_turbo: bool = False, unet_name: str = '') -> list:
    if not isinstance(ordered_loras, list) or len(ordered_loras) < 2:
        return list(ordered_loras or [])
    active_Flags = [
        isinstance(it, (list, tuple)) and len(it) >= 2 and it[0] and str(it[0]) != 'None' and float(it[1]) > 1e-05
        for it in ordered_loras
    ]
    if sum(1 for f in active_Flags if f) < 2:
        return list(ordered_loras)
    u_low = str(unet_name or '').lower()
    is_rich_ft = any(ft in u_low for ft in ('lustify', 'juggernaut', 'realvis', 'snofs', 'wai', 'cyberrealistic'))
    max_pos_budget = 1.05 if is_baked_turbo else (1.15 if is_rich_ft else 1.30)
    char_used = 0.0
    sec_used = 0.0
    role_flags = []
    for it, act in zip(ordered_loras, active_Flags):
        bn_i = os.path.basename(str(it[0] or '')).lower()
        is_slider_i = bool(act and any(sk in bn_i for sk in ('slider', 'action_speed', 'motion_speed', 'detail_slider', 'age_slider')))
        is_ch = bool(act and (not is_slider_i) and inspect_image_lora_role_and_trigger(it[0])['is_character_lora'])
        role_flags.append((is_ch, is_slider_i))
        if act and (not is_slider_i):
            if is_ch:
                char_used += float(it[1])
            else:
                sec_used += float(it[1])
    total_pos = char_used + sec_used
    if total_pos <= max_pos_budget or sec_used <= 1e-05:
        return list(ordered_loras)
    rem_sec = max(0.22, max_pos_budget - min(0.82, char_used)) if char_used > 0.0 else max_pos_budget
    sec_scale = min(1.0, rem_sec / max(1e-05, sec_used))
    if sec_scale >= 0.995:
        return list(ordered_loras)
    out_scaled = []
    for it, act, (is_ch, is_slider_i) in zip(ordered_loras, active_Flags, role_flags):
        if act and (not is_ch) and (not is_slider_i):
            m_new = round(float(it[1]) * sec_scale, 4)
            c_old = float(it[2]) if len(it) >= 3 else float(it[1])
            c_new = round(c_old * sec_scale, 4)
            out_scaled.append((it[0], m_new, c_new))
        else:
            out_scaled.append(it)
    print(f'[EZ-03-LORA-HEADROOM] 🎚️ Balanced stacked Image LoRAs ({total_pos:.2f} -> {char_used + sec_used * sec_scale:.2f}; Character & Slider LoRAs 100% untouched) for "{os.path.basename(str(unet_name))}".')
    return out_scaled


def load_and_split_image_models_with_loras(unet_name: str, clip_name: str, clip_type_str: str, vae_name: str, stop_at_clip_layer: int, sampling_mode: str, width: int, height: int, style_loras: list, turbo_lora_name: str, turbo_strength: float, positive_text: str, negative_text: str, tier_profile: dict=None):
    _ensure_int8_convrot_quant_compat(tier_profile)
    _ensure_anima_29b_blocks_and_lora_compat()
    if hasattr(comfy.model_management, 'soft_empty_cache'):
        comfy.model_management.soft_empty_cache()
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    if not unet_name or unet_name == 'None' or _is_non_unet_or_video_only_for_image(unet_name):
        valid_img_unets = [u for u in list_dynamic_image_models() if u and u != 'None']
        krea_first = [u for u in valid_img_unets if 'krea' in os.path.basename(u).lower()] or valid_img_unets
        if krea_first:
            print(f'[EZ-03-SELF-HEAL] 🛡️ Ogiltig Bild-UNet "{unet_name}" (t.ex. Qwen3-VL/CLIP) -> Väljer automatiskt Krea 2 UNet: {krea_first[0]}')
            unet_name = krea_first[0]
    ckpt_only_path = folder_paths.get_full_path('checkpoints', unet_name) if unet_name and unet_name != 'None' else None
    unet_path = (folder_paths.get_full_path('diffusion_models', unet_name) or folder_paths.get_full_path('unet', unet_name) or ckpt_only_path) if unet_name and unet_name != 'None' else None
    if (not unet_path) and unet_name and unet_name != 'None':
        try:
            from .engine_ez_10_cinematrix_civitai_controller import ensure_hardware_optimal_asset_local
            unet_name = ensure_hardware_optimal_asset_local(unet_name, folder_category='diffusion_models', expected_modality='IMAGE', allow_explicit_gguf=False)
            ckpt_only_path = folder_paths.get_full_path('checkpoints', unet_name)
            unet_path = folder_paths.get_full_path('diffusion_models', unet_name) or folder_paths.get_full_path('unet', unet_name) or ckpt_only_path
        except Exception:
            pass
    unet_low = str(unet_name or '').lower()
    resolved_arch_tag = _resolve_canonical_image_arch_tag(unet_name, clip_type_str, unet_path=str(unet_path or ''))
    (is_pony_arch, is_illustrious_arch, _is_sdxl_base_arch, is_sdxl_family) = _classify_image_unet_architecture(unet_name, clip_type_str, unet_path=str(unet_path or ''))
    if resolved_arch_tag in ('illustrious', 'pony', 'sdxl'):
        is_sdxl_family = True
    is_flux_arch = (resolved_arch_tag == 'flux')
    is_moss_arch = (resolved_arch_tag == 'moss_image')
    is_minimax_img_arch = (resolved_arch_tag == 'minimax_image')
    is_anima_arch = (resolved_arch_tag == 'anima')
    is_flux_dedistilled = bool(is_flux_arch and _is_flux_dedistilled_unet(unet_name, unet_path=str(unet_path or '')))
    is_flux_schnell = bool(is_flux_arch and (not is_flux_dedistilled) and 'schnell' in unet_low)
    is_anima_baked_turbo = bool(is_anima_arch and (_is_baked_krea2_turbo_unet(unet_name, unet_path=str(unet_path or '')) or any((tk in unet_low for tk in ('turbo', 'lightning', '4step', '8step', 'distill')))))
    ct_low = resolved_arch_tag if resolved_arch_tag in ('krea2', 'flux', 'moss_image', 'minimax_image', 'anima', 'qwen_image', 'illustrious', 'pony', 'sdxl') else str(clip_type_str or 'krea2').strip().lower()
    is_baked_krea_turbo = (not is_sdxl_family) and (not is_moss_arch) and (not is_minimax_img_arch) and (not is_anima_arch) and (not is_flux_dedistilled) and _is_baked_krea2_turbo_unet(unet_name, unet_path=str(unet_path or ''))
    base_model = None
    embedded_clip = None
    embedded_vae = None
    if is_sdxl_family or (is_flux_arch and ckpt_only_path and str(unet_path) == str(ckpt_only_path)):
        try:
            ckpt_out = comfy.sd.load_checkpoint_guess_config(unet_path, output_vae=True, output_clip=True, embedding_directory=folder_paths.get_folder_paths('embeddings'))
            if isinstance(ckpt_out, (tuple, list)) and len(ckpt_out) >= 3 and (ckpt_out[0] is not None):
                (base_model, embedded_clip, embedded_vae) = (ckpt_out[0], ckpt_out[1], ckpt_out[2])
        except Exception:
            base_model = None
    if base_model is None:
        if resolved_arch_tag == 'krea2':
            print(f"[EZ-KREA2-03] 🧬 Active Architecture: KREA 2 (UNet: {os.path.basename(str(unet_name))} | TE: {os.path.basename(str(clip_name))} [Krea2TEModel_] | VAE: {os.path.basename(str(vae_name))}) — Note: ComfyUI logs 'model_type FLUX' internally because Krea 2 shares the 19/38 MMDiT block structure.")
        elif is_anima_arch:
            print(f"[EZ-03-ANIMA] 🧬 Active Architecture: ANIMA Cosmos-DiT + LLMAdapter (UNet: {os.path.basename(str(unet_name))} | TE: Qwen3-0.6B-Base | VAE: 16ch Qwen/Wan21 VAE | 5D Wan21 Latent • Flow Shift 3.0)")
        elif is_moss_arch:
            print(f"[EZ-03-MOSS-IMAGE] 🧬 Active Architecture: MOSS-IMAGE 5B DiT (UNet: {os.path.basename(str(unet_name))} | TE: Qwen3.5-9B [CLIPType.MOSS_IMAGE] | VAE: FLUX.2 VAE | AuraFlow Shift 5.0 + SLG Layer 22)")
        elif is_minimax_img_arch:
            print(f"[EZ-03-MINIMAX-IMAGE] 🧬 Active Architecture: MINIMAX-H3 IMAGE 4D 24ch DiT (UNet: {os.path.basename(str(unet_name))} | TE: Qwen3-VL-32B [CLIPType.MINIMAX] | VAE: 24ch Image VAE | Native 6-Step CFG 1.0)")
        elif is_flux_arch:
            flux_sub = 'Dedistilled/Chroma Real-CFG' if is_flux_dedistilled else ('Schnell 4-Step' if is_flux_schnell else 'Dev')
            print(f"[EZ-03-FLUX-AUTO] 🧬 Active Architecture: FLUX.1 ({flux_sub} | UNet: {os.path.basename(str(unet_name))})")
        base_model = _load_diffusion_model_convrot_safe(unet_path, tier_profile=tier_profile)
    truth_arch = _detect_loaded_model_arch_truth(base_model, unet_name, resolved_arch_tag)
    if truth_arch != resolved_arch_tag:
        loaded_cls_name = type(getattr(base_model, 'model', base_model)).__name__
        print(f'[EZ-03-ARCH-TRUTH] 🛡️ Korrigerar arkitektur "{resolved_arch_tag}" -> "{truth_arch}" baserat på laddad ComfyUI-modellklass ({loaded_cls_name}) för "{os.path.basename(str(unet_name))}"!')
        resolved_arch_tag = truth_arch
        is_illustrious_arch = (resolved_arch_tag == 'illustrious')
        is_pony_arch = (resolved_arch_tag == 'pony')
        is_sdxl_family = resolved_arch_tag in ('illustrious', 'pony', 'sdxl')
        is_flux_arch = (resolved_arch_tag == 'flux')
        is_moss_arch = (resolved_arch_tag == 'moss_image')
        is_minimax_img_arch = (resolved_arch_tag == 'minimax_image')
        is_anima_arch = (resolved_arch_tag == 'anima')
        is_flux_dedistilled = bool(is_flux_arch and _is_flux_dedistilled_unet(unet_name, unet_path=str(unet_path or '')))
        is_flux_schnell = bool(is_flux_arch and (not is_flux_dedistilled) and 'schnell' in unet_low)
        is_anima_baked_turbo = bool(is_anima_arch and (_is_baked_krea2_turbo_unet(unet_name, unet_path=str(unet_path or '')) or any((tk in unet_low for tk in ('turbo', 'lightning', '4step', '8step', 'distill')))))
        ct_low = resolved_arch_tag
        is_baked_krea_turbo = (not is_sdxl_family) and (not is_moss_arch) and (not is_minimax_img_arch) and (not is_anima_arch) and (not is_flux_dedistilled) and _is_baked_krea2_turbo_unet(unet_name, unet_path=str(unet_path or ''))
        if is_sdxl_family and embedded_clip is None and unet_path:
            try:
                ckpt_retry = comfy.sd.load_checkpoint_guess_config(unet_path, output_vae=True, output_clip=True, embedding_directory=folder_paths.get_folder_paths('embeddings'))
                if isinstance(ckpt_retry, (tuple, list)) and len(ckpt_retry) >= 3 and (ckpt_retry[0] is not None):
                    (base_model, embedded_clip, embedded_vae) = (ckpt_retry[0], ckpt_retry[1], ckpt_retry[2])
                    print(f'[EZ-03-ARCH-TRUTH] 🧬 Extraherade inbakad SDXL Dual CLIP & VAE direkt från "{os.path.basename(str(unet_name))}"!')
            except Exception:
                pass
    clip_low = str(clip_name or '').lower()
    if is_anima_arch and (not clip_name or clip_name == 'None' or not any((ak in clip_low for ak in ('qwen_3_06b', 'qwen3_06b', 'qwen_3_0.6b', 'qwen3-0.6b', 'qwen3_0.6b', '06b_base', '0.6b', 'anima'))) or any((bk in clip_low for bk in ('32b', '9b', 't5xxl', 'umt5', 'clip_l', 'clip_g', 'sdxl', 'pony', 'illustrious')))):
        all_img_clips = [c for c in list_dynamic_clip_encoders() if c and c != 'None']
        anima_clips = sorted(
            [c for c in all_img_clips if any((ak in c.lower() for ak in ('qwen_3_06b', 'qwen3_06b', 'qwen_3_0.6b', 'qwen3-0.6b', 'qwen3_0.6b', '06b_base', '0.6b', 'anima'))) and '32b' not in c.lower() and '9b' not in c.lower()],
            key=lambda x: (0 if 'qwen_3_06b_base' in x.lower() else (1 if '06b' in x.lower() or '0.6b' in x.lower() else 2), len(x)),
        )
        if anima_clips:
            print(f'[EZ-03-ANIMA] 🛡️ Byter felkopplad CLIP "{clip_name}" -> Anima Qwen3-0.6B-Base Text Encoder: {anima_clips[0]}')
            clip_name = anima_clips[0]
            clip_low = str(clip_name or '').lower()
    elif is_moss_arch and (not clip_name or clip_name == 'None' or not any((mk in clip_low for mk in ('qwen3.5', 'qwen3_5', 'qwen_3.5', 'qwen-3.5', '9b', 'moss')))):
        all_img_clips = [c for c in list_dynamic_clip_encoders() if c and c != 'None']
        moss_clips = sorted(
            [c for c in all_img_clips if any((mk in c.lower() for mk in ('qwen3.5', 'qwen3_5', 'qwen_3.5', 'qwen-3.5', '9b', 'moss'))) and '32b' not in c.lower() and '4b' not in c.lower()],
            key=lambda x: (0 if '9b' in x.lower() else 1, len(x)),
        )
        if moss_clips:
            print(f'[EZ-03-MOSS-IMAGE] 🛡️ Byter felkopplad CLIP "{clip_name}" -> MOSS-Image Qwen3.5-9B Text Encoder: {moss_clips[0]}')
            clip_name = moss_clips[0]
            clip_low = str(clip_name or '').lower()
    elif is_minimax_img_arch and (not clip_name or clip_name == 'None' or not any((mk in clip_low for mk in ('32b', 'minimax_h3', 'minimax', 'qwen3vl', 'qwen3_vl', 'qwen3-vl'))) or '4b' in clip_low or '9b' in clip_low):
        all_img_clips = [c for c in list_dynamic_clip_encoders() if c and c != 'None']
        mm_clips = sorted(
            [c for c in all_img_clips if any((mk in c.lower() for mk in ('32b', 'minimax_h3', 'minimax'))) and '4b' not in c.lower() and '9b' not in c.lower()],
            key=lambda x: (0 if 'nvfp4' in x.lower() else (1 if 'fp8' in x.lower() else 2), len(x)),
        )
        if mm_clips:
            print(f'[EZ-03-MINIMAX-IMAGE] 🛡️ Byter felkopplad CLIP "{clip_name}" -> MiniMax-H3 Qwen3-VL-32B Text Encoder: {mm_clips[0]}')
            clip_name = mm_clips[0]
            clip_low = str(clip_name or '').lower()
    elif ct_low in ('krea2', 'qwen_image') and (not clip_name or clip_name == 'None' or any((bk in clip_low for bk in ('32b', '9b', 'qwen3.5', 'qwen3_5', 'qwen_3.5', 'qwen-3.5', 'moss', '06b', '0.6b', 'anima', 'minimax_h3', 'minimax', 't5xxl', 'umt5', 'clip_l', 'clip_g', 'sdxl', 'pony', 'illustrious')))):
        all_img_clips = [c for c in list_dynamic_clip_encoders() if c and c != 'None']
        krea_4b_clips = [c for c in all_img_clips if any((k in c.lower() for k in ('4b', 'krea2', 'abliteratedcomfyui', 'qwen3vl_4b'))) and '32b' not in c.lower() and '9b' not in c.lower()]
        if krea_4b_clips:
            print(f'[EZ-03-SELF-HEAL] 🛡️ Byter felkopplad CLIP "{clip_name}" -> Krea 2 4B Text Encoder: {krea_4b_clips[0]}')
            clip_name = krea_4b_clips[0]
            clip_low = str(clip_name or '').lower()
    if is_sdxl_family and embedded_clip is not None:
        print(f'[EZ-03-{resolved_arch_tag.upper()}] 🧬 Använder inbakad Dual CLIP-L/G direkt från checkpoint: {os.path.basename(str(unet_name))}')
        clip_target = embedded_clip
    elif is_sdxl_family:
        sdxl_clip_paths = _resolve_sdxl_dual_clip_paths(clip_name)
        if len(sdxl_clip_paths) >= 2:
            print(f'[EZ-03-{resolved_arch_tag.upper()}] 🧬 Laddar fristående SDXL Dual CLIP-L/G: {[os.path.basename(p) for p in sdxl_clip_paths]}')
            clip_target = comfy.sd.load_clip(ckpt_paths=sdxl_clip_paths, embedding_directory=folder_paths.get_folder_paths('embeddings'), clip_type=comfy.sd.CLIPType.STABLE_DIFFUSION)
        else:
            raise ValueError(
                f'[EZ-03-SDXL-CLIP-GUARD] "{os.path.basename(str(unet_name))}" är en SDXL/Illustrious-modell (INTE Anima/DiT) utan inbakad Dual CLIP-L/G i filen, och inga clip_l + clip_g hittades i text_encoders/. '
                f'Lägg hela SDXL-checkpointen (med inbakad CLIP+VAE) i checkpoints/ eller installera clip_l.safetensors + clip_g.safetensors i text_encoders/.'
            )
    elif is_flux_arch and embedded_clip is not None:
        print(f'[EZ-03-FLUX-AUTO] 🧬 Använder inbakad Dual CLIP (CLIP-L + T5) direkt från Flux-checkpoint: {os.path.basename(str(unet_name))}')
        clip_target = embedded_clip
    elif is_flux_arch:
        flux_clip_paths = _resolve_flux_dual_clip_paths(clip_name)
        print(f"[EZ-03-FLUX-AUTO] 🧬 Laddar Flux Text Encoder(s): {[os.path.basename(p) for p in flux_clip_paths]}")
        clip_target = comfy.sd.load_clip(ckpt_paths=flux_clip_paths, embedding_directory=folder_paths.get_folder_paths('embeddings'), clip_type=getattr(comfy.sd.CLIPType, 'FLUX', comfy.sd.CLIPType.STABLE_DIFFUSION))
    else:
        clip_path = folder_paths.get_full_path('text_encoders', clip_name) or folder_paths.get_full_path('clip', clip_name)
        if (not clip_path) and clip_name and clip_name != 'None':
            try:
                from .engine_ez_10_cinematrix_civitai_controller import ensure_hardware_optimal_asset_local
                clip_name = ensure_hardware_optimal_asset_local(clip_name, folder_category='text_encoders', expected_modality='IMAGE', allow_explicit_gguf=False)
                clip_path = folder_paths.get_full_path('text_encoders', clip_name) or folder_paths.get_full_path('clip', clip_name)
            except Exception:
                pass
        krea2_native_key = 'KREA2' if hasattr(comfy.sd.CLIPType, 'KREA2') else 'FLUX'
        moss_native_key = 'MOSS_IMAGE' if hasattr(comfy.sd.CLIPType, 'MOSS_IMAGE') else ('QWEN_IMAGE' if hasattr(comfy.sd.CLIPType, 'QWEN_IMAGE') else 'FLUX')
        minimax_native_key = 'MINIMAX_H3' if hasattr(comfy.sd.CLIPType, 'MINIMAX_H3') else ('MINIMAX' if hasattr(comfy.sd.CLIPType, 'MINIMAX') else ('QWEN_IMAGE' if hasattr(comfy.sd.CLIPType, 'QWEN_IMAGE') else 'FLUX'))
        anima_native_key = 'ANIMA' if hasattr(comfy.sd.CLIPType, 'ANIMA') else 'STABLE_DIFFUSION'
        if is_moss_arch and not hasattr(comfy.sd.CLIPType, 'MOSS_IMAGE'):
            print('[EZ-03-MOSS-IMAGE] ⚠️ CLIPType.MOSS_IMAGE saknas i denna ComfyUI-version (kräver ComfyUI >= v0.42.0) — använder fallback CLIPType.')
        clip_alias_map = {'KREA2': krea2_native_key, 'ANIMA': anima_native_key, 'MOSS_IMAGE': moss_native_key, 'MINIMAX_IMAGE': minimax_native_key, 'MINIMAX_H3_IMAGE': minimax_native_key, 'FLUX': 'FLUX', 'SDXL': 'STABLE_DIFFUSION', 'PONY': 'STABLE_DIFFUSION', 'ILLUSTRIOUS': 'STABLE_DIFFUSION', 'SD3': 'SD3', 'QWEN_IMAGE': 'QWEN_IMAGE', 'STABLE_DIFFUSION': 'STABLE_DIFFUSION'}
        mapped_clip_key = clip_alias_map.get(ct_low.upper(), ct_low.upper() or krea2_native_key)
        resolved_clip_type = getattr(comfy.sd.CLIPType, mapped_clip_key, getattr(comfy.sd.CLIPType, krea2_native_key, comfy.sd.CLIPType.STABLE_DIFFUSION))
        clip_target = comfy.sd.load_clip(ckpt_paths=[clip_path], embedding_directory=folder_paths.get_folder_paths('embeddings'), clip_type=resolved_clip_type)
    eff_clip_layer = -2 if (is_pony_arch or is_illustrious_arch) and int(stop_at_clip_layer) == -1 else int(stop_at_clip_layer)
    if eff_clip_layer < -1 and (is_sdxl_family or ct_low in ('stable_diffusion', 'sdxl', 'pony', 'illustrious')):
        clip_target = clip_target.clone()
        clip_target.clip_layer(eff_clip_layer)
    vae_low = str(vae_name or '').lower()
    image_vae = None
    if is_sdxl_family and (not vae_name or vae_name == 'None' or any((vk in vae_low for vk in ('qwen', 'krea', 'ae.safetensors', 'ae.sft', 'flux', 'minimax', 'h3', 'video_vae', 'audio_vae', 'wan', 'hunyuan')))):
        sdxl_vaes = [v for v in list_dynamic_vaes() if v and v != 'None' and any((sk in v.lower() for sk in ('sdxl', 'pony', 'illustrious')))]
        if embedded_vae is not None:
            print(f'[EZ-03-{resolved_arch_tag.upper()}] 🎨 Använder inbakad 4ch {resolved_arch_tag.upper()}-VAE direkt från checkpoint: {os.path.basename(str(unet_name))}')
            image_vae = embedded_vae
        elif sdxl_vaes:
            print(f'[EZ-03-{resolved_arch_tag.upper()}] 🛡️ Byter 16ch Krea/Flux-VAE "{vae_name}" -> 4ch SDXL-VAE: {sdxl_vaes[0]}')
            vae_name = sdxl_vaes[0]
            vae_low = str(vae_name or '').lower()
    elif is_anima_arch and (not vae_name or vae_name == 'None' or not any((ak in vae_low for ak in ('qwen_image_vae', 'qwen-image-vae', 'wan_2.1_vae', 'wan2.1_vae', 'wan_2_1_vae', 'anima_vae', 'anima-vae')))):
        all_vaes = [v for v in list_dynamic_vaes() if v and v != 'None']
        anima_vaes = sorted(
            [v for v in all_vaes if any((ak in v.lower() for ak in ('qwen_image_vae', 'qwen-image-vae', 'wan_2.1_vae', 'wan2.1_vae', 'wan_2_1_vae', 'anima_vae', 'anima-vae'))) and not any((bk in v.lower() for bk in ('minimax', 'audio_vae', 'sdxl', 'pony', 'illustrious', 'flux2')))],
            key=lambda x: (0 if 'qwen_image_vae' in x.lower() else (1 if 'wan_2.1_vae' in x.lower() or 'wan2.1_vae' in x.lower() else 2), len(x)),
        )
        if anima_vaes and vae_name != anima_vaes[0]:
            print(f'[EZ-03-ANIMA] 🛡️ Byter VAE "{vae_name}" -> Anima 16ch Qwen/Wan21 VAE: {anima_vaes[0]}')
            vae_name = anima_vaes[0]
            vae_low = str(vae_name or '').lower()
    elif is_moss_arch and (not vae_name or vae_name == 'None' or not any((mk in vae_low for mk in ('flux2-vae', 'flux2_vae', 'flux2', 'moss')))):
        all_vaes = [v for v in list_dynamic_vaes() if v and v != 'None']
        flux2_vaes = sorted(
            [v for v in all_vaes if any((mk in v.lower() for mk in ('flux2-vae', 'flux2_vae', 'flux2', 'moss_vae'))) and not any((bk in v.lower() for bk in ('minimax', 'video_vae', 'audio_vae', 'sdxl', 'pony', 'illustrious')))],
            key=lambda x: (0 if 'flux2-vae' in x.lower() or 'flux2_vae' in x.lower() else 1, len(x)),
        )
        fallback_ae = [v for v in all_vaes if os.path.basename(v).lower() in ('ae.safetensors', 'ae.sft')]
        chosen_moss_vaes = flux2_vaes or fallback_ae
        if chosen_moss_vaes and vae_name != chosen_moss_vaes[0]:
            print(f'[EZ-03-MOSS-IMAGE] 🛡️ Byter VAE "{vae_name}" -> MOSS-Image FLUX.2 VAE: {chosen_moss_vaes[0]}')
            vae_name = chosen_moss_vaes[0]
            vae_low = str(vae_name or '').lower()
    elif is_minimax_img_arch and (not vae_name or vae_name == 'None' or not (('minimax' in vae_low or 'h3' in vae_low) and ('image' in vae_low or 'video' in vae_low))):
        all_vaes = [v for v in list_dynamic_vaes() if v and v != 'None']
        mm_img_vaes = sorted(
            [v for v in all_vaes if ('minimax' in v.lower() or 'h3' in v.lower()) and 'image' in v.lower() and 'audio' not in v.lower()],
            key=lambda x: (0 if 'fp16' in x.lower() else 1, len(x)),
        )
        mm_vid_vaes = sorted(
            [v for v in all_vaes if ('minimax' in v.lower() or 'h3' in v.lower()) and 'video' in v.lower() and 'audio' not in v.lower()],
            key=lambda x: (0 if 'fp16' in x.lower() else 1, len(x)),
        )
        chosen_mm_vaes = mm_img_vaes or mm_vid_vaes
        if chosen_mm_vaes and vae_name != chosen_mm_vaes[0]:
            print(f'[EZ-03-MINIMAX-IMAGE] 🛡️ Byter VAE "{vae_name}" -> MiniMax-H3 24ch Image VAE: {chosen_mm_vaes[0]}')
            vae_name = chosen_mm_vaes[0]
            vae_low = str(vae_name or '').lower()
    elif is_flux_arch and (not vae_name or vae_name == 'None' or any((vk in vae_low for vk in ('qwen_image_vae', 'krea', 'minimax', 'h3', 'video_vae', 'audio_vae', 'hunyuan', 'sdxl', 'pony', 'illustrious')))):
        all_vaes = [v for v in list_dynamic_vaes() if v and v != 'None']
        flux_vaes = sorted(
            [v for v in all_vaes if (os.path.basename(v).lower() in ('ae.safetensors', 'ae.sft') or 'flux_vae' in v.lower() or 'flux' in v.lower()) and not any((vk in v.lower() for vk in ('minimax', 'video_vae', 'audio_vae', 'sdxl', 'pony', 'illustrious')))],
            key=lambda x: (0 if os.path.basename(x).lower() in ('ae.safetensors', 'ae.sft') else 1, len(x)),
        )
        if embedded_vae is not None:
            print(f'[EZ-03-FLUX-AUTO] 🎨 Använder inbakad 16ch Flux-VAE direkt från checkpoint: {os.path.basename(str(unet_name))}')
            image_vae = embedded_vae
        elif flux_vaes:
            print(f'[EZ-03-FLUX-AUTO] 🛡️ Byter "{vae_name}" -> 16ch Flux VAE: {flux_vaes[0]}')
            vae_name = flux_vaes[0]
            vae_low = str(vae_name or '').lower()
    elif any((vk in vae_low for vk in ('minimax', 'h3', 'video_vae', 'audio_vae', 'hunyuan_video', '_ez_hadamard_v2_fp16_vae', '_ez_fp16_vae_cache', 'sdxl', 'pony', 'illustrious'))) or (resolved_arch_tag == 'krea2' and ('flux_vae' in vae_low or os.path.basename(vae_low) in ('ae.safetensors', 'ae.sft'))) or not vae_name or vae_name == 'None':
        all_vaes = [v for v in list_dynamic_vaes() if v and v != 'None']
        krea_qwen_vaes = [v for v in all_vaes if ('qwen_image_vae' in v.lower() or 'krea' in v.lower()) and not any((vk in v.lower() for vk in ('minimax', 'video_vae', 'audio_vae', 'sdxl', 'pony', 'illustrious')))]
        fallback_16ch = [v for v in all_vaes if (os.path.basename(v).lower() in ('ae.safetensors', 'ae.sft') or 'flux_vae' in v.lower()) and not any((vk in v.lower() for vk in ('minimax', 'video_vae', 'audio_vae', 'sdxl', 'pony', 'illustrious')))]
        chosen_krea_vaes = krea_qwen_vaes or fallback_16ch
        if chosen_krea_vaes and vae_name != chosen_krea_vaes[0]:
            print(f'[EZ-03-SELF-HEAL] 🛡️ Byter felkopplad VAE "{vae_name}" -> 16ch Krea2/Qwen Image-VAE: {chosen_krea_vaes[0]}')
            vae_name = chosen_krea_vaes[0]
    if image_vae is None:
        vae_path = folder_paths.get_full_path('vae', vae_name)
        if (not vae_path) and vae_name and vae_name != 'None':
            try:
                from .engine_ez_10_cinematrix_civitai_controller import ensure_hardware_optimal_asset_local
                vae_name = ensure_hardware_optimal_asset_local(vae_name, folder_category='vae', expected_modality='IMAGE', allow_explicit_gguf=False)
                vae_path = folder_paths.get_full_path('vae', vae_name)
            except Exception:
                pass
        loaded_vae = comfy.utils.load_torch_file(vae_path, return_metadata=True)
        (vae_sd, vae_meta) = loaded_vae if isinstance(loaded_vae, tuple) and len(loaded_vae) == 2 else (loaded_vae, None)
        try:
            image_vae = comfy.sd.VAE(sd=vae_sd, metadata=vae_meta)
        except TypeError:
            image_vae = comfy.sd.VAE(sd=vae_sd)
    patched_model = base_model
    patched_clip = clip_target
    sdxl_lora_tokens = ('pony', 'pdxl', 'illustrious', 'ilxl', 'il-noob', 'il_noob', 'lora-ilxl', 'noobai', 'sdxl', 'dmd2', 'sdxl_lightning', 'wai_nsfw', 'wainsfw', 'flatline', 'bring_back_flat', 'anime_screencap')
    dit_lora_tokens = ('krea', 'qwen', 'flux', 'snofs', 'moss', 'anima')
    krea_only_tokens = ('krea', 'snofs', 'raw_to_turbo', 'qwen_image', 'qwen-image')
    non_flux_dit_tokens = ('krea', 'snofs', 'raw_to_turbo', 'qwen_image', 'qwen-image', 'moss', 'auraflow', 'minimax', 'lodestone', 'h3')
    flux_turbo_only_tokens = ('flux_turbo', 'flux-turbo', 'flux.1-turbo', 'hyper-flux', 'hyper_flux')
    non_moss_lora_tokens = ('krea', 'snofs', 'raw_to_turbo', 'qwen_image', 'qwen-image', 'flux', 'chroma', 'schnell', 'sdxl', 'pony', 'illustrious', 'ilxl', 'dmd2', 'minimax', 'anima')
    non_minimax_img_lora_tokens = ('krea', 'snofs', 'raw_to_turbo', 'qwen_image', 'qwen-image', 'flux', 'chroma', 'schnell', 'sdxl', 'pony', 'illustrious', 'ilxl', 'dmd2', 'moss', 'anima')
    non_anima_lora_tokens = ('krea', 'snofs', 'raw_to_turbo', 'qwen_image', 'qwen-image', 'flux', 'chroma', 'schnell', 'sdxl', 'pony', 'illustrious', 'ilxl', 'dmd2', 'moss', 'minimax')
    lora_ram_cache = globals().setdefault('_EZ_LORA_SD_RAM_CACHE', {})
    ordered_style_loras = sorted(
        list(style_loras or []),
        key=lambda item: (0 if (isinstance(item, (list, tuple)) and len(item) >= 1 and inspect_image_lora_role_and_trigger(item[0])['is_character_lora']) else 1),
    )
    ordered_style_loras = _cap_stacked_image_lora_headroom(ordered_style_loras, is_baked_turbo=is_baked_krea_turbo, unet_name=unet_name)
    active_lora_total_03 = sum(
        1 for it in ordered_style_loras
        if isinstance(it, (list, tuple)) and len(it) >= 2 and it[0] and str(it[0]) != 'None' and (abs(float(it[1])) > 1e-05 or abs(float(it[2]) if len(it) >= 3 else float(it[1])) > 1e-05)
    )
    prism_img_basis: dict = {}
    applied_style_count = 0
    for lora_entry in ordered_style_loras:
        if not isinstance(lora_entry, (list, tuple)) or len(lora_entry) < 2:
            continue
        lora_file = lora_entry[0]
        m_str = float(lora_entry[1])
        c_str = float(lora_entry[2]) if len(lora_entry) >= 3 else m_str
        if lora_file and lora_file != 'None' and (abs(m_str) > 1e-05 or abs(c_str) > 1e-05):
            l_low = str(lora_file).lower()
            is_moss_dmd_style = bool(is_moss_arch and ('moss' in l_low or 'lodestone' in l_low) and not any(st in l_low for st in ('sdxl', 'pony', 'illustrious', 'ilxl', 'noobai')))
            if is_sdxl_family and (any((kk in l_low for kk in ('krea', 'qwen', 'flux', 'snofs', 'moss'))) or _is_anima_name(l_low)):
                print(f'[EZ-03-{resolved_arch_tag.upper()}] 🛡️ Ignorerar DiT-LoRA "{lora_file}" vid körning av {resolved_arch_tag.upper()}.')
                continue
            if not is_sdxl_family and (not is_moss_dmd_style) and any((sk in l_low for sk in sdxl_lora_tokens)):
                print(f'[EZ-03-{resolved_arch_tag.upper()}] 🛡️ Ignorerar SDXL/Pony/Illustrious-LoRA "{lora_file}" vid körning av {resolved_arch_tag.upper()}.')
                continue
            if is_flux_arch and (any((kt in l_low for kt in non_flux_dit_tokens)) or _is_anima_name(l_low)):
                print(f'[EZ-03-FLUX-AUTO] 🛡️ Ignorerar inkompatibel Krea2/MOSS/Qwen/MiniMax/Anima-LoRA "{lora_file}" vid körning av Flux.1.')
                continue
            if is_moss_arch and (not is_moss_dmd_style) and ('moss' not in l_low) and (any((nt in l_low for nt in non_moss_lora_tokens if nt != 'anima')) or _is_anima_name(l_low)):
                print(f'[EZ-03-MOSS-IMAGE] 🛡️ Ignorerar inkompatibel LoRA "{lora_file}" vid körning av MOSS-Image.')
                continue
            if is_minimax_img_arch and ('minimax' not in l_low and 'h3' not in l_low) and (any((nt in l_low for nt in non_minimax_img_lora_tokens if nt != 'anima')) or _is_anima_name(l_low)):
                print(f'[EZ-03-MINIMAX-IMAGE] 🛡️ Ignorerar inkompatibel LoRA "{lora_file}" vid körning av MiniMax-H3 Image.')
                continue
            if is_anima_arch and (not _is_anima_name(l_low)) and any((nt in l_low for nt in non_anima_lora_tokens)):
                print(f'[EZ-03-ANIMA] 🛡️ Ignorerar inkompatibel Krea2/Flux/MOSS/SDXL-LoRA "{lora_file}" vid körning av Anima.')
                continue
            if (not is_anima_arch) and _is_anima_name(l_low):
                print(f'[EZ-03-{resolved_arch_tag.upper()}] 🛡️ Ignorerar Anima-specifik LoRA "{lora_file}" vid körning av {resolved_arch_tag.upper()}.')
                continue
            l_path = folder_paths.get_full_path('loras', lora_file)
            if not l_path:
                try:
                    from .engine_ez_10_cinematrix_civitai_controller import ensure_hardware_optimal_asset_local
                    lora_file = ensure_hardware_optimal_asset_local(lora_file, folder_category='loras', expected_modality='IMAGE', allow_explicit_gguf=False)
                    l_path = folder_paths.get_full_path('loras', lora_file)
                except Exception:
                    l_path = None
            if l_path:
                if l_path in lora_ram_cache:
                    raw_lora_sd = lora_ram_cache[l_path]
                else:
                    raw_lora_sd = comfy.utils.load_torch_file(l_path, safe_load=True)
                    if len(lora_ram_cache) >= 8:
                        lora_ram_cache.pop(next(iter(lora_ram_cache)), None)
                    lora_ram_cache[l_path] = raw_lora_sd
                if not _is_lora_sd_compatible_with_arch(raw_lora_sd, is_sdxl_family):
                    print(f'[EZ-03-ARCH-SHIELD] 🛡️ Ignorerade arkitektur-inkompatibel LoRA "{lora_file}" (SDXL={is_sdxl_family}) via tensor-nyckelkontroll.')
                    continue
                lora_sd = _strip_crossbase_dora_scale_for_unet(raw_lora_sd, unet_name=unet_name, is_stacked_multi=(active_lora_total_03 >= 2))
                if active_lora_total_03 >= 2:
                    lora_sd = _ez_prism_denoise_and_orthogonalize_lora_sd(
                        lora_sd,
                        primary_basis_map=prism_img_basis,
                        is_primary=(applied_style_count == 0),
                        is_turbo=False,
                        tail_threshold=0.035 if applied_style_count >= 1 else 0.0,
                        orth_strength=0.48 if m_str >= 0.0 else 0.20,
                    )
                if is_anima_arch:
                    lora_sd = _remap_anima_lora_sd_for_target_model(lora_sd, patched_model, lora_name=str(lora_file))
                has_te_keys = any(('lora_te' in str(k).lower() or 'text_model' in str(k).lower() or 'clip_' in str(k).lower() or 'te_' in str(k).lower()) for k in lora_sd.keys())
                eff_clip_arg = patched_clip if (has_te_keys and abs(c_str) > 1e-05) else None
                (patched_model, next_clip) = comfy.sd.load_lora_for_models(patched_model, eff_clip_arg, lora_sd, m_str, c_str if eff_clip_arg is not None else 0.0)
                if next_clip is not None:
                    patched_clip = next_clip
                applied_style_count += 1
    if is_baked_krea_turbo:
        if turbo_lora_name and turbo_lora_name != 'None' and (abs(float(turbo_strength)) > 1e-05):
            print(f'[EZ-03-TURBO-GUARD] ⚡ Bild-UNet "{os.path.basename(str(unet_name))}" har redan inbakad Turbo-destillering -> kopplar ur extern Stage-2 Turbo-LoRA ({float(turbo_strength):.2f} -> 0.00) för att förhindra dubbel-turbo och kontrastfritering.')
        turbo_lora_name = 'None'
        turbo_strength = 0.0
    eff_sampling_mode = 'bypass' if (is_sdxl_family or is_minimax_img_arch) else ('turbo_fixed' if (is_baked_krea_turbo and sampling_mode != 'bypass') else sampling_mode)
    if patched_model is not None:
        setattr(patched_model, '_ez_image_arch', resolved_arch_tag)
    s1_clone = patched_model.clone()
    setattr(s1_clone, '_ez_image_arch', resolved_arch_tag)
    arch_default_shift = 5.0 if is_moss_arch else (3.0 if is_anima_arch else 1.15)
    stage1_model = apply_krea2_dynamic_shift_patch(s1_clone, eff_sampling_mode, width, height, arch_default_shift)
    stage2_model = patched_model.clone()
    setattr(stage2_model, '_ez_image_arch', resolved_arch_tag)
    t_low = str(turbo_lora_name or '').lower()
    sdxl_dmd2_active = False
    flux_turbo_lora_active = False
    moss_dmd_turbo_active = False
    anima_turbo_active = bool(is_anima_baked_turbo)
    is_moss_turbo_path = bool(is_moss_arch and ('moss' in t_low or 'lodestone' in t_low) and not any(st in t_low for st in ('sdxl', 'pony', 'illustrious', 'ilxl', 'noobai')))
    cross_dit_turbo_mismatch = bool(
        (is_flux_arch and (any((kt in t_low for kt in non_flux_dit_tokens)) or _is_anima_name(t_low)))
        or (resolved_arch_tag == 'krea2' and (any((ft in t_low for ft in flux_turbo_only_tokens + ('moss', 'auraflow', 'minimax', 'lodestone'))) or _is_anima_name(t_low)))
        or (is_moss_arch and (not is_moss_turbo_path) and bool(t_low) and t_low != 'none')
        or (is_minimax_img_arch and ('minimax' not in t_low and 'h3' not in t_low) and bool(t_low) and t_low != 'none')
        or (is_anima_arch and (not _is_anima_name(t_low)) and bool(t_low) and t_low != 'none')
    )
    if cross_dit_turbo_mismatch and turbo_lora_name and turbo_lora_name != 'None' and (abs(float(turbo_strength)) > 1e-05):
        print(f'[EZ-03-ARCH-SHIELD] 🛡️ Ignorerar arkitektur-inkompatibel Turbo-LoRA "{turbo_lora_name}" vid körning av {resolved_arch_tag.upper()}.')
    has_valid_turbo = bool((not is_baked_krea_turbo) and (not is_anima_baked_turbo) and (not cross_dit_turbo_mismatch) and turbo_lora_name and turbo_lora_name != 'None' and (abs(float(turbo_strength)) > 1e-05) and (not (is_sdxl_family and any((kk in t_low for kk in dit_lora_tokens)))) and (not (not is_sdxl_family and (not is_moss_turbo_path) and any((sk in t_low for sk in sdxl_lora_tokens)))))
    if has_valid_turbo:
        t_path = folder_paths.get_full_path('loras', turbo_lora_name)
        if not t_path:
            try:
                from .engine_ez_10_cinematrix_civitai_controller import ensure_hardware_optimal_asset_local
                turbo_lora_name = ensure_hardware_optimal_asset_local(turbo_lora_name, folder_category='loras', expected_modality='IMAGE', allow_explicit_gguf=False)
                t_path = folder_paths.get_full_path('loras', turbo_lora_name)
            except Exception:
                t_path = None
        if t_path:
            if t_path in lora_ram_cache:
                turbo_sd = lora_ram_cache[t_path]
            else:
                turbo_sd = comfy.utils.load_torch_file(t_path, safe_load=True)
                lora_ram_cache[t_path] = turbo_sd
            if _is_lora_sd_compatible_with_arch(turbo_sd, is_sdxl_family):
                eff_turbo_sd = _remap_anima_lora_sd_for_target_model(turbo_sd, stage2_model, lora_name=str(turbo_lora_name)) if is_anima_arch else turbo_sd
                (stage2_model, _) = comfy.sd.load_lora_for_models(stage2_model, None, eff_turbo_sd, float(turbo_strength), 0.0)
                if is_sdxl_family:
                    (stage1_model, _) = comfy.sd.load_lora_for_models(stage1_model, None, eff_turbo_sd, float(turbo_strength), 0.0)
                    sdxl_dmd2_active = True
                elif is_flux_arch:
                    (stage1_model, _) = comfy.sd.load_lora_for_models(stage1_model, None, eff_turbo_sd, float(turbo_strength), 0.0)
                    flux_turbo_lora_active = True
                elif is_moss_arch:
                    (stage1_model, _) = comfy.sd.load_lora_for_models(stage1_model, None, eff_turbo_sd, float(turbo_strength), 0.0)
                    moss_dmd_turbo_active = True
                    print(f'[EZ-03-MOSS-TURBO] ⚡ Applicerade MOSS DMD/Turbo-LoRA "{os.path.basename(str(turbo_lora_name))}" (strength={float(turbo_strength):.2f}) på Stage-1 (SLG pausas för CFG 1.0).')
                elif is_anima_arch:
                    (stage1_model, _) = comfy.sd.load_lora_for_models(stage1_model, None, eff_turbo_sd, float(turbo_strength), 0.0)
                    anima_turbo_active = True
                    print(f'[EZ-03-ANIMA-TURBO] ⚡ Applicerade Anima Turbo-LoRA "{os.path.basename(str(turbo_lora_name))}" (strength={float(turbo_strength):.2f}) på Stage-1.')
            else:
                print(f'[EZ-03-ARCH-SHIELD] 🛡️ Hoppar över inkompatibel Turbo-LoRA "{turbo_lora_name}" (SDXL={is_sdxl_family}).')
                has_valid_turbo = False
        if has_valid_turbo:
            stage2_shift_mode = 'turbo_fixed' if eff_sampling_mode != 'bypass' else 'bypass'
            setattr(stage2_model, '_ez_image_arch', resolved_arch_tag)
            stage2_model = apply_krea2_dynamic_shift_patch(stage2_model, stage2_shift_mode, width, height, arch_default_shift)
        else:
            setattr(stage2_model, '_ez_image_arch', resolved_arch_tag)
            stage2_model = apply_krea2_dynamic_shift_patch(stage2_model, eff_sampling_mode, width, height, arch_default_shift)
    else:
        setattr(stage2_model, '_ez_image_arch', resolved_arch_tag)
        stage2_model = apply_krea2_dynamic_shift_patch(stage2_model, eff_sampling_mode, width, height, arch_default_shift)
    if is_moss_arch and not moss_dmd_turbo_active:
        stage1_model = _apply_moss_skip_layer_guidance_patch(stage1_model, skip_layer_idx=22)
        stage2_model = _apply_moss_skip_layer_guidance_patch(stage2_model, skip_layer_idx=22)
    import weakref as _ez_wr
    try:
        _bm_ref = _ez_wr.ref(base_model) if base_model is not None else None
    except TypeError:
        _bm_ref = None
    try:
        _bc_ref = _ez_wr.ref(clip_target) if clip_target is not None else None
    except TypeError:
        _bc_ref = None
    setattr(stage1_model, '_ez_base_model', _bm_ref)
    setattr(stage1_model, '_ez_base_clip', _bc_ref)
    setattr(stage1_model, '_ez_baked_in_turbo', bool(is_baked_krea_turbo))
    setattr(stage2_model, '_ez_baked_in_turbo', bool(is_baked_krea_turbo))
    setattr(stage1_model, '_ez_minimax_image_native_6step', bool(is_minimax_img_arch))
    setattr(stage2_model, '_ez_minimax_image_native_6step', bool(is_minimax_img_arch))
    setattr(stage1_model, '_ez_image_arch', resolved_arch_tag)
    setattr(stage2_model, '_ez_image_arch', resolved_arch_tag)
    setattr(stage1_model, '_ez_sdxl_dmd2_active', bool(sdxl_dmd2_active))
    setattr(stage2_model, '_ez_sdxl_dmd2_active', bool(sdxl_dmd2_active))
    setattr(stage1_model, '_ez_flux_dedistilled_active', bool(is_flux_dedistilled))
    setattr(stage2_model, '_ez_flux_dedistilled_active', bool(is_flux_dedistilled))
    setattr(stage1_model, '_ez_flux_schnell_active', bool(is_flux_schnell))
    setattr(stage2_model, '_ez_flux_schnell_active', bool(is_flux_schnell))
    setattr(stage1_model, '_ez_flux_turbo_lora_active', bool(flux_turbo_lora_active))
    setattr(stage2_model, '_ez_flux_turbo_lora_active', bool(flux_turbo_lora_active))
    setattr(stage1_model, '_ez_moss_dmd_turbo_active', bool(moss_dmd_turbo_active))
    setattr(stage2_model, '_ez_moss_dmd_turbo_active', bool(moss_dmd_turbo_active))
    setattr(stage1_model, '_ez_anima_turbo_active', bool(anima_turbo_active))
    setattr(stage2_model, '_ez_anima_turbo_active', bool(anima_turbo_active))
    setattr(stage1_model, '_ez_turbo_spec', (turbo_lora_name if has_valid_turbo else 'None', float(turbo_strength) if has_valid_turbo else 0.0, eff_sampling_mode, int(width), int(height), bool(is_sdxl_family)))
    clip_lora_sig = tuple((str(x[0]), round(float(x[2]), 3)) for x in (style_loras or []) if isinstance(x, (list, tuple)) and len(x) >= 3 and x[0] and x[0] != 'None' and abs(float(x[2])) > 1e-05)
    clip_ns = (resolved_arch_tag, str(unet_name or ''), str(clip_name or ''), ct_low, int(eff_clip_layer), clip_lora_sig)
    ns_cond_cache = _IMAGE_CLIP_COND_CACHE.setdefault(clip_ns, {})
    if patched_clip is not None:
        setattr(patched_clip, '_ez_cond_cache', ns_cond_cache)
        setattr(patched_clip, '_ez_clip_ns', clip_ns)
        setattr(patched_clip, '_ez_clip_arch', resolved_arch_tag)
    pos_clean = str(positive_text or '').strip()
    neg_clean = str(negative_text or '').strip()
    if pos_clean:
        pos_key = ('pos', clip_ns, pos_clean)
        neg_key = ('neg', clip_ns, neg_clean)
        pair_key = (clip_ns, pos_clean, neg_clean)
        did_encode = False
        if pos_key in ns_cond_cache:
            pos_cond = ns_cond_cache[pos_key]
        elif pair_key in ns_cond_cache:
            pos_cond = ns_cond_cache[pair_key][0]
            ns_cond_cache[pos_key] = pos_cond
        else:
            pos_tokens = patched_clip.tokenize(pos_clean)
            pos_cond = patched_clip.encode_from_tokens_scheduled(pos_tokens)
            ns_cond_cache[pos_key] = pos_cond
            did_encode = True
        if neg_key in ns_cond_cache:
            neg_cond = ns_cond_cache[neg_key]
        elif pair_key in ns_cond_cache:
            neg_cond = ns_cond_cache[pair_key][1]
            ns_cond_cache[neg_key] = neg_cond
        else:
            neg_tokens = patched_clip.tokenize(neg_clean)
            neg_cond = patched_clip.encode_from_tokens_scheduled(neg_tokens)
            ns_cond_cache[neg_key] = neg_cond
            did_encode = True
        ns_cond_cache[pair_key] = (pos_cond, neg_cond)
        if did_encode and hasattr(comfy.model_management, 'soft_empty_cache'):
            comfy.model_management.soft_empty_cache()
    else:
        pos_cond = None
        neg_cond = None
    return (stage1_model, stage2_model, pos_cond, neg_cond, image_vae, patched_clip)


def scale_style_loras_for_target(raw_style_loras: list, style_low: str, age_years: int = 25, has_orc_tusks: bool = False) -> list:
    s_low = str(style_low or 'realism').strip().lower()
    if s_low.startswith('original'):
        s_low = 'original'
    yrs = max(18, min(95, int(age_years or 25)))
    if yrs <= 20:
        age_pore_mult = 0.35
        age_snofs_mult = 0.55
    elif yrs <= 24:
        age_pore_mult = 0.52
        age_snofs_mult = 0.72
    elif yrs <= 29:
        age_pore_mult = 0.68
        age_snofs_mult = 0.85
    elif yrs <= 39:
        age_pore_mult = 0.92
        age_snofs_mult = 1.0
    else:
        age_pore_mult = 1.25
        age_snofs_mult = 1.15
    if has_orc_tusks:
        age_pore_mult *= 0.78
        age_snofs_mult *= 0.55
    pore_photo_pat = ('realism', 'realistic', 'photoreal', 'photoslider', 'photo_slider', 'skin_detail', 'skindetail', 'skin-detail', 'pores', 'raw_photo', '35mm', 'dslr', 'amateur_photo', 'detailer', 'ultra_real', 'ultrareal', 'real_3d', 'real3d', 'goodgirl')
    snofs_pat = ('snofs',)
    anime_2d_pat = ('2d_anime', 'anime_screencap', 'screencap', 'cartoon', 'manga', 'cel_shad', 'cel-shad', 'celshad', 'lineart', 'ghibli', 'flat_color', 'flatline', 'bring_back_flat')
    out_pairs = []
    for lp in (raw_style_loras or []):
        if not isinstance(lp, (list, tuple)) or len(lp) < 2:
            continue
        l_name = str(lp[0] or 'None')
        m_w = float(lp[1])
        c_w = float(lp[2]) if len(lp) >= 3 else m_w
        if l_name == 'None' or (abs(m_w) <= 1e-5 and abs(c_w) <= 1e-5):
            out_pairs.append(('None', 0.0, 0.0))
            continue
        ln_low = os.path.basename(str(l_name).replace('\\', '/')).lower()
        role_info = inspect_image_lora_role_and_trigger(l_name)
        if role_info['is_character_lora']:
            out_pairs.append((l_name, round(m_w, 3), round(c_w, 3)))
            continue
        is_2d_anime = any((tok in ln_low for tok in anime_2d_pat))
        is_pore_photo = any((tok in ln_low for tok in pore_photo_pat)) and not is_2d_anime
        is_snofs = any((tok in ln_low for tok in snofs_pat)) and not is_pore_photo and not is_2d_anime
        if s_low in ('cartoonish', 'anime'):
            if is_pore_photo or is_snofs:
                if m_w < -1e-05:
                    eff_neg_c = c_w if c_w <= 0.0 else -abs(c_w) * 0.5
                    out_pairs.append((l_name, round(max(-1.25, m_w), 3), round(max(-1.25, eff_neg_c), 3)))
                else:
                    out_pairs.append(('None', 0.0, 0.0))
            else:
                out_pairs.append((l_name, round(m_w, 3), round(c_w, 3)))
        elif (is_pore_photo or is_snofs) and m_w < -1e-05:
            print(f'[EZ-03-ANTI3D-GUARD] 🛡️ 3D/Foto-stil ({s_low}) aktiv -> Kopplar automatiskt ur negativ Anti-3D slider "{os.path.basename(str(l_name))}" ({m_w:+.2f}) så 3D-djupet bevaras.')
            out_pairs.append(('None', 0.0, 0.0))
        elif is_2d_anime and s_low in ('realism', 'semi-real', 'cinematic-film-35mm', 'dark-fantasy-real', 'dark-fantasy-cgi', 'dark-fantasy', 'unreal-engine-5'):
            out_pairs.append(('None', 0.0, 0.0))
        elif s_low == 'semi-real':
            if is_pore_photo:
                out_pairs.append((l_name, round(m_w * 0.45 * age_pore_mult, 3), round(c_w * 0.45 * age_pore_mult, 3)))
            elif is_snofs:
                out_pairs.append((l_name, round(m_w * 0.48 * age_snofs_mult, 3), round(c_w * 0.48 * age_snofs_mult, 3)))
            else:
                out_pairs.append((l_name, round(m_w * 0.85, 3), round(c_w * 0.85, 3)))
        elif s_low == 'original':
            if is_pore_photo or is_snofs:
                out_pairs.append(('None', 0.0, 0.0))
            else:
                out_pairs.append((l_name, round(m_w * 0.90, 3), round(c_w * 0.90, 3)))
        elif s_low == 'unreal-engine-5':
            if is_pore_photo:
                out_pairs.append((l_name, round(m_w * 0.38 * age_pore_mult, 3), round(c_w * 0.38 * age_pore_mult, 3)))
            elif is_snofs:
                out_pairs.append((l_name, round(m_w * 0.45 * age_snofs_mult, 3), round(c_w * 0.45 * age_snofs_mult, 3)))
            else:
                out_pairs.append((l_name, round(m_w * 0.80, 3), round(c_w * 0.80, 3)))
        elif s_low in ('dark-fantasy-real', 'dark-fantasy'):
            if is_pore_photo:
                out_pairs.append((l_name, round(min(1.0, m_w * 0.92 * age_pore_mult), 3), round(min(1.0, c_w * 0.92 * age_pore_mult), 3)))
            elif is_snofs:
                out_pairs.append((l_name, round(min(1.0, m_w * 0.90 * age_snofs_mult), 3), round(min(1.0, c_w * 0.90 * age_snofs_mult), 3)))
            else:
                out_pairs.append((l_name, round(min(1.0, m_w * 0.95), 3), round(min(1.0, c_w * 0.95), 3)))
        elif s_low == 'dark-fantasy-cgi':
            if is_pore_photo:
                out_pairs.append((l_name, round(m_w * 0.65 * age_pore_mult, 3), round(c_w * 0.65 * age_pore_mult, 3)))
            elif is_snofs:
                out_pairs.append((l_name, round(m_w * 0.70 * age_snofs_mult, 3), round(c_w * 0.70 * age_snofs_mult, 3)))
            else:
                out_pairs.append((l_name, round(m_w * 0.88, 3), round(c_w * 0.88, 3)))
        elif s_low == 'cinematic-film-35mm':
            if is_pore_photo:
                out_pairs.append((l_name, round(min(1.0, m_w * 0.82 * age_pore_mult), 3), round(min(1.0, c_w * 0.82 * age_pore_mult), 3)))
            elif is_snofs:
                out_pairs.append((l_name, round(min(1.0, m_w * 0.85 * age_snofs_mult), 3), round(min(1.0, c_w * 0.85 * age_snofs_mult), 3)))
            else:
                out_pairs.append((l_name, round(m_w, 3), round(c_w, 3)))
        else:
            if is_pore_photo:
                out_pairs.append((l_name, round(min(1.0, m_w * age_pore_mult), 3), round(min(1.0, c_w * age_pore_mult), 3)))
            elif is_snofs:
                out_pairs.append((l_name, round(min(1.0, m_w * age_snofs_mult), 3), round(min(1.0, c_w * age_snofs_mult), 3)))
            else:
                out_pairs.append((l_name, round(m_w, 3), round(c_w, 3)))
    return out_pairs


def rebuild_models_for_style_target(stage1_model, stage2_model, image_clip, style_low: str, age_years: int = 25, has_orc_tusks: bool = False):
    s_low = str(style_low or 'realism').strip().lower()
    if s_low.startswith('original'):
        s_low = 'original'
    yrs = max(18, min(95, int(age_years or 25)))
    tusk_flag = int(bool(has_orc_tusks))
    target_key = f'{s_low}:{yrs}:{tusk_flag}'
    if stage1_model is None or getattr(stage1_model, '_ez_applied_style_age_key', None) == target_key:
        return (stage1_model, stage2_model, image_clip)
    raw_bm = getattr(stage1_model, '_ez_base_model', None)
    base_model = raw_bm() if callable(raw_bm) else raw_bm
    raw_bc = getattr(stage1_model, '_ez_base_clip', image_clip)
    base_clip = (raw_bc() if callable(raw_bc) else raw_bc) or image_clip
    raw_loras = getattr(stage1_model, '_ez_raw_style_loras', None)
    turbo_spec = getattr(stage1_model, '_ez_turbo_spec', None)
    if base_model is None or not isinstance(raw_loras, list) or not isinstance(turbo_spec, tuple):
        return (stage1_model, stage2_model, image_clip)
    (turbo_lora_name, turbo_strength, eff_sampling_mode, width, height, is_sdxl_family) = turbo_spec
    scaled_loras = scale_style_loras_for_target(raw_loras, s_low, age_years=yrs, has_orc_tusks=bool(has_orc_tusks))
    lora_ram_cache = globals().setdefault('_EZ_LORA_SD_RAM_CACHE', {})
    patched_model = base_model
    patched_clip = base_clip
    sdxl_lora_tokens = ('pony', 'pdxl', 'illustrious', 'ilxl', 'il-noob', 'il_noob', 'lora-ilxl', 'noobai', 'sdxl', 'dmd2', 'sdxl_lightning', 'wai_nsfw', 'flatline', 'bring_back_flat', 'anime_screencap')
    dit_lora_tokens = ('krea', 'qwen', 'flux', 'snofs', 'moss', 'anima')
    non_moss_lora_tokens = ('krea', 'snofs', 'raw_to_turbo', 'qwen_image', 'qwen-image', 'flux', 'chroma', 'schnell', 'sdxl', 'pony', 'illustrious', 'ilxl', 'dmd2', 'minimax')
    non_minimax_img_lora_tokens = ('krea', 'snofs', 'raw_to_turbo', 'qwen_image', 'qwen-image', 'flux', 'chroma', 'schnell', 'sdxl', 'pony', 'illustrious', 'ilxl', 'dmd2', 'moss')
    non_anima_lora_tokens = ('krea', 'snofs', 'raw_to_turbo', 'qwen_image', 'qwen-image', 'flux', 'chroma', 'schnell', 'sdxl', 'pony', 'illustrious', 'ilxl', 'dmd2', 'moss', 'minimax')
    non_flux_dit_rb_tokens = ('krea', 'snofs', 'raw_to_turbo', 'qwen_image', 'qwen-image', 'moss', 'auraflow', 'minimax', 'lodestone', 'h3')
    baked_flag_rb = bool(getattr(stage1_model, '_ez_baked_in_turbo', False))
    prev_unet_rb = str(getattr(stage1_model, '_ez_active_image_unet', '') or '')
    prev_arch_tag = str(getattr(stage1_model, '_ez_image_arch', 'sdxl' if is_sdxl_family else 'krea2') or ('sdxl' if is_sdxl_family else 'krea2'))
    is_flux_rb = (prev_arch_tag == 'flux')
    is_moss_rb = (prev_arch_tag == 'moss_image')
    is_minimax_img_rb = (prev_arch_tag == 'minimax_image')
    is_anima_rb = (prev_arch_tag == 'anima')
    ordered_scaled_loras = sorted(
        list(scaled_loras or []),
        key=lambda item: (0 if (isinstance(item, (list, tuple)) and len(item) >= 1 and inspect_image_lora_role_and_trigger(item[0])['is_character_lora']) else 1),
    )
    ordered_scaled_loras = _cap_stacked_image_lora_headroom(ordered_scaled_loras, is_baked_turbo=baked_flag_rb, unet_name=prev_unet_rb)
    active_rb_cnt = sum(
        1 for lp_i in ordered_scaled_loras
        if isinstance(lp_i, (list, tuple)) and len(lp_i) >= 2 and lp_i[0] and str(lp_i[0]) != 'None' and (abs(float(lp_i[1])) > 1e-5 or abs(float(lp_i[2])) > 1e-5)
    )
    prism_rb_basis: dict = {}
    applied_cnt = 0
    for lp in ordered_scaled_loras:
        l_file, m_str, c_str = lp[0], float(lp[1]), float(lp[2])
        if l_file and l_file != 'None' and (abs(m_str) > 1e-5 or abs(c_str) > 1e-5):
            l_low = str(l_file).lower()
            is_moss_dmd_rb_style = bool(is_moss_rb and ('moss' in l_low or 'lodestone' in l_low) and not any(st in l_low for st in ('sdxl', 'pony', 'illustrious', 'ilxl', 'noobai')))
            if (is_sdxl_family and (any((kk in l_low for kk in ('krea', 'qwen', 'flux', 'snofs', 'moss'))) or _is_anima_name(l_low))) or (not is_sdxl_family and (not is_moss_dmd_rb_style) and any((sk in l_low for sk in sdxl_lora_tokens))):
                continue
            if is_flux_rb and (any((nt in l_low for nt in non_flux_dit_rb_tokens)) or _is_anima_name(l_low)):
                continue
            if is_moss_rb and (not is_moss_dmd_rb_style) and ('moss' not in l_low) and (any((nt in l_low for nt in non_moss_lora_tokens)) or _is_anima_name(l_low)):
                continue
            if is_minimax_img_rb and ('minimax' not in l_low and 'h3' not in l_low) and (any((nt in l_low for nt in non_minimax_img_lora_tokens)) or _is_anima_name(l_low)):
                continue
            if is_anima_rb and (not _is_anima_name(l_low)) and any((nt in l_low for nt in non_anima_lora_tokens)):
                continue
            if (not is_anima_rb) and _is_anima_name(l_low):
                continue
            l_path = folder_paths.get_full_path('loras', l_file)
            if l_path:
                raw_lora_sd = lora_ram_cache.get(l_path)
                if raw_lora_sd is None:
                    raw_lora_sd = comfy.utils.load_torch_file(l_path, safe_load=True)
                    lora_ram_cache[l_path] = raw_lora_sd
                if not _is_lora_sd_compatible_with_arch(raw_lora_sd, is_sdxl_family):
                    continue
                lora_sd = _strip_crossbase_dora_scale_for_unet(raw_lora_sd, unet_name=prev_unet_rb, is_stacked_multi=(active_rb_cnt >= 2))
                if active_rb_cnt >= 2:
                    lora_sd = _ez_prism_denoise_and_orthogonalize_lora_sd(
                        lora_sd,
                        primary_basis_map=prism_rb_basis,
                        is_primary=(applied_cnt == 0),
                        is_turbo=False,
                        tail_threshold=0.035 if applied_cnt >= 1 else 0.0,
                        orth_strength=0.48 if m_str >= 0.0 else 0.20,
                    )
                if is_anima_rb:
                    lora_sd = _remap_anima_lora_sd_for_target_model(lora_sd, patched_model, lora_name=str(l_file))
                has_te = any(('lora_te' in str(k).lower() or 'text_model' in str(k).lower() or 'clip_' in str(k).lower() or 'te_' in str(k).lower()) for k in lora_sd.keys())
                eff_c = patched_clip if (has_te and abs(c_str) > 1e-5) else None
                (patched_model, next_c) = comfy.sd.load_lora_for_models(patched_model, eff_c, lora_sd, m_str, c_str if eff_c is not None else 0.0)
                if next_c is not None:
                    patched_clip = next_c
                applied_cnt += 1
    s1_rb_clone = patched_model.clone()
    setattr(s1_rb_clone, '_ez_image_arch', prev_arch_tag)
    rb_default_shift = 5.0 if is_moss_rb else (3.0 if is_anima_rb else 1.15)
    new_s1 = apply_krea2_dynamic_shift_patch(s1_rb_clone, eff_sampling_mode, width, height, rb_default_shift)
    new_s2 = patched_model.clone()
    setattr(new_s2, '_ez_image_arch', prev_arch_tag)
    t_low = str(turbo_lora_name or '').lower()
    bypass_krea_turbo_2d = bool((s_low in ('cartoonish', 'anime')) and (not is_sdxl_family) and (not is_flux_rb) and (not is_moss_rb) and (not is_minimax_img_rb) and (not is_anima_rb))
    sdxl_dmd2_active = False
    flux_turbo_rb = False
    moss_dmd_turbo_rb = False
    anima_turbo_rb = bool(getattr(stage1_model, '_ez_anima_turbo_active', False))
    is_moss_turbo_rb_path = bool(is_moss_rb and ('moss' in t_low or 'lodestone' in t_low) and not any(st in t_low for st in ('sdxl', 'pony', 'illustrious', 'ilxl', 'noobai')))
    cross_arch_turbo_rb = bool(
        (is_flux_rb and (any((nt in t_low for nt in non_flux_dit_rb_tokens)) or _is_anima_name(t_low)))
        or (is_moss_rb and (not is_moss_turbo_rb_path))
        or (is_minimax_img_rb and ('minimax' not in t_low and 'h3' not in t_low))
        or (is_anima_rb and (not _is_anima_name(t_low)))
    )
    has_valid_turbo = bool((not cross_arch_turbo_rb) and (not bypass_krea_turbo_2d) and turbo_lora_name and turbo_lora_name != 'None' and (abs(float(turbo_strength)) > 1e-05) and (not (is_sdxl_family and any((kk in t_low for kk in dit_lora_tokens)))) and (not (not is_sdxl_family and (not is_moss_turbo_rb_path) and any((sk in t_low for sk in sdxl_lora_tokens)))))
    if has_valid_turbo:
        t_path = folder_paths.get_full_path('loras', turbo_lora_name)
        if t_path:
            turbo_sd = lora_ram_cache.get(t_path) or comfy.utils.load_torch_file(t_path, safe_load=True)
            lora_ram_cache[t_path] = turbo_sd
            if _is_lora_sd_compatible_with_arch(turbo_sd, is_sdxl_family):
                eff_t_sd = _remap_anima_lora_sd_for_target_model(turbo_sd, new_s2, lora_name=str(turbo_lora_name)) if is_anima_rb else turbo_sd
                eff_t_str = float(turbo_strength)
                (new_s2, _) = comfy.sd.load_lora_for_models(new_s2, None, eff_t_sd, eff_t_str, 0.0)
                if is_sdxl_family:
                    (new_s1, _) = comfy.sd.load_lora_for_models(new_s1, None, eff_t_sd, eff_t_str, 0.0)
                    sdxl_dmd2_active = True
                elif is_flux_rb:
                    (new_s1, _) = comfy.sd.load_lora_for_models(new_s1, None, eff_t_sd, eff_t_str, 0.0)
                    flux_turbo_rb = True
                elif is_moss_rb:
                    (new_s1, _) = comfy.sd.load_lora_for_models(new_s1, None, eff_t_sd, eff_t_str, 0.0)
                    moss_dmd_turbo_rb = True
                elif is_anima_rb:
                    (new_s1, _) = comfy.sd.load_lora_for_models(new_s1, None, eff_t_sd, eff_t_str, 0.0)
                    anima_turbo_rb = True
            else:
                has_valid_turbo = False
        if has_valid_turbo:
            stage2_shift_mode = 'turbo_fixed' if eff_sampling_mode != 'bypass' else 'bypass'
            setattr(new_s2, '_ez_image_arch', prev_arch_tag)
            new_s2 = apply_krea2_dynamic_shift_patch(new_s2, stage2_shift_mode, width, height, rb_default_shift)
        else:
            setattr(new_s2, '_ez_image_arch', prev_arch_tag)
            new_s2 = apply_krea2_dynamic_shift_patch(new_s2, eff_sampling_mode, width, height, rb_default_shift)
    else:
        setattr(new_s2, '_ez_image_arch', prev_arch_tag)
        new_s2 = apply_krea2_dynamic_shift_patch(new_s2, eff_sampling_mode, width, height, rb_default_shift)
    if is_moss_rb and not moss_dmd_turbo_rb:
        new_s1 = _apply_moss_skip_layer_guidance_patch(new_s1, skip_layer_idx=22)
        new_s2 = _apply_moss_skip_layer_guidance_patch(new_s2, skip_layer_idx=22)
    baked_flag = bool(getattr(stage1_model, '_ez_baked_in_turbo', False))
    prev_flux_dedist_rb = bool(getattr(stage1_model, '_ez_flux_dedistilled_active', False) or (is_flux_rb and _is_flux_dedistilled_unet(prev_unet_rb)))
    prev_flux_schnell_rb = bool(getattr(stage1_model, '_ez_flux_schnell_active', False))
    prev_unet_name = str(getattr(stage1_model, '_ez_active_image_unet', '') or '')
    import weakref as _ez_wr_rb
    try:
        _bm_rb_ref = _ez_wr_rb.ref(base_model) if base_model is not None else None
    except TypeError:
        _bm_rb_ref = None
    try:
        _bc_rb_ref = _ez_wr_rb.ref(base_clip) if base_clip is not None else None
    except TypeError:
        _bc_rb_ref = None
    for m_obj in (new_s1, new_s2):
        setattr(m_obj, '_ez_base_model', _bm_rb_ref)
        setattr(m_obj, '_ez_base_clip', _bc_rb_ref)
        setattr(m_obj, '_ez_baked_in_turbo', baked_flag)
        setattr(m_obj, '_ez_image_arch', prev_arch_tag)
        setattr(m_obj, '_ez_sdxl_dmd2_active', bool(sdxl_dmd2_active))
        setattr(m_obj, '_ez_flux_dedistilled_active', bool(prev_flux_dedist_rb))
        setattr(m_obj, '_ez_flux_schnell_active', bool(prev_flux_schnell_rb))
        setattr(m_obj, '_ez_flux_turbo_lora_active', bool(flux_turbo_rb))
        setattr(m_obj, '_ez_moss_dmd_turbo_active', bool(moss_dmd_turbo_rb))
        setattr(m_obj, '_ez_anima_turbo_active', bool(anima_turbo_rb))
        setattr(m_obj, '_ez_active_image_unet', prev_unet_name)
        setattr(m_obj, '_ez_active_style_loras', list(scaled_loras))
        setattr(m_obj, '_ez_raw_style_loras', list(raw_loras))
        setattr(m_obj, '_ez_turbo_spec', turbo_spec)
        setattr(m_obj, '_ez_applied_style_low', s_low)
        setattr(m_obj, '_ez_applied_style_age_key', target_key)
    if patched_clip is not None:
        prev_ns = getattr(image_clip, '_ez_clip_ns', None) or getattr(base_clip, '_ez_clip_ns', None)
        rb_lora_sig = tuple((str(x[0]), round(float(x[2]), 3)) for x in (scaled_loras or []) if isinstance(x, (list, tuple)) and len(x) >= 3 and x[0] and x[0] != 'None' and abs(float(x[2])) > 1e-05)
        rb_clip_ns = (prev_arch_tag, prev_unet_name, prev_ns, target_key, rb_lora_sig)
        setattr(patched_clip, '_ez_cond_cache', _IMAGE_CLIP_COND_CACHE.setdefault(rb_clip_ns, {}))
        setattr(patched_clip, '_ez_clip_ns', rb_clip_ns)
        setattr(patched_clip, '_ez_clip_arch', prev_arch_tag)
    print(f"[EZ-03-STYLE-SYNC] 🎨 Synkroniserade Bild-LoRA-profilen till style_target='{s_low}' (arch={prev_arch_tag}, age={yrs}, orc_tusks={bool(has_orc_tusks)}) -> {[f'{x[0]}:{x[1]}' for x in scaled_loras if x[0] != 'None']}")
    return (new_s1, new_s2, patched_clip)


try:
    _ensure_anima_29b_blocks_and_lora_compat()
except Exception:
    pass


