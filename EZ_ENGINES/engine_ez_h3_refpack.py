# -*- coding: utf-8 -*-
"""
EZ Cinematrix Suite — MiniMax-H3 Compatible RefPacks Engine (v1.0).

Implements BExplains/ComfyUI-RefPacks compatible multi-slot `.safetensors`
Reference Packs (`models/refpacks/*.safetensors` & `models/refpacks/references/*.references.safetensors`)
with automatic backwards-compatible read fallback for legacy `models/refmods/*.safetensors`:
  1. Multi-slot latent storage (character_1..3, outfit, location, item, style, voice_audio)
     encoded once into fp16 safetensors with `format: "bexplains.refpack"` metadata.
  2. Automatic sidecar `<stem>.png` contact-sheet thumbnail generation.
  3. Role filtering (`ALL`, `character`, `character+voice`, `character+outfit`, `outfit`,
     `location`, `item`, `style`, `audio`).
  4. Blur-based strength mixing (`w * lat + (1 - w) * gaussian_blur(lat)`), multi-copy
     injection (`copies` 1..4), A/B axis blending (`axis` in [-1.0, +1.0]), and step-curve
     conditioning scheduling (`constant`, `front_loaded_0_65`, `front_loaded_0_45`,
     `early_anchor_0_45`, `taper_out_0_85`, `mid_late_20_100`, `pulse_15_80`, `decay_3stage`).
  5. Dual ComfyUI MiniMax-H3 conditioning injection (`reference_latents` + `minimax_refs` +
     optional `reference_audio_latent`).
"""

import json
import math
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import torch
import torch.nn.functional as F

REFPACK_FORMAT_ID = 'bexplains.refpack'
REFPACK_FORMAT_VERSION = '1'

REFPACK_ROLES = (
    'character',
    'outfit',
    'location',
    'item',
    'style',
    'audio',
    'motion',
    'subject',
)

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

_STEP_CURVE_WINDOWS = {
    'constant': (0.0, 1.0),
    'front_loaded_0_65': (0.0, 0.65),
    'front_loaded_0_45': (0.0, 0.45),
    'early_anchor_0_45': (0.0, 0.45),
    'taper_out_0_85': (0.0, 0.85),
    'mid_late_20_100': (0.20, 1.0),
    'pulse_15_80': (0.15, 0.80),
    'decay_3stage': (0.0, 1.0),
}

_ROLE_BADGE_COLORS = {
    'character': (0, 229, 255),
    'subject': (0, 229, 255),
    'outfit': (244, 114, 182),
    'location': (52, 211, 153),
    'item': (250, 204, 21),
    'style': (192, 132, 252),
    'audio': (56, 189, 248),
    'motion': (251, 146, 60),
}


def _resolve_models_base_dir(models_root=None) -> Path:
    if models_root is not None:
        return Path(models_root)
    try:
        import folder_paths
        return Path(folder_paths.models_dir)
    except Exception:
        return Path(__file__).resolve().parent.parent / 'models'


def get_h3_refpacks_dir(models_root=None, create: bool = True) -> Path:
    base = _resolve_models_base_dir(models_root=models_root)
    ref_dir = base / 'refpacks'
    if create:
        try:
            ref_dir.mkdir(parents=True, exist_ok=True)
        except Exception:
            pass
    return ref_dir


def get_h3_legacy_refmods_dir(models_root=None, create: bool = False) -> Path:
    base = _resolve_models_base_dir(models_root=models_root)
    ref_dir = base / 'refmods'
    if create:
        try:
            ref_dir.mkdir(parents=True, exist_ok=True)
        except Exception:
            pass
    return ref_dir


def sanitize_refpack_stem(raw_name: str) -> str:
    stem = str(raw_name or '').strip()
    low = stem.lower()
    if low.endswith('.references.safetensors'):
        stem = stem[:-23]
    elif low.endswith('.safetensors'):
        stem = stem[:-12]
    stem = re.sub(r'[^a-zA-Z0-9_\-\.]+', '_', stem).strip('._-')
    return stem[:96]


def resolve_refpack_preview_path(pack_path: Path) -> Path:
    p = Path(pack_path)
    name = p.name
    low = name.lower()
    if low.endswith('.references.safetensors'):
        return p.with_name(name[:-12] + '.png')
    if low.endswith('.safetensors'):
        return p.with_suffix('.png')
    return p.with_name(name + '.png')


def list_h3_refpacks(
    include_none: bool = True,
    models_root=None,
    include_legacy_refmods: bool = True,
) -> List[str]:
    found: List[str] = []
    seen_low = set()

    rp_dir = get_h3_refpacks_dir(models_root=models_root, create=True)
    if rp_dir.is_dir():
        try:
            for fp in sorted(rp_dir.rglob('*.safetensors')):
                if fp.is_file():
                    rel = str(fp.relative_to(rp_dir)).replace('\\', '/')
                    if rel.lower() not in seen_low:
                        seen_low.add(rel.lower())
                        found.append(rel)
        except Exception:
            pass

    if include_legacy_refmods:
        rm_dir = get_h3_legacy_refmods_dir(models_root=models_root, create=False)
        if rm_dir.is_dir():
            try:
                for fp in sorted(rm_dir.rglob('*.safetensors')):
                    if fp.is_file():
                        rel = 'refmods/' + str(fp.relative_to(rm_dir)).replace('\\', '/')
                        if rel.lower() not in seen_low:
                            seen_low.add(rel.lower())
                            found.append(rel)
            except Exception:
                pass

    if include_none:
        return ['None'] + found
    return found


