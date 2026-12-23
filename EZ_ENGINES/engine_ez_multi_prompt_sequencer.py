# -*- coding: utf-8 -*-
"""
EZ Cinematrix Multi-Prompt & Long-Film Scene Sequencer Engine (v3.5 / v200).

Provides:
- Unified Scene Card schema & quick-paste text splitter (`---`, `===`, `Scene N:`, numbered lists)
- Deterministic per-scene seed calculation & continuity mode normalization
- Disk-checkpointed project manifests (`Cinematrix_Movies/<project_id>/manifest.json`)
- Crisp last-frame PNG extraction & ComfyUI input staging for seamless `[01]` handoff
- FFmpeg Master Film Stitcher with frame-accurate cuts, click-free 25 ms audio crossfades,
  short dissolves, and optional continuous BGM underlay
- ComfyUI PromptServer HTTP routes for the EZ [02] / EZ [17] visual Scene Card Sequencer UI
"""
import json
import os
import re
import shutil
import subprocess
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

MULTI_PROMPT_SCHEMA_VERSION = 'ez_multi_prompt_queue_v1'

CONTINUITY_MODES = (
    'start',
    'seamless_frame_and_refpack',
    'hard_cut_refpack_only',
    'standalone',
)

STITCH_TRANSITION_MODES = (
    'micro_audio_xfade',
    'hard_cut',
    'short_dissolve',
)

SEED_STEP_MODES = (
    'increment',
    'random',
    'fixed',
)

VLM_COMPILE_MODES = (
    'auto',
    'compact_image_only',
    'direct_bypass',
    'full_timeline',
)


def sanitize_project_id(raw_id: str) -> str:
    clean = re.sub(r'[^a-zA-Z0-9_-]+', '_', str(raw_id or '').strip()).strip('_-')
    if not clean:
        clean = f"movie_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    return clean[:64]


def _resolve_comfy_output_dir(base_dir: str = '') -> Path:
    if base_dir:
        p = Path(base_dir)
        p.mkdir(parents=True, exist_ok=True)
        return p
    try:
        import folder_paths  # type: ignore
        out_dir = Path(folder_paths.get_output_directory())
        out_dir.mkdir(parents=True, exist_ok=True)
        return out_dir
    except Exception:
        fallback = Path.cwd() / 'output'
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback


def _resolve_comfy_input_dir(base_dir: str = '') -> Path:
    if base_dir:
        p = Path(base_dir)
        p.mkdir(parents=True, exist_ok=True)
        return p
    try:
        import folder_paths  # type: ignore
        in_dir = Path(folder_paths.get_input_directory())
        in_dir.mkdir(parents=True, exist_ok=True)
        return in_dir
    except Exception:
        fallback = Path.cwd() / 'input'
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback


def get_movies_output_root(base_dir: str = '') -> Path:
    root = _resolve_comfy_output_dir(base_dir) / 'Cinematrix_Movies'
    root.mkdir(parents=True, exist_ok=True)
    return root


def discover_available_refpacks_for_sequencer() -> List[str]:
    found: List[str] = []
    try:
        from .engine_ez_h3_refpack import list_h3_refpacks
        for item in (list_h3_refpacks(include_none=False) or []):
            s = str(item or '').strip()
            if s and s.lower() != 'none' and s not in found:
                found.append(s)
    except Exception:
        pass
    if not found:
        try:
            import folder_paths  # type: ignore
            models_root = getattr(folder_paths, 'models_dir', None)
            if models_root:
                rp_dir = Path(str(models_root)) / 'refpacks'
                if rp_dir.is_dir():
                    for p in sorted(rp_dir.rglob('*')):
                        if p.is_file() and p.suffix.lower() in ('.safetensors', '.ezref'):
                            rel = str(p.relative_to(rp_dir)).replace('\\', '/')
                            if rel not in found:
                                found.append(rel)
        except Exception:
            pass
    return ['Follow [13]', 'None'] + found


def normalize_continuity_mode(raw_mode: str, scene_index: int = 1, queue_mode: str = 'video_movie') -> str:
    low = str(raw_mode or '').strip().lower()
    if low in CONTINUITY_MODES:
        return low
    if any(k in low for k in ('seamless', 'last_frame', 'sista', 'frame_and_refpack', 'continue')):
        return 'seamless_frame_and_refpack'
    if any(k in low for k in ('hard_cut', 'hard', 'refpack_only', 'bara_refpack', 'cut', 'klipp')):
        return 'hard_cut_refpack_only'
    if any(k in low for k in ('standalone', 'frist', 'independent', 'none')):
        return 'standalone'
    if str(queue_mode or '').strip().lower() == 'image_batch':
        return 'standalone'
    return 'start' if int(scene_index) <= 1 else 'seamless_frame_and_refpack'


def build_scene_seed(base_seed: int, scene_index: int, seed_step_mode: str = 'increment', scene_seed_offset: int = 0) -> int:
    b = max(0, int(base_seed or 0))
    idx = max(1, int(scene_index or 1))
    off = int(scene_seed_offset or 0)
    mode = str(seed_step_mode or 'increment').strip().lower()
    if mode == 'fixed':
        return max(0, b + off)
    if mode == 'random':
        # Deterministic reproducible per-scene hash mix when offset is 0, shifted by scene index
        mix = ((b + 1) * 6364136223846793005 + idx * 1442695040888963407 + off * 2654435761) & 0xFFFFFFFFFFFF
        return int(mix % 9007199254740991)
    return max(0, (b + (idx - 1) + off) % 9007199254740991)


