# 🎬 ComfyUI — EZ Cinematrix Studio Suite (v1.5.19 Free Unlimited 16-Node / PRO v3.10.18 17-Node)

![Version](https://img.shields.io/badge/EZ_Cinematrix-v1.5.19_Open_Core_%7C_PRO_v3.10.18-00f0ff?style=for-the-badge)
![Publisher](https://img.shields.io/badge/Publisher-Nordic_Quantum_Labs-6366f1?style=for-the-badge)
![ComfyUI Registry](https://img.shields.io/badge/ComfyUI_Manager-MIT_Open_Source-10b981?style=for-the-badge)
![Languages](https://img.shields.io/badge/Locales-EN_%7C_SV_%7C_%E4%B8%AD%E6%96%87_%7C_%E6%97%A5%E6%9C%AC%E8%AA%9E_%7C_ES_%7C_DE_%7C_FR-a855f7?style=for-the-badge)

**EZ Cinematrix** (by **Nordic Quantum Labs**) is an end-to-end **16-Node Open-Core (17-Node Commercial PRO) Audio-Reactive Virtual Production, Scene Coverage, Keyframe Image & Unlimited Multi-Window Joint Audio-Video VFX Suite** for ComfyUI. Engineered for zero-spaghetti orchestration and **100% dynamic system-dependent VRAM/RAM scaling (`8 GB – 80 GB+`)** across **Krea 2**, **Flux.1**, **Illustrious XL / Pony / SDXL**, **MiniMax H3**, **Wan 2.2**, **LTX-2.3**, **Suno v5.5**, **SeedVR2**, and **Qwen3-VL**.

---

## ⚡ Key Highlights

- **🎥 Native `EZ [16] Cinematrix Scene Coverage & Camera Angles` (Included in Free Open-Core & PRO)**: Turn any single AI clip or reference video into complete single-shot multi-camera coverage — **Close-Up Insert**, **Reverse Angle / Over-the-Shoulder (OTS)**, **Low-Angle Hero**, **High-Angle / Overhead**, **Wide Establishing**, **Follow Motion**, **Reaction Close-Up**, and **Zero-Pixel Re-Dub (`0 px` video drift)** — powered by live `<Video 1>` `Ref2VA` identity/wardrobe/lighting preservation.
- **🎞️ PRO-Exclusive `EZ [17] Multitrack Timeline & Vibe-Movie Studio` (`PRO v3.10.18` — `0 bytes` PRO Code in Freemium)**: Write 2–4 lines of natural Swedish or English (*Vibe-to-Movie Auto-Scripting*) and compile a complete **6-Track Non-Linear Editorial Timeline (`V1–V3 / A1–A3`)**: `V1` Master Continuity Spine, `V2` Auto-Coverage Inserts/OTS referencing overlapping `V1` `<Video 1>` below, `V3` AI Shot Bridges + `512x512` Wide-Shot Small-Face Refiner with feathered CIE Lab border-ring color matching, `A1` 40 Hz Sound Pack Dialogue with automatic `0.38s` J-cuts & L-cuts, `A2` Spatial Foley SFX, and `A3` `-24 dB` static cinema-bed Score/Suno BGM (zero `80 ms` pumping) — plus folder-scanned `lead_audio_lora`, preset/custom *Re-Vibe Single Clip*, *Draft ➔ `124f/22ov` Master Finish*, and ITU-R BS.1770 LUFS/Cut QC.
- **🎙️ 40 Hz Phoneme-Locked Sound Pack Re-Voicing, Simultaneous Speech + `-24 dB` Cinema Bed & Synced Cosine A/V Fade-Out (`EZ [12]`, `[02]`, `[06]`, `[07]`, `[08]`)**: Use any Suno track, speech clip, or local `.wav/.mp3` from `EZ [12]` to drive exact **40 Hz lip-sync and syllable timing** while layering **Sound Packs (`<Audio 1>`) + Audio LoRAs** (`Audio: 0.85–1.00 / Video: 0.00`) on the `39 + 51k` AV clock (`75 ms` cosine seam). Short mood clips (e.g. `15s`) in `Cinematic_Story_Soundtrack` mode loop seamlessly via `0.75s` cosine crossfades and sit at a constant **`-24 dB` cinema bed** (`bgm_underlay_volume_db`, `-42` to `-6 dB`, zero pumping) underneath native H3 speech & rain/SFX (`sfx_speech_and_bgm_underlay` or `auto_from_prompt_or_suno`), while `fades out` / `fade to black` synchronizes video and master audio fade-out along one exact cosine curve in `EZ [08]`.
- **🛡️ 100% Dynamic System-Dependent VRAM/RAM & 3D Token Protection (`EZ [01]`, `[06]`, `[16]`, `[17]`)**: Never hardcoded to a fixed GPU threshold — probes live free/total CUDA VRAM (`torch.cuda.mem_get_info`), system RAM, and kernel health at runtime (`8 GB – 80 GB+`) to auto-budget `Ref2VA` `<Video 1>` conditioning resolution, frame stride, and 3D-VAE spatial/temporal tiling on the user's exact machine.
- **⚡ HyperFlow 49➔47 Block Auto-Remap, INT8-SwiGLU-Safe `fc2` Hooks & Qwen3-VL Bridge (`EZ [05]`)**: Modality-isolated Video/Audio/CLIP LoRA engine with automatic 49➔47 block index remapping on pruned HyperFlow models, non-dequantizing INT8 SwiGLU `fc2` forward hooks, per-LoRA sigma window gating, `0.5x` linked-continuation realism damping, and a Qwen3-VL 4B/8B ➔ 32B (`5120`-dim) orthogonal residual projection bridge.
- **🎛️ Native `EZ [14] Pipeline Switchboard & Fast Bypass Remote`**: Switch your entire studio rig between **`🖼️ IMAGE ONLY`**, **`🎬 FULL STUDIO`**, and **`🎞️ VIDEO ONLY (Direct I2V)`** in a single click — plus individual LED toggles for `[02] Qwen3-VL`, `[03-04] Krea 2`, `[05-08] Video`, `[12] Suno Music`, `[13] Omni-Ref`, and `[09] Anatomy Dock`. Zero `rgthree` dependency required.
- **🧬 `v45` Native `SeedVR2` Temporal Video Diffusion Upscaler, Hardware-Optimal Auto-Download & `Safetensors > GGUF` Law (`EZ [08]` & `[10]`)**: Cut-isolated `4n+1` `SeedVR2` temporal video upscaling (`3B`/`7B` + `ema_vae_fp16.safetensors` 3D Causal Video VAE) executed on 24 FPS frames **before** `RIFE` `2x` interpolation, paired with automatic missing-model downloading (`SeedVR2`, `RIFE`, Base, LoRA) and strict `.safetensors > .gguf` priority requiring explicit active opt-in for `.gguf`-only assets.
- **🎵 1-Click Suno Lyrics-to-Music-Video Storyboard & Strict 0% Bypass (`EZ [12]` ➔ `EZ [02]`, `v40` + `v42` + `v44`)**: Fetch 48 kHz Stereo Suno v4/v5.5 masters + Whisper ASR timestamps, then click **`🎬 Skapa MV-Prompt ➔ [02]`** (`Story-MV` narrative arc or `Scen-MV` performance montage) to translate song lyrics directly into camera-ready multi-scene direction in `EZ [02]` with uninterrupted 1-pass phase-locked lip-sync and zero burned-in karaoke text. Bypassing `[12]` enforces 100% zero-leak isolation.
- **🔬 `v41` Pure Model Signal, Root `negative_prompts.txt` (`somber_anti_laugh_guard`) & `EZ [15]` RefPack Builder**: 100% unaltered 5-slot reference pass-through in `EZ [13]`, 100% pure VAE-decoded keyframes in `EZ [04]`, pure Spandrel `4x➔2x` + cut-aware `RIFE IFNet` in `EZ [08]` (`enable_frequency_polish = false` by default), `continuous_one_shot` unbroken monologue continuity, live hot-reloaded **`negative_prompts.txt`** (including automatic **`somber_anti_laugh_guard`** on melancholic scenes) with optional **Normalized Attention Guidance (`enable_nag`)**, and reusable `.safetensors` Character/Outfit/Location/Voice RefPacks via `EZ [15]`.
- **📝 Interactive 10-Chapter `EZ [11]` Studio Handbook & 7 Studio Languages**: Live 7-language interactive handbook (`EN | SV | 中文 | 日本語 | ES | DE | FR`) covering all 16 Open-Core nodes + PRO `[17]`, seamless BGM loop & synced A/V fade-out recipes, `continuous_one_shot` monologues, H3 Voice LoRA (`Audio 1.00 / Video 0.00`), `negative_prompts.txt`, 9 PRISM Foundry merge recipes, 7 LoRA combos, SeedVR2 upscaling, and live changelog telemetry.

---

## 🗂️ The Two-Track Sovereign Node Architecture (`16` Free Open-Core / `17` Standalone PRO)

| Node ID | Node Name | Edition | Core Function |
| :--- | :--- | :---: | :--- |
| **`EZ [01]`** | **Canvas & Aspect Ingest** | Free & PRO | Master resolution, aspect ratio, live dynamic system VRAM/RAM probe (`8–80 GB+`) & authoritative `T2I` vs `I2I/I2V` mode |
| **`EZ [02]`** | **Qwen3-VL Story & Timeline Compiler** | Free & PRO | Multimodal VLM compiler with 5s framing isolation, Multi-Scene Cuts & 100% node authority |
| **`EZ [03]`** | **Image Model & Dual-Stage LoRA Splitter** | Free & PRO | Loads Krea 2 / Flux.1 / Illustrious XL + Local-Priority 4-Slot PRISM Orthogonal LoRA stack |
| **`EZ [04]`** | **Krea 2 Three-Stage Keyframe Sampler** | Free & PRO | 3-Stage T2I/I2I + Illustrious XL auto-sampler delivering 100% pure VAE-decoded keyframes |
| **`EZ [05]`** | **Video Engine & Motion LoRA Stack** | Free & PRO | Loads MiniMax H3 / Wan 2.2 / LTXV + HyperFlow 49➔47 remap, INT8 SwiGLU `fc2` hooks, sigma gating & Qwen3-VL bridge |
| **`EZ [06]`** | **Video Director & Keyframe Bridge** | Free & PRO | Synthesizes Start/Mid/End keyframes, 3-Axis choreography, `39+51k` AV clock & dynamic `<Video 1>` token budget |
| **`EZ [07]`** | **Joint AV Temporal Sampler** | Free & PRO | 1-Pass Phase-Locked 5D video + 4D audio sampler with 40 Hz Sound Pack `<Audio 1>` re-voicing & 3D Spike Shield |
| **`EZ [08]`** | **Cinema Vault, SeedVR2 & Spandrel + RIFE** | Free & PRO | Cut-isolated `SeedVR2` (`4n+1`) or pure Spandrel `4x➔2x` upscale + cut-aware RIFE, 75ms AV seam feather & 48kHz mux |
| **`EZ [09]`** | **Neural Anatomy & Motion Physics Dock** | Free & PRO | 6-Zone 12-person anatomical protection & optical-flow motion continuity lock |
| **`EZ [10]`** | **Civitai & Model Hub Controller** | Free & PRO | Built-in Web-Studio with hardware-optimal auto-download (`SeedVR2`/`RIFE`/LoRA) & `Safetensors > GGUF` |
| **`EZ [11]`** | **Studio Note, How-To & 10-Chapter Guide** | Free & PRO | Interactive 7-language, 10-chapter Studio Handbook, PRISM Recipes & live pipeline telemetry |
| **`EZ [12]`** | **Suno MV, Sound Pack Re-Voicing & Whisper ASR** | Free & PRO | 48kHz Suno ingest, Whisper ASR, `🎬 Skapa MV-Prompt ➔ [02]`, 40 Hz Sound Pack timbre swap & 0% Bypass |
| **`EZ [13]`** | **Omni-Reference 5-Slot Studio** | Free & PRO | 100% pure pass-through for 4 image slots (Master, Face-ID, Garment, Env) + Slot 5 Motion Video & RefPacks |
| **`EZ [14]`** | **Pipeline Switchboard & Fast Bypass** | Free & PRO | 1-Click Remote Control (`Image Only` / `Full Studio` / `Video Only`) + 6 live module bypass switches |
| **`EZ [15]`** | **Cinematrix RefPack Builder** | Free & PRO | Encodes multi-slot Character/Outfit/Location/Item/Style & Voice Audio once into `.safetensors` RefPacks (`➔ [13]`) |
| **`EZ [16]`** | **Scene Coverage & Camera Angles** | Free & PRO | Single-shot multi-camera AI coverage (Close-Up Insert, OTS/Reverse, Hero, Overhead, Wide, Follow Motion, 0px Re-Dub) |
| **`EZ [17]`** | **Multitrack Timeline & Vibe-Movie Studio** | **🔒 PRO Only** | **2–4 line Vibe-to-Movie Auto-Scripting ➔ 6-Track NLE (`V1–V3 / A1–A3`), J/L-Cuts, `512x512` Small-Face Refiner & Master QC (`0 bytes` in Freemium)** |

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
| **Dynamic System-Dependent VRAM/RAM Protection** | **✅ Live Probed (8–80 GB+)** | **✅ Live Probed (8–80 GB+)** | **✅ Live Probed (8–80 GB+)** |
| **Studio Node Count & Packaging** | **16 Nodes (`[01]`–`[16]`, `0 bytes` PRO code)** | **All 17 Nodes (`.ezbin` V2 + `EZ [17]`)** | **All 17 Nodes (`.ezbin` V2 + `EZ [17]`)** |
| **`EZ [16]` Single-Shot Scene Coverage & 40 Hz Re-Voicing** | **✅ Included (8 Angle Presets)** | **✅ Included (8 Angle Presets)** | **✅ Included (8 Angle Presets)** |
| **`EZ [17]` 6-Track NLE & Vibe-to-Movie Auto-Scripting** | — *(PRO Exclusive)* | **✅ Full 6-Track NLE (`V1–V3 / A1–A3`)** | **✅ Full 6-Track NLE (`V1–V3 / A1–A3`)** |
| **Max Video Timeline Duration** | **✅ Unlimited Multi-Window** | **✅ Unlimited Multi-Window** | **✅ Unlimited Multi-Window** |
| **J/L-Cuts, `512x512` Small-Face Refiner & `-24 dB` Cinema Bed** | Manual Single-Track (`-24 dB` Bed in `[08]`) | **✅ Automated in `EZ [17]` + `BS.1770` QC** | **✅ Automated in `EZ [17]` + `BS.1770` QC** |
| **VLM System Matrix (`EZ [02]`)** | Editable `system_prompt_light.txt` | **✅ Encrypted `allan_ballan_core.enc`** | **✅ Encrypted `allan_ballan_core.enc`** |
| **Negative Prompts Config (`[02]`–`[07]`)** | Editable Root `negative_prompts.txt` + NAG | **✅ Live Root `negative_prompts.txt` + NAG** | **✅ Live Root `negative_prompts.txt` + NAG** |
| **Included Update Entitlement** | GitHub & ComfyUI Manager | **Perpetual v3.x + 12m Updates & v3 Hotfixes** | **Lifetime All Future Majors (v3.x, v4.x, v5.x+)** |
| **Commercial License Scope** | MIT Open-Source | **Solo Creator / Single Workstation** | **Commercial Agency & Production Studio Rights** |

### ⚡ Official Website, Commercial PRO & Support
- **Official Portal & Editions:** [https://nordicquantumlabs.com](https://nordicquantumlabs.com)
- **Direct First-Party Storefront:** [https://nordicquantumlabs.com/#editions](https://nordicquantumlabs.com/#editions)
- **Support & Creator VIP Desk:** `support@nordicquantumlabs.com` · `vip@nordicquantumlabs.com`
