# 🎬 EZ Cinematrix Core Suite PRO v3.12.15 (Freemium v1.7.15) — Official Studio Manual & Architecture Guide

**Default Interface Locale:** `EN` (English — switchable live to `SV`, `JA`, `ES`, `DE`, `FR`, `ZH` via the `🌐 EN` pill on any node header or right-click menu).  
**Target Hardware Profile:** Windows 11 / Linux • **100% Dynamic System-Dependent VRAM/RAM Auto-Budgeting (`8 GB – 80 GB+`, live CUDA/RAM probed at runtime — never hardcoded)** • Tested on NVIDIA RTX 5070 Ti / RTX 4090 / RTX 3090 & AMD Ryzen 7 9800X3D.

---

## ⚡ 1. Quick Start, Local-Priority Shield & 1-Click Auto-Wire (`[01]` ➔ `[16]` Open-Core + PRO `[17]`)

1. **1-Click Full Pipeline Setup:**  
   Right-click any EZ Cinematrix node on the ComfyUI canvas and select:  
   `⚡ Auto-Skapa & Koppla hela EZ Cinematrix-flödet (1-Klick)`  
   This automatically spawns, arranges, and wires the **16 Open-Core EZ Cinematrix nodes (`[01]`–`[16]`)** — plus **PRO-Exclusive `EZ [17]`** in Standalone PRO (`0 bytes` of PRO `[17]` code in Freemium):
   - **`🌐 EZ [10] Civitai Asset Browser, Recipe Hub & Download Manager`**
   - **`📝 EZ [11] Studio Notes, How-To & Interactive 10-Chapter Model Handbook`**
   - **`🎵 EZ [12] Suno & Local ACE-Step 1.5 Music Studio, 1-Click Lyrics-to-MV Storyboard, 40 Hz Sound Pack Re-Voicing, Whisper ASR & Strict Bypass`**
   - **`🖼️ EZ [13] Omni-Reference Load Image & Video Studio (5-Slot Pure Pass-Through + Zero-Collage RefPacks)`**
   - **`🎛️ EZ [14] Pipeline Switchboard & Fast Bypass Remote (`Image Only` / `Full Studio` / `Video Only`)`**
   - **`📦 EZ [15] Cinematrix RefPack Builder (Multi-Slot Character/Outfit/Location/Voice .safetensors Packager)`**
   - **`🎥 EZ [16] Cinematrix Scene Coverage & Camera Angles (Single-Shot Multi-Camera Inserts/OTS/Hero/0px Re-Dub — Free & PRO)`**
   - **`🎞️ EZ [17] Multitrack Timeline & Vibe-Movie Studio — PRO (PRO-Exclusive 6-Track Vibe-to-Movie Auto-Scripting NLE)`**
   - **`📐 EZ [01] Canvas Ingest, Multi-Ref, Dynamic System VRAM Probe & Aspect Ratio Pad`**
   - **`🧠 EZ [02] Qwen3-VL Timeline, Style & Prompt Compiler`**
   - **`🧬 EZ [03] Krea 2 / Flux / MOSS-Image 5B / Illustrious XL Dual-Stage Image Model & LoRA Splitter`**
   - **`🎨 EZ [04] Krea 2 / MOSS-Image Three-Stage Keyframe Sampler (T2I, I2I & Zero-Collage Multi-Ref — 100% Pure VAE Signal)`**
   - **`🎞️ EZ [05] MiniMax H3 / Wan 2.2 / LTXV Video Engine, HyperFlow 49➔47 Remap & INT8-SwiGLU LoRA Stack`**
   - **`🎬 EZ [06] Video Director, Timeline Cuts, `39+51k` AV Clock & Dynamic `<Video 1>` Token Budget`**
   - **`⚡ EZ [07] Joint Audio+Video Temporal Sampler (1-Pass 40 Hz Sound Pack Re-Voicing & MiniPyAV Live HUD)`**
   - **`🏛️ EZ [08] Cinema Vault, SeedVR2 Temporal Diffusion, 100% Pure Spandrel 4x➔2x Upscale, 75ms AV Seam Feather & Cut-Aware RIFE IFNet`**
   - **`🦴 EZ [09] Neural Anatomy & Skeletal Rigging Lock Dock`**

