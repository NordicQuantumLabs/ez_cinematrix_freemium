// EZ Cinematrix Core — Studio Note [11], Switchboard [14], Suno HUD [12], Polish HUD [17], LoRA & Negative Drawer
import { app } from "../../../scripts/app.js";
import { api } from "../../../scripts/api.js";
import {
    ezEscHtml,
    EZ_NODE_DATA_REGISTRY,
    getEzGraphNodesList,
    stripEzEditionSuffix,
    detectEzNodeEdition,
    isSerializableEzWidget,
    buildViewUrl,
    forwardRightClickToNode,
} from "./ez_shared_state.js";
import {
    EZ_ACTIVE_LOCALE,
    ezTr,
    ezUi,
    applyEzLocaleToNode,
    EZ_SUPPORTED_LOCALES,
    resolveLocalizedSectionHeaderText,
    setEzActiveLocale,
} from "./ez_i18n_and_locales.js";
import {
    autoBuildAndWireCinematrixSuite,
} from "./ez_wiring_and_media.js";

export const EZ_STUDIO_NOTE_I18N = {
    SV: {
        title: "📝 EZ [11] STUDIO ANTECKNINGAR, HOW-TO & MODELL-HANDBOK ([01]➔[16])",
        openWindowBtn: "🗖 ÖPPNA HANDBOKSFÖNSTER",
        tabs: { all: "📚 Alla", howto: "1. Flöde [01-16]", suno: "2. Suno MV [12]", models: "3. PRISM & Modeller", prism_recipes: "8. PRISM Recept", upscale: "4. Upscale [08]", tips: "5. Tips & Tricks", omniref: "6. Omni [13-16]", basics: "7. Basics & Foundry", changelog: "10. Changelog", custom: "📝 Anteckning" },
        howto: `<div style="display:flex;flex-direction:column;gap:6px;">
          <div><b style="color:#22d3ee;">🗺️ 1. KRONOLOGISK KOPPLINGSGUIDE ([01] ➔ [16]), LOCAL-PRIORITY & UPPLÖSNING I [06]</b></div>
          <div>• <b>1-Klicks Auto-Wire (Alla 16 Noder)</b>: Högerklicka på valfri EZ-nod ➔ <code>⚡ Auto-Skapa & Koppla hela EZ Cinematrix-flödet (1-Klick)</code>. Kopplar <code>[09] ➔ [10] ➔ [11] ➔ [12] ➔ [13] ➔ [01] ➔ [02] ➔ [03] ➔ [04] ➔ [05] ➔ [06] ➔ [07] ➔ [08]</code> (+ <code>[14] Switchboard</code>, <code>[15] RefPack Builder</code> &amp; <code>[16] Scen-Täckning</code>).</div>
          <div>• <b style="color:#34d399;">📐 Upplösning i [06] Video Director</b>: Koppla <code>final_width ➔ video_width</code> och <code>final_height ➔ video_height</code> från <b>[01]</b> till <b>[06]</b>! (<code>base_width</code>/<code>base_height</code> ska <b>endast</b> kopplas till <b>[03]</b> och <b>[04]</b>).</div>
          <div>• <b style="color:#fbbf24;">🛡️ Local-First LoRA-Skydd ([03] & [05])</b>: <code>remote_hub_mode = local_priority</code> säkerställer att dina lokala val i <b>[03]/[05]</b> alltid vinner per slot (<code>🛡️ LOKALA VAL VINNER</code>).</div>
        </div>`,
        suno: `<div style="display:flex;flex-direction:column;gap:6px;">
          <div><b style="color:#f0abfc;">🎵 2. EZ [12] SUNO MV, SÖMLÖS BGM-LOOP UNDER H3-TAL, 1-PASS LIP-SYNC &amp; BYPASS</b></div>
          <div>• <b style="color:#34d399;">👄 v44 Obruten 1-Pass Lip-Sync &amp; 40 Hz Sound Pack Re-Voicing</b>: Sång, dialog (<code>Spoken_Word</code>) och <code>Slot [5]</code> video-ljud körs i 1-pass faslåsning (<code>39+51k</code> AV-klocka, <code>75 ms</code> cosinus-skarv) med naturlig munvila i tysta partier.</div>
          <div>• <b style="color:#22d3ee;">🔁 Samtidigt H3-Tal + 15s BGM-Loop (<code>-24.0 dB</code> Biobädd) &amp; Synkad Video/Ljud Fade-Out</b>: Välj <code>sfx_speech_and_bgm_underlay</code> i <b>[02]</b> och ladda ett kort musikklipp (t.ex. <code>15s</code>) i <b>[12]</b> med <code>Local Audio File</code> + <code>Cinematic_Story_Soundtrack (Mood &amp; Pacing Only)</code> + <code>Sync Audio Slice to Timeline [02]</code> — loopar sömlöst med <code>0.75s</code> cosinus-crossfade på en fast, naturlig <code>-24.0 dB</code> biobädd (<code>bgm_underlay_volume_db</code>, noll pumpande lock-effekt) <b>under</b> H3-tal och regn/SFX. Skriv <code>fades out</code> / <code>fade to black</code> / <code>tonar ut</code> i sista klippet så tonar både bilden och musiken/rösten ut längs exakt samma cosinuskurva i <b>[08]</b>!</div>
          <div>• <b style="color:#34d399;">🎬 1-Klicks Musikvideo-Prompt (<code>🎬 Skapa MV-Prompt ➔ [02]</code>) &amp; 0 % Bypass</b>: <code>Story-MV</code> / <code>Scen-MV</code> respekterar <b>[01]</b> &amp; <b>[13]</b>; <code>Bypass / Off</code> eller <code>Switchboard [14]</code> ger 0 % cache-läckage.</div>
        </div>`,
        models: `<div style="display:flex;flex-direction:column;gap:6px;">
          <div><b style="color:#fbbf24;">💎 3. PRISM ORTOGONAL SVD, MODELLER, VAE, CLIP, LORAS &amp; HUGGINGFACE ([03]–[10])</b></div>
          <div>• <b style="color:#34d399;">📦 Officiellt HuggingFace-Arkiv (MiniMax H3)</b>: <a href="https://huggingface.co/DeepBeepMeep/MiniMax-H3/tree/main" target="_blank" rel="noopener noreferrer" style="color:#38bdf8;text-decoration:underline;">https://huggingface.co/DeepBeepMeep/MiniMax-H3/tree/main</a> (LoRAs: <a href="https://huggingface.co/DeepBeepMeep/MiniMax-H3/tree/main/loras" target="_blank" rel="noopener noreferrer" style="color:#38bdf8;text-decoration:underline;">/loras</a>).</div>
          <div>• <b style="color:#22d3ee;">🏛️ Bästa Video-UNets (16 GB+)</b>: <b>#1 Realism/NSFW (Inbakad Turbo=OFF)</b>: <code>10Eros_Max_SingularityV2_PRISM2_PikaFlex_0.85_int8HQ.safetensors</code> | <b>#2 Blackwell NVFP4 (13.8 GB)</b>: <code>FastH3-Omni-NVFP4-QAD-pruned_rank8_nvfp4.safetensors</code> | <b>#3 Non-Turbo (Turbo-LoRA=ON)</b>: <code>h3ErosMax_beta5_3185154.safetensors</code> | <b>Ref2VA</b>: <code>dasiwa_ref2va_v5xs</code> / <code>10erosMaxInt8Ref2va_v11.safetensors</code>.</div>
          <div>• <b style="color:#facc15;">🧩 Bästa CLIP, Video-VAE &amp; Audio-VAE i [05]</b>: <b>CLIP (<code>minimax</code>)</b> = <code>qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors</code> | <b>Video-VAE (16-bitars, noll kontrastdrift!)</b> = <code>MiniMax-H3-video_vae_fp16.safetensors</code> (<code>5.21 GB</code>) | <b>Audio-VAE</b> = <code>MiniMax-H3-audio_vae_fp32.safetensors</code> (<code>605 MB</code>).</div>
          <div>• <b style="color:#f0abfc;">⚡ Bästa Video-LoRAs (<code>/loras</code>)</b>: <b>#1 Turbo-LoRA (endast Rå UNet)</b> = <code>minimax_h3_dmad_8step_full_critic_lora_bf16.safetensors</code> | <b>#2 Skärpa (@ 0.20–0.30)</b> = <code>minimax_h3_lms_v1.0_r64.safetensors</code> | <b>#3 Rörelse</b> = <code>H3_VBVR_Pro_attn_only.safetensors</code>.</div>
        </div>`,
        upscale: `<div style="display:flex;flex-direction:column;gap:6px;">
          <div><b style="color:#f472b6;">🚀 4. v45 SEEDVR2 TEMPORAL DIFFUSION, SAFETENSORS &gt; GGUF, REN 4x➔2x &amp; RIFE IFNet ([08] &amp; [10])</b></div>
          <div>• <b style="color:#34d399;">🧬 v45 Äkta SeedVR2 Video-Upscaler i [08] (<code>models/SEEDVR2/</code>)</b>: Kör <code>seedvr2_ema_3b_fp8_e4m3fn.safetensors</code> / <code>7B</code> + obligatorisk <code>ema_vae_fp16.safetensors</code> i klippsäkra <code>4n+1</code>-fönster på 24 FPS <b>FÖRE RIFE 2x</b>.</div>
          <div>• <b>📥 Auto-Nedladdning &amp; Safetensors &gt; GGUF ([10] &amp; [08])</b>: Saknade <code>SeedVR2</code>-, <code>RIFE</code>- och LoRA-vikter hämtas automatiskt i hårdvaruoptimal precision; <code>.safetensors</code> prioriteras alltid före <code>.gguf</code> (kräver aktivt 2-klicks val vid rent GGUF).</div>
          <div>• <b>💎 100 % Ren Spandrel 4x➔2x &amp; enable_frequency_polish = false</b> + klippsäker <code>RIFE IFNet</code> (<code>hard_cut_pair_indices</code>).</div>
        </div>`,
        tips: `<div style="display:flex;flex-direction:column;gap:6px;">
          <div><b style="color:#34d399;">💡 5. TIPS &amp; TRICKS: OBRUTEN MONOLOG, SORGSNA SCENER, VOICE LORA, BGM-LOOP &amp; SLOT [5]</b></div>
          <div>• <b style="color:#22d3ee;">🎬 Obrutna Monologer utan Hoppklipp (<code>continuous_one_shot</code> i [02]/[06])</b>: Att byta bildutsnitt (<code>Medium shot</code> ➔ <code>Tight close-up</code> ➔ <code>Medium close-up</code>) i <code>auto_from_prompt</code> triggar <code>[SCENE CUT]</code> som stänger av overlap-rutor i <code>I2VA</code>. Sätt <code>scene_continuity_mode = continuous_one_shot</code> med gradvis push-in för en helt sömlös tagning!</div>
          <div>• <b style="color:#f472b6;">🌧️ Sorgsna Scener (Undvik Ofrivilligt Fnitter) &amp; H3 Voice LoRA (~7–8 epoker)</b>: Undvik orden <code>"smile"</code>, <code>"half-smile"</code> och <code>"coughs softly"</code> i melankoliska scener — <code>somber_anti_laugh_guard</code> i <code>negative_prompts.txt</code> blockerar automatiskt skratt/flin på sorgsna prompter, och omljuds-låneord i citat låser aldrig fel talspråk. Kör alltid röst-LoRA med <code>lora_X_audio_strength = 1.00</code> (<code>0.85–1.00</code>) och <code>lora_X_video_strength = 0.00</code> i <b>[05]</b>!</div>
          <div>• <b style="color:#facc15;">🎯 Slot [5] Lägesval, Timed Entry (<code>slot5_timeline_entry_sec</code>) &amp; 3D Pose-Bridge i EZ [13]</b>: <code>VLM_Action_And_Event_To_Prompt_Only</code> (<b>0 % pixelblödning</b>), tidsstyrd infasning mitt i klippet och automatisk 3D Pose-Bridge med <b>Center-of-Mass Framing Follow</b> (<b>0 hallucinerade möbler</b>).</div>
          <div>• <b style="color:#fbbf24;">🎥 EZ [16] Scen-Täckning &amp; v41 Ren VAE i [04]</b>: 8 axelsäkra vinklar från <code>&lt;Video 1&gt;</code> i <b>[16]</b>; <code>handoff_percent = 56–62%</code>, <code>stage3_handoff_percent = 88–92%</code>.</div>
        </div>`,
        omniref: `<div style="display:flex;flex-direction:column;gap:6px;">
          <div><b style="color:#fbbf24;">🖼️ 6. EZ [13] OMNI-REFERENCE (v49 3D POSE-BRIDGE), v45 EZ [01] AUKTORITET, [14]–[16] COVERAGE</b></div>
          <div>• <b style="color:#34d399;">🎯 v45 Strikt EZ [01] generation_mode-Auktoritet</b>: <code>T2I (Empty Canvas)</code> i <b>[01]</b> blockerar alla referenser oavsett körordning; <code>I2I/I2V</code> + Suno MV (<code>Auto</code>) bevarar <code>source_image</code> i <b>[01]</b> och <b>[13]</b>.</div>
          <div>• <b>🧼 Ren Referenssignal (v41) + EZ [15] RefPack &amp; EZ [16] Scen-Täckning</b>: <code>Slot [1]–[5]</code> skickas 100 % knivskarpa med <b>EZ [14] Switchboard</b>, <b>EZ [15]</b> (<code>models/refpacks/*.safetensors</code>) samt <b>EZ [16]</b> (närbilder, OTS &amp; 40 Hz Sound Pack-röstbyte).</div>
        </div>`,
        basics: `<div style="display:flex;flex-direction:column;gap:6px;">
          <div><b style="color:#38bdf8;">🎓 7. BASICS — COMFYUI, MODELLTYPER, LORA/DORA &amp; PRISM MODEL FOUNDRY</b></div>
          <div>• <b>🏛️ EZ Model Foundry &amp; LoRA Lab (i DevOps Studio)</b>: 5 stationer för Dataset, LoRA/DoRA-träning, <b>Gold Epoch</b>, <code>I64</code> Alpha + Zero-Up Kaiming Guard, automatisk rensning av ensidiga H3-ljudnycklar på visuella merges samt <b>PRISM Orthogonal SVD Merge</b> och <code>Int8 ConvRot</code> / <code>NVFP4</code>.</div>
        </div>`,
        prism_recipes: `<div style="display:flex;flex-direction:column;gap:6px;">
          <div><b style="color:#fbbf24;">🧬 8. DE 9 PRISM MERGE-RECEPTEN (<code>ez_h3_01–09</code>) &amp; LJUD/RÖRELSEREGLER</b></div>
          <div>• <b>🛡️ Local-Priority &amp; Rå vs Inbakad PRISM/Turbo</b>: <code>remote_hub_mode = local_priority</code> skyddar lokala val i <b>[03]/[05]</b>. Kör <code>ez_h3_06</code> Turbo <code>ON</code> på rå UNet och sänk LoRA-vikter med 25–30 % (<code>Turbo = OFF</code>) på inbakade PRISM/Turbo-UNets. Håll <code>Audio = 0.00</code> på visuella merges (<code>01–04, 07–09</code>).</div>
        </div>`,
        customLabel: "📝 Egna Projekt-Anteckningar (Synkas direkt med nodens custom_notes):"
    },
    EN: {
        title: "📝 EZ [11] STUDIO NOTES, HOW-TO & MODEL HANDBOOK ([01]➔[16])",
        openWindowBtn: "🗖 OPEN HANDBOOK WINDOW",
        tabs: { all: "📚 All", howto: "1. Flow [01-16]", suno: "2. Suno MV [12]", models: "3. PRISM & Models", prism_recipes: "8. PRISM Recipes", upscale: "4. Upscale [08]", tips: "5. Tips & Tricks", omniref: "6. Omni [13-16]", basics: "7. Basics & Foundry", changelog: "10. Changelog", custom: "📝 Scratchpad" },
        howto: `<div style="display:flex;flex-direction:column;gap:6px;">
          <div><b style="color:#22d3ee;">🗺️ 1. CHRONOLOGICAL WIRING GUIDE ([01] ➔ [16]), LOCAL-PRIORITY &amp; RESOLUTION IN [06]</b></div>
          <div>• <b>1-Click Auto-Wire (All 16 Nodes)</b>: Right-click any EZ node ➔ <code>⚡ Auto-Build &amp; Wire Full EZ Cinematrix Pipeline (1-Click)</code> (wires <code>[09] ➔ [10] ➔ [11] ➔ [12] ➔ [13] ➔ [01] ... ➔ [08]</code> + <code>[14] Switchboard</code>, <code>[15] RefPack Builder</code> &amp; <code>[16] Scene Coverage</code>).</div>
          <div>• <b style="color:#34d399;">📐 Resolution Wiring in [06] Video Director</b>: Wire <code>final_width ➔ video_width</code> and <code>final_height ➔ video_height</code> from <b>[01]</b> to <b>[06]</b>! (<code>base_width</code>/<code>base_height</code> go <b>only</b> to <b>[03]</b> and <b>[04]</b>).</div>
          <div>• <b style="color:#fbbf24;">🛡️ Local-First LoRA Shield ([03] &amp; [05])</b>: <code>remote_hub_mode = local_priority</code> guarantees local selections in <b>[03]/[05]</b> always win per slot over <b>[10]</b>.</div>
        </div>`,
        suno: `<div style="display:flex;flex-direction:column;gap:6px;">
          <div><b style="color:#f0abfc;">🎵 2. EZ [12] SUNO MV, SEAMLESS BGM LOOP UNDER H3 DIALOGUE, 1-PASS LIP-SYNC &amp; BYPASS</b></div>
          <div>• <b style="color:#34d399;">👄 v44 Uninterrupted 1-Pass Lip-Sync &amp; 40 Hz Sound Pack Re-Voicing</b>: Vocals, dialogue (<code>Spoken_Word</code>), and <code>Slot [5]</code> video audio run on a 1-pass phase-locked Joint AV clock (<code>39+51k</code> frames, <code>75 ms</code> cosine seam) with natural closed-mouth rest in silence.</div>
          <div>• <b style="color:#22d3ee;">🔁 Simultaneous H3 Speech + 15s BGM Loop (<code>-24.0 dB</code> Cinema Bed) &amp; Synced A/V Fade-Out</b>: Pick <code>sfx_speech_and_bgm_underlay</code> in <b>[02]</b> and load any short music clip (e.g. <code>15s</code>) in <b>[12]</b> with <code>Local Audio File</code> + <code>Cinematic_Story_Soundtrack (Mood &amp; Pacing Only)</code> + <code>Sync Audio Slice to Timeline [02]</code> — loops seamlessly via a <code>0.75s</code> cosine crossfade on a static, natural <code>-24.0 dB</code> cinema bed (<code>bgm_underlay_volume_db</code>, zero sidechain pumping) <b>underneath</b> H3 dialogue &amp; rain/foley SFX. Write <code>fades out</code> or <code>fade to black</code> in the final shot so both video frames and master audio fade out on the exact same cosine curve in <b>[08]</b>!</div>
          <div>• <b style="color:#34d399;">🎬 1-Click Music Video Prompt (<code>🎬 Build MV Prompt ➔ [02]</code>) &amp; 0% Bypass</b>: <code>Story-MV</code> / <code>Scene-MV</code> honors <b>[01]</b> &amp; <b>[13]</b>; <code>Bypass / Off</code> or <code>Switchboard [14]</code> enforces 0% cache bleed.</div>
        </div>`,
        models: `<div style="display:flex;flex-direction:column;gap:6px;">
          <div><b style="color:#fbbf24;">💎 3. PRISM ORTHOGONAL SVD, MODELS, VAE, CLIP, LORAS &amp; HUGGINGFACE ([03]–[10])</b></div>
          <div>• <b style="color:#34d399;">📦 Official HuggingFace Vault (MiniMax H3)</b>: <a href="https://huggingface.co/DeepBeepMeep/MiniMax-H3/tree/main" target="_blank" rel="noopener noreferrer" style="color:#38bdf8;text-decoration:underline;">https://huggingface.co/DeepBeepMeep/MiniMax-H3/tree/main</a> (LoRAs: <a href="https://huggingface.co/DeepBeepMeep/MiniMax-H3/tree/main/loras" target="_blank" rel="noopener noreferrer" style="color:#38bdf8;text-decoration:underline;">/loras</a>).</div>
          <div>• <b style="color:#22d3ee;">🏛️ Top Video UNets (16 GB+)</b>: <b>#1 Realism/NSFW (Baked Turbo=OFF)</b>: <code>10Eros_Max_SingularityV2_PRISM2_PikaFlex_0.85_int8HQ.safetensors</code> | <b>#2 Blackwell NVFP4 (13.8 GB)</b>: <code>FastH3-Omni-NVFP4-QAD-pruned_rank8_nvfp4.safetensors</code> | <b>#3 Non-Turbo (Turbo LoRA=ON)</b>: <code>h3ErosMax_beta5_3185154.safetensors</code> | <b>Ref2VA</b>: <code>dasiwa_ref2va_v5xs</code> / <code>10erosMaxInt8Ref2va_v11.safetensors</code>.</div>
          <div>• <b style="color:#facc15;">🧩 Best CLIP, Video VAE &amp; Audio VAE in [05]</b>: <b>CLIP (<code>minimax</code>)</b> = <code>qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors</code> | <b>Video VAE (16-bit!)</b> = <code>MiniMax-H3-video_vae_fp16.safetensors</code> (<code>5.21 GB</code>) | <b>Audio VAE</b> = <code>MiniMax-H3-audio_vae_fp32.safetensors</code> (<code>605 MB</code>).</div>
        </div>`,
        upscale: `<div style="display:flex;flex-direction:column;gap:6px;">
          <div><b style="color:#f472b6;">🚀 4. v45 SEEDVR2 TEMPORAL DIFFUSION, SAFETENSORS &gt; GGUF, PURE 4x➔2x &amp; RIFE IFNet ([08] &amp; [10])</b></div>
          <div>• <b style="color:#34d399;">🧬 v45 Native SeedVR2 Video Upscaler in [08] (<code>models/SEEDVR2/</code>)</b>: Executes <code>seedvr2_ema_3b_fp8_e4m3fn.safetensors</code> / <code>7B</code> + mandatory <code>ema_vae_fp16.safetensors</code> in cut-isolated <code>4n+1</code> temporal batches on 24 FPS frames <b>BEFORE RIFE 2x</b>.</div>
          <div>• <b>📥 Auto-Download &amp; Safetensors &gt; GGUF ([10] &amp; [08])</b>: Missing <code>SeedVR2</code>, <code>RIFE</code>, and LoRA weights auto-download in hardware-optimal precision; <code>.safetensors</code> strictly takes priority over <code>.gguf</code> (2-click active opt-in required for GGUF-only).</div>
          <div>• <b>💎 100% Pure Spandrel 4x➔2x &amp; enable_frequency_polish = false Default</b> + cut-aware <code>RIFE IFNet</code> (<code>hard_cut_pair_indices</code>).</div>
        </div>`,
        tips: `<div style="display:flex;flex-direction:column;gap:6px;">
          <div><b style="color:#34d399;">💡 5. TIPS &amp; TRICKS: CONTINUOUS MONOLOGUES, SOMBER GUARD, VOICE LORA, BGM LOOP &amp; SLOT [5]</b></div>
          <div>• <b style="color:#22d3ee;">🎬 Continuous Monologues Without Jump-Cuts (<code>continuous_one_shot</code> in [02]/[06])</b>: Switching shot scales (<code>Medium shot</code> ➔ <code>Tight close-up</code> ➔ <code>Medium close-up</code>) under <code>auto_from_prompt</code> fires <code>[SCENE CUT]</code> and disables overlap frames in <code>I2VA</code>. Select <code>scene_continuity_mode = continuous_one_shot</code> with a gradual push-in for unbroken monologues!</div>
          <div>• <b style="color:#f472b6;">🌧️ Somber Expression Hygiene &amp; H3 Voice LoRA (~7–8 Epochs)</b>: Omit positive words like <code>"smile"</code>, <code>"half-smile"</code>, or <code>"coughs softly"</code> in sad scenes — <code>somber_anti_laugh_guard</code> in <code>negative_prompts.txt</code> auto-suppresses laughing/grinning on melancholic prompts, and umlaut loanwords inside quotes stay locked to the actual spoken sentence language. Always run Voice LoRAs at <code>lora_X_audio_strength = 1.00</code> (<code>0.85–1.00</code>) and <code>lora_X_video_strength = 0.00</code> in <b>[05]</b>!</div>
          <div>• <b style="color:#facc15;">🎯 Slot [5] Focus Modes, Timed Entry (<code>slot5_timeline_entry_sec</code>) &amp; 3D Pose-Bridge in EZ [13]</b>: <code>VLM_Action_And_Event_To_Prompt_Only</code> (<b>0% pixel bleed</b>), mid-clip timed entry, and automatic 3D Pose-Bridge with <b>Center-of-Mass Framing Follow</b> (<b>0 hallucinated furniture</b>).</div>
          <div>• <b style="color:#fbbf24;">🎥 EZ [16] Scene Coverage &amp; v41 Pure VAE Decode in [04]</b>: 8 axis-safe angles from <code>&lt;Video 1&gt;</code> in <b>[16]</b>; <code>handoff_percent = 56–62%</code>, <code>stage3_handoff_percent = 88–92%</code>.</div>
        </div>`,
        omniref: `<div style="display:flex;flex-direction:column;gap:6px;">
          <div><b style="color:#fbbf24;">🖼️ 6. EZ [13] OMNI-REFERENCE (v49 3D POSE-BRIDGE), v45 EZ [01] AUTHORITY, [14]–[16] COVERAGE</b></div>
          <div>• <b style="color:#34d399;">🎯 v45 Authoritative EZ [01] generation_mode</b>: <code>T2I (Empty Canvas)</code> in <b>[01]</b> blocks all references regardless of execution order; <code>I2I/I2V</code> + Suno MV (<code>Auto</code>) preserves <code>source_image</code> across <b>[01]</b> and <b>[13]</b>.</div>
          <div>• <b>🧼 Pure Signal (v41) + EZ [15] RefPack &amp; EZ [16] Scene Coverage</b>: All <code>Slot [1]–[5]</code> tensors pass 100% crisp with <b>EZ [14] Switchboard</b>, <b>EZ [15]</b> (<code>models/refpacks/*.safetensors</code>), and <b>EZ [16]</b> (Close-Ups, OTS &amp; 40 Hz Sound Pack Re-Voicing).</div>
        </div>`,
        basics: `<div style="display:flex;flex-direction:column;gap:6px;">
          <div><b style="color:#38bdf8;">🎓 7. BASICS — COMFYUI, MODEL TYPES, LORA/DORA &amp; PRISM MODEL FOUNDRY</b></div>
          <div>• <b>🏛️ EZ Model Foundry &amp; LoRA Lab (in DevOps Studio)</b>: 5 stations for Dataset Curation, LoRA/DoRA Training, <b>Gold Epoch</b>, <code>I64</code> Alpha + Zero-Up Kaiming Guard, orphan H3 audio-key stripping, and <b>PRISM Orthogonal SVD Merge</b>.</div>
        </div>`,
        prism_recipes: `<div style="display:flex;flex-direction:column;gap:6px;">
          <div><b style="color:#fbbf24;">🧬 8. THE 9 PRISM MERGE RECIPES (<code>ez_h3_01–09</code>) &amp; AUDIO/MOTION RULES</b></div>
          <div>• <b>🛡️ Local-Priority &amp; Raw vs Baked PRISM/Turbo</b>: <code>remote_hub_mode = local_priority</code> protects local slot choices in <b>[03]/[05]</b>. Run <code>ez_h3_06</code> Turbo <code>ON</code> on raw UNets and reduce LoRA weights by 25–30% (<code>Turbo = OFF</code>) on baked PRISM/Turbo UNets. Keep <code>Audio = 0.00</code> on visual merges (<code>01–04, 07–09</code>).</div>
        </div>`,
        customLabel: "📝 Custom Project Scratchpad (Synced live with custom_notes widget):"
    },
    JA: {
        title: "📝 EZ [11] スタジオノート・操作ガイド & モデルハンドブック ([01]➔[16])",
        openWindowBtn: "🗖 ハンドブックウィンドウを開く",
        tabs: { all: "📚 すべて", howto: "1. 配線 [01-16]", suno: "2. Suno MV [12]", models: "3. PRISM & LoRA", prism_recipes: "8. PRISMレシピ", upscale: "4. SeedVR2 & 超解像", tips: "5. カット & カメラ", omniref: "6. Omni [13-16]", basics: "7. 基礎 & Foundry", changelog: "10. 更新履歴", custom: "📝 メモ" },
        howto: `<div><b style="color:#22d3ee;">🗺️ 1. 配線ガイド &amp; 解像度ルーティング ([01] ➔ [16])</b><br/>• <b>[01]</b> の <code>final_width/final_height</code> を <b>[06]</b> の <code>video_width/video_height</code> に接続してください (<code>base_width/base_height</code> は <b>[03]</b> と <b>[04]</b> のみ)。</div>`,
        suno: `<div><b style="color:#f0abfc;">🎵 2. EZ [12] SUNO MV・H3台詞+BGM同時ループ (0.75秒クロスフェード / -24.0 dB 固定ベッド)・40Hzリップシンク &amp; 完全バイパス</b><br/>• <b>[02]</b> で <code>sfx_speech_and_bgm_underlay</code> を選ぶと、短い音楽クリップ (例: <code>15s</code>) も <code>Cinematic_Story_Soundtrack</code> + <code>Sync Audio Slice to Timeline [02]</code> で <code>0.75s</code> コサインクロスフェードループし、H3のセリフや雨音の下に固定 <code>-24.0 dB</code> シネマベッド (<code>bgm_underlay_volume_db</code>、ポンピング感ゼロ) で合成されます。最終ショットに <code>fades out</code> / <code>fade to black</code> と書くと映像と音声が同一コサインカーブで同期フェードアウト！<code>Bypass / Off</code> で100%遮断。</div>`,
        models: `<div><b style="color:#fbbf24;">💎 3. PRISM 直交SVD・TURBO-SHIELD &amp; MINIMAX H3</b><br/>• <b>[03]</b> と <b>[05]</b> でサブLoRAおよびTurbo LoRAをメインLoRAと直交投影し、肌の毛穴と顔立ちを100%保護します。</div>`,
        upscale: `<div><b style="color:#f472b6;">🚀 4. v45 SEEDVR2 時間軸拡散超解像・Safetensors &gt; GGUF &amp; RIFE ([08] &amp; [10])</b><br/>• <b>SeedVR2</b> (<code>seedvr2_ema_3b_fp8</code> + <code>ema_vae_fp16</code>) を <code>4n+1</code> バッチで RIFE 2x の前に実行。<code>.safetensors</code> 最優先自動DL + <code>enable_frequency_polish = false</code> 既定。</div>`,
        tips: `<div><b style="color:#34d399;">💡 5. TIPS &amp; TRICKS: 連続長回し (<code>continuous_one_shot</code>)・哀愁表情保護 (<code>somber_anti_laugh_guard</code>)・Voice LoRA &amp; Slot [5]</b><br/>• 単一場所の独白は <code>continuous_one_shot</code> でジャンプカットを防止。悲しいシーンでは <code>"smile"</code> や <code>"coughs softly"</code> を避け (<code>somber_anti_laugh_guard</code> が笑いを自動抑制)、H3 Voice LoRA (~7–8エポック) は <b>[05]</b> で <code>Audio = 1.00 / Video = 0.00</code> に設定。<b>[13]</b> の <code>slot5_timeline_entry_sec</code> と3Dポーズブリッジも完備。</div>`,
        omniref: `<div><b style="color:#fbbf24;">🖼️ 6. EZ [13] OMNI-REFERENCE・v45 EZ [01] モード優先権・[14]–[16]</b><br/>• <b>[01]</b> の <code>T2I</code> vs <code>I2I/I2V</code> が完全優先され、<code>Slot [1]–[5]</code> の無劣化転送・<b>[15]</b> RefPack・<b>[16]</b> シーンカバレッジを統合します。</div>`,
        basics: `<div><b style="color:#38bdf8;">🎓 7. BASICS &amp; PRISM MODEL FOUNDRY</b><br/>• DevOps Studio内のPRISM SVD Model Foundry &amp; LoRA Lab (<code>python_embedded</code> 自動同期)。</div>`,
        prism_recipes: `<div><b style="color:#fbbf24;">🧬 8. 9種のPRISM直交SVDレシピ (<code>ez_h3_01–09</code>)</b><br/>• 非Turbo生UNetでは <code>ez_h3_06</code> Turbo <code>ON</code>、内蔵PRISM/Turbo UNetではLoRA重みを25–30%低減 (<code>Turbo = OFF</code>)。視覚専用マージ (<code>01–04, 07–09</code>) は <code>Audio = 0.00</code> を維持します。</div>`,
        customLabel: "📝 カスタムプロジェクトメモ (custom_notes とリアルタイム同期):"
    },
    ES: {
        title: "📝 EZ [11] NOTAS DE ESTUDIO, GUÍA HOW-TO Y MODELOS ([01]➔[16])",
        openWindowBtn: "🗖 ABRIR MANUAL",
        tabs: { all: "📚 Todo", howto: "1. Flujo [01-16]", suno: "2. Suno MV [12]", models: "3. PRISM y LoRA", prism_recipes: "8. Recetas PRISM", upscale: "4. SeedVR2 y 4x", tips: "5. Tips & Tricks", omniref: "6. Omni [13-16]", basics: "7. Basics y Foundry", changelog: "10. Changelog", custom: "📝 Notas" },
        howto: `<div><b style="color:#22d3ee;">🗺️ 1. GUÍA DE CONEXIÓN Y RESOLUCIÓN ([01] ➔ [16])</b><br/>• Conecta <code>final_width/final_height</code> de <b>[01]</b> a <code>video_width/video_height</code> en <b>[06]</b> (<code>base_width/base_height</code> solo van a <b>[03]</b> y <b>[04]</b>).</div>`,
        suno: `<div><b style="color:#f0abfc;">🎵 2. EZ [12] SUNO MV, VOZ H3 + BUCLE BGM 0.75s (-24.0 dB), LIP-SYNC 1-PASE Y BYPASS</b><br/>• Elige <code>sfx_speech_and_bgm_underlay</code> en <b>[02]</b>: un clip corto (ej. <code>15s</code>) con <code>Cinematic_Story_Soundtrack</code> + <code>Sync Audio Slice to Timeline [02]</code> hace bucle continuo (fundido coseno <code>0.75s</code>) y se mezcla en cama fija a <code>-24.0 dB</code> (<code>bgm_underlay_volume_db</code>, cero bombeo) bajo la voz H3 y lluvia/SFX; escribir <code>fades out</code> / <code>fade to black</code> sincroniza el fundido a negro y de audio en <b>[08]</b>.</div>`,
        models: `<div><b style="color:#fbbf24;">💎 3. PRISM ORTOGONAL SVD, TURBO-SHIELD Y MINIMAX H3</b><br/>• Proyecta los LoRAs secundarios y los Turbo-LoRAs ortogonalmente lejos del LoRA principal en <b>[03]</b> y <b>[05]</b>.</div>`,
        upscale: `<div><b style="color:#f472b6;">🚀 4. v45 SEEDVR2 DIFUSIÓN TEMPORAL, SAFETENSORS &gt; GGUF Y RIFE ([08] &amp; [10])</b><br/>• <b>SeedVR2</b> (<code>seedvr2_ema_3b_fp8</code> + <code>ema_vae_fp16</code>) en lotes <code>4n+1</code> antes de RIFE 2x + auto-descarga priorizando <code>.safetensors</code> + <code>enable_frequency_polish = false</code> por defecto.</div>`,
        tips: `<div><b style="color:#34d399;">💡 5. TIPS &amp; TRICKS: Monólogos <code>continuous_one_shot</code>, <code>somber_anti_laugh_guard</code>, Voice LoRA y Slot [5]</b><br/>• Usa <code>continuous_one_shot</code> en monólogos de una sola ubicación para evitar cortes bruscos. En escenas tristes evita <code>"smile"</code> o <code>"coughs softly"</code> (<code>somber_anti_laugh_guard</code> bloquea risas automáticamente) y ajusta Voice LoRA (~7–8 épocas) a <code>Audio = 1.00 / Video = 0.00</code> en <b>[05]</b>, además del puente 3D en <b>[13]</b>.</div>`,
        omniref: `<div><b style="color:#fbbf24;">🖼️ 6. EZ [13] OMNI-REFERENCE, v45 AUTORIDAD [01] Y [14]–[16]</b><br/>• <code>T2I</code> vs <code>I2I/I2V</code> en <b>[01]</b> es 100% soberano; <code>Slot [1]–[5]</code> pasan sin alteración sintética + RefPacks en <b>[15]</b> y Cobertura de Escena en <b>[16]</b>.</div>`,
        basics: `<div><b style="color:#38bdf8;">🎓 7. BASICS Y PRISM MODEL FOUNDRY</b><br/>• Laboratorio PRISM SVD en DevOps Studio con sincronización en <code>python_embedded</code>.</div>`,
        prism_recipes: `<div><b style="color:#fbbf24;">🧬 8. LAS 9 RECETAS PRISM SVD (<code>ez_h3_01–09</code>)</b><br/>• En UNets crudos usa <code>ez_h3_06</code> Turbo <code>ON</code>; en UNets PRISM/Turbo integrados reduce los pesos un 25–30% (<code>Turbo = OFF</code>) y mantén <code>Audio = 0.00</code> en mezclas visuales (<code>01–04, 07–09</code>).</div>`,
        customLabel: "📝 Notas del Proyecto (Sincronizadas con custom_notes):"
    },
    DE: {
        title: "📝 EZ [11] STUDIO-NOTIZEN, HOW-TO & MODELL-HANDBUCH ([01]➔[16])",
        openWindowBtn: "🗖 HANDBUCH ÖFFNEN",
        tabs: { all: "📚 Alle", howto: "1. Flow [01-16]", suno: "2. Suno MV [12]", models: "3. PRISM & LoRA", prism_recipes: "8. PRISM-Rezepte", upscale: "4. SeedVR2 & 4x", tips: "5. Tips & Tricks", omniref: "6. Omni [13-16]", basics: "7. Basics & Foundry", changelog: "10. Changelog", custom: "📝 Notizen" },
        howto: `<div><b style="color:#22d3ee;">🗺️ 1. VERKABELUNGSGUIDE &amp; AUFLÖSUNG ([01] ➔ [16])</b><br/>• <code>final_width/final_height</code> aus <b>[01]</b> mit <code>video_width/video_height</code> in <b>[06]</b> verbinden (<code>base_width/base_height</code> nur an <b>[03]</b> und <b>[04]</b>).</div>`,
        suno: `<div><b style="color:#f0abfc;">🎵 2. EZ [12] SUNO MV, GLEICHZEITIGER H3-DIALOG + 0.75s BGM-LOOP (-24.0 dB) &amp; BYPASS</b><br/>• Wähle <code>sfx_speech_and_bgm_underlay</code> in <b>[02]</b>: kurze Musikclips (z.B. <code>15s</code>) loopen mit <code>Cinematic_Story_Soundtrack</code> + <code>Sync Audio Slice to Timeline [02]</code> nahtlos per <code>0.75s</code> Cosinus-Crossfade auf statischem <code>-24.0 dB</code> Kinobett (<code>bgm_underlay_volume_db</code>, null Pumpen) unter H3-Dialog &amp; Regen/SFX; <code>fades out</code> / <code>fade to black</code> blendet Bild &amp; Ton synchron in <b>[08]</b> aus.</div>`,
        models: `<div><b style="color:#fbbf24;">💎 3. PRISM ORTHOGONALE SVD, TURBO-SHIELD &amp; MINIMAX H3</b><br/>• Projiziert sekundäre LoRAs und Turbo-LoRAs orthogonal weg vom Haupt-LoRA in <b>[03]</b> und <b>[05]</b>.</div>`,
        upscale: `<div><b style="color:#f472b6;">🚀 4. v45 SEEDVR2 TEMPORAL-UPSCALE, SAFETENSORS &gt; GGUF &amp; RIFE ([08] &amp; [10])</b><br/>• <b>SeedVR2</b> (<code>seedvr2_ema_3b_fp8</code> + <code>ema_vae_fp16</code>) in <code>4n+1</code>-Batches vor RIFE 2x + Auto-Download mit <code>.safetensors</code>-Priorität + <code>enable_frequency_polish = false</code> Standard.</div>`,
        tips: `<div><b style="color:#34d399;">💡 5. TIPS &amp; TRICKS: Monologe (<code>continuous_one_shot</code>), <code>somber_anti_laugh_guard</code>, Voice LoRA &amp; Slot [5]</b><br/>• Für durchgehende Monologe <code>continuous_one_shot</code> wählen (verhindert harte Jump-Cuts). In traurigen Szenen <code>"smile"</code> oder <code>"coughs softly"</code> vermeiden (<code>somber_anti_laugh_guard</code> blockiert Lachen automatisch) und Voice-LoRAs (~7–8 Epochen) in <b>[05]</b> auf <code>Audio = 1.00 / Video = 0.00</code> setzen.</div>`,
        omniref: `<div><b style="color:#fbbf24;">🖼️ 6. EZ [13] OMNI-REFERENCE, v45 [01] AUTORITÄT &amp; [14]–[16]</b><br/>• Strikte <code>T2I</code> vs <code>I2I/I2V</code> Autorität in <b>[01]</b>, 100% unverfälschte <code>Slot [1]–[5]</code> Übergabe, <code>.safetensors</code> RefPacks in <b>[15]</b> und Szenen-Coverage in <b>[16]</b>.</div>`,
        basics: `<div><b style="color:#38bdf8;">🎓 7. BASICS &amp; PRISM MODEL FOUNDRY</b><br/>• PRISM SVD Model Foundry &amp; LoRA Lab mit automatischer <code>python_embedded</code> Synchronisierung.</div>`,
        prism_recipes: `<div><b style="color:#fbbf24;">🧬 8. DIE 9 PRISM-SVD-REZEPTE (<code>ez_h3_01–09</code>)</b><br/>• Auf Raw-UNets <code>ez_h3_06</code> Turbo <code>ON</code> nutzen; auf integrierten PRISM/Turbo-UNets LoRA-Gewichte um 25–30% senken (<code>Turbo = OFF</code>) und <code>Audio = 0.00</code> bei visuellen Merges (<code>01–04, 07–09</code>) halten.</div>`,
        customLabel: "📝 Eigene Projektnotizen (Live synchronisiert mit custom_notes):"
    },
    FR: {
        title: "📝 EZ [11] NOTES STUDIO, GUIDE HOW-TO & MODÈLES ([01]➔[16])",
        openWindowBtn: "🗖 OUVRIR LE MANUEL",
        tabs: { all: "📚 Tout", howto: "1. Flux [01-16]", suno: "2. Suno MV [12]", models: "3. PRISM & LoRA", prism_recipes: "8. Recettes PRISM", upscale: "4. SeedVR2 & 4x", tips: "5. Tips & Tricks", omniref: "6. Omni [13-16]", basics: "7. Basics & Foundry", changelog: "10. Changelog", custom: "📝 Notes" },
        howto: `<div><b style="color:#22d3ee;">🗺️ 1. GUIDE DE CÂBLAGE &amp; RÉSOLUTION ([01] ➔ [16])</b><br/>• Connectez <code>final_width/final_height</code> de <b>[01]</b> à <code>video_width/video_height</code> sur <b>[06]</b> (<code>base_width/base_height</code> uniquement sur <b>[03]</b> et <b>[04]</b>).</div>`,
        suno: `<div><b style="color:#f0abfc;">🎵 2. EZ [12] SUNO MV, VOIX H3 + BOUCLE BGM 0.75s (-24.0 dB), LIP-SYNC 1-PASSE &amp; BYPASS</b><br/>• Choisissez <code>sfx_speech_and_bgm_underlay</code> dans <b>[02]</b> : un extrait court (ex. <code>15s</code>) avec <code>Cinematic_Story_Soundtrack</code> + <code>Sync Audio Slice to Timeline [02]</code> boucle en fondu cosinus <code>0.75s</code> sur un lit fixe à <code>-24.0 dB</code> (<code>bgm_underlay_volume_db</code>, zéro pompage) sous la voix H3 et la pluie/SFX ; écrire <code>fades out</code> / <code>fade to black</code> synchronise le fondu image et audio dans <b>[08]</b>.</div>`,
        models: `<div><b style="color:#fbbf24;">💎 3. SVD ORTHOGONALE PRISM, TURBO-SHIELD &amp; MINIMAX H3</b><br/>• Projette les LoRAs secondaires et les Turbo-LoRAs orthogonalement au LoRA principal dans <b>[03]</b> et <b>[05]</b>.</div>`,
        upscale: `<div><b style="color:#f472b6;">🚀 4. v45 SEEDVR2 DIFFUSION TEMPORELLE, SAFETENSORS &gt; GGUF &amp; RIFE ([08] &amp; [10])</b><br/>• <b>SeedVR2</b> (<code>seedvr2_ema_3b_fp8</code> + <code>ema_vae_fp16</code>) par lots <code>4n+1</code> avant RIFE 2x + téléchargement auto priorité <code>.safetensors</code> + <code>enable_frequency_polish = false</code> par défaut.</div>`,
        tips: `<div><b style="color:#34d399;">💡 5. TIPS &amp; TRICKS : Monologues <code>continuous_one_shot</code>, <code>somber_anti_laugh_guard</code>, Voice LoRA &amp; Slot [5]</b><br/>• Utilisez <code>continuous_one_shot</code> pour éviter les jump-cuts sur un monologue continu. Dans les scènes tristes, évitez <code>"smile"</code> ou <code>"coughs softly"</code> (<code>somber_anti_laugh_guard</code> bloque les rires) et réglez le Voice LoRA (~7–8 époques) sur <code>Audio = 1.00 / Video = 0.00</code> dans <b>[05]</b>.</div>`,
        omniref: `<div><b style="color:#fbbf24;">🖼️ 6. EZ [13] OMNI-REFERENCE, v45 AUTORITÉ [01] &amp; [14]–[16]</b><br/>• Autorité stricte <code>T2I</code> vs <code>I2I/I2V</code> dans <b>[01]</b>, transmission 100% pure des <code>Slot [1]–[5]</code>, RefPacks <code>.safetensors</code> dans <b>[15]</b> et Couverture de Scène dans <b>[16]</b>.</div>`,
        basics: `<div><b style="color:#38bdf8;">🎓 7. BASICS &amp; PRISM MODEL FOUNDRY</b><br/>• Laboratoire PRISM SVD dans DevOps Studio avec synchronisation <code>python_embedded</code>.</div>`,
        prism_recipes: `<div><b style="color:#fbbf24;">🧬 8. LES 9 RECETTES PRISM SVD (<code>ez_h3_01–09</code>)</b><br/>• Sur UNet brut activez <code>ez_h3_06</code> Turbo <code>ON</code> ; sur UNet PRISM/Turbo intégré réduisez les poids de 25–30% (<code>Turbo = OFF</code>) et gardez <code>Audio = 0.00</code> sur les fusions visuelles (<code>01–04, 07–09</code>).</div>`,
        customLabel: "📝 Notes du Projet (Synchronisées avec custom_notes) :"
    },
    ZH: {
        title: "📝 EZ [11] 工作室笔记、操作指南与模型手册 ([01]➔[16])",
        openWindowBtn: "🗖 打开完整手册窗口",
        tabs: { all: "📚 全部", howto: "1. 连线 [01-16]", suno: "2. Suno MV [12]", models: "3. PRISM与LoRA", prism_recipes: "8. PRISM配方", upscale: "4. SeedVR2与超分", tips: "5. 技巧与切镜", omniref: "6. Omni [13-16]", basics: "7. 新手与Foundry", changelog: "10. 更新日志", custom: "📝 笔记" },
        howto: `<div><b style="color:#22d3ee;">🗺️ 1. 节点连线与分辨率指南 ([01] ➔ [16])</b><br/>• 将 <b>[01]</b> 的 <code>final_width/final_height</code> 连接至 <b>[06]</b> 的 <code>video_width/video_height</code> (<code>base_width/base_height</code> 仅连接至 <b>[03]</b> 与 <b>[04]</b>)。</div>`,
        suno: `<div><b style="color:#f0abfc;">🎵 2. EZ [12] SUNO 音乐视频、H3对白+0.75秒无缝BGM循环 (-24.0 dB 静态铺底) 与严格旁路</b><br/>• 在 <b>[02]</b> 选择 <code>sfx_speech_and_bgm_underlay</code>，短音乐片段 (如 <code>15s</code>) 配合 <code>Cinematic_Story_Soundtrack</code> + <code>Sync Audio Slice to Timeline [02]</code> 自动以 <code>0.75s</code> 余弦交叉淡入淡出循环，并以静态 <code>-24.0 dB</code> 影院铺底 (<code>bgm_underlay_volume_db</code>，零抽吸闷盖效应) 柔和混音在 H3 台词与雨声/环境音下方；末镜头写 <code>fades out</code> / <code>fade to black</code> 可在 <b>[08]</b> 同步淡出画面与总音频。</div>`,
        models: `<div><b style="color:#fbbf24;">💎 3. PRISM 正交 SVD、TURBO-SHIELD 与 MINIMAX H3</b><br/>• 在 <b>[03]</b> 与 <b>[05]</b> 中将副槽位 LoRA 与 Turbo LoRA 正交投影至主角色/解剖 LoRA 子空间之外。</div>`,
        upscale: `<div><b style="color:#f472b6;">🚀 4. v45 SEEDVR2 时序扩散超分、Safetensors &gt; GGUF 与原生 RIFE ([08] &amp; [10])</b><br/>• <b>SeedVR2</b> (<code>seedvr2_ema_3b_fp8</code> + <code>ema_vae_fp16</code>) 在 RIFE 2x 前按 <code>4n+1</code> 窗口运行 + 自动下载严格优先 <code>.safetensors</code> + <code>enable_frequency_polish = false</code> 默认。</div>`,
        tips: `<div><b style="color:#34d399;">💡 5. TIPS &amp; TRICKS: 一镜到底独白 (<code>continuous_one_shot</code>)、悲伤防笑保护、Voice LoRA 与 Slot [5]</b><br/>• 单场景独白请选择 <code>continuous_one_shot</code> 防止景别跳切；悲伤镜头避免写 <code>"smile"</code> 或 <code>"coughs softly"</code> (<code>somber_anti_laugh_guard</code> 自动抑制发笑)，H3 声音 LoRA (~7–8 轮) 在 <b>[05]</b> 设为 <code>Audio = 1.00 / Video = 0.00</code>，并支持 <b>[13]</b> 定时切入与 3D 姿态桥接。</div>`,
        omniref: `<div><b style="color:#fbbf24;">🖼️ 6. EZ [13] 全能参考中心、v45 [01] 模式最高权威与 [14]–[16]</b><br/>• <b>[01]</b> 中 <code>T2I</code> 与 <code>I2I/I2V</code> 拥有绝对权威，<code>Slot [1]–[5]</code> 100% 原生无损直通 + <b>[15]</b> 参考包构建器与 <b>[16]</b> 多机位覆盖。</div>`,
        basics: `<div><b style="color:#38bdf8;">🎓 7. 新手指南与 PRISM MODEL FOUNDRY</b><br/>• DevOps Studio 内置 PRISM 模型与 LoRA 实验室，自动同步 <code>python_embedded</code>。</div>`,
        prism_recipes: `<div><b style="color:#fbbf24;">🧬 8. 九大 PRISM 正交 SVD 融合配方 (<code>ez_h3_01–09</code>)</b><br/>• 原生非加速 UNet 开启 <code>ez_h3_06</code> Turbo；内建 PRISM/Turbo 底模需下调权重 25–30% (<code>Turbo = OFF</code>)，纯视觉融合包 (<code>01–04, 07–09</code>) 保持 <code>Audio = 0.00</code>。</div>`,
        customLabel: "📝 自定义项目笔记 (与 custom_notes 实时同步):"
    }
};

