# -*- coding: utf-8 -*-
"""
EZ Cinematrix Suite — MiniMax-H3 RefMod Engine (ComfyUI-MiniMaxH3Mod Parity).

Implements compact saved reference-latent modules (`models/refmods/*.safetensors`)
inspired by Luisacaotica/ComfyUI-MiniMaxH3Mod:
  1. Extract & save reusable `.safetensors` RefMod files (fp16 latent + metadata:
     `prompt_hint`, `default_strength`, `default_copies`, `arch`).
  2. Blur-based strength mixing (`w * lat + (1 - w) * gaussian_blur(lat)`) that
     softens likeness cleanly without introducing static noise or zero collapse.
  3. Multi-copy injection (`copies` 1..4) for stronger reference attention weighting.
  4. A/B Axis blending (`axis` in [-1.0, +1.0]) between two saved RefMods with
     automatic spatial alignment.
  5. Step-curve conditioning scheduling (`start_percent` / `end_percent` windows)
     plus automatic `prompt_hint` prepending.
"""

import math
import os
import re
from pathlib import Path

import torch
import torch.nn.functional as F

H3_REFMOD_STEP_CURVES = [
    'constant',
    'front_loaded_0_65',
    'early_anchor_0_45',
    'taper_out_0_85',
    'mid_late_20_100',
]

_STEP_CURVE_WINDOWS = {
    'constant': (0.0, 1.0),
    'front_loaded_0_65': (0.0, 0.65),
    'early_anchor_0_45': (0.0, 0.45),
    'taper_out_0_85': (0.0, 0.85),
    'mid_late_20_100': (0.20, 1.0),
}


def get_h3_refmods_dir(models_root=None) -> Path:
    if models_root is not None:
        base = Path(models_root)
    else:
        try:
            import folder_paths
            base = Path(folder_paths.models_dir)
        except Exception:
            base = Path(__file__).resolve().parent.parent / 'models'
    ref_dir = base / 'refmods'
    try:
        ref_dir.mkdir(parents=True, exist_ok=True)
    except Exception:
        pass
    return ref_dir


def list_h3_refmods(include_none: bool = True, models_root=None) -> list:
    ref_dir = get_h3_refmods_dir(models_root=models_root)
    found = []
    if ref_dir.is_dir():
        try:
            for fp in sorted(ref_dir.rglob('*.safetensors')):
                if fp.is_file():
                    found.append(str(fp.relative_to(ref_dir)).replace('\\', '/'))
        except Exception:
            found = []
    if include_none:
        return ['None'] + found
    return found


def _sanitize_refmod_stem(raw_name: str) -> str:
    stem = str(raw_name or '').strip()
    if stem.lower().endswith('.safetensors'):
        stem = stem[:-12]
    stem = re.sub(r'[^a-zA-Z0-9_\-\.]+', '_', stem).strip('._-')
    return stem[:96]


def _gaussian_blur_latent(lat_t: torch.Tensor, sigma: float = 2.0, kernel_size: int = 7) -> torch.Tensor:
    """
    Applies separable 2D Gaussian blur across spatial (H, W) dimensions of a 4D
    `[B, C, H, W]` or 5D `[B, C, T, H, W]` latent tensor cleanly in fp32.
    """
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
    """
    MiniMaxH3Mod blur-based RefMod strength control:
      - `strength >= 1.0`: keeps full sharp latent (if > 1.0, gentle high-frequency
        unsharp boost capped at 1.5x so latent variance stays well-behaved).
      - `0.0 <= strength < 1.0`: mixes `w * lat + (1.0 - w) * gaussian_blur(lat)`,
        softening identity influence smoothly with zero static/zero collapse.
    """
    if not isinstance(latent_t, torch.Tensor) or latent_t.numel() == 0:
        return latent_t
    s = max(0.0, min(1.5, float(strength)))
    if math.isclose(s, 1.0, abs_tol=1e-4):
        return latent_t
    blurred = _gaussian_blur_latent(latent_t, sigma=2.2, kernel_size=7)
    if s < 1.0:
        mixed = (s * latent_t.float()) + ((1.0 - s) * blurred.float())
        return mixed.to(dtype=latent_t.dtype)
    # Gentle detail emphasis for strength in (1.0, 1.5]
    boost = min(0.5, s - 1.0)
    sharpened = latent_t.float() + boost * (latent_t.float() - blurred.float())
    return sharpened.to(dtype=latent_t.dtype)


