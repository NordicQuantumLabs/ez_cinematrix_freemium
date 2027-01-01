// EZ Cinematrix Core — Auto-Wiring Rigs, Flowchart Modal, Media Sync & Preview Strips
import { app } from "../../../scripts/app.js";
import { api } from "../../../scripts/api.js";
import {
    ezEscHtml,
    ezRegisterManagedListener,
    EZ_NODE_DATA_REGISTRY,
    getEzLiteGraph,
    getEzGraphNodesList,
    stripEzEditionSuffix,
    detectEzNodeEdition,
    resolveEditionNodeType,
    createEzNodeInstance,
    isEzGraphRestoring,
    isSerializableEzWidget,
    buildViewUrl,
    forwardRightClickToNode,
    EZ_NODE_CTORS,
    getEzNodeRawType,
    isEzGraphNodeLike,
} from "./ez_shared_state.js";
import {
    EZ_ACTIVE_LOCALE,
    ezTr,
    ezUi,
    applyEzLocaleToNode,
    setEzActiveLocale,
} from "./ez_i18n_and_locales.js";
import {
    syncEzSwitchboardToGraph,
} from "./ez_studio_huds.js";

export const EZ_WIRING_GUIDE = {
    "EZCinematrixCivitaiController":             { step: "CTRL NODE [10]", next: "➔ Wire image_model/lora_spec to [03] | video_model/lora_spec to [05] | bus ➔ [11]" },
    "EZCinematrixOmniReferenceLoader":           { step: "OMNI-REF [13]", next: "➔ Wire master_composite_image, person/clothing/background & cinematrix_bus to [01] Canvas Ingest" },
    "EZCinematrixCanvasIngest":                  { step: "STEP 1/8 [01]", next: "➔ Wire image to [02] & [04] | width/height ➔ [03] & [06] | bus ➔ [02]" },
    "EZCinematrixQwenVLTimelineCompiler":        { step: "STEP 2/8 [02]", next: "➔ Wire krea2_image_prompt & adaptive_negative to [04] | timeline/neg ➔ [06] | bus ➔ [03]" },
    "EZCinematrixImageModelAndLoraSplitter":     { step: "STEP 3/8 [03]", next: "➔ Wire stage1_model, stage2_model, image_clip, image_vae & bus to [04] (No orange fallback needed)" },
    "EZCinematrixKrea2ThreeStageSampler":        { step: "STEP 4/8 [04]", next: "➔ Wire keyframe_image to [06] | cinematrix_bus ➔ [14] Switchboard ➔ [05] | (3-Stage T2I & I2I Sampler)" },
    "EZCinematrixVideoEngineAndLoraStack":       { step: "STEP 5/8 [05]", next: "➔ Wire video_model, yellow video_clip, video_vae & audio_vae to [06] & [08] | bus ➔ [06]" },
    "EZCinematrixVideoDirectorAndGuide":         { step: "STEP 6/8 [06]", next: "➔ Wire active_video_model, positive, negative, latent & bus to [07]" },
    "EZCinematrixJointAVTemporalSampler":        { step: "STEP 7/8 [07]", next: "➔ MiniPyAV Live-Sampler! Wire sampled_video_latent & bus to [08] Vault" },
    "EZCinematrixCinemaVaultPostAndCombine":     { step: "STEP 8/8 [08]", next: "➔ MASTER VIDEO PLAYER (Final MP4/MKV + Suno/32kHz Audio + 4x➔2x + 1x Skin + RIFE)" },
    "EZCinematrixNeuralAnatomyContinuityDock":   { step: "ANATOMY [09]", next: "➔ VIDEO DOCK: Wire anatomy_dock to [07] & [08]" },
    "EZCinematrixStudioNoteAndGuide":            { step: "HANDBOOK [11]", next: "➔ Interactive Studio Handbook & Note Node (wire cinematrix_bus [10]➔[11]➔[12])" },
    "EZCinematrixSunoMusicVideoStudio":          { step: "SUNO [12]", next: "➔ Suno API & Audio Beat-Sync Studio (wire cinematrix_bus [11]➔[12]➔[13]➔[01])" },
    "EZCinematrixPipelineSwitchboard":           { step: "SWITCHBOARD [14]", next: "➔ Fast Bypass Remote: 1-Click Image Only [03-04] / Full Studio / Video Only [05-08] + Suno/VLM Toggles" },
    "EZCinematrixRefPackBuilder":                { step: "REFPACK [15]", next: "➔ Encode Character/Outfit/Location/Item/Style/Voice once ➔ models/refpacks/*.safetensors (Load in [13])" },
    "EZCinematrixSceneCoverageAndAngles":        { step: "COVERAGE [16]", next: "➔ Slice existing shot ➔ Dynamic VRAM <Video 1> Close-Ups, OTS & Sound Pack Re-Dub ➔ Wire bus to [06]" }
};

export const EZ_WIRING_GUIDE_I18N = {
    SV: {
        "EZCinematrixCivitaiController":             { step: "KONTROLL [10]", next: "➔ Koppla image_model/lora_spec till [03] | video_model/lora_spec till [05] | bus ➔ [11]" },
        "EZCinematrixOmniReferenceLoader":           { step: "OMNI-REF [13]", next: "➔ Koppla master_composite_image, person/kläder/bakgrund & cinematrix_bus till [01] Canvas Ingest" },
        "EZCinematrixCanvasIngest":                  { step: "STEG 1/8 [01]", next: "➔ Koppla image till [02] & [04] | width/height ➔ [03] & [06] | bus ➔ [02]" },
        "EZCinematrixQwenVLTimelineCompiler":        { step: "STEG 2/8 [02]", next: "➔ Koppla krea2_image_prompt & adaptive_negative till [04] | timeline/neg ➔ [06] | bus ➔ [03]" },
        "EZCinematrixImageModelAndLoraSplitter":     { step: "STEG 3/8 [03]", next: "➔ Koppla stage1_model, stage2_model, image_clip, image_vae & bus till [04]" },
        "EZCinematrixKrea2ThreeStageSampler":        { step: "STEG 4/8 [04]", next: "➔ Koppla keyframe_image till [06] | cinematrix_bus ➔ [14] Switchboard ➔ [05]" },
        "EZCinematrixVideoEngineAndLoraStack":       { step: "STEG 5/8 [05]", next: "➔ Koppla video_model, gul video_clip, video_vae & audio_vae till [06] & [08] | bus ➔ [06]" },
        "EZCinematrixVideoDirectorAndGuide":         { step: "STEG 6/8 [06]", next: "➔ Koppla active_video_model, positive, negative, latent & bus till [07]" },
        "EZCinematrixJointAVTemporalSampler":        { step: "STEG 7/8 [07]", next: "➔ MiniPyAV Live-Sampler! Koppla sampled_video_latent & bus till [08] Vault" },
        "EZCinematrixCinemaVaultPostAndCombine":     { step: "STEG 8/8 [08]", next: "➔ MASTER VIDEOSPELARE (MP4/MKV + Suno/32kHz Ljud + 4x➔2x + 1x Hud + RIFE)" },
        "EZCinematrixNeuralAnatomyContinuityDock":   { step: "ANATOMI [09]", next: "➔ VIDEODOCKA: Koppla anatomy_dock till [07] & [08]" },
        "EZCinematrixStudioNoteAndGuide":            { step: "HANDBOK [11]", next: "➔ Interaktiv Studiohandbok & Anteckningsnod (koppla cinematrix_bus [10]➔[11]➔[12])" },
        "EZCinematrixSunoMusicVideoStudio":          { step: "SUNO [12]", next: "➔ Suno API & Beat-Sync-Studio (koppla cinematrix_bus [11]➔[12]➔[13]➔[01])" },
        "EZCinematrixPipelineSwitchboard":           { step: "SWITCHBOARD [14]", next: "➔ Snabb-Bypass Fjärrkontroll: Endast Bild [03-04] / Full Studio / Endast Video [05-08]" },
        "EZCinematrixRefPackBuilder":                { step: "REFPACK [15]", next: "➔ Koda Karaktär/Kläder/Miljö/Objekt/Stil/Röst en gång ➔ models/refpacks/*.safetensors (Laddas i [13])" },
        "EZCinematrixSceneCoverageAndAngles":        { step: "KAMERAVINKLAR [16]", next: "➔ Skapa närbilder, OTS & röstbyte (<Video 1> + Sound Pack <Audio 1>) med dynamisk VRAM-budget ➔ bus till [06]" }
    },
    ZH: {
        "EZCinematrixCivitaiController":             { step: "控制中心 [10]", next: "➔ 连接 image_model/lora_spec 至 [03] | video_model/lora_spec 至 [05] | bus ➔ [11]" },
        "EZCinematrixOmniReferenceLoader":           { step: "五槽参考 [13]", next: "➔ 连接 master_composite_image、人物/服装/背景及 cinematrix_bus 至 [01]" },
        "EZCinematrixCanvasIngest":                  { step: "步骤 1/8 [01]", next: "➔ 连接 image 至 [02] 与 [04] | 宽高 ➔ [03] 与 [06] | bus ➔ [02]" },
        "EZCinematrixQwenVLTimelineCompiler":        { step: "步骤 2/8 [02]", next: "➔ 连接 krea2_image_prompt 与负面提示词至 [04] | 时间轴提示词 ➔ [06] | bus ➔ [03]" },
        "EZCinematrixImageModelAndLoraSplitter":     { step: "步骤 3/8 [03]", next: "➔ 连接 stage1/stage2_model、image_clip、image_vae 与 bus 至 [04]" },
        "EZCinematrixKrea2ThreeStageSampler":        { step: "步骤 4/8 [04]", next: "➔ 连接 keyframe_image 至 [06] | cinematrix_bus ➔ [14] 总控台 ➔ [05]" },
        "EZCinematrixVideoEngineAndLoraStack":       { step: "步骤 5/8 [05]", next: "➔ 连接 video_model、黄色 video_clip、video_vae 与 audio_vae 至 [06] 与 [08]" },
        "EZCinematrixVideoDirectorAndGuide":         { step: "步骤 6/8 [06]", next: "➔ 连接 active_video_model、正负面条件、潜空间与 bus 至 [07]" },
        "EZCinematrixJointAVTemporalSampler":        { step: "步骤 7/8 [07]", next: "➔ MiniPyAV 实时预览采样器！连接 sampled_video_latent 与 bus 至 [08]" },
        "EZCinematrixCinemaVaultPostAndCombine":     { step: "步骤 8/8 [08]", next: "➔ 母版视频播放器 (最终 MP4/MKV + Suno/32kHz 音频 + 超分 + RIFE 插帧)" },
        "EZCinematrixNeuralAnatomyContinuityDock":   { step: "解剖坞 [09]", next: "➔ 视频连续性坞: 连接 anatomy_dock 至 [07] 与 [08]" },
        "EZCinematrixStudioNoteAndGuide":            { step: "手册 [11]", next: "➔ 交互式工作室手册与笔记节点 (连接 cinematrix_bus [10]➔[11]➔[12])" },
        "EZCinematrixSunoMusicVideoStudio":          { step: "SUNO [12]", next: "➔ Suno API 与节拍同步工作室 (连接 cinematrix_bus [11]➔[12]➔[13]➔[01])" },
        "EZCinematrixPipelineSwitchboard":           { step: "总控台 [14]", next: "➔ 快速旁路遥控器: 一键仅图像 [03-04] / 完整流程 / 仅视频 [05-08]" },
        "EZCinematrixRefPackBuilder":                { step: "参考包 [15]", next: "➔ 一次编码角色/服装/场景/道具/风格/语音 ➔ models/refpacks/*.safetensors (在 [13] 中加载)" },
        "EZCinematrixSceneCoverageAndAngles":        { step: "多机位 [16]", next: "➔ 基于现有镜头生成特写/过肩镜头与 40Hz 声音包换声 (动态显存预算) ➔ 连接 bus 至 [06]" }
    },
    JA: {
        "EZCinematrixCivitaiController":             { step: "ハブ制御 [10]", next: "➔ image_model/lora_spec を [03] へ | video_model/lora_spec を [05] へ | bus ➔ [11]" },
        "EZCinematrixOmniReferenceLoader":           { step: "5スロット [13]", next: "➔ master_composite_image、人物/衣装/背景 & cinematrix_bus を [01] へ配線" },
        "EZCinematrixCanvasIngest":                  { step: "STEP 1/8 [01]", next: "➔ image を [02] & [04] へ | 幅/高さ ➔ [03] & [06] | bus ➔ [02]" },
        "EZCinematrixQwenVLTimelineCompiler":        { step: "STEP 2/8 [02]", next: "➔ krea2_image_prompt & ネガティブを [04] へ | タイムライン ➔ [06] | bus ➔ [03]" },
        "EZCinematrixImageModelAndLoraSplitter":     { step: "STEP 3/8 [03]", next: "➔ stage1/stage2_model、image_clip、image_vae & bus を [04] へ配線" },
        "EZCinematrixKrea2ThreeStageSampler":        { step: "STEP 4/8 [04]", next: "➔ keyframe_image を [06] へ | cinematrix_bus ➔ [14] リモコン ➔ [05]" },
        "EZCinematrixVideoEngineAndLoraStack":       { step: "STEP 5/8 [05]", next: "➔ video_model、黄色 video_clip、video_vae & audio_vae を [06] & [08] へ" },
        "EZCinematrixVideoDirectorAndGuide":         { step: "STEP 6/8 [06]", next: "➔ active_video_model、positive、negative、latent & bus を [07] へ" },
        "EZCinematrixJointAVTemporalSampler":        { step: "STEP 7/8 [07]", next: "➔ MiniPyAV ライブサンプラー！sampled_video_latent & bus を [08] へ" },
        "EZCinematrixCinemaVaultPostAndCombine":     { step: "STEP 8/8 [08]", next: "➔ マスター動画プレイヤー (MP4/MKV + Suno/32kHz音声 + 超解像 + RIFE補間)" },
        "EZCinematrixNeuralAnatomyContinuityDock":   { step: "解剖ドック [09]", next: "➔ 動画連続性ドック: anatomy_dock を [07] & [08] へ配線" },
        "EZCinematrixStudioNoteAndGuide":            { step: "ハンドブック [11]", next: "➔ 対話型ハンドブック & メモノード (cinematrix_bus [10]➔[11]➔[12])" },
        "EZCinematrixSunoMusicVideoStudio":          { step: "SUNO [12]", next: "➔ Suno API & ビート同期スタジオ (cinematrix_bus [11]➔[12]➔[13]➔[01])" },
        "EZCinematrixPipelineSwitchboard":           { step: "リモコン [14]", next: "➔ 高速バイパスリモコン: 画像のみ [03-04] / フルスタジオ / 動画のみ [05-08]" },
        "EZCinematrixRefPackBuilder":                { step: "REFPACK [15]", next: "➔ キャラ/衣装/背景/小物/画風/音声を一括エンコード ➔ models/refpacks/*.safetensors ([13] で読込)" },
        "EZCinematrixSceneCoverageAndAngles":        { step: "アングル [16]", next: "➔ 既存カットからクローズアップ/OTS/40Hz声質変換を生成 (動的VRAM保護) ➔ bus を [06] へ" }
    },
    ES: {
        "EZCinematrixCivitaiController":             { step: "CONTROL [10]", next: "➔ Conecta image_model/lora_spec a [03] | video_model/lora_spec a [05] | bus ➔ [11]" },
        "EZCinematrixOmniReferenceLoader":           { step: "OMNI-REF [13]", next: "➔ Conecta master_composite_image, persona/ropa/fondo y cinematrix_bus a [01]" },
        "EZCinematrixCanvasIngest":                  { step: "PASO 1/8 [01]", next: "➔ Conecta image a [02] y [04] | ancho/alto ➔ [03] y [06] | bus ➔ [02]" },
        "EZCinematrixQwenVLTimelineCompiler":        { step: "PASO 2/8 [02]", next: "➔ Conecta krea2_image_prompt y negativo a [04] | timeline/neg ➔ [06] | bus ➔ [03]" },
        "EZCinematrixImageModelAndLoraSplitter":     { step: "PASO 3/8 [03]", next: "➔ Conecta stage1/stage2_model, image_clip, image_vae y bus a [04]" },
        "EZCinematrixKrea2ThreeStageSampler":        { step: "PASO 4/8 [04]", next: "➔ Conecta keyframe_image a [06] | cinematrix_bus ➔ [14] Switchboard ➔ [05]" },
        "EZCinematrixVideoEngineAndLoraStack":       { step: "PASO 5/8 [05]", next: "➔ Conecta video_model, video_clip amarillo, video_vae y audio_vae a [06] y [08]" },
        "EZCinematrixVideoDirectorAndGuide":         { step: "PASO 6/8 [06]", next: "➔ Conecta active_video_model, positive, negative, latent y bus a [07]" },
        "EZCinematrixJointAVTemporalSampler":        { step: "PASO 7/8 [07]", next: "➔ ¡Sampler en vivo MiniPyAV! Conecta sampled_video_latent y bus a [08]" },
        "EZCinematrixCinemaVaultPostAndCombine":     { step: "PASO 8/8 [08]", next: "➔ REPRODUCTOR MAESTRO (MP4/MKV + Audio Suno/32kHz + Escalado 4x➔2x + RIFE)" },
        "EZCinematrixNeuralAnatomyContinuityDock":   { step: "ANATOMÍA [09]", next: "➔ DOCK DE VIDEO: Conecta anatomy_dock a [07] y [08]" },
        "EZCinematrixStudioNoteAndGuide":            { step: "MANUAL [11]", next: "➔ Manual Interactivo y Notas de Estudio (conecta cinematrix_bus [10]➔[11]➔[12])" },
        "EZCinematrixSunoMusicVideoStudio":          { step: "SUNO [12]", next: "➔ Estudio Suno API y Beat-Sync (conecta cinematrix_bus [11]➔[12]➔[13]➔[01])" },
        "EZCinematrixPipelineSwitchboard":           { step: "CENTRALITA [14]", next: "➔ Control Remoto Bypass: 1 Clic Solo Imagen [03-04] / Estudio Completo / Solo Video [05-08]" },
        "EZCinematrixRefPackBuilder":                { step: "REFPACK [15]", next: "➔ Codifica Personaje/Ropa/Entorno/Objeto/Estilo/Voz una vez ➔ models/refpacks/*.safetensors (Cargar en [13])" },
        "EZCinematrixSceneCoverageAndAngles":        { step: "ÁNGULOS [16]", next: "➔ Genera primeros planos, OTS y redoblaje 40Hz (<Video 1> + Sound Pack) con VRAM dinámica ➔ bus a [06]" }
    },
    DE: {
        "EZCinematrixCivitaiController":             { step: "HUB-STEUERUNG [10]", next: "➔ Verbinde image_model/lora_spec mit [03] | video_model/lora_spec mit [05] | bus ➔ [11]" },
        "EZCinematrixOmniReferenceLoader":           { step: "OMNI-REF [13]", next: "➔ Verbinde master_composite_image, Person/Kleidung/Hintergrund & bus mit [01]" },
        "EZCinematrixCanvasIngest":                  { step: "SCHRITT 1/8 [01]", next: "➔ Verbinde image mit [02] & [04] | Breite/Höhe ➔ [03] & [06] | bus ➔ [02]" },
        "EZCinematrixQwenVLTimelineCompiler":        { step: "SCHRITT 2/8 [02]", next: "➔ Verbinde krea2_image_prompt & Negativ mit [04] | Timeline/Neg ➔ [06] | bus ➔ [03]" },
        "EZCinematrixImageModelAndLoraSplitter":     { step: "SCHRITT 3/8 [03]", next: "➔ Verbinde stage1/stage2_model, image_clip, image_vae & bus mit [04]" },
        "EZCinematrixKrea2ThreeStageSampler":        { step: "SCHRITT 4/8 [04]", next: "➔ Verbinde keyframe_image mit [06] | cinematrix_bus ➔ [14] Switchboard ➔ [05]" },
        "EZCinematrixVideoEngineAndLoraStack":       { step: "SCHRITT 5/8 [05]", next: "➔ Verbinde video_model, gelben video_clip, video_vae & audio_vae mit [06] & [08]" },
        "EZCinematrixVideoDirectorAndGuide":         { step: "SCHRITT 6/8 [06]", next: "➔ Verbinde active_video_model, positive, negative, latent & bus mit [07]" },
        "EZCinematrixJointAVTemporalSampler":        { step: "SCHRITT 7/8 [07]", next: "➔ MiniPyAV Live-Sampler! Verbinde sampled_video_latent & bus mit [08]" },
        "EZCinematrixCinemaVaultPostAndCombine":     { step: "SCHRITT 8/8 [08]", next: "➔ MASTER-VIDEOPLAYER (MP4/MKV + Suno/32kHz Audio + 4x➔2x Upscale + RIFE)" },
        "EZCinematrixNeuralAnatomyContinuityDock":   { step: "ANATOMIE [09]", next: "➔ VIDEO-DOCK: Verbinde anatomy_dock mit [07] & [08]" },
        "EZCinematrixStudioNoteAndGuide":            { step: "HANDBUCH [11]", next: "➔ Interaktives Studio-Handbuch & Notizen (cinematrix_bus [10]➔[11]➔[12])" },
        "EZCinematrixSunoMusicVideoStudio":          { step: "SUNO [12]", next: "➔ Suno API & Beat-Sync-Studio (cinematrix_bus [11]➔[12]➔[13]➔[01])" },
        "EZCinematrixPipelineSwitchboard":           { step: "SCHALTZENTRALE [14]", next: "➔ Schnell-Bypass: 1-Klick Nur Bild [03-04] / Vollstudio / Nur Video [05-08]" },
        "EZCinematrixRefPackBuilder":                { step: "REFPACK [15]", next: "➔ Charakter/Kleidung/Ort/Objekt/Stil/Stimme einmalig kodieren ➔ models/refpacks/*.safetensors (in [13] laden)" },
        "EZCinematrixSceneCoverageAndAngles":        { step: "KAMERAWINKEL [16]", next: "➔ Nahaufnahmen, OTS & 40-Hz Sound-Pack Re-Dub (<Video 1>, dynamisches VRAM) ➔ bus mit [06] verbinden" }
    },
    FR: {
        "EZCinematrixCivitaiController":             { step: "CONTRÔLEUR [10]", next: "➔ Relier image_model/lora_spec à [03] | video_model/lora_spec à [05] | bus ➔ [11]" },
        "EZCinematrixOmniReferenceLoader":           { step: "OMNI-REF [13]", next: "➔ Relier master_composite_image, personne/tenue/décor & cinematrix_bus à [01]" },
        "EZCinematrixCanvasIngest":                  { step: "ÉTAPE 1/8 [01]", next: "➔ Relier image à [02] & [04] | largeur/hauteur ➔ [03] & [06] | bus ➔ [02]" },
        "EZCinematrixQwenVLTimelineCompiler":        { step: "ÉTAPE 2/8 [02]", next: "➔ Relier krea2_image_prompt & négatif à [04] | timeline/nég ➔ [06] | bus ➔ [03]" },
        "EZCinematrixImageModelAndLoraSplitter":     { step: "ÉTAPE 3/8 [03]", next: "➔ Relier stage1/stage2_model, image_clip, image_vae & bus à [04]" },
        "EZCinematrixKrea2ThreeStageSampler":        { step: "ÉTAPE 4/8 [04]", next: "➔ Relier keyframe_image à [06] | cinematrix_bus ➔ [14] Switchboard ➔ [05]" },
        "EZCinematrixVideoEngineAndLoraStack":       { step: "ÉTAPE 5/8 [05]", next: "➔ Relier video_model, video_clip jaune, video_vae & audio_vae à [06] & [08]" },
        "EZCinematrixVideoDirectorAndGuide":         { step: "ÉTAPE 6/8 [06]", next: "➔ Relier active_video_model, positive, negative, latent & bus à [07]" },
        "EZCinematrixJointAVTemporalSampler":        { step: "ÉTAPE 7/8 [07]", next: "➔ MiniPyAV Live-Sampler ! Relier sampled_video_latent & bus à [08] Vault" },
        "EZCinematrixCinemaVaultPostAndCombine":     { step: "ÉTAPE 8/8 [08]", next: "➔ LECTEUR VIDÉO MASTER (MP4/MKV + Audio Suno/32kHz + Upscale 4x➔2x + RIFE)" },
        "EZCinematrixNeuralAnatomyContinuityDock":   { step: "ANATOMIE [09]", next: "➔ DOCK VIDÉO : Relier anatomy_dock à [07] & [08]" },
        "EZCinematrixStudioNoteAndGuide":            { step: "MANUEL [11]", next: "➔ Manuel Studio Interactif & Notes (relier cinematrix_bus [10]➔[11]➔[12])" },
        "EZCinematrixSunoMusicVideoStudio":          { step: "SUNO [12]", next: "➔ Studio Suno API & Beat-Sync (relier cinematrix_bus [11]➔[12]➔[13]➔[01])" },
        "EZCinematrixPipelineSwitchboard":           { step: "STANDARD [14]", next: "➔ Télécommande Bypass : 1-Clic Image Seule [03-04] / Studio Complet / Vidéo Seule [05-08]" },
        "EZCinematrixRefPackBuilder":                { step: "REFPACK [15]", next: "➔ Encoder Personnage/Tenue/Lieu/Objet/Style/Voix une fois ➔ models/refpacks/*.safetensors (Charger dans [13])" },
        "EZCinematrixSceneCoverageAndAngles":        { step: "ANGLES [16]", next: "➔ Générer gros plans, OTS & doublage 40Hz (<Video 1> + Sound Pack, VRAM dynamique) ➔ relier bus à [06]" }
    }
};