export function collapseEzStudioNoteNativeWidgets(node, hideRaw = true) {
    if (!node || !Array.isArray(node.widgets)) return;
    node.widgets.forEach(w => {
        if (!w || w.name === "ez_studio_note_handbook") return;
        if (!w._ezOrigType) {
            w._ezOrigType = w.type;
            w._ezOrigComputeSize = w.computeSize;
            w._ezOrigDraw = w.draw;
        }
        if (hideRaw) {
            w.type = "converted-widget";
            w.computeSize = () => [0, -4];
            w.draw = () => {};
        } else {
            w.type = w._ezOrigType;
            if (w._ezOrigComputeSize) w.computeSize = w._ezOrigComputeSize;
            else delete w.computeSize;
            if (w._ezOrigDraw) w.draw = w._ezOrigDraw;
            else delete w.draw;
        }
    });
    if (app.graph) app.graph.setDirtyCanvas(true, true);
}

function _mapTopicPresetToTab(presetVal) {
    const v = String(presetVal || "").toLowerCase();
    if (v.startsWith("10.") || v.includes("changelog")) return "changelog";
    if (v.startsWith("0.") || v.startsWith("all ") || v.startsWith("alla") || v.includes("komplett") || v.includes("complete studio handbook")) return "all";
    if (v.startsWith("1.") || v.includes("auto-wire") || v.includes("wiring")) return "howto";
    if (v.startsWith("2.") || v.includes("suno")) return "suno";
    if (v.startsWith("3.") || v.includes("prism svd") || v.includes("dialect")) return "models";
    if (v.startsWith("4.") || v.includes("upscale")) return "upscale";
    if (v.startsWith("5.") || v.includes("hysteresis") || v.includes("spektral")) return "tips";
    if (v.startsWith("6.") && v.includes("omni")) return "omniref";
    if (v.startsWith("7.") && v.includes("basics")) return "basics";
    if (v.startsWith("8.") && v.includes("prism merge")) return "prism_recipes";
    if (v.startsWith("9.") || v.includes("custom studio notes") || v.includes("anteckningar")) return "custom";
    return "all";
}

