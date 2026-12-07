# -*- coding: utf-8 -*-
import torch
from ..EZ_ENGINES.engine_ez_11_cinematrix_studio_note import (
    NOTE_TOPIC_PRESETS,
    NOTE_LOCALE_CHOICES,
)
from ..EZ_ADAPTERS.adapter_ez_11_cinematrix_studio_note import EzCinematrixStudioNoteAdapter


class EZCinematrixStudioNoteAndGuide:
    """📝 [ZONE 11] Interactive Localized Markdown Note, How-To Flowchart, Model/LoRA & 4x+1x Upscale Handbook."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "topic_preset": (NOTE_TOPIC_PRESETS, {"default": NOTE_TOPIC_PRESETS[0]}),
                "note_locale": (NOTE_LOCALE_CHOICES, {"default": NOTE_LOCALE_CHOICES[0]}),
                "custom_notes": (
                    "STRING",
                    {
                        "default": (
                            "🎬 Studio Notes / PRO v3.10.0 Tips & Tricks (v49 3D Pose-Bridge & Universal Spatial Affordance, v47/v48 Slot [5] Event-to-Prompt + Timed Entry, v45 SeedVR2 & v44 1-Pass Lip-Sync):\n"
                            "- NEW (v47-v49)! 💡 Slot [5] Reference Video Tips ([13] ➔ [02]/[06]/[07]): Choose 'VLM_Action_And_Event_To_Prompt_Only' (0% pixel bleed), 'Hybrid_VLM_Event_Prompt', or 'Latent_3DVAE_Motion_Capture' in EZ [13]. Control exact event entry with 'slot5_timeline_entry_sec' (e.g. 10.0s mid-song/dialogue!), with automatic 3D Pose-Bridge, Smooth Center-of-Mass camera tracking, and universal surface physics.\n"
                            "- NEW (v45)! 🧬 SeedVR2 Temporal Video Diffusion Upscaler in [08] (4n+1 before RIFE 2x) + hardware-optimal auto-download & strict Safetensors > GGUF priority in [10]/[08], plus sovereign EZ [01] T2I vs I2I/I2V authority.\n"
                            "- NEW (v44 & v42)! 👄 Unbroken 1-Pass MiniMax H3 Joint AV Lip-Sync ([07]/[02]/[06]/[12]) + 1-click '🎬 Build MV Prompt ➔ [02]' (Story-MV / Scene-MV with zero karaoke/TTS) & 0% Suno cache leak on Bypass (v40).\n"
                            "- SHIELD! 🛡️ v41 Pure Model Signal ([13]/[04]/[08] with enable_frequency_polish = false by default) + Local-First LoRA Shield in [03] & [05] (remote_hub_mode = local_priority, keep lora_X_audio_strength = 0.00 on visual merges)."
                        ),
                        "multiline": True,
                    },
                ),
            },
            "optional": {
                "cinematrix_bus": ("MINIMAX_GUIDE",),
            },
        }

    RETURN_TYPES = ("STRING", "MINIMAX_GUIDE")
    RETURN_NAMES = ("compiled_guide_text", "cinematrix_bus")
    FUNCTION = "run_studio_note"
    OUTPUT_NODE = True
    CATEGORY = "EZ_Cinematrix_Core/11_Studio_Note_Guide"

    @classmethod
    def VALIDATE_INPUTS(cls, **kwargs):
        return True

    @torch.inference_mode()
    def run_studio_note(
        self,
        topic_preset,
        note_locale="Auto (Follow Active UI Locale)",
        custom_notes="",
        cinematrix_bus=None,
    ):
        return EzCinematrixStudioNoteAdapter.execute_studio_note(
            topic_preset=topic_preset,
            note_locale=note_locale,
            custom_notes=custom_notes,
            cinematrix_bus=cinematrix_bus,
        )


NODE_SUITE_VERSION = 'v1.0 Freemium'
NODE_CLASS_MAPPINGS = {"EZCinematrixStudioNoteAndGuide": EZCinematrixStudioNoteAndGuide}
NODE_DISPLAY_NAME_MAPPINGS = {
    "EZCinematrixStudioNoteAndGuide": "📝 EZ [11] Cinematrix Studio Note, How-To & Model Guide — Freemium v1.0"
}