def resolve_refpack_file_path(file_choice: str, models_root=None) -> Optional[Path]:
    choice = str(file_choice or '').strip()
    if not choice or choice.lower() == 'none':
        return None
    if os.path.isabs(choice):
        p = Path(choice)
        if p.is_file():
            return p
        if not str(p).lower().endswith('.safetensors'):
            p2 = Path(str(p) + '.safetensors')
            if p2.is_file():
                return p2
        return None

    norm_choice = choice.replace('\\', '/').lstrip('/')
    rp_dir = get_h3_refpacks_dir(models_root=models_root, create=False)
    rm_dir = get_h3_legacy_refmods_dir(models_root=models_root, create=False)

    candidates: List[Path] = []
    if norm_choice.lower().startswith('refmods/'):
        sub = norm_choice[8:]
        candidates.append(rm_dir / sub)
        if not sub.lower().endswith('.safetensors'):
            candidates.append(rm_dir / (sub + '.safetensors'))
    else:
        candidates.append(rp_dir / norm_choice)
        if not norm_choice.lower().endswith('.safetensors'):
            candidates.append(rp_dir / (norm_choice + '.safetensors'))
            candidates.append(rp_dir / (norm_choice + '.references.safetensors'))
        candidates.append(rp_dir / 'references' / norm_choice)
        if not norm_choice.lower().endswith('.safetensors'):
            candidates.append(rp_dir / 'references' / (norm_choice + '.references.safetensors'))
        # Legacy fallback in models/refmods/
        candidates.append(rm_dir / norm_choice)
        if not norm_choice.lower().endswith('.safetensors'):
            candidates.append(rm_dir / (norm_choice + '.safetensors'))

    for cand in candidates:
        try:
            if cand.is_file():
                return cand
        except OSError:
            continue
    return None


def _gaussian_blur_latent(lat_t: torch.Tensor, sigma: float = 2.0, kernel_size: int = 7) -> torch.Tensor:
    if not isinstance(lat_t, torch.Tensor) or lat_t.ndim not in (4, 5):
        return lat_t
    orig_dtype = lat_t.dtype
    orig_ndim = lat_t.ndim
    if orig_ndim == 5:
        b, c, t, h, w = lat_t.shape
        x = lat_t.permute(0, 2, 1, 3, 4).reshape(b * t, c, h, w).float()
    else:
        b, c, h, w = lat_t.shape
        t = 1
        x = lat_t.float()

    ks = max(3, int(kernel_size) | 1)
    max_k = max(3, min(ks, (min(h, w) * 2 - 1) | 1))
    if max_k < 3 or min(h, w) < 2:
        return lat_t
    half = max_k // 2
    coords = torch.arange(-half, half + 1, device=x.device, dtype=torch.float32)
    eff_sigma = max(0.35, float(sigma))
    k1d = torch.exp(-0.5 * (coords / eff_sigma) ** 2)
    k1d = k1d / k1d.sum().clamp_min(1e-8)

    ch = x.shape[1]
    kw = k1d.view(1, 1, 1, max_k).expand(ch, 1, 1, max_k)
    kh = k1d.view(1, 1, max_k, 1).expand(ch, 1, max_k, 1)

    pad_w = max_k // 2
    pad_h = max_k // 2
    x_pad_w = F.pad(x, (pad_w, pad_w, 0, 0), mode='reflect' if w > pad_w else 'replicate')
    x_bw = F.conv2d(x_pad_w, kw, groups=ch)
    x_pad_h = F.pad(x_bw, (0, 0, pad_h, pad_h), mode='reflect' if h > pad_h else 'replicate')
    out_4d = F.conv2d(x_pad_h, kh, groups=ch)

    if orig_ndim == 5:
        out = out_4d.reshape(b, t, c, h, w).permute(0, 2, 1, 3, 4).to(dtype=orig_dtype)
    else:
        out = out_4d.to(dtype=orig_dtype)
    return out


def apply_blur_strength_to_ref_latent(latent_t: torch.Tensor, strength: float = 1.0) -> torch.Tensor:
    if not isinstance(latent_t, torch.Tensor) or latent_t.numel() == 0:
        return latent_t
    if latent_t.ndim not in (4, 5):
        return latent_t
    s = max(0.0, min(1.5, float(strength)))
    if math.isclose(s, 1.0, abs_tol=1e-4):
        return latent_t
    blurred = _gaussian_blur_latent(latent_t, sigma=2.2, kernel_size=7)
    if s < 1.0:
        mixed = (s * latent_t.float()) + ((1.0 - s) * blurred.float())
        return mixed.to(dtype=latent_t.dtype)
    boost = min(0.5, s - 1.0)
    sharpened = latent_t.float() + boost * (latent_t.float() - blurred.float())
    return sharpened.to(dtype=latent_t.dtype)


def blend_refpack_latents_axis(lat_a: torch.Tensor, lat_b: torch.Tensor, axis_value: float = 0.0) -> torch.Tensor:
    if not isinstance(lat_a, torch.Tensor):
        return lat_b
    if not isinstance(lat_b, torch.Tensor):
        return lat_a
    a = lat_a.detach().float()
    b = lat_b.detach().float().to(device=a.device)
    if a.ndim == 4 and b.ndim == 5 and b.shape[2] == 1:
        b = b[:, :, 0, :, :]
    elif a.ndim == 5 and b.ndim == 4:
        b = b.unsqueeze(2)
    if a.ndim in (4, 5) and b.ndim == a.ndim and a.shape[-2:] != b.shape[-2:]:
        if b.ndim == 5:
            bb, bc, bt, bh, bw = b.shape
            b_4d = b.permute(0, 2, 1, 3, 4).reshape(bb * bt, bc, bh, bw)
            b_4d = F.interpolate(b_4d, size=a.shape[-2:], mode='bilinear', align_corners=False)
            b = b_4d.reshape(bb, bt, bc, a.shape[-2], a.shape[-1]).permute(0, 2, 1, 3, 4)
        else:
            b = F.interpolate(b, size=a.shape[-2:], mode='bilinear', align_corners=False)
    if a.shape != b.shape:
        return lat_a
    t_mix = max(0.0, min(1.0, (float(axis_value) + 1.0) * 0.5))
    blended = ((1.0 - t_mix) * a) + (t_mix * b)
    return blended.to(dtype=lat_a.dtype)


