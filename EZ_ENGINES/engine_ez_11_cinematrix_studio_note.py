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
    "All Guides & Model Tips (Complete Studio Handbook [01]➔[16] + PRO [17])",
    "1. How-To, 1-Click Auto-Wire & Two-Track Architecture ([01]➔[16] Open-Core + PRO [17])",
    "2. Suno [12], 40 Hz Sound Pack Lip-Sync Re-Voicing, Lyrics-to-MV Storyboard (1-Click ➔ [02]) & Bypass",
    "3. Model, PRISM SVD, INT8-SwiGLU / HyperFlow H3 LoRA Engine & Qwen3-VL Bridge ([02]–[10])",
    "4. Upscale, SeedVR2 Temporal Diffusion, 4x➔2x Supersampling, 1x Skin & RIFE IFNet",
    "5. Scene Coverage [16], PRO Vibe-Movie 6-Track NLE [17], Slot [5] Event-to-Prompt & 3D Pose-Bridge",
    "6. EZ [13] Omni-Reference 5-Slot Studio, Dynamic System VRAM, Switchboard [14] & RefPack [15]",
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
            "### 🗺️ 1. HOW-TO, TVÅSPÅRSARKITEKTUR (`[01]`➔`[16]` OPEN-CORE + PRO `[17]`), 1-KLICKS AUTO-WIRE & KOPPLINGSGUIDE\n"
            "* **🏛️ Tvåspårsarkitektur — 16 Noder i Freemium Open-Core vs 17 Noder i Fristående PRO**:\n"
            "  * **Freemium Open-Core (`v1.7.9`, `$0 MIT`, GitHub & ComfyUI Manager — 16 Noder `EZ [01]`–`EZ [16]`)**: Innehåller hela huvudkedjan `[01]`–`[15]` + fristående **`EZ [16] Cinematrix Scene Coverage & Camera Angles`** (enkel-shots AI-kameravinklar: *Close-Up Insert*, *OTS / Reverse Angle*, *Low/High-Angle Hero*, *Wide Establishing*, *Follow Motion*, *Reaction Close-Up* & *Zero-Pixel Re-Dub*), obegränsad videolängd och **0 byte PRO-kod**.\n"
            "  * **Fristående Commercial PRO (`v3.12.9`, `.EZBIN` V2 — 17 Noder `EZ [01]`–`EZ [17]`)**: Adderar **PRO-exklusiva `EZ [17] Multitrack Timeline & Vibe-Movie Studio — PRO`** (interaktiv 6-spårs NLE `V1–V3 / A1–A3` + *Vibe-to-Movie Auto-Scripting Compiler* som förvandlar 2–4 rader svensk/engelsk idétext till en färdigklippt film med automatiska `0.38s` J/L-klipp, `V2` Auto-Coverage mot `V1` `<Video 1>`, `512x512` småansiktsförädling med CIE Lab-kantmatchning, fast `-24.0 dB` biobädd på `A3` utan pumpande sidechain-lock, mappskannad `lead_audio_lora` + Revibe-förval och ITU-R BS.1770 LUFS/Cut QC) + krypterad `allan_ballan_core.enc`.\n"
            "* **⚡ 1-Klicks Auto-Wire (Huvudkedjans 15 Basnoder `[01]`–`[15]` + Fristående `[16]` / PRO `[17]`)**: Högerklicka på valfri EZ-nod och välj **`⚡ Auto-Skapa & Koppla hela EZ Cinematrix-flödet (1-Klick)`**:\n"
            "  * **Buss-kedja (`cinematrix_bus`)**: `[09] Anatomy Dock ➔ [10] Civitai ➔ [11] Studio Note ➔ [12] Suno Studio ➔ [13] Omni-Reference ➔ [01] Canvas Ingest ➔ [02] Qwen3-VL ➔ [03] Image LoRA ➔ [04] Krea 2 Sampler ➔ [05] Video LoRA ➔ [06] Director ➔ [07] Joint AV Sampler ➔ [08] Cinema Vault` (+ `[14] Switchboard` & `[15] RefPack Builder`, med standardkopplad **`EZ [04].keyframe_image ➔ EZ [15].character_1`** som bevarar separata `LoadImage`-noder). Koppla därefter master-klipp från `[07]`/`[08]` in i **`EZ [16] Scene Coverage`** (för nya kameravinklar som loopar tillbaka in i `[06]`/`[07]`) eller i PRO direkt in i **`EZ [17] Multitrack Vibe-Movie Studio`**.\n"
            "* **🛡️ 100 % Dynamisk, Systemberoende VRAM/RAM- & 3D-Tokensäkring (`EZ [01]`, `[06]`, `[16]`, `[17]`)**:\n"
            "  * **Aldrig hårdkodad till en viss GPU**: Motorn mäter ditt systems faktiska lediga/totala CUDA VRAM (`torch.cuda.mem_get_info`), system-RAM och kärnkompatibilitet i realtid (`8 GB` upp till `80 GB+ Multi-GPU`) och budgeterar automatiskt `Ref2VA` `<Video 1>`-upplösning, frame-stride och 3D-VAE spatial/temporal tiling efter precis den hårdvara du sitter på.\n"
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
            "  * Dina lokala modell- och LoRA-val i **`EZ [03]`** och **`EZ [05]`** vinner **alltid per slot** som standard (`🛡️ LOKALA VAL VINNER`). Kvarlämnade LoRAs i **`EZ [10]`** fyller endast i `None`-platser om du inte själv slår om `remote_hub_mode` till `hub_override`.\n"
            "* **Videospelare i `[08]` vs Live-MiniPyAV i `[07]`**: **`EZ [07]`** visar **endast MiniPyAV Live-Sampler-frames** under generering. **`EZ [08] Cinema Vault`** äger den färdiga **`🎬 SLUTPRODUKT // MASTER VIDEO PLAYER`**.\n"
            "* **🔔 GDPR-Säker Uppdateringsindikator i Nodramen (`⬆ UPPDATERING FINNS vX.Y.Z` i `EZ [01]`–`[17]`)**: När en nyare version släpps visas en klickbar guldbricka direkt i nodramen (100 % anonym versionskoll i Freemium utan ID/IP-lagring; kontraktsminimerad uppdateringskontroll i PRO; kan stängas av helt offline med miljövariabeln **`EZ_DISABLE_UPDATE_CHECK=1`**).\n"
            "* **🎲 `v205` Seed `control after generate` Persistens & Självläkning (`[01]`, `[02]`, `[04]`, `[07]`)**: Dina seed-inställningar i **`control after generate`** (`fixed` / `increment` / `decrement` / `randomize`) sparas nu 100 % troget i workflow-JSON över siduppdateringar och omstarter. Äldre sparade workflows där `seed_mode` (t.ex. `use_local_image_seed`) råkat hamna i `control after generate` självläks automatiskt till `randomize` vid inladdning."
        ),
        "suno": (
            "### 🎵 2. `EZ [12]` SUNO & LOKAL `ACE-STEP 1.5 TURBO` MUSIKSTUDIO, H3 VOICE-PACK LORA `[05]` VS ACE-STEP LORA `[12]`, 40 HZ RE-VOICING & BYPASS\n"
            "* **🎹 NYHET (`v170`–`v173`): Lokal `ACE-Step 1.5 Turbo` Musik-/Sånggenerering i `EZ [12]` & Strikt LoRA-Gräns (`H3 Voice-Pack [05]` vs `ACE-Step [12]`)**:\n"
            "  * **100 % Lokal 48 kHz Musik & Sång (`source_mode = Local ACE-Step 1.5`)**: Generera kompletta låtar och sång lokalt i **`EZ [12]`** (AIO-checkpoint eller Split UNet + Audio-VAE + `Qwen3-0.6B/1.7B/4B`), med **Audio Outpaint / Extend Song**, hårdvaruoptimal auto-nedladdning och **`EZ [10]` `AUDIO` (`AUD_`)** modellrouting.\n"
            "  * **⚠️ VIKTIG LORA-SEPARATION (`EZ [05]` vs `EZ [12]`)**: **MiniMax-H3 Voice-Pack & Singing-Voice LoRAs** (`Audio/`, `vocal_lora`, `singing_voice`, `audio_in`/`a_attn`/`a_block`) hör **ALLTID** hemma i **`EZ [05]`** (`lora_X_audio_strength = 0.85–1.00`, `lora_X_video_strength = 0.00` — `EZ [10]` routar dem direkt till `[05]` utan fel!). **`acestep_lora_name` i `EZ [12]`** är **endast** för renodlade **ACE-Step 1.5 musik-/vokal-LoRAs**.\n"
            "* **🎙️ NYHET (`v166`): 40 Hz Fonem-Låst Sound Pack + Audio-LoRA Röst-/Ljudbyte (`[12]`, `[06]`, `[07]`, `[08]`)**:\n"
            "  * **Behåll läppsynken från Suno/röstfilen — byt rösten med våra Sound Packs**: Ljudklipp från **`EZ [12] Suno Music / Speech Studio`** (sång, rap, lokal `.wav/.mp3` eller röstinspelning) extraherar en **40 Hz fonem- och stavelse-envelope** som styr munrörelserna och läppsynken med kirurgisk precision.\n"
            "  * Samtidigt väljer du valfritt **Sound Pack (`sound_pack_preset` / `sound_pack_audio` ➔ `<Audio 1>`)** + valfri **Audio-LoRA i `EZ [05]`** för att lägga vårt Sound Pack-ljud/klangfärg **över** källrösten! Finns i två lägen: **`joint_revoice_1pass`** (ny video + ny Sound Pack-röst synkad till Suno-läppsynken) och **`redub_freeze_video_0px`** (fryser existerande videopixlar 100 % orörda och byter enbart röst/ljud på exakt samma läpprörelser).\n"
            "  * **Exakt `39 + 51k` AV-Klocka & 3-Tick (`75 ms`) Overlap-Feathering (`[06]`, `[07]`, `[08]`)**: Alla Joint-AV-fönster kvantiseras exakt till MiniMax H3:s inbyggda 40 Hz AV-klockrutor (`39, 90, 141, 192...` rutor) med 3-tick (`75 ms`) cosinus-feathering och linjär `context_noise`-ramp så flerskottsljud aldrig klickar eller driver ur synk.\n"
            "* **👄 `v44` Obruten 1-Pass Joint AV Lip-Sync & Naturlig Munvila (`[02]`, `[06]`, `[07]`, `[12]`, `[13]`)**:\n"
            "  * Sång, rap, dialog (`Spoken_Word`), lokala `.wav/.mp3`-filer och `Slot [5]` referensvideo-ljud faslåses i en obruten 1-pass MiniMax H3 Joint AV-trajektori (`audio_noise_mask = 0.0`, 0 syntetisk `vis_cpu`-box) med automatisk munvila i instrumentala och tysta partier.\n"
            "* **🎬 `v42` + `v45`: 1-Klicks Musikvideo-Storyboard ur Låttexten (`🎬 Skapa MV-Prompt ➔ [02]`) med Referens-Auktoritet**:\n"
            "  * Direkt i Suno-nodens spelare väljer du **`🎬 Story-MV (Scenväxlingar)`** eller **`🎤 Scen-MV (Låst Kamera)`** och klickar på **`🎬 Skapa MV-Prompt ➔ [02]`**.\n"
            "  * Om `lyrics_or_prompt` är tom hämtas låttext, stiltaggar och titel automatiskt från din Suno-länk. Kompilatorn skriver direkt en BPM-låst videoprompt i **`EZ [02]` (`user_input`)**, tar bort råa citattecken och översätter sångtexten till ren visuell scenografi + `<Subject 1>` läppsynk utan TTS eller karaoke-undertexter.\n"
            "* **🔄 Noll-Klicks Buss-Handoff (`lyrics_to_mv_prompt_mode`) & 6:e Utgångspinne (`music_video_prompt`)**:\n"
            "  * **`Auto` *(Standard)*** skickar låttextens musikvideo-storyboard automatiskt via `cinematrix_bus` när `user_input` i `[02]` är tom och respekterar `EZ [01]` `generation_mode` + aktiva referenser i `[01]`/`[13]`. Prompten finns även på 6:e utgången **`music_video_prompt` (`STRING`)**.\n"
            "* **🔇 Strikt 0 % Läckage vid Bypass (`v40` — Dropdown, `Ctrl+B` & `Switchboard [14]`)**:\n"
            "  * Om `source_mode = Bypass / Off`, noden är satt i ComfyUI Bypass/Mute (`Ctrl+B` / `Ctrl+M`) eller `enable_suno_music_12 = False` i **`EZ [14]`**, blockeras cachen till 100 % så att kvarlämnade Suno-länkar aldrig läcker ljud in i vanliga filmklipp.\n"
            "* **🔗 Suno 2026 `.mp4` AAC / `.mp3` 48 kHz Stereo, Samtidigt H3-Tal + BGM (`sfx_speech_and_bgm_underlay`) & Fast `-24.0 dB` Biobädd (`0.75s` Cosinus-Crossfade, Noll Pumpning)**:\n"
            "  * Hämtar 48 kHz Stereo Master (inkl. Suno v5/v5.5 `chirp-fenix` `.mp4` AAC), kör lokal Whisper ASR när läppsynk begärs (hoppas automatiskt över på `Cinematic_Story_Soundtrack` / `Rhythm_And_Dance` så bakgrundsmusik aldrig skriver över H3-dialog) och synkar kortklipp eller hela låtens längd (`upp till 360s / 72 shots`).\n"
            "  * **🔁 Samtidig Promptad H3-Dialog + Stämningsmusik-Loop (t.ex. 15s BGM-klipp på 20–60s video)**: Välj **`audio_soundtrack_mode = sfx_speech_and_bgm_underlay (Dialogue, SFX & Background Music [12])`** i `EZ [02]` (eller `auto_from_prompt_or_suno` med dialog i prompten) och ladda ditt 15s musikklipp i `EZ [12]` med `source_mode = Local Audio File`, `performance_mode = Cinematic_Story_Soundtrack (Mood & Pacing Only)` och `duration_sync_mode = Sync Audio Slice to Timeline [02]`. MiniMax H3 genererar då 100 % ren talad dialog + regn/foley-SFX utan Audio-VAE-musikblödning, medan `EZ [08]` loopar musiken med **`0.75s` cosinus-crossfade** på en fast, naturlig **`-24.0 dB` biobädd (`bgm_underlay_volume_db`, `-42..-6 dB`, noll `80 ms` sidechain-pumpning / \"lock-effekt\")** under dialogen!"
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
            "    * **2) Plug-and-Play Multi-Arkitektur Autopilot för `MOSS-Image` (AuraFlow 5B), Illustrious XL, Pony V6 XL, SDXL 1.0, Flux.1 & Qwen-Image i `EZ [03]`, `EZ [04]` & `EZ [10]` (`EZ-04-MULTIARCH-AUTO`)**:\n"
            "      * **Krea 2 förblir vår #1 Huvudmodell** (med 3-stegs Raw➔Turbo➔Polish), men du kan även välja **`MOSS-Image` (AuraFlow 5B — DMD2 Turbo & Native Edit)**, **Illustrious XL**, **Pony**, **SDXL 1.0** eller **Flux.1 Dev/Schnell** direkt i `unet_name` i **`EZ [03]`** (eller via **`EZ [10]`**, som även stödjer Civitai-länkar, `#ModelID` som `#827184` för `WAI-illustrious-SDXL v17` och filnamns-alias som `waiNSFWIllustrious` / `CyberRealistic Pony`)!\n"
            "      * **100 % Självläkande Header-First i `EZ [03]` & `EZ [04]`**: `EZ [03]` auto-detekterar arkitekturen ur `.safetensors`-headern (inkl. **`MOSS-Image` 5B** med automatisk DMD2 Turbo vs Native Edit), laddar rätt CLIP (`Dual CLIP-L/G` + `CLIP Skip -2` på Pony/Illustrious; `Dual CLIP-L + T5-XXL` på Flux; `Qwen3-VL 4B` på Krea 2) och rätt VAE (`4ch SDXL-VAE` / `16ch ae.safetensors` / `qwen_image_vae`), samt filtrerar bort inkompatibla LoRAs. `EZ [04]` stänger automatiskt av Steg 2 (`stage2_steps = 0`, `handoff_percent = 100 %`), skalar ner `>1.35 MP` till optimala `~1.1 MP` på 4ch-modeller och sätter rätt Single-Stage-parametrar (**MOSS-Image DMD2/Edit** | **Illustrious: `28 steg, CFG 4.5, euler_ancestral/karras`** | **Pony: `28 steg, CFG 5.5, euler_ancestral/karras`** | **SDXL: `28 steg, CFG 5.0, dpmpp_2m_sde/karras`** | **DMD2: `8 steg, CFG 1.2`** | **Flux Dev: `24 steg, CFG 1.0, euler/simple`**, **Schnell: `4 steg`**).\n"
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
            "    * **#4 NYHET (`v166`) — HyperFlow 49/47-Block Auto-Remap, INT8 SwiGLU `fc2`-Säkerhet, Sigma-Gating & Qwen3-VL Brygga i `EZ [05]`**: Prunade HyperFlow-modeller (49→47 block) mappas automatiskt om utan tappade LoRA-lager, INT8-kvantiserade SwiGLU `fc2`-vikter patchas via non-dequantizing forward-hook (0 VRAM-explosion), varje LoRA har individuell sigma-gating + `0.5x` fortsättningsdämpning mot plastig överskärpa, och `Qwen3-VL 4B/8B` kan direkt driva `32B` (`5120`-dim) via ortogonal residualprojektion.\n"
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
            "### 💡 5. `EZ [16]` SCENE COVERAGE (GRATIS & PRO), `EZ [17]` PRO VIBE-TO-MOVIE 6-SPÅRS TIMELINE & SLOT [5] 3D POSE-BRIDGE\n"
            "* **🎥 NYHET (`v166` — Ingår i BÅDE Freemium & PRO): `EZ [16] Cinematrix Scene Coverage & Camera Angles`**:\n"
            "  * Förvandla ett befintligt AI-videoklipp till en hel flerkamerascen med låst karaktärs-, ljus- och klädkontinuitet (`<Video 1>` `Ref2VA` + ankar-keyframe): välj **`Close-Up Insert`** (närbild på händer, ansikte eller rekvisita), **`Reverse Angle / OTS`** (180°-regelsäker over-the-shoulder motvinkel), **`Low-Angle Hero`**, **`High-Angle / Overhead`**, **`Wide Establishing`**, **`Follow Motion`** (följer rörelseenergin från källklippet med ny lins) eller **`Zero-Pixel Re-Dub`** (fryser videon med 0 ändrade pixlar och byter enbart röst/Sound Pack!).\n"
            "  * Inbyggd systemberoende VRAM- & 3D-tokenbudgetering anpassar automatiskt `<Video 1>`-referensens upplösning och frame-stride efter användarens faktiska maskin (`8 GB – 80 GB+`).\n"
            "* **🎬 NYHET (`v166` — 100 % Exklusiv för Fristående PRO, 0 byte i Freemium): `EZ [17] Multitrack Timeline & Vibe-Movie Studio — PRO`**:\n"
            "  * **Vibe-Code en Hel Film på 2–4 Rader (*Auto-Scripting a Movie*)**: Skriv bara en kort svensk eller engelsk idé (t.ex. *\"Cyberpunk regnig gränd, Astrid konfronterar vakten, närbild på hennes ögon, dramatisk synthwave\"*) så bygger vår **`allan_ballan` Timeline Compiler** hela filmen automatiskt över **6 synkroniserade NLE-spår**:\n"
            "    * **`V1` Master Spine** (`39 + 51k` kontinuitetskedja) | **`V2` Coverage / Inserts / OTS** (använder automatiskt överlappande `V1`-klipp undertill som `<Video 1>`-referens!) | **`V3` AI Shot Bridges & `512x512` Wide-Shot Small-Face Refiner** (förädlar automatiskt små ansikten i helbilder med fjädrad CIE Lab kant-färgmatchning).\n"
            "    * **`A1` 40 Hz Sound Pack Dialogue** (med automatiska **`0.38s` J-cuts & L-cuts** där ljudet leder in före bildklippet precis som i Hollywood-klippning) | **`A2` Spatial Foley SFX** | **`A3` Score / Suno BGM** (fast **`-24.0 dB` biobädd** via `bgm_underlay_volume_db` utan pumpande sidechain-ducking).\n"
            "  * **Interaktiv NLE-Tidslinje, Mappskannad `lead_audio_lora` & Revibe-Presets i ComfyUI**: Direkt mapp-skanning av installerade H3 Audio/Voice-LoRAs i `lead_audio_lora`, färdiga dropdown-förval för `revibe_target_clip_id` (`v1_shot_01..06` / `v2_cov_01..06`, synkat med klick i NLE-canvasen) och `revibe_clip_instruction` (7 regi-/kamera-/känsloförval + `custom_revibe_instruction`), `Hide / Mute / Solo / Lock`, *Draft ➔ `124f / 22ov` Master Finish* samt **ITU-R BS.1770 LUFS & Cut-Flash QC**.\n"
            "* **🎯 Så styr du karaktären med Referensvideo i `EZ [13] Slot [5]` (`v47`–`v51`)**:\n"
            "  * **1) Grundkoppling (`EZ [01]` + `EZ [13]`)**: Sätt `generation_mode = I2I / I2V (Use Source Image)` i **`EZ [01]`**, lägg startbild i **`EZ [13] Slot [1]`** och referensvideo i **`slot5_reference_video`**.\n"
            "  * **2) Välj `slot5_focus_mode`**: **`VLM_Action_And_Event_To_Prompt_Only`** (0 % 3D-VAE silhuettblödning), **`Hybrid_VLM_Event_Prompt + Gentle_Latent_Pulse`** (`0.22x` mjuk timingpuls) eller **`Latent_3DVAE_Motion_Capture + RCNN_Centroid_Align`** (`0.55–0.75` med `Adaptive State-Shift VL Lock`).\n"
            "  * **3) Tidsstyrd Start (`slot5_timeline_entry_sec`) + 3D Pose-Brygga & Ytfysik**: Fasa in rörelsen mitt i låten/dialogen (t.ex. `10.0s`) med kontinuerlig 3D-posebrygga (`cross_slot_pose_divergence`), **Smooth Center-of-Mass Framing Follow** och **Universell Ytfysik** (noll hallucinerade möbler) samt automatisk `REF2VA ➔ I2VA` UNet-vakt.\n"
            "* **🧪 Separata Negativa Prompter (`negative_prompts.txt`), Valbar NAG vid `CFG = 1.0` & 4 Nya Regissörstips ( Fade-Out, One-Shot, Sorgsna Monologer & Voice LoRA)**:\n"
            "  * **🌅 Synkroniserad Video Fade-to-Black & Ljud/BGM Fade-Out (`EZ [08]` & `EZ [17]`)**: Skriv en uttoningsfras i sista shotet (`fades out`, `fade to black`, `tonar ut`) så tonar både bilden mjukt ner till svart och masterljudet/loopad BGM ut med exakt samma cosinus-kurva.\n"
            "  * **🎞️ Undvik Ofrivilliga Jump-Cuts i Monologer (`continuous_one_shot` i `EZ [02]`/`[06]`)**: Att växla kamerautsnitt (`Medium shot` ➔ `Tight close-up` ➔ `Medium close-up`) under `auto_from_prompt` skapar `[SCENE CUT]` utan frame-overlap i `I2VA`. Välj **`scene_continuity_mode = continuous_one_shot`** (med mjuk push-in) för obrutna tagningar på en och samma plats.\n"
            "  * **🌧️ Melankoliska/Sorgsna Scener, Voice LoRA (`~7–8 epoker`) & Flerspråkiga Citat**: Undvik ord som `\"smile\"`, `\"half-smile\"` och `\"coughs softly\"` i sorgsna scener (`half-smile + coughs` tolkas som fniss av DiT-modellen; `somber_anti_laugh_guard` i `negative_prompts.txt` blockerar automatiskt skratt vid melankoliska prompter). Kör egna H3 Voice LoRAs med **`lora_X_audio_strength = 1.00` (el. `0.85–1.00`) och `lora_X_video_strength = 0.00`** i `EZ [05]`; repliker med lånords-omljud förblir låsta till det faktiska talspråket. Slå på **`enable_nag = true`** i `EZ [04]`/`[07]` vid `CFG = 1.0` (`upp till 360s / 72 shots`).\n"
            "* **⚡ Multi-Prompt Speed Architecture, 0-Hopps Direkt I2V, Slot-1 Karaktärslås & Dubbel-RefPack (`v200`–`v206` i `EZ [02]`, `[03]`, `[04]`, `[06]`, `[08]`, `[13]`, `[14]` & `[15]`)**:\n"
            "  * **🎬 Så kör du ett helt Filmmanus (`Scene N:` + `[Shot 1]..[Shot 4]` ➔ Färdigklippt MP4)**: Klistra in ett helt manus med `Scene 1:`..`Scene N:` och nästlade `[Shot K]`-block via **`📋 Paste Script`** (eller hämta direkt från `[02]` med **`📥 From [02]`**). Sequencern växlar automatiskt till **`🎬 Long-Film Video`**, grupperar shots per scenkort (t.ex. `4 scener × 4 shots ➔ 4 kort × 20s = 80s` MP4), numrerar om `[Shot 1]..[Shot M]`, beräknar `M × 5s` duration och deduplikerar upprepad porträtt-boilerplate på Scen 2+ (**`✨ DEDUP`**) så den nya platsen alltid leder bildkompositionen.\n"
            "  * **🔗 3 Tydliga Överlämningsmetoder + Live Sista-Ruta-Tumnagel på Scen 2+ (`v206`)**: Varje scenkort från Scen 2 visar en färgkodad metodbricka samt en live `42×26px` tumnagel av föregående scens sista bild (`scene_XX_last_frame.png`):\n"
            "    * **`🔗 Direkt I2V (0-Hopp · Krea-2 Bypass)` (`seamless_i2v_direct`)**: Matar Scen N Shot 4:s exakta sista bild in i `[01] source_image` (`I2I / I2V`) och sätter tillfälligt **`[03–04]` Krea-2 i äkta ComfyUI Bypass Mode (`mode = 4`)** via `EZ [14]` (återställs rent i `finally`), så MiniMax-H3 fortsätter exakt på sista pixelrutan med noll hopp! Välj globalt via `Alltid Direkt I2V` eller per scenkort (`[cut: direct_i2v]`).\n"
            "    * **`🎨 Krea-2 I2I + RefPack` (`seamless_frame_and_refpack`)**: Skickar sista bilden till `[01] source_image` med Krea-2 aktivt för kontrollerad omritning/ljusbyte förankrat i din karaktär.\n"
            "    * **`✂️ Hard Cut + Slot-1 Karaktärslås` (`hard_cut_refpack_only`)**: Sätts automatiskt vid platsbyte under `Auto (Direkt I2V samma plats · Hard Cut ny plats)`. Frikopplar `slot1_master_image` så Krea-2 skapar den nya miljön fritt i `T2I`, **samtidigt som din Slot-1-huvudkaraktär automatiskt injiceras i `EZ [13] slot2_person_image` (ReActor Face-ID + Adetailer)** så Krea-2 aldrig skapar en ny främling på Scen 2+ (även när ett H3-RefPack är laddat!).\n"
            "  * **🧬 1-Klicks `Build Pack A (Slot 1)` + Dubbel-RefPack (`Pack A` + `Pack B`) + 6 Roll-Brytare per Scen (`v206`)**: Lägg din startkaraktär i `EZ [13] slot1_master_image` och klicka **`🧬 Build Pack A (Slot 1)`** i Sequencern — då kodas Slot 1 direkt med H3 Video VAE till `ComfyUI/models/refpacks/<projekt>_hero_char.safetensors` och låses som **Global Hero Pack A** över hela kedjan! På valfri scen kan du dessutom välja en sekundär **`Pack B`** (`h3_refpack_b_file` / `[refpack_b: ...]`) för miljö, nya kläder eller prylar samt klicka de 6 roll-knapparna (`Char`, `Outfit`, `Loc`, `Item`, `Style`, `Voice` ➔ `h3_refpack_use_*`). Parsern slår automatiskt **`Outfit = AV`** på avklädda/klädbytesscener (så Pack A aldrig tvingar tillbaka kläder!) och **`Loc = AV`** vid platsbyte utan Pack B.\n"
            "  * **✅ Optimal Checklista för Fler-Scens Film (`🎬 Long-Film Video`) & Inbyggda Skydd (`v204`–`v206`)**:\n"
            "    * **`EZ [14]` Switchboard**: Sätt **`enable_minimax_video_05_08 = true`** (Video PÅ) + `enable_omni_reference_13 = true` för `🎬 Long-Film Video` (Video AV för `🖼️ Image Batch`). Per-scen RefPack-byte på `[13]` fungerar alltid även om `enable_refpack_builder_15 = false`.\n"
            "    * **`EZ [02]` Kamera & Dialog-Vakt**: Undvik `locked-off tripod` i flershot-scener (låses automatiskt upp); dialogkort uppgraderas automatiskt till tal och tysta kort växlar till `sfx_only_no_music` mot hallucinerade röster.\n"
            "  * **Hot Local VLM Cache, VLM Speed Mode & 3-Fas VRAM-Låst Batching (`EZ [02]`–`[06]`)**: Lokal `Qwen3-VL` laddas **1 gång** för hela batchen; `EZ [04]` kör 3 rena VRAM-låsta faser och `EZ [03]` väljer automatiskt **`t5xxl_fp8_e4m3fn_scaled` (~4.9 GB)** på `≤ 18 GB` GPU."
        ),
        "omniref": (
            "### 🖼️ 6. `EZ [13]` OMNI-REFERENCE 5-SLOT STUDIO, DYNAMISK SYSTEM-VRAM, `EZ [14]` SWITCHBOARD & `EZ [15]` REFPACK BUILDER\n"
            "* **🎯 `v45` Strikt `EZ [01]` `generation_mode`-Auktoritet & Referensskydd vid Suno MV (`[01]`, `[12]` & `[13]`)**:\n"
            "  * **`T2I (Empty Canvas)` i `EZ [01]`** är 100 % suveränt oavsett exekveringsordning och spärrar alla uppströms referensbilder ur `[02]`/`[04]`/`[06]`.\n"
            "  * **`I2I / I2V (Use Source Image)` i `EZ [01]`** + tom `EZ [13]` raderar aldrig `[01]`:s `source_image`, och **`EZ [12]` Suno MV-kompilatorn (`Auto`)** detekterar aktiv referensbild/video i både `[01]` och `[13]` så karaktärens exakta identitet bevaras genom hela musikvideon.\n"
            "* **🧼 `v41` + `v49` 100 % Oförvanskade Referens-Slots (`Slot [1]`–`[5]`) + Blind Event-to-Prompt & Timed Entry**:\n"
            "  * **Noll syntetisk pixelmanipulation**: Dina referensbilder (`Slot [1]`–`[4]`) och videor (`Slot [5]`) levereras **100 % skarpa och autentiska** rakt in i `Qwen3-VL [02]`, `Krea 2 [04]` och `MiniMax H3 Ref2VA [07]`.\n"
            "  * **`Slot [5]` Kontrollreglage**: Styr tidsfördröjd infasning med **`slot5_timeline_entry_sec`** (`0.0–300.0s`), välj `VLM_Action_And_Event_To_Prompt_Only`, `Hybrid_VLM_Event_Prompt` eller `Latent_3DVAE_Motion_Capture`, och överbrygga valfri 3D-pose med `cross_slot_pose_divergence`.\n"
            "* **📦 `EZ [15]` Cinematrix RefPack Builder (inkl. valfri `cinematrix_bus` Slot-1-Fallback), Selektiva Slot-Brytare + Dubbel-RefPack i `EZ [13]` (`v179`/`v206`), Zero-Collage Syntes (`v174`) & `5D [6562, 96]` Paritet (`v173`)**:\n"
            "  * Kodar upp till 3 karaktärer (`character_1..3`), `outfit`, `location`, `item`, `style` samt valfritt röstljud (`voice_audio` + `audio_vae`) till FP16-latenter i ett `.safetensors` RefPack (`ComfyUI/models/refpacks/`) med automatisk `.png` kontaktkarta i **`EZ [13]`** (`h3_refpack_file` Pack A + `h3_refpack_b_file` Pack B) — inklusive **5D udda-dimensions-padding & `[6562, 96]` `PackedLayout`-paritet (`v173`)**, **Zero-Collage `denoise = 1.0` diffusionssyntes** (`0 px` 2D-urklipp), standardkopplad **`EZ [04].keyframe_image ➔ EZ [15].character_1`** samt ny valfri **`cinematrix_bus`-ingång på `[15]`** som automatiskt hämtar Slot 1 (`slot1_master_image`) när `character_1` inte är kopplad (eller bygg Pack A på 1 klick via Sequencern `🧬 Build Pack A (Slot 1)`).\n"
            "  * **🎚️ `v179` + `v202` + `v206` Selektiva RefPack Slot-Brytare & 100 % Nollläckage vid Bypass (`EZ [13]` + `EZ [14]`)**: Styr varje inbakad roll individuellt med 6 kryssrutor (`h3_refpack_use_character`, `h3_refpack_use_outfit`, `h3_refpack_use_location`, `h3_refpack_use_item`, `h3_refpack_use_style`, `h3_refpack_use_voice`) + `h3_refpack_disabled_slots` — nu även direkt styrbara per scenkort i Multi-Prompt Sequencern (med automatisk `Outfit = AV` på avklädda/klädbytesscener). Slår du av **`enable_refpack_builder_15 = false`** i **`EZ [14]`** (eller sätter `h3_refpack_file = None` i `EZ [13]`) tätas `[13]`/`[14]`/`[04]`/`[06]` med **0 % kvarhängande RefPack-läckage** (`OUTPUT_NODE = True` på `[14]`)!\n"
            "* **🎛️ `EZ [14]` Cinematrix Pipeline Switchboard & 100 % Systemberoende VRAM/RAM-Säkring (`8 GB`–`80 GB+`)**:\n"
            "  * Styr hela kedjan i 0 MB VRAM via 1-klickslägen (`IMAGE ONLY`, `FULL STUDIO`, `VIDEO ONLY`) och 6 individuella modulbrytare (inkl. strikt Suno-avstängning `enable_suno_music_12` och RefPack-avstängning `enable_refpack_builder_15`) samt GPU/CPU-värmevakt.\n"
            "  * **Dynamisk Systemberoende VRAM-Budget vs. Köp-tier (`$0` / `$49` / `$99`)**: VRAM-säkringen och 3D-tokenbudgeten är **aldrig hårdkodad till en fast nivå**, utan mäter live användarens faktiska GPU VRAM och system-RAM vid körning i **både Freemium (`16 noder`) och PRO (`17 noder`)**. Köp-tier styr det fristående `.EZBIN` V2 PRO-paketet (`PRO Bas $49` = alla 17 noder inkl. `EZ [17] Multitrack Timeline & Vibe-Movie Studio`, `allan_ballan_core.enc`, evig `v3.x` + 12 mån uppdateringar; `PRO Gold VIP $99` = livstids alla framtida huvudversioner `v3/v4/v5+` + kommersiella byrå-/studiorättigheter)."
        ),
        "basics": (
            "### 🎓 7. BASICS — NYBÖRJARGUIDE TILL COMFYUI, MODELLTYPER, LORA/DORA, PRISM FOUNDRY & RESURSFILER\n"
            "* **🖥️ 1) ComfyUI Basics & Färgkodade Sladdar**:\n"
            "  * **Lila (`MODEL`)** = Basmodell (UNet/DiT), **Gul (`CLIP`)** = Texttolkare, **Orange (`CONDITIONING`)** = Positiv/negativ promptvektor, **Rosa (`LATENT`)** = Komprimerad bild i VRAM, **Röd (`VAE`)** = Avkodare till pixlar, **Blå (`IMAGE`)** = RGB-bild, **Grön (`MINIMAX_GUIDE` / `cinematrix_bus`)** = EZ Cinematrix master-kabel mellan `[01]`–`[15]`.\n"
            "* **🏛️ 2) Modelltyper (Checkpoints vs UNet/DiT)**:\n"
            "  * **Krea 2 (Flux/Qwen-DiT)**, **Flux.1 Dev/Schnell**, **SDXL 1.0**, **Pony Diffusion V6 XL (`clip_type = pony`)**, **Illustrious XL / NoobAI (`clip_type = illustrious`)** och **MiniMax H3 (`FL2VA` vs `Ref2VA`)**.\n"
            "* **🧩 3) LoRA, DoRA & PRISM Orthogonal SVD (`[03]`, `[05]` & `Model Foundry`)**:\n"
            "  * **LoRA (`Low-Rank Adaptation`) & DoRA (`Weight-Decomposed LoRA`)**: Skyddas av **PRISM Orthogonal SVD** och **Turbo-Shield**.\n"
            "  * **🏛️ EZ Model Foundry & LoRA Lab (7 Stationer i DevOps Studio — inkl. HyperFlow Station 6, Teacher–Student Migrator Station 7, SafeTensors Metadata-Extraktion & MOSS-Image BF16/`situ` GPU-Tränare `v201`–`v202`)**: **7 stationer** för Qwen-Edit Dataset (Station 1), GPU LoRA/DoRA (inkl. native **`MOSS-Image` BF16-bevarande träning** med ComfyUI eager `situ`-aktivering och `shift = 5.0` Step-0 Sanity Guard) & **Voice LoRA Studio** (Station 2), **Multi-Rank PRISM Orthogonal SVD Merge** med `BF16`/`I64` `.alpha`, Zero-`lora_up` Kaiming Guard, H3 orphan-audio strip, Anti-3D (`-1..+1`) & `ARCH_MISMATCH` (Station 3), Blackwell FP8/INT8, `.ezlora` & **Gold Epoch** $H_{\\text{eff}}$ (Station 4–5), **HyperFlow Two-Time $(t, r)$ Lab & Header-First SafeTensors Inspector** (Station 6) samt **Cross-Architecture Teacher–Student LoRA Migrator** med **automatisk SafeTensors metadata-/prompt-extraktion** + säker Flux.1 `CheckpointLoaderSimple`-routing, **Sovereign Blackbox/Genesis** & **4-Stegs Civitai `.MD` Model Card Generator** (Station 7).\n"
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
            "### 🗺️ 1. HOW-TO, TWO-TRACK ARCHITECTURE (`[01]`➔`[16]` OPEN-CORE + PRO `[17]`), 1-CLICK AUTO-WIRE & WIRING GUIDE\n"
            "* **🏛️ Two-Track Architecture — 16 Nodes in Freemium Open-Core vs 17 Nodes in Standalone PRO**:\n"
            "  * **Freemium Open-Core (`v1.7.9`, `$0 MIT`, GitHub & ComfyUI Manager — 16 Nodes `EZ [01]`–`EZ [16]`)**: Ships the full core pipeline `[01]`–`[15]` + standalone **`EZ [16] Cinematrix Scene Coverage & Camera Angles`** (single-shot AI coverage presets: *Close-Up Insert*, *Reverse Angle / OTS*, *Low/High-Angle Hero*, *Wide Establishing*, *Follow Motion*, *Reaction Close-Up*, and *Zero-Pixel Re-Dub*), unlimited multi-window video duration, and **0 bytes of PRO code**.\n"
            "  * **Standalone Commercial PRO (`v3.12.9`, `.EZBIN` V2 — 17 Nodes `EZ [01]`–`EZ [17]`)**: Adds **PRO-Exclusive `EZ [17] Multitrack Timeline & Vibe-Movie Studio — PRO`** (interactive 6-track NLE `V1–V3 / A1–A3` + *Vibe-to-Movie Auto-Scripting Compiler* turning 2–4 lines of English/Swedish vibe text into an edited movie with automatic `0.38s` J/L-cuts, `V2` coverage referencing overlapping `V1` `<Video 1>` below, `512x512` Wide-Shot Small-Face Refiner with CIE Lab border-ring color match, static `-24.0 dB` cinema bed on `A3` with zero pumping, folder-scanned `lead_audio_lora` + Revibe presets, and ITU-R BS.1770 LUFS/Cut QC) + encrypted `allan_ballan_core.enc`.\n"
            "* **⚡ 1-Click Auto-Wire (15 Core Pipeline Nodes `[01]`–`[15]` + Standalone `[16]` / PRO `[17]`)**: Right-click any EZ node and select **`⚡ Auto-Build & Wire Full EZ Cinematrix Pipeline (1-Click)`**:\n"
            "  * **Bus Chain (`cinematrix_bus`)**: `[09] Anatomy Dock ➔ [10] Civitai ➔ [11] Studio Note ➔ [12] Suno Studio ➔ [13] Omni-Reference ➔ [01] Canvas Ingest ➔ [02] Qwen3-VL ➔ [03] Image LoRA ➔ [04] Krea 2 Sampler ➔ [05] Video LoRA ➔ [06] Director ➔ [07] Joint AV Sampler ➔ [08] Cinema Vault` (+ `[14] Switchboard` & `[15] RefPack Builder`, wiring **`EZ [04].keyframe_image ➔ EZ [15].character_1`** by default while preserving standalone `LoadImage` nodes). Route rendered shots from `[07]`/`[08]` into **`EZ [16] Scene Coverage`** (looping back into `[06]`/`[07]` for new angles) or in PRO straight into **`EZ [17] Multitrack Vibe-Movie Studio`**.\n"
            "* **🛡️ 100% Dynamic, System-Dependent VRAM/RAM & 3D Token Protection (`EZ [01]`, `[06]`, `[16]`, `[17]`)**:\n"
            "  * **Never hardcoded to a fixed GPU limit**: Probes your machine's live free/total CUDA VRAM (`torch.cuda.mem_get_info`), system RAM, and kernel usability at runtime (`8 GB` up to `80 GB+ Multi-GPU`) to automatically budget `Ref2VA` `<Video 1>` resolution, frame stride, and 3D-VAE spatial/temporal tiling.\n"
            "* **🔍 100% Open Prompt Inspection & External Root `negative_prompts.txt` (`EZ [02]`, `[03]`, `[04]`, `[06]`)**:\n"
            "  * `krea2_image_prompt`, `h3_video_timeline_prompt`, `image_negative_prompt` (Image), and `video_negative_prompt` (Video) on **`EZ [02]`** are 100% open `STRING` outputs with dual Image/Video tabs inside `[02]`'s **NEGATIVE PROMPT & TIMELINE OVERRIDE HUD**.\n"
            "  * **Zero Hardcoding (`ez_cinematrix_core/negative_prompts.txt`)**: All automatic negative prompts are hot-reloaded **LIVE** from root **`negative_prompts.txt`** (7 editable sections) with zero ComfyUI restart required, plus optional **NAG (`enable_nag`)** in `EZ [04]` & `EZ [07]` for `CFG = 1.0` Turbo models.\n"
            "* **📐 Important: `base_width`/`base_height` vs `final_width`/`final_height` (`[01]` ➔ `[04]` & `[06]`)**:\n"
            "  * **`base_width` & `base_height` (from `[01]`)**: Wire **only** to **`EZ [03]`** and **`EZ [04]`** (Stage 1 base sampling). Never wire `base_width`/`base_height` into `EZ [06]`!\n"
            "  * **`final_width` & `final_height` (from `[01]`)**: Wire to `final_width`/`final_height` on **`EZ [04]`** AND to **`video_width`/`video_height` on `EZ [06] Video Director`**.\n"
            "* **How to wire `EZ [13] Omni-Reference` & Master Duration Sync**:\n"
            "  * Connect `cinematrix_bus` from `[12]` ➔ `[13]` ➔ `[01]`, plus `[13]` image outputs into `[01]` reference pins. `master_duration` in **`EZ [02]`** governs **`EZ [06]`** and syncs with **`EZ [12]`**.\n"
            "* **🛡️ Local-First LoRA Shield (`remote_hub_mode = local_priority`) & Master Video Player in `[08]`**:\n"
            "  * Local selections in **`EZ [03]`** and **`EZ [05]`** always win per slot (`🛡️ LOCAL CHOICES WIN`). **`EZ [07]`** shows live MiniPyAV sampler frames, while **`EZ [08] Cinema Vault`** hosts the final **`🎬 MASTER VIDEO PLAYER`**.\n"
            "* **🔔 GDPR-Safe Node-Frame Update Notifier (`⬆ UPDATE AVAILABLE vX.Y.Z` in `EZ [01]`–`[17]`)**: Displays a clickable amber badge in the node frame whenever a newer SemVer release is published (100% anonymous zero-ID check in Freemium; contract-minimized entitlement check in PRO; full zero-network opt-out via **`EZ_DISABLE_UPDATE_CHECK=1`**).\n"
            "* **🎲 `v205` Seed `control after generate` Persistence & Auto-Heal (`[01]`, `[02]`, `[04]`, `[07]`)**: Your **`control after generate`** selections (`fixed` / `increment` / `decrement` / `randomize`) now persist 100% reliably in saved workflow JSON across browser refreshes and restarts. Legacy shifted workflows where `seed_mode` (e.g. `use_local_image_seed`) leaked into `control after generate` auto-heal cleanly to `randomize` on load."
        ),
        "suno": (
            "### 🎵 2. `EZ [12]` SUNO & LOCAL `ACE-STEP 1.5 TURBO` STUDIO, H3 VOICE-PACK LORA `[05]` VS ACE-STEP LORA `[12]`, 40 HZ RE-VOICING & BYPASS\n"
            "* **🎹 NEW (`v170`–`v173`): Local `ACE-Step 1.5 Turbo` Music/Vocal Generation in `EZ [12]` & Strict LoRA Modality Boundary (`H3 Voice-Pack [05]` vs `ACE-Step [12]`)**:\n"
            "  * **100% Local 48 kHz Music & Vocals (`source_mode = Local ACE-Step 1.5`)**: Synthesize full songs & vocals offline inside **`EZ [12]`** (AIO checkpoints or Split UNet + Audio-VAE + `Qwen3-0.6B/1.7B/4B`), with **Audio Outpaint / Extend Song**, hardware-matched auto-download, and **`EZ [10]` `AUDIO` (`AUD_`)** routing.\n"
            "  * **⚠️ CRITICAL LORA BOUNDARY (`EZ [05]` vs `EZ [12]`)**: **MiniMax-H3 Voice-Pack & Singing-Voice LoRAs** (`Audio/`, `vocal_lora`, `singing_voice`, `audio_in`/`a_attn`/`a_block`) belong **STRICTLY** in **`EZ [05]`** (`lora_X_audio_strength = 0.85–1.00`, `lora_X_video_strength = 0.00` — `EZ [10]` routes them directly to `[05]` with zero rejection!). **`acestep_lora_name` in `EZ [12]`** is **exclusively** for native **ACE-Step 1.5 music/vocal LoRAs**.\n"
            "* **🎙️ NEW (`v166`): 40 Hz Phoneme-Locked Sound Pack + Audio-LoRA Voice/Sound Replacement (`[12]`, `[06]`, `[07]`, `[08]`)**:\n"
            "  * **Drive Lip-Sync from Suno/Speech — Replace Timbre with Sound Packs**: Audio clips from **`EZ [12] Suno Music / Speech Studio`** (vocals, rap, spoken dialogue, or local `.wav/.mp3`) extract a **40 Hz phoneme and syllable envelope** that locks exact mouth articulation and lip-sync timing.\n"
            "  * Simultaneously select any **Sound Pack (`sound_pack_preset` / `sound_pack_audio` ➔ `<Audio 1>`)** + optional **Audio LoRA in `EZ [05]`** to layer our Sound Pack timbre **over** the source audio! Supports **`joint_revoice_1pass`** (joint video + new Sound Pack voice locked to Suno lip-sync) and **`redub_freeze_video_0px`** (freezes existing video pixels 100% untouched while replacing only the voice/sound track).\n"
            "  * **Exact `39 + 51k` AV Clock & 3-Tick (`75 ms`) Overlap Feathering (`[06]`, `[07]`, `[08]`)**: Multi-window Joint-AV clips snap strictly to MiniMax H3's native 40 Hz AV clock (`39, 90, 141, 192...` frames) with 3-tick (`75 ms`) cosine overlap feathering and linear `context_noise` continuation ramps for click-free seams.\n"
            "* **👄 `v44` Uninterrupted 1-Pass Joint AV Lip-Sync & Silent Mouth Rest (`[02]`, `[06]`, `[07]`, `[12]`, `[13]`)**:\n"
            "  * Singing, rap, dialogue (`Spoken_Word`), local `.wav/.mp3` tracks, and `Slot [5]` reference video audio execute on an unbroken 1-pass MiniMax H3 Joint AV trajectory (`audio_noise_mask = 0.0`, zero synthetic `vis_cpu` box) with natural closed-mouth rest during silent intervals.\n"
            "* **🎬 `v42` + `v45`: 1-Click Lyrics-to-Music-Video Storyboard (`🎬 Build MV Prompt ➔ [02]`) with Reference Authority**:\n"
            "  * Inside the `EZ [12]` player HUD, choose **`🎬 Story-MV (Scene Cuts)`** or **`🎤 Scene-MV (Locked Camera)`** and click **`🎬 Build MV Prompt ➔ [02]`**. Automatically fetches lyrics/tags/title, compiles a BPM-locked visual storyboard into **`EZ [02]` (`user_input`)**, and strips quotation marks so lyrics never trigger TTS narration or karaoke subtitles.\n"
            "* **🔄 Zero-Click Bus Handoff (`lyrics_to_mv_prompt_mode`) & 6th Output Pin (`music_video_prompt`)**:\n"
            "  * **`Auto` *(Default)*** automatically stages the compiled lyrics storyboard when `user_input` in `EZ [02]` is empty while honoring `EZ [01]` `generation_mode` (`T2I` vs `I2I/I2V`) and active `[01]`/`[13]` references. Also exposed on the 6th output pin **`music_video_prompt` (`STRING`)**.\n"
            "* **🔇 Strict 0% Bypass Isolation (`v40` — Dropdown, `Ctrl+B` & `Switchboard [14]`)**:\n"
            "  * Setting `source_mode = Bypass / Off`, bypassing/muting `[12]` (`Ctrl+B` / `Ctrl+M`), or toggling `enable_suno_music_12 = False` in **`EZ [14]`** clears and blocks session caches so leftover Suno URLs never leak audio into standard video scenes.\n"
            "* **🔗 Suno 2026 `.mp4` AAC / `.mp3` 48 kHz Stereo, Simultaneous H3 Speech + BGM (`sfx_speech_and_bgm_underlay`) & Static `-24.0 dB` Cinema Bed (`0.75s` Cosine Crossfade, Zero Pumping)**:\n"
            "  * Fetches 48 kHz Stereo Master audio (supporting Suno v5/v5.5 `chirp-fenix` `.mp4` AAC streams), runs local Whisper ASR when vocal lip-sync is requested (automatically skipped on `Cinematic_Story_Soundtrack` / `Rhythm_And_Dance` so BGM never hijacks H3 spoken dialogue), and syncs short slices or full-length songs (`up to 360s / 72 shots`).\n"
            "  * **🔁 Simultaneous Prompted H3 Dialogue + Mood Music Loop (e.g., 15s BGM Clip on 20–60s Video)**: Select **`audio_soundtrack_mode = sfx_speech_and_bgm_underlay (Dialogue, SFX & Background Music [12])`** in `EZ [02]` (or `auto_from_prompt_or_suno` whenever your prompt includes spoken dialogue) and load any short music clip in `EZ [12]` with `source_mode = Local Audio File`, `performance_mode = Cinematic_Story_Soundtrack (Mood & Pacing Only)`, and `duration_sync_mode = Sync Audio Slice to Timeline [02]`. MiniMax H3 generates 100% pure spoken dialogue & rain/foley SFX while `EZ [08]` loops the soundtrack via a **`0.75s` cosine crossfade** at a constant, natural **`-24.0 dB` cinema bed (`bgm_underlay_volume_db`, `-42..-6 dB`, zero `80 ms` sidechain pumping / \"lid effect\")** underneath speech!"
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
            "  * **2) Plug-and-Play Multi-Architecture Autopilot for `MOSS-Image` (AuraFlow 5B), Illustrious XL, Pony V6 XL, SDXL 1.0, Flux.1 & Qwen-Image (`EZ-04-MULTIARCH-AUTO`)**:\n"
            "    * While **Krea 2 remains our #1 Flagship** (3-stage Raw➔Turbo➔Polish), selecting any **`MOSS-Image` (AuraFlow 5B — DMD2 Turbo & Native Edit)**, **Illustrious XL**, **Pony**, **SDXL 1.0**, or **Flux.1 Dev/Schnell** model in **`EZ [03]`** (or via **`EZ [10]`**, supporting Civitai URLs, `#ModelID` like `#827184` for `WAI-illustrious-SDXL v17`, and filename aliases) automatically pairs the right CLIP (`CLIP Skip -2` Dual CLIP-L/G for Pony/Illustrious; Dual CLIP-L + T5-XXL for Flux) + VAE (`4ch SDXL` / `16ch ae.safetensors`), auto-configures **MOSS-Image DMD2 Turbo & Native Edit** header-first, strips cross-arch LoRAs, clamps `>1.35 MP` 4ch latents to `~1.1 MP`, and switches `EZ [04]` to Single-Stage (`stage2_steps = 0`, `handoff_percent = 100%`: **MOSS-Image DMD2/Edit**, **Illustrious `CFG 4.5`**, **Pony `CFG 5.5`**, **SDXL `CFG 5.0`**, **DMD2 `CFG 1.2`**, **Flux `CFG 1.0`**).\n"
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
            "    * **#4 NEW (`v166`) — HyperFlow 49/47-Block Auto-Remap, INT8 SwiGLU `fc2` Safety, Sigma Gating & Qwen3-VL Bridge in `EZ [05]`**: Pruned HyperFlow UNets (49→47 blocks) auto-remap cleanly with zero dropped LoRA layers, INT8 SwiGLU `fc2` projections apply via non-dequantizing forward hooks (zero VRAM blowup), each LoRA supports per-slot sigma gating + `0.5x` continuation realism damping, and `Qwen3-VL 4B/8B` bridges directly to `32B` (`5120`-dim) via orthogonal residual projection.\n"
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
            "### 💡 5. `EZ [16]` SCENE COVERAGE (FREE & PRO), `EZ [17]` PRO VIBE-TO-MOVIE 6-TRACK TIMELINE & SLOT [5] 3D POSE-BRIDGE\n"
            "* **🎥 NEW (`v166` — Included in BOTH Freemium & PRO): `EZ [16] Cinematrix Scene Coverage & Camera Angles`**:\n"
            "  * Turn any rendered AI shot into complete multi-angle scene coverage with locked identity, wardrobe, and lighting (`<Video 1>` `Ref2VA` + anchor keyframe): choose **`Close-Up Insert`** (hands, eyes, props), **`Reverse Angle / OTS`** (180°-rule-safe over-the-shoulder reverse), **`Low-Angle Hero`**, **`High-Angle / Overhead`**, **`Wide Establishing`**, **`Follow Motion`** (re-shoots source motion energy from a new lens), or **`Zero-Pixel Re-Dub`** (freezes video pixels 100% intact while swapping voice/Sound Pack!).\n"
            "  * Live system-dependent VRAM & 3D token budgeting automatically adapts `<Video 1>` resolution and frame stride to your actual GPU/RAM (`8 GB – 80 GB+`).\n"
            "* **🎬 NEW (`v166` — 100% Exclusive to Standalone PRO, 0 bytes in Freemium): `EZ [17] Multitrack Timeline & Vibe-Movie Studio — PRO`**:\n"
            "  * **Vibe-Code an Entire Movie in 2–4 Lines (*Auto-Scripting a Movie*)**: Type 2–4 lines of English or Swedish story vibe and our **`allan_ballan` Timeline Compiler** auto-scripts a complete **6-track NLE Edit Decision List (`V1–V3 / A1–A3`)**:\n"
            "    * **`V1` Master Spine** (`39 + 51k` continuity chain) | **`V2` Coverage / Inserts / OTS** (automatically references the overlapping `V1` clip below as `<Video 1>`!) | **`V3` AI Shot Bridges & `512x512` Wide-Shot Small-Face Refiner** (cropped face pass composited with feathered CIE Lab border-ring color matching).\n"
            "    * **`A1` 40 Hz Sound Pack Dialogue** (with automatic **`0.38s` J-cuts & L-cuts** where dialogue leads picture cuts) | **`A2` Spatial Foley SFX** | **`A3` Score / Suno BGM** (static **`-24.0 dB` cinema bed** via `bgm_underlay_volume_db` with zero sidechain pumping).\n"
            "  * **Interactive NLE, Folder-Scanned `lead_audio_lora` & Revibe Presets Inside ComfyUI**: Live `models/loras` folder scan in `lead_audio_lora`, preset dropdowns for `revibe_target_clip_id` (`v1_shot_01..06` / `v2_cov_01..06`, synced with NLE canvas clicks) and `revibe_clip_instruction` (7 director/camera/emotion presets + `custom_revibe_instruction`), per-track `Hide / Mute / Solo / Lock`, *Draft ➔ `124f / 22ov` Master Finish*, and **ITU-R BS.1770 LUFS & Cut-Flash QC**.\n"
            "* **🎯 Driving Characters with Reference Video in `EZ [13] Slot [5]` (`v47`–`v51`)**:\n"
            "  * Set `generation_mode = I2I / I2V (Use Source Image)` in **`EZ [01]`**, load start frame in **`EZ [13] Slot [1]`** and clip in **`slot5_reference_video`**. Pick **`VLM_Action_And_Event_To_Prompt_Only`** (0% latent bleed), **`Hybrid_VLM_Event_Prompt + Gentle_Latent_Pulse`** (`0.22x`), or **`Latent_3DVAE_Motion_Capture + RCNN_Centroid_Align`** (`0.55–0.75` with `Adaptive State-Shift VL Lock`).\n"
            "  * Schedule mid-clip entry via **`slot5_timeline_entry_sec`** (e.g. `10.0s`) with continuous 3D kinematic pose bridging (`cross_slot_pose_divergence`), **Smooth Center-of-Mass Framing Follow**, **Universal Spatial Affordance Physics** (zero hallucinated furniture), and automatic `REF2VA ➔ I2VA` UNet fallback.\n"
            "* **🧪 External `negative_prompts.txt`, Optional NAG at `CFG = 1.0` & 4 Director Production Tips (Synced Fade-Out, One-Shot Monologues, Somber Guard & Voice LoRA)**:\n"
            "  * **🌅 Synchronized Video Fade-to-Black & Master Audio Fade-Out (`EZ [08]` & `EZ [17]`)**: Add an outro cue in the final shot (`fades out`, `fade to black`) to apply the exact same smooth cosine fade curve to both the video frames (fade-to-black) and the master mixed dialogue/looped BGM.\n"
            "  * **🎞️ Avoiding Unwanted Jump-Cuts in Monologues (`continuous_one_shot` in `EZ [02]`/`[06]`)**: Switching shot scales (`Medium shot` ➔ `Tight close-up` ➔ `Medium close-up`) under `auto_from_prompt` triggers `[SCENE CUT]`, disabling overlap frames in `FL2VA` (`I2VA`). Use **`scene_continuity_mode = continuous_one_shot`** (with a gradual camera push-in) for unbroken single-location monologues.\n"
            "  * **🌧️ Somber/Melancholic Expression Hygiene, Voice LoRAs (`~7–8 epochs`) & Multi-Language Quotes**: Avoid positive prompt words like `\"smile\"`, `\"half-smile\"`, or `\"coughs softly\"` in tragic scenes (`half-smile + coughs` reads as giggling in DiT models; `somber_anti_laugh_guard` in `negative_prompts.txt` automatically suppresses laughing/grinning on melancholic prompts). Run custom H3 Voice LoRAs at **`lora_X_audio_strength = 1.00` (`0.85–1.00`) and `lora_X_video_strength = 0.00`** in `EZ [05]`; dialogue quotes containing umlaut loanwords stay locked to the actual spoken sentence language. Enable **`enable_nag = true`** in `EZ [04]`/`[07]` at `CFG = 1.0` (`up to 360s / 72 shots`).\n"
            "* **⚡ Multi-Prompt Speed Architecture, 0-Hop Direct I2V, Slot-1 Hero Lock & Dual RefPacks (`v200`–`v206` in `EZ [02]`, `[03]`, `[04]`, `[06]`, `[08]`, `[13]`, `[14]` & `[15]`)**:\n"
            "  * **🎬 Running a Multi-Scene Movie Script (`Scene N:` + `[Shot 1]..[Shot 4]` ➔ Stitched MP4)**: Paste a full script with `Scene 1:`..`Scene N:` headers and nested `[Shot K]` blocks via **`📋 Paste Script`** (or pull directly from `[02]` with **`📥 From [02]`**). The Sequencer automatically switches to **`🎬 Long-Film Video`**, groups shots into one card per scene (e.g. `4 scenes × 4 shots ➔ 4 cards × 20s = 80s` stitched MP4), renumbers `[Shot 1]..[Shot M]`, sets `M × 5s` duration, and deduplicates repeated portrait boilerplate on Scene 2+ (**`✨ DEDUP`**) so new locations always lead visual framing.\n"
            "  * **🔗 3 Explicit Scene Handoff Methods + Live Last-Frame Thumbnail on Scene 2+ (`v206`)**: Every Scene 2+ card renders a color-coded method badge and live `42×26px` thumbnail of the previous scene's final frame (`scene_XX_last_frame.png`):\n"
            "    * **`🔗 Direct I2V (0-Hop · Krea-2 Bypass)` (`seamless_i2v_direct`)**: Feeds Scene N Shot 4's exact last frame into `[01] source_image` (`I2I / I2V`) and temporarily bypasses **`[03–04]` Krea-2 in ComfyUI Native Bypass Mode (`mode = 4`)** via `EZ [14]` (cleanly restored in `finally`), so MiniMax-H3 starts Scene N+1 from the exact pixel frame 0 with zero jump! Pick globally via `Always Direct I2V` or per card (`[cut: direct_i2v]`).\n"
            "    * **`🎨 Krea-2 I2I + RefPack` (`seamless_frame_and_refpack`)**: Passes the last frame to `[01] source_image` while keeping Krea-2 active for controlled pose/lighting redraws anchored to your hero.\n"
            "    * **`✂️ Hard Cut + Slot-1 Character Lock` (`hard_cut_refpack_only`)**: Auto-assigned on location changes under `Auto (Direct I2V same loc · Hard Cut new loc)`. Releases `slot1_master_image` so Krea-2 frames the new environment freely in `T2I`, **while automatically injecting your Slot-1 Hero Character into `EZ [13] slot2_person_image` (ReActor Face-ID + Adetailer)** so Krea-2 never invents a stranger on Scene 2+ (even when a video RefPack is loaded!).\n"
            "  * **🧬 1-Click `Build Pack A (Slot 1)` + Dual RefPacks (`Pack A` + `Pack B`) + 6 Role Toggles per Scene (`v206`)**: Place your hero portrait in `EZ [13] slot1_master_image` and click **`🧬 Build Pack A (Slot 1)`** in the Sequencer — encodes Slot 1 directly with H3 Video VAE into `ComfyUI/models/refpacks/<project>_hero_char.safetensors` and locks it as **Global Hero Pack A** across the chain! Assign an optional secondary **`Pack B`** (`h3_refpack_b_file` / `[refpack_b: ...]`) per scene for environments, new outfits, or props, and toggle all 6 roles (`Char`, `Outfit`, `Loc`, `Item`, `Style`, `Voice` ➔ `h3_refpack_use_*`). The parser auto-switches **`Outfit = OFF`** on unclothed/wardrobe-change scenes and **`Loc = OFF`** on location shifts without Pack B.\n"
            "  * **✅ Essential Settings Checklist for Multi-Scene Movies (`🎬 Long-Film Video`) & Built-In Guards (`v204`–`v206`)**:\n"
            "    * **`EZ [14]` Switchboard**: Enable **`enable_minimax_video_05_08 = true`** (Video ON) + `enable_omni_reference_13 = true` for `🎬 Long-Film Video` (Video OFF for `🖼️ Image Batch`). Per-scene RefPack switching on `[13]` always works even when `enable_refpack_builder_15 = false`.\n"
            "    * **`EZ [02]` Camera & Dialogue Hygiene**: Avoid `locked-off tripod` on multi-shot scenes (auto-unlocked); dialogue cards auto-upgrade to speech mode while silent cards auto-switch to `sfx_only_no_music`.\n"
            "  * **Hot Local VLM Cache, VLM Speed Mode & 3-Phase VRAM-Pinned Batching (`EZ [02]`–`[06]`)**: Local `Qwen3-VL` loads **once** per batch; `EZ [04]` executes 3 VRAM-pinned phases and `EZ [03]` auto-prefers **`t5xxl_fp8_e4m3fn_scaled` (~4.9 GB)** on `<= 18 GB` GPUs."
        ),
        "omniref": (
            "### 🖼️ 6. `EZ [13]` OMNI-REFERENCE 5-SLOT STUDIO, DYNAMIC SYSTEM VRAM, `EZ [14]` SWITCHBOARD & `EZ [15]` REFPACK BUILDER\n"
            "* **🎯 `v45` Authoritative `EZ [01]` `generation_mode` & Suno MV Reference Preservation (`[01]`, `[12]` & `[13]`)**:\n"
            "  * **`T2I (Empty Canvas)` in `EZ [01]`** is strictly authoritative regardless of execution order, blocking upstream reference images from leaking into `[02]`/`[04]`/`[06]`.\n"
            "  * **`I2I / I2V (Use Source Image)` in `EZ [01]`** is never overwritten by an empty `[13]`, and **`EZ [12]` Suno MV Compiler (`Auto`)** detects active references across both `[01]` and `[13]` to lock character identity throughout music videos.\n"
            "* **🧼 `v41` + `v49` 100% Unaltered Reference Pass-Through (`Slot [1]`–`[5]`) + Blind Event-to-Prompt & Timed Entry**:\n"
            "  * **Zero synthetic pixel manipulation**: Every image (`Slot [1]`–`[4]`) and reference video (`Slot [5]`) passes **100% razor-sharp and authentic** to `Qwen3-VL [02]`, `Krea 2 [04]`, and `MiniMax H3 Ref2VA [07]`.\n"
            "  * **`Slot [5]` Motion & Event Controls**: Schedule mid-clip action entry via **`slot5_timeline_entry_sec`** (`0.0–300.0s`), choose `VLM_Action_And_Event_To_Prompt_Only`, `Hybrid_VLM_Event_Prompt`, or `Latent_3DVAE_Motion_Capture`, and bridge 3D posture shifts via `cross_slot_pose_divergence`.\n"
            "* **📦 `EZ [15]` Cinematrix RefPack Builder (incl. Optional `cinematrix_bus` Slot-1 Fallback), Selective Slot-Toggles & Dual RefPack in `EZ [13]` (`v179`/`v206`), Zero-Collage Multi-Ref Synthesis (`v174`) & `5D [6562, 96]` Parity (`v173`)**:\n"
            "  * Encodes multi-slot visual references (`character_1..3`, `outfit`, `location`, `item`, `style`) and optional `voice_audio` (`audio_vae`) once into a `.safetensors` RefPack (`ComfyUI/models/refpacks/`) with an automatic `.png` contact-sheet preview in **`EZ [13]`** (`h3_refpack_file` Pack A + `h3_refpack_b_file` Pack B) — enforcing **5D odd-dimension padding & `[6562, 96]` `PackedLayout` parity (`v173`)**, **Zero-Collage unified `denoise = 1.0` diffusion synthesis** (`0 px` 2D cutout paste), default **`EZ [04].keyframe_image ➔ EZ [15].character_1`** wiring, and an optional **`cinematrix_bus` input on `[15]`** that auto-pulls Slot 1 (`slot1_master_image`) when `character_1` is unwired (or click `🧬 Build Pack A (Slot 1)` directly in the Sequencer).\n"
            "  * **🎚️ `v179` + `v202` + `v206` Selective RefPack Slot-Toggles & Zero-Leak Bypass Isolation (`EZ [13]` + `EZ [14]`)**: Mix and match saved `.safetensors` RefPack roles via 6 checkboxes (`h3_refpack_use_character`, `h3_refpack_use_outfit`, `h3_refpack_use_location`, `h3_refpack_use_item`, `h3_refpack_use_style`, `h3_refpack_use_voice`) plus `h3_refpack_disabled_slots` — now also toggleable per scene card in the Multi-Prompt Sequencer (with auto `Outfit = OFF` on unclothed/wardrobe-change scenes). Turning OFF **`enable_refpack_builder_15 = false`** in **`EZ [14]`** (or setting `h3_refpack_file = None` in `EZ [13]`) completely seals `[13]`/`[14]`/`[04]`/`[06]` with **0% residual RefPack leak** (`OUTPUT_NODE = True` on `[14]`).\n"
            "* **🎛️ `EZ [14]` Cinematrix Pipeline Switchboard & 100% Dynamic System-Dependent VRAM/RAM Shield (`8 GB`–`80 GB+`)**:\n"
            "  * 1-click `IMAGE ONLY`, `FULL STUDIO`, and `VIDEO ONLY` modes + 6 per-module switches (including strict `enable_suno_music_12` and `enable_refpack_builder_15` bypass) with 0 MB wasted VRAM.\n"
            "  * **Dynamic System-Probed VRAM Budget vs. Purchase Tier (`$0` / `$49` / `$99`)**: VRAM protection and 3D token budgets are **never hardcoded to a fixed GPU level** — the engine probes your live available CUDA VRAM and system RAM at runtime across **both Freemium (`16 nodes`) and PRO (`17 nodes`)**. Purchase tier governs the standalone `.EZBIN` V2 PRO suite (`PRO Bas $49` = all 17 nodes incl. `EZ [17] Multitrack Timeline & Vibe-Movie Studio`, `allan_ballan_core.enc`, perpetual `v3.x` + 12m updates; `PRO Gold VIP $99` = lifetime all future majors `v3/v4/v5+` + Commercial Agency & Studio Rights)."
        ),
        "basics": (
            "### 🎓 7. BASICS — BEGINNER'S GUIDE TO COMFYUI, MODEL TYPES, LORA/DORA, PRISM FOUNDRY & RESOURCE FILES\n"
            "* **🖥️ 1) ComfyUI Basics & Color-Coded Wires**:\n"
            "  * **Purple (`MODEL`)** = UNet/DiT brain, **Yellow (`CLIP`)** = Text Encoder, **Orange (`CONDITIONING`)** = Encoded prompt vectors, **Pink (`LATENT`)** = Compressed latent tensor, **Red (`VAE`)** = Latent-to-Pixel decoder, **Blue (`IMAGE`)** = RGB tensor, **Green (`MINIMAX_GUIDE` / `cinematrix_bus`)** = EZ Cinematrix master bus across `[01]`–`[15]`.\n"
            "* **🏛️ 2) Model Types**: **Krea 2 (Flux/Qwen-DiT)**, **Flux.1 Dev/Schnell**, **SDXL 1.0**, **Pony V6 XL (`clip_type = pony`)**, **Illustrious XL (`clip_type = illustrious`)**, and **MiniMax H3 (`FL2VA` vs `Ref2VA`)**.\n"
            "* **🧩 3) LoRA, DoRA & PRISM Orthogonal SVD (`[03]`, `[05]` & `Model Foundry`)**:\n"
            "  * **LoRA & DoRA**: Load in standard slots in `[03]` and `[05]`, protected by **PRISM Orthogonal SVD** & **Turbo-Shield**.\n"
            "  * **🏛️ EZ Model Foundry & LoRA Lab (7-Station Suite in DevOps Studio — incl. HyperFlow Station 6, Teacher–Student Migrator Station 7, SafeTensors Metadata Extraction & MOSS-Image BF16/`situ` GPU Trainer `v201`–`v202`)**: **7-station** laboratory covering Dataset Curation (Station 1), GPU LoRA/DoRA (including native **`MOSS-Image` BF16-preserving training** with ComfyUI eager `situ` activation & `shift = 5.0` Step-0 Sanity Guard) & **Voice LoRA Studio** (Station 2), **Multi-Rank PRISM Orthogonal SVD Merging** with native `BF16`/`I64` `.alpha` I/O, Zero-`lora_up` Kaiming Guard, H3 orphan audio-key stripping, signed Anti-3D subtraction & `ARCH_MISMATCH` Guard (Station 3), Blackwell FP8/INT8, `.ezlora` Vault & **Gold Epoch** $H_{\\text{eff}}$ (Stations 4–5), **HyperFlow Two-Time $(t, r)$ Lab & Header-First SafeTensors Inspector** (Station 6), and **Cross-Architecture Teacher–Student LoRA Migrator** with **automatic SafeTensors training-metadata & prompt extraction** + safe Flux.1 `CheckpointLoaderSimple` routing, **Sovereign Blackbox/Genesis** & **4-Step Civitai `.MD` Model Card Generator** (Station 7).\n"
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
            "### 🗺️ 1. 配線ガイド・2トラック構成 (`[01]`➔`[16]` OPEN-CORE + PRO `[17]`)・ワンクリック自動配線 & 動的VRAM保護\n"
            "* **🏛️ 2トラック構成**: **Freemium Open-Core (`v1.7.9`, 16ノード `[01]`–`[16]`, PROコード0バイト)** は単発カメラアングル展開 **`EZ [16] Scene Coverage & Camera Angles`** を搭載。**スタンドアロンPRO (`v3.12.9`, `.EZBIN` V2, 全17ノード `[01]`–`[17]`)** はPRO専用 **`EZ [17] Multitrack Timeline & Vibe-Movie Studio`** (2〜4行のテキストから6トラック `V1–V3/A1–A3` 映画を自動脚本・編集) を追加します。\n"
            "* **ワンクリック自動配線 (`[04].keyframe_image ➔ [15].character_1` 標準接続) & 100%動的VRAM/RAM保護 (`8 GB–80 GB+`)**: 右クリック ➔ **`⚡ EZ Cinematrix 全基幹ノードをワンクリック自動構築・配線`** (`[01]`–`[16]` + PRO `[17]`、`[15]` 単独RefPackリグ時は独立 `LoadImage` を維持)。VRAM保護は実空きVRAM/RAMをライブ計測して `<Video 1>` を自動調整し、自動ネガティブはルート **`negative_prompts.txt`** から読込、`[01]` の `final_width`/`final_height` を `[04]` と `[06]` に配線します。新バージョン公開時はノード枠にクリック可能な **`⬆ 更新あり vX.Y.Z`** バッジを表示します (GDPR準拠・IP/端末ID保存ゼロ、`EZ_DISABLE_UPDATE_CHECK=1` で通信完全停止可能)。"
        ),
        "suno": (
            "### 🎵 2. `EZ [12]` SUNO & ローカル ACE-Step 1.5 音楽生成・H3対ACE-Step LoRA境界・40 Hz 口パク声質変換 & 完全バイパス\n"
            "* **🎹 ローカル `ACE-Step 1.5 Turbo` 音楽・ボーカル生成 (`v170`–`v172`) & 🛡️ LoRA厳格分離 (`H3 Voice-Pack [05]` vs `ACE-Step [12]`)**: `[12]` 内 `ACE-Step 1.5 Local Generator` (AIO/Split + `Qwen3-0.6B/1.7B/4B` + Audio Outpaint + `[10]` `AUDIO` `AUD_` 自動取得) で48 kHz楽曲を完全オフライン生成。**重要**: MiniMax-H3 Voice-Pack / 歌声LoRA (`Audio/`、`vocal_lora`、`audio_in`/`a_attn`) は **必ず `EZ [05]`** (`Audio = 0.85–1.00 / Video = 0.00`、`[10]` も `[05]` へ自動配線) に入れ、`[12]` の `acestep_lora_name` には純正 ACE-Step 1.5 LoRA のみを指定してください。\n"
            "* **🎙️ `v166` 40 Hz 音素ロック Sound Pack + Audio-LoRA 声質変換 (`[12]`, `[06]`, `[07]`, `[08]`)**: `[12]` のSuno/ACE-Step曲や会話音声から **40 Hz 口パク・音節タイミング** を抽出しつつ、**Sound Pack (`<Audio 1>`) + Audio-LoRA** の声質を重ねて差し替えます (`joint_revoice_1pass` / `redub_freeze_video_0px`、`39 + 51k` AVクロック & `75 ms` 3-tickフェザー)。\n"
            "* **🎬 ワンクリック歌詞➔MV (`🎬 MVプロンプト作成 ➔ [02]`)・H3台詞+BGM同時モード (`sfx_speech_and_bgm_underlay`) & 短尺BGMシームレスループ (`0.75s` コサインクロスフェード + `-24.0 dB` 固定シネマベッド)**: `[02]` で `sfx_speech_and_bgm_underlay` を選び、`[12]` で `Local Audio File` + `Cinematic_Story_Soundtrack` + `Sync Audio Slice to Timeline [02]` を設定すると、短いBGMも `0.75s` クロスフェードで動画尺まで自然ループし、H3の会話音声・雨音SFXの下に固定 `-24.0 dB` (`bgm_underlay_volume_db`、ポンピングゼロ) で重なります。`Bypass / Off` 時はキャッシュを100%遮断します。"
        ),
        "models": (
            "### 🧬 3. PRISM 直交SVD・`MOSS-Image 5B`・INT8-SwiGLU / HyperFlow H3 LoRA・Qwen3-VLブリッジ & MINIMAX H3 (`[02]`–`[10]`)\n"
            "* **🧹 Krea 2 散文サニタイザー・`MOSS-Image 5B` 自動検出 & PRISM 直交SVD (`[02]`–`[05]`, `[10]`)**: サブLoRAやTurbo LoRAを `Slot 1` と直交投影し、**`MOSS-Image` (AuraFlow 5B / DMD2 Turbo & Native Edit)** をヘッダー優先で自動構成。**`EZ [05]`** は HyperFlow 49→47ブロック自動リマップ、非逆量子化 INT8 SwiGLU `fc2` フック、LoRA別シグマゲート、`0.5x` 継続減衰、および `Qwen3-VL 4B/8B ➔ 32B (5120次元)` 直交残差ブリッジを搭載。\n"
            "* **🖼️ 推奨 Krea 2 & MOSS-Image 5B 画像モデル (`EZ-03-TURBO-GUARD` 搭載)**: Raw = `krea-2-raw-int8-convrot.safetensors`, `museByStableYogi_v35Int8Extended.safetensors`, `snofsSexNudesAndOther_krea2RawV14_int8.safetensors`, `MOSS-Image 5B` | 内蔵Turbo = `museByStableYogi_v25NVFP4Turbo.safetensors`, `DasiwaKrea2TurboRaw_cutedisasterV2Turbo_full_int8.safetensors`。\n"
            "* **📦 推奨 MiniMax H3 モデル (`https://huggingface.co/DeepBeepMeep/MiniMax-H3/tree/main`)**: UNet = `10Eros_Max_SingularityV2_PRISM2_PikaFlex_0.85_int8HQ.safetensors` / `FastH3-Omni-NVFP4-QAD-pruned_rank8_nvfp4.safetensors` | Ref2VA = `Minimax-h3_Singularity_ref2va_v2_pruned_int8_convrot.safetensors` | CLIP = `qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors` | Video VAE = `MiniMax-H3-video_vae_fp16.safetensors` | Audio VAE = `MiniMax-H3-audio_vae_fp32.safetensors` | LoRA = `minimax_h3_dmad_8step_full_critic_lora_bf16.safetensors`, `minimax_h3_lms_v1.0_r64.safetensors`。"
        ),
        "upscale": (
            "### 🚀 4. `v45` `SEEDVR2` 時間軸拡散超解像・`Safetensors > GGUF` 原則・純粋 `4x➔2x` & `RIFE IFNet` (`[08]` & `[10]`)\n"
            "* **🧬 `v45` 純正 `SeedVR2` 時間軸拡散アップスケーラー (`models/SEEDVR2/`)**: `seedvr2_ema_3b_fp8_e4m3fn.safetensors` / `7B` + 必須 `ema_vae_fp16.safetensors` をカット境界ごとの `4n+1` バッチで **`RIFE` 2x補間の前 (24 FPS)** に実行。`EZ [10]`/`[08]` は常に `.safetensors` を `.gguf` より優先します。\n"
            "* **💎 100% 純粋Spandrel超解像 (`4x-ClearRealityV1.pth` `4x➔2x`)** + `enable_frequency_polish = false` 既定 + カット境界回避 `RIFE IFNet` (`rife49.pth`)。"
        ),
        "tips": (
            "### 💡 5. `EZ [16]` シーンカバレッジ (無料&PRO)・PRO専用 `EZ [17]` VIBE-MOVIE 6トラック編集 & `Slot [5]` 3Dポーズブリッジ\n"
            "* **🎥 `EZ [16]` Scene Coverage & Camera Angles (Open-Core & PRO)**: 1つのAIカットから `Close-Up Insert`、`Reverse Angle / OTS` (180度ルール保護)、`Low/High-Angle Hero`、`Wide Establishing`、`Follow Motion`、`Zero-Pixel Re-Dub` を一貫した照明・衣装で生成。\n"
            "* **🎬 PRO専用 `EZ [17]` Multitrack Timeline & Vibe-Movie Studio (Freemium内PROコード0バイト)**: 2〜4行のバイブ記述から `allan_ballan` コンパイラが **6トラックNLE (`V1` 主軸 / `V2` 下層 `V1` 参照カバレッジ / `V3` ブリッジ & `512x512` CIE Lab 小顔精細化 / `A1` `0.38s` J/Lカット台詞 / `A2` Foley / `A3` `-24.0 dB` 固定シネマベッドBGM)** を自動構築 (フォルダ自動検出 `lead_audio_lora`、プリセット選択式 `revibe_target_clip_id` & `revibe_clip_instruction`、`124f/22ov` Master Finish、ITU-R BS.1770 LUFS QC)。\n"
            "* **🎯 `EZ [13] Slot [5]` 活用術・階層映画スクリプト・シーケンサー & 0ホップ直接I2V / Dual RefPack (`v200`–`v206`)**: `Scene N:` + `[Shot K]` を **`📋 Paste Script`** / **`📥 From [02]`** で展開すると自動 **`🎬 Long-Film Video`** (`M×5s`・`✨ DEDUP`) になり、Scene 2以降に最終フレームのサムネイルと方式バッジを表示します。**`🔗 直接 I2V (0ホップ · Krea-2バイパス)`** (`seamless_i2v_direct`) は前シーン最終フレームを `[01] source_image` へ渡しつつ `[14]` 経由で `[03–04]` Krea-2 を ComfyUI Bypass Mode 4 で一時回避してピクセル飛びゼロで接続。**`✂️ Hard Cut + Slot-1 キャラロック`** は `slot1_master_image` を `slot2_person_image` (Face-ID) へ自動注入して別人化を防ぎます。さらに **`🧬 Build Pack A (Slot 1)`** ワンクリック構築・シーン別 **`Pack A` + `Pack B`** (`h3_refpack_b_file`)・6役割トグル (`Char/Outfit/Loc/Item/Style/Voice`、脱衣/着替え時は自動で `Outfit = OFF`)、および `control after generate` 永続化 (`v205`) を搭載。"
        ),
        "omniref": (
            "### 🖼️ 6. `EZ [13]` OMNI-REFERENCE 5スロット・ゼロコラージュRefPack合成・`[04]➔[15]` 接続 & 5D `[6562, 96]` 整合\n"
            "* **🎯 `v173`–`v202` ゼロコラージュ `denoise = 1.0` Multi-Ref RefPack合成・`EZ [13]` 個別スロット切替 (`v179`)・ゼロリークBypass (`v202`) & `[04]➔[15]` 標準接続**: `T2I` は参照画像を完全遮断。複数スロット/RefPackの衣装 (`Slot [3]`/`outfit`)・背景 (`Slot [4]`/`location`、第三者自動除去) 変更は **2D切り抜き貼り付け `0 px`・局所 `noise_mask` 分割ゼロ** の統合 `denoise = 1.0` 拡散合成を実行し、5D奇数RefPack潜在 (`65➔66`) も `PackedLayout` `[6562, 96]` (`[06]`/`[07]`) に完全整合します。さらに **`EZ [13]` 個別RefPackトグル (`h3_refpack_use_character/outfit/location/item/style/voice` + `h3_refpack_disabled_slots`)** で自在に着せ替えでき、**`EZ [14]` の `enable_refpack_builder_15 = false`** (または `h3_refpack_file = None`) で `[13]`/`[14]`/`[04]`/`[06]` の RefPack 残留リークを 0% に完全遮断します。\n"
            "* **🎛️ 動的システム依存VRAM保護 (`8 GB–80 GB+`) vs ライセンス (`$0` / `$49` / `$99`)**: 全エディションでPC固有の空きVRAM/RAMを自動計測 (ハードコード上限なし)。スタンドアロンPRO (`$49` PRO Bas / `$99` PRO Gold VIP) は全17ノード (`.EZBIN` V2 + `EZ [17]` Multitrack Vibe-Movie Studio) を提供します。"
        ),
        "basics": (
            "### 🎓 7. BASICS — 初心者ガイド (ComfyUI基礎・モデル種別・LoRA/DoRA & 7ステーション EZ MODEL FOUNDRY)\n"
            "* **ComfyUI基礎・2Dセルアニメ自動最適化 (`EZ-03-ANIME-TURBO-BYPASS` + Illustrious XL `EZ-04-ILLUSTRIOUS-AUTO`)・2系統ダークファンタジー (`dark-fantasy-real` / `dark-fantasy-cgi` + `EZ-03-ANTI3D-GUARD`) & 7ステーション EZ Model Foundry (Station 1–5 PRISM/LoRA/Voice LoRA Studio + MOSS-Image BF16/`situ` GPU学習, Station 6 HyperFlow Two-Time $(t,r)$ Lab, Station 7 異アーキテクチャ Teacher–Student LoRA Migrator & SafeTensors メタデータ抽出, 4ステップ Civitai `.MD` モデルカード生成 & GitHub `.ZIP` リリース)**。"
        ),
        "prism_recipes": (
            "### 🧬 8. 9種のPRISM直交SVD統合レシピ (`ez_h3_01`–`09`)・`EZ [05]` 推奨コンボ & 音声/モーション規則\n"
            "* **🛡️ 基本キャリブレーション規則 (`EZ [03]`, `EZ [05]`, `EZ [10]`)**: `remote_hub_mode = local_priority` (`🛡️ LOCAL CHOICES WIN`) により `[03]`/`[05]` のローカル選択が常に最優先されます。非Turbo生UNetでは `ez_h3_06` Turbo `ON` (`0.95–1.00`)、内蔵PRISM/Turbo UNet (`SingularityV2_PRISM2`) ではLoRA重みを **約25–30%低減** (`0.50–0.65`) し `enable_video_turbo_lora = OFF` に設定します。視覚専用マージ (`ez_h3_01`–`04`, `07`–`09`) は `Audio = 0.00` を維持し (`ez_h3_05` と `ez_h3_06` のみ `Audio = 0.75–1.00`)。\n"
            "* **⚗️ 全9種 PRISM 直交SVDレシピ (`BF16`)**: `01 cinema_physics_core` (SFW映画/MV) | `02 kinetic_combat_motion` (アクション/ダンス) | `03 mystic_skin_realism` (実写肌質感/NSFW主軸) | `04 intimate_anatomy_jiggle` (Slot 2 軟体物理) | `05 sexgod_vocal_drive` (`Audio: 0.85` 音声連動) | `06 dmad_pika_turbo_8step` (8step高速Turbo) | `07 sakuga_anime_physics` (SFW 2D作画) | `08 anime_nsfw_sakuga` (2D NSFW作画) | `09 glamour_uncensored_skin` (R指定グラマー・ダークファンタジー)。"
        ),
    },
    "ES": {
        "howto": (
            "### 🗺️ 1. GUÍA HOW-TO, ARQUITECTURA DE 2 VÍAS (`[01]`➔`[16]` OPEN-CORE + PRO `[17]`), AUTO-CONEXIÓN 1-CLIC Y VRAM DINÁMICA\n"
            "* **🏛️ Arquitectura de Dos Ediciones**: **Freemium Open-Core (`v1.7.9`, `$0 MIT`, 16 Nodos `[01]`–`[16]`, 0 bytes de código PRO)** incluye **`EZ [16] Scene Coverage & Camera Angles`** (nuevos ángulos e insertos desde un clip). **PRO Independiente (`v3.12.9`, `.EZBIN` V2, 17 Nodos `[01]`–`[17]`)** añade el exclusivo **`EZ [17] Multitrack Timeline & Vibe-Movie Studio`** (compilador Vibe-to-Movie de 2–4 líneas a 6 pistas NLE `V1–V3 / A1–A3`).\n"
            "* **Auto-Conexión 1-Clic (`[04].keyframe_image ➔ [15].character_1` por defecto) y VRAM/RAM 100% Dinámica (`8 GB–80 GB+`)**: Clic derecho ➔ **`⚡ Auto-Crear y Conectar Flujo EZ Cinematrix (1-Clic)`** (conserva nodos `LoadImage` dedicados en modo *Standalone RefPack Rig*). El límite de VRAM mide la VRAM CUDA libre y RAM en tiempo real; los negativos se leen desde **`negative_prompts.txt`** y `final_width`/`final_height` de `[01]` van a `[04]` y `[06]`. Cuando hay una nueva versión, el marco del nodo muestra **`⬆ ACTUALIZACIÓN DISP. vX.Y.Z`** (100% compatible con GDPR, cero IP/huella de hardware; desactivable con `EZ_DISABLE_UPDATE_CHECK=1`)."
        ),
        "suno": (
            "### 🎵 2. `EZ [12]` SUNO Y ACE-Step 1.5 LOCAL, FRONTERA H3 vs ACE-Step LORA, RE-VOICING 40 HZ Y BYPASS\n"
            "* **🎹 Generador Local `ACE-Step 1.5 Turbo` (`v170`–`v172`) y 🛡️ Frontera Estricta (`H3 Voice-Pack [05]` vs `ACE-Step [12]`)**: Genera canciones y voces 48 kHz 100% offline dentro de `[12]` (`ACE-Step 1.5 Local Generator`, AIO/Split + `Qwen3-0.6B/1.7B/4B`, Audio Outpaint y descarga `AUDIO` `AUD_` desde `[10]`). **Regla crítica**: Los Voice-Pack / Singing-Voice LoRAs de MiniMax H3 (`Audio/`, `vocal_lora`, `audio_in`/`a_attn`) van **exclusivamente en `EZ [05]`** (`Audio = 0.85–1.00 / Video = 0.00`; `[10]` los envía directo a `[05]`), mientras `acestep_lora_name` en `[12]` es solo para LoRAs nativos de ACE-Step 1.5.\n"
            "* **🎙️ `v166` Reemplazo de Voz/Sonido a 40 Hz con Sound Packs + Audio-LoRA (`[12]`, `[06]`, `[07]`, `[08]`)**: Extrae la envolvente fonética de **40 Hz** del clip de `[12] Suno / ACE-Step / Voz` para mantener el **lip-sync exacto**, mientras superpone el timbre de nuestros **Sound Packs (`<Audio 1>`) + Audio LoRAs** (`joint_revoice_1pass` o `redub_freeze_video_0px`, reloj AV `39 + 51k` y fundido de `75 ms`).\n"
            "* **🎬 Botón 1-Clic `🎬 Crear Prompt MV ➔ [02]`, Modo Simultáneo Voz H3 + BGM (`sfx_speech_and_bgm_underlay`) y Bucle BGM (`0.75s` Crossfade Coseno + Cama Fija `-24.0 dB`)**: Selecciona `sfx_speech_and_bgm_underlay` en `[02]` y en `[12]` carga cualquier clip corto con `Local Audio File` + `Cinematic_Story_Soundtrack` + `Sync Audio Slice to Timeline [02]` para repetirlo suavemente (`0.75s` crossfade) debajo de la voz hablada H3 y lluvia/SFX a `-24.0 dB` constantes (`bgm_underlay_volume_db`, cero bombeo sidechain). `Bypass / Off` aísla `[12]` al 100%."
        ),
        "models": (
            "### 🧬 3. PRISM ORTOGONAL SVD, `MOSS-Image 5B`, MOTOR LORA H3 INT8-SwiGLU / HYPERFLOW Y MINIMAX H3 (`[02]`–`[10]`)\n"
            "* **🧹 Sanitizador Krea 2, Auto-Detección `MOSS-Image 5B` y PRISM SVD (`[02]`–`[05]`, `[10]`)**: Proyecta LoRAs secundarios lejos de `Slot 1` y auto-configura **`MOSS-Image` (AuraFlow 5B / DMD2 Turbo y Native Edit)** por cabecera. **`EZ [05]`** añade remapeo HyperFlow 49→47 bloques, hooks `fc2` INT8 SwiGLU sin des-cuantizar, compuerta sigma, amortiguación `0.5x` y puente ortogonal `Qwen3-VL 4B/8B ➔ 32B (5120-dim)`.\n"
            "* **🖼️ Modelos Krea 2 y MOSS-Image 5B Recomendados (`EZ-03-TURBO-GUARD`)**: Raw = `krea-2-raw-int8-convrot.safetensors`, `museByStableYogi_v35Int8Extended.safetensors`, `snofsSexNudesAndOther_krea2RawV14_int8.safetensors`, `MOSS-Image 5B` | Turbo integrado = `museByStableYogi_v25NVFP4Turbo.safetensors`, `DasiwaKrea2TurboRaw_cutedisasterV2Turbo_full_int8.safetensors`.\n"
            "* **📦 Modelos MiniMax H3 (`https://huggingface.co/DeepBeepMeep/MiniMax-H3/tree/main`)**: UNet = `10Eros_Max_SingularityV2_PRISM2_PikaFlex_0.85_int8HQ.safetensors` / `FastH3-Omni-NVFP4-QAD-pruned_rank8_nvfp4.safetensors` | Ref2VA = `Minimax-h3_Singularity_ref2va_v2_pruned_int8_convrot.safetensors` | CLIP = `qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors` | Video VAE = `MiniMax-H3-video_vae_fp16.safetensors` | Audio VAE = `MiniMax-H3-audio_vae_fp32.safetensors` | LoRAs = `minimax_h3_dmad_8step_full_critic_lora_bf16.safetensors`, `minimax_h3_lms_v1.0_r64.safetensors`."
        ),
        "upscale": (
            "### 🚀 4. `v45` `SEEDVR2` DIFUSIÓN TEMPORAL, LEY `Safetensors > GGUF`, SPANDREL `4x➔2x` Y `RIFE IFNet` (`[08]` & `[10]`)\n"
            "* **🧬 `v45` `SeedVR2` Temporal Video Diffusion (`models/SEEDVR2/`)**: Ejecuta `seedvr2_ema_3b_fp8_e4m3fn.safetensors` / `7B` + `ema_vae_fp16.safetensors` en ventanas `4n+1` aisladas por corte **antes de `RIFE` 2x (24 FPS)** con prioridad estricta `.safetensors > .gguf`.\n"
            "* **💎 Nitidez Spandrel 100% Pura (`4x-ClearRealityV1.pth`)** + `enable_frequency_polish = false` por defecto + `RIFE IFNet` respetando cortes (`hard_cut_pair_indices`)."
        ),
        "tips": (
            "### 💡 5. `EZ [16]` COBERTURA DE ESCENA (GRATIS Y PRO), `EZ [17]` PRO TIMELINE VIBE-MOVIE 6 PISTAS Y PUENTE 3D `Slot [5]`\n"
            "* **🎥 `EZ [16]` Scene Coverage & Camera Angles (Open-Core y PRO)**: Convierte una toma AI en cobertura multicámara (`Close-Up Insert`, `Reverse Angle / OTS`, `Low/High-Angle Hero`, `Wide Establishing`, `Follow Motion`, `Zero-Pixel Re-Dub`) con presupuesto dinámico de VRAM/3D-tokens.\n"
            "* **🎬 Exclusivo PRO `EZ [17]` Multitrack Timeline & Vibe-Movie Studio (0 bytes en Freemium)**: Escribe 2–4 líneas de idea y el compilador `allan_ballan` genera una película en **6 pistas NLE (`V1` espina maestra, `V2` cobertura referenciando `V1` `<Video 1>`, `V3` puentes + refinador de rostros pequeños `512x512` CIE Lab, `A1` diálogo Sound Pack con cortes J/L de `0.38s`, `A2` Foley, `A3` BGM en cama fija `-24.0 dB`)**, escaneo directo de carpeta en `lead_audio_lora`, presets desplegables `revibe_target_clip_id` y `revibe_clip_instruction`, `124f/22ov` Master Finish y QC ITU-R BS.1770 LUFS.\n"
            "* **🎯 Guía `EZ [13] Slot [5]`, Secuenciador Jerárquico + I2V Directo 0-Salto y Dual RefPack (`v200`–`v206`)**: Pega `Scene N:` + `[Shot K]` mediante **`📋 Paste Script`** / **`📥 From [02]`** (`🎬 Long-Film Video`, `M×5s`, `✨ DEDUP`). Cada escena 2+ muestra miniatura del último fotograma y método: **`🔗 I2V Directo (0-Salto · Bypass Krea-2)`** (`seamless_i2v_direct` pasa el último frame exacto a `[01] source_image` y pone `[03–04]` en Bypass Modo 4 vía `[14]`), **`🎨 Krea-2 I2I`** o **`✂️ Hard Cut + Bloqueo Slot-1`** (inyectando `slot1_master_image` en `slot2_person_image` Face-ID para evitar rostros nuevos). Incluye **`🧬 Build Pack A (Slot 1)`** en 1 clic, **Dual RefPack (`Pack A` + `Pack B`)**, **6 botones de rol (`Char/Outfit/Loc/Item/Style/Voice`, con `Outfit = OFF` automático en escenas sin ropa/cambio de vestuario)** y persistencia `control after generate` (`v205`)."
        ),
        "omniref": (
            "### 🖼️ 6. `EZ [13]` OMNI-REFERENCE 5-SLOT, SÍNTESIS REFPACK CERO-COLLAGE, CABLE `[04]➔[15]` Y PARIDAD 5D `[6562, 96]`\n"
            "* **🎯 `v173`–`v202` Síntesis Multi-Ref RefPack Cero-Collage (`denoise = 1.0`), Interruptores Selectivos (`v179`), Aislamiento Cero-Fuga (`v202`) y Cable `[04]➔[15]`**: `T2I` bloquea toda referencia; los cambios de ropa (`Slot [3]`/`outfit`) y entorno (`Slot [4]`/`location`, limpiando personas ajenas) ejecutan síntesis unificada `denoise = 1.0` (`0 px` de recorte 2D, paridad 5D `[6562, 96]`). Los interruptores **`h3_refpack_use_*`** + **`h3_refpack_disabled_slots`** permiten desactivar roles individuales, y desactivar **`enable_refpack_builder_15 = false`** en **`EZ [14]`** (o `h3_refpack_file = None`) sella `[13]`/`[14]`/`[04]`/`[06]` con **0% de fugas RefPack**.\n"
            "* **🎛️ Protección VRAM 100% Dinámica (`8 GB–80 GB+`) vs Licencia (`$0` / `$49` / `$99`)**: Tanto Freemium (`16 nodos`) como PRO (`17 nodos`) adaptan la VRAM en vivo según el hardware real del usuario sin topes fijos. PRO independiente (`$49` PRO Bas / `$99` PRO Gold VIP) desbloquea `.EZBIN` V2 + `EZ [17]` Multitrack Vibe-Movie Studio."
        ),
        "basics": (
            "### 🎓 7. BASICS — GUÍA PARA PRINCIPIANTES, MODELOS, LORA/DORA Y EZ MODEL FOUNDRY DE 7 ESTACIONES\n"
            "* **ComfyUI, Anime 2D Plano (`EZ-03-ANIME-TURBO-BYPASS` + Illustrious XL `EZ-04-ILLUSTRIOUS-AUTO`), Doble Motor Dark-Fantasy (`dark-fantasy-real` / `dark-fantasy-cgi` + `EZ-03-ANTI3D-GUARD`) y EZ Model Foundry de 7 Estaciones (Estaciones 1–5 PRISM/LoRA/Voice LoRA Studio + entrenador GPU MOSS-Image BF16/`situ`, Estación 6 HyperFlow Two-Time $(t,r)$ Lab, Estación 7 Teacher–Student LoRA Migrator con extracción automática de metadatos SafeTensors, Generador Civitai `.MD` de 4 pasos y Publicador `.ZIP` en GitHub Releases)**."
        ),
        "prism_recipes": (
            "### 🧬 8. LAS 9 RECETAS PRISM SVD (`ez_h3_01`–`09`), COMBOS `EZ [05]` Y REGLAS DE AUDIO/MOVIMIENTO\n"
            "* **🛡️ Reglas Clave (`EZ [03]`, `EZ [05]`, `EZ [10]`)**: `remote_hub_mode = local_priority` garantiza prioridad local por ranura sobre `[10]`. En UNets crudos usa pesos completos (`0.70–0.90`) + `ez_h3_06` Turbo `ON`; en UNets con PRISM/Turbo integrado (`SingularityV2_PRISM2`), reduce los pesos un **25–30%** (`0.50–0.65`) con `enable_video_turbo_lora = OFF`. Mantén `Audio = 0.00` en mezclas visuales (`01`–`04`, `07`–`09`) y activa `Audio = 0.75–1.00` solo en `ez_h3_05` y `ez_h3_06`.\n"
            "* **⚗️ Las 9 Mezclas PRISM Ortogonal SVD (`BF16`)**: `01 cinema_physics_core` (Cine SFW/MV) | `02 kinetic_combat_motion` (Acción/Baile) | `03 mystic_skin_realism` (Piel Fotorrealista/NSFW) | `04 intimate_anatomy_jiggle` (Física Slot 2) | `05 sexgod_vocal_drive` (Joint-AV `Audio: 0.85`) | `06 dmad_pika_turbo_8step` (Turbo Híbrido 8-Step) | `07 sakuga_anime_physics` (Anime 2D SFW) | `08 anime_nsfw_sakuga` (Anime 2D NSFW) | `09 glamour_uncensored_skin` (Glamour/Dark-Fantasy sin censura)."
        ),
    },
    "DE": {
        "howto": (
            "### 🗺️ 1. HOW-TO, ZWEI-SPUR-ARCHITEKTUR (`[01]`➔`[16]` OPEN-CORE + PRO `[17]`), 1-KLICK AUTO-WIRE & DYNAMISCHER VRAM-SCHUTZ\n"
            "* **🏛️ Zwei-Spur-Architektur**: **Freemium Open-Core (`v1.7.9`, `$0 MIT`, 16 Nodes `[01]`–`[16]`, 0 Byte PRO-Code)** enthält **`EZ [16] Scene Coverage & Camera Angles`** für neue Kamerawinkel & Close-Ups. **Eigenständiges PRO (`v3.12.9`, `.EZBIN` V2, 17 Nodes `[01]`–`[17]`)** ergänzt das PRO-exklusive **`EZ [17] Multitrack Timeline & Vibe-Movie Studio`** (2–4 Zeilen Vibe-Prompt ➔ kompletter 6-Spur-NLE-Filmschnitt `V1–V3 / A1–A3`).\n"
            "* **1-Klick Auto-Wire (`[04].keyframe_image ➔ [15].character_1` Standard) & 100% Systemabhängiger VRAM/RAM-Schutz (`8 GB–80 GB+`)**: Rechtsklick ➔ **`⚡ EZ Cinematrix Pipeline automatisch erstellen (1-Klick)`** (behält separate `LoadImage`-Nodes im *Standalone RefPack Rig*). Die VRAM-Sicherung misst live freies CUDA-VRAM/RAM; Negativ-Prompts laden aus **`negative_prompts.txt`** und `final_width`/`final_height` aus `[01]` gehen an `[04]` und `[06]`. Bei neuen Releases zeigt der Node-Rahmen ein klickbares **`⬆ UPDATE VERFÜGBAR vX.Y.Z`**-Badge (DSGVO-konform, null IP-/Hardware-Tracking, komplett abschaltbar per `EZ_DISABLE_UPDATE_CHECK=1`)."
        ),
        "suno": (
            "### 🎵 2. `EZ [12]` SUNO & LOKALES ACE-Step 1.5, H3- vs. ACE-Step-LORA-GRENZE, 40 HZ RE-VOICING & STRIKTER BYPASS\n"
            "* **🎹 Lokaler `ACE-Step 1.5 Turbo` Musik-/Vokalgenerator (`v170`–`v172`) & 🛡️ Strikte LoRA-Trennung (`H3 Voice-Pack [05]` vs. `ACE-Step [12]`)**: Erzeuge 48 kHz Songs & Gesang komplett offline in `[12]` (`ACE-Step 1.5 Local Generator`, AIO/Split + `Qwen3-0.6B/1.7B/4B`, Audio Outpaint & `[10]` `AUDIO` `AUD_` Routing). **Wichtig**: MiniMax-H3 Voice-Pack / Singing-Voice LoRAs (`Audio/`, `vocal_lora`, `audio_in`/`a_attn`) gehören **ausschließlich in `EZ [05]`** (`Audio = 0.85–1.00 / Video = 0.00`; `[10]` routet sie direkt nach `[05]`), während `acestep_lora_name` in `[12]` strikt für native ACE-Step 1.5 LoRAs reserviert ist.\n"
            "* **🎙️ `v166` 40 Hz Phonem-Gekoppeltes Sound Pack + Audio-LoRA Stimm-/Klang-Revoicing (`[12]`, `[06]`, `[07]`, `[08]`)**: Übernimmt das exakte **40 Hz Lip-Sync-Timing** aus `[12] Suno / ACE-Step / Sprache` und legt die Klangfarbe unserer **Sound Packs (`<Audio 1>`) + Audio-LoRAs** darüber (`joint_revoice_1pass` oder `redub_freeze_video_0px`, `39 + 51k` AV-Takt & `75 ms` Feathering).\n"
            "* **🎬 1-Klick `🎬 MV-Prompt erstellen ➔ [02]`, Gleichzeitiger H3-Dialog + BGM-Modus (`sfx_speech_and_bgm_underlay`) & Kurzclip-BGM-Loop (`0.75s` Cosinus-Crossfade + Statisches `-24.0 dB` Kinobett)**: Wähle `sfx_speech_and_bgm_underlay` in `[02]` — kurze Musikclips in `[12]` (`Local Audio File` + `Cinematic_Story_Soundtrack` + `Sync Audio Slice to Timeline [02]`) loopen nahtlos per `0.75s` Crossfade konstant bei `-24.0 dB` (`bgm_underlay_volume_db`, null Pumpen) unter H3-Sprachdialog & Regen/Foley-SFX. `Bypass / Off` blockiert `[12]` zu 100%."
        ),
        "models": (
            "### 🧬 3. PRISM ORTHOGONALE SVD, `MOSS-Image 5B`, INT8-SwiGLU / HYPERFLOW H3 LORA & MINIMAX H3 (`[02]`–`[10]`)\n"
            "* **🧹 Krea 2 Prosa-Sanitizer, `MOSS-Image 5B` Auto-Erkennung & PRISM SVD (`[02]`–`[05]`, `[10]`)**: Projiziert Neben-LoRAs orthogonal weg von `Slot 1` und konfiguriert **`MOSS-Image` (AuraFlow 5B / DMD2 Turbo & Native Edit)** automatisch per Header. **`EZ [05]`** bietet HyperFlow 49→47-Block-Remapping, dequantisierungsfreie INT8 SwiGLU `fc2` Hooks, Sigma-Gating, `0.5x` Fortsetzungsdämpfung und die `Qwen3-VL 4B/8B ➔ 32B (5120-dim)` Projektionsbrücke.\n"
            "* **🖼️ Empfohlene Krea 2 & MOSS-Image 5B Bildmodelle (`EZ-03-TURBO-GUARD`)**: Raw = `krea-2-raw-int8-convrot.safetensors`, `museByStableYogi_v35Int8Extended.safetensors`, `snofsSexNudesAndOther_krea2RawV14_int8.safetensors`, `MOSS-Image 5B` | Integrierter Turbo = `museByStableYogi_v25NVFP4Turbo.safetensors`, `DasiwaKrea2TurboRaw_cutedisasterV2Turbo_full_int8.safetensors`.\n"
            "* **📦 MiniMax H3 Empfehlungen (`https://huggingface.co/DeepBeepMeep/MiniMax-H3/tree/main`)**: UNet = `10Eros_Max_SingularityV2_PRISM2_PikaFlex_0.85_int8HQ.safetensors` / `FastH3-Omni-NVFP4-QAD-pruned_rank8_nvfp4.safetensors` | Ref2VA = `Minimax-h3_Singularity_ref2va_v2_pruned_int8_convrot.safetensors` | CLIP = `qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors` | Video-VAE = `MiniMax-H3-video_vae_fp16.safetensors` | Audio-VAE = `MiniMax-H3-audio_vae_fp32.safetensors` | Top-LoRAs = `minimax_h3_dmad_8step_full_critic_lora_bf16.safetensors`, `minimax_h3_lms_v1.0_r64.safetensors`."
        ),
        "upscale": (
            "### 🚀 4. `v45` `SEEDVR2` TEMPORALES DIFFUSIONS-UPSCALE, `Safetensors > GGUF`, SPANDREL `4x➔2x` & `RIFE IFNet` (`[08]` & `[10]`)\n"
            "* **🧬 `v45` Echtes `SeedVR2` Video-Upscaling (`models/SEEDVR2/`)**: Führt `seedvr2_ema_3b_fp8_e4m3fn.safetensors` / `7B` + `ema_vae_fp16.safetensors` in schnittisolierten `4n+1`-Batches **vor `RIFE` 2x (24 FPS)** mit strikter `.safetensors > .gguf` Priorität aus.\n"
            "* **💎 100% Reine Spandrel-Schärfe (`4x-ClearRealityV1.pth`)** + `enable_frequency_polish = false` Standard + schnittsicheres `RIFE IFNet` (`rife49.pth`)."
        ),
        "tips": (
            "### 💡 5. `EZ [16]` SCENE COVERAGE (GRATIS & PRO), `EZ [17]` PRO VIBE-MOVIE 6-SPUR-TIMELINE & `Slot [5]` 3D POSE-BRIDGE\n"
            "* **🎥 `EZ [16]` Scene Coverage & Camera Angles (Open-Core & PRO)**: Erzeugt aus einem AI-Clip konsistente Multikamera-Einstellungen (`Close-Up Insert`, `Reverse Angle / OTS`, `Low/High-Angle Hero`, `Wide Establishing`, `Follow Motion`, `Zero-Pixel Re-Dub`) mit dynamischem System-VRAM-Schutz.\n"
            "* **🎬 PRO-Exklusiv `EZ [17]` Multitrack Timeline & Vibe-Movie Studio (0 Byte in Freemium)**: 2–4 Zeilen Vibe-Text kompilieren automatisch einen **6-Spur-NLE-Film (`V1` Master-Spine, `V2` Coverage mit überlappender `V1` `<Video 1>` Referenz, `V3` Bridges + `512x512` CIE Lab Small-Face-Refiner, `A1` Sound-Pack-Dialog mit `0.38s` J/L-Cuts, `A2` Foley, `A3` statisches `-24.0 dB` Kinobett-BGM)** inkl. Ordner-Scan für `lead_audio_lora`, Preset-Dropdowns für `revibe_target_clip_id` & `revibe_clip_instruction`, `124f/22ov` Master Finish & ITU-R BS.1770 LUFS QC.\n"
            "* **🎯 `EZ [13] Slot [5]`, Hierarchischer Film-Skript-Sequenzer + 0-Sprung Direkt-I2V & Dual-RefPack (`v200`–`v206`)**: Füge `Scene N:` + `[Shot K]` per **`📋 Paste Script`** / **`📥 From [02]`** ein (`🎬 Long-Film Video`, `M×5s`, `✨ DEDUP`). Ab Szene 2 zeigt jede Karte Last-Frame-Vorschau & Methoden-Badge: **`🔗 Direkt-I2V (0-Sprung · Krea-2 Bypass)`** (`seamless_i2v_direct` leitet das exakte Schlussbild in `[01] source_image` und setzt `[03–04]` über `[14]` temporär in ComfyUI Bypass Mode 4), **`🎨 Krea-2 I2I`** oder **`✂️ Hard Cut + Slot-1-Charaktersperre`** (injiziert `slot1_master_image` automatisch als Face-ID in `slot2_person_image`). Inkl. 1-Klick **`🧬 Build Pack A (Slot 1)`**, **Dual-RefPack (`Pack A` + `Pack B`)**, **6 Rollen-Buttons (`Char/Outfit/Loc/Item/Style/Voice`, automatisches `Outfit = AUS` bei Kleidung/Nackt-Wechsel)** und `control after generate`-Persistenz (`v205`)."
        ),
        "omniref": (
            "### 🖼️ 6. `EZ [13]` OMNI-REFERENCE 5-SLOT, ZERO-COLLAGE REFPACK-SYNTHESE, `[04]➔[15]` DRAHT & 5D `[6562, 96]` PARITÄT\n"
            "* **🎯 `v173`–`v202` Zero-Collage Multi-Ref RefPack-Synthese (`denoise = 1.0`), Selektive Slot-Schalter (`v179`), Zero-Leak-Bypass (`v202`) & `[04]➔[15]` Standarddraht**: `T2I` sperrt alle Referenzen; Kleidungs- (`Slot [3]`/`outfit`) & Umgebungswechsel (`Slot [4]`/`location`, inkl. Bereinigung fremder Personen) nutzen einheitliche `denoise = 1.0` Diffusionssynthese (`0 px` 2D-Cutout, 5D `[6562, 96]` Parität). Die Schalter **`h3_refpack_use_*`** + **`h3_refpack_disabled_slots`** schalten Rollen einzeln ab, und **`enable_refpack_builder_15 = false`** in **`EZ [14]`** (oder `h3_refpack_file = None`) isoliert `[13]`/`[14]`/`[04]`/`[06]` mit **0 % RefPack-Leak**.\n"
            "* **🎛️ 100% Systemabhängiger VRAM-Schutz (`8 GB–80 GB+`) vs. Lizenz (`$0` / `$49` / `$99`)**: Sowohl Freemium (`16 Nodes`) als auch PRO (`17 Nodes`) skalieren dynamisch nach realem System-VRAM ohne feste Obergrenzen. Eigenständiges PRO (`$49` PRO Bas / `$99` PRO Gold VIP) liefert `.EZBIN` V2 + `EZ [17]` Multitrack Vibe-Movie Studio."
        ),
        "basics": (
            "### 🎓 7. BASICS — EINSTEIGERGUIDE, MODELLE, LORA/DORA & 7-STATIONEN EZ MODEL FOUNDRY\n"
            "* **ComfyUI, 2D-Cel-Anime (`EZ-03-ANIME-TURBO-BYPASS` + Illustrious XL `EZ-04-ILLUSTRIOUS-AUTO`), Duales Dark-Fantasy-System (`dark-fantasy-real` / `dark-fantasy-cgi` + `EZ-03-ANTI3D-GUARD`) & 7-Stationen EZ Model Foundry (Station 1–5 PRISM/LoRA/Voice LoRA Studio + MOSS-Image BF16/`situ` GPU-Trainer, Station 6 HyperFlow Two-Time $(t,r)$ Lab, Station 7 Cross-Architecture Teacher–Student LoRA Migrator inkl. automatischer SafeTensors Metadaten-Extraktion, 4-Schritt Civitai `.MD` Model-Card-Generator & GitHub `.ZIP` Release-Uploader)**."
        ),
        "prism_recipes": (
            "### 🧬 8. DIE 9 PRISM-SVD-REZEPTE (`ez_h3_01`–`09`), `EZ [05]` KOMBOS & AUDIO-/BEWEGUNGSREGELN\n"
            "* **🛡️ Kalibrierungsregeln (`EZ [03]`, `EZ [05]`, `EZ [10]`)**: `remote_hub_mode = local_priority` schützt lokale Slot-Auswahlen vor `[10]`. Auf Raw-UNets volle Gewichte (`0.70–0.90`) + `ez_h3_06` Turbo `ON` nutzen; auf integrierten PRISM/Turbo-UNets (`SingularityV2_PRISM2`) LoRA-Gewichte um **25–30%** senken (`0.50–0.65`) und `enable_video_turbo_lora = OFF` lassen. Bei rein visuellen Merges (`01`–`04`, `07`–`09`) `Audio = 0.00` halten (`Audio = 0.75–1.00` nur bei `ez_h3_05` & `ez_h3_06`).\n"
            "* **⚗️ Alle 9 PRISM Orthogonale SVD-Rezepte (`BF16`)**: `01 cinema_physics_core` (SFW Kino/MV) | `02 kinetic_combat_motion` (Action/Tanz) | `03 mystic_skin_realism` (Hautrealismus/NSFW) | `04 intimate_anatomy_jiggle` (Slot 2 Soft-Body-Physik) | `05 sexgod_vocal_drive` (Joint-AV `Audio: 0.85`) | `06 dmad_pika_turbo_8step` (8-Step Hybrid-Turbo) | `07 sakuga_anime_physics` (SFW 2D-Sakuga) | `08 anime_nsfw_sakuga` (2D NSFW-Sakuga) | `09 glamour_uncensored_skin` (Glamour & Dark-Fantasy Unzensiert)."
        ),
    },
    "FR": {
        "howto": (
            "### 🗺️ 1. GUIDE HOW-TO, ARCHITECTURE DOUBLE ÉDITION (`[01]`➔`[16]` OPEN-CORE + PRO `[17]`), AUTO-CÂBLAGE 1-CLIC & VRAM DYNAMIQUE\n"
            "* **🏛️ Architecture Double Édition**: **Freemium Open-Core (`v1.7.9`, `$0 MIT`, 16 Nœuds `[01]`–`[16]`, 0 octet de code PRO)** inclut **`EZ [16] Scene Coverage & Camera Angles`** pour générer nouveaux angles et inserts. **PRO Autonome (`v3.12.9`, `.EZBIN` V2, 17 Nœuds `[01]`–`[17]`)** ajoute l'exclusif **`EZ [17] Multitrack Timeline & Vibe-Movie Studio`** (2–4 lignes de vibe ➔ film monté sur 6 pistes NLE `V1–V3 / A1–A3`).\n"
            "* **Auto-Câblage 1-Clic (`[04].keyframe_image ➔ [15].character_1` par défaut) & VRAM/RAM 100% Dynamique (`8 GB–80 GB+`)**: Clic droit ➔ **`⚡ Auto-Créer & Câbler tout le flux EZ Cinematrix (1-Clic)`** (conserve les nœuds `LoadImage` dédiés en mode *Standalone RefPack Rig*). La protection VRAM sonde en direct la VRAM CUDA libre et la RAM système ; les négatifs sont chargés depuis **`negative_prompts.txt`** et `final_width`/`final_height` de `[01]` vont vers `[04]` et `[06]`. Lorsqu'une nouvelle version est publiée, le cadre des nœuds affiche **`⬆ MISE À JOUR DISPO vX.Y.Z`** (conforme RGPD, zéro IP ou empreinte matérielle ; désactivable via `EZ_DISABLE_UPDATE_CHECK=1`)."
        ),
        "suno": (
            "### 🎵 2. `EZ [12]` SUNO & ACE-Step 1.5 LOCAL, FRONTIÈRE H3 vs ACE-Step LORA, RE-VOICING 40 HZ & BYPASS STRICT\n"
            "* **🎹 Générateur Musical Local `ACE-Step 1.5 Turbo` (`v170`–`v172`) & 🛡️ Frontière Stricte (`H3 Voice-Pack [05]` vs `ACE-Step [12]`)**: Générez chansons et voix 48 kHz 100% hors-ligne dans `[12]` (`ACE-Step 1.5 Local Generator`, AIO/Split + `Qwen3-0.6B/1.7B/4B`, Audio Outpaint & routage `AUDIO` `AUD_` depuis `[10]`). **Règle critique**: Les Voice-Pack / Singing-Voice LoRAs MiniMax H3 (`Audio/`, `vocal_lora`, `audio_in`/`a_attn`) vont **exclusivement dans `EZ [05]`** (`Audio = 0.85–1.00 / Video = 0.00` ; `[10]` les route vers `[05]`), tandis que `acestep_lora_name` dans `[12]` est strictement réservé aux LoRAs natifs ACE-Step 1.5.\n"
            "* **🎙️ `v166` Remplacement Vocal/Sonore 40 Hz Sound Pack + Audio-LoRA (`[12]`, `[06]`, `[07]`, `[08]`)**: Conserve le **lip-sync exact à 40 Hz** extrait du clip `[12] Suno / ACE-Step / Voix` tout en remplaçant le timbre par nos **Sound Packs (`<Audio 1>`) + Audio LoRAs** (`joint_revoice_1pass` ou `redub_freeze_video_0px`, horloge AV `39 + 51k` et fondu `75 ms`).\n"
            "* **🎬 Bouton 1-Clic `🎬 Créer Prompt MV ➔ [02]`, Mode Simultané Voix H3 + BGM (`sfx_speech_and_bgm_underlay`) & Boucle BGM Courte (`0.75s` Crossfade Cosinus + Lit Fixe `-24.0 dB`)**: Sélectionnez `sfx_speech_and_bgm_underlay` dans `[02]` et chargez un extrait court dans `[12]` (`Local Audio File` + `Cinematic_Story_Soundtrack` + `Sync Audio Slice to Timeline [02]`) pour le boucler via un fondu cosinus de `0.75s` sur un lit cinéma constant à `-24.0 dB` (`bgm_underlay_volume_db`, zéro pompage) sous les dialogues parlés H3 et la pluie/SFX. Isolation 100% en `Bypass / Off`."
        ),
        "models": (
            "### 🧬 3. SVD ORTHOGONALE PRISM, `MOSS-Image 5B`, MOTEUR LORA H3 INT8-SwiGLU / HYPERFLOW & MINIMAX H3 (`[02]`–`[10]`)\n"
            "* **🧹 Sanitiseur Krea 2, Auto-Détection `MOSS-Image 5B` & SVD PRISM (`[02]`–`[05]`, `[10]`)**: Projette les LoRAs secondaires orthogonalement au `Slot 1` et configure automatiquement **`MOSS-Image` (AuraFlow 5B / DMD2 Turbo & Native Edit)** par en-tête. **`EZ [05]`** intègre le remappage HyperFlow 49→47 blocs, les hooks `fc2` INT8 SwiGLU sans déquantification, le filtrage sigma, l'amortissement `0.5x` et le pont résiduel orthogonal `Qwen3-VL 4B/8B ➔ 32B (5120-dim)`.\n"
            "* **🖼️ Modèles Image Krea 2 & MOSS-Image 5B Recommandés (`EZ-03-TURBO-GUARD`)**: Raw = `krea-2-raw-int8-convrot.safetensors`, `museByStableYogi_v35Int8Extended.safetensors`, `snofsSexNudesAndOther_krea2RawV14_int8.safetensors`, `MOSS-Image 5B` | Turbo intégré = `museByStableYogi_v25NVFP4Turbo.safetensors`, `DasiwaKrea2TurboRaw_cutedisasterV2Turbo_full_int8.safetensors`.\n"
            "* **📦 Modèles MiniMax H3 (`https://huggingface.co/DeepBeepMeep/MiniMax-H3/tree/main`)**: UNet = `10Eros_Max_SingularityV2_PRISM2_PikaFlex_0.85_int8HQ.safetensors` / `FastH3-Omni-NVFP4-QAD-pruned_rank8_nvfp4.safetensors` | Ref2VA = `Minimax-h3_Singularity_ref2va_v2_pruned_int8_convrot.safetensors` | CLIP = `qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors` | Video-VAE = `MiniMax-H3-video_vae_fp16.safetensors` | Audio-VAE = `MiniMax-H3-audio_vae_fp32.safetensors` | LoRAs = `minimax_h3_dmad_8step_full_critic_lora_bf16.safetensors`, `minimax_h3_lms_v1.0_r64.safetensors`."
        ),
        "upscale": (
            "### 🚀 4. `v45` `SEEDVR2` DIFFUSION TEMPORELLE, LOI `Safetensors > GGUF`, SPANDREL `4x➔2x` & `RIFE IFNet` (`[08]` & `[10]`)\n"
            "* **🧬 `v45` Upscale Vidéo `SeedVR2` (`models/SEEDVR2/`)**: Exécute `seedvr2_ema_3b_fp8_e4m3fn.safetensors` / `7B` + `ema_vae_fp16.safetensors` par lots `4n+1` isolés par coupe **avant `RIFE` 2x (24 FPS)** avec priorité stricte `.safetensors > .gguf`.\n"
            "* **💎 Netteté Spandrel 100% Pure (`4x-ClearRealityV1.pth`)** + `enable_frequency_polish = false` par défaut + `RIFE IFNet` respectant les coupes (`hard_cut_pair_indices`)."
        ),
        "tips": (
            "### 💡 5. `EZ [16]` COUVERTURE SCÈNE (GRATUIT & PRO), `EZ [17]` PRO TIMELINE VIBE-MOVIE 6 PISTES & PONT 3D `Slot [5]`\n"
            "* **🎥 `EZ [16]` Scene Coverage & Camera Angles (Open-Core & PRO)**: Transforme un plan IA en couverture multi-caméras (`Close-Up Insert`, `Reverse Angle / OTS`, `Low/High-Angle Hero`, `Wide Establishing`, `Follow Motion`, `Zero-Pixel Re-Dub`) avec budget VRAM/tokens 3D dynamique.\n"
            "* **🎬 Exclusif PRO `EZ [17]` Multitrack Timeline & Vibe-Movie Studio (0 octet dans Freemium)**: Écrivez 2–4 lignes d'idée et le compilateur `allan_ballan` génère un film complet sur **6 pistes NLE (`V1` continuité maître, `V2` inserts référençant `V1` `<Video 1>`, `V3` ponts + raffineur petits visages `512x512` CIE Lab, `A1` dialogue Sound Pack avec coupes J/L `0.38s`, `A2` Foley, `A3` lit BGM fixe à `-24.0 dB`)**, scan direct de dossier pour `lead_audio_lora`, menus prédéfinis `revibe_target_clip_id` & `revibe_clip_instruction`, `124f/22ov` Master Finish et QC ITU-R BS.1770 LUFS.\n"
            "* **🎯 Guide `EZ [13] Slot [5]`, Séquenceur Hiérarchique + I2V Direct 0-Saut & Dual RefPack (`v200`–`v206`)**: Collez `Scene N:` + `[Shot K]` via **`📋 Paste Script`** / **`📥 From [02]`** (`🎬 Long-Film Video`, `M×5s`, `✨ DEDUP`). Dès la Scène 2, chaque carte affiche la miniature de dernière image et le badge de méthode : **`🔗 I2V Direct (0-Saut · Bypass Krea-2)`** (`seamless_i2v_direct` envoie l'image finale exacte vers `[01] source_image` et place `[03–04]` en Bypass Mode 4 via `[14]`), **`🎨 Krea-2 I2I`** ou **`✂️ Hard Cut + Verrou Slot-1`** (injectant `slot1_master_image` dans `slot2_person_image` Face-ID pour conserver le personnage). Inclut **`🧬 Build Pack A (Slot 1)`** en 1 clic, **Dual RefPack (`Pack A` + `Pack B`)**, **6 boutons de rôle (`Char/Outfit/Loc/Item/Style/Voice`, avec `Outfit = OFF` auto lors des scènes dénudées/changements de tenue)** et la persistance `control after generate` (`v205`)."
        ),
        "omniref": (
            "### 🖼️ 6. `EZ [13]` OMNI-REFERENCE 5-SLOT, SYNTHÈSE REFPACK ZÉRO-COLLAGE, CÂBLE `[04]➔[15]` & PARITÉ 5D `[6562, 96]`\n"
            "* **🎯 `v173`–`v202` Synthèse Multi-Ref RefPack Zéro-Collage (`denoise = 1.0`), Bascules Sélectives (`v179`), Bypass Zéro-Fuite (`v202`) & Câble `[04]➔[15]`**: `T2I` bloque toutes les références ; les changements de tenue (`Slot [3]`/`outfit`) et de décor (`Slot [4]`/`location`, purgeant toute personne étrangère) exécutent une synthèse unifiée `denoise = 1.0` (`0 px` de découpe 2D, parité 5D `[6562, 96]`). Les cases **`h3_refpack_use_*`** + **`h3_refpack_disabled_slots`** désactivent chaque rôle à la carte, et **`enable_refpack_builder_15 = false`** dans **`EZ [14]`** (ou `h3_refpack_file = None`) isole `[13]`/`[14]`/`[04]`/`[06]` avec **0 % de fuite RefPack**.\n"
            "* **🎛️ Protection VRAM 100% Dynamique (`8 GB–80 GB+`) vs Licence (`$0` / `$49` / `$99`)**: Freemium (`16 nœuds`) et PRO (`17 nœuds`) sondent en direct la VRAM/RAM réelle de l'utilisateur sans plafond codé en dur. L'édition PRO autonome (`$49` PRO Bas / `$99` PRO Gold VIP) débloque `.EZBIN` V2 + `EZ [17]` Multitrack Vibe-Movie Studio."
        ),
        "basics": (
            "### 🎓 7. BASICS — GUIDE DÉBUTANT, MODÈLES, LORA/DORA & EZ MODEL FOUNDRY À 7 STATIONS\n"
            "* **ComfyUI, Anime 2D Plat (`EZ-03-ANIME-TURBO-BYPASS` + Illustrious XL `EZ-04-ILLUSTRIOUS-AUTO`), Double Moteur Dark-Fantasy (`dark-fantasy-real` / `dark-fantasy-cgi` + `EZ-03-ANTI3D-GUARD`) & EZ Model Foundry à 7 Stations (Stations 1–5 PRISM/LoRA/Voice LoRA Studio + entraîneur GPU MOSS-Image BF16/`situ`, Station 6 HyperFlow Two-Time $(t,r)$ Lab, Station 7 Teacher–Student LoRA Migrator avec extraction auto des métadonnées SafeTensors, Générateur Civitai `.MD` en 4 étapes & Publication `.ZIP` GitHub Releases)**."
        ),
        "prism_recipes": (
            "### 🧬 8. LES 9 RECETTES PRISM SVD (`ez_h3_01`–`09`), COMBOS `EZ [05]` & RÈGLES AUDIO/MOUVEMENT\n"
            "* **🛡️ Règles de Calibration (`EZ [03]`, `EZ [05]`, `EZ [10]`)**: `remote_hub_mode = local_priority` garantit la priorité locale par slot face à `[10]`. Sur UNet brut, utilisez les poids complets (`0.70–0.90`) + `ez_h3_06` Turbo `ON` ; sur UNet PRISM/Turbo intégré (`SingularityV2_PRISM2`), réduisez les poids de **25–30%** (`0.50–0.65`) avec `enable_video_turbo_lora = OFF`. Gardez `Audio = 0.00` sur les fusions visuelles (`01`–`04`, `07`–`09`) et `Audio = 0.75–1.00` uniquement sur `ez_h3_05` et `ez_h3_06`.\n"
            "* **⚗️ Les 9 Fusions PRISM SVD Orthogonale (`BF16`)**: `01 cinema_physics_core` (Cinéma SFW/MV) | `02 kinetic_combat_motion` (Action/Danse) | `03 mystic_skin_realism` (Peau Photoréaliste/NSFW) | `04 intimate_anatomy_jiggle` (Physique Slot 2) | `05 sexgod_vocal_drive` (Joint-AV `Audio: 0.85`) | `06 dmad_pika_turbo_8step` (Turbo Hybride 8-Step) | `07 sakuga_anime_physics` (Anime 2D SFW) | `08 anime_nsfw_sakuga` (Anime 2D NSFW) | `09 glamour_uncensored_skin` (Glamour & Dark-Fantasy sans censure)."
        ),
    },
    "ZH": {
        "howto": (
            "### 🗺️ 1. 操作指南、双轨版本架构 (`[01]`➔`[16]` 开源版 + PRO `[17]`)、一键自动连线与动态显存保护\n"
            "* **🏛️ 双轨架构**: **Freemium 开源版 (`v1.7.9`, `$0 MIT`, 16 节点 `[01]`–`[16]`, 零字节 PRO 代码)** 新增独立 **`EZ [16] Scene Coverage & Camera Angles`**（单镜头多机位特写/反打扩展）。**独立商业 PRO 版 (`v3.12.9`, `.EZBIN` V2, 17 节点 `[01]`–`[17]`)** 独占 **`EZ [17] Multitrack Timeline & Vibe-Movie Studio`**（输入 2–4 行灵感自动编剧并生成 6 轨 `V1–V3 / A1–A3` 电影剪辑时间线）。\n"
            "* **一键自动连线（默认连接 `[04].keyframe_image ➔ [15].character_1`）与 100% 动态 VRAM/RAM 保护 (`8 GB–80 GB+`)**: 右键选择 **`⚡ 一键自动创建并连接完整 EZ Cinematrix 工作流`**（独立 RefPack Rig 模式保留 `[15]` 专属 `LoadImage` 节点）。显存保护实时探测本机可用 CUDA 显存与内存，所有负面提示词均从 **`negative_prompts.txt`** 热加载，`[01]` 的 `final_width`/`final_height` 连接至 `[04]` 与 `[06]`。当有新版本发布时，节点边框会显示可点击的 **`⬆ 有可用更新 vX.Y.Z`** 提示徽章（符合 GDPR 规范、零 IP/硬件指纹存储，可通过 `EZ_DISABLE_UPDATE_CHECK=1` 完全关闭联网检查）。"
        ),
        "suno": (
            "### 🎵 2. `EZ [12]` SUNO 与本地 ACE-Step 1.5 音乐生成、H3 与 ACE-Step LoRA 边界、40 Hz 口型换声与严格旁路\n"
            "* **🎹 本地 `ACE-Step 1.5 Turbo` 音乐/人声生成 (`v170`–`v172`) 与 🛡️ 严格模态边界 (`H3 Voice-Pack [05]` vs `ACE-Step [12]`)**: 在 `[12]` 选择 `ACE-Step 1.5 Local Generator`（支持 AIO/Split + `Qwen3-0.6B/1.7B/4B`、Audio Outpaint 续写及 `[10]` `AUDIO` `AUD_` 自动下载）即可 100% 离线生成 48 kHz 歌曲。**关键铁律**：MiniMax-H3 Voice-Pack / 歌声 LoRA（`Audio/`、`vocal_lora`、`audio_in`/`a_attn`）**必须放入 `EZ [05]`**（`Audio = 0.85–1.00 / Video = 0.00`，`[10]` 自动路由至 `[05]`），而 `[12]` 的 `acestep_lora_name` 仅限原生 ACE-Step 1.5 音乐 LoRA。\n"
            "* **🎙️ `v166` 40 Hz 音素锁定 Sound Pack + Audio-LoRA 换声技术 (`[12]`、`[06]`、`[07]`、`[08]`)**: 从 `[12] Suno / ACE-Step / 语音` 提取 **40 Hz 精确口型包络** 驱动唇形同步，同时用 **Sound Packs (`<Audio 1>`) + Audio-LoRA** 替换输出音色 (`joint_revoice_1pass` 或 `redub_freeze_video_0px`，对齐 `39 + 51k` AV 时钟与 `75 ms` 余弦羽化)。\n"
            "* **🎬 一键歌词转 MV (`🎬 生成 MV 提示词 ➔ [02]`)、H3 对白+配乐同步模式 (`sfx_speech_and_bgm_underlay`) 与短音频 BGM 无缝循环 (`0.75s` 余弦交叉淡化 + `-24.0 dB` 影院静态铺底)**: 在 `[02]` 选择 `sfx_speech_and_bgm_underlay`，并在 `[12]` 选择 `Local Audio File` + `Cinematic_Story_Soundtrack` + `Sync Audio Slice to Timeline [02]`，可将短氛围音乐以 `0.75s` 余弦交叉淡化无缝循环并以固定 `-24.0 dB` (`bgm_underlay_volume_db`，零抽吸) 铺在 H3 对白与环境音效下方；`Bypass / Off` 时 100% 阻断泄漏。"
        ),
        "models": (
            "### 🧬 3. PRISM 正交 SVD、`MOSS-Image 5B`、INT8-SwiGLU / HyperFlow H3 LoRA 引擎与 MINIMAX H3 (`[02]`–`[10]`)\n"
            "* **🧹 Krea 2 散文净化器、`MOSS-Image 5B` 自动识别与 PRISM 正交 SVD (`[02]`–`[05]`、`[10]`)**: 将副槽位 LoRA 正交投影至 `Slot 1` 之外，并按文件头自动配置 **`MOSS-Image` (AuraFlow 5B / DMD2 Turbo & Native Edit)**。**`EZ [05]`** 支持 HyperFlow 49→47 层自动重映射、零反量化 INT8 SwiGLU `fc2` 钩子、单 LoRA Sigma 门控、`0.5x` 续接阻尼与 `Qwen3-VL 4B/8B ➔ 32B (5120维)` 正交残差桥。\n"
            "* **🖼️ 精选 Krea 2 与 MOSS-Image 5B 图像底模 (`EZ-03-TURBO-GUARD`)**: Raw = `krea-2-raw-int8-convrot.safetensors`、`museByStableYogi_v35Int8Extended.safetensors`、`snofsSexNudesAndOther_krea2RawV14_int8.safetensors`、`MOSS-Image 5B` | 内置 Turbo = `museByStableYogi_v25NVFP4Turbo.safetensors`、`DasiwaKrea2TurboRaw_cutedisasterV2Turbo_full_int8.safetensors`。\n"
            "* **📦 最佳 MiniMax H3 清单 (`https://huggingface.co/DeepBeepMeep/MiniMax-H3/tree/main`)**: UNet = `10Eros_Max_SingularityV2_PRISM2_PikaFlex_0.85_int8HQ.safetensors` / `FastH3-Omni-NVFP4-QAD-pruned_rank8_nvfp4.safetensors` | Ref2VA = `Minimax-h3_Singularity_ref2va_v2_pruned_int8_convrot.safetensors` | CLIP = `qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors` | Video VAE = `MiniMax-H3-video_vae_fp16.safetensors` | Audio VAE = `MiniMax-H3-audio_vae_fp32.safetensors` | LoRA = `minimax_h3_dmad_8step_full_critic_lora_bf16.safetensors`、`minimax_h3_lms_v1.0_r64.safetensors`。"
        ),
        "upscale": (
            "### 🚀 4. `v45` `SEEDVR2` 时序扩散视频超分、`Safetensors > GGUF` 铁律、纯净 `4x➔2x` 与 `RIFE IFNet` (`[08]` & `[10]`)\n"
            "* **🧬 `v45` 原生 `SeedVR2` 时序扩散超分 (`models/SEEDVR2/`)**: 在 **`RIFE` 2x 补帧之前 (24 FPS)** 按切镜隔离的 `4n+1` 窗口运行 `seedvr2_ema_3b_fp8_e4m3fn.safetensors` / `7B` + `ema_vae_fp16.safetensors`，严格执行 `.safetensors > .gguf` 优先级。\n"
            "* **💎 100% 无稀释 Spandrel 神经超分 (`4x-ClearRealityV1.pth`)** + `enable_frequency_polish = false` 默认 + 自动避开切镜边界的原生 `RIFE IFNet` (`rife49.pth`)。"
        ),
        "tips": (
            "### 💡 5. `EZ [16]` 多机位镜头覆盖 (免费与PRO)、PRO 独占 `EZ [17]` VIBE-MOVIE 六轨时间线与 `Slot [5]` 3D 姿态桥接\n"
            "* **🎥 `EZ [16]` Scene Coverage & Camera Angles (开源版与 PRO 均含)**: 将单个 AI 视频镜头一键扩展为特写插入 (`Close-Up Insert`)、正反打过肩 (`Reverse Angle / OTS`)、高低仰俯英雄镜头、远景建立、动作跟随及零像素重配音 (`Zero-Pixel Re-Dub`)。\n"
            "* **🎬 PRO 独占 `EZ [17]` Multitrack Timeline & Vibe-Movie Studio (开源版内零 PRO 代码)**: 仅需输入 2–4 行剧情氛围，`allan_ballan` 编译器即可自动生成 **6 轨专业 NLE 剪辑表 (`V1` 主连续轴 / `V2` 自动引用下层重叠 `V1` `<Video 1>` 的多机位覆盖 / `V3` 转场桥与 `512x512` CIE Lab 远景小脸精修 / `A1` `0.38s` J-cut & L-cut 对白 / `A2` 拟音音效 / `A3` `-24.0 dB` 影院静态铺底配乐)**，支持本地目录直扫 `lead_audio_lora`、预设下拉式 `revibe_target_clip_id` 与 `revibe_clip_instruction`、`124f/22ov` 母带精修与 ITU-R BS.1770 LUFS 质检。\n"
            "* **🎯 `EZ [13] Slot [5]`、分层电影剧本序列化器 + 零跳帧直连 I2V 与双 RefPack (`v200`–`v206`)**: 粘贴 `Scene N:` + `[Shot K]`（**`📋 Paste Script`** / **`📥 From [02]`**）自动展开 **`🎬 Long-Film Video`** (`M×5s`、`✨ DEDUP`)，场景 2 起显示上一场尾帧缩略图与过渡徽章：**`🔗 直连 I2V (零跳帧 · 旁路 Krea-2)`** (`seamless_i2v_direct` 将尾帧直接送入 `[01] source_image` 并通过 `[14]` 以 ComfyUI Bypass Mode 4 临时旁路 `[03–04]` Krea-2)、**`🎨 Krea-2 I2I`** 或 **`✂️ Hard Cut + Slot-1 角色锁定`**（自动将 `slot1_master_image` 注入 `slot2_person_image` Face-ID 防止换脸）。内置一键 **`🧬 Build Pack A (Slot 1)`**、每场景 **双 RefPack (`Pack A` + `Pack B`)**、**6 项角色开关 (`Char/Outfit/Loc/Item/Style/Voice`，更衣/无衣场景自动关闭 `Outfit`)** 与种子 `control after generate` 永久保存 (`v205`)。"
        ),
        "omniref": (
            "### 🖼️ 6. `EZ [13]` 全能五槽位参考中心、零拼贴 RefPack 合成、`[04]➔[15]` 默认连线与 5D `[6562, 96]` 对齐\n"
            "* **🎯 `v173`–`v202` 零拼贴 Multi-Ref RefPack 合成 (`denoise = 1.0`)、独立槽位开关 (`v179`)、零泄漏旁路 (`v202`) 与 `[04]➔[15]` 默认连线**: `T2I` 彻底屏蔽参考图；换装 (`Slot [3]`/`outfit`) 与换景 (`Slot [4]`/`location`，自动清洗路人) 执行 `0 px` 2D 抠图的统一 `denoise = 1.0` 扩散重绘与 5D `[6562, 96]` 对齐。`EZ [13]` 支持 **`h3_refpack_use_*`** + **`h3_refpack_disabled_slots`** 独立开关，且在 **`EZ [14]`** 关闭 **`enable_refpack_builder_15 = false`**（或设 `h3_refpack_file = None`）即可彻底零泄漏隔离 `[13]`/`[14]`/`[04]`/`[06]`。\n"
            "* **🎛️ 100% 动态系统显存保护 (`8 GB–80 GB+`) vs 授权版本 (`$0` / `$49` / `$99`)**: 开源版 (`16 节点`) 与 PRO 版 (`17 节点`) 均按用户实时硬件动态分配显存预算（无硬编码限制）。独立 `.EZBIN` V2 PRO 版 (`$49` PRO Bas / `$99` PRO Gold VIP) 解锁全部 17 节点与 `EZ [17]` 六轨 Vibe-Movie 时间线工作室。"
        ),
        "basics": (
            "### 🎓 7. BASICS — 新手入门指南 (ComfyUI 基础、模型类型、LoRA/DoRA 与 7 工位 EZ Model Foundry)\n"
            "* **ComfyUI 基础、纯平涂 2D 赛璐璐动漫引擎 (`EZ-03-ANIME-TURBO-BYPASS` + Illustrious XL `EZ-04-ILLUSTRIOUS-AUTO`)、双轨暗黑奇幻引擎 (`dark-fantasy-real` / `dark-fantasy-cgi` + `EZ-03-ANTI3D-GUARD`) 及 7 工位 EZ Model Foundry（Station 1–5 PRISM/LoRA/Voice LoRA Studio + MOSS-Image BF16/`situ` GPU 训练器、Station 6 HyperFlow Two-Time $(t,r)$ Lab、Station 7 跨架构 Teacher–Student LoRA 迁移器与 SafeTensors 元数据自动提取、4 步 Civitai `.MD` 模型卡生成器与 GitHub Releases `.ZIP` 一键发布）**。"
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


def _build_localized_changelog_markdown(
    lang_code: str,
    ver_tag: str,
    free_tag: str = "1.7.9-PRODUCTION",
    devops_tag: str = "5.8.11-PRODUCTION",
) -> str:
    code = str(lang_code or "EN").strip().upper()
    localized_changelogs: Dict[str, str] = {
        "EN": (
            f"### 📜 10. VERSION & PATCH CHANGELOG (`{ver_tag}` | Freemium `{free_tag}` | IDP `{devops_tag}`)\n"
            f"* **`{ver_tag}` / `{free_tag}` [MINOR/HOTFIX] (`v200`–`v206` — Direct I2V 0-Hop Last-Frame Handoff, Slot-1 Hero Lock, 1-Click Hero Pack A & Dual RefPacks, Hierarchical Movie-Script Sequencer, `[13]`/`[14]` RefPack Zero-Leak Bypass, `control after generate` Persistence & MOSS-Image BF16/`situ` Trainer)**:\n"
            "  * **0-Hop Direct I2V Last-Frame Handoff, Slot-1 Hero Lock & Dual RefPack Layering (`v206`)**: Adds `🔗 Direct I2V (0-Hop · Krea-2 Bypass)` (`seamless_i2v_direct` — passes Scene N Shot 4's exact last frame into `[01] source_image` while bypassing `[03–04]` in ComfyUI Native Mode 4 via `[14]` and restoring in `finally`), visual last-frame link thumbnails + method badges on Scene 2+ cards, Slot-1 Hero Character Chain Lock (auto-injecting `slot1_master_image` into `slot2_person_image` Face-ID on Hard Cut / Krea-2 I2I scenes even when a RefPack is loaded), 1-click `🧬 Build Pack A (Slot 1)` (`POST /ez_cinematrix/multi_prompt/build_hero_refpack`), optional `cinematrix_bus` Slot-1 fallback on `EZ [15]`, per-scene **Dual RefPacks (`Pack A` + `Pack B` via `h3_refpack_b_file`)**, and **6 clickable role toggles (`Char`/`Outfit`/`Loc`/`Item`/`Style`/`Voice` ➔ `h3_refpack_use_*`)** with automatic `Outfit = OFF` on unclothed/wardrobe-change scenes and `Loc = OFF` on location shifts without Pack B.\n"
            "  * **Hierarchical Movie-Script Sequencer (`v200`–`v204`), Zero-Leak RefPack Bypass (`v202`), Seed `control after generate` Persistence (`v205`) & Foundry Upgrades (`v198`–`v202`)**: Parses `Scene N:` + `[Shot K]` scripts (`M × 5s`, `✨ DEDUP`, `[14]` Video ON/OFF guards, silent-card speech lock, Hot Local VLM Cache + 3-Phase VRAM-Pinned `EZ [04]` + FP8 T5); seals `[13]`/`[14]`/`[04]`/`[06]` with 0% residual RefPack leak; persists `control after generate` cleanly with legacy auto-heal; extracts SafeTensors metadata in Station 7; and preserves native `BF16` + ComfyUI eager `situ` in Station 2 MOSS-Image GPU trainer.\n"
            "* **`3.12.16-PRODUCTION` / `1.7.16-PRODUCTION` [HOTFIX] (`v177`–`v179` — `EZ [13]` Selective RefPack Slot-Toggles, `EZ [07]` Lossless H3 Reference-Token KV Cache, 8-Step Block-0 `FBCache` Early-Exit, Sigma-Scaled Velocity & 7-Probe 5D Smoke-Gate)**:\n"
            "  * **`EZ [13]` Selective RefPack Slot-Toggles (`v179`) + `EZ [07]` H3 Reference-Token KV Cache & 8-Step Block-0 Turbo (`v177`–`v178`)**: Adds 6 per-role boolean toggles (`h3_refpack_use_character/outfit/location/item/style/voice`) + `h3_refpack_disabled_slots` on `EZ [13]` synchronized end-to-end across RGB hydration (`[02]`/`[04]`) and 5D latent/audio conditioning (`[06]`/`[07]`, with automatic `EZ [04]` keyframe alignment when unlocking RefPack outfits); memoizes static `token_refiner` & `condition_proj` + active noisy-row `blocks[0].attn.qkv_proj` (`0.000000` Block-0 parity + $O(1)$ `decay_3stage` sentinel); enables 8-step `blocks[0]` residual early-exit in `Auto (Safe Joint-AV Turbo)` (40 Hz vocal guard + exact `sigma_cur / sigma_prev` velocity scaling); and enforces the 7-probe 5D Tensor Smoke-Gate (`<1s`).\n"
            "* **`3.12.9-PRODUCTION` / `1.7.9-PRODUCTION` [HOTFIX] (`v170`–`v176` — Local `ACE-Step 1.5 Turbo`, `MOSS-Image 5B`, H3 `[05]` vs ACE-Step `[12]` LoRA Boundary, Zero-Collage RefPack + `[04]➔[15]` Wire, 5D `[6562, 96]` Parity, 7-Station Foundry & Full Manual Sync)**:\n"
            "  * **Local `ACE-Step 1.5 Turbo` (`[12]`/`[10]`), `MOSS-Image 5B` (`[03]`/`[04]`), Zero-Collage RefPack (`[01]`/`[04]`/`[06]`/`[07]`/`[13]`/`[15]`) & 7-Station Foundry**: Offline `ACE-Step 1.5` music/vocal generation + `AUD_` routing, strict H3 Voice-Pack LoRAs in `EZ [05]` (`Audio 0.85–1.00 / Video 0.00`) vs `acestep_lora_name` in `EZ [12]`, `MOSS-Image` 5B auto-detection, unified `denoise = 1.0` Zero-Collage RefPack wardrobe/location synthesis (`0 px` 2D cutout paste, zero `noise_mask` splice), default `EZ [04].keyframe_image ➔ EZ [15].character_1` wire, 5D odd-dimension (`65➔66`) `PackedLayout` `[6562, 96]` parity, Station 7 Cross-Arch Teacher–Student LoRA Migrator, Voice LoRA Studio, 4-Step Civitai `.MD` Card Generator, Single-Pass Audit (`--skip-audit`), and synchronized `.MD`/`.PDF` manuals.\n"
            "* **`3.10.20-PRODUCTION` / `1.5.21-PRODUCTION` [HOTFIX] (`v169` — Spoken `<d>` Dialogue & Lip-Sync Across `[12]➔[16]➔[17]➔[06]➔[07]➔[08]`, `-24.0 dB` Static Cinema Bed & `0.85` DMD Turbo Audio Floor)**:\n"
            "  * **Full-Chain Story Passthrough & Audio-Lock Deconfliction**: Transparent `cinematrix_bus` passthrough in `EZ [16]` when `source_video_frames` is unwired (preserves `EZ [02]` timeline duration instead of clamping to `3.8s`), non-destructive `EZ [17]` upstream story preservation, freed H3 Audio DiT `<d>` speech + lip-sync synthesis during Suno BGM underlay (`sfx_speech_and_bgm_underlay`), static `-24.0 dB` cinema bed in `EZ [08]` (`bgm_underlay_volume_db`, zero `80 ms` pumping), and `0.85` `turbo_audio_strength` floor on 4-step DMD/DMAD H3 Turbo LoRAs in `EZ [05]`.\n"
            "* **`3.10.13-PRODUCTION` / `1.5.13-PRODUCTION` [MINOR] (`v166` — Scene Coverage `[16]`, PRO Multitrack Vibe-Movie Studio `[17]`, 40 Hz Sound Pack Lip-Sync Re-Voicing & Dynamic System VRAM)**:\n"
            "  * **Two-Track Node Expansion (`16` Open-Core vs `17` Standalone PRO)**: Added standalone **`EZ [16] Scene Coverage & Camera Angles`** (*Close-Up Insert*, *Reverse Angle / OTS*, *Hero Low/High*, *Wide*, *Follow Motion*, *Zero-Pixel Re-Dub*) to both Freemium & PRO, and **PRO-Exclusive `EZ [17] Multitrack Timeline & Vibe-Movie Studio`** (*Vibe-to-Movie Auto-Scripting Compiler* -> 6-track NLE `V1–V3 / A1–A3`, `0.38s` J/L-cuts, `512x512` CIE Lab Small-Face Refiner, `-24.0 dB` static cinema BGM bed, folder-scanned `lead_audio_lora` & Revibe presets, ITU-R BS.1770 LUFS QC; 0 bytes PRO code in Freemium).\n"
            "  * **40 Hz Phoneme-Locked Sound Pack Re-Voicing & Exact `39 + 51k` AV Clock (`[12]`, `[06]`, `[07]`, `[08]`)**: Drives exact 40 Hz lip-sync from `[12]` Suno/speech audio while replacing voice/sound timbre via Sound Packs (`<Audio 1>`) + Audio LoRAs (`joint_revoice_1pass` & `redub_freeze_video_0px`), with 3-tick (`75 ms`) overlap feathering.\n"
            "  * **100% Dynamic System-Dependent VRAM/RAM Budgeting, Simultaneous Dialogue + `-24.0 dB` BGM Loop/Fade & `EZ [05]` H3 LoRA Engine**: Live CUDA VRAM & system RAM probing (`8 GB–80 GB+`, never hardcoded), `sfx_speech_and_bgm_underlay` + `0.75s` cosine-crossfade BGM looping on a static `-24.0 dB` cinema bed (`bgm_underlay_volume_db`, zero pumping) & synchronized video/audio cosine fade-out (`[02]`/`[12]`/`[08]`/`[17]`), `somber_anti_laugh_guard` + multi-language dialogue quote lock (`[02]`), HyperFlow 49→47 block auto-remapping, non-dequantizing INT8 SwiGLU `fc2` hooks, sigma gating, and `Qwen3-VL 4B/8B ➔ 32B` orthogonal projection bridge.\n"
            "* **`3.10.7-PRODUCTION` / `1.5.7-PRODUCTION` (`v51`–`v102`)**: External live-reloaded `negative_prompts.txt` (zero hardcoded negatives), separate Image/Video negatives, optional **NAG (`enable_nag`)** for `CFG = 1.0`, 100% native 7-language UI parity, compact thumbnail picker (`[01]`/`[13]`), and `Slot [5]` Blind Event-to-Prompt + 3D Pose-Bridge.\n"
            "* **`3.10.0-PRODUCTION` / `1.5.0-PRODUCTION` [MINOR] (`v45`)**: Native `SeedVR2` Temporal Video Diffusion Upscaler (`4n+1` before `RIFE`) in `EZ [08]`, strict `Safetensors > GGUF` law in `EZ [10]`/`[08]`, and authoritative `EZ [01]` `T2I` vs `I2I/I2V` + Suno MV reference lock.\n"
            "* **`3.9.8-PRODUCTION` / `1.4.8-PRODUCTION` [HOTFIX] (`v44`)**: Unbroken 1-pass MiniMax H3 Joint AV Lip-Sync & Phase-Lock across vocals, speech (`Spoken_Word`), and Slot-5 audio with natural silent mouth rest.\n"
            "* **`3.9.6-PRODUCTION`–`3.9.7-PRODUCTION` (`v42`–`v43`)**: Suno Lyrics-to-Music-Video Storyboard (`🎬 Build MV Prompt ➔ [02]` & 6th pin `music_video_prompt`) and synchronized `EZ [11]` 10-chapter manuals."
        ),
        "ZH": (
            f"### 📜 10. 版本与补丁更新日志 (`{ver_tag}` | Freemium `{free_tag}` | IDP `{devops_tag}`)\n"
            f"* **`{ver_tag}` / `{free_tag}` [MINOR/HOTFIX] (`v200`–`v206` — 零跳帧直连 I2V 尾帧衔接、Slot-1 角色链锁、一键 Pack A + 双 RefPack、分层电影剧本序列化器、RefPack 零泄漏旁路、`control after generate` 持久化与 MOSS-Image BF16/`situ` 训练器)**:\n"
            "  * 新增 **`🔗 直连 I2V (零跳帧 · 旁路 Krea-2)`** (`seamless_i2v_direct` — 通过 `[14]` Bypass Mode 4 无缝衔接上一场尾帧)、场景 2+ 尾帧缩略图与方式徽章、Slot-1 角色链锁 (`slot2_person_image` Face-ID 自动注入)、一键 **`🧬 Build Pack A (Slot 1)`**、`EZ [15]` 可选 `cinematrix_bus` 回退、每场景双 RefPack (`Pack A` + `Pack B`) 与 6 项角色开关（更衣/无衣自动关闭 `Outfit`）；结合分层剧本解析 (`M×5s`/`✨ DEDUP`)、`[14]` RefPack 零泄漏隔离 (`v202`)、种子 `control after generate` 持久化与自愈 (`v205`)、Station 7 元数据提取及 MOSS-Image BF16/`situ` 训练 (`v201`–`v202`)。\n"
            "* **`3.12.16-PRODUCTION` / `1.7.16-PRODUCTION` [HOTFIX] (`v177`–`v179` — `EZ [13]` RefPack 独立角色槽位开关、`EZ [07]` H3 参考 Token KV 无损缓存、8 步 Block-0 `FBCache` 早退加速、流匹配 Sigma 速度缩放与 7 项 5D Smoke-Gate)**:\n"
            "  * `EZ [13]` 新增 6 项独立 RefPack 角色开关（`h3_refpack_use_character/outfit/location/item/style/voice`）与 `h3_refpack_disabled_slots`（如 `character_2`），端到端同步管控 RGB 注入（`[02]`/`[04]`）与 5D 潜变量/音频条件（`[06]`/`[07]`，关闭旧服装时自动对齐 `[04]` 新服装关键帧）；`EZ [07]` 跨步缓存静态 `token_refiner`/`condition_proj` 与活跃噪声行 `qkv_proj`（Block-0 零误差无损拼接），在默认 8 步 `Auto (Safe Joint-AV Turbo)` 启用真实 `blocks[0]` 残差早退（40 Hz 语音保护 + `sigma_cur / sigma_prev` 流匹配速度重构），并内置 `<1s` 7 项 5D 张量门禁。\n"
            "* **`3.12.9-PRODUCTION` / `1.7.9-PRODUCTION` [HOTFIX] (`v170`–`v176` — 本地 `ACE-Step 1.5`、`MOSS-Image 5B`、H3 `[05]` 与 ACE-Step `[12]` LoRA 边界、零拼贴 RefPack + `[04]➔[15]` 连线、5D `[6562, 96]` 对齐、7 工位 Foundry 与全手册同步)**:\n"
            "  * `[12]` 本地 `ACE-Step 1.5 Turbo` 离线音乐生成与 `[10]` `AUDIO` 路由，严格区分 `EZ [05]` H3 Voice-Pack LoRA 与 `EZ [12]` `acestep_lora_name`；`[03]`/`[04]` `MOSS-Image 5B` 自动配置；零拼贴 `denoise = 1.0` Multi-Ref RefPack 换装/换景（`0 px` 2D 抠图拼接）、默认 `[04]➔[15]` 连线与 5D `[6562, 96]` 对齐；7 工位 Foundry（Station 7 跨架构 Teacher–Student 迁移、Voice LoRA Studio、4 步 Civitai `.MD` 模型卡、单通 `--skip-audit`）及 `.MD`/`.PDF` 手册全同步。\n"
            "* **`3.10.20-PRODUCTION` / `1.5.21-PRODUCTION` [HOTFIX] (`v169` — `[12]➔[16]➔[17]➔[06]➔[07]➔[08]` 原生 `<d>` 对白与口型同步修复、`-24.0 dB` 恒定影院铺底与 `0.85` DMD Turbo 音频下限)**:\n"
            "  * `EZ [16]` 无参考视频帧时直通保留 `EZ [02]` 完整时长，`EZ [17]` 不覆盖上游对白剧本；在 Suno 配乐铺底 (`sfx_speech_and_bgm_underlay`) 下解除 `0.98` 音频潜空间覆写以合成清晰 H3 对白与口型，`EZ [08]` 保持 `-24.0 dB` 恒定配乐铺底 (`bgm_underlay_volume_db` 零抽吸)，并将 `EZ [05]` 4 步 DMD Turbo 音频强度下限提升至 `0.85`。\n"
            "* **`3.10.13-PRODUCTION` / `1.5.13-PRODUCTION` [MINOR] (`v166` — 多机位镜头 `[16]`、PRO 六轨 Vibe-Movie 时间线 `[17]`、40 Hz 音效包口型换声与动态显存预算)**:\n"
            "  * **双轨扩展 (`16` 开源节点 vs `17` 独立 PRO 节点)**: 开源版与 PRO 版均新增 **`EZ [16] 多机位镜头覆盖`**；独立 PRO 版独占 **`EZ [17] 六轨时间线与 Vibe-Movie 自动编剧工作室`**（2–4 行灵感生成 `V1–V3 / A1–A3` 剪辑表、`0.38s` J/L 切口、`512x512` CIE Lab 小脸精修、`-24.0 dB` 影院静态配乐铺底、目录直扫 `lead_audio_lora` 与 Revibe 预设及 LUFS 质检；开源版内零 PRO 代码）。\n"
            "  * **40 Hz 音素锁定 Sound Pack 换声与动态系统显存保护**: 保留 `[12]` Suno/语音 40 Hz 唇形同步并替换为 Sound Pack (`<Audio 1>`) 音色 (`39 + 51k` AV 时钟、`75 ms` 羽化)；实时探测本机显存/内存 (`8 GB–80 GB+`，绝不硬编码)，并在 `EZ [05]` 支持 HyperFlow 49→47 层自动映射与 INT8 SwiGLU `fc2` 零反量化钩子。\n"
            "* **`3.10.7-PRODUCTION` (`v51`–`v102`)**: 根目录实时热加载 `negative_prompts.txt`、可选 `NAG`、七国语言 100% 原生界面与 `Slot [5]` 3D 姿态桥接。\n"
            "* **`3.10.0-PRODUCTION` / `1.5.0-PRODUCTION` [MINOR] (`v45`)**: `EZ [08]` 原生 `SeedVR2` 时序扩散视频超分与严格 `Safetensors > GGUF` 优先级。\n"
            "* **`3.9.6-PRODUCTION`–`3.9.8-PRODUCTION` (`v42`–`v44`)**: MiniMax H3 单通口型同步与 Suno 一键歌词转 MV 分镜 (`music_video_prompt`)。"
        ),
        "JA": (
            f"### 📜 10. バージョン & パッチ更新履歴 (`{ver_tag}` | Freemium `{free_tag}` | IDP `{devops_tag}`)\n"
            f"* **`{ver_tag}` / `{free_tag}` [MINOR/HOTFIX] (`v200`–`v206` — 0ホップ直接I2V最終フレーム引継ぎ・Slot-1 キャラロック・ワンクリック Pack A + Dual RefPack・階層映画スクリプトシーケンサー・ゼロリークBypass・`control after generate` 永続化 & MOSS-Image BF16/`situ`)**:\n"
            "  * 前シーン最終フレームを `[01] source_image` へ渡し `[14]` 経由で `[03–04]` を Bypass Mode 4 回避する **`🔗 直接 I2V (0ホップ)`** (`seamless_i2v_direct`)、サムネイル＆方式バッジ、Slot-1 キャラチェーンロック (`slot2_person_image` Face-ID自動注入)、ワンクリック **`🧬 Build Pack A (Slot 1)`**、`EZ [15]` `cinematrix_bus` フォールバック、シーン別 Dual RefPack (`Pack A` + `Pack B`) & 6役割トグル（脱衣/着替え時は自動で `Outfit = OFF`）を搭載。階層スクリプト展開 (`M×5s`/`✨ DEDUP`)、RefPack ゼロリーク化 (`v202`)、`control after generate` 永続化 (`v205`)、Station 7 メタデータ抽出 & MOSS-Image BF16/`situ` (`v201`–`v202`) を統合。\n"
            "* **`3.12.16-PRODUCTION` / `1.7.16-PRODUCTION` [HOTFIX] (`v177`–`v179` — `EZ [13]` RefPack 個別スロット切替トグル、`EZ [07]` H3 参照トークンKVロスレスキャッシュ、8ステップ Block-0 `FBCache` 早期終了、Sigmaスケール速度再構成 & 7プローブ5D Smoke-Gate)**:\n"
            "  * `EZ [13]` に6種の役割別RefPackトグル（`h3_refpack_use_character/outfit/location/item/style/voice`）と `h3_refpack_disabled_slots` を追加し、RGB復元（`[02]`/`[04]`）と5D潜在/音声注入（`[06]`/`[07]`、衣装オフ時の `[04]` キーフレーム自動整合）を一括制御。`EZ [07]` で静的 `token_refiner` / `condition_proj` とノイズ行限定 `qkv_proj`（Block-0 誤差 `0.000000`）をキャッシュし、標準8ステップ `Auto` で `blocks[0]` 残差早期終了（40 Hzリップシンク保護 & `sigma_cur / sigma_prev` 速度スケーリング）および `<1s` の7プローブ5Dテンソル検証ゲートを実行。\n"
            "* **`3.12.9-PRODUCTION` / `1.7.9-PRODUCTION` [HOTFIX] (`v170`–`v176` — ローカル `ACE-Step 1.5`、`MOSS-Image 5B`、H3 `[05]` vs ACE-Step `[12]` LoRA分離、ゼロコラージュRefPack + `[04]➔[15]` 接続、5D `[6562, 96]` 整合、7ステーションFoundry & 全マニュアル同期)**:\n"
            "  * `[12]` ローカル `ACE-Step 1.5 Turbo` 音楽生成 & `[10]` `AUDIO` 配線、H3 Voice-Pack LoRA (`EZ [05]`) と `acestep_lora_name` (`EZ [12]`) の厳格分離、`MOSS-Image 5B` 自動検出、ゼロコラージュ `denoise = 1.0` Multi-Ref RefPack衣装/背景合成 (`0 px` 2D切り貼り)、`[04]➔[15]` 標準接続、5D `[6562, 96]` トークン整合、Station 7 Teacher–Student LoRA Migrator・Voice LoRA Studio・4ステップ Civitai `.MD` 生成・単一パスAudit (`--skip-audit`) & 全 `.MD`/`.PDF` マニュアル同期。\n"
            "* **`3.10.20-PRODUCTION` / `1.5.21-PRODUCTION` [HOTFIX] (`v169` — `[12]➔[16]➔[17]➔[06]➔[07]➔[08]` `<d>` 会話音声・リップシンク復元、`-24.0 dB` 固定シネマBGM & `0.85` DMD Turbo 音声下限)**:\n"
            "  * `EZ [16]` 未入力時の `EZ [02]` 尺維持パススルー、`EZ [17]` 上流台詞保護、BGM併用時 (`sfx_speech_and_bgm_underlay`) の H3 `<d>` 台詞・口パク合成保護、`EZ [08]` の `-24.0 dB` 固定シネマベッド (`bgm_underlay_volume_db`、ポンピングゼロ)、および `EZ [05]` 4ステップ DMD Turbo `turbo_audio_strength` 下限 `0.85` 引き上げ。\n"
            "* **`3.10.13-PRODUCTION` / `1.5.13-PRODUCTION` [MINOR] (`v166` — シーンカバレッジ `[16]`・PRO専用 6トラック Vibe-Movie `[17]`・40 Hz Sound Pack声質変換 & 動的VRAM保護)**:\n"
            "  * **2トラック拡張 (`16` Open-Core vs `17` スタンドアロンPRO)**: 両エディションに **`EZ [16] Scene Coverage & Camera Angles`** を追加し、PRO専用に **`EZ [17] Multitrack Timeline & Vibe-Movie Studio`** (2〜4行のバイブから6トラック `V1–V3 / A1–A3` 自動編集、`0.38s` J/Lカット、`512x512` CIE Lab 小顔精細化、Freemium内PROコード0バイト) を実装。\n"
            "  * **40 Hz 音素ロック Sound Pack 声質変換 & 100%動的システムVRAM保護**: `[12]` Suno/音声から40 Hzリップシンクを維持したまま `<Audio 1>` Sound Pack声質へ置換 (`39 + 51k` AVクロック)。実行PCの実空きVRAM/RAM (`8 GB–80 GB+`) をライブ計測し、`EZ [05]` に HyperFlow 49→47リマップ & INT8 SwiGLU `fc2` フックを搭載。\n"
            "* **`3.10.7-PRODUCTION` (`v51`–`v102`)**: ルート `negative_prompts.txt` ライブ読込、選択式 `NAG`、全7言語ネイティブUI & `Slot [5]` 3Dポーズブリッジ。\n"
            "* **`3.10.0-PRODUCTION` / `1.5.0-PRODUCTION` [MINOR] (`v45`)**: `EZ [08]` 純正 `SeedVR2` 時間軸拡散超解像 & `Safetensors > GGUF` 原則。\n"
            "* **`3.9.6-PRODUCTION`–`3.9.8-PRODUCTION` (`v42`–`v44`)**: MiniMax H3 1パス高精度リップシンク & Suno 歌詞➔MVストーリーボード (`music_video_prompt`)。"
        ),
        "ES": (
            f"### 📜 10. HISTORIAL DE VERSIONES Y PARCHES (`{ver_tag}` | Freemium `{free_tag}` | IDP `{devops_tag}`)\n"
            f"* **`{ver_tag}` / `{free_tag}` [MINOR/HOTFIX] (`v200`–`v206` — I2V Directo 0-Salto, Bloqueo Slot-1, Pack A 1-Clic + Dual RefPack, Secuenciador Jerárquico, Bypass RefPack Cero-Fuga, Persistencia `control after generate` y MOSS-Image BF16/`situ`)**:\n"
            "  * Añade **`🔗 I2V Directo (0-Salto · Bypass Krea-2)`** (`seamless_i2v_direct` con `[03–04]` en Bypass Modo 4 vía `[14]`), miniatura de último frame + insignia de método en Escena 2+, Bloqueo de Personaje Slot-1 (`slot2_person_image` Face-ID), **`🧬 Build Pack A (Slot 1)`** en 1 clic, entrada opcional `cinematrix_bus` en `EZ [15]`, **Dual RefPack (`Pack A` + `Pack B`)** y **6 botones de rol** (`Outfit = OFF` auto al cambiar vestuario/escenas sin ropa), junto al secuenciador jerárquico (`M×5s`/`✨ DEDUP`), bypass RefPack cero-fuga (`v202`), persistencia `control after generate` (`v205`) y mejoras Foundry (`v201`–`v202`).\n"
            "* **`3.12.16-PRODUCTION` / `1.7.16-PRODUCTION` [HOTFIX] (`v177`–`v179` — Interruptores Selectivos de Ranuras RefPack en `EZ [13]`, Caché KV Sin Pérdidas H3 en `EZ [07]`, Salida Temprana Block-0 `FBCache` a 8 Pasos, Velocidad Flow-Matching por Sigma y Smoke-Gate 5D de 7 Pruebas)**:\n"
            "  * `EZ [13]` incorpora 6 interruptores booleanos por rol (`h3_refpack_use_character/outfit/location/item/style/voice`) + `h3_refpack_disabled_slots` sincronizados entre hidratación RGB (`[02]`/`[04]`) y condicionamiento 5D/audio (`[06]`/`[07]`, alineando automáticamente al keyframe `[04]` al desbloquear vestuario); `EZ [07]` memoriza `token_refiner`, `condition_proj` y `qkv_proj` sobre filas ruidosas activas (error `0.000000`), activa salida temprana real tras `blocks[0]` a 8 pasos en `Auto` con protección vocal a 40 Hz y escala `sigma_cur / sigma_prev`, junto al Smoke-Gate 5D de 7 pruebas (`<1s`).\n"
            "* **`3.12.9-PRODUCTION` / `1.7.9-PRODUCTION` [HOTFIX] (`v170`–`v176` — `ACE-Step 1.5` Local, `MOSS-Image 5B`, Frontera H3 `[05]` vs ACE-Step `[12]`, RefPack Cero-Collage + Cable `[04]➔[15]`, Paridad 5D `[6562, 96]`, Foundry 7 Estaciones y Manuales Sincronizados)**:\n"
            "  * Generador offline `ACE-Step 1.5 Turbo` en `[12]` + `AUDIO` en `[10]`, separación estricta entre H3 Voice-Pack LoRAs (`EZ [05]`) y `acestep_lora_name` (`EZ [12]`), soporte `MOSS-Image 5B` (`[03]`/`[04]`), síntesis Multi-Ref RefPack cero-collage (`denoise = 1.0`, `0 px` de pegado 2D), cable `[04]➔[15]`, paridad 5D `[6562, 96]` (`[06]`/`[07]`), Estación 7 Teacher–Student LoRA Migrator, Voice LoRA Studio, Generador Civitai `.MD` de 4 pasos, Audit de pase único (`--skip-audit`) y manuales `.MD`/`.PDF` actualizados.\n"
            "* **`3.10.20-PRODUCTION` / `1.5.21-PRODUCTION` [HOTFIX] (`v169` — Restauración de Diálogo `<d>` y Lip-Sync en `[12]➔[16]➔[17]➔[06]➔[07]➔[08]`, Cama BGM Fija `-24.0 dB` y Piso Audio `0.85` DMD Turbo)**:\n"
            "  * Passthrough transparente en `EZ [16]` conservando la duración completa de `EZ [02]`, preservación de historia en `EZ [17]`, síntesis limpia de voz `<d>` y lip-sync H3 con BGM simultáneo (`sfx_speech_and_bgm_underlay`), cama fija `-24.0 dB` sin bombeo en `EZ [08]` y piso `0.85` de `turbo_audio_strength` en LoRAs DMD Turbo de 4 pasos en `EZ [05]`.\n"
            "* **`3.10.13-PRODUCTION` / `1.5.13-PRODUCTION` [MINOR] (`v166` — Cobertura `[16]`, Timeline PRO Vibe-Movie `[17]`, Re-Voicing 40 Hz Sound Pack y VRAM Dinámica)**:\n"
            "  * **Expansión Doble Vía (`16` Nodos Open-Core vs `17` Nodos PRO)**: Añadido **`EZ [16] Scene Coverage & Camera Angles`** (Gratis y PRO) y el exclusivo PRO **`EZ [17] Multitrack Timeline & Vibe-Movie Studio`** (2–4 líneas ➔ 6 pistas NLE `V1–V3 / A1–A3`, cortes J/L `0.38s`, refinador facial `512x512` CIE Lab, 0 bytes PRO en Freemium).\n"
            "  * **Re-Voicing 40 Hz Sound Pack + Protección VRAM 100% Dinámica**: Lip-sync exacto a 40 Hz desde `[12]` Suno/Voz cambiando el timbre con Sound Packs (`<Audio 1>`), reloj AV `39 + 51k`, medición en vivo de VRAM/RAM del sistema (`8 GB–80 GB+`) y motor `EZ [05]` HyperFlow 49→47 + INT8 SwiGLU `fc2`.\n"
            "* **`3.10.7-PRODUCTION` (`v51`–`v102`)**: `negative_prompts.txt` en raíz sin código fijo, `NAG` opcional, 7 idiomas nativos y puente 3D `Slot [5]`.\n"
            "* **`3.10.0-PRODUCTION` / `1.5.0-PRODUCTION` [MINOR] (`v45`)**: Escalador temporal `SeedVR2` en `EZ [08]` y ley `Safetensors > GGUF`.\n"
            "* **`3.9.6-PRODUCTION`–`3.9.8-PRODUCTION` (`v42`–`v44`)**: Lip-sync Joint AV de 1 pase en MiniMax H3 y Storyboard Letra➔MV en Suno."
        ),
        "DE": (
            f"### 📜 10. VERSIONS- & PATCH-PROTOKOLL (`{ver_tag}` | Freemium `{free_tag}` | IDP `{devops_tag}`)\n"
            f"* **`{ver_tag}` / `{free_tag}` [MINOR/HOTFIX] (`v200`–`v206` — 0-Sprung Direkt-I2V, Slot-1-Charaktersperre, 1-Klick Pack A + Dual-RefPack, Hierarchischer Film-Skript-Sequenzer, Zero-Leak RefPack-Bypass, `control after generate`-Persistenz & MOSS-Image BF16/`situ`)**:\n"
            "  * Ergänzt **`🔗 Direkt-I2V (0-Sprung · Krea-2 Bypass)`** (`seamless_i2v_direct` mit temporärem `[03–04]` ComfyUI Bypass Mode 4 über `[14]`), Last-Frame-Vorschau + Methoden-Badge ab Szene 2, Slot-1-Charaktersperre (`slot2_person_image` Face-ID), 1-Klick **`🧬 Build Pack A (Slot 1)`**, optionales `cinematrix_bus`-Fallback auf `EZ [15]`, **Dual-RefPack (`Pack A` + `Pack B`)** & **6 Rollen-Schalter** (`Outfit = AUS` automatisch bei Kleidungs-/Nackt-Szenen), kombiniert mit hierarchischem Skript-Sequenzer (`M×5s`/`✨ DEDUP`), Zero-Leak RefPack-Bypass (`v202`), `control after generate`-Persistenz (`v205`) & Foundry-Upgrades (`v201`–`v202`).\n"
            "* **`3.12.16-PRODUCTION` / `1.7.16-PRODUCTION` [HOTFIX] (`v177`–`v179` — Selektive RefPack-Slot-Schalter in `EZ [13]`, Verlustfreier H3 Referenz-Token-KV-Cache in `EZ [07]`, 8-Schritte Block-0 `FBCache` Early-Exit, Sigma-Flow-Matching-Skalierung & 7-Proben 5D Smoke-Gate)**:\n"
            "  * `EZ [13]` ergänzt 6 rollenbasierte RefPack-Schalter (`h3_refpack_use_character/outfit/location/item/style/voice`) + `h3_refpack_disabled_slots`, synchron über RGB-Hydrierung (`[02]`/`[04]`) und 5D-Latent-/Audio-Konditionierung (`[06]`/`[07]`, inkl. Keyframe-Abgleich bei deaktiviertem RefPack-Outfit); `EZ [07]` speichert statische `token_refiner`-/`condition_proj`-Projektionen und reine Noisy-Row-`qkv_proj` (`0.000000` Block-0-Fehler), aktiviert echtes `blocks[0]`-Early-Exit bei 8-Schritte-Standardläufen (`Auto`, 40 Hz Lip-Sync-Schutz & `sigma_cur / sigma_prev`-Skalierung) und integriert das `<1s` 7-Proben 5D-Tensor-Smoke-Gate.\n"
            "* **`3.12.9-PRODUCTION` / `1.7.9-PRODUCTION` [HOTFIX] (`v170`–`v176` — Lokales `ACE-Step 1.5`, `MOSS-Image 5B`, H3 `[05]` vs. ACE-Step `[12]` LoRA-Trennung, Zero-Collage RefPack + `[04]➔[15]` Draht, 5D `[6562, 96]` Parität, 7-Stationen-Foundry & Handbuch-Sync)**:\n"
            "  * Offline `ACE-Step 1.5 Turbo` Musikgenerator in `[12]` + `AUDIO`-Routing in `[10]`, strikte Trennung von H3 Voice-Pack LoRAs (`EZ [05]`) und `acestep_lora_name` (`EZ [12]`), `MOSS-Image 5B` Auto-Setup (`[03]`/`[04]`), Zero-Collage `denoise = 1.0` Multi-Ref RefPack-Synthese (`0 px` 2D-Cutout), `[04]➔[15]` Standarddraht, 5D `[6562, 96]` Parität (`[06]`/`[07]`), Station 7 Teacher–Student LoRA Migrator, Voice LoRA Studio, 4-Schritt Civitai `.MD`-Generator, Single-Pass-Audit (`--skip-audit`) & vollständiger `.MD`/`.PDF`-Handbuch-Sync.\n"
            "* **`3.10.20-PRODUCTION` / `1.5.21-PRODUCTION` [HOTFIX] (`v169` — `<d>`-Sprachdialog & Lip-Sync über `[12]➔[16]➔[17]➔[06]➔[07]➔[08]`, Statisches `-24.0 dB` Kinobett & `0.85` DMD-Turbo-Audio-Floor)**:\n"
            "  * Transparenter `EZ [16]`-Passthrough erhält volle `EZ [02]`-Dauer, `EZ [17]` bewahrt Upstream-Storys, H3 Audio-DiT synthetisiert klaren `<d>`-Dialog & Lip-Sync trotz aktivem Suno-BGM (`sfx_speech_and_bgm_underlay`), konstantes `-24.0 dB` Kinobett ohne Pumpen in `EZ [08]` und `0.85` `turbo_audio_strength`-Minimum für 4-Step DMD-Turbo-LoRAs in `EZ [05]`.\n"
            "* **`3.10.13-PRODUCTION` / `1.5.13-PRODUCTION` [MINOR] (`v166` — Scene Coverage `[16]`, PRO Vibe-Movie Timeline `[17]`, 40 Hz Sound Pack Re-Voicing & Dynamisches System-VRAM)**:\n"
            "  * **Zwei-Spur-Ausbau (`16` Open-Core vs `17` PRO Nodes)**: **`EZ [16] Scene Coverage & Camera Angles`** (Gratis & PRO) sowie das PRO-exklusive **`EZ [17] Multitrack Timeline & Vibe-Movie Studio`** (2–4 Zeilen Vibe ➔ 6-Spur-NLE `V1–V3 / A1–A3`, `0.38s` J/L-Cuts, `512x512` CIE Lab Small-Face-Refiner, 0 Byte PRO-Code in Freemium).\n"
            "  * **40 Hz Sound Pack Lip-Sync Re-Voicing & Systemabhängiger VRAM-Schutz**: Exaktes 40 Hz Lip-Sync aus `[12]` Suno/Sprache mit neuer Sound-Pack-Stimme (`<Audio 1>`), `39 + 51k` AV-Takt, Live-Messung von System-VRAM/RAM (`8 GB–80 GB+`) sowie `EZ [05]` HyperFlow 49→47 Remap & INT8 SwiGLU `fc2` Hooks.\n"
            "* **`3.10.7-PRODUCTION` (`v51`–`v102`)**: Live geladenes `negative_prompts.txt`, optionales `NAG`, 7-Sprachen-UI & `Slot [5]` 3D-Pose-Bridge.\n"
            "* **`3.10.0-PRODUCTION` / `1.5.0-PRODUCTION` [MINOR] (`v45`)**: Natives `SeedVR2` Video-Upscaling in `EZ [08]` & `Safetensors > GGUF` Gesetz.\n"
            "* **`3.9.6-PRODUCTION`–`3.9.8-PRODUCTION` (`v42`–`v44`)**: MiniMax H3 1-Pass Joint-AV Lip-Sync & Suno Songtext➔MV-Storyboard."
        ),
        "FR": (
            f"### 📜 10. JOURNAL DES VERSIONS & CORRECTIFS (`{ver_tag}` | Freemium `{free_tag}` | IDP `{devops_tag}`)\n"
            f"* **`{ver_tag}` / `{free_tag}` [MINOR/HOTFIX] (`v200`–`v206` — I2V Direct 0-Saut, Verrou Slot-1, Pack A 1-Clic + Dual RefPack, Séquenceur Hiérarchique, Bypass RefPack Zéro-Fuite, Persistance `control after generate` & MOSS-Image BF16/`situ`)**:\n"
            "  * Ajoute **`🔗 I2V Direct (0-Saut · Bypass Krea-2)`** (`seamless_i2v_direct` avec Bypass Mode 4 temporaire de `[03–04]` via `[14]`), miniature de dernière image + badge de méthode dès la Scène 2, Verrou Personnage Slot-1 (`slot2_person_image` Face-ID), **`🧬 Build Pack A (Slot 1)`** en 1 clic, repli optionnel `cinematrix_bus` sur `EZ [15]`, **Dual RefPack (`Pack A` + `Pack B`)** et **6 bascules de rôle** (`Outfit = OFF` auto en cas de changement de tenue/scène dénudée), en plus du séquenceur hiérarchique (`M×5s`/`✨ DEDUP`), bypass zéro-fuite (`v202`), persistance `control after generate` (`v205`) et Foundry (`v201`–`v202`).\n"
            "* **`3.12.16-PRODUCTION` / `1.7.16-PRODUCTION` [HOTFIX] (`v177`–`v179` — Bascules Sélectives de Slots RefPack dans `EZ [13]`, Cache KV Sans Perte H3 dans `EZ [07]`, Sortie Anticipée Block-0 `FBCache` à 8 Étapes, Vitesse Flow-Matching Sigma & Smoke-Gate 5D à 7 Sondes)**:\n"
            "  * `EZ [13]` ajoute 6 bascules booléennes par rôle (`h3_refpack_use_character/outfit/location/item/style/voice`) + `h3_refpack_disabled_slots` synchronisées entre l'hydratation RGB (`[02]`/`[04]`) et le conditionnement 5D/audio (`[06]`/`[07]`, avec alignement keyframe `[04]` lorsque la tenue RefPack est déverrouillée) ; `EZ [07]` mémorise `token_refiner`, `condition_proj` et `qkv_proj` sur les seules lignes bruitées actives (erreur `0.000000`), active la sortie anticipée après `blocks[0]` dès 8 étapes en `Auto` (garde vocale 40 Hz + échelle `sigma_cur / sigma_prev`) et intègre le Smoke-Gate 5D à 7 sondes (`<1s`).\n"
            "* **`3.12.9-PRODUCTION` / `1.7.9-PRODUCTION` [HOTFIX] (`v170`–`v176` — `ACE-Step 1.5` Local, `MOSS-Image 5B`, Frontière H3 `[05]` vs ACE-Step `[12]`, RefPack Zéro-Collage + Câble `[04]➔[15]`, Parité 5D `[6562, 96]`, Foundry 7 Stations & Manuels Synchronisés)**:\n"
            "  * Génération musicale locale `ACE-Step 1.5 Turbo` dans `[12]` + routage `AUDIO` dans `[10]`, frontière stricte entre H3 Voice-Pack LoRAs (`EZ [05]`) et `acestep_lora_name` (`EZ [12]`), détection `MOSS-Image 5B` (`[03]`/`[04]`), synthèse Multi-Ref RefPack zéro-collage (`denoise = 1.0`, `0 px` de découpe 2D), câble `[04]➔[15]` par défaut, parité 5D `[6562, 96]` (`[06]`/`[07]`), Station 7 Teacher–Student LoRA Migrator, Voice LoRA Studio, Générateur Civitai `.MD` en 4 étapes, Audit passe unique (`--skip-audit`) et manuels `.MD`/`.PDF` à jour.\n"
            "* **`3.10.20-PRODUCTION` / `1.5.21-PRODUCTION` [HOTFIX] (`v169` — Restauration Dialogues `<d>` & Lip-Sync sur `[12]➔[16]➔[17]➔[06]➔[07]➔[08]`, Lit BGM Fixe `-24.0 dB` & Plancher Audio `0.85` DMD Turbo)**:\n"
            "  * Passthrough transparent dans `EZ [16]` préservant la durée complète d'`EZ [02]`, préservation de l'histoire amont dans `EZ [17]`, synthèse vocale `<d>` et lip-sync H3 intacts sous BGM Suno (`sfx_speech_and_bgm_underlay`), lit cinéma constant `-24.0 dB` sans pompage dans `EZ [08]` et plancher `0.85` `turbo_audio_strength` sur les LoRAs DMD Turbo 4 étapes dans `EZ [05]`.\n"
            "* **`3.10.13-PRODUCTION` / `1.5.13-PRODUCTION` [MINOR] (`v166` — Scene Coverage `[16]`, Timeline PRO Vibe-Movie `[17]`, Re-Voicing 40 Hz Sound Pack & VRAM Dynamique)**:\n"
            "  * **Expansion Double Édition (`16` Nœuds Open-Core vs `17` Nœuds PRO)**: Ajout de **`EZ [16] Scene Coverage & Camera Angles`** (Gratuit & PRO) et de l'exclusif PRO **`EZ [17] Multitrack Timeline & Vibe-Movie Studio`** (2–4 lignes de vibe ➔ 6 pistes NLE `V1–V3 / A1–A3`, coupes J/L `0.38s`, raffineur petits visages `512x512` CIE Lab, 0 octet PRO dans Freemium).\n"
            "  * **Re-Voicing 40 Hz Sound Pack & Protection VRAM 100% Dynamique**: Lip-sync 40 Hz extrait de `[12]` Suno/Voix avec timbre remplacé par nos Sound Packs (`<Audio 1>`), horloge AV `39 + 51k`, détection live VRAM/RAM système (`8 GB–80 GB+`) et moteur `EZ [05]` HyperFlow 49→47 + hooks INT8 SwiGLU `fc2`.\n"
            "* **`3.10.7-PRODUCTION` (`v51`–`v102`)**: `negative_prompts.txt` rechargé en direct, `NAG` optionnel, parité 7 langues et pont 3D `Slot [5]`.\n"
            "* **`3.10.0-PRODUCTION` / `1.5.0-PRODUCTION` [MINOR] (`v45`)**: Upscaler temporel `SeedVR2` dans `EZ [08]` et règle `Safetensors > GGUF`.\n"
            "* **`3.9.6-PRODUCTION`–`3.9.8-PRODUCTION` (`v42`–`v44`)**: Lip-sync Joint AV 1-passe MiniMax H3 et Storyboard Paroles➔Clip Suno."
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
    ver_tag = "3.12.9-PRODUCTION"
    free_tag = "1.7.9-PRODUCTION"
    devops_tag = "5.8.13-PRODUCTION"
    disk_sv_md = ""
    for cand in candidates:
        if cand.is_file():
            raw_md = cand.read_text(encoding="utf-8", errors="replace").strip()
            if raw_md:
                all_tags = re.findall(r"(\d+\.\d+\.\d+-(?:DEV|STAGING|PRODUCTION))", raw_md)
                if len(all_tags) >= 1:
                    ver_tag = all_tags[0]
                if len(all_tags) >= 2:
                    free_tag = all_tags[1]
                if len(all_tags) >= 3:
                    devops_tag = all_tags[2]
                disk_sv_md = raw_md
                break
    code_up = str(lang or "EN").strip().upper()
    if code_up.startswith("SV"):
        if disk_sv_md:
            return (ver_tag, disk_sv_md)
        fallback_sv = (
            f"### 📜 10. VERSIONS- & UPPDATERINGSLOGG (`{ver_tag}` | Freemium `{free_tag}` | IDP `{devops_tag}`)\n"
            f"* **`{ver_tag}` / `{free_tag}` [MINOR/HOTFIX] (`v200`–`v206`)**: 0-hopps **`🔗 Direkt I2V (Krea-2 Bypass Mode 4)`** (`seamless_i2v_direct`) för exakt sista-bild-till-första-bild-överlämning mellan scener, live sista-ruta-tumnagel + metodbricka på Scen 2+, **Slot-1 Karaktärslås** (automatisk Face-ID-injektion i `slot2_person_image` på Hard Cut / Krea-2 I2I även när RefPack är laddat), 1-klicks **`🧬 Build Pack A (Slot 1)`**, valfri `cinematrix_bus` Slot-1-fallback på `EZ [15]`, per-scen **Dubbel-RefPack (`Pack A` + `Pack B`)** & **6 klickbara roll-brytare (`Char/Outfit/Loc/Item/Style/Voice`)** med automatisk `Outfit = AV` vid avklädda/klädbytesscener, hierarkisk Filmmanus-Sequencer (`Scene N:` + `[Shot K]`, `M×5s`, `✨ DEDUP`, `[14]` Video ON/OFF-vakt), Multi-Prompt 3-fas VRAM-batching & Hot Local VLM Cache (`v200`), 100 % RefPack Nollläckage vid Bypass (`v202`), Seed `control after generate`-persistens & självläkning (`v205`), Station 7 SafeTensors metadata-/prompt-extraktion samt native `BF16` + ComfyUI eager `situ` GPU-träning för `MOSS-Image` (`v201`–`v202`).\n"
            "* **`3.12.16-PRODUCTION` / `1.7.16-PRODUCTION` [HOTFIX] (`v177`–`v179`)**: Selektiva RefPack Slot-Brytare i `EZ [13]` (`h3_refpack_use_character/outfit/location/item/style/voice` + `h3_refpack_disabled_slots` synkade över RGB-hydrering `[02]`/`[04]` och 5D latent-/röstkonditionering `[06]`/`[07]`), förlustfri H3 Reference-Token KV & Conditioning Projection Cache i `EZ [07]` (`token_refiner`, `condition_proj` & `blocks[0].attn.qkv_proj` enbart över aktiva brusiga rader med $O(1)$ `decay_3stage`-sentinel), äkta 8-stegs Block-0 (`FBCache`) Early-Exit i `Auto (Safe Joint-AV Turbo)` med 40 Hz läppsynksskydd, exakt `sigma_cur / sigma_prev` Flow-Matching-hastighetsskalning samt 7-probers 5D Tensor & Routing Smoke-Gate (`<1s`).\n"
            "* **`3.12.9-PRODUCTION` / `1.7.9-PRODUCTION` [HOTFIX] (`v170`–`v176`)**: Lokal `ACE-Step 1.5 Turbo`-musikgenerering i `EZ [12]` + `AUDIO`-routing i `EZ [10]`, strikt modalitetsgräns mellan H3 Voice-Pack LoRAs i `EZ [05]` (`Audio 0.85–1.00 / Video 0.00`) och `acestep_lora_name` i `EZ [12]`, `MOSS-Image 5B` auto-detektion (`[03]`/`[04]`), Zero-Collage `denoise = 1.0` Multi-Ref RefPack-syntes (`0 px` 2D-inklistring, noll `noise_mask`-skarv), standardkoppling `EZ [04].keyframe_image ➔ EZ [15].character_1`, 5D udda-dimensionspadding (`65➔66`) till `PackedLayout` `[6562, 96]` (`[06]`/`[07]`), 7-stations Model Foundry (Station 7 Teacher–Student LoRA Migrator, Voice LoRA Studio, 4-stegs Civitai `.MD`-generator, 1-klicks GitHub `.ZIP`-uppladdning, enkörnings-audit `--skip-audit`) samt fullt synkade `.MD`/`.PDF`-manualer.\n"
            "* **`3.10.20-PRODUCTION` / `1.5.21-PRODUCTION` [HOTFIX] (`v169`)**: Återställd talad `<d>`-dialog & läppsynk genom hela `[12]➔[16]➔[17]➔[06]➔[07]➔[08]`-kedjan (transparent `EZ [16]`-passthrough med bevarad `EZ [02]`-längd, skydd mot att `EZ [17]` skriver över uppströms-story, frigjord H3 Audio DiT-talsyntes under BGM-underlay, fast `-24.0 dB` biobädd i `EZ [08]` utan 80 ms pumpning samt `0.85` `turbo_audio_strength`-golv för 4-stegs DMD/DMAD Turbo-LoRAs i `EZ [05]`).\n"
            "* **`3.10.13-PRODUCTION` / `1.5.13-PRODUCTION` [MINOR] (`v166`)**: Fristående `EZ [16] Scene Coverage & Camera Angles` (16-nods Freemium & PRO), PRO-exklusiva `EZ [17] Multitrack Timeline & Vibe-Movie Studio` (6-spårs NLE + Vibe-to-Movie Auto-Scripting, mappskannad `lead_audio_lora` & Revibe-presets, 0 byte PRO-kod i Freemium), 40 Hz Sound Pack Lip-Sync Re-Voicing (`<Audio 1>` + `39 + 51k` AV-klocka), `sfx_speech_and_bgm_underlay` med sömlös `0.75s` cosinus-crossfade BGM-loop på fast `-24.0 dB` biobädd (`bgm_underlay_volume_db`, noll pumpning) under H3-tal & synkroniserad video/ljud fade-out, `somber_anti_laugh_guard` + flerspråkig citatdetektor, 100 % dynamisk systemberoende VRAM/RAM-säkring (`8 GB–80 GB+`) samt `EZ [05]` HyperFlow 49→47 auto-remap & INT8 SwiGLU `fc2`-hooks.\n"
            "* **`3.10.0-PRODUCTION` / `1.5.0-PRODUCTION` [MINOR] (`v45`)**: Äkta `SeedVR2` Temporal Video Diffusion Upscaler (`4n+1` 3D Causal Video VAE före `RIFE`) i `EZ [08]`, hårdvaruoptimal auto-nedladdning + strikt `Safetensors > GGUF`-lag i `EZ [10]`/`[08]`, samt suverän `EZ [01]` `T2I` vs `I2I/I2V`-auktoritet & Suno MV-referensskydd (`[01]`, `[12]`, `[13]`).\n"
            "* **`3.9.8-PRODUCTION` / `1.4.8-PRODUCTION` [HOTFIX] (`v44`)**: Återställd MiniMax H3 Joint AV Lip-Sync & Faslåsning för sång, tal (`Spoken_Word`) och Slot-5 video-ljud — obruten 1-pass sampling, noll syntetisk `vis_cpu`-rektangel och naturlig munvila i tystnad.\n"
            "* **`3.9.6-PRODUCTION`–`3.9.7-PRODUCTION` (`v42`–`v43`)**: Suno Låttext-till-Musikvideo-Prompt (`🎬 Skapa MV-Prompt ➔ [02]`, `Story-MV` vs `Scen-MV`) samt synkade 10-kapitels manualer."
        )
        return (ver_tag, fallback_sv)
    return (ver_tag, _build_localized_changelog_markdown(code_up, ver_tag, free_tag, devops_tag))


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
