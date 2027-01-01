# -*- coding: utf-8 -*-

import re
import math
import gc
import torch
import comfy.model_management
import comfy.sample
import comfy.samplers
import comfy.utils
import latent_preview
import nodes
UPSCALE_METHODS = ['nearest-exact', 'bilinear', 'area', 'bicubic', 'bislerp']
DATE_FOLDER_FORMAT_PRESETS = ['YYYY-MM-DD', 'None', 'YYYYMMDD', 'YYYY-MM', 'YYYY/MM/DD', 'YYYY_MM_DD', 'YYYY-MM-DD_HH-MM']
METADATA_SAVE_MODE_PRESETS = [
    'Save With Metadata (With_Metadata/)',
    'Save Without Metadata (Without_Metadata/)',
    'Save Both (With_Metadata/ + Without_Metadata/)',
]
METADATA_STORAGE_PRESETS = [
    'Embedded in File (Image/Video)',
    'Text File Only (.txt)',
    'Embedded + Text File (.txt)',
    'Embedded + JSON & Text (.json + .txt)',
]
_KEYPOINT_RCNN_CACHE = {'detector': None}


def _resolve_metadata_export_policy(save_metadata, metadata_storage: str = 'Embedded + JSON & Text (.json + .txt)') -> dict:
    if isinstance(save_metadata, bool):
        save_with = bool(save_metadata)
        save_without = not save_with
    else:
        raw_m = str(save_metadata or '').strip().lower()
        if raw_m in ('false', '0', 'off', 'no', 'none') or ('without' in raw_m and 'both' not in raw_m):
            save_with = False
            save_without = True
        elif 'both' in raw_m or ('with_metadata' in raw_m and 'without_metadata' in raw_m):
            save_with = True
            save_without = True
        else:
            save_with = True
            save_without = False
    st_low = str(metadata_storage or 'Embedded + JSON & Text (.json + .txt)').strip().lower()
    text_only = ('text file only' in st_low) or (st_low in ('txt', 'text', '.txt', 'sidecar_only'))
    embed_in_file = bool(save_with and (not text_only))
    write_txt_sidecar = bool(save_with and (text_only or ('text' in st_low) or ('.txt' in st_low)))
    write_json_sidecar = bool(save_with and ('json' in st_low) and (not text_only))
    return {
        'save_with_meta': save_with,
        'save_without_meta': save_without,
        'embed_in_file': embed_in_file,
        'write_txt_sidecar': write_txt_sidecar,
        'write_json_sidecar': write_json_sidecar,
        'with_meta_dirname': 'With_Metadata',
        'without_meta_dirname': 'Without_Metadata',
    }


def _format_metadata_as_text(payload: dict) -> str:
    if not isinstance(payload, dict):
        return ''
    lines = ['=== EZ CINEMATRIX STUDIO — METADATA ===']
    skip_keys = {
        'krea2_saved_metadata',
        'krea2_image_prompt',
        'h3_video_timeline_prompt',
        'adaptive_negative_prompt',
        'image_negative_prompt',
        'video_negative_prompt',
        'civitai_parameters',
        'workflow',
        'prompt',
    }
    for k, v in payload.items():
        if k in skip_keys or v is None or v == '' or v == [] or v == {}:
            continue
        if isinstance(v, list):
            fmt_items = []
            for item in v:
                if isinstance(item, dict):
                    parts = [f'{ik}={iv}' for ik, iv in item.items() if iv not in (None, '')]
                    fmt_items.append(', '.join(parts))
                else:
                    fmt_items.append(str(item))
            if fmt_items:
                lines.append(f'{k}: ' + ' | '.join(fmt_items))
        elif isinstance(v, dict):
            parts = [f'{dk}={dv}' for dk, dv in v.items() if dv not in (None, '')]
            if parts:
                lines.append(f'{k}: ' + ', '.join(parts))
        else:
            lines.append(f'{k}: {v}')
    pos_img = str(payload.get('krea2_image_prompt') or '').strip()
    pos_vid = str(payload.get('h3_video_timeline_prompt') or '').strip()
    neg_img = str(payload.get('image_negative_prompt') or '').strip()
    neg_vid = str(payload.get('video_negative_prompt') or '').strip()
    neg_p = str(payload.get('adaptive_negative_prompt') or '').strip()
    civ_params = str(payload.get('civitai_parameters') or '').strip()
    if pos_img:
        lines.extend(['', '--- IMAGE PROMPT ---', pos_img])
    if pos_vid:
        lines.extend(['', '--- VIDEO TIMELINE PROMPT ---', pos_vid])
    if neg_img:
        lines.extend(['', '--- IMAGE NEGATIVE PROMPT ---', neg_img])
    if neg_vid:
        lines.extend(['', '--- VIDEO NEGATIVE PROMPT ---', neg_vid])
    elif neg_p:
        lines.extend(['', '--- NEGATIVE PROMPT ---', neg_p])
    if civ_params:
        lines.extend(['', '--- CIVITAI / A1111 PARAMETERS ---', civ_params])
    return '\n'.join(lines) + '\n'


_EZ_CIVITAI_AUTOV2_MEM_CACHE = {}


def _clean_model_display_stem(raw_name: str) -> str:
    import os
    s = str(raw_name or '').strip().replace('\\', '/')
    if not s or s.lower() == 'none':
        return ''
    base = os.path.basename(s)
    for ext in ('.safetensors', '.ckpt', '.pt', '.pth', '.bin', '.gguf', '.sft'):
        if base.lower().endswith(ext):
            base = base[:-len(ext)]
            break
    return base.strip()


def _extract_autov2_from_sidecar_file(model_file_path) -> str:
    import json
    from pathlib import Path
    mp = Path(model_file_path)
    stem_dir = mp.parent
    stem_name = mp.stem
    sidecar_candidates = [
        stem_dir / f'{stem_name}.civitai.info',
        Path(str(mp) + '.civitai.info'),
        stem_dir / f'{stem_name}.metadata.json',
        stem_dir / f'{stem_name}.sha256',
        Path(str(mp) + '.sha256'),
    ]
    for sc in sidecar_candidates:
        try:
            if not sc.is_file():
                continue
            if sc.name.lower().endswith('.sha256'):
                raw_txt = sc.read_text(encoding='utf-8', errors='ignore').strip()
                m_hex = re.search(r'\b([0-9A-Fa-f]{10,64})\b', raw_txt)
                if m_hex:
                    return m_hex.group(1)[:10].upper()
                continue
            data = json.loads(sc.read_text(encoding='utf-8', errors='ignore'))
            if not isinstance(data, dict):
                continue
            files_arr = data.get('files')
            if isinstance(files_arr, list):
                for f_item in files_arr:
                    if not isinstance(f_item, dict):
                        continue
                    h_obj = f_item.get('hashes')
                    if isinstance(h_obj, dict):
                        av2 = str(h_obj.get('AutoV2') or h_obj.get('autov2') or h_obj.get('SHA256') or h_obj.get('sha256') or '').strip()
                        if re.fullmatch(r'[0-9A-Fa-f]{10,64}', av2):
                            return av2[:10].upper()
            top_hashes = data.get('hashes')
            if isinstance(top_hashes, dict):
                av2_top = str(top_hashes.get('AutoV2') or top_hashes.get('autov2') or top_hashes.get('SHA256') or top_hashes.get('sha256') or '').strip()
                if re.fullmatch(r'[0-9A-Fa-f]{10,64}', av2_top):
                    return av2_top[:10].upper()
            direct_sha = str(data.get('sha256') or data.get('autov2') or data.get('AutoV2') or '').strip()
            if re.fullmatch(r'[0-9A-Fa-f]{10,64}', direct_sha):
                return direct_sha[:10].upper()
        except Exception:
            continue
    return ''


def _extract_autov2_from_safetensors_header(model_file_path) -> str:
    import json
    import struct
    from pathlib import Path
    mp = Path(model_file_path)
    if mp.suffix.lower() not in ('.safetensors', '.sft'):
        return ''
    try:
        with open(mp, 'rb') as fh:
            raw_len = fh.read(8)
            if len(raw_len) < 8:
                return ''
            hdr_len = struct.unpack('<Q', raw_len)[0]
            if hdr_len <= 2 or hdr_len > 32 * 1024 * 1024:
                return ''
            hdr = json.loads(fh.read(hdr_len).decode('utf-8', errors='ignore'))
        meta = hdr.get('__metadata__') if isinstance(hdr, dict) else None
        if isinstance(meta, dict):
            for k_cand in ('autov2', 'AutoV2', 'sshs_model_hash', 'modelspec.hash_sha256', 'sha256'):
                raw_v = str(meta.get(k_cand) or '').strip()
                if raw_v.lower().startswith('0x'):
                    raw_v = raw_v[2:]
                if re.fullmatch(r'[0-9A-Fa-f]{10,64}', raw_v):
                    return raw_v[:10].upper()
    except Exception:
        return ''
    return ''


def resolve_civitai_autov2_hash_fast(
    model_rel_name: str,
    folder_categories: tuple = ('loras', 'diffusion_models', 'unet', 'checkpoints'),
    max_stream_hash_bytes: int = 2_147_483_648,
) -> str:
    import hashlib
    import json
    from pathlib import Path
    clean_rel = str(model_rel_name or '').strip()
    if not clean_rel or clean_rel.lower() == 'none':
        return ''
    resolved_path = None
    cand_direct = Path(clean_rel)
    if cand_direct.is_file():
        resolved_path = cand_direct.resolve()
    else:
        try:
            import folder_paths
            for cat in folder_categories:
                try:
                    fp = folder_paths.get_full_path(cat, clean_rel)
                    if fp and Path(fp).is_file():
                        resolved_path = Path(fp).resolve()
                        break
                except Exception:
                    pass
                try:
                    for base_d in (folder_paths.get_folder_paths(cat) or ()):
                        cand_p = Path(base_d) / clean_rel
                        if cand_p.is_file():
                            resolved_path = cand_p.resolve()
                            break
                    if resolved_path is not None:
                        break
                except Exception:
                    pass
                try:
                    m_root = getattr(folder_paths, 'models_dir', None)
                    if m_root:
                        cand_m = Path(m_root) / str(cat) / clean_rel
                        if cand_m.is_file():
                            resolved_path = cand_m.resolve()
                            break
                except Exception:
                    continue
        except Exception:
            resolved_path = None
    if resolved_path is None or not resolved_path.is_file():
        return ''
    try:
        st = resolved_path.stat()
    except Exception:
        return ''
    mem_key = (str(resolved_path), int(st.st_mtime_ns), int(st.st_size))
    cached_mem = _EZ_CIVITAI_AUTOV2_MEM_CACHE.get(mem_key)
    if cached_mem:
        return cached_mem
    disk_cache_path = None
    disk_cache_data = {}
    disk_key = f'{resolved_path}::{int(st.st_mtime_ns)}::{int(st.st_size)}'
    try:
        import folder_paths
        t_dir = Path(folder_paths.get_temp_directory())
        t_dir.mkdir(parents=True, exist_ok=True)
        disk_cache_path = t_dir / 'ez_civitai_autov2_cache.json'
        if disk_cache_path.is_file():
            loaded_c = json.loads(disk_cache_path.read_text(encoding='utf-8', errors='ignore'))
            if isinstance(loaded_c, dict):
                disk_cache_data = loaded_c
                hit_d = str(disk_cache_data.get(disk_key) or '').strip().upper()
                if re.fullmatch(r'[0-9A-F]{10}', hit_d):
                    _EZ_CIVITAI_AUTOV2_MEM_CACHE[mem_key] = hit_d
                    return hit_d
    except Exception:
        disk_cache_path = None
    sc_hash = _extract_autov2_from_sidecar_file(resolved_path)
    if not sc_hash and int(st.st_size) <= int(max_stream_hash_bytes):
        try:
            h_sha = hashlib.sha256()
            with open(resolved_path, 'rb') as fh:
                while True:
                    chunk = fh.read(4 * 1024 * 1024)
                    if not chunk:
                        break
                    h_sha.update(chunk)
            sc_hash = h_sha.hexdigest()[:10].upper()
        except Exception:
            sc_hash = ''
    if not sc_hash:
        sc_hash = _extract_autov2_from_safetensors_header(resolved_path)
    if sc_hash:
        _EZ_CIVITAI_AUTOV2_MEM_CACHE[mem_key] = sc_hash
        if disk_cache_path is not None:
            try:
                if len(disk_cache_data) > 512:
                    disk_cache_data = dict(list(disk_cache_data.items())[-256:])
                disk_cache_data[disk_key] = sc_hash
                disk_cache_path.write_text(json.dumps(disk_cache_data, ensure_ascii=False), encoding='utf-8')
            except Exception:
                pass
    return sc_hash


def normalize_active_lora_entries(raw_loras, extra_turbo_lora=None) -> list:
    items = list(raw_loras) if isinstance(raw_loras, (list, tuple)) else []
    if extra_turbo_lora is not None:
        if isinstance(extra_turbo_lora, (list, tuple)) and len(extra_turbo_lora) >= 2:
            items.append((extra_turbo_lora[0], extra_turbo_lora[1], extra_turbo_lora[1]))
        elif isinstance(extra_turbo_lora, str) and extra_turbo_lora.strip() and extra_turbo_lora.strip().lower() != 'none':
            items.append((extra_turbo_lora.strip(), 1.0, 1.0))
    normalized = []
    seen_names = set()
    for entry in items:
        l_name = ''
        m_str = 1.0
        c_str = 1.0
        if isinstance(entry, dict):
            l_name = str(entry.get('lora_name') or entry.get('name') or entry.get('file') or entry.get('path') or '').strip()
            m_str = float(entry.get('strength_model', entry.get('strength', entry.get('video_strength', 1.0))) or 0.0)
            c_str = float(entry.get('strength_clip', entry.get('clip_strength', entry.get('audio_strength', m_str))) or 0.0)
        elif isinstance(entry, (list, tuple)) and len(entry) >= 1:
            l_name = str(entry[0] or '').strip()
            m_str = float(entry[1] if len(entry) >= 2 and entry[1] is not None else 1.0)
            c_str = float(entry[2] if len(entry) >= 3 and entry[2] is not None else m_str)
        elif isinstance(entry, str):
            l_name = entry.strip()
        if not l_name or l_name.lower() == 'none':
            continue
        if abs(m_str) <= 1e-05 and abs(c_str) <= 1e-05:
            continue
        dedup_k = l_name.replace('\\', '/').lower()
        if dedup_k in seen_names:
            continue
        seen_names.add(dedup_k)
        stem = _clean_model_display_stem(l_name)
        if not stem:
            continue
        eff_m = m_str if abs(m_str) > 1e-05 else c_str
        eff_c = c_str if abs(c_str) > 1e-05 else eff_m
        autov2 = resolve_civitai_autov2_hash_fast(l_name, ('loras',))
        normalized.append({
            'lora_name': l_name,
            'stem': stem,
            'strength_model': round(float(eff_m), 4),
            'strength_clip': round(float(eff_c), 4),
            'autov2': autov2,
        })
    return normalized


def capture_live_comfy_prompt_and_workflow(hidden_prompt=None, hidden_extra_pnginfo=None) -> tuple:
    import copy
    prompt_graph = copy.deepcopy(hidden_prompt) if isinstance(hidden_prompt, dict) and len(hidden_prompt) > 0 else None
    extra_png_dict = copy.deepcopy(hidden_extra_pnginfo) if isinstance(hidden_extra_pnginfo, dict) else {}
    workflow_graph = extra_png_dict.get('workflow') if isinstance(extra_png_dict.get('workflow'), dict) else None
    if isinstance(workflow_graph, str) and workflow_graph.strip().startswith('{'):
        try:
            import json
            parsed_wf = json.loads(workflow_graph)
            if isinstance(parsed_wf, dict):
                workflow_graph = parsed_wf
                extra_png_dict['workflow'] = parsed_wf
        except Exception:
            workflow_graph = None
    if prompt_graph is None or workflow_graph is None:
        try:
            from server import PromptServer
            ps = getattr(PromptServer, 'instance', None)
            pq = getattr(ps, 'prompt_queue', None) if ps is not None else None
            running = getattr(pq, 'currently_running', None) if pq is not None else None
            if isinstance(running, dict) and len(running) > 0:
                for run_item in running.values():
                    if not isinstance(run_item, (list, tuple)):
                        continue
                    if prompt_graph is None and len(run_item) > 2 and isinstance(run_item[2], dict) and len(run_item[2]) > 0:
                        prompt_graph = copy.deepcopy(run_item[2])
                    if len(run_item) > 3 and isinstance(run_item[3], dict):
                        ed = run_item[3]
                        ep = ed.get('extra_pnginfo')
                        if isinstance(ep, dict):
                            for ek, ev in ep.items():
                                if ek not in extra_png_dict:
                                    extra_png_dict[ek] = copy.deepcopy(ev)
                        elif isinstance(ed.get('workflow'), dict) and 'workflow' not in extra_png_dict:
                            extra_png_dict['workflow'] = copy.deepcopy(ed['workflow'])
                        cand_wf = extra_png_dict.get('workflow')
                        if isinstance(cand_wf, str) and cand_wf.strip().startswith('{'):
                            try:
                                import json
                                cand_wf = json.loads(cand_wf)
                                extra_png_dict['workflow'] = cand_wf
                            except Exception:
                                cand_wf = None
                        if workflow_graph is None and isinstance(cand_wf, dict):
                            workflow_graph = cand_wf
                    if prompt_graph is not None and workflow_graph is not None:
                        break
        except Exception:
            pass
    return (prompt_graph, workflow_graph, extra_png_dict)


def _infer_model_and_loras_from_prompt_graph(prompt_graph, prefer_video: bool = False) -> tuple:
    if not isinstance(prompt_graph, dict):
        return ('', [])
    found_model = ''
    found_loras = []
    for n_def in prompt_graph.values():
        if not isinstance(n_def, dict):
            continue
        c_type = str(n_def.get('class_type') or '')
        n_in = n_def.get('inputs') if isinstance(n_def.get('inputs'), dict) else {}
        if prefer_video and ('EZ_05' in c_type or 'VideoLoraStack' in c_type or 'VideoLoader' in c_type):
            cand_m = n_in.get('video_unet_fl2va') or n_in.get('video_unet_ref2va')
            if isinstance(cand_m, str) and cand_m.strip() and cand_m.strip().lower() != 'none':
                found_model = cand_m.strip()
            for idx_l in range(1, 5):
                ln = n_in.get(f'video_lora_{idx_l}')
                if bool(n_in.get(f'enable_video_lora_{idx_l}', True)) and isinstance(ln, str) and ln.strip() not in ('', 'None'):
                    found_loras.append((
                        ln.strip(),
                        float(n_in.get(f'lora_{idx_l}_video_strength', 0.5) or 0.0),
                        float(n_in.get(f'lora_{idx_l}_audio_strength', 0.0) or 0.0),
                    ))
        elif (not prefer_video) and ('EZ_03' in c_type or 'ImageLora' in c_type):
            cand_im = n_in.get('image_unet_name')
            if isinstance(cand_im, str) and cand_im.strip() and cand_im.strip().lower() != 'none':
                found_model = cand_im.strip()
            for idx_s in range(1, 4):
                ln = n_in.get(f'style_lora_{idx_s}')
                if bool(n_in.get(f'enable_style_lora_{idx_s}', True)) and isinstance(ln, str) and ln.strip() not in ('', 'None'):
                    found_loras.append((
                        ln.strip(),
                        float(n_in.get(f'lora_{idx_s}_model_strength', 0.6) or 0.0),
                        float(n_in.get(f'lora_{idx_s}_clip_strength', 0.6) or 0.0),
                    ))
        elif not found_model and c_type in ('CheckpointLoaderSimple', 'CheckpointLoader', 'UNETLoader', 'UnetLoaderGGUF'):
            cand_std = n_in.get('ckpt_name') or n_in.get('unet_name')
            if isinstance(cand_std, str) and cand_std.strip() and cand_std.strip().lower() != 'none':
                found_model = cand_std.strip()
        elif c_type in ('LoraLoader', 'LoraLoaderModelOnly'):
            ln_std = n_in.get('lora_name')
            if isinstance(ln_std, str) and ln_std.strip() not in ('', 'None'):
                ms = float(n_in.get('strength_model', 1.0) or 0.0)
                cs = float(n_in.get('strength_clip', ms) or 0.0)
                found_loras.append((ln_std.strip(), ms, cs))
    return (found_model, found_loras)


def sync_ez04_runtime_settings_into_workflow(
    workflow_graph: dict,
    unique_id=None,
    eff_seed: int = None,
    autopilot_applied: bool = False,
    runtime_overrides: dict = None,
) -> dict:
    import copy
    if not isinstance(workflow_graph, dict):
        return workflow_graph
    wf_copy = copy.deepcopy(workflow_graph)
    if isinstance(runtime_overrides, dict) and runtime_overrides:
        extra_obj = wf_copy.get('extra')
        if not isinstance(extra_obj, dict):
            extra_obj = {}
            wf_copy['extra'] = extra_obj
        extra_obj['ez_cinematrix_effective_runtime'] = copy.deepcopy(runtime_overrides)
    nodes_arr = wf_copy.get('nodes')
    if not isinstance(nodes_arr, list):
        return wf_copy
    ez04_nodes = [
        n for n in nodes_arr
        if isinstance(n, dict) and str(n.get('type') or '') == 'EZCinematrixKrea2ThreeStageSampler'
    ]
    target_node = None
    if unique_id is not None:
        uid_str = str(unique_id)
        for cand_n in ez04_nodes:
            if str(cand_n.get('id')) == uid_str:
                target_node = cand_n
                break
    if target_node is None and len(ez04_nodes) == 1:
        target_node = ez04_nodes[0]
    if target_node is None:
        return wf_copy
    wv = target_node.get('widgets_values')
    valid_ctrl = ('fixed', 'randomize', 'increment', 'decrement')
    if (
        isinstance(wv, list)
        and len(wv) >= 16
        and isinstance(wv[0], (int, float))
        and not isinstance(wv[0], bool)
        and str(wv[1]) in valid_ctrl
        and isinstance(wv[2], str)
    ):
        if eff_seed is not None:
            wv[0] = int(eff_seed)
        if autopilot_applied and isinstance(runtime_overrides, dict):
            slot_specs = (
                (4, 'handoff_percent', (int, float), float),
                (6, 'stage1_steps', (int, float), int),
                (7, 'stage1_cfg', (int, float), float),
                (8, 'stage1_sampler_name', (str,), str),
                (9, 'stage1_scheduler', (str,), str),
                (10, 'stage2_steps', (int, float), int),
                (11, 'stage2_cfg', (int, float), float),
                (14, 'final_width', (int, float), int),
                (15, 'final_height', (int, float), int),
            )
            for idx_w, key_r, expected_types, cast_fn in slot_specs:
                if key_r in runtime_overrides and runtime_overrides[key_r] is not None:
                    cur_val = wv[idx_w]
                    if isinstance(cur_val, expected_types) and not isinstance(cur_val, bool):
                        wv[idx_w] = cast_fn(runtime_overrides[key_r])
    return wf_copy


def build_civitai_a1111_parameters_string(
    positive_prompt: str,
    negative_prompt: str,
    steps: int,
    sampler_name: str,
    scheduler: str,
    cfg_scale: float,
    seed: int,
    width: int,
    height: int,
    model_name: str = '',
    lora_entries: list = None,
    denoise: float = None,
    model_folder_categories: tuple = ('diffusion_models', 'unet', 'checkpoints'),
) -> tuple:
    import json
    clean_pos = str(positive_prompt or '').replace('\r\n', '\n').replace('\r', '\n').strip()
    clean_pos = re.sub(r'(?im)^negative\s+prompt\s*:', 'Negated details:', clean_pos)
    clean_neg = str(negative_prompt or '').replace('\r\n', '\n').replace('\r', '\n').strip()
    model_stem = _clean_model_display_stem(model_name)
    model_autov2 = resolve_civitai_autov2_hash_fast(model_name, model_folder_categories) if model_name else ''
    norm_loras = normalize_active_lora_entries(lora_entries)
    hashes_dict = {}
    if model_autov2:
        hashes_dict['model'] = model_autov2
    lora_hash_pairs = []
    for le in norm_loras:
        if le.get('autov2'):
            hashes_dict[f"lora:{le['stem']}"] = le['autov2']
            lora_hash_pairs.append(f"{le['stem']}: {le['autov2']}")
    cfg_f = round(float(cfg_scale), 3)
    cfg_str = f'{cfg_f:.1f}' if abs(cfg_f - round(cfg_f, 1)) < 1e-06 else f'{cfg_f:g}'
    kv_parts = [
        f'Steps: {max(1, int(steps))}',
        f"Sampler: {str(sampler_name or 'euler').strip()}",
        f"Schedule type: {str(scheduler or 'simple').strip()}",
        f'CFG scale: {cfg_str}',
        f'Seed: {int(seed)}',
        f'Size: {max(1, int(width))}x{max(1, int(height))}',
    ]
    if model_autov2:
        kv_parts.append(f'Model hash: {model_autov2}')
    if model_stem:
        kv_parts.append(f'Model: {model_stem}')
    if denoise is not None:
        kv_parts.append(f'Denoising strength: {round(float(denoise), 3):g}')
    if lora_hash_pairs:
        kv_parts.append(f'Lora hashes: "{", ".join(lora_hash_pairs)}"')
    if hashes_dict:
        kv_parts.append(f"Hashes: {json.dumps(hashes_dict, separators=(',', ':'), ensure_ascii=False)}")
    kv_parts.append('Version: ComfyUI')
    footer_line = ', '.join(kv_parts)
    param_str = f'{clean_pos}\nNegative prompt: {clean_neg}\n{footer_line}'
    return (param_str, model_autov2, norm_loras, hashes_dict)


