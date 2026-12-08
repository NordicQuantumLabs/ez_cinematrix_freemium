# 🎬 EZ Cinematrix Core Suite PRO v3.10.0 (Freemium v1.5.0) — Official Studio Manual & Architecture Guide

**Default Interface Locale:** `EN` (English — switchable live to `SV`, `JA`, `ES`, `DE`, `FR`, `ZH` via the `🌐 EN` pill on any node header or right-click menu).  
**Target Hardware Profile:** Windows 11 / Linux • NVIDIA RTX 5070 Ti / RTX 4090 / RTX 3090 (12 GB – 24 GB+ VRAM) • AMD Ryzen 7 9800X3D.

---

## ⚡ 1. Quick Start, Local-Priority Shield & 1-Click Auto-Wire (`[01]` ➔ `[14]`)

1. **1-Click Full Pipeline Setup:**  
   Right-click any EZ Cinematrix node on the ComfyUI canvas and select:  
   `⚡ Auto-Skapa & Koppla hela EZ Cinematrix-flödet (1-Klick)`  
   This automatically spawns, arranges, and wires all **14 EZ Cinematrix nodes**:
   - **`🌐 EZ [10] Civitai Asset Browser, Recipe Hub & Download Manager`**
   - **`📝 EZ [11] Studio Notes, How-To & Interactive 10-Chapter Model Handbook`**
   - **`🎵 EZ [12] Suno Music Video, 1-Click Lyrics-to-MV Storyboard, Whisper ASR & Strict Bypass`**
   - **`🖼️ EZ [13] Omni-Reference Load Image & Video Studio (5-Slot Pure Pass-Through)`**
   - **`🎛️ EZ [14] Pipeline Switchboard & Fast Bypass Remote (`Image Only` / `Full Studio` / `Video Only`)`**
   - **`📐 EZ [01] Canvas Ingest, Multi-Ref & Aspect Ratio Pad`**
   - **`🧠 EZ [02] Qwen3-VL Timeline, Style & Prompt Compiler`**
   - **`🧬 EZ [03] Krea 2 / Flux / Illustrious XL Dual-Stage Image Model & LoRA Splitter`**
   - **`🎨 EZ [04] Krea 2 Three-Stage Keyframe Sampler (T2I & I2I — 100% Pure VAE Signal)`**
   - **`🎞️ EZ [05] MiniMax H3 / Wan 2.2 / LTXV Video Engine & LoRA Stack`**
   - **`🎬 EZ [06] Video Director, Timeline Cuts & Multi-Segment Guide`**
   - **`⚡ EZ [07] Joint Audio+Video Temporal Sampler (1-Pass Phase-Locked Lip-Sync & MiniPyAV Live HUD)`**
   - **`🏛️ EZ [08] Cinema Vault, SeedVR2 Temporal Diffusion, 100% Pure Spandrel 4x➔2x Upscale & Cut-Aware RIFE IFNet`**
   - **`🦴 EZ [09] Neural Anatomy & Skeletal Rigging Lock Dock`**

2. **Clean Signal, Local-Priority LoRA Shield & Resolution Routing (`[01]` ➔ `[03]`, `[04]`, `[05]`, `[06]`, `[09]`, `[10]`):**  
   - **Local-Priority LoRA Protection (`remote_hub_mode = local_priority` in `[03]` & `[05]`):** Your local model and LoRA selections inside `EZ [03]` and `EZ [05]` (`[SKYDD] LOKALA VAL VINNER`) always take priority over leftover selections in `EZ [10]` (`[10]` only fills slots explicitly set to `None` unless you switch `remote_hub_mode` to `hub_override`).
   - **Resolution Routing (`base_width`/`base_height` vs `final_width`/`final_height`):**
     - `base_width` and `base_height` from `EZ [01]` wire **only** to `EZ [03]` and `EZ [04]` (for Stage 1 base sampling prior to latent upscaling). Never wire `base_width`/`base_height` to `EZ [06] Video Director`.
     - `final_width` and `final_height` from `EZ [01]` wire to `final_width`/`final_height` on `EZ [04]` **AND** to `video_width`/`video_height` on `EZ [06] Video Director` so the video engine always matches the full upscaled keyframe resolution.
   - `EZ [03]` connects `stage1_model`, `stage2_model`, `image_clip`, and `image_vae` to `EZ [04]`, while `EZ [02]` connects `krea2_image_prompt` and `adaptive_negative_prompt` directly to `EZ [04]`. The two orange fallback `CONDITIONING` ports (`positive` / `negative`) between `[03]` and `[04]` are intentionally left disconnected during 1-Click Auto-Wire unless you use custom external conditioning nodes.