function _mapTabToTopicPreset(tabKey) {
    const prefixMap = {
        all: "All Guides",
        howto: "1.",
        suno: "2.",
        models: "3.",
        upscale: "4.",
        tips: "5.",
        omniref: "6.",
        basics: "7.",
        prism_recipes: "8.",
        custom: "9.",
        changelog: "10.",
        compiled: "All Guides"
    };
    return prefixMap[tabKey] || null;
}

function _formatNoteMarkdownToHtml(mdText, searchQuery = "", isModal = false) {
    const raw = String(mdText || "").trim();
    if (!raw) return `<div style="color:#94a3b8;">${ezUi("note.no_manual", "No manual text available.")}</div>`;
    let safe = raw
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;");
    safe = safe
        .replace(/^###\s+(.+)$/gm, `<div style="font-size:${isModal ? "14px" : "11px"};font-weight:bold;color:#22d3ee;margin:8px 0 4px 0;border-bottom:1px solid #1e293b;padding-bottom:3px;">$1</div>`)
        .replace(/^##\s+(.+)$/gm, `<div style="font-size:${isModal ? "15px" : "11.5px"};font-weight:bold;color:#facc15;margin:10px 0 5px 0;">$1</div>`)
        .replace(/\*\*([^*]+)\*\*/g, `<b style="color:#f8fafc;">$1</b>`)
        .replace(/`([^`]+)`/g, (m, codeTxt) => {
            if (/^https?:\/\//i.test(codeTxt.trim())) {
                const url = codeTxt.trim();
                return `<a href="${url}" target="_blank" rel="noopener noreferrer" style="background:#0c1424;color:#38bdf8;border:1px solid #1e293b;border-radius:3px;padding:1px 5px;font-family:monospace;text-decoration:underline;">${url}</a>`;
            }
            return `<code style="background:#0c1424;color:#38bdf8;border:1px solid #1e293b;border-radius:3px;padding:1px 4px;font-family:monospace;">${codeTxt}</code>`;
        })
        .replace(/^\s*•\s+(.+)$/gm, `<div style="padding-left:10px;margin:2px 0;">• $1</div>`)
        .replace(/^\s*-\s+(.+)$/gm, `<div style="padding-left:10px;margin:2px 0;">• $1</div>`)
        .replace(/^\s*\*\s+(.+)$/gm, `<div style="padding-left:10px;margin:2px 0;">• $1</div>`)
        .replace(/\n/g, "<br/>");
    const q = String(searchQuery || "").trim();
    if (q.length >= 2) {
        try {
            const escQ = q.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
            const re = new RegExp(`(${escQ})`, "gi");
            safe = safe.replace(re, `<mark style="background:#facc15;color:#000;padding:0 2px;border-radius:2px;font-weight:bold;">$1</mark>`);
        } catch (e) {}
    }
    return safe;
}

export const EZ_SWITCHBOARD_GROUPS = {
    enable_qwenvl_compiler_02: ["EZCinematrixQwenVLTimelineCompiler"],
    enable_krea2_image_03_04: [
        "EZCinematrixImageModelAndLoraSplitter",
        "EZCinematrixKrea2ThreeStageSampler",
        "EZCinematrixKrea2DualStageSampler"
    ],
    enable_minimax_video_05_08: [
        "EZCinematrixVideoEngineAndLoraStack",
        "EZCinematrixVideoDirectorAndGuide",
        "EZCinematrixJointAVTemporalSampler",
        "EZCinematrixCinemaVaultPostAndCombine"
    ],
    enable_suno_music_12: ["EZCinematrixSunoMusicVideoStudio"],
    enable_omni_reference_13: ["EZCinematrixOmniReferenceLoader"],
    enable_anatomy_dock_09: ["EZCinematrixNeuralAnatomyContinuityDock"],
    enable_civitai_hub_10: ["EZCinematrixCivitaiController"],
    enable_refpack_builder_15: ["EZCinematrixRefPackBuilder"],
    enable_scene_coverage_16: ["EZCinematrixSceneCoverageAndAngles"]
};

export function syncEzSwitchboardToGraph(node) {
    if (!node || !app.graph || !Array.isArray(app.graph._nodes)) return { active: 0, bypassed: 0 };
    const getW = (name) => Array.isArray(node.widgets) ? node.widgets.find(w => w && w.name === name) : null;
    const wMode = getW("pipeline_execution_mode");
    const wKrea = getW("enable_krea2_image_03_04");
    const wVid = getW("enable_minimax_video_05_08");
    const wBehav = getW("bypass_behavior");

    const modeStr = String(wMode ? wMode.value : "").toLowerCase();
    if (modeStr.startsWith("image_only") || modeStr.includes("endast bild")) {
        if (wKrea) wKrea.value = true;
        if (wVid) wVid.value = false;
    } else if (modeStr.startsWith("video_only") || modeStr.includes("endast video")) {
        if (wKrea) wKrea.value = false;
        if (wVid) wVid.value = true;
    } else if (modeStr.startsWith("full_studio") || modeStr.includes("full studio")) {
        if (wKrea) wKrea.value = true;
        if (wVid) wVid.value = true;
    }

    const useMute = String(wBehav ? wBehav.value : "").toLowerCase().startsWith("mute_mode_2");
    const offMode = useMute ? 2 : 4;
    let activeCount = 0;
    let bypassedCount = 0;

    const swEdition = detectEzNodeEdition(node);
    for (const [wName, clsList] of Object.entries(EZ_SWITCHBOARD_GROUPS)) {
        const wToggle = getW(wName);
        const isEnabled = wToggle ? Boolean(wToggle.value) : true;
        const targetMode = isEnabled ? 0 : offMode;
        const allMatching = [];
        const sameEdMatching = [];
        for (const gNode of app.graph._nodes) {
            if (!gNode || gNode === node) continue;
            if (clsList.includes(stripEzEditionSuffix(gNode.type))) {
                allMatching.push(gNode);
                if (detectEzNodeEdition(gNode) === swEdition) {
                    sameEdMatching.push(gNode);
                }
            }
        }
        const targets = sameEdMatching.length > 0 ? sameEdMatching : allMatching;
        for (const gNode of targets) {
            gNode.mode = targetMode;
            if (stripEzEditionSuffix(gNode.type) === "EZCinematrixSunoMusicVideoStudio") {
                if (!isEnabled) gNode._ezLastSunoMeta = { suno_bypassed: true };
                else if (gNode._ezLastSunoMeta && gNode._ezLastSunoMeta.suno_bypassed) gNode._ezLastSunoMeta = null;
                mountEzSunoStudioHudWidget(gNode, null);
            }
            if (isEnabled) activeCount++;
            else bypassedCount++;
        }
    }
    app.graph.setDirtyCanvas(true, true);
    if (typeof node._ezRefreshSwitchboardDom === "function") {
        node._ezRefreshSwitchboardDom(activeCount, bypassedCount, offMode);
    }
    return { active: activeCount, bypassed: bypassedCount };
}

export function mountEzPipelineSwitchboardWidget(node) {
    if (!node || node._ezSwitchboardMounted) return;
    node._ezSwitchboardMounted = true;

    const getW = (name) => Array.isArray(node.widgets) ? node.widgets.find(w => w && w.name === name) : null;
    const setPresetChoice = (prefix) => {
        const wMode = getW("pipeline_execution_mode");
        if (!wMode) return;
        const vals = (wMode.options && Array.isArray(wMode.options.values)) ? wMode.options.values : [];
        const match = vals.find(v => String(v).toLowerCase().startsWith(prefix));
        wMode.value = match || prefix;
    };

    if (Array.isArray(node.widgets)) {
        for (const w of node.widgets) {
            if (!w || w._ezSwBound) continue;
            w._ezSwBound = true;
            const origCb = w.callback;
            w.callback = function () {
                if (w.name === "enable_krea2_image_03_04" || w.name === "enable_minimax_video_05_08") {
                    setPresetChoice("custom_manual_switches");
                }
                if (origCb) origCb.apply(this, arguments);
                syncEzSwitchboardToGraph(node);
            };
        }
    }

    const wrap = document.createElement("div");
    wrap.style.cssText = "background:transparent;border:none;padding:0;margin:0;overflow:visible;box-sizing:border-box;user-select:none;width:100%;";
    forwardRightClickToNode(wrap, node);

    const innerBox = document.createElement("div");
    innerBox.style.cssText = "background:#0b0d14;border:1.5px solid #a855f7;border-radius:8px;padding:10px 10px 12px 10px;font-family:monospace;color:#e2e8f0;display:flex;flex-direction:column;gap:7px;box-sizing:border-box;width:100%;height:max-content;box-shadow:0 4px 14px rgba(0,0,0,0.45);";
    wrap.appendChild(innerBox);

    const titleRow = document.createElement("div");
    titleRow.style.cssText = "display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid #1e293b;padding-bottom:5px;";
    const titleSpan = document.createElement("span");
    titleSpan.style.cssText = "color:#c084fc;font-weight:bold;font-size:11px;";
    titleSpan.textContent = ezTr("switchboard.remote_header", "🎛️ PIPELINE REMOTE SWITCHBOARD");
    const statusBadge = document.createElement("span");
    statusBadge.style.cssText = "font-size:10px;padding:1px 6px;border-radius:4px;background:#1e1b4b;color:#e9d5ff;border:1px solid #7e22ce;";
    statusBadge.textContent = ezTr("suno.ready", "READY");
    titleRow.appendChild(titleSpan);
    titleRow.appendChild(statusBadge);
    innerBox.appendChild(titleRow);

    const presetRow = document.createElement("div");
    presetRow.style.cssText = "display:grid;grid-template-columns:repeat(3,1fr);gap:6px;";
    const presets = [
        { key: "image_only", lKey: "switchboard.mode_img", defLbl: "🖼️ IMAGE ONLY", sub: "[03-04] ON | [05-08] OFF", krea: true, vid: false },
        { key: "full_studio", lKey: "switchboard.mode_full", defLbl: "🎬 FULL STUDIO", sub: "[03-04] + [05-08] + AV", krea: true, vid: true },
        { key: "video_only", lKey: "switchboard.mode_vid", defLbl: "🎞️ VIDEO ONLY", sub: "I2V | Skip [03-04]", krea: false, vid: true }
    ];
    const presetBtns = {};
    for (const p of presets) {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.style.cssText = "background:#131722;border:1px solid #334155;border-radius:6px;padding:6px 4px;cursor:pointer;color:#e2e8f0;display:flex;flex-direction:column;align-items:center;gap:2px;font-family:monospace;";
        btn.innerHTML = `<span class="ez-sw-p-lbl" style="font-size:10.5px;font-weight:bold;">${ezTr(p.lKey, p.defLbl)}</span><span style="font-size:8.5px;color:#94a3b8;">${p.sub}</span>`;
        btn.onclick = () => {
            setPresetChoice(p.key);
            const wKrea = getW("enable_krea2_image_03_04");
            const wVid = getW("enable_minimax_video_05_08");
            if (wKrea) wKrea.value = p.krea;
            if (wVid) wVid.value = p.vid;
            syncEzSwitchboardToGraph(node);
        };
        presetBtns[p.key] = { btn, spec: p };
        presetRow.appendChild(btn);
    }
    innerBox.appendChild(presetRow);

    const modGrid = document.createElement("div");
    modGrid.style.cssText = "display:grid;grid-template-columns:repeat(3,1fr);gap:6px;";
    const modSpecs = [
        { wName: "enable_qwenvl_compiler_02", label: "🧠 [02] Qwen3-VL" },
        { wName: "enable_krea2_image_03_04", label: "🎨 [03-04] Image" },
        { wName: "enable_minimax_video_05_08", label: "🎬 [05-08] Video" },
        { wName: "enable_anatomy_dock_09", label: "🦴 [09] Anatomy" },
        { wName: "enable_civitai_hub_10", label: "🌐 [10] Civitai" },
        { wName: "enable_suno_music_12", label: "🎵 [12] Suno MV" },
        { wName: "enable_omni_reference_13", label: "🖼️ [13] Omni-Ref" },
        { wName: "enable_refpack_builder_15", label: "📦 [15] RefPack" },
        { wName: "enable_scene_coverage_16", label: "🎥 [16] Angles" },
        { wName: "enable_multitrack_timeline_17", label: "🎞️ [17] Timeline" }
    ];
    const modBtns = {};
    for (const m of modSpecs) {
        const b = document.createElement("button");
        b.type = "button";
        b.style.cssText = "border-radius:5px;padding:6px 7px;cursor:pointer;font-family:monospace;font-size:10px;font-weight:bold;display:flex;justify-content:space-between;align-items:center;border:1px solid #334155;";
        b.onclick = () => {
            const w = getW(m.wName);
            if (w) {
                w.value = !Boolean(w.value);
                if (m.wName === "enable_krea2_image_03_04" || m.wName === "enable_minimax_video_05_08") {
                    setPresetChoice("custom_manual_switches");
                }
                syncEzSwitchboardToGraph(node);
            }
        };
        modBtns[m.wName] = { btn: b, label: m.label };
        modGrid.appendChild(b);
    }
    innerBox.appendChild(modGrid);

    node._ezRefreshSwitchboardDom = (activeCnt, bypassedCnt, offMode) => {
        titleSpan.textContent = ezTr("switchboard.remote_header", "🎛️ PIPELINE REMOTE SWITCHBOARD");
        const wK = getW("enable_krea2_image_03_04");
        const wV = getW("enable_minimax_video_05_08");
        const kOn = wK ? Boolean(wK.value) : true;
        const vOn = wV ? Boolean(wV.value) : true;
        const activePreset = (kOn && !vOn) ? "image_only" : ((!kOn && vOn) ? "video_only" : ((kOn && vOn) ? "full_studio" : "custom"));
        for (const [k, entry] of Object.entries(presetBtns)) {
            const isSel = k === activePreset;
            entry.btn.style.background = isSel ? "linear-gradient(135deg,#581c87,#1e1b4b)" : "#131722";
            entry.btn.style.borderColor = isSel ? "#c084fc" : "#334155";
            entry.btn.style.boxShadow = isSel ? "0 0 10px rgba(192,132,252,0.35)" : "none";
            const lblSpan = entry.btn.querySelector(".ez-sw-p-lbl");
            if (lblSpan) lblSpan.textContent = ezTr(entry.spec.lKey, entry.spec.defLbl);
        }
        const offLbl = offMode === 2 ? "MUTE" : ezTr("switchboard.bypass_count", "BYPASS");
        for (const [wName, info] of Object.entries(modBtns)) {
            const w = getW(wName);
            const isOn = w ? Boolean(w.value) : true;
            info.btn.style.background = isOn ? "rgba(16,185,129,0.16)" : "rgba(168,85,247,0.16)";
            info.btn.style.borderColor = isOn ? "#10b981" : "#a855f7";
            info.btn.style.color = isOn ? "#6ee7b7" : "#d8b4fe";
            info.btn.innerHTML = `<span>${ezEscHtml(info.label)}</span><span style="font-size:9px;padding:1px 4px;border-radius:3px;background:${isOn ? "#065f46" : "#581c87"};color:#fff;">${isOn ? "ON" : offLbl}</span>`;
        }
        statusBadge.textContent = `${ezTr("switchboard.active_count", "ACTIVE")}: ${activeCnt} | ${offLbl}: ${bypassedCnt}`;
    };
    node._ezRefreshSwitchboardLocale = () => syncEzSwitchboardToGraph(node);

    if (typeof node.addDOMWidget === "function") {
        const domW = node.addDOMWidget("ez_switchboard_remote_ui", "div", wrap, {
            serialize: false,
            hideOnZoom: false
        });
        domW.computeSize = (width) => [Math.max(440, width - 20), 256];
    }
    if (Array.isArray(node.size)) {
        node.size[0] = Math.max(node.size[0] || 540, 540);
        node.size[1] = Math.max(node.size[1] || 610, 610);
    }
    setTimeout(() => syncEzSwitchboardToGraph(node), 120);
}