export function getLocalizedWiringGuide(baseTypeName) {
    let clean = stripEzEditionSuffix(baseTypeName);
    if (clean === "EZ_13_Cinematrix_Omni_Reference_Loader") clean = "EZCinematrixOmniReferenceLoader";
    const locTbl = (typeof EZ_ACTIVE_LOCALE === "string" && EZ_WIRING_GUIDE_I18N[EZ_ACTIVE_LOCALE]) || null;
    if (locTbl && locTbl[clean]) return locTbl[clean];
    return EZ_WIRING_GUIDE[clean] || EZ_WIRING_GUIDE[baseTypeName] || null;
}

export const EZ_FLOWCHART_BODY_I18N = {
    EN: `
        <div><b style="color:#facc15;">[10] Civitai Controller, Download Manager & Recipe Hub</b> ➔ Wire <code>image_model_spec</code> & <code>image_lora_spec</code> to <b>[03]</b> | <code>video_model_spec</code> & <code>video_lora_spec</code> to <b>[05]</b> | <code>cinematrix_bus</code> ➔ <b>[11]</b></div>
        <div><b style="color:#22d3ee;">[11] Studio Note, How-To & Model Guide</b> ➔ Interactive Studio Handbook (7 languages + Full Web Window) | <code>cinematrix_bus</code> ➔ <b>[12]</b></div>
        <div><b style="color:#f0abfc;">[12] Suno Music Video, Beat-Sync & Whisper ASR Studio</b> ➔ Fetches 48 kHz Stereo Master, runs Whisper ASR & auto-prompts if <b>[02]</b> is empty! Wire <code>cinematrix_bus</code> ➔ <b>[13]</b> (or directly to <b>[01]</b>)</div>
        <div><b style="color:#22d3ee;">[13] Omni-Reference Load Image & Control Studio</b> ➔ Unified 5-Slot Reference Loader (Master/Pose, Face-ID, Clothing, Background + Slot [5] Video Scene). Wire reference outputs & <code>cinematrix_bus</code> ➔ <b>[01]</b></div>
        <div><b style="color:#c084fc;">[14] Pipeline Switchboard & Fast Bypass Remote</b> ➔ 1-Click Image-Only / Video-Only / Full-Studio node group bypass controller</div>
        <div><b style="color:#38bdf8;">[15] Cinematrix RefPack Builder</b> ➔ Encodes Character/Outfit/Location/Item/Style & Voice Audio once into <code>models/refpacks/*.safetensors</code> (+ contact-sheet PNG) loaded directly in <b>[13]</b></div>
        <div><b style="color:#38bdf8;">[16] Scene Coverage & Camera Angles</b> ➔ Slices any shot into Close-Ups, OTS, Hero Angles & 40 Hz Sound Pack Lip-Sync Re-Voicing with Dynamic System VRAM budgeting ➔ Wire <code>cinematrix_bus</code> to <b>[06]</b></div>
        <hr style="border-color:#1e293b;margin:8px 0;"/>
        <div><b style="color:#00f0ff;">[01] Canvas & Ingest</b> ➔ <code>image</code> to <b>[02]</b> (<code>reference_image</code>) & <b>[04]</b> (<code>source_image</code>) | <code>base_width/height</code> to <b>[03]</b> & <b>[06]</b> | <code>cinematrix_bus</code> ➔ <b>[02]</b></div>
        <div><b style="color:#c084fc;">[02] Qwen3-VL Timeline (Auto-Load + Strict SFW Guard)</b> ➔ <code>krea2_image_prompt</code> & <code>adaptive_negative_prompt</code> to <b>[04]</b> | <code>video_timeline_prompt</code> & <code>adaptive_negative_prompt</code> to <b>[06]</b> | <code>cinematrix_bus</code> ➔ <b>[03]</b></div>
        <div><b style="color:#fbbf24;">[03] Image Model & LoRA (Flux / MOSS / SDXL / Anima)</b> ➔ Wire <code>stage1_model</code>, <code>stage2_model</code>, <code>image_clip</code>, <code>image_vae</code> & <code>cinematrix_bus</code> to <b>[04]</b> (orange <code>positive</code>/<code>negative</code> fallback ports stay unconnected!)</div>
        <div><b style="color:#fbbf24;">[04] Multi-Arch Keyframe Sampler (T2I & I2I/Multi-Ref)</b> ➔ Owns Keyframe Preview! Wire <code>keyframe_image</code> to <b>[06]</b> | <code>cinematrix_bus</code> ➔ <b>[14]</b> ➔ <b>[05]</b></div>
        <div><b style="color:#38bdf8;">[09] Neural Anatomy Dock (Video Continuity Dock)</b> ➔ Wire <code>anatomy_dock</code> to <b>[07]</b> & <b>[08]</b></div>
        <hr style="border-color:#1e293b;margin:8px 0;"/>
        <div><b style="color:#34d399;">[05] Video Engine & LoRA (MiniMax H3 / Wan 2.2 / LTXV)</b> ➔ <code>video_model_fl2va/ref2va</code>, <b>yellow <code>video_clip</code></b>, <code>video_vae</code>, <code>audio_vae</code> & <code>cinematrix_bus</code> to <b>[06]</b> (and <code>video_vae/audio_vae</code> to <b>[08]</b>)</div>
        <div><b style="color:#34d399;">[06] Video Director Guide</b> ➔ Syncs <code>master_duration</code> from <b>[02] / [12]</b>! Wire <code>active_video_model</code>, <code>positive</code>, <code>negative</code>, <code>latent_video_audio</code> & <code>cinematrix_bus</code> to <b>[07]</b></div>
        <div><b style="color:#34d399;">[07] Joint AV Temporal Sampler</b> ➔ Owns <b>MiniPyAV Live-Sampler-Preview</b>! Wire <code>sampled_video_latent</code> & <code>cinematrix_bus</code> to <b>[08]</b></div>
        <div><b style="color:#f472b6;">[08] Cinema Vault</b> ➔ Owns <b>🎬 FINAL OUTPUT // MASTER VIDEO PLAYER</b> (muxes 48 kHz Stereo Suno or 32 kHz H3 audio + SeedVR2 / 4x➔2x Supersampling & RIFE IFNet)!</div>
    `,
    SV: `
        <div><b style="color:#facc15;">[10] Civitai Controller, Nedladdningshanterare & Recept-Hub</b> ➔ Koppla <code>image_model_spec</code> & <code>image_lora_spec</code> till <b>[03]</b> | <code>video_model_spec</code> & <code>video_lora_spec</code> till <b>[05]</b> | <code>cinematrix_bus</code> ➔ <b>[11]</b></div>
        <div><b style="color:#22d3ee;">[11] Studio-Anteckningar, How-To & Modellhandbok</b> ➔ Interaktiv Studiohandbok (7 språk + Webbfönster) | <code>cinematrix_bus</code> ➔ <b>[12]</b></div>
        <div><b style="color:#f0abfc;">[12] Suno Musikvideo, Beat-Sync & Whisper ASR-Studio</b> ➔ Hämtar 48 kHz Stereo Master, kör Whisper ASR & bygger MV-prompt till <b>[02]</b>! Koppla <code>cinematrix_bus</code> ➔ <b>[13]</b> (eller direkt till <b>[01]</b>)</div>
        <div><b style="color:#22d3ee;">[13] Omni-Reference 5-Slots Bildladdare & Kontrollstudio</b> ➔ Enhetlig 5-slots referensladdare (Huvudbild/Pose, Person, Kläder, Bakgrund + Slot [5] Referensvideo). Koppla referensutgångar & <code>cinematrix_bus</code> ➔ <b>[01]</b></div>
        <div><b style="color:#c084fc;">[14] Pipeline Switchboard & Snabb-Bypass</b> ➔ 1-Klicks Endast Bild / Endast Video / Full Studio grupp-bypass</div>
        <div><b style="color:#38bdf8;">[15] Cinematrix RefPack-Byggare</b> ➔ Kodar Karaktär/Kläder/Miljö/Objekt/Stil & Röstljud en gång till <code>models/refpacks/*.safetensors</code> (+ kontaktkarta PNG) som laddas direkt i <b>[13]</b></div>
        <div><b style="color:#38bdf8;">[16] Scen-Täckning & Kameravinklar</b> ➔ Gör om en tagning till Närbilder, OTS, Hjältevinklar & 40 Hz Sound Pack Lip-Sync Röstbyte med dynamisk system-VRAM-budget ➔ Koppla <code>cinematrix_bus</code> till <b>[06]</b></div>
        <hr style="border-color:#1e293b;margin:8px 0;"/>
        <div><b style="color:#00f0ff;">[01] Canvas & Aspekt-Ingest</b> ➔ <code>image</code> till <b>[02]</b> (<code>reference_image</code>) & <b>[04]</b> (<code>source_image</code>) | <code>base_width/height</code> till <b>[03]</b> & <b>[06]</b> | <code>cinematrix_bus</code> ➔ <b>[02]</b></div>
        <div><b style="color:#c084fc;">[02] Qwen3-VL Master Tidslinje-Kompilator</b> ➔ <code>krea2_image_prompt</code> & <code>adaptive_negative_prompt</code> till <b>[04]</b> | <code>video_timeline_prompt</code> & <code>adaptive_negative_prompt</code> till <b>[06]</b> | <code>cinematrix_bus</code> ➔ <b>[03]</b></div>
        <div><b style="color:#fbbf24;">[03] Bildmodell & Dual-Stage LoRA (Flux / MOSS / SDXL / Anima)</b> ➔ Koppla <code>stage1_model</code>, <code>stage2_model</code>, <code>image_clip</code>, <code>image_vae</code> & <code>cinematrix_bus</code> till <b>[04]</b> (orangea reservportar lämnas okopplade!)</div>
        <div><b style="color:#fbbf24;">[04] Multi-Arch Keyframe-Sampler</b> ➔ Äger Keyframe-förhandsvisningen! Koppla <code>keyframe_image</code> till <b>[06]</b> | <code>cinematrix_bus</code> ➔ <b>[14]</b> ➔ <b>[05]</b></div>
        <div><b style="color:#38bdf8;">[09] Neural Anatomi- & Pose-Docka</b> ➔ Koppla <code>anatomy_dock</code> till <b>[07]</b> & <b>[08]</b></div>
        <hr style="border-color:#1e293b;margin:8px 0;"/>
        <div><b style="color:#34d399;">[05] Videomodell & LoRA-Stacker (MiniMax H3 / Wan 2.2 / LTXV)</b> ➔ <code>video_model_fl2va/ref2va</code>, <b>gul <code>video_clip</code></b>, <code>video_vae</code>, <code>audio_vae</code> & <code>cinematrix_bus</code> till <b>[06]</b> (samt <code>video_vae/audio_vae</code> till <b>[08]</b>)</div>
        <div><b style="color:#34d399;">[06] Video Director & Multi-Fönster Tidslinje</b> ➔ Synkar <code>master_duration</code> från <b>[02] / [12]</b>! Koppla <code>active_video_model</code>, <code>positive</code>, <code>negative</code>, <code>latent_video_audio</code> & <code>cinematrix_bus</code> till <b>[07]</b></div>
        <div><b style="color:#34d399;">[07] Joint AV Sampler & PRISM-Lås</b> ➔ Äger <b>MiniPyAV Live-Sampler-Preview</b>! Koppla <code>sampled_video_latent</code> & <code>cinematrix_bus</code> till <b>[08]</b></div>
        <div><b style="color:#f472b6;">[08] Cinema Vault</b> ➔ Äger <b>🎬 SLUTPRODUKT // MASTER VIDEO PLAYER</b> (muxar 48 kHz Stereo Suno eller 32 kHz H3-ljud + SeedVR2 / 4x➔2x Upscaling & RIFE IFNet)!</div>
    `,
    ZH: `
        <div><b style="color:#facc15;">[10] Civitai 模型中心、下载管理与预设库</b> ➔ 连接 <code>image_model_spec</code> 与 <code>image_lora_spec</code> 至 <b>[03]</b> | <code>video_model_spec</code> 与 <code>video_lora_spec</code> 至 <b>[05]</b> | <code>cinematrix_bus</code> ➔ <b>[11]</b></div>
        <div><b style="color:#22d3ee;">[11] 工作室笔记、操作指南与模型手册</b> ➔ 交互式 7 语言手册（支持独立大窗口）| <code>cinematrix_bus</code> ➔ <b>[12]</b></div>
        <div><b style="color:#f0abfc;">[12] Suno 音乐视频、节拍同步与 Whisper 工作室</b> ➔ 提取 48 kHz 立体声母带并编译 MV 分镜至 <b>[02]</b> | 连接 <code>cinematrix_bus</code> ➔ <b>[13]</b></div>
        <div><b style="color:#22d3ee;">[13] 五槽全能参考图与控制中心</b> ➔ 5 槽参考加载器（主图/姿态、人物面部、服装、背景 + 槽位 [5] 参考视频）➔ 连接输出与 <code>cinematrix_bus</code> 至 <b>[01]</b></div>
        <div><b style="color:#c084fc;">[14] 流程总控台与快速旁路控制器</b> ➔ 一键切换 仅图像 / 仅视频 / 完整制片流程 节点组旁路</div>
        <div><b style="color:#38bdf8;">[15] 多模态参考包构建器 (RefPack Builder)</b> ➔ 将角色/服装/场景/道具/风格与参考语音一次性编码为 <code>models/refpacks/*.safetensors</code> 并在 <b>[13]</b> 中直接加载</div>
        <div><b style="color:#38bdf8;">[16] 场景多机位覆盖与镜头角度重构</b> ➔ 将任意镜头重构为特写、过肩镜头、英雄视角及 40 Hz 声音包口型换声（动态显存预算）➔ 连接 <code>cinematrix_bus</code> 至 <b>[06]</b></div>
        <hr style="border-color:#1e293b;margin:8px 0;"/>
        <div><b style="color:#00f0ff;">[01] 画布与画幅输入中心</b> ➔ <code>image</code> 连至 <b>[02]</b> 与 <b>[04]</b> | <code>base_width/height</code> 连至 <b>[03]</b> 与 <b>[06]</b> | <code>cinematrix_bus</code> ➔ <b>[02]</b></div>
        <div><b style="color:#c084fc;">[02] Qwen3-VL 主时间轴编译器</b> ➔ <code>krea2_image_prompt</code> 与负面提示词连至 <b>[04]</b> | <code>video_timeline_prompt</code> 与负面提示词连至 <b>[06]</b> | <code>cinematrix_bus</code> ➔ <b>[03]</b></div>
        <div><b style="color:#fbbf24;">[03] 图像主模型与双阶段 LoRA</b> ➔ 连接 <code>stage1_model</code>、<code>stage2_model</code>、<code>image_clip</code>、<code>image_vae</code> 与 <code>cinematrix_bus</code> 至 <b>[04]</b>（橙色备用端口保持不连！）</div>
        <div><b style="color:#fbbf24;">[04] 多架构关键帧采样器</b> ➔ 关键帧预览窗口！连接 <code>keyframe_image</code> 至 <b>[06]</b> | <code>cinematrix_bus</code> ➔ <b>[14]</b> ➔ <b>[05]</b></div>
        <div><b style="color:#38bdf8;">[09] 神经解剖与骨骼姿态扩展坞</b> ➔ 连接 <code>anatomy_dock</code> 至 <b>[07]</b> 与 <b>[08]</b></div>
        <hr style="border-color:#1e293b;margin:8px 0;"/>
        <div><b style="color:#34d399;">[05] 视频主模型与双槽位 LoRA</b> ➔ 连接 <code>video_model</code>、<b>黄色 <code>video_clip</code></b>、<code>video_vae</code>、<code>audio_vae</code> 与 <code>cinematrix_bus</code> 至 <b>[06]</b>（并将 VAE 连至 <b>[08]</b>）</div>
        <div><b style="color:#34d399;">[06] 视频导演与多窗口时间轴调度器</b> ➔ 同步 <b>[02]/[12]</b> 时长！连接模型、正负面条件、潜空间与 <code>cinematrix_bus</code> 至 <b>[07]</b></div>
        <div><b style="color:#34d399;">[07] 音视频联合采样器与 PRISM 锁</b> ➔ <b>MiniPyAV 实时采样监视器</b>！连接 <code>sampled_video_latent</code> 与 <code>cinematrix_bus</code> 至 <b>[08]</b></div>
        <div><b style="color:#f472b6;">[08] 主母带影院库</b> ➔ <b>🎬 最终成片 // 母版视频播放器</b>（混流 48 kHz Suno 或 32 kHz 原生音频 + SeedVR2 / 4x➔2x 超分与 RIFE 插帧）！</div>
    `,
    JA: `
        <div><b style="color:#facc15;">[10] Civitai モデルハブ・DL管理 & レシピ</b> ➔ <code>image_model_spec</code> & <code>image_lora_spec</code> を <b>[03]</b> へ | <code>video_model_spec</code> & <code>video_lora_spec</code> を <b>[05]</b> へ | <code>cinematrix_bus</code> ➔ <b>[11]</b></div>
        <div><b style="color:#22d3ee;">[11] スタジオノート・操作ガイド & ハンドブック</b> ➔ 7言語対応対話型ハンドブック | <code>cinematrix_bus</code> ➔ <b>[12]</b></div>
        <div><b style="color:#f0abfc;">[12] Suno ミュージックビデオ & Whisper ASRスタジオ</b> ➔ 48 kHz ステレオマスター取得 & MVプロンプト生成 ➔ <b>[02]</b> | <code>cinematrix_bus</code> ➔ <b>[13]</b></div>
        <div><b style="color:#22d3ee;">[13] Omni-Reference 5スロット画像ロード & 制御スタジオ</b> ➔ 5スロット統合参照ローダー（メイン/ポーズ、人物、衣装、背景 + スロット [5] 参照動画）➔ <b>[01]</b></div>
        <div><b style="color:#c084fc;">[14] パイプライン・スイッチボード & 高速バイパスリモコン</b> ➔ ワンクリック 画像のみ / 動画のみ / フルスタジオ 一括バイパス</div>
        <div><b style="color:#38bdf8;">[15] マルチモーダル参照パックビルダー (RefPack)</b> ➔ キャラ/衣装/背景/小物/画風と音声を <code>models/refpacks/*.safetensors</code> に一括保存し <b>[13]</b> で直接読込</div>
        <div><b style="color:#38bdf8;">[16] シーンカバレッジ & マルチカメラアングル</b> ➔ 既存ショットをクローズアップ・OTS・ヒーローアングル & 40 Hz サウンドパック口パク声質変換へ展開（動的VRAM予算保護）➔ <code>cinematrix_bus</code> を <b>[06]</b> へ</div>
        <hr style="border-color:#1e293b;margin:8px 0;"/>
        <div><b style="color:#00f0ff;">[01] キャンバス & アスペクト比インジェスト</b> ➔ <code>image</code> を <b>[02]</b> & <b>[04]</b> へ | <code>base_width/height</code> を <b>[03]</b> & <b>[06]</b> へ | <code>cinematrix_bus</code> ➔ <b>[02]</b></div>
        <div><b style="color:#c084fc;">[02] Qwen3-VL マスタータイムラインコンパイラ</b> ➔ <code>krea2_image_prompt</code> & ネガティブを <b>[04]</b> へ | <code>video_timeline_prompt</code> & ネガティブを <b>[06]</b> へ | <code>cinematrix_bus</code> ➔ <b>[03]</b></div>
        <div><b style="color:#fbbf24;">[03] 画像モデル & 2段階LoRA</b> ➔ <code>stage1_model</code>、<code>stage2_model</code>、<code>image_clip</code>、<code>image_vae</code> & <code>cinematrix_bus</code> を <b>[04]</b> へ（オレンジ色の予備ポートは未接続のまま！）</div>
        <div><b style="color:#fbbf24;">[04] マルチアーチ キーフレームサンプラー</b> ➔ キーフレームプレビュー搭載！<code>keyframe_image</code> を <b>[06]</b> へ | <code>cinematrix_bus</code> ➔ <b>[14]</b> ➔ <b>[05]</b></div>
        <div><b style="color:#38bdf8;">[09] ニューラル解剖学 & ポーズドック</b> ➔ <code>anatomy_dock</code> を <b>[07]</b> & <b>[08]</b> へ配線</div>
        <hr style="border-color:#1e293b;margin:8px 0;"/>
        <div><b style="color:#34d399;">[05] 動画モデル & LoRAスタッカー</b> ➔ <code>video_model</code>、<b>黄色 <code>video_clip</code></b>、<code>video_vae</code>、<code>audio_vae</code> & <code>cinematrix_bus</code> を <b>[06]</b> へ（VAEは <b>[08]</b> へも配線）</div>
        <div><b style="color:#34d399;">[06] ビデオディレクター & マルチウィンドウ</b> ➔ <b>[02]/[12]</b> の尺を同期！出力一式と <code>cinematrix_bus</code> を <b>[07]</b> へ</div>
        <div><b style="color:#34d399;">[07] 音声・動画統合サンプラー & PRISMロック</b> ➔ <b>MiniPyAV ライブプレビュー</b>搭載！<code>sampled_video_latent</code> & <code>cinematrix_bus</code> を <b>[08]</b> へ</div>
        <div><b style="color:#f472b6;">[08] シネマボールト</b> ➔ <b>🎬 完成マスター // マスター動画プレイヤー</b>（48 kHz Suno音声または32 kHz H3音声合成 + SeedVR2 / 4x➔2x超解像 & RIFE補間）！</div>
    `,
    ES: `
        <div><b style="color:#facc15;">[10] Controlador Civitai, Gestor de Descargas y Recetas</b> ➔ Conecta <code>image_model_spec</code> e <code>image_lora_spec</code> a <b>[03]</b> | <code>video_model_spec</code> y <code>video_lora_spec</code> a <b>[05]</b> | <code>cinematrix_bus</code> ➔ <b>[11]</b></div>
        <div><b style="color:#22d3ee;">[11] Notas de Estudio, Guía y Manual de Modelos</b> ➔ Manual interactivo en 7 idiomas (con ventana web completa) | <code>cinematrix_bus</code> ➔ <b>[12]</b></div>
        <div><b style="color:#f0abfc;">[12] Estudio de Video Musical Suno, Beat-Sync y Whisper ASR</b> ➔ Obtiene máster estéreo de 48 kHz y compila prompts MV hacia <b>[02]</b> | <code>cinematrix_bus</code> ➔ <b>[13]</b></div>
        <div><b style="color:#22d3ee;">[13] Estudio de Carga de Imagen y Control Omni-Reference (5 Ranuras)</b> ➔ Cargador unificado de 5 ranuras (Principal/Pose, Persona, Ropa, Fondo + Ranura [5] Video) ➔ <b>[01]</b></div>
        <div><b style="color:#c084fc;">[14] Centralita de Pipeline y Control Remoto Bypass</b> ➔ Bypass en 1 clic: Solo Imagen / Solo Video / Estudio Completo</div>
        <div><b style="color:#38bdf8;">[15] Constructor de RefPacks Multimodales</b> ➔ Codifica Personaje/Ropa/Entorno/Objeto/Estilo y Voz en <code>models/refpacks/*.safetensors</code> para cargar en <b>[13]</b></div>
        <div><b style="color:#38bdf8;">[16] Cobertura de Escena y Ángulos de Cámara</b> ➔ Transforma cualquier toma en primeros planos, OTS, ángulos heroicos y redoblaje Lip-Sync de 40 Hz con presupuesto dinámico de VRAM ➔ Conecta <code>cinematrix_bus</code> a <b>[06]</b></div>
        <hr style="border-color:#1e293b;margin:8px 0;"/>
        <div><b style="color:#00f0ff;">[01] Ingesta de Lienzo y Aspecto</b> ➔ <code>image</code> a <b>[02]</b> y <b>[04]</b> | <code>base_width/height</code> a <b>[03]</b> y <b>[06]</b> | <code>cinematrix_bus</code> ➔ <b>[02]</b></div>
        <div><b style="color:#c084fc;">[02] Compilador Maestro de Línea de Tiempo Qwen3-VL</b> ➔ <code>krea2_image_prompt</code> y negativo a <b>[04]</b> | <code>video_timeline_prompt</code> y negativo a <b>[06]</b> | <code>cinematrix_bus</code> ➔ <b>[03]</b></div>
        <div><b style="color:#fbbf24;">[03] Modelo de Imagen y LoRA (Flux / MOSS / SDXL / Anima)</b> ➔ Conecta <code>stage1_model</code>, <code>stage2_model</code>, <code>image_clip</code>, <code>image_vae</code> y <code>cinematrix_bus</code> a <b>[04]</b> (¡puertos naranjas sin conectar!)</div>
        <div><b style="color:#fbbf24;">[04] Muestreador Keyframe Multi-Arch</b> ➔ ¡Vista previa Keyframe! Conecta <code>keyframe_image</code> a <b>[06]</b> | <code>cinematrix_bus</code> ➔ <b>[14]</b> ➔ <b>[05]</b></div>
        <div><b style="color:#38bdf8;">[09] Dock de Anatomía Neural y Pose</b> ➔ Conecta <code>anatomy_dock</code> a <b>[07]</b> y <b>[08]</b></div>
        <hr style="border-color:#1e293b;margin:8px 0;"/>
        <div><b style="color:#34d399;">[05] Motor de Video y LoRA (MiniMax H3 / Wan 2.2 / LTXV)</b> ➔ <code>video_model</code>, <b><code>video_clip</code> amarillo</b>, <code>video_vae</code>, <code>audio_vae</code> y <code>cinematrix_bus</code> a <b>[06]</b> (y VAEs a <b>[08]</b>)</div>
        <div><b style="color:#34d399;">[06] Director de Video y Línea de Tiempo Multi-Ventana</b> ➔ Sincroniza duración desde <b>[02]/[12]</b> y envía modelo, condiciones, latente y bus a <b>[07]</b></div>
        <div><b style="color:#34d399;">[07] Muestreador Conjunto Audio-Video y Bloqueo PRISM</b> ➔ ¡Monitor en vivo <b>MiniPyAV</b>! Conecta <code>sampled_video_latent</code> y <code>cinematrix_bus</code> a <b>[08]</b></div>
        <div><b style="color:#f472b6;">[08] Bóveda de Cine (Cinema Vault)</b> ➔ <b>🎬 SALIDA FINAL // REPRODUCTOR DE VIDEO MAESTRO</b> (audio Suno 48 kHz o H3 32 kHz + SeedVR2 / Escalado 4x➔2x y RIFE)!</div>
    `,
    DE: `
        <div><b style="color:#facc15;">[10] Civitai-Controller, Download-Manager & Rezept-Hub</b> ➔ Verbinde <code>image_model_spec</code> & <code>image_lora_spec</code> mit <b>[03]</b> | <code>video_model_spec</code> & <code>video_lora_spec</code> mit <b>[05]</b> | <code>cinematrix_bus</code> ➔ <b>[11]</b></div>
        <div><b style="color:#22d3ee;">[11] Studio-Notizen, Anleitung & Modell-Handbuch</b> ➔ Interaktives Handbuch in 7 Sprachen (+ Web-Fenster) | <code>cinematrix_bus</code> ➔ <b>[12]</b></div>
        <div><b style="color:#f0abfc;">[12] Suno Musikvideo-, Beat-Sync- & Whisper-ASR-Studio</b> ➔ Lädt 48-kHz-Stereo-Master & erstellt MV-Prompts für <b>[02]</b> | <code>cinematrix_bus</code> ➔ <b>[13]</b></div>
        <div><b style="color:#22d3ee;">[13] Omni-Reference 5-Slot Bildlader & Kontrollstudio</b> ➔ 5-Slot-Referenzlader (Hauptbild/Pose, Person, Kleidung, Hintergrund + Slot [5] Referenzvideo) ➔ <b>[01]</b></div>
        <div><b style="color:#c084fc;">[14] Pipeline-Schaltzentrale & Schnell-Bypass</b> ➔ 1-Klick Gruppen-Bypass: Nur Bild / Nur Video / Vollstudio</div>
        <div><b style="color:#38bdf8;">[15] Multimodaler RefPack-Builder</b> ➔ Kodiert Charakter/Kleidung/Ort/Objekt/Stil & Stimme in <code>models/refpacks/*.safetensors</code> zum Direktladen in <b>[13]</b></div>
        <div><b style="color:#38bdf8;">[16] Szenen-Abdeckung & Kamerawinkel</b> ➔ Verwandelt jede Einstellung in Nahaufnahmen, OTS, Hero-Winkel & 40-Hz-Sound-Pack-Lip-Sync-Neuvertonung mit dynamischem VRAM-Budget ➔ Verbinde <code>cinematrix_bus</code> mit <b>[06]</b></div>
        <hr style="border-color:#1e293b;margin:8px 0;"/>
        <div><b style="color:#00f0ff;">[01] Canvas- & Seitenverhältnis-Ingest</b> ➔ <code>image</code> an <b>[02]</b> & <b>[04]</b> | <code>base_width/height</code> an <b>[03]</b> & <b>[06]</b> | <code>cinematrix_bus</code> ➔ <b>[02]</b></div>
        <div><b style="color:#c084fc;">[02] Qwen3-VL Master-Timeline-Compiler</b> ➔ <code>krea2_image_prompt</code> & Negativ an <b>[04]</b> | <code>video_timeline_prompt</code> & Negativ an <b>[06]</b> | <code>cinematrix_bus</code> ➔ <b>[03]</b></div>
        <div><b style="color:#fbbf24;">[03] Bildmodell & Dual-Stage LoRA (Flux / MOSS / SDXL / Anima)</b> ➔ Verbinde <code>stage1_model</code>, <code>stage2_model</code>, <code>image_clip</code>, <code>image_vae</code> & <code>cinematrix_bus</code> mit <b>[04]</b> (orangene Reserve-Ports frei lassen!)</div>
        <div><b style="color:#fbbf24;">[04] Multi-Arch Keyframe-Sampler</b> ➔ Besitzt die Keyframe-Vorschau! Verbinde <code>keyframe_image</code> mit <b>[06]</b> | <code>cinematrix_bus</code> ➔ <b>[14]</b> ➔ <b>[05]</b></div>
        <div><b style="color:#38bdf8;">[09] Neurales Anatomie- & Pose-Dock</b> ➔ Verbinde <code>anatomy_dock</code> mit <b>[07]</b> & <b>[08]</b></div>
        <hr style="border-color:#1e293b;margin:8px 0;"/>
        <div><b style="color:#34d399;">[05] Videomodell & LoRA-Stacker (MiniMax H3 / Wan 2.2 / LTXV)</b> ➔ <code>video_model</code>, <b>gelben <code>video_clip</code></b>, <code>video_vae</code>, <code>audio_vae</code> & <code>cinematrix_bus</code> mit <b>[06]</b> (und VAEs mit <b>[08]</b>) verbinden</div>
        <div><b style="color:#34d399;">[06] Video-Regisseur & Multi-Fenster-Timeline</b> ➔ Synchronisiert Dauer aus <b>[02]/[12]</b> und sendet Modell, Bedingungen, Latent & Bus an <b>[07]</b></div>
        <div><b style="color:#34d399;">[07] Audio-Video-Sampler & PRISM-Lock</b> ➔ Besitzt den <b>MiniPyAV Live-Monitor</b>! Verbinde <code>sampled_video_latent</code> & <code>cinematrix_bus</code> mit <b>[08]</b></div>
        <div><b style="color:#f472b6;">[08] Cinema Vault</b> ➔ Besitzt den <b>🎬 ENDERGEBNIS // MASTER-VIDEOPLAYER</b> (48 kHz Suno oder 32 kHz H3 Audio + SeedVR2 / 4x➔2x Upscaling & RIFE)!</div>
    `,
    FR: `
        <div><b style="color:#facc15;">[10] Contrôleur Civitai, Téléchargements & Recettes</b> ➔ Reliez <code>image_model_spec</code> & <code>image_lora_spec</code> à <b>[03]</b> | <code>video_model_spec</code> & <code>video_lora_spec</code> à <b>[05]</b> | <code>cinematrix_bus</code> ➔ <b>[11]</b></div>
        <div><b style="color:#22d3ee;">[11] Notes de Studio, Guide & Manuel des Modèles</b> ➔ Manuel interactif en 7 langues (+ fenêtre web) | <code>cinematrix_bus</code> ➔ <b>[12]</b></div>
        <div><b style="color:#f0abfc;">[12] Studio Clip Musical Suno, Beat-Sync & Whisper ASR</b> ➔ Récupère le master stéréo 48 kHz et compile le prompt MV vers <b>[02]</b> | <code>cinematrix_bus</code> ➔ <b>[13]</b></div>
        <div><b style="color:#22d3ee;">[13] Studio Omni-Reference 5 Emplacements & Contrôle</b> ➔ Chargeur 5 slots (Image principale/Pose, Personne, Tenue, Décor + Slot [5] Vidéo) ➔ <b>[01]</b></div>
        <div><b style="color:#c084fc;">[14] Standard Pipeline & Télécommande Bypass</b> ➔ Bypass groupé en 1 clic : Image Seule / Vidéo Seule / Studio Complet</div>
        <div><b style="color:#38bdf8;">[15] Constructeur de RefPacks Multimodaux</b> ➔ Encode Personnage/Tenue/Lieu/Objet/Style & Voix dans <code>models/refpacks/*.safetensors</code> chargeable dans <b>[13]</b></div>
        <div><b style="color:#38bdf8;">[16] Couverture de Scène & Angles de Caméra</b> ➔ Transforme tout plan en gros plans, OTS, angles héroïques & redoublage Lip-Sync 40 Hz avec budget VRAM dynamique ➔ Reliez <code>cinematrix_bus</code> à <b>[06]</b></div>
        <hr style="border-color:#1e293b;margin:8px 0;"/>
        <div><b style="color:#00f0ff;">[01] Canevas & Ratio d’Aspect</b> ➔ <code>image</code> vers <b>[02]</b> & <b>[04]</b> | <code>base_width/height</code> vers <b>[03]</b> & <b>[06]</b> | <code>cinematrix_bus</code> ➔ <b>[02]</b></div>
        <div><b style="color:#c084fc;">[02] Compilateur Master Timeline Qwen3-VL</b> ➔ <code>krea2_image_prompt</code> & négatif vers <b>[04]</b> | <code>video_timeline_prompt</code> & négatif vers <b>[06]</b> | <code>cinematrix_bus</code> ➔ <b>[03]</b></div>
        <div><b style="color:#fbbf24;">[03] Modèle Image & LoRA (Flux / MOSS / SDXL / Anima)</b> ➔ Reliez <code>stage1_model</code>, <code>stage2_model</code>, <code>image_clip</code>, <code>image_vae</code> & <code>cinematrix_bus</code> à <b>[04]</b> (ports orange non connectés !)</div>
        <div><b style="color:#fbbf24;">[04] Échantillonneur Keyframe Multi-Arch</b> ➔ Aperçu Keyframe intégré ! Reliez <code>keyframe_image</code> à <b>[06]</b> | <code>cinematrix_bus</code> ➔ <b>[14]</b> ➔ <b>[05]</b></div>
        <div><b style="color:#38bdf8;">[09] Dock d’Anatomie Neurale & Pose</b> ➔ Reliez <code>anatomy_dock</code> à <b>[07]</b> & <b>[08]</b></div>
        <hr style="border-color:#1e293b;margin:8px 0;"/>
        <div><b style="color:#34d399;">[05] Moteur Vidéo & LoRA (MiniMax H3 / Wan 2.2 / LTXV)</b> ➔ <code>video_model</code>, <b><code>video_clip</code> jaune</b>, <code>video_vae</code>, <code>audio_vae</code> & <code>cinematrix_bus</code> vers <b>[06]</b> (et VAEs vers <b>[08]</b>)</div>
        <div><b style="color:#34d399;">[06] Réalisateur Vidéo & Timeline Multi-Fenêtres</b> ➔ Synchronise la durée depuis <b>[02]/[12]</b> et envoie modèle, conditions, latent & bus vers <b>[07]</b></div>
        <div><b style="color:#34d399;">[07] Échantillonneur Audio-Vidéo & Verrou PRISM</b> ➔ Moniteur live <b>MiniPyAV</b> ! Reliez <code>sampled_video_latent</code> & <code>cinematrix_bus</code> à <b>[08]</b></div>
        <div><b style="color:#f472b6;">[08] Cinema Vault</b> ➔ <b>🎬 RENDU FINAL // LECTEUR VIDÉO MASTER</b> (audio Suno 48 kHz ou H3 32 kHz + SeedVR2 / Upscale 4x➔2x & RIFE) !</div>
    `
};

