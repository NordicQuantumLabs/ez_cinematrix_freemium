# -*- coding: utf-8 -*-
"""
===============================================================================
📦 MODULE      : engine_ez_11_cinematrix_studio_note.py
🏛️ ARCHITECTURE: EZ Cinematrix Core — Localized Studio Note, How-To & Model Guide
⚡ LANGUAGES   : EN, SV, ZH, JA, ES, DE, FR
===============================================================================
"""

from pathlib import Path
import re
from typing import Dict, Any, Tuple
from .engine_ez_locales import load_project_locales_payload

NOTE_TOPIC_PRESETS = [
    "All Guides & Model Tips (Complete Studio Handbook [01]➔[15])",
    "1. How-To, 1-Click Auto-Wire & Wiring Guide ([01] ➔ [15])",
    "2. Suno [12], Lyrics-to-MV Storyboard (1-Click ➔ [02]), Whisper ASR & Bypass",
    "3. Model, PRISM SVD, Dialect Normalizer & LoRA Tips (Krea 2, Pony, Illustrious, MiniMax H3)",
    "4. Upscale, SeedVR2 Temporal Diffusion, 4x➔2x Supersampling, 1x Skin & RIFE IFNet",
    "5. Tips & Tricks: Slot [5] Event-to-Prompt, Timed Entry, 3D Pose-Bridge, Cuts & 3-Axis Director",
    "6. EZ [13] Omni-Reference 5-Slot Studio, Switchboard [14] & RefPack Builder [15]",
    "7. Basics — Beginner's Guide (ComfyUI, Models, LoRA/DoRA, PRISM Foundry & Resources)",
    "8. PRISM Merge Recipes (01–09), 7 EZ [05] LoRA Combos & Local-Priority Shield ([03]/[05]/[10])",
    "9. Custom Studio Notes Only (Custom Markdown)",
    "10. Version & Patch Changelog ([Major].[Minor].[Hotfix]-[Environment])",
]

NOTE_LOCALE_CHOICES = [
    "Auto (Follow Active UI Locale)",
    "EN — English",
    "SV — Svenska",
    "ZH — 中文 (简体)",
    "JA — 日本語",
    "ES — Español",
    "DE — Deutsch",
    "FR — Français",
]
NOTE_LOCALE_PRESETS = NOTE_LOCALE_CHOICES