---

## 🎵 2. EZ [12] Suno Music Video, 1-Click Lyrics-to-MV Storyboard (`🎬 Skapa MV-Prompt ➔ [02]`), `v44` 1-Pass Lip-Sync & Strict Bypass (`v40` + `v42` + `v44`/`v45`)

1. **Suno v3–v5.5 48 kHz Stereo Master Ingest & Local Whisper ASR:**  
   - Paste any Suno song URL (`https://suno.com/song/...` or `/s/...`) and click **`⬇️ Hämta Låt & Text`** (or select a local `.wav`/`.mp3`/`.flac` file). `EZ [12]` resolves the Suno CDN stream, decodes a **48 kHz Stereo Master** audio tensor, extracts exact BPM/transient beat markers, and runs local `faster-whisper` / `openai-whisper` speech-to-text alignment when lyrics lack timestamps.
2. **1-Click Lyrics-to-Music-Video Storyboard Generator (`v42`/`v45` — `🎬 Skapa MV-Prompt ➔ [02]`):**  
   - Choose **`📜 Story-MV`** (continuous narrative arc across `[Verse]` ➔ `[Chorus]` ➔ `[Bridge]` ➔ `[Outro]`) or **`⚡ Scen-MV`** (beat-driven performance & visual montage) in the `EZ [12]` HUD (or via the `lyrics_to_mv_prompt_mode` widget).
   - Click **`🎬 Skapa MV-Prompt ➔ [02]`** to deterministically translate your song lyrics (`lyrics_override` or fetched Suno lyrics) into a camera-ready multi-scene visual storyboard (`[00:00 - 00:05] Shot 1: ...`) and push it **directly into `EZ [02].user_input`** while automatically switching `EZ [02].audio_mode` (`vocal_song` for vocal songs, `sfx_only` for `[Instrumental]` tracks) and honoring `EZ [01]` `generation_mode` + `[01]`/`[13]` active character references.
   - **Zero Karaoke / Zero Fake TTS Rule:** All raw lyric lines are wrapped solely as silent lip-sync timing cues (`visual motif inspired by ...`) so `Qwen3-VL` and `MiniMax H3` never render burned-in subtitle/karaoke text and never synthesize spoken TTS over your 48 kHz Suno master!
   - **6th Output Pin (`music_video_prompt`):** `EZ [12]` also exposes `music_video_prompt` (`STRING`) directly on pin 6 for inspection or manual routing.
3. **1-Pass Phase-Locked Joint AV Lip-Sync (`v44`):**  
   - Vocals, rap, `Spoken_Word` dialogue, local `.wav/.mp3` files, and `Slot [5]` reference video audio execute on an uninterrupted 1-pass MiniMax H3 Joint AV trajectory (`audio_noise_mask = 0.0`, zero synthetic `vis_cpu` box perturbation) with automatic closed-mouth rest during silent intervals.
4. **Strict 0% Bypass & Mute Isolation (`v40`):**  
   - Setting `EZ [12]` to ComfyUI **Bypass (`Ctrl+B` / `mode=4`)**, **Mute (`mode=2`)**, or turning OFF **`[12] Suno Music`** in `EZ [14] Switchboard` enforces **100% signal isolation**: `0` Suno audio frames, `0` lyrics, and `0` BPM/cut metadata leak into `EZ [02]`, `EZ [06]`, `EZ [07]`, or `EZ [08]`. Even if a Suno URL remains typed inside `[12]`, `EZ [02]`/`[06]`/`[07]` cleanly revert to native MiniMax H3 32 kHz studio audio!

---

## 🖼️ 3. EZ [13] Omni-Reference 5-Slot Studio (`v41` 100% Pure Reference Pass-Through) & EZ [14] Switchboard

`EZ [13]` consolidates **4 reference image slots (`[1]–[4]`)** and **1 reference video + audio slot (`[5]`)** into a single studio hub following the **`v41 Pure Model Signal` Law**:

### 🎯 `v41` 100% Unaltered Reference Pass-Through (Zero Collage / Zero Synthetic Skin Tint)
- **Zero Pre-Bake Pixel Collage:** Every active reference slot (`Slot [1]` Master/Pose, `Slot [2]` Face/Character Identity, `Slot [3]` Clothing/Armor, `Slot [4]` Environment/Background, and `Slot [5]` Reference Video Frame) is passed **100% unaltered** as clean, separate reference tensors (`reference_images_list` + `master_composite_image`) directly to `Qwen3-VL [02]`, `Krea 2 [04]`, and `MiniMax H3 Ref2VA [06]/[07]`.
- No synthetic pixel-blending collages, LAB skin-color overwrites, or pre-diffusion blurs are ever painted onto your reference images. When `Slot [5]` (Reference Video) is active alongside `Slot [1]`, `Slot [1]` supplies clean `<Subject 1>` character identity while `Slot [5]` supplies the live scene frame, motion trajectory (`reference_motion_video`), and optional reference audio (`reference_video_audio`).
- **Authoritative `EZ [01]` `generation_mode` & Suno MV Reference Sync (`v45`):** Selecting `T2I (Empty Canvas)` in `EZ [01]` strictly blocks upstream reference images regardless of ComfyUI execution order (`[13] ➔ [01]` or `[01] ➔ [13]`), while `I2I / I2V (Use Source Image)` in `[01]` is never clobbered by an empty `[13]`, and `EZ [12]` Suno MV compilation (`Auto`) automatically detects active references in `[01]` or `[13]` to preserve character identity.

### 🎬 Reference Video Streaming, Blind Event-to-Prompt, Timed Entry & Zero-Hardcode 3D Pose-Bridge (`slot5_reference_video`, `v47`–`v49`)
- **Supported Formats & Zero File-Size Limit:** `.mp4`, `.mkv`, `.webm`, `.mov`, `.avi`, `.gif`, `.webp` via streaming `PyAV`/`OpenCV` seek directly to `slot5_start_offset_sec`.
- **Duration & Timed Entry (`slot5_duration_mode` + `slot5_timeline_entry_sec`):**
  - `slot5_duration_mode`: `follow_master_duration` *(Default — syncs automatically to `master_duration` in `[02]`/`[12]`)*, `custom_seconds`, or `match_full_reference_video`.
  - `slot5_timeline_entry_sec` (`0.0–300.0s`): Keep at `0.0` to start the reference action at `00:00`, or set `> 0.0` (e.g. `10.0s` on a `20s` timeline) so `<Main_Subject 1>` first performs your base `EZ [02]` / `EZ [12]` Suno vocal prompt (`0–10s`), then smoothly phases in the `Slot [5]` event at `Shot 3` without a hard cut!
- **💡 Tips & Tricks — Choosing `slot5_focus_mode` & Universal Spatial Affordance (`v49`):**
  1. **`VLM_Action_And_Event_To_Prompt_Only (Pure Prompt Motion & Events — Zero Latent Bleed)`**: 100% blind 2-pass Qwen3-VL choreography/event extraction (`Pass A ➔ Pass B`) with **0% 3D-VAE pixel/silhouette bleed** — ideal when `Slot [5]` features a different person, camera crop, or environment.
  2. **`Hybrid_VLM_Event_Prompt + Gentle_Latent_Pulse (Prompt Story + Soft Timing)`**: Pairs blind VLM event storytelling with a gentle `0.22x` latent timing pulse.
  3. **`Latent_3DVAE_Motion_Capture + RCNN_Centroid_Align (Optimal MoCap)`** (`slot5_motion_strength = 0.55–0.75`): Chroma-neutral (`Cr/Cb = 0`) 3D-VAE MoCap + cosine pose ramp (`cross_slot_pose_divergence`) + **Adaptive State-Shift VL Lock** (switches `Qwen3-VL 32B` in `[07]` to `self._handoff_kf` across post-shift windows so state/wardrobe/posture transitions never snap back to `Frame 0`).
  4. **Continuous 3D Pose-Bridge & Universal Spatial Affordance (`v49`)**: Any 3D posture difference between `Slot [1]` and `Slot [5]` (e.g. standing upright ➔ kneeling, leaning forward, on hands and knees, or reclining) automatically unlocks **Smooth Center-of-Mass Framing Follow** from `slot5_timeline_entry_sec`. If you name a support prop in `EZ [02]` (*"onto a bed"*, *"against a car"*), `<Main_Subject 1>` uses it; if omitted, `Qwen3-VL` uses a visible physical structure in `Slot [1]` (wall, pillar, car, railing) or transitions directly onto the existing floor/ground plane via biomechanical self-support (**zero hallucinated furniture**).