export const EZ_FLOWCHART_AUTOWIRE_BTN_I18N = {
    EN: "⚡ 1-Click Auto-Build & Wire",
    SV: "⚡ 1-Klick Auto-Koppla Hela Flödet",
    ZH: "⚡ 一键自动创建并连线",
    JA: "⚡ ワンクリック全自動構築・配線",
    ES: "⚡ Auto-Crear y Conectar (1-Clic)",
    DE: "⚡ 1-Klick Auto-Aufbau & Verkabelung",
    FR: "⚡ Auto-Créer & Câbler (1-Clic)"
};

export function showEzFlowchartModal() {
    const old = document.getElementById("ez-cinematrix-flowchart-modal");
    if (old) old.remove();
    const modal = document.createElement("div");
    modal.id = "ez-cinematrix-flowchart-modal";
    modal.style.cssText = "position:fixed;inset:0;background:rgba(5,6,10,0.86);z-index:99999;display:flex;align-items:center;justify-content:center;font-family:monospace;color:#e2e8f0;";
    const flowBody = EZ_FLOWCHART_BODY_I18N[EZ_ACTIVE_LOCALE] || EZ_FLOWCHART_BODY_I18N.EN;
    const autoWireLbl = EZ_FLOWCHART_AUTOWIRE_BTN_I18N[EZ_ACTIVE_LOCALE] || EZ_FLOWCHART_AUTOWIRE_BTN_I18N.EN;
    modal.innerHTML = `<div style="background:#0c0d12;border:2px solid #00f0ff;border-radius:10px;padding:20px;max-width:960px;width:95%;box-shadow:0 0 35px rgba(0,240,255,0.25);">
      <div style="display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid #1e293b;padding-bottom:10px;margin-bottom:12px;gap:8px;">
        <span style="color:#00f0ff;font-size:15px;font-weight:bold;">${ezTr("flowchart.title", "🗺️ EZ CINEMATRIX CORE — WIRING GUIDE & FLOWCHART")} ([01] ➔ [16])</span>
        <div style="display:flex;gap:8px;align-items:center;">
          <button id="ez-autowire-flow-btn" style="background:#0284c7;color:#fff;border:none;border-radius:4px;padding:4px 10px;cursor:pointer;font-weight:bold;">${autoWireLbl}</button>
          <button id="ez-close-flow-btn" style="background:#ef4444;color:#fff;border:none;border-radius:4px;padding:4px 10px;cursor:pointer;font-weight:bold;">${ezTr("hub.modal.close", "✕ CLOSE")}</button>
        </div>
      </div>
      <div style="font-size:12px;line-height:1.65;background:#13151a;padding:12px;border-radius:6px;border:1px solid #334155;">
        ${flowBody}
      </div>
    </div>`;
    document.body.appendChild(modal);
    const awBtn = document.getElementById("ez-autowire-flow-btn");
    if (awBtn) {
        awBtn.onclick = () => {
            autoBuildAndWireCinematrixSuite(null);
            modal.remove();
        };
    }
    document.getElementById("ez-close-flow-btn").onclick = () => modal.remove();
    modal.onclick = (e) => { if (e.target === modal) modal.remove(); };
}

export function findEzInputSlotIndex(node, inName) {
    if (!node) return -1;
    if (Array.isArray(node.inputs)) {
        const directIdx = node.inputs.findIndex(
            inp => inp && (inp.name === inName || (inp.widget && inp.widget.name === inName))
        );
        if (directIdx !== -1) return directIdx;
    }
    if (typeof node.findInputSlot === "function") {
        try {
            const idx = node.findInputSlot(inName);
            if (typeof idx === "number" && idx >= 0) return idx;
        } catch (e) {}
    }
    return -1;
}

export function findEzOutputSlotIndex(node, outName) {
    if (!node) return -1;
    if (Array.isArray(node.outputs)) {
        const directIdx = node.outputs.findIndex(out => out && out.name === outName);
        if (directIdx !== -1) return directIdx;
    }
    if (typeof node.findOutputSlot === "function") {
        try {
            const idx = node.findOutputSlot(outName);
            if (typeof idx === "number" && idx >= 0) return idx;
        } catch (e) {}
    }
    return -1;
}

export function ensureEzNodeInputSlot(node, inName, fallbackType = "*") {
    if (!node) return -1;
    let idx = findEzInputSlotIndex(node, inName);
    if (idx !== -1) return idx;
    if (Array.isArray(node.widgets)) {
        const w = node.widgets.find(x => x && x.name === inName);
        if (w) {
            if (typeof node.convertWidgetToInput === "function") {
                try {
                    node.convertWidgetToInput(w);
                    idx = findEzInputSlotIndex(node, inName);
                    if (idx !== -1) return idx;
                } catch (e) {}
            }
            if (typeof node.addInput === "function") {
                try {
                    node.addInput(inName, fallbackType, { widget: { name: inName } });
                } catch (e) {
                    try { node.addInput(inName, fallbackType); } catch (e2) {}
                }
                idx = findEzInputSlotIndex(node, inName);
            }
        }
    }
    return idx;
}

export function connectEzNodesSafe(srcNode, outName, dstNode, inName) {
    if (!srcNode || !dstNode) return false;
    const oIdx = findEzOutputSlotIndex(srcNode, outName);
    if (oIdx === -1) return false;
    const outType = (Array.isArray(srcNode.outputs) && srcNode.outputs[oIdx] && srcNode.outputs[oIdx].type)
        ? srcNode.outputs[oIdx].type
        : "*";
    const iIdx = ensureEzNodeInputSlot(dstNode, inName, outType);
    if (iIdx === -1 || typeof srcNode.connect !== "function") return false;
    try {
        srcNode.connect(oIdx, dstNode, iIdx);
        return true;
    } catch (e) {
        console.warn(`[EZ AutoBuild] Wire failed ${outName} -> ${inName}:`, e);
        return false;
    }
}

export function detectDefaultInstalledEzEdition(graph) {
    const gNodes = getEzGraphNodesList(graph);
    const firstEz = gNodes.find(n => n && getEzNodeRawType(n).startsWith("EZ"));
    if (firstEz) return detectEzNodeEdition(firstEz);
    const regKeys = [
        ...Object.keys((typeof EZ_NODE_DATA_REGISTRY !== "undefined" && EZ_NODE_DATA_REGISTRY) || {}),
        ...Object.keys(EZ_NODE_CTORS || {})
    ];
    if (regKeys.some(k => detectEzNodeEdition(k) === "PRO")) return "PRO";
    if (regKeys.some(k => detectEzNodeEdition(k) === "FREEMIUM")) return "FREEMIUM";
    return "PRO";
}


export function ensureEz01CanvasIngestReferenceMode(sourceNode, opts = {}) {
    if (!opts || opts.explicitUserAction !== true) return false;
    if (isEzGraphRestoring(sourceNode)) return false;
    const graph = (sourceNode && sourceNode.graph) || (app && app.canvas && app.canvas.graph) || (app && app.graph);
    if (!graph) return false;
    const gNodes = getEzGraphNodesList(graph);
    const srcEd = isEzGraphNodeLike(sourceNode) ? detectEzNodeEdition(sourceNode) : detectDefaultInstalledEzEdition(graph);
    const isIngest = (n) => {
        if (!n) return false;
        const b = stripEzEditionSuffix(getEzNodeRawType(n));
        return b === "EZCinematrixCanvasIngest" || b === "EZCinematrixStudioIngestAndCanvas";
    };
    const ez01 = gNodes.find(n => isIngest(n) && detectEzNodeEdition(n) === srcEd) || gNodes.find(isIngest);
    if (!ez01 || !Array.isArray(ez01.widgets)) return false;
    if (isEzGraphRestoring(ez01)) return false;
    const wGen = ez01.widgets.find(x => x && x.name === "generation_mode");
    if (!wGen) return false;
    const curVal = String(wGen.value || "").trim();
    if (!curVal || curVal.toUpperCase().startsWith("T2I")) {
        const optsList = (wGen.options && Array.isArray(wGen.options.values)) ? wGen.options.values : [];
        const i2iOpt = optsList.find(v => String(v).toUpperCase().startsWith("I2I")) || "I2I / I2V (Use Source Image)";
        wGen.value = i2iOpt;
        ez01.properties = ez01.properties || {};
        ez01.properties._ez_widget_map = ez01.properties._ez_widget_map || {};
        ez01.properties._ez_widget_map.generation_mode = i2iOpt;
        ez01.widgets_values = ez01.widgets.filter(isSerializableEzWidget).map(x => x.value);
        if (typeof wGen.callback === "function") {
            try { wGen.callback(i2iOpt, app && app.canvas, ez01); } catch (e) {}
        }
        if (typeof ez01._ezRefreshCanvasIngestPreview === "function") {
            try { ez01._ezRefreshCanvasIngestPreview(); } catch (e) {}
        }
        if (typeof graph.setDirtyCanvas === "function") graph.setDirtyCanvas(true, true);
        return true;
    }
    return false;
}

export function syncEz13RefPackFileFromEz15(refNode) {
    if (!refNode) return;
    const graph = refNode.graph || (app && app.canvas && app.canvas.graph) || (app && app.graph);
    if (!graph) return;
    const gNodes = getEzGraphNodesList(graph);
    const packNameW = Array.isArray(refNode.widgets) ? refNode.widgets.find(w => w && w.name === "pack_name") : null;
    const bexExtW = Array.isArray(refNode.widgets) ? refNode.widgets.find(w => w && w.name === "bexplains_references_ext") : null;
    const rawStem = String((packNameW && packNameW.value) || "my_character_pack").trim().replace(/\.references\.safetensors$/i, "").replace(/\.safetensors$/i, "").replace(/[^a-zA-Z0-9_\-\.]+/g, "_").replace(/^[._\-]+|[._\-]+$/g, "");
    if (!rawStem) return;
    const targetPackFile = rawStem + ((bexExtW && bexExtW.value) ? ".references.safetensors" : ".safetensors");
    const myEd = detectEzNodeEdition(refNode);
    const ez13 = gNodes.find(n => n && stripEzEditionSuffix(getEzNodeRawType(n)) === "EZCinematrixOmniReferenceLoader" && detectEzNodeEdition(n) === myEd)
        || gNodes.find(n => n && stripEzEditionSuffix(getEzNodeRawType(n)) === "EZCinematrixOmniReferenceLoader");
    if (ez13 && Array.isArray(ez13.widgets)) {
        const rpFileW = ez13.widgets.find(w => w && w.name === "h3_refpack_file");
        if (rpFileW) {
            if (rpFileW.options && Array.isArray(rpFileW.options.values) && !rpFileW.options.values.includes(targetPackFile)) {
                rpFileW.options.values.push(targetPackFile);
            }
            if (!rpFileW.value || String(rpFileW.value).toLowerCase() === "none") {
                rpFileW.value = targetPackFile;
                if (typeof rpFileW.callback === "function") {
                    try { rpFileW.callback(targetPackFile, app && app.canvas, ez13); } catch (e) {}
                }
            }
        }
    }
}

export function autoBuildStandaloneRefPackRig(refNode) {
    const validRef = isEzGraphNodeLike(refNode) ? refNode : null;
    const graph = (validRef && validRef.graph) || (app && app.canvas && app.canvas.graph) || (app && app.graph);
    if (!graph) return;
    let targetRef = validRef;
    const targetEdition = validRef ? detectEzNodeEdition(validRef) : detectDefaultInstalledEzEdition(graph);
    const gNodes = getEzGraphNodesList(graph);
    if (!targetRef || stripEzEditionSuffix(getEzNodeRawType(targetRef)) !== "EZCinematrixRefPackBuilder") {
        targetRef = gNodes.find(n => n && stripEzEditionSuffix(getEzNodeRawType(n)) === "EZCinematrixRefPackBuilder") || null;
    }
    if (!targetRef) {
        const refType = resolveEditionNodeType("EZCinematrixRefPackBuilder", targetEdition);
        targetRef = createEzNodeInstance(refType);
        if (!targetRef) return;
        const gm = (app && app.canvas && Array.isArray(app.canvas.graph_mouse)) ? app.canvas.graph_mouse : [420, 320];
        targetRef.pos = [Math.round(gm[0]), Math.round(gm[1])];
        graph.add(targetRef);
    }
    targetRef.mode = 0; // Ensure active when explicitly building a RefPack rig
    const rx = (targetRef.pos && typeof targetRef.pos[0] === "number") ? targetRef.pos[0] : 420;
    const ry = (targetRef.pos && typeof targetRef.pos[1] === "number") ? targetRef.pos[1] : 320;

    // 1. Wire VAE (reuse EZ [05] if present on canvas, otherwise reuse/spawn standard VAELoader)
    const vaeIdx = findEzInputSlotIndex(targetRef, "vae");
    const vaeAlreadyLinked = Boolean(vaeIdx !== -1 && targetRef.inputs && targetRef.inputs[vaeIdx] && targetRef.inputs[vaeIdx].link != null);
    if (!vaeAlreadyLinked) {
        const ez05 = gNodes.find(n => n && stripEzEditionSuffix(getEzNodeRawType(n)) === "EZCinematrixVideoEngineAndLoraStack");
        if (ez05) {
            connectEzNodesSafe(ez05, "video_vae", targetRef, "vae");
            connectEzNodesSafe(ez05, "audio_vae", targetRef, "audio_vae");
        } else {
            const vaeLoader = createEzNodeInstance("VAELoader");
            if (vaeLoader) {
                vaeLoader.pos = [rx - 420, ry - 20];
                graph.add(vaeLoader);
                connectEzNodesSafe(vaeLoader, "VAE", targetRef, "vae");
            }
        }
    }

    // 2. Spawn LoadImage nodes for unconnected core reference slots (character_1, outfit, location)
    const refSlots = [
        ["character_1", "👤 Character 1 (RefPack)", 130],
        ["outfit", "👗 Outfit / Garment (RefPack)", 490],
        ["location", "🌆 Location / Set (RefPack)", 850]
    ];
    for (const [slotName, slotTitle, dy] of refSlots) {
        const sIdx = findEzInputSlotIndex(targetRef, slotName);
        const curLinkId = (sIdx !== -1 && targetRef.inputs && targetRef.inputs[sIdx]) ? targetRef.inputs[sIdx].link : null;
        let hasExternalLoaderLink = false;
        if (curLinkId != null) {
            const lObj = graph.links && graph.links[curLinkId];
            const origNode = (lObj && lObj.origin_id != null && typeof graph.getNodeById === "function") ? graph.getNodeById(lObj.origin_id) : null;
            const origBase = origNode ? stripEzEditionSuffix(getEzNodeRawType(origNode)) : "";
            if (origBase !== "EZCinematrixKrea2ThreeStageSampler") {
                hasExternalLoaderLink = true;
            }
        }
        if (!hasExternalLoaderLink) {
            const existingLoader = getEzGraphNodesList(graph).find(
                n => n && getEzNodeRawType(n) === "LoadImage" && String(n.title || "").trim() === slotTitle
            );
            const imgLoader = existingLoader || createEzNodeInstance("LoadImage");
            if (imgLoader) {
                if (!existingLoader) {
                    imgLoader.title = slotTitle;
                    imgLoader.pos = [rx - 420, ry + dy];
                    graph.add(imgLoader);
                }
                if (curLinkId != null && typeof targetRef.disconnectInput === "function") {
                    try { targetRef.disconnectInput(sIdx); } catch (e) {}
                }
                connectEzNodesSafe(imgLoader, "IMAGE", targetRef, slotName);
            }
        }
    }

    // 3. Auto-sync EZ [13] h3_refpack_file widget to EZ [15] pack_name & unlock EZ [01] into I2I / I2V reference mode
    syncEz13RefPackFileFromEz15(targetRef);
    ensureEz01CanvasIngestReferenceMode(targetRef, { explicitUserAction: true });

    if (typeof graph.afterChange === "function") {
        try { graph.afterChange(); } catch (e) {}
    }
    if (typeof graph.setDirtyCanvas === "function") graph.setDirtyCanvas(true, true);
    if (app && app.canvas && typeof app.canvas.setDirty === "function") app.canvas.setDirty(true, true);
}