STUDIO_GUIDE_CHAPTERS: Dict[str, Dict[str, str]] = {
    "SV": {
        "howto": (
            "### 🗺️ 1. HOW-TO, 1-KLICKS AUTO-WIRE, ÖPPEN PROMPT-INSPEKTION & KOPPLINGSGUIDE (`[01]` ➔ `[15]`)\n"
            "* **1-Klicks Auto-Wire (Alla 15 Noder)**: Högerklicka på valfri EZ-nod och välj **`⚡ Auto-Skapa & Koppla hela EZ Cinematrix-flödet (1-Klick)`**. Kopplar automatiskt alla noder i exakt rätt ordning:\n"
            "  * **Buss-kedja (`cinematrix_bus`)**: `[09] Anatomy Dock ➔ [10] Civitai ➔ [11] Studio Note ➔ [12] Suno Studio ➔ [13] Omni-Reference ➔ [01] Canvas Ingest ➔ [02] Qwen3-VL ➔ [03] Image LoRA ➔ [04] Krea 2 Sampler ➔ [05] Video LoRA ➔ [06] Director ➔ [07] Joint AV Sampler ➔ [08] Cinema Vault` (+ `[14] Switchboard` & `[15] RefPack Builder`).\n"
            "* **🔍 100 % Öppen Prompt-Inspektion & Extern `negative_prompts.txt` i Rotkatalogen (`EZ [02]`, `[03]`, `[04]`, `[06]`)**:\n"
            "  * Både `krea2_image_prompt`, `h3_video_timeline_prompt`, `image_negative_prompt` (Bild) och `video_negative_prompt` (Video) på **`EZ [02]`** är 100 % öppna `STRING`-utgångar som kan inspekteras direkt eller redigeras i nodens **NEGATIVE PROMPT & TIMELINE OVERRIDE HUD** (med separata flikar för Bild & Video).\n"
            "  * **Zero Hardcoding (`ez_cinematrix_core/negative_prompts.txt`)**: Alla automatiska negativa prompter läses **LIVE** från rotfilen **`negative_prompts.txt`** (7 redigerbara sektioner: `[IMAGE_NEGATIVE]`, `[VIDEO_NEGATIVE]`, `[ANATOMY_AND_SUBJECT_GUARDS]`, `[AUDIO_AND_CAMERA_GUARDS]`, `[STYLE_NEGATIVES]`, `[ARCH_NEGATIVES]`, `[DIRECTOR_OVERRIDES]`). Ingen omstart av ComfyUI krävs — lämnar du en nyckel tom stängs den av helt utan dolda hårdkodade reserver!\n"
            "  * **⚡ Valbar NAG (`enable_nag`, `nag_scale`, `nag_tau`, `nag_alpha` i `EZ [04]` & `EZ [07]`)**: Aktivera **Normalized Attention Guidance (NAG)** när du kör `CFG = 1.0` Turbo-modeller (Krea 2 Turbo / Flux / MiniMax H3 Turbo) så att dina separata bild- och video-negativa prompter styr skärpa, hudton och lemkontinuitet utan att bränna bilden.\n"
            "* **📐 Viktigt om `base_width`/`base_height` vs `final_width`/`final_height` (`[01]` ➔ `[04]` & `[06]`)**:\n"
            "  * **`base_width` & `base_height` (från `[01]`)**: Kopplas **endast** till **`EZ [03]`** och **`EZ [04]`** (Steg 1 bas-sampling innan 1.5x/2x latent uppskalning). De ska **ALDRIG** kopplas till `EZ [06] Video Director`!\n"
            "  * **`final_width` & `final_height` (från `[01]`)**: Kopplas till `final_width`/`final_height` på **`EZ [04]`** OCH till **`video_width`/`video_height` på `EZ [06] Video Director`** så att videomotorn alltid matchar den färdiga keyframens fulla upplösning.\n"
            "* **Hur `EZ [13] Omni-Reference` kopplas in**:\n"
            "  * **In i `[13]`**: Koppla `cinematrix_bus` från **`[12] Suno`** (eller `[11]` / `[10]`) in i `cinematrix_bus` på **`[13]`**.\n"
            "  * **Ut ur `[13]` (till `[01] Canvas Ingest`)**: Koppla `cinematrix_bus ➔ [01] cinematrix_bus`, samt `master_composite_image ➔ optional_image`, `person_reactor_image ➔ ref_image_2_person`, `clothing_ootd_image ➔ ref_image_3_clothing` och `background_depth_image ➔ ref_image_4_background`.\n"
            "* **Master Duration-Synk (`[12]` / `[02]` ➔ `[06]`)**: `master_duration` i **`EZ [02]`** styr automatiskt **`EZ [06]`** via `cinematrix_bus`, och synkar med **`EZ [12] Suno Studio`** enligt valt `duration_sync_mode`.\n"
            "* **🛡️ Local-First LoRA-Skydd & Live Header-Status (`EZ [03]`, `EZ [05]` & `EZ [10]`, `remote_hub_mode = local_priority`)**:\n"
            "  * Dina lokala modell- och LoRA-val i **`EZ [03]`** och **`EZ [05]`** vinner nu **alltid per slot** som standard (`🛡️ LOKALA VAL VINNER`). Kvarlämnade LoRAs i **`EZ [10]`** (`⚡ HUB SÄNDER` / `💤 HUB PASSIV`) kan aldrig längre skriva över aktiva slots i smyg via bussen; de fyller endast i `None`-platser om du inte själv slår om `remote_hub_mode` till `hub_override` (`⚠️ [10] OVERRIDE AKTIV`).\n"
            "* **Videospelare i `[08]` vs Live-MiniPyAV i `[07]`**: **`EZ [07]`** visar **endast MiniPyAV Live-Sampler-frames** under generering. **`EZ [08] Cinema Vault`** äger den färdiga **`🎬 SLUTPRODUKT // MASTER VIDEO PLAYER`** (nu med `-f ffmetadata` långprompt-skydd & förregistrerad PyAV AAC-ljudström)."
        ),
        "suno": (
            "### 🎵 2. `EZ [12]` SUNO MUSIC VIDEO, 1-KLICKS LÅTTEXT➔MV-PROMPT (`➔ [02]`), `v44` 1-PASS LIP-SYNC & STRIKT BYPASS\n"
            "* **👄 `v44` Obruten 1-Pass Joint AV Lip-Sync & Naturlig Munvila (`[02]`, `[06]`, `[07]`, `[12]`, `[13]`)**:\n"
            "  * Sång, rap, dialog (`Spoken_Word`), lokala `.wav/.mp3`-filer och `Slot [5]` referensvideo-ljud faslåses i en obruten 1-pass MiniMax H3 Joint AV-trajektori (`audio_noise_mask = 0.0`, 0 syntetisk `vis_cpu`-box) med automatisk munvila i instrumentala och tysta partier.\n"
            "* **🎬 `v42` + `v45`: 1-Klicks Musikvideo-Storyboard ur Låttexten (`🎬 Skapa MV-Prompt ➔ [02]`) med Referens-Auktoritet**:\n"
            "  * Direkt i Suno-nodens spelare väljer du **`🎬 Story-MV (Scenväxlingar)`** (flerscens-storyboard genom Intro/Vers/Brygga/Refräng) eller **`🎤 Scen-MV (Låst Kamera)`** (fast utsnitt för tajt läppsynk) och klickar på **`🎬 Skapa MV-Prompt ➔ [02]`**.\n"
            "  * Om `lyrics_or_prompt` är tom hämtas låttext, stiltaggar och titel automatiskt från din Suno-länk. Är lokal **LM Studio / Qwen3-VL** igång agerar den musikvideoregissör; annars kompilerar den inbyggda tvåspråkiga (**SV/EN**) storyboard-motorn direkt en BPM-låst videoprompt, skriver in den i **`EZ [02]` (`user_input`)** och matchar `scene_continuity_mode` + `audio_soundtrack_mode`.\n"
            "  * Alla råa citattecken tas bort och sångtexten översätts till ren visuell scenografi + `<Subject 1>` 32 kHz läppsynk så att videomodellen **aldrig** läser upp texten som TTS eller ritar ut karaoke-undertexter i bild.\n"
            "* **🔄 Noll-Klicks Buss-Handoff (`lyrics_to_mv_prompt_mode`) & 6:e Utgångspinne (`music_video_prompt`)**:\n"
            "  * **`Auto` *(Standard)***: När `user_input` i `EZ [02]` lämnas tom skickas låttextens musikvideo-storyboard automatiskt via `cinematrix_bus` — och i `v45` respekterar kompilatorn strikt `EZ [01]` `generation_mode` (`T2I` vs `I2I/I2V`) samt aktiva referensbilder i både **`EZ [01]`** och **`EZ [13]`**.\n"
            "  * **`Always Merge`**: Kombinerar din egen scenprompt i `[02]` med låttextens storyboard. **`Off`**: Använder endast beat/läppsynk utan visuell låttextstyrning. Prompten finns även på 6:e utgången **`music_video_prompt` (`STRING`)**.\n"
            "* **🔇 Strikt 0 % Läckage vid Bypass (`v40` — Dropdown, `Ctrl+B` & `Switchboard [14]`)**:\n"
            "  * Om `source_mode = Bypass / Off`, noden är satt i ComfyUI Bypass/Mute (`Ctrl+B` / `Ctrl+M`) eller `enable_suno_music_12 = False` i **`EZ [14]`**, blockeras cachen till 100 % så att kvarlämnade Suno-länkar aldrig läcker ljud in i vanliga filmklipp.\n"
            "* **🔗 Suno 2026 `.mp4` AAC / `.mp3` 48 kHz Stereo, Whisper ASR & Längd-Synk (`duration_sync_mode`)**:\n"
            "  * Hämtar 48 kHz Stereo Master (inkl. Suno v5/v5.5 `chirp-fenix` `.mp4` AAC), kör lokal Whisper ASR (`SPOKEN_WORD` / `VOCAL_SONG` / `INSTRUMENTAL_MUSIC`) och synkar kortklipp eller hela låtens längd (`upp till 360s / 72 shots`)."
        ),
        "models": (
            "### 🧬 3. PRISM ORTOGONAL SVD, DIALEKT-SANITIZER, TURBO-SHIELD & MINIMAX H3 (`FL2VA` VS `REF2VA`) (`[02]`–`[10]`)\n"
            "* **🧹 Automatisk Krea 2 Prose-Sanitizer & Pony/Illustrious Parentes-Normaliserare (`EZ [02]` & `EZ [03]`)**:\n"
            "  * **I `EZ [02]` & `EZ [03]` för `Krea 2 / Flux`**: Tar automatiskt bort SDXL/Pony-viktklamrar `(tag:1.25) ➔ tag`, eliminerar skenande bisatser (`which is... that is...`) och omvandlar kommasallad till naturlig kameraprosa så att T5/Qwen-textkodaren aldrig tappar semantisk skärpa.\n"
            "  * **I `EZ [03]` för `Pony V6 XL` & `Illustrious XL`**: Bevarar äkta viktuttryck `(tag:1.2)` men skyddar oviktade parenteser `(medium) ➔ \\(medium\\)` så att CLIP-L/G inte feltolkar dem som viktmodifierare.\n"
            "* **💎 PRISM Spektral SVD-Ortogonalisering & Turbo-Shield (`EZ [03]`, `EZ [05]` & `EZ [10]`)**:\n"
            "  * **1) PRISM Multi-LoRA Subspace Orthogonalization (`[03]` & `[05]`)**: När du kombinerar `Slot 1` (Karaktär/Anatomi/NSFW) med `Slot 2..3` (Stil/Ljussättning/Rörelse), projiceras `Slot 2..3` automatiskt **ortogonalt bort** från `Slot 1`:s primära singulära vektorer ($U_1, V_1$ via Reduced QR + Core $r \\times r$ SVD). Det förhindrar att stil- eller rörelse-LoRAs skriver över ansikte, ögon eller intima anatomiska detaljer!\n"
            "  * **2) PRISM Stage-2 & Video Turbo-Shield (`[03]` & `[05]`)**:\n"
            "    * I **`EZ [03]`** projiceras `IMG_krea2_raw_to_turbo_lora` (`0.90` i `stage2_model`) ortogonalt bort från `style_lora_1..3` så att Steg 2-poleringen aldrig tvättar bort hudporer eller NSFW-mikroanatomi.\n"
            "    * I **`EZ [05]`** projiceras `VID_minimax_h3_turbo_v4_step600_pruned_comfyui` (`1.00`) ortogonalt bort från `video_lora_1..3` (på både `FL2VA` och `Ref2VA`) så att en `0.25` detalj-/anatomi-LoRA behåller 100 % styrka utan att dränkas av Turbo-LoRAn.\n"
            "  * **3) PRISM Multi-LoRA Stack Scaling (`EZ [10]`)**: Justerar automatiskt sammanlagd LoRA-energi (`88 %` vid 2 LoRAs, `78 %` vid 3 LoRAs) för att förhindra latent-mättnad.\n"
            "* **🖼️ Kurerade Krea 2 Bildmodeller för `EZ [03]` & `EZ [04]` (16 GB RTX 40/50 Blackwell — med `EZ-03-TURBO-GUARD`)**:\n"
            "  * **🛡️ Automatiskt Dubbel-Turbo-Skydd (`EZ-03-TURBO-GUARD` + `EZ-04-TURBO-GUARD`)**: Om du väljer en Krea 2-modell med **inbakad Turbo** (`*Turbo*`, `NVFP4Turbo`, `Dasiwa...V2Turbo`) kopplar `EZ [03]` automatiskt ur extern Stage-2 Turbo-LoRA (`0.00`), låser `sampling_mode = turbo_fixed` och `EZ [04]` sänker automatiskt `CFG ➔ 1.0` (`max 8 steg`) så du aldrig bränner kontrasten!\n"
            "  * **🏆 RAW-Modeller (EJ inbakad Turbo — körs i `raw_dynamic` MED Stage-2 Turbo-LoRA `ON`, `CFG 3.5–4.5`)**:\n"
            "    * **#1 Ren Referensbas & LoRA-Kung (`~12.5 GB`)**: **`krea-2-raw-int8-convrot.safetensors`** *(100 % neutral Hadamard ConvRot INT8 — maximal LoRA-träffsäkerhet)*.\n"
            "    * **#2 Bästa Filmiska Fotorealism, Hud & Porträtt (`~12.5 GB`)**: **`museByStableYogi_v35Int8Extended.safetensors`** *(ersätter äldre `realismByStableYogi_v30`)*. \n"
            "    * **#3 Bästa Uncensored / NSFW-Anatomi (`~12.5 GB`)**: **`snofsSexNudesAndOther_krea2RawV14_int8.safetensors`** *(ersätter äldre `V13D` och `lustify_v10Krea2`)*.\n"
            "  * **⚡ INBAKAD TURBO-Modeller (`EZ-03-TURBO-GUARD` låser automatiskt `turbo_fixed`, `CFG 1.0` & `4–8 steg`)**:\n"
            "    * **#4 Snabbaste RTX 50-Serie Blackwell-Raket (`~7 GB` äkta FP4!)**: **`museByStableYogi_v25NVFP4Turbo.safetensors`** *(halva VRAM-minnet i 5:e gen Tensor Cores)*.\n"
            "    * **#5 Snabb Karaktärs- & NSFW-Turbo (`~12.5 GB`)**: **`DasiwaKrea2TurboRaw_cutedisasterV2Turbo_full_int8.safetensors`** *(undvik okvantiserade `~24 GB` BF16-dubbletter och `INT8+INT4+FP8`-blandkvantiseringar)*.\n"
            "* **🎨 Äkta Platt 2D Cel-Anime (`style_target = anime / cartoonish`) — Krea 2 vs Illustrious XL (`EZ [02]`–`[04]`)**:\n"
            "  * **1) 2D-Anime på Krea 2 (`EZ-03-ANIME-TURBO-BYPASS` + Negativ Anti-3D Slider)**:\n"
            "    * Välj **`krea-2-raw-int8-convrot.safetensors`** i `EZ [03]` (`EZ [03]` kopplar automatiskt ur fotorealistiska `krea2_raw_to_turbo` vid `anime`/`cartoonish` och mutar positiva 3D/realism-LoRAs!).\n"
            "    * **Negativ Anti-3D Slider (Valfri Boost)**: Sätt `real_3d_krea2_loraholic` eller `snofs_photoSlider` på **`-0.35`** i `style_lora_2` — negativa vikter (`< 0`) bevaras 100 % och drar aktivt bort 3D-skuggning!\n"
            "    * I **`EZ [04]`**: Sätt `i2i_denoise = 0.78 – 0.85` och `enable_frequency_polish = false`. 3D-referensbilder plattas nu automatiskt till diskreta 2-tons cel-ytor + mörka 2D-bläcklinjer innan VAE-encode.\n"
            "    * **2) Plug-and-Play Multi-Arkitektur Autopilot för Illustrious XL, Pony V6 XL, SDXL 1.0, Flux.1 & Qwen-Image i `EZ [03]`, `EZ [04]` & `EZ [10]` (`EZ-04-MULTIARCH-AUTO`)**:\n"
            "      * **Krea 2 förblir vår #1 Huvudmodell** (med 3-stegs Raw➔Turbo➔Polish), men nybörjare kan nu välja valfri **Illustrious XL**, **Pony**, **SDXL 1.0** eller **Flux.1 Dev/Schnell** direkt i `unet_name` i **`EZ [03]`** (eller via **`EZ [10]`**, som även stödjer Civitai-länkar, `#ModelID` som `#827184` för `WAI-illustrious-SDXL v17` och filnamns-alias som `waiNSFWIllustrious` / `CyberRealistic Pony`)!\n"
            "      * **100 % Självläkande i `EZ [03]` & `EZ [04]`**: `EZ [03]` auto-detekterar arkitekturen, laddar rätt CLIP (`Dual CLIP-L/G` + `CLIP Skip -2` på Pony/Illustrious; `Dual CLIP-L + T5-XXL` på Flux; `Qwen3-VL 4B` på Krea 2) och rätt VAE (`4ch SDXL-VAE` / `16ch ae.safetensors` / `qwen_image_vae`), samt filtrerar bort inkompatibla LoRAs. `EZ [04]` stänger automatiskt av Steg 2 (`stage2_steps = 0`, `handoff_percent = 100 %`), skalar ner `>1.35 MP` till optimala `~1.1 MP` på 4ch-modeller och sätter rätt Single-Stage-parametrar (**Illustrious: `28 steg, CFG 4.5, euler_ancestral/karras`** mot neonbränning | **Pony: `28 steg, CFG 5.5, euler_ancestral/karras`** | **SDXL: `28 steg, CFG 5.0, dpmpp_2m_sde/karras`** | **DMD2: `8 steg, CFG 1.2`** | **Flux Dev: `24 steg, CFG 1.0, euler/simple`**, **Schnell: `4 steg`**).\n"
            "  * **3) Dubbla Dark-Fantasy-Profiler (`dark-fantasy-real` vs `dark-fantasy-cgi`), Viktfria DiT-Negativer (`negative_prompts.txt`) & `EZ-03-ANTI3D-GUARD`**:\n"
            "    * **`dark-fantasy-real`** *(Live-Action ARRI Alexa 65 Grimdark — The Witcher / Nosferatu)*: Anamorfisk `35mm f/1.8` Z-ledsbokeh, äkta hudporer (`0.92x` fotoreal-LoRA i `[03]`, `1.0x` i `[05]`), praktiska Weta-horn/svärtat stål och viktfri DiT-skyddsprofil i `negative_prompts.txt` (`[STYLE_NEGATIVES] -> dark-fantasy-real`, utan gamla `:1.90`-vikter som skapar svarta hudfläckar).\n"
            "    * **`dark-fantasy-cgi`** *(Diablo IV / Blur Studio Pre-Rendered 3D Cutscene)*: Offline path-traced 3D-VFX, skulpterade demonhorn/graverad gotisk rustning, volumetrisk dimma/glöd (`0.65x` mikrotextur i `[03]` & `[05]`) och ren viktfri skyddsprofil i `negative_prompts.txt` (`[STYLE_NEGATIVES] -> dark-fantasy-cgi`) utan att strypa 3D-CGI.\n"
            "    * **`EZ-03-ANTI3D-GUARD`**: Om en negativ Anti-3D-slider (t.ex. `-0.35` från `anime`) lämnas kvar i `[03]` när du växlar till `dark-fantasy-real`, `dark-fantasy-cgi` eller `realism`, kopplas den automatiskt ur så 3D-djupet bevaras.\n"
            "* **🎯 Vilken MiniMax H3-modell ska jag välja: `FL2VA` (`produktionsläge = I2VA`) eller `REF2VA` (`produktionsläge = REF2VA`)?**\n"
            "  * **0 MB Extra VRAM (Smart Lazy-Loading i `[05]`)**: Du kan tryggt ha **båda** slottarna ifyllda i **`EZ [05]`** (`video_unet_name` + `video_unet_ref2va`). Motorn läser `produktionsläge` från **`EZ [06]`** och laddar **endast** den aktiva modellen i VRAM (`0 MB VRAM` för den inaktiva slotten).\n"
            "  * **🥇 Val 1 (Standard — 90 % av alla scener): `produktionsläge = I2VA` (`video_unet_name` = `FL2VA` / `Singularity` / `Hybrid`)**: Låser din Krea 2-keyframe från `[04]` som exakt bildruta 0 (`start_image`) + injicerar **`allan_ballan` Multi-Zon Anatomi-Atlas** i `Qwen3-VL 32B`.\n"
            "  * **🥈 Val 2 (Friare kamera / Karaktärs-LoRA-läge): `produktionsläge = REF2VA` (`video_unet_ref2va` = `Ref2VA`)**: Matar automatiskt in **`<Picture 1>`** (Helbild), **`<Picture 2>`** (Ansikte/Hår/Ögon) och **`<Picture 3>`** (Torso/Byst/Bäcken) som permanenta identitets-tokens i varje videorutas DiT Self-Attention.\n"
            "* **📦 Officiellt HuggingFace-Arkiv & Bästa Modeller, VAE, CLIP & LoRAs för `EZ [05]` (16 GB+ RTX 40/50)**:\n"
            "  * **🔗 HuggingFace Basrepo (UNets & VAEs)**: `https://huggingface.co/DeepBeepMeep/MiniMax-H3/tree/main`\n"
            "  * **🔗 HuggingFace LoRA-Arkiv (`loras/`)**: `https://huggingface.co/DeepBeepMeep/MiniMax-H3/tree/main/loras`\n"
            "  * **🏛️ Bästa Video-UNets (`ComfyUI/models/diffusion_models/H3/`)**:\n"
            "    * **#1 Realism/NSFW (Inbakad Turbo — ha extern Turbo-LoRA `OFF`)**: `10Eros_Max_SingularityV2_PRISM2_PikaFlex_0.85_int8HQ.safetensors` *(eller `1.00_int8HQ` för maximal rörelsefrihet)*.\n"
            "    * **#2 100 % VRAM-Resident Blackwell-Raket (`13.8 GB`, Inbakad 8-Stegs QAD Turbo — ha extern Turbo-LoRA `OFF`)**: `FastH3-Omni-NVFP4-QAD-pruned_rank8_nvfp4.safetensors` *(klarar både `I2VA` & `REF2VA` med 0 MB PCIe-swap på 16 GB VRAM)*.\n"
            "    * **#3 Ren Non-Turbo Basmodell (Körs MED extern Turbo-LoRA `ON`)**: `h3ErosMax_beta5_3185154.safetensors` eller `MiniMax-H3-FL2VA-pruned_int8_convrot.safetensors` (`22.1 GB`).\n"
            "    * **#4 Bästa `REF2VA`-Modeller (`video_unet_ref2va`)**: `dasiwa_minimax_h3_ref2va_v5xs_pruned_graviton_int8_row-wise_convrot_runtime_mixed.safetensors`, `10erosMaxInt8Ref2va_v11.safetensors` eller `Minimax-h3_Singularity_ref2va_v2_pruned_int8_convrot.safetensors` (`21 GB`).\n"
            "  * **🧩 Bästa Companion-Modeller (`CLIP`, `Video-VAE` & `Audio-VAE` i `EZ [05]`)**:\n"
            "    * **`video_clip_name` (`models/text_encoders/H3/`, `clip_type = minimax`)**: **`qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors`** — *#1 Guldstandard (32B 5120-dim AWQ/NVFP4 Text Encoder, hårdvaruaccelererad i RTX 50-seriens Tensor Cores)*.\n"
            "    * **`video_vae_name` (`models/vae/H3/`)**: **`MiniMax-H3-video_vae_fp16.safetensors` (`5.21 GB`)** *(eller `minimax_h3_video_vae_bf16.safetensors`)* — *#1 Måste-val! Ren 16-bitars 3D Video-VAE som eliminerar 8-bitars (`int8_convrot`) avrundnings-, kontrast- och bakgrundsdrift vid flerfönster `decode ➔ encode`* *(Lättviktsreserv: `minimax_h3_video_vae_fp8mix.safetensors` `2.79 GB`).*\n"
            "    * **`audio_vae_name` (`models/vae/H3/`)**: **`MiniMax-H3-audio_vae_fp32.safetensors` (`605 MB`)** — *#1 Guldstandard i full FP32 för kristallren 32 kHz sång, läppsynk & SFX utan fasbrus.*\n"
            "  * **⚡ Bästa Video-LoRAs (`ComfyUI/models/loras/H3/`)**:\n"
            "    * **#1 Ny Bästa Turbo-LoRA (Endast på Non-Turbo UNets, `8–10 steg`, `CFG 1.0–1.2`)**: **`minimax_h3_dmad_8step_full_critic_lora_bf16.safetensors` (`1.38 GB`)** — *Adversarial Full-Critic-destillering som utklassar äldre `step600` och `lightx2v` i dansrörelse, läppsynk och naturlig hudkontrast* *(Alternativ 6-stegs: `pika_h3_flex_fl2va_6step_v1_bf16.safetensors` `1.38 GB`).*\n"
            "    * **#2 Skärpa & Mikrodetalj-LoRA (Fungerar på ALLA modeller inkl. PikaFlex/10Eros!)**: **`minimax_h3_lms_v1.0_r64.safetensors` (`1.24 GB`, LMS-Sharp v1.0 Rank 64)** — *Kör i `video_lora_1`/`2` på `0.20 – 0.30` styrka för knivskarpa ögon, glasögon, porer och rumstexturer.*\n"
            "    * **#3 Rörelse & Reasoning**: `H3_VBVR_Pro_attn_only.safetensors` (`0.35 – 0.45` styrka; kumulativ LoRA-energi hålls automatiskt `≤ 0.85` av `EZ [05]`).\n"
            "    * **🚫 Undvik i repot (på 16 GB VRAM)**: `40–66 GB *_bf16` UNets (PCIe-flaskhals), `*_heads_bf16.safetensors` (`44 MB`, endast för WanGP), `MiniMax-H3-Image-*` (använd Krea 2 i `[03]/[04]`) samt `pdmd_2nfe` (2-stegs)."
        ),
        "upscale": (
            "### 🚀 4. `v45` `SEEDVR2` TEMPORAL DIFFUSIONS-UPSCALE, `v41` REN `4x➔2x` SPANDREL, `1x HUD` & `RIFE IFNet` (`[08]` & `[10]`)\n"
            "* **🧬 NYHET (`v45`): Äkta `SeedVR2` Temporal Video-Diffusions-Upscaler i `EZ [08] Cinema Vault` (`models/SEEDVR2/`)**:\n"
            "  * Välj **`SEEDVR2/seedvr2_ema_3b_fp8_e4m3fn.safetensors`** (16 GB RTX 5070 Ti guldstandard) eller **`SEEDVR2/seedvr2_ema_7b_fp8_e4m3fn.safetensors`** + obligatorisk **`ema_vae_fp16.safetensors`** (3D Causal Video VAE) direkt i `upscale_model_name` på **`EZ [08]`** (100 % bakåtkompatibel; standard förblir `None`).\n"
            "  * Körs i klippsäkra `4n+1` temporala fönster **på 24 FPS-rutor FÖRE `RIFE` `2x` optisk interpolering** (`24 ➔ 48 FPS`) så att temporal self-attention aldrig blöder över `[SCENE CUT]`-gränser och noll syntetisk bicubic/Lanczos-ersättning tillåts.\n"
            "* **📥 Auto-Nedladdning & Strikt `Safetensors > GGUF`-Lag i `EZ [10]` & `EZ [08]` (`auto_download_missing_models = true`)**:\n"
            "  * Saknas valda `SeedVR2`-, `RIFE`- (`rife49.pth`), basmodell- eller LoRA-vikter hämtar sviten automatiskt hårdvaruoptimal precision (`FP8` på 16 GB VRAM, `FP16`/`BF16` på 24 GB+). **`.safetensors` prioriteras alltid före `.gguf`** — finns endast `.gguf` krävs ett aktivt 2-klicks godkännande i `EZ [10]` (`allow_explicit_gguf`).\n"
            "* **💎 `v41 Pure Model Signal` — 100 % Ren Spandrel `4x➔2x` Uppskalning & `enable_frequency_polish = false` som Standard**:\n"
            "  * Spandrel `2x`/`4x`-modeller (t.ex. **`4x-ClearRealityV1.pth`** `4x➔2x`) levererar **100 % outspädd neural skärpa** och `enable_frequency_polish = false` är ren standard i både `EZ [04]` och `EZ [08]`.\n"
            "* **🎞️ Klippsäker RIFE v4.7/v4.9 `IFNet` (`rife49.pth` / `rife47.pth`) med `hard_cut_pair_indices` i `[08]`**:\n"
            "  * Laddar äkta PyTorch `IFNet` från `ComfyUI/models/rife` och hoppar automatiskt över registrerade scenklipp (`hard_cut_pair_indices`) så att RIFE aldrig skapar spökwarp mellan kameravinklar."
        ),
        "tips": (
            "### 💡 5. TIPS & TRICKS: `v47`–`v49` SLOT [5] HÄNDELSE-TILL-PROMPT, TIMED ENTRY, 3D POSE-BRIDGE, SCENKLIPP & KAMERA\n"
            "* **🎯 NYHET (`v47`–`v49`): Så styr du karaktären med Referensvideo i `EZ [13] Slot [5]` (Steg-för-Steg)**:\n"
            "  * **1) Grundkoppling (`EZ [01]` + `EZ [13]`)**: Sätt `generation_mode = I2I / I2V (Use Source Image)` i **`EZ [01]`**. Lägg karaktärens startbild i **`EZ [13] Slot [1]`** (valfritt `Slot [2]` ansikte, `Slot [3]` kläder, `Slot [4]` miljö) och välj din referensvideo i **`slot5_reference_video`**.\n"
            "  * **2) Välj rätt `slot5_focus_mode` i `EZ [13]` för din scen**:\n"
            "    * **`VLM_Action_And_Event_To_Prompt_Only (Pure Prompt Motion & Events — Zero Latent Bleed)`**: 100 % blind 2-pass Qwen3-VL händelseavläsning (`Pass A ➔ Pass B`) med **0 % 3D-VAE pixel-/silhuettblödning**. Bäst när referensvideon har en helt annan person, annat kamerautsnitt eller annan miljö men du vill överföra själva händelsen/rörelseförloppet!\n"
            "    * **`Hybrid_VLM_Event_Prompt + Gentle_Latent_Pulse (Prompt Story + Soft Timing)`**: Kombinerar blind VLM-händelse till prompt med en mjuk `0.22x` latent rytmpuls. Perfekt när du vill fånga exakt timing utan stel silhuettlåsning.\n"
            "    * **`Latent_3DVAE_Motion_Capture + RCNN_Centroid_Align (Optimal MoCap)`** (`slot5_motion_strength = 0.55–0.75`): Högfrekvent kromanollställd (`Cr/Cb = 0`) 3D-VAE MoCap + automatisk cosinus-infasning (`cross_slot_pose_divergence`) och **`Adaptive State-Shift VL Lock`** (låser om `Qwen3-VL 32B` i `[07]` till fönstrets `handoff_kf` efter tillstånds-/kläd-/poseskiften så videon aldrig studsar tillbaka till `Frame 0`).\n"
            "  * **3) Tidsstyrd Överraskning / Fördröjd Start (`slot5_timeline_entry_sec` i `EZ [13]`)**:\n"
            "    * **`0.0` *(Standard)***: Referensvideons händelse/koreografi startar direkt vid `00:00` (`Shot 1`).\n"
            "    * **`> 0.0` *(t.ex. `10.0` i en `20s`-video)***: Från `0–10s` (`Shot 1–2`) utför karaktären din vanliga prompt i `EZ [02]` (t.ex. står upprätt och pratar eller sjunger med 1-pass läppsynk från `EZ [12] Suno`). Exakt vid `10.0s` (`Shot 3`) fasas händelsen och posen från `Slot [5]` mjukt in utan hårda klipp!\n"
            "  * **4) Kontinuerlig 3D Pose-Brygga & Automatisk Kamera-Följning (`v49` — Noll Hårdkodade Poser)**:\n"
            "    * Om karaktären står upp i `Slot [1]` men personen i `Slot [5]` t.ex. ligger ner, står på alla fyra, knäböjer eller lutar sig framåt/bakåt mäter `EZ [13]` automatiskt 3D-divergensen (`cross_slot_pose_divergence`), genererar en fysisk övergångsrörelse och aktiverar **Smooth Center-of-Mass Framing Follow** i `[02]`/`[06]` från `slot5_timeline_entry_sec` (även om kameran var låst på stativ före `10.0s`!). För stora förflyttningar genom rummet: sätt `allow_camera_movement = true` i `EZ [02]` (och gärna `REF2VA` i `EZ [06]`).\n"
            "  * **5) Universell Ytfysik / Spatial Affordance (`v49` — Noll Hallucinerade Möbler)**:\n"
            "    * **Promptat objekt i `EZ [02]`**: Skriver du t.ex. *\"onto a bed\"*, *\"on a sofa\"* eller *\"against a car\"* i `EZ [02]`, rör sig karaktären mot just det objektet (och avslöjar det mjukt i bild om det låg utanför startbildens utsnitt).\n"
            "    * **Inget objekt nämnt i `EZ [02]`**: `Qwen3-VL` läser av din `Slot [1]`-bild — syns en verklig struktur inom räckhåll (vägg, bil, pelare, mur, räcke) lutar/stödjer sig karaktären naturligt mot den. Är ytan öppen skapas **aldrig** osynliga möbler från `Slot [5]`; karaktären går direkt ner mot det befintliga golvet/marken och bär upp vikten biomekaniskt på händer, handflator, knän, armbågar, underarmar eller rygg.\n"
            "  * **6) `v51` `REF2VA` UNet-Vakt, `Rhythm_And_Dance`-Synk & 0 % MoCap-Bakgrundsblödning (`[02]`, `[06]`, `[07]`, `[13]`)**:\n"
            "    * **`REF2VA` vs `I2VA`**: `REF2VA` kräver en dedikerad `ref2va`-UNet i `EZ [05]` (t.ex. `Minimax-h3_Singularity_ref2va_v2_pruned_int8_convrot.safetensors`). Står `video_unet_ref2va` på `Same as Primary (fl2va)` växlar `EZ [06]` automatiskt ner till **`I2VA`** med låst Frame-0-ankarbild så scenljus och karaktär aldrig driver iväg efter `00:06`!\n"
            "    * **`Rhythm_And_Dance` i `EZ [12]`**: Styr automatiskt `EZ [02]` till `instrumental_bgm_no_vocals` (om du inte uttryckligen ber om sång i prompten) och kör Step-0 Negative Guard (`CFG 1.85 ➔ 1.0`) med återlåst 32 kHz Suno-ljud samt 100 % förgrundsisolerad `Latent_3DVAE_Motion_Capture` (0 % skuggblödning i strålkastare).\n"
            "* **🧪 Separata Negativa Prompter (`negative_prompts.txt`) & Valbar NAG vid `CFG = 1.0` (`[02]`, `[03]`, `[04]`, `[06]`, `[07]`)**:\n"
            "  * **Redigera direkt i rotfilen `ez_cinematrix_core/negative_prompts.txt`**: Alla noder saknar hårdkodade negativa standardvärden och läser istället LIVE från `[IMAGE_NEGATIVE]`, `[VIDEO_NEGATIVE]`, `[STYLE_NEGATIVES]`, `[ARCH_NEGATIVES]`, `[ANATOMY_AND_SUBJECT_GUARDS]`, `[AUDIO_AND_CAMERA_GUARDS]` och `[DIRECTOR_OVERRIDES]` (100 % viktfri DiT-syntax — inga `:1.8`-parenteser som orsakar svarta hudfläckar på Krea 2/Flux/MOSS).\n"
            "  * **Varför separata Bild- & Video-negativer?** Krea 2 / Flux / MOSS mår bäst av korta, rena bildnegativer (`image_negative_prompt`), medan MiniMax H3 video behöver egna anti-drift- och lemkontinuitetsskydd (`video_negative_prompt` mot t.ex. `missing arm, vanishing limb`). Slå på **`enable_nag = true`** i `EZ [04]` / `EZ [07]` (`nag_scale = 3.0–5.0`, `nag_tau = 2.5`, `nag_alpha = 0.25`) när du kör `CFG = 1.0` Turbo-modeller!\n"
            "* **🎬 `v40` Universell Bildutsnitts-Isolering & `v41` Ren VAE-Decode (`[02]`, `[04]`, `[06]`, `[07]`)**:\n"
            "  * Exteriör-/flygfönster hålls 100 % fria från referenskaraktärer med bevarad 24-kanals post-cut tail-handoff, `EZ [04]` levererar 100 % ren VAE-signal (`handoff_percent = 55.00–65.00 %`, `stage3_handoff_percent = 88.00–92.00 %`, `i2i_denoise = 0.70–0.78`), och `EZ [02]` skalar dynamiskt upp till **`360s` / `72 shots`**."
        ),
        "omniref": (
            "### 🖼️ 6. `EZ [13]` OMNI-REFERENCE 5-SLOT STUDIO (`v49` 3D POSE-BRIDGE), `EZ [01]` LÄGES-AUKTORITET, `EZ [14]` SWITCHBOARD & `EZ [15]` REFPACK BUILDER\n"
            "* **🎯 `v45` Strikt `EZ [01]` `generation_mode`-Auktoritet & Referensskydd vid Suno MV (`[01]`, `[12]` & `[13]`)**:\n"
            "  * **`T2I (Empty Canvas)` i `EZ [01]`** är 100 % suveränt oavsett exekveringsordning (`[13] ➔ [01]` eller `[01] ➔ [13]`) och spärrar alla uppströms referensbilder ur `[02]`/`[04]`/`[06]`.\n"
            "  * **`I2I / I2V (Use Source Image)` i `EZ [01]`** + tom `EZ [13]` raderar aldrig `[01]`:s `source_image`, och **`EZ [12]` Suno MV-kompilatorn (`Auto`)** detekterar aktiv referensbild/video i både `[01]` och `[13]` så karaktärens exakta identitet bevaras genom hela musikvideon.\n"
            "* **🧼 `v41` + `v49` 100 % Oförvanskade Referens-Slots (`Slot [1]`–`[5]`) + Blind Event-to-Prompt & Timed Entry**:\n"
            "  * **Noll syntetisk pixelmanipulation**: Dina referensbilder (`Slot [1]`–`[4]`) och videor (`Slot [5]`) levereras **100 % skarpa och autentiska** rakt in i `Qwen3-VL [02]`, `Krea 2 [04]` och `MiniMax H3 Ref2VA [07]`.\n"
            "  * **`Slot [5]` Nya Kontrollreglage (`v47`–`v49`)**: Styr tidsfördröjd infasning med **`slot5_timeline_entry_sec`** (`0.0–300.0s`), välj mellan **`VLM_Action_And_Event_To_Prompt_Only`** (0 % latentblödning), **`Hybrid_VLM_Event_Prompt + Gentle_Latent_Pulse`** eller **`Latent_3DVAE_Motion_Capture`**, och låt `cross_slot_pose_divergence` överbrygga valfri 3D-pose mellan `Slot [1]` och `Slot [5]` med universell ytfysik (se kapitel **5. Tips & Tricks**).\n"
            "* **📦 `EZ [15]` Cinematrix RefPack Builder (`ComfyUI/models/refpacks/*.safetensors` ➔ `EZ [13]`)**:\n"
            "  * Kodar upp till 3 karaktärer (`character_1..3`), `outfit`, `location`, `item`, `style` samt valfritt röstljud (`voice_audio` + `audio_vae`) en enda gång till FP16-latenter i ett BExplains-kompatibelt `.safetensors` RefPack med automatisk kontaktkartebild (`.png`) som laddas direkt i **`EZ [13]`**.\n"
            "* **🎛️ `EZ [14]` Cinematrix Pipeline Switchboard & Tier-Kopplat DevOps Värmeskydd (`Tier 1`–`Tier 4`)**:\n"
            "  * Styr hela kedjan i 0 MB VRAM via 1-klickslägen (`IMAGE ONLY`, `FULL STUDIO`, `VIDEO ONLY`) och 6 individuella modulbrytare (inkl. strikt Suno-avstängning `enable_suno_music_12`) samt GPU/CPU-värmevakt.\n"
            "  * **Hårdvarutier (Silikon `Tier 1`–`4`) vs. Köp-tier (`$0` / `$49` / `$99`)**: GPU-skalningen (`16 GB` upp till `80 GB+ Multi-GPU`) auto-detekteras i **alla** utgåvor utan VRAM-strypning. Köp-tier styr enbart krypterat PRO-paket (`PRO Bas $49` = evig `v3.x` + 12 mån uppdateringar + Solo-arbetsstation; `PRO Gold VIP $99` = livstids alla framtida huvudversioner `v3/v4/v5+` + kommersiella byrå-/studiorättigheter)."
        ),
        "basics": (
            "### 🎓 7. BASICS — NYBÖRJARGUIDE TILL COMFYUI, MODELLTYPER, LORA/DORA, PRISM FOUNDRY & RESURSFILER\n"
            "* **🖥️ 1) ComfyUI Basics & Färgkodade Sladdar**:\n"
            "  * **Lila (`MODEL`)** = Basmodell (UNet/DiT), **Gul (`CLIP`)** = Texttolkare, **Orange (`CONDITIONING`)** = Positiv/negativ promptvektor, **Rosa (`LATENT`)** = Komprimerad bild i VRAM, **Röd (`VAE`)** = Avkodare till pixlar, **Blå (`IMAGE`)** = RGB-bild, **Grön (`MINIMAX_GUIDE` / `cinematrix_bus`)** = EZ Cinematrix master-kabel mellan `[01]`–`[15]`.\n"
            "* **🏛️ 2) Modelltyper (Checkpoints vs UNet/DiT)**:\n"
            "  * **Krea 2 (Flux/Qwen-DiT)**, **Flux.1 Dev/Schnell**, **SDXL 1.0**, **Pony Diffusion V6 XL (`clip_type = pony`)**, **Illustrious XL / NoobAI (`clip_type = illustrious`)** och **MiniMax H3 (`FL2VA` vs `Ref2VA`)**.\n"
            "* **🧩 3) LoRA, DoRA & PRISM Orthogonal SVD (`[03]`, `[05]` & `Model Foundry`)**:\n"
            "  * **LoRA (`Low-Rank Adaptation`) & DoRA (`Weight-Decomposed LoRA`)**: Skyddas av **PRISM Orthogonal SVD** och **Turbo-Shield**.\n"
            "  * **🏛️ EZ Model Foundry & LoRA Lab (i DevOps Studio — Station 3 `BF16` / `I64` Alpha / Zero-Up Kaiming Guard / Anti-3D)**: 5 stationer för dataset, LoRA/DoRA-träning, **Gold Epoch** via PRISM Effective Rank Entropy & Condition Number ($\\kappa = \\sigma_1 / \\sigma_k$), inbyggd **`BF16`/`FP16`/`FP32` + `I64` `.alpha` SafeTensors-läsning**, **Zero-`lora_up` Kaiming-brusspärr**, **automatisk rensning av ensidiga H3-ljudvikter på visuella merges**, **Multi-Rank (`r_a != r_b`) PRISM Orthogonal SVD Merge**, **Negativ Anti-3D Slider-Subtraktion (`-1.0 .. +1.0`)** samt **Cross-Architecture Guard (`ARCH_MISMATCH`)**.\n"
            "* **📄 4) Resursfiler i Rotkatalogen (`ez_cinematrix_core/`)**:\n"
            "  * **`negative_prompts.txt`**: Central, live-laddad textfil för alla automatiska bild-, video-, stil-, arkitektur- och regissörsnegativer (0 % hårdkodning i Python-noderna — redigera och spara utan omstart!).\n"
            "  * **`system_prompt_light.txt` / `allan_ballan_core.enc`**: Systemprompt för `EZ [02]` (Freemium textfil resp. krypterad PRO-matris)."
        ),
        "prism_recipes": (
            "### 🧬 8. DE 9 PRISM MERGE-RECEPTEN (`ez_h3_01`–`09`), 7 LORA-KOMBOS I `EZ [05]` & GULDREGLER FÖR LJUD/RÖRELSE\n"
            "* **🛡️ 5 Kritiska Produktionsregler för `EZ [03]`, `EZ [05]` & `EZ [10]` (Läs alltid först!)**:\n"
            "  * **0) Local-Priority Skydd (`remote_hub_mode = local_priority` — `🛡️ LOKALA VAL VINNER`)**: Dina lokala modell- och LoRA-val i `EZ [03]` och `EZ [05]` vinner alltid per slot över `EZ [10] Civitai Hub` (`[10]` får endast fylla tomma `None`-slots om du inte manuellt väljer `hub_override`).\n"
            "  * **1) Rå Bas-UNet vs Inbakad PRISM/Turbo-UNet (`SingularityV2_PRISM2` / `FastH3`)**: På rå basmodell (`PinkCherry_v1.8`, `h3ErosMax_beta5`, `FL2VA-pruned`) kör du **full styrka** (`0.70–0.90` i Slot 1) + `ez_h3_06_dmad_pika_turbo_8step_v1` `ON` (`0.95–1.00`). På **inbakad PRISM/Turbo-UNet** (`10Eros_Max_SingularityV2_PRISM2_PikaFlex`) sänker du LoRA-styrkan med **~25–30 %** (`0.50–0.65` i Slot 1), håller `enable_video_turbo_lora = OFF` och kör `shift_video = 5.0`, `shift_audio = 3.0`, `8 steps`, `CFG 1.0`!\n"
            "  * **2) Ljudregeln (`lora_X_audio_strength = 0.00` på visuella LoRAs!)**: Sätt **alltid `Audio = 0.00`** på visuella/fysik/anatomi-merges (`ez_h3_01`–`04`, `07`–`09`, `LMS`, `breastplayjiggle`) — `EZ [05]` strippar då alla `audio_in`/`a_attn`/`a_block`-nycklar så 32 kHz FP32 Audio-VAE förblir 100 % fasren. Sätt `Audio = 0.75–1.00` **endast** på `ez_h3_05_sexgod_vocal_drive_v1`, `Audio\\moawxx_000002000` och `ez_h3_06` Turbo!\n"
            "  * **3) Mer kameradynamik & mindre stelhet i 30s-klipp**: Slå PÅ `allow_camera_movement = true` i `EZ [02]`, lägg `ez_h3_02_kinetic_combat_motion_v1` svagt (`0.25–0.35`) i Slot 2, eller växla `EZ [06]` från `I2VA` till **`REF2VA`** (`motion_transfer_strength = 0.80–0.85`) och sänk `lock_hands_and_fingers` (`0.95`) / `temporal_identity_rigidity` (`0.55`) i `EZ [09]`.\n"
            "  * **4) Slot 1 = Primary Anchor**: Lägg alltid din primära bas-merge i `video_lora_1` — `EZ [05]` projicerar Slot 2–4 ortogonalt bort från Slot 1!\n"
            "* **⚗️ De 9 Kirurgiska PRISM SVD Merge-Recepten (Model Foundry Station 3 — `PRISM_ORTHOGONAL_SVD`, `BF16`)**:\n"
            "  * **🎬 Recept 1 (`ez_h3_01_cinema_physics_core_v1` — SFW Film, Fysik & Skärpa)**: `A = Reasoning\\H3_VBVR_Pro_attn_only` + `B = Reasoning\\minimax_h3_lms_v1.0_r64` | `Anatomy: 0.85 | Style: 0.40 | Alpha: 0.60` ➔ Slot 1: `0.75–0.85` rå (`0.50–0.60` SingularityV2), `Audio: 0.00`.\n"
            "  * **⚡ Recept 2 (`ez_h3_02_kinetic_combat_motion_v1` — Action, Fight & Kamerapuls)**: `A = Motion\\H3_Combat_V2` + `B = Motion\\H3_Motion_BoosterV2` | `Anatomy: 0.80 | Style: 0.45 | Alpha: 0.60` ➔ Slot 2: `0.55–0.75` rå (`0.30–0.50` SingularityV2), `Audio: 0.00`.\n"
            "  * **🔥 Recept 3 (`ez_h3_03_mystic_skin_realism_v1` — Fotorealistisk Hud & NSFW Bas)**: `A = Theme\\MysticXXX_MMH3-V5` + `B = Theme\\HMNSFW-Extreme-Realism` | `Anatomy: 0.85 | Style: 0.40 | Alpha: 0.60` ➔ Slot 1: `0.75–0.90` rå (`0.55–0.65` SingularityV2), `Audio: 0.00`.\n"
            "  * **💎 Recept 4 (`ez_h3_04_intimate_anatomy_jiggle_v1` — Detaljanatomi + Mjukdelsfysik)**: `A = Features\\HMPussyV2` + `B = TnA\\breastplayjiggle_h3_v2` | `Anatomy: 0.80 | Style: 0.45 | Alpha: 0.60` ➔ Slot 2: `0.55–0.70` rå (`0.40–0.52` SingularityV2), `Audio: 0.00`.\n"
            "  * **🎙️ Recept 5 (`ez_h3_05_sexgod_vocal_drive_v1` — Intensitet + Joint-AV Röst/Andning)**: `A = Theme\\SexGod_NaughtyTimes_v3_rank64_unpruned` + `B = Audio\\moawxx_000002000` | `Anatomy: 0.80 | Style: 0.75 | Alpha: 0.60` ➔ Slot 3: `Video: 0.60 (0.45 SingularityV2)` | **`Audio: 0.85`**.\n"
            "  * **🚀 Recept 6 (`ez_h3_06_dmad_pika_turbo_8step_v1` — Hybrid 8-Step DMAD + PikaFlex Turbo)**: `A = Turbo\\minimax_h3_dmad_8step_full_critic_lora_bf16` + `B = Turbo\\pika_h3_flex_turbo_8step_fl2va_v1_bf16` | `Anatomy: 0.80 | Style: 0.35 | Alpha: 0.85` ➔ `video_turbo_lora_LOCKED`: `Video: 0.95–1.00 | Audio: 1.00` på råa UNets (`EZ-05-TURBO-GUARD` stänger av den automatiskt på SingularityV2!).\n"
            "  * **🎌 Recept 7 (`ez_h3_07_sakuga_anime_physics_v1` — SFW 2D Anime & Sakuga)**: `A = Reasoning\\H3_VBVR_Pro_attn_only` + `B = Motion\\H3_Motion_Booster_anime` | `Anatomy: 0.75 | Style: 0.55 | Alpha: 0.55` ➔ Slot 1: `0.75–0.90` rå (`0.55–0.68` SingularityV2), `Audio: 0.00`.\n"
            "  * **🌸 Recept 8 (`ez_h3_08_anime_nsfw_sakuga_v1` — 2D Hentai / Illustrious XL + Sakuga)**: `A = Theme\\NSFW_ANIME_H3_V16-step00002250` + `B = Motion\\H3_Motion_Booster_anime` | `Anatomy: 0.85 | Style: 0.45 | Alpha: 0.55` ➔ Slot 1: `0.80–0.95` rå (`0.60–0.70` SingularityV2), `Audio: 0.00`.\n"
            "  * **✨ Recept 9 (`ez_h3_09_glamour_uncensored_skin_v1` — R-Rated Glamour / Dark-Fantasy utan Hardcore-bias)**: `A = Features\\Minimax_H3_Unlocked_V3` + `B = Theme\\HMNSFW-Extreme-Realism` | `Anatomy: 0.80 | Style: 0.45 | Alpha: 0.55` ➔ Slot 1: `0.65–0.80` rå (`0.50–0.60` SingularityV2), `Audio: 0.00`.\n"
            "* **🎛️ Dina 7 Färdigkalibrerade LoRA-Kombos i `EZ [05]` (`Rå UNet` / `SingularityV2 PRISM`)**:\n"
            "  * **Kombo 1 (Hollywood SFW & Suno MV)**: Slot 1 `ez_h3_01` (`0.80` / `0.55`, `Audio: 0.00`) + valfri Slot 2 `ez_h3_02` (`0.30` / `0.25`, `Audio: 0.00`).\n"
            "  * **Kombo 2 (Blockbuster Action & Dans)**: Slot 1 `ez_h3_01` (`0.65` / `0.48`, `Audio: 0.00`) + Slot 2 `ez_h3_02` (`0.70` / `0.50`, `Audio: 0.00`).\n"
            "  * **Kombo 3 (R-Rated Glamour & Valkyrie Dark-Fantasy)**: Slot 1 `ez_h3_09` (`0.75` / `0.55`) + Slot 2 `ez_h3_01` el. `02` (`0.40` / `0.30`) + valfri Slot 3 `breastplayjiggle_h3_v2` (`0.40` / `0.30`), alla `Audio: 0.00`.\n"
            "  * **Kombo 4 (Flagship Adult Cinema — Par)**: Slot 1 `ez_h3_03` (`0.75` / `0.55`, `Audio: 0.00`) + Slot 2 `ez_h3_04` (`0.55` / `0.42`, `Audio: 0.00`) + Slot 3 `ez_h3_05` (`Video: 0.60/0.45`, **`Audio: 0.85`**) + valfri Slot 4 specialist (`0.50/0.38`).\n"
            "  * **Kombo 5 (NSFW Solo + 100 % Rent Röstspår)**: Slot 1 `ez_h3_03` (`0.75` / `0.55`) + Slot 2 `ez_h3_04` (`0.60` / `0.45`) + Slot 3 `hmmasturbation_v2` (`0.68` / `0.50`, `Audio: 0.00`) + Slot 4 `Audio\\moawxx_000002000` (**`Video: 0.00` | `Audio: 0.80`**).\n"
            "  * **Kombo 6 (2D Anime AMV & Sakuga)**: Slot 1 `ez_h3_07` (`0.85` / `0.62`, `Audio: 0.00`) + valfri Slot 2 `ez_h3_02` (`0.35` / `0.28`, `Audio: 0.00`), `enable_frequency_polish = false` i `[08]`.\n"
            "  * **Kombo 7 (2D Cel-Shaded NSFW / Illustrious XL)**: Slot 1 `ez_h3_08` (`0.85` / `0.65`) + Slot 2 `breastplayjiggle_h3_v2` (`0.45` / `0.35`) + Slot 3 aktions-LoRA (`0.55` / `0.42`) + Slot 4 `moawxx` (`Video: 0.00 | Audio: 0.75`)."
        ),
    },
    "EN": {
        "howto": (
            "### 🗺️ 1. HOW-TO, 1-CLICK AUTO-WIRE, OPEN PROMPT INSPECTION & WIRING GUIDE (`[01]` ➔ `[15]`)\n"
            "* **1-Click Auto-Wire (All 15 Nodes)**: Right-click any EZ node and select **`⚡ Auto-Build & Wire Full EZ Cinematrix Pipeline (1-Click)`**. Automatically wires the complete studio chain:\n"
            "  * **Bus Chain (`cinematrix_bus`)**: `[09] Anatomy Dock ➔ [10] Civitai ➔ [11] Studio Note ➔ [12] Suno Studio ➔ [13] Omni-Reference ➔ [01] Canvas Ingest ➔ [02] Qwen3-VL ➔ [03] Image LoRA ➔ [04] Krea 2 Sampler ➔ [05] Video LoRA ➔ [06] Director ➔ [07] Joint AV Sampler ➔ [08] Cinema Vault` (+ `[14] Switchboard` & `[15] RefPack Builder`).\n"
            "* **🔍 100% Open Prompt Inspection & External Root `negative_prompts.txt` (`EZ [02]`, `[03]`, `[04]`, `[06]`)**:\n"
            "  * `krea2_image_prompt`, `h3_video_timeline_prompt`, `image_negative_prompt` (Image), and `video_negative_prompt` (Video) on **`EZ [02]`** are 100% open `STRING` outputs with dual Image/Video tabs inside `[02]`'s **NEGATIVE PROMPT & TIMELINE OVERRIDE HUD**.\n"
            "  * **Zero Hardcoding (`ez_cinematrix_core/negative_prompts.txt`)**: All automatic negative prompts are hot-reloaded **LIVE** from root **`negative_prompts.txt`** (7 editable sections: `[IMAGE_NEGATIVE]`, `[VIDEO_NEGATIVE]`, `[ANATOMY_AND_SUBJECT_GUARDS]`, `[AUDIO_AND_CAMERA_GUARDS]`, `[STYLE_NEGATIVES]`, `[ARCH_NEGATIVES]`, `[DIRECTOR_OVERRIDES]`). No ComfyUI restart needed — clearing any key disables it cleanly with zero hidden hardcoded fallbacks.\n"
            "  * **⚡ Optional NAG (`enable_nag`, `nag_scale`, `nag_tau`, `nag_alpha` in `EZ [04]` & `EZ [07]`)**: Enable **Normalized Attention Guidance (NAG)** on `CFG = 1.0` Turbo models (Krea 2 Turbo / Flux / MiniMax H3 Turbo) so separate image and video negatives remain active without contrast burn.\n"
            "* **📐 Important: `base_width`/`base_height` vs `final_width`/`final_height` (`[01]` ➔ `[04]` & `[06]`)**:\n"
            "  * **`base_width` & `base_height` (from `[01]`)**: Wire **only** to **`EZ [03]`** and **`EZ [04]`** (Stage 1 base sampling before 1.5x/2x latent upscale). Never wire `base_width`/`base_height` into `EZ [06]`!\n"
            "  * **`final_width` & `final_height` (from `[01]`)**: Wire to `final_width`/`final_height` on **`EZ [04]`** AND to **`video_width`/`video_height` on `EZ [06] Video Director`** so the video engine matches the full upscaled keyframe resolution.\n"
            "* **How to wire `EZ [13] Omni-Reference`**:\n"
            "  * **Into `[13]`**: Connect `cinematrix_bus` from **`[12] Suno`** (or `[11]` / `[10]`) into `cinematrix_bus` on **`[13]`**.\n"
            "  * **Out of `[13]` (into `[01] Canvas Ingest`)**: Connect `cinematrix_bus ➔ [01] cinematrix_bus`, plus `master_composite_image ➔ optional_image`, `person_reactor_image ➔ ref_image_2_person`, `clothing_ootd_image ➔ ref_image_3_clothing`, and `background_depth_image ➔ ref_image_4_background`.\n"
            "* **Master Duration Sync (`[12]` / `[02]` ➔ `[06]`)**: `master_duration` in **`EZ [02]`** is authoritative when `cinematrix_bus` is connected and syncs with **`EZ [12]`** according to `duration_sync_mode`.\n"
            "* **🛡️ Local-First LoRA Shield & Live Header Pills (`EZ [03]`, `EZ [05]` & `EZ [10]`, `remote_hub_mode = local_priority`)**:\n"
            "  * Selections made directly inside **`EZ [03]`** and **`EZ [05]`** now **always win per slot** by default (`🛡️ LOCAL CHOICES WIN`). Leftover LoRAs in **`EZ [10]`** (`⚡ HUB SENDING` / `💤 HUB IDLE`) can never silently overwrite active local slots via the bus, and only fill `None` slots unless `remote_hub_mode` is explicitly set to `hub_override` (`⚠️ [10] OVERRIDE ACTIVE`).\n"
            "* **Master Video Player in `[08]` vs Live MiniPyAV in `[07]`**: **`EZ [07]`** displays live MiniPyAV sampler frames, while **`EZ [08] Cinema Vault`** hosts the final **`🎬 MASTER VIDEO PLAYER`** (with `-f ffmetadata` long-prompt safety & pre-registered PyAV AAC stream)."
        ),
        "suno": (
            "### 🎵 2. `EZ [12]` SUNO MUSIC VIDEO, 1-CLICK LYRICS➔MV STORYBOARD (`➔ [02]`), `v44` 1-PASS LIP-SYNC & STRICT BYPASS\n"
            "* **👄 `v44` Uninterrupted 1-Pass Joint AV Lip-Sync & Silent Mouth Rest (`[02]`, `[06]`, `[07]`, `[12]`, `[13]`)**:\n"
            "  * Singing, rap, dialogue (`Spoken_Word`), local `.wav/.mp3` tracks, and `Slot [5]` reference video audio execute on an unbroken 1-pass MiniMax H3 Joint AV trajectory (`audio_noise_mask = 0.0`, zero synthetic `vis_cpu` box) with natural closed-mouth rest during silent intervals.\n"
            "* **🎬 `v42` + `v45`: 1-Click Lyrics-to-Music-Video Storyboard (`🎬 Build MV Prompt ➔ [02]`) with Reference Authority**:\n"
            "  * Directly inside the `EZ [12]` player HUD, choose **`🎬 Story-MV (Scene Cuts)`** (multi-scene editorial storyboard across Intro/Verse/Pre-Chorus/Chorus) or **`🎤 Scene-MV (Locked Camera)`** (locked camera framing for tight vocal lip-sync) and click **`🎬 Build MV Prompt ➔ [02]`**.\n"
            "  * Automatically fetches lyrics/tags/title from `suno_song_url_or_id` if `lyrics_or_prompt` is empty, uses local **LM Studio / Qwen3-VL** when online or the built-in bilingual (**SV/EN**) **Lyric-Imagery Storyboard Compiler** when offline, writes directly into **`EZ [02]` (`user_input`)**, and aligns `scene_continuity_mode` + `audio_soundtrack_mode`.\n"
            "  * Strips all raw quotation marks and translates lyrics into pure cinematic environments + `<Subject 1>` 32 kHz vocal lip-sync cues — preventing unwanted TTS narration or floating karaoke subtitles.\n"
            "* **🔄 Zero-Click Bus Handoff (`lyrics_to_mv_prompt_mode`) & 6th Output Pin (`music_video_prompt`)**:\n"
            "  * **`Auto` *(Default)***: When `user_input` in `EZ [02]` is left empty, `[02]` automatically stages the compiled lyrics storyboard — and in `v45` strictly honors `EZ [01]` `generation_mode` (`T2I` vs `I2I/I2V`) plus active reference images across both **`EZ [01]`** and **`EZ [13]`**. Also exposed on the 6th output pin **`music_video_prompt` (`STRING`)**.\n"
            "* **🔇 Strict 0% Bypass Isolation (`v40` — Dropdown, `Ctrl+B` & `Switchboard [14]`)**:\n"
            "  * Setting `source_mode = Bypass / Off`, bypassing/muting `[12]` (`Ctrl+B` / `Ctrl+M`), or toggling `enable_suno_music_12 = False` in **`EZ [14]`** clears and blocks session caches so leftover Suno URLs never leak audio into standard video scenes.\n"
            "* **🔗 Suno 2026 `.mp4` AAC / `.mp3` 48 kHz Stereo, Whisper ASR & Duration Sync (`duration_sync_mode`)**:\n"
            "  * Fetches 48 kHz Stereo Master audio (supporting Suno v5/v5.5 `chirp-fenix` `.mp4` AAC streams), runs local Whisper ASR (`SPOKEN_WORD` / `VOCAL_SONG` / `INSTRUMENTAL_MUSIC`), and syncs short slices or full-length songs (`up to 360s / 72 shots`)."
        ),
        "models": (
            "### 🧬 3. PRISM ORTHOGONAL SVD, DIALECT SANITIZER, TURBO-SHIELD & MINIMAX H3 (`FL2VA` VS `REF2VA`) (`[02]`–`[10]`)\n"
            "* **🧹 Automatic Krea 2 Prose Sanitizer & Pony/Illustrious Parenthesis Normalizer (`EZ [02]` & `EZ [03]`)**:\n"
            "  * **In `EZ [02]` & `EZ [03]` for `Krea 2 / Flux`**: Automatically strips SDXL/Pony weight brackets `(tag:1.25) ➔ tag`, prunes runaway relative-pronoun chains (`which is... that is...`), and converts comma-tag salad into cohesive camera prose so the T5/Qwen text encoder never suffers attention dilution.\n"
            "  * **In `EZ [03]` for `Pony V6 XL` & `Illustrious XL`**: Preserves explicit weight syntax `(tag:1.2)` while escaping unweighted parentheses `(medium) ➔ \\(medium\\)` so Dual CLIP-L/G never misinterprets literal tags as weight modifiers.\n"
            "* **💎 PRISM Spectral SVD Orthogonalization & Turbo-Shield (`EZ [03]`, `EZ [05]` & `EZ [10]`)**:\n"
            "  * **1) PRISM Multi-LoRA Subspace Orthogonalization (`[03]` & `[05]`)**: When stacking `Slot 1` (Character/Anatomy/NSFW) with `Slot 2..3` (Style/Lighting/Motion), `Slot 2..3` are automatically projected **orthogonally away** from `Slot 1`'s principal singular vectors ($U_1, V_1$ via Reduced QR + Core $r \\times r$ SVD). Secondary LoRAs never overwrite facial identity or micro-anatomy!\n"
            "  * **2) PRISM Stage-2 & Video Turbo-Shield (`[03]` & `[05]`)**:\n"
            "    * In **`EZ [03]`**, `IMG_krea2_raw_to_turbo_lora` (`0.90` in `stage2_model`) is projected orthogonally away from `style_lora_1..3` so Stage 2 refinement never washes out skin pores or NSFW micro-anatomy.\n"
            "    * In **`EZ [05]`**, `VID_minimax_h3_turbo_v4_step600_pruned_comfyui` (`1.00`) is projected orthogonally away from `video_lora_1..3` (on both `FL2VA` and `Ref2VA`) so a `0.25` detail/anatomy LoRA retains 100% fidelity without being drowned out by the `1.00` Turbo LoRA.\n"
            "  * **3) PRISM Multi-LoRA Stack Scaling (`EZ [10]`)**: Automatically scales combined LoRA energy (`88%` for 2 LoRAs, `78%` for 3 LoRAs) to prevent latent saturation.\n"
            "* **🖼️ Curated Krea 2 Image Models for `EZ [03]` & `EZ [04]` (16 GB RTX 40/50 Blackwell — with `EZ-03-TURBO-GUARD`)**:\n"
            "  * **🛡️ Automatic Double-Turbo Protection (`EZ-03-TURBO-GUARD` + `EZ-04-TURBO-GUARD`)**: Selecting any **baked-in Turbo** Krea 2 checkpoint (`*Turbo*`, `NVFP4Turbo`, `Dasiwa...V2Turbo`) automatically detaches the external Stage-2 Turbo LoRA (`0.00`), locks `sampling_mode = turbo_fixed`, and clamps `EZ [04]` `CFG ➔ 1.0` (`max 8 steps`) to prevent contrast burn!\n"
            "  * **🏆 RAW Checkpoints (Non-Turbo — run in `raw_dynamic` WITH Stage-2 Turbo LoRA `ON`, `CFG 3.5–4.5`)**:\n"
            "    * **#1 Pure Reference Base & Heavy LoRA Stacks (`~12.5 GB`)**: **`krea-2-raw-int8-convrot.safetensors`** *(Hadamard ConvRot INT8 — zero merge bias)*.\n"
            "    * **#2 Best Cinematic Photorealism, Skin & Portraits (`~12.5 GB`)**: **`museByStableYogi_v35Int8Extended.safetensors`** *(supersedes `realismByStableYogi_v30`)*.\n"
            "    * **#3 Best Uncensored / NSFW Anatomy (`~12.5 GB`)**: **`snofsSexNudesAndOther_krea2RawV14_int8.safetensors`** *(supersedes `V13D` & `lustify_v10Krea2`)*.\n"
            "  * **⚡ BAKED-TURBO Checkpoints (`EZ-03-TURBO-GUARD` auto-locks `turbo_fixed`, `CFG 1.0` & `4–8 steps`)**:\n"
            "    * **#4 Fastest RTX 50-Series Blackwell Specialist (`~7 GB` native FP4!)**: **`museByStableYogi_v25NVFP4Turbo.safetensors`** *(5th-gen FP4 Tensor Core acceleration)*.\n"
            "    * **#5 Fast Character & NSFW Turbo (`~12.5 GB`)**: **`DasiwaKrea2TurboRaw_cutedisasterV2Turbo_full_int8.safetensors`** *(skip unquantized `~24 GB` BF16 duplicates and `INT8+INT4+FP8` mixed quants)*.\n"
            "* **🎨 True Flat 2D Cel-Anime (`style_target = anime / cartoonish`) — Krea 2 vs Illustrious XL (`EZ [02]`–`[04]`)**:\n"
            "  * **1) 2D Anime on Krea 2 (`EZ-03-ANIME-TURBO-BYPASS` + Negative Anti-3D Slider)**:\n"
            "    * Select **`krea-2-raw-int8-convrot.safetensors`** in `EZ [03]` (`EZ [03]` automatically bypasses photorealistic `krea2_raw_to_turbo` in `anime`/`cartoonish` and mutes positive 3D/realism LoRAs).\n"
            "    * **Negative Anti-3D Slider**: Set `real_3d_krea2_loraholic` or `snofs_photoSlider` to **`-0.35`** — negative weights (`< 0`) pass through intact to subtract 3D shading! Set `i2i_denoise = 0.78 – 0.85` and `enable_frequency_polish = false` in `EZ [04]`.\n"
            "  * **2) Plug-and-Play Multi-Architecture Autopilot for Illustrious XL, Pony V6 XL, SDXL 1.0, Flux.1 & Qwen-Image (`EZ-04-MULTIARCH-AUTO`)**:\n"
            "    * While **Krea 2 remains our #1 Flagship** (3-stage Raw➔Turbo➔Polish), selecting any **Illustrious XL**, **Pony**, **SDXL 1.0**, or **Flux.1 Dev/Schnell** model in **`EZ [03]`** (or via **`EZ [10]`**, supporting Civitai URLs, `#ModelID` like `#827184` for `WAI-illustrious-SDXL v17`, and filename aliases) automatically pairs the right CLIP (`CLIP Skip -2` Dual CLIP-L/G for Pony/Illustrious; Dual CLIP-L + T5-XXL for Flux) + VAE (`4ch SDXL` / `16ch ae.safetensors`), strips cross-arch LoRAs, clamps `>1.35 MP` 4ch latents to `~1.1 MP`, and switches `EZ [04]` to Single-Stage (`stage2_steps = 0`, `handoff_percent = 100%`: **Illustrious `CFG 4.5`**, **Pony `CFG 5.5`**, **SDXL `CFG 5.0`**, **DMD2 `CFG 1.2`**, **Flux `CFG 1.0`**).\n"
            "  * **3) Dual Dark-Fantasy Engines (`dark-fantasy-real` vs `dark-fantasy-cgi`), Weight-Free DiT Negatives (`negative_prompts.txt`) & `EZ-03-ANTI3D-GUARD`**:\n"
            "    * **`dark-fantasy-real`** *(Live-Action ARRI Alexa 65 Grimdark — The Witcher / Nosferatu)*: Anamorphic `35mm f/1.8` deep Z-axis bokeh, real biological pores (`0.92x` photoreal LoRAs in `[03]`, `1.0x` in `[05]`), practical Weta-grade horns/forged dark steel, governed via weight-free `negative_prompts.txt` (`[STYLE_NEGATIVES] -> dark-fantasy-real`, zero legacy `:1.90` weights that cause dark skin blotches).\n"
            "    * **`dark-fantasy-cgi`** *(Diablo IV / Blur Studio Pre-Rendered 3D Cutscene)*: Offline path-traced 3D VFX, sculpted demonic horns/engraved gothic armor, volumetric multi-plane fog/embers (`0.65x` micro-texture in `[03]` & `[05]`), governed via weight-free `negative_prompts.txt` (`[STYLE_NEGATIVES] -> dark-fantasy-cgi`) while preserving full 3D VFX shaders.\n"
            "    * **`EZ-03-ANTI3D-GUARD`**: Automatically detaches any leftover negative Anti-3D slider (`-0.35`) when switching from `anime` to 3D/photoreal styles.\n"
            "* **🎯 Which MiniMax H3 model should I use: `FL2VA` (`production_mode = I2VA`) or `REF2VA` (`production_mode = REF2VA`)?**\n"
            "  * **0 MB Extra VRAM (Smart Lazy-Loading in `[05]`)**: Keep **both** slots populated in **`EZ [05]`** (`video_unet_name` + `video_unet_ref2va`). Only the active slot selected in **`EZ [06]`** is loaded into VRAM.\n"
            "  * **🥇 Choice 1 (Default — 90% of scenes): `production_mode = I2VA` (`video_unet_name` = `FL2VA` / `Singularity` / `Hybrid`)**: Locks Krea 2 keyframe from `[04]` as exact pixel frame 0 + injects the **`allan_ballan` Multi-Zone Anatomical Atlas** into `Qwen3-VL 32B`.\n"
            "  * **🥈 Choice 2 (Freer Camera / Character-LoRA Mode): `production_mode = REF2VA` (`video_unet_ref2va` = `Ref2VA`)**: Feeds **`<Picture 1>`** (Full Keyframe), **`<Picture 2>`** (Face/Eyes/Hair crop), and **`<Picture 3>`** (Torso/Bust/Pelvis crop) into DiT Self-Attention.\n"
            "* **📦 Curated HuggingFace Repository & Best Models, VAE, CLIP & LoRAs for `EZ [05]` (16 GB+ RTX 40/50)**:\n"
            "  * **🔗 HuggingFace Main Repo (UNets & VAEs)**: `https://huggingface.co/DeepBeepMeep/MiniMax-H3/tree/main`\n"
            "  * **🔗 HuggingFace LoRA Vault (`loras/`)**: `https://huggingface.co/DeepBeepMeep/MiniMax-H3/tree/main/loras`\n"
            "  * **🏛️ Recommended Video UNets (`ComfyUI/models/diffusion_models/H3/`)**:\n"
            "    * **#1 Realism/NSFW (Baked Turbo — keep external Turbo LoRA `OFF`)**: `10Eros_Max_SingularityV2_PRISM2_PikaFlex_0.85_int8HQ.safetensors` *(or `1.00_int8HQ` for maximum motion amplitude)*.\n"
            "    * **#2 100% VRAM-Resident Blackwell Rocket (`13.8 GB`, Baked 8-Step QAD Turbo — keep external Turbo LoRA `OFF`)**: `FastH3-Omni-NVFP4-QAD-pruned_rank8_nvfp4.safetensors` *(supports both `I2VA` & `REF2VA` with 0 MB PCIe swap on 16 GB GPUs)*.\n"
            "    * **#3 Pure Non-Turbo Base UNet (Run WITH external Turbo LoRA `ON`)**: `h3ErosMax_beta5_3185154.safetensors` or `MiniMax-H3-FL2VA-pruned_int8_convrot.safetensors` (`22.1 GB`).\n"
            "    * **#4 Best `REF2VA` Models (`video_unet_ref2va`)**: `dasiwa_minimax_h3_ref2va_v5xs_pruned_graviton_int8_row-wise_convrot_runtime_mixed.safetensors`, `10erosMaxInt8Ref2va_v11.safetensors`, or `Minimax-h3_Singularity_ref2va_v2_pruned_int8_convrot.safetensors` (`21 GB`).\n"
            "  * **🧩 Mandatory Companion Stack (`CLIP`, `Video-VAE` & `Audio-VAE` in `EZ [05]`)**:\n"
            "    * **`video_clip_name` (`models/text_encoders/H3/`, `clip_type = minimax`)**: **`qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors`** — *#1 Gold Standard (32B 5120-dim AWQ/NVFP4 Text Encoder, hardware-accelerated on RTX 50-series Tensor Cores)*.\n"
            "    * **`video_vae_name` (`models/vae/H3/`)**: **`MiniMax-H3-video_vae_fp16.safetensors` (`5.21 GB`)** *(or `minimax_h3_video_vae_bf16.safetensors`)* — *#1 Must-Have! Pure 16-bit 3D Video VAE that eliminates 8-bit (`int8_convrot`) rounding, contrast, and background drift across multi-window `decode ➔ encode` handoffs* *(Lightweight backup: `minimax_h3_video_vae_fp8mix.safetensors` `2.79 GB`).*\n"
            "    * **`audio_vae_name` (`models/vae/H3/`)**: **`MiniMax-H3-audio_vae_fp32.safetensors` (`605 MB`)** — *#1 Gold Standard in full FP32 for phase-pure 32 kHz vocals, lip-sync & foley.*\n"
            "  * **⚡ Top Video LoRAs (`ComfyUI/models/loras/H3/`)**:\n"
            "    * **#1 Best Step-Distilled Turbo LoRA (Non-Turbo UNets ONLY, `8–10 steps`, `CFG 1.0–1.2`)**: **`minimax_h3_dmad_8step_full_critic_lora_bf16.safetensors` (`1.38 GB`)** — *Adversarial Full-Critic distillation outperforming legacy `step600` and `lightx2v` in choreography amplitude, lip-sync, and natural skin contrast* *(6-step option: `pika_h3_flex_fl2va_6step_v1_bf16.safetensors` `1.38 GB`).*\n"
            "    * **#2 Micro-Detail & Sharpness Booster (Safe on ALL UNets incl. PikaFlex/10Eros!)**: **`minimax_h3_lms_v1.0_r64.safetensors` (`1.24 GB`, LMS-Sharp v1.0 Rank 64)** — *Use in `video_lora_1`/`2` at `0.20 – 0.30` strength for crisp eyes, glasses, skin pores, and room textures.*\n"
            "    * **#3 Motion & Reasoning**: `H3_VBVR_Pro_attn_only.safetensors` (`0.35 – 0.45` strength; cumulative LoRA budget auto-guarded `≤ 0.85` by `EZ [05]`).\n"
            "    * **🚫 Skip on 16 GB VRAM**: `40–66 GB *_bf16` UNets, `*_heads_bf16.safetensors` (`44 MB`, WanGP-only), `MiniMax-H3-Image-*` (use Krea 2 in `[03]/[04]`), and `pdmd_2nfe` (2-step)."
        ),
        "upscale": (
            "### 🚀 4. `v45` `SEEDVR2` TEMPORAL DIFFUSION UPSCALE, `v41` PURE `4x➔2x` SPANDREL, `1x SKIN` & `RIFE IFNet` (`[08]` & `[10]`)\n"
            "* **🧬 NEW (`v45`): Native `SeedVR2` Temporal Video Diffusion Upscaler in `EZ [08] Cinema Vault` (`models/SEEDVR2/`)**:\n"
            "  * Select **`SEEDVR2/seedvr2_ema_3b_fp8_e4m3fn.safetensors`** (16 GB RTX 5070 Ti sweet spot) or **`SEEDVR2/seedvr2_ema_7b_fp8_e4m3fn.safetensors`** + **`ema_vae_fp16.safetensors`** (3D Causal Video VAE) in `upscale_model_name` on **`EZ [08]`** (100% backward-compatible; default remains `None`).\n"
            "  * Executes cut-isolated `4n+1` temporal batches **on 24 FPS frames BEFORE `RIFE` `2x` optical-flow interpolation** (`24 ➔ 48 FPS`) with zero fake bicubic/Lanczos substitution.\n"
            "* **📥 Hardware-Optimal Auto-Download & Strict `Safetensors > GGUF` Law (`EZ [10]` & `EZ [08]`)**:\n"
            "  * Missing `SeedVR2`, `RIFE` (`rife49.pth`), base, or LoRA weights auto-fetch hardware-matched precision (`FP8` for 16 GB Tier 1; `FP16`/`BF16` for 24 GB+). **`.safetensors` is always prioritized over `.gguf`** — `.gguf`-only assets require an explicit 2-click active user confirmation in `EZ [10]` (`allow_explicit_gguf`).\n"
            "* **💎 `v41 Pure Model Signal` — 100% Pure Spandrel Neural Upscale & `enable_frequency_polish = false` Default**:\n"
            "  * `2x`/`4x` Spandrel upscalers (**`4x-ClearRealityV1.pth`** `4x➔2x`) deliver **100% undiluted neural sharpness** and `enable_frequency_polish = false` is default in both `EZ [04]` and `EZ [08]`.\n"
            "* **🎞️ Cut-Aware Native RIFE v4.7/v4.9 `IFNet` (`rife49.pth` / `rife47.pth`) with `hard_cut_pair_indices`**:\n"
            "  * Loads native PyTorch `IFNet` weights and automatically skips registered scene-cut boundaries (`hard_cut_pair_indices`)."
        ),
        "tips": (
            "### 💡 5. TIPS & TRICKS: `v47`–`v49` SLOT [5] EVENT-TO-PROMPT, TIMED ENTRY, 3D POSE-BRIDGE, SCENE CUTS & CAMERA\n"
            "* **🎯 NEW (`v47`–`v49`): How to Drive Any Character with a Reference Video in `EZ [13] Slot [5]` (Step-by-Step)**:\n"
            "  * **1) Base Setup (`EZ [01]` + `EZ [13]`)**: Set `generation_mode = I2I / I2V (Use Source Image)` in **`EZ [01]`**. Load your character start frame in **`EZ [13] Slot [1]`** (plus optional `Slot [2]` Face-ID, `Slot [3]` Outfit, `Slot [4]` Background) and select your clip in **`slot5_reference_video`**.\n"
            "  * **2) Pick the Right `slot5_focus_mode` in `EZ [13]`**:\n"
            "    * **`VLM_Action_And_Event_To_Prompt_Only (Pure Prompt Motion & Events — Zero Latent Bleed)`**: 100% blind 2-pass Qwen3-VL choreography/event extraction (`Pass A ➔ Pass B`) with **0% 3D-VAE pixel/silhouette bleed**. Ideal when the reference video shows a completely different person, framing, or setting!\n"
            "    * **`Hybrid_VLM_Event_Prompt + Gentle_Latent_Pulse (Prompt Story + Soft Timing)`**: Pairs blind VLM event storytelling with a soft `0.22x` latent timing pulse.\n"
            "    * **`Latent_3DVAE_Motion_Capture + RCNN_Centroid_Align (Optimal MoCap)`** (`slot5_motion_strength = 0.55–0.75`): Chroma-neutral (`Cr/Cb = 0`) 3D-VAE motion capture + automatic cosine pose ramp (`cross_slot_pose_divergence`) and **`Adaptive State-Shift VL Lock`** (anchors `Qwen3-VL 32B` in `[07]` to `self._handoff_kf` across post-shift windows so state/wardrobe/posture changes never snap back to `Frame 0`).\n"
            "  * **3) Timed Surprise / Delayed Entry (`slot5_timeline_entry_sec` in `EZ [13]`)**:\n"
            "    * **`0.0` *(Default)***: Reference video action begins immediately at `00:00` (`Shot 1`).\n"
            "    * **`> 0.0` *(e.g. `10.0` on a `20s` timeline)***: From `0–10s` (`Shot 1–2`), `<Main_Subject 1>` performs your prompt in `EZ [02]` (e.g. standing upright speaking or singing a Suno track from `EZ [12]`). At `10.0s` (`Shot 3`), the `Slot [5]` event and 3D posture phase in seamlessly without a hard cut!\n"
            "  * **4) Continuous 3D Kinematic Pose-Bridge & Auto Framing Follow (`v49` — Zero Hardcoded Poses)**:\n"
            "    * Whenever `Slot [1]` and `Slot [5]` differ in 3D posture/elevation (e.g. upright in `Slot [1]` vs kneeling, leaning forward, on hands and knees, or reclining in `Slot [5]`), `EZ [13]` measures continuous 3D envelope divergence (`cross_slot_pose_divergence`), synthesizes a smooth transitional movement, and unlocks **Smooth Center-of-Mass Framing Follow** from `slot5_timeline_entry_sec` onward even if `allow_camera_movement` was `false`!\n"
            "  * **5) Universal Spatial Affordance Physics (`v49` — Zero Hallucinated Furniture)**:\n"
            "    * **Explicit object in `EZ [02]`**: Writing *\"onto a bed\"*, *\"on a sofa\"*, or *\"against a car\"* transitions `<Main_Subject 1>` onto that exact object (smoothly revealing it in-frame if initially outside `Slot [1]`'s tight crop).\n"
            "    * **No support object named in `EZ [02]`**: `Qwen3-VL` inspects `Slot [1]` (`Image #1`) — if a real physical structure (wall, pillar, car, railing, counter) is visibly within reach, `<Main_Subject 1>` braces against it; otherwise **zero invisible furniture is hallucinated** and `<Main_Subject 1>` transitions directly onto the existing floor/ground plane via biomechanical self-support (palms, knees, shins, elbows, forearms, hips, back).\n"
            "  * **6) `v51` `REF2VA` UNet Guard, `Rhythm_And_Dance` Sync & Zero-Bleed MoCap (`[02]`, `[06]`, `[07]`, `[13]`)**:\n"
            "    * **`REF2VA` vs `I2VA`**: `REF2VA` requires a dedicated `ref2va` UNet in `EZ [05]` (`Minimax-h3_Singularity_ref2va_v2...`). When `video_unet_ref2va` is set to `Same as Primary (fl2va)`, `EZ [06]` automatically falls back to **`I2VA`** Frame-0 anchoring so stage lighting and identity never collapse after `00:06`!\n"
            "    * **`Rhythm_And_Dance` in `EZ [12]`**: Automatically aligns `EZ [02]` to `instrumental_bgm_no_vocals` (unless singing is explicitly requested in your prompt) while keeping Step-0 Negative Guard (`CFG 1.85 ➔ 1.0`) active with re-pinned 32 kHz Suno audio and 0% background bleed in `Latent_3DVAE_Motion_Capture`.\n"
            "* **🧪 External `negative_prompts.txt`, Separate Image/Video Negatives & Optional NAG at `CFG = 1.0` (`[02]`, `[03]`, `[04]`, `[06]`, `[07]`)**:\n"
            "  * **Edit `ez_cinematrix_core/negative_prompts.txt` directly**: Zero hardcoded negative prompts remain inside any Python node — all 7 sections (`[IMAGE_NEGATIVE]`, `[VIDEO_NEGATIVE]`, `[STYLE_NEGATIVES]`, `[ARCH_NEGATIVES]`, `[ANATOMY_AND_SUBJECT_GUARDS]`, `[AUDIO_AND_CAMERA_GUARDS]`, `[DIRECTOR_OVERRIDES]`) hot-reload live without restarting ComfyUI using 100% weight-free DiT syntax.\n"
            "  * **Separate Image vs. Video Negatives + NAG**: `image_negative_prompt` stays lean for Krea 2 / Flux / MOSS (preventing dark skin blotches), while `video_negative_prompt` carries temporal limb-continuity guards (`missing arm, vanishing limb`). Enable **`enable_nag = true`** (`nag_scale = 3.0–5.0`, `nag_tau = 2.5`, `nag_alpha = 0.25`) in `EZ [04]` / `EZ [07]` for effective negative guidance at `CFG = 1.0`.\n"
            "* **🎬 `v40` Universal Framing Isolation & `v41` Pure VAE Decode (`[02]`, `[04]`, `[06]`, `[07]`)**:\n"
            "  * Exterior/aerial windows stay 100% free of reference characters with lossless 24c post-cut tail handoffs, `EZ [04]` outputs 100% pure VAE pixels (`handoff_percent = 55.00–65.00%`, `stage3_handoff_percent = 88.00–92.00%`, `i2i_denoise = 0.70–0.78`), and `EZ [02]` scales dynamically up to **`360s` / `72 shots`**."
        ),
        "omniref": (
            "### 🖼️ 6. `EZ [13]` OMNI-REFERENCE 5-SLOT STUDIO (`v49` 3D POSE-BRIDGE), `EZ [01]` MODE AUTHORITY, `EZ [14]` SWITCHBOARD & `EZ [15]` REFPACK BUILDER\n"
            "* **🎯 `v45` Authoritative `EZ [01]` `generation_mode` & Suno MV Reference Preservation (`[01]`, `[12]` & `[13]`)**:\n"
            "  * **`T2I (Empty Canvas)` in `EZ [01]`** is strictly authoritative regardless of ComfyUI execution order (`[13] ➔ [01]` or `[01] ➔ [13]`), blocking upstream reference images from leaking into `[02]`/`[04]`/`[06]`.\n"
            "  * **`I2I / I2V (Use Source Image)` in `EZ [01]`** is never overwritten by an empty `[13]`, and **`EZ [12]` Suno MV Compiler (`Auto`)** detects active references across both `[01]` and `[13]` to lock character identity throughout music videos.\n"
            "* **🧼 `v41` + `v49` 100% Unaltered Reference Pass-Through (`Slot [1]`–`[5]`) + Blind Event-to-Prompt & Timed Entry**:\n"
            "  * **Zero synthetic pixel manipulation**: Every image (`Slot [1]`–`[4]`) and reference video (`Slot [5]`) passes **100% razor-sharp and authentic** to `Qwen3-VL [02]`, `Krea 2 [04]`, and `MiniMax H3 Ref2VA [07]`.\n"
            "  * **`Slot [5]` Motion & Event Controls (`v47`–`v49`)**: Schedule mid-clip action entry via **`slot5_timeline_entry_sec`** (`0.0–300.0s`), choose **`VLM_Action_And_Event_To_Prompt_Only`** (0% latent bleed), **`Hybrid_VLM_Event_Prompt + Gentle_Latent_Pulse`**, or **`Latent_3DVAE_Motion_Capture`**, and let `cross_slot_pose_divergence` automatically bridge any 3D posture difference with Universal Spatial Affordance (see Chapter **5. Tips & Tricks**).\n"
            "* **📦 `EZ [15]` Cinematrix RefPack Builder (`ComfyUI/models/refpacks/*.safetensors` ➔ `EZ [13]`)**:\n"
            "  * Encodes multi-slot visual references (`character_1..3`, `outfit`, `location`, `item`, `style`) and optional `voice_audio` (`audio_vae`) once into a BExplains-compatible `.safetensors` RefPack with an automatic `.png` contact-sheet preview loaded directly in **`EZ [13]`**.\n"
            "* **🎛️ `EZ [14]` Cinematrix Pipeline Switchboard & Tier-Coupled DevOps Thermal Shield (`Tier 1`–`Tier 4`)**:\n"
            "  * 1-click `IMAGE ONLY`, `FULL STUDIO`, and `VIDEO ONLY` modes + 6 per-module switches (including strict `enable_suno_music_12` bypass) with 0 MB wasted VRAM.\n"
            "  * **Hardware Silicon Tier (`Tier 1`–`4`) vs. Purchase License Tier (`$0` / `$49` / `$99`)**: Physical GPU auto-scaling (`16 GB` up to `80 GB+ Multi-GPU`) is active in **all** editions with zero VRAM throttling. Purchase tier solely governs the encrypted PRO suite (`PRO Bas $49` = perpetual `v3.x` + 12m updates + Solo Workstation; `PRO Gold VIP $99` = lifetime all future majors `v3/v4/v5+` + Commercial Agency & Studio Rights)."
        ),
        "basics": (
            "### 🎓 7. BASICS — BEGINNER'S GUIDE TO COMFYUI, MODEL TYPES, LORA/DORA, PRISM FOUNDRY & RESOURCE FILES\n"
            "* **🖥️ 1) ComfyUI Basics & Color-Coded Wires**:\n"
            "  * **Purple (`MODEL`)** = UNet/DiT brain, **Yellow (`CLIP`)** = Text Encoder, **Orange (`CONDITIONING`)** = Encoded prompt vectors, **Pink (`LATENT`)** = Compressed latent tensor, **Red (`VAE`)** = Latent-to-Pixel decoder, **Blue (`IMAGE`)** = RGB tensor, **Green (`MINIMAX_GUIDE` / `cinematrix_bus`)** = EZ Cinematrix master bus across `[01]`–`[15]`.\n"
            "* **🏛️ 2) Model Types**: **Krea 2 (Flux/Qwen-DiT)**, **Flux.1 Dev/Schnell**, **SDXL 1.0**, **Pony V6 XL (`clip_type = pony`)**, **Illustrious XL (`clip_type = illustrious`)**, and **MiniMax H3 (`FL2VA` vs `Ref2VA`)**.\n"
            "* **🧩 3) LoRA, DoRA & PRISM Orthogonal SVD (`[03]`, `[05]` & `Model Foundry`)**:\n"
            "  * **LoRA & DoRA**: Load in standard slots in `[03]` and `[05]`, protected by **PRISM Orthogonal SVD** & **Turbo-Shield**.\n"
            "  * **🏛️ EZ Model Foundry & LoRA Lab (in DevOps Studio — Station 3 `BF16` / `I64` Alpha / Zero-Up Kaiming Guard / Anti-3D)**: 5-station laboratory for Dataset Curation, LoRA/DoRA Training, **Gold Epoch Selection** via PRISM Effective Rank Entropy & Condition Number ($\\kappa = \\sigma_1 / \\sigma_k$), native **`BF16`/`FP16`/`FP32` + `I64` `.alpha` SafeTensors I/O**, **Zero-`lora_up` Kaiming Noise Guard**, **automatic single-sided H3 orphan audio-key stripping**, **Multi-Rank (`r_a != r_b`) PRISM Orthogonal SVD Merging**, **Signed Negative Anti-3D Slider Subtraction (`-1.0 .. +1.0`)**, and **Cross-Architecture Guard (`ARCH_MISMATCH`)**.\n"
            "* **📄 4) Root Resource Files (`ez_cinematrix_core/`)**:\n"
            "  * **`negative_prompts.txt`**: Central live-reloaded text file controlling all automatic image, video, style, architecture, and director negative prompts (zero hardcoded node defaults — edit & save without restarting ComfyUI).\n"
            "  * **`system_prompt_light.txt` / `allan_ballan_core.enc`**: System prompt matrix for `EZ [02]` (editable Freemium `.txt` vs encrypted PRO matrix)."
        ),
        "prism_recipes": (
            "### 🧬 8. THE 9 PRISM MERGE RECIPES (`ez_h3_01`–`09`), 7 `EZ [05]` LORA COMBOS & AUDIO/MOTION RULES\n"
            "* **🛡️ Core Calibration Rules in `EZ [03]`, `EZ [05]` & `EZ [10]`**:\n"
            "  * **Local-Priority Shield (`remote_hub_mode = local_priority` — `🛡️ LOCAL CHOICES WIN`)**: Your local model and LoRA selections in `EZ [03]` and `EZ [05]` always win per slot over `EZ [10] Civitai Hub` (`[10]` may only populate empty `None` slots unless you manually switch `remote_hub_mode` to `hub_override`).\n"
            "  * **Raw Base UNet vs Baked PRISM/Turbo UNet (`SingularityV2_PRISM2` / `FastH3`)**: Use full recipe weights (`0.70–0.90` in Slot 1) + `ez_h3_06_dmad_pika_turbo_8step_v1` `ON` (`0.95–1.00`) on raw UNets (`PinkCherry`, `h3ErosMax`, `FL2VA-pruned`). On baked PRISM/Turbo UNets (`10Eros_Max_SingularityV2_PRISM2_PikaFlex`), reduce LoRA weights by **~25–30%** (`0.50–0.65` in Slot 1), keep `enable_video_turbo_lora = OFF`, and run `shift_video = 5.0`, `shift_audio = 3.0`, `8 steps`, `CFG 1.0`.\n"
            "  * **Audio-Mute Strip (`lora_X_audio_strength = 0.00`)**: Keep `Audio = 0.00` on all visual merges (`ez_h3_01`–`04`, `07`–`09`, `LMS`, `breastplayjiggle`) so `EZ [05]` physically strips `audio_in`/`a_attn`/`a_block` keys before injection. Only set `Audio = 0.75–1.00` on `ez_h3_05_sexgod_vocal_drive_v1`, `Audio\\moawxx_000002000`, and `ez_h3_06` Turbo.\n"
            "* **⚗️ All 9 PRISM Orthogonal SVD Merge Recipes (`PRISM_ORTHOGONAL_SVD`, `BF16`)**:\n"
            "  * **01 `ez_h3_01_cinema_physics_core_v1`**: `H3_VBVR_Pro_attn_only` + `minimax_h3_lms_v1.0_r64` (`0.85 / 0.40 / 0.60`) — SFW Cinema & Suno MV Primary Anchor.\n"
            "  * **02 `ez_h3_02_kinetic_combat_motion_v1`**: `H3_Combat_V2` + `H3_Motion_BoosterV2` (`0.80 / 0.45 / 0.60`) — Action, Dance & Camera Motion.\n"
            "  * **03 `ez_h3_03_mystic_skin_realism_v1`**: `MysticXXX_MMH3-V5` + `HMNSFW-Extreme-Realism` (`0.85 / 0.40 / 0.60`) — Photoreal Skin & NSFW Primary Anchor.\n"
            "  * **04 `ez_h3_04_intimate_anatomy_jiggle_v1`**: `HMPussyV2` + `breastplayjiggle_h3_v2` (`0.80 / 0.45 / 0.60`) — Micro-Anatomy & Soft-Body Physics (Slot 2).\n"
            "  * **05 `ez_h3_05_sexgod_vocal_drive_v1`**: `SexGod_NaughtyTimes_v3` + `moawxx_000002000` (`0.80 / 0.75 / 0.60`) — Joint-AV Motion + Vocal Drive (`Audio: 0.85`).\n"
            "  * **06 `ez_h3_06_dmad_pika_turbo_8step_v1`**: `minimax_h3_dmad_8step_full_critic` + `pika_h3_flex_turbo_8step` (`0.80 / 0.35 / 0.85`) — Locked 8-Step Hybrid Turbo (`EZ-05-TURBO-GUARD` safe).\n"
            "  * **07 `ez_h3_07_sakuga_anime_physics_v1`**: `H3_VBVR_Pro_attn_only` + `H3_Motion_Booster_anime` (`0.75 / 0.55 / 0.55`) — SFW 2D Anime & AMV Sakuga.\n"
            "  * **08 `ez_h3_08_anime_nsfw_sakuga_v1`**: `NSFW_ANIME_H3_V16` + `H3_Motion_Booster_anime` (`0.85 / 0.45 / 0.55`) — Illustrious XL 2D NSFW + Sakuga.\n"
            "  * **09 `ez_h3_09_glamour_uncensored_skin_v1`**: `Minimax_H3_Unlocked_V3` + `HMNSFW-Extreme-Realism` (`0.80 / 0.45 / 0.55`) — R-Rated Glamour & Dark-Fantasy without hardcore bias."
        ),
    },
    "JA": {
        "howto": (
            "### 🗺️ 1. 配線ガイド・ワンクリック自動配線・プロンプト直接確認 & 解像度ルーティング (`[01]` ➔ `[15]`)\n"
            "* **ワンクリック自動配線 (全15ノード)**: 任意のEZノードを右クリックし、**`⚡ EZ Cinematrix 全15ノードをワンクリック自動構築・配線`** を選択します (`[09] ➔ [10] ➔ [11] ➔ [12] ➔ [13] ➔ [01] ... ➔ [08]` + `[14]` & `[15]`)。\n"
            "* **🔍 オープンプロンプト出力 & ルート `negative_prompts.txt` (`EZ [02]`/`[03]`/`[04]`/`[06]`)**: `krea2_image_prompt`、`h3_video_timeline_prompt`、独立した `image_negative_prompt` / `video_negative_prompt` は100%オープン出力。すべての自動ネガティブプロンプトはルート直下の **`negative_prompts.txt`** からライブ読み込み（ノード内ハードコードゼロ・再起動不要）され、`CFG=1.0` Turbo向けに `EZ [04]`/`[07]` で **NAG (`enable_nag`)** を選択可能です。\n"
            "* **📐 解像度の配線 (`[01]` ➔ `[04]` & `[06]`)**: `[01]` の `final_width` と `final_height` を `[04]` および **`[06] Video Director` の `video_width`/`video_height`** に接続します。"
        ),
        "suno": (
            "### 🎵 2. `EZ [12]` SUNO MV・ワンクリック歌詞➔MVプロンプト (`➔ [02]`)・`v44` 1パス高精度リップシンク & 完全バイパス\n"
            "* **🎬 ワンクリック歌詞➔MVストーリーボード (`🎬 MVプロンプト作成 ➔ [02]`) & `v44`/`v45` 同期**: 歌詞から `ストーリーMV (カット切替)` または `シーンMV (カメラ固定)` を生成し `EZ [02]` へ送信 (`[01]`/`[13]` 参照キャラ保護・1パス Joint AV リップシンク・無音時の自然な口閉じ)。`Bypass / Off` や `Ctrl+B` 時はSunoキャッシュを100%遮断します。"
        ),
        "models": (
            "### 🧬 3. PRISM 直交SVD・KREA 2散文サニタイザー・TURBO-SHIELD & MINIMAX H3 (`[02]`–`[10]`)\n"
            "* **🧹 Krea 2 散文サニタイザー & Pony/Illustrious 括弧正規化 (`[02]` & `[03]`)**: Krea 2/Fluxでは `(tag:1.2)` の重み括弧と冗長な関係代名詞節を自動除去して自然言語カメラ散文に整形し、Pony/Illustriousでは重みなし括弧 `\\(medium\\)` を自動エスケープします。\n"
            "* **💎 PRISM 直交SVD部分空間アライメント & Turbo-Shield (`[03]`, `[05]`, `[10]`)**: サブLoRA (`Slot 2..3`) や加速Turbo LoRAをメインLoRA (`Slot 1`) の主特異ベクトル空間と直交投影し、肌の毛穴・顔立ち・微細構造を100%保護します。\n"
            "* **🖼️ 推奨 Krea 2 画像モデル (`EZ [03]`/`[04]`, `EZ-03-TURBO-GUARD` 自動二重Turbo防止搭載)**: Raw = `krea-2-raw-int8-convrot.safetensors`、`museByStableYogi_v35Int8Extended.safetensors`、`snofsSexNudesAndOther_krea2RawV14_int8.safetensors` | 内蔵Turbo = `museByStableYogi_v25NVFP4Turbo.safetensors` (RTX 50 NVFP4)、`DasiwaKrea2TurboRaw_cutedisasterV2Turbo_full_int8.safetensors`。\n"
            "* **📦 推奨 MiniMax H3 モデル・VAE・CLIP・LoRA (`https://huggingface.co/DeepBeepMeep/MiniMax-H3/tree/main`)**:\n"
            "  * **UNet**: `10Eros_Max_SingularityV2_PRISM2_PikaFlex_0.85_int8HQ.safetensors` または `FastH3-Omni-NVFP4-QAD-pruned_rank8_nvfp4.safetensors` (`13.8 GB`) | **Ref2VA**: `Minimax-h3_Singularity_ref2va_v2_pruned_int8_convrot.safetensors`。\n"
            "  * **CLIP (`minimax`)**: `qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors` | **Video VAE (16-bit必須)**: `MiniMax-H3-video_vae_fp16.safetensors` (`5.21 GB`, `int8`の色ズレ防止) | **Audio VAE**: `MiniMax-H3-audio_vae_fp32.safetensors` (`605 MB`)。\n"
            "  * **推奨LoRA (`/loras`)**: Turbo (非Turbo UNet専用) = `minimax_h3_dmad_8step_full_critic_lora_bf16.safetensors` (`1.38 GB`) | 精細度強化 = `minimax_h3_lms_v1.0_r64.safetensors` (`0.20–0.30`)。"
        ),
        "upscale": (
            "### 🚀 4. `v45` `SEEDVR2` 時間軸拡散超解像・`Safetensors > GGUF` 原則・純粋 `4x➔2x` & `RIFE IFNet` (`[08]` & `[10]`)\n"
            "* **🧬 `v45` 純正 `SeedVR2` 時間軸拡散アップスケーラー (`models/SEEDVR2/`)**: `seedvr2_ema_3b_fp8_e4m3fn.safetensors` (16GB VRAM最適) / `7B` + 必須 `ema_vae_fp16.safetensors` をカット境界ごとの `4n+1` バッチで **`RIFE` 2x補間の前 (24 FPS)** に実行。`EZ [10]`/`[08]` は未取得モデルを自動DLし、常に `.safetensors` を `.gguf` より優先します (GGUFのみの場合は明示的承認 `allow_explicit_gguf` が必要)。\n"
            "* **💎 100% 純粋Spandrel超解像 (`4x-ClearRealityV1.pth` `4x➔2x`)** + `enable_frequency_polish = false` 既定 + カット境界回避 `RIFE IFNet` (`rife49.pth`)。"
        ),
        "tips": (
            "### 💡 5. TIPS & TRICKS: `v49` `Slot [5]` ブラインド行動抽出・時間指定 (`slot5_timeline_entry_sec`)・3Dポーズブリッジ & `v40` カット分離\n"
            "* **🎯 `v47`–`v49` `EZ [13] Slot [5]` 活用術**: `VLM_Action_And_Event_To_Prompt_Only` (ピクセル混入ゼロの純プロンプト動作抽出) / `Hybrid_VLM_Event_Prompt` / `Latent_3DVAE_Motion_Capture` を選択可能。`slot5_timeline_entry_sec` (例 `10.0` 秒) で曲や会話の途中から参照動画のアクションを滑らかに開始し、3D姿勢差 (`cross_slot_pose_divergence`) の自動ポーズブリッジ・重心カメラ追従・空間アフォーダンス物理 (指定家具 / `Slot [1]` の壁や車 / 家具ハルシネーションなしの床面自己支持) を自動適用します。\n"
            "* **🎬 ウィンドウ単位のフレーミング分離 & `EZ [04]` 純粋VAEデコード (`0.01` 刻み)** + 最大 **`360秒` (`72カット`)** 動的トークン拡張。"
        ),
        "omniref": (
            "### 🖼️ 6. `EZ [13]` OMNI-REFERENCE 5スロット・`v45` `EZ [01]` モード優先権・`EZ [14]` スイッチボード & `EZ [15]` REFPACK BUILDER\n"
            "* **🎯 `v45` `EZ [01]` `generation_mode` 完全優先権**: `T2I (Empty Canvas)` は実行順序に関係なく参照画像を完全遮断し、`I2I/I2V` + Suno MV (`Auto`) 時は `[01]` と `[13]` の参照キャラ同一性を100%維持します。\n"
            "* **🧼 合成加工ゼロの100%鮮明リファレンス転送 (`v41`) + `EZ [15]` RefPack**: `Slot [1]`–`[4]` と `Slot [5]` を無劣化のまま `[02]`/`[04]`/`[07]` へ渡し、`EZ [15]` でキャラ・衣装・背景・音声を `.safetensors` RefPack (`models/refpacks/`) として一括保存し `[13]` で再利用できます。"
        ),
        "basics": (
            "### 🎓 7. BASICS — 初心者ガイド (ComfyUI基礎・モデル種別・LoRA/DoRA & PRISM MODEL FOUNDRY)\n"
            "* **ComfyUI基礎・2Dセルアニメ自動最適化 (`EZ-03-ANIME-TURBO-BYPASS` + Illustrious XL `EZ-04-ILLUSTRIOUS-AUTO` 28step/CFG 5.5・DMD2 8step)・2系統ダークファンタジー (`dark-fantasy-real` 実写ARRI / `dark-fantasy-cgi` Diablo IV 3Dカットシーン + `EZ-03-ANTI3D-GUARD`) & PRISM Model Foundry (`BF16`/異ランク統合/負重みAnti-3D減算/`ARCH_MISMATCH`保護)**。"
        ),
        "prism_recipes": (
            "### 🧬 8. 9種のPRISM直交SVD統合レシピ (`ez_h3_01`–`09`)・`EZ [05]` 推奨コンボ & 音声/モーション規則\n"
            "* **🛡️ 基本キャリブレーション規則 (`EZ [03]`, `EZ [05]`, `EZ [10]`)**: `remote_hub_mode = local_priority` (`🛡️ LOCAL CHOICES WIN`) により `[03]`/`[05]` のローカル選択が常に最優先されます。非Turbo生UNetでは `ez_h3_06` Turbo `ON` (`0.95–1.00`)、内蔵PRISM/Turbo UNet (`SingularityV2_PRISM2`) ではLoRA重みを **約25–30%低減** (`0.50–0.65`) し `enable_video_turbo_lora = OFF` に設定します。視覚専用マージ (`ez_h3_01`–`04`, `07`–`09`) は `Audio = 0.00` を維持し (`ez_h3_05` と `ez_h3_06` のみ `Audio = 0.75–1.00`)。\n"
            "* **⚗️ 全9種 PRISM 直交SVDレシピ (`BF16`)**: `01 cinema_physics_core` (SFW映画/MV) | `02 kinetic_combat_motion` (アクション/ダンス) | `03 mystic_skin_realism` (実写肌質感/NSFW主軸) | `04 intimate_anatomy_jiggle` (Slot 2 軟体物理) | `05 sexgod_vocal_drive` (`Audio: 0.85` 音声連動) | `06 dmad_pika_turbo_8step` (8step高速Turbo) | `07 sakuga_anime_physics` (SFW 2D作画) | `08 anime_nsfw_sakuga` (2D NSFW作画) | `09 glamour_uncensored_skin` (R指定グラマー・ダークファンタジー)。"
        ),
    },
    "ES": {
        "howto": (
            "### 🗺️ 1. GUÍA HOW-TO, AUTO-CONEXIÓN 1-CLIC, INSPECCIÓN DE PROMPTS Y RESOLUCIÓN (`[01]` ➔ `[15]`)\n"
            "* **Auto-Conexión en 1 Clic**: Clic derecho en cualquier nodo EZ ➔ **`⚡ Auto-Crear y Conectar Flujo EZ Cinematrix (1-Clic)`** (`[09] ➔ [10] ➔ [11] ➔ [12] ➔ [13] ➔ [01] ... ➔ [08]` + `[14]` y `[15]`).\n"
            "* **🔍 Inspección Abierta de Prompts y `negative_prompts.txt` en Raíz (`EZ [02]`/`[03]`/`[04]`/`[06]`)**: `krea2_image_prompt`, `h3_video_timeline_prompt`, `image_negative_prompt` y `video_negative_prompt` son salidas `STRING` 100% abiertas. Todos los negativos automáticos se leen en vivo desde **`negative_prompts.txt`** en la carpeta raíz (cero código fijo en nodos, sin reiniciar ComfyUI), con **NAG (`enable_nag`)** opcional en `[04]`/`[07]` para `CFG = 1.0`.\n"
            "* **Resolución (`[01]` ➔ `[06]`)**: Conecta `final_width` y `final_height` de `[01]` a `video_width` y `video_height` en `[06]` (`base_width`/`base_height` van solo a `[03]` y `[04]`)."
        ),
        "suno": (
            "### 🎵 2. `EZ [12]` SUNO MV, STORYBOARD LETRA➔MV EN 1 CLIC (`➔ [02]`), `v44` LIP-SYNC 1-PASE Y BYPASS ESTRICTO\n"
            "* **🎬 Botón 1-Clic `🎬 Crear Prompt MV ➔ [02]` (`v42` + `v44`/`v45`)**: Convierte la letra de Suno en un storyboard visual (`Story-MV (Cambios de Escena)` o `Escena-MV (Cámara Fija)`) con sincronización labial Joint AV de 1 pase, reposo bucal en silencio y preservación exacta de referencias `[01]`/`[13]`. `Bypass / Off` o `Ctrl+B` aísla el audio al 100%."
        ),
        "models": (
            "### 🧬 3. PRISM ORTOGONAL SVD, SANITIZADOR DE DIALECTO, TURBO-SHIELD Y MINIMAX H3 (`[02]`–`[10]`)\n"
            "* **🧹 Sanitizador de Prosa Krea 2 y Normalizador de Paréntesis Pony/Illustrious (`[02]` y `[03]`)**: Elimina pesos `(tag:1.2)` y cláusulas repetitivas en Krea 2/Flux, y escapa paréntesis sin peso `\\(medium\\)` en Pony/Illustrious.\n"
            "* **💎 PRISM Ortogonal SVD y Turbo-Shield (`[03]`, `[05]`, `[10]`)**: Proyecta los LoRAs secundarios (`Slot 2..3`) y los Turbo-LoRAs ortogonalmente lejos del LoRA principal (`Slot 1`).\n"
            "* **🖼️ Modelos Krea 2 Recomendados (`EZ [03]`/`[04]` con `EZ-03-TURBO-GUARD`)**: Raw = `krea-2-raw-int8-convrot.safetensors`, `museByStableYogi_v35Int8Extended.safetensors`, `snofsSexNudesAndOther_krea2RawV14_int8.safetensors` | Turbo integrado = `museByStableYogi_v25NVFP4Turbo.safetensors` (RTX 50 NVFP4), `DasiwaKrea2TurboRaw_cutedisasterV2Turbo_full_int8.safetensors`.\n"
            "* **📦 Repositorio Oficial HuggingFace y Modelos Recomendados (`https://huggingface.co/DeepBeepMeep/MiniMax-H3/tree/main`)**:\n"
            "  * **UNet**: `10Eros_Max_SingularityV2_PRISM2_PikaFlex_0.85_int8HQ.safetensors` o `FastH3-Omni-NVFP4-QAD-pruned_rank8_nvfp4.safetensors` (`13.8 GB`) | **Ref2VA**: `Minimax-h3_Singularity_ref2va_v2_pruned_int8_convrot.safetensors`.\n"
            "  * **CLIP (`minimax`)**: `qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors` | **Video VAE (16-bit sin deriva)**: `MiniMax-H3-video_vae_fp16.safetensors` (`5.21 GB`) | **Audio VAE**: `MiniMax-H3-audio_vae_fp32.safetensors` (`605 MB`).\n"
            "  * **LoRAs (`/loras`)**: Turbo (solo UNet sin Turbo) = `minimax_h3_dmad_8step_full_critic_lora_bf16.safetensors` (`1.38 GB`) | Nitidez = `minimax_h3_lms_v1.0_r64.safetensors` (`0.20–0.30`)."
        ),
        "upscale": (
            "### 🚀 4. `v45` `SEEDVR2` DIFUSIÓN TEMPORAL, LEY `Safetensors > GGUF`, SPANDREL `4x➔2x` Y `RIFE IFNet` (`[08]` & `[10]`)\n"
            "* **🧬 `v45` `SeedVR2` Temporal Video Diffusion (`models/SEEDVR2/`)**: Ejecuta `seedvr2_ema_3b_fp8_e4m3fn.safetensors` / `7B` + `ema_vae_fp16.safetensors` en ventanas `4n+1` aisladas por corte **antes de `RIFE` 2x (24 FPS)**. Auto-descarga inteligente en `EZ [10]`/`[08]` priorizando siempre `.safetensors` sobre `.gguf` (`allow_explicit_gguf` requerido si solo existe GGUF).\n"
            "* **💎 Nitidez Spandrel 100% Pura (`4x-ClearRealityV1.pth`)** + `enable_frequency_polish = false` por defecto + `RIFE IFNet` respetando cortes (`hard_cut_pair_indices`)."
        ),
        "tips": (
            "### 💡 5. TIPS & TRICKS: `v49` `Slot [5]` EVENTO➔PROMPT, ENTRADA TEMPORIZADA (`slot5_timeline_entry_sec`), PUENTE 3D Y `v40` CORTES\n"
            "* **🎯 Guía `v47`–`v49` en `EZ [13] Slot [5]`**: Elige `VLM_Action_And_Event_To_Prompt_Only` (0% sangrado latente), `Hybrid_VLM_Event_Prompt` o `Latent_3DVAE_Motion_Capture`. Usa `slot5_timeline_entry_sec` (ej. `10.0s`) para iniciar la acción a mitad de canción/diálogo con puente cinemático 3D automático (`cross_slot_pose_divergence`), seguimiento de centro de masa y física universal de superficies (objeto escrito en `[02]`, estructura visible en `Slot [1]` o suelo biomecánico sin muebles alucinados).\n"
            "* **🎬 Aislamiento por ventana y continuidad post-corte**, **VAE 100% puro en `EZ [04]` (pasos `0.01`)** y escalado hasta **`360s` / `72 tomas`**."
        ),
        "omniref": (
            "### 🖼️ 6. `EZ [13]` OMNI-REFERENCE 5-SLOT, `v45` AUTORIDAD `EZ [01]`, `EZ [14]` SWITCHBOARD Y `EZ [15]` REFPACK BUILDER\n"
            "* **🎯 `v45` Autoridad Estricta `EZ [01]` `generation_mode`**: `T2I (Empty Canvas)` bloquea toda referencia sin importar el orden de ejecución; `I2I/I2V` + Suno MV (`Auto`) preserva la identidad de `[01]` y `[13]` sin sobrescribir `source_image`.\n"
            "* **🧼 Cero manipulación sintética (`v41`) + `EZ [15]` RefPack**: `Slot [1]`–`[4]` y el vídeo `Slot [5]` llegan 100% nítidos a `[02]`, `[04]` y `[07]`, con control remoto en `EZ [14]` y empaquetado `.safetensors` RefPack (`models/refpacks/`) en `EZ [15]`."
        ),
        "basics": (
            "### 🎓 7. BASICS — GUÍA PARA PRINCIPIANTES, MODELOS, LORA/DORA Y PRISM MODEL FOUNDRY\n"
            "* **ComfyUI, Anime 2D Plano (`EZ-03-ANIME-TURBO-BYPASS` + Illustrious XL `EZ-04-ILLUSTRIOUS-AUTO`), Doble Motor Dark-Fantasy (`dark-fantasy-real` ARRI Live-Action / `dark-fantasy-cgi` Diablo IV 3D VFX + `EZ-03-ANTI3D-GUARD`) y PRISM Model Foundry & LoRA Lab (`BF16`/Multi-Rank/Anti-3D `-1..+1`/`ARCH_MISMATCH`)**."
        ),
        "prism_recipes": (
            "### 🧬 8. LAS 9 RECETAS PRISM SVD (`ez_h3_01`–`09`), COMBOS `EZ [05]` Y REGLAS DE AUDIO/MOVIMIENTO\n"
            "* **🛡️ Reglas Clave (`EZ [03]`, `EZ [05]`, `EZ [10]`)**: `remote_hub_mode = local_priority` garantiza prioridad local por ranura sobre `[10]`. En UNets crudos usa pesos completos (`0.70–0.90`) + `ez_h3_06` Turbo `ON`; en UNets con PRISM/Turbo integrado (`SingularityV2_PRISM2`), reduce los pesos un **25–30%** (`0.50–0.65`) con `enable_video_turbo_lora = OFF`. Mantén `Audio = 0.00` en mezclas visuales (`01`–`04`, `07`–`09`) y activa `Audio = 0.75–1.00` solo en `ez_h3_05` y `ez_h3_06`.\n"
            "* **⚗️ Las 9 Mezclas PRISM Ortogonal SVD (`BF16`)**: `01 cinema_physics_core` (Cine SFW/MV) | `02 kinetic_combat_motion` (Acción/Baile) | `03 mystic_skin_realism` (Piel Fotorrealista/NSFW) | `04 intimate_anatomy_jiggle` (Física Slot 2) | `05 sexgod_vocal_drive` (Joint-AV `Audio: 0.85`) | `06 dmad_pika_turbo_8step` (Turbo Híbrido 8-Step) | `07 sakuga_anime_physics` (Anime 2D SFW) | `08 anime_nsfw_sakuga` (Anime 2D NSFW) | `09 glamour_uncensored_skin` (Glamour/Dark-Fantasy sin censura)."
        ),
    },
    "DE": {
        "howto": (
            "### 🗺️ 1. HOW-TO, 1-KLICK AUTO-WIRE, OFFENE PROMPT-INSPEKTION & AUFLÖSUNG (`[01]` ➔ `[15]`)\n"
            "* **1-Klick Auto-Wire**: Rechtsklick auf einen EZ-Node ➔ **`⚡ EZ Cinematrix Pipeline automatisch erstellen (1-Klick)`** (`[09] ➔ [10] ➔ [11] ➔ [12] ➔ [13] ➔ [01] ... ➔ [08]` + `[14]` & `[15]`).\n"
            "* **🔍 Offene Prompt-Inspektion & Root-Datei `negative_prompts.txt` (`EZ [02]`/`[03]`/`[04]`/`[06]`)**: `krea2_image_prompt`, `h3_video_timeline_prompt` sowie getrennte `image_negative_prompt` & `video_negative_prompt` sind 100% offene `STRING`-Ausgänge. Alle automatischen Negativ-Prompts werden live aus **`negative_prompts.txt`** im Stammverzeichnis geladen (null Hardcoding in Nodes, kein ComfyUI-Neustart), inkl. optionalem **NAG (`enable_nag`)** in `[04]`/`[07]` für `CFG = 1.0`.\n"
            "* **Auflösung (`[01]` ➔ `[06]`)**: `final_width` und `final_height` aus `[01]` mit `video_width` und `video_height` in `[06]` verbinden (`base_width`/`base_height` gehören nur an `[03]` und `[04]`)."
        ),
        "suno": (
            "### 🎵 2. `EZ [12]` SUNO MV, 1-KLICK SONGTEXT➔MV-STORYBOARD (`➔ [02]`), `v44` 1-PASS LIP-SYNC & STRIKTER BYPASS\n"
            "* **🎬 1-Klick-Button `🎬 MV-Prompt erstellen ➔ [02]` (`v42` + `v44`/`v45`)**: Wandelt Songtext in ein visuelles Storyboard (`Story-MV (Szenenwechsel)` oder `Szenen-MV (Feste Kamera)`) mit phasenreiner 1-Pass Joint AV Lippensynchronisation, natürlicher Mundruhe in Pausen und striktem `[01]`/`[13]` Referenzschutz um. `Bypass / Off` oder `Ctrl+B` blockiert Suno-Audio zu 100%."
        ),
        "models": (
            "### 🧬 3. PRISM ORTHOGONALE SVD, DIALEKT-SANITIZER, TURBO-SHIELD & MINIMAX H3 (`[02]`–`[10]`)\n"
            "* **🧹 Krea 2 Prosa-Sanitizer & Pony/Illustrious Klammer-Normalisierer (`[02]` & `[03]`)**: Entfernt `(tag:1.2)`-Gewichtsklammern und Endlossätze bei Krea 2/Flux und maskiert ungewichtete Klammern `\\(medium\\)` bei Pony/Illustrious.\n"
            "* **💎 PRISM Orthogonale SVD & Turbo-Shield (`[03]`, `[05]`, `[10]`)**: Projiziert sekundäre LoRAs (`Slot 2..3`) sowie die Turbo-LoRAs orthogonal weg vom Haupt-LoRA (`Slot 1`).\n"
            "* **🖼️ Empfohlene Krea 2 Bildmodelle (`EZ [03]`/`[04]` mit `EZ-03-TURBO-GUARD`)**: Raw = `krea-2-raw-int8-convrot.safetensors`, `museByStableYogi_v35Int8Extended.safetensors`, `snofsSexNudesAndOther_krea2RawV14_int8.safetensors` | Integrierter Turbo = `museByStableYogi_v25NVFP4Turbo.safetensors` (RTX 50 NVFP4), `DasiwaKrea2TurboRaw_cutedisasterV2Turbo_full_int8.safetensors`.\n"
            "* **📦 HuggingFace-Repository & Empfohlene Modelle (`https://huggingface.co/DeepBeepMeep/MiniMax-H3/tree/main`)**:\n"
            "  * **UNet**: `10Eros_Max_SingularityV2_PRISM2_PikaFlex_0.85_int8HQ.safetensors` oder `FastH3-Omni-NVFP4-QAD-pruned_rank8_nvfp4.safetensors` (`13.8 GB`) | **Ref2VA**: `Minimax-h3_Singularity_ref2va_v2_pruned_int8_convrot.safetensors`.\n"
            "  * **CLIP (`minimax`)**: `qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors` | **Video-VAE (16-Bit verlustfrei)**: `MiniMax-H3-video_vae_fp16.safetensors` (`5.21 GB`) | **Audio-VAE**: `MiniMax-H3-audio_vae_fp32.safetensors` (`605 MB`).\n"
            "  * **Top-LoRAs (`/loras`)**: Turbo (nur Non-Turbo UNet) = `minimax_h3_dmad_8step_full_critic_lora_bf16.safetensors` (`1.38 GB`) | Schärfe = `minimax_h3_lms_v1.0_r64.safetensors` (`0.20–0.30`)."
        ),
        "upscale": (
            "### 🚀 4. `v45` `SEEDVR2` TEMPORALES DIFFUSIONS-UPSCALE, `Safetensors > GGUF`, SPANDREL `4x➔2x` & `RIFE IFNet` (`[08]` & `[10]`)\n"
            "* **🧬 `v45` Echtes `SeedVR2` Video-Upscaling (`models/SEEDVR2/`)**: Führt `seedvr2_ema_3b_fp8_e4m3fn.safetensors` / `7B` + `ema_vae_fp16.safetensors` in schnittisolierten `4n+1`-Batches **vor `RIFE` 2x (24 FPS)** aus. Automatischer Download fehlender Modelle in `EZ [10]`/`[08]` mit strikter `.safetensors > .gguf` Priorität (`allow_explicit_gguf` bei reinem GGUF erforderlich).\n"
            "* **💎 100% Reine Spandrel-Schärfe (`4x-ClearRealityV1.pth`)** + `enable_frequency_polish = false` Standard + schnittsicheres `RIFE IFNet` (`rife49.pth`)."
        ),
        "tips": (
            "### 💡 5. TIPS & TRICKS: `v49` `Slot [5]` EVENT-TO-PROMPT, TIMED ENTRY (`slot5_timeline_entry_sec`), 3D POSE-BRIDGE & `v40` SCHNITTE\n"
            "* **🎯 `v47`–`v49` Workflow in `EZ [13] Slot [5]`**: Wähle `VLM_Action_And_Event_To_Prompt_Only` (0% Latent-Bleed), `Hybrid_VLM_Event_Prompt` oder `Latent_3DVAE_Motion_Capture`. Mit `slot5_timeline_entry_sec` (z.B. `10.0s`) blendet die Aktion mitten im Gesang/Dialog sanft ein — inklusive automatischer 3D-Pose-Bridge (`cross_slot_pose_divergence`), Schwerpunkt-Kamerafolge und universeller Oberflächenphysik (gepromptetes Objekt in `[02]`, sichtbare Struktur in `Slot [1]` oder biomechanische Bodenabstützung ohne halluzinierte Möbel).\n"
            "* **🎬 Fenster-Framing-Isolation & Post-Cut-Kontinuität**, **100% reiner VAE-Decode in `EZ [04]` (`0.01`-Schritte)** & **`360s` / `72 Shots`**."
        ),
        "omniref": (
            "### 🖼️ 6. `EZ [13]` OMNI-REFERENCE 5-SLOT, `v45` `EZ [01]` MODUS-AUTORITÄT, `EZ [14]` SWITCHBOARD & `EZ [15]` REFPACK BUILDER\n"
            "* **🎯 `v45` Strikte `EZ [01]` `generation_mode`-Autorität**: `T2I (Empty Canvas)` sperrt alle Referenzen unabhängig von der Ausführungsreihenfolge; `I2I/I2V` + Suno MV (`Auto`) bewahrt die Charakteridentität aus `[01]` und `[13]`.\n"
            "* **🧼 Null synthetische Bildmanipulation (`v41`) + `EZ [15]` RefPack**: `Slot [1]`–`[4]` und Referenzvideo `Slot [5]` werden zu 100% unverändert an `[02]`, `[04]` und `[07]` übergeben, ergänzt durch `EZ [14]` Switchboard und `EZ [15]` `.safetensors` RefPack-Builder (`models/refpacks/`)."
        ),
        "basics": (
            "### 🎓 7. BASICS — EINSTEIGERGUIDE, MODELLE, LORA/DORA & PRISM MODEL FOUNDRY\n"
            "* **ComfyUI, 2D-Cel-Anime (`EZ-03-ANIME-TURBO-BYPASS` + Illustrious XL `EZ-04-ILLUSTRIOUS-AUTO`), Duales Dark-Fantasy-System (`dark-fantasy-real` ARRI Live-Action / `dark-fantasy-cgi` Diablo IV 3D-Cutscene + `EZ-03-ANTI3D-GUARD`) & PRISM Model Foundry (`BF16`/Multi-Rank/Anti-3D `-1..+1`/`ARCH_MISMATCH`)**."
        ),
        "prism_recipes": (
            "### 🧬 8. DIE 9 PRISM-SVD-REZEPTE (`ez_h3_01`–`09`), `EZ [05]` KOMBOS & AUDIO-/BEWEGUNGSREGELN\n"
            "* **🛡️ Kalibrierungsregeln (`EZ [03]`, `EZ [05]`, `EZ [10]`)**: `remote_hub_mode = local_priority` schützt lokale Slot-Auswahlen vor `[10]`. Auf Raw-UNets volle Gewichte (`0.70–0.90`) + `ez_h3_06` Turbo `ON` nutzen; auf integrierten PRISM/Turbo-UNets (`SingularityV2_PRISM2`) LoRA-Gewichte um **25–30%** senken (`0.50–0.65`) und `enable_video_turbo_lora = OFF` lassen. Bei rein visuellen Merges (`01`–`04`, `07`–`09`) `Audio = 0.00` halten (`Audio = 0.75–1.00` nur bei `ez_h3_05` & `ez_h3_06`).\n"
            "* **⚗️ Alle 9 PRISM Orthogonale SVD-Rezepte (`BF16`)**: `01 cinema_physics_core` (SFW Kino/MV) | `02 kinetic_combat_motion` (Action/Tanz) | `03 mystic_skin_realism` (Hautrealismus/NSFW) | `04 intimate_anatomy_jiggle` (Slot 2 Soft-Body-Physik) | `05 sexgod_vocal_drive` (Joint-AV `Audio: 0.85`) | `06 dmad_pika_turbo_8step` (8-Step Hybrid-Turbo) | `07 sakuga_anime_physics` (SFW 2D-Sakuga) | `08 anime_nsfw_sakuga` (2D NSFW-Sakuga) | `09 glamour_uncensored_skin` (Glamour & Dark-Fantasy Unzensiert)."
        ),
    },
    "FR": {
        "howto": (
            "### 🗺️ 1. GUIDE HOW-TO, AUTO-CÂBLAGE 1-CLIC, INSPECTION DES PROMPTS & RÉSOLUTION (`[01]` ➔ `[15]`)\n"
            "* **Auto-Câblage 1-Clic**: Clic droit sur un nœud EZ ➔ **`⚡ Auto-Créer & Câbler tout le flux EZ Cinematrix (1-Clic)`** (`[09] ➔ [10] ➔ [11] ➔ [12] ➔ [13] ➔ [01] ... ➔ [08]` + `[14]` & `[15]`).\n"
            "* **🔍 Inspection Ouverte & Fichier Racine `negative_prompts.txt` (`EZ [02]`/`[03]`/`[04]`/`[06]`)**: `krea2_image_prompt`, `h3_video_timeline_prompt`, `image_negative_prompt` et `video_negative_prompt` sont des sorties `STRING` 100% ouvertes. Tous les négatifs automatiques sont chargés en direct depuis **`negative_prompts.txt`** à la racine (zéro codage en dur dans les nœuds, sans redémarrer ComfyUI), avec **NAG (`enable_nag`)** optionnel dans `[04]`/`[07]` pour `CFG = 1.0`.\n"
            "* **Résolution (`[01]` ➔ `[06]`)**: Connectez `final_width` et `final_height` de `[01]` à `video_width` et `video_height` sur `[06]` (`base_width`/`base_height` vont uniquement à `[03]` et `[04]`)."
        ),
        "suno": (
            "### 🎵 2. `EZ [12]` SUNO MV, STORYBOARD PAROLES➔MV EN 1 CLIC (`➔ [02]`), `v44` LIP-SYNC 1-PASSE & BYPASS STRICT\n"
            "* **🎬 Bouton 1-Clic `🎬 Créer Prompt MV ➔ [02]` (`v42` + `v44`/`v45`)**: Convertit les paroles Suno en storyboard vidéo (`Story-MV (Changements de Scène)` ou `Scène-MV (Caméra Fixe)`) avec lip-sync Joint AV 1-passe verrouillé en phase, repos buccal en silence et préservation des références `[01]`/`[13]`. `Bypass / Off` ou `Ctrl+B` isole l'audio à 100%."
        ),
        "models": (
            "### 🧬 3. SVD ORTHOGONALE PRISM, SANITISEUR DE DIALECTE, TURBO-SHIELD & MINIMAX H3 (`[02]`–`[10]`)\n"
            "* **🧹 Sanitiseur de Prose Krea 2 & Normaliseur de Parenthèses Pony/Illustrious (`[02]` & `[03]`)**: Supprime les poids `(tag:1.2)` et clauses répétitives sur Krea 2/Flux, et échappe les parenthèses non pondérées `\\(medium\\)` sur Pony/Illustrious.\n"
            "* **💎 SVD Orthogonale PRISM & Turbo-Shield (`[03]`, `[05]`, `[10]`)**: Projette les LoRAs secondaires (`Slot 2..3`) et les Turbo-LoRAs orthogonalement au LoRA principal (`Slot 1`).\n"
            "* **🖼️ Modèles Image Krea 2 Recommandés (`EZ [03]`/`[04]` avec `EZ-03-TURBO-GUARD`)**: Raw = `krea-2-raw-int8-convrot.safetensors`, `museByStableYogi_v35Int8Extended.safetensors`, `snofsSexNudesAndOther_krea2RawV14_int8.safetensors` | Turbo intégré = `museByStableYogi_v25NVFP4Turbo.safetensors` (RTX 50 NVFP4), `DasiwaKrea2TurboRaw_cutedisasterV2Turbo_full_int8.safetensors`.\n"
            "* **📦 Dépôt HuggingFace & Modèles Recommandés (`https://huggingface.co/DeepBeepMeep/MiniMax-H3/tree/main`)**:\n"
            "  * **UNet**: `10Eros_Max_SingularityV2_PRISM2_PikaFlex_0.85_int8HQ.safetensors` ou `FastH3-Omni-NVFP4-QAD-pruned_rank8_nvfp4.safetensors` (`13.8 GB`) | **Ref2VA**: `Minimax-h3_Singularity_ref2va_v2_pruned_int8_convrot.safetensors`.\n"
            "  * **CLIP (`minimax`)**: `qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors` | **Video-VAE (16-bit sans dérive)**: `MiniMax-H3-video_vae_fp16.safetensors` (`5.21 GB`) | **Audio-VAE**: `MiniMax-H3-audio_vae_fp32.safetensors` (`605 MB`).\n"
            "  * **LoRAs (`/loras`)**: Turbo (UNet non-Turbo uniquement) = `minimax_h3_dmad_8step_full_critic_lora_bf16.safetensors` (`1.38 GB`) | Détails = `minimax_h3_lms_v1.0_r64.safetensors` (`0.20–0.30`)."
        ),
        "upscale": (
            "### 🚀 4. `v45` `SEEDVR2` DIFFUSION TEMPORELLE, LOI `Safetensors > GGUF`, SPANDREL `4x➔2x` & `RIFE IFNet` (`[08]` & `[10]`)\n"
            "* **🧬 `v45` Upscale Vidéo `SeedVR2` (`models/SEEDVR2/`)**: Exécute `seedvr2_ema_3b_fp8_e4m3fn.safetensors` / `7B` + `ema_vae_fp16.safetensors` par lots `4n+1` isolés par coupe **avant `RIFE` 2x (24 FPS)**. Téléchargement automatique dans `EZ [10]`/`[08]` avec priorité stricte `.safetensors > .gguf` (`allow_explicit_gguf` requis si seul GGUF existe).\n"
            "* **💎 Netteté Spandrel 100% Pure (`4x-ClearRealityV1.pth`)** + `enable_frequency_polish = false` par défaut + `RIFE IFNet` respectant les coupes (`hard_cut_pair_indices`)."
        ),
        "tips": (
            "### 💡 5. TIPS & TRICKS : `v49` `Slot [5]` ACTION➔PROMPT, ENTRÉE TEMPORISÉE (`slot5_timeline_entry_sec`), PONT 3D & `v40` COUPES\n"
            "* **🎯 Guide `v47`–`v49` dans `EZ [13] Slot [5]`**: Choisissez `VLM_Action_And_Event_To_Prompt_Only` (0% fuite latente), `Hybrid_VLM_Event_Prompt` ou `Latent_3DVAE_Motion_Capture`. Réglez `slot5_timeline_entry_sec` (ex. `10.0s`) pour déclencher l'action en plein chant/dialogue avec pont cinématique 3D (`cross_slot_pose_divergence`), suivi du centre de masse et physique universelle d'appui (objet prompté dans `[02]`, structure visible dans `Slot [1]` ou appui biomécanique au sol sans meubles hallucinés).\n"
            "* **🎬 Isolation par fenêtre et continuité post-coupe**, **décodage VAE 100% pur dans `EZ [04]` (pas de `0.01`)** et **`360s` / `72 plans`**."
        ),
        "omniref": (
            "### 🖼️ 6. `EZ [13]` OMNI-REFERENCE 5-SLOT, `v45` AUTORITÉ `EZ [01]`, `EZ [14]` SWITCHBOARD & `EZ [15]` REFPACK BUILDER\n"
            "* **🎯 `v45` Autorité Stricte `EZ [01]` `generation_mode`**: `T2I (Empty Canvas)` bloque toutes les références quel que soit l'ordre d'exécution ; `I2I/I2V` + Suno MV (`Auto`) préserve l'identité des références `[01]` et `[13]`.\n"
            "* **🧼 Zéro manipulation synthétique (`v41`) + `EZ [15]` RefPack**: Les images `Slot [1]`–`[4]` et la vidéo `Slot [5]` sont transmises 100% intactes à `[02]`, `[04]` et `[07]`, avec `EZ [14]` Switchboard et création de RefPacks `.safetensors` (`models/refpacks/`) dans `EZ [15]`."
        ),
        "basics": (
            "### 🎓 7. BASICS — GUIDE DÉBUTANT, MODÈLES, LORA/DORA & PRISM MODEL FOUNDRY\n"
            "* **ComfyUI, Anime 2D Plat (`EZ-03-ANIME-TURBO-BYPASS` + Illustrious XL `EZ-04-ILLUSTRIOUS-AUTO`), Double Moteur Dark-Fantasy (`dark-fantasy-real` ARRI Live-Action / `dark-fantasy-cgi` Cinématique 3D Diablo IV + `EZ-03-ANTI3D-GUARD`) & PRISM Model Foundry (`BF16`/Multi-Rank/Anti-3D `-1..+1`/`ARCH_MISMATCH`)**."
        ),
        "prism_recipes": (
            "### 🧬 8. LES 9 RECETTES PRISM SVD (`ez_h3_01`–`09`), COMBOS `EZ [05]` & RÈGLES AUDIO/MOUVEMENT\n"
            "* **🛡️ Règles de Calibration (`EZ [03]`, `EZ [05]`, `EZ [10]`)**: `remote_hub_mode = local_priority` garantit la priorité locale par slot face à `[10]`. Sur UNet brut, utilisez les poids complets (`0.70–0.90`) + `ez_h3_06` Turbo `ON` ; sur UNet PRISM/Turbo intégré (`SingularityV2_PRISM2`), réduisez les poids de **25–30%** (`0.50–0.65`) avec `enable_video_turbo_lora = OFF`. Gardez `Audio = 0.00` sur les fusions visuelles (`01`–`04`, `07`–`09`) et `Audio = 0.75–1.00` uniquement sur `ez_h3_05` et `ez_h3_06`.\n"
            "* **⚗️ Les 9 Fusions PRISM SVD Orthogonale (`BF16`)**: `01 cinema_physics_core` (Cinéma SFW/MV) | `02 kinetic_combat_motion` (Action/Danse) | `03 mystic_skin_realism` (Peau Photoréaliste/NSFW) | `04 intimate_anatomy_jiggle` (Physique Slot 2) | `05 sexgod_vocal_drive` (Joint-AV `Audio: 0.85`) | `06 dmad_pika_turbo_8step` (Turbo Hybride 8-Step) | `07 sakuga_anime_physics` (Anime 2D SFW) | `08 anime_nsfw_sakuga` (Anime 2D NSFW) | `09 glamour_uncensored_skin` (Glamour & Dark-Fantasy sans censure)."
        ),
    },
    "ZH": {
        "howto": (
            "### 🗺️ 1. 操作指南、一键自动连线、开放提示词检查与分辨率路由 (`[01]` ➔ `[15]`)\n"
            "* **一键自动连线**: 右键点击任意 EZ 节点并选择 **`⚡ 一键自动创建并连接完整 EZ Cinematrix 工作流`** (`[09] ➔ [10] ➔ [11] ➔ [12] ➔ [13] ➔ [01] ... ➔ [08]` + `[14]` 与 `[15]`)。\n"
            "* **🔍 100% 开放提示词与根目录 `negative_prompts.txt` (`EZ [02]`/`[03]`/`[04]`/`[06]`)**: `krea2_image_prompt`、`h3_video_timeline_prompt` 与独立的 `image_negative_prompt` / `video_negative_prompt` 均为完全开放的 `STRING` 输出。所有自动负面提示词均从根目录 **`negative_prompts.txt`** 实时热加载（节点内零硬编码，无需重启 ComfyUI），并在 `[04]`/`[07]` 提供面向 `CFG = 1.0` 的可选 **NAG (`enable_nag`)**。\n"
            "* **分辨率连线 (`[01]` ➔ `[06]`)**: 将 `[01]` 的 `final_width` 与 `final_height` 连接至 `[06]` 的 `video_width` 与 `video_height` (`base_width`/`base_height` 仅连接至 `[03]` 与 `[04]`)。"
        ),
        "suno": (
            "### 🎵 2. `EZ [12]` SUNO 音乐视频、一键歌词➔MV分镜提示词 (`➔ [02]`)、`v44` 单通精准口型同步与严格旁路\n"
            "* **🎬 一键歌词转 MV 分镜 (`🎬 生成 MV 提示词 ➔ [02]`, `v42` + `v44`/`v45`)**: 将歌词转换为纯视觉 MV 分镜 (`叙事 MV` 或 `舞台 MV`)，配合无中断单通 Joint AV 相位锁口型同步、静音区间自然闭口及 `[01]`/`[13]` 参考人物身份锁定。选择 `Bypass / Off` 或 `Ctrl+B` 时 100% 阻断缓存音频泄漏。"
        ),
        "models": (
            "### 🧬 3. PRISM 正交 SVD、方言净化器、TURBO-SHIELD 与 MINIMAX H3 (`[02]`–`[10]`)\n"
            "* **🧹 Krea 2 自然散文净化器与 Pony/Illustrious 括号规范器 (`[02]` & `[03]`)**: 在 Krea 2/Flux 模式下自动剥离 `(tag:1.2)` 权重括号与冗余从句并转换为自然镜头散文；在 Pony/Illustrious 模式下自动转义无权重括号 `\\(medium\\)`。\n"
            "* **💎 PRISM 正交 SVD 子空间对齐与 Turbo-Shield (`[03]`、`[05]`、`[10]`)**: 将副槽位 LoRA (`Slot 2..3`) 及加速 Turbo LoRA 正交投影至主角色 LoRA (`Slot 1`) 的主奇异向量空间之外，100% 保留皮肤毛孔与面部特征。\n"
            "* **🖼️ 精选 Krea 2 图像底模清单 (`EZ [03]`/`[04]`，内置 `EZ-03-TURBO-GUARD` 防双重加速过曝)**: Raw 底模 = `krea-2-raw-int8-convrot.safetensors`、`museByStableYogi_v35Int8Extended.safetensors`、`snofsSexNudesAndOther_krea2RawV14_int8.safetensors` | 内置 Turbo = `museByStableYogi_v25NVFP4Turbo.safetensors` (RTX 50 NVFP4)、`DasiwaKrea2TurboRaw_cutedisasterV2Turbo_full_int8.safetensors`。\n"
            "* **📦 官方 HuggingFace 仓库与最佳 MiniMax H3 模型清单 (`https://huggingface.co/DeepBeepMeep/MiniMax-H3/tree/main`)**:\n"
            "  * **UNet**: `10Eros_Max_SingularityV2_PRISM2_PikaFlex_0.85_int8HQ.safetensors` 或 `FastH3-Omni-NVFP4-QAD-pruned_rank8_nvfp4.safetensors` (`13.8 GB`) | **Ref2VA**: `Minimax-h3_Singularity_ref2va_v2_pruned_int8_convrot.safetensors`。\n"
            "  * **CLIP (`minimax`)**: `qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors` | **Video VAE (16-bit 零对比度漂移)**: `MiniMax-H3-video_vae_fp16.safetensors` (`5.21 GB`) | **Audio VAE**: `MiniMax-H3-audio_vae_fp32.safetensors` (`605 MB`)。\n"
            "  * **顶级 LoRA (`/loras`)**: Turbo (仅用于无内置Turbo底模) = `minimax_h3_dmad_8step_full_critic_lora_bf16.safetensors` (`1.38 GB`) | 锐度微距增强 = `minimax_h3_lms_v1.0_r64.safetensors` (`0.20–0.30`)。"
        ),
        "upscale": (
            "### 🚀 4. `v45` `SEEDVR2` 时序扩散视频超分、`Safetensors > GGUF` 铁律、纯净 `4x➔2x` 与 `RIFE IFNet` (`[08]` & `[10]`)\n"
            "* **🧬 `v45` 原生 `SeedVR2` 时序扩散超分 (`models/SEEDVR2/`)**: 在 **`RIFE` 2x 补帧之前 (24 FPS)** 按切镜隔离的 `4n+1` 时序窗口运行 `seedvr2_ema_3b_fp8_e4m3fn.safetensors` / `7B` + 必备 `ema_vae_fp16.safetensors`。`EZ [10]`/`[08]` 支持缺失模型硬件最优自动下载，并严格执行 `.safetensors > .gguf` 优先级 (仅存在 GGUF 时需显式开启 `allow_explicit_gguf`)。\n"
            "* **💎 100% 无稀释 Spandrel 神经超分 (`4x-ClearRealityV1.pth`)** + `enable_frequency_polish = false` 默认 + 自动避开切镜边界的原生 `RIFE IFNet` (`rife49.pth`)。"
        ),
        "tips": (
            "### 💡 5. TIPS & TRICKS: `v49` `Slot [5]` 盲视觉事件转提示词、定时切入 (`slot5_timeline_entry_sec`)、3D姿态桥接与 `v40` 切镜隔离\n"
            "* **🎯 `v47`–`v49` `EZ [13] Slot [5]` 实战技巧**: 可选 `VLM_Action_And_Event_To_Prompt_Only` (0% 潜空间像素污染)、`Hybrid_VLM_Event_Prompt` 或 `Latent_3DVAE_Motion_Capture`。设置 `slot5_timeline_entry_sec` (如 `10.0s`) 可在歌唱/对话中途平滑引入参考动作，自动触发无硬编码 3D 姿态桥接 (`cross_slot_pose_divergence`)、重心镜头跟随与通用空间支撑物理 (`[02]` 指定家具 / `Slot [1]` 可见墙体或车辆 / 零幻觉家具纯地面人体力学支撑)。\n"
            "* **🎬 5秒窗口景别隔离与切镜续尾**、**`EZ [04]` 100% 纯净 VAE 解码 (`0.01` 步进)** 及最大 **`360s` / `72镜头`** 动态扩展。"
        ),
        "omniref": (
            "### 🖼️ 6. `EZ [13]` 全能五槽位参考中心、`v45` `EZ [01]` 生成模式最高权威、`EZ [14]` 总控台与 `EZ [15]` REFPACK 构建器\n"
            "* **🎯 `v45` `EZ [01]` `generation_mode` 严格权威**: 无论节点执行顺序如何，`T2I (Empty Canvas)` 均彻底屏蔽参考图；`I2I/I2V` 配合 Suno MV (`Auto`) 时自动检测 `[01]` 与 `[13]` 激活参考图并锁死角色身份。\n"
            "* **🧼 零人工像素涂改 (`v41`) + `EZ [15]` 参考包构建器**: `Slot [1]`–`[4]` 参考图与 `Slot [5]` 参考视频均以 100% 原始锐度无损送入 `[02]`、`[04]` 与 `[07]`，配合 `EZ [14]` 一键旁路总控及 `EZ [15]` `.safetensors` 参考包构建器 (`models/refpacks/`)。"
        ),
        "basics": (
            "### 🎓 7. BASICS — 新手入门指南 (ComfyUI 基础、模型类型、LoRA/DoRA、PRISM Foundry 与资源文件)\n"
            "* **ComfyUI 基础、纯平涂 2D 赛璐璐动漫引擎 (`EZ-03-ANIME-TURBO-BYPASS` + Illustrious XL `EZ-04-ILLUSTRIOUS-AUTO`)、双轨暗黑奇幻引擎 (`dark-fantasy-real` ARRI 实拍暗黑电影 / `dark-fantasy-cgi` 暗黑破坏神IV 预渲染 3D 过场动画 + `EZ-03-ANTI3D-GUARD`) 及 PRISM Model Foundry (`BF16`/跨秩SVD融合/负权重Anti-3D减法/`ARCH_MISMATCH`跨架构防护)**。"
        ),
        "prism_recipes": (
            "### 🧬 8. 九大 PRISM 正交 SVD 融合配方 (`ez_h3_01`–`09`)、`EZ [05]` 黄金组合与音频/动作准则\n"
            "* **🛡️ 核心校准准则 (`EZ [03]`、`[05]`、`[10]`)**: `remote_hub_mode = local_priority` 确保本地槽位选择始终优先于 `[10]`。原生非加速 UNet 使用完整权重 (`0.70–0.90`) 并开启 `ez_h3_06` Turbo；内建 PRISM/Turbo 底模 (`SingularityV2_PRISM2`) 需将 LoRA 权重**下调 25–30%** (`0.50–0.65`) 且保持 `enable_video_turbo_lora = OFF`。纯视觉融合包 (`01`–`04`、`07`–`09`) 保持 `Audio = 0.00` (仅在 `ez_h3_05` 与 `ez_h3_06` 上开启 `Audio = 0.75–1.00`)。\n"
            "* **⚗️ 九大 PRISM 正交 SVD 配方 (`BF16`)**: `01 cinema_physics_core` (SFW 电影与MV主锚点) | `02 kinetic_combat_motion` (动作/武打/舞蹈) | `03 mystic_skin_realism` (写实肌肤与NSFW主锚点) | `04 intimate_anatomy_jiggle` (Slot 2 软体解剖物理) | `05 sexgod_vocal_drive` (音视频同步 `Audio: 0.85`) | `06 dmad_pika_turbo_8step` (8步混合Turbo加速) | `07 sakuga_anime_physics` (SFW 2D作画) | `08 anime_nsfw_sakuga` (2D NSFW作画) | `09 glamour_uncensored_skin` (R级唯美与暗黑奇幻)。"
        ),
    },
}


