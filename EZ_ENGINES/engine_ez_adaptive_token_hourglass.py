# -*- coding: utf-8 -*-
"""
EZ Adaptive Token Hourglass — 100% Clean-Room Hierarchical DiT Token Compression Engine.

Supports:
  - MiniMax-H3 (50-block Joint Audio-Video DiT with strict 40 Hz audio & reference isolation)
  - Wan 2.2 / Wan 2.1 (30-40 block Video DiT)
  - LTX-2.3 (Video / Joint AV DiT)

Key Properties:
  1. Step-Scheduled Full-Resolution Tail: disables token merging on the final 25% of denoising
     steps in Balanced mode so eyes, skin pores, and fine edges crystallize at 100% native resolution.
  2. Hybrid Semantic Face/Mouth/Hand Lock: prioritizes spatial masks from EZ [09] Anatomy Dock
     and EZ [15] RefPack (with latent high-frequency salience fallback and 40 Hz vocal boost).
  3. Residual Delta Unpooling: X_out = X_in + Unpool(Y_waist - Pool(X_in)) preserves high-frequency
     details computed in early blocks (exact identity when waist delta == 0).
  4. Odd-Resolution Boundary Preservation: odd right/bottom spatial strips remain unmerged,
     preventing divisible-by-64 crashes on any aspect ratio.
  5. ComfyUI Block Sparse Attention & Blackwell SageAttention Stacking: middle blocks receive valid
     shortened token tensors with aligned RoPE embeddings; hooks are torn down cleanly via try/finally.
"""

from __future__ import annotations

import math
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

try:
    import torch
except Exception:
    torch = None

TOKEN_HOURGLASS_MODES = [
    'Balanced (Full-Res Final 25% + Face Lock)',
    'Max Speed (All Steps + Sparse-Attn Ready)',
    'High-Res Auto (1080p+ Only)',
    'Off (100% Native Tokens)',
]

SUPPORTED_HOURGLASS_ARCHES = ('minimax_h3', 'wan22', 'wan21', 'ltx23', 'ltx')


def normalize_hourglass_video_arch(raw_arch: Any) -> str:
    s = str(raw_arch or '').strip().lower().replace('-', '_').replace(' ', '_').replace('.', '_')
    if 'minimax' in s or 'hailuo' in s or s in ('h3', 'minimax_h3'):
        return 'minimax_h3'
    if 'wan22' in s or 'wan_2_2' in s or 'wan2.2' in s:
        return 'wan22'
    if 'wan21' in s or 'wan_2_1' in s or 'wan2.1' in s or s == 'wan':
        return 'wan21'
    if 'ltx23' in s or 'ltx_2_3' in s or 'ltx2.3' in s or 'ltx2' in s:
        return 'ltx23'
    if 'ltx' in s:
        return 'ltx'
    return s or 'minimax_h3'


def compute_arch_waist_block_bounds(video_arch: str, num_blocks: int) -> Tuple[int, int]:
    """Computes (waist_start, waist_end) exclusive indices for head/waist/tail Hourglass split."""
    n = max(0, int(num_blocks or 0))
    if n < 10:
        return (0, 0)
    arch = normalize_hourglass_video_arch(video_arch)
    if arch == 'minimax_h3':
        if n == 50:
            first_b, last_b = 4, 16
        else:
            first_b = max(2, int(round(n * 0.08)))
            last_b = max(4, int(round(n * 0.32)))
    elif arch in ('wan22', 'wan21'):
        first_b = max(2, int(round(n * 0.10)))
        last_b = max(4, int(round(n * 0.30)))
    elif arch in ('ltx23', 'ltx'):
        first_b = max(2, int(round(n * 0.10)))
        last_b = max(4, int(round(n * 0.30)))
    else:
        first_b = max(2, int(round(n * 0.10)))
        last_b = max(4, int(round(n * 0.32)))

    waist_start = min(first_b, n - 4)
    waist_end = max(waist_start, n - last_b)
    if (waist_end - waist_start) < 4:
        return (0, 0)
    return (int(waist_start), int(waist_end))