def build_civitai_compatible_comfy_prompt_graph(
    raw_prompt_graph: dict,
    positive_prompt: str,
    negative_prompt: str,
    steps: int,
    sampler_name: str,
    scheduler: str,
    cfg_scale: float,
    seed: int,
    width: int,
    height: int,
    model_name: str = '',
    lora_entries: list = None,
    denoise: float = 1.0,
    inject_standard_bridge: bool = True,
) -> dict:
    import copy
    import os
    raw_copy = {}
    max_num_id = 999000
    if isinstance(raw_prompt_graph, dict):
        for k_raw, v_raw in raw_prompt_graph.items():
            if not isinstance(v_raw, dict):
                continue
            k_str = str(k_raw)
            if k_str.isdigit():
                max_num_id = max(max_num_id, int(k_str))
            node_clean = copy.deepcopy(v_raw)
            if not isinstance(node_clean.get('inputs'), dict):
                node_clean['inputs'] = {}
            if not node_clean.get('class_type'):
                node_clean['class_type'] = 'UnknownNode'
            raw_copy[k_str] = node_clean
    if not inject_standard_bridge:
        return raw_copy
    norm_loras = normalize_active_lora_entries(lora_entries)
    clean_m_file = os.path.basename(str(model_name or '').strip().replace('\\', '/'))
    if not clean_m_file or clean_m_file.lower() == 'none':
        clean_m_file = 'ez_cinematrix_model.safetensors'
    cur_id = max_num_id + 1
    bridge = {}
    ckpt_id = str(cur_id)
    cur_id += 1
    bridge[ckpt_id] = {
        'class_type': 'CheckpointLoaderSimple',
        'inputs': {'ckpt_name': clean_m_file},
    }
    model_ref = [ckpt_id, 0]
    clip_ref = [ckpt_id, 1]
    for le in norm_loras:
        lora_id = str(cur_id)
        cur_id += 1
        l_base = os.path.basename(str(le['lora_name']).replace('\\', '/'))
        bridge[lora_id] = {
            'class_type': 'LoraLoader',
            'inputs': {
                'lora_name': l_base,
                'strength_model': float(le['strength_model']),
                'strength_clip': float(le['strength_clip']),
                'model': list(model_ref),
                'clip': list(clip_ref),
            },
        }
        model_ref = [lora_id, 0]
        clip_ref = [lora_id, 1]
    pos_id = str(cur_id)
    cur_id += 1
    bridge[pos_id] = {
        'class_type': 'CLIPTextEncode',
        'inputs': {
            'text': str(positive_prompt or '').strip(),
            'clip': list(clip_ref),
        },
    }
    neg_id = str(cur_id)
    cur_id += 1
    bridge[neg_id] = {
        'class_type': 'CLIPTextEncode',
        'inputs': {
            'text': str(negative_prompt or '').strip(),
            'clip': list(clip_ref),
        },
    }
    lat_id = str(cur_id)
    cur_id += 1
    bridge[lat_id] = {
        'class_type': 'EmptyLatentImage',
        'inputs': {
            'width': max(64, int(width)),
            'height': max(64, int(height)),
            'batch_size': 1,
        },
    }
    ks_id = str(cur_id)
    cur_id += 1
    bridge[ks_id] = {
        'class_type': 'KSampler',
        'inputs': {
            'seed': int(seed),
            'steps': max(1, int(steps)),
            'cfg': round(float(cfg_scale), 4),
            'sampler_name': str(sampler_name or 'euler').strip(),
            'scheduler': str(scheduler or 'simple').strip(),
            'denoise': round(float(1.0 if denoise is None else denoise), 4),
            'model': list(model_ref),
            'positive': [pos_id, 0],
            'negative': [neg_id, 0],
            'latent_image': [lat_id, 0],
        },
    }
    vdec_id = str(cur_id)
    cur_id += 1
    bridge[vdec_id] = {
        'class_type': 'VAEDecode',
        'inputs': {
            'samples': [ks_id, 0],
            'vae': [ckpt_id, 2],
        },
    }
    simg_id = str(cur_id)
    bridge[simg_id] = {
        'class_type': 'SaveImage',
        'inputs': {
            'filename_prefix': 'EZ_Cinematrix',
            'images': [vdec_id, 0],
        },
    }
    out_prompt = dict(bridge)
    out_prompt.update(raw_copy)
    return out_prompt


def build_comfy_and_civitai_pnginfo(
    positive_prompt: str,
    negative_prompt: str,
    steps: int,
    sampler_name: str,
    scheduler: str,
    cfg_scale: float,
    seed: int,
    width: int,
    height: int,
    model_name: str = '',
    lora_entries: list = None,
    extra_turbo_lora=None,
    denoise: float = 1.0,
    cinematrix_payload: dict = None,
    hidden_prompt=None,
    hidden_extra_pnginfo=None,
    unique_id=None,
    sync_ez04_widgets: bool = False,
    autopilot_applied: bool = False,
    runtime_overrides: dict = None,
    prefer_video_model_inference: bool = False,
    model_folder_categories: tuple = ('diffusion_models', 'unet', 'checkpoints'),
) -> tuple:
    import json
    from PIL import PngImagePlugin
    (raw_prompt, raw_workflow, extra_png_dict) = capture_live_comfy_prompt_and_workflow(
        hidden_prompt=hidden_prompt,
        hidden_extra_pnginfo=hidden_extra_pnginfo,
    )
    eff_model = str(model_name or '').strip()
    combined_loras = normalize_active_lora_entries(lora_entries, extra_turbo_lora=extra_turbo_lora)
    if (not eff_model or eff_model.lower() == 'none') or not combined_loras:
        (inf_m, inf_l) = _infer_model_and_loras_from_prompt_graph(raw_prompt, prefer_video=prefer_video_model_inference)
        if (not eff_model or eff_model.lower() == 'none') and inf_m:
            eff_model = inf_m
        if not combined_loras and inf_l:
            combined_loras = normalize_active_lora_entries(inf_l)
    workflow_to_embed = raw_workflow
    if isinstance(workflow_to_embed, dict) and sync_ez04_widgets:
        workflow_to_embed = sync_ez04_runtime_settings_into_workflow(
            workflow_graph=workflow_to_embed,
            unique_id=unique_id,
            eff_seed=seed,
            autopilot_applied=autopilot_applied,
            runtime_overrides=runtime_overrides,
        )
    (a1111_params, model_autov2, norm_loras, hashes_dict) = build_civitai_a1111_parameters_string(
        positive_prompt=positive_prompt,
        negative_prompt=negative_prompt,
        steps=steps,
        sampler_name=sampler_name,
        scheduler=scheduler,
        cfg_scale=cfg_scale,
        seed=seed,
        width=width,
        height=height,
        model_name=eff_model,
        lora_entries=combined_loras,
        denoise=denoise,
        model_folder_categories=model_folder_categories,
    )
    civitai_prompt_graph = build_civitai_compatible_comfy_prompt_graph(
        raw_prompt_graph=raw_prompt,
        positive_prompt=positive_prompt,
        negative_prompt=negative_prompt,
        steps=steps,
        sampler_name=sampler_name,
        scheduler=scheduler,
        cfg_scale=cfg_scale,
        seed=seed,
        width=width,
        height=height,
        model_name=eff_model,
        lora_entries=norm_loras,
        denoise=denoise,
        inject_standard_bridge=True,
    )
    if isinstance(cinematrix_payload, dict):
        cinematrix_payload['civitai_parameters'] = a1111_params
        if model_autov2:
            cinematrix_payload['model_hash_autov2'] = model_autov2
        if hashes_dict:
            cinematrix_payload['resource_hashes'] = hashes_dict
        cinematrix_payload['workflow_embedded'] = bool(isinstance(workflow_to_embed, dict))
    png_info = PngImagePlugin.PngInfo()
    png_info.add_text('parameters', a1111_params)
    png_info.add_text('prompt', json.dumps(civitai_prompt_graph, ensure_ascii=False))
    if isinstance(workflow_to_embed, dict):
        png_info.add_text('workflow', json.dumps(workflow_to_embed, ensure_ascii=False))
    reserved_chunks = {'workflow', 'prompt', 'parameters', 'cinematrix_metadata', 'negative_prompt'}
    if isinstance(extra_png_dict, dict):
        for ext_k, ext_v in extra_png_dict.items():
            k_str = str(ext_k or '').strip()
            if not k_str or k_str in reserved_chunks:
                continue
            try:
                val_s = ext_v if isinstance(ext_v, str) else json.dumps(ext_v, ensure_ascii=False)
                png_info.add_text(k_str, val_s)
            except Exception:
                continue
    if isinstance(cinematrix_payload, dict):
        png_info.add_text('cinematrix_metadata', json.dumps(cinematrix_payload, ensure_ascii=False))
    bundle = {
        'parameters': a1111_params,
        'prompt_graph': civitai_prompt_graph,
        'workflow_graph': workflow_to_embed,
        'model_autov2': model_autov2,
        'lora_entries': norm_loras,
        'hashes': hashes_dict,
    }
    return (png_info, bundle)


def _resolve_date_subfolder_path(base_out_dir, date_folder_format: str = 'YYYY-MM-DD', now_dt=None):
    from pathlib import Path
    from datetime import datetime
    out_p = Path(base_out_dir)
    dt = now_dt if now_dt is not None else datetime.now()
    raw_fmt = str(date_folder_format or 'YYYY-MM-DD').strip()
    fmt_key = raw_fmt.split('(')[0].strip() if '(' in raw_fmt else raw_fmt
    if not fmt_key or fmt_key.lower() in ('none', 'off', 'false', 'disabled'):
        out_p.mkdir(parents=True, exist_ok=True)
        return out_p
    fmt_map = {
        'YYYY-MM-DD': '%Y-%m-%d',
        'YYYYMMDD': '%Y%m%d',
        'YYYY-MM': '%Y-%m',
        'YYYY/MM/DD': '%Y/%m/%d',
        'YYYY_MM_DD': '%Y_%m_%d',
        'YYYY-MM-DD_HH-MM': '%Y-%m-%d_%H-%M',
    }
    strf_pat = fmt_map.get(fmt_key.upper(), fmt_key if '%' in fmt_key else '%Y-%m-%d')
    sub_str = dt.strftime(strf_pat).strip('/\\')
    target_p = (out_p / sub_str) if sub_str else out_p
    target_p.mkdir(parents=True, exist_ok=True)
    return target_p

def _sigma_schedule(model, steps, sampler_name, scheduler, denoise: float=1.0):
    device = getattr(model, 'load_device', comfy.model_management.get_torch_device())
    eff_denoise = max(0.05, min(1.0, float(denoise)))
    sampler = comfy.samplers.KSampler(model, steps=max(1, int(steps)), device=device, sampler=sampler_name, scheduler=scheduler, denoise=eff_denoise, model_options=model.model_options)
    return sampler.sigmas.detach().cpu()

def _percent_schedule_index(steps, sigmas, handoff_percent, stage_name):
    max_index = len(sigmas) - 2
    if max_index < 1:
        raise ValueError(f'{stage_name} must produce at least one non-terminal handoff sigma.')
    requested = round(steps * handoff_percent / 100.0)
    return max(1, min(max_index, requested))

def _nearest_schedule_index(sigmas, boundary_sigma, minimum_index, stage_name):
    max_index = len(sigmas) - 2
    boundary = float(boundary_sigma)
    candidates = [idx for idx in range(minimum_index, max_index + 1) if float(sigmas[idx - 1]) > boundary]
    if not candidates:
        return max(minimum_index, min(max_index, minimum_index))
    return min(candidates, key=lambda idx: abs(float(sigmas[idx]) - boundary))

def build_three_stage_sigma_triplet(stage1_model, stage2_model, stage1_steps, stage2_steps, stage1_sampler, stage1_scheduler, stage2_sampler, stage2_scheduler, handoff_percent, stage3_handoff_percent, denoise: float=1.0):
    if float(stage3_handoff_percent) <= float(handoff_percent):
        stage3_handoff_percent = min(99.0, float(handoff_percent) + 10.0)
    eff_denoise = max(0.05, min(1.0, float(denoise)))
    s1_full = _sigma_schedule(stage1_model, stage1_steps, stage1_sampler, stage1_scheduler, denoise=eff_denoise)
    s2_full = _sigma_schedule(stage2_model, stage2_steps, stage2_sampler, stage2_scheduler, denoise=eff_denoise)
    eff_s1_steps = max(2, len(s1_full) - 1)
    s3_start = _percent_schedule_index(eff_s1_steps, s1_full, stage3_handoff_percent, 'stage 1')
    s2_end_sigma = s1_full[s3_start].clone()
    s1_end = _percent_schedule_index(eff_s1_steps, s1_full, handoff_percent, 'stage 1')
    if s1_end >= s3_start:
        s1_end = max(1, s3_start - 1)
    s1_end_sigma = s1_full[s1_end].clone()
    s1_custom = s1_full[:s1_end + 1].clone()
    s2_start = _nearest_schedule_index(s2_full, s1_end_sigma, 1, 'stage 2')
    s2_end = _nearest_schedule_index(s2_full, s2_end_sigma, s2_start + 1, 'stage 2')
    s2_custom = torch.cat((s2_full[s2_start:s2_end], s2_end_sigma.reshape(1)))
    s2_custom[0] = s1_end_sigma
    s3_custom = s1_full[s3_start:].clone()
    s3_custom[0] = s2_end_sigma
    return (s1_custom, s2_custom, s3_custom)

def _zero_out_conditioning(conditioning):
    if not conditioning:
        return []
    out = []
    for t in conditioning:
        d = t[1].copy() if len(t) > 1 and isinstance(t[1], dict) else {}
        pooled = d.get('pooled_output', None)
        if isinstance(pooled, torch.Tensor):
            d['pooled_output'] = torch.zeros_like(pooled)
        out.append([torch.zeros_like(t[0]), d])
    return out


def attach_native_reference_latents_to_conditioning(
    positive,
    negative,
    ref_latents: list,
    img_arch: str = 'moss_image',
    ref_latents_method: str = 'index_timestep_zero_text_start',
) -> tuple:
    """
    Attaches native 4D reference latents to positive/negative conditioning for
    MOSS-Image (`reference_latents` + `reference_latents_method`) and
    MiniMax-H3 Image (`reference_latents`, including MiniMaxH3Mod RefMods).
    """
    clean_refs = []
    for rl in (ref_latents or []):
        if isinstance(rl, torch.Tensor) and rl.numel() > 0:
            t_ref = rl.detach().cpu()
            if t_ref.ndim == 5 and int(t_ref.shape[2]) == 1:
                t_ref = t_ref[:, :, 0, :, :]
            clean_refs.append(t_ref)
    if not clean_refs:
        return (positive, negative)
    arch_low = str(img_arch or 'moss_image').strip().lower()
    use_method = str(ref_latents_method or 'index_timestep_zero_text_start').strip()

    def _inject(cond_list):
        if not isinstance(cond_list, (list, tuple)):
            return cond_list
        out_c = []
        for entry in cond_list:
            if not (isinstance(entry, (list, tuple)) and len(entry) >= 2):
                out_c.append(entry)
                continue
            d = dict(entry[1]) if isinstance(entry[1], dict) else {}
            prev_refs = list(d.get('reference_latents') or [])
            d['reference_latents'] = prev_refs + list(clean_refs)
            if arch_low == 'moss_image' and use_method:
                d['reference_latents_method'] = use_method
            out_c.append([entry[0], d])
        return out_c

    return (_inject(positive), _inject(negative))

def _maybe_upscale_latent(model, latent, final_width, final_height, upscale_method):
    if int(final_width) <= 0 or int(final_height) <= 0:
        return (latent, False)
    latent_format = model.get_model_object('latent_format')
    downscale = int(getattr(latent_format, 'spacial_downscale_ratio', 8) or 8)
    target_lw = max(1, round(int(final_width) / downscale))
    target_lh = max(1, round(int(final_height) / downscale))
    samples = latent['samples']
    if samples.shape[-1] == target_lw and samples.shape[-2] == target_lh:
        return (latent, False)
    out = latent.copy()
    if samples.ndim == 5 and int(samples.shape[2]) == 1:
        up_4d = comfy.utils.common_upscale(samples[:, :, 0, :, :], target_lw, target_lh, upscale_method, 'disabled')
        out['samples'] = up_4d.unsqueeze(2)
    else:
        out['samples'] = comfy.utils.common_upscale(samples, target_lw, target_lh, upscale_method, 'disabled')
    return (out, True)

