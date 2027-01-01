# 📜 EZ Cinematrix Studio — Officiell Versions- & Uppdateringslogg (CHANGELOG)

- **Aktiv PRO / Core-Version:** `3.10.26-PRODUCTION`
- **Aktiv Freemium Open-Core-Version:** `1.5.23-PRODUCTION`
- **Byggd med EZ Studio DevOps IDP:** `5.7.27-PRODUCTION`
- **Versionsstandard:** `[Major].[Minor].[Hotfix]-[Environment]`
- **Senast uppdaterad (UTC):** `2027-01-01T00:53:25Z`

---

## 🧭 Regler för Versionsnumrering (`[Major].[Minor].[Hotfix]-[Environment]`)

| Nivå | Mönster | När nivån ökas |
| :--- | :--- | :--- |
| **`MAJOR`** | `[X+1].0.0-[ENV]` | Större arkitekturskifte, ny plattformsgeneration eller brytande API-/workflow-ändring. |
| **`MINOR`** | `[X].[Y+1].0-[ENV]` | Nya funktioner, nya portaler/moduler, nya modell-autopiloter (100 % bakåtkompatibla). |
| **`HOTFIX`** | `[X].[Y].[Z+1]-[ENV]` | Kirurgiska buggfixar, tråd-/VRAM-skydd, AST-/sanitizer-fixar och UI-kalibrering. |
| **`Environment`** | `-DEV` / `-STAGING` / `-PRODUCTION` | Anger om releasen körs i intern utvecklingsbädd (`DEV`), verifieringsbädd (`STAGING`) eller skarp drift (`PRODUCTION`). |

---

## 🗂️ Kronologisk Patch- & Versionshistorik (Nyast Överst)

### 🛰️ DevOps `5.7.27-PRODUCTION` + Cinematrix `3.10.26-PRODUCTION` *(Freemium: `1.5.23-PRODUCTION`)* — [HOTFIX] (2027-01-01)
**Sammanfattning:** Smart Guld-verifiering: Auto-patch för DevOps IDP + EZ Cinematrix (PRO & Freemium)
**Berörda moduler:** `EZ Studio DevOps IDP`, `EZ Cinematrix PRO & Freemium`

**Genomförda åtgärder:**
- Detekterade verifierade kodändringar i både DevOps (a613fcb3cb) och EZ Cinematrix (6d0eb892ce).
- Ökade DevOps-, PRO- och Freemium-versionsnummer automatiskt vid 100% Guld-verifiering.
- Verifieringsnotering: Approved via EZ Studio CI/CD after 100% GOLD & unit test verification.

---

### 🛡️ Cinematrix PRO `3.10.25-PRODUCTION` *(PRO-only)* — [HOTFIX] (2026-12-27)
**Sammanfattning:** EZ Cinematrix PRO — Native/V3 Armored Release Build
**Berörda moduler:** `EZ_BACKEND/ez_build_pro_native_armor.py`

**Genomförda åtgärder:**
- Byggde ny armerad EZ Cinematrix PRO-release (Native .pyd=PÅ, V3 Server-Key=PÅ).

---

### 🛡️ Cinematrix PRO `3.10.24-PRODUCTION` *(PRO-only)* — [HOTFIX] (2026-12-27)
**Sammanfattning:** EZ Cinematrix PRO — Native/V3 Armored Release Build
**Berörda moduler:** `EZ_BACKEND/ez_build_pro_native_armor.py`

**Genomförda åtgärder:**
- Byggde ny armerad EZ Cinematrix PRO-release (Native .pyd=PÅ, V3 Server-Key=PÅ).

---

### 🛡️ Cinematrix PRO `3.10.23-PRODUCTION` *(PRO-only)* — [HOTFIX] (2026-12-27)
**Sammanfattning:** EZ Cinematrix PRO — Native/V3 Armored Release Build
**Berörda moduler:** `EZ_BACKEND/ez_build_pro_native_armor.py`

**Genomförda åtgärder:**
- Byggde ny armerad EZ Cinematrix PRO-release (Native .pyd=PÅ, V3 Server-Key=PÅ).

---

### 🛡️ Cinematrix PRO `3.10.22-PRODUCTION` *(PRO-only)* — [HOTFIX] (2026-12-27)
**Sammanfattning:** EZ Cinematrix PRO — Native/V3 Armored Release Build
**Berörda moduler:** `EZ_BACKEND/ez_build_pro_native_armor.py`

**Genomförda åtgärder:**
- Byggde ny armerad EZ Cinematrix PRO-release (Native .pyd=PÅ, V3 Server-Key=PÅ).

---

### 🚀 `3.10.21-PRODUCTION` *(Freemium Open-Core: `1.5.22-PRODUCTION`)* — [HOTFIX] (2026-12-27)
**Sammanfattning:** Smart Guld-verifiering: Auto-patch för EZ Cinematrix (PRO & Freemium)
**Berörda moduler:** `EZ Cinematrix PRO & Freemium`

**Genomförda åtgärder:**
- Detekterade verifierade kodändringar i EZ Cinematrix-kärnan (eb64ba3516).
- Ökade PRO- och Freemium-versionsnummer automatiskt vid 100% Guld-verifiering (DevOps oförändrad).
- Verifieringsnotering: Approved via EZ Studio CI/CD after 100% GOLD & unit test verification.

---

### 🚀 `3.10.20-PRODUCTION` *(Freemium Open-Core: `1.5.21-PRODUCTION`)* — [HOTFIX] (2026-12-23)
**Sammanfattning:** Smart Guld-verifiering: Auto-patch för EZ Cinematrix (PRO & Freemium)
**Berörda moduler:** `EZ Cinematrix PRO & Freemium`

**Genomförda åtgärder:**
- Detekterade verifierade kodändringar i EZ Cinematrix-kärnan (8e0f43867b).
- Ökade PRO- och Freemium-versionsnummer automatiskt vid 100% Guld-verifiering (DevOps oförändrad).
- Verifieringsnotering: Approved via EZ Studio CI/CD after 100% GOLD & unit test verification.

---

### 🛰️ DevOps `5.7.22-PRODUCTION` + Cinematrix `3.10.19-PRODUCTION` *(Freemium: `1.5.20-PRODUCTION`)* — [HOTFIX] (2026-12-18)
**Sammanfattning:** Smart Guld-verifiering: Auto-patch för DevOps IDP + EZ Cinematrix (PRO & Freemium)
**Berörda moduler:** `EZ Studio DevOps IDP`, `EZ Cinematrix PRO & Freemium`

**Genomförda åtgärder:**
- Detekterade verifierade kodändringar i både DevOps (5b7e66d408) och EZ Cinematrix (d708530f2e).
- Ökade DevOps-, PRO- och Freemium-versionsnummer automatiskt vid 100% Guld-verifiering.
- Verifieringsnotering: Approved via EZ Studio CI/CD after 100% GOLD & unit test verification.

---

### 🚀 `3.10.18-PRODUCTION` *(Freemium Open-Core: `1.5.19-PRODUCTION`)* — [HOTFIX] (2026-12-13)
**Sammanfattning:** Smart Guld-verifiering: Auto-patch för EZ Cinematrix (PRO & Freemium)
**Berörda moduler:** `EZ Cinematrix PRO & Freemium`

**Genomförda åtgärder:**
- Detekterade verifierade kodändringar i EZ Cinematrix-kärnan (77a59f9beb).
- Ökade PRO- och Freemium-versionsnummer automatiskt vid 100% Guld-verifiering (DevOps oförändrad).
- Verifieringsnotering: Approved via EZ Studio CI/CD after 100% GOLD & unit test verification.

---