def _normalize_ref_latent_dims(lat_t: torch.Tensor, is_video: bool) -> torch.Tensor:
    if not isinstance(lat_t, torch.Tensor):
        return lat_t
    out = lat_t.detach().cpu()
    if is_video and out.ndim == 4:
        out = out.unsqueeze(2)
    elif (not is_video) and out.ndim == 5 and int(out.shape[2]) == 1:
        out = out[:, :, 0, :, :]
    return out


def _normalize_role_name(raw_role: str, tensor_key: str = '') -> str:
    r = str(raw_role or '').strip().lower()
    if r in REFPACK_ROLES:
        return r
    if 'char' in r or 'person' in r or 'face' in r or 'subj' in r:
        return 'character'
    if 'outfit' in r or 'cloth' in r or 'garment' in r or 'wear' in r:
        return 'outfit'
    if 'loc' in r or 'bg' in r or 'back' in r or 'scene' in r or 'env' in r:
        return 'location'
    if 'item' in r or 'prop' in r or 'obj' in r:
        return 'item'
    if 'style' in r or 'look' in r or 'aesth' in r:
        return 'style'
    if 'aud' in r or 'voice' in r or 'speech' in r or 'sound' in r:
        return 'audio'
    if 'mot' in r or 'vid' in r or 'pose' in r:
        return 'motion'
    kl = str(tensor_key or '').strip().lower()
    for candidate in ('audio', 'voice', 'outfit', 'location', 'item', 'style', 'motion', 'character'):
        if candidate in kl:
            return 'audio' if candidate == 'voice' else candidate
    return 'character'


def _role_matches_filter(role: str, role_filter: str) -> bool:
    rf = str(role_filter or 'ALL').strip().lower()
    r = _normalize_role_name(role)
    if not rf or rf == 'all':
        return True
    if rf == 'character+voice':
        return r in ('character', 'subject', 'audio')
    if rf == 'character+outfit':
        return r in ('character', 'subject', 'outfit')
    if rf == 'character':
        return r in ('character', 'subject')
    return r == rf


def _encode_visual_tensor(vae, img_bhwc: torch.Tensor) -> torch.Tensor:
    px = img_bhwc[:1].detach().float()
    if px.ndim == 3:
        px = px.unsqueeze(0)
    if px.shape[-1] > 3:
        px = px[..., :3]
    try:
        lat = vae.encode(px)
    except Exception:
        lat = vae.encode_tiled(px, tile_x=512, tile_y=512)
    return lat.detach().cpu().to(dtype=torch.float16).contiguous()


def _encode_audio_input(audio_vae, voice_audio: Any) -> Optional[torch.Tensor]:
    if audio_vae is None or voice_audio is None:
        return None
    if isinstance(voice_audio, torch.Tensor):
        if voice_audio.numel() == 0:
            return None
        wav = voice_audio.detach().float()
    elif isinstance(voice_audio, dict):
        wf = voice_audio.get('waveform')
        if not isinstance(wf, torch.Tensor) or wf.numel() == 0:
            return None
        wav = wf.detach().float()
    else:
        return None

    for call_arg in (voice_audio if isinstance(voice_audio, dict) else wav, wav):
        try:
            if hasattr(audio_vae, 'encode'):
                lat = audio_vae.encode(call_arg)
                if isinstance(lat, dict) and 'samples' in lat:
                    lat = lat['samples']
                if isinstance(lat, torch.Tensor) and lat.numel() > 0:
                    return lat.detach().cpu().to(dtype=torch.float16).contiguous()
        except Exception:
            continue
    return None


