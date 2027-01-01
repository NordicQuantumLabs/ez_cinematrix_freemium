# 🎬 ComfyUI — EZ Cinematrix Studio Suite (v1.5.22 Free Unlimited 16-Node / PRO v3.10.25 17-Node)

![Version](https://img.shields.io/badge/EZ_Cinematrix-v1.5.22_Open_Core_%7C_PRO_v3.10.25-00f0ff?style=for-the-badge)
![Publisher](https://img.shields.io/badge/Publisher-Nordic_Quantum_Labs-6366f1?style=for-the-badge)
![ComfyUI Registry](https://img.shields.io/badge/ComfyUI_Manager-MIT_Open_Source-10b981?style=for-the-badge)
![Languages](https://img.shields.io/badge/Locales-EN_%7C_SV_%7C_%E4%B8%AD%E6%96%87_%7C_%E6%97%A5%E6%9C%AC%E8%AA%9E_%7C_ES_%7C_DE_%7C_FR-a855f7?style=for-the-badge)

**EZ Cinematrix** (by **Nordic Quantum Labs**) is an end-to-end **16-Node Open-Core (17-Node Commercial PRO) Audio-Reactive Virtual Production, Scene Coverage, Keyframe Image & Unlimited Multi-Window Joint Audio-Video VFX Suite** for ComfyUI. Engineered for zero-spaghetti orchestration and **100% dynamic system-dependent VRAM/RAM scaling (`8 GB – 80 GB+`)** across **Krea 2**, **MOSS-Image 5B**, **Flux.1**, **Illustrious XL / Pony / SDXL**, **MiniMax H3**, **Wan 2.2**, **LTX-2.3**, **ACE-Step 1.5 Turbo**, **Suno v5.5**, **SeedVR2**, and **Qwen3-VL**.

---

## ⚡ Key Highlights

- **🎥 Native `EZ [16] Cinematrix Scene Coverage & Camera Angles` (Included in Free Open-Core & PRO)**: Turn any single AI clip or reference video into complete single-shot multi-camera coverage — **Close-Up Insert**, **Reverse Angle / Over-the-Shoulder (OTS)**, **Low-Angle Hero**, **High-Angle / Overhead**, **Wide Establishing**, **Follow Motion**, **Reaction Close-Up**, and **Zero-Pixel Re-Dub (`0 px` video drift)** — powered by live `<Video 1>` `Ref2VA` identity/wardrobe/lighting preservation.
- **🎞️ PRO-Exclusive `EZ [17] Multitrack Timeline & Vibe-Movie Studio` (`PRO v3.10.25` — `0 bytes` PRO Code in Freemium)**: Write 2–4 lines of natural Swedish or English (*Vibe-to-Movie Auto-Scripting*) and compile a complete **6-Track Non-Linear Editorial Timeline (`V1–V3 / A1–A3`)**: `V1` Master Continuity Spine, `V2` Auto-Coverage Inserts/OTS referencing overlapping `V1` `<Video 1>` below, `V3` AI Shot Bridges + `512x512` Wide-Shot Small-Face Refiner with feathered CIE Lab border-ring color matching, `A1` 40 Hz Sound Pack Dialogue with automatic `0.38s` J-cuts & L-cuts, `A2` Spatial Foley SFX, and `A3` `-24 dB` static cinema-bed Score/Suno BGM (zero `80 ms` pumping) — plus folder-scanned `lead_audio_lora`, preset/custom *Re-Vibe Single Clip*, *Draft ➔ `124f/22ov` Master Finish*, and ITU-R BS.1770 LUFS/Cut QC.
- **🎙️ 40 Hz Phoneme-Locked Sound Pack Re-Voicing, Simultaneous Speech + `-24 dB` Cinema Bed & Synced Cosine A/V Fade-Out (`EZ [12]`, `[02]`, `[06]`, `[07]`, `[08]`)**: Use any Suno track, speech clip, or local `.wav/.mp3` from `EZ [12]` to drive exact **40 Hz lip-sync and syllable timing** while layering **Sound Packs (`<Audio 1>`) + Audio LoRAs** (`Audio: 0.85–1.00 / Video: 0.00`) on the `39 + 51k` AV clock (`75 ms` cosine seam). Short mood clips (e.g. `15s`) in `Cinematic_Story_Soundtrack` mode loop seamlessly via `0.75s` cosine crossfades and sit at a constant **`-24 dB` cinema bed** (`bgm_underlay_volume_db`, `-42` to `-6 dB`, zero pumping) underneath native H3 speech & rain/SFX (`sfx_speech_and_bgm_underlay` or `auto_from_prompt_or_suno`), while `fades out` / `fade to black` synchronizes video and master audio fade-out along one exact cosine curve in `EZ [08]`.
- **🛡️ 100% Dynamic System-Dependent VRAM/RAM & 3D Token Protection (`EZ [01]`, `[06]`, `[16]`, `[17]`)**: Never hardcoded to a fixed GPU threshold — probes live free/total CUDA VRAM (`torch.cuda.mem_get_info`), system RAM, and kernel health at runtime (`8 GB – 80 GB+`) to auto-budget `Ref2VA` `<Video 1>` conditioning resolution, frame stride, and 3D-VAE spatial/temporal tiling on the user's exact machine.
- **⚡ HyperFlow 49➔47 Block Auto-Remap, INT8-SwiGLU-Safe `fc2` Hooks & Qwen3-VL Bridge (`EZ [05]`)**: Modality-isolated Video/Audio/CLIP LoRA engine with automatic 49➔47 block index remapping on pruned HyperFlow models, non-dequantizing INT8 SwiGLU `fc2` forward hooks, per-LoRA sigma window gating, `0.5x` linked-continuation realism damping, and a Qwen3-VL 4B/8B ➔ 32B (`5120`-dim) orthogonal residual projection bridge.
- **🎛️ Native `EZ [14] Pipeline Switchboard & Fast Bypass Remote`**: Switch your entire studio rig between **`🖼️ IMAGE ONLY`**, **`🎬 FULL STUDIO`**, and **`🎞️ VIDEO ONLY (Direct I2V)`** in a single click — plus individual LED toggles for `[02] Qwen3-VL`, `[03-04] Krea 2`, `[05-08] Video`, `[12] Suno Music`, `[13] Omni-Ref`, and `[09] Anatomy Dock`. Zero `rgthree` dependency required.
- **🧬 `v45` Native `SeedVR2` Temporal Video Diffusion Upscaler, Hardware-Optimal Auto-Download & `Safetensors > GGUF` Law (`EZ [08]` & `[10]`)**: Cut-isolated `4n+1` `SeedVR2` temporal video upscaling (`3B`/`7B` + `ema_vae_fp16.safetensors` 3D Causal Video VAE) executed on 24 FPS frames **before** `RIFE` `2x` interpolation, paired with automatic missing-model downloading (`SeedVR2`, `RIFE`, Base, LoRA) and strict `.safetensors > .gguf` priority requiring explicit active opt-in for `.gguf`-only assets.
- **🎵 Local `ACE-Step 1.5 Turbo` Music/Vocal Generator, 1-Click Suno Storyboard & Strict H3 Voice-Pack `[05]` vs ACE-Step `[12]` Boundary (`EZ [12]` & `[10]`)**: Generate 100% local full-band music & vocals via **ACE-Step 1.5 Turbo** (AIO or Split Checkpoint/VAE/`Qwen3-0.6B/1.7B/4B` encoders, `acestep_lora_name`, Audio Outpaint / Extend Song, and `AUDIO` (`AUD_`) routing from `EZ [10]`) or fetch 48 kHz Stereo Suno v4/v5.5 masters + Whisper ASR timestamps and click **`🎬 Skapa MV-Prompt ➔ [02]`** (`Story-MV` or `Scen-MV`). Enforces a crystal-clear modality boundary: **MiniMax-H3 Voice-Pack / Singing-Voice LoRAs** (`Audio/`, `vocal_lora`, `audio_in`/`a_attn`/`a_block`) belong strictly in **`EZ [05]`** (`Audio: 0.85–1.00 / Video: 0.00`), whereas **`acestep_lora_name` in `EZ [12]`** is exclusively for native ACE-Step 1.5 music/vocal LoRAs.
- **🔬 Zero-Collage Multi-Ref `EZ [15]` RefPack Synthesis, `MOSS-Image 5B` Auto-Detect, `5D [6562, 96]` Parity & Root `negative_prompts.txt` (`EZ [01]–[04]`, `[06]–[07]`, `[13]`, `[15]`)**: Header-first **`MOSS-Image 5B` (AuraFlow / DMD2 Turbo & Native Edit)** auto-configuration in `EZ [03]`/`[04]`, clean unified `denoise = 1.0` diffusion synthesis for RefPack & Multi-Ref wardrobe/location swaps (`0 px` 2D cutout paste, zero regional `noise_mask` collage splice, foreign-person scrubbing on `Slot [4]`), default **`EZ [04].keyframe_image ➔ EZ [15].character_1`** capture wiring (preserving dedicated `LoadImage` nodes in *Standalone RefPack Rig*), **5D odd-dimension RefPack padding (`PackedLayout [6562, 96]` parity)** in `EZ [06]`/`[07]`, pure Spandrel `4x➔2x` (`enable_frequency_polish = false` default), and live hot-reloaded **`negative_prompts.txt`** (`somber_anti_laugh_guard`).
- **🎭 `v211` `CharacterFrame` ≠ `Last Frame` Separation, Unified Character Tags & Sequencer Studio Character Bank (`EZ [02]`, `[06]`, `[08]`, Multi-Prompt Sequencer)**: Strictly separates **Last Frame** (0-hop motion/camera continuity in `EZ [01] source_image`) from **`CharacterFrame`** (latest sharp frontal/3-4 face + outfit anchor found by backward scanning each completed scene via `InsightFace buffalo_l` + Laplacian sharpness, with OpenCV Haar fallback, staged as `*_char_frame.png` in `EZ [13] Slot 2`). Supports unified character tags (`<Character N>`, `<Subject N>`, `<Main_Subject N>`, `<Char N>`, `<Karaktär N>`), mapped to `<Subject N>` only for `Ref2VA` and cleanly stripped before CLIP/T5/Krea-2/I2VA while preserving `<d>...</d>` dialogue. **Freemium Open-Core** includes full automatic `CharacterFrame` extraction for 1 primary hero (`char_1`); **PRO** unlocks multi-character (`<Character 1..N>`) with 512-d InsightFace cosine disambiguation and an interactive **Lock / Pin / Replace** Character Bank gallery.
- **📝 Interactive 10-Chapter `EZ [11]` Studio Handbook & 7 Studio Languages**: Live 7-language interactive handbook (`EN | SV | 中文 | 日本語 | ES | DE | FR`) covering all 16 Open-Core nodes + PRO `[17]`, `CharacterFrame` ≠ `Last Frame` & Character Bank, local ACE-Step 1.5 Turbo & Suno MV, H3 Voice-Pack LoRAs (`[05]`) vs ACE-Step LoRAs (`[12]`), MOSS-Image 5B, Zero-Collage RefPack synthesis & `[04]➔[15]` wiring, seamless `-24 dB` BGM loop & synced A/V fade-out, 9 PRISM recipes, 7 LoRA combos, SeedVR2 upscaling, 7-Station Model Foundry, and live changelog telemetry.

---

## 🗂️ The Two-Track Sovereign Node Architecture (`16` Free Open-Core / `17` Standalone PRO)

| Node ID | Node Name | Edition | Core Function |
| :--- | :--- | :---: | :--- |
| **`EZ [01]`** | **Canvas & Aspect Ingest** | Free & PRO | Master resolution, aspect ratio, live dynamic system VRAM/RAM probe (`8–80 GB+`) & authoritative `T2I` vs `I2I/I2V` mode |
| **`EZ [02]`** | **Qwen3-VL Story & Timeline Compiler** | Free & PRO | Multimodal VLM compiler with 5s framing isolation, Multi-Scene Cuts & 100% node authority |
| **`EZ [03]`** | **Image Model & Dual-Stage LoRA Splitter** | Free & PRO | Loads Krea 2 / MOSS-Image 5B / Flux.1 / Illustrious XL + Local-Priority 4-Slot PRISM Orthogonal LoRA stack |
| **`EZ [04]`** | **Krea 2 Three-Stage Keyframe Sampler** | Free & PRO | 3-Stage T2I/I2I + MOSS-Image / Illustrious XL auto-sampler delivering 100% pure zero-collage keyframes |
| **`EZ [05]`** | **Video Engine & Motion LoRA Stack** | Free & PRO | Loads MiniMax H3 / Wan 2.2 / LTXV + HyperFlow 49➔47 remap, INT8 SwiGLU `fc2` hooks, H3 Voice-Pack LoRAs & Qwen3-VL bridge |
| **`EZ [06]`** | **Video Director & Keyframe Bridge** | Free & PRO | Synthesizes Start/Mid/End keyframes, 3-Axis choreography, `39+51k` AV clock & 5D RefPack `[6562, 96]` parity |
| **`EZ [07]`** | **Joint AV Temporal Sampler** | Free & PRO | 1-Pass Phase-Locked 5D video + 4D audio sampler with 40 Hz Sound Pack `<Audio 1>` re-voicing & 3D Spike Shield |
| **`EZ [08]`** | **Cinema Vault, SeedVR2 & Spandrel + RIFE** | Free & PRO | Cut-isolated `SeedVR2` (`4n+1`) or pure Spandrel `4x➔2x` upscale + cut-aware RIFE, 75ms AV seam feather & 48kHz mux |
| **`EZ [09]`** | **Neural Anatomy & Motion Physics Dock** | Free & PRO | 6-Zone 12-person anatomical protection & optical-flow motion continuity lock |
| **`EZ [10]`** | **Civitai & Model Hub Controller** | Free & PRO | Built-in Web-Studio (`IMAGE` / `VIDEO` / `AUDIO` `AUD_`) with hardware-optimal auto-download & `Safetensors > GGUF` |
| **`EZ [11]`** | **Studio Note, How-To & 10-Chapter Guide** | Free & PRO | Interactive 7-language, 10-chapter Studio Handbook, PRISM Recipes & live pipeline telemetry |
| **`EZ [12]`** | **Suno MV, Local ACE-Step 1.5 & Re-Voicing** | Free & PRO | Local ACE-Step 1.5 Turbo (`acestep_lora_name`), 48kHz Suno ingest, Whisper ASR, `🎬 Skapa MV-Prompt ➔ [02]` & 40 Hz Re-Voicing |
| **`EZ [13]`** | **Omni-Reference 5-Slot Studio** | Free & PRO | Pure 4-slot reference pass-through (Master, Face-ID, Garment, Env), Zero-Collage RefPack synthesis & Slot 5 Motion Video |
| **`EZ [14]`** | **Pipeline Switchboard & Fast Bypass** | Free & PRO | 1-Click Remote Control (`Image Only` / `Full Studio` / `Video Only`) + 6 live module bypass switches |
| **`EZ [15]`** | **Cinematrix RefPack Builder** | Free & PRO | Encodes Character (`[04]➔[15]` default wire), Outfit, Location, Item, Style & Voice Audio into `.safetensors` RefPacks (`➔ [13]`) |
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
| **Sequencer `CharacterFrame` ≠ `Last Frame` & Character Bank** | **✅ 1 Primary Hero (`char_1`, Auto)** | **✅ Multi-Character (`1..N`) + 512-d Cosine + Lock/Pin/Replace** | **✅ Multi-Character (`1..N`) + 512-d Cosine + Lock/Pin/Replace** |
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