### 🛰️ DevOps `5.7.21-PRODUCTION` + Cinematrix `3.10.18-PRODUCTION` *(Freemium: `1.5.18-PRODUCTION`)* — [HOTFIX] (2026-12-12)
**Sammanfattning:** Smart Guld-verifiering: Auto-patch för DevOps IDP + EZ Cinematrix (PRO & Freemium)
**Berörda moduler:** `EZ Studio DevOps IDP`, `EZ Cinematrix PRO & Freemium`

**Genomförda åtgärder:**
- Detekterade verifierade kodändringar i både DevOps (10011120a3) och EZ Cinematrix (77a59f9beb).
- Ökade DevOps-, PRO- och Freemium-versionsnummer automatiskt vid 100% Guld-verifiering.
- Verifieringsnotering: Approved via EZ Studio CI/CD after 100% GOLD & unit test verification.

---

### 🚀 `3.10.17-PRODUCTION` *(Freemium Open-Core: `1.5.17-PRODUCTION`)* — [HOTFIX] (2026-12-12)
**Sammanfattning:** Smart Guld-verifiering: Auto-patch för EZ Cinematrix (PRO & Freemium)
**Berörda moduler:** `EZ Cinematrix PRO & Freemium`

**Genomförda åtgärder:**
- Detekterade verifierade kodändringar i EZ Cinematrix-kärnan (4b0133cdbe).
- Ökade PRO- och Freemium-versionsnummer automatiskt vid 100% Guld-verifiering (DevOps oförändrad).
- Verifieringsnotering: Approved via EZ Studio CI/CD after 100% GOLD & unit test verification.

---

### 🛰️ DevOps `5.7.19-PRODUCTION` + Cinematrix `3.10.16-PRODUCTION` *(Freemium: `1.5.16-PRODUCTION`)* — [HOTFIX] (2026-12-10)
**Sammanfattning:** Smart Guld-verifiering: Auto-patch för DevOps IDP + EZ Cinematrix (PRO & Freemium)
**Berörda moduler:** `EZ Studio DevOps IDP`, `EZ Cinematrix PRO & Freemium`

**Genomförda åtgärder:**
- Detekterade verifierade kodändringar i både DevOps (7236884ec2) och EZ Cinematrix (eea437fbc0).
- Ökade DevOps-, PRO- och Freemium-versionsnummer automatiskt vid 100% Guld-verifiering.
- Verifieringsnotering: Approved via EZ Studio CI/CD after 100% GOLD & unit test verification.

---

### 🛰️ DevOps `5.7.18-PRODUCTION` + Cinematrix `3.10.15-PRODUCTION` *(Freemium: `1.5.15-PRODUCTION`)* — [HOTFIX] (2026-12-10)
**Sammanfattning:** Smart Guld-verifiering: Auto-patch för DevOps IDP + EZ Cinematrix (PRO & Freemium)
**Berörda moduler:** `EZ Studio DevOps IDP`, `EZ Cinematrix PRO & Freemium`

**Genomförda åtgärder:**
- Detekterade verifierade kodändringar i både DevOps (1e58385a12) och EZ Cinematrix (ed5f68d219).
- Ökade DevOps-, PRO- och Freemium-versionsnummer automatiskt vid 100% Guld-verifiering.
- Verifieringsnotering: Approved via EZ Studio CI/CD after 100% GOLD & unit test verification.

---

### 🛰️ DevOps `5.7.17-PRODUCTION` + Cinematrix `3.10.14-PRODUCTION` *(Freemium: `1.5.14-PRODUCTION`)* — [HOTFIX] (2026-12-10)
**Sammanfattning:** Smart Guld-verifiering: Auto-patch för DevOps IDP + EZ Cinematrix (PRO & Freemium)
**Berörda moduler:** `EZ Studio DevOps IDP`, `EZ Cinematrix PRO & Freemium`

**Genomförda åtgärder:**
- Detekterade verifierade kodändringar i både DevOps (70e28c5d0a) och EZ Cinematrix (7b11244e46).
- Ökade DevOps-, PRO- och Freemium-versionsnummer automatiskt vid 100% Guld-verifiering.
- Verifieringsnotering: Approved via EZ Studio CI/CD after 100% GOLD & unit test verification.

---

### 🛰️ DevOps `5.7.16-PRODUCTION` + Cinematrix `3.10.13-PRODUCTION` *(Freemium: `1.5.13-PRODUCTION`)* — [HOTFIX] (2026-12-09)
**Sammanfattning:** Smart Guld-verifiering: Auto-patch för DevOps IDP + EZ Cinematrix (PRO & Freemium)
**Berörda moduler:** `EZ Studio DevOps IDP`, `EZ Cinematrix PRO & Freemium`

**Genomförda åtgärder:**
- Detekterade verifierade kodändringar i både DevOps (60faf30404) och EZ Cinematrix (9e0fc667b9).
- Ökade DevOps-, PRO- och Freemium-versionsnummer automatiskt vid 100% Guld-verifiering.

---

### 🛰️ DevOps `5.7.15-PRODUCTION` + Cinematrix `3.10.12-PRODUCTION` *(Freemium: `1.5.12-PRODUCTION`)* — [HOTFIX] (2026-12-08)
**Sammanfattning:** Smart Guld-verifiering: Auto-patch för DevOps IDP + EZ Cinematrix (PRO & Freemium)
**Berörda moduler:** `EZ Studio DevOps IDP`, `EZ Cinematrix PRO & Freemium`

**Genomförda åtgärder:**
- Detekterade verifierade kodändringar i både DevOps (d5746ef7b3) och EZ Cinematrix (c7b46e4696).
- Ökade DevOps-, PRO- och Freemium-versionsnummer automatiskt vid 100% Guld-verifiering.

---

### 🚀 `3.10.11-PRODUCTION` *(Freemium Open-Core: `1.5.11-PRODUCTION`)* — [HOTFIX] (2026-12-08)
**Sammanfattning:** Smart Guld-verifiering: Auto-patch för EZ Cinematrix (PRO & Freemium)
**Berörda moduler:** `EZ Cinematrix PRO & Freemium`

**Genomförda åtgärder:**
- Detekterade verifierade kodändringar i EZ Cinematrix-kärnan (994ad45add).
- Ökade PRO- och Freemium-versionsnummer automatiskt vid 100% Guld-verifiering (DevOps oförändrad).
- Verifieringsnotering: Approved via EZ Studio CI/CD after 100% GOLD & unit test verification.

---

### 🚀 `3.10.10-PRODUCTION` *(Freemium Open-Core: `1.5.10-PRODUCTION`)* — [HOTFIX] (2026-12-08)
**Sammanfattning:** Smart Guld-verifiering: Auto-patch för EZ Cinematrix (PRO & Freemium)
**Berörda moduler:** `EZ Cinematrix PRO & Freemium`

**Genomförda åtgärder:**
- Detekterade verifierade kodändringar i EZ Cinematrix-kärnan (efd10b84ce).
- Ökade PRO- och Freemium-versionsnummer automatiskt vid 100% Guld-verifiering (DevOps oförändrad).

---

### 🚀 `3.10.9-PRODUCTION` *(Freemium Open-Core: `1.5.9-PRODUCTION`)* — [HOTFIX] (2026-12-08)
**Sammanfattning:** HOTFIX - Version fix
**Berörda moduler:** `EZ Cinematrix Core Suite`

**Genomförda åtgärder:**
- Fixed version numbers

---

### 🚀 `3.10.8-PRODUCTION` *(Freemium Open-Core: `1.5.8-PRODUCTION`)* — [HOTFIX] (2026-12-08)
**Sammanfattning:** Smart Guld-verifiering: Auto-patch för EZ Cinematrix (PRO & Freemium)
**Berörda moduler:** `EZ Cinematrix PRO & Freemium`

**Genomförda åtgärder:**
- Detekterade verifierade kodändringar i EZ Cinematrix-kärnan (4986ff5580).
- Ökade PRO- och Freemium-versionsnummer automatiskt vid 100% Guld-verifiering (DevOps oförändrad).
- Verifieringsnotering: Approved via EZ Studio CI/CD after 100% GOLD & unit test verification.