export function getEzHostRoot() {
    if (typeof window !== "undefined" && window) return window;
    if (typeof globalThis !== "undefined" && globalThis) return globalThis;
    return {};
}

export function getEzExtraSuiteAutoWirePlugins() {
    const host = getEzHostRoot();
    if (!Array.isArray(host.__EZ_EXTRA_SUITE_AUTOWIRE_PLUGINS__)) {
        host.__EZ_EXTRA_SUITE_AUTOWIRE_PLUGINS__ = [];
    }
    return host.__EZ_EXTRA_SUITE_AUTOWIRE_PLUGINS__;
}

export function isEzInputSlotLinked(node, inName) {
    if (!node) return false;
    const idx = findEzInputSlotIndex(node, inName);
    return Boolean(idx !== -1 && Array.isArray(node.inputs) && node.inputs[idx] && node.inputs[idx].link != null);
}

export function autoBuildSceneCoverageRig(covNode) {
    const validCov = isEzGraphNodeLike(covNode) ? covNode : null;
    const graph = (validCov && validCov.graph) || (app && app.canvas && app.canvas.graph) || (app && app.graph);
    if (!graph) return;
    let targetCov = validCov;
    const targetEdition = validCov ? detectEzNodeEdition(validCov) : detectDefaultInstalledEzEdition(graph);
    const gNodes = getEzGraphNodesList(graph);
    if (!targetCov || stripEzEditionSuffix(getEzNodeRawType(targetCov)) !== "EZCinematrixSceneCoverageAndAngles") {
        targetCov = gNodes.find(
            n => n && stripEzEditionSuffix(getEzNodeRawType(n)) === "EZCinematrixSceneCoverageAndAngles" && detectEzNodeEdition(n) === targetEdition
        ) || gNodes.find(
            n => n && stripEzEditionSuffix(getEzNodeRawType(n)) === "EZCinematrixSceneCoverageAndAngles"
        ) || null;
    }
    if (!targetCov) {
        const covType = resolveEditionNodeType("EZCinematrixSceneCoverageAndAngles", targetEdition);
        targetCov = createEzNodeInstance(covType);
        if (!targetCov) return;
        const gm = (app && app.canvas && Array.isArray(app.canvas.graph_mouse)) ? app.canvas.graph_mouse : [1560, 260];
        targetCov.pos = [Math.round(gm[0]), Math.round(gm[1])];
        graph.add(targetCov);
    }
    targetCov.mode = 0; // Activate Scene Coverage [16] when explicitly wiring its rig
    const cx = (targetCov.pos && typeof targetCov.pos[0] === "number") ? targetCov.pos[0] : 1560;
    const cy = (targetCov.pos && typeof targetCov.pos[1] === "number") ? targetCov.pos[1] : 260;

    const ensureEzPeer = (baseCls, px, py) => {
        const live = getEzGraphNodesList(graph);
        let peer = live.find(
            n => n && stripEzEditionSuffix(getEzNodeRawType(n)) === baseCls && detectEzNodeEdition(n) === targetEdition
        ) || live.find(
            n => n && stripEzEditionSuffix(getEzNodeRawType(n)) === baseCls
        ) || null;
        if (!peer) {
            const peerType = resolveEditionNodeType(baseCls, targetEdition);
            peer = createEzNodeInstance(peerType);
            if (peer) {
                peer.pos = [px, py];
                graph.add(peer);
            }
        }
        if (peer && peer.mode === 4) peer.mode = 0;
        return peer;
    };

    const ez05 = ensureEzPeer("EZCinematrixVideoEngineAndLoraStack", cx - 560, cy + 360);
    const ez06 = ensureEzPeer("EZCinematrixVideoDirectorAndGuide", cx + 560, cy);
    const ez07 = ensureEzPeer("EZCinematrixJointAVTemporalSampler", cx + 1120, cy);
    const ez08 = ensureEzPeer("EZCinematrixCinemaVaultPostAndCombine", cx + 1680, cy);

    // 1. Ensure required source_video_frames input on EZ [16] is connected
    if (!isEzInputSlotLinked(targetCov, "source_video_frames")) {
        const live = getEzGraphNodesList(graph);
        const ez04 = live.find(n => n && stripEzEditionSuffix(getEzNodeRawType(n)) === "EZCinematrixKrea2ThreeStageSampler" && n.mode !== 4);
        const ez01 = live.find(n => n && stripEzEditionSuffix(getEzNodeRawType(n)) === "EZCinematrixCanvasIngest" && n.mode !== 4);
        if (ez04) {
            connectEzNodesSafe(ez04, "keyframe_image", targetCov, "source_video_frames");
        } else if (ez01) {
            connectEzNodesSafe(ez01, "image", targetCov, "source_video_frames");
        } else {
            const imgLoader = createEzNodeInstance("LoadImage");
            if (imgLoader) {
                imgLoader.title = "🎞️ Source Shot / Frames for Coverage [16]";
                imgLoader.pos = [cx - 560, cy - 120];
                graph.add(imgLoader);
                connectEzNodesSafe(imgLoader, "IMAGE", targetCov, "source_video_frames");
            }
        }
    }

    // 2. Opportunistically wire Suno [12] audio & Omni-Ref [13] character identity if present on canvas
    const liveAfter = getEzGraphNodesList(graph);
    const ez12 = liveAfter.find(n => n && stripEzEditionSuffix(getEzNodeRawType(n)) === "EZCinematrixSunoMusicVideoStudio");
    if (ez12 && !isEzInputSlotLinked(targetCov, "source_video_audio")) {
        connectEzNodesSafe(ez12, "suno_audio", targetCov, "source_video_audio");
    }
    const ez13 = liveAfter.find(n => n && stripEzEditionSuffix(getEzNodeRawType(n)) === "EZCinematrixOmniReferenceLoader");
    if (ez13 && !isEzInputSlotLinked(targetCov, "character_ref_1")) {
        connectEzNodesSafe(ez13, "person_reactor_image", targetCov, "character_ref_1");
    }

    // 3. Wire Video Engine [05] -> Scene Coverage [16] -> Video Director [06] -> Sampler [07] -> Vault [08]
    if (ez05) {
        connectEzNodesSafe(ez05, "video_clip", targetCov, "video_clip");
        connectEzNodesSafe(ez05, "video_vae", targetCov, "video_vae");
        connectEzNodesSafe(ez05, "audio_vae", targetCov, "audio_vae");
        if (!isEzInputSlotLinked(targetCov, "cinematrix_bus")) {
            connectEzNodesSafe(ez05, "cinematrix_bus", targetCov, "cinematrix_bus");
        }
    }
    if (ez05 && ez06) {
        connectEzNodesSafe(ez05, "video_model_fl2va", ez06, "video_model_fl2va");
        connectEzNodesSafe(ez05, "video_model_ref2va", ez06, "video_model_ref2va");
        connectEzNodesSafe(ez05, "video_clip", ez06, "video_clip");
        connectEzNodesSafe(ez05, "video_vae", ez06, "video_vae");
        connectEzNodesSafe(ez05, "audio_vae", ez06, "audio_vae");
    }
    if (ez06) {
        connectEzNodesSafe(targetCov, "budgeted_ref_video", ez06, "reference_motion_video");
        connectEzNodesSafe(targetCov, "reference_or_soundpack_audio", ez06, "reference_video_audio");
        connectEzNodesSafe(targetCov, "coverage_camera_prompt", ez06, "timeline_prompt");
        connectEzNodesSafe(targetCov, "cinematrix_bus", ez06, "cinematrix_bus");
        if (Array.isArray(ez06.widgets)) {
            const wProd = ez06.widgets.find(w => w && w.name === "production_mode");
            if (wProd) {
                const vals = (wProd.options && Array.isArray(wProd.options.values)) ? wProd.options.values : [];
                const refOpt = vals.find(v => /^REF2VA\b/i.test(String(v)));
                if (refOpt) wProd.value = refOpt;
            }
        }
    }
    if (ez06 && ez07) {
        connectEzNodesSafe(ez06, "active_video_model", ez07, "active_video_model");
        connectEzNodesSafe(ez06, "positive", ez07, "positive");
        connectEzNodesSafe(ez06, "negative", ez07, "negative");
        connectEzNodesSafe(ez06, "latent_video_audio", ez07, "latent_video_audio");
        connectEzNodesSafe(ez06, "cinematrix_bus", ez07, "cinematrix_bus");
    }
    if (ez07 && ez08) {
        connectEzNodesSafe(ez07, "sampled_video_latent", ez08, "sampled_video_latent");
        connectEzNodesSafe(ez07, "cinematrix_bus", ez08, "cinematrix_bus");
    }
    if (ez05 && ez08) {
        connectEzNodesSafe(ez05, "video_vae", ez08, "video_vae");
        connectEzNodesSafe(ez05, "audio_vae", ez08, "audio_vae");
    }
    if (typeof graph.afterChange === "function") {
        try { graph.afterChange(); } catch (e) {}
    }
    if (typeof graph.setDirtyCanvas === "function") graph.setDirtyCanvas(true, true);
    if (app && app.canvas && typeof app.canvas.setDirty === "function") app.canvas.setDirty(true, true);
}

export function autoBuildAndWireCinematrixSuite(triggerNode = null) {
    const validTrigger = isEzGraphNodeLike(triggerNode) ? triggerNode : null;
    const graph = (validTrigger && validTrigger.graph) || (app && app.canvas && app.canvas.graph) || (app && app.graph);
    if (!graph) return;
    let targetEdition = detectDefaultInstalledEzEdition(graph);
    if (validTrigger) {
        targetEdition = detectEzNodeEdition(validTrigger);
    } else if (app && app.canvas && app.canvas.selected_nodes && typeof app.canvas.selected_nodes === "object") {
        const selList = Object.values(app.canvas.selected_nodes).filter(Boolean);
        const selEz = selList.find(n => getEzNodeRawType(n).startsWith("EZ"));
        if (selEz) targetEdition = detectEzNodeEdition(selEz);
    }
    const order = [
        ["EZCinematrixCivitaiController", 60, -20],
        ["EZCinematrixStudioNoteAndGuide", 1560, -20],
        ["EZCinematrixSceneCoverageAndAngles", 2100, -20],
        ["EZCinematrixSunoMusicVideoStudio", 2640, -20],
        ["EZCinematrixRefPackBuilder", -1040, 740],
        ["EZCinematrixOmniReferenceLoader", -480, 740],
        ["EZCinematrixCanvasIngest", 60, 740],
        ["EZCinematrixQwenVLTimelineCompiler", 540, 740],
        ["EZCinematrixImageModelAndLoraSplitter", 1040, 740],
        ["EZCinematrixKrea2ThreeStageSampler", 1560, 740],
        ["EZCinematrixPipelineSwitchboard", 1560, 1480],
        ["EZCinematrixNeuralAnatomyContinuityDock", 1560, 2040],
        ["EZCinematrixVideoEngineAndLoraStack", 2100, 740],
        ["EZCinematrixVideoDirectorAndGuide", 2620, 740],
        ["EZCinematrixJointAVTemporalSampler", 3160, 740],
        ["EZCinematrixCinemaVaultPostAndCombine", 3720, 740]
    ];

    const extraPlugins = getEzExtraSuiteAutoWirePlugins();
    for (const plugin of extraPlugins) {
        if (plugin && typeof plugin.extendOrder === "function") {
            try {
                plugin.extendOrder({
                    order,
                    targetEdition,
                    triggerNode: validTrigger,
                    graph,
                    resolveEditionNodeType
                });
            } catch (e) {
                console.warn("[EZ AutoBuild] Plugin extendOrder error:", e);
            }
        }
    }

    // Compute layout offset so new nodes materialize cleanly around triggerNode or current mouse/viewport
    let offsetX = 0;
    let offsetY = 0;
    const initialNodes = getEzGraphNodesList(graph);
    const preExistingActive = new Set(
        initialNodes
            .filter(n => n && n.mode === 0)
            .map(n => stripEzEditionSuffix(getEzNodeRawType(n)))
    );
    const trigBaseCls = validTrigger ? stripEzEditionSuffix(getEzNodeRawType(validTrigger)) : "";
    if (validTrigger && validTrigger.pos && typeof validTrigger.pos[0] === "number" && typeof validTrigger.pos[1] === "number") {
        const trigSpec = order.find(([c]) => c === trigBaseCls);
        if (trigSpec) {
            offsetX = Math.round(validTrigger.pos[0] - trigSpec[1]);
            offsetY = Math.round(validTrigger.pos[1] - trigSpec[2]);
        }
    } else {
        const existingAnchor = initialNodes.find(n => {
            if (!n || !n.pos) return false;
            const c = stripEzEditionSuffix(getEzNodeRawType(n));
            return order.some(([oc]) => oc === c) && detectEzNodeEdition(n) === targetEdition;
        });
        if (existingAnchor && typeof existingAnchor.pos[0] === "number" && typeof existingAnchor.pos[1] === "number") {
            const ancCls = stripEzEditionSuffix(getEzNodeRawType(existingAnchor));
            const ancSpec = order.find(([c]) => c === ancCls);
            if (ancSpec) {
                offsetX = Math.round(existingAnchor.pos[0] - ancSpec[1]);
                offsetY = Math.round(existingAnchor.pos[1] - ancSpec[2]);
            }
        } else if (app && app.canvas && Array.isArray(app.canvas.graph_mouse) && Number.isFinite(app.canvas.graph_mouse[0])) {
            offsetX = Math.round(app.canvas.graph_mouse[0] - 60);
            offsetY = Math.round(app.canvas.graph_mouse[1] - 740);
        }
    }

    const map = {};
    for (const [cls, x, y] of order) {
        let node = null;
        if (validTrigger && trigBaseCls === cls && detectEzNodeEdition(validTrigger) === targetEdition) {
            node = validTrigger;
            if ((cls === "EZCinematrixRefPackBuilder" || cls === "EZCinematrixSceneCoverageAndAngles") && node.mode === 4) {
                node.mode = 0;
            }
        }
        const liveNodes = getEzGraphNodesList(graph);
        if (!node && liveNodes.length > 0) {
            node = liveNodes.find(
                n => n && stripEzEditionSuffix(getEzNodeRawType(n)) === cls && detectEzNodeEdition(n) === targetEdition
            ) || liveNodes.find(
                n => n && stripEzEditionSuffix(getEzNodeRawType(n)) === cls
            ) || null;
        }
        if (!node) {
            const targetType = resolveEditionNodeType(cls, targetEdition);
            if (targetType) {
                node = createEzNodeInstance(targetType);
                if (node) {
                    node.pos = [x + offsetX, y + offsetY];
                    if (cls === "EZCinematrixRefPackBuilder" || cls === "EZCinematrixSceneCoverageAndAngles") {
                        node.mode = 4; // Bypassed by default when auto-spawned so standard T2V/I2V runs stay unmodified until enabled
                    }
                    try {
                        graph.add(node);
                    } catch (e) {
                        console.error("[EZ AutoBuild] graph.add failed for", targetType, e);
                    }
                }
            }
        }
        if (node) map[cls] = node;
    }

    const disconnectInputSlotIfWired = (dstCls, inName) => {
        const d = map[dstCls];
        if (!d) return;
        const iIdx = findEzInputSlotIndex(d, inName);
        if (iIdx !== -1 && typeof d.disconnectInput === "function") {
            try { d.disconnectInput(iIdx); } catch (e) {}
        }
    };
    const wire = (srcCls, outName, dstCls, inName) => {
        connectEzNodesSafe(map[srcCls], outName, map[dstCls], inName);
    };

    wire("EZCinematrixCivitaiController", "image_model_spec", "EZCinematrixImageModelAndLoraSplitter", "image_model_spec");
    wire("EZCinematrixCivitaiController", "image_lora_spec", "EZCinematrixImageModelAndLoraSplitter", "image_lora_spec");
    wire("EZCinematrixCivitaiController", "video_model_spec", "EZCinematrixVideoEngineAndLoraStack", "video_model_spec");
    wire("EZCinematrixCivitaiController", "video_lora_spec", "EZCinematrixVideoEngineAndLoraStack", "video_lora_spec");
    wire("EZCinematrixCivitaiController", "cinematrix_bus", "EZCinematrixStudioNoteAndGuide", "cinematrix_bus");
    wire("EZCinematrixStudioNoteAndGuide", "cinematrix_bus", "EZCinematrixSunoMusicVideoStudio", "cinematrix_bus");
    wire("EZCinematrixSunoMusicVideoStudio", "cinematrix_bus", "EZCinematrixOmniReferenceLoader", "cinematrix_bus");
    wire("EZCinematrixOmniReferenceLoader", "cinematrix_bus", "EZCinematrixCanvasIngest", "cinematrix_bus");
    wire("EZCinematrixOmniReferenceLoader", "master_composite_image", "EZCinematrixCanvasIngest", "optional_image");
    wire("EZCinematrixOmniReferenceLoader", "person_reactor_image", "EZCinematrixCanvasIngest", "ref_image_2_person");
    wire("EZCinematrixOmniReferenceLoader", "clothing_ootd_image", "EZCinematrixCanvasIngest", "ref_image_3_clothing");
    wire("EZCinematrixOmniReferenceLoader", "background_depth_image", "EZCinematrixCanvasIngest", "ref_image_4_background");
    wire("EZCinematrixCanvasIngest", "image", "EZCinematrixQwenVLTimelineCompiler", "reference_image");
    wire("EZCinematrixCanvasIngest", "image", "EZCinematrixKrea2ThreeStageSampler", "source_image");
    wire("EZCinematrixCanvasIngest", "final_width", "EZCinematrixKrea2ThreeStageSampler", "final_width");
    wire("EZCinematrixCanvasIngest", "final_height", "EZCinematrixKrea2ThreeStageSampler", "final_height");
    wire("EZCinematrixCanvasIngest", "final_width", "EZCinematrixVideoDirectorAndGuide", "video_width");
    wire("EZCinematrixCanvasIngest", "final_height", "EZCinematrixVideoDirectorAndGuide", "video_height");
    wire("EZCinematrixCanvasIngest", "cinematrix_bus", "EZCinematrixQwenVLTimelineCompiler", "cinematrix_bus");
    wire("EZCinematrixQwenVLTimelineCompiler", "krea2_image_prompt", "EZCinematrixKrea2ThreeStageSampler", "krea2_image_prompt");
    wire("EZCinematrixQwenVLTimelineCompiler", "adaptive_negative_prompt", "EZCinematrixKrea2ThreeStageSampler", "adaptive_negative_prompt");
    wire("EZCinematrixQwenVLTimelineCompiler", "image_negative_prompt", "EZCinematrixKrea2ThreeStageSampler", "image_negative_prompt");
    wire("EZCinematrixQwenVLTimelineCompiler", "h3_video_timeline_prompt", "EZCinematrixVideoDirectorAndGuide", "timeline_prompt");
    wire("EZCinematrixQwenVLTimelineCompiler", "adaptive_negative_prompt", "EZCinematrixVideoDirectorAndGuide", "negative_prompt");
    wire("EZCinematrixQwenVLTimelineCompiler", "video_negative_prompt", "EZCinematrixVideoDirectorAndGuide", "video_negative_prompt");
    wire("EZCinematrixQwenVLTimelineCompiler", "cinematrix_bus", "EZCinematrixImageModelAndLoraSplitter", "cinematrix_bus");
    wire("EZCinematrixImageModelAndLoraSplitter", "stage1_model", "EZCinematrixKrea2ThreeStageSampler", "stage1_model");
    wire("EZCinematrixImageModelAndLoraSplitter", "stage2_model", "EZCinematrixKrea2ThreeStageSampler", "stage2_model");
    wire("EZCinematrixImageModelAndLoraSplitter", "image_clip", "EZCinematrixKrea2ThreeStageSampler", "image_clip");
    wire("EZCinematrixImageModelAndLoraSplitter", "image_vae", "EZCinematrixKrea2ThreeStageSampler", "image_vae");
    // Do NOT wire the orange fallback CONDITIONING ports (positive/negative) from [03] to [04]
    disconnectInputSlotIfWired("EZCinematrixKrea2ThreeStageSampler", "positive");
    disconnectInputSlotIfWired("EZCinematrixKrea2ThreeStageSampler", "negative");
    wire("EZCinematrixImageModelAndLoraSplitter", "cinematrix_bus", "EZCinematrixKrea2ThreeStageSampler", "cinematrix_bus");
    wire("EZCinematrixNeuralAnatomyContinuityDock", "anatomy_dock", "EZCinematrixJointAVTemporalSampler", "anatomy_dock");
    wire("EZCinematrixNeuralAnatomyContinuityDock", "anatomy_dock", "EZCinematrixCinemaVaultPostAndCombine", "anatomy_dock");
    wire("EZCinematrixKrea2ThreeStageSampler", "keyframe_image", "EZCinematrixVideoDirectorAndGuide", "keyframe_image");
    if (map["EZCinematrixPipelineSwitchboard"]) {
        wire("EZCinematrixKrea2ThreeStageSampler", "cinematrix_bus", "EZCinematrixPipelineSwitchboard", "cinematrix_bus");
        wire("EZCinematrixPipelineSwitchboard", "cinematrix_bus", "EZCinematrixVideoEngineAndLoraStack", "cinematrix_bus");
    } else {
        wire("EZCinematrixKrea2ThreeStageSampler", "cinematrix_bus", "EZCinematrixVideoEngineAndLoraStack", "cinematrix_bus");
    }
    wire("EZCinematrixVideoEngineAndLoraStack", "video_model_fl2va", "EZCinematrixVideoDirectorAndGuide", "video_model_fl2va");
    wire("EZCinematrixVideoEngineAndLoraStack", "video_model_ref2va", "EZCinematrixVideoDirectorAndGuide", "video_model_ref2va");
    wire("EZCinematrixVideoEngineAndLoraStack", "video_clip", "EZCinematrixVideoDirectorAndGuide", "video_clip");
    wire("EZCinematrixVideoEngineAndLoraStack", "video_vae", "EZCinematrixVideoDirectorAndGuide", "video_vae");
    wire("EZCinematrixVideoEngineAndLoraStack", "audio_vae", "EZCinematrixVideoDirectorAndGuide", "audio_vae");
    wire("EZCinematrixVideoEngineAndLoraStack", "video_vae", "EZCinematrixCinemaVaultPostAndCombine", "video_vae");
    wire("EZCinematrixVideoEngineAndLoraStack", "audio_vae", "EZCinematrixCinemaVaultPostAndCombine", "audio_vae");
    wire("EZCinematrixVideoEngineAndLoraStack", "video_vae", "EZCinematrixRefPackBuilder", "vae");
    wire("EZCinematrixVideoEngineAndLoraStack", "audio_vae", "EZCinematrixRefPackBuilder", "audio_vae");
    const rpTargetNode = map["EZCinematrixRefPackBuilder"];
    let preserveExternalRpChar1 = false;
    if (rpTargetNode) {
        const rpC1Idx = findEzInputSlotIndex(rpTargetNode, "character_1");
        const rpC1LinkId = (rpC1Idx !== -1 && Array.isArray(rpTargetNode.inputs) && rpTargetNode.inputs[rpC1Idx])
            ? rpTargetNode.inputs[rpC1Idx].link
            : null;
        if (rpC1LinkId != null && graph.links && graph.links[rpC1LinkId]) {
            const rpOrigId = graph.links[rpC1LinkId].origin_id;
            const rpOrigNode = typeof graph.getNodeById === "function" ? graph.getNodeById(rpOrigId) : null;
            const rpOrigBase = rpOrigNode ? stripEzEditionSuffix(getEzNodeRawType(rpOrigNode)) : "";
            if (rpOrigBase && rpOrigBase !== "EZCinematrixKrea2ThreeStageSampler") {
                preserveExternalRpChar1 = true;
            }
        }
    }
    if (!preserveExternalRpChar1) {
        wire("EZCinematrixKrea2ThreeStageSampler", "keyframe_image", "EZCinematrixRefPackBuilder", "character_1");
    }
    // Scene Coverage & Camera Angles [16] pre-wired upstream connections
    wire("EZCinematrixKrea2ThreeStageSampler", "keyframe_image", "EZCinematrixSceneCoverageAndAngles", "source_video_frames");
    wire("EZCinematrixSunoMusicVideoStudio", "suno_audio", "EZCinematrixSceneCoverageAndAngles", "source_video_audio");
    wire("EZCinematrixOmniReferenceLoader", "person_reactor_image", "EZCinematrixSceneCoverageAndAngles", "character_ref_1");
    wire("EZCinematrixVideoEngineAndLoraStack", "video_clip", "EZCinematrixSceneCoverageAndAngles", "video_clip");
    wire("EZCinematrixVideoEngineAndLoraStack", "video_vae", "EZCinematrixSceneCoverageAndAngles", "video_vae");
    wire("EZCinematrixVideoEngineAndLoraStack", "audio_vae", "EZCinematrixSceneCoverageAndAngles", "audio_vae");
    wire("EZCinematrixVideoEngineAndLoraStack", "cinematrix_bus", "EZCinematrixSceneCoverageAndAngles", "cinematrix_bus");
    const coverageActive = Boolean(
        map["EZCinematrixSceneCoverageAndAngles"] &&
        (trigBaseCls === "EZCinematrixSceneCoverageAndAngles" || preExistingActive.has("EZCinematrixSceneCoverageAndAngles"))
    );
    if (coverageActive) {
        map["EZCinematrixSceneCoverageAndAngles"].mode = 0;
        wire("EZCinematrixSceneCoverageAndAngles", "budgeted_ref_video", "EZCinematrixVideoDirectorAndGuide", "reference_motion_video");
        wire("EZCinematrixSceneCoverageAndAngles", "reference_or_soundpack_audio", "EZCinematrixVideoDirectorAndGuide", "reference_video_audio");
        wire("EZCinematrixSceneCoverageAndAngles", "coverage_camera_prompt", "EZCinematrixVideoDirectorAndGuide", "timeline_prompt");
        wire("EZCinematrixSceneCoverageAndAngles", "cinematrix_bus", "EZCinematrixVideoDirectorAndGuide", "cinematrix_bus");
    } else {
        wire("EZCinematrixVideoEngineAndLoraStack", "cinematrix_bus", "EZCinematrixVideoDirectorAndGuide", "cinematrix_bus");
    }
    wire("EZCinematrixVideoDirectorAndGuide", "active_video_model", "EZCinematrixJointAVTemporalSampler", "active_video_model");
    wire("EZCinematrixVideoDirectorAndGuide", "positive", "EZCinematrixJointAVTemporalSampler", "positive");
    wire("EZCinematrixVideoDirectorAndGuide", "negative", "EZCinematrixJointAVTemporalSampler", "negative");
    wire("EZCinematrixVideoDirectorAndGuide", "latent_video_audio", "EZCinematrixJointAVTemporalSampler", "latent_video_audio");
    wire("EZCinematrixVideoDirectorAndGuide", "cinematrix_bus", "EZCinematrixJointAVTemporalSampler", "cinematrix_bus");
    wire("EZCinematrixJointAVTemporalSampler", "sampled_video_latent", "EZCinematrixCinemaVaultPostAndCombine", "sampled_video_latent");
    wire("EZCinematrixJointAVTemporalSampler", "cinematrix_bus", "EZCinematrixCinemaVaultPostAndCombine", "cinematrix_bus");

    for (const plugin of extraPlugins) {
        if (plugin && typeof plugin.wireNodes === "function") {
            try {
                plugin.wireNodes({
                    graph,
                    map,
                    wire,
                    disconnectInputSlotIfWired,
                    connectEzNodesSafe,
                    targetEdition,
                    triggerNode: validTrigger,
                    trigBaseCls,
                    preExistingActive,
                    offsetX,
                    offsetY
                });
            } catch (e) {
                console.warn("[EZ AutoBuild] Plugin wireNodes error:", e);
            }
        }
    }

    if (typeof graph.afterChange === "function") {
        try { graph.afterChange(); } catch (e) {}
    }
    if (typeof graph.setDirtyCanvas === "function") graph.setDirtyCanvas(true, true);
    if (app && app.canvas && typeof app.canvas.setDirty === "function") app.canvas.setDirty(true, true);
}