def resolve_effective_hourglass_config(
    mode: str = TOKEN_HOURGLASS_MODES[0],
    face_protection_ratio: float = 0.20,
    video_arch: str = 'minimax_h3',
    latent_t: int = 1,
    latent_h: int = 0,
    latent_w: int = 0,
    num_blocks: int = 50,
    is_vocal_or_lipsync_active: bool = False,
    ez17_pass_hint: str = '',
    pixel_w: int = 0,
    pixel_h: int = 0,
    total_steps: int = 0,
) -> Dict[str, Any]:
    """Resolves runtime Hourglass policy including EZ [17] Draft/Master handoff and vocal protection."""
    arch = normalize_hourglass_video_arch(video_arch)
    mode_str = str(mode or TOKEN_HOURGLASS_MODES[0]).strip()
    mode_low = mode_str.lower()
    hint_low = str(ez17_pass_hint or '').strip().lower()

    is_explicit_off = mode_low.startswith('off') or 'disabled' in mode_low or 'native tokens' in mode_low
    is_max_speed = ('max speed' in mode_low) or ('all steps' in mode_low)
    is_high_res_auto = ('high-res' in mode_low) or ('1080p' in mode_low)
    is_balanced = (not is_explicit_off) and (not is_max_speed) and (not is_high_res_auto)

    # EZ [17] PRO Draft vs Master Finish pass orchestration:
    # - 'master_off': disables Hourglass on 124f/22ov Master Finish unless user explicitly forced Max Speed.
    # - 'draft_fast': accelerates Fast Draft Assembly unless user explicitly set Off.
    effective_profile = 'balanced'
    enabled = not is_explicit_off
    step_cutoff_progress = 0.75
    reason = 'active'

    if is_explicit_off:
        effective_profile = 'off'
        enabled = False
        reason = 'user_off'
    elif hint_low == 'master_off' and (not is_max_speed):
        effective_profile = 'master_off'
        enabled = False
        reason = 'ez17_master_finish_native_fidelity'
    elif hint_low == 'draft_fast':
        effective_profile = 'draft_fast'
        enabled = True
        step_cutoff_progress = 1.01
        reason = 'ez17_draft_fast_auto'
    elif is_max_speed:
        effective_profile = 'max_speed'
        enabled = True
        is_low_step_turbo = (0 < int(total_steps or 0) <= 10)
        if is_low_step_turbo or bool(is_vocal_or_lipsync_active):
            step_cutoff_progress = 0.75
            reason = 'max_speed_turbo_tail_protected'
        else:
            step_cutoff_progress = 1.01
            reason = 'max_speed_all_steps'
    elif is_high_res_auto:
        effective_profile = 'high_res_auto'
        step_cutoff_progress = 0.75
        est_px_area = (int(pixel_w) * int(pixel_h)) if (int(pixel_w) > 0 and int(pixel_h) > 0) else (int(latent_h) * int(latent_w) * 256)
        if est_px_area < (1280 * 720):
            enabled = False
            reason = 'below_high_res_threshold'
        else:
            enabled = True
            reason = 'high_res_auto_engaged'
    elif is_balanced:
        effective_profile = 'balanced'
        enabled = True
        step_cutoff_progress = 0.75
        reason = 'balanced_step_scheduled'

    if enabled and arch not in SUPPORTED_HOURGLASS_ARCHES:
        enabled = False
        reason = f'unsupported_arch:{arch}'

    lh = max(0, int(latent_h or 0))
    lw = max(0, int(latent_w or 0))
    lt = max(1, int(latent_t or 1))
    if enabled and (lh < 4 or lw < 4 or (lh * lw) < 64):
        enabled = False
        reason = f'grid_too_small:{lh}x{lw}'

    waist_start, waist_end = compute_arch_waist_block_bounds(arch, num_blocks)
    if enabled and (waist_end <= waist_start):
        enabled = False
        reason = f'insufficient_blocks:{num_blocks}'

    base_face_ratio = max(0.0, min(0.65, float(face_protection_ratio if face_protection_ratio is not None else 0.20)))
    if bool(is_vocal_or_lipsync_active) and base_face_ratio > 0.0:
        eff_face_ratio = max(base_face_ratio, 0.35)
    elif bool(is_vocal_or_lipsync_active):
        eff_face_ratio = 0.28
    else:
        eff_face_ratio = base_face_ratio

    if effective_profile == 'draft_fast':
        eff_face_ratio = min(eff_face_ratio, 0.16)

    return {
        'enabled': bool(enabled),
        'mode_label': mode_str,
        'effective_profile': effective_profile,
        'reason': reason,
        'video_arch': arch,
        'num_blocks': int(num_blocks),
        'waist_start': int(waist_start),
        'waist_end': int(waist_end),
        'first_blocks': int(waist_start),
        'last_blocks': max(0, int(num_blocks) - int(waist_end)),
        'step_cutoff_progress': float(step_cutoff_progress),
        'face_protection_ratio': float(eff_face_ratio),
        'is_vocal_or_lipsync_active': bool(is_vocal_or_lipsync_active),
        'ez17_pass_hint': hint_low,
        'latent_t': lt,
        'latent_h': lh,
        'latent_w': lw,
    }


def _extract_mask_grid_2d(mask_obj: Any, target_h: int, target_w: int) -> Optional[List[List[float]]]:
    """Resamples a 2D/3D/4D PyTorch tensor or nested Python list mask to (target_h, target_w) in [0, 1]."""
    if mask_obj is None or target_h <= 0 or target_w <= 0:
        return None
    if torch is not None and isinstance(mask_obj, torch.Tensor):
        if mask_obj.numel() == 0:
            return None
        try:
            import torch.nn.functional as F
            t = mask_obj.detach().cpu().float()
            while t.ndim > 2:
                t = t[0]
            if t.ndim != 2 or t.shape[0] <= 0 or t.shape[1] <= 0:
                return None
            t4 = t.unsqueeze(0).unsqueeze(0)
            if int(t.shape[0]) != int(target_h) or int(t.shape[1]) != int(target_w):
                t4 = F.interpolate(t4, size=(int(target_h), int(target_w)), mode='bilinear', align_corners=False)
            grid = t4[0, 0].clamp(0.0, 1.0).tolist()
            return [[float(v) for v in row] for row in grid]
        except Exception:
            return None
    if isinstance(mask_obj, (list, tuple)) and len(mask_obj) > 0:
        raw = mask_obj
        while isinstance(raw, (list, tuple)) and len(raw) > 0 and isinstance(raw[0], (list, tuple)) and len(raw[0]) > 0 and isinstance(raw[0][0], (list, tuple)):
            raw = raw[0]
        if not isinstance(raw[0], (list, tuple)):
            return None
        src_h = len(raw)
        src_w = len(raw[0])
        if src_h <= 0 or src_w <= 0:
            return None
        out: List[List[float]] = []
        for y in range(target_h):
            sy = min(src_h - 1, int(round((y + 0.5) * src_h / float(target_h) - 0.5)))
            sy = max(0, sy)
            row_vals: List[float] = []
            for x in range(target_w):
                sx = min(src_w - 1, int(round((x + 0.5) * src_w / float(target_w) - 0.5)))
                sx = max(0, sx)
                try:
                    v = float(raw[sy][sx])
                except Exception:
                    v = 0.0
                row_vals.append(max(0.0, min(1.0, v)))
            out.append(row_vals)
        return out
    return None