---

### 🛰️ DevOps `5.7.11-PRODUCTION` + Cinematrix `3.10.7-PRODUCTION` *(Freemium: `1.5.7-PRODUCTION`)* — [HOTFIX] (2026-11-22)
**Sammanfattning:** v61 NQL Studio Renaming & Trigger-Free Always-On (0-Token) Karaktärs-LoRA i Station 1, Station 2 & Cinematrix
**Berörda moduler:** `EZ_DEV_PORTAL/ez_model_foundry_module.py`, `EZ_BACKEND/ez_model_foundry_engine.py`, `EZ_BACKEND/ez_sovereign_gpu_trainer.py`, `EZ_BACKEND/Templates/Master_Pool/CORE_ENGINES/engine_ez_03_cinematrix_image_lora_splitter.py`, `EZ_BACKEND/Templates/Master_Pool/INTERFACE_ADAPTERS/adapter_ez_03_cinematrix_image_lora_splitter.py`, `EZ_BACKEND/Templates/Master_Pool/CORE_ENGINES/engine_ez_05_cinematrix_video_lora_stack.py`

**Genomförda åtgärder:**
- NQL Sovereign Branding: Ersatte samtliga kvarvarande externa studioreferenser i Model Foundry UI, motor-arkitektur och bakgrundslägen med NQL (Nordic Quantum Labs).
- Foundry Station 1 & Station 2 Trigger-Free Always-On: Lade till synkroniserad kryssruta '⚡ Trigger-Free Always-On (0-Token)' i både Station 1 och Station 2 som skapar rena 0-token pose/vinkel-captions (.txt), sanerar eventuella äldre trigger-prefix vid träning, genererar trigger-fri epok-preview samt stämplar ez_trigger_free_always_on='true' och ez_lora_role='character' i .safetensors-headern.
- EZ [03], Adapter [03] & EZ [05]: Lade till explicit stöd för ez_trigger_free_always_on-headern så 0-token Karaktärs-LoRAs behåller 100% styrka och primär PRISM-plats utan att injicera några trigger-ord, samtidigt som samma LoRA fungerar trigger-fritt i alla standardnoder i ComfyUI.

---

### 🛰️ DevOps `5.7.10-PRODUCTION` + Cinematrix `3.10.6-PRODUCTION` *(Freemium: `1.5.6-PRODUCTION`)* — [HOTFIX] (2026-11-22)
**Sammanfattning:** v60 Slot [5] Referensvideo Ljuddisciplin & Äkta MiniMax-H3 SFX-Isolering utan Extra UI-Reglage
**Berörda moduler:** `EZ_BACKEND/Templates/Master_Pool/CORE_ENGINES/engine_ez_13_cinematrix_omni_reference_loader.py`, `EZ_BACKEND/Templates/Master_Pool/INTERFACE_ADAPTERS/adapter_ez_02_cinematrix_qwenvl_timeline.py`, `EZ_BACKEND/Templates/Master_Pool/INTERFACE_ADAPTERS/adapter_ez_06_cinematrix_video_director.py`, `EZ_BACKEND/Templates/Master_Pool/CORE_ENGINES/engine_ez_07_cinematrix_joint_av_sampler.py`, `EZ_BACKEND/Templates/Master_Pool/INTERFACE_ADAPTERS/adapter_ez_08_cinematrix_cinema_vault.py`

**Genomförda åtgärder:**
- EZ [13]: Blockerade ljudextraktion och rensade stale reference_video_audio ur cinematrix_bus i VLM_Action_And_Event_To_Prompt_Only samt First_Video_Frame_Only, och begränsade audio/dialogue-direktivet till vokalt fokusläge.
- Adapter [02] & Adapter [06]: Stoppade referensvideons inbäddade mp4-ljud från att kapa SFX Only / Instrumental BGM till bgm_with_vocals när Suno är avstängt; Slot [5]-ljud aktiveras nu strikt vid explicit vokal-/dialogval (Facial_And_Vocal_Micro_Articulation, SFX + Speech, BGM + Vocals, Expressive Vocal eller direktkopplad reference_video_audio).
- EZ [07] & Adapter [08]: Införde explicit_ref_audio_authorized försvarsgrind så MiniMax-H3 genererar och muxar 100% äkta egna SFX vid SFX Only, samtidigt som auktoriserad referensdialog bevarar ren sfx_and_speech utan påtvingad musik.

---

### 🛰️ DevOps `5.7.9-PRODUCTION` + Cinematrix `3.10.5-PRODUCTION` *(Freemium: `1.5.5-PRODUCTION`)* — [HOTFIX] (2026-11-22)
**Sammanfattning:** v59 Universell 180°/360° Rygg-/Vändnings-Upplåsning & Komplett 5-Punkts Karaktärs-LoRA Symmetri
**Berörda moduler:** `EZ_BACKEND/Templates/Master_Pool/CORE_ENGINES/engine_ez_02_cinematrix_qwenvl_timeline.py`, `EZ_BACKEND/Templates/Master_Pool/CORE_ENGINES/engine_ez_03_cinematrix_image_lora_splitter.py`, `EZ_BACKEND/Templates/Master_Pool/INTERFACE_ADAPTERS/adapter_ez_03_cinematrix_image_lora_splitter.py`, `EZ_BACKEND/Templates/Master_Pool/CORE_ENGINES/engine_ez_05_cinematrix_video_lora_stack.py`, `EZ_BACKEND/Templates/Master_Pool/CORE_ENGINES/engine_ez_06_cinematrix_video_director.py`, `EZ_BACKEND/Templates/Master_Pool/CORE_ENGINES/engine_ez_07_cinematrix_joint_av_sampler.py`, `EZ_BACKEND/ez_model_foundry_engine.py`, `EZ_BACKEND/ez_sovereign_gpu_trainer.py`

**Genomförda åtgärder:**
- EZ [02] & EZ [06] Universell 180°/360° Vändnings- & Rygg-Upplåsning: Låste upp prompterade och Slot [5]-drivna vändningar/snurrar/ryggvyer (EN+SV) i sång-, tal-, kamera- och SFX-lägen, växlade frontala ansikts-/läppsynkslås till 3D frisyr-/silhuettkontinuitet på ryggfönster samt behöll skyddet mot oombedda VLM-hallucinationer.
- EZ [03], Adapter [03] & EZ [05] Karaktärs-LoRA Auktoritet: Införde SafeTensors Header-First trigger-extraktion med automatisk prompt-injektion, 100% styrkelås (undantagen från 0.55x/0.65x stil-nedskalning och max_vis_budget), primär PRISM-basordning samt [EZ-05-IMAGE-LORA-SHIELD] mot 2D Bild-LoRAs i Video-stacken.
- EZ [07] & Foundry Station 1/2: Kopplade in aktiv pro_focus_seam_active HF-/kroma-låsning på frontala fönster med automatisk prev_anchor-växling vid ryggvy/poseskifte, uppgraderade Pose #12 till äkta 180° ryggvy och Pose #15 till sittande helkropp i Station 1 samt stämplade ez_lora_role i Station 2.

---

### 🛰️ DevOps `5.7.8-PRODUCTION` + Cinematrix `3.10.4-PRODUCTION` *(Freemium: `1.5.4-PRODUCTION`)* — [HOTFIX] (2026-11-21)
**Sammanfattning:** v58 Station 2 Diffusers-5D VAE-Remapper, Exakt 48/128-Kanals H3 RGB-Matris, 6-Fönsters Vitbalans/Skärpelås & Inline [Shot N] Tidslinjeskydd
**Berörda moduler:** `EZ_BACKEND/ez_sovereign_gpu_trainer.py`, `EZ_BACKEND/ez_model_foundry_engine.py`, `EZ_DEV_PORTAL/ez_model_foundry_module.py`, `EZ_BACKEND/Templates/Master_Pool/CORE_ENGINES/engine_ez_02_cinematrix_qwenvl_timeline.py`, `EZ_BACKEND/Templates/Master_Pool/CORE_ENGINES/engine_ez_06_cinematrix_video_director.py`, `EZ_BACKEND/Templates/Master_Pool/CORE_ENGINES/engine_ez_07_cinematrix_joint_av_sampler.py`