2. **Clean Signal, Local-Priority LoRA Shield & Resolution Routing (`[01]` ➔ `[03]`, `[04]`, `[05]`, `[06]`, `[09]`, `[10]`):**  
   - **Local-Priority LoRA Protection (`remote_hub_mode = local_priority` in `[03]` & `[05]`):** Your local model and LoRA selections inside `EZ [03]` and `EZ [05]` (`[SKYDD] LOKALA VAL VINNER`) always take priority over leftover selections in `EZ [10]` (`[10]` only fills slots explicitly set to `None` unless you switch `remote_hub_mode` to `hub_override`).
   - **Resolution Routing (`base_width`/`base_height` vs `final_width`/`final_height`):**
     - `base_width` and `base_height` from `EZ [01]` wire **only** to `EZ [03]` and `EZ [04]` (for Stage 1 base sampling prior to latent upscaling). Never wire `base_width`/`base_height` to `EZ [06] Video Director`.
     - `final_width` and `final_height` from `EZ [01]` wire to `final_width`/`final_height` on `EZ [04]` **AND** to `video_width`/`video_height` on `EZ [06] Video Director` so the video engine always matches the full upscaled keyframe resolution.
   - `EZ [03]` connects `stage1_model`, `stage2_model`, `image_clip`, and `image_vae` to `EZ [04]`, `EZ [02]` connects `krea2_image_prompt` and `adaptive_negative_prompt` directly to `EZ [04]`, and **`EZ [04].keyframe_image` wires by default into `EZ [15].character_1`** during 1-Click Auto-Wire for instant RefPack capture (while *Standalone RefPack Rig* mode preserves dedicated separate `LoadImage` nodes on `[15]`). The two orange fallback `CONDITIONING` ports (`positive` / `negative`) between `[03]` and `[04]` are intentionally left disconnected unless you use custom external conditioning nodes.

---

## 🎵 2. EZ [12] Suno & Local ACE-Step 1.5 Music Studio, 1-Click Lyrics-to-MV (`🎬 Skapa MV-Prompt ➔ [02]`), H3 vs ACE-Step LoRA Boundary & Strict Bypass

1. **Suno v3–v5.5 48 kHz Stereo Master Ingest, Local `ACE-Step 1.5 Turbo` Music/Vocal Generation & Local Whisper ASR:**  
   - Paste any Suno song URL (`https://suno.com/song/...` or `/s/...`) and click **`⬇️ Hämta Låt & Text`** (or select a local `.wav`/`.mp3`/`.flac` file). `EZ [12]` resolves the Suno CDN stream, decodes a **48 kHz Stereo Master** audio tensor, extracts exact BPM/transient beat markers, and runs local `faster-whisper` / `openai-whisper` speech-to-text alignment when lyrics lack timestamps.
   - **Local `ACE-Step 1.5 Turbo` Music & Vocal Generation (`source_mode = ACE-Step 1.5 Local Generator`, `v170`–`v172`):** Generate full 48 kHz stereo songs & vocals 100% offline directly inside `EZ [12]` using All-in-One or Split checkpoints/VAE + `Qwen3-0.6B/1.7B/4B` text encoders, optional `acestep_lora_name`, Audio Outpaint / Extend Song, and 1-click **`AUDIO` (`AUD_`)** auto-download & routing from `EZ [10]`.
   - **🛡️ Strict Modality Boundary (`H3 Voice-Pack LoRAs in EZ [05]` vs `ACE-Step LoRAs in EZ [12]`, `v172`):** MiniMax H3 Voice-Pack / Singing-Voice LoRAs (`Audio/`, `vocal_lora`, `singing_voice`, `audio_in` / `a_attn` / `a_block` tensors) belong **strictly in `EZ [05]`** (`lora_X_audio_strength = 0.85–1.00`, `lora_X_video_strength = 0.00` — `EZ [10]` automatically routes H3 audio LoRAs to `[05]`). Never load an H3 Voice-Pack LoRA into `acestep_lora_name` in `EZ [12]`, which is reserved exclusively for native ACE-Step 1.5 music/vocal LoRAs.