def _build_cell_scores_from_anatomy(
    cell_h: int,
    cell_w: int,
    anatomical_zones: Optional[Dict[str, Any]],
    is_vocal_or_lipsync_active: bool = False,
) -> Tuple[List[float], bool]:
    """Computes per-2x2-cell semantic importance scores from EZ [09] masks or skeletal head boxes."""
    total_cells = cell_h * cell_w
    scores = [0.0] * total_cells
    if not isinstance(anatomical_zones, dict) or total_cells <= 0:
        return (scores, False)

    has_semantic_signal = False
    dock_cfg = anatomical_zones.get('dock_cfg') if isinstance(anatomical_zones.get('dock_cfg'), dict) else {}
    face_w = max(0.25, min(2.0, float(dock_cfg.get('lock_face_and_eyes', 1.0) or 1.0)))
    hands_w = max(0.15, min(1.6, float(dock_cfg.get('lock_hands_and_fingers', 0.9) or 0.9)))
    mouth_w = 1.65 if bool(is_vocal_or_lipsync_active) else 1.25

    weighted_keys = (
        ('mouth', mouth_w),
        ('eyes', 1.35 * face_w),
        ('face', 1.25 * face_w),
        ('hands', 0.85 * hands_w),
    )
    for key, weight in weighted_keys:
        grid = _extract_mask_grid_2d(anatomical_zones.get(key), cell_h, cell_w)
        if grid is None:
            continue
        for cy in range(cell_h):
            row = grid[cy]
            base = cy * cell_w
            for cx in range(cell_w):
                val = float(row[cx]) * weight
                if val > 0.02:
                    has_semantic_signal = True
                if val > scores[base + cx]:
                    scores[base + cx] = val

    # Fallback: normalized head bounding box from skeletal_rig (y0, x0, y1, x1) in [0, 1]
    rig = anatomical_zones.get('skeletal_rig') if isinstance(anatomical_zones.get('skeletal_rig'), dict) else {}
    head_box = rig.get('head_box_norm') or anatomical_zones.get('face_bbox_norm')
    if (not has_semantic_signal) and isinstance(head_box, (list, tuple)) and len(head_box) == 4:
        try:
            y0, x0, y1, x1 = (float(head_box[0]), float(head_box[1]), float(head_box[2]), float(head_box[3]))
            if y1 > y0 and x1 > x0:
                cy0 = max(0, int(math.floor(y0 * cell_h)))
                cy1 = min(cell_h, int(math.ceil(y1 * cell_h)))
                cx0 = max(0, int(math.floor(x0 * cell_w)))
                cx1 = min(cell_w, int(math.ceil(x1 * cell_w)))
                for cy in range(cy0, cy1):
                    base = cy * cell_w
                    for cx in range(cx0, cx1):
                        scores[base + cx] = max(scores[base + cx], 1.15 * face_w)
                        has_semantic_signal = True
        except Exception:
            pass

    return (scores, has_semantic_signal)


def build_hourglass_spatial_plan(
    grid_h: int,
    grid_w: int,
    face_protection_ratio: float = 0.20,
    anatomical_zones: Optional[Dict[str, Any]] = None,
    refpack_active: bool = False,
    token_salience_2d: Optional[Any] = None,
    is_vocal_or_lipsync_active: bool = False,
) -> Dict[str, Any]:
    """
    Partitions a (grid_h, grid_w) video token grid into:
      - unmerged_spatial_indices: native full-res tokens (protected face/mouth/eye/hand cells + odd borders)
      - merged_quad_indices: 4-tuples (i00, i01, i10, i11) of background 2x2 cells merged into 1 token.
    Never fails on odd grid_h or odd grid_w.
    """
    gh = max(1, int(grid_h))
    gw = max(1, int(grid_w))
    full_per_frame = gh * gw
    cell_h = gh // 2
    cell_w = gw // 2
    total_cells = cell_h * cell_w

    ratio = max(0.0, min(0.75, float(face_protection_ratio or 0.0)))
    if bool(refpack_active) and ratio > 0.0:
        ratio = max(ratio, 0.22)
    if bool(is_vocal_or_lipsync_active) and ratio > 0.0:
        ratio = max(ratio, 0.25)

    anat_scores, has_anat_signal = _build_cell_scores_from_anatomy(
        cell_h=cell_h,
        cell_w=cell_w,
        anatomical_zones=anatomical_zones,
        is_vocal_or_lipsync_active=is_vocal_or_lipsync_active,
    )

    sal_grid = _extract_mask_grid_2d(token_salience_2d, cell_h, cell_w) if token_salience_2d is not None else None
    combined_scores: List[Tuple[float, int]] = []
    explicit_protected_cells = set()

    for cy in range(cell_h):
        for cx in range(cell_w):
            cid = cy * cell_w + cx
            a_sc = anat_scores[cid]
            if a_sc >= 0.35:
                explicit_protected_cells.add(cid)
            s_sc = float(sal_grid[cy][cx]) if sal_grid is not None else 0.0
            # Gentle upper-center portrait prior ONLY when neither anatomy nor salience is available
            prior = 0.0
            if (not has_anat_signal) and (sal_grid is None):
                ny = (cy + 0.5) / float(max(1, cell_h))
                nx = (cx + 0.5) / float(max(1, cell_w))
                dist2 = ((ny - 0.36) ** 2) * 1.35 + ((nx - 0.50) ** 2)
                prior = max(0.0, 1.0 - dist2 * 2.4)
            score = (a_sc * 2.5) + (s_sc * 0.9) + (prior * 0.35)
            combined_scores.append((score, cid))

    target_protected_cells = int(math.ceil(ratio * total_cells))
    # Cap explicit semantic protection at 65% of cells so Hourglass always delivers real compression
    max_protected_cells = max(target_protected_cells, int(math.floor(0.65 * total_cells)))
    combined_scores.sort(key=lambda item: (-item[0], item[1]))

    protected_cells = set()
    for _sc, cid in combined_scores:
        if len(protected_cells) >= max_protected_cells:
            break
        if cid in explicit_protected_cells or len(protected_cells) < target_protected_cells:
            protected_cells.add(cid)

    unmerged_spatial_indices: List[int] = []
    merged_quad_indices: List[Tuple[int, int, int, int]] = []

    for cy in range(cell_h):
        y0 = cy * 2
        y1 = y0 + 1
        for cx in range(cell_w):
            x0 = cx * 2
            x1 = x0 + 1
            i00 = y0 * gw + x0
            i01 = y0 * gw + x1
            i10 = y1 * gw + x0
            i11 = y1 * gw + x1
            cid = cy * cell_w + cx
            if cid in protected_cells:
                unmerged_spatial_indices.extend((i00, i01, i10, i11))
            else:
                merged_quad_indices.append((i00, i01, i10, i11))

    # Preserve odd right column and/or odd bottom row natively (zero padding/div-by-64 crash)
    odd_border_count = 0
    if (gw % 2) == 1:
        x_last = gw - 1
        for y in range(cell_h * 2):
            unmerged_spatial_indices.append(y * gw + x_last)
            odd_border_count += 1
    if (gh % 2) == 1:
        y_last = gh - 1
        for x in range(gw):
            unmerged_spatial_indices.append(y_last * gw + x)
            odd_border_count += 1

    compressed_per_frame = len(unmerged_spatial_indices) + len(merged_quad_indices)
    reduction_pct = 100.0 * (1.0 - (float(compressed_per_frame) / float(max(1, full_per_frame))))
    protected_pct = 100.0 * (float(len(unmerged_spatial_indices)) / float(max(1, full_per_frame)))

    return {
        'grid_h': gh,
        'grid_w': gw,
        'cell_h': cell_h,
        'cell_w': cell_w,
        'full_tokens_per_frame': full_per_frame,
        'compressed_tokens_per_frame': compressed_per_frame,
        'unmerged_spatial_indices': unmerged_spatial_indices,
        'merged_quad_indices': merged_quad_indices,
        'protected_cell_count': len(protected_cells),
        'merged_cell_count': len(merged_quad_indices),
        'odd_border_tokens': odd_border_count,
        'has_anatomy_mask_signal': bool(has_anat_signal),
        'token_reduction_pct': round(reduction_pct, 2),
        'protected_token_pct': round(protected_pct, 2),
    }