**Genomförda åtgärder:**
- Station 2 Resilient VAE-Laddare & Diffusers-5D Remapper: Åtgärdade 'size mismatch for encoder.conv_in.weight: [96, 3, 3, 3, 3] vs [128, 3, 3, 3]' genom Header-First rangordning av ComfyUI-native VAE-filer, automatisk nyckelkonvertering Diffusers-5D -> ComfyUI WanVAE i _instantiate_single_comfy_vae, fallback-kedja i _load_trainer_vae_resilient samt Companion VAE-väljare i Station 2.
- EZ [07] Exakt 48/128-Kanals H3 RGB-Matris & 6-Fönsters Färg-/Skärpelås: Införde kalibrerade 48x3 och 128x3 RGB-projektionsmatriser med global variansskalning (0 MB VRAM, <0.5 ms CPU) för MINIPYAV LIVE, separerad Y/Chroma Frame-0 vitbalans (68% chroma-lås) + 0.96-1.18x HF linjeskärpa mot gröngul urblekning samt pixelbaserat pose-divergensskydd mot 00:08 arm-snapback.
- EZ [02] & EZ [06] Ren Shot-Kompilering: Blockerade inline '[Shot N]' mitt i meningar från att klyva rubriker och tömma [Shot 6], filtrerade bort statiska klädlås ur carryover-prefixet samt skrubbade motsägelsefulla garderobslås i [Constraints] vid plaggskiften.

---

### 🛰️ DevOps `5.7.7-PRODUCTION` + Cinematrix `3.10.3-PRODUCTION` *(Freemium: `1.5.3-PRODUCTION`)* — [HOTFIX] (2026-11-21)
**Sammanfattning:** v57 Universell Slot [5] Prompt-Fusion, Förskjuten Pose-Brygga & REF2VA Fönster-Handoff
**Berörda moduler:** `EZ_BACKEND/Templates/Master_Pool/CORE_ENGINES/engine_ez_13_cinematrix_omni_reference_loader.py`, `EZ_BACKEND/Templates/Master_Pool/CORE_ENGINES/engine_ez_02_cinematrix_qwenvl_timeline.py`, `EZ_BACKEND/Templates/Master_Pool/CORE_ENGINES/engine_ez_06_cinematrix_video_director.py`, `EZ_BACKEND/Templates/Master_Pool/CORE_ENGINES/engine_ez_07_cinematrix_joint_av_sampler.py`

**Genomförda åtgärder:**
- EZ [13]: Uppgraderade Slot [5] kontaktkartan till 448px tonbevarande akromatisk luminans (92% gråskaledjup + 8% Sobel-kontur, strikt R==G==B) samt adderade RCNN 17-leds skelett-divergens så porträttstående Slot [1] mot sittande/liggande Slot [5] detekteras med 0% hårdkodning.
- EZ [02]: Universell sammansmältning av användarprompt + Slot [5] (Prompt-Only, Hybrid & Video-Ref) med stöd för förskjuten aktivering (slot5_timeline_entry_sec), automatisk pose-brygga från <Picture 1>, sanering av hallucinerade trägolv/mattor ur Pass A, borttagning av klinisk ortopedjargong samt predikat-snitt av dubblerade karaktärspreamblar.
- EZ [06] & EZ [07]: Låste upp rullande REF2VA-fönsterkodning (handoff_shifted=True för t_start>=1), blockerade återinjektion av inaktuell Frame-0 (master_kf_in) efter pose-/klädskifte samt lade till normaliserad 24/48/96/128-kanals RGB-projektion i MiniPyAV Live-preview.

---

### 🛰️ DevOps `5.7.2-PRODUCTION` + Cinematrix `3.10.2-PRODUCTION` *(Freemium: `1.5.2-PRODUCTION`)* — [HOTFIX] (2026-11-21)
**Sammanfattning:** v52 Forensic Patch: Slot[5] B1-Isolering, Suno Karaktärsbevarande, 2.0s Sub-Window Trigger, Undress-Rescue & Carryover-Grammatik
**Berörda moduler:** `engine_ez_02_cinematrix_qwenvl_timeline.py`, `adapter_ez_02_cinematrix_qwenvl_timeline.py`, `engine_ez_06_cinematrix_video_director.py`, `engine_ez_07_cinematrix_joint_av_sampler.py`

**Genomförda åtgärder:**
- EZ [02] Block 1 Isolering & Suno-Skydd: Blockerade Slot [5] Pass A ([Initial_Body_Geometry]) från att läcka in i BLOCK 1 och Visual anchor from <Picture 1>:, samt skalade bort kompilator-/Suno-prefix före sekventiell posering så explicit karaktärsidentitet (t.ex. röda glasögon, hårrosett, ingefärshår) bevaras 100 %.
- EZ [02] & EZ [06] Sub-Window Slot [5] Trigger & De-Eskalering: Kalibrerade slot5_timeline_entry_sec (t.ex. 2.0s på 10s/3-shots) till korrekt mål-shot ([Shot 2]), eliminerade dubbel Initial_Body_Geometry-injektion och dämpade falska ryck-/chockverb vid lugn avklädning/ryggläge.
- EZ [02] & EZ [06] Undress-Rescue & Plural Plagglås: Räddade samordnade kommasatser (slowly takes off her underwear and lays down on her back) kronologiskt till [Shot 2] före ryggläge i [Shot 3], rättade underware/lay down-stavfel och låste upp plurala plagglås i [Constraints].
- EZ [02] Carryover-Grammatik & Suno Non-Diegetic BPM: Prioriterade sista subjekthandlingsmening framför rena skugg-/ljusmeningar i _extract_shot_carryover_state (gemener vid as her/the protagonist) och propagerade aktiv Suno BPM/genre till [Non-Diegetic Music].
- EZ [07] Turbo Step-0 Negative CFG Anchor: Aktiverade Step-0 negativt CFG-ankare (1.85) + destillerad fortsättning (1.05) vid aktiv Turbo-LoRA upp till cfg <= 1.25.

---

### 🛰️ DevOps `5.7.1-PRODUCTION` + Cinematrix `3.10.1-PRODUCTION` *(Freemium: `1.5.1-PRODUCTION`)* — [HOTFIX] (2026-11-20)
**Sammanfattning:** v51 Forensic Hotfix — EZ [13] Native Portrait & Mirror Symmetry, REF2VA UNet Guard, Idempotent Vocal Deconflict, VLM Refusal/Crowd Scrubbing & Zero-Bleed MoCap Gate
**Berörda moduler:** `engine_ez_13_cinematrix_omni_reference_loader.py`, `adapter_ez_02_cinematrix_qwenvl_timeline.py`, `engine_ez_02_cinematrix_qwenvl_timeline.py`, `adapter_ez_06_cinematrix_video_director.py`, `engine_ez_06_cinematrix_video_director.py`, `engine_ez_07_cinematrix_joint_av_sampler.py`, `engine_ez_11_cinematrix_studio_note.py`

