# 🎬 ComfyUI — EZ Cinematrix Studio Suite (v1.5.18 Free Unlimited / PRO v3.10.17)

![Version](https://img.shields.io/badge/EZ_Cinematrix-v1.5.18_Open_Core_%7C_PRO_v3.10.17-00f0ff?style=for-the-badge)
![Publisher](https://img.shields.io/badge/Publisher-Nordic_Quantum_Labs-6366f1?style=for-the-badge)
![ComfyUI Registry](https://img.shields.io/badge/ComfyUI_Manager-MIT_Open_Source-10b981?style=for-the-badge)
![Languages](https://img.shields.io/badge/Locales-EN_%7C_SV_%7C_%E4%B8%AD%E6%96%87_%7C_%E6%97%A5%E6%9C%AC%E8%AA%9E_%7C_ES_%7C_DE_%7C_FR-a855f7?style=for-the-badge)

**EZ Cinematrix** (by **Nordic Quantum Labs**) is an end-to-end **15-Node Audio-Reactive Virtual Production, Keyframe Image & Unlimited Multi-Window Joint Audio-Video VFX Suite** for ComfyUI. Engineered for zero-spaghetti orchestration across **Krea 2**, **Flux.1**, **Illustrious XL / Pony / SDXL**, **MiniMax H3**, **Wan 2.2**, **LTX-2.3**, **Suno v5.5**, **SeedVR2**, and **Qwen3-VL**.

---

## ⚡ Key Highlights

- **🎛️ Native `EZ [14] Pipeline Switchboard & Fast Bypass Remote`**: Switch your entire studio rig between **`🖼️ IMAGE ONLY`**, **`🎬 FULL STUDIO`**, and **`🎞️ VIDEO ONLY (Direct I2V)`** in a single click — plus individual LED toggles for `[02] Qwen3-VL`, `[03-04] Krea 2`, `[05-08] Video`, `[12] Suno Music`, `[13] Omni-Ref`, and `[09] Anatomy Dock`. Zero `rgthree` dependency required.
- **🧬 `v45` Native `SeedVR2` Temporal Video Diffusion Upscaler, Hardware-Optimal Auto-Download & `Safetensors > GGUF` Law (`EZ [08]` & `[10]`)**: Cut-isolated `4n+1` `SeedVR2` temporal video upscaling (`3B`/`7B` + `ema_vae_fp16.safetensors` 3D Causal Video VAE) executed on 24 FPS frames **before** `RIFE` `2x` interpolation, paired with automatic missing-model downloading (`SeedVR2`, `RIFE`, Base, LoRA) and strict `.safetensors > .gguf` priority requiring explicit active opt-in for `.gguf`-only assets.
- **🎯 `v45` Authoritative `EZ [01]` `generation_mode` & Suno MV Reference Preservation (`[01]`, `[12]`, `[13]`)**: `T2I (Empty Canvas)` vs `I2I / I2V (Use Source Image)` in `EZ [01]` is strictly authoritative regardless of ComfyUI execution order, while `EZ [12]` Suno MV (`Auto`) preserves character identity whenever `[01]` or `[13]` references are active.
- **👄 `v44` 1-Pass Phase-Locked Joint AV Lip-Sync (`EZ [07]`, `[02]`, `[06]`, `[12]`)**: Uninterrupted single-pass MiniMax H3 Joint AV trajectory with pure `0.98` Audio-VAE latent locking (`audio_noise_mask = 0.0`), natural closed-mouth rest during silent pauses, and full end-to-end support for vocals, dialogue, `Spoken_Word`, local `.wav/.mp3`, and Slot-5 reference video audio.
- **🎵 1-Click Suno Lyrics-to-Music-Video Storyboard & Strict 0% Bypass (`EZ [12]` ➔ `EZ [02]`, `v40` + `v42`)**: Fetch 48 kHz Stereo Suno v4/v5.5 masters + Whisper ASR timestamps, then click **`🎬 Skapa MV-Prompt ➔ [02]`** (`Story-MV` narrative arc or `Scen-MV` performance montage) to translate song lyrics directly into camera-ready multi-scene direction in `EZ [02]` without burned-in karaoke text or TTS voiceover. Bypassing `[12]` enforces 100% zero-leak isolation.
- **🔬 `v41` Pure Model Signal Across `[13]`, `[04]` & `[08]`**: 100% unaltered 5-slot reference pass-through in `EZ [13]`, 100% pure VAE-decoded keyframe tensors in `EZ [04]` (zero hidden post-VAE blur/grain filters), and 100% undiluted Spandrel `4x➔2x` neural upscaling + cut-aware `RIFE IFNet` in `EZ [08]` (`enable_frequency_polish = false` by default).
- **🧠 3-Axis Universal Director & 5s Framing Isolation (`[02]` & `[06]`, `v40`)**: Direct seamless 60s+ single-take steadicam sequences OR frame-accurate `[CUT]` multi-scene editorial cuts with strict 5-second per-shot camera-framing isolation and post-cut tail-frame continuity anchoring.
- **💎 PRISM Orthogonal SVD, Local-Priority Shield & `EZ-05-TURBO-GUARD` (`[03]`, `[05]`, `[07]`)**: Protects local node LoRA selections (`local_priority`), auto-detects baked-in step-distilled checkpoints (`SingularityV2_PRISM2`, `PikaFlex`, `10Eros`, `FastH3`, `DMAD`), and projects secondary LoRAs orthogonally away from your primary identity slot.
- **📄 External Root `negative_prompts.txt`, Separate Image/Video Negatives & Optional NAG (`[02]`, `[03]`, `[04]`, `[06]`, `[07]`)**: Zero hardcoded negative prompts inside nodes — edit **`negative_prompts.txt`** in the root directory with live hot-reload (no ComfyUI restart), dedicated `image_negative_prompt` vs. `video_negative_prompt` channels (100% weight-free DiT syntax), and optional **Normalized Attention Guidance (`enable_nag`)** for `CFG = 1.0` Turbo models.
- **📦 Native `EZ [15] Cinematrix RefPack Builder` (`.safetensors` Identity & Voice Vault)**: Encode multi-slot visual references (`character_1..3`, `outfit`, `location`, `item`, `style`) plus optional `voice_audio` (`audio_vae`) once into `ComfyUI/models/refpacks/*.safetensors` with automatic contact-sheet `.png` previews for instant loading in `EZ [13]`.
- **📝 Interactive 10-Chapter `EZ [11]` Studio Handbook (`v43`–`v102`) & 7 Studio Languages**: Live 7-language interactive handbook (`EN | SV | 中文 | 日本語 | ES | DE | FR`) covering all 15 nodes, `negative_prompts.txt`, 9 PRISM Foundry merge recipes, 7 LoRA combos, Suno MV workflow, SeedVR2 upscaling, and live changelog telemetry.

---

## 🗂️ The 15-Node Sovereign Architecture

| Node ID | Node Name | Core Function |
| :--- | :--- | :--- |
| **`EZ [01]`** | **Canvas & Aspect Ingest** | Master resolution, aspect ratio, hardware tier profile & authoritative `T2I` vs `I2I/I2V` mode |
| **`EZ [02]`** | **Qwen3-VL Story & Timeline Compiler** | Multimodal VLM compiler with 5s framing isolation, Multi-Scene Cuts & 100% node authority |
| **`EZ [03]`** | **Image Model & Dual-Stage LoRA Splitter** | Loads Krea 2 / Flux.1 / Illustrious XL + Local-Priority 4-Slot PRISM Orthogonal LoRA stack |
| **`EZ [04]`** | **Krea 2 Three-Stage Keyframe Sampler** | 3-Stage T2I/I2I + Illustrious XL auto-sampler delivering 100% pure VAE-decoded keyframes |
| **`EZ [05]`** | **Video Engine & Motion LoRA Stack** | Loads MiniMax H3 / Wan 2.2 / LTXV + Local-Priority 4-Slot Video/Audio/CLIP LoRA stack |
| **`EZ [06]`** | **Video Director & Keyframe Bridge** | Synthesizes Start/Mid/End keyframes, 3-Axis camera/choreography & post-cut tail continuity |
| **`EZ [07]`** | **Joint AV Temporal Sampler** | 1-Pass Phase-Locked 5D video + 4D audio sampler with `0.98` Audio-VAE lock & 3D Spike Shield |
| **`EZ [08]`** | **Cinema Vault, SeedVR2 & Spandrel + RIFE** | Cut-isolated `SeedVR2` (`4n+1`) or pure Spandrel `4x➔2x` upscale + cut-aware RIFE & 48kHz muxing |
| **`EZ [09]`** | **Neural Anatomy & Motion Physics Dock** | 6-Zone 12-person anatomical protection & optical-flow motion continuity lock |
| **`EZ [10]`** | **Civitai & Model Hub Controller** | Built-in Web-Studio with hardware-optimal auto-download (`SeedVR2`/`RIFE`/LoRA) & `Safetensors > GGUF` |
| **`EZ [11]`** | **Studio Note, How-To & 10-Chapter Guide** | Interactive 7-language, 10-chapter Studio Handbook, PRISM Recipes & live pipeline telemetry |
| **`EZ [12]`** | **Suno MV, 1-Click Storyboard & Whisper ASR** | Fetches 48kHz Suno tracks, runs Whisper ASR, reference-aware MV prompts (`➔ [02]`) & 0% Bypass |
| **`EZ [13]`** | **Omni-Reference 5-Slot Studio** | 100% pure pass-through for 4 image slots (Master, Face-ID, Garment, Env) + Slot 5 Motion Video |
| **`EZ [14]`** | **Pipeline Switchboard & Fast Bypass** | 1-Click Remote Control (`Image Only` / `Full Studio` / `Video Only`) + 6 live module bypass switches |
| **`EZ [15]`** | **Cinematrix RefPack Builder** | Encodes multi-slot Character/Outfit/Location/Item/Style & Voice Audio once into `.safetensors` RefPacks (`➔ [13]`) |

---

## 🚀 1-Click Installation & Quick Start

1. **Install via ComfyUI-Manager / Comfy Registry**: Search for **`EZ Cinematrix Studio Suite`** (`ez_cinematrix_freemium`) and click **Install** — or clone directly into `ComfyUI/custom_nodes/`:
   ```bash
   cd ComfyUI/custom_nodes
   git clone https://github.com/NordicQuantumLabs/ez_cinematrix_freemium.git
   pip install -r ez_cinematrix_freemium/requirements.txt
   ```
2. **1-Click Auto-Build**: Right-click anywhere on the ComfyUI canvas and select **`⚡ Auto-Build & Wire Full EZ Cinematrix Pipeline (1-Click)`** — or drag any of the 3 ready-made workflows from **`examples/`** directly onto ComfyUI!

---

## 🔓 Two-Track Architecture: Freemium Open-Core vs. 🔒 Standalone PRO Studio

| Feature | Freemium Open-Core ($0 MIT) | PRO Bas ($49 Perpetual v3.x) | PRO Gold VIP ($99 Lifetime) |
| :--- | :---: | :---: | :---: |
| **Hardware Silicon Auto-Scaling (GPU Tier 1–4)** | **✅ Full Tier 1–4 (16–80 GB+)** | **✅ Full Tier 1–4 (16–80 GB+)** | **✅ Full Tier 1–4 (16–80 GB+)** |
| **All 15 Studio Nodes (`[01]`–`[15]`) & Switchboard** | ✅ Included | ✅ Compiled `.ezbin` PRO | ✅ Compiled `.ezbin` PRO |
| **Max Video Timeline Duration** | **✅ Unlimited Multi-Window** | **✅ Unlimited Multi-Window** | **✅ Unlimited Multi-Window** |
| **Multi-Scene Cut & 2-Speaker Dialogue Routing** | Standard Manual Timeline | **✅ Automated Scene-Cut & 2-Speaker Compiler** | **✅ Automated Scene-Cut & 2-Speaker Compiler** |
| **VLM System Matrix (`EZ [02]`)** | Editable `system_prompt_light.txt` | **✅ Encrypted `allan_ballan_core.enc`** | **✅ Encrypted `allan_ballan_core.enc`** |
| **Negative Prompts Config (`[02]`–`[07]`)** | Editable Root `negative_prompts.txt` + NAG | **✅ Live Root `negative_prompts.txt` + NAG** | **✅ Live Root `negative_prompts.txt` + NAG** |
| **Included Update Entitlement** | GitHub & ComfyUI Manager | **Perpetual v3.x + 12m Updates & v3 Hotfixes** | **Lifetime All Future Majors (v3.x, v4.x, v5.x+)** |
| **Commercial License Scope** | MIT Open-Source | **Solo Creator / Single Workstation** | **Commercial Agency & Production Studio Rights** |

### ⚡ Official Website, Commercial PRO & Support
- **Official Portal & Editions:** [https://nordicquantumlabs.com](https://nordicquantumlabs.com)
- **Direct First-Party Storefront:** [https://nordicquantumlabs.com/#editions](https://nordicquantumlabs.com/#editions)
- **Support & Creator VIP Desk:** `support@nordicquantumlabs.com` · `vip@nordicquantumlabs.com`
