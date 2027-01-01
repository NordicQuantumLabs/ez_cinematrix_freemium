# -*- coding: utf-8 -*-

import json
import math
import os
import re
import gc
from pathlib import Path
import contextlib as _ez_contextlib
import types as _ez_types
try:
    import torch
except ImportError:
    torch = _ez_types.SimpleNamespace(
        Tensor=type("_EzTensorStub", (), {}),
        Size=tuple,
        float32="float32",
        float16="float16",
        bfloat16="bfloat16",
        int8="int8",
        cuda=None,
        no_grad=_ez_contextlib.nullcontext,
    )
try:
    import folder_paths
    import comfy.sd
    import comfy.utils
    import comfy.model_management
    import comfy.ops
except ImportError:
    folder_paths = None
    comfy = None
_H4_BASE = ((1.0, 1.0, 1.0, -1.0), (1.0, 1.0, -1.0, 1.0), (1.0, -1.0, 1.0, 1.0), (-1.0, 1.0, 1.0, 1.0))
_VIDEO_HADAMARD_CACHE = {}

def _get_video_convrot_hadamard(group_size: int, device, dtype=torch.float32):
    grp = int(group_size or 256)
    if grp < 4:
        return None
    key = (grp, str(device), str(dtype))
    if key in _VIDEO_HADAMARD_CACHE:
        return _VIDEO_HADAMARD_CACHE[key]
    h4 = torch.tensor(_H4_BASE, dtype=torch.float32, device=device)
    h = h4
    while h.shape[0] < grp:
        h = torch.kron(h, h4)
    if h.shape[0] != grp:
        return None
    h = (h / math.sqrt(float(grp))).to(dtype=dtype)
    _VIDEO_HADAMARD_CACHE[key] = h
    return h

_SAFETENSORS_SIG_CACHE = {}

def _load_sidecar_quant_metadata(fpath: str) -> dict:
    if not fpath:
        return {}
    p = Path(str(fpath))
    for cand in (p.with_suffix('.metadata.json'), Path(str(fpath) + '.metadata.json')):
        if cand.exists() and cand.is_file():
            try:
                data = json.loads(cand.read_text(encoding='utf-8', errors='ignore'))
                if isinstance(data, dict):
                    return data
            except Exception:
                pass
    return {}

def _inspect_safetensors_header(fpath: str) -> dict:
    import struct as _st
    res = {'role': 'unknown', 'arch': '', 'needs_convrot_dequant': False}
    if not fpath or not str(fpath).lower().endswith(('.safetensors', '.sft')) or not os.path.exists(fpath):
        return res
    try:
        import importlib as _il
        try:
            q_ops_mod = _il.import_module('comfy.quant_ops')
        except Exception:
            q_ops_mod = getattr(comfy, 'quant_ops', None)
        comfy_native_algos = set(getattr(q_ops_mod, 'QUANT_ALGOS', {}).keys()) | set(getattr(q_ops_mod, 'LAYOUTS', {}).keys()) | {
            'float8_e4m3fn', 'float8_e5m2', 'int8_tensorwise', 'int8_blockwise',
            'nvfp4', 'mxfp8', 'asym_w4a8_int8', 'w6a8_int8', 'convrot_w4a4',
        }
        st = os.stat(fpath)
        ckey = (str(fpath), int(st.st_mtime_ns), int(st.st_size), len(comfy_native_algos))
        if ckey in _SAFETENSORS_SIG_CACHE:
            return _SAFETENSORS_SIG_CACHE[ckey]
        with open(fpath, 'rb') as fh:
            if st.st_size < 16:
                return res
            h_len = _st.unpack('<Q', fh.read(8))[0]
            if h_len <= 0 or h_len > 100_000_000 or (8 + h_len > st.st_size):
                return res
            h_obj = json.loads(fh.read(h_len).decode('utf-8', errors='ignore'))
            if not isinstance(h_obj, dict):
                return res
            meta = h_obj.get('__metadata__', {}) if isinstance(h_obj.get('__metadata__'), dict) else {}
            if '_quantization_metadata' not in meta:
                sidecar = _load_sidecar_quant_metadata(fpath)
                if '_quantization_metadata' in sidecar:
                    meta['_quantization_metadata'] = sidecar['_quantization_metadata']
                elif 'layers' in sidecar:
                    meta['_quantization_metadata'] = sidecar
            needs_convrot = False
            if '_quantization_metadata' in meta:
                try:
                    qm = json.loads(meta['_quantization_metadata']) if isinstance(meta['_quantization_metadata'], str) else meta['_quantization_metadata']
                    layers = qm.get('layers', qm) if isinstance(qm, dict) else {}
                    for l_cfg in (layers.values() if isinstance(layers, dict) else ()):
                        if isinstance(l_cfg, dict):
                            fmt = str(l_cfg.get('format', '') or '').lower()
                            if fmt in ('convrot_w4a4', 'asym_w4a8_int8', 'w6a8_int8', 'nvfp4', 'mxfp8'):
                                continue
                            has_crot = (bool(l_cfg.get('convrot', False)) or 'convrot' in fmt) and (fmt not in comfy_native_algos)
                            if has_crot or ('rowwise' in fmt and fmt not in comfy_native_algos) or (fmt and fmt not in comfy_native_algos):
                                needs_convrot = True
                                break
                except Exception:
                    pass
            t_keys = [k for k in h_obj.keys() if k != '__metadata__']
            fn_low = os.path.basename(str(fpath)).lower()
            if not needs_convrot and 'convrot' in fn_low and 'mixed_int4' not in fn_low and 'nvfp4' not in fn_low:
                if any((tk.endswith('.weight_scale') or (isinstance(h_obj.get(tk), dict) and h_obj[tk].get('dtype') == 'I8') for tk in t_keys[:128])):
                    needs_convrot = True
            cq_checked = 0
            for tk in t_keys:
                if tk.endswith(('hadamard_matrix', 'rot_matrix', 'rotation_matrix', 'hadamard')):
                    needs_convrot = True
                    break
                if not needs_convrot and tk.endswith('.comfy_quant') and cq_checked < 12:
                    offs = h_obj[tk].get('data_offsets') if isinstance(h_obj.get(tk), dict) else None
                    if isinstance(offs, (list, tuple)) and len(offs) >= 2 and 0 < (int(offs[1]) - int(offs[0])) <= 512:
                        fh.seek(8 + h_len + int(offs[0]))
                        raw_cq = bytes((b for b in fh.read(int(offs[1]) - int(offs[0])) if b != 0))
                        try:
                            cq_d = json.loads(raw_cq.decode('utf-8', errors='ignore').strip())
                            fmt = str(cq_d.get('format', '') or '').lower()
                            if fmt not in ('convrot_w4a4', 'asym_w4a8_int8', 'w6a8_int8', 'nvfp4', 'mxfp8'):
                                has_crot = (bool(cq_d.get('convrot', False)) or 'convrot' in fmt) and (fmt not in comfy_native_algos)
                                if has_crot or ('rowwise' in fmt and fmt not in comfy_native_algos) or (fmt and fmt not in comfy_native_algos):
                                    needs_convrot = True
                                    break
                        except Exception:
                            pass
                        cq_checked += 1
        res['needs_convrot_dequant'] = needs_convrot
        has_any_cq = any(tk.endswith('.comfy_quant') for tk in t_keys)
        has_scaled_fp8_marker = ('scaled_fp8' in h_obj) or any(tk.endswith('.scaled_fp8') for tk in t_keys[:64])
        has_f8_weights = any(isinstance(h_obj.get(tk), dict) and h_obj[tk].get('dtype') == 'F8_E4M3' for tk in t_keys[:256])
        has_w_scale = any(tk.endswith(('.weight_scale', '.scale_weight')) for tk in t_keys[:256])
        res['has_unmarked_scaled_fp8'] = bool(
            has_f8_weights and has_w_scale and ('_quantization_metadata' not in meta) and (not has_any_cq) and (not has_scaled_fp8_marker)
        )
        has_lora = any(('.lora_up' in k or '.lora_down' in k or '.lora.up' in k or '.lora.down' in k or '.lora_A' in k or '.lora_B' in k or '.hada_w1' in k for k in t_keys[:64]))
        has_diff = any(('double_blocks.' in k or 'single_blocks.' in k or 'patch_embedding.' in k or 'joint_blocks.' in k or 'down_blocks.' in k or 'input_blocks.' in k or 'condition_proj.' in k or 'audio_in.' in k or 'transformer_blocks.' in k or 'video_embedder.' in k or 'shared_block_modulation' in k or 'layers.0.proj.' in k or 'llm_adapter.' in k or 'img_in.' in k or 'blocks.0.self_attn' in k or 'blocks.0.attn' in k for k in t_keys))
        has_vae = any(('decoder.conv_in' in k or 'encoder.conv_in' in k or 'first_stage_model.decoder' in k for k in t_keys))
        has_te = any(('text_model.' in k or 'model.layers.0.self_attn' in k or 'visual.blocks.0' in k or 'encoder.block.0.layer.0' in k or 'token_embd.weight' in k for k in t_keys))
        if has_lora and not has_diff:
            res['role'] = 'lora'
        elif has_vae and not has_diff:
            res['role'] = 'vae'
        elif has_te and not has_diff:
            res['role'] = 'text_encoder'
        elif has_diff:
            full_path_low = str(fpath or '').replace('\\', '/').lower()
            has_anima = any('llm_adapter.' in k for k in t_keys)
            has_moss_image = (not has_anima) and (
                any(('shared_block_modulation' in k or 'video_head_modulation' in k or 'proj.ffn_up_gate' in k for k in t_keys))
                or (any('video_embedder.' in k for k in t_keys) and any('final_linear_video.' in k for k in t_keys))
            )
            has_h3_core = any(('condition_proj.' in k or 'vid_in.' in k or 'joint_blocks.' in k for k in t_keys))
            has_h3_audio = any(('audio_in.' in k or 'audio_out.' in k or 'audio_blocks.' in k or 'audio_patch_proj' in k for k in t_keys))
            is_h3_vid_name = any(vt in fn_low for vt in ('fl2va', 'ref2va', 'i2va', 't2va', 'video'))
            is_h3_img_name = (
                ('minimax' in full_path_low or 'hailuo' in full_path_low or bool(re.search(r'(?:^|[/\s_\-.])h3(?:[/\s_\-.]|$|\d)', full_path_low)))
                and ('image' in full_path_low or bool(re.search(r'(?:^|[/\s_\-.])(?:img|t2i|i2i)(?:[/\s_\-.]|$)', full_path_low)))
                and (not is_h3_vid_name)
                and not any(nt in fn_low for nt in ('_vae', 'vae.', 'video_vae', 'audio_vae', 'image_vae', 'text_encoder', 'qwen3vl', 'image_pe', 'image-pe'))
            )
            has_h3_image = (not has_anima) and (not has_moss_image) and (
                is_h3_img_name
                or (has_h3_core and not has_h3_audio and not is_h3_vid_name)
            )
            has_h3 = (not has_anima) and (not has_moss_image) and (not has_h3_image) and (has_h3_core or has_h3_audio)
            patch_5d_ch = 0
            for pk in ('patch_embedding.weight', 'model.diffusion_model.patch_embedding.weight', 'diffusion_model.patch_embedding.weight', 'img_in.proj.weight'):
                if pk in h_obj and isinstance(h_obj[pk], dict) and isinstance(h_obj[pk].get('shape'), list) and len(h_obj[pk]['shape']) == 5:
                    patch_5d_ch = int(h_obj[pk]['shape'][1])
                    break
            has_vid_attn = any(('temporal_transformer' in k or 'temp_attentions' in k or 'spatio_temporal' in k or 'txt_in.individual_token_refiner' in k or 'caption_projection' in k for k in t_keys))
            has_sdxl_unet = any((
                'model.diffusion_model.input_blocks.' in k
                or 'diffusion_model.input_blocks.' in k
                or k.startswith('input_blocks.')
                or 'label_emb.0.0.weight' in k
                or 'conditioner.embedders.1.' in k
            ) for k in t_keys)
            res['has_embedded_clip'] = bool(has_te)
            res['has_embedded_vae'] = bool(has_vae)
            if has_anima:
                res['role'] = 'image_unet'
                res['arch'] = 'anima'
            elif has_moss_image:
                res['role'] = 'image_unet'
                res['arch'] = 'moss_image'
            elif has_h3_image:
                res['role'] = 'image_unet'
                res['arch'] = 'minimax_image'
            elif has_h3:
                res['role'] = 'video_unet'
                res['arch'] = 'minimax_h3'
            elif patch_5d_ch > 0:
                res['role'] = 'video_unet'
                res['arch'] = 'wan22' if patch_5d_ch >= 36 else 'wan21'
            elif has_vid_attn:
                res['role'] = 'video_unet'
                res['arch'] = 'hunyuan_video' if any('individual_token_refiner' in k for k in t_keys) else 'ltxv'
            elif has_sdxl_unet:
                res['role'] = 'image_unet'
                meta_blob = json.dumps(meta, ensure_ascii=False).lower() if isinstance(meta, dict) else ''
                if any((ik in fn_low or ik in meta_blob for ik in ('illustrious', 'ilxl', 'noobai', 'noob', 'wai-nsfw', 'wai_nsfw', 'oneobsession', 'obsessed', 'hassaku', 'novaanime', 'nova_anime', 'prefect', 'miaomiao', 'amanatsu', 'cyberillustrious'))):
                    res['arch'] = 'illustrious'
                elif any((pk in fn_low or pk in meta_blob for pk in ('pony', 'pdxl', 'autismmix'))):
                    res['arch'] = 'pony'
                else:
                    res['arch'] = 'sdxl'
            else:
                res['role'] = 'image_unet'
                res['arch'] = 'flux'
        _SAFETENSORS_SIG_CACHE[ckey] = res
    except Exception:
        pass
    return res

def _resolve_candidate_model_path(rel_name: str) -> str:
    for fk in ('diffusion_models', 'unet', 'checkpoints', 'vae', 'text_encoders', 'clip'):
        if fk in folder_paths.folder_names_and_paths:
            p = folder_paths.get_full_path(fk, rel_name)
            if p and os.path.exists(p):
                return str(p)
    return ''

def _is_non_unet_or_image_only_for_video(rel_name: str) -> bool:
    r_low = str(rel_name or '').lower()
    b_low = os.path.basename(r_low)
    if b_low.endswith('.json') or any(tag in b_low for tag in ('_ez_fp8_e4m3fn_cache', '_ez_fp16_vae_cache', '_ez_hadamard_v2_fp8', '_ez_hadamard_v2_fp16_vae')):
        return True
    full_p = _resolve_candidate_model_path(rel_name)
    if full_p and full_p.lower().endswith(('.safetensors', '.sft')):
        sig = _inspect_safetensors_header(full_p)
        if sig['role'] in ('lora', 'vae', 'text_encoder', 'image_unet'):
            return True
        if sig['role'] == 'video_unet':
            return False
    if any((k in b_low for k in ('qwen3vl', 'qwen3-vl', 'qwen3_vl', 'qwen2.5-vl', 'qwen-vl', 'qwen_vl', 'huihui', 't5xxl', 'umt5', 'clip_l', 'clip_g', 'llava', 'mmproj', 'florence', 'text_encoder', '_vae', 'video_vae', 'audio_vae'))):
        return True
    if b_low in ('ae.safetensors', 'ae.sft', 'qwen_image_vae.safetensors', 'wan_2.1_vae.safetensors', 'wan_2.2_vae.safetensors', 'sdxl_vae.safetensors'):
        return True
    if any((ik in b_low for ik in ('krea', 'flux', 'sdxl', 'pony', 'illustrious', 'juggernaut', 'qwen_image', 'qwen-image', 'moss_image', 'moss-image', 'mossimage'))) and not any((vk in r_low for vk in ('minimax', 'h3', 'fl2va', 'ref2va', 'singularity', 'prism', 'wan', 'ltx'))):
        return True
    if ('animatediff' not in r_low and 'inanime' not in r_low) and (bool(re.search(r'(?:^|[/\s_\-.])anima(?:[/\s_\-.]|$|v\d|\d)', r_low.replace('\\', '/'))) or 'circlestone' in r_low):
        return True
    r_norm_v = r_low.replace('\\', '/')
    if ('minimax' in r_norm_v or 'hailuo' in r_norm_v or bool(re.search(r'(?:^|[/\s_\-.])h3(?:[/\s_\-.]|$|\d)', r_norm_v))) and ('image' in r_norm_v or bool(re.search(r'(?:^|[/\s_\-.])(?:img|t2i|i2i)(?:[/\s_\-.]|$)', r_norm_v))) and not any((vk in b_low for vk in ('fl2va', 'ref2va', 'i2va', 't2va', 'video'))):
        return True
    return False


def get_dynamic_video_unets():
    models = []
    for k in ('diffusion_models', 'unet', 'checkpoints', 'unet_gguf'):
        if k in folder_paths.folder_names_and_paths:
            models.extend(folder_paths.get_filename_list(k))
    cleaned = sorted((m for m in set(models) if not _is_non_unet_or_image_only_for_video(m)))
    return cleaned if cleaned else ['None']