export function mountEzStudioNoteWidget(node, execMeta = null) {
    if (!node) return;
    if (!node._ezStudioNoteState) {
        const wTopic = Array.isArray(node.widgets) ? node.widgets.find(w => w.name === "topic_preset") : null;
        node._ezStudioNoteState = {
            activeTab: wTopic ? _mapTopicPresetToTab(wTopic.value) : "all",
            telemetry: "",
            compiledGuideText: "",
            serverChapters: null,
            allLocalesChapters: null,
            searchQuery: "",
            showRawWidgets: false,
            modalFullscreen: false,
            copyNotice: ""
        };
        collapseEzStudioNoteNativeWidgets(node, true);
    }
    const st = node._ezStudioNoteState;
    if (execMeta) {
        if (execMeta.telemetry_summary) st.telemetry = execMeta.telemetry_summary;
        if (execMeta.compiled_markdown || execMeta.compiled_guide_text) {
            st.compiledGuideText = execMeta.compiled_markdown || execMeta.compiled_guide_text;
        }
        if (execMeta.chapters) st.serverChapters = execMeta.chapters;
        if (execMeta.all_locales) st.allLocalesChapters = execMeta.all_locales;
    }

    const fetchServerManuals = async () => {
        try {
            const wTopic = Array.isArray(node.widgets) ? node.widgets.find(w => w.name === "topic_preset") : null;
            const wNotes = Array.isArray(node.widgets) ? node.widgets.find(w => w.name === "custom_notes") : null;
            const r = await api.fetchApi("/ez_cinematrix/note/manuals", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    locale: EZ_ACTIVE_LOCALE,
                    topic_preset: wTopic ? wTopic.value : "All Guides & Model Tips (Complete Studio Handbook [01]➔[16])",
                    custom_notes: wNotes ? wNotes.value : ""
                })
            });
            const d = await r.json();
            if (d && d.status === "ok") {
                if (d.chapters) st.serverChapters = d.chapters;
                if (d.all_locales) st.allLocalesChapters = d.all_locales;
                if (d.compiled_markdown) st.compiledGuideText = d.compiled_markdown;
                if (typeof node._ezRenderStudioNote === "function") node._ezRenderStudioNote();
            }
        } catch (e) {}
    };

    if (!st._initialFetchDone) {
        st._initialFetchDone = true;
        fetchServerManuals();
    }

    if (Array.isArray(node.widgets)) {
        const wTopic = node.widgets.find(w => w.name === "topic_preset");
        if (wTopic && !wTopic._ezNoteTopicBound) {
            wTopic._ezNoteTopicBound = true;
            const origTopicCb = wTopic.callback;
            wTopic.callback = function (val) {
                st.activeTab = _mapTopicPresetToTab(val);
                fetchServerManuals();
                if (typeof node._ezRenderStudioNote === "function") node._ezRenderStudioNote();
                if (origTopicCb) origTopicCb.apply(this, arguments);
            };
        }
        const wLoc = node.widgets.find(w => w.name === "note_locale");
        if (wLoc && !wLoc._ezNoteLocBound) {
            wLoc._ezNoteLocBound = true;
            const origLocCb = wLoc.callback;
            wLoc.callback = function (val) {
                const rawV = String(val || "EN").trim().toUpperCase();
                for (const code of EZ_SUPPORTED_LOCALES) {
                    if (rawV.startsWith(code)) {
                        setEzActiveLocale(code);
                        break;
                    }
                }
                fetchServerManuals();
                if (origLocCb) origLocCb.apply(this, arguments);
            };
        }
    }
    if (!node._ezStudioNoteDom) {
        const wrap = document.createElement("div");
        wrap.style.cssText = "width:100%;height:100%;background:#090a0f;border:1px solid #22d3ee;border-radius:7px;padding:7px;margin-top:2px;font-family:monospace;color:#f8fafc;display:flex;flex-direction:column;gap:5px;box-sizing:border-box;overflow:hidden;box-shadow:0 4px 16px rgba(0,0,0,0.65);";
        forwardRightClickToNode(wrap, node);
        node._ezStudioNoteDom = wrap;
        if (typeof node.addDOMWidget === "function") {
            const domW = node.addDOMWidget("ez_studio_note_handbook", "div", wrap, { serialize: false, hideOnZoom: false });
            if (domW) {
                domW.computeSize = (w) => [w, Math.max(360, (node.size && node.size[1] ? node.size[1] - 60 : 420))];
            }
        }
        if (node.size[0] < 540 || node.size[1] < 480) {
            node.setSize([Math.max(node.size[0], 560), Math.max(node.size[1], 500)]);
        }
    }

    const resolveActiveChapters = (dict) => {
        const locChapters = (st.allLocalesChapters && st.allLocalesChapters[EZ_ACTIVE_LOCALE]) || st.serverChapters || null;
        return {
            howto: (locChapters && locChapters.howto) || dict.howto || "",
            suno: (locChapters && locChapters.suno) || dict.suno || "",
            models: (locChapters && locChapters.models) || dict.models || "",
            prism_recipes: (locChapters && locChapters.prism_recipes) || (st.serverChapters && st.serverChapters.prism_recipes) || dict.prism_recipes || "",
            upscale: (locChapters && locChapters.upscale) || dict.upscale || "",
            tips: (locChapters && locChapters.tips) || dict.tips || "",
            omniref: (locChapters && locChapters.omniref) || dict.omniref || "### 6. OMNI-REFERENCE [13]\n• 100% Pure Reference Pass-Through (Slot [1]–[4] + Slot [5] Video Scene) & Switchboard [14].",
            basics: (locChapters && locChapters.basics) || dict.basics || "",
            changelog: (st.serverChapters && st.serverChapters.changelog) || (locChapters && locChapters.changelog) || ""
        };
    };

    const getTabLabelMap = (dict) => ({
        all: (dict.tabs && dict.tabs.all) || "📚 All",
        howto: (dict.tabs && dict.tabs.howto) || "1. Flow",
        suno: (dict.tabs && dict.tabs.suno) || "2. Suno MV [12]",
        models: (dict.tabs && dict.tabs.models) || "3. PRISM & Models",
        prism_recipes: (dict.tabs && dict.tabs.prism_recipes) || "8. PRISM Recipes",
        upscale: (dict.tabs && dict.tabs.upscale) || "4. Upscale [08]",
        tips: (dict.tabs && dict.tabs.tips) || "5. Tips & Tricks",
        omniref: (dict.tabs && dict.tabs.omniref) || "6. Omni [13/14]",
        basics: (dict.tabs && dict.tabs.basics) || "7. Basics & Foundry",
        changelog: (dict.tabs && dict.tabs.changelog) || "10. Changelog",
        compiled: ezUi("note.compiled_tab", "📄 Text Output"),
        custom: (dict.tabs && dict.tabs.custom) || "📝 Scratchpad"
    });

    const buildBodyHtml = (dict, wNotes, isModal = false) => {
        const ch = resolveActiveChapters(dict);
        const fSize = isModal ? "12.5px" : "10.5px";
        if (st.activeTab === "custom") {
            const curVal = wNotes ? String(wNotes.value || "") : "";
            return `<div style="display:flex;flex-direction:column;gap:6px;flex:1;min-height:${isModal ? "380px" : "180px"};">
              <div style="font-size:${isModal ? "12px" : "9.5px"};color:#22d3ee;font-weight:bold;">${dict.customLabel || ezTr("note.tab.custom", "📝 Scratchpad")}</div>
              <textarea class="ez-note-scratch" style="flex:1;width:100%;min-height:${isModal ? "360px" : "160px"};background:#0c0d12;color:#f8fafc;border:1px solid #334155;border-radius:6px;padding:8px;font-family:monospace;font-size:${isModal ? "12px" : "10.5px"};resize:vertical;box-sizing:border-box;">${curVal.replace(/</g, "&lt;")}</textarea>
            </div>`;
        }
        if (st.activeTab === "compiled") {
            const compRaw = st.compiledGuideText || [ch.howto, ch.omniref, ch.suno, ch.models, ch.prism_recipes, ch.upscale, ch.tips, ch.basics, ch.changelog].filter(Boolean).join("\n\n");
            return `<div style="display:flex;flex-direction:column;gap:6px;flex:1;min-height:0;">
              <div style="font-size:${isModal ? "11.5px" : "9.5px"};color:#facc15;font-weight:bold;">${ezUi("note.compiled_title", "📄 Live preview of compiled_guide_text output:")}</div>
              <pre style="flex:1;margin:0;background:#07090e;color:#e2e8f0;border:1px solid #1e293b;border-radius:6px;padding:10px;font-family:monospace;font-size:${isModal ? "11.5px" : "10px"};white-space:pre-wrap;overflow-y:auto;line-height:1.5;">${compRaw.replace(/</g, "&lt;")}</pre>
            </div>`;
        }
        if (st.activeTab === "all") {
            const allParts = [ch.howto, ch.omniref, ch.suno, ch.models, ch.prism_recipes, ch.upscale, ch.tips, ch.basics, ch.changelog]
                .filter(Boolean)
                .map(part => _formatNoteMarkdownToHtml(part, st.searchQuery, isModal))
                .join(`<hr style="border:none;border-top:1px solid #1e293b;margin:10px 0;"/>`);
            return `<div style="font-size:${fSize};line-height:1.6;color:#e2e8f0;overflow-y:auto;padding:4px;">${allParts}</div>`;
        }
        const singleMd = ch[st.activeTab] || ch.howto;
        return `<div style="font-size:${fSize};line-height:1.6;color:#e2e8f0;overflow-y:auto;padding:4px;">${_formatNoteMarkdownToHtml(singleMd, st.searchQuery, isModal)}</div>`;
    };

    const syncTabSelection = (nextTab) => {
        st.activeTab = nextTab;
        const wTopic = Array.isArray(node.widgets) ? node.widgets.find(w => w.name === "topic_preset") : null;
        const mappedPrefix = _mapTabToTopicPreset(nextTab);
        if (wTopic && mappedPrefix && wTopic.options && Array.isArray(wTopic.options.values)) {
            const foundOpt = wTopic.options.values.find(opt => String(opt).startsWith(mappedPrefix));
            if (foundOpt) wTopic.value = foundOpt;
        }
        fetchServerManuals();
        renderNote();
        if (node._ezStudioNoteModalOverlay) renderStudioNoteModal();
    };

    const copyActiveManualText = async () => {
        const dict = EZ_STUDIO_NOTE_I18N[EZ_ACTIVE_LOCALE] || EZ_STUDIO_NOTE_I18N.EN;
        const ch = resolveActiveChapters(dict);
        const txt = st.activeTab === "compiled" || st.activeTab === "all"
            ? (st.compiledGuideText || [ch.howto, ch.omniref, ch.suno, ch.models, ch.prism_recipes, ch.upscale, ch.tips, ch.basics, ch.changelog].filter(Boolean).join("\n\n"))
            : (ch[st.activeTab] || st.compiledGuideText || "");
        try {
            await navigator.clipboard.writeText(String(txt || ""));
            st.copyNotice = ezUi("note.copied", "✓ Copied!");
            renderNote();
            if (node._ezStudioNoteModalOverlay) renderStudioNoteModal();
            setTimeout(() => {
                st.copyNotice = "";
                renderNote();
                if (node._ezStudioNoteModalOverlay) renderStudioNoteModal();
            }, 1800);
        } catch (e) {}
    };

    const openStudioNoteModal = () => {
        if (node._ezStudioNoteModalOverlay) {
            renderStudioNoteModal();
            return;
        }
        const ov = document.createElement("div");
        ov.style.cssText = "position:fixed;inset:0;background:rgba(4,6,12,0.88);backdrop-filter:blur(6px);z-index:100000;display:flex;align-items:center;justify-content:center;padding:16px;box-sizing:border-box;font-family:monospace;color:#f8fafc;";
        ov.onclick = (e) => { if (e.target === ov) closeStudioNoteModal(); };
        document.body.appendChild(ov);
        node._ezStudioNoteModalOverlay = ov;
        renderStudioNoteModal();
    };

    const closeStudioNoteModal = () => {
        if (node._ezStudioNoteModalOverlay) {
            node._ezStudioNoteModalOverlay.remove();
            node._ezStudioNoteModalOverlay = null;
        }
    };

    const renderStudioNoteModal = () => {
        const ov = node._ezStudioNoteModalOverlay;
        if (!ov) return;
        const dict = EZ_STUDIO_NOTE_I18N[EZ_ACTIVE_LOCALE] || EZ_STUDIO_NOTE_I18N.EN;
        const tabLabels = getTabLabelMap(dict);
        const wNotes = Array.isArray(node.widgets) ? node.widgets.find(w => w.name === "custom_notes") : null;
        const tabKeys = ["all", "howto", "suno", "models", "prism_recipes", "upscale", "tips", "omniref", "basics", "changelog", "compiled", "custom"];
        const sidebarBtns = tabKeys.map(k => {
            const act = st.activeTab === k;
            return `<button data-mntab="${k}" style="width:100%;text-align:left;background:${act ? "#22d3ee" : "#13161f"};color:${act ? "#000" : "#e2e8f0"};border:1px solid ${act ? "#22d3ee" : "#334155"};border-radius:6px;padding:8px 10px;font-size:11px;font-weight:bold;cursor:pointer;">${tabLabels[k]}</button>`;
        }).join("");
        const langBtns = EZ_SUPPORTED_LOCALES.map(loc => {
            const act = loc === EZ_ACTIVE_LOCALE;
            return `<button data-mnloc="${loc}" style="background:${act ? "#38bdf8" : "#1e293b"};color:${act ? "#000" : "#cbd5e1"};border:none;border-radius:4px;padding:4px 8px;font-size:10.5px;font-weight:bold;cursor:pointer;">${loc}</button>`;
        }).join("");
        const bodyHtml = buildBodyHtml(dict, wNotes, true);
        const telemHtml = st.telemetry ? `<div style="font-size:11px;color:#34d399;background:#0c0d12;border:1px solid #1e293b;border-radius:6px;padding:6px 10px;">${st.telemetry}</div>` : "";
        const boxSize = st.modalFullscreen
            ? "width:99vw;height:98vh;"
            : "width:min(1180px, 95vw);height:min(820px, 90vh);resize:both;";
        ov.innerHTML = `
          <div style="${boxSize}background:#090a0f;border:2px solid #22d3ee;border-radius:12px;padding:14px;display:flex;flex-direction:column;gap:10px;box-shadow:0 24px 64px rgba(0,0,0,0.9);overflow:hidden;">
            <div style="display:flex;justify-content:space-between;align-items:center;background:#11131a;border:1px solid #1e293b;border-radius:8px;padding:8px 12px;gap:10px;flex-wrap:wrap;flex-shrink:0;">
              <div style="display:flex;align-items:center;gap:10px;">
                <span style="font-size:13px;font-weight:bold;color:#22d3ee;">${dict.title} // INTERACTIVE STUDIO MANUAL HUB</span>
                <span style="font-size:10px;background:#0e293b;color:#38bdf8;padding:2px 7px;border-radius:4px;">${ezUi("note.replaces_preview", "Replaces Preview as Text")}</span>
              </div>
              <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
                <input type="text" class="ez-note-modal-search" value="${st.searchQuery.replace(/"/g, "&quot;")}" placeholder="${ezUi("note.search_ph", "🔍 Search manuals...").replace(/"/g, "&quot;")}" style="background:#090a0f;color:#f8fafc;border:1px solid #334155;border-radius:5px;padding:4px 8px;font-size:11px;width:180px;" />
                <button class="ez-note-modal-copy" style="background:#10b981;color:#000;border:none;border-radius:5px;padding:5px 10px;font-size:10.5px;font-weight:bold;cursor:pointer;">${st.copyNotice || ezUi("note.copy_chapter", "📋 Copy Chapter")}</button>
                ${langBtns}
                <button class="ez-note-modal-max" style="background:#334155;color:#f8fafc;border:none;border-radius:5px;padding:5px 10px;font-size:10.5px;font-weight:bold;cursor:pointer;">${st.modalFullscreen ? ezUi("note.restore", "🗗 Restore") : ezUi("note.fullscreen", "⛶ Fullscreen")}</button>
                <button class="ez-note-modal-close" style="background:#ef4444;color:#fff;border:none;border-radius:5px;padding:5px 12px;font-size:11px;font-weight:bold;cursor:pointer;">${ezTr("hub.modal.close", "✕ CLOSE")}</button>
              </div>
            </div>
            <div style="flex:1;min-height:0;display:grid;grid-template-columns:220px 1fr;gap:10px;overflow:hidden;">
              <div style="background:#11131a;border:1px solid #1e293b;border-radius:8px;padding:8px;display:flex;flex-direction:column;gap:5px;overflow-y:auto;">
                <div style="font-size:10px;color:#94a3b8;font-weight:bold;padding:2px 4px;">${ezUi("note.chapters_hdr", "CHAPTERS & VIEWS")}</div>
                ${sidebarBtns}
              </div>
              <div class="ez-note-modal-body" style="background:#11131a;border:1px solid #1e293b;border-radius:8px;padding:14px;display:flex;flex-direction:column;overflow-y:auto;min-height:0;">
                ${bodyHtml}
              </div>
            </div>
            ${telemHtml}
          </div>
        `;
        if (!ov._ezKeyGuardBound) {
            ov._ezKeyGuardBound = true;
            ["keydown", "keyup", "keypress"].forEach(evName => {
                ov.addEventListener(evName, (ev) => {
                    const t = ev.target;
                    if (t && (t.tagName === "INPUT" || t.tagName === "TEXTAREA" || t.tagName === "SELECT")) {
                        ev.stopPropagation();
                    }
                });
            });
        }
        const closeBtn = ov.querySelector(".ez-note-modal-close");
        if (closeBtn) closeBtn.onclick = () => closeStudioNoteModal();
        const maxBtn = ov.querySelector(".ez-note-modal-max");
        if (maxBtn) maxBtn.onclick = () => { st.modalFullscreen = !st.modalFullscreen; renderStudioNoteModal(); };
        const copyBtn = ov.querySelector(".ez-note-modal-copy");
        if (copyBtn) copyBtn.onclick = () => copyActiveManualText();
        const bindModalScratchInput = (scopeEl) => {
            const ta = scopeEl ? scopeEl.querySelector(".ez-note-scratch") : null;
            if (ta && wNotes) {
                ta.oninput = () => { wNotes.value = ta.value; renderNote(); };
            }
        };
        const sIn = ov.querySelector(".ez-note-modal-search");
        if (sIn) {
            sIn.oninput = () => {
                st.searchQuery = sIn.value || "";
                renderNote();
                const mBody = ov.querySelector(".ez-note-modal-body");
                if (mBody) {
                    mBody.innerHTML = buildBodyHtml(dict, wNotes, true);
                    bindModalScratchInput(mBody);
                }
            };
        }
        ov.querySelectorAll("[data-mntab]").forEach(b => {
            b.onclick = () => syncTabSelection(b.getAttribute("data-mntab"));
        });
        ov.querySelectorAll("[data-mnloc]").forEach(b => {
            b.onclick = () => {
                setEzActiveLocale(b.getAttribute("data-mnloc"));
                fetchServerManuals();
            };
        });
        bindModalScratchInput(ov);
    };

    const renderNote = () => {
        const wrap = node._ezStudioNoteDom;
        if (!wrap) return;
        const dict = EZ_STUDIO_NOTE_I18N[EZ_ACTIVE_LOCALE] || EZ_STUDIO_NOTE_I18N.EN;
        const tabLabels = getTabLabelMap(dict);
        const wNotes = Array.isArray(node.widgets) ? node.widgets.find(w => w.name === "custom_notes") : null;
        const tabKeys = ["all", "howto", "suno", "models", "prism_recipes", "upscale", "tips", "omniref", "basics", "changelog", "compiled", "custom"];
        const tabBtns = tabKeys.map(k => {
            const act = st.activeTab === k;
            return `<button data-ntab="${k}" style="background:${act ? "#22d3ee" : "#11131a"};color:${act ? "#000" : "#e2e8f0"};border:1px solid ${act ? "#22d3ee" : "#334155"};border-radius:4px;padding:3px 6px;font-size:8.5px;font-weight:bold;cursor:pointer;">${tabLabels[k]}</button>`;
        }).join("");
        const langBtns = EZ_SUPPORTED_LOCALES.map(loc => {
            const act = loc === EZ_ACTIVE_LOCALE;
            return `<button data-nloc="${loc}" style="background:${act ? "#38bdf8" : "#1e293b"};color:${act ? "#000" : "#cbd5e1"};border:none;border-radius:3px;padding:2px 5px;font-size:8px;font-weight:bold;cursor:pointer;">${loc}</button>`;
        }).join("");
        const bodyHtml = buildBodyHtml(dict, wNotes, false);
        const telemHtml = st.telemetry ? `<div style="font-size:8.5px;color:#34d399;background:#0c0d12;border:1px solid #1e293b;border-radius:4px;padding:3px 6px;flex-shrink:0;">${st.telemetry}</div>` : "";
        wrap.innerHTML = `
          <div style="display:flex;justify-content:space-between;align-items:center;background:#11131a;border:1px solid #1e293b;border-radius:5px;padding:4px 7px;gap:5px;flex-wrap:wrap;flex-shrink:0;">
            <span style="font-size:9.5px;font-weight:bold;color:#22d3ee;">${dict.title}</span>
            <div style="display:flex;align-items:center;gap:4px;flex-wrap:wrap;">
              <button class="ez-note-open-win" style="background:linear-gradient(90deg,#22d3ee,#38bdf8);color:#000;border:none;border-radius:4px;padding:3px 8px;font-size:9px;font-weight:bold;cursor:pointer;">${dict.openWindowBtn || ezTr("note.open_webwin", "🗖 OPEN HANDBOOK WINDOW")}</button>
              <button class="ez-note-copy-btn" style="background:#10b981;color:#000;border:none;border-radius:3px;padding:2px 6px;font-size:8px;font-weight:bold;cursor:pointer;" title="${ezUi("note.copy_chapter", "Copy").replace(/"/g, "&quot;")}">${st.copyNotice || "📋"}</button>
              <button class="ez-note-raw-toggle" style="background:#1e293b;color:#cbd5e1;border:1px solid #334155;border-radius:3px;padding:2px 5px;font-size:8px;cursor:pointer;" title="${ezUi("note.raw_toggle_tip", "Show/Hide raw ComfyUI widgets").replace(/"/g, "&quot;")}">⚙️</button>
              <div style="display:flex;gap:2px;">${langBtns}</div>
            </div>
          </div>
          <div style="display:flex;gap:3px;flex-wrap:wrap;flex-shrink:0;">${tabBtns}</div>
          <div style="flex:1;min-height:220px;background:#11131a;border:1px solid #1e293b;border-radius:5px;padding:7px;display:flex;flex-direction:column;overflow-y:auto;">${bodyHtml}</div>
          ${telemHtml}
        `;
        if (!wrap._ezKeyGuardBound) {
            wrap._ezKeyGuardBound = true;
            ["keydown", "keyup", "keypress"].forEach(evName => {
                wrap.addEventListener(evName, (ev) => {
                    const t = ev.target;
                    if (t && (t.tagName === "INPUT" || t.tagName === "TEXTAREA" || t.tagName === "SELECT")) {
                        ev.stopPropagation();
                    }
                });
            });
        }
        const openWinBtn = wrap.querySelector(".ez-note-open-win");
        if (openWinBtn) openWinBtn.onclick = () => openStudioNoteModal();
        const copyBtn = wrap.querySelector(".ez-note-copy-btn");
        if (copyBtn) copyBtn.onclick = () => copyActiveManualText();
        const rawBtn = wrap.querySelector(".ez-note-raw-toggle");
        if (rawBtn) {
            rawBtn.onclick = () => {
                st.showRawWidgets = !st.showRawWidgets;
                collapseEzStudioNoteNativeWidgets(node, !st.showRawWidgets);
                renderNote();
            };
        }
        wrap.querySelectorAll("[data-ntab]").forEach(b => {
            b.onclick = () => syncTabSelection(b.getAttribute("data-ntab"));
        });
        wrap.querySelectorAll("[data-nloc]").forEach(b => {
            b.onclick = () => {
                setEzActiveLocale(b.getAttribute("data-nloc"));
                fetchServerManuals();
            };
        });
        const ta = wrap.querySelector(".ez-note-scratch");
        if (ta && wNotes) {
            ta.oninput = () => { wNotes.value = ta.value; };
        }
    };
    node._ezRenderStudioNote = () => {
        renderNote();
        if (node._ezStudioNoteModalOverlay) renderStudioNoteModal();
    };
    renderNote();
}

export function mountEz17PolishHudWidget(node, meta = null) {
    if (!node) return;
    if (meta && typeof meta === "object") {
        node._ezLast17PolishMeta = meta;
    }
    const info = meta || node._ezLast17PolishMeta || null;
    if (!info || typeof info !== "object") return;
    const isComp = Boolean(info.complement_active || info.ez17_mode === "complement_polish");
    const rep = (info.polish_report && typeof info.polish_report === "object") ? info.polish_report : {};
    const warnings = Array.isArray(rep.warnings) ? rep.warnings : [];
    const previewTxt = String(info.polished_preview || "").trim();
    const computeHudH = () => {
        let h = 84;
        if (warnings.length > 0) h += Math.min(46, 16 + warnings.length * 14);
        if (node._ez17PreviewOpen && previewTxt) h += 118;
        return h;
    };
    if (!node._ez17PolishHudDom) {
        const wrap = document.createElement("div");
        wrap.style.cssText = "width:100%;background:#090b12;border:1px solid #10b981;border-radius:7px;padding:7px 9px;margin:0;font-family:monospace;color:#e2e8f0;display:flex;flex-direction:column;gap:5px;box-sizing:border-box;overflow:hidden;";
        wrap.innerHTML = `
          <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;flex-wrap:wrap;">
            <span class="ez17-mode-badge" style="font-size:10px;font-weight:bold;padding:2px 7px;border-radius:4px;letter-spacing:0.3px;"></span>
            <div style="display:flex;align-items:center;gap:5px;">
              <span class="ez17-llm-badge" style="font-size:9px;padding:1px 6px;border-radius:4px;background:#0f172a;border:1px solid #334155;color:#94a3b8;"></span>
              <button type="button" class="ez17-preview-toggle" style="background:#111827;color:#38bdf8;border:1px solid #1e40af;border-radius:4px;padding:1px 6px;font-size:9px;font-family:monospace;font-weight:bold;cursor:pointer;">👁️ Script</button>
            </div>
          </div>
          <div class="ez17-stats-row" style="display:flex;gap:8px;flex-wrap:wrap;font-size:9.5px;color:#cbd5e1;background:#0f1320;border:1px solid #1e293b;border-radius:4px;padding:4px 7px;"></div>
          <div class="ez17-warn-box" style="display:none;font-size:9px;color:#fcd34d;background:rgba(120,53,15,0.28);border:1px solid #b45309;border-radius:4px;padding:3px 7px;line-height:1.35;"></div>
          <pre class="ez17-preview-box" style="display:none;margin:0;max-height:110px;overflow-y:auto;background:#05070d;border:1px solid #1e293b;border-radius:4px;padding:5px 7px;font-size:9px;line-height:1.35;color:#94a3b8;white-space:pre-wrap;word-break:break-word;"></pre>
        `;
        forwardRightClickToNode(wrap, node);
        const toggleBtn = wrap.querySelector(".ez17-preview-toggle");
        if (toggleBtn) {
            for (const evName of ["pointerdown", "mousedown", "click"]) {
                toggleBtn.addEventListener(evName, (ev) => ev.stopPropagation());
            }
            toggleBtn.addEventListener("click", (ev) => {
                ev.preventDefault();
                node._ez17PreviewOpen = !node._ez17PreviewOpen;
                mountEz17PolishHudWidget(node, null);
                if (typeof node.setSize === "function" && Array.isArray(node.size)) {
                    const reqH = Math.max(node.size[1], node.computeSize ? node.computeSize()[1] : node.size[1]);
                    node.setSize([node.size[0], reqH]);
                }
                if (app && app.graph) app.graph.setDirtyCanvas(true, true);
            });
        }
        node._ez17PolishHudDom = wrap;
        if (typeof node.addDOMWidget === "function") {
            const domW = node.addDOMWidget("ez17_director_polish_hud", "div", wrap, {
                serialize: false,
                hideOnZoom: false,
                getMinHeight: () => computeHudH(),
                getMaxHeight: () => computeHudH(),
            });
            if (domW) {
                domW.computeSize = (w) => [w, computeHudH()];
                node._ez17PolishHudWidget = domW;
            }
        }
    }
    const wrap = node._ez17PolishHudDom;
    wrap.style.borderColor = isComp ? "#10b981" : "#a855f7";
    const badgeEl = wrap.querySelector(".ez17-mode-badge");
    const llmEl = wrap.querySelector(".ez17-llm-badge");
    const statsEl = wrap.querySelector(".ez17-stats-row");
    const warnEl = wrap.querySelector(".ez17-warn-box");
    const prevEl = wrap.querySelector(".ez17-preview-box");
    const toggleBtn = wrap.querySelector(".ez17-preview-toggle");

    if (badgeEl) {
        if (isComp) {
            badgeEl.textContent = "✨ COMPLEMENT DIRECTOR'S POLISH [02 ➔ 17 ➔ 06]";
            badgeEl.style.background = "rgba(6, 78, 59, 0.9)";
            badgeEl.style.color = "#34d399";
            badgeEl.style.border = "1px solid #059669";
        } else {
            badgeEl.textContent = "🎬 STANDALONE VIBE-MOVIE STUDIO";
            badgeEl.style.background = "rgba(88, 28, 135, 0.85)";
            badgeEl.style.color = "#e9d5ff";
            badgeEl.style.border = "1px solid #9333ea";
        }
    }
    if (llmEl) {
        const st = String(rep.llm_polish_status || "disabled");
        if (st === "applied") {
            llmEl.textContent = "🧠 LLM Polish: ACTIVE";
            llmEl.style.color = "#22d3ee";
            llmEl.style.borderColor = "#0891b2";
        } else if (st.startsWith("fallback")) {
            llmEl.textContent = "🧠 LLM: Fallback (Rules OK)";
            llmEl.style.color = "#fbbf24";
            llmEl.style.borderColor = "#b45309";
        } else {
            llmEl.textContent = isComp ? "⚡ Rule Engine (0 VRAM)" : "⚡ EDL Compiler";
            llmEl.style.color = "#94a3b8";
            llmEl.style.borderColor = "#334155";
        }
    }
    if (statsEl) {
        if (isComp) {
            const shotsN = Number(rep.shot_count || info.v1_shots || 0);
            const camN = Number(rep.camera_enhancements || 0);
            const jlTxt = rep.jl_cut_bridge ? "+J/L" : "";
            const dTot = Number(rep.dialogue_tags_total || 0);
            const dWrap = Number(rep.quoted_dialogue_wrapped || 0);
            const stFix = Number(rep.style_and_drift_fixes || 0);
            const durS = Number(info.total_duration_sec || 0).toFixed(1);
            statsEl.textContent = `🎞️ ${shotsN} shots (${durS}s) · 🎥 Cam:${camN}${jlTxt} · 🗣️ <d>:${dTot}${dWrap > 0 ? ` (+${dWrap} wrapped)` : ""} · 🎨 Style/Drift:${stFix}`;
        } else {
            const durS = Number(info.total_duration_sec || 0).toFixed(1);
            statsEl.textContent = `🎞️ V1:${Number(info.v1_shots || 0)} · V2:${Number(info.v2_inserts || 0)} · ⏱️ ${durS}s · QC:${String(info.qc_status || "PASS")}`;
        }
    }
    if (warnEl) {
        if (warnings.length > 0) {
            warnEl.style.display = "block";
            warnEl.textContent = "⚠️ " + warnings.slice(0, 3).join(" | ");
        } else {
            warnEl.style.display = "none";
            warnEl.textContent = "";
        }
    }
    if (prevEl) {
        if (node._ez17PreviewOpen && previewTxt) {
            prevEl.style.display = "block";
            prevEl.textContent = previewTxt;
        } else {
            prevEl.style.display = "none";
        }
    }
    if (toggleBtn) {
        toggleBtn.textContent = node._ez17PreviewOpen ? "🙈 Hide Script" : "👁️ Script";
    }
}