def _create_empty_krea2_latent(model, base_width, base_height):
    latent_format = model.get_model_object('latent_format')
    downscale = int(getattr(latent_format, 'spacial_downscale_ratio', 8) or 8)
    latent_ch = int(getattr(latent_format, 'latent_channels', 16) or 16)
    latent_dims = int(getattr(latent_format, 'latent_dimensions', 2) or 2)
    is_anima_lat = str(getattr(model, '_ez_image_arch', '') or '').strip().lower() == 'anima'
    lw = max(1, int(base_width) // downscale)
    lh = max(1, int(base_height) // downscale)
    device = comfy.model_management.intermediate_device()
    if latent_dims == 3 or is_anima_lat:
        samples = torch.zeros((1, latent_ch, 1, lh, lw), dtype=torch.float32, device=device)
    else:
        samples = torch.zeros((1, latent_ch, lh, lw), dtype=torch.float32, device=device)
    return {'samples': samples}

class _ControlNet4DVAEProxy:
    def __init__(self, base_vae):
        self._base_vae = base_vae

    def encode(self, pixel_samples):
        out = self._base_vae.encode(pixel_samples)
        if isinstance(out, torch.Tensor) and out.ndim == 5:
            return out[:, :, 0, :, :]
        return out

    def __getattr__(self, name):
        return getattr(self._base_vae, name)


def _apply_tier_optimized_native_controlnet(stage1_model, positive, negative, image_vae, src_bhwc: torch.Tensor, omni_b: dict=None, tier_profile: dict=None, co_star_t2i_mask: torch.Tensor=None, style_low: str='realism', wardrobe_edit_active: bool=False):
    if positive is None or negative is None or not isinstance(src_bhwc, torch.Tensor) or src_bhwc.ndim != 4:
        return (positive, negative, None)
    try:
        import folder_paths
        import comfy.controlnet
        import torch.nn.functional as F
        if 'controlnet' not in folder_paths.folder_names_and_paths:
            return (positive, negative, None)
        cn_files = folder_paths.get_filename_list('controlnet') or []
        if not cn_files:
            return (positive, negative, None)
        prof = dict(tier_profile) if isinstance(tier_profile, dict) else {}
        raw_tid = str(prof.get('tier_id', '1') or '1').strip().lower()
        tier_num = '4' if '4' in raw_tid else ('3' if '3' in raw_tid else ('2' if '2' in raw_tid else '1'))
        vram_gb = float(prof.get('vram_gb', 16.0) or 16.0)
        dev = getattr(stage1_model, 'load_device', comfy.model_management.get_torch_device())
        total_vram_mb = float(comfy.model_management.get_total_memory(dev)) / (1024.0 * 1024.0) if hasattr(comfy.model_management, 'get_total_memory') else (vram_gb * 1024.0)
        unet_size_mb = float(stage1_model.model_size()) / (1024.0 * 1024.0) if hasattr(stage1_model, 'model_size') else 12224.0
        est_headroom_mb = total_vram_mb - unet_size_mb
        m_inner = getattr(stage1_model, 'model', None)
        m_cfg = getattr(m_inner, 'model_config', None)
        cfg_cls = str(getattr(m_cfg, '__class__', type(m_cfg)).__name__).lower()
        diff_mod = getattr(m_inner, 'diffusion_model', None)
        diff_cls = str(getattr(diff_mod, '__class__', type(diff_mod)).__name__).lower()
        cond_meta = positive[0][1] if (isinstance(positive, list) and len(positive) > 0 and isinstance(positive[0], (list, tuple)) and len(positive[0]) > 1 and isinstance(positive[0][1], dict)) else {}
        has_flux_pooled = isinstance(cond_meta.get('pooled_output'), torch.Tensor) and cond_meta['pooled_output'].numel() > 0
        ctx_tensor = positive[0][0] if (isinstance(positive, list) and len(positive) > 0 and isinstance(positive[0], (list, tuple)) and len(positive[0]) > 0 and isinstance(positive[0][0], torch.Tensor)) else None
        ctx_dim = int(ctx_tensor.shape[-1]) if isinstance(ctx_tensor, torch.Tensor) and ctx_tensor.ndim >= 2 else 0
        is_sdxl = ('sdxl' in cfg_cls or 'xl' in cfg_cls)
        is_krea2_arch = (not is_sdxl) and ('krea' in cfg_cls or 'krea' in diff_cls or (not has_flux_pooled and ctx_dim != 4096))
        is_true_flux1 = (not is_sdxl) and (('flux' in cfg_cls or 'flux' in diff_cls) and not is_krea2_arch and has_flux_pooled and ctx_dim == 4096)
        cand_cn = None
        for fn in cn_files:
            fl = str(fn).lower()
            if is_krea2_arch and 'krea' in fl and not any(x in fl for x in ('sd15', 'sdxl', 'wan', 'v1-5')):
                cand_cn = fn
                break
            elif is_true_flux1 and any(k in fl for k in ('flux', 'union', 'instantx', 'shakker', 'xlabs', 'jasper')) and not any(x in fl for x in ('krea', 'sd15', 'sdxl', 'wan', 'v1-5')):
                cand_cn = fn
                if 'union' in fl or 'pro' in fl:
                    break
            elif is_sdxl and any(k in fl for k in ('sdxl', 'xl', 'xinsir', 'mistoline', 'union')) and not any(x in fl for x in ('flux', 'krea', 'sd15')):
                cand_cn = fn
                if 'union' in fl or 'xinsir' in fl:
                    break
        if not cand_cn:
            if is_krea2_arch:
                print('[EZ-CN-GUARD] 🛡️ Krea 2 (Qwen3-VL + WanVAE) detekterad -> Hoppar över inkompatibel Flux.1-ControlNet och kör 0 MB artefaktfri In-Loop Struktur- & Anatomi-styrning.')
            return (positive, negative, None)
        if tier_num == '1' and (vram_gb < 15.0 or est_headroom_mb < 3800.0):
            print(f'[EZ-CN-SHIELD] 🛡️ Tier-1 VRAM-budget ({est_headroom_mb:.0f} MB marginal efter UNet {unet_size_mb:.0f} MB) -> Kör 0 MB In-Loop Struktur-styrning för att undvika VRAM-swapping.')
            return (positive, negative, None)
        cn_path = folder_paths.get_full_path('controlnet', cand_cn)
        if not cn_path:
            return (positive, negative, None)
        is_2d_cn = str(style_low or 'realism').strip().lower() in ('anime', 'cartoonish')
        (ih, iw) = (int(src_bhwc.shape[1]), int(src_bhwc.shape[2]))
        ob = dict(omni_b) if isinstance(omni_b, dict) else {}
        s1_mode = str(ob.get('slot1_focus_mode', '') or '').strip().lower()
        s4_dt_str = max(0.0, min(1.0, float(ob.get('slot4_depth_and_tile_strength', 0.90) or 0.90)))
        c_map = ob.get('canny_map')
        p_map = ob.get('openpose_map')
        d_map = ob.get('depth_1ch')
        if isinstance(c_map, torch.Tensor) and c_map.ndim == 4 and isinstance(d_map, torch.Tensor) and d_map.ndim == 4:
            cm_r = F.interpolate(c_map.float(), size=(ih, iw), mode='bilinear', align_corners=False)
            dm_r = F.interpolate(d_map.float(), size=(ih, iw), mode='bilinear', align_corners=False).expand(1, 3, ih, iw)
            pm_r = F.interpolate(p_map.float(), size=(ih, iw), mode='bilinear', align_corners=False) if (isinstance(p_map, torch.Tensor) and p_map.ndim == 4) else cm_r
            if is_2d_cn:
                (w_c, w_d, w_p) = (0.12, 0.32 * s4_dt_str, 0.56)
            elif 'openpose' in s1_mode or 'keypoint' in s1_mode:
                (w_c, w_d, w_p) = (0.35, 0.20 * s4_dt_str, 0.55)
            elif 'inpaint' in s1_mode:
                (w_c, w_d, w_p) = (0.50, 0.30 * s4_dt_str, 0.20)
            elif 'temporal' in s1_mode or 'motion' in s1_mode or 'liveportrait' in s1_mode:
                (w_c, w_d, w_p) = (0.30, 0.25 * s4_dt_str, 0.50)
            elif 'foreground' in s1_mode or 'alpha' in s1_mode or 'matte' in s1_mode or 'layerdiffusion' in s1_mode:
                (w_c, w_d, w_p) = (0.55, 0.35 * s4_dt_str, 0.15)
            else:
                (w_c, w_d, w_p) = (0.45, 0.35 * s4_dt_str, 0.30)
            if wardrobe_edit_active:
                w_c = w_c * 0.18
                w_d = w_d * 0.55
            hint_bchw = torch.clamp(cm_r * w_c + dm_r * w_d + pm_r * w_p, 0.0, 1.0)
        else:
            bchw_s = src_bhwc[:1, :, :, :3].detach().cpu().float().permute(0, 3, 1, 2).contiguous()
            lum_s = 0.299 * bchw_s[:, 0:1] + 0.587 * bchw_s[:, 1:2] + 0.114 * bchw_s[:, 2:3]
            gx = F.pad(lum_s[:, :, :, 1:] - lum_s[:, :, :, :-1], (0, 1, 0, 0))
            gy = F.pad(lum_s[:, :, 1:, :] - lum_s[:, :, :-1, :], (0, 0, 0, 1))
            edge_s = torch.clamp(torch.sqrt(gx * gx + gy * gy + 1e-06) * 6.0, 0.0, 1.0)
            edge_mult = 0.22 if wardrobe_edit_active else (0.42 if is_2d_cn else 0.65)
            hint_bchw = torch.clamp(edge_s.expand(1, 3, ih, iw) * edge_mult + bchw_s * (0.18 if is_2d_cn else 0.35), 0.0, 1.0)
        if isinstance(co_star_t2i_mask, torch.Tensor):
            cs_px = F.interpolate(co_star_t2i_mask.detach().cpu().float(), size=(ih, iw), mode='bilinear', align_corners=False)
            hint_bchw = hint_bchw * torch.clamp(1.0 - cs_px, 0.0, 1.0)
        hint_bhwc = hint_bchw.permute(0, 2, 3, 1).contiguous()
        s1_str_raw = float(ob.get('slot1_strength', 0.85) or 0.85)
        if is_2d_cn:
            (cn_str, end_pct) = (min(0.38, s1_str_raw * 0.40), 0.32)
        elif tier_num == '4':
            (cn_str, end_pct) = (min(0.86, s1_str_raw * 0.82), 0.78)
        elif tier_num == '3':
            (cn_str, end_pct) = (min(0.80, s1_str_raw * 0.75), 0.65)
        elif tier_num == '2':
            (cn_str, end_pct) = (min(0.74, s1_str_raw * 0.70), 0.52)
        else:
            (cn_str, end_pct) = (min(0.68, s1_str_raw * 0.64), 0.42)
        if wardrobe_edit_active:
            cn_str = min(cn_str, 0.44)
            end_pct = min(end_pct, 0.36)
        cnet_obj = comfy.controlnet.load_controlnet(cn_path)
        if cnet_obj is None:
            return (positive, negative, None)
        safe_vae = _ControlNet4DVAEProxy(image_vae) if image_vae is not None else None
        out_pos = []
        out_neg = []
        for (src_cond, dst_cond) in ((positive, out_pos), (negative, out_neg)):
            for t in src_cond:
                n = [t[0], t[1].copy()]
                c_net = cnet_obj.copy().set_cond_hint(hint_bhwc.movedim(-1, 1), cn_str, (0.0, end_pct), vae=safe_vae)
                if 'control' in n[1]:
                    c_net.set_previous_controlnet(n[1]['control'])
                n[1]['control'] = c_net
                n[1]['control_apply_to_uncond'] = False
                dst_cond.append(n)
        print(f'[EZ-CN-BRIDGE] 🦾 Aktiverade Tier-{tier_num} ControlNet ({cand_cn}) i Stage 1 (Styrka {cn_str:.2f} | Fönster 0% -> {end_pct*100:.0f}% | VRAM: {vram_gb:.0f}GB)')
        return (out_pos, out_neg, cnet_obj)
    except Exception:
        return (positive, negative, None)


def _evict_stage1_controlnet_from_vram(cnet_obj, tier_profile: dict=None):
    if cnet_obj is None:
        return
    try:
        prof = dict(tier_profile) if isinstance(tier_profile, dict) else {}
        if bool(prof.get('persistent_vram_weights', False)):
            return
        if hasattr(cnet_obj, 'cleanup'):
            cnet_obj.cleanup()
        del cnet_obj
        if hasattr(comfy.model_management, 'soft_empty_cache'):
            comfy.model_management.soft_empty_cache()
        gc.collect()
    except Exception:
        return


def apply_normalized_attention_guidance(
    z_pos,
    z_neg,
    nag_scale: float = 3.5,
    nag_tau: float = 2.5,
    nag_alpha: float = 0.25,
    audio_nag_scale_cap: float = 2.0,
    protect_anchor_frames: int = 0,
    audio_nag_scale: float = 0.0,
    audio_nag_alpha: float = 0.0,
):
    """Normalized Attention/Prediction Guidance (NAG, Chen et al. 2025):
    Extrapolates positive away from negative while clamping L1 norm ratio <= nag_tau
    and convexly blending by nag_alpha so CFG=1.0 turbo/distilled models honor negative
    prompts without dark skin spots or latent explosion. Supports 4D/5D tensors and NestedTensor.
    When protect_anchor_frames > 0 on 5D video tensors, Frame 0..protect_anchor_frames-1
    stay 100% locked to z_pos and the immediate next token ramps smoothly at 50%.
    When audio_nag_scale > 1.001, audio streams (NestedTensor idx >= 1) use audio_nag_scale
    and audio_nag_alpha independently, enabling Audio-Only NAG when nag_scale <= 1.0."""
    scale = float(nag_scale or 1.0)
    tau = max(1.0, float(nag_tau or 2.5))
    alpha = max(0.0, min(1.0, float(0.25 if nag_alpha is None else nag_alpha)))
    aud_scale_ovr = float(audio_nag_scale or 0.0)
    aud_alpha_ovr = max(0.0, min(1.0, float(audio_nag_alpha or 0.0)))
    prot_t = max(0, int(protect_anchor_frames or 0))
    has_video_nag = (scale > 1.001 and alpha > 1e-05)
    has_audio_only_nag = (aud_scale_ovr > 1.001 and (aud_alpha_ovr > 1e-05 or alpha > 1e-05))
    if (not has_video_nag and not has_audio_only_nag) or z_pos is None or z_neg is None:
        return z_pos

    def _nag_single_tensor(tp: torch.Tensor, tn: torch.Tensor, eff_scale: float, eff_alpha: float, prot_frames: int = 0) -> torch.Tensor:
        if eff_scale <= 1.001 or eff_alpha <= 1e-05:
            return tp
        if not isinstance(tp, torch.Tensor) or not isinstance(tn, torch.Tensor) or tp.shape != tn.shape:
            return tp
        zp = tp.float()
        zn = tn.to(device=zp.device, dtype=torch.float32)
        z_tilde = zp + (eff_scale - 1.0) * (zp - zn)
        norm_dim = 1 if zp.ndim >= 4 else -1
        norm_pos = zp.abs().mean(dim=norm_dim, keepdim=True).clamp(min=1e-06)
        norm_tilde = z_tilde.abs().mean(dim=norm_dim, keepdim=True).clamp(min=1e-06)
        ratio = norm_tilde / norm_pos
        clamp_factor = torch.where(ratio > tau, tau / ratio, torch.ones_like(ratio))
        z_hat = z_tilde * clamp_factor
        z_out = torch.lerp(zp, z_hat, eff_alpha)
        if prot_frames > 0 and zp.ndim == 5 and int(zp.shape[2]) > prot_frames:
            z_out = z_out.clone()
            z_out[:, :, :prot_frames, :, :] = zp[:, :, :prot_frames, :, :]
            if int(zp.shape[2]) > prot_frames + 1:
                z_out[:, :, prot_frames:prot_frames + 1, :, :] = torch.lerp(
                    zp[:, :, prot_frames:prot_frames + 1, :, :],
                    z_out[:, :, prot_frames:prot_frames + 1, :, :],
                    0.5,
                )
        return z_out.to(dtype=tp.dtype)

    if hasattr(z_pos, 'tensors') and hasattr(z_neg, 'tensors'):
        p_list = list(z_pos.tensors)
        n_list = list(z_neg.tensors)
        if len(p_list) == len(n_list) and len(p_list) > 0:
            out_t = []
            for idx, (pt, nt) in enumerate(zip(p_list, n_list)):
                if idx == 0:
                    s_i = scale
                    a_i = alpha
                else:
                    s_i = aud_scale_ovr if aud_scale_ovr > 1.001 else min(scale, float(audio_nag_scale_cap))
                    a_i = aud_alpha_ovr if aud_alpha_ovr > 1e-05 else alpha
                out_t.append(_nag_single_tensor(pt, nt, s_i, a_i, prot_frames=(prot_t if idx == 0 else 0)))
            try:
                return type(z_pos)(out_t)
            except Exception:
                return z_pos
    if isinstance(z_pos, torch.Tensor) and isinstance(z_neg, torch.Tensor):
        return _nag_single_tensor(z_pos, z_neg, scale, alpha, prot_frames=prot_t)
    return z_pos


def _snapshot_model_options(model):
    if model is None:
        return None
    m_opts = getattr(model, 'model_options', None)
    if not isinstance(m_opts, dict):
        return None
    snap = {}
    for k, v in m_opts.items():
        if isinstance(v, dict):
            sub = {}
            for sk, sv in v.items():
                if isinstance(sv, dict):
                    sub[sk] = dict(sv)
                elif isinstance(sv, list):
                    sub[sk] = list(sv)
                else:
                    sub[sk] = sv
            snap[k] = sub
        elif isinstance(v, list):
            snap[k] = list(v)
        else:
            snap[k] = v
    return snap


def _restore_model_options(model, saved_opts) -> None:
    if model is None or not isinstance(saved_opts, dict):
        return
    m_opts = getattr(model, 'model_options', None)
    if isinstance(m_opts, dict):
        m_opts.clear()
        m_opts.update(saved_opts)
    else:
        try:
            model.model_options = dict(saved_opts)
        except Exception:
            pass


def _cleanup_ephemeral_loaded_patcher_04(ephemeral_patcher, long_lived_parent=None) -> int:
    if ephemeral_patcher is None or ephemeral_patcher is long_lived_parent:
        return 0
    cleaned = 0
    try:
        loaded_list = getattr(comfy.model_management, 'current_loaded_models', None)
        if isinstance(loaded_list, list):
            for idx in range(len(loaded_list) - 1, -1, -1):
                lm = loaded_list[idx]
                try:
                    lm_model = getattr(lm, 'model', None)
                except Exception:
                    lm_model = None
                if lm_model is ephemeral_patcher:
                    try:
                        if hasattr(lm, 'model_unload') and callable(lm.model_unload):
                            lm.model_unload()
                    except Exception:
                        pass
                    try:
                        loaded_list.pop(idx)
                    except Exception:
                        pass
                    cleaned += 1
    except Exception:
        pass
    return cleaned


def attach_nag_model_wrapper(
    model,
    negative_cond,
    enable_nag: bool = False,
    nag_scale: float = 3.5,
    nag_tau: float = 2.5,
    nag_alpha: float = 0.25,
    nag_sigma_floor: float = 0.08,
    audio_nag_scale_cap: float = 2.0,
    nag_sigma_ceil: float = 1.0,
    protect_anchor_frames: int = 0,
    mutate_in_place: bool = False,
    audio_nag_scale: float = 0.0,
    audio_nag_alpha: float = 0.0,
    audio_nag_sigma_ceil: float = None,
):
    """Attach optional Normalized Attention Guidance (NAG) to any ComfyUI ModelPatcher
    (Krea 2, Flux, MOSS, Qwen-Image, SDXL, Wan, MiniMax H3 NestedTensor).
    Works cleanly at CFG=1.0 and chains with any existing model_function_wrapper.
    For I2VA/FL2VA video, set nag_sigma_ceil=0.80 and protect_anchor_frames=1 so Step 1
    locks 100% onto the keyframe/handoff framing before NAG refines mid-denoise details.
    Set audio_nag_sigma_ceil=1.00 independently when no_model_music=True so Audio NAG
    actively suppresses musical priors from Step 1 without touching Video Step-1 framing."""
    has_vid_nag = float(nag_scale or 1.0) > 1.001 and float(nag_alpha or 0.0) > 1e-05
    has_aud_nag = float(audio_nag_scale or 0.0) > 1.001 and (float(audio_nag_alpha or 0.0) > 1e-05 or float(nag_alpha or 0.0) > 1e-05)
    if (not enable_nag) or (not has_vid_nag and not has_aud_nag):
        return model
    if model is None or not isinstance(negative_cond, list) or len(negative_cond) == 0:
        return model
    neg_item = negative_cond[0]
    if not isinstance(neg_item, (list, tuple)) or len(neg_item) < 1 or not isinstance(neg_item[0], torch.Tensor):
        return model
    neg_ca_cpu = neg_item[0].detach().cpu()
    if float(neg_ca_cpu.float().abs().max().item()) <= 1e-05:
        return model
    neg_meta = dict(neg_item[1]) if (len(neg_item) > 1 and isinstance(neg_item[1], dict)) else {}
    neg_pooled_cpu = neg_meta.get('pooled_output')
    if isinstance(neg_pooled_cpu, torch.Tensor):
        neg_pooled_cpu = neg_pooled_cpu.detach().cpu()
    else:
        neg_pooled_cpu = None
    neg_attn_mask_cpu = neg_meta.get('attention_mask')
    if isinstance(neg_attn_mask_cpu, torch.Tensor):
        neg_attn_mask_cpu = neg_attn_mask_cpu.detach().cpu()
    else:
        neg_attn_mask_cpu = None
    if bool(mutate_in_place):
        cloned = model
    else:
        try:
            cloned = model.clone()
        except Exception:
            return model
    prev_wrapper = None
    try:
        m_opts = getattr(cloned, 'model_options', None)
        if isinstance(m_opts, dict):
            prev_wrapper = m_opts.get('model_function_wrapper', None)
    except Exception:
        prev_wrapper = None

    inner_m_nag = getattr(cloned, 'model', None)
    diff_m_nag = getattr(inner_m_nag, 'diffusion_model', None) if inner_m_nag is not None else getattr(cloned, 'diffusion_model', None)

    def _callable_uses_aimdo(fn_obj, _depth: int = 0) -> bool:
        if fn_obj is None or _depth > 3:
            return False
        _aimdo_tokens = ('malloc_graph_begin', 'malloc_graph_end', 'model_prefetch')
        try:
            raw_fn = getattr(fn_obj, '__func__', fn_obj)
            code_obj = getattr(raw_fn, '__code__', None)
            if code_obj is not None:
                co_names = getattr(code_obj, 'co_names', ()) or ()
                if any(n in co_names for n in _aimdo_tokens):
                    return True
                for const_v in (getattr(code_obj, 'co_consts', ()) or ()):
                    sub_names = getattr(const_v, 'co_names', None)
                    if sub_names and any(n in sub_names for n in _aimdo_tokens):
                        return True
            wrapped_fn = getattr(raw_fn, '__wrapped__', None)
            if wrapped_fn is not None and wrapped_fn is not raw_fn:
                if _callable_uses_aimdo(wrapped_fn, _depth + 1):
                    return True
            closure_cells = getattr(raw_fn, '__closure__', None) or ()
            for cell in closure_cells[:6]:
                try:
                    cell_val = cell.cell_contents
                except Exception:
                    continue
                if callable(cell_val) and cell_val is not raw_fn:
                    if _callable_uses_aimdo(cell_val, _depth + 1):
                        return True
        except Exception:
            pass
        return False

    def _detect_aimdo_nag() -> bool:
        import sys
        try:
            cli_mod = sys.modules.get('comfy.cli_args')
            cli_args = getattr(cli_mod, 'args', None) if cli_mod is not None else None
            if cli_args is not None and bool(getattr(cli_args, 'disable_comfy_compiler', False)):
                return False
        except Exception:
            pass
        for cand_obj in (diff_m_nag, inner_m_nag, cloned):
            if cand_obj is None:
                continue
            if bool(getattr(cand_obj, '_ez_uses_aimdo_malloc_graph', False)):
                return True
            for attr_n in ('forward', '_apply_model', 'apply_model', 'forward_orig'):
                if _callable_uses_aimdo(getattr(cand_obj, attr_n, None)):
                    return True
            try:
                for cls in getattr(type(cand_obj), '__mro__', ())[:6]:
                    if cls is object:
                        continue
                    cls_dict = getattr(cls, '__dict__', {})
                    for attr_n in ('forward', '_apply_model', 'apply_model', 'forward_orig'):
                        if attr_n in cls_dict and _callable_uses_aimdo(cls_dict[attr_n]):
                            return True
            except Exception:
                pass
        return False

    def _cleanup_aimdo_on_nag_abort() -> None:
        import sys
        try:
            mp_mod = sys.modules.get('comfy.model_prefetch')
            cleanup_fn = getattr(mp_mod, 'cleanup_malloc_graph', None) if mp_mod is not None else None
            if callable(cleanup_fn):
                cleanup_fn()
        except Exception:
            pass

    aimdo_nag_active = bool(_detect_aimdo_nag())
    nag_runtime_state = {'disabled': False}

    def _align_batch(src_t: torch.Tensor, target_b: int, dev, dt) -> torch.Tensor:
        t_out = src_t.to(device=dev, dtype=dt)
        if t_out.ndim >= 2 and int(t_out.shape[0]) != int(target_b):
            if int(t_out.shape[0]) == 1:
                reps = [int(target_b)] + [1] * (t_out.ndim - 1)
                t_out = t_out.repeat(*reps)
            else:
                t_out = t_out[:int(target_b)]
        return t_out

    def _align_mask_tail(mask_t: torch.Tensor, target_len: int, valid_len: int) -> torch.Tensor:
        cur_len = int(mask_t.shape[-1])
        if cur_len == int(target_len):
            return mask_t
        if cur_len > int(target_len):
            return mask_t[..., :int(target_len)].contiguous()
        pad_shape = list(mask_t.shape[:-1]) + [int(target_len) - cur_len]
        pad_zeros = torch.zeros(pad_shape, device=mask_t.device, dtype=mask_t.dtype)
        out_m = torch.cat([mask_t, pad_zeros], dim=-1)
        if 0 < int(valid_len) < int(target_len):
            out_m[..., int(valid_len):] = 0
        return out_m.contiguous()

    def _ez_nag_wrapper(apply_model_fn, args_dict):
        if callable(prev_wrapper):
            pred_pos = prev_wrapper(apply_model_fn, args_dict)
        else:
            pred_pos = apply_model_fn(args_dict['input'], args_dict['timestep'], **args_dict['c'])
        if bool(nag_runtime_state.get('disabled', False)):
            return pred_pos
        try:
            inp_x = args_dict['input']
            t_sig = args_dict['timestep']
            c_dict = args_dict['c']
            if not isinstance(c_dict, dict) or 'c_crossattn' not in c_dict or not isinstance(c_dict['c_crossattn'], torch.Tensor):
                return pred_pos
            def _extract_norm_sigma(ts_obj) -> float:
                raw_v = float(ts_obj.flatten()[0].detach().cpu().item()) if isinstance(ts_obj, torch.Tensor) and ts_obj.numel() > 0 else 1.0
                return (raw_v / 1000.0) if raw_v > 1.5 else raw_v

            def _sigma_gated_alpha(base_a: float, s_val: float, s_floor: float, s_ceil: float) -> float:
                if base_a <= 1e-05 or s_val < s_floor:
                    return 0.0
                if s_ceil >= 0.999:
                    return base_a
                hi_cut = s_ceil + 0.05
                lo_full = max(s_floor + 0.05, s_ceil - 0.15)
                if s_val >= hi_cut:
                    return 0.0
                if s_val > lo_full and hi_cut > lo_full:
                    u_hi = max(0.0, min(1.0, (hi_cut - s_val) / (hi_cut - lo_full)))
                    return base_a * (0.5 - 0.5 * math.cos(u_hi * math.pi))
                return base_a

            t_has_multi = hasattr(t_sig, 'tensors') and len(t_sig.tensors) > 0
            t_vid = t_sig.tensors[0] if t_has_multi else t_sig
            t_aud = t_sig.tensors[1] if (t_has_multi and len(t_sig.tensors) >= 2) else t_vid
            sig_vid = _extract_norm_sigma(t_vid)
            sig_aud = _extract_norm_sigma(t_aud)
            eff_aud_ceil = float(audio_nag_sigma_ceil) if audio_nag_sigma_ceil is not None else float(nag_sigma_ceil)
            base_vid_alpha = float(nag_alpha) if has_vid_nag else 0.0
            base_aud_alpha = (float(audio_nag_alpha) if float(audio_nag_alpha or 0.0) > 1e-05 else float(nag_alpha)) if (has_aud_nag or (has_vid_nag and float(audio_nag_scale_cap or 0.0) > 1.001 and hasattr(pred_pos, 'tensors'))) else 0.0
            eff_alpha = _sigma_gated_alpha(base_vid_alpha, sig_vid, float(nag_sigma_floor), float(nag_sigma_ceil))
            eff_aud_alpha = _sigma_gated_alpha(base_aud_alpha, sig_aud, float(nag_sigma_floor), eff_aud_ceil)
            if eff_alpha <= 1e-04 and eff_aud_alpha <= 1e-04:
                return pred_pos
            # When standard CFG > 1.0 batches [cond, uncond] together, only guide the cond rows (cond_or_uncond == 0)
            c_or_u = args_dict.get('cond_or_uncond', None)
            if isinstance(c_or_u, (list, tuple)) and len(c_or_u) > 0:
                if all(int(x) != 0 for x in c_or_u):
                    return pred_pos
            ref_ca = c_dict['c_crossattn']
            if neg_ca_cpu.ndim != ref_ca.ndim or neg_ca_cpu.shape[-1] != ref_ca.shape[-1]:
                return pred_pos
            neg_ca_dev = _align_batch(neg_ca_cpu, int(ref_ca.shape[0]), ref_ca.device, ref_ca.dtype)
            if neg_ca_dev.ndim == 4 and int(neg_ca_dev.shape[1]) != int(ref_ca.shape[1]):
                if int(neg_ca_dev.shape[1]) == 1:
                    neg_ca_dev = neg_ca_dev.repeat(1, int(ref_ca.shape[1]), 1, 1)
                else:
                    neg_ca_dev = neg_ca_dev[:, :int(ref_ca.shape[1])]
            orig_neg_seq = int(neg_ca_dev.shape[-2]) if neg_ca_dev.ndim >= 3 else 0
            target_pos_seq = int(ref_ca.shape[-2]) if ref_ca.ndim >= 3 else 0
            if aimdo_nag_active and neg_ca_dev.ndim >= 3 and orig_neg_seq != target_pos_seq:
                if orig_neg_seq <= 0 or target_pos_seq <= 0:
                    return pred_pos
                if orig_neg_seq > target_pos_seq:
                    neg_ca_dev = neg_ca_dev[..., :target_pos_seq, :].contiguous()
                else:
                    pad_cnt = target_pos_seq - orig_neg_seq
                    pad_tail = neg_ca_dev[..., -1:, :].expand(*neg_ca_dev.shape[:-2], pad_cnt, neg_ca_dev.shape[-1])
                    neg_ca_dev = torch.cat([neg_ca_dev, pad_tail], dim=-2).contiguous()
            if aimdo_nag_active and tuple(int(s) for s in neg_ca_dev.shape) != tuple(int(s) for s in ref_ca.shape):
                return pred_pos
            c_neg = dict(c_dict)
            c_neg['c_crossattn'] = neg_ca_dev
            eff_neg_seq = int(neg_ca_dev.shape[-2]) if neg_ca_dev.ndim >= 3 else 0
            if 'attention_mask' in c_neg and isinstance(c_neg.get('attention_mask'), torch.Tensor):
                pos_am = c_neg['attention_mask']
                if neg_attn_mask_cpu is not None:
                    am_dev = _align_batch(neg_attn_mask_cpu, int(pos_am.shape[0]), pos_am.device, pos_am.dtype)
                    if aimdo_nag_active and am_dev.ndim == pos_am.ndim:
                        am_dev = _align_mask_tail(am_dev, int(pos_am.shape[-1]), orig_neg_seq)
                    c_neg['attention_mask'] = am_dev
                elif aimdo_nag_active:
                    synth_am = torch.ones_like(pos_am)
                    if 0 < orig_neg_seq < int(pos_am.shape[-1]):
                        synth_am[..., orig_neg_seq:] = 0
                    c_neg['attention_mask'] = synth_am
                elif int(pos_am.shape[-1]) != eff_neg_seq:
                    c_neg.pop('attention_mask', None)
            if 'context_mask' in c_neg and isinstance(c_neg.get('context_mask'), torch.Tensor):
                pos_cm = c_neg['context_mask']
                if aimdo_nag_active:
                    synth_cm = torch.ones_like(pos_cm)
                    if 0 < orig_neg_seq < int(pos_cm.shape[-1]):
                        synth_cm[..., orig_neg_seq:] = 0
                    c_neg['context_mask'] = synth_cm
                elif int(pos_cm.shape[-1]) != eff_neg_seq:
                    c_neg.pop('context_mask', None)
            if neg_pooled_cpu is not None and isinstance(c_dict.get('y'), torch.Tensor) and neg_pooled_cpu.ndim == c_dict['y'].ndim and neg_pooled_cpu.shape[-1] == c_dict['y'].shape[-1]:
                c_neg['y'] = _align_batch(neg_pooled_cpu, int(c_dict['y'].shape[0]), c_dict['y'].device, c_dict['y'].dtype)
            try:
                with torch.inference_mode():
                    pred_neg = apply_model_fn(inp_x, t_sig, **c_neg)
            except Exception as nag_neg_exc:
                _cleanup_aimdo_on_nag_abort()
                nag_runtime_state['disabled'] = True
                print(f'[EZ-NAG] ⚠️ Negative pass aborted ({type(nag_neg_exc).__name__}: {nag_neg_exc}) — disabling NAG for current window.')
                return pred_pos
            guided = apply_normalized_attention_guidance(
                pred_pos,
                pred_neg,
                nag_scale=nag_scale,
                nag_tau=nag_tau,
                nag_alpha=eff_alpha,
                audio_nag_scale_cap=audio_nag_scale_cap,
                protect_anchor_frames=protect_anchor_frames,
                audio_nag_scale=audio_nag_scale,
                audio_nag_alpha=eff_aud_alpha,
            )
            # If standard CFG batched both cond (0) and uncond (1) rows, restore uncond rows untouched
            if isinstance(c_or_u, (list, tuple)) and len(c_or_u) >= 2 and any(int(x) != 0 for x in c_or_u) and isinstance(guided, torch.Tensor) and isinstance(pred_pos, torch.Tensor) and int(guided.shape[0]) == len(c_or_u):
                out_mix = guided.clone()
                for row_i, flag_i in enumerate(c_or_u):
                    if int(flag_i) != 0:
                        out_mix[row_i] = pred_pos[row_i]
                return out_mix
            return guided
        except Exception:
            return pred_pos

    if hasattr(cloned, 'set_model_unet_function_wrapper'):
        cloned.set_model_unet_function_wrapper(_ez_nag_wrapper)
    return cloned


def sample_stage_with_sigmas(model, seed, cfg, sampler_name, scheduler, positive, negative, latent, sigmas, disable_noise, tier_profile=None, purge_after: bool=False, enable_nag: bool=False, nag_scale: float=3.5, nag_tau: float=2.5, nag_alpha: float=0.25, nag_sigma_floor: float=0.08):
    prof = dict(tier_profile) if isinstance(tier_profile, dict) else {}
    if hasattr(comfy.model_management, 'throw_exception_if_processing_interrupted'):
        comfy.model_management.throw_exception_if_processing_interrupted()
    try:
        from .engine_ez_01_cinematrix_canvas_ingest import enforce_cinematrix_thermal_shield
        enforce_cinematrix_thermal_shield('Krea2-Stage-Start', tier_profile=prof, force_inter_stage_pause=True)
    except Exception:
        enforce_cinematrix_thermal_shield = None
    try:
        cur_res = int(getattr(comfy.model_management, 'EXTRA_RESERVED_VRAM', 0) or 0)
        if cur_res > 900 * 1024 * 1024:
            comfy.model_management.EXTRA_RESERVED_VRAM = 600 * 1024 * 1024
    except Exception:
        pass
    latent_image = latent['samples']
    latent_image = comfy.sample.fix_empty_latent_channels(model, latent_image)
    if disable_noise:
        noise = torch.zeros(latent_image.size(), dtype=latent_image.dtype, layout=latent_image.layout, device='cpu')
    else:
        batch_inds = latent.get('batch_index', None)
        noise = comfy.sample.prepare_noise(latent_image, seed, batch_inds)
    noise_mask = latent.get('noise_mask', None)
    steps = max(1, len(sigmas) - 1)
    base_cb = latent_preview.prepare_callback(model, steps)
    reactor_ref_lat = latent.get('reactor_ref_latent', None)
    reactor_struct_w = float(latent.get('reactor_struct_weight', 0.0) or 0.0)
    reactor_mask_lat = latent.get('reactor_struct_mask', None)
    reactor_mouth_lat = latent.get('reactor_mouth_mask', None)
    reactor_is_2d = bool(latent.get('reactor_2d_style', False))
    reactor_focus_mode = str(latent.get('reactor_focus_mode', '') or '').strip().lower()
    orig_model_opts = _snapshot_model_options(model)
    run_model = model
    prev_fp16_acc = getattr(torch.backends.cuda.matmul, 'allow_fp16_accumulation', False) if hasattr(torch.backends, 'cuda') and hasattr(torch.backends.cuda, 'matmul') else False
    raw_sample_fn = getattr(comfy.sample.sample, '_multigpu_original', getattr(comfy.sample.sample, '__wrapped__', comfy.sample.sample))
    try:
        if isinstance(reactor_ref_lat, torch.Tensor) and reactor_struct_w > 0.01:
            try:
                import torch.nn.functional as F
                s_max_stage = float(sigmas[0].detach().cpu().item()) if isinstance(sigmas, torch.Tensor) and len(sigmas) > 0 else 1.0
                s_max_norm = (s_max_stage / 1000.0) if s_max_stage > 1.5 else s_max_stage
                s_ceil = max(0.68, min(1.0, s_max_norm))
                s_floor = max(0.70, min(0.88, s_ceil * 0.78)) if reactor_is_2d else max(0.50, min(0.80, s_ceil * 0.65))
                is_pose_line_focus = any((k in reactor_focus_mode for k in ('openpose', 'lineart', 'canny', 'scribble', 'dwpose')))
                is_temporal_focus = 'temporalnet' in reactor_focus_mode
                is_layer_focus = 'layerdiffusion' in reactor_focus_mode
                is_inpaint_focus = 'inpaint' in reactor_focus_mode
                blur_r_struct = (1.65 if reactor_is_2d else 1.15) + (0.35 if is_temporal_focus else 0.0)
                low_step_mult = 0.72 if is_pose_line_focus else (1.14 if (is_temporal_focus or is_inpaint_focus) else 1.0)
                ref_f_cpu = reactor_ref_lat.detach().cpu().float()
                ref_low_cpu = _gaussian_blur_2d(ref_f_cpu, blur_r_struct)
                ref_hi_cpu = ref_f_cpu - ref_low_cpu
                lat_mag = ref_f_cpu.abs().mean(dim=1, keepdim=True)
                gx_l = F.pad(lat_mag[:, :, :, 1:] - lat_mag[:, :, :, :-1], (0, 1, 0, 0))
                gy_l = F.pad(lat_mag[:, :, 1:, :] - lat_mag[:, :, :-1, :], (0, 0, 0, 1))
                edge_lat = _gaussian_blur_2d(torch.sqrt(gx_l * gx_l + gy_l * gy_l + 1e-06), 1.15)
                edge_peak = torch.clamp(edge_lat.amax(dim=(-2, -1), keepdim=True), min=1e-04)
                edge_norm = torch.clamp(edge_lat / edge_peak, 0.0, 1.0)
                if isinstance(reactor_mask_lat, torch.Tensor) and reactor_mask_lat.shape[-2:] == ref_f_cpu.shape[-2:]:
                    anat_m = torch.clamp(reactor_mask_lat.detach().cpu().float(), 0.0, 1.0)
                    if is_pose_line_focus:
                        spatial_mod_cpu = torch.clamp(0.18 + anat_m * 0.25 + edge_norm * 0.62, 0.18, 1.0)
                    elif is_layer_focus:
                        spatial_mod_cpu = torch.clamp(0.16 + anat_m * 0.62 + edge_norm * 0.24, 0.16, 1.0)
                    elif is_inpaint_focus:
                        spatial_mod_cpu = torch.clamp(0.36 + anat_m * 0.42 + edge_norm * 0.25, 0.36, 1.0)
                    else:
                        spatial_mod_cpu = torch.clamp(0.25 + anat_m * 0.45 + edge_norm * 0.30, 0.25, 1.0)
                else:
                    edge_gain = 0.68 if is_pose_line_focus else 0.50
                    base_gain = 0.20 if is_pose_line_focus else 0.30
                    spatial_mod_cpu = torch.clamp(base_gain + edge_gain * edge_norm, base_gain, 0.90)
                spatial_mod_cpu = _gaussian_blur_2d(spatial_mod_cpu, 1.25)
                mouth_mod_cpu = None
                if isinstance(reactor_mouth_lat, torch.Tensor) and reactor_mouth_lat.shape[-2:] == ref_f_cpu.shape[-2:]:
                    mm_c = torch.clamp(reactor_mouth_lat.detach().cpu().float(), 0.0, 1.0)
                    r_hi_m = ref_hi_cpu.abs().mean(dim=1, keepdim=True) * mm_c
                    r_hi_pk = torch.clamp(r_hi_m.amax(dim=(-2, -1), keepdim=True), min=1e-04)
                    mouth_mod_cpu = torch.clamp(mm_c * torch.clamp((r_hi_m / r_hi_pk) * 1.75, 0.0, 1.0), 0.0, 1.0)
                prev_reactor_wrapper = None
                try:
                    rm_opts = getattr(run_model, 'model_options', None)
                    if isinstance(rm_opts, dict):
                        prev_reactor_wrapper = rm_opts.get('model_function_wrapper', None)
                except Exception:
                    prev_reactor_wrapper = None

                def _reactor_unet_wrapper(apply_model_fn, args_dict):
                    inp_x = args_dict['input']
                    t_sig = args_dict['timestep']
                    c_dict = args_dict['c']
                    if callable(prev_reactor_wrapper):
                        pred = prev_reactor_wrapper(apply_model_fn, args_dict)
                    else:
                        pred = apply_model_fn(inp_x, t_sig, **c_dict)
                    try:
                        raw_t = float(t_sig.flatten()[0].detach().cpu().item()) if isinstance(t_sig, torch.Tensor) and t_sig.numel() > 0 else 0.0
                        sig_val = (raw_t / 1000.0) if raw_t > 1.5 else raw_t
                        is_5d_t1 = (pred.ndim == 5 and int(pred.shape[2]) == 1)
                        guided_4d = pred.squeeze(2).float() if is_5d_t1 else pred.float()
                        x_4d = inp_x.squeeze(2).float() if (isinstance(inp_x, torch.Tensor) and inp_x.ndim == 5 and int(inp_x.shape[2]) == 1) else (inp_x.float() if isinstance(inp_x, torch.Tensor) else guided_4d)
                        if guided_4d.ndim != 4 or x_4d.ndim != 4 or guided_4d.shape[-2:] != ref_low_cpu.shape[-2:]:
                            return pred
                        sig_safe = max(0.14, min(1.0, float(sig_val)))
                        x0_4d = x_4d - sig_safe * guided_4d
                        if sig_val >= s_floor:
                            phase = min(1.0, max(0.0, (sig_val - s_floor) / max(0.08, s_ceil - s_floor)))
                            taper = 0.5 * (1.0 - math.cos(math.pi * phase))
                            p_low = _gaussian_blur_2d(x0_4d, blur_r_struct)
                            if reactor_is_2d:
                                w_step = min(0.038, reactor_struct_w * 0.12) * taper
                                p_hi = x0_4d - p_low
                                r_hi = ref_hi_cpu.to(device=pred.device, dtype=torch.float32)
                                e_dev = edge_norm.to(device=pred.device, dtype=torch.float32)
                                delta_hi = torch.clamp(r_hi - p_hi, -0.95, 0.95) * torch.clamp(0.18 + 0.82 * e_dev, 0.18, 1.0)
                                guided_4d = guided_4d - (delta_hi * w_step) / sig_safe
                            else:
                                w_step = min(0.055, reactor_struct_w * 0.16) * taper * low_step_mult
                                r_low = ref_low_cpu.to(device=pred.device, dtype=torch.float32)
                                m_dev = spatial_mod_cpu.to(device=pred.device, dtype=torch.float32)
                                delta_low = torch.clamp(r_low - p_low, -1.35, 1.35)
                                guided_4d = guided_4d - (delta_low * (w_step * m_dev)) / sig_safe
                                if is_pose_line_focus:
                                    p_hi = x0_4d - p_low
                                    r_hi = ref_hi_cpu.to(device=pred.device, dtype=torch.float32)
                                    e_dev = edge_norm.to(device=pred.device, dtype=torch.float32)
                                    w_edge_pose = min(0.032, reactor_struct_w * 0.10) * taper
                                    delta_hi_pose = torch.clamp(r_hi - p_hi, -0.85, 0.85) * torch.clamp(0.20 + 0.80 * e_dev, 0.20, 1.0)
                                    guided_4d = guided_4d - (delta_hi_pose * w_edge_pose) / sig_safe
                        if mouth_mod_cpu is not None and sig_val >= 0.32:
                            m_mouth_dev = mouth_mod_cpu.to(device=pred.device, dtype=torch.float32)
                            r_exact = ref_f_cpu.to(device=pred.device, dtype=torch.float32)
                            w_mouth = min(0.075, max(0.025, reactor_struct_w * 0.22)) * min(1.0, max(0.25, sig_val / max(0.35, s_ceil)))
                            delta_mouth = torch.clamp(r_exact - x0_4d, -1.50, 1.50)
                            guided_4d = guided_4d - (delta_mouth * (w_mouth * m_mouth_dev)) / sig_safe
                        out_pred = guided_4d.unsqueeze(2) if is_5d_t1 else guided_4d
                        if out_pred.shape != pred.shape:
                            return pred
                        return out_pred.to(dtype=pred.dtype)
                    except Exception:
                        return pred

                if hasattr(run_model, 'set_model_unet_function_wrapper'):
                    run_model.set_model_unet_function_wrapper(_reactor_unet_wrapper)
            except Exception:
                _restore_model_options(model, orig_model_opts)
                run_model = model
        if bool(enable_nag) and float(nag_scale or 1.0) > 1.001:
            run_model = attach_nag_model_wrapper(
                run_model,
                negative,
                enable_nag=True,
                nag_scale=float(nag_scale),
                nag_tau=float(nag_tau),
                nag_alpha=float(nag_alpha),
                nag_sigma_floor=float(nag_sigma_floor),
                mutate_in_place=True,
            )

        def _thermal_krea2_cb(step, x0, x, total_steps):
            if callable(enforce_cinematrix_thermal_shield):
                enforce_cinematrix_thermal_shield(f'Krea2-Step-{step + 1}/{total_steps}', tier_profile=prof, step_idx=int(step), total_steps=int(total_steps))
            if callable(base_cb):
                return base_cb(step, x0, x, total_steps)

        disable_pbar = not comfy.utils.PROGRESS_BAR_ENABLED
        device = getattr(run_model, 'load_device', comfy.model_management.get_torch_device())
        if hasattr(torch.backends, 'cuda') and hasattr(torch.backends.cuda, 'matmul'):
            torch.backends.cuda.matmul.allow_fp16_accumulation = True
        samples = raw_sample_fn(run_model, noise, steps, cfg, sampler_name, scheduler, positive, negative, latent_image, denoise=1.0, disable_noise=disable_noise, force_full_denoise=False, noise_mask=noise_mask, sigmas=sigmas.to(device), callback=_thermal_krea2_cb, disable_pbar=disable_pbar, seed=seed)
    finally:
        if hasattr(torch.backends, 'cuda') and hasattr(torch.backends.cuda, 'matmul'):
            torch.backends.cuda.matmul.allow_fp16_accumulation = prev_fp16_acc
        _restore_model_options(model, orig_model_opts)
        _cleanup_ephemeral_loaded_patcher_04(run_model, model)
        base_cb = None
        run_model = None
    out = latent.copy()
    out.pop('co_star_t2i_boost_mask', None)
    out.pop('reactor_ref_latent', None)
    out.pop('reactor_struct_weight', None)
    out.pop('reactor_struct_mask', None)
    out.pop('reactor_mouth_mask', None)
    out.pop('reactor_2d_style', None)
    out['samples'] = samples
    if purge_after and bool(prof.get('aggressive_vram_purge', True)):
        if hasattr(comfy.model_management, 'soft_empty_cache'):
            comfy.model_management.soft_empty_cache()
        gc.collect()
    return out

def _gaussian_blur_2d(tensor_bchw: torch.Tensor, radius: float) -> torch.Tensor:
    if radius <= 0.05:
        return tensor_bchw.clone()
    import torch.nn.functional as F
    is_5d_t1 = (tensor_bchw.ndim == 5 and int(tensor_bchw.shape[2]) == 1)
    work_4d = tensor_bchw.squeeze(2) if is_5d_t1 else tensor_bchw
    if work_4d.ndim != 4:
        return tensor_bchw.clone()
    k_size = max(3, int(2 * int(2.5 * float(radius) + 0.5) + 1))
    sigma = max(0.1, float(radius))
    coords = torch.arange(k_size, dtype=work_4d.dtype, device=work_4d.device) - (k_size - 1) * 0.5
    k_1d = torch.exp(-coords ** 2 / (2.0 * sigma * sigma))
    k_1d = k_1d / k_1d.sum()
    c_ch = int(work_4d.shape[1])
    kh = k_1d.view(1, 1, 1, k_size).expand(c_ch, 1, 1, k_size).contiguous()
    kv = k_1d.view(1, 1, k_size, 1).expand(c_ch, 1, k_size, 1).contiguous()
    pad = k_size // 2
    blurred_h = F.conv2d(F.pad(work_4d, (pad, pad, 0, 0), mode='reflect'), kh, groups=c_ch)
    blurred_4d = F.conv2d(F.pad(blurred_h, (0, 0, pad, pad), mode='reflect'), kv, groups=c_ch)
    return blurred_4d.unsqueeze(2) if is_5d_t1 else blurred_4d

def _capsule_sdf_2d(grid_y: torch.Tensor, grid_x: torch.Tensor, y1: float, x1: float, y2: float, x2: float, radius: float) -> torch.Tensor:
    vy = float(y2 - y1)
    vx = float(x2 - x1)
    seg_len_sq = max(1e-06, vy * vy + vx * vx)
    t_proj = torch.clamp(((grid_y - float(y1)) * vy + (grid_x - float(x1)) * vx) / seg_len_sq, 0.0, 1.0)
    proj_y = float(y1) + t_proj * vy
    proj_x = float(x1) + t_proj * vx
    dist = torch.sqrt((grid_y - proj_y) ** 2 + (grid_x - proj_x) ** 2 + 1e-06)
    rad = max(2.0, float(radius))
    return torch.clamp(1.0 - torch.clamp((dist - rad * 0.65) / (rad * 0.75), 0.0, 1.0), 0.0, 1.0)

def _detect_skeletal_keypoints_rcnn(frame_3hw: torch.Tensor, conf_thresh: float=0.45):
    try:
        from .engine_ez_hot_reload import unlock_and_bind_portable_torch_hub
        unlock_and_bind_portable_torch_hub()
        import torchvision
        import torch.nn.functional as F
        (_, h_orig, w_orig) = frame_3hw.shape
        sub = frame_3hw[:, ::16, ::16].detach().float()
        kpt_sig = (int(h_orig), int(w_orig), round(float(sub.mean().item()), 5), round(float(sub.std().item()), 5), round(float(conf_thresh), 3))
        res_cache = _KEYPOINT_RCNN_CACHE.setdefault('results', {})
        if kpt_sig in res_cache:
            return res_cache[kpt_sig]
        scale = min(1.0, 384.0 / float(max(h_orig, w_orig, 1)))
        nh = max(64, int(round(h_orig * scale)))
        nw = max(64, int(round(w_orig * scale)))
        run_dev = torch.device('cuda') if torch.cuda.is_available() else frame_3hw.device
        small = F.interpolate(frame_3hw.unsqueeze(0).to(device=run_dev, dtype=torch.float32), size=(nh, nw), mode='bilinear', align_corners=False)[0]
        detector = _KEYPOINT_RCNN_CACHE.get('detector')
        if detector is None:
            weights_enum = getattr(torchvision.models.detection, 'KeypointRCNN_ResNet50_FPN_Weights', None)
            if weights_enum is not None:
                detector = torchvision.models.detection.keypointrcnn_resnet50_fpn(weights=weights_enum.DEFAULT)
            else:
                detector = torchvision.models.detection.keypointrcnn_resnet50_fpn(pretrained=True)
            detector.eval()
            _KEYPOINT_RCNN_CACHE['detector'] = detector
        detector = detector.to(device=run_dev, dtype=torch.float32).eval()
        with torch.no_grad():
            preds = detector([small])[0]
        detector.to('cpu')
        scores = preds.get('scores')
        kpts = preds.get('keypoints')
        if scores is None or kpts is None or scores.numel() == 0:
            res_cache[kpt_sig] = []
            return []
        keep = scores >= float(conf_thresh)
        if not bool(keep.any()):
            keep = scores >= 0.25
        valid_kpts = kpts[keep].detach().cpu().clone()
        valid_kpts[:, :, 0] = valid_kpts[:, :, 0] / scale
        valid_kpts[:, :, 1] = valid_kpts[:, :, 1] / scale
        out_kpts = [valid_kpts[i].tolist() for i in range(min(4, valid_kpts.shape[0]))]
        if len(res_cache) >= 32:
            res_cache.pop(next(iter(res_cache)), None)
        res_cache[kpt_sig] = out_kpts
        return out_kpts
    except Exception:
        return []

def _compute_neural_anatomy_zones(bchw: torch.Tensor, dock_cfg: dict=None):
    import torch.nn.functional as F
    cfg = dict(dock_cfg) if isinstance(dock_cfg, dict) else {}
    (b_sz, _, h, w) = bchw.shape
    dev = bchw.device
    sens = float(cfg.get('detection_sensitivity', 0.45))
    feather_r = max(1.0, float(cfg.get('mask_feather_radius', 10.0)))
    use_rcnn_flag = bool(cfg.get('use_keypoint_detector', True))
    sub_z = bchw[:, :, ::16, ::16].detach().float()
    zone_sig = ('v4_horiz_jaw_capsule', int(b_sz), int(h), int(w), round(float(sub_z.mean().item()), 5), round(float(sub_z.std().item()), 5), round(sens, 3), round(feather_r, 2), use_rcnn_flag)
    zone_cache = _KEYPOINT_RCNN_CACHE.setdefault('zone_masks', {})
    if zone_sig in zone_cache:
        return {zk: zv.to(device=dev) for (zk, zv) in zone_cache[zone_sig].items()}
    (r_ch, g_ch, b_ch) = (bchw[:, 0:1], bchw[:, 1:2], bchw[:, 2:3])
    y_luma = 0.299 * r_ch + 0.587 * g_ch + 0.114 * b_ch
    cr = (r_ch - y_luma) * 0.713 + 0.5
    cb = (b_ch - y_luma) * 0.564 + 0.5
    tol = max(0.08, 0.22 - 0.12 * sens)
    human_skin = torch.exp(-(((cr - 0.575) / tol) ** 2 + ((cb - 0.435) / tol) ** 2))
    crimson_orc_skin = torch.exp(-(((cr - 0.665) / (tol * 1.45)) ** 2 + ((cb - 0.425) / (tol * 1.45)) ** 2)) * torch.clamp((r_ch - g_ch) * 2.2 + 0.25, 0.0, 1.0)
    orc_olive_skin = torch.exp(-(((cr - 0.465) / (tol * 1.25)) ** 2 + ((cb - 0.445) / (tol * 1.25)) ** 2)) * torch.clamp((g_ch - b_ch) * 2.5 + 0.35, 0.0, 1.0)
    fantasy_cool_skin = torch.exp(-(((cr - 0.48) / (tol * 1.3)) ** 2 + ((cb - 0.56) / (tol * 1.3)) ** 2))
    skin_chroma = torch.maximum(torch.maximum(human_skin, crimson_orc_skin * 0.96), torch.maximum(orc_olive_skin * 0.9, fantasy_cool_skin * 0.85))
    luma_gate = torch.clamp(1.0 - torch.abs(y_luma - 0.48) * 1.65, 0.15, 1.0)
    base_skin = torch.clamp(skin_chroma * luma_gate, 0.0, 1.0)
    gx = F.pad(y_luma[:, :, :, 1:] - y_luma[:, :, :, :-1], (0, 1, 0, 0))
    gy = F.pad(y_luma[:, :, 1:, :] - y_luma[:, :, :-1, :], (0, 0, 0, 1))
    grad_mag = torch.clamp(torch.sqrt(gx * gx + gy * gy + 1e-06) * 4.5, 0.0, 1.0)
    specular_eye = torch.clamp((y_luma - 0.78) * 4.0, 0.0, 1.0) * grad_mag
    yy = torch.arange(h, dtype=torch.float32, device=dev).view(1, 1, h, 1).expand(1, 1, h, w)
    xx = torch.arange(w, dtype=torch.float32, device=dev).view(1, 1, 1, w).expand(1, 1, h, w)
    face_m = torch.zeros((1, 1, h, w), dtype=torch.float32, device=dev)
    mouth_m = torch.zeros((1, 1, h, w), dtype=torch.float32, device=dev)
    eyes_m = torch.zeros((1, 1, h, w), dtype=torch.float32, device=dev)
    hands_m = torch.zeros((1, 1, h, w), dtype=torch.float32, device=dev)
    torso_m = torch.zeros((1, 1, h, w), dtype=torch.float32, device=dev)
    pelvic_m = torch.zeros((1, 1, h, w), dtype=torch.float32, device=dev)
    feet_m = torch.zeros((1, 1, h, w), dtype=torch.float32, device=dev)
    use_rcnn = bool(cfg.get('use_keypoint_detector', True))
    kpt_people = _detect_skeletal_keypoints_rcnn(bchw[0], conf_thresh=sens) if use_rcnn and b_sz > 0 else []
    if kpt_people:
        for kp in kpt_people:
            (nose, l_eye, r_eye, l_ear, r_ear) = (kp[0], kp[1], kp[2], kp[3], kp[4])
            (l_sh, r_sh, l_el, r_el, l_wr, r_wr) = (kp[5], kp[6], kp[7], kp[8], kp[9], kp[10])
            (l_hp, r_hp, l_kn, r_kn, l_an, r_an) = (kp[11], kp[12], kp[13], kp[14], kp[15], kp[16])
            sh_span = max(24.0, math.hypot(l_sh[0] - r_sh[0], l_sh[1] - r_sh[1]))
            eye_span = max(12.0, math.hypot(l_eye[0] - r_eye[0], l_eye[1] - r_eye[1]))
            (sh_cx, sh_cy) = (0.5 * (l_sh[0] + r_sh[0]), 0.5 * (l_sh[1] + r_sh[1]))
            (hp_cx, hp_cy) = (0.5 * (l_hp[0] + r_hp[0]), 0.5 * (l_hp[1] + r_hp[1]))
            (eye_cx, eye_cy) = (0.5 * (l_eye[0] + r_eye[0]), 0.5 * (l_eye[1] + r_eye[1]))
            face_scale = max(eye_span, 0.36 * max(16.0, sh_cy - eye_cy), 0.18 * sh_span)
            nose_tip_y = max(float(nose[1]), eye_cy + 0.36 * face_scale)
            face_m = torch.maximum(face_m, _capsule_sdf_2d(yy, xx, eye_cy - face_scale * 0.45, nose[0], nose_tip_y + face_scale * 0.82, nose[0], face_scale * 1.15))
            mouth_mid_y = nose_tip_y + face_scale * 0.40
            below_nose_gate = torch.clamp((yy - (nose_tip_y + face_scale * 0.02)) / max(1.5, face_scale * 0.08), 0.0, 1.0)
            above_neck_gate = torch.clamp(((nose_tip_y + face_scale * 0.92) - yy) / max(1.5, face_scale * 0.12), 0.0, 1.0)
            jaw_cap = _capsule_sdf_2d(yy, xx, mouth_mid_y, nose[0] - face_scale * 0.36, mouth_mid_y, nose[0] + face_scale * 0.36, face_scale * 0.50) * below_nose_gate * above_neck_gate
            mouth_m = torch.maximum(mouth_m, jaw_cap)
            eyes_m = torch.maximum(eyes_m, _capsule_sdf_2d(yy, xx, l_eye[1], l_eye[0], r_eye[1], r_eye[0], eye_span * 0.38))
            for (el, wr) in ((l_el, l_wr), (r_el, r_wr)):
                hx = wr[0] + 0.35 * (wr[0] - el[0])
                hy = wr[1] + 0.35 * (wr[1] - el[1])
                hands_m = torch.maximum(hands_m, _capsule_sdf_2d(yy, xx, wr[1], wr[0], hy, hx, sh_span * 0.34))
            torso_top_y = max(sh_cy + 0.06 * sh_span, nose_tip_y + face_scale * 1.05)
            below_neck_gate = torch.clamp((yy - (sh_cy - 0.04 * sh_span)) / max(2.0, sh_span * 0.08), 0.0, 1.0)
            torso_cap = _capsule_sdf_2d(yy, xx, torso_top_y, sh_cx, hp_cy, hp_cx, sh_span * 0.64) * below_neck_gate
            torso_m = torch.maximum(torso_m, torso_cap)
            pel_y2 = hp_cy + 0.28 * (0.5 * (l_kn[1] + r_kn[1]) - hp_cy)
            pel_x2 = hp_cx + 0.28 * (0.5 * (l_kn[0] + r_kn[0]) - hp_cx)
            pelvic_m = torch.maximum(pelvic_m, _capsule_sdf_2d(yy, xx, hp_cy, hp_cx, pel_y2, pel_x2, sh_span * 0.52))
            for (kn, an) in ((l_kn, l_an), (r_kn, r_an)):
                fx = an[0] + 0.28 * (an[0] - kn[0])
                fy = an[1] + 0.28 * (an[1] - kn[1])
                feet_m = torch.maximum(feet_m, _capsule_sdf_2d(yy, xx, an[1], an[0], fy, fx, sh_span * 0.32))
    else:
        ny = yy / float(max(1, h))
        nx = xx / float(max(1, w))
        fg_skin = torch.clamp(base_skin * (0.65 + 0.35 * grad_mag), 0.0, 1.0)
        w_sum = torch.clamp(fg_skin.sum(dim=(-2, -1), keepdim=True), min=1e-05)
        cx_s = (fg_skin * nx).sum(dim=(-2, -1), keepdim=True) / w_sum
        cy_s = (fg_skin * ny).sum(dim=(-2, -1), keepdim=True) / w_sum
        std_x = torch.sqrt(torch.clamp(((nx - cx_s) ** 2 * fg_skin).sum(dim=(-2, -1), keepdim=True) / w_sum, min=0.004))
        std_y = torch.sqrt(torch.clamp(((ny - cy_s) ** 2 * fg_skin).sum(dim=(-2, -1), keepdim=True) / w_sum, min=0.006))
        upper_cut = torch.clamp(cy_s - 0.55 * std_y, 0.14, 0.45)
        upper_skin = fg_skin * torch.clamp((upper_cut - ny) / torch.clamp(0.35 * std_y, min=0.04), 0.0, 1.0)
        u_sum = upper_skin.sum(dim=(-2, -1), keepdim=True)
        has_upper = (u_sum > 1e-03).float()
        u_denom = torch.clamp(u_sum, min=1e-05)
        head_cx = has_upper * ((upper_skin * nx).sum(dim=(-2, -1), keepdim=True) / u_denom) + (1.0 - has_upper) * cx_s
        head_cy = has_upper * torch.clamp((upper_skin * ny).sum(dim=(-2, -1), keepdim=True) / u_denom, 0.06, 0.38) + (1.0 - has_upper) * torch.clamp(cy_s - 0.95 * std_y, 0.06, 0.38)
        face_ry = torch.clamp(0.45 * std_y, 0.065, 0.16)
        face_rx = torch.clamp(0.62 * std_x, 0.085, 0.20)
        head_gate_y = torch.clamp(((head_cy + 1.35 * face_ry) - ny) / torch.clamp(0.45 * face_ry, min=0.04), 0.0, 1.0)
        face_raw = torch.exp(-(((ny - head_cy) / face_ry) ** 2 + ((nx - head_cx) / face_rx) ** 2)) * head_gate_y
        mouth_cy_fb = torch.clamp(head_cy + 0.52 * face_ry, 0.09, 0.46)
        below_nose_fb = torch.clamp((ny - (head_cy + 0.20 * face_ry)) / 0.015, 0.0, 1.0)
        mouth_raw = torch.exp(-(((ny - mouth_cy_fb) / torch.clamp(0.34 * face_ry, min=0.022)) ** 2 + ((nx - head_cx) / torch.clamp(0.42 * face_rx, min=0.032)) ** 2)) * head_gate_y * below_nose_fb
        face_m = face_raw * torch.clamp(fg_skin * 1.45 + 0.25, 0.0, 1.0)
        mouth_m = mouth_raw * torch.clamp(fg_skin * 1.45 + 0.25, 0.0, 1.0)
        eyes_m = torch.clamp(face_m * (0.55 * grad_mag + 0.45 * specular_eye) * 2.2, 0.0, 1.0)
        torso_ry = torch.clamp(0.85 * std_y, 0.11, 0.26)
        torso_rx = torch.clamp(1.15 * std_x, 0.14, 0.34)
        torso_m = fg_skin * torch.exp(-(((ny - cy_s) / torso_ry) ** 2 + ((nx - cx_s) / torso_rx) ** 2)) * torch.clamp((ny - (head_cy + 0.85 * face_ry)) / 0.04, 0.0, 1.0)
        pelvic_cy = torch.clamp(cy_s + 0.95 * std_y, 0.15, 0.94)
        pelvic_m = fg_skin * torch.exp(-(((ny - pelvic_cy) / torch.clamp(0.68 * std_y, 0.08, 0.20)) ** 2 + ((nx - cx_s) / torch.clamp(0.95 * std_x, 0.12, 0.28)) ** 2))
        hands_m = fg_skin * torch.clamp(grad_mag * 1.35, 0.2, 1.0) * (1.0 - 0.65 * face_m)
        feet_cy = torch.clamp(cy_s + 1.75 * std_y, 0.25, 0.97)
        feet_m = fg_skin * torch.exp(-((ny - feet_cy) / torch.clamp(0.50 * std_y, 0.06, 0.15)) ** 2)
    body_gate = torch.clamp(base_skin * 0.85 + grad_mag * 0.25, 0.22, 1.0)
    face_gate = torch.clamp(base_skin * 0.90 + grad_mag * 0.35 + 0.30, 0.45, 1.0)
    pelvic_m = _gaussian_blur_2d((pelvic_m * body_gate).expand(b_sz, 1, h, w), feather_r * 0.8)
    pelvic_excl = torch.clamp(1.0 - pelvic_m * 1.5, 0.0, 1.0)
    face_m = _gaussian_blur_2d((face_m * face_gate).expand(b_sz, 1, h, w) * pelvic_excl, feather_r * 0.50)
    face_peak = torch.clamp(face_m.amax(dim=(-2, -1), keepdim=True), min=0.18)
    face_m = torch.clamp((face_m / face_peak) * pelvic_excl, 0.0, 1.0)
    eyes_m = _gaussian_blur_2d(torch.clamp(eyes_m.expand(b_sz, 1, h, w) + specular_eye * face_m, 0.0, 1.0) * pelvic_excl, max(1.5, feather_r * 0.25))
    mouth_m = _gaussian_blur_2d((mouth_m * face_gate).expand(b_sz, 1, h, w) * pelvic_excl * torch.clamp(1.0 - eyes_m * 2.5, 0.0, 1.0), max(1.2, feather_r * 0.22))
    mouth_peak = torch.clamp(mouth_m.amax(dim=(-2, -1), keepdim=True), min=0.15)
    mouth_m = torch.clamp((mouth_m / mouth_peak) * pelvic_excl * torch.clamp(1.0 - eyes_m * 2.5, 0.0, 1.0), 0.0, 1.0)
    head_excl = torch.clamp(1.0 - torch.maximum(face_m * 0.95, mouth_m * 1.25), 0.0, 1.0)
    torso_m = _gaussian_blur_2d((torso_m * body_gate).expand(b_sz, 1, h, w) * head_excl, feather_r)
    hands_m = _gaussian_blur_2d((hands_m * body_gate).expand(b_sz, 1, h, w), feather_r * 0.65)
    feet_m = _gaussian_blur_2d((feet_m * body_gate).expand(b_sz, 1, h, w), feather_r * 0.65)
    contour_shield = torch.clamp(grad_mag * (0.65 * hands_m + 0.75 * pelvic_m + 0.6 * feet_m + 0.85 * eyes_m), 0.0, 1.0)
    out_zones = {'base_skin': base_skin, 'face': face_m, 'mouth': mouth_m, 'eyes': eyes_m, 'hands': hands_m, 'torso': torso_m, 'pelvic': pelvic_m, 'feet': feet_m, 'contour_shield': contour_shield}
    if len(zone_cache) >= 16:
        zone_cache.pop(next(iter(zone_cache)), None)
    zone_cache[zone_sig] = {zk: zv.detach().cpu() for (zk, zv) in out_zones.items()}
    return out_zones


def _weighted_zone_bbox_norm(mask_11hw: torch.Tensor, fallback_box: tuple) -> tuple:
    if not isinstance(mask_11hw, torch.Tensor) or mask_11hw.numel() < 16:
        return fallback_box
    m2d = mask_11hw[0, 0].detach().cpu().float()
    (mh, mw) = (int(m2d.shape[0]), int(m2d.shape[1]))
    peak = float(m2d.max().item())
    if peak <= 0.04:
        return fallback_box
    active = torch.nonzero(m2d >= max(0.04, peak * 0.28), as_tuple=False)
    if active.numel() < 4:
        return fallback_box
    y1 = max(0.0, float(active[:, 0].min().item()) / float(max(1, mh)) - 0.05)
    y2 = min(1.0, float(active[:, 0].max().item()) / float(max(1, mh)) + 0.05)
    x1 = max(0.0, float(active[:, 1].min().item()) / float(max(1, mw)) - 0.06)
    x2 = min(1.0, float(active[:, 1].max().item()) / float(max(1, mw)) + 0.06)
    if (y2 - y1) < 0.12 or (x2 - x1) < 0.12:
        return fallback_box
    return (y1, x1, y2, x2)


def _crop_and_upscale_bhwc(img_1hwc: torch.Tensor, box_norm: tuple, out_h: int, out_w: int) -> torch.Tensor:
    (_, ih, iw, _) = img_1hwc.shape
    (ny1, nx1, ny2, nx2) = box_norm
    y1 = max(0, min(ih - 8, int(round(ny1 * ih))))
    y2 = max(y1 + 8, min(ih, int(round(ny2 * ih))))
    x1 = max(0, min(iw - 8, int(round(nx1 * iw))))
    x2 = max(x1 + 8, min(iw, int(round(nx2 * iw))))
    sub_nchw = img_1hwc[:, y1:y2, x1:x2, :3].movedim(-1, 1)
    return comfy.utils.common_upscale(sub_nchw, int(out_w), int(out_h), 'lanczos', 'center').movedim(1, -1).detach().cpu()


def _compute_masked_rgb_stats(bchw_cpu: torch.Tensor, mask_11hw: torch.Tensor) -> tuple:
    w_m = torch.clamp(mask_11hw.detach().cpu().float(), 0.0, 1.0)
    w_sum = torch.clamp(w_m.sum(), min=1e-04)
    if float(w_m.max().item()) <= 0.03:
        return (bchw_cpu.mean(dim=(2, 3), keepdim=True), torch.clamp(bchw_cpu.std(dim=(2, 3), keepdim=True), min=1e-04))
    mean_c = (bchw_cpu * w_m).sum(dim=(2, 3), keepdim=True) / w_sum
    var_c = ((bchw_cpu - mean_c) ** 2 * w_m).sum(dim=(2, 3), keepdim=True) / w_sum
    return (mean_c, torch.sqrt(torch.clamp(var_c, min=1e-06)))


def _compute_masked_hf_and_specular_stats(bchw_cpu: torch.Tensor, mask_11hw: torch.Tensor) -> dict:
    try:
        w_m = torch.clamp(mask_11hw.detach().cpu().float(), 0.0, 1.0)
        if w_m.shape[2:] != bchw_cpu.shape[2:]:
            import torch.nn.functional as F
            w_m = F.interpolate(w_m, size=bchw_cpu.shape[2:], mode='bilinear', align_corners=False)
        w_sum = torch.clamp(w_m.sum(), min=1e-04)
        fine_low = _gaussian_blur_2d(bchw_cpu, 0.65)
        mid_low = _gaussian_blur_2d(bchw_cpu, 1.35)
        fine_hf = (bchw_cpu - fine_low).abs()
        mid_hf = (fine_low - mid_low).abs()
        luma = 0.299 * bchw_cpu[:, 0:1] + 0.587 * bchw_cpu[:, 1:2] + 0.114 * bchw_cpu[:, 2:3]
        if float(w_m.max().item()) <= 0.03:
            fine_std = float(fine_hf.mean().item())
            mid_std = float(mid_hf.mean().item())
            spec_p95 = float(torch.quantile(luma.flatten(), 0.95).item()) if luma.numel() > 0 else 0.75
        else:
            fine_std = float(((fine_hf * w_m).sum() / (w_sum * float(bchw_cpu.shape[1]))).item())
            mid_std = float(((mid_hf * w_m).sum() / (w_sum * float(bchw_cpu.shape[1]))).item())
            active_luma = luma[w_m > 0.15]
            spec_p95 = float(torch.quantile(active_luma, 0.95).item()) if active_luma.numel() >= 16 else float(luma.max().item())
        return {
            'fine_hf_energy': max(1e-04, fine_std),
            'mid_hf_energy': max(1e-04, mid_std),
            'specular_p95': max(0.10, min(1.0, spec_p95)),
        }
    except Exception:
        return {'fine_hf_energy': 0.018, 'mid_hf_energy': 0.014, 'specular_p95': 0.78}


def compute_downscaled_latent_anatomy_zones(img_bhwc: torch.Tensor, latent_h: int, latent_w: int, dock_cfg: dict=None) -> dict:
    if not isinstance(img_bhwc, torch.Tensor) or img_bhwc.ndim != 4 or float(img_bhwc.abs().max().item()) <= 1e-04:
        return {}
    try:
        import torch.nn.functional as F
        cfg = dict(dock_cfg) if isinstance(dock_cfg, dict) else {}
        w_face = max(0.0, min(2.0, float(cfg.get('lock_face_and_eyes', 1.0) or 1.0) / 1.0))
        w_hands = max(0.0, min(2.0, float(cfg.get('lock_hands_and_fingers', 1.25) or 1.25) / 1.25))
        w_torso = max(0.0, min(2.0, float(cfg.get('lock_torso_and_breasts', 1.10) or 1.10) / 1.10))
        w_pelvic = max(0.0, min(2.0, float(cfg.get('lock_intimate_pelvic_anatomy', 1.35) or 1.35) / 1.35))
        w_feet = max(0.0, min(2.0, float(cfg.get('lock_feet_and_toes', 1.15) or 1.15) / 1.15))
        w_shield = max(0.0, min(2.0, float(cfg.get('eye_and_contour_sharpness_shield', 0.90) or 0.90) / 0.90))
        lh = max(1, int(latent_h))
        lw = max(1, int(latent_w))
        src_1hwc = img_bhwc[:1, :, :, :3].detach().cpu().float()
        (_, orig_h, orig_w, _) = src_1hwc.shape
        bchw = src_1hwc.permute(0, 3, 1, 2).contiguous()
        small_h = min(512, max(64, lh * 8))
        small_w = min(512, max(64, lw * 8))
        small_bchw = F.interpolate(bchw, size=(small_h, small_w), mode='bilinear', align_corners=False)
        zones = _compute_neural_anatomy_zones(small_bchw, dock_cfg=dock_cfg)
        m_mouth = F.interpolate(zones['mouth'], size=(lh, lw), mode='bilinear', align_corners=False).detach().cpu()
        m_face = F.interpolate(zones['face'], size=(lh, lw), mode='bilinear', align_corners=False).detach().cpu()
        m_eyes = F.interpolate(zones['eyes'], size=(lh, lw), mode='bilinear', align_corners=False).detach().cpu()
        m_torso = F.interpolate(zones['torso'], size=(lh, lw), mode='bilinear', align_corners=False).detach().cpu()
        m_pelvic = F.interpolate(zones['pelvic'], size=(lh, lw), mode='bilinear', align_corners=False).detach().cpu()
        m_hands = F.interpolate(zones['hands'], size=(lh, lw), mode='bilinear', align_corners=False).detach().cpu()
        m_feet = F.interpolate(zones['feet'], size=(lh, lw), mode='bilinear', align_corners=False).detach().cpu()
        (r_s, g_s, b_s) = (small_bchw[:, 0:1], small_bchw[:, 1:2], small_bchw[:, 2:3])
        y_s = 0.299 * r_s + 0.587 * g_s + 0.114 * b_s
        gx_s = F.pad(y_s[:, :, :, 1:] - y_s[:, :, :, :-1], (0, 1, 0, 0))
        gy_s = F.pad(y_s[:, :, 1:, :] - y_s[:, :, :-1, :], (0, 0, 0, 1))
        grad_s = torch.clamp(torch.sqrt(gx_s * gx_s + gy_s * gy_s + 1e-06) * 5.0, 0.0, 1.0)
        red_dom_s = torch.clamp((r_s - g_s) * 2.8, 0.0, 1.0) * torch.clamp((r_s - b_s) * 2.4, 0.0, 1.0)
        non_core_s = torch.clamp(1.0 - (zones['base_skin'] * 0.92 + zones['face'] * 0.95 + zones['torso'] * 0.85 + zones['pelvic'] * 0.85 + zones['hands'] * 0.85), 0.0, 1.0)
        blood_edge_px = torch.clamp(red_dom_s * (0.45 + 0.55 * grad_s) * non_core_s, 0.0, 1.0)
        m_prop_blood = F.interpolate(_gaussian_blur_2d(blood_edge_px, 1.5), size=(lh, lw), mode='bilinear', align_corners=False).detach().cpu()
        weighted_face = torch.clamp((m_face * 0.85 + m_eyes * 0.35 * w_shield) * w_face, 0.0, 1.0)
        weighted_torso = torch.clamp(m_torso * w_torso, 0.0, 1.0)
        weighted_pelvic = torch.clamp(m_pelvic * w_pelvic, 0.0, 1.0)
        weighted_hands = torch.clamp(m_hands * w_hands, 0.0, 1.0)
        weighted_feet = torch.clamp(m_feet * w_feet, 0.0, 1.0)
        raw_anat_core = torch.clamp(
            torch.maximum(
                torch.maximum(weighted_pelvic, weighted_torso),
                torch.maximum(weighted_hands, torch.maximum(weighted_feet, weighted_face)),
            ),
            0.0,
            1.0,
        )
        anat_core = torch.clamp(raw_anat_core * (1.0 - 0.75 * m_prop_blood), 0.0, 1.0)
        head_box = _weighted_zone_bbox_norm(zones['face'], (0.02, 0.22, 0.42, 0.78))
        torso_box = _weighted_zone_bbox_norm(zones['torso'], (0.24, 0.18, 0.68, 0.82))
        pelvic_box = _weighted_zone_bbox_norm(zones['pelvic'], (0.52, 0.18, 0.96, 0.82))
        head_span_y = max(0.08, head_box[2] - head_box[0])
        torso_span_y = max(0.10, torso_box[2] - torso_box[0])
        torso_span_x = max(0.10, torso_box[3] - torso_box[1])
        pelvic_span_x = max(0.10, pelvic_box[3] - pelvic_box[1])
        skeletal_rig = {
            'head_box_norm': head_box,
            'torso_box_norm': torso_box,
            'pelvic_box_norm': pelvic_box,
            'head_center_ny_nx': (0.5 * (head_box[0] + head_box[2]), 0.5 * (head_box[1] + head_box[3])),
            'spine_to_head_ratio': float(torso_span_y / head_span_y),
            'shoulder_to_hip_ratio': float(torso_span_x / pelvic_span_x),
        }
        (f_mean, f_std) = _compute_masked_rgb_stats(small_bchw.detach().cpu(), zones['face'])
        (t_mean, t_std) = _compute_masked_rgb_stats(small_bchw.detach().cpu(), zones['torso'])
        (p_mean, p_std) = _compute_masked_rgb_stats(small_bchw.detach().cpu(), zones['pelvic'])
        core_full = torch.clamp(torch.maximum(zones['face'], torch.maximum(zones['torso'], zones['pelvic'])), 0.0, 1.0)
        (c_mean, c_std) = _compute_masked_rgb_stats(small_bchw.detach().cpu(), core_full)
        zone_rgb_stats = {
            'face': (f_mean, f_std),
            'torso': (t_mean, t_std),
            'pelvic': (p_mean, p_std),
            'core': (c_mean, c_std),
        }
        zone_hf_stats = {
            'face': _compute_masked_hf_and_specular_stats(bchw, zones['face']),
            'torso': _compute_masked_hf_and_specular_stats(bchw, zones['torso']),
            'pelvic': _compute_masked_hf_and_specular_stats(bchw, zones['pelvic']),
            'core': _compute_masked_hf_and_specular_stats(bchw, core_full),
        }
        face_crop = _crop_and_upscale_bhwc(src_1hwc, head_box, orig_h, orig_w)
        torso_crop = _crop_and_upscale_bhwc(src_1hwc, torso_box, orig_h, orig_w)
        pelvic_crop = _crop_and_upscale_bhwc(src_1hwc, pelvic_box, orig_h, orig_w)
        half_w = max(32, orig_w // 2)
        rem_w = max(32, orig_w - half_w)
        half_h = max(32, orig_h // 2)
        rem_h = max(32, orig_h - half_h)
        upper_body_box = (max(0.0, head_box[0] - 0.02), min(head_box[1], torso_box[1]), min(1.0, torso_box[2] + 0.04), max(head_box[3], torso_box[3]))
        left_panel = _crop_and_upscale_bhwc(src_1hwc, upper_body_box, orig_h, half_w)
        top_right = _crop_and_upscale_bhwc(src_1hwc, head_box, half_h, rem_w)
        bot_right = _crop_and_upscale_bhwc(src_1hwc, (torso_box[0], min(torso_box[1], pelvic_box[1]), pelvic_box[2], max(torso_box[3], pelvic_box[3])), rem_h, rem_w)
        right_panel = torch.cat([top_right, bot_right], dim=1)
        char_sheet = torch.cat([left_panel, right_panel], dim=2)
        return {
            'mouth': torch.clamp(m_mouth, 0.0, 1.0),
            'face': torch.clamp(m_face, 0.0, 1.0),
            'eyes': torch.clamp(m_eyes, 0.0, 1.0),
            'torso': torch.clamp(m_torso, 0.0, 1.0),
            'pelvic': torch.clamp(m_pelvic, 0.0, 1.0),
            'hands': torch.clamp(m_hands, 0.0, 1.0),
            'feet': torch.clamp(m_feet, 0.0, 1.0),
            'anat_core': anat_core,
            'prop_blood': torch.clamp(m_prop_blood, 0.0, 1.0),
            'dock_cfg': cfg,
            'skeletal_rig': skeletal_rig,
            'zone_rgb_stats': zone_rgb_stats,
            'zone_hf_stats': zone_hf_stats,
            'face_crop_bhwc': face_crop,
            'torso_crop_bhwc': torso_crop,
            'pelvic_crop_bhwc': pelvic_crop,
            'character_sheet_bhwc': char_sheet,
        }
    except Exception:
        return {}

def _render_anatomy_preview_bhwc(bchw: torch.Tensor, zones: dict) -> torch.Tensor:
    dim_bg = bchw * 0.32
    r = dim_bg[:, 0:1] + 0.05 * zones['face'] + 0.1 * zones['hands'] + 0.92 * zones['torso'] + 0.96 * zones['pelvic'] + 0.66 * zones['feet'] + 0.95 * zones['eyes']
    g = dim_bg[:, 1:2] + 0.94 * zones['face'] + 0.82 * zones['hands'] + 0.28 * zones['torso'] + 0.62 * zones['pelvic'] + 0.33 * zones['feet'] + 0.98 * zones['eyes']
    b = dim_bg[:, 2:3] + 0.98 * zones['face'] + 0.5 * zones['hands'] + 0.6 * zones['torso'] + 0.08 * zones['pelvic'] + 0.96 * zones['feet'] + 0.98 * zones['eyes']
    overlay = torch.cat([r, g, b], dim=1)
    return torch.clamp(overlay.permute(0, 2, 3, 1).contiguous().detach().cpu(), 0.0, 1.0)

def _stabilize_latent_anatomy_outliers(latent_dict: dict, dock_cfg: dict=None, anatomy_mask_lat: torch.Tensor=None, ref_lat_zones: dict=None) -> dict:
    if not isinstance(latent_dict, dict) or 'samples' not in latent_dict:
        return latent_dict
    s = latent_dict['samples']
    if not isinstance(s, torch.Tensor):
        return latent_dict
    is_5d_s = (s.ndim == 5 and int(s.shape[2]) == 1)
    s_4d = s.squeeze(2) if is_5d_s else s
    if s_4d.ndim != 4:
        return latent_dict
    cfg = dict(dock_cfg) if isinstance(dock_cfg, dict) else {}
    clean_s = torch.nan_to_num(s_4d.float(), nan=0.0, posinf=16.0, neginf=-16.0)
    raw_sup = float(cfg.get('latent_outlier_suppression', 0.32) or 0.32)
    w_face = max(0.0, min(2.0, float(cfg.get('lock_face_and_eyes', 1.0) or 1.0)))
    w_hands = max(0.0, min(2.0, float(cfg.get('lock_hands_and_fingers', 1.25) or 1.25)))
    w_torso = max(0.0, min(2.0, float(cfg.get('lock_torso_and_breasts', 1.10) or 1.10)))
    w_pelvic = max(0.0, min(2.0, float(cfg.get('lock_intimate_pelvic_anatomy', 1.35) or 1.35)))
    w_feet = max(0.0, min(2.0, float(cfg.get('lock_feet_and_toes', 1.15) or 1.15)))
    eff_sup = max(0.0, min(1.0, raw_sup if raw_sup > 0.01 else 0.24 * min(1.5, w_hands)))
    if eff_sup > 0.01 and clean_s.numel() > 16:
        sigma_cap = 6.8
        mean_c = clean_s.mean(dim=(-2, -1), keepdim=True)
        std_c = torch.clamp(clean_s.std(dim=(-2, -1), keepdim=True), min=1e-04)
        z = (clean_s - mean_c) / std_c
        excess = torch.clamp(torch.abs(z) - sigma_cap, min=0.0)
        damped_z = torch.sign(z) * (torch.minimum(torch.abs(z), torch.full_like(z, sigma_cap)) + torch.tanh(excess / 2.0) * 2.0)
        damped_s = mean_c + damped_z * std_c
        if isinstance(ref_lat_zones, dict) and isinstance(ref_lat_zones.get('face'), torch.Tensor) and ref_lat_zones['face'].shape[-2:] == clean_s.shape[-2:]:
            dev_s, dt_s = clean_s.device, clean_s.dtype
            zf_raw = ref_lat_zones['face'].to(device=dev_s, dtype=dt_s) * (w_face / 1.0)
            zm = ref_lat_zones.get('mouth', torch.zeros_like(zf_raw)).to(device=dev_s, dtype=dt_s)
            ze = ref_lat_zones.get('eyes', torch.zeros_like(zf_raw)).to(device=dev_s, dtype=dt_s)
            zf = zf_raw * torch.clamp(1.0 - zm * 0.95 - ze * 0.90, 0.0, 1.0)
            zh = ref_lat_zones.get('hands', torch.zeros_like(zf)).to(device=dev_s, dtype=dt_s) * (w_hands / 1.25)
            zt = ref_lat_zones.get('torso', torch.zeros_like(zf)).to(device=dev_s, dtype=dt_s) * (w_torso / 1.10)
            zp = ref_lat_zones.get('pelvic', torch.zeros_like(zf)).to(device=dev_s, dtype=dt_s) * (w_pelvic / 1.35)
            zft = ref_lat_zones.get('feet', torch.zeros_like(zf)).to(device=dev_s, dtype=dt_s) * (w_feet / 1.15)
            m_lat = torch.clamp(torch.maximum(torch.maximum(zp, zt), torch.maximum(zh, torch.maximum(zft, zf))), 0.0, 1.35)
            clean_s = torch.lerp(clean_s, damped_s, torch.clamp(m_lat * (eff_sup * 0.24), 0.0, 0.55))
        elif isinstance(anatomy_mask_lat, torch.Tensor) and anatomy_mask_lat.shape[-2:] == clean_s.shape[-2:]:
            m_lat = torch.clamp(anatomy_mask_lat.to(device=clean_s.device, dtype=clean_s.dtype), 0.0, 1.0)
            clean_s = torch.lerp(clean_s, damped_s, m_lat * (eff_sup * 0.22))
        else:
            clean_s = torch.lerp(clean_s, damped_s, eff_sup * 0.10)
    out = latent_dict.copy()
    out_s = clean_s.unsqueeze(2) if is_5d_s else clean_s
    out['samples'] = out_s.to(dtype=s.dtype)
    return out


def _anchor_original_style_latent(sampled_dict: dict, ref_latent: torch.Tensor, anchor_strength: float=0.72, face_mask_lat: torch.Tensor=None, torso_mask_lat: torch.Tensor=None, mouth_mask_lat: torch.Tensor=None, prop_blood_mask_lat: torch.Tensor=None, anat_core_mask_lat: torch.Tensor=None, co_star_t2i_mask_lat: torch.Tensor=None, dock_cfg: dict=None, ref_lat_zones: dict=None) -> dict:
    if not isinstance(sampled_dict, dict) or 'samples' not in sampled_dict or not isinstance(ref_latent, torch.Tensor):
        return sampled_dict
    s = sampled_dict['samples']
    if not isinstance(s, torch.Tensor):
        return sampled_dict
    is_5d_s = (s.ndim == 5 and int(s.shape[2]) == 1)
    s_4d = s.squeeze(2) if is_5d_s else s
    r_4d = ref_latent.squeeze(2) if (ref_latent.ndim == 5 and int(ref_latent.shape[2]) == 1) else ref_latent
    if s_4d.ndim != 4 or r_4d.ndim != 4 or s_4d.shape != r_4d.shape:
        return sampled_dict
    w_anc = max(0.0, min(0.95, float(anchor_strength)))
    if w_anc <= 0.005:
        return sampled_dict
    cfg = dict(dock_cfg) if isinstance(dock_cfg, dict) else (dict(ref_lat_zones.get('dock_cfg', {})) if isinstance(ref_lat_zones, dict) and isinstance(ref_lat_zones.get('dock_cfg'), dict) else {})
    w_face = max(0.0, min(2.0, float(cfg.get('lock_face_and_eyes', 1.0) or 1.0) / 1.0))
    w_hands = max(0.0, min(2.0, float(cfg.get('lock_hands_and_fingers', 1.25) or 1.25) / 1.25))
    w_torso = max(0.0, min(2.0, float(cfg.get('lock_torso_and_breasts', 1.10) or 1.10) / 1.10))
    w_pelvic = max(0.0, min(2.0, float(cfg.get('lock_intimate_pelvic_anatomy', 1.35) or 1.35) / 1.35))
    w_feet = max(0.0, min(2.0, float(cfg.get('lock_feet_and_toes', 1.15) or 1.15) / 1.15))
    s_f = s_4d.detach().cpu().float()
    r_f = r_4d.detach().cpu().float()
    spatial_gate = torch.ones((1, 1, int(s_f.shape[-2]), int(s_f.shape[-1])), dtype=torch.float32)
    if isinstance(co_star_t2i_mask_lat, torch.Tensor) and co_star_t2i_mask_lat.shape[-2:] == s_f.shape[-2:]:
        spatial_gate = torch.clamp(1.0 - co_star_t2i_mask_lat.detach().cpu().float(), 0.0, 1.0)
    s_low = _gaussian_blur_2d(s_f, 1.85)
    r_low = _gaussian_blur_2d(r_f, 1.85)
    s_high = s_f - s_low
    base_struct_w = min(0.42, w_anc * 0.68) * spatial_gate
    if isinstance(ref_lat_zones, dict):
        for (z_key, z_mult) in (('torso', w_torso), ('pelvic', w_pelvic), ('hands', w_hands), ('feet', w_feet)):
            z_t = ref_lat_zones.get(z_key)
            if isinstance(z_t, torch.Tensor) and z_t.shape[-2:] == s_f.shape[-2:]:
                zm = torch.clamp(z_t.detach().cpu().float() * z_mult, 0.0, 1.35) * spatial_gate
                base_struct_w = torch.maximum(base_struct_w, zm * min(0.58, w_anc * 0.92))
    elif isinstance(anat_core_mask_lat, torch.Tensor) and anat_core_mask_lat.shape[-2:] == s_f.shape[-2:]:
        ac_m = torch.clamp(anat_core_mask_lat.detach().cpu().float(), 0.0, 1.0) * spatial_gate
        base_struct_w = torch.maximum(base_struct_w, ac_m * min(0.56, w_anc * 0.92))
    merged = torch.lerp(s_low, r_low, torch.clamp(base_struct_w, 0.0, 0.65)) + s_high
    if isinstance(face_mask_lat, torch.Tensor) and face_mask_lat.shape[-2:] == s_f.shape[-2:] and w_face > 0.02:
        fm = torch.clamp(face_mask_lat.detach().cpu().float() * w_face, 0.0, 1.25) * spatial_gate
        if isinstance(torso_mask_lat, torch.Tensor) and torso_mask_lat.shape[-2:] == s_f.shape[-2:]:
            fm = fm * torch.clamp(1.0 - torso_mask_lat.detach().cpu().float() * 1.4, 0.0, 1.0)
        lh = max(1, int(s_f.shape[-2]))
        ly = torch.linspace(0.0, 1.0, steps=lh, dtype=torch.float32).view(1, 1, lh, 1)
        fm = fm * torch.clamp((0.36 - ly) / 0.08, 0.0, 1.0)
        face_w = min(0.52, w_anc * 0.95 * w_face)
        face_target = torch.lerp(s_low, r_low, face_w) + s_high
        merged = torch.lerp(merged, face_target, torch.clamp(fm, 0.0, 1.0))
    if isinstance(mouth_mask_lat, torch.Tensor) and mouth_mask_lat.shape[-2:] == s_f.shape[-2:]:
        mm = torch.clamp(mouth_mask_lat.detach().cpu().float(), 0.0, 1.0) * spatial_gate
        m_peak = torch.clamp(mm.amax(dim=(-2, -1), keepdim=True), min=0.12)
        mm_norm = torch.clamp(mm / m_peak, 0.0, 1.0)
        r_hi_m = (r_f - r_low).abs().mean(dim=1, keepdim=True) * mm_norm
        r_hi_pk = torch.clamp(r_hi_m.amax(dim=(-2, -1), keepdim=True), min=1e-04)
        mm_tusk = mm_norm * torch.clamp((r_hi_m / r_hi_pk) * 1.80, 0.04, 1.0)
        mouth_w = min(0.48, w_anc * 0.85)
        merged = torch.lerp(merged, r_f, mm_tusk * mouth_w)
    if isinstance(prop_blood_mask_lat, torch.Tensor) and prop_blood_mask_lat.shape[-2:] == s_f.shape[-2:]:
        pm = torch.clamp(prop_blood_mask_lat.detach().cpu().float(), 0.0, 1.0) * spatial_gate
        prop_w = min(0.56, w_anc * 1.15)
        prop_target = torch.lerp(s_low, r_low, prop_w) + s_high
        merged = torch.lerp(merged, prop_target, pm)
    out = sampled_dict.copy()
    out_m = merged.unsqueeze(2) if is_5d_s else merged
    out['samples'] = out_m.to(device=s.device, dtype=s.dtype)
    return out


def _anchor_orc_tusk_mouth_latent(sampled_dict: dict, ref_latent: torch.Tensor, mouth_mask_lat: torch.Tensor=None, style_low: str='realism', stage_weight: float=0.58, co_star_t2i_mask_lat: torch.Tensor=None) -> dict:
    if not isinstance(sampled_dict, dict) or 'samples' not in sampled_dict or not isinstance(ref_latent, torch.Tensor) or not isinstance(mouth_mask_lat, torch.Tensor):
        return sampled_dict
    s = sampled_dict['samples']
    if not isinstance(s, torch.Tensor):
        return sampled_dict
    is_5d_s = (s.ndim == 5 and int(s.shape[2]) == 1)
    s_4d = s.squeeze(2) if is_5d_s else s
    r_4d = ref_latent.squeeze(2) if (ref_latent.ndim == 5 and int(ref_latent.shape[2]) == 1) else ref_latent
    if s_4d.ndim != 4 or r_4d.ndim != 4 or s_4d.shape != r_4d.shape or mouth_mask_lat.shape[-2:] != s_4d.shape[-2:]:
        return sampled_dict
    w_stage = max(0.0, min(0.92, float(stage_weight)))
    if w_stage <= 0.01:
        return sampled_dict
    s_f = s_4d.detach().cpu().float()
    r_f = r_4d.detach().cpu().float()
    mm_raw = torch.clamp(mouth_mask_lat.detach().cpu().float(), 0.0, 1.0)
    if isinstance(co_star_t2i_mask_lat, torch.Tensor) and co_star_t2i_mask_lat.shape[-2:] == s_f.shape[-2:]:
        mm_raw = mm_raw * torch.clamp(1.0 - co_star_t2i_mask_lat.detach().cpu().float(), 0.0, 1.0)
    m_peak = float(mm_raw.max().item())
    if m_peak <= 0.03:
        return sampled_dict
    mm = torch.clamp(mm_raw / max(0.12, m_peak), 0.0, 1.0)
    s_low_t = _gaussian_blur_2d(s_f, 1.05)
    r_low_t = _gaussian_blur_2d(r_f, 1.05)
    s_high_t = s_f - s_low_t
    r_high_t = r_f - r_low_t
    ridge_mag = r_high_t.abs().mean(dim=1, keepdim=True) * mm
    ridge_peak = torch.clamp(ridge_mag.amax(dim=(-2, -1), keepdim=True), min=1e-04)
    ridge_sal = torch.clamp(ridge_mag / ridge_peak, 0.0, 1.0)
    tusk_mask = mm * torch.clamp(0.32 + ridge_sal * 1.45, 0.32, 1.0)
    low_blend_w = torch.clamp(tusk_mask * (w_stage * 0.72), 0.0, 0.78)
    high_blend_w = torch.clamp(tusk_mask * (w_stage * 0.88), 0.0, 0.90)
    guided_low = torch.lerp(s_low_t, r_low_t, low_blend_w)
    guided_high = torch.lerp(s_high_t, r_high_t, high_blend_w)
    merged = guided_low + guided_high
    out = sampled_dict.copy()
    out_m = merged.unsqueeze(2) if is_5d_s else merged
    out['samples'] = out_m.to(device=s.device, dtype=s.dtype)
    return out


def _apply_2d_cel_and_ink_stylization_bchw(bchw: torch.Tensor, style_low: str='anime', strength: float=0.86, zones: dict=None) -> torch.Tensor:
    import torch.nn.functional as F
    b_p1 = _gaussian_blur_2d(bchw, 1.55)
    diff_p1 = (bchw - b_p1).pow(2).mean(dim=1, keepdim=True)
    flat_p1 = torch.lerp(bchw, b_p1, torch.exp(-diff_p1 / 0.0055) * 0.88)
    b_p2 = _gaussian_blur_2d(flat_p1, 2.85)
    diff_p2 = (flat_p1 - b_p2).pow(2).mean(dim=1, keepdim=True)
    base_smooth = torch.lerp(flat_p1, b_p2, torch.exp(-diff_p2 / 0.0068) * 0.84)
    (r_c, g_c, b_c) = (base_smooth[:, 0:1], base_smooth[:, 1:2], base_smooth[:, 2:3])
    luma = (0.299 * r_c + 0.587 * g_c + 0.114 * b_c).clamp(1e-04, 1.0)
    lum_macro = _gaussian_blur_2d(luma, 14.0).clamp(0.06, 0.96)
    rel_shade = (luma / lum_macro).clamp(0.35, 1.65)
    step_shadow = torch.sigmoid((rel_shade - 0.88) * 28.0)
    step_hi = torch.sigmoid((rel_shade - 1.13) * 26.0)
    cel_mult = 0.78 + 0.22 * step_shadow + 0.10 * step_hi
    cel_luma = (lum_macro * cel_mult).clamp(0.03, 0.99)
    luma_ratio = (cel_luma / luma).clamp(0.55, 1.45)
    albedo_cel = (base_smooth * luma_ratio).clamp(0.0, 1.0)
    (ar, ag, ab) = (albedo_cel[:, 0:1], albedo_cel[:, 1:2], albedo_cel[:, 2:3])
    a_lum = (0.299 * ar + 0.587 * ag + 0.114 * ab).clamp(1e-04, 1.0)
    chroma_boost = 1.22 if str(style_low or '').lower() == 'cartoonish' else 1.16
    vibrant_cel = torch.cat([
        a_lum + (ar - a_lum) * chroma_boost,
        a_lum + (ag - a_lum) * chroma_boost,
        a_lum + (ab - a_lum) * chroma_boost,
    ], dim=1).clamp(0.0, 1.0)
    if isinstance(zones, dict) and isinstance(zones.get('face'), torch.Tensor):
        f_z = zones['face'].to(device=bchw.device, dtype=torch.float32)
        t_z = zones.get('torso', torch.zeros_like(f_z)).to(device=bchw.device, dtype=torch.float32)
        e_z = zones.get('eyes', torch.zeros_like(f_z)).to(device=bchw.device, dtype=torch.float32)
        skin_z = torch.clamp((f_z + 0.55 * t_z) * (1.0 - e_z * 2.2), 0.0, 1.0)
        flat_skin_mean = _gaussian_blur_2d(vibrant_cel, 6.5)
        vibrant_cel = torch.lerp(vibrant_cel, flat_skin_mean, skin_z * torch.exp(-diff_p1 / 0.0080) * 0.48)
        shadow_lift = torch.clamp(0.54 - a_lum, 0.0, 0.26) * 0.30 * skin_z
        vibrant_cel = (vibrant_cel + shadow_lift).clamp(0.0, 1.0)
    gx_ink = F.pad(luma[:, :, :, 1:] - luma[:, :, :, :-1], (0, 1, 0, 0))
    gy_ink = F.pad(luma[:, :, 1:, :] - luma[:, :, :-1, :], (0, 0, 0, 1))
    grad_mag = torch.sqrt(gx_ink * gx_ink + gy_ink * gy_ink + 1e-06)
    ink_thresh = 0.042 if str(style_low or '').lower() == 'cartoonish' else 0.052
    ink_alpha = torch.clamp((grad_mag - ink_thresh) * 9.5, 0.0, 0.86)
    ink_col = (vibrant_cel * 0.16).clamp(0.02, 0.18)
    cel_inked = torch.lerp(vibrant_cel, ink_col, ink_alpha)
    return torch.lerp(bchw, cel_inked, min(1.0, max(0.0, float(strength)))).clamp(0.0, 1.0)


def _detect_crimson_orc_reference_bhwc(src_bhwc: torch.Tensor) -> bool:
    if not isinstance(src_bhwc, torch.Tensor) or src_bhwc.ndim < 3 or src_bhwc.numel() < 128:
        return False
    try:
        t = src_bhwc[0] if src_bhwc.ndim == 4 else src_bhwc
        (h, w, _) = t.shape
        if h < 32 or w < 32:
            return False
        roi = t[int(h * 0.10):int(h * 0.78), int(w * 0.22):int(w * 0.78), :3].detach().cpu().float()
        (r, g, b) = (roi[:, :, 0], roi[:, :, 1], roi[:, :, 2])
        lum = 0.299 * r + 0.587 * g + 0.114 * b
        mid_m = (lum > 0.10) & (lum < 0.78)
        crim_m = mid_m & (r > 0.28) & ((r - g) > 0.19) & ((r / torch.clamp(g, min=0.04)) > 1.62) & ((g - b).abs() < 0.12)
        crim_ratio = float(crim_m.float().sum().item()) / float(max(1, int(mid_m.float().sum().item())))
        jaw_roi = t[int(h * 0.14):int(h * 0.36), int(w * 0.32):int(w * 0.68), :3].detach().cpu().float()
        (jr, jg, jb) = (jaw_roi[:, :, 0], jaw_roi[:, :, 1], jaw_roi[:, :, 2])
        jlum = 0.299 * jr + 0.587 * jg + 0.114 * jb
        ivory_jaw = (jlum > 0.42) & ((jr - jg) < 0.11) & ((jg - jb) < 0.12)
        return bool(crim_ratio >= 0.14 and int(ivory_jaw.float().sum().item()) >= max(4, int(jaw_roi.shape[0] * jaw_roi.shape[1] * 0.003)))
    except Exception:
        return False


def _prompt_requests_skin_tone_override(raw_prompt: str) -> bool:
    txt = str(raw_prompt or '').strip()
    if not txt:
        return False
    skin_pat = (
        r'(?i)\b(?:'
        r'(?:pale|fair|porcelain|ivory|alabaster|milky|tan|tanned|sun[-\s]?tanned|sun[-\s]?kissed|sunburn(?:ed)?|'
        r'bronze|bronzed|olive|caramel|brown|dark|ebony|black|mahogany|obsidian|ash(?:en)?|grey|gray|'
        r'green|emerald|blue|azure|indigo|cyan|red|crimson|scarlet|purple|violet|lavender|pink|golden|metallic|silver)'
        r'[-\s]+(?:skin(?:ned)?|complexion|epidermis)'
        r'|skin\s+(?:tone|color|colour|pigment|complexion)\b'
        r'|(?:sun[-\s]?tanned|tanned|sunburned|albino|goblin|drow|orc|troll|ogre|smurf|na\'vi)\b'
        r'|(?:hudf[aä]rg|hudton|m[oö]rkhyad|ljushyad|solbr[aä]nd|(?:blek|m[oö]rk|brun|svart|gr[oö]n|bl[aå]|r[oö]d|lila|guldf[aä]rgad)\s+hud)\b'
        r')'
    )
    return bool(re.search(skin_pat, txt))


def _apply_frequency_separation_polish(image_bhwc: torch.Tensor, blur_radius: float=3.5, texture_strength: float=1.08, mix_opacity: float=0.65, dock_cfg: dict=None):
    if not isinstance(image_bhwc, torch.Tensor) or image_bhwc.ndim != 4:
        return (image_bhwc, image_bhwc)
    cfg = dict(dock_cfg) if isinstance(dock_cfg, dict) else {}
    w_face = float(cfg.get('lock_face_and_eyes', 1.0))
    w_hands = float(cfg.get('lock_hands_and_fingers', 1.25))
    w_torso = float(cfg.get('lock_torso_and_breasts', 1.1))
    w_pelvic = float(cfg.get('lock_intimate_pelvic_anatomy', 1.35))
    w_feet = float(cfg.get('lock_feet_and_toes', 1.15))
    shield_str = float(cfg.get('eye_and_contour_sharpness_shield', 0.9))
    dev = comfy.model_management.get_torch_device() if torch.cuda.is_available() else torch.device('cpu')
    out_chunks = []
    prev_chunks = []
    batch_step = 4
    for bi in range(0, image_bhwc.shape[0], batch_step):
        sub = image_bhwc[bi:bi + batch_step].to(device=dev, dtype=torch.float32)
        bchw = sub.permute(0, 3, 1, 2).contiguous()
        zones = _compute_neural_anatomy_zones(bchw, dock_cfg=cfg)
        prev_chunks.append(_render_anatomy_preview_bhwc(bchw, zones))
        if float(mix_opacity) <= 0.01:
            out_chunks.append(torch.clamp(sub.detach().cpu(), 0.0, 1.0))
            continue
        low_freq = _gaussian_blur_2d(bchw, max(0.5, float(blur_radius) * 0.45))
        high_freq = bchw - low_freq
        tex_gain = min(1.12, max(1.0, float(texture_strength)))
        recombined = torch.clamp(low_freq + high_freq * tex_gain, 0.0, 1.0)
        kpt_union = torch.clamp(w_face * zones['face'] + w_torso * zones['torso'] + w_pelvic * zones['pelvic'] + w_hands * zones['hands'] + w_feet * zones['feet'], 0.0, 1.0)
        anat_union = torch.clamp(zones['base_skin'] * (0.08 + 0.92 * kpt_union), 0.0, 1.0)
        red_blood_grad = torch.clamp((bchw[:, 0:1] - bchw[:, 1:2]) * 2.5, 0.0, 1.0) * zones['contour_shield']
        sharp_shield = torch.clamp(shield_str * (zones['eyes'] + 0.85 * zones['contour_shield'] + 0.90 * red_blood_grad + 0.95 * zones['mouth']), 0.0, 0.96)
        eff_alpha = _gaussian_blur_2d(anat_union * (1.0 - sharp_shield), 1.2) * min(0.18, float(mix_opacity) * 0.25)
        blended = (eff_alpha * recombined + (1.0 - eff_alpha) * bchw).permute(0, 2, 3, 1).contiguous()
        out_chunks.append(torch.clamp(blended.detach().cpu(), 0.0, 1.0))
    return (torch.cat(out_chunks, dim=0), torch.cat(prev_chunks, dim=0))

def _compose_multi_reference_canvas(primary_img, ref_person=None, ref_clothing=None, ref_background=None, target_w: int=1248, target_h: int=832, ootd_strength: float=0.85, preserve_neck_and_hands: bool=True, horizon_relight_match: float=0.55) -> torch.Tensor:
    def _to_bchw(t_in, w_out: int, h_out: int):
        if not isinstance(t_in, torch.Tensor) or t_in.ndim < 3:
            return None
        t = t_in.detach().cpu().float()
        if t.ndim == 3:
            t = t.unsqueeze(0)
        if float(t.abs().max().item()) <= 1e-04:
            return None
        bchw = t[:1, :, :, :3].movedim(-1, 1).contiguous()
        if int(bchw.shape[2]) != h_out or int(bchw.shape[3]) != w_out:
            bchw = comfy.utils.common_upscale(bchw, w_out, h_out, 'lanczos', 'center')
        return torch.clamp(bchw, 0.0, 1.0)

    w = max(64, int(target_w))
    h = max(64, int(target_h))
    p_bchw = _to_bchw(primary_img, w, h)
    r2_bchw = _to_bchw(ref_person, w, h)
    r3_bchw = _to_bchw(ref_clothing, w, h)
    r4_bchw = _to_bchw(ref_background, w, h)
    base_bchw = p_bchw if p_bchw is not None else (r4_bchw if r4_bchw is not None else (r2_bchw if r2_bchw is not None else r3_bchw))
    if base_bchw is None:
        return torch.zeros((1, h, w, 3), dtype=torch.float32, device='cpu')
    return torch.clamp(base_bchw.permute(0, 2, 3, 1).contiguous(), 0.0, 1.0)


def _build_slot1_pose_background_preserve_noise_mask(
    src_bhwc: torch.Tensor,
    s1_subject_mask: torch.Tensor = None,
    ref_lat_zones: dict = None,
    target_h: int = 832,
    target_w: int = 1248,
    slot1_strength: float = 0.85,
) -> torch.Tensor:
    import torch.nn.functional as F
    h = max(64, int(target_h))
    w = max(64, int(target_w))
    subj_11hw = torch.zeros((1, 1, h, w), dtype=torch.float32, device='cpu')
    if isinstance(s1_subject_mask, torch.Tensor) and s1_subject_mask.numel() > 0:
        sm = s1_subject_mask.detach().cpu().float()
        if sm.ndim == 2:
            sm = sm.unsqueeze(0).unsqueeze(0)
        elif sm.ndim == 3:
            sm = sm[:1].unsqueeze(1)
        elif sm.ndim == 4:
            sm = sm[:1, :1]
        if sm.ndim == 4:
            if sm.shape[-2:] != (h, w):
                sm = F.interpolate(sm, size=(h, w), mode='bilinear', align_corners=False)
            subj_11hw = torch.maximum(subj_11hw, torch.clamp(sm, 0.0, 1.0))
    if isinstance(ref_lat_zones, dict):
        for zk in ('face', 'torso', 'pelvic', 'hands', 'feet', 'anat_core'):
            zt = ref_lat_zones.get(zk)
            if isinstance(zt, torch.Tensor) and zt.ndim == 4 and zt.numel() > 0:
                zu = F.interpolate(zt[:1, :1].detach().cpu().float(), size=(h, w), mode='bilinear', align_corners=False)
                subj_11hw = torch.maximum(subj_11hw, torch.clamp(zu * 1.25, 0.0, 1.0))
    if float(subj_11hw.max().item()) <= 0.04 and isinstance(src_bhwc, torch.Tensor) and src_bhwc.ndim == 4:
        bchw_fb = src_bhwc[:1, :, :, :3].detach().cpu().float().permute(0, 3, 1, 2).contiguous()
        small_fb = F.interpolate(bchw_fb, size=(min(384, h), min(384, w)), mode='bilinear', align_corners=False)
        z_fb = _compute_neural_anatomy_zones(small_fb)
        union_fb = torch.clamp(z_fb['face'] + z_fb['torso'] + z_fb['pelvic'] + z_fb['hands'] + z_fb['feet'], 0.0, 1.0)
        subj_11hw = F.interpolate(union_fb, size=(h, w), mode='bilinear', align_corners=False)
    k_dil = max(15, int(round(min(h, w) * 0.085)) | 1)
    if k_dil % 2 == 0:
        k_dil += 1
    dilated = F.max_pool2d(subj_11hw, kernel_size=k_dil, stride=1, padding=k_dil // 2)
    halo = _gaussian_blur_2d(torch.clamp(dilated * 1.35, 0.0, 1.0), max(8.0, min(h, w) * 0.028))
    halo = torch.clamp(halo * 1.18, 0.0, 1.0)
    s1_str = max(0.0, min(1.0, float(slot1_strength or 0.85)))
    bg_floor = max(0.48, min(0.78, 1.0 - 0.46 * s1_str))
    mask_1hw = bg_floor + (1.0 - bg_floor) * halo[:, 0, :, :]
    return torch.clamp(mask_1hw, 0.0, 1.0).contiguous()


def _prepare_slot3_wardrobe_swap_canvas_and_mask(
    src_bhwc: torch.Tensor,
    ref_clothing_bhwc: torch.Tensor,
    s1_subject_mask: torch.Tensor = None,
    ootd_strength: float = 0.85,
    preserve_neck_and_hands: bool = True,
    slot1_strength: float = 0.85,
    lock_face_identity: bool = True,
    bg_noise_floor: float = None,
    dock_cfg: dict = None,
) -> tuple:
    """Pre-conditions the VAE I2I source canvas and sculpts an anatomy-aware noise_mask when Slot #3 / RefPack outfit replaces Slot #1's clothing."""
    import torch.nn.functional as F
    if (
        not isinstance(src_bhwc, torch.Tensor)
        or src_bhwc.ndim != 4
        or not isinstance(ref_clothing_bhwc, torch.Tensor)
        or ref_clothing_bhwc.ndim < 3
    ):
        h_fb = int(src_bhwc.shape[1]) if (isinstance(src_bhwc, torch.Tensor) and src_bhwc.ndim == 4) else 64
        w_fb = int(src_bhwc.shape[2]) if (isinstance(src_bhwc, torch.Tensor) and src_bhwc.ndim == 4) else 64
        return (src_bhwc, torch.ones((1, h_fb, w_fb), dtype=torch.float32))
    work_1hwc = torch.clamp(src_bhwc[:1, :, :, :3].detach().cpu().float(), 0.0, 1.0).contiguous()
    (_, h, w, _) = work_1hwc.shape
    src_bchw = work_1hwc.permute(0, 3, 1, 2).contiguous()
    cloth_1hwc = ref_clothing_bhwc.unsqueeze(0) if ref_clothing_bhwc.ndim == 3 else ref_clothing_bhwc[:1]
    cloth_1hwc = torch.clamp(cloth_1hwc[:, :, :, :3].detach().cpu().float(), 0.0, 1.0).contiguous()

    probe_h = min(384, max(64, h))
    probe_w = min(384, max(64, w))
    small_bchw = F.interpolate(src_bchw, size=(probe_h, probe_w), mode='bilinear', align_corners=False) if (probe_h != h or probe_w != w) else src_bchw
    z_small = _compute_neural_anatomy_zones(small_bchw, dock_cfg=dock_cfg)

    def _up_z(z_key: str) -> torch.Tensor:
        zt = z_small.get(z_key)
        if not isinstance(zt, torch.Tensor) or zt.numel() == 0:
            return torch.zeros((1, 1, h, w), dtype=torch.float32)
        zu = zt[:1, :1].detach().cpu().float()
        if zu.shape[-2:] != (h, w):
            zu = F.interpolate(zu, size=(h, w), mode='bilinear', align_corners=False)
        return torch.clamp(zu, 0.0, 1.0)

    fz = _up_z('face')
    ez = _up_z('eyes')
    mz = _up_z('mouth')
    tz = _up_z('torso')
    pz = _up_z('pelvic')
    hz = _up_z('hands')
    ftz = _up_z('feet')
    skz = _up_z('base_skin')

    has_real_face = float(fz.max().item()) > 0.08
    yy = torch.linspace(0.0, 1.0, steps=h, dtype=torch.float32).view(1, 1, h, 1).expand(1, 1, h, w)
    xx = torch.linspace(0.0, 1.0, steps=w, dtype=torch.float32).view(1, 1, 1, w).expand(1, 1, h, w)
    if has_real_face:
        fbox = _weighted_zone_bbox_norm(fz, (0.06, 0.32, 0.30, 0.68))
        fy1, fx1, fy2, fx2 = float(fbox[0]), float(fbox[1]), float(fbox[2]), float(fbox[3])
        fh_n = max(0.06, fy2 - fy1)
        fw_n = max(0.06, fx2 - fx1)
        fcx = 0.5 * (fx1 + fx2)
        fcy = max(0.0, fy1 + 0.38 * fh_n)
        head_rx = max(0.08, 0.78 * fw_n)
        head_ry = max(0.08, 0.72 * fh_n)
        head_ell = torch.clamp(1.0 - torch.sqrt(((xx - fcx) / head_rx) ** 2 + ((yy - fcy) / head_ry) ** 2 + 1e-06), 0.0, 1.0)
        head_crown = torch.clamp(head_ell * 2.2, 0.0, 1.0) * (yy <= (fy2 + 0.015 * fh_n)).float()
        raw_face_shield = torch.clamp(torch.maximum(fz * 1.45 + ez * 1.2 + mz * 1.2, head_crown), 0.0, 1.0)
        face_shield = _gaussian_blur_2d(raw_face_shield, max(3.0, min(h, w) * 0.014)).clamp(0.0, 1.0)
        collar_y = min(0.88, fy2 + 0.035 * fh_n)
        trunk_rx = max(0.20, min(0.46, 1.65 * fw_n))
        trunk_col = (yy >= collar_y).float() * torch.clamp(1.25 - ((xx - fcx).abs() / trunk_rx), 0.0, 1.0)
    else:
        face_shield = torch.zeros((1, 1, h, w), dtype=torch.float32)
        trunk_col = (yy >= 0.24).float() * torch.clamp(1.25 - ((xx - 0.5).abs() / 0.36), 0.0, 1.0)

    subj_11hw = torch.zeros((1, 1, h, w), dtype=torch.float32)
    has_clean_subj_matte = False
    if isinstance(s1_subject_mask, torch.Tensor) and s1_subject_mask.numel() > 0:
        sm = s1_subject_mask.detach().cpu().float()
        if sm.ndim == 2:
            sm = sm.unsqueeze(0).unsqueeze(0)
        elif sm.ndim == 3:
            sm = sm[:1].unsqueeze(1)
        elif sm.ndim == 4:
            sm = sm[:1, :1]
        if sm.ndim == 4:
            if sm.shape[-2:] != (h, w):
                sm = F.interpolate(sm, size=(h, w), mode='bilinear', align_corners=False)
            sm = torch.clamp(sm, 0.0, 1.0)
            if float(sm.max().item()) > 0.15 and float(sm.mean().item()) < 0.94:
                subj_11hw = sm
                has_clean_subj_matte = True
    anat_body = torch.clamp(tz * 1.35 + pz * 1.35 + ftz * 0.95 + hz * 0.70 + trunk_col * 0.85, 0.0, 1.0)
    if has_clean_subj_matte:
        body_base = torch.clamp(torch.maximum(subj_11hw, anat_body * subj_11hw), 0.0, 1.0)
    else:
        body_base = anat_body

    k_dil = max(13, int(round(min(h, w) * 0.065)) | 1)
    if k_dil % 2 == 0:
        k_dil += 1
    body_dil = F.max_pool2d(body_base, kernel_size=k_dil, stride=1, padding=k_dil // 2)
    garment_halo = _gaussian_blur_2d(torch.clamp(body_dil * 1.25, 0.0, 1.0), max(7.0, min(h, w) * 0.024)).clamp(0.0, 1.0)
    garment_core = _gaussian_blur_2d(torch.clamp(body_base * 1.15, 0.0, 1.0), max(4.0, min(h, w) * 0.014)).clamp(0.0, 1.0)

    shield_cut = torch.clamp(1.0 - face_shield * 1.25, 0.0, 1.0)
    garment_halo = garment_halo * shield_cut
    garment_core = garment_core * shield_cut
    if preserve_neck_and_hands:
        hand_skin_guard = torch.clamp(hz * skz * 0.55, 0.0, 0.55)
        garment_color_gate = garment_core * (1.0 - hand_skin_guard)
    else:
        garment_color_gate = garment_core

    (_, ch_c, cw_c, _) = cloth_1hwc.shape
    c_flat = cloth_1hwc[0].reshape(-1, 3)
    if ch_c >= 8 and cw_c >= 8:
        top_b = cloth_1hwc[0, :2, :, :].reshape(-1, 3)
        bot_b = cloth_1hwc[0, -2:, :, :].reshape(-1, 3)
        lft_b = cloth_1hwc[0, :, :2, :].reshape(-1, 3)
        rgt_b = cloth_1hwc[0, :, -2:, :].reshape(-1, 3)
        border_px = torch.cat([top_b, bot_b, lft_b, rgt_b], dim=0)
        bg_est = border_px.median(dim=0).values
        dist_bg = torch.sqrt(((c_flat - bg_est.unsqueeze(0)) ** 2).sum(dim=-1) + 1e-06)
        c_luma = 0.299 * c_flat[:, 0] + 0.587 * c_flat[:, 1] + 0.114 * c_flat[:, 2]
        c_sat = c_flat.max(dim=-1).values - c_flat.min(dim=-1).values
        not_backdrop = (dist_bg > 0.10) & (~((c_luma > 0.95) & (c_sat < 0.06))) & (c_luma > 0.025)
        if int(not_backdrop.sum().item()) >= 32:
            fab_px = c_flat[not_backdrop]
        else:
            cy1, cy2 = int(ch_c * 0.22), max(int(ch_c * 0.22) + 1, int(ch_c * 0.78))
            cx1, cx2 = int(cw_c * 0.22), max(int(cw_c * 0.22) + 1, int(cw_c * 0.78))
            fab_px = cloth_1hwc[0, cy1:cy2, cx1:cx2, :].reshape(-1, 3)
    else:
        fab_px = c_flat
    tgt_mean = fab_px.mean(dim=0).view(1, 3, 1, 1)
    tgt_std = torch.clamp(fab_px.std(dim=0, unbiased=False), 0.05, 0.26).view(1, 3, 1, 1)

    ootd_s = max(0.0, min(1.0, float(ootd_strength if ootd_strength is not None else 0.85)))
    blur_src = _gaussian_blur_2d(src_bchw, max(6.0, min(h, w) * 0.022))
    g_sum = torch.clamp(garment_color_gate.sum(), min=1.0)
    src_g_mean = (blur_src * garment_color_gate).sum(dim=(2, 3), keepdim=True) / g_sum
    src_g_var = ((blur_src - src_g_mean).pow(2) * garment_color_gate).sum(dim=(2, 3), keepdim=True) / g_sum
    src_g_std = torch.clamp(torch.sqrt(src_g_var + 1e-05), 0.05, 0.32)
    retinted_bchw = torch.clamp((blur_src - src_g_mean) * (tgt_std / src_g_std) + tgt_mean, 0.0, 1.0)
    transfer_alpha = torch.clamp(garment_color_gate * min(0.86, 0.38 + 0.50 * ootd_s), 0.0, 0.88)
    out_bchw = torch.clamp(src_bchw * (1.0 - transfer_alpha) + retinted_bchw * transfer_alpha, 0.0, 1.0)
    out_bhwc = src_bhwc.clone()
    out_bhwc[0, :, :, :3] = out_bchw[0].permute(1, 2, 0).contiguous().to(device=src_bhwc.device, dtype=src_bhwc.dtype)

    s1_s = max(0.0, min(1.0, float(slot1_strength if slot1_strength is not None else 0.85)))
    eff_bg_floor = float(bg_noise_floor) if bg_noise_floor is not None else max(0.46, min(0.76, 1.0 - 0.48 * s1_s))
    nm_11hw = eff_bg_floor + (1.0 - eff_bg_floor) * torch.clamp(garment_halo * 1.18, 0.0, 1.0)
    if lock_face_identity and has_real_face:
        face_nm_floor = max(0.32, min(0.46, 0.48 - 0.14 * s1_s))
        nm_11hw = nm_11hw * (1.0 - face_shield) + face_nm_floor * face_shield
    return (out_bhwc, torch.clamp(nm_11hw[:, 0, :, :], 0.0, 1.0).contiguous())


def _compute_face_foreground_occlusion_shield_bchw(
    img_bchw: torch.Tensor,
    face_zone_11hw: torch.Tensor = None,
    hands_zone_11hw: torch.Tensor = None,
    base_skin_11hw: torch.Tensor = None,
) -> torch.Tensor:
    import torch.nn.functional as F
    if not isinstance(img_bchw, torch.Tensor) or img_bchw.ndim != 4:
        return torch.zeros((1, 1, 64, 64), dtype=torch.float32)
    (_, _, h, w) = img_bchw.shape
    dev = img_bchw.device
    fz = face_zone_11hw.to(device=dev, dtype=torch.float32) if isinstance(face_zone_11hw, torch.Tensor) else torch.zeros((1, 1, h, w), dtype=torch.float32, device=dev)
    hz = hands_zone_11hw.to(device=dev, dtype=torch.float32) if isinstance(hands_zone_11hw, torch.Tensor) else torch.zeros((1, 1, h, w), dtype=torch.float32, device=dev)
    if fz.shape[-2:] != (h, w):
        fz = F.interpolate(fz, size=(h, w), mode='bilinear', align_corners=False)
    if hz.shape[-2:] != (h, w):
        hz = F.interpolate(hz, size=(h, w), mode='bilinear', align_corners=False)
    if isinstance(base_skin_11hw, torch.Tensor):
        sk = base_skin_11hw.to(device=dev, dtype=torch.float32)
        if sk.shape[-2:] != (h, w):
            sk = F.interpolate(sk, size=(h, w), mode='bilinear', align_corners=False)
    else:
        (rc, gc, bc) = (img_bchw[:, 0:1], img_bchw[:, 1:2], img_bchw[:, 2:3])
        yl = 0.299 * rc + 0.587 * gc + 0.114 * bc
        cr = (rc - yl) * 0.713 + 0.5
        cb = (bc - yl) * 0.564 + 0.5
        sk = torch.exp(-(((cr - 0.575) / 0.14) ** 2 + ((cb - 0.435) / 0.14) ** 2))
    box_n = _weighted_zone_bbox_norm(fz, (0.04, 0.25, 0.38, 0.75))
    fy1, fy2 = float(box_n[0]) * h, float(box_n[2]) * h
    face_span_h = max(12.0, fy2 - fy1)
    yy = torch.arange(h, dtype=torch.float32, device=dev).view(1, 1, h, 1).expand(1, 1, h, w)
    lower_face_prop_gate = torch.clamp((yy - (fy1 + 0.48 * face_span_h)) / max(2.0, 0.10 * face_span_h), 0.0, 1.0)
    (r_c, g_c, b_c) = (img_bchw[:, 0:1], img_bchw[:, 1:2], img_bchw[:, 2:3])
    luma = 0.299 * r_c + 0.587 * g_c + 0.114 * b_c
    gx = F.pad(luma[:, :, :, 1:] - luma[:, :, :, :-1], (0, 1, 0, 0))
    gy = F.pad(luma[:, :, 1:, :] - luma[:, :, :-1, :], (0, 0, 0, 1))
    edge_mag = torch.clamp(torch.sqrt(gx * gx + gy * gy + 1e-06) * 5.2, 0.0, 1.0)
    non_skin_rigid = torch.clamp((0.36 - sk) / 0.24, 0.0, 1.0) * torch.clamp(edge_mag * 0.65 + (0.28 - luma).clamp(min=0.0) * 1.8, 0.0, 1.0)
    prop_occ = _gaussian_blur_2d(non_skin_rigid * lower_face_prop_gate * torch.clamp(fz * 1.5, 0.0, 1.0), 2.4)
    hand_occ = torch.clamp(hz * 1.35, 0.0, 1.0)
    shield = _gaussian_blur_2d(torch.clamp(torch.maximum(hand_occ, prop_occ * 1.45), 0.0, 1.0), 1.8)
    return torch.clamp(shield, 0.0, 1.0)


def _apply_zero_ghost_slot2_face_identity_swap_bhwc(
    decoded_bhwc: torch.Tensor,
    slot2_person_bhwc: torch.Tensor,
    identity_strength: float = 0.88,
    dock_cfg: dict = None,
) -> tuple:
    if (
        not isinstance(decoded_bhwc, torch.Tensor)
        or decoded_bhwc.ndim != 4
        or not isinstance(slot2_person_bhwc, torch.Tensor)
        or slot2_person_bhwc.ndim < 3
        or float(identity_strength or 0.0) <= 0.05
    ):
        return (decoded_bhwc, False)
    s2_bhwc = slot2_person_bhwc.unsqueeze(0) if slot2_person_bhwc.ndim == 3 else slot2_person_bhwc[:1]
    s2_bhwc = torch.clamp(s2_bhwc[:, :, :, :3].detach().cpu().float(), 0.0, 1.0).contiguous()
    orig_bhwc = torch.clamp(decoded_bhwc[:, :, :, :3].detach().cpu().float(), 0.0, 1.0).contiguous()
    (_, orig_h, orig_w, _) = orig_bhwc.shape
    orig_bchw = orig_bhwc[:1].permute(0, 3, 1, 2).contiguous()
    zones = _compute_neural_anatomy_zones(orig_bchw, dock_cfg=dock_cfg)
    pre_face_ratio = 0.0
    pre_face_px = 0.0
    pre_face_z = zones.get('face') if isinstance(zones, dict) else None
    if isinstance(pre_face_z, torch.Tensor) and float(pre_face_z.max().item()) > 0.08:
        _fbox_pre = _weighted_zone_bbox_norm(pre_face_z, (-1.0, -1.0, -1.0, -1.0))
        if _fbox_pre != (-1.0, -1.0, -1.0, -1.0):
            _fh_pre = (_fbox_pre[2] - _fbox_pre[0]) * float(orig_h)
            _fw_pre = (_fbox_pre[3] - _fbox_pre[1]) * float(orig_w)
            pre_face_px = max(_fh_pre, _fw_pre)
            pre_face_ratio = max(_fh_pre / float(max(1, orig_h)), _fw_pre / float(max(1, orig_w)))
    if pre_face_ratio >= 0.56 or pre_face_px >= 680.0:
        print(f'[EZ-04-FACEID-GUARD] 🛡️ Extrem närbild detekterad (face={pre_face_px:.0f}px, ratio={pre_face_ratio:.2f}) -> Hoppar över 128px InSwapper-warp för att förhindra sågtandskanter och 16x16-pixling.')
        return (decoded_bhwc, False)
    swapped_1hwc = None
    swap_engine_name = ''
    try:
        import nodes as _comfy_nodes
        import folder_paths as _fp
        node_map = getattr(_comfy_nodes, 'NODE_CLASS_MAPPINGS', {}) or {}
        onnx_list = []
        try:
            onnx_list = [f for f in (_fp.get_filename_list('insightface') or []) if 'inswapper' in str(f).lower() or str(f).lower().endswith('.onnx')]
        except Exception:
            onnx_list = []
        onnx_model_name = onnx_list[0] if onnx_list else 'inswapper_128.onnx'
        for reactor_cls_name in ('ReActorFaceSwap', 'ReActorFaceSwapOpt'):
            r_cls = node_map.get(reactor_cls_name)
            if r_cls is None:
                continue
            r_inst = r_cls()
            fn_name = getattr(r_cls, 'FUNCTION', 'execute')
            fn_call = getattr(r_inst, fn_name, None)
            if not callable(fn_call):
                continue
            in_types = r_cls.INPUT_TYPES() if hasattr(r_cls, 'INPUT_TYPES') else {}
            req_d = (in_types.get('required') or {}) if isinstance(in_types, dict) else {}
            opt_d = (in_types.get('optional') or {}) if isinstance(in_types, dict) else {}
            call_kw = {}
            has_reactor_restorer = False
            for k_in, spec_in in req_d.items():
                if k_in == 'enabled':
                    call_kw[k_in] = True
                elif k_in == 'input_image':
                    call_kw[k_in] = orig_bhwc[:1]
                elif k_in == 'source_image':
                    call_kw[k_in] = s2_bhwc[:1]
                elif k_in == 'face_model':
                    call_kw[k_in] = 'none'
                elif k_in == 'swap_model':
                    opts = spec_in[0] if (isinstance(spec_in, (list, tuple)) and len(spec_in) > 0 and isinstance(spec_in[0], (list, tuple))) else []
                    call_kw[k_in] = opts[0] if (opts and onnx_model_name not in opts) else onnx_model_name
                elif k_in == 'facedetection':
                    opts = spec_in[0] if (isinstance(spec_in, (list, tuple)) and len(spec_in) > 0 and isinstance(spec_in[0], (list, tuple))) else []
                    call_kw[k_in] = 'retinaface_resnet50' if (not opts or 'retinaface_resnet50' in opts) else opts[0]
                elif k_in == 'face_restore_model':
                    fr_opts = spec_in[0] if (isinstance(spec_in, (list, tuple)) and len(spec_in) > 0 and isinstance(spec_in[0], (list, tuple))) else []
                    best_restorer = next((o for o in fr_opts if 'codeformer' in str(o).lower()), None)
                    if best_restorer is None:
                        best_restorer = next((o for o in fr_opts if 'gfpgan' in str(o).lower()), None)
                    has_reactor_restorer = bool(best_restorer is not None and str(best_restorer).strip().lower() != 'none')
                    call_kw[k_in] = best_restorer if best_restorer is not None else 'none'
                elif k_in == 'face_restore_visibility':
                    call_kw[k_in] = 0.62
                elif k_in == 'codeformer_weight':
                    call_kw[k_in] = 0.65
                elif 'gender' in k_in:
                    call_kw[k_in] = 'no'
                elif 'index' in k_in:
                    call_kw[k_in] = '0'
                elif k_in == 'console_log_level':
                    call_kw[k_in] = 0
                elif isinstance(spec_in, (list, tuple)) and len(spec_in) > 0:
                    if isinstance(spec_in[0], (list, tuple)) and len(spec_in[0]) > 0:
                        call_kw[k_in] = spec_in[0][0]
                    elif len(spec_in) > 1 and isinstance(spec_in[1], dict) and 'default' in spec_in[1]:
                        call_kw[k_in] = spec_in[1]['default']
            if (not has_reactor_restorer) and (pre_face_px >= 460.0 or pre_face_ratio >= 0.42):
                print(f'[EZ-04-FACEID-GUARD] 🛡️ Närbild utan CodeFormer/GFPGAN-restorer (face={pre_face_px:.0f}px, ratio={pre_face_ratio:.2f}) -> Hoppar över rå 128px {reactor_cls_name}.')
                continue
            if 'source_image' in opt_d or 'source_image' not in call_kw:
                if 'source_image' in opt_d:
                    call_kw['source_image'] = s2_bhwc[:1]
            if 'input_image' in opt_d and 'input_image' not in call_kw:
                call_kw['input_image'] = orig_bhwc[:1]
            if 'face_model' in opt_d and 'face_model' not in call_kw:
                fm_spec = opt_d['face_model']
                fm_opts = fm_spec[0] if (isinstance(fm_spec, (list, tuple)) and len(fm_spec) > 0 and isinstance(fm_spec[0], (list, tuple))) else []
                call_kw['face_model'] = next((o for o in fm_opts if str(o).lower() == 'none'), 'none')
            r_out = fn_call(**call_kw)
            cand_t = r_out[0] if isinstance(r_out, (list, tuple)) and len(r_out) > 0 else None
            if isinstance(cand_t, torch.Tensor) and cand_t.ndim == 4 and cand_t.shape[1:3] == orig_bhwc.shape[1:3]:
                diff_max = float((cand_t[:1, :, :, :3].detach().cpu().float() - orig_bhwc[:1]).abs().max().item())
                if diff_max > 1e-03:
                    swapped_1hwc = torch.clamp(cand_t[:1, :, :, :3].detach().cpu().float(), 0.0, 1.0)
                    swap_engine_name = reactor_cls_name
                    break
    except Exception:
        swapped_1hwc = None
    if swapped_1hwc is None and pre_face_px < 460.0 and pre_face_ratio < 0.42:
        try:
            from pathlib import Path
            import numpy as np
            import cv2
            import insightface
            import folder_paths as _fp
            models_root = Path(_fp.models_dir)
            cand_onnx = None
            for p_cand in (
                models_root / 'insightface' / 'inswapper_128.onnx',
                models_root / 'insightface' / 'models' / 'inswapper_128.onnx',
            ):
                if p_cand.is_file():
                    cand_onnx = p_cand
                    break
            if cand_onnx is not None:
                providers = ['CUDAExecutionProvider', 'CPUExecutionProvider']
                app_if = insightface.app.FaceAnalysis(name='buffalo_l', root=str(models_root / 'insightface'), providers=providers)
                app_if.prepare(ctx_id=0, det_size=(640, 640))
                src_bgr = cv2.cvtColor(np.clip(s2_bhwc[0].numpy() * 255.0, 0, 255).astype(np.uint8), cv2.COLOR_RGB2BGR)
                dst_bgr = cv2.cvtColor(np.clip(orig_bhwc[0].numpy() * 255.0, 0, 255).astype(np.uint8), cv2.COLOR_RGB2BGR)
                src_faces = app_if.get(src_bgr)
                dst_faces = app_if.get(dst_bgr)
                if src_faces and dst_faces:
                    src_face = sorted(src_faces, key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1]), reverse=True)[0]
                    dst_face = sorted(dst_faces, key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1]), reverse=True)[0]
                    dst_fw = float(dst_face.bbox[2] - dst_face.bbox[0])
                    dst_fh = float(dst_face.bbox[3] - dst_face.bbox[1])
                    dst_max_px = max(dst_fw, dst_fh)
                    dst_ratio = max(dst_fw / float(max(1, orig_w)), dst_fh / float(max(1, orig_h)))
                    if dst_max_px >= 460.0 or dst_ratio >= 0.42:
                        print(f'[EZ-04-FACEID-GUARD] 🛡️ InsightFace bbox för stor för rå 128px InSwapper ({dst_max_px:.0f}px, ratio={dst_ratio:.2f}) -> Hoppar över swap för skarp närbild.')
                    else:
                        swapper = insightface.model_zoo.get_model(str(cand_onnx), providers=providers)
                        res_bgr = swapper.get(dst_bgr.copy(), dst_face, src_face, paste_back=True)
                        # Smooth elliptical feather inside dst_face bbox to prevent raw 128px affine polygon sawtooth seams
                        fmask = np.zeros((orig_h, orig_w), dtype=np.float32)
                        cx_m = int(round(0.5 * (dst_face.bbox[0] + dst_face.bbox[2])))
                        cy_m = int(round(0.5 * (dst_face.bbox[1] + dst_face.bbox[3])))
                        ax_m = max(8, int(round(0.42 * dst_fw)))
                        ay_m = max(8, int(round(0.44 * dst_fh)))
                        cv2.ellipse(fmask, (cx_m, cy_m), (ax_m, ay_m), 0.0, 0.0, 360.0, 1.0, -1)
                        blur_k = max(11, int(round(min(dst_fw, dst_fh) * 0.14)) | 1)
                        fmask = cv2.GaussianBlur(fmask, (blur_k, blur_k), 0.0)
                        alpha_m = np.clip(fmask * min(0.95, max(0.25, float(identity_strength))), 0.0, 1.0)[:, :, None]
                        blended_bgr = res_bgr.astype(np.float32) * alpha_m + dst_bgr.astype(np.float32) * (1.0 - alpha_m)
                        res_rgb = cv2.cvtColor(np.clip(blended_bgr, 0, 255).astype(np.uint8), cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
                        swapped_1hwc = torch.from_numpy(res_rgb).unsqueeze(0).clamp(0.0, 1.0)
                        swap_engine_name = 'InsightFace_InSwapper128_ONNX_Feathered'
        except Exception:
            swapped_1hwc = None
    if swapped_1hwc is None:
        print('[EZ-04-FACEID] ℹ️ Ingen lokal ONNX InSwapper/ReActor-modell kördes -> 0% pixel-blend utförd (noll ghosting / noll sågtandskanter).')
        return (decoded_bhwc, False)
    swap_bchw = swapped_1hwc[:1].permute(0, 3, 1, 2).contiguous()
    occ_shield = _compute_face_foreground_occlusion_shield_bchw(orig_bchw, zones.get('face'), zones.get('hands'), zones.get('base_skin'))
    unocc_face = torch.clamp(zones['face'] * (1.0 - occ_shield), 0.0, 1.0)
    if float(unocc_face.max().item()) > 0.08:
        (o_mean, _) = _compute_masked_rgb_stats(orig_bchw, unocc_face)
        (s_mean, _) = _compute_masked_rgb_stats(swap_bchw, unocc_face)
        relight_ratio = torch.clamp(o_mean / torch.clamp(s_mean, min=0.06), 0.84, 1.18)
        swap_bchw = torch.clamp(torch.lerp(swap_bchw, swap_bchw * relight_ratio, 0.55), 0.0, 1.0)
    shield_gate = torch.clamp(1.0 - occ_shield, 0.0, 1.0)
    comp_bchw = swap_bchw * shield_gate + orig_bchw * (1.0 - shield_gate)
    out_all = orig_bhwc.clone()
    out_all[0] = torch.clamp(comp_bchw[0].permute(1, 2, 0).contiguous(), 0.0, 1.0)
    print(f'[EZ-04-FACEID] 🎭 Zero-Ghost 3D Landmark FaceSwap ({swap_engine_name}) applicerad med Occlusion-Shield (0% dubbelkontur-blend).')
    return (out_all.to(device=decoded_bhwc.device, dtype=decoded_bhwc.dtype), True)


def _run_krea2_adetailer_face_refine_pass_bhwc(
    decoded_bhwc: torch.Tensor,
    stage1_model,
    image_vae,
    positive,
    negative,
    eff_seed: int,
    stage1_steps: int,
    stage1_cfg: float,
    stage1_sampler_name: str,
    stage1_scheduler: str,
    adetailer_denoise: float = 0.36,
    tier_profile: dict = None,
    dock_cfg: dict = None,
    only_when_small_or_swapped: bool = False,
    was_face_swapped: bool = False,
    max_face_height_ratio: float = 0.34,
    nag_kwargs: dict = None,
) -> torch.Tensor:
    import torch.nn.functional as F
    if (
        not isinstance(decoded_bhwc, torch.Tensor)
        or decoded_bhwc.ndim != 4
        or decoded_bhwc.shape[0] < 1
        or stage1_model is None
        or image_vae is None
        or positive is None
        or negative is None
        or float(adetailer_denoise or 0.0) <= 0.05
    ):
        return decoded_bhwc
    eff_denoise = max(0.12, min(0.54, float(adetailer_denoise)))
    if was_face_swapped:
        eff_denoise = max(eff_denoise, 0.38)
    work_1hwc = torch.clamp(decoded_bhwc[:1, :, :, :3].detach().cpu().float(), 0.0, 1.0).contiguous()
    (_, ih, iw, _) = work_1hwc.shape
    if ih < 128 or iw < 128:
        return decoded_bhwc
    work_bchw = work_1hwc.permute(0, 3, 1, 2).contiguous()
    zones = _compute_neural_anatomy_zones(work_bchw, dock_cfg=dock_cfg)
    face_z = zones.get('face')
    if not isinstance(face_z, torch.Tensor) or float(face_z.max().item()) <= 0.08:
        if not only_when_small_or_swapped:
            print('[EZ-04-ADETAILER] ℹ️ Ingen tydlig ansiktszon detekterad i bilden -> Hoppar över ADetailer Face-Pass.')
        return decoded_bhwc
    sentinel = (-1.0, -1.0, -1.0, -1.0)
    fbox = _weighted_zone_bbox_norm(face_z, sentinel)
    if fbox == sentinel:
        return decoded_bhwc
    cy_px = 0.5 * (fbox[0] + fbox[2]) * ih
    cx_px = 0.5 * (fbox[1] + fbox[3]) * iw
    fh_px = (fbox[2] - fbox[0]) * ih
    fw_px = (fbox[3] - fbox[1]) * iw
    face_ratio = max(fh_px / float(max(1, ih)), fw_px / float(max(1, iw)))
    if only_when_small_or_swapped and (not was_face_swapped) and face_ratio > float(max_face_height_ratio):
        return decoded_bhwc
    box_side = int(round(max(fh_px, fw_px) * 1.48 / 16.0) * 16)
    box_side = max(96, min(min(ih, iw), box_side))
    y1 = max(0, min(ih - box_side, int(round(cy_px - 0.5 * box_side))))
    x1 = max(0, min(iw - box_side, int(round(cx_px - 0.5 * box_side))))
    y2 = min(ih, y1 + box_side)
    x2 = min(iw, x1 + box_side)
    crop_h = y2 - y1
    crop_w = x2 - x1
    if crop_h < 64 or crop_w < 64:
        return decoded_bhwc
    ad_arch_low = str(getattr(stage1_model, '_ez_image_arch', '') or '').strip().lower()
    is_sdxl_ad = ad_arch_low in ('illustrious', 'pony', 'sdxl')
    ad_res = 1024 if is_sdxl_ad else (896 if max(ih, iw) >= 1200 else 768)
    if (not was_face_swapped) and (face_ratio >= 0.46 or max(crop_w, crop_h) >= ad_res):
        print(f'[EZ-04-ADETAILER-GUARD] 🛡️ Ansiktet är redan fullupplöst närbild ({crop_w}x{crop_h} >= {ad_res}px, ratio={face_ratio:.2f}) -> Hoppar över ADetailer-nedskalning för maximal skärpa.')
        return decoded_bhwc
    occ_full = _compute_face_foreground_occlusion_shield_bchw(work_bchw, face_z, zones.get('hands'), zones.get('base_skin'))
    crop_bchw = work_bchw[:, :, y1:y2, x1:x2].contiguous()
    crop_up_bchw = comfy.utils.common_upscale(crop_bchw, ad_res, ad_res, 'lanczos', 'center')
    crop_up_bhwc = torch.clamp(crop_up_bchw.permute(0, 2, 3, 1).contiguous(), 0.0, 1.0)
    occ_crop_up = F.interpolate(occ_full[:, :, y1:y2, x1:x2], size=(ad_res, ad_res), mode='bilinear', align_corners=False)
    gy = torch.linspace(-1.0, 1.0, steps=ad_res, dtype=torch.float32).view(1, 1, ad_res, 1).expand(1, 1, ad_res, ad_res)
    gx = torch.linspace(-1.0, 1.0, steps=ad_res, dtype=torch.float32).view(1, 1, 1, ad_res).expand(1, 1, ad_res, ad_res)
    rad = torch.sqrt((gy / 0.88) ** 2 + (gx / 0.84) ** 2 + 1e-06)
    taper_t = torch.clamp((0.96 - rad) / 0.34, 0.0, 1.0)
    ellip_mask = 0.5 * (1.0 - torch.cos(math.pi * taper_t))
    ad_mask_11hw = torch.clamp(ellip_mask * torch.clamp(1.0 - occ_crop_up, 0.0, 1.0), 0.0, 1.0)
    prof = dict(tier_profile) if isinstance(tier_profile, dict) else {}
    tile_sz = int(prof.get('tile_size', 512) or 512)
    try:
        try:
            ad_enc = image_vae.encode(crop_up_bhwc)
        except Exception:
            ad_enc = image_vae.encode_tiled(crop_up_bhwc, tile_x=tile_sz, tile_y=tile_sz)
        ad_expects_5d = (ad_arch_low == 'anima')
        try:
            if int(getattr(stage1_model.get_model_object('latent_format'), 'latent_dimensions', 2) or 2) == 3:
                ad_expects_5d = True
        except Exception:
            pass
        if ad_expects_5d:
            if ad_enc.ndim == 4:
                ad_enc = ad_enc.unsqueeze(2)
            elif ad_enc.ndim == 5 and int(ad_enc.shape[2]) > 1:
                ad_enc = ad_enc[:, :, :1, :, :]
        elif ad_enc.ndim == 5:
            ad_enc = ad_enc[:, :, 0, :, :]
        ad_lat_in = {
            'samples': ad_enc.detach().cpu(),
            'noise_mask': ad_mask_11hw[:, 0, :, :].detach().cpu(),
        }
        is_fast_turbo = bool(getattr(stage1_model, '_ez_baked_in_turbo', False) or getattr(stage1_model, '_ez_sdxl_dmd2_active', False) or getattr(stage1_model, '_ez_flux_schnell_active', False) or getattr(stage1_model, '_ez_flux_turbo_lora_active', False) or getattr(stage1_model, '_ez_moss_dmd_turbo_active', False) or getattr(stage1_model, '_ez_anima_turbo_active', False))
        ad_steps = max(6, min(10, int(stage1_steps))) if is_fast_turbo else max(14, min(22, int(stage1_steps)))
        ad_sig = _sigma_schedule(stage1_model, ad_steps, stage1_sampler_name, stage1_scheduler, denoise=eff_denoise)
        print(f'[EZ-04-ADETAILER] 🔍 High-Res Face-Crop Refine ({crop_w}x{crop_h} -> {ad_res}x{ad_res} | ratio={face_ratio:.2f} | Denoise {eff_denoise:.2f} | {max(1, len(ad_sig)-1)} stp)')
        ad_out = sample_stage_with_sigmas(
            stage1_model,
            int(eff_seed) + 704,
            stage1_cfg,
            stage1_sampler_name,
            stage1_scheduler,
            positive,
            negative,
            ad_lat_in,
            ad_sig,
            disable_noise=False,
            tier_profile=prof,
            **(nag_kwargs if isinstance(nag_kwargs, dict) else {}),
        )
        if hasattr(comfy.model_management, 'unload_all_models'):
            comfy.model_management.unload_all_models()
        if hasattr(comfy.model_management, 'soft_empty_cache'):
            comfy.model_management.soft_empty_cache()
        try:
            ad_dec = image_vae.decode(ad_out['samples'])
        except Exception:
            ad_dec = image_vae.decode_tiled(ad_out['samples'], tile_x=tile_sz, tile_y=tile_sz)
        if ad_dec.ndim == 5:
            ad_dec = ad_dec.reshape(-1, ad_dec.shape[-3], ad_dec.shape[-2], ad_dec.shape[-1])
        ad_dec_bchw = torch.clamp(ad_dec[:1, :, :, :3].detach().cpu().float(), 0.0, 1.0).permute(0, 3, 1, 2).contiguous()
        ad_back_bchw = comfy.utils.common_upscale(ad_dec_bchw, crop_w, crop_h, 'lanczos', 'center')
        blend_back = F.interpolate(ad_mask_11hw, size=(crop_h, crop_w), mode='bilinear', align_corners=False)
        stitched_crop = ad_back_bchw * blend_back + crop_bchw * (1.0 - blend_back)
        out_full = decoded_bhwc.clone()
        out_full[0, y1:y2, x1:x2, :3] = torch.clamp(stitched_crop[0].permute(1, 2, 0).contiguous(), 0.0, 1.0).to(device=decoded_bhwc.device, dtype=decoded_bhwc.dtype)
        return out_full
    except Exception as exc_ad:
        print(f'[EZ-04-ADETAILER] ⚠️ ADetailer Face-Refine hoppades över p.g.a. fel ({exc_ad}) -> behåller huvudbilden.')
        return decoded_bhwc


_KREA2_KEYFRAME_VAULT = {
    'sig': None,
    'decoded_image': None,
    'stage3_out': None,
    'anatomy_preview_img': None,
    'ui_images': None,
    'keyframe_filename': '',
    'eff_seed': 0,
}


def _compute_krea2_generation_signature(bus: dict, eff_pos_str: str, style_low: str, rating_tier: str, eff_seed: int, seed_mode: str, handoff_percent: float, stage3_handoff_percent: float, stage1_steps: int, stage1_cfg: float, stage1_sampler_name: str, stage1_scheduler: str, stage2_steps: int, stage2_cfg: float, stage2_sampler_name: str, stage2_scheduler: str, final_width: int, final_height: int, upscale_method: str, i2i_denoise: float, enable_frequency_polish: bool, skin_blur_radius: float, skin_texture_strength: float, skin_polish_opacity: float, dock_cfg: dict, ref_tensors: tuple) -> str:
    import hashlib
    import json
    mode_low = str(seed_mode or 'auto_from_bus_or_local').strip().lower()
    include_seed = int(eff_seed) if ('use_local' in mode_low or 'sync_with' in mode_low) else 'auto_locked'
    ref_digests = []
    for rt in (ref_tensors or ()):
        if isinstance(rt, torch.Tensor) and rt.numel() > 0:
            ref_digests.append(f'{tuple(rt.shape)}:{float(rt.detach().float().mean().item()):.5f}')
        else:
            ref_digests.append('none')
    ob_sig = bus.get('omni_reference_bundle') if (isinstance(bus, dict) and isinstance(bus.get('omni_reference_bundle'), dict)) else {}
    omni_sig_meta = [
        str(ob_sig.get('slot1_focus_mode') or ''),
        round(float(ob_sig.get('slot1_strength', 0.85) or 0.85), 3),
        str(ob_sig.get('slot2_focus_mode') or ''),
        round(float(ob_sig.get('slot2_identity_strength', 0.88) or 0.88), 3),
        round(float(ob_sig.get('slot2_adetailer_denoise', 0.32) or 0.32), 3),
        round(float(ob_sig.get('slot3_ootd_strength', 0.85) or 0.85), 3),
        round(float(ob_sig.get('slot4_horizon_relight_match', 0.55) or 0.55), 3),
    ]
    payload = [
        'v72_slot2_zero_ghost_adetailer',
        str(bus.get('krea2_image_config_sig') or eff_pos_str),
        str(bus.get('krea2_loader_03_sig') or ''),
        str(bus.get('image_trigger_words') or ''),
        str(style_low),
        round(float(bus.get('color_saturation_strength', 0.80) or 0.80), 3),
        str(bus.get('subject_1_age') or ''),
        int(bus.get('subject_1_age_num') or 25),
        str(rating_tier),
        include_seed,
        round(float(handoff_percent), 3),
        round(float(stage3_handoff_percent), 3),
        int(stage1_steps),
        round(float(stage1_cfg), 3),
        str(stage1_sampler_name),
        str(stage1_scheduler),
        int(stage2_steps),
        round(float(stage2_cfg), 3),
        str(stage2_sampler_name),
        str(stage2_scheduler),
        int(final_width),
        int(final_height),
        str(upscale_method),
        round(float(i2i_denoise), 3),
        bool(enable_frequency_polish),
        round(float(skin_blur_radius), 3),
        round(float(skin_texture_strength), 3),
        round(float(skin_polish_opacity), 3),
        sorted((str(k), str(v)) for k, v in (dock_cfg or {}).items()),
        omni_sig_meta,
        ref_digests,
    ]
    raw_json = json.dumps(payload, ensure_ascii=False)
    return hashlib.sha256(raw_json.encode('utf-8')).hexdigest()[:24]


def _try_load_cached_krea2_keyframe(krea_sig: str, force_reuse_latest: bool = False):
    from pathlib import Path
    import json
    import numpy as np
    from PIL import Image
    import folder_paths
    if isinstance(_KREA2_KEYFRAME_VAULT.get('decoded_image'), torch.Tensor):
        if force_reuse_latest or _KREA2_KEYFRAME_VAULT.get('sig') == krea_sig:
            return (
                _KREA2_KEYFRAME_VAULT['decoded_image'],
                _KREA2_KEYFRAME_VAULT['stage3_out'],
                _KREA2_KEYFRAME_VAULT['anatomy_preview_img'],
                list(_KREA2_KEYFRAME_VAULT.get('ui_images') or []),
                str(_KREA2_KEYFRAME_VAULT.get('keyframe_filename') or ''),
                int(_KREA2_KEYFRAME_VAULT.get('eff_seed') or 0),
            )
    try:
        temp_dir = Path(folder_paths.get_temp_directory())
        out_dir = Path(folder_paths.get_output_directory())
        meta_path = temp_dir / 'ez_krea2_last_keyframe_meta.json'
        cand_png = None
        meta_seed = 0
        ui_list = []
        if meta_path.exists():
            meta = json.loads(meta_path.read_text(encoding='utf-8'))
            if force_reuse_latest or meta.get('sig') == krea_sig:
                p = Path(str(meta.get('keyframe_path') or ''))
                if p.exists():
                    cand_png = p
                    meta_seed = int(meta.get('eff_seed') or 0)
                    ui_list = meta.get('ui_images') if isinstance(meta.get('ui_images'), list) else []
        if cand_png is None and force_reuse_latest and out_dir.exists():
            pngs = sorted(out_dir.glob('EZ_*_Keyframe_*.png'), key=lambda x: x.stat().st_mtime, reverse=True)
            if pngs:
                cand_png = pngs[0]
        if cand_png is not None and cand_png.exists():
            pil_im = Image.open(str(cand_png)).convert('RGB')
            arr_f = np.asarray(pil_im, dtype=np.float32) / 255.0
            img_t = torch.from_numpy(arr_f).unsqueeze(0).contiguous()
            (h_px, w_px) = (int(img_t.shape[1]), int(img_t.shape[2]))
            dummy_s3 = {'samples': torch.zeros((1, 16, max(1, h_px // 8), max(1, w_px // 8)), dtype=torch.float32)}
            _KREA2_KEYFRAME_VAULT.update({'sig': krea_sig, 'decoded_image': img_t, 'stage3_out': dummy_s3, 'anatomy_preview_img': img_t.clone(), 'ui_images': ui_list, 'keyframe_filename': cand_png.name, 'eff_seed': meta_seed})
            return (img_t, dummy_s3, img_t.clone(), ui_list, cand_png.name, meta_seed)
    except Exception:
        pass
    return None


def _store_cached_krea2_keyframe(krea_sig: str, decoded_image: torch.Tensor, stage3_out: dict, anatomy_preview_img: torch.Tensor, ui_images: list, keyframe_path: str, eff_seed: int):
    from pathlib import Path
    import json
    import folder_paths
    fname = Path(str(keyframe_path)).name if keyframe_path else ''
    _KREA2_KEYFRAME_VAULT.update({
        'sig': krea_sig,
        'decoded_image': decoded_image.detach().cpu(),
        'stage3_out': stage3_out,
        'anatomy_preview_img': anatomy_preview_img.detach().cpu() if isinstance(anatomy_preview_img, torch.Tensor) else decoded_image.detach().cpu(),
        'ui_images': list(ui_images or []),
        'keyframe_filename': fname,
        'eff_seed': int(eff_seed),
    })
    try:
        temp_dir = Path(folder_paths.get_temp_directory())
        temp_dir.mkdir(parents=True, exist_ok=True)
        meta_path = temp_dir / 'ez_krea2_last_keyframe_meta.json'
        meta_path.write_text(json.dumps({'sig': krea_sig, 'keyframe_path': str(keyframe_path or ''), 'keyframe_filename': fname, 'ui_images': list(ui_images or []), 'eff_seed': int(eff_seed)}, ensure_ascii=False), encoding='utf-8')
    except Exception:
        pass


def _resolve_pipeline_video_model_metadata(bus: dict = None) -> dict:
    b = dict(bus) if isinstance(bus, dict) else {}
    vm_spec = b.get('civitai_video_model_spec') if isinstance(b.get('civitai_video_model_spec'), dict) else {}
    vl_spec = b.get('civitai_video_lora_spec') if isinstance(b.get('civitai_video_lora_spec'), dict) else {}
    spec_clean_vloras = [
        list(it) for it in (vl_spec.get('video_loras') or [])
        if isinstance(it, (list, tuple)) and len(it) >= 2 and str(it[0] or '').strip() not in ('', 'None')
    ]
    out = {
        'active_video_unet': str(b.get('active_video_unet') or b.get('video_unet_fl2va') or vm_spec.get('video_unet_fl2va') or '').strip(),
        'video_unet_fl2va': str(b.get('video_unet_fl2va') or b.get('active_video_unet') or vm_spec.get('video_unet_fl2va') or '').strip(),
        'video_unet_ref2va': str(b.get('video_unet_ref2va') or vm_spec.get('video_unet_ref2va') or '').strip(),
        'video_clip_name': str(b.get('video_clip_name') or vm_spec.get('video_clip_name') or '').strip(),
        'video_vae_name': str(b.get('video_vae_name') or vm_spec.get('video_vae_name') or '').strip(),
        'audio_vae_name': str(b.get('audio_vae_name') or vm_spec.get('audio_vae_name') or '').strip(),
        'active_video_loras': list(b.get('active_video_loras') or []),
        'video_turbo_lora': str(b.get('video_turbo_lora') or vl_spec.get('video_turbo_lora') or '').strip(),
    }
    try:
        from ..EZ_ADAPTERS.adapter_ez_05_cinematrix_video_lora_stack import EzCinematrixVideoLoaderAdapter
        cached_vm = getattr(EzCinematrixVideoLoaderAdapter, '_last_video_model_meta', None)
        if isinstance(cached_vm, dict):
            for k_vm, v_vm in cached_vm.items():
                if k_vm in out and (not out[k_vm] or out[k_vm] == 'None') and v_vm:
                    out[k_vm] = v_vm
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
                    if not isinstance(n_def, dict):
                        continue
                    c_type = str(n_def.get('class_type', ''))
                    n_in = n_def.get('inputs') if isinstance(n_def.get('inputs'), dict) else {}
                    if 'EZ_05' in c_type or 'VideoLoraStack' in c_type or 'VideoLoader' in c_type:
                        hub_mode_05 = str(n_in.get('remote_hub_mode', 'local_priority') or 'local_priority').strip().lower()
                        for fk in ('video_unet_fl2va', 'video_unet_ref2va', 'video_clip_name', 'video_vae_name', 'audio_vae_name'):
                            val_s = n_in.get(fk)
                            if isinstance(val_s, str) and val_s.strip() and val_s.strip() != 'None':
                                out[fk] = val_s.strip()
                        if out['video_unet_fl2va'] and out['video_unet_fl2va'] != 'None':
                            out['active_video_unet'] = out['video_unet_fl2va']
                        t_lora = n_in.get('video_turbo_lora_LOCKED')
                        if isinstance(t_lora, str) and t_lora.strip() and bool(n_in.get('enable_video_turbo_lora', True)):
                            out['video_turbo_lora'] = t_lora.strip()
                        g_loras = []
                        for idx_l in range(1, 5):
                            l_name = n_in.get(f'video_lora_{idx_l}')
                            l_en = bool(n_in.get(f'enable_video_lora_{idx_l}', True))
                            if l_en and isinstance(l_name, str) and l_name.strip() not in ('', 'None'):
                                g_loras.append([
                                    l_name.strip(),
                                    float(n_in.get(f'lora_{idx_l}_video_strength', 0.5) or 0.0),
                                    float(n_in.get(f'lora_{idx_l}_audio_strength', 0.0) or 0.0),
                                ])
                        if g_loras and (not hub_mode_05.startswith('hub_override') or not spec_clean_vloras):
                            out['active_video_loras'] = g_loras
                        elif not out['active_video_loras'] and spec_clean_vloras:
                            out['active_video_loras'] = spec_clean_vloras
                    elif ('EZ_10' in c_type or 'CivitAI' in c_type) and (not out['active_video_unet'] or out['active_video_unet'] == 'None'):
                        v_u10 = n_in.get('video_unet_fl2va')
                        if isinstance(v_u10, str) and v_u10.strip() not in ('', 'None'):
                            out['active_video_unet'] = v_u10.strip()
                            out['video_unet_fl2va'] = v_u10.strip()
    except Exception:
        pass
    if (not out['active_video_unet'] or out['active_video_unet'] == 'None'):
        try:
            from .engine_ez_05_cinematrix_video_lora_stack import get_dynamic_video_unets
            cand_unets = [u for u in get_dynamic_video_unets() if u and u != 'None']
            if cand_unets:
                out['active_video_unet'] = str(cand_unets[0])
                out['video_unet_fl2va'] = str(cand_unets[0])
        except Exception:
            pass
    return out


def _sanitize_bus_for_video_handoff(bus: dict) -> dict:
    import gc
    import torch
    import comfy.model_management
    if not isinstance(bus, dict):
        return {}
    clean_bus = dict(bus)
    clip_ref = clean_bus.pop('image_clip_obj', None)
    for img_only_key in (
        'image_trigger_words',
        'civitai_image_model_spec',
        'civitai_image_lora_spec',
        'krea2_loader_03_sig',
        'krea2_image_config_sig',
        'pre_encoded_pos_cond',
        'pre_encoded_neg_cond',
        'pre_encoded_pos_str',
        'pre_encoded_neg_str',
    ):
        clean_bus.pop(img_only_key, None)
    vid_lora_spec = clean_bus.get('civitai_video_lora_spec')
    if isinstance(vid_lora_spec, dict) and str(vid_lora_spec.get('modality', 'VIDEO')).upper() == 'VIDEO':
        v_loras = vid_lora_spec.get('video_loras') or []
        has_active_vid_lora = any((isinstance(it, (list, tuple)) and len(it) > 0 and str(it[0]) not in ('None', '')) for it in v_loras)
        if has_active_vid_lora and vid_lora_spec.get('trigger_words'):
            clean_bus['civitai_trigger_words'] = str(vid_lora_spec.get('trigger_words') or '').strip()
        else:
            clean_bus.pop('civitai_trigger_words', None)
    else:
        clean_bus.pop('civitai_trigger_words', None)
    if clip_ref is not None:
        del clip_ref
        if hasattr(comfy.model_management, 'soft_empty_cache'):
            comfy.model_management.soft_empty_cache()
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    return clean_bus