### 🎛️ EZ [14] Cinematrix Pipeline Switchboard (Remote Control)
- Provides 1-click studio mode buttons (`full_studio_image_and_video`, `image_only_krea2_studio`, `video_only_direct_i2v`, `custom_manual_switches`), 6 individual module bypass switches, and Tier 1–4 GPU/CPU thermal protection with 0 MB wasted VRAM.

---

## 🧠 4. EZ [02] & EZ [06] 3-Axis Universal Director, `v40` 5s Framing Isolation & Multi-Act Continuity

1. **System Prompt Licensing (`allan_ballan_core.enc` vs `system_prompt_light.txt`):**
   - When a valid PRO license is present (`signature.enc` or `CONFIG/devops_master_license.enc`), `EZ [02]` decrypts `allan_ballan_core.enc` in RAM (`PRO_LICENSED // allan_ballan_core.enc`). Without a license, `EZ [02]` runs 100% cleanly on `system_prompt_light.txt` (`FREEMIUM_LIGHT // system_prompt_light.txt`) with unlimited multi-window video duration.
2. **Universal 5-Second Framing Isolation & Post-Cut Tail Continuity (`v40` in `EZ [02]` & `EZ [06]`):**
   - **Per-Window Framing Isolation:** Camera framing cues (`wide shot`, `medium shot`, `close-up`, `low-angle`) inside `[Shot k]` are strictly isolated to their own 5-second window so a close-up in Shot 2 never bleeds into Shot 1 or Shot 3.
   - **Post-Cut Continuity Anchor:** Whenever `[CUT]` triggers on `EZ [06]`, `EZ [07]` resets optical-flow carry-over across the hard cut while anchoring subsequent continuous windows (`Window k+1`) to the **decoded tail frame of the new scene** rather than drifting back to `Frame 0` of Scene 1.
3. **3-Axis Universal Director (`subject_stance`, `choreography_style`, `camera_trajectory_arc`):**
   - **Axis 1 (`subject_stance`):** `Auto`, `Standing / Upright`, `Sitting / Seated`, `Lying / Reclining`, `Kneeling / Crouched`, `Vehicle / Cockpit Seated`, `Multi-Character Mixed`.
   - **Axis 2 (`choreography_style`):** `Auto`, `Beat-Synced Dance`, `Forward Sprint / Chase`, `Social / Tavern / Dialogue`, `Epic Melee Battle`, `NSFW Solo / Duo / Group`, `Vehicle Entry & Takeoff`.
   - **Axis 3 (`camera_trajectory_arc`):** Pure Backward Tracking (`Low->High`, `Mid->Low`, `High->Mid`, `Level`), `Outro: Backward Track ➔ 180° Follow`, and `Crane Ascent`.
4. **Multi-Act Story Progression (`->`, `➔`, `then`, `sedan`) & True Static Camera Lock (`static_camera_lock`):**
   - Multi-stage prompts split automatically into chronological acts across `[MM:SS - MM:SS]` segments, while `allow_camera_movement = false` enforces `static_camera_lock = True` (`motion_bucket_id = 0`) for rock-steady tripod shots.