2. **1-Click Lyrics-to-Music-Video Storyboard Generator (`v42`/`v45` — `🎬 Skapa MV-Prompt ➔ [02]`):**  
   - Choose **`📜 Story-MV`** (continuous narrative arc across `[Verse]` ➔ `[Chorus]` ➔ `[Bridge]` ➔ `[Outro]`) or **`⚡ Scen-MV`** (beat-driven performance & visual montage) in the `EZ [12]` HUD (or via the `lyrics_to_mv_prompt_mode` widget).
   - Click **`🎬 Skapa MV-Prompt ➔ [02]`** to deterministically translate your song lyrics (`lyrics_override` or fetched Suno lyrics) into a camera-ready multi-scene visual storyboard (`[00:00 - 00:05] Shot 1: ...`) and push it **directly into `EZ [02].user_input`** while automatically switching `EZ [02].audio_mode` (`vocal_song` for vocal songs, `sfx_only` for `[Instrumental]` tracks) and honoring `EZ [01]` `generation_mode` + `[01]`/`[13]` active character references.
   - **Zero Karaoke / Zero Fake TTS Rule:** All raw lyric lines are wrapped solely as silent lip-sync timing cues (`visual motif inspired by ...`) so `Qwen3-VL` and `MiniMax H3` never render burned-in subtitle/karaoke text and never synthesize spoken TTS over your 48 kHz Suno master!
   - **6th Output Pin (`music_video_prompt`):** `EZ [12]` also exposes `music_video_prompt` (`STRING`) directly on pin 6 for inspection or manual routing.
3. **1-Pass Phase-Locked Joint AV Lip-Sync (`v44`) & 40 Hz Sound Pack / Audio-LoRA Re-Voicing (`v50`):**  
   - Vocals, rap, `Spoken_Word` dialogue, local `.wav/.mp3` files, and `Slot [5]` reference video audio execute on an uninterrupted 1-pass MiniMax H3 Joint AV trajectory (`audio_noise_mask = 0.0`, zero synthetic `vis_cpu` box perturbation) with automatic closed-mouth rest during silent intervals.
   - **Sound Pack Timbre Swap (`sound_pack_profile` + `sound_pack_audio_lora` in `EZ [12]`):** Keep exact **40 Hz phoneme lip-sync and syllable cadence** from your Suno/speech audio clip while layering a **Sound Pack (`<Audio 1>`) + Audio LoRA** over the output to completely change the voice or sound character (`joint_revoice_1pass` for simultaneous AV generation, or `redub_freeze_video_0px` to replace voice/sound with `0 px` video alteration). Window lengths snap to the exact **`39 + 51k` AV clock** (`39, 90, 141, 192...` frames @ 24 FPS = 51 audio ticks per step) with `75 ms` (3-tick) cosine seam feathering in `EZ [08]`.
   - **Simultaneous Prompted H3 Speech + Short-Clip `-24.0 dB` BGM Loop & Synced Cosine A/V Fade-Out (`EZ [02]` + `[12]` + `[07]` + `[08]`):** Select **`audio_soundtrack_mode = sfx_speech_and_bgm_underlay (Dialogue, SFX & Background Music [12])`** in `EZ [02]` (or `auto_from_prompt_or_suno` whenever your prompt contains spoken dialogue) and load any short music clip (e.g. a `15s` `.mp3`/`.wav` loop) in `EZ [12]` with `source_mode = Local Audio File`, `performance_mode = Cinematic_Story_Soundtrack (Mood & Pacing Only)`, and `duration_sync_mode = Sync Audio Slice to Timeline [02]`. Whisper ASR and Audio-VAE music injection are automatically bypassed so MiniMax H3 generates 100% pure spoken dialogue & rain/foley SFX, while `EZ [08]` loops the soundtrack via a **`0.75s` cosine crossfade** on a constant **`-24.0 dB` cinema bed (`bgm_underlay_volume_db`, `-42..-6 dB`, zero `80 ms` sidechain pumping / "lid effect")** underneath speech. Writing **`fades out`** / **`fade to black`** / **`tonar ut`** in the final shot applies the exact same cosine fade-out curve to both video frames and master mixed audio in `EZ [08]`!
4. **Strict 0% Bypass & Mute Isolation (`v40`):**  
   - Setting `EZ [12]` to ComfyUI **Bypass (`Ctrl+B` / `mode=4`)**, **Mute (`mode=2`)**, or turning OFF **`[12] Suno Music`** in `EZ [14] Switchboard` enforces **100% signal isolation**: `0` Suno audio frames, `0` lyrics, and `0` BPM/cut metadata leak into `EZ [02]`, `EZ [06]`, `EZ [07]`, or `EZ [08]`. Even if a Suno URL remains typed inside `[12]`, `EZ [02]`/`[06]`/`[07]` cleanly revert to native MiniMax H3 32 kHz studio audio!