def blend_h3_refmods_axis(lat_a: torch.Tensor, lat_b: torch.Tensor, axis_value: float = 0.0) -> torch.Tensor:
    """
    Interpolates between RefMod A (`axis = -1.0`) and RefMod B (`axis = +1.0`),
    with `axis = 0.0` giving a balanced 50/50 blend. Automatically aligns spatial
    `(H, W)` and dimensionality (`4D` vs `5D`) when needed.
    """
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
    if a.shape[-2:] != b.shape[-2:]:
        if b.ndim == 5:
            bb, bc, bt, bh, bw = b.shape
            b_4d = b.permute(0, 2, 1, 3, 4).reshape(bb * bt, bc, bh, bw)
            b_4d = F.interpolate(b_4d, size=a.shape[-2:], mode='bilinear', align_corners=False)
            b = b_4d.reshape(bb, bt, bc, a.shape[-2], a.shape[-1]).permute(0, 2, 1, 3, 4)
        else:
            b = F.interpolate(b, size=a.shape[-2:], mode='bilinear', align_corners=False)
    if a.shape != b.shape:
        # Channel mismatch guard: fall back to primary A cleanly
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


def extract_and_save_h3_refmod(
    images_bhwc,
    vae,
    save_name: str,
    prompt_hint: str = '',
    default_strength: float = 1.0,
    default_copies: int = 1,
    arch: str = 'minimax_h3',
    models_root=None,
) -> dict:
    """
    Encodes a reference image tensor `[B, H, W, C]` using `vae` and saves a
    compact fp16 `.safetensors` RefMod under `models/refmods/<save_name>.safetensors`.
    """
    stem = _sanitize_refmod_stem(save_name)
    if not stem or vae is None or not isinstance(images_bhwc, torch.Tensor) or images_bhwc.numel() == 0:
        return {'saved': False, 'path': '', 'latent': None, 'error': 'missing_inputs'}
    px = images_bhwc[:1].detach().float()
    if px.ndim == 3:
        px = px.unsqueeze(0)
    if px.shape[-1] > 3:
        px = px[..., :3]
    try:
        lat = vae.encode(px)
    except Exception:
        lat = vae.encode_tiled(px, tile_x=512, tile_y=512)
    lat_fp16 = lat.detach().cpu().to(dtype=torch.float16).contiguous()
    ref_dir = get_h3_refmods_dir(models_root=models_root)
    out_path = ref_dir / f'{stem}.safetensors'
    meta = {
        'ez_refmod_format': 'minimax_h3_refmod_v1',
        'arch': str(arch or 'minimax_h3'),
        'prompt_hint': str(prompt_hint or '').strip(),
        'default_strength': f'{max(0.0, min(1.5, float(default_strength))):.3f}',
        'default_copies': str(max(1, min(4, int(default_copies or 1)))),
        'latent_shape': 'x'.join(str(int(d)) for d in lat_fp16.shape),
    }
    from safetensors.torch import save_file
    save_file({'ref_latent': lat_fp16}, str(out_path), metadata=meta)
    print(f'[EZ-H3-REFMOD] 💾 Sparade RefMod "{out_path.name}" (shape={tuple(lat_fp16.shape)}, fp16, hint="{meta["prompt_hint"][:48]}")')
    return {
        'saved': True,
        'path': str(out_path),
        'filename': out_path.name,
        'latent': lat_fp16,
        'meta': meta,
    }