def get_dynamic_video_clips():
    clips = []
    for k in ('text_encoders', 'clip', 'clip_gguf'):
        if k in folder_paths.folder_names_and_paths:
            clips.extend(folder_paths.get_filename_list(k))
    cleaned = sorted(set(clips))
    return cleaned if cleaned else ['None']

def get_dynamic_video_vaes():
    vaes = folder_paths.get_filename_list('vae') if 'vae' in folder_paths.folder_names_and_paths else []
    cleaned = sorted((v for v in set(vaes) if not any(tag in str(v).lower() for tag in ('_ez_fp16_vae_cache', '_ez_hadamard_v2_fp16_vae'))))
    return ['None'] + cleaned if cleaned else ['None']

def get_dynamic_video_loras(lock_turbo_only: bool=False):
    all_loras = sorted(set(folder_paths.get_filename_list('loras'))) if 'loras' in folder_paths.folder_names_and_paths else []
    if not lock_turbo_only:
        return ['None'] + all_loras
    turbo_tokens = ('turbo', 'step', 'distill', 'hyper', 'lightning', 'fast')
    turbo_only = [l for l in all_loras if any((t in l.lower() for t in turbo_tokens))]
    return ['None'] + (turbo_only if turbo_only else all_loras)

def _parse_video_comfy_quant_tensor(cq_tensor) -> dict:
    if not isinstance(cq_tensor, torch.Tensor):
        return {}
    try:
        raw_bytes = bytes((b for b in cq_tensor.detach().cpu().to(dtype=torch.uint8).view(-1).tolist() if b != 0))
        return json.loads(raw_bytes.decode('utf-8', errors='ignore').strip())
    except Exception:
        return {}

def _pre_dequantize_video_convrot_state_dict(sd: dict, metadata: dict=None, model_path: str='', allow_fp8_cast: bool=False) -> bool:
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
    if not meta_layers and model_path:
        sidecar = _load_sidecar_quant_metadata(model_path)
        if isinstance(sidecar, dict):
            raw_qm = sidecar.get('_quantization_metadata', sidecar)
            if isinstance(raw_qm, str):
                try:
                    raw_qm = json.loads(raw_qm)
                except Exception:
                    raw_qm = {}
            if isinstance(raw_qm, dict):
                meta_layers = raw_qm.get('layers', raw_qm)
    import importlib as _il
    try:
        q_ops_mod = _il.import_module('comfy.quant_ops')
    except Exception:
        q_ops_mod = getattr(comfy, 'quant_ops', None)
    native_algos = set(getattr(q_ops_mod, 'QUANT_ALGOS', {}).keys()) | set(getattr(q_ops_mod, 'LAYOUTS', {}).keys()) | {
        'float8_e4m3fn', 'float8_e5m2', 'int8_tensorwise', 'int8_blockwise',
        'nvfp4', 'mxfp8', 'asym_w4a8_int8', 'w6a8_int8', 'convrot_w4a4',
    }
    bname_low = os.path.basename(str(model_path or '')).lower()
    file_name_has_convrot = 'convrot' in bname_low and 'mixed_int4' not in bname_low
    use_bf16 = hasattr(comfy.model_management, 'should_use_bf16') and comfy.model_management.should_use_bf16()
    fallback_fp16_dtype = torch.bfloat16 if use_bf16 else torch.float16
    fp8_dtype = getattr(torch, 'float8_e4m3fn', fallback_fp16_dtype) if allow_fp8_cast else fallback_fp16_dtype
    fp16_keep_tokens = (
        'patch_embedding', 'img_in', 'vid_in', 'audio_in', 'txt_in', 'condition_proj',
        'final_layer', 'proj_out', 'audio_out', 'norm', 'time_embed', 'vector_in',
        'guidance_in', 'modulation', 'adaln', 'embed',
    )
    calc_dev = comfy.model_management.get_torch_device() if torch.cuda.is_available() else torch.device('cpu')
    weight_keys = [k for k in list(sd.keys()) if k.endswith('.weight') or k == 'weight']
    modified = False
    for w_key in weight_keys:
        w_t = sd.get(w_key, None)
        if not isinstance(w_t, torch.Tensor) or w_t.dtype != torch.int8:
            continue
        prefix = w_key[:-6]
        layer_name = prefix[:-1] if prefix.endswith('.') else prefix
        cq_key = prefix + 'comfy_quant'
        q_cfg = _parse_video_comfy_quant_tensor(sd.get(cq_key, None))
        if not q_cfg and isinstance(meta_layers, dict):
            cand_m = (
                meta_layers.get(layer_name)
                or meta_layers.get(f'diffusion_model.{layer_name}')
                or meta_layers.get(f'model.diffusion_model.{layer_name}')
            )
            q_cfg = cand_m if isinstance(cand_m, dict) else {}
        q_fmt = str(q_cfg.get('format', '') or '').lower()
        if q_fmt in ('convrot_w4a4', 'asym_w4a8_int8', 'w6a8_int8', 'nvfp4', 'mxfp8') or 'w4' in q_fmt or 'int4' in q_fmt or 'fp4' in q_fmt:
            continue
        if q_fmt and q_fmt in native_algos and not bool(q_cfg.get('convrot', False)):
            continue
        scale_t = None
        for sc_suffix in ('weight_scale', 'scale_weight', 'weight.scale', 'scale'):
            if prefix + sc_suffix in sd and isinstance(sd[prefix + sc_suffix], torch.Tensor):
                scale_t = sd[prefix + sc_suffix]
                break
        has_rot_tensor = any((prefix + rs in sd for rs in ('hadamard_matrix', 'rot_matrix', 'rotation_matrix', 'hadamard')))
        layer_has_hadamard = (
            bool(q_cfg.get('convrot', False))
            or ('convrot' in q_fmt and q_fmt not in native_algos)
            or ('hadamard' in q_fmt)
            or has_rot_tensor
            or (file_name_has_convrot and q_cfg.get('convrot') is not False and not q_fmt and scale_t is not None)
        )
        unsupported_fmt = bool(q_fmt and q_fmt not in native_algos)
        layer_needs_dequant = layer_has_hadamard or ('rowwise' in q_fmt and q_fmt not in native_algos) or unsupported_fmt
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
                elif w_fp32.ndim >= 3 and blk > 0:
                    flat_in = int(w_fp32[0].numel())
                    if flat_in % blk == 0:
                        w_fp32 = (w_fp32.reshape(w_fp32.shape[0], -1, blk) @ rmat.T).reshape(w_fp32.shape)
                        explicit_rot = True
                break
        if not explicit_rot and layer_has_hadamard and (w_fp32.ndim >= 2):
            grp = int(q_cfg.get('convrot_groupsize') or q_cfg.get('group_size') or 256)
            flat_in = int(w_fp32.shape[1]) if w_fp32.ndim == 2 else int(w_fp32[0].numel())
            if grp >= 4 and flat_in % grp == 0:
                h_mat = _get_video_convrot_hadamard(grp, calc_dev, torch.float32)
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
        if isinstance(meta_layers, dict):
            for rm_ln in (layer_name, f'diffusion_model.{layer_name}', f'model.diffusion_model.{layer_name}'):
                meta_layers.pop(rm_ln, None)
        modified = True
    if modified:
        for k in ('last.down.weight', 'last.up.weight'):
            sd.pop(k, None)
        has_remaining_quant = any((k.endswith('.comfy_quant') for k in sd.keys()))
        if isinstance(metadata, dict):
            if not has_remaining_quant and not meta_layers:
                metadata.pop('_quantization_metadata', None)
            elif meta_layers and '_quantization_metadata' in metadata:
                metadata['_quantization_metadata'] = json.dumps({'format_version': 1, 'layers': meta_layers})
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    return modified

def _dequantize_video_rowwise_fallback(module, _load_from_state_dict, state_dict, prefix, local_metadata, strict, missing_keys, unexpected_keys, error_msgs):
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
    q_cfg = _parse_video_comfy_quant_tensor(state_dict.get(prefix + 'comfy_quant', None))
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
            h_mat = _get_video_convrot_hadamard(grp, w_fp32.device, torch.float32)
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

def _ensure_video_quant_compat(tier_profile: dict=None):
    import struct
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
                bp = Path(str(broken_path))
                stem_low = bp.stem.lower()
                is_minimax = any(k in stem_low for k in ('minimax', 'h3', 'vid_', 'wan', 'ltx', 'hunyuan'))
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

def _heal_unmarked_scaled_fp8_state_dict(sd: dict, metadata: dict = None) -> tuple:
    if not isinstance(sd, dict):
        return (metadata if isinstance(metadata, dict) else {}, 0)
    fp8_dt = getattr(torch, 'float8_e4m3fn', None)
    if fp8_dt is None:
        return (metadata if isinstance(metadata, dict) else {}, 0)
    import importlib as _il
    try:
        q_ops_mod = _il.import_module('comfy.quant_ops')
        has_native_fp8_ops = 'float8_e4m3fn' in getattr(q_ops_mod, 'QUANT_ALGOS', {})
    except Exception:
        has_native_fp8_ops = False
    use_bf16 = hasattr(comfy.model_management, 'should_use_bf16') and comfy.model_management.should_use_bf16()
    fb_dt = torch.bfloat16 if use_bf16 else torch.float16
    cq_tensor = torch.tensor(list(b'{"format":"float8_e4m3fn"}'), dtype=torch.uint8)
    healed_layers = {}
    healed_cnt = 0
    for w_key in list(sd.keys()):
        if not w_key.endswith('.weight'):
            continue
        w_t = sd.get(w_key)
        if not isinstance(w_t, torch.Tensor) or w_t.dtype != fp8_dt:
            continue
        prefix = w_key[:-len('weight')]
        sc_key = None
        for sc_sfx in ('weight_scale', 'scale_weight'):
            if prefix + sc_sfx in sd and isinstance(sd[prefix + sc_sfx], torch.Tensor):
                sc_key = prefix + sc_sfx
                break
        if sc_key is None or (prefix + 'comfy_quant' in sd):
            continue
        if has_native_fp8_ops:
            if sc_key != prefix + 'weight_scale':
                sd[prefix + 'weight_scale'] = sd.pop(sc_key)
            sd[prefix + 'comfy_quant'] = cq_tensor.clone()
            clean_ln = prefix[:-1] if prefix.endswith('.') else prefix
            for pfx in ('model.diffusion_model.', 'diffusion_model.'):
                if clean_ln.startswith(pfx):
                    clean_ln = clean_ln[len(pfx):]
            healed_layers[clean_ln] = {'format': 'float8_e4m3fn'}
        else:
            sc_t = sd.pop(sc_key).detach().to(dtype=torch.float32)
            sd[w_key] = (w_t.detach().to(dtype=torch.float32) * sc_t).to(dtype=fb_dt)
        healed_cnt += 1
    out_meta = dict(metadata) if isinstance(metadata, dict) else {}
    if healed_layers:
        out_meta['_quantization_metadata'] = json.dumps({'format_version': 1, 'layers': healed_layers}, separators=(',', ':'))
    return (out_meta, healed_cnt)


def _load_video_diffusion_model_convrot_safe(unet_path: str, tier_profile: dict=None, model_options: dict=None):
    _ensure_video_quant_compat(tier_profile)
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
                print(f'[EZ-05-CLEANUP] 🧹 Raderade skadad FP8-cachefil: {stale_cache.name}')
            except Exception:
                pass
    hdr_info = _inspect_safetensors_header(str(unet_path))
    if not hdr_info.get('needs_convrot_dequant', False) and not hdr_info.get('has_unmarked_scaled_fp8', False):
        try:
            if m_opts is not None:
                return comfy.sd.load_diffusion_model(str(unet_path), model_options=m_opts)
            return comfy.sd.load_diffusion_model(str(unet_path))
        except Exception:
            pass
    vram_gb = 16.0
    if torch.cuda.is_available():
        try:
            vram_gb = float(torch.cuda.get_device_properties(0).total_memory) / (1024.0 ** 3)
        except Exception:
            vram_gb = 16.0
    allow_fp8 = bool(vram_gb < 28.0)
    try:
        loaded = comfy.utils.load_torch_file(str(unet_path), return_metadata=True)
        (sd, metadata) = loaded if isinstance(loaded, tuple) and len(loaded) == 2 else (loaded, None)
    except TypeError:
        sd = comfy.utils.load_torch_file(str(unet_path))
        metadata = None
    if hdr_info.get('has_unmarked_scaled_fp8', False):
        metadata, healed_fp8_cnt = _heal_unmarked_scaled_fp8_state_dict(sd, metadata=metadata)
        if healed_fp8_cnt > 0:
            print(f'[EZ-05-FP8-GUARD] 🛡️ Räddade {healed_fp8_cnt} omarkerade scaled-FP8-lager i "{os.path.basename(str(unet_path))}" genom att injicera comfy_quant/_quantization_metadata i RAM (förhindrar schackrutekollaps).')
    was_dequantized = _pre_dequantize_video_convrot_state_dict(sd, metadata=metadata, model_path=str(unet_path), allow_fp8_cast=allow_fp8)
    has_rem_meta = isinstance(metadata, dict) and '_quantization_metadata' in metadata
    if was_dequantized and not has_rem_meta:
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

def _load_video_vae_convrot_safe(vae_path: str):
    if not vae_path:
        raise ValueError('[EZ-MINIMAX-H3] Ingen giltig Video-VAE vald i EZ [05]!')
    p_vae = Path(str(vae_path))
    for v_tag in ('_ez_fp16_vae_cache', '_ez_hadamard_v2_fp16_vae'):
        if p_vae.stem.endswith(v_tag):
            cand_v = p_vae.with_name(p_vae.name.replace(v_tag, ''))
            if cand_v.exists():
                p_vae = cand_v
                vae_path = str(cand_v)
    for stale_v_tag in ('_ez_fp16_vae_cache', '_ez_hadamard_v2_fp16_vae'):
        stale_v_path = p_vae.with_name(f'{p_vae.stem}{stale_v_tag}.safetensors')
        if stale_v_path.exists():
            try:
                stale_v_path.unlink()
            except Exception:
                pass
    try:
        loaded = comfy.utils.load_torch_file(str(vae_path), return_metadata=True)
        (vae_sd, vae_meta) = loaded if isinstance(loaded, tuple) and len(loaded) == 2 else (loaded, None)
    except TypeError:
        vae_sd = comfy.utils.load_torch_file(str(vae_path))
        vae_meta = None
    vae_hdr = _inspect_safetensors_header(str(vae_path))
    if vae_hdr.get('needs_convrot_dequant', False):
        _pre_dequantize_video_convrot_state_dict(vae_sd, metadata=vae_meta, model_path=str(vae_path), allow_fp8_cast=False)
        return comfy.sd.VAE(sd=vae_sd)
    try:
        return comfy.sd.VAE(sd=vae_sd, metadata=vae_meta)
    except TypeError:
        try:
            return comfy.sd.VAE(sd=vae_sd)
        except Exception:
            pass
    except Exception:
        pass
    _pre_dequantize_video_convrot_state_dict(vae_sd, metadata=vae_meta, model_path=str(vae_path), allow_fp8_cast=False)
    return comfy.sd.VAE(sd=vae_sd)

_PRISM_VIDEO_LORA_CACHE: dict = {}

_EZ05_AUDIO_SUBMODULE_TOKENS: tuple = (
    'audio', '.aud_', '_aud_', '.aud.',
    '.a_block', '_a_block',
    'attn_a', 'ff_a', 'mlp_a', 'norm_a', 'proj_a', 'mod_a', 'adaln_a',
    '.a_attn', '_a_attn', '.a_mlp', '_a_mlp', '.a_ff', '_a_ff',
    '.a_norm', '_a_norm', '.a_mod', '_a_mod', '.a_proj', '_a_proj',
    '.a_in.', '_a_in_', '.a_out.', '_a_out_', '.a_embed', '_a_embed',
    '.q_a.', '_q_a_', '.k_a.', '_k_a_', '.v_a.', '_v_a_', '.out_a.', '_out_a_',
    'to_q_a', 'to_k_a', 'to_v_a', 'to_out_a',
    'a_to_v', 'v_to_a', 'ax_to_vx', 'vx_to_ax',
    'vocoder', 'mel_', 'sound', 'speaker',
)


def _is_av_audio_lora_key(key_str: str) -> bool:
    low_k = str(key_str or '').lower()
    return any((tok in low_k for tok in _EZ05_AUDIO_SUBMODULE_TOKENS))