**Genomförda åtgärder:**
- EZ [13]: Synkade slot5_timeline_entry_sec över alla speglar/ZIP-paket samt bevarade Slot 1:s nativa porträttformat (t.ex. 736x1024) när EZ [01] ej äger källbild.
- EZ [06]/[07]: Införde _is_true_ref2va_video_model UNet-vakt som automatiskt faller tillbaka från REF2VA till I2VA när video_unet_ref2va pekar på Same as Primary (fl2va).
- EZ [02]/[06]/[07]: Gjorde _deconflict_vocal_negative_prompt idempotent, rensade obeställd ambient crowd noise, synkade [12] Rhythm_And_Dance med [02] och aktiverade Steg-0 early_guard_cfg (1.85) med låst Suno-ljudlatent.
- EZ [02]/[06]: Sanerade Qwen3-VL RLHF-vägransfraser (hands toward chest / no posture changes / no movement yet), lyfte utelämnade hållningsskiften till början av [Shot k] och rensade statisk tripod-prosa på framing-follow-fönster.
- EZ [06]/[07]: Införde strikt nollgolv (fg_gate == 0.0 utanför karaktären) och förgrundsmaskad medelvärdescentrering i Latent_3DVAE_Motion_Capture för 0% bakgrundsläckage.

---

### 🛰️ DevOps `5.7.0-PRODUCTION` + Cinematrix `3.10.0-PRODUCTION` *(Freemium: `1.5.0-PRODUCTION`)* — [MINOR] (2026-11-19)
**Sammanfattning:** v45–v49 SeedVR2 Upscaler [08], Safetensors > GGUF [10], Suverän [01] Auktoritet samt Slot [5] Blind Event-to-Prompt, Timed Entry, 3D Pose-Bridge & Tips & Tricks [11/13]
**Berörda moduler:** `engine_ez_13_cinematrix_omni_reference_loader.py`, `ez_master_ez_13_cinematrix_omni_reference_loader.py`, `engine_ez_02_cinematrix_qwenvl_timeline.py`, `adapter_ez_02_cinematrix_qwenvl_timeline.py`, `engine_ez_06_cinematrix_video_director.py`, `engine_ez_07_cinematrix_joint_av_sampler.py`, `engine_ez_08_cinematrix_cinema_vault.py`, `engine_ez_10_cinematrix_civitai_controller.py`, `adapter_ez_01_cinematrix_canvas_ingest.py`, `engine_ez_12_cinematrix_suno_music_studio.py`, `engine_ez_11_cinematrix_studio_note.py`, `ez_master_ez_11_cinematrix_studio_note.py`, `ez_cinematrix_theme_js.tmpl`

**Genomförda åtgärder:**
- EZ [13/02/06/07] v47–v49 Blind Event-to-Prompt, Timed Entry & 3D Pose-Bridge: Lade till slot5_timeline_entry_sec (0–300s tidsstyrd infasning mitt under sång/tal), 2-pass blind VLM-extraktion (0 % pixel-/möbelblödning), kontinuerlig 3D-divergensbrygga (cross_slot_pose_divergence + Smooth Center-of-Mass Framing Follow), universell ytfysik (promptat objekt vs synlig yta i Slot [1] vs rent golv utan hallucinerade möbler) samt Adaptive State-Shift VL Lock i [07].
- EZ [11] & Master-Handböcker (Tips & Tricks): Uppdaterade Kapitel 5 ('5. Tips & Tricks') på alla 7 språk (SV/EN/JA/ES/DE/FR/ZH), interaktiva HUD-kort i ez_cinematrix_theme.js, README_MANUAL.md samt DEL 5 i Svensk PRISM & ComfyUI Master-Handbok (.md/.pdf) med 4 kompletta studiorecept.
- EZ [08] SeedVR2 Temporal Video Diffusion Upscaler: Integrerade äkta SeedVR2 (3B/7B FP8/FP16 + obligatorisk ema_vae_fp16.safetensors 3D Causal Video VAE) med klippsäker 4n+1 temporal batchning på 24 FPS-rutor FÖRE RIFE 2x interpolering (24 -> 48 FPS), 100 % bakåtkompatibla optional-widgets och 0 % syntetisk bicubic/Lanczos-ersättning.
- EZ [10] & [08] Auto-Download + Strikt Safetensors > GGUF-Lag samt [01/12/13] Referens-Auktoritet: Exponerade SEEDVR2 och RIFE med hårdvaruoptimal auto-download (.safetensors före .gguf med 2-klicks allow_explicit_gguf) och låste T2I vs I2I/I2V suveränt i EZ [01].

---

### 🛰️ DevOps `5.6.7-PRODUCTION` + Cinematrix `3.9.8-PRODUCTION` *(Freemium: `1.4.8-PRODUCTION`)* — [HOTFIX] (2026-11-18)
**Sammanfattning:** v44 MiniMax H3 Joint AV Lip-Sync & Phase-Lock Återställning (Sång, Tal, Spoken_Word & Slot-5 Video-Audio)
**Berörda moduler:** `engine_ez_07_cinematrix_joint_av_sampler.py`, `adapter_ez_07_cinematrix_joint_av_sampler.py`, `engine_ez_02_cinematrix_qwenvl_timeline.py`, `adapter_ez_02_cinematrix_qwenvl_timeline.py`, `engine_ez_06_cinematrix_video_director.py`, `adapter_ez_06_cinematrix_video_director.py`, `adapter_ez_08_cinematrix_cinema_vault.py`, `engine_ez_12_cinematrix_suno_music_studio.py`, `ez_cinematrix_theme_js.tmpl`

**Genomförda åtgärder:**
- EZ [07] Obruten Joint AV-Bana & Ren Audio-Latent Låsning: Tog bort early_guard_cfg Steg-0 trajectory-split i execute_temporal_chunked_sampling och dubbelsampling över scenklipp när ljudankare är aktivt, samt avlägsnade syntetisk rektangulär vis_cpu mun-injektion medan 0.98 suno_aud_cpu latentlås, audio_noise_mask = 0.0 och RMS tystnadsgate (< 1e-4) bevaras intakt.
- EZ [02] & Adapter [02] Naturlig Munvila i Tystnad: Rensade bort 'closed mouth, static mouth, sealed lips, mute face' ur negativa prompter under sång och tal så negativ CFG (> 1.0) aldrig tvingar upp munnen under tysta pauser eller instrumentala partier.
- EZ [12/02/06/07/08] End-to-End Tal- & Referensljudsynk: Tillät SPOKEN_WORD, lokal WAV/MP3-röst och Slot-5 reference_video_audio att passera sfx_and_speech_no_music utan falsk musikblockering, ersatte .repeat()-loopning på korta Slot-5-klipp med ren noll-utfyllnad (F.pad) + 48 kHz master_wav_path och säkrade pre-exekvering när [02] körs före [12] i ComfyUI-grafen (med 0 % läckage vid äkta Bypass).
- Multi-Scene (Story-MV) & UI Ljudskydd: Gjorde Suno prompt_injection kompatibel med hollywood_multi_scene_cuts, utökade vokal Shot-injektion i Adapter [02] dynamiskt till Shot 1..N och stoppade syncSunoNodeFromAudioDropdown i ez_cinematrix_theme.js från att skriva över Local Audio File eller bypassa Spoken_Word.

---

### 🛰️ DevOps `5.6.6-PRODUCTION` + Cinematrix `3.9.7-PRODUCTION` *(Freemium: `1.4.7-PRODUCTION`)* — [HOTFIX] (2026-11-18)
**Sammanfattning:** v43 Interaktiv 10-Kapitels Anteckningsnod (EZ [11]) & Total Manual-Synkronisering (7 Språk, PRISM PDF/MD, README_MANUAL & System Manual)
**Berörda moduler:** `engine_ez_11_cinematrix_studio_note.py`, `ez_master_ez_11_cinematrix_studio_note.py`, `ez_cinematrix_theme_js.tmpl`, `README_MANUAL.md`, `EZ_BACKEND/ez_prism_recipes_handbook_compiler.py`, `EZ_BACKEND/ez_launch_and_capital_orchestrator.py`, `EZ_ENGINE_PORTAL/ez_documentation_compiler.py`, `EZ_BACKEND/ez_master_release_playbook_compiler.py`, `app.py`

