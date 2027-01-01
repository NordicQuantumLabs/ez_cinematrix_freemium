# -*- coding: utf-8 -*-

import os
import re
import math
import threading
from pathlib import Path
import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image, ImageOps, ImageDraw
import folder_paths
import comfy.utils
import comfy.model_management
from .engine_ez_04_cinematrix_krea2_sampler import (
    _gaussian_blur_2d,
    _capsule_sdf_2d,
    _detect_skeletal_keypoints_rcnn,
    _compute_neural_anatomy_zones,
)

SLOT1_FOCUS_MODES = [
    'InLoop_Latent_Structure + KeypointRCNN_17J (Optimal Hybrid)',
    'KeypointRCNN_17Joint + Sobel_Canny + DoG_Lineart (Pose & Structural Lock)',
    'Region_Inpaint_Masked + Feather_Outpaint (Masked Inpainting)',
    'Temporal_Motion_And_Expression_Lock (Pose & Micro-Expression Guide)',
    'Foreground_MaskRCNN_BiRefNet_Or_PNG_Alpha (Subject Matte)',
]

SLOT1_INPAINT_MODES = [
    'Disabled_Full_Canvas',
    'Auto_Alpha_Or_Subject_Mask',
    'Keep_Subject_Inpaint_Background',
    'Inpaint_Subject_Keep_Background',
    'Center_Box_Inpaint',
]

SLOT2_FOCUS_MODES = [
    'ReActor_InSwapper_ONNX + Krea2_ADetailer_Face_Pass (Optimal Zero-Ghost Identity)',
    'Strict_FaceID_Swap + LAB_Skin_Tone_Harmony (Identity & Chrominance Lock)',
    'Krea2_ADetailer_Anatomy_And_Eyes_Refiner (High-Freq Facial Detailer)',
    'Dual_Subject_SideBySide_Interaction (Two-Person VLM Scene Guide)',
]

SLOT3_FOCUS_MODES = [
    'Qwen3VL_Garment_And_Material_Transfer (Pure VLM Outfit Guide — Zero Collage)',
    'Qwen3VL_Silhouette_And_Tailoring_Guide (Prompt-Guided Fit & Cut)',
    'Qwen3VL_Fabric_Weave_And_Color_Palette (Material & Pattern Guide)',
    'Qwen3VL_Accessory_And_Armor_Detail_Guide (Hardware & Trim Guide)',
]

SLOT4_FOCUS_MODES = [
    'DepthAnything_MiDaS_Or_Geometric_Depth + VLM_Scene_Guide (Optimal Hybrid)',
    'Structural_Scene_Depth_Lock (DepthAnything/MiDaS Node if Installed)',
    'Environment_Lighting_And_Atmosphere_Guide (Ambient Relight & Sky)',
    'Static_Stage_Architecture_Guide (Consistent Background Framing)',
]

_MASKRCNN_FG_CACHE = {'loaded': False, 'model': None}

SLOT5_FOCUS_MODES = [
    'Latent_3DVAE_Motion_Capture + RCNN_Centroid_Align (Optimal MoCap)',
    'Full_Body_Choreography_And_Camera_Trajectory (Strict Motion Lock)',
    'Facial_And_Vocal_Micro_Articulation (Lip-Sync & Head Motion)',
    'Extract_Keyframe_From_First_Video_Frame_Only (Static Pose Seed)',
    'VLM_Action_And_Event_To_Prompt_Only (Pure Prompt Motion & Events — Zero Latent Bleed)',
    'Hybrid_VLM_Event_Prompt + Gentle_Latent_Pulse (Prompt Story + Soft Timing)',
    'Action_Only_Choreography_Override (Strict Actions Only — Ignore Ref Video Clothes/Appearance)',
]

OMNI_PASSTHROUGH_SPEC = 'v41_pure_reference_passthrough__v49_zero_hardcode_3d_pose_bridge__v57_tonal_skeletal_fusion__v130_action_only_multiframe__v142_sharp_per_window_slot5_keyframes__v174_zero_collage_clean_multiref'

SLOT5_DURATION_MODES = [
    'follow_master_duration (Follow Master Duration [02] / [06] — Auto)',
    'match_full_reference_video (Match Full Reference Video Length)',
    '5-second (5s Reference Clip)',
    '10-second (10s Reference Clip)',
    '15-second (15s Reference Clip)',
    '20-second (20s Reference Clip)',
    '30-second (30s Reference Clip)',
    '45-second (45s Reference Clip)',
    '60-second (60s Reference Clip)',
    '120-second (120s Reference Clip)',
    '180-second (3 min Reference Clip)',
    '240-second (4 min Reference Clip)',
    '300-second (5 min Reference Clip)',
    '600-second (10 min Reference Clip)',
    'custom_seconds (Use Custom Seconds Below)',
]

SLOT5_REF_VIDEO_COMBINE_MODES = [
    'Sequential Montage (Multi-Clip Timeline)',
    'Evenly Distributed Keyframe Acts (Style & Motion Cuts)',
    'Loop / Extend Across Master Duration',
]

TARGET_FORMAT_MODES = [
    'auto_match_reference (Auto Format — Follow Slot 1 / Ref Image)',
    'auto_match_slot5_video (Auto Format — Follow Slot 5 Video)',
    'manual_target_dimensions (Manual — Use target_width × target_height)',
]


def resolve_slot5_target_duration_seconds(slot5_duration_mode: str = '', slot5_duration_seconds: float = 0.0, bus_duration_sec: float = 0.0) -> tuple:
    raw_mode_str = str(slot5_duration_mode or '').strip().lower()
    mode_low = raw_mode_str or SLOT5_DURATION_MODES[0].strip().lower()
    raw_sec = float(slot5_duration_seconds or 0.0)
    if math.isclose(raw_sec, 97.0) and not mode_low.startswith('custom_seconds'):
        raw_sec = 0.0
    if mode_low.startswith('match_full'):
        return (0.0, False, True)
    m_num = re.match(r'^(\d+(?:\.\d+)?)\s*-\s*second', mode_low)
    if m_num:
        return (max(1.0, float(m_num.group(1))), False, False)
    if mode_low.startswith('custom_seconds'):
        return (max(1.0, raw_sec if raw_sec > 0.5 else (float(bus_duration_sec) if float(bus_duration_sec or 0.0) > 0.5 else 20.0)), False, False)
    if mode_low.startswith('follow_master'):
        return (max(0.0, float(bus_duration_sec or 0.0)), True, False)
    if not raw_mode_str and raw_sec > 0.5:
        return (raw_sec, False, False)
    return (max(0.0, float(bus_duration_sec or 0.0)), True, False)


def list_comfy_input_images(include_none: bool = True):
    register_omni_reference_promptserver_routes()
    img_exts = ('.png', '.jpg', '.jpeg', '.webp', '.bmp', '.gif')
    files = []
    seen = set()
    try:
        in_dir = folder_paths.get_input_directory()
        for (root, dirs, fnames) in os.walk(in_dir):
            dirs[:] = [d for d in dirs if not d.startswith('.') and d.lower() not in ('3d', '__pycache__')]
            for fname in fnames:
                if fname.lower().endswith(img_exts):
                    rel_p = os.path.relpath(os.path.join(root, fname), in_dir).replace('\\', '/')
                    if rel_p not in seen:
                        seen.add(rel_p)
                        files.append(rel_p)
    except Exception:
        files = []
    sorted_files = sorted(files)
    if include_none:
        return ['None'] + sorted_files
    return sorted_files if sorted_files else ['None']


def _ensure_unlimited_comfy_upload_size():
    try:
        import server
        ps = getattr(server, 'PromptServer', None)
        inst = getattr(ps, 'instance', None) if ps is not None else None
        app_obj = getattr(inst, 'app', None) if inst is not None else None
        if app_obj is not None:
            ten_gb = 10 * 1024 * 1024 * 1024
            if int(getattr(app_obj, '_client_max_size', 0) or 0) < ten_gb:
                app_obj._client_max_size = ten_gb
    except Exception:
        pass


_EZ_MEDIA_HEADER_DIM_CACHE = {}
_EZ_THUMB_IMAGE_EXTS = ('.png', '.jpg', '.jpeg', '.webp', '.bmp', '.gif')
_EZ_THUMB_VIDEO_EXTS = ('.mp4', '.mkv', '.mov', '.webm', '.avi')
_EZ_THUMB_ALLOWED_EXTS = _EZ_THUMB_IMAGE_EXTS + _EZ_THUMB_VIDEO_EXTS
_EZ_MEDIA_THUMB_EXECUTOR = None


def _get_media_thumb_executor():
    global _EZ_MEDIA_THUMB_EXECUTOR
    if _EZ_MEDIA_THUMB_EXECUTOR is None:
        from concurrent.futures import ThreadPoolExecutor
        _EZ_MEDIA_THUMB_EXECUTOR = ThreadPoolExecutor(max_workers=4, thread_name_prefix='ez_thumb')
    return _EZ_MEDIA_THUMB_EXECUTOR


def _get_media_thumb_cache_dir() -> str:
    try:
        base_tmp = folder_paths.get_temp_directory()
    except Exception:
        import tempfile
        base_tmp = tempfile.gettempdir()
    c_dir = os.path.join(base_tmp, 'ez_cinematrix_media_thumbs')
    os.makedirs(c_dir, exist_ok=True)
    return c_dir


def resolve_safe_comfy_media_path(filename: str, subfolder: str = '', media_type: str = 'input'):
    raw_name = str(filename or '').strip()
    raw_sub = str(subfolder or '').strip()
    m_type = str(media_type or 'input').strip().lower()
    if m_type not in ('input', 'output', 'temp') or not raw_name:
        return None
    if '\x00' in raw_name or '\x00' in raw_sub:
        return None
    if os.path.isabs(raw_name) or os.path.isabs(raw_sub):
        return None
    norm_sub = raw_sub.replace('\\', '/').strip('/')
    norm_name = raw_name.replace('\\', '/').strip('/')
    if not norm_name or '/' in norm_name:
        return None
    for part in ([p for p in norm_sub.split('/') if p] + [norm_name]):
        if part in ('.', '..'):
            return None
    if not norm_name.lower().endswith(_EZ_THUMB_ALLOWED_EXTS):
        return None
    try:
        if m_type == 'output':
            base_dir = folder_paths.get_output_directory()
        elif m_type == 'temp':
            base_dir = folder_paths.get_temp_directory()
        else:
            base_dir = folder_paths.get_input_directory()
    except Exception:
        return None
    if not base_dir:
        return None
    base_real = os.path.realpath(base_dir)
    cand = os.path.join(base_real, norm_sub, norm_name) if norm_sub else os.path.join(base_real, norm_name)
    cand_real = os.path.realpath(cand)
    if not cand_real.startswith(base_real + os.sep):
        return None
    if not os.path.isfile(cand_real):
        return None
    return cand_real


def _extract_video_first_frame_pil(video_path: str):
    orig_w, orig_h = 0, 0
    # Tier 1: PyAV fast keyframe-only decode (skips non-key frames, ~2-5ms)
    try:
        import av
        with av.open(video_path, options={'threads': '1'}) as container:
            v_streams = [s for s in container.streams if s.type == 'video']
            if v_streams:
                stream = v_streams[0]
                try:
                    stream.codec_context.skip_frame = 'NONKEY'
                except Exception:
                    pass
                for frame in container.decode(stream):
                    orig_w = int(getattr(frame, 'width', 0) or 0)
                    orig_h = int(getattr(frame, 'height', 0) or 0)
                    pil_im = frame.to_image()
                    if pil_im is not None:
                        return (pil_im.convert('RGB'), orig_w, orig_h)
                    break
    except Exception:
        pass
    # Tier 2: OpenCV fallback
    try:
        import cv2
        cap = cv2.VideoCapture(video_path)
        try:
            if cap.isOpened():
                ok, bgr = cap.read()
                if ok and bgr is not None and bgr.size > 0:
                    orig_h, orig_w = int(bgr.shape[0]), int(bgr.shape[1])
                    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
                    return (Image.fromarray(rgb), orig_w, orig_h)
        finally:
            cap.release()
    except Exception:
        pass
    return (None, orig_w, orig_h)


def build_or_load_cached_media_thumbnail(file_path: str, max_size: int = 96, cache_dir: str = None):
    import hashlib
    import io
    real_p = os.path.realpath(str(file_path or ''))
    if not real_p or not os.path.isfile(real_p):
        raise FileNotFoundError('Media file not found')
    sz = max(48, min(256, int(max_size or 96)))
    st = os.stat(real_p)
    sig = (int(st.st_mtime_ns), int(st.st_size))
    c_dir = cache_dir or _get_media_thumb_cache_dir()
    os.makedirs(c_dir, exist_ok=True)
    key_h = hashlib.sha256(f'{real_p}|{sig[0]}|{sig[1]}|{sz}'.encode('utf-8')).hexdigest()[:32]
    webp_p = os.path.join(c_dir, f'{key_h}.webp')
    jpg_p = os.path.join(c_dir, f'{key_h}.jpg')
    dim_p = os.path.join(c_dir, f'{key_h}.dim')
    dim_str = ''
    if os.path.isfile(dim_p):
        try:
            dim_str = open(dim_p, 'r', encoding='utf-8').read().strip()
        except Exception:
            dim_str = ''
    if os.path.isfile(webp_p):
        if dim_str:
            _EZ_MEDIA_HEADER_DIM_CACHE[real_p] = (sig, dim_str)
        return (open(webp_p, 'rb').read(), 'image/webp', dim_str)
    if os.path.isfile(jpg_p):
        if dim_str:
            _EZ_MEDIA_HEADER_DIM_CACHE[real_p] = (sig, dim_str)
        return (open(jpg_p, 'rb').read(), 'image/jpeg', dim_str)

    ext_low = os.path.splitext(real_p)[1].lower()
    pil_im = None
    orig_w, orig_h = 0, 0
    if ext_low in _EZ_THUMB_VIDEO_EXTS:
        pil_im, orig_w, orig_h = _extract_video_first_frame_pil(real_p)
    else:
        with Image.open(real_p) as raw_im:
            try:
                if getattr(raw_im, 'is_animated', False):
                    raw_im.seek(0)
            except Exception:
                pass
            if ext_low in ('.jpg', '.jpeg'):
                try:
                    raw_im.draft('RGB', (sz * 2, sz * 2))
                except Exception:
                    pass
            im_t = ImageOps.exif_transpose(raw_im)
            orig_w, orig_h = im_t.size
            pil_im = im_t.convert('RGB')
    if pil_im is None:
        raise RuntimeError('Unable to decode media frame for thumbnail')
    if orig_w <= 0 or orig_h <= 0:
        orig_w, orig_h = pil_im.size
    dim_str = f'{int(orig_w)}×{int(orig_h)}' if (orig_w > 0 and orig_h > 0) else ''
    resample_alg = getattr(getattr(Image, 'Resampling', Image), 'BILINEAR', Image.BILINEAR)
    pil_im.thumbnail((sz, sz), resample_alg)
    buf = io.BytesIO()
    content_type = 'image/webp'
    out_p = webp_p
    try:
        pil_im.save(buf, format='WEBP', quality=74, method=2)
    except Exception:
        buf = io.BytesIO()
        pil_im.save(buf, format='JPEG', quality=80, optimize=True)
        content_type = 'image/jpeg'
        out_p = jpg_p
    raw_bytes = buf.getvalue()
    tmp_p = f'{out_p}.{os.getpid()}.{threading.get_ident()}.tmp'
    try:
        with open(tmp_p, 'wb') as f_out:
            f_out.write(raw_bytes)
        os.replace(tmp_p, out_p)
        if dim_str:
            tmp_d = f'{dim_p}.{os.getpid()}.{threading.get_ident()}.tmp'
            with open(tmp_d, 'w', encoding='utf-8') as f_dim:
                f_dim.write(dim_str)
            os.replace(tmp_d, dim_p)
    except Exception:
        try:
            if os.path.exists(tmp_p):
                os.remove(tmp_p)
        except Exception:
            pass
    if dim_str:
        if len(_EZ_MEDIA_HEADER_DIM_CACHE) > 2048:
            _EZ_MEDIA_HEADER_DIM_CACHE.clear()
        _EZ_MEDIA_HEADER_DIM_CACHE[real_p] = (sig, dim_str)
    return (raw_bytes, content_type, dim_str)


def _collect_input_image_dimensions_map(image_choices: list, video_choices: list = None) -> dict:
    dims_out = {}
    try:
        in_dir = folder_paths.get_input_directory()
    except Exception:
        in_dir = ''
    try:
        out_dir = folder_paths.get_output_directory()
    except Exception:
        out_dir = ''
    if in_dir:
        for rel_item in (image_choices or []):
            if not rel_item or rel_item == 'None':
                continue
            clean_rel = re.sub(r'\s+\[(input|output|temp)\]$', '', str(rel_item), flags=re.IGNORECASE).strip()
            full_p = os.path.realpath(os.path.join(in_dir, clean_rel))
            if not os.path.isfile(full_p):
                continue
            try:
                st = os.stat(full_p)
                sig = (int(st.st_mtime_ns), int(st.st_size))
                cached = _EZ_MEDIA_HEADER_DIM_CACHE.get(full_p)
                if cached and cached[0] == sig:
                    dims_out[str(rel_item)] = cached[1]
                    continue
                with Image.open(full_p) as im_hdr:
                    w_i, h_i = im_hdr.size
                if int(w_i) > 0 and int(h_i) > 0:
                    d_str = f'{int(w_i)}×{int(h_i)}'
                    if len(_EZ_MEDIA_HEADER_DIM_CACHE) > 2048:
                        _EZ_MEDIA_HEADER_DIM_CACHE.clear()
                    _EZ_MEDIA_HEADER_DIM_CACHE[full_p] = (sig, d_str)
                    dims_out[str(rel_item)] = d_str
            except Exception:
                continue
    for rel_vid in (video_choices or []):
        if not rel_vid or rel_vid == 'None':
            continue
        is_out = str(rel_vid).lower().endswith('[output]')
        base_v = out_dir if is_out else in_dir
        if not base_v:
            continue
        clean_v = re.sub(r'\s+\[(input|output|temp)\]$', '', str(rel_vid), flags=re.IGNORECASE).strip()
        full_v = os.path.realpath(os.path.join(base_v, clean_v))
        cached_v = _EZ_MEDIA_HEADER_DIM_CACHE.get(full_v)
        if cached_v and cached_v[1]:
            dims_out[str(rel_vid)] = cached_v[1]
    return dims_out


def register_omni_reference_promptserver_routes():
    try:
        import asyncio
        from aiohttp import web
        import server
        ps_cls = getattr(server, 'PromptServer', None)
        ps = getattr(ps_cls, 'instance', None) if ps_cls is not None else None
        if ps is None or getattr(ps, '_ez_omni_ref_routes_registered', False):
            return
        ps._ez_omni_ref_routes_registered = True

        async def _ez_omni_media_list(_request):
            imgs = list_comfy_input_images(include_none=True)
            vids = list_comfy_input_videos(include_none=True)
            return web.json_response({
                'status': 'ok',
                'images': imgs,
                'videos': vids,
                'dimensions': _collect_input_image_dimensions_map(imgs, vids),
            })

        async def _ez_omni_media_thumb(request):
            fname = request.query.get('filename', '')
            sub = request.query.get('subfolder', '')
            mtype = request.query.get('type', 'input')
            try:
                req_sz = max(48, min(256, int(request.query.get('size', '96') or 96)))
            except Exception:
                req_sz = 96
            safe_p = resolve_safe_comfy_media_path(fname, sub, mtype)
            if not safe_p:
                return web.Response(status=404, text='Not found')
            try:
                loop = asyncio.get_running_loop()
                raw_bytes, ctype, dim_str = await loop.run_in_executor(
                    _get_media_thumb_executor(),
                    build_or_load_cached_media_thumbnail,
                    safe_p,
                    req_sz,
                )
            except Exception:
                return web.Response(status=422, text='Thumbnail unavailable')
            headers = {
                'Cache-Control': 'public, max-age=86400',
                'X-Content-Type-Options': 'nosniff',
            }
            if dim_str:
                headers['X-EZ-Media-Dim'] = dim_str
            return web.Response(body=raw_bytes, content_type=ctype, headers=headers)

        for prefix in ('/ez_cinematrix/omni_ref', '/api/ez_cinematrix/omni_ref'):
            ps.routes.get(f'{prefix}/media_list')(_ez_omni_media_list)
            ps.routes.get(f'{prefix}/media_thumb')(_ez_omni_media_thumb)
    except Exception:
        pass


_ensure_unlimited_comfy_upload_size()
register_omni_reference_promptserver_routes()


def list_comfy_input_videos(include_none: bool = True):
    _ensure_unlimited_comfy_upload_size()
    vid_exts = ('.mp4', '.mkv', '.webp', '.mov', '.webm', '.avi', '.gif')
    files = []
    seen = set()
    try:
        in_dir = folder_paths.get_input_directory()
        for (root, _dirs, fnames) in os.walk(in_dir):
            for fname in fnames:
                if fname.lower().endswith(vid_exts):
                    rel_p = os.path.relpath(os.path.join(root, fname), in_dir).replace('\\', '/')
                    if rel_p not in seen:
                        seen.add(rel_p)
                        files.append(rel_p)
    except Exception:
        pass
    try:
        out_dir = folder_paths.get_output_directory()
        for (root, _dirs, fnames) in os.walk(out_dir):
            for fname in fnames:
                if fname.lower().endswith(vid_exts):
                    rel_p = os.path.relpath(os.path.join(root, fname), out_dir).replace('\\', '/')
                    tagged = f'{rel_p} [output]'
                    if tagged not in seen:
                        seen.add(tagged)
                        files.append(tagged)
    except Exception:
        pass
    sorted_files = sorted(files)
    if include_none:
        return ['None'] + sorted_files
    return sorted_files if sorted_files else ['None']


def _resolve_slot5_video_filepath(file_choice: str) -> str:
    choice = str(file_choice or '').strip()
    if not choice or choice == 'None':
        return ''
    try:
        vid_path = folder_paths.get_annotated_filepath(choice)
        if vid_path and os.path.isfile(vid_path):
            return vid_path
    except Exception:
        pass
    tag_match = re.search(r'\s+\[(input|output|temp)\]$', choice, flags=re.IGNORECASE)
    clean_rel = choice[:tag_match.start()].strip() if tag_match else choice
    tag_type = tag_match.group(1).lower() if tag_match else 'input'
    search_roots = []
    try:
        if tag_type == 'output':
            search_roots.append(folder_paths.get_output_directory())
        elif tag_type == 'temp':
            search_roots.append(folder_paths.get_temp_directory())
        search_roots.append(folder_paths.get_input_directory())
        search_roots.append(folder_paths.get_output_directory())
    except Exception:
        pass
    for r_dir in search_roots:
        if r_dir:
            cand = os.path.join(r_dir, clean_rel)
            if os.path.isfile(cand):
                return cand
    return choice if os.path.isfile(choice) else ''


def _compute_aspect_preserving_video_dims(orig_w: int, orig_h: int, max_long_edge: int = 768) -> tuple:
    ow = max(16, int(orig_w or 512))
    oh = max(16, int(orig_h or 512))
    cap = max(256, min(1280, int(max_long_edge or 768)))
    long_side = max(ow, oh)
    scale = min(1.0, float(cap) / float(max(1, long_side)))
    out_w = max(64, int(round((float(ow) * scale) / 16.0) * 16))
    out_h = max(64, int(round((float(oh) * scale) / 16.0) * 16))
    return (out_w, out_h)


_SLOT5_META_LOCK = threading.Lock()
_LAST_SLOT5_DECODED_META = {
    'actual_duration_sec': 0.0,
    'source_remaining_sec': 0.0,
    'clip_exhausted': False,
}


def get_last_slot5_decoded_meta() -> dict:
    with _SLOT5_META_LOCK:
        return dict(_LAST_SLOT5_DECODED_META)


def _update_last_slot5_decoded_meta(actual_duration_sec: float, source_remaining_sec: float, clip_exhausted: bool) -> dict:
    payload = {
        'actual_duration_sec': float(actual_duration_sec),
        'source_remaining_sec': float(source_remaining_sec),
        'clip_exhausted': bool(clip_exhausted),
    }
    with _SLOT5_META_LOCK:
        _LAST_SLOT5_DECODED_META.clear()
        _LAST_SLOT5_DECODED_META.update(payload)
        return dict(_LAST_SLOT5_DECODED_META)


def _compute_longform_slot5_frame_budget(span_sec: float, target_w: int = 768, target_h: int = 512) -> tuple:
    dur_s = max(1.0, float(span_sec or 20.0))
    if dur_s <= 100.0:
        cap_f = min(481, max(16, int(round(dur_s * 4.8)) + 1))
    elif dur_s <= 360.0:
        cap_f = min(1200, max(481, int(round(dur_s * 3.0)) + 1))
    else:
        cap_f = min(2400, max(1080, int(round(dur_s * 2.0)) + 1))
    req_edge = max(512, min(1024, max(int(target_w or 768), int(target_h or 512), 768)))
    eff_edge = min(req_edge, 512) if cap_f > 600 else req_edge
    return (int(cap_f), int(eff_edge))