def _ez_prism_process_video_lora_sd(
    lora_sd: dict,
    primary_basis_map: dict = None,
    is_primary: bool = False,
    is_turbo: bool = False,
    tail_threshold: float = 0.065,
    orth_strength: float = 0.68,
    skip_audio: bool = False,
) -> dict:
    if not isinstance(lora_sd, dict) or not lora_sd:
        return lora_sd
    out_sd = dict(lora_sd)
    down_suffixes = ('.lora_down.weight', '.lora.down.weight', '.lora_a.weight', '_lora.down.weight')
    up_map = {
        '.lora_down.weight': '.lora_up.weight',
        '.lora.down.weight': '.lora.up.weight',
        '.lora_a.weight': '.lora_b.weight',
        '_lora.down.weight': '_lora.up.weight',
    }
    low_key_lookup = {str(k).lower(): k for k in lora_sd.keys()}
    try:
        with torch.no_grad():
            for k_down, v_down in list(lora_sd.items()):
                if not isinstance(v_down, torch.Tensor) or v_down.ndim != 2:
                    continue
                k_down_low = str(k_down).lower()
                matched_sfx = next((sfx for sfx in down_suffixes if k_down_low.endswith(sfx)), None)
                if not matched_sfx:
                    continue
                stem = str(k_down)[:-len(matched_sfx)]
                if (is_turbo or skip_audio) and _is_av_audio_lora_key(stem):
                    continue
                k_up = low_key_lookup.get((stem + up_map[matched_sfx]).lower())
                if not k_up:
                    continue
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
                                    s_clean = s_clean * min(1.03, e_orig / e_clean)
                                sqrt_s = torch.sqrt(torch.clamp(s_clean, min=0.0))
                                b_f32 = torch.matmul(qb, u_c) * sqrt_s.unsqueeze(0)
                                a_f32 = sqrt_s.unsqueeze(1) * torch.matmul(vh_c, qa.t())
                                modified_pair = True
                if modified_pair:
                    out_sd[k_down] = a_f32.to(device=orig_dev, dtype=orig_dt)
                    out_sd[k_up] = b_f32.to(device=orig_dev, dtype=orig_dt)
    except Exception:
        return lora_sd
    return out_sd


