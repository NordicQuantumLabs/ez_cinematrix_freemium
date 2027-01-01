# -*- coding: utf-8 -*-
from ..EZ_ENGINES.engine_ez_15_cinematrix_refpack_builder import (
    H3_REFPACK_STEP_CURVES,
    execute_cinematrix_refpack_builder,
)


class EzCinematrixRefPackBuilderAdapter:
    """Adapter for EZ [15] Cinematrix RefPack Builder (BExplains-Compatible Multi-Slot Vault)."""

    @staticmethod
    def run_refpack_builder(
        vae,
        pack_name: str,
        prompt_hint: str = '',
        default_strength: float = 1.0,
        default_copies: int = 1,
        step_curve: str = 'constant',
        overwrite: bool = True,
        bexplains_references_ext: bool = False,
        audio_vae=None,
        character_1=None,
        character_2=None,
        character_3=None,
        outfit=None,
        location=None,
        item=None,
        style=None,
        voice_audio=None,
        cinematrix_bus=None,
    ):
        preview_img, saved_path, summary_json, ui_images = execute_cinematrix_refpack_builder(
            vae=vae,
            pack_name=pack_name,
            prompt_hint=prompt_hint,
            default_strength=default_strength,
            default_copies=default_copies,
            step_curve=step_curve,
            overwrite=overwrite,
            bexplains_references_ext=bexplains_references_ext,
            audio_vae=audio_vae,
            character_1=character_1,
            character_2=character_2,
            character_3=character_3,
            outfit=outfit,
            location=location,
            item=item,
            style=style,
            voice_audio=voice_audio,
            cinematrix_bus=cinematrix_bus,
        )
        out = {'result': (preview_img, saved_path, summary_json)}
        if ui_images:
            out['ui'] = {'images': ui_images}
        return out