def render_refpack_preview_grid(
    preview_slots: List[Tuple[str, Optional[torch.Tensor]]],
    pack_name: str = 'RefPack',
    has_audio: bool = False,
    tile_size: int = 256,
) -> torch.Tensor:
    """
    Renders a clean contact-sheet preview `[1, H, W, 3]` fp32 tensor for all slots
    in a RefPack (with role header badges) and returns it ready for both ComfyUI
    preview output and saving to `<stem>.png`.
    """
    from PIL import Image, ImageDraw

    visual_items: List[Tuple[str, np.ndarray]] = []
    for label, img_t in (preview_slots or []):
        if isinstance(img_t, torch.Tensor) and img_t.numel() > 0:
            t0 = img_t[0] if img_t.ndim == 4 else img_t
            arr = np.clip(t0[..., :3].detach().cpu().float().numpy() * 255.0, 0, 255).astype(np.uint8)
            visual_items.append((str(label or 'slot'), arr))

    if has_audio:
        audio_tile = np.zeros((tile_size, tile_size, 3), dtype=np.uint8)
        audio_tile[:, :] = (10, 18, 30)
        pil_a = Image.fromarray(audio_tile)
        da = ImageDraw.Draw(pil_a)
        mid_y = tile_size // 2
        for x in range(16, tile_size - 16, 6):
            amp = int(abs(math.sin(x * 0.085)) * (tile_size * 0.28)) + 8
            da.line([(x, mid_y - amp), (x, mid_y + amp)], fill=(56, 189, 248), width=3)
        da.text((14, tile_size - 28), 'VOICE / AUDIO LATENT', fill=(125, 211, 252))
        visual_items.append(('audio', np.asarray(pil_a, dtype=np.uint8)))

    if not visual_items:
        blank = np.zeros((tile_size, tile_size, 3), dtype=np.uint8)
        blank[:, :] = (14, 16, 24)
        pil_b = Image.fromarray(blank)
        db = ImageDraw.Draw(pil_b)
        db.text((16, tile_size // 2 - 8), f'REFPACK: {pack_name[:22]}', fill=(0, 229, 255))
        visual_items.append(('empty', np.asarray(pil_b, dtype=np.uint8)))

    n = len(visual_items)
    cols = 1 if n == 1 else (2 if n <= 4 else 3)
    rows = int(math.ceil(n / float(cols)))
    hdr_h = 30
    canvas_w = cols * tile_size
    canvas_h = hdr_h + rows * tile_size
    canvas = Image.new('RGB', (canvas_w, canvas_h), (12, 13, 18))
    draw = ImageDraw.Draw(canvas)
    draw.rectangle([(0, 0), (canvas_w, hdr_h)], fill=(15, 23, 42))
    draw.text((10, 8), f'EZ REFPACK // {pack_name[:34]} ({n} slots)', fill=(0, 240, 255))

    for idx, (slot_lbl, arr) in enumerate(visual_items):
        r = idx // cols
        c = idx % cols
        x0 = c * tile_size
        y0 = hdr_h + r * tile_size
        pil_tile = Image.fromarray(arr).convert('RGB')
        pil_tile.thumbnail((tile_size, tile_size))
        box = Image.new('RGB', (tile_size, tile_size), (16, 18, 26))
        ox = (tile_size - pil_tile.width) // 2
        oy = (tile_size - pil_tile.height) // 2
        box.paste(pil_tile, (ox, oy))
        canvas.paste(box, (x0, y0))

        role_key = _normalize_role_name(slot_lbl.split('_')[0], slot_lbl)
        badge_rgb = _ROLE_BADGE_COLORS.get(role_key, (0, 229, 255))
        draw.rectangle([(x0, y0), (x0 + tile_size, y0 + 22)], fill=(9, 11, 17))
        draw.rectangle([(x0, y0), (x0 + 4, y0 + 22)], fill=badge_rgb)
        draw.text((x0 + 10, y0 + 5), slot_lbl.upper()[:24], fill=badge_rgb)
        draw.rectangle([(x0, y0), (x0 + tile_size - 1, y0 + tile_size - 1)], outline=(30, 41, 59), width=1)

    np_out = np.asarray(canvas, dtype=np.float32) / 255.0
    return torch.from_numpy(np_out).unsqueeze(0).contiguous()


def save_refpack_preview_png(preview_bhwc: torch.Tensor, pack_path: Path) -> str:
    from PIL import Image

    png_path = resolve_refpack_preview_path(pack_path)
    arr = np.clip(preview_bhwc[0, ..., :3].detach().cpu().float().numpy() * 255.0, 0, 255).astype(np.uint8)
    png_path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(arr).save(str(png_path))
    return str(png_path)


def build_and_save_h3_refpack(
    vae,
    pack_name: str,
    slots: List[Dict[str, Any]],
    prompt_hint: str = '',
    default_strength: float = 1.0,
    default_copies: int = 1,
    step_curve: str = 'constant',
    overwrite: bool = True,
    audio_vae=None,
    voice_audio=None,
    arch: str = 'minimax_h3',
    models_root=None,
    bexplains_suffix: bool = False,
) -> Dict[str, Any]:
    """
    Encodes one or more visual slots (and optional voice_audio) into a single
    BExplains-compatible `.safetensors` RefPack under `models/refpacks/` plus a
    matching `<stem>.png` contact-sheet preview.

    `slots` items: `{'role': 'character'|'outfit'|'location'|'item'|'style', 'label': str, 'image': Tensor[B,H,W,C]}`
    """
    stem = sanitize_refpack_stem(pack_name)
    if not stem:
        return {'saved': False, 'path': '', 'preview_path': '', 'error': 'missing_pack_name'}
    if vae is None:
        return {'saved': False, 'path': '', 'preview_path': '', 'error': 'missing_vae'}

    rp_dir = get_h3_refpacks_dir(models_root=models_root, create=True)
    ext = '.references.safetensors' if bexplains_suffix else '.safetensors'
    out_path = rp_dir / f'{stem}{ext}'
    if out_path.exists() and not overwrite:
        return {
            'saved': False,
            'path': str(out_path),
            'preview_path': str(resolve_refpack_preview_path(out_path)),
            'error': 'file_exists_overwrite_disabled',
        }

    tensors: Dict[str, torch.Tensor] = {}
    entries: List[Dict[str, Any]] = []
    preview_slots: List[Tuple[str, Optional[torch.Tensor]]] = []
    roles_seen: List[str] = []
    subject_counter = 0

    for idx, slot in enumerate(slots or []):
        img_t = slot.get('image') if isinstance(slot, dict) else None
        if not isinstance(img_t, torch.Tensor) or img_t.numel() == 0:
            continue
        role = _normalize_role_name(slot.get('role', 'character'), slot.get('label', ''))
        label = str(slot.get('label') or f'{role}_{idx + 1}').strip()
        lat_fp16 = _encode_visual_tensor(vae, img_t)
        key = f'ref_{len(entries):02d}_{role}'
        tensors[key] = lat_fp16
        if role in ('character', 'subject'):
            subject_counter += 1
            sid = subject_counter
        else:
            sid = 0
        lat_h = int(lat_fp16.shape[-2]) if lat_fp16.ndim >= 2 else 0
        lat_w = int(lat_fp16.shape[-1]) if lat_fp16.ndim >= 1 else 0
        entries.append({
            'key': key,
            'role': role,
            'kind': 'image',
            'slot_label': label,
            'latent_shape': [int(d) for d in lat_fp16.shape],
            'latent_h': lat_h,
            'latent_w': lat_w,
            'subject_id': sid,
        })
        if role not in roles_seen:
            roles_seen.append(role)
        preview_slots.append((label, img_t[:1]))

    audio_lat = _encode_audio_input(audio_vae, voice_audio)
    has_audio = isinstance(audio_lat, torch.Tensor) and audio_lat.numel() > 0
    if has_audio:
        a_key = 'ref_audio_00'
        tensors[a_key] = audio_lat
        entries.append({
            'key': a_key,
            'role': 'audio',
            'kind': 'audio',
            'slot_label': 'voice_audio',
            'latent_shape': [int(d) for d in audio_lat.shape],
            'latent_h': int(audio_lat.shape[-2]) if audio_lat.ndim >= 2 else 0,
            'latent_w': int(audio_lat.shape[-1]) if audio_lat.ndim >= 1 else 0,
            'subject_id': 1,
        })
        if 'audio' not in roles_seen:
            roles_seen.append('audio')

    if not tensors:
        return {'saved': False, 'path': '', 'preview_path': '', 'error': 'no_valid_slots'}

    eff_strength = max(0.0, min(1.5, float(default_strength if default_strength is not None else 1.0)))
    eff_copies = max(1, min(4, int(default_copies or 1)))
    eff_curve = str(step_curve or 'constant').strip()
    if eff_curve not in _STEP_CURVE_WINDOWS:
        eff_curve = 'constant'

    meta = {
        'format': REFPACK_FORMAT_ID,
        'format_version': REFPACK_FORMAT_VERSION,
        'ez_refpack_format': 'ez_h3_refpack_v1',
        'arch': str(arch or 'minimax_h3'),
        'pack_name': stem,
        'prompt_hint': str(prompt_hint or '').strip(),
        'default_strength': f'{eff_strength:.3f}',
        'default_copies': str(eff_copies),
        'step_curve': eff_curve,
        'roles': json.dumps(roles_seen),
        'entry_order': json.dumps([e['key'] for e in entries]),
        'entries': json.dumps(entries),
        'slot_count': str(len(entries)),
        'has_audio': 'true' if has_audio else 'false',
        'created_at': datetime.now(timezone.utc).isoformat(),
        'source': 'EZ_Cinematrix_RefPack_Builder',
    }

    from safetensors.torch import save_file
    out_path.parent.mkdir(parents=True, exist_ok=True)
    save_file(tensors, str(out_path), metadata=meta)

    preview_tensor = render_refpack_preview_grid(preview_slots, pack_name=stem, has_audio=has_audio)
    preview_path = save_refpack_preview_png(preview_tensor, out_path)
    print(
        f'[EZ-H3-REFPACK] 💾 Saved RefPack "{out_path.name}" '
        f'(slots={len(entries)}, roles={roles_seen}, audio={has_audio}, preview="{Path(preview_path).name}")'
    )
    return {
        'saved': True,
        'path': str(out_path),
        'filename': out_path.name,
        'preview_path': preview_path,
        'preview_image': preview_tensor,
        'entries': entries,
        'roles': roles_seen,
        'has_audio': has_audio,
        'meta': meta,
        'latents': [tensors[e['key']] for e in entries if e['kind'] != 'audio'],
        'audio_latent': audio_lat,
    }


def _parse_refpack_entries_from_metadata(meta: Dict[str, str], keys: List[str]) -> List[Dict[str, Any]]:
    raw_entries = meta.get('entries') or meta.get('refs') or meta.get('manifest')
    parsed: List[Dict[str, Any]] = []
    if raw_entries:
        try:
            obj = json.loads(raw_entries)
            if isinstance(obj, dict) and isinstance(obj.get('entries'), list):
                obj = obj['entries']
            if isinstance(obj, list):
                for idx, item in enumerate(obj):
                    if not isinstance(item, dict):
                        continue
                    k = str(item.get('key') or item.get('tensor_key') or item.get('name') or '').strip()
                    if not k or k not in keys:
                        continue
                    kind = str(item.get('kind') or ('audio' if 'audio' in k.lower() else 'image')).strip().lower()
                    role = _normalize_role_name(item.get('role', 'audio' if kind == 'audio' else 'character'), k)
                    parsed.append({
                        'key': k,
                        'role': role,
                        'kind': kind,
                        'slot_label': str(item.get('slot_label') or item.get('label') or f'{role}_{idx + 1}'),
                        'latent_h': int(item.get('latent_h') or 0),
                        'latent_w': int(item.get('latent_w') or 0),
                        'subject_id': int(item.get('subject_id') or (1 if role in ('character', 'subject') else 0)),
                    })
        except Exception:
            parsed = []

    if parsed:
        seen_k = {e['key'] for e in parsed}
        for k in keys:
            if k not in seen_k:
                kind = 'audio' if ('audio' in k.lower() or 'voice' in k.lower()) else 'image'
                role = _normalize_role_name('audio' if kind == 'audio' else '', k)
                parsed.append({
                    'key': k,
                    'role': role,
                    'kind': kind,
                    'slot_label': k,
                    'latent_h': 0,
                    'latent_w': 0,
                    'subject_id': 1 if role in ('character', 'subject') else 0,
                })
        return parsed

    order_keys = list(keys)
    raw_order = meta.get('entry_order')
    if raw_order:
        try:
            ord_list = json.loads(raw_order)
            if isinstance(ord_list, list):
                ordered = [k for k in ord_list if k in keys]
                ordered += [k for k in keys if k not in ordered]
                order_keys = ordered
        except Exception:
            pass

    subj_idx = 0
    for k in order_keys:
        kl = k.lower()
        kind = 'audio' if ('audio' in kl or 'voice' in kl) else ('video' if 'video' in kl else 'image')
        role = _normalize_role_name('audio' if kind == 'audio' else '', k)
        if role in ('character', 'subject'):
            subj_idx += 1
            sid = subj_idx
        else:
            sid = 0
        parsed.append({
            'key': k,
            'role': role,
            'kind': kind,
            'slot_label': k,
            'latent_h': 0,
            'latent_w': 0,
            'subject_id': sid,
        })
    return parsed


def load_h3_refpack(
    file_choice: str,
    role_filter: str = 'ALL',
    strength: float = 1.0,
    copies: int = 1,
    models_root=None,
) -> Dict[str, Any]:
    """
    Loads a BExplains-compatible `.safetensors` RefPack (or legacy RefMod) from
    `models/refpacks/` (fallback `models/refmods/`), filters entries by role,
    applies blur strength and copy replication, and returns visual latents,
    structured `minimax_refs` blocks, optional `audio_latent`, and metadata.
    """
    cand_p = resolve_refpack_file_path(file_choice, models_root=models_root)
    if cand_p is None:
        return {
            'loaded': False,
            'latents': [],
            'raw_latents': [],
            'minimax_refs': [],
            'audio_latent': None,
            'entries': [],
            'roles': [],
            'prompt_hint': '',
            'meta': {},
            'path': '',
            'preview_path': '',
            'is_legacy_refmod': False,
        }

    from safetensors import safe_open
    meta: Dict[str, str] = {}
    all_entries: List[Dict[str, Any]] = []
    loaded_tensors: Dict[str, torch.Tensor] = {}

    with safe_open(str(cand_p), framework='pt', device='cpu') as fh:
        meta = dict(fh.metadata() or {})
        keys = list(fh.keys())
        all_entries = _parse_refpack_entries_from_metadata(meta, keys)
        for ent in all_entries:
            t = fh.get_tensor(ent['key'])
            if isinstance(t, torch.Tensor) and t.numel() > 0:
                loaded_tensors[ent['key']] = t
                if ent['latent_h'] <= 0 and t.ndim >= 2:
                    ent['latent_h'] = int(t.shape[-2])
                if ent['latent_w'] <= 0 and t.ndim >= 1:
                    ent['latent_w'] = int(t.shape[-1])
                ent['latent_shape'] = [int(d) for d in t.shape]

    if not loaded_tensors:
        return {
            'loaded': False,
            'latents': [],
            'raw_latents': [],
            'minimax_refs': [],
            'audio_latent': None,
            'entries': [],
            'roles': [],
            'prompt_hint': '',
            'meta': meta,
            'path': str(cand_p),
            'preview_path': '',
            'is_legacy_refmod': False,
        }

    eff_strength = max(0.0, min(1.5, float(strength if strength is not None else 1.0)))
    eff_copies = max(1, min(4, int(copies or 1)))
    is_legacy = bool(meta.get('ez_refmod_format')) and not bool(meta.get('format') == REFPACK_FORMAT_ID)

    raw_visual: List[torch.Tensor] = []
    styled_visual: List[torch.Tensor] = []
    minimax_refs: List[Dict[str, Any]] = []
    filtered_entries: List[Dict[str, Any]] = []
    audio_lat: Optional[torch.Tensor] = None
    roles_present: List[str] = []

    for ent in all_entries:
        k = ent['key']
        if k not in loaded_tensors:
            continue
        role = ent['role']
        if role not in roles_present:
            roles_present.append(role)
        if not _role_matches_filter(role, role_filter):
            continue
        t = loaded_tensors[k]
        filtered_entries.append(ent)
        if ent['kind'] == 'audio' or role == 'audio':
            if audio_lat is None:
                audio_lat = t
            minimax_refs.append({
                'kind': 'audio',
                'role': 'audio',
                'slot_label': ent['slot_label'],
                'latent': t,
                'latent_h': int(ent.get('latent_h') or 0),
                'latent_w': int(ent.get('latent_w') or 0),
                'subject_id': int(ent.get('subject_id') or 1),
            })
            continue
        raw_visual.append(t)
        styled = apply_blur_strength_to_ref_latent(t, strength=eff_strength)
        for _ in range(eff_copies):
            styled_visual.append(styled.clone())
            minimax_refs.append({
                'kind': ent['kind'],
                'role': role,
                'slot_label': ent['slot_label'],
                'latent': styled.clone(),
                'latent_h': int(ent.get('latent_h') or (styled.shape[-2] if styled.ndim >= 2 else 0)),
                'latent_w': int(ent.get('latent_w') or (styled.shape[-1] if styled.ndim >= 1 else 0)),
                'subject_id': int(ent.get('subject_id') or 0),
            })

    prev_p = resolve_refpack_preview_path(cand_p)
    return {
        'loaded': True,
        'latents': styled_visual,
        'raw_latents': raw_visual,
        'raw_latent': raw_visual[0] if raw_visual else None,
        'styled_latent': styled_visual[0] if styled_visual else None,
        'minimax_refs': minimax_refs,
        'audio_latent': audio_lat,
        'entries': filtered_entries,
        'all_entries': all_entries,
        'roles': roles_present,
        'prompt_hint': str(meta.get('prompt_hint', '') or '').strip(),
        'meta': meta,
        'path': str(cand_p),
        'preview_path': str(prev_p) if prev_p.is_file() else '',
        'is_legacy_refmod': is_legacy,
    }


def resolve_h3_refpack_bundle(
    spec: dict,
    vae=None,
    source_images=None,
    audio_vae=None,
    voice_audio=None,
    models_root=None,
    arch: str = 'minimax_h3',
) -> Dict[str, Any]:
    """
    Unified orchestrator consumed by EZ [06] and EZ [07]:
      1. Optional quick-save from `save_name` (backwards-compatible with legacy RefMod flow).
      2. Loads RefPack A (and optional RefPack B) with `role_filter`.
      3. When both A and B are loaded, blends paired visual latents along `axis` (-1..+1)
         BEFORE applying blur `strength` and `copies` replication.
      4. Preserves multi-slot `minimax_refs` metadata + optional `audio_latent`.
      5. Merges `prompt_hint` (explicit override > Pack A/B metadata hints).
    """
    cfg = dict(spec) if isinstance(spec, dict) else {}
    file_a = str(cfg.get('file', 'None') or 'None').strip()
    file_b = str(cfg.get('file_b', 'None') or 'None').strip()
    role_filter = str(cfg.get('role_filter', 'ALL') or 'ALL').strip()
    strength = max(0.0, min(1.5, float(cfg.get('strength', 1.0) if cfg.get('strength') is not None else 1.0)))
    copies = max(1, min(4, int(cfg.get('copies', 1) or 1)))
    axis_val = max(-1.0, min(1.0, float(cfg.get('axis', 0.0) if cfg.get('axis') is not None else 0.0)))
    step_curve = str(cfg.get('step_curve', 'constant') or 'constant').strip()
    if step_curve not in _STEP_CURVE_WINDOWS:
        step_curve = 'constant'
    save_name = str(cfg.get('save_name', '') or '').strip()
    user_hint = str(cfg.get('prompt_hint', '') or '').strip()

    saved_path = ''
    saved_preview = ''
    saved_res = None
    if save_name and vae is not None and isinstance(source_images, torch.Tensor) and source_images.numel() > 0:
        saved_res = build_and_save_h3_refpack(
            vae=vae,
            pack_name=save_name,
            slots=[{'role': 'character', 'label': 'character_1', 'image': source_images[:1]}],
            prompt_hint=user_hint,
            default_strength=strength,
            default_copies=copies,
            step_curve=step_curve,
            overwrite=True,
            audio_vae=audio_vae,
            voice_audio=voice_audio,
            arch=arch,
            models_root=models_root,
        )
        if saved_res.get('saved'):
            saved_path = str(saved_res.get('path') or '')
            saved_preview = str(saved_res.get('preview_path') or '')

    loaded_a = (
        load_h3_refpack(file_a, role_filter=role_filter, strength=1.0, copies=1, models_root=models_root)
        if file_a.lower() != 'none'
        else {'loaded': False}
    )
    loaded_b = (
        load_h3_refpack(file_b, role_filter=role_filter, strength=1.0, copies=1, models_root=models_root)
        if file_b.lower() != 'none'
        else {'loaded': False}
    )

    base_visual_items: List[Tuple[torch.Tensor, Dict[str, Any]]] = []
    audio_latent = None
    hints: List[str] = []

    if loaded_a.get('loaded') and loaded_b.get('loaded'):
        vis_a = [m for m in loaded_a.get('minimax_refs', []) if m.get('kind') != 'audio']
        vis_b = [m for m in loaded_b.get('minimax_refs', []) if m.get('kind') != 'audio']
        pair_count = max(len(vis_a), len(vis_b))
        for i in range(pair_count):
            ma = vis_a[i] if i < len(vis_a) else (vis_a[-1] if vis_a else None)
            mb = vis_b[i] if i < len(vis_b) else (vis_b[-1] if vis_b else None)
            if ma is not None and mb is not None:
                blended = blend_refpack_latents_axis(ma['latent'], mb['latent'], axis_value=axis_val)
                base_visual_items.append((blended, dict(ma)))
            elif ma is not None:
                base_visual_items.append((ma['latent'], dict(ma)))
            elif mb is not None:
                base_visual_items.append((mb['latent'], dict(mb)))
        audio_latent = loaded_a.get('audio_latent') if axis_val <= 0.0 else (loaded_b.get('audio_latent') or loaded_a.get('audio_latent'))
        if loaded_a.get('prompt_hint'):
            hints.append(loaded_a['prompt_hint'])
        if loaded_b.get('prompt_hint') and loaded_b['prompt_hint'] not in hints:
            hints.append(loaded_b['prompt_hint'])
    elif loaded_a.get('loaded'):
        for m in loaded_a.get('minimax_refs', []):
            if m.get('kind') != 'audio':
                base_visual_items.append((m['latent'], dict(m)))
        audio_latent = loaded_a.get('audio_latent')
        if loaded_a.get('prompt_hint'):
            hints.append(loaded_a['prompt_hint'])
    elif loaded_b.get('loaded'):
        for m in loaded_b.get('minimax_refs', []):
            if m.get('kind') != 'audio':
                base_visual_items.append((m['latent'], dict(m)))
        audio_latent = loaded_b.get('audio_latent')
        if loaded_b.get('prompt_hint'):
            hints.append(loaded_b['prompt_hint'])
    elif saved_res and saved_res.get('saved'):
        for lat_s in (saved_res.get('latents') or []):
            base_visual_items.append((lat_s, {'kind': 'image', 'role': 'character', 'slot_label': 'character_1', 'subject_id': 1}))
        audio_latent = saved_res.get('audio_latent')

    final_lats: List[torch.Tensor] = []
    final_minimax_refs: List[Dict[str, Any]] = []
    if strength > 1e-4:
        for raw_t, ref_meta in base_visual_items:
            if not isinstance(raw_t, torch.Tensor) or raw_t.numel() == 0:
                continue
            styled = apply_blur_strength_to_ref_latent(raw_t, strength=strength)
            for _ in range(copies):
                c_lat = styled.clone()
                final_lats.append(c_lat)
                final_minimax_refs.append({
                    'kind': str(ref_meta.get('kind', 'image')),
                    'role': str(ref_meta.get('role', 'character')),
                    'slot_label': str(ref_meta.get('slot_label', 'character_1')),
                    'latent': c_lat,
                    'latent_h': int(c_lat.shape[-2]) if c_lat.ndim >= 2 else 0,
                    'latent_w': int(c_lat.shape[-1]) if c_lat.ndim >= 1 else 0,
                    'subject_id': int(ref_meta.get('subject_id') or 0),
                })

    if isinstance(audio_latent, torch.Tensor) and audio_latent.numel() > 0:
        final_minimax_refs.append({
            'kind': 'audio',
            'role': 'audio',
            'slot_label': 'voice_audio',
            'latent': audio_latent,
            'latent_h': int(audio_latent.shape[-2]) if audio_latent.ndim >= 2 else 0,
            'latent_w': int(audio_latent.shape[-1]) if audio_latent.ndim >= 1 else 0,
            'subject_id': 1,
        })

    combined_hint = user_hint if user_hint else ', '.join(hints)
    return {
        'active': bool(len(final_lats) > 0 or audio_latent is not None),
        'latents': final_lats,
        'minimax_refs': final_minimax_refs,
        'audio_latent': audio_latent,
        'prompt_hint': combined_hint,
        'role_filter': role_filter,
        'step_curve': step_curve,
        'strength': strength,
        'copies': copies,
        'axis': axis_val,
        'saved_path': saved_path,
        'saved_preview': saved_preview,
        'file_a': file_a,
        'file_b': file_b,
        'format': REFPACK_FORMAT_ID,
    }


def _build_norm_minimax_refs(
    ref_latents: List[torch.Tensor],
    minimax_refs: Optional[List[Dict[str, Any]]],
    audio_latent: Optional[torch.Tensor],
    is_video: bool,
) -> Tuple[List[torch.Tensor], List[Dict[str, Any]]]:
    norm_visual: List[torch.Tensor] = []
    norm_mm_refs: List[Dict[str, Any]] = []
    if minimax_refs:
        for item in minimax_refs:
            if not isinstance(item, dict):
                continue
            lat = item.get('latent')
            if not isinstance(lat, torch.Tensor) or lat.numel() == 0:
                continue
            kind = str(item.get('kind', 'image')).lower()
            if kind == 'audio':
                norm_mm_refs.append({
                    **item,
                    'latent': lat.detach().cpu(),
                })
                continue
            nl = _normalize_ref_latent_dims(lat, is_video=is_video)
            norm_visual.append(nl)
            norm_mm_refs.append({
                **item,
                'latent': nl,
                'latent_h': int(nl.shape[-2]) if nl.ndim >= 2 else 0,
                'latent_w': int(nl.shape[-1]) if nl.ndim >= 1 else 0,
            })
    else:
        for idx, rl in enumerate(ref_latents or []):
            if not isinstance(rl, torch.Tensor) or rl.numel() == 0:
                continue
            nl = _normalize_ref_latent_dims(rl, is_video=is_video)
            norm_visual.append(nl)
            norm_mm_refs.append({
                'kind': 'image',
                'role': 'character',
                'slot_label': f'character_{idx + 1}',
                'latent': nl,
                'latent_h': int(nl.shape[-2]) if nl.ndim >= 2 else 0,
                'latent_w': int(nl.shape[-1]) if nl.ndim >= 1 else 0,
                'subject_id': idx + 1,
            })

    if isinstance(audio_latent, torch.Tensor) and audio_latent.numel() > 0:
        has_aud_in_mm = any(m.get('kind') == 'audio' for m in norm_mm_refs)
        if not has_aud_in_mm:
            norm_mm_refs.append({
                'kind': 'audio',
                'role': 'audio',
                'slot_label': 'voice_audio',
                'latent': audio_latent.detach().cpu(),
                'latent_h': int(audio_latent.shape[-2]) if audio_latent.ndim >= 2 else 0,
                'latent_w': int(audio_latent.shape[-1]) if audio_latent.ndim >= 1 else 0,
                'subject_id': 1,
            })
    return norm_visual, norm_mm_refs


def inject_h3_refpacks_into_conditioning(
    cond,
    ref_latents: List[torch.Tensor],
    step_curve: str = 'constant',
    is_video: bool = True,
    minimax_refs: Optional[List[Dict[str, Any]]] = None,
    audio_latent: Optional[torch.Tensor] = None,
) -> list:
    """
    Injects RefPack visual & audio latents into ComfyUI conditioning:
      - `reference_latents`: standard ComfyUI reference-latent list
      - `minimax_refs`: BExplains / MiniMax-H3 structured reference blocks
      - `reference_audio_latent`: attached when pack contains voice/audio latent
      - Step-curve timestep scheduling (`start_percent` / `end_percent`), including
        3-stage decay (`decay_3stage`).
    """
    if not isinstance(cond, (list, tuple)) or not cond:
        return cond

    norm_refs, norm_mm_refs = _build_norm_minimax_refs(
        ref_latents=ref_latents,
        minimax_refs=minimax_refs,
        audio_latent=audio_latent,
        is_video=is_video,
    )
    has_audio = isinstance(audio_latent, torch.Tensor) and audio_latent.numel() > 0
    if not norm_refs and not has_audio:
        return list(cond)

    curve_key = str(step_curve or 'constant').strip()
    out_cond = []

    def _attach_meta(base_meta: dict, vis_list: List[torch.Tensor], mm_list: List[Dict[str, Any]]) -> dict:
        d = dict(base_meta)
        prev_refs = list(d.get('reference_latents') or [])
        prev_mm = list(d.get('minimax_refs') or [])
        if vis_list:
            d['reference_latents'] = prev_refs + list(vis_list)
        if mm_list:
            d['minimax_refs'] = prev_mm + list(mm_list)
        if has_audio:
            d['reference_audio_latent'] = audio_latent.detach().cpu()
        return d

    if curve_key == 'decay_3stage' and norm_refs:
        stages = (
            (0.0, 0.40, 1.0),
            (0.40, 0.75, 0.65),
            (0.75, 1.0, 0.35),
        )
        for entry in cond:
            if not (isinstance(entry, (list, tuple)) and len(entry) >= 2):
                out_cond.append(entry)
                continue
            tok_t = entry[0]
            base_meta = dict(entry[1]) if isinstance(entry[1], dict) else {}
            for s0, s1, w_scale in stages:
                st_vis = [apply_blur_strength_to_ref_latent(r, strength=w_scale) for r in norm_refs]
                st_mm = []
                v_i = 0
                for m in norm_mm_refs:
                    if m.get('kind') == 'audio':
                        st_mm.append(dict(m))
                    else:
                        mm_c = dict(m)
                        if v_i < len(st_vis):
                            mm_c['latent'] = st_vis[v_i]
                        v_i += 1
                        st_mm.append(mm_c)
                d_seg = _attach_meta(base_meta, st_vis, st_mm)
                d_seg['start_percent'] = float(s0)
                d_seg['end_percent'] = float(s1)
                out_cond.append([tok_t, d_seg])
        return out_cond

    win_start, win_end = _STEP_CURVE_WINDOWS.get(curve_key, (0.0, 1.0))
    use_window = (win_start > 0.001) or (win_end < 0.999)

    for entry in cond:
        if not (isinstance(entry, (list, tuple)) and len(entry) >= 2):
            out_cond.append(entry)
            continue
        tok_t = entry[0]
        base_meta = dict(entry[1]) if isinstance(entry[1], dict) else {}
        if not use_window:
            out_cond.append([tok_t, _attach_meta(base_meta, norm_refs, norm_mm_refs)])
        else:
            if win_start > 0.001:
                d_pre = dict(base_meta)
                d_pre['start_percent'] = 0.0
                d_pre['end_percent'] = float(win_start)
                out_cond.append([tok_t, d_pre])
            d_act = _attach_meta(base_meta, norm_refs, norm_mm_refs)
            d_act['start_percent'] = float(win_start)
            d_act['end_percent'] = float(win_end)
            out_cond.append([tok_t, d_act])
            if win_end < 0.999:
                d_post = dict(base_meta)
                d_post['start_percent'] = float(win_end)
                d_post['end_percent'] = 1.0
                out_cond.append([tok_t, d_post])
    return out_cond