def _remap_video_lora_for_live_model(model, lora_sd: dict, lora_name: str = '') -> dict:
    """
    Live-model-introspecting Diffusers/PEFT -> ComfyUI LoRA normalizer & remapper.
    - Normalizes .lora.down/.lora.up, _lora.down/_lora.up, .lora_A/.lora_B -> ComfyUI .lora_down/.lora_up
    - Inspects live diffusion_model.named_modules() so native ComfyUI LoRAs pass untouched while
      unfused Diffusers MiniMax-H3 LoRAs (to_q/k/v, to_out.0, ff.net.0.proj, ff.net.2 across both
      transformer_blocks.* and token_refiner.refiner_blocks.*) are losslessly mapped via exact
      block-diagonal QKV fusion and SwiGLU gate/up half-swapping.
    """
    if not isinstance(lora_sd, dict) or not lora_sd or model is None:
        return lora_sd
    diff_m = getattr(getattr(model, 'model', None), 'diffusion_model', None)
    live_modules = {}
    if diff_m is not None and hasattr(diff_m, 'named_modules'):
        try:
            for m_name, m_obj in diff_m.named_modules():
                if m_name:
                    clean_mn = str(m_name)
                    if clean_mn.startswith('_orig_mod.'):
                        clean_mn = clean_mn[len('_orig_mod.'):]
                    live_modules[clean_mn] = m_obj
        except Exception:
            live_modules = {}
    if not live_modules:
        return lora_sd

    discovered_main_bases = []
    discovered_ref_bases = []
    seen_bases = set()
    for mn in live_modules.keys():
        m_b = re.match(r'^([A-Za-z0-9_.]*?)\.0\.(?:attn|self_attn|attn1|audio_attn|attn_a|mlp|ff|ffn|norm1)\b', mn)
        if m_b:
            b_root = m_b.group(1)
            if b_root not in seen_bases:
                seen_bases.add(b_root)
                if 'refiner' in b_root.lower():
                    discovered_ref_bases.append(b_root)
                else:
                    discovered_main_bases.append(b_root)

    ref_base_candidates = tuple(dict.fromkeys(
        discovered_ref_bases + [
            'token_refiner.blocks',
            'txt_in.individual_token_refiner.blocks',
            'token_refiner.refiner_blocks',
            'text_refiner.blocks',
            'refiner_blocks',
        ]
    ))
    main_base_candidates = tuple(dict.fromkeys(
        discovered_main_bases + [
            'blocks',
            'transformer_blocks',
            'joint_blocks',
            'single_transformer_blocks',
            'single_blocks',
            'double_blocks',
            'layers',
        ]
    ))

    def _strip_diff_pfx(k: str) -> str:
        s = str(k)
        changed = True
        while changed:
            changed = False
            for pfx in ('base_model.model.', 'model.diffusion_model.', 'diffusion_model.', 'transformer.', '_orig_mod.'):
                if s.startswith(pfx):
                    s = s[len(pfx):]
                    changed = True
        return s

    def _exists_live_prefix(cand_p: str) -> bool:
        return (cand_p in live_modules) or any(m.startswith(cand_p + '.') for m in live_modules)

    live_main_indices = sorted({
        int(m_b.group(1))
        for mn in live_modules.keys()
        for m_b in (re.match(r'^(?:transformer_blocks|blocks|joint_blocks|single_transformer_blocks|single_blocks|double_blocks|layers)\.(\d+)(?:\.|$)', mn),)
        if m_b
    })
    live_main_count = (max(live_main_indices) + 1) if live_main_indices else 0
    lora_main_indices = sorted({
        int(m_l.group(1))
        for rk in lora_sd.keys()
        for m_l in (re.search(r'(?:transformer_blocks|blocks|joint_blocks|single_transformer_blocks|single_blocks|double_blocks|layers)\.(\d+)\.', str(rk)),)
        if m_l
    })
    lora_max_idx = max(lora_main_indices) if lora_main_indices else -1
    pruned_drop_set = set()
    if lora_max_idx >= 49 and live_main_count == 49:
        # 49-block pruned MiniMax-H3 HyperFlow layout (original block 9 pruned)
        pruned_drop_set = {9}
    elif lora_max_idx >= 49 and live_main_count == 47:
        # 47-block pruned MiniMax-H3 HyperFlow Flash layout (original blocks 6, 21, 22 pruned)
        pruned_drop_set = {6, 21, 22}

    def _remap_pruned_block_idx(raw_idx_str: str) -> str:
        if not pruned_drop_set:
            return raw_idx_str
        i_val = int(raw_idx_str)
        if i_val in pruned_drop_set:
            return '__PRUNED_DROP__'
        shift_n = sum(1 for p_i in pruned_drop_set if p_i < i_val)
        return str(max(0, i_val - shift_n))

    def _resolve_block_prefix(blk_pfx: str) -> str:
        m_main_chk = re.match(
            r'^(?:transformer_blocks|blocks|joint_blocks|single_transformer_blocks|single_blocks|double_blocks|layers)\.(\d+)(.*)$',
            blk_pfx,
        )
        if m_main_chk and pruned_drop_set:
            mapped_i = _remap_pruned_block_idx(m_main_chk.group(1))
            if mapped_i == '__PRUNED_DROP__':
                return '__PRUNED_DROP__'
            tail = m_main_chk.group(2)
            for alt_root in main_base_candidates:
                cand = f'{alt_root}.{mapped_i}{tail}'
                if _exists_live_prefix(cand):
                    return cand
                if tail.startswith('.attn'):
                    rest_t = tail[len('.attn'):]
                    for alt_attn in ('.self_attn', '.attn1', '.cross_attn'):
                        cand_a = f'{alt_root}.{mapped_i}{alt_attn}{rest_t}'
                        if _exists_live_prefix(cand_a):
                            return cand_a
                elif tail.startswith('.self_attn'):
                    rest_t = tail[len('.self_attn'):]
                    for alt_attn in ('.attn', '.attn1'):
                        cand_a = f'{alt_root}.{mapped_i}{alt_attn}{rest_t}'
                        if _exists_live_prefix(cand_a):
                            return cand_a
                elif tail.startswith('.audio_attn'):
                    rest_t = tail[len('.audio_attn'):]
                    for alt_attn in ('.attn_a', '.a_attn'):
                        cand_a = f'{alt_root}.{mapped_i}{alt_attn}{rest_t}'
                        if _exists_live_prefix(cand_a):
                            return cand_a
        if _exists_live_prefix(blk_pfx):
            return blk_pfx
        m_ref = re.match(
            r'^(?:token_refiner\.refiner_blocks|token_refiner\.blocks|txt_in\.individual_token_refiner\.blocks|text_refiner\.blocks|refiner_blocks)\.(\d+)(.*)$',
            blk_pfx,
        )
        if m_ref:
            idx, tail = m_ref.group(1), m_ref.group(2)
            for alt_root in ref_base_candidates:
                cand = f'{alt_root}.{idx}{tail}'
                if _exists_live_prefix(cand):
                    return cand
        if m_main_chk:
            idx, tail = m_main_chk.group(1), m_main_chk.group(2)
            for alt_root in main_base_candidates:
                cand = f'{alt_root}.{idx}{tail}'
                if _exists_live_prefix(cand):
                    return cand
                if tail.startswith('.attn'):
                    rest_t = tail[len('.attn'):]
                    for alt_attn in ('.self_attn', '.attn1', '.cross_attn'):
                        cand_a = f'{alt_root}.{idx}{alt_attn}{rest_t}'
                        if _exists_live_prefix(cand_a):
                            return cand_a
                elif tail.startswith('.self_attn'):
                    rest_t = tail[len('.self_attn'):]
                    for alt_attn in ('.attn', '.attn1'):
                        cand_a = f'{alt_root}.{idx}{alt_attn}{rest_t}'
                        if _exists_live_prefix(cand_a):
                            return cand_a
                elif tail.startswith('.audio_attn'):
                    rest_t = tail[len('.audio_attn'):]
                    for alt_attn in ('.attn_a', '.a_attn'):
                        cand_a = f'{alt_root}.{idx}{alt_attn}{rest_t}'
                        if _exists_live_prefix(cand_a):
                            return cand_a
        return blk_pfx

    def _pick_live_target(base_pfx: str, leaf_candidates: tuple) -> str:
        resolved = _resolve_block_prefix(base_pfx)
        for leaf in leaf_candidates:
            cand = f'{resolved}.{leaf}' if resolved else leaf
            if cand in live_modules:
                return cand
        return ''

    def _mod_shape_ok(mod_name: str, out_dim: int, in_dim: int) -> bool:
        mod = live_modules.get(mod_name)
        if mod is None:
            return True
        w_obj = getattr(mod, 'weight', None)
        orig_sh = getattr(w_obj, 'orig_shape', None) or getattr(mod, 'orig_shape', None)
        if isinstance(orig_sh, (tuple, list, torch.Size)) and len(orig_sh) == 2:
            return (int(orig_sh[0]) == out_dim) and (int(orig_sh[1]) == in_dim)
        m_out = getattr(mod, 'out_features', None)
        m_in = getattr(mod, 'in_features', None)
        if isinstance(m_out, int) and isinstance(m_in, int) and m_out > 0 and m_in > 0:
            if (m_out == out_dim) and (m_in in (in_dim, in_dim // 2)):
                return True
            if (m_in == in_dim) and (m_out in (out_dim, out_dim // 2)):
                return True
            return False
        return True

    suffix_re = re.compile(
        r'^(.+?)(?:\.lora[._](down|up)|_lora\.(down|up)|\.lora_([ab])(?:\.default)?|\.(alpha))(?:\.weight)?$',
        flags=re.IGNORECASE,
    )

    parsed_entries = {}
    passthrough = {}
    needs_rewrite = False
    for raw_k, val in lora_sd.items():
        k_str = str(raw_k)
        k_low = k_str.lower()
        if any(tok in k_low for tok in ('lora_te', 'text_encoder', 'text_model', 'r_embedder', 'r_embed.', 'time_embedder')) or k_low == 'gate' or k_low.endswith('.gate'):
            passthrough[raw_k] = val
            continue
        if any(tok in k_low for tok in ('.hada_', '.lokr_', '.dora_scale')):
            passthrough[raw_k] = val
            continue
        m = suffix_re.match(k_str)
        if not m:
            passthrough[raw_k] = val
            continue
        raw_stem = m.group(1)
        clean_stem = _strip_diff_pfx(raw_stem)
        part_tok = (m.group(2) or m.group(3) or m.group(4) or m.group(5) or '').lower()
        if part_tok in ('down', 'a'):
            part = 'down'
        elif part_tok in ('up', 'b'):
            part = 'up'
        else:
            part = 'alpha'
        if ('.lora.down' in k_low) or ('.lora.up' in k_low) or (not k_str.startswith('diffusion_model.')) or (clean_stem not in live_modules) or bool(pruned_drop_set):
            needs_rewrite = True
        parsed_entries.setdefault(clean_stem, {})[part] = (raw_k, val)

    if not needs_rewrite or not parsed_entries:
        return lora_sd

    out_sd = dict(passthrough)
    qkv_buckets = {}
    stats = {'qkv_fused': 0, 'swiglu_swapped': 0, 'direct': 0, 'unmatched': 0, 'pruned_dropped': 0}
    unmatched_samples = []

    def _emit_pair(target_stem: str, pair_d: dict, swap_swiglu: bool = False):
        if target_stem == '__PRUNED_DROP__' or target_stem.startswith('__PRUNED_DROP__.'):
            stats['pruned_dropped'] += 1
            return
        if 'down' in pair_d:
            out_sd[f'diffusion_model.{target_stem}.lora_down.weight'] = pair_d['down'][1]
        if 'up' in pair_d:
            up_t = pair_d['up'][1]
            if swap_swiglu and isinstance(up_t, torch.Tensor) and up_t.ndim == 2 and (up_t.shape[0] % 2 == 0):
                half = up_t.shape[0] // 2
                up_t = torch.cat([up_t[half:], up_t[:half]], dim=0).contiguous()
                stats['swiglu_swapped'] += 1
            out_sd[f'diffusion_model.{target_stem}.lora_up.weight'] = up_t
        if 'alpha' in pair_d:
            out_sd[f'diffusion_model.{target_stem}.alpha'] = pair_d['alpha'][1]

    for stem, pair_d in parsed_entries.items():
        if not pruned_drop_set and stem in live_modules:
            _emit_pair(stem, pair_d, swap_swiglu=False)
            stats['direct'] += 1
            continue

        resolved_direct = _resolve_block_prefix(stem)
        if resolved_direct == '__PRUNED_DROP__' or resolved_direct.startswith('__PRUNED_DROP__.'):
            stats['pruned_dropped'] += 1
            continue
        if resolved_direct in live_modules:
            _emit_pair(resolved_direct, pair_d, swap_swiglu=False)
            stats['direct'] += 1
            continue

        m_qkv = re.match(r'^(.+)\.to_([qkv])$', stem)
        if m_qkv:
            attn_pfx, qkv_c = m_qkv.group(1), m_qkv.group(2)
            fused_target = _pick_live_target(attn_pfx, ('qkv_proj', 'qkv', 'to_qkv', 'wqkv'))
            if fused_target:
                qkv_buckets.setdefault(fused_target, {})[qkv_c] = pair_d
                continue
            sep_map = {'q': ('q_proj', 'to_q', 'q'), 'k': ('k_proj', 'to_k', 'k'), 'v': ('v_proj', 'to_v', 'v')}
            sep_target = _pick_live_target(attn_pfx, sep_map[qkv_c])
            if sep_target:
                _emit_pair(sep_target, pair_d, swap_swiglu=False)
                stats['direct'] += 1
                continue

        for out_sfx in ('.to_out.0', '.proj_out', '.out_proj', '.o_proj'):
            if stem.endswith(out_sfx):
                attn_pfx = stem[:-len(out_sfx)]
                out_target = _pick_live_target(attn_pfx, ('out_proj', 'proj_out', 'o_proj', 'proj', 'to_out.0', 'wo'))
                if out_target:
                    _emit_pair(out_target, pair_d, swap_swiglu=False)
                    stats['direct'] += 1
                    break
        else:
            out_target = ''
        if out_target:
            continue

        if stem.endswith('.ff.net.0.proj'):
            blk_pfx = stem[:-len('.ff.net.0.proj')]
            fc1_target = _pick_live_target(blk_pfx, ('mlp.fc1', 'ffn.fc1', 'ff.net.0.proj', 'ffn.0', 'mlp.gate_up_proj'))
            if fc1_target:
                do_swap = fc1_target.endswith(('.mlp.fc1', '.ffn.fc1'))
                _emit_pair(fc1_target, pair_d, swap_swiglu=do_swap)
                if not do_swap:
                    stats['direct'] += 1
                continue
            gate_t = _pick_live_target(blk_pfx, ('mlp.gate_proj', 'mlp.w1', 'ffn.w1', 'feed_forward.w1'))
            up_t_name = _pick_live_target(blk_pfx, ('mlp.up_proj', 'mlp.w3', 'ffn.w3', 'feed_forward.w3'))
            if gate_t and up_t_name and ('down' in pair_d) and ('up' in pair_d):
                up_tensor = pair_d['up'][1]
                if isinstance(up_tensor, torch.Tensor) and up_tensor.ndim == 2 and (up_tensor.shape[0] % 2 == 0):
                    half = up_tensor.shape[0] // 2
                    gate_pair = {'down': pair_d['down'], 'up': (pair_d['up'][0], up_tensor[:half].contiguous())}
                    up_pair = {'down': pair_d['down'], 'up': (pair_d['up'][0], up_tensor[half:].contiguous())}
                    if 'alpha' in pair_d:
                        gate_pair['alpha'] = pair_d['alpha']
                        up_pair['alpha'] = pair_d['alpha']
                    _emit_pair(gate_t, gate_pair, swap_swiglu=False)
                    _emit_pair(up_t_name, up_pair, swap_swiglu=False)
                    stats['direct'] += 2
                    continue

        if stem.endswith('.ff.net.2'):
            blk_pfx = stem[:-len('.ff.net.2')]
            fc2_target = _pick_live_target(blk_pfx, ('mlp.fc2', 'ffn.fc2', 'ff.net.2', 'ffn.2', 'mlp.down_proj', 'mlp.w2', 'ffn.w2', 'feed_forward.w2'))
            if fc2_target:
                _emit_pair(fc2_target, pair_d, swap_swiglu=False)
                stats['direct'] += 1
                continue

        # Fallback: preserve normalized ComfyUI keys even if unmatched so nothing is silently dropped
        _emit_pair(_resolve_block_prefix(stem), pair_d, swap_swiglu=False)
        stats['unmatched'] += 1
        if len(unmatched_samples) < 3:
            unmatched_samples.append(stem)

    # Exact block-diagonal QKV fusion: A_qkv = vstack([A_q, A_k, A_v]), B_qkv = block_diag(s_q*B_q, s_k*B_k, s_v*B_v)
    with torch.no_grad():
        for fused_target, qkv_map in qkv_buckets.items():
            if not all((c in qkv_map and 'down' in qkv_map[c] and 'up' in qkv_map[c]) for c in ('q', 'k', 'v')):
                for c_k, p_d in qkv_map.items():
                    _emit_pair(f'{fused_target}.{c_k}', p_d, swap_swiglu=False)
                    stats['unmatched'] += 1
                continue
            downs, ups = [], []
            in_dim = None
            orig_dt = None
            valid_triplet = True
            for c_k in ('q', 'k', 'v'):
                a_t = qkv_map[c_k]['down'][1]
                b_t = qkv_map[c_k]['up'][1]
                if not (isinstance(a_t, torch.Tensor) and isinstance(b_t, torch.Tensor) and a_t.ndim == 2 and b_t.ndim == 2):
                    valid_triplet = False
                    break
                r_c = int(a_t.shape[0])
                if r_c <= 0 or int(b_t.shape[1]) != r_c:
                    valid_triplet = False
                    break
                if in_dim is None:
                    in_dim = int(a_t.shape[1])
                    orig_dt = a_t.dtype
                elif int(a_t.shape[1]) != in_dim:
                    valid_triplet = False
                    break
                scale_c = 1.0
                if 'alpha' in qkv_map[c_k]:
                    al_t = qkv_map[c_k]['alpha'][1]
                    try:
                        al_val = float(al_t.item()) if isinstance(al_t, torch.Tensor) else float(al_t)
                        if al_val > 0.0:
                            scale_c = al_val / float(r_c)
                    except Exception:
                        scale_c = 1.0
                downs.append(a_t.detach().to(device='cpu', dtype=torch.float32))
                ups.append(b_t.detach().to(device='cpu', dtype=torch.float32) * float(scale_c))
            if not valid_triplet or not downs:
                continue
            total_out = sum(int(u.shape[0]) for u in ups)
            total_r = sum(int(d.shape[0]) for d in downs)
            if not _mod_shape_ok(fused_target, total_out, int(in_dim)):
                stats['unmatched'] += 3
                if len(unmatched_samples) < 3:
                    unmatched_samples.append(f'{fused_target}(shape {total_out}x{in_dim})')
                continue
            a_fused = torch.cat(downs, dim=0)
            b_fused = torch.zeros((total_out, total_r), dtype=torch.float32)
            r_off, c_off = 0, 0
            for u_t in ups:
                ro, co = int(u_t.shape[0]), int(u_t.shape[1])
                b_fused[r_off:r_off + ro, c_off:c_off + co] = u_t
                r_off += ro
                c_off += co
            out_dt = orig_dt if (orig_dt is not None and orig_dt.is_floating_point) else torch.bfloat16
            out_sd[f'diffusion_model.{fused_target}.lora_down.weight'] = a_fused.to(dtype=out_dt)
            out_sd[f'diffusion_model.{fused_target}.lora_up.weight'] = b_fused.to(dtype=out_dt)
            out_sd[f'diffusion_model.{fused_target}.alpha'] = torch.tensor(float(total_r), dtype=torch.float32)
            stats['qkv_fused'] += 1

    if stats['qkv_fused'] > 0 or stats['swiglu_swapped'] > 0 or stats['unmatched'] > 0:
        short_n = os.path.basename(str(lora_name or 'video_lora'))
        print(
            f"[EZ-05-LORA-REMAP] 🔄 Mappade '{short_n}' mot live-modell -> "
            f"QKV-fusions={stats['qkv_fused']} | SwiGLU-swaps={stats['swiglu_swapped']} | "
            f"direkt={stats['direct']} | omappade={stats['unmatched']}"
        )
        if unmatched_samples:
            live_sample = [
                mn for mn in live_modules.keys()
                if any(p in mn for p in ('.0.', 'blocks.0.', 'refiner'))
            ][:10]
            print(f"[EZ-05-LORA-REMAP] ℹ️ Omappade LoRA-nycklar (exempel): {unmatched_samples} | Live-modell (exempel): {live_sample}")
    return out_sd


_VOICE_LORA_NAME_RE = re.compile(
    r'(?:^|[\\/_.\-\s])(?:voice|voices|voicepack|voice_pack|voice_lora|audio_lora|vocal|vocals|accent|speech|narrator|speaker)(?:[\\/_.\-\s0-9]|$)',
    re.IGNORECASE,
)


def _is_voice_lora_name_or_meta(lora_name: str, meta: dict = None) -> bool:
    """
    Identifies dedicated Voice/Audio LoRAs via SafeTensors metadata or filename/folder tokens
    (e.g. british_voice.safetensors, voicepack_uk.safetensors, voice/emma.safetensors) without
    false-matching generic dual-branch AV visual LoRAs or Turbo/Distill LoRAs.
    """
    name_low = str(lora_name or '').strip().lower().replace('\\', '/')
    if any((tok in name_low for tok in ('turbo', 'step600', 'step_', 'distill', 'lcm', 'hyper'))):
        return False
    if isinstance(meta, dict):
        role_m = str(meta.get('ez_lora_role') or '').strip().lower()
        mod_m = str(meta.get('ez_lora_modality') or '').strip().lower()
        if role_m in ('voice', 'audio', 'audio_voice', 'voice_pack', 'voicepack'):
            return True
        if mod_m in ('audio_voice', 'audio_voice_lora', 'voice', 'audio', 'voice_lora'):
            return True
        if str(meta.get('ez_voice_lora') or '').strip().lower() in ('1', 'true', 'yes'):
            return True
    if not name_low or name_low == 'none':
        return False
    if any((tok in name_low for tok in ('voice_lora', '_voice_', 'audio_lora', 'audio/', 'voice/', 'voicepack', 'voice_pack'))):
        return True
    stem_low = os.path.splitext(name_low)[0]
    return bool(_VOICE_LORA_NAME_RE.search(stem_low))


def _apply_modality_separated_av_lora(model, clip, lora_sd: dict, video_strength: float, audio_strength: float, vis_strength: float=1.0, clip_strength: float=0.0, lora_name: str='', primary_basis_map: dict=None, is_primary_slot: bool=False, is_voice_lora: bool=False):
    v_str = float(video_strength)
    vis_str = float(vis_strength)
    a_str = float(audio_strength)
    c_str = float(clip_strength)
    name_low = str(lora_name or '').lower()
    is_turbo_lora = any((tok in name_low for tok in ('turbo', 'step600', 'step_', 'distill', 'lcm', 'hyper')))
    is_pre_prism_merged = any((tok in name_low for tok in ('ez_h3_', 'ez_krea2_', 'merged\\', 'merged/', '_prism_')))
    is_audio_only_request = (not is_turbo_lora) and (abs(v_str * vis_str) < 1e-05) and (abs(a_str) >= 1e-05)
    eff_voice_lora = bool(
        is_voice_lora
        or is_audio_only_request
        or _is_voice_lora_name_or_meta(lora_name)
    )
    if is_turbo_lora:
        eff_vis = v_str * vis_str
        eff_aud = v_str * a_str
        c_str = 0.0
    else:
        eff_vis = v_str * vis_str
        # Never zero out audio_strength when user intentionally sets video_strength=0.0 for a Voice/Audio LoRA!
        eff_aud = a_str if is_audio_only_request else (v_str * a_str)
        if eff_voice_lora and abs(a_str) >= 1e-05 and abs(eff_aud) < abs(a_str):
            # Dedicated Voice LoRAs must apply at full requested audio_strength (never double-attenuated by low slot video_strength)
            eff_aud = a_str
        has_te_keys = any(('lora_te' in str(k).lower() or 'text_encoder' in str(k).lower() or 'text_model' in str(k).lower() for k in lora_sd.keys()))
        if not has_te_keys:
            c_str = 0.0
    if abs(eff_vis) < 1e-05 and abs(eff_aud) < 1e-05 and (abs(c_str) < 1e-05):
        return (model, clip)
    lora_sd = _remap_video_lora_for_live_model(model, lora_sd, lora_name=lora_name)
    if isinstance(lora_sd, dict) and any(str(k).lower().endswith('.dora_scale') for k in lora_sd.keys()):
        m_opts_v = getattr(model, 'model_options', {}) if isinstance(getattr(model, 'model_options', None), dict) else {}
        u_v_low = str(m_opts_v.get('ez_unet_name', '') or '').lower()
        is_cross_or_quant_vid = (
            bool(m_opts_v.get('unet_has_baked_turbo', False))
            or bool(m_opts_v.get('ez_has_baked_turbo', False))
            or bool(primary_basis_map)
            or any(tk in u_v_low for tk in ('int8', 'convrot', 'fp8', 'nvfp4', 'fp4', 'singularity', '10eros', 'pikaflex', 'dmad', 'dasiwa', 'prism', 'turbo', 'merged'))
        )
        if is_cross_or_quant_vid:
            lora_sd = {k: v for k, v in lora_sd.items() if not str(k).lower().endswith('.dora_scale')}
    mute_audio_branch = abs(eff_aud) < 1e-05
    mute_visual_branch = abs(eff_vis) < 1e-05
    non_te_keys_05 = [
        str(k) for k in lora_sd.keys()
        if not (('lora_te' in str(k).lower()) or ('text_encoder' in str(k).lower()) or ('text_model' in str(k).lower()))
    ]
    n_non_te_05 = len(non_te_keys_05)
    n_aud_keys_05 = sum(1 for k in non_te_keys_05 if _is_av_audio_lora_key(k))
    # MiniMax-H3 Voice LoRAs train the 50 unified Joint-AV DiT blocks (blocks.0..49) plus optionally a few
    # audio_embedder/audio_proj head keys (<25% of keys). Dropping non-'audio_' keys when video_strength=0
    # would wipe 95-100% of the Voice LoRA weights and silence the voice!
    is_unified_block_voice_lora = (n_aud_keys_05 == 0) or (
        eff_voice_lora and n_non_te_05 > 0 and (float(n_aud_keys_05) / float(n_non_te_05)) < 0.30
    )
    shared_block_voice_passthrough = bool(
        (not mute_audio_branch)
        and is_unified_block_voice_lora
        and (mute_visual_branch or eff_voice_lora)
    )
    if eff_voice_lora or shared_block_voice_passthrough:
        # Preserve vocal timbre/formants intact: never let visual PRISM orthogonalization crush a Voice LoRA,
        # and never pollute primary_basis_map with voice directions.
        lora_sd = _ez_prism_process_video_lora_sd(
            lora_sd,
            primary_basis_map=None,
            is_primary=False,
            is_turbo=False,
            tail_threshold=0.0,
            orth_strength=0.0,
            skip_audio=False,
        )
    else:
        eff_orth_strength = 0.68 if is_turbo_lora else (0.12 if is_pre_prism_merged else 0.55)
        lora_sd = _ez_prism_process_video_lora_sd(
            lora_sd,
            primary_basis_map=primary_basis_map,
            is_primary=bool(is_primary_slot and not is_turbo_lora),
            is_turbo=is_turbo_lora,
            tail_threshold=0.0 if (is_turbo_lora or is_pre_prism_merged) else 0.05,
            orth_strength=eff_orth_strength,
            skip_audio=mute_audio_branch,
        )
    target_clip = clip if abs(c_str) >= 1e-05 else None
    if shared_block_voice_passthrough:
        non_te_sd = {
            k: v for (k, v) in lora_sd.items()
            if (target_clip is not None) or not (('lora_te' in str(k).lower()) or ('text_encoder' in str(k).lower()) or ('text_model' in str(k).lower()))
        }
        if not non_te_sd:
            return (model, clip)
        print(f'[EZ-05-VOICE-LORA] 🎙️ Applying MiniMax-H3 Shared-Block Voice LoRA "{os.path.basename(str(lora_name))}" @ audio_strength={eff_aud:.2f} ({len(non_te_sd)} tensors)')
        (out_m, out_c) = comfy.sd.load_lora_for_models(model, target_clip, non_te_sd, eff_aud, c_str)
        return (out_m, out_c if target_clip is not None else clip)
    if abs(eff_vis - eff_aud) <= 0.0001 and (not mute_audio_branch) and (not mute_visual_branch):
        (out_m, out_c) = comfy.sd.load_lora_for_models(model, target_clip, lora_sd, eff_vis, c_str)
        return (out_m, out_c if target_clip is not None else clip)
    up_tokens = ('.lora_up', '.lora.up', '.lora_b', '.hada_w1', '.lokr_w1')
    base_str = eff_vis if not mute_visual_branch else eff_aud
    ratio = eff_aud / base_str if abs(base_str) >= 1e-05 else 0.0
    adjusted_sd = {}
    for (k, val) in lora_sd.items():
        low_k = str(k).lower()
        is_te_key = ('lora_te' in low_k) or ('text_encoder' in low_k) or ('text_model' in low_k)
        if is_te_key:
            if target_clip is not None:
                adjusted_sd[k] = val
            continue
        is_aud_key = _is_av_audio_lora_key(low_k)
        if is_aud_key and mute_audio_branch:
            continue
        if (not is_aud_key) and mute_visual_branch:
            continue
        is_up_weight = any((tok in low_k for tok in up_tokens))
        if isinstance(val, torch.Tensor) and is_up_weight and is_aud_key and (not mute_visual_branch):
            adjusted_sd[k] = val * float(ratio)
        else:
            adjusted_sd[k] = val
    if not adjusted_sd:
        return (model, clip)
    (out_m, out_c) = comfy.sd.load_lora_for_models(model, target_clip, adjusted_sd, base_str, c_str)
    return (out_m, out_c if target_clip is not None else clip)

def project_qwen_vl_hidden_to_h3_32b(x: torch.Tensor, expected_dim: int = 5120, learned_proj_sd: dict = None) -> torch.Tensor:
    """
    Projects Qwen3-VL 4B (2560-dim) or 8B (4096-dim) hidden states into MiniMax-H3 32B (5120-dim)
    conditioning space using either a learned linear+residual adapter or an energy-preserving
    orthogonal Hadamard residual expansion.
    """
    if not isinstance(x, torch.Tensor) or x.ndim < 2:
        return x
    in_dim = int(x.shape[-1])
    if expected_dim <= 0 or in_dim == expected_dim:
        return x
    if isinstance(learned_proj_sd, dict):
        w_lin = learned_proj_sd.get('proj.weight') if isinstance(learned_proj_sd.get('proj.weight'), torch.Tensor) else learned_proj_sd.get('weight')
        b_lin = learned_proj_sd.get('proj.bias') if isinstance(learned_proj_sd.get('proj.bias'), torch.Tensor) else learned_proj_sd.get('bias')
        if isinstance(w_lin, torch.Tensor) and w_lin.ndim == 2 and tuple(w_lin.shape) == (expected_dim, in_dim):
            x_f = x.float()
            out_f = torch.nn.functional.linear(x_f, w_lin.to(device=x.device, dtype=torch.float32), b_lin.to(device=x.device, dtype=torch.float32) if isinstance(b_lin, torch.Tensor) else None)
            w_res = learned_proj_sd.get('res_gate')
            if isinstance(w_res, torch.Tensor) and w_res.numel() == 1:
                out_f = out_f * float(w_res.item())
            return out_f.to(dtype=x.dtype)
    if in_dim > expected_dim:
        return x[..., :expected_dim].contiguous()
    if in_dim * 2 == expected_dim:
        # 2560 -> 5120 (Qwen3-VL 4B): energy-matched dual-band orthogonal sign-flipped expansion
        x_rms = torch.sqrt(torch.mean(x.float() ** 2, dim=-1, keepdim=True) + 1e-06)
        half = in_dim // 2
        band_b = torch.cat([x[..., half:], -x[..., :half]], dim=-1) if half > 0 else x
        cat_x = torch.cat([x, band_b], dim=-1).float()
        cat_rms = torch.sqrt(torch.mean(cat_x ** 2, dim=-1, keepdim=True) + 1e-06)
        return (cat_x * (x_rms / cat_rms)).to(dtype=x.dtype).contiguous()
    # 4096 -> 5120 (Qwen3-VL 8B) or general d_in < expected_dim residual orthogonal fold
    rem = expected_dim - in_dim
    x_f = x.float()
    x_rms = torch.sqrt(torch.mean(x_f ** 2, dim=-1, keepdim=True) + 1e-06)
    if rem <= in_dim:
        stride = max(1, in_dim // max(1, rem))
        idx = torch.arange(0, rem * stride, stride, device=x.device)[:rem] % in_dim
        idx_alt = (idx + max(1, in_dim // 3)) % in_dim
        tail = 0.70710678 * (x_f.index_select(-1, idx) - x_f.index_select(-1, idx_alt))
    else:
        reps = (expected_dim + in_dim - 1) // in_dim
        tiled = x_f.repeat(*([1] * (x_f.ndim - 1)), reps)[..., :expected_dim]
        tiled_rms = torch.sqrt(torch.mean(tiled ** 2, dim=-1, keepdim=True) + 1e-06)
        return (tiled * (x_rms / tiled_rms)).to(dtype=x.dtype).contiguous()
    out_f = torch.cat([x_f, tail], dim=-1)
    out_rms = torch.sqrt(torch.mean(out_f ** 2, dim=-1, keepdim=True) + 1e-06)
    return (out_f * (x_rms / out_rms)).to(dtype=x.dtype).contiguous()


def _discover_learned_qwen_to_h3_proj_sd(in_dim: int, out_dim: int = 5120) -> dict:
    cache_attr = f'_EZ_QWEN_PROJ_{in_dim}_{out_dim}'
    cached = globals().get(cache_attr, None)
    if cached is not None:
        return cached
    found_sd = {}
    for cat in ('text_encoders', 'clip', 'loras'):
        try:
            if cat not in folder_paths.folder_names_and_paths:
                continue
            for fn in folder_paths.get_filename_list(cat):
                fn_low = str(fn).lower()
                if any(k in fn_low for k in ('clipproj', 'qwen_proj', 'h3_proj', 'cond_proj')) and fn_low.endswith(('.safetensors', '.sft')):
                    full_p = folder_paths.get_full_path(cat, fn)
                    if full_p and os.path.isfile(full_p):
                        sd_cand = comfy.utils.load_torch_file(full_p, safe_load=True)
                        w_c = sd_cand.get('proj.weight', sd_cand.get('weight'))
                        if isinstance(w_c, torch.Tensor) and tuple(w_c.shape) == (out_dim, in_dim):
                            found_sd = sd_cand
                            break
            if found_sd:
                break
        except Exception:
            continue
    globals()[cache_attr] = found_sd
    return found_sd


def parse_lora_modality_and_sigma_schedule(raw_config, slot_count: int = 12) -> dict:
    """
    Parses per-slot LoRA modality isolation ('joint_av', 'video_only', 'audio_only')
    and active denoising sigma window [sigma_start, sigma_end] + continuation damping factor.
    """
    parsed = {}
    raw_obj = raw_config
    if isinstance(raw_config, str):
        s_clean = raw_config.strip()
        if s_clean.startswith('{'):
            try:
                raw_obj = json.loads(s_clean)
            except Exception:
                raw_obj = {}
        else:
            raw_obj = {}
    if not isinstance(raw_obj, dict):
        raw_obj = {}
    for slot_idx in range(1, max(1, int(slot_count)) + 1):
        entry = raw_obj.get(str(slot_idx)) or raw_obj.get(f'slot_{slot_idx}') or raw_obj.get(slot_idx) or {}
        if not isinstance(entry, dict):
            entry = {}
        mod = str(entry.get('modality', 'auto') or 'auto').strip().lower()
        if mod not in ('auto', 'joint_av', 'video_only', 'audio_only'):
            mod = 'auto'
        s_start = max(0.0, min(1.0, float(entry.get('sigma_start', 1.0) if entry.get('sigma_start') is not None else 1.0)))
        s_end = max(0.0, min(s_start, float(entry.get('sigma_end', 0.0) if entry.get('sigma_end') is not None else 0.0)))
        cont_damp = max(0.1, min(1.0, float(entry.get('continuation_damping', 0.5) if entry.get('continuation_damping') is not None else 0.5)))
        parsed[slot_idx] = {
            'modality': mod,
            'sigma_start': round(s_start, 4),
            'sigma_end': round(s_end, 4),
            'continuation_damping': round(cont_damp, 3),
        }
    return parsed


def evaluate_sigma_window_gate(current_sigma: float, sigma_start: float = 1.0, sigma_end: float = 0.0, feather_width: float = 0.03) -> float:
    """
    Returns smooth [0.0..1.0] gate weight for a LoRA active only within [sigma_end, sigma_start].
    """
    sig = max(0.0, min(1.0, float(current_sigma)))
    hi = max(0.0, min(1.0, float(sigma_start)))
    lo = max(0.0, min(hi, float(sigma_end)))
    if hi >= 0.999 and lo <= 0.001:
        return 1.0
    if sig > hi + feather_width or sig < lo - feather_width:
        return 0.0
    w_hi = 1.0 if (hi >= 0.999 or sig <= hi) else max(0.0, 1.0 - (sig - hi) / max(1e-05, feather_width))
    w_lo = 1.0 if (lo <= 0.001 or sig >= lo) else max(0.0, 1.0 - (lo - sig) / max(1e-05, feather_width))
    return float(max(0.0, min(1.0, w_hi * w_lo)))


def attach_int8_swiglu_safe_fc2_lora_hook(module, lora_down: torch.Tensor, lora_up: torch.Tensor, scale: float, sigma_gate_state: dict = None) -> bool:
    """
    Attaches a non-dequantizing forward hook onto fused INT8 SwiGLU mlp.fc2 modules
    (where module.linear_input_act == 'swiglu' takes pre-SwiGLU [2*H] input while standard
    LoRA down expects post-SwiGLU [H] input), preserving INT8 TensorCore execution.
    """
    if module is None or not isinstance(lora_down, torch.Tensor) or not isinstance(lora_up, torch.Tensor):
        return False
    a_cpu = lora_down.detach().float().cpu()
    b_cpu = lora_up.detach().float().cpu()
    in_rank_dim = int(a_cpu.shape[1]) if a_cpu.ndim == 2 else 0
    if in_rank_dim <= 0:
        return False

    def _fc2_swiglu_lora_hook(mod, args, output):
        if not args or not isinstance(args[0], torch.Tensor) or not isinstance(output, torch.Tensor):
            return output
        gate_mult = 1.0
        if isinstance(sigma_gate_state, dict):
            cur_sig = float(sigma_gate_state.get('current_sigma', 1.0))
            gate_mult = evaluate_sigma_window_gate(
                cur_sig,
                sigma_start=float(sigma_gate_state.get('sigma_start', 1.0)),
                sigma_end=float(sigma_gate_state.get('sigma_end', 0.0)),
            )
            if bool(sigma_gate_state.get('is_linked_continuation', False)):
                gate_mult *= float(sigma_gate_state.get('continuation_damping', 1.0))
        if abs(gate_mult * float(scale)) < 1e-06:
            return output
        x_in = args[0]
        if int(x_in.shape[-1]) == in_rank_dim * 2:
            half_d = in_rank_dim
            x_act = torch.nn.functional.silu(x_in[..., :half_d].float()) * x_in[..., half_d:].float()
        elif int(x_in.shape[-1]) == in_rank_dim:
            x_act = x_in.float()
        else:
            return output
        dev = output.device
        a_d = a_cpu.to(device=dev, dtype=torch.float32)
        b_d = b_cpu.to(device=dev, dtype=torch.float32)
        delta = torch.nn.functional.linear(torch.nn.functional.linear(x_act, a_d), b_d) * float(scale * gate_mult)
        return output + delta.to(dtype=output.dtype)

    module.register_forward_hook(_fc2_swiglu_lora_hook)
    return True


def _minimax_cond_proj_pre_hook(module, args):
    if not args or not isinstance(args[0], torch.Tensor):
        return None
    x = args[0]
    w = getattr(module, 'weight', None)
    orig_sh = getattr(w, 'orig_shape', None) or getattr(module, 'orig_shape', None)
    if isinstance(orig_sh, (tuple, list, torch.Size)) and len(orig_sh) >= 2:
        expected_in = int(orig_sh[1])
    else:
        expected_in = int(w.shape[1]) if isinstance(w, torch.Tensor) and w.ndim >= 2 else int(getattr(module, 'in_features', 0) or 0)
    if expected_in > 0 and int(x.shape[-1]) != expected_in:
        learned_sd = _discover_learned_qwen_to_h3_proj_sd(int(x.shape[-1]), expected_in)
        x_fixed = project_qwen_vl_hidden_to_h3_32b(x, expected_dim=expected_in, learned_proj_sd=learned_sd)
        return (x_fixed,) + tuple(args[1:])
    return None


def _attach_minimax_condition_proj_guard(model_patcher) -> None:
    try:
        diff_m = getattr(getattr(model_patcher, 'model', None), 'diffusion_model', None)
        cond_proj = getattr(diff_m, 'condition_proj', None) if diff_m is not None else None
        if cond_proj is None or getattr(cond_proj, '_ez_cond_proj_hooked', False):
            return
        cond_proj.register_forward_pre_hook(_minimax_cond_proj_pre_hook)
        cond_proj._ez_cond_proj_hooked = True
    except Exception:
        pass


def materialize_deferred_ref2va_model(model_ref2va):
    if model_ref2va is None:
        return None
    m_opts = getattr(model_ref2va, 'model_options', {}) if hasattr(model_ref2va, 'model_options') and isinstance(getattr(model_ref2va, 'model_options'), dict) else {}
    spec = m_opts.get('ez_deferred_ref2va_spec')
    if not isinstance(spec, dict) or not spec.get('ref_path') or not os.path.exists(str(spec['ref_path'])):
        return model_ref2va
    ref_path = str(spec['ref_path'])
    print(f'[EZ-05-ON-DEMAND] 🔄 Aktiverar dedikerad Ref2VA-modell vid behov: {os.path.basename(ref_path)}')
    try:
        if hasattr(comfy.model_management, 'unload_all_models'):
            comfy.model_management.unload_all_models()
        comfy.model_management.soft_empty_cache()
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        loaded_ref = _load_video_diffusion_model_convrot_safe(ref_path, tier_profile=spec.get('tier_profile'))
        ref_prism_basis: dict = {}
        ref_non_turbo_applied = 0
        deferred_ref_voice_loras = []
        applied_ref_voice_lora_names = []
        for entry in (spec.get('lora_specs') or ()):
            if not isinstance(entry, (list, tuple)) or len(entry) < 3:
                continue
            l_name, v_str, a_str = (entry[0], float(entry[1]), float(entry[2]))
            vis_str = float(entry[3]) if len(entry) >= 4 else 1.0
            l_path = folder_paths.get_full_path('loras', l_name) if l_name and l_name != 'None' else None
            if (not l_path) and l_name and l_name != 'None':
                try:
                    from .engine_ez_10_cinematrix_civitai_controller import ensure_hardware_optimal_asset_local
                    l_name = ensure_hardware_optimal_asset_local(l_name, folder_category='loras', expected_modality='VIDEO', allow_explicit_gguf=False)
                    l_path = folder_paths.get_full_path('loras', l_name)
                except Exception:
                    l_path = None
            if l_path:
                lora_sd = comfy.utils.load_torch_file(l_path, safe_load=True)
                l_low_ref = str(l_name).lower().replace('\\', '/')
                is_t_lora = any((tok in l_low_ref for tok in ('turbo', 'step600', 'step_', 'distill', 'lcm', 'hyper')))
                is_voice_ref = (not is_t_lora) and (
                    (abs(v_str * vis_str) < 1e-05 and abs(a_str) >= 1e-05)
                    or _is_voice_lora_name_or_meta(l_name)
                )
                if is_voice_ref and abs(a_str) >= 1e-05:
                    applied_ref_voice_lora_names.append(str(l_name))
                if is_voice_ref and abs(v_str * vis_str) < 1e-05 and abs(a_str) >= 1e-05:
                    deferred_ref_voice_loras.append((l_name, lora_sd, v_str, a_str, vis_str))
                    continue
                (loaded_ref, _) = _apply_modality_separated_av_lora(
                    loaded_ref,
                    None,
                    lora_sd,
                    v_str,
                    a_str,
                    vis_strength=vis_str,
                    clip_strength=0.0,
                    lora_name=l_name,
                    primary_basis_map=ref_prism_basis,
                    is_primary_slot=(ref_non_turbo_applied == 0 and not is_t_lora and not is_voice_ref),
                    is_voice_lora=is_voice_ref,
                )
                if (not is_t_lora) and (not is_voice_ref):
                    ref_non_turbo_applied += 1
        silent_loaded_ref = None
        if deferred_ref_voice_loras:
            if not _model_has_low_mantissa_fp8_weights(loaded_ref):
                try:
                    silent_loaded_ref = loaded_ref.clone()
                except Exception:
                    silent_loaded_ref = None
            for (v_lname, v_lsd, v_vstr, v_astr, v_vis) in deferred_ref_voice_loras:
                (loaded_ref, _) = _apply_modality_separated_av_lora(
                    loaded_ref,
                    None,
                    v_lsd,
                    v_vstr,
                    v_astr,
                    vis_strength=v_vis,
                    clip_strength=0.0,
                    lora_name=v_lname,
                    primary_basis_map=ref_prism_basis,
                    is_primary_slot=False,
                    is_voice_lora=True,
                )
        for _r_m in ((loaded_ref, silent_loaded_ref) if silent_loaded_ref is not None else (loaded_ref,)):
            _attach_minimax_condition_proj_guard(_r_m)
        if str(spec.get('detected_video_arch', 'minimax_h3')) == 'minimax_h3':
            try:
                from comfy_extras.nodes_minimax_h3 import MiniMaxH3SigmaShift
                s_ref = MiniMaxH3SigmaShift.execute(loaded_ref, float(spec.get('shift_video', 5.0)), float(spec.get('shift_audio', 3.0)))
                loaded_ref = s_ref[0] if isinstance(s_ref, (tuple, list)) or hasattr(s_ref, '__getitem__') else s_ref
                if silent_loaded_ref is not None:
                    s_ref_sil = MiniMaxH3SigmaShift.execute(silent_loaded_ref, float(spec.get('shift_video', 5.0)), float(spec.get('shift_audio', 3.0)))
                    silent_loaded_ref = s_ref_sil[0] if isinstance(s_ref_sil, (tuple, list)) or hasattr(s_ref_sil, '__getitem__') else s_ref_sil
            except Exception:
                pass
        for _r_m in ((loaded_ref, silent_loaded_ref) if silent_loaded_ref is not None else (loaded_ref,)):
            if hasattr(_r_m, 'model_options') and isinstance(_r_m.model_options, dict):
                for (ok, ov) in m_opts.items():
                    if ok not in ('ez_deferred_ref2va_spec', 'ez_silent_window_model', 'ez_has_voice_lora', 'ez_voice_lora_names', 'has_turbo_lora', 'unet_has_baked_turbo', 'shift_video', 'shift_audio'):
                        _r_m.model_options[ok] = ov
                _r_m.model_options['has_turbo_lora'] = bool(spec.get('ref_has_turbo_lora', False))
                _r_m.model_options['has_external_turbo_lora'] = bool(spec.get('ref_has_external_turbo_lora', False))
                _r_m.model_options['unet_has_baked_turbo'] = bool(spec.get('ref_has_baked_turbo', False))
                _r_m.model_options['unet_baked_turbo_verified'] = bool(spec.get('ref_baked_turbo_verified', False))
                _r_m.model_options['shift_video'] = float(spec.get('shift_video', 5.0))
                _r_m.model_options['shift_audio'] = float(spec.get('shift_audio', 3.0))
                _r_m.model_options['ez_unet_name'] = os.path.basename(ref_path)
        if hasattr(loaded_ref, 'model_options') and isinstance(loaded_ref.model_options, dict):
            if silent_loaded_ref is not None:
                loaded_ref.model_options['ez_silent_window_model'] = silent_loaded_ref
            if applied_ref_voice_lora_names or bool(spec.get('has_voice_lora', False)):
                loaded_ref.model_options['ez_has_voice_lora'] = True
                loaded_ref.model_options['ez_voice_lora_names'] = list(applied_ref_voice_lora_names or spec.get('voice_lora_names') or [])
        return loaded_ref
    except Exception as exc:
        print(f'[EZ-05-ON-DEMAND] ⚠️ Kunde inte ladda Ref2VA ({os.path.basename(ref_path)}): {exc} -> Använder primär modell.')
        return model_ref2va


def _model_has_low_mantissa_fp8_weights(model_patcher) -> bool:
    """
    Returns True when a ComfyUI ModelPatcher's underlying diffusion_model holds
    float8_e4m3fn / float8_e5m2 weights (such as INT8_CONVROT cast to FP8 on 16GB GPUs).
    Swapping between two ModelPatcher clones with different LoRA patch sets on FP8 weights
    triggers in-place unpatch/repatch quantization drift across 50 DiT blocks.
    """
    if model_patcher is None:
        return False
    fp8_dtypes = tuple(
        dt for dt in (
            getattr(torch, 'float8_e4m3fn', None),
            getattr(torch, 'float8_e5m2', None),
            getattr(torch, 'float8_e4m3fnuz', None),
            getattr(torch, 'float8_e5m2fnuz', None),
        )
        if dt is not None
    )
    inner_m = getattr(model_patcher, 'model', None)
    diff_m = getattr(inner_m, 'diffusion_model', None) if inner_m is not None else getattr(model_patcher, 'diffusion_model', None)
    if diff_m is not None and hasattr(diff_m, 'parameters'):
        checked = 0
        try:
            for p in diff_m.parameters():
                if isinstance(p, torch.Tensor) and p.ndim >= 2:
                    if (fp8_dtypes and p.dtype in fp8_dtypes) or ('float8' in str(p.dtype).lower()):
                        return True
                    checked += 1
                    if checked >= 24:
                        break
        except Exception:
            pass
    return False


def _inspect_unet_file_baked_turbo(file_path: str) -> dict:
    """
    Zero-weight-load safetensors header inspector that checks the ACTUAL model file
    for objective evidence of baked-in distillation / turbo:
      1. MiniMax-H3 PDD multi-head output bank (final_layer.video_out.weight shape[0] = n * 192 with n >= 2,
         or audio_out.weight shape[0] = n * 128 with n >= 2).
      2. Explicit distillation/turbo metadata keys or provenance inside `__metadata__`.
    Never guesses from arbitrary filenames.
    """
    res = {'detected': False, 'verified': False, 'source': 'none', 'reason': ''}
    p = str(file_path or '').strip()
    if not p or not os.path.isfile(p) or not p.lower().endswith(('.safetensors', '.sft')):
        return res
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
        # 1. Structural MiniMax-H3 PDD multi-head bank proof
        for k_name, t_info in hdr.items():
            if k_name == '__metadata__' or not isinstance(t_info, dict):
                continue
            k_low = str(k_name).lower()
            shape = t_info.get('shape')
            if not isinstance(shape, (list, tuple)) or len(shape) < 1:
                continue
            out_rows = int(shape[0] or 0)
            if k_low.endswith('final_layer.video_out.weight') or k_low.endswith('final_layer.video_out.bias'):
                if out_rows > 192 and (out_rows % 192 == 0):
                    n_heads = out_rows // 192
                    return {'detected': True, 'verified': True, 'source': 'safetensors_pdd_heads', 'reason': f'MiniMax-H3 PDD head bank ({n_heads}x192)'}
            if k_low.endswith('final_layer.audio_out.weight') or k_low.endswith('final_layer.audio_out.bias'):
                if out_rows > 128 and (out_rows % 128 == 0):
                    n_heads = out_rows // 128
                    return {'detected': True, 'verified': True, 'source': 'safetensors_pdd_heads', 'reason': f'MiniMax-H3 PDD audio head bank ({n_heads}x128)'}
        # 2. Explicit __metadata__ inspection
        meta = hdr.get('__metadata__')
        if isinstance(meta, dict) and meta:
            explicit_bool_keys = ('ez_baked_turbo', 'baked_turbo', 'is_distilled', 'distilled', 'cfg_distilled', 'is_turbo')
            for ek in explicit_bool_keys:
                ev = meta.get(ek)
                if isinstance(ev, bool) and ev:
                    return {'detected': True, 'verified': True, 'source': 'safetensors_metadata', 'reason': f'metadata:{ek}=true'}
                if isinstance(ev, str) and ev.strip().lower() in ('1', 'true', 'yes', 'on'):
                    return {'detected': True, 'verified': True, 'source': 'safetensors_metadata', 'reason': f'metadata:{ek}={ev.strip()}'}
            meta_tokens = ('baked_turbo', 'cfgdistill', 'pdmd', 'dmad', 'pdd', 'dmd2', 'hyperflow', 'lightx2v', 'hsa_turbo', 'lightning', 'distill', '4step', '6step', '8step', 'turbo')
            provenance_keys = ('ez_merge_sources', 'ez_merged_loras', 'modelspec.title', 'modelspec.description', 'ss_base_model_version', 'recipe', 'comment', 'distillation', 'turbo_mode')
            for pk in provenance_keys:
                pv = str(meta.get(pk, '') or '').lower()
                if pv and any((tk in pv for tk in meta_tokens)):
                    return {'detected': True, 'verified': True, 'source': 'safetensors_metadata', 'reason': f'metadata:{pk}'}
    except Exception:
        return res
    return res


def load_video_engine_and_apply_av_loras(video_unet_fl2va: str, video_unet_ref2va: str, video_clip_name: str, clip_type_str: str, video_vae_name: str, audio_vae_name: str, lora_entries: list, video_turbo_lora: str, turbo_video_strength: float, turbo_audio_strength: float, shift_video: float, shift_audio: float, enable_fp16_accumulation: bool, tier_profile: dict=None, turbo_vis_strength: float=1.0, lora_trigger_config='{}'):
    prof = dict(tier_profile) if isinstance(tier_profile, dict) else {}
    if bool(prof.get('aggressive_vram_purge', True)):
        if hasattr(comfy.model_management, 'unload_all_models'):
            comfy.model_management.unload_all_models()
        comfy.model_management.soft_empty_cache()
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    _ensure_video_quant_compat(prof)
    if not video_unet_fl2va or video_unet_fl2va == 'None' or _is_non_unet_or_image_only_for_video(video_unet_fl2va):
        valid_v_unets = [u for u in get_dynamic_video_unets() if u and u != 'None']
        fl2va_first = [u for u in valid_v_unets if 'ref2va' not in u.lower()] or valid_v_unets
        if fl2va_first:
            print(f'[EZ-05-SELF-HEAL] 🛡️ Ogiltig Video-UNet "{video_unet_fl2va}" -> Väljer automatiskt: {fl2va_first[0]}')
            video_unet_fl2va = fl2va_first[0]
    fl2va_path = (folder_paths.get_full_path('diffusion_models', video_unet_fl2va) or folder_paths.get_full_path('unet', video_unet_fl2va) or folder_paths.get_full_path('checkpoints', video_unet_fl2va)) if video_unet_fl2va and video_unet_fl2va != 'None' else None
    if (not fl2va_path) and video_unet_fl2va and video_unet_fl2va != 'None':
        try:
            from .engine_ez_10_cinematrix_civitai_controller import ensure_hardware_optimal_asset_local
            video_unet_fl2va = ensure_hardware_optimal_asset_local(video_unet_fl2va, folder_category='diffusion_models', expected_modality='VIDEO', allow_explicit_gguf=False)
            fl2va_path = folder_paths.get_full_path('diffusion_models', video_unet_fl2va) or folder_paths.get_full_path('unet', video_unet_fl2va) or folder_paths.get_full_path('checkpoints', video_unet_fl2va)
        except Exception:
            pass
    model_fl2va = _load_video_diffusion_model_convrot_safe(fl2va_path, tier_profile=prof)
    vram_gb_det = 16.0
    if torch.cuda.is_available():
        try:
            vram_gb_det = float(torch.cuda.get_device_properties(0).total_memory) / (1024.0 ** 3)
        except Exception:
            vram_gb_det = 16.0
    ref_path = None
    if video_unet_ref2va and video_unet_ref2va not in ('None', 'Same as Primary (fl2va)', video_unet_fl2va):
        ref_path = folder_paths.get_full_path('diffusion_models', video_unet_ref2va) or folder_paths.get_full_path('unet', video_unet_ref2va) or folder_paths.get_full_path('checkpoints', video_unet_ref2va)
        if not ref_path:
            try:
                from .engine_ez_10_cinematrix_civitai_controller import ensure_hardware_optimal_asset_local
                video_unet_ref2va = ensure_hardware_optimal_asset_local(video_unet_ref2va, folder_category='diffusion_models', expected_modality='VIDEO', allow_explicit_gguf=False)
                ref_path = folder_paths.get_full_path('diffusion_models', video_unet_ref2va) or folder_paths.get_full_path('unet', video_unet_ref2va) or folder_paths.get_full_path('checkpoints', video_unet_ref2va)
            except Exception:
                ref_path = None
        if ref_path == fl2va_path:
            ref_path = None
    has_distinct_ref2va = bool(vram_gb_det >= 28.0 and ref_path)
    model_ref2va = None
    if has_distinct_ref2va:
        model_ref2va = _load_video_diffusion_model_convrot_safe(ref_path, tier_profile=prof)
    clip_low = str(video_clip_name or '').lower()
    unet_low = str(video_unet_fl2va or '').lower()
    unet_is_h3 = any((k in unet_low for k in ('minimax', 'h3', 'fl2va', 'ref2va', 'hailuo', 'singularity', 'prism'))) or _inspect_safetensors_header(str(fl2va_path or '')).get('arch') == 'minimax_h3'
    if unet_is_h3 and ('4b' in clip_low or 'krea2' in clip_low or not video_clip_name or video_clip_name == 'None'):
        all_v_clips = [c for c in get_dynamic_video_clips() if c and c != 'None']
        h3_32b_clips = [c for c in all_v_clips if any((k in c.lower() for k in ('32b', 'minimax_h3', 'nvfp4', 'h3\\', 'h3/'))) and '4b' not in c.lower()]
        if h3_32b_clips:
            print(f'[EZ-05-SELF-HEAL] 🛡️ Byter felkopplad 4B Krea2 CLIP "{video_clip_name}" -> MiniMax H3 32B Text Encoder: {h3_32b_clips[0]}')
            video_clip_name = h3_32b_clips[0]
    clip_path = folder_paths.get_full_path('text_encoders', video_clip_name) or folder_paths.get_full_path('clip', video_clip_name)
    if (not clip_path) and video_clip_name and video_clip_name != 'None':
        try:
            from .engine_ez_10_cinematrix_civitai_controller import ensure_hardware_optimal_asset_local
            video_clip_name = ensure_hardware_optimal_asset_local(video_clip_name, folder_category='text_encoders', expected_modality='VIDEO', allow_explicit_gguf=False)
            clip_path = folder_paths.get_full_path('text_encoders', video_clip_name) or folder_paths.get_full_path('clip', video_clip_name)
        except Exception:
            pass
    minimax_native_clip_key = next((k for k in ('MINIMAX_H3', 'MINIMAX', 'KREA2', 'WAN') if hasattr(comfy.sd.CLIPType, k)), 'STABLE_DIFFUSION')
    clip_alias_map = {
        'MINIMAX': minimax_native_clip_key,
        'MINIMAX_H3': minimax_native_clip_key,
        'KREA2': minimax_native_clip_key,
        'WAN': 'WAN',
        'WAN2.2': 'WAN',
        'LTXV': 'LTXV',
        'HUNYUAN_VIDEO': 'HUNYUAN_VIDEO',
        'MOCHI': 'MOCHI',
        'STABLE_DIFFUSION': 'STABLE_DIFFUSION',
    }
    raw_ct_up = str(clip_type_str or 'minimax').upper()
    mapped_clip_key = minimax_native_clip_key if raw_ct_up in ('MINIMAX', 'MINIMAX_H3', 'KREA2') else clip_alias_map.get(raw_ct_up, 'WAN')
    resolved_clip_type = getattr(comfy.sd.CLIPType, str(mapped_clip_key), getattr(comfy.sd.CLIPType, minimax_native_clip_key, comfy.sd.CLIPType.STABLE_DIFFUSION))
    video_clip = comfy.sd.load_clip(ckpt_paths=[clip_path], embedding_directory=folder_paths.get_folder_paths('embeddings'), clip_type=resolved_clip_type)
    for v_tag in ('_ez_fp16_vae_cache', '_ez_hadamard_v2_fp16_vae'):
        if v_tag in str(video_vae_name or ''):
            video_vae_name = str(video_vae_name).replace(v_tag, '')
    v_vae_path = folder_paths.get_full_path('vae', video_vae_name)
    if (not v_vae_path) and video_vae_name and video_vae_name != 'None':
        try:
            from .engine_ez_10_cinematrix_civitai_controller import ensure_hardware_optimal_asset_local
            video_vae_name = ensure_hardware_optimal_asset_local(video_vae_name, folder_category='vae', expected_modality='VIDEO', allow_explicit_gguf=False)
            v_vae_path = folder_paths.get_full_path('vae', video_vae_name)
        except Exception:
            pass
    if not v_vae_path and unet_is_h3:
        h3_vaes = [v for v in get_dynamic_video_vaes() if any(k in v.lower() for k in ('minimax_h3_video_vae', 'minimax-h3-video_vae', 'video_vae'))]
        h3_vaes.sort(key=lambda x: (0 if any(p in x.lower() for p in ('bf16', 'fp16', 'fp32')) else (2 if 'int8' in x.lower() else 1), x.lower()))
        if h3_vaes:
            video_vae_name = h3_vaes[0]
            v_vae_path = folder_paths.get_full_path('vae', video_vae_name)
    if unet_is_h3 and 'int8' in str(video_vae_name or '').lower():
        print(f'[EZ-05-VAE-NOTICE] ⚠️ Video-VAE "{os.path.basename(str(video_vae_name))}" är 8-bitars kvantiserad (INT8) och ger avrundningsdrift vid flerfönster-omkodning. Byt till MiniMax-H3-video_vae_fp16.safetensors (5.21 GB) eller bf16 för förlustfri kontrast & bakgrundslåsning!')
    video_vae = _load_video_vae_convrot_safe(v_vae_path)
    if audio_vae_name and audio_vae_name != 'None':
        a_vae_path = folder_paths.get_full_path('vae', audio_vae_name)
        if not a_vae_path:
            try:
                from .engine_ez_10_cinematrix_civitai_controller import ensure_hardware_optimal_asset_local
                audio_vae_name = ensure_hardware_optimal_asset_local(audio_vae_name, folder_category='vae', expected_modality='VIDEO', allow_explicit_gguf=False)
                a_vae_path = folder_paths.get_full_path('vae', audio_vae_name)
            except Exception:
                a_vae_path = None
        if a_vae_path:
            try:
                a_loaded = comfy.utils.load_torch_file(str(a_vae_path), return_metadata=True)
                (a_sd, a_meta) = a_loaded if isinstance(a_loaded, tuple) and len(a_loaded) == 2 else (a_loaded, None)
                try:
                    audio_vae = comfy.sd.VAE(sd=a_sd, metadata=a_meta)
                except TypeError:
                    audio_vae = comfy.sd.VAE(sd=a_sd)
            except Exception:
                audio_vae = comfy.sd.VAE(sd=comfy.utils.load_torch_file(a_vae_path))
        else:
            audio_vae = video_vae
    else:
        audio_vae = video_vae
    fl2va_turbo_probe = _inspect_unet_file_baked_turbo(fl2va_path)
    unet_has_baked_turbo = bool(fl2va_turbo_probe.get('verified', False))
    unet_baked_turbo_verified = unet_has_baked_turbo
    if unet_baked_turbo_verified:
        print(f'[EZ-05-FILE-INSPECT] ⚡ Filkontroll verifierade inbakad turbo/destillering i "{os.path.basename(str(fl2va_path or video_unet_fl2va))}" ({fl2va_turbo_probe.get("reason", "")}).')
    ref_turbo_probe = _inspect_unet_file_baked_turbo(ref_path) if ref_path else fl2va_turbo_probe
    ref_has_baked_turbo = bool(ref_turbo_probe.get('verified', False)) if ref_path else unet_has_baked_turbo
    ref_baked_turbo_verified = ref_has_baked_turbo
    unet_is_rich_finetune = any((ft in unet_low for ft in ('singularity', '10eros', 'erosmax', 'pinkcherry', 'dasiwa', 'prism')))
    raw_turbo_v_str = float(turbo_video_strength)
    raw_turbo_a_str = float(turbo_audio_strength)
    eff_turbo_v_str = raw_turbo_v_str
    eff_turbo_a_str = raw_turbo_a_str
    if unet_baked_turbo_verified and video_turbo_lora and video_turbo_lora != 'None' and eff_turbo_v_str > 0.0:
        print(f'[EZ-05-TURBO-GUARD] ⚡ Filverifierad inbakad turbo i "{os.path.basename(video_unet_fl2va)}" -> kopplar ur extern Turbo-LoRA ({eff_turbo_v_str:.2f} -> 0.00) för att förhindra dubbel-turbo.')
        eff_turbo_v_str = 0.0
        eff_turbo_a_str = 0.0
    elif (
        bool(unet_is_h3)
        and video_turbo_lora
        and video_turbo_lora != 'None'
        and any(tok in str(video_turbo_lora).lower() for tok in ('dmd', 'dmad', '8step', '8_step', '8-step', '4step', '4_step'))
        and eff_turbo_v_str >= 0.85
        and 0.10 <= eff_turbo_a_str < 0.85
    ):
        boosted_a_str = min(eff_turbo_v_str, 0.85)
        print(
            f'[EZ-05-DMD-AUDIO-SYNC] 🎙️ 8-stegs DMD Joint-AV Turbo aktiv ("{os.path.basename(str(video_turbo_lora))}") -> '
            f'höjer turbo_audio_strength ({eff_turbo_a_str:.2f} -> {boosted_a_str:.2f}) så H3-tal/fonem konvergerar fullt på 8 steg (sätt 0.00 för avsiktlig mute).'
        )
        eff_turbo_a_str = boosted_a_str
    eff_ref_turbo_lora = video_turbo_lora if (video_turbo_lora and video_turbo_lora != 'None') else None
    eff_ref_turbo_v_str = 0.0 if ref_baked_turbo_verified else (raw_turbo_v_str if raw_turbo_v_str > 0.05 else 0.0)
    eff_ref_turbo_a_str = 0.0 if ref_baked_turbo_verified else (eff_turbo_a_str if raw_turbo_v_str > 0.05 else 0.0)
    has_external_turbo_lora = bool(video_turbo_lora and video_turbo_lora != 'None' and (eff_turbo_v_str > 0.05))
    ref_has_external_turbo_lora = bool(eff_ref_turbo_lora and eff_ref_turbo_lora != 'None' and (eff_ref_turbo_v_str > 0.05))
    has_turbo_lora = bool(has_external_turbo_lora or unet_has_baked_turbo)
    ref_has_turbo_lora = bool(ref_has_external_turbo_lora or ref_has_baked_turbo)
    def _inspect_video_lora_compat_and_role(cand_name: str, cand_path: str = '') -> dict:
        c_raw = str(cand_name or '').strip()
        c_rel = c_raw.replace('\\', '/').lower()
        c_base = os.path.basename(c_rel)
        p_use = str(cand_path or '').strip()
        if not p_use and hasattr(folder_paths, 'get_full_path') and c_raw and c_raw != 'None':
            try:
                p_use = str(folder_paths.get_full_path('loras', c_raw) or '')
            except Exception:
                p_use = ''
        meta_v = {}
        t_keys_v = []
        if p_use and os.path.isfile(p_use) and p_use.lower().endswith(('.safetensors', '.sft')):
            try:
                import struct as _st
                st_v = os.stat(p_use)
                if st_v.st_size >= 16:
                    with open(p_use, 'rb') as fh_v:
                        hlen_v = _st.unpack('<Q', fh_v.read(8))[0]
                        if 0 < hlen_v <= 32_000_000 and (8 + hlen_v <= st_v.st_size):
                            h_v = json.loads(fh_v.read(hlen_v).decode('utf-8', errors='ignore'))
                            if isinstance(h_v, dict):
                                meta_v = dict(h_v.get('__metadata__') or {}) if isinstance(h_v.get('__metadata__'), dict) else {}
                                t_keys_v = [str(k) for k in h_v.keys() if k != '__metadata__']
            except Exception:
                meta_v = {}
                t_keys_v = []
        arch_meta = str(meta_v.get('ez_arch_family') or meta_v.get('modelspec.architecture') or '').strip().lower()
        role_meta = str(meta_v.get('ez_lora_role') or meta_v.get('modelspec.usage_hint') or '').strip().lower()
        trig_free_v = str(meta_v.get('ez_trigger_free_always_on') or '').strip().lower() in ('true', '1', 'yes')
        trig_v = '' if trig_free_v else str(
            meta_v.get('ez_trigger_word')
            or meta_v.get('modelspec.trigger_phrase')
            or meta_v.get('trigger_word')
            or meta_v.get('trigger_words')
            or ''
        ).strip(' ,;')
        if (not trig_free_v) and (not trig_v):
            try:
                from .engine_ez_03_cinematrix_image_lora_splitter import read_lora_trigger_words_detailed
                det_v = read_lora_trigger_words_detailed(cand_name, lora_path=p_use)
                if det_v.get('trigger_free'):
                    trig_free_v = True
                elif det_v.get('primary_trigger'):
                    trig_v = str(det_v['primary_trigger']).strip(' ,;')
            except Exception:
                pass
        img_arch_tags = ('krea2', 'flux', 'flux_krea2', 'flux.1', 'sdxl', 'sdxl_illustrious', 'illustrious', 'pony', 'qwen_image')
        has_sdxl_2d_keys = bool(t_keys_v) and any(
            ('lora_unet_down_blocks' in k.lower() or 'lora_unet_up_blocks' in k.lower() or 'lora_unet_input_blocks' in k.lower() or 'lora_te1_' in k.lower() or 'lora_te2_' in k.lower())
            for k in t_keys_v[:96]
        )
        has_flux_2d_keys = bool(t_keys_v) and any(
            ('double_blocks.0.img_attn' in k.lower() or 'lora_unet_double_blocks_0_img_attn' in k.lower() or 'single_blocks.0.linear1' in k.lower() or 'lora_unet_single_blocks_0_linear1' in k.lower())
            for k in t_keys_v[:96]
        ) and not any(('audio' in k.lower() or 'condition_proj' in k.lower() or 'vid_' in k.lower()) for k in t_keys_v[:128])
        has_img_only_name = any((ik in c_base for ik in ('krea2', 'krea_', 'flux1', 'flux_dev', 'sdxl', 'illustrious', 'ilxl', 'pony', 'pdxl', 'qwen_image'))) and not any((vk in c_base for vk in ('h3', 'minimax', 'wan', 'ltx', 'hunyuan')))
        is_img_only = bool((arch_meta in img_arch_tags) or has_sdxl_2d_keys or has_flux_2d_keys or (has_img_only_name and not t_keys_v))
        non_char_vid_toks = ('skin_realism', 'mystic_skin', 'jiggle', 'turbo', 'step600', 'distill', 'lcm', 'hyper', 'camera', 'motion', 'lighting', 'detail')
        is_non_char_vid = any((nt in c_base for nt in non_char_vid_toks))
        slider_vid_toks = ('slider', 'speed_slider', 'action_speed', 'motion_speed', 'detail_slider', 'age_slider', 'lighting_slider', 'zoom_slider', 'camera_slider')
        is_slider_vid = (not is_img_only) and bool(
            role_meta == 'slider'
            or any((st_k in c_base for st_k in slider_vid_toks))
        )
        modality_meta = str(meta_v.get('ez_lora_modality') or '').strip().lower()
        is_voice_vid = (not is_img_only) and bool(
            role_meta in ('voice', 'audio', 'audio_voice', 'voice_pack', 'voicepack')
            or modality_meta in ('audio_voice', 'audio_voice_lora', 'voice', 'audio', 'voice_lora')
            or _is_voice_lora_name_or_meta(c_rel, meta_v)
        )
        char_vid_toks = ('char_', '_char', '-char', 'character', 'karaktar', 'karaktär', 'person_', '_person', 'identity', 'characters/', 'char/')
        is_char_vid = (not is_img_only) and (not is_slider_vid) and (not is_voice_vid) and bool(
            role_meta in ('character', 'person', 'identity', 'karaktar')
            or ((bool(meta_v.get('ez_trigger_word')) or trig_free_v) and role_meta not in ('style', 'motion', 'action', 'slider', 'turbo', 'voice', 'audio'))
            or (not is_non_char_vid and any((ct in c_rel for ct in char_vid_toks)))
        )
        return {'is_image_only': is_img_only, 'is_character_lora': is_char_vid, 'is_slider_lora': is_slider_vid, 'is_voice_lora': is_voice_vid, 'trigger_word': trig_v, 'trigger_free_always_on': trig_free_v, 'arch_family': arch_meta}

    norm_entries = []
    entry_role_cache = {}
    slot_key_by_lora = {}
    for orig_slot_i, e in enumerate(lora_entries):
        if isinstance(e, (list, tuple)) and len(e) >= 3 and e[0] and (e[0] != 'None'):
            ev = float(e[1])
            ea = float(e[2])
            evis = float(e[3]) if len(e) >= 4 else 1.0
            ec = float(e[4]) if len(e) >= 5 else 0.0
            r_v = _inspect_video_lora_compat_and_role(e[0])
            if r_v['is_image_only']:
                print(f'[EZ-05-IMAGE-LORA-SHIELD] 🛡️ Ignoring 2D Image LoRA "{e[0]}" in Video LoRA stack ([05]) — place Character/Image LoRAs in EZ [03] so identity carries cleanly via <Picture 1>.')
                continue
            entry_role_cache[str(e[0])] = r_v
            slot_key_by_lora.setdefault(str(e[0]), str(orig_slot_i + 1))
            norm_entries.append([e[0], ev, ea, evis, ec])
    turbo_toks = ('turbo', 'step600', 'step_', 'distill', 'lcm', 'hyper')
    non_turbo_entries = [x for x in norm_entries if not any((t in str(x[0]).lower() for t in turbo_toks))]
    char_entries = [x for x in non_turbo_entries if entry_role_cache.get(str(x[0]), {}).get('is_character_lora', False)]
    slider_entries = [x for x in non_turbo_entries if entry_role_cache.get(str(x[0]), {}).get('is_slider_lora', False)]
    voice_entries = [x for x in non_turbo_entries if entry_role_cache.get(str(x[0]), {}).get('is_voice_lora', False)]
    generic_non_turbo = [
        x for x in non_turbo_entries
        if not entry_role_cache.get(str(x[0]), {}).get('is_character_lora', False)
        and not entry_role_cache.get(str(x[0]), {}).get('is_slider_lora', False)
        and not entry_role_cache.get(str(x[0]), {}).get('is_voice_lora', False)
    ]
    char_vis_used = sum((abs(x[1] * x[3]) for x in char_entries))
    raw_generic_vis = sum((abs(x[1] * x[3]) for x in generic_non_turbo))
    raw_cum_vis = char_vis_used + raw_generic_vis
    all_pre_prism = bool(non_turbo_entries) and all((any((pt in str(x[0]).lower() for pt in ('ez_h3_', 'ez_krea2_', 'merged\\', 'merged/', '_prism_'))) for x in non_turbo_entries))
    if unet_is_rich_finetune:
        max_vis_budget = 1.05 if all_pre_prism else 0.92
    else:
        max_vis_budget = 1.25 if all_pre_prism else 1.05
    if len(generic_non_turbo) >= 1 and raw_cum_vis > max_vis_budget:
        rem_budget = max(0.25, max_vis_budget - min(0.85, char_vis_used)) if char_entries else max_vis_budget
        vis_scale = min(1.0, rem_budget / max(1e-05, raw_generic_vis))
        for x in norm_entries:
            if (
                not any((t in str(x[0]).lower() for t in turbo_toks))
                and not entry_role_cache.get(str(x[0]), {}).get('is_character_lora', False)
                and not entry_role_cache.get(str(x[0]), {}).get('is_slider_lora', False)
                and not entry_role_cache.get(str(x[0]), {}).get('is_voice_lora', False)
            ):
                x[1] = round(float(x[1]) * vis_scale, 4)
        print(f'[EZ-05-LORA-HEADROOM] 🎚️ Balanced cumulative Video LoRA strength ({raw_cum_vis:.2f} -> {char_vis_used + raw_generic_vis * vis_scale:.2f}; Character, Slider & Voice LoRAs 100% untouched).')
    elif slider_entries:
        slider_summary = ', '.join((f"{os.path.basename(str(x[0]))}@{float(x[1]):+.2f}" for x in slider_entries))
        print(f'[EZ-05-SLIDER-PASSTHROUGH] 🎚️ Directional Slider LoRA(s) passed at exact requested weight (±8+ unlocked): {slider_summary}')
    norm_entries.sort(
        key=lambda x: (
            2 if any((t in str(x[0]).lower() for t in turbo_toks)) else (0 if entry_role_cache.get(str(x[0]), {}).get('is_character_lora', False) else 1)
        )
    )
    norm_entries = [tuple(x) for x in norm_entries]
    all_lora_specs = list(norm_entries)
    if video_turbo_lora and video_turbo_lora != 'None' and (eff_turbo_v_str > 0.05):
        all_lora_specs.append((video_turbo_lora, eff_turbo_v_str, eff_turbo_a_str, float(turbo_vis_strength), 0.0))
    ref_lora_specs = list(norm_entries)
    if eff_ref_turbo_lora and eff_ref_turbo_lora != 'None' and (eff_ref_turbo_v_str > 0.05):
        ref_lora_specs.append((eff_ref_turbo_lora, eff_ref_turbo_v_str, eff_ref_turbo_a_str, float(turbo_vis_strength), 0.0))
    hdr_arch = _inspect_safetensors_header(str(fl2va_path or '')).get('arch', '')
    m_cfg_cls = str(getattr(getattr(getattr(model_fl2va, 'model', None), 'model_config', None), '__class__', type(None)).__name__).lower()
    diff_m = getattr(getattr(model_fl2va, 'model', None), 'diffusion_model', None)
    ct_low = str(clip_type_str or 'minimax').lower()
    if hasattr(diff_m, 'condition_proj') or hasattr(diff_m, 'audio_in') or 'minimax' in m_cfg_cls or 'flow_av' in m_cfg_cls or hdr_arch == 'minimax_h3':
        detected_video_arch = 'minimax_h3'
    elif 'wan22' in m_cfg_cls or 'wan_22' in m_cfg_cls or hdr_arch == 'wan22' or 'wan2.2' in unet_low or 'wan_2.2' in unet_low or ct_low == 'wan2.2':
        detected_video_arch = 'wan22'
    elif 'wan' in m_cfg_cls or hdr_arch == 'wan21' or 'wan' in unet_low or ct_low == 'wan':
        detected_video_arch = 'wan21'
    elif 'ltx' in m_cfg_cls or hdr_arch == 'ltxv' or 'ltx' in unet_low or ct_low == 'ltxv':
        detected_video_arch = 'ltxv'
    elif 'hunyuan' in m_cfg_cls or hdr_arch == 'hunyuan_video' or 'hunyuan' in unet_low or ct_low == 'hunyuan_video':
        detected_video_arch = 'hunyuan_video'
    elif 'mochi' in m_cfg_cls or hdr_arch == 'mochi' or 'mochi' in unet_low or ct_low == 'mochi':
        detected_video_arch = 'mochi'
    else:
        detected_video_arch = 'minimax_h3'
    prism_video_basis: dict = {}
    non_turbo_applied = 0
    collected_vid_triggers = []
    collected_voice_triggers = []
    deferred_voice_only_loras = []
    applied_voice_lora_names = []
    for entry in all_lora_specs:
        if not isinstance(entry, (list, tuple)) or len(entry) < 3:
            continue
        l_name = entry[0]
        v_str = float(entry[1])
        a_str = float(entry[2])
        vis_str = float(entry[3]) if len(entry) >= 4 else 1.0
        c_str = float(entry[4]) if len(entry) >= 5 else v_str
        if not l_name or l_name == 'None':
            continue
        is_t_chk = any((tok in str(l_name).lower() for tok in ('turbo', 'step600', 'step_', 'distill', 'lcm', 'hyper')))
        is_audio_only_chk = (not is_t_chk) and abs(v_str * vis_str) < 1e-05 and abs(a_str) >= 1e-05
        is_voice_chk = bool(entry_role_cache.get(str(l_name), {}).get('is_voice_lora', False)) or _is_voice_lora_name_or_meta(l_name)
        eff_aud_chk = a_str if (is_audio_only_chk or (is_voice_chk and (not is_t_chk) and abs(a_str) >= 1e-05)) else (v_str * a_str)
        if abs(v_str * vis_str) < 1e-05 and abs(eff_aud_chk) < 1e-05 and (abs(c_str) < 1e-05):
            continue
        l_low = str(l_name).lower()
        if detected_video_arch == 'minimax_h3' and any((wk in l_low for wk in ('wan2.1', 'wan2.2', 'wan_', 'causvid', 'ltxv', 'ltx_video', 'hunyuan'))):
            print(f'[EZ-05-H3-GUARD] 🛡️ Ignorerar icke-H3 Video-LoRA "{l_name}" vid körning av MiniMax H3.')
            continue
        if detected_video_arch != 'minimax_h3' and any((hk in l_low for hk in ('minimax', 'h3_', 'step600', 'singularity'))):
            print(f'[EZ-05-VID-GUARD] 🛡️ Ignorerar MiniMax H3-LoRA "{l_name}" vid körning av {detected_video_arch}.')
            continue
        l_path = folder_paths.get_full_path('loras', l_name)
        if not l_path:
            try:
                from .engine_ez_10_cinematrix_civitai_controller import ensure_hardware_optimal_asset_local
                l_name = ensure_hardware_optimal_asset_local(l_name, folder_category='loras', expected_modality='VIDEO', allow_explicit_gguf=False)
                l_path = folder_paths.get_full_path('loras', l_name)
            except Exception:
                l_path = None
        if not l_path:
            continue
        live_role_v = _inspect_video_lora_compat_and_role(l_name, l_path)
        if live_role_v['is_image_only']:
            print(f'[EZ-05-IMAGE-LORA-SHIELD] 🛡️ Ignorerar 2D Bild-LoRA "{l_name}" via SafeTensors-header i [05] — Karaktärs-/Bild-LoRA hör hemma i EZ [03]!')
            continue
        is_t_lora = any((tok in l_low for tok in ('turbo', 'step600', 'step_', 'distill', 'lcm', 'hyper')))
        is_v_voice = bool(live_role_v.get('is_voice_lora', False)) or ((not is_t_lora) and abs(v_str * vis_str) < 1e-05 and abs(a_str) >= 1e-05)
        try:
            from .engine_ez_03_cinematrix_image_lora_splitter import parse_lora_trigger_config
            v_trig_cfg = parse_lora_trigger_config(lora_trigger_config)
        except Exception:
            v_trig_cfg = {}
        is_turbo_slot_v = bool(video_turbo_lora and str(l_name) == str(video_turbo_lora))
        s_key_v = 'turbo' if is_turbo_slot_v else slot_key_by_lora.get(str(l_name), '')
        slot_vcfg = v_trig_cfg.get(s_key_v) if s_key_v else None
        v_trig_en = bool(slot_vcfg['enabled']) if isinstance(slot_vcfg, dict) else (False if is_turbo_slot_v else True)
        v_custom_trig = str(slot_vcfg.get('trigger') or '').strip(' ,;') if isinstance(slot_vcfg, dict) else ''
        v_eff_trig = v_custom_trig or str(live_role_v.get('trigger_word') or '').strip(' ,;')
        if not v_trig_en:
            if v_eff_trig:
                print(f'[EZ-05-TRIGGER-OFF] 🔇 Video LoRA trigger inaktiverad (S{s_key_v}): {v_eff_trig}')
        elif v_eff_trig:
            if is_v_voice and (not is_t_lora):
                if all((v_eff_trig.lower() != ex_t.lower() for ex_t in collected_voice_triggers)):
                    collected_voice_triggers.append(v_eff_trig)
            elif all((v_eff_trig.lower() != ex_t.lower() for ex_t in collected_vid_triggers)):
                collected_vid_triggers.append(v_eff_trig)
        lora_sd = comfy.utils.load_torch_file(l_path, safe_load=True)
        if is_v_voice and (not is_t_lora) and abs(a_str) >= 1e-05:
            applied_voice_lora_names.append(str(l_name))
        if (not is_t_lora) and is_v_voice and abs(v_str * vis_str) < 1e-05 and abs(a_str) >= 1e-05 and (abs(c_str) < 1e-05):
            deferred_voice_only_loras.append((l_name, lora_sd, v_str, a_str, vis_str, c_str))
            continue
        is_prim = bool((non_turbo_applied == 0 or live_role_v['is_character_lora']) and (not is_t_lora) and (not is_v_voice))
        (model_fl2va, video_clip) = _apply_modality_separated_av_lora(
            model_fl2va,
            video_clip,
            lora_sd,
            v_str,
            a_str,
            vis_strength=vis_str,
            clip_strength=c_str,
            lora_name=l_name,
            primary_basis_map=prism_video_basis,
            is_primary_slot=is_prim,
            is_voice_lora=is_v_voice,
        )
        if has_distinct_ref2va and model_ref2va is not None and not is_t_lora:
            (model_ref2va, _) = _apply_modality_separated_av_lora(
                model_ref2va,
                None,
                lora_sd,
                v_str,
                a_str,
                vis_strength=vis_str,
                clip_strength=0.0,
                lora_name=l_name,
                primary_basis_map=prism_video_basis,
                is_primary_slot=False,
                is_voice_lora=is_v_voice,
            )
        if (not is_t_lora) and (not is_v_voice):
            non_turbo_applied += 1
    if has_distinct_ref2va and model_ref2va is not None and eff_ref_turbo_lora and eff_ref_turbo_lora != 'None' and (eff_ref_turbo_v_str > 0.05):
        ref_t_path = folder_paths.get_full_path('loras', eff_ref_turbo_lora)
        if ref_t_path:
            ref_t_sd = comfy.utils.load_torch_file(ref_t_path, safe_load=True)
            (model_ref2va, _) = _apply_modality_separated_av_lora(
                model_ref2va,
                None,
                ref_t_sd,
                eff_ref_turbo_v_str,
                eff_ref_turbo_a_str,
                vis_strength=float(turbo_vis_strength),
                clip_strength=0.0,
                lora_name=eff_ref_turbo_lora,
                primary_basis_map=prism_video_basis,
                is_primary_slot=False,
            )
    silent_model_fl2va = None
    silent_model_ref2va = None
    if deferred_voice_only_loras:
        if not _model_has_low_mantissa_fp8_weights(model_fl2va):
            try:
                silent_model_fl2va = model_fl2va.clone()
            except Exception:
                silent_model_fl2va = None
        else:
            print('[EZ-05-FP8-GUARD] 🛡️ FP8/INT8_CONVROT Video-UNet detekterad -> Hoppar över in-place Voice-LoRA unpatch-swap mellan fönster (skyddar E4M3-vikter mot kvantiseringsdrift & rutmönster).')
        if has_distinct_ref2va and model_ref2va is not None and (model_ref2va is not model_fl2va) and (not _model_has_low_mantissa_fp8_weights(model_ref2va)):
            try:
                silent_model_ref2va = model_ref2va.clone()
            except Exception:
                silent_model_ref2va = None
        for (vl_name, vl_sd, vl_vstr, vl_astr, vl_vis, vl_cstr) in deferred_voice_only_loras:
            (model_fl2va, video_clip) = _apply_modality_separated_av_lora(
                model_fl2va,
                video_clip,
                vl_sd,
                vl_vstr,
                vl_astr,
                vis_strength=vl_vis,
                clip_strength=vl_cstr,
                lora_name=vl_name,
                primary_basis_map=prism_video_basis,
                is_primary_slot=False,
                is_voice_lora=True,
            )
            if has_distinct_ref2va and model_ref2va is not None and (model_ref2va is not model_fl2va):
                (model_ref2va, _) = _apply_modality_separated_av_lora(
                    model_ref2va,
                    None,
                    vl_sd,
                    vl_vstr,
                    vl_astr,
                    vis_strength=vl_vis,
                    clip_strength=0.0,
                    lora_name=vl_name,
                    primary_basis_map=prism_video_basis,
                    is_primary_slot=False,
                    is_voice_lora=True,
                )
    same_ref_alias = (not has_distinct_ref2va) and (not ref_path)
    needs_deferred_ref_clone = (not has_distinct_ref2va) and bool(ref_path)
    if not has_distinct_ref2va or model_ref2va is None:
        model_ref2va = model_fl2va
    _unique_models = list((model_fl2va,) if (model_ref2va is model_fl2va) else (model_fl2va, model_ref2va))
    for _sil_m in (silent_model_fl2va, silent_model_ref2va):
        if _sil_m is not None and all((_sil_m is not _um for _um in _unique_models)):
            _unique_models.append(_sil_m)
    if collected_vid_triggers:
        for m_t in _unique_models:
            if m_t is not None and hasattr(m_t, 'model_options') and isinstance(m_t.model_options, dict):
                m_t.model_options['ez_video_trigger_words'] = list(collected_vid_triggers)
    if collected_voice_triggers:
        for m_t in ((model_fl2va,) if (model_ref2va is model_fl2va) else (model_fl2va, model_ref2va)):
            if m_t is not None and hasattr(m_t, 'model_options') and isinstance(m_t.model_options, dict):
                m_t.model_options['ez_voice_trigger_words'] = list(collected_voice_triggers)
    for m_t in _unique_models:
        _attach_minimax_condition_proj_guard(m_t)
    fp16_accum_active = bool(enable_fp16_accumulation) or bool(prof.get('allow_fp16_accum', True))
    try:
        if hasattr(torch.backends, 'cuda') and hasattr(torch.backends.cuda, 'matmul'):
            setattr(torch.backends.cuda.matmul, 'allow_fp16_accumulation', fp16_accum_active)
    except Exception:
        pass
    raw_shift_v = float(shift_video)
    raw_shift_a = float(shift_audio)
    _active_lora_names_05 = [str(e[0] or '') for e in (lora_entries or []) if isinstance(e, (list, tuple)) and len(e) >= 2 and abs(float(e[1] or 0.0)) > 1e-04]
    is_hyperflow_fl2va = any('hyperflow' in str(x or '').lower() for x in ([video_turbo_lora, fl2va_path, video_unet_fl2va] + _active_lora_names_05))
    is_hyperflow_ref2va = any('hyperflow' in str(x or '').lower() for x in ([eff_ref_turbo_lora, ref_path, video_unet_ref2va] + _active_lora_names_05))
    if is_hyperflow_fl2va and detected_video_arch == 'minimax_h3':
        eff_shift_v = 12.0 if abs(raw_shift_v - 5.0) < 0.35 else raw_shift_v
        if abs(eff_shift_v - raw_shift_v) > 0.1:
            print(f'[EZ-05-HYPERFLOW] ⚡ HyperFlow (t, r)-adapter detekterad -> höjer shift_video ({raw_shift_v:.1f} -> {eff_shift_v:.1f}) för optimal 8-stegs HyperFlow-trajektoria.')
    elif has_turbo_lora and raw_shift_v > 7.0:
        eff_shift_v = 5.0
        print(f'[EZ-05-SHIFT-GUARD] ⚡ Sänker shift_video ({raw_shift_v:.1f} -> {eff_shift_v:.1f}) för destillerad PikaFlex/Turbo-modell så att högfrekvent ansikts- och texturskärpa bevaras.')
    else:
        eff_shift_v = raw_shift_v
    eff_shift_a = 3.0 if (has_turbo_lora and raw_shift_a > 3.5) else raw_shift_a
    if is_hyperflow_ref2va and detected_video_arch == 'minimax_h3':
        eff_ref_shift_v = 12.0 if abs(raw_shift_v - 5.0) < 0.35 else raw_shift_v
    else:
        eff_ref_shift_v = 5.0 if (ref_has_turbo_lora and raw_shift_v > 7.0) else raw_shift_v
    eff_ref_shift_a = 3.0 if (ref_has_turbo_lora and raw_shift_a > 3.5) else raw_shift_a
    if detected_video_arch == 'minimax_h3':
        try:
            from comfy_extras.nodes_minimax_h3 import MiniMaxH3SigmaShift
            s_fl2va = MiniMaxH3SigmaShift.execute(model_fl2va, eff_shift_v, eff_shift_a)
            model_fl2va = s_fl2va[0] if isinstance(s_fl2va, (tuple, list)) or hasattr(s_fl2va, '__getitem__') else s_fl2va
            if silent_model_fl2va is not None:
                s_sil_fl2va = MiniMaxH3SigmaShift.execute(silent_model_fl2va, eff_shift_v, eff_shift_a)
                silent_model_fl2va = s_sil_fl2va[0] if isinstance(s_sil_fl2va, (tuple, list)) or hasattr(s_sil_fl2va, '__getitem__') else s_sil_fl2va
            if has_distinct_ref2va and model_ref2va is not None and model_ref2va is not model_fl2va:
                s_ref2va = MiniMaxH3SigmaShift.execute(model_ref2va, eff_ref_shift_v, eff_ref_shift_a)
                model_ref2va = s_ref2va[0] if isinstance(s_ref2va, (tuple, list)) or hasattr(s_ref2va, '__getitem__') else s_ref2va
                if silent_model_ref2va is not None:
                    s_sil_ref2va = MiniMaxH3SigmaShift.execute(silent_model_ref2va, eff_ref_shift_v, eff_ref_shift_a)
                    silent_model_ref2va = s_sil_ref2va[0] if isinstance(s_sil_ref2va, (tuple, list)) or hasattr(s_sil_ref2va, '__getitem__') else s_sil_ref2va
            else:
                model_ref2va = model_fl2va
        except Exception:
            pass
    elif detected_video_arch in ('wan22', 'wan21', 'hunyuan_video', 'mochi') and float(eff_shift_v) > 0.0:
        try:
            import comfy.model_sampling as _comfy_ms
            class ModelSamplingVideoFlow(_comfy_ms.ModelSamplingSD3, _comfy_ms.CONST):
                pass
            ms_v = ModelSamplingVideoFlow(model_fl2va.model.model_config)
            ms_v.set_parameters(shift=float(eff_shift_v))
            m_cl = model_fl2va.clone()
            m_cl.add_object_patch('model_sampling', ms_v)
            model_fl2va = m_cl
            if silent_model_fl2va is not None:
                m_cl_sv = silent_model_fl2va.clone()
                m_cl_sv.add_object_patch('model_sampling', ms_v)
                silent_model_fl2va = m_cl_sv
            if has_distinct_ref2va and model_ref2va is not None and model_ref2va is not model_fl2va:
                ms_r = ModelSamplingVideoFlow(model_ref2va.model.model_config)
                ms_r.set_parameters(shift=float(eff_ref_shift_v))
                m_cl_r = model_ref2va.clone()
                m_cl_r.add_object_patch('model_sampling', ms_r)
                model_ref2va = m_cl_r
                if silent_model_ref2va is not None:
                    m_cl_sr = silent_model_ref2va.clone()
                    m_cl_sr.add_object_patch('model_sampling', ms_r)
                    silent_model_ref2va = m_cl_sr
            else:
                model_ref2va = model_fl2va
        except Exception:
            pass
    _meta_targets = [(0, model_fl2va)] if (model_ref2va is model_fl2va) else [(0, model_fl2va), (1, model_ref2va)]
    if silent_model_fl2va is not None:
        _meta_targets.append((0, silent_model_fl2va))
    if silent_model_ref2va is not None:
        _meta_targets.append((1, silent_model_ref2va))
    for idx_mt, m_target in _meta_targets:
        if hasattr(m_target, 'model_options') and isinstance(m_target.model_options, dict):
            is_ref_slot = (idx_mt == 1 and has_distinct_ref2va)
            m_target.model_options['ez_video_arch'] = detected_video_arch
            m_target.model_options['shift_video'] = eff_ref_shift_v if is_ref_slot else eff_shift_v
            m_target.model_options['shift_audio'] = eff_ref_shift_a if is_ref_slot else eff_shift_a
            m_target.model_options['has_turbo_lora'] = bool(ref_has_turbo_lora if is_ref_slot else has_turbo_lora)
            m_target.model_options['has_external_turbo_lora'] = bool(ref_has_external_turbo_lora if is_ref_slot else has_external_turbo_lora)
            m_target.model_options['unet_has_baked_turbo'] = bool(ref_has_baked_turbo if is_ref_slot else unet_has_baked_turbo)
            m_target.model_options['unet_baked_turbo_verified'] = bool(ref_baked_turbo_verified if is_ref_slot else unet_baked_turbo_verified)
            m_target.model_options['is_hyperflow'] = bool(is_hyperflow_ref2va if is_ref_slot else is_hyperflow_fl2va)
            m_target.model_options['ez_unet_name'] = os.path.basename(str(ref_path if is_ref_slot else fl2va_path or video_unet_fl2va))
            m_target.model_options['cumulative_lora_vis_gain'] = float(min(raw_cum_vis, max_vis_budget) if len(norm_entries) >= 1 else raw_cum_vis)
            m_target.model_options['enable_fp16_accumulation'] = fp16_accum_active
            m_target.model_options['hardware_tier'] = str(prof.get('tier_id', 'tier_1_rtx5070ti_16gb'))
    if silent_model_fl2va is not None and hasattr(model_fl2va, 'model_options') and isinstance(model_fl2va.model_options, dict):
        model_fl2va.model_options['ez_silent_window_model'] = silent_model_fl2va
        model_fl2va.model_options['ez_has_voice_lora'] = True
    if has_distinct_ref2va and (model_ref2va is not model_fl2va) and silent_model_ref2va is not None and hasattr(model_ref2va, 'model_options') and isinstance(model_ref2va.model_options, dict):
        model_ref2va.model_options['ez_silent_window_model'] = silent_model_ref2va
        model_ref2va.model_options['ez_has_voice_lora'] = True
    if applied_voice_lora_names:
        for _vm_tgt in ((model_fl2va,) if (model_ref2va is model_fl2va) else (model_fl2va, model_ref2va)):
            if _vm_tgt is not None and hasattr(_vm_tgt, 'model_options') and isinstance(_vm_tgt.model_options, dict):
                _vm_tgt.model_options['ez_has_voice_lora'] = True
                _vm_tgt.model_options['ez_voice_lora_names'] = list(applied_voice_lora_names)
    if needs_deferred_ref_clone and not same_ref_alias:
        try:
            model_ref2va = model_fl2va.clone()
        except Exception:
            model_ref2va = model_fl2va
    if not has_distinct_ref2va and ref_path and hasattr(model_ref2va, 'model_options') and isinstance(model_ref2va.model_options, dict):
        model_ref2va.model_options['ez_deferred_ref2va_spec'] = {
            'ref_path': str(ref_path),
            'lora_specs': list(ref_lora_specs),
            'shift_video': eff_ref_shift_v,
            'shift_audio': eff_ref_shift_a,
            'ref_has_turbo_lora': bool(ref_has_turbo_lora),
            'ref_has_external_turbo_lora': bool(ref_has_external_turbo_lora),
            'ref_has_baked_turbo': bool(ref_has_baked_turbo),
            'ref_baked_turbo_verified': bool(ref_baked_turbo_verified),
            'is_hyperflow': bool(is_hyperflow_ref2va),
            'detected_video_arch': detected_video_arch,
            'tier_profile': dict(prof),
            'has_voice_lora': bool(applied_voice_lora_names),
            'voice_lora_names': list(applied_voice_lora_names),
        }
    return (model_fl2va, model_ref2va, video_clip, video_vae, audio_vae)