---

## 🖼️ 3. EZ [13] Omni-Reference 5-Slot Studio (`v41` 100% Pure Reference Pass-Through), EZ [14] Switchboard & EZ [15] RefPack Builder

`EZ [13]` consolidates **4 reference image slots (`[1]–[4]`)** and **1 reference video + audio slot (`[5]`)** into a single studio hub following the **`v41 Pure Model Signal` Law**:

### 🎯 `v41` 100% Unaltered Reference Pass-Through (Zero Collage / Zero Synthetic Skin Tint)
- **Zero Pre-Bake Pixel Collage & `v174` Unified `denoise = 1.0` Multi-Ref RefPack Synthesis:** Every active reference slot (`Slot [1]` Master/Pose, `Slot [2]` Face/Character Identity, `Slot [3]` Clothing/Armor, `Slot [4]` Environment/Background, and `Slot [5]` Reference Video Frame) is passed **100% unaltered** as clean, separate reference tensors (`reference_images_list` + `master_composite_image`) directly to `Qwen3-VL [02]`, `Krea 2 / MOSS-Image [04]`, and `MiniMax H3 Ref2VA [06]/[07]`. Multi-slot wardrobe (`Slot [3]` / RefPack `outfit`) and environment (`Slot [4]` / RefPack `location`) swaps execute clean unified `denoise = 1.0` diffusion synthesis with **`0 px` 2D cutout paste**, **zero regional `noise_mask` splice**, and automatic foreign-person scrubbing on `Slot [4]` so background bystanders never leak into the hero frame.
- **5D RefPack Odd-Dimension Padding & `PackedLayout` `[6562, 96]` Token Parity (`v173` in `EZ [06]` & `[07]`):** Pre-encoded 5D RefPack latents `[B, C, 1, H, W]` with odd spatial dimensions (such as `65`) automatically symmetric-pad to patch-even bounds (`66`) before $1 \times 2 \times 2$ patchify so `PackedLayout` token geometry stays 100% aligned (`[6562, 96]`) inside `EZ [07]`. No synthetic LAB skin-color overwrites or pre-diffusion blurs are ever painted onto your reference images.
- **Selective Per-Role & Per-Slot RefPack Toggles (`v179` in `EZ [13]` + `[06]` + `[07]`) & Lossless H3 Ref-Token KV / 8-Step `FBCache` (`v178` in `EZ [07]`):** Keep a full multi-asset `.safetensors` RefPack loaded in `EZ [13]` while individually toggling **`h3_refpack_use_character`**, **`h3_refpack_use_outfit`**, **`h3_refpack_use_location`**, **`h3_refpack_use_item`**, **`h3_refpack_use_style`**, and **`h3_refpack_use_voice`** (all `True` by default) or excluding specific sub-slots via **`h3_refpack_disabled_slots`** (e.g. `character_2, outfit_1`) — enforced across both RGB hydration (`[02]`/`[04]`) and 5D visual/audio latent conditioning (`[06]`/`[07]`), with automatic `EZ [04]` keyframe alignment on `character` tokens when `outfit` is unlocked by prompt. Inside `EZ [07]`, active 5D RefPack tokens benefit from lossless **Reference-Token KV & Conditioning Cache** (`blocks[0].attn.qkv_proj`) and **8-Step Block-0 `FBCache` Early-Exit** with 40 Hz lip-sync protection.
- **Authoritative `EZ [01]` `generation_mode` & Suno MV Reference Sync (`v45`):** Selecting `T2I (Empty Canvas)` in `EZ [01]` strictly blocks upstream reference images regardless of ComfyUI execution order (`[13] ➔ [01]` or `[01] ➔ [13]`), while `I2I / I2V (Use Source Image)` in `[01]` is never clobbered by an empty `[13]`, and `EZ [12]` Suno / ACE-Step MV compilation (`Auto`) automatically detects active references in `[01]` or `[13]` to preserve character identity.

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