def load_video_frames_from_slot(file_choice: str, opt_video: torch.Tensor = None, max_frames: int = 0, target_w: int = 768, target_h: int = 512, start_offset_sec: float = 0.0, target_duration_sec: float = 0.0):
    offset_s = max(0.0, float(start_offset_sec or 0.0))
    req_dur_s = max(0.0, float(target_duration_sec or 0.0))
    max_full_vid_ceiling_s = 3600.0
    is_auto_req = int(max_frames or 0) <= 0 or int(max_frames) == 97
    if is_auto_req:
        eff_cap_init, max_long_edge = _compute_longform_slot5_frame_budget(req_dur_s if req_dur_s > 0.5 else 20.0, target_w, target_h)
        eff_cap_init = max(97, eff_cap_init)
    else:
        eff_cap_init = max(2, min(2400, int(max_frames)))
        req_edge = max(512, min(1024, max(int(target_w or 768), int(target_h or 512), 768)))
        max_long_edge = min(req_edge, 512) if eff_cap_init > 600 else req_edge
    _update_last_slot5_decoded_meta(0.0, 0.0, False)
    if isinstance(opt_video, torch.Tensor) and opt_video.ndim == 4 and int(opt_video.shape[0]) >= 2 and float(opt_video.detach().abs().max().item()) > 1e-04:
        v = torch.clamp(opt_video.detach().cpu().float()[:, :, :, :3], 0.0, 1.0)
        if offset_s > 0.0:
            skip_n = min(max(0, int(v.shape[0]) - 2), int(round(offset_s * 24.0)))
            v = v[skip_n:]
        avail_opt_s = max(0.08, float(v.shape[0]) / 24.0)
        if req_dur_s > 0.5:
            keep_n = max(2, int(round(req_dur_s * 24.0)))
            v = v[:keep_n]
        actual_opt_s = round(min(avail_opt_s, req_dur_s) if req_dur_s > 0.5 else avail_opt_s, 3)
        _update_last_slot5_decoded_meta(
            actual_opt_s,
            round(avail_opt_s, 3),
            bool(req_dur_s > 0.5 and avail_opt_s + 0.20 < req_dur_s),
        )
        if is_auto_req:
            auto_cap_v, max_long_edge = _compute_longform_slot5_frame_budget(actual_opt_s, target_w, target_h)
            cap_v = min(auto_cap_v, max(25, int(v.shape[0])))
        else:
            cap_v = eff_cap_init
        if int(v.shape[0]) > int(cap_v):
            idx = torch.linspace(0, int(v.shape[0]) - 1, steps=int(cap_v)).long()
            v = v.index_select(0, idx)
        vh_in, vw_in = int(v.shape[1]), int(v.shape[2])
        vw_out, vh_out = _compute_aspect_preserving_video_dims(vw_in, vh_in, max_long_edge=max_long_edge)
        if (vh_in, vw_in) != (vh_out, vw_out):
            v = F.interpolate(v.permute(0, 3, 1, 2), size=(vh_out, vw_out), mode='bilinear', align_corners=False).permute(0, 2, 3, 1).contiguous()
        return torch.clamp(v, 0.0, 1.0), ''
    vid_path = _resolve_slot5_video_filepath(file_choice)
    if not vid_path or not os.path.isfile(vid_path):
        return None, ''
    try:
        frames_rgb = []
        cap_lim = eff_cap_init
        measured_actual_s = 0.0
        measured_avail_s = 0.0
        try:
            import av
            with av.open(vid_path) as container:
                v_stream = next((s for s in container.streams if s.type == 'video'), None)
                if v_stream is not None:
                    v_stream.thread_type = 'AUTO'
                    fps_est = float(getattr(v_stream, 'average_rate', None) or getattr(v_stream, 'base_rate', None) or 24.0)
                    vid_dur_s = float(v_stream.duration * v_stream.time_base) if (v_stream.duration is not None and v_stream.time_base is not None) else (float(container.duration) / 1000000.0 if getattr(container, 'duration', None) else 0.0)
                    true_rem_s = max(0.08, vid_dur_s - offset_s) if vid_dur_s > offset_s + 0.02 else 0.0
                    rem_dur_s = max(1.0, true_rem_s) if true_rem_s > 0.0 else max_full_vid_ceiling_s
                    span_s = min(req_dur_s, true_rem_s) if (req_dur_s > 0.5 and true_rem_s > 0.0) else (req_dur_s if req_dur_s > 0.5 else min(max_full_vid_ceiling_s, rem_dur_s))
                    if is_auto_req:
                        cap_lim, max_long_edge = _compute_longform_slot5_frame_budget(span_s if true_rem_s > 0.0 or req_dur_s > 0.5 else 300.0, target_w, target_h)
                    if offset_s > 0.0 and v_stream.time_base is not None:
                        try:
                            seek_ts = int(offset_s / float(v_stream.time_base))
                            container.seek(seek_ts, stream=v_stream, backward=True, any_frame=False)
                        except Exception:
                            pass
                    known_span_s = span_s if (true_rem_s > 0.0 or req_dur_s > 0.5) else 0.0
                    sample_step_s = (known_span_s / float(max(1, cap_lim - 1))) if known_span_s > 0.5 else 0.0
                    next_sample_t = offset_s
                    kept_pil = []
                    resolved_dims = None
                    first_pts_s = None
                    last_pts_s = None
                    last_kept_pts_s = offset_s - 1.0
                    last_frame_ref = None
                    online_stride = 1
                    seen_in_window = 0
                    end_time_s = (offset_s + req_dur_s + 0.05) if req_dur_s > 0.5 else (offset_s + max_full_vid_ceiling_s + 0.5)
                    for (f_idx, frame) in enumerate(container.decode(v_stream)):
                        f_time = float(frame.pts * v_stream.time_base) if (frame.pts is not None and v_stream.time_base is not None) else (float(f_idx) / max(1.0, fps_est))
                        if f_time + 1e-03 < offset_s:
                            continue
                        if f_time > end_time_s and len(kept_pil) >= 2:
                            break
                        if first_pts_s is None:
                            first_pts_s = f_time
                        last_pts_s = f_time
                        seen_in_window += 1
                        take_now = False
                        if sample_step_s > 0.0:
                            if not kept_pil or (f_time + 1e-03 >= next_sample_t and len(kept_pil) < cap_lim):
                                take_now = True
                                while next_sample_t <= f_time + 1e-03:
                                    next_sample_t += sample_step_s
                        else:
                            if ((seen_in_window - 1) % online_stride) == 0:
                                take_now = True
                        if take_now:
                            p_im = frame.to_image().convert('RGB')
                            if resolved_dims is None:
                                resolved_dims = _compute_aspect_preserving_video_dims(p_im.width, p_im.height, max_long_edge=max_long_edge)
                            if p_im.size != resolved_dims:
                                p_im = p_im.resize(resolved_dims, Image.Resampling.BILINEAR)
                            kept_pil.append(p_im)
                            last_kept_pts_s = f_time
                            last_frame_ref = None
                            if sample_step_s <= 0.0 and len(kept_pil) >= cap_lim * 2:
                                kept_pil = kept_pil[::2]
                                online_stride *= 2
                        else:
                            last_frame_ref = frame
                    if last_frame_ref is not None and last_pts_s is not None and (last_pts_s - last_kept_pts_s) > max(0.05, sample_step_s * 0.35):
                        try:
                            p_end = last_frame_ref.to_image().convert('RGB')
                            if resolved_dims is None:
                                resolved_dims = _compute_aspect_preserving_video_dims(p_end.width, p_end.height, max_long_edge=max_long_edge)
                            if p_end.size != resolved_dims:
                                p_end = p_end.resize(resolved_dims, Image.Resampling.BILINEAR)
                            if len(kept_pil) >= cap_lim:
                                kept_pil[-1] = p_end
                            else:
                                kept_pil.append(p_end)
                        except Exception:
                            pass
                    if len(kept_pil) >= 2:
                        pts_span_s = ((last_pts_s - first_pts_s) + (1.0 / max(1.0, fps_est))) if (first_pts_s is not None and last_pts_s is not None and last_pts_s >= first_pts_s) else (float(max(seen_in_window, len(kept_pil))) / max(1.0, fps_est))
                        measured_avail_s = max(pts_span_s, true_rem_s) if (true_rem_s > 0.05 and req_dur_s > 0.5 and pts_span_s + 0.25 >= min(req_dur_s, true_rem_s)) else (pts_span_s if pts_span_s > 0.08 else true_rem_s)
                        if true_rem_s > 0.05 and measured_avail_s > true_rem_s + 0.20:
                            measured_avail_s = true_rem_s
                        measured_actual_s = min(measured_avail_s, req_dur_s) if req_dur_s > 0.5 else measured_avail_s
                    if len(kept_pil) > cap_lim:
                        step_idx = np.linspace(0, len(kept_pil) - 1, num=cap_lim, dtype=int)
                        kept_pil = [kept_pil[i] for i in step_idx]
                    for p_im in kept_pil:
                        frames_rgb.append(np.asarray(p_im, dtype=np.float32) / 255.0)
        except Exception:
            frames_rgb = []
        if not frames_rgb and vid_path.lower().endswith(('.gif', '.webp')):
            from PIL import ImageSequence
            with Image.open(vid_path) as im_seq:
                elapsed_ms = 0.0
                kept_ms = 0.0
                target_ms = offset_s * 1000.0
                max_ms = (offset_s + req_dur_s) * 1000.0 if req_dur_s > 0.5 else (offset_s + max_full_vid_ceiling_s) * 1000.0
                resolved_gif_dims = None
                gif_stride = 1
                gif_seen = 0
                for page in ImageSequence.Iterator(im_seq):
                    dur_ms = float(page.info.get('duration', 42.0) or 42.0)
                    if elapsed_ms + dur_ms < target_ms:
                        elapsed_ms += dur_ms
                        continue
                    if elapsed_ms > max_ms and len(frames_rgb) >= 2:
                        break
                    elapsed_ms += dur_ms
                    kept_ms += dur_ms
                    gif_seen += 1
                    if ((gif_seen - 1) % gif_stride) != 0:
                        continue
                    rgb_page = page.convert('RGB')
                    if resolved_gif_dims is None:
                        resolved_gif_dims = _compute_aspect_preserving_video_dims(rgb_page.width, rgb_page.height, max_long_edge=max_long_edge)
                    p_im = rgb_page.resize(resolved_gif_dims, Image.Resampling.BILINEAR) if rgb_page.size != resolved_gif_dims else rgb_page
                    frames_rgb.append(np.asarray(p_im, dtype=np.float32) / 255.0)
                    if len(frames_rgb) >= cap_lim * 2:
                        frames_rgb = frames_rgb[::2]
                        gif_stride *= 2
                if len(frames_rgb) > cap_lim:
                    step_g = np.linspace(0, len(frames_rgb) - 1, num=cap_lim, dtype=int)
                    frames_rgb = [frames_rgb[i] for i in step_g]
                if len(frames_rgb) == 1:
                    frames_rgb.append(frames_rgb[0].copy())
                if kept_ms > 10.0:
                    measured_avail_s = kept_ms / 1000.0
                    measured_actual_s = min(measured_avail_s, req_dur_s) if req_dur_s > 0.5 else measured_avail_s
        if len(frames_rgb) >= 2:
            if measured_actual_s <= 0.05:
                est_f_s = float(len(frames_rgb)) / 24.0
                measured_avail_s = est_f_s
                measured_actual_s = min(est_f_s, req_dur_s) if req_dur_s > 0.5 else est_f_s
            _update_last_slot5_decoded_meta(
                round(max(0.1, measured_actual_s), 3),
                round(max(0.1, measured_avail_s), 3),
                bool(req_dur_s > 0.5 and measured_avail_s + 0.25 < req_dur_s),
            )
            vid_t = torch.from_numpy(np.stack(frames_rgb, axis=0)).float()
            return torch.clamp(vid_t, 0.0, 1.0), vid_path
    except Exception:
        pass
    return None, ''


def _resolve_slot5_extra_video_paths(
    slot5_reference_video_2: str = 'None',
    slot5_reference_video_3: str = 'None',
    slot5_reference_video_4: str = 'None',
    slot5_ref_video_paths: str = '',
) -> list:
    vid_exts = ('.mp4', '.mkv', '.webp', '.mov', '.webm', '.avi', '.gif')
    resolved = []
    seen = set()

    def _add_path(p_cand: str):
        p_str = str(p_cand or '').strip()
        if not p_str:
            return
        real_p = os.path.realpath(p_str)
        if os.path.isfile(real_p) and real_p.lower().endswith(vid_exts) and real_p not in seen:
            seen.add(real_p)
            resolved.append(real_p)

    for choice in (slot5_reference_video_2, slot5_reference_video_3, slot5_reference_video_4):
        c_str = str(choice or '').strip()
        if c_str and c_str != 'None' and not c_str.startswith('('):
            fp = _resolve_slot5_video_filepath(c_str)
            if fp:
                _add_path(fp)

    raw_paths = str(slot5_ref_video_paths or '').strip()
    if raw_paths:
        for line in re.split(r'[\r\n;]+', raw_paths):
            item = line.strip().strip('"').strip("'")
            if not item:
                continue
            if os.path.isdir(item):
                try:
                    for fn in sorted(os.listdir(item)):
                        if fn.lower().endswith(vid_exts):
                            _add_path(os.path.join(item, fn))
                except Exception:
                    pass
            else:
                fp = _resolve_slot5_video_filepath(item)
                if fp:
                    _add_path(fp)
    return resolved