def build_temporal_gather_indices(spatial_plan: Dict[str, Any], grid_t: int) -> Dict[str, Any]:
    """Expands per-frame spatial plan into flat 3D temporal-spatial indices for T frames."""
    gt = max(1, int(grid_t))
    full_pf = int(spatial_plan['full_tokens_per_frame'])
    unm_sp = spatial_plan['unmerged_spatial_indices']
    mrg_sp = spatial_plan['merged_quad_indices']

    unmerged_flat: List[int] = []
    q0: List[int] = []
    q1: List[int] = []
    q2: List[int] = []
    q3: List[int] = []

    for t in range(gt):
        base = t * full_pf
        for idx in unm_sp:
            unmerged_flat.append(base + idx)
        for i00, i01, i10, i11 in mrg_sp:
            q0.append(base + i00)
            q1.append(base + i01)
            q2.append(base + i10)
            q3.append(base + i11)

    return {
        'grid_t': gt,
        'full_video_tokens': gt * full_pf,
        'compressed_video_tokens': len(unmerged_flat) + len(q0),
        'unmerged_count': len(unmerged_flat),
        'merged_count': len(q0),
        'unmerged_flat': unmerged_flat,
        'q0': q0,
        'q1': q1,
        'q2': q2,
        'q3': q3,
    }


def _compress_sequence_along_dim(
    tensor: Any,
    seq_dim: int,
    gather_plan: Dict[str, Any],
    renorm_cos_sin: bool = False,
) -> Any:
    """Compresses the leading full_video_tokens slice along seq_dim while preserving any trailing tokens."""
    n_full = int(gather_plan['full_video_tokens'])
    n_total = int(tensor.shape[seq_dim])
    if n_total < n_full:
        return tensor

    dev = tensor.device
    unm_idx = torch.tensor(gather_plan['unmerged_flat'], dtype=torch.long, device=dev)
    q0_idx = torch.tensor(gather_plan['q0'], dtype=torch.long, device=dev)
    q1_idx = torch.tensor(gather_plan['q1'], dtype=torch.long, device=dev)
    q2_idx = torch.tensor(gather_plan['q2'], dtype=torch.long, device=dev)
    q3_idx = torch.tensor(gather_plan['q3'], dtype=torch.long, device=dev)

    parts = []
    if unm_idx.numel() > 0:
        parts.append(torch.index_select(tensor, seq_dim, unm_idx))
    if q0_idx.numel() > 0:
        t0 = torch.index_select(tensor, seq_dim, q0_idx)
        t1 = torch.index_select(tensor, seq_dim, q1_idx)
        t2 = torch.index_select(tensor, seq_dim, q2_idx)
        t3 = torch.index_select(tensor, seq_dim, q3_idx)
        merged = 0.25 * (t0 + t1 + t2 + t3)
        if renorm_cos_sin and merged.is_floating_point():
            merged = merged.to(dtype=tensor.dtype)
        parts.append(merged)

    if n_total > n_full:
        tail_idx = torch.arange(n_full, n_total, dtype=torch.long, device=dev)
        parts.append(torch.index_select(tensor, seq_dim, tail_idx))

    return torch.cat(parts, dim=seq_dim) if len(parts) > 1 else parts[0]


def align_rope_embeddings_hourglass(
    rope_obj: Any,
    gather_plan: Dict[str, Any],
) -> Tuple[Any, bool]:
    """
    Aligns rotary position embeddings (MiniMax-H3, Wan 2.2, LTX-2.3 formats) to compressed video tokens.
    Supports:
      - torch.Tensor where one axis matches full_video_tokens (or >= full_video_tokens with trailing refs)
      - Tuple/List of (cos, sin) tensors with unit-circle renormalization for merged cells
    Returns (aligned_rope, did_align).
    """
    if rope_obj is None or torch is None:
        return (rope_obj, False)
    n_full = int(gather_plan['full_video_tokens'])

    if isinstance(rope_obj, (tuple, list)) and len(rope_obj) == 2 and isinstance(rope_obj[0], torch.Tensor) and isinstance(rope_obj[1], torch.Tensor):
        c_t, s_t = rope_obj[0], rope_obj[1]
        seq_dim = _find_rope_seq_dim(c_t, n_full)
        if seq_dim is None or c_t.shape != s_t.shape:
            return (rope_obj, False)
        c_comp = _compress_sequence_along_dim(c_t, seq_dim, gather_plan, renorm_cos_sin=True)
        s_comp = _compress_sequence_along_dim(s_t, seq_dim, gather_plan, renorm_cos_sin=True)
        # Re-normalize merged (cos, sin) phasors to unit magnitude so RoPE stays strictly orthogonal
        if c_comp.is_floating_point() and s_comp.is_floating_point():
            norm = torch.sqrt(torch.clamp(c_comp.float() ** 2 + s_comp.float() ** 2, min=1e-06))
            c_comp = (c_comp.float() / norm).to(dtype=c_t.dtype)
            s_comp = (s_comp.float() / norm).to(dtype=s_t.dtype)
        return ((c_comp, s_comp) if isinstance(rope_obj, tuple) else [c_comp, s_comp], True)

    if isinstance(rope_obj, torch.Tensor):
        seq_dim = _find_rope_seq_dim(rope_obj, n_full)
        if seq_dim is None:
            return (rope_obj, False)
        return (_compress_sequence_along_dim(rope_obj, seq_dim, gather_plan), True)

    return (rope_obj, False)


def _find_rope_seq_dim(t: Any, n_full: int) -> Optional[int]:
    if torch is None or not isinstance(t, torch.Tensor) or t.ndim == 0:
        return None
    # Prefer exact match first
    for d in range(t.ndim):
        if int(t.shape[d]) == n_full:
            return d
    # Allow trailing reference/audio tokens on sequence axis (typically dim 1 or dim 2)
    for d in (1, 2, 0):
        if d < t.ndim and int(t.shape[d]) > n_full and int(t.shape[d]) <= (n_full * 4 + 2048):
            return d
    return None