### 📦 EZ [15] Cinematrix RefPack Builder (`.safetensors` Identity & Voice Packager)
- Encodes up to **7 visual reference slots** (`character_1..3`, `outfit`, `location`, `item`, `style`) plus optional **`voice_audio`** (`audio_vae` from `EZ [05]`) once into a reusable BExplains-compatible `.safetensors` RefPack saved directly inside `ComfyUI/models/refpacks/` with an automatic contact-sheet `.png` preview — ready for instant 0-re-encode loading in `EZ [13]` (`refpack_1..3`). During 1-Click Auto-Wire, **`EZ [04].keyframe_image` connects by default to `EZ [15].character_1`**, while *Standalone RefPack Rig* mode keeps dedicated separate `LoadImage` nodes on `[15]` so multi-asset packaging stays isolated from live `[13]` playback.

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
- **`EZ [03]` & `EZ [04]` 3-Stage Keyframe Pipeline + `MOSS-Image 5B` Auto-Detection (100% Pure VAE Decode):** Runs Stage 1 Base Composition ➔ Latent Upscale (`handoff_percent = 60.00`) ➔ Stage 2 PRISM Turbo-Shielded LoRA ➔ Stage 3 Detail Polish (`stage3_handoff_percent = 90.00`) and outputs the **100% pure VAE-decoded tensor** (`0%` post-VAE bilateral blur, `0%` unsharp halos, `0%` synthetic grain overlays). Header-first architecture probing automatically configures **`MOSS-Image` (AuraFlow 5B / DMD2 Turbo & Native Edit)** as well as **Illustrious XL / Pony / SDXL** (`28 steps, CFG 5.5, euler_ancestral + karras`, or `8 steps, CFG 1.2` with DMD2).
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

## 📝 7. EZ [11] Studio Note & Interactive 10-Chapter Handbook Window (`v43`–`v50`)

- Click **`🗖 OPEN HANDBOOK WINDOW`** in `EZ [11]` (or click any tab directly on the node) to browse **all 10 live Studio Chapters** in **7 languages (`EN | SV | JA | ES | DE | FR | ZH`)**:
  - `All` • `1. Pipeline [01]-[16] (+PRO [17])` • `2. Suno, Local ACE-Step 1.5, Seamless BGM Loop & Sound Pack Re-Voicing [12]` (`v42` Lyrics-to-MV + `ACE-Step 1.5 Turbo` + `H3 Voice-Pack [05] vs ACE-Step LoRA [12]` + `0.75s` Cosine-Crossfade BGM Loop + `v44`/`v50` 40 Hz Sound Pack Lip-Sync + Bypass) • `3. PRISM, MOSS-Image 5B & Models` • `8. PRISM Recipes` (9 Foundry Merges + 7 LoRA Combos) • `4. Upscale [08]` (`v45` SeedVR2 + `v41` Pure Spandrel + Synced A/V Cosine Fade-Out) • `5. Tips & Tricks` (`continuous_one_shot` Monologues, `somber_anti_laugh_guard`, H3 Voice LoRA `1.00`/`0.00`, `EZ [16]` Coverage, PRO `EZ [17]` Vibe-Movie NLE & `v47`–`v49` Slot [5] Pose-Bridge) • `6. Omni [13-16]` (`v174` Zero-Collage Multi-Ref RefPack + `[04]➔[15]` Default Wire + `v173` 5D `[6562, 96]` Parity + `EZ [16]` Coverage) • `7. Basics & 7-Station Foundry` • `10. Changelog` (`v3.5 ➔ v3.12.9`) • `Text Output` • `Scratchpad`.
- Changing `topic_preset` or `note_locale` updates both the interactive reader and `compiled_guide_markdown` (`STRING` output) immediately without running the diffusion queue.

---

## 💎 8. PRISM Spectral SVD Subspace Alignment, HyperFlow/INT8-SwiGLU H3 LoRA Engine & EZ Model Foundry