getEzHostRoot().__EZ_CINEMATRIX_AUTOWIRE_API__ = {
    getActiveLocale: () => (typeof EZ_ACTIVE_LOCALE === "string" ? EZ_ACTIVE_LOCALE : "EN"),
    setActiveLocale: (loc) => setEzActiveLocale(loc),
    applyLocaleToNode: (n) => applyEzLocaleToNode(n),
    connectEzNodesSafe,
    isEzInputSlotLinked,
    createEzNodeInstance,
    resolveEditionNodeType,
    detectEzNodeEdition,
    detectDefaultInstalledEzEdition,
    stripEzEditionSuffix,
    getEzNodeRawType,
    getEzGraphNodesList,
    findEzInputSlotIndex,
    findEzOutputSlotIndex,
    isEzGraphNodeLike,
    autoBuildAndWireCinematrixSuite,
    autoBuildStandaloneRefPackRig,
    autoBuildSceneCoverageRig
};


export function mountEzLiveStreamWidget(node, meta) {
    if (!node || !meta || !meta.filename || meta.is_final_master) return;
    node._ezLastLiveMeta = meta;
    if (!node._ezLiveDom) {
        const wrap = document.createElement("div");
        wrap.style.cssText = "background:linear-gradient(180deg,#0c0e14 0%,#07080c 100%);border:1px solid #00f0ff;box-shadow:0 0 14px rgba(0,240,255,0.14);border-radius:6px;padding:6px 8px;margin-top:4px;font-family:monospace;color:#e2e8f0;display:flex;flex-direction:column;gap:5px;box-sizing:border-box;";
        wrap.innerHTML = `
          <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;border-bottom:1px solid #1e293b;padding-bottom:4px;">
            <div class="ez-live-hud" style="font-size:10px;color:#22d3ee;font-weight:bold;letter-spacing:0.03em;">⚡ MINIPYAV STUDIO MONITOR</div>
            <span class="ez-live-pill" style="font-size:9px;color:#cbd5e1;background:#0f172a;border:1px solid #334155;border-radius:3px;padding:1px 5px;">TRUE-RGB CALIBRATED</span>
          </div>
          <video class="ez-live-vid" controls autoplay loop muted playsinline style="width:100%;max-height:340px;background:#050608;border:1px solid #1e293b;border-radius:4px;display:none;"></video>
          <img class="ez-live-img" style="width:100%;max-height:340px;object-fit:contain;background:#050608;border:1px solid #1e293b;border-radius:4px;display:none;" />
        `;
        forwardRightClickToNode(wrap, node);
        node._ezLiveDom = wrap;
        if (typeof node.addDOMWidget === "function") {
            node.addDOMWidget("ez_live_stream_monitor", "div", wrap, { serialize: false, hideOnZoom: false });
        }
    }
    const wrap = node._ezLiveDom;
    const hud = wrap.querySelector(".ez-live-hud");
    const pill = wrap.querySelector(".ez-live-pill");
    const vid = wrap.querySelector(".ez-live-vid");
    const img = wrap.querySelector(".ez-live-img");
    const refreshLiveLabels = () => {
        const m = node._ezLastLiveMeta || meta;
        if (hud) {
            hud.style.color = "#22d3ee";
            hud.textContent = `⚡ MINIPYAV LIVE // ${ezTr("viewer.window", "WINDOW")} ${m.window || 1}/${m.total_windows || 1}`;
        }
        if (pill) {
            pill.textContent = `${ezTr("viewer.step", "STEP")} ${m.step || 1}/${m.total_steps || 1} · ${m.frames || 1}f`;
        }
    };
    node._ezRefreshLiveMonitorLocale = refreshLiveLabels;
    refreshLiveLabels();
    const url = buildViewUrl(meta.filename, meta.subfolder || "", meta.type || "temp");
    const isVid = meta.format === "mp4" || /\.(mp4|webm|mov|mkv)$/i.test(String(meta.filename || ""));
    if (isVid) {
        img.style.display = "none";
        vid.style.display = "block";
        if (vid.src !== url) {
            vid.src = url;
            vid.play().catch(() => {});
        }
    } else {
        vid.pause();
        vid.style.display = "none";
        img.style.display = "block";
        img.src = meta.preview_webp ? buildViewUrl(meta.preview_webp, "", "temp") : url;
    }
    if (node.size[1] < 580) node.setSize([Math.max(node.size[0], 410), 580]);
    if (app.graph) app.graph.setDirtyCanvas(true, true);
}

// SAVE NODE MASTER VIDEO PLAYER & ARCHIVE HUD (Mounted on EZ [08] Cinema Vault for Final Product Playback)
export function mountEzVaultArchiveHudWidget(node, meta) {
    if (!node || !meta || !meta.filename) return;
    if (!node._ezVaultHudDom) {
        const wrap = document.createElement("div");
        wrap.style.cssText = "background:#090a0f;border:1px solid #f472b6;border-radius:6px;padding:6px;margin-top:4px;font-family:monospace;color:#f8fafc;display:flex;flex-direction:column;gap:5px;box-sizing:border-box;";
        wrap.innerHTML = `
          <div style="display:flex;justify-content:space-between;align-items:center;gap:4px;">
            <span class="ez-vault-status" style="font-size:10px;color:#f472b6;font-weight:bold;"></span>
            <div style="display:flex;gap:4px;">
              <button class="ez-vault-anat-btn" style="background:#1e293b;color:#38bdf8;border:1px solid #334155;border-radius:3px;padding:2px 6px;font-size:9px;cursor:pointer;font-weight:bold;"></button>
              <a class="ez-dl-link" target="_blank" style="background:#0f172a;color:#38bdf8;border:1px solid #38bdf8;border-radius:3px;padding:2px 6px;font-size:9px;text-decoration:none;font-weight:bold;"></a>
            </div>
          </div>
          <div class="ez-vault-hud" style="font-size:10px;color:#cbd5e1;padding:3px 5px;background:#0c0d12;border-radius:3px;"></div>
          <video class="ez-vault-master-vid" controls autoplay loop playsinline style="width:100%;max-height:320px;background:#000;border-radius:4px;display:block;"></video>
          <img class="ez-vault-anat-img" style="width:100%;max-height:220px;object-fit:contain;background:#000;border-radius:4px;display:none;" />
        `;
        forwardRightClickToNode(wrap, node);
        node._ezVaultHudDom = wrap;
        if (typeof node.addDOMWidget === "function") {
            node.addDOMWidget("ez_cinema_vault_hud", "div", wrap, { serialize: false, hideOnZoom: false });
        }
    }
    const wrap = node._ezVaultHudDom;
    const statusEl = wrap.querySelector(".ez-vault-status");
    const hudEl = wrap.querySelector(".ez-vault-hud");
    const dlLink = wrap.querySelector(".ez-dl-link");
    const masterVid = wrap.querySelector(".ez-vault-master-vid");
    const anatBtn = wrap.querySelector(".ez-vault-anat-btn");
    const anatImg = wrap.querySelector(".ez-vault-anat-img");
    const refreshVaultLabels = () => {
        if (statusEl) statusEl.textContent = ezTr("viewer.master_player", "🎬 FINAL OUTPUT // MASTER VIDEO PLAYER");
        if (anatBtn) anatBtn.textContent = ezTr("viewer.show_anatomy_mask", "🧬 SHOW ANATOMY MASK");
        if (dlLink) dlLink.textContent = ezTr("viewer.save_open_master", "⬇ SAVE / OPEN MASTER");
    };
    node._ezRefreshVaultLocale = refreshVaultLabels;
    refreshVaultLabels();
    const videoUrl = buildViewUrl(meta.filename, meta.subfolder || "", meta.type || "output");
    dlLink.href = videoUrl;
    hudEl.textContent = `Master: ${meta.filename} // ${meta.codec || "H.264"} ${meta.container || "MP4"} (CRF ${meta.quality ?? 18}) // ${meta.size_mb ?? 0} MB // ${meta.fps ?? 24} FPS (${meta.frames ?? 0}f)`;
    if (masterVid && masterVid.src !== videoUrl) {
        masterVid.src = videoUrl;
        masterVid.play().catch(() => {});
    }
    if (meta.anatomy_png) {
        const anatUrl = buildViewUrl(meta.anatomy_png, "", "temp");
        anatBtn.onclick = () => {
            const vis = anatImg.style.display === "block";
            anatImg.style.display = vis ? "none" : "block";
            if (!vis) anatImg.src = anatUrl;
        };
    }
    if (node.size[1] < 680) node.setSize([Math.max(node.size[0], 430), 680]);
    if (app.graph) app.graph.setDirtyCanvas(true, true);
}

export function mountEzKrea2PreviewWidget(node, metaOrList) {
    const items = Array.isArray(metaOrList)
        ? metaOrList.filter(x => x && x.filename)
        : (metaOrList && metaOrList.filename ? [metaOrList] : []);
    if (!node || items.length === 0) return;
    if (!node._ezKreaDom) {
        const wrap = document.createElement("div");
        wrap.style.cssText = "background:#090a0f;border:1px solid #f59e0b;border-radius:6px;padding:6px;margin-top:4px;font-family:monospace;color:#f8fafc;display:flex;flex-direction:column;gap:4px;box-sizing:border-box;";
        wrap.innerHTML = `
          <div style="display:flex;gap:4px;align-items:center;flex-wrap:wrap;">
            <button class="ez-k-img-btn" style="background:#f59e0b;color:#000;border:none;border-radius:3px;padding:3px 7px;font-size:10px;cursor:pointer;font-weight:bold;"></button>
            <button class="ez-k-ana-btn" style="background:#1e293b;color:#cbd5e1;border:1px solid #334155;border-radius:3px;padding:3px 7px;font-size:10px;cursor:pointer;font-weight:bold;"></button>
            <div class="ez-k-gal-nav" style="display:none;margin-left:auto;align-items:center;gap:4px;">
              <button class="ez-k-prev-btn" style="background:#1e293b;color:#f8fafc;border:1px solid #475569;border-radius:3px;padding:2px 6px;font-size:10px;cursor:pointer;">◀</button>
              <span class="ez-k-gal-counter" style="font-size:10px;color:#fbbf24;font-weight:bold;min-width:56px;text-align:center;">1 / 1</span>
              <button class="ez-k-next-btn" style="background:#1e293b;color:#f8fafc;border:1px solid #475569;border-radius:3px;padding:2px 6px;font-size:10px;cursor:pointer;">▶</button>
            </div>
          </div>
          <div class="ez-k-gal-caption" style="display:none;font-size:9.5px;color:#94a3b8;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;"></div>
          <img class="ez-k-view" style="width:100%;max-height:520px;object-fit:contain;background:#000;border-radius:4px;display:block;" />
          <div class="ez-k-thumbs" style="display:none;gap:4px;overflow-x:auto;padding-top:2px;"></div>
        `;
        forwardRightClickToNode(wrap, node);
        node._ezKreaDom = wrap;
        if (typeof node.addDOMWidget === "function") {
            node.addDOMWidget("ez_krea2_viewer", "div", wrap, { serialize: false, hideOnZoom: false });
        }
    }
    const wrap = node._ezKreaDom;
    const imgEl = wrap.querySelector(".ez-k-view");
    const btnI = wrap.querySelector(".ez-k-img-btn");
    const btnA = wrap.querySelector(".ez-k-ana-btn");
    const galNav = wrap.querySelector(".ez-k-gal-nav");
    const galCounter = wrap.querySelector(".ez-k-gal-counter");
    const galCaption = wrap.querySelector(".ez-k-gal-caption");
    const prevBtn = wrap.querySelector(".ez-k-prev-btn");
    const nextBtn = wrap.querySelector(".ez-k-next-btn");
    const thumbsBar = wrap.querySelector(".ez-k-thumbs");
    const refreshKreaLabels = () => {
        if (btnI) btnI.textContent = ezTr("viewer.keyframe", "🖼️ KEYFRAME");
        if (btnA) btnA.textContent = ezTr("viewer.anatomy_mask", "🧬 ANATOMY MASK");
    };
    node._ezRefreshKrea2Locale = refreshKreaLabels;
    refreshKreaLabels();
    node._ezKreaGalleryItems = items;
    let activeIdx = 0;
    let viewingAnatomy = false;
    const renderActiveItem = (idx) => {
        activeIdx = ((idx % items.length) + items.length) % items.length;
        const cur = items[activeIdx];
        const mainUrl = buildViewUrl(cur.filename, cur.subfolder || "", cur.type || "temp");
        const anatUrl = cur.anatomy_png ? buildViewUrl(cur.anatomy_png, "", "temp") : mainUrl;
        imgEl.src = viewingAnatomy ? anatUrl : mainUrl;
        if (galCounter) {
            const tag = cur.scene_tag ? `${cur.scene_tag} · ` : "";
            galCounter.textContent = `${tag}${activeIdx + 1} / ${items.length}`;
        }
        if (galCaption) {
            if (items.length > 1 && cur.prompt_preview) {
                galCaption.style.display = "block";
                galCaption.textContent = `${cur.scene_tag || `S${String(activeIdx + 1).padStart(2, "0")}`}: ${cur.prompt_preview}`;
            } else {
                galCaption.style.display = "none";
            }
        }
        if (thumbsBar && items.length > 1) {
            Array.from(thumbsBar.children).forEach((el, i) => {
                el.style.borderColor = i === activeIdx ? "#f59e0b" : "#334155";
                el.style.opacity = i === activeIdx ? "1" : "0.68";
            });
        }
    };
    btnI.onclick = () => {
        viewingAnatomy = false;
        btnI.style.background = "#f59e0b"; btnI.style.color = "#000";
        btnA.style.background = "#1e293b"; btnA.style.color = "#cbd5e1";
        renderActiveItem(activeIdx);
    };
    btnA.onclick = () => {
        viewingAnatomy = true;
        btnA.style.background = "#0284c7"; btnA.style.color = "#fff";
        btnI.style.background = "#1e293b"; btnI.style.color = "#cbd5e1";
        renderActiveItem(activeIdx);
    };
    if (items.length > 1) {
        if (galNav) galNav.style.display = "flex";
        if (prevBtn) prevBtn.onclick = () => renderActiveItem(activeIdx - 1);
        if (nextBtn) nextBtn.onclick = () => renderActiveItem(activeIdx + 1);
        if (thumbsBar) {
            thumbsBar.style.display = "flex";
            thumbsBar.innerHTML = "";
            items.forEach((it, idx) => {
                const tWrap = document.createElement("button");
                tWrap.type = "button";
                tWrap.style.cssText = "position:relative;flex:0 0 auto;width:54px;height:54px;padding:0;border:2px solid #334155;border-radius:4px;overflow:hidden;background:#000;cursor:pointer;";
                const tImg = document.createElement("img");
                tImg.src = buildViewUrl(it.filename, it.subfolder || "", it.type || "temp");
                tImg.style.cssText = "width:100%;height:100%;object-fit:cover;display:block;";
                const tLbl = document.createElement("span");
                tLbl.textContent = it.scene_tag || `S${String(idx + 1).padStart(2, "0")}`;
                tLbl.style.cssText = "position:absolute;bottom:1px;left:1px;background:rgba(0,0,0,0.78);color:#fbbf24;font-size:8px;padding:0 3px;border-radius:2px;font-weight:bold;";
                tWrap.appendChild(tImg);
                tWrap.appendChild(tLbl);
                tWrap.onclick = () => renderActiveItem(idx);
                thumbsBar.appendChild(tWrap);
            });
        }
    } else {
        if (galNav) galNav.style.display = "none";
        if (galCaption) galCaption.style.display = "none";
        if (thumbsBar) { thumbsBar.style.display = "none"; thumbsBar.innerHTML = ""; }
    }
    renderActiveItem(0);
    const minH = items.length > 1 ? 710 : 640;
    if (node.size[1] < minH) node.setSize([Math.max(node.size[0], 420), minH]);
    if (app.graph) app.graph.setDirtyCanvas(true, true);
}

export function buildEzInputImageUrl(rawVal) {
    let s = String(rawVal || "").trim();
    if (!s || s === "None") return "";
    let type = "input";
    const typeMatch = s.match(/\s+\[(input|output|temp)\]$/i);
    if (typeMatch) {
        type = typeMatch[1].toLowerCase();
        s = s.slice(0, s.length - typeMatch[0].length).trim();
    }
    const norm = s.replace(/\\/g, "/");
    const slashIdx = norm.lastIndexOf("/");
    const subfolder = slashIdx !== -1 ? norm.slice(0, slashIdx) : "";
    const filename = slashIdx !== -1 ? norm.slice(slashIdx + 1) : norm;
    const p = new URLSearchParams({ filename, subfolder, type });
    return api.apiURL(`/view?${p.toString()}`);
}

export function buildEzMediaThumbUrl(rawVal, size = 96) {
    let s = String(rawVal || "").trim();
    if (!s || s === "None") return "";
    let type = "input";
    const typeMatch = s.match(/\s+\[(input|output|temp)\]$/i);
    if (typeMatch) {
        type = typeMatch[1].toLowerCase();
        s = s.slice(0, s.length - typeMatch[0].length).trim();
    }
    const norm = s.replace(/\\/g, "/");
    const slashIdx = norm.lastIndexOf("/");
    const subfolder = slashIdx !== -1 ? norm.slice(0, slashIdx) : "";
    const filename = slashIdx !== -1 ? norm.slice(slashIdx + 1) : norm;
    const clampedSz = Math.max(48, Math.min(256, Number(size) || 96));
    const p = new URLSearchParams({ filename, subfolder, type, size: String(clampedSz) });
    return api.apiURL(`/ez_cinematrix/omni_ref/media_thumb?${p.toString()}`);
}

export const EZ_LIVE_UPLOADED_IMAGES = new Set();
export const EZ_LIVE_UPLOADED_VIDEOS = new Set();
export const EZ_THUMB_IMG_CACHE = new Map();
export const EZ_MEDIA_DIM_CACHE = new Map();
let EZ_LAST_MEDIA_SYNC_TS = 0;
let EZ_ACTIVE_MEDIA_PICKER_CTX = { node: null, widget: null, slotName: "", ts: 0 };

export const EZ_OMNI_IMAGE_SLOT_NAMES = [
    "slot1_master_image",
    "slot2_person_image",
    "slot3_clothing_image",
    "slot4_background_image"
];
export const EZ_OMNI_ALL_SLOT_NAMES = [
    ...EZ_OMNI_IMAGE_SLOT_NAMES,
    "slot5_reference_video"
];
export const EZ_OMNI_UPLOAD_BTN_SPECS = [
    { slot: "slot1_master_image", btnName: "ez_slot1_upload_btn", label: "📂 choose file to upload ([1] Master Image)" },
    { slot: "slot2_person_image", btnName: "ez_slot2_upload_btn", label: "📂 choose file to upload ([2] Person)" },
    { slot: "slot3_clothing_image", btnName: "ez_slot3_upload_btn", label: "📂 choose file to upload ([3] Clothing)" },
    { slot: "slot4_background_image", btnName: "ez_slot4_upload_btn", label: "📂 choose file to upload ([4] Background)" },
    { slot: "slot5_reference_video", btnName: "ez_slot5_video_upload_btn", label: "🎬 choose file to upload ([5] Video)" }
];

export function isEzImageFilename(val) {
    const clean = String(val || "").trim().replace(/\s+\[(input|output|temp)\]$/i, "");
    return /\.(png|jpg|jpeg|webp|bmp|gif)$/i.test(clean);
}

export function isEzVideoFilename(val) {
    const clean = String(val || "").trim().replace(/\s+\[(input|output|temp)\]$/i, "");
    return /\.(mp4|mkv|webp|mov|webm|avi|gif)$/i.test(clean);
}

export function getCachedEzThumbImage(rawVal) {
    const isImg = isEzImageFilename(rawVal);
    const isVid = !isImg && isEzVideoFilename(rawVal);
    if (!isImg && !isVid) return null;
    const url = buildEzMediaThumbUrl(rawVal, 128);
    if (!url) return null;
    if (EZ_THUMB_IMG_CACHE.has(url)) return EZ_THUMB_IMG_CACHE.get(url);
    const im = new Image();
    im.decoding = "async";
    im.onload = () => {
        if (app && app.graph) app.graph.setDirtyCanvas(true, true);
    };
    im.onerror = () => {
        if (isImg && !im.dataset.ezFb) {
            im.dataset.ezFb = "1";
            im.src = buildEzInputImageUrl(rawVal);
        }
    };
    im.src = url;
    EZ_THUMB_IMG_CACHE.set(url, im);
    return im;
}

export function appendUniqueMediaValues(targetArr, incomingValues) {
    if (!Array.isArray(targetArr) || !Array.isArray(incomingValues)) return false;
    let changed = false;
    for (const v of incomingValues) {
        if (v && typeof v === "string" && !targetArr.includes(v)) {
            targetArr.push(v);
            changed = true;
        }
    }
    return changed;
}

export function mergeEzMediaIntoRegistryDef(defObj, imgList, vidList) {
    if (!defObj || !defObj.input || !defObj.input.required) return;
    const req = defObj.input.required;
    for (const k of ["source_image", ...EZ_OMNI_IMAGE_SLOT_NAMES]) {
        if (Array.isArray(req[k]) && Array.isArray(req[k][0])) {
            appendUniqueMediaValues(req[k][0], imgList);
        }
    }
    if (Array.isArray(req.slot5_reference_video) && Array.isArray(req.slot5_reference_video[0])) {
        appendUniqueMediaValues(req.slot5_reference_video[0], vidList);
    }
}