def load_h3_refmod(
    file_choice: str,
    strength: float = 1.0,
    copies: int = 1,
    models_root=None,
) -> dict:
    """
    Loads a saved `.safetensors` RefMod from `models/refmods/`, applies blur-based
    strength control, and returns `copies` (1..4) latent entries + `prompt_hint`.
    """
    choice = str(file_choice or '').strip()
    if not choice or choice.lower() == 'none':
        return {'loaded': False, 'latents': [], 'raw_latent': None, 'prompt_hint': '', 'meta': {}, 'path': ''}
    ref_dir = get_h3_refmods_dir(models_root=models_root)
    cand_p = Path(choice) if os.path.isabs(choice) else (ref_dir / choice)
    if not cand_p.is_file() and not str(cand_p).lower().endswith('.safetensors'):
        cand_p = Path(str(cand_p) + '.safetensors')
    if not cand_p.is_file():
        return {'loaded': False, 'latents': [], 'raw_latent': None, 'prompt_hint': '', 'meta': {}, 'path': str(cand_p)}

    from safetensors import safe_open
    meta = {}
    raw_lat = None
    with safe_open(str(cand_p), framework='pt', device='cpu') as fh:
        meta = dict(fh.metadata() or {})
        keys = list(fh.keys())
        target_k = 'ref_latent' if 'ref_latent' in keys else ('latent' if 'latent' in keys else (keys[0] if keys else ''))
        if target_k:
            raw_lat = fh.get_tensor(target_k)
    if not isinstance(raw_lat, torch.Tensor) or raw_lat.numel() == 0:
        return {'loaded': False, 'latents': [], 'raw_latent': None, 'prompt_hint': '', 'meta': meta, 'path': str(cand_p)}

    eff_strength = max(0.0, min(1.5, float(strength)))
    eff_copies = max(1, min(4, int(copies or 1)))
    styled_lat = apply_blur_strength_to_ref_latent(raw_lat, strength=eff_strength)
    lat_list = [styled_lat.clone() for _ in range(eff_copies)]
    return {
        'loaded': True,
        'latents': lat_list,
        'raw_latent': raw_lat,
        'styled_latent': styled_lat,
        'prompt_hint': str(meta.get('prompt_hint', '') or '').strip(),
        'meta': meta,
        'path': str(cand_p),
    }


def resolve_h3_refmod_bundle(
    spec: dict,
    vae=None,
    source_images=None,
    models_root=None,
    arch: str = 'minimax_h3',
) -> dict:
    """
    One-call orchestrator consumed by EZ [06], EZ [07], and EZ [04]:
      1. If `save_name` is provided and `vae` + `source_images` are present, extracts
         and saves a new `.safetensors` RefMod immediately.
      2. Loads RefMod A (if selected) and optional RefMod B (if selected).
      3. If both A & B are loaded, blends them along `axis` (`-1.0..+1.0`) BEFORE
         applying blur `strength` and `copies` replication.
      4. Merges `prompt_hint` (explicit override > RefMod A/B metadata hints).
    """
    cfg = dict(spec) if isinstance(spec, dict) else {}
    file_a = str(cfg.get('file', 'None') or 'None').strip()
    file_b = str(cfg.get('file_b', 'None') or 'None').strip()
    strength = max(0.0, min(1.5, float(cfg.get('strength', 1.0) if cfg.get('strength') is not None else 1.0)))
    copies = max(1, min(4, int(cfg.get('copies', 1) or 1)))
    axis_val = max(-1.0, min(1.0, float(cfg.get('axis', 0.0) if cfg.get('axis') is not None else 0.0)))
    step_curve = str(cfg.get('step_curve', 'constant') or 'constant').strip()
    if step_curve not in _STEP_CURVE_WINDOWS:
        step_curve = 'constant'
    save_name = str(cfg.get('save_name', '') or '').strip()
    user_hint = str(cfg.get('prompt_hint', '') or '').strip()

    saved_path = ''
    saved_lat = None
    if save_name and vae is not None and isinstance(source_images, torch.Tensor) and source_images.numel() > 0:
        save_res = extract_and_save_h3_refmod(
            images_bhwc=source_images,
            vae=vae,
            save_name=save_name,
            prompt_hint=user_hint,
            default_strength=strength,
            default_copies=copies,
            arch=arch,
            models_root=models_root,
        )
        if save_res.get('saved'):
            saved_path = str(save_res.get('path') or '')
            saved_lat = save_res.get('latent')

    loaded_a = load_h3_refmod(file_a, strength=1.0, copies=1, models_root=models_root) if file_a.lower() != 'none' else {'loaded': False}
    loaded_b = load_h3_refmod(file_b, strength=1.0, copies=1, models_root=models_root) if file_b.lower() != 'none' else {'loaded': False}

    base_lat = None
    hints = []
    if loaded_a.get('loaded') and loaded_b.get('loaded'):
        base_lat = blend_h3_refmods_axis(loaded_a['raw_latent'], loaded_b['raw_latent'], axis_value=axis_val)
        if loaded_a.get('prompt_hint'):
            hints.append(loaded_a['prompt_hint'])
        if loaded_b.get('prompt_hint') and loaded_b['prompt_hint'] not in hints:
            hints.append(loaded_b['prompt_hint'])
    elif loaded_a.get('loaded'):
        base_lat = loaded_a['raw_latent']
        if loaded_a.get('prompt_hint'):
            hints.append(loaded_a['prompt_hint'])
    elif loaded_b.get('loaded'):
        base_lat = loaded_b['raw_latent']
        if loaded_b.get('prompt_hint'):
            hints.append(loaded_b['prompt_hint'])
    elif saved_lat is not None:
        base_lat = saved_lat

    final_lats = []
    if isinstance(base_lat, torch.Tensor) and base_lat.numel() > 0 and strength > 1e-4:
        styled = apply_blur_strength_to_ref_latent(base_lat, strength=strength)
        final_lats = [styled.clone() for _ in range(copies)]

    combined_hint = user_hint if user_hint else ', '.join(hints)
    return {
        'active': bool(len(final_lats) > 0),
        'latents': final_lats,
        'prompt_hint': combined_hint,
        'step_curve': step_curve,
        'strength': strength,
        'copies': copies,
        'axis': axis_val,
        'saved_path': saved_path,
        'file_a': file_a,
        'file_b': file_b,
    }