1. **PRISM Multi-LoRA Subspace Orthogonalization (`EZ [03]` & `EZ [05]`):** Projects secondary LoRAs (`Slot 2..4`) and external Turbo LoRAs orthogonally away from your `Slot 1` Primary Anchor via **Reduced QR + Core $r \times r$ SVD**, while **`EZ-03/EZ-05-TURBO-GUARD`** automatically disables external Turbo LoRAs when a pre-distilled checkpoint (`SingularityV2_PRISM2`, `PikaFlex`, `FastH3`, `DMAD`) is loaded.
2. **HyperFlow 49➔47 Block Auto-Remap, INT8-SwiGLU-Safe `fc2` Hooks & Qwen3-VL Bridge (`EZ [05]`):** Automatically remaps 49-block H3 LoRA weights onto 47-block pruned HyperFlow checkpoints, executes INT8 SwiGLU `fc2` LoRA adapters via non-dequantizing forward hooks (`0 MB` FP16 weight inflation), enforces modality isolation (`video_only` / `audio_only` / `joint`), applies per-LoRA sigma gating + `0.5x` linked-continuation damping, and bridges Qwen3-VL 4B/8B encoders into 32B (`5120`-dim) H3 checkpoints via deterministic orthogonal residual projection.
3. **7-Station DevOps Model Foundry & Sovereign Release Pipeline (`EZ_BACKEND/ez_model_foundry_engine.py`):** Provides **Station 1** Qwen3-VL dataset auto-captioning, **Station 2** LoRA/DoRA + **Voice / Audio LoRA Studio** training, **Station 3** **PRISM Gold Epoch Selection ($H_{\text{eff}}$)**, **Station 4** **9 Surgical `PRISM_ORTHOGONAL_SVD` Merge Recipes** (with `I64` alpha decoding and unilateral H3 audio-key stripping on visual merges), **Station 5** Blackwell `NVFP4` / `Int8 ConvRot` quantization, **Station 6** **HyperFlow Two-Time $(t, r)$ Velocity Distillation Lab**, and **Station 7** **Cross-Architecture Teacher–Student LoRA Migrator** (plus **Sovereign Model Blackbox & Genesis Multimodal Foundry**, **4-Step Civitai `.MD` Model Card Generator**, **1-Click GitHub Releases `.ZIP` Binary Uploader**, and **Single-Pass Pipeline Audit `--skip-audit`**).

---

## 🎥 9. EZ [16] Scene Coverage & Camera Angles (Open-Core & PRO) + 🔒 EZ [17] Multitrack Timeline & Vibe-Movie Studio (PRO Exclusive)

1. **`EZ [16] Cinematrix Scene Coverage & Camera Angles` (Included in Free MIT Open-Core `v1.7.9` & Standalone PRO `v3.12.9`):**
   - Generates new single-shot camera coverage directly from an existing clip or `Slot [5]` reference video while locking character identity, wardrobe, props, and scene lighting via `<Video 1>` `Ref2VA` conditioning: **`close_up_insert`**, **`reverse_angle_ots`**, **`low_angle_hero`**, **`high_angle_overhead`**, **`wide_establishing`**, **`follow_motion`**, **`reaction_close_up`**, and **`redub_freeze_video_0px`** (pure 40 Hz Sound Pack voice replacement with `0 px` visual drift).
   - **100% Dynamic System-Dependent VRAM Protection (`EZ [01]`, `[06]`, `[16]`, `[17]`):** Probes live free/total CUDA VRAM (`torch.cuda.mem_get_info`), system RAM, and CUDA kernel state at runtime (`8 GB – 80 GB+`, never hardcoded) to automatically scale `<Video 1>` reference resolution, frame stride, and 3D-VAE spatial/temporal tile sizes to the user's workstation.
2. **`EZ [17] Multitrack Timeline & Vibe-Movie Studio — PRO` (Standalone PRO `v3.12.9` Exclusive — `0 bytes` PRO Code in Freemium):**
   - **Vibe-to-Movie Auto-Scripting Compiler:** Write 2–4 lines of natural Swedish or English movie direction (or click **`🎬 OPEN MULTITRACK VIBE-MOVIE STUDIO (PRO)`** on the node) to deterministically compile a full **6-Track Non-Linear Editorial Timeline (`V1–V3 / A1–A3`)**:
     - **`V1` Master Continuity Spine** (`39 + 51k` frame-locked base narrative shots).
     - **`V2` Coverage & Inserts** (Close-Up Inserts, OTS/Reverse Angles, and Reaction Cuts automatically referencing the overlapping `V1` `<Video 1>` clip directly beneath them).
     - **`V3` AI Shot Bridges & `512x512` Wide-Shot Small-Face Refiner** (optical-flow/latent bridges plus automatic `512x512` close-up face refinement composited back via feathered CIE Lab border-ring color matching).
     - **`A1` 40 Hz Dialogue & Sound Pack Re-Voicing** with automatic **`0.38s` J-cuts & L-cuts** across dialogue transitions.
     - **`A2` Spatial Foley & Ambience SFX** synchronized to visual motion beats.
     - **`A3` Score / Suno BGM** mixed on a constant **`-24.0 dB` static cinema bed (`bgm_underlay_volume_db`)** with zero sidechain pumping.
   - Includes **live folder-scanned `lead_audio_lora`** (`models/loras`, prioritizing H3 Audio/Voice LoRAs), **preset dropdowns for `revibe_target_clip_id`** (`v1_shot_01..06` / `v2_cov_01..06`, synced with NLE canvas clicks) and **`revibe_clip_instruction`** (7 director/camera/emotion presets + `custom_revibe_instruction`), **Draft ➔ `124f / 22ov` Master Finish**, and built-in **ITU-R BS.1770 LUFS & Hard-Cut QC**.