def compress_video_tokens_hourglass(
    x_vid: Any,
    spatial_plan: Dict[str, Any],
    grid_t: int,
    rope_pe: Any = None,
) -> Dict[str, Any]:
    """
    Compresses video tokens [B, N_total, C] (where leading T*H*W tokens are video and any trailing
    tokens are reference/audio tokens left 100% untouched). Works for PyTorch tensors and pure-Python
    nested lists (for dependency-free unit tests).
    """
    gather_plan = build_temporal_gather_indices(spatial_plan, grid_t)
    n_full = int(gather_plan['full_video_tokens'])

    if torch is not None and isinstance(x_vid, torch.Tensor):
        if x_vid.ndim != 3 or int(x_vid.shape[1]) < n_full:
            return {'applied': False, 'x_compressed': x_vid, 'rope_compressed': rope_pe, 'gather_plan': gather_plan}
        x_comp = _compress_sequence_along_dim(x_vid, 1, gather_plan)
        rope_comp, rope_aligned = align_rope_embeddings_hourglass(rope_pe, gather_plan)
        return {
            'applied': True,
            'x_compressed': x_comp,
            'rope_compressed': rope_comp,
            'rope_aligned': rope_aligned,
            'gather_plan': gather_plan,
        }

    # Pure-Python nested list fallback [B][N][C] for deterministic verification without torch
    if isinstance(x_vid, list) and len(x_vid) > 0 and isinstance(x_vid[0], list) and len(x_vid[0]) >= n_full:
        out_batches = []
        for batch in x_vid:
            comp_seq = []
            for idx in gather_plan['unmerged_flat']:
                comp_seq.append(list(batch[idx]))
            for i00, i01, i10, i11 in zip(gather_plan['q0'], gather_plan['q1'], gather_plan['q2'], gather_plan['q3']):
                c_dim = len(batch[i00])
                comp_seq.append([
                    0.25 * (batch[i00][c] + batch[i01][c] + batch[i10][c] + batch[i11][c])
                    for c in range(c_dim)
                ])
            if len(batch) > n_full:
                for tail_i in range(n_full, len(batch)):
                    comp_seq.append(list(batch[tail_i]))
            out_batches.append(comp_seq)
        return {
            'applied': True,
            'x_compressed': out_batches,
            'rope_compressed': rope_pe,
            'rope_aligned': False,
            'gather_plan': gather_plan,
        }

    return {'applied': False, 'x_compressed': x_vid, 'rope_compressed': rope_pe, 'gather_plan': gather_plan}


def unpool_video_tokens_residual(
    y_waist: Any,
    x_pre_waist: Any,
    x_pooled_entry: Any,
    gather_plan: Dict[str, Any],
) -> Any:
    """
    Residual delta-preserving unpooling:
      X_out = X_pre_waist + Unpool(Y_waist - X_pooled_entry)
    Guarantees exact identity (X_out == X_pre_waist) when Y_waist == X_pooled_entry, preserving
    crisp edges/textures from first_blocks while injecting global waist motion/lighting deltas.
    """
    n_full = int(gather_plan['full_video_tokens'])
    n_unm = int(gather_plan['unmerged_count'])
    n_mrg = int(gather_plan['merged_count'])
    n_comp_vid = n_unm + n_mrg

    if torch is not None and isinstance(y_waist, torch.Tensor) and isinstance(x_pre_waist, torch.Tensor):
        delta = (y_waist - x_pooled_entry).to(dtype=x_pre_waist.dtype)
        out = x_pre_waist.clone()
        dev = out.device

        if n_unm > 0:
            unm_idx = torch.tensor(gather_plan['unmerged_flat'], dtype=torch.long, device=dev)
            out.index_add_(1, unm_idx, delta[:, :n_unm, :])
        if n_mrg > 0:
            m_delta = delta[:, n_unm:n_comp_vid, :]
            for q_key in ('q0', 'q1', 'q2', 'q3'):
                q_idx = torch.tensor(gather_plan[q_key], dtype=torch.long, device=dev)
                out.index_add_(1, q_idx, m_delta)
        if int(x_pre_waist.shape[1]) > n_full and int(y_waist.shape[1]) > n_comp_vid:
            tail_len = min(int(x_pre_waist.shape[1]) - n_full, int(y_waist.shape[1]) - n_comp_vid)
            out[:, n_full:n_full + tail_len, :] = y_waist[:, n_comp_vid:n_comp_vid + tail_len, :].to(dtype=out.dtype)
        return out

    # Pure-Python nested list fallback [B][N][C]
    if isinstance(y_waist, list) and isinstance(x_pre_waist, list) and isinstance(x_pooled_entry, list):
        out_batches = []
        for b_idx in range(len(x_pre_waist)):
            pre_b = x_pre_waist[b_idx]
            y_b = y_waist[b_idx]
            p_b = x_pooled_entry[b_idx]
            out_b = [list(tok) for tok in pre_b]
            for pos, orig_idx in enumerate(gather_plan['unmerged_flat']):
                c_dim = len(out_b[orig_idx])
                for c in range(c_dim):
                    out_b[orig_idx][c] += (y_b[pos][c] - p_b[pos][c])
            for m_pos in range(n_mrg):
                src_pos = n_unm + m_pos
                c_dim = len(y_b[src_pos])
                d_vec = [y_b[src_pos][c] - p_b[src_pos][c] for c in range(c_dim)]
                for q_key in ('q0', 'q1', 'q2', 'q3'):
                    dst_idx = gather_plan[q_key][m_pos]
                    for c in range(c_dim):
                        out_b[dst_idx][c] += d_vec[c]
            if len(pre_b) > n_full and len(y_b) > n_comp_vid:
                tail_len = min(len(pre_b) - n_full, len(y_b) - n_comp_vid)
                for k in range(tail_len):
                    out_b[n_full + k] = list(y_b[n_comp_vid + k])
            out_batches.append(out_b)
        return out_batches

    return y_waist