def resolve_note_locale_code(note_locale: str = "Auto (Follow Active UI Locale)") -> str:
    raw = str(note_locale or "").strip().upper()
    for code in ("EN", "SV", "ZH", "JA", "ES", "DE", "FR"):
        if raw.startswith(code):
            return code
    try:
        loc_payload = load_project_locales_payload()
        active = str(loc_payload.get("active_locale", "EN")).strip().upper()
        if active in STUDIO_GUIDE_CHAPTERS:
            return active
    except Exception:
        pass
    return "EN"


def _build_localized_changelog_markdown(lang_code: str, ver_tag: str) -> str:
    code = str(lang_code or "EN").strip().upper()
    localized_changelogs: Dict[str, str] = {
        "EN": (
            f"### 📜 10. VERSION & PATCH CHANGELOG (`{ver_tag}` | Freemium `1.5.x-PRODUCTION` | IDP `5.7.x-PRODUCTION`)\n"
            f"* **`{ver_tag}` [PRODUCTION] (`v51`–`v102` — External `negative_prompts.txt`, Separate Image/Video Negatives, Optional NAG & 7-Language UI)**:\n"
            "  * **Root `negative_prompts.txt` + Zero Hardcoded Negatives (`v101`–`v102`)**: Removed all hardcoded negative prompt defaults from `[02]`, `[03]`, `[04]`, and `[06]` in favor of live hot-reloaded `ez_cinematrix_core/negative_prompts.txt` (weight-free DiT syntax), split `image_negative_prompt` vs `video_negative_prompt`, and added optional **NAG (`enable_nag`)** in `[04]` & `[07]` for `CFG = 1.0` Turbo guidance.\n"
            "  * **100% Native 7-Language UI Parity (`EN`, `SV`, `ZH`, `JA`, `ES`, `DE`, `FR`)**: Full localization across all 15 Cinematrix nodes (`[01]`–`[15]`), canvas status pills, Omni 5-Slot cards, `[02]` Negative Prompt Drawer, `[04]`/`[07]`/`[08]` media players, `[10]` Model Hub, `[11]` Studio Handbook & Changelog, `[12]` Suno MV HUD, `[14]` Switchboard, `[15]` RefPack Builder, and Thumbnail Media Picker.\n"
            "  * **Compact Thumbnail Media Picker (`[01]` & `[13]`)**: Instant thumbnail + resolution dropdown next to filenames in `ComfyUI/input` without opening the OS file explorer.\n"
            "  * **`EZ [13] Slot [5]` Blind Event-to-Prompt, Timed Entry (`slot5_timeline_entry_sec`) & 3D Pose-Bridge (`v47`–`v51`)**: Zero-bleed 2-pass Qwen3-VL action extraction, timed mid-song/dialogue motion entry, continuous 3D pose bridging without hardcoded poses, and automatic `REF2VA ➔ I2VA` UNet guard.\n"
            "* **`3.10.0-PRODUCTION` / `1.5.0-PRODUCTION` [MINOR] (`v45`)**: Native `SeedVR2` Temporal Video Diffusion Upscaler (`4n+1` 3D Causal Video VAE before `RIFE`) in `EZ [08]`, hardware-optimal auto-download + strict `Safetensors > GGUF` law in `EZ [10]`/`[08]`, and authoritative `EZ [01]` `T2I` vs `I2I/I2V` + Suno MV reference lock (`[01]`, `[12]`, `[13]`).\n"
            "* **`3.9.8-PRODUCTION` / `1.4.8-PRODUCTION` [HOTFIX] (`v44`)**: Restored MiniMax H3 Joint AV Lip-Sync & Phase-Lock across vocals, speech (`Spoken_Word`), and Slot-5 reference video audio — uninterrupted 1-pass sampling, zero synthetic `vis_cpu` box perturbation, and natural closed-mouth rest during silent intervals.\n"
            "* **`3.9.7-PRODUCTION` / `1.4.7-PRODUCTION` [HOTFIX] (`v43`)**: Updated `EZ [11] Studio Note` (all 10 chapters & 7 locales incl. `8. PRISM Recipes` & `10. Changelog` tabs) and synchronized suite manuals (`README_MANUAL.md`, `PRISM Master Handbook`, `System Manual`).\n"
            "* **`3.9.6-PRODUCTION` / `1.4.6-PRODUCTION` [HOTFIX] (`v42`)**: Suno Lyrics-to-Music-Video Storyboard (`🎬 Build MV Prompt ➔ [02]`, `Story-MV` vs `Scene-MV`, `lyrics_to_mv_prompt_mode` & 6th pin `music_video_prompt` with zero TTS/karaoke bleed)."
        ),
        "ZH": (
            f"### 📜 10. 版本与补丁更新日志 (`{ver_tag}` | Freemium `1.5.x-PRODUCTION` | IDP `5.7.x-PRODUCTION`)\n"
            f"* **`{ver_tag}` [PRODUCTION] (`v51`–`v82` — 七国语言原生界面同步、缩略图媒体选择器与 Slot [5] 3D 姿态桥接)**:\n"
            "  * **七国语言 100% 原生本地化 (`EN`、`SV`、`ZH`、`JA`、`ES`、`DE`、`FR`)**: 全面覆盖 `[01]`–`[15]` 节点标题、画布状态徽章、`[13]` 五槽位参考卡片、`[02]` 负面提示词抽屉、`[04]`/`[07]`/`[08]` 预览播放器、`[10]` 模型中心、`[11]` 手册与更新日志、`[12]` Suno MV 面板、`[14]` 远程总控台及 `[15]` 参考包构建器。\n"
            "  * **内嵌缩略图文件选择器 (`[01]` & `[13]`)**: 点击槽位直接在列表内显示缩略图与分辨率，无需弹出系统资源管理器。\n"
            "  * **`EZ [13] Slot [5]` 盲事件提取、定时切入 (`slot5_timeline_entry_sec`) 与 3D 姿态桥接 (`v47`–`v51`)**: 零像素污染动作提取、中段平滑切入、无硬编码三维姿态桥接与 `REF2VA ➔ I2VA` 自动回退保护。\n"
            "* **`3.10.0-PRODUCTION` / `1.5.0-PRODUCTION` [MINOR] (`v45`)**: `EZ [08]` 原生 `SeedVR2` 时序扩散视频超分 (`RIFE` 2x 补帧前 `4n+1` 批次)，`EZ [10]`/`[08]` 硬件最优自动下载与严格 `Safetensors > GGUF` 优先级，以及 `EZ [01]` `T2I` vs `I2I/I2V` 最高生成模式权威。\n"
            "* **`3.9.8-PRODUCTION` / `1.4.8-PRODUCTION` [HOTFIX] (`v44`)**: 修复并增强 MiniMax H3 音视频联合单通口型同步与相位锁定 (`Spoken_Word`、演唱及 Slot-5 视频原声)，静音区间自然闭口且零 `vis_cpu` 伪影。\n"
            "* **`3.9.7-PRODUCTION` / `1.4.7-PRODUCTION` [HOTFIX] (`v43`)**: 升级 `EZ [11]` 工作室手册（全 10 章节与 7 语言支持，新增 `8. PRISM 融合配方` 与 `10. 更新日志` 标签页）。\n"
            "* **`3.9.6-PRODUCTION` / `1.4.6-PRODUCTION` [HOTFIX] (`v42`)**: 新增 Suno 一键歌词转 MV 分镜提示词 (`🎬 生成 MV 提示词 ➔ [02]`、第六输出引脚 `music_video_prompt`，彻底杜绝朗读或卡拉OK字幕污染)。"
        ),
        "JA": (
            f"### 📜 10. バージョン & パッチ更新履歴 (`{ver_tag}` | Freemium `1.5.x-PRODUCTION` | IDP `5.7.x-PRODUCTION`)\n"
            f"* **`{ver_tag}` [PRODUCTION] (`v51`–`v82` — 7言語ネイティブUI完全対応・サムネイルピッカー & Slot [5] 3Dポーズブリッジ)**:\n"
            "  * **全7言語 100% ネイティブ表示 (`EN`, `SV`, `ZH`, `JA`, `ES`, `DE`, `FR`)**: 全15ノード (`[01]`–`[15]`) のヘッダーバッジ、`[13]` 5スロットUI、`[02]` ネガティブプロンプトドロワー、`[04]`/`[07]`/`[08]` プレイヤー、`[10]` モデルハブ、`[11]` ハンドブック＆更新履歴、`[12]` Suno MV HUD、`[14]` スイッチボード、`[15]` RefPackビルダーを完全翻訳。\n"
            "  * **サムネイル付きメディアピッカー (`[01]` & `[13]`)**: OSのエクスプローラーを開かず、ファイル名横に縮小プレビューと解像度を一覧表示。\n"
            "  * **`EZ [13] Slot [5]` ブラインド動作抽出・時間指定切替 (`slot5_timeline_entry_sec`) & 3Dポーズブリッジ (`v47`–`v51`)**: ピクセル混入ゼロの2パス動作抽出、曲途中からの滑らかなモーション導入、自動 `REF2VA ➔ I2VA` UNet保護を搭載。\n"
            "* **`3.10.0-PRODUCTION` / `1.5.0-PRODUCTION` [MINOR] (`v45`)**: `EZ [08]` 純正 `SeedVR2` 時間軸拡散超解像 (`RIFE` 前に `4n+1` 実行)、自動モデル取得 + `Safetensors > GGUF` 原則、`EZ [01]` `T2I` vs `I2I/I2V` モード優先権を実装。\n"
            "* **`3.9.8-PRODUCTION` / `1.4.8-PRODUCTION` [HOTFIX] (`v44`)**: MiniMax H3 Joint AV 1パス高精度リップシンク＆位相ロックを復元（歌唱・会話・Slot-5音声対応、無音時の自然な口閉じ）。\n"
            "* **`3.9.7-PRODUCTION` / `1.4.7-PRODUCTION` [HOTFIX] (`v43`)**: `EZ [11] Studio Note` 全10章・7言語対応 (`8. PRISM レシピ` & `10. 更新履歴` タブ追加) およびマニュアル同期。\n"
            "* **`3.9.6-PRODUCTION` / `1.4.6-PRODUCTION` [HOTFIX] (`v42`)**: Suno 歌詞➔MVストーリーボード (`🎬 MVプロンプト作成 ➔ [02]`、第6出力ピン `music_video_prompt`、TTS/字幕混入ゼロ) を追加。"
        ),
        "ES": (
            f"### 📜 10. HISTORIAL DE VERSIONES Y PARCHES (`{ver_tag}` | Freemium `1.5.x-PRODUCTION` | IDP `5.7.x-PRODUCTION`)\n"
            f"* **`{ver_tag}` [PRODUCTION] (`v51`–`v82` — Representación Nativa en 7 Idiomas, Selector con Miniaturas y Puente 3D Slot [5])**:\n"
            "  * **Paridad Nativa al 100% en 7 Idiomas (`EN`, `SV`, `ZH`, `JA`, `ES`, `DE`, `FR`)**: Traducción completa en los 15 nodos (`[01]`–`[15]`), insignias de estado en lienzo, tarjetas de 5 ranuras en `[13]`, cajón negativo en `[02]`, visores `[04]`/`[07]`/`[08]`, Hub `[10]`, Manual e Historial `[11]`, Suno `[12]`, Conmutador `[14]` y RefPack Builder `[15]`.\n"
            "  * **Selector Compacto con Miniaturas (`[01]` y `[13]`)**: Muestra miniatura y resolución junto al nombre de archivo en `ComfyUI/input` sin abrir el explorador del sistema.\n"
            "  * **`EZ [13] Slot [5]` Acción➔Prompt, Entrada Temporizada (`slot5_timeline_entry_sec`) y Puente 3D (`v47`–`v51`)**: Extracción visual sin sangrado de píxeles, transición suave a mitad de escena y guardia automática `REF2VA ➔ I2VA`.\n"
            "* **`3.10.0-PRODUCTION` / `1.5.0-PRODUCTION` [MINOR] (`v45`)**: Escalador temporal `SeedVR2` (`4n+1` antes de `RIFE`) en `EZ [08]`, auto-descarga óptima + ley `Safetensors > GGUF` en `EZ [10]`/`[08]` y autoridad estricta `EZ [01]` `T2I` vs `I2I/I2V`.\n"
            "* **`3.9.8-PRODUCTION` / `1.4.8-PRODUCTION` [HOTFIX] (`v44`)**: Sincronización labial Joint AV de 1 pase en MiniMax H3 para canto, voz hablada (`Spoken_Word`) y audio Slot-5 con reposo bucal natural en silencio.\n"
            "* **`3.9.7-PRODUCTION` / `1.4.7-PRODUCTION` [HOTFIX] (`v43`)**: Actualización de `EZ [11] Studio Note` (10 capítulos y 7 idiomas incl. pestañas `8. Recetas PRISM` y `10. Historial`).\n"
            "* **`3.9.6-PRODUCTION` / `1.4.6-PRODUCTION` [HOTFIX] (`v42`)**: Storyboard Letra-a-Video Musical en Suno (`🎬 Crear Prompt MV ➔ [02]`, salida `music_video_prompt` sin subtítulos ni TTS)."
        ),
        "DE": (
            f"### 📜 10. VERSIONS- & PATCH-PROTOKOLL (`{ver_tag}` | Freemium `1.5.x-PRODUCTION` | IDP `5.7.x-PRODUCTION`)\n"
            f"* **`{ver_tag}` [PRODUCTION] (`v51`–`v82` — Native 7-Sprachen-Darstellung, Miniaturansicht-Auswahl & Slot [5] 3D-Pose-Bridge)**:\n"
            "  * **100% Native 7-Sprachen-Parität (`EN`, `SV`, `ZH`, `JA`, `ES`, `DE`, `FR`)**: Vollständige Lokalisierung aller 15 Cinematrix-Nodes (`[01]`–`[15]`), Status-Badges, `[13]` 5-Slot-Karten, `[02]` Negativ-Prompt-Schublade, `[04]`/`[07]`/`[08]` Player, `[10]` Modell-Hub, `[11]` Handbuch & Änderungsprotokoll, `[12]` Suno MV HUD, `[14]` Switchboard und `[15]` RefPack-Builder.\n"
            "  * **Kompakter Thumbnail-Medienwähler (`[01]` & `[13]`)**: Direkte Miniaturansicht + Auflösung neben dem Dateinamen ohne Öffnen des Windows-Explorers.\n"
            "  * **`EZ [13] Slot [5]` Blind Event-to-Prompt, Timed Entry (`slot5_timeline_entry_sec`) & 3D-Pose-Bridge (`v47`–`v51`)**: Pixelfreie Bewegungsanalyse, zeitgesteuerter Einstieg mitten im Dialog/Song und automatischer `REF2VA ➔ I2VA` UNet-Schutz.\n"
            "* **`3.10.0-PRODUCTION` / `1.5.0-PRODUCTION` [MINOR] (`v45`)**: Natives `SeedVR2` Temporal Video Diffusion Upscaling (`4n+1` vor `RIFE`) in `EZ [08]`, Auto-Download + striktes `Safetensors > GGUF` Gesetz in `EZ [10]`/`[08]` sowie `EZ [01]` `T2I` vs `I2I/I2V` Modus-Autorität.\n"
            "* **`3.9.8-PRODUCTION` / `1.4.8-PRODUCTION` [HOTFIX] (`v44`)**: Unterbrechungsfreie MiniMax H3 1-Pass Joint-AV Lippensynchronisation für Gesang, Sprache (`Spoken_Word`) und Slot-5-Audio inklusive natürlicher Mundruhe.\n"
            "* **`3.9.7-PRODUCTION` / `1.4.7-PRODUCTION` [HOTFIX] (`v43`)**: `EZ [11] Studio Note` mit allen 10 Kapiteln & 7 Sprachen (inkl. `8. PRISM-Rezepte` & `10. Änderungsprotokoll`).\n"
            "* **`3.9.6-PRODUCTION` / `1.4.6-PRODUCTION` [HOTFIX] (`v42`)**: Suno Songtext-zu-Musikvideo-Storyboard (`🎬 MV-Prompt erstellen ➔ [02]`, 6. Ausgang `music_video_prompt` ohne Karaoke-Text)."
        ),
        "FR": (
            f"### 📜 10. JOURNAL DES VERSIONS & CORRECTIFS (`{ver_tag}` | Freemium `1.5.x-PRODUCTION` | IDP `5.7.x-PRODUCTION`)\n"
            f"* **`{ver_tag}` [PRODUCTION] (`v51`–`v82` — Représentation Native en 7 Langues, Sélecteur à Miniatures & Pont 3D Slot [5])**:\n"
            "  * **Parité Native à 100% en 7 Langues (`EN`, `SV`, `ZH`, `JA`, `ES`, `DE`, `FR`)**: Traduction intégrale des 15 nœuds (`[01]`–`[15]`), badges d'état canevas, cartes 5 slots `[13]`, tiroir négatif `[02]`, lecteurs `[04]`/`[07]`/`[08]`, Hub `[10]`, Manuel & Journal `[11]`, Suno `[12]`, Commutateur `[14]` et Constructeur RefPack `[15]`.\n"
            "  * **Sélecteur Média Compact avec Miniatures (`[01]` & `[13]`)**: Affiche miniature et résolution à côté du nom de fichier dans `ComfyUI/input` sans ouvrir l'explorateur système.\n"
            "  * **`EZ [13] Slot [5]` Action➔Prompt, Entrée Temporisée (`slot5_timeline_entry_sec`) & Pont 3D (`v47`–`v51`)**: Extraction d'action sans fuite latente, déclenchement en cours de chant/dialogue et sécurité automatique `REF2VA ➔ I2VA`.\n"
            "* **`3.10.0-PRODUCTION` / `1.5.0-PRODUCTION` [MINOR] (`v45`)**: Upscaler temporel `SeedVR2` (`4n+1` avant `RIFE`) dans `EZ [08]`, téléchargement auto + règle `Safetensors > GGUF` dans `EZ [10]`/`[08]` et autorité stricte `EZ [01]` `T2I` vs `I2I/I2V`.\n"
            "* **`3.9.8-PRODUCTION` / `1.4.8-PRODUCTION` [HOTFIX] (`v44`)**: Lip-sync Joint AV 1-passe MiniMax H3 restauré pour chant, voix parlée (`Spoken_Word`) et audio Slot-5 avec repos buccal naturel en silence.\n"
            "* **`3.9.7-PRODUCTION` / `1.4.7-PRODUCTION` [HOTFIX] (`v43`)**: Mise à jour `EZ [11] Studio Note` (10 chapitres & 7 langues incl. onglets `8. Recettes PRISM` et `10. Journal`).\n"
            "* **`3.9.6-PRODUCTION` / `1.4.6-PRODUCTION` [HOTFIX] (`v42`)**: Storyboard Paroles-vers-Clip Suno (`🎬 Créer Prompt MV ➔ [02]`, 6e sortie `music_video_prompt` sans sous-titres karaoké)."
        ),
    }
    return localized_changelogs.get(code, localized_changelogs["EN"])