---

## 🎬 10. Director & Production Tips & Tricks: Seamless BGM Loop, Synced A/V Fade-Out, Continuous Monologues, Somber Guard & H3 Voice LoRAs

1. **Simultaneous H3 Spoken Dialogue + Seamless `15s` BGM Loop at `-24.0 dB` Static Cinema Bed (`EZ [02]` + `[12]` + `[07]` + `[08]` / `[17]`):**
   - Select **`audio_soundtrack_mode = sfx_speech_and_bgm_underlay (Dialogue, SFX & Background Music [12])`** in `EZ [02]` and load any short instrumental or mood clip (e.g. a `15s` `.mp3`/`.wav`) in `EZ [12]` with `source_mode = Local Audio File`, `performance_mode = Cinematic_Story_Soundtrack (Mood & Pacing Only)`, and `duration_sync_mode = Sync Audio Slice to Timeline [02]`.
   - Any clip shorter than your master timeline loops seamlessly using a **`0.75s` cosine crossfade** and sits at a natural, constant **`-24.0 dB` cinema bed (`bgm_underlay_volume_db`, `-42..-6 dB`, zero `80 ms` RMS pumping / "lid effect")** *underneath* native MiniMax H3 spoken dialogue and environmental foley (such as rain or city ambience) without overwriting speech!
2. **Synchronized Video Fade-to-Black & Master Audio Cosine Fade-Out (`EZ [08]` & `EZ [17]`):**
   - Writing an outro fade cue in your final shot (`fades out`, `fade to black`, `tonar ut`) automatically applies the **exact same cosine fade-out curve** to both the video frames (smooth fade-to-black) and the master mixed dialogue + BGM track.
3. **Scene Continuity & Avoiding Unwanted Jump-Cuts in Monologues (`continuous_one_shot` in `EZ [02]` & `EZ [06]`):**
   - Switching camera shot scales across consecutive `[Shot k]` blocks (`Medium shot` ➔ `Tight close-up` ➔ `Medium close-up`) under `scene_continuity_mode = auto_from_prompt` triggers `[SCENE CUT]`, which intentionally disables overlap frames in `FL2VA` (`I2VA`) to execute an editorial camera cut.
   - For unbroken single-location monologues (such as a rainy balcony monologue), select **`scene_continuity_mode = continuous_one_shot`** in `EZ [02]` / `EZ [06]` and describe a gradual push-in across shots so all windows share full temporal overlap without jump-cuts.
4. **Somber / Melancholic Expression Hygiene, H3 Voice LoRA (`~7–8 Epochs`) & Multi-Language Dialogue Quotes (`EZ [02]`, `EZ [05]`, `negative_prompts.txt`):**
   - **Avoid Positive Smile/Cough Tokens in Sad Scenes:** Do not write `"smile"`, `"half-smile"`, or `"coughs softly"` in melancholic scenes — DiT video models frequently interpret `half-smile + coughs` as giggling or laughing. When a prompt expresses sorrow/melancholy without positive laughter intent, **`somber_anti_laugh_guard`** in `negative_prompts.txt` automatically injects anti-laughter/anti-grinning suppression into `video_negative_prompt`.
   - **H3 Voice LoRA Modality Isolation (`~7–8 Epochs`):** Always run custom MiniMax H3 Voice LoRAs at **`lora_X_audio_strength = 1.00`** (`0.85–1.00`) and **`lora_X_video_strength = 0.00`** in `EZ [05]` so 100% of visual face geometry, rain lighting, and camera motion remain untouched while vocal timbre locks cleanly.
   - **Multi-Language Dialogue Quote Lock:** Proper-noun loanwords containing umlauts inside English dialogue quotes (e.g. `"near the Tannhäuser Gate"`) never misclassify the spoken language as Swedish or German — `EZ [02]` evaluates full sentence-level lexical stop-words before locking the spoken language tag.