def split_text_to_scene_cards(
    raw_text: str,
    mode: str = 'video_movie',
    default_duration_sec: float = 10.0,
    default_refpack: str = 'Follow [13]',
) -> List[Dict]:
    """
    Splits plain-text multi-prompt lists into normalized Scene Cards.
    Supports:
    - Explicit horizontal separators (`---`, `===`, `***`)
    - Scene headers (`[Scene 1]`, `Scene 2:`, `Scen 3:`, `Prompt 4:`)
    - Numbered lists (`1. ...`, `2) ...`)
    - Blank-line separated paragraphs (when 2+ paragraphs exist)
    - Optional inline directives inside a block:
      `[refpack: name.safetensors]`, `[duration: 12s]`, `[cut: hard|seamless|standalone]`
    """
    txt = str(raw_text or '').replace('\r\n', '\n').replace('\r', '\n').strip()
    if not txt:
        return []

    raw_blocks: List[str] = []
    if re.search(r'(?m)^\s*(?:---+|===+|\*\*\*+)\s*$', txt):
        raw_blocks = [b.strip() for b in re.split(r'(?m)^\s*(?:---+|===+|\*\*\*+)\s*$', txt) if b.strip()]
    elif re.search(r'(?im)^\s*(?:\[?\s*(?:scene|scen|prompt|shot|akt|act)\s*\d+\s*[\]:\-]?)', txt):
        parts = re.split(r'(?im)^(?=\s*\[?\s*(?:scene|scen|prompt|shot|akt|act)\s*\d+\s*[\]:\-]?)', txt)
        for p in parts:
            cleaned = re.sub(r'(?im)^\s*\[?\s*(?:scene|scen|prompt|shot|akt|act)\s*\d+\s*[\]:\-]?\s*', '', p.strip(), count=1).strip()
            if cleaned:
                raw_blocks.append(cleaned)
    elif len(re.findall(r'(?m)^\s*\d+[\.\)]\s+\S+', txt)) >= 2:
        parts = re.split(r'(?m)^(?=\s*\d+[\.\)]\s+)', txt)
        for p in parts:
            cleaned = re.sub(r'(?m)^\s*\d+[\.\)]\s+', '', p.strip(), count=1).strip()
            if cleaned:
                raw_blocks.append(cleaned)
    elif '\n\n' in txt:
        cands = [b.strip() for b in re.split(r'\n\s*\n+', txt) if b.strip()]
        raw_blocks = cands if len(cands) >= 2 else [txt]
    else:
        raw_blocks = [txt]

    cards: List[Dict] = []
    q_mode = 'image_batch' if str(mode or '').strip().lower() == 'image_batch' else 'video_movie'
    for idx, block in enumerate(raw_blocks, start=1):
        prompt_text = block
        rp_file = str(default_refpack or 'Follow [13]').strip() or 'Follow [13]'
        dur_s = max(2.0, min(180.0, float(default_duration_sec or 10.0)))
        cont_raw = ''

        m_rp = re.search(r'(?i)\[\s*refpack\s*:\s*([^\]]+)\]', prompt_text)
        if m_rp:
            rp_file = m_rp.group(1).strip()
            prompt_text = (prompt_text[:m_rp.start()] + prompt_text[m_rp.end():]).strip()

        m_dur = re.search(r'(?i)\[\s*(?:dur|duration|length)\s*:\s*(\d+(?:\.\d+)?)\s*s?\s*\]', prompt_text)
        if m_dur:
            try:
                dur_s = max(2.0, min(180.0, float(m_dur.group(1))))
            except Exception:
                pass
            prompt_text = (prompt_text[:m_dur.start()] + prompt_text[m_dur.end():]).strip()

        m_cut = re.search(r'(?i)\[\s*(?:cut|continuity|mode)\s*:\s*([^\]]+)\]', prompt_text)
        if m_cut:
            cont_raw = m_cut.group(1).strip()
            prompt_text = (prompt_text[:m_cut.start()] + prompt_text[m_cut.end():]).strip()

        prompt_text = re.sub(r'\s{2,}', ' ', prompt_text).strip()
        if not prompt_text:
            continue

        cards.append({
            'id': f'scene_{idx:02d}',
            'index': idx,
            'enabled': True,
            'prompt': prompt_text,
            'negative_override': '',
            'refpack_file': rp_file,
            'refpack_role_filter': 'ALL',
            'continuity_mode': normalize_continuity_mode(cont_raw, scene_index=idx, queue_mode=q_mode),
            'duration_sec': round(dur_s, 2),
            'seed_offset': 0,
            'status': 'pending',
        })
    return cards


def has_inline_multi_prompt_markers(raw_text: str) -> bool:
    txt = str(raw_text or '').replace('\r\n', '\n').replace('\r', '\n').strip()
    if not txt:
        return False
    if re.search(r'(?m)^\s*(?:---+|===+)\s*$', txt):
        parts = [b.strip() for b in re.split(r'(?m)^\s*(?:---+|===+)\s*$', txt) if b.strip()]
        return len(parts) >= 2
    return False