def _load_runtime_changelog_markdown(lang: str = "SV") -> Tuple[str, str]:
    here = Path(__file__).resolve()
    candidates = [
        here.parent.parent / "CHANGELOG.md",
        here.parent.parent.parent / "CHANGELOG.md",
        here.parent.parent.parent.parent / "RELEASES" / "CHANGELOG.md",
        here.parent / "BLUEPRINTS" / "00_cinematrix_core" / "CHANGELOG.md",
    ]
    ver_tag = "3.10.0-PRODUCTION"
    disk_sv_md = ""
    for cand in candidates:
        if cand.is_file():
            raw_md = cand.read_text(encoding="utf-8", errors="replace").strip()
            if raw_md:
                m_ver = re.search(r"(\d+\.\d+\.\d+-(?:DEV|STAGING|PRODUCTION))", raw_md)
                if m_ver:
                    ver_tag = m_ver.group(1)
                disk_sv_md = raw_md
                break
    code_up = str(lang or "EN").strip().upper()
    if code_up.startswith("SV"):
        if disk_sv_md:
            return (ver_tag, disk_sv_md)
        fallback_sv = (
            f"### 📜 10. VERSIONS- & UPPDATERINGSLOGG (`{ver_tag}` | Freemium `1.5.0-PRODUCTION` | IDP `5.7.0-PRODUCTION`)\n"
            "* **`3.10.0-PRODUCTION` / `1.5.0-PRODUCTION` [MINOR] (`v45`)**: Äkta `SeedVR2` Temporal Video Diffusion Upscaler (`4n+1` 3D Causal Video VAE före `RIFE`) i `EZ [08]`, hårdvaruoptimal auto-nedladdning + strikt `Safetensors > GGUF`-lag i `EZ [10]`/`[08]`, samt suverän `EZ [01]` `T2I` vs `I2I/I2V`-auktoritet & Suno MV-referensskydd (`[01]`, `[12]`, `[13]`).\n"
            "* **`3.9.8-PRODUCTION` / `1.4.8-PRODUCTION` [HOTFIX] (`v44`)**: Återställd MiniMax H3 Joint AV Lip-Sync & Faslåsning för sång, tal (`Spoken_Word`) och Slot-5 video-ljud — obruten 1-pass sampling, noll syntetisk `vis_cpu`-rektangel och naturlig munvila i tystnad.\n"
            "* **`3.9.7-PRODUCTION` / `1.4.7-PRODUCTION` [HOTFIX] (`v43`)**: Uppdaterad `EZ [11] Studio Note` (alla 10 kapitel & 7 språk inkl. flikar för `8. PRISM Recept` & `10. Changelog`) samt synkade manualer (`README_MANUAL.md`, `PRISM Master-Handbok`, `System Manual`).\n"
            "* **`3.9.6-PRODUCTION` / `1.4.6-PRODUCTION` [HOTFIX] (`v42`)**: Suno Låttext-till-Musikvideo-Prompt (`🎬 Skapa MV-Prompt ➔ [02]`, `Story-MV` vs `Scen-MV`, `lyrics_to_mv_prompt_mode` & 6:e pin `music_video_prompt` utan TTS/karaoke-text)."
        )
        return (ver_tag, fallback_sv)
    return (ver_tag, _build_localized_changelog_markdown(code_up, ver_tag))