export function broadcastEzMediaListsToAllGraphNodes(imgList, vidList) {
    for (const v of imgList) if (v && v !== "None") EZ_LIVE_UPLOADED_IMAGES.add(v);
    for (const v of vidList) if (v && v !== "None") EZ_LIVE_UPLOADED_VIDEOS.add(v);
    const allImgs = Array.from(EZ_LIVE_UPLOADED_IMAGES);
    const allVids = Array.from(EZ_LIVE_UPLOADED_VIDEOS);
    for (const defObj of Object.values(EZ_NODE_DATA_REGISTRY)) {
        mergeEzMediaIntoRegistryDef(defObj, allImgs, allVids);
    }
    if (!app || !app.graph || !Array.isArray(app.graph._nodes)) return;
    let anyChanged = false;
    for (const n of app.graph._nodes) {
        if (!n || !Array.isArray(n.widgets)) continue;
        const bType = stripEzEditionSuffix(n.type);
        if (bType === "EZCinematrixOmniReferenceLoader" || bType === "EZ_13_Cinematrix_Omni_Reference_Loader") {
            for (const sName of EZ_OMNI_IMAGE_SLOT_NAMES) {
                const w = n.widgets.find(x => x && x.name === sName);
                if (w && w.options && Array.isArray(w.options.values)) {
                    if (appendUniqueMediaValues(w.options.values, allImgs)) anyChanged = true;
                }
            }
            const wVid = n.widgets.find(x => x && x.name === "slot5_reference_video");
            if (wVid && wVid.options && Array.isArray(wVid.options.values)) {
                if (appendUniqueMediaValues(wVid.options.values, allVids)) anyChanged = true;
            }
        } else if (bType === "EZCinematrixCanvasIngest") {
            const wSrc = n.widgets.find(x => x && x.name === "source_image");
            if (wSrc && wSrc.options && Array.isArray(wSrc.options.values)) {
                if (appendUniqueMediaValues(wSrc.options.values, allImgs)) anyChanged = true;
            }
        }
    }
    if (anyChanged && app.graph) app.graph.setDirtyCanvas(true, true);
}

export function broadcastEzUploadedMediaToGraph(uploadedPath) {
    const p = String(uploadedPath || "").trim();
    if (!p || p === "None") return;
    const imgs = isEzImageFilename(p) ? [p] : [];
    const vids = isEzVideoFilename(p) ? [p] : [];
    if (!imgs.length && !vids.length) imgs.push(p);
    broadcastEzMediaListsToAllGraphNodes(imgs, vids);
}

export async function syncEzLiveInputMediaFromServer(force = false) {
    const now = Date.now();
    if (!force && now - EZ_LAST_MEDIA_SYNC_TS < 1200) return;
    EZ_LAST_MEDIA_SYNC_TS = now;
    try {
        const resp = await api.fetchApi("/ez_cinematrix/omni_ref/media_list");
        if (resp && resp.status === 200) {
            const data = await resp.json();
            if (data && data.dimensions && typeof data.dimensions === "object") {
                for (const [k, dVal] of Object.entries(data.dimensions)) {
                    if (k && dVal) EZ_MEDIA_DIM_CACHE.set(String(k), String(dVal));
                }
            }
            const imgs = Array.isArray(data.images) ? data.images : [];
            const vids = Array.isArray(data.videos) ? data.videos : [];
            broadcastEzMediaListsToAllGraphNodes(imgs, vids);
            return;
        }
    } catch (e) {}
    try {
        const respInfo = await api.fetchApi("/object_info/EZCinematrixOmniReferenceLoader");
        if (respInfo && respInfo.status === 200) {
            const infoJson = await respInfo.json();
            const defObj = infoJson && infoJson.EZCinematrixOmniReferenceLoader;
            const req = defObj && defObj.input && defObj.input.required;
            if (req) {
                const imgs = Array.isArray(req.slot1_master_image && req.slot1_master_image[0]) ? req.slot1_master_image[0] : [];
                const vids = Array.isArray(req.slot5_reference_video && req.slot5_reference_video[0]) ? req.slot5_reference_video[0] : [];
                broadcastEzMediaListsToAllGraphNodes(imgs, vids);
            }
        }
    } catch (e) {}
}

export async function uploadFileToEzNodeSlot(file, targetNode, targetSlot) {
    if (!file) return null;
    const body = new FormData();
    body.append("image", file);
    body.append("overwrite", "true");
    try {
        const resp = await api.fetchApi("/upload/image", { method: "POST", body });
        if (resp && resp.status === 200) {
            const data = await resp.json();
            const uploadedPath = data.subfolder ? `${data.subfolder}/${data.name}` : data.name;
            broadcastEzUploadedMediaToGraph(uploadedPath);
            if (targetNode) {
                if (typeof targetNode._ezSetOmniSlotValue === "function" && EZ_OMNI_ALL_SLOT_NAMES.includes(targetSlot)) {
                    targetNode._ezSetOmniSlotValue(targetSlot, uploadedPath);
                } else if (Array.isArray(targetNode.widgets)) {
                    const w = targetNode.widgets.find(x => x && x.name === targetSlot);
                    if (w) {
                        if (w.options && Array.isArray(w.options.values) && !w.options.values.includes(uploadedPath)) {
                            w.options.values.push(uploadedPath);
                        }
                        w.value = uploadedPath;
                        if (typeof w.callback === "function") {
                            try { w.callback(uploadedPath); } catch (e) {}
                        }
                    }
                    if (app && app.graph) app.graph.setDirtyCanvas(true, true);
                }
            }
            return uploadedPath;
        }
    } catch (err) {
        console.error("[EZ Media Upload Error]", err);
    }
    return null;
}

function getOrCreateEzMenuHoverLoupe() {
    let loupe = document.getElementById("ez-omni-menu-hover-loupe");
    if (loupe) return loupe;
    loupe = document.createElement("div");
    loupe.id = "ez-omni-menu-hover-loupe";
    loupe.style.cssText = "position:fixed;z-index:100050;width:236px;background:#07090f;border:1.5px solid #22d3ee;border-radius:8px;padding:6px;box-shadow:0 14px 36px rgba(0,0,0,0.85);pointer-events:none;display:none;flex-direction:column;gap:5px;font-family:monospace;";
    loupe.innerHTML = `
      <img class="ez-loupe-img" style="width:100%;height:200px;object-fit:contain;background:#020305;border-radius:5px;display:none;" />
      <video class="ez-loupe-vid" muted loop autoplay playsinline style="width:100%;height:200px;object-fit:contain;background:#020305;border-radius:5px;display:none;"></video>
      <div class="ez-loupe-caption" style="font-size:10px;color:#e2e8f0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;text-align:center;"></div>
    `;
    document.body.appendChild(loupe);
    return loupe;
}

let EZ_HOVER_LOUPE_VID_TIMER = null;

export function hideEzMenuHoverLoupe() {
    if (EZ_HOVER_LOUPE_VID_TIMER) {
        clearTimeout(EZ_HOVER_LOUPE_VID_TIMER);
        EZ_HOVER_LOUPE_VID_TIMER = null;
    }
    const loupe = document.getElementById("ez-omni-menu-hover-loupe");
    if (!loupe) return;
    loupe.style.display = "none";
    const vid = loupe.querySelector(".ez-loupe-vid");
    if (vid) {
        try { vid.pause(); } catch (e) {}
        vid.dataset.rawVal = "";
        vid.removeAttribute("src");
        try { vid.load(); } catch (e) {}
    }
}

export function showEzMenuHoverLoupe(rawVal, anchorRect) {
    const thumbUrl = buildEzMediaThumbUrl(rawVal, 256);
    const fullUrl = buildEzInputImageUrl(rawVal);
    if (!thumbUrl || !anchorRect) {
        hideEzMenuHoverLoupe();
        return;
    }
    if (EZ_HOVER_LOUPE_VID_TIMER) {
        clearTimeout(EZ_HOVER_LOUPE_VID_TIMER);
        EZ_HOVER_LOUPE_VID_TIMER = null;
    }
    const loupe = getOrCreateEzMenuHoverLoupe();
    const imgEl = loupe.querySelector(".ez-loupe-img");
    const vidEl = loupe.querySelector(".ez-loupe-vid");
    const capEl = loupe.querySelector(".ez-loupe-caption");
    const cleanName = String(rawVal).replace(/\s+\[(input|output|temp)\]$/i, "").split(/[\\/]/).pop();
    const isVid = isEzVideoFilename(rawVal) && !isEzImageFilename(rawVal);

    // Always display crisp disk-cached 256px WebP immediately (<2ms) without spawning video decoders on mouse sweep
    if (vidEl) {
        try { vidEl.pause(); } catch (e) {}
        vidEl.style.display = "none";
        if (vidEl.dataset.rawVal !== rawVal) {
            vidEl.dataset.rawVal = "";
            vidEl.removeAttribute("src");
            try { vidEl.load(); } catch (e) {}
        }
    }
    imgEl.style.display = "block";
    if (imgEl.dataset.rawVal !== rawVal) {
        imgEl.dataset.rawVal = rawVal;
        imgEl.dataset.ezFb = "";
        imgEl.onerror = () => {
            if (!isVid && !imgEl.dataset.ezFb && fullUrl) {
                imgEl.dataset.ezFb = "1";
                imgEl.src = fullUrl;
            }
        };
        imgEl.src = thumbUrl;
    }
    if (isVid && fullUrl) {
        const targetVal = rawVal;
        EZ_HOVER_LOUPE_VID_TIMER = setTimeout(() => {
            EZ_HOVER_LOUPE_VID_TIMER = null;
            if (!loupe.isConnected || loupe.style.display === "none" || imgEl.dataset.rawVal !== targetVal) return;
            vidEl.dataset.rawVal = targetVal;
            vidEl.onloadeddata = () => {
                if (vidEl.dataset.rawVal === targetVal && loupe.style.display !== "none") {
                    imgEl.style.display = "none";
                    vidEl.style.display = "block";
                }
            };
            vidEl.src = fullUrl;
            try {
                const p = vidEl.play();
                if (p && typeof p.catch === "function") p.catch(() => {});
            } catch (e) {}
        }, 160);
    }

    const dimTxt = EZ_MEDIA_DIM_CACHE.get(String(rawVal));
    capEl.textContent = dimTxt ? `${dimTxt} · ${cleanName}` : cleanName;
    loupe.style.display = "flex";
    const loupeW = 248;
    const loupeH = 236;
    let leftPos = anchorRect.right + 10;
    if (leftPos + loupeW > window.innerWidth - 8) {
        leftPos = Math.max(8, anchorRect.left - loupeW - 10);
    }
    const topPos = Math.max(8, Math.min(window.innerHeight - loupeH - 8, anchorRect.top - 24));
    loupe.style.left = `${Math.round(leftPos)}px`;
    loupe.style.top = `${Math.round(topPos)}px`;
}

const EZ_IMG_BADGE_SVG = `<svg width="13" height="13" viewBox="0 0 16 16" fill="none" xmlns="http://www.w3.org/2000/svg" style="flex-shrink:0;display:block;"><rect x="1" y="2" width="14" height="12" rx="2" fill="#0ea5e9" stroke="#cbd5e1" stroke-width="1.2"/><circle cx="5.2" cy="5.6" r="1.4" fill="#fde047"/><path d="M1.8 12.8L5.6 8.6L8.7 11.4L11.3 9.1L14.2 12.8H1.8Z" fill="#4ade80"/></svg>`;
const EZ_VID_BADGE_SVG = `<svg width="13" height="13" viewBox="0 0 16 16" fill="none" xmlns="http://www.w3.org/2000/svg" style="flex-shrink:0;display:block;"><rect x="1" y="2.5" width="14" height="11" rx="2" fill="#1e1b4b" stroke="#fbbf24" stroke-width="1.2"/><polygon points="6.5,5.2 11.5,8 6.5,10.8" fill="#fbbf24"/></svg>`;

function ensureEzMediaDropdownStyles() {
    if (document.getElementById("ez-media-dropdown-styles")) return;
    const st = document.createElement("style");
    st.id = "ez-media-dropdown-styles";
    st.textContent = `
      .ez-media-menu-surface {
        background: #17181c !important;
        border: 1px solid #2e323d !important;
        border-radius: 8px !important;
        box-shadow: 0 18px 44px rgba(0, 0, 0, 0.82) !important;
      }
      .ez-media-opt-row {
        display: flex !important;
        align-items: center !important;
        gap: 12px !important;
        padding: 6px 12px !important;
        min-height: 54px !important;
        box-sizing: border-box !important;
        border-radius: 4px !important;
        cursor: pointer !important;
        transition: background-color 90ms ease !important;
      }
      .ez-media-opt-row:hover,
      .ez-media-opt-row.p-focus,
      .ez-media-opt-row[data-p-focused="true"] {
        background: rgba(228, 228, 231, 0.20) !important;
      }
      .ez-media-opt-row[data-ez-selected="1"] {
        background: rgba(56, 189, 248, 0.20) !important;
        box-shadow: inset 3px 0 0 #38bdf8 !important;
      }
      .ez-media-opt-row:hover .ez-opt-name-txt,
      .ez-media-opt-row.p-focus .ez-opt-name-txt {
        color: #ffffff !important;
      }
      .ez-media-opt-row:hover .ez-opt-dim-txt,
      .ez-media-opt-row.p-focus .ez-opt-dim-txt {
        color: #e2e8f0 !important;
      }
    `;
    document.head.appendChild(st);
}

const EZ_DROPDOWN_CONTAINER_SEL = ".litecontextmenu, .p-select-overlay, .p-listbox, .p-contextmenu, .p-tieredmenu, [role='listbox']";
const EZ_DROPDOWN_ITEM_SEL = ".litemenu-entry, .p-select-option, .p-listbox-option, .p-tieredmenu-item-content, [role='option']";

function extractEzOptionRawValue(entry) {
    if (!entry) return "";
    const attrVal = entry.getAttribute("data-value") || entry.getAttribute("aria-label") || "";
    if (attrVal && attrVal.trim()) return attrVal.trim();
    if (entry.dataset && entry.dataset.ezRawMediaValue) return entry.dataset.ezRawMediaValue;
    return String(entry.textContent || "").trim();
}

function decorateEzMediaContextMenu(menuEl) {
    if (!menuEl || !(menuEl instanceof HTMLElement)) return;
    ensureEzMediaDropdownStyles();
    const isLiteMenu = menuEl.classList.contains("litecontextmenu");
    const entries = Array.from(menuEl.querySelectorAll(EZ_DROPDOWN_ITEM_SEL));
    if (!entries.length) return;
    const activeCtx = (Date.now() - EZ_ACTIVE_MEDIA_PICKER_CTX.ts < 9000) ? EZ_ACTIVE_MEDIA_PICKER_CTX : null;
    const hasMediaItems = entries.some(el => {
        if (el.querySelector("img:not(.ez-opt-thumb-img)")) return false;
        const v = extractEzOptionRawValue(el);
        return isEzImageFilename(v) || isEzVideoFilename(v);
    }) || (Boolean(activeCtx) && entries.some(el => extractEzOptionRawValue(el) === "None"));
    if (!hasMediaItems) return;

    const surfaceEl = menuEl.closest(".p-select-overlay, .litecontextmenu") || menuEl;
    if (surfaceEl instanceof HTMLElement) {
        surfaceEl.classList.add("ez-media-menu-surface");
        surfaceEl.style.minWidth = "410px";
        surfaceEl.style.maxWidth = "580px";
    }

    if (isLiteMenu) {
        const filterInput = menuEl.querySelector("input");
        if (filterInput && !filterInput.dataset.ezFilterBound) {
            filterInput.dataset.ezFilterBound = "1";
            const redecorate = () => requestAnimationFrame(() => decorateEzMediaContextMenu(menuEl));
            filterInput.addEventListener("input", redecorate);
            filterInput.addEventListener("keyup", redecorate);
        }
    }

    // Clean Body-Reference-style media dropdown: no "choose file to upload" bar inside the menu surface.

    const curSelected = activeCtx && activeCtx.widget ? String(activeCtx.widget.value || "") : "";
    for (const entry of entries) {
        if (!(entry instanceof HTMLElement)) continue;
        if (entry.querySelector("img:not(.ez-opt-thumb-img)")) continue;
        const rawVal = extractEzOptionRawValue(entry);
        if (!rawVal) continue;
        if (entry.dataset.ezThumbDecorated === "1" && entry.dataset.ezRawMediaValue === rawVal) continue;

        const isNone = rawVal === "None";
        const isImg = !isNone && isEzImageFilename(rawVal);
        const isVid = !isNone && !isImg && isEzVideoFilename(rawVal);
        if (!isNone && !isImg && !isVid) continue;

        entry.dataset.ezThumbDecorated = "1";
        entry.dataset.ezRawMediaValue = rawVal;
        entry.classList.add("ez-media-opt-row");
        if ((curSelected && rawVal === curSelected) || entry.getAttribute("aria-selected") === "true") {
            entry.dataset.ezSelected = "1";
        } else {
            delete entry.dataset.ezSelected;
        }

        const oldCard = entry.querySelector(":scope > .ez-media-opt-card");
        if (oldCard) oldCard.remove();

        if (isLiteMenu) {
            entry.textContent = "";
        } else {
            Array.from(entry.childNodes).forEach(ch => {
                if (ch.nodeType === Node.TEXT_NODE && ch.textContent && ch.textContent.trim()) {
                    const hiddenSpan = document.createElement("span");
                    hiddenSpan.style.display = "none";
                    hiddenSpan.textContent = ch.textContent;
                    entry.replaceChild(hiddenSpan, ch);
                } else if (ch instanceof HTMLElement && !ch.classList.contains("ez-media-opt-card")) {
                    ch.style.display = "none";
                }
            });
        }

        const cardWrap = document.createElement("div");
        cardWrap.className = "ez-media-opt-card";
        cardWrap.style.cssText = "display:flex;align-items:center;gap:12px;width:100%;min-width:0;pointer-events:none;";

        const thumbBox = document.createElement("div");
        thumbBox.style.cssText = "width:44px;height:44px;min-width:44px;border-radius:6px;background:#090a0f;border:1px solid rgba(255,255,255,0.13);overflow:hidden;display:flex;align-items:center;justify-content:center;flex-shrink:0;";
        const labelWrap = document.createElement("div");
        labelWrap.style.cssText = "display:flex;flex-direction:column;justify-content:center;gap:3px;min-width:0;flex:1;overflow:hidden;";
        const nameSpan = document.createElement("span");
        nameSpan.className = "ez-opt-name-txt";
        nameSpan.style.cssText = "font-size:12.5px;font-weight:500;color:#f4f4f5;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;line-height:1.25;";
        nameSpan.textContent = rawVal;
        const metaRow = document.createElement("div");
        metaRow.style.cssText = "display:flex;align-items:center;gap:6px;min-width:0;";
        const dimSpan = document.createElement("span");
        dimSpan.className = "ez-opt-dim-txt";
        dimSpan.style.cssText = "font-size:11px;color:#9ca3af;font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-variant-numeric:tabular-nums;line-height:1.1;";

        if (isNone) {
            thumbBox.innerHTML = `<span style="font-size:15px;color:#64748b;">∅</span>`;
            dimSpan.textContent = ezTr("picker.none_selected", "None (No reference)");
            metaRow.appendChild(dimSpan);
        } else if (isImg || isVid) {
            if (!surfaceEl._ezThumbIO && typeof IntersectionObserver !== "undefined") {
                surfaceEl._ezThumbIO = new IntersectionObserver((ioEntries, obs) => {
                    for (const ioE of ioEntries) {
                        if (!ioE.isIntersecting) continue;
                        const im = ioE.target;
                        const pending = im.dataset && im.dataset.ezThumbSrc;
                        if (pending) {
                            im.src = pending;
                            delete im.dataset.ezThumbSrc;
                        }
                        obs.unobserve(im);
                    }
                }, { root: surfaceEl, rootMargin: "180px 0px" });
            }
            const tImg = document.createElement("img");
            tImg.className = "ez-opt-thumb-img";
            tImg.loading = "lazy";
            tImg.decoding = "async";
            tImg.style.cssText = "width:44px;height:44px;object-fit:cover;display:block;";
            const thumbUrl = buildEzMediaThumbUrl(rawVal, 96);
            tImg.onerror = () => {
                if (isImg && !tImg.dataset.ezFbDone) {
                    tImg.dataset.ezFbDone = "1";
                    tImg.src = buildEzInputImageUrl(rawVal);
                } else {
                    tImg.style.display = "none";
                    thumbBox.innerHTML = isVid ? EZ_VID_BADGE_SVG : EZ_IMG_BADGE_SVG;
                }
            };
            if (surfaceEl._ezThumbIO) {
                tImg.dataset.ezThumbSrc = thumbUrl;
                surfaceEl._ezThumbIO.observe(tImg);
            } else {
                tImg.src = thumbUrl;
            }
            const cachedDim = EZ_MEDIA_DIM_CACHE.get(rawVal);
            metaRow.innerHTML = isVid ? EZ_VID_BADGE_SVG : EZ_IMG_BADGE_SVG;
            dimSpan.textContent = cachedDim || (isVid ? ezUi("picker.video", "Video") : "…");
            metaRow.appendChild(dimSpan);
            thumbBox.appendChild(tImg);
        }

        labelWrap.appendChild(nameSpan);
        labelWrap.appendChild(metaRow);
        cardWrap.appendChild(thumbBox);
        cardWrap.appendChild(labelWrap);
        entry.insertBefore(cardWrap, entry.firstChild);

        if (!entry.dataset.ezHoverBound) {
            entry.dataset.ezHoverBound = "1";
            entry.addEventListener("mouseenter", () => {
                const curV = entry.dataset.ezRawMediaValue || "";
                if (curV && curV !== "None") {
                    showEzMenuHoverLoupe(curV, surfaceEl.getBoundingClientRect());
                } else {
                    hideEzMenuHoverLoupe();
                }
            });
            entry.addEventListener("mouseleave", () => {
                hideEzMenuHoverLoupe();
            });
        }
    }
}

let EZ_ACTIVE_THUMB_PICKER_CLEANUP = null;

export function closeEzThumbnailMediaPicker() {
    hideEzMenuHoverLoupe();
    if (typeof EZ_ACTIVE_THUMB_PICKER_CLEANUP === "function") {
        const fn = EZ_ACTIVE_THUMB_PICKER_CLEANUP;
        EZ_ACTIVE_THUMB_PICKER_CLEANUP = null;
        try { fn(); } catch (e) {}
    }
    const existing = document.getElementById("ez-thumb-media-picker-popover");
    if (existing) existing.remove();
}

export function collectEzMediaPickerChoices(widget, slotName) {
    const isVidSlot = slotName === "slot5_reference_video";
    const rawVals = [];
    const seen = new Set();
    const pushItem = (v) => {
        const s = String(v == null ? "" : v).trim();
        if (!s || seen.has(s)) return;
        seen.add(s);
        rawVals.push(s);
    };
    pushItem("None");
    if (widget && widget.options && Array.isArray(widget.options.values)) {
        for (const v of widget.options.values) pushItem(v);
    }
    const liveSet = isVidSlot ? EZ_LIVE_UPLOADED_VIDEOS : EZ_LIVE_UPLOADED_IMAGES;
    for (const v of liveSet) pushItem(v);
    const noneFirst = rawVals.filter(v => v === "None");
    const rest = rawVals.filter(v => v !== "None").sort((a, b) => a.localeCompare(b, undefined, { numeric: true, sensitivity: "base" }));
    return [...noneFirst, ...rest];
}