export function mountEzSunoStudioHudWidget(node, sm = null) {
    if (!node) return;
    if (sm && typeof sm === "object") {
        node._ezLastSunoMeta = sm;
        if (!sm.suno_bypassed) {
            const cachedSunoP = String(sm.audio_path || sm.source_audio_path || sm.master_wav_path || sm.filename || "").trim();
            if (cachedSunoP && !/^none/i.test(cachedSunoP)) {
                node._ezCachedSunoAudioPath = cachedSunoP;
            }
        }
    }
    const meta = sm || node._ezLastSunoMeta || null;
    if (typeof node._ezSunoSplitRatio !== "number") {
        const savedRatio = parseFloat(localStorage.getItem("ez_suno_split_ratio") || "0.42");
        node._ezSunoSplitRatio = (!isNaN(savedRatio) && savedRatio >= 0.20 && savedRatio <= 0.78) ? savedRatio : 0.42;
    }
    const computeSunoHudHeight = () => {
        const nodeH = Array.isArray(node.size) ? Number(node.size[1] || 740) : 740;
        const fixedOverhead = 340;
        const flexArea = Math.max(360, nodeH - fixedOverhead);
        const ratio = Math.max(0.24, Math.min(0.80, Number(node._ezSunoSplitRatio || 0.48)));
        return Math.round(Math.max(275, Math.min(flexArea - 70, flexArea * ratio)));
    };
    const isFreemiumEd = detectEzNodeEdition(node) === "FREEMIUM";
    if (!node._ezSunoHudDom) {
        const wrap = document.createElement("div");
        wrap.style.cssText = "width:100%;height:100%;background:#090a0f;border:1px solid #e879f9;border-radius:8px;padding:0 12px 10px 12px;margin:0;font-family:monospace;color:#f8fafc;display:flex;flex-direction:column;gap:6px;box-sizing:border-box;overflow:hidden;box-shadow:inset 0 0 18px rgba(232,121,249,0.08);";
        wrap.innerHTML = `
          <div class="ez-suno-splitter" title="${ezUi("suno.splitter_tip", "Drag up or down to resize Lyrics vs Suno Studio").replace(/"/g, "&quot;")}" style="display:flex;justify-content:center;align-items:center;gap:8px;height:18px;min-height:18px;margin:0 -12px 2px -12px;background:linear-gradient(180deg,#1e1b4b 0%,#11131a 100%);border-bottom:1px solid #701a75;cursor:ns-resize;user-select:none;flex-shrink:0;">
            <span style="width:28px;height:3px;border-radius:2px;background:#e879f9;opacity:0.8;"></span>
            <span class="ez-suno-splitter-lbl" style="font-size:8.5px;color:#f0abfc;font-weight:bold;letter-spacing:0.5px;">↕ ${ezUi("suno.splitter_tip", "DRAG TO RESIZE LYRICS / SUNO HUD").toUpperCase()}</span>
            <span style="width:28px;height:3px;border-radius:2px;background:#e879f9;opacity:0.8;"></span>
          </div>
          <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;border-bottom:1px solid #1e293b;padding-bottom:5px;flex-shrink:0;">
            <span class="ez-suno-title" style="font-size:11px;color:#f0abfc;font-weight:bold;letter-spacing:0.3px;">🎵 AUDIO, MUSIC &amp; MEDIA STUDIO (48 kHz STEREO)</span>
            <span class="ez-suno-badge" style="font-size:9.5px;background:#1e1b4b;color:#e879f9;border:1px solid #701a75;border-radius:4px;padding:2px 7px;font-weight:bold;">${ezTr("suno.ready", "READY")}</span>
          </div>
          <audio class="ez-suno-aud" controls preload="metadata" style="width:100%;height:38px;min-height:38px;border-radius:6px;background:#11131a;flex-shrink:0;display:block;"></audio>
          <div class="ez-suno-meta-bar" style="display:flex;gap:8px;flex-wrap:wrap;font-size:9.5px;color:#cbd5e1;background:#11131a;border:1px solid #1e293b;border-radius:5px;padding:4px 8px;flex-shrink:0;"></div>
          <div class="ez-suno-mv-bar" style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;background:#11131a;border:1px solid #4c1d95;border-radius:5px;padding:4px 6px;flex-shrink:0;">
            <select class="ez-suno-mv-style" aria-label="Music Video Style" style="background:#090a0f;color:#f0abfc;border:1px solid #6b21a8;border-radius:4px;padding:2px 5px;font-size:9.5px;font-family:monospace;cursor:pointer;flex:0 1 auto;">
              <option value="auto" selected>${ezUi("suno.mv_style_auto", "✨ Auto (Ref ➔ Locked Stage / T2V ➔ Story)")}</option>
              <option value="story_cuts">${ezTr("suno.story_mv", ezUi("suno.mv_style_story", "🎬 Story-MV (Scene Cuts)"))}</option>
              <option value="locked_stage">${ezTr("suno.scene_mv", ezUi("suno.mv_style_stage", "🎤 Stage-MV (Locked Camera)"))}</option>
            </select>
            <button type="button" class="ez-suno-mv-btn" aria-label="Build Music Video Prompt" style="flex:1 1 160px;background:linear-gradient(90deg,#7e22ce 0%,#c026d3 100%);color:#ffffff;border:1px solid #f0abfc;border-radius:4px;padding:3px 8px;font-size:9.5px;font-weight:bold;font-family:monospace;cursor:pointer;white-space:nowrap;">${ezTr("suno.build_mv_btn", "🎬 Build MV Prompt ➔ [02]")}</button>
            <button type="button" class="ez-suno-mv-copy" aria-label="Copy Music Video Prompt" style="background:#1e1b4b;color:#e879f9;border:1px solid #701a75;border-radius:4px;padding:3px 7px;font-size:9.5px;font-weight:bold;font-family:monospace;cursor:pointer;">📋</button>
          </div>
          <div class="ez-media12-bar" style="display:flex;flex-direction:column;gap:4px;background:#0e1220;border:1px solid #1e3a5f;border-radius:5px;padding:5px 6px;flex-shrink:0;">
            <div style="display:flex;align-items:center;gap:5px;flex-wrap:wrap;">
              <button type="button" class="ez-m12-yt-btn" style="background:linear-gradient(90deg,#991b1b 0%,#dc2626 100%);color:#fff;border:1px solid #f87171;border-radius:4px;padding:3px 7px;font-size:9px;font-weight:bold;font-family:monospace;cursor:pointer;white-space:nowrap;"></button>
              <label class="ez-m12-slot5-lbl" style="display:inline-flex;align-items:center;gap:3px;font-size:8.5px;color:#cbd5e1;cursor:pointer;user-select:none;white-space:nowrap;">
                <input type="checkbox" class="ez-m12-slot5-chk" style="margin:0;cursor:pointer;" />
                <span class="ez-m12-slot5-txt"></span>
              </label>
              <button type="button" class="ez-m12-mic-btn" style="background:#0f766e;color:#ecfeff;border:1px solid #2dd4bf;border-radius:4px;padding:3px 7px;font-size:9px;font-weight:bold;font-family:monospace;cursor:pointer;white-space:nowrap;"></button>
              <button type="button" class="ez-m12-cam-btn" style="background:#1d4ed8;color:#eff6ff;border:1px solid #60a5fa;border-radius:4px;padding:3px 7px;font-size:9px;font-weight:bold;font-family:monospace;cursor:pointer;white-space:nowrap;"></button>
              <button type="button" class="ez-m12-lib-btn" style="background:#334155;color:#e2e8f0;border:1px solid #64748b;border-radius:4px;padding:3px 7px;font-size:9px;font-weight:bold;font-family:monospace;cursor:pointer;white-space:nowrap;"></button>
              <span class="ez-m12-tier-pill" style="margin-left:auto;font-size:8px;font-weight:bold;padding:1px 5px;border-radius:3px;"></span>
            </div>
            <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;padding-top:2px;border-top:1px solid #1e293b;">
              <label class="ez-m12-sb-lbl" style="display:inline-flex;align-items:center;gap:3px;font-size:8.5px;color:#6ee7b7;cursor:pointer;user-select:none;white-space:nowrap;">
                <input type="checkbox" class="ez-m12-sb-chk" checked style="margin:0;cursor:pointer;" />
                <span class="ez-m12-sb-txt"></span>
              </label>
              <select class="ez-m12-auth-sel" aria-label="YouTube Account Auth" style="background:#090a0f;color:#fde68a;border:1px solid #78350f;border-radius:4px;padding:1px 5px;font-size:8.5px;font-family:monospace;cursor:pointer;max-width:190px;">
                <option value="none">🔑 YT-Auth: Off</option>
                <option value="browser:chrome">🔑 Chrome (PRO)</option>
                <option value="browser:edge">🔑 Edge (PRO)</option>
                <option value="browser:firefox">🔑 Firefox (PRO)</option>
                <option value="browser:brave">🔑 Brave (PRO)</option>
                <option value="browser:opera">🔑 Opera (PRO)</option>
                <option value="cookies_file">🍪 cookies.txt (PRO)</option>
              </select>
              <button type="button" class="ez-m12-cookies-btn" style="display:none;background:#78350f;color:#fef3c7;border:1px solid #f59e0b;border-radius:4px;padding:1px 6px;font-size:8.5px;font-weight:bold;font-family:monospace;cursor:pointer;white-space:nowrap;"></button>
              <input type="file" class="ez-m12-cookies-file" accept=".txt" style="display:none;" />
              <button type="button" class="ez-m12-ytdlp-btn" style="margin-left:auto;background:#b45309;color:#fef3c7;border:1px solid #f59e0b;border-radius:4px;padding:1px 6px;font-size:8.5px;font-weight:bold;font-family:monospace;cursor:pointer;white-space:nowrap;"></button>
            </div>
            <div class="ez-m12-vu-row" style="display:none;align-items:center;gap:6px;">
              <div style="flex:1;height:6px;background:#020617;border:1px solid #334155;border-radius:3px;overflow:hidden;">
                <div class="ez-m12-vu-fill" style="width:0%;height:100%;background:linear-gradient(90deg,#10b981 0%,#f59e0b 75%,#ef4444 100%);transition:width 60ms linear;"></div>
              </div>
              <span class="ez-m12-rec-timer" style="font-size:8.5px;color:#fca5a5;font-weight:bold;min-width:56px;text-align:right;">0.0s</span>
            </div>
            <video class="ez-m12-cam-preview" muted playsinline style="display:none;width:100%;max-height:110px;border-radius:4px;background:#020617;border:1px solid #38bdf8;object-fit:cover;"></video>
            <div class="ez-m12-vid-wrap" style="display:none;flex-direction:column;gap:3px;background:#020617;border:1px solid #881337;border-radius:4px;padding:4px;">
              <div style="display:flex;align-items:center;justify-content:space-between;gap:6px;">
                <span class="ez-m12-vid-name" style="font-size:8.5px;color:#fda4af;font-weight:bold;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;flex:1;"></span>
                <button type="button" class="ez-m12-vid-toggle" style="background:#4c0519;color:#fecdd3;border:1px solid #f43f5e;border-radius:3px;padding:1px 6px;font-size:8px;font-weight:bold;font-family:monospace;cursor:pointer;white-space:nowrap;"></button>
              </div>
              <video class="ez-m12-vid-preview" controls playsinline muted loop preload="metadata" style="width:100%;max-height:144px;border-radius:4px;background:#000000;object-fit:contain;display:block;"></video>
            </div>
            <div class="ez-m12-lib-row" style="display:none;align-items:center;gap:5px;">
              <select class="ez-m12-lib-sel" style="flex:1;background:#090a0f;color:#e2e8f0;border:1px solid #475569;border-radius:4px;padding:2px 5px;font-size:9px;font-family:monospace;"></select>
              <button type="button" class="ez-m12-lib-apply" style="background:#059669;color:#fff;border:1px solid #34d399;border-radius:4px;padding:2px 7px;font-size:9px;font-weight:bold;font-family:monospace;cursor:pointer;white-space:nowrap;"></button>
            </div>
            <div class="ez-m12-status" style="font-size:8.5px;color:#94a3b8;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;"></div>
          </div>
          <div class="ez-suno-lyr-box" style="flex:1;min-height:44px;overflow-y:auto;overflow-x:hidden;background:#0c0d12;border:1px solid #1e293b;border-radius:5px;padding:6px 8px;font-size:9.5px;line-height:1.45;color:#94a3b8;white-space:pre-wrap;word-break:break-word;"></div>
        `;
        forwardRightClickToNode(wrap, node);
        node._ezSunoHudDom = wrap;
        const mvBarEl = wrap.querySelector(".ez-suno-mv-bar");
        if (mvBarEl) {
            for (const evName of ["pointerdown", "mousedown", "click"]) {
                mvBarEl.addEventListener(evName, (ev) => ev.stopPropagation());
            }
        }
        const m12BarEl = wrap.querySelector(".ez-media12-bar");
        if (m12BarEl) {
            for (const evName of ["pointerdown", "mousedown", "click"]) {
                m12BarEl.addEventListener(evName, (ev) => ev.stopPropagation());
            }
        }
        const m12GetW = (target, nm) => (Array.isArray(target && target.widgets) ? target.widgets.find(w => w && w.name === nm) : null);
        const m12SetW = (target, nm, val) => {
            const w = m12GetW(target, nm);
            if (!w) return false;
            if (Array.isArray(w.options && w.options.values)) {
                const targetLow = String(val).toLowerCase();
                const exact = w.options.values.find(c => String(c) === String(val));
                const fullPref = exact || w.options.values.find(c => String(c).toLowerCase().startsWith(targetLow));
                const pref = fullPref || w.options.values.find(c => String(c).toLowerCase().startsWith(targetLow.split(" ")[0]));
                if (!pref) {
                    w.options.values.push(String(val));
                    w.value = String(val);
                } else {
                    w.value = pref;
                }
            } else {
                w.value = val;
            }
            if (w.inputEl) w.inputEl.value = w.value;
            if (typeof w.callback === "function") {
                try { w.callback(w.value); } catch (e) {}
            }
            return true;
        };
        const m12FindOmniNode = () => {
            const myEd = detectEzNodeEdition(node);
            const gNodes = (app && app.graph && Array.isArray(app.graph._nodes)) ? app.graph._nodes : [];
            const isOmni = (t) => {
                const b = stripEzEditionSuffix(String(t || ""));
                return b === "EZCinematrixOmniReferenceLoader" || b === "EZ_13_Cinematrix_Omni_Reference_Loader";
            };
            return gNodes.find(n => n && isOmni(n.type) && detectEzNodeEdition(n) === myEd)
                || gNodes.find(n => n && isOmni(n.type))
                || null;
        };
        const m12VidWrap = wrap.querySelector(".ez-m12-vid-wrap");
        const m12VidName = wrap.querySelector(".ez-m12-vid-name");
        const m12VidToggle = wrap.querySelector(".ez-m12-vid-toggle");
        const m12VidPreview = wrap.querySelector(".ez-m12-vid-preview");
        const refreshM12VidToggleLabel = () => {
            if (!m12VidToggle) return;
            const collapsed = node._ezM12VidCollapsed === true;
            m12VidToggle.textContent = collapsed
                ? ezUi("media12.vid_show", "🎬 Show Video")
                : ezUi("media12.vid_hide", "🎬 Hide Video");
        };
        const setM12VideoPreview = (slot5RelPath) => {
            const cleanRel = String(slot5RelPath || "").replace(/\\/g, "/").replace(/^\/+/, "").trim();
            if (!cleanRel || !m12VidWrap || !m12VidPreview) return;
            const lastSlash = cleanRel.lastIndexOf("/");
            const sub = lastSlash >= 0 ? cleanRel.slice(0, lastSlash) : "";
            const fname = lastSlash >= 0 ? cleanRel.slice(lastSlash + 1) : cleanRel;
            if (!fname) return;
            node._ezM12Slot5RelPath = cleanRel;
            m12VidPreview.src = buildViewUrl(fname, sub, "input");
            try { m12VidPreview.load(); } catch (e) {}
            if (m12VidName) {
                m12VidName.textContent = `${ezUi("media12.vid_ready", "🎬 Slot 5")}: ${fname}`;
                m12VidName.title = cleanRel;
            }
            m12VidWrap.style.display = "flex";
            m12VidPreview.style.display = node._ezM12VidCollapsed === true ? "none" : "block";
            refreshM12VidToggleLabel();
        };
        if (m12VidToggle && m12VidPreview) {
            m12VidToggle.addEventListener("click", (ev) => {
                ev.preventDefault();
                ev.stopPropagation();
                node._ezM12VidCollapsed = !(node._ezM12VidCollapsed === true);
                m12VidPreview.style.display = node._ezM12VidCollapsed ? "none" : "block";
                if (node._ezM12VidCollapsed) {
                    try { m12VidPreview.pause(); } catch (e) {}
                }
                refreshM12VidToggleLabel();
            });
        }
        const m12ApplyResultToNodes = (resData) => {
            if (!resData) return;
            const audioPath = String(resData.audio_path || "").trim();
            const slot5Rel = String(resData.slot5_rel_path || "").trim();
            if (audioPath) {
                m12SetW(node, "custom_audio_path", audioPath);
                m12SetW(node, "source_mode", "Local Audio File");
            }
            if (slot5Rel) {
                setM12VideoPreview(slot5Rel);
                const omniN = m12FindOmniNode();
                if (omniN) {
                    m12SetW(omniN, "slot5_reference_video", slot5Rel);
                }
            }
            if (app && app.graph) app.graph.setDirtyCanvas(true, true);
        };
        const m12StatusEl = wrap.querySelector(".ez-m12-status");
        const m12YtBtn = wrap.querySelector(".ez-m12-yt-btn");
        const m12Slot5Chk = wrap.querySelector(".ez-m12-slot5-chk");
        const m12MicBtn = wrap.querySelector(".ez-m12-mic-btn");
        const m12CamBtn = wrap.querySelector(".ez-m12-cam-btn");
        const m12LibBtn = wrap.querySelector(".ez-m12-lib-btn");
        const m12VuRow = wrap.querySelector(".ez-m12-vu-row");
        const m12VuFill = wrap.querySelector(".ez-m12-vu-fill");
        const m12RecTimer = wrap.querySelector(".ez-m12-rec-timer");
        const m12CamPreview = wrap.querySelector(".ez-m12-cam-preview");
        const m12LibRow = wrap.querySelector(".ez-m12-lib-row");
        const m12LibSel = wrap.querySelector(".ez-m12-lib-sel");
        const m12LibApply = wrap.querySelector(".ez-m12-lib-apply");
        const setM12Status = (msg, color) => {
            if (!m12StatusEl) return;
            m12StatusEl.style.color = color || "#94a3b8";
            m12StatusEl.textContent = String(msg || "");
        };
        const stopActiveM12Recorder = () => {
            if (node._ezM12RafId) {
                cancelAnimationFrame(node._ezM12RafId);
                node._ezM12RafId = null;
            }
            if (node._ezM12TickId) {
                clearInterval(node._ezM12TickId);
                node._ezM12TickId = null;
            }
            if (node._ezM12AudioCtx) {
                try { node._ezM12AudioCtx.close(); } catch (e) {}
                node._ezM12AudioCtx = null;
            }
            if (node._ezM12Stream) {
                try { node._ezM12Stream.getTracks().forEach(t => t.stop()); } catch (e) {}
                node._ezM12Stream = null;
            }
            if (m12CamPreview) {
                m12CamPreview.srcObject = null;
                m12CamPreview.style.display = "none";
            }
            if (m12VuRow) m12VuRow.style.display = "none";
            if (m12VuFill) m12VuFill.style.width = "0%";
            node._ezM12RecordingKind = null;
            node._ezM12Recorder = null;
        };
        const startM12LiveCapture = async (captureKind) => {
            const isFree = detectEzNodeEdition(node) === "FREEMIUM";
            if (captureKind === "webcam" && isFree) {
                setM12Status(ezUi("media12.pro_webcam_lock", "⭐ PRO Feature: Live Webcam Mo-Cap ➔ EZ [13] Slot 5 is unlocked in EZ Cinematrix PRO v3.5."), "#fbbf24");
                return;
            }
            if (node._ezM12Recorder && node._ezM12Recorder.state === "recording") {
                try { node._ezM12Recorder.stop(); } catch (e) { stopActiveM12Recorder(); }
                return;
            }
            if (!navigator.mediaDevices || typeof navigator.mediaDevices.getUserMedia !== "function") {
                setM12Status(ezUi("media12.no_media_api", "⚠️ Browser microphone/camera capture requires localhost or HTTPS."), "#f87171");
                return;
            }
            const maxSec = isFree ? 15.0 : (captureKind === "webcam" ? 30.0 : 300.0);
            try {
                const constraints = captureKind === "webcam"
                    ? { video: { width: { ideal: 960 }, height: { ideal: 540 } }, audio: true }
                    : { audio: true, video: false };
                const stream = await navigator.mediaDevices.getUserMedia(constraints);
                node._ezM12Stream = stream;
                node._ezM12RecordingKind = captureKind;
                if (captureKind === "webcam" && m12CamPreview) {
                    m12CamPreview.srcObject = stream;
                    m12CamPreview.style.display = "block";
                    try { await m12CamPreview.play(); } catch (e) {}
                }
                if (m12VuRow) m12VuRow.style.display = "flex";
                try {
                    const AudioCtx = window.AudioContext || window.webkitAudioContext;
                    if (AudioCtx) {
                        const actx = new AudioCtx();
                        const srcNode = actx.createMediaStreamSource(stream);
                        const analyser = actx.createAnalyser();
                        analyser.fftSize = 256;
                        srcNode.connect(analyser);
                        node._ezM12AudioCtx = actx;
                        const buf = new Uint8Array(analyser.frequencyBinCount);
                        const tickVu = () => {
                            if (!node._ezM12AudioCtx) return;
                            analyser.getByteTimeDomainData(buf);
                            let sumSq = 0;
                            for (let i = 0; i < buf.length; i++) {
                                const v = (buf[i] - 128) / 128.0;
                                sumSq += v * v;
                            }
                            const rms = Math.sqrt(sumSq / buf.length);
                            const pct = Math.min(100, Math.round(rms * 320));
                            if (m12VuFill) m12VuFill.style.width = `${pct}%`;
                            node._ezM12RafId = requestAnimationFrame(tickVu);
                        };
                        node._ezM12RafId = requestAnimationFrame(tickVu);
                    }
                } catch (e) {}
                const chunks = [];
                const prefMime = captureKind === "webcam"
                    ? (MediaRecorder.isTypeSupported("video/webm;codecs=vp9,opus") ? "video/webm;codecs=vp9,opus" : "video/webm")
                    : (MediaRecorder.isTypeSupported("audio/webm;codecs=opus") ? "audio/webm;codecs=opus" : "audio/webm");
                const rec = new MediaRecorder(stream, prefMime ? { mimeType: prefMime } : undefined);
                node._ezM12Recorder = rec;
                const startTs = Date.now();
                if (captureKind === "mic" && m12MicBtn) m12MicBtn.textContent = ezUi("media12.stop_rec", "⏹ Stop");
                if (captureKind === "webcam" && m12CamBtn) m12CamBtn.textContent = ezUi("media12.stop_rec", "⏹ Stop");
                setM12Status(
                    isFree
                        ? ezUi("media12.rec_free_hint", "🔴 Recording Mic (Freemium 15s max — PRO removes limit)...")
                        : (captureKind === "webcam"
                            ? ezUi("media12.rec_cam_hint", "🔴 Recording Webcam Mo-Cap ➔ EZ [12] + EZ [13] Slot 5...")
                            : ezUi("media12.rec_mic_hint", "🔴 Recording Studio Mic (48 kHz WAV)..."))
                    , "#fca5a5"
                );
                rec.ondataavailable = (ev) => {
                    if (ev.data && ev.data.size > 0) chunks.push(ev.data);
                };
                rec.onstop = async () => {
                    const mimeUsed = rec.mimeType || prefMime || (captureKind === "webcam" ? "video/webm" : "audio/webm");
                    stopActiveM12Recorder();
                    if (m12MicBtn) m12MicBtn.textContent = ezUi("media12.mic_btn", "🎙️ Mic");
                    if (m12CamBtn) m12CamBtn.textContent = isFree ? `${ezUi("media12.cam_btn", "🎥 Webcam")} ⭐ PRO` : ezUi("media12.cam_btn", "🎥 Webcam");
                    const blob = new Blob(chunks, { type: mimeUsed });
                    if (blob.size < 128) {
                        setM12Status(ezUi("media12.rec_empty", "⚠️ Recording was too short."), "#fbbf24");
                        return;
                    }
                    setM12Status(ezUi("media12.uploading", "⏳ Normalizing capture to 48 kHz WAV / MP4..."), "#38bdf8");
                    try {
                        const fd = new FormData();
                        fd.append("file", blob, captureKind === "webcam" ? "webcam_mocap.webm" : "mic_capture.webm");
                        fd.append("capture_kind", captureKind);
                        fd.append("label", captureKind === "webcam" ? "ez12_webcam" : "ez12_mic");
                        fd.append("edition", isFree ? "freemium" : "pro");
                        const resp = await api.fetchApi("/ez_cinematrix/media/upload_capture", {
                            method: "POST",
                            body: fd,
                        });
                        const data = await resp.json();
                        if (data && data.ok) {
                            m12ApplyResultToNodes(data);
                            const clipLabel = String(data.slot5_rel_path || data.audio_rel_path || data.audio_path || "Saved");
                            setM12Status(`✅ ${clipLabel}`, "#34d399");
                        } else {
                            setM12Status(`⚠️ ${(data && data.error) || "Upload failed"}`, data && data.pro_required ? "#fbbf24" : "#f87171");
                        }
                    } catch (err) {
                        setM12Status(`⚠️ ${String(err && err.message ? err.message : err)}`, "#f87171");
                    }
                };
                node._ezM12TickId = setInterval(() => {
                    const elapsed = (Date.now() - startTs) / 1000.0;
                    if (m12RecTimer) {
                        m12RecTimer.textContent = isFree ? `${elapsed.toFixed(1)}/${Math.round(maxSec)}s` : `${elapsed.toFixed(1)}s`;
                    }
                    if (elapsed >= maxSec && rec.state === "recording") {
                        try { rec.stop(); } catch (e) {}
                    }
                }, 120);
                rec.start(250);
            } catch (err) {
                stopActiveM12Recorder();
                setM12Status(`⚠️ ${String(err && err.message ? err.message : err)}`, "#f87171");
            }
        };
        const m12SbChk = wrap.querySelector(".ez-m12-sb-chk");
        const m12AuthSel = wrap.querySelector(".ez-m12-auth-sel");
        const m12CookiesBtn = wrap.querySelector(".ez-m12-cookies-btn");
        const m12CookiesFile = wrap.querySelector(".ez-m12-cookies-file");
        const m12YtdlpBtn = wrap.querySelector(".ez-m12-ytdlp-btn");
        const refreshM12YtdlpBtnStyle = () => {
            if (!m12YtdlpBtn) return;
            const ready = node._ezM12YtdlpReady === true;
            m12YtdlpBtn.textContent = ready
                ? ezUi("media12.ytdlp_update_btn", "⬆️ yt-dlp")
                : ezUi("media12.ytdlp_install_btn", "⬇️ Install yt-dlp");
            m12YtdlpBtn.title = ezUi(
                "media12.ytdlp_tip",
                "1-Click install or update yt-dlp (+ FFmpeg if needed) into ComfyUI Python — no restart required"
            );
            m12YtdlpBtn.style.background = ready ? "#1e293b" : "#b45309";
            m12YtdlpBtn.style.color = ready ? "#6ee7b7" : "#fef3c7";
            m12YtdlpBtn.style.border = ready ? "1px solid #10b981" : "1px solid #f59e0b";
        };
        const syncM12YtAuthFromServer = async () => {
            const isFree = detectEzNodeEdition(node) === "FREEMIUM";
            try {
                const r = await api.fetchApi(`/ez_cinematrix/media/yt_auth_config?edition=${isFree ? "freemium" : "pro"}`);
                const d = await r.json();
                if (d && d.ok) {
                    node._ezM12HasCookiesFile = Boolean(d.has_cookies_file);
                    if (typeof d.ytdlp_available === "boolean") {
                        node._ezM12YtdlpReady = d.ytdlp_available;
                        refreshM12YtdlpBtnStyle();
                    }
                    if (m12SbChk) m12SbChk.checked = d.remove_sponsorblock !== false;
                    if (m12AuthSel) {
                        if (isFree) {
                            m12AuthSel.value = "none";
                        } else if (d.auth_mode === "browser" && d.browser_name) {
                            m12AuthSel.value = `browser:${d.browser_name}`;
                        } else if (d.auth_mode === "cookies_file") {
                            m12AuthSel.value = "cookies_file";
                        } else {
                            m12AuthSel.value = "none";
                        }
                    }
                    if (m12CookiesBtn) {
                        m12CookiesBtn.style.display = (!isFree && m12AuthSel && m12AuthSel.value === "cookies_file") ? "inline-block" : "none";
                    }
                }
            } catch (e) {}
        };
        syncM12YtAuthFromServer();
        if (m12YtdlpBtn) {
            m12YtdlpBtn.addEventListener("click", async (ev) => {
                ev.preventDefault();
                ev.stopPropagation();
                if (m12YtdlpBtn.disabled) return;
                m12YtdlpBtn.disabled = true;
                m12YtdlpBtn.style.opacity = "0.65";
                setM12Status(ezUi("media12.ytdlp_installing", "⏳ Installing / updating yt-dlp via pip..."), "#38bdf8");
                try {
                    const resp = await api.fetchApi("/ez_cinematrix/media/install_ytdlp", {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({}),
                    });
                    const data = await resp.json();
                    if (data && data.ok) {
                        node._ezM12YtdlpReady = true;
                        refreshM12YtdlpBtnStyle();
                        const verTag = data.version ? ` (${data.version})` : "";
                        setM12Status(`${ezUi("media12.ytdlp_installed", "✅ yt-dlp ready — no restart needed!")}${verTag}`, "#34d399");
                    } else {
                        setM12Status(`⚠️ ${(data && data.error) || "yt-dlp install failed"}`, "#f87171");
                    }
                } catch (err) {
                    setM12Status(`⚠️ ${String(err && err.message ? err.message : err)}`, "#f87171");
                } finally {
                    m12YtdlpBtn.disabled = false;
                    m12YtdlpBtn.style.opacity = "1";
                }
            });
        }
        const persistM12YtAuth = async () => {
            const isFree = detectEzNodeEdition(node) === "FREEMIUM";
            const selV = m12AuthSel ? String(m12AuthSel.value || "none") : "none";
            const remSb = m12SbChk ? Boolean(m12SbChk.checked) : true;
            if (isFree && selV !== "none") {
                if (m12AuthSel) m12AuthSel.value = "none";
                if (m12CookiesBtn) m12CookiesBtn.style.display = "none";
                setM12Status(ezUi("media12.pro_yt_auth_lock", "⭐ PRO Feature: YouTube Account / Premium sign-in requires PRO (SponsorBlock ad/sponsor removal is free!)."), "#fbbf24");
                return;
            }
            if (m12CookiesBtn) m12CookiesBtn.style.display = (!isFree && selV === "cookies_file") ? "inline-block" : "none";
            let authMode = "none";
            let brName = "chrome";
            if (selV.startsWith("browser:")) {
                authMode = "browser";
                brName = selV.split(":")[1] || "chrome";
            } else if (selV === "cookies_file") {
                authMode = "cookies_file";
            }
            if (authMode === "cookies_file" && !node._ezM12HasCookiesFile) {
                setM12Status("🍪 Click 📄 cookies.txt to upload your local Netscape cookies.txt file.", "#fbbf24");
                return;
            }
            try {
                const resp = await api.fetchApi("/ez_cinematrix/media/yt_auth_config", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        auth_mode: authMode,
                        browser_name: brName,
                        remove_sponsorblock: remSb,
                        edition: isFree ? "freemium" : "pro",
                    }),
                });
                const d = await resp.json();
                if (d && d.ok) {
                    node._ezM12HasCookiesFile = Boolean(d.has_cookies_file);
                    setM12Status(`✅ ${ezUi("media12.auth_saved", "YouTube settings saved")} (SponsorBlock: ${remSb ? "ON" : "OFF"}${authMode !== "none" ? `, Auth: ${selV}` : ""})`, "#34d399");
                } else if (d && d.error) {
                    setM12Status(`⚠️ ${d.error}`, d.pro_required ? "#fbbf24" : "#f87171");
                }
            } catch (e) {}
        };
        if (m12SbChk) {
            m12SbChk.addEventListener("change", () => persistM12YtAuth());
        }
        if (m12AuthSel) {
            m12AuthSel.addEventListener("change", () => persistM12YtAuth());
        }
        if (m12CookiesBtn && m12CookiesFile) {
            m12CookiesBtn.addEventListener("click", (ev) => {
                ev.preventDefault();
                ev.stopPropagation();
                if (detectEzNodeEdition(node) === "FREEMIUM") {
                    setM12Status(ezUi("media12.pro_yt_auth_lock", "⭐ PRO Feature: YouTube Account / Premium sign-in requires PRO (SponsorBlock ad/sponsor removal is free!)."), "#fbbf24");
                    return;
                }
                m12CookiesFile.click();
            });
            m12CookiesFile.addEventListener("change", async () => {
                const f = m12CookiesFile.files && m12CookiesFile.files[0];
                if (!f) return;
                const isFree = detectEzNodeEdition(node) === "FREEMIUM";
                setM12Status(ezUi("media12.uploading_cookies", "⏳ Saving local cookies.txt privately..."), "#38bdf8");
                try {
                    const fd = new FormData();
                    fd.append("file", f, f.name || "cookies.txt");
                    fd.append("edition", isFree ? "freemium" : "pro");
                    const resp = await api.fetchApi("/ez_cinematrix/media/upload_cookies", {
                        method: "POST",
                        body: fd,
                    });
                    const d = await resp.json();
                    if (d && d.ok) {
                        node._ezM12HasCookiesFile = true;
                        if (m12AuthSel) m12AuthSel.value = "cookies_file";
                        setM12Status(ezUi("media12.cookies_saved", "✅ Private local cookies.txt saved (shared with Model Foundry Track 7)."), "#34d399");
                    } else {
                        setM12Status(`⚠️ ${(d && d.error) || "cookies.txt upload failed"}`, d && d.pro_required ? "#fbbf24" : "#f87171");
                    }
                } catch (err) {
                    setM12Status(`⚠️ ${String(err && err.message ? err.message : err)}`, "#f87171");
                } finally {
                    m12CookiesFile.value = "";
                }
            });
        }
        if (m12YtBtn) {
            m12YtBtn.addEventListener("click", async (ev) => {
                ev.preventDefault();
                ev.stopPropagation();
                const isFree = detectEzNodeEdition(node) === "FREEMIUM";
                const rawUrl = String((m12GetW(node, "suno_song_url_or_id") || {}).value || "").trim();
                if (!rawUrl) {
                    setM12Status(ezUi("media12.paste_url_first", "⚠️ Paste a YouTube / public media URL into suno_song_url_or_id first."), "#fbbf24");
                    return;
                }
                const wantSlot5 = Boolean(m12Slot5Chk && m12Slot5Chk.checked);
                if (wantSlot5 && isFree) {
                    setM12Status(ezUi("media12.pro_slot5_lock", "⭐ PRO Feature: YouTube video ➔ EZ [13] Slot 5 motion ref requires PRO (fetching 15s audio only)."), "#fbbf24");
                }
                const startSec = Math.max(0.0, Number((m12GetW(node, "start_offset_sec") || {}).value || 0));
                const durSec = Math.max(1.0, Number((m12GetW(node, "custom_duration_sec") || {}).value || 15));
                const remSb = m12SbChk ? Boolean(m12SbChk.checked) : true;
                const selAuth = (!isFree && m12AuthSel) ? String(m12AuthSel.value || "none") : "none";
                const reqAuthMode = selAuth.startsWith("browser:") ? "browser" : (selAuth === "cookies_file" ? "cookies_file" : "none");
                const reqBrowser = selAuth.startsWith("browser:") ? (selAuth.split(":")[1] || "chrome") : "chrome";
                setM12Status(ezUi("media12.fetching_url", "⏳ Fetching YouTube / URL clip (yt-dlp + ffmpeg)..."), "#38bdf8");
                try {
                    const resp = await api.fetchApi("/ez_cinematrix/media/fetch_url", {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({
                            media_url: rawUrl,
                            start_sec: startSec,
                            duration_sec: durSec,
                            include_video_slot5: !isFree && wantSlot5,
                            remove_sponsorblock: remSb,
                            auth_mode: isFree ? "none" : reqAuthMode,
                            browser_name: reqBrowser,
                            edition: isFree ? "freemium" : "pro",
                        }),
                    });
                    const data = await resp.json();
                    if (data && data.ok) {
                        m12ApplyResultToNodes(data);
                        const suffix = data.slot5_rel_path ? ` + Slot5: ${data.slot5_rel_path}` : "";
                        const sbTag = data.sponsorblock_active ? " [No-Sponsor]" : "";
                        const fbNote = data.sponsorblock_fallback_notice ? ` (${data.sponsorblock_fallback_notice})` : "";
                        const capNote = data.freemium_capped ? " [15s Freemium cap]" : "";
                        setM12Status(`✅ ${data.title || "Media"} (${Number(data.duration_sec || 0).toFixed(1)}s)${sbTag}${capNote}${suffix}${fbNote}`, "#34d399");
                    } else {
                        if (data && data.missing_ytdlp) {
                            node._ezM12YtdlpReady = false;
                            refreshM12YtdlpBtnStyle();
                        }
                        setM12Status(`⚠️ ${(data && data.error) || "URL fetch failed"}`, data && (data.pro_required || data.missing_ytdlp) ? "#fbbf24" : "#f87171");
                    }
                } catch (err) {
                    setM12Status(`⚠️ ${String(err && err.message ? err.message : err)}`, "#f87171");
                }
            });
        }
        if (m12MicBtn) {
            m12MicBtn.addEventListener("click", (ev) => {
                ev.preventDefault();
                ev.stopPropagation();
                startM12LiveCapture("mic");
            });
        }
        if (m12CamBtn) {
            m12CamBtn.addEventListener("click", (ev) => {
                ev.preventDefault();
                ev.stopPropagation();
                startM12LiveCapture("webcam");
            });
        }
        if (m12LibBtn) {
            m12LibBtn.addEventListener("click", async (ev) => {
                ev.preventDefault();
                ev.stopPropagation();
                const isFree = detectEzNodeEdition(node) === "FREEMIUM";
                if (m12LibRow && m12LibRow.style.display === "flex") {
                    m12LibRow.style.display = "none";
                    return;
                }
                setM12Status(ezUi("media12.loading_lib", "⏳ Loading local capture library..."), "#38bdf8");
                try {
                    const resp = await api.fetchApi(`/ez_cinematrix/media/list_shared?edition=${isFree ? "freemium" : "pro"}`);
                    const data = await resp.json();
                    if (m12LibSel) {
                        while (m12LibSel.firstChild) m12LibSel.removeChild(m12LibSel.firstChild);
                        const audioItems = Array.isArray(data && data.audio) ? data.audio : [];
                        const motionItems = Array.isArray(data && data.motion_5s) ? data.motion_5s : [];
                        for (const it of audioItems) {
                            const opt = document.createElement("option");
                            opt.value = JSON.stringify({ kind: "audio", abs_path: it.abs_path, rel_path: it.rel_path });
                            opt.textContent = `🎵 ${it.name}`;
                            m12LibSel.appendChild(opt);
                        }
                        if (!isFree) {
                            for (const it of motionItems) {
                                const opt = document.createElement("option");
                                opt.value = JSON.stringify({ kind: "motion", abs_path: it.abs_path, rel_path: it.rel_path });
                                opt.textContent = `🎬 [Slot 5] ${it.name}`;
                                m12LibSel.appendChild(opt);
                            }
                        }
                        if (m12LibSel.options.length === 0) {
                            const opt = document.createElement("option");
                            opt.value = "";
                            opt.textContent = ezUi("media12.lib_empty", "(No captures yet — record Mic/Webcam or export from Model Foundry Track 7)");
                            m12LibSel.appendChild(opt);
                        }
                    }
                    if (m12LibRow) m12LibRow.style.display = "flex";
                    setM12Status(
                        isFree
                            ? ezUi("media12.lib_free_note", "📂 Local Freemium clips (⭐ Full Model Foundry Track 7 Shared Library + Slot 5 Motion is PRO).")
                            : ezUi("media12.lib_pro_ready", "📂 Shared Model Foundry Track 7 + EZ [12] Library loaded."),
                        isFree ? "#fbbf24" : "#34d399"
                    );
                } catch (err) {
                    setM12Status(`⚠️ ${String(err && err.message ? err.message : err)}`, "#f87171");
                }
            });
        }
        if (m12LibApply) {
            m12LibApply.addEventListener("click", (ev) => {
                ev.preventDefault();
                ev.stopPropagation();
                if (!m12LibSel || !m12LibSel.value) return;
                try {
                    const parsed = JSON.parse(m12LibSel.value);
                    if (parsed.kind === "audio" && parsed.abs_path) {
                        m12ApplyResultToNodes({ audio_path: parsed.abs_path });
                        setM12Status(`✅ Loaded Audio: ${parsed.rel_path || parsed.abs_path}`, "#34d399");
                    } else if (parsed.kind === "motion" && parsed.rel_path) {
                        m12ApplyResultToNodes({ slot5_rel_path: parsed.rel_path });
                        setM12Status(`✅ Loaded EZ [13] Slot 5: ${parsed.rel_path}`, "#34d399");
                    }
                } catch (e) {}
            });
        }
        const mvBtnEl = wrap.querySelector(".ez-suno-mv-btn");
        const mvCopyEl = wrap.querySelector(".ez-suno-mv-copy");
        const mvStyleEl = wrap.querySelector(".ez-suno-mv-style");
        if (mvCopyEl) {
            mvCopyEl.addEventListener("click", async (ev) => {
                ev.preventDefault();
                ev.stopPropagation();
                const wLyrCur = Array.isArray(node.widgets) ? node.widgets.find(w => w && w.name === "lyrics_or_prompt") : null;
                const txtToCopy = String(node._ezLastCompiledMvPrompt || (node._ezLastSunoMeta && node._ezLastSunoMeta.music_video_prompt) || (wLyrCur && wLyrCur.value) || "").trim();
                if (!txtToCopy) return;
                try {
                    await navigator.clipboard.writeText(txtToCopy);
                    mvCopyEl.textContent = "✅";
                    setTimeout(() => { mvCopyEl.textContent = "📋"; }, 1800);
                } catch (e) {}
            });
        }
        if (mvBtnEl) {
            mvBtnEl.addEventListener("click", async (ev) => {
                ev.preventDefault();
                ev.stopPropagation();
                if (node._ezMvCompiling) return;
                node._ezMvCompiling = true;
                const origBtnTxt = ezTr("suno.build_mv_btn", "🎬 Build MV Prompt ➔ [02]");
                mvBtnEl.textContent = ezUi("suno.mv_building", "⏳ Building MV Prompt...");
                const getW = (target, nm) => (Array.isArray(target && target.widgets) ? target.widgets.find(w => w && w.name === nm) : null);
                const setWidgetVal = (target, nm, val) => {
                    const w = getW(target, nm);
                    if (!w) return false;
                    if (Array.isArray(w.options && w.options.values)) {
                        const exact = w.options.values.find(c => String(c) === String(val));
                        const pref = exact || w.options.values.find(c => String(c).toLowerCase().startsWith(String(val).split(" ")[0].toLowerCase()));
                        if (!pref) return false;
                        w.value = pref;
                    } else {
                        w.value = val;
                    }
                    if (w.inputEl) w.inputEl.value = w.value;
                    if (typeof w.callback === "function") {
                        try { w.callback(w.value); } catch (e) {}
                    }
                    return true;
                };
                try {
                    const myEd = detectEzNodeEdition(node);
                    const gNodes = (app && app.graph && Array.isArray(app.graph._nodes)) ? app.graph._nodes : [];
                    const isActiveGraphNode = (gn) => Boolean(gn && gn.mode !== 2 && gn.mode !== 4);
                    const isNonEmptyMediaVal = (v) => {
                        const s = String(v || "").trim();
                        return Boolean(s && !s.toLowerCase().startsWith("none") && !s.startsWith("("));
                    };
                    const resolveInputOriginNode = (targetN, inpName) => {
                        if (!targetN || !Array.isArray(targetN.inputs) || !app || !app.graph) return null;
                        const inp = targetN.inputs.find(i => i && i.name === inpName);
                        if (!inp || inp.link == null) return null;
                        const linksObj = app.graph.links;
                        const lInfo = linksObj instanceof Map ? linksObj.get(inp.link) : (linksObj ? linksObj[inp.link] : null);
                        if (!lInfo || lInfo.origin_id == null) return null;
                        return typeof app.graph.getNodeById === "function"
                            ? app.graph.getNodeById(lInfo.origin_id)
                            : gNodes.find(x => x && x.id === lInfo.origin_id);
                    };
                    const isCanvasIngestType = (t) => {
                        const b = stripEzEditionSuffix(String(t || ""));
                        return b === "EZCinematrixCanvasIngest" || b === "EZCinematrixStudioIngestAndCanvas";
                    };
                    const isOmniLoaderType = (t) => {
                        const b = stripEzEditionSuffix(String(t || ""));
                        return b === "EZCinematrixOmniReferenceLoader" || b === "EZ_13_Cinematrix_Omni_Reference_Loader";
                    };
                    const qwenNode = gNodes.find(n => n && stripEzEditionSuffix(n.type) === "EZCinematrixQwenVLTimelineCompiler" && detectEzNodeEdition(n) === myEd)
                        || gNodes.find(n => n && stripEzEditionSuffix(n.type) === "EZCinematrixQwenVLTimelineCompiler");
                    const ingestNode = gNodes.find(n => n && isCanvasIngestType(n.type) && detectEzNodeEdition(n) === myEd)
                        || gNodes.find(n => n && isCanvasIngestType(n.type));
                    const omniNode = gNodes.find(n => n && isOmniLoaderType(n.type) && detectEzNodeEdition(n) === myEd)
                        || gNodes.find(n => n && isOmniLoaderType(n.type));
                    const swNode = gNodes.find(n => n && stripEzEditionSuffix(n.type) === "EZCinematrixPipelineSwitchboard" && detectEzNodeEdition(n) === myEd)
                        || gNodes.find(n => n && stripEzEditionSuffix(n.type) === "EZCinematrixPipelineSwitchboard");
                    const swDisablesOmni = Boolean(isActiveGraphNode(swNode) && (getW(swNode, "enable_omni_reference_13") || {}).value === false);
                    let omniHasActiveMedia = false;
                    if (isActiveGraphNode(omniNode) && !swDisablesOmni) {
                        for (const sName of ["slot1_master_image", "slot2_person_image", "slot3_clothing_image", "slot4_background_image", "slot5_reference_video", "slot1_image"]) {
                            if (isNonEmptyMediaVal((getW(omniNode, sName) || {}).value)) {
                                omniHasActiveMedia = true;
                                break;
                            }
                        }
                        if (!omniHasActiveMedia && Array.isArray(omniNode.inputs)) {
                            for (const optIn of ["opt_slot1_image", "opt_slot2_person", "opt_slot3_clothing", "opt_slot4_background", "opt_slot5_video"]) {
                                const origOpt = resolveInputOriginNode(omniNode, optIn);
                                if (isActiveGraphNode(origOpt)) {
                                    omniHasActiveMedia = true;
                                    break;
                                }
                            }
                        }
                    }
                    let hasRefSubj = false;
                    let explicit01T2I = false;
                    if (isActiveGraphNode(ingestNode)) {
                        const gMode = String((getW(ingestNode, "generation_mode") || {}).value || "").trim();
                        if (gMode.toUpperCase().startsWith("T2I")) {
                            explicit01T2I = true;
                            hasRefSubj = false;
                        } else {
                            const srcImgVal = (getW(ingestNode, "source_image") || getW(ingestNode, "image") || {}).value;
                            if (isNonEmptyMediaVal(srcImgVal)) {
                                hasRefSubj = true;
                            }
                            if (!hasRefSubj) {
                                for (const inPin of ["optional_image", "ref_image_2_person", "ref_image_3_clothing", "ref_image_4_background"]) {
                                    const origN = resolveInputOriginNode(ingestNode, inPin);
                                    if (!isActiveGraphNode(origN)) continue;
                                    if (isOmniLoaderType(origN.type)) {
                                        if (omniHasActiveMedia) { hasRefSubj = true; break; }
                                    } else {
                                        hasRefSubj = true;
                                        break;
                                    }
                                }
                            }
                            if (!hasRefSubj && omniHasActiveMedia) {
                                hasRefSubj = true;
                            }
                        }
                    } else if (omniHasActiveMedia) {
                        hasRefSubj = true;
                    }
                    if (!hasRefSubj && !explicit01T2I && isActiveGraphNode(qwenNode)) {
                        const refOrig = resolveInputOriginNode(qwenNode, "reference_image");
                        if (isActiveGraphNode(refOrig) && !isCanvasIngestType(refOrig.type) && !isOmniLoaderType(refOrig.type)) {
                            hasRefSubj = true;
                        }
                    }
                    let targetDur = Number((getW(node, "custom_duration_sec") || {}).value || 20);
                    if (qwenNode) {
                        const mdStr = String((getW(qwenNode, "master_duration") || {}).value || "");
                        const mDur = mdStr.match(/(\d+)/);
                        if (mDur) targetDur = Number(mDur[1]);
                    }
                    const chosenMvStyle = mvStyleEl ? String(mvStyleEl.value || "auto") : "auto";
                    const payload = {
                        suno_song_url_or_id: String((getW(node, "suno_song_url_or_id") || {}).value || "").trim(),
                        lyrics_or_prompt: String((getW(node, "lyrics_or_prompt") || {}).value || "").trim(),
                        song_style_tags: String((getW(node, "song_style_tags") || {}).value || "").trim(),
                        performance_mode: String((getW(node, "performance_mode") || {}).value || ""),
                        custom_duration_sec: targetDur,
                        start_offset_sec: Number((getW(node, "start_offset_sec") || {}).value || 0),
                        mv_visual_style: chosenMvStyle,
                        lm_studio_endpoint: qwenNode ? String((getW(qwenNode, "lm_studio_endpoint") || {}).value || "") : "",
                        vlm_model_name: qwenNode ? String((getW(qwenNode, "vlm_model_name") || {}).value || "") : "",
                        has_reference_subject: hasRefSubj,
                        use_llm: true,
                    };
                    const resp = await api.fetchApi("/ez_cinematrix/suno/compile_mv_prompt", {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify(payload),
                    });
                    const d = await resp.json();
                    if (d && d.status === "ok" && d.mv_prompt) {
                        node._ezLastCompiledMvPrompt = d.mv_prompt;
                        const wLyrCur = getW(node, "lyrics_or_prompt");
                        const wTagCur = getW(node, "song_style_tags");
                        if (wLyrCur && !String(wLyrCur.value || "").trim() && d.lyrics) {
                            wLyrCur.value = d.lyrics;
                            if (wLyrCur.inputEl) wLyrCur.inputEl.value = d.lyrics;
                        }
                        if (wTagCur && d.tags && (!String(wTagCur.value || "").trim() || String(wTagCur.value).startsWith("dark cyberpunk"))) {
                            wTagCur.value = d.tags;
                            if (wTagCur.inputEl) wTagCur.inputEl.value = d.tags;
                        }
                        if (node.mode === 4 || node.mode === 2) node.mode = 0;
                        const wSrcM = getW(node, "source_mode");
                        if (wSrcM && String(wSrcM.value || "").toLowerCase().startsWith("bypass")) {
                            if (payload.suno_song_url_or_id) setWidgetVal(node, "source_mode", "Suno Song URL");
                            else setWidgetVal(node, "source_mode", "Local Audio File");
                        }
                        if (swNode) setWidgetVal(swNode, "enable_suno_music_12", true);
                        if (qwenNode) {
                            if (qwenNode.mode === 4 || qwenNode.mode === 2) qwenNode.mode = 0;
                            setWidgetVal(qwenNode, "user_input", d.mv_prompt);
                            if (d.recommended_continuity_mode) {
                                const curContVal = String((getW(qwenNode, "scene_continuity_mode") || {}).value || "").toLowerCase();
                                if (chosenMvStyle !== "auto" || !curContVal || curContVal.startsWith("auto_from_prompt") || (hasRefSubj && curContVal.startsWith("hollywood_multi_scene"))) {
                                    setWidgetVal(qwenNode, "scene_continuity_mode", d.recommended_continuity_mode);
                                }
                            }
                            if (d.recommended_audio_mode) setWidgetVal(qwenNode, "audio_soundtrack_mode", d.recommended_audio_mode);
                            mvBtnEl.textContent = d.used_llm ? ezUi("suno.mv_ok_llm", "✅ AI MV-Prompt ➔ [02]!") : ezUi("suno.mv_ok", "✅ MV-Prompt ➔ [02]!");
                        } else {
                            try { await navigator.clipboard.writeText(d.mv_prompt); } catch (e) {}
                            mvBtnEl.textContent = ezUi("suno.mv_copied_no02", "✅ Copied (No [02])!");
                        }
                        mountEzSunoStudioHudWidget(node, Object.assign({}, node._ezLastSunoMeta || {}, {
                            active: true,
                            suno_bypassed: false,
                            source_name: d.title || (node._ezLastSunoMeta && node._ezLastSunoMeta.source_name) || payload.suno_song_url_or_id || "Suno MV Storyboard",
                            lyrics: d.lyrics || payload.lyrics_or_prompt,
                            tags: d.tags || payload.song_style_tags,
                            music_video_prompt: d.mv_prompt,
                        }));
                        if (app && app.graph) app.graph.setDirtyCanvas(true, true);
                    } else {
                        mvBtnEl.textContent = ezUi("suno.mv_missing", "⚠️ Missing Lyrics/URL");
                    }
                } catch (err) {
                    mvBtnEl.textContent = ezUi("suno.mv_err", "⚠️ MV-Prompt Error");
                } finally {
                    node._ezMvCompiling = false;
                    setTimeout(() => { mvBtnEl.textContent = ezTr("suno.build_mv_btn", origBtnTxt); }, 2600);
                }
            });
        }
        const splitterEl = wrap.querySelector(".ez-suno-splitter");
        if (splitterEl) {
            splitterEl.addEventListener("pointerdown", (ev) => {
                if (ev.button !== 0) return;
                ev.preventDefault();
                ev.stopPropagation();
                const startY = ev.clientY;
                const startHudH = computeSunoHudHeight();
                const nodeH = Array.isArray(node.size) ? Number(node.size[1] || 700) : 700;
                const flexArea = Math.max(320, nodeH - 340);
                const scale = (app && app.canvas && app.canvas.ds && Number(app.canvas.ds.scale) > 0) ? Number(app.canvas.ds.scale) : 1.0;
                const onMove = (mEv) => {
                    const dy = (mEv.clientY - startY) / scale;
                    const nextH = Math.max(225, Math.min(flexArea - 80, startHudH - dy));
                    node._ezSunoSplitRatio = Math.max(0.22, Math.min(0.78, nextH / flexArea));
                    try { localStorage.setItem("ez_suno_split_ratio", String(node._ezSunoSplitRatio)); } catch (e) {}
                    node.setSize([node.size[0], node.size[1]]);
                    if (app && app.graph) app.graph.setDirtyCanvas(true, true);
                };
                const onUp = () => {
                    window.removeEventListener("pointermove", onMove, true);
                    window.removeEventListener("pointerup", onUp, true);
                };
                window.addEventListener("pointermove", onMove, true);
                window.addEventListener("pointerup", onUp, true);
            });
        }
        if (typeof node.addDOMWidget === "function") {
            const domW = node.addDOMWidget("ez_suno_audio_hud", "div", wrap, {
                serialize: false,
                hideOnZoom: false,
                getMinHeight: () => computeSunoHudHeight(),
                getMaxHeight: () => computeSunoHudHeight(),
            });
            if (domW) {
                domW.computeSize = (w) => [w, computeSunoHudHeight()];
                node._ezSunoHudWidget = domW;
            }
        }
    }
    if (Array.isArray(node.widgets)) {
        const lyrIdx = node.widgets.findIndex(w => w && w.name === "lyrics_or_prompt");
        const hudIdx = node.widgets.findIndex(w => w && w.name === "ez_suno_audio_hud");
        if (lyrIdx !== -1 && hudIdx !== -1 && lyrIdx < hudIdx - 1) {
            const [lyrW] = node.widgets.splice(lyrIdx, 1);
            const newHudIdx = node.widgets.findIndex(w => w && w.name === "ez_suno_audio_hud");
            node.widgets.splice(newHudIdx, 0, lyrW);
        }
    }
    const wrap = node._ezSunoHudDom;
    node._ezRefreshSunoLocale = () => mountEzSunoStudioHudWidget(node, null);
    const splitEl = wrap.querySelector(".ez-suno-splitter");
    const splitLblEl = wrap.querySelector(".ez-suno-splitter-lbl");
    if (splitEl) splitEl.title = ezUi("suno.splitter_tip", "Drag up or down to resize Lyrics vs Suno Studio");
    if (splitLblEl) splitLblEl.textContent = `↕ ${ezUi("suno.splitter_tip", "DRAG TO RESIZE LYRICS / SUNO HUD").toUpperCase()}`;
    const mvStyleSel = wrap.querySelector(".ez-suno-mv-style");
    if (mvStyleSel && mvStyleSel.options && mvStyleSel.options.length >= 3) {
        mvStyleSel.options[0].textContent = ezUi("suno.mv_style_auto", "✨ Auto (Ref ➔ Locked Stage / T2V ➔ Story)");
        mvStyleSel.options[1].textContent = ezTr("suno.story_mv", ezUi("suno.mv_style_story", "🎬 Story-MV (Scene Cuts)"));
        mvStyleSel.options[2].textContent = ezTr("suno.scene_mv", ezUi("suno.mv_style_stage", "🎤 Stage-MV (Locked Camera)"));
    }
    const mvBtnRef = wrap.querySelector(".ez-suno-mv-btn");
    if (mvBtnRef && !node._ezMvCompiling) {
        mvBtnRef.textContent = ezTr("suno.build_mv_btn", "🎬 Build MV Prompt ➔ [02]");
    }
    const m12YtRef = wrap.querySelector(".ez-m12-yt-btn");
    const m12Slot5TxtRef = wrap.querySelector(".ez-m12-slot5-txt");
    const m12Slot5ChkRef = wrap.querySelector(".ez-m12-slot5-chk");
    const m12MicRef = wrap.querySelector(".ez-m12-mic-btn");
    const m12CamRef = wrap.querySelector(".ez-m12-cam-btn");
    const m12LibRef = wrap.querySelector(".ez-m12-lib-btn");
    const m12LibApplyRef = wrap.querySelector(".ez-m12-lib-apply");
    const m12TierRef = wrap.querySelector(".ez-m12-tier-pill");
    if (m12YtRef) {
        m12YtRef.textContent = isFreemiumEd
            ? `${ezUi("media12.yt_btn", "📥 YouTube/URL")} (15s)`
            : ezUi("media12.yt_btn", "📥 YouTube/URL");
        m12YtRef.title = isFreemiumEd
            ? ezUi("media12.yt_free_tip", "Fetch audio clip (15s max in Freemium — upgrade to PRO for unlimited length + Slot 5 video)")
            : ezUi("media12.yt_pro_tip", "Fetch audio + optional Slot 5 video clip from YouTube or public media URL");
    }
    if (m12Slot5TxtRef) {
        m12Slot5TxtRef.textContent = isFreemiumEd
            ? `${ezUi("media12.slot5_chk", "+Slot 5 Video")} ⭐ PRO`
            : ezUi("media12.slot5_chk", "+Slot 5 Video");
    }
    if (m12Slot5ChkRef) {
        m12Slot5ChkRef.disabled = isFreemiumEd;
        if (isFreemiumEd) m12Slot5ChkRef.checked = false;
    }
    if (m12MicRef && node._ezM12RecordingKind !== "mic") {
        m12MicRef.textContent = isFreemiumEd
            ? `${ezUi("media12.mic_btn", "🎙️ Mic")} (15s)`
            : ezUi("media12.mic_btn", "🎙️ Mic");
    }
    if (m12CamRef && node._ezM12RecordingKind !== "webcam") {
        m12CamRef.textContent = isFreemiumEd
            ? `${ezUi("media12.cam_btn", "🎥 Webcam")} ⭐ PRO`
            : ezUi("media12.cam_btn", "🎥 Webcam");
        m12CamRef.style.opacity = isFreemiumEd ? "0.68" : "1";
    }
    if (m12LibRef) {
        m12LibRef.textContent = isFreemiumEd
            ? `${ezUi("media12.lib_btn", "📂 Library")} ⭐ PRO`
            : ezUi("media12.lib_btn", "📂 Library");
    }
    if (m12LibApplyRef) {
        m12LibApplyRef.textContent = ezUi("media12.lib_apply", "Load");
    }
    if (m12TierRef) {
        m12TierRef.textContent = isFreemiumEd ? "FREEMIUM 15s" : "PRO STUDIO";
        m12TierRef.style.background = isFreemiumEd ? "#451a03" : "#064e3b";
        m12TierRef.style.color = isFreemiumEd ? "#fde68a" : "#6ee7b7";
        m12TierRef.style.border = isFreemiumEd ? "1px solid #f59e0b" : "1px solid #10b981";
    }
    const m12SbTxtRef = wrap.querySelector(".ez-m12-sb-txt");
    const m12AuthSelRef = wrap.querySelector(".ez-m12-auth-sel");
    const m12CookiesBtnRef = wrap.querySelector(".ez-m12-cookies-btn");
    if (m12SbTxtRef) {
        m12SbTxtRef.textContent = ezUi("media12.sb_chk", "🛡️ No-Sponsor");
        m12SbTxtRef.title = ezUi("media12.sb_tip", "Automatically skip YouTube sponsors, intros, outros & promo talk via SponsorBlock");
    }
    if (m12AuthSelRef && m12AuthSelRef.options && m12AuthSelRef.options.length > 0) {
        m12AuthSelRef.options[0].textContent = isFreemiumEd
            ? `${ezUi("media12.yt_auth_off", "🔑 YT-Auth: Off")} ⭐ PRO`
            : ezUi("media12.yt_auth_off", "🔑 YT-Auth: Off");
        m12AuthSelRef.style.opacity = isFreemiumEd ? "0.72" : "1";
    }
    if (m12CookiesBtnRef) {
        m12CookiesBtnRef.textContent = ezUi("media12.upload_cookies_btn", "🍪 Upload cookies.txt");
    }
    const m12YtdlpBtnRef = wrap.querySelector(".ez-m12-ytdlp-btn");
    if (m12YtdlpBtnRef) {
        const ytdlpOk = node._ezM12YtdlpReady === true;
        m12YtdlpBtnRef.textContent = ytdlpOk
            ? ezUi("media12.ytdlp_update_btn", "⬆️ yt-dlp")
            : ezUi("media12.ytdlp_install_btn", "⬇️ Install yt-dlp");
        m12YtdlpBtnRef.title = ezUi(
            "media12.ytdlp_tip",
            "1-Click install or update yt-dlp (+ FFmpeg if needed) into ComfyUI Python — no restart required"
        );
        m12YtdlpBtnRef.style.background = ytdlpOk ? "#1e293b" : "#b45309";
        m12YtdlpBtnRef.style.color = ytdlpOk ? "#6ee7b7" : "#fef3c7";
        m12YtdlpBtnRef.style.border = ytdlpOk ? "1px solid #10b981" : "1px solid #f59e0b";
    }
    const m12VidToggleRef = wrap.querySelector(".ez-m12-vid-toggle");
    if (m12VidToggleRef) {
        m12VidToggleRef.textContent = node._ezM12VidCollapsed === true
            ? ezUi("media12.vid_show", "🎬 Show Video")
            : ezUi("media12.vid_hide", "🎬 Hide Video");
    }
    const m12VidNameRef = wrap.querySelector(".ez-m12-vid-name");
    if (m12VidNameRef && node._ezM12Slot5RelPath) {
        const relP = String(node._ezM12Slot5RelPath);
        const fn = relP.includes("/") ? relP.slice(relP.lastIndexOf("/") + 1) : relP;
        m12VidNameRef.textContent = `${ezUi("media12.vid_ready", "🎬 Slot 5")}: ${fn}`;
    }
    const titleEl = wrap.querySelector(".ez-suno-title");
    const badgeEl = wrap.querySelector(".ez-suno-badge");
    const audEl = wrap.querySelector(".ez-suno-aud");
    const metaBar = wrap.querySelector(".ez-suno-meta-bar");
    const lyrBox = wrap.querySelector(".ez-suno-lyr-box");

    const wMode = Array.isArray(node.widgets) ? node.widgets.find(w => w && w.name === "source_mode") : null;
    const wUrl = Array.isArray(node.widgets) ? node.widgets.find(w => w && w.name === "suno_song_url_or_id") : null;
    const wLoc = Array.isArray(node.widgets) ? node.widgets.find(w => w && w.name === "local_audio_file") : null;
    const wFolder = Array.isArray(node.widgets) ? node.widgets.find(w => w && w.name === "local_audio_folder") : null;
    const wCus = Array.isArray(node.widgets) ? node.widgets.find(w => w && w.name === "custom_audio_path") : null;
    const wLyr = Array.isArray(node.widgets) ? node.widgets.find(w => w && w.name === "lyrics_or_prompt") : null;
    const wTag = Array.isArray(node.widgets) ? node.widgets.find(w => w && w.name === "song_style_tags") : null;

    const modeStr = wMode ? String(wMode.value || "") : "";
    const modeLow = modeStr.toLowerCase();
    const isBypassWidget = modeLow.startsWith("bypass");
    const isGraphNodeBypassed = Boolean(node && (node.mode === 4 || node.mode === 2));
    const isApiWidget = modeLow.startsWith("suno api");
    const urlStr = wUrl ? String(wUrl.value || "").trim() : "";
    const locStr = wLoc ? String(wLoc.value || "").trim() : "";
    const folderStr = wFolder ? String(wFolder.value || "").trim() : "";
    const cusStr = wCus ? String(wCus.value || "").trim() : "";
    const hasLocalFolder = Boolean(folderStr && !folderStr.startsWith("(") && !folderStr.toLowerCase().startsWith("none"));
    const hasLocalFile = Boolean((locStr && !locStr.startsWith("(") && !locStr.toLowerCase().startsWith("none")) || hasLocalFolder || cusStr);
    const hasSunoUrl = Boolean(urlStr);
    const isFetchBlocked = Boolean((sm && sm.suno_fetch_blocked === true) || (meta && meta.suno_fetch_blocked === true)) && !hasLocalFile;
    const explicitBypassMeta = Boolean(sm && sm.suno_bypassed === true && !sm.suno_fetch_blocked) || Boolean(!hasSunoUrl && !hasLocalFile && !isApiWidget && meta && meta.suno_bypassed === true && !meta.suno_fetch_blocked);

    const isBypassed = !isFetchBlocked && (isGraphNodeBypassed || isBypassWidget || explicitBypassMeta || (!hasSunoUrl && !hasLocalFile && !isApiWidget && !(meta && meta.active && (meta.filename || meta.music_video_prompt))));

    if (isFetchBlocked) {
        wrap.style.borderColor = "#f59e0b";
        const srcTitle = (meta && meta.source_name) || urlStr || "Suno Link";
        if (titleEl) {
            titleEl.style.color = "#fbbf24";
            titleEl.textContent = `⚠️ SUNO CDN 403 BLOCKED // ${String(srcTitle).slice(0, 42)}`;
        }
        if (badgeEl) {
            badgeEl.style.background = "#451a03";
            badgeEl.style.color = "#fde68a";
            badgeEl.style.borderColor = "#f59e0b";
            badgeEl.textContent = "USE LOCAL MP3/WAV";
        }
        if (audEl) {
            try { audEl.pause(); } catch (e) {}
            audEl.removeAttribute("src");
            audEl.style.opacity = "0.5";
        }
        if (metaBar) {
            const tagsTxt = (meta && meta.tags) || (wTag ? String(wTag.value || "").trim() : "") || ezUi("suno.no_tags", "No style tags");
            metaBar.innerHTML = `<span style="color:#fde68a;">🔒 <b>Suno blocked public audio download (HTTP 403).</b> Download MP3/WAV from Suno & pick it in <b>local_audio_file</b> (lyrics + style tags stay synced!).</span><span>•</span><span>🎼 ${tagsTxt.slice(0, 48).replace(/</g, "&lt;")}</span>`;
        }
        if (lyrBox) {
            const lyrTxt = (meta && meta.lyrics) || (wLyr ? String(wLyr.value || "").trim() : "");
            const reasonTxt = (meta && meta.suno_fetch_reason) || "Suno public CDN returned HTTP 403 Forbidden. Download the MP3/WAV on Suno.com and select it in local_audio_file or custom_audio_path — EZ [12] will combine your local audio with the fetched Suno lyrics & style tags automatically.";
            lyrBox.textContent = lyrTxt ? `⚠️ ${reasonTxt}\n\n────────────────────────\n🎤 LYRICS:\n${lyrTxt}` : `⚠️ ${reasonTxt}`;
        }
    } else if (isBypassed) {
        wrap.style.borderColor = "#475569";
        if (titleEl) {
            titleEl.style.color = "#94a3b8";
            titleEl.textContent = `🔇 ${ezTr("suno.title", "SUNO STUDIO")} // ${ezTr("suno.bypass_badge", "BYPASS ACTIVE (0% AUDIO)")}`;
        }
        if (badgeEl) {
            badgeEl.style.background = "#1e293b";
            badgeEl.style.color = "#cbd5e1";
            badgeEl.style.borderColor = "#334155";
            badgeEl.textContent = isGraphNodeBypassed
                ? (node.mode === 2 ? ezUi("suno.bypass_badge_mute", "MUTE ON (CTRL+M)") : ezUi("suno.bypass_badge_byp", "BYPASS ON (CTRL+B)"))
                : (isBypassWidget ? ezUi("suno.bypass_badge_off", "BYPASS ON") : ezUi("suno.bypass_badge_auto", "NO LINK -> AUTO-BYPASS"));
        }
        if (audEl) {
            try { audEl.pause(); } catch (e) {}
            audEl.removeAttribute("src");
            audEl.style.opacity = "0.45";
        }
        if (metaBar) {
            metaBar.innerHTML = `<span>${ezUi("suno.bypass_src", "🔈 <b>Audio Source:</b> MiniMax H3 / Wan Native Audio (32 kHz)")}</span><span>•</span><span>${ezUi("suno.bypass_tip", "Tip: You can still click <b>🎬 Build MV-Prompt ➔ [02]</b> with lyrics/URL!")}</span>`;
        }
        if (lyrBox) {
            lyrBox.textContent = ezUi("suno.bypass_body", "Suno [12] is bypassed. Downstream nodes ([02], [06], [07] & [08]) use native video-model audio without silent WAV override.");
        }
    } else {
        wrap.style.borderColor = "#e879f9";
        const srcTitle = (meta && meta.source_name) || urlStr || cusStr || (hasLocalFolder ? folderStr : locStr) || "Suno Audio";
        if (titleEl) {
            titleEl.style.color = "#f0abfc";
            titleEl.textContent = `🎵 SUNO MASTER: ${String(srcTitle).slice(0, 54)}`;
        }
        if (badgeEl) {
            badgeEl.style.background = "#3b0764";
            badgeEl.style.color = "#f0abfc";
            badgeEl.style.borderColor = "#a855f7";
            badgeEl.textContent = (meta && meta.filename) ? `${meta.bpm || 120} BPM // ${meta.duration_sec || 0}s` : ((meta && meta.music_video_prompt) ? ezUi("suno.mv_ready", "MV-PROMPT READY") : ezUi("suno.ready_sync", "READY TO SYNC"));
        }
        if (audEl) {
            audEl.style.opacity = "1";
            if (meta && meta.filename) {
                const nextUrl = buildViewUrl(meta.filename, meta.subfolder || "", meta.type || "temp");
                if (audEl.dataset.ezSrc !== meta.filename) {
                    audEl.dataset.ezSrc = meta.filename;
                    audEl.src = nextUrl;
                }
            }
        }
        if (metaBar) {
            const tagsTxt = (meta && meta.tags) || (wTag ? String(wTag.value || "").trim() : "") || ezUi("suno.no_tags", "No style tags");
            metaBar.innerHTML = `<span>🎼 <b>${ezUi("suno.style_lbl", "Style:")}</b> ${ezEscHtml(tagsTxt.slice(0, 68))}</span><span>•</span><span>🔊 <b>${ezUi("suno.format_lbl", "Format:")}</b> 48 kHz Stereo WAV</span>`;
        }
        if (lyrBox) {
            const lyrTxt = (meta && meta.lyrics) || (wLyr ? String(wLyr.value || "").trim() : "");
            const mvPreview = (meta && meta.music_video_prompt) || node._ezLastCompiledMvPrompt || "";
            if (mvPreview && lyrTxt && mvPreview !== lyrTxt) {
                lyrBox.textContent = `${ezUi("suno.mv_hdr", "🎬 MUSIC VIDEO PROMPT:")}\n${mvPreview}\n\n────────────────────────\n${ezUi("suno.lyr_hdr", "🎤 LYRICS:")}\n${lyrTxt}`;
            } else {
                lyrBox.textContent = mvPreview || lyrTxt || ezUi("suno.empty_hint", "Paste a Suno link or lyrics and click Build MV-Prompt ➔ [02] to build your music video!");
            }
        }
    }
    if (node.size[0] < 460 || node.size[1] < 685) {
        node.setSize([Math.max(node.size[0], 460), Math.max(node.size[1], 685)]);
    }
    if (app.graph) app.graph.setDirtyCanvas(true, true);
}