**Genomförda åtgärder:**
- EZ [11] Studio Note & 10-Kapitels Interaktiv Handbok (7 Språk): Uppdaterade samtliga 7 språk (SV/EN/JA/ES/DE/FR/ZH), live-telemetri (+MVPrompt) och interaktiva HUD-flikar i ez_cinematrix_theme.js så alla 10 kapitel — inklusive 8. PRISM Recept och 10. Changelog — är direkt klickbara och synkade med v40–v43.
- Svensk PRISM & ComfyUI Master-Handbok (MD + PDF) & Kanonisk README_MANUAL.md: Dokumenterade Grundprincip 6 (v41 Pure Model Signal i [13]/[04]/[08] med enable_frequency_polish=false som standard), v42 1-klicks 'Skapa MV-Prompt -> [02]' (Story-MV vs Scen-MV utan karaoke/TTS) samt v40 5s scenklipps-isolering och strikt 0% Suno Bypass.
- Automatisk Release-Spegling & 1-Klicks NVMe Patch: Utökade execute_full_sync_and_release_rebuild() med automatisk spegling av README_MANUAL.md över samtliga blueprints/devbeds/releases och inkluderade alla kompilerade MD/PDF-manualer i /api/export-fast-code-patch.zip.

---

### 🛰️ DevOps `5.6.5-PRODUCTION` + Cinematrix `3.9.6-PRODUCTION` *(Freemium: `1.4.6-PRODUCTION`)* — [HOTFIX] (2026-11-18)
**Sammanfattning:** v42 Suno Låttext-till-Musikvideo-Prompt (EZ [12] ➔ EZ [02]) — 1-Klicks HUD-Generator, Tvåspråkig Visuell Storyboard & Automatisk Buss-Synk
**Berörda moduler:** `engine_ez_12_cinematrix_suno_music_studio.py`, `adapter_ez_12_cinematrix_suno_music_studio.py`, `ez_master_ez_12_cinematrix_suno_music_studio.py`, `adapter_ez_02_cinematrix_qwenvl_timeline.py`, `ez_cinematrix_theme_js.tmpl`

**Genomförda åtgärder:**
- Suno Lyrics-to-MV Compiler (EZ [12]): Lade till compile_music_video_prompt_from_lyrics med sektionstolkning ([Intro]/[Vers]/[Refräng]/[Bridge]/[Chorus]), tvåspråkig (SV/EN) visuell motiv-extraktion och valfri lokal LM Studio / Qwen3-VL Music Video Director — 100% fri från råa citattecken som triggar TTS eller karaoke-text i bild.
- 1-Klicks HUD-Verktygsfält i Suno [12]: Ny stilväljare ('🎬 Story-MV (Scenväxlingar)' / '🎤 Scen-MV (Låst Kamera)') + knappen '🎬 Skapa MV-Prompt ➔ [02]' (/ez_cinematrix/suno/compile_mv_prompt) som hämtar låttext vid behov, bygger musikvideo-prompten och skriver in den direkt i EZ [02] Timeline Compiler.
- Automatisk [12] ➔ [02] Buss-Handoff & 6:e Output-Pin: Ny optional-widget lyrics_to_mv_prompt_mode ('Auto' / 'Always Merge' / 'Off') och output-pin music_video_prompt på EZ [12], samt uppdaterad Adapter [02] som bevarar referenskaraktärens identitet OCH iscensätter låttextens musikvideo-handling när [02] user_input är tom.

---

### 🛰️ DevOps `5.6.4-PRODUCTION` + Cinematrix `3.9.5-PRODUCTION` *(Freemium: `1.4.5-PRODUCTION`)* — [HOTFIX] (2026-11-18)
**Sammanfattning:** v41 Pure Model Signal — 100% Rena Referens-Slots [13], 0% Dold Post-VAE Pixelmålning [04] & 100% Outspädd Neural Upscale [08]
**Berörda moduler:** `engine_ez_13_cinematrix_omni_reference_loader.py`, `engine_ez_04_cinematrix_krea2_sampler.py`, `adapter_ez_04_cinematrix_krea2_sampler.py`, `engine_ez_08_cinematrix_cinema_vault.py`, `adapter_ez_08_cinematrix_cinema_vault.py`, `ez_master_ez_08_cinematrix_cinema_vault.py`

**Genomförda åtgärder:**
- Åtgärd 1 (EZ [13] & [04] Pure Reference Pass-Through): Eliminerade syntetisk 2D-kollageklistring (chroma_mask), 2D OOTDiffusion torso-omfärgning, Slot-5 ansiktsoskärpa (_gaussian_blur_2d 11.0/9.5) och syntetisk RGB-hudfärgning så Slot 1–5 levereras 100% knivskarpa och orörda till Qwen3-VL [02], Krea 2 [04] och MiniMax H3 Ref2VA [07].
- Åtgärd 2 (EZ [04] Pure VAE Decode): Avlägsnade de fyra dolda post-VAE-decode pixelmålarna (_restore_i2i_orc_tusks_bhwc, _harmonize_2d_i2i_skin_albedo_bhwc, _blend_i2i_reference_beauty_bhwc, _apply_live_action_photographic_physics_bhwc) så Krea 2 / Flux / SDXL lämnar 100% autentiska modellpixlar.
- Åtgärd 3 (EZ [08] 100% Neural Upscale): Tog bort den dolda 32% Lanczos-utspädningen (torch.lerp 0.68) i _apply_real_upscale_model så Spandrel 2x/4x uppskalare levererar 100% ren neural skärpa.
- Åtgärd 4 (EZ [04] & [08] Frequency Polish OFF som standard): Satte enable_frequency_polish=False som standard över samtliga Registry-, Adapter- och Engine-signaturer.

---

### 🛰️ DevOps `5.6.3-PRODUCTION` + Cinematrix `3.9.4-PRODUCTION` *(Freemium: `1.4.4-PRODUCTION`)* — [HOTFIX] (2026-11-18)
**Sammanfattning:** Suno [12] Strikt Bypass-Isolering (Dropdown Bypass, ComfyUI Ctrl+B/Mute & Switchboard [14])
**Berörda moduler:** `engine_ez_12_cinematrix_suno_music_studio.py`, `engine_ez_14_cinematrix_pipeline_switchboard.py`, `adapter_ez_06_cinematrix_video_director.py`, `adapter_ez_07_cinematrix_joint_av_sampler.py`, `adapter_ez_08_cinematrix_cinema_vault.py`, `ez_cinematrix_theme_js.tmpl`

**Genomförda åtgärder:**
- S5a (Backend): Garanterad 0% Suno-läcka när EZ [12] står i Bypass trots ifylld Suno-länk — vare sig via source_mode='Bypass / Off', ComfyUI Ctrl+B/Mute (rensar _ACTIVE_SUNO_SESSION_CACHE och validerar request_signature) eller Switchboard [14] enable_suno_music_12=False över [02/06/07/08].
- S5b (Frontend HUD): mountEzSunoStudioHudWidget, onModeChange och workflow-reload respekterar ComfyUI node.mode 4/2 (Ctrl+B / Ctrl+M) utan att någonsin auto-väcka noden vid omladdning.

---

### 🛰️ DevOps `5.6.2-PRODUCTION` + Cinematrix `3.9.3-PRODUCTION` *(Freemium: `1.4.3-PRODUCTION`)* — [HOTFIX] (2026-11-18)
**Sammanfattning:** v40 Universell Bildutsnitts-Isolering, Post-Cut Fönsterkontinuitet & Suno 2026 MP4/UI Auto-Aktivering
**Berörda moduler:** `engine_ez_02_cinematrix_qwenvl_timeline.py`, `engine_ez_06_cinematrix_video_director.py`, `engine_ez_07_cinematrix_joint_av_sampler.py`, `engine_ez_12_cinematrix_suno_music_studio.py`, `adapter_ez_02_cinematrix_qwenvl_timeline.py`, `adapter_ez_06_cinematrix_video_director.py`, `ez_cinematrix_theme_js.tmpl`, `app.py`

