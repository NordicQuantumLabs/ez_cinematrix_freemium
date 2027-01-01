# -*- coding: utf-8 -*-

import gc
import math
import os
import re
import shutil
import subprocess
import sys
import wave
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import json
import numpy as np
from PIL import Image, ImageDraw, PngImagePlugin
import torch
import folder_paths
import comfy.model_management
import comfy.utils

_EZ_DIAG_WARN_COUNTS = {}


def _ez_diag_warn(scope: str, exc: Exception) -> None:
    try:
        cnt = _EZ_DIAG_WARN_COUNTS.get(scope, 0) + 1
        _EZ_DIAG_WARN_COUNTS[scope] = cnt
        if cnt <= 3:
            print(f'[EZ-08-VAULT] [DIAG-WARN] {scope}: {type(exc).__name__}: {exc}')
    except Exception:
        pass
FRAME_RATE_PRESETS = ['16 fps — Classic AI / Low VRAM', '23.976 fps — NTSC Cinema / Broadcast', '24 fps ★ [STANDARD - Cinema / Film]', '25 fps — PAL TV / Europe', '29.97 fps — NTSC TV / Broadcast', '30 fps — Standard Web / YouTube / Social', '48 fps — HFR Cinema (High Frame Rate)', '50 fps — PAL HFR / Sports & Action', '60 fps — Ultra-Smooth 60Hz Gaming & Web', '120 fps — Extreme Slow-Motion / 120Hz Master', 'Custom (Use custom_frame_rate below)']
QUALITY_CRF_PRESETS = ['CRF 0 — Lossless / Raw Master (100% lossless, very large file)', 'CRF 14 — Archive & Grading Master (99% quality, near lossless)', 'CRF 18 ★ [STANDARD - Visually Lossless Studio] (95% quality, razor sharp)', 'CRF 20 — High Production Quality (90% quality, optimal balance)', 'CRF 23 — Standard Web & Social (80% quality, compact file)', 'CRF 28 — Compact Preview / Proxy (65% quality, small file)', 'CRF 35 — Fast Draft / Low Bandwidth (45% quality, minimal file)', 'Custom (Use custom_quality_crf below)']
VAULT_DATE_FOLDER_FORMAT_PRESETS = ['YYYY-MM-DD', 'None', 'YYYYMMDD', 'YYYY-MM', 'YYYY/MM/DD', 'YYYY_MM_DD', 'YYYY-MM-DD_HH-MM']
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
CINEMA_AUDIO_MASTERING_PROFILES = [
    'Auto (Follow Prompt & Scene)',
    'Off (Raw H3)',
    'Dry Studio / Voiceover',
    'Intimate Room / Bedroom',
    'Living Room / Office',
    'Car / Small Cabin',
    'Large Hall / Cathedral',
    'Urban Exterior / Night Street',
    'Open Nature / Wind',
    'Sci-Fi / Industrial',
]
_VAULT_KEYPOINT_CACHE = {'detector': None, 'raft_net': None}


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


def _strip_video_metadata_stream_copy(src_video: Path, dst_video: Path) -> bool:
    src_p = Path(src_video)
    dst_p = Path(dst_video)
    if not src_p.is_file():
        return False
    dst_p.parent.mkdir(parents=True, exist_ok=True)
    ext_low = dst_p.suffix.lower().lstrip('.')
    if ext_low == 'webp':
        try:
            shutil.copy2(str(src_p), str(dst_p))
            return dst_p.is_file()
        except Exception:
            return False
    ffmpeg_bin = _resolve_ffmpeg_binary()
    if ffmpeg_bin:
        cmd = [
            ffmpeg_bin, '-y', '-hide_banner', '-loglevel', 'error',
            '-i', str(src_p),
            '-map', '0', '-c', 'copy',
            '-map_metadata', '-1', '-map_chapters', '-1',
            '-fflags', '+bitexact',
        ]
        if ext_low in ('mp4', 'mov'):
            cmd.extend(['-movflags', '+faststart'])
        cmd.append(str(dst_p))
        try:
            res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
            if res.returncode == 0 and dst_p.is_file() and dst_p.stat().st_size > 512:
                return True
        except Exception as _ez_diag_err:
            _ez_diag_warn('_strip_video_metadata_stream_copy:165', _ez_diag_err)
    try:
        import av
        with av.open(str(src_p), mode='r') as in_c, av.open(str(dst_p), mode='w') as out_c:
            stream_map = {}
            for s in in_c.streams:
                if s.type in ('video', 'audio'):
                    stream_map[s] = out_c.add_stream(template=s)
            for pkt in in_c.demux(list(stream_map.keys())):
                if pkt.dts is None:
                    continue
                pkt.stream = stream_map[pkt.stream]
                out_c.mux(pkt)
        if dst_p.is_file() and dst_p.stat().st_size > 512:
            return True
    except Exception as _ez_diag_err:
        _ez_diag_warn('_strip_video_metadata_stream_copy:181', _ez_diag_err)
    try:
        shutil.copy2(str(src_p), str(dst_p))
        return dst_p.is_file()
    except Exception:
        return False


def _resolve_vault_date_subfolder(base_folder: Path, date_folder_format: str = 'YYYY-MM-DD', now_dt=None) -> Path:
    out_p = Path(base_folder)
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
    if sub_str and out_p.name != sub_str:
        target_p = out_p / sub_str
    else:
        target_p = out_p
    target_p.mkdir(parents=True, exist_ok=True)
    return target_p

def _ensure_portable_vault_torch_hub() -> str:
    try:
        from .engine_ez_hot_reload import unlock_and_bind_portable_torch_hub
        return unlock_and_bind_portable_torch_hub()
    except Exception:
        import sys
        exe_dir = Path(sys.executable).resolve().parent
        hub_dir = exe_dir / '.cache' / 'torch' / 'hub'
        (hub_dir / 'checkpoints').mkdir(parents=True, exist_ok=True)
        os.environ['TORCH_HOME'] = str(exe_dir / '.cache' / 'torch')
        try:
            torch.hub.set_dir(str(hub_dir))
        except Exception as _ez_diag_err:
            _ez_diag_warn('_ensure_portable_vault_torch_hub:227', _ez_diag_err)
        return str(hub_dir)

def _get_cached_vault_raft_model(dev: torch.device):
    _ensure_portable_vault_torch_hub()
    raft_net = _VAULT_KEYPOINT_CACHE.get('raft_net')
    if raft_net is None:
        try:
            import torchvision.models.optical_flow as tv_flow
            weights = tv_flow.Raft_Small_Weights.DEFAULT
            raft_net = tv_flow.raft_small(weights=weights, progress=False).eval()
            _VAULT_KEYPOINT_CACHE['raft_net'] = raft_net
        except Exception:
            return None
    return raft_net.to(device=dev, dtype=torch.float32).eval()

_SEEDVR2_HEADER_CACHE = {}


def _inspect_seedvr2_safetensors_header(file_path: str) -> dict:
    import struct as _st
    info = {
        'role': 'unknown',
        'param_tier': 'unknown',
        'precision': 'unknown',
        'total_params': 0,
        'block_count': 0,
        'is_safetensors': False,
    }
    if not file_path or not str(file_path).lower().endswith(('.safetensors', '.sft')):
        return info
    if not os.path.isfile(file_path):
        return info
    try:
        st = os.stat(file_path)
        ckey = (str(file_path), int(st.st_mtime_ns), int(st.st_size))
        if ckey in _SEEDVR2_HEADER_CACHE:
            return dict(_SEEDVR2_HEADER_CACHE[ckey])
        if st.st_size < 16:
            return info
        with open(file_path, 'rb') as fh:
            h_len = _st.unpack('<Q', fh.read(8))[0]
            if h_len <= 0 or h_len > 100_000_000 or (8 + h_len > st.st_size):
                return info
            hdr = json.loads(fh.read(h_len).decode('utf-8', errors='ignore'))
        if not isinstance(hdr, dict):
            return info
        info['is_safetensors'] = True
        t_keys = [k for k in hdr.keys() if k != '__metadata__']
        t_low = [str(k).lower() for k in t_keys]
        total_params = 0
        dtype_weights = {}
        block_indices = set()
        has_5d_conv = False
        for tk, kl in zip(t_keys, t_low):
            td = hdr.get(tk)
            if not isinstance(td, dict):
                continue
            shape = td.get('shape') or []
            if isinstance(shape, list) and shape:
                p_cnt = 1
                for dim in shape:
                    p_cnt *= max(1, int(dim))
                total_params += p_cnt
                if len(shape) == 5:
                    has_5d_conv = True
                dt = str(td.get('dtype') or '').upper()
                if dt and p_cnt >= 4096:
                    dtype_weights[dt] = dtype_weights.get(dt, 0) + p_cnt
            m_blk = re.search(r'(?:^|\.)blocks\.(\d+)\.', kl)
            if m_blk:
                block_indices.add(int(m_blk.group(1)))
        info['total_params'] = int(total_params)
        info['block_count'] = len(block_indices)
        if dtype_weights:
            dom_dt = max(dtype_weights.items(), key=lambda kv: kv[1])[0]
            if dom_dt in ('F8_E4M3', 'F8_E5M2'):
                info['precision'] = 'fp8'
            elif dom_dt == 'BF16':
                info['precision'] = 'bf16'
            elif dom_dt == 'F16':
                info['precision'] = 'fp16'
            elif dom_dt == 'F32':
                info['precision'] = 'fp32'
            elif dom_dt in ('I8', 'U8'):
                info['precision'] = 'int8'
        has_vae_keys = any(
            (tok in kl for kl in t_low for tok in (
                'encoder.down_blocks', 'decoder.up_blocks',
                'encoder.conv_in', 'decoder.conv_out',
                'quant_conv', 'post_quant_conv',
            ))
        )
        has_dit_keys = (len(block_indices) >= 16) or any(
            (tok in kl for kl in t_low for tok in (
                'vid_in.', 'vid_out.', 'txt_in.', 'emb_in.',
                'blocks.0.attn', 'blocks.0.ada', 'blocks.0.mlp',
            ))
        )
        has_spandrel_keys = any(
            (tok in kl for kl in t_low for tok in (
                'conv_first.', 'rrdb', 'layers.0.residual_group',
                'body.0.rdb', 'upsample.', 'model.0.weight',
            ))
        )
        if has_vae_keys and (not has_dit_keys):
            info['role'] = 'seedvr2_vae'
        elif has_dit_keys:
            info['role'] = 'seedvr2_dit'
            if total_params >= 4_500_000_000 or len(block_indices) >= 35:
                info['param_tier'] = '7b'
            elif total_params >= 1_200_000_000 or len(block_indices) >= 24:
                info['param_tier'] = '3b'
        elif has_spandrel_keys and (not has_5d_conv):
            info['role'] = 'spandrel'
        _SEEDVR2_HEADER_CACHE[ckey] = dict(info)
        return info
    except Exception:
        return info


def _find_local_seedvr2_vae_header_first(models_root: Path = None) -> tuple:
    from .engine_ez_10_cinematrix_civitai_controller import _find_local_asset_full_path
    (vae_rel, vae_full_p) = _find_local_asset_full_path('ema_vae_fp16.safetensors', 'SEEDVR2')
    if vae_full_p and os.path.isfile(vae_full_p):
        return (vae_rel, vae_full_p)
    scan_dirs = []
    try:
        if 'SEEDVR2' in folder_paths.folder_names_and_paths:
            for p_str in folder_paths.get_folder_paths('SEEDVR2'):
                if p_str:
                    scan_dirs.append(Path(p_str))
        root_p = models_root or Path(getattr(folder_paths, 'models_dir', Path.cwd() / 'models'))
        for sub_n in ('SEEDVR2', 'seedvr2'):
            cand_d = root_p / sub_n
            if cand_d not in scan_dirs:
                scan_dirs.append(cand_d)
        for s_dir in scan_dirs:
            if not s_dir.is_dir():
                continue
            for fp in sorted(s_dir.iterdir()):
                if not fp.is_file() or not fp.name.lower().endswith(('.safetensors', '.sft')):
                    continue
                if _inspect_seedvr2_safetensors_header(str(fp)).get('role') == 'seedvr2_vae':
                    return (fp.name, str(fp))
    except Exception as _ez_diag_err:
        _ez_diag_warn('_find_local_seedvr2_vae_header_first:373', _ez_diag_err)
    return ('', '')


def list_dynamic_upscale_models():
    try:
        from .engine_ez_10_cinematrix_civitai_controller import _ensure_seedvr2_and_rife_folder_paths
        _ensure_seedvr2_and_rife_folder_paths()
    except Exception as _ez_diag_err:
        _ez_diag_warn('list_dynamic_upscale_models:382', _ez_diag_err)
    spandrel_models = folder_paths.get_filename_list('upscale_models') if 'upscale_models' in folder_paths.folder_names_and_paths else []
    cleaned_spandrel = sorted(set(spandrel_models))
    curated_seedvr2 = [
        'SEEDVR2/Auto_Optimal_Safetensors ★ [Auto-Val efter GPU VRAM]',
        'SEEDVR2/seedvr2_ema_3b_fp8_e4m3fn.safetensors ★ [16GB Optimal]',
        'SEEDVR2/seedvr2_ema_7b_fp8_e4m3fn.safetensors [24GB+ / BlockSwap]',
        'SEEDVR2/seedvr2_ema_7b_fp16.safetensors [48GB+ Master]',
    ]
    canonical_sft_set = {
        'seedvr2_ema_3b_fp8_e4m3fn.safetensors',
        'seedvr2_ema_7b_fp8_e4m3fn.safetensors',
        'seedvr2_ema_7b_fp16.safetensors',
        'ema_vae_fp16.safetensors',
        'seedvr2_ema_vae_fp16.safetensors',
    }
    extra_local_sft = []
    explicit_local_gguf = []
    try:
        models_root = Path(getattr(folder_paths, 'models_dir', Path.cwd() / 'models'))
        scan_dirs = []
        if 'SEEDVR2' in folder_paths.folder_names_and_paths:
            for p_str in folder_paths.get_folder_paths('SEEDVR2'):
                if p_str:
                    scan_dirs.append(Path(p_str))
        for sub_n in ('SEEDVR2', 'seedvr2'):
            cand_d = models_root / sub_n
            if cand_d not in scan_dirs:
                scan_dirs.append(cand_d)
        seen_fn = set()
        for s_dir in scan_dirs:
            if not s_dir.is_dir():
                continue
            for fp in sorted(s_dir.iterdir()):
                if not fp.is_file():
                    continue
                fn_low = fp.name.lower()
                if fn_low in seen_fn or fn_low in canonical_sft_set:
                    continue
                if fn_low.endswith(('.safetensors', '.sft')):
                    hdr = _inspect_seedvr2_safetensors_header(str(fp))
                    if hdr.get('role') == 'seedvr2_vae':
                        continue
                    if hdr.get('role') == 'unknown' and 'vae' in fn_low:
                        continue
                    seen_fn.add(fn_low)
                    extra_local_sft.append(f'SEEDVR2/{fp.name}')
                elif fn_low.endswith('.gguf'):
                    if 'vae' in fn_low:
                        continue
                    seen_fn.add(fn_low)
                    explicit_local_gguf.append(f'SEEDVR2/{fp.name} [Explicit GGUF]')
    except Exception as _ez_diag_err:
        _ez_diag_warn('list_dynamic_upscale_models:435', _ez_diag_err)
    return ['None'] + curated_seedvr2 + extra_local_sft + cleaned_spandrel + explicit_local_gguf

def list_dynamic_1x_detailer_models():
    models = folder_paths.get_filename_list('upscale_models') if 'upscale_models' in folder_paths.folder_names_and_paths else []
    cleaned = sorted(set(models))
    pref = [m for m in cleaned if ('1x' in m.lower() or 'skin' in m.lower() or 'detail' in m.lower())]
    rest = [m for m in cleaned if m not in pref]
    return ['None'] + pref + rest if cleaned else ['None']

def list_dynamic_rife_models():
    found = ['Optical_Flow_PyTorch_GridSample (Self-Contained)', 'rife49.pth', 'rife47.pth']
    try:
        base_m = Path(folder_paths.models_dir)
        for sub_d in ('rife', 'vfi', 'frame_interpolation'):
            cand_d = base_m / sub_d
            if cand_d.exists():
                for pth in cand_d.rglob('*.pth'):
                    if pth.name not in found:
                        found.append(pth.name)
    except Exception as _ez_diag_err:
        _ez_diag_warn('list_dynamic_rife_models:456', _ez_diag_err)
    return found

def _resolve_vault_frame_rate(frame_rate_sel, custom_frame_rate: float=24.0) -> float:
    import re
    if isinstance(frame_rate_sel, (int, float)):
        return max(1.0, min(240.0, float(frame_rate_sel)))
    s = str(frame_rate_sel or '').strip()
    if 'custom' in s.lower():
        return max(1.0, min(240.0, float(custom_frame_rate or 24.0)))
    m = re.match('^\\s*([0-9]+(?:\\.[0-9]+)?)', s)
    if m:
        return max(1.0, min(240.0, float(m.group(1))))
    return max(1.0, min(240.0, float(custom_frame_rate or 24.0)))

def _resolve_vault_quality_crf(quality_sel, custom_quality_crf: int=18) -> int:
    import re
    if isinstance(quality_sel, (int, float)):
        return max(0, min(51, int(round(float(quality_sel)))))
    s = str(quality_sel or '').strip()
    if 'custom' in s.lower():
        return max(0, min(51, int(round(float(custom_quality_crf if custom_quality_crf is not None else 18)))))
    m = re.search('CRF\\s*([0-9]+)', s, re.IGNORECASE) or re.match('^\\s*([0-9]+)\\s*$', s)
    if m:
        return max(0, min(51, int(m.group(1))))
    return max(0, min(51, int(round(float(custom_quality_crf if custom_quality_crf is not None else 18)))))

def _resolve_ffmpeg_binary() -> str:
    sys_ff = shutil.which('ffmpeg')
    if sys_ff:
        return sys_ff
    try:
        import imageio_ffmpeg
        ff_exe = imageio_ffmpeg.get_ffmpeg_exe()
        if ff_exe and os.path.exists(ff_exe):
            return ff_exe
    except Exception as _ez_diag_err:
        _ez_diag_warn('_resolve_ffmpeg_binary:493', _ez_diag_err)
    search_bases = list(Path(__file__).resolve().parents)
    try:
        base_p = Path(folder_paths.base_path)
        search_bases = [base_p, base_p.parent] + search_bases
    except Exception as _ez_diag_err:
        _ez_diag_warn('_resolve_ffmpeg_binary:499', _ez_diag_err)
    for parent in search_bases:
        for cand in (
            parent / 'ffmpeg.exe',
            parent / 'ffmpeg' / 'bin' / 'ffmpeg.exe',
            parent / 'python_embeded' / 'Scripts' / 'ffmpeg.exe',
            parent / 'python_embedded' / 'Scripts' / 'ffmpeg.exe',
            parent / 'python_embeded' / 'Library' / 'bin' / 'ffmpeg.exe',
            parent / 'python_embedded' / 'Library' / 'bin' / 'ffmpeg.exe',
        ):
            if cand.exists():
                return str(cand)
    return ''

def _vault_gaussian_blur_2d(tensor_bchw: torch.Tensor, radius: float) -> torch.Tensor:
    if radius <= 0.05:
        return tensor_bchw.clone()
    import torch.nn.functional as F
    k_size = max(3, int(2 * int(3.0 * float(radius) + 0.5) + 1))
    sigma = max(0.1, float(radius))
    coords = torch.arange(k_size, dtype=tensor_bchw.dtype, device=tensor_bchw.device) - (k_size - 1) * 0.5
    k_1d = torch.exp(-coords ** 2 / (2.0 * sigma * sigma))
    k_1d = k_1d / k_1d.sum()
    ch = int(tensor_bchw.shape[1])
    k_horiz = k_1d.view(1, 1, 1, k_size).expand(ch, 1, 1, k_size).contiguous()
    k_vert = k_1d.view(1, 1, k_size, 1).expand(ch, 1, k_size, 1).contiguous()
    pad = k_size // 2
    padded_h = F.pad(tensor_bchw, (pad, pad, 0, 0), mode='reflect')
    blurred_h = F.conv2d(padded_h, k_horiz, groups=ch)
    padded_v = F.pad(blurred_h, (0, 0, pad, pad), mode='reflect')
    return F.conv2d(padded_v, k_vert, groups=ch)

def _vault_capsule_sdf_2d(grid_y: torch.Tensor, grid_x: torch.Tensor, y1: float, x1: float, y2: float, x2: float, radius: float) -> torch.Tensor:
    vy = float(y2 - y1)
    vx = float(x2 - x1)
    seg_len_sq = max(1e-06, vy * vy + vx * vx)
    t_proj = torch.clamp(((grid_y - float(y1)) * vy + (grid_x - float(x1)) * vx) / seg_len_sq, 0.0, 1.0)
    proj_y = float(y1) + t_proj * vy
    proj_x = float(x1) + t_proj * vx
    dist = torch.sqrt((grid_y - proj_y) ** 2 + (grid_x - proj_x) ** 2 + 1e-06)
    rad = max(2.0, float(radius))
    return torch.clamp(1.0 - torch.clamp((dist - rad * 0.65) / (rad * 0.75), 0.0, 1.0), 0.0, 1.0)

def _compute_vault_anatomy_zones(bchw: torch.Tensor, dock_cfg: dict=None, use_keypoint_detector: bool=False):
    import torch.nn.functional as F
    cfg = dict(dock_cfg) if isinstance(dock_cfg, dict) else {}
    (b_sz, _, h, w) = bchw.shape
    dev = bchw.device
    sens = float(cfg.get('detection_sensitivity', 0.45))
    feather_r = max(1.0, min(6.0, float(cfg.get('mask_feather_radius', 5.0))))
    (r_ch, g_ch, b_ch) = (bchw[:, 0:1], bchw[:, 1:2], bchw[:, 2:3])
    y_luma = 0.299 * r_ch + 0.587 * g_ch + 0.114 * b_ch
    cr = (r_ch - y_luma) * 0.713 + 0.5
    cb = (b_ch - y_luma) * 0.564 + 0.5
    tol = max(0.08, 0.22 - 0.12 * sens)
    human_skin = torch.exp(-(((cr - 0.575) / tol) ** 2 + ((cb - 0.435) / tol) ** 2))
    crimson_orc_skin = torch.exp(-(((cr - 0.655) / (tol * 1.45)) ** 2 + ((cb - 0.445) / (tol * 1.35)) ** 2)) * torch.clamp((r_ch - g_ch) * 2.4 + 0.25, 0.0, 1.0)
    orc_olive_skin = torch.exp(-(((cr - 0.465) / (tol * 1.25)) ** 2 + ((cb - 0.445) / (tol * 1.25)) ** 2)) * torch.clamp((g_ch - b_ch) * 2.5 + 0.35, 0.0, 1.0)
    fantasy_cool_skin = torch.exp(-(((cr - 0.48) / (tol * 1.3)) ** 2 + ((cb - 0.56) / (tol * 1.3)) ** 2))
    skin_chroma = torch.maximum(torch.maximum(human_skin, crimson_orc_skin * 0.96), torch.maximum(orc_olive_skin * 0.9, fantasy_cool_skin * 0.85))
    midtone = 1.0 - torch.clamp(torch.abs(y_luma - 0.52) * 1.45, 0.0, 0.85)
    base_skin = torch.clamp(0.72 * skin_chroma + 0.28 * midtone, 0.0, 1.0)
    gx = F.pad(y_luma[:, :, :, 1:] - y_luma[:, :, :, :-1], (0, 1, 0, 0))
    gy = F.pad(y_luma[:, :, 1:, :] - y_luma[:, :, :-1, :], (0, 0, 0, 1))
    grad_mag = torch.clamp(torch.sqrt(gx * gx + gy * gy + 1e-06) * 4.5, 0.0, 1.0)
    specular_eye = torch.clamp((y_luma - 0.78) * 4.0, 0.0, 1.0) * grad_mag
    ny = torch.arange(h, dtype=torch.float32, device=dev).view(1, 1, h, 1).expand(b_sz, 1, h, w) / float(max(1, h))
    nx = torch.arange(w, dtype=torch.float32, device=dev).view(1, 1, 1, w).expand(b_sz, 1, h, w) / float(max(1, w))
    fg_skin = torch.clamp(base_skin * (0.65 + 0.35 * grad_mag), 0.0, 1.0)
    face_m = torch.zeros((b_sz, 1, h, w), dtype=torch.float32, device=dev)
    eyes_m = torch.zeros((b_sz, 1, h, w), dtype=torch.float32, device=dev)
    mouth_m = torch.zeros((b_sz, 1, h, w), dtype=torch.float32, device=dev)
    torso_m = torch.zeros((b_sz, 1, h, w), dtype=torch.float32, device=dev)
    pelvic_m = torch.zeros((b_sz, 1, h, w), dtype=torch.float32, device=dev)
    hands_m = torch.zeros((b_sz, 1, h, w), dtype=torch.float32, device=dev)
    feet_m = torch.zeros((b_sz, 1, h, w), dtype=torch.float32, device=dev)
    kps_found = False
    if use_keypoint_detector:
        try:
            _ensure_portable_vault_torch_hub()
            import torchvision
            detector = _VAULT_KEYPOINT_CACHE.get('detector')
            if detector is None:
                weights = torchvision.models.detection.KeypointRCNN_ResNet50_FPN_Weights.DEFAULT
                detector = torchvision.models.detection.keypointrcnn_resnet50_fpn(weights=weights)
                detector.eval()
                _VAULT_KEYPOINT_CACHE['detector'] = detector
            detector = detector.to(device=dev)
            det_scale = min(1.0, 384.0 / float(max(h, w, 1)))
            nh = max(64, int(round(h * det_scale)))
            nw = max(64, int(round(w * det_scale)))
            small_bchw = F.interpolate(bchw.clamp(0.0, 1.0), size=(nh, nw), mode='bilinear', align_corners=False) if det_scale < 0.999 else bchw.clamp(0.0, 1.0)
            preds_all = []
            with torch.no_grad():
                for f_s in range(0, b_sz, 4):
                    f_e = min(b_sz, f_s + 4)
                    preds_all.extend(detector([small_bchw[i] for i in range(f_s, f_e)]))
            min_sc = max(0.18, 0.55 - 0.45 * sens)
            gy_1 = torch.arange(h, dtype=torch.float32, device=dev).view(1, 1, h, 1).expand(1, 1, h, w)
            gx_1 = torch.arange(w, dtype=torch.float32, device=dev).view(1, 1, 1, w).expand(1, 1, h, w)
            scale_r = max(12.0, min(float(h), float(w)) * 0.055)
            last_valid_kps = None
            for (f_idx, pred_f) in enumerate(preds_all):
                frame_kps = []
                if isinstance(pred_f, dict) and ('keypoints' in pred_f) and (pred_f['keypoints'].shape[0] > 0):
                    scores = pred_f['scores']
                    kps_tensor = pred_f['keypoints']
                    for p_i in range(min(4, int(kps_tensor.shape[0]))):
                        if scores.numel() > p_i and float(scores[p_i].item()) < min_sc and p_i > 0:
                            continue
                        if scores.numel() > 0 and float(scores[0].item()) < 0.18:
                            break
                        kp_np = kps_tensor[p_i].detach().cpu().numpy().copy()
                        if kp_np.shape[0] >= 17:
                            kp_np[:, 0] = kp_np[:, 0] / det_scale
                            kp_np[:, 1] = kp_np[:, 1] / det_scale
                            frame_kps.append(kp_np)
                if frame_kps:
                    last_valid_kps = frame_kps
                elif last_valid_kps is not None:
                    frame_kps = last_valid_kps
                if frame_kps:
                    kps_found = True
                    f_m1 = torch.zeros((1, 1, h, w), dtype=torch.float32, device=dev)
                    e_m1 = torch.zeros((1, 1, h, w), dtype=torch.float32, device=dev)
                    m_m1 = torch.zeros((1, 1, h, w), dtype=torch.float32, device=dev)
                    t_m1 = torch.zeros((1, 1, h, w), dtype=torch.float32, device=dev)
                    p_m1 = torch.zeros((1, 1, h, w), dtype=torch.float32, device=dev)
                    h_m1 = torch.zeros((1, 1, h, w), dtype=torch.float32, device=dev)
                    ft_m1 = torch.zeros((1, 1, h, w), dtype=torch.float32, device=dev)
                    for kp_np in frame_kps:
                        neck_y = (kp_np[5][1] + kp_np[6][1]) * 0.5
                        neck_x = (kp_np[5][0] + kp_np[6][0]) * 0.5
                        f_cap = _vault_capsule_sdf_2d(gy_1, gx_1, kp_np[0][1], kp_np[0][0], neck_y, neck_x, scale_r * 1.35)
                        e_cap = torch.clamp(_vault_capsule_sdf_2d(gy_1, gx_1, kp_np[1][1], kp_np[1][0], kp_np[2][1], kp_np[2][0], scale_r * 0.55), 0.0, 1.0)
                        m_y1 = kp_np[0][1] + (neck_y - kp_np[0][1]) * 0.22
                        m_x1 = kp_np[0][0] + (neck_x - kp_np[0][0]) * 0.22
                        m_y2 = kp_np[0][1] + (neck_y - kp_np[0][1]) * 0.68
                        m_x2 = kp_np[0][0] + (neck_x - kp_np[0][0]) * 0.68
                        m_cap = torch.clamp(_vault_capsule_sdf_2d(gy_1, gx_1, m_y1, m_x1, m_y2, m_x2, scale_r * 0.78), 0.0, 1.0)
                        t_cap = _vault_capsule_sdf_2d(gy_1, gx_1, neck_y, neck_x, (kp_np[11][1] + kp_np[12][1]) * 0.5, (kp_np[11][0] + kp_np[12][0]) * 0.5, scale_r * 1.85)
                        p_cap = _vault_capsule_sdf_2d(gy_1, gx_1, kp_np[11][1], kp_np[11][0], kp_np[12][1], kp_np[12][0], scale_r * 1.55)
                        h_cap = torch.clamp(_vault_capsule_sdf_2d(gy_1, gx_1, kp_np[7][1], kp_np[7][0], kp_np[9][1], kp_np[9][0], scale_r * 0.95) + _vault_capsule_sdf_2d(gy_1, gx_1, kp_np[8][1], kp_np[8][0], kp_np[10][1], kp_np[10][0], scale_r * 0.95), 0.0, 1.0)
                        ft_cap = torch.clamp(_vault_capsule_sdf_2d(gy_1, gx_1, kp_np[13][1], kp_np[13][0], kp_np[15][1], kp_np[15][0], scale_r * 1.05) + _vault_capsule_sdf_2d(gy_1, gx_1, kp_np[14][1], kp_np[14][0], kp_np[16][1], kp_np[16][0], scale_r * 1.05), 0.0, 1.0)
                        f_m1 = torch.maximum(f_m1, f_cap)
                        e_m1 = torch.maximum(e_m1, e_cap)
                        m_m1 = torch.maximum(m_m1, m_cap)
                        t_m1 = torch.maximum(t_m1, t_cap)
                        p_m1 = torch.maximum(p_m1, p_cap)
                        h_m1 = torch.maximum(h_m1, h_cap)
                        ft_m1 = torch.maximum(ft_m1, ft_cap)
                    face_m[f_idx:f_idx + 1] = _vault_gaussian_blur_2d(f_m1, feather_r * 0.4)
                    eyes_m[f_idx:f_idx + 1] = _vault_gaussian_blur_2d(e_m1, max(1.0, feather_r * 0.2))
                    mouth_m[f_idx:f_idx + 1] = _vault_gaussian_blur_2d(m_m1, max(1.0, feather_r * 0.22))
                    torso_m[f_idx:f_idx + 1] = _vault_gaussian_blur_2d(t_m1, feather_r * 0.45)
                    pelvic_m[f_idx:f_idx + 1] = _vault_gaussian_blur_2d(p_m1, feather_r * 0.45)
                    hands_m[f_idx:f_idx + 1] = _vault_gaussian_blur_2d(h_m1, feather_r * 0.35)
                    feet_m[f_idx:f_idx + 1] = _vault_gaussian_blur_2d(ft_m1, feather_r * 0.35)
            if kps_found:
                skin_gate = torch.clamp(base_skin * 0.85 + grad_mag * 0.25, 0.20, 1.0)
                face_m = torch.clamp(face_m * skin_gate, 0.0, 1.0)
                torso_m = torch.clamp(torso_m * skin_gate, 0.0, 1.0)
                pelvic_m = torch.clamp(pelvic_m * skin_gate, 0.0, 1.0)
                hands_m = torch.clamp(hands_m * skin_gate, 0.0, 1.0)
                feet_m = torch.clamp(feet_m * skin_gate, 0.0, 1.0)
                base_skin = torch.clamp(base_skin + 0.55 * torch.clamp(face_m + torso_m + pelvic_m + hands_m + feet_m, 0.0, 1.0), 0.0, 1.0)
            detector.to(device='cpu')
        except Exception as _ez_diag_err:
            _ez_diag_warn('_compute_vault_anatomy_zones:667', _ez_diag_err)
    if not kps_found:
        w_sum = torch.clamp(fg_skin.sum(dim=(-2, -1), keepdim=True), min=1e-05)
        cx_s = (fg_skin * nx).sum(dim=(-2, -1), keepdim=True) / w_sum
        cy_s = (fg_skin * ny).sum(dim=(-2, -1), keepdim=True) / w_sum
        face_m = _vault_gaussian_blur_2d(fg_skin * torch.exp(-(((ny - torch.clamp(cy_s - 0.22, 0.08, 0.85)) / 0.15) ** 2 + ((nx - cx_s) / 0.24) ** 2)), feather_r * 0.5)
        eyes_m = _vault_gaussian_blur_2d(torch.clamp(face_m * (0.55 * grad_mag + 0.45 * specular_eye) * 2.2, 0.0, 1.0), max(1.0, feather_r * 0.25))
        mouth_raw = face_m * torch.exp(-(((ny - torch.clamp(cy_s - 0.14, 0.10, 0.88)) / 0.075) ** 2 + ((nx - cx_s) / 0.12) ** 2)) * (0.55 * grad_mag + 0.45 * specular_eye)
        mouth_peak = torch.clamp(mouth_raw.amax(dim=(-2, -1), keepdim=True), min=0.12)
        mouth_m = _vault_gaussian_blur_2d(torch.clamp(mouth_raw / mouth_peak, 0.0, 1.0), max(1.0, feather_r * 0.22))
        torso_m = _vault_gaussian_blur_2d(fg_skin * torch.exp(-(((ny - cy_s) / 0.18) ** 2 + ((nx - cx_s) / 0.26) ** 2)), feather_r * 0.65)
        pelvic_m = _vault_gaussian_blur_2d(fg_skin * torch.exp(-(((ny - torch.clamp(cy_s + 0.22, 0.15, 0.92)) / 0.15) ** 2 + ((nx - cx_s) / 0.23) ** 2)), feather_r * 0.6)
        hands_m = _vault_gaussian_blur_2d(fg_skin * torch.clamp(grad_mag * 1.35, 0.2, 1.0) * (1.0 - 0.65 * face_m), feather_r * 0.45)
        feet_m = _vault_gaussian_blur_2d(fg_skin * torch.exp(-((ny - torch.clamp(cy_s + 0.42, 0.25, 0.96)) / 0.11) ** 2), feather_r * 0.45)
    contour_shield = torch.clamp(grad_mag * (0.65 * hands_m + 0.75 * pelvic_m + 0.6 * feet_m + 0.85 * eyes_m + 0.92 * mouth_m), 0.0, 1.0)
    return {'base_skin': base_skin, 'face': face_m, 'eyes': eyes_m, 'mouth': mouth_m, 'hands': hands_m, 'torso': torso_m, 'pelvic': pelvic_m, 'feet': feet_m, 'contour_shield': contour_shield}

def _render_vault_anatomy_preview(bchw_first: torch.Tensor, zones_first: dict) -> torch.Tensor:
    dim_bg = bchw_first * 0.32
    r = dim_bg[:, 0:1] + 0.05 * zones_first['face'] + 0.1 * zones_first['hands'] + 0.92 * zones_first['torso'] + 0.96 * zones_first['pelvic'] + 0.66 * zones_first['feet'] + 0.95 * zones_first['eyes']
    g = dim_bg[:, 1:2] + 0.94 * zones_first['face'] + 0.82 * zones_first['hands'] + 0.28 * zones_first['torso'] + 0.62 * zones_first['pelvic'] + 0.33 * zones_first['feet'] + 0.98 * zones_first['eyes']
    b = dim_bg[:, 2:3] + 0.98 * zones_first['face'] + 0.5 * zones_first['hands'] + 0.6 * zones_first['torso'] + 0.08 * zones_first['pelvic'] + 0.96 * zones_first['feet'] + 0.98 * zones_first['eyes']
    overlay = torch.cat([r, g, b], dim=1)
    return torch.clamp(overlay.permute(0, 2, 3, 1).contiguous().detach().cpu(), 0.0, 1.0)

def _purge_vault_vram_and_ram() -> None:
    loaded_list = getattr(comfy.model_management, 'current_loaded_models', None)
    if isinstance(loaded_list, list):
        while len(loaded_list) > 0:
            lm = loaded_list.pop()
            try:
                lm.currently_used = False
                lm.model_unload()
            except Exception as _ez_diag_err:
                _ez_diag_warn('_purge_vault_vram_and_ram:701', _ez_diag_err)
    if hasattr(comfy.model_management, 'unload_all_models'):
        comfy.model_management.unload_all_models()
    if hasattr(comfy.model_management, 'soft_empty_cache'):
        comfy.model_management.soft_empty_cache()
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()


class _EZVaultFrameStore:
    """Bounded-RAM frame container backed by pre-allocated RAM tensor for short clips or NVMe np.memmap for long streams."""

    def __init__(self, capacity_frames: int, height: int, width: int, channels: int = 3, use_16bit: bool = False, ram_budget_bytes: int = 1_100_000_000):
        self.capacity = max(1, int(capacity_frames))
        self.h = max(1, int(height))
        self.w = max(1, int(width))
        self.c = max(1, int(channels))
        self.count = 0
        self.ndim = 4
        self._tensor = None
        self._mm = None
        self._mmap_path = None
        self._scale_max = 1.0
        self._writes_since_flush = 0
        self.is_disk_backed = False
        fp32_bytes = int(self.capacity) * int(self.h) * int(self.w) * int(self.c) * 4
        if fp32_bytes <= int(ram_budget_bytes):
            try:
                self._tensor = torch.empty((self.capacity, self.h, self.w, self.c), dtype=torch.float32, device='cpu')
                return
            except Exception:
                self._tensor = None
        cand_dirs = []
        for getter_name in ('get_temp_directory', 'get_output_directory'):
            getter = getattr(folder_paths, getter_name, None)
            if callable(getter):
                try:
                    p = Path(getter())
                    p.mkdir(parents=True, exist_ok=True)
                    free_b = int(shutil.disk_usage(str(p)).free)
                    cand_dirs.append((free_b, p))
                except Exception as _ez_diag_err:
                    _ez_diag_warn('__init__:744', _ez_diag_err)
        if not cand_dirs:
            fallback_p = Path.cwd()
            cand_dirs.append((0, fallback_p))
        cand_dirs.sort(key=lambda item: item[0], reverse=True)
        best_free, best_dir = cand_dirs[0]
        u16_bytes = int(self.capacity) * int(self.h) * int(self.w) * int(self.c) * 2
        use_u16 = bool(use_16bit and (best_free == 0 or best_free >= int(u16_bytes * 1.35)))
        mm_dtype = np.uint16 if use_u16 else np.uint8
        self._scale_max = 65535.0 if use_u16 else 255.0
        stamp = f'{os.getpid()}_{id(self)}_{int(datetime.now().timestamp() * 1000)}'
        self._mmap_path = best_dir / f'.ez_vault_stream_{stamp}.mmap'
        self._mm = np.memmap(str(self._mmap_path), dtype=mm_dtype, mode='w+', shape=(self.capacity, self.h, self.w, self.c))
        self.is_disk_backed = True

    @property
    def shape(self) -> tuple:
        return (int(self.count), int(self.h), int(self.w), int(self.c))

    def __len__(self) -> int:
        return int(self.count)

    def read_float(self, start: int, end: int) -> torch.Tensor:
        s_i = max(0, min(int(self.count), int(start)))
        e_i = max(s_i, min(int(self.count), int(end)))
        if e_i <= s_i:
            return torch.zeros((0, self.h, self.w, self.c), dtype=torch.float32)
        if self._tensor is not None:
            return self._tensor[s_i:e_i, :, :, :self.c].clone()
        arr_copy = np.array(self._mm[s_i:e_i, :, :, :self.c], copy=True)
        return torch.from_numpy(arr_copy).to(dtype=torch.float32).div_(float(self._scale_max))

    def read_u8_numpy(self, start: int, end: int, even_h: int = 0, even_w: int = 0) -> np.ndarray:
        s_i = max(0, min(int(self.count), int(start)))
        e_i = max(s_i, min(int(self.count), int(end)))
        eh = int(even_h) if int(even_h) > 0 else self.h
        ew = int(even_w) if int(even_w) > 0 else self.w
        if e_i <= s_i:
            return np.zeros((0, eh, ew, 3), dtype=np.uint8)
        if self._tensor is not None:
            sub = self._tensor[s_i:e_i, :eh, :ew, :3]
            return (sub * 255.0).clamp(0.0, 255.0).to(torch.uint8).contiguous().numpy()
        raw_view = self._mm[s_i:e_i, :eh, :ew, :3]
        if raw_view.dtype == np.uint8:
            return np.ascontiguousarray(raw_view)
        scaled = np.clip(np.rint(raw_view.astype(np.float32) * (255.0 / float(self._scale_max))), 0.0, 255.0)
        return np.ascontiguousarray(scaled.astype(np.uint8))

    def _grow_capacity_if_needed(self, required_end: int) -> None:
        req = int(required_end)
        if req <= self.capacity:
            return
        new_cap = max(req, int(self.capacity * 1.25) + 16)
        if self._tensor is not None:
            new_t = torch.empty((new_cap, self.h, self.w, self.c), dtype=torch.float32, device='cpu')
            if self.count > 0:
                new_t[:self.count].copy_(self._tensor[:self.count])
            self._tensor = new_t
            self.capacity = new_cap
            return
        if self._mm is not None and self._mmap_path is not None:
            mm_dt = self._mm.dtype
            self._mm.flush()
            raw_mm = getattr(self._mm, '_mmap', None)
            if raw_mm is not None:
                try:
                    raw_mm.close()
                except Exception:
                    pass
            self._mm = None
            gc.collect()
            byte_sz = int(new_cap) * int(self.h) * int(self.w) * int(self.c) * int(np.dtype(mm_dt).itemsize)
            with open(str(self._mmap_path), 'r+b') as fh:
                fh.truncate(byte_sz)
            self._mm = np.memmap(str(self._mmap_path), dtype=mm_dt, mode='r+', shape=(new_cap, self.h, self.w, self.c))
            self.capacity = new_cap

    def write_float(self, start: int, frames_t: torch.Tensor) -> None:
        if not isinstance(frames_t, torch.Tensor) or frames_t.ndim != 4 or int(frames_t.shape[0]) == 0:
            return
        s_i = max(0, int(start))
        b_n = int(frames_t.shape[0])
        e_i = s_i + b_n
        self._grow_capacity_if_needed(e_i)
        src_cpu = torch.clamp(frames_t[:, :self.h, :self.w, :self.c].detach().cpu().float(), 0.0, 1.0)
        if self._tensor is not None:
            self._tensor[s_i:e_i, :, :, :self.c].copy_(src_cpu)
        else:
            if self._scale_max <= 255.5:
                q_np = (src_cpu * 255.0 + 0.5).clamp(0.0, 255.0).to(torch.uint8).contiguous().numpy()
            else:
                q_np = (src_cpu * 65535.0 + 0.5).clamp(0.0, 65535.0).to(torch.int32).numpy().astype(np.uint16)
            self._mm[s_i:e_i, :, :, :self.c] = q_np
            self._writes_since_flush += b_n
            if self._writes_since_flush >= 256:
                try:
                    self._mm.flush()
                except Exception as _ez_diag_err:
                    _ez_diag_warn('write_float:842', _ez_diag_err)
                self._writes_since_flush = 0
        if e_i > self.count:
            self.count = e_i

    def append_seam_segment(self, next_frames: torch.Tensor, overlap_px: int, is_hard_cut: bool = False, max_blend_frames: int = 3) -> int:
        if not isinstance(next_frames, torch.Tensor) or next_frames.ndim != 4 or int(next_frames.shape[0]) == 0:
            return -1
        if self.count == 0:
            self.write_float(0, next_frames)
            return -1
        req_ov = max(0, int(overlap_px or 0))
        if is_hard_cut:
            cut_trim = min(req_ov, max(0, int(next_frames.shape[0]) - 1)) if req_ov > 0 else 0
            cut_idx = max(0, int(self.count) - 1)
            rem = next_frames[cut_trim:]
            if int(rem.shape[0]) > 0:
                self.write_float(self.count, rem)
            return cut_idx
        if req_ov == 0:
            self.write_float(self.count, next_frames[:, :, :, :self.c].detach().cpu().float())
            return -1
        if int(next_frames.shape[0]) == 1:
            return -1
        ov = min(req_ov, int(self.count), int(next_frames.shape[0]))
        tail_ref_n = min(max(4, ov), int(self.count))
        prev_tail = self.read_float(self.count - tail_ref_n, self.count)
        f_prev_ov = prev_tail[-ov:].float()
        f_next_ov = next_frames[:ov, :, :, :self.c].detach().cpu().float()
        next_rest = next_frames[ov:, :, :, :self.c].detach().cpu().float()
        try:
            ref_p = prev_tail[-min(4, int(prev_tail.shape[0])):, :, :, :3].mean(dim=0, keepdim=True)
            ref_n = next_frames[:min(4, int(next_frames.shape[0])), :, :, :3].detach().cpu().float().mean(dim=0, keepdim=True)
            seam_luma_gap = float((ref_p - ref_n).abs().mean().item())
            if seam_luma_gap >= 0.145:
                if int(next_rest.shape[0]) > 0:
                    self.write_float(self.count, next_rest)
                return -1
            p_mean = ref_p.mean(dim=(1, 2), keepdim=True)
            p_std = torch.clamp(ref_p.std(dim=(1, 2), keepdim=True), min=1e-04)
            n_mean = ref_n.mean(dim=(1, 2), keepdim=True)
            n_std = torch.clamp(ref_n.std(dim=(1, 2), keepdim=True), min=1e-04)
            gain_c = torch.clamp(p_std / n_std, 0.90, 1.10)
            mean_shift = torch.clamp(p_mean - n_mean, -0.045, 0.045)
            f_next_matched = torch.clamp((f_next_ov[:, :, :, :3] - n_mean) * gain_c + (n_mean + mean_shift), 0.0, 1.0)
            f_next_ov = f_next_ov.clone()
            f_next_ov[:, :, :, :3] = torch.lerp(f_next_ov[:, :, :, :3], f_next_matched, 0.55)
            if int(next_rest.shape[0]) > 0:
                fade_len = min(14, int(next_rest.shape[0]))
                sub_r = next_rest[:fade_len, :, :, :3]
                r_matched = torch.clamp((sub_r - n_mean) * gain_c + (n_mean + mean_shift), 0.0, 1.0)
                lin_f = torch.linspace(0.0, 1.0, steps=fade_len, dtype=torch.float32).view(fade_len, 1, 1, 1)
                fade_w = 0.42 * (0.5 + 0.5 * torch.cos(lin_f * math.pi))
                next_rest = next_rest.clone()
                next_rest[:fade_len, :, :, :3] = torch.lerp(sub_r, r_matched, fade_w)
        except Exception as _ez_diag_err:
            _ez_diag_warn('append_seam_segment:898', _ez_diag_err)
        # Short RGB crossfade strictly over the final b (default 3) frames of the overlap:
        # hides 3D-VAE future-context RGB shift (~1.1-1.3 steps) without ghosting on fast motion.
        b_len = min(max(0, int(max_blend_frames if max_blend_frames is not None else 3)), ov)
        ov_pos = int(self.count) - ov
        if b_len > 0:
            alpha = torch.linspace(1.0, 0.0, steps=b_len + 2, dtype=torch.float32)[1:-1].view(b_len, 1, 1, 1)
            seam_tail_blend = torch.clamp(f_prev_ov[-b_len:] * alpha + f_next_ov[ov - b_len : ov] * (1.0 - alpha), 0.0, 1.0)
            if ov > b_len:
                # Keep crisp previous segment frames before the final b-frame crossfade window
                seam_ov = torch.cat([f_prev_ov[:ov - b_len], seam_tail_blend], dim=0)
            else:
                seam_ov = seam_tail_blend
        else:
            seam_ov = f_next_ov
        self.write_float(ov_pos, seam_ov)
        if int(next_rest.shape[0]) > 0:
            self.write_float(ov_pos + ov, next_rest)
        return -1

    def truncate(self, max_frames: int) -> None:
        if int(max_frames) >= 0 and int(max_frames) < self.count:
            self.count = int(max_frames)

    def to_output_tensor(self, max_return_bytes: int = 900_000_000) -> torch.Tensor:
        if self.count <= 0:
            return torch.zeros((1, self.h, self.w, 3), dtype=torch.float32)
        total_fp32_b = int(self.count) * int(self.h) * int(self.w) * 3 * 4
        if total_fp32_b <= int(max_return_bytes):
            if self._tensor is not None:
                return self._tensor[:self.count, :, :, :3].contiguous()
            return self.read_float(0, self.count)
        frame_b = max(1, int(self.h) * int(self.w) * 12)
        max_prev = max(8, min(48, int(max_return_bytes // frame_b)))
        idx_list = np.linspace(0, self.count - 1, num=min(self.count, max_prev), dtype=np.int64).tolist()
        prev_slices = [self.read_float(int(fi), int(fi) + 1) for fi in idx_list]
        print(
            f'[EZ-VAULT-MEMGUARD] 🛡️ Långfilmsström ({self.count} bildrutor) förseglad till disk — '
            f'returnerar {len(prev_slices)} representativa preview-rutor på video_frames-utgången för att skydda Windows RAM.'
        )
        return torch.cat(prev_slices, dim=0)

    def close(self) -> None:
        self._tensor = None
        if self._mm is not None:
            try:
                self._mm.flush()
            except Exception as _ez_diag_err:
                _ez_diag_warn('close:946', _ez_diag_err)
            raw_mm = getattr(self._mm, '_mmap', None)
            if raw_mm is not None:
                try:
                    raw_mm.close()
                except Exception:
                    pass
            self._mm = None
            gc.collect()
        if self._mmap_path is not None:
            try:
                if self._mmap_path.exists():
                    self._mmap_path.unlink()
            except Exception:
                pass
            self._mmap_path = None


def _vault_is_frame_container(obj) -> bool:
    return isinstance(obj, (torch.Tensor, _EZVaultFrameStore))


def _vault_frame_shape(obj) -> tuple:
    if isinstance(obj, _EZVaultFrameStore):
        return obj.shape
    if isinstance(obj, torch.Tensor) and obj.ndim == 4:
        return tuple(int(x) for x in obj.shape)
    return (0, 0, 0, 0)


def _vault_read_frames_float(obj, start: int, end: int) -> torch.Tensor:
    if isinstance(obj, _EZVaultFrameStore):
        return obj.read_float(start, end)
    return obj[int(start):int(end), :, :, :3].detach().cpu().float()


def _vault_write_frames_float(obj, start: int, batch_f32: torch.Tensor) -> None:
    if isinstance(obj, _EZVaultFrameStore):
        obj.write_float(start, batch_f32)
    elif isinstance(obj, torch.Tensor):
        b_n = int(batch_f32.shape[0])
        obj[int(start):int(start) + b_n, :, :, :3] = torch.clamp(batch_f32[:, :, :, :3].detach().cpu().to(dtype=obj.dtype), 0.0, 1.0)


def _upscale_lanczos_2x_microbatch(sub_cpu_bhwc: torch.Tensor, dev: torch.device) -> torch.Tensor:
    import torch.nn.functional as F
    (_, h_f, w_f, _) = sub_cpu_bhwc.shape
    target_h = int(h_f) * 2
    target_w = int(w_f) * 2
    sub_nchw = sub_cpu_bhwc[:, :, :, :3].movedim(-1, 1).contiguous()
    lanczos_nchw = comfy.utils.common_upscale(sub_nchw, target_w, target_h, 'lanczos', 'disabled').to(device=dev, dtype=torch.float32)
    src_dev = sub_nchw.to(device=dev, dtype=torch.float32)
    bilin_nchw = F.interpolate(src_dev, size=(target_h, target_w), mode='bilinear', align_corners=False)
    luma = 0.299 * lanczos_nchw[:, 0:1] + 0.587 * lanczos_nchw[:, 1:2] + 0.114 * lanczos_nchw[:, 2:3]
    gx = F.pad(luma[:, :, :, 1:] - luma[:, :, :, :-1], (0, 1, 0, 0))
    gy = F.pad(luma[:, :, 1:, :] - luma[:, :, :-1, :], (0, 0, 0, 1))
    grad_mag = torch.sqrt(gx * gx + gy * gy + 1e-06)
    edge_coh = torch.clamp(grad_mag * 6.5, 0.0, 1.0)
    local_min = -F.max_pool2d(-F.pad(bilin_nchw, (1, 1, 1, 1), mode='replicate'), kernel_size=3, stride=1)
    local_max = F.max_pool2d(F.pad(bilin_nchw, (1, 1, 1, 1), mode='replicate'), kernel_size=3, stride=1)
    clamped_lanczos = torch.clamp(lanczos_nchw, local_min - 0.015, local_max + 0.015)
    edge_dir_base = torch.lerp(lanczos_nchw, clamped_lanczos, edge_coh * 0.72)
    fine_blur = _vault_gaussian_blur_2d(edge_dir_base, 0.68)
    edge_unsharp = torch.clamp(edge_dir_base - fine_blur, -0.045, 0.045)
    sharpened = torch.clamp(edge_dir_base + edge_unsharp * (0.28 + 0.34 * edge_coh), 0.0, 1.0)
    return sharpened.movedim(1, -1).contiguous().detach().cpu()


def _apply_edge_directed_lanczos_2x(frames_bhwc, batch_step: int=8, tier_profile: dict=None):
    if not _vault_is_frame_container(frames_bhwc):
        return frames_bhwc
    (n_f, h_f, w_f, _) = _vault_frame_shape(frames_bhwc)
    if n_f < 1:
        return frames_bhwc
    target_h = int(h_f) * 2
    target_w = int(w_f) * 2
    dev = comfy.model_management.get_torch_device() if torch.cuda.is_available() else torch.device('cpu')
    step = max(1, min(8 if max(target_h, target_w) >= 2560 else 12, int(batch_step or 8)))
    try:
        from .engine_ez_01_cinematrix_canvas_ingest import _THERMAL_SENTINEL_CACHE
        act_m = str((tier_profile or {}).get('thermal_protection_mode') or _THERMAL_SENTINEL_CACHE.get('active_mode') or 'auto_devops_shield')
        if act_m == 'cool_quiet_safe':
            step = min(step, 4)
        elif act_m == 'balanced_studio' and max(target_h, target_w) >= 2560:
            step = min(step, 4)
    except Exception as _ez_diag_err:
        _ez_diag_warn('_apply_edge_directed_lanczos_2x:1032', _ez_diag_err)
    out_store = _EZVaultFrameStore(n_f, target_h, target_w, 3)
    bi = 0
    tot_l_batches = max(1, (n_f + step - 1) // step)
    while bi < n_f:
        if hasattr(comfy.model_management, 'throw_exception_if_processing_interrupted'):
            comfy.model_management.throw_exception_if_processing_interrupted()
        batch_i = bi // max(1, step)
        if batch_i == 0 or batch_i % 8 == 0:
            try:
                from .engine_ez_01_cinematrix_canvas_ingest import enforce_cinematrix_thermal_shield
                sh_l = enforce_cinematrix_thermal_shield(
                    'Vault-RTX-Lanczos-2x',
                    tier_profile=tier_profile,
                    step_idx=batch_i,
                    total_steps=tot_l_batches,
                    force_inter_stage_pause=(bi == 0),
                )
                rt_l = sh_l.get('runtime_overrides') if isinstance(sh_l, dict) and isinstance(sh_l.get('runtime_overrides'), dict) else {}
                if bool(rt_l.get('is_warm', False)) and rt_l.get('upscale_chunk_t'):
                    step = max(1, min(step, int(rt_l['upscale_chunk_t'])))
            except Exception as _ez_diag_err:
                _ez_diag_warn('_apply_edge_directed_lanczos_2x:1054', _ez_diag_err)
        cur_end = min(n_f, bi + step)
        sub_bhwc = _vault_read_frames_float(frames_bhwc, bi, cur_end)
        try:
            with torch.inference_mode():
                up_chunk = _upscale_lanczos_2x_microbatch(sub_bhwc, dev)
                out_store.write_float(bi, up_chunk)
            bi = cur_end
        except RuntimeError as oom_exc:
            if 'out of memory' in str(oom_exc).lower() and step > 1:
                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
                step = max(1, step // 2)
                continue
            nchw_fb = sub_bhwc.movedim(-1, 1).contiguous()
            fb_chunk = comfy.utils.common_upscale(nchw_fb, target_w, target_h, 'lanczos', 'disabled').movedim(1, -1).detach().cpu()
            out_store.write_float(bi, fb_chunk)
            bi = cur_end
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    if isinstance(frames_bhwc, torch.Tensor) and out_store._tensor is not None:
        res_t = out_store.to_output_tensor(max_return_bytes=1_200_000_000)
        out_store.close()
        return res_t
    return out_store


def _apply_vault_frequency_polish(frames_bhwc, blur_radius: float=2.5, texture_strength: float=1.06, mix_opacity: float=0.55, dock_cfg: dict=None, batch_step: int=8, identity_anchor: dict=None):
    if not _vault_is_frame_container(frames_bhwc) or float(mix_opacity) <= 0.01:
        return frames_bhwc
    (n_f, h_f, w_f, _) = _vault_frame_shape(frames_bhwc)
    if n_f < 1:
        return frames_bhwc
    res_scale = min(1.0, float(min(h_f, w_f)) / 1080.0)
    if res_scale < 0.65 and float(blur_radius) > 1.2:
        eff_blur = max(0.55, float(blur_radius) * res_scale * 0.58)
        eff_opac = float(mix_opacity) * 0.40
    else:
        eff_blur = max(0.60, float(blur_radius) * res_scale)
        eff_opac = float(mix_opacity)
    cfg = dict(dock_cfg) if isinstance(dock_cfg, dict) else {}
    w_face = float(cfg.get('lock_face_and_eyes', 1.0))
    w_hands = float(cfg.get('lock_hands_and_fingers', 1.25))
    w_torso = float(cfg.get('lock_torso_and_breasts', 1.1))
    w_pelvic = float(cfg.get('lock_intimate_pelvic_anatomy', 1.35))
    w_feet = float(cfg.get('lock_feet_and_toes', 1.15))
    raw_shield = float(cfg.get('eye_and_contour_sharpness_shield', 0.9))
    auto_mode_str = str(cfg.get('autopilot_mode', 'auto_self_driving')).strip().lower()
    shield_str = max(0.85, raw_shield) if auto_mode_str.startswith('auto') else max(0.35, raw_shield)
    dev = comfy.model_management.get_torch_device() if torch.cuda.is_available() else torch.device('cpu')
    step = max(1, min(12, int(batch_step or 8)))
    prev_face_ema = None
    prev_eyes_ema = None
    prev_hands_ema = None
    prev_torso_ema = None
    prev_pelvic_ema = None
    bi = 0
    while bi < n_f:
        cur_end = min(n_f, bi + step)
        try:
            with torch.inference_mode():
                sub_cpu = _vault_read_frames_float(frames_bhwc, bi, cur_end)
                sub = sub_cpu.to(device=dev, dtype=torch.float32)
                bchw = sub.permute(0, 3, 1, 2).contiguous()
                zones = _compute_vault_anatomy_zones(bchw, dock_cfg=cfg, use_keypoint_detector=False)
                f_mask = zones['face']
                e_mask = zones['eyes']
                m_mask = zones.get('mouth', torch.zeros_like(e_mask))
                h_mask = zones['hands']
                t_mask = zones['torso']
                p_mask = zones['pelvic']
                if prev_face_ema is not None and prev_face_ema.shape[2:] == f_mask.shape[2:]:
                    f_mask = 0.65 * f_mask + 0.35 * prev_face_ema
                    e_mask = 0.65 * e_mask + 0.35 * prev_eyes_ema
                    h_mask = 0.65 * h_mask + 0.35 * prev_hands_ema
                    t_mask = 0.65 * t_mask + 0.35 * prev_torso_ema
                    p_mask = 0.65 * p_mask + 0.35 * prev_pelvic_ema
                prev_face_ema = f_mask[-1:].detach()
                prev_eyes_ema = e_mask[-1:].detach()
                prev_hands_ema = h_mask[-1:].detach()
                prev_torso_ema = t_mask[-1:].detach()
                prev_pelvic_ema = p_mask[-1:].detach()
                face_area = float(f_mask.mean().item())
                dist_scale = max(0.30, min(1.0, face_area / 0.070))
                cur_blur = max(0.45, eff_blur * dist_scale)
                low_freq = _vault_gaussian_blur_2d(bchw, cur_blur)
                raw_hf = bchw - low_freq
                mild_tex = 1.0 + 0.14 * max(0.0, float(texture_strength) - 1.0)
                recombined = torch.clamp(low_freq + raw_hf * mild_tex, 0.0, 1.0)
                anat_union = torch.clamp(0.65 * zones['base_skin'] + 0.45 * torch.clamp(w_face * f_mask + w_torso * t_mask + w_pelvic * p_mask + w_hands * h_mask + w_feet * zones['feet'], 0.0, 1.0), 0.0, 1.0)
                luma_c = 0.299 * bchw[:, 0:1] + 0.587 * bchw[:, 1:2] + 0.114 * bchw[:, 2:3]
                spec_highlight_shield = torch.clamp((luma_c - 0.68) * 3.2, 0.0, 1.0) * torch.clamp(p_mask + t_mask + f_mask, 0.0, 1.0)
                sharp_shield = torch.clamp(shield_str * (e_mask + 0.92 * m_mask + 0.88 * f_mask + 0.80 * zones['contour_shield'] + 0.78 * p_mask + 0.72 * t_mask + 0.78 * spec_highlight_shield), 0.0, 0.98)
                style_low_pre_v = str(cfg.get('style_target', 'realism') or 'realism').strip().lower()
                is_stylized_polish_v = style_low_pre_v in ('anime', 'cartoonish', 'unreal-engine-5', 'dark-fantasy-cgi')
                max_smooth_cap = 0.14 if is_stylized_polish_v else 0.08
                smooth_opac_mul = 0.20 if is_stylized_polish_v else 0.13
                eff_alpha = _vault_gaussian_blur_2d(anat_union * (1.0 - sharp_shield), 0.85) * min(max_smooth_cap, eff_opac * smooth_opac_mul * dist_scale)
                fine_hf = bchw - _vault_gaussian_blur_2d(bchw, 0.65)
                fine_hf_safe = 0.032 * torch.tanh(fine_hf / 0.032)
                edge_halo_guard = 1.0 - 0.85 * torch.clamp((fine_hf.abs().amax(dim=1, keepdim=True) - 0.042) * 14.0, 0.0, 1.0)
                face_crisp_mask = torch.clamp(e_mask + 0.92 * m_mask + 0.82 * f_mask + 0.38 * zones['contour_shield'] + 0.35 * t_mask + 0.30 * p_mask, 0.0, 1.0) * edge_halo_guard
                crisp_gain = min(0.085, 0.05 * shield_str + 0.28 * max(0.0, float(texture_strength) - 1.0))
                crisp_bchw = torch.clamp((eff_alpha * recombined + (1.0 - eff_alpha) * bchw) + fine_hf_safe * (face_crisp_mask * crisp_gain), 0.0, 1.0)
                sat_str_v = max(0.15, min(1.25, float(cfg.get('color_saturation_strength', 0.80) or 0.80)))
                style_low_v = str(cfg.get('style_target', 'realism') or 'realism').strip().lower()
                preserve_vivid_v = style_low_v in ('anime', 'cartoonish', 'semi-real', 'unreal-engine-5', 'dark-fantasy-real', 'dark-fantasy-cgi', 'dark-fantasy')
                if (not preserve_vivid_v) and sat_str_v < 0.86:
                    lum_v = 0.299 * crisp_bchw[:, 0:1] + 0.587 * crisp_bchw[:, 1:2] + 0.114 * crisp_bchw[:, 2:3]
                    chroma_v = crisp_bchw - lum_v
                    c_span_v = crisp_bchw.amax(dim=1, keepdim=True) - crisp_bchw.amin(dim=1, keepdim=True)
                    knee_thr = 0.42 if style_low_v == 'original' else 0.36
                    neon_ex_v = torch.clamp(c_span_v - knee_thr, min=0.0)
                    soft_sp_v = torch.minimum(c_span_v, torch.full_like(c_span_v, knee_thr)) + torch.tanh(neon_ex_v / 0.24) * 0.14
                    roll_sc_v = soft_sp_v / torch.clamp(c_span_v, min=1e-05)
                    hi_desat_v = 1.0 - 0.24 * torch.clamp((lum_v - 0.74) / 0.26, 0.0, 1.0)
                    skin_guard_v = 1.0 - 0.14 * zones['base_skin'] * torch.clamp((c_span_v - 0.34) / 0.25, 0.0, 1.0)
                    eff_sat = max(0.92, sat_str_v) if style_low_v == 'original' else sat_str_v
                    graded_v = torch.clamp(lum_v + chroma_v * roll_sc_v * eff_sat * hi_desat_v * skin_guard_v, 0.0, 1.0)
                else:
                    graded_v = crisp_bchw
                blended = graded_v.permute(0, 2, 3, 1).contiguous().detach().cpu()
                _vault_write_frames_float(frames_bhwc, bi, blended)
            bi = cur_end
        except RuntimeError as oom_exc:
            if 'out of memory' in str(oom_exc).lower() and step > 1:
                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
                step = max(1, step // 2)
                continue
            bi = cur_end
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    return frames_bhwc

def _is_audio_vae_instance(vae_obj) -> bool:
    if vae_obj is None:
        return False
    fsm = getattr(vae_obj, 'first_stage_model', vae_obj)
    cls_tag = (str(getattr(fsm, '__class__', type(fsm)).__name__) + '.' + str(getattr(fsm, '__class__', type(fsm)).__module__)).lower()
    if 'audio' in cls_tag:
        return True
    if int(getattr(vae_obj, 'latent_channels', 0) or 0) == 32 or int(getattr(fsm, 'latent_dim', 0) or 0) == 32:
        return True
    return False

def _decode_single_vae_chunk(video_vae, chunk_latent, tile_sz: int=512, aggressive_purge: bool=True, target_pixel_frames: int=0) -> torch.Tensor:
    if _is_audio_vae_instance(video_vae):
        raise ValueError('[EZ-VAULT] Fel VAE-typ: MiniMaxH3AudioVAE (32ch Ljud-VAE) är inkopplad på video_vae-ingången i EZ [08]. Koppla video_vae från EZ [05] till video_vae i EZ [08] (och audio_vae till audio_vae)!')
    vid_only = chunk_latent
    if getattr(chunk_latent, 'is_nested', False) or hasattr(chunk_latent, 'tensors'):
        t_list = list(chunk_latent.tensors) if hasattr(chunk_latent, 'tensors') else list(chunk_latent.unbind())
        if t_list:
            vid_only = t_list[0]
    try:
        dec = video_vae.decode(vid_only)
    except Exception:
        if aggressive_purge:
            comfy.model_management.soft_empty_cache()
        dec = video_vae.decode_tiled(vid_only, tile_x=tile_sz, tile_y=tile_sz)
    if dec.ndim == 5:
        (b, t, h, w, c) = dec.shape
        out_f = dec.reshape(b * t, h, w, c).detach().cpu().float()
    else:
        out_f = dec.detach().cpu().float()
    if int(target_pixel_frames) > 0 and out_f.shape[0] > int(target_pixel_frames):
        out_f = out_f[:int(target_pixel_frames)]
    return torch.clamp(out_f, 0.0, 1.0)

def _resolve_audio_vae_sample_rate(audio_vae) -> int:
    fsm = getattr(audio_vae, 'first_stage_model', None)
    for cand in (getattr(audio_vae, 'audio_sample_rate', None), getattr(fsm, 'audio_sample_rate', None), getattr(audio_vae, 'sample_rate', None), getattr(fsm, 'sample_rate', None), getattr(audio_vae, 'sampling_rate', None), getattr(fsm, 'sampling_rate', None)):
        if isinstance(cand, (int, float)) and int(cand) >= 8000:
            return int(cand)
    return 32000

def _normalize_single_audio_tensor_to_np(wav_tensor: torch.Tensor):
    if not isinstance(wav_tensor, torch.Tensor):
        return None
    w_np = wav_tensor.detach().cpu().float().numpy()
    while w_np.ndim > 2 and w_np.shape[0] == 1:
        w_np = w_np[0]
    if w_np.ndim == 1:
        w_np = w_np[:, None]
    elif w_np.ndim == 2 and w_np.shape[0] <= 2 and (w_np.shape[1] > w_np.shape[0]):
        w_np = w_np.T
    if w_np.size > 0:
        w_np = np.nan_to_num(w_np, nan=0.0, posinf=0.0, neginf=0.0)
        w_np = w_np - np.mean(w_np, axis=0, keepdims=True)
    return w_np

def _suppress_vocal_formant_chatter_in_sfx(w_np: np.ndarray, sr: int, audio_mode: str = '') -> np.ndarray:
    if w_np is None or w_np.size < 256:
        return w_np
    try:
        arr = w_np.astype(np.float32, copy=True)
        arr = arr - np.mean(arr, axis=0, keepdims=True)
        n_s = int(arr.shape[0])
        sr_f = float(max(8000, int(sr)))
        freqs = np.fft.rfftfreq(n_s, d=1.0 / sr_f)
        hp_curve = np.clip((freqs - 24.0) / 28.0, 0.0, 1.0).astype(np.float32)
        lp_curve = np.clip((15200.0 - freqs) / 1800.0, 0.15, 1.0).astype(np.float32)
        eq_curve = hp_curve * lp_curve
        mode_low = str(audio_mode or '').strip().lower()
        has_speech_or_vocals = any((tok in mode_low for tok in ('speech', 'vocal', 'tal', 'dialogue', 'sing')))
        is_non_vocal_sfx = (not has_speech_or_vocals) and ('sfx_only' in mode_low or 'no_music' in mode_low)
        is_inst_bgm = (not has_speech_or_vocals) and ('instrumental' in mode_low)
        if is_non_vocal_sfx or is_inst_bgm:
            f0_notch = 1.0 - (0.42 if is_non_vocal_sfx else 0.30) * np.exp(-0.5 * ((freqs - 240.0) / 135.0) ** 2)
            f1_notch = 1.0 - (0.46 if is_non_vocal_sfx else 0.36) * np.exp(-0.5 * ((freqs - 680.0) / 360.0) ** 2)
            f2_notch = 1.0 - (0.46 if is_non_vocal_sfx else 0.38) * np.exp(-0.5 * ((freqs - 1850.0) / 700.0) ** 2)
            f3_notch = 1.0 - (0.35 if is_non_vocal_sfx else 0.28) * np.exp(-0.5 * ((freqs - 3100.0) / 560.0) ** 2)
            eq_curve = (eq_curve * f0_notch * f1_notch * f2_notch * f3_notch).astype(np.float32)
        if arr.ndim == 2:
            spec = np.fft.rfft(arr, axis=0)
            arr = np.fft.irfft(spec * eq_curve[:, None], n=n_s, axis=0).astype(np.float32)
        else:
            spec = np.fft.rfft(arr)
            arr = np.fft.irfft(spec * eq_curve, n=n_s).astype(np.float32)
        if is_non_vocal_sfx and n_s >= int(sr_f * 0.08):
            win_len = max(64, int(sr_f * 0.035))
            env = np.sqrt(np.convolve(np.mean(arr ** 2, axis=-1) if arr.ndim == 2 else arr ** 2, np.ones(win_len, dtype=np.float32) / float(win_len), mode='same') + 1e-08)
            p85 = float(np.percentile(env, 85.0))
            if p85 > 1e-05:
                duck_gain = np.clip(p85 / np.maximum(env, p85), 0.62, 1.0).astype(np.float32)
                arr = arr * (duck_gain[:, None] if arr.ndim == 2 else duck_gain)
        fade_len = min(int(sr * 0.015), n_s // 8)
        if fade_len >= 8:
            fade_in = np.linspace(0.0, 1.0, fade_len, dtype=np.float32)
            fade_out = np.linspace(1.0, 0.0, fade_len, dtype=np.float32)
            if arr.ndim == 2:
                arr[:fade_len] *= fade_in[:, None]
                arr[-fade_len:] *= fade_out[:, None]
            else:
                arr[:fade_len] *= fade_in
                arr[-fade_len:] *= fade_out
        return np.tanh(arr * 1.08) / np.tanh(1.08)
    except Exception:
        return w_np

def _decode_single_audio_chunk_safe(audio_vae, raw_lat_in, default_sr: int = 32000):
    if audio_vae is None:
        return (None, default_sr)
    aud_in = raw_lat_in
    if getattr(raw_lat_in, 'is_nested', False) or hasattr(raw_lat_in, 'tensors'):
        t_l = list(raw_lat_in.tensors) if hasattr(raw_lat_in, 'tensors') else list(raw_lat_in.unbind())
        aud_in = t_l[1] if len(t_l) > 1 else t_l[0]
    if not isinstance(aud_in, torch.Tensor) or aud_in.numel() == 0:
        return (None, default_sr)
    if aud_in.ndim == 5 and int(aud_in.shape[1]) in (16, 24, 48):
        return (None, default_sr)
    aud_cpu = torch.nan_to_num(aud_in.detach().cpu().float(), nan=0.0, posinf=8.0, neginf=-8.0)
    sr_out = int(getattr(audio_vae, 'output_sample_rate', getattr(getattr(audio_vae, 'first_stage_model', None), 'sample_rate', default_sr)) or default_sr)

    def _recover_bipolar_waveform_np(dec_tensor):
        if not isinstance(dec_tensor, torch.Tensor) or dec_tensor.numel() < 64:
            return None
        dt = dec_tensor.detach().cpu().float()
        t_min = float(dt.min().item())
        t_max = float(dt.max().item())
        if t_min >= -1e-05 and 0.35 <= t_max <= 1.0001 and float(dt.mean().item()) > 0.20:
            dt = dt * 2.0 - 1.0
        return _normalize_single_audio_tensor_to_np(dt)

    try:
        from comfy_extras.nodes_audio import vae_decode_audio as _comfy_vae_decode_audio
    except Exception:
        _comfy_vae_decode_audio = None
    if callable(_comfy_vae_decode_audio):
        t_steps = int(aud_cpu.shape[-1]) if aud_cpu.ndim >= 2 else 0
        tile_attempts = [(None, None), (200, 25)] if t_steps <= 320 else [(200, 25), (None, None)]
        cand_inputs = [aud_cpu]
        if aud_cpu.ndim == 4 and int(aud_cpu.shape[2]) == 1:
            cand_inputs.append(aud_cpu.squeeze(2))
        for cand_lat in cand_inputs:
            for (t_x, ov_x) in tile_attempts:
                try:
                    res_d = _comfy_vae_decode_audio(audio_vae, {'samples': cand_lat}, tile=t_x, overlap=ov_x)
                    if isinstance(res_d, dict) and isinstance(res_d.get('waveform'), torch.Tensor):
                        sr_out = int(res_d.get('sample_rate', sr_out) or sr_out)
                        arr_np = _recover_bipolar_waveform_np(res_d['waveform'])
                        if arr_np is not None and arr_np.shape[0] >= 64:
                            return (arr_np, sr_out)
                except Exception:
                    if torch.cuda.is_available():
                        torch.cuda.empty_cache()
                    continue

    fsm = getattr(audio_vae, 'first_stage_model', None)
    if fsm is not None and hasattr(fsm, 'decode'):
        try:
            if hasattr(audio_vae, 'patcher') and hasattr(comfy.model_management, 'load_model_gpu'):
                comfy.model_management.load_model_gpu(audio_vae.patcher)
            p_fsm = next(fsm.parameters(), None) if hasattr(fsm, 'parameters') else None
            vae_dev = p_fsm.device if p_fsm is not None else getattr(audio_vae, 'device', torch.device('cpu'))
            vae_dt = p_fsm.dtype if p_fsm is not None else getattr(audio_vae, 'vae_dtype', torch.float32)
            proc_lat_out = getattr(audio_vae, 'process_latent_out', None)
            z_base = proc_lat_out(aud_cpu) if callable(proc_lat_out) else aud_cpu
            fsm_candidates = [z_base]
            if z_base.ndim == 4 and int(z_base.shape[2]) == 1:
                fsm_candidates.append(z_base.squeeze(2))
            elif z_base.ndim == 3:
                fsm_candidates.append(z_base.unsqueeze(2))
                fsm_candidates.append(z_base.transpose(1, 2))
            for z_try in fsm_candidates:
                try:
                    with torch.no_grad():
                        raw_dec = fsm.decode(z_try.to(device=vae_dev, dtype=vae_dt))
                    if isinstance(raw_dec, (tuple, list)) and len(raw_dec) > 0:
                        raw_dec = raw_dec[0]
                    if isinstance(raw_dec, dict) and 'waveform' in raw_dec:
                        sr_out = int(raw_dec.get('sample_rate', sr_out) or sr_out)
                        raw_dec = raw_dec['waveform']
                    if isinstance(raw_dec, torch.Tensor):
                        arr_np = _normalize_single_audio_tensor_to_np(raw_dec)
                        if arr_np is not None and arr_np.shape[0] >= 64:
                            return (arr_np, sr_out)
                except Exception:
                    continue
        except Exception:
            if torch.cuda.is_available():
                torch.cuda.empty_cache()

    for use_tiled in (False, True):
        try:
            if use_tiled:
                if not hasattr(audio_vae, 'decode_tiled') or (aud_cpu.ndim == 4 and int(aud_cpu.shape[2]) <= 4):
                    continue
                dec_t = audio_vae.decode_tiled(aud_cpu, tile_x=200, tile_y=max(8, int(aud_cpu.shape[-2])), overlap=min(25, max(1, int(aud_cpu.shape[-2]) // 2)))
            else:
                dec_t = audio_vae.decode(aud_cpu)
            if isinstance(dec_t, dict) and 'waveform' in dec_t:
                sr_out = int(dec_t.get('sample_rate', sr_out) or sr_out)
                dec_t = dec_t['waveform']
            if isinstance(dec_t, torch.Tensor):
                arr_np = _recover_bipolar_waveform_np(dec_t)
                if arr_np is not None and arr_np.shape[0] >= 64:
                    return (arr_np, sr_out)
        except Exception:
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
            continue
    return (None, sr_out)

def compute_cumulative_pcm_segment_plan(segment_retained_frames: list, fps: float = 24.0, sample_rate: int = 32000) -> list:
    """Compute exact per-segment PCM sample counts via cumulative frame tracking (zero sub-token drift)."""
    fps_v = max(1.0, float(fps or 24.0))
    sr_v = max(1, int(sample_rate or 32000))
    cum_frames = 0
    cum_samples = 0
    plan = []
    for raw_f in (segment_retained_frames or []):
        f_i = max(0, int(raw_f or 0))
        cum_frames += f_i
        target_total = int(round((float(cum_frames) / fps_v) * float(sr_v)))
        keep_i = max(0, target_total - cum_samples)
        cum_samples += keep_i
        plan.append(int(keep_i))
    return plan


def fit_pcm_to_exact_sample_count(pcm_arr: np.ndarray, target_samples: int) -> np.ndarray:
    """Trim or zero-pad PCM array along axis 0 to match target_samples exactly."""
    tgt = max(0, int(target_samples or 0))
    if pcm_arr is None or pcm_arr.size == 0:
        return np.zeros((tgt,), dtype=np.float32)
    cur_n = int(pcm_arr.shape[0])
    if cur_n > tgt:
        return pcm_arr[:tgt]
    if cur_n < tgt:
        pad_len = tgt - cur_n
        pad_shape = (pad_len, pcm_arr.shape[1]) if pcm_arr.ndim == 2 else (pad_len,)
        return np.concatenate([pcm_arr, np.zeros(pad_shape, dtype=pcm_arr.dtype)], axis=0)
    return pcm_arr


_CINEMA_ROOM_ACOUSTIC_SPECS = {
    'dry_studio': {
        'label': 'Dry Studio / Voiceover',
        'taps_ms': (4.2, 8.7),
        'tap_gains_l': (0.38, 0.22),
        'tap_gains_r': (0.34, 0.25),
        'wall_lp_hz': 5400.0,
        'base_wet': 0.026,
        'air_floor_db': -56.0,
        'air_tilt': 'warm_room',
    },
    'intimate_room': {
        'label': 'Intimate Room / Bedroom',
        'taps_ms': (7.4, 12.8, 21.3, 30.5),
        'tap_gains_l': (0.42, 0.29, 0.18, 0.11),
        'tap_gains_r': (0.36, 0.33, 0.16, 0.13),
        'wall_lp_hz': 4100.0,
        'base_wet': 0.088,
        'air_floor_db': -49.0,
        'air_tilt': 'warm_room',
    },
    'living_room': {
        'label': 'Living Room / Office',
        'taps_ms': (10.8, 18.4, 28.7, 42.5, 57.0),
        'tap_gains_l': (0.38, 0.28, 0.20, 0.13, 0.08),
        'tap_gains_r': (0.33, 0.31, 0.18, 0.15, 0.09),
        'wall_lp_hz': 5100.0,
        'base_wet': 0.118,
        'air_floor_db': -47.5,
        'air_tilt': 'warm_room',
    },
    'car_cabin': {
        'label': 'Car / Small Cabin',
        'taps_ms': (3.1, 5.9, 9.6, 14.2),
        'tap_gains_l': (0.45, 0.31, 0.19, 0.11),
        'tap_gains_r': (0.40, 0.34, 0.17, 0.12),
        'wall_lp_hz': 3100.0,
        'base_wet': 0.096,
        'air_floor_db': -45.0,
        'air_tilt': 'cabin_low',
    },
    'large_hall': {
        'label': 'Large Hall / Cathedral',
        'taps_ms': (19.0, 33.5, 52.0, 78.5, 111.0, 152.0, 202.0),
        'tap_gains_l': (0.34, 0.29, 0.24, 0.19, 0.14, 0.10, 0.07),
        'tap_gains_r': (0.31, 0.32, 0.22, 0.21, 0.13, 0.11, 0.06),
        'wall_lp_hz': 4700.0,
        'base_wet': 0.225,
        'air_floor_db': -46.0,
        'air_tilt': 'hall_air',
    },
    'urban_exterior': {
        'label': 'Urban Exterior / Night Street',
        'taps_ms': (23.5, 46.5, 81.0),
        'tap_gains_l': (0.36, 0.24, 0.14),
        'tap_gains_r': (0.31, 0.27, 0.12),
        'wall_lp_hz': 3900.0,
        'base_wet': 0.102,
        'air_floor_db': -44.5,
        'air_tilt': 'urban_night',
    },
    'open_nature': {
        'label': 'Open Nature / Wind',
        'taps_ms': (37.0, 73.0),
        'tap_gains_l': (0.24, 0.12),
        'tap_gains_r': (0.21, 0.14),
        'wall_lp_hz': 3400.0,
        'base_wet': 0.036,
        'air_floor_db': -44.5,
        'air_tilt': 'nature_breeze',
    },
    'scifi_industrial': {
        'label': 'Sci-Fi / Industrial',
        'taps_ms': (8.4, 15.8, 27.2, 43.8, 67.5, 95.0),
        'tap_gains_l': (0.37, 0.30, 0.24, 0.18, 0.12, 0.08),
        'tap_gains_r': (0.34, 0.33, 0.22, 0.20, 0.11, 0.09),
        'wall_lp_hz': 6500.0,
        'base_wet': 0.165,
        'air_floor_db': -44.5,
        'air_tilt': 'scifi_deck',
    },
}

_CINEMA_PROFILE_LABEL_TO_KEY = {
    'dry studio / voiceover': 'dry_studio',
    'intimate room / bedroom': 'intimate_room',
    'living room / office': 'living_room',
    'car / small cabin': 'car_cabin',
    'large hall / cathedral': 'large_hall',
    'urban exterior / night street': 'urban_exterior',
    'open nature / wind': 'open_nature',
    'sci-fi / industrial': 'scifi_industrial',
}

_CINEMA_PROMPT_ROOM_RULES = (
    ('large_hall', re.compile(r'\b(?:cathedral|church|concert\s+hall|auditorium|ballroom|cavern|cave|temple|palace\s+hall|warehouse|arena|stadium|throne\s+room|katedral|kyrka|konsertsal|grotta|tempel|storsal)\b', re.IGNORECASE)),
    ('car_cabin', re.compile(r'\b(?:inside\s+(?:a\s+|the\s+)?car|car\s+interior|driver\s*seat|passenger\s*seat|dashboard|steering\s+wheel|taxi|limousine|cabin|cockpit|train\s+compartment|elevator|bilkup[eé]|frams[aä]te|baks[aä]te|cockpit|hiss)\b', re.IGNORECASE)),
    ('scifi_industrial', re.compile(r'\b(?:spaceship|starship|space\s+station|airlock|reactor|hangar|factory|foundry|industrial|bunker|laboratory|server\s+room|mech|cybernetic\s+corridor|subterranean\s+tunnel|rymdskepp|rymdstation|fabrik|bunker|hangar)\b', re.IGNORECASE)),
    ('urban_exterior', re.compile(r'\b(?:street|alley|alleyway|sidewalk|crosswalk|downtown|cityscape|rooftop|neon\s+city|traffic|highway|parking\s+lot|rainy\s+street|night\s+street|subway\s+platform|train\s+station|market\s+square|stadsgata|gr[aä]nd|trottoar|takås|stadstrafik)\b', re.IGNORECASE)),
    ('open_nature', re.compile(r'\b(?:forest|woods|jungle|beach|ocean|seashore|cliff|mountain|meadow|field|prairie|desert|canyon|lake|riverbank|snowy\s+plain|park\s+lawn|campground|open\s+sky|skog|strand|hav|berg|[aä]ng|fält|[oö]ken|sj[oö])\b', re.IGNORECASE)),
    ('dry_studio', re.compile(r'\b(?:voiceover|voice-over|narration|narrator|podcast\s+booth|recording\s+booth|soundproof\s+studio|vocal\s+booth|ber[aä]ttarr[oö]st|r[oö]stbås|podcaster)\b', re.IGNORECASE)),
    ('intimate_room', re.compile(r'\b(?:bedroom|bed\s+sheets|pillow|mattress|bathroom|shower\s+room|closet|dressing\s+room|hotel\s+bed|cozy\s+cabin|candlelit\s+room|sovrum|s[aä]ng|kudde|badrum|hotellrum)\b', re.IGNORECASE)),
    ('living_room', re.compile(r'\b(?:living\s+room|apartment|office|kitchen|dining\s+room|cafe|coffee\s+shop|restaurant|bar\s+interior|library|classroom|studio\s+loft|lounge|vardagsrum|l[aä]genhet|kontor|k[oö]k|restaurang)\b', re.IGNORECASE)),
)

_CINEMA_CLOSEUP_RE = re.compile(
    r'\b(?:extreme\s+close[\s-]?up|close[\s-]?up|closeup|tight\s+portrait|macro\s+shot|ecu|cu|intimate\s+framing|whispers?\s+closely|face\s+fills\s+the\s+frame|n[aä]rbild|extrem\s+n[aä]rbild)\b',
    re.IGNORECASE,
)
_CINEMA_WIDE_RE = re.compile(
    r'\b(?:extreme\s+wide|wide[\s-]?shot|wide[\s-]?angle\s+establishing|long\s+shot|establishing\s+shot|full[\s-]?body\s+from\s+afar|distant\s+figure|aerial|drone\s+shot|panoramic|ews|helbild|[oö]versiktsbild|vidvinkel\s+helbild)\b',
    re.IGNORECASE,
)


def _infer_cinema_room_profile_and_perspective(
    prompt_text: str = '',
    explicit_profile: str = 'Auto (Follow Prompt & Scene)',
    shot_hint: str = '',
) -> dict:
    prof_raw = str(explicit_profile or 'Auto (Follow Prompt & Scene)').strip()
    prof_low = prof_raw.lower()
    if prof_low.startswith('off') or 'raw h3' in prof_low:
        return {
            'active': False,
            'profile_key': 'off',
            'profile_label': 'Off (Raw H3)',
            'perspective': 'medium',
            'er_scale': 0.0,
            'proximity_warmth_db': 0.0,
            'distance_lp_hz': 20000.0,
        }
    combined_txt = f"{str(shot_hint or '').strip()} {str(prompt_text or '').strip()}".strip()
    close_hits = len(_CINEMA_CLOSEUP_RE.findall(combined_txt))
    wide_hits = len(_CINEMA_WIDE_RE.findall(combined_txt))
    if close_hits > wide_hits and close_hits > 0:
        perspective = 'close_up'
        er_scale = 0.52
        proximity_warmth_db = 1.65
        distance_lp_hz = 17800.0
    elif wide_hits > close_hits and wide_hits > 0:
        perspective = 'wide'
        er_scale = 1.46
        proximity_warmth_db = -1.15
        distance_lp_hz = 10800.0
    else:
        perspective = 'medium'
        er_scale = 1.00
        proximity_warmth_db = 0.35
        distance_lp_hz = 15200.0

    manual_key = _CINEMA_PROFILE_LABEL_TO_KEY.get(prof_low)
    if manual_key is None:
        for k_cand, v_spec in _CINEMA_ROOM_ACOUSTIC_SPECS.items():
            if prof_low == k_cand or prof_low == v_spec['label'].lower():
                manual_key = k_cand
                break
    if manual_key is not None:
        chosen_key = manual_key
    else:
        best_key = 'living_room'
        best_score = 0
        for rule_key, rule_re in _CINEMA_PROMPT_ROOM_RULES:
            hits = len(rule_re.findall(combined_txt))
            if hits > best_score:
                best_score = hits
                best_key = rule_key
        if best_score == 0 and perspective == 'close_up':
            best_key = 'intimate_room'
        chosen_key = best_key
    spec = _CINEMA_ROOM_ACOUSTIC_SPECS[chosen_key]
    return {
        'active': True,
        'profile_key': chosen_key,
        'profile_label': spec['label'],
        'perspective': perspective,
        'er_scale': float(er_scale),
        'proximity_warmth_db': float(proximity_warmth_db),
        'distance_lp_hz': float(distance_lp_hz),
    }


def _extract_timeline_audio_scene_segments(
    sampled_video_latent: dict = None,
    vault_metadata: dict = None,
    segment_frame_counts: list = None,
    native_fps: float = 24.0,
) -> list:
    lat_d = sampled_video_latent if isinstance(sampled_video_latent, dict) else {}
    cont_d = lat_d.get('ez_continuation_ctx') if isinstance(lat_d.get('ez_continuation_ctx'), dict) else {}
    vmeta_d = vault_metadata if isinstance(vault_metadata, dict) else {}
    lat_vmeta_d = lat_d.get('ez_vault_metadata') if isinstance(lat_d.get('ez_vault_metadata'), dict) else {}
    base_prompt = str(
        lat_d.get('h3_video_timeline_prompt')
        or cont_d.get('raw_timeline_prompt')
        or cont_d.get('timeline_prompt')
        or vmeta_d.get('h3_video_timeline_prompt')
        or lat_vmeta_d.get('h3_video_timeline_prompt')
        or lat_d.get('krea2_image_prompt')
        or vmeta_d.get('krea2_image_prompt')
        or lat_vmeta_d.get('krea2_image_prompt')
        or ''
    ).strip()
    env_ctx = str(
        lat_d.get('vlm_environment_summary')
        or cont_d.get('vlm_environment_summary')
        or lat_d.get('krea2_image_prompt')
        or vmeta_d.get('krea2_image_prompt')
        or ''
    ).strip()
    win_prompts = (
        lat_d.get('window_prompts')
        or cont_d.get('window_prompts')
        or cont_d.get('macro_window_prompts')
        or []
    )
    if isinstance(win_prompts, (list, tuple)) and len(win_prompts) >= 2:
        clean_wps = [str(p or '').strip() for p in win_prompts if str(p or '').strip()]
        if len(clean_wps) >= 2:
            if isinstance(segment_frame_counts, (list, tuple)) and len(segment_frame_counts) == len(clean_wps):
                tot_f = float(max(1, sum(max(1, int(x)) for x in segment_frame_counts)))
                acc_f = 0.0
                out_segs = []
                for wp_txt, f_cnt in zip(clean_wps, segment_frame_counts):
                    r0 = acc_f / tot_f
                    acc_f += float(max(1, int(f_cnt)))
                    r1 = min(1.0, acc_f / tot_f)
                    out_segs.append({'start_ratio': r0, 'end_ratio': r1, 'prompt': f'{wp_txt} {env_ctx}'.strip()})
                return out_segs
            n_w = len(clean_wps)
            return [
                {
                    'start_ratio': float(i) / float(n_w),
                    'end_ratio': float(i + 1) / float(n_w),
                    'prompt': f'{wp_txt} {env_ctx}'.strip(),
                }
                for i, wp_txt in enumerate(clean_wps)
            ]
    shot_matches = list(re.finditer(r'\[\s*Shot\s*\d+[^\]]*\]', base_prompt, flags=re.IGNORECASE))
    if len(shot_matches) >= 2:
        n_sh = len(shot_matches)
        out_shots = []
        for idx_s, m_s in enumerate(shot_matches):
            s_pos = m_s.start()
            e_pos = shot_matches[idx_s + 1].start() if idx_s + 1 < n_sh else len(base_prompt)
            seg_txt = base_prompt[s_pos:e_pos].strip()
            out_shots.append({
                'start_ratio': float(idx_s) / float(n_sh),
                'end_ratio': float(idx_s + 1) / float(n_sh),
                'prompt': f'{seg_txt} {env_ctx}'.strip(),
            })
        return out_shots
    combined_single = f'{base_prompt} {env_ctx}'.strip()
    return [{'start_ratio': 0.0, 'end_ratio': 1.0, 'prompt': combined_single}]


def _resample_audio_fft_stereo(pcm_arr: np.ndarray, src_sr: int, dst_sr: int) -> np.ndarray:
    if pcm_arr is None or pcm_arr.size == 0:
        return np.zeros((0, 2), dtype=np.float32)
    w = np.asarray(pcm_arr, dtype=np.float32)
    if w.ndim == 1:
        w = np.stack([w, w], axis=-1)
    elif w.shape[1] == 1:
        w = np.repeat(w, 2, axis=1)
    elif w.shape[1] > 2:
        w = w[:, :2]
    s_in = max(8000, int(src_sr or 32000))
    s_out = max(8000, int(dst_sr or 48000))
    n_in = int(w.shape[0])
    if s_in == s_out or n_in < 8:
        return w.copy()
    n_out = max(4, int(round(float(n_in) * float(s_out) / float(s_in))))
    spec_in = np.fft.rfft(w, axis=0)
    n_bins_in = int(spec_in.shape[0])
    n_bins_out = n_out // 2 + 1
    spec_out = np.zeros((n_bins_out, 2), dtype=np.complex64)
    copy_bins = min(n_bins_in, n_bins_out)
    spec_out[:copy_bins] = spec_in[:copy_bins]
    if copy_bins > 32:
        taper_n = min(64, copy_bins // 8)
        if taper_n >= 4:
            taper = (0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, taper_n, dtype=np.float32))))[:, None]
            spec_out[copy_bins - taper_n:copy_bins] *= taper
    out = np.fft.irfft(spec_out, n=n_out, axis=0).astype(np.float32)
    out *= float(n_out) / float(n_in)
    return np.nan_to_num(out, nan=0.0, posinf=0.0, neginf=0.0)


def _smooth_block_envelope(block_vals: np.ndarray, attack_blocks: float, release_blocks: float) -> np.ndarray:
    n_b = int(block_vals.shape[0])
    if n_b <= 1:
        return block_vals.copy()
    a_coeff = float(math.exp(-1.0 / max(0.25, float(attack_blocks))))
    r_coeff = float(math.exp(-1.0 / max(0.25, float(release_blocks))))
    out = np.empty(n_b, dtype=np.float32)
    cur = float(block_vals[0])
    out[0] = cur
    for i in range(1, n_b):
        v = float(block_vals[i])
        coeff = a_coeff if v > cur else r_coeff
        cur = coeff * cur + (1.0 - coeff) * v
        out[i] = cur
    return out


def _apply_lookahead_true_peak_limiter(
    stereo_arr: np.ndarray,
    sr: int = 48000,
    ceiling_linear: float = 0.8414,
    lookahead_ms: float = 5.0,
    release_ms: float = 75.0,
) -> np.ndarray:
    if stereo_arr is None or stereo_arr.size == 0:
        return stereo_arr
    w = np.asarray(stereo_arr, dtype=np.float32)
    orig_1d = (w.ndim == 1)
    if orig_1d:
        w = np.stack([w, w], axis=-1)
    n_s = int(w.shape[0])
    ceil_v = max(0.10, min(0.99, float(ceiling_linear)))
    abs_peak = float(np.max(np.abs(w))) if n_s > 0 else 0.0
    if abs_peak <= ceil_v or n_s < 16:
        return w[:, 0] if orig_1d else w
    hop = max(16, int(round(0.0015 * float(sr))))
    n_blocks = (n_s + hop - 1) // hop
    pad_len = n_blocks * hop - n_s
    w_pad = np.pad(w, ((0, pad_len), (0, 0)), mode='edge') if pad_len > 0 else w
    inst_peaks = np.max(np.abs(w_pad.reshape(n_blocks, hop, 2)), axis=(1, 2))
    la_blocks = max(1, int(round(float(lookahead_ms) / 1.5)))
    if la_blocks >= 1 and n_blocks > 1:
        padded_p = np.pad(inst_peaks, (0, la_blocks), mode='edge')
        win_peaks = np.zeros_like(inst_peaks)
        for sh_i in range(la_blocks + 1):
            win_peaks = np.maximum(win_peaks, padded_p[sh_i:sh_i + n_blocks])
    else:
        win_peaks = inst_peaks
    rel_blocks = max(2.0, float(release_ms) / 1.5)
    env_peaks = _smooth_block_envelope(win_peaks, attack_blocks=0.6, release_blocks=rel_blocks)
    env_peaks = np.maximum(env_peaks, win_peaks)
    req_gain_b = np.where(env_peaks > ceil_v, ceil_v / np.maximum(env_peaks, 1e-06), 1.0).astype(np.float32)
    centers = (np.arange(n_blocks, dtype=np.float32) + 0.5) * float(hop)
    sample_idx = np.arange(n_s, dtype=np.float32)
    gain_curve = np.interp(sample_idx, centers, req_gain_b).astype(np.float32)
    limited = w * gain_curve[:, None]
    post_peak = float(np.max(np.abs(limited)))
    if post_peak > ceil_v * 1.002:
        limited *= (ceil_v / post_peak)
    return limited[:, 0] if orig_1d else limited


def _synthesize_room_early_reflections_and_air(
    dry_48k: np.ndarray,
    sr: int,
    room_info: dict,
    room_mix: float,
    seed_offset: int = 0,
) -> np.ndarray:
    n_s = int(dry_48k.shape[0])
    mix_f = max(0.0, min(1.0, float(room_mix)))
    if n_s < 32 or not room_info.get('active', False):
        return dry_48k
    spec_cfg = _CINEMA_ROOM_ACOUSTIC_SPECS.get(room_info.get('profile_key', 'living_room'), _CINEMA_ROOM_ACOUSTIC_SPECS['living_room'])
    freqs = np.fft.rfftfreq(n_s, d=1.0 / float(sr)).astype(np.float32)
    dry_spec = np.fft.rfft(dry_48k, axis=0)
    warmth_db = float(room_info.get('proximity_warmth_db', 0.0)) * (0.45 + 0.55 * mix_f)
    dist_lp = float(room_info.get('distance_lp_hz', 16000.0))
    low_bell = np.exp(-0.5 * ((freqs - 175.0) / 115.0) ** 2)
    warmth_lin = (10.0 ** (warmth_db / 20.0) - 1.0) * low_bell + 1.0
    lp_curve = 1.0 / np.sqrt(1.0 + (freqs / max(2400.0, dist_lp)) ** 4)
    persp_audio = np.fft.irfft(dry_spec * (warmth_lin * lp_curve)[:, None], n=n_s, axis=0).astype(np.float32)
    if mix_f <= 1e-04:
        return persp_audio
    mix_scale = mix_f / 0.55 if mix_f <= 0.55 else 1.0 + (mix_f - 0.55) / 0.45 * 0.85
    wet_amt = min(0.42, float(spec_cfg['base_wet']) * float(room_info.get('er_scale', 1.0)) * mix_scale)
    wall_lp = float(spec_cfg['wall_lp_hz'])
    er_lp_curve = (1.0 / np.sqrt(1.0 + (freqs / max(1200.0, wall_lp)) ** 2)) * (freqs / np.sqrt(freqs ** 2 + 130.0 ** 2))
    damped_src = np.fft.irfft(dry_spec * er_lp_curve[:, None], n=n_s, axis=0).astype(np.float32)
    er_buf = np.zeros_like(persp_audio)
    for tap_ms, gl, gr in zip(spec_cfg['taps_ms'], spec_cfg['tap_gains_l'], spec_cfg['tap_gains_r']):
        d_samp = int(round(float(tap_ms) * 0.001 * float(sr)))
        d_r = d_samp + max(3, int(round(0.00045 * float(sr))))
        if 1 <= d_samp < n_s:
            er_buf[d_samp:, 0] += damped_src[:-d_samp, 0] * float(gl)
        if 1 <= d_r < n_s:
            er_buf[d_r:, 1] += damped_src[:-d_r, 1] * float(gr)
    out_sig = persp_audio * (1.0 - 0.18 * wet_amt) + er_buf * wet_amt
    hop_a = max(256, int(round(0.020 * float(sr))))
    n_ba = (n_s + hop_a - 1) // hop_a
    pad_a = n_ba * hop_a - n_s
    sig_pad = np.pad(out_sig, ((0, pad_a), (0, 0)), mode='edge') if pad_a > 0 else out_sig
    blk_rms = np.sqrt(np.mean(sig_pad.reshape(n_ba, hop_a, 2) ** 2, axis=(1, 2)) + 1e-12)
    ambient_p15 = float(np.percentile(blk_rms, 15.0)) if n_ba >= 2 else float(blk_rms[0])
    target_air_rms = float(10.0 ** (float(spec_cfg['air_floor_db']) / 20.0)) * min(1.35, mix_scale)
    if target_air_rms > ambient_p15 * 1.12 and target_air_rms > 1e-05:
        rng = np.random.RandomState(202608 + int(seed_offset) * 97 + len(spec_cfg['label']))
        white_st = rng.normal(0.0, 1.0, size=(n_s, 2)).astype(np.float32)
        n_spec = np.fft.rfft(white_st, axis=0)
        tilt_mode = spec_cfg['air_tilt']
        if tilt_mode == 'cabin_low':
            air_shape = (freqs / np.sqrt(freqs ** 2 + 55.0 ** 2)) / (1.0 + (freqs / 240.0) ** 1.6)
        elif tilt_mode == 'urban_night':
            air_shape = (freqs / np.sqrt(freqs ** 2 + 70.0 ** 2)) / (1.0 + (freqs / 480.0) ** 1.35)
        elif tilt_mode == 'nature_breeze':
            air_shape = (freqs / np.sqrt(freqs ** 2 + 120.0 ** 2)) / (1.0 + (freqs / 1100.0) ** 1.25)
        elif tilt_mode == 'scifi_deck':
            hum_peak = 1.0 + 1.35 * np.exp(-0.5 * ((freqs - 110.0) / 18.0) ** 2)
            air_shape = hum_peak * (freqs / np.sqrt(freqs ** 2 + 65.0 ** 2)) / (1.0 + (freqs / 620.0) ** 1.45)
        else:
            air_shape = (freqs / np.sqrt(freqs ** 2 + 85.0 ** 2)) / (1.0 + (freqs / 750.0) ** 1.30)
        shaped_air = np.fft.irfft(n_spec * air_shape[:, None], n=n_s, axis=0).astype(np.float32)
        cur_air_rms = float(np.sqrt(np.mean(shaped_air ** 2)) + 1e-09)
        need_rms = math.sqrt(max(0.0, target_air_rms ** 2 - ambient_p15 ** 2))
        shaped_air *= (need_rms / cur_air_rms)
        duck_air_b = np.clip(1.0 - (blk_rms / max(target_air_rms * 8.0, 0.015)), 0.22, 1.0).astype(np.float32)
        duck_air_b = _smooth_block_envelope(duck_air_b, attack_blocks=1.5, release_blocks=6.0)
        centers_a = (np.arange(n_ba, dtype=np.float32) + 0.5) * float(hop_a)
        air_env = np.interp(np.arange(n_s, dtype=np.float32), centers_a, duck_air_b).astype(np.float32)
        out_sig = out_sig + shaped_air * air_env[:, None]
    return out_sig


def apply_cinema_audio_mastering_chain(
    pcm_arr: np.ndarray,
    src_sr: int = 32000,
    target_sr: int = 48000,
    cinema_audio_profile: str = 'Auto (Follow Prompt & Scene)',
    cinema_room_mix: float = 0.55,
    prompt_text: str = '',
    scene_segments: list = None,
    audio_soundtrack_mode: str = 'sfx_and_speech',
) -> tuple:
    if pcm_arr is None or pcm_arr.size == 0:
        return (np.zeros((0, 2), dtype=np.float32), int(target_sr), {'active': False, 'profile_label': 'Empty'})
    w_in = np.nan_to_num(np.asarray(pcm_arr, dtype=np.float32), nan=0.0, posinf=0.0, neginf=0.0)
    if w_in.ndim == 1:
        w_in = np.stack([w_in, w_in], axis=-1)
    elif w_in.shape[1] == 1:
        w_in = np.repeat(w_in, 2, axis=1)
    elif w_in.shape[1] > 2:
        w_in = w_in[:, :2]
    prof_str = str(cinema_audio_profile or 'Auto (Follow Prompt & Scene)').strip()
    if prof_str.lower().startswith('off') or 'raw h3' in prof_str.lower():
        raw_out = w_in.copy()
        raw_pk = float(np.max(np.abs(raw_out))) if raw_out.size > 0 else 0.0
        if raw_pk > 0.98:
            raw_out *= (0.98 / raw_pk)
        return (raw_out, int(src_sr), {'active': False, 'profile_key': 'off', 'profile_label': 'Off (Raw H3)'})

    out_sr = max(32000, int(target_sr or 48000))
    w_48 = _resample_audio_fft_stereo(w_in, int(src_sr or 32000), out_sr)
    n_s = int(w_48.shape[0])
    if n_s < 32:
        return (w_48, out_sr, {'active': False, 'profile_key': 'short', 'profile_label': prof_str})

    eff_mode = str(audio_soundtrack_mode or '').strip() or 'sfx_and_speech'
    w_48 = _suppress_vocal_formant_chatter_in_sfx(w_48, out_sr, eff_mode)
    if w_48.ndim == 1:
        w_48 = np.stack([w_48, w_48], axis=-1)

    freqs = np.fft.rfftfreq(n_s, d=1.0 / float(out_sr)).astype(np.float32)
    spec = np.fft.rfft(w_48, axis=0)
    hp_80 = (freqs ** 2) / (freqs ** 2 + 80.0 ** 2 + 1e-06)
    mix_clamped = max(0.0, min(1.0, float(cinema_room_mix if cinema_room_mix is not None else 0.55)))
    air_boost = 1.0 + (0.14 * (0.4 + 0.6 * mix_clamped)) / (1.0 + np.exp(-(freqs - 9200.0) / 1400.0)) * (1.0 / (1.0 + (freqs / 16800.0) ** 6))
    spec_clean = spec * (hp_80 * air_boost)[:, None]
    w_clean = np.fft.irfft(spec_clean, n=n_s, axis=0).astype(np.float32)

    sib_mask = ((freqs >= 5400.0) & (freqs <= 8800.0)).astype(np.float32)[:, None]
    body_mask = ((freqs >= 260.0) & (freqs <= 4200.0)).astype(np.float32)[:, None]
    sib_band = np.fft.irfft(spec_clean * sib_mask, n=n_s, axis=0).astype(np.float32)
    body_band = np.fft.irfft(spec_clean * body_mask, n=n_s, axis=0).astype(np.float32)
    hop_ds = max(64, int(round(0.005 * float(out_sr))))
    n_b_ds = (n_s + hop_ds - 1) // hop_ds
    pad_ds = n_b_ds * hop_ds - n_s
    sib_p = np.pad(sib_band, ((0, pad_ds), (0, 0)), mode='edge') if pad_ds > 0 else sib_band
    bod_p = np.pad(body_band, ((0, pad_ds), (0, 0)), mode='edge') if pad_ds > 0 else body_band
    sib_rms = np.sqrt(np.mean(sib_p.reshape(n_b_ds, hop_ds, 2) ** 2, axis=(1, 2)) + 1e-12)
    bod_rms = np.sqrt(np.mean(bod_p.reshape(n_b_ds, hop_ds, 2) ** 2, axis=(1, 2)) + 1e-12)
    sib_thresh = np.maximum(0.018, bod_rms * 0.58)
    sib_atten_b = np.where(sib_rms > sib_thresh, np.maximum(0.46, sib_thresh / np.maximum(sib_rms, 1e-06)), 1.0).astype(np.float32)
    sib_atten_b = _smooth_block_envelope(sib_atten_b, attack_blocks=0.8, release_blocks=3.5)
    ds_centers = (np.arange(n_b_ds, dtype=np.float32) + 0.5) * float(hop_ds)
    sib_gain_s = np.interp(np.arange(n_s, dtype=np.float32), ds_centers, sib_atten_b).astype(np.float32)
    w_deessed = w_clean - sib_band * (1.0 - sib_gain_s)[:, None]

    hop_lufs = max(256, int(round(0.050 * float(out_sr))))
    n_b_lufs = (n_s + hop_lufs - 1) // hop_lufs
    pad_lufs = n_b_lufs * hop_lufs - n_s
    w_lp = np.pad(w_deessed, ((0, pad_lufs), (0, 0)), mode='edge') if pad_lufs > 0 else w_deessed
    blk_lufs_rms = np.sqrt(np.mean(w_lp.reshape(n_b_lufs, hop_lufs, 2) ** 2, axis=(1, 2)) + 1e-12)
    p95_rms = float(np.percentile(blk_lufs_rms, 95.0)) if n_b_lufs >= 2 else float(blk_lufs_rms[0])
    if p95_rms >= 2.2e-03:
        gate_thr = max(1.8e-03, 0.20 * p95_rms)
        active_blks = blk_lufs_rms[blk_lufs_rms >= gate_thr]
        gated_rms = float(np.sqrt(np.mean(active_blks ** 2))) if active_blks.size > 0 else p95_rms
        target_rms = 0.141
        norm_gain = max(0.28, min(3.98, target_rms / max(gated_rms, 1e-06)))
    elif p95_rms > 1e-05:
        norm_gain = min(1.68, 0.045 / max(p95_rms, 1e-06))
    else:
        norm_gain = 1.0
    w_norm = w_deessed * float(norm_gain)

    hop_comp = max(48, int(round(0.002 * float(out_sr))))
    n_b_comp = (n_s + hop_comp - 1) // hop_comp
    pad_comp = n_b_comp * hop_comp - n_s
    w_cp = np.pad(w_norm, ((0, pad_comp), (0, 0)), mode='edge') if pad_comp > 0 else w_norm
    comp_blk_rms = np.sqrt(np.mean(w_cp.reshape(n_b_comp, hop_comp, 2) ** 2, axis=(1, 2)) + 1e-12)
    comp_env = _smooth_block_envelope(comp_blk_rms, attack_blocks=4.0, release_blocks=46.0)
    comp_thr_db = -15.0
    comp_ratio = 2.4
    env_db = 20.0 * np.log10(np.maximum(comp_env, 1e-06))
    over_db = np.maximum(0.0, env_db - comp_thr_db)
    gr_db = -over_db * (1.0 - 1.0 / comp_ratio)
    makeup_db = 1.15 if p95_rms >= 2.2e-03 else 0.0
    comp_gain_b = (10.0 ** ((gr_db + makeup_db) / 20.0)).astype(np.float32)
    c_centers = (np.arange(n_b_comp, dtype=np.float32) + 0.5) * float(hop_comp)
    comp_gain_s = np.interp(np.arange(n_s, dtype=np.float32), c_centers, comp_gain_b).astype(np.float32)
    w_comp = w_norm * comp_gain_s[:, None]

    segs = scene_segments if isinstance(scene_segments, list) and len(scene_segments) >= 1 else [{'start_ratio': 0.0, 'end_ratio': 1.0, 'prompt': str(prompt_text or '')}]
    seg_infos = []
    for seg_d in segs:
        seg_p = str(seg_d.get('prompt') or prompt_text or '')
        info = _infer_cinema_room_profile_and_perspective(seg_p, explicit_profile=prof_str)
        seg_infos.append((float(seg_d.get('start_ratio', 0.0)), float(seg_d.get('end_ratio', 1.0)), info))

    distinct_keys = {(inf['profile_key'], inf['perspective']) for (_, _, inf) in seg_infos}
    if len(seg_infos) <= 1 or len(distinct_keys) <= 1:
        primary_info = seg_infos[0][2]
        w_room = _synthesize_room_early_reflections_and_air(w_comp, out_sr, primary_info, mix_clamped, seed_offset=0)
        applied_profiles = [f"{primary_info['profile_label']} ({primary_info['perspective']})"]
    else:
        xf_half = max(64, int(round(0.11 * float(out_sr))))
        w_room = np.zeros_like(w_comp)
        weight_sum = np.zeros((n_s, 1), dtype=np.float32)
        applied_profiles = []
        n_seg_tot = len(seg_infos)
        for idx_sg, (r0, r1, inf_sg) in enumerate(seg_infos):
            applied_profiles.append(f"{inf_sg['profile_label']} ({inf_sg['perspective']})")
            s0 = max(0, int(round(r0 * float(n_s)))) if idx_sg > 0 else 0
            s1 = min(n_s, int(round(r1 * float(n_s)))) if idx_sg < n_seg_tot - 1 else n_s
            ext0 = max(0, s0 - xf_half) if idx_sg > 0 else 0
            ext1 = min(n_s, s1 + xf_half) if idx_sg < n_seg_tot - 1 else n_s
            if ext1 <= ext0 + 16:
                continue
            sub_rendered = _synthesize_room_early_reflections_and_air(w_comp[ext0:ext1], out_sr, inf_sg, mix_clamped, seed_offset=idx_sg)
            sub_len = ext1 - ext0
            win_w = np.ones(sub_len, dtype=np.float32)
            if idx_sg > 0 and s0 > ext0:
                fi_n = min(sub_len, (s0 - ext0) * 2)
                if fi_n >= 8:
                    win_w[:fi_n] = 0.5 * (1.0 - np.cos(np.linspace(0.0, np.pi, fi_n, dtype=np.float32)))
            if idx_sg < n_seg_tot - 1 and ext1 > s1:
                fo_n = min(sub_len, (ext1 - s1) * 2)
                if fo_n >= 8:
                    win_w[-fo_n:] *= 0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, fo_n, dtype=np.float32)))
            w_room[ext0:ext1] += sub_rendered * win_w[:, None]
            weight_sum[ext0:ext1] += win_w[:, None]
        w_room = w_room / np.maximum(weight_sum, 1e-05)
        primary_info = seg_infos[0][2]

    w_master = _apply_lookahead_true_peak_limiter(w_room, sr=out_sr, ceiling_linear=0.8414, lookahead_ms=5.0, release_ms=75.0)
    diag = {
        'active': True,
        'profile_key': primary_info['profile_key'],
        'profile_label': primary_info['profile_label'],
        'perspective': primary_info['perspective'],
        'applied_scene_profiles': applied_profiles,
        'room_mix': round(mix_clamped, 3),
        'norm_gain': round(float(norm_gain), 3),
        'peak_linear': round(float(np.max(np.abs(w_master))), 4),
    }
    return (w_master, out_sr, diag)


def _ez_median_filter_1d(arr_2d: np.ndarray, size: int, axis: int) -> np.ndarray:
    k = max(3, int(size) | 1)
    try:
        from scipy.ndimage import median_filter as _sci_med
        sz = (k, 1) if axis == 0 else (1, k)
        return _sci_med(arr_2d, size=sz, mode='nearest').astype(np.float32, copy=False)
    except Exception:
        pad = k // 2
        if axis == 0:
            padded = np.pad(arr_2d, ((pad, pad), (0, 0)), mode='edge')
            win = np.lib.stride_tricks.sliding_window_view(padded, k, axis=0)
            return np.median(win, axis=-1).astype(np.float32, copy=False)
        padded = np.pad(arr_2d, ((0, 0), (pad, pad)), mode='edge')
        win = np.lib.stride_tricks.sliding_window_view(padded, k, axis=1)
        return np.median(win, axis=-1).astype(np.float32, copy=False)


def _try_local_demucs_vocal_isolate(
    arr_stereo_48k: np.ndarray,
    sr: int = 48000,
) -> Optional[np.ndarray]:
    """
    Optional Tier-1 local-only Demucs (htdemucs) vocal isolator.
    Executes ONLY if `demucs` is installed AND `htdemucs` weights already exist in local torch cache
    (never triggers unexpected network downloads during render or stitch).
    """
    try:
        import importlib.util
        if importlib.util.find_spec('demucs') is None:
            return None
        hub_dir = Path(torch.hub.get_dir()) / 'checkpoints'
        if not hub_dir.is_dir():
            return None
        # htdemucs canonical checkpoint hash prefix is 955717e8
        has_local_htdemucs = any(
            p.is_file() and p.stat().st_size > 10_000_000 and ('955717e8' in p.name or 'htdemucs' in p.name.lower())
            for p in hub_dir.glob('*.th')
        )
        if not has_local_htdemucs:
            return None
        from demucs.pretrained import get_model as _demucs_get_model
        from demucs.apply import apply_model as _demucs_apply_model
        model = _demucs_get_model('htdemucs')
        dev = comfy.model_management.get_torch_device() if torch.cuda.is_available() else torch.device('cpu')
        model = model.to(dev)
        model.eval()
        src_sr = int(sr or 48000)
        mdl_sr = int(getattr(model, 'samplerate', 44100) or 44100)
        wav_np = np.asarray(arr_stereo_48k, dtype=np.float32)
        if wav_np.ndim == 1:
            wav_np = np.stack([wav_np, wav_np], axis=-1)
        n_orig = int(wav_np.shape[0])
        if src_sr != mdl_sr:
            n_rs = max(64, int(round(n_orig * float(mdl_sr) / float(src_sr))))
            t_old = np.linspace(0.0, 1.0, n_orig, dtype=np.float32)
            t_new = np.linspace(0.0, 1.0, n_rs, dtype=np.float32)
            wav_rs = np.stack([np.interp(t_new, t_old, wav_np[:, 0]), np.interp(t_new, t_old, wav_np[:, 1])], axis=-1).astype(np.float32)
        else:
            wav_rs = wav_np
        wav_t = torch.from_numpy(wav_rs.T.copy()).unsqueeze(0).to(dev)  # (1, 2, T)
        with torch.no_grad():
            stems = _demucs_apply_model(model, wav_t, shifts=0, split=True, overlap=0.2, progress=False)
        sources = list(getattr(model, 'sources', ['drums', 'bass', 'other', 'vocals']))
        v_idx = sources.index('vocals') if 'vocals' in sources else -1
        vox_np = stems[0, v_idx].detach().float().cpu().numpy().T  # (T, 2)
        del stems, wav_t, model
        if torch.cuda.is_available():
            try:
                torch.cuda.empty_cache()
            except Exception:
                pass
        if vox_np.shape[0] != n_orig:
            t_old = np.linspace(0.0, 1.0, int(vox_np.shape[0]), dtype=np.float32)
            t_new = np.linspace(0.0, 1.0, n_orig, dtype=np.float32)
            vox_np = np.stack([np.interp(t_new, t_old, vox_np[:, 0]), np.interp(t_new, t_old, vox_np[:, 1])], axis=-1).astype(np.float32)
        return vox_np.astype(np.float32, copy=False)
    except Exception:
        return None


def suppress_leaked_music_preserve_speech_sfx(
    audio_48k: np.ndarray,
    sr: int = 48000,
    window_vocal_flags: list = None,
    strength: float = 0.88,
    bgm_underlay_mode: bool = False,
    scene_has_dialogue: Optional[bool] = None,
) -> Tuple[np.ndarray, Dict[str, Any]]:
    """
    Studio-grade model-music suppressor that strips leaked MiniMax H3 music (piano chords/arpeggios,
    synth pads, strings, cello/bass drones) while preserving spoken dialogue and physical foley SFX.

    When `bgm_underlay_mode=True` (external Suno/local BGM owns the musical score):
      - Tier-1: Uses local-cached Demucs `htdemucs` neural vocal isolation if installed & cached.
      - Tier-2 (always-on CPU pure-NumPy): 5-stage Sub-155Hz drone high-pass + Dual-Scale HPSS
        (0.48s pads + 0.17s piano notes) + Narrowband Tonal-Peak attenuation + Mid/Side stereo
        reverb stripping + Syllabic Voice-Activity Gate (60ms attack / 320ms release) so inter-line
        pauses and silent scenes never leak competing model music under the user's BGM.
    """
    diag: Dict[str, Any] = {
        'applied': False,
        'attenuation_db': 0.0,
        'strength': float(strength),
        'bgm_underlay_mode': bool(bgm_underlay_mode),
        'method': 'none',
    }
    if audio_48k is None:
        return (audio_48k, diag)
    arr = np.nan_to_num(np.asarray(audio_48k, dtype=np.float32), nan=0.0, posinf=0.0, neginf=0.0)
    orig_1d = (arr.ndim == 1)
    if orig_1d:
        arr = np.stack([arr, arr], axis=-1)
    n_s = int(arr.shape[0])
    sr_i = max(8000, int(sr or 48000))
    s_amt = float(np.clip(float(strength or 0.88), 0.0, 1.0))
    if n_s < 4096 or s_amt <= 0.02:
        return (arr[:, 0] if orig_1d else arr, diag)

    rms_in = float(np.sqrt(np.mean(arr * arr) + 1e-12))

    # Tier-1 optional neural vocal stem isolation when external BGM owns the music bed
    if bool(bgm_underlay_mode) and (scene_has_dialogue is not False):
        demucs_vox = _try_local_demucs_vocal_isolate(arr, sr=sr_i)
        if demucs_vox is not None and int(demucs_vox.shape[0]) == n_s:
            # Blend pure Demucs vocals with a whisper of transient broadband foley from residual
            resid = arr - demucs_vox
            # Keep only crisp non-musical high-passed transient foley at -16 dB
            n_fft_r = 2048 if sr_i >= 32000 else 1024
            r_mid = 0.5 * (resid[:, 0] + resid[:, 1])
            spec_r = np.fft.rfft(r_mid)
            f_r = np.fft.rfftfreq(n_s, d=1.0 / float(sr_i)).astype(np.float32)
            hp_r = (1.0 / (1.0 + np.exp(-(f_r - 220.0) / 35.0))).astype(np.float32)
            foley_hint = np.fft.irfft(spec_r * hp_r, n=n_s).astype(np.float32) * 0.08
            out_demucs = np.clip(demucs_vox + np.stack([foley_hint, foley_hint], axis=-1), -0.99, 0.99).astype(np.float32)
            rms_out_d = float(np.sqrt(np.mean(out_demucs * out_demucs) + 1e-12))
            att_db_d = float(20.0 * np.log10(max(rms_out_d, 1e-9) / max(rms_in, 1e-9)))
            diag = {
                'applied': True,
                'attenuation_db': round(att_db_d, 2),
                'strength': round(s_amt, 3),
                'bgm_underlay_mode': True,
                'method': 'neural_demucs_htdemucs',
            }
            return (out_demucs[:, 0] if orig_1d else out_demucs, diag)

    n_fft = 2048 if sr_i >= 32000 else 1024
    hop = n_fft // 4
    win = np.hanning(n_fft).astype(np.float32)

    pad_len = n_fft
    sig_pad = np.pad(arr, ((pad_len, pad_len), (0, 0)), mode='reflect')
    n_pad = int(sig_pad.shape[0])
    n_frames = 1 + max(0, (n_pad - n_fft) // hop)
    if n_frames < 8:
        return (arr[:, 0] if orig_1d else arr, diag)

    mid_sig = 0.5 * (sig_pad[:, 0] + sig_pad[:, 1])
    side_sig = 0.5 * (sig_pad[:, 0] - sig_pad[:, 1])

    def _stft_1d(x_1d: np.ndarray) -> np.ndarray:
        idx = (np.arange(n_fft, dtype=np.int64)[None, :] + (np.arange(n_frames, dtype=np.int64) * hop)[:, None])
        frames = x_1d[idx] * win[None, :]
        return np.fft.rfft(frames, n=n_fft, axis=1).T  # (F, T)

    def _istft_1d(spec_ft: np.ndarray) -> np.ndarray:
        frames_t = np.fft.irfft(spec_ft.T, n=n_fft, axis=1).astype(np.float32) * win[None, :]
        out = np.zeros(n_pad, dtype=np.float32)
        norm = np.zeros(n_pad, dtype=np.float32)
        win_sq = win * win
        for t_i in range(n_frames):
            st = t_i * hop
            out[st:st + n_fft] += frames_t[t_i]
            norm[st:st + n_fft] += win_sq
        out = out / np.maximum(norm, 1e-6)
        return out[pad_len:pad_len + n_s]

    S_m = _stft_1d(mid_sig)
    S_s = _stft_1d(side_sig)
    mag_m = np.abs(S_m).astype(np.float32)
    mag_s = np.abs(S_s).astype(np.float32)

    # Dual-scale temporal median:
    # - Long (~480ms): isolates sustained synth pads, orchestral strings, bass drones
    # - Short (~170ms): isolates piano arpeggios, chord notes, plucked strings
    t_kernel = max(15, min(61, int(round(0.48 * float(sr_i) / float(hop))) | 1))
    t_kernel_short = max(7, min(23, int(round(0.17 * float(sr_i) / float(hop))) | 1))
    f_kernel = max(11, min(31, int(round(445.0 * float(n_fft) / float(sr_i))) | 1))

    H_m = _ez_median_filter_1d(mag_m, t_kernel, axis=1)
    P_m = _ez_median_filter_1d(mag_m, f_kernel, axis=0)
    harm_long_m = (H_m * H_m) / (H_m * H_m + P_m * P_m + 1e-12)

    H_m_short = _ez_median_filter_1d(mag_m, t_kernel_short, axis=1)
    harm_short_m = (H_m_short * H_m_short) / (H_m_short * H_m_short + P_m * P_m + 1e-12)
    # Narrowband tonal prominence catches piano/cello/synth overtone spikes even on note attacks
    tonal_ratio_m = mag_m / (P_m + 1e-6)
    tonal_m = np.clip((tonal_ratio_m - (2.1 if bool(bgm_underlay_mode) else 2.35)) / 3.4, 0.0, 1.0).astype(np.float32)
    harm_m = np.maximum(harm_long_m, (0.88 if bool(bgm_underlay_mode) else 0.78) * harm_short_m).astype(np.float32)

    H_s = _ez_median_filter_1d(mag_s, t_kernel, axis=1)
    P_s = _ez_median_filter_1d(mag_s, f_kernel, axis=0)
    harm_s = (H_s * H_s) / (H_s * H_s + P_s * P_s + 1e-12)
    H_s_short = _ez_median_filter_1d(mag_s, t_kernel_short, axis=1)
    harm_s_short = (H_s_short * H_s_short) / (H_s_short * H_s_short + P_s * P_s + 1e-12)
    harm_s = np.maximum(harm_s, (0.90 if bool(bgm_underlay_mode) else 0.80) * harm_s_short).astype(np.float32)

    freqs = np.fft.rfftfreq(n_fft, d=1.0 / float(sr_i)).astype(np.float32)
    speech_bins = (freqs >= 200.0) & (freqs <= 3800.0)
    low_drone_bins = (freqs >= 35.0) & (freqs <= 165.0)
    cons_bins = (freqs >= 1400.0) & (freqs <= 5800.0)
    sub_bass_w = (1.0 / (1.0 + np.exp((freqs - 140.0) / 18.0))).astype(np.float32)[:, None]
    speech_band_w = (
        (1.0 / (1.0 + np.exp(-(freqs - 180.0) / 28.0)))
        * (1.0 / (1.0 + np.exp((freqs - 4400.0) / 380.0)))
    ).astype(np.float32)[:, None]

    # Speech syllable modulation detector: human dialogue modulates at 3-10 Hz, whereas sustained synth/piano pads stay flat
    sp_env = np.sqrt(np.mean(mag_m[speech_bins, :] ** 2, axis=0) + 1e-12)
    mod_k = max(9, min(31, int(round(0.24 * float(sr_i) / float(hop))) | 1))
    pad_e = mod_k // 2
    sp_pad = np.pad(sp_env, (pad_e, pad_e), mode='edge')
    sp_win = np.lib.stride_tricks.sliding_window_view(sp_pad, mod_k)
    sp_mean = np.mean(sp_win, axis=-1) + 1e-9
    sp_std = np.std(sp_win, axis=-1)
    mod_ratio = sp_std / sp_mean
    # Require both noticeable level and syllabic modulation to protect sustained vocal formants
    env_floor = max(float(np.percentile(sp_env, 25)) * 1.4, 1e-4)
    speech_level_gate = np.clip((sp_env - env_floor) / (env_floor * 3.0 + 1e-6), 0.0, 1.0)
    speech_prot = (np.clip((mod_ratio - 0.22) / 0.35, 0.0, 1.0) * speech_level_gate).astype(np.float32)[None, :]

    # Multi-feature Syllabic VAD for External-BGM Underlay Mode (distinguishes center-panned spoken dialogue from piano/synth swells)
    vad_env_1d = None
    if bool(bgm_underlay_mode):
        if scene_has_dialogue is False:
            speech_prot = np.zeros((1, n_frames), dtype=np.float32)
            vad_env_1d = np.zeros(n_frames, dtype=np.float32)
        else:
            sp_side_env = np.sqrt(np.mean(mag_s[speech_bins, :] ** 2, axis=0) + 1e-12)
            low_mid_env = np.sqrt(np.mean(mag_m[low_drone_bins, :] ** 2, axis=0) + 1e-12)
            # 1) Mid-channel dominance (stereo-reverb-tolerant so cinema_room_mix never collapses soft speech)
            mid_side_ratio = sp_env / (sp_side_env + 1e-6)
            mid_dom = np.clip((mid_side_ratio - 0.90) / 1.25, 0.0, 1.0)
            mid_dom = np.where(mid_side_ratio >= 0.85, np.maximum(mid_dom, 0.35), mid_dom)
            # 2) Speech-band vs sub-165Hz drone balance
            band_dom = np.clip((sp_env / (low_mid_env + 1e-6) - 0.50) / 1.05, 0.22, 1.0)
            # 3) Consonant / formant spectral flux (rapid syllable transitions vs decaying chords)
            mag_cons = mag_m[cons_bins, :]
            diff_cons = np.maximum(0.0, np.diff(mag_cons, axis=1, prepend=mag_cons[:, :1]))
            cons_flux = np.mean(diff_cons, axis=0) / (np.mean(mag_cons, axis=0) + 1e-6)
            flux_score = np.clip((cons_flux - 0.14) / 0.30, 0.0, 1.0)
            # 4) Syllabic modulation score
            mod_score = np.clip((mod_ratio - 0.16) / 0.28, 0.0, 1.0)
            # 5) Adaptive energy gate tuned to preserve soft whispered phrases (-10 dB below louder words)
            sp_p90 = max(float(np.percentile(sp_env, 92)), 1e-4)
            sp_p20 = float(np.percentile(sp_env, 20))
            lvl_thresh = max(sp_p20 * 1.25, sp_p90 * 0.055, 1.0e-4)
            vad_lvl = np.clip((sp_env - lvl_thresh) / (max(sp_p90 * 0.15, lvl_thresh * 1.35) + 1e-6), 0.0, 1.0)
            # 6) Breathy whisper cue (1.1-5.6 kHz non-tonal consonant/fricative air) so soft whispers never get gated out
            whisp_bins = (freqs >= 1100.0) & (freqs <= 5600.0)
            whisp_env = np.sqrt(np.mean(mag_m[whisp_bins, :] ** 2, axis=0) + 1e-12)
            whisp_p90 = max(float(np.percentile(whisp_env, 92)), 1e-4)
            whisp_p20 = float(np.percentile(whisp_env, 20))
            whisp_thresh = max(whisp_p20 * 1.25, whisp_p90 * 0.06, 8.0e-5)
            whisp_lvl = np.clip((whisp_env - whisp_thresh) / (max(whisp_p90 * 0.16, whisp_thresh * 1.40) + 1e-6), 0.0, 1.0)
            whisp_non_tonal = np.clip(1.0 - np.mean(tonal_m[whisp_bins, :], axis=0) * 1.40, 0.0, 1.0)
            whisp_cue = np.clip(whisp_lvl * whisp_non_tonal * (0.55 + 0.45 * flux_score), 0.0, 1.0)

            speech_feat = np.clip(
                0.38 * mod_score + 0.30 * mid_dom + 0.32 * np.maximum(flux_score, whisp_cue * 0.85),
                0.0,
                1.0,
            )
            raw_vad = (np.maximum(vad_lvl * speech_feat, 0.82 * whisp_cue * mid_dom) * band_dom).astype(np.float32)

            # Lookahead max (~55ms) so initial whispered consonants/plosives are never clipped
            la_f = max(2, min(10, int(round(0.055 * float(sr_i) / float(hop)))))
            raw_la = raw_vad.copy()
            for shift_i in range(1, la_f + 1):
                raw_la[:-shift_i] = np.maximum(raw_la[:-shift_i], raw_vad[shift_i:])

            # Smooth asymmetric attack (~45ms) / hold-release (~480ms) so soft whispered sentences never pump mid-phrase
            atk_alpha = float(1.0 - math.exp(-float(hop) / max(1e-4, 0.045 * float(sr_i))))
            rel_alpha = float(1.0 - math.exp(-float(hop) / max(1e-4, 0.480 * float(sr_i))))
            vad_env_1d = np.zeros(n_frames, dtype=np.float32)
            cur_v = float(raw_la[0]) if n_frames > 0 else 0.0
            for t_i in range(n_frames):
                tgt_v = float(raw_la[t_i])
                a_c = atk_alpha if tgt_v > cur_v else rel_alpha
                cur_v = cur_v + a_c * (tgt_v - cur_v)
                vad_env_1d[t_i] = cur_v
            vad_env_1d = np.clip(vad_env_1d * 1.32, 0.0, 1.0).astype(np.float32)
            speech_prot = np.maximum(speech_prot * vad_env_1d[None, :], (vad_env_1d[None, :] ** 0.80)).astype(np.float32)

    # If window_vocal_flags explicitly mark non-vocal windows, relax speech protection on silent/foley-only stretches
    if isinstance(window_vocal_flags, list) and len(window_vocal_flags) > 0:
        w_n = len(window_vocal_flags)
        t_pos = np.linspace(0.0, float(w_n) - 1e-4, n_frames, dtype=np.float32)
        w_idx = np.clip(t_pos.astype(np.int64), 0, w_n - 1)
        non_voc_floor = 0.0 if bool(bgm_underlay_mode) else 0.15
        voc_allow = np.asarray([1.0 if bool(window_vocal_flags[int(wi)]) else non_voc_floor for wi in w_idx], dtype=np.float32)[None, :]
        speech_prot = speech_prot * voc_allow
        if vad_env_1d is not None:
            vad_env_1d = (vad_env_1d * voc_allow[0]).astype(np.float32)

    if bool(bgm_underlay_mode):
        # External BGM owns the musical score & sustained low-end, while REAL physical SFX
        # (car door slams, latch clicks, footsteps, switches, rain) MUST be preserved cleanly!
        # 1) Dynamic Sub-155 Hz Drone-Only High-Pass + Sub-32Hz DC guard:
        #    - Strips 100% of sustained MiniMax H3 cello/bass/synth drones (<155 Hz, high harm_m/tonal_m)
        #    - Preserves short impulsive physical low-end thuds (45-175 Hz car door slam, heavy footstep)
        #      identified by low harmonicity/tonality + sharp percussive onset flux!
        dc_guard_m = (1.0 / (1.0 + np.exp(-(freqs - 32.0) / 6.0))).astype(np.float32)[:, None]
        hp_bgm_m = (1.0 / (1.0 + np.exp(-(freqs - 155.0) / 16.0))).astype(np.float32)[:, None]
        foley_trans_raw = np.clip(1.0 - np.maximum(harm_m, tonal_m), 0.0, 1.0).astype(np.float32)
        perc_ratio_m = ((P_m * P_m) / (H_m_short * H_m_short + P_m * P_m + 1e-12)).astype(np.float32)
        # Broadband & low-thud onset flux (positive spectral rise across frames)
        diff_all_m = np.maximum(0.0, np.diff(mag_m, axis=1, prepend=mag_m[:, :1]))
        bb_bins = (freqs >= 60.0) & (freqs <= 5200.0)
        bb_flux = np.mean(diff_all_m[bb_bins, :], axis=0) / (np.mean(mag_m[bb_bins, :], axis=0) + 1e-6)
        bb_rms = np.sqrt(np.mean(mag_m[bb_bins, :] ** 2, axis=0) + 1e-12)
        bb_p30 = float(np.percentile(bb_rms, 30)) if n_frames > 0 else 0.0
        bb_p95 = max(float(np.percentile(bb_rms, 95)) if n_frames > 0 else 1e-4, 1e-4)
        bb_lvl_gate = np.clip((bb_rms - max(bb_p30 * 1.35, 1.2e-4)) / (max(bb_p95 * 0.22, 2e-4)), 0.0, 1.0)
        # Expand transient onset slightly forward (~95ms decay) so natural impact body & latch tail stay intact
        raw_sfx_onset = (np.clip((bb_flux - 0.14) / 0.28, 0.0, 1.0) * bb_lvl_gate).astype(np.float32)
        sfx_onset_env = np.zeros(n_frames, dtype=np.float32)
        sfx_rel = float(1.0 - math.exp(-float(hop) / max(1e-4, 0.130 * float(sr_i))))
        sfx_cur = 0.0
        for _ti in range(n_frames):
            _v = float(raw_sfx_onset[_ti])
            sfx_cur = _v if _v > sfx_cur else (sfx_cur + sfx_rel * (_v - sfx_cur))
            sfx_onset_env[_ti] = sfx_cur
        # Short lookahead (~25ms) so initial transient attack of a door slam / click is never shaved off
        _sfx_la = max(1, min(4, int(round(0.025 * float(sr_i) / float(hop)))))
        for _sh in range(1, _sfx_la + 1):
            sfx_onset_env[:-_sh] = np.maximum(sfx_onset_env[:-_sh], sfx_onset_env[_sh:])

        low_thud_bins = (freqs >= 42.0) & (freqs <= 175.0)
        low_flux = np.mean(diff_all_m[low_thud_bins, :], axis=0) / (np.mean(mag_m[low_thud_bins, :], axis=0) + 1e-6)
        low_rms = np.sqrt(np.mean(mag_m[low_thud_bins, :] ** 2, axis=0) + 1e-12)
        low_p30 = float(np.percentile(low_rms, 30)) if n_frames > 0 else 0.0
        low_lvl_gate = np.clip((low_rms - max(low_p30 * 1.35, 1.0e-4)) / (max(float(np.percentile(low_rms, 95)) * 0.25 if n_frames > 0 else 2e-4, 2e-4)), 0.0, 1.0)
        raw_low_thud = (np.clip((low_flux - 0.13) / 0.25, 0.0, 1.0) * low_lvl_gate).astype(np.float32)
        low_thud_env = np.zeros(n_frames, dtype=np.float32)
        lt_cur = 0.0
        for _ti in range(n_frames):
            _v = float(raw_low_thud[_ti])
            lt_cur = _v if _v > lt_cur else (lt_cur + sfx_rel * (_v - lt_cur))
            low_thud_env[_ti] = lt_cur
        for _sh in range(1, _sfx_la + 1):
            low_thud_env[:-_sh] = np.maximum(low_thud_env[:-_sh], low_thud_env[_sh:])

        # Percussive physical SFX mask (strictly non-harmonic & non-tonal!)
        sfx_perc_2d = np.clip(foley_trans_raw * (0.45 + 0.55 * perc_ratio_m), 0.0, 1.0).astype(np.float32)
        low_thud_pass = np.clip(sfx_perc_2d * np.maximum(low_thud_env[None, :], 0.80 * sfx_onset_env[None, :]), 0.0, 0.94).astype(np.float32)
        hp_eff_m = (dc_guard_m * np.maximum(np.maximum(0.03, hp_bgm_m), low_thud_pass)).astype(np.float32)

        # 2) Combine dual-scale harmonic + narrowband tonal energy (extra aggressive outside speech)
        non_speech_2d = np.clip(1.0 - speech_band_w * speech_prot, 0.0, 1.0)
        music_likelihood_m = np.clip(
            np.maximum(harm_m, tonal_m * (0.42 + 0.58 * non_speech_2d)),
            0.0,
            1.0,
        ).astype(np.float32)
        mid_supp_strength = np.clip(
            s_amt * (0.98 * (1.0 - 0.62 * speech_band_w * speech_prot) + 0.04 * sub_bass_w),
            0.0,
            0.985,
        )
        m_floor = 0.018 if (scene_has_dialogue is False) else 0.028
        mask_m = np.clip(1.0 - mid_supp_strength * (music_likelihood_m ** 1.10), m_floor, 1.0).astype(np.float32)
        mask_m = mask_m * hp_eff_m
        # 3) SFX-Preserving Inter-Line / Silent-Scene Music Gate:
        #    - Crushes leaked harmonic/tonal piano attacks & synth pads to -28 dB during pauses
        #    - Preserves real percussive/broadband physical SFX (car door slam, footsteps, clicks, rustle) up to ~95%!
        if vad_env_1d is not None:
            vad_2d = vad_env_1d[None, :]
            sfx_transient_open = np.clip(
                (sfx_perc_2d ** 1.25) * (0.30 + 0.70 * np.maximum(sfx_onset_env[None, :], low_thud_env[None, :])),
                0.0,
                1.0,
            ).astype(np.float32)
            base_pause_floor = 0.040 if (scene_has_dialogue is False) else 0.130
            pause_bed = np.clip(base_pause_floor + 0.86 * sfx_transient_open, base_pause_floor, 0.96).astype(np.float32)
            pause_gate = np.clip(pause_bed + (1.0 - pause_bed) * vad_2d, 0.035, 1.0).astype(np.float32)
            mask_m = mask_m * pause_gate

        # 4) Wide-stereo Side channel: external BGM provides stereo width; strip model stereo piano/pad reverb wash
        #    while allowing genuine stereo physical SFX transients to retain natural spatial snap
        hp_bgm_s = (1.0 / (1.0 + np.exp(-(freqs - 200.0) / 28.0))).astype(np.float32)[:, None]
        mask_s = np.clip(1.0 - (s_amt * 0.97) * (harm_s ** 0.95), 0.02, 1.0).astype(np.float32)
        side_base_trim = 0.14 if (scene_has_dialogue is False) else 0.18
        side_sfx_open = np.clip(side_base_trim + 0.52 * (1.0 - harm_s) * sfx_onset_env[None, :], side_base_trim, 0.72).astype(np.float32)
        mask_s = (mask_s * np.maximum(hp_bgm_s, 0.65 * low_thud_pass) * side_sfx_open).astype(np.float32)
    else:
        # Standalone dry mode (pre-reverb): preserve whispery dialogue, natural breath & stereo room tone,
        # while stripping both sustained pads (480ms) AND short piano chords/arpeggios (170ms + narrowband tonal peaks).
        non_speech_2d = np.clip(1.0 - speech_band_w * speech_prot, 0.0, 1.0)
        music_likelihood_m = np.clip(
            np.maximum(harm_m, tonal_m * (0.35 + 0.50 * non_speech_2d)),
            0.0,
            1.0,
        ).astype(np.float32)
        mid_supp_strength = s_amt * (
            0.94 * (1.0 - 0.62 * speech_band_w * speech_prot)
            + 0.08 * sub_bass_w
        )
        mid_supp_strength = np.clip(mid_supp_strength, 0.0, 0.96)
        mask_m = np.clip(1.0 - mid_supp_strength * (music_likelihood_m ** 1.15), 0.06, 1.0).astype(np.float32)
        mask_m = mask_m * (1.0 - 0.62 * s_amt * sub_bass_w * music_likelihood_m)

        side_sub_w = (1.0 / (1.0 + np.exp((freqs - 180.0) / 24.0))).astype(np.float32)[:, None]
        mask_s = np.clip(1.0 - (s_amt * 0.94) * (harm_s ** 1.05), 0.05, 1.0).astype(np.float32)
        mask_s = mask_s * (1.0 - 0.68 * s_amt * side_sub_w * harm_s)

    # Smooth masks over time (and light 3-bin freq smoothing in bgm_underlay_mode) to eliminate metallic flutter
    if n_frames >= 7 and bool(bgm_underlay_mode):
        k5 = np.array([0.10, 0.22, 0.36, 0.22, 0.10], dtype=np.float32)
        mask_m = np.apply_along_axis(lambda r: np.convolve(np.pad(r, (2, 2), mode='edge'), k5, mode='valid'), 1, mask_m).astype(np.float32)
        mask_s = np.apply_along_axis(lambda r: np.convolve(np.pad(r, (2, 2), mode='edge'), k5, mode='valid'), 1, mask_s).astype(np.float32)
        kf3 = np.array([0.20, 0.60, 0.20], dtype=np.float32)
        mask_m = np.apply_along_axis(lambda c: np.convolve(np.pad(c, (1, 1), mode='edge'), kf3, mode='valid'), 0, mask_m).astype(np.float32)
    elif n_frames >= 5:
        k3 = np.array([0.22, 0.56, 0.22], dtype=np.float32)
        mask_m = np.apply_along_axis(lambda r: np.convolve(np.pad(r, (1, 1), mode='edge'), k3, mode='valid'), 1, mask_m).astype(np.float32)
        mask_s = np.apply_along_axis(lambda r: np.convolve(np.pad(r, (1, 1), mode='edge'), k3, mode='valid'), 1, mask_s).astype(np.float32)

    clean_m = _istft_1d(S_m * mask_m)
    clean_s = _istft_1d(S_s * mask_s)
    out_stereo = np.stack([clean_m + clean_s, clean_m - clean_s], axis=-1).astype(np.float32)

    rms_out = float(np.sqrt(np.mean(out_stereo * out_stereo) + 1e-12))
    att_db = float(20.0 * np.log10(max(rms_out, 1e-9) / max(rms_in, 1e-9)))
    diag = {
        'applied': True,
        'attenuation_db': round(att_db, 2),
        'strength': round(s_amt, 3),
        'mean_harm_mid': round(float(np.mean(harm_m)), 3),
        'bgm_underlay_mode': bool(bgm_underlay_mode),
        'speech_active_ratio': round(float(np.mean(vad_env_1d >= 0.35)), 3) if vad_env_1d is not None else -1.0,
        'method': 'spectral_hpss_vad_v2' if bool(bgm_underlay_mode) else 'spectral_dual_hpss_tonal_pre_reverb',
    }
    return (out_stereo[:, 0] if orig_1d else out_stereo, diag)


def mix_dialogue_and_bgm_with_midband_ducking(
    dialogue_48k: np.ndarray,
    bgm_48k: np.ndarray,
    bgm_linear_gain: float = 0.063,
    sr: int = 48000,
    enable_midband_ducking: bool = True,
    max_duck_db: float = 3.8,
) -> np.ndarray:
    d_arr = np.asarray(dialogue_48k, dtype=np.float32)
    b_arr = np.asarray(bgm_48k, dtype=np.float32)
    if d_arr.ndim == 1:
        d_arr = np.stack([d_arr, d_arr], axis=-1)
    if b_arr.ndim == 1:
        b_arr = np.stack([b_arr, b_arr], axis=-1)
    n_s = int(d_arr.shape[0])
    if int(b_arr.shape[0]) != n_s:
        b_arr = _loop_audio_array_with_crossfade(b_arr, n_s, int(sr), crossfade_sec=0.75)
    b_scaled = b_arr * float(bgm_linear_gain)
    if (not enable_midband_ducking) or n_s < 128 or float(max_duck_db) <= 0.05:
        return _apply_lookahead_true_peak_limiter(d_arr + b_scaled, sr=int(sr), ceiling_linear=0.86, lookahead_ms=5.0, release_ms=75.0)

    freqs = np.fft.rfftfreq(n_s, d=1.0 / float(sr)).astype(np.float32)
    lo_edge = 1.0 / (1.0 + np.exp(-(freqs - 300.0) / 55.0))
    hi_edge = 1.0 / (1.0 + np.exp((freqs - 3600.0) / 420.0))
    mid_mask = (lo_edge * hi_edge)[:, None]
    d_spec = np.fft.rfft(d_arr, axis=0)
    b_spec = np.fft.rfft(b_scaled, axis=0)
    d_vocal_mid = np.fft.irfft(d_spec * mid_mask, n=n_s, axis=0).astype(np.float32)
    b_mid = np.fft.irfft(b_spec * mid_mask, n=n_s, axis=0).astype(np.float32)
    b_outer = b_scaled - b_mid

    hop_sc = max(128, int(round(0.015 * float(sr))))
    n_b_sc = (n_s + hop_sc - 1) // hop_sc
    pad_sc = n_b_sc * hop_sc - n_s
    dv_p = np.pad(d_vocal_mid, ((0, pad_sc), (0, 0)), mode='edge') if pad_sc > 0 else d_vocal_mid
    vox_rms = np.sqrt(np.mean(dv_p.reshape(n_b_sc, hop_sc, 2) ** 2, axis=(1, 2)) + 1e-12)
    vox_env = _smooth_block_envelope(vox_rms, attack_blocks=1.8, release_blocks=18.5)
    vox_act = np.clip((vox_env - 0.014) / 0.065, 0.0, 1.0)
    duck_lin_b = (10.0 ** ((-abs(float(max_duck_db)) * vox_act) / 20.0)).astype(np.float32)
    sc_centers = (np.arange(n_b_sc, dtype=np.float32) + 0.5) * float(hop_sc)
    duck_curve = np.interp(np.arange(n_s, dtype=np.float32), sc_centers, duck_lin_b).astype(np.float32)
    bgm_ducked = b_outer + b_mid * duck_curve[:, None]
    return _apply_lookahead_true_peak_limiter(d_arr + bgm_ducked, sr=int(sr), ceiling_linear=0.86, lookahead_ms=5.0, release_ms=75.0)


def _attenuate_silent_window_vocal_and_chord_bursts(w_np: np.ndarray, sr: int, target_room_rms: float = 0.0042) -> np.ndarray:
    """
    Transient-Preserving Silent-Window Speech & Chord Suppressor (v95):
    In 5-second windows with NO scripted dialogue:
      - Deeply suppresses harmonic/tonal AI speech formants, mumbling, whispers, and synth/piano chords
        in 180-4200 Hz (~-26 to -28 dB) and sustained sub-115 Hz drones.
      - PRESERVES genuine physical SFX transients (car door slams, latch clicks, footsteps, switches,
        rain, fabric movement) with full natural headroom instead of crushing the window to -30 dBFS!
    """
    if w_np is None or w_np.size < 256:
        return w_np
    try:
        arr = np.nan_to_num(w_np.astype(np.float32, copy=True), nan=0.0, posinf=0.0, neginf=0.0)
        orig_1d = (arr.ndim == 1)
        if orig_1d:
            arr = np.stack([arr, arr], axis=-1)
        n_s = int(arr.shape[0])
        sr_i = max(8000, int(sr or 32000))
        sr_f = float(sr_i)
        if n_s < int(sr_f * 0.10):
            return arr[:, 0] if orig_1d else arr

        n_fft = 1024 if sr_i <= 36000 else 2048
        hop = n_fft // 4
        if n_s < n_fft:
            return arr[:, 0] if orig_1d else arr

        win = np.hanning(n_fft).astype(np.float32)
        pad_len = n_fft // 2

        def _stft_sil(x_1d: np.ndarray) -> np.ndarray:
            xp = np.pad(x_1d, (pad_len, pad_len), mode='reflect')
            n_f = 1 + (len(xp) - n_fft) // hop
            strides = (xp.strides[0] * hop, xp.strides[0])
            frames = np.lib.stride_tricks.as_strided(xp, shape=(n_f, n_fft), strides=strides).copy()
            frames *= win[None, :]
            return np.fft.rfft(frames, axis=1).T

        def _istft_sil(S_ft: np.ndarray) -> np.ndarray:
            n_f = int(S_ft.shape[1])
            n_pad = pad_len * 2 + n_s
            frames_t = np.fft.irfft(S_ft.T, n=n_fft, axis=1).astype(np.float32)
            frames_t *= win[None, :]
            out = np.zeros(n_pad, dtype=np.float32)
            norm = np.zeros(n_pad, dtype=np.float32)
            win_sq = win * win
            for t_i in range(n_f):
                st = t_i * hop
                if st + n_fft <= n_pad:
                    out[st:st + n_fft] += frames_t[t_i]
                    norm[st:st + n_fft] += win_sq
            out = out / np.maximum(norm, 1e-6)
            return out[pad_len:pad_len + n_s]

        mid_s = 0.5 * (arr[:, 0] + arr[:, 1])
        side_s = 0.5 * (arr[:, 0] - arr[:, 1])
        Sm = _stft_sil(mid_s)
        Ss = _stft_sil(side_s)
        mag_m = np.abs(Sm).astype(np.float32)
        mag_s = np.abs(Ss).astype(np.float32)
        n_frames = int(mag_m.shape[1])
        freqs = np.fft.rfftfreq(n_fft, d=1.0 / sr_f).astype(np.float32)

        # Dual-scale HPSS: separates harmonic/tonal speech formants & chords from percussive physical SFX
        t_k_long = max(13, min(41, int(round(0.32 * sr_f / float(hop))) | 1))
        t_k_short = max(5, min(17, int(round(0.11 * sr_f / float(hop))) | 1))
        f_k = max(9, min(25, int(round(390.0 * float(n_fft) / sr_f)) | 1))
        H_l = _ez_median_filter_1d(mag_m, t_k_long, axis=1)
        H_s = _ez_median_filter_1d(mag_m, t_k_short, axis=1)
        P_f = _ez_median_filter_1d(mag_m, f_k, axis=0)

        harm_l = (H_l * H_l) / (H_l * H_l + P_f * P_f + 1e-12)
        harm_s = (H_s * H_s) / (H_s * H_s + P_f * P_f + 1e-12)
        tonal_m = np.clip((mag_m / (P_f + 1e-6) - 1.95) / 2.8, 0.0, 1.0).astype(np.float32)
        harm_vocal_or_chord = np.clip(np.maximum(np.maximum(harm_l, 0.90 * harm_s), tonal_m), 0.0, 1.0).astype(np.float32)
        perc_sfx = np.clip(1.0 - harm_vocal_or_chord, 0.0, 1.0).astype(np.float32)

        # Frame-level impulsive physical SFX detector (broadband sharp onset + low harmonicity)
        diff_m = np.maximum(0.0, np.diff(mag_m, axis=1, prepend=mag_m[:, :1]))
        sfx_bins = (freqs >= 45.0) & (freqs <= 5600.0)
        flux_1d = np.mean(diff_m[sfx_bins, :], axis=0) / (np.mean(mag_m[sfx_bins, :], axis=0) + 1e-6)
        perc_frame_score = np.mean(perc_sfx[sfx_bins, :] * mag_m[sfx_bins, :], axis=0) / (np.mean(mag_m[sfx_bins, :], axis=0) + 1e-6)
        raw_imp = (np.clip((flux_1d - 0.13) / 0.25, 0.0, 1.0) * np.clip((perc_frame_score - 0.35) / 0.40, 0.0, 1.0)).astype(np.float32)
        imp_env = np.zeros(n_frames, dtype=np.float32)
        imp_rel = float(1.0 - math.exp(-float(hop) / max(1e-4, 0.145 * sr_f)))
        ic = 0.0
        for _ti in range(n_frames):
            _v = float(raw_imp[_ti])
            ic = _v if _v > ic else (ic + imp_rel * (_v - ic))
            imp_env[_ti] = ic
        _la = max(1, min(4, int(round(0.025 * sr_f / float(hop)))))
        for _sh in range(1, _la + 1):
            imp_env[:-_sh] = np.maximum(imp_env[:-_sh], imp_env[_sh:])

        # Frequency bands:
        #   - DC / sub-rumble guard (<34 Hz)
        #   - Sustained bass drone zone (<125 Hz) -> crush harmonic drones, PASS percussive door thuds!
        #   - Vocal formant & chord zone (180-4200 Hz) -> crush harmonic/tonal speech & chords by 96% (-28 dB),
        #     while letting broadband percussive SFX clicks/impacts pass cleanly!
        #   - Distilled static hiss (>6200 Hz) -> soft rolloff except on sharp percussive transients
        dc_hp = (1.0 / (1.0 + np.exp(-(freqs - 34.0) / 6.0))).astype(np.float32)[:, None]
        drone_lo = (1.0 / (1.0 + np.exp((freqs - 125.0) / 18.0))).astype(np.float32)[:, None]
        voc_band = (
            (1.0 / (1.0 + np.exp(-(freqs - 180.0) / 30.0)))
            * (1.0 / (1.0 + np.exp((freqs - 4200.0) / 420.0)))
        ).astype(np.float32)[:, None]
        hf_hiss = (1.0 / (1.0 + np.exp(-(freqs - 6200.0) / 650.0))).astype(np.float32)[:, None]

        # Vocal/chord suppression: -28 dB on harmonic/tonal vocal formants & chords, ~-2 dB on pure percussive SFX
        voc_suppress = np.clip(1.0 - 0.96 * voc_band * (0.20 + 0.80 * harm_vocal_or_chord) * (1.0 - 0.82 * perc_sfx * imp_env[None, :]), 0.035, 1.0)
        # Sub-125Hz drone suppression: -24 dB on sustained bass drones, full pass on percussive car door thud
        drone_suppress = np.clip(1.0 - 0.92 * drone_lo * harm_vocal_or_chord * (1.0 - 0.85 * imp_env[None, :]), 0.06, 1.0)
        # HF hiss trim (preserves crisp clicks/rustle on transients)
        hf_suppress = np.clip(1.0 - 0.78 * hf_hiss * (1.0 - 0.75 * perc_sfx * imp_env[None, :]), 0.16, 1.0)

        mask_m = (dc_hp * voc_suppress * drone_suppress * hf_suppress).astype(np.float32)

        # Side channel: strip harmonic stereo music/reverb wash, preserve stereo physical SFX transients
        Hs_side = _ez_median_filter_1d(mag_s, t_k_short, axis=1)
        Ps_side = _ez_median_filter_1d(mag_s, f_k, axis=0)
        harm_side = (Hs_side * Hs_side) / (Hs_side * Hs_side + Ps_side * Ps_side + 1e-12)
        mask_s = (dc_hp * np.clip(1.0 - 0.94 * harm_side, 0.05, 1.0) * np.clip(0.32 + 0.60 * imp_env[None, :], 0.32, 0.92) * hf_suppress).astype(np.float32)

        # Smooth masks slightly across time (3 frames) to eliminate musical noise artifacts
        if n_frames >= 5:
            k3 = np.array([0.22, 0.56, 0.22], dtype=np.float32)
            mask_m = np.apply_along_axis(lambda r: np.convolve(np.pad(r, (1, 1), mode='edge'), k3, mode='valid'), 1, mask_m).astype(np.float32)
            mask_s = np.apply_along_axis(lambda r: np.convolve(np.pad(r, (1, 1), mode='edge'), k3, mode='valid'), 1, mask_s).astype(np.float32)

        clean_m = _istft_sil(Sm * mask_m)
        clean_s = _istft_sil(Ss * mask_s)
        cleaned = np.stack([clean_m + clean_s, clean_m - clean_s], axis=-1).astype(np.float32)

        # Gentle room-tone floor guard ONLY for non-transient steady stretches (NEVER crushes car door slams or footsteps!)
        ref_floor = float(np.clip(float(target_room_rms or 0.0042), 0.0016, 0.0120))
        imp_sample_env = np.interp(
            np.arange(n_s, dtype=np.float32),
            np.linspace(0.0, float(max(1, n_s - 1)), n_frames, dtype=np.float32),
            imp_env,
        ).astype(np.float32)
        hop_b = max(512, int(round(0.125 * sr_f)))
        n_b = (n_s + hop_b - 1) // hop_b
        pad_n = n_b * hop_b - n_s
        cl_pad = np.pad(cleaned, ((0, pad_n), (0, 0)), mode='edge') if pad_n > 0 else cleaned
        imp_pad = np.pad(imp_sample_env, (0, pad_n), mode='edge') if pad_n > 0 else imp_sample_env
        blk_rms = np.sqrt(np.mean(cl_pad.reshape(n_b, hop_b, 2) ** 2, axis=(1, 2)) + 1e-12)
        blk_imp = np.max(imp_pad.reshape(n_b, hop_b), axis=1)
        # Dynamic block ceiling: quiet room-tone for empty stretches, generous full SFX headroom on physical impacts!
        ceil_rms_b = ref_floor * (1.8 + 42.0 * np.clip(blk_imp, 0.0, 1.0))
        burst_gain_b = np.where(
            blk_rms > ceil_rms_b,
            np.clip(ceil_rms_b / np.maximum(blk_rms, 1e-06), 0.08, 1.0),
            1.0,
        ).astype(np.float32)
        burst_gain_b = _smooth_block_envelope(burst_gain_b, attack_blocks=1.6, release_blocks=4.5)
        centers = (np.arange(n_b, dtype=np.float32) + 0.5) * float(hop_b)
        gain_curve = np.interp(np.arange(n_s, dtype=np.float32), centers, burst_gain_b).astype(np.float32)[:, None]
        cleaned = cleaned * gain_curve

        # Safe anti-clipping ceiling (0.65 linear = -3.7 dBFS, never crushes realistic car door slams!)
        max_sil_peak = max(0.65, ref_floor * 95.0)
        cur_sil_peak = float(np.max(np.abs(cleaned))) if cleaned.size > 0 else 0.0
        if cur_sil_peak > max_sil_peak:
            cleaned = np.tanh(cleaned / max_sil_peak) * max_sil_peak
        return cleaned[:, 0] if orig_1d else cleaned
    except Exception:
        return w_np


def _estimate_vocal_window_room_tone_rms(vocal_pcms: list, sr: int, default_rms: float = 0.0042) -> float:
    if not vocal_pcms:
        return float(default_rms)
    try:
        sr_f = float(max(8000, int(sr or 32000)))
        hop = max(256, int(round(0.080 * sr_f)))
        blk_vals = []
        for pcm in vocal_pcms:
            if not isinstance(pcm, np.ndarray) or pcm.size < hop:
                continue
            arr = pcm if pcm.ndim == 2 else pcm[:, None]
            n_full = int(arr.shape[0]) // hop
            if n_full < 2:
                continue
            sub = arr[:n_full * hop]
            b_rms = np.sqrt(np.mean(sub.reshape(n_full, hop, int(arr.shape[1])) ** 2, axis=(1, 2)) + 1e-12)
            blk_vals.append(b_rms)
        if not blk_vals:
            return float(default_rms)
        all_b = np.concatenate(blk_vals, axis=0)
        nz_b = all_b[all_b > 2e-05]
        if nz_b.size == 0:
            return float(default_rms)
        est = float(np.percentile(nz_b, 18.0))
        return float(np.clip(est, 0.0018, 0.0068))
    except Exception:
        return float(default_rms)


def _decode_audio_latent_to_wav(audio_vae, audio_latent, temp_wav_path: Path, audio_win_latents: list=None, overlap_t: int=2, audio_soundtrack_mode: str='', **kwargs) -> bool:
    if audio_vae is None or (audio_latent is None and (not audio_win_latents)):
        return False
    try:
        comfy.model_management.soft_empty_cache()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        sr = _resolve_audio_vae_sample_rate(audio_vae)
        native_fps = max(1.0, float(kwargs.get('native_fps', 24.0) or 24.0))
        target_dur_sec = float(kwargs.get('target_duration_sec', 0.0) or 0.0)
        explicit_ov_frames = int(kwargs.get('overlap_frames', 0) or 0)
        seg_overlaps_in = kwargs.get('segment_overlaps') if isinstance(kwargs.get('segment_overlaps'), (list, tuple)) else None
        win_vocal_flags_in = kwargs.get('window_vocal_flags') if isinstance(kwargs.get('window_vocal_flags'), (list, tuple)) else None
        mode_low_dec = str(audio_soundtrack_mode or '').strip().lower()
        is_music_mode_dec = mode_low_dec.startswith(('instrumental_bgm', 'bgm_with_vocals', 'singing', 'music_video'))
        cinema_audio_profile = str(kwargs.get('cinema_audio_profile', 'Auto (Follow Prompt & Scene)') or 'Auto (Follow Prompt & Scene)')
        cinema_room_mix = float(kwargs.get('cinema_room_mix', 0.55) if kwargs.get('cinema_room_mix') is not None else 0.55)
        prompt_text_aud = str(kwargs.get('prompt_text', '') or '')
        scene_segments_in = kwargs.get('scene_segments') if isinstance(kwargs.get('scene_segments'), list) else None
        is_raw_off = cinema_audio_profile.strip().lower().startswith('off') or ('raw h3' in cinema_audio_profile.strip().lower())
        w_np = None
        retained_frames_list = []
        if isinstance(audio_win_latents, list) and len(audio_win_latents) >= 2:
            ov_tok = max(1, int(overlap_t or 1))
            default_ov_px = explicit_ov_frames if explicit_ov_frames >= 1 else max(1, 17 * (ov_tok // 5) + sum((1, 4, 4, 4, 4)[:ov_tok % 5]))
            raw_decoded_segs = []
            vocal_ref_pcms = []
            for seg_i, (w_lat, _cur_v_len) in enumerate(audio_win_latents):
                (cur_pcm, sr) = _decode_single_audio_chunk_safe(audio_vae, w_lat, default_sr=sr)
                if cur_pcm is None or cur_pcm.shape[0] < 16:
                    continue
                seg_f_cnt = max(5, int(_cur_v_len or 243))
                cur_pcm = np.nan_to_num(cur_pcm.astype(np.float32), nan=0.0, posinf=0.0, neginf=0.0)
                is_sil_seg = (
                    (not is_music_mode_dec)
                    and win_vocal_flags_in is not None
                    and 0 <= int(seg_i) < len(win_vocal_flags_in)
                    and (not bool(win_vocal_flags_in[int(seg_i)]))
                )
                if not is_sil_seg:
                    vocal_ref_pcms.append(cur_pcm)
                raw_decoded_segs.append((seg_i, cur_pcm, seg_f_cnt, is_sil_seg))
            room_tone_rms_ref = _estimate_vocal_window_room_tone_rms(vocal_ref_pcms, sr=sr, default_rms=0.0042)
            decoded_segs = []
            for (seg_i, cur_pcm, seg_f_cnt, is_sil_seg) in raw_decoded_segs:
                if is_sil_seg:
                    cur_pcm = _suppress_vocal_formant_chatter_in_sfx(cur_pcm, sr, 'sfx_only')
                    cur_pcm = _attenuate_silent_window_vocal_and_chord_bursts(cur_pcm, sr, target_room_rms=room_tone_rms_ref)
                seg_peak = float(np.max(np.abs(cur_pcm))) if cur_pcm.size > 0 else 0.0
                if seg_peak > 1.25:
                    cur_pcm = cur_pcm * (1.25 / seg_peak)
                decoded_segs.append((seg_i, cur_pcm, seg_f_cnt))
            if decoded_segs:
                # Align audio overlap trimming IDENTICALLY with video append_seam_segment:
                # Window 0 retains 100% of its frames (0..seg_f_0), while each Window k>=1 trims its
                # overlapping head (head_trim_f frames) so audio matches the exact decoded video frames
                # with zero 0.92s lip-sync shift, zero clipped end-of-window words, and zero double echo.
                head_trim_frames_list = []
                for pos_i, (orig_i, _pcm_i, seg_f_i) in enumerate(decoded_segs):
                    if pos_i == 0:
                        head_trim_f = 0
                    else:
                        if seg_overlaps_in is not None and 0 <= orig_i < len(seg_overlaps_in):
                            raw_ov_i = max(0, int(seg_overlaps_in[orig_i] or 0))
                        else:
                            raw_ov_i = default_ov_px
                        head_trim_f = min(raw_ov_i, max(0, seg_f_i - 1))
                    head_trim_frames_list.append(head_trim_f)
                    retained_frames_list.append(max(1, seg_f_i - head_trim_f))
                pcm_sample_plan = compute_cumulative_pcm_segment_plan(retained_frames_list, fps=native_fps, sample_rate=sr)
                stitched_chunks = []
                for pos_i, ((_orig_i, cur_pcm, seg_f_i), head_trim_f, keep_s) in enumerate(zip(decoded_segs, head_trim_frames_list, pcm_sample_plan)):
                    if keep_s <= 0:
                        continue
                    trim_s = int(round((float(head_trim_f) / float(native_fps)) * float(sr))) if head_trim_f > 0 else 0
                    trim_s = max(0, min(trim_s, max(0, cur_pcm.shape[0] - 16)))
                    head_pre = cur_pcm[max(0, trim_s - 256):trim_s].copy() if (pos_i > 0 and trim_s >= 16) else None
                    body_pcm = cur_pcm[trim_s:] if trim_s > 0 else cur_pcm
                    seg_piece = fit_pcm_to_exact_sample_count(body_pcm, keep_s).copy()
                    if stitched_chunks and seg_piece.shape[0] >= 32:
                        prev_piece = stitched_chunks[-1]
                        cf_n = min(256, int(prev_piece.shape[0]) // 4, int(seg_piece.shape[0]) // 4)
                        if head_pre is not None and head_pre.shape[0] >= 16:
                            cf_n = min(cf_n, int(head_pre.shape[0]))
                        if cf_n >= 16 and prev_piece.ndim == seg_piece.ndim and (seg_piece.ndim == 1 or prev_piece.shape[1] == seg_piece.shape[1]):
                            fade_t = np.linspace(0.0, 0.5 * np.pi, cf_n, dtype=np.float32)
                            w_in = np.sin(fade_t)[:, None] if seg_piece.ndim == 2 else np.sin(fade_t)
                            w_out = np.cos(fade_t)[:, None] if seg_piece.ndim == 2 else np.cos(fade_t)
                            if head_pre is not None and head_pre.shape[0] >= cf_n:
                                prev_piece[-cf_n:] = prev_piece[-cf_n:] * w_out + head_pre[-cf_n:] * w_in
                            else:
                                fade_in_only = np.sin(fade_t)[:, None] if seg_piece.ndim == 2 else np.sin(fade_t)
                                seg_piece[:cf_n] = seg_piece[:cf_n] * fade_in_only
                    stitched_chunks.append(seg_piece)
                if stitched_chunks:
                    max_ch = max((c.shape[1] if c.ndim == 2 else 1) for c in stitched_chunks)
                    norm_chunks = []
                    for c in stitched_chunks:
                        if max_ch > 1 and c.ndim == 1:
                            norm_chunks.append(np.repeat(c[:, None], max_ch, axis=1))
                        elif max_ch > 1 and c.ndim == 2 and c.shape[1] == 1:
                            norm_chunks.append(np.repeat(c, max_ch, axis=1))
                        else:
                            norm_chunks.append(c)
                    w_np = np.concatenate(norm_chunks, axis=0)
        if w_np is None and audio_latent is not None:
            (w_np, sr) = _decode_single_audio_chunk_safe(audio_vae, audio_latent, default_sr=sr)
        if w_np is None or w_np.size == 0:
            print('[EZ-VAULT-AUDIO] ⚠️ Audio-VAE returnerade tom vågform — kontrollera att minimax_h3_audio_vae_fp32.safetensors är vald i EZ [05].')
            return False
        if target_dur_sec > 0.1:
            tgt_total_samples = max(64, int(round(target_dur_sec * float(sr))))
            w_np = fit_pcm_to_exact_sample_count(w_np, tgt_total_samples)
        w_np = np.nan_to_num(w_np, nan=0.0, posinf=0.0, neginf=0.0)
        eff_aud_mode = str(audio_soundtrack_mode or '').strip() or 'sfx_only'
        pre_reverb_strip = bool(kwargs.get('pre_reverb_strip_music', False))
        if pre_reverb_strip and w_np.shape[0] >= 4096:
            pre_bgm_mode = bool(kwargs.get('pre_reverb_bgm_underlay', False))
            pre_strength = float(kwargs.get('pre_reverb_strip_strength', 0.94 if pre_bgm_mode else 0.84) or (0.94 if pre_bgm_mode else 0.84))
            w_np, pre_strip_diag = suppress_leaked_music_preserve_speech_sfx(
                w_np,
                sr=int(sr),
                window_vocal_flags=kwargs.get('window_vocal_flags'),
                strength=pre_strength,
                bgm_underlay_mode=pre_bgm_mode,
            )
            if pre_strip_diag.get('applied'):
                print(
                    f"[EZ-VAULT-AUDIO] 🧹 Pre-reverb anti-music guard ({eff_aud_mode}, "
                    f"{pre_strip_diag.get('attenuation_db', 0.0):+.1f} dB, motor={pre_strip_diag.get('method')})."
                )
        if is_raw_off:
            w_np = _suppress_vocal_formant_chatter_in_sfx(w_np, sr, eff_aud_mode)
            peak_raw = float(np.max(np.abs(w_np))) if w_np.size > 0 else 0.0
            if peak_raw > 0.96:
                w_np = w_np * (0.96 / peak_raw)
            out_sr = int(sr)
        else:
            (w_np, out_sr, mast_diag) = apply_cinema_audio_mastering_chain(
                w_np,
                src_sr=int(sr),
                target_sr=48000,
                cinema_audio_profile=cinema_audio_profile,
                cinema_room_mix=cinema_room_mix,
                prompt_text=prompt_text_aud,
                scene_segments=scene_segments_in,
                audio_soundtrack_mode=eff_aud_mode,
            )
            if mast_diag.get('active'):
                print(
                    f"[EZ-VAULT-AUDIO] 🎬 Cinema Audio Mastering aktiv: profil={mast_diag.get('profile_label')} "
                    f"| perspektiv={mast_diag.get('perspective')} | room_mix={mast_diag.get('room_mix'):.2f} "
                    f"| gain={mast_diag.get('norm_gain'):.2f}x | true_peak={mast_diag.get('peak_linear'):.3f} (48kHz)"
                )
        pcm16 = np.clip(w_np * 32767.0, -32768, 32767).astype(np.int16)
        channels = int(pcm16.shape[1]) if pcm16.ndim == 2 else 1
        with wave.open(str(temp_wav_path), 'wb') as wf:
            wf.setnchannels(channels)
            wf.setsampwidth(2)
            wf.setframerate(int(out_sr))
            wf.writeframes(pcm16.tobytes())
        return temp_wav_path.exists() and temp_wav_path.stat().st_size > 128
    except Exception as aud_exc:
        print(f'[EZ-VAULT-AUDIO] ⚠️ Fel vid avkodning av MiniMax H3 ljud-latent: {aud_exc}')
        return False

def _escape_ffmetadata_val(raw_val: str) -> str:
    s = str(raw_val or '')
    s = s.replace('\\', '\\\\').replace('=', '\\=').replace(';', '\\;').replace('#', '\\#')
    return s.replace('\r\n', '\n').replace('\r', '\n').replace('\n', '\\\n')

def _build_compact_container_comment_json(metadata_payload: dict, max_chars: int = 512000) -> str:
    if not isinstance(metadata_payload, dict) or not metadata_payload:
        return 'EZ Cinematrix Studio v2.6'
    raw_json = json.dumps(metadata_payload, ensure_ascii=False)
    if len(raw_json) <= int(max_chars):
        return raw_json
    compact = {
        'generator': metadata_payload.get('generator', 'EZ Cinematrix Studio v2.6'),
        'timestamp': metadata_payload.get('timestamp', ''),
        'video_filename': metadata_payload.get('video_filename', ''),
        'resolution': metadata_payload.get('resolution', ''),
        'frames': metadata_payload.get('frames', 0),
        'final_fps': metadata_payload.get('final_fps', 24.0),
        'active_video_unet': metadata_payload.get('active_video_unet', ''),
        'active_video_loras': metadata_payload.get('active_video_loras', []),
        'video_sampler_seed': metadata_payload.get('video_sampler_seed', 0),
        'parameters': metadata_payload.get('parameters', metadata_payload.get('civitai_parameters', '')),
        'sidecar': f"{Path(str(metadata_payload.get('video_filename', 'video'))).stem}.metadata.json",
    }
    if isinstance(metadata_payload.get('workflow'), dict):
        compact['workflow'] = metadata_payload['workflow']
    if isinstance(metadata_payload.get('prompt'), dict):
        compact['prompt'] = metadata_payload['prompt']
    out_s = json.dumps(compact, ensure_ascii=False)
    return out_s[:int(max_chars)] if len(out_s) > int(max_chars) else out_s

def _write_ffmetadata_file(meta_path, output_stem: str, metadata_payload) -> bool:
    try:
        mp_obj = Path(meta_path)
        if isinstance(metadata_payload, dict):
            desc_str = str(
                metadata_payload.get('h3_video_timeline_prompt')
                or metadata_payload.get('krea2_image_prompt')
                or 'EZ Cinematrix Studio v2.6'
            )[:1024]
            comment_str = json.dumps(metadata_payload, ensure_ascii=False) if metadata_payload else 'EZ Cinematrix Studio v2.6'
        else:
            desc_str = 'EZ Cinematrix Studio v2.6'
            comment_str = str(metadata_payload or 'EZ Cinematrix Studio v2.6')
        lines = [
            ';FFMETADATA1',
            f'title={_escape_ffmetadata_val(output_stem)}',
            'artist=Nordic Quantum Labs // EZ Cinematrix Studio v2.6',
            f'description={_escape_ffmetadata_val(desc_str)}',
            f'comment={_escape_ffmetadata_val(comment_str)}',
            '',
        ]
        mp_obj.write_text('\n'.join(lines), encoding='utf-8')
        return mp_obj.exists() and mp_obj.stat().st_size > 12
    except Exception:
        return False

def _wav_has_audible_signal(wav_path: Path, min_peak: float = 1e-4) -> bool:
    if wav_path is None or not wav_path.exists() or wav_path.stat().st_size < 256:
        return False
    try:
        with wave.open(str(wav_path), 'rb') as wf:
            n_f = wf.getnframes()
            if n_f < 32:
                return False
            raw = wf.readframes(min(n_f, 48000 * 15))
        if not raw:
            return False
        arr = np.frombuffer(raw, dtype=np.int16)
        if arr.size == 0:
            return False
        peak = float(np.max(np.abs(arr))) / 32768.0
        return peak >= float(min_peak)
    except Exception:
        return wav_path.stat().st_size > 4096

def _loop_audio_array_with_crossfade(w_np, target_samples: int, sr: int, crossfade_sec: float = 0.75):
    if w_np is None:
        return None
    tgt = max(0, int(target_samples))
    if tgt <= 0:
        return w_np[:0]
    if w_np.ndim == 1:
        w_np = np.stack([w_np, w_np], axis=-1)
    n_in = int(w_np.shape[0])
    if n_in <= 0:
        return np.zeros((tgt, 2), dtype=np.float32)
    if n_in >= tgt:
        return w_np[:tgt].copy()
    xf = min(max(0, int(round(max(0.0, float(crossfade_sec)) * float(max(1, sr))))), n_in // 3)
    if xf < 32:
        reps = (tgt + n_in - 1) // n_in
        tiled = np.concatenate([w_np for _ in range(max(1, reps))], axis=0)
        return tiled[:tgt].copy()
    t_lin = np.linspace(0.0, np.pi, xf, dtype=np.float32)
    fade_out_c = (0.5 * (1.0 + np.cos(t_lin)))[:, None]
    fade_in_c = (1.0 - fade_out_c)
    acc = w_np.copy()
    while int(acc.shape[0]) < tgt:
        overlap_mix = acc[-xf:] * fade_out_c + w_np[:xf] * fade_in_c
        acc = np.concatenate([acc[:-xf], overlap_mix, w_np[xf:]], axis=0)
    return acc[:tgt].copy()


def _read_wav_stereo_f32(wav_path: Path, target_sr: int = 48000):
    if wav_path is None or not Path(wav_path).exists():
        return None
    try:
        with wave.open(str(wav_path), 'rb') as wf:
            ch = int(wf.getnchannels())
            sw = int(wf.getsampwidth())
            sr_in = int(wf.getframerate())
            n_f = int(wf.getnframes())
            raw = wf.readframes(n_f)
        if not raw or sw != 2 or n_f <= 0:
            return None
        arr_i16 = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
        if ch >= 2:
            n_frames_actual = int(arr_i16.size) // ch
            stereo = arr_i16[:n_frames_actual * ch].reshape(n_frames_actual, ch)
            if ch > 2:
                stereo = stereo[:, :2]
        else:
            stereo = np.stack([arr_i16, arr_i16], axis=-1)
        tgt_sr = max(8000, int(target_sr))
        if sr_in > 0 and sr_in != tgt_sr and int(stereo.shape[0]) > 4:
            n_old = int(stereo.shape[0])
            n_new = max(2, int(round(float(n_old) * float(tgt_sr) / float(sr_in))))
            x_old = np.linspace(0.0, 1.0, n_old, dtype=np.float32)
            x_new = np.linspace(0.0, 1.0, n_new, dtype=np.float32)
            ch_l = np.interp(x_new, x_old, stereo[:, 0])
            ch_r = np.interp(x_new, x_old, stereo[:, 1])
            stereo = np.stack([ch_l, ch_r], axis=-1)
        return stereo
    except Exception:
        return None


def _build_silent_comfy_audio_dict(sample_rate: int = 48000) -> dict:
    sr_clean = max(8000, int(sample_rate or 48000))
    return {
        'waveform': torch.zeros((1, 2, 1024), dtype=torch.float32),
        'sample_rate': sr_clean,
    }


def _wav_file_to_comfy_audio_dict(wav_path: Path, target_sr: int = 48000) -> dict:
    sr_clean = max(8000, int(target_sr or 48000))
    stereo_np = _read_wav_stereo_f32(wav_path, target_sr=sr_clean)
    if stereo_np is None or not isinstance(stereo_np, np.ndarray) or stereo_np.size < 4:
        return _build_silent_comfy_audio_dict(sr_clean)
    arr_2d = stereo_np if stereo_np.ndim == 2 else np.stack([stereo_np, stereo_np], axis=-1)
    wf_bcn = torch.from_numpy(np.ascontiguousarray(arr_2d.T, dtype=np.float32)).unsqueeze(0)
    return {
        'waveform': wf_bcn,
        'sample_rate': sr_clean,
    }



def _write_wav_stereo_f32(wav_path: Path, arr_n2, sr: int = 48000) -> bool:
    if wav_path is None or arr_n2 is None:
        return False
    try:
        w_out = arr_n2
        if w_out.ndim == 1:
            w_out = np.stack([w_out, w_out], axis=-1)
        pcm16 = np.clip(w_out * 32767.0, -32768.0, 32767.0).astype(np.int16)
        Path(wav_path).parent.mkdir(parents=True, exist_ok=True)
        with wave.open(str(wav_path), 'wb') as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(max(8000, int(sr)))
            wf.writeframes(pcm16.tobytes())
        return Path(wav_path).exists() and Path(wav_path).stat().st_size > 256
    except Exception:
        return False


_OUTRO_FADE_CUE_RE = re.compile(
    r'\b(?:fades?\s+out|fading\s+out|fade-out|fades?\s+to\s+black|fading\s+to\s+black|fade-to-black|dissolves?\s+to\s+black|tonar?\s+ut|tona\s+ut|tona\s+ner\s+till\s+svart|fadar?\s+ut)\b',
    re.IGNORECASE,
)


def _detect_prompt_outro_fade_sec(sampled_video_latent: dict, vid_dur_sec: float, extra_meta: dict = None) -> float:
    dur_f = float(vid_dur_sec or 0.0)
    if dur_f <= 0.4:
        return 0.0
    candidates = []
    if isinstance(sampled_video_latent, dict):
        for k in ('user_scene_input', 'h3_video_timeline_prompt', 'raw_prompt', 'prompt'):
            v = sampled_video_latent.get(k)
            if isinstance(v, str) and v.strip():
                candidates.append(v.strip())
        bus_meta = sampled_video_latent.get('ez_pipeline_metadata')
        if isinstance(bus_meta, dict):
            for k in ('user_scene_input', 'h3_video_timeline_prompt'):
                v = bus_meta.get(k)
                if isinstance(v, str) and v.strip():
                    candidates.append(v.strip())
    if isinstance(extra_meta, dict):
        for k in ('user_scene_input', 'h3_video_timeline_prompt'):
            v = extra_meta.get(k)
            if isinstance(v, str) and v.strip():
                candidates.append(v.strip())
    for txt in candidates:
        shot_splits = re.split(r'\[\s*Shot\s*\d+[^\]]*\]', txt, flags=re.IGNORECASE)
        tail_zone = shot_splits[-1] if len(shot_splits) > 1 else txt[max(0, int(len(txt) * 0.55)):]
        if _OUTRO_FADE_CUE_RE.search(tail_zone):
            if dur_f < 2.5:
                return round(max(0.25, min(dur_f * 0.35, 0.6)), 2)
            return round(min(2.2, max(1.0, min(dur_f * 0.25, dur_f * 0.10))), 2)
    return 0.0


def _prepare_external_audio_wav_pyav(source_path: Path, out_wav: Path, start_offset_sec: float, target_dur_sec: float, fade_out_sec: float = 1.2, target_sr: int = 48000, loop_to_fill: bool = True) -> bool:
    if source_path is None or not source_path.exists():
        return False
    try:
        import av
        in_c = av.open(str(source_path), mode='r')
        if not in_c.streams.audio:
            in_c.close()
            return False
        a_st = in_c.streams.audio[0]
        resampler = av.AudioResampler(format='fltp', layout='stereo', rate=int(target_sr))
        max_s = max(256, int(round(max(0.5, float(target_dur_sec)) * float(target_sr))))
        skip_s = max(0, int(round(max(0.0, float(start_offset_sec)) * float(target_sr))))
        chunks = []
        collected_s = 0
        seen_s = 0

        def _drain_batch(batch_obj) -> bool:
            nonlocal collected_s, seen_s
            if not isinstance(batch_obj, list):
                batch_obj = [batch_obj] if batch_obj is not None else []
            for of in batch_obj:
                arr = np.asarray(of.to_ndarray(), dtype=np.float32)
                if arr.ndim == 2 and arr.shape[0] == 2:
                    arr = arr.T
                elif arr.ndim == 2 and arr.shape[0] == 1 and arr.shape[1] % 2 == 0:
                    arr = arr.reshape(-1, 2)
                elif arr.ndim == 1:
                    arr = arr.reshape(-1, 2) if arr.size % 2 == 0 else np.stack([arr, arr], axis=-1)
                elif arr.ndim != 2 or arr.shape[1] != 2:
                    flat = arr.reshape(-1)
                    pn = (flat.size // 2) * 2
                    if pn < 2:
                        continue
                    arr = flat[:pn].reshape(-1, 2)
                n_s = int(arr.shape[0])
                if seen_s + n_s <= skip_s:
                    seen_s += n_s
                    continue
                if seen_s < skip_s:
                    arr = arr[skip_s - seen_s:]
                    seen_s = skip_s
                need = max_s - collected_s
                if arr.shape[0] > need:
                    arr = arr[:need]
                chunks.append(np.nan_to_num(arr, nan=0.0, posinf=1.0, neginf=-1.0))
                collected_s += int(arr.shape[0])
                if collected_s >= max_s:
                    return True
            return False

        for frm in in_c.decode(a_st):
            if _drain_batch(resampler.resample(frm)):
                break
        if collected_s < max_s:
            try:
                _drain_batch(resampler.resample(None))
            except Exception as _ez_diag_err:
                _ez_diag_warn('_prepare_external_audio_wav_pyav:2946', _ez_diag_err)
        in_c.close()
        if not chunks or collected_s < 128:
            return False
        w_f = np.concatenate(chunks, axis=0)
        if loop_to_fill and int(w_f.shape[0]) < max_s:
            w_f = _loop_audio_array_with_crossfade(w_f, max_s, int(target_sr), crossfade_sec=0.75)
        fade_n = min(int(round(max(0.0, float(fade_out_sec)) * float(target_sr))), w_f.shape[0] // 3)
        if fade_n >= 64:
            curve = (0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, fade_n, dtype=np.float32))))[:, None]
            w_f[-fade_n:] = w_f[-fade_n:] * curve
        return _write_wav_stereo_f32(out_wav, w_f, sr=int(target_sr))
    except Exception as exc:
        print(f'[EZ-VAULT-AUDIO] ⚠️ PyAV-förberedelse av externt ljudspår misslyckades: {exc}')
        return False

def _verify_media_has_audio_stream(media_path: Path) -> bool:
    if media_path is None or not media_path.exists() or media_path.stat().st_size < 512:
        return False
    try:
        import av
        c = av.open(str(media_path), mode='r')
        has_a = bool(c.streams.audio and len(c.streams.audio) > 0)
        c.close()
        return has_a
    except Exception:
        try:
            raw_b = media_path.read_bytes()
            return (b'soun' in raw_b) or (b'mp4a' in raw_b) or (b'Opus' in raw_b)
        except Exception:
            return False

def _encode_video_with_pyav(frames_bhwc, fps: float, output_path: Path, codec: str, quality: int, audio_wav_path: Path=None, audio_codec: str='Auto', save_metadata: bool=True, metadata_payload: dict=None, frame_u8_batch_iter_fn=None, total_frames: int=0, frame_h: int=0, frame_w: int=0) -> bool:
    if callable(frame_u8_batch_iter_fn):
        (n_frames, h, w) = (int(total_frames), int(frame_h), int(frame_w))
    elif _vault_is_frame_container(frames_bhwc):
        (n_frames, h, w, _) = _vault_frame_shape(frames_bhwc)
    else:
        return False
    if n_frames <= 0 or h <= 0 or w <= 0:
        return False
    in_aud = None
    container = None
    try:
        import av
        from fractions import Fraction
        even_w = max(16, int(w) // 2 * 2)
        even_h = max(16, int(h) // 2 * 2)
        codec_low = str(codec or 'H.264').lower()
        crf_val = str(max(0, min(51, int(quality))))
        v_codec = 'libx265' if 'h.265' in codec_low or 'hevc' in codec_low else 'libvpx-vp9' if 'vp9' in codec_low else 'libx264'
        fps_frac = Fraction(max(1.0, float(fps))).limit_denominator(1000)
        container = av.open(str(output_path), mode='w')
        if save_metadata and isinstance(metadata_payload, dict):
            try:
                container.metadata['title'] = str(metadata_payload.get('video_filename') or output_path.stem)
                container.metadata['artist'] = 'Nordic Quantum Labs // EZ Cinematrix Studio v2.6'
                container.metadata['comment'] = _build_compact_container_comment_json(metadata_payload)
            except Exception as _ez_diag_err:
                _ez_diag_warn('_encode_video_with_pyav:3005', _ez_diag_err)
        v_stream = container.add_stream(v_codec, rate=fps_frac)
        v_stream.width = even_w
        v_stream.height = even_h
        v_stream.pix_fmt = 'yuv420p'
        if v_codec in ('libx264', 'libx265'):
            v_stream.options = {'crf': crf_val, 'preset': 'fast'}
        has_audio = audio_wav_path is not None and audio_wav_path.exists() and (str(audio_codec).lower() != 'mute')
        in_a_stream = None
        out_a_stream = None
        aud_resampler = None
        out_aud_rate = 48000
        if has_audio:
            try:
                in_aud = av.open(str(audio_wav_path), mode='r')
                if in_aud.streams.audio:
                    in_a_stream = in_aud.streams.audio[0]
                    ext_low = str(output_path.suffix).lower()
                    ac_low = str(audio_codec or 'Auto').lower()
                    if 'opus' in ac_low or ext_low == '.webm':
                        a_codec_name = 'libopus'
                    elif 'flac' in ac_low and ext_low == '.mkv':
                        a_codec_name = 'flac'
                    else:
                        a_codec_name = 'aac'
                    out_a_stream = container.add_stream(a_codec_name, rate=out_aud_rate)
                    try:
                        out_a_stream.bit_rate = 192000
                    except Exception as _ez_diag_err:
                        _ez_diag_warn('_encode_video_with_pyav:3034', _ez_diag_err)
                    res_fmt = 's16' if a_codec_name == 'flac' else 'fltp'
                    aud_resampler = av.AudioResampler(format=res_fmt, layout='stereo', rate=out_aud_rate)
            except Exception as aud_open_exc:
                print(f'[EZ-VAULT-PYAV] ⚠️ Kunde inte initiera ljudström före muxning: {aud_open_exc}')
                out_a_stream = None
        if callable(frame_u8_batch_iter_fn):
            for batch_u8 in frame_u8_batch_iter_fn():
                if batch_u8 is None or int(batch_u8.shape[0]) == 0:
                    continue
                cropped_u8 = np.ascontiguousarray(batch_u8[:, :even_h, :even_w, :3], dtype=np.uint8)
                for f_arr in cropped_u8:
                    vf = av.VideoFrame.from_ndarray(f_arr, format='rgb24')
                    for pkt in v_stream.encode(vf):
                        container.mux(pkt)
        else:
            chunk_sz = 32
            for s_idx in range(0, n_frames, chunk_sz):
                e_idx = min(n_frames, s_idx + chunk_sz)
                if isinstance(frames_bhwc, _EZVaultFrameStore):
                    batch_u8 = frames_bhwc.read_u8_numpy(s_idx, e_idx, even_h=even_h, even_w=even_w)
                else:
                    sub_t = frames_bhwc[s_idx:e_idx, :even_h, :even_w, :3]
                    batch_u8 = (sub_t * 255.0).clamp(0.0, 255.0).to(torch.uint8).contiguous().numpy()
                for f_arr in batch_u8:
                    vf = av.VideoFrame.from_ndarray(f_arr, format='rgb24')
                    for pkt in v_stream.encode(vf):
                        container.mux(pkt)
        for pkt in v_stream.encode():
            container.mux(pkt)
        if out_a_stream is not None and in_aud is not None and (in_a_stream is not None):
            try:
                max_aud_samples = max(1024, int(round(float(n_frames) / max(1.0, float(fps)) * float(out_aud_rate))))
                encoded_samples = 0

                def _encode_resampled_batch(r_batch) -> bool:
                    nonlocal encoded_samples
                    if not isinstance(r_batch, list):
                        r_batch = [r_batch] if r_batch is not None else []
                    for rf in r_batch:
                        rf.pts = None
                        for pkt in out_a_stream.encode(rf):
                            container.mux(pkt)
                        encoded_samples += int(getattr(rf, 'samples', 0) or 0)
                        if encoded_samples >= max_aud_samples:
                            return True
                    return False

                for a_frame in in_aud.decode(in_a_stream):
                    if aud_resampler is not None:
                        if _encode_resampled_batch(aud_resampler.resample(a_frame)):
                            break
                    else:
                        a_frame.pts = None
                        for pkt in out_a_stream.encode(a_frame):
                            container.mux(pkt)
                if aud_resampler is not None and encoded_samples < max_aud_samples:
                    try:
                        _encode_resampled_batch(aud_resampler.resample(None))
                    except Exception as _ez_diag_err:
                        _ez_diag_warn('_encode_video_with_pyav:3094', _ez_diag_err)
                for pkt in out_a_stream.encode():
                    container.mux(pkt)
            except Exception as aud_mux_exc:
                print(f'[EZ-VAULT-PYAV] ⚠️ Fel vid ljudkodning/muxning i PyAV: {aud_mux_exc}')
        if in_aud is not None:
            try:
                in_aud.close()
            except Exception:
                pass
            in_aud = None
        container.close()
        container = None
        return output_path.exists() and output_path.stat().st_size > 512
    except Exception as pyav_err:
        print(f'[EZ-VAULT-PYAV] ⚠️ Videokodning i PyAV avbröts: {pyav_err}')
        if in_aud is not None:
            try:
                in_aud.close()
            except Exception:
                pass
        if container is not None:
            try:
                container.close()
            except Exception:
                pass
        return False

_FFMPEG_ENC_CACHE = {}

def _probe_available_ffmpeg_encoders(ffmpeg_bin: str) -> set:
    if not ffmpeg_bin:
        return set()
    if ffmpeg_bin in _FFMPEG_ENC_CACHE:
        return _FFMPEG_ENC_CACHE[ffmpeg_bin]
    avail = set()
    try:
        res = subprocess.run([ffmpeg_bin, '-hide_banner', '-encoders'], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=5, check=False)
        out_txt = res.stdout or ''
        for cand in ('libx264', 'libx265', 'libsvtav1', 'libvpx-vp9', 'prores_ks', 'h264_nvenc', 'hevc_nvenc', 'av1_nvenc', 'h264_amf', 'hevc_amf', 'h264_videotoolbox', 'hevc_videotoolbox', 'h264_qsv', 'hevc_qsv'):
            if cand in out_txt:
                avail.add(cand)
    except Exception:
        avail = {'libx264', 'libx265'}
    _FFMPEG_ENC_CACHE[ffmpeg_bin] = avail
    return avail

def _encode_video_with_ffmpeg(frames_bhwc, fps: float, output_path: Path, codec: str, container: str, bit_depth: str, quality: int, audio_wav_path: Path=None, audio_codec: str='Auto', audio_bitrate: str='192k', crop_to_audio: bool=False, save_metadata: bool=True, metadata_payload: dict=None, frame_u8_batch_iter_fn=None, total_frames: int=0, frame_h: int=0, frame_w: int=0) -> bool:
    if callable(frame_u8_batch_iter_fn):
        (n_frames, h, w) = (int(total_frames), int(frame_h), int(frame_w))
    elif _vault_is_frame_container(frames_bhwc):
        (n_frames, h, w, _) = _vault_frame_shape(frames_bhwc)
    else:
        return False
    if n_frames <= 0 or h <= 0 or w <= 0:
        return False
    ffmpeg_bin = _resolve_ffmpeg_binary()
    if not ffmpeg_bin:
        return _encode_video_with_pyav(frames_bhwc, fps, output_path, codec, quality, audio_wav_path, audio_codec, save_metadata=save_metadata, metadata_payload=metadata_payload, frame_u8_batch_iter_fn=frame_u8_batch_iter_fn, total_frames=n_frames, frame_h=h, frame_w=w)
    even_w = max(16, int(w) // 2 * 2)
    even_h = max(16, int(h) // 2 * 2)
    codec_low = str(codec or 'H.264').lower()
    cont_low = str(container or 'MP4').lower()
    depth_low = str(bit_depth or 'Auto').lower()
    pix_fmt = 'yuv420p10le' if '10-bit' in depth_low else 'yuv420p'
    crf_val = str(max(0, min(51, int(quality))))
    try:
        from .engine_ez_01_cinematrix_canvas_ingest import enforce_cinematrix_thermal_shield, _THERMAL_SENTINEL_CACHE
        enforce_cinematrix_thermal_shield('Vault-FFmpeg-Encode', force_inter_stage_pause=True)
        sh_cfg = _THERMAL_SENTINEL_CACHE.get('active_shield_cfg') or {}
        max_ff_t = int(sh_cfg.get('max_ffmpeg_threads', max(2, min(6, int(os.cpu_count() or 8) // 2))))
    except Exception:
        max_ff_t = max(2, min(6, int(os.cpu_count() or 8) // 2))
    cpu_thr = str(max(2, min(12, max_ff_t)))
    avail_enc = _probe_available_ffmpeg_encoders(ffmpeg_bin)
    has_nv = bool(torch.cuda.is_available() and (not getattr(torch.version, 'hip', None)))
    has_amf = bool(torch.cuda.is_available() and getattr(torch.version, 'hip', None))
    has_vt = bool(hasattr(torch.backends, 'mps') and torch.backends.mps.is_available())
    encoder_profiles = []
    if 'h.265' in codec_low or 'hevc' in codec_low:
        if has_nv and 'hevc_nvenc' in avail_enc and pix_fmt == 'yuv420p' and max(even_w, even_h) <= 8192:
            encoder_profiles.append(['-c:v', 'hevc_nvenc', '-rc', 'vbr', '-cq', crf_val, '-preset', 'p5', '-tune', 'hq', '-pix_fmt', pix_fmt, '-tag:v', 'hvc1'])
        elif has_amf and 'hevc_amf' in avail_enc and pix_fmt == 'yuv420p':
            encoder_profiles.append(['-c:v', 'hevc_amf', '-rc', 'cqp', '-qp_i', crf_val, '-qp_p', crf_val, '-pix_fmt', pix_fmt, '-tag:v', 'hvc1'])
        elif has_vt and 'hevc_videotoolbox' in avail_enc and pix_fmt == 'yuv420p':
            encoder_profiles.append(['-c:v', 'hevc_videotoolbox', '-q:v', str(max(35, 100 - int(quality) * 2)), '-pix_fmt', pix_fmt, '-tag:v', 'hvc1'])
        encoder_profiles.append(['-c:v', 'libx265', '-crf', crf_val, '-preset', 'fast', '-threads', cpu_thr, '-pix_fmt', pix_fmt, '-tag:v', 'hvc1'])
    elif 'av1' in codec_low:
        if has_nv and 'av1_nvenc' in avail_enc and pix_fmt == 'yuv420p' and max(even_w, even_h) <= 8192:
            encoder_profiles.append(['-c:v', 'av1_nvenc', '-rc', 'vbr', '-cq', crf_val, '-preset', 'p5', '-pix_fmt', pix_fmt])
        encoder_profiles.append(['-c:v', 'libsvtav1', '-crf', crf_val, '-preset', '8', '-pix_fmt', pix_fmt])
    elif 'vp9' in codec_low:
        encoder_profiles.append(['-c:v', 'libvpx-vp9', '-crf', crf_val, '-b:v', '0', '-deadline', 'good', '-cpu-used', '4', '-row-mt', '1', '-pix_fmt', pix_fmt])
    elif 'prores' in codec_low:
        encoder_profiles.append(['-c:v', 'prores_ks', '-profile:v', '2', '-threads', cpu_thr, '-pix_fmt', 'yuv422p10le'])
    else:
        if has_nv and 'h264_nvenc' in avail_enc and pix_fmt == 'yuv420p' and max(even_w, even_h) <= 4096:
            encoder_profiles.append(['-c:v', 'h264_nvenc', '-rc', 'vbr', '-cq', crf_val, '-preset', 'p5', '-tune', 'hq', '-bf', '2', '-g', '48', '-pix_fmt', pix_fmt])
        elif has_amf and 'h264_amf' in avail_enc and pix_fmt == 'yuv420p':
            encoder_profiles.append(['-c:v', 'h264_amf', '-rc', 'cqp', '-qp_i', crf_val, '-qp_p', crf_val, '-pix_fmt', pix_fmt])
        elif has_vt and 'h264_videotoolbox' in avail_enc and pix_fmt == 'yuv420p':
            encoder_profiles.append(['-c:v', 'h264_videotoolbox', '-q:v', str(max(35, 100 - int(quality) * 2)), '-pix_fmt', pix_fmt])
        encoder_profiles.append(['-c:v', 'libx264', '-crf', crf_val, '-preset', 'fast', '-profile:v', 'high', '-bf', '2', '-g', '48', '-threads', cpu_thr, '-pix_fmt', pix_fmt])
    has_audio = audio_wav_path is not None and audio_wav_path.exists() and (str(audio_codec).lower() != 'mute')
    ffmeta_tmp = output_path.parent / f'.ez_ffmeta_{output_path.stem}_{os.getpid()}.txt'
    fferr_tmp = output_path.parent / f'.ez_fferr_{output_path.stem}_{os.getpid()}.log'
    has_ffmeta_file = False
    if save_metadata:
        has_ffmeta_file = _write_ffmetadata_file(ffmeta_tmp, output_path.stem, metadata_payload if isinstance(metadata_payload, dict) else {})
    wait_timeout_s = max(240, int(n_frames // 12) + 240)
    try:
        for v_args in encoder_profiles:
            cmd = [ffmpeg_bin, '-y', '-hide_banner', '-loglevel', 'error', '-f', 'rawvideo', '-vcodec', 'rawvideo', '-s', f'{w}x{h}', '-pix_fmt', 'rgb24', '-r', f'{max(1.0, float(fps)):.4f}', '-i', '-']
            if has_audio:
                cmd.extend(['-i', str(audio_wav_path)])
            if save_metadata and has_ffmeta_file:
                cmd.extend(['-f', 'ffmetadata', '-i', str(ffmeta_tmp)])
            cmd.extend(['-map', '0:v:0'])
            if has_audio:
                cmd.extend(['-map', '1:a:0'])
            if even_w != w or even_h != h:
                cmd.extend(['-vf', f'scale={even_w}:{even_h}:flags=lanczos'])
            cmd.extend(v_args)
            if has_audio:
                vid_dur_s = float(n_frames) / max(1.0, float(fps))
                cmd.extend(['-af', f'aresample=async=1:first_pts=0,apad=whole_dur={vid_dur_s:.4f},atrim=0:{vid_dur_s:.4f}'])
                ac_low = str(audio_codec or 'Auto').lower()
                ab_str = str(audio_bitrate or '192k')
                if 'opus' in ac_low or (ac_low == 'auto' and cont_low == 'webm'):
                    cmd.extend(['-c:a', 'libopus', '-b:a', ab_str])
                elif 'flac' in ac_low:
                    cmd.extend(['-c:a', 'flac'])
                elif 'wav' in ac_low or 'pcm' in ac_low:
                    cmd.extend(['-c:a', 'pcm_s16le'])
                else:
                    cmd.extend(['-c:a', 'aac', '-b:a', ab_str])
                if crop_to_audio:
                    cmd.append('-shortest')
            if save_metadata:
                if has_ffmeta_file:
                    meta_in_idx = '2' if has_audio else '1'
                    cmd.extend(['-map_metadata', meta_in_idx])
                else:
                    cmd.extend(['-metadata', f'title={output_path.stem}', '-metadata', 'artist=Nordic Quantum Labs // EZ Cinematrix Studio v2.6'])
            else:
                cmd.extend(['-map_metadata', '-1', '-map_chapters', '-1', '-fflags', '+bitexact'])
            if cont_low in ('mp4', 'mov'):
                cmd.extend(['-movflags', '+faststart'])
            cmd.append(str(output_path))
            proc = None
            err_fh = None
            try:
                err_fh = open(str(fferr_tmp), 'wb')
                proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=err_fh, bufsize=16 * 1024 * 1024)
                if callable(frame_u8_batch_iter_fn):
                    for batch_u8 in frame_u8_batch_iter_fn():
                        if proc.poll() is not None:
                            break
                        if batch_u8 is None or int(batch_u8.shape[0]) == 0:
                            continue
                        contig_u8 = np.ascontiguousarray(batch_u8[:, :h, :w, :3], dtype=np.uint8)
                        try:
                            proc.stdin.write(memoryview(contig_u8))
                        except (BrokenPipeError, OSError):
                            break
                else:
                    chunk_sz = 32
                    for s_idx in range(0, n_frames, chunk_sz):
                        if proc.poll() is not None:
                            break
                        e_idx = min(n_frames, s_idx + chunk_sz)
                        if isinstance(frames_bhwc, _EZVaultFrameStore):
                            batch_u8 = frames_bhwc.read_u8_numpy(s_idx, e_idx, even_h=h, even_w=w)
                        else:
                            batch_u8 = (frames_bhwc[s_idx:e_idx, :h, :w, :3] * 255.0).clamp(0.0, 255.0).to(torch.uint8).contiguous().numpy()
                        try:
                            proc.stdin.write(memoryview(batch_u8))
                        except (BrokenPipeError, OSError):
                            break
                try:
                    proc.stdin.close()
                except Exception:
                    pass
                proc.wait(timeout=wait_timeout_s)
                if err_fh is not None:
                    err_fh.close()
                    err_fh = None
                if proc.returncode == 0 and output_path.exists() and (output_path.stat().st_size > 512):
                    return True
                err_msg = fferr_tmp.read_text(encoding='utf-8', errors='replace').strip() if fferr_tmp.exists() else ''
                enc_lbl = v_args[1] if len(v_args) > 1 else 'ffmpeg'
                if output_path.exists() and output_path.stat().st_size > 4096 and ((not has_audio) or _verify_media_has_audio_stream(output_path)):
                    return True
                if err_msg:
                    print(f'[EZ-VAULT-FFMPEG] ⚠️ {enc_lbl} returnerade kod {proc.returncode}: {err_msg[:280]}')
            except Exception as ff_exc:
                if err_fh is not None:
                    try:
                        err_fh.close()
                    except Exception:
                        pass
                if proc is not None:
                    try:
                        proc.kill()
                    except Exception as _ez_diag_err:
                        _ez_diag_warn('_encode_video_with_ffmpeg:3299', _ez_diag_err)
                enc_lbl = v_args[1] if len(v_args) > 1 else 'ffmpeg'
                print(f'[EZ-VAULT-FFMPEG] ⚠️ {enc_lbl} processfel: {ff_exc}')
                if output_path.exists() and output_path.stat().st_size > 4096 and ((not has_audio) or _verify_media_has_audio_stream(output_path)):
                    return True
    finally:
        for tmp_f in (ffmeta_tmp, fferr_tmp):
            if tmp_f.exists():
                try:
                    tmp_f.unlink()
                except Exception:
                    pass
    return _encode_video_with_pyav(frames_bhwc, fps, output_path, codec, quality, audio_wav_path, audio_codec, save_metadata=save_metadata, metadata_payload=metadata_payload, frame_u8_batch_iter_fn=frame_u8_batch_iter_fn, total_frames=n_frames, frame_h=h, frame_w=w)


def _load_vault_spandrel_upscaler(upscale_model_name: str, auto_download: bool = True) -> tuple:
    if not upscale_model_name or str(upscale_model_name) == 'None':
        return (None, None, None, 1, '')
    m_name = str(upscale_model_name)
    m_low = m_name.lower()
    m_path = folder_paths.get_full_path('upscale_models', m_name)
    if not m_path and auto_download:
        try:
            from .engine_ez_10_cinematrix_civitai_controller import ensure_hardware_optimal_asset_local
            resolved_m = ensure_hardware_optimal_asset_local(m_name, folder_category='upscale_models', expected_modality='VIDEO', allow_explicit_gguf=False)
            m_path = folder_paths.get_full_path('upscale_models', resolved_m) or folder_paths.get_full_path('upscale_models', m_name)
        except Exception:
            m_path = None
    if not m_path:
        return (None, None, None, 1, m_name)
    sd = comfy.utils.load_torch_file(m_path, safe_load=True)
    try:
        from spandrel import ModelLoader
        up_model = ModelLoader().load_from_state_dict(sd).eval()
    except Exception:
        from comfy_extras.chainner_models import model_loading
        up_model = model_loading.load_state_dict(sd).eval()
    dev = comfy.model_management.get_torch_device()
    model_dt = torch.float16 if dev.type == 'cuda' else torch.float32
    try:
        up_model = up_model.to(device=dev, dtype=model_dt)
    except Exception:
        model_dt = torch.float32
        up_model = up_model.to(device=dev)
    raw_scale = int(getattr(up_model, 'scale', 0) or (1 if '1x' in m_low else 4 if '4x' in m_low else 8 if '8x' in m_low else 2))
    return (up_model, dev, model_dt, max(1, raw_scale), m_name)


def _upscale_spandrel_microbatch(sub_bhwc: torch.Tensor, up_model, dev, model_dt, scale_f: float, target_h: int, target_w: int, eff_tile: int, is_inplace_1x: bool = False, blend_1x: float = 0.11) -> torch.Tensor:
    (_, h, w, _) = sub_bhwc.shape
    in_bchw = sub_bhwc[:, :, :, :3].movedim(-1, 1).contiguous()
    up_bchw = comfy.utils.tiled_scale(
        in_bchw,
        lambda a: up_model(a.to(device=dev, dtype=model_dt)).float(),
        tile_x=eff_tile,
        tile_y=eff_tile,
        overlap=16,
        upscale_amount=scale_f,
        output_device=dev,
        pbar=None,
    )
    if is_inplace_1x and up_bchw.shape[-2:] == (h, w):
        base_dev = in_bchw.to(device=up_bchw.device, dtype=up_bchw.dtype)
        delta_1x = torch.clamp(up_bchw - base_dev, -0.032, 0.032) * float(blend_1x)
        return torch.clamp((base_dev + delta_1x).movedim(1, -1).detach().cpu().float(), 0.0, 1.0)
    if int(up_bchw.shape[-2]) != int(target_h) or int(up_bchw.shape[-1]) != int(target_w):
        up_bchw = comfy.utils.common_upscale(up_bchw, int(target_w), int(target_h), 'lanczos', 'disabled')
    return torch.clamp(up_bchw.movedim(1, -1).detach().cpu().float(), 0.0, 1.0)


def _apply_real_upscale_model(frames_bhwc, upscale_model_name: str, tile_sz: int=512, target_scale_cap: int=2, batch_step: int=8, auto_download: bool=True):
    if not upscale_model_name or str(upscale_model_name) == 'None' or (not _vault_is_frame_container(frames_bhwc)):
        return frames_bhwc
    (total_f, h, w, _c) = _vault_frame_shape(frames_bhwc)
    if total_f <= 0:
        return frames_bhwc
    up_model = None
    out_store = None
    try:
        (up_model, dev, model_dt, raw_scale, m_name) = _load_vault_spandrel_upscaler(upscale_model_name, auto_download=auto_download)
        if up_model is None:
            return frames_bhwc
        m_low = m_name.lower()
        scale_f = float(max(1, raw_scale))
        cap_scale = max(1, int(target_scale_cap or 2))
        target_h = int(h * cap_scale)
        target_w = int(w * cap_scale)
        blend_1x = 0.08 if 'contrast' in m_low else 0.11
        is_inplace_1x = (cap_scale == 1 and raw_scale == 1)
        max_b = 4 if (raw_scale >= 4 and max(h, w) > 1024) else (8 if raw_scale >= 4 else 12)
        step = max(1, min(max_b, int(batch_step or max_b)))
        eff_tile = max(384, min(int(tile_sz or 768), 768 if max(h, w) <= 1024 else 512))
        if not is_inplace_1x:
            out_store = _EZVaultFrameStore(total_f, target_h, target_w, 3)
        ki = 0
        tot_up_batches = max(1, (total_f + step - 1) // step)
        while ki < total_f:
            if hasattr(comfy.model_management, 'throw_exception_if_processing_interrupted'):
                comfy.model_management.throw_exception_if_processing_interrupted()
            batch_i = ki // max(1, step)
            if batch_i == 0 or batch_i % 8 == 0:
                try:
                    from .engine_ez_01_cinematrix_canvas_ingest import enforce_cinematrix_thermal_shield
                    sh_res = enforce_cinematrix_thermal_shield(
                        f'Vault-Upscale-{m_name}',
                        step_idx=batch_i,
                        total_steps=tot_up_batches,
                        force_inter_stage_pause=(ki == 0),
                    )
                    rt_ov = sh_res.get('runtime_overrides') if isinstance(sh_res, dict) and isinstance(sh_res.get('runtime_overrides'), dict) else {}
                    if bool(rt_ov.get('is_warm', False)):
                        if rt_ov.get('tile_size'):
                            eff_tile = max(256, min(eff_tile, int(rt_ov['tile_size'])))
                        if rt_ov.get('upscale_chunk_t'):
                            step = max(1, min(step, int(rt_ov['upscale_chunk_t'])))
                except Exception as _ez_diag_err:
                    _ez_diag_warn('_apply_real_upscale_model:3415', _ez_diag_err)
            cur_end = min(total_f, ki + step)
            try:
                with torch.inference_mode():
                    sub_bhwc = _vault_read_frames_float(frames_bhwc, ki, cur_end)
                    chunk_out = _upscale_spandrel_microbatch(
                        sub_bhwc,
                        up_model,
                        dev,
                        model_dt,
                        scale_f=scale_f,
                        target_h=target_h,
                        target_w=target_w,
                        eff_tile=eff_tile,
                        is_inplace_1x=is_inplace_1x,
                        blend_1x=blend_1x,
                    )
                    if is_inplace_1x:
                        _vault_write_frames_float(frames_bhwc, ki, chunk_out)
                    else:
                        out_store.write_float(ki, chunk_out)
                ki = cur_end
            except (torch.OutOfMemoryError, RuntimeError) as oom_exc:
                if 'out of memory' in str(oom_exc).lower() and (step > 1 or eff_tile > 256):
                    if torch.cuda.is_available():
                        torch.cuda.empty_cache()
                    if step > 1:
                        step = max(1, step // 2)
                    else:
                        eff_tile = max(256, eff_tile // 2)
                    continue
                raise
        if is_inplace_1x:
            return frames_bhwc
        if isinstance(frames_bhwc, torch.Tensor) and out_store._tensor is not None:
            res_t = out_store.to_output_tensor(max_return_bytes=1_200_000_000)
            out_store.close()
            out_store = None
            return res_t
        ret_store = out_store
        out_store = None
        return ret_store
    except Exception as up_exc:
        if out_store is not None:
            out_store.close()
        print(f'[EZ-VAULT] Upscaler fallback notice ({upscale_model_name}): {up_exc}')
        return frames_bhwc
    finally:
        if up_model is not None:
            try:
                up_model.to('cpu')
            except Exception:
                pass
            del up_model
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

def _blend_segment_seam_with_optical_flow(prev_frames: torch.Tensor, next_frames: torch.Tensor, overlap_px: int, dev: torch.device) -> torch.Tensor:
    if not isinstance(prev_frames, torch.Tensor) or not isinstance(next_frames, torch.Tensor):
        return next_frames
    if prev_frames.shape[0] < 1 or next_frames.shape[0] < 1:
        return torch.cat([prev_frames, next_frames], dim=0)
    if next_frames.shape[0] == 1:
        return prev_frames
    ov = min(max(1, int(overlap_px or 2)), int(prev_frames.shape[0]), int(next_frames.shape[0]))
    f_prev = prev_frames[-ov:].float()
    f_next = next_frames[:ov].float()
    next_rest = next_frames[ov:].float()
    try:
        ref_p = prev_frames[-min(4, int(prev_frames.shape[0])):, :, :, :3].float().mean(dim=0, keepdim=True)
        ref_n = next_frames[:min(4, int(next_frames.shape[0])), :, :, :3].float().mean(dim=0, keepdim=True)
        seam_luma_gap = float((ref_p - ref_n).abs().mean().item())
        if seam_luma_gap >= 0.145:
            return torch.cat([prev_frames, next_rest], dim=0)
        p_mean = ref_p.mean(dim=(1, 2), keepdim=True)
        p_std = torch.clamp(ref_p.std(dim=(1, 2), keepdim=True), min=1e-04)
        n_mean = ref_n.mean(dim=(1, 2), keepdim=True)
        n_std = torch.clamp(ref_n.std(dim=(1, 2), keepdim=True), min=1e-04)
        gain_c = torch.clamp(p_std / n_std, 0.90, 1.10)
        mean_shift = torch.clamp(p_mean - n_mean, -0.045, 0.045)
        f_next_matched = torch.clamp((f_next[:, :, :, :3] - n_mean) * gain_c + (n_mean + mean_shift), 0.0, 1.0)
        f_next = f_next.clone()
        f_next[:, :, :, :3] = torch.lerp(f_next[:, :, :, :3], f_next_matched, 0.55)
        if next_rest.shape[0] > 0:
            fade_len = min(14, int(next_rest.shape[0]))
            sub_r = next_rest[:fade_len, :, :, :3]
            r_matched = torch.clamp((sub_r - n_mean) * gain_c + (n_mean + mean_shift), 0.0, 1.0)
            lin_f = torch.linspace(0.0, 1.0, steps=fade_len, device=next_rest.device, dtype=torch.float32).view(fade_len, 1, 1, 1)
            fade_w = 0.42 * (0.5 + 0.5 * torch.cos(lin_f * math.pi))
            next_rest = next_rest.clone()
            next_rest[:fade_len, :, :, :3] = torch.lerp(sub_r, r_matched, fade_w)
    except Exception as _ez_diag_err:
        _ez_diag_warn('_blend_segment_seam_with_optical_flow:3507', _ez_diag_err)
    alpha = torch.linspace(1.0 / float(ov + 1), float(ov) / float(ov + 1), ov, device=f_prev.device, dtype=torch.float32).view(ov, 1, 1, 1)
    blend_w = 0.5 - 0.5 * torch.cos(alpha * math.pi)
    seam_ov = torch.clamp(torch.lerp(f_prev, f_next, blend_w), 0.0, 1.0)
    return torch.cat([prev_frames[:-ov], seam_ov, next_rest], dim=0)

def _resolve_rife_checkpoint_path(rife_model: str, auto_download: bool = True):
    if not rife_model or 'optical_flow' in str(rife_model).lower() or 'raft' in str(rife_model).lower() or str(rife_model) == 'None':
        return None
    clean_name = Path(str(rife_model)).name
    base_m = Path(folder_paths.models_dir)
    base_c = Path(getattr(folder_paths, 'base_path', base_m.parent))
    search_dirs = [
        base_m / 'rife',
        base_m / 'vfi',
        base_m / 'frame_interpolation',
        base_m / 'upscale_models',
        base_c / 'custom_nodes' / 'ComfyUI-Frame-Interpolation' / 'ckpts' / 'rife',
        base_c / 'models' / 'rife',
    ]

    def _scan_local_rife():
        for s_dir in search_dirs:
            if not s_dir.exists():
                continue
            direct = s_dir / clean_name
            if direct.exists():
                return direct
            for pth in s_dir.rglob('*.pth'):
                if pth.name.lower() == clean_name.lower():
                    return pth
        return None

    found_local = _scan_local_rife()
    if found_local is not None:
        return found_local
    if auto_download:
        try:
            from .engine_ez_10_cinematrix_civitai_controller import ensure_hardware_optimal_asset_local
            ensure_hardware_optimal_asset_local(clean_name, folder_category='rife', expected_modality='VIDEO', allow_explicit_gguf=False)
            return _scan_local_rife()
        except Exception as exc:
            print(f'[EZ-VAULT-RIFE] ⚠️ Kunde inte auto-hämta RIFE-modell "{clean_name}": {exc}')
    return None


def _is_seedvr2_upscale_selection(upscale_model_name: str) -> bool:
    s = str(upscale_model_name or '').strip()
    if not s or s == 'None':
        return False
    low = s.lower()
    if low.startswith(('seedvr2/', 'seedvr2\\')):
        return True
    try:
        from .engine_ez_10_cinematrix_civitai_controller import _find_local_asset_full_path, strip_display_badge_from_asset_name
        clean_s = strip_display_badge_from_asset_name(s)
        (_, full_p) = _find_local_asset_full_path(clean_s, 'upscale_models')
        if full_p and str(full_p).lower().endswith(('.safetensors', '.sft')):
            hdr = _inspect_seedvr2_safetensors_header(full_p)
            if hdr.get('role') == 'seedvr2_dit':
                return True
            if hdr.get('role') == 'spandrel':
                return False
    except Exception as _ez_diag_err:
        _ez_diag_warn('_is_seedvr2_upscale_selection:3571', _ez_diag_err)
    return 'seedvr2' in low


def _extract_comfy_node_accepted_inputs(node_cls) -> dict:
    accepted = {}
    try:
        if hasattr(node_cls, 'INPUT_TYPES') and callable(node_cls.INPUT_TYPES):
            it = node_cls.INPUT_TYPES()
            if isinstance(it, dict):
                for sec in ('required', 'optional'):
                    sub = it.get(sec)
                    if isinstance(sub, dict):
                        for (k, v) in sub.items():
                            accepted[k] = v
    except Exception as _ez_diag_err:
        _ez_diag_warn('_extract_comfy_node_accepted_inputs:3587', _ez_diag_err)
    if not accepted and hasattr(node_cls, 'define_schema') and callable(node_cls.define_schema):
        try:
            schema = node_cls.define_schema()
            for inp in (getattr(schema, 'inputs', None) or []):
                inp_id = getattr(inp, 'id', None)
                if inp_id:
                    opts = getattr(inp, 'options', None)
                    accepted[str(inp_id)] = (list(opts),) if isinstance(opts, (list, tuple)) else ('ANY',)
        except Exception as _ez_diag_err:
            _ez_diag_warn('_extract_comfy_node_accepted_inputs:3597', _ez_diag_err)
    if not accepted:
        import inspect
        fn = getattr(node_cls, 'execute', None) or getattr(node_cls, getattr(node_cls, 'FUNCTION', ''), None)
        if callable(fn):
            try:
                sig = inspect.signature(fn)
                for p_name in sig.parameters:
                    if p_name not in ('self', 'cls'):
                        accepted[p_name] = ('ANY',)
            except Exception as _ez_diag_err:
                _ez_diag_warn('_extract_comfy_node_accepted_inputs:3608', _ez_diag_err)
    return accepted


def _coerce_combo_option_if_needed(spec_tuple, desired_val):
    if not isinstance(spec_tuple, (list, tuple)) or len(spec_tuple) == 0:
        return desired_val
    choices = spec_tuple[0]
    if not isinstance(choices, (list, tuple)) or not choices or isinstance(desired_val, torch.Tensor):
        return desired_val
    if desired_val in choices:
        return desired_val
    des_s = str(desired_val)
    des_base = os.path.basename(des_s).lower()
    for ch in choices:
        ch_s = str(ch)
        if ch_s.lower() == des_s.lower() or os.path.basename(ch_s).lower() == des_base:
            return ch
    if des_base in ('ema_vae_fp16.safetensors', 'seedvr2_ema_vae_fp16.safetensors'):
        for ch in choices:
            if os.path.basename(str(ch)).lower() in ('ema_vae_fp16.safetensors', 'seedvr2_ema_vae_fp16.safetensors'):
                return ch
    if des_s.lower().startswith('cuda'):
        for ch in choices:
            if str(ch).lower().startswith('cuda'):
                return ch
    return desired_val


def _invoke_comfy_node_cls(node_cls, **kwargs):
    accepted = _extract_comfy_node_accepted_inputs(node_cls)
    call_kw = {}
    if accepted:
        for (k, v) in kwargs.items():
            if k in accepted:
                call_kw[k] = _coerce_combo_option_if_needed(accepted[k], v)
    else:
        call_kw = dict(kwargs)
    if hasattr(node_cls, 'execute') and callable(node_cls.execute) and (not hasattr(node_cls, 'FUNCTION') or getattr(node_cls, 'FUNCTION') == 'execute'):
        res = node_cls.execute(**call_kw)
    else:
        inst = node_cls()
        fn_name = str(getattr(inst, 'FUNCTION', 'execute'))
        res = getattr(inst, fn_name)(**call_kw)
    if hasattr(res, 'args') and isinstance(getattr(res, 'args'), (tuple, list)) and len(res.args) > 0:
        return res.args[0]
    if isinstance(res, dict) and 'result' in res and isinstance(res['result'], (tuple, list)) and len(res['result']) > 0:
        return res['result'][0]
    if isinstance(res, (tuple, list)) and len(res) > 0:
        return res[0]
    return res


def _load_seedvr2_custom_node_classes() -> dict:
    try:
        import nodes as comfy_nodes
        mappings = getattr(comfy_nodes, 'NODE_CLASS_MAPPINGS', {}) or {}
    except Exception:
        mappings = {}
    out = {
        'dit_loader': mappings.get('SeedVR2LoadDiTModel'),
        'vae_loader': mappings.get('SeedVR2LoadVAEModel'),
        'upscaler': mappings.get('SeedVR2VideoUpscaler'),
        'legacy_single': mappings.get('SeedVR2'),
    }
    return out


def _apply_seedvr2_temporal_upscaler(
    frames_bhwc,
    upscale_model_name: str,
    seedvr2_resolution: int = 1080,
    seedvr2_batch_size: int = 9,
    seedvr2_color_correction: str = 'wavelet',
    seedvr2_blocks_to_swap: int = -1,
    hard_cut_pair_indices: set = None,
    tier_profile: dict = None,
    seed_val: int = 42,
    auto_download: bool = True,
) -> tuple:
    if not _vault_is_frame_container(frames_bhwc):
        return (frames_bhwc, {})
    (total_f, _in_h, _in_w, _in_c) = _vault_frame_shape(frames_bhwc)
    if total_f == 0:
        return (frames_bhwc, {})
    from .engine_ez_10_cinematrix_civitai_controller import (
        _ensure_seedvr2_and_rife_folder_paths,
        _find_local_asset_full_path,
        ensure_hardware_optimal_asset_local,
        is_gguf_asset_filename,
        resolve_hardware_optimal_seedvr2_filename,
        strip_display_badge_from_asset_name,
    )
    _ensure_seedvr2_and_rife_folder_paths()
    prof = dict(tier_profile) if isinstance(tier_profile, dict) else {}
    vram_gb = float(prof.get('vram_gb', 0.0) or 0.0)
    if vram_gb <= 0.0 and torch.cuda.is_available():
        try:
            vram_gb = float(torch.cuda.get_device_properties(0).total_memory) / (1024.0 ** 3)
        except Exception:
            vram_gb = 16.0
    if vram_gb <= 0.0:
        vram_gb = 16.0
    raw_clean = strip_display_badge_from_asset_name(str(upscale_model_name or ''))
    explicit_gguf_selected = is_gguf_asset_filename(raw_clean) or ('[explicit gguf]' in str(upscale_model_name or '').lower())
    dit_filename = resolve_hardware_optimal_seedvr2_filename(
        upscale_model_name,
        vram_gb=vram_gb,
        allow_explicit_gguf=explicit_gguf_selected,
    )
    if auto_download:
        dit_filename = os.path.basename(
            ensure_hardware_optimal_asset_local(
                f'SEEDVR2/{dit_filename}',
                folder_category='SEEDVR2',
                expected_modality='VIDEO',
                vram_gb=vram_gb,
                allow_explicit_gguf=explicit_gguf_selected,
            )
        )
    (dit_rel, dit_full_p) = _find_local_asset_full_path(dit_filename, 'SEEDVR2')
    (vae_rel, vae_full_p) = _find_local_seedvr2_vae_header_first()
    if not dit_full_p:
        raise FileNotFoundError(
            f'[EZ-VAULT-SEEDVR2] SeedVR2 DiT-modellen "{dit_filename}" saknas i ComfyUI/models/SEEDVR2/. Ladda ner den i EZ [10] eller aktivera auto_download_missing_models.'
        )
    if not vae_full_p:
        raise FileNotFoundError(
            '[EZ-VAULT-SEEDVR2] SeedVR2 3D-VAE ("ema_vae_fp16.safetensors") saknas i ComfyUI/models/SEEDVR2/. Ladda ner via EZ [10] eller aktivera auto_download_missing_models.'
        )
    cls_bundle = _load_seedvr2_custom_node_classes()
    has_modular_v25 = bool(cls_bundle['dit_loader'] and cls_bundle['vae_loader'] and cls_bundle['upscaler'])
    has_legacy_node = bool(cls_bundle['legacy_single'])
    if (not has_modular_v25) and (not has_legacy_node):
        raise RuntimeError(
            '[EZ-VAULT-SEEDVR2] Custom node "ComfyUI-SeedVR2_VideoUpscaler" (numz) är inte installerad i ComfyUI/custom_nodes/. '
            'Installera "https://github.com/numz/ComfyUI-SeedVR2_VideoUpscaler" för äkta 1-stegs SeedVR2 videouppskalning (ingen syntetisk fallback körs).'
        )
    if hasattr(comfy.model_management, 'unload_all_models'):
        comfy.model_management.unload_all_models()
    if hasattr(comfy.model_management, 'soft_empty_cache'):
        comfy.model_management.soft_empty_cache()
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    eff_res = max(480, min(2160, (int(seedvr2_resolution or 1080) // 16) * 16))
    raw_bs = max(5, int(seedvr2_batch_size or 9))
    eff_batch = max(5, ((raw_bs - 1) // 4) * 4 + 1)
    if vram_gb <= 16.5:
        eff_batch = min(eff_batch, 9)
    dit_hdr = _inspect_seedvr2_safetensors_header(dit_full_p)
    hdr_tier = dit_hdr.get('param_tier', 'unknown')
    hdr_prec = dit_hdr.get('precision', 'unknown')
    if hdr_tier in ('3b', '7b'):
        is_7b_model = (hdr_tier == '7b')
    else:
        is_7b_model = '7b' in dit_filename.lower()
    if hdr_prec != 'unknown':
        is_fp16_dit = hdr_prec in ('fp16', 'bf16', 'fp32')
    else:
        is_fp16_dit = ('fp16' in dit_filename.lower() or 'bf16' in dit_filename.lower()) and ('fp8' not in dit_filename.lower())
    if int(seedvr2_blocks_to_swap) >= 0:
        eff_swap = max(0, min(36, int(seedvr2_blocks_to_swap)))
    else:
        if vram_gb < 18.0:
            eff_swap = 24 if (is_7b_model and is_fp16_dit) else (20 if is_7b_model else (14 if is_fp16_dit else 0))
        elif vram_gb < 28.0:
            eff_swap = 16 if (is_7b_model and is_fp16_dit) else 0
        else:
            eff_swap = 0
    eff_tile = 512 if (vram_gb < 14.5 or str(prof.get('thermal_protection_mode', '')) == 'cool_quiet_safe') else 768
    try:
        from .engine_ez_01_cinematrix_canvas_ingest import enforce_cinematrix_thermal_shield
        sh_s = enforce_cinematrix_thermal_shield('Vault-SeedVR2-Init', tier_profile=prof, force_inter_stage_pause=True)
        rt_s = sh_s.get('runtime_overrides') if isinstance(sh_s, dict) and isinstance(sh_s.get('runtime_overrides'), dict) else {}
        if bool(rt_s.get('is_warm', False)):
            eff_batch = 5
            eff_tile = 512
    except Exception as _ez_diag_err:
        _ez_diag_warn('_apply_seedvr2_temporal_upscaler:3787', _ez_diag_err)
    dev_str = 'cuda:0' if torch.cuda.is_available() else 'cpu'
    eff_color = str(seedvr2_color_correction or 'wavelet').strip().lower()
    sorted_cuts = sorted(int(k) for k in (hard_cut_pair_indices or set()) if 0 <= int(k) < (total_f - 1))
    shot_bounds = [0] + [k + 1 for k in sorted_cuts] + [total_f]
    dit_handle = None
    vae_handle = None
    out_store = None
    write_cursor = 0
    hdr_tag = f"{(hdr_tier.upper() if hdr_tier != 'unknown' else ('7B' if is_7b_model else '3B'))}/{(hdr_prec.upper() if hdr_prec != 'unknown' else ('FP16' if is_fp16_dit else 'FP8'))}"
    print(
        f'[EZ-VAULT-SEEDVR2] 🚀 Kör äkta SeedVR2 Temporal Video Upscaler före RIFE: '
        f'DiT={dit_filename} [Header:{hdr_tag}] | VAE={os.path.basename(vae_full_p)} | Kortaste sida={eff_res}px | '
        f'4n+1 Fönster={eff_batch} | BlockSwap={eff_swap} | Color={eff_color} | Scensegment={len(shot_bounds) - 1}'
    )
    try:
        if has_modular_v25:
            dit_handle = _invoke_comfy_node_cls(
                cls_bundle['dit_loader'],
                model=dit_rel or dit_filename,
                device=dev_str,
                blocks_to_swap=eff_swap,
                swap_io_components=bool(eff_swap >= 20),
                offload_device='cpu' if eff_swap > 0 else 'none',
                cache_model=False,
                attention_mode='sdpa',
            )
            vae_handle = _invoke_comfy_node_cls(
                cls_bundle['vae_loader'],
                model=vae_rel or os.path.basename(vae_full_p),
                device=dev_str,
                encode_tiled=True,
                encode_tile_size=eff_tile,
                encode_tile_overlap=128,
                decode_tiled=True,
                decode_tile_size=eff_tile,
                decode_tile_overlap=128,
                tile_debug='false',
                offload_device='cpu',
                cache_model=False,
            )
        for seg_i in range(len(shot_bounds) - 1):
            s_start = shot_bounds[seg_i]
            s_end = shot_bounds[seg_i + 1]
            if s_end <= s_start:
                continue
            if hasattr(comfy.model_management, 'throw_exception_if_processing_interrupted'):
                comfy.model_management.throw_exception_if_processing_interrupted()
            seg_in = _vault_read_frames_float(frames_bhwc, s_start, s_end).contiguous()
            orig_seg_len = int(seg_in.shape[0])
            if orig_seg_len < 5:
                pad_n = 5 - orig_seg_len
                seg_run = torch.cat([seg_in, seg_in[-1:].expand(pad_n, -1, -1, -1)], dim=0)
            else:
                seg_run = seg_in
            seg_batch_4n1 = min(eff_batch, max(5, ((int(seg_run.shape[0]) - 1) // 4) * 4 + 1))
            temp_ov = 1 if (int(seg_run.shape[0]) > seg_batch_4n1 and seg_batch_4n1 >= 9) else 0
            safe_base_seed = int(abs(int(seed_val if seed_val is not None else 42)) % 2147483000)
            seg_seed_u32 = int((safe_base_seed + seg_i) % 2147483000)
            if has_modular_v25:
                seg_out = _invoke_comfy_node_cls(
                    cls_bundle['upscaler'],
                    image=seg_run,
                    images=seg_run,
                    dit=dit_handle,
                    vae=vae_handle,
                    seed=seg_seed_u32,
                    resolution=eff_res,
                    new_resolution=eff_res,
                    max_resolution=0,
                    batch_size=seg_batch_4n1,
                    uniform_batch_size=False,
                    temporal_overlap=temp_ov,
                    prepend_frames=0,
                    color_correction=eff_color,
                    input_noise_scale=0.0,
                    latent_noise_scale=0.0,
                    offload_device='cpu',
                    enable_debug=False,
                )
            else:
                seg_out = _invoke_comfy_node_cls(
                    cls_bundle['legacy_single'],
                    images=seg_run,
                    image=seg_run,
                    model=dit_rel or dit_filename,
                    seed=seg_seed_u32,
                    new_resolution=eff_res,
                    resolution=eff_res,
                    batch_size=seg_batch_4n1,
                    color_correction=eff_color,
                    preserve_vram=True,
                )
            if not isinstance(seg_out, torch.Tensor) or seg_out.ndim != 4 or int(seg_out.shape[0]) < orig_seg_len:
                raise RuntimeError(
                    f'[EZ-VAULT-SEEDVR2] Ogiltig utdata från SeedVR2 på scensegment {seg_i + 1}: {type(seg_out)}'
                )
            seg_trimmed = torch.clamp(seg_out[:orig_seg_len, :, :, :3].detach().cpu().float(), 0.0, 1.0)
            if out_store is None:
                out_store = _EZVaultFrameStore(total_f, int(seg_trimmed.shape[1]), int(seg_trimmed.shape[2]), 3)
            out_store.write_float(write_cursor, seg_trimmed)
            write_cursor += orig_seg_len
        meta_out = {
            'seedvr2_active': True,
            'seedvr2_model': dit_filename,
            'seedvr2_vae': os.path.basename(vae_full_p),
            'seedvr2_resolution': eff_res,
            'seedvr2_batch_size': eff_batch,
            'seedvr2_color_correction': eff_color,
            'seedvr2_blocks_to_swap': eff_swap,
        }
        if out_store is None:
            return (frames_bhwc, meta_out)
        if isinstance(frames_bhwc, torch.Tensor) and out_store._tensor is not None:
            res_t = out_store.to_output_tensor(max_return_bytes=1_200_000_000)
            out_store.close()
            out_store = None
            return (res_t, meta_out)
        ret_store = out_store
        out_store = None
        return (ret_store, meta_out)
    except Exception:
        if out_store is not None:
            out_store.close()
        raise
    finally:
        del dit_handle
        del vae_handle
        if hasattr(comfy.model_management, 'unload_all_models'):
            comfy.model_management.unload_all_models()
        if hasattr(comfy.model_management, 'soft_empty_cache'):
            comfy.model_management.soft_empty_cache()
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

def _build_and_load_rife_ifnet(ckpt_path: Path, dev: torch.device):
    import torch.nn as nn
    import torch.nn.functional as F
    cache_key = f'rife_ifnet::{ckpt_path}'
    cached = _VAULT_KEYPOINT_CACHE.get(cache_key)
    if cached is not None:
        return cached.to(device=dev, dtype=torch.float32).eval()
    raw_sd = comfy.utils.load_torch_file(str(ckpt_path), safe_load=True)
    if hasattr(raw_sd, 'eval') and callable(raw_sd) and not isinstance(raw_sd, dict):
        _VAULT_KEYPOINT_CACHE[cache_key] = raw_sd.eval()
        return raw_sd.to(device=dev, dtype=torch.float32).eval()
    sd = {str(k).replace('module.', ''): v for (k, v) in raw_sd.items()}
    has_seq_encode = ('encode.0.weight' in sd and 'encode.1.weight' in sd)
    has_cnn_encode = ('encode.cnn0.weight' in sd and 'encode.cnn3.weight' in sd)
    has_cnn_head = ('head.cnn0.weight' in sd and 'head.cnn3.weight' in sd)
    use_resconv = ('block0.convblock.0.conv.weight' in sd) or ('block0.convblock.0.beta' in sd)
    use_ps_lastconv = ('block0.lastconv.0.weight' in sd)

    def _conv(in_p, out_p, k=3, s=1, p=1):
        return nn.Sequential(nn.Conv2d(in_p, out_p, kernel_size=k, stride=s, padding=p, bias=True), nn.LeakyReLU(0.2, True))

    class _RifeCnnHead(nn.Module):
        def __init__(self, c_mid: int = 16, c_out: int = 4):
            nn.Module.__init__(self)
            self.cnn0 = nn.Conv2d(3, c_mid, 3, 2, 1)
            self.cnn1 = nn.Conv2d(c_mid, c_mid, 3, 1, 1)
            self.cnn2 = nn.Conv2d(c_mid, c_mid, 3, 1, 1)
            self.cnn3 = nn.ConvTranspose2d(c_mid, c_out, 4, 2, 1)
            self.relu = nn.LeakyReLU(0.2, True)

        def forward(self, x):
            x0 = self.relu(self.cnn0(x))
            x1 = self.relu(self.cnn1(x0))
            x2 = self.relu(self.cnn2(x1))
            return self.cnn3(x2)

    class _ResConv(nn.Module):
        def __init__(self, c: int, beta_shape=(1, 1, 1, 1)):
            nn.Module.__init__(self)
            self.conv = nn.Conv2d(c, c, kernel_size=3, stride=1, padding=1, bias=True)
            self.beta = nn.Parameter(torch.ones(beta_shape), requires_grad=True)
            self.relu = nn.LeakyReLU(0.2, True)

        def forward(self, x):
            b_scale = self.beta if len(self.beta.shape) == 4 else self.beta.view(1, -1, 1, 1)
            return self.relu(self.conv(x) * b_scale + x)

    class _IFBlock(nn.Module):
        def __init__(self, blk_name: str, in_planes: int, c: int = 64):
            nn.Module.__init__(self)
            self.in_planes = int(in_planes)
            self.use_ps = bool(use_ps_lastconv)
            c_mid = int(sd.get(f'{blk_name}.conv0.0.0.weight', torch.empty(max(1, c // 2), in_planes, 3, 3)).shape[0])
            self.conv0 = nn.Sequential(_conv(in_planes, c_mid, 3, 2, 1), _conv(c_mid, c, 3, 2, 1))
            if use_resconv:
                n_cb = sum(1 for k in sd.keys() if k.startswith(f'{blk_name}.convblock.') and k.endswith('.conv.weight'))
                n_cb = n_cb if n_cb > 0 else 8
                cb_layers = []
                for cb_i in range(n_cb):
                    b_t = sd.get(f'{blk_name}.convblock.{cb_i}.beta')
                    b_shape = tuple(int(d) for d in b_t.shape) if b_t is not None else (1, c, 1, 1)
                    cb_layers.append(_ResConv(c, beta_shape=b_shape))
                self.convblock = nn.Sequential(*cb_layers)
            else:
                n_cb = sum(1 for k in sd.keys() if k.startswith(f'{blk_name}.convblock.') and k.endswith('.0.weight'))
                n_cb = n_cb if n_cb > 0 else 8
                self.convblock = nn.Sequential(*[_conv(c, c) for _ in range(n_cb)])
            if self.use_ps:
                lc_out = int(sd.get(f'{blk_name}.lastconv.0.weight', torch.empty(c, 24, 4, 4)).shape[1])
                self.lastconv = nn.Sequential(nn.ConvTranspose2d(c, lc_out, 4, 2, 1), nn.PixelShuffle(2))
            else:
                lc_out = int(sd.get(f'{blk_name}.lastconv.weight', torch.empty(c, 5, 4, 4)).shape[1])
                self.lastconv = nn.ConvTranspose2d(c, lc_out, 4, 2, 1)

        def forward(self, x, flow=None, scale=1):
            x = F.interpolate(x, scale_factor=1.0 / scale, mode='bilinear', align_corners=False) if scale != 1 else x
            if flow is not None:
                flow = F.interpolate(flow, scale_factor=1.0 / scale, mode='bilinear', align_corners=False) / scale if scale != 1 else flow
                x = torch.cat((x, flow), 1)
            feat = self.conv0(x)
            feat = self.convblock(feat)
            tmp = self.lastconv(feat)
            up_factor = float(scale) if self.use_ps else float(scale * 2)
            if up_factor != 1.0:
                tmp = F.interpolate(tmp, scale_factor=up_factor, mode='bilinear', align_corners=False)
            flow_out = tmp[:, :4] * up_factor
            mask_out = tmp[:, 4:5]
            feat_out = tmp[:, 5:] if int(tmp.shape[1]) > 5 else None
            return (flow_out, mask_out, feat_out)

    class _RifeIFNet(nn.Module):
        def __init__(self):
            nn.Module.__init__(self)
            self.encode = None
            self.head = None
            if has_cnn_encode:
                em = int(sd['encode.cnn0.weight'].shape[0])
                eo = int(sd['encode.cnn3.weight'].shape[1])
                self.encode = _RifeCnnHead(c_mid=em, c_out=eo)
            elif has_seq_encode:
                em = int(sd['encode.0.weight'].shape[0])
                eo = int(sd['encode.1.weight'].shape[1])
                self.encode = nn.Sequential(nn.Conv2d(3, em, 3, 2, 1), nn.ConvTranspose2d(em, eo, 4, 2, 1))
            elif has_cnn_head:
                hm = int(sd['head.cnn0.weight'].shape[0])
                ho = int(sd['head.cnn3.weight'].shape[1])
                self.head = _RifeCnnHead(c_mid=hm, c_out=ho)
            has_any_enc = (self.encode is not None) or (self.head is not None)
            def_b0 = 15 if has_any_enc else 7
            def_bn = 20 if has_any_enc else 12
            b0_in = int(sd.get('block0.conv0.0.0.weight', torch.empty(1, def_b0, 3, 3)).shape[1])
            b1_in = int(sd.get('block1.conv0.0.0.weight', torch.empty(1, def_bn, 3, 3)).shape[1])
            b2_in = int(sd.get('block2.conv0.0.0.weight', torch.empty(1, def_bn, 3, 3)).shape[1])
            b3_in = int(sd.get('block3.conv0.0.0.weight', torch.empty(1, def_bn, 3, 3)).shape[1])
            c0 = int(sd.get('block0.conv0.1.0.weight', torch.empty(192, 1, 3, 3)).shape[0])
            c1 = int(sd.get('block1.conv0.1.0.weight', torch.empty(128, 1, 3, 3)).shape[0])
            c2 = int(sd.get('block2.conv0.1.0.weight', torch.empty(96, 1, 3, 3)).shape[0])
            c3 = int(sd.get('block3.conv0.1.0.weight', torch.empty(64, 1, 3, 3)).shape[0])
            self.block0 = _IFBlock('block0', b0_in, c=c0)
            self.block1 = _IFBlock('block1', b1_in, c=c1)
            self.block2 = _IFBlock('block2', b2_in, c=c2)
            self.block3 = _IFBlock('block3', b3_in, c=c3)

        def _warp(self, img, flow):
            (b_n, _, h_n, w_n) = flow.shape
            gy = torch.linspace(-1.0, 1.0, steps=h_n, device=flow.device, dtype=flow.dtype).view(1, h_n, 1).expand(b_n, h_n, w_n)
            gx = torch.linspace(-1.0, 1.0, steps=w_n, device=flow.device, dtype=flow.dtype).view(1, 1, w_n).expand(b_n, h_n, w_n)
            grid = torch.stack([gx + flow[:, 0] * (2.0 / max(1.0, float(w_n - 1))), gy + flow[:, 1] * (2.0 / max(1.0, float(h_n - 1)))], dim=-1)
            return F.grid_sample(img, grid, mode='bilinear', padding_mode='border', align_corners=True)

        def forward(self, img0, img1, timestep=0.5, scale_list=(8, 4, 2, 1)):
            eff_scales = tuple(scale_list) if (isinstance(scale_list, (list, tuple)) and len(scale_list) == 4) else (8, 4, 2, 1)
            ts = (img0[:, :1].clone() * 0.0 + 1.0) * float(timestep)
            enc_fn = self.encode if self.encode is not None else self.head
            if enc_fn is not None:
                f0 = enc_fn(img0[:, :3])
                f1 = enc_fn(img1[:, :3])
            else:
                (f0, f1) = (None, None)
            (warped0, warped1) = (img0, img1)
            (wf0, wf1) = (f0, f1)
            (flow, mask, feat) = (None, None, None)
            blocks = (self.block0, self.block1, self.block2, self.block3)
            for i in range(4):
                blk = blocks[i]
                if flow is None:
                    in_t = torch.cat((img0[:, :3], img1[:, :3], f0, f1, ts), 1) if enc_fn is not None else torch.cat((img0[:, :3], img1[:, :3], ts), 1)
                    if int(in_t.shape[1]) > blk.in_planes:
                        in_t = in_t[:, :blk.in_planes]
                    (flow, mask, feat) = blk(in_t, None, scale=eff_scales[i])
                else:
                    expected_x_ch = blk.in_planes - 4
                    base_parts = [warped0[:, :3], warped1[:, :3]]
                    if enc_fn is not None and wf0 is not None and wf1 is not None:
                        base_parts.extend([wf0, wf1])
                    base_parts.extend([ts, mask])
                    in_t = torch.cat(base_parts, 1)
                    if feat is not None and (int(in_t.shape[1]) + int(feat.shape[1])) == expected_x_ch:
                        in_t = torch.cat((in_t, feat), 1)
                    elif feat is not None and int(in_t.shape[1]) < expected_x_ch:
                        need_ch = expected_x_ch - int(in_t.shape[1])
                        if int(feat.shape[1]) >= need_ch:
                            in_t = torch.cat((in_t, feat[:, :need_ch]), 1)
                    elif int(in_t.shape[1]) > expected_x_ch and expected_x_ch > 0:
                        in_t = in_t[:, :expected_x_ch]
                    (fd, md, feat) = blk(in_t, flow, scale=eff_scales[i])
                    flow = flow + fd
                    mask = mask + md
                warped0 = self._warp(img0, flow[:, :2])
                warped1 = self._warp(img1, flow[:, 2:4])
                if enc_fn is not None and f0 is not None and f1 is not None:
                    wf0 = self._warp(f0, flow[:, :2])
                    wf1 = self._warp(f1, flow[:, 2:4])
            m_sig = torch.sigmoid(mask)
            photometric_err = (warped0[:, :3] - warped1[:, :3]).abs().mean(dim=1, keepdim=True)
            occ_gate = torch.clamp((photometric_err - 0.045) * 6.0, 0.0, 1.0)
            sharp_m = torch.clamp(0.5 + (m_sig - 0.5) * (1.0 + 1.5 * occ_gate), 0.0, 1.0)
            return warped0[:, :3] * sharp_m + warped1[:, :3] * (1.0 - sharp_m)

    active_prefixes = ['block0.', 'block1.', 'block2.', 'block3.']
    if has_seq_encode or has_cnn_encode:
        active_prefixes.insert(0, 'encode.')
    elif has_cnn_head:
        active_prefixes.insert(0, 'head.')
    infer_sd = {k: v for (k, v) in sd.items() if k.startswith(tuple(active_prefixes))}
    net = _RifeIFNet()
    net.load_state_dict(infer_sd, strict=True)
    net.eval()
    _VAULT_KEYPOINT_CACHE[cache_key] = net
    return net.to(device=dev, dtype=torch.float32).eval()

def _compute_rife_pair_intermediates_cpu(
    cpu_f0: torch.Tensor,
    cpu_f1: torch.Tensor,
    pair_start_idx: int,
    mult: int,
    strength: float,
    cut_pairs: set,
    dev: torch.device,
    rife_net,
    raft_net,
    fh: int,
    fw: int,
    flow_scale: float,
    base_grid: torch.Tensor,
) -> list:
    import torch.nn.functional as F
    (_, h, w, _) = cpu_f0.shape
    f0 = cpu_f0[:, :, :, :3].to(device=dev, dtype=torch.float32).permute(0, 3, 1, 2).contiguous()
    f1 = cpu_f1[:, :, :, :3].to(device=dev, dtype=torch.float32).permute(0, 3, 1, 2).contiguous()
    b_cur = int(f0.shape[0])
    explicit_keep = torch.tensor(
        [0.0 if (pair_start_idx + bi) in cut_pairs else 1.0 for bi in range(b_cur)],
        device=dev,
        dtype=torch.float32,
    ).view(b_cur, 1, 1, 1)
    eff_strength = max(0.0, min(1.0, float(strength)))
    eff_cut_thr = 0.28 + 0.07 * eff_strength
    pair_jump = (f0[:, :3] - f1[:, :3]).abs().mean(dim=(1, 2, 3), keepdim=True)
    scene_cut_gate = (pair_jump < eff_cut_thr).float() * explicit_keep
    mids_cpu = []
    if rife_net is not None:
        pad_h = max(0, fh - h)
        pad_w = max(0, fw - w)
        use_pad_only = (flow_scale >= 0.999 and fh >= h and fw >= w)
        p0 = (F.pad(f0, (0, pad_w, 0, pad_h), mode='reflect') if (pad_h > 0 or pad_w > 0) else f0) if use_pad_only else F.interpolate(f0, size=(fh, fw), mode='bilinear', align_corners=False)
        p1 = (F.pad(f1, (0, pad_w, 0, pad_h), mode='reflect') if (pad_h > 0 or pad_w > 0) else f1) if use_pad_only else F.interpolate(f1, size=(fh, fw), mode='bilinear', align_corners=False)
        for m_step in range(1, mult):
            alpha = float(m_step) / float(mult)
            cut_hold_f = f0 if alpha < 0.5 else (f1 if alpha > 0.5 else f0)
            if float(scene_cut_gate.max().item()) <= 0.0:
                pred = cut_hold_f
            else:
                pred_low = rife_net(p0, p1, timestep=alpha)
                pred_raw = pred_low[:, :, :h, :w] if use_pad_only else F.interpolate(pred_low, size=(h, w), mode='bilinear', align_corners=False)
                pred = torch.lerp(cut_hold_f, pred_raw, scene_cut_gate)
            mids_cpu.append(torch.clamp(pred.permute(0, 2, 3, 1).contiguous().detach().cpu(), 0.0, 1.0))
    elif raft_net is not None:
        in0 = F.interpolate(f0 * 2.0 - 1.0, size=(fh, fw), mode='bilinear', align_corners=False) if (fh != h or fw != w) else (f0 * 2.0 - 1.0)
        in1 = F.interpolate(f1 * 2.0 - 1.0, size=(fh, fw), mode='bilinear', align_corners=False) if (fh != h or fw != w) else (f1 * 2.0 - 1.0)
        flow_01_low = raft_net(in0, in1, num_flow_updates=6)[-1]
        flow_10_low = raft_net(in1, in0, num_flow_updates=6)[-1]
        flow_01 = F.interpolate(flow_01_low, size=(h, w), mode='bilinear', align_corners=False)
        flow_10 = F.interpolate(flow_10_low, size=(h, w), mode='bilinear', align_corners=False)
        norm_x = 2.0 / max(1.0, float(fw - 1))
        norm_y = 2.0 / max(1.0, float(fh - 1))
        f01_norm = torch.stack([flow_01[:, 0] * norm_x, flow_01[:, 1] * norm_y], dim=-1)
        f10_norm = torch.stack([flow_10[:, 0] * norm_x, flow_10[:, 1] * norm_y], dim=-1)
        fb_err = (f01_norm + f10_norm).norm(dim=-1, keepdim=True).permute(0, 3, 1, 2)
        occ_gate = torch.exp(-fb_err * 16.0)
        grid_b = base_grid.expand(b_cur, h, w, 2)
        for m_step in range(1, mult):
            alpha = float(m_step) / float(mult)
            cut_hold_f = f0 if alpha < 0.5 else (f1 if alpha > 0.5 else f0)
            if float(scene_cut_gate.max().item()) <= 0.0:
                mid = cut_hold_f.permute(0, 2, 3, 1).contiguous().detach().cpu()
            else:
                w0 = F.grid_sample(f0, grid_b + alpha * f10_norm, mode='bilinear', padding_mode='border', align_corners=True)
                w1 = F.grid_sample(f1, grid_b + (1.0 - alpha) * f01_norm, mode='bilinear', padding_mode='border', align_corners=True)
                photo_err = (w0 - w1).abs().mean(dim=1, keepdim=True)
                conf = torch.clamp(occ_gate * torch.exp(-photo_err * 8.0), 0.0, 1.0)
                blend_mid = (1.0 - alpha) * w0 + alpha * w1
                sym_occ_fallback = (1.0 - alpha) * f0 + alpha * f1
                warped_or_sym = torch.lerp(sym_occ_fallback, blend_mid, conf)
                mid = torch.lerp(cut_hold_f, warped_or_sym, scene_cut_gate).permute(0, 2, 3, 1).contiguous().detach().cpu()
            mids_cpu.append(torch.clamp(mid, 0.0, 1.0))
    else:
        for m_step in range(1, mult):
            alpha = float(m_step) / float(mult)
            cut_hold_f = f0 if alpha < 0.5 else (f1 if alpha > 0.5 else f0)
            lin_f = (1.0 - alpha) * f0 + alpha * f1
            mid = torch.lerp(cut_hold_f, lin_f, scene_cut_gate).permute(0, 2, 3, 1).contiguous().detach().cpu()
            mids_cpu.append(torch.clamp(mid, 0.0, 1.0))
    return mids_cpu


def _execute_optical_flow_rife_interpolation(frames_bhwc, rife_model: str='rife49.pth', rife_multiplier: str='2x', rife_strength: float=1.0, hard_cut_pair_indices: set=None, tier_profile: dict=None, auto_download: bool=True) -> tuple:
    if not _vault_is_frame_container(frames_bhwc):
        return (frames_bhwc, 1)
    mult_str = str(rife_multiplier or '2x').lower()
    mult = 4 if '4' in mult_str else 3 if '3' in mult_str else 2
    strength = max(0.0, min(1.0, float(rife_strength)))
    (total_f, h, w, _c) = _vault_frame_shape(frames_bhwc)
    if total_f < 2 or strength <= 0.001:
        return (frames_bhwc, 1)
    cut_pairs = set(int(x) for x in (hard_cut_pair_indices or set()))
    dev = comfy.model_management.get_torch_device() if torch.cuda.is_available() else torch.device('cpu')
    rife_net = None
    rife_ckpt = _resolve_rife_checkpoint_path(rife_model, auto_download=auto_download)
    if rife_ckpt is not None:
        try:
            rife_net = _build_and_load_rife_ifnet(rife_ckpt, dev)
        except Exception as rife_load_err:
            print(f'[EZ-VAULT-RIFE] ⚠️ RIFE IFNet load failed for {rife_ckpt.name} ({rife_load_err}); falling back to bidirectional RAFT optical flow.')
            rife_net = None
    raft_net = None if rife_net is not None else _get_cached_vault_raft_model(dev)
    max_flow_side = 1536 if rife_net is not None else 640
    flow_scale = min(1.0, float(max_flow_side) / float(max(h, w, 1)))
    pad_div = 64 if rife_net is not None else 8
    fh = max(pad_div, int(round(h * flow_scale / pad_div)) * pad_div) if flow_scale < 0.999 else ((h + pad_div - 1) // pad_div) * pad_div
    fw = max(pad_div, int(round(w * flow_scale / pad_div)) * pad_div) if flow_scale < 0.999 else ((w + pad_div - 1) // pad_div) * pad_div
    base_y = torch.linspace(-1.0, 1.0, steps=h, device=dev, dtype=torch.float32).view(1, h, 1).expand(1, h, w)
    base_x = torch.linspace(-1.0, 1.0, steps=w, device=dev, dtype=torch.float32).view(1, 1, w).expand(1, h, w)
    base_grid = torch.stack([base_x, base_y], dim=-1)
    batch_sz = 4 if (rife_net is not None or raft_net is not None) else 16
    if max(h, w) > 1600 and (rife_net is not None or raft_net is not None):
        batch_sz = min(batch_sz, 2)
    elif max(h, w) > 1280 and (rife_net is not None or raft_net is not None):
        batch_sz = min(batch_sz, 3)
    try:
        from .engine_ez_01_cinematrix_canvas_ingest import _THERMAL_SENTINEL_CACHE
        act_r_mode = str((tier_profile or {}).get('thermal_protection_mode') or _THERMAL_SENTINEL_CACHE.get('active_mode') or 'auto_devops_shield')
        if act_r_mode == 'cool_quiet_safe' and (rife_net is not None or raft_net is not None):
            batch_sz = min(batch_sz, 2)
        elif act_r_mode == 'balanced_studio' and (rife_net is not None or raft_net is not None):
            batch_sz = min(batch_sz, 3)
    except Exception as _ez_diag_err:
        _ez_diag_warn('_execute_optical_flow_rife_interpolation:4240', _ez_diag_err)
    out_total = (total_f - 1) * mult + 1
    out_store = _EZVaultFrameStore(out_total, h, w, 3)
    idx = 0
    tot_rife_batches = max(1, (total_f - 1 + batch_sz - 1) // batch_sz)
    try:
        while idx < total_f - 1:
            if hasattr(comfy.model_management, 'throw_exception_if_processing_interrupted'):
                comfy.model_management.throw_exception_if_processing_interrupted()
            batch_num = idx // max(1, batch_sz)
            if batch_num == 0 or batch_num % 12 == 0:
                try:
                    from .engine_ez_01_cinematrix_canvas_ingest import enforce_cinematrix_thermal_shield
                    sh_rife = enforce_cinematrix_thermal_shield(
                        f'Vault-RIFE-{rife_model}',
                        tier_profile=tier_profile,
                        step_idx=batch_num,
                        total_steps=tot_rife_batches,
                        force_inter_stage_pause=(idx == 0),
                    )
                    rt_ov = sh_rife.get('runtime_overrides') if isinstance(sh_rife, dict) and isinstance(sh_rife.get('runtime_overrides'), dict) else {}
                    if bool(rt_ov.get('is_warm', False)) and rt_ov.get('rife_batch_sz'):
                        batch_sz = max(1, min(batch_sz, int(rt_ov['rife_batch_sz'])))
                except Exception as _ez_diag_err:
                    _ez_diag_warn('_execute_optical_flow_rife_interpolation:4264', _ez_diag_err)
            end_i = min(total_f - 1, idx + batch_sz)
            try:
                with torch.inference_mode():
                    cpu_f0 = _vault_read_frames_float(frames_bhwc, idx, end_i)
                    cpu_f1 = _vault_read_frames_float(frames_bhwc, idx + 1, end_i + 1)
                    b_cur = int(cpu_f0.shape[0])
                    mids_cpu = _compute_rife_pair_intermediates_cpu(
                        cpu_f0,
                        cpu_f1,
                        pair_start_idx=idx,
                        mult=mult,
                        strength=strength,
                        cut_pairs=cut_pairs,
                        dev=dev,
                        rife_net=rife_net,
                        raft_net=raft_net,
                        fh=fh,
                        fw=fw,
                        flow_scale=flow_scale,
                        base_grid=base_grid,
                    )
                    sub_frames = [cpu_f0[:, :, :, :3]] + mids_cpu
                    stacked = torch.stack(sub_frames, dim=1).reshape(b_cur * mult, h, w, 3)
                    out_store.write_float(idx * mult, stacked)
                idx = end_i
            except (torch.OutOfMemoryError, RuntimeError) as oom_exc:
                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
                if batch_sz > 1:
                    batch_sz = max(1, batch_sz // 2)
                    continue
                if rife_net is not None or raft_net is not None:
                    rife_net = None
                    raft_net = None
                    continue
                out_store.close()
                raise oom_exc
        last_f = _vault_read_frames_float(frames_bhwc, total_f - 1, total_f)
        out_store.write_float((total_f - 1) * mult, last_f)
    except Exception:
        out_store.close()
        raise
    finally:
        if rife_net is not None:
            rife_net.to('cpu')
        if raft_net is not None:
            raft_net.to('cpu')
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    if isinstance(frames_bhwc, torch.Tensor) and out_store._tensor is not None:
        res_t = out_store.to_output_tensor(max_return_bytes=1_200_000_000)
        out_store.close()
        return (res_t, mult)
    return (out_store, mult)


def _prepare_vault_mux_audio_wav(
    sampled_video_latent: dict,
    audio_vae,
    audio_latent,
    audio_win_latents: list,
    overlap_t: int,
    temp_wav: Path,
    vid_dur_sec: float,
    native_fps: float,
    audio_codec: str,
    outro_fade_sec: float = 0.0,
    cinema_audio_profile: str = 'Auto (Follow Prompt & Scene)',
    cinema_room_mix: float = 0.55,
    vault_metadata: dict = None,
) -> bool:
    is_muted = str(audio_codec).lower() == 'mute'
    if is_muted:
        return False
    seg_f_counts_hint = [int(pf or 243) for (_, pf) in audio_win_latents] if isinstance(audio_win_latents, list) and len(audio_win_latents) >= 2 else None
    scene_segments_08 = _extract_timeline_audio_scene_segments(
        sampled_video_latent=sampled_video_latent,
        vault_metadata=vault_metadata,
        segment_frame_counts=seg_f_counts_hint,
        native_fps=native_fps,
    )
    prompt_hint_08 = ' '.join(seg.get('prompt', '') for seg in scene_segments_08).strip()
    is_raw_profile_08 = str(cinema_audio_profile or '').strip().lower().startswith('off') or ('raw h3' in str(cinema_audio_profile or '').strip().lower())
    suno_cfg = sampled_video_latent.get('suno_music_studio') if isinstance(sampled_video_latent, dict) and isinstance(sampled_video_latent.get('suno_music_studio'), dict) else {}
    suno_direct = sampled_video_latent.get('suno_direct_audio') if isinstance(sampled_video_latent, dict) and isinstance(sampled_video_latent.get('suno_direct_audio'), dict) else None
    if (not isinstance(suno_direct, dict) or not isinstance(suno_direct.get('waveform'), torch.Tensor)) and isinstance(suno_cfg.get('waveform_32k'), torch.Tensor):
        suno_direct = {'waveform': suno_cfg['waveform_32k'], 'sample_rate': 32000}
    suno_src_str = str(suno_cfg.get('source_audio_path') or suno_cfg.get('master_wav_path') or '') if suno_cfg.get('active') else ''
    suno_wav = Path(suno_src_str) if suno_src_str else None
    suno_master_wav = Path(str(suno_cfg.get('master_wav_path', ''))) if suno_cfg.get('active') and suno_cfg.get('master_wav_path') else None
    suno_start_off_cfg = max(0.0, float(suno_cfg.get('start_offset_sec', 0.0) or 0.0)) if isinstance(suno_cfg, dict) else 0.0
    # Prefer EZ [12]'s pre-sliced, phase-locked master_wav whenever start_offset_sec > 0.05 (or source is missing),
    # so short ambient loops NEVER fall back to 0:00 when offset exceeds source file duration!
    if (
        suno_master_wav is not None
        and suno_master_wav.exists()
        and suno_master_wav.stat().st_size > 1024
        and (suno_start_off_cfg > 0.05 or bool(suno_cfg.get('wrapped_loop_handled', False)) or suno_wav is None or not suno_wav.exists())
    ):
        suno_wav = suno_master_wav
    elif (suno_wav is None or not suno_wav.exists()) and suno_master_wav is not None and suno_master_wav.exists():
        suno_wav = suno_master_wav
    if isinstance(suno_direct, dict) and str(suno_direct.get('ez_audio_origin', '') or '').strip().lower() in ('ez17_silent_passthrough', 'ez12_bgm_bypassed'):
        suno_direct = None
    has_wav = False
    tgt_48k_samples = max(256, int(round(max(0.25, float(vid_dur_sec)) * 48000.0)))
    raw_aud_mode_08 = str(sampled_video_latent.get('audio_soundtrack_mode', '') if isinstance(sampled_video_latent, dict) else '').strip().lower()
    suno_is_inst_08 = bool(
        suno_cfg.get('instrumental_only', False)
        or str(suno_cfg.get('audio_modality', '') or '').strip().upper() == 'INSTRUMENTAL_MUSIC'
        or (suno_cfg.get('active', False) and not bool(suno_cfg.get('wants_lipsync', True)))
    )
    prompt_has_dlg_08 = bool(
        re.search(
            r'(?is)<d>[^<]{2,}</d>|["“”«»][^"“”«»\n]{2,}["“”«»]|\b(?:speaks?|says?|whispers?|murmurs?|asks?|replies?|dialogue|pratar|säger|viskar|dialog)\b',
            str(prompt_hint_08 or ''),
        )
    )
    # Voice-Preservation Guard: if EZ [12] is playing instrumental/non-lipsync BGM AND H3 generated audio latents
    # for a dialogue scene (or not strictly instrumental_bgm), ALWAYS mix H3 voice/SFX over BGM instead of discarding H3 audio!
    bgm_underlay_active = bool(
        (isinstance(sampled_video_latent, dict) and sampled_video_latent.get('bgm_underlay_mix_mode', False))
        or suno_cfg.get('bgm_underlay_mix_mode', False)
        or raw_aud_mode_08.startswith('sfx_speech_and_bgm_underlay')
        or (
            suno_is_inst_08
            and (audio_vae is not None and (audio_latent is not None or bool(audio_win_latents)))
            and (not raw_aud_mode_08.startswith('instrumental_bgm'))
            and (prompt_has_dlg_08 or raw_aud_mode_08.startswith(('sfx_and_speech', 'auto', '')))
        )
    )
    revoice_active_08 = bool(
        (isinstance(sampled_video_latent, dict) and sampled_video_latent.get('revoice_timbre_swap_active', False))
        or suno_cfg.get('revoice_timbre_swap_active', False)
    )

    def _extract_looped_external_bgm_48k():
        bgm_tmp = temp_wav.parent / f'{temp_wav.stem}_bgm_raw.wav'
        bgm_arr = None
        try:
            if suno_wav is not None and suno_wav.exists() and suno_wav.stat().st_size > 256:
                ffmpeg_bin_b = _resolve_ffmpeg_binary()
                start_off_b = suno_start_off_cfg if suno_wav != suno_master_wav else 0.0
                used_phase_wrap = False
                if start_off_b > 0.05:
                    # If slicing raw source past EOF, compute phase-locked modulo wrap instead of resetting to 0:00!
                    full_tmp = temp_wav.parent / f'{temp_wav.stem}_bgm_full_wrap.wav'
                    try:
                        if ffmpeg_bin_b:
                            subprocess.run(
                                [ffmpeg_bin_b, '-y', '-i', str(suno_wav), '-vn', '-ac', '2', '-ar', '48000', '-c:a', 'pcm_s16le', str(full_tmp)],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
                            )
                        full_arr = _read_wav_stereo_f32(full_tmp, target_sr=48000) if (full_tmp.exists() and full_tmp.stat().st_size > 256) else None
                        if full_arr is not None and int(full_arr.shape[0]) >= 256:
                            src_dur_b = float(full_arr.shape[0]) / 48000.0
                            if start_off_b >= (src_dur_b - 0.15) or (start_off_b + float(vid_dur_sec)) > (src_dur_b + 0.05):
                                xfade_b = min(0.75, max(0.05, src_dur_b * 0.18))
                                period_b = max(0.5, src_dur_b - xfade_b)
                                phase_b = start_off_b % period_b
                                st_samp = int(round(phase_b * 48000.0))
                                need_samp = st_samp + tgt_48k_samples
                                bed_b = _loop_audio_array_with_crossfade(full_arr, need_samp, 48000, crossfade_sec=xfade_b)
                                bgm_arr = bed_b[st_samp:st_samp + tgt_48k_samples]
                                used_phase_wrap = True
                    finally:
                        if full_tmp.exists():
                            try:
                                full_tmp.unlink()
                            except Exception:
                                pass
                if bgm_arr is None:
                    off_attempts = [start_off_b, 0.0] if start_off_b > 0.05 else [0.0]
                    for try_off in off_attempts:
                        if bgm_tmp.exists():
                            try:
                                bgm_tmp.unlink()
                            except Exception:
                                pass
                        if ffmpeg_bin_b:
                            try:
                                raw_cmd = [
                                    ffmpeg_bin_b, '-y', '-ss', f'{max(0.0, try_off):.3f}', '-i', str(suno_wav),
                                    '-t', f'{max(0.5, float(vid_dur_sec)):.3f}', '-vn',
                                    '-af', 'aresample=async=1:first_pts=0', '-ac', '2', '-ar', '48000', '-c:a', 'pcm_s16le', str(bgm_tmp),
                                ]
                                subprocess.run(raw_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
                            except Exception as _ez_diag_err:
                                _ez_diag_warn('_extract_looped_external_bgm_48k:4393', _ez_diag_err)
                        if not (bgm_tmp.exists() and bgm_tmp.stat().st_size > 256):
                            _prepare_external_audio_wav_pyav(suno_wav, bgm_tmp, try_off, vid_dur_sec, fade_out_sec=0.0, target_sr=48000, loop_to_fill=False)
                        if bgm_tmp.exists() and bgm_tmp.stat().st_size > 256:
                            cand_arr = _read_wav_stereo_f32(bgm_tmp, target_sr=48000)
                            if cand_arr is not None and int(cand_arr.shape[0]) >= 64:
                                bgm_arr = cand_arr
                                break
                if bgm_arr is None and suno_master_wav is not None and suno_master_wav.exists() and (suno_master_wav != suno_wav):
                    if bgm_tmp.exists():
                        try:
                            bgm_tmp.unlink()
                        except Exception:
                            pass
                    _prepare_external_audio_wav_pyav(suno_master_wav, bgm_tmp, 0.0, vid_dur_sec, fade_out_sec=0.0, target_sr=48000, loop_to_fill=False)
                    if bgm_tmp.exists() and bgm_tmp.stat().st_size > 256:
                        cand_arr = _read_wav_stereo_f32(bgm_tmp, target_sr=48000)
                        if cand_arr is not None and int(cand_arr.shape[0]) >= 64:
                            bgm_arr = cand_arr
            if bgm_arr is None and isinstance(suno_direct, dict) and isinstance(suno_direct.get('waveform'), torch.Tensor):
                w_d = _normalize_single_audio_tensor_to_np(suno_direct['waveform'])
                sr_d_in = int(suno_direct.get('sample_rate', 32000) or 32000)
                if w_d is not None and w_d.size > 0:
                    bgm_arr = _resample_audio_fft_stereo(w_d, sr_d_in, 48000)
        finally:
            if bgm_tmp.exists():
                try:
                    bgm_tmp.unlink()
                except Exception:
                    pass
        if bgm_arr is None or int(bgm_arr.shape[0]) < 64:
            return None
        return _loop_audio_array_with_crossfade(bgm_arr, tgt_48k_samples, 48000, crossfade_sec=0.75)

    raw_bgm_db = suno_cfg.get('bgm_underlay_volume_db', None)
    if raw_bgm_db is None and isinstance(suno_direct, dict):
        raw_bgm_db = suno_direct.get('bgm_underlay_volume_db', None)
    if raw_bgm_db is None and isinstance(sampled_video_latent, dict):
        raw_bgm_db = sampled_video_latent.get('bgm_underlay_volume_db', None)
    try:
        bgm_db = float(-14.0 if raw_bgm_db is None or str(raw_bgm_db).strip() == '' else raw_bgm_db)
    except Exception:
        bgm_db = -14.0
    bgm_db = max(-42.0, min(-3.0, bgm_db))
    bgm_gain = float(10.0 ** (bgm_db / 20.0))

    if bgm_underlay_active and audio_vae is not None and (audio_latent is not None or audio_win_latents):
        raw_vault_aud_bg = str(sampled_video_latent.get('audio_soundtrack_mode', '') if isinstance(sampled_video_latent, dict) else '').strip()
        vault_aud_mode_bg = 'sfx_and_speech' if (not raw_vault_aud_bg or raw_vault_aud_bg.lower().startswith(('sfx_speech_and_bgm_underlay', 'sfx_and_speech'))) else raw_vault_aud_bg
        ez_ov_frames_bg = int(sampled_video_latent.get('ez_overlap_frames', 0) or 0) if isinstance(sampled_video_latent, dict) else 0
        ez_seg_overlaps_bg = sampled_video_latent.get('ez_segment_overlaps') if isinstance(sampled_video_latent, dict) and isinstance(sampled_video_latent.get('ez_segment_overlaps'), list) else None
        ez_win_voc_bg = sampled_video_latent.get('window_vocal_flags') if isinstance(sampled_video_latent, dict) and isinstance(sampled_video_latent.get('window_vocal_flags'), list) else None
        has_h3_vox = _decode_audio_latent_to_wav(
            audio_vae,
            audio_latent,
            temp_wav,
            audio_win_latents=audio_win_latents,
            overlap_t=overlap_t,
            overlap_frames=ez_ov_frames_bg,
            segment_overlaps=ez_seg_overlaps_bg,
            window_vocal_flags=ez_win_voc_bg,
            audio_soundtrack_mode=vault_aud_mode_bg,
            target_duration_sec=vid_dur_sec,
            native_fps=float(native_fps),
            cinema_audio_profile=cinema_audio_profile,
            cinema_room_mix=cinema_room_mix,
            prompt_text=prompt_hint_08,
            scene_segments=scene_segments_08,
            pre_reverb_strip_music=True,
            pre_reverb_bgm_underlay=True,
            pre_reverb_strip_strength=0.94,
        )
        if has_h3_vox:
            bgm_48 = _extract_looped_external_bgm_48k()
            h3_48 = _read_wav_stereo_f32(temp_wav, target_sr=48000)
            if bgm_48 is not None and h3_48 is not None and int(h3_48.shape[0]) >= 64:
                suno_dir_pre_att = isinstance(suno_direct, dict) and str(suno_direct.get('ez_audio_origin', '')).lower() == 'ez17_bgm_underlay' and not (suno_wav is not None and suno_wav.exists() and suno_wav.stat().st_size > 1024)
                eff_bgm_gain = 1.0 if suno_dir_pre_att else bgm_gain
                duck_db_eff = 0.0 if is_raw_profile_08 else (2.4 + 2.2 * max(0.0, min(1.0, float(cinema_room_mix))))
                mixed_48 = mix_dialogue_and_bgm_with_midband_ducking(
                    dialogue_48k=h3_48,
                    bgm_48k=bgm_48,
                    bgm_linear_gain=eff_bgm_gain,
                    sr=48000,
                    enable_midband_ducking=(not is_raw_profile_08),
                    max_duck_db=duck_db_eff,
                )
                has_wav = _write_wav_stereo_f32(temp_wav, mixed_48, sr=48000)
                if has_wav:
                    print(f'[EZ-VAULT] 🎼 Mixade 48kHz bakgrundsmusik under H3-röst/SFX ({bgm_db:.1f} dB, mid-band dialog-ducking {duck_db_eff:.1f} dB, {vid_dur_sec:.2f}s).')
            else:
                if bgm_48 is None:
                    print(
                        f'[EZ-VAULT] ⚠️ VARNING: bgm_underlay_active=True men ingen extern Suno/BGM-ljudfil kunde avkodas '
                        f'(suno_wav={suno_wav}, exists={bool(suno_wav and suno_wav.exists())}, has_direct={isinstance(suno_direct, dict)}) — '
                        f'kontrollera sökvägen i EZ [12] / Sequencern! Faller tillbaka på rent H3-ljud.'
                    )
                has_wav = _wav_has_audible_signal(temp_wav)
    if (not has_wav) and revoice_active_08 and audio_vae is not None and (audio_latent is not None or audio_win_latents):
        vault_aud_mode_rv = str(sampled_video_latent.get('audio_soundtrack_mode', '') if isinstance(sampled_video_latent, dict) else '').strip() or 'sfx_and_speech'
        ez_ov_frames_rv = int(sampled_video_latent.get('ez_overlap_frames', 0) or 0) if isinstance(sampled_video_latent, dict) else 0
        ez_seg_overlaps_rv = sampled_video_latent.get('ez_segment_overlaps') if isinstance(sampled_video_latent, dict) and isinstance(sampled_video_latent.get('ez_segment_overlaps'), list) else None
        ez_win_voc_rv = sampled_video_latent.get('window_vocal_flags') if isinstance(sampled_video_latent, dict) and isinstance(sampled_video_latent.get('window_vocal_flags'), list) else None
        will_mix_rv_bgm = bool(
            (not bool(suno_cfg.get('suno_bgm_bypassed', False)))
            and str(suno_cfg.get('audio_modality', '')).upper() != 'SPOKEN_WORD'
            and (suno_wav is not None or suno_direct is not None)
        )
        has_wav = _decode_audio_latent_to_wav(
            audio_vae,
            audio_latent,
            temp_wav,
            audio_win_latents=audio_win_latents,
            overlap_t=overlap_t,
            overlap_frames=ez_ov_frames_rv,
            segment_overlaps=ez_seg_overlaps_rv,
            window_vocal_flags=ez_win_voc_rv,
            audio_soundtrack_mode=vault_aud_mode_rv,
            target_duration_sec=vid_dur_sec,
            native_fps=float(native_fps),
            cinema_audio_profile=cinema_audio_profile,
            cinema_room_mix=cinema_room_mix,
            prompt_text=prompt_hint_08,
            scene_segments=scene_segments_08,
            pre_reverb_strip_music=will_mix_rv_bgm,
            pre_reverb_bgm_underlay=will_mix_rv_bgm,
            pre_reverb_strip_strength=0.94,
        )
        if has_wav:
            print(f"[EZ-VAULT] 🎙️ Avkodade Sound Pack / Audio-LoRA Re-Voiced H3 Joint AV-röstspår ({suno_cfg.get('sound_pack_name', 'Audio-LoRA')}, {vid_dur_sec:.2f}s) med 40Hz läppsynklåsning!")
            if will_mix_rv_bgm:
                bgm_48_rv = _extract_looped_external_bgm_48k()
                h3_48_rv = _read_wav_stereo_f32(temp_wav, target_sr=48000)
                if bgm_48_rv is not None and h3_48_rv is not None and int(h3_48_rv.shape[0]) >= 64:
                    duck_db_rv = 0.0 if is_raw_profile_08 else (2.4 + 2.2 * max(0.0, min(1.0, float(cinema_room_mix))))
                    mixed_rv = mix_dialogue_and_bgm_with_midband_ducking(
                        dialogue_48k=h3_48_rv,
                        bgm_48k=bgm_48_rv,
                        bgm_linear_gain=bgm_gain,
                        sr=48000,
                        enable_midband_ducking=(not is_raw_profile_08),
                        max_duck_db=duck_db_rv,
                    )
                    if _write_wav_stereo_f32(temp_wav, mixed_rv, sr=48000):
                        print(f'[EZ-VAULT] 🎼 Mixade aktiv Suno-bakgrundsmusik under Re-Voiced röstspår ({bgm_db:.1f} dB, ducking {duck_db_rv:.1f} dB).')
    if (not has_wav) and suno_wav is not None and suno_wav.exists() and suno_wav.stat().st_size > 1024:
        bgm_full_48 = _extract_looped_external_bgm_48k()
        if bgm_full_48 is not None:
            if bgm_underlay_active:
                bgm_full_48 = bgm_full_48 * bgm_gain
            eff_fade_s = float(outro_fade_sec) if float(outro_fade_sec) > 0.05 else 0.015
            fade_n = min(int(round(eff_fade_s * 48000.0)), int(bgm_full_48.shape[0]) // 2)
            if fade_n >= 64:
                f_c = (0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, fade_n, dtype=np.float32))))[:, None]
                bgm_full_48[-fade_n:] = bgm_full_48[-fade_n:] * f_c
            _write_wav_stereo_f32(temp_wav, bgm_full_48, sr=48000)
        if _wav_has_audible_signal(temp_wav):
            has_wav = True
            if bgm_underlay_active:
                print(f"[EZ-VAULT] 🎼 Muxar 48kHz bakgrundsmusik-bädd dämpad till {bgm_db:.1f} dB ({vid_dur_sec:.2f}s, H3-röstspår saknades).")
            else:
                print(f"[EZ-VAULT] 🎵 Muxar 48kHz Studio Master Suno-ljudspår ({suno_cfg.get('bpm', 124.0)} BPM, {vid_dur_sec:.2f}s) i exakt A/V-synk till slutvideon!")
    if (not has_wav) and isinstance(suno_direct, dict) and isinstance(suno_direct.get('waveform'), torch.Tensor):
        w_np = _normalize_single_audio_tensor_to_np(suno_direct['waveform'])
        sr_d = int(suno_direct.get('sample_rate', 32000) or 32000)
        if w_np is not None and w_np.size > 0:
            tgt_s = int(round(vid_dur_sec * float(sr_d)))
            if tgt_s > 32:
                w_np = _loop_audio_array_with_crossfade(w_np, tgt_s, sr_d, crossfade_sec=0.75)
            pre_att_dir = str(suno_direct.get('ez_audio_origin', '')).lower() == 'ez17_bgm_underlay'
            if bgm_underlay_active and not pre_att_dir:
                w_np = w_np * bgm_gain
            eff_fade_d = float(outro_fade_sec) if float(outro_fade_sec) > 0.05 else 0.015
            fade_n = min(int(round(eff_fade_d * float(sr_d))), w_np.shape[0] // 2)
            if fade_n >= 64:
                f_curve = (0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, fade_n, dtype=np.float32))))[:, None] if w_np.ndim == 2 else (0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, fade_n, dtype=np.float32))))
                w_np = w_np.copy()
                w_np[-fade_n:] = w_np[-fade_n:] * f_curve
            _write_wav_stereo_f32(temp_wav, w_np, sr=sr_d)
        has_wav = _wav_has_audible_signal(temp_wav)
    if not has_wav:
        vault_aud_mode = str(sampled_video_latent.get('audio_soundtrack_mode', '') if isinstance(sampled_video_latent, dict) else '').strip() or 'sfx_only'
        if vault_aud_mode == 'sfx_only' and isinstance(sampled_video_latent, dict) and bool(sampled_video_latent.get('is_vocal_scene', False)):
            vault_aud_mode = 'sfx_and_speech'
        ez_ov_frames_aud = int(sampled_video_latent.get('ez_overlap_frames', 0) or 0) if isinstance(sampled_video_latent, dict) else 0
        ez_seg_overlaps_aud = sampled_video_latent.get('ez_segment_overlaps') if isinstance(sampled_video_latent, dict) and isinstance(sampled_video_latent.get('ez_segment_overlaps'), list) else None
        ez_win_voc_aud = sampled_video_latent.get('window_vocal_flags') if isinstance(sampled_video_latent, dict) and isinstance(sampled_video_latent.get('window_vocal_flags'), list) else None
        no_music_standalone_08 = bool(
            vault_aud_mode.lower().startswith(('sfx_and_speech', 'sfx_only', 'sfx_speech_and_bgm_underlay'))
            and (not bool((sampled_video_latent.get('ez_continuation_ctx') or {}).get('prompt_wants_diegetic_music', False)) if isinstance(sampled_video_latent, dict) else True)
        )
        _cont_ctx_08 = (sampled_video_latent.get('ez_continuation_ctx') or {}) if isinstance(sampled_video_latent, dict) else {}
        post_stitch_bgm_expected_08 = bool(
            (isinstance(sampled_video_latent, dict) and sampled_video_latent.get('post_stitch_bgm_expected', False))
            or _cont_ctx_08.get('post_stitch_bgm_expected', False)
            or suno_cfg.get('post_stitch_bgm_expected', False)
        )
        use_heavy_bgm_clean_08 = bool(no_music_standalone_08 and post_stitch_bgm_expected_08)
        eff_strip_str_08 = 0.88 if use_heavy_bgm_clean_08 else (0.86 if no_music_standalone_08 else 0.82)
        has_wav = _decode_audio_latent_to_wav(
            audio_vae,
            audio_latent,
            temp_wav,
            audio_win_latents=audio_win_latents,
            overlap_t=overlap_t,
            overlap_frames=ez_ov_frames_aud,
            segment_overlaps=ez_seg_overlaps_aud,
            window_vocal_flags=ez_win_voc_aud,
            audio_soundtrack_mode=vault_aud_mode,
            target_duration_sec=vid_dur_sec,
            native_fps=float(native_fps),
            cinema_audio_profile=cinema_audio_profile,
            cinema_room_mix=cinema_room_mix,
            prompt_text=prompt_hint_08,
            scene_segments=scene_segments_08,
            pre_reverb_strip_music=no_music_standalone_08,
            pre_reverb_bgm_underlay=use_heavy_bgm_clean_08,
            pre_reverb_strip_strength=eff_strip_str_08,
        )
        if has_wav:
            _ps_tag_08 = ' [Post-Stitch Anti-Music + SFX-Protected]' if use_heavy_bgm_clean_08 else ''
            print(f'[EZ-VAULT] 🔊 Avkodade inbyggt MiniMax H3 Joint AV-ljudspår ({vault_aud_mode}{_ps_tag_08}, {vid_dur_sec:.2f}s) för muxning.')
    if has_wav and float(outro_fade_sec) > 0.05:
        master_48 = _read_wav_stereo_f32(temp_wav, target_sr=48000)
        if master_48 is not None and int(master_48.shape[0]) >= 64:
            fade_m = min(int(round(float(outro_fade_sec) * 48000.0)), int(master_48.shape[0]) // 2)
            if fade_m >= 32:
                m_curve = (0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, fade_m, dtype=np.float32))))[:, None]
                master_48[-fade_m:] = master_48[-fade_m:] * m_curve
                _write_wav_stereo_f32(temp_wav, master_48, sr=48000)
                print(f'[EZ-VAULT] 🔉 Synkroniserad Master Audio Fade-Out ({float(outro_fade_sec):.2f}s) applicerad i låst takt med bildens uttoning.')
    return bool(has_wav)


def _stream_rife_upscale_and_encode_vault(
    base_frames,
    enable_rife: bool,
    rife_model: str,
    rife_multiplier: str,
    rife_strength: float,
    hard_cut_pair_indices: set,
    spandrel_bundle: tuple,
    tile_sz: int,
    upscale_chunk_t: int,
    enable_rtx_lanczos_2x: bool,
    pingpong: bool,
    final_fps: float,
    output_path: Path,
    codec: str,
    container: str,
    bit_depth: str,
    quality: int,
    audio_wav_path: Path,
    audio_codec: str,
    audio_bitrate: str,
    crop_to_audio: bool,
    save_metadata: bool,
    metadata_payload: dict,
    tier_profile: dict = None,
    auto_download: bool = True,
    outro_fade_sec: float = 0.0,
) -> tuple:
    (n_base, base_h, base_w, _) = _vault_frame_shape(base_frames)
    mult_s = str(rife_multiplier or '2x').lower()
    strength = max(0.0, min(1.0, float(rife_strength)))
    mult = (4 if '4' in mult_s else 3 if '3' in mult_s else 2) if (enable_rife and n_base >= 2 and strength > 0.001) else 1
    (up_model, up_dev, up_dt, raw_scale, up_name) = spandrel_bundle
    use_spandrel_2x = (up_model is not None)
    use_lanczos_2x = (not use_spandrel_2x) and bool(enable_rtx_lanczos_2x)
    out_h = int(base_h * 2) if (use_spandrel_2x or use_lanczos_2x) else int(base_h)
    out_w = int(base_w * 2) if (use_spandrel_2x or use_lanczos_2x) else int(base_w)
    n_interp = ((n_base - 1) * mult + 1) if mult > 1 else n_base
    do_pingpong = bool(pingpong and n_interp > 2)
    total_out_frames = (n_interp + (n_interp - 2)) if do_pingpong else n_interp
    dev = comfy.model_management.get_torch_device() if torch.cuda.is_available() else torch.device('cpu')
    cut_pairs = set(int(x) for x in (hard_cut_pair_indices or set()))
    rife_net = None
    raft_net = None
    if mult > 1:
        rife_ckpt = _resolve_rife_checkpoint_path(rife_model, auto_download=auto_download)
        if rife_ckpt is not None:
            try:
                rife_net = _build_and_load_rife_ifnet(rife_ckpt, dev)
            except Exception as rife_load_err:
                print(f'[EZ-VAULT-RIFE] ⚠️ RIFE IFNet load failed for {rife_ckpt.name} ({rife_load_err}); falling back to bidirectional RAFT optical flow.')
                rife_net = None
        raft_net = None if rife_net is not None else _get_cached_vault_raft_model(dev)
    max_flow_side = 1536 if rife_net is not None else 640
    flow_scale = min(1.0, float(max_flow_side) / float(max(base_h, base_w, 1)))
    pad_div = 64 if rife_net is not None else 8
    fh = max(pad_div, int(round(base_h * flow_scale / pad_div)) * pad_div) if flow_scale < 0.999 else ((base_h + pad_div - 1) // pad_div) * pad_div
    fw = max(pad_div, int(round(base_w * flow_scale / pad_div)) * pad_div) if flow_scale < 0.999 else ((base_w + pad_div - 1) // pad_div) * pad_div
    base_y = torch.linspace(-1.0, 1.0, steps=base_h, device=dev, dtype=torch.float32).view(1, base_h, 1).expand(1, base_h, base_w)
    base_x = torch.linspace(-1.0, 1.0, steps=base_w, device=dev, dtype=torch.float32).view(1, 1, base_w).expand(1, base_h, base_w)
    base_grid = torch.stack([base_x, base_y], dim=-1)
    rife_bs = 4 if (rife_net is not None or raft_net is not None) else 8
    if max(base_h, base_w) > 1600:
        rife_bs = min(rife_bs, 2)
    elif max(base_h, base_w) > 1280:
        rife_bs = min(rife_bs, 3)
    sp_step_cur = max(1, min(4 if raw_scale >= 4 else 6, int(upscale_chunk_t or 4)))
    eff_tile_cur = max(384, min(int(tile_sz or 768), 768 if max(base_h, base_w) <= 1024 else 512))
    lz_step_cur = max(1, min(6 if max(out_h, out_w) >= 2560 else 8, int(upscale_chunk_t or 6)))
    preview_idx_set = set(np.linspace(0, max(0, total_out_frames - 1), num=min(total_out_frames, 48), dtype=np.int64).tolist())
    capture_state = {'first_u8': None, 'last_u8': None, 'preview_map': {}, 'emitted': 0}
    print(
        f'[EZ-VAULT-STREAM] ⚡ Direktströmmar {n_base} basrutor -> {total_out_frames} slutrutor ({out_w}x{out_h} @ {final_fps:.2f}fps | '
        f"RIFE={'ON ' + str(mult) + 'x' if mult > 1 else 'OFF'} | 2xUpscale={up_name if use_spandrel_2x else ('RTX-Lanczos' if use_lanczos_2x else 'OFF')}) "
        'direkt till FFmpeg med 0 GB extra RAM/disk-buffert!'
    )

    def _spatial_post_to_u8(batch_cpu_f32: torch.Tensor) -> np.ndarray:
        nonlocal sp_step_cur, eff_tile_cur, lz_step_cur
        n_in = int(batch_cpu_f32.shape[0])
        if n_in <= 0:
            return np.zeros((0, out_h, out_w, 3), dtype=np.uint8)
        if use_spandrel_2x:
            u8_parts = []
            si = 0
            while si < n_in:
                se = min(n_in, si + sp_step_cur)
                try:
                    with torch.inference_mode():
                        up_f = _upscale_spandrel_microbatch(
                            batch_cpu_f32[si:se],
                            up_model,
                            up_dev,
                            up_dt,
                            scale_f=float(max(1, raw_scale)),
                            target_h=out_h,
                            target_w=out_w,
                            eff_tile=eff_tile_cur,
                            is_inplace_1x=False,
                        )
                        u8_parts.append((up_f * 255.0).clamp(0.0, 255.0).to(torch.uint8).contiguous().numpy())
                    si = se
                except (torch.OutOfMemoryError, RuntimeError) as oom_e:
                    if 'out of memory' in str(oom_e).lower() and (sp_step_cur > 1 or eff_tile_cur > 256):
                        if torch.cuda.is_available():
                            torch.cuda.empty_cache()
                        if sp_step_cur > 1:
                            sp_step_cur = max(1, sp_step_cur // 2)
                        else:
                            eff_tile_cur = max(256, eff_tile_cur // 2)
                        continue
                    fb_u = comfy.utils.common_upscale(batch_cpu_f32[si:se, :, :, :3].movedim(-1, 1).contiguous(), out_w, out_h, 'lanczos', 'disabled').movedim(1, -1).detach().cpu()
                    u8_parts.append((fb_u * 255.0).clamp(0.0, 255.0).to(torch.uint8).contiguous().numpy())
                    si = se
            return np.concatenate(u8_parts, axis=0) if len(u8_parts) > 1 else u8_parts[0]
        if use_lanczos_2x:
            u8_parts = []
            si = 0
            while si < n_in:
                se = min(n_in, si + lz_step_cur)
                try:
                    with torch.inference_mode():
                        up_f = _upscale_lanczos_2x_microbatch(batch_cpu_f32[si:se], dev)
                        u8_parts.append((up_f * 255.0).clamp(0.0, 255.0).to(torch.uint8).contiguous().numpy())
                    si = se
                except RuntimeError as oom_e:
                    if 'out of memory' in str(oom_e).lower() and lz_step_cur > 1:
                        if torch.cuda.is_available():
                            torch.cuda.empty_cache()
                        lz_step_cur = max(1, lz_step_cur // 2)
                        continue
                    fb_u = comfy.utils.common_upscale(batch_cpu_f32[si:se, :, :, :3].movedim(-1, 1).contiguous(), out_w, out_h, 'lanczos', 'disabled').movedim(1, -1).detach().cpu()
                    u8_parts.append((fb_u * 255.0).clamp(0.0, 255.0).to(torch.uint8).contiguous().numpy())
                    si = se
            return np.concatenate(u8_parts, axis=0) if len(u8_parts) > 1 else u8_parts[0]
        return (batch_cpu_f32[:, :, :, :3] * 255.0).clamp(0.0, 255.0).to(torch.uint8).contiguous().numpy()

    fade_frames_stream = (
        min(total_out_frames // 2, max(4, int(round(float(outro_fade_sec) * max(1.0, float(final_fps))))))
        if (float(outro_fade_sec) > 0.05 and total_out_frames >= 8)
        else 0
    )
    fade_start_stream = max(0, total_out_frames - fade_frames_stream)

    def _record_and_return(u8_arr: np.ndarray) -> np.ndarray:
        b_len = int(u8_arr.shape[0])
        if b_len <= 0:
            return u8_arr
        cur_p = int(capture_state['emitted'])
        if cur_p == 0:
            capture_state['first_u8'] = u8_arr[0].copy()
        capture_state['last_u8'] = u8_arr[-1].copy()
        out_batch = u8_arr
        if fade_frames_stream >= 4 and (cur_p + b_len) > fade_start_stream:
            out_batch = u8_arr.copy()
            denom_f = float(max(1, fade_frames_stream - 1))
            for off_f in range(b_len):
                g_f = cur_p + off_f
                if g_f >= fade_start_stream:
                    prog_f = min(1.0, max(0.0, float(g_f - fade_start_stream) / denom_f))
                    gain_f = 0.5 * (1.0 + math.cos(math.pi * prog_f))
                    out_batch[off_f] = np.clip(out_batch[off_f].astype(np.float32) * gain_f, 0.0, 255.0).astype(np.uint8)
        for off_i in range(b_len):
            g_idx = cur_p + off_i
            if g_idx in preview_idx_set:
                capture_state['preview_map'][g_idx] = out_batch[off_i].copy()
        capture_state['emitted'] = cur_p + b_len
        return out_batch

    def _iter_u8_batches():
        nonlocal rife_bs, rife_net, raft_net
        capture_state['first_u8'] = None
        capture_state['last_u8'] = None
        capture_state['preview_map'] = {}
        capture_state['emitted'] = 0
        tot_steps_est = max(1, (n_base + rife_bs - 1) // max(1, rife_bs))
        if mult > 1:
            idx = 0
            while idx < n_base - 1:
                if hasattr(comfy.model_management, 'throw_exception_if_processing_interrupted'):
                    comfy.model_management.throw_exception_if_processing_interrupted()
                b_num = idx // max(1, rife_bs)
                if b_num == 0 or b_num % 16 == 0:
                    try:
                        from .engine_ez_01_cinematrix_canvas_ingest import enforce_cinematrix_thermal_shield
                        enforce_cinematrix_thermal_shield('Vault-Stream-RIFE-Encode', tier_profile=tier_profile, step_idx=b_num, total_steps=tot_steps_est, force_inter_stage_pause=False)
                    except Exception as _ez_diag_err:
                        _ez_diag_warn('_iter_u8_batches:4805', _ez_diag_err)
                end_i = min(n_base - 1, idx + rife_bs)
                try:
                    with torch.inference_mode():
                        cpu_f0 = _vault_read_frames_float(base_frames, idx, end_i)
                        cpu_f1 = _vault_read_frames_float(base_frames, idx + 1, end_i + 1)
                        b_cur = int(cpu_f0.shape[0])
                        mids_cpu = _compute_rife_pair_intermediates_cpu(
                            cpu_f0,
                            cpu_f1,
                            pair_start_idx=idx,
                            mult=mult,
                            strength=strength,
                            cut_pairs=cut_pairs,
                            dev=dev,
                            rife_net=rife_net,
                            raft_net=raft_net,
                            fh=fh,
                            fw=fw,
                            flow_scale=flow_scale,
                            base_grid=base_grid,
                        )
                        stacked = torch.stack([cpu_f0[:, :, :, :3]] + mids_cpu, dim=1).reshape(b_cur * mult, base_h, base_w, 3)
                    idx = end_i
                except (torch.OutOfMemoryError, RuntimeError):
                    if torch.cuda.is_available():
                        torch.cuda.empty_cache()
                    if rife_bs > 1:
                        rife_bs = max(1, rife_bs // 2)
                        continue
                    rife_net = None
                    raft_net = None
                    continue
                yield _record_and_return(_spatial_post_to_u8(stacked))
            last_cpu = _vault_read_frames_float(base_frames, n_base - 1, n_base)
            yield _record_and_return(_spatial_post_to_u8(last_cpu))
            if do_pingpong:
                rev_end = n_base - 1
                while rev_end > 0:
                    if hasattr(comfy.model_management, 'throw_exception_if_processing_interrupted'):
                        comfy.model_management.throw_exception_if_processing_interrupted()
                    rev_start = max(0, rev_end - rife_bs)
                    try:
                        with torch.inference_mode():
                            cpu_f0 = _vault_read_frames_float(base_frames, rev_start, rev_end)
                            cpu_f1 = _vault_read_frames_float(base_frames, rev_start + 1, rev_end + 1)
                            b_cur = int(cpu_f0.shape[0])
                            mids_cpu = _compute_rife_pair_intermediates_cpu(
                                cpu_f0,
                                cpu_f1,
                                pair_start_idx=rev_start,
                                mult=mult,
                                strength=strength,
                                cut_pairs=cut_pairs,
                                dev=dev,
                                rife_net=rife_net,
                                raft_net=raft_net,
                                fh=fh,
                                fw=fw,
                                flow_scale=flow_scale,
                                base_grid=base_grid,
                            )
                            rev_slices = []
                            for bi in range(b_cur - 1, -1, -1):
                                pair_k = rev_start + bi
                                for m_idx in range(len(mids_cpu) - 1, -1, -1):
                                    rev_slices.append(mids_cpu[m_idx][bi:bi + 1])
                                if pair_k >= 1:
                                    rev_slices.append(cpu_f0[bi:bi + 1, :, :, :3])
                            rev_batch = torch.cat(rev_slices, dim=0) if rev_slices else torch.zeros((0, base_h, base_w, 3), dtype=torch.float32)
                        rev_end = rev_start
                    except (torch.OutOfMemoryError, RuntimeError):
                        if torch.cuda.is_available():
                            torch.cuda.empty_cache()
                        if rife_bs > 1:
                            rife_bs = max(1, rife_bs // 2)
                            continue
                        rife_net = None
                        raft_net = None
                        continue
                    if int(rev_batch.shape[0]) > 0:
                        yield _record_and_return(_spatial_post_to_u8(rev_batch))
        else:
            step_plain = max(1, min(8, int(upscale_chunk_t or 8)))
            for s_i in range(0, n_base, step_plain):
                if hasattr(comfy.model_management, 'throw_exception_if_processing_interrupted'):
                    comfy.model_management.throw_exception_if_processing_interrupted()
                e_i = min(n_base, s_i + step_plain)
                sub_cpu = _vault_read_frames_float(base_frames, s_i, e_i)
                yield _record_and_return(_spatial_post_to_u8(sub_cpu))
            if do_pingpong:
                rev_hi = n_base - 1
                while rev_hi > 1:
                    if hasattr(comfy.model_management, 'throw_exception_if_processing_interrupted'):
                        comfy.model_management.throw_exception_if_processing_interrupted()
                    rev_lo = max(1, rev_hi - step_plain)
                    sub_rev = torch.flip(_vault_read_frames_float(base_frames, rev_lo, rev_hi), dims=[0])
                    rev_hi = rev_lo
                    yield _record_and_return(_spatial_post_to_u8(sub_rev))

    try:
        enc_ok = _encode_video_with_ffmpeg(
            frames_bhwc=None,
            fps=final_fps,
            output_path=output_path,
            codec=codec,
            container=container,
            bit_depth=bit_depth,
            quality=quality,
            audio_wav_path=audio_wav_path,
            audio_codec=audio_codec,
            audio_bitrate=audio_bitrate,
            crop_to_audio=crop_to_audio,
            save_metadata=save_metadata,
            metadata_payload=metadata_payload,
            frame_u8_batch_iter_fn=_iter_u8_batches,
            total_frames=total_out_frames,
            frame_h=out_h,
            frame_w=out_w,
        )
    finally:
        if rife_net is not None:
            try:
                rife_net.to('cpu')
            except Exception:
                pass
        if raft_net is not None:
            try:
                raft_net.to('cpu')
            except Exception:
                pass
        if up_model is not None:
            try:
                up_model.to('cpu')
            except Exception:
                pass
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        gc.collect()
    prev_items = [arr for (_, arr) in sorted(capture_state['preview_map'].items(), key=lambda kv: kv[0])]
    if prev_items:
        prev_np = np.stack(prev_items, axis=0)
        preview_tensor = torch.from_numpy(prev_np).to(dtype=torch.float32).div_(255.0)
        print(
            f"[EZ-VAULT-MEMGUARD] 🛡️ Direktström klar ({int(capture_state['emitted'])}/{total_out_frames} rutor kodade) — "
            f'returnerar {len(prev_items)} preview-rutor på video_frames-utgången för att skydda Windows RAM.'
        )
    else:
        preview_tensor = torch.zeros((1, out_h, out_w, 3), dtype=torch.float32)
    return (bool(enc_ok), capture_state['first_u8'], capture_state['last_u8'], preview_tensor, int(capture_state['emitted'] or total_out_frames))


def _compute_anchor_exposure_drift_plan(
    frame_luma_means: list,
    continuity_mode: str = 'locked_stage_environment',
    drift_threshold: float = 0.055,
    max_y_shift: float = 0.14,
    pullback_ratio: float = 0.78,
) -> dict:
    """Compute a strictly non-destructive per-frame luminance anchor curve against Frame 0.

    Returns exact zero-touch bypass (active=False) whenever:
    - continuity_mode is not 'locked_stage_environment' (preserves intentional lighting transitions & scene cuts),
    - clip has fewer than 8 frames, or
    - abs(body_y_mean - f0_y_mean) <= drift_threshold (preserves normal motion/lighting variation bit-for-bit).
    """
    n_f = len(frame_luma_means) if frame_luma_means else 0
    mode_low = str(continuity_mode or 'locked_stage_environment').strip().lower()
    if mode_low != 'locked_stage_environment' or n_f < 8:
        return {'active': False, 'f0_y_mean': 0.0, 'body_y_mean': 0.0, 'raw_drift': 0.0, 'per_frame_y_shift': [0.0] * n_f}
    vals = [float(v) for v in frame_luma_means]
    n_anchor = min(3, n_f)
    f0_y = sum(vals[:n_anchor]) / float(n_anchor)
    body_start = min(4, n_f - 1)
    body_vals = vals[body_start:]
    body_y = sum(body_vals) / float(len(body_vals))
    raw_drift = body_y - f0_y
    if abs(raw_drift) <= float(drift_threshold):
        return {'active': False, 'f0_y_mean': f0_y, 'body_y_mean': body_y, 'raw_drift': raw_drift, 'per_frame_y_shift': [0.0] * n_f}
    rad = 4
    smooth_y = []
    for i in range(n_f):
        lo = max(0, i - rad)
        hi = min(n_f, i + rad + 1)
        smooth_y.append(sum(vals[lo:hi]) / float(hi - lo))
    ramp_len = min(16, max(4, n_f // 4))
    cap = abs(float(max_y_shift))
    ratio = max(0.0, min(1.0, float(pullback_ratio)))
    shifts = []
    for i in range(n_f):
        if i == 0:
            shifts.append(0.0)
            continue
        t = min(1.0, float(i) / float(ramp_len))
        ramp_w = 0.5 * (1.0 - math.cos(math.pi * t))
        drift_i = smooth_y[i] - f0_y
        # Only pull back drift that runs in the same direction as the sustained window drift
        if (raw_drift > 0.0 and drift_i <= 0.0) or (raw_drift < 0.0 and drift_i >= 0.0):
            shifts.append(0.0)
            continue
        req = -drift_i * ratio * ramp_w
        if req > cap:
            req = cap
        elif req < -cap:
            req = -cap
        shifts.append(req)
    return {'active': True, 'f0_y_mean': f0_y, 'body_y_mean': body_y, 'raw_drift': raw_drift, 'per_frame_y_shift': shifts}


def _apply_anchor_exposure_drift_guard(
    win_bhwc: torch.Tensor,
    continuity_mode: str = 'locked_stage_environment',
    drift_threshold: float = 0.055,
    max_y_shift: float = 0.14,
) -> tuple:
    """Apply highlight/chroma-preserving Frame-0 exposure stabilization when runaway brightness drift occurs."""
    if not isinstance(win_bhwc, torch.Tensor) or win_bhwc.ndim != 4 or int(win_bhwc.shape[0]) < 8:
        return (win_bhwc, False)
    n_f = int(win_bhwc.shape[0])
    luma_w = torch.tensor([0.299, 0.587, 0.114], dtype=torch.float32).view(1, 1, 1, 3)
    frame_y_means = []
    for c0 in range(0, n_f, 32):
        c1 = min(n_f, c0 + 32)
        sl = win_bhwc[c0:c1, :, :, :3].detach().cpu().float()
        y_m = (sl * luma_w).sum(dim=-1).mean(dim=(1, 2))
        frame_y_means.extend(float(v) for v in y_m.tolist())
    plan = _compute_anchor_exposure_drift_plan(
        frame_y_means,
        continuity_mode=continuity_mode,
        drift_threshold=drift_threshold,
        max_y_shift=max_y_shift,
    )
    if not plan.get('active', False):
        return (win_bhwc, False)
    shifts_t = torch.tensor(plan['per_frame_y_shift'], dtype=torch.float32).view(n_f, 1, 1, 1)
    out_w = win_bhwc.clone()
    for c0 in range(0, n_f, 32):
        c1 = min(n_f, c0 + 32)
        sl_rgb = out_w[c0:c1, :, :, :3].float()
        dev = sl_rgb.device
        sl_y = (sl_rgb * luma_w.to(device=dev, dtype=sl_rgb.dtype)).sum(dim=-1, keepdim=True)
        sl_chr = sl_rgb - sl_y
        sh = shifts_t[c0:c1].to(device=dev, dtype=sl_rgb.dtype)
        # Preserve specular/neon highlights when pulling bright drift down, and deep blacks when lifting dark drift
        hi_prot = torch.clamp((1.0 - sl_y) / 0.15, 0.25, 1.0)
        lo_prot = torch.clamp(sl_y / 0.12, 0.25, 1.0)
        prot = torch.where(sh < 0.0, hi_prot, lo_prot)
        y_corr = torch.clamp(sl_y + sh * prot, 0.0, 1.0)
        out_w[c0:c1, :, :, :3] = torch.clamp(y_corr + sl_chr, 0.0, 1.0).to(dtype=out_w.dtype)
    print(
        f"[EZ-VAULT-EXP-GUARD] 🛡️ Frame-0 exponeringsankare aktiverat (locked_stage_environment): "
        f"F0_Y={plan['f0_y_mean']:.3f} → Body_Y={plan['body_y_mean']:.3f} (drift={plan['raw_drift']:+.3f}, "
        f"mjuk luma-återställning utan att röra F0 eller färgmättnad)."
    )
    return (out_w, True)


def _prepare_vault_comfy_and_civitai_metadata(
    meta_dict: dict,
    hidden_prompt=None,
    hidden_extra_pnginfo=None,
    unique_id=None,
) -> tuple:
    from .engine_ez_04_cinematrix_krea2_sampler import build_comfy_and_civitai_pnginfo
    md = meta_dict if isinstance(meta_dict, dict) else {}
    kf_sub = md.get('krea2_saved_metadata') if isinstance(md.get('krea2_saved_metadata'), dict) else {}
    kf_s1 = kf_sub.get('stage1') if isinstance(kf_sub.get('stage1'), dict) else {}
    pos_str = str(md.get('h3_video_timeline_prompt') or md.get('krea2_image_prompt') or kf_sub.get('krea2_image_prompt') or '').strip()
    neg_str = str(
        md.get('video_negative_prompt')
        or md.get('adaptive_negative_prompt')
        or md.get('image_negative_prompt')
        or kf_sub.get('image_negative_prompt')
        or kf_sub.get('adaptive_negative_prompt')
        or ''
    ).strip()
    v_steps = int(md.get('video_steps', 0) or 0)
    has_vid_run = v_steps > 0 or bool(str(md.get('active_video_unet') or '').strip())
    eff_steps = v_steps if v_steps > 0 else int(kf_s1.get('steps', 8) or 8)
    eff_cfg = float(md.get('video_cfg', 0.0) or (1.0 if v_steps > 0 else float(kf_s1.get('cfg', 1.0) or 1.0)))
    eff_sampler = str(md.get('video_sampler_name') or ('' if v_steps > 0 else kf_s1.get('sampler')) or 'res_multistep').strip()
    eff_sched = str(md.get('video_scheduler') or ('' if v_steps > 0 else kf_s1.get('scheduler')) or 'simple').strip()
    eff_seed = int(
        md.get('video_sampler_seed')
        or md.get('image_sampler_seed')
        or kf_sub.get('seed')
        or md.get('canvas_seed')
        or 0
    )
    eff_denoise = float(md.get('video_denoise', 1.0) or 1.0)
    res_raw = str(md.get('resolution') or kf_sub.get('resolution') or '1280x720')
    w_px = 1280
    h_px = 720
    if 'x' in res_raw.lower():
        parts_r = res_raw.lower().split('x', 1)
        if parts_r[0].strip().isdigit() and parts_r[1].strip().isdigit():
            w_px = max(64, int(parts_r[0].strip()))
            h_px = max(64, int(parts_r[1].strip()))
    eff_model = str(md.get('active_video_unet') or md.get('active_image_unet') or kf_sub.get('active_image_unet') or '').strip()
    eff_loras = md.get('active_video_loras') if md.get('active_video_loras') else (md.get('active_style_loras') or kf_sub.get('active_style_loras') or [])
    v_turbo = str(md.get('video_turbo_lora') or '').strip()
    extra_v_turbo = (v_turbo, 1.0) if (v_turbo and v_turbo.lower() != 'none') else None
    return build_comfy_and_civitai_pnginfo(
        positive_prompt=pos_str,
        negative_prompt=neg_str,
        steps=eff_steps,
        sampler_name=eff_sampler,
        scheduler=eff_sched,
        cfg_scale=eff_cfg,
        seed=eff_seed,
        width=w_px,
        height=h_px,
        model_name=eff_model,
        lora_entries=eff_loras,
        extra_turbo_lora=extra_v_turbo,
        denoise=eff_denoise,
        cinematrix_payload=md,
        hidden_prompt=hidden_prompt,
        hidden_extra_pnginfo=hidden_extra_pnginfo,
        unique_id=unique_id,
        sync_ez04_widgets=False,
        prefer_video_model_inference=has_vid_run,
        model_folder_categories=('diffusion_models', 'unet', 'checkpoints'),
    )


def repair_multi_window_black_flash_frames(
    frames,
    fps: float = 24.0,
    outro_fade_sec: float = 0.0,
    max_flash_frames: int = 12,
    black_mean_thresh: float = 0.022,
    black_max_thresh: float = 0.085,
    neighbor_min_luma: float = 0.055,
) -> dict:
    """
    Detects and smoothly repairs transient black-frame flashes (e.g. 0.04s-0.50s black dips at
    5-second multi-window seams) on either a torch.Tensor [T, H, W, C] or _EZVaultFrameStore.
    Strictly preserves intentional outro fades at the end of a clip and sustained dark scenes.
    """
    report = {'repaired_spans': 0, 'repaired_frames': 0, 'spans': []}
    if frames is None:
        return report
    is_store = isinstance(frames, _EZVaultFrameStore)
    if is_store:
        n_total = int(frames.count)
    elif isinstance(frames, torch.Tensor) and frames.ndim == 4:
        n_total = int(frames.shape[0])
    else:
        return report
    if n_total < 4:
        return report

    safe_fps = max(1.0, float(fps or 24.0))
    # Never alter intentional fade-to-black endings at the clip tail
    tail_guard_sec = max(float(outro_fade_sec or 0.0) + 0.35, 0.45) if float(outro_fade_sec or 0.0) > 0.05 else 0.35
    tail_guard_frames = min(n_total // 2, max(2, int(round(tail_guard_sec * safe_fps))))
    scan_end = max(2, n_total - tail_guard_frames)

    luma_mean = []
    luma_p98 = []
    chunk = 32
    for s_i in range(0, n_total, chunk):
        e_i = min(n_total, s_i + chunk)
        blk = frames.read_float(s_i, e_i)[:, :, :, :3] if is_store else frames[s_i:e_i, :, :, :3].detach().cpu().float()
        # Rec.709 luma approximation
        y = 0.2126 * blk[:, :, :, 0] + 0.7152 * blk[:, :, :, 1] + 0.0722 * blk[:, :, :, 2]
        flat = y.reshape(int(y.shape[0]), -1)
        m_vals = flat.mean(dim=1).tolist()
        p_vals = flat.amax(dim=1).tolist()
        luma_mean.extend(m_vals)
        luma_p98.extend(p_vals)

    is_dark = [
        (float(luma_mean[i]) < float(black_mean_thresh) and float(luma_p98[i]) < float(black_max_thresh))
        for i in range(n_total)
    ]

    i = 1
    while i < scan_end:
        if not is_dark[i]:
            i += 1
            continue
        j = i
        while j < scan_end and is_dark[j]:
            j += 1
        span_len = j - i
        if 1 <= span_len <= int(max_flash_frames) and i >= 1 and j < n_total:
            left_luma = float(luma_mean[i - 1])
            right_luma = float(luma_mean[j])
            flash_luma = max(1e-05, float(sum(luma_mean[i:j]) / float(span_len)))
            both_lit = (
                left_luma >= float(neighbor_min_luma)
                and right_luma >= float(neighbor_min_luma)
                and left_luma >= (flash_luma * 2.5)
                and right_luma >= (flash_luma * 2.5)
            )
            if both_lit:
                left_f = frames.read_float(i - 1, i)[0] if is_store else frames[i - 1].detach().float()
                right_f = frames.read_float(j, j + 1)[0] if is_store else frames[j].detach().float()
                repaired_list = []
                for k in range(span_len):
                    alpha = float(k + 1) / float(span_len + 1)
                    repaired_list.append(torch.clamp(left_f * (1.0 - alpha) + right_f * alpha, 0.0, 1.0))
                rep_stack = torch.stack(repaired_list, dim=0)
                if is_store:
                    frames.write_float(i, rep_stack)
                else:
                    frames[i:j] = rep_stack.to(device=frames.device, dtype=frames.dtype)
                report['repaired_spans'] += 1
                report['repaired_frames'] += span_len
                report['spans'].append({'start_frame': int(i), 'end_frame': int(j - 1), 'length': int(span_len)})
        i = j + 1
    return report


def decode_and_postprocess_cinema_stream(sampled_video_latent: dict, video_vae, frame_rate, enable_2x_frame_interpolation: bool, enable_rtx_lanczos_2x: bool, filename_prefix: str, save_frames_to_disk: bool, tier_profile: dict=None, audio_vae=None, codec: str='H.264', container: str='MP4', bit_depth: str='Auto', quality=18, pingpong: bool=False, save_metadata='Save With Metadata (With_Metadata/)', date_folder_format: str='YYYY-MM-DD', save_first_and_last_frame: bool=False, crop_to_audio: bool=False, audio_codec: str='Auto', audio_bitrate: str='192k', enable_frequency_polish: bool=False, skin_blur_radius: float=2.5, skin_texture_strength: float=1.06, skin_polish_opacity: float=0.55, dock_cfg: dict=None, custom_frame_rate: float=24.0, custom_quality_crf: int=18, upscale_model_name: str='None', rife_model: str='rife49.pth', rife_multiplier: str='2x', rife_strength: float=1.0, detailer_1x_model_name: str='None', vault_metadata: dict=None, seedvr2_resolution: int=1080, seedvr2_batch_size: int=9, seedvr2_color_correction: str='wavelet', seedvr2_blocks_to_swap: int=-1, auto_download_missing_models: bool=True, metadata_storage: str='Embedded + JSON & Text (.json + .txt)', cinema_audio_profile: str='Auto (Follow Prompt & Scene)', cinema_room_mix: float=0.55, return_synced_audio: bool=False, comfy_prompt=None, extra_pnginfo=None, unique_id=None):
    from concurrent.futures import ThreadPoolExecutor
    active_stores = []

    def _track_store(obj):
        if isinstance(obj, _EZVaultFrameStore) and (obj not in active_stores):
            active_stores.append(obj)
        return obj

    try:
        _ensure_portable_vault_torch_hub()
        frame_rate = _resolve_vault_frame_rate(frame_rate, custom_frame_rate)
        quality = _resolve_vault_quality_crf(quality, custom_quality_crf)
        prof = dict(tier_profile) if isinstance(tier_profile, dict) else dict(sampled_video_latent.get('hardware_tier_profile', {})) if isinstance(sampled_video_latent.get('hardware_tier_profile'), dict) else {}
        tile_sz = max(256, int(prof.get('tile_size', 512) or 512))
        io_workers = max(1, int(prof.get('io_workers', 4) or 4))
        aggressive_purge = bool(prof.get('aggressive_vram_purge', True))
        if hasattr(comfy.model_management, 'EXTRA_RESERVED_VRAM'):
            comfy.model_management.EXTRA_RESERVED_VRAM = min(int(getattr(comfy.model_management, 'EXTRA_RESERVED_VRAM', 0) or 0), 600 * 1024 * 1024)
        if aggressive_purge:
            _purge_vault_vram_and_ram()
        if _is_audio_vae_instance(video_vae):
            if audio_vae is not None and (not _is_audio_vae_instance(audio_vae)):
                (video_vae, audio_vae) = (audio_vae, video_vae)
            elif isinstance(sampled_video_latent, dict) and sampled_video_latent.get('video_vae_obj') is not None and (not _is_audio_vae_instance(sampled_video_latent.get('video_vae_obj'))):
                if audio_vae is None or not _is_audio_vae_instance(audio_vae):
                    audio_vae = video_vae
                video_vae = sampled_video_latent['video_vae_obj']
        if (audio_vae is None or not _is_audio_vae_instance(audio_vae)) and isinstance(sampled_video_latent, dict) and _is_audio_vae_instance(sampled_video_latent.get('audio_vae_obj')):
            audio_vae = sampled_video_latent['audio_vae_obj']
        raw_av = sampled_video_latent['samples']
        audio_latent = None
        macro_segs = sampled_video_latent.get('ez_macro_segment_latents') if isinstance(sampled_video_latent.get('ez_macro_segment_latents'), list) else None
        audio_win_latents = sampled_video_latent.get('ez_audio_window_latents') if isinstance(sampled_video_latent.get('ez_audio_window_latents'), list) else None
        if macro_segs and len(macro_segs) >= 2 and (not audio_win_latents):
            extracted_aud_wins = []
            for (seg_lat_item, seg_pf_item) in macro_segs:
                if getattr(seg_lat_item, 'is_nested', False) or hasattr(seg_lat_item, 'tensors'):
                    tl_item = list(seg_lat_item.tensors) if hasattr(seg_lat_item, 'tensors') else list(seg_lat_item.unbind())
                    if len(tl_item) > 1 and isinstance(tl_item[1], torch.Tensor):
                        extracted_aud_wins.append((tl_item[1].detach().cpu(), seg_pf_item))
            audio_win_latents = extracted_aud_wins if len(extracted_aud_wins) >= 2 else None
        overlap_t = int(sampled_video_latent.get('ez_overlap_t', 2) or 2)
        target_total_frames = int(sampled_video_latent.get('total_frames', 0) or 0)
        if getattr(raw_av, 'is_nested', False) or hasattr(raw_av, 'tensors'):
            av_list = list(raw_av.tensors) if hasattr(raw_av, 'tensors') else list(raw_av.unbind())
            samples = av_list[0].detach().cpu()
            if len(av_list) > 1 and isinstance(av_list[1], torch.Tensor):
                audio_latent = av_list[1].detach().cpu()
        else:
            samples = raw_av.detach().cpu()
            if not (isinstance(samples, torch.Tensor) and samples.ndim == 5 and int(samples.shape[1]) in (16, 24, 48)):
                audio_latent = samples
        hard_cut_pair_indices = set()
        vault_cont_ctx = sampled_video_latent.get('ez_continuation_ctx') if isinstance(sampled_video_latent, dict) and isinstance(sampled_video_latent.get('ez_continuation_ctx'), dict) else {}
        cut_set_08 = set(int(x) for x in ((sampled_video_latent.get('editorial_scenecut_indices') if isinstance(sampled_video_latent, dict) else None) or vault_cont_ctx.get('editorial_scenecut_indices') or []))
        use_16b_vault = ('10-bit' in str(bit_depth or '').lower()) or ('prores' in str(codec or '').lower())
        vault_cont_mode = str(vault_cont_ctx.get('resolved_scene_continuity_mode') or (sampled_video_latent.get('resolved_scene_continuity_mode') if isinstance(sampled_video_latent, dict) else '') or 'locked_stage_environment').strip().lower()
        if macro_segs and len(macro_segs) >= 2:
            is_h3_lat = isinstance(samples, torch.Tensor) and samples.ndim == 5 and int(samples.shape[1]) == 24
            ov_t_val = max(1, overlap_t)
            ez_ov_frames_08 = int(sampled_video_latent.get('ez_overlap_frames', 0) or 0) if isinstance(sampled_video_latent, dict) else 0
            seg_overlaps_08 = sampled_video_latent.get('ez_segment_overlaps') if isinstance(sampled_video_latent, dict) and isinstance(sampled_video_latent.get('ez_segment_overlaps'), list) else None
            if ez_ov_frames_08 >= 1:
                ov_px = ez_ov_frames_08
            else:
                ov_px = 1 if is_h3_lat else max(1, (ov_t_val - 1) * 4 + 1)
            decoded_seg_frame_counts = []
            stitched_store = None
            w0_color_anchor = None
            luma_w_vec = torch.tensor([0.299, 0.587, 0.114], dtype=torch.float32).view(1, 1, 1, 3)

            def _measure_window_color_stats(win_bhwc: torch.Tensor) -> dict:
                step_s = max(1, int(win_bhwc.shape[0]) // 24)
                sub = win_bhwc[::step_s, :, :, :3].detach().cpu().float()
                y_v = (sub * luma_w_vec).sum(dim=-1, keepdim=True)
                chr_v = sub - y_v
                return {
                    'y_mean': y_v.mean(dim=(0, 1, 2), keepdim=True),
                    'y_std': torch.clamp(y_v.std(dim=(0, 1, 2), keepdim=True), min=1e-04),
                    'chr_mean': chr_v.mean(dim=(0, 1, 2), keepdim=True),
                    'chr_std': torch.clamp(chr_v.std(dim=(0, 1, 2), keepdim=True), min=1e-04),
                }

            def _apply_full_window_drift_lock(win_bhwc: torch.Tensor, ref_stats: dict) -> torch.Tensor:
                cur_stats = _measure_window_color_stats(win_bhwc)
                cur_y_m = cur_stats['y_mean']
                cur_y_s = cur_stats['y_std']
                cur_c_m = cur_stats['chr_mean']
                cur_c_s = cur_stats['chr_std']
                ref_y_m = ref_stats['y_mean']
                ref_y_s = ref_stats['y_std']
                ref_c_m = ref_stats['chr_mean']
                ref_c_s = ref_stats['chr_std']
                y_shift = torch.clamp(ref_y_m - cur_y_m, -0.16, 0.16) * 0.88
                y_scale = (
                    1.0 + (torch.clamp(ref_y_s / cur_y_s, 0.65, 1.45) - 1.0) * 0.88
                    if (float(cur_y_s.mean().item()) > 0.025 and float(ref_y_s.mean().item()) > 0.025)
                    else torch.ones_like(cur_y_s)
                )
                c_shift = torch.clamp(ref_c_m - cur_c_m, -0.08, 0.08) * 0.85
                c_scale = (
                    1.0 + (torch.clamp(ref_c_s / cur_c_s, 0.72, 1.35) - 1.0) * 0.82
                    if (float(cur_c_s.mean().item()) > 0.015 and float(ref_c_s.mean().item()) > 0.015)
                    else torch.ones_like(cur_c_s)
                )
                out_w = win_bhwc.clone()
                n_tot_w = int(out_w.shape[0])
                for c0 in range(0, n_tot_w, 32):
                    c1 = min(n_tot_w, c0 + 32)
                    sl_rgb = out_w[c0:c1, :, :, :3].float()
                    sl_y = (sl_rgb * luma_w_vec.to(device=sl_rgb.device, dtype=sl_rgb.dtype)).sum(dim=-1, keepdim=True)
                    sl_chr = sl_rgb - sl_y
                    y_l = (sl_y - cur_y_m.to(sl_rgb.device)) * y_scale.to(sl_rgb.device) + cur_y_m.to(sl_rgb.device) + y_shift.to(sl_rgb.device)
                    c_l = (sl_chr - cur_c_m.to(sl_rgb.device)) * c_scale.to(sl_rgb.device) + cur_c_m.to(sl_rgb.device) + c_shift.to(sl_rgb.device)
                    out_w[c0:c1, :, :, :3] = torch.clamp(y_l + c_l, 0.0, 1.0).to(dtype=out_w.dtype)
                return out_w

            for (s_idx, (seg_lat, seg_p_frames)) in enumerate(macro_segs):
                if hasattr(comfy.model_management, 'throw_exception_if_processing_interrupted'):
                    comfy.model_management.throw_exception_if_processing_interrupted()
                is_cut_seg = (s_idx >= 1) and (int(s_idx) in cut_set_08)
                try:
                    from .engine_ez_01_cinematrix_canvas_ingest import enforce_cinematrix_thermal_shield
                    sh_vae = enforce_cinematrix_thermal_shield(f'Vault-VAE-Decode-Win{s_idx + 1}/{len(macro_segs)}', tier_profile=prof, force_inter_stage_pause=True)
                    rt_ov = sh_vae.get('runtime_overrides') if isinstance(sh_vae, dict) and isinstance(sh_vae.get('runtime_overrides'), dict) else {}
                    if bool(rt_ov.get('is_warm', False)) and rt_ov.get('tile_size'):
                        tile_sz = max(256, min(tile_sz, int(rt_ov['tile_size'])))
                except Exception as _ez_diag_err:
                    _ez_diag_warn('decode_and_postprocess_cinema_stream:5260', _ez_diag_err)
                v_in = seg_lat.tensors[0] if getattr(seg_lat, 'is_nested', False) or hasattr(seg_lat, 'tensors') else seg_lat
                seg_f = _decode_single_vae_chunk(video_vae, v_in, tile_sz=tile_sz, aggressive_purge=False, target_pixel_frames=int(seg_p_frames or 0))
                if isinstance(seg_f, torch.Tensor) and seg_f.ndim == 4 and seg_f.shape[0] >= 1:
                    if stitched_store is None:
                        est_tot = target_total_frames if target_total_frames > 0 else sum(max(1, int(p or seg_f.shape[0])) for (_, p) in macro_segs)
                        stitched_store = _track_store(_EZVaultFrameStore(est_tot + 32, int(seg_f.shape[1]), int(seg_f.shape[2]), 3, use_16bit=use_16b_vault))
                    if s_idx == 0 or is_cut_seg or w0_color_anchor is None:
                        try:
                            w0_guard_fired = False
                            if s_idx == 0 and (not is_cut_seg) and vault_cont_mode == 'locked_stage_environment' and int(seg_f.shape[0]) >= 8:
                                (seg_f, w0_guard_fired) = _apply_anchor_exposure_drift_guard(seg_f, continuity_mode=vault_cont_mode)
                            if w0_guard_fired:
                                f0_anchor_stats = _measure_window_color_stats(seg_f[:min(3, int(seg_f.shape[0]))])
                                w0_corr_stats = _measure_window_color_stats(seg_f)
                                w0_color_anchor = {
                                    k_st: f0_anchor_stats[k_st] * 0.65 + w0_corr_stats[k_st] * 0.35
                                    for k_st in f0_anchor_stats
                                }
                            else:
                                w0_color_anchor = _measure_window_color_stats(seg_f)
                        except Exception as _ez_diag_err:
                            _ez_diag_warn('decode_and_postprocess_cinema_stream:5282', _ez_diag_err)
                    elif s_idx >= 1 and (not is_cut_seg) and stitched_store.count >= 2:
                        try:
                            seg_rgb = seg_f[:, :, :, :3].float()
                            f_cnt = int(seg_rgb.shape[0])
                            if (stitched_store.h, stitched_store.w) == tuple(int(x) for x in seg_rgb.shape[1:3]) and f_cnt >= 2:
                                n_seam = min(4, int(stitched_store.count), f_cnt)
                                prev_tail_rgb = stitched_store.read_float(stitched_store.count - n_seam, stitched_store.count)[:, :, :, :3]
                                cur_head_rgb = seg_rgb[:n_seam]
                                seam_photo_gap = float((cur_head_rgb.mean(dim=0) - prev_tail_rgb.mean(dim=0)).abs().mean().item())
                                if seam_photo_gap >= 0.180:
                                    w0_color_anchor = _measure_window_color_stats(seg_f)
                                else:
                                    if isinstance(w0_color_anchor, dict):
                                        seg_f = _apply_full_window_drift_lock(seg_f, w0_color_anchor)
                                        seg_rgb = seg_f[:, :, :, :3].float()
                                        cur_head_rgb = seg_rgb[:n_seam]
                                    seam_delta = torch.clamp(
                                        prev_tail_rgb.mean(dim=(0, 1, 2), keepdim=True) - cur_head_rgb.mean(dim=(0, 1, 2), keepdim=True),
                                        -0.045,
                                        0.045,
                                    )
                                    fade_len = min(12, f_cnt)
                                    t_ramp = torch.linspace(0.0, 1.0, steps=fade_len, device=seg_rgb.device, dtype=seg_rgb.dtype).view(fade_len, 1, 1, 1)
                                    cos_decay = 0.5 * (1.0 + torch.cos(math.pi * t_ramp))
                                    seg_f = seg_f.clone()
                                    seg_f[:fade_len, :, :, :3] = torch.clamp(seg_rgb[:fade_len] + seam_delta * cos_decay, 0.0, 1.0).to(dtype=seg_f.dtype)
                        except Exception as _ez_diag_err:
                            _ez_diag_warn('decode_and_postprocess_cinema_stream:5310', _ez_diag_err)
                    seg_ov_px = int(seg_overlaps_08[s_idx]) if (seg_overlaps_08 is not None and 0 <= s_idx < len(seg_overlaps_08)) else (0 if s_idx == 0 else ov_px)
                    decoded_seg_frame_counts.append(int(seg_f.shape[0]))
                    cut_idx = stitched_store.append_seam_segment(seg_f[:, :, :, :3], seg_ov_px, is_hard_cut=is_cut_seg, max_blend_frames=3)
                    if cut_idx >= 0:
                        hard_cut_pair_indices.add(cut_idx)
                seg_f = None
            if audio_win_latents and len(decoded_seg_frame_counts) == len(audio_win_latents):
                audio_win_latents = [(a_lat_i, int(dec_f_i)) for ((a_lat_i, _old_pf_i), dec_f_i) in zip(audio_win_latents, decoded_seg_frame_counts)]
            if stitched_store is not None:
                if target_total_frames > 0 and stitched_store.count > target_total_frames:
                    stitched_store.truncate(target_total_frames)
                frames = stitched_store
            else:
                frames = torch.zeros((0, 512, 512, 3), dtype=torch.float32)
        else:
            frames = _decode_single_vae_chunk(video_vae, samples, tile_sz=tile_sz, aggressive_purge=False, target_pixel_frames=target_total_frames)
            if isinstance(frames, torch.Tensor) and frames.ndim == 4 and int(frames.shape[0]) >= 8 and vault_cont_mode == 'locked_stage_environment':
                try:
                    (frames, _) = _apply_anchor_exposure_drift_guard(frames, continuity_mode=vault_cont_mode)
                except Exception as _ez_diag_err:
                    _ez_diag_warn('decode_and_postprocess_cinema_stream:5331', _ez_diag_err)
        try:
            _bf_n, _, _, _ = _vault_frame_shape(frames)
            if _bf_n >= 6:
                _bf_fps = float(custom_frame_rate or 24.0)
                _bf_outro = _detect_prompt_outro_fade_sec(sampled_video_latent, float(_bf_n) / max(1.0, _bf_fps), extra_meta=vault_metadata)
                _bf_rep = repair_multi_window_black_flash_frames(frames, fps=_bf_fps, outro_fade_sec=_bf_outro)
                if int(_bf_rep.get('repaired_frames', 0) or 0) > 0:
                    print(
                        f"[EZ-VAULT] 🛡️ Black-Frame Seam Guard reparerade {_bf_rep['repaired_frames']} svarta flash-rutor "
                        f"i {_bf_rep['repaired_spans']} fönstergräns(er) utan att röra outro-fade."
                    )
        except Exception as _ez_bf_err:
            _ez_diag_warn('decode_and_postprocess_cinema_stream:black_flash_guard', _ez_bf_err)
        if aggressive_purge:
            _purge_vault_vram_and_ram()
        up_str = str(upscale_model_name or 'None')
        det_str = str(detailer_1x_model_name or 'None')
        is_seedvr2_sel = _is_seedvr2_upscale_selection(up_str)
        is_up_1x = (not is_seedvr2_sel) and up_str != 'None' and (up_str.lower().startswith('1x') or 'skindiff' in up_str.lower() or 'skincontrast' in up_str.lower())
        eff_up_model = up_str if (up_str != 'None' and (is_seedvr2_sel or not is_up_1x or enable_rtx_lanczos_2x)) else 'None'
        eff_1x_model = det_str if det_str != 'None' else (up_str if (is_up_1x and eff_up_model == 'None') else 'None')
        tier_chunk_t = max(2, min(32, int(prof.get('upscale_chunk_t', 8) or 8)))
        if str(prof.get('thermal_protection_mode', '')) == 'cool_quiet_safe':
            tier_chunk_t = min(tier_chunk_t, 4)
        identity_anchor = sampled_video_latent.get('ez_character_identity_anchor') if isinstance(sampled_video_latent, dict) and isinstance(sampled_video_latent.get('ez_character_identity_anchor'), dict) else (sampled_video_latent.get('anatomical_latent_zones') if isinstance(sampled_video_latent, dict) and isinstance(sampled_video_latent.get('anatomical_latent_zones'), dict) else None)
        (n_f_cur, _, _, _) = _vault_frame_shape(frames)
        if n_f_cur > 0:
            if eff_1x_model != 'None':
                prev_f = frames
                frames = _track_store(_apply_real_upscale_model(frames, eff_1x_model, tile_sz=tile_sz, target_scale_cap=1, batch_step=tier_chunk_t, auto_download=bool(auto_download_missing_models)))
                if isinstance(prev_f, _EZVaultFrameStore) and (prev_f is not frames):
                    prev_f.close()
            vault_style_low = str((dock_cfg or {}).get('style_target') or (vault_metadata or {}).get('style_target') or 'realism').strip().lower()
            if enable_frequency_polish and vault_style_low not in ('anime', 'cartoonish', 'original', 'semi-real'):
                eff_pol_op = float(skin_polish_opacity) * 0.45 if eff_1x_model != 'None' else float(skin_polish_opacity)
                frames = _track_store(_apply_vault_frequency_polish(frames, skin_blur_radius, skin_texture_strength, eff_pol_op, dock_cfg=dock_cfg, batch_step=tier_chunk_t, identity_anchor=identity_anchor))
        anatomy_preview = _vault_read_frames_float(frames, 0, 1) if n_f_cur > 0 else torch.zeros((1, 512, 512, 3), dtype=torch.float32)
        if n_f_cur > 0:
            try:
                dev_p = comfy.model_management.get_torch_device() if torch.cuda.is_available() else torch.device('cpu')
                f0_bchw = anatomy_preview[:1].to(device=dev_p, dtype=torch.float32).permute(0, 3, 1, 2).contiguous()
                use_rcnn_kp = bool(isinstance(dock_cfg, dict) and dock_cfg.get('enable_rcnn_keypoints', False))
                z0 = _compute_vault_anatomy_zones(f0_bchw, dock_cfg=dock_cfg, use_keypoint_detector=use_rcnn_kp)
                anatomy_preview = _render_vault_anatomy_preview(f0_bchw, z0)
            except Exception as _ez_diag_err:
                _ez_diag_warn('decode_and_postprocess_cinema_stream:5364', _ez_diag_err)
        seedvr2_meta_info = {}
        seedvr2_applied = False
        if n_f_cur > 0 and is_seedvr2_sel:
            seed_for_vr2 = int((vault_metadata or {}).get('video_sampler_seed') or (sampled_video_latent.get('seed_bus', {}) if isinstance(sampled_video_latent, dict) else {}).get('video_sampler_seed') or 42)
            prev_f = frames
            (frames, seedvr2_meta_info) = _apply_seedvr2_temporal_upscaler(
                frames,
                upscale_model_name=eff_up_model,
                seedvr2_resolution=seedvr2_resolution,
                seedvr2_batch_size=seedvr2_batch_size,
                seedvr2_color_correction=seedvr2_color_correction,
                seedvr2_blocks_to_swap=seedvr2_blocks_to_swap,
                hard_cut_pair_indices=hard_cut_pair_indices,
                tier_profile=prof,
                seed_val=seed_for_vr2,
                auto_download=bool(auto_download_missing_models),
            )
            _track_store(frames)
            if isinstance(prev_f, _EZVaultFrameStore) and (prev_f is not frames):
                prev_f.close()
            seedvr2_applied = True
        out_dir = Path(folder_paths.get_output_directory())
        temp_dir = Path(folder_paths.get_temp_directory())
        temp_dir.mkdir(parents=True, exist_ok=True)
        now_dt = datetime.now()
        ts_str = now_dt.strftime('%Y-%m-%d_%H-%M-%S')
        raw_prefix_expanded = re.sub(r'\[time\(([^)]+)\)\]', lambda m: now_dt.strftime(m.group(1)), str(filename_prefix or 'EZ_Cinematrix'))
        safe_prefix = raw_prefix_expanded.replace('\\', '/').strip('/')
        date_root_folder = _resolve_vault_date_subfolder(out_dir, date_folder_format, now_dt=now_dt)
        prefix_parent = Path(safe_prefix).parent
        if str(prefix_parent) not in ('', '.'):
            rel_parts = [p for p in prefix_parent.parts if p not in ('', '.') and p != date_root_folder.name]
            target_folder = date_root_folder.joinpath(*rel_parts) if rel_parts else date_root_folder
        else:
            target_folder = date_root_folder
        target_folder.mkdir(parents=True, exist_ok=True)
        meta_policy = _resolve_metadata_export_policy(save_metadata, metadata_storage)
        with_meta_folder = target_folder / meta_policy['with_meta_dirname']
        without_meta_folder = target_folder / meta_policy['without_meta_dirname']
        if meta_policy['save_with_meta']:
            with_meta_folder.mkdir(parents=True, exist_ok=True)
        if meta_policy['save_without_meta']:
            without_meta_folder.mkdir(parents=True, exist_ok=True)
        primary_save_folder = with_meta_folder if meta_policy['save_with_meta'] else without_meta_folder
        embed_primary_meta = bool(meta_policy['embed_in_file'])
        stem_name = Path(safe_prefix).name or 'EZ_Cinematrix'
        cont_ext_map = {'mp4': 'mp4', 'mkv': 'mkv', 'mov': 'mov', 'webm': 'webm', 'webp': 'webp'}
        ext = cont_ext_map.get(str(container or 'MP4').lower(), 'mp4')
        if 'webp' in str(codec or '').lower():
            ext = 'webp'
        video_filename = f'{stem_name}_{ts_str}_video.{ext}'
        saved_manifest_path = str(primary_save_folder / video_filename)

        def _save_vault_first_last_frames(f_u8, l_u8, meta_dict: dict, prebuilt_pnginfo=None):
            if f_u8 is None or l_u8 is None:
                return
            if meta_policy['save_with_meta']:
                if meta_policy['embed_in_file']:
                    fl_info = prebuilt_pnginfo
                    if fl_info is None:
                        (fl_info, _) = _prepare_vault_comfy_and_civitai_metadata(
                            meta_dict=meta_dict,
                            hidden_prompt=comfy_prompt,
                            hidden_extra_pnginfo=extra_pnginfo,
                            unique_id=unique_id,
                        )
                    Image.fromarray(f_u8).save(str(with_meta_folder / f'{stem_name}_{ts_str}_first_frame.png'), pnginfo=fl_info)
                    Image.fromarray(l_u8).save(str(with_meta_folder / f'{stem_name}_{ts_str}_last_frame.png'), pnginfo=fl_info)
                else:
                    Image.fromarray(f_u8).save(str(with_meta_folder / f'{stem_name}_{ts_str}_first_frame.png'))
                    Image.fromarray(l_u8).save(str(with_meta_folder / f'{stem_name}_{ts_str}_last_frame.png'))
            if meta_policy['save_without_meta']:
                Image.fromarray(f_u8).save(str(without_meta_folder / f'{stem_name}_{ts_str}_first_frame.png'))
                Image.fromarray(l_u8).save(str(without_meta_folder / f'{stem_name}_{ts_str}_last_frame.png'))
        lat_vmeta = dict(sampled_video_latent.get('ez_vault_metadata', {})) if isinstance(sampled_video_latent, dict) and isinstance(sampled_video_latent.get('ez_vault_metadata'), dict) else {}
        seed_b = dict(sampled_video_latent.get('seed_bus', {})) if isinstance(sampled_video_latent, dict) and isinstance(sampled_video_latent.get('seed_bus'), dict) else {}
        bus_vmeta = dict(vault_metadata) if isinstance(vault_metadata, dict) else {}
        vae_meta_fb = getattr(video_vae, '_ez_video_model_meta', None) or getattr(audio_vae, '_ez_video_model_meta', None) or {}
        merged_meta = {**(vae_meta_fb if isinstance(vae_meta_fb, dict) else {}), **seed_b, **lat_vmeta, **bus_vmeta}
        kf_sub_meta = dict(merged_meta.get('krea2_saved_metadata', {})) if isinstance(merged_meta.get('krea2_saved_metadata'), dict) else {}
        res_vid_unet = str(merged_meta.get('active_video_unet') or merged_meta.get('video_unet_fl2va') or kf_sub_meta.get('active_video_unet') or kf_sub_meta.get('video_unet_fl2va') or '')
        if not res_vid_unet:
            try:
                from .engine_ez_04_cinematrix_krea2_sampler import _resolve_pipeline_video_model_metadata
                fb_vm = _resolve_pipeline_video_model_metadata(merged_meta)
                for fbk, fbv in fb_vm.items():
                    if fbv and not merged_meta.get(fbk):
                        merged_meta[fbk] = fbv
                res_vid_unet = str(merged_meta.get('active_video_unet') or merged_meta.get('video_unet_fl2va') or '')
            except Exception as _ez_diag_err:
                _ez_diag_warn('decode_and_postprocess_cinema_stream:5455', _ez_diag_err)
        if kf_sub_meta and res_vid_unet and not kf_sub_meta.get('active_video_unet'):
            kf_sub_meta['video_model'] = res_vid_unet
            kf_sub_meta['active_video_unet'] = res_vid_unet
            kf_sub_meta['video_unet_fl2va'] = str(merged_meta.get('video_unet_fl2va') or res_vid_unet)
            kf_sub_meta['active_video_loras'] = merged_meta.get('active_video_loras', [])
        (cur_n, cur_h, cur_w, _) = _vault_frame_shape(frames)
        mult_s = str(rife_multiplier or '2x').lower()
        planned_mult = (4 if '4' in mult_s else 3 if '3' in mult_s else 2) if (enable_2x_frame_interpolation and cur_n >= 2 and float(rife_strength) > 0.001) else 1
        n_after_rife = ((cur_n - 1) * planned_mult + 1) if planned_mult > 1 else cur_n
        n_final_planned = (n_after_rife + max(0, n_after_rife - 2)) if (pingpong and n_after_rife > 2) else n_after_rife
        est_out_scale = 2 if ((not seedvr2_applied) and (eff_up_model != 'None' or enable_rtx_lanczos_2x)) else 1
        est_final_bytes = int(n_final_planned) * int(cur_h * est_out_scale) * int(cur_w * est_out_scale) * 12
        use_fused_stream_encode = bool(
            save_frames_to_disk
            and ext != 'webp'
            and cur_n > 0
            and (getattr(frames, 'is_disk_backed', False) or est_final_bytes > 1_100_000_000)
            and (planned_mult > 1 or est_out_scale > 1 or (pingpong and n_after_rife > 2))
        )
        ui_images = []
        synced_audio_out = None
        if use_fused_stream_encode:
            temp_wav = temp_dir / f'ez_audio_{ts_str}.wav'
            has_wav = False
            is_muted = str(audio_codec).lower() == 'mute'
            pre_dur_sec = float(n_final_planned) / max(1.0, float(frame_rate) * float(planned_mult))
            outro_fade_s_08 = _detect_prompt_outro_fade_sec(sampled_video_latent, pre_dur_sec, extra_meta=merged_meta)
            if not is_muted:
                has_wav = _prepare_vault_mux_audio_wav(
                    sampled_video_latent=sampled_video_latent,
                    audio_vae=audio_vae,
                    audio_latent=audio_latent,
                    audio_win_latents=audio_win_latents,
                    overlap_t=overlap_t,
                    temp_wav=temp_wav,
                    vid_dur_sec=pre_dur_sec,
                    native_fps=float(frame_rate),
                    audio_codec=audio_codec,
                    outro_fade_sec=outro_fade_s_08,
                    cinema_audio_profile=cinema_audio_profile,
                    cinema_room_mix=cinema_room_mix,
                    vault_metadata=merged_meta,
                )
                if aggressive_purge:
                    _purge_vault_vram_and_ram()
            spandrel_bundle = (None, None, None, 1, '')
            if (not seedvr2_applied) and eff_up_model != 'None':
                try:
                    spandrel_bundle = _load_vault_spandrel_upscaler(eff_up_model, auto_download=bool(auto_download_missing_models))
                except Exception as sp_load_err:
                    print(f'[EZ-VAULT] Upscaler fallback notice ({eff_up_model}): {sp_load_err}')
                    spandrel_bundle = (None, None, None, 1, '')
            final_fps = float(frame_rate) * float(planned_mult)
            actual_scale = 2 if (spandrel_bundle[0] is not None or ((not seedvr2_applied) and enable_rtx_lanczos_2x and eff_up_model == 'None')) else 1
            fh_px = int(cur_h * actual_scale)
            fw_px = int(cur_w * actual_scale)
            full_vault_meta = {
                'generator': 'EZ Cinematrix Studio v2.6 // Node [08] Cinema Vault',
                'timestamp': now_dt.strftime('%Y-%m-%d %H:%M:%S'),
                'video_filename': video_filename,
                'date_folder_format': str(date_folder_format),
                'resolution': f'{fw_px}x{fh_px}',
                'frames': int(n_final_planned),
                'native_fps': round(float(frame_rate), 3),
                'final_fps': round(float(final_fps), 3),
                'codec': str(codec),
                'container': str(ext).upper(),
                'bit_depth': str(bit_depth),
                'quality_crf': int(quality),
                'audio_codec': str(audio_codec),
                'audio_bitrate': str(audio_bitrate),
                'video_model': res_vid_unet,
                'active_video_unet': res_vid_unet,
                'video_unet_fl2va': str(merged_meta.get('video_unet_fl2va') or res_vid_unet),
                'video_unet_ref2va': str(merged_meta.get('video_unet_ref2va', '')),
                'video_clip_name': str(merged_meta.get('video_clip_name', '')),
                'video_vae_name': str(merged_meta.get('video_vae_name', '')),
                'audio_vae_name': str(merged_meta.get('audio_vae_name', '')),
                'active_video_loras': merged_meta.get('active_video_loras', []),
                'video_turbo_lora': str(merged_meta.get('video_turbo_lora', '')),
                'shift_video': float(merged_meta.get('shift_video', 0.0) or 0.0),
                'shift_audio': float(merged_meta.get('shift_audio', 0.0) or 0.0),
                'active_image_unet': str(merged_meta.get('active_image_unet') or kf_sub_meta.get('active_image_unet') or ''),
                'active_style_loras': merged_meta.get('active_style_loras') if merged_meta.get('active_style_loras') else kf_sub_meta.get('active_style_loras', []),
                'upscale_model_name': str(upscale_model_name),
                'seedvr2_active': bool(seedvr2_meta_info.get('seedvr2_active', False)),
                'seedvr2_model': str(seedvr2_meta_info.get('seedvr2_model', '')),
                'seedvr2_resolution': int(seedvr2_meta_info.get('seedvr2_resolution', 0) or 0),
                'seedvr2_batch_size': int(seedvr2_meta_info.get('seedvr2_batch_size', 0) or 0),
                'seedvr2_color_correction': str(seedvr2_meta_info.get('seedvr2_color_correction', '')),
                'seedvr2_blocks_to_swap': int(seedvr2_meta_info.get('seedvr2_blocks_to_swap', 0) or 0),
                'detailer_1x_model_name': str(detailer_1x_model_name),
                'enable_2x_frame_interpolation': bool(enable_2x_frame_interpolation),
                'rife_model': str(rife_model),
                'rife_multiplier': str(rife_multiplier),
                'rife_strength': round(float(rife_strength), 3),
                'enable_rtx_lanczos_2x': bool(enable_rtx_lanczos_2x),
                'enable_frequency_polish': bool(enable_frequency_polish),
                'pingpong': bool(pingpong),
                'style_target': str(merged_meta.get('style_target', '')),
                'subject_1_age': str(merged_meta.get('subject_1_age', '')),
                'canvas_seed': int(merged_meta.get('canvas_seed', 0) or 0),
                'qwenvl_seed': int(merged_meta.get('qwenvl_seed', 0) or 0),
                'image_sampler_seed': int(merged_meta.get('image_sampler_seed', 0) or 0),
                'video_sampler_seed': int(merged_meta.get('video_sampler_seed', 0) or 0),
                'video_steps': int(merged_meta.get('video_steps', 0) or 0),
                'video_cfg': float(merged_meta.get('video_cfg', 0.0) or 0.0),
                'video_nag_enabled': bool(merged_meta.get('video_nag_enabled', False)),
                'video_nag_scale': float(merged_meta.get('video_nag_scale', 3.0) or 3.0),
                'video_nag_tau': float(merged_meta.get('video_nag_tau', 2.5) or 2.5),
                'video_nag_alpha': float(merged_meta.get('video_nag_alpha', 0.25) or 0.25),
                'video_sampler_name': str(merged_meta.get('video_sampler_name', '')),
                'video_scheduler': str(merged_meta.get('video_scheduler', '')),
                'video_denoise': float(merged_meta.get('video_denoise', 1.0) or 1.0),
                'krea2_image_prompt': str(merged_meta.get('krea2_image_prompt', '')),
                'h3_video_timeline_prompt': str(merged_meta.get('h3_video_timeline_prompt', '')),
                'image_negative_prompt': str(merged_meta.get('image_negative_prompt') or kf_sub_meta.get('image_negative_prompt') or ''),
                'video_negative_prompt': str(merged_meta.get('video_negative_prompt') or merged_meta.get('adaptive_negative_prompt') or ''),
                'adaptive_negative_prompt': str(merged_meta.get('adaptive_negative_prompt', '')),
                'krea2_saved_metadata': kf_sub_meta,
            }
            vault_pnginfo_s = None
            vault_ffmeta_payload_s = full_vault_meta
            if meta_policy['save_with_meta']:
                (vault_pnginfo_s, vault_bundle_s) = _prepare_vault_comfy_and_civitai_metadata(
                    meta_dict=full_vault_meta,
                    hidden_prompt=comfy_prompt,
                    hidden_extra_pnginfo=extra_pnginfo,
                    unique_id=unique_id,
                )
                if embed_primary_meta:
                    vault_ffmeta_payload_s = dict(full_vault_meta)
                    vault_ffmeta_payload_s['parameters'] = vault_bundle_s['parameters']
                    vault_ffmeta_payload_s['prompt'] = vault_bundle_s['prompt_graph']
                    if isinstance(vault_bundle_s.get('workflow_graph'), dict):
                        vault_ffmeta_payload_s['workflow'] = vault_bundle_s['workflow_graph']
            (_enc_ok, first_u8, last_u8, out_frames_tensor, final_frame_cnt) = _stream_rife_upscale_and_encode_vault(
                base_frames=frames,
                enable_rife=bool(planned_mult > 1),
                rife_model=rife_model,
                rife_multiplier=rife_multiplier,
                rife_strength=rife_strength,
                hard_cut_pair_indices=hard_cut_pair_indices,
                spandrel_bundle=spandrel_bundle,
                tile_sz=tile_sz,
                upscale_chunk_t=tier_chunk_t,
                enable_rtx_lanczos_2x=bool((not seedvr2_applied) and enable_rtx_lanczos_2x and spandrel_bundle[0] is None),
                pingpong=pingpong,
                final_fps=final_fps,
                output_path=Path(saved_manifest_path),
                codec=codec,
                container=container,
                bit_depth=bit_depth,
                quality=quality,
                audio_wav_path=temp_wav if has_wav else None,
                audio_codec=audio_codec,
                audio_bitrate=audio_bitrate,
                crop_to_audio=crop_to_audio,
                save_metadata=embed_primary_meta,
                metadata_payload=vault_ffmeta_payload_s,
                tier_profile=prof,
                auto_download=bool(auto_download_missing_models),
                outro_fade_sec=outro_fade_s_08,
            )
            full_vault_meta['frames'] = int(final_frame_cnt)
            if save_first_and_last_frame and first_u8 is not None and (last_u8 is not None):
                _save_vault_first_last_frames(first_u8, last_u8, full_vault_meta, prebuilt_pnginfo=vault_pnginfo_s)
            if has_wav and (not is_muted):
                if _verify_media_has_audio_stream(Path(saved_manifest_path)):
                    print(f'[EZ-VAULT-MUX] ✅ Verifierad ljudström muxad i slutfilen: {Path(saved_manifest_path).name}')
                else:
                    print(f'[EZ-VAULT-MUX] ⚠️ VARNING: Slutfilen saknar verifierad ljudström trots aktivt WAV-spår: {Path(saved_manifest_path).name}')
            if has_wav and (not is_muted) and temp_wav.exists():
                synced_audio_out = _wav_file_to_comfy_audio_dict(temp_wav, target_sr=48000)
            if temp_wav.exists():
                try:
                    temp_wav.unlink()
                except Exception:
                    pass
        else:
            final_fps = float(frame_rate)
            if enable_2x_frame_interpolation and cur_n >= 2:
                prev_f = frames
                (frames, interp_mult) = _execute_optical_flow_rife_interpolation(frames, rife_model=rife_model, rife_multiplier=rife_multiplier, rife_strength=rife_strength, hard_cut_pair_indices=hard_cut_pair_indices, tier_profile=prof, auto_download=bool(auto_download_missing_models))
                _track_store(frames)
                if isinstance(prev_f, _EZVaultFrameStore) and (prev_f is not frames):
                    prev_f.close()
                final_fps = final_fps * float(interp_mult)
            (cur_n, _, _, _) = _vault_frame_shape(frames)
            if cur_n > 0 and (not seedvr2_applied):
                if eff_up_model != 'None':
                    prev_f = frames
                    frames = _track_store(_apply_real_upscale_model(frames, eff_up_model, tile_sz=tile_sz, target_scale_cap=2, batch_step=tier_chunk_t, auto_download=bool(auto_download_missing_models)))
                    if isinstance(prev_f, _EZVaultFrameStore) and (prev_f is not frames):
                        prev_f.close()
                elif enable_rtx_lanczos_2x:
                    prev_f = frames
                    frames = _track_store(_apply_edge_directed_lanczos_2x(frames, batch_step=tier_chunk_t, tier_profile=prof))
                    if isinstance(prev_f, _EZVaultFrameStore) and (prev_f is not frames):
                        prev_f.close()
            (cur_n, _, _, _) = _vault_frame_shape(frames)
            if pingpong and cur_n > 2:
                if isinstance(frames, _EZVaultFrameStore):
                    write_p = int(frames.count)
                    rev_hi = cur_n - 1
                    while rev_hi > 1:
                        rev_lo = max(1, rev_hi - 16)
                        rev_chunk = torch.flip(frames.read_float(rev_lo, rev_hi), dims=[0])
                        frames.write_float(write_p, rev_chunk)
                        write_p += int(rev_chunk.shape[0])
                        rev_hi = rev_lo
                else:
                    rev_frames = torch.flip(frames[1:-1], dims=[0])
                    frames = torch.cat([frames, rev_frames], dim=0)
            (final_frame_cnt, fh_px, fw_px, _) = _vault_frame_shape(frames)
            full_vault_meta = {
                'generator': 'EZ Cinematrix Studio v2.6 // Node [08] Cinema Vault',
                'timestamp': now_dt.strftime('%Y-%m-%d %H:%M:%S'),
                'video_filename': video_filename,
                'date_folder_format': str(date_folder_format),
                'resolution': f'{fw_px}x{fh_px}',
                'frames': int(final_frame_cnt),
                'native_fps': round(float(frame_rate), 3),
                'final_fps': round(float(final_fps), 3),
                'codec': str(codec),
                'container': str(ext).upper(),
                'bit_depth': str(bit_depth),
                'quality_crf': int(quality),
                'audio_codec': str(audio_codec),
                'audio_bitrate': str(audio_bitrate),
                'video_model': res_vid_unet,
                'active_video_unet': res_vid_unet,
                'video_unet_fl2va': str(merged_meta.get('video_unet_fl2va') or res_vid_unet),
                'video_unet_ref2va': str(merged_meta.get('video_unet_ref2va', '')),
                'video_clip_name': str(merged_meta.get('video_clip_name', '')),
                'video_vae_name': str(merged_meta.get('video_vae_name', '')),
                'audio_vae_name': str(merged_meta.get('audio_vae_name', '')),
                'active_video_loras': merged_meta.get('active_video_loras', []),
                'video_turbo_lora': str(merged_meta.get('video_turbo_lora', '')),
                'shift_video': float(merged_meta.get('shift_video', 0.0) or 0.0),
                'shift_audio': float(merged_meta.get('shift_audio', 0.0) or 0.0),
                'active_image_unet': str(merged_meta.get('active_image_unet') or kf_sub_meta.get('active_image_unet') or ''),
                'active_style_loras': merged_meta.get('active_style_loras') if merged_meta.get('active_style_loras') else kf_sub_meta.get('active_style_loras', []),
                'upscale_model_name': str(upscale_model_name),
                'seedvr2_active': bool(seedvr2_meta_info.get('seedvr2_active', False)),
                'seedvr2_model': str(seedvr2_meta_info.get('seedvr2_model', '')),
                'seedvr2_resolution': int(seedvr2_meta_info.get('seedvr2_resolution', 0) or 0),
                'seedvr2_batch_size': int(seedvr2_meta_info.get('seedvr2_batch_size', 0) or 0),
                'seedvr2_color_correction': str(seedvr2_meta_info.get('seedvr2_color_correction', '')),
                'seedvr2_blocks_to_swap': int(seedvr2_meta_info.get('seedvr2_blocks_to_swap', 0) or 0),
                'detailer_1x_model_name': str(detailer_1x_model_name),
                'enable_2x_frame_interpolation': bool(enable_2x_frame_interpolation),
                'rife_model': str(rife_model),
                'rife_multiplier': str(rife_multiplier),
                'rife_strength': round(float(rife_strength), 3),
                'enable_rtx_lanczos_2x': bool(enable_rtx_lanczos_2x),
                'enable_frequency_polish': bool(enable_frequency_polish),
                'pingpong': bool(pingpong),
                'style_target': str(merged_meta.get('style_target', '')),
                'subject_1_age': str(merged_meta.get('subject_1_age', '')),
                'canvas_seed': int(merged_meta.get('canvas_seed', 0) or 0),
                'qwenvl_seed': int(merged_meta.get('qwenvl_seed', 0) or 0),
                'image_sampler_seed': int(merged_meta.get('image_sampler_seed', 0) or 0),
                'video_sampler_seed': int(merged_meta.get('video_sampler_seed', 0) or 0),
                'video_steps': int(merged_meta.get('video_steps', 0) or 0),
                'video_cfg': float(merged_meta.get('video_cfg', 0.0) or 0.0),
                'video_nag_enabled': bool(merged_meta.get('video_nag_enabled', False)),
                'video_nag_scale': float(merged_meta.get('video_nag_scale', 3.0) or 3.0),
                'video_nag_tau': float(merged_meta.get('video_nag_tau', 2.5) or 2.5),
                'video_nag_alpha': float(merged_meta.get('video_nag_alpha', 0.25) or 0.25),
                'video_sampler_name': str(merged_meta.get('video_sampler_name', '')),
                'video_scheduler': str(merged_meta.get('video_scheduler', '')),
                'video_denoise': float(merged_meta.get('video_denoise', 1.0) or 1.0),
                'krea2_image_prompt': str(merged_meta.get('krea2_image_prompt', '')),
                'h3_video_timeline_prompt': str(merged_meta.get('h3_video_timeline_prompt', '')),
                'image_negative_prompt': str(merged_meta.get('image_negative_prompt') or kf_sub_meta.get('image_negative_prompt') or ''),
                'video_negative_prompt': str(merged_meta.get('video_negative_prompt') or merged_meta.get('adaptive_negative_prompt') or ''),
                'adaptive_negative_prompt': str(merged_meta.get('adaptive_negative_prompt', '')),
                'krea2_saved_metadata': kf_sub_meta,
            }
            vault_pnginfo_ns = None
            vault_bundle_ns = None
            vault_ffmeta_payload_ns = full_vault_meta
            if meta_policy['save_with_meta']:
                (vault_pnginfo_ns, vault_bundle_ns) = _prepare_vault_comfy_and_civitai_metadata(
                    meta_dict=full_vault_meta,
                    hidden_prompt=comfy_prompt,
                    hidden_extra_pnginfo=extra_pnginfo,
                    unique_id=unique_id,
                )
                if embed_primary_meta:
                    vault_ffmeta_payload_ns = dict(full_vault_meta)
                    vault_ffmeta_payload_ns['parameters'] = vault_bundle_ns['parameters']
                    vault_ffmeta_payload_ns['prompt'] = vault_bundle_ns['prompt_graph']
                    if isinstance(vault_bundle_ns.get('workflow_graph'), dict):
                        vault_ffmeta_payload_ns['workflow'] = vault_bundle_ns['workflow_graph']
            if save_frames_to_disk and final_frame_cnt > 0:
                if save_first_and_last_frame:
                    if isinstance(frames, _EZVaultFrameStore):
                        first_u8 = frames.read_u8_numpy(0, 1)[0]
                        last_u8 = frames.read_u8_numpy(final_frame_cnt - 1, final_frame_cnt)[0]
                    else:
                        first_u8 = (frames[0] * 255.0).clamp(0.0, 255.0).to(torch.uint8).numpy()
                        last_u8 = (frames[-1] * 255.0).clamp(0.0, 255.0).to(torch.uint8).numpy()
                    _save_vault_first_last_frames(first_u8, last_u8, full_vault_meta, prebuilt_pnginfo=vault_pnginfo_ns)
                vid_dur_sec_ns = float(final_frame_cnt) / max(1.0, float(final_fps))
                outro_fade_s_ns = _detect_prompt_outro_fade_sec(sampled_video_latent, vid_dur_sec_ns, extra_meta=merged_meta)
                if outro_fade_s_ns > 0.05 and final_frame_cnt >= 8:
                    fade_f_ns = min(final_frame_cnt // 2, max(4, int(round(outro_fade_s_ns * max(1.0, float(final_fps))))))
                    fade_st_ns = max(0, final_frame_cnt - fade_f_ns)
                    denom_ns = float(max(1, fade_f_ns - 1))
                    if isinstance(frames, _EZVaultFrameStore):
                        for fi_ns in range(fade_st_ns, final_frame_cnt, 16):
                            fe_ns = min(final_frame_cnt, fi_ns + 16)
                            f_chunk = frames.read_float(fi_ns, fe_ns).clone()
                            for k_ns in range(fe_ns - fi_ns):
                                p_ns = float((fi_ns + k_ns) - fade_st_ns) / denom_ns
                                g_ns = 0.5 * (1.0 + math.cos(math.pi * min(1.0, max(0.0, p_ns))))
                                f_chunk[k_ns] = f_chunk[k_ns] * g_ns
                            frames.write_float(fi_ns, f_chunk)
                    elif isinstance(frames, torch.Tensor):
                        frames = frames.clone()
                        for g_ns_i in range(fade_st_ns, final_frame_cnt):
                            p_ns = float(g_ns_i - fade_st_ns) / denom_ns
                            g_ns = 0.5 * (1.0 + math.cos(math.pi * min(1.0, max(0.0, p_ns))))
                            frames[g_ns_i] = frames[g_ns_i] * g_ns
                if ext == 'webp':
                    webp_q = max(15, min(98, 100 - int(quality) * 2))

                    def _frame_to_pil(idx_val: int):
                        if isinstance(frames, _EZVaultFrameStore):
                            return Image.fromarray(frames.read_u8_numpy(idx_val, idx_val + 1)[0])
                        return Image.fromarray((frames[idx_val] * 255.0).clamp(0.0, 255.0).to(torch.uint8).numpy())

                    if io_workers > 1 and final_frame_cnt >= 8 and (not isinstance(frames, _EZVaultFrameStore)):
                        with ThreadPoolExecutor(max_workers=io_workers) as pool:
                            pil_frames = list(pool.map(_frame_to_pil, range(final_frame_cnt)))
                    else:
                        pil_frames = [_frame_to_pil(i) for i in range(final_frame_cnt)]
                    duration_ms = max(10, int(round(1000.0 / max(1.0, final_fps))))
                    if embed_primary_meta and isinstance(vault_bundle_ns, dict):
                        webp_exif = pil_frames[0].getexif()
                        webp_exif[271] = 'Prompt:' + json.dumps(vault_bundle_ns['prompt_graph'], ensure_ascii=False)
                        if isinstance(vault_bundle_ns.get('workflow_graph'), dict):
                            webp_exif[270] = 'Workflow:' + json.dumps(vault_bundle_ns['workflow_graph'], ensure_ascii=False)
                        pil_frames[0].save(saved_manifest_path, save_all=True, append_images=pil_frames[1:], duration=duration_ms, loop=0, quality=webp_q, exif=webp_exif)
                    else:
                        pil_frames[0].save(saved_manifest_path, save_all=True, append_images=pil_frames[1:], duration=duration_ms, loop=0, quality=webp_q)
                else:
                    temp_wav = temp_dir / f'ez_audio_{ts_str}.wav'
                    vid_dur_sec = vid_dur_sec_ns
                    is_muted = str(audio_codec).lower() == 'mute'
                    has_wav = _prepare_vault_mux_audio_wav(
                        sampled_video_latent=sampled_video_latent,
                        audio_vae=audio_vae,
                        audio_latent=audio_latent,
                        audio_win_latents=audio_win_latents,
                        overlap_t=overlap_t,
                        temp_wav=temp_wav,
                        vid_dur_sec=vid_dur_sec,
                        native_fps=float(frame_rate),
                        audio_codec=audio_codec,
                        outro_fade_sec=outro_fade_s_ns,
                        cinema_audio_profile=cinema_audio_profile,
                        cinema_room_mix=cinema_room_mix,
                        vault_metadata=merged_meta,
                    )
                    _encode_video_with_ffmpeg(frames_bhwc=frames, fps=final_fps, output_path=Path(saved_manifest_path), codec=codec, container=container, bit_depth=bit_depth, quality=quality, audio_wav_path=temp_wav if has_wav else None, audio_codec=audio_codec, audio_bitrate=audio_bitrate, crop_to_audio=crop_to_audio, save_metadata=embed_primary_meta, metadata_payload=vault_ffmeta_payload_ns)
                    if has_wav and (not is_muted):
                        if _verify_media_has_audio_stream(Path(saved_manifest_path)):
                            print(f'[EZ-VAULT-MUX] ✅ Verifierad ljudström muxad i slutfilen: {Path(saved_manifest_path).name}')
                        else:
                            print(f'[EZ-VAULT-MUX] ⚠️ VARNING: Slutfilen saknar verifierad ljudström trots aktivt WAV-spår: {Path(saved_manifest_path).name}')
                    if has_wav and (not is_muted) and temp_wav.exists():
                        synced_audio_out = _wav_file_to_comfy_audio_dict(temp_wav, target_sr=48000)
                    if temp_wav.exists():
                        try:
                            temp_wav.unlink()
                        except Exception:
                            pass
            max_ret_b = 900_000_000 if save_frames_to_disk else 3_200_000_000
            if isinstance(frames, _EZVaultFrameStore):
                out_frames_tensor = frames.to_output_tensor(max_return_bytes=max_ret_b)
            elif isinstance(frames, torch.Tensor) and frames.ndim == 4 and (int(frames.numel()) * 4 > max_ret_b):
                idx_sub = np.linspace(0, max(0, int(frames.shape[0]) - 1), num=min(int(frames.shape[0]), 48), dtype=np.int64).tolist()
                out_frames_tensor = frames[idx_sub, :, :, :3].contiguous()
            else:
                out_frames_tensor = frames
        if save_frames_to_disk and final_frame_cnt > 0:
            stray_webp = target_folder / f'{stem_name}_{ts_str}_video.webp'
            if ext != 'webp' and stray_webp.exists():
                try:
                    stray_webp.unlink()
                except Exception:
                    pass
            for stale_tmp in temp_dir.glob('ez_live_stream_*.webp'):
                try:
                    stale_tmp.unlink()
                except Exception:
                    pass
            if meta_policy['save_with_meta']:
                if meta_policy['write_txt_sidecar']:
                    try:
                        sidecar_txt = with_meta_folder / f'{stem_name}_{ts_str}_video.txt'
                        sidecar_txt.write_text(_format_metadata_as_text(full_vault_meta), encoding='utf-8')
                    except Exception as _ez_diag_err:
                        _ez_diag_warn('decode_and_postprocess_cinema_stream:5862', _ez_diag_err)
                if meta_policy['write_json_sidecar']:
                    try:
                        sidecar_json = with_meta_folder / f'{stem_name}_{ts_str}_video.metadata.json'
                        sidecar_json.write_text(json.dumps(full_vault_meta, indent=2, ensure_ascii=False), encoding='utf-8')
                    except Exception as _ez_diag_err:
                        _ez_diag_warn('decode_and_postprocess_cinema_stream:5868', _ez_diag_err)
            if meta_policy['save_with_meta'] and meta_policy['save_without_meta']:
                try:
                    clean_vid_dst = without_meta_folder / video_filename
                    _strip_video_metadata_stream_copy(Path(saved_manifest_path), clean_vid_dst)
                except Exception as strip_err:
                    print(f'[EZ-VAULT-META] ⚠️ Kunde inte skapa metadatafri kopia: {strip_err}')
            try:
                suno_sidecar_cfg = sampled_video_latent.get('suno_music_studio') if isinstance(sampled_video_latent, dict) and isinstance(sampled_video_latent.get('suno_music_studio'), dict) else {}
                if bool(suno_sidecar_cfg.get('auto_save_lyrics', False)):
                    suno_lyr_txt = str(suno_sidecar_cfg.get('lyrics_or_prompt') or '').strip()
                    suno_mv_txt = str(suno_sidecar_cfg.get('music_video_prompt') or '').strip()
                    if suno_lyr_txt or suno_mv_txt:
                        from .engine_ez_12_cinematrix_suno_music_studio import save_suno_lyrics_document, SUNO_LYRICS_EXPORT_FORMATS
                        vid_out_p = Path(saved_manifest_path)
                        sc_lyr_p = save_suno_lyrics_document(
                            lyrics=suno_lyr_txt,
                            tags=str(suno_sidecar_cfg.get('song_style_tags') or ''),
                            title=str(suno_sidecar_cfg.get('song_title') or vid_out_p.stem),
                            bpm=float(suno_sidecar_cfg.get('bpm') or 0.0),
                            duration_sec=float(suno_sidecar_cfg.get('duration_sec') or 0.0),
                            start_offset_sec=float(suno_sidecar_cfg.get('start_offset_sec') or 0.0),
                            suno_url=str(suno_sidecar_cfg.get('suno_song_url_or_id') or ''),
                            music_video_prompt=suno_mv_txt,
                            export_format=str(suno_sidecar_cfg.get('lyrics_export_format') or SUNO_LYRICS_EXPORT_FORMATS[0]),
                            output_dir=vid_out_p.parent,
                            exact_stem=vid_out_p.stem,
                        )
                        print(f'[EZ-VAULT-LYRICS] 💾 Sparade synkad låttext-sidecar bredvid MP4 -> {sc_lyr_p.name}')
            except Exception as lyr_sc_err:
                print(f'[EZ-VAULT-LYRICS] ⚠️ Kunde inte skriva låttext-sidecar bredvid MP4: {lyr_sc_err}')
            file_mb = round(Path(saved_manifest_path).stat().st_size / (1024.0 * 1024.0), 2) if Path(saved_manifest_path).exists() else 0.0
            rel_sub = primary_save_folder.relative_to(out_dir).as_posix()
            clean_sub = '' if rel_sub == '.' else rel_sub
            anat_png_name = f'EZ_Vault_Anatomy_{ts_str}.png'
            anat_png_path = temp_dir / anat_png_name
            try:
                if isinstance(anatomy_preview, torch.Tensor) and anatomy_preview.ndim == 4 and (anatomy_preview.shape[0] > 0):
                    anat_u8 = (anatomy_preview[0] * 255.0).clamp(0.0, 255.0).to(torch.uint8).numpy()
                    Image.fromarray(anat_u8).save(str(anat_png_path))
            except Exception as _ez_diag_err:
                _ez_diag_warn('decode_and_postprocess_cinema_stream:5909', _ez_diag_err)
            v_meta = {'filename': video_filename, 'subfolder': clean_sub, 'type': 'output', 'preview_webp': '', 'anatomy_png': anat_png_name, 'fps': int(round(final_fps)), 'codec': str(codec), 'container': ext.upper(), 'quality': int(quality), 'size_mb': file_mb, 'frames': int(final_frame_cnt), 'format': ext}
            ui_images.append(v_meta)
            try:
                from server import PromptServer
                if getattr(PromptServer, 'instance', None) is not None:
                    PromptServer.instance.send_sync('ez_cinematrix_vault_ready', v_meta)
            except Exception as _ez_diag_err:
                _ez_diag_warn('decode_and_postprocess_cinema_stream:5917', _ez_diag_err)
        if return_synced_audio and synced_audio_out is None:
            is_muted_ret = str(audio_codec).lower() == 'mute'
            has_direct_aud_ret = isinstance(sampled_video_latent, dict) and isinstance(sampled_video_latent.get('suno_direct_audio'), dict)
            if (not is_muted_ret) and (audio_vae is not None or has_direct_aud_ret) and (audio_latent is not None or audio_win_latents or has_direct_aud_ret):
                ephem_wav = temp_dir / f'ez_sync_audio_{ts_str}.wav'
                try:
                    est_dur_ret = float(max(1, int(final_frame_cnt))) / max(1.0, float(final_fps))
                    outro_ret = _detect_prompt_outro_fade_sec(sampled_video_latent, est_dur_ret, extra_meta=merged_meta)
                    ok_ephem = _prepare_vault_mux_audio_wav(
                        sampled_video_latent=sampled_video_latent,
                        audio_vae=audio_vae,
                        audio_latent=audio_latent,
                        audio_win_latents=audio_win_latents,
                        overlap_t=overlap_t,
                        temp_wav=ephem_wav,
                        vid_dur_sec=est_dur_ret,
                        native_fps=float(frame_rate),
                        audio_codec=audio_codec,
                        outro_fade_sec=outro_ret,
                        cinema_audio_profile=cinema_audio_profile,
                        cinema_room_mix=cinema_room_mix,
                        vault_metadata=merged_meta,
                    )
                    if ok_ephem and ephem_wav.exists():
                        synced_audio_out = _wav_file_to_comfy_audio_dict(ephem_wav, target_sr=48000)
                except Exception:
                    synced_audio_out = None
                finally:
                    if ephem_wav.exists():
                        try:
                            ephem_wav.unlink()
                        except Exception:
                            pass
            if synced_audio_out is None:
                synced_audio_out = _build_silent_comfy_audio_dict(48000)
        if aggressive_purge or not bool(prof.get('persistent_vram_weights', False)):
            comfy.model_management.soft_empty_cache()
            gc.collect()
        if return_synced_audio:
            return (out_frames_tensor, final_fps, saved_manifest_path, ui_images, anatomy_preview, synced_audio_out)
        return (out_frames_tensor, final_fps, saved_manifest_path, ui_images, anatomy_preview)
    finally:
        for st_item in active_stores:
            try:
                st_item.close()
            except Exception:
                pass