5. **External Root `negative_prompts.txt` (Zero Hardcoded Node Defaults), Separate Image/Video Negatives & Optional NAG (`[02]`, `[03]`, `[04]`, `[06]`, `[07]`):**
   - **Zero Hardcoded Negatives:** All automatic negative prompts across `EZ [02]`, `EZ [03]`, `EZ [04]`, and `EZ [06]` are loaded **LIVE** from **`negative_prompts.txt`** in the root folder (`ez_cinematrix_core/negative_prompts.txt`). Edit and save any of its 7 INI sections (`[IMAGE_NEGATIVE]`, `[VIDEO_NEGATIVE]`, `[ANATOMY_AND_SUBJECT_GUARDS]`, `[AUDIO_AND_CAMERA_GUARDS]`, `[STYLE_NEGATIVES]`, `[ARCH_NEGATIVES]`, `[DIRECTOR_OVERRIDES]`) without restarting ComfyUI. Clearing any key disables that rule cleanly with zero hidden fallback strings.
   - **Weight-Free DiT Syntax & Separate Image vs. Video Channels:** Legacy SD1.5 weight wrappers (`:1.8`–`:1.95`) and CJK Wan spam are eliminated to prevent dark skin blotches on Krea 2 / Flux / MOSS. `EZ [02]` exposes separate **`image_negative_prompt`** (lean image guard for `[03]`/`[04]`) and **`video_negative_prompt`** (temporal limb-continuity & anti-drift guard for `[06]`/`[07]`) both as open `STRING` pins and as dual tabs inside the Negative Prompt Drawer.
   - **Optional NAG (`enable_nag`, `nag_scale`, `nag_tau`, `nag_alpha` in `EZ [04]` & `EZ [07]`):** Enable Normalized Attention Guidance (NAG) when running `CFG = 1.0` Turbo checkpoints so separate image and video negatives actively steer quality without contrast burn.

---

## 🎨 5. EZ [04], EZ [07] & EZ [08] `v41` Pure Model Signal, Pure Spandrel 4x➔2x Upscale & Cut-Aware RIFE

`EZ [04]`, `EZ [07]`, and `EZ [08]` enforce **`v41 Pure Model Signal`** — trusting your trained diffusion and neural upscaler weights without hidden pixel-painting filters:
- **`EZ [04]` 3-Stage Keyframe Pipeline (100% Pure VAE Decode):** Runs Stage 1 Base Composition ➔ Latent Upscale (`handoff_percent = 60.00`) ➔ Stage 2 PRISM Turbo-Shielded LoRA ➔ Stage 3 Detail Polish (`stage3_handoff_percent = 90.00`) and outputs the **100% pure VAE-decoded tensor** (`0%` post-VAE bilateral blur, `0%` unsharp halos, `0%` synthetic grain overlays). Also auto-detects **Illustrious XL / Pony / SDXL** (`28 steps, CFG 5.5, euler_ancestral + karras`, or `8 steps, CFG 1.2` with DMD2).
- **`EZ [07]` Manifold-Preserving Beat Velocity Gain & 3D Spike Shield:** Amplifies motion on audio transients strictly along the model's predicted velocity manifold while guarding against 24-channel FP8/NVFP4 NaN/outlier spikes.
- **`EZ [08]` `SeedVR2` Temporal Video Diffusion Upscaler, 100% Pure Spandrel 4x➔2x & Cut-Aware RIFE (`v41` + `v45`):**
  - **Native `SeedVR2` Temporal Video Diffusion (`models/SEEDVR2/`):** Select `SEEDVR2/seedvr2_ema_3b_fp8_e4m3fn.safetensors` (16 GB VRAM sweet spot) or `SEEDVR2/seedvr2_ema_7b_fp8_e4m3fn.safetensors` + `ema_vae_fp16.safetensors` (3D Causal Video VAE) in `upscale_model_name` (default remains `None` for 100% backward compatibility). Runs cut-isolated `4n+1` temporal diffusion batches on 24 FPS frames **before** `RIFE` `2x` optical-flow interpolation (`24 ➔ 48 FPS`) with zero fake bicubic/Lanczos fallback.
  - **100% Pure Spandrel `2x`/`4x` Upscale:** `4x-ClearRealityV1.pth` / `4x-UltraSharp.pth` (`4x➔2x` Supersampling) outputs **100% pure neural Spandrel pixels** (previously blended 85%/15% with cubic interpolation; now 100% undiluted neural output).
  - **`enable_frequency_polish = false` *(New Default)*:** Synthetic high-pass pixel sharpening is **OFF by default** so both 2D Anime cel surfaces and photoreal skin retain natural model micro-texture. Enable `1x-ITF-SkinDiffDetail-Lite-v1.pth` + `enable_frequency_polish = true` (`0.15–0.20`) only as an explicit opt-in for extreme close-up skin pores.
  - **Cut-Aware RIFE `IFNet` (`hard_cut_pair_indices`):** Native PyTorch `rife47.pth`/`rife49.pth` 2x frame interpolation (`24 ➔ 48 FPS`) automatically skips interpolation across `[CUT]` boundaries so zero ghost-morph frames appear between scenes, then muxes lossless-sync AAC audio + `-f ffmetadata` long-form prompt tags via PyAV/FFmpeg.

