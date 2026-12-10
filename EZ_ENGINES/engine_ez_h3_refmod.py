# -*- coding: utf-8 -*-
"""
EZ Cinematrix Suite — MiniMax-H3 RefMod / RefPack Unified Compatibility Engine.

Delegates all core functionality to `engine_ez_h3_refpack.py` (BExplains-compatible
multi-slot RefPacks in `models/refpacks/` with automatic legacy read fallback from
`models/refmods/`) while keeping 100% backwards-compatible function signatures for
legacy RefMod callers and saved workflows.
"""

from pathlib import Path

import torch

from .engine_ez_h3_refpack import (
    H3_REFPACK_ROLE_FILTERS,
    H3_REFPACK_STEP_CURVES,
    REFPACK_FORMAT_ID,
    REFPACK_ROLES,
    apply_blur_strength_to_ref_latent,
    blend_refpack_latents_axis,
    build_and_save_h3_refpack,
    get_h3_legacy_refmods_dir,
    get_h3_refpacks_dir,
    inject_h3_refpacks_into_conditioning,
    list_h3_refpacks,
    load_h3_refpack,
    resolve_h3_refpack_bundle,
    sanitize_refpack_stem,
)

H3_REFMOD_STEP_CURVES = list(H3_REFPACK_STEP_CURVES)


def get_h3_refmods_dir(models_root=None) -> Path:
    return get_h3_legacy_refmods_dir(models_root=models_root, create=True)


def list_h3_refmods(include_none: bool = True, models_root=None) -> list:
    """
    Returns RefPacks (`models/refpacks/`) + legacy RefMods (`models/refmods/`)
    so both modern RefPacks and older saved RefMods appear seamlessly.
    """
    return list_h3_refpacks(
        include_none=include_none,
        models_root=models_root,
        include_legacy_refmods=True,
    )


def blend_h3_refmods_axis(lat_a: torch.Tensor, lat_b: torch.Tensor, axis_value: float = 0.0) -> torch.Tensor:
    return blend_refpack_latents_axis(lat_a, lat_b, axis_value=axis_value)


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
    Backwards-compatible saver: encodes a single reference image and saves it as a
    modern BExplains-compatible RefPack inside `models/refpacks/<save_name>.safetensors`
    with matching `<save_name>.png` thumbnail.
    """
    res = build_and_save_h3_refpack(
        vae=vae,
        pack_name=save_name,
        slots=[{'role': 'character', 'label': 'character_1', 'image': images_bhwc}],
        prompt_hint=prompt_hint,
        default_strength=default_strength,
        default_copies=default_copies,
        arch=arch,
        models_root=models_root,
    )
    if not res.get('saved'):
        return {'saved': False, 'path': '', 'latent': None, 'error': res.get('error', 'missing_inputs')}
    lats = res.get('latents') or []
    return {
        'saved': True,
        'path': res.get('path', ''),
        'filename': res.get('filename', ''),
        'preview_path': res.get('preview_path', ''),
        'latent': lats[0] if lats else None,
        'meta': res.get('meta', {}),
    }


def load_h3_refmod(
    file_choice: str,
    strength: float = 1.0,
    copies: int = 1,
    models_root=None,
    role_filter: str = 'ALL',
) -> dict:
    return load_h3_refpack(
        file_choice=file_choice,
        role_filter=role_filter,
        strength=strength,
        copies=copies,
        models_root=models_root,
    )


def resolve_h3_refmod_bundle(
    spec: dict,
    vae=None,
    source_images=None,
    models_root=None,
    arch: str = 'minimax_h3',
    audio_vae=None,
    voice_audio=None,
) -> dict:
    return resolve_h3_refpack_bundle(
        spec=spec,
        vae=vae,
        source_images=source_images,
        audio_vae=audio_vae,
        voice_audio=voice_audio,
        models_root=models_root,
        arch=arch,
    )


def inject_h3_refmods_into_conditioning(
    cond,
    ref_latents: list,
    step_curve: str = 'constant',
    is_video: bool = True,
    minimax_refs=None,
    audio_latent=None,
) -> list:
    return inject_h3_refpacks_into_conditioning(
        cond=cond,
        ref_latents=ref_latents,
        step_curve=step_curve,
        is_video=is_video,
        minimax_refs=minimax_refs,
        audio_latent=audio_latent,
    )


__all__ = [
    'H3_REFMOD_STEP_CURVES',
    'H3_REFPACK_ROLE_FILTERS',
    'H3_REFPACK_STEP_CURVES',
    'REFPACK_FORMAT_ID',
    'REFPACK_ROLES',
    'apply_blur_strength_to_ref_latent',
    'blend_h3_refmods_axis',
    'blend_refpack_latents_axis',
    'build_and_save_h3_refpack',
    'extract_and_save_h3_refmod',
    'get_h3_refmods_dir',
    'get_h3_refpacks_dir',
    'inject_h3_refmods_into_conditioning',
    'inject_h3_refpacks_into_conditioning',
    'list_h3_refmods',
    'list_h3_refpacks',
    'load_h3_refmod',
    'load_h3_refpack',
    'resolve_h3_refmod_bundle',
    'resolve_h3_refpack_bundle',
    'sanitize_refpack_stem',
]