def parse_multi_prompt_queue(
    raw_queue_json: str = '',
    fallback_text: str = '',
    default_duration_sec: float = 10.0,
    default_mode: str = 'image_batch',
) -> Dict:
    """
    Parses structured `multi_prompt_queue_json` (from the UI Scene Card panel) OR
    auto-detects explicit `---` / `===` multi-prompt delimiters in `fallback_text`.
    Returns a normalized queue dict with `active: bool` (True when >= 2 enabled scenes or
    explicit structured queue with >= 1 enabled scene).
    """
    raw_j = str(raw_queue_json or '').strip()
    q_mode = 'image_batch' if str(default_mode or '').strip().lower() == 'image_batch' else 'video_movie'
    parsed_obj = None

    if raw_j:
        if raw_j.startswith('{') or raw_j.startswith('['):
            try:
                cand = json.loads(raw_j)
                if isinstance(cand, dict):
                    parsed_obj = cand
                elif isinstance(cand, list):
                    parsed_obj = {'scenes': cand}
            except Exception:
                parsed_obj = None
        else:
            cards = split_text_to_scene_cards(raw_j, mode=q_mode, default_duration_sec=default_duration_sec)
            if cards:
                parsed_obj = {'scenes': cards, 'mode': q_mode}

    if parsed_obj is None and has_inline_multi_prompt_markers(fallback_text):
        cards = split_text_to_scene_cards(fallback_text, mode=q_mode, default_duration_sec=default_duration_sec)
        if len(cards) >= 2:
            parsed_obj = {'scenes': cards, 'mode': q_mode, 'from_inline_delimiters': True}

    if not isinstance(parsed_obj, dict):
        return {
            'schema': MULTI_PROMPT_SCHEMA_VERSION,
            'active': False,
            'project_id': '',
            'mode': q_mode,
            'global_seed_step': 'increment',
            'stitch_transition': 'micro_audio_xfade',
            'vlm_compile_mode': 'auto',
            'scenes': [],
            'enabled_scenes': [],
        }

    eff_mode = str(parsed_obj.get('mode') or q_mode).strip().lower()
    if eff_mode not in ('image_batch', 'video_movie'):
        eff_mode = q_mode
    seed_step = str(parsed_obj.get('global_seed_step') or 'increment').strip().lower()
    if seed_step not in SEED_STEP_MODES:
        seed_step = 'increment'
    stitch_tr = str(parsed_obj.get('stitch_transition') or 'micro_audio_xfade').strip().lower()
    if stitch_tr not in STITCH_TRANSITION_MODES:
        stitch_tr = 'micro_audio_xfade'
    vlm_cmode = str(parsed_obj.get('vlm_compile_mode') or 'auto').strip().lower()
    if vlm_cmode not in VLM_COMPILE_MODES:
        vlm_cmode = 'auto'

    norm_scenes: List[Dict] = []
    for raw_idx, item in enumerate(parsed_obj.get('scenes') or [], start=1):
        if isinstance(item, str):
            p_txt = item.strip()
            if not p_txt:
                continue
            item = {'prompt': p_txt}
        if not isinstance(item, dict):
            continue
        p_txt = str(item.get('prompt') or '').strip()
        if not p_txt:
            continue
        sc_idx = len(norm_scenes) + 1
        sc_id = re.sub(r'[^a-zA-Z0-9_-]+', '_', str(item.get('id') or f'scene_{sc_idx:02d}')).strip('_-') or f'scene_{sc_idx:02d}'
        try:
            dur_val = max(2.0, min(180.0, float(item.get('duration_sec') or default_duration_sec or 10.0)))
        except Exception:
            dur_val = float(default_duration_sec or 10.0)
        try:
            seed_off = int(item.get('seed_offset') or 0)
        except Exception:
            seed_off = 0
        norm_scenes.append({
            'id': sc_id,
            'index': sc_idx,
            'enabled': bool(item.get('enabled', True)),
            'prompt': p_txt,
            'negative_override': str(item.get('negative_override') or '').strip(),
            'refpack_file': str(item.get('refpack_file') or 'Follow [13]').strip() or 'Follow [13]',
            'refpack_role_filter': str(item.get('refpack_role_filter') or 'ALL').strip() or 'ALL',
            'continuity_mode': normalize_continuity_mode(item.get('continuity_mode', ''), scene_index=sc_idx, queue_mode=eff_mode),
            'duration_sec': round(dur_val, 2),
            'seed_offset': seed_off,
            'status': str(item.get('status') or 'pending').strip().lower(),
            'last_output_video': str(item.get('last_output_video') or '').strip(),
            'last_output_image': str(item.get('last_output_image') or '').strip(),
            'last_frame_path': str(item.get('last_frame_path') or '').strip(),
        })

    enabled_scenes = [s for s in norm_scenes if s['enabled']]
    is_active = len(enabled_scenes) >= 2 or (bool(parsed_obj.get('force_active', False)) and len(enabled_scenes) >= 1)
    proj_id = sanitize_project_id(str(parsed_obj.get('project_id') or '')) if is_active else str(parsed_obj.get('project_id') or '').strip()

    return {
        'schema': MULTI_PROMPT_SCHEMA_VERSION,
        'active': bool(is_active),
        'project_id': proj_id,
        'mode': eff_mode,
        'global_seed_step': seed_step,
        'stitch_transition': stitch_tr,
        'vlm_compile_mode': vlm_cmode,
        'from_inline_delimiters': bool(parsed_obj.get('from_inline_delimiters', False)),
        'scenes': norm_scenes,
        'enabled_scenes': enabled_scenes,
    }