def _resolve_dit_blocks_multi_arch(model_or_patcher: Any) -> Tuple[Any, List[Any]]:
    """Resolves diffusion_model and transformer block list for MiniMax-H3, Wan 2.2/2.1, and LTX-2.3."""
    if model_or_patcher is None:
        return (None, [])
    inner_m = getattr(model_or_patcher, 'model', None)
    diff_m = getattr(inner_m, 'diffusion_model', None) if inner_m is not None else None
    if diff_m is None:
        diff_m = getattr(model_or_patcher, 'diffusion_model', None)
    if diff_m is None and any(
        hasattr(model_or_patcher, attr)
        for attr in ('blocks', 'transformer_blocks', 'joint_blocks', 'double_blocks', 'single_blocks')
    ):
        diff_m = model_or_patcher
    if diff_m is None:
        return (None, [])
    for blk_attr in ('blocks', 'transformer_blocks', 'joint_blocks', 'double_blocks'):
        cand = getattr(diff_m, blk_attr, None)
        if cand is not None and hasattr(cand, '__len__') and hasattr(cand, '__getitem__'):
            try:
                blks = [cand[i] for i in range(len(cand))]
                if len(blks) > 0:
                    return (diff_m, blks)
            except Exception:
                continue
    return (diff_m, [])


def _compute_latent_salience_2d(x_vid_3d: Any, grid_t: int, grid_h: int, grid_w: int) -> Optional[Any]:
    """Computes lightweight high-frequency spatial energy map (grid_h, grid_w) directly from video tokens."""
    if torch is None or not isinstance(x_vid_3d, torch.Tensor) or x_vid_3d.ndim != 3:
        return None
    n_full = int(grid_t) * int(grid_h) * int(grid_w)
    if int(x_vid_3d.shape[1]) < n_full or grid_h < 4 or grid_w < 4:
        return None
    try:
        with torch.no_grad():
            vid = x_vid_3d[0, :n_full, :].detach().float().reshape(grid_t, grid_h, grid_w, -1)
            # Spatial gradient magnitude averaged over time & channels highlights faces, text, and sharp motion edges
            spatial_mean = vid.mean(dim=0)  # [H, W, C]
            dy = torch.zeros_like(spatial_mean)
            dx = torch.zeros_like(spatial_mean)
            dy[1:, :, :] = (spatial_mean[1:, :, :] - spatial_mean[:-1, :, :]).abs()
            dx[:, 1:, :] = (spatial_mean[:, 1:, :] - spatial_mean[:, :-1, :]).abs()
            sal = (dy + dx).mean(dim=-1)  # [H, W]
            s_max = float(sal.max().item())
            if s_max <= 1e-06:
                return None
            return (sal / s_max).clamp(0.0, 1.0)
    except Exception:
        return None


def _extract_rope_from_block_call(args: tuple, kwargs: dict, n_full: int) -> Tuple[Optional[str], Any]:
    """Locates RoPE/position embedding argument in DiT block forward(*args, **kwargs)."""
    for key in ('pe', 'freqs', 'rope', 'rotary_emb', 'image_rotary_emb', 'freqs_cis', 'video_pe'):
        if key in kwargs and kwargs[key] is not None:
            return (f'kw:{key}', kwargs[key])
    for idx in range(1, len(args)):
        val = args[idx]
        if isinstance(val, torch.Tensor) and _find_rope_seq_dim(val, n_full) is not None:
            return (f'arg:{idx}', val)
        if isinstance(val, (tuple, list)) and len(val) == 2 and isinstance(val[0], torch.Tensor) and isinstance(val[1], torch.Tensor):
            if _find_rope_seq_dim(val[0], n_full) is not None:
                return (f'arg:{idx}', val)
    return (None, None)


def _replace_rope_in_block_call(args: tuple, kwargs: dict, locator: Optional[str], new_val: Any) -> Tuple[tuple, dict]:
    if not locator:
        return (args, kwargs)
    if locator.startswith('kw:'):
        key = locator[3:]
        new_kw = dict(kwargs)
        new_kw[key] = new_val
        return (args, new_kw)
    if locator.startswith('arg:'):
        idx = int(locator[4:])
        arg_list = list(args)
        if 0 <= idx < len(arg_list):
            arg_list[idx] = new_val
        return (tuple(arg_list), kwargs)
    return (args, kwargs)


