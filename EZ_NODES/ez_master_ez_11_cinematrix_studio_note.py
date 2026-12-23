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
                            "🎬 Studio Notes / v3.10.20 & Open-Core v1.5.21 Tips & Tricks:\n"
                            "- NEW! 🎥 EZ [16] Scene Coverage & 40 Hz Sound Pack Lip-Sync Re-Voicing: Generate multi-angle shots (Close-Up, OTS, Low/High Hero) and 1-pass voice timbre swaps with dynamic VRAM budgeting.\n"
                            "- 🔁 Simultaneous H3 Dialogue + -24.0 dB BGM Loop & Synced A/V Fade-Out ([02]/[12] ➔ [08]): Pick 'sfx_speech_and_bgm_underlay' in [02] + load a short (e.g. 15s) clip in [12] ('Local Audio File' + 'Cinematic_Story_Soundtrack' + 'Sync Audio Slice to Timeline [02]') for 0.75s cosine-crossfade looping at a static -24.0 dB cinema bed ('bgm_underlay_volume_db', zero pumping) under H3 speech; write 'fades out' / 'fade to black' in the final shot for synced video + audio fade-out.\n"
                            "- 🎭 Continuous Monologues, Somber Guard & Voice LoRA ([02]/[05]/[06]): Use 'continuous_one_shot' to avoid '[SCENE CUT]' jump-cuts across shot sizes; omit 'smile'/'half-smile'/'coughs' in sad scenes ('somber_anti_laugh_guard' active); set custom Voice LoRAs (~7-8 epochs) to Audio=1.00, Video=0.00 in [05] (keep visual merges at Audio=0.00, local_priority).\n"
                            "- 💡 Slot [5] Video ([13]) & SeedVR2 ([08]): Pick 'VLM_Action_And_Event_To_Prompt_Only' (0% pixel bleed) + 'slot5_timeline_entry_sec' & 3D Pose-Bridge; run SeedVR2 (4n+1 before RIFE 2x, Safetensors > GGUF, enable_frequency_polish = false default)."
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