def _stitch_slot5_multi_reference_videos(
    primary_vid_bhwc,
    primary_vid_path: str,
    primary_dur_s: float,
    extra_video_paths: list,
    extra_opt_videos: list,
    combine_mode: str = SLOT5_REF_VIDEO_COMBINE_MODES[0],
    max_frames: int = 0,
    target_duration_sec: float = 0.0,
) -> tuple:
    clips = []
    sources = []
    total_dur_s = 0.0

    if isinstance(primary_vid_bhwc, torch.Tensor) and primary_vid_bhwc.ndim == 4 and int(primary_vid_bhwc.shape[0]) >= 2:
        clips.append(primary_vid_bhwc.detach().cpu().float()[:, :, :, :3])
        sources.append(os.path.basename(primary_vid_path) if primary_vid_path else 'slot5_primary')
        total_dur_s += max(0.25, float(primary_dur_s or (float(primary_vid_bhwc.shape[0]) / 24.0)))

    total_extra_count = len(extra_video_paths or []) + sum(
        1 for t in (extra_opt_videos or [])
        if isinstance(t, torch.Tensor) and t.ndim == 4 and int(t.shape[0]) >= 2 and float(t.detach().abs().max().item()) > 1e-04
    )
    if total_extra_count <= 0:
        if clips:
            return (clips[0], sources, round(total_dur_s, 3), len(clips))
        return (None, [], 0.0, 0)

    total_clip_slots = max(1, (1 if clips else 0) + total_extra_count)
    eff_target_dur = float(target_duration_sec or 0.0)
    per_clip_target_dur = (eff_target_dur / float(total_clip_slots)) if eff_target_dur > 1.0 else 0.0
    total_budget, _edge = _compute_longform_slot5_frame_budget(
        eff_target_dur if eff_target_dur > 0.5 else max(20.0, float(total_clip_slots) * 15.0),
        768,
        768,
    )
    if int(max_frames or 0) > 1 and int(max_frames) != 97:
        total_budget = max(8, min(2400, int(max_frames)))
    per_clip_cap = max(8, int(total_budget // max(1, total_clip_slots)))

    for p_ext in (extra_video_paths or []):
        if primary_vid_path and os.path.realpath(p_ext) == os.path.realpath(primary_vid_path):
            continue
        v_ext, fp_ext = load_video_frames_from_slot(
            p_ext,
            None,
            max_frames=per_clip_cap,
            target_w=768,
            target_h=768,
            start_offset_sec=0.0,
            target_duration_sec=per_clip_target_dur,
        )
        if isinstance(v_ext, torch.Tensor) and v_ext.ndim == 4 and int(v_ext.shape[0]) >= 2:
            d_meta = get_last_slot5_decoded_meta()
            ext_dur = float(d_meta.get('actual_duration_sec', 0.0) or (float(v_ext.shape[0]) / 24.0))
            clips.append(v_ext.detach().cpu().float()[:, :, :, :3])
            sources.append(os.path.basename(fp_ext or p_ext))
            total_dur_s += max(0.25, ext_dur)

    for idx_opt, t_opt in enumerate(extra_opt_videos or [], start=2):
        if isinstance(t_opt, torch.Tensor) and t_opt.ndim == 4 and int(t_opt.shape[0]) >= 2 and float(t_opt.detach().abs().max().item()) > 1e-04:
            v_opt, _ = load_video_frames_from_slot(
                'None',
                t_opt,
                max_frames=per_clip_cap,
                target_w=768,
                target_h=768,
                start_offset_sec=0.0,
                target_duration_sec=per_clip_target_dur,
            )
            if isinstance(v_opt, torch.Tensor) and v_opt.ndim == 4 and int(v_opt.shape[0]) >= 2:
                d_meta = get_last_slot5_decoded_meta()
                opt_dur = float(d_meta.get('actual_duration_sec', 0.0) or (float(v_opt.shape[0]) / 24.0))
                clips.append(v_opt.detach().cpu().float()[:, :, :, :3])
                sources.append(f'opt_slot5_video_{idx_opt}')
                total_dur_s += max(0.25, opt_dur)

    if not clips:
        return (None, [], 0.0, 0)
    if len(clips) == 1:
        return (clips[0], sources, round(total_dur_s, 3), 1)

    ref_h, ref_w = int(clips[0].shape[1]), int(clips[0].shape[2])
    norm_clips = []
    for cl in clips:
        if int(cl.shape[1]) != ref_h or int(cl.shape[2]) != ref_w:
            cl = F.interpolate(
                cl.permute(0, 3, 1, 2),
                size=(ref_h, ref_w),
                mode='bilinear',
                align_corners=False,
            ).permute(0, 2, 3, 1).contiguous()
        norm_clips.append(torch.clamp(cl, 0.0, 1.0))

    mode_low = str(combine_mode or '').strip().lower()
    if 'evenly' in mode_low:
        act_budget = max(4, min(per_clip_cap, max(4, int(total_budget // len(norm_clips)))))
        sampled = []
        for cl in norm_clips:
            n_c = int(cl.shape[0])
            if n_c > act_budget:
                idx = torch.linspace(0, n_c - 1, steps=act_budget).long()
                sampled.append(cl.index_select(0, idx))
            else:
                sampled.append(cl)
        stitched = torch.cat(sampled, dim=0)
    else:
        stitched = torch.cat(norm_clips, dim=0)
        if 'loop' in mode_low and eff_target_dur > total_dur_s + 0.5 and total_dur_s > 0.25:
            reps = max(1, min(8, int(math.ceil(eff_target_dur / total_dur_s))))
            if reps > 1:
                stitched = stitched.repeat(reps, 1, 1, 1)
                total_dur_s = min(eff_target_dur, total_dur_s * float(reps))

    if int(stitched.shape[0]) > total_budget:
        idx_fin = torch.linspace(0, int(stitched.shape[0]) - 1, steps=int(total_budget)).long()
        stitched = stitched.index_select(0, idx_fin)

    final_dur = round(min(eff_target_dur, total_dur_s) if (eff_target_dur > 0.5 and 'loop' in mode_low) else total_dur_s, 3)
    print(f'[EZ-13-MULTI-REFVID] 🎬 Stitched {len(norm_clips)} reference videos ({", ".join(sources)}) -> {int(stitched.shape[0])} frames ({final_dur:.1f}s, mode={combine_mode}).')
    return (torch.clamp(stitched, 0.0, 1.0), sources, final_dur, len(norm_clips))


def extract_audio_from_video_path(vid_path: str, start_offset_sec: float = 0.0, max_duration_sec: float = 3600.0):
    if not vid_path or not os.path.isfile(str(vid_path)):
        return None
    offset_s = max(0.0, float(start_offset_sec or 0.0))
    max_dur_s = max(5.0, float(max_duration_sec or 3600.0))
    try:
        import av
        with av.open(str(vid_path)) as container:
            a_stream = next((s for s in container.streams if s.type == 'audio'), None)
            if a_stream is None:
                return None
            sr = int(getattr(a_stream, 'sample_rate', 0) or getattr(a_stream.codec_context, 'sample_rate', 0) or 44100)
            if offset_s > 0.5 and a_stream.time_base is not None:
                try:
                    seek_a_ts = int(max(0.0, offset_s - 0.25) / float(a_stream.time_base))
                    container.seek(seek_a_ts, stream=a_stream, backward=True, any_frame=False)
                except Exception:
                    pass
            resampler = av.AudioResampler(format='fltp', layout='stereo', rate=sr)
            chunks = []
            collected_samples = 0
            max_samples = int(round((max_dur_s + 2.0) * float(sr)))
            skipped_pre_samples = 0
            seek_applied = False
            for frame in container.decode(a_stream):
                if frame.pts is not None and a_stream.time_base is not None:
                    f_end_sec = float(frame.pts * a_stream.time_base) + (float(frame.samples) / max(1.0, float(sr)))
                    if f_end_sec < offset_s:
                        seek_applied = True
                        continue
                out_frames = resampler.resample(frame)
                if not isinstance(out_frames, (list, tuple)):
                    out_frames = [out_frames] if out_frames is not None else []
                for of in out_frames:
                    if of is not None:
                        arr = of.to_ndarray()
                        if arr.ndim == 1:
                            arr = arr[None, :]
                        arr_f32 = arr.astype(np.float32, copy=False)
                        chunks.append(arr_f32)
                        collected_samples += int(arr_f32.shape[-1])
                if seek_applied and collected_samples >= max_samples:
                    break
                if (not seek_applied) and collected_samples >= int(round(offset_s * float(sr))) + max_samples:
                    break
            if not chunks:
                return None
            wav_np = np.concatenate(chunks, axis=-1)
            if (not seek_applied) and offset_s > 0.0:
                start_samp = int(round(offset_s * float(sr)))
                if 0 < start_samp < wav_np.shape[-1]:
                    wav_np = wav_np[:, start_samp:]
            if wav_np.shape[-1] > max_samples:
                wav_np = wav_np[:, :max_samples]
            wav_t = torch.from_numpy(wav_np).float().unsqueeze(0)
            if float(wav_t.abs().max().item()) <= 1e-05:
                return None
            return {'waveform': wav_t, 'sample_rate': sr, 'start_offset_sec': offset_s}
    except Exception:
        return None


def load_image_and_alpha_from_slot(file_choice: str, opt_tensor: torch.Tensor = None, opt_mask: torch.Tensor = None):
    if isinstance(opt_tensor, torch.Tensor) and opt_tensor.ndim >= 3 and float(opt_tensor.detach().abs().max().item()) > 1e-04:
        t = opt_tensor.detach().cpu().float()
        if t.ndim == 3:
            t = t.unsqueeze(0)
        rgb = torch.clamp(t[:1, :, :, :3], 0.0, 1.0)
        h, w = int(rgb.shape[1]), int(rgb.shape[2])
        if isinstance(opt_mask, torch.Tensor) and opt_mask.ndim >= 2:
            m = opt_mask.detach().cpu().float()
            if m.ndim == 2:
                m = m.unsqueeze(0)
            if int(m.shape[-2]) != h or int(m.shape[-1]) != w:
                m = F.interpolate(m.unsqueeze(1), size=(h, w), mode='bilinear', align_corners=False).squeeze(1)
            alpha = torch.clamp(1.0 - m[:1], 0.0, 1.0)
            has_alpha = True
        elif int(t.shape[-1]) == 4:
            alpha = torch.clamp(t[:1, :, :, 3], 0.0, 1.0)
            has_alpha = True
        else:
            alpha = torch.ones((1, h, w), dtype=torch.float32)
            has_alpha = False
        return rgb, alpha, has_alpha

    choice = str(file_choice or '').strip()
    if not choice or choice == 'None':
        return None, None, False
    try:
        img_path = ''
        try:
            cand_ann = folder_paths.get_annotated_filepath(choice)
            if cand_ann and os.path.isfile(cand_ann):
                img_path = cand_ann
        except Exception:
            img_path = ''
        if not img_path or not os.path.isfile(img_path):
            tag_m = re.search(r'\s+\[(input|output|temp)\]$', choice, flags=re.IGNORECASE)
            clean_rel = choice[:tag_m.start()].strip() if tag_m else choice
            tag_kind = tag_m.group(1).lower() if tag_m else 'input'
            roots = []
            if tag_kind == 'output':
                roots.append(folder_paths.get_output_directory())
            elif tag_kind == 'temp':
                roots.append(folder_paths.get_temp_directory())
            roots.append(folder_paths.get_input_directory())
            for r_dir in roots:
                if r_dir:
                    cand = os.path.join(r_dir, clean_rel)
                    if os.path.isfile(cand):
                        img_path = cand
                        break
        if not img_path or not os.path.isfile(img_path):
            return None, None, False
        pil_img = ImageOps.exif_transpose(Image.open(img_path))
        has_alpha = 'A' in pil_img.getbands()
        rgb_np = np.array(pil_img.convert('RGB')).astype(np.float32) / 255.0
        rgb_t = torch.from_numpy(rgb_np)[None,]
        h, w = int(rgb_t.shape[1]), int(rgb_t.shape[2])
        if isinstance(opt_mask, torch.Tensor) and opt_mask.ndim >= 2:
            m = opt_mask.detach().cpu().float()
            if m.ndim == 2:
                m = m.unsqueeze(0)
            if int(m.shape[-2]) != h or int(m.shape[-1]) != w:
                m = F.interpolate(m.unsqueeze(1), size=(h, w), mode='bilinear', align_corners=False).squeeze(1)
            alpha_t = torch.clamp(1.0 - m[:1], 0.0, 1.0)
            has_alpha = True
        elif has_alpha:
            a_np = np.array(pil_img.getchannel('A')).astype(np.float32) / 255.0
            alpha_t = torch.from_numpy(a_np)[None,]
        else:
            alpha_t = torch.ones((1, h, w), dtype=torch.float32)
        return torch.clamp(rgb_t, 0.0, 1.0), torch.clamp(alpha_t, 0.0, 1.0), bool(has_alpha)
    except Exception:
        return None, None, False


def resize_bhwc(img_bhwc: torch.Tensor, target_w: int, target_h: int) -> torch.Tensor:
    if not isinstance(img_bhwc, torch.Tensor) or img_bhwc.ndim != 4:
        return torch.zeros((1, target_h, target_w, 3), dtype=torch.float32)
    if int(img_bhwc.shape[1]) == int(target_h) and int(img_bhwc.shape[2]) == int(target_w):
        return img_bhwc.clone()
    bchw = img_bhwc.movedim(-1, 1).contiguous()
    up = comfy.utils.common_upscale(bchw, int(target_w), int(target_h), 'lanczos', 'center')
    return torch.clamp(up.movedim(1, -1).contiguous(), 0.0, 1.0)


def resize_bhwc_preserve_aspect(img_bhwc: torch.Tensor, target_w: int, target_h: int, pad_val: float = 0.04) -> torch.Tensor:
    if not isinstance(img_bhwc, torch.Tensor) or img_bhwc.ndim != 4:
        return torch.zeros((1, target_h, target_w, 3), dtype=torch.float32)
    sh, sw = int(img_bhwc.shape[1]), int(img_bhwc.shape[2])
    tw, th = max(16, int(target_w)), max(16, int(target_h))
    if sh == th and sw == tw:
        return img_bhwc.clone()
    src_ar = float(sw) / max(1.0, float(sh))
    tgt_ar = float(tw) / max(1.0, float(th))
    if abs(math.log(max(0.05, src_ar) / max(0.05, tgt_ar))) <= 0.06:
        return resize_bhwc(img_bhwc, tw, th)
    scale = min(float(tw) / max(1.0, float(sw)), float(th) / max(1.0, float(sh)))
    fit_w = max(16, min(tw, int(round(float(sw) * scale))))
    fit_h = max(16, min(th, int(round(float(sh) * scale))))
    bchw = img_bhwc[:, :, :, :3].movedim(-1, 1).contiguous()
    resized = comfy.utils.common_upscale(bchw, fit_w, fit_h, 'lanczos', 'disabled')
    canvas = torch.full((int(bchw.shape[0]), 3, th, tw), float(pad_val), dtype=torch.float32, device=bchw.device)
    y0 = max(0, (th - fit_h) // 2)
    x0 = max(0, (tw - fit_w) // 2)
    canvas[:, :, y0:y0 + fit_h, x0:x0 + fit_w] = torch.clamp(resized, 0.0, 1.0)
    return torch.clamp(canvas.movedim(1, -1).contiguous(), 0.0, 1.0)


def _build_slot5_event_contact_grid_and_telemetry(
    video_bhwc: torch.Tensor,
    max_panels: int = 8,
    max_panel_edge: int = 512,
    duration_sec: float = 0.0,
) -> tuple:
    if not isinstance(video_bhwc, torch.Tensor) or video_bhwc.ndim != 4 or int(video_bhwc.shape[0]) < 2:
        return (None, {})
    n_f = int(video_bhwc.shape[0])
    vh, vw = int(video_bhwc.shape[1]), int(video_bhwc.shape[2])
    pw, ph = _compute_aspect_preserving_video_dims(vw, vh, max_long_edge=max(128, int(max_panel_edge)))
    use_lowres_probe = n_f > 256
    tw, th = _compute_aspect_preserving_video_dims(vw, vh, max_long_edge=192) if use_lowres_probe else (pw, ph)
    arr = None
    try:
        if use_lowres_probe:
            luma_chunks = []
            batch_sz = 128
            for b0 in range(0, n_f, batch_sz):
                sub_t = video_bhwc[b0:b0 + batch_sz, :, :, :3].detach().cpu().float()
                if (vh, vw) != (th, tw) and hasattr(F, 'interpolate'):
                    sub_t = F.interpolate(sub_t.permute(0, 3, 1, 2), size=(th, tw), mode='bilinear', align_corners=False).permute(0, 2, 3, 1).contiguous()
                sub_np = np.clip(sub_t.numpy(), 0.0, 1.0).astype(np.float32)
                luma_chunks.append(0.299 * sub_np[..., 0] + 0.587 * sub_np[..., 1] + 0.114 * sub_np[..., 2])
            luma = np.concatenate(luma_chunks, axis=0)
        else:
            raw_t = video_bhwc[:, :, :, :3].detach().cpu().float()
            if (vh, vw) != (ph, pw) and hasattr(F, 'interpolate'):
                raw_t = F.interpolate(raw_t.permute(0, 3, 1, 2), size=(ph, pw), mode='bilinear', align_corners=False).permute(0, 2, 3, 1).contiguous()
            arr = np.clip(raw_t.numpy(), 0.0, 1.0).astype(np.float32)
            luma = 0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2]
    except Exception:
        fallback_strip = torch.zeros((1, ph, pw * min(3, n_f), 3), dtype=torch.float32)
        return (fallback_strip, {'num_frames': n_f, 'num_panels': min(3, n_f), 'segments': [], 'has_unexpected_impulse_spike': False})

    dl = np.zeros((n_f, th, tw), dtype=np.float32)
    dl[1:] = np.abs(luma[1:] - luma[:-1])
    frame_vel = dl.mean(axis=(1, 2))
    # Per-frame spatial sharpness (Sobel-like L1 gradient energy) to prefer crisp unblurred poses over whip-blur peaks
    gx = np.abs(luma[:, :, 1:] - luma[:, :, :-1]).mean(axis=(1, 2)) if tw > 2 else np.ones(n_f, dtype=np.float32)
    gy = np.abs(luma[:, 1:, :] - luma[:, :-1, :]).mean(axis=(1, 2)) if th > 2 else np.ones(n_f, dtype=np.float32)
    frame_sharp = (gx + gy).astype(np.float32)
    y_head = max(4, int(round(th * 0.36)))
    y_torso_0 = max(2, int(round(th * 0.28)))
    y_torso_1 = max(y_torso_0 + 4, int(round(th * 0.74)))
    x_mid_0 = max(1, int(round(tw * 0.18)))
    x_mid_1 = max(x_mid_0 + 4, int(round(tw * 0.82)))
    head_vel = dl[:, :y_head, x_mid_0:x_mid_1].mean(axis=(1, 2))
    hands_torso_vel = dl[:, y_torso_0:y_torso_1, :].mean(axis=(1, 2))
    base_luma_0 = luma[0]
    sil_delta_vs_f0 = np.abs(luma - base_luma_0[None, :, :]).mean(axis=(1, 2))

    pos_vel = frame_vel[1:] if n_f > 1 else frame_vel
    median_vel = float(np.median(pos_vel)) if pos_vel.size > 0 else 0.0
    eff_dur = float(duration_sec) if float(duration_sec or 0.0) > 0.5 else round(float(n_f) / 24.0, 2)
    k_panels = max(2, min(int(max_panels), n_f))
    chosen_indices = []
    segments_meta = []
    has_spike = False
    first_spike_sec = None
    first_state_shift_panel = None

    for p_idx in range(k_panels):
        s_i = int(round(p_idx * n_f / float(k_panels)))
        e_i = max(s_i + 1, int(round((p_idx + 1) * n_f / float(k_panels))))
        e_i = min(n_f, e_i)
        if p_idx == 0:
            pick_i = 0
        elif p_idx == k_panels - 1 and e_i == n_f:
            # Prefer a sharp, unblurred frame inside the final 35% of the last slice
            tail_s = max(s_i, e_i - max(1, int(round((e_i - s_i) * 0.35))))
            sl_sharp = frame_sharp[tail_s:e_i]
            sl_vel = frame_vel[tail_s:e_i]
            clarity = sl_sharp / (1.0 + 8.0 * sl_vel)
            pick_i = tail_s + int(np.argmax(clarity))
        else:
            # Pick the sharpest, least motion-blurred frame inside the core 60% of the slice
            span_len = e_i - s_i
            margin = max(0, int(span_len * 0.2)) if span_len >= 5 else 0
            c_s = s_i + margin
            c_e = max(c_s + 1, e_i - margin)
            sl_sharp = frame_sharp[c_s:c_e]
            sl_vel = frame_vel[c_s:c_e]
            clarity = sl_sharp / (1.0 + 8.0 * sl_vel)
            pick_i = c_s + int(np.argmax(clarity))
        if chosen_indices and pick_i <= chosen_indices[-1] and chosen_indices[-1] + 1 < n_f:
            pick_i = min(n_f - 1, max(pick_i, chosen_indices[-1] + 1))
        chosen_indices.append(int(pick_i))

        seg_v_slice = frame_vel[s_i:e_i]
        seg_peak_v = float(seg_v_slice.max()) if seg_v_slice.size > 0 else 0.0
        seg_mean_v = float(seg_v_slice.mean()) if seg_v_slice.size > 0 else 0.0
        spike_ratio = float(seg_peak_v / max(0.0035, median_vel))
        is_spike = bool(p_idx >= 1 and seg_peak_v >= 0.026 and spike_ratio >= 1.85)
        h_v = float(head_vel[pick_i])
        ht_v = float(hands_torso_vel[pick_i])
        f_v = float(frame_vel[pick_i])
        if h_v >= ht_v * 1.22 and h_v >= f_v * 1.15:
            dom_zone = 'head_and_expression'
        elif ht_v >= f_v * 1.12:
            dom_zone = 'upper_body_and_hands'
        else:
            dom_zone = 'full_body_displacement'
        sil_shift = float(sil_delta_vs_f0[pick_i])
        is_state_shift = bool(p_idx >= 1 and sil_shift >= 0.058)
        t_rel_sec = round((float(pick_i) / float(max(1, n_f - 1))) * eff_dur, 2)
        if is_spike:
            has_spike = True
            if first_spike_sec is None:
                first_spike_sec = t_rel_sec
        if is_state_shift and first_state_shift_panel is None:
            first_state_shift_panel = p_idx
        if seg_peak_v < 0.008:
            kin_tier = 'low_motion'
        elif is_spike:
            kin_tier = 'high_motion_activity'
        elif seg_mean_v >= 0.022:
            kin_tier = 'sustained_active_choreography'
        else:
            kin_tier = 'moderate_motion'
        segments_meta.append({
            'panel_idx': int(p_idx + 1),
            'frame_idx': int(pick_i),
            'rel_time_sec': float(t_rel_sec),
            'mean_velocity': round(seg_mean_v, 5),
            'peak_velocity': round(seg_peak_v, 5),
            'spike_ratio': round(spike_ratio, 3),
            'is_impulse_spike': bool(is_spike),
            'dominant_zone': dom_zone,
            'silhouette_shift_vs_f0': round(sil_shift, 5),
            'is_state_shift': bool(is_state_shift),
            'kinematic_tier': kin_tier,
        })

    panel_imgs = []
    for p_num, f_idx in enumerate(chosen_indices, start=1):
        if arr is not None:
            rgb_f = arr[f_idx]
        else:
            sel_t = video_bhwc[f_idx:f_idx + 1, :, :, :3].detach().cpu().float()
            if (vh, vw) != (ph, pw) and hasattr(F, 'interpolate'):
                sel_t = F.interpolate(sel_t.permute(0, 3, 1, 2), size=(ph, pw), mode='bilinear', align_corners=False).permute(0, 2, 3, 1).contiguous()
            rgb_f = np.clip(sel_t[0].numpy(), 0.0, 1.0).astype(np.float32)
        panel_base = np.clip(rgb_f, 0.0, 1.0)
        u8_rgb = np.clip(panel_base * 255.0, 0, 255).astype(np.uint8)
        pil_p = Image.fromarray(u8_rgb, mode='RGB')
        draw_p = ImageDraw.Draw(pil_p)
        seg_m = segments_meta[p_num - 1]
        tag_lbl = f"F{p_num} {seg_m['rel_time_sec']:.1f}s"
        box_w = min(pw - 2, max(44, 6 * len(tag_lbl) + 8))
        draw_p.rectangle([2, 2, 2 + box_w, 15], fill=(14, 18, 26), outline=(56, 189, 248))
        draw_p.text((5, 3), tag_lbl, fill=(241, 245, 249))
        panel_rgb = np.asarray(pil_p, dtype=np.float32) / 255.0
        panel_imgs.append(panel_rgb)

    cols = 4 if k_panels >= 6 else k_panels
    rows = int(math.ceil(float(k_panels) / float(cols)))
    sep_px = 4
    grid_h = rows * ph + (rows - 1) * sep_px
    grid_w = cols * pw + (cols - 1) * sep_px
    grid_np = np.full((grid_h, grid_w, 3), 0.08, dtype=np.float32)
    for idx_p, p_rgb in enumerate(panel_imgs):
        r_i = idx_p // cols
        c_i = idx_p % cols
        y0 = r_i * (ph + sep_px)
        x0 = c_i * (pw + sep_px)
        grid_np[y0:y0 + ph, x0:x0 + pw, :] = p_rgb

    grid_tensor = torch.from_numpy(grid_np).unsqueeze(0).contiguous()
    telemetry = {
        'version': 'v133_full_color_action_telemetry',
        'num_frames': int(n_f),
        'num_panels': int(k_panels),
        'duration_sec': float(eff_dur),
        'median_velocity': round(median_vel, 5),
        'has_unexpected_impulse_spike': bool(has_spike),
        'first_impulse_spike_sec': first_spike_sec,
        'first_state_shift_panel_idx': first_state_shift_panel,
        'achromatic_guaranteed': False,
        'muted_chroma_ratio': 1.0,
        'panel_max_edge': int(max_panel_edge),
        'segments': segments_meta,
    }
    return (torch.clamp(grid_tensor, 0.0, 1.0), telemetry)


def _build_slot5_action_keyframe_sequence(
    video_bhwc: torch.Tensor,
    telemetry: dict = None,
    max_frames: int = 8,
    max_edge: int = 640,
):
    if not isinstance(video_bhwc, torch.Tensor) or video_bhwc.ndim != 4 or int(video_bhwc.shape[0]) < 2:
        return None
    n_f = int(video_bhwc.shape[0])
    vh, vw = int(video_bhwc.shape[1]), int(video_bhwc.shape[2])
    pw, ph = _compute_aspect_preserving_video_dims(vw, vh, max_long_edge=max(160, int(max_edge)))
    indices = []
    segs = list((telemetry or {}).get('segments') or [])
    for seg in segs:
        fi = seg.get('frame_idx')
        if fi is not None:
            idx_c = max(0, min(n_f - 1, int(fi)))
            if idx_c not in indices:
                indices.append(idx_c)
    k_target = max(2, min(int(max_frames), n_f))
    if len(indices) < 2:
        indices = sorted({min(n_f - 1, int(round(i * (n_f - 1) / float(max(1, k_target - 1))))) for i in range(k_target)})
    else:
        indices = sorted(indices)[:k_target]
    try:
        sel_frames = [video_bhwc[idx:idx + 1, :, :, :3].detach().cpu().float() for idx in indices]
        stacked = torch.cat(sel_frames, dim=0)
        if (vh, vw) != (ph, pw) and hasattr(F, 'interpolate'):
            stacked = F.interpolate(
                stacked.permute(0, 3, 1, 2),
                size=(ph, pw),
                mode='bilinear',
                align_corners=False,
            ).permute(0, 2, 3, 1).contiguous()
        return torch.clamp(stacked, 0.0, 1.0)
    except Exception:
        return None


def _build_slot5_motion_strip_bhwc(video_bhwc: torch.Tensor, max_panel_edge: int = 512) -> torch.Tensor:
    grid_t, _ = _build_slot5_event_contact_grid_and_telemetry(video_bhwc, max_panels=8, max_panel_edge=max_panel_edge)
    return grid_t


def _measure_skeletal_posture_signature(img_bhwc: torch.Tensor) -> dict:
    invalid_sig = {'valid': False, 'torso_dy': 0.28, 'torso_tilt': 0.0, 'head_hip_dy': 0.42, 'knee_hip_dy': 0.24}
    if not isinstance(img_bhwc, torch.Tensor) or img_bhwc.ndim < 4 or int(img_bhwc.shape[0]) < 1:
        return invalid_sig
    try:
        h0, w0 = int(img_bhwc.shape[1]), int(img_bhwc.shape[2])
        if h0 < 32 or w0 < 32:
            return invalid_sig
        bchw0 = img_bhwc[:1, :, :, :3].permute(0, 3, 1, 2).contiguous()[0]
        kpts = _detect_skeletal_keypoints_rcnn(bchw0, conf_thresh=0.25)
        if not isinstance(kpts, list) or not kpts:
            return invalid_sig
        kp = kpts[0]
        if len(kp) < 15:
            return invalid_sig
        sh_pts = [kp[i] for i in (5, 6) if len(kp[i]) >= 3 and float(kp[i][2]) >= 0.22]
        hp_pts = [kp[i] for i in (11, 12) if len(kp[i]) >= 3 and float(kp[i][2]) >= 0.22]
        if not sh_pts or not hp_pts:
            return invalid_sig
        sh_x = sum(float(p[0]) for p in sh_pts) / len(sh_pts)
        sh_y = sum(float(p[1]) for p in sh_pts) / len(sh_pts)
        hp_x = sum(float(p[0]) for p in hp_pts) / len(hp_pts)
        hp_y = sum(float(p[1]) for p in hp_pts) / len(hp_pts)
        torso_dy = (hp_y - sh_y) / float(max(1, h0))
        torso_dx = (hp_x - sh_x) / float(max(1, w0))
        torso_tilt = abs(math.atan2(abs(torso_dx), max(0.02, torso_dy))) if torso_dy > 0.02 else 1.57
        hd_pts = [kp[i] for i in (0, 1, 2) if len(kp[i]) >= 3 and float(kp[i][2]) >= 0.22]
        hd_y = (sum(float(p[1]) for p in hd_pts) / len(hd_pts)) if hd_pts else sh_y
        head_hip_dy = (hp_y - hd_y) / float(max(1, h0))
        kn_pts = [kp[i] for i in (13, 14) if len(kp[i]) >= 3 and float(kp[i][2]) >= 0.20]
        knee_hip_dy = (((sum(float(p[1]) for p in kn_pts) / len(kn_pts)) - hp_y) / float(max(1, h0))) if kn_pts else max(0.08, torso_dy * 0.85)
        return {
            'valid': True,
            'torso_dy': round(float(torso_dy), 4),
            'torso_tilt': round(float(torso_tilt), 4),
            'head_hip_dy': round(float(head_hip_dy), 4),
            'knee_hip_dy': round(float(knee_hip_dy), 4),
        }
    except Exception:
        return invalid_sig


def _compare_skeletal_posture_divergence(sk_a: dict, sk_b: dict) -> float:
    if not (isinstance(sk_a, dict) and isinstance(sk_b, dict) and sk_a.get('valid') and sk_b.get('valid')):
        return 0.0
    d_torso = abs(float(sk_b['torso_dy']) - float(sk_a['torso_dy']))
    d_tilt = abs(float(sk_b['torso_tilt']) - float(sk_a['torso_tilt'])) / 1.57
    d_head_hip = abs(float(sk_b['head_hip_dy']) - float(sk_a['head_hip_dy']))
    d_knee_hip = abs(float(sk_b['knee_hip_dy']) - float(sk_a['knee_hip_dy']))
    return min(1.0, d_torso * 1.45 + d_tilt * 0.55 + d_head_hip * 0.85 + d_knee_hip * 0.95)


def _measure_subject_envelope_geometry(img_bhwc: torch.Tensor) -> dict:
    default_env = {'valid': False, 'centroid_y': 0.5, 'centroid_x': 0.5, 'span_h': 0.65, 'span_w': 0.42, 'aspect_wh': 0.65}
    if not isinstance(img_bhwc, torch.Tensor) or img_bhwc.ndim < 4 or int(img_bhwc.shape[0]) < 1:
        return default_env
    raw_np = np.asarray(img_bhwc[0].detach().cpu().float().numpy(), dtype=np.float32)
    if raw_np.ndim < 3 or int(raw_np.shape[0]) < 8 or int(raw_np.shape[1]) < 8:
        return default_env
    h0, w0 = int(raw_np.shape[0]), int(raw_np.shape[1])
    sy = max(1, h0 // 48)
    sx = max(1, w0 // 48)
    sub = raw_np[::sy, ::sx, :3]
    hs, ws = int(sub.shape[0]), int(sub.shape[1])
    if hs < 4 or ws < 4:
        return default_env
    r_c = sub[:, :, 0]
    g_c = sub[:, :, 1]
    b_c = sub[:, :, 2]
    bg_r = 0.40 * float(r_c[0, :].mean()) + 0.30 * float(r_c[:, 0].mean()) + 0.30 * float(r_c[:, ws - 1].mean())
    bg_g = 0.40 * float(g_c[0, :].mean()) + 0.30 * float(g_c[:, 0].mean()) + 0.30 * float(g_c[:, ws - 1].mean())
    bg_b = 0.40 * float(b_c[0, :].mean()) + 0.30 * float(b_c[:, 0].mean()) + 0.30 * float(b_c[:, ws - 1].mean())
    dr = r_c - bg_r
    dg = g_c - bg_g
    db = b_c - bg_b
    col_energy = np.sqrt(dr * dr + dg * dg + db * db)
    luma = 0.299 * r_c + 0.587 * g_c + 0.114 * b_c
    gx = np.zeros_like(luma)
    gy = np.zeros_like(luma)
    gx[:, :-1] = np.abs(luma[:, 1:] - luma[:, :-1])
    gy[:-1, :] = np.abs(luma[1:, :] - luma[:-1, :])
    sal = np.clip(col_energy * 1.35 + (gx + gy) * 1.65, 0.0, 2.5)
    thr = max(0.055, float(np.percentile(sal, 70)) * 0.55)
    row_w = [max(0.0, float(sal[r, :].mean()) - thr * 0.45) for r in range(hs)]
    col_w = [max(0.0, float(sal[:, c].mean()) - thr * 0.45) for c in range(ws)]
    sum_ry = sum(row_w)
    sum_cx = sum(col_w)
    if sum_ry <= 1e-06 or sum_cx <= 1e-06:
        return default_env
    cy = sum(((r + 0.5) / float(hs)) * row_w[r] for r in range(hs)) / sum_ry
    cx = sum(((c + 0.5) / float(ws)) * col_w[c] for c in range(ws)) / sum_cx
    var_y = sum((((r + 0.5) / float(hs) - cy) ** 2) * row_w[r] for r in range(hs)) / sum_ry
    var_x = sum((((c + 0.5) / float(ws) - cx) ** 2) * col_w[c] for c in range(ws)) / sum_cx
    span_h = min(0.96, max(0.08, 3.35 * math.sqrt(max(1e-06, var_y))))
    span_w = min(0.96, max(0.08, 3.35 * math.sqrt(max(1e-06, var_x))))
    aspect_wh = (span_w * float(w0)) / max(1.0, span_h * float(h0))
    return {
        'valid': True,
        'centroid_y': round(float(cy), 4),
        'centroid_x': round(float(cx), 4),
        'span_h': round(float(span_h), 4),
        'span_w': round(float(span_w), 4),
        'aspect_wh': round(float(aspect_wh), 4),
    }


def _compute_cross_slot_geometric_divergence(s1_bhwc: torch.Tensor, s5_video_bhwc: torch.Tensor) -> dict:
    base_out = {
        'has_slot1_geometry': False,
        's1_centroid_y': 0.5,
        's1_centroid_x': 0.5,
        's1_span_h': 0.65,
        's1_aspect_wh': 0.55,
        's5_entry_centroid_y': 0.5,
        's5_entry_centroid_x': 0.5,
        's5_entry_span_h': 0.65,
        's5_entry_aspect_wh': 0.55,
        'entry_centroid_dy': 0.0,
        'entry_centroid_dx': 0.0,
        'entry_log_aspect_delta': 0.0,
        'cross_slot_pose_divergence': 0.0,
        'max_clip_pose_divergence': 0.0,
        'requires_kinematic_pose_bridge': False,
        'requires_vertical_framing_follow': False,
    }
    if not isinstance(s1_bhwc, torch.Tensor) or not isinstance(s5_video_bhwc, torch.Tensor) or int(s5_video_bhwc.shape[0]) < 1:
        return base_out
    g1 = _measure_subject_envelope_geometry(s1_bhwc[:1])
    g5_0 = _measure_subject_envelope_geometry(s5_video_bhwc[:1])
    if not (g1.get('valid') and g5_0.get('valid')):
        return base_out
    dy0 = float(g5_0['centroid_y']) - float(g1['centroid_y'])
    dx0 = float(g5_0['centroid_x']) - float(g1['centroid_x'])
    log_ar0 = abs(math.log(max(0.08, float(g5_0['aspect_wh'])) / max(0.08, float(g1['aspect_wh']))))
    span_dh0 = abs(float(g5_0['span_h']) - float(g1['span_h']))
    env_div0 = min(1.0, abs(dy0) * 1.45 + log_ar0 * 0.42 + span_dh0 * 0.35 + abs(dx0) * 0.25)
    sk1 = _measure_skeletal_posture_signature(s1_bhwc[:1])
    sk5_0 = _measure_skeletal_posture_signature(s5_video_bhwc[:1]) if sk1.get('valid') else {'valid': False}
    skel_div0 = _compare_skeletal_posture_divergence(sk1, sk5_0)
    div0 = max(env_div0, skel_div0)
    max_div = div0
    max_skel_div = skel_div0
    max_dy = abs(dy0)
    max_log_ar = log_ar0
    n_f = int(s5_video_bhwc.shape[0])
    for probe_i in ({n_f // 2, n_f - 1} if n_f >= 3 else set()):
        gp = _measure_subject_envelope_geometry(s5_video_bhwc[probe_i:probe_i + 1])
        if gp.get('valid'):
            dyp = abs(float(gp['centroid_y']) - float(g1['centroid_y']))
            larp = abs(math.log(max(0.08, float(gp['aspect_wh'])) / max(0.08, float(g1['aspect_wh']))))
            sdhp = abs(float(gp['span_h']) - float(g1['span_h']))
            dxp = abs(float(gp['centroid_x']) - float(g1['centroid_x']))
            env_divp = min(1.0, dyp * 1.45 + larp * 0.42 + sdhp * 0.35 + dxp * 0.25)
            skp = _measure_skeletal_posture_signature(s5_video_bhwc[probe_i:probe_i + 1]) if sk1.get('valid') else {'valid': False}
            skel_divp = _compare_skeletal_posture_divergence(sk1, skp)
            divp = max(env_divp, skel_divp)
            max_div = max(max_div, divp)
            max_skel_div = max(max_skel_div, skel_divp)
            max_dy = max(max_dy, dyp)
            max_log_ar = max(max_log_ar, larp)
    needs_bridge = bool(div0 >= 0.18)
    needs_follow = bool(abs(dy0) >= 0.10 or log_ar0 >= 0.28 or max_dy >= 0.12 or max_log_ar >= 0.34 or skel_div0 >= 0.22 or max_skel_div >= 0.26)
    return {
        'has_slot1_geometry': True,
        's1_centroid_y': g1['centroid_y'],
        's1_centroid_x': g1['centroid_x'],
        's1_span_h': g1['span_h'],
        's1_aspect_wh': g1['aspect_wh'],
        's5_entry_centroid_y': g5_0['centroid_y'],
        's5_entry_centroid_x': g5_0['centroid_x'],
        's5_entry_span_h': g5_0['span_h'],
        's5_entry_aspect_wh': g5_0['aspect_wh'],
        'entry_centroid_dy': round(dy0, 4),
        'entry_centroid_dx': round(dx0, 4),
        'entry_log_aspect_delta': round(log_ar0, 4),
        'skeletal_posture_divergence': round(skel_div0, 4),
        'cross_slot_pose_divergence': round(div0, 4),
        'max_clip_pose_divergence': round(max_div, 4),
        'requires_kinematic_pose_bridge': needs_bridge,
        'requires_vertical_framing_follow': needs_follow,
    }


def _try_comfy_segmentation_node_alpha(img_bchw: torch.Tensor) -> tuple:
    try:
        import nodes as comfy_nodes
        mappings = getattr(comfy_nodes, 'NODE_CLASS_MAPPINGS', {}) or {}
    except Exception:
        mappings = {}
    if not mappings:
        return None, ''
    bhwc_cpu = torch.clamp(img_bchw[:1, :3].detach().cpu().float().permute(0, 2, 3, 1).contiguous(), 0.0, 1.0)
    candidate_nodes = (
        'BiRefNet',
        'BiRefNet_Hugo',
        'BiRefNetUltra',
        'BiRefNetUltraV2',
        'LayerMask: RmBgUltra',
        'LayerMask: RmBgUltra V2',
        'RMBG',
        'InspyrenetRembg',
        'BRIA_RMBG_Zho',
        'Image Remove Background (rembg)',
        'easy imageRemBg',
    )
    for node_key in candidate_nodes:
        cls_obj = mappings.get(node_key)
        if cls_obj is None:
            continue
        try:
            inst = cls_obj()
            fn_name = getattr(cls_obj, 'FUNCTION', 'execute')
            fn = getattr(inst, fn_name, None)
            if not callable(fn):
                continue
            res = None
            try:
                res = fn(bhwc_cpu)
            except TypeError:
                try:
                    res = fn(image=bhwc_cpu)
                except Exception:
                    res = None
            if isinstance(res, dict) and 'result' in res:
                res = res['result']
            if isinstance(res, (tuple, list)):
                for item in res:
                    if isinstance(item, torch.Tensor):
                        if item.ndim == 3 and int(item.shape[-1]) not in (3, 4):
                            return item.unsqueeze(1).float(), node_key
                        if item.ndim == 4 and int(item.shape[-1]) == 4:
                            return item[:, :, :, 3:4].permute(0, 3, 1, 2).contiguous().float(), node_key
        except Exception:
            continue
    return None, ''


def _try_rembg_foreground_alpha(img_bchw: torch.Tensor) -> torch.Tensor:
    try:
        import rembg
    except Exception:
        return None
    try:
        _, _, h, w = img_bchw.shape
        rgb_np = np.clip(
            img_bchw[0, :3].detach().cpu().float().permute(1, 2, 0).numpy() * 255.0,
            0.0,
            255.0,
        ).astype(np.uint8)
        pil_in = Image.fromarray(rgb_np, mode='RGB')
        pil_out = rembg.remove(pil_in)
        if not isinstance(pil_out, Image.Image):
            return None
        rgba_np = np.asarray(pil_out.convert('RGBA'), dtype=np.float32) / 255.0
        alpha_t = torch.from_numpy(rgba_np[:, :, 3]).unsqueeze(0).unsqueeze(0).float()
        if int(alpha_t.shape[2]) != h or int(alpha_t.shape[3]) != w:
            alpha_t = F.interpolate(alpha_t, size=(h, w), mode='bilinear', align_corners=False)
        fg_mean = float(alpha_t.mean().item())
        if float(alpha_t.std().item()) > 0.05 and 0.04 <= fg_mean <= 0.92:
            return torch.clamp(alpha_t, 0.0, 1.0)
    except Exception:
        return None
    return None


def _try_yolo_seg_foreground_alpha(img_bchw: torch.Tensor) -> torch.Tensor:
    try:
        from ultralytics import YOLO
    except Exception:
        return None
    cache = globals().setdefault('_YOLO_SEG_FG_CACHE', {})
    if not cache.get('loaded', False):
        cache['loaded'] = True
        cache['model'] = None
        try:
            models_root = Path(getattr(folder_paths, 'models_dir', '.'))
            seg_candidates = []
            for sub in ('ultralytics/segm', 'ultralytics', 'sams', 'yolo', 'detection'):
                d = models_root / sub
                if d.exists():
                    for p in sorted(d.rglob('*.pt')):
                        if 'seg' in p.name.lower() or 'person' in p.name.lower():
                            seg_candidates.append(p)
            if seg_candidates:
                cache['model'] = YOLO(str(seg_candidates[0]))
        except Exception:
            cache['model'] = None
    model = cache.get('model')
    if model is None:
        return None
    try:
        _, _, h, w = img_bchw.shape
        rgb_np = np.clip(
            img_bchw[0, :3].detach().cpu().float().permute(1, 2, 0).numpy() * 255.0,
            0.0,
            255.0,
        ).astype(np.uint8)
        preds = model.predict(rgb_np, verbose=False, conf=0.28)
        if not preds or getattr(preds[0], 'masks', None) is None:
            return None
        m_data = preds[0].masks.data
        if m_data is None or int(m_data.shape[0]) == 0:
            return None
        cls_ids = preds[0].boxes.cls.detach().cpu().numpy().tolist() if getattr(preds[0], 'boxes', None) is not None else []
        person_idxs = [i for i, c in enumerate(cls_ids) if int(c) == 0]
        sel_m = m_data[person_idxs] if person_idxs else m_data
        union_m = sel_m.float().amax(dim=0, keepdim=True).unsqueeze(0).detach().cpu()
        full_m = F.interpolate(union_m, size=(h, w), mode='bilinear', align_corners=False)
        fg_mean = float(full_m.mean().item())
        if float(full_m.std().item()) > 0.05 and 0.04 <= fg_mean <= 0.92:
            return torch.clamp(full_m, 0.0, 1.0)
    except Exception:
        return None
    return None


def _try_maskrcnn_foreground_alpha(img_bchw: torch.Tensor, allow_auto_download: bool = False) -> torch.Tensor:
    allow_dl = bool(
        (allow_auto_download and os.environ.get('EZ_OFFLINE_NO_DOWNLOAD', '0') != '1')
        or os.environ.get('EZ_ALLOW_TORCHVISION_DOWNLOAD', '0') == '1'
    )
    should_try_load = (not _MASKRCNN_FG_CACHE.get('loaded', False)) or (
        allow_dl and _MASKRCNN_FG_CACHE.get('model') is None and not _MASKRCNN_FG_CACHE.get('attempted_download', False)
    )
    if should_try_load:
        _MASKRCNN_FG_CACHE['loaded'] = True
        if allow_dl:
            _MASKRCNN_FG_CACHE['attempted_download'] = True
        try:
            import torchvision
            weights_v2 = getattr(torchvision.models.detection, 'MaskRCNN_ResNet50_FPN_V2_Weights', None)
            weights_v1 = getattr(torchvision.models.detection, 'MaskRCNN_ResNet50_FPN_Weights', None)
            weights_dir = Path.home() / '.cache' / 'torch' / 'hub' / 'checkpoints'
            has_cached_ckpt = weights_dir.exists() and any('maskrcnn' in p.name.lower() for p in weights_dir.glob('*.pth'))
            if has_cached_ckpt or allow_dl:
                if weights_v2 is not None and hasattr(torchvision.models.detection, 'maskrcnn_resnet50_fpn_v2'):
                    m_seg = torchvision.models.detection.maskrcnn_resnet50_fpn_v2(weights=weights_v2.DEFAULT)
                elif weights_v1 is not None:
                    m_seg = torchvision.models.detection.maskrcnn_resnet50_fpn(weights=weights_v1.DEFAULT)
                else:
                    m_seg = None
                if m_seg is not None:
                    m_seg.eval()
                    _MASKRCNN_FG_CACHE['model'] = m_seg.to(device='cpu')
        except Exception:
            _MASKRCNN_FG_CACHE['model'] = None
    model = _MASKRCNN_FG_CACHE.get('model')
    if model is None:
        return None
    try:
        _, _, h, w = img_bchw.shape
        scale = min(1.0, 512.0 / float(max(1, max(h, w))))
        sh, sw = max(32, int(round(h * scale))), max(32, int(round(w * scale)))
        inp = F.interpolate(torch.clamp(img_bchw[:1, :3].detach().cpu().float(), 0.0, 1.0), size=(sh, sw), mode='bilinear', align_corners=False)
        with torch.no_grad():
            preds = model([inp[0]])
        if not preds or 'masks' not in preds[0] or preds[0]['masks'].numel() == 0:
            return None
        scores = preds[0]['scores']
        labels = preds[0]['labels']
        masks = preds[0]['masks']
        person_keep = (scores >= 0.35) & (labels == 1)
        fg_keep = person_keep if bool(person_keep.any().item()) else (scores >= 0.45)
        if not bool(fg_keep.any().item()):
            return None
        union_m = masks[fg_keep].amax(dim=0, keepdim=True)
        full_m = F.interpolate(union_m.float(), size=(h, w), mode='bilinear', align_corners=False)
        if float(full_m.max().item()) <= 0.08:
            return None
        return torch.clamp(full_m, 0.0, 1.0)
    except Exception:
        return None


def _try_cv2_grabcut_person_alpha(img_bchw: torch.Tensor) -> torch.Tensor:
    try:
        import cv2
    except Exception:
        return None
    try:
        _, _, h, w = img_bchw.shape
        scale = min(1.0, 384.0 / float(max(1, max(h, w))))
        sh, sw = max(48, int(round(h * scale))), max(48, int(round(w * scale)))
        small = F.interpolate(
            torch.clamp(img_bchw[:1, :3].detach().cpu().float(), 0.0, 1.0),
            size=(sh, sw),
            mode='bilinear',
            align_corners=False,
        )
        rgb_u8 = np.clip(small[0].permute(1, 2, 0).numpy() * 255.0, 0.0, 255.0).astype(np.uint8)
        bgr_u8 = cv2.cvtColor(rgb_u8, cv2.COLOR_RGB2BGR)

        gc_mask = np.full((sh, sw), cv2.GC_PR_BGD, dtype=np.uint8)
        by = max(4, int(round(sh * 0.08)))
        bx = max(4, int(round(sw * 0.08)))
        gc_mask[:by, :] = cv2.GC_BGD
        gc_mask[:, :bx] = cv2.GC_BGD
        gc_mask[:, sw - bx:] = cv2.GC_BGD
        gc_mask[int(sh * 0.14):int(sh * 0.96), int(sw * 0.16):int(sw * 0.84)] = cv2.GC_PR_FGD

        try:
            zones = _compute_neural_anatomy_zones(small)
            skin_np = zones['base_skin'][0, 0].detach().cpu().numpy()
            face_np = zones['face'][0, 0].detach().cpu().numpy()
            torso_np = zones['torso'][0, 0].detach().cpu().numpy()
            core_seed = (face_np > 0.35) | (torso_np > 0.40) | (skin_np > 0.55)
            inner_band = np.zeros((sh, sw), dtype=bool)
            inner_band[int(sh * 0.12):int(sh * 0.94), int(sw * 0.14):int(sw * 0.86)] = True
            definite_fg = core_seed & inner_band
            if int(definite_fg.sum()) >= max(24, int(sh * sw * 0.015)):
                gc_mask[definite_fg] = cv2.GC_FGD
            else:
                gc_mask[int(sh * 0.30):int(sh * 0.78), int(sw * 0.32):int(sw * 0.68)] = cv2.GC_FGD
        except Exception:
            gc_mask[int(sh * 0.30):int(sh * 0.78), int(sw * 0.32):int(sw * 0.68)] = cv2.GC_FGD

        bgd_model = np.zeros((1, 65), np.float64)
        fgd_model = np.zeros((1, 65), np.float64)
        cv2.grabCut(bgr_u8, gc_mask, None, bgd_model, fgd_model, 4, cv2.GC_INIT_WITH_MASK)
        bin_fg = np.where((gc_mask == cv2.GC_FGD) | (gc_mask == cv2.GC_PR_FGD), 1, 0).astype(np.uint8)

        num_labels, labels_im, stats, _ = cv2.connectedComponentsWithStats(bin_fg, connectivity=8)
        if num_labels > 1:
            areas = stats[1:, cv2.CC_STAT_AREA]
            max_area = int(areas.max()) if areas.size > 0 else 0
            clean_fg = np.zeros_like(bin_fg)
            for lbl_i in range(1, num_labels):
                if int(stats[lbl_i, cv2.CC_STAT_AREA]) >= max(32, int(max_area * 0.18)):
                    clean_fg[labels_im == lbl_i] = 1
            bin_fg = clean_fg

        fg_ratio = float(bin_fg.mean())
        top_fg = float(bin_fg[:max(2, int(sh * 0.10)), :].mean())
        side_fg = 0.5 * (
            float(bin_fg[:, :max(2, int(sw * 0.08))].mean())
            + float(bin_fg[:, sw - max(2, int(sw * 0.08)):].mean())
        )
        if not (0.08 <= fg_ratio <= 0.72 and top_fg <= 0.18 and side_fg <= 0.28):
            return None

        m_t = torch.from_numpy(bin_fg.astype(np.float32)).unsqueeze(0).unsqueeze(0)
        full_m = F.interpolate(m_t, size=(h, w), mode='bilinear', align_corners=False)
        return torch.clamp(full_m, 0.0, 1.0)
    except Exception:
        return None


def extract_layerdiffusion_foreground_alpha(
    img_bchw: torch.Tensor,
    raw_alpha_bhw: torch.Tensor = None,
    has_explicit_alpha: bool = False,
    feather_radius: float = 4.0,
    allow_neural_download: bool = False,
    return_meta: bool = False,
):
    _, _, h, w = img_bchw.shape
    dev = img_bchw.device
    if has_explicit_alpha and isinstance(raw_alpha_bhw, torch.Tensor):
        a = raw_alpha_bhw.to(device=dev, dtype=torch.float32)
        if a.ndim == 3:
            a = a.unsqueeze(1)
        if int(a.shape[2]) != h or int(a.shape[3]) != w:
            a = F.interpolate(a, size=(h, w), mode='bilinear', align_corners=False)
        if float(a.std().item()) > 0.02:
            out_a = _gaussian_blur_2d(torch.clamp(a, 0.0, 1.0), max(0.5, float(feather_radius) * 0.4))
            return (out_a, 'explicit_alpha', True) if return_meta else out_a

    comfy_seg_m, seg_node_name = _try_comfy_segmentation_node_alpha(img_bchw)
    if isinstance(comfy_seg_m, torch.Tensor):
        seg_resized = F.interpolate(comfy_seg_m.to(device=dev, dtype=torch.float32), size=(h, w), mode='bilinear', align_corners=False)
        if float(seg_resized.std().item()) > 0.02:
            print(f'[EZ-13-MATTE] 🧠 Neural förgrundsmask extraherad via ComfyUI-nod ({seg_node_name}).')
            out_a = _gaussian_blur_2d(torch.clamp(seg_resized, 0.0, 1.0), max(0.8, float(feather_radius) * 0.45))
            return (out_a, f'comfy_node:{seg_node_name}', True) if return_meta else out_a

    rembg_m = _try_rembg_foreground_alpha(img_bchw)
    if isinstance(rembg_m, torch.Tensor):
        rembg_dev = rembg_m.to(device=dev, dtype=torch.float32)
        if float(rembg_dev.std().item()) > 0.02:
            print('[EZ-13-MATTE] 🧠 Neural förgrundsmask extraherad via rembg.')
            out_a = _gaussian_blur_2d(torch.clamp(rembg_dev, 0.0, 1.0), max(0.8, float(feather_radius) * 0.45))
            return (out_a, 'rembg', True) if return_meta else out_a

    yolo_m = _try_yolo_seg_foreground_alpha(img_bchw)
    if isinstance(yolo_m, torch.Tensor):
        yolo_dev = yolo_m.to(device=dev, dtype=torch.float32)
        if float(yolo_dev.std().item()) > 0.02:
            print('[EZ-13-MATTE] 🧠 Neural person-segmentering extraherad via Ultralytics YOLO-Seg.')
            out_a = _gaussian_blur_2d(torch.clamp(yolo_dev, 0.0, 1.0), max(0.9, float(feather_radius) * 0.45))
            return (out_a, 'yolo_seg', True) if return_meta else out_a

    rcnn_m = _try_maskrcnn_foreground_alpha(img_bchw, allow_auto_download=allow_neural_download)
    if isinstance(rcnn_m, torch.Tensor):
        rcnn_dev = rcnn_m.to(device=dev, dtype=torch.float32)
        if float(rcnn_dev.std().item()) > 0.02:
            print('[EZ-13-MATTE] 🧠 Neural instans-segmentering extraherad via Torchvision MaskRCNN-ResNet50-FPN.')
            out_a = _gaussian_blur_2d(torch.clamp(rcnn_dev, 0.0, 1.0), max(1.0, float(feather_radius) * 0.5))
            return (out_a, 'maskrcnn', True) if return_meta else out_a

    grabcut_m = _try_cv2_grabcut_person_alpha(img_bchw)
    if isinstance(grabcut_m, torch.Tensor):
        gc_dev = grabcut_m.to(device=dev, dtype=torch.float32)
        if float(gc_dev.std().item()) > 0.05:
            print('[EZ-13-MATTE] ✂️ Ren förgrunds-cutout extraherad via OpenCV GrabCut.')
            out_a = _gaussian_blur_2d(torch.clamp(gc_dev, 0.0, 1.0), max(1.0, float(feather_radius) * 0.4))
            return (out_a, 'cv2_grabcut', True) if return_meta else out_a

    print('[EZ-13-MATTE] ℹ️ Ingen PNG-alfa eller neural BiRefNet/MaskRCNN/GrabCut-träff -> Använder geometrisk kroma/anatomi-matte (ej tillåten för Slot #4-kompositering).')
    b_sz = max(2, min(h, w) // 16)
    top_s = img_bchw[:, :, :b_sz, :].mean(dim=(2, 3), keepdim=True)
    left_s = img_bchw[:, :, :, :b_sz].mean(dim=(2, 3), keepdim=True)
    right_s = img_bchw[:, :, :, -b_sz:].mean(dim=(2, 3), keepdim=True)
    bot_s = img_bchw[:, :, -b_sz:, :].mean(dim=(2, 3), keepdim=True)
    bg_col = (top_s * 0.35 + left_s * 0.25 + right_s * 0.25 + bot_s * 0.15)
    col_dist = torch.sqrt(((img_bchw - bg_col) ** 2).sum(dim=1, keepdim=True) + 1e-06)
    chroma_mask = torch.clamp((col_dist - 0.075) / 0.22, 0.0, 1.0)

    r, g, b = img_bchw[:, 0:1], img_bchw[:, 1:2], img_bchw[:, 2:3]
    luma = 0.299 * r + 0.587 * g + 0.114 * b
    gx = F.pad(luma[:, :, :, 1:] - luma[:, :, :, :-1], (0, 1, 0, 0))
    gy = F.pad(luma[:, :, 1:, :] - luma[:, :, :-1, :], (0, 0, 0, 1))
    edge_energy = torch.clamp(torch.sqrt(gx * gx + gy * gy + 1e-06) * 5.0, 0.0, 1.0)

    yy = torch.linspace(-1.0, 1.0, h, device=dev).view(1, 1, h, 1).expand(1, 1, h, w)
    xx = torch.linspace(-1.0, 1.0, w, device=dev).view(1, 1, 1, w).expand(1, 1, h, w)
    center_prior = torch.clamp(1.0 - (xx / 0.78) ** 2 - ((yy - 0.05) / 0.92) ** 2, 0.0, 1.0)

    try:
        zones = _compute_neural_anatomy_zones(img_bchw)
        anat_union = torch.clamp(
            zones['base_skin'] * 0.85 + zones['face'] + zones['torso'] + zones['pelvic'] + zones['hands'] + zones['feet'],
            0.0,
            1.0,
        )
    except Exception:
        anat_union = torch.zeros_like(chroma_mask)

    raw_fg = torch.maximum(anat_union, chroma_mask * (0.45 + 0.55 * center_prior) + 0.2 * edge_energy * center_prior)
    dilated = F.max_pool2d(raw_fg, kernel_size=5, stride=1, padding=2)
    eroded = -F.max_pool2d(-dilated, kernel_size=5, stride=1, padding=2)
    alpha_out = _gaussian_blur_2d(torch.clamp(eroded, 0.0, 1.0), max(1.0, float(feather_radius)))
    if float(alpha_out.mean().item()) < 0.05:
        alpha_out = _gaussian_blur_2d(center_prior, max(2.0, float(feather_radius)))
    clamped_out = torch.clamp(alpha_out, 0.0, 1.0)
    return (clamped_out, 'geometric_fallback', False) if return_meta else clamped_out


def extract_layerdiffusion_foreground_alpha_with_source(
    img_bchw: torch.Tensor,
    raw_alpha_bhw: torch.Tensor = None,
    has_explicit_alpha: bool = False,
    feather_radius: float = 4.0,
    allow_neural_download: bool = False,
) -> tuple:
    return extract_layerdiffusion_foreground_alpha(
        img_bchw,
        raw_alpha_bhw=raw_alpha_bhw,
        has_explicit_alpha=has_explicit_alpha,
        feather_radius=feather_radius,
        allow_neural_download=allow_neural_download,
        return_meta=True,
    )


extract_neural_foreground_alpha = extract_layerdiffusion_foreground_alpha


def compute_controlnet_openpose_canny_lineart(img_bchw: torch.Tensor) -> dict:
    _, _, h, w = img_bchw.shape
    dev = img_bchw.device
    r, g, b = img_bchw[:, 0:1], img_bchw[:, 1:2], img_bchw[:, 2:3]
    luma = 0.299 * r + 0.587 * g + 0.114 * b

    sobel_x = torch.tensor([[-1.0, 0.0, 1.0], [-2.0, 0.0, 2.0], [-1.0, 0.0, 1.0]], device=dev).view(1, 1, 3, 3)
    sobel_y = torch.tensor([[-1.0, -2.0, -1.0], [0.0, 0.0, 0.0], [1.0, 2.0, 1.0]], device=dev).view(1, 1, 3, 3)
    smooth_luma = _gaussian_blur_2d(luma, 1.2)
    gx = F.conv2d(F.pad(smooth_luma, (1, 1, 1, 1), mode='reflect'), sobel_x)
    gy = F.conv2d(F.pad(smooth_luma, (1, 1, 1, 1), mode='reflect'), sobel_y)
    grad_mag = torch.sqrt(gx * gx + gy * gy + 1e-06)
    p95 = torch.quantile(grad_mag.flatten(), 0.95).clamp(min=1e-04)
    canny_edge = torch.clamp((grad_mag / p95 - 0.22) / 0.65, 0.0, 1.0)

    dog_fine = _gaussian_blur_2d(luma, 0.8)
    dog_coarse = _gaussian_blur_2d(luma, 2.6)
    lineart = torch.clamp((dog_coarse - dog_fine) * 14.0, 0.0, 1.0)

    pose_canvas = torch.zeros((1, 3, h, w), dtype=torch.float32, device=dev)
    yy = torch.arange(h, dtype=torch.float32, device=dev).view(1, 1, h, 1).expand(1, 1, h, w)
    xx = torch.arange(w, dtype=torch.float32, device=dev).view(1, 1, 1, w).expand(1, 1, h, w)
    kpts_list = _detect_skeletal_keypoints_rcnn(img_bchw[0], conf_thresh=0.35)
    limb_pairs = [
        (5, 6, (1.0, 0.35, 0.0)),
        (5, 7, (0.95, 0.85, 0.0)),
        (7, 9, (0.55, 1.0, 0.0)),
        (6, 8, (0.0, 1.0, 0.35)),
        (8, 10, (0.0, 0.95, 0.85)),
        (5, 11, (0.0, 0.55, 1.0)),
        (6, 12, (0.25, 0.25, 1.0)),
        (11, 12, (0.65, 0.0, 1.0)),
        (11, 13, (1.0, 0.0, 0.85)),
        (13, 15, (1.0, 0.0, 0.45)),
        (12, 14, (0.0, 0.85, 1.0)),
        (14, 16, (0.45, 0.85, 1.0)),
        (0, 1, (1.0, 0.2, 0.6)),
        (0, 2, (0.8, 0.2, 1.0)),
    ]
    limb_rad = max(2.5, min(h, w) * 0.0065)
    for kp in kpts_list:
        for idx_a, idx_b, rgb_col in limb_pairs:
            pa, pb = kp[idx_a], kp[idx_b]
            if len(pa) >= 3 and len(pb) >= 3 and float(pa[2]) > 0.2 and float(pb[2]) > 0.2:
                seg = _capsule_sdf_2d(yy, xx, pa[1], pa[0], pb[1], pb[0], limb_rad)
                for c_i in range(3):
                    pose_canvas[:, c_i:c_i + 1] = torch.maximum(pose_canvas[:, c_i:c_i + 1], seg * float(rgb_col[c_i]))
        for j_idx, pt in enumerate(kp):
            if len(pt) >= 3 and float(pt[2]) > 0.2:
                j_dot = _capsule_sdf_2d(yy, xx, pt[1], pt[0], pt[1], pt[0], limb_rad * 1.45)
                pose_canvas[:, 0:1] = torch.maximum(pose_canvas[:, 0:1], j_dot)
                pose_canvas[:, 1:2] = torch.maximum(pose_canvas[:, 1:2], j_dot * (0.9 if j_idx < 5 else 0.4))
                pose_canvas[:, 2:3] = torch.maximum(pose_canvas[:, 2:3], j_dot * (1.0 if j_idx < 5 else 0.2))

    combined_preview = torch.clamp(
        pose_canvas
        + torch.cat([canny_edge * 0.35, canny_edge * 0.78, canny_edge * 0.95], dim=1)
        + torch.cat([lineart * 0.55, lineart * 0.25, lineart * 0.75], dim=1),
        0.0,
        1.0,
    )
    return {
        'canny': canny_edge,
        'lineart': lineart,
        'openpose': pose_canvas,
        'keypoints': kpts_list,
        'preview_bchw': combined_preview,
    }


def _try_comfy_depth_preprocessor_1ch(img_bchw: torch.Tensor) -> tuple:
    try:
        import nodes as comfy_nodes
        mappings = getattr(comfy_nodes, 'NODE_CLASS_MAPPINGS', {}) or {}
    except Exception:
        mappings = {}
    if not mappings:
        return None, ''
    bhwc_cpu = torch.clamp(img_bchw[:1, :3].detach().cpu().float().permute(0, 2, 3, 1).contiguous(), 0.0, 1.0)
    _, h, w, _ = bhwc_cpu.shape
    res_side = max(256, min(1024, int(round(min(h, w) / 64.0) * 64)))
    for node_key in (
        'DepthAnythingV2Preprocessor',
        'DepthAnythingPreprocessor',
        'Zoe-DepthMapPreprocessor',
        'MiDaS-DepthMapPreprocessor',
    ):
        cls_obj = mappings.get(node_key)
        if cls_obj is None:
            continue
        try:
            inst = cls_obj()
            fn_name = getattr(cls_obj, 'FUNCTION', 'execute')
            fn = getattr(inst, fn_name, None)
            if not callable(fn):
                continue
            try:
                out = fn(image=bhwc_cpu, resolution=res_side)
            except TypeError:
                out = fn(bhwc_cpu)
            if isinstance(out, dict) and 'result' in out:
                out = out['result']
            if isinstance(out, (tuple, list)) and len(out) > 0 and isinstance(out[0], torch.Tensor):
                t_d = out[0].detach().cpu().float()
                if t_d.ndim == 4:
                    d_1ch = t_d[:, :, :, :3].mean(dim=-1, keepdim=True).permute(0, 3, 1, 2).contiguous()
                    d_1ch = F.interpolate(d_1ch, size=(h, w), mode='bilinear', align_corners=False)
                    d_min = d_1ch.amin(dim=(2, 3), keepdim=True)
                    d_max = d_1ch.amax(dim=(2, 3), keepdim=True)
                    if float((d_max - d_min).max().item()) > 1e-04:
                        return torch.clamp((d_1ch - d_min) / (d_max - d_min + 1e-05), 0.0, 1.0), node_key
        except Exception:
            continue
    return None, ''


def compute_depth_anything_midas_map(img_bchw: torch.Tensor) -> dict:
    _, _, h, w = img_bchw.shape
    dev = img_bchw.device

    neural_d1ch, depth_node_name = _try_comfy_depth_preprocessor_1ch(img_bchw)
    if isinstance(neural_d1ch, torch.Tensor):
        depth_smooth = neural_d1ch.to(device=dev, dtype=torch.float32)
        depth_source = f'neural:{depth_node_name}'
        print(f'[EZ-13-DEPTH] 🧠 Neural djupkarta extraherad via ComfyUI-nod ({depth_node_name}).')
        try:
            import comfy.model_management as _ez13_mm
            if hasattr(_ez13_mm, 'unload_all_models'):
                _ez13_mm.unload_all_models()
            if hasattr(_ez13_mm, 'soft_empty_cache'):
                _ez13_mm.soft_empty_cache()
        except Exception:
            pass
    else:
        depth_source = 'geometric_fallback'
        r, g, b = img_bchw[:, 0:1], img_bchw[:, 1:2], img_bchw[:, 2:3]
        luma = 0.299 * r + 0.587 * g + 0.114 * b

        fine_blur = _gaussian_blur_2d(luma, 1.5)
        mid_blur = _gaussian_blur_2d(luma, 6.0)
        coarse_blur = _gaussian_blur_2d(luma, 18.0)
        local_detail = (luma - fine_blur).abs() * 3.2 + (fine_blur - mid_blur).abs() * 2.1
        local_contrast = _gaussian_blur_2d(torch.clamp(local_detail, 0.0, 1.0), 8.0)

        max_rgb = torch.maximum(r, torch.maximum(g, b))
        min_rgb = torch.minimum(r, torch.minimum(g, b))
        saturation = (max_rgb - min_rgb) / (max_rgb + 1e-05)
        warmth = torch.clamp((r - b) * 0.65 + 0.5, 0.0, 1.0)
        atmo_near = _gaussian_blur_2d(0.55 * saturation + 0.45 * warmth, 10.0)

        yy = torch.linspace(0.0, 1.0, h, device=dev).view(1, 1, h, 1).expand(1, 1, h, w)
        b_sz = max(2, min(h, w) // 16)
        bg_col = 0.5 * (img_bchw[:, :, :b_sz, :].mean(dim=(2, 3), keepdim=True) + img_bchw[:, :, :, :b_sz].mean(dim=(2, 3), keepdim=True))
        fg_sil = torch.clamp((torch.sqrt(((img_bchw - bg_col) ** 2).sum(dim=1, keepdim=True) + 1e-06) - 0.08) / 0.24, 0.0, 1.0)

        raw_depth = (
            0.36 * fg_sil
            + 0.26 * yy
            + 0.22 * local_contrast
            + 0.10 * atmo_near
            + 0.06 * (1.0 - coarse_blur)
        )
        d_min = raw_depth.amin(dim=(2, 3), keepdim=True)
        d_max = raw_depth.amax(dim=(2, 3), keepdim=True)
        depth_norm = torch.clamp((raw_depth - d_min) / (d_max - d_min + 1e-05), 0.0, 1.0)
        depth_smooth = _gaussian_blur_2d(depth_norm, 2.2)

    dz_dx = F.pad(depth_smooth[:, :, :, 1:] - depth_smooth[:, :, :, :-1], (0, 1, 0, 0)) * 6.0
    dz_dy = F.pad(depth_smooth[:, :, 1:, :] - depth_smooth[:, :, :-1, :], (0, 0, 0, 1)) * 6.0
    nz = torch.ones_like(dz_dx)
    norm_len = torch.sqrt(dz_dx * dz_dx + dz_dy * dz_dy + nz * nz + 1e-06)
    normal_bchw = torch.cat([(-dz_dx / norm_len) * 0.5 + 0.5, (-dz_dy / norm_len) * 0.5 + 0.5, (nz / norm_len) * 0.5 + 0.5], dim=1)

    d_r = torch.clamp(depth_smooth * 1.35 - 0.15, 0.0, 1.0)
    d_g = torch.clamp(1.0 - (depth_smooth - 0.55).abs() * 2.1, 0.0, 1.0)
    d_b = torch.clamp((1.0 - depth_smooth) * 1.25, 0.0, 1.0)
    depth_color_bchw = torch.clamp(0.78 * torch.cat([d_r, d_g, d_b], dim=1) + 0.22 * normal_bchw, 0.0, 1.0)
    return {
        'depth_1ch': depth_smooth,
        'normal_bchw': normal_bchw,
        'preview_bchw': depth_color_bchw,
        'source': depth_source,
    }


def _detect_primary_face_geometry(img_bchw: torch.Tensor):
    _, _, h, w = img_bchw.shape
    dev = img_bchw.device
    kpts = _detect_skeletal_keypoints_rcnn(img_bchw[0], conf_thresh=0.30)
    if kpts:
        kp = kpts[0]
        nose, l_eye, r_eye = kp[0], kp[1], kp[2]
        if float(nose[2]) > 0.2 and float(l_eye[2]) > 0.2 and float(r_eye[2]) > 0.2:
            eye_cx = 0.5 * (float(l_eye[0]) + float(r_eye[0]))
            eye_cy = 0.5 * (float(l_eye[1]) + float(r_eye[1]))
            eye_dist = max(14.0, math.hypot(float(l_eye[0]) - float(r_eye[0]), float(l_eye[1]) - float(r_eye[1])))
            angle_rad = math.atan2(float(l_eye[1]) - float(r_eye[1]), float(l_eye[0]) - float(r_eye[0]))
            cx = 0.65 * eye_cx + 0.35 * float(nose[0])
            cy = eye_cy + 0.35 * eye_dist
            rx = max(20.0, eye_dist * 1.45)
            ry = max(24.0, eye_dist * 1.85)
            return {'cx': cx, 'cy': cy, 'rx': rx, 'ry': ry, 'eye_dist': eye_dist, 'angle': angle_rad, 'valid_kpt': True, 'kpt': kp}

    zones = _compute_neural_anatomy_zones(img_bchw)
    face_m = zones['face']
    w_sum = float(face_m.sum().item())
    if w_sum > 25.0:
        yy = torch.arange(h, dtype=torch.float32, device=dev).view(1, 1, h, 1)
        xx = torch.arange(w, dtype=torch.float32, device=dev).view(1, 1, 1, w)
        cx = float((face_m * xx).sum().item() / w_sum)
        cy = float((face_m * yy).sum().item() / w_sum)
        rx = max(24.0, math.sqrt(w_sum) * 0.65)
        ry = max(28.0, math.sqrt(w_sum) * 0.82)
        return {'cx': cx, 'cy': cy, 'rx': rx, 'ry': ry, 'eye_dist': rx * 0.68, 'angle': 0.0, 'valid_kpt': False, 'kpt': None}

    return {'cx': w * 0.5, 'cy': h * 0.28, 'rx': w * 0.16, 'ry': h * 0.20, 'eye_dist': w * 0.10, 'angle': 0.0, 'valid_kpt': False, 'kpt': None}



def _detect_upstream_or_graph_01_t2i_lock(bus: dict) -> bool:
    if isinstance(bus, dict) and bool(bus.get('canvas_01_executed', False)):
        return str(bus.get('canvas_01_generation_mode', '') or '').strip().upper().startswith('T2I')
    try:
        from server import PromptServer
        ps = getattr(PromptServer, 'instance', None)
        pq = getattr(ps, 'prompt_queue', None) if ps is not None else None
        running = getattr(pq, 'currently_running', None) if pq is not None else None
        if isinstance(running, dict) and len(running) > 0:
            active_item = next(iter(running.values()))
            prompt_graph = None
            if isinstance(active_item, (list, tuple)):
                for elem in active_item:
                    if isinstance(elem, dict) and any(isinstance(v, dict) and 'class_type' in v for v in elem.values()):
                        prompt_graph = elem
                        break
            elif hasattr(active_item, 'prompt') and isinstance(getattr(active_item, 'prompt'), dict):
                prompt_graph = getattr(active_item, 'prompt')
            if isinstance(prompt_graph, dict):
                for node_def in prompt_graph.values():
                    if not isinstance(node_def, dict):
                        continue
                    ct = str(node_def.get('class_type', '') or '')
                    if 'CanvasIngest' in ct or 'StudioIngestAndCanvas' in ct or 'EZ_01' in ct:
                        n_inp = node_def.get('inputs') if isinstance(node_def.get('inputs'), dict) else {}
                        gm = n_inp.get('generation_mode')
                        if isinstance(gm, str) and gm.strip():
                            return gm.strip().upper().startswith('T2I')
    except Exception:
        pass
    return False


def _resolve_upstream_or_graph_master_duration_sec(bus: dict) -> float:
    if isinstance(bus, dict):
        direct_d = float(bus.get('duration_seconds', 0.0) or 0.0)
        if direct_d > 0.5:
            return direct_d
        if not bool(bus.get('suno_bypassed', False) or bus.get('bypass_suno_music', False)):
            suno_d = bus.get('suno_music_studio')
            if isinstance(suno_d, dict) and bool(suno_d.get('active', False)):
                s_sec = float(suno_d.get('duration_sec', 0.0) or 0.0)
                if s_sec > 0.5:
                    return s_sec
    try:
        from server import PromptServer
        ps = getattr(PromptServer, 'instance', None)
        pq = getattr(ps, 'prompt_queue', None) if ps is not None else None
        running = getattr(pq, 'currently_running', None) if pq is not None else None
        if isinstance(running, dict) and len(running) > 0:
            active_item = next(iter(running.values()))
            prompt_graph = None
            if isinstance(active_item, (list, tuple)):
                for elem in active_item:
                    if isinstance(elem, dict) and any(isinstance(v, dict) and 'class_type' in v for v in elem.values()):
                        prompt_graph = elem
                        break
            elif hasattr(active_item, 'prompt') and isinstance(getattr(active_item, 'prompt'), dict):
                prompt_graph = getattr(active_item, 'prompt')
            if isinstance(prompt_graph, dict):
                for target_keys in (('QwenVL', 'EZ_02'), ('VideoDirector', 'EZ_06')):
                    for node_def in prompt_graph.values():
                        if not isinstance(node_def, dict):
                            continue
                        ct = str(node_def.get('class_type', '') or '')
                        if any(k in ct for k in target_keys):
                            n_inp = node_def.get('inputs') if isinstance(node_def.get('inputs'), dict) else {}
                            md_val = str(n_inp.get('master_duration', '') or '').strip().lower()
                            if md_val == 'custom':
                                c_sec = float(n_inp.get('custom_duration_seconds', n_inp.get('duration_seconds', 0.0)) or 0.0)
                                if c_sec > 0.5:
                                    return c_sec
                            m_md = re.match(r'^(\d+(?:\.\d+)?)\s*-\s*second', md_val)
                            if m_md:
                                return float(m_md.group(1))
    except Exception:
        pass
    return 0.0


def _merge_omni_bundle_into_bus(bus_target: dict, bundle_src: dict, t2i_locked_by_01: bool, omni_w: int, omni_h: int) -> dict:
    b = dict(bundle_src)
    raw_has_img = bool(b.get('has_image_slots', False))
    s5_vid = b.get('slot5_reference_video')
    use_s5 = isinstance(s5_vid, torch.Tensor) and int(s5_vid.shape[0]) >= 2
    s5_aud = b.get('slot5_reference_audio')
    rp_spec_b = b.get('h3_refmod_spec') if isinstance(b.get('h3_refmod_spec'), dict) else None
    rp_is_explicit_ez13_b = bool(
        isinstance(rp_spec_b, dict)
        and bool(rp_spec_b.get('explicit_ez13_refpack', False))
        and not bool(rp_spec_b.get('auto_bridged_from_ez15', False))
        and (
            str(rp_spec_b.get('file', 'None') or 'None').strip() not in ('', 'None')
            or str(rp_spec_b.get('file_b', 'None') or 'None').strip() not in ('', 'None')
        )
    )
    if bool(bus_target.get('bypass_refpack_builder', False)) and not rp_is_explicit_ez13_b:
        rp_spec_b = None
        b['h3_refpack_spec'] = None
        b['h3_refmod_spec'] = None
        b['t2i_free_refpack_mode'] = False
        if bool(b.get('slot1_from_refpack', False)):
            b['master_composite_image'] = None
            b['raw_slot1_fullres'] = None
            b['clean_slot1_image'] = None
            b['slot1_character_ref_image'] = None
            b['has_slot1_image'] = False
            b['slot1_from_refpack'] = False
            if not bool(bus_target.get('has_direct_01_source_image', False)):
                bus_target['ingest_image'] = None
                bus_target['has_source_image'] = False
        if bool(b.get('slot2_from_refpack', False)):
            b['slot2_person_image'] = None
            b['slot2_raw_fullres_image'] = None
            b['slot2_face_crop'] = None
            b['slot2_from_refpack'] = False
            bus_target['ref_image_2_person'] = None
            bus_target['has_ref_image_2'] = False
        if bool(b.get('slot3_from_refpack', False)):
            b['slot3_clothing_image'] = None
            b['slot3_raw_image'] = None
            b['slot3_from_refpack'] = False
            bus_target['ref_image_3_clothing'] = None
            bus_target['has_ref_image_3'] = False
        if bool(b.get('slot4_from_refpack', False)):
            b['slot4_background_image'] = None
            b['slot4_from_refpack'] = False
            bus_target['ref_image_4_background'] = None
            bus_target['has_ref_image_4'] = False
    has_active_refpack_b = False
    if rp_spec_b and str(rp_spec_b.get('file', 'None')) not in ('', 'None'):
        try:
            from .engine_ez_h3_refpack import is_refpack_entry_enabled
            _rp_filt_b = str(rp_spec_b.get('role_filter', 'ALL') or 'ALL')
            _rp_en_b = rp_spec_b.get('enabled_roles') if isinstance(rp_spec_b.get('enabled_roles'), dict) else None
            _rp_dis_b = rp_spec_b.get('disabled_slots', '')
            has_active_refpack_b = any(
                is_refpack_entry_enabled(r_vis, role_filter=_rp_filt_b, enabled_roles=_rp_en_b, disabled_slots=_rp_dis_b)
                for r_vis in ('character', 'outfit', 'location', 'item', 'style')
            )
        except Exception:
            has_active_refpack_b = True
    if t2i_locked_by_01 and not has_active_refpack_b:
        b['master_composite_image'] = None
        b['raw_slot1_fullres'] = None
        b['clean_slot1_image'] = None
        b['slot1_character_ref_image'] = None
        b['slot2_person_image'] = None
        b['slot2_raw_fullres_image'] = None
        b['slot2_face_crop'] = None
        b['slot3_clothing_image'] = None
        b['slot3_raw_image'] = None
        b['slot4_background_image'] = None
        b['has_image_slots'] = False
        b['has_inpaint_mask'] = False
        b['suppressed_by_01_t2i'] = True
        b['t2i_free_refpack_mode'] = False
        if not use_s5:
            b['prompt_directives'] = ''
        bus_target['omni_reference_bundle'] = b
        c01_gm = str(bus_target.get('canvas_01_generation_mode') or 'T2I (Empty Canvas)')
        bus_target['generation_mode'] = c01_gm
        bus_target['canvas_01_executed'] = True
        bus_target['canvas_01_generation_mode'] = c01_gm
        bus_target['ingest_image'] = None
        bus_target['has_source_image'] = False
        bus_target['ref_image_2_person'] = None
        bus_target['ref_image_3_clothing'] = None
        bus_target['ref_image_4_background'] = None
        bus_target['has_ref_image_2'] = False
        bus_target['has_ref_image_3'] = False
        bus_target['has_ref_image_4'] = False
    elif t2i_locked_by_01 and has_active_refpack_b:
        b['master_composite_image'] = None
        b['raw_slot1_fullres'] = None
        b['clean_slot1_image'] = None
        b['slot1_character_ref_image'] = None
        b['has_slot1_image'] = False
        b['has_slot1_or_slot4_canvas'] = False
        b['has_inpaint_mask'] = False
        b['suppressed_by_01_t2i'] = False
        b['t2i_free_refpack_mode'] = True
        bus_target['omni_reference_bundle'] = b
        c01_gm = str(bus_target.get('canvas_01_generation_mode') or 'T2I (Empty Canvas)')
        bus_target['generation_mode'] = c01_gm
        bus_target['canvas_01_executed'] = True
        bus_target['canvas_01_generation_mode'] = c01_gm
        bus_target['ingest_image'] = None
        bus_target['has_source_image'] = False
        s2_t = b.get('slot2_person_image')
        s3_t = b.get('slot3_clothing_image')
        s4_t = b.get('slot4_background_image')
        same_1_3 = bool(b.get('slot3_same_as_slot1', False))
        bus_target['ref_image_2_person'] = s2_t if isinstance(s2_t, torch.Tensor) else None
        bus_target['has_ref_image_2'] = isinstance(s2_t, torch.Tensor)
        bus_target['ref_image_3_clothing'] = s3_t if (isinstance(s3_t, torch.Tensor) and not same_1_3) else None
        bus_target['has_ref_image_3'] = bool(isinstance(s3_t, torch.Tensor) and not same_1_3)
        bus_target['ref_image_4_background'] = s4_t if isinstance(s4_t, torch.Tensor) else None
        bus_target['has_ref_image_4'] = isinstance(s4_t, torch.Tensor)
    else:
        b['suppressed_by_01_t2i'] = False
        b['t2i_free_refpack_mode'] = False
        bus_target['omni_reference_bundle'] = b
        if raw_has_img and isinstance(b.get('master_composite_image'), torch.Tensor):
            c01_has_own_src = bool(bus_target.get('canvas_01_executed', False)) and bool(bus_target.get('has_source_image', False)) and isinstance(bus_target.get('ingest_image'), torch.Tensor)
            if not c01_has_own_src:
                bus_target['ingest_image'] = b['master_composite_image']
                bus_target['has_source_image'] = True
                bus_target['base_width'] = int(omni_w)
                bus_target['base_height'] = int(omni_h)
                bus_target['source_aspect_ratio'] = round(float(omni_w) / max(1.0, float(omni_h)), 5)
            if not str(bus_target.get('generation_mode', '') or '').strip().upper().startswith('I2I'):
                bus_target['generation_mode'] = 'I2I_From_Source_Image'
        else:
            if not bool(bus_target.get('canvas_01_executed', False)) and 'generation_mode' not in bus_target:
                bus_target['ingest_image'] = None
                bus_target['has_source_image'] = False
                bus_target['generation_mode'] = 'T2I_Generate_New_Image'
        s2_t = b.get('slot2_person_image')
        s3_t = b.get('slot3_clothing_image')
        s4_t = b.get('slot4_background_image')
        same_1_3 = bool(b.get('slot3_same_as_slot1', False))
        if isinstance(s2_t, torch.Tensor):
            bus_target['ref_image_2_person'] = s2_t
            bus_target['has_ref_image_2'] = True
        elif not bool(bus_target.get('canvas_01_executed', False)):
            bus_target.pop('ref_image_2_person', None)
            bus_target['has_ref_image_2'] = False
        if isinstance(s3_t, torch.Tensor) and not same_1_3:
            bus_target['ref_image_3_clothing'] = s3_t
            bus_target['has_ref_image_3'] = True
        if isinstance(s4_t, torch.Tensor):
            bus_target['ref_image_4_background'] = s4_t
            bus_target['has_ref_image_4'] = True
    if use_s5:
        s5_act_dur = float(b.get('slot5_actual_duration_sec', b.get('slot5_duration_seconds', 0.0)) or 0.0)
        s5_entry_b = max(0.0, float(b.get('slot5_timeline_entry_sec', 0.0) or 0.0))
        bus_target['reference_motion_video'] = s5_vid
        bus_target['has_reference_motion_video'] = True
        bus_target['slot5_start_offset_sec'] = float(b.get('slot5_start_offset_sec', 0.0) or 0.0)
        bus_target['slot5_duration_mode'] = str(b.get('slot5_duration_mode', ''))
        bus_target['slot5_duration_seconds'] = float(b.get('slot5_duration_seconds', 0.0) or 0.0)
        bus_target['slot5_actual_duration_sec'] = float(s5_act_dur)
        bus_target['slot5_clip_exhausted'] = bool(b.get('slot5_clip_exhausted', False))
        bus_target['slot5_follow_master_duration'] = bool(b.get('slot5_follow_master_duration', True))
        bus_target['slot5_match_full_video'] = bool(b.get('slot5_match_full_video', False))
        bus_target['slot5_loaded_duration_sec'] = float(s5_act_dur if s5_act_dur > 0.1 else float(b.get('slot5_duration_seconds', 0.0) or 0.0))
        bus_target['slot5_motion_strength'] = float(b.get('slot5_motion_strength', 0.65) or 0.65)
        bus_target['slot5_focus_mode'] = str(b.get('slot5_focus_mode', ''))
        bus_target['slot5_timeline_entry_sec'] = s5_entry_b
        bus_target['slot5_timeline_exit_sec'] = round(s5_entry_b + s5_act_dur, 3) if s5_act_dur > 0.1 else float(b.get('slot5_timeline_exit_sec', 0.0) or 0.0)
        bus_target['slot5_prompt_only_zero_latent'] = bool(b.get('slot5_prompt_only_zero_latent', False))
        bus_target['slot5_action_only_override'] = bool(b.get('slot5_action_only_override', False))
        bus_target['slot5_action_keyframes'] = b.get('slot5_action_keyframes')
        bus_target['slot5_kinematic_telemetry'] = dict(b.get('slot5_kinematic_telemetry') or {})
        bus_target['slot5_video_path'] = str(b.get('slot5_video_path', '') or '')
        bus_target['slot5_ref_video_count'] = int(b.get('slot5_ref_video_count', 1) or 1)
        bus_target['slot5_ref_video_sources'] = list(b.get('slot5_ref_video_sources') or [])
        bus_target['slot5_ref_video_combine_mode'] = str(b.get('slot5_ref_video_combine_mode', SLOT5_REF_VIDEO_COMBINE_MODES[0]))
        if isinstance(s5_aud, dict):
            bus_target['reference_video_audio'] = s5_aud
        else:
            bus_target.pop('reference_video_audio', None)
    rm_spec_b = b.get('h3_refpack_spec') or b.get('h3_refmod_spec')
    if isinstance(rm_spec_b, dict) and rm_spec_b:
        bus_target['h3_refpack_spec'] = dict(rm_spec_b)
        bus_target['h3_refmod_spec'] = dict(rm_spec_b)
    else:
        bus_target.pop('h3_refpack_spec', None)
        bus_target.pop('h3_refmod_spec', None)
    return bus_target


H3_REFPACK_ROLE_FILTERS = [
    'ALL',
    'character',
    'character+voice',
    'character+outfit',
    'outfit',
    'location',
    'item',
    'style',
    'audio',
]

H3_REFPACK_STEP_CURVES = [
    'constant',
    'front_loaded_0_65',
    'front_loaded_0_45',
    'early_anchor_0_45',
    'taper_out_0_85',
    'mid_late_20_100',
    'pulse_15_80',
    'decay_3stage',
]

H3_REFMOD_STEP_CURVES = list(H3_REFPACK_STEP_CURVES)


def list_h3_refpacks(include_none: bool = True):
    try:
        from .engine_ez_h3_refpack import list_h3_refpacks as _list_h3_refpacks_impl
        return _list_h3_refpacks_impl(include_none=include_none, include_legacy_refmods=True)
    except Exception:
        return ['None'] if include_none else []


def list_h3_refmods(include_none: bool = True):
    return list_h3_refpacks(include_none=include_none)


def _build_h3_refmod_enabled_roles_dict(
    h3_refpack_use_character: bool = True,
    h3_refpack_use_outfit: bool = True,
    h3_refpack_use_location: bool = True,
    h3_refpack_use_item: bool = True,
    h3_refpack_use_style: bool = True,
    h3_refpack_use_voice: bool = True,
) -> dict:
    return {
        'character': bool(True if h3_refpack_use_character is None else h3_refpack_use_character),
        'outfit': bool(True if h3_refpack_use_outfit is None else h3_refpack_use_outfit),
        'location': bool(True if h3_refpack_use_location is None else h3_refpack_use_location),
        'item': bool(True if h3_refpack_use_item is None else h3_refpack_use_item),
        'style': bool(True if h3_refpack_use_style is None else h3_refpack_use_style),
        'audio': bool(True if h3_refpack_use_voice is None else h3_refpack_use_voice),
    }


def _freeze_refpack_spec_for_cache(spec_obj) -> tuple:
    if not isinstance(spec_obj, dict):
        return None
    frozen_items = []
    for k, v in sorted(spec_obj.items(), key=lambda kv: str(kv[0])):
        if k == 'live_rgb_slots':
            continue
        if isinstance(v, dict):
            frozen_items.append((k, tuple(sorted((str(dk), dv) for dk, dv in v.items()))))
        elif isinstance(v, (list, tuple, set)):
            frozen_items.append((k, tuple(str(x) for x in v)))
        else:
            frozen_items.append((k, v))
    return tuple(frozen_items)


def _build_h3_refmod_spec_dict(
    h3_refmod_file: str = 'None',
    h3_refmod_strength: float = 1.0,
    h3_refmod_copies: int = 1,
    h3_refmod_b_file: str = 'None',
    h3_refmod_axis: float = 0.0,
    h3_refmod_step_curve: str = 'constant',
    h3_refmod_save_name: str = '',
    h3_refmod_prompt_hint: str = '',
    h3_refpack_file: str = None,
    h3_refpack_role_filter: str = 'ALL',
    h3_refpack_strength: float = None,
    h3_refpack_copies: int = None,
    h3_refpack_b_file: str = None,
    h3_refpack_axis: float = None,
    h3_refpack_step_curve: str = None,
    h3_refpack_prompt_hint: str = None,
    h3_refpack_use_character: bool = True,
    h3_refpack_use_outfit: bool = True,
    h3_refpack_use_location: bool = True,
    h3_refpack_use_item: bool = True,
    h3_refpack_use_style: bool = True,
    h3_refpack_use_voice: bool = True,
    h3_refpack_disabled_slots: str = '',
):
    rp_a = str(h3_refpack_file or 'None').strip() if h3_refpack_file is not None else None
    rm_a = str(h3_refmod_file or 'None').strip()
    f_a = rp_a if rp_a is not None else rm_a

    rp_b = str(h3_refpack_b_file or 'None').strip() if h3_refpack_b_file is not None else None
    rm_b = str(h3_refmod_b_file or 'None').strip()
    f_b = rp_b if rp_b is not None else rm_b

    sv = str(h3_refmod_save_name or '').strip()
    has_active = (f_a not in ('', 'None')) or (f_b not in ('', 'None')) or bool(sv)
    if not has_active:
        return None
    eff_str = h3_refpack_strength if h3_refpack_strength is not None else (h3_refmod_strength if h3_refmod_strength is not None else 1.0)
    eff_cop = h3_refpack_copies if h3_refpack_copies is not None else (h3_refmod_copies if h3_refmod_copies is not None else 1)
    eff_ax = h3_refpack_axis if h3_refpack_axis is not None else (h3_refmod_axis if h3_refmod_axis is not None else 0.0)
    eff_curve = h3_refpack_step_curve if h3_refpack_step_curve else (h3_refmod_step_curve or 'constant')
    eff_hint = h3_refpack_prompt_hint if (h3_refpack_prompt_hint is not None and str(h3_refpack_prompt_hint).strip()) else (h3_refmod_prompt_hint or '')
    is_explicit_ez13 = (
        (rp_a is not None and rp_a not in ('', 'None'))
        or (rp_b is not None and rp_b not in ('', 'None'))
    )
    return {
        'file': f_a,
        'file_b': f_b,
        'role_filter': str(h3_refpack_role_filter or 'ALL').strip(),
        'enabled_roles': _build_h3_refmod_enabled_roles_dict(
            h3_refpack_use_character=h3_refpack_use_character,
            h3_refpack_use_outfit=h3_refpack_use_outfit,
            h3_refpack_use_location=h3_refpack_use_location,
            h3_refpack_use_item=h3_refpack_use_item,
            h3_refpack_use_style=h3_refpack_use_style,
            h3_refpack_use_voice=h3_refpack_use_voice,
        ),
        'disabled_slots': str(h3_refpack_disabled_slots or '').strip(),
        'strength': float(eff_str),
        'copies': max(1, min(4, int(eff_cop or 1))),
        'axis': max(-1.0, min(1.0, float(eff_ax or 0.0))),
        'step_curve': str(eff_curve or 'constant').strip(),
        'save_name': sv,
        'prompt_hint': str(eff_hint or '').strip(),
        'explicit_ez13_refpack': bool(is_explicit_ez13),
    }


def _detect_graph_switchboard_14_bypass_flags() -> dict:
    """
    Inspects the active ComfyUI running prompt graph for an `EZ [14]` Pipeline Switchboard
    node so upstream nodes (`EZ [13]`, `EZ [04]`, `EZ [06]`) immediately honor `[15] RefPack`
    and `[13] Omni-Ref` BYPASS toggles even when `[14]` sits downstream in the execution order.
    """
    out = {'bypass_refpack_builder': False, 'bypass_omni_reference': False}
    try:
        from server import PromptServer
        ps = getattr(PromptServer, 'instance', None)
        pq = getattr(ps, 'prompt_queue', None) if ps is not None else None
        running = getattr(pq, 'currently_running', None) if pq is not None else None
        if not (isinstance(running, dict) and len(running) > 0):
            return out
        active_item = next(iter(running.values()))
        prompt_graph = None
        if isinstance(active_item, (list, tuple)):
            for elem in active_item:
                if isinstance(elem, dict) and any(isinstance(v, dict) and 'class_type' in v for v in elem.values()):
                    prompt_graph = elem
                    break
        elif hasattr(active_item, 'prompt') and isinstance(getattr(active_item, 'prompt'), dict):
            prompt_graph = getattr(active_item, 'prompt')
        if not isinstance(prompt_graph, dict):
            return out
        for node_def in prompt_graph.values():
            if not isinstance(node_def, dict):
                continue
            ct = str(node_def.get('class_type', '') or '')
            if 'PipelineSwitchboard' not in ct and 'EZ_14' not in ct:
                continue
            n_inp = node_def.get('inputs') if isinstance(node_def.get('inputs'), dict) else {}
            v_rp = n_inp.get('enable_refpack_builder_15', True)
            if v_rp is False or str(v_rp).strip().lower() in ('false', '0', 'off', 'bypass'):
                out['bypass_refpack_builder'] = True
            v_omni = n_inp.get('enable_omni_reference_13', True)
            if v_omni is False or str(v_omni).strip().lower() in ('false', '0', 'off', 'bypass'):
                out['bypass_omni_reference'] = True
    except Exception:
        pass
    return out


def _detect_active_graph_refpack_builder_15() -> dict:
    """
    Inspects the active ComfyUI running prompt graph for an active (non-bypassed)
    `EZCinematrixRefPackBuilder` (`EZ [15]`) node so that even when the user wires
    images into a standalone `EZ [15]` rig and leaves `EZ [13].h3_refpack_file = 'None'`,
    `EZ [13]` automatically bridges `pack_name`, metadata settings, and upstream
    `LoadImage` slot filenames (`character_1`, `outfit`, `location`, `item`, `style`).
    """
    try:
        from server import PromptServer
        ps = getattr(PromptServer, 'instance', None)
        pq = getattr(ps, 'prompt_queue', None) if ps is not None else None
        running = getattr(pq, 'currently_running', None) if pq is not None else None
        if not (isinstance(running, dict) and len(running) > 0):
            return {}
        active_item = next(iter(running.values()))
        prompt_graph = None
        if isinstance(active_item, (list, tuple)):
            for elem in active_item:
                if isinstance(elem, dict) and any(isinstance(v, dict) and 'class_type' in v for v in elem.values()):
                    prompt_graph = elem
                    break
        elif hasattr(active_item, 'prompt') and isinstance(getattr(active_item, 'prompt'), dict):
            prompt_graph = getattr(active_item, 'prompt')
        if not isinstance(prompt_graph, dict):
            return {}

        for node_def in prompt_graph.values():
            if not isinstance(node_def, dict):
                continue
            ct = str(node_def.get('class_type', '') or '')
            if 'RefPackBuilder' not in ct and 'EZ_15' not in ct:
                continue
            n_inp = node_def.get('inputs') if isinstance(node_def.get('inputs'), dict) else {}
            has_wired_ref_slot = any(
                isinstance(n_inp.get(k), (list, tuple)) and len(n_inp.get(k)) >= 1
                for k in ('character_1', 'character_2', 'character_3', 'outfit', 'location', 'item', 'style', 'voice_audio')
            )
            if not has_wired_ref_slot:
                continue
            raw_pack = str(n_inp.get('pack_name', '') or '').strip()
            if not raw_pack:
                continue
            bex_ext = bool(n_inp.get('bexplains_references_ext', False))
            ext = '.references.safetensors' if bex_ext else '.safetensors'
            from .engine_ez_h3_refpack import sanitize_refpack_stem
            clean_stem = sanitize_refpack_stem(raw_pack)
            if not clean_stem:
                continue

            slot_files = {}
            downstream_capture_roles = []
            has_upstream_voice_loader = False
            for slot_k, role_k in (
                ('character_1', 'character'),
                ('character_2', 'character_2'),
                ('character_3', 'character_3'),
                ('outfit', 'outfit'),
                ('location', 'location'),
                ('item', 'item'),
                ('style', 'style'),
            ):
                link_val = n_inp.get(slot_k)
                if isinstance(link_val, (list, tuple)) and len(link_val) >= 1:
                    src_node = prompt_graph.get(str(link_val[0])) or prompt_graph.get(link_val[0])
                    if isinstance(src_node, dict):
                        s_ct = str(src_node.get('class_type', '') or '')
                        s_in = src_node.get('inputs') if isinstance(src_node.get('inputs'), dict) else {}
                        if 'LoadImage' in s_ct and isinstance(s_in.get('image'), str) and s_in.get('image').strip():
                            slot_files[role_k] = s_in['image'].strip()
                        elif any(k_ds in s_ct for k_ds in ('Krea2ThreeStageSampler', 'EZ_04', 'TemporalSampler', 'EZ_07', 'Upscaler', 'EZ_08', 'SceneCoverage', 'EZ_16')):
                            downstream_capture_roles.append(role_k)
            voice_link = n_inp.get('voice_audio')
            if isinstance(voice_link, (list, tuple)) and len(voice_link) >= 1:
                v_node = prompt_graph.get(str(voice_link[0])) or prompt_graph.get(voice_link[0])
                if isinstance(v_node, dict):
                    v_ct = str(v_node.get('class_type', '') or '')
                    if not any(k_ds in v_ct for k_ds in ('TemporalSampler', 'EZ_07', 'Upscaler', 'EZ_08')):
                        has_upstream_voice_loader = True
            if not slot_files and not has_upstream_voice_loader:
                continue

            return {
                'active': True,
                'pack_stem': clean_stem,
                'file': f'{clean_stem}{ext}',
                'bexplains_suffix': bex_ext,
                'prompt_hint': str(n_inp.get('prompt_hint', '') or '').strip(),
                'strength': float(n_inp.get('default_strength', 1.0) if n_inp.get('default_strength') is not None else 1.0),
                'copies': max(1, min(4, int(n_inp.get('default_copies', 1) or 1))),
                'step_curve': str(n_inp.get('step_curve', 'constant') or 'constant').strip(),
                'slot_files': slot_files,
                'has_downstream_capture': bool(len(downstream_capture_roles) > 0),
                'downstream_capture_roles': downstream_capture_roles,
            }
    except Exception:
        pass
    return {}


def _detect_and_sanitize_foreign_subject_in_location_bchw(s4_bchw: torch.Tensor) -> tuple:
    """
    Detects if a Location / Slot #4 background reference image contains a foreign person/character
    (including non-warm neon/blue/cyborg skin tones, helmets, or armor) and erases the foreign
    character silhouette via multi-scale masked boundary propagation so foreign outfits, bodies,
    arms, heads, or props never contaminate the primary character or scene background.
    """
    if not isinstance(s4_bchw, torch.Tensor) or s4_bchw.ndim != 4 or int(s4_bchw.shape[2]) < 32 or int(s4_bchw.shape[3]) < 32:
        return (s4_bchw, False)
    try:
        (_, _, bh, bw) = s4_bchw.shape
        dev = s4_bchw.device
        fg_mask_4, fg_src_4, fg_clean_4 = extract_layerdiffusion_foreground_alpha_with_source(
            s4_bchw,
            None,
            False,
            feather_radius=5.0,
            allow_neural_download=False,
        )
        yy = torch.linspace(0.0, 1.0, bh, device=dev).view(1, 1, bh, 1).expand(1, 1, bh, bw)
        xx = torch.linspace(0.0, 1.0, bw, device=dev).view(1, 1, 1, bw).expand(1, 1, bh, bw)
        mask_11hw = None
        det_reason = str(fg_src_4 or 'none')

        # 1. Neural / GrabCut foreground alpha when clean
        if fg_clean_4 and isinstance(fg_mask_4, torch.Tensor) and fg_mask_4.ndim == 4:
            bin_m = (fg_mask_4 > 0.38).float()
            area_r = float(bin_m.mean().item())
            if 0.020 <= area_r <= 0.72:
                mask_11hw = fg_mask_4.to(device=dev, dtype=torch.float32)

        # 2. Skin-tone-agnostic 17-joint Keypoint R-CNN skeletal detection (catches blue/cyan neon skin, cyborgs, armor)
        try:
            kpts_4 = _detect_skeletal_keypoints_rcnn(s4_bchw[0], conf_thresh=0.20)
        except Exception:
            kpts_4 = []
        if isinstance(kpts_4, list) and len(kpts_4) > 0:
            kpt_union = torch.zeros((1, 1, bh, bw), dtype=torch.float32, device=dev)
            any_valid_kpt = False
            for kp_arr in kpts_4:
                valid_pts = [
                    (float(pt[0]) / max(1.0, float(bw)), float(pt[1]) / max(1.0, float(bh)))
                    for pt in kp_arr
                    if len(pt) >= 3 and float(pt[2]) >= 0.16
                ]
                if len(valid_pts) >= 3:
                    any_valid_kpt = True
                    xs = [p[0] for p in valid_pts]
                    ys = [p[1] for p in valid_pts]
                    min_x, max_x = min(xs), max(xs)
                    min_y, max_y = min(ys), max(ys)
                    span_x = max(0.08, max_x - min_x)
                    span_y = max(0.14, max_y - min_y)
                    pad_x = max(0.09, span_x * 0.52)
                    pad_top = max(0.09, span_y * 0.24)
                    pad_bot = max(0.12, span_y * 0.28)
                    box_m = (
                        (xx >= max(0.0, min_x - pad_x))
                        & (xx <= min(1.0, max_x + pad_x))
                        & (yy >= max(0.0, min_y - pad_top))
                        & (yy <= min(1.0, max_y + pad_bot))
                    ).float()
                    kpt_union = torch.maximum(kpt_union, box_m)
            if any_valid_kpt:
                if isinstance(fg_mask_4, torch.Tensor) and fg_mask_4.ndim == 4:
                    fg_f = fg_mask_4.to(device=dev, dtype=torch.float32)
                    kpt_union = torch.clamp(kpt_union * (0.55 + 0.45 * (fg_f > 0.22).float()) + (fg_f * kpt_union), 0.0, 1.0)
                mask_11hw = kpt_union if mask_11hw is None else torch.maximum(mask_11hw, kpt_union)
                det_reason = f'{det_reason}+keypoint_rcnn'

        # 3. Face geometry & anatomy zones (properly converting pixel coordinates from _detect_primary_face_geometry)
        has_face_4 = False
        if mask_11hw is None:
            face_geo_4 = _detect_primary_face_geometry(s4_bchw)
            valid_face_kpt = bool(isinstance(face_geo_4, dict) and face_geo_4.get('valid_kpt', False))
            face_zone_hit = False
            if not valid_face_kpt:
                try:
                    zones_4 = _compute_neural_anatomy_zones(s4_bchw)
                    face_zone_hit = float(zones_4['face'].sum().item()) > max(45.0, float(bh * bw) * 0.0022)
                except Exception:
                    face_zone_hit = False
            has_face_4 = bool(valid_face_kpt or face_zone_hit)
            if has_face_4 and isinstance(face_geo_4, dict):
                raw_cx = float(face_geo_4.get('cx', bw * 0.5))
                raw_cy = float(face_geo_4.get('cy', bh * 0.28))
                raw_rx = float(face_geo_4.get('rx', bw * 0.12))
                raw_ry = float(face_geo_4.get('ry', bh * 0.14))
                fx = (raw_cx / max(1.0, float(bw))) if raw_cx > 1.5 else raw_cx
                fy = (raw_cy / max(1.0, float(bh))) if raw_cy > 1.5 else raw_cy
                frw = max(0.07, (raw_rx / max(1.0, float(bw))) if raw_rx > 1.5 else raw_rx)
                frh = max(0.08, (raw_ry / max(1.0, float(bh))) if raw_ry > 1.5 else raw_ry)
                body_rx = min(0.42, frw * 2.45)
                head_y0 = max(0.0, fy - frh * 1.05)
                synth_m = ((yy >= head_y0) & ((xx - fx).abs() <= body_rx)).float()
                if isinstance(fg_mask_4, torch.Tensor) and fg_mask_4.ndim == 4:
                    synth_m = torch.maximum(synth_m, (fg_mask_4.to(device=dev, dtype=torch.float32) > 0.35).float() * synth_m)
                mask_11hw = synth_m
                det_reason = f'{det_reason}+face_geo'

        # 4. Skin-tone-agnostic isolated vertical foreground figure detector (for neon/blue/stylized figures without RCNN weights)
        if mask_11hw is None:
            b_y = max(2, bh // 12)
            b_x = max(2, bw // 8)
            top_bg = s4_bchw[:, :, :b_y, :].mean(dim=(2, 3), keepdim=True)
            left_bg = s4_bchw[:, :, :, :b_x].mean(dim=(2, 3), keepdim=True)
            right_bg = s4_bchw[:, :, :, -b_x:].mean(dim=(2, 3), keepdim=True)
            perim_bg = 0.30 * top_bg + 0.35 * left_bg + 0.35 * right_bg
            c_dist = torch.sqrt(((s4_bchw[:, :3] - perim_bg[:, :3]) ** 2).sum(dim=1, keepdim=True) + 1e-06)
            sal_m = torch.clamp((c_dist - 0.14) / 0.24, 0.0, 1.0)
            y_head_0, y_head_1 = int(bh * 0.14), int(bh * 0.42)
            y_torso_0, y_torso_1 = int(bh * 0.38), int(bh * 0.72)
            y_hip_0, y_hip_1 = int(bh * 0.68), int(bh * 0.96)
            x_mid_0, x_mid_1 = int(bw * 0.30), int(bw * 0.70)
            x_out_l = max(2, int(bw * 0.15))
            x_out_r = min(bw - 2, int(bw * 0.85))
            head_m = float(sal_m[:, :, y_head_0:y_head_1, x_mid_0:x_mid_1].mean().item())
            torso_m = float(sal_m[:, :, y_torso_0:y_torso_1, x_mid_0:x_mid_1].mean().item())
            hip_m = float(sal_m[:, :, y_hip_0:y_hip_1, x_mid_0:x_mid_1].mean().item())
            side_l_m = float(sal_m[:, :, y_head_0:y_hip_1, :x_out_l].mean().item())
            side_r_m = float(sal_m[:, :, y_head_0:y_hip_1, x_out_r:].mean().item())
            top_corner_m = 0.5 * (
                float(sal_m[:, :, :b_y, :x_out_l].mean().item())
                + float(sal_m[:, :, :b_y, x_out_r:].mean().item())
            )
            side_avg = 0.5 * (side_l_m + side_r_m)
            center_col_avg = (head_m + torso_m + hip_m) / 3.0
            if (
                head_m >= 0.24
                and torso_m >= 0.30
                and hip_m >= 0.24
                and top_corner_m <= 0.16
                and side_avg <= 0.18
                and center_col_avg >= max(0.28, side_avg * 2.35)
            ):
                fig_gate = ((xx >= 0.20) & (xx <= 0.80) & (yy >= 0.08)).float()
                cand_fig = (sal_m * fig_gate > 0.24).float()
                fig_area = float(cand_fig.mean().item())
                if 0.025 <= fig_area <= 0.52:
                    mask_11hw = torch.clamp(sal_m * fig_gate, 0.0, 1.0)
                    det_reason = f'{det_reason}+central_biped_silhouette'

        if mask_11hw is None:
            return (s4_bchw, False)

        k_dil = max(15, (min(bh, bw) // 13) | 1)
        if k_dil % 2 == 0:
            k_dil += 1
        dil_m = F.max_pool2d(torch.clamp(mask_11hw, 0.0, 1.0), kernel_size=k_dil, stride=1, padding=k_dil // 2)
        soft_m = _gaussian_blur_2d(torch.clamp((dil_m - 0.15) / 0.65, 0.0, 1.0), max(8.0, min(bh, bw) * 0.025)).clamp(0.0, 1.0)
        keep_w = torch.clamp(1.0 - (dil_m > 0.22).float(), min=0.0)
        # Multi-scale masked normalized convolution fills the erased silhouette strictly from surrounding clean background pixels
        coarse_h = max(8, bh // 24)
        coarse_w = max(8, bw // 24)
        num_c = F.interpolate(s4_bchw * keep_w, size=(coarse_h, coarse_w), mode='area')
        den_c = F.interpolate(keep_w, size=(coarse_h, coarse_w), mode='area')
        for _ in range(4):
            num_c = F.avg_pool2d(num_c, kernel_size=3, stride=1, padding=1, count_include_pad=False)
            den_c = F.avg_pool2d(den_c, kernel_size=3, stride=1, padding=1, count_include_pad=False)
        bg_fill_coarse = num_c / torch.clamp(den_c, min=1e-04)
        bg_fill = F.interpolate(bg_fill_coarse, size=(bh, bw), mode='bilinear', align_corners=False)
        bg_fill = _gaussian_blur_2d(bg_fill, max(6.0, min(bh, bw) * 0.018)).clamp(0.0, 1.0)
        cleaned = torch.clamp(s4_bchw * (1.0 - soft_m) + bg_fill * soft_m, 0.0, 1.0)
        print(f'[EZ-13-SLOT4-SANITIZE] 🧹 Detekterade främmande person/figur i Slot #4 / Location ({det_reason}, face={has_face_4}) -> Raderade figuren ur miljöreferensen (0% främmande klädsel/kropp i bakgrunden)!')
        return (cleaned, True)
    except Exception:
        return (s4_bchw, False)


def sanitize_location_reference_bhwc(img_bhwc: torch.Tensor) -> tuple:
    """
    BHWC convenience wrapper around `_detect_and_sanitize_foreign_subject_in_location_bchw`
    used by both EZ [13] and EZ [15] H3 RefPack build/load so `role == 'location'` references
    never store or leak a foreign character's body, pose, or outfit.
    """
    if not isinstance(img_bhwc, torch.Tensor) or img_bhwc.ndim != 4 or int(img_bhwc.shape[1]) < 32 or int(img_bhwc.shape[2]) < 32:
        return (img_bhwc, False)
    try:
        rgb_bhwc = img_bhwc[:, :, :, :3].contiguous().to(dtype=torch.float32)
        bchw_in = rgb_bhwc.permute(0, 3, 1, 2).contiguous()
        san_bchw, had_subj = _detect_and_sanitize_foreign_subject_in_location_bchw(bchw_in)
        if had_subj and isinstance(san_bchw, torch.Tensor) and san_bchw.ndim == 4:
            clean_rgb = torch.clamp(san_bchw.permute(0, 2, 3, 1).contiguous(), 0.0, 1.0).to(device=img_bhwc.device, dtype=img_bhwc.dtype)
            if int(img_bhwc.shape[-1]) > 3:
                clean_rgb = torch.cat([clean_rgb, img_bhwc[:, :, :, 3:]], dim=-1)
            return (clean_rgb, True)
    except Exception:
        return (img_bhwc, False)
    return (img_bhwc, False)


def execute_omni_reference_studio(
    slot1_master_image: str,
    slot1_focus_mode: str,
    slot1_strength: float,
    slot1_inpaint_mask_mode: str,
    slot1_feather_radius: float,
    slot2_person_image: str,
    slot2_focus_mode: str,
    slot2_identity_strength: float,
    slot2_adetailer_denoise: float,
    slot3_clothing_image: str,
    slot3_focus_mode: str,
    slot3_ootd_strength: float,
    slot3_preserve_neck_and_hands: bool,
    slot4_background_image: str,
    slot4_focus_mode: str,
    slot4_depth_and_tile_strength: float,
    slot4_horizon_relight_match: float,
    target_width: int = 1248,
    target_height: int = 832,
    slot5_reference_video: str = 'None',
    slot5_start_offset_sec: float = 0.0,
    slot5_duration_mode: str = SLOT5_DURATION_MODES[0],
    slot5_duration_seconds: float = 0.0,
    slot5_focus_mode: str = SLOT5_FOCUS_MODES[0],
    slot5_motion_strength: float = 0.65,
    slot5_max_frames: int = 0,
    slot5_timeline_entry_sec: float = 0.0,
    opt_slot1_image: torch.Tensor = None,
    opt_slot1_mask: torch.Tensor = None,
    opt_slot2_person: torch.Tensor = None,
    opt_slot3_clothing: torch.Tensor = None,
    opt_slot4_background: torch.Tensor = None,
    opt_slot5_video: torch.Tensor = None,
    cinematrix_bus: dict = None,
    h3_refmod_file: str = 'None',
    h3_refmod_strength: float = 1.0,
    h3_refmod_copies: int = 1,
    h3_refmod_b_file: str = 'None',
    h3_refmod_axis: float = 0.0,
    h3_refmod_step_curve: str = 'constant',
    h3_refmod_save_name: str = '',
    h3_refmod_prompt_hint: str = '',
    h3_refpack_file: str = 'None',
    h3_refpack_role_filter: str = 'ALL',
    h3_refpack_strength: float = None,
    h3_refpack_copies: int = None,
    h3_refpack_b_file: str = 'None',
    h3_refpack_axis: float = None,
    h3_refpack_step_curve: str = None,
    h3_refpack_prompt_hint: str = None,
    target_format_mode: str = TARGET_FORMAT_MODES[0],
    slot5_reference_video_2: str = 'None',
    slot5_reference_video_3: str = 'None',
    slot5_reference_video_4: str = 'None',
    slot5_ref_video_paths: str = '',
    slot5_ref_video_combine_mode: str = SLOT5_REF_VIDEO_COMBINE_MODES[0],
    opt_slot5_video_2: torch.Tensor = None,
    opt_slot5_video_3: torch.Tensor = None,
    opt_slot5_video_4: torch.Tensor = None,
    h3_refpack_use_character: bool = True,
    h3_refpack_use_outfit: bool = True,
    h3_refpack_use_location: bool = True,
    h3_refpack_use_item: bool = True,
    h3_refpack_use_style: bool = True,
    h3_refpack_use_voice: bool = True,
    h3_refpack_disabled_slots: str = '',
):
    bus = dict(cinematrix_bus) if isinstance(cinematrix_bus, dict) else {}
    sb14_flags = _detect_graph_switchboard_14_bypass_flags()
    bypass_omni_13 = bool(bus.get('bypass_omni_reference', False) or sb14_flags.get('bypass_omni_reference', False))
    bypass_refpack_13 = bool(bus.get('bypass_refpack_builder', False) or sb14_flags.get('bypass_refpack_builder', False))
    if bypass_omni_13:
        bus['bypass_omni_reference'] = True
    if bypass_refpack_13:
        bus['bypass_refpack_builder'] = True
        bus.pop('h3_refpack_spec', None)
        bus.pop('h3_refmod_spec', None)
    rp_enabled_roles_dict = _build_h3_refmod_enabled_roles_dict(
        h3_refpack_use_character=h3_refpack_use_character,
        h3_refpack_use_outfit=h3_refpack_use_outfit,
        h3_refpack_use_location=h3_refpack_use_location,
        h3_refpack_use_item=h3_refpack_use_item,
        h3_refpack_use_style=h3_refpack_use_style,
        h3_refpack_use_voice=h3_refpack_use_voice,
    )
    rp_disabled_slots_str = str(h3_refpack_disabled_slots or '').strip()
    if bypass_refpack_13:
        live_rp15 = {}
        explicit_rp_a_13 = str(h3_refpack_file or 'None').strip() if h3_refpack_file is not None else 'None'
        explicit_rp_b_13 = str(h3_refpack_b_file or 'None').strip() if h3_refpack_b_file is not None else 'None'
        has_explicit_disk_rp_13 = (explicit_rp_a_13 not in ('', 'None')) or (explicit_rp_b_13 not in ('', 'None'))
        if has_explicit_disk_rp_13:
            h3_refmod_spec = _build_h3_refmod_spec_dict(
                h3_refmod_file='None',
                h3_refmod_strength=h3_refmod_strength,
                h3_refmod_copies=h3_refmod_copies,
                h3_refmod_b_file='None',
                h3_refmod_axis=h3_refmod_axis,
                h3_refmod_step_curve=h3_refmod_step_curve,
                h3_refmod_save_name='',
                h3_refmod_prompt_hint=h3_refmod_prompt_hint,
                h3_refpack_file=explicit_rp_a_13,
                h3_refpack_role_filter=h3_refpack_role_filter,
                h3_refpack_strength=h3_refpack_strength,
                h3_refpack_copies=h3_refpack_copies,
                h3_refpack_b_file=explicit_rp_b_13,
                h3_refpack_axis=h3_refpack_axis,
                h3_refpack_step_curve=h3_refpack_step_curve,
                h3_refpack_prompt_hint=h3_refpack_prompt_hint,
                h3_refpack_use_character=h3_refpack_use_character,
                h3_refpack_use_outfit=h3_refpack_use_outfit,
                h3_refpack_use_location=h3_refpack_use_location,
                h3_refpack_use_item=h3_refpack_use_item,
                h3_refpack_use_style=h3_refpack_use_style,
                h3_refpack_use_voice=h3_refpack_use_voice,
                h3_refpack_disabled_slots=rp_disabled_slots_str,
            )
            print(f"[EZ-13-REFPACK-DISK] 📦 [15] RefPack Builder är BYPASSAD i [14], men behåller aktivt disk-RefPack från [13]: PackA='{explicit_rp_a_13}' | PackB='{explicit_rp_b_13}' (filter={h3_refpack_role_filter}).")
        else:
            h3_refmod_spec = None
            raw_rp_sel_13 = str(h3_refmod_file or 'None').strip()
            if raw_rp_sel_13 not in ('', 'None'):
                print(f"[EZ-13-REFPACK-BYPASS] 🔇 [15] RefPack är AVSTÄNGT (BYPASS i [14] Switchboard) -> Ignorerar '{raw_rp_sel_13}' och blockerar all RefPack-hydrering (0% läckage till [02]/[04]/[06])!")
    else:
        h3_refmod_spec = _build_h3_refmod_spec_dict(
            h3_refmod_file=h3_refmod_file,
            h3_refmod_strength=h3_refmod_strength,
            h3_refmod_copies=h3_refmod_copies,
            h3_refmod_b_file=h3_refmod_b_file,
            h3_refmod_axis=h3_refmod_axis,
            h3_refmod_step_curve=h3_refmod_step_curve,
            h3_refmod_save_name=h3_refmod_save_name,
            h3_refmod_prompt_hint=h3_refmod_prompt_hint,
            h3_refpack_file=h3_refpack_file,
            h3_refpack_role_filter=h3_refpack_role_filter,
            h3_refpack_strength=h3_refpack_strength,
            h3_refpack_copies=h3_refpack_copies,
            h3_refpack_b_file=h3_refpack_b_file,
            h3_refpack_axis=h3_refpack_axis,
            h3_refpack_step_curve=h3_refpack_step_curve,
            h3_refpack_prompt_hint=h3_refpack_prompt_hint,
            h3_refpack_use_character=h3_refpack_use_character,
            h3_refpack_use_outfit=h3_refpack_use_outfit,
            h3_refpack_use_location=h3_refpack_use_location,
            h3_refpack_use_item=h3_refpack_use_item,
            h3_refpack_use_style=h3_refpack_use_style,
            h3_refpack_use_voice=h3_refpack_use_voice,
            h3_refpack_disabled_slots=rp_disabled_slots_str,
        )
        live_rp15 = _detect_active_graph_refpack_builder_15()
    if (not bypass_refpack_13) and h3_refmod_spec is None and live_rp15.get('active'):
        eff_str_15 = h3_refpack_strength if h3_refpack_strength is not None else live_rp15.get('strength', 1.0)
        eff_cop_15 = h3_refpack_copies if h3_refpack_copies is not None else live_rp15.get('copies', 1)
        eff_crv_15 = h3_refpack_step_curve if h3_refpack_step_curve else live_rp15.get('step_curve', 'constant')
        eff_hnt_15 = (
            str(h3_refpack_prompt_hint).strip()
            if (h3_refpack_prompt_hint is not None and str(h3_refpack_prompt_hint).strip())
            else str(live_rp15.get('prompt_hint', '') or '')
        )
        h3_refmod_spec = {
            'file': str(live_rp15['file']),
            'file_b': 'None',
            'role_filter': str(h3_refpack_role_filter or 'ALL').strip(),
            'enabled_roles': dict(rp_enabled_roles_dict),
            'disabled_slots': rp_disabled_slots_str,
            'strength': float(eff_str_15),
            'copies': max(1, min(4, int(eff_cop_15 or 1))),
            'axis': 0.0,
            'step_curve': str(eff_crv_15 or 'constant').strip(),
            'save_name': '',
            'prompt_hint': eff_hnt_15,
            'bexplains_suffix': bool(live_rp15.get('bexplains_suffix', False)),
            'auto_bridged_from_ez15': True,
        }
        print(f"[EZ-13-REFPACK-BRIDGE] 📦 Auto-detekterade aktiv EZ [15] RefPack Builder i arbetsflödet -> kopplar '{h3_refmod_spec['file']}' (filter={h3_refmod_spec['role_filter']}) direkt till EZ [13]/[02]/[04]/[06]!")
    t2i_locked_by_01 = _detect_upstream_or_graph_01_t2i_lock(bus)
    ui_wh_is_default = (int(round(float(target_width or 1248))) == 1248 and int(round(float(target_height or 832))) == 832)
    c01_owns_dims = bool(bus.get('canvas_01_executed', False)) and (bool(bus.get('has_source_image', False)) or bool(t2i_locked_by_01))
    eff_init_w = bus.get('base_width', 1248) if (ui_wh_is_default and c01_owns_dims) else target_width
    eff_init_h = bus.get('base_height', 832) if (ui_wh_is_default and c01_owns_dims) else target_height
    w = max(64, int(round(float(eff_init_w or bus.get('base_width', 1248) or 1248) / 16.0) * 16))
    h = max(64, int(round(float(eff_init_h or bus.get('base_height', 832) or 832) / 16.0) * 16))
    if bypass_omni_13:
        bus.pop('omni_reference_bundle', None)
        bus.pop('h3_refpack_spec', None)
        bus.pop('h3_refmod_spec', None)
        empty_img = torch.zeros((1, h, w, 3), dtype=torch.float32)
        empty_mask = torch.zeros((1, h, w), dtype=torch.float32)
        return empty_img, empty_mask, empty_img, empty_img, empty_img, empty_img, bus, empty_img, []
    bus_dur_s = _resolve_upstream_or_graph_master_duration_sec(bus)
    eff_s5_entry_sec = max(0.0, float(slot5_timeline_entry_sec or 0.0))
    (eff_slot5_dur_s, follow_master_dur, match_full_vid) = resolve_slot5_target_duration_seconds(
        slot5_duration_mode=slot5_duration_mode,
        slot5_duration_seconds=slot5_duration_seconds,
        bus_duration_sec=(max(1.0, bus_dur_s - eff_s5_entry_sec) if (bus_dur_s > 0.5 and eff_s5_entry_sec > 0.0) else bus_dur_s),
    )
    def _opt_t_sig(t_in):
        if not isinstance(t_in, torch.Tensor) or t_in.numel() == 0:
            return None
        sub = t_in.detach().float().reshape(-1)[::max(1, t_in.numel() // 128)]
        return (tuple(t_in.shape), round(float(sub.mean().item()), 5), round(float(sub.std().item()), 5))
    omni_cache_key = (
        OMNI_PASSTHROUGH_SPEC,
        'v202_omni13_refpack_zero_leak',
        bool(bypass_refpack_13),
        str(slot1_master_image or ''), str(slot1_focus_mode or ''), round(float(slot1_strength or 0.0), 4),
        str(target_format_mode or TARGET_FORMAT_MODES[0]),
        str(slot1_inpaint_mask_mode or ''), round(float(slot1_feather_radius or 0.0), 3),
        str(slot2_person_image or ''), str(slot2_focus_mode or ''), round(float(slot2_identity_strength or 0.0), 4), round(float(slot2_adetailer_denoise or 0.0), 4),
        str(slot3_clothing_image or ''), str(slot3_focus_mode or ''), round(float(slot3_ootd_strength or 0.0), 4), bool(slot3_preserve_neck_and_hands),
        str(slot4_background_image or ''), str(slot4_focus_mode or ''), round(float(slot4_depth_and_tile_strength or 0.0), 4), round(float(slot4_horizon_relight_match or 0.0), 4),
        int(w), int(h), bool(t2i_locked_by_01), str(slot5_reference_video or ''), str(slot5_reference_video_2 or ''), str(slot5_reference_video_3 or ''), str(slot5_reference_video_4 or ''), str(slot5_ref_video_paths or ''), str(slot5_ref_video_combine_mode or ''), round(float(slot5_start_offset_sec or 0.0), 3), str(slot5_duration_mode or ''), round(float(slot5_duration_seconds or 0.0), 2), str(slot5_focus_mode or ''), round(float(slot5_motion_strength or 0.0), 4), int(slot5_max_frames or 0), round(eff_slot5_dur_s, 2), round(eff_s5_entry_sec, 2),
        _freeze_refpack_spec_for_cache(h3_refmod_spec),
        tuple(sorted((live_rp15.get('slot_files') or {}).items())) if isinstance(live_rp15, dict) else None,
        _opt_t_sig(opt_slot1_image), _opt_t_sig(opt_slot1_mask), _opt_t_sig(opt_slot2_person), _opt_t_sig(opt_slot3_clothing), _opt_t_sig(opt_slot4_background), _opt_t_sig(opt_slot5_video), _opt_t_sig(opt_slot5_video_2), _opt_t_sig(opt_slot5_video_3), _opt_t_sig(opt_slot5_video_4),
    )
    omni_exec_cache = globals().setdefault('_OMNI_REF_EXEC_CACHE', {})
    if omni_cache_key in omni_exec_cache:
        (c_master, c_mask, c_person, c_cloth, c_bg, c_preview, c_bundle, c_ref_vid, c_ui_meta, c_dims) = omni_exec_cache[omni_cache_key]
        (cw, ch) = c_dims if isinstance(c_dims, tuple) and len(c_dims) == 2 else (int(w), int(h))
        _merge_omni_bundle_into_bus(bus, c_bundle, t2i_locked_by_01, cw, ch)
        return (c_master, c_mask, c_person, c_cloth, c_bg, c_preview, bus, c_ref_vid, list(c_ui_meta))

    s1_rgb, s1_alpha, s1_has_a = load_image_and_alpha_from_slot(slot1_master_image, opt_slot1_image, opt_slot1_mask)
    s2_rgb, s2_alpha, s2_has_a = load_image_and_alpha_from_slot(slot2_person_image, opt_slot2_person, None)
    s3_rgb, s3_alpha, s3_has_a = load_image_and_alpha_from_slot(slot3_clothing_image, opt_slot3_clothing, None)
    s4_rgb, s4_alpha, s4_has_a = load_image_and_alpha_from_slot(slot4_background_image, opt_slot4_background, None)
    has_explicit_slot2_override = bool(s2_rgb is not None)
    s1_hydrated_from_refpack = False
    s2_hydrated_from_refpack = False
    s3_hydrated_from_refpack = False
    s4_hydrated_from_refpack = False
    has_explicit_slot3_override = bool(s3_rgb is not None)
    if isinstance(h3_refmod_spec, dict) and str(h3_refmod_spec.get('file', 'None')) not in ('', 'None'):
        try:
            from .engine_ez_h3_refpack import is_refpack_entry_enabled, load_h3_refpack_rgb_role_images, sanitize_refpack_stem
            rp_filter_13 = str(h3_refmod_spec.get('role_filter', 'ALL') or 'ALL')
            rp_enabled_13 = h3_refmod_spec.get('enabled_roles') if isinstance(h3_refmod_spec.get('enabled_roles'), dict) else rp_enabled_roles_dict
            rp_disabled_13 = h3_refmod_spec.get('disabled_slots', rp_disabled_slots_str)
            sel_stem_13 = sanitize_refpack_stem(str(h3_refmod_spec.get('file', ''))).lower()
            is_live_ez15_target = bool(
                live_rp15.get('active')
                and isinstance(live_rp15.get('slot_files'), dict)
                and sel_stem_13 == str(live_rp15.get('pack_stem', '')).lower()
            )
            disk_rp_role_imgs = load_h3_refpack_rgb_role_images(
                h3_refmod_spec['file'],
                role_filter=rp_filter_13,
                enabled_roles=rp_enabled_13,
                disabled_slots=rp_disabled_13,
            )
            rp_role_imgs = {} if is_live_ez15_target else dict(disk_rp_role_imgs)
            rp_live_slots = []
            if is_live_ez15_target:
                for r_key, img_fname in live_rp15['slot_files'].items():
                    base_role = 'character' if r_key.startswith('character') else r_key
                    if not is_refpack_entry_enabled(
                        base_role,
                        role_filter=rp_filter_13,
                        enabled_roles=rp_enabled_13,
                        slot_label=r_key,
                        disabled_slots=rp_disabled_13,
                    ):
                        continue
                    t_loaded, _, _ = load_image_and_alpha_from_slot(img_fname, None, None)
                    if isinstance(t_loaded, torch.Tensor) and t_loaded.numel() > 0:
                        rp_live_slots.append({'role': base_role, 'label': r_key, 'image': t_loaded[:1]})
                        if base_role not in rp_role_imgs:
                            rp_role_imgs[base_role] = t_loaded[:1]
                # Preserve existing disk character/role RGBs whenever EZ [15] captures character_1 downstream (e.g. from Krea-2 [04])
                # so Krea-2 [04] NEVER runs blind and hallucinates a clashing face against the loaded disk RefPack!
                has_live_char_slot = any(str(s.get('role', '')) == 'character' for s in rp_live_slots)
                for dk, dv in disk_rp_role_imgs.items():
                    if dk not in rp_role_imgs and isinstance(dv, torch.Tensor):
                        rp_role_imgs[dk] = dv
                if rp_live_slots and (has_live_char_slot or 'character' not in disk_rp_role_imgs):
                    h3_refmod_spec['force_live_rebuild'] = True
                h3_refmod_spec['has_downstream_ez15_capture'] = bool(live_rp15.get('has_downstream_capture', False))
            if rp_live_slots and bool(h3_refmod_spec.get('force_live_rebuild', False)):
                h3_refmod_spec['live_rgb_slots'] = rp_live_slots
            if s3_rgb is None and isinstance(rp_role_imgs.get('outfit'), torch.Tensor):
                s3_rgb = rp_role_imgs['outfit']
                s3_hydrated_from_refpack = True
                print("[EZ-13-REFPACK] 👗 Hydrerade Slot #3 (Outfit / Garment Guide) automatiskt från RefPack 'outfit'-bilden för Qwen3-VL [02] + Krea 2 [04] + H3 [06]!")
            if s4_rgb is None and isinstance(rp_role_imgs.get('location'), torch.Tensor):
                s4_rgb = rp_role_imgs['location']
                s4_hydrated_from_refpack = True
                print("[EZ-13-REFPACK] 🌆 Hydrerade Slot #4 (Background / Location Guide) automatiskt från RefPack 'location'-bilden!")
            if isinstance(rp_role_imgs.get('character'), torch.Tensor):
                if t2i_locked_by_01 and s1_rgb is None:
                    if s2_rgb is None:
                        s2_rgb = rp_role_imgs['character']
                        s2_hydrated_from_refpack = True
                        print("[EZ-13-REFPACK] 👤 [01] T2I + aktivt RefPack: Hydrerade Slot #2 (Free Character Identity) från RefPack 'character'-bilden (fri T2I-komposition utan porträttlås)!")
                elif s1_rgb is None:
                    s1_rgb = rp_role_imgs['character']
                    s1_hydrated_from_refpack = True
                    s1_alpha = torch.ones((1, int(s1_rgb.shape[1]), int(s1_rgb.shape[2])), dtype=torch.float32)
                    s1_has_a = False
                    print("[EZ-13-REFPACK] 👤 Hydrerade Slot #1 (Master Subject) automatiskt från RefPack 'character'-bilden!")
                elif s2_rgb is None:
                    rp_c = rp_role_imgs['character']
                    if s1_rgb.shape != rp_c.shape or float((s1_rgb.float() - rp_c.float()).abs().mean().item()) > 0.015:
                        s2_rgb = rp_c
                        s2_hydrated_from_refpack = True
        except Exception:
            pass
    s5_video_bhwc, s5_video_path = load_video_frames_from_slot(
        slot5_reference_video,
        opt_slot5_video,
        max_frames=int(slot5_max_frames or 0),
        target_w=768,
        target_h=768,
        start_offset_sec=float(slot5_start_offset_sec or 0.0),
        target_duration_sec=eff_slot5_dur_s,
    )
    s5_dec_meta = get_last_slot5_decoded_meta()
    raw_actual_s5_dur = float(s5_dec_meta.get('actual_duration_sec', 0.0) or 0.0)
    if raw_actual_s5_dur <= 0.05 and isinstance(s5_video_bhwc, torch.Tensor) and int(s5_video_bhwc.shape[0]) >= 2:
        est_vid_dur = round(float(s5_video_bhwc.shape[0]) / 24.0, 3)
        raw_actual_s5_dur = min(eff_slot5_dur_s, est_vid_dur) if eff_slot5_dur_s > 0.5 else est_vid_dur
    extra_s5_paths = _resolve_slot5_extra_video_paths(
        slot5_reference_video_2=slot5_reference_video_2,
        slot5_reference_video_3=slot5_reference_video_3,
        slot5_reference_video_4=slot5_reference_video_4,
        slot5_ref_video_paths=slot5_ref_video_paths,
    )
    extra_s5_opts = [opt_slot5_video_2, opt_slot5_video_3, opt_slot5_video_4]
    s5_ref_video_sources = [os.path.basename(s5_video_path)] if s5_video_path else (['slot5_primary'] if isinstance(s5_video_bhwc, torch.Tensor) else [])
    s5_ref_video_count = 1 if (isinstance(s5_video_bhwc, torch.Tensor) and int(s5_video_bhwc.shape[0]) >= 2) else 0
    if extra_s5_paths or any(isinstance(t, torch.Tensor) and t.ndim == 4 and int(t.shape[0]) >= 2 for t in extra_s5_opts):
        stitched_vid, s5_ref_video_sources, stitched_dur_s, s5_ref_video_count = _stitch_slot5_multi_reference_videos(
            primary_vid_bhwc=s5_video_bhwc,
            primary_vid_path=s5_video_path,
            primary_dur_s=raw_actual_s5_dur,
            extra_video_paths=extra_s5_paths,
            extra_opt_videos=extra_s5_opts,
            combine_mode=slot5_ref_video_combine_mode,
            max_frames=int(slot5_max_frames or 0),
            target_duration_sec=eff_slot5_dur_s,
        )
        if isinstance(stitched_vid, torch.Tensor) and int(stitched_vid.shape[0]) >= 2:
            s5_video_bhwc = stitched_vid
            raw_actual_s5_dur = stitched_dur_s
            if not s5_video_path and extra_s5_paths:
                s5_video_path = extra_s5_paths[0]
    s5_actual_dur_s = round(max(0.25, raw_actual_s5_dur if raw_actual_s5_dur > 0.05 else (eff_slot5_dur_s if eff_slot5_dur_s > 0.5 else 5.0)), 3)
    s5_clip_exhausted = bool(s5_dec_meta.get('clip_exhausted', False) or (eff_slot5_dur_s > 0.5 and s5_actual_dur_s + 0.25 < eff_slot5_dur_s))
    s5_timeline_exit_sec = round(float(eff_s5_entry_sec) + float(s5_actual_dur_s), 3)
    s5_focus_pre_low = str(slot5_focus_mode or '').strip().lower()
    s5_skip_audio_extract = (
        ('first_video_frame_only' in s5_focus_pre_low)
        or s5_focus_pre_low.startswith('vlm_action_and_event_to_prompt_only')
        or s5_focus_pre_low.startswith('action_only_choreography_override')
    )
    s5_audio_dict = (
        extract_audio_from_video_path(
            s5_video_path,
            start_offset_sec=float(slot5_start_offset_sec or 0.0),
            max_duration_sec=(s5_actual_dur_s if s5_actual_dur_s > 0.5 else (eff_slot5_dur_s if eff_slot5_dur_s > 0.5 else 3600.0)),
        )
        if (s5_video_path and not s5_skip_audio_extract)
        else None
    )
    if isinstance(s5_audio_dict, dict):
        s5_audio_dict['timeline_entry_sec'] = float(eff_s5_entry_sec)
        s5_audio_dict['actual_clip_duration_sec'] = float(s5_actual_dur_s)

    def _valid_slot_t(t_cand):
        return t_cand if (isinstance(t_cand, torch.Tensor) and t_cand.ndim >= 3 and int(t_cand.shape[-3]) >= 16 and int(t_cand.shape[-2]) >= 16) else None

    primary_ref_t = (
        _valid_slot_t(s1_rgb)
        if _valid_slot_t(s1_rgb) is not None
        else (
            _valid_slot_t(s4_rgb)
            if _valid_slot_t(s4_rgb) is not None
            else (
                _valid_slot_t(s2_rgb)
                if _valid_slot_t(s2_rgb) is not None
                else (
                    _valid_slot_t(s3_rgb)
                    if _valid_slot_t(s3_rgb) is not None
                    else (s5_video_bhwc[:1] if ((not c01_owns_dims) and isinstance(s5_video_bhwc, torch.Tensor) and s5_video_bhwc.ndim >= 4 and int(s5_video_bhwc.shape[0]) >= 1) else None)
                )
            )
        )
    )
    fmt_mode_raw = str(target_format_mode or TARGET_FORMAT_MODES[0]).strip()
    fmt_mode_low = fmt_mode_raw.lower()
    is_manual_fmt = fmt_mode_low.startswith('manual_')
    is_auto_fmt_vid = fmt_mode_low.startswith('auto_match_slot5')
    is_auto_fmt_ref = (not is_manual_fmt) and (not is_auto_fmt_vid)
    format_ref_t = (
        s5_video_bhwc[:1]
        if (is_auto_fmt_vid and isinstance(s5_video_bhwc, torch.Tensor) and s5_video_bhwc.ndim >= 4 and int(s5_video_bhwc.shape[0]) >= 1)
        else primary_ref_t
    )
    is_default_omni_wh = bool(ui_wh_is_default and not c01_owns_dims)
    if (not is_manual_fmt) and isinstance(format_ref_t, torch.Tensor) and format_ref_t.ndim >= 3:
        ref_h = int(format_ref_t.shape[-3])
        ref_w = int(format_ref_t.shape[-2])
        if ref_w >= 16 and ref_h >= 16:
            ref_aspect = float(ref_w) / max(1.0, float(ref_h))
            ui_aspect = float(w) / max(1.0, float(h))
            force_auto_fmt = bool(is_auto_fmt_ref or is_auto_fmt_vid)
            if (is_default_omni_wh or force_auto_fmt) and (not c01_owns_dims or force_auto_fmt):
                if (ref_w % 16 == 0) and (ref_h % 16 == 0) and (64 * 64 <= int(ref_w * ref_h) <= 2048 * 2048) and (is_default_omni_wh or abs(math.log(max(0.05, ui_aspect) / max(0.05, ref_aspect))) > 0.04):
                    (w, h) = (ref_w, ref_h)
                elif is_default_omni_wh or abs(math.log(max(0.05, ui_aspect) / max(0.05, ref_aspect))) > 0.04:
                    target_area = float(min(max(ref_w * ref_h, 768 * 768), 1600 * 1600)) if is_default_omni_wh else float(w * h)
                    w = max(64, int(round(math.sqrt(target_area * ref_aspect) / 16.0) * 16))
                    h = max(64, int(round(math.sqrt(target_area / ref_aspect) / 16.0) * 16))
                orient_lbl = 'portrait' if h > w else ('landscape' if w > h else 'square')
                print(f'[EZ-13-FORMAT] 📐 Auto Format ({orient_lbl}, ref {ref_w}x{ref_h}) -> {w}x{h} (AR {ref_aspect:.3f})')
                bus['omni_auto_format_mode'] = fmt_mode_raw
                bus['omni_auto_format_dims'] = (int(w), int(h))
            if (not c01_owns_dims) or force_auto_fmt:
                bus['base_width'] = int(w)
                bus['base_height'] = int(h)
                bus['source_aspect_ratio'] = round(float(w) / max(1.0, float(h)), 5)
    elif is_manual_fmt:
        bus['omni_auto_format_mode'] = fmt_mode_raw
        bus.pop('omni_auto_format_dims', None)

    s1_bhwc = resize_bhwc(s1_rgb, w, h) if s1_rgb is not None else None
    s2_bhwc = resize_bhwc_preserve_aspect(s2_rgb, w, h) if s2_rgb is not None else None
    s3_bhwc = resize_bhwc_preserve_aspect(s3_rgb, w, h) if s3_rgb is not None else None
    s4_bhwc = resize_bhwc(s4_rgb, w, h) if s4_rgb is not None else None

    s5_focus_low = str(slot5_focus_mode or '').strip().lower()
    s5_extract_keyframe_only = 'first_video_frame_only' in s5_focus_low
    s5_prompt_only_zero_latent = s5_focus_low.startswith('vlm_action_and_event_to_prompt_only')
    s5_action_only_override = s5_focus_low.startswith('action_only_choreography_override')
    use_s5_mocap = (
        s5_video_bhwc is not None
        and int(s5_video_bhwc.shape[0]) >= 2
        and not s5_extract_keyframe_only
    )
    s5_first_native_bhwc = s5_video_bhwc[:1].clone() if (s5_video_bhwc is not None and int(s5_video_bhwc.shape[0]) >= 1) else None
    s5_first_fit_bhwc = resize_bhwc_preserve_aspect(s5_first_native_bhwc, w, h) if s5_first_native_bhwc is not None else None
    s5_dur_flt = float(s5_actual_dur_s or 0.0)
    s5_panel_cnt = min(24, max(12, int(round(s5_dur_flt / 15.0)))) if s5_dur_flt >= 180.0 else (12 if s5_dur_flt >= 11.0 else 8)
    (s5_motion_strip_bhwc, s5_kinematic_telemetry) = (
        _build_slot5_event_contact_grid_and_telemetry(s5_video_bhwc, max_panels=s5_panel_cnt, max_panel_edge=512, duration_sec=s5_actual_dur_s)
        if use_s5_mocap
        else (None, {})
    )
    s5_action_keyframes_bhwc = (
        _build_slot5_action_keyframe_sequence(s5_video_bhwc, telemetry=s5_kinematic_telemetry, max_frames=s5_panel_cnt, max_edge=768)
        if use_s5_mocap
        else None
    )
    if use_s5_mocap and isinstance(s5_kinematic_telemetry, dict):
        s5_kinematic_telemetry['version'] = 'v71_universal_3phase_slot5_span_telemetry'
        s5_kinematic_telemetry['actual_clip_duration_sec'] = float(s5_actual_dur_s)
        s5_kinematic_telemetry['requested_duration_sec'] = float(eff_slot5_dur_s)
        s5_kinematic_telemetry['clip_exhausted_before_master_end'] = bool(s5_clip_exhausted)
        s5_kinematic_telemetry['timeline_entry_sec'] = float(eff_s5_entry_sec)
        s5_kinematic_telemetry['timeline_exit_sec'] = float(s5_timeline_exit_sec)
        s5_kinematic_telemetry['cross_slot_geometry'] = _compute_cross_slot_geometric_divergence(s1_bhwc, s5_video_bhwc)
    if s1_bhwc is None and s5_first_fit_bhwc is not None and s5_extract_keyframe_only:
        s1_bhwc = resize_bhwc(s5_first_native_bhwc, w, h)
        s1_alpha = torch.ones((1, h, w), dtype=torch.float32)
        s1_has_a = False

    s1_char_crop_bhwc = s1_bhwc.clone() if s1_bhwc is not None else None
    s1_skin_rgb_list = None

    has_primary_image_slot = (s1_bhwc is not None or s4_bhwc is not None or s2_bhwc is not None or s3_bhwc is not None)
    has_video_scene_template = bool(
        use_s5_mocap
        and s5_first_native_bhwc is not None
        and (not has_primary_image_slot)
        and (not s5_prompt_only_zero_latent)
        and (not s5_action_only_override)
    )
    slot5_motion_only_guide = bool(use_s5_mocap and (has_primary_image_slot or s5_prompt_only_zero_latent or s5_action_only_override))
    s5_scene_bhwc = resize_bhwc(s5_first_native_bhwc, w, h) if has_video_scene_template else None
    base_bhwc = s5_scene_bhwc if has_video_scene_template else (s1_bhwc if s1_bhwc is not None else (s4_bhwc if s4_bhwc is not None else (s2_bhwc if s2_bhwc is not None else s3_bhwc)))
    has_image_slots = (has_primary_image_slot or has_video_scene_template)
    if base_bhwc is None and s5_first_native_bhwc is None:
        bus.pop('omni_reference_bundle', None)
        if isinstance(h3_refmod_spec, dict) and h3_refmod_spec:
            bus['h3_refpack_spec'] = dict(h3_refmod_spec)
            bus['h3_refmod_spec'] = dict(h3_refmod_spec)
        else:
            bus.pop('h3_refpack_spec', None)
            bus.pop('h3_refmod_spec', None)
        empty_img = torch.zeros((1, h, w, 3), dtype=torch.float32)
        empty_mask = torch.zeros((1, h, w), dtype=torch.float32)
        return empty_img, empty_mask, empty_img, empty_img, empty_img, empty_img, bus, empty_img, []
    if base_bhwc is None:
        base_bhwc = resize_bhwc(s5_first_native_bhwc, w, h)

    base_bchw = base_bhwc.permute(0, 3, 1, 2).contiguous()
    s1_bchw = s1_bhwc.permute(0, 3, 1, 2).contiguous() if (s1_bhwc is not None and not has_video_scene_template) else base_bchw.clone()
    has_two_s5_people = False
    if has_video_scene_template:
        try:
            kpts_s5 = _detect_skeletal_keypoints_rcnn(base_bchw[0], conf_thresh=0.22)
            if isinstance(kpts_s5, list) and len(kpts_s5) >= 2:
                sorted_kpts = sorted(
                    kpts_s5,
                    key=lambda kp_arr: float(kp_arr[0][0]) if len(kp_arr) > 0 and float(kp_arr[0][2]) > 0.1 else 0.5 * (float(kp_arr[5][0]) + float(kp_arr[6][0])),
                )
                kp0, kp1 = sorted_kpts[0], sorted_kpts[1]
                x0_c = (float(kp0[0][0]) if float(kp0[0][2]) > 0.1 else 0.5 * (float(kp0[5][0]) + float(kp0[6][0]))) / max(1.0, float(w))
                x1_c = (float(kp1[0][0]) if float(kp1[0][2]) > 0.1 else 0.5 * (float(kp1[5][0]) + float(kp1[6][0]))) / max(1.0, float(w))
                if abs(x1_c - x0_c) >= 0.14:
                    has_two_s5_people = True
        except Exception:
            has_two_s5_people = False

    same_s1_s3 = (
        s1_bhwc is not None
        and s3_bhwc is not None
        and float((s1_bhwc - s3_bhwc).abs().mean().item()) < 0.008
    )
    has_slot3_wardrobe_change_13 = bool(s3_bhwc is not None and not same_s1_s3)
    s4_had_foreign_subject = False
    s4_sanitized_bhwc = s4_bhwc
    if s4_bhwc is not None and not has_video_scene_template:
        s4_san_bchw, s4_had_foreign_subject = _detect_and_sanitize_foreign_subject_in_location_bchw(
            s4_bhwc.permute(0, 3, 1, 2).contiguous().to(dtype=torch.float32)
        )
        if s4_had_foreign_subject and isinstance(s4_san_bchw, torch.Tensor):
            s4_sanitized_bhwc = torch.clamp(s4_san_bchw.permute(0, 2, 3, 1).contiguous(), 0.0, 1.0)

    inpaint_mode_low = str(slot1_inpaint_mask_mode or 'Disabled_Full_Canvas').lower()
    needs_s1_fg_alpha = (
        any(k in inpaint_mode_low for k in ('keep_subject', 'inpaint_subject'))
        or ('auto_alpha' in inpaint_mode_low and s1_has_a and not has_video_scene_template)
    )
    needs_s1_slot4_bg_swap = bool(s1_bhwc is not None and s4_bhwc is not None and not has_video_scene_template)
    if needs_s1_slot4_bg_swap and (has_slot3_wardrobe_change_13 or s4_had_foreign_subject):
        needs_s1_slot4_bg_swap = False
        print(
            f'[EZ-13-ZERO-COLLAGE] 🛡️ Avaktiverade 2D Photoshop-klistring mellan Slot #1 och Slot #4 '
            f'(outfit_swap={has_slot3_wardrobe_change_13}, foreign_person_in_location={s4_had_foreign_subject}) -> '
            f'Håller referenserna 100% rena och separata för naturlig AI-syntes i EZ [02]/[04]/[06]!'
        )
    s1_matte_source = 'none'
    s1_matte_is_clean = False
    if s1_bhwc is not None and not has_video_scene_template and (s2_rgb is not None or needs_s1_fg_alpha or needs_s1_slot4_bg_swap):
        s1_subject_mask_bchw, s1_matte_source, s1_matte_is_clean = extract_layerdiffusion_foreground_alpha_with_source(
            s1_bchw,
            (None if has_video_scene_template else s1_alpha),
            (False if has_video_scene_template else s1_has_a),
            feather_radius=(max(2.0, float(slot1_feather_radius) * 0.5) if needs_s1_slot4_bg_swap else max(6.0, float(slot1_feather_radius))),
            allow_neural_download=bool(needs_s1_slot4_bg_swap),
        )
    else:
        s1_subject_mask_bchw = None
    if needs_s1_fg_alpha:
        s1_fg_alpha = (
            s1_subject_mask_bchw
            if isinstance(s1_subject_mask_bchw, torch.Tensor)
            else extract_layerdiffusion_foreground_alpha(
                s1_bchw,
                (None if has_video_scene_template else s1_alpha),
                (False if has_video_scene_template else s1_has_a),
                feather_radius=float(slot1_feather_radius),
            )
        )
        s1_hard_fg = torch.clamp((s1_fg_alpha - 0.22) / 0.58, 0.0, 1.0)
        s1_hard_fg = _gaussian_blur_2d(s1_hard_fg, max(1.5, float(slot1_feather_radius) * 0.28)).clamp(0.0, 1.0)
        inpaint_mask_bchw = s1_hard_fg if 'inpaint_subject' in inpaint_mode_low else (1.0 - s1_hard_fg)
    elif 'center_box' in inpaint_mode_low:
        yy = torch.linspace(-1.0, 1.0, h).view(1, 1, h, 1).expand(1, 1, h, w)
        xx = torch.linspace(-1.0, 1.0, w).view(1, 1, 1, w).expand(1, 1, h, w)
        box_m = ((xx.abs() < 0.55) & (yy.abs() < 0.55)).float()
        inpaint_mask_bchw = _gaussian_blur_2d(box_m, max(2.0, float(slot1_feather_radius)))
    else:
        inpaint_mask_bchw = torch.zeros((1, 1, h, w), dtype=torch.float32)

    cn_maps = compute_controlnet_openpose_canny_lineart(s1_bchw)
    slot1_slot4_composited = False
    slot1_slot4_pure_bg_fallback = False
    s4_ref_str_13 = max(0.0, min(1.0, float(slot4_depth_and_tile_strength if slot4_depth_and_tile_strength is not None else 0.70)))
    if needs_s1_slot4_bg_swap and s4_ref_str_13 <= 0.12:
        canvas_bchw = s1_bchw.clone()
        slot1_slot4_composited = False
        slot1_slot4_pure_bg_fallback = False
        print(f'[EZ-13-SLOT4-REF-ONLY] 🎨 Slot #4 styrka={s4_ref_str_13:.2f} (<=0.12) -> Ren atmosfärisk referens utan hård bakgrundskompositering.')
    elif needs_s1_slot4_bg_swap:
        s4_bchw_comp = s4_sanitized_bhwc.permute(0, 3, 1, 2).contiguous().to(device=s1_bchw.device, dtype=torch.float32)
        if s1_matte_is_clean and isinstance(s1_subject_mask_bchw, torch.Tensor):
            raw_clean_a = s1_subject_mask_bchw.to(device=s1_bchw.device, dtype=torch.float32)
            # Zero-ghosting binary-core snap: 0.0 outside subject (100% pure Slot #4), 1.0 inside subject, slider-scaled silhouette edge feather.
            fg_core = torch.clamp((raw_clean_a - 0.42) / 0.16, 0.0, 1.0)
            edge_feather_px = 1.4 + (1.0 - s4_ref_str_13) * 3.0
            fg_m_comp = _gaussian_blur_2d(fg_core, edge_feather_px).clamp(0.0, 1.0)
            fg_m_comp = torch.where(fg_m_comp < 0.04, torch.zeros_like(fg_m_comp), torch.where(fg_m_comp > 0.96, torch.ones_like(fg_m_comp), fg_m_comp))
            relight_w = max(0.0, min(0.45, float(slot4_horizon_relight_match or 0.55) * 0.45))
            fg_rgb_comp = s1_bchw
            if relight_w > 0.01:
                bg_tint = s4_bchw_comp.mean(dim=(2, 3), keepdim=True)
                fg_mean = (s1_bchw * fg_m_comp).sum(dim=(2, 3), keepdim=True) / fg_m_comp.sum(dim=(2, 3), keepdim=True).clamp(min=1.0)
                fg_rgb_comp = torch.clamp(s1_bchw + (bg_tint - fg_mean) * relight_w, 0.0, 1.0)
            canvas_bchw = torch.clamp(fg_rgb_comp * fg_m_comp + s4_bchw_comp * (1.0 - fg_m_comp), 0.0, 1.0)
            s1_subject_mask_bchw = fg_m_comp
            slot1_slot4_composited = True
            print(f'[EZ-13-SLOT4-COMP] 🌆 Slot #1 + Slot #4 aktiva (styrka={s4_ref_str_13:.2f}) -> Ren {s1_matte_source}-cutout mot Slot #4 referens (0% ghosting, relight={relight_w:.2f}, feather={edge_feather_px:.1f}px).')
        else:
            canvas_bchw = s4_bchw_comp.clone()
            slot1_slot4_composited = False
            slot1_slot4_pure_bg_fallback = True
            print(f'[EZ-13-SLOT4-PURE-BG] 🛡️ Ingen ren neural/GrabCut-matte ({s1_matte_source}) -> Avbryter alfa-kompositering (0% dubbelexponerings-ghosting) och använder ren 100% Slot #4 bakgrund som bascanvas.')
    else:
        canvas_bchw = s1_bchw.clone()
    fusion_noise_mask_bchw = torch.full((1, 1, h, w), 0.35, dtype=torch.float32)

    s2_clean_bhwc = s2_bhwc
    s3_clean_bhwc = s3_bhwc
    s4_clean_bhwc = s4_sanitized_bhwc

    s2_prev_bchw = (
        s2_clean_bhwc.permute(0, 3, 1, 2).contiguous()
        if s2_clean_bhwc is not None
        else (s1_bhwc.permute(0, 3, 1, 2).contiguous() if s1_bhwc is not None else canvas_bchw * 0.35)
    )
    s3_prev_bchw = s3_clean_bhwc.permute(0, 3, 1, 2).contiguous() if s3_clean_bhwc is not None else (canvas_bchw * 0.35)
    s4_prev_bchw = (
        s4_clean_bhwc.permute(0, 3, 1, 2).contiguous()
        if s4_clean_bhwc is not None
        else (
            s5_first_fit_bhwc.permute(0, 3, 1, 2).contiguous()
            if (s5_first_fit_bhwc is not None and not (s5_prompt_only_zero_latent or s5_action_only_override))
            else (canvas_bchw * 0.35)
        )
    )
    depth_ref_bchw = s4_prev_bchw if s4_clean_bhwc is not None else canvas_bchw
    try:
        depth_maps = compute_depth_anything_midas_map(depth_ref_bchw)
        depth_1ch_out = depth_maps['depth_1ch']
        depth_source_tag = str(depth_maps.get('source', 'geometric_fallback'))
        if s4_clean_bhwc is not None and str(depth_source_tag).startswith('geo'):
            print('[EZ-13-DEPTH] ℹ️ DepthAnything/MiDaS-nod ej installerad i ComfyUI -> Slot #4 använder geometrisk djupkarta + Qwen3-VL miljöanalys.')
    except Exception:
        depth_1ch_out = torch.clamp(
            0.299 * depth_ref_bchw[:, 0:1] + 0.587 * depth_ref_bchw[:, 1:2] + 0.114 * depth_ref_bchw[:, 2:3],
            0.0,
            1.0,
        )
        depth_source_tag = 'luma_fallback'

    q_h, q_w = max(64, h // 2), max(64, w // 2)
    p1 = F.interpolate(cn_maps['preview_bchw'], size=(q_h, q_w), mode='bilinear', align_corners=False)
    p2 = F.interpolate(s2_prev_bchw, size=(q_h, q_w), mode='bilinear', align_corners=False)
    p3 = F.interpolate(s3_prev_bchw, size=(q_h, q_w), mode='bilinear', align_corners=False)
    p4 = F.interpolate(s4_prev_bchw, size=(q_h, q_w), mode='bilinear', align_corners=False)
    quad_bchw = torch.cat([torch.cat([p1, p2], dim=3), torch.cat([p3, p4], dim=3)], dim=2)

    empty_canvas_out = torch.zeros((1, h, w, 3), dtype=torch.float32)
    master_out = torch.clamp(canvas_bchw.permute(0, 2, 3, 1).contiguous(), 0.0, 1.0) if has_image_slots else empty_canvas_out
    mask_out = torch.clamp(inpaint_mask_bchw[:, 0, :, :], 0.0, 1.0) if has_image_slots else torch.zeros((1, h, w), dtype=torch.float32)
    s1_subj_mask_out = (
        torch.clamp(s1_subject_mask_bchw[:, 0, :, :], 0.0, 1.0).detach().cpu()
        if isinstance(s1_subject_mask_bchw, torch.Tensor)
        else None
    )
    adaptive_fusion_mask = torch.clamp(fusion_noise_mask_bchw[:, 0, :, :], 0.0, 1.0)
    person_out = s2_clean_bhwc if s2_clean_bhwc is not None else empty_canvas_out
    cloth_out = s3_clean_bhwc if s3_clean_bhwc is not None else empty_canvas_out
    bg_out = s4_clean_bhwc if s4_clean_bhwc is not None else empty_canvas_out
    preview_out = torch.clamp(quad_bchw.permute(0, 2, 3, 1).contiguous(), 0.0, 1.0)
    ref_video_out = s5_video_bhwc if use_s5_mocap else (s5_video_bhwc[:1] if s5_video_bhwc is not None else master_out)

    s2_is_single_identity = bool(
        s2_clean_bhwc is not None
        and 'dual_subject' not in str(slot2_focus_mode or '').lower()
    )
    prompt_directives = []
    if s1_bhwc is not None:
        if has_video_scene_template:
            prompt_directives.append('Use Reference Slot #1 strictly for the primary protagonist (<Main_Subject 1>) facial identity, species/race, skin color, hair, and anatomical traits, while using Reference Video Slot #5 as the scene layout, camera angle, posture, and action template to be re-enacted according to the user prompt.')
        elif s2_is_single_identity:
            if s4_clean_bhwc is not None:
                prompt_directives.append('Use Reference Slot #1 strictly for camera framing distance and initial body/hand posture template ONLY — IGNORE Reference Slot #1\'s background room/walls (Reference Slot #4 replaces the entire background 100%), do NOT copy facial identity or personal likeness from Reference Slot #1, and NEVER invent smartphones or props absent from the scene.')
            else:
                prompt_directives.append('Use Reference Slot #1 strictly as the scene environment, camera framing distance, and initial body/hand posture template — do NOT copy facial identity or personal likeness from Reference Slot #1, and NEVER invent smartphones or props absent from the scene.')
        else:
            if s4_clean_bhwc is not None:
                prompt_directives.append('Preserve the primary protagonist (<Main_Subject 1>) species/race, skin pigment, facial identity, anatomical traits, and camera framing aspect ratio from Reference Slot #1 while replacing 100% of Reference Slot #1\'s background with Reference Slot #4.')
            else:
                prompt_directives.append('Preserve the primary protagonist (<Main_Subject 1>) species/race, skin pigment, facial identity, anatomical traits, and camera framing aspect ratio from Reference Slot #1.')
    if s2_clean_bhwc is not None:
        if 'dual_subject' in str(slot2_focus_mode or '').lower():
            prompt_directives.append('Include the second main protagonist (<Main_Subject 2>) from Reference Slot #2 interacting naturally alongside <Main_Subject 1>.')
        elif s1_bhwc is not None:
            prompt_directives.append('SINGLE SUBJECT IDENTITY AUTHORITY: Render strictly ONE unified protagonist (<Main_Subject 1>) in Reference Slot #1\'s exact pose and framing whose facial identity, eyes, bone structure, hair color/highlights, eyewear, choker/jewelry, tattoos, and skin tone match Reference Slot #2 (never output Reference Slot labels in the prompt text).')
        else:
            prompt_directives.append('SINGLE SUBJECT IDENTITY AUTHORITY: Render strictly ONE unified protagonist (<Main_Subject 1>) following the user prompt\'s exact pose, camera framing distance, and full-body composition whose facial identity, eyes, bone structure, hair color/highlights, eyewear, choker/jewelry, tattoos, and skin tone match Reference Slot #2 (never output Reference Slot labels in the prompt text).')
    if s3_clean_bhwc is not None and not same_s1_s3:
        prompt_directives.append(
            'MANDATORY OUTFIT / GARMENT REFERENCE AUTHORITY (100% OVERRIDES ORIGINAL SUBJECT CLOTHING & ANY PERSON IN LOCATION): '
            'Dress <Main_Subject 1> seamlessly across EVERY shot (from 0.0s through the final frame) in 100% of the exact upper-body AND lower-body armor/clothing design, materials, and color palette shown in the Outfit Reference — '
            'completely IGNORE any person, face, hair, body posture, weapon, or background room shown inside the Outfit Reference, completely discard the Primary Subject Reference\'s original outfit, and NEVER copy clothing or skin exposure from any figure in the Background / Location Reference (describe the concrete outfit garments directly and NEVER write meta-labels like "Reference Slot #3" or "Image #2/#3" in the output).'
        )
    if s4_clean_bhwc is not None:
        if use_s5_mocap and (s5_prompt_only_zero_latent or s5_action_only_override or slot5_motion_only_guide):
            prompt_directives.append(
                'MANDATORY BACKGROUND & ENVIRONMENT AUTHORITY (100% OVERRIDES REFERENCE VIDEO & ORIGINAL SUBJECT SETTING FROM SHOT 1 TO FINAL SHOT): '
                'Place <Main_Subject 1> consistently from [Master Scene] and [Shot 1] through the final shot inside the exact environment, architecture, walls/floor/ground, signage, sky, furniture, and atmospheric lighting of the Background / Location Reference — '
                'COMPLETELY IGNORE and EXCLUDE any person, cyborg, clothing, bikini/armor, limbs, or held objects visible inside the Background / Location Reference, NEVER copy any balcony, room, bed, or background setting from the Primary Subject Reference or Reference Video, and NEVER output meta-labels like "Reference Slot #4" or "Image #3/#4" in the prompt.'
            )
        else:
            prompt_directives.append(
                'MANDATORY BACKGROUND & ENVIRONMENT AUTHORITY (100% OVERRIDES ORIGINAL SUBJECT SETTING FROM SHOT 1 TO FINAL SHOT): '
                'Place <Main_Subject 1> consistently from [Master Scene] and [Shot 1] through the final shot inside the exact environment, architecture, signage, street/room, sky, and atmospheric lighting of the Background / Location Reference — '
                'completely IGNORE and EXCLUDE any person, cyborg, clothing, bikini/armor, limbs, or held objects visible inside the Background / Location Reference, completely replace the Primary Subject Reference\'s original balcony/room background across EVERY shot so the setting never jumps mid-video, and NEVER output meta-labels like "Reference Slot #4" or "Image #3/#4" in the prompt.'
            )
    if use_s5_mocap:
        if slot5_motion_only_guide:
            s5_anchor_lbl = 'Reference Slot #1 and Reference Slot #4\'s starting state' if (s1_bhwc is not None and s4_clean_bhwc is not None) else ('Reference Slot #4\'s environment starting state' if (s4_clean_bhwc is not None and s1_bhwc is None) else 'Reference Slot #1\'s starting state')
            prompt_directives.append(
                f'Use Reference Motion Video Slot #5 strictly as a KINETIC ACTION & BODY CHOREOGRAPHY GUIDE during its exact active timeline span ({eff_s5_entry_sec:.1f}s to {s5_timeline_exit_sec:.1f}s) for every chronological physical movement, body turn, garment transition, and handheld prop interaction <Main_Subject 1> performs (NEVER copying Reference Video Slot #5\'s background room, furniture, or lighting) — keeping 0.0s to {eff_s5_entry_sec:.1f}s strictly in {s5_anchor_lbl} without premature future props, and if the master video extends past {s5_timeline_exit_sec:.1f}s, continuing the story organically forward from Slot #5\'s final state without restarting or repeating initial setup actions.'
            )
        elif 'facial_and_vocal' in s5_focus_low:
            prompt_directives.append('Use Reference Video Slot #5 (at start_offset_sec) as the scene composition, camera framing, posture, motion trajectory, and audio/dialogue template, transforming the scene and characters according to the user prompt.')
        else:
            prompt_directives.append('Use Reference Video Slot #5 (at start_offset_sec) as the scene composition, camera framing, posture, and motion trajectory template, transforming the scene and characters according to the user prompt.')
        if s5_ref_video_count > 1:
            prompt_directives.append(
                f'MULTI-CLIP REFERENCE CHOREOGRAPHY ({s5_ref_video_count} stitched clips via {slot5_ref_video_combine_mode}): '
                f'Transition organically across all {s5_ref_video_count} stitched reference motion sequences across the {s5_actual_dur_s:.1f}s timeline while preserving unbroken character identity and clothing continuity.'
            )

    has_slot1_or_slot4_canvas = bool(s1_bhwc is not None or s4_bhwc is not None or has_video_scene_template)
    omni_bundle = {
        'active': True,
        'has_image_slots': bool(has_image_slots),
        'has_slot1_image': bool(s1_bhwc is not None),
        'same_s1_s3': bool(same_s1_s3),
        'has_explicit_slot3_override': bool(has_explicit_slot3_override),
        'has_slot1_or_slot4_canvas': bool(has_slot1_or_slot4_canvas),
        'slot1_slot4_composited': bool(slot1_slot4_composited),
        'slot1_slot4_pure_bg_fallback': bool(slot1_slot4_pure_bg_fallback),
        'slot1_matte_source': str(s1_matte_source),
        'has_video_scene_template': bool(has_video_scene_template),
        'slot5_motion_only_guide': bool(slot5_motion_only_guide),
        's5_has_two_people': bool(has_two_s5_people),
        'master_composite_image': master_out if has_image_slots else None,
        'slot5_scene_template_image': master_out if has_video_scene_template else None,
        'slot5_motion_strip_image': s5_motion_strip_bhwc,
        'slot5_action_keyframes': s5_action_keyframes_bhwc,
        'slot5_kinematic_telemetry': {**dict(s5_kinematic_telemetry or {}), 's5_has_two_people': bool(has_two_s5_people)},
        'slot5_timeline_entry_sec': float(eff_s5_entry_sec),
        'slot5_timeline_exit_sec': float(s5_timeline_exit_sec),
        'slot5_actual_duration_sec': float(s5_actual_dur_s),
        'slot5_clip_exhausted': bool(s5_clip_exhausted),
        'slot5_prompt_only_zero_latent': bool(s5_prompt_only_zero_latent),
        'slot5_action_only_override': bool(s5_action_only_override),
        'slot1_character_ref_image': s1_char_crop_bhwc,
        'slot1_subject_mask': s1_subj_mask_out,
        'slot1_skin_rgb': s1_skin_rgb_list,
        'raw_slot1_fullres': (master_out if has_video_scene_template else (s1_rgb if s1_rgb is not None else (master_out if has_image_slots else None))),
        'clean_slot1_image': (master_out if has_video_scene_template else (s1_bhwc if s1_bhwc is not None else (master_out if has_image_slots else None))),
        'inpaint_mask': mask_out,
        'has_inpaint_mask': bool(has_image_slots and float(mask_out.max().item()) > 0.02),
        'adaptive_fusion_noise_mask': adaptive_fusion_mask,
        'prompt_directives': '\n\n'.join(prompt_directives),
        'slot1_focus_mode': str(slot1_focus_mode),
        'slot1_strength': float(slot1_strength),
        'slot2_person_image': s2_clean_bhwc,
        'slot2_raw_fullres_image': s2_rgb if s2_rgb is not None else s2_clean_bhwc,
        'slot2_face_crop': s2_clean_bhwc,
        'slot2_explicit_user_input': bool(has_explicit_slot2_override),
        'slot1_from_refpack': bool(s1_hydrated_from_refpack),
        'slot2_from_refpack': bool(s2_hydrated_from_refpack),
        'slot3_from_refpack': bool(s3_hydrated_from_refpack),
        'slot4_from_refpack': bool(s4_hydrated_from_refpack),
        'slot2_focus_mode': str(slot2_focus_mode),
        'slot2_identity_strength': float(slot2_identity_strength),
        'slot2_adetailer_denoise': float(slot2_adetailer_denoise),
        'slot3_clothing_image': s3_clean_bhwc,
        'slot3_raw_image': s3_clean_bhwc,
        'slot3_same_as_slot1': bool(same_s1_s3),
        'slot3_focus_mode': str(slot3_focus_mode),
        'slot3_ootd_strength': float(slot3_ootd_strength),
        'slot3_preserve_neck_and_hands': bool(slot3_preserve_neck_and_hands),
        'slot4_background_image': s4_clean_bhwc,
        'slot4_focus_mode': str(slot4_focus_mode),
        'slot4_depth_and_tile_strength': float(slot4_depth_and_tile_strength),
        'slot4_horizon_relight_match': float(slot4_horizon_relight_match),
        'slot5_reference_video': s5_video_bhwc if use_s5_mocap else None,
        'slot5_reference_audio': (s5_audio_dict if (use_s5_mocap and not s5_prompt_only_zero_latent and not s5_action_only_override) else None),
        'slot5_start_offset_sec': float(slot5_start_offset_sec or 0.0),
        'slot5_duration_mode': str(slot5_duration_mode),
        'slot5_duration_seconds': float(eff_slot5_dur_s),
        'slot5_follow_master_duration': bool(follow_master_dur),
        'slot5_match_full_video': bool(match_full_vid),
        'slot5_focus_mode': str(slot5_focus_mode),
        'slot5_motion_strength': float(slot5_motion_strength),
        'slot5_video_path': str(s5_video_path or ''),
        'slot5_ref_video_count': int(s5_ref_video_count),
        'slot5_ref_video_sources': list(s5_ref_video_sources),
        'slot5_ref_video_combine_mode': str(slot5_ref_video_combine_mode),
        'control_maps_preview': preview_out,
        'depth_1ch': depth_1ch_out.detach().cpu(),
        'depth_source': depth_source_tag,
        'openpose_map': cn_maps['openpose'].detach().cpu(),
        'canny_map': cn_maps['canny'].detach().cpu(),
        'lineart_map': cn_maps['lineart'].detach().cpu(),
        'h3_refpack_spec': dict(h3_refmod_spec) if isinstance(h3_refmod_spec, dict) else None,
        'h3_refmod_spec': dict(h3_refmod_spec) if isinstance(h3_refmod_spec, dict) else None,
    }
    raw_omni_bundle = dict(omni_bundle)
    _merge_omni_bundle_into_bus(bus, raw_omni_bundle, t2i_locked_by_01, int(w), int(h))

    ui_meta = []
    try:
        from datetime import datetime
        temp_dir = Path(folder_paths.get_temp_directory())
        temp_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime('%Y%m%d_%H%M%S')
        comp_fname = f'EZ_OmniRef_Master_{ts}.png'
        quad_fname = f'EZ_OmniRef_ControlQuad_{ts}.png'
        c_u8 = np.clip(master_out[0].numpy() * 255.0, 0, 255).astype(np.uint8)
        q_u8 = np.clip(preview_out[0].numpy() * 255.0, 0, 255).astype(np.uint8)
        Image.fromarray(c_u8).save(str(temp_dir / comp_fname))
        q_pil = Image.fromarray(q_u8)
        draw = ImageDraw.Draw(q_pil)
        draw.text((8, 6), '[1] OPENPOSE 17J + CANNY + LINEART', fill=(0, 240, 255))
        draw.text((q_w + 8, 6), '[2] SLOT 2 PERSON REF (CLEAN)', fill=(250, 204, 21))
        draw.text((8, q_h + 6), '[3] SLOT 3 GARMENT REF (CLEAN)', fill=(244, 114, 182))
        draw.text((q_w + 8, q_h + 6), '[4] SLOT 4 BG / SLOT 5 MOCAP REF', fill=(52, 211, 153))
        q_pil.save(str(temp_dir / quad_fname))
        ui_meta.append({'filename': comp_fname, 'anatomy_png': quad_fname, 'subfolder': '', 'type': 'temp'})
    except Exception:
        pass

    if len(omni_exec_cache) >= 8:
        omni_exec_cache.pop(next(iter(omni_exec_cache)), None)
    omni_exec_cache[omni_cache_key] = (master_out, mask_out, person_out, cloth_out, bg_out, preview_out, raw_omni_bundle, ref_video_out, list(ui_meta), (int(w), int(h)))
    return master_out, mask_out, person_out, cloth_out, bg_out, preview_out, bus, ref_video_out, ui_meta