**Genomförda åtgärder:**
- G1–G3: Införde universell skala-/synlighetsklassificering per 5s-fönster (exterior_vehicle_or_aerial / environment_cutaway / character_foreground), negativ Shot-exkludering ('never in Shot 1') och 1-stegs Early Guard CFG=1.85.
- G4–G5: Separerade _ez_ever_scenecut från this_win_breaks_prev_tail så post-cut fortsättningsfönster (Win 5 & 6) behåller latent tail-handoff utan att återinjicera Fönster 0:s karaktärsmasker, samt cachade ren negativ text (__EZ_PURE_TEXT__).
- S1–S4: Uppgraderade EZ [12] Suno Studio för Suno 2026 CDN (.mp4 AAC stereo före låst 403 .mp3), 45s WAV-förhandslyssning samt automatisk un-bypass över EZ [12], Switchboard [14], Timeline [02] och Director [06].
- Fast Code-Patch: Inkluderade CONFIG-manifest och versionsloggar i /api/export-fast-code-patch.zip.

---

### 🛰️ DevOps `5.6.1-PRODUCTION` + Cinematrix `3.9.2-PRODUCTION` *(Freemium: `1.4.2-PRODUCTION`)* — [HOTFIX] (2026-11-17)
**Sammanfattning:** Forensisk Blade Runner Multi-Scene, Ref2VA Distill-Guard, Exponerings- & Ljudmotor-Översyn
**Berörda moduler:** `EZ_ENGINES/engine_ez_02_cinematrix_qwenvl_timeline.py`, `EZ_ADAPTERS/adapter_ez_02_cinematrix_qwenvl_timeline.py`, `EZ_ENGINES/engine_ez_05_cinematrix_video_lora_stack.py`, `EZ_ENGINES/engine_ez_06_cinematrix_video_director.py`, `EZ_ADAPTERS/adapter_ez_06_cinematrix_video_director.py`, `EZ_ENGINES/engine_ez_07_cinematrix_joint_av_sampler.py`, `EZ_ADAPTERS/adapter_ez_07_cinematrix_joint_av_sampler.py`, `EZ_ENGINES/engine_ez_08_cinematrix_cinema_vault.py`, `EZ_ADAPTERS/adapter_ez_08_cinematrix_cinema_vault.py`, `EZ_ENGINES/engine_ez_12_cinematrix_suno_music_studio.py`, `EZ_BACKEND/ez_master_release_playbook_compiler.py`

**Genomförda åtgärder:**
- EZ [02]: Isolerad solo-detektion för Akt 1 (0 fotgängare i övergiven fabrik), <Extra N>-taggar istället för <Subject N> för statister, samt exakt ACT 1..N-parsning utan header-läckage eller svans-rewind.
- EZ [02/06/07/08/12]: Bevarad instrumental_bgm_no_vocals när Suno [12] är förbikopplad ([Non-Diegetic Music] aktiv i H3 Audio DiT) samt strikt blockering av cachad vokal Suno under instrumentala/SFX-lägen.
- EZ [05/07]: Korrekt destillationsdetektion för 10erosMaxInt8Ref2va_v11 (ej inbakad turbo), fristående extern Turbo-LoRA på Ref2VA, skydd mot anime->fotoreal UNet-byte på I2VA-scenklipp samt automatisk steg/CFG-vakt.
- EZ [06]: 3-Axis backward_track/outro_track/crane_ascent isolerad från post-cut-fönster i hollywood_multi_scene_cuts samt noll Akt-1 compact_theme-läckage in i Akt 3/4.
- EZ [08] & Playbook Compiler: Nollställd exponeringsreferens vid hårda scenklipp (bevarar nattsvärta i cockpit), RIFE hard_cut_pair_indices utan spökwarp över klipp, soft-knee transient-limiter (0.88 tanh) samt full dynamisk Master_Pool -> DEV_BEDS -> .ezbin PRO-synk.

---

### 🛰️ DevOps `5.5.1-PRODUCTION` + Cinematrix `3.9.1-PRODUCTION` *(Freemium: `1.4.1-PRODUCTION`)* — [HOTFIX] (2026-11-16)
**Sammanfattning:** MiniMax H3 Multi-Window Anti-Crush, Pre-PRISM LoRA Preservation, Qwen3-VL Rolling Vision Sync & RIFE Scene-Cut Guard
**Berörda moduler:** `EZ_ENGINES/engine_ez_05_cinematrix_video_lora_stack.py`, `EZ_ENGINES/engine_ez_07_cinematrix_joint_av_sampler.py`, `EZ_ENGINES/engine_ez_08_cinematrix_cinema_vault.py`, `EZ_TESTS/test_v37_h3_multiwindow_prism_rife_fixes.py`

**Genomförda åtgärder:**
- EZ [05]: Sänkte sekundär PRISM-ortogonalisering (0.55 -> 0.12) på redan PRISM-mergade ez_h3_*-LoRAs och höjde kumulativ vis_budget (0.68 -> 1.05) så att 3-slots fysik/anatomi/hud-kombinationer bibehåller full detaljskärpa.
- EZ [07]: Eliminerade kumulativ Fönster-0 luma/kontrast-krossning i handoff-avkodning och post-window-dämpning, synkroniserade _CachedClipProxy Qwen3-VL mot faktisk handoff-bildruta i I2VA-fortsättningsfönster (eliminerar spökkläder vid garderobsskifte), kalibrerade äkta 24-kanals MiniMax H3 RGB live-preview och behöll konsekvent res_multistep-lösare över alla 4 H3-fönster.
- EZ [08]: Ersatte global post-VAE Fönster-0 luma-klampning med lokal gränsutjämning över 16 bildrutor, lade till halo-skydd i frekvenspoleringen samt fotometrisk scenklipps- och snabb-rörelsespärr i RIFE-interpoleringen.

---

### 🛰️ DevOps `5.5.0-PRODUCTION` + Cinematrix `3.9.0-PRODUCTION` *(Freemium: `1.4.0-PRODUCTION`)* — [MINOR] (2026-11-15)
**Sammanfattning:** Cloudflare R2 Private Vault (ez-cinematrix-pro-vault), Edge License Gatekeeper & Official nordicquantumlabs.com Verification Suite
**Berörda moduler:** `EZ_BIZ_PORTAL/ez_r2_vault_publisher.py`, `EZ_BIZ_PORTAL/ez_storefront_connector.py`, `CLOUDFLARE_EDGE/ez_r2_license_gatekeeper.js`, `CLOUDFLARE_PAGES_SITE/index.html`, `app.py`

**Genomförda åtgärder:**
- Integrated pure-Python S3 Signature V4 Cloudflare R2 publisher (ez-cinematrix-pro-vault) with zero-secret OS $env vault enforcement.
- Added serverless Cloudflare Edge Worker (releases.nordicquantumlabs.com) with X-EZ-License-Key verification, First-Party Stripe Checkout Sessions, Rate Limiting, and WebCrypto Stripe HMAC webhooks.
- Published official nordicquantumlabs.com first-party storefront + EU Directive 2011/83/EU Article 16(m) Refund, Terms, and GDPR Privacy suite.
- Synchronized One-Shot + Hollywood Multi-Scene Cuts and 2-track MIT Freemium vs closed-source .ezbin PRO architecture across all release playbooks.

---

### 🛰️ DevOps `5.4.0-PRODUCTION` + Cinematrix `3.8.0-PRODUCTION` *(Freemium: `1.3.0-PRODUCTION`)* — [MINOR] (2026-11-15)
**Sammanfattning:** First-Party Cloudflare Storefront (Stripe Checkout), PRO Binary Armor (.ezbin) & Bas/Gold Licensmodell
**Berörda moduler:** `EZ_BACKEND/ez_pro_binary_armor.py`, `EZ_LICENSE/ez_client_guardian.py`, `EZ_LICENSE/ez_pro_auto_updater.py`, `EZ_BIZ_PORTAL/ez_storefront_connector.py`, `EZ_BIZ_PORTAL/ez_commerce_engine.py`, `app.py`

