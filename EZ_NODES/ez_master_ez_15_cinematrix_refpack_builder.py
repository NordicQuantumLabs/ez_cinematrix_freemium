# -*- coding: utf-8 -*-
from ..EZ_ADAPTERS.adapter_ez_15_cinematrix_refpack_builder import (
    EzCinematrixRefPackBuilderAdapter,
    H3_REFPACK_STEP_CURVES,
)


class EZCinematrixRefPackBuilder:
    """EZ [15] Cinematrix RefPack Builder — Freemium v1.0.
    Encodes multi-slot visual references (up to 3 characters, outfit, location, item, style)
    and optional voice audio into a BExplains-compatible `.safetensors` RefPack inside
    `ComfyUI/models/refpacks/` with an automatic contact-sheet `.png` preview."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            'required': {
                'vae': ('VAE', {'tooltip': 'MiniMax-H3 (or compatible video/image) VAE used to encode all visual slots once into fp16 latents.'}),
                'pack_name': (
                    'STRING',
                    {
                        'default': 'my_character_pack',
                        'multiline': False,
                        'tooltip': 'Output RefPack filename (saved to ComfyUI/models/refpacks/<pack_name>.safetensors + <pack_name>.png).',
                    },
                ),
                'prompt_hint': (
                    'STRING',
                    {
                        'default': '',
                        'multiline': True,
                        'tooltip': 'Optional trigger/identity description saved in RefPack metadata and automatically prepended when loaded in EZ [13].',
                    },
                ),
                'default_strength': (
                    'FLOAT',
                    {
                        'default': 1.0,
                        'min': 0.0,
                        'max': 1.5,
                        'step': 0.05,
                        'tooltip': 'Default blur-based strength stored in pack metadata (0.0-1.5).',
                    },
                ),
                'default_copies': (
                    'INT',
                    {
                        'default': 1,
                        'min': 1,
                        'max': 4,
                        'step': 1,
                        'tooltip': 'Default attention-buffer copy count (1-4) stored in pack metadata.',
                    },
                ),
                'step_curve': (
                    H3_REFPACK_STEP_CURVES,
                    {
                        'default': 'constant',
                        'tooltip': 'Default timestep schedule stored in pack metadata.',
                    },
                ),
                'overwrite': (
                    'BOOLEAN',
                    {
                        'default': True,
                        'tooltip': 'When False, refuses to overwrite an existing RefPack with the same name.',
                    },
                ),
                'bexplains_references_ext': (
                    'BOOLEAN',
                    {
                        'default': False,
                        'tooltip': 'When True, saves using `.references.safetensors` filename convention matching BExplains/ComfyUI-RefPacks.',
                    },
                ),
            },
            'optional': {
                'audio_vae': ('VAE', {'tooltip': 'Optional MiniMax-H3 Audio VAE to encode voice_audio into the RefPack.'}),
                'character_1': ('IMAGE', {'tooltip': 'Primary character portrait/reference image (Subject 1).'}),
                'character_2': ('IMAGE', {'tooltip': 'Optional 2nd character reference image (Subject 2).'}),
                'character_3': ('IMAGE', {'tooltip': 'Optional 3rd character reference image (Subject 3).'}),
                'outfit': ('IMAGE', {'tooltip': 'Optional outfit / garment / armor reference image.'}),
                'location': ('IMAGE', {'tooltip': 'Optional environment / background / set location reference image.'}),
                'item': ('IMAGE', {'tooltip': 'Optional prop / weapon / object reference image.'}),
                'style': ('IMAGE', {'tooltip': 'Optional visual style / lighting / color grading reference image.'}),
                'voice_audio': ('AUDIO', {'tooltip': 'Optional voice reference audio encoded with audio_vae into the RefPack.'}),
                'cinematrix_bus': ('MINIMAX_GUIDE', {'tooltip': 'Optional EZ Cinematrix Bus: when character_1 and other visual slots are unwired, automatically pulls EZ [13] Slot 1 / EZ [01] source image as character_1.'}),
            },
        }

    RETURN_TYPES = ('IMAGE', 'STRING', 'STRING')
    RETURN_NAMES = ('preview_image', 'refpack_path', 'refpack_summary_json')
    FUNCTION = 'execute'
    OUTPUT_NODE = True
    CATEGORY = 'EZ_Cinematrix_Core/15_RefPack_Builder'

    def execute(
        self,
        vae,
        pack_name,
        prompt_hint='',
        default_strength=1.0,
        default_copies=1,
        step_curve='constant',
        overwrite=True,
        bexplains_references_ext=False,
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
        return EzCinematrixRefPackBuilderAdapter.run_refpack_builder(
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


NODE_SUITE_VERSION = 'v1.0 Freemium'
NODE_CLASS_MAPPINGS = {
    'EZCinematrixRefPackBuilder': EZCinematrixRefPackBuilder,
}
NODE_DISPLAY_NAME_MAPPINGS = {
    'EZCinematrixRefPackBuilder': '📦 EZ [15] Cinematrix RefPack Builder — Freemium v1.0',
}