def inject_h3_refmods_into_conditioning(
    cond,
    ref_latents: list,
    step_curve: str = 'constant',
    is_video: bool = True,
) -> list:
    """
    Injects RefMod latents into ComfyUI conditioning (`reference_latents`).
    When `step_curve` is not `'constant'`, emits ComfyUI timestep-scheduled
    segments (`start_percent` / `end_percent`) so RefMod identity anchors the
    requested sigma window while leaving the remaining steps free for prompt
    motion and expression (matching MiniMaxH3Mod's curve scheduler).
    """
    if not isinstance(cond, (list, tuple)) or not cond:
        return cond
    norm_refs = [
        _normalize_ref_latent_dims(rl, is_video=is_video)
        for rl in (ref_latents or [])
        if isinstance(rl, torch.Tensor) and rl.numel() > 0
    ]
    if not norm_refs:
        return list(cond)

    curve_key = str(step_curve or 'constant').strip()
    win_start, win_end = _STEP_CURVE_WINDOWS.get(curve_key, (0.0, 1.0))
    use_window = (win_start > 0.001) or (win_end < 0.999)

    out_cond = []
    for entry in cond:
        if not (isinstance(entry, (list, tuple)) and len(entry) >= 2):
            out_cond.append(entry)
            continue
        tok_t = entry[0]
        base_meta = dict(entry[1]) if isinstance(entry[1], dict) else {}
        prev_refs = list(base_meta.get('reference_latents') or [])
        if not use_window:
            d_all = dict(base_meta)
            d_all['reference_latents'] = prev_refs + list(norm_refs)
            out_cond.append([tok_t, d_all])
        else:
            # Leading clean segment if window starts after 0%
            if win_start > 0.001:
                d_pre = dict(base_meta)
                d_pre['start_percent'] = 0.0
                d_pre['end_percent'] = float(win_start)
                out_cond.append([tok_t, d_pre])
            # Active RefMod segment
            d_act = dict(base_meta)
            d_act['reference_latents'] = prev_refs + list(norm_refs)
            d_act['start_percent'] = float(win_start)
            d_act['end_percent'] = float(win_end)
            out_cond.append([tok_t, d_act])
            # Trailing clean segment if window ends before 100%
            if win_end < 0.999:
                d_post = dict(base_meta)
                d_post['start_percent'] = float(win_end)
                d_post['end_percent'] = 1.0
                out_cond.append([tok_t, d_post])
    return out_cond