def compile_localized_studio_note_markdown(
    topic_preset: str,
    note_locale: str = "Auto (Follow Active UI Locale)",
    custom_notes: str = "",
    cinematrix_bus: Dict[str, Any] | None = None,
) -> Tuple[str, Dict[str, Any], Dict[str, Any]]:
    lang = resolve_note_locale_code(note_locale)
    chapters = STUDIO_GUIDE_CHAPTERS.get(lang, STUDIO_GUIDE_CHAPTERS["EN"])
    preset_str = str(topic_preset or NOTE_TOPIC_PRESETS[0])
    active_ver_tag, changelog_section_md = _load_runtime_changelog_markdown(lang)

    selected_blocks = []
    if preset_str.startswith("1."):
        selected_blocks.append(chapters["howto"])
    elif preset_str.startswith("2.") and "Suno" in preset_str:
        selected_blocks.append(chapters["suno"])
    elif preset_str.startswith("3."):
        selected_blocks.append(chapters["models"])
    elif preset_str.startswith("4."):
        selected_blocks.append(chapters["upscale"])
    elif preset_str.startswith("5."):
        selected_blocks.append(chapters["tips"])
    elif preset_str.startswith("6.") and "Omni-Reference" in preset_str:
        selected_blocks.append(chapters.get("omniref", chapters["howto"]))
    elif preset_str.startswith("7.") and "Basics" in preset_str:
        selected_blocks.append(chapters.get("basics", STUDIO_GUIDE_CHAPTERS["EN"]["basics"]))
    elif preset_str.startswith("8.") and "PRISM Merge" in preset_str:
        selected_blocks.append(chapters.get("prism_recipes", STUDIO_GUIDE_CHAPTERS["SV"]["prism_recipes"] if lang == "SV" else STUDIO_GUIDE_CHAPTERS["EN"]["prism_recipes"]))
    elif "Custom Studio Notes Only" in preset_str or preset_str.startswith("9."):
        selected_blocks.clear()
    elif preset_str.startswith("10.") or "Changelog" in preset_str:
        selected_blocks.append(changelog_section_md)
    else:
        selected_blocks.extend([
            chapters["howto"],
            chapters.get("omniref", ""),
            chapters["suno"],
            chapters["models"],
            chapters.get("prism_recipes", STUDIO_GUIDE_CHAPTERS["EN"].get("prism_recipes", "")),
            chapters["upscale"],
            chapters["tips"],
            chapters.get("basics", STUDIO_GUIDE_CHAPTERS["EN"]["basics"]),
            changelog_section_md,
        ])

    custom_headers = {
        "SV": "### 📝 EGNA STUDIO-ANTECKNINGAR",
        "EN": "### 📝 CUSTOM STUDIO NOTES",
        "ZH": "### 📝 自定义工作室笔记",
        "JA": "### 📝 カスタムスタジオノート",
        "ES": "### 📝 NOTAS PROPIAS DE ESTUDIO",
        "DE": "### 📝 EIGENE STUDIO-NOTIZEN",
        "FR": "### 📝 NOTES STUDIO PERSONNALISÉES",
    }
    user_note_clean = str(custom_notes or "").strip()
    if user_note_clean:
        selected_blocks.append(f"{custom_headers.get(lang, custom_headers['EN'])}\n{user_note_clean}")

    bus_out: Dict[str, Any] = dict(cinematrix_bus) if isinstance(cinematrix_bus, dict) else {}
    suno_pkg = (bus_out.get("suno_music_studio") or bus_out.get("suno_audio_package")) if not bus_out.get("suno_bypassed") else None
    if not bus_out.get("suno_bypassed") and not (isinstance(suno_pkg, dict) and suno_pkg.get("active")):
        try:
            from .engine_ez_12_cinematrix_suno_music_studio import get_active_suno_session_package
            cached_suno = get_active_suno_session_package()
            if isinstance(cached_suno, dict) and cached_suno.get("active"):
                suno_pkg = cached_suno
        except Exception:
            suno_pkg = None

    live_g: Dict[str, Any] = {}
    try:
        from ..EZ_ADAPTERS.adapter_ez_02_cinematrix_qwenvl_timeline import _ACTIVE_QWENVL_SCENE_STATE
        if isinstance(_ACTIVE_QWENVL_SCENE_STATE, dict):
            live_g.update(_ACTIVE_QWENVL_SCENE_STATE)
    except Exception:
        pass
    try:
        from server import PromptServer
        ps = getattr(PromptServer, "instance", None)
        pq = getattr(ps, "prompt_queue", None) if ps is not None else None
        running = getattr(pq, "currently_running", None) if pq is not None else None
        if isinstance(running, dict) and len(running) > 0:
            active_item = next(iter(running.values()))
            p_graph = active_item[2] if isinstance(active_item, (list, tuple)) and len(active_item) > 2 and isinstance(active_item[2], dict) else None
            if isinstance(p_graph, dict):
                for n_def in p_graph.values():
                    if not isinstance(n_def, dict):
                        continue
                    ct = str(n_def.get("class_type", "") or "")
                    n_in = n_def.get("inputs") if isinstance(n_def.get("inputs"), dict) else {}
                    if "QwenVL" in ct or "EZ_02" in ct:
                        for k_q in ("style_target", "content_rating_mode", "compiler_seed", "subject_stance_posture", "body_choreography_preset", "camera_trajectory_arc"):
                            val_q = n_in.get(k_q)
                            if val_q is not None and not isinstance(val_q, list):
                                live_g[k_q] = val_q
                    elif "ThreeStage" in ct or "Krea2" in ct or "EZ_04" in ct:
                        if n_in.get("seed") is not None and not isinstance(n_in.get("seed"), list):
                            live_g["krea2_seed"] = n_in.get("seed")
                    elif "VideoDirector" in ct or "EZ_06" in ct:
                        if n_in.get("frame_rate") is not None and not isinstance(n_in.get("frame_rate"), list):
                            live_g["frame_rate"] = n_in.get("frame_rate")
                    elif "CinemaVault" in ct or "EZ_08" in ct:
                        for k_v in ("upscale_model_name", "detailer_1x_model_name"):
                            val_v = n_in.get(k_v)
                            if val_v is not None and not isinstance(val_v, list):
                                live_g[k_v] = val_v
    except Exception:
        pass

    telemetry_summary = ""
    if bus_out or live_g or (isinstance(suno_pkg, dict) and suno_pkg.get("active")):
        style_t = str(bus_out.get("style_target") or live_g.get("style_target") or "original").strip()
        raw_rat = str(bus_out.get("content_rating_mode") or live_g.get("content_rating_mode") or "Uncensored").strip()
        rating_t = "SFW" if raw_rat.lower().startswith("sfw") else ("NSFW" if "explicit" in raw_rat.lower() else "Uncensored")
        img_seed = bus_out.get("krea2_seed") or live_g.get("krea2_seed") or bus_out.get("compiler_seed") or live_g.get("compiler_seed") or "auto"
        vid_fps = bus_out.get("final_fps", bus_out.get("frame_rate", live_g.get("frame_rate", 24)))
        up_mod = bus_out.get("upscale_model_name") or live_g.get("upscale_model_name") or "None"
        det_1x = bus_out.get("detailer_1x_model_name") or live_g.get("detailer_1x_model_name") or "None"
        cam_lock = "STATIC_LOCK" if bus_out.get("static_camera_lock") else "DYNAMIC"
        stance_k = str(bus_out.get("resolved_stance_key") or live_g.get("subject_stance_posture") or "auto").split(" ")[0]
        choreo_k = str(bus_out.get("resolved_choreo_key") or live_g.get("body_choreography_preset") or "auto").split(" ")[0]
        arc_k = str(bus_out.get("resolved_arc_key") or live_g.get("camera_trajectory_arc") or "auto").split(" ")[0]
        dir3_tag = f" | 🎬 3Axis=[{stance_k}/{choreo_k}/{arc_k}]"
        prism_img = bus_out.get("prism_image_lora_telemetry") or {}
        prism_vid = bus_out.get("prism_video_lora_telemetry") or {}
        prism_lat = bus_out.get("prism_latent_spectral_telemetry") or {}
        prism_tag = (
            f" | 💎 PRISM=[03:{'ON' if prism_img.get('turbo_shield_active') else 'READY'}"
            f"/05:{'ON' if prism_vid.get('video_turbo_shield_active') else 'READY'}"
            f"/07:{prism_lat.get('spectral_restorations_applied', 0)}]"
        )
        omni_b = bus_out.get("omni_reference_bundle")
        omni_tag = (
            f" | 🖼️ OmniRef={omni_b.get('active_count', 0)}/5"
            + ("+SceneVid" if omni_b.get("has_video_scene_template") else "")
            if isinstance(omni_b, dict) and omni_b.get("active")
            else ""
        )
        suno_tag = ""
        if isinstance(suno_pkg, dict) and suno_pkg.get("active"):
            s_name = suno_pkg.get("source_name") or suno_pkg.get("song_title") or "Suno_Master"
            s_bpm = suno_pkg.get("bpm", 124.0)
            s_mod = suno_pkg.get("audio_modality") or (suno_pkg.get("voice_scene_profile") or {}).get("modality", "AUDIO")
            mv_flag = "+MVPrompt" if str(suno_pkg.get("music_video_prompt") or "").strip() else ""
            suno_tag = f" | 🎵 Suno={s_name} ({s_bpm} BPM, {s_mod}{mv_flag})"
        neg_src_11 = str(bus_out.get("negative_prompts_source_path") or "").strip()
        if not neg_src_11:
            here_11 = Path(__file__).resolve()
            for cand_dir in (
                here_11.parent.parent,
                here_11.parent,
                here_11.parent.parent.parent,
                here_11.parent.parent.parent.parent,
                Path.cwd(),
            ):
                cand_txt = cand_dir / "negative_prompts.txt"
                if cand_txt.is_file():
                    neg_src_11 = str(cand_txt)
                    break
        neg_src_tag = f" | 📄 NegTxt={Path(neg_src_11).name} (LIVE)" if neg_src_11 else " | 📄 NegTxt=MISSING"
        telemetry_summary = (
            f"📊 LIVE BUS [{active_ver_tag}]: Style={style_t} | Mode={rating_t} | Cam={cam_lock} | Seed={img_seed} | "
            f"FPS={vid_fps} | Upscale={up_mod} | 1xDetailer={det_1x}{dir3_tag}{prism_tag}{omni_tag}{suno_tag}{neg_src_tag}"
        )
        telemetry_headers = {
            "SV": "### 📊 LIVE CINEMATRIX BUS-TELEMETRI",
            "EN": "### 📊 LIVE CINEMATRIX BUS TELEMETRY",
            "ZH": "### 📊 CINEMATRIX 实时总线遥测",
            "JA": "### 📊 CINEMATRIX リアルタイムバス情報",
            "ES": "### 📊 TELEMETRÍA DEL BUS CINEMATRIX EN VIVO",
            "DE": "### 📊 LIVE CINEMATRIX BUS-TELEMETRIE",
            "FR": "### 📊 TÉLÉMÉTRIE BUS CINEMATRIX EN DIRECT",
        }
        selected_blocks.append(f"{telemetry_headers.get(lang, telemetry_headers['EN'])}\n`{telemetry_summary}`")

    compiled_text = "\n\n".join([b for b in selected_blocks if b]).strip()
    bus_out["ez_version_tag"] = active_ver_tag
    bus_out["studio_note_locale"] = lang
    bus_out["studio_note_topic"] = preset_str
    bus_out["studio_custom_notes"] = user_note_clean
    bus_out["studio_compiled_guide"] = compiled_text

    all_locales_with_changelog = {
        loc_k: {**loc_v, "changelog": _load_runtime_changelog_markdown(loc_k)[1]}
        for loc_k, loc_v in STUDIO_GUIDE_CHAPTERS.items()
    }
    ui_payload = {
        "version_tag": active_ver_tag,
        "locale": lang,
        "topic_preset": preset_str,
        "custom_notes": user_note_clean,
        "compiled_markdown": compiled_text,
        "telemetry_summary": telemetry_summary,
        "chapters": {**chapters, "changelog": changelog_section_md},
        "all_locales": all_locales_with_changelog,
    }
    return (compiled_text, bus_out, ui_payload)