def attach_adaptive_token_hourglass_wrapper(
    model: Any,
    token_hourglass_mode: str = TOKEN_HOURGLASS_MODES[0],
    face_protection_ratio: float = 0.20,
    video_arch: str = 'minimax_h3',
    latent_t: int = 1,
    latent_h: int = 0,
    latent_w: int = 0,
    pixel_w: int = 0,
    pixel_h: int = 0,
    anatomical_zones: Optional[Dict[str, Any]] = None,
    refpack_active: bool = False,
    is_vocal_or_lipsync_active: bool = False,
    ez17_pass_hint: str = '',
    step_progress_fn: Optional[Callable[[], float]] = None,
    is_aimdo_active: bool = False,
    total_steps: int = 0,
) -> Tuple[Any, Dict[str, Any]]:
    """
    Attaches Clean-Room Adaptive Token Hourglass hooks around the middle waist blocks of a DiT model.
    Returns (model, telemetry_dict) where telemetry_dict['cleanup']() unconditionally restores all
    original block forward methods. Always fail-open on AIMDO or incompatible custom block signatures.
    """
    diff_m, blocks = _resolve_dit_blocks_multi_arch(model)
    cfg = resolve_effective_hourglass_config(
        mode=token_hourglass_mode,
        face_protection_ratio=face_protection_ratio,
        video_arch=video_arch,
        latent_t=latent_t,
        latent_h=latent_h,
        latent_w=latent_w,
        num_blocks=len(blocks),
        is_vocal_or_lipsync_active=is_vocal_or_lipsync_active,
        ez17_pass_hint=ez17_pass_hint,
        pixel_w=pixel_w,
        pixel_h=pixel_h,
        total_steps=int(total_steps or 0),
    )

    telemetry: Dict[str, Any] = {
        'enabled': False,
        'config': cfg,
        'waist_passes': 0,
        'tail_fullres_passes': 0,
        'bypassed_passes': 0,
        'rope_guard_bypasses': 0,
        'token_reduction_pct': 0.0,
        'protected_token_pct': 0.0,
        'has_anatomy_mask_signal': False,
        'sparse_attn_stacked': False,
        'cleanup': lambda: None,
    }

    if not cfg['enabled'] or len(blocks) == 0 or torch is None:
        return (model, telemetry)

    if bool(is_aimdo_active):
        cfg['enabled'] = False
        cfg['reason'] = 'aimdo_malloc_graph_guard_bypass'
        return (model, telemetry)

    waist_start = int(cfg['waist_start'])
    waist_end = int(cfg['waist_end'])
    if waist_start < 0 or waist_end > len(blocks) or (waist_end - waist_start) < 4:
        return (model, telemetry)

    # Detect whether ComfyUI Block Sparse Attention or SpargeAttn is active on model_options
    m_opts = getattr(model, 'model_options', None)
    if isinstance(m_opts, dict):
        tr_opts = m_opts.get('transformer_options') if isinstance(m_opts.get('transformer_options'), dict) else {}
        telemetry['sparse_attn_stacked'] = bool(
            tr_opts.get('block_sparse_attention')
            or tr_opts.get('sparse_attention')
            or any('sparse' in str(k).lower() for k in tr_opts.keys())
        )

    # Precompute static spatial plan using EZ [09] / RefPack masks (re-refined once on first pass with salience if needed)
    base_plan = build_hourglass_spatial_plan(
        grid_h=int(cfg['latent_h']),
        grid_w=int(cfg['latent_w']),
        face_protection_ratio=float(cfg['face_protection_ratio']),
        anatomical_zones=anatomical_zones,
        refpack_active=bool(refpack_active),
        token_salience_2d=None,
        is_vocal_or_lipsync_active=bool(is_vocal_or_lipsync_active),
    )
    telemetry['token_reduction_pct'] = float(base_plan['token_reduction_pct'])
    telemetry['protected_token_pct'] = float(base_plan['protected_token_pct'])
    telemetry['has_anatomy_mask_signal'] = bool(base_plan['has_anatomy_mask_signal'])

    orig_forwards: Dict[int, Any] = {}
    waist_state: Dict[str, Any] = {
        'active': False,
        'x_pre_waist': None,
        'x_pooled_entry': None,
        'gather_plan': None,
        'rope_locator': None,
        'rope_compressed': None,
        'orig_rope': None,
        'cached_plan': base_plan,
        'salience_calibrated': bool(base_plan['has_anatomy_mask_signal']),
        'video_in_tuple': False,
    }

    def _current_step_progress() -> float:
        if callable(step_progress_fn):
            try:
                return float(step_progress_fn())
            except Exception:
                return 0.0
        return 0.0

    def _unpack_block_vid_input(first_arg: Any) -> Tuple[Any, bool, Optional[Tuple[Any, ...]]]:
        """Handles both standard video tensor [B, N, C] and joint AV tuple (vid, aud, ...)."""
        if isinstance(first_arg, torch.Tensor):
            return (first_arg, False, None)
        if isinstance(first_arg, (tuple, list)) and len(first_arg) >= 1 and isinstance(first_arg[0], torch.Tensor):
            return (first_arg[0], True, tuple(first_arg))
        return (None, False, None)

    def _repack_block_vid_output(raw_out: Any, new_vid: Any, orig_tuple: Optional[Tuple[Any, ...]]) -> Any:
        if orig_tuple is None:
            return new_vid
        if isinstance(raw_out, tuple):
            return (new_vid,) + raw_out[1:]
        if isinstance(raw_out, list):
            return [new_vid] + raw_out[1:]
        return new_vid

    def _make_waist_entry_wrapper(blk_idx: int, orig_fn: Callable):
        def _wrapped_entry(*args, **kwargs):
            # Step-scheduled full-resolution tail cutoff (Balanced / High-Res Auto)
            prog = _current_step_progress()
            if prog >= float(cfg['step_cutoff_progress']):
                waist_state['active'] = False
                telemetry['tail_fullres_passes'] = int(telemetry['tail_fullres_passes']) + 1
                return orig_fn(*args, **kwargs)

            if len(args) == 0:
                waist_state['active'] = False
                telemetry['bypassed_passes'] = int(telemetry['bypassed_passes']) + 1
                return orig_fn(*args, **kwargs)

            vid_in, is_tuple_in, orig_tup = _unpack_block_vid_input(args[0])
            if not isinstance(vid_in, torch.Tensor) or vid_in.ndim != 3:
                waist_state['active'] = False
                telemetry['bypassed_passes'] = int(telemetry['bypassed_passes']) + 1
                return orig_fn(*args, **kwargs)

            gt = int(cfg['latent_t'])
            gh = int(cfg['latent_h'])
            gw = int(cfg['latent_w'])
            n_expected = gt * gh * gw
            if int(vid_in.shape[1]) < n_expected:
                # Fail-open if model uses a different spatial/temporal patchify stride than latent dims
                waist_state['active'] = False
                telemetry['bypassed_passes'] = int(telemetry['bypassed_passes']) + 1
                return orig_fn(*args, **kwargs)

            # One-shot salience calibration when no explicit EZ [09] mask was wired
            plan = waist_state['cached_plan']
            if not waist_state['salience_calibrated']:
                sal = _compute_latent_salience_2d(vid_in, gt, gh, gw)
                if sal is not None:
                    plan = build_hourglass_spatial_plan(
                        grid_h=gh,
                        grid_w=gw,
                        face_protection_ratio=float(cfg['face_protection_ratio']),
                        anatomical_zones=anatomical_zones,
                        refpack_active=bool(refpack_active),
                        token_salience_2d=sal,
                        is_vocal_or_lipsync_active=bool(is_vocal_or_lipsync_active),
                    )
                    waist_state['cached_plan'] = plan
                    telemetry['token_reduction_pct'] = float(plan['token_reduction_pct'])
                    telemetry['protected_token_pct'] = float(plan['protected_token_pct'])
                waist_state['salience_calibrated'] = True

            rope_loc, rope_val = _extract_rope_from_block_call(args, kwargs, n_expected)
            has_extra_block_args = (len(args) > 1) or bool(kwargs)
            # Strict RoPE Integrity Guard: if the DiT block receives positional/RoPE inputs
            # that we cannot locate cleanly, fail open instead of feeding mismatched shapes.
            if has_extra_block_args and rope_loc is None:
                waist_state['active'] = False
                telemetry['bypassed_passes'] = int(telemetry['bypassed_passes']) + 1
                telemetry['rope_guard_bypasses'] = int(telemetry.get('rope_guard_bypasses', 0)) + 1
                return orig_fn(*args, **kwargs)
            comp = compress_video_tokens_hourglass(vid_in, plan, gt, rope_pe=rope_val)
            if not comp.get('applied', False) or (rope_val is not None and not comp.get('rope_aligned', False)):
                waist_state['active'] = False
                telemetry['bypassed_passes'] = int(telemetry['bypassed_passes']) + 1
                if rope_val is not None and not comp.get('rope_aligned', False):
                    telemetry['rope_guard_bypasses'] = int(telemetry.get('rope_guard_bypasses', 0)) + 1
                return orig_fn(*args, **kwargs)

            x_comp = comp['x_compressed']
            rope_comp = comp['rope_compressed']
            waist_state['active'] = True
            waist_state['x_pre_waist'] = vid_in
            waist_state['x_pooled_entry'] = x_comp
            waist_state['gather_plan'] = comp['gather_plan']
            waist_state['rope_locator'] = rope_loc if comp.get('rope_aligned') else None
            waist_state['rope_compressed'] = rope_comp if comp.get('rope_aligned') else None
            waist_state['orig_rope'] = rope_val
            waist_state['video_in_tuple'] = is_tuple_in

            new_first = _repack_block_vid_output(args[0], x_comp, orig_tup)
            new_args = (new_first,) + args[1:]
            new_args, new_kwargs = _replace_rope_in_block_call(
                new_args, kwargs, waist_state['rope_locator'], waist_state['rope_compressed']
            )
            if isinstance(m_opts, dict) and isinstance(m_opts.get('transformer_options'), dict):
                m_opts['transformer_options']['ez_hourglass_active'] = True
                m_opts['transformer_options']['ez_hourglass_seq_len'] = int(x_comp.shape[1])

            telemetry['waist_passes'] = int(telemetry['waist_passes']) + 1
            return orig_fn(*new_args, **new_kwargs)

        return _wrapped_entry

    def _make_waist_mid_wrapper(blk_idx: int, orig_fn: Callable):
        def _wrapped_mid(*args, **kwargs):
            if not waist_state['active']:
                return orig_fn(*args, **kwargs)
            new_args, new_kwargs = _replace_rope_in_block_call(
                args, kwargs, waist_state['rope_locator'], waist_state['rope_compressed']
            )
            return orig_fn(*new_args, **new_kwargs)

        return _wrapped_mid

    def _make_waist_exit_wrapper(blk_idx: int, orig_fn: Callable):
        def _wrapped_exit(*args, **kwargs):
            if not waist_state['active']:
                return orig_fn(*args, **kwargs)
            try:
                new_args, new_kwargs = _replace_rope_in_block_call(
                    args, kwargs, waist_state['rope_locator'], waist_state['rope_compressed']
                )
                raw_out = orig_fn(*new_args, **new_kwargs)
                vid_out, is_tup_out, out_tup = _unpack_block_vid_input(raw_out)
                if isinstance(vid_out, torch.Tensor) and waist_state['x_pre_waist'] is not None:
                    restored = unpool_video_tokens_residual(
                        y_waist=vid_out,
                        x_pre_waist=waist_state['x_pre_waist'],
                        x_pooled_entry=waist_state['x_pooled_entry'],
                        gather_plan=waist_state['gather_plan'],
                    )
                    return _repack_block_vid_output(raw_out, restored, out_tup if is_tup_out else None)
                return raw_out
            finally:
                waist_state['active'] = False
                waist_state['x_pre_waist'] = None
                waist_state['x_pooled_entry'] = None
                waist_state['gather_plan'] = None
                waist_state['rope_compressed'] = None
                waist_state['orig_rope'] = None
                if isinstance(m_opts, dict) and isinstance(m_opts.get('transformer_options'), dict):
                    m_opts['transformer_options']['ez_hourglass_active'] = False
                    m_opts['transformer_options'].pop('ez_hourglass_seq_len', None)

        return _wrapped_exit

    # Install hooks strictly over [waist_start .. waist_end - 1]
    for b_idx in range(waist_start, waist_end):
        blk = blocks[b_idx]
        orig_fwd = getattr(blk, 'forward', None)
        if not callable(orig_fwd):
            continue
        orig_forwards[b_idx] = orig_fwd
        if b_idx == waist_start:
            blk.forward = _make_waist_entry_wrapper(b_idx, orig_fwd)
        elif b_idx == (waist_end - 1):
            blk.forward = _make_waist_exit_wrapper(b_idx, orig_fwd)
        else:
            blk.forward = _make_waist_mid_wrapper(b_idx, orig_fwd)

    def _cleanup_hourglass_hooks():
        waist_state['active'] = False
        waist_state['x_pre_waist'] = None
        waist_state['x_pooled_entry'] = None
        waist_state['gather_plan'] = None
        for b_idx, orig_fwd in list(orig_forwards.items()):
            try:
                blocks[b_idx].forward = orig_fwd
            except Exception:
                pass
        orig_forwards.clear()
        if isinstance(m_opts, dict) and isinstance(m_opts.get('transformer_options'), dict):
            m_opts['transformer_options'].pop('ez_hourglass_active', None)
            m_opts['transformer_options'].pop('ez_hourglass_seq_len', None)

    telemetry['enabled'] = len(orig_forwards) >= 4
    telemetry['cleanup'] = _cleanup_hourglass_hooks
    return (model, telemetry)