export function extractEzWidgetSpecs(nodeData) {
    const specs = {};
    if (!nodeData || !nodeData.input) return specs;
    let orderIdx = 0;
    for (const group of ["required", "optional"]) {
        const grpObj = nodeData.input[group];
        if (!grpObj || typeof grpObj !== "object") continue;
        for (const [k, v] of Object.entries(grpObj)) {
            if (!Array.isArray(v) || v.length === 0) continue;
            const first = v[0];
            const opts = (v.length > 1 && v[1] && typeof v[1] === "object" && !Array.isArray(v[1])) ? v[1] : {};
            const kindStr = Array.isArray(first) ? "COMBO" : String(first);
            const isWidgetCapable = Array.isArray(first) || ["INT", "FLOAT", "BOOLEAN", "STRING"].includes(kindStr);
            specs[k] = {
                name: k,
                group,
                orderIndex: orderIdx++,
                kind: kindStr,
                isWidgetCapable,
                choices: Array.isArray(first) ? first : null,
                defaultVal: opts.default !== undefined ? opts.default : (Array.isArray(first) && first.length > 0 ? first[0] : undefined),
                min: opts.min,
                max: opts.max,
                step: opts.step,
                multiline: Boolean(opts.multiline)
            };
            if (opts && opts.control_after_generate) {
                specs.control_after_generate = {
                    name: "control_after_generate",
                    group,
                    orderIndex: orderIdx++,
                    kind: "COMBO",
                    isWidgetCapable: true,
                    choices: ["fixed", "increment", "decrement", "randomize"],
                    defaultVal: "randomize"
                };
            }
        }
    }
    return specs;
}