def register_studio_note_promptserver_routes() -> None:
    try:
        from aiohttp import web
        from server import PromptServer
        ps = getattr(PromptServer, "instance", None)
        if ps is None or getattr(ps, "_ez_studio_note_routes_bound", False):
            return
        ps._ez_studio_note_routes_bound = True

        async def _ez_note_manuals(request):
            try:
                if request.method == "POST":
                    body = await request.json()
                else:
                    body = dict(request.rel_url.query)
            except Exception:
                body = {}
            loc_in = str(body.get("locale") or body.get("note_locale") or "Auto")
            topic_in = str(body.get("topic_preset") or NOTE_TOPIC_PRESETS[0])
            notes_in = str(body.get("custom_notes") or "")
            compiled_md, _b, ui_pay = compile_localized_studio_note_markdown(
                topic_preset=topic_in,
                note_locale=loc_in,
                custom_notes=notes_in,
                cinematrix_bus=None,
            )
            return web.json_response({
                "status": "ok",
                "locale": ui_pay["locale"],
                "topic_preset": topic_in,
                "topic_presets": NOTE_TOPIC_PRESETS,
                "locale_presets": NOTE_LOCALE_CHOICES,
                "locale_choices": NOTE_LOCALE_CHOICES,
                "compiled_markdown": compiled_md,
                "chapters": ui_pay["chapters"],
                "all_locales": ui_pay["all_locales"],
            })

        for prefix in ("/ez_cinematrix/note", "/api/ez_cinematrix/note"):
            ps.routes.get(f"{prefix}/manuals")(_ez_note_manuals)
            ps.routes.post(f"{prefix}/manuals")(_ez_note_manuals)
    except Exception:
        pass


register_studio_note_promptserver_routes()