def load_or_init_project_manifest(
    project_id: str,
    scenes: Optional[List[Dict]] = None,
    mode: str = 'video_movie',
    stitch_transition: str = 'micro_audio_xfade',
    base_dir: str = '',
) -> Tuple[Path, Dict]:
    clean_pid = sanitize_project_id(project_id)
    proj_dir = get_movies_output_root(base_dir) / clean_pid
    proj_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = proj_dir / 'manifest.json'
    manifest: Dict = {}
    if manifest_path.is_file():
        try:
            loaded = json.loads(manifest_path.read_text(encoding='utf-8'))
            if isinstance(loaded, dict):
                manifest = loaded
        except Exception:
            manifest = {}

    if not manifest:
        manifest = {
            'schema': MULTI_PROMPT_SCHEMA_VERSION,
            'project_id': clean_pid,
            'mode': str(mode or 'video_movie'),
            'stitch_transition': str(stitch_transition or 'micro_audio_xfade'),
            'created_at': datetime.now().isoformat(timespec='seconds'),
            'updated_at': datetime.now().isoformat(timespec='seconds'),
            'scenes': [],
            'master_video_path': '',
        }

    if isinstance(scenes, list) and scenes:
        existing_by_id = {
            str(s.get('id')): s
            for s in (manifest.get('scenes') or [])
            if isinstance(s, dict) and s.get('id')
        }
        merged = []
        for idx, sc in enumerate(scenes, start=1):
            sc_copy = dict(sc)
            sid = str(sc_copy.get('id') or f'scene_{idx:02d}')
            prev = existing_by_id.get(sid) or {}
            for keep_k in ('video_path', 'image_path', 'last_frame_path', 'staged_input_name', 'status', 'seed'):
                if not sc_copy.get(keep_k) and prev.get(keep_k):
                    sc_copy[keep_k] = prev[keep_k]
            merged.append(sc_copy)
        manifest['scenes'] = merged

    manifest['updated_at'] = datetime.now().isoformat(timespec='seconds')
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding='utf-8')
    return proj_dir, manifest


def stage_frame_to_comfy_input(frame_path: Path, project_id: str, scene_id: str, input_base_dir: str = '') -> str:
    """
    Copies a scene's last-frame PNG into ComfyUI's input directory (`ez_sequencer/...`)
    so EZ [01] `source_image` can load it directly on the next scene pass.
    Returns the relative filename suitable for `LoadImage` / `EZ [01].source_image`.
    """
    if not frame_path.is_file():
        return ''
    in_root = _resolve_comfy_input_dir(input_base_dir)
    stage_dir = in_root / 'ez_sequencer'
    stage_dir.mkdir(parents=True, exist_ok=True)
    clean_pid = sanitize_project_id(project_id)
    clean_sid = re.sub(r'[^a-zA-Z0-9_-]+', '_', str(scene_id or 'scene')).strip('_-') or 'scene'
    dest_name = f'{clean_pid}_{clean_sid}_last_frame.png'
    dest_path = stage_dir / dest_name
    shutil.copy2(str(frame_path), str(dest_path))
    return f'ez_sequencer/{dest_name}'


def extract_and_save_last_frame_from_tensor(frames_bhwc, out_path: Path) -> str:
    """
    Saves the final RGB frame from a `[F, H, W, C]` float tensor (0..1) or numpy array as PNG.
    """
    try:
        import numpy as np
        from PIL import Image
        arr = frames_bhwc
        if hasattr(arr, 'detach'):
            arr = arr.detach().cpu().float().numpy()
        arr = np.asarray(arr)
        if arr.ndim == 4 and arr.shape[0] > 0:
            last_f = arr[-1]
        elif arr.ndim == 3:
            last_f = arr
        else:
            return ''
        if last_f.shape[-1] >= 3:
            last_f = last_f[..., :3]
        if last_f.dtype != np.uint8:
            if float(last_f.max()) <= 1.5:
                last_f = np.clip(last_f * 255.0, 0, 255).astype(np.uint8)
            else:
                last_f = np.clip(last_f, 0, 255).astype(np.uint8)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(last_f).save(str(out_path))
        return str(out_path)
    except Exception:
        return ''


def _resolve_ffmpeg_bin() -> str:
    ff = shutil.which('ffmpeg')
    if ff:
        return ff
    try:
        import imageio_ffmpeg  # type: ignore
        return str(imageio_ffmpeg.get_ffmpeg_exe() or '')
    except Exception:
        return ''


def _resolve_ffprobe_bin(ffmpeg_bin: str = '') -> str:
    fp = shutil.which('ffprobe')
    if fp:
        return fp
    if ffmpeg_bin:
        cand = Path(ffmpeg_bin).with_name('ffprobe' + Path(ffmpeg_bin).suffix)
        if cand.is_file():
            return str(cand)
    return ''


def extract_last_frame_from_video_ffmpeg(video_path: str, out_png_path: Path) -> str:
    ff = _resolve_ffmpeg_bin()
    if not ff or not video_path or not Path(video_path).is_file():
        return ''
    out_png_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ff, '-y', '-hide_banner', '-loglevel', 'error',
        '-sseof', '-0.12',
        '-i', str(video_path),
        '-update', '1',
        '-frames:v', '1',
        str(out_png_path),
    ]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if res.returncode == 0 and out_png_path.is_file() and out_png_path.stat().st_size > 64:
            return str(out_png_path)
    except Exception:
        pass
    return ''