export function openEzThumbnailMediaPicker(node, widget, slotName, anchorEvOrRect) {
    if (!node || !widget) return;
    closeEzThumbnailMediaPicker();
    ensureEzMediaDropdownStyles();

    const pop = document.createElement("div");
    pop.id = "ez-thumb-media-picker-popover";
    pop.style.cssText = [
        "position:fixed",
        "z-index:100040",
        "width:460px",
        "max-width:calc(100vw - 20px)",
        "max-height:min(540px, calc(100vh - 24px))",
        "background:#17181c",
        "border:1px solid #2b2e38",
        "border-radius:8px",
        "box-shadow:0 20px 50px rgba(0,0,0,0.82)",
        "display:flex",
        "flex-direction:column",
        "overflow:hidden",
        "font-family:ui-sans-serif,system-ui,-apple-system,Segoe UI,Roboto,sans-serif"
    ].join(";");

    const headerWrap = document.createElement("div");
    headerWrap.style.cssText = "padding:6px 6px 5px 6px;background:#17181c;border-bottom:1px solid #23252e;flex-shrink:0;";
    const filterInput = document.createElement("input");
    filterInput.type = "text";
    filterInput.placeholder = "Filter list";
    if (EZ_ACTIVE_LOCALE !== "EN") {
        filterInput.placeholder = ezTr("picker.filter_placeholder", "Filter list");
    }
    filterInput.autocomplete = "off";
    filterInput.spellcheck = false;
    filterInput.style.cssText = "width:100%;box-sizing:border-box;background:#121317;color:#f4f4f5;border:1.5px solid #e4e4e7;border-radius:5px;padding:6px 10px;font-size:13px;outline:none;";
    headerWrap.appendChild(filterInput);

    const listWrap = document.createElement("div");
    listWrap.style.cssText = "overflow-y:auto;overflow-x:hidden;flex:1;padding:4px 0;overscroll-behavior:contain;";
    listWrap.addEventListener("wheel", (wEv) => { wEv.stopPropagation(); }, { passive: true });

    pop.appendChild(headerWrap);
    pop.appendChild(listWrap);
    document.body.appendChild(pop);

    let ax = 120;
    let ay = 120;
    if (anchorEvOrRect && typeof anchorEvOrRect.clientX === "number") {
        ax = anchorEvOrRect.clientX;
        ay = anchorEvOrRect.clientY + 8;
    } else if (anchorEvOrRect && typeof anchorEvOrRect.left === "number") {
        ax = anchorEvOrRect.left;
        ay = anchorEvOrRect.bottom + 4;
    }
    const placePopover = () => {
        const rect = pop.getBoundingClientRect();
        const pw = rect.width || 460;
        const ph = rect.height || 420;
        const left = Math.max(10, Math.min(window.innerWidth - pw - 10, ax));
        const top = (ay + ph > window.innerHeight - 10)
            ? Math.max(10, ay - ph - 26)
            : Math.max(10, ay);
        pop.style.left = `${Math.round(left)}px`;
        pop.style.top = `${Math.round(top)}px`;
    };

    let activeIdx = 0;
    let visibleChoices = [];
    let lastRenderedSig = "";
    let thumbObserver = null;

    const disconnectThumbObserver = () => {
        if (thumbObserver) {
            try { thumbObserver.disconnect(); } catch (e) {}
            thumbObserver = null;
        }
    };

    const highlightActiveRow = () => {
        const curVal = String(widget.value || "None");
        const children = listWrap.children;
        for (let i = 0; i < children.length; i++) {
            const ch = children[i];
            if (ch instanceof HTMLElement) {
                ch.style.background = i === activeIdx
                    ? "#24262d"
                    : (visibleChoices[i] === curVal ? "rgba(56,189,248,0.10)" : "transparent");
            }
        }
    };

    const refreshVisibleDimLabels = () => {
        const children = listWrap.children;
        for (let i = 0; i < children.length; i++) {
            const ch = children[i];
            if (!(ch instanceof HTMLElement)) continue;
            const rv = ch.dataset.rawVal || "";
            if (!rv || rv === "None") continue;
            const cachedD = EZ_MEDIA_DIM_CACHE.get(rv);
            if (!cachedD) continue;
            const dEl = ch.querySelector(".ez-picker-dim-lbl");
            if (dEl && dEl.textContent !== cachedD) dEl.textContent = cachedD;
        }
    };

    const commitChoice = (chosenVal) => {
        closeEzThumbnailMediaPicker();
        if (typeof node._ezSetOmniSlotValue === "function" && EZ_OMNI_ALL_SLOT_NAMES.includes(slotName)) {
            node._ezSetOmniSlotValue(slotName, chosenVal);
        } else {
            if (widget.options && Array.isArray(widget.options.values) && chosenVal && !widget.options.values.includes(chosenVal)) {
                widget.options.values.push(chosenVal);
            }
            widget.value = chosenVal;
            if (typeof widget.callback === "function") {
                try { widget.callback(chosenVal); } catch (e) {}
            }
            if (typeof node._ezRefreshCanvasIngestPreview === "function") {
                node._ezRefreshCanvasIngestPreview();
            }
        }
        if (chosenVal && chosenVal !== "None") {
            if (slotName === "source_image" && Array.isArray(node.widgets)) {
                const wGen = node.widgets.find(x => x && x.name === "generation_mode");
                if (wGen && wGen.options && Array.isArray(wGen.options.values)) {
                    const i2iOpt = wGen.options.values.find(v => String(v).toUpperCase().startsWith("I2I"));
                    if (i2iOpt) {
                        wGen.value = i2iOpt;
                        node.properties = node.properties || {};
                        node.properties._ez_widget_map = node.properties._ez_widget_map || {};
                        node.properties._ez_widget_map.generation_mode = i2iOpt;
                        node.widgets_values = node.widgets.filter(isSerializableEzWidget).map(x => x.value);
                    }
                }
            } else if (EZ_OMNI_ALL_SLOT_NAMES.includes(slotName) || slotName === "h3_refpack_file" || slotName === "h3_refmod_file") {
                ensureEz01CanvasIngestReferenceMode(node, { explicitUserAction: true });
            }
        }
        if (app && app.graph) app.graph.setDirtyCanvas(true, true);
    };

    const renderRows = (forceRebuild = false) => {
        const q = String(filterInput.value || "").trim().toLowerCase();
        const allChoices = collectEzMediaPickerChoices(widget, slotName);
        visibleChoices = q ? allChoices.filter(v => v.toLowerCase().includes(q)) : allChoices;
        const curVal = String(widget.value || "None");
        const sig = `${q}||${curVal}||${visibleChoices.length}||${visibleChoices[0] || ""}||${visibleChoices[visibleChoices.length - 1] || ""}`;
        if (!forceRebuild && sig === lastRenderedSig) {
            refreshVisibleDimLabels();
            highlightActiveRow();
            return;
        }
        lastRenderedSig = sig;
        if (!q) {
            const curPos = visibleChoices.indexOf(curVal);
            if (curPos >= 0) activeIdx = curPos;
        }
        if (activeIdx >= visibleChoices.length) activeIdx = Math.max(0, visibleChoices.length - 1);

        disconnectThumbObserver();
        listWrap.innerHTML = "";
        if (!visibleChoices.length) {
            const emptyRow = document.createElement("div");
            emptyRow.style.cssText = "padding:18px 14px;color:#71717a;font-size:12.5px;text-align:center;";
            emptyRow.textContent = ezTr("picker.empty_list", "No matching files in ComfyUI/input");
            listWrap.appendChild(emptyRow);
            return;
        }

        if (typeof IntersectionObserver !== "undefined") {
            thumbObserver = new IntersectionObserver((ioEntries, obs) => {
                for (const ioE of ioEntries) {
                    if (!ioE.isIntersecting) continue;
                    const im = ioE.target;
                    const pending = im.dataset && im.dataset.ezThumbSrc;
                    if (pending) {
                        im.src = pending;
                        delete im.dataset.ezThumbSrc;
                    }
                    obs.unobserve(im);
                }
            }, { root: listWrap, rootMargin: "180px 0px" });
        }

        const frag = document.createDocumentFragment();
        visibleChoices.forEach((rawVal, idx) => {
            const row = document.createElement("div");
            const isSelected = rawVal === curVal;
            const isActive = idx === activeIdx;
            row.dataset.idx = String(idx);
            row.dataset.rawVal = rawVal;
            row.style.cssText = [
                "display:flex",
                "align-items:center",
                "gap:12px",
                "padding:6px 12px",
                "cursor:pointer",
                "user-select:none",
                `background:${isActive ? "#24262d" : (isSelected ? "rgba(56,189,248,0.10)" : "transparent")}`,
                "transition:background 0.08s ease"
            ].join(";");

            const thumbBox = document.createElement("div");
            thumbBox.style.cssText = "width:48px;height:48px;min-width:48px;border-radius:7px;background:#0d0e12;border:1px solid rgba(255,255,255,0.10);overflow:hidden;display:flex;align-items:center;justify-content:center;flex-shrink:0;";

            const infoCol = document.createElement("div");
            infoCol.style.cssText = "display:flex;flex-direction:column;justify-content:center;gap:4px;min-width:0;flex:1;overflow:hidden;";

            const nameSpan = document.createElement("div");
            nameSpan.style.cssText = "font-size:13px;font-weight:500;color:#f4f4f5;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;line-height:1.25;";
            nameSpan.textContent = rawVal;

            const metaRow = document.createElement("div");
            metaRow.style.cssText = "display:flex;align-items:center;gap:6px;min-width:0;";

            const dimSpan = document.createElement("span");
            dimSpan.className = "ez-picker-dim-lbl";
            dimSpan.style.cssText = "font-size:11.5px;color:#9ca3af;font-variant-numeric:tabular-nums;line-height:1.1;";

            const isNone = rawVal === "None";
            const isImg = !isNone && isEzImageFilename(rawVal);
            const isVid = !isNone && !isImg && isEzVideoFilename(rawVal);

            if (isNone) {
                thumbBox.innerHTML = `<span style="font-size:16px;color:#71717a;">∅</span>`;
                dimSpan.textContent = ezTr("picker.none_selected", "None (No reference)");
                metaRow.appendChild(dimSpan);
            } else if (isImg || isVid) {
                const tImg = document.createElement("img");
                tImg.loading = "lazy";
                tImg.decoding = "async";
                tImg.style.cssText = "width:48px;height:48px;object-fit:cover;display:block;";
                const thumbUrl = buildEzMediaThumbUrl(rawVal, 96);
                tImg.onerror = () => {
                    if (isImg && !tImg.dataset.ezFbDone) {
                        tImg.dataset.ezFbDone = "1";
                        tImg.src = buildEzInputImageUrl(rawVal);
                    } else {
                        tImg.style.display = "none";
                        thumbBox.innerHTML = isVid ? EZ_VID_BADGE_SVG : EZ_IMG_BADGE_SVG;
                    }
                };
                if (thumbObserver) {
                    tImg.dataset.ezThumbSrc = thumbUrl;
                    thumbObserver.observe(tImg);
                } else {
                    tImg.src = thumbUrl;
                }
                metaRow.innerHTML = isVid ? EZ_VID_BADGE_SVG : EZ_IMG_BADGE_SVG;
                const cachedDim = EZ_MEDIA_DIM_CACHE.get(rawVal);
                dimSpan.textContent = cachedDim || (isVid ? ezUi("picker.video", "Video") : "…");
                metaRow.appendChild(dimSpan);
                thumbBox.appendChild(tImg);
            } else {
                thumbBox.innerHTML = `<span style="font-size:14px;color:#9ca3af;">📄</span>`;
                dimSpan.textContent = ezUi("picker.media_file", "Media file");
                metaRow.appendChild(dimSpan);
            }

            infoCol.appendChild(nameSpan);
            infoCol.appendChild(metaRow);
            row.appendChild(thumbBox);
            row.appendChild(infoCol);

            row.addEventListener("mouseenter", () => {
                activeIdx = idx;
                highlightActiveRow();
                if (!isNone) showEzMenuHoverLoupe(rawVal, pop.getBoundingClientRect());
                else hideEzMenuHoverLoupe();
            });
            row.addEventListener("mouseleave", () => hideEzMenuHoverLoupe());
            row.addEventListener("mousedown", (mEv) => {
                mEv.preventDefault();
                mEv.stopPropagation();
                commitChoice(rawVal);
            });
            frag.appendChild(row);
        });
        listWrap.appendChild(frag);
    };

    filterInput.addEventListener("input", () => {
        activeIdx = 0;
        renderRows(true);
    });
    filterInput.addEventListener("keydown", (kEv) => {
        if (kEv.key === "Escape") {
            kEv.preventDefault();
            kEv.stopPropagation();
            closeEzThumbnailMediaPicker();
        } else if (kEv.key === "ArrowDown") {
            kEv.preventDefault();
            if (visibleChoices.length > 0) {
                activeIdx = (activeIdx + 1) % visibleChoices.length;
                highlightActiveRow();
                const actEl = listWrap.querySelector(`[data-idx="${activeIdx}"]`);
                if (actEl && actEl.scrollIntoView) actEl.scrollIntoView({ block: "nearest" });
            }
        } else if (kEv.key === "ArrowUp") {
            kEv.preventDefault();
            if (visibleChoices.length > 0) {
                activeIdx = (activeIdx - 1 + visibleChoices.length) % visibleChoices.length;
                highlightActiveRow();
                const actEl = listWrap.querySelector(`[data-idx="${activeIdx}"]`);
                if (actEl && actEl.scrollIntoView) actEl.scrollIntoView({ block: "nearest" });
            }
        } else if (kEv.key === "Enter") {
            kEv.preventDefault();
            if (visibleChoices[activeIdx] !== undefined) {
                commitChoice(visibleChoices[activeIdx]);
            }
        }
    });

    const onOutsidePointer = (pEv) => {
        if (!pop.contains(pEv.target)) {
            closeEzThumbnailMediaPicker();
        }
    };
    setTimeout(() => document.addEventListener("pointerdown", onOutsidePointer, true), 15);
    EZ_ACTIVE_THUMB_PICKER_CLEANUP = () => {
        disconnectThumbObserver();
        document.removeEventListener("pointerdown", onOutsidePointer, true);
    };

    renderRows(true);
    placePopover();
    requestAnimationFrame(() => {
        placePopover();
        filterInput.focus();
        const selEl = listWrap.querySelector(`[data-idx="${activeIdx}"]`);
        if (selEl && selEl.scrollIntoView) selEl.scrollIntoView({ block: "nearest" });
    });

    syncEzLiveInputMediaFromServer(false).then(() => {
        if (pop.isConnected) renderRows(false);
    }).catch(() => {});
}

export function installEzGlobalMediaSyncAndThumbnailMenu() {
    if (window._ezGlobalMediaSyncInstalled) return;
    window._ezGlobalMediaSyncInstalled = true;
    ensureEzMediaDropdownStyles();

    if (api && typeof api.fetchApi === "function" && !api._ezUploadSyncWrapped) {
        api._ezUploadSyncWrapped = true;
        const origFetchApi = api.fetchApi.bind(api);
        api.fetchApi = async function (route, options) {
            const resp = await origFetchApi(route, options);
            try {
                if (resp && resp.status === 200 && /\/upload\/image\b/i.test(String(route || ""))) {
                    resp.clone().json().then(data => {
                        if (data && data.name) {
                            const uploadedPath = data.subfolder ? `${data.subfolder}/${data.name}` : data.name;
                            broadcastEzUploadedMediaToGraph(uploadedPath);
                            syncEzLiveInputMediaFromServer(true);
                        }
                    }).catch(() => {});
                }
            } catch (e) {}
            return resp;
        };
    }

    ezRegisterManagedListener(window, "focus", () => {
        syncEzLiveInputMediaFromServer(false);
    }, false, "ez_media_sync_window_focus");

    ezRegisterManagedListener(document, "pointerdown", (ev) => {
        try {
            if (ev.button !== 0) return;
            const tgt = ev.target instanceof HTMLElement ? ev.target : null;
            if (tgt && tgt.closest("#ez-thumb-media-picker-popover")) return;
            if (!tgt || !tgt.closest(EZ_DROPDOWN_CONTAINER_SEL)) {
                hideEzMenuHoverLoupe();
            }
            const cv = app && app.canvas;
            const n = cv && cv.node_over;
            if (!n || !Array.isArray(n.widgets)) return;
            const bType = stripEzEditionSuffix(n.type);
            const is13 = (bType === "EZCinematrixOmniReferenceLoader" || bType === "EZ_13_Cinematrix_Omni_Reference_Loader");
            const is01 = (bType === "EZCinematrixCanvasIngest");
            if (!is13 && !is01) return;
            const slotCandidates = is13 ? EZ_OMNI_ALL_SLOT_NAMES : ["source_image"];
            if (tgt) {
                const domSlotEl = tgt.closest("[data-widget-name]");
                const domSlotName = domSlotEl ? String(domSlotEl.getAttribute("data-widget-name") || "") : "";
                if (domSlotName && slotCandidates.includes(domSlotName)) {
                    const wDom = n.widgets.find(x => x && x.name === domSlotName);
                    if (wDom) {
                        EZ_ACTIVE_MEDIA_PICKER_CTX = { node: n, widget: wDom, slotName: domSlotName, ts: Date.now() };
                        ev.preventDefault();
                        ev.stopPropagation();
                        openEzThumbnailMediaPicker(n, wDom, domSlotName, domSlotEl.getBoundingClientRect());
                        return;
                    }
                }
            }
            if (cv.graph_mouse && Array.isArray(n.pos) && (!tgt || tgt.tagName === "CANVAS")) {
                const localX = cv.graph_mouse[0] - n.pos[0];
                const localY = cv.graph_mouse[1] - n.pos[1];
                const nodeW = Array.isArray(n.size) ? n.size[0] : 420;
                if (localX >= 8 && localX <= nodeW - 8) {
                    for (const sName of slotCandidates) {
                        const w = n.widgets.find(x => x && x.name === sName);
                        if (w && typeof w.last_y === "number" && localY >= w.last_y - 2 && localY <= w.last_y + 22) {
                            EZ_ACTIVE_MEDIA_PICKER_CTX = { node: n, widget: w, slotName: sName, ts: Date.now() };
                            ev.preventDefault();
                            ev.stopPropagation();
                            openEzThumbnailMediaPicker(n, w, sName, ev);
                            return;
                        }
                    }
                }
            }
        } catch (e) {}
    }, true, "ez_media_picker_doc_pointerdown");

    let rafPendingMenus = new Set();
    let rafScheduled = false;
    const flushPendingMenus = () => {
        rafScheduled = false;
        const batch = Array.from(rafPendingMenus);
        rafPendingMenus.clear();
        for (const mEl of batch) {
            if (mEl && mEl.isConnected) decorateEzMediaContextMenu(mEl);
        }
    };
    const queueMenuDecorate = (el) => {
        if (!el || !(el instanceof HTMLElement)) return;
        rafPendingMenus.add(el);
        if (!rafScheduled) {
            rafScheduled = true;
            requestAnimationFrame(flushPendingMenus);
        }
    };

    const obs = new MutationObserver((mutations) => {
        let checkClose = false;
        for (const m of mutations) {
            if (m.target instanceof HTMLElement) {
                const parentMenu = m.target.closest && m.target.closest(EZ_DROPDOWN_CONTAINER_SEL);
                if (parentMenu) queueMenuDecorate(parentMenu);
            }
            for (const added of m.addedNodes) {
                if (!(added instanceof HTMLElement)) continue;
                const directMenu = (added.matches && added.matches(EZ_DROPDOWN_CONTAINER_SEL))
                    ? added
                    : (added.closest && added.closest(EZ_DROPDOWN_CONTAINER_SEL));
                if (directMenu) {
                    queueMenuDecorate(directMenu);
                } else if (added.querySelectorAll) {
                    added.querySelectorAll(EZ_DROPDOWN_CONTAINER_SEL).forEach(queueMenuDecorate);
                }
            }
            if (m.removedNodes && m.removedNodes.length > 0) checkClose = true;
        }
        if (checkClose && !document.querySelector(EZ_DROPDOWN_CONTAINER_SEL)) {
            hideEzMenuHoverLoupe();
        }
    });
    obs.observe(document.body, { childList: true, subtree: true });
    setTimeout(() => syncEzLiveInputMediaFromServer(true), 450);
}