---

## 🌐 6. EZ [10] Civitai & HuggingFace Hub, Hardware-Optimal Auto-Download & 🛡️ `Safetensors > GGUF` Law

- **Curated `SeedVR2` & `RIFE` Presets + Auto-Download (`auto_download_missing_models = true`):** `EZ [10]` and `EZ [08]` automatically verify and fetch missing selected models, LoRAs, `SeedVR2` (`numz/SeedVR2_comfyUI` + mandatory `ema_vae_fp16.safetensors`), and `RIFE` (`rife49.pth`), automatically choosing hardware-optimal precision (`FP8` on 16 GB RTX 5070 Ti; `FP16`/`BF16` on 24 GB+).
- **Strict `Safetensors > GGUF` Priority + Active Opt-In:** `.safetensors` weights are always prioritized ahead of `.gguf`. Silent `.gguf` auto-downloads are strictly blocked — `.gguf`-only repositories require an explicit 2-click inline user confirmation (`allow_explicit_gguf`).
- **Separated Download vs. Send Actions (`EZ [10]`):** Use **`⬇️ Download Only`** to fetch checkpoints/LoRAs to disk in the background with live `MB/s` and `ETA` telemetry, or **`📤 Auto-Slot` / `📤+B1..B3` / `📤+V1..V3` / `📤➔[08]`** to populate slots in `[03]` / `[05]` / `[08]`.
- **Self-Healing Safetensors Guard (`EZ [03]` & `EZ [05]`):** Validates binary `.safetensors` headers and tensor byte offsets before load, quarantining truncated downloads (`.corrupt_part`) so `MetadataIncompleteBuffer` never crashes ComfyUI.

---

## 📝 7. EZ [11] Studio Note & Interactive 10-Chapter Handbook Window (`v43`–`v49`)

- Click **`🗖 OPEN HANDBOOK WINDOW`** in `EZ [11]` (or click any tab directly on the node) to browse **all 10 live Studio Chapters** in **7 languages (`EN | SV | JA | ES | DE | FR | ZH`)**:
  - `All` • `1. Pipeline [01]-[14]` • `2. Suno MV [12]` (`v42` Lyrics-to-MV + `v44` Lip-Sync + Bypass) • `3. PRISM & Models` • `8. PRISM Recipes` (9 Foundry Merges + 7 LoRA Combos) • `4. Upscale [08]` (`v45` SeedVR2 + `v41` Pure Spandrel) • `5. Tips & Tricks` (`v47`–`v49` Slot [5] Blind Event-to-Prompt, Timed Entry, 3D Pose-Bridge, Universal Spatial Affordance & `v40` 5s Isolation) • `6. Omni [13/14]` (`v45` [01] Mode Authority + `v41` Pure Pass-Through + `v49` Slot-5 Pose-Bridge) • `7. Basics & Foundry` • `10. Changelog` (`v3.5 ➔ v3.10.0`) • `Text Output` • `Scratchpad`.
- Changing `topic_preset` or `note_locale` updates both the interactive reader and `compiled_guide_markdown` (`STRING` output) immediately without running the diffusion queue.

---

## 💎 8. PRISM Spectral SVD Subspace Alignment, Turbo-Shield & EZ Model Foundry

1. **PRISM Multi-LoRA Subspace Orthogonalization (`EZ [03]` & `EZ [05]`):** Projects secondary LoRAs (`Slot 2..4`) and external Turbo LoRAs orthogonally away from your `Slot 1` Primary Anchor via **Reduced QR + Core $r \times r$ SVD**, while **`EZ-03/EZ-05-TURBO-GUARD`** automatically disables external Turbo LoRAs when a pre-distilled checkpoint (`SingularityV2_PRISM2`, `PikaFlex`, `FastH3`, `DMAD`) is loaded.
2. **5-Station DevOps Model Foundry (`EZ_BACKEND/ez_model_foundry_engine.py`):** Provides Qwen3-VL dataset auto-captioning, LoRA/DoRA training, **PRISM Gold Epoch Selection ($H_{\text{eff}}$)**, **9 Surgical `PRISM_ORTHOGONAL_SVD` Merge Recipes** (with `I64` alpha decoding and unilateral H3 audio-key stripping on visual merges), and Blackwell `NVFP4` / `Int8 ConvRot` quantization.