def record_scene_checkpoint(
    project_id: str,
    scene_id: str,
    scene_index: int = 1,
    prompt: str = '',
    video_path: str = '',
    image_path: str = '',
    last_frame_path: str = '',
    refpack_file: str = '',
    continuity_mode: str = '',
    duration_sec: float = 0.0,
    seed: int = 0,
    base_dir: str = '',
    input_base_dir: str = '',
) -> Dict:
    """
    Records a completed scene checkpoint into `manifest.json`, copies the clip into the
    project directory (`scene_XX.mp4`), ensures `scene_XX_last_frame.png` exists, and stages
    that last frame into ComfyUI's `input/ez_sequencer/` folder for the next scene.
    """
    proj_dir, manifest = load_or_init_project_manifest(project_id, base_dir=base_dir)
    clean_sid = re.sub(r'[^a-zA-Z0-9_-]+', '_', str(scene_id or f'scene_{scene_index:02d}')).strip('_-') or f'scene_{scene_index:02d}'

    stored_video = str(video_path or '').strip()
    if stored_video and Path(stored_video).is_file():
        src_v = Path(stored_video)
        dst_v = proj_dir / f'{clean_sid}{src_v.suffix or ".mp4"}'
        if src_v.resolve() != dst_v.resolve():
            shutil.copy2(str(src_v), str(dst_v))
        stored_video = str(dst_v)

    stored_image = str(image_path or '').strip()
    if stored_image and Path(stored_image).is_file():
        src_i = Path(stored_image)
        dst_i = proj_dir / f'{clean_sid}_keyframe{src_i.suffix or ".png"}'
        if src_i.resolve() != dst_i.resolve():
            shutil.copy2(str(src_i), str(dst_i))
        stored_image = str(dst_i)

    stored_last = str(last_frame_path or '').strip()
    dst_last = proj_dir / f'{clean_sid}_last_frame.png'
    if stored_last and Path(stored_last).is_file():
        if Path(stored_last).resolve() != dst_last.resolve():
            shutil.copy2(stored_last, str(dst_last))
        stored_last = str(dst_last)
    elif stored_video and Path(stored_video).is_file():
        extracted = extract_last_frame_from_video_ffmpeg(stored_video, dst_last)
        if extracted:
            stored_last = extracted
    elif stored_image and Path(stored_image).is_file():
        shutil.copy2(stored_image, str(dst_last))
        stored_last = str(dst_last)

    staged_input = ''
    if stored_last and Path(stored_last).is_file():
        staged_input = stage_frame_to_comfy_input(Path(stored_last), project_id, clean_sid, input_base_dir=input_base_dir)

    scenes = list(manifest.get('scenes') or [])
    entry = None
    for s in scenes:
        if isinstance(s, dict) and str(s.get('id')) == clean_sid:
            entry = s
            break
    if entry is None:
        entry = {'id': clean_sid, 'index': int(scene_index or len(scenes) + 1), 'enabled': True}
        scenes.append(entry)

    entry.update({
        'index': int(scene_index or entry.get('index') or 1),
        'prompt': str(prompt or entry.get('prompt') or ''),
        'video_path': stored_video,
        'image_path': stored_image,
        'last_frame_path': stored_last,
        'staged_input_name': staged_input,
        'refpack_file': str(refpack_file or entry.get('refpack_file') or ''),
        'continuity_mode': str(continuity_mode or entry.get('continuity_mode') or ''),
        'duration_sec': float(duration_sec or entry.get('duration_sec') or 0.0),
        'seed': int(seed or entry.get('seed') or 0),
        'status': 'done',
        'completed_at': datetime.now().isoformat(timespec='seconds'),
    })
    scenes.sort(key=lambda x: int(x.get('index') or 0))
    manifest['scenes'] = scenes
    manifest['updated_at'] = datetime.now().isoformat(timespec='seconds')
    (proj_dir / 'manifest.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding='utf-8')
    return {
        'status': 'ok',
        'project_id': manifest['project_id'],
        'scene': entry,
        'manifest_path': str(proj_dir / 'manifest.json'),
    }


def _probe_video_meta(video_path: str, ffmpeg_bin: str = '') -> Dict:
    meta = {'duration': 0.0, 'width': 0, 'height': 0, 'fps': 24.0, 'has_audio': False}
    fp = _resolve_ffprobe_bin(ffmpeg_bin)
    if fp:
        try:
            cmd = [
                fp, '-v', 'error', '-print_format', 'json',
                '-show_streams', '-show_format', str(video_path),
            ]
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
            if res.returncode == 0 and res.stdout.strip():
                info = json.loads(res.stdout)
                fmt = info.get('format') or {}
                if fmt.get('duration'):
                    meta['duration'] = float(fmt['duration'])
                for st in (info.get('streams') or []):
                    ct = str(st.get('codec_type') or '')
                    if ct == 'video' and meta['width'] == 0:
                        meta['width'] = int(st.get('width') or 0)
                        meta['height'] = int(st.get('height') or 0)
                        r_fps = str(st.get('avg_frame_rate') or st.get('r_frame_rate') or '24/1')
                        if '/' in r_fps:
                            num, den = r_fps.split('/', 1)
                            if float(den) > 0:
                                meta['fps'] = round(float(num) / float(den), 3)
                        if meta['duration'] <= 0.0 and st.get('duration'):
                            meta['duration'] = float(st['duration'])
                    elif ct == 'audio':
                        meta['has_audio'] = True
                return meta
        except Exception:
            pass
    # Fallback via ffmpeg stderr probe if ffprobe is missing
    if ffmpeg_bin:
        try:
            res = subprocess.run([ffmpeg_bin, '-hide_banner', '-i', str(video_path)], capture_output=True, text=True, timeout=15)
            txt = res.stderr or ''
            m_dur = re.search(r'Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)', txt)
            if m_dur:
                meta['duration'] = int(m_dur.group(1)) * 3600 + int(m_dur.group(2)) * 60 + float(m_dur.group(3))
            m_wh = re.search(r'Video:.*?,\s*(\d{2,5})x(\d{2,5})', txt)
            if m_wh:
                meta['width'] = int(m_wh.group(1))
                meta['height'] = int(m_wh.group(2))
            if 'Audio:' in txt:
                meta['has_audio'] = True
        except Exception:
            pass
    return meta


def stitch_project_scenes_to_master_mp4(
    project_id: str,
    scene_video_paths: Optional[List[str]] = None,
    transition_mode: str = 'micro_audio_xfade',
    crossfade_ms: int = 25,
    bgm_audio_path: str = '',
    bgm_volume_db: float = -24.0,
    base_dir: str = '',
) -> Dict:
    """
    Concatenates all completed scene videos for a project into one frame-accurate
    `EZ_Movie_<project_id>_MASTER.mp4` using FFmpeg, with optional 25 ms click-free audio
    crossfade, 0.25s video dissolve, and optional continuous BGM underlay.
    """
    proj_dir, manifest = load_or_init_project_manifest(project_id, base_dir=base_dir)
    clips: List[Path] = []
    if isinstance(scene_video_paths, list) and scene_video_paths:
        for p_str in scene_video_paths:
            p = Path(str(p_str or '').strip())
            if p.is_file():
                clips.append(p)
    else:
        for sc in sorted(manifest.get('scenes') or [], key=lambda x: int(x.get('index') or 0)):
            if not isinstance(sc, dict) or not sc.get('enabled', True):
                continue
            vp = str(sc.get('video_path') or '').strip()
            if vp and Path(vp).is_file():
                clips.append(Path(vp))

    if not clips:
        return {'status': 'error', 'message': 'No completed scene clips found to stitch.', 'clip_count': 0}

    ff = _resolve_ffmpeg_bin()
    if not ff:
        return {'status': 'error', 'message': 'FFmpeg binary not found on system PATH or imageio_ffmpeg.', 'clip_count': len(clips)}

    clean_pid = manifest['project_id']
    master_fname = f'EZ_Movie_{clean_pid}_MASTER.mp4'
    master_path = proj_dir / master_fname

    tr_mode = str(transition_mode or manifest.get('stitch_transition') or 'micro_audio_xfade').strip().lower()
    if tr_mode not in STITCH_TRANSITION_MODES:
        tr_mode = 'micro_audio_xfade'

    metas = [_probe_video_meta(str(c), ff) for c in clips]
    ref_w = next((m['width'] for m in metas if m['width'] > 0), 832)
    ref_h = next((m['height'] for m in metas if m['height'] > 0), 480)
    ref_fps = next((m['fps'] for m in metas if m['fps'] > 1.0), 24.0)
    any_audio = any(m['has_audio'] for m in metas)
    total_dur_est = sum(max(0.1, float(m['duration'] or 0.0)) for m in metas)

    has_bgm = bool(bgm_audio_path and Path(bgm_audio_path).is_file())
    cmd: List[str] = [ff, '-y', '-hide_banner', '-loglevel', 'error']
    for c in clips:
        cmd.extend(['-i', str(c)])
    bgm_idx = -1
    if has_bgm:
        bgm_idx = len(clips)
        cmd.extend(['-stream_loop', '-1', '-i', str(bgm_audio_path)])

    filter_parts: List[str] = []
    for i, m in enumerate(metas):
        filter_parts.append(
            f'[{i}:v]scale={ref_w}:{ref_h}:force_original_aspect_ratio=decrease,'
            f'pad={ref_w}:{ref_h}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={ref_fps:.3f},format=yuv420p[v{i}]'
        )
        if any_audio or has_bgm:
            if m['has_audio']:
                filter_parts.append(f'[{i}:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo[a{i}]')
            else:
                sil_d = max(0.2, float(m['duration'] or 1.0))
                filter_parts.append(f'anullsrc=r=48000:cl=stereo:d={sil_d:.3f}[a{i}]')

    n_clips = len(clips)
    if n_clips == 1:
        v_out_lbl = '[v0]'
        a_out_lbl = '[a0]' if (any_audio or has_bgm) else ''
    elif tr_mode == 'short_dissolve' and all(m['duration'] >= 0.8 for m in metas):
        xf_s = 0.25
        cur_v = '[v0]'
        cur_a = '[a0]' if (any_audio or has_bgm) else ''
        running_offset = max(0.1, metas[0]['duration'] - xf_s)
        for i in range(1, n_clips):
            nxt_v = f'[vx{i}]'
            filter_parts.append(f'{cur_v}[v{i}]xfade=transition=fade:duration={xf_s:.3f}:offset={running_offset:.3f}{nxt_v}')
            cur_v = nxt_v
            if any_audio or has_bgm:
                nxt_a = f'[ax{i}]'
                filter_parts.append(f'{cur_a}[a{i}]acrossfade=d={xf_s:.3f}:c1=tri:c2=tri{nxt_a}')
                cur_a = nxt_a
            running_offset = max(0.1, running_offset + metas[i]['duration'] - xf_s)
        v_out_lbl = cur_v
        a_out_lbl = cur_a
    else:
        v_inputs = ''.join(f'[v{i}]' for i in range(n_clips))
        filter_parts.append(f'{v_inputs}concat=n={n_clips}:v=1:a=0[vcat]')
        v_out_lbl = '[vcat]'
        a_out_lbl = ''
        if any_audio or has_bgm:
            if tr_mode == 'micro_audio_xfade' and all(m['duration'] >= 0.15 for m in metas):
                axf_s = max(0.010, min(0.080, float(crossfade_ms or 25) / 1000.0))
                cur_a = '[a0]'
                for i in range(1, n_clips):
                    nxt_a = f'[amx{i}]'
                    filter_parts.append(f'{cur_a}[a{i}]acrossfade=d={axf_s:.3f}:c1=tri:c2=tri{nxt_a}')
                    cur_a = nxt_a
                a_out_lbl = cur_a
            else:
                a_inputs = ''.join(f'[a{i}]' for i in range(n_clips))
                filter_parts.append(f'{a_inputs}concat=n={n_clips}:v=0:a=1[acat]')
                a_out_lbl = '[acat]'

    if has_bgm and bgm_idx >= 0:
        bgm_db = max(-42.0, min(-3.0, float(bgm_volume_db or -24.0)))
        filter_parts.append(f'[{bgm_idx}:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,volume={bgm_db:.1f}dB[bgm]')
        if a_out_lbl:
            filter_parts.append(f'{a_out_lbl}[bgm]amix=inputs=2:duration=first:dropout_transition=2[amixout]')
            a_out_lbl = '[amixout]'
        else:
            a_out_lbl = '[bgm]'

    cmd.extend(['-filter_complex', ';'.join(filter_parts), '-map', v_out_lbl])
    if a_out_lbl:
        cmd.extend(['-map', a_out_lbl, '-c:a', 'aac', '-b:a', '192k'])
    else:
        cmd.append('-an')
    cmd.extend([
        '-c:v', 'libx264', '-preset', 'medium', '-crf', '18',
        '-pix_fmt', 'yuv420p', '-movflags', '+faststart',
        str(master_path),
    ])

    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        if res.returncode != 0 or not master_path.is_file():
            return {
                'status': 'error',
                'message': f'FFmpeg stitch failed (code {res.returncode}): {(res.stderr or "")[-400:]}',
                'clip_count': n_clips,
            }
    except Exception as exc:
        return {'status': 'error', 'message': f'FFmpeg stitch exception: {exc}', 'clip_count': n_clips}

    final_meta = _probe_video_meta(str(master_path), ff)
    manifest['master_video_path'] = str(master_path)
    manifest['master_video_filename'] = master_fname
    manifest['stitch_transition'] = tr_mode
    manifest['updated_at'] = datetime.now().isoformat(timespec='seconds')
    (proj_dir / 'manifest.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding='utf-8')

    return {
        'status': 'ok',
        'project_id': clean_pid,
        'master_video_path': str(master_path),
        'filename': master_fname,
        'subfolder': f'Cinematrix_Movies/{clean_pid}',
        'type': 'output',
        'clip_count': n_clips,
        'transition_mode': tr_mode,
        'total_duration_sec': round(float(final_meta.get('duration') or total_dur_est), 2),
        'width': int(final_meta.get('width') or ref_w),
        'height': int(final_meta.get('height') or ref_h),
    }


def register_multi_prompt_promptserver_routes() -> None:
    try:
        from aiohttp import web
        from server import PromptServer
        if getattr(PromptServer, 'instance', None) is None:
            return
        if getattr(PromptServer.instance, '_ez_multi_prompt_routes_bound', False):
            return
        setattr(PromptServer.instance, '_ez_multi_prompt_routes_bound', True)

        @PromptServer.instance.routes.get('/ez_cinematrix/multi_prompt/refpacks')
        async def _ez_mp_refpacks_route(request):
            try:
                return web.json_response({'status': 'ok', 'refpacks': discover_available_refpacks_for_sequencer()})
            except Exception as exc:
                return web.json_response({'status': 'error', 'message': str(exc)}, status=500)

        @PromptServer.instance.routes.post('/ez_cinematrix/multi_prompt/parse_text')
        async def _ez_mp_parse_text_route(request):
            try:
                body = await request.json()
                cards = split_text_to_scene_cards(
                    raw_text=str(body.get('text') or ''),
                    mode=str(body.get('mode') or 'video_movie'),
                    default_duration_sec=float(body.get('default_duration_sec') or 10.0),
                    default_refpack=str(body.get('default_refpack') or 'Follow [13]'),
                )
                return web.json_response({'status': 'ok', 'scenes': cards})
            except Exception as exc:
                return web.json_response({'status': 'error', 'message': str(exc)}, status=500)

        @PromptServer.instance.routes.post('/ez_cinematrix/multi_prompt/record_checkpoint')
        async def _ez_mp_record_checkpoint_route(request):
            try:
                body = await request.json()
                res = record_scene_checkpoint(
                    project_id=str(body.get('project_id') or ''),
                    scene_id=str(body.get('scene_id') or ''),
                    scene_index=int(body.get('scene_index') or 1),
                    prompt=str(body.get('prompt') or ''),
                    video_path=str(body.get('video_path') or ''),
                    image_path=str(body.get('image_path') or ''),
                    last_frame_path=str(body.get('last_frame_path') or ''),
                    refpack_file=str(body.get('refpack_file') or ''),
                    continuity_mode=str(body.get('continuity_mode') or ''),
                    duration_sec=float(body.get('duration_sec') or 0.0),
                    seed=int(body.get('seed') or 0),
                )
                return web.json_response(res)
            except Exception as exc:
                return web.json_response({'status': 'error', 'message': str(exc)}, status=500)

        @PromptServer.instance.routes.post('/ez_cinematrix/multi_prompt/stitch')
        async def _ez_mp_stitch_route(request):
            try:
                body = await request.json()
                res = stitch_project_scenes_to_master_mp4(
                    project_id=str(body.get('project_id') or ''),
                    scene_video_paths=body.get('scene_video_paths') if isinstance(body.get('scene_video_paths'), list) else None,
                    transition_mode=str(body.get('transition_mode') or 'micro_audio_xfade'),
                    crossfade_ms=int(body.get('crossfade_ms') or 25),
                    bgm_audio_path=str(body.get('bgm_audio_path') or ''),
                    bgm_volume_db=float(body.get('bgm_volume_db') if body.get('bgm_volume_db') is not None else -24.0),
                )
                status_code = 200 if res.get('status') == 'ok' else 400
                return web.json_response(res, status=status_code)
            except Exception as exc:
                return web.json_response({'status': 'error', 'message': str(exc)}, status=500)

        @PromptServer.instance.routes.get('/ez_cinematrix/multi_prompt/manifest')
        async def _ez_mp_manifest_route(request):
            try:
                pid = str(request.query.get('project_id') or '').strip()
                if not pid:
                    return web.json_response({'status': 'error', 'message': 'project_id required'}, status=400)
                proj_dir, manifest = load_or_init_project_manifest(pid)
                return web.json_response({'status': 'ok', 'manifest': manifest, 'project_dir': str(proj_dir)})
            except Exception as exc:
                return web.json_response({'status': 'error', 'message': str(exc)}, status=500)
    except Exception:
        return


_EZ_SHARED_COND_CACHE: Dict[str, Any] = {}
_EZ_SHARED_COND_CACHE_MAX = 64


def offload_conditioning_to_cpu(cond_obj: Any) -> Any:
    """Safely detaches and moves ComfyUI conditioning tensors (and pooled_output dicts) to CPU RAM."""
    if cond_obj is None:
        return None
    try:
        import torch as _t
    except Exception:
        _t = None

    def _mv(v):
        if _t is not None and isinstance(v, _t.Tensor):
            return v.detach().cpu()
        if isinstance(v, dict):
            return {k: _mv(val) for k, val in v.items()}
        if isinstance(v, list):
            return [_mv(x) for x in v]
        if isinstance(v, tuple):
            return tuple(_mv(x) for x in v)
        return v

    return _mv(cond_obj)


def clear_shared_conditioning_cache() -> int:
    count = len(_EZ_SHARED_COND_CACHE)
    _EZ_SHARED_COND_CACHE.clear()
    return count


def get_or_encode_cached_conditioning(
    clip_obj: Any,
    text: str,
    *,
    namespace: str = 'default',
    role: str = 'pos',
    validator=None,
    offload_cpu: bool = True,
) -> Tuple[Any, bool]:
    """
    Bounded CPU-backed conditioning cache shared by Image [04] and Video [05]/[06] multi-prompt batches.
    Deduplicates identical prompt/negative encodings (e.g. 20 cards sharing 1 negative prompt = 1 CLIP call).
    Returns (conditioning, cache_hit_bool).
    """
    import hashlib
    clean_txt = str(text or '')
    clip_uid = str(getattr(clip_obj, '_ez_clip_ns', None) or id(clip_obj))
    txt_hash = hashlib.sha256(clean_txt.encode('utf-8', errors='ignore')).hexdigest()[:24]
    c_key = f'{namespace}|{role}|{clip_uid}|{txt_hash}'
    cached = _EZ_SHARED_COND_CACHE.get(c_key)
    if cached is not None:
        if validator is None or bool(validator(cached)):
            # Refresh LRU insertion order
            _EZ_SHARED_COND_CACHE.pop(c_key, None)
            _EZ_SHARED_COND_CACHE[c_key] = cached
            return cached, True
        _EZ_SHARED_COND_CACHE.pop(c_key, None)
    toks = clip_obj.tokenize(clean_txt)
    encoded = clip_obj.encode_from_tokens_scheduled(toks)
    if offload_cpu:
        encoded = offload_conditioning_to_cpu(encoded)
    if validator is None or bool(validator(encoded)):
        while len(_EZ_SHARED_COND_CACHE) >= _EZ_SHARED_COND_CACHE_MAX:
            oldest_k = next(iter(_EZ_SHARED_COND_CACHE))
            _EZ_SHARED_COND_CACHE.pop(oldest_k, None)
        _EZ_SHARED_COND_CACHE[c_key] = encoded
    return encoded, False


register_multi_prompt_promptserver_routes()