export function styleEzSectionHeaderWidget(node, w) {
    if (!w || typeof w.name !== "string") return;
    if (!(w.name.startsWith("SECTION_HEADER_") || w.name.startsWith("rubrik_slot_")) || w._ezHeaderStyled) return;
    w._ezHeaderStyled = true;
    w.draw = function (ctx, n, widgetWidth, y, H) {
        const headerTitle = resolveLocalizedSectionHeaderText(n || node, w);
        ctx.save();
        ctx.fillStyle = "rgba(18, 22, 34, 0.96)";
        ctx.strokeStyle = "#f59e0b";
        ctx.lineWidth = 1.2;
        const bx = 12;
        const bw = Math.max(120, widgetWidth - 24);
        ctx.fillRect(bx, y + 1, bw, H - 2);
        ctx.strokeRect(bx, y + 1, bw, H - 2);
        ctx.font = "bold 9.5px monospace";
        ctx.fillStyle = "#fbbf24";
        ctx.fillText(headerTitle.slice(0, 74), bx + 8, y + H * 0.68);
        ctx.restore();
    };
    w.mouse = function () { return false; };
}

export const EZ_NEW_LORA4_AND_BYPASS_WIDGETS = new Set([
    "enable_style_lora_1",
    "enable_style_lora_2",
    "enable_style_lora_3",
    "enable_style_lora_4",
    "style_lora_4",
    "style_strength_4",
    "style_clip_strength_4",
    "enable_turbo_lora",
    "enable_video_lora_1",
    "enable_video_lora_2",
    "enable_video_lora_3",
    "enable_video_lora_4",
    "video_lora_4",
    "lora_4_video_strength",
    "lora_4_vis_strength",
    "lora_4_audio_strength",
    "lora_4_clip_strength",
    "enable_video_turbo_lora",
    "enable_image_lora_1",
    "enable_image_lora_2",
    "enable_image_lora_3",
    "enable_image_lora_4",
    "image_style_lora_4",
    "image_style_strength_4",
    "enable_image_turbo_lora",
    "video_lora_4_strength",
    "custom_negative_prompt"
]);

export const EZ_INSERTED_WIDGET_NAMES = new Set([
    ...EZ_NEW_LORA4_AND_BYPASS_WIDGETS,
    "control_after_generate",
    "content_rating_mode",
    "audio_soundtrack_mode",
    "seed_mode",
    "i2i_denoise",
    "style_clip_strength_1",
    "style_clip_strength_2",
    "style_clip_strength_3",
    "lora_1_vis_strength",
    "lora_1_clip_strength",
    "lora_2_vis_strength",
    "lora_2_clip_strength",
    "lora_3_vis_strength",
    "lora_3_clip_strength",
    "turbo_vis_strength",
    "rife_model",
    "rife_multiplier",
    "rife_strength",
    "detailer_1x_model_name",
    "custom_frame_rate",
    "custom_quality_crf",
    "subject_stance_posture",
    "body_choreography_preset",
    "camera_trajectory_arc",
    "scene_continuity_mode",
    "temporal_window_horizon",
    "rubrik_slot_5",
    "slot5_reference_video",
    "slot5_start_offset_sec",
    "slot5_duration_mode",
    "slot5_duration_seconds",
    "slot5_focus_mode",
    "slot5_motion_strength",
    "slot5_max_frames",
    "slot5_timeline_entry_sec",
    "custom_negative_prompt",
    "custom_image_negative_prompt",
    "custom_video_negative_prompt",
    "metadata_storage",
    "enable_nag",
    "nag_scale",
    "nag_tau",
    "nag_alpha",
    ...Array.from({ length: 8 }, (_, idx) => {
        const s = idx + 5;
        return [
            `enable_style_lora_${s}`,
            `style_lora_${s}`,
            `style_strength_${s}`,
            `style_clip_strength_${s}`,
            `enable_video_lora_${s}`,
            `video_lora_${s}`,
            `lora_${s}_video_strength`,
            `lora_${s}_vis_strength`,
            `lora_${s}_audio_strength`,
            `lora_${s}_clip_strength`
        ];
    }).flat()
]);