// OMNI-REFERENCE [13] 5-SLOT VISUAL PREVIEW STUDIO (Main Figure [1] + 4 Secondary Thumbnails [2][3][4][5] Lined Up Underneath)
export function mountEzOmniReferencePreviewStrip(node) {
    if (!node) return;
    if (node._ezOmniPreviewDom) {
        if (typeof node._ezOrderOmniSlotWidgets === "function") node._ezOrderOmniSlotWidgets();
        if (typeof node._ezRefreshOmniPreviews === "function") node._ezRefreshOmniPreviews();
        return;
    }
    const wrap = document.createElement("div");
    wrap.style.cssText = "background:#08090d;border:1px solid rgba(34,211,238,0.35);border-radius:6px;padding:6px;margin-top:4px;font-family:monospace;color:#e2e8f0;display:flex;flex-direction:column;gap:6px;box-sizing:border-box;width:100%;";
    wrap.innerHTML = `
      <div class="ez-omni-s1-card" style="display:flex;flex-direction:column;align-items:center;background:#050608;border:1px solid #1e293b;border-radius:5px;padding:4px;position:relative;">
        <div style="width:100%;display:flex;justify-content:space-between;align-items:center;margin-bottom:3px;padding:0 2px;gap:4px;">
          <span class="ez-omni-s1-badge" style="font-size:9.5px;color:#22d3ee;font-weight:bold;"></span>
          <div style="display:flex;align-items:center;gap:4px;">
            <span class="ez-omni-s1-dim" style="font-size:9px;color:#94a3b8;">—</span>
            <button class="ez-omni-up-btn ez-omni-s1-up" data-slot="slot1_master_image" style="background:#0369a1;color:#f8fafc;border:1px solid #38bdf8;border-radius:3px;padding:1px 5px;font-size:8.5px;cursor:pointer;font-family:monospace;"></button>
            <button class="ez-omni-clr-btn" data-slot="slot1_master_image" style="background:#1e293b;color:#f87171;border:1px solid #334155;border-radius:3px;padding:1px 4px;font-size:8.5px;cursor:pointer;">✕</button>
          </div>
        </div>
        <img class="ez-omni-s1-img" style="width:100%;max-height:220px;object-fit:contain;background:#000;border-radius:4px;display:none;cursor:pointer;" />
        <div class="ez-omni-s1-empty" style="height:110px;width:100%;display:flex;align-items:center;justify-content:center;background:#090a10;border:1px dashed #1e293b;border-radius:4px;color:#64748b;font-size:10px;cursor:pointer;text-align:center;padding:4px;box-sizing:border-box;"></div>
      </div>
      <div style="display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:5px;width:100%;">
        <div class="ez-omni-subcard" data-slot="slot2_person_image" style="background:#050608;border:1px solid #1e293b;border-radius:5px;padding:4px;display:flex;flex-direction:column;align-items:center;gap:3px;">
          <div style="width:100%;display:flex;justify-content:space-between;align-items:center;">
            <span class="ez-omni-s2-badge" style="font-size:8px;color:#c084fc;font-weight:bold;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;"></span>
            <div style="display:flex;gap:2px;">
              <button class="ez-omni-up-btn" data-slot="slot2_person_image" style="background:#1e293b;color:#38bdf8;border:1px solid #334155;border-radius:3px;padding:0 3px;font-size:8px;cursor:pointer;">📂</button>
              <button class="ez-omni-clr-btn" data-slot="slot2_person_image" style="background:#1e293b;color:#f87171;border:1px solid #334155;border-radius:3px;padding:0 3px;font-size:8px;cursor:pointer;">✕</button>
            </div>
          </div>
          <img class="ez-omni-sub-img" style="width:100%;height:86px;object-fit:contain;background:#000;border-radius:3px;display:none;cursor:pointer;" />
          <div class="ez-omni-sub-empty ez-omni-s2-empty" style="width:100%;height:86px;display:flex;align-items:center;justify-content:center;background:#090a10;border:1px dashed #1e293b;border-radius:3px;color:#475569;font-size:8px;text-align:center;cursor:pointer;white-space:pre-line;"></div>
          <div class="ez-omni-sub-meta" style="font-size:7.5px;color:#94a3b8;width:100%;text-align:center;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">None</div>
        </div>
        <div class="ez-omni-subcard" data-slot="slot3_clothing_image" style="background:#050608;border:1px solid #1e293b;border-radius:5px;padding:4px;display:flex;flex-direction:column;align-items:center;gap:3px;">
          <div style="width:100%;display:flex;justify-content:space-between;align-items:center;">
            <span class="ez-omni-s3-badge" style="font-size:8px;color:#38bdf8;font-weight:bold;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;"></span>
            <div style="display:flex;gap:2px;">
              <button class="ez-omni-up-btn" data-slot="slot3_clothing_image" style="background:#1e293b;color:#38bdf8;border:1px solid #334155;border-radius:3px;padding:0 3px;font-size:8px;cursor:pointer;">📂</button>
              <button class="ez-omni-clr-btn" data-slot="slot3_clothing_image" style="background:#1e293b;color:#f87171;border:1px solid #334155;border-radius:3px;padding:0 3px;font-size:8px;cursor:pointer;">✕</button>
            </div>
          </div>
          <img class="ez-omni-sub-img" style="width:100%;height:86px;object-fit:contain;background:#000;border-radius:3px;display:none;cursor:pointer;" />
          <div class="ez-omni-sub-empty ez-omni-s3-empty" style="width:100%;height:86px;display:flex;align-items:center;justify-content:center;background:#090a10;border:1px dashed #1e293b;border-radius:3px;color:#475569;font-size:8px;text-align:center;cursor:pointer;white-space:pre-line;"></div>
          <div class="ez-omni-sub-meta" style="font-size:7.5px;color:#94a3b8;width:100%;text-align:center;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">None</div>
        </div>
        <div class="ez-omni-subcard" data-slot="slot4_background_image" style="background:#050608;border:1px solid #1e293b;border-radius:5px;padding:4px;display:flex;flex-direction:column;align-items:center;gap:3px;">
          <div style="width:100%;display:flex;justify-content:space-between;align-items:center;">
            <span class="ez-omni-s4-badge" style="font-size:8px;color:#34d399;font-weight:bold;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;"></span>
            <div style="display:flex;gap:2px;">
              <button class="ez-omni-up-btn" data-slot="slot4_background_image" style="background:#1e293b;color:#38bdf8;border:1px solid #334155;border-radius:3px;padding:0 3px;font-size:8px;cursor:pointer;">📂</button>
              <button class="ez-omni-clr-btn" data-slot="slot4_background_image" style="background:#1e293b;color:#f87171;border:1px solid #334155;border-radius:3px;padding:0 3px;font-size:8px;cursor:pointer;">✕</button>
            </div>
          </div>
          <img class="ez-omni-sub-img" style="width:100%;height:86px;object-fit:contain;background:#000;border-radius:3px;display:none;cursor:pointer;" />
          <div class="ez-omni-sub-empty ez-omni-s4-empty" style="width:100%;height:86px;display:flex;align-items:center;justify-content:center;background:#090a10;border:1px dashed #1e293b;border-radius:3px;color:#475569;font-size:8px;text-align:center;cursor:pointer;white-space:pre-line;"></div>
          <div class="ez-omni-sub-meta" style="font-size:7.5px;color:#94a3b8;width:100%;text-align:center;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">None</div>
        </div>
        <div class="ez-omni-subcard" data-slot="slot5_reference_video" data-kind="video" style="background:#050608;border:1px solid #1e293b;border-radius:5px;padding:4px;display:flex;flex-direction:column;align-items:center;gap:3px;">
          <div style="width:100%;display:flex;justify-content:space-between;align-items:center;">
            <span class="ez-omni-s5-badge" style="font-size:8px;color:#fbbf24;font-weight:bold;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;"></span>
            <div style="display:flex;gap:2px;">
              <button class="ez-omni-up-btn" data-slot="slot5_reference_video" style="background:#1e293b;color:#fbbf24;border:1px solid #334155;border-radius:3px;padding:0 3px;font-size:8px;cursor:pointer;">📂</button>
              <button class="ez-omni-clr-btn" data-slot="slot5_reference_video" style="background:#1e293b;color:#f87171;border:1px solid #334155;border-radius:3px;padding:0 3px;font-size:8px;cursor:pointer;">✕</button>
            </div>
          </div>
          <video class="ez-omni-sub-vid" muted loop autoplay playsinline style="width:100%;height:86px;object-fit:contain;background:#000;border-radius:3px;display:none;cursor:pointer;"></video>
          <img class="ez-omni-sub-img" style="width:100%;height:86px;object-fit:contain;background:#000;border-radius:3px;display:none;cursor:pointer;" />
          <div class="ez-omni-sub-empty ez-omni-s5-empty" style="width:100%;height:86px;display:flex;align-items:center;justify-content:center;background:#090a10;border:1px dashed #1e293b;border-radius:3px;color:#475569;font-size:8px;text-align:center;cursor:pointer;white-space:pre-line;"></div>
          <div class="ez-omni-sub-meta" style="font-size:7.5px;color:#94a3b8;width:100%;text-align:center;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">None</div>
        </div>
      </div>
      <input type="file" class="ez-omni-hidden-file" accept=".mp4,.mkv,.webp,.mov,.webm,.avi,.gif,image/png,image/jpeg,image/webp,video/mp4,video/x-matroska,video/webm,video/quicktime" style="display:none;" />
    `;
    forwardRightClickToNode(wrap, node);
    node._ezOmniPreviewDom = wrap;

    const s1Img = wrap.querySelector(".ez-omni-s1-img");
    const s1Empty = wrap.querySelector(".ez-omni-s1-empty");
    const s1Dim = wrap.querySelector(".ez-omni-s1-dim");
    const fileInput = wrap.querySelector(".ez-omni-hidden-file");
    let pendingUploadSlot = "slot1_master_image";

    const applyOmniLocaleStrings = () => {
        const setTxt = (sel, txt) => { const el = wrap.querySelector(sel); if (el) el.textContent = txt; };
        setTxt(".ez-omni-s1-badge", `🎯 ${ezTr("omni.slot1_badge", "[1] MAIN IMAGE // MASTER COMPOSITE")}`);
        setTxt(".ez-omni-s2-badge", `👤 ${ezTr("omni.slot2_badge", "[2] PERSON")}`);
        setTxt(".ez-omni-s3-badge", `👗 ${ezTr("omni.slot3_badge", "[3] CLOTHING")}`);
        setTxt(".ez-omni-s4-badge", `🌆 ${ezTr("omni.slot4_badge", "[4] BACKGROUND")}`);
        setTxt(".ez-omni-s5-badge", `🎬 ${ezTr("omni.slot5_badge", "[5] VIDEO")}`);
        setTxt(".ez-omni-s1-up", ezTr("omni.upload_btn", "📂 Upload"));
        setTxt(".ez-omni-s1-empty", ezTr("omni.empty_slot1", "+ Click here or select an image above"));
        setTxt(".ez-omni-s2-empty", ezTr("omni.empty_person", "+ Select / Load\nPerson"));
        setTxt(".ez-omni-s3-empty", ezTr("omni.empty_clothing", "+ Select / Load\nClothing"));
        setTxt(".ez-omni-s4-empty", ezTr("omni.empty_background", "+ Select / Load\nBackground"));
        setTxt(".ez-omni-s5-empty", ezTr("omni.empty_video", "+ Select / Load\nMP4 / MOV / WEBP"));
        const upTip = ezUi("omni.upload_tip", "Upload file to slot");
        const clrTip = ezUi("omni.clear_tip", "Clear slot (None)");
        const pickTip = ezUi("omni.pick_tip", "Click to pick or upload media");
        wrap.querySelectorAll(".ez-omni-up-btn").forEach(b => { b.title = upTip; });
        wrap.querySelectorAll(".ez-omni-clr-btn").forEach(b => { b.title = clrTip; });
        if (s1Img) s1Img.title = pickTip;
        wrap.querySelectorAll(".ez-omni-sub-img, .ez-omni-sub-vid").forEach(el => { el.title = pickTip; });
    };
    node._ezRefreshOmniLocale = applyOmniLocaleStrings;
    applyOmniLocaleStrings();

    s1Img.onload = () => {
        s1Dim.textContent = `${s1Img.naturalWidth} × ${s1Img.naturalHeight}`;
    };

    const getSlotVal = (slotName) => {
        if (!Array.isArray(node.widgets)) return "None";
        const w = node.widgets.find(x => x && x.name === slotName);
        return w ? String(w.value || "None") : "None";
    };

    const setSlotVal = (slotName, newVal, isUserAction = true) => {
        if (!Array.isArray(node.widgets)) return;
        if (newVal && newVal !== "None") {
            broadcastEzUploadedMediaToGraph(newVal);
            if (isUserAction && !isEzGraphRestoring(node)) {
                ensureEz01CanvasIngestReferenceMode(node, { explicitUserAction: true });
            }
        }
        const targetSlots = slotName === "slot5_reference_video"
            ? ["slot5_reference_video"]
            : EZ_OMNI_IMAGE_SLOT_NAMES;
        for (const sName of targetSlots) {
            const sw = node.widgets.find(x => x && x.name === sName);
            if (sw && sw.options && Array.isArray(sw.options.values) && newVal && !sw.options.values.includes(newVal)) {
                sw.options.values.push(newVal);
            }
        }
        const w = node.widgets.find(x => x && x.name === slotName);
        if (w) {
            w.value = newVal;
            if (typeof w.callback === "function") {
                try { w.callback(newVal); } catch (e) {}
            }
        }
        refreshOmniPreviews();
    };
    node._ezSetOmniSlotValue = setSlotVal;

    const triggerUploadForSlot = (slotKey) => {
        pendingUploadSlot = slotKey || "slot1_master_image";
        if (pendingUploadSlot === "slot5_reference_video") {
            fileInput.accept = ".mp4,.mkv,.webp,.mov,.webm,.avi,.gif,video/mp4,video/x-matroska,image/webp,video/webm,video/quicktime,video/x-msvideo,video/*,image/gif";
        } else {
            fileInput.accept = ".png,.jpg,.jpeg,.webp,.bmp,.gif,image/png,image/jpeg,image/webp,image/bmp,image/gif";
        }
        fileInput.value = "";
        fileInput.click();
    };
    node._ezTriggerOmniSlotUpload = triggerUploadForSlot;

    const ensureAndOrderOmniSlotWidgets = () => {
        if (!Array.isArray(node.widgets) || typeof node.addWidget !== "function") return;
        const legacyBtnNames = new Set(EZ_OMNI_UPLOAD_BTN_SPECS.map(s => s.btnName));
        let dockW = node.widgets.find(x => x && x.name === "ez_omni_ref_preview_dock");
        if (!dockW && typeof node.addDOMWidget === "function") {
            dockW = node.addDOMWidget("ez_omni_ref_preview_dock", "div", wrap, { serialize: false, hideOnZoom: false });
            if (dockW) {
                dockW.serialize = false;
                dockW.options = Object.assign({}, dockW.options || {}, { serialize: false, hideOnZoom: false });
                dockW.computeSize = (w) => [w, 368];
            }
        }
        const reordered = [];
        for (const w of node.widgets) {
            if (!w || w === dockW || legacyBtnNames.has(w.name) || (w.name === "upload" && w.type === "button")) continue;
            reordered.push(w);
        }
        if (dockW) reordered.push(dockW);
        node.widgets = reordered;
        for (const hookSlot of ["slot1_master_image", "slot2_person_image", "slot3_clothing_image", "slot4_background_image", "slot5_reference_video", "h3_refpack_file", "h3_refmod_file"]) {
            const hw = node.widgets.find(x => x && x.name === hookSlot);
            if (hw && !hw._ezAutoI2IHooked) {
                hw._ezAutoI2IHooked = true;
                const origSlotCb = hw.callback;
                hw.callback = function (val) {
                    const resCb = origSlotCb ? origSlotCb.apply(this, arguments) : undefined;
                    if (typeof node._ezRefreshOmniPreviews === "function") {
                        setTimeout(() => node._ezRefreshOmniPreviews(), 10);
                    }
                    return resCb;
                };
            }
        }
    };
    node._ezOrderOmniSlotWidgets = ensureAndOrderOmniSlotWidgets;
    ensureAndOrderOmniSlotWidgets();

    const refreshOmniPreviews = () => {
        node.imgs = null;
        node.imageIndex = null;
        const v1 = getSlotVal("slot1_master_image");
        const u1 = buildEzInputImageUrl(v1);
        if (u1) {
            s1Img.style.display = "block";
            s1Empty.style.display = "none";
            if (s1Img.dataset.rawVal !== v1) {
                s1Img.dataset.rawVal = v1;
                s1Img.src = u1;
            }
            getCachedEzThumbImage(v1);
        } else {
            s1Img.style.display = "none";
            s1Empty.style.display = "flex";
            s1Dim.textContent = "None";
            s1Img.dataset.rawVal = "";
        }

        const subCards = wrap.querySelectorAll(".ez-omni-subcard");
        subCards.forEach(card => {
            const slotKey = card.getAttribute("data-slot");
            const isVideoSlot = card.getAttribute("data-kind") === "video" || slotKey === "slot5_reference_video";
            const val = getSlotVal(slotKey);
            const url = buildEzInputImageUrl(val);
            const vidEl = card.querySelector(".ez-omni-sub-vid");
            const imgEl = card.querySelector(".ez-omni-sub-img");
            const emptyEl = card.querySelector(".ez-omni-sub-empty");
            const metaEl = card.querySelector(".ez-omni-sub-meta");
            if (url) {
                const cleanVal = String(val).replace(/\s+\[(input|output|temp)\]$/i, "");
                const shortName = cleanVal.split(/[\\/]/).pop();
                const isAnimImg = /\.(gif|webp|png|jpg|jpeg|bmp)$/i.test(shortName);
                if (isVideoSlot && vidEl && !isAnimImg) {
                    if (imgEl) imgEl.style.display = "none";
                    emptyEl.style.display = "none";
                    vidEl.style.display = "block";
                    if (vidEl.dataset.rawVal !== val) {
                        vidEl.dataset.rawVal = val;
                        metaEl.textContent = shortName;
                        vidEl.onloadedmetadata = () => {
                            metaEl.textContent = `${vidEl.videoWidth}×${vidEl.videoHeight} · ${shortName}`;
                        };
                        vidEl.src = url;
                        try {
                            vidEl.load();
                            const p = vidEl.play();
                            if (p && typeof p.catch === "function") p.catch(() => {});
                        } catch (e) {}
                    }
                } else {
                    if (vidEl) {
                        vidEl.style.display = "none";
                        vidEl.dataset.rawVal = "";
                    }
                    imgEl.style.display = "block";
                    emptyEl.style.display = "none";
                    getCachedEzThumbImage(val);
                    if (imgEl.dataset.rawVal !== val) {
                        imgEl.dataset.rawVal = val;
                        metaEl.textContent = shortName;
                        imgEl.onload = () => {
                            metaEl.textContent = `${imgEl.naturalWidth}×${imgEl.naturalHeight} · ${shortName}`;
                        };
                        imgEl.src = url;
                    }
                }
            } else {
                if (vidEl) {
                    try { vidEl.pause(); } catch (e) {}
                    vidEl.removeAttribute("src");
                    vidEl.style.display = "none";
                    vidEl.dataset.rawVal = "";
                }
                if (imgEl) {
                    imgEl.style.display = "none";
                    imgEl.dataset.rawVal = "";
                }
                emptyEl.style.display = "flex";
                metaEl.textContent = "None";
            }
        });
        if (node.size[1] < 1090) {
            node.setSize([Math.max(node.size[0], 460), 1090]);
        }
        if (app.graph) app.graph.setDirtyCanvas(true, true);
    };

    node._ezRefreshOmniPreviews = refreshOmniPreviews;

    const openOmniSlotPicker = (ev, slotKey) => {
        if (ev) {
            ev.preventDefault();
            ev.stopPropagation();
        }
        const w = Array.isArray(node.widgets) ? node.widgets.find(x => x && x.name === slotKey) : null;
        if (w) openEzThumbnailMediaPicker(node, w, slotKey, ev);
    };

    if (s1Img) s1Img.onclick = (ev) => openOmniSlotPicker(ev, "slot1_master_image");
    if (s1Empty) s1Empty.onclick = (ev) => openOmniSlotPicker(ev, "slot1_master_image");

    wrap.querySelectorAll(".ez-omni-up-btn").forEach(btn => {
        btn.onclick = (e) => {
            e.stopPropagation();
            triggerUploadForSlot(btn.getAttribute("data-slot"));
        };
    });
    wrap.querySelectorAll(".ez-omni-clr-btn").forEach(btn => {
        btn.onclick = (e) => {
            e.stopPropagation();
            setSlotVal(btn.getAttribute("data-slot"), "None");
        };
    });
    wrap.querySelectorAll(".ez-omni-subcard").forEach(card => {
        const slotKey = card.getAttribute("data-slot");
        const vidEl = card.querySelector(".ez-omni-sub-vid");
        const imgEl = card.querySelector(".ez-omni-sub-img");
        const emptyEl = card.querySelector(".ez-omni-sub-empty");
        if (vidEl) vidEl.onclick = (ev) => openOmniSlotPicker(ev, slotKey);
        if (imgEl) imgEl.onclick = (ev) => openOmniSlotPicker(ev, slotKey);
        if (emptyEl) emptyEl.onclick = (ev) => openOmniSlotPicker(ev, slotKey);
    });

    fileInput.onchange = async () => {
        if (!fileInput.files || !fileInput.files.length) return;
        const file = fileInput.files[0];
        const isVidFile = /\.(mp4|mkv|mov|webm|avi)$/i.test(file.name || "");
        const targetSlot = isVidFile ? "slot5_reference_video" : pendingUploadSlot;
        await uploadFileToEzNodeSlot(file, node, targetSlot);
    };

    if (Array.isArray(node.widgets)) {
        for (const sName of EZ_OMNI_ALL_SLOT_NAMES) {
            const w = node.widgets.find(x => x && x.name === sName);
            if (w && !w._ezOmniPreviewHooked) {
                w._ezOmniPreviewHooked = true;
                const origCb = w.callback;
                w.callback = function () {
                    const r = origCb ? origCb.apply(this, arguments) : undefined;
                    setTimeout(() => refreshOmniPreviews(), 10);
                    return r;
                };
            }
        }
    }
    const origDrawBg = node.onDrawBackground;
    node.onDrawBackground = function () {
        this.imgs = null;
        this.imageIndex = null;
        return origDrawBg ? origDrawBg.apply(this, arguments) : undefined;
    };
    syncEzLiveInputMediaFromServer(false);
    refreshOmniPreviews();
}

export function mountEzCanvasIngestPreviewCard(node) {
    if (!node) return;
    if (node._ezCanvas01PreviewDom) {
        if (typeof node._ezRefreshCanvasIngestPreview === "function") node._ezRefreshCanvasIngestPreview();
        return;
    }
    const wrap = document.createElement("div");
    wrap.style.cssText = "background:#08090d;border:1px solid rgba(56,189,248,0.32);border-radius:6px;padding:6px;margin-top:4px;font-family:monospace;color:#e2e8f0;display:flex;flex-direction:column;gap:4px;box-sizing:border-box;width:100%;";
    wrap.innerHTML = `
      <div style="width:100%;display:flex;justify-content:space-between;align-items:center;gap:4px;">
        <span class="ez-c01-title" style="font-size:9.5px;color:#38bdf8;font-weight:bold;"></span>
        <div style="display:flex;align-items:center;gap:5px;">
          <span class="ez-c01-dim" style="font-size:9.5px;color:#94a3b8;font-variant-numeric:tabular-nums;">None</span>
          <button type="button" class="ez-c01-up-btn" style="background:#0369a1;color:#f8fafc;border:1px solid #38bdf8;border-radius:3px;padding:1px 6px;font-size:8.5px;cursor:pointer;font-family:monospace;"></button>
          <button type="button" class="ez-c01-clr-btn" style="background:#1e293b;color:#f87171;border:1px solid #334155;border-radius:3px;padding:1px 5px;font-size:8.5px;cursor:pointer;">✕</button>
        </div>
      </div>
      <img class="ez-c01-img" style="width:100%;max-height:220px;object-fit:contain;background:#020305;border-radius:4px;display:none;cursor:pointer;" />
      <div class="ez-c01-empty" style="height:46px;width:100%;display:flex;align-items:center;justify-content:center;background:#090a10;border:1px dashed #1e293b;border-radius:4px;color:#64748b;font-size:9.5px;cursor:pointer;text-align:center;"></div>
      <input type="file" class="ez-c01-file" accept=".png,.jpg,.jpeg,.webp,.bmp,.gif,image/png,image/jpeg,image/webp,image/bmp,image/gif" style="display:none;" />
    `;
    forwardRightClickToNode(wrap, node);
    node._ezCanvas01PreviewDom = wrap;

    const titleEl = wrap.querySelector(".ez-c01-title");
    const imgEl = wrap.querySelector(".ez-c01-img");
    const emptyEl = wrap.querySelector(".ez-c01-empty");
    const dimEl = wrap.querySelector(".ez-c01-dim");
    const upBtn = wrap.querySelector(".ez-c01-up-btn");
    const clrBtn = wrap.querySelector(".ez-c01-clr-btn");
    const fileIn = wrap.querySelector(".ez-c01-file");
    let dockW = null;

    const applyCanvas01LocaleStrings = () => {
        if (titleEl) titleEl.textContent = ezTr("canvas01.preview_title", "🖼️ SOURCE IMAGE PREVIEW ([01] I2I / I2V)");
        if (upBtn) upBtn.textContent = ezTr("omni.upload_btn", "📂 Upload");
        if (clrBtn) clrBtn.title = ezUi("omni.clear_tip", "Clear source_image (None)");
        if (imgEl) imgEl.title = ezUi("omni.pick_tip", "Click to pick or upload source_image");
        if (emptyEl) emptyEl.textContent = ezTr("canvas01.empty_hint", "+ Select in source_image or click here (choose file to upload)");
    };
    node._ezRefreshCanvas01Locale = applyCanvas01LocaleStrings;
    applyCanvas01LocaleStrings();

    if (typeof node.addDOMWidget === "function") {
        dockW = node.addDOMWidget("ez_canvas01_preview_dock", "div", wrap, { serialize: false, hideOnZoom: false });
        if (dockW) {
            dockW.serialize = false;
            dockW.options = Object.assign({}, dockW.options || {}, { serialize: false, hideOnZoom: false });
            dockW.computeSize = (w) => [w, imgEl.style.display === "block" ? 256 : 78];
        }
    }

    const triggerUpload = () => {
        fileIn.value = "";
        fileIn.click();
    };

    const refreshPreview = () => {
        node.imgs = null;
        node.imageIndex = null;
        const wSrc = Array.isArray(node.widgets) ? node.widgets.find(x => x && x.name === "source_image") : null;
        const val = wSrc ? String(wSrc.value || "None").trim() : "None";
        const url = buildEzInputImageUrl(val);
        if (url && val !== "None") {
            imgEl.style.display = "block";
            emptyEl.style.display = "none";
            const cDim = EZ_MEDIA_DIM_CACHE.get(val);
            if (cDim) dimEl.textContent = cDim;
            if (imgEl.dataset.rawVal !== val) {
                imgEl.dataset.rawVal = val;
                imgEl.src = url;
            }
            getCachedEzThumbImage(val);
        } else {
            imgEl.style.display = "none";
            emptyEl.style.display = "flex";
            dimEl.textContent = "None";
            imgEl.dataset.rawVal = "";
        }
        if (app && app.graph) app.graph.setDirtyCanvas(true, true);
    };
    node._ezRefreshCanvasIngestPreview = refreshPreview;

    imgEl.onload = () => {
        if (imgEl.naturalWidth > 0 && imgEl.naturalHeight > 0) {
            const dTxt = `${imgEl.naturalWidth}×${imgEl.naturalHeight}`;
            dimEl.textContent = dTxt;
            if (imgEl.dataset.rawVal) EZ_MEDIA_DIM_CACHE.set(imgEl.dataset.rawVal, dTxt);
        }
    };
    const openC01Picker = (ev) => {
        if (ev) {
            ev.preventDefault();
            ev.stopPropagation();
        }
        const wSrc = Array.isArray(node.widgets) ? node.widgets.find(x => x && x.name === "source_image") : null;
        if (wSrc) openEzThumbnailMediaPicker(node, wSrc, "source_image", ev);
    };
    imgEl.onclick = openC01Picker;
    emptyEl.onclick = openC01Picker;
    upBtn.onclick = (e) => { e.stopPropagation(); triggerUpload(); };
    clrBtn.onclick = (e) => {
        e.stopPropagation();
        const wSrc = Array.isArray(node.widgets) ? node.widgets.find(x => x && x.name === "source_image") : null;
        if (wSrc) {
            wSrc.value = "None";
            if (typeof wSrc.callback === "function") {
                try { wSrc.callback("None"); } catch (err) {}
            }
        }
        refreshPreview();
    };
    fileIn.onchange = async () => {
        const f = fileIn.files && fileIn.files[0];
        if (!f) return;
        await uploadFileToEzNodeSlot(f, node, "source_image");
        const wGen = Array.isArray(node.widgets) ? node.widgets.find(x => x && x.name === "generation_mode") : null;
        if (wGen && wGen.options && Array.isArray(wGen.options.values)) {
            const i2iOpt = wGen.options.values.find(v => String(v).toUpperCase().startsWith("I2I"));
            if (i2iOpt) wGen.value = i2iOpt;
        }
        refreshPreview();
    };

    if (Array.isArray(node.widgets)) {
        const reordered = [];
        for (const w of node.widgets) {
            if (!w || w === dockW || ((w.name === "upload" || w.name === "ez_c01_upload_btn") && w.type === "button")) continue;
            reordered.push(w);
        }
        if (dockW) reordered.push(dockW);
        node.widgets = reordered;

        const wSrc = node.widgets.find(x => x && x.name === "source_image");
        if (wSrc && !wSrc._ezC01PreviewHooked) {
            wSrc._ezC01PreviewHooked = true;
            const origCb = wSrc.callback;
            wSrc.callback = function () {
                const r = origCb ? origCb.apply(this, arguments) : undefined;
                setTimeout(refreshPreview, 10);
                return r;
            };
        }
    }
    syncEzLiveInputMediaFromServer(false);
    refreshPreview();
}

export function inferEzImageArchFromUnetName(filename) {
    const raw = String(filename || "").replace(/\\/g, "/").toLowerCase();
    if (!raw || raw === "none") {
        return { clipType: "krea2", clipSkip: -1, civitaiArch: "KREA2" };
    }
    if (/(?:^|[\\/\s_\-.])moss(?:[\s_\-.]?(?:image|sft|base|5b|dmd|turbo|edit)|[\\/\s_\-.]|$)/.test(raw)) {
        return { clipType: "moss_image", clipSkip: -1, civitaiArch: "MOSS-Image" };
    }
    if (!/(animatediff|inanime)/.test(raw) && (/(?:^|[\\/\s_\-.])anima(?:[\\/\s_\-.]|$|v\d|\d)/.test(raw) || /circlestone/.test(raw))) {
        return { clipType: "anima", clipSkip: -1, civitaiArch: "Anima" };
    }
    const isKrea = /(krea[\s_\-]?2|krea2|flux1[\s_\-]?krea|musebystableyogi|cutedisaster.*krea|snofs.*krea)/.test(raw);
    if (!isKrea) {
        if (/(illustrious|ilxl|noobai|wainsfw|wai[\s_\-]?illustrious|wai[\s_\-]?nsfw|inanime|arblend|hassaku)/.test(raw)) {
            return { clipType: "illustrious", clipSkip: -2, civitaiArch: "Illustrious" };
        }
        if (/(pony|pdxl|autismmix|cyberrealistic[\s_\-]?pony|ponydiffusion)/.test(raw)) {
            return { clipType: "pony", clipSkip: -2, civitaiArch: "Pony" };
        }
        if (/(sdxl|juggernaut|realvis|lustify|bigasp|epicrealismxl|dreamshaperxl)/.test(raw)) {
            return { clipType: "sdxl", clipSkip: -1, civitaiArch: "SDXL 1.0" };
        }
        if (/(qwen[\s_\-]?image|qwenimage)/.test(raw)) {
            return { clipType: "krea2", clipSkip: -1, civitaiArch: "Qwen-Image" };
        }
        if (/(flux1[\s_\-]?schnell|flux\.1[\s_\-]?schnell|schnell)/.test(raw)) {
            return { clipType: "flux", clipSkip: -1, civitaiArch: "Flux.1 S" };
        }
        if (/(flux|chroma|shuttle|pixelwave)/.test(raw)) {
            return { clipType: "flux", clipSkip: -1, civitaiArch: "Flux.1 D" };
        }
    }
    return { clipType: "krea2", clipSkip: -1, civitaiArch: "KREA2" };
}

export function inferEzVideoArchFromUnetName(filename, clipTypeHint = "") {
    const raw = `${String(filename || "")} ${String(clipTypeHint || "")}`.replace(/\\/g, "/").toLowerCase();
    if (/wan2\.1|wan2\.2|wan_video|(?:^|[\\/\s_\-.])wan(?:[\\/\s_\-.]|$)/.test(raw)) {
        return { clipType: "wan", civitaiArch: "Wan 2.1" };
    }
    if (/ltxv|ltx[\s_\-]?video|(?:^|[\\/\s_\-.])ltx(?:[\\/\s_\-.]|$)/.test(raw)) {
        return { clipType: "ltxv", civitaiArch: "LTXV" };
    }
    if (/hunyuan/.test(raw)) {
        return { clipType: "hunyuan_video", civitaiArch: "Hunyuan Video" };
    }
    return { clipType: "minimax", civitaiArch: "MiniMax H3" };
}

