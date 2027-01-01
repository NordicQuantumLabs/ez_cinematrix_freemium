# -*- coding: utf-8 -*-
"""
EZ [15] Cinematrix RefPack Builder Engine — PRO v3.5.
Encodes multi-slot visual references (character_1..3, outfit, location, item, style)
and optional voice audio into a single BExplains-compatible `.safetensors` RefPack
under `ComfyUI/models/refpacks/` with an automatic contact-sheet `.png` preview.
"""

import json
from typing import Any, Dict, List, Optional, Tuple

import torch

from .engine_ez_h3_refpack import (
    H3_REFPACK_STEP_CURVES,
    build_and_save_h3_refpack,
    render_refpack_preview_grid,
)


def execute_cinematrix_refpack_builder(
    vae,
    pack_name: str,
    prompt_hint: str = '',
    default_strength: float = 1.0,
    default_copies: int = 1,
    step_curve: str = 'constant',
    overwrite: bool = True,
    bexplains_references_ext: bool = False,
    audio_vae=None,
    character_1: Optional[torch.Tensor] = None,
    character_2: Optional[torch.Tensor] = None,
    character_3: Optional[torch.Tensor] = None,
    outfit: Optional[torch.Tensor] = None,
    location: Optional[torch.Tensor] = None,
    item: Optional[torch.Tensor] = None,
    style: Optional[torch.Tensor] = None,
    voice_audio: Any = None,
    models_root=None,
    cinematrix_bus: Optional[Dict[str, Any]] = None,
) -> Tuple[torch.Tensor, str, str, List[Dict[str, Any]]]:
    eff_char_1 = character_1
    if (eff_char_1 is None or not isinstance(eff_char_1, torch.Tensor) or eff_char_1.numel() == 0) and isinstance(cinematrix_bus, dict):
        # Auto-pick Slot 1 Hero Character from EZ [13] / EZ [01] via cinematrix_bus when character_1 is not wired
        has_any_other_slot = any(
            isinstance(t, torch.Tensor) and t.numel() > 0
            for t in (character_2, character_3, outfit, location, item, style)
        )
        if not has_any_other_slot:
            for bus_k in ('slot1_master_image', 'omni_master_image', 'master_composite_image', 'slot2_person_image', 'source_image'):
                cand_t = cinematrix_bus.get(bus_k)
                if isinstance(cand_t, torch.Tensor) and cand_t.numel() > 0:
                    eff_char_1 = cand_t[:1]
                    break

    slots: List[Dict[str, Any]] = []
    ordered_inputs = (
        ('character', 'character_1', eff_char_1),
        ('character', 'character_2', character_2),
        ('character', 'character_3', character_3),
        ('outfit', 'outfit', outfit),
        ('location', 'location', location),
        ('item', 'item', item),
        ('style', 'style', style),
    )
    for role, label, img_t in ordered_inputs:
        if isinstance(img_t, torch.Tensor) and img_t.numel() > 0:
            slots.append({'role': role, 'label': label, 'image': img_t})

    from .engine_ez_h3_refpack import is_bgm_or_non_voice_audio_input
    is_bgm_v15, bgm_reason_v15 = is_bgm_or_non_voice_audio_input(voice_audio)
    clean_voice_audio = None if is_bgm_v15 else voice_audio

    res = build_and_save_h3_refpack(
        vae=vae,
        pack_name=pack_name,
        slots=slots,
        prompt_hint=prompt_hint,
        default_strength=default_strength,
        default_copies=default_copies,
        step_curve=step_curve,
        overwrite=bool(overwrite),
        audio_vae=audio_vae,
        voice_audio=clean_voice_audio,
        arch='minimax_h3',
        models_root=models_root,
        bexplains_suffix=bool(bexplains_references_ext),
    )

    preview_img = res.get('preview_image')
    if not isinstance(preview_img, torch.Tensor) or preview_img.numel() == 0:
        preview_img = render_refpack_preview_grid(
            [(s['label'], s['image']) for s in slots],
            pack_name=str(pack_name or 'RefPack'),
            has_audio=bool(res.get('has_audio', False)),
        )
    if is_bgm_v15:
        res['voice_guard_warning'] = f'Ignored non-voice BGM input on voice_audio: {bgm_reason_v15}'

    summary_payload = {
        'saved': bool(res.get('saved', False)),
        'error': str(res.get('error', '')),
        'path': str(res.get('path', '')),
        'filename': str(res.get('filename', '')),
        'preview_path': str(res.get('preview_path', '')),
        'format': 'bexplains.refpack',
        'roles': list(res.get('roles') or []),
        'has_audio': bool(res.get('has_audio', False)),
        'slot_count': len(res.get('entries') or []),
        'entries': [
            {
                'key': e.get('key'),
                'role': e.get('role'),
                'kind': e.get('kind'),
                'slot_label': e.get('slot_label'),
                'latent_shape': e.get('latent_shape'),
            }
            for e in (res.get('entries') or [])
        ],
        'prompt_hint': str(prompt_hint or '').strip(),
        'default_strength': float(default_strength if default_strength is not None else 1.0),
        'default_copies': int(default_copies or 1),
        'step_curve': str(step_curve or 'constant'),
    }

    ui_images: List[Dict[str, Any]] = []
    try:
        import folder_paths
        from pathlib import Path
        from datetime import datetime
        from PIL import Image
        import numpy as np

        temp_dir = Path(folder_paths.get_temp_directory())
        temp_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime('%Y%m%d_%H%M%S')
        fname = f'EZ_RefPack_Preview_{ts}.png'
        arr = np.clip(preview_img[0, ..., :3].detach().cpu().float().numpy() * 255.0, 0, 255).astype(np.uint8)
        Image.fromarray(arr).save(str(temp_dir / fname))
        ui_images.append({'filename': fname, 'subfolder': '', 'type': 'temp'})
    except Exception:
        pass

    return preview_img, str(res.get('path', '')), json.dumps(summary_payload, indent=2), ui_images


__all__ = [
    'H3_REFPACK_STEP_CURVES',
    'execute_cinematrix_refpack_builder',
]