**Genomförda åtgärder:**
- Infört asymmetrisk ECDSA-P256 + RSA-2048 V3 klientverifiering i ez_client_guardian.py helt utan MASTER_SALT.
- Kompilerat alla PRO-moduler i ez_cinematrix_pro_v3.5.zip till AST-strippade binära .ezbin kodobjekt (0 läsbara .py-källfiler).
- Stöd för både PRO Bas (Perpetual v3.x + 12 mån uppdateringar + kritiska hotfixar) och PRO Gold/VIP (Livstids alla uppdateringar v3.x/v4.x+) samt signerad PRO Auto-Updater.
- Integrerat 100 % egen första-partsbutik på nordicquantumlabs.com direkt mot Stripe (/v1/products, /v1/prices, /v1/checkout/sessions) med HMAC-SHA256 webhooks och OS $env nyckelhantering.

---

### 🚀 `3.7.0-PRODUCTION` *(Freemium Open-Core: `1.2.0-PRODUCTION`)* — [MINOR] (2026-11-15)
**Sammanfattning:** Generell One-Shot & Hollywood Multi-Scene Cuts Regi + Fönster 6 Solver-Stabilisering
**Berörda moduler:** `engine_ez_02_cinematrix_qwenvl_timeline.py`, `engine_ez_06_cinematrix_video_director.py`, `engine_ez_07_cinematrix_joint_av_sampler.py`, `ez_cinematrix_theme.js`

**Genomförda åtgärder:**
- Införde 100 % promptstyrd och domänagnostisk scene_continuity_mode (auto_from_prompt, locked_stage_environment, continuous_one_shot, hollywood_multi_scene_cuts) i EZ [02], EZ [06], EZ [07] och 7-språks UI.
- Eliminerade rekursiv (<Subject 1>), <Subject 1>- carryover och avklippta meningsfragment vid 6-fönsters (30 s) kompilering i EZ [02] och EZ [06].
- Införde C1-mjuka cosinus-sigma-ramper, tvingad FP32-ackumulering på fortsättningsfönster (win_idx >= 1), automatisk euler-step-guard vid låga steg samt självläkande HF-kollapsdetektor i EZ [07] mot Fönster 6-flimmer.
- Lade till rullande RGB-handoff för obrutna One-Shot-åkningar samt skarpa filmklipp med bibehållen cosinus-ljudcrossfade och REF2VA karaktärsankare för Hollywood Multi-Scene Cuts.

---

### 🚀 `3.6.1-PRODUCTION` *(Freemium Open-Core: `1.1.1-PRODUCTION`)* — [HOTFIX] (2026-11-14)
**Sammanfattning:** Ref2VA Kompositionslås, Fönster-Handoff, 2D Viseme Jaw Soft-Ceiling & Prompt-Sanitizer Hotfix
**Berörda moduler:** `engine_ez_02_cinematrix_qwenvl_timeline.py`, `engine_ez_06_cinematrix_video_director.py`, `engine_ez_07_cinematrix_joint_av_sampler.py`, `engine_ez_11_cinematrix_studio_note.py`

**Genomförda åtgärder:**
- EZ [06] Ref2VA Utsnittsskydd: Stoppade auto-injektion av full-frame uttänjda ansikts-/torso-klipp vid singelbilds-Ref2VA och kodade in ref2va_w0_kf_latent så att Fönster 0 behåller exakt master-komposition utan halvkropps-inzoomning.
- EZ [07] Ref2VA Fönster-Handoff: Aktiverade t=0 latent tail-lås i Ref2VA (if (not is_h3_24c) or is_ref2va_lock:) och normaliserade (1, H, W, 3) referens-tensorer för sömlösa 5s/10s/15s-övergångar.
- EZ [07] 2D Viseme-Fix & Jaw Soft-Ceiling: Åtgärdade IndexError på 2D vis_cpu (4, T_lat) som tidigare avbröt suno_aud_cpu 0.98 ljud-latentlåsning i steg 1..7, samt införde 0.58 * tanh(jaw / 0.58) mjuk käkkompression mot onaturligt gapande käkar.
- EZ [02] SFW Idiom-Skydd & Stilkollisions-Läkning: Undantog 'lust for life' i _scrub_nsfw_terms_for_sfw, införde _reconcile_custom_negative_style_collision vid byte från realism till semi-real/anime samt frontal ögonkontakt vid sång.

---

### 🚀 `3.6.0-PRODUCTION` *(Freemium Open-Core: `1.1.0-PRODUCTION`)* — [MINOR] (2026-11-13)
**Sammanfattning:** Multi-Arkitektur Autopilot (Illustrious, Pony, SDXL, Flux) & Civitai Direktuppslag i EZ [03]/[04]/[10]
**Berörda moduler:** `engine_ez_03_cinematrix_image_lora_splitter.py`, `engine_ez_04_cinematrix_krea2_sampler.py`, `engine_ez_10_cinematrix_civitai_controller.py`, `ez_cinematrix_theme.js`

**Genomförda åtgärder:**
- Öppnade stage2_steps = 0 (min: 0) och handoff_percent = 100.0 % i EZ [04] för äkta 1-stegs Single-Stage-exekvering utan onödig Steg 2-polering.
- Byggde EZ-04-MULTIARCH-AUTO autopilot för Illustrious XL (28 steg, CFG 4.5, euler_ancestral/karras), Pony V6 XL (CFG 5.5), SDXL 1.0 (CFG 5.0), DMD2 (8 steg, CFG 1.2) och Flux.1 Dev/Schnell (CFG 1.0) medan Krea 2 behålls som 3-stegs huvudfokus.
- Införde automatisk 4-kanals upplösningsbegränsning (>1.35 MP -> ~1.1 MP) i EZ [04], automatisk CLIP/VAE-parning (CLIP Skip -2 Dual CLIP-L/G resp. T5-XXL) och korsarkitektur-LoRA-filter i EZ [03].
- Uppgraderade EZ [10] Civitai Hub med fullständig versionslista (upp till 40 versioner inkl. WAI-illustrious v14–v17), filnamns-alias (waiNSFWIllustrious -> #827184) samt direkt #ModelID- och URL-uppslag.

---

### 🚀 `3.5.0-PRODUCTION` *(Freemium Open-Core: `1.0.0-PRODUCTION`)* — [MAJOR] (2026-11-10)
**Sammanfattning:** Sovereign 14-Node Audio-Reactive Studio, PRISM SVD & Open-Core Unlimited Lansering
**Berörda moduler:** `EZ [01]–[14] Core Suite`, `EZ Model Foundry (Station 1–5)`, `EZ Licensing & Launch Orchestrator`

**Genomförda åtgärder:**
- Lanserade den kompletta 14-noders enkelkabel-arkitekturen (CINEMATRIX_BUS) med EZ [14] 0-VRAM Pipeline Switchboard (Image Only / Full Studio / Direct I2V).
- Införde PRISM Orthogonal SVD LoRA-projektion och EZ-03/EZ-05-TURBO-GUARD som automatiskt kopplar ur externa Turbo-LoRAs på fördestillerade modeller (SingularityV2, PikaFlex, 10Eros, FastH3).
- Integrerade EZ [12] Suno v4/v5 + lokal Whisper ASR läppsynk samt EZ [08] Cinema Vault med kantstyrd Lanczos, 4x->2x Supersampling, 1x Skin Detailer och RIFE IFNet.
- Etablerade MIT Open-Core Freemium (obegränsad flerfönster-videolängd utan .enc-filer) parallellt med krypterad Drop-In PRO Unlocker (allan_ballan_core.enc + signature.enc).

---