def format_hourglass_ticket_badge(telemetry: Optional[Dict[str, Any]]) -> str:
    """Formats a compact, human-readable render ticket tag describing Hourglass activity."""
    if not isinstance(telemetry, dict):
        return ''
    cfg = telemetry.get('config') if isinstance(telemetry.get('config'), dict) else {}
    if not telemetry.get('enabled'):
        reason = str(cfg.get('reason', '') or '')
        if reason == 'ez17_master_finish_native_fidelity':
            return 'HOURGLASS_OFF_EZ17_MASTER'
        return ''
    arch = str(cfg.get('video_arch', 'h3')).upper()
    red = float(telemetry.get('token_reduction_pct', 0.0) or 0.0)
    prot = float(telemetry.get('protected_token_pct', 0.0) or 0.0)
    tail_n = int(telemetry.get('tail_fullres_passes', 0) or 0)
    sp_tag = '+SPARSE' if telemetry.get('sparse_attn_stacked') else ''
    return f'HOURGLASS_{arch}_RED{int(round(red))}PCT_FACE{int(round(prot))}PCT_TAIL{tail_n}{sp_tag}'


__all__ = [
    'TOKEN_HOURGLASS_MODES',
    'SUPPORTED_HOURGLASS_ARCHES',
    'normalize_hourglass_video_arch',
    'compute_arch_waist_block_bounds',
    'resolve_effective_hourglass_config',
    'build_hourglass_spatial_plan',
    'build_temporal_gather_indices',
    'align_rope_embeddings_hourglass',
    'compress_video_tokens_hourglass',
    'unpool_video_tokens_residual',
    'attach_adaptive_token_hourglass_wrapper',
    'format_hourglass_ticket_badge',
]