export function setEzLoraWidgetCollapsed(w, collapsed) {
    if (!w) return;
    if (!w._ezCollapseOrigSaved) {
        w._ezCollapseOrigSaved = true;
        w._ezOrigComputeSize = Object.prototype.hasOwnProperty.call(w, "computeSize") ? w.computeSize : undefined;
        w._ezOrigDraw = Object.prototype.hasOwnProperty.call(w, "draw") ? w.draw : undefined;
        w._ezOrigMouse = Object.prototype.hasOwnProperty.call(w, "mouse") ? w.mouse : undefined;
    }
    if (collapsed) {
        w.hidden = true;
        w.computeSize = () => [0, -4];
        w.draw = () => {};
        w.mouse = () => false;
        if (w.inputEl && w.inputEl.style) {
            w.inputEl.style.display = "none";
        }
    } else {
        w.hidden = false;
        if (w._ezOrigComputeSize !== undefined) w.computeSize = w._ezOrigComputeSize;
        else delete w.computeSize;
        if (w._ezOrigDraw !== undefined) w.draw = w._ezOrigDraw;
        else delete w.draw;
        if (w._ezOrigMouse !== undefined) w.mouse = w._ezOrigMouse;
        else delete w.mouse;
        if (w.inputEl && w.inputEl.style) {
            w.inputEl.style.display = "";
        }
    }
}

export function getEzExtraLoraSlotWidgetNames(isVideo, slotIdx) {
    if (isVideo) {
        return [
            `enable_video_lora_${slotIdx}`,
            `video_lora_${slotIdx}`,
            `lora_${slotIdx}_video_strength`,
            `lora_${slotIdx}_vis_strength`,
            `lora_${slotIdx}_audio_strength`,
            `lora_${slotIdx}_clip_strength`
        ];
    }
    return [
        `enable_style_lora_${slotIdx}`,
        `style_lora_${slotIdx}`,
        `style_strength_${slotIdx}`,
        `style_clip_strength_${slotIdx}`
    ];
}

export function mountEzLoraExtenderWidget(node, baseTypeName) {
    if (!node || !Array.isArray(node.widgets)) return;
    const isImgLoader = baseTypeName === "EZCinematrixImageModelAndLoraSplitter" || String(baseTypeName || "").includes("03_Cinematrix");
    const isVidLoader = baseTypeName === "EZCinematrixVideoEngineAndLoraStack" || String(baseTypeName || "").includes("05_Cinematrix");
    if (!isImgLoader && !isVidLoader) return;

    const isVideo = isVidLoader;
    const loraKeyPrefix = isVideo ? "video_lora_" : "style_lora_";
    const enableKeyPrefix = isVideo ? "enable_video_lora_" : "enable_style_lora_";
    const MAX_EXTRA_SLOTS = 8; // Slots 5..12

    const countActiveExtraSlots = () => {
        let activeCount = 0;
        let highestActiveIdx = 0;
        for (let slot = 5; slot <= 12; slot++) {
            const wLora = node.widgets.find(w => w && w.name === `${loraKeyPrefix}${slot}`);
            const wEn = node.widgets.find(w => w && w.name === `${enableKeyPrefix}${slot}`);
            const val = wLora ? String(wLora.value || "None").trim() : "None";
            const isSet = Boolean(val && val !== "None");
            if (isSet) {
                if (!wEn || Boolean(wEn.value)) activeCount++;
                highestActiveIdx = slot;
            }
        }
        return { activeCount, highestActiveIdx };
    };

    node.properties = node.properties || {};
    const { highestActiveIdx } = countActiveExtraSlots();
    const minNeededForActive = highestActiveIdx >= 5 ? (highestActiveIdx - 4) : 0;
    const savedVis = Number(node.properties._ez_extra_lora_slots);
    const initialVis = Number.isFinite(savedVis)
        ? Math.max(0, Math.min(MAX_EXTRA_SLOTS, Math.max(savedVis, minNeededForActive)))
        : minNeededForActive;
    node.properties._ez_extra_lora_slots = initialVis;

    if (!node._ezLoraExtenderDom) {
        const wrap = document.createElement("div");
        wrap.style.cssText = "background:#090b12;border:1px solid rgba(56,189,248,0.42);border-radius:6px;padding:5px 6px;margin-top:4px;font-family:monospace;color:#e2e8f0;display:flex;align-items:center;justify-content:space-between;gap:5px;box-sizing:border-box;width:100%;";
        wrap.innerHTML = `
          <div style="display:flex;align-items:center;gap:5px;min-width:0;flex:1;">
            <span class="ez-lora-ext-title" style="font-size:9.5px;font-weight:bold;color:#7dd3fc;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;"></span>
            <span class="ez-lora-ext-badge" style="display:none;background:#451a03;color:#fbbf24;border:1px solid #f59e0b;border-radius:3px;padding:1px 4px;font-size:8.5px;font-weight:bold;white-space:nowrap;"></span>
          </div>
          <div style="display:flex;align-items:center;gap:4px;flex-shrink:0;">
            <button type="button" class="ez-lora-ext-add1" style="background:linear-gradient(90deg,#0c4a6e,#155e75);color:#e0f2fe;border:1px solid #38bdf8;border-radius:4px;padding:3px 7px;font-size:9.5px;font-weight:bold;cursor:pointer;"></button>
            <button type="button" class="ez-lora-ext-sub1" style="display:none;background:#1e293b;color:#cbd5e1;border:1px solid #475569;border-radius:4px;padding:3px 6px;font-size:9.5px;font-weight:bold;cursor:pointer;"></button>
            <button type="button" class="ez-lora-ext-toggle-all" style="background:#172033;color:#93c5fd;border:1px solid #3b82f6;border-radius:4px;padding:3px 7px;font-size:9.5px;font-weight:bold;cursor:pointer;"></button>
          </div>
        `;
        forwardRightClickToNode(wrap, node);
        node._ezLoraExtenderDom = wrap;
        if (typeof node.addDOMWidget === "function") {
            const domW = node.addDOMWidget("ez_lora_extender_bar", "div", wrap, { serialize: false, hideOnZoom: false });
            if (domW) {
                domW.computeSize = (w) => [w, 34];
            }
            node._ezLoraExtenderWidget = domW;
        }
        const titleEl = wrap.querySelector(".ez-lora-ext-title");
        const badgeEl = wrap.querySelector(".ez-lora-ext-badge");
        const btnAdd1 = wrap.querySelector(".ez-lora-ext-add1");
        const btnSub1 = wrap.querySelector(".ez-lora-ext-sub1");
        const btnToggleAll = wrap.querySelector(".ez-lora-ext-toggle-all");

        const applyExtraLoraVisibility = (nextVisibleCount, resizeNode = true) => {
            const visCount = Math.max(0, Math.min(MAX_EXTRA_SLOTS, Math.round(Number(nextVisibleCount) || 0)));
            node.properties = node.properties || {};
            node.properties._ez_extra_lora_slots = visCount;

            for (let slot = 5; slot <= 12; slot++) {
                const isCollapsed = slot > (4 + visCount);
                const wNames = getEzExtraLoraSlotWidgetNames(isVideo, slot);
                for (const wn of wNames) {
                    const wObj = node.widgets.find(x => x && x.name === wn);
                    if (wObj) setEzLoraWidgetCollapsed(wObj, isCollapsed);
                }
            }

            const totalShown = 4 + visCount;
            const stats = countActiveExtraSlots();
            let hiddenActive = 0;
            for (let slot = 4 + visCount + 1; slot <= 12; slot++) {
                const wLora = node.widgets.find(w => w && w.name === `${loraKeyPrefix}${slot}`);
                const wEn = node.widgets.find(w => w && w.name === `${enableKeyPrefix}${slot}`);
                const val = wLora ? String(wLora.value || "None").trim() : "None";
                if (val && val !== "None" && (!wEn || Boolean(wEn.value))) hiddenActive++;
            }

            if (titleEl) {
                titleEl.textContent = `🧬 LoRA Extender (${totalShown}/12)`;
            }
            if (badgeEl) {
                if (hiddenActive > 0) {
                    badgeEl.style.display = "inline-block";
                    badgeEl.textContent = `⚡ ${hiddenActive} aktiv(a) dolda`;
                } else if (stats.activeCount > 0) {
                    badgeEl.style.display = "inline-block";
                    badgeEl.textContent = `✓ +${stats.activeCount} extra`;
                    badgeEl.style.background = "#064e3b";
                    badgeEl.style.color = "#34d399";
                    badgeEl.style.borderColor = "#10b981";
                } else {
                    badgeEl.style.display = "none";
                }
                if (hiddenActive > 0) {
                    badgeEl.style.background = "#451a03";
                    badgeEl.style.color = "#fbbf24";
                    badgeEl.style.borderColor = "#f59e0b";
                }
            }
            if (btnAdd1) {
                btnAdd1.textContent = visCount >= MAX_EXTRA_SLOTS ? "✓ 12/12" : "➕ +1 LoRA";
                btnAdd1.disabled = visCount >= MAX_EXTRA_SLOTS;
                btnAdd1.style.opacity = visCount >= MAX_EXTRA_SLOTS ? "0.45" : "1";
                btnAdd1.style.cursor = visCount >= MAX_EXTRA_SLOTS ? "default" : "pointer";
            }
            if (btnSub1) {
                btnSub1.style.display = visCount > 0 ? "inline-block" : "none";
                btnSub1.textContent = "➖ -1";
            }
            if (btnToggleAll) {
                btnToggleAll.textContent = visCount > 0 ? ezUi("lora.fold", "▲ Collapse") : ezUi("lora.unfold", "▼ Expand (12)");
            }
            if (resizeNode && typeof node.computeSize === "function" && typeof node.setSize === "function") {
                const targetSize = node.computeSize();
                const curW = Array.isArray(node.size) ? Math.max(node.size[0], targetSize[0]) : targetSize[0];
                node.setSize([curW, Math.max(260, targetSize[1])]);
            }
            if (app && app.graph) app.graph.setDirtyCanvas(true, true);
        };

        if (btnAdd1) {
            btnAdd1.onclick = () => {
                const cur = Number((node.properties && node.properties._ez_extra_lora_slots) || 0);
                if (cur < MAX_EXTRA_SLOTS) applyExtraLoraVisibility(cur + 1, true);
            };
        }
        if (btnSub1) {
            btnSub1.onclick = () => {
                const cur = Number((node.properties && node.properties._ez_extra_lora_slots) || 0);
                if (cur > 0) applyExtraLoraVisibility(cur - 1, true);
            };
        }
        if (btnToggleAll) {
            btnToggleAll.onclick = () => {
                const cur = Number((node.properties && node.properties._ez_extra_lora_slots) || 0);
                applyExtraLoraVisibility(cur > 0 ? 0 : MAX_EXTRA_SLOTS, true);
            };
        }
        node._ezRefreshLoraExtender = (resizeNode = false) => {
            const cur = Number((node.properties && node.properties._ez_extra_lora_slots) || 0);
            applyExtraLoraVisibility(cur, resizeNode);
        };
    }

    if (typeof node._ezRefreshLoraExtender === "function") {
        node._ezRefreshLoraExtender(true);
    }
}

export function hideRawCustomNegativeWidget(node, targetName = "custom_negative_prompt") {
    if (!node || !Array.isArray(node.widgets)) return null;
    const rawNames = ["custom_negative_prompt", "custom_image_negative_prompt", "custom_video_negative_prompt", "multi_prompt_queue_json"];
    let foundTarget = null;
    for (const rName of rawNames) {
        const wRaw = node.widgets.find(w => w && w.name === rName);
        if (wRaw) {
            if (!wRaw._ezHiddenRaw) {
                wRaw._ezHiddenRaw = true;
                wRaw.computeSize = () => [0, -4];
                wRaw.draw = () => {};
                wRaw.mouse = () => false;
                if (wRaw.inputEl && wRaw.inputEl.style) {
                    wRaw.inputEl.style.display = "none";
                }
            }
            if (rName === targetName) foundTarget = wRaw;
        }
    }
    return foundTarget;
}


export function mountEzQwenNegativePromptToggleWidget(node, promptData = null) {
    if (!node) return;
    hideRawCustomNegativeWidget(node);
    if (promptData && typeof promptData === "object") {
        if (promptData.auto_neg) node._ezLastAutoNegPrompt = String(promptData.auto_neg);
        if (promptData.neg) node._ezLastCompiledNegPrompt = String(promptData.neg);
        if (promptData.auto_img_neg) node._ezLastAutoImgNegPrompt = String(promptData.auto_img_neg);
        if (promptData.img_neg) node._ezLastCompiledImgNegPrompt = String(promptData.img_neg);
        if (promptData.auto_vid_neg) node._ezLastAutoVidNegPrompt = String(promptData.auto_vid_neg);
        if (promptData.vid_neg) node._ezLastCompiledVidNegPrompt = String(promptData.vid_neg);
    }
    if (!node._ezNegDrawerDom) {
        const wrap = document.createElement("div");
        wrap.style.cssText = "background:#090a0f;border:1px solid rgba(168,85,247,0.45);border-radius:6px;padding:5px 6px;margin-top:4px;font-family:monospace;color:#e2e8f0;display:flex;flex-direction:column;gap:5px;box-sizing:border-box;width:100%;";
        wrap.innerHTML = `
          <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;">
            <button type="button" class="ez-neg-toggle-btn" style="flex:1;background:linear-gradient(90deg,#131622,#1e1b2e);color:#e9d5ff;border:1px solid #a855f7;border-radius:4px;padding:4px 8px;font-size:10px;font-weight:bold;cursor:pointer;text-align:left;display:flex;justify-content:space-between;align-items:center;">
              <span class="ez-neg-toggle-label"></span>
              <span class="ez-neg-mode-badge" style="background:#064e3b;color:#34d399;border:1px solid #10b981;border-radius:3px;padding:1px 5px;font-size:8.5px;">⚡ AUTO</span>
            </button>
          </div>
          <div class="ez-neg-drawer-body" style="display:none;flex-direction:column;gap:5px;padding-top:3px;border-top:1px solid #1e293b;">
            <div style="display:flex;gap:4px;align-items:center;">
              <button type="button" class="ez-neg-tab-btn ez-neg-tab-image" data-tab="image" style="flex:1;background:#1e1b4b;color:#c7d2fe;border:1px solid #818cf8;border-radius:4px;padding:3px 6px;font-size:9px;font-weight:bold;cursor:pointer;"></button>
              <button type="button" class="ez-neg-tab-btn ez-neg-tab-video" data-tab="video" style="flex:1;background:#0f172a;color:#94a3b8;border:1px solid #334155;border-radius:4px;padding:3px 6px;font-size:9px;font-weight:bold;cursor:pointer;"></button>
            </div>
            <div style="display:flex;justify-content:space-between;align-items:center;gap:4px;flex-wrap:wrap;">
              <span class="ez-neg-hint" style="font-size:8.5px;color:#94a3b8;"></span>
              <div style="display:flex;gap:4px;">
                <button type="button" class="ez-neg-lock-btn" style="background:#1e293b;color:#38bdf8;border:1px solid #334155;border-radius:3px;padding:2px 6px;font-size:8.5px;cursor:pointer;font-weight:bold;"></button>
                <button type="button" class="ez-neg-reset-btn" style="background:#1e293b;color:#f87171;border:1px solid #334155;border-radius:3px;padding:2px 6px;font-size:8.5px;cursor:pointer;font-weight:bold;"></button>
              </div>
            </div>
            <textarea class="ez-neg-textarea" data-ez-scrollable="1" rows="5" style="width:100%;min-height:92px;max-height:220px;resize:vertical;background:#05060a;color:#f8fafc;border:1px solid #334155;border-radius:4px;padding:6px;font-family:monospace;font-size:10px;line-height:1.4;box-sizing:border-box;"></textarea>
          </div>
        `;
        forwardRightClickToNode(wrap, node);
        node._ezNegDrawerDom = wrap;
        node._ezNegDrawerOpen = false;
        node._ezNegActiveTab = "image";
        let domW = null;
        if (typeof node.addDOMWidget === "function") {
            domW = node.addDOMWidget("ez_qwen_negative_prompt_drawer", "div", wrap, { serialize: false, hideOnZoom: false });
            if (domW) {
                domW.computeSize = (w) => [w, node._ezNegDrawerOpen ? 202 : 34];
            }
        }
        node._ezNegDrawerWidget = domW;
        const toggleBtn = wrap.querySelector(".ez-neg-toggle-btn");
        const toggleLbl = wrap.querySelector(".ez-neg-toggle-label");
        const modeBadge = wrap.querySelector(".ez-neg-mode-badge");
        const bodyEl = wrap.querySelector(".ez-neg-drawer-body");
        const tabImgBtn = wrap.querySelector(".ez-neg-tab-image");
        const tabVidBtn = wrap.querySelector(".ez-neg-tab-video");
        const hintEl = wrap.querySelector(".ez-neg-hint");
        const lockBtn = wrap.querySelector(".ez-neg-lock-btn");
        const resetBtn = wrap.querySelector(".ez-neg-reset-btn");
        const txtArea = wrap.querySelector(".ez-neg-textarea");

        const getActiveWidgetName = () => (node._ezNegActiveTab === "video" ? "custom_video_negative_prompt" : "custom_image_negative_prompt");

        const syncNegStateToWidget = (newVal, explicitWidgetName = null) => {
            const wName = explicitWidgetName || getActiveWidgetName();
            const wN = hideRawCustomNegativeWidget(node, wName) || hideRawCustomNegativeWidget(node, "custom_negative_prompt");
            const cleanV = String(newVal || "");
            if (wN) {
                wN.value = cleanV;
                if (typeof wN.callback === "function") {
                    try { wN.callback(cleanV); } catch (e) {}
                }
            }
            node.properties = node.properties || {};
            node.properties._ez_widget_map = node.properties._ez_widget_map || {};
            node.properties._ez_widget_map[wName] = cleanV;
            if (Array.isArray(node.widgets)) {
                const serW = node.widgets.filter(isSerializableEzWidget);
                node.widgets_values = serW.map(x => x.value);
            }
            refreshDrawerUi();
        };

        const refreshDrawerUi = () => {
            const wImg = hideRawCustomNegativeWidget(node, "custom_image_negative_prompt");
            const wVid = hideRawCustomNegativeWidget(node, "custom_video_negative_prompt");
            const wLeg = hideRawCustomNegativeWidget(node, "custom_negative_prompt");
            const imgManualVal = wImg ? String(wImg.value || "").trim() : "";
            const vidManualVal = wVid ? String(wVid.value || "").trim() : "";
            const legManualVal = wLeg ? String(wLeg.value || "").trim() : "";
            const isImgManual = imgManualVal.length > 0;
            const isVidManual = vidManualVal.length > 0;
            const activeTab = node._ezNegActiveTab === "video" ? "video" : "image";
            const activeManualVal = activeTab === "video" ? (vidManualVal || legManualVal) : (imgManualVal || legManualVal);
            const isActiveManual = activeTab === "video" ? (isVidManual || legManualVal.length > 0) : (isImgManual || legManualVal.length > 0);
            const isOpen = Boolean(node._ezNegDrawerOpen);
            bodyEl.style.display = isOpen ? "flex" : "none";
            const hdrTitle = ezTr("qwen.neg_drawer_title", "🛡️ NEGATIVE PROMPTS (IMG / VID)");
            toggleLbl.textContent = isOpen
                ? `${hdrTitle} [${ezTr("qwen.neg_open", "OPEN")}]`
                : `${hdrTitle} [${ezTr("qwen.neg_hidden", "HIDDEN — CLICK TO VIEW / EDIT")}]`;
            if (tabImgBtn) {
                tabImgBtn.textContent = `🖼️ ${ezUi("neg.tab_img", "Image [04]")} ${isImgManual ? "🔒" : "⚡"}`;
                tabImgBtn.style.background = activeTab === "image" ? "#1e1b4b" : "#0f172a";
                tabImgBtn.style.color = activeTab === "image" ? "#e0e7ff" : "#94a3b8";
                tabImgBtn.style.borderColor = activeTab === "image" ? "#818cf8" : "#334155";
            }
            if (tabVidBtn) {
                tabVidBtn.textContent = `🎬 ${ezUi("neg.tab_vid", "Video [06]/[07]")} ${isVidManual ? "🔒" : "⚡"}`;
                tabVidBtn.style.background = activeTab === "video" ? "#1e1b4b" : "#0f172a";
                tabVidBtn.style.color = activeTab === "video" ? "#e0e7ff" : "#94a3b8";
                tabVidBtn.style.borderColor = activeTab === "video" ? "#c084fc" : "#334155";
            }
            if (hintEl) {
                hintEl.textContent = activeTab === "video"
                    ? ezUi("neg.hint_vid", "Video Negative for [06]/[07] (MiniMax H3 / Wan + NAG). Clean, weight-free & zero CJK spam:")
                    : ezUi("neg.hint_img", "Image Negative for [04] (Active [03–04] Image Model + NAG). Still-image terms only, weight-free:");
            }
            if (lockBtn) lockBtn.textContent = ezTr("qwen.neg_lock_edit", "🔒 Lock for Editing");
            if (resetBtn) resetBtn.textContent = ezTr("qwen.neg_reset_auto", "↺ Reset to Auto");
            if (txtArea) txtArea.placeholder = ezUi("neg.placeholder", "Auto-Negative Prompt is compiled dynamically at runtime...");
            const anyManual = isImgManual || isVidManual || legManualVal.length > 0;
            if (anyManual) {
                const tagParts = [];
                if (isImgManual) tagParts.push("IMG");
                if (isVidManual) tagParts.push("VID");
                if (!tagParts.length && legManualVal) tagParts.push("ALL");
                modeBadge.textContent = `🔒 MANUAL (${tagParts.join("+")})`;
                modeBadge.style.background = "#451a03";
                modeBadge.style.color = "#fbbf24";
                modeBadge.style.borderColor = "#f59e0b";
            } else {
                modeBadge.textContent = ezTr("qwen.neg_auto", "⚡ AUTO");
                modeBadge.style.background = "#064e3b";
                modeBadge.style.color = "#34d399";
                modeBadge.style.borderColor = "#10b981";
            }
            if (isActiveManual) {
                txtArea.style.borderColor = "#f59e0b";
                if (document.activeElement !== txtArea && txtArea.value !== activeManualVal) {
                    txtArea.value = activeManualVal;
                }
            } else {
                txtArea.style.borderColor = "#334155";
                const autoTxt = activeTab === "video"
                    ? (node._ezLastAutoVidNegPrompt || node._ezLastCompiledVidNegPrompt || node._ezLastAutoNegPrompt || node._ezLastCompiledNegPrompt || ezUi("neg.auto_preview", "(Auto-compiled at runtime)"))
                    : (node._ezLastAutoImgNegPrompt || node._ezLastCompiledImgNegPrompt || ezUi("neg.auto_preview", "(Auto-compiled at runtime)"));
                if (document.activeElement !== txtArea) {
                    txtArea.value = autoTxt;
                }
            }
            if (app && app.graph) app.graph.setDirtyCanvas(true, true);
        };
        node._ezRefreshNegDrawer = refreshDrawerUi;

        toggleBtn.onclick = () => {
            node._ezNegDrawerOpen = !node._ezNegDrawerOpen;
            const deltaH = node._ezNegDrawerOpen ? 168 : -168;
            if (Array.isArray(node.size)) {
                node.setSize([node.size[0], Math.max(420, node.size[1] + deltaH)]);
            }
            refreshDrawerUi();
        };

        if (tabImgBtn) {
            tabImgBtn.onclick = () => {
                node._ezNegActiveTab = "image";
                refreshDrawerUi();
            };
        }
        if (tabVidBtn) {
            tabVidBtn.onclick = () => {
                node._ezNegActiveTab = "video";
                refreshDrawerUi();
            };
        }

        lockBtn.onclick = () => {
            const activeTab = node._ezNegActiveTab === "video" ? "video" : "image";
            const seedTxt = activeTab === "video"
                ? (node._ezLastAutoVidNegPrompt || node._ezLastCompiledVidNegPrompt || node._ezLastAutoNegPrompt || txtArea.value || "")
                : (node._ezLastAutoImgNegPrompt || node._ezLastCompiledImgNegPrompt || txtArea.value || "");
            if (seedTxt && seedTxt !== ezUi("neg.auto_preview", "") && !seedTxt.startsWith("(") && !seedTxt.startsWith("（")) {
                txtArea.value = seedTxt;
                syncNegStateToWidget(seedTxt);
            }
            txtArea.focus();
        };

        resetBtn.onclick = () => {
            syncNegStateToWidget("");
            if (hideRawCustomNegativeWidget(node, "custom_negative_prompt")) {
                syncNegStateToWidget("", "custom_negative_prompt");
            }
        };

        txtArea.addEventListener("input", () => {
            syncNegStateToWidget(txtArea.value);
        });

        node._ezRefreshNegDrawer = refreshDrawerUi;
    }
    if (typeof node._ezRefreshNegDrawer === "function") {
        node._ezRefreshNegDrawer();
    }
}

