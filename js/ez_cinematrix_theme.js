// -*- coding: utf-8 -*-
// FILENAME: ez_cinematrix_theme.js
// DESCRIPTION: Official ComfyUI Frontend Theme Extension for EZ Cinematrix Core Suite.
// Applies Timeline Compiler Obsidian (#0c0d12 / #13151a) & Cyan Neon (#00f0ff) styling,
// Sampler-Exclusive MiniPyAV Preview, and Civitai Controller & 30d Cache Hub.

import { app } from "../../scripts/app.js";
import { api } from "../../scripts/api.js";

const EZ_SUITE_VERSION = "v2.6";
const EZ_THEME_PALETTE = {
    default: { color: "#0c0d12", bgcolor: "#13151a", boxcolor: "#00f0ff", badge: "EZ CORE v2.6", badgeColor: "#00f0ff" },
    civitai: { color: "#0c0d12", bgcolor: "#13151a", boxcolor: "#eab308", badge: "ZONE 0 // CIVITAI HUB v2.6", badgeColor: "#facc15" },
    omni:    { color: "#0c0d12", bgcolor: "#13151a", boxcolor: "#06b6d4", badge: "ZONE 13 // OMNI-REF STUDIO v2.6", badgeColor: "#22d3ee" },
    ingest:  { color: "#0c0d12", bgcolor: "#13151a", boxcolor: "#00f0ff", badge: "ZONE 1 // INGEST v2.6", badgeColor: "#00f0ff" },
    qwenvl:  { color: "#0c0d12", bgcolor: "#13151a", boxcolor: "#a855f7", badge: "ZONE 2 // QWEN3-VL v2.6", badgeColor: "#c084fc" },
    krea2:   { color: "#0c0d12", bgcolor: "#13151a", boxcolor: "#f59e0b", badge: "ZONE 3 // IMAGE STUDIO v2.6", badgeColor: "#fbbf24" },
    h3:      { color: "#0c0d12", bgcolor: "#13151a", boxcolor: "#10b981", badge: "ZONE 4 // MINIMAX H3 v2.6", badgeColor: "#34d399" },
    vault:   { color: "#0c0d12", bgcolor: "#13151a", boxcolor: "#ec4899", badge: "ZONE 5 // CINEMA VAULT v2.6", badgeColor: "#f472b6" },
    dock:    { color: "#0c0d12", bgcolor: "#13151a", boxcolor: "#38bdf8", badge: "OPT // ANATOMY DOCK v2.6", badgeColor: "#38bdf8" },
    note:        { color: "#0c0d12", bgcolor: "#13151a", boxcolor: "#22d3ee", badge: "ZONE 11 // STUDIO NOTE v2.6", badgeColor: "#22d3ee" },
    suno:        { color: "#0c0d12", bgcolor: "#13151a", boxcolor: "#e879f9", badge: "ZONE 12 // SUNO MUSIC v2.6", badgeColor: "#f0abfc" },
    switchboard:    { color: "#0c0d12", bgcolor: "#13151a", boxcolor: "#a855f7", badge: "ZONE 14 // REMOTE v2.6", badgeColor: "#c084fc" },
    refpack:        { color: "#0c0d12", bgcolor: "#13151a", boxcolor: "#14b8a6", badge: "ZONE 15 // REFPACK BUILDER v3.10", badgeColor: "#2dd4bf" },
    coverage:       { color: "#0c0d12", bgcolor: "#13151a", boxcolor: "#0ea5e9", badge: "ZONE 16 // SCENE COVERAGE v3.10", badgeColor: "#38bdf8" }
};

const EZ_NODE_CTORS = {};

function getEzLiteGraph() {
    if (typeof LiteGraph !== "undefined" && LiteGraph) return LiteGraph;
    if (typeof globalThis !== "undefined" && globalThis.LiteGraph) return globalThis.LiteGraph;
    if (typeof window !== "undefined" && window.LiteGraph) return window.LiteGraph;
    return null;
}

function getEzNodeRawType(nodeOrType) {
    if (typeof nodeOrType === "string") return nodeOrType;
    if (!nodeOrType || typeof nodeOrType !== "object") return "";
    return String(
        nodeOrType.type ||
        nodeOrType.comfyClass ||
        (nodeOrType.constructor && (nodeOrType.constructor.comfyClass || nodeOrType.constructor.type)) ||
        nodeOrType.name ||
        ""
    );
}

function isEzGraphNodeLike(obj) {
    if (!obj || typeof obj !== "object") return false;
    const rt = getEzNodeRawType(obj);
    if (rt.startsWith("EZ")) return true;
    return typeof obj.connect === "function" || Array.isArray(obj.inputs) || Array.isArray(obj.outputs) || Array.isArray(obj.widgets);
}

function getEzGraphNodesList(graph) {
    if (!graph) return [];
    if (Array.isArray(graph._nodes)) return graph._nodes;
    if (Array.isArray(graph.nodes)) return graph.nodes;
    return [];
}

function stripEzEditionSuffix(typeName) {
    return String(typeName || "").replace(/_(?:PRO|Freemium)$/i, "");
}

function detectEzNodeEdition(nodeOrType) {
    let rawType = "";
    let rawTitle = "";
    let rawCat = "";
    if (typeof nodeOrType === "string") {
        rawType = nodeOrType;
    } else if (nodeOrType && typeof nodeOrType === "object") {
        rawType = getEzNodeRawType(nodeOrType);
        rawTitle = String(nodeOrType.title || nodeOrType.display_name || (nodeOrType.constructor && nodeOrType.constructor.title) || "");
        rawCat = String(nodeOrType.category || (nodeOrType.constructor && nodeOrType.constructor.category) || "");
    }
    if (/_Freemium$/i.test(rawType) || /freemium/i.test(rawType)) return "FREEMIUM";
    if (/_PRO$/i.test(rawType)) return "PRO";
    const regDef = (typeof EZ_NODE_DATA_REGISTRY !== "undefined" && rawType) ? EZ_NODE_DATA_REGISTRY[rawType] : null;
    const catStr = `${rawCat} ${(regDef && regDef.category) || ""}`;
    const dispStr = `${rawTitle} ${(regDef && regDef.display_name) || ""}`;
    if (/freemium/i.test(catStr) || /freemium/i.test(dispStr)) return "FREEMIUM";
    if (/\bpro\b|_pro/i.test(catStr) || /—\s*PRO\b/i.test(dispStr)) return "PRO";
    return "PRO";
}

function resolveEditionNodeType(baseCls, targetEdition) {
    const cleanBase = stripEzEditionSuffix(baseCls);
    const wantEdition = String(targetEdition || "PRO").toUpperCase() === "FREEMIUM" ? "FREEMIUM" : "PRO";
    const lg = getEzLiteGraph();
    const lgTypes = (lg && lg.registered_node_types) ? lg.registered_node_types : {};
    const regMap = (typeof EZ_NODE_DATA_REGISTRY !== "undefined" && EZ_NODE_DATA_REGISTRY) ? EZ_NODE_DATA_REGISTRY : {};
    const ctorMap = EZ_NODE_CTORS || {};
    const isRegistered = (k) => Boolean(lgTypes[k] || regMap[k] || ctorMap[k]);
    const preferredCandidates = wantEdition === "FREEMIUM"
        ? [`${cleanBase}_Freemium`, cleanBase]
        : [cleanBase, `${cleanBase}_PRO`];
    for (const cand of preferredCandidates) {
        if (isRegistered(cand) && detectEzNodeEdition(cand) === wantEdition) {
            return cand;
        }
    }
    const allKeys = new Set([...Object.keys(regMap), ...Object.keys(ctorMap), ...Object.keys(lgTypes)]);
    for (const k of allKeys) {
        if (stripEzEditionSuffix(k) === cleanBase && detectEzNodeEdition(k) === wantEdition) {
            return k;
        }
    }
    // Fallback if only one edition is installed in ComfyUI so Auto-Build never silently returns null
    for (const cand of [cleanBase, `${cleanBase}_PRO`, `${cleanBase}_Freemium`]) {
        if (isRegistered(cand)) return cand;
    }
    for (const k of allKeys) {
        if (stripEzEditionSuffix(k) === cleanBase) return k;
    }
    return null;
}

function createEzNodeInstance(targetType) {
    if (!targetType) return null;
    const lg = getEzLiteGraph();
    if (lg && typeof lg.createNode === "function") {
        try {
            const n = lg.createNode(targetType);
            if (n) return n;
        } catch (e) {
            console.warn("[EZ AutoBuild] LiteGraph.createNode fallback for", targetType, e);
        }
    }
    const Ctor = (lg && lg.registered_node_types && lg.registered_node_types[targetType]) || EZ_NODE_CTORS[targetType];
    if (typeof Ctor === "function") {
        try {
            const n = new Ctor(Ctor.title || targetType);
            if (!n.type) n.type = targetType;
            if (!n.comfyClass) n.comfyClass = targetType;
            if (!n._ezOnNodeCreatedRan && typeof n.onNodeCreated === "function") {
                n.onNodeCreated();
            }
            return n;
        } catch (e) {
            console.warn("[EZ AutoBuild] Constructor fallback failed for", targetType, e);
        }
    }
    return null;
}

function resolveEzPalette(nodeName) {
    const low = stripEzEditionSuffix(nodeName).toLowerCase();
    if (low.includes("coverage") || low.includes("angles") || low.includes("16")) return EZ_THEME_PALETTE.coverage;
    if (low.includes("refpack") || low.includes("15")) return EZ_THEME_PALETTE.refpack;
    if (low.includes("switchboard") || low.includes("14")) return EZ_THEME_PALETTE.switchboard;
    if (low.includes("omni") || low.includes("13")) return EZ_THEME_PALETTE.omni;
    if (low.includes("suno") || low.includes("music")) return EZ_THEME_PALETTE.suno;
    if (low.includes("note") || low.includes("handbook")) return EZ_THEME_PALETTE.note;
    if (low.includes("civitai") || low.includes("controller")) return EZ_THEME_PALETTE.civitai;
    if (low.includes("ingest") || low.includes("canvas")) return EZ_THEME_PALETTE.ingest;
    if (low.includes("qwen") || low.includes("timeline") || low.includes("prompt")) return EZ_THEME_PALETTE.qwenvl;
    if (low.includes("krea") || low.includes("image_model")) return EZ_THEME_PALETTE.krea2;
    if (low.includes("h3") || low.includes("video") || low.includes("director") || low.includes("joint_av")) return EZ_THEME_PALETTE.h3;
    if (low.includes("vault") || low.includes("combine") || low.includes("rtx")) return EZ_THEME_PALETTE.vault;
    if (low.includes("anatomy") || low.includes("dock")) return EZ_THEME_PALETTE.dock;
    return EZ_THEME_PALETTE.default;
}

const EZ_WIRING_GUIDE = {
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

const EZ_WIRING_GUIDE_I18N = {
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

function getLocalizedWiringGuide(baseTypeName) {
    let clean = stripEzEditionSuffix(baseTypeName);
    if (clean === "EZ_13_Cinematrix_Omni_Reference_Loader") clean = "EZCinematrixOmniReferenceLoader";
    const locTbl = (typeof EZ_ACTIVE_LOCALE === "string" && EZ_WIRING_GUIDE_I18N[EZ_ACTIVE_LOCALE]) || null;
    if (locTbl && locTbl[clean]) return locTbl[clean];
    return EZ_WIRING_GUIDE[clean] || EZ_WIRING_GUIDE[baseTypeName] || null;
}

const EZ_FLOWCHART_BODY_I18N = {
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
        <div><b style="color:#fbbf24;">[03] Image Model & LoRA (KREA2 / Flux.1 / SDXL)</b> ➔ Wire <code>stage1_model</code>, <code>stage2_model</code>, <code>image_clip</code>, <code>image_vae</code> & <code>cinematrix_bus</code> to <b>[04]</b> (orange <code>positive</code>/<code>negative</code> fallback ports stay unconnected!)</div>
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
        <div><b style="color:#fbbf24;">[03] Bildmodell & Dual-Stage LoRA (KREA2 / Flux.1 / SDXL)</b> ➔ Koppla <code>stage1_model</code>, <code>stage2_model</code>, <code>image_clip</code>, <code>image_vae</code> & <code>cinematrix_bus</code> till <b>[04]</b> (orangea reservportar lämnas okopplade!)</div>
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
        <div><b style="color:#fbbf24;">[03] Modelo de Imagen y LoRA (KREA2 / Flux.1 / SDXL)</b> ➔ Conecta <code>stage1_model</code>, <code>stage2_model</code>, <code>image_clip</code>, <code>image_vae</code> y <code>cinematrix_bus</code> a <b>[04]</b> (¡puertos naranjas sin conectar!)</div>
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
        <div><b style="color:#fbbf24;">[03] Bildmodell & Dual-Stage LoRA (KREA2 / Flux.1 / SDXL)</b> ➔ Verbinde <code>stage1_model</code>, <code>stage2_model</code>, <code>image_clip</code>, <code>image_vae</code> & <code>cinematrix_bus</code> mit <b>[04]</b> (orangene Reserve-Ports frei lassen!)</div>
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
        <div><b style="color:#fbbf24;">[03] Modèle Image & LoRA (KREA2 / Flux.1 / SDXL)</b> ➔ Reliez <code>stage1_model</code>, <code>stage2_model</code>, <code>image_clip</code>, <code>image_vae</code> & <code>cinematrix_bus</code> à <b>[04]</b> (ports orange non connectés !)</div>
        <div><b style="color:#fbbf24;">[04] Échantillonneur Keyframe Multi-Arch</b> ➔ Aperçu Keyframe intégré ! Reliez <code>keyframe_image</code> à <b>[06]</b> | <code>cinematrix_bus</code> ➔ <b>[14]</b> ➔ <b>[05]</b></div>
        <div><b style="color:#38bdf8;">[09] Dock d’Anatomie Neurale & Pose</b> ➔ Reliez <code>anatomy_dock</code> à <b>[07]</b> & <b>[08]</b></div>
        <hr style="border-color:#1e293b;margin:8px 0;"/>
        <div><b style="color:#34d399;">[05] Moteur Vidéo & LoRA (MiniMax H3 / Wan 2.2 / LTXV)</b> ➔ <code>video_model</code>, <b><code>video_clip</code> jaune</b>, <code>video_vae</code>, <code>audio_vae</code> & <code>cinematrix_bus</code> vers <b>[06]</b> (et VAEs vers <b>[08]</b>)</div>
        <div><b style="color:#34d399;">[06] Réalisateur Vidéo & Timeline Multi-Fenêtres</b> ➔ Synchronise la durée depuis <b>[02]/[12]</b> et envoie modèle, conditions, latent & bus vers <b>[07]</b></div>
        <div><b style="color:#34d399;">[07] Échantillonneur Audio-Vidéo & Verrou PRISM</b> ➔ Moniteur live <b>MiniPyAV</b> ! Reliez <code>sampled_video_latent</code> & <code>cinematrix_bus</code> à <b>[08]</b></div>
        <div><b style="color:#f472b6;">[08] Cinema Vault</b> ➔ <b>🎬 RENDU FINAL // LECTEUR VIDÉO MASTER</b> (audio Suno 48 kHz ou H3 32 kHz + SeedVR2 / Upscale 4x➔2x & RIFE) !</div>
    `
};

const EZ_FLOWCHART_AUTOWIRE_BTN_I18N = {
    EN: "⚡ 1-Click Auto-Build & Wire",
    SV: "⚡ 1-Klick Auto-Koppla Hela Flödet",
    ZH: "⚡ 一键自动创建并连线",
    JA: "⚡ ワンクリック全自動構築・配線",
    ES: "⚡ Auto-Crear y Conectar (1-Clic)",
    DE: "⚡ 1-Klick Auto-Aufbau & Verkabelung",
    FR: "⚡ Auto-Créer & Câbler (1-Clic)"
};

function showEzFlowchartModal() {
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

function findEzInputSlotIndex(node, inName) {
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

function findEzOutputSlotIndex(node, outName) {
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

function ensureEzNodeInputSlot(node, inName, fallbackType = "*") {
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

function connectEzNodesSafe(srcNode, outName, dstNode, inName) {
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

function detectDefaultInstalledEzEdition(graph) {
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

let _ezGraphRestoreDepth = 0;
let _ezGraphRestoreUntilTs = 0;

function isEzGraphRestoring(node) {
    if (_ezGraphRestoreDepth > 0) return true;
    const now = Date.now();
    if (now < _ezGraphRestoreUntilTs) return true;
    if (node && typeof node._ezRestoringUntilTs === "number" && now < node._ezRestoringUntilTs) return true;
    return false;
}

function isSerializableEzWidget(w) {
    if (!w) return false;
    if (w.serialize === false) return false;
    if (w.options && w.options.serialize === false) return false;
    const t = String(w.type || "").toLowerCase();
    const origT = String(w._ezOrigType || "").toLowerCase();
    if (t === "button" || origT === "button") return false;
    if (
        t.startsWith("ez_") ||
        t === "custom" ||
        t === "dom" ||
        w.name === "ez_civitai_browser_hub" ||
        w.name === "ez_omni_ref_preview_dock" ||
        w.name === "ez_canvas01_preview_dock"
    ) {
        return false;
    }
    return true;
}

function ensureEz01CanvasIngestReferenceMode(sourceNode, opts = {}) {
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

function syncEz13RefPackFileFromEz15(refNode) {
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

function autoBuildStandaloneRefPackRig(refNode) {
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

function getEzHostRoot() {
    if (typeof window !== "undefined" && window) return window;
    if (typeof globalThis !== "undefined" && globalThis) return globalThis;
    return {};
}

function getEzExtraSuiteAutoWirePlugins() {
    const host = getEzHostRoot();
    if (!Array.isArray(host.__EZ_EXTRA_SUITE_AUTOWIRE_PLUGINS__)) {
        host.__EZ_EXTRA_SUITE_AUTOWIRE_PLUGINS__ = [];
    }
    return host.__EZ_EXTRA_SUITE_AUTOWIRE_PLUGINS__;
}

function isEzInputSlotLinked(node, inName) {
    if (!node) return false;
    const idx = findEzInputSlotIndex(node, inName);
    return Boolean(idx !== -1 && Array.isArray(node.inputs) && node.inputs[idx] && node.inputs[idx].link != null);
}

function autoBuildSceneCoverageRig(covNode) {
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

function autoBuildAndWireCinematrixSuite(triggerNode = null) {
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

function buildViewUrl(filename, subfolder, type) {
    const p = new URLSearchParams({ filename: String(filename || ""), subfolder: String(subfolder || ""), type: String(type || "output") });
    return api.apiURL(`/view?${p.toString()}&t=${Date.now()}`);
}

function forwardWheelEventToCanvas(e) {
    if (!e || e._ezWheelForwarded) return;
    const lgCanvas = (app && app.canvas && app.canvas.canvas)
        ? app.canvas.canvas
        : document.querySelector("canvas#graph-canvas, canvas.lgraphcanvas");
    if (!lgCanvas || e.target === lgCanvas) return;
    const tgt = e.target;
    if (tgt && typeof tgt.closest === "function") {
        if (tgt.closest("#ez-cinematrix-flowchart-modal, .comfy-modal, .p-dialog, .litegraph.litesearchbox, .litemenu")) {
            return;
        }
        const activeScrollBox = tgt.closest("textarea, [data-ez-scrollable='1'], .ez-civitai-results-grid, .ez-note-body");
        if (activeScrollBox && (document.activeElement === activeScrollBox || activeScrollBox.classList.contains("ez-civitai-results-grid") || activeScrollBox.classList.contains("ez-note-body"))) {
            if (activeScrollBox.scrollHeight > activeScrollBox.clientHeight + 4 && !e.ctrlKey) {
                return;
            }
        }
    }
    e.preventDefault();
    e.stopPropagation();
    try {
        const synth = new WheelEvent("wheel", {
            bubbles: true,
            cancelable: true,
            clientX: e.clientX,
            clientY: e.clientY,
            screenX: e.screenX,
            screenY: e.screenY,
            deltaX: e.deltaX,
            deltaY: e.deltaY,
            deltaZ: e.deltaZ,
            deltaMode: e.deltaMode,
            ctrlKey: e.ctrlKey,
            shiftKey: e.shiftKey,
            altKey: e.altKey,
            metaKey: e.metaKey,
        });
        synth._ezWheelForwarded = true;
        lgCanvas.dispatchEvent(synth);
    } catch (err) {
        if (app && app.canvas && typeof app.canvas.processMouseWheel === "function") {
            app.canvas.processMouseWheel(e);
        }
    }
}

if (typeof window !== "undefined" && !window._ezGlobalCanvasWheelBridgeInstalled) {
    window._ezGlobalCanvasWheelBridgeInstalled = true;
    window.addEventListener("wheel", (e) => {
        const t = e && e.target;
        if (!t || typeof t.closest !== "function") return;
        if (t.tagName === "IMG" || t.tagName === "VIDEO" || t.closest(".dom-widget, .comfy-multiline-input, [class*='ez-']")) {
            forwardWheelEventToCanvas(e);
        }
    }, { capture: true, passive: false });
}

function forwardRightClickToNode(domEl, node) {
    if (!domEl || !node) return;
    domEl.addEventListener("contextmenu", (e) => {
        e.preventDefault();
        e.stopPropagation();
        if (app && app.canvas && typeof app.canvas.processContextMenu === "function") {
            app.canvas.processContextMenu(node, e);
        }
    });
    domEl.addEventListener("wheel", (e) => {
        forwardWheelEventToCanvas(e);
    }, { passive: false });
}

// SAMPLER-EXCLUSIVE MINIPYAV LIVE PREVIEW (Mounted ONLY on EZ [07] Joint AV Sampler during sampling)
function mountEzLiveStreamWidget(node, meta) {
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
function mountEzVaultArchiveHudWidget(node, meta) {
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

function mountEzKrea2PreviewWidget(node, metaOrList) {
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

function buildEzInputImageUrl(rawVal) {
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

function buildEzMediaThumbUrl(rawVal, size = 96) {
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

const EZ_LIVE_UPLOADED_IMAGES = new Set();
const EZ_LIVE_UPLOADED_VIDEOS = new Set();
const EZ_THUMB_IMG_CACHE = new Map();
const EZ_MEDIA_DIM_CACHE = new Map();
let EZ_LAST_MEDIA_SYNC_TS = 0;
let EZ_ACTIVE_MEDIA_PICKER_CTX = { node: null, widget: null, slotName: "", ts: 0 };

const EZ_OMNI_IMAGE_SLOT_NAMES = [
    "slot1_master_image",
    "slot2_person_image",
    "slot3_clothing_image",
    "slot4_background_image"
];
const EZ_OMNI_ALL_SLOT_NAMES = [
    ...EZ_OMNI_IMAGE_SLOT_NAMES,
    "slot5_reference_video"
];
const EZ_OMNI_UPLOAD_BTN_SPECS = [
    { slot: "slot1_master_image", btnName: "ez_slot1_upload_btn", label: "📂 choose file to upload ([1] Master Image)" },
    { slot: "slot2_person_image", btnName: "ez_slot2_upload_btn", label: "📂 choose file to upload ([2] Person)" },
    { slot: "slot3_clothing_image", btnName: "ez_slot3_upload_btn", label: "📂 choose file to upload ([3] Clothing)" },
    { slot: "slot4_background_image", btnName: "ez_slot4_upload_btn", label: "📂 choose file to upload ([4] Background)" },
    { slot: "slot5_reference_video", btnName: "ez_slot5_video_upload_btn", label: "🎬 choose file to upload ([5] Video)" }
];

function isEzImageFilename(val) {
    const clean = String(val || "").trim().replace(/\s+\[(input|output|temp)\]$/i, "");
    return /\.(png|jpg|jpeg|webp|bmp|gif)$/i.test(clean);
}

function isEzVideoFilename(val) {
    const clean = String(val || "").trim().replace(/\s+\[(input|output|temp)\]$/i, "");
    return /\.(mp4|mkv|webp|mov|webm|avi|gif)$/i.test(clean);
}

function getCachedEzThumbImage(rawVal) {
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

function appendUniqueMediaValues(targetArr, incomingValues) {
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

function mergeEzMediaIntoRegistryDef(defObj, imgList, vidList) {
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

function broadcastEzMediaListsToAllGraphNodes(imgList, vidList) {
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

function broadcastEzUploadedMediaToGraph(uploadedPath) {
    const p = String(uploadedPath || "").trim();
    if (!p || p === "None") return;
    const imgs = isEzImageFilename(p) ? [p] : [];
    const vids = isEzVideoFilename(p) ? [p] : [];
    if (!imgs.length && !vids.length) imgs.push(p);
    broadcastEzMediaListsToAllGraphNodes(imgs, vids);
}

async function syncEzLiveInputMediaFromServer(force = false) {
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

async function uploadFileToEzNodeSlot(file, targetNode, targetSlot) {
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

function hideEzMenuHoverLoupe() {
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

function showEzMenuHoverLoupe(rawVal, anchorRect) {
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

function closeEzThumbnailMediaPicker() {
    hideEzMenuHoverLoupe();
    if (typeof EZ_ACTIVE_THUMB_PICKER_CLEANUP === "function") {
        const fn = EZ_ACTIVE_THUMB_PICKER_CLEANUP;
        EZ_ACTIVE_THUMB_PICKER_CLEANUP = null;
        try { fn(); } catch (e) {}
    }
    const existing = document.getElementById("ez-thumb-media-picker-popover");
    if (existing) existing.remove();
}

function collectEzMediaPickerChoices(widget, slotName) {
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

function openEzThumbnailMediaPicker(node, widget, slotName, anchorEvOrRect) {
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

function installEzGlobalMediaSyncAndThumbnailMenu() {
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

    window.addEventListener("focus", () => {
        syncEzLiveInputMediaFromServer(false);
    });

    document.addEventListener("pointerdown", (ev) => {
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
    }, true);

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
function mountEzOmniReferencePreviewStrip(node) {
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

function mountEzCanvasIngestPreviewCard(node) {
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

function inferEzImageArchFromUnetName(filename) {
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

function inferEzVideoArchFromUnetName(filename, clipTypeHint = "") {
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

let EZ_CIVITAI_HUB_PUSH_LOCK = false;
function withEzCivitaiHubPushLock(fn) {
    const prev = EZ_CIVITAI_HUB_PUSH_LOCK;
    EZ_CIVITAI_HUB_PUSH_LOCK = true;
    try {
        return fn();
    } finally {
        EZ_CIVITAI_HUB_PUSH_LOCK = prev;
    }
}

function ensureEzNodeLocalPriorityNonBlocking(targetNode) {
    if (!targetNode || !Array.isArray(targetNode.widgets)) return false;
    const wHub = targetNode.widgets.find(w => w && w.name === "remote_hub_mode");
    if (!wHub) return false;
    const curVal = String(wHub.value || "").trim().toLowerCase();
    if (!curVal.startsWith("hub_override") && !curVal.includes("civitai_hub_override")) return false;
    const opts = (wHub.options && Array.isArray(wHub.options.values)) ? wHub.options.values : [];
    const localOpt = opts.find(v => String(v || "").toLowerCase().startsWith("local_priority")) || "local_priority";
    wHub.value = localOpt;
    targetNode.properties = targetNode.properties || {};
    targetNode.properties._ez_widget_map = targetNode.properties._ez_widget_map || {};
    targetNode.properties._ez_widget_map.remote_hub_mode = localOpt;
    const serW = targetNode.widgets.filter(isSerializableEzWidget);
    targetNode.widgets_values = serW.map(x => x.value);
    return true;
}

function notifyEzCivitaiHubsOfGraphChange(sourceNode, reason = "widget_edit", changedWidgetName = "") {
    if (EZ_CIVITAI_HUB_PUSH_LOCK) return;
    if (!app || !app.graph || !Array.isArray(app.graph._nodes)) return;
    const srcBase = sourceNode ? stripEzEditionSuffix(String(sourceNode.comfyClass || sourceNode.type || "")) : "";
    if (reason === "widget_edit" && changedWidgetName !== "remote_hub_mode" && (
        srcBase === "EZCinematrixImageModelAndLoraSplitter" ||
        srcBase.includes("03_Cinematrix") ||
        srcBase === "EZCinematrixVideoEngineAndLoraStack" ||
        srcBase.includes("05_Cinematrix")
    )) {
        ensureEzNodeLocalPriorityNonBlocking(sourceNode);
    }
    const srcEd = sourceNode ? detectEzNodeEdition(sourceNode) : null;
    const allHubs = app.graph._nodes.filter(gn => gn && stripEzEditionSuffix(String(gn.comfyClass || gn.type || "")) === "EZCinematrixCivitaiController");
    const targetHubs = srcEd ? allHubs.filter(gn => detectEzNodeEdition(gn) === srcEd) : allHubs;
    const hubsToNotify = targetHubs.length > 0 ? targetHubs : allHubs;
    for (const hub of hubsToNotify) {
        if (typeof hub._ezSyncFromDownstreamGraph === "function") {
            hub._ezSyncFromDownstreamGraph({ sourceNode, reason, changedWidgetName });
        }
    }
}

// CIVITAI CONTROLLER & LORA MANAGER WEB-WINDOW STUDIO (Mounted on EZ [10])
function collapseEzCivitaiNativeWidgets(node, hideRaw = true) {
    if (!node || !Array.isArray(node.widgets)) return;
    node.widgets.forEach(w => {
        if (!w || w.name === "ez_civitai_browser_hub") return;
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

function mountEzCivitaiControllerWidget(node) {
    if (!node || node._ezCivitaiDom) return;
    collapseEzCivitaiNativeWidgets(node, true);

    const state = {
        activeTab: "stack",
        stackModality: "IMAGE",
        localFilterMod: "ALL",
        localFilterType: "LORA",
        localQuery: "",
        localLoras: [],
        localModels: [],
        localResources: [],
        civModality: "IMAGE",
        civType: "LORA",
        civArch: "KREA2",
        civSort: "Most Downloaded",
        civPeriod: "AllTime",
        civDomain: "civitai.com",
        civQuery: "",
        civItems: [],
        civInspectedItem: null,
        hfQuery: "",
        hfCategory: "ALL",
        hfTargetFolder: "LLM/Qwen-VL",
        hfItems: [],
        hfCurated: [],
        hfInspectedRepo: "",
        hfInspectedFiles: [],
        hasHfToken: false,
        maskedHfToken: "",
        recipes: [],
        downloadsQueue: [],
        downloadsSummary: { total_files: 0, total_count: 0, active_count: 0, completed_count: 0, failed_count: 0, total_mb: 0, total_size_mb: 0, downloaded_mb: 0, total_downloaded_mb: 0, overall_percent: 0, total_speed_mbps: 0, total_eta_sec: 0 },
        dlPollTimer: null,
        lastCompletedCount: 0,
        licensed: false,
        hasKey: false,
        maskedKey: "",
        cacheFiles: 0,
        lastThumbFile: "",
        showRawWidgets: false,
        imageCompanions: null,
        videoCompanions: null,
        statusMsg: "Ready in Civitai & HuggingFace Model Hub"
    };

    const getWidgetVal = (wName, fallback) => {
        if (!Array.isArray(node.widgets)) return fallback;
        const w = node.widgets.find(x => x.name === wName);
        return (w && w.value !== undefined && w.value !== null) ? w.value : fallback;
    };
    const setWidgetVal = (wName, val) => {
        if (!Array.isArray(node.widgets)) return;
        const w = node.widgets.find(x => x.name === wName);
        if (w) {
            if (w.options && Array.isArray(w.options.values) && val !== undefined && val !== null && val !== "" && !w.options.values.includes(val)) {
                w.options.values.push(val);
            }
            w.value = val;
            node.properties = node.properties || {};
            node.properties._ez_widget_map = node.properties._ez_widget_map || {};
            node.properties._ez_widget_map[wName] = val;
            const serList = node.widgets.filter(isSerializableEzWidget);
            node.widgets_values = serList.map(x => x.value);
            if (typeof w.callback === "function") {
                try { w.callback(val); } catch (e) {}
            }
        }
        if (app.graph) app.graph.setDirtyCanvas(true, true);
    };

    const shortLabel = (val) => {
        const s = String(val || "None");
        if (!s || s === "None") return "— None selected (Click to select) —";
        const base = s.split(/[\\/]/).pop();
        return base.replace(/\.(safetensors|ckpt|pt|bin|gguf)$/i, "");
    };

    const SLOT_STRENGTH_MAP = {
        video_lora_1: "video_lora_1_strength",
        video_lora_2: "video_lora_2_strength",
        video_lora_3: "video_lora_3_strength",
        video_lora_4: "video_lora_4_strength",
        video_turbo_lora: "video_turbo_strength",
        image_style_lora_1: "image_style_strength_1",
        image_style_lora_2: "image_style_strength_2",
        image_style_lora_3: "image_style_strength_3",
        image_style_lora_4: "image_style_strength_4",
        image_turbo_lora: "image_turbo_strength"
    };

    const STRENGTH_TO_SLOT_MAP = {
        video_lora_1_strength: "video_lora_1",
        video_lora_2_strength: "video_lora_2",
        video_lora_3_strength: "video_lora_3",
        video_lora_4_strength: "video_lora_4",
        video_turbo_strength: "video_turbo_lora",
        image_style_strength_1: "image_style_lora_1",
        image_style_strength_2: "image_style_lora_2",
        image_style_strength_3: "image_style_lora_3",
        image_style_strength_4: "image_style_lora_4",
        image_turbo_strength: "image_turbo_lora"
    };

    const SLOT_ENABLE_MAP = {
        video_lora_1: "enable_video_lora_1",
        video_lora_2: "enable_video_lora_2",
        video_lora_3: "enable_video_lora_3",
        video_lora_4: "enable_video_lora_4",
        video_turbo_lora: "enable_video_turbo_lora",
        image_style_lora_1: "enable_image_lora_1",
        image_style_lora_2: "enable_image_lora_2",
        image_style_lora_3: "enable_image_lora_3",
        image_style_lora_4: "enable_image_lora_4",
        image_turbo_lora: "enable_image_turbo_lora"
    };

    const setNodeDownstreamWidget = (targetNode, wName, val) => {
        if (!targetNode || !Array.isArray(targetNode.widgets)) return false;
        const wIdx = targetNode.widgets.findIndex(x => x && x.name === wName);
        if (wIdx < 0) return false;
        const w = targetNode.widgets[wIdx];
        let canonicalVal = val;
        if (w.options && Array.isArray(w.options.values) && typeof val === "string" && val !== "") {
            const opts = w.options.values;
            const vNorm = val.replace(/\\/g, "/").toLowerCase();
            const vBase = vNorm.split("/").pop();
            const exact = opts.find(o => o === val);
            const slashMatch = exact === undefined
                ? opts.find(o => String(o || "").replace(/\\/g, "/").toLowerCase() === vNorm)
                : undefined;
            const baseMatch = (exact === undefined && slashMatch === undefined && vBase && vBase !== "none")
                ? opts.find(o => String(o || "").replace(/\\/g, "/").toLowerCase().split("/").pop() === vBase)
                : undefined;
            canonicalVal = exact !== undefined
                ? exact
                : (slashMatch !== undefined ? slashMatch : (baseMatch !== undefined ? baseMatch : val));
            if (!opts.includes(canonicalVal)) {
                opts.push(canonicalVal);
            }
        }
        w.value = canonicalVal;
        targetNode.properties = targetNode.properties || {};
        targetNode.properties._ez_widget_map = targetNode.properties._ez_widget_map || {};
        targetNode.properties._ez_widget_map[wName] = canonicalVal;
        const serTarget = targetNode.widgets.filter(isSerializableEzWidget);
        targetNode.widgets_values = serTarget.map(x => x.value);
        if (typeof w.callback === "function") {
            try { w.callback(canonicalVal, app.canvas, targetNode, [0, 0], null); } catch (e) {}
        }
        if (typeof targetNode.setDirtyCanvas === "function") {
            targetNode.setDirtyCanvas(true, true);
        }
        return true;
    };

    const isAnyImageLoaderNode = (gn) => {
        if (!gn) return false;
        const ct = stripEzEditionSuffix(String((gn && (gn.comfyClass || gn.type)) || ""));
        return ct === "EZCinematrixImageModelAndLoraSplitter" || ct.includes("03_Cinematrix");
    };

    const isAnyVideoLoaderNode = (gn) => {
        if (!gn) return false;
        const ct = stripEzEditionSuffix(String((gn && (gn.comfyClass || gn.type)) || ""));
        return ct === "EZCinematrixVideoEngineAndLoraStack" || ct.includes("05_Cinematrix") || ct.includes("EZCinematrixVideoLoRAStack");
    };

    const isImageLoaderNode = (gn) => {
        if (!isAnyImageLoaderNode(gn)) return false;
        if (detectEzNodeEdition(gn) === detectEzNodeEdition(node)) return true;
        const gNodes = (app && app.graph && Array.isArray(app.graph._nodes)) ? app.graph._nodes : [];
        return !gNodes.some(other => isAnyImageLoaderNode(other) && detectEzNodeEdition(other) === detectEzNodeEdition(node));
    };

    const isVideoLoaderNode = (gn) => {
        if (!isAnyVideoLoaderNode(gn)) return false;
        if (detectEzNodeEdition(gn) === detectEzNodeEdition(node)) return true;
        const gNodes = (app && app.graph && Array.isArray(app.graph._nodes)) ? app.graph._nodes : [];
        return !gNodes.some(other => isAnyVideoLoaderNode(other) && detectEzNodeEdition(other) === detectEzNodeEdition(node));
    };

    const syncSlotToDownstreamGraphNodes = (slotKey, filename, strengthVal = null, enableVal = null) => {
        if (!app || !app.graph || !Array.isArray(app.graph._nodes)) return;
        const DOWNSTREAM_MAP = {
            image_unet_name:    { isVid: false, w: "unet_name" },
            image_style_lora_1: { isVid: false, w: "style_lora_1", sW: "style_strength_1", eW: "enable_style_lora_1" },
            image_style_lora_2: { isVid: false, w: "style_lora_2", sW: "style_strength_2", eW: "enable_style_lora_2" },
            image_style_lora_3: { isVid: false, w: "style_lora_3", sW: "style_strength_3", eW: "enable_style_lora_3" },
            image_style_lora_4: { isVid: false, w: "style_lora_4", sW: "style_strength_4", eW: "enable_style_lora_4" },
            image_turbo_lora:   { isVid: false, w: "turbo_acceleration_lora_LOCKED", sW: "turbo_strength", eW: "enable_turbo_lora" },
            video_unet_fl2va:   { isVid: true,  w: "video_unet_fl2va" },
            video_lora_1:       { isVid: true,  w: "video_lora_1", sW: "lora_1_video_strength", eW: "enable_video_lora_1" },
            video_lora_2:       { isVid: true,  w: "video_lora_2", sW: "lora_2_video_strength", eW: "enable_video_lora_2" },
            video_lora_3:       { isVid: true,  w: "video_lora_3", sW: "lora_3_video_strength", eW: "enable_video_lora_3" },
            video_lora_4:       { isVid: true,  w: "video_lora_4", sW: "lora_4_video_strength", eW: "enable_video_lora_4" },
            video_turbo_lora:   { isVid: true,  w: "video_turbo_lora_LOCKED", sW: "turbo_video_strength", eW: "enable_video_turbo_lora" }
        };
        const spec = DOWNSTREAM_MAP[slotKey];
        if (!spec) return;
        withEzCivitaiHubPushLock(() => {
            for (const gn of app.graph._nodes) {
                if (spec.isVid ? isVideoLoaderNode(gn) : isImageLoaderNode(gn)) {
                    ensureEzNodeLocalPriorityNonBlocking(gn);
                    if (filename !== null && filename !== undefined) {
                        setNodeDownstreamWidget(gn, spec.w, filename);
                        if (slotKey === "image_unet_name" && filename && filename !== "None") {
                            const infArch = inferEzImageArchFromUnetName(filename);
                            setNodeDownstreamWidget(gn, "clip_type", infArch.clipType);
                            setNodeDownstreamWidget(gn, "stop_at_clip_layer", infArch.clipSkip);
                        } else if (slotKey === "video_unet_fl2va" && filename && filename !== "None") {
                            const infVidArch = inferEzVideoArchFromUnetName(filename);
                            setNodeDownstreamWidget(gn, "clip_type", infVidArch.clipType);
                        }
                    }
                    if (spec.sW && typeof strengthVal === "number" && !Number.isNaN(strengthVal)) {
                        setNodeDownstreamWidget(gn, spec.sW, strengthVal);
                    }
                    if (spec.eW && typeof enableVal === "boolean") {
                        setNodeDownstreamWidget(gn, spec.eW, enableVal);
                    }
                }
            }
        });
        app.graph.setDirtyCanvas(true, true);
    };

    const assignVaultUpscalerOrRife = (role, filename) => {
        if (!filename || filename === "None" || !app || !app.graph || !Array.isArray(app.graph._nodes)) return false;
        const rUp = String(role || "").toUpperCase();
        const baseClean = String(filename).replace(/\\/g, "/").split("/").pop().replace(/\s*\[[^\]]*\]\s*$/g, "").trim();
        let applied = false;
        const myEd = detectEzNodeEdition(node);
        const candidates = app.graph._nodes.filter(gn => {
            if (!gn) return false;
            const ct = stripEzEditionSuffix(String(gn.comfyClass || gn.type || ""));
            return ct === "EZCinematrixCinemaVaultPostAndCombine" || ct.includes("08_Cinematrix");
        });
        const targets = candidates.filter(gn => detectEzNodeEdition(gn) === myEd);
        const finalTargets = targets.length ? targets : candidates;
        for (const gn of finalTargets) {
            if (rUp === "SEEDVR2") {
                if (/ema_vae/i.test(baseClean)) continue;
                const valStr = baseClean.toUpperCase().startsWith("SEEDVR2/") ? baseClean : `SEEDVR2/${baseClean}`;
                if (setNodeDownstreamWidget(gn, "upscale_model_name", valStr)) {
                    setNodeDownstreamWidget(gn, "enable_4x_to_2x_refiner", true);
                    applied = true;
                }
            } else if (rUp === "RIFE") {
                if (setNodeDownstreamWidget(gn, "rife_model", baseClean)) {
                    setNodeDownstreamWidget(gn, "enable_2x_interpolation", true);
                    applied = true;
                }
            }
        }
        if (applied && app.graph) app.graph.setDirtyCanvas(true, true);
        return applied;
    };

    const assignAcestepToSunoStudio = (role, filename) => {
        if (!filename || filename === "None" || !app || !app.graph || !Array.isArray(app.graph._nodes)) return false;
        const rUp = String(role || "").toUpperCase();
        const baseClean = String(filename).replace(/\\/g, "/").split("/").pop().replace(/\s*\[[^\]]*\]\s*$/g, "").trim();
        if (/^(qwen_0\.6b_ace15|qwen_1\.7b_ace15|qwen_4b_ace15|ace_1\.5_vae)\./i.test(baseClean)) {
            return true;
        }
        const relClean = String(filename).replace(/\\/g, "/").replace(/\s*\[[^\]]*\]\s*$/g, "").trim();
        let applied = false;
        const myEd = detectEzNodeEdition(node);
        const candidates = app.graph._nodes.filter(gn => {
            if (!gn) return false;
            const ct = stripEzEditionSuffix(String(gn.comfyClass || gn.type || ""));
            return ct === "EZCinematrixSunoMusicVideoStudio" || ct.includes("12_Cinematrix") || ct.includes("SunoMusic");
        });
        const targets = candidates.filter(gn => detectEzNodeEdition(gn) === myEd);
        const finalTargets = targets.length ? targets : candidates;
        for (const gn of finalTargets) {
            if (rUp === "LORA" || rUp === "ACESTEP_LORA") {
                if (setNodeDownstreamWidget(gn, "acestep_lora_name", relClean)) {
                    applied = true;
                }
            } else {
                if (setNodeDownstreamWidget(gn, "acestep_checkpoint", baseClean)) {
                    applied = true;
                }
            }
        }
        if (applied && app.graph) app.graph.setDirtyCanvas(true, true);
        return applied;
    };

    const syncResourceToDownstreamGraphNodes = (role, filename, modality = "IMAGE") => {
        if (!filename || filename === "None" || !app || !app.graph || !Array.isArray(app.graph._nodes)) return false;
        const rUp = String(role || "").toUpperCase();
        const modUp = String(modality || "").toUpperCase();
        const isVid = modUp === "VIDEO";
        if (rUp === "ACESTEP" || rUp === "ACESTEP_LORA" || modUp === "AUDIO") {
            return assignAcestepToSunoStudio(rUp === "ACESTEP_LORA" || rUp === "LORA" ? "LORA" : "CHECKPOINT", filename);
        }
        if (rUp === "VLM") {
            return assignVlmToTimelineCompiler(filename);
        }
        if (rUp === "SEEDVR2" || rUp === "RIFE") {
            return assignVaultUpscalerOrRife(rUp, filename);
        }
        if (rUp === "UNET") {
            return assignAssetToSlot(isVid ? "video_unet_fl2va" : "image_unet_name", filename, isVid ? "VIDEO" : "IMAGE");
        }
        if (rUp === "TURBO_LORA") {
            return assignAssetToSlot(isVid ? "video_turbo_lora" : "image_turbo_lora", filename, isVid ? "VIDEO" : "IMAGE");
        }
        let updated = false;
        withEzCivitaiHubPushLock(() => {
            for (const gn of app.graph._nodes) {
                if (!isVid && isImageLoaderNode(gn)) {
                    ensureEzNodeLocalPriorityNonBlocking(gn);
                    if (rUp === "CLIP" && setNodeDownstreamWidget(gn, "clip_name", filename)) {
                        if (/qwen[\s_\-]?3\.5|qwen3_5|9b|moss/i.test(filename)) setNodeDownstreamWidget(gn, "clip_type", "moss_image");
                        else if (/qwen[\s_\-]?3[\s_\-]?0\.?6b|06b_base|(?:^|[\\/\s_\-.])anima(?:[\\/\s_\-.]|$|v\d|\d)/i.test(filename)) setNodeDownstreamWidget(gn, "clip_type", "anima");
                        else if (/qwen3vl|qwen3-vl|krea/i.test(filename)) setNodeDownstreamWidget(gn, "clip_type", "krea2");
                        updated = true;
                    }
                    if (rUp === "VAE" && setNodeDownstreamWidget(gn, "vae_name", filename)) updated = true;
                }
                if (isVid && isVideoLoaderNode(gn)) {
                    ensureEzNodeLocalPriorityNonBlocking(gn);
                    if (rUp === "CLIP" && setNodeDownstreamWidget(gn, "video_clip_name", filename)) {
                        if (/qwen3vl|qwen3-vl|krea|minimax|h3/i.test(filename)) setNodeDownstreamWidget(gn, "clip_type", "minimax");
                        updated = true;
                    }
                    if (rUp === "VAE" && setNodeDownstreamWidget(gn, "video_vae_name", filename)) updated = true;
                    if (rUp === "AUDIO_VAE" && setNodeDownstreamWidget(gn, "audio_vae_name", filename)) updated = true;
                }
            }
        });
        if (updated && app.graph) app.graph.setDirtyCanvas(true, true);
        return updated;
    };

    const isTrueTurboLoraName = (nameStr) => {
        const bLow = String(nameStr || "").split(/[\\/]/).pop().toLowerCase();
        if (!bLow) return false;
        const hasAccelToken = /(?:^|[\s_\-.])(dmd2|pcm|lcm|hyper[\s_\-]?sd|sdxl[\s_\-]?lightning|flux[\s_\-]?hyper|qwen[\s_\-]?image[\s_\-]?lightning|wan[\s_\-]?lightning|4[\s_\-]?steps?|8[\s_\-]?steps?|step600|step[\s_\-]?\d{3,4}|causvid|fast[\s_\-]?lora|turbo[\s_\-]?lora|lora[\s_\-]?turbo|lightning)(?:$|[\s_\-.])/i.test(bLow);
        if (hasAccelToken) return true;
        if (/(?:^|[\s_\-.])turbo(?:$|[\s_\-.])/i.test(bLow)) {
            if (/realism|realistic|style|detail|skin|face|portrait|anime|character|outfit|clothing|lighting|slider|concept|nsfw|beauty|girl|woman|photo|cinematic|enhancer|aesthetic/i.test(bLow) && !/4step|8step|lcm|dmd2|lightning|fast|accel/i.test(bLow)) {
                return false;
            }
            return true;
        }
        return false;
    };

    const detectFrontendAssetTrueRole = (nameStr, assetTypeHint = "") => {
        const raw = String(nameStr || "").trim();
        if (!raw || raw === "None") return "NONE";
        const normRel = raw.replace(/\\/g, "/").toLowerCase();
        let baseLow = normRel.split("/").pop();
        if (baseLow.startsWith("img_")) baseLow = baseLow.slice(4);
        if (baseLow.startsWith("vid_")) baseLow = baseLow.slice(4);
        if (baseLow.startsWith("aud_")) baseLow = baseLow.slice(4);
        if (normRel.startsWith("seedvr2/") || /^seedvr2_ema_/i.test(baseLow)) return "SEEDVR2";
        if (baseLow === "ema_vae_fp16.safetensors") return "SEEDVR2_VAE";
        if (normRel.startsWith("rife/") || /^rife4[0-9]\.pth$/i.test(baseLow)) return "RIFE";
        if (baseLow.includes("mmproj") && baseLow.endsWith(".gguf")) return "MMPROJ";
        const isVlmName = /qwen3vl|qwen3-vl|qwen3_vl|qwen2\.5-vl|qwen2_5_vl|qwen-vl|qwen_vl|huihui|llava|florence|minicpm|internvl/i.test(baseLow);
        if (isVlmName && baseLow.endsWith(".gguf")) return "VLM";
        if (isVlmName && /instruct|chat|8b|7b|32b/i.test(baseLow) && !/comfyui|4b_fp8_scaled|minimax_h3|nvfp4|awq|text_encoder/i.test(baseLow)) return "VLM";
        if (/qwen_0\.6b_ace15|qwen_1\.7b_ace15|qwen_4b_ace15/i.test(baseLow) || (baseLow.includes("ace15") && !/acestep_v1|ace_step_/i.test(baseLow))) return "CLIP";
        if (/qwen3vl|qwen3-vl|qwen3_vl|qwen2\.5-vl|qwen-vl|qwen_vl|t5xxl|umt5|clip_l|clip_g|text_encoder|te_fp8|llava_llama3/i.test(baseLow)) return "CLIP";
        if (baseLow.includes("audio_vae")) return "AUDIO_VAE";
        if (["ae.safetensors", "ae.sft", "ace_1.5_vae.safetensors", "qwen_image_vae.safetensors", "wan_2.1_vae.safetensors", "wan_2.2_vae.safetensors", "sdxl_vae.safetensors"].includes(baseLow) || /_vae|video_vae|flux_vae|vae_fp16|vae_bf16|vae_int8/i.test(baseLow)) return "VAE";
        const hintUp = String(assetTypeHint || "").toUpperCase();
        if (hintUp === "LORA" || /(?:^|[\s_\-.])(lora|lycoris|locon|loha|dora)(?:$|[\s_\-.])/i.test(baseLow)) return "LORA";
        return "UNET";
    };

    const isQwenTimelineNode = (gn) => {
        if (!gn || detectEzNodeEdition(gn) !== detectEzNodeEdition(node)) return false;
        const ct = stripEzEditionSuffix(String((gn && (gn.comfyClass || gn.type)) || ""));
        return ct === "EZCinematrixQwen3VLTimelineCompiler" || ct === "EZCinematrixQwenVLTimelineCompiler" || ct.includes("02_Cinematrix");
    };

    const isImageSamplerNode = (gn) => {
        if (!gn || detectEzNodeEdition(gn) !== detectEzNodeEdition(node)) return false;
        const ct = stripEzEditionSuffix(String((gn && (gn.comfyClass || gn.type)) || ""));
        return ct === "EZCinematrixKrea2ThreeStageSampler" || ct.includes("04_Cinematrix");
    };

    const isVideoSamplerNode = (gn) => {
        if (!gn || detectEzNodeEdition(gn) !== detectEzNodeEdition(node)) return false;
        const ct = stripEzEditionSuffix(String((gn && (gn.comfyClass || gn.type)) || ""));
        return ct.includes("07_Cinematrix_Joint_AV_Sampler") || ct.includes("EZCinematrixJointAVSampler") || ct.includes("EZCinematrixJointAVTemporalSampler");
    };

    const readGraphNodeWidgetVal = (gn, wName, fallback = undefined) => {
        if (!gn || !Array.isArray(gn.widgets)) return fallback;
        const w = gn.widgets.find(x => x && x.name === wName);
        return (w && w.value !== undefined && w.value !== null) ? w.value : fallback;
    };

    const hydrateSlotsFromGraphNodes = (opts = {}) => {
        if (!app || !app.graph || !Array.isArray(app.graph._nodes) || app.graph._nodes.length === 0) return false;
        let anyWidgetMutated = false;
        let imgCompFetchNeeded = false;
        let vidCompFetchNeeded = false;
        let sawLoaderNode = false;
        let sawImgLoader = false;
        let sawVidLoader = false;

        const setHubWidgetIfChanged = (wName, nextVal) => {
            if (nextVal === undefined) return false;
            const curVal = getWidgetVal(wName, undefined);
            if (typeof nextVal === "number") {
                if (Number.isNaN(nextVal)) return false;
                if (typeof curVal === "number" && Math.abs(curVal - nextVal) < 1e-4) return false;
                if (curVal !== undefined && !Number.isNaN(Number(curVal)) && Math.abs(Number(curVal) - nextVal) < 1e-4) return false;
            } else if (typeof nextVal === "boolean") {
                if (Boolean(curVal) === nextVal) return false;
            } else {
                if (String(curVal ?? "") === String(nextVal ?? "")) return false;
            }
            setWidgetVal(wName, nextVal);
            anyWidgetMutated = true;
            return true;
        };

        for (const gn of app.graph._nodes) {
            if (!gn || !Array.isArray(gn.widgets)) continue;
            if (!sawImgLoader && isImageLoaderNode(gn)) {
                sawImgLoader = true;
                sawLoaderNode = true;
                state.hasLiveImageLoader = true;
                const hubMode03 = String(readGraphNodeWidgetVal(gn, "remote_hub_mode", "local_priority") || "local_priority").trim().toLowerCase();
                const isHubOverride03 = hubMode03.startsWith("hub_override") || hubMode03.includes("civitai_hub_override");
                const rawUnet03 = String(readGraphNodeWidgetVal(gn, "unet_name", "None") || "None").trim() || "None";
                const rawClipType03 = String(readGraphNodeWidgetVal(gn, "clip_type", "") || "").trim();
                const rawClipName03 = String(readGraphNodeWidgetVal(gn, "clip_name", "") || "").trim();
                const rawVaeName03 = String(readGraphNodeWidgetVal(gn, "vae_name", "") || "").trim();
                state.liveImageResources = {
                    unet_name: rawUnet03,
                    clip_type: rawClipType03,
                    clip_name: rawClipName03,
                    vae_name: rawVaeName03,
                    remote_hub_mode: hubMode03
                };
                if (!isHubOverride03) {
                    if (setHubWidgetIfChanged("image_unet_name", rawUnet03)) imgCompFetchNeeded = true;
                    if (rawUnet03 !== "None") {
                        const inf03 = inferEzImageArchFromUnetName(rawUnet03);
                        if (inf03 && inf03.civitaiArch && setHubWidgetIfChanged("image_architecture", inf03.civitaiArch)) {
                            imgCompFetchNeeded = true;
                        }
                    } else if (rawClipType03) {
                        const infByClip = inferEzImageArchFromUnetName(rawClipType03);
                        if (infByClip && infByClip.civitaiArch && setHubWidgetIfChanged("image_architecture", infByClip.civitaiArch)) {
                            imgCompFetchNeeded = true;
                        }
                    }
                    const loraMap03 = [
                        { l10: "image_style_lora_1", l03: "style_lora_1", s10: "image_style_strength_1", s03: "style_strength_1", e10: "enable_image_lora_1", e03: "enable_style_lora_1" },
                        { l10: "image_style_lora_2", l03: "style_lora_2", s10: "image_style_strength_2", s03: "style_strength_2", e10: "enable_image_lora_2", e03: "enable_style_lora_2" },
                        { l10: "image_style_lora_3", l03: "style_lora_3", s10: "image_style_strength_3", s03: "style_strength_3", e10: "enable_image_lora_3", e03: "enable_style_lora_3" },
                        { l10: "image_style_lora_4", l03: "style_lora_4", s10: "image_style_strength_4", s03: "style_strength_4", e10: "enable_image_lora_4", e03: "enable_style_lora_4" },
                        { l10: "image_turbo_lora",   l03: "turbo_acceleration_lora_LOCKED", s10: "image_turbo_strength", s03: "turbo_strength", e10: "enable_image_turbo_lora", e03: "enable_turbo_lora" }
                    ];
                    for (const row of loraMap03) {
                        const hasLoraW = gn.widgets.some(x => x && x.name === row.l03);
                        const vL = hasLoraW
                            ? (String(readGraphNodeWidgetVal(gn, row.l03, "None") || "None").trim() || "None")
                            : "None";
                        if (setHubWidgetIfChanged(row.l10, vL)) imgCompFetchNeeded = true;
                        const rawS = readGraphNodeWidgetVal(gn, row.s03, undefined);
                        if (rawS !== undefined && !Number.isNaN(parseFloat(rawS))) {
                            setHubWidgetIfChanged(row.s10, parseFloat(rawS));
                        }
                        const rawE = readGraphNodeWidgetVal(gn, row.e03, undefined);
                        if (rawE !== undefined) {
                            if (setHubWidgetIfChanged(row.e10, Boolean(rawE))) imgCompFetchNeeded = true;
                        }
                    }
                }
            } else if (!sawVidLoader && isVideoLoaderNode(gn)) {
                sawVidLoader = true;
                sawLoaderNode = true;
                state.hasLiveVideoLoader = true;
                const hubMode05 = String(readGraphNodeWidgetVal(gn, "remote_hub_mode", "local_priority") || "local_priority").trim().toLowerCase();
                const isHubOverride05 = hubMode05.startsWith("hub_override") || hubMode05.includes("civitai_hub_override");
                const rawUnet05 = String(readGraphNodeWidgetVal(gn, "video_unet_fl2va", "None") || "None").trim() || "None";
                const rawClipType05 = String(readGraphNodeWidgetVal(gn, "clip_type", "") || "").trim();
                const rawClipName05 = String(readGraphNodeWidgetVal(gn, "video_clip_name", "") || "").trim();
                const rawVaeName05 = String(readGraphNodeWidgetVal(gn, "video_vae_name", "") || "").trim();
                const rawAudVae05 = String(readGraphNodeWidgetVal(gn, "audio_vae_name", "") || "").trim();
                state.liveVideoResources = {
                    unet_name: rawUnet05,
                    clip_type: rawClipType05,
                    clip_name: rawClipName05,
                    vae_name: rawVaeName05,
                    audio_vae_name: rawAudVae05,
                    remote_hub_mode: hubMode05
                };
                if (!isHubOverride05) {
                    if (setHubWidgetIfChanged("video_unet_fl2va", rawUnet05)) vidCompFetchNeeded = true;
                    if (rawUnet05 !== "None" || rawClipType05) {
                        const inf05 = inferEzVideoArchFromUnetName(rawUnet05 === "None" ? "" : rawUnet05, rawClipType05);
                        if (inf05 && inf05.civitaiArch && setHubWidgetIfChanged("video_architecture", inf05.civitaiArch)) {
                            vidCompFetchNeeded = true;
                        }
                    }
                    const loraMap05 = [
                        { l10: "video_lora_1", l05: "video_lora_1", s10: "video_lora_1_strength", s05: "lora_1_video_strength", e10: "enable_video_lora_1", e05: "enable_video_lora_1" },
                        { l10: "video_lora_2", l05: "video_lora_2", s10: "video_lora_2_strength", s05: "lora_2_video_strength", e10: "enable_video_lora_2", e05: "enable_video_lora_2" },
                        { l10: "video_lora_3", l05: "video_lora_3", s10: "video_lora_3_strength", s05: "lora_3_video_strength", e10: "enable_video_lora_3", e05: "enable_video_lora_3" },
                        { l10: "video_lora_4", l05: "video_lora_4", s10: "video_lora_4_strength", s05: "lora_4_video_strength", e10: "enable_video_lora_4", e05: "enable_video_lora_4" },
                        { l10: "video_turbo_lora", l05: "video_turbo_lora_LOCKED", s10: "video_turbo_strength", s05: "turbo_video_strength", e10: "enable_video_turbo_lora", e05: "enable_video_turbo_lora" }
                    ];
                    for (const row of loraMap05) {
                        const hasLoraW = gn.widgets.some(x => x && x.name === row.l05);
                        const vL = hasLoraW
                            ? (String(readGraphNodeWidgetVal(gn, row.l05, "None") || "None").trim() || "None")
                            : "None";
                        if (setHubWidgetIfChanged(row.l10, vL)) vidCompFetchNeeded = true;
                        const rawS = readGraphNodeWidgetVal(gn, row.s05, undefined);
                        if (rawS !== undefined && !Number.isNaN(parseFloat(rawS))) {
                            setHubWidgetIfChanged(row.s10, parseFloat(rawS));
                        }
                        const rawE = readGraphNodeWidgetVal(gn, row.e05, undefined);
                        if (rawE !== undefined) {
                            if (setHubWidgetIfChanged(row.e10, Boolean(rawE))) vidCompFetchNeeded = true;
                        }
                    }
                }
            } else if (isQwenTimelineNode(gn)) {
                const vlmVal = String(readGraphNodeWidgetVal(gn, "vlm_model_name", "") || "").trim();
                if (vlmVal && vlmVal !== "None") {
                    state.liveGraphVlmName = vlmVal;
                    if (state.imageCompanions && state.imageCompanions.vlm_companions) {
                        state.imageCompanions.vlm_companions.active_vlm_name = vlmVal;
                    }
                    if (state.videoCompanions && state.videoCompanions.vlm_companions) {
                        state.videoCompanions.vlm_companions.active_vlm_name = vlmVal;
                    }
                }
            } else if (isImageSamplerNode(gn)) {
                state.liveSampler04 = {
                    sampler: String(readGraphNodeWidgetVal(gn, "stage1_sampler_name", "") || ""),
                    scheduler: String(readGraphNodeWidgetVal(gn, "stage1_scheduler", "") || ""),
                    steps: readGraphNodeWidgetVal(gn, "stage1_steps", undefined),
                    cfg: readGraphNodeWidgetVal(gn, "stage1_cfg", undefined),
                    stage2_steps: readGraphNodeWidgetVal(gn, "stage2_steps", undefined),
                    denoise: readGraphNodeWidgetVal(gn, "i2i_denoise", undefined)
                };
            } else if (isVideoSamplerNode(gn)) {
                state.liveSampler07 = {
                    sampler: String(readGraphNodeWidgetVal(gn, "sampler_name", "") || ""),
                    scheduler: String(readGraphNodeWidgetVal(gn, "scheduler", "") || ""),
                    steps: readGraphNodeWidgetVal(gn, "steps", undefined),
                    cfg: readGraphNodeWidgetVal(gn, "cfg", undefined),
                    denoise: readGraphNodeWidgetVal(gn, "denoise", undefined)
                };
            }
        }
        if (!sawImgLoader) state.hasLiveImageLoader = false;
        if (!sawVidLoader) state.hasLiveVideoLoader = false;
        if (anyWidgetMutated) {
            const curRec = String(getWidgetVal("active_recipe_name", "None") || "None").trim();
            if (curRec && curRec !== "None") {
                setWidgetVal("active_recipe_name", "None");
            }
        }
        if (sawLoaderNode) {
            state._hydratedFromGraphOnce = true;
        }
        return { anyWidgetMutated, imgCompFetchNeeded, vidCompFetchNeeded };
    };

    const getAvailableSlotOptions = (slotKey, isLora, isVid) => {
        const modTarget = isVid ? "VIDEO" : "IMAGE";
        const isValidCandidateForSlot = (nameVal) => {
            if (!nameVal || nameVal === "None") return false;
            if (!isLora) {
                if (detectFrontendAssetTrueRole(nameVal, "Checkpoint") !== "UNET") return false;
                const bLow = String(nameVal).split(/[\\/]/).pop().toLowerCase();
                const isVidUnet = /(?:^|[\s_\-.])(minimax|h3|fl2va|ref2va|hailuo|wan2\.1|wan2\.2|wan2|wan_video|ltxv|ltx[\s_\-]?video|hunyuan[\s_\-]?video|mochi|cogvideox)(?:$|[\s_\-.])|^vid_/i.test(bLow);
                const isImgUnet = /(?:^|[\s_\-.])(krea2?|moss(?:[\s_\-]?(?:image|sft|base|5b|dmd))?|flux|chroma|sdxl|pony|pdxl|autismmix|illustrious|ilxl|noobai|wainsfw|inanime|arblend|juggernaut|realvis|lustify|qwen[\s_\-]?image|sd1\.?5|sd3\.?5|playground|pixart|auraflow|kolors)(?:$|[\s_\-.])|^img_/i.test(bLow);
                if (!isVid && isVidUnet && !isImgUnet) return false;
                if (isVid && isImgUnet && !isVidUnet) return false;
            }
            return true;
        };
        const fromCatalog = (isLora ? state.localLoras : state.localModels)
            .filter(it => (!it.modality || it.modality === modTarget || it.modality === "UNKNOWN") && isValidCandidateForSlot(it.name))
            .map(it => ({
                name: it.name,
                badge: it.is_optimal_for_tier ? "🏆 " : (it.optimal_tier_level === "SUBOPTIMAL" ? "⚠️ " : ""),
                size_mb: it.size_mb || 0
            }));
        const seen = new Set(fromCatalog.map(x => x.name));
        if (Array.isArray(node.widgets)) {
            const nw = node.widgets.find(x => x && x.name === slotKey);
            const vals = (nw && nw.options && Array.isArray(nw.options.values)) ? nw.options.values : [];
            for (const v of vals) {
                if (v && v !== "None" && !seen.has(v) && isValidCandidateForSlot(v)) {
                    seen.add(v);
                    fromCatalog.push({ name: v, badge: "", size_mb: 0 });
                }
            }
        }
        return fromCatalog;
    };

    const assignAssetToSlot = (slotKey, filename, itemModality, triggerWords = [], thumbFile = "", optSettings = null) => {
        const isVideoSlot = slotKey.startsWith("video_");
        const isUnetSlot = slotKey === "image_unet_name" || slotKey === "video_unet_fl2va";
        if (isUnetSlot && filename && filename !== "None") {
            const trueRole = detectFrontendAssetTrueRole(filename, "Checkpoint");
            if (trueRole === "VLM" || trueRole === "MMPROJ") {
                assignVlmToTimelineCompiler(filename);
                state.statusMsg = `🧠 ${ezUi("hub.routed_vlm", "Auto-routed Qwen3-VL")} (${shortLabel(filename)}) -> [02]!`;
                syncAllViews();
                return true;
            }
            if (trueRole === "CLIP") {
                const targetMod = isVideoSlot ? "VIDEO" : "IMAGE";
                syncResourceToDownstreamGraphNodes("CLIP", filename, targetMod);
                state.statusMsg = `🔤 ${ezUi("hub.routed_clip", "Auto-routed Text Encoder")} (${shortLabel(filename)}) -> ${isVideoSlot ? "[05] video_clip_name" : "[03] clip_name"}!`;
                syncAllViews();
                return true;
            }
            if (trueRole === "VAE" || trueRole === "AUDIO_VAE") {
                const targetMod = trueRole === "AUDIO_VAE" || isVideoSlot ? "VIDEO" : "IMAGE";
                syncResourceToDownstreamGraphNodes(trueRole, filename, targetMod);
                state.statusMsg = `🎨 ${ezUi("hub.routed_vae", "Auto-routed")} ${trueRole} (${shortLabel(filename)}) -> ${targetMod === "VIDEO" ? "[05]" : "[03]"} VAE!`;
                syncAllViews();
                return true;
            }
        }
        const normMod = String(itemModality || "").toUpperCase();
        if (normMod === "AUDIO") {
            const isLoraSlot = slotKey.includes("lora");
            const ok12 = assignAcestepToSunoStudio(isLoraSlot ? "LORA" : "CHECKPOINT", filename);
            state.statusMsg = ok12
                ? `🎹 Auto-routed AUDIO asset (${shortLabel(filename)}) -> [12] ACE-Step 1.5 Music Studio!`
                : `⛔ MODALITY LOCK: AUDIO asset (${shortLabel(filename)}) belongs in EZ [12] Suno & ACE-Step Music Studio!`;
            syncAllViews();
            return ok12;
        }
        if (isVideoSlot && normMod === "IMAGE") {
            state.statusMsg = "⛔ MODALITY LOCK: Image asset cannot be sent to a VIDEO slot!";
            syncAllViews();
            return false;
        }
        if (!isVideoSlot && normMod === "VIDEO") {
            state.statusMsg = "⛔ MODALITY LOCK: Video asset cannot be sent to an IMAGE slot!";
            syncAllViews();
            return false;
        }
        setWidgetVal(slotKey, filename);
        if (String(getWidgetVal("active_recipe_name", "None") || "None") !== "None") {
            setWidgetVal("active_recipe_name", "None");
        }
        if (slotKey === "image_unet_name" && filename && filename !== "None") {
            const infArch = inferEzImageArchFromUnetName(filename);
            setWidgetVal("image_architecture", infArch.civitaiArch);
        } else if (slotKey === "video_unet_fl2va" && filename && filename !== "None") {
            const infVidArch = inferEzVideoArchFromUnetName(filename);
            setWidgetVal("video_architecture", infVidArch.civitaiArch);
        }
        const sKey = SLOT_STRENGTH_MAP[slotKey];
        let appliedStrength = null;
        if (sKey && optSettings && typeof optSettings.rec_strength === "number") {
            appliedStrength = optSettings.rec_strength;
            setWidgetVal(sKey, appliedStrength);
        } else if (sKey) {
            appliedStrength = parseFloat(getWidgetVal(sKey, 0.75));
        }
        syncSlotToDownstreamGraphNodes(slotKey, filename, appliedStrength);
        if (Array.isArray(triggerWords) && triggerWords.length > 0) {
            const curTw = String(getWidgetVal("trigger_words", "") || "").trim();
            const merged = Array.from(new Set(
                (curTw ? curTw.split(",").map(x => x.trim()) : []).concat(triggerWords.map(x => String(x).trim()))
            )).filter(Boolean).join(", ");
            setWidgetVal("trigger_words", merged);
        }
        if (thumbFile) state.lastThumbFile = thumbFile;
        const activeArchNow = getWidgetVal(isVideoSlot ? "video_architecture" : "image_architecture", isVideoSlot ? "MiniMax H3" : "KREA2");
        fetchArchitectureCompanions(activeArchNow, isVideoSlot ? "VIDEO" : "IMAGE", "resolve");
        state.statusMsg = `📤 Sent ${shortLabel(filename)} -> ${slotKey} (& synced to ${isVideoSlot ? "[05]" : "[03]"})${optSettings && optSettings.rec_strength ? ` [Rec: ${optSettings.rec_strength}]` : ""}`;
        syncAllViews();
        return true;
    };

    const autoAssignNextSlot = (filename, assetType, modality, isTurbo = false, triggerWords = [], thumbFile = "", optSettings = null) => {
        const modUp = String(modality || "").toUpperCase();
        const isVid = modUp === "VIDEO";
        const isCheck = String(assetType || "").toUpperCase() !== "LORA";
        if (modUp === "AUDIO") {
            const ok12 = assignAcestepToSunoStudio(isCheck ? "CHECKPOINT" : "LORA", filename);
            state.statusMsg = ok12
                ? `🎹 Sent ${shortLabel(filename)} -> [12] ACE-Step 1.5 ${isCheck ? "Model" : "LoRA"}!`
                : `🎹 Downloaded ${shortLabel(filename)} for [12] ACE-Step 1.5 Music Studio.`;
            syncAllViews();
            return ok12;
        }
        if (isCheck) {
            const trueRole = detectFrontendAssetTrueRole(filename, assetType);
            if (trueRole === "VLM" || trueRole === "MMPROJ") {
                assignVlmToTimelineCompiler(filename);
                state.statusMsg = `🧠 ${ezUi("hub.linked_to", "Linked")} ${shortLabel(filename)} -> [02] Qwen3-VL Timeline!`;
                syncAllViews();
                return true;
            }
            if (trueRole === "CLIP" || trueRole === "VAE" || trueRole === "AUDIO_VAE") {
                syncResourceToDownstreamGraphNodes(trueRole, filename, trueRole === "AUDIO_VAE" || isVid ? "VIDEO" : "IMAGE");
                state.statusMsg = `✅ ${ezUi("hub.linked_to", "Linked")} ${shortLabel(filename)} (${trueRole}) -> ${isVid ? "[05]" : "[03]"}!`;
                syncAllViews();
                return true;
            }
            return assignAssetToSlot(isVid ? "video_unet_fl2va" : "image_unet_name", filename, isVid ? "VIDEO" : "IMAGE", triggerWords, thumbFile, optSettings);
        }
        if (isTurbo || isTrueTurboLoraName(filename)) {
            return assignAssetToSlot(isVid ? "video_turbo_lora" : "image_turbo_lora", filename, isVid ? "VIDEO" : "IMAGE", triggerWords, thumbFile, optSettings);
        }
        const slots = isVid
            ? ["video_lora_1", "video_lora_2", "video_lora_3", "video_lora_4"]
            : ["image_style_lora_1", "image_style_lora_2", "image_style_lora_3", "image_style_lora_4"];
        const target = slots.find(s => String(getWidgetVal(s, "None")) === "None") || slots[0];
        return assignAssetToSlot(target, filename, isVid ? "VIDEO" : "IMAGE", triggerWords, thumbFile, optSettings);
    };

    const applyOptimalSettingsToConnectedGraph = (isVid) => {
        const comp = isVid ? state.videoCompanions : state.imageCompanions;
        const opt = (comp && comp.optimal_settings) || (isVid
            ? { sampler: "res_multistep", scheduler: "simple", steps: 8, cfg: 1.0, denoise: 1.0, shift_video: 5.0, shift_audio: 3.0 }
            : { sampler: "euler", scheduler: "beta / simple", steps: 52, cfg: 3.0, denoise: 0.75, stage1_steps: 52, stage1_cfg: 3.0, stage1_sampler: "euler", stage1_scheduler: "beta", stage2_steps: 14, stage2_cfg: 1.0, stage2_sampler: "euler", stage2_scheduler: "simple", handoff_percent: 16.0, stage3_handoff_percent: 90.0 });
        const isDistilled = Boolean(opt.is_distilled_checkpoint);
        const recTurboStr = typeof opt.turbo_strength === "number" ? opt.turbo_strength : (isDistilled ? 0.0 : (isVid ? 1.0 : 0.9));
        const loraProfiles = Array.isArray(opt.selected_lora_profiles) ? opt.selected_lora_profiles : [];
        const resolveSlotProfile = (slotIdx, lName) => {
            const bName = String(lName || "").split(/[\\/]/).pop().toLowerCase();
            return loraProfiles.find(lp => lp && (
                lp.slot_index === slotIdx ||
                (lp.lora_name && bName && (
                    bName === String(lp.lora_name).split(/[\\/]/).pop().toLowerCase() ||
                    bName.includes(String(lp.lora_name).toLowerCase())
                ))
            )) || null;
        };
        const resolveSlotBalancedWeight = (slotIdx, lName, fallbackVal) => {
            const profMatch = resolveSlotProfile(slotIdx, lName);
            if (profMatch && typeof profMatch.stack_balanced_strength === "number") {
                return profMatch.stack_balanced_strength;
            }
            if (profMatch && typeof profMatch.rec_strength === "number") {
                return profMatch.rec_strength;
            }
            return fallbackVal;
        };
        let activeUnet = String(getWidgetVal(isVid ? "video_unet_fl2va" : "image_unet_name", "None") || "None");
        if ((activeUnet === "None" || !activeUnet) && comp && comp.unet_name && comp.unet_name !== "None") {
            activeUnet = String(comp.unet_name);
            setWidgetVal(isVid ? "video_unet_fl2va" : "image_unet_name", activeUnet);
        }
        let activeTurbo = String(getWidgetVal(isVid ? "video_turbo_lora" : "image_turbo_lora", "None") || "None");
        if ((activeTurbo === "None" || !activeTurbo) && !isDistilled && comp && comp.turbo_lora_name && comp.turbo_lora_name !== "None") {
            activeTurbo = String(comp.turbo_lora_name);
            setWidgetVal(isVid ? "video_turbo_lora" : "image_turbo_lora", activeTurbo);
        }
        const activeLoraSlots = [];
        if (isVid) {
            for (const idx of [1, 2, 3, 4]) {
                const vVal = String(getWidgetVal(`video_lora_${idx}`, "None") || "None");
                const defW = /motion/i.test(vVal) ? 0.16 : (idx === 1 ? 0.25 : 0.20);
                const wStr = (vVal !== "None" && vVal !== "")
                    ? resolveSlotBalancedWeight(idx, vVal, defW)
                    : parseFloat(getWidgetVal(`video_lora_${idx}_strength`, defW));
                if (vVal !== "None" && vVal !== "") {
                    setWidgetVal(`video_lora_${idx}_strength`, wStr);
                }
                activeLoraSlots.push({ idx, name: vVal, strength: wStr, prof: resolveSlotProfile(idx, vVal) });
            }
            setWidgetVal("video_turbo_strength", recTurboStr);
        } else {
            for (const idx of [1, 2, 3, 4]) {
                const iVal = String(getWidgetVal(`image_style_lora_${idx}`, "None") || "None");
                const wStr = (iVal !== "None" && iVal !== "")
                    ? resolveSlotBalancedWeight(idx, iVal, 0.72)
                    : parseFloat(getWidgetVal(`image_style_strength_${idx}`, 0.72));
                if (iVal !== "None" && iVal !== "") {
                    setWidgetVal(`image_style_strength_${idx}`, wStr);
                }
                activeLoraSlots.push({ idx, name: iVal, strength: wStr, prof: resolveSlotProfile(idx, iVal) });
            }
            setWidgetVal("image_turbo_strength", recTurboStr);
        }
        const graphNodes = (app.graph && app.graph._nodes) || [];
        let updatedCount = 0;
        const syncedModelsSummary = [];
        withEzCivitaiHubPushLock(() => {
        for (const gn of graphNodes) {
            const ct = String(gn.comfyClass || gn.type || "");
            if (isVid && isVideoLoaderNode(gn)) {
                if (activeUnet && activeUnet !== "None") {
                    setNodeDownstreamWidget(gn, "video_unet_fl2va", activeUnet);
                    syncedModelsSummary.push(`UNet: ${shortLabel(activeUnet)}`);
                }
                if (comp && comp.clip_name && comp.clip_name !== "None") {
                    setNodeDownstreamWidget(gn, "video_clip_name", comp.clip_name);
                }
                if (comp && comp.clip_type) {
                    setNodeDownstreamWidget(gn, "clip_type", comp.clip_type);
                }
                if (comp && comp.vae_name && comp.vae_name !== "None") {
                    setNodeDownstreamWidget(gn, "video_vae_name", comp.vae_name);
                }
                if (comp && comp.audio_vae_name && comp.audio_vae_name !== "None") {
                    setNodeDownstreamWidget(gn, "audio_vae_name", comp.audio_vae_name);
                }
                for (const slotObj of activeLoraSlots) {
                    const idx = slotObj.idx;
                    const lName = slotObj.name || "None";
                    const lp = slotObj.prof;
                    const isAud = /audio|sound|voice|vocal|sfx|moaw|moan|whisper/i.test(lName) && !/turbo/i.test(lName);
                    setNodeDownstreamWidget(gn, `video_lora_${idx}`, lName);
                    setNodeDownstreamWidget(gn, `lora_${idx}_video_strength`, slotObj.strength);
                    setNodeDownstreamWidget(gn, `lora_${idx}_vis_strength`, (lp && typeof lp.vis_strength === "number") ? lp.vis_strength : (isAud ? 0.0 : 1.0));
                    setNodeDownstreamWidget(gn, `lora_${idx}_audio_strength`, (lp && typeof lp.audio_strength === "number") ? lp.audio_strength : (isAud ? 1.0 : 0.0));
                    setNodeDownstreamWidget(gn, `lora_${idx}_clip_strength`, (lp && typeof lp.clip_strength === "number") ? lp.clip_strength : 0.0);
                    if (lName !== "None") {
                        syncedModelsSummary.push(`LoRA ${idx}: ${shortLabel(lName)} (${ Number(slotObj.strength).toFixed(2) })`);
                    }
                }
                if (activeTurbo && activeTurbo !== "None") {
                    setNodeDownstreamWidget(gn, "video_turbo_lora_LOCKED", activeTurbo);
                    syncedModelsSummary.push(`Turbo: ${shortLabel(activeTurbo)} (${Number(recTurboStr).toFixed(2)})`);
                }
                const turboProf = resolveSlotProfile(4, activeTurbo);
                setNodeDownstreamWidget(gn, "turbo_video_strength", recTurboStr);
                setNodeDownstreamWidget(gn, "turbo_vis_strength", (turboProf && typeof turboProf.vis_strength === "number") ? turboProf.vis_strength : 1.0);
                setNodeDownstreamWidget(gn, "turbo_audio_strength", (turboProf && typeof turboProf.audio_strength === "number") ? turboProf.audio_strength : 1.0);
                setNodeDownstreamWidget(gn, "shift_video", opt.shift_video ?? 5.0);
                setNodeDownstreamWidget(gn, "shift_audio", opt.shift_audio ?? 3.0);
                updatedCount++;
            } else if (isVid && (ct.includes("07_Cinematrix_Joint_AV_Sampler") || ct.includes("EZCinematrixJointAVSampler") || ct.includes("EZCinematrixJointAVTemporalSampler"))) {
                setNodeDownstreamWidget(gn, "sampler_name", opt.sampler || "res_multistep");
                setNodeDownstreamWidget(gn, "scheduler", opt.scheduler || "simple");
                setNodeDownstreamWidget(gn, "steps", opt.steps || 8);
                setNodeDownstreamWidget(gn, "cfg", opt.cfg ?? 1.0);
                setNodeDownstreamWidget(gn, "denoise", opt.denoise ?? 1.0);
                updatedCount++;
            } else if (!isVid && isImageLoaderNode(gn)) {
                if (activeUnet && activeUnet !== "None") {
                    setNodeDownstreamWidget(gn, "unet_name", activeUnet);
                    syncedModelsSummary.push(`UNet: ${shortLabel(activeUnet)}`);
                }
                if (comp && comp.clip_name && comp.clip_name !== "None") setNodeDownstreamWidget(gn, "clip_name", comp.clip_name);
                if (comp && comp.clip_type) setNodeDownstreamWidget(gn, "clip_type", comp.clip_type);
                if (comp && comp.vae_name && comp.vae_name !== "None") setNodeDownstreamWidget(gn, "vae_name", comp.vae_name);
                if (opt.clip_skip) {
                    setNodeDownstreamWidget(gn, "stop_at_clip_layer", -Math.abs(Number(opt.clip_skip) || 1));
                }
                for (const slotObj of activeLoraSlots) {
                    const idx = slotObj.idx;
                    const lName = slotObj.name || "None";
                    const lp = slotObj.prof;
                    setNodeDownstreamWidget(gn, `style_lora_${idx}`, lName);
                    setNodeDownstreamWidget(gn, `style_strength_${idx}`, slotObj.strength);
                    setNodeDownstreamWidget(gn, `style_clip_strength_${idx}`, (lp && typeof lp.clip_strength === "number") ? lp.clip_strength : 1.0);
                    if (lName !== "None") {
                        syncedModelsSummary.push(`LoRA ${idx}: ${shortLabel(lName)} (${Number(slotObj.strength).toFixed(2)})`);
                    }
                }
                if (activeTurbo && activeTurbo !== "None") {
                    setNodeDownstreamWidget(gn, "turbo_acceleration_lora_LOCKED", activeTurbo);
                    syncedModelsSummary.push(`Turbo: ${shortLabel(activeTurbo)} (${Number(recTurboStr).toFixed(2)})`);
                }
                setNodeDownstreamWidget(gn, "turbo_strength", recTurboStr);
                updatedCount++;
            } else if (!isVid && (ct.includes("EZCinematrixKrea2ThreeStageSampler") || ct.includes("04_Cinematrix"))) {
                setNodeDownstreamWidget(gn, "handoff_percent", opt.handoff_percent ?? 58.0);
                setNodeDownstreamWidget(gn, "stage3_handoff_percent", opt.stage3_handoff_percent ?? 90.0);
                setNodeDownstreamWidget(gn, "stage1_steps", opt.stage1_steps ?? 52);
                setNodeDownstreamWidget(gn, "stage1_cfg", opt.stage1_cfg ?? 3.0);
                setNodeDownstreamWidget(gn, "stage1_sampler_name", opt.stage1_sampler || "euler");
                setNodeDownstreamWidget(gn, "stage1_scheduler", opt.stage1_scheduler || "beta");
                setNodeDownstreamWidget(gn, "stage2_steps", opt.stage2_steps ?? 14);
                setNodeDownstreamWidget(gn, "stage2_cfg", opt.stage2_cfg ?? 1.0);
                setNodeDownstreamWidget(gn, "stage2_sampler_name", opt.stage2_sampler || "euler");
                setNodeDownstreamWidget(gn, "stage2_scheduler", opt.stage2_scheduler || "simple");
                updatedCount++;
            }
        }
        });
        if (app.graph) app.graph.setDirtyCanvas(true, true);
        const syncedStr = syncedModelsSummary.length > 0 ? ` [${syncedModelsSummary.join(" · ")}]` : "";
        state.statusMsg = `⚡ ${ezUi("hub.applied_opt", "Applied Model, LoRAs & Optimal Settings")} (${opt.sampler}/${opt.scheduler}, Steps ${opt.steps}, CFG ${opt.cfg}) -> ${updatedCount} (${isVid ? "[05] & [07]" : "[03] & [04]"})${syncedStr}!`;
        syncAllViews();
    };

    const pollDownloadsStatus = async () => {
        try {
            const r = await api.fetchApi("/ez_cinematrix/civitai/downloads_status");
            const d = await r.json();
            if (d && d.status === "ok") {
                const qList = Array.isArray(d.downloads) ? d.downloads : (Array.isArray(d.files) ? d.files : []);
                state.downloadsQueue = qList;
                if (d.summary) state.downloadsSummary = d.summary;
                const activeCnt = (state.downloadsSummary && state.downloadsSummary.active_count) || 0;
                const compCnt = (state.downloadsSummary && state.downloadsSummary.completed_count) || 0;
                if (compCnt > (state.lastCompletedCount || 0)) {
                    state.lastCompletedCount = compCnt;
                    fetchLocalCatalog();
                    const newestDone = qList.find(x => x.status === "completed");
                    if (newestDone && activeCnt === 0) {
                        state.statusMsg = `✅ ${ezUi("hub.dl_complete", "Download complete")} (${newestDone.total_mb || newestDone.downloaded_mb || 0} MB): ${newestDone.filename}`;
                    }
                }
                const newestErr = qList.find(x => x.status === "failed" || x.status === "error");
                if (newestErr && activeCnt === 0 && newestErr.error) {
                    state.statusMsg = `❌ ${ezUi("hub.dl_error", "Download error")} (${newestErr.filename}): ${newestErr.error}`;
                }
                if (activeCnt > 0) {
                    const topAct = state.downloadsQueue.find(x => x.status === "downloading");
                    if (topAct) {
                        state.statusMsg = `⬇️ ${ezUi("hub.downloading", "Downloading")} ${topAct.filename}: ${Number(topAct.percent || 0).toFixed(1)}% (${topAct.downloaded_mb}/${topAct.total_mb} MB @ ${topAct.speed_mbps} MB/s, ETA ${Math.round(topAct.eta_sec || 0)}s)`;
                    }
                    ensureDownloadPolling(true);
                } else if (state.dlPollTimer) {
                    clearInterval(state.dlPollTimer);
                    state.dlPollTimer = null;
                }
                syncAllViews();
            }
        } catch (e) {}
    };

    const ensureDownloadPolling = (start = true) => {
        if (!start) {
            if (state.dlPollTimer) {
                clearInterval(state.dlPollTimer);
                state.dlPollTimer = null;
            }
            return;
        }
        if (!state.dlPollTimer) {
            state.dlPollTimer = setInterval(() => {
                pollDownloadsStatus();
            }, 900);
        }
    };

    const getActiveGraphHardwareTier = () => {
        try {
            const gNodes = (app.graph && app.graph._nodes) || [];
            for (const gn of gNodes) {
                const ct = String(gn.comfyClass || gn.type || "");
                if (ct.includes("EZCinematrixCanvasIngest") || ct.includes("01_Cinematrix")) {
                    const w = Array.isArray(gn.widgets) ? gn.widgets.find(x => x.name === "hardware_tier") : null;
                    if (w && w.value) return String(w.value);
                }
            }
        } catch (e) {}
        return "auto_from_devops_tier";
    };

    const getActiveGraphContentRating = () => {
        try {
            const gNodes = (app.graph && app.graph._nodes) || [];
            for (const gn of gNodes) {
                const ct = String(gn.comfyClass || gn.type || "");
                if (ct.includes("EZCinematrix") || ct.includes("01_Cinematrix") || ct.includes("02_Cinematrix")) {
                    const w = Array.isArray(gn.widgets) ? gn.widgets.find(x => x.name === "content_rating" || x.name === "rating_tier") : null;
                    if (w && w.value) return String(w.value);
                }
            }
        } catch (e) {}
        return "Uncensored";
    };

    const fetchStatusAndRecipes = async () => {
        try {
            const tierSel = encodeURIComponent(getActiveGraphHardwareTier());
            const cRating = encodeURIComponent(getActiveGraphContentRating());
            const r = await api.fetchApi(`/ez_cinematrix/civitai/status?tier_selection=${tierSel}&content_rating=${cRating}`);
            const d = await r.json();
            if (d) {
                state.licensed = Boolean(d.licensed || (d.license && d.license.licensed));
                state.hasKey = Boolean(d.has_key || d.has_api_key);
                state.maskedKey = d.masked_api_key || "";
                state.hasHfToken = Boolean(d.has_hf_token);
                state.maskedHfToken = d.masked_hf_token || "";
                state.cacheFiles = (d.cache && d.cache.remaining_files) || d.cache_files || 0;
                if (Array.isArray(d.recipes)) state.recipes = d.recipes;
                if (d.system_tier) state.systemTier = d.system_tier;
                if (d.image_companions && !state._lastSyncedImgSig) state.imageCompanions = d.image_companions;
                if (d.video_companions && !state._lastSyncedVidSig) state.videoCompanions = d.video_companions;
            }
        } catch (e) {}
        pollDownloadsStatus();
        syncAllViews();
    };

    const fetchArchitectureCompanions = async (arch, modality, action = "resolve") => {
        const isV = String(modality || "").toUpperCase() === "VIDEO";
        const selModel = String(getWidgetVal(isV ? "video_unet_fl2va" : "image_unet_name", "None"));
        const selLoras = isV
            ? [getWidgetVal("video_lora_1", "None"), getWidgetVal("video_lora_2", "None"), getWidgetVal("video_lora_3", "None"), getWidgetVal("video_lora_4", "None"), getWidgetVal("video_turbo_lora", "None")]
            : [getWidgetVal("image_style_lora_1", "None"), getWidgetVal("image_style_lora_2", "None"), getWidgetVal("image_style_lora_3", "None"), getWidgetVal("image_style_lora_4", "None"), getWidgetVal("image_turbo_lora", "None")];
        const tierSelection = getActiveGraphHardwareTier();
        const contentRating = getActiveGraphContentRating();
        if (action === "download") {
            const startTpl = ezUi("hub.dl_companions_start", "Downloading missing VAE & CLIP for {arch}...")
                .replace(/\{arch\}/g, String(arch || ""))
                .replace(/\{tier\}/g, String(tierSelection || "Auto"));
            state.statusMsg = `⬇️ ${startTpl}`;
            syncAllViews();
        }
        try {
            const r = await api.fetchApi("/ez_cinematrix/civitai/companions", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ architecture: arch, modality, selected_model: selModel, selected_loras: selLoras, tier_selection: tierSelection, content_rating: contentRating, action })
            });
            const d = await r.json();
            if (d && d.status === "ok") {
                if (d.system_tier) state.systemTier = d.system_tier;
                if (isV) state.videoCompanions = d;
                else state.imageCompanions = d;
                if (state.liveGraphVlmName && d.vlm_companions) {
                    d.vlm_companions.active_vlm_name = state.liveGraphVlmName;
                }
                if (action === "download") {
                    const dlList = Array.isArray(d.downloaded) ? d.downloaded : [];
                    const dlCount = dlList.length;
                    state.statusMsg = dlCount > 0
                        ? `✓ ${ezUi("hub.dl_companions_done", "Downloaded matching VAE/CLIP resources ({count})").replace(/\{count\}/g, String(dlCount)).replace(/\{files\}/g, dlList.join(", "))} (${arch})!`
                        : `✓ ${ezUi("hub.dl_companions_exists", "All {arch} VAE/CLIP resources already exist on disk").replace(/\{arch\}/g, String(arch || ""))}.`;
                }
            }
        } catch (e) {}
        syncAllViews();
    };

    const syncFromDownstreamGraphNodes = (opts = {}) => {
        if (EZ_CIVITAI_HUB_PUSH_LOCK) return;
        const res = hydrateSlotsFromGraphNodes(opts) || {};
        const iArch = String(getWidgetVal("image_architecture", "KREA2"));
        const iUnet = String(getWidgetVal("image_unet_name", "None"));
        const iSig = [
            iArch, iUnet,
            getWidgetVal("image_style_lora_1", "None"), getWidgetVal("enable_image_lora_1", true),
            getWidgetVal("image_style_lora_2", "None"), getWidgetVal("enable_image_lora_2", true),
            getWidgetVal("image_style_lora_3", "None"), getWidgetVal("enable_image_lora_3", true),
            getWidgetVal("image_style_lora_4", "None"), getWidgetVal("enable_image_lora_4", true),
            getWidgetVal("image_turbo_lora", "None"), getWidgetVal("enable_image_turbo_lora", true)
        ].join("|");
        const vArch = String(getWidgetVal("video_architecture", "MiniMax H3"));
        const vUnet = String(getWidgetVal("video_unet_fl2va", "None"));
        const vSig = [
            vArch, vUnet,
            getWidgetVal("video_lora_1", "None"), getWidgetVal("enable_video_lora_1", true),
            getWidgetVal("video_lora_2", "None"), getWidgetVal("enable_video_lora_2", true),
            getWidgetVal("video_lora_3", "None"), getWidgetVal("enable_video_lora_3", true),
            getWidgetVal("video_lora_4", "None"), getWidgetVal("enable_video_lora_4", true),
            getWidgetVal("video_turbo_lora", "None"), getWidgetVal("enable_video_turbo_lora", true)
        ].join("|");

        if (opts && opts.sourceNode) {
            const sb = stripEzEditionSuffix(String(opts.sourceNode.comfyClass || opts.sourceNode.type || ""));
            if (opts.reason === "widget_edit") {
                if (sb === "EZCinematrixImageModelAndLoraSplitter" || sb.includes("03_Cinematrix")) {
                    state.statusMsg = `🔄 Synced [10] Image Hub <- EZ [03] (${iArch}: ${shortLabel(iUnet)})`;
                } else if (sb === "EZCinematrixVideoEngineAndLoraStack" || sb.includes("05_Cinematrix")) {
                    state.statusMsg = `🔄 Synced [10] Video Hub <- EZ [05] (${vArch}: ${shortLabel(vUnet)})`;
                } else if (sb === "EZCinematrixQwenVLTimelineCompiler" || sb.includes("02_Cinematrix")) {
                    if (state.liveGraphVlmName) {
                        state.statusMsg = `🔄 Synced [10] Qwen-VL <- EZ [02] (${shortLabel(state.liveGraphVlmName)})`;
                    }
                }
            }
        }

        if (res.imgCompFetchNeeded || state._lastSyncedImgSig !== iSig) {
            state._lastSyncedImgSig = iSig;
            fetchArchitectureCompanions(iArch, "IMAGE", "resolve");
        }
        if (res.vidCompFetchNeeded || state._lastSyncedVidSig !== vSig) {
            state._lastSyncedVidSig = vSig;
            fetchArchitectureCompanions(vArch, "VIDEO", "resolve");
        }
        syncAllViews();
    };

    node._ezSyncFromDownstreamGraph = syncFromDownstreamGraphNodes;

    node._ezSyncFromImageLoader = (unetName, infArch) => {
        if (EZ_CIVITAI_HUB_PUSH_LOCK) return;
        if (unetName && unetName !== "None" && infArch && infArch.civitaiArch) {
            const targetArch = String(infArch.civitaiArch);
            setWidgetVal("image_architecture", targetArch);
            setWidgetVal("image_unet_name", String(unetName));
            state.statusMsg = `🔄 Synced [10] Image Hub -> ${targetArch} (from EZ [03]: ${shortLabel(unetName)})`;
        }
        syncFromDownstreamGraphNodes({ reason: "widget_edit" });
    };

    const fetchLocalCatalog = async () => {
        try {
            hydrateSlotsFromGraphNodes();
            const tierSel = encodeURIComponent(getActiveGraphHardwareTier());
            const cRating = encodeURIComponent(getActiveGraphContentRating());
            const r = await api.fetchApi(`/ez_cinematrix/civitai/local_catalog?tier_selection=${tierSel}&content_rating=${cRating}`);
            const d = await r.json();
            if (d && d.status === "ok") {
                state.localLoras = Array.isArray(d.loras) ? d.loras : [];
                state.localModels = Array.isArray(d.models) ? d.models : [];
                state.localResources = Array.isArray(d.resources) ? d.resources : [];
                if (d.system_tier) state.systemTier = d.system_tier;
                state.duplicateSummary = d.duplicate_summary || { total_groups: 0, total_duplicate_files: 0, reclaimable_mb: 0 };
            }
        } catch (e) {}
        syncAllViews();
    };

    const deleteLocalAsset = async (category, relName) => {
        if (!category || !relName) return;
        state.statusMsg = `🗑️ ${ezUi("hub.deleting", "Deleting")} ${shortLabel(relName)} (models/${category})...`;
        state.pendingDeleteKey = "";
        syncAllViews();
        try {
            const r = await api.fetchApi("/ez_cinematrix/civitai/delete_local", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ category, name: relName })
            });
            const d = await r.json();
            if (d && d.status === "ok") {
                if (d.catalog) {
                    state.localLoras = Array.isArray(d.catalog.loras) ? d.catalog.loras : [];
                    state.localModels = Array.isArray(d.catalog.models) ? d.catalog.models : [];
                    state.localResources = Array.isArray(d.catalog.resources) ? d.catalog.resources : [];
                    state.duplicateSummary = d.catalog.duplicate_summary || { total_groups: 0, total_duplicate_files: 0, reclaimable_mb: 0 };
                } else {
                    await fetchLocalCatalog();
                }
                const allSlotKeys = [
                    "image_unet_name", "image_style_lora_1", "image_style_lora_2", "image_style_lora_3", "image_style_lora_4", "image_turbo_lora",
                    "video_unet_fl2va", "video_lora_1", "video_lora_2", "video_lora_3", "video_lora_4", "video_turbo_lora"
                ];
                for (const sk of allSlotKeys) {
                    if (String(getWidgetVal(sk, "None")) === relName) {
                        setWidgetVal(sk, "None");
                    }
                }
                state.statusMsg = `✅ ${ezUi("hub.deleted", "Deleted")} ${shortLabel(relName)} (${d.freed_mb || 0} MB)!`;
            } else {
                state.statusMsg = `⚠️ ${(d && d.message) || ezUi("hub.delete_err", "Could not delete file.")}`;
            }
        } catch (e) {
            state.statusMsg = `⚠️ ${ezUi("hub.delete_err", "Delete error")}: ${String(e)}`;
        }
        syncAllViews();
    };

    const runCivitaiSearch = async (forceRefresh = false) => {
        state.statusMsg = forceRefresh ? "⏳ Clearing 30d cache & fetching from Civitai..." : "⏳ Searching Civitai catalog...";
        syncAllViews();
        try {
            const r = await api.fetchApi("/ez_cinematrix/civitai/search", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    modality: state.civModality,
                    asset_type: state.civType,
                    base_arch: state.civArch,
                    sort_by: state.civSort,
                    period: state.civPeriod,
                    domain_mode: state.civDomain,
                    query: state.civQuery,
                    limit: 16,
                    force_refresh: Boolean(forceRefresh)
                })
            });
            const d = await r.json();
            state.civItems = (d && Array.isArray(d.items)) ? d.items : [];
            state.statusMsg = d && d.domain_notice
                ? d.domain_notice
                : `✓ Found ${state.civItems.length} ${state.civModality} assets (${state.civArch})`;
            fetchStatusAndRecipes();
        } catch (e) {
            state.statusMsg = `Civitai search error: ${String(e)}`;
            syncAllViews();
        }
    };

    const resolveSelectedVersionAndFile = (item, explicitVerIdx = null, explicitFileIdx = null) => {
        if (!item) return null;
        const versions = Array.isArray(item.versions) && item.versions.length > 0 ? item.versions : [{
            version_id: item.version_id || "",
            version_name: item.version_name || "v1.0",
            base_model: item.base_model || "All",
            created_at: item.updated_at || "",
            download_url: item.download_url || "",
            filename: item.filename || `${item.name || "model"}.safetensors`,
            size_kb: item.size_kb || 0,
            size_mb: item.size_mb || 0,
            size_label: item.size_label || "Auto",
            fp: item.fp || "Auto",
            format: item.format || "SafeTensor",
            trigger_words: item.trigger_words || [],
            description_text: item.description_text || "",
            files: Array.isArray(item.files) && item.files.length > 0 ? item.files : [{
                file_id: item.file_id || "",
                version_id: item.version_id || "",
                name: item.filename || `${item.name || "model"}.safetensors`,
                size_kb: item.size_kb || 0,
                size_mb: item.size_mb || 0,
                size_label: item.size_label || "Auto",
                fp: item.fp || "Auto",
                quantization: item.fp || "Auto",
                size_variant: "standard",
                format: item.format || "SafeTensor",
                download_url: item.download_url || "",
                display_label: item.filename || `${item.name || "model"}.safetensors`
            }],
            samples: item.samples || [],
            optimal_settings: item.optimal_settings || {}
        }];
        const vIdx = explicitVerIdx !== null ? Math.max(0, Math.min(versions.length - 1, Number(explicitVerIdx) || 0)) : Math.max(0, Math.min(versions.length - 1, Number(item._selectedVerIdx) || 0));
        const ver = versions[vIdx] || versions[0];
        const files = Array.isArray(ver.files) && ver.files.length > 0 ? ver.files : [{
            file_id: "",
            version_id: ver.version_id || "",
            name: ver.filename || item.filename || `${item.name || "model"}.safetensors`,
            size_kb: ver.size_kb || 0,
            size_mb: ver.size_mb || 0,
            size_label: ver.size_label || "Auto",
            fp: ver.fp || "Auto",
            quantization: ver.fp || "Auto",
            size_variant: "standard",
            format: ver.format || "SafeTensor",
            download_url: ver.download_url || item.download_url || "",
            display_label: ver.filename || item.filename || `${item.name || "model"}.safetensors`
        }];
        const defaultSafetensorsIdx = Math.max(0, files.findIndex(f => /\.safetensors|\.sft$/i.test(String(f.name || f.filename || ""))));
        const fallbackIdx = ver._selectedFileIdx !== undefined ? Number(ver._selectedFileIdx) : defaultSafetensorsIdx;
        const fIdx = explicitFileIdx !== null ? Math.max(0, Math.min(files.length - 1, Number(explicitFileIdx) || 0)) : Math.max(0, Math.min(files.length - 1, fallbackIdx || 0));
        const file = files[fIdx] || files[0];
        return {
            ver,
            file,
            versions,
            files,
            verIdx: vIdx,
            fileIdx: fIdx,
            version_id: String(ver.version_id || item.version_id || ""),
            version_name: String(ver.version_name || item.version_name || "v1.0"),
            base_model: String(ver.base_model || item.base_model || ""),
            file_id: String(file.file_id || ""),
            filename: String(file.name || ver.filename || item.filename || `${item.name}.safetensors`),
            download_url: String(file.download_url || ver.download_url || item.download_url || ""),
            size_kb: Number(file.size_kb || ver.size_kb || item.size_kb || 0),
            size_mb: Number(file.size_mb || ver.size_mb || item.size_mb || 0),
            size_label: String(file.size_label || ver.size_label || item.size_label || "Auto"),
            fp: String(file.fp || ver.fp || "Auto"),
            size_variant: String(file.size_variant || "standard"),
            format: String(file.format || ver.format || "SafeTensor"),
            trigger_words: Array.isArray(ver.trigger_words) && ver.trigger_words.length ? ver.trigger_words : (item.trigger_words || []),
            samples: Array.isArray(ver.samples) && ver.samples.length ? ver.samples : (item.samples || []),
            optimal_settings: ver.optimal_settings || item.optimal_settings || null
        };
    };

    const inspectCivitaiModelDetails = async (item) => {
        if (!item) return;
        state.civInspectedItem = item;
        syncAllViews();
        if (!item.id) return;
        try {
            const r = await api.fetchApi("/ez_cinematrix/civitai/model_details", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    model_id: item.id,
                    domain: item.source_domain || state.civDomain || "civitai.com",
                    modality: item.modality || state.civModality || "IMAGE"
                })
            });
            const d = await r.json();
            if (d && d.status === "ok" && d.item) {
                const curVerIdx = item._selectedVerIdx || 0;
                d.item._selectedVerIdx = curVerIdx;
                const idxInList = state.civItems.findIndex(x => String(x.id) === String(item.id));
                if (idxInList >= 0) state.civItems[idxInList] = d.item;
                state.civInspectedItem = d.item;
                syncAllViews();
            }
        } catch (e) {}
    };

    const buildGgufOptInBannerHtml = () => {
        const p = state.pendingGgufConfirm;
        if (!p) return "";
        return `
          <div style="background:#451a03;border:1.5px solid #f59e0b;border-radius:6px;padding:7px 9px;display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;flex-shrink:0;">
            <div style="display:flex;flex-direction:column;gap:2px;flex:1;min-width:200px;">
              <span style="font-size:9.5px;font-weight:bold;color:#fde68a;">${ezUi("hub.gguf_req_title", "⚠️ EXPLICIT OPT-IN REQUIRED FOR GGUF:")} ${String(p.filename || "").replace(/</g, "&lt;")}</span>
              <span style="font-size:8.2px;color:#fed7aa;line-height:1.3;">${String(p.message || ezUi("hub.gguf_req_msg", "Safetensors is always prioritized over GGUF for optimal Tensor-Core speed. Confirm explicit opt-in to download this GGUF file.")).replace(/</g, "&lt;")}</span>
            </div>
            <div style="display:flex;gap:5px;flex-shrink:0;">
              <button type="button" class="ez-gguf-confirm-yes" style="background:#f59e0b;color:#000;border:none;border-radius:4px;padding:4px 9px;font-size:8.5px;font-weight:bold;cursor:pointer;">${ezUi("hub.gguf_confirm_yes", "✅ Confirm & Download GGUF")}</button>
              <button type="button" class="ez-gguf-confirm-no" style="background:#1e293b;color:#f8fafc;border:1px solid #64748b;border-radius:4px;padding:4px 8px;font-size:8.5px;font-weight:bold;cursor:pointer;">${ezUi("hub.gguf_confirm_no", "✕ Cancel (Keep Safetensors)")}</button>
            </div>
          </div>
        `;
    };

    const bindGgufOptInBannerEvents = (container) => {
        if (!container) return;
        const yesBtn = container.querySelector(".ez-gguf-confirm-yes");
        if (yesBtn) {
            yesBtn.onclick = () => {
                const pending = state.pendingGgufConfirm;
                state.pendingGgufConfirm = null;
                if (pending && typeof pending.retryFn === "function") {
                    pending.retryFn();
                } else {
                    syncAllViews();
                }
            };
        }
        const noBtn = container.querySelector(".ez-gguf-confirm-no");
        if (noBtn) {
            noBtn.onclick = () => {
                state.pendingGgufConfirm = null;
                state.statusMsg = ezUi("hub.gguf_cancelled", "🛡️ GGUF download cancelled — Safetensors prioritized by default.");
                syncAllViews();
            };
        }
    };

    // Dedicated Download-Only Function (Supports specific version/file, Safetensors > GGUF explicit opt-in & async background download)
    const downloadOnlyCivitaiItem = async (item, explicitVerIdx = null, explicitFileIdx = null, waitForCompletion = false, allowExplicitGguf = false) => {
        const sel = resolveSelectedVersionAndFile(item, explicitVerIdx, explicitFileIdx);
        if (!sel || (!sel.download_url && !item.id && !sel.version_id)) {
            state.statusMsg = ezUi("hub.no_dl_url", "⚠️ No download URL or Model ID available for this file.");
            syncAllViews();
            return null;
        }
        const isGgufTarget = /\.gguf$/i.test(String(sel.filename || "")) || Boolean(sel.file && sel.file.requires_explicit_gguf_opt_in);
        if (isGgufTarget && !allowExplicitGguf) {
            state.pendingGgufConfirm = {
                source: "civitai",
                filename: sel.filename,
                message: ezUi("hub.gguf_req_msg", "Safetensors is always prioritized over GGUF for optimal Tensor-Core speed. Confirm explicit opt-in to download this GGUF file."),
                retryFn: () => downloadOnlyCivitaiItem(item, sel.verIdx, sel.fileIdx, waitForCompletion, true)
            };
            state.statusMsg = `${ezUi("hub.gguf_req_title", "⚠️ EXPLICIT OPT-IN REQUIRED FOR GGUF:")} ${sel.filename}`;
            syncAllViews();
            return null;
        }
        state.pendingGgufConfirm = null;
        state.statusMsg = `⬇️ ${ezUi("hub.downloading", "Downloading")} ${sel.filename} (${sel.fp} · ${sel.size_label})...`;
        ensureDownloadPolling(true);
        syncAllViews();
        const sample = (Array.isArray(sel.samples) && sel.samples[0]) || null;
        try {
            const r = await api.fetchApi("/ez_cinematrix/civitai/download", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    download_url: sel.download_url || "",
                    model_id: item.id || "",
                    version_id: sel.version_id || "",
                    file_id: sel.file_id || "",
                    size_kb: sel.size_kb || 0,
                    source_domain: item.source_domain || "civitai.com",
                    filename: sel.filename,
                    asset_type: item.type || state.civType,
                    modality: item.modality || state.civModality,
                    sample_url: sample ? (sample.remote_url || sample.url || "") : "",
                    async_bg: !waitForCompletion,
                    allow_explicit_gguf: Boolean(allowExplicitGguf)
                })
            });
            const d = await r.json();
            await pollDownloadsStatus();
            if (d && d.status === "gguf_confirmation_required") {
                state.pendingGgufConfirm = {
                    source: "civitai",
                    filename: d.filename || sel.filename,
                    message: d.message || ezUi("hub.gguf_req_msg", "Safetensors is always prioritized over GGUF. Confirm explicit opt-in to download GGUF."),
                    retryFn: () => downloadOnlyCivitaiItem(item, sel.verIdx, sel.fileIdx, waitForCompletion, true)
                };
                state.statusMsg = `⚠️ ${d.message || ezUi("hub.gguf_req_title", "Explicit opt-in required for GGUF.")}`;
                syncAllViews();
                return null;
            }
            if (d && (d.status === "started" || d.status === "downloading")) {
                ensureDownloadPolling(true);
                state.statusMsg = `⬇️ ${ezUi("hub.downloading", "Downloading")} ${d.filename || sel.filename} (${ezTr("hub.tab.downloads", "⬇️ Downloads")})`;
                syncAllViews();
                return d;
            }
            if (d && d.status === "ok" && d.filename) {
                await fetchLocalCatalog();
                state.statusMsg = `✓ ${ezUi("hub.dl_complete", "Download complete")} (${d.size_mb} MB): ${d.filename}`;
                syncAllViews();
                return d;
            } else {
                state.statusMsg = `⚠️ ${(d && d.message) || ezUi("hub.dl_error", "Could not download file (check API key in 🔑 API).")}`;
            }
        } catch (e) {
            state.statusMsg = `⚠️ ${ezUi("hub.dl_error", "Download error")}: ${String(e)}`;
        }
        syncAllViews();
        return null;
    };

    // Dedicated Send-to-Slot Function (Assigns selected version/file to slot, or downloads first if not on disk)
    const sendCivitaiItemToSlot = async (item, targetSlot = "", explicitVerIdx = null, explicitFileIdx = null, allowExplicitGguf = false) => {
        if (!item) return;
        const sel = resolveSelectedVersionAndFile(item, explicitVerIdx, explicitFileIdx);
        if (!sel) return;
        const rawFname = String(sel.filename || `${item.name}.safetensors`);
        const targetLower = rawFname.toLowerCase();
        const allLoc = state.localLoras.concat(state.localModels);
        const matchedLoc = allLoc.find(loc => {
            const base = String(loc.name || "").split(/[\\/]/).pop().toLowerCase();
            return base === targetLower || base === `img_${targetLower}` || base === `vid_${targetLower}` || base === `aud_${targetLower}`;
        });
        if (item.modality !== "AUDIO") {
            state.stackModality = item.modality === "VIDEO" ? "VIDEO" : "IMAGE";
        }
        const sample = (Array.isArray(sel.samples) && sel.samples[0]) || null;
        const cThumb = sample ? (sample.cached_thumb || sample.cached_file || "") : "";
        if (matchedLoc) {
            if (targetSlot) {
                assignAssetToSlot(targetSlot, matchedLoc.name, item.modality, sel.trigger_words || [], cThumb, sel.optimal_settings || null);
            } else {
                autoAssignNextSlot(matchedLoc.name, item.type, item.modality, false, sel.trigger_words || [], cThumb, sel.optimal_settings || null);
            }
            return;
        }
        const isGgufTarget = /\.gguf$/i.test(rawFname) || Boolean(sel.file && sel.file.requires_explicit_gguf_opt_in);
        if (isGgufTarget && !allowExplicitGguf) {
            state.pendingGgufConfirm = {
                source: "civitai",
                filename: rawFname,
                message: ezUi("hub.gguf_req_msg", "Safetensors is always prioritized over GGUF. Confirm explicit opt-in to download and equip this GGUF file."),
                retryFn: () => sendCivitaiItemToSlot(item, targetSlot, sel.verIdx, sel.fileIdx, true)
            };
            state.statusMsg = `${ezUi("hub.gguf_req_title", "⚠️ EXPLICIT OPT-IN REQUIRED FOR GGUF:")} ${rawFname}`;
            syncAllViews();
            return;
        }
        const dlRes = await downloadOnlyCivitaiItem(item, sel.verIdx, sel.fileIdx, true, allowExplicitGguf);
        if (dlRes && dlRes.filename) {
            if (targetSlot) {
                assignAssetToSlot(targetSlot, dlRes.filename, item.modality, sel.trigger_words || [], cThumb, sel.optimal_settings || null);
            } else {
                autoAssignNextSlot(dlRes.filename, dlRes.asset_type || item.type, item.modality, false, sel.trigger_words || [], cThumb, sel.optimal_settings || null);
            }
        }
    };

    const saveCurrentRecipe = async (customName) => {
        const name = String(customName || "").trim() || `Rig_${new Date().toISOString().slice(11, 19).replace(/:/g, "")}`;
        const recipe = {
            name,
            modality: state.stackModality,
            image_architecture: getWidgetVal("image_architecture", "KREA2"),
            image_unet_name: getWidgetVal("image_unet_name", "None"),
            enable_image_lora_1: Boolean(getWidgetVal("enable_image_lora_1", true)),
            image_style_lora_1: getWidgetVal("image_style_lora_1", "None"),
            image_style_strength_1: parseFloat(getWidgetVal("image_style_strength_1", 0.8)),
            enable_image_lora_2: Boolean(getWidgetVal("enable_image_lora_2", true)),
            image_style_lora_2: getWidgetVal("image_style_lora_2", "None"),
            image_style_strength_2: parseFloat(getWidgetVal("image_style_strength_2", 0.65)),
            enable_image_lora_3: Boolean(getWidgetVal("enable_image_lora_3", true)),
            image_style_lora_3: getWidgetVal("image_style_lora_3", "None"),
            image_style_strength_3: parseFloat(getWidgetVal("image_style_strength_3", 0.45)),
            enable_image_lora_4: Boolean(getWidgetVal("enable_image_lora_4", true)),
            image_style_lora_4: getWidgetVal("image_style_lora_4", "None"),
            image_style_strength_4: parseFloat(getWidgetVal("image_style_strength_4", 0.35)),
            enable_image_turbo_lora: Boolean(getWidgetVal("enable_image_turbo_lora", true)),
            image_turbo_lora: getWidgetVal("image_turbo_lora", "None"),
            image_turbo_strength: parseFloat(getWidgetVal("image_turbo_strength", 0.9)),
            video_architecture: getWidgetVal("video_architecture", "MiniMax H3"),
            video_unet_fl2va: getWidgetVal("video_unet_fl2va", "None"),
            enable_video_lora_1: Boolean(getWidgetVal("enable_video_lora_1", true)),
            video_lora_1: getWidgetVal("video_lora_1", "None"),
            video_lora_1_strength: parseFloat(getWidgetVal("video_lora_1_strength", 0.6)),
            enable_video_lora_2: Boolean(getWidgetVal("enable_video_lora_2", true)),
            video_lora_2: getWidgetVal("video_lora_2", "None"),
            video_lora_2_strength: parseFloat(getWidgetVal("video_lora_2_strength", 0.5)),
            enable_video_lora_3: Boolean(getWidgetVal("enable_video_lora_3", true)),
            video_lora_3: getWidgetVal("video_lora_3", "None"),
            video_lora_3_strength: parseFloat(getWidgetVal("video_lora_3_strength", 0.4)),
            enable_video_lora_4: Boolean(getWidgetVal("enable_video_lora_4", true)),
            video_lora_4: getWidgetVal("video_lora_4", "None"),
            video_lora_4_strength: parseFloat(getWidgetVal("video_lora_4_strength", 0.35)),
            enable_video_turbo_lora: Boolean(getWidgetVal("enable_video_turbo_lora", true)),
            video_turbo_lora: getWidgetVal("video_turbo_lora", "None"),
            video_turbo_strength: parseFloat(getWidgetVal("video_turbo_strength", 1.0)),
            trigger_words: getWidgetVal("trigger_words", ""),
            thumbnail_file: state.lastThumbFile
        };
        try {
            const r = await api.fetchApi("/ez_cinematrix/civitai/recipes", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ action: "save", recipe })
            });
            const d = await r.json();
            if (d && Array.isArray(d.recipes)) state.recipes = d.recipes;
            setWidgetVal("active_recipe_name", name);
            state.statusMsg = `💾 ${ezUi("hub.recipe_saved", "Recipe saved")}: ${name}`;
        } catch (e) {}
        syncAllViews();
    };

    const applySavedRecipe = (rec) => {
        if (!rec) return;
        const fields = [
            "image_architecture", "image_unet_name",
            "enable_image_lora_1", "image_style_lora_1", "image_style_strength_1",
            "enable_image_lora_2", "image_style_lora_2", "image_style_strength_2",
            "enable_image_lora_3", "image_style_lora_3", "image_style_strength_3",
            "enable_image_lora_4", "image_style_lora_4", "image_style_strength_4",
            "enable_image_turbo_lora", "image_turbo_lora", "image_turbo_strength",
            "video_architecture", "video_unet_fl2va",
            "enable_video_lora_1", "video_lora_1", "video_lora_1_strength",
            "enable_video_lora_2", "video_lora_2", "video_lora_2_strength",
            "enable_video_lora_3", "video_lora_3", "video_lora_3_strength",
            "enable_video_lora_4", "video_lora_4", "video_lora_4_strength",
            "enable_video_turbo_lora", "video_turbo_lora", "video_turbo_strength",
            "trigger_words"
        ];
        fields.forEach(f => {
            if (rec[f] !== undefined && rec[f] !== null) setWidgetVal(f, rec[f]);
        });
        if (rec.modality === "IMAGE" && rec.model_name && !rec.image_unet_name) {
            setWidgetVal("image_unet_name", rec.model_name);
            setWidgetVal("image_style_lora_1", rec.lora_1 || "None");
            setWidgetVal("image_style_strength_1", rec.lora_1_strength ?? 0.8);
            setWidgetVal("image_style_lora_2", rec.lora_2 || "None");
            setWidgetVal("image_style_strength_2", rec.lora_2_strength ?? 0.65);
            setWidgetVal("image_style_lora_3", rec.lora_3 || "None");
            setWidgetVal("image_style_strength_3", rec.lora_3_strength ?? 0.45);
            setWidgetVal("image_style_lora_4", rec.lora_4 || "None");
            setWidgetVal("image_style_strength_4", rec.lora_4_strength ?? 0.35);
            setWidgetVal("image_turbo_lora", rec.turbo_lora || "None");
            setWidgetVal("image_turbo_strength", rec.turbo_strength ?? 0.9);
        } else if (rec.modality === "VIDEO" && rec.model_name && !rec.video_unet_fl2va) {
            setWidgetVal("video_unet_fl2va", rec.model_name);
            setWidgetVal("video_lora_1", rec.lora_1 || "None");
            setWidgetVal("video_lora_1_strength", rec.lora_1_strength ?? 0.6);
            setWidgetVal("video_lora_2", rec.lora_2 || "None");
            setWidgetVal("video_lora_2_strength", rec.lora_2_strength ?? 0.5);
            setWidgetVal("video_lora_3", rec.lora_3 || "None");
            setWidgetVal("video_lora_3_strength", rec.lora_3_strength ?? 0.4);
            setWidgetVal("video_lora_4", rec.lora_4 || "None");
            setWidgetVal("video_lora_4_strength", rec.lora_4_strength ?? 0.35);
            setWidgetVal("video_turbo_lora", rec.turbo_lora || "None");
            setWidgetVal("video_turbo_strength", rec.turbo_strength ?? 1.0);
        }
        const pushPairs = [
            ["image_unet_name", null, null],
            ["image_style_lora_1", "image_style_strength_1", "enable_image_lora_1"],
            ["image_style_lora_2", "image_style_strength_2", "enable_image_lora_2"],
            ["image_style_lora_3", "image_style_strength_3", "enable_image_lora_3"],
            ["image_style_lora_4", "image_style_strength_4", "enable_image_lora_4"],
            ["image_turbo_lora",   "image_turbo_strength",   "enable_image_turbo_lora"],
            ["video_unet_fl2va",   null, null],
            ["video_lora_1",       "video_lora_1_strength",  "enable_video_lora_1"],
            ["video_lora_2",       "video_lora_2_strength",  "enable_video_lora_2"],
            ["video_lora_3",       "video_lora_3_strength",  "enable_video_lora_3"],
            ["video_lora_4",       "video_lora_4_strength",  "enable_video_lora_4"],
            ["video_turbo_lora",   "video_turbo_strength",   "enable_video_turbo_lora"]
        ];
        for (const [slotK, strK, enK] of pushPairs) {
            const fVal = String(getWidgetVal(slotK, "None") || "None");
            const sVal = strK ? parseFloat(getWidgetVal(strK, 0.5)) : null;
            const eVal = enK ? Boolean(getWidgetVal(enK, true)) : null;
            syncSlotToDownstreamGraphNodes(slotK, fVal, sVal, eVal);
        }
        setWidgetVal("active_recipe_name", "None");
        fetchArchitectureCompanions(getWidgetVal("image_architecture", "KREA2"), "IMAGE", "resolve");
        fetchArchitectureCompanions(getWidgetVal("video_architecture", "MiniMax H3"), "VIDEO", "resolve");
        state.statusMsg = `⚡ ${ezUi("hub.recipe_loaded", "Loaded Recipe")}: ${rec.name} (synced to [03] & [05])`;
        syncAllViews();
    };

    const renderPillBtn = (label, active, colorHex = "#eab308", extraStyle = "") => {
        const bg = active ? colorHex : "#13161f";
        const fg = active ? "#090a0f" : "#cbd5e1";
        const border = active ? colorHex : "#334155";
        return `<button style="background:${bg};color:${fg};border:1px solid ${border};border-radius:4px;padding:3px 7px;font-size:9.5px;font-weight:bold;cursor:pointer;transition:all 0.12s;${extraStyle}">${label}</button>`;
    };

    const buildStackPanelHtml = (isCompact = true) => {
        hydrateSlotsFromGraphNodes();
        const isVid = state.stackModality === "VIDEO";
        const accent = isVid ? "#34d399" : "#fbbf24";
        const archKey = isVid ? "video_architecture" : "image_architecture";
        const curArch = String(getWidgetVal(archKey, isVid ? "MiniMax H3" : "KREA2"));
        const archOptions = isVid
            ? ["MiniMax H3", "Wan 2.1", "LTXV", "Hunyuan Video"]
            : ["KREA2", "MOSS-Image", "Anima", "Flux.1 D", "Flux.1 S", "Illustrious", "Pony", "SDXL 1.0", "Qwen-Image"];
        const normAssetKey = (s) => String(s || "").replace(/\\/g, "/").trim().toLowerCase();
        const baseKey = isVid ? "video_unet_fl2va" : "image_unet_name";
        const baseVal = String(getWidgetVal(baseKey, "None") || "None").trim() || "None";
        const baseValNorm = normAssetKey(baseVal);
        const modelOpts = getAvailableSlotOptions(baseKey, false, isVid);
        const hasBaseInOpts = baseVal === "None" || modelOpts.some(m => normAssetKey(m.name) === baseValNorm);
        const extraBaseOptHtml = (!hasBaseInOpts && baseVal !== "None")
            ? `<option value="${baseVal.replace(/"/g, "&quot;")}" selected>📌 ${shortLabel(baseVal)}</option>`
            : "";
        const modelSelectOptionsHtml = `<option value="None" ${baseVal === "None" ? "selected" : ""}>${ezTr("hub.none_selected", "— None Selected (Click to choose) —")}</option>` +
            extraBaseOptHtml +
            modelOpts.map(m => `<option value="${String(m.name).replace(/"/g, "&quot;")}" ${normAssetKey(m.name) === baseValNorm ? "selected" : ""}>${m.badge}${shortLabel(m.name)}${m.size_mb ? ` (${m.size_mb} MB)` : ""}</option>`).join("");
        const rows = isVid
            ? [
                { label: "🎬 Video LoRA 1", key: "video_lora_1", sKey: "video_lora_1_strength", eKey: "enable_video_lora_1", min: -100, max: 100 },
                { label: "🎬 Video LoRA 2", key: "video_lora_2", sKey: "video_lora_2_strength", eKey: "enable_video_lora_2", min: -100, max: 100 },
                { label: "🎬 Video LoRA 3", key: "video_lora_3", sKey: "video_lora_3_strength", eKey: "enable_video_lora_3", min: -100, max: 100 },
                { label: "🎬 Video LoRA 4", key: "video_lora_4", sKey: "video_lora_4_strength", eKey: "enable_video_lora_4", min: -100, max: 100 },
                { label: "⚡ Video Turbo", key: "video_turbo_lora", sKey: "video_turbo_strength", eKey: "enable_video_turbo_lora", min: -100, max: 100 }
            ]
            : [
                { label: "🖼️ Style LoRA 1", key: "image_style_lora_1", sKey: "image_style_strength_1", eKey: "enable_image_lora_1", min: -100, max: 100 },
                { label: "🖼️ Style LoRA 2", key: "image_style_lora_2", sKey: "image_style_strength_2", eKey: "enable_image_lora_2", min: -100, max: 100 },
                { label: "🖼️ Style LoRA 3", key: "image_style_lora_3", sKey: "image_style_strength_3", eKey: "enable_image_lora_3", min: -100, max: 100 },
                { label: "🖼️ Style LoRA 4", key: "image_style_lora_4", sKey: "image_style_strength_4", eKey: "enable_image_lora_4", min: -100, max: 100 },
                { label: "⚡ Image Turbo", key: "image_turbo_lora", sKey: "image_turbo_strength", eKey: "enable_image_turbo_lora", min: -100, max: 100 }
            ];
        const archPills = archOptions.map(a =>
            `<button data-arch="${a}" style="background:${curArch === a ? accent : "#151821"};color:${curArch === a ? "#000" : "#94a3b8"};border:1px solid ${curArch === a ? accent : "#262b38"};border-radius:3px;padding:2px 6px;font-size:9px;font-weight:bold;cursor:pointer;">${a}</button>`
        ).join("");
        const loraOptsAll = getAvailableSlotOptions(rows[0].key, true, isVid);
        const slotsHtml = rows.map(r => {
            const val = String(getWidgetVal(r.key, "None") || "None").trim() || "None";
            const valNorm = normAssetKey(val);
            const strVal = Number(getWidgetVal(r.sKey, 0.75)).toFixed(2);
            const isEnabled = Boolean(getWidgetVal(r.eKey, true));
            const hasSelection = val !== "None" && val !== "";
            const active = hasSelection && isEnabled;
            const locMatch = state.localLoras.find(l => normAssetKey(l.name) === valNorm || shortLabel(l.name) === shortLabel(val));
            const optHint = locMatch && locMatch.optimal_settings
                ? locMatch.optimal_settings.summary_badge
                : (isVid
                    ? (r.key.includes("turbo") ? "⚡ Optimal: 1.00 (VIS 1.0 / Aud 1.0 / CLIP 0.0)" : "⚡ Optimal: 0.16–0.25 (VIS 1.0 / Aud 0.0 / CLIP 0.0)")
                    : (r.key.includes("turbo") ? "⚡ Optimal: 0.90 (Stage 2+3 @ CFG 1.0)" : "⚡ Optimal: 0.65–0.80 (VIS 1.0 / CLIP 1.0)"));
            const hasValInLoraOpts = !hasSelection || loraOptsAll.some(l => normAssetKey(l.name) === valNorm);
            const extraLoraOptHtml = (!hasValInLoraOpts && hasSelection)
                ? `<option value="${val.replace(/"/g, "&quot;")}" selected>📌 ${shortLabel(val)}</option>`
                : "";
            const loraSelHtml = `<option value="None" ${!hasSelection ? "selected" : ""}>${ezTr("hub.none_selected", "— None Selected (Click to choose) —")}</option>` +
                extraLoraOptHtml +
                loraOptsAll.map(l => `<option value="${String(l.name).replace(/"/g, "&quot;")}" ${normAssetKey(l.name) === valNorm ? "selected" : ""}>${l.badge}${shortLabel(l.name)}${l.size_mb ? ` (${l.size_mb} MB)` : ""}</option>`).join("");
            const borderCol = !isEnabled ? "#ef4444" : (active ? accent : "#1e293b");
            return `
              <div style="background:${!isEnabled ? "#140c10" : "#11131a"};border:1px solid ${borderCol};border-radius:5px;padding:5px 7px;display:flex;flex-direction:column;gap:4px;opacity:${!isEnabled ? "0.78" : "1"};">
                <div style="display:flex;justify-content:space-between;align-items:center;gap:4px;">
                  <div style="display:flex;align-items:center;gap:5px;">
                    <button data-toggle-enable="${r.eKey}" data-toggle-slot="${r.key}" title="${ezUi("hub.toggle_bypass_tip", "Click for 1-click ON / BYPASS without clearing slot")}" style="background:${isEnabled ? "#065f46" : "#7f1d1d"};color:${isEnabled ? "#34d399" : "#fca5a5"};border:1px solid ${isEnabled ? "#10b981" : "#ef4444"};border-radius:3px;padding:1px 6px;font-size:8.5px;font-weight:bold;cursor:pointer;">${isEnabled ? "🟢 ON" : "🔇 BYPASS"}</button>
                    <span style="font-size:9.5px;color:${!isEnabled ? "#f87171" : (active ? accent : "#94a3b8")};font-weight:bold;">${r.label}${!isEnabled && hasSelection ? " (BYPASSED)" : ""}</span>
                  </div>
                  <div style="display:flex;gap:3px;">
                    <button data-pick-local="${r.key}" data-pick-mod="${isVid ? "VIDEO" : "IMAGE"}" style="background:#1e293b;color:#e2e8f0;border:1px solid #334155;border-radius:3px;padding:1px 5px;font-size:8.5px;cursor:pointer;">${ezTr("hub.local_btn", "🗂️ Local")}</button>
                    <button data-pick-civ="${r.key}" data-pick-mod="${isVid ? "VIDEO" : "IMAGE"}" style="background:#1e293b;color:#facc15;border:1px solid #334155;border-radius:3px;padding:1px 5px;font-size:8.5px;cursor:pointer;">${ezTr("hub.civitai_btn", "🌐 Civitai")}</button>
                    ${hasSelection ? `<button data-clear-slot="${r.key}" style="background:#7f1d1d;color:#fecaca;border:none;border-radius:3px;padding:1px 5px;font-size:8.5px;cursor:pointer;font-weight:bold;" title="${ezUi("hub.clear_slot_tip", "Clear slot")}">✕</button>` : ""}
                  </div>
                </div>
                <select data-slot-select="${r.key}" data-slot-mod="${isVid ? "VIDEO" : "IMAGE"}" style="width:100%;background:#090a0f;color:${hasSelection ? (isEnabled ? "#f8fafc" : "#fca5a5") : "#94a3b8"};border:1px solid ${active ? accent : "#334155"};border-radius:3px;padding:2px 4px;font-size:9px;font-weight:bold;cursor:pointer;">
                  ${loraSelHtml}
                </select>
                <div style="font-size:8px;color:#38bdf8;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;" title="${optHint}">${optHint}</div>
                <div style="display:flex;align-items:center;gap:6px;">
                  <span style="font-size:8.5px;color:#94a3b8;min-width:42px;">${ezTr("hub.strength", "Strength:")}</span>
                  <input type="range" data-slider-key="${r.sKey}" min="${r.min}" max="${r.max}" step="0.05" value="${strVal}" style="flex:1;accent-color:${isEnabled ? accent : "#ef4444"};height:4px;cursor:pointer;" />
                  <span class="ez-sl-val" style="font-size:9.5px;color:${isEnabled ? accent : "#f87171"};font-weight:bold;min-width:30px;text-align:right;">${strVal}</span>
                </div>
              </div>
            `;
        }).join("");

        return `
          <div style="display:flex;flex-direction:column;gap:6px;flex:1;min-height:0;overflow-y:auto;padding-right:2px;">
            <div style="display:flex;gap:4px;flex-shrink:0;">
              <button data-stack-mod="IMAGE" style="flex:1;background:${!isVid ? "#fbbf24" : "#13161f"};color:${!isVid ? "#000" : "#94a3b8"};border:1px solid ${!isVid ? "#fbbf24" : "#334155"};border-radius:4px;padding:5px;font-size:10px;font-weight:bold;cursor:pointer;">🖼️ [03] IMAGE RIG (KREA2 / MOSS / Anima / Flux)</button>
              <button data-stack-mod="VIDEO" style="flex:1;background:${isVid ? "#34d399" : "#13161f"};color:${isVid ? "#000" : "#94a3b8"};border:1px solid ${isVid ? "#34d399" : "#334155"};border-radius:4px;padding:5px;font-size:10px;font-weight:bold;cursor:pointer;">🎬 [05] VIDEO RIG (MiniMax H3 / Wan)</button>
            </div>
            <div style="display:flex;gap:3px;flex-wrap:wrap;align-items:center;flex-shrink:0;">
              <span style="font-size:8.5px;color:#94a3b8;margin-right:2px;">${ezTr("hub.arch", "Architecture:")}</span>
              ${archPills}
            </div>
            <div style="background:#11131a;border:1px solid ${baseVal !== "None" ? accent : "#334155"};border-radius:5px;padding:6px 7px;display:flex;flex-direction:column;gap:4px;flex-shrink:0;">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:4px;">
                <span style="font-size:9.5px;color:${accent};font-weight:bold;">🏛️ ${isVid ? "Video UNet / Diffusion (fl2va)" : "Image UNet / Checkpoint"} (${modelOpts.length} ${ezUi("hub.on_disk", "on disk")})</span>
                <div style="display:flex;gap:3px;">
                  <button data-pick-local-model="${baseKey}" data-pick-mod="${isVid ? "VIDEO" : "IMAGE"}" style="background:#1e293b;color:#e2e8f0;border:1px solid #334155;border-radius:3px;padding:1px 6px;font-size:8.5px;cursor:pointer;">${ezTr("hub.tab.local", "🗂️ Local Bank")}</button>
                  <button data-pick-civ-model="${baseKey}" data-pick-mod="${isVid ? "VIDEO" : "IMAGE"}" style="background:#1e293b;color:#facc15;border:1px solid #334155;border-radius:3px;padding:1px 6px;font-size:8.5px;cursor:pointer;">${ezTr("hub.civitai_btn", "🌐 Civitai")}</button>
                  ${baseVal !== "None" ? `<button data-clear-slot="${baseKey}" style="background:#7f1d1d;color:#fecaca;border:none;border-radius:3px;padding:1px 5px;font-size:8.5px;cursor:pointer;">✕</button>` : ""}
                </div>
              </div>
              <select data-slot-select="${baseKey}" data-slot-mod="${isVid ? "VIDEO" : "IMAGE"}" style="width:100%;background:#090a0f;color:${baseVal !== "None" ? "#f8fafc" : "#94a3b8"};border:1px solid ${baseVal !== "None" ? accent : "#334155"};border-radius:3px;padding:3px 5px;font-size:9.5px;font-weight:bold;cursor:pointer;">
                ${modelSelectOptionsHtml}
              </select>
            </div>
            ${(() => {
                const imgComp = state.imageCompanions || {};
                const vidComp = state.videoCompanions || {};
                const comp = isVid ? vidComp : imgComp;
                const sysTier = (comp && comp.system_tier) || (imgComp && imgComp.system_tier) || (vidComp && vidComp.system_tier) || state.systemTier || {
                    gpu_name: ezUi("hub.detecting_gpu", "Detecting GPU..."),
                    actual_vram_gb: 16.0,
                    system_ram_gb: 32.0,
                    tier_short: "Tier 1 (Auto)",
                    optimal_precision_label: "FP8 Scaled + GGUF Q8_0"
                };
                const vlmComp = (comp && comp.vlm_companions) || (imgComp && imgComp.vlm_companions) || (vidComp && vidComp.vlm_companions) || {};
                const liveVlm02 = state.liveGraphVlmName && state.liveGraphVlmName !== "None" ? state.liveGraphVlmName : "";
                const vlmListBase = Array.isArray(vlmComp.installed_vlms) ? vlmComp.installed_vlms : [];
                const activeVlmRaw = liveVlm02 || (vlmComp.active_vlm_name && vlmComp.active_vlm_name !== "None" ? vlmComp.active_vlm_name : "");
                const vlmList = (activeVlmRaw && !vlmListBase.some(v => v && v.name === activeVlmRaw))
                    ? [{ name: activeVlmRaw, is_qwen_vl: /qwen/i.test(activeVlmRaw), type: /\.gguf$/i.test(activeVlmRaw) ? "GGUF" : "HF_REPO", size_gb: "Live [02]" }].concat(vlmListBase)
                    : vlmListBase;
                const hasVlm = Boolean(vlmComp.has_vlm || activeVlmRaw);
                const hasMmproj = Boolean(vlmComp.has_mmproj || (activeVlmRaw && !/\.gguf$/i.test(activeVlmRaw)));
                const vlmOptsHtml = vlmList.length
                    ? vlmList.map(v => `<option value="${String(v.name).replace(/"/g, "&quot;")}" ${v.name === activeVlmRaw ? "selected" : ""}>${v.is_qwen_vl ? "🏆 " : "⚠️ "}${shortLabel(v.name)} (${v.type}${typeof v.size_gb === "number" ? ` · ${v.size_gb} GB` : (v.size_gb ? ` · ${v.size_gb}` : "")})</option>`).join("")
                    : `<option value="">${ezUi("hub.no_qwen_disk", "— No Qwen-VL on disk —")}</option>`;

                const liveImgRes = state.liveImageResources || {};
                const hubImgUnetVal = String(getWidgetVal("image_unet_name", "None") || "None").trim();
                const effImgUnet = state.hasLiveImageLoader
                    ? ((liveImgRes.unet_name && liveImgRes.unet_name !== "None") ? liveImgRes.unet_name : "")
                    : (hubImgUnetVal && hubImgUnetVal !== "None" ? hubImgUnetVal : "");
                const effImgClip = (liveImgRes.clip_name && liveImgRes.clip_name !== "None") ? liveImgRes.clip_name : (imgComp.clip_name || "");
                const effImgVae = (liveImgRes.vae_name && liveImgRes.vae_name !== "None") ? liveImgRes.vae_name : (imgComp.vae_name || "");
                const imgClipOk = Boolean((liveImgRes.clip_name && liveImgRes.clip_name !== "None") || (imgComp.has_clip && imgComp.clip_name && imgComp.clip_name !== "None"));
                const imgVaeOk = Boolean((liveImgRes.vae_name && liveImgRes.vae_name !== "None") || (imgComp.has_vae && imgComp.vae_name && imgComp.vae_name !== "None"));
                const imgUnetOk = Boolean(effImgUnet && effImgUnet !== "None");
                const imgClipList = Array.isArray(imgComp.installed_clips) ? imgComp.installed_clips : [];
                const imgVaeList = Array.isArray(imgComp.installed_vaes) ? imgComp.installed_vaes : [];
                const imgBp = (imgComp && imgComp.optimal_blueprint) || {
                    unet: "krea2_fp8_e4m3fn_scaled.safetensors (FP8 / ConvRot)",
                    clip: "qwen3vl_4b_fp8_scaled.safetensors",
                    vae: "ae.safetensors / qwen_image_vae.safetensors"
                };

                const liveVidRes = state.liveVideoResources || {};
                const hubVidUnetVal = String(getWidgetVal("video_unet_fl2va", "None") || "None").trim();
                const effVidUnet = state.hasLiveVideoLoader
                    ? ((liveVidRes.unet_name && liveVidRes.unet_name !== "None") ? liveVidRes.unet_name : "")
                    : (hubVidUnetVal && hubVidUnetVal !== "None" ? hubVidUnetVal : "");
                const effVidClip = (liveVidRes.clip_name && liveVidRes.clip_name !== "None") ? liveVidRes.clip_name : (vidComp.clip_name || "");
                const effVidVae = (liveVidRes.vae_name && liveVidRes.vae_name !== "None") ? liveVidRes.vae_name : (vidComp.vae_name || "");
                const effVidAud = (liveVidRes.audio_vae_name && liveVidRes.audio_vae_name !== "None") ? liveVidRes.audio_vae_name : (vidComp.audio_vae_name || "");
                const vidClipOk = Boolean((liveVidRes.clip_name && liveVidRes.clip_name !== "None") || (vidComp.has_clip && vidComp.clip_name && vidComp.clip_name !== "None"));
                const vidVaeOk = Boolean((liveVidRes.vae_name && liveVidRes.vae_name !== "None") || (vidComp.has_vae && vidComp.vae_name && vidComp.vae_name !== "None"));
                const vidAudOk = Boolean((liveVidRes.audio_vae_name && liveVidRes.audio_vae_name !== "None") || vidComp.has_audio_vae);
                const vidUnetOk = Boolean(effVidUnet && effVidUnet !== "None");
                const vidClipList = Array.isArray(vidComp.installed_clips) ? vidComp.installed_clips : [];
                const vidVaeList = Array.isArray(vidComp.installed_vaes) ? vidComp.installed_vaes : [];
                const vidAudList = Array.isArray(vidComp.installed_audio_vaes) ? vidComp.installed_audio_vaes : [];
                const vidBp = (vidComp && vidComp.optimal_blueprint) || {
                    unet: "10Eros_Max_SingularityV2_PRISM2_PikaFlex_0.85_int8HQ.safetensors",
                    clip: "qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors (32B 5120-dim NVFP4/AWQ)",
                    vae: "MiniMax-H3-video_vae_fp16.safetensors (5.21 GB 16-bit FP16)",
                    audio_vae: "MiniMax-H3-audio_vae_fp32.safetensors (605 MB FP32)"
                };

                const canDlImg = Boolean(imgComp.can_auto_download);
                const canDlVid = Boolean(vidComp.can_auto_download);
                const subNotices = Array.from(new Set([].concat(imgComp.suboptimal_notices || [], vidComp.suboptimal_notices || [])));
                const allOk = hasVlm && hasMmproj && imgClipOk && imgVaeOk && vidClipOk && vidVaeOk && vidAudOk;
                const healthState = !allOk ? "MISSING" : (subNotices.length > 0 ? "SUBOPTIMAL" : "OPTIMAL");
                const healthBorder = healthState === "OPTIMAL" ? "#10b981" : (healthState === "SUBOPTIMAL" ? "#f59e0b" : "#ef4444");
                const healthBg = healthState === "OPTIMAL" ? "#064e3b" : (healthState === "SUBOPTIMAL" ? "#451a03" : "#450a0a");
                const healthFg = healthState === "OPTIMAL" ? "#34d399" : (healthState === "SUBOPTIMAL" ? "#fbbf24" : "#fca5a5");
                const healthText = (EZ_ACTIVE_LOCALE === "SV" && comp && comp.health_label) || (healthState === "OPTIMAL"
                    ? `${ezUi("hub.health_green", "🟢 Optimal: All required resources (VAE, CLIP, Audio VAE, Qwen3-VL) are on disk for")} ${sysTier.gpu_name} (${sysTier.actual_vram_gb} GB VRAM / ${sysTier.tier_short}).`
                    : (healthState === "SUBOPTIMAL"
                        ? `${ezUi("hub.health_yellow", "🟡 Suboptimal: Resources found on disk, check main model/precision for")} ${sysTier.gpu_name} (${sysTier.actual_vram_gb} GB VRAM / ${sysTier.tier_short}).`
                        : `${ezUi("hub.health_red", "🔴 Missing on disk: One or more required companion resources are missing for")} ${sysTier.gpu_name} (${sysTier.actual_vram_gb} GB VRAM / ${sysTier.tier_short}).`));
                const dupSum = state.duplicateSummary || { total_groups: 0, total_duplicate_files: 0, reclaimable_mb: 0 };
                const opt = (comp && comp.optimal_settings) || (isVid
                    ? { sampler: "res_multistep", scheduler: "simple", steps: 8, cfg: 1.0, denoise: 1.0, shift_video: 5.0, shift_audio: 3.0, arch_note: "8-Step Turbo: res_multistep + simple, Steps 8, CFG 1.0, Denoise 1.00, Shift V:5.0 / A:3.0." }
                    : { sampler: "euler", scheduler: "beta / simple", steps: 52, cfg: 3.0, denoise: 0.75, stage1_steps: 52, stage1_cfg: 3.0, stage1_sampler: "euler", stage1_scheduler: "beta", stage2_steps: 14, stage2_cfg: 1.0, stage2_sampler: "euler", stage2_scheduler: "simple", handoff_percent: 58.0, stage3_handoff_percent: 90.0, skin_blur_radius: 1.5, skin_polish_opacity: 0.25, arch_note: "Krea2 3-Stage Photorealism: Stage 1 (0->58% / 52 stp): euler + beta @ CFG 3.0 | Stage 2 (58->90% / 14-grid): euler + simple @ CFG 1.0 | Stage 3 (90->100%)." });
                const imgArchNow = String(getWidgetVal("image_architecture", "KREA2"));
                const vidArchNow = String(getWidgetVal("video_architecture", "MiniMax H3"));
                const compCheckHdr = ezUi("hub.comp_check_hdr", "🧭 OPTIMAL RESOURCE & COMPANION CHECK ({arch})").replace(/\{arch\}/g, curArch);
                const liveSmp = isVid ? state.liveSampler07 : state.liveSampler04;
                const liveSmpLineHtml = (liveSmp && (liveSmp.sampler || liveSmp.steps !== undefined))
                    ? `<div style="font-size:8px;color:#a7f3d0;background:#081a14;border:1px solid #065f46;border-radius:3px;padding:2px 5px;">🎛️ <b>Live in ${isVid ? "[07]" : "[04]"}:</b> Sampler <b style="color:#34d399;">${liveSmp.sampler || opt.sampler}</b> · Scheduler <b style="color:#34d399;">${liveSmp.scheduler || opt.scheduler}</b> · Steps <b>${liveSmp.steps ?? opt.steps}</b>${!isVid && liveSmp.stage2_steps !== undefined ? ` (+S2: ${liveSmp.stage2_steps})` : ""} · CFG <b>${liveSmp.cfg ?? opt.cfg}</b>${liveSmp.denoise !== undefined ? ` · Denoise <b>${Number(liveSmp.denoise).toFixed(2)}</b>` : ""}</div>`
                    : "";
                const totResCount = state.localResources.length || (vlmList.length + imgClipList.length + imgVaeList.length);
                return `
                  <div style="background:#0c111d;border:1px solid #38bdf8;border-radius:6px;padding:6px 8px;display:flex;flex-direction:column;gap:5px;flex-shrink:0;">
                    <div style="display:flex;justify-content:space-between;align-items:center;gap:4px;flex-wrap:wrap;">
                      <span style="font-size:9px;color:#38bdf8;font-weight:bold;">${compCheckHdr}</span>
                      <div style="display:flex;gap:3px;">
                        <button class="ez-equip-all-optimal" style="background:linear-gradient(90deg,#10b981,#34d399);color:#000;border:none;border-radius:3px;padding:2px 7px;font-size:8px;font-weight:bold;cursor:pointer;" title="${ezUi("hub.equip_all_tip", "Equips best local Qwen3-VL, UNet, Turbo-LoRA, CLIP, VAE & Audio-VAE across [02], [03], [05] & [10]")}">${ezUi("hub.equip_all_btn", "⚡ 1-Click: Equip All Optimal")}</button>
                        <button class="ez-comp-check-all" style="background:#1e293b;color:#38bdf8;border:1px solid #334155;border-radius:3px;padding:2px 6px;font-size:8px;font-weight:bold;cursor:pointer;">${ezTr("hub.scan_btn", "🔄 Rescan")}</button>
                      </div>
                    </div>
                    <div style="background:#090d16;border:1px solid #1e293b;border-radius:4px;padding:3px 6px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:4px;font-size:8px;color:#cbd5e1;">
                      <span>🖥️ <b>${ezUi("hub.actual_sys", "System:")}</b> <span style="color:#f8fafc;">${sysTier.gpu_name}</span> (<b style="color:#38bdf8;">${sysTier.actual_vram_gb} GB VRAM</b> / ${sysTier.system_ram_gb} GB RAM)</span>
                      <span>🎯 <b>${ezUi("hub.proj_tier", "Tier:")}</b> <span style="color:#facc15;font-weight:bold;">${sysTier.tier_short}</span> · <span style="color:#a7f3d0;">${sysTier.optimal_precision_label}</span></span>
                    </div>
                    <div style="background:${healthBg};border:1px solid ${healthBorder};border-radius:4px;padding:3px 6px;font-size:8px;color:${healthFg};font-weight:bold;line-height:1.25;">
                      ${healthText}
                    </div>

                    <!-- [02] QWEN-VL -->
                    <div style="background:#111624;border:1px solid ${hasVlm && hasMmproj ? "#10b981" : "#ef4444"};border-radius:4px;padding:5px 6px;display:flex;flex-direction:column;gap:3px;">
                      <div style="display:flex;justify-content:space-between;align-items:center;gap:4px;">
                        <span style="font-size:8.5px;font-weight:bold;color:${hasVlm && hasMmproj ? "#34d399" : "#f87171"};">🧠 [02] QWEN-VL COMPILER (${vlmList.length} ${ezUi("hub.on_disk", "on disk")})</span>
                        ${(!hasVlm || !hasMmproj)
                            ? `<button class="ez-vlm-auto-hf" style="background:#eab308;color:#000;border:none;border-radius:3px;padding:1px 6px;font-size:8px;font-weight:bold;cursor:pointer;">${ezUi("hub.dl_qwen_hf", "⬇️ Fetch Qwen3-VL Safetensors (HF)")}</button>`
                            : `<button class="ez-vlm-sync-02" data-vlm-name="${activeVlmRaw}" style="background:#065f46;color:#a7f3d0;border:none;border-radius:3px;padding:1px 6px;font-size:8px;font-weight:bold;cursor:pointer;">${ezUi("hub.link_to_02", "⚡ Link to [02]")}</button>`}
                      </div>
                      <div style="font-size:7.8px;color:#fde68a;">🎯 <b>Optimal (${sysTier.actual_vram_gb} GB VRAM):</b> ${vlmComp.optimal_recommended_vlm || "Huihui-Qwen3-VL-4B / 8B-Instruct-abliterated (Native Safetensors + EZ Q8 Cache)"}</div>
                      <div style="display:flex;align-items:center;gap:4px;">
                        <span style="font-size:7.8px;color:${hasVlm ? "#34d399" : "#f87171"};font-weight:bold;white-space:nowrap;">${hasVlm ? `🟢 ${ezUi("hub.on_disk", "ON DISK").toUpperCase()}:` : `🔴 ${ezTr("hub.missing", "MISSING")}:`}</span>
                        <select class="ez-vlm-select-02" style="flex:1;background:#090a0f;color:#f8fafc;border:1px solid #334155;border-radius:3px;padding:1px 4px;font-size:8px;">${vlmOptsHtml}</select>
                        <span style="font-size:7.8px;color:${hasMmproj ? "#34d399" : "#f87171"};font-weight:bold;white-space:nowrap;">Vision: ${hasMmproj ? `🟢 ${shortLabel(vlmComp.active_mmproj_name || "Native Vision Tower")}` : `🔴 mmproj ${ezTr("hub.missing", "missing")}`}</span>
                      </div>
                    </div>

                    <!-- [03/04] IMAGE RESOURCES -->
                    <div style="background:#111624;border:1px solid ${imgClipOk && imgVaeOk ? "#10b981" : "#ef4444"};border-radius:4px;padding:5px 6px;display:flex;flex-direction:column;gap:3px;">
                      <div style="display:flex;justify-content:space-between;align-items:center;gap:4px;">
                        <span style="font-size:8.5px;font-weight:bold;color:${imgClipOk && imgVaeOk ? "#34d399" : "#fbbf24"};">🖼️ [03/04] ${ezUi("hub.img_res_hdr", "IMAGE RESOURCES")} (${imgArchNow})</span>
                        <div style="display:flex;gap:3px;">
                          ${canDlImg ? `<button class="ez-comp-dl" data-comp-arch="${imgArchNow}" data-comp-mod="IMAGE" style="background:#0284c7;color:#fff;border:none;border-radius:3px;padding:1px 6px;font-size:8px;font-weight:bold;cursor:pointer;">${ezTr("hub.dl_companions", "⬇️ Download Missing VAE/CLIP")}</button>` : ""}
                          <button class="ez-equip-rig-res" data-res-mod="IMAGE" style="background:#065f46;color:#a7f3d0;border:none;border-radius:3px;padding:1px 6px;font-size:8px;font-weight:bold;cursor:pointer;">⚡ -> [03]</button>
                        </div>
                      </div>
                      <div style="font-size:7.8px;color:#fde68a;">🎯 <b>Optimal (${imgArchNow}):</b> UNet: <b>${imgBp.unet}</b> | CLIP: <b>${imgBp.clip}</b> | VAE: <b>${imgBp.vae}</b></div>
                      <div style="font-size:7.8px;color:#cbd5e1;display:flex;flex-wrap:wrap;gap:6px;">
                        <span>🏛️ UNet: <b style="color:${imgUnetOk ? "#34d399" : "#fbbf24"};">${imgUnetOk ? `🟢 ${shortLabel(effImgUnet)}` : `🟡 ${ezTr("hub.pick_model", "Select UNet")}`}</b></span>
                        <span>🔤 CLIP (${imgClipList.length}): <b style="color:${imgClipOk ? "#34d399" : "#f87171"};">${imgClipOk ? `🟢 ${shortLabel(effImgClip)}` : `🔴 ${ezTr("hub.missing", "Missing")}`}</b></span>
                        <span>🎨 VAE (${imgVaeList.length}): <b style="color:${imgVaeOk ? "#34d399" : "#f87171"};">${imgVaeOk ? `🟢 ${shortLabel(effImgVae)}` : `🔴 ${ezTr("hub.missing", "Missing")}`}</b></span>
                      </div>
                    </div>

                    <!-- [05/07] VIDEO RESOURCES -->
                    <div style="background:#111624;border:1px solid ${vidClipOk && vidVaeOk && vidAudOk ? "#10b981" : "#ef4444"};border-radius:4px;padding:5px 6px;display:flex;flex-direction:column;gap:3px;">
                      <div style="display:flex;justify-content:space-between;align-items:center;gap:4px;">
                        <span style="font-size:8.5px;font-weight:bold;color:${vidClipOk && vidVaeOk && vidAudOk ? "#34d399" : "#fbbf24"};">🎬 [05/07] ${ezUi("hub.vid_res_hdr", "VIDEO RESOURCES")} (${vidArchNow})</span>
                        <div style="display:flex;gap:3px;">
                          ${canDlVid ? `<button class="ez-comp-dl" data-comp-arch="${vidArchNow}" data-comp-mod="VIDEO" style="background:#0284c7;color:#fff;border:none;border-radius:3px;padding:1px 6px;font-size:8px;font-weight:bold;cursor:pointer;">${ezTr("hub.dl_companions", "⬇️ Download Missing VAE/CLIP")}</button>` : ""}
                          <button class="ez-equip-rig-res" data-res-mod="VIDEO" style="background:#065f46;color:#a7f3d0;border:none;border-radius:3px;padding:1px 6px;font-size:8px;font-weight:bold;cursor:pointer;">⚡ -> [05]</button>
                        </div>
                      </div>
                      <div style="font-size:7.8px;color:#fde68a;">🎯 <b>Optimal (${vidArchNow}):</b> UNet: <b>${vidBp.unet}</b> | CLIP: <b>${vidBp.clip}</b> | V-VAE: <b>${vidBp.vae}</b>${vidBp.audio_vae ? ` | A-VAE: <b>${vidBp.audio_vae}</b>` : ""}</div>
                      <div style="font-size:7.8px;color:#cbd5e1;display:flex;flex-wrap:wrap;gap:6px;">
                        <span>🏛️ UNet: <b style="color:${vidUnetOk ? "#34d399" : "#fbbf24"};">${vidUnetOk ? `🟢 ${shortLabel(effVidUnet)}` : `🟡 ${ezTr("hub.pick_model", "Select UNet")}`}</b></span>
                        <span>🔤 CLIP (${vidClipList.length}): <b style="color:${vidClipOk ? "#34d399" : "#f87171"};">${vidClipOk ? `🟢 ${shortLabel(effVidClip)}` : `🔴 ${ezTr("hub.missing", "Missing")}`}</b></span>
                        <span>🎞️ V-VAE (${vidVaeList.length}): <b style="color:${vidVaeOk ? "#34d399" : "#f87171"};">${vidVaeOk ? `🟢 ${shortLabel(effVidVae)}` : `🔴 ${ezTr("hub.missing", "Missing")}`}</b></span>
                        ${effVidAud ? `<span>🔊 A-VAE (${vidAudList.length || 1}): <b style="color:${vidAudOk ? "#34d399" : "#f87171"};">${vidAudOk ? `🟢 ${shortLabel(effVidAud)}` : `🔴 ${ezTr("hub.missing", "Missing")}`}</b></span>` : ""}
                      </div>
                    </div>

                    ${subNotices.length ? `<div style="font-size:7.5px;color:#fbbf24;background:#1c1917;border:1px solid #78350f;border-radius:3px;padding:2px 5px;">⚠️ ${subNotices.join(" | ")}</div>` : ""}
                    <div style="display:flex;justify-content:space-between;align-items:center;background:#13161f;border:1px solid ${dupSum.total_duplicate_files > 0 ? "#f59e0b" : "#1e293b"};border-radius:4px;padding:3px 6px;flex-wrap:wrap;gap:4px;">
                      <span style="font-size:8px;color:${dupSum.total_duplicate_files > 0 ? "#fbbf24" : "#94a3b8"};font-weight:bold;">
                        💿 ${ezUi("hub.on_disk", "On disk")}: <b>${state.localModels.length} ${ezUi("hub.models_lbl", "Models")}</b> · <b>${state.localLoras.length} LoRAs</b> · <b>${totResCount} ${ezUi("hub.res_lbl", "Resources")}</b> | 🧬 ${ezUi("hub.dups_lbl", "Duplicates")}: <b>${dupSum.total_duplicate_files > 0 ? `${dupSum.total_duplicate_files} (${dupSum.reclaimable_mb} MB)` : "0"}</b>
                      </span>
                      <div style="display:flex;gap:3px;">
                        <button class="ez-open-res-view" style="background:#0284c7;color:#fff;border:none;border-radius:3px;padding:2px 6px;font-size:8px;font-weight:bold;cursor:pointer;">🧬 ${ezUi("hub.res_lbl", "Resources")} (${totResCount})</button>
                        <button class="ez-open-dup-view" style="background:${dupSum.total_duplicate_files > 0 ? "#eab308" : "#1e293b"};color:${dupSum.total_duplicate_files > 0 ? "#000" : "#cbd5e1"};border:none;border-radius:3px;padding:2px 6px;font-size:8px;font-weight:bold;cursor:pointer;">${ezTr("hub.tab.local", "🗂️ Local Bank")}</button>
                      </div>
                    </div>
                  </div>
                  <div style="background:#0d1512;border:1px solid #10b981;border-radius:5px;padding:6px 8px;display:flex;flex-direction:column;gap:4px;flex-shrink:0;">
                    <div style="display:flex;justify-content:space-between;align-items:center;gap:4px;flex-wrap:wrap;">
                      <span style="font-size:8.5px;color:#34d399;font-weight:bold;">${ezUi("hub.dyn_opt_hdr", "⚡ DYNAMIC OPTIMAL SETTINGS")} (${(isVid ? effVidUnet : effImgUnet) && (isVid ? effVidUnet : effImgUnet) !== "None" ? shortLabel(isVid ? effVidUnet : effImgUnet) : curArch} · ${sysTier.tier_short}):</span>
                      <button class="ez-apply-opt-graph" data-opt-mod="${isVid ? "VIDEO" : "IMAGE"}" style="background:linear-gradient(90deg,#10b981,#34d399);color:#000;border:none;border-radius:3px;padding:2px 7px;font-size:8px;font-weight:bold;cursor:pointer;" title="${ezUi("hub.apply_opt_tip", "Applies optimal Sampler, Scheduler, Steps, CFG, Denoise, Shift & balanced LoRA weights")}">⚡ -> ${isVid ? "[05] & [07]" : "[03] & [04]"}</button>
                    </div>
                    <div style="font-size:8.5px;color:#e2e8f0;">🎯 Sampler: <b style="color:#facc15;">${opt.sampler}</b> | Scheduler: <b style="color:#facc15;">${opt.scheduler}</b> | Steps: <b>${opt.steps}</b>${opt.author_steps_range && opt.author_steps_range !== String(opt.steps) ? ` <span style="color:#94a3b8;">(Author: ${opt.author_steps_range})</span>` : ""} | CFG: <b>${opt.cfg}</b>${opt.author_cfg_range && opt.author_cfg_range !== String(opt.cfg) ? ` <span style="color:#94a3b8;">(Author: ${opt.author_cfg_range})</span>` : ""}${!isVid && opt.clip_skip ? ` | Clip Skip: <b style="color:#38bdf8;">${opt.clip_skip}</b>` : ""} | Denoise: <b style="color:#34d399;">${Number(opt.denoise ?? 1.0).toFixed(2)}</b>${isVid ? ` | Shift V/A: <b>${opt.shift_video ?? 5.0}/${opt.shift_audio ?? 3.0}</b>` : ""}</div>
                    ${liveSmpLineHtml}
                    ${opt.author_summary_line ? `<div style="font-size:8px;color:#fde68a;background:#090d14;border:1px solid #1e293b;border-radius:3px;padding:2px 5px;line-height:1.25;">${opt.author_summary_line}</div>` : `<div style="font-size:8px;color:#94a3b8;line-height:1.25;">💡 ${opt.arch_note || ""}</div>`}
                    ${opt.quant_tech_note ? `<div style="font-size:7.8px;color:#a7f3d0;background:#06281e;border:1px solid #047857;border-radius:3px;padding:2px 5px;line-height:1.25;">${opt.quant_tech_note}</div>` : ""}
                    ${Array.isArray(opt.selected_lora_profiles) && opt.selected_lora_profiles.length > 0 ? `
                      <div style="display:flex;flex-direction:column;gap:2px;background:#090c12;border:1px solid #1e293b;border-radius:3px;padding:3px 5px;">
                        <div style="font-size:7.8px;color:#38bdf8;font-weight:bold;">${opt.stack_harmony_note || ezUi("hub.active_lora_prof", "🧩 Active LoRA Profiles:")}</div>
                        ${opt.selected_lora_profiles.map(lp => `<div style="font-size:7.6px;color:#cbd5e1;display:flex;justify-content:space-between;gap:4px;flex-wrap:wrap;"><span>• <b>Slot ${lp.slot_index} (${shortLabel(lp.lora_name)}):</b> Author <b>${lp.author_weight_range || lp.rec_strength}</b>${lp.network_dim ? ` · Rank ${lp.network_dim}/Alpha ${lp.network_alpha}` : ""}</span><span style="color:#34d399;font-weight:bold;">⚡ Stack-Optimal: ${Number(lp.stack_balanced_strength ?? lp.rec_strength).toFixed(2)} (VIS ${Number(lp.vis_strength ?? 1.0).toFixed(1)}/Aud ${Number(lp.audio_strength ?? 0.0).toFixed(1)}/CLIP ${Number(lp.clip_strength ?? 0.0).toFixed(1)})</span></div>`).join("")}
                      </div>
                    ` : ""}
                  </div>
                `;
            })()}
            <div style="display:grid;grid-template-columns:${isCompact ? "repeat(auto-fill,minmax(240px,1fr))" : "1fr"};gap:5px;">
              ${slotsHtml}
            </div>
            <div style="background:#11131a;border:1px solid #1e293b;border-radius:5px;padding:5px 7px;display:flex;flex-direction:column;gap:3px;flex-shrink:0;">
              <span style="font-size:8.5px;color:#94a3b8;font-weight:bold;">⚡ ${ezTr("hub.TriggerWords", "Trigger Words (Auto-injected into [02] / [06]):")}</span>
              <input type="text" class="ez-trig-input" value="${String(getWidgetVal("trigger_words", "")).replace(/"/g, "&quot;")}" placeholder="${ezUi("hub.no_triggers", "No active trigger words...")}" style="background:#090a0f;color:#facc15;border:1px solid #334155;border-radius:3px;padding:4px 6px;font-size:9.5px;" />
            </div>
          </div>
        `;
    };

    const bindStackEvents = (container, refreshFn) => {
        container.querySelectorAll("[data-stack-mod]").forEach(btn => {
            btn.onclick = () => {
                state.stackModality = btn.getAttribute("data-stack-mod");
                setWidgetVal("controller_modality", state.stackModality === "VIDEO" ? "VIDEO — Video (MiniMax H3 / Wan 2.1 / LTXV / Hunyuan)" : "IMAGE — Bild (KREA2 / Flux.1 / SDXL / Qwen-Image)");
                const arch = getWidgetVal(state.stackModality === "VIDEO" ? "video_architecture" : "image_architecture", state.stackModality === "VIDEO" ? "MiniMax H3" : "KREA2");
                fetchArchitectureCompanions(arch, state.stackModality, "resolve");
            };
        });
        container.querySelectorAll("[data-arch]").forEach(btn => {
            btn.onclick = () => {
                const a = btn.getAttribute("data-arch");
                setWidgetVal(state.stackModality === "VIDEO" ? "video_architecture" : "image_architecture", a);
                state.civArch = a;
                fetchArchitectureCompanions(a, state.stackModality, "resolve");
            };
        });
        container.querySelectorAll("[data-slot-select]").forEach(sel => {
            sel.onchange = () => {
                const slotKey = sel.getAttribute("data-slot-select");
                const mod = sel.getAttribute("data-slot-mod") || "IMAGE";
                const val = sel.value || "None";
                if (val === "None") {
                    setWidgetVal(slotKey, "None");
                    syncSlotToDownstreamGraphNodes(slotKey, "None", null);
                    const activeArchNow = getWidgetVal(mod === "VIDEO" ? "video_architecture" : "image_architecture", mod === "VIDEO" ? "MiniMax H3" : "KREA2");
                    fetchArchitectureCompanions(activeArchNow, mod, "resolve");
                    state.statusMsg = `🧹 ${ezUi("hub.cleared_slot", "Cleared")} ${slotKey}`;
                    syncAllViews();
                } else {
                    const locItem = state.localLoras.concat(state.localModels).find(x => x.name === val);
                    assignAssetToSlot(slotKey, val, mod, [], "", (locItem && locItem.optimal_settings) || null);
                }
            };
        });
        const equipAllOptBtn = container.querySelector(".ez-equip-all-optimal");
        if (equipAllOptBtn) {
            equipAllOptBtn.onclick = () => {
                const imgComp = state.imageCompanions || {};
                const vidComp = state.videoCompanions || {};
                const vlmComp = (imgComp && imgComp.vlm_companions) || (vidComp && vidComp.vlm_companions) || {};
                let equipped = [];
                if (vlmComp.active_vlm_name && vlmComp.active_vlm_name !== "None") {
                    assignVlmToTimelineCompiler(vlmComp.active_vlm_name);
                    equipped.push(`[02] ${shortLabel(vlmComp.active_vlm_name)}`);
                }
                if (imgComp.unet_name && imgComp.unet_name !== "None") {
                    assignAssetToSlot("image_unet_name", imgComp.unet_name, "IMAGE");
                    equipped.push(`[03 UNet] ${shortLabel(imgComp.unet_name)}`);
                }
                if (imgComp.turbo_lora_name && imgComp.turbo_lora_name !== "None") {
                    assignAssetToSlot("image_turbo_lora", imgComp.turbo_lora_name, "IMAGE");
                }
                if (imgComp.clip_name && imgComp.clip_name !== "None") syncResourceToDownstreamGraphNodes("CLIP", imgComp.clip_name, "IMAGE");
                if (imgComp.vae_name && imgComp.vae_name !== "None") syncResourceToDownstreamGraphNodes("VAE", imgComp.vae_name, "IMAGE");
                if (vidComp.unet_name && vidComp.unet_name !== "None") {
                    assignAssetToSlot("video_unet_fl2va", vidComp.unet_name, "VIDEO");
                    equipped.push(`[05 UNet] ${shortLabel(vidComp.unet_name)}`);
                }
                if (vidComp.turbo_lora_name && vidComp.turbo_lora_name !== "None") {
                    assignAssetToSlot("video_turbo_lora", vidComp.turbo_lora_name, "VIDEO");
                }
                if (vidComp.clip_name && vidComp.clip_name !== "None") syncResourceToDownstreamGraphNodes("CLIP", vidComp.clip_name, "VIDEO");
                if (vidComp.vae_name && vidComp.vae_name !== "None") syncResourceToDownstreamGraphNodes("VAE", vidComp.vae_name, "VIDEO");
                if (vidComp.audio_vae_name && vidComp.audio_vae_name !== "None") syncResourceToDownstreamGraphNodes("AUDIO_VAE", vidComp.audio_vae_name, "VIDEO");
                state.statusMsg = `⚡ ${ezUi("hub.equipped_opt", "Equipped optimal rig files")}: ${equipped.join(" · ") || "CLIP/VAE"}!`;
                syncAllViews();
            };
        }
        container.querySelectorAll(".ez-equip-rig-res").forEach(btn => {
            btn.onclick = () => {
                const mod = btn.getAttribute("data-res-mod") || "IMAGE";
                const isV = mod === "VIDEO";
                const c = isV ? (state.videoCompanions || {}) : (state.imageCompanions || {});
                if (c.unet_name && c.unet_name !== "None") assignAssetToSlot(isV ? "video_unet_fl2va" : "image_unet_name", c.unet_name, mod);
                if (c.turbo_lora_name && c.turbo_lora_name !== "None") assignAssetToSlot(isV ? "video_turbo_lora" : "image_turbo_lora", c.turbo_lora_name, mod);
                if (c.clip_name && c.clip_name !== "None") syncResourceToDownstreamGraphNodes("CLIP", c.clip_name, mod);
                if (c.vae_name && c.vae_name !== "None") syncResourceToDownstreamGraphNodes("VAE", c.vae_name, mod);
                if (isV && c.audio_vae_name && c.audio_vae_name !== "None") syncResourceToDownstreamGraphNodes("AUDIO_VAE", c.audio_vae_name, "VIDEO");
                state.statusMsg = `✅ ${ezUi("hub.linked_to", "Linked")} ${isV ? "Video ([05])" : "Image ([03])"} (UNet, CLIP, VAE)!`;
                syncAllViews();
            };
        });
        const vlmSel02 = container.querySelector(".ez-vlm-select-02");
        if (vlmSel02) {
            vlmSel02.onchange = () => {
                const vn = vlmSel02.value || "";
                if (vn) {
                    const ok = assignVlmToTimelineCompiler(vn);
                    if (state.imageCompanions && state.imageCompanions.vlm_companions) state.imageCompanions.vlm_companions.active_vlm_name = vn;
                    if (state.videoCompanions && state.videoCompanions.vlm_companions) state.videoCompanions.vlm_companions.active_vlm_name = vn;
                    state.statusMsg = ok ? `✅ [02] vlm_model_name = ${vn}!` : `ℹ️ VLM: ${vn}`;
                    syncAllViews();
                }
            };
        }
        const compCheckAllBtn = container.querySelector(".ez-comp-check-all");
        if (compCheckAllBtn) {
            compCheckAllBtn.onclick = async () => {
                const iArch = getWidgetVal("image_architecture", "KREA2");
                const vArch = getWidgetVal("video_architecture", "MiniMax H3");
                await fetchLocalCatalog();
                await fetchArchitectureCompanions(iArch, "IMAGE", "resolve");
                await fetchArchitectureCompanions(vArch, "VIDEO", "resolve");
                state.statusMsg = `✓ ${ezTr("hub.scan_btn", "Rescan")}: ${state.localModels.length} ${ezUi("hub.models_lbl", "Models")}, ${state.localLoras.length} LoRAs, ${state.localResources.length} ${ezUi("hub.res_lbl", "Resources")}!`;
                syncAllViews();
            };
        }
        container.querySelectorAll(".ez-comp-dl").forEach(btn => {
            btn.onclick = () => {
                fetchArchitectureCompanions(btn.getAttribute("data-comp-arch"), btn.getAttribute("data-comp-mod"), "download");
            };
        });
        const vlmAutoBtn = container.querySelector(".ez-vlm-auto-hf");
        if (vlmAutoBtn) {
            vlmAutoBtn.onclick = () => {
                triggerHuggingFaceDownload(
                    "huihui-ai/Huihui-Qwen3-VL-4B-Instruct-abliterated",
                    "__FULL_HF_REPO__",
                    "LLM/Qwen-VL",
                    true
                );
            };
        }
        const vlmSyncBtn = container.querySelector(".ez-vlm-sync-02");
        if (vlmSyncBtn) {
            vlmSyncBtn.onclick = () => {
                const vn = (vlmSel02 && vlmSel02.value) || vlmSyncBtn.getAttribute("data-vlm-name") || "";
                if (vn) {
                    const ok = assignVlmToTimelineCompiler(vn);
                    state.statusMsg = ok ? `✅ [02] vlm_model_name = ${vn}!` : `ℹ️ ${vn}`;
                    syncAllViews();
                }
            };
        }
        const openResBtn = container.querySelector(".ez-open-res-view");
        if (openResBtn) {
            openResBtn.onclick = () => {
                state.localFilterType = "RESOURCES";
                state.localFilterMod = "ALL";
                state.activeTab = "local";
                syncAllViews();
            };
        }
        const openDupBtn = container.querySelector(".ez-open-dup-view");
        if (openDupBtn) {
            openDupBtn.onclick = () => {
                const dSum = state.duplicateSummary || {};
                state.localFilterType = dSum.total_duplicate_files > 0 ? "DUPLICATES" : "Checkpoint";
                state.localFilterMod = "ALL";
                state.activeTab = "local";
                syncAllViews();
            };
        }
        const applyOptBtn = container.querySelector(".ez-apply-opt-graph");
        if (applyOptBtn) {
            applyOptBtn.onclick = () => {
                applyOptimalSettingsToConnectedGraph(applyOptBtn.getAttribute("data-opt-mod") === "VIDEO");
            };
        }
        container.querySelectorAll("[data-toggle-enable]").forEach(btn => {
            btn.onclick = () => {
                const eKey = btn.getAttribute("data-toggle-enable");
                const sKey = btn.getAttribute("data-toggle-slot");
                const curState = Boolean(getWidgetVal(eKey, true));
                const nextState = !curState;
                setWidgetVal(eKey, nextState);
                if (String(getWidgetVal("active_recipe_name", "None") || "None") !== "None") {
                    setWidgetVal("active_recipe_name", "None");
                }
                if (sKey) {
                    syncSlotToDownstreamGraphNodes(sKey, null, null, nextState);
                }
                const lName = sKey ? shortLabel(getWidgetVal(sKey, "None")) : eKey;
                state.statusMsg = nextState
                    ? `🟢 ON: ${sKey} (${lName})`
                    : `🔇 BYPASS: ${sKey} (${lName})`;
                syncAllViews();
            };
        });
        container.querySelectorAll("[data-clear-slot]").forEach(btn => {
            btn.onclick = () => {
                const sk = btn.getAttribute("data-clear-slot");
                const isV = String(sk || "").startsWith("video_");
                setWidgetVal(sk, "None");
                if (String(getWidgetVal("active_recipe_name", "None") || "None") !== "None") {
                    setWidgetVal("active_recipe_name", "None");
                }
                syncSlotToDownstreamGraphNodes(sk, "None", null);
                const activeArchNow = getWidgetVal(isV ? "video_architecture" : "image_architecture", isV ? "MiniMax H3" : "KREA2");
                fetchArchitectureCompanions(activeArchNow, isV ? "VIDEO" : "IMAGE", "resolve");
                syncAllViews();
            };
        });
        container.querySelectorAll("[data-pick-local]").forEach(btn => {
            btn.onclick = () => {
                state.localFilterMod = btn.getAttribute("data-pick-mod") || "ALL";
                state.localFilterType = "LORA";
                state.activeTab = "local";
                syncAllViews();
            };
        });
        container.querySelectorAll("[data-pick-local-model]").forEach(btn => {
            btn.onclick = () => {
                state.localFilterMod = btn.getAttribute("data-pick-mod") || "ALL";
                state.localFilterType = "Checkpoint";
                state.activeTab = "local";
                syncAllViews();
            };
        });
        container.querySelectorAll("[data-pick-civ]").forEach(btn => {
            btn.onclick = () => {
                state.civModality = btn.getAttribute("data-pick-mod") || "IMAGE";
                state.civType = "LORA";
                state.activeTab = "civitai";
                syncAllViews();
                if (!state.civItems.length) runCivitaiSearch(false);
            };
        });
        container.querySelectorAll("[data-pick-civ-model]").forEach(btn => {
            btn.onclick = () => {
                state.civModality = btn.getAttribute("data-pick-mod") || "IMAGE";
                state.civType = "Checkpoint";
                state.activeTab = "civitai";
                syncAllViews();
                if (!state.civItems.length) runCivitaiSearch(false);
            };
        });
        container.querySelectorAll("[data-slider-key]").forEach(sl => {
            sl.oninput = (ev) => {
                const k = sl.getAttribute("data-slider-key");
                const v = parseFloat(ev.target.value);
                setWidgetVal(k, v);
                const mappedSlot = STRENGTH_TO_SLOT_MAP[k];
                if (mappedSlot) {
                    syncSlotToDownstreamGraphNodes(mappedSlot, null, v);
                }
                const lbl = sl.parentElement && sl.parentElement.querySelector(".ez-sl-val");
                if (lbl) lbl.textContent = v.toFixed(2);
            };
            sl.onchange = () => syncAllViews();
        });
        const trigIn = container.querySelector(".ez-trig-input");
        if (trigIn) {
            trigIn.onchange = () => {
                setWidgetVal("trigger_words", trigIn.value || "");
                syncAllViews();
            };
        }
    };

    const buildLocalBankHtml = (cols = 2) => {
        const allCombined = state.localLoras.concat(state.localModels, state.localResources);
        const dupItems = allCombined.filter(x => x && x.is_duplicate);
        dupItems.sort((a, b) => String(a.dup_group_id || "").localeCompare(String(b.dup_group_id || "")) || (b.keep_recommended ? 1 : -1));
        const sourceList = state.localFilterType === "DUPLICATES"
            ? dupItems
            : (state.localFilterType === "RESOURCES"
                ? state.localResources
                : (state.localFilterType === "LORA" ? state.localLoras : state.localModels));
        const q = state.localQuery.trim().toLowerCase();
        const filtered = sourceList.filter(item => {
            if (state.localFilterMod !== "ALL" && item.modality !== state.localFilterMod && item.modality !== "VLM") return false;
            if (q && !item.name.toLowerCase().includes(q) && !String(item.resource_role || "").toLowerCase().includes(q)) return false;
            return true;
        });
        const cardsHtml = filtered.length
            ? filtered.map((item, idx) => {
                const isVid = item.modality === "VIDEO";
                const isAud = item.modality === "AUDIO";
                const isVlm = item.modality === "VLM";
                const isLoraItem = item.asset_type === "LORA";
                const isResourceItem = item.asset_type === "Resource";
                const modColor = isVlm ? "#a855f7" : (isAud ? "#e879f9" : (isVid ? "#34d399" : "#fbbf24"));
                const pUrl = item.preview_url ? api.apiURL(item.preview_url) : "";
                const delKey = `${item.category || (isLoraItem ? "loras" : "diffusion_models")}:${item.name}`;
                const isConfirmingDel = state.pendingDeleteKey === delKey;
                const roleIcon = isResourceItem
                    ? (item.resource_role === "VLM" || item.resource_role === "MMPROJ" ? "🧠" : (item.resource_role === "AUDIO_VAE" ? "🔊" : (isAud ? "🎹" : (item.resource_role === "CLIP" ? "🔤" : "🎨"))))
                    : (isAud ? "🎹" : (isVid ? "🎬" : "🖼️"));
                const mediaBox = pUrl
                    ? (item.is_video
                        ? `<video src="${pUrl}" autoplay loop muted playsinline style="width:100%;aspect-ratio:16/10;min-height:115px;object-fit:cover;background:#07080c;border-radius:3px;"></video>`
                        : `<img src="${pUrl}" style="width:100%;aspect-ratio:16/10;min-height:115px;object-fit:cover;background:#07080c;border-radius:3px;" />`)
                    : `<div style="width:100%;aspect-ratio:16/10;min-height:${isResourceItem ? "68px" : "95px"};background:linear-gradient(135deg,#111420,#191e2e);border-radius:3px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:2px;">
                         <span style="font-size:20px;">${roleIcon}</span>
                         <span style="font-size:8px;color:#94a3b8;font-weight:bold;">models/${item.subfolder || item.category}</span>
                       </div>`;

                let slotBtns = "";
                if (isResourceItem) {
                    if (isAud) {
                        slotBtns = `<span style="font-size:8px;color:#e879f9;font-weight:bold;">🎹 Auto -> ACE-Step 1.5 [12]</span>`;
                    } else if (item.resource_role === "SEEDVR2") {
                        slotBtns = `<button data-loc-res-idx="${idx}" data-res-role="SEEDVR2" data-res-mod="VIDEO" style="flex:1;background:#10b981;color:#000;border:none;border-radius:2px;padding:3px 6px;font-size:8.5px;cursor:pointer;font-weight:bold;">🎬 -> [08] SEEDVR2 UPSCALER</button>`;
                    } else if (item.resource_role === "SEEDVR2_VAE") {
                        slotBtns = `<span style="font-size:8px;color:#34d399;font-weight:bold;">🎞️ Auto -> SeedVR2 [08]</span>`;
                    } else if (item.resource_role === "RIFE") {
                        slotBtns = `<button data-loc-res-idx="${idx}" data-res-role="RIFE" data-res-mod="VIDEO" style="flex:1;background:#38bdf8;color:#000;border:none;border-radius:2px;padding:3px 6px;font-size:8.5px;cursor:pointer;font-weight:bold;">⚡ -> [08] RIFE 2x INTERP</button>`;
                    } else if (item.resource_role === "VLM") {
                        slotBtns = `<button data-loc-res-idx="${idx}" data-res-role="VLM" data-res-mod="VLM" style="flex:1;background:#a855f7;color:#fff;border:none;border-radius:2px;padding:3px 6px;font-size:8.5px;cursor:pointer;font-weight:bold;">🧠 -> [02] QWEN-VL</button>`;
                    } else if (item.resource_role === "MMPROJ") {
                        slotBtns = `<span style="font-size:8px;color:#34d399;font-weight:bold;">👁️ Auto -> Qwen-VL [02]</span>`;
                    } else if (item.resource_role === "AUDIO_VAE") {
                        slotBtns = `<button data-loc-res-idx="${idx}" data-res-role="AUDIO_VAE" data-res-mod="VIDEO" style="flex:1;background:#10b981;color:#000;border:none;border-radius:2px;padding:3px 6px;font-size:8.5px;cursor:pointer;font-weight:bold;">🔊 -> [05] AUDIO-VAE</button>`;
                    } else if (item.resource_role === "VAE") {
                        slotBtns = `<button data-loc-res-idx="${idx}" data-res-role="VAE" data-res-mod="IMAGE" style="flex:1;background:#fbbf24;color:#000;border:none;border-radius:2px;padding:3px 5px;font-size:8px;cursor:pointer;font-weight:bold;">🎨 [03] Image VAE</button>
                                    <button data-loc-res-idx="${idx}" data-res-role="VAE" data-res-mod="VIDEO" style="flex:1;background:#34d399;color:#000;border:none;border-radius:2px;padding:3px 5px;font-size:8px;cursor:pointer;font-weight:bold;">🎞️ [05] Video VAE</button>`;
                    } else if (item.resource_role === "CLIP") {
                        slotBtns = `<button data-loc-res-idx="${idx}" data-res-role="CLIP" data-res-mod="IMAGE" style="flex:1;background:#fbbf24;color:#000;border:none;border-radius:2px;padding:3px 5px;font-size:8px;cursor:pointer;font-weight:bold;">🔤 [03] Image CLIP</button>
                                    <button data-loc-res-idx="${idx}" data-res-role="CLIP" data-res-mod="VIDEO" style="flex:1;background:#34d399;color:#000;border:none;border-radius:2px;padding:3px 5px;font-size:8px;cursor:pointer;font-weight:bold;">🔤 [05] Video CLIP</button>`;
                    }
                } else if (isLoraItem) {
                    slotBtns = isAud
                        ? `<button data-loc-res-idx="${idx}" data-res-role="ACESTEP_LORA" data-res-mod="AUDIO" style="flex:1;background:#e879f9;color:#000;border:none;border-radius:2px;padding:2px 5px;font-size:8px;cursor:pointer;font-weight:bold;" title="Send ACE-Step Music LoRA to EZ [12]">🎹 [12] ACE</button>
                           <button data-loc-idx="${idx}" data-slot="video_lora_1" data-force-mod="VIDEO" style="background:#065f46;color:#fff;border:none;border-radius:2px;padding:2px 4px;font-size:8px;cursor:pointer;font-weight:bold;" title="Send H3 Voice-Pack LoRA to EZ [05] Slot 1">+V1</button>
                           <button data-loc-idx="${idx}" data-slot="video_lora_2" data-force-mod="VIDEO" style="background:#065f46;color:#fff;border:none;border-radius:2px;padding:2px 4px;font-size:8px;cursor:pointer;font-weight:bold;" title="Send H3 Voice-Pack LoRA to EZ [05] Slot 2">+V2</button>
                           <button data-loc-idx="${idx}" data-slot="video_lora_3" data-force-mod="VIDEO" style="background:#065f46;color:#fff;border:none;border-radius:2px;padding:2px 4px;font-size:8px;cursor:pointer;font-weight:bold;" title="Send H3 Voice-Pack LoRA to EZ [05] Slot 3">+V3</button>
                           <button data-loc-idx="${idx}" data-slot="video_lora_4" data-force-mod="VIDEO" style="background:#065f46;color:#fff;border:none;border-radius:2px;padding:2px 4px;font-size:8px;cursor:pointer;font-weight:bold;" title="Send H3 Voice-Pack LoRA to EZ [05] Slot 4">+V4</button>`
                        : (isVid
                            ? `<button data-loc-idx="${idx}" data-slot="video_lora_1" style="background:#065f46;color:#fff;border:none;border-radius:2px;padding:2px 4px;font-size:8.5px;cursor:pointer;font-weight:bold;">+V1</button>
                               <button data-loc-idx="${idx}" data-slot="video_lora_2" style="background:#065f46;color:#fff;border:none;border-radius:2px;padding:2px 4px;font-size:8.5px;cursor:pointer;font-weight:bold;">+V2</button>
                               <button data-loc-idx="${idx}" data-slot="video_lora_3" style="background:#065f46;color:#fff;border:none;border-radius:2px;padding:2px 4px;font-size:8.5px;cursor:pointer;font-weight:bold;">+V3</button>
                               <button data-loc-idx="${idx}" data-slot="video_lora_4" style="background:#065f46;color:#fff;border:none;border-radius:2px;padding:2px 4px;font-size:8.5px;cursor:pointer;font-weight:bold;">+V4</button>
                               <button data-loc-idx="${idx}" data-slot="video_turbo_lora" style="background:#047857;color:#a7f3d0;border:none;border-radius:2px;padding:2px 4px;font-size:8.5px;cursor:pointer;font-weight:bold;">⚡Turbo</button>`
                            : `<button data-loc-idx="${idx}" data-slot="image_style_lora_1" style="background:#92400e;color:#fff;border:none;border-radius:2px;padding:2px 4px;font-size:8.5px;cursor:pointer;font-weight:bold;">+B1</button>
                               <button data-loc-idx="${idx}" data-slot="image_style_lora_2" style="background:#92400e;color:#fff;border:none;border-radius:2px;padding:2px 4px;font-size:8.5px;cursor:pointer;font-weight:bold;">+B2</button>
                               <button data-loc-idx="${idx}" data-slot="image_style_lora_3" style="background:#92400e;color:#fff;border:none;border-radius:2px;padding:2px 4px;font-size:8.5px;cursor:pointer;font-weight:bold;">+B3</button>
                               <button data-loc-idx="${idx}" data-slot="image_style_lora_4" style="background:#92400e;color:#fff;border:none;border-radius:2px;padding:2px 4px;font-size:8.5px;cursor:pointer;font-weight:bold;">+B4</button>
                               <button data-loc-idx="${idx}" data-slot="image_turbo_lora" style="background:#b45309;color:#fde68a;border:none;border-radius:2px;padding:2px 4px;font-size:8.5px;cursor:pointer;font-weight:bold;">⚡Turbo</button>`);
                } else if (isAud) {
                    slotBtns = `<button data-loc-res-idx="${idx}" data-res-role="ACESTEP" data-res-mod="AUDIO" style="flex:1;background:#e879f9;color:#000;border:none;border-radius:2px;padding:3px 6px;font-size:8.5px;cursor:pointer;font-weight:bold;">🎹 -> [12] ACE-Step Model</button>`;
                } else {
                    slotBtns = `<button data-loc-idx="${idx}" data-slot="image_unet_name" data-force-mod="IMAGE" style="flex:1;background:${!isVid ? "#fbbf24" : "#1e293b"};color:${!isVid ? "#000" : "#e2e8f0"};border:none;border-radius:2px;padding:3px 5px;font-size:8.5px;cursor:pointer;font-weight:bold;">🖼️ [03] Image UNet</button>
                                <button data-loc-idx="${idx}" data-slot="video_unet_fl2va" data-force-mod="VIDEO" style="flex:1;background:${isVid ? "#34d399" : "#1e293b"};color:${isVid ? "#000" : "#e2e8f0"};border:none;border-radius:2px;padding:3px 5px;font-size:8.5px;cursor:pointer;font-weight:bold;">🎬 [05] Video UNet</button>`;
                }

                const delBtnHtml = isConfirmingDel
                    ? `<button data-loc-del-confirm="${idx}" style="background:#dc2626;color:#fff;border:1px solid #fca5a5;border-radius:2px;padding:2px 6px;font-size:8.5px;cursor:pointer;font-weight:bold;">${ezUi("hub.confirm_del_btn", "⚠️ Delete?")}</button>
                       <button data-loc-del-cancel="${idx}" style="background:#334155;color:#e2e8f0;border:none;border-radius:2px;padding:2px 5px;font-size:8px;cursor:pointer;">✕</button>`
                    : `<button data-loc-del-ask="${idx}" style="background:#450a0a;color:#fca5a5;border:1px solid #7f1d1d;border-radius:2px;padding:2px 5px;font-size:8.5px;cursor:pointer;margin-left:auto;" title="${ezUi("hub.del_from_disk_tip", "Delete file from disk")}: ${item.name}">🗑️</button>`;

                const tierBadge = item.optimal_tier_badge
                    ? `<div style="font-size:7.8px;font-weight:bold;padding:2px 5px;border-radius:3px;background:${item.optimal_tier_level === "OPTIMAL" ? "#064e3b" : (item.optimal_tier_level === "SUBOPTIMAL" ? "#451a03" : "#0f172a")};color:${item.optimal_tier_level === "OPTIMAL" ? "#34d399" : (item.optimal_tier_level === "SUBOPTIMAL" ? "#fbbf24" : "#38bdf8")};border:1px solid ${item.optimal_tier_level === "OPTIMAL" ? "#10b981" : (item.optimal_tier_level === "SUBOPTIMAL" ? "#f59e0b" : "#1e293b")};" title="${item.optimal_tier_reason || ""}">${item.optimal_tier_badge}</div>`
                    : "";

                const dupBanner = item.is_duplicate
                    ? `<div style="font-size:8px;font-weight:bold;padding:2px 5px;border-radius:3px;background:${item.keep_recommended ? "#064e3b" : "#450a0a"};color:${item.keep_recommended ? "#34d399" : "#fca5a5"};border:1px solid ${item.keep_recommended ? "#10b981" : "#ef4444"};display:flex;justify-content:space-between;align-items:center;" title="${item.keep_reason || ""} — ${(item.dup_peers || []).join(", ")}">
                         <span>${item.keep_recommended ? `⭐ ${ezUi("hub.dup_keep", "KEEP")} (${item.keep_reason || "Optimal"})` : `🗑️ ${ezUi("hub.dup_remove", "DUPLICATE")}`}</span>
                         <span>${item.dup_type === "EXACT_BINARY" ? "100% Binary" : "Variant"}</span>
                       </div>`
                    : "";

                const optBadge = (item.optimal_settings && item.optimal_settings.summary_badge) || item.optimal_tier_reason || "";
                const cardBorder = item.is_duplicate
                    ? (item.keep_recommended ? "#10b981" : "#ef4444")
                    : (item.optimal_tier_level === "OPTIMAL" ? "#10b981" : "#262b38");
                const dispRole = isLoraItem
                    ? (isTrueTurboLoraName(item.name) ? "TURBO_LORA" : "STYLE_LORA")
                    : (item.resource_role || item.asset_type);
                return `
                  <div style="background:#13161f;border:1px solid ${cardBorder};border-radius:5px;padding:5px;display:flex;flex-direction:column;gap:4px;">
                    <div style="position:relative;">
                      ${mediaBox}
                      <span style="position:absolute;top:3px;left:3px;background:rgba(9,10,15,0.9);color:${modColor};border:1px solid ${modColor};font-size:8px;padding:1px 4px;border-radius:2px;font-weight:bold;">${item.modality} • ${dispRole}</span>
                      <span style="position:absolute;top:3px;right:3px;background:rgba(9,10,15,0.9);color:#94a3b8;font-size:8px;padding:1px 4px;border-radius:2px;">${item.size_mb >= 1024 ? `${(item.size_mb / 1024).toFixed(2)} GB` : `${item.size_mb} MB`}</span>
                    </div>
                    ${tierBadge}
                    ${dupBanner}
                    <div style="font-size:9.5px;font-weight:bold;color:#f8fafc;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;" title="${item.name} (${item.subfolder || item.category})">${item.short_name}</div>
                    ${item.is_duplicate && item.dup_peers && item.dup_peers.length ? `<div style="font-size:7.5px;color:#fbbf24;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;" title="${item.dup_peers.join(", ")}">🔗 ${ezUi("hub.dup_of", "Duplicate of:")} ${shortLabel(item.dup_peers[0])}</div>` : ""}
                    ${optBadge ? `<div style="font-size:7.8px;color:#94a3b8;background:#0b111e;border:1px solid #1e293b;border-radius:3px;padding:2px 4px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;" title="${optBadge}">${optBadge}</div>` : ""}
                    <div style="display:flex;gap:3px;flex-wrap:wrap;align-items:center;margin-top:auto;">${slotBtns}${delBtnHtml}</div>
                  </div>
                `;
            }).join("")
            : `<div style="grid-column:1/-1;padding:18px;text-align:center;color:#94a3b8;font-size:10px;">${state.localFilterType === "DUPLICATES" ? ezUi("hub.no_dups_found", "✅ No duplicate files found on disk!") : `${ezUi("hub.no_local_match", "No local files matched filter")} (${state.localFilterType}).`}</div>`;

        const dupSum = state.duplicateSummary || { total_groups: 0, total_duplicate_files: 0, reclaimable_mb: 0 };
        return {
            filtered,
            cardsHtml,
            html: `
              <div style="display:flex;flex-direction:column;gap:6px;flex:1;min-height:0;height:100%;">
                <div style="display:flex;gap:4px;flex-wrap:wrap;justify-content:space-between;flex-shrink:0;">
                  <div style="display:flex;gap:3px;flex-wrap:wrap;">
                    <button data-loc-type="LORA" style="background:${state.localFilterType === "LORA" ? "#eab308" : "#13161f"};color:${state.localFilterType === "LORA" ? "#000" : "#cbd5e1"};border:1px solid #334155;border-radius:3px;padding:3px 7px;font-size:9.5px;font-weight:bold;cursor:pointer;">🧩 LoRAs (${state.localLoras.length})</button>
                    <button data-loc-type="Checkpoint" style="background:${state.localFilterType === "Checkpoint" ? "#eab308" : "#13161f"};color:${state.localFilterType === "Checkpoint" ? "#000" : "#cbd5e1"};border:1px solid #334155;border-radius:3px;padding:3px 7px;font-size:9.5px;font-weight:bold;cursor:pointer;">🏛️ ${ezUi("hub.models_lbl", "Models")} (${state.localModels.length})</button>
                    <button data-loc-type="RESOURCES" style="background:${state.localFilterType === "RESOURCES" ? "#38bdf8" : "#13161f"};color:${state.localFilterType === "RESOURCES" ? "#000" : "#cbd5e1"};border:1px solid #38bdf8;border-radius:3px;padding:3px 7px;font-size:9.5px;font-weight:bold;cursor:pointer;">🧬 ${ezUi("hub.res_lbl", "Resources")}: VAE/CLIP/VLM (${state.localResources.length})</button>
                    <button data-loc-type="DUPLICATES" style="background:${state.localFilterType === "DUPLICATES" ? "#ef4444" : "#13161f"};color:${state.localFilterType === "DUPLICATES" ? "#fff" : (dupItems.length ? "#fca5a5" : "#cbd5e1")};border:1px solid ${dupItems.length ? "#ef4444" : "#334155"};border-radius:3px;padding:3px 7px;font-size:9.5px;font-weight:bold;cursor:pointer;">⚖️ ${ezUi("hub.dups_lbl", "Duplicates")} (${dupItems.length})</button>
                  </div>
                  <div style="display:flex;gap:3px;">
                    <button data-loc-mod="ALL" style="background:${state.localFilterMod === "ALL" ? "#38bdf8" : "#13161f"};color:${state.localFilterMod === "ALL" ? "#000" : "#cbd5e1"};border:1px solid #334155;border-radius:3px;padding:3px 6px;font-size:9px;font-weight:bold;cursor:pointer;">${ezUi("hub.all_pill", "ALL")}</button>
                    <button data-loc-mod="IMAGE" style="background:${state.localFilterMod === "IMAGE" ? "#fbbf24" : "#13161f"};color:${state.localFilterMod === "IMAGE" ? "#000" : "#cbd5e1"};border:1px solid #334155;border-radius:3px;padding:3px 6px;font-size:9px;font-weight:bold;cursor:pointer;">🖼️ IMAGE</button>
                    <button data-loc-mod="VIDEO" style="background:${state.localFilterMod === "VIDEO" ? "#34d399" : "#13161f"};color:${state.localFilterMod === "VIDEO" ? "#000" : "#cbd5e1"};border:1px solid #334155;border-radius:3px;padding:3px 6px;font-size:9px;font-weight:bold;cursor:pointer;">🎬 VIDEO</button>
                    <button data-loc-mod="AUDIO" style="background:${state.localFilterMod === "AUDIO" ? "#e879f9" : "#13161f"};color:${state.localFilterMod === "AUDIO" ? "#000" : "#cbd5e1"};border:1px solid #334155;border-radius:3px;padding:3px 6px;font-size:9px;font-weight:bold;cursor:pointer;">🎹 AUDIO</button>
                  </div>
                </div>
                ${state.localFilterType === "DUPLICATES" && dupSum.total_duplicate_files > 0 ? `
                  <div style="background:#1c1917;border:1px solid #f59e0b;border-radius:4px;padding:4px 7px;font-size:8.5px;color:#fde68a;display:flex;justify-content:space-between;align-items:center;flex-shrink:0;">
                    <span>🧬 <b>${dupSum.total_groups} ${ezUi("hub.dups_lbl", "Duplicates")}</b> (${dupSum.total_duplicate_files} = <b>${dupSum.reclaimable_mb} MB</b>).</span>
                  </div>
                ` : ""}
                <div style="display:flex;gap:4px;flex-shrink:0;">
                  <input type="text" class="ez-loc-search" value="${state.localQuery.replace(/"/g, "&quot;")}" placeholder="${ezTr("hub.local_search_placeholder", "Filter installed files in ComfyUI...")}" style="flex:1;background:#11131a;color:#f8fafc;border:1px solid #334155;border-radius:4px;padding:4px 7px;font-size:10px;" />
                  <button class="ez-loc-rescan" style="background:#1e293b;color:#38bdf8;border:1px solid #334155;border-radius:4px;padding:4px 8px;font-size:9.5px;font-weight:bold;cursor:pointer;">${ezTr("hub.scan_btn", "🔄 Rescan")}</button>
                </div>
                <div class="ez-civ-scroll-grid" style="display:grid;grid-template-columns:repeat(auto-fill,minmax(${cols > 2 ? "220px" : "200px"},1fr));align-content:start;gap:6px;flex:1;min-height:180px;overflow-y:auto;padding:3px;">
                  ${cardsHtml}
                </div>
              </div>
            `
        };
    };

    const bindLocalGridCardButtons = (scopeEl, filtered) => {
        if (!scopeEl) return;
        scopeEl.querySelectorAll("[data-loc-idx]").forEach(btn => {
            btn.onclick = () => {
                const idx = parseInt(btn.getAttribute("data-loc-idx"), 10);
                const slot = btn.getAttribute("data-slot");
                const forceMod = btn.getAttribute("data-force-mod");
                const item = filtered[idx];
                if (item && slot) {
                    const effMod = forceMod || (slot.startsWith("video_") ? "VIDEO" : "IMAGE");
                    assignAssetToSlot(slot, item.name, effMod, [], "", item.optimal_settings || null);
                    state.stackModality = effMod;
                    const arch = getWidgetVal(effMod === "VIDEO" ? "video_architecture" : "image_architecture", effMod === "VIDEO" ? "MiniMax H3" : "KREA2");
                    fetchArchitectureCompanions(arch, effMod, "resolve");
                }
            };
        });
        scopeEl.querySelectorAll("[data-loc-res-idx]").forEach(btn => {
            btn.onclick = () => {
                const idx = parseInt(btn.getAttribute("data-loc-res-idx"), 10);
                const role = btn.getAttribute("data-res-role");
                const mod = btn.getAttribute("data-res-mod") || "IMAGE";
                const item = filtered[idx];
                if (item && role) {
                    const ok = syncResourceToDownstreamGraphNodes(role, item.name, mod);
                    const destLbl = (role === "ACESTEP" || role === "ACESTEP_LORA" || mod === "AUDIO")
                        ? "[12]"
                        : ((role === "SEEDVR2" || role === "RIFE") ? "[08]" : (mod === "VLM" ? "[02]" : (mod === "VIDEO" ? "[05]" : "[03]")));
                    state.statusMsg = ok
                        ? `✅ ${ezUi("hub.linked_to", "Linked")} ${shortLabel(item.name)} -> ${role} (${destLbl})!`
                        : `ℹ️ ${shortLabel(item.name)} (${role}).`;
                    syncAllViews();
                }
            };
        });
        scopeEl.querySelectorAll("[data-loc-del-ask]").forEach(btn => {
            btn.onclick = () => {
                const idx = parseInt(btn.getAttribute("data-loc-del-ask"), 10);
                const item = filtered[idx];
                if (item) {
                    const cat = item.category || (item.asset_type === "LORA" ? "loras" : "diffusion_models");
                    state.pendingDeleteKey = `${cat}:${item.name}`;
                    syncAllViews();
                }
            };
        });
        scopeEl.querySelectorAll("[data-loc-del-cancel]").forEach(btn => {
            btn.onclick = () => {
                state.pendingDeleteKey = "";
                syncAllViews();
            };
        });
        scopeEl.querySelectorAll("[data-loc-del-confirm]").forEach(btn => {
            btn.onclick = () => {
                const idx = parseInt(btn.getAttribute("data-loc-del-confirm"), 10);
                const item = filtered[idx];
                if (item) {
                    const cat = item.category || (item.asset_type === "LORA" ? "loras" : "diffusion_models");
                    deleteLocalAsset(cat, item.name);
                }
            };
        });
    };

    const bindLocalBankEvents = (container, filtered) => {
        container.querySelectorAll("[data-loc-type]").forEach(b => {
            b.onclick = () => {
                state.localFilterType = b.getAttribute("data-loc-type");
                state.pendingDeleteKey = "";
                syncAllViews();
            };
        });
        container.querySelectorAll("[data-loc-mod]").forEach(b => {
            b.onclick = () => {
                state.localFilterMod = b.getAttribute("data-loc-mod");
                state.pendingDeleteKey = "";
                syncAllViews();
            };
        });
        const sIn = container.querySelector(".ez-loc-search");
        if (sIn) {
            sIn.oninput = () => {
                state.localQuery = sIn.value || "";
                const inlineGrid = wrap && wrap.querySelector(".ez-inline-body .ez-civ-scroll-grid");
                if (inlineGrid && state.activeTab === "local") {
                    const bObj = buildLocalBankHtml(2);
                    inlineGrid.innerHTML = bObj.cardsHtml;
                    bindLocalGridCardButtons(inlineGrid, bObj.filtered);
                }
                const modalGrid = modalOverlay && modalOverlay.querySelector(".ez-modal-left .ez-civ-scroll-grid");
                if (modalGrid && (state.activeTab === "local" || state.activeTab === "stack")) {
                    const mObj = buildLocalBankHtml(3);
                    modalGrid.innerHTML = mObj.cardsHtml;
                    bindLocalGridCardButtons(modalGrid, mObj.filtered);
                }
                const otherRoot = container.classList.contains("ez-modal-left") ? wrap : modalOverlay;
                const otherInput = otherRoot ? otherRoot.querySelector(".ez-loc-search") : null;
                if (otherInput && otherInput !== sIn) {
                    otherInput.value = state.localQuery;
                }
            };
        }
        const rescanBtn = container.querySelector(".ez-loc-rescan");
        if (rescanBtn) rescanBtn.onclick = () => fetchLocalCatalog();
        bindLocalGridCardButtons(container, filtered);
    };

    const buildCivitaiWebHtml = (cols = 2) => {
        const isVid = state.civModality === "VIDEO";
        const isAud = state.civModality === "AUDIO";
        const archList = isAud
            ? ["All", "ACE-Step 1.5", "ACE-Step v1", "Audio / Vocal LoRA"]
            : (isVid
                ? ["All", "MiniMax H3", "Wan Video", "LTXV", "Hunyuan Video"]
                : ["All", "KREA2", "Flux.1 D", "Illustrious", "Pony", "SDXL 1.0", "Qwen-Image"]);
        const archBtns = archList.map(a =>
            `<button data-civ-arch="${a}" style="background:${state.civArch === a ? "#eab308" : "#13161f"};color:${state.civArch === a ? "#000" : "#94a3b8"};border:1px solid #334155;border-radius:3px;padding:2px 6px;font-size:8.5px;font-weight:bold;cursor:pointer;">${a}</button>`
        ).join("");
        const sortList = [
            { id: "Most Downloaded", lbl: ezTr("hub.sort.downloads", "🔥 Most Downloaded") },
            { id: "Highest Rated", lbl: ezTr("hub.sort.rated", "⭐ Highest Rated") },
            { id: "Newest", lbl: ezTr("hub.sort.newest", "🆕 Newest") }
        ];
        const sortBtns = sortList.map(s =>
            `<button data-civ-sort="${s.id}" style="background:${state.civSort === s.id ? "#38bdf8" : "#13161f"};color:${state.civSort === s.id ? "#000" : "#94a3b8"};border:1px solid #334155;border-radius:3px;padding:2px 6px;font-size:8.5px;font-weight:bold;cursor:pointer;">${s.lbl}</button>`
        ).join("");
        const domList = [
            { id: "civitai.com", lbl: "💙 .com" },
            { id: "civitai.red", lbl: "❤️ .red (Pro)" },
            { id: "both", lbl: "⚡ Both" }
        ];
        const domBtns = domList.map(d =>
            `<button data-civ-dom="${d.id}" style="background:${state.civDomain === d.id ? "#a855f7" : "#13161f"};color:${state.civDomain === d.id ? "#fff" : "#94a3b8"};border:1px solid #334155;border-radius:3px;padding:2px 6px;font-size:8.5px;font-weight:bold;cursor:pointer;">${d.lbl}</button>`
        ).join("");

        const buildInspectedCivitaiModalHtml = () => {
            const insp = state.civInspectedItem;
            if (!insp) return "";
            const sel = resolveSelectedVersionAndFile(insp);
            if (!sel) return "";
            const itemIsVid = insp.modality === "VIDEO";
            const itemIsAud = insp.modality === "AUDIO";
            const modColor = itemIsAud ? "#e879f9" : (itemIsVid ? "#34d399" : "#fbbf24");
            const authorName = insp.author || insp.creator || "Unknown Creator";
            const verBtns = sel.versions.map((v, vIdx) => {
                const act = vIdx === sel.verIdx;
                const fCnt = Array.isArray(v.files) ? v.files.length : 1;
                return `<button data-civ-insp-ver="${vIdx}" style="background:${act ? modColor : "#13161f"};color:${act ? "#000" : "#e2e8f0"};border:1px solid ${act ? modColor : "#334155"};border-radius:4px;padding:3px 8px;font-size:8.5px;font-weight:bold;cursor:pointer;">📦 ${v.version_name} (${v.base_model || insp.base_model} · ${fCnt})</button>`;
            }).join("");
            const filesRows = sel.files.map((f, fIdx) => {
                const isSel = fIdx === sel.fileIdx;
                const fpBadge = f.fp && f.fp !== "Auto" ? `<span style="background:#0284c7;color:#fff;padding:1px 4px;border-radius:2px;font-size:7.5px;font-weight:bold;">${f.fp}</span>` : "";
                const szVarBadge = f.size_variant && f.size_variant !== "standard" ? `<span style="background:#475569;color:#e2e8f0;padding:1px 4px;border-radius:2px;font-size:7.5px;">${f.size_variant}</span>` : "";
                const fmtBadge = `<span style="background:#1e293b;color:#38bdf8;padding:1px 4px;border-radius:2px;font-size:7.5px;">${f.format || "SafeTensor"}</span>`;
                return `
                  <div style="display:flex;justify-content:space-between;align-items:center;background:${isSel ? "#172033" : "#11131a"};border:1px solid ${isSel ? modColor : "#262b38"};border-radius:4px;padding:4px 7px;gap:6px;flex-wrap:wrap;">
                    <div style="display:flex;align-items:center;gap:5px;min-width:0;flex:1;">
                      <span style="font-size:8.5px;font-weight:bold;color:#f8fafc;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;" title="${f.name}">${f.primary ? "⭐ " : ""}${f.name}</span>
                      ${fpBadge} ${szVarBadge} ${fmtBadge}
                      <span style="font-size:8.5px;color:#facc15;font-weight:bold;">${f.size_label || `${f.size_mb} MB`}</span>
                    </div>
                    <div style="display:flex;gap:4px;flex-shrink:0;">
                      <button data-civ-insp-dl-file="${fIdx}" style="background:#0284c7;color:#fff;border:none;border-radius:3px;padding:2px 7px;font-size:8px;font-weight:bold;cursor:pointer;">${ezTr("hub.dl_only", "⬇️ Download")} (${f.size_label || "File"})</button>
                      <button data-civ-insp-eq-file="${fIdx}" style="background:${modColor};color:#000;border:none;border-radius:3px;padding:2px 7px;font-size:8px;font-weight:bold;cursor:pointer;">${ezTr("hub.send_to_slot", "📤 Send")}</button>
                    </div>
                  </div>
                `;
            }).join("");
            const trigStr = (sel.trigger_words || []).join(", ");
            const descStr = String(sel.ver.description_text || insp.description_text || "—").slice(0, 700);
            const tagsStr = Array.isArray(insp.tags) && insp.tags.length ? insp.tags.slice(0, 10).map(t => `<span style="background:#1e293b;color:#94a3b8;padding:1px 5px;border-radius:3px;font-size:7.5px;">#${t}</span>`).join(" ") : "";
            return `
              <div style="background:#0d1322;border:1.5px solid ${modColor};border-radius:6px;padding:8px;display:flex;flex-direction:column;gap:6px;flex-shrink:0;box-shadow:0 6px 20px rgba(0,0,0,0.6);">
                <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:8px;flex-wrap:wrap;">
                  <div style="display:flex;flex-direction:column;gap:2px;">
                    <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
                      <span style="font-size:10.5px;font-weight:bold;color:#f8fafc;">🔍 ${insp.name}</span>
                      <span style="font-size:8.5px;background:#1e293b;color:#38bdf8;padding:1px 6px;border-radius:3px;font-weight:bold;">👤 Author: ${authorName}</span>
                      <span style="font-size:8px;background:#1e293b;color:${modColor};padding:1px 6px;border-radius:3px;font-weight:bold;">${insp.type} · ${sel.base_model}</span>
                      <span style="font-size:8px;color:#94a3b8;">ID #${insp.id} · 📅 ${sel.ver.created_at || insp.updated_at || ""} · ⬇ ${insp.downloads || 0} · ★ ${Number(insp.rating || 0).toFixed(1)} · ❤️ ${insp.thumbs_up || insp.favorites || 0}</span>
                    </div>
                    ${tagsStr ? `<div style="display:flex;gap:3px;flex-wrap:wrap;margin-top:2px;">${tagsStr}</div>` : ""}
                  </div>
                  <button class="ez-civ-close-inspect" style="background:#dc2626;color:#fff;border:none;border-radius:4px;padding:2px 8px;font-size:8.5px;font-weight:bold;cursor:pointer;">${ezTr("hub.modal.close", "✕ CLOSE")}</button>
                </div>
                <div style="display:flex;flex-direction:column;gap:3px;">
                  <span style="font-size:8.5px;color:#cbd5e1;font-weight:bold;">📚 Versions (${sel.versions.length}):</span>
                  <div style="display:flex;gap:4px;flex-wrap:wrap;">${verBtns}</div>
                </div>
                <div style="display:flex;flex-direction:column;gap:3px;">
                  <span style="font-size:8.5px;color:#facc15;font-weight:bold;">💾 Files & Quantization ("${sel.version_name}"):</span>
                  <div style="display:flex;flex-direction:column;gap:3px;max-height:130px;overflow-y:auto;">${filesRows}</div>
                </div>
                ${trigStr ? `<div style="font-size:8.5px;color:#a7f3d0;background:#064e3b;border:1px solid #059669;border-radius:4px;padding:3px 6px;">🔑 <b>Trigger Words:</b> ${trigStr}</div>` : ""}
                ${sel.optimal_settings ? `
                  <div style="font-size:8px;color:#fde68a;background:#09111e;border:1px solid #0284c7;border-radius:4px;padding:4px 6px;display:flex;flex-direction:column;gap:2px;">
                    <div><b>${ezUi("hub.dyn_opt_hdr", "⚡ OPTIMAL SETTINGS")}:</b> ${sel.optimal_settings.summary_badge || ""}</div>
                    ${sel.optimal_settings.author_summary_line ? `<div style="color:#e2e8f0;">${sel.optimal_settings.author_summary_line}</div>` : ""}
                    ${sel.optimal_settings.quant_tech_note ? `<div style="color:#34d399;">${sel.optimal_settings.quant_tech_note}</div>` : ""}
                  </div>
                ` : ""}
                <div style="font-size:8.5px;color:#cbd5e1;background:#090a0f;border:1px solid #1e293b;border-radius:4px;padding:5px 7px;max-height:85px;overflow-y:auto;white-space:pre-wrap;line-height:1.35;">${descStr.replace(/</g, "&lt;")}</div>
              </div>
            `;
        };

        const cardsHtml = state.civItems.length
            ? state.civItems.map((item, idx) => {
                const sel = resolveSelectedVersionAndFile(item);
                const sample = (Array.isArray(sel.samples) && sel.samples[0]) || (Array.isArray(item.samples) && item.samples[0]) || null;
                const cThumb = sample ? (sample.cached_thumb || sample.cached_file || "") : "";
                const thumbUrl = cThumb
                    ? api.apiURL(`/ez_cinematrix/civitai/thumb?file=${encodeURIComponent(cThumb)}`)
                    : (sample ? sample.url : "");
                const isVidSample = sample && (sample.is_video || sample.media_type === "video");
                const mediaHtml = thumbUrl
                    ? (isVidSample
                        ? `<video src="${thumbUrl}" autoplay loop muted playsinline style="width:100%;aspect-ratio:16/10;min-height:135px;object-fit:cover;background:#000;border-radius:3px;"></video>`
                        : `<img src="${thumbUrl}" style="width:100%;aspect-ratio:16/10;min-height:135px;object-fit:cover;background:#000;border-radius:3px;" />`)
                    : `<div style="width:100%;aspect-ratio:16/10;min-height:135px;background:#090a0f;display:flex;align-items:center;justify-content:center;color:#64748b;font-size:10px;">No Preview</div>`;
                const itemIsVid = item.modality === "VIDEO";
                const itemIsAud = item.modality === "AUDIO";
                const modColor = itemIsAud ? "#e879f9" : (itemIsVid ? "#34d399" : "#fbbf24");
                const opt = sel.optimal_settings || item.optimal_settings || {};
                const optBadge = opt.summary_badge || "";
                const authorName = item.author || item.creator || "Unknown Creator";
                const verCount = Array.isArray(item.versions) ? item.versions.length : (item.version_count || 1);
                const verOptionsHtml = sel.versions.map((v, vIdx) =>
                    `<option value="${vIdx}" ${vIdx === sel.verIdx ? "selected" : ""}>v: ${v.version_name} (${v.base_model || item.base_model})</option>`
                ).join("");
                const fileOptionsHtml = sel.files.map((f, fIdx) =>
                    `<option value="${fIdx}" ${fIdx === sel.fileIdx ? "selected" : ""}>${f.fp && f.fp !== "Auto" ? `[${f.fp}] ` : ""}${f.size_label || `${f.size_mb}MB`} — ${f.name}</option>`
                ).join("");
                const isLoraCard = String(item.type || state.civType).toUpperCase() === "LORA";
                const cardTrueRole = isLoraCard ? "LORA" : (item.resource_role || detectFrontendAssetTrueRole(`${sel.filename} ${item.name}`, item.type));
                const sendSlotsHtml = itemIsAud
                    ? `<button data-civ-equip="${idx}" style="flex:1;background:#e879f9;color:#000;border:none;border-radius:2px;padding:2px 5px;font-size:8px;cursor:pointer;font-weight:bold;" title="Download & send directly to EZ [12] ACE-Step 1.5 Music Studio">🎹 Send to ACE-Step [12]</button>`
                    : (isLoraCard
                        ? (itemIsVid
                            ? `<button data-civ-send="${idx}" data-slot="video_lora_1" style="background:#065f46;color:#fff;border:none;border-radius:2px;padding:2px 4px;font-size:8px;cursor:pointer;font-weight:bold;" title="Send to Video LoRA 1 on [10] & [05]">📤+V1</button>
                               <button data-civ-send="${idx}" data-slot="video_lora_2" style="background:#065f46;color:#fff;border:none;border-radius:2px;padding:2px 4px;font-size:8px;cursor:pointer;font-weight:bold;" title="Send to Video LoRA 2 on [10] & [05]">+V2</button>
                               <button data-civ-send="${idx}" data-slot="video_lora_3" style="background:#065f46;color:#fff;border:none;border-radius:2px;padding:2px 4px;font-size:8px;cursor:pointer;font-weight:bold;" title="Send to Video LoRA 3 on [10] & [05]">+V3</button>
                               <button data-civ-send="${idx}" data-slot="video_lora_4" style="background:#065f46;color:#fff;border:none;border-radius:2px;padding:2px 4px;font-size:8px;cursor:pointer;font-weight:bold;" title="Send to Video LoRA 4 on [10] & [05]">+V4</button>
                               <button data-civ-send="${idx}" data-slot="video_turbo_lora" style="background:#047857;color:#a7f3d0;border:none;border-radius:2px;padding:2px 4px;font-size:8px;cursor:pointer;font-weight:bold;" title="Send to Video Turbo LoRA on [10] & [05]">⚡T</button>`
                            : `<button data-civ-send="${idx}" data-slot="image_style_lora_1" style="background:#92400e;color:#fff;border:none;border-radius:2px;padding:2px 4px;font-size:8px;cursor:pointer;font-weight:bold;" title="Send to Image Style LoRA 1 on [10] & [03]">📤+B1</button>
                               <button data-civ-send="${idx}" data-slot="image_style_lora_2" style="background:#92400e;color:#fff;border:none;border-radius:2px;padding:2px 4px;font-size:8px;cursor:pointer;font-weight:bold;" title="Send to Image Style LoRA 2 on [10] & [03]">+B2</button>
                               <button data-civ-send="${idx}" data-slot="image_style_lora_3" style="background:#92400e;color:#fff;border:none;border-radius:2px;padding:2px 4px;font-size:8px;cursor:pointer;font-weight:bold;" title="Send to Image Style LoRA 3 on [10] & [03]">+B3</button>
                               <button data-civ-send="${idx}" data-slot="image_style_lora_4" style="background:#92400e;color:#fff;border:none;border-radius:2px;padding:2px 4px;font-size:8px;cursor:pointer;font-weight:bold;" title="Send to Image Style LoRA 4 on [10] & [03]">+B4</button>
                               <button data-civ-send="${idx}" data-slot="image_turbo_lora" style="background:#b45309;color:#fde68a;border:none;border-radius:2px;padding:2px 4px;font-size:8px;cursor:pointer;font-weight:bold;" title="Send to Image Turbo LoRA on [10] & [03]">⚡T</button>`)
                        : (cardTrueRole === "VLM" || cardTrueRole === "MMPROJ"
                            ? `<button data-civ-send="${idx}" data-slot="image_unet_name" style="flex:1;background:#a855f7;color:#fff;border:none;border-radius:2px;padding:2px 5px;font-size:8px;cursor:pointer;font-weight:bold;" title="Send Qwen-VL directly to [02] Timeline Compiler">🧠 Send to Qwen3-VL [02]</button>`
                            : (cardTrueRole === "CLIP"
                                ? `<button data-civ-send="${idx}" data-slot="${itemIsVid ? "video_unet_fl2va" : "image_unet_name"}" style="flex:1;background:#38bdf8;color:#000;border:none;border-radius:2px;padding:2px 5px;font-size:8px;cursor:pointer;font-weight:bold;" title="Send Text Encoder (CLIP) to ${itemIsVid ? "[05]" : "[03]"}">🔤 Send to CLIP ${itemIsVid ? "[05]" : "[03]"}</button>`
                                : `<button data-civ-send="${idx}" data-slot="${itemIsVid ? "video_unet_fl2va" : "image_unet_name"}" style="flex:1;background:${modColor};color:#000;border:none;border-radius:2px;padding:2px 5px;font-size:8px;cursor:pointer;font-weight:bold;" title="Send to Model Slot on [10] & ${itemIsVid ? "[05]" : "[03]"}">📤 Send to ${itemIsVid ? "Video Model [05]" : "Image Model [03]"}</button>`)));
                return `
                  <div style="background:#13161f;border:1px solid #262b38;border-radius:5px;padding:5px;display:flex;flex-direction:column;gap:4px;">
                    <div style="position:relative;">
                      ${mediaHtml}
                      <span style="position:absolute;top:3px;left:3px;background:rgba(9,10,15,0.92);color:${modColor};border:1px solid ${modColor};font-size:7.5px;padding:1px 4px;border-radius:2px;font-weight:bold;">${item.modality} // ${sel.base_model}</span>
                      <span style="position:absolute;top:3px;right:3px;background:rgba(9,10,15,0.92);color:#facc15;font-size:7.5px;padding:1px 4px;border-radius:2px;font-weight:bold;">${sel.fp !== "Auto" ? `${sel.fp} · ` : ""}${sel.size_label}</span>
                      <span style="position:absolute;bottom:3px;left:3px;background:rgba(9,10,15,0.92);color:#38bdf8;font-size:7.5px;padding:1px 5px;border-radius:2px;font-weight:bold;">👤 ${authorName}</span>
                      <span style="position:absolute;bottom:3px;right:3px;background:rgba(9,10,15,0.92);color:#cbd5e1;font-size:7.5px;padding:1px 4px;border-radius:2px;">${verCount} ver</span>
                    </div>
                    <div style="font-size:9.5px;font-weight:bold;color:#f8fafc;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;" title="${item.name} (by ${authorName})">${item.name}</div>
                    <div style="display:flex;justify-content:space-between;align-items:center;font-size:8px;color:#94a3b8;">
                      <span style="color:#38bdf8;font-weight:bold;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:58%;" title="Author: ${authorName}">👤 ${authorName}</span>
                      <span>⬇ ${item.downloads || 0} · ★ ${Number(item.rating || 0).toFixed(1)}</span>
                    </div>
                    <div style="display:flex;flex-direction:column;gap:2px;background:#0b0d14;border:1px solid #1e293b;border-radius:4px;padding:3px;">
                      <select data-civ-ver-sel="${idx}" title="Version" style="width:100%;background:#11131a;color:#e2e8f0;border:1px solid #334155;border-radius:3px;padding:2px 4px;font-size:8px;font-family:monospace;">
                        ${verOptionsHtml}
                      </select>
                      <select data-civ-file-sel="${idx}" title="File / Quantization (FP8/FP16/GGUF)" style="width:100%;background:#11131a;color:#facc15;border:1px solid #334155;border-radius:3px;padding:2px 4px;font-size:8px;font-family:monospace;">
                        ${fileOptionsHtml}
                      </select>
                    </div>
                    ${optBadge ? `<div style="font-size:7.5px;color:#38bdf8;background:#0b111e;border:1px solid #1e293b;border-radius:3px;padding:2px 4px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;" title="${optBadge}">${optBadge}</div>` : ""}
                    <div style="display:flex;gap:3px;">
                      <button data-civ-dl="${idx}" style="flex:1;background:#0284c7;color:#fff;border:none;border-radius:3px;padding:3px 4px;font-size:8px;font-weight:bold;cursor:pointer;" title="Download (${sel.filename})">⬇️ DL (${sel.size_label})</button>
                      <button data-civ-inspect="${idx}" style="background:#1e293b;color:#38bdf8;border:1px solid #38bdf8;border-radius:3px;padding:3px 5px;font-size:8px;font-weight:bold;cursor:pointer;" title="Model info, versions & files">🔍 Info</button>
                      <button data-civ-equip="${idx}" style="background:#334155;color:#f8fafc;border:1px solid ${modColor};border-radius:3px;padding:3px 5px;font-size:8px;font-weight:bold;cursor:pointer;" title="Download & send to next slot">📤 Slot</button>
                    </div>
                    <div style="display:flex;gap:2px;flex-wrap:wrap;">${sendSlotsHtml}</div>
                  </div>
                `;
            }).join("")
            : `<div style="grid-column:1/-1;padding:20px;text-align:center;color:#94a3b8;font-size:10px;">Click <b>${ezTr("hub.search_btn", "🔍 SEARCH")}</b> — Civitai Models & LoRAs.</div>`;

        return `
          <div style="display:flex;flex-direction:column;gap:5px;flex:1;min-height:0;height:100%;">
            <div style="display:flex;gap:3px;flex-wrap:wrap;justify-content:space-between;flex-shrink:0;">
              <div style="display:flex;gap:3px;">
                <button data-civ-mod="IMAGE" style="background:${!isVid && !isAud ? "#fbbf24" : "#13161f"};color:${!isVid && !isAud ? "#000" : "#cbd5e1"};border:1px solid #334155;border-radius:3px;padding:3px 7px;font-size:9px;font-weight:bold;cursor:pointer;">🖼️ IMAGE</button>
                <button data-civ-mod="VIDEO" style="background:${isVid ? "#34d399" : "#13161f"};color:${isVid ? "#000" : "#cbd5e1"};border:1px solid #334155;border-radius:3px;padding:3px 7px;font-size:9px;font-weight:bold;cursor:pointer;">🎬 VIDEO</button>
                <button data-civ-mod="AUDIO" style="background:${isAud ? "#e879f9" : "#13161f"};color:${isAud ? "#000" : "#cbd5e1"};border:1px solid #334155;border-radius:3px;padding:3px 7px;font-size:9px;font-weight:bold;cursor:pointer;">🎹 AUDIO</button>
                <button data-civ-type="LORA" style="background:${state.civType === "LORA" ? "#eab308" : "#13161f"};color:${state.civType === "LORA" ? "#000" : "#cbd5e1"};border:1px solid #334155;border-radius:3px;padding:3px 7px;font-size:9px;font-weight:bold;cursor:pointer;">🧩 LoRA</button>
                <button data-civ-type="Checkpoint" style="background:${state.civType === "Checkpoint" ? "#eab308" : "#13161f"};color:${state.civType === "Checkpoint" ? "#000" : "#cbd5e1"};border:1px solid #334155;border-radius:3px;padding:3px 7px;font-size:9px;font-weight:bold;cursor:pointer;">🏛️ Model</button>
              </div>
              <div style="display:flex;gap:3px;">${domBtns}</div>
            </div>
            <div style="display:flex;gap:3px;flex-wrap:wrap;flex-shrink:0;">${archBtns}</div>
            <div style="display:flex;gap:3px;flex-wrap:wrap;justify-content:space-between;flex-shrink:0;">
              <div style="display:flex;gap:3px;">${sortBtns}</div>
              <div style="display:flex;gap:2px;">
                ${["AllTime", "Month", "Week", "Day"].map(p => `<button data-civ-per="${p}" style="background:${state.civPeriod === p ? "#475569" : "#13161f"};color:#e2e8f0;border:1px solid #334155;border-radius:3px;padding:2px 5px;font-size:8px;cursor:pointer;">${p}</button>`).join("")}
              </div>
            </div>
            <div style="display:flex;gap:4px;flex-shrink:0;">
              <input type="text" class="ez-civ-q-in" value="${state.civQuery.replace(/"/g, "&quot;")}" placeholder="${ezTr("hub.search_placeholder", "Search Civitai models & LoRAs...")}" style="flex:1;background:#11131a;color:#f8fafc;border:1px solid #334155;border-radius:4px;padding:4px 7px;font-size:10px;" />
              <button class="ez-civ-go" style="background:#eab308;color:#000;border:none;border-radius:4px;padding:4px 9px;font-size:9.5px;font-weight:bold;cursor:pointer;">${ezTr("hub.search_btn", "🔍 SEARCH")}</button>
              <button class="ez-civ-force" title="Clear 30d cache & refresh" style="background:#10b981;color:#000;border:none;border-radius:4px;padding:4px 7px;font-size:9.5px;font-weight:bold;cursor:pointer;">🔄</button>
            </div>
            ${buildGgufOptInBannerHtml()}
            ${buildInspectedCivitaiModalHtml()}
            <div class="ez-civ-scroll-grid" style="display:grid;grid-template-columns:repeat(auto-fill,minmax(${cols > 2 ? "235px" : "210px"},1fr));align-content:start;gap:6px;flex:1;min-height:180px;overflow-y:auto;padding:3px;">
              ${cardsHtml}
            </div>
          </div>
        `;
    };

    const bindCivitaiWebEvents = (container) => {
        bindGgufOptInBannerEvents(container);
        container.querySelectorAll("[data-civ-mod]").forEach(b => {
            b.onclick = () => {
                state.civModality = b.getAttribute("data-civ-mod");
                state.civArch = state.civModality === "AUDIO" ? "ACE-Step 1.5" : (state.civModality === "VIDEO" ? "MiniMax H3" : "KREA2");
                runCivitaiSearch(false);
            };
        });
        container.querySelectorAll("[data-civ-type]").forEach(b => {
            b.onclick = () => { state.civType = b.getAttribute("data-civ-type"); runCivitaiSearch(false); };
        });
        container.querySelectorAll("[data-civ-arch]").forEach(b => {
            b.onclick = () => { state.civArch = b.getAttribute("data-civ-arch"); runCivitaiSearch(false); };
        });
        container.querySelectorAll("[data-civ-sort]").forEach(b => {
            b.onclick = () => { state.civSort = b.getAttribute("data-civ-sort"); runCivitaiSearch(false); };
        });
        container.querySelectorAll("[data-civ-per]").forEach(b => {
            b.onclick = () => { state.civPeriod = b.getAttribute("data-civ-per"); runCivitaiSearch(false); };
        });
        container.querySelectorAll("[data-civ-dom]").forEach(b => {
            b.onclick = () => { state.civDomain = b.getAttribute("data-civ-dom"); runCivitaiSearch(false); };
        });
        const qIn = container.querySelector(".ez-civ-q-in");
        if (qIn) {
            qIn.onkeydown = (e) => {
                if (e.key === "Enter") { state.civQuery = qIn.value || ""; runCivitaiSearch(false); }
            };
        }
        const goBtn = container.querySelector(".ez-civ-go");
        if (goBtn) goBtn.onclick = () => { if (qIn) state.civQuery = qIn.value || ""; runCivitaiSearch(false); };
        const forceBtn = container.querySelector(".ez-civ-force");
        if (forceBtn) forceBtn.onclick = () => { if (qIn) state.civQuery = qIn.value || ""; runCivitaiSearch(true); };

        container.querySelectorAll("[data-civ-ver-sel]").forEach(selEl => {
            selEl.onchange = () => {
                const idx = parseInt(selEl.getAttribute("data-civ-ver-sel"), 10);
                const item = state.civItems[idx];
                if (item) {
                    item._selectedVerIdx = parseInt(selEl.value, 10) || 0;
                    if (Array.isArray(item.versions) && item.versions[item._selectedVerIdx]) {
                        item.versions[item._selectedVerIdx]._selectedFileIdx = 0;
                    }
                    syncAllViews();
                }
            };
        });
        container.querySelectorAll("[data-civ-file-sel]").forEach(selEl => {
            selEl.onchange = () => {
                const idx = parseInt(selEl.getAttribute("data-civ-file-sel"), 10);
                const item = state.civItems[idx];
                if (item) {
                    const vIdx = item._selectedVerIdx || 0;
                    if (Array.isArray(item.versions) && item.versions[vIdx]) {
                        item.versions[vIdx]._selectedFileIdx = parseInt(selEl.value, 10) || 0;
                    }
                    syncAllViews();
                }
            };
        });
        container.querySelectorAll("[data-civ-inspect]").forEach(btn => {
            btn.onclick = () => {
                const item = state.civItems[parseInt(btn.getAttribute("data-civ-inspect"), 10)];
                if (item) inspectCivitaiModelDetails(item);
            };
        });
        const closeInspBtn = container.querySelector(".ez-civ-close-inspect");
        if (closeInspBtn) {
            closeInspBtn.onclick = () => {
                state.civInspectedItem = null;
                syncAllViews();
            };
        }
        container.querySelectorAll("[data-civ-insp-ver]").forEach(btn => {
            btn.onclick = () => {
                if (state.civInspectedItem) {
                    state.civInspectedItem._selectedVerIdx = parseInt(btn.getAttribute("data-civ-insp-ver"), 10) || 0;
                    syncAllViews();
                }
            };
        });
        container.querySelectorAll("[data-civ-insp-dl-file]").forEach(btn => {
            btn.onclick = () => {
                if (state.civInspectedItem) {
                    const fIdx = parseInt(btn.getAttribute("data-civ-insp-dl-file"), 10) || 0;
                    const vIdx = state.civInspectedItem._selectedVerIdx || 0;
                    downloadOnlyCivitaiItem(state.civInspectedItem, vIdx, fIdx, false);
                }
            };
        });
        container.querySelectorAll("[data-civ-insp-eq-file]").forEach(btn => {
            btn.onclick = () => {
                if (state.civInspectedItem) {
                    const fIdx = parseInt(btn.getAttribute("data-civ-insp-eq-file"), 10) || 0;
                    const vIdx = state.civInspectedItem._selectedVerIdx || 0;
                    sendCivitaiItemToSlot(state.civInspectedItem, "", vIdx, fIdx);
                }
            };
        });

        container.querySelectorAll("[data-civ-dl]").forEach(btn => {
            btn.onclick = () => {
                const item = state.civItems[parseInt(btn.getAttribute("data-civ-dl"), 10)];
                if (item) downloadOnlyCivitaiItem(item);
            };
        });
        container.querySelectorAll("[data-civ-equip]").forEach(btn => {
            btn.onclick = () => {
                const item = state.civItems[parseInt(btn.getAttribute("data-civ-equip"), 10)];
                if (item) sendCivitaiItemToSlot(item, "");
            };
        });
        container.querySelectorAll("[data-civ-send]").forEach(btn => {
            btn.onclick = () => {
                const item = state.civItems[parseInt(btn.getAttribute("data-civ-send"), 10)];
                const slot = btn.getAttribute("data-slot") || "";
                if (item && slot) sendCivitaiItemToSlot(item, slot);
            };
        });
    };

    const formatEtaString = (sec) => {
        const s = Math.max(0, Math.round(Number(sec) || 0));
        if (s <= 0) return "0s";
        const m = Math.floor(s / 60);
        const rem = s % 60;
        return m > 0 ? `${m}m ${rem}s` : `${rem}s`;
    };

    const buildDownloadsHtml = () => {
        const sum = state.downloadsSummary || {};
        const items = Array.isArray(state.downloadsQueue) ? state.downloadsQueue : [];
        const overallPct = Number(sum.overall_percent || 0).toFixed(1);
        const dlMb = Number(sum.downloaded_mb ?? sum.total_downloaded_mb ?? 0).toFixed(2);
        const totMb = Number(sum.total_mb ?? sum.total_size_mb ?? 0).toFixed(2);
        const spd = Number(sum.total_speed_mbps || 0).toFixed(2);
        const etaStr = formatEtaString(sum.total_eta_sec || 0);
        const totFilesCount = sum.total_files ?? sum.total_count ?? items.length;

        const rowsHtml = items.length
            ? items.map((d, idx) => {
                const pct = Math.min(100, Math.max(0, Number(d.percent || 0)));
                const isDone = d.status === "completed";
                const isCancelled = d.status === "cancelled";
                const isErr = d.status === "error" || d.status === "failed";
                const isDownloading = d.status === "downloading" || d.status === "started";
                const modUpDl = String(d.modality || "").toUpperCase();
                const isVid = modUpDl === "VIDEO";
                const isAud = modUpDl === "AUDIO";
                const isLora = String(d.asset_type || "LORA").toUpperCase() === "LORA";
                const barColor = isCancelled ? "#f59e0b" : (isErr ? "#ef4444" : (isDone ? "#10b981" : "#38bdf8"));
                const dlKey = String(d.dl_id || d.id || `dl_${d.filename || idx}`);
                const statusBadge = isCancelled
                    ? `<span style="color:#fbbf24;font-weight:bold;">🛑 ${ezUi("hub.dl_cancelled", "CANCELLED (.part deleted)")}</span>`
                    : (isErr
                        ? `<span style="color:#f87171;font-weight:bold;">❌ FAILED</span>`
                        : (isDone
                            ? `<span style="color:#34d399;font-weight:bold;">✅ COMPLETED (100%)</span>`
                            : `<span style="color:#38bdf8;font-weight:bold;">⬇️ DOWNLOADING (${pct.toFixed(1)}%)</span>`));
                const cancelBtn = isDownloading
                    ? `<button data-dl-cancel="${dlKey.replace(/"/g, "&quot;")}" data-dl-fname="${String(d.filename || "").replace(/"/g, "&quot;")}" style="background:#dc2626;color:#fff;border:1px solid #f87171;border-radius:3px;padding:2px 7px;font-size:8px;cursor:pointer;font-weight:bold;" title="${ezUi("hub.cancel_dl_btn", "Cancel & Delete .part")}">🛑 ${ezUi("hub.cancel_dl_btn", "Cancel & Delete .part")}</button>`
                    : "";
                const sendBtns = isDone
                    ? (isAud
                        ? (isLora
                            ? `<button data-dl-send="${idx}" data-slot="__ACESTEP_12__" style="background:#e879f9;color:#000;border:none;border-radius:3px;padding:2px 6px;font-size:8px;cursor:pointer;font-weight:bold;">🎹 [12] ACE</button>
                               <button data-dl-send="${idx}" data-slot="video_lora_1" style="background:#065f46;color:#fff;border:none;border-radius:3px;padding:2px 5px;font-size:8px;cursor:pointer;font-weight:bold;">+V1</button>
                               <button data-dl-send="${idx}" data-slot="video_lora_2" style="background:#065f46;color:#fff;border:none;border-radius:3px;padding:2px 5px;font-size:8px;cursor:pointer;font-weight:bold;">+V2</button>
                               <button data-dl-send="${idx}" data-slot="video_lora_3" style="background:#065f46;color:#fff;border:none;border-radius:3px;padding:2px 5px;font-size:8px;cursor:pointer;font-weight:bold;">+V3</button>
                               <button data-dl-send="${idx}" data-slot="video_lora_4" style="background:#065f46;color:#fff;border:none;border-radius:3px;padding:2px 5px;font-size:8px;cursor:pointer;font-weight:bold;">+V4</button>`
                            : `<button data-dl-send="${idx}" data-slot="__ACESTEP_12__" style="background:#e879f9;color:#000;border:none;border-radius:3px;padding:2px 6px;font-size:8.5px;cursor:pointer;font-weight:bold;">🎹 Send to [12] ACE-Step Model</button>`)
                        : (isLora
                            ? (isVid
                                ? `<button data-dl-send="${idx}" data-slot="video_lora_1" style="background:#065f46;color:#fff;border:none;border-radius:3px;padding:2px 5px;font-size:8px;cursor:pointer;font-weight:bold;">📤+V1</button>
                                   <button data-dl-send="${idx}" data-slot="video_lora_2" style="background:#065f46;color:#fff;border:none;border-radius:3px;padding:2px 5px;font-size:8px;cursor:pointer;font-weight:bold;">+V2</button>
                                   <button data-dl-send="${idx}" data-slot="video_lora_3" style="background:#065f46;color:#fff;border:none;border-radius:3px;padding:2px 5px;font-size:8px;cursor:pointer;font-weight:bold;">+V3</button>
                                   <button data-dl-send="${idx}" data-slot="video_lora_4" style="background:#065f46;color:#fff;border:none;border-radius:3px;padding:2px 5px;font-size:8px;cursor:pointer;font-weight:bold;">+V4</button>
                                   <button data-dl-send="${idx}" data-slot="video_turbo_lora" style="background:#047857;color:#a7f3d0;border:none;border-radius:3px;padding:2px 5px;font-size:8px;cursor:pointer;font-weight:bold;">⚡T</button>`
                                : `<button data-dl-send="${idx}" data-slot="image_style_lora_1" style="background:#92400e;color:#fff;border:none;border-radius:3px;padding:2px 5px;font-size:8px;cursor:pointer;font-weight:bold;">📤+B1</button>
                                   <button data-dl-send="${idx}" data-slot="image_style_lora_2" style="background:#92400e;color:#fff;border:none;border-radius:3px;padding:2px 5px;font-size:8px;cursor:pointer;font-weight:bold;">+B2</button>
                                   <button data-dl-send="${idx}" data-slot="image_style_lora_3" style="background:#92400e;color:#fff;border:none;border-radius:3px;padding:2px 5px;font-size:8px;cursor:pointer;font-weight:bold;">+B3</button>
                                   <button data-dl-send="${idx}" data-slot="image_style_lora_4" style="background:#92400e;color:#fff;border:none;border-radius:3px;padding:2px 5px;font-size:8px;cursor:pointer;font-weight:bold;">+B4</button>
                                   <button data-dl-send="${idx}" data-slot="image_turbo_lora" style="background:#b45309;color:#fde68a;border:none;border-radius:3px;padding:2px 5px;font-size:8px;cursor:pointer;font-weight:bold;">⚡T</button>`)
                            : `<button data-dl-send="${idx}" data-slot="${isVid ? "video_unet_fl2va" : "image_unet_name"}" style="background:#eab308;color:#000;border:none;border-radius:3px;padding:2px 6px;font-size:8.5px;cursor:pointer;font-weight:bold;">📤 Send to ${isVid ? "[05] Video Model" : "[03] Image Model"}</button>`))
                    : "";
                return `
                  <div style="background:#13161f;border:1px solid ${barColor};border-radius:5px;padding:7px;display:flex;flex-direction:column;gap:5px;">
                    <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;">
                      <span style="font-size:9.5px;font-weight:bold;color:#f8fafc;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;" title="${d.filename}">${d.filename}</span>
                      <div style="display:flex;align-items:center;gap:5px;flex-shrink:0;">
                        ${statusBadge}
                        ${cancelBtn}
                      </div>
                    </div>
                    <div style="width:100%;height:7px;background:#090a0f;border-radius:4px;overflow:hidden;border:1px solid #1e293b;">
                      <div style="width:${pct.toFixed(1)}%;height:100%;background:${barColor};transition:width 0.25s;"></div>
                    </div>
                    <div style="display:flex;justify-content:space-between;align-items:center;font-size:8.5px;color:#cbd5e1;flex-wrap:wrap;gap:4px;">
                      <span>📦 <b>${Number(d.downloaded_mb || 0).toFixed(2)} MB</b> / ${Number(d.total_mb || 0).toFixed(2)} MB (<b>${pct.toFixed(1)}%</b>)</span>
                      <span>⚡ Speed: <b style="color:#facc15;">${Number(d.speed_mbps || 0).toFixed(2)} MB/s</b> | ⏱️ ETA: <b style="color:#38bdf8;">${formatEtaString(d.eta_sec || 0)}</b></span>
                    </div>
                    ${d.error ? `<div style="font-size:8.5px;color:#fca5a5;">${d.error}</div>` : ""}
                    ${sendBtns ? `<div style="display:flex;gap:3px;align-items:center;justify-content:flex-end;">${sendBtns}</div>` : ""}
                  </div>
                `;
            }).join("")
            : `<div style="padding:20px;text-align:center;color:#94a3b8;font-size:10px;">No downloads in queue yet. Click <b>⬇️ DL</b> on any Civitai asset or missing VAE/CLIP to track real-time progress, speed (MB/s), and ETA here.</div>`;

        return `
          <div style="display:flex;flex-direction:column;gap:6px;flex:1;min-height:0;height:100%;">
            <div style="background:#11131a;border:1px solid #38bdf8;border-radius:6px;padding:7px 9px;display:flex;flex-direction:column;gap:4px;flex-shrink:0;">
              <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:4px;">
                <span style="font-size:10px;font-weight:bold;color:#38bdf8;">⬇️ DOWNLOAD MANAGER // QUEUE TELEMETRY</span>
                <div style="display:flex;gap:4px;flex-wrap:wrap;">
                  ${(sum.active_count || 0) > 0 ? `<button class="ez-dl-cancel-all" style="background:#dc2626;color:#fff;border:1px solid #f87171;border-radius:3px;padding:2px 7px;font-size:8.5px;font-weight:bold;cursor:pointer;" title="Stop All">🛑 Stop All (${sum.active_count}) & Delete .part</button>` : ""}
                  <button class="ez-dl-refresh" style="background:#1e293b;color:#38bdf8;border:1px solid #334155;border-radius:3px;padding:2px 7px;font-size:8.5px;font-weight:bold;cursor:pointer;">🔄 Refresh</button>
                  <button class="ez-dl-clear" style="background:#334155;color:#e2e8f0;border:none;border-radius:3px;padding:2px 7px;font-size:8.5px;font-weight:bold;cursor:pointer;">🧹 Clear Finished</button>
                </div>
              </div>
              <div style="width:100%;height:8px;background:#090a0f;border-radius:4px;overflow:hidden;border:1px solid #1e293b;">
                <div style="width:${Math.min(100, Number(overallPct))}%;height:100%;background:linear-gradient(90deg,#0284c7,#34d399);transition:width 0.25s;"></div>
              </div>
              <div style="display:flex;justify-content:space-between;font-size:9px;color:#e2e8f0;flex-wrap:wrap;gap:6px;">
                <span>📊 Files: <b>${sum.completed_count || 0}/${totFilesCount}</b> (${sum.active_count || 0} active)</span>
                <span>💾 Total: <b>${dlMb} MB / ${totMb} MB (${overallPct}%)</b></span>
                <span>⚡ Speed: <b style="color:#facc15;">${spd} MB/s</b></span>
                <span>⏱️ Total ETA: <b style="color:#34d399;">${etaStr}</b></span>
              </div>
            </div>
            <div style="display:flex;flex-direction:column;gap:5px;flex:1;min-height:160px;overflow-y:auto;padding-right:2px;">
              ${rowsHtml}
            </div>
          </div>
        `;
    };

    const bindDownloadsEvents = (container) => {
        const refBtn = container.querySelector(".ez-dl-refresh");
        if (refBtn) refBtn.onclick = () => pollDownloadsStatus();
        const clrBtn = container.querySelector(".ez-dl-clear");
        if (clrBtn) {
            clrBtn.onclick = async () => {
                await api.fetchApi("/ez_cinematrix/civitai/downloads_status", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ action: "clear_completed" })
                });
                pollDownloadsStatus();
            };
        }
        const cancelAllBtn = container.querySelector(".ez-dl-cancel-all");
        if (cancelAllBtn) {
            cancelAllBtn.onclick = async () => {
                state.statusMsg = `🛑 ${ezUi("hub.dl_cancelled", "Cancelling downloads & deleting .part files...")}`;
                syncAllViews();
                await api.fetchApi("/ez_cinematrix/civitai/downloads_status", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ action: "cancel", cancel_all: true })
                });
                await pollDownloadsStatus();
                await fetchLocalCatalog();
                state.statusMsg = `🛑 ${ezUi("hub.dl_cancelled", "CANCELLED (.part deleted)")}`;
                syncAllViews();
            };
        }
        container.querySelectorAll("[data-dl-cancel]").forEach(btn => {
            btn.onclick = async () => {
                const dlId = btn.getAttribute("data-dl-cancel") || "";
                const fn = btn.getAttribute("data-dl-fname") || "";
                state.statusMsg = `🛑 ${ezUi("hub.dl_cancelled", "Cancelling")}: ${fn || dlId}...`;
                syncAllViews();
                await api.fetchApi("/ez_cinematrix/civitai/downloads_status", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ action: "cancel", dl_id: dlId, filename: fn })
                });
                await pollDownloadsStatus();
                await fetchLocalCatalog();
                state.statusMsg = `🛑 ${ezUi("hub.dl_cancelled", "CANCELLED (.part deleted)")}: ${fn || dlId}`;
                syncAllViews();
            };
        });
        container.querySelectorAll("[data-dl-send]").forEach(btn => {
            btn.onclick = () => {
                const idx = parseInt(btn.getAttribute("data-dl-send"), 10);
                const slot = btn.getAttribute("data-slot");
                const dItem = state.downloadsQueue[idx];
                if (dItem && dItem.filename && slot) {
                    if (slot === "__ACESTEP_12__") {
                        const isLoraDl = String(dItem.asset_type || "").toUpperCase() === "LORA";
                        const ok12 = assignAcestepToSunoStudio(isLoraDl ? "LORA" : "CHECKPOINT", dItem.filename);
                        state.statusMsg = ok12
                            ? `🎹 Sent ${shortLabel(dItem.filename)} -> [12] ACE-Step 1.5 ${isLoraDl ? "LoRA" : "Model"}!`
                            : `🎹 ${shortLabel(dItem.filename)} is ready for [12] ACE-Step 1.5 Music Studio.`;
                        syncAllViews();
                    } else {
                        const effModDl = slot.startsWith("video_") ? "VIDEO" : (dItem.modality || "IMAGE");
                        assignAssetToSlot(slot, dItem.filename, effModDl, [], "", null);
                    }
                }
            };
        });
    };

    const buildRecipesHtml = (cols = 2) => {
        const cards = state.recipes.length
            ? state.recipes.map((r, idx) => {
                const tUrl = r.thumbnail_url
                    ? (r.thumbnail_url.startsWith("/") ? api.apiURL(r.thumbnail_url) : api.apiURL(`/ez_cinematrix/civitai/thumb?file=${encodeURIComponent(r.thumbnail_url)}`))
                    : "";
                return `
                  <div style="background:#13161f;border:1px solid #334155;border-radius:5px;padding:6px;display:flex;flex-direction:column;gap:4px;">
                    ${tUrl ? `<img src="${tUrl}" style="width:100%;aspect-ratio:16/10;min-height:110px;object-fit:cover;border-radius:3px;background:#000;" />` : ""}
                    <div style="font-size:10px;font-weight:bold;color:#facc15;">${r.name}</div>
                    <div style="font-size:8.5px;color:#94a3b8;">🖼️ ${shortLabel(r.image_unet_name || r.model_name)} | 🎬 ${shortLabel(r.video_unet_fl2va || "None")}</div>
                    <div style="display:flex;gap:3px;">
                      <button data-rec-load="${idx}" style="flex:1;background:#10b981;color:#000;border:none;border-radius:3px;padding:3px;font-size:9px;font-weight:bold;cursor:pointer;">⚡ Load Recipe</button>
                      <button data-rec-del="${r.id}" style="background:#7f1d1d;color:#fecaca;border:none;border-radius:3px;padding:3px 6px;font-size:9px;cursor:pointer;">🗑️</button>
                    </div>
                  </div>
                `;
            }).join("")
            : `<div style="grid-column:1/-1;padding:16px;text-align:center;color:#94a3b8;font-size:10px;">No saved Recipes yet. Configure your rig and click <b>💾 Save Rig</b>!</div>`;

        return `
          <div style="display:flex;flex-direction:column;gap:6px;flex:1;min-height:0;height:100%;">
            <div style="display:flex;gap:4px;flex-shrink:0;">
              <input type="text" class="ez-rec-new-name" placeholder="Name current Image+Video Rig..." style="flex:1;background:#11131a;color:#f8fafc;border:1px solid #334155;border-radius:4px;padding:4px 7px;font-size:10px;" />
              <button class="ez-rec-save-now" style="background:#a855f7;color:#fff;border:none;border-radius:4px;padding:4px 9px;font-size:9.5px;font-weight:bold;cursor:pointer;">💾 Save Rig</button>
            </div>
            <div class="ez-civ-scroll-grid" style="display:grid;grid-template-columns:repeat(auto-fill,minmax(${cols > 2 ? "220px" : "200px"},1fr));align-content:start;gap:6px;flex:1;min-height:180px;overflow-y:auto;">
              ${cards}
            </div>
          </div>
        `;
    };

    const bindRecipesEvents = (container) => {
        const nameIn = container.querySelector(".ez-rec-new-name");
        const saveBtn = container.querySelector(".ez-rec-save-now");
        if (saveBtn) saveBtn.onclick = () => saveCurrentRecipe(nameIn ? nameIn.value : "");
        container.querySelectorAll("[data-rec-load]").forEach(btn => {
            btn.onclick = () => applySavedRecipe(state.recipes[parseInt(btn.getAttribute("data-rec-load"), 10)]);
        });
        container.querySelectorAll("[data-rec-del]").forEach(btn => {
            btn.onclick = async () => {
                const id = btn.getAttribute("data-rec-del");
                await api.fetchApi("/ez_cinematrix/civitai/recipes", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ action: "delete", id })
                });
                fetchStatusAndRecipes();
            };
        });
    };

    const assignVlmToTimelineCompiler = (vlmValue) => {
        if (!vlmValue || !app || !app.graph || !Array.isArray(app.graph._nodes)) return false;
        const cleanVal = String(vlmValue).replace(/\//g, "\\");
        let applied = false;
        withEzCivitaiHubPushLock(() => {
            for (const gn of app.graph._nodes) {
                if (!gn || detectEzNodeEdition(gn) !== detectEzNodeEdition(node)) continue;
                const ct = stripEzEditionSuffix(String(gn && (gn.comfyClass || gn.type || "")));
                if ((ct === "EZCinematrixQwen3VLTimelineCompiler" || ct === "EZCinematrixQwenVLTimelineCompiler" || ct.includes("02_Cinematrix")) && Array.isArray(gn.widgets)) {
                    const wVlm = gn.widgets.find(w => w && w.name === "vlm_model_name");
                    if (wVlm) {
                        if (wVlm.options && Array.isArray(wVlm.options.values) && !wVlm.options.values.includes(cleanVal)) {
                            wVlm.options.values.push(cleanVal);
                        }
                        wVlm.value = cleanVal;
                        state.liveGraphVlmName = cleanVal;
                        if (typeof wVlm.callback === "function") {
                            try { wVlm.callback(cleanVal); } catch (e) {}
                        }
                        gn.properties = gn.properties || {};
                        gn.properties._ez_widget_map = gn.properties._ez_widget_map || {};
                        gn.properties._ez_widget_map.vlm_model_name = cleanVal;
                        applied = true;
                    }
                }
            }
        });
        if (applied && app.graph) app.graph.setDirtyCanvas(true, true);
        return applied;
    };

    const runHuggingFaceSearch = async () => {
        state.statusMsg = "⏳ Searching HuggingFace Hub models & GGUFs...";
        syncAllViews();
        try {
            const r = await api.fetchApi("/ez_cinematrix/civitai/hf_search", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    action: "search",
                    query: state.hfQuery,
                    category: state.hfCategory,
                    limit: 16
                })
            });
            const d = await r.json();
            if (d) {
                state.hfItems = Array.isArray(d.items) ? d.items : [];
                if (Array.isArray(d.curated)) state.hfCurated = d.curated;
                state.statusMsg = d.notice || `🤗 Found ${state.hfItems.length} HuggingFace repositories.`;
            }
        } catch (e) {
            state.statusMsg = `HuggingFace search error: ${String(e)}`;
        }
        syncAllViews();
    };

    const inspectHuggingFaceRepo = async (repoId, recTarget = "") => {
        if (!repoId) return;
        state.hfInspectedRepo = repoId;
        state.hfInspectedFiles = [];
        if (recTarget) state.hfTargetFolder = recTarget;
        state.statusMsg = `🔍 Inspecting files in ${repoId}...`;
        syncAllViews();
        try {
            const r = await api.fetchApi("/ez_cinematrix/civitai/hf_search", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ action: "inspect", repo_id: repoId })
            });
            const d = await r.json();
            if (d && d.status === "ok") {
                state.hfInspectedRepo = d.repo_id || repoId;
                state.hfInspectedFiles = Array.isArray(d.files) ? d.files : [];
                state.statusMsg = `📂 Found ${state.hfInspectedFiles.length} downloadable weight options in ${state.hfInspectedRepo}.`;
            } else {
                state.statusMsg = `⚠️ ${(d && d.message) || "Could not inspect repository."}`;
            }
        } catch (e) {
            state.statusMsg = `⚠️ Inspect error: ${String(e)}`;
        }
        syncAllViews();
    };

    const DEFAULT_CURATED_HF_PRESETS = [
        {
            repo_id: "Comfy-Org/ace_step_1.5_ComfyUI_files",
            title: "ACE-Step 1.5 Turbo All-In-One (48 kHz Music & Vocal Studio — Recommended 16 GB VRAM)",
            category: "ACESTEP",
            target_folder: "checkpoints",
            recommended_file: "checkpoints/ace_step_1.5_turbo_aio.safetensors",
            size_gb: 9.2,
            is_gguf: false,
            note: "Official ComfyUI ACE-Step 1.5 Turbo AIO checkpoint (8 steps @ CFG 1.0, 48 kHz stereo + LoRA support) for EZ [12] Suno & ACE-Step Studio."
        },
        {
            repo_id: "Comfy-Org/ace_step_1.5_ComfyUI_files",
            title: "ACE-Step 1.5 Turbo Split Bundle (UNet + Qwen 0.6B/1.7B CLIPs + ACE 1.5 VAE)",
            category: "ACESTEP",
            target_folder: "diffusion_models",
            recommended_file: "split_files/diffusion_models/acestep_v1.5_turbo.safetensors",
            size_gb: 4.8,
            is_gguf: false,
            note: "Modular Split ACE-Step 1.5 Turbo UNet — automatically fetches qwen_0.6b_ace15, qwen_1.7b_ace15 & ace_1.5_vae.safetensors for EZ [12]."
        },
        {
            repo_id: "Comfy-Org/ACE-Step_ComfyUI_repackaged",
            title: "ACE-Step v1 3.5B Legacy All-In-One (44.1 kHz Music Checkpoint)",
            category: "ACESTEP",
            target_folder: "checkpoints",
            recommended_file: "all_in_one/ace_step_v1_3.5b.safetensors",
            size_gb: 7.2,
            is_gguf: false,
            note: "Legacy ComfyUI ACE-Step v1 3.5B AIO checkpoint (28 steps @ CFG 4.0, 44.1 kHz) for EZ [12]."
        },
        {
            repo_id: "numz/SeedVR2_comfyUI",
            title: "SeedVR2 3B Diffusion Video Upscaler (FP8 Safetensors — Optimal 16 GB VRAM)",
            category: "SEEDVR2",
            target_folder: "SEEDVR2",
            recommended_file: "seedvr2_ema_3b_fp8_e4m3fn.safetensors",
            size_gb: 3.4,
            is_gguf: false,
            note: "True SeedVR2 temporal video upscaler (Safetensors FP8 + auto-fetches ema_vae_fp16.safetensors) for EZ [08] Cinema Vault."
        },
        {
            repo_id: "numz/SeedVR2_comfyUI",
            title: "SeedVR2 7B Sharp Video Upscaler (FP8 Safetensors — Optimal >=24 GB VRAM)",
            category: "SEEDVR2",
            target_folder: "SEEDVR2",
            recommended_file: "seedvr2_ema_7b_fp8_e4m3fn.safetensors",
            size_gb: 7.5,
            is_gguf: false,
            note: "SeedVR2 7B DiT (Safetensors FP8 + auto-fetches ema_vae_fp16.safetensors) for 24–80 GB VRAM or block-swap in EZ [08]."
        },
        {
            repo_id: "numz/SeedVR2_comfyUI",
            title: "SeedVR2 3D Causal Video VAE (FP16 Safetensors — Companion)",
            category: "SEEDVR2",
            target_folder: "SEEDVR2",
            recommended_file: "ema_vae_fp16.safetensors",
            size_gb: 0.5,
            is_gguf: false,
            note: "3D Causal Video VAE for SeedVR2 in models/SEEDVR2 (also fetched automatically when downloading a SeedVR2 DiT)."
        },
        {
            repo_id: "AlexWortega/RIFE",
            title: "RIFE v4.9 Optical Flow Frame Interpolation (rife49.pth -> models/rife)",
            category: "RIFE",
            target_folder: "rife",
            recommended_file: "rife49.pth",
            size_gb: 0.09,
            is_gguf: false,
            note: "True IFNet HDv3 RIFE v4.9 optical flow for [SCENE CUT]-safe 24 -> 48 fps interpolation in EZ [08] Cinema Vault."
        },
        {
            repo_id: "huihui-ai/Huihui-Qwen3-VL-4B-Instruct-abliterated",
            title: "Huihui Qwen3-VL 4B Instruct Abliterated (Native Safetensors Repo)",
            category: "VLM_REPO",
            target_folder: "LLM/Qwen-VL",
            recommended_file: "__FULL_HF_REPO__",
            size_gb: 8.4,
            is_gguf: false,
            note: "Fastest native BF16/SDPA Safetensors Vision-Language Compiler for 16 GB VRAM in EZ [02]."
        },
        {
            repo_id: "huihui-ai/Huihui-Qwen3-VL-8B-Instruct-abliterated",
            title: "Huihui Qwen3-VL 8B Instruct Abliterated (Native Safetensors + EZ Q8 Cache)",
            category: "VLM_REPO",
            target_folder: "LLM/Qwen-VL",
            recommended_file: "__FULL_HF_REPO__",
            size_gb: 16.5,
            is_gguf: false,
            note: "Full 8B Safetensors Vision-Language Repo (auto-caches Q8 Safetensors + SDPA on 16 GB VRAM)."
        },
        {
            repo_id: "mradermacher/Huihui-Qwen3-VL-8B-Instruct-abliterated-GGUF",
            title: "Huihui Qwen3-VL 8B Instruct Abliterated (Q8_0 GGUF — Opt-In)",
            category: "VLM_GGUF",
            target_folder: "LLM/Qwen-VL",
            recommended_file: "Huihui-Qwen3-VL-8B-Instruct-abliterated.Q8_0.gguf",
            size_gb: 8.7,
            is_gguf: true,
            note: "Legacy GGUF Q8_0 fallback with mmproj (Safetensors always prioritized; GGUF requires explicit opt-in)."
        }
    ];

    const getFilteredCuratedHfList = () => {
        const rawList = (Array.isArray(state.hfCurated) && state.hfCurated.length) ? state.hfCurated : DEFAULT_CURATED_HF_PRESETS;
        const cat = String(state.hfCategory || "ALL").toUpperCase();
        if (!cat || cat === "ALL") return rawList;
        return rawList.filter(c => String(c.category || "").toUpperCase() === cat);
    };

    const triggerHuggingFaceDownload = async (repoId, filename, targetFolder, autoAssignVlm = true, allowExplicitGguf = false) => {
        const tf = targetFolder || state.hfTargetFolder || "LLM/Qwen-VL";
        const fnStr = String(filename || "__FULL_HF_REPO__");
        if (/\.gguf$/i.test(fnStr) && !allowExplicitGguf) {
            state.pendingGgufConfirm = {
                source: "hf",
                filename: fnStr,
                message: ezUi("hub.gguf_req_msg", "Safetensors is always prioritized over GGUF. Confirm explicit opt-in to download this GGUF file from HuggingFace."),
                retryFn: () => triggerHuggingFaceDownload(repoId, fnStr, tf, autoAssignVlm, true)
            };
            state.statusMsg = `${ezUi("hub.gguf_req_title", "⚠️ EXPLICIT OPT-IN REQUIRED FOR GGUF:")} ${fnStr}`;
            syncAllViews();
            return;
        }
        state.pendingGgufConfirm = null;
        state.statusMsg = `⬇️ ${ezUi("hub.downloading", "Downloading")} (${repoId}) -> models/${tf}...`;
        ensureDownloadPolling(true);
        syncAllViews();
        try {
            const r = await api.fetchApi("/ez_cinematrix/civitai/hf_download", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    repo_id: repoId,
                    filename: fnStr,
                    target_folder: tf,
                    include_mmproj: true,
                    allow_explicit_gguf: Boolean(allowExplicitGguf)
                })
            });
            const d = await r.json();
            await pollDownloadsStatus();
            if (d && d.status === "gguf_confirmation_required") {
                state.pendingGgufConfirm = {
                    source: "hf",
                    filename: d.filename || fnStr,
                    message: d.message || ezUi("hub.gguf_req_msg", "Safetensors is always prioritized over GGUF. Confirm explicit opt-in to download GGUF."),
                    retryFn: () => triggerHuggingFaceDownload(repoId, fnStr, tf, autoAssignVlm, true)
                };
                state.statusMsg = `⚠️ ${d.message || ezUi("hub.gguf_req_title", "Explicit opt-in required for GGUF.")}`;
                syncAllViews();
                return;
            }
            if (d && d.status === "ok") {
                await fetchLocalCatalog();
                const isAceDl = Boolean(d.acestep_dropdown_value) || /ace[\s_\-]?step|ace_1\.5_vae|ace15/i.test(String(d.filename || ""));
                if (isAceDl) {
                    const aceTargetVal = d.acestep_dropdown_value || d.filename;
                    const set12 = assignAcestepToSunoStudio("CHECKPOINT", aceTargetVal);
                    const compList = Array.isArray(d.companion_downloaded) && d.companion_downloaded.length
                        ? ` (+ companions: ${d.companion_downloaded.join(", ")})`
                        : "";
                    state.statusMsg = `✅ Downloaded ${d.filename}${compList} (${d.size_mb} MB)${set12 ? ` & set [12] acestep_checkpoint = ${aceTargetVal}` : ""}!`;
                } else if (tf === "SEEDVR2") {
                    const set08 = !/ema_vae/i.test(String(d.filename || "")) && assignVaultUpscalerOrRife("SEEDVR2", d.filename);
                    const vaeMsg = d.companion_vae ? ` + ${d.companion_vae}` : "";
                    state.statusMsg = `✅ Downloaded ${d.filename}${vaeMsg} (${d.size_mb} MB)${set08 ? ` & set [08] upscale_model_name = SEEDVR2/${d.filename}` : ""}!`;
                } else if (tf === "rife") {
                    const set08 = assignVaultUpscalerOrRife("RIFE", d.filename);
                    state.statusMsg = `✅ Downloaded ${d.filename} (${d.size_mb} MB)${set08 ? ` & set [08] rife_model = ${d.filename}` : ""}!`;
                } else if (autoAssignVlm && d.vlm_dropdown_value && tf.startsWith("LLM")) {
                    const sent = assignVlmToTimelineCompiler(d.vlm_dropdown_value);
                    state.statusMsg = `✅ Downloaded ${d.filename} (${d.size_mb} MB)${sent ? ` & set [02] vlm_model_name = ${d.vlm_dropdown_value}` : ""}!`;
                } else {
                    state.statusMsg = `✅ Downloaded ${d.filename} (${d.size_mb} MB) to models/${tf}!`;
                }
            } else {
                state.statusMsg = `⚠️ ${(d && d.message) || "HuggingFace download failed."}`;
            }
        } catch (e) {
            state.statusMsg = `⚠️ HuggingFace download error: ${String(e)}`;
        }
        syncAllViews();
    };

    const buildHuggingFaceHtml = (cols = 2) => {
        const curList = getFilteredCuratedHfList();
        const targetFolders = [
            { id: "checkpoints", lbl: "🎹 models/checkpoints ([12] ACE-Step AIO)" },
            { id: "SEEDVR2", lbl: "🎬 models/SEEDVR2 ([08] SeedVR2 Upscaler)" },
            { id: "rife", lbl: "⚡ models/rife ([08] RIFE Optical Flow)" },
            { id: "LLM/Qwen-VL", lbl: "🧠 models/LLM/Qwen-VL ([02] Safetensors VLM)" },
            { id: "LLM/GGUF", lbl: "📦 models/LLM/GGUF ([02] GGUF Opt-In)" },
            { id: "text_encoders", lbl: "🔤 models/text_encoders (CLIP/T5)" },
            { id: "diffusion_models", lbl: "🏛️ models/diffusion_models (UNet / ACE Split)" },
            { id: "loras", lbl: "🧩 models/loras (LoRA)" },
            { id: "vae", lbl: "🎨 models/vae (VAE)" }
        ];
        const folderOpts = targetFolders.map(f =>
            `<option value="${f.id}" ${state.hfTargetFolder === f.id ? "selected" : ""}>${f.lbl}</option>`
        ).join("");
        const catBtns = [
            { id: "ALL", lbl: `🌟 ${ezUi("hub.all_pill", "All")}` },
            { id: "ACESTEP", lbl: "🎹 ACE-Step 1.5 ([12])" },
            { id: "SEEDVR2", lbl: "🎬 SeedVR2 ([08])" },
            { id: "RIFE", lbl: "⚡ RIFE ([08])" },
            { id: "VLM_REPO", lbl: "📁 Safetensors VLM ([02])" },
            { id: "VLM_GGUF", lbl: "📦 GGUF ([02] Opt-In)" }
        ].map(c =>
            `<button data-hf-cat="${c.id}" style="background:${state.hfCategory === c.id ? "#eab308" : "#13161f"};color:${state.hfCategory === c.id ? "#000" : "#cbd5e1"};border:1px solid #334155;border-radius:3px;padding:3px 7px;font-size:8.5px;font-weight:bold;cursor:pointer;">${c.lbl}</button>`
        ).join("");

        const curatedHtml = curList.map((c, idx) => {
            const isAceStep = c.category === "ACESTEP";
            const isSeedVr = c.target_folder === "SEEDVR2" || c.category === "SEEDVR2";
            const isRife = c.target_folder === "rife" || c.category === "RIFE";
            const isGgufCard = Boolean(c.is_gguf || /\.gguf$/i.test(String(c.recommended_file || "")));
            const borderCol = isAceStep ? "#e879f9" : (isSeedVr ? "#10b981" : (isRife ? "#38bdf8" : (isGgufCard ? "#f59e0b" : "#38bdf8")));
            const headLbl = isAceStep
                ? `🎹 ACE-STEP 1.5 STUDIO -> [12] (${c.size_gb} GB · Safetensors)`
                : (isSeedVr
                    ? `🎬 SEEDVR2 UPSCALER -> [08] (${c.size_gb} GB · Safetensors)`
                    : (isRife
                        ? `⚡ RIFE OPTICAL FLOW -> [08] (${c.size_gb} GB)`
                        : (isGgufCard ? `⚠️ LEGACY GGUF -> [02] (${c.size_gb} GB · Opt-In)` : `⭐ SAFETENSORS -> [02] (${c.size_gb} GB)`)));
            const btnLbl = isAceStep
                ? "⬇️ 1-Click Download & Set in [12]"
                : ((isSeedVr || isRife)
                    ? "⬇️ 1-Click Download & Set in [08]"
                    : (isGgufCard ? `⚠️ ${ezUi("hub.select_gguf_btn", "Select GGUF (Opt-In)")}` : "⬇️ 1-Click Download & Set in [02]"));
            return `
          <div style="background:#111522;border:1px solid ${borderCol};border-radius:5px;padding:6px;display:flex;flex-direction:column;gap:4px;">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:4px;">
              <span style="font-size:9px;font-weight:bold;color:${borderCol};">${headLbl}</span>
              <span style="font-size:8px;background:#090a0f;color:#facc15;padding:1px 5px;border-radius:3px;">${c.target_folder}</span>
            </div>
            <div style="font-size:9.5px;font-weight:bold;color:#f8fafc;" title="${c.repo_id}">${c.title}</div>
            <div style="font-size:8px;color:#94a3b8;line-height:1.25;">${c.note}</div>
            <div style="display:flex;gap:4px;margin-top:2px;">
              <button data-hf-cur-dl="${idx}" style="flex:1;background:${isAceStep ? "#e879f9" : (isGgufCard ? "#f59e0b" : "linear-gradient(90deg,#0284c7,#38bdf8)")};color:#000;border:none;border-radius:3px;padding:4px 6px;font-size:8.5px;font-weight:bold;cursor:pointer;">${btnLbl}</button>
              <button data-hf-inspect="${c.repo_id}" data-hf-rec-folder="${c.target_folder}" style="background:#1e293b;color:#e2e8f0;border:1px solid #334155;border-radius:3px;padding:4px 6px;font-size:8.5px;cursor:pointer;">📂 Files</button>
            </div>
          </div>
        `;
        }).join("");

        const inspectedHtml = state.hfInspectedRepo ? `
          <div style="background:#0f172a;border:1px solid #eab308;border-radius:5px;padding:6px;display:flex;flex-direction:column;gap:4px;flex-shrink:0;">
            <div style="display:flex;justify-content:space-between;align-items:center;">
              <span style="font-size:9.5px;font-weight:bold;color:#facc15;">📂 Files in ${state.hfInspectedRepo} (Target: models/${state.hfTargetFolder} · Safetensors First)</span>
              <button class="ez-hf-close-inspect" style="background:#334155;color:#fff;border:none;border-radius:3px;padding:1px 6px;font-size:8px;cursor:pointer;">✕</button>
            </div>
            <div style="max-height:145px;overflow-y:auto;display:flex;flex-direction:column;gap:3px;">
              ${state.hfInspectedFiles.length ? state.hfInspectedFiles.map((f, fIdx) => {
                  const isSft = Boolean(f.is_safetensors || /\.safetensors|\.sft$/i.test(String(f.path || "")));
                  const isGgufF = Boolean(f.is_gguf || /\.gguf$/i.test(String(f.path || "")));
                  const rowCol = isSft ? "#34d399" : (isGgufF ? "#fbbf24" : "#f8fafc");
                  const btnBg = isSft ? "#10b981" : (isGgufF ? "#f59e0b" : "#eab308");
                  return `
                <div style="display:flex;justify-content:space-between;align-items:center;background:#13161f;border:1px solid ${isSft ? "#10b981" : (isGgufF ? "#78350f" : "#262b38")};border-radius:3px;padding:3px 6px;gap:6px;">
                  <span style="font-size:8.5px;color:${rowCol};font-weight:${isSft ? "bold" : "normal"};overflow:hidden;text-overflow:ellipsis;white-space:nowrap;" title="${f.path}">
                    ${isSft ? "🏆 " : (isGgufF ? "⚠️ " : "")}${f.label || f.path} (${f.size_gb >= 1 ? `${f.size_gb} GB` : `${f.size_mb} MB`})
                  </span>
                  <button data-hf-file-dl="${fIdx}" style="background:${btnBg};color:#000;border:none;border-radius:3px;padding:2px 7px;font-size:8px;font-weight:bold;cursor:pointer;flex-shrink:0;">${isGgufF ? `⚠️ ${ezUi("hub.select_gguf_btn", "Select GGUF")}` : ezTr("hub.dl_only", "⬇️ Download")}</button>
                </div>
              `;
              }).join("") : `<div style="font-size:8.5px;color:#94a3b8;padding:4px;">Loading file list...</div>`}
            </div>
          </div>
        ` : "";

        const searchCardsHtml = state.hfItems.map(item => `
          <div style="background:#13161f;border:1px solid #262b38;border-radius:5px;padding:6px;display:flex;flex-direction:column;gap:4px;">
            <div style="display:flex;justify-content:space-between;align-items:center;">
              <span style="font-size:8px;background:#1e293b;color:${item.is_safetensors ? "#34d399" : (item.is_gguf ? "#fbbf24" : "#facc15")};padding:1px 5px;border-radius:3px;font-weight:bold;">${item.pipeline_tag}</span>
              <span style="font-size:8px;color:#94a3b8;">⬇ ${item.downloads} | ❤️ ${item.likes}</span>
            </div>
            <div style="font-size:9.5px;font-weight:bold;color:#f8fafc;word-break:break-all;" title="${item.repo_id}">${item.repo_id}</div>
            <div style="display:flex;gap:3px;margin-top:auto;">
              <button data-hf-inspect="${item.repo_id}" data-hf-rec-folder="${item.recommended_target}" style="flex:1;background:#eab308;color:#000;border:none;border-radius:3px;padding:3px 6px;font-size:8.5px;font-weight:bold;cursor:pointer;">📂 Choose Safetensors / File</button>
              <button data-hf-full-dl="${item.repo_id}" data-hf-rec-folder="${item.recommended_target}" style="background:#0284c7;color:#fff;border:none;border-radius:3px;padding:3px 6px;font-size:8.5px;font-weight:bold;cursor:pointer;" title="Download entire HuggingFace repository folder">📦 Full Repo</button>
            </div>
          </div>
        `).join("");

        return `
          <div style="display:flex;flex-direction:column;gap:6px;flex:1;min-height:0;height:100%;">
            <div style="display:flex;gap:4px;flex-wrap:wrap;justify-content:space-between;align-items:center;flex-shrink:0;">
              <div style="display:flex;gap:3px;flex-wrap:wrap;">${catBtns}</div>
              <div style="display:flex;align-items:center;gap:4px;">
                <span style="font-size:8.5px;color:#94a3b8;">Target:</span>
                <select class="ez-hf-target-sel" style="background:#11131a;color:#38bdf8;border:1px solid #334155;border-radius:3px;padding:2px 5px;font-size:8.5px;font-weight:bold;">${folderOpts}</select>
              </div>
            </div>
            <div style="display:flex;gap:4px;flex-shrink:0;">
              <input type="text" class="ez-hf-q-in" value="${state.hfQuery.replace(/"/g, "&quot;")}" placeholder="Search HuggingFace (SeedVR2, RIFE, Qwen3-VL Safetensors) or paste repo/URL..." style="flex:1;background:#11131a;color:#f8fafc;border:1px solid #334155;border-radius:4px;padding:4px 7px;font-size:9.5px;" />
              <button class="ez-hf-go" style="background:#eab308;color:#000;border:none;border-radius:4px;padding:4px 9px;font-size:9.5px;font-weight:bold;cursor:pointer;">🔍 SEARCH HF</button>
              <button class="ez-hf-inspect-input" style="background:#38bdf8;color:#000;border:none;border-radius:4px;padding:4px 8px;font-size:9px;font-weight:bold;cursor:pointer;" title="Inspect files inside the pasted repo/URL">📂 Inspect Repo</button>
            </div>
            ${buildGgufOptInBannerHtml()}
            ${inspectedHtml}
            <div class="ez-civ-scroll-grid" style="display:grid;grid-template-columns:repeat(auto-fill,minmax(${cols > 2 ? "250px" : "215px"},1fr));align-content:start;gap:6px;flex:1;min-height:170px;overflow-y:auto;padding:2px;">
              ${curatedHtml}
              ${searchCardsHtml}
            </div>
          </div>
        `;
    };

    const bindHuggingFaceEvents = (container) => {
        bindGgufOptInBannerEvents(container);
        const curList = getFilteredCuratedHfList();
        container.querySelectorAll("[data-hf-cat]").forEach(b => {
            b.onclick = () => {
                const nextCat = b.getAttribute("data-hf-cat");
                state.hfCategory = nextCat;
                if (nextCat === "ACESTEP") state.hfTargetFolder = "checkpoints";
                else if (nextCat === "SEEDVR2") state.hfTargetFolder = "SEEDVR2";
                else if (nextCat === "RIFE") state.hfTargetFolder = "rife";
                else if (nextCat === "VLM_REPO") state.hfTargetFolder = "LLM/Qwen-VL";
                else if (nextCat === "VLM_GGUF") state.hfTargetFolder = "LLM/GGUF";
                runHuggingFaceSearch();
            };
        });
        const sel = container.querySelector(".ez-hf-target-sel");
        if (sel) {
            sel.onchange = () => { state.hfTargetFolder = sel.value; };
        }
        const qIn = container.querySelector(".ez-hf-q-in");
        if (qIn) {
            qIn.onkeydown = (e) => {
                if (e.key === "Enter") {
                    state.hfQuery = qIn.value || "";
                    if (state.hfQuery.includes("/") && !state.hfQuery.includes(" ")) {
                        inspectHuggingFaceRepo(state.hfQuery, state.hfTargetFolder);
                    } else {
                        runHuggingFaceSearch();
                    }
                }
            };
        }
        const goBtn = container.querySelector(".ez-hf-go");
        if (goBtn) {
            goBtn.onclick = () => {
                if (qIn) state.hfQuery = qIn.value || "";
                runHuggingFaceSearch();
            };
        }
        const inspBtn = container.querySelector(".ez-hf-inspect-input");
        if (inspBtn) {
            inspBtn.onclick = () => {
                if (qIn) state.hfQuery = qIn.value || "";
                inspectHuggingFaceRepo(state.hfQuery, state.hfTargetFolder);
            };
        }
        const closeInsp = container.querySelector(".ez-hf-close-inspect");
        if (closeInsp) {
            closeInsp.onclick = () => {
                state.hfInspectedRepo = "";
                state.hfInspectedFiles = [];
                syncAllViews();
            };
        }
        container.querySelectorAll("[data-hf-cur-dl]").forEach(btn => {
            btn.onclick = () => {
                const c = curList[parseInt(btn.getAttribute("data-hf-cur-dl"), 10)];
                if (c) triggerHuggingFaceDownload(c.repo_id, c.recommended_file, c.target_folder, true, false);
            };
        });
        container.querySelectorAll("[data-hf-inspect]").forEach(btn => {
            btn.onclick = () => {
                const rid = btn.getAttribute("data-hf-inspect");
                const rf = btn.getAttribute("data-hf-rec-folder") || "";
                inspectHuggingFaceRepo(rid, rf);
            };
        });
        container.querySelectorAll("[data-hf-full-dl]").forEach(btn => {
            btn.onclick = () => {
                const rid = btn.getAttribute("data-hf-full-dl");
                const rf = btn.getAttribute("data-hf-rec-folder") || state.hfTargetFolder;
                triggerHuggingFaceDownload(rid, "__FULL_HF_REPO__", rf, true, false);
            };
        });
        container.querySelectorAll("[data-hf-file-dl]").forEach(btn => {
            btn.onclick = () => {
                const f = state.hfInspectedFiles[parseInt(btn.getAttribute("data-hf-file-dl"), 10)];
                if (f && state.hfInspectedRepo) {
                    triggerHuggingFaceDownload(state.hfInspectedRepo, f.path, state.hfTargetFolder, true, false);
                }
            };
        });
    };

    const buildSettingsHtml = () => {
      const locOpts = EZ_SUPPORTED_LOCALES.map(code => {
        const lbl = EZ_LOCALE_LABELS[code] || `🌐 ${code}`;
        return `<option value="${code}" ${code === EZ_ACTIVE_LOCALE ? "selected" : ""}>${lbl}</option>`;
      }).join("");
      return `
      <div style="display:flex;flex-direction:column;gap:8px;padding:4px;flex:1;min-height:0;overflow-y:auto;">
        <div style="background:#11131a;border:1px solid #22d3ee;border-radius:5px;padding:8px;display:flex;flex-direction:column;gap:5px;">
          <div style="font-size:10px;font-weight:bold;color:#22d3ee;">🌐 UI & Suite Locale (7+ Languages — Synced with LOCALES/locales.json)</div>
          <div style="display:flex;gap:4px;align-items:center;flex-wrap:wrap;">
            <select class="ez-hub-locale-select" style="flex:1;min-width:170px;background:#090a0f;color:#f8fafc;border:1px solid #334155;border-radius:4px;padding:4px 7px;font-size:10px;font-family:monospace;">
              ${locOpts}
            </select>
            <input type="text" class="ez-custom-loc-code" placeholder="Code (e.g. PT)" maxlength="5" style="width:86px;background:#090a0f;color:#f8fafc;border:1px solid #334155;border-radius:4px;padding:4px 6px;font-size:9.5px;font-family:monospace;" />
            <input type="text" class="ez-custom-loc-lbl" placeholder="Label (e.g. 🇵🇹 Português)" style="flex:1;min-width:120px;background:#090a0f;color:#f8fafc;border:1px solid #334155;border-radius:4px;padding:4px 6px;font-size:9.5px;font-family:monospace;" />
            <button class="ez-custom-loc-add" style="background:#0891b2;color:#fff;border:none;border-radius:4px;padding:4px 9px;font-size:9.5px;font-weight:bold;cursor:pointer;">➕ Add</button>
          </div>
        </div>
        <div style="background:#11131a;border:1px solid #334155;border-radius:5px;padding:8px;display:flex;flex-direction:column;gap:5px;">
          <div style="font-size:10px;font-weight:bold;color:#facc15;">🔑 Civitai API Key (Saved locally in CONFIG/civitai_credentials.json)</div>
          <div style="font-size:9px;color:#94a3b8;">Status: ${state.hasKey ? `<span style="color:#34d399;font-weight:bold;">Active (${state.maskedKey})</span>` : `<span style="color:#f87171;">No key saved</span>`}</div>
          <div style="display:flex;gap:4px;">
            <input type="password" class="ez-api-in" placeholder="Paste Civitai API Token..." style="flex:1;background:#090a0f;color:#f8fafc;border:1px solid #334155;border-radius:4px;padding:4px 7px;font-size:10px;" />
            <button class="ez-api-save" style="background:#0284c7;color:#fff;border:none;border-radius:4px;padding:4px 10px;font-size:9.5px;font-weight:bold;cursor:pointer;">💾 Save Key</button>
          </div>
        </div>
        <div style="background:#11131a;border:1px solid #334155;border-radius:5px;padding:8px;display:flex;flex-direction:column;gap:5px;">
          <div style="font-size:10px;font-weight:bold;color:#38bdf8;">🤗 HuggingFace Access Token (Optional — for gated/private HF repos)</div>
          <div style="font-size:9px;color:#94a3b8;">Status: ${state.hasHfToken ? `<span style="color:#34d399;font-weight:bold;">Active (${state.maskedHfToken})</span>` : `<span style="color:#94a3b8;">Public Mode (No token required for public Qwen3-VL / GGUF repos)</span>`}</div>
          <div style="display:flex;gap:4px;">
            <input type="password" class="ez-hf-api-in" placeholder="Paste hf_... token (optional)..." style="flex:1;background:#090a0f;color:#f8fafc;border:1px solid #334155;border-radius:4px;padding:4px 7px;font-size:10px;" />
            <button class="ez-hf-api-save" style="background:#eab308;color:#000;border:none;border-radius:4px;padding:4px 10px;font-size:9.5px;font-weight:bold;cursor:pointer;">💾 Save HF Token</button>
          </div>
        </div>
        <div style="background:#11131a;border:1px solid #334155;border-radius:5px;padding:8px;display:flex;justify-content:space-between;align-items:center;">
          <div>
            <div style="font-size:10px;font-weight:bold;color:#38bdf8;">🗄️ 30-Day Thumbnail & Catalog Cache</div>
            <div style="font-size:9px;color:#94a3b8;">Cached files: ${state.cacheFiles} (Auto-purged after 30 days)</div>
          </div>
          <button class="ez-cache-purge" style="background:#ef4444;color:#fff;border:none;border-radius:4px;padding:5px 9px;font-size:9.5px;font-weight:bold;cursor:pointer;">🧹 Purge Cache Now</button>
        </div>
        <div style="background:#11131a;border:1px solid #334155;border-radius:5px;padding:8px;display:flex;justify-content:space-between;align-items:center;">
          <span style="font-size:9.5px;color:#94a3b8;">Show raw ComfyUI dropdown widgets on node:</span>
          <button class="ez-toggle-raw" style="background:#1e293b;color:#e2e8f0;border:1px solid #475569;border-radius:4px;padding:4px 8px;font-size:9px;cursor:pointer;">${state.showRawWidgets ? "🙈 Hide Raw Dropdowns" : "⚙️ Show Raw Dropdowns"}</button>
        </div>
      </div>
    `;
    };

    const bindSettingsEvents = (container) => {
        const locSel = container.querySelector(".ez-hub-locale-select");
        if (locSel) {
            locSel.onchange = () => {
                setEzActiveLocale(locSel.value);
                state.statusMsg = `🌐 Locale switched to ${EZ_ACTIVE_LOCALE}`;
                syncAllViews();
            };
        }
        const addLocBtn = container.querySelector(".ez-custom-loc-add");
        if (addLocBtn) {
            addLocBtn.onclick = async () => {
                const cIn = container.querySelector(".ez-custom-loc-code");
                const lIn = container.querySelector(".ez-custom-loc-lbl");
                const newCode = String((cIn && cIn.value) || "").trim().toUpperCase().replace(/[^A-Z]/g, "").slice(0, 5);
                const newLbl = String((lIn && lIn.value) || "").trim();
                if (newCode.length < 2) {
                    state.statusMsg = "⚠️ Language code must be 2–5 letters (e.g. PT, KO).";
                    syncAllViews();
                    return;
                }
                try {
                    const r = await api.fetchApi("/ez_cinematrix/civitai/locales", {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({ register_language: newCode, language_label: newLbl || `🌐 ${newCode}` })
                    });
                    const d = await r.json();
                    if (d && d.payload) {
                        ingestEzLocalesPayload(d.payload);
                        setEzActiveLocale(newCode);
                        state.statusMsg = `🌐 Registered & activated locale: ${newCode}`;
                    }
                } catch (e) {
                    EZ_LOCALE_LABELS[newCode] = newLbl || `🌐 ${newCode}`;
                    setEzActiveLocale(newCode);
                }
                syncAllViews();
            };
        }
        const apiIn = container.querySelector(".ez-api-in");
        const apiBtn = container.querySelector(".ez-api-save");
        if (apiBtn) {
            apiBtn.onclick = async () => {
                await api.fetchApi("/ez_cinematrix/civitai/apikey", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ api_key: apiIn ? apiIn.value : "" })
                });
                state.statusMsg = "🔑 Civitai API key updated!";
                fetchStatusAndRecipes();
            };
        }
        const hfIn = container.querySelector(".ez-hf-api-in");
        const hfBtn = container.querySelector(".ez-hf-api-save");
        if (hfBtn) {
            hfBtn.onclick = async () => {
                await api.fetchApi("/ez_cinematrix/civitai/apikey", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ hf_token: hfIn ? hfIn.value : "" })
                });
                state.statusMsg = "🤗 HuggingFace token updated!";
                fetchStatusAndRecipes();
            };
        }
        const purgeBtn = container.querySelector(".ez-cache-purge");
        if (purgeBtn) {
            purgeBtn.onclick = async () => {
                const r = await api.fetchApi("/ez_cinematrix/civitai/cache/clear", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({})
                });
                const d = await r.json();
                state.statusMsg = `🧹 Purged ${d.removed_files || 0} cached files.`;
                fetchStatusAndRecipes();
            };
        }
        const rawBtn = container.querySelector(".ez-toggle-raw");
        if (rawBtn) {
            rawBtn.onclick = () => {
                state.showRawWidgets = !state.showRawWidgets;
                collapseEzCivitaiNativeWidgets(node, !state.showRawWidgets);
                syncAllViews();
            };
        }
    };

    const stopCanvasKeyHijack = (rootEl) => {
        if (!rootEl || rootEl._ezKeyGuardBound) return;
        rootEl._ezKeyGuardBound = true;
        ["keydown", "keyup", "keypress"].forEach(evName => {
            rootEl.addEventListener(evName, (ev) => {
                const t = ev.target;
                if (t && (t.tagName === "INPUT" || t.tagName === "TEXTAREA" || t.tagName === "SELECT" || t.isContentEditable)) {
                    ev.stopPropagation();
                }
            });
        });
    };

    const wrap = document.createElement("div");
    wrap.style.cssText = "width:100%;height:100%;background:#090a0f;border:1px solid #eab308;border-radius:7px;padding:7px;margin-top:2px;font-family:monospace;color:#f8fafc;display:flex;flex-direction:column;gap:6px;box-sizing:border-box;overflow:hidden;box-shadow:0 4px 16px rgba(0,0,0,0.65);";
    forwardRightClickToNode(wrap, node);
    stopCanvasKeyHijack(wrap);
    node._ezCivitaiDom = wrap;
    if (typeof node.addDOMWidget === "function") {
        node.addDOMWidget("ez_civitai_browser_hub", "div", wrap, { serialize: false, hideOnZoom: false });
    }

    const syncSurfWindowGeometry = () => {
        if (!node || !Array.isArray(node.size)) return;
        const availH = Math.max(330, Math.round(node.size[1] - 185));
        wrap.style.height = "100%";
        wrap.style.minHeight = `${availH}px`;
    };
    const origNodeOnResize = node.onResize;
    node.onResize = function (size) {
        if (origNodeOnResize) origNodeOnResize.apply(this, arguments);
        syncSurfWindowGeometry();
    };

    let modalOverlay = null;
    let modalFullscreen = false;

    const openWebWindowModal = () => {
        if (modalOverlay) { modalOverlay.remove(); modalOverlay = null; }
        modalOverlay = document.createElement("div");
        modalOverlay.style.cssText = "position:fixed;inset:0;background:rgba(4,5,9,0.86);backdrop-filter:blur(5px);z-index:100000;display:flex;align-items:center;justify-content:center;font-family:monospace;color:#f8fafc;";
        modalOverlay.onclick = (e) => { if (e.target === modalOverlay) { modalOverlay.remove(); modalOverlay = null; } };
        stopCanvasKeyHijack(modalOverlay);
        document.body.appendChild(modalOverlay);
        if (state.activeTab === "stack") state.activeTab = "local";
        syncAllViews();
    };

    const renderInlineNode = () => {
        const actDl = (state.downloadsSummary && state.downloadsSummary.active_count) || 0;
        const dlBase = ezTr("hub.tab.downloads", "⬇️ DL");
        const dlBadge = actDl > 0 ? `${dlBase} (${actDl})` : dlBase;
        const tabs = [
            { id: "stack", lbl: ezTr("hub.tab.stack", "🎛️ Active Rig") },
            { id: "local", lbl: ezTr("hub.tab.local", "🗂️ Local") },
            { id: "civitai", lbl: ezTr("hub.tab.civitai", "🌐 Civitai") },
            { id: "hf", lbl: "🤗 HF Hub" },
            { id: "downloads", lbl: dlBadge },
            { id: "recipes", lbl: ezTr("hub.tab.recipes", "💾 Recipes") },
            { id: "settings", lbl: ezTr("hub.tab.settings", "🔑 API & Locale") }
        ];
        const tabBar = tabs.map(t =>
            renderPillBtn(t.lbl, state.activeTab === t.id, "#eab308", `flex:1;text-align:center;`)
                .replace("<button ", `<button data-tab="${t.id}" `)
        ).join("");

        let bodyObj = { html: "", filtered: [] };
        if (state.activeTab === "stack") bodyObj.html = buildStackPanelHtml(true);
        else if (state.activeTab === "local") bodyObj = buildLocalBankHtml(2);
        else if (state.activeTab === "civitai") bodyObj.html = buildCivitaiWebHtml(2);
        else if (state.activeTab === "hf") bodyObj.html = buildHuggingFaceHtml(2);
        else if (state.activeTab === "downloads") bodyObj.html = buildDownloadsHtml();
        else if (state.activeTab === "recipes") bodyObj.html = buildRecipesHtml(2);
        else bodyObj.html = buildSettingsHtml();

        wrap.innerHTML = `
          <div style="display:flex;justify-content:space-between;align-items:center;background:#11131a;border:1px solid #1e293b;border-radius:5px;padding:4px 7px;flex-shrink:0;">
            <span style="font-size:9.5px;color:${state.licensed ? "#34d399" : "#38bdf8"};font-weight:bold;">
              ${state.licensed ? "🟢 PRO STUDIO (.com + .red + HF)" : "🛡️ FREEMIUM (.com + HF)"}
            </span>
            <button class="ez-open-webwin" style="background:linear-gradient(90deg,#eab308,#f59e0b);color:#000;border:none;border-radius:4px;padding:3px 8px;font-size:9.5px;font-weight:bold;cursor:pointer;">${ezTr("hub.open_webwin", "🗖 OPEN WEB WINDOW")}</button>
          </div>
          <div style="display:flex;gap:3px;flex-wrap:wrap;flex-shrink:0;">${tabBar}</div>
          <div class="ez-inline-body" style="background:#0c0e14;border:1px solid #1e293b;border-radius:5px;padding:6px;flex:1;min-height:0;display:flex;flex-direction:column;overflow:hidden;">
            ${bodyObj.html}
          </div>
          <div style="display:flex;justify-content:space-between;align-items:center;font-size:8.5px;color:#94a3b8;padding:0 2px;flex-shrink:0;">
            <span style="color:#facc15;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:75%;">${state.statusMsg}</span>
            <span>Cache: ${state.cacheFiles}</span>
          </div>
        `;
        syncSurfWindowGeometry();

        wrap.querySelector(".ez-open-webwin").onclick = () => openWebWindowModal();
        wrap.querySelectorAll("[data-tab]").forEach(b => {
            b.onclick = () => {
                state.activeTab = b.getAttribute("data-tab");
                if (state.activeTab === "local" && !state.localLoras.length) fetchLocalCatalog();
                if (state.activeTab === "civitai" && !state.civItems.length) runCivitaiSearch(false);
                if (state.activeTab === "hf" && !state.hfItems.length) runHuggingFaceSearch();
                if (state.activeTab === "downloads") pollDownloadsStatus();
                syncAllViews();
            };
        });
        const bodyEl = wrap.querySelector(".ez-inline-body");
        if (state.activeTab === "stack") bindStackEvents(bodyEl);
        else if (state.activeTab === "local") bindLocalBankEvents(bodyEl, bodyObj.filtered);
        else if (state.activeTab === "civitai") bindCivitaiWebEvents(bodyEl);
        else if (state.activeTab === "hf") bindHuggingFaceEvents(bodyEl);
        else if (state.activeTab === "downloads") bindDownloadsEvents(bodyEl);
        else if (state.activeTab === "recipes") bindRecipesEvents(bodyEl);
        else bindSettingsEvents(bodyEl);
    };

    const renderModalWindow = () => {
        if (!modalOverlay) return;
        const mTab = state.activeTab === "stack" ? "local" : state.activeTab;
        const actDl = (state.downloadsSummary && state.downloadsSummary.active_count) || 0;
        let leftObj = { html: "", filtered: [] };
        if (mTab === "local") leftObj = buildLocalBankHtml(3);
        else if (mTab === "civitai") leftObj.html = buildCivitaiWebHtml(3);
        else if (mTab === "hf") leftObj.html = buildHuggingFaceHtml(3);
        else if (mTab === "downloads") leftObj.html = buildDownloadsHtml();
        else if (mTab === "recipes") leftObj.html = buildRecipesHtml(3);
        else leftObj.html = buildSettingsHtml();

        const boxSizeStyle = modalFullscreen
            ? "width:99vw;height:98vh;max-width:none;max-height:none;"
            : "width:94vw;height:88vh;min-width:680px;min-height:480px;resize:both;";

        modalOverlay.innerHTML = `
          <div style="${boxSizeStyle}background:#090a0f;border:2px solid #eab308;border-radius:10px;display:flex;flex-direction:column;overflow:hidden;box-shadow:0 24px 64px rgba(0,0,0,0.9);">
            <div style="display:flex;justify-content:space-between;align-items:center;padding:10px 16px;background:#11131a;border-bottom:1px solid #1e293b;flex-shrink:0;">
              <div style="display:flex;align-items:center;gap:12px;">
                <span style="font-size:13px;font-weight:bold;color:#facc15;">${ezTr("hub.title", "🌐 EZ [10] CIVITAI & HUGGINGFACE MODEL HUB WEB-STUDIO")}</span>
                <span style="font-size:10px;background:#1e293b;color:${state.licensed ? "#34d399" : "#38bdf8"};padding:2px 8px;border-radius:4px;font-weight:bold;">
                  ${state.licensed ? "🔓 LICENSED PRO (.com + .red + HuggingFace)" : "🛡️ FREEMIUM (.com + HuggingFace)"}
                </span>
              </div>
              <div style="display:flex;gap:6px;align-items:center;">
                <button data-mtab="local" style="background:${mTab === "local" ? "#eab308" : "#1e293b"};color:${mTab === "local" ? "#000" : "#e2e8f0"};border:none;border-radius:4px;padding:5px 11px;font-size:10.5px;font-weight:bold;cursor:pointer;">${ezTr("hub.modal.local", "🗂️ Local Bank")}</button>
                <button data-mtab="civitai" style="background:${mTab === "civitai" ? "#eab308" : "#1e293b"};color:${mTab === "civitai" ? "#000" : "#e2e8f0"};border:none;border-radius:4px;padding:5px 11px;font-size:10.5px;font-weight:bold;cursor:pointer;">${ezTr("hub.modal.civitai", "🌐 Civitai Catalog")}</button>
                <button data-mtab="hf" style="background:${mTab === "hf" ? "#eab308" : "#1e293b"};color:${mTab === "hf" ? "#000" : "#e2e8f0"};border:none;border-radius:4px;padding:5px 11px;font-size:10.5px;font-weight:bold;cursor:pointer;">🤗 HuggingFace Hub (Qwen3-VL / GGUF)</button>
                <button data-mtab="downloads" style="background:${mTab === "downloads" ? "#eab308" : "#1e293b"};color:${mTab === "downloads" ? "#000" : "#e2e8f0"};border:none;border-radius:4px;padding:5px 11px;font-size:10.5px;font-weight:bold;cursor:pointer;">${ezTr("hub.modal.downloads", "⬇️ Downloads")} (${actDl > 0 ? `${actDl} active` : state.downloadsQueue.length})</button>
                <button data-mtab="recipes" style="background:${mTab === "recipes" ? "#eab308" : "#1e293b"};color:${mTab === "recipes" ? "#000" : "#e2e8f0"};border:none;border-radius:4px;padding:5px 11px;font-size:10.5px;font-weight:bold;cursor:pointer;">${ezTr("hub.modal.recipes", "💾 Recipes")} (${state.recipes.length})</button>
                <button data-mtab="settings" style="background:${mTab === "settings" ? "#eab308" : "#1e293b"};color:${mTab === "settings" ? "#000" : "#e2e8f0"};border:none;border-radius:4px;padding:5px 11px;font-size:10.5px;font-weight:bold;cursor:pointer;">${ezTr("hub.modal.settings", "🔑 API, Cache & Locale")}</button>
                <button class="ez-max-modal" style="background:#334155;color:#f8fafc;border:none;border-radius:4px;padding:5px 10px;font-size:10.5px;font-weight:bold;cursor:pointer;margin-left:4px;">${modalFullscreen ? ezTr("hub.modal.restore", "🗗 RESTORE") : ezTr("hub.modal.fullscreen", "⛶ FULLSCREEN")}</button>
                <button class="ez-close-modal" style="background:#dc2626;color:#fff;border:none;border-radius:4px;padding:5px 12px;font-size:10.5px;font-weight:bold;cursor:pointer;">${ezTr("hub.modal.close", "✕ CLOSE")}</button>
              </div>
            </div>
            <div style="flex:1;min-height:0;display:grid;grid-template-columns:1fr 370px;overflow:hidden;">
              <div class="ez-modal-left" style="padding:12px;display:flex;flex-direction:column;min-height:0;overflow:hidden;border-right:1px solid #1e293b;">
                ${leftObj.html}
              </div>
              <div class="ez-modal-right" style="padding:12px;display:flex;flex-direction:column;min-height:0;overflow-y:auto;background:#0c0e14;">
                <div style="font-size:11px;font-weight:bold;color:#facc15;margin-bottom:8px;border-bottom:1px solid #1e293b;padding-bottom:4px;flex-shrink:0;">${ezTr("hub.active_rig", "🎛️ ACTIVE RIG & LORA STACK (LIVE)")}</div>
                ${buildStackPanelHtml(false)}
              </div>
            </div>
            <div style="padding:7px 16px;background:#11131a;border-top:1px solid #1e293b;display:flex;justify-content:space-between;font-size:10px;color:#94a3b8;flex-shrink:0;">
              <span style="color:#facc15;font-weight:bold;">${state.statusMsg}</span>
              <span>${ezTr("hub.modality_lock_footer", "🔒 Modality-Lock Active: IMAGE (KREA2/Flux) ⇄ VIDEO (MiniMax H3/Wan) ⇄ VLM (Qwen3-VL Q8/GGUF)")}</span>
            </div>
          </div>
        `;
        modalOverlay.querySelector(".ez-max-modal").onclick = () => { modalFullscreen = !modalFullscreen; renderModalWindow(); };
        modalOverlay.querySelector(".ez-close-modal").onclick = () => { modalOverlay.remove(); modalOverlay = null; };
        modalOverlay.querySelectorAll("[data-mtab]").forEach(b => {
            b.onclick = () => {
                state.activeTab = b.getAttribute("data-mtab");
                if (state.activeTab === "civitai" && !state.civItems.length) runCivitaiSearch(false);
                if (state.activeTab === "hf" && !state.hfItems.length) runHuggingFaceSearch();
                if (state.activeTab === "downloads") pollDownloadsStatus();
                syncAllViews();
            };
        });
        const leftEl = modalOverlay.querySelector(".ez-modal-left");
        const rightEl = modalOverlay.querySelector(".ez-modal-right");
        bindStackEvents(rightEl);
        if (mTab === "local") bindLocalBankEvents(leftEl, leftObj.filtered);
        else if (mTab === "civitai") bindCivitaiWebEvents(leftEl);
        else if (mTab === "hf") bindHuggingFaceEvents(leftEl);
        else if (mTab === "downloads") bindDownloadsEvents(leftEl);
        else if (mTab === "recipes") bindRecipesEvents(leftEl);
        else bindSettingsEvents(leftEl);
    };

    function syncAllViews() {
        const activeEl = document.activeElement;
        let focusRestore = null;
        if (activeEl && (activeEl.tagName === "INPUT" || activeEl.tagName === "TEXTAREA")) {
            const inModal = Boolean(modalOverlay && modalOverlay.contains(activeEl));
            const inWrap = Boolean(wrap && wrap.contains(activeEl));
            if (inModal || inWrap) {
                const trackedClasses = [
                    "ez-loc-search",
                    "ez-civ-q-in",
                    "ez-hf-q-in",
                    "ez-rec-new-name",
                    "ez-api-in",
                    "ez-hf-api-in",
                    "ez-trig-input"
                ];
                const matchedCls = trackedClasses.find(c => activeEl.classList.contains(c));
                if (matchedCls) {
                    const val = activeEl.value || "";
                    if (matchedCls === "ez-loc-search") state.localQuery = val;
                    else if (matchedCls === "ez-civ-q-in") state.civQuery = val;
                    else if (matchedCls === "ez-hf-q-in") state.hfQuery = val;
                    focusRestore = {
                        inModal,
                        cls: matchedCls,
                        val,
                        selStart: typeof activeEl.selectionStart === "number" ? activeEl.selectionStart : val.length,
                        selEnd: typeof activeEl.selectionEnd === "number" ? activeEl.selectionEnd : val.length
                    };
                }
            }
        }
        renderInlineNode();
        if (modalOverlay) renderModalWindow();
        if (focusRestore) {
            const targetRoot = focusRestore.inModal && modalOverlay ? modalOverlay : wrap;
            const restoredInput = targetRoot ? targetRoot.querySelector(`.${focusRestore.cls}`) : null;
            if (restoredInput) {
                if (restoredInput.value !== focusRestore.val) restoredInput.value = focusRestore.val;
                try {
                    restoredInput.focus({ preventScroll: true });
                    if (typeof restoredInput.setSelectionRange === "function" && restoredInput.type !== "password") {
                        restoredInput.setSelectionRange(focusRestore.selStart, focusRestore.selEnd);
                    }
                } catch (e) {}
            }
        }
    }

    node._ezSyncCivitaiHubViews = syncAllViews;
    syncFromDownstreamGraphNodes({ reason: "mount" });
    hydrateEzProjectLocalesFromBackend().then(() => syncAllViews());
    fetchStatusAndRecipes();
    fetchLocalCatalog();
    node.setSize([Math.max(node.size[0], 460), Math.max(node.size[1], 560)]);
}

const EZ_SUPPORTED_LOCALES = ["EN", "SV", "ZH", "JA", "ES", "DE", "FR"];
const EZ_LOCALE_LABELS = {
    EN: "🇬🇧 EN — English",
    SV: "🇸🇪 SV — Svenska",
    ZH: "🇨🇳 ZH — 中文 (简体)",
    JA: "🇯🇵 JA — 日本語",
    ES: "🇪🇸 ES — Español",
    DE: "🇩🇪 DE — Deutsch",
    FR: "🇫🇷 FR — Français"
};
const EZ_PROJECT_TRANSLATIONS = {"EN":{"suite.name":"EZ Cinematrix Core v3.10 — Virtual Production & Generative VFX Suite","suite.edition.freemium":"Community Open-Core Edition (Freemium — 16 Studio Nodes [01]–[16] & Unlimited Duration)","suite.edition.pro":"Pro Studio Edition (allan_ballan_core.enc + EZ [17] Multitrack Timeline & Vibe-Movie Studio)","suite.pro_upgrade_hook":"🔓 [EZ Cinematrix 16-Node Open-Core] Unlimited video duration, EZ [16] Scene Coverage & 40 Hz Sound Pack Lip-Sync Re-Voicing active. Upgrade to EZ Cinematrix PRO (allan_ballan_core.enc) to unlock EZ [17] Multitrack Timeline & Vibe-Movie Auto-Scripting Studio (V1–V3 / A1–A3), Sovereign Director Matrices & 2-Speaker Scene Routing.","node.01.title":"🖼️ EZ [01] Cinematrix Canvas & Aspect Ingest","node.02.title":"🧠 EZ [02] Cinematrix Qwen3-VL Master Timeline Compiler","node.03.title":"🧬 EZ [03] Cinematrix Image Model & Dual-Stage LoRA Stacker","node.04.title":"🎨 EZ [04] Cinematrix Multi-Arch Keyframe Sampler","node.05.title":"🎞️ EZ [05] Cinematrix Video Model & Dual-Slot LoRA Stacker","node.06.title":"🎬 EZ [06] Cinematrix Video Director & Multi-Window Timeline","node.07.title":"⚡ EZ [07] Cinematrix Joint Audio-Video Sampler & PRISM Lock","node.08.title":"🏛️ EZ [08] Cinematrix Cinema Vault, 4x➔2x Upscaler & RIFE Master","node.09.title":"🩺 EZ [09] Cinematrix Neural Anatomy & Pose Dock","node.10.title":"🌐 EZ [10] Cinematrix Civitai & Model Hub Controller","node.11.title":"📝 EZ [11] Cinematrix Studio Note, How-To & Model Guide","node.12.title":"🎵 EZ [12] Cinematrix Suno Music Video & Whisper ASR Studio","node.13.title":"🖼️ EZ [13] Cinematrix Omni-Reference 5-Slot Load Image & Control Studio","node.14.title":"🎛️ EZ [14] Cinematrix Pipeline Switchboard & Fast Bypass","node.15.title":"📦 EZ [15] Cinematrix RefPack Builder","node.16.title":"🎥 EZ [16] Cinematrix Scene Coverage & Camera Angles","switchboard.title":"🎛️ EZ [14] PIPELINE SWITCHBOARD // FAST BYPASS REMOTE","widget.content_rating_mode":"content_rating_mode (SFW / Uncensored / NSFW)","widget.production_mode":"production_mode (I2VA / REF2VA / T2VA)","widget.i2i_denoise":"i2i_denoise (Image Fidelity — 0.01 Step)","widget.handoff_percent":"handoff_percent (Stage 1➔2 Handoff % — 0.01 Step)","widget.stage3_handoff_percent":"stage3_handoff_percent (Stage 2➔3 Handoff % — 0.01 Step)","widget.subject_stance_posture":"subject_stance_posture (Posture & Staging)","widget.body_choreography_preset":"body_choreography_preset (Choreography & Motion)","widget.camera_trajectory_arc":"camera_trajectory_arc (Camera Elevation & Arc)","widget.enable_style_lora_1":"enable_style_lora_1","widget.enable_style_lora_2":"enable_style_lora_2","widget.enable_style_lora_3":"enable_style_lora_3","widget.enable_style_lora_4":"enable_style_lora_4","widget.style_clip_strength_1":"style_clip_strength_1 (CLIP)","widget.style_clip_strength_2":"style_clip_strength_2 (CLIP)","widget.style_clip_strength_3":"style_clip_strength_3 (CLIP)","widget.style_clip_strength_4":"style_clip_strength_4 (CLIP)","widget.enable_turbo_lora":"enable_turbo_lora","widget.turbo_acceleration_lora":"turbo_acceleration_lora (Stage 2)","widget.turbo_strength":"turbo_strength","widget.enable_video_lora_1":"enable_video_lora_1","widget.enable_video_lora_2":"enable_video_lora_2","widget.enable_video_lora_3":"enable_video_lora_3","widget.enable_video_lora_4":"enable_video_lora_4","widget.enable_video_turbo_lora":"enable_video_turbo_lora","widget.video_turbo_lora":"video_turbo_lora (4-8 Step)","widget.video_turbo_strength":"video_turbo_strength","widget.bgm_underlay_volume_db":"bgm_underlay_volume_db (-24 dB Cinema Bed)","hub.title":"🌐 EZ [10] CIVITAI & MODEL HUB WEB-STUDIO","hub.open_webwin":"🗖 OPEN WEB STUDIO","hub.tab.stack":"🎛️ Active Stack","hub.tab.local":"🗂️ Local Bank","hub.tab.civitai":"🌐 Civitai","hub.tab.downloads":"⬇️ Downloads","hub.tab.recipes":"💾 Recipes","hub.tab.settings":"🔑 API & Locale","hub.modal.local":"🗂️ Local Model Bank","hub.modal.civitai":"🌐 Civitai Live Catalog","hub.modal.downloads":"⬇️ Downloads & Queue","hub.modal.recipes":"💾 Recipes","hub.modal.settings":"🔑 API, Cache & Locale","hub.modal.fullscreen":"⛶ FULLSCREEN","hub.modal.restore":"🗗 RESTORE","hub.modal.close":"✕ CLOSE","hub.active_rig":"🎛️ ACTIVE RIG & LORA STACK (LIVE)","hub.arch":"Architecture:","hub.strength":"Strength:","hub.local_btn":"🗂️ Local","hub.civitai_btn":"🌐 Civitai","hub.pick_model":"🗂️ Select Model","hub.companions":"🧩 Auto-Matched VAE & CLIP","hub.match_btn":"🔄 Resolve","hub.dl_companions":"⬇️ Download Missing VAE/CLIP","hub.missing":"⚠️ Missing","hub.none_selected":"— None Selected (Click to choose) —","hub.search_placeholder":"Search models & LoRAs on Civitai...","hub.local_search_placeholder":"Filter installed files in ComfyUI...","hub.search_btn":"🔍 SEARCH","hub.scan_btn":"🔄 Rescan","hub.dl_only":"⬇️ Download","hub.send_to_slot":"📤 Send","hub.dl_activate":"⬇️ Download","hub.equip_slot":"📤 Send","hub.sort.downloads":"🔥 Most Downloaded","hub.sort.rated":"⭐ Highest Rated","hub.sort.newest":"🆕 Newest","hub.save_recipe":"💾 Save Active Rig","hub.TriggerWords":"Trigger Words (Auto-injected into [03] & [05]):","hub.ready":"Ready in Civitai Controller Web-Studio","hub.modality_lock_footer":"🔒 Modality-Lock Active: IMAGE (KREA2/Flux) ⇄ VIDEO (MiniMax H3/Wan) strictly isolated","vault.archived":"Archived","vault.plays_in_07":"➔ Playing in [07] Sampler","vault.open_master":"⬇ OPEN MASTER","suno.title":"🎵 EZ [12] SUNO MUSIC VIDEO & WHISPER ASR STUDIO","omni.title":"🖼️ EZ [13] OMNI-REFERENCE 5-SLOT CONTROL STUDIO","flowchart.title":"🗺️ EZ CINEMATRIX CORE — WIRING GUIDE & FLOWCHART","menu.flowchart":"🗺️ Show EZ Cinematrix Flowchart & Wiring Guide","menu.autowire":"⚡ Auto-Build & Wire Full EZ Cinematrix Pipeline (1-Click)","note.title":"📝 EZ [11] STUDIO NOTES, HOW-TO & MODEL HANDBOOK","note.open_webwin":"🗖 OPEN HANDBOOK WINDOW","note.tab.howto":"🗺️ How-To Flow","note.tab.suno":"🎵 Suno MV [12]","note.tab.models":"🧬 Models & LoRA","note.tab.prism_recipes":"⚗️ PRISM Recipes","note.tab.upscale":"🚀 4x/1x Upscale","note.tab.tips":"💡 Tips & Audio","note.tab.omniref":"🖼️ Omni [13/14]","note.tab.basics":"🎓 Basics & Foundry","note.tab.changelog":"📜 Changelog","note.tab.compiled":"📄 Text Output","note.tab.custom":"📝 Scratchpad","note.placeholder":"Write custom project notes, seeds, or prompt ideas here...","pill.hub_sending":"⚡ HUB SENDING","pill.hub_idle":"💤 HUB IDLE","pill.hub_override":"⚠️ [10] OVERRIDE ACTIVE","pill.local_wins":"🛡️ LOCAL CHOICES WIN","omni.slot1_header":"[1] MAIN IMAGE // INPAINT / KEYPOINT-173 / CANNY / MATTE","omni.slot2_header":"[2] PERSON // REACTOR ONNX / KREA2 ADETAILER FACE-PASS","omni.slot3_header":"[3] CLOTHING // QWEN3-VL OUTFIT & MATERIAL GUIDE (ZERO COLLAGE)","omni.slot4_header":"[4] BACKGROUND // DEPTH-ANYTHING / MIDAS / VLM ENVIRONMENT GUIDE","omni.slot5_header":"[5] REFERENCE VIDEO // MOTION CAPTURE & KINETIC GUIDE","omni.slot1_badge":"[1] MAIN IMAGE // MASTER COMPOSITE","omni.slot2_badge":"[2] PERSON","omni.slot3_badge":"[3] CLOTHING","omni.slot4_badge":"[4] BACKGROUND","omni.slot5_badge":"[5] VIDEO","omni.upload_btn":"📂 Upload","omni.empty_slot1":"+ Click here or select an image above — drag-select a box for Inpaint mask","omni.empty_person":"+ Select / Load\nPerson","omni.empty_clothing":"+ Select / Load\nClothing","omni.empty_background":"+ Select / Load\nBackground","omni.empty_video":"+ Select / Load\nMP4 / MOV / WEBP","canvas01.preview_title":"🖼️ SOURCE IMAGE PREVIEW ([01] I2I / I2V)","canvas01.empty_hint":"+ Select in source_image or click here (choose file to upload)","viewer.keyframe":"🖼️ KEYFRAME","viewer.anatomy_mask":"🧬 ANATOMY MASK","viewer.show_anatomy_mask":"🧬 SHOW ANATOMY MASK","viewer.master_player":"🎬 FINAL OUTPUT // MASTER VIDEO PLAYER","viewer.save_open_master":"⬇ SAVE / OPEN MASTER","viewer.window":"WINDOW","viewer.step":"STEP","qwen.neg_drawer_title":"🛡️ NEGATIVE PROMPT","qwen.neg_hidden":"HIDDEN — CLICK TO VIEW / EDIT","qwen.neg_open":"OPEN","qwen.neg_auto":"⚡ AUTO","qwen.neg_manual":"🔒 MANUAL OVERRIDE","qwen.neg_lock_edit":"🔒 Lock for Editing","qwen.neg_reset_auto":"↺ Reset to Auto","suno.build_mv_btn":"🎬 Build MV Prompt ➔ [02]","suno.story_mv":"🎬 Story-MV (Scene Cuts)","suno.scene_mv":"🎤 Scene-MV (Locked Camera)","suno.ready":"READY","suno.bypass_badge":"🔇 BYPASS ACTIVE (0% AUDIO)","switchboard.remote_header":"🎛️ PIPELINE REMOTE SWITCHBOARD","switchboard.mode_img":"🖼️ IMAGE ONLY","switchboard.mode_full":"🎬 FULL STUDIO","switchboard.mode_vid":"🎞️ VIDEO ONLY","switchboard.active_count":"ACTIVE","switchboard.bypass_count":"BYPASS","picker.filter_placeholder":"Filter list...","picker.none_selected":"None (No reference)","picker.empty_list":"No matching files in ComfyUI/input","demo.02.user_input":"A cinematic warrior standing in a neon rain courtyard.","demo.11.custom_notes":"🎬 Studio Notes / v3.10.20 & Open-Core v1.5.21 Tips & Tricks:\n- NEW! 🎥 EZ [16] Scene Coverage & 40 Hz Sound Pack Lip-Sync Re-Voicing: Generate multi-angle shots (Close-Up, OTS, Low/High Hero) and 1-pass voice timbre swaps with dynamic VRAM budgeting.\n- 🔁 Simultaneous H3 Dialogue + -24.0 dB BGM Loop & Synced A/V Fade-Out ([02]/[12] ➔ [08]): Pick 'sfx_speech_and_bgm_underlay' in [02] + load a short (e.g. 15s) clip in [12] ('Local Audio File' + 'Cinematic_Story_Soundtrack' + 'Sync Audio Slice to Timeline [02]') for 0.75s cosine-crossfade looping at a static -24.0 dB cinema bed ('bgm_underlay_volume_db', zero pumping) under H3 speech; write 'fades out' / 'fade to black' in the final shot for synced video + audio fade-out.\n- 🎭 Continuous Monologues, Somber Guard & Voice LoRA ([02]/[05]/[06]): Use 'continuous_one_shot' to avoid '[SCENE CUT]' jump-cuts across shot sizes; omit 'smile'/'half-smile'/'coughs' in sad scenes ('somber_anti_laugh_guard' active); set custom Voice LoRAs (~7-8 epochs) to Audio=1.00, Video=0.00 in [05] (keep visual merges at Audio=0.00, local_priority).\n- 💡 Slot [5] Video ([13]) & SeedVR2 ([08]): Pick 'VLM_Action_And_Event_To_Prompt_Only' (0% pixel bleed) + 'slot5_timeline_entry_sec' & 3D Pose-Bridge; run SeedVR2 (4n+1 before RIFE 2x, Safetensors > GGUF, enable_frequency_polish = false default).","demo.12.song_style_tags":"dark cyberpunk synthwave, powerful female vocals, heavy sub-bass, 124 bpm","demo.16.focus_subject_or_action":"character eyes, subtle emotional expression, and environmental light reflections","mp.drawer_title":"📋 MULTI-PROMPT & SCENE SEQUENCER","mp.add_scene":"+ Add Scene","mp.paste_list":"📋 Paste List","mp.run_seq":"▶ Run Sequence (1-Click)","mp.stop_seq":"⏹ Stop","mp.stitch_master":"🎬 Stitch Master MP4","mp.rerun_scene":"🔄 Re-run","mp.cont_start":"Start","mp.cont_seamless":"🔗 Last Frame + RefPack","mp.cont_hardcut":"✂️ Hard Cut · RefPack Only","mp.cont_standalone":"Standalone","mp.mode_image":"🖼️ Image Batch","mp.mode_video":"🎬 Long-Film Video","mp.import_json":"📂 Import","mp.export_json":"💾 Export"},"SV":{"suite.name":"EZ Cinematrix Core v3.10 — Virtuell Produktion & Generativ VFX-Svit","suite.edition.freemium":"Community Open-Core Edition (Freemium — 16 Studionoder [01]–[16] & Obegränsad Videolängd)","suite.edition.pro":"Pro Studio Edition (allan_ballan_core.enc + EZ [17] Multitrack Timeline & Vibe-Movie Studio)","suite.pro_upgrade_hook":"🔓 [EZ Cinematrix 16-Noders Open-Core] Obegränsad videolängd, EZ [16] Kameravinklar & 40 Hz Sound Pack Lip-Sync Röstbyte aktivt. Uppgradera till EZ Cinematrix PRO (allan_ballan_core.enc) för att låsa upp EZ [17] Multitrack Timeline & Vibe-Movie Studio (6-spårs NLE V1–V3 / A1–A3), Sovereign Regissörsmatris & 2-Personers Dialog-Routing.","node.01.title":"🖼️ EZ [01] Cinematrix Canvas & Aspekt-Ingest","node.02.title":"🧠 EZ [02] Cinematrix Qwen3-VL Master Tidslinje-Kompilator","node.03.title":"🧬 EZ [03] Cinematrix Bildmodell & Dual-Stage LoRA-Stacker","node.04.title":"🎨 EZ [04] Cinematrix Multi-Arch Keyframe-Sampler","node.05.title":"🎞️ EZ [05] Cinematrix Videomodell & Dual-Slot LoRA-Stacker","node.06.title":"🎬 EZ [06] Cinematrix Video Director & Multi-Fönster Tidslinje","node.07.title":"⚡ EZ [07] Cinematrix Joint Audio-Video Sampler & PRISM-Lås","node.08.title":"🏛️ EZ [08] Cinematrix Cinema Vault, 4x➔2x Upscaler & RIFE Master","node.09.title":"🩺 EZ [09] Cinematrix Neural Anatomi- & Pose-Docka","node.10.title":"🌐 EZ [10] Cinematrix Civitai & Modell-Hub Controller","node.11.title":"📝 EZ [11] Cinematrix Studio-Anteckningar, How-To & Handbok","node.12.title":"🎵 EZ [12] Cinematrix Suno Musikvideo & Whisper ASR-Studio","node.13.title":"🖼️ EZ [13] Cinematrix Omni-Reference 5-Slots Bildladdare & Kontrollstudio","node.14.title":"🎛️ EZ [14] Cinematrix Pipeline Switchboard & Snabb-Bypass","node.15.title":"📦 EZ [15] Cinematrix RefPack-Byggare","node.16.title":"🎥 EZ [16] Cinematrix Scen-Täckning & Kameravinklar","switchboard.title":"🎛️ EZ [14] PIPELINE FJÄRRKONTROLL // SNABB-BYPASS","widget.content_rating_mode":"innehållsläge (SFW / Uncensored / NSFW)","widget.production_mode":"produktionsläge (I2VA / REF2VA / T2VA)","widget.i2i_denoise":"i2i_denoise (Bildtrohet — 0.01-steg)","widget.handoff_percent":"handoff_percent (Steg 1➔2 Handoff % — 0.01-steg)","widget.stage3_handoff_percent":"stage3_handoff_percent (Steg 2➔3 Handoff % — 0.01-steg)","widget.subject_stance_posture":"subject_stance_posture (Kroppshållning & Scen)","widget.body_choreography_preset":"body_choreography_preset (Rörelseschema & Dans)","widget.camera_trajectory_arc":"camera_trajectory_arc (Kamerabana & Höjdåkning)","widget.enable_style_lora_1":"aktivera_style_lora_1","widget.enable_style_lora_2":"aktivera_style_lora_2","widget.enable_style_lora_3":"aktivera_style_lora_3","widget.enable_style_lora_4":"aktivera_style_lora_4","widget.style_clip_strength_1":"style_clip_styrka_1 (CLIP)","widget.style_clip_strength_2":"style_clip_styrka_2 (CLIP)","widget.style_clip_strength_3":"style_clip_styrka_3 (CLIP)","widget.style_clip_strength_4":"style_clip_styrka_4 (CLIP)","widget.enable_turbo_lora":"aktivera_turbo_lora","widget.turbo_acceleration_lora":"turbo_acceleration_lora_LoRA (Steg 2)","widget.turbo_strength":"turbo_styrka","widget.enable_video_lora_1":"aktivera_video_lora_1","widget.enable_video_lora_2":"aktivera_video_lora_2","widget.enable_video_lora_3":"aktivera_video_lora_3","widget.enable_video_lora_4":"aktivera_video_lora_4","widget.enable_video_turbo_lora":"aktivera_video_turbo_lora","widget.video_turbo_lora":"video_turbo_lora_LoRA (4-8 Steg)","widget.video_turbo_strength":"video_turbo_styrka","widget.bgm_underlay_volume_db":"bgm_underlay_volym_db (-24 dB biobädd)","hub.title":"🌐 EZ [10] CIVITAI & MODELL-HUB WEB-STUDIO","hub.open_webwin":"🗖 ÖPPNA WEBBFÖNSTER","hub.tab.stack":"🎛️ Aktiv Stack","hub.tab.local":"🗂️ Lokal Bank","hub.tab.civitai":"🌐 Civitai","hub.tab.downloads":"⬇️ Nerladdningar","hub.tab.recipes":"💾 Recept","hub.tab.settings":"🔑 API & Språk","hub.modal.local":"🗂️ Lokal Modellbank","hub.modal.civitai":"🌐 Civitai Live-Katalog","hub.modal.downloads":"⬇️ Nerladdningar & Kö","hub.modal.recipes":"💾 Recept","hub.modal.settings":"🔑 API, Cache & Språk","hub.modal.fullscreen":"⛶ FULLSKÄRM","hub.modal.restore":"🗗 ÅTERSTÄLL","hub.modal.close":"✕ STÄNG","hub.active_rig":"🎛️ AKTIV RIG & LORA-STACK (LIVE)","hub.arch":"Arkitektur:","hub.strength":"Styrka:","hub.local_btn":"🗂️ Lokal","hub.civitai_btn":"🌐 Civitai","hub.pick_model":"🗂️ Välj Modell","hub.companions":"🧩 Auto-Matchad VAE & CLIP","hub.match_btn":"🔄 Matcha","hub.dl_companions":"⬇️ Ladda ner saknad VAE/CLIP","hub.missing":"⚠️ Saknas","hub.none_selected":"— Ingen vald (Klicka för att välja) —","hub.search_placeholder":"Fritextsök på Civitai...","hub.local_search_placeholder":"Filtrera installerade filer i ComfyUI...","hub.search_btn":"🔍 SÖK","hub.scan_btn":"🔄 Skanna","hub.dl_only":"⬇️ Ladda ner","hub.send_to_slot":"📤 Skicka","hub.dl_activate":"⬇️ Ladda ner","hub.equip_slot":"📤 Skicka","hub.sort.downloads":"🔥 Mest Nedladdade","hub.sort.rated":"⭐ Högst Betyg","hub.sort.newest":"🆕 Senaste","hub.save_recipe":"💾 Spara Aktiv Rig","hub.TriggerWords":"Trigger Words (Auto-injiceras i [03] & [05]):","hub.ready":"Redo i Civitai Controller Web-Studio","hub.modality_lock_footer":"🔒 Modality-Lock Aktiv: IMAGE (KREA2/Flux) ⇄ VIDEO (MiniMax H3/Wan) strikt separerade","vault.archived":"Arkiverad","vault.plays_in_07":"➔ Spelas i [07] Sampler","vault.open_master":"⬇ ÖPPNA MASTER","suno.title":"🎵 EZ [12] SUNO MUSIKVIDEO & WHISPER ASR-STUDIO","omni.title":"🖼️ EZ [13] OMNI-REFERENCE 5-SLOTS KONTROLLSTUDIO","flowchart.title":"🗺️ EZ CINEMATRIX CORE — KOPPLINGSGUIDE & FLÖDESSCHEMA","menu.flowchart":"🗺️ Visa EZ Cinematrix Flödesschema & Kopplingsguide","menu.autowire":"⚡ Auto-Skapa & Koppla hela EZ Cinematrix-flödet (1-Klick)","note.title":"📝 EZ [11] STUDIO ANTECKNINGAR, HOW-TO & MODELL-HANDBOK","note.open_webwin":"🗖 ÖPPNA HANDBOKSFÖNSTER","note.tab.howto":"🗺️ How-To Flöde","note.tab.suno":"🎵 Suno MV [12]","note.tab.models":"🧬 Modeller & LoRA","note.tab.prism_recipes":"⚗️ PRISM Recept","note.tab.upscale":"🚀 4x/1x Upscale","note.tab.tips":"💡 Tips & Ljud","note.tab.omniref":"🖼️ Omni [13/14]","note.tab.basics":"🎓 Basics & Foundry","note.tab.changelog":"📜 Changelog","note.tab.compiled":"📄 Text-Utgång","note.tab.custom":"📝 Anteckningar","note.placeholder":"Skriv egna projekt-anteckningar, seeds eller prompt-idéer här...","pill.hub_sending":"⚡ HUB SÄNDER","pill.hub_idle":"💤 HUB PASSIV","pill.hub_override":"⚠️ [10] OVERRIDE AKTIV","pill.local_wins":"🛡️ LOKALA VAL VINNER","omni.slot1_header":"[1] HUVUDBILD // INPAINT / KEYPOINT-173 / CANNY / MATTE","omni.slot2_header":"[2] PERSON // REACTOR ONNX / KREA2 ADETAILER FACE-PASS","omni.slot3_header":"[3] KLÄDER // QWEN3-VL OUTFIT & MATERIAL GUIDE (ZERO COLLAGE)","omni.slot4_header":"[4] BAKGRUND // DEPTH-ANYTHING / MIDAS / VLM MILJÖGUIDE","omni.slot5_header":"[5] REFERENSVIDEO // MOTION CAPTURE & KINETIC GUIDE","omni.slot1_badge":"[1] HUVUDBILD // MASTER COMPOSITE","omni.slot2_badge":"[2] PERSON","omni.slot3_badge":"[3] KLÄDER","omni.slot4_badge":"[4] BAKGRUND","omni.slot5_badge":"[5] VIDEO","omni.upload_btn":"📂 Ladda upp","omni.empty_slot1":"+ Klicka här eller välj bild ovan — dra ruta för Inpaint-mask","omni.empty_person":"+ Välj / Ladda\nPerson","omni.empty_clothing":"+ Välj / Ladda\nKläder","omni.empty_background":"+ Välj / Ladda\nBakgrund","omni.empty_video":"+ Välj / Ladda\nMP4 / MOV / WEBP","canvas01.preview_title":"🖼️ KÄLLBILD FÖRHANDSVISNING ([01] I2I / I2V)","canvas01.empty_hint":"+ Välj i source_image eller klicka här (choose file to upload)","viewer.keyframe":"🖼️ KEYFRAME","viewer.anatomy_mask":"🧬 ANATOMI-MASK","viewer.show_anatomy_mask":"🧬 VISA ANATOMI-MASK","viewer.master_player":"🎬 SLUTPRODUKT // MASTER VIDEO PLAYER","viewer.save_open_master":"⬇ SPARA / ÖPPNA MASTER","viewer.window":"FÖNSTER","viewer.step":"STEG","qwen.neg_drawer_title":"🛡️ NEGATIVE PROMPT","qwen.neg_hidden":"DOLD — KLICKA FÖR ATT VISA / REDIGERA","qwen.neg_open":"ÖPPEN","qwen.neg_auto":"⚡ AUTO","qwen.neg_manual":"🔒 MANUELL OVERRIDE","qwen.neg_lock_edit":"🔒 Lås för redigering","qwen.neg_reset_auto":"↺ Återställ till Auto","suno.build_mv_btn":"🎬 Skapa MV-Prompt ➔ [02]","suno.story_mv":"🎬 Story-MV (Scenväxlingar)","suno.scene_mv":"🎤 Scen-MV (Låst Kamera)","suno.ready":"REDO","suno.bypass_badge":"🔇 BYPASS AKTIV (0% LJUD)","switchboard.remote_header":"🎛️ PIPELINE FJÄRRKONTROLL","switchboard.mode_img":"🖼️ ENDAST BILD","switchboard.mode_full":"🎬 FULL STUDIO","switchboard.mode_vid":"🎞️ ENDAST VIDEO","switchboard.active_count":"AKTIVA","switchboard.bypass_count":"BYPASS","picker.filter_placeholder":"Filtrera lista...","picker.none_selected":"Ingen referens (None)","picker.empty_list":"Inga matchande filer i ComfyUI/input","demo.02.user_input":"En filmisk krigare som står på en neonskimrande regnig innergård.","demo.11.custom_notes":"🎬 Studio-Anteckningar / v3.10.20 & Open-Core v1.5.21 Tips & Tricks:\n- NYTT! 🎥 EZ [16] Kameravinklar & 40 Hz Sound Pack Lip-Sync Röstbyte: Skapa närbilder, OTS och röstbyten i 1-pass med dynamisk VRAM-budgetering.\n- 🔁 Samtidigt H3-Tal + -24.0 dB BGM-Loop & Synkad Video/Ljud Fade-Out ([02]/[12] ➔ [08]): Välj 'sfx_speech_and_bgm_underlay' i [02] + ladda t.ex. ett 15s musikklipp i [12] ('Local Audio File' + 'Cinematic_Story_Soundtrack' + 'Sync Audio Slice to Timeline [02]') för 0.75s cosinus-crossfade-loop på fast -24.0 dB biobädd ('bgm_underlay_volume_db', noll pumpande lock-effekt) under H3-tal; skriv 'fades out' / 'tonar ut' i sista shotet för synkad fade-to-black & ljud-fade.\n- 🎭 Obrutna Monologer, Sorg-Skydd & Voice LoRA ([02]/[05]/[06]): Välj 'continuous_one_shot' mot ofrivilliga '[SCENE CUT]'-hopp; undvik 'smile'/'half-smile'/'coughs' i sorgsna scener ('somber_anti_laugh_guard'); kör Voice LoRA (~7-8 epoker) med Audio=1.00, Video=0.00 i [05] (håll visuella merges på Audio=0.00, local_priority).\n- 💡 Slot [5] Video ([13]) & SeedVR2 ([08]): Välj 'VLM_Action_And_Event_To_Prompt_Only' (0% pixelblödning) + 'slot5_timeline_entry_sec' & 3D Pose-Bridge; kör SeedVR2 (4n+1 före RIFE 2x, Safetensors > GGUF, enable_frequency_polish = false standard).","demo.12.song_style_tags":"mörk cyberpunk-synthwave, kraftfull kvinnlig sång, tung subbas, 124 bpm","demo.16.focus_subject_or_action":"karaktärens ögon, subtilt känslouttryck och omgivande ljusreflektioner","mp.drawer_title":"📋 MULTI-PROMPT & SCEN-SEKVENSERARE","mp.add_scene":"+ Ny Scen","mp.paste_list":"📋 Klistra in lista","mp.run_seq":"▶ Kör Sekvens (1-Klick)","mp.stop_seq":"⏹ Avbryt","mp.stitch_master":"🎬 Sy ihop Master MP4","mp.rerun_scene":"🔄 Kör om","mp.cont_start":"Start","mp.cont_seamless":"🔗 Sista Ruta + RefPack","mp.cont_hardcut":"✂️ Hårt Klipp · Bara RefPack","mp.cont_standalone":"Fristående","mp.mode_image":"🖼️ Bild-Batch","mp.mode_video":"🎬 Långfilm Video","mp.import_json":"📂 Importera","mp.export_json":"💾 Exportera"},"ZH":{"suite.name":"EZ Cinematrix Core v3.10 — 虚拟制片与生成式视觉特效套件","suite.edition.freemium":"社区开源版 (Freemium — 16 个工作室节点 [01]–[16] 与无限时长)","suite.edition.pro":"专业工作室版 (allan_ballan_core.enc + EZ [17] 多轨时间轴与 Vibe-Movie 制片中心)","suite.pro_upgrade_hook":"🔓 [EZ Cinematrix 16节点开源版] 无限视频时长、EZ [16] 镜头机位覆盖与 40 Hz 声音包口型换声已激活。升级至 EZ Cinematrix PRO (allan_ballan_core.enc) 可解锁 EZ [17] 六轨多机位时间轴与 Vibe-Movie 自动编剧系统、主权导演矩阵及双人智能切镜。","node.01.title":"🖼️ EZ [01] 画布与画幅输入中心","node.02.title":"🧠 EZ [02] Qwen3-VL 主时间轴与分镜编译器","node.03.title":"🧬 EZ [03] 图像主模型与双阶段 LoRA 堆栈器","node.04.title":"🎨 EZ [04] 多架构关键帧采样器","node.05.title":"🎞️ EZ [05] 视频主模型与双槽位 LoRA 堆栈器","node.06.title":"🎬 EZ [06] 视频导演与多窗口时间轴调度器","node.07.title":"⚡ EZ [07] 音视频联合采样器与 PRISM 频谱锁","node.08.title":"🏛️ EZ [08] 主母带影院库、4x➔2x 超分与 RIFE 插帧","node.09.title":"🩺 EZ [09] 神经解剖与骨骼姿态扩展坞","node.10.title":"🌐 EZ [10] Civitai 与本地模型中心控制器","node.11.title":"📝 EZ [11] 工作室笔记、操作指南与模型手册","node.12.title":"🎵 EZ [12] Suno 音乐视频与 Whisper 语音识别工作室","node.13.title":"🖼️ EZ [13] 全能五槽位参考图加载与控制中心","node.14.title":"🎛️ EZ [14] 流程总控台与快速旁路控制器 (Switchboard)","node.15.title":"📦 EZ [15] 多模态参考包构建器 (RefPack Builder)","node.16.title":"🎥 EZ [16] 场景多机位覆盖与镜头角度重构","switchboard.title":"🎛️ EZ [14] 流程总控遥控器 // 快速旁路 (BYPASS)","widget.content_rating_mode":"内容分级模式 (SFW / 无审查艺术 / NSFW)","widget.production_mode":"视频生成模式 (I2VA / REF2VA / T2VA)","widget.i2i_denoise":"i2i_denoise (图生图重绘幅度 — 0.01步进)","widget.handoff_percent":"handoff_percent (阶段1➔2交接% — 0.01步进)","widget.stage3_handoff_percent":"stage3_handoff_percent (阶段2➔3交接% — 0.01步进)","widget.subject_stance_posture":"subject_stance_posture (角色姿态与场景调度)","widget.body_choreography_preset":"body_choreography_preset (动作编排与舞蹈)","widget.camera_trajectory_arc":"camera_trajectory_arc (镜头轨迹与升降弧线)","widget.enable_style_lora_1":"启用风格_LoRA_1","widget.enable_style_lora_2":"启用风格_LoRA_2","widget.enable_style_lora_3":"启用风格_LoRA_3","widget.enable_style_lora_4":"启用风格_LoRA_4","widget.style_clip_strength_1":"风格_CLIP_强度_1","widget.style_clip_strength_2":"风格_CLIP_强度_2","widget.style_clip_strength_3":"风格_CLIP_强度_3","widget.style_clip_strength_4":"风格_CLIP_强度_4","widget.enable_turbo_lora":"启用加速_Turbo_LoRA","widget.turbo_acceleration_lora":"二阶段加速_Turbo_LoRA","widget.turbo_strength":"Turbo_加速强度","widget.enable_video_lora_1":"启用视频_LoRA_1","widget.enable_video_lora_2":"启用视频_LoRA_2","widget.enable_video_lora_3":"启用视频_LoRA_3","widget.enable_video_lora_4":"启用视频_LoRA_4","widget.enable_video_turbo_lora":"启用视频_Turbo_LoRA","widget.video_turbo_lora":"视频_Turbo_LoRA (4-8步)","widget.video_turbo_strength":"视频_Turbo_强度","widget.bgm_underlay_volume_db":"背景配乐铺底音量_dB (-24 dB 影院静态铺底)","hub.title":"🌐 EZ [10] CIVITAI 与模型中心 WEB 工作室","hub.open_webwin":"🗖 打开 WEB 窗口","hub.tab.stack":"🎛️ 当前堆栈","hub.tab.local":"🗂️ 本地模型库","hub.tab.civitai":"🌐 Civitai","hub.tab.downloads":"⬇️ 下载队列","hub.tab.recipes":"💾 预设配方","hub.tab.settings":"🔑 API 与语言","hub.modal.local":"🗂️ 本地模型与 LoRA 库","hub.modal.civitai":"🌐 Civitai 在线目录","hub.modal.downloads":"⬇️ 下载管理器与队列","hub.modal.recipes":"💾 预设配方","hub.modal.settings":"🔑 API、缓存与语言","hub.modal.fullscreen":"⛶ 全屏显示","hub.modal.restore":"🗗 还原窗口","hub.modal.close":"✕ 关闭","hub.active_rig":"🎛️ 当前模型与 LORA 堆栈 (实时)","hub.arch":"基础架构:","hub.strength":"权重强度:","hub.local_btn":"🗂️ 本地","hub.civitai_btn":"🌐 Civitai","hub.pick_model":"🗂️ 选择模型","hub.companions":"🧩 自动匹配 VAE 与 CLIP","hub.match_btn":"🔄 匹配检测","hub.dl_companions":"⬇️ 下载缺失 VAE/CLIP","hub.missing":"⚠️ 缺失","hub.none_selected":"— 未选择 (点击选择) —","hub.search_placeholder":"在 Civitai 上搜索模型或 LoRA...","hub.local_search_placeholder":"筛选 ComfyUI 已安装模型...","hub.search_btn":"🔍 搜索","hub.scan_btn":"🔄 重新扫描","hub.dl_only":"⬇️ 下载","hub.send_to_slot":"📤 发送至槽位","hub.dl_activate":"⬇️ 下载并启用","hub.equip_slot":"💉 槽位","hub.sort.downloads":"🔥 最多下载","hub.sort.rated":"⭐ 最高评分","hub.sort.newest":"🆕 最新发布","hub.save_recipe":"💾 保存当前配方","hub.TriggerWords":"触发词 Trigger Words (自动注入 [03] 与 [05]):","hub.ready":"Civitai 控制器 Web 工作室已就绪","hub.modality_lock_footer":"🔒 模态锁已激活: 图像 (KREA2/Flux) ⇄ 视频 (MiniMax H3/Wan) 严格隔离","vault.archived":"已归档","vault.plays_in_07":"➔ 在 [07] 采样器中播放","vault.open_master":"⬇ 打开母版视频","suno.title":"🎵 EZ [12] SUNO 音乐视频与 WHISPER 语音识别工作室","omni.title":"🖼️ EZ [13] 全能五槽位多参考图控制中心","flowchart.title":"🗺️ EZ CINEMATRIX CORE — 节点连线指南与流程图","menu.flowchart":"🗺️ 显示 EZ Cinematrix 流程图与连线指南","menu.autowire":"⚡ 一键自动创建并连接完整 EZ Cinematrix 工作流","note.title":"📝 EZ [11] 工作室笔记、操作指南与模型手册","note.open_webwin":"🗖 打开手册窗口","note.tab.howto":"🗺️ 连线与操作指南","note.tab.suno":"🎵 Suno MV [12]","note.tab.models":"🧬 模型与 LoRA 技巧","note.tab.prism_recipes":"⚗️ PRISM 融合配方","note.tab.upscale":"🚀 4x/1x 超分与皮肤细节","note.tab.tips":"💡 实用技巧与音频","note.tab.omniref":"🖼️ 五槽参考 [13/14]","note.tab.basics":"🎓 基础与 Foundry","note.tab.changelog":"📜 更新日志","note.tab.compiled":"📄 文本输出","note.tab.custom":"📝 自定义笔记","note.placeholder":"在此输入项目笔记、随机种子 (Seed) 或提示词灵感...","pill.hub_sending":"⚡ 模型中心发送中","pill.hub_idle":"💤 模型中心待机","pill.hub_override":"⚠️ [10] 远程覆盖已激活","pill.local_wins":"🛡️ 本地选择优先","omni.slot1_header":"[1] 主参考图 // 局部重绘 / 173骨骼关键点 / 边缘线稿 / 抠图","omni.slot2_header":"[2] 角色人脸 // REACTOR ONNX / KREA2 面部精修通道","omni.slot3_header":"[3] 服装穿搭 // QWEN3-VL 服饰与材质引导 (零拼贴伪影)","omni.slot4_header":"[4] 环境背景 // DEPTH-ANYTHING / MIDAS / VLM 场景引导","omni.slot5_header":"[5] 参考视频 // 3D 动作捕捉与运动轨迹引导","omni.slot1_badge":"[1] 主参考图 // 主合成画布","omni.slot2_badge":"[2] 角色人脸","omni.slot3_badge":"[3] 服装穿搭","omni.slot4_badge":"[4] 环境背景","omni.slot5_badge":"[5] 参考视频","omni.upload_btn":"📂 上传文件","omni.empty_slot1":"+ 点击此处或在上方选择图像 — 拖拽框选可绘制重绘遮罩","omni.empty_person":"+ 选择 / 上传\n角色人脸","omni.empty_clothing":"+ 选择 / 上传\n服装参考","omni.empty_background":"+ 选择 / 上传\n背景环境","omni.empty_video":"+ 选择 / 上传\nMP4 / MOV / WEBP","canvas01.preview_title":"🖼️ 源图像预览 ([01] 图生图 / 图生视频)","canvas01.empty_hint":"+ 在 source_image 中选择或点击此处上传文件","viewer.keyframe":"🖼️ 关键帧预览","viewer.anatomy_mask":"🧬 解剖遮罩","viewer.show_anatomy_mask":"🧬 显示解剖遮罩","viewer.master_player":"🎬 最终成片 // 母版视频播放器","viewer.save_open_master":"⬇ 保存 / 打开母版","viewer.window":"窗口","viewer.step":"步数","qwen.neg_drawer_title":"🛡️ 负面提示词","qwen.neg_hidden":"已折叠 — 点击查看 / 编辑","qwen.neg_open":"已展开","qwen.neg_auto":"⚡ 自动编译","qwen.neg_manual":"🔒 手动锁定覆盖","qwen.neg_lock_edit":"🔒 锁定并手动编辑","qwen.neg_reset_auto":"↺ 恢复自动生成","suno.build_mv_btn":"🎬 生成 MV 提示词 ➔ [02]","suno.story_mv":"🎬 叙事 MV (多场景切换)","suno.scene_mv":"🎤 舞台 MV (固定机位)","suno.ready":"就绪","suno.bypass_badge":"🔇 旁路已激活 (0% 音频)","switchboard.remote_header":"🎛️ 流程远程总控台","switchboard.mode_img":"🖼️ 仅生成图像","switchboard.mode_full":"🎬 完整制片流程","switchboard.mode_vid":"🎞️ 仅生成视频","switchboard.active_count":"已启用","switchboard.bypass_count":"已旁路","picker.filter_placeholder":"筛选文件列表...","picker.none_selected":"无参考文件 (None)","picker.empty_list":"ComfyUI/input 中没有匹配的文件","demo.02.user_input":"一名电影质感的武士伫立在霓虹闪烁的雨夜庭院中。","demo.11.custom_notes":"🎬 工作室笔记 / v3.10.20 与开源版 v1.5.21 实用技巧:\n- 新增! 🎥 EZ [16] 场景多机位与 40 Hz 声音包口型换声: 支持特写、过肩镜头及单通音色替换，配备动态显存预算保护。\n- 🔁 H3 对白与 -24.0 dB 配乐同时混音循环及音画同步淡出 ([02]/[12] ➔ [08]): 在 [02] 选 'sfx_speech_and_bgm_underlay' 并在 [12] 加载 15s 等短音乐 ('Local Audio File' + 'Cinematic_Story_Soundtrack' + 'Sync Audio Slice to Timeline [02]')，自动以 0.75s 余弦交叉淡化循环并以静态 -24.0 dB 影院铺底 ('bgm_underlay_volume_db'，零侧链抽吸闷盖感) 铺在 H3 对白下方；尾镜头写 'fades out' / 'fade to black' 即可同步画面黑场与音频淡出。\n- 🎭 一镜到底独白、悲伤防笑护盾与语音 LoRA ([02]/[05]/[06]): 独白选 'continuous_one_shot' 防止景别切换触发 '[SCENE CUT]' 跳切；悲伤戏勿写 'smile'/'half-smile'/'coughs' ('somber_anti_laugh_guard' 自动防笑)；H3 语音 LoRA (~7-8 epochs) 在 [05] 设为 Audio=1.00, Video=0.00 (纯视觉融合包保持 Audio=0.00, local_priority)。\n- 💡 槽位 [5] 视频 ([13]) 与 SeedVR2 ([08]): 可选 'VLM_Action_And_Event_To_Prompt_Only' (0% 像素污染) + 定时切入与 3D 姿态桥接；[08] 原生 SeedVR2 (RIFE 2x 前 4n+1 窗口，Safetensors > GGUF，默认 enable_frequency_polish = false)。","demo.12.song_style_tags":"暗黑赛博朋克合成器浪潮, 强力女声主唱, 浑厚超低音, 124 bpm","demo.16.focus_subject_or_action":"角色双眼特写、细腻微表情变化与环境光影反射","mp.drawer_title":"📋 多提示词与分镜序列器","mp.add_scene":"+ 添加分镜","mp.paste_list":"📋 粘贴列表","mp.run_seq":"▶ 一键运行序列","mp.stop_seq":"⏹ 停止","mp.stitch_master":"🎬 合成母版 MP4","mp.rerun_scene":"🔄 重跑","mp.cont_start":"起始","mp.cont_seamless":"🔗 尾帧衔接 + RefPack","mp.cont_hardcut":"✂️ 硬切 · 仅锁定 RefPack","mp.cont_standalone":"独立分镜","mp.mode_image":"🖼️ 批量出图","mp.mode_video":"🎬 长片视频","mp.import_json":"📂 导入","mp.export_json":"💾 导出"},"JA":{"suite.name":"EZ Cinematrix Core v3.10 — バーチャルプロダクション & 生成VFXスイート","suite.edition.freemium":"コミュニティ版 (Freemium — 16スタジオノード [01]–[16]・時間無制限)","suite.edition.pro":"Proスタジオ版 (allan_ballan_core.enc + EZ [17] マルチトラック & Vibe-Movie スタジオ)","suite.pro_upgrade_hook":"🔓 [EZ Cinematrix 16ノード Open-Core] 無制限動画尺、EZ [16] カメラアングル展開 & 40 Hz サウンドパック口パク声質変換が有効です。EZ Cinematrix PRO (allan_ballan_core.enc) にアップグレードすると EZ [17] 6トラックNLE & Vibe-Movie自動脚本スタジオ、Sovereign監督マトリクスが解放されます。","node.01.title":"🖼️ EZ [01] キャンバス & アスペクト比インジェスト","node.02.title":"🧠 EZ [02] Qwen3-VL マスタータイムラインコンパイラ","node.03.title":"🧬 EZ [03] 画像モデル & 2段階LoRAスタッカー","node.04.title":"🎨 EZ [04] マルチアーチ キーフレームサンプラー","node.05.title":"🎞️ EZ [05] 動画モデル & デュアルスロットLoRAスタッカー","node.06.title":"🎬 EZ [06] ビデオディレクター & マルチウィンドウタイムライン","node.07.title":"⚡ EZ [07] 音声・動画統合サンプラー & PRISMロック","node.08.title":"🏛️ EZ [08] シネマボールト・4x➔2x超解像 & RIFEマスター","node.09.title":"🩺 EZ [09] ニューラル解剖学 & ポーズドック","node.10.title":"🌐 EZ [10] Civitai & モデルハブコントローラー","node.11.title":"📝 EZ [11] スタジオノート・操作ガイド & モデルハンドブック","node.12.title":"🎵 EZ [12] Sunoミュージックビデオ & Whisper音声認識スタジオ","node.13.title":"🖼️ EZ [13] Omni-Reference 5スロット画像ロード & 制御スタジオ","node.14.title":"🎛️ EZ [14] パイプライン・スイッチボード & 高速バイパスリモコン","node.15.title":"📦 EZ [15] マルチモーダル参照パックビルダー (RefPack)","node.16.title":"🎥 EZ [16] シーンカバレッジ & マルチカメラアングル","switchboard.title":"🎛️ EZ [14] パイプラインリモコン // 高速バイパス","widget.content_rating_mode":"コンテンツモード (SFW / 無検閲アート / NSFW)","widget.production_mode":"生成モード (I2VA / REF2VA / T2VA)","widget.i2i_denoise":"i2i_denoise (元画像維持度 — 0.01刻み)","widget.handoff_percent":"handoff_percent (Stage 1➔2 移行% — 0.01刻み)","widget.stage3_handoff_percent":"stage3_handoff_percent (Stage 2➔3 移行% — 0.01刻み)","widget.subject_stance_posture":"subject_stance_posture (姿勢 & シーン構成)","widget.body_choreography_preset":"body_choreography_preset (モーション & ダンス振付)","widget.camera_trajectory_arc":"camera_trajectory_arc (カメラ軌道 & 高低アーク)","widget.enable_style_lora_1":"スタイルLoRA_1を有効化","widget.enable_style_lora_2":"スタイルLoRA_2を有効化","widget.enable_style_lora_3":"スタイルLoRA_3を有効化","widget.enable_style_lora_4":"スタイルLoRA_4を有効化","widget.style_clip_strength_1":"スタイルCLIP強度_1","widget.style_clip_strength_2":"スタイルCLIP強度_2","widget.style_clip_strength_3":"スタイルCLIP強度_3","widget.style_clip_strength_4":"スタイルCLIP強度_4","widget.enable_turbo_lora":"Turbo_LoRAを有効化","widget.turbo_acceleration_lora":"Stage 2 Turbo加速LoRA","widget.turbo_strength":"Turbo強度","widget.enable_video_lora_1":"動画LoRA_1を有効化","widget.enable_video_lora_2":"動画LoRA_2を有効化","widget.enable_video_lora_3":"動画LoRA_3を有効化","widget.enable_video_lora_4":"動画LoRA_4を有効化","widget.enable_video_turbo_lora":"動画Turbo_LoRAを有効化","widget.video_turbo_lora":"動画Turbo_LoRA (4-8ステップ)","widget.video_turbo_strength":"動画Turbo強度","widget.bgm_underlay_volume_db":"BGMアンダーレイ音量_dB (-24 dB 固定シネマベッド)","hub.title":"🌐 EZ [10] CIVITAI & モデルハブ WEBスタジオ","hub.open_webwin":"🗖 WEBスタジオを開く","hub.tab.stack":"🎛️ アクティブ構成","hub.tab.local":"🗂️ ローカルモデル庫","hub.tab.civitai":"🌐 Civitai","hub.tab.downloads":"⬇️ ダウンロード","hub.tab.recipes":"💾 レシピ","hub.tab.settings":"🔑 API & 言語設定","hub.modal.local":"🗂️ ローカルモデルバンク","hub.modal.civitai":"🌐 Civitai ライブカタログ","hub.modal.downloads":"⬇️ ダウンロード & キュー","hub.modal.recipes":"💾 レシピ","hub.modal.settings":"🔑 API・キャッシュ & 言語","hub.modal.fullscreen":"⛶ 全画面表示","hub.modal.restore":"🗗 元に戻す","hub.modal.close":"✕ 閉じる","hub.active_rig":"🎛️ アクティブリグ & LORAスタック (LIVE)","hub.arch":"アーキテクチャ:","hub.strength":"強度:","hub.local_btn":"🗂️ ローカル","hub.civitai_btn":"🌐 Civitai","hub.pick_model":"🗂️ モデルを選択","hub.companions":"🧩 自動一致 VAE & CLIP","hub.match_btn":"🔄 自動照合","hub.dl_companions":"⬇️ 不足しているVAE/CLIPを取得","hub.missing":"⚠️ 未検出","hub.none_selected":"— 未選択 (クリックして選択) —","hub.search_placeholder":"CivitaiでモデルやLoRAを検索...","hub.local_search_placeholder":"ComfyUI内の導入済みファイルを検索...","hub.search_btn":"🔍 検索","hub.scan_btn":"🔄 再スキャン","hub.dl_only":"⬇️ ダウンロード","hub.send_to_slot":"📤 スロットへ送信","hub.dl_activate":"⬇️ DLして有効化","hub.equip_slot":"📤 スロットへ送信","hub.sort.downloads":"🔥 ダウンロード順","hub.sort.rated":"⭐ 高評価順","hub.sort.newest":"🆕 新着順","hub.save_recipe":"💾 現在の構成を保存","hub.TriggerWords":"トリガーワード ([03] & [05] へ自動注入):","hub.ready":"Civitai Controller Webスタジオ準備完了","hub.modality_lock_footer":"🔒 モダリティロック有効: 画像 (KREA2/Flux) ⇄ 動画 (MiniMax H3/Wan) 完全分離","vault.archived":"アーカイブ済","vault.plays_in_07":"➔ [07] サンプラーで再生中","vault.open_master":"⬇ マスター動画を開く","suno.title":"🎵 EZ [12] SUNO ミュージックビデオ & WHISPER 音声認識スタジオ","omni.title":"🖼️ EZ [13] OMNI-REFERENCE 5スロット画像制御スタジオ","flowchart.title":"🗺️ EZ CINEMATRIX CORE — 配線ガイド & フローチャート","menu.flowchart":"🗺️ EZ Cinematrix 配線ガイド & フローチャートを表示","menu.autowire":"⚡ EZ Cinematrix 全ノードをワンクリック自動構築・配線","note.title":"📝 EZ [11] スタジオノート・操作ガイド & モデルハンドブック","note.open_webwin":"🗖 ハンドブックウィンドウを開く","note.tab.howto":"🗺️ 配線 & 使い方","note.tab.suno":"🎵 Suno MV [12]","note.tab.models":"🧬 モデル & LoRA","note.tab.prism_recipes":"⚗️ PRISM レシピ","note.tab.upscale":"🚀 4x/1x 超解像","note.tab.tips":"💡 調整のコツ & 音声","note.tab.omniref":"🖼️ Omni [13/14]","note.tab.basics":"🎓 基礎 & Foundry","note.tab.changelog":"📜 更新履歴","note.tab.compiled":"📄 テキスト出力","note.tab.custom":"📝 カスタムメモ","note.placeholder":"プロジェクトのメモ、シード値、プロンプトのアイデアをここに記入...","pill.hub_sending":"⚡ ハブ送信中","pill.hub_idle":"💤 ハブ待機中","pill.hub_override":"⚠️ [10] 上書き有効","pill.local_wins":"🛡️ ローカル設定優先","omni.slot1_header":"[1] メイン画像 // インペイント / 173骨格 / CANNY / マット","omni.slot2_header":"[2] 人物・顔 // REACTOR ONNX / KREA2 顔ディテーラー","omni.slot3_header":"[3] 衣装 // QWEN3-VL 衣装 & 素材ガイド (コラージュ防止)","omni.slot4_header":"[4] 背景 // DEPTH-ANYTHING / MIDAS / VLM 環境ガイド","omni.slot5_header":"[5] 参照動画 // モーションキャプチャ & 動作ガイド","omni.slot1_badge":"[1] メイン画像 // マスター合成","omni.slot2_badge":"[2] 人物・顔","omni.slot3_badge":"[3] 衣装","omni.slot4_badge":"[4] 背景","omni.slot5_badge":"[5] 参照動画","omni.upload_btn":"📂 アップロード","omni.empty_slot1":"+ ここをクリックまたは上で画像を選択 — ドラッグでマスク描画","omni.empty_person":"+ 選択 / 読込\n人物・顔","omni.empty_clothing":"+ 選択 / 読込\n衣装画像","omni.empty_background":"+ 選択 / 読込\n背景画像","omni.empty_video":"+ 選択 / 読込\nMP4 / MOV / WEBP","canvas01.preview_title":"🖼️ 元画像プレビュー ([01] I2I / I2V)","canvas01.empty_hint":"+ source_imageで選択、またはここをクリックしてアップロード","viewer.keyframe":"🖼️ キーフレーム","viewer.anatomy_mask":"🧬 解剖学マスク","viewer.show_anatomy_mask":"🧬 解剖学マスクを表示","viewer.master_player":"🎬 完成マスター // マスター動画プレイヤー","viewer.save_open_master":"⬇ マスターを保存 / 開く","viewer.window":"ウィンドウ","viewer.step":"ステップ","qwen.neg_drawer_title":"🛡️ ネガティブプロンプト","qwen.neg_hidden":"非表示 — クリックして表示 / 編集","qwen.neg_open":"展開中","qwen.neg_auto":"⚡ 自動","qwen.neg_manual":"🔒 手動オーバーライド","qwen.neg_lock_edit":"🔒 手動編集にロック","qwen.neg_reset_auto":"↺ 自動生成に戻す","suno.build_mv_btn":"🎬 MVプロンプト作成 ➔ [02]","suno.story_mv":"🎬 ストーリーMV (カット切替)","suno.scene_mv":"🎤 シーンMV (カメラ固定)","suno.ready":"準備完了","suno.bypass_badge":"🔇 バイパス有効 (音声 0%)","switchboard.remote_header":"🎛️ パイプライン遠隔スイッチボード","switchboard.mode_img":"🖼️ 画像のみ","switchboard.mode_full":"🎬 フルスタジオ","switchboard.mode_vid":"🎞️ 動画のみ","switchboard.active_count":"有効","switchboard.bypass_count":"バイパス","picker.filter_placeholder":"リストを絞り込み...","picker.none_selected":"参照なし (None)","picker.empty_list":"ComfyUI/input に一致するファイルがありません","demo.02.user_input":"ネオンが反射する雨の中庭に佇む、映画的な戦士。","demo.11.custom_notes":"🎬 スタジオノート / v3.10.20 & Open-Core v1.5.21 実践ヒント:\n- 新機能! 🎥 EZ [16] シーンカバレッジ & 40 Hz サウンドパック口パク声質変換: クローズアップやOTS等の別アングル展開と1パス声質変換を動的VRAM保護で実行。\n- 🔁 H3台詞 + -24.0 dB BGM同時ループ & 映像・音声同期フェードアウト ([02]/[12] ➔ [08]): [02] で 'sfx_speech_and_bgm_underlay' を選び [12] で15秒等の短尺曲 ('Local Audio File' + 'Cinematic_Story_Soundtrack' + 'Sync Audio Slice to Timeline [02]') を読込むと 0.75s コサインクロスフェードで自動ループし H3会話の下に固定 -24.0 dB シネマベッド ('bgm_underlay_volume_db'、ポンピング無し) で自然合成。最終カットに 'fades out' / 'fade to black' と書くと暗転と音声フェードが完全同期します。\n- 🎭 ワンカット独白・悲哀シーン防笑保護 & Voice LoRA ([02]/[05]/[06]): 'continuous_one_shot' で '[SCENE CUT]' ジャンプカットを防止。悲しい場面では 'smile'/'half-smile'/'coughs' を避け ('somber_anti_laugh_guard' 有効)、H3 Voice LoRA (~7-8 epochs) は [05] で Audio=1.00, Video=0.00 に設定 (視覚マージは Audio=0.00, local_priority)。\n- 💡 Slot [5] 動画 ([13]) & SeedVR2 ([08]): 'VLM_Action_And_Event_To_Prompt_Only' (混入0%) + 途中開始 & 3Dポーズブリッジ、RIFE 2x 前の 4n+1 SeedVR2 (Safetensors > GGUF, enable_frequency_polish = false 既定)。","demo.12.song_style_tags":"ダークサイバーパンク・シンセウェーブ, 力強い女性ボーカル, 重低音サブベース, 124 bpm","demo.16.focus_subject_or_action":"キャラクターの瞳、繊細な感情表現、周囲の光の反射","mp.drawer_title":"📋 マルチプロンプト＆シーンシーケンサー","mp.add_scene":"+ シーン追加","mp.paste_list":"📋 リスト貼付","mp.run_seq":"▶ シーケンス実行 (1クリック)","mp.stop_seq":"⏹ 停止","mp.stitch_master":"🎬 マスターMP4結合","mp.rerun_scene":"🔄 再実行","mp.cont_start":"開始","mp.cont_seamless":"🔗 最終フレーム + RefPack","mp.cont_hardcut":"✂️ ハードカット · RefPackのみ","mp.cont_standalone":"独立シーン","mp.mode_image":"🖼️ 画像バッチ","mp.mode_video":"🎬 長編動画","mp.import_json":"📂 インポート","mp.export_json":"💾 エクスポート"},"ES":{"suite.name":"EZ Cinematrix Core v3.10 — Suite de Producción Virtual y VFX Generativo","suite.edition.freemium":"Edición Open-Core (Freemium — 16 Nodos de Estudio [01]–[16] y Duración Ilimitada)","suite.edition.pro":"Edición Pro Studio (allan_ballan_core.enc + EZ [17] Estudio Multipista y Vibe-Movie)","suite.pro_upgrade_hook":"🔓 [EZ Cinematrix 16 Nodos Open-Core] Duración ilimitada, EZ [16] Cobertura de Ángulos y Re-Voicing 40 Hz con Lip-Sync activos. Actualiza a EZ Cinematrix PRO (allan_ballan_core.enc) para desbloquear EZ [17] Estudio Multipista NLE de 6 Pistas y Vibe-Movie, Matriz Director Sovereign y Enrutamiento de 2 Hablantes.","node.01.title":"🖼️ EZ [01] Ingesta de Lienzo y Relación de Aspecto","node.02.title":"🧠 EZ [02] Compilador Maestro de Línea de Tiempo Qwen3-VL","node.03.title":"🧬 EZ [03] Modelo de Imagen y Apilador LoRA de Doble Etapa","node.04.title":"🎨 EZ [04] Muestreador Keyframe Multi-Arch","node.05.title":"🎞️ EZ [05] Modelo de Video y Apilador LoRA de Doble Ranura","node.06.title":"🎬 EZ [06] Director de Video y Línea de Tiempo Multi-Ventana","node.07.title":"⚡ EZ [07] Muestreador Conjunto Audio-Video y Bloqueo PRISM","node.08.title":"🏛️ EZ [08] Bóveda de Cine, Escalador 4x➔2x y Master RIFE","node.09.title":"🩺 EZ [09] Puerto de Anatomía Neuronal y Pose","node.10.title":"🌐 EZ [10] Controlador Civitai y Hub de Modelos","node.11.title":"📝 EZ [11] Notas de Estudio, Guía How-To y Manual de Modelos","node.12.title":"🎵 EZ [12] Estudio de Video Musical Suno y Whisper ASR","node.13.title":"🖼️ EZ [13] Estudio de Control y Carga Omni-Reference (5 Ranuras)","node.14.title":"🎛️ EZ [14] Conmutador de Pipeline y Bypass Rápido","node.15.title":"📦 EZ [15] Constructor de RefPacks Multimodales","node.16.title":"🎥 EZ [16] Cobertura de Escena y Ángulos de Cámara","switchboard.title":"🎛️ EZ [14] CONTROL REMOTO DE PIPELINE // BYPASS RÁPIDO","widget.content_rating_mode":"modo_clasificacion (SFW / Sin Censura / NSFW)","widget.production_mode":"modo_produccion (I2VA / REF2VA / T2VA)","widget.i2i_denoise":"i2i_denoise (Fidelidad de Imagen — Paso 0.01)","widget.handoff_percent":"handoff_percent (Transición Etapa 1➔2 % — Paso 0.01)","widget.stage3_handoff_percent":"stage3_handoff_percent (Transición Etapa 2➔3 % — Paso 0.01)","widget.subject_stance_posture":"subject_stance_posture (Postura y Escena)","widget.body_choreography_preset":"body_choreography_preset (Coreografía y Movimiento)","widget.camera_trajectory_arc":"camera_trajectory_arc (Trayectoria y Arco de Cámara)","widget.enable_style_lora_1":"activar_style_lora_1","widget.enable_style_lora_2":"activar_style_lora_2","widget.enable_style_lora_3":"activar_style_lora_3","widget.enable_style_lora_4":"activar_style_lora_4","widget.style_clip_strength_1":"fuerza_style_clip_1 (CLIP)","widget.style_clip_strength_2":"fuerza_style_clip_2 (CLIP)","widget.style_clip_strength_3":"fuerza_style_clip_3 (CLIP)","widget.style_clip_strength_4":"fuerza_style_clip_4 (CLIP)","widget.enable_turbo_lora":"activar_turbo_lora","widget.turbo_acceleration_lora":"turbo_acceleration_lora (Etapa 2)","widget.turbo_strength":"fuerza_turbo","widget.enable_video_lora_1":"activar_video_lora_1","widget.enable_video_lora_2":"activar_video_lora_2","widget.enable_video_lora_3":"activar_video_lora_3","widget.enable_video_lora_4":"activar_video_lora_4","widget.enable_video_turbo_lora":"activar_video_turbo_lora","widget.video_turbo_lora":"video_turbo_lora (4-8 Pasos)","widget.video_turbo_strength":"fuerza_video_turbo","widget.bgm_underlay_volume_db":"volumen_cama_bgm_db (-24 dB cama de cine)","hub.title":"🌐 EZ [10] ESTUDIO WEB CIVITAI Y HUB DE MODELOS","hub.open_webwin":"🗖 ABRIR VENTANA WEB","hub.tab.stack":"🎛️ Pila Activa","hub.tab.local":"🗂️ Banco Local","hub.tab.civitai":"🌐 Civitai","hub.tab.downloads":"⬇️ Descargas","hub.tab.recipes":"💾 Recetas","hub.tab.settings":"🔑 API e Idioma","hub.modal.local":"🗂️ Banco Local de Modelos","hub.modal.civitai":"🌐 Catálogo Civitai en Vivo","hub.modal.downloads":"⬇️ Descargas y Cola","hub.modal.recipes":"💾 Recetas","hub.modal.settings":"🔑 API, Caché e Idioma","hub.modal.fullscreen":"⛶ PANTALLA COMPLETA","hub.modal.restore":"🗗 RESTAURAR","hub.modal.close":"✕ CERRAR","hub.active_rig":"🎛️ RIG ACTIVO Y PILA LORA (EN VIVO)","hub.arch":"Arquitectura:","hub.strength":"Fuerza:","hub.local_btn":"🗂️ Local","hub.civitai_btn":"🌐 Civitai","hub.pick_model":"🗂️ Elegir Modelo","hub.companions":"🧩 VAE y CLIP Emparejados","hub.match_btn":"🔄 Emparejar","hub.dl_companions":"⬇️ Descargar VAE/CLIP faltante","hub.missing":"⚠️ Falta","hub.none_selected":"— Ninguno seleccionado (Clic para elegir) —","hub.search_placeholder":"Buscar en Civitai...","hub.local_search_placeholder":"Filtrar archivos instalados en ComfyUI...","hub.search_btn":"🔍 BUSCAR","hub.scan_btn":"🔄 Escanear","hub.dl_only":"⬇️ Descargar","hub.send_to_slot":"📤 Enviar","hub.dl_activate":"⬇️ Descargar y Activar","hub.equip_slot":"💉 Ranura","hub.sort.downloads":"🔥 Más Descargados","hub.sort.rated":"⭐ Mejor Valorados","hub.sort.newest":"🆕 Más Nuevos","hub.save_recipe":"💾 Guardar Rig Activo","hub.TriggerWords":"Palabras Clave (Inyectadas en [03] y [05]):","hub.ready":"Listo en Civitai Controller Web-Studio","hub.modality_lock_footer":"🔒 Bloqueo de Modalidad Activo: IMAGEN (KREA2/Flux) ⇄ VIDEO (MiniMax H3/Wan) aislados","vault.archived":"Archivado","vault.plays_in_07":"➔ Reproduciendo en [07] Sampler","vault.open_master":"⬇ ABRIR MASTER","suno.title":"🎵 EZ [12] ESTUDIO MUSICAL SUNO Y WHISPER ASR","omni.title":"🖼️ EZ [13] ESTUDIO DE CONTROL OMNI-REFERENCE (5 RANURAS)","flowchart.title":"🗺️ EZ CINEMATRIX CORE — GUÍA DE CONEXIÓN Y DIAGRAMA","menu.flowchart":"🗺️ Mostrar Guía de Conexión EZ Cinematrix","menu.autowire":"⚡ Auto-Crear y Conectar Flujo EZ Cinematrix (1-Clic)","note.title":"📝 EZ [11] NOTAS DE ESTUDIO, GUÍA HOW-TO Y MODELOS","note.open_webwin":"🗖 ABRIR MANUAL","note.tab.howto":"🗺️ Guía How-To","note.tab.suno":"🎵 Suno MV [12]","note.tab.models":"🧬 Modelos y LoRA","note.tab.prism_recipes":"⚗️ Recetas PRISM","note.tab.upscale":"🚀 Escalado 4x/1x","note.tab.tips":"💡 Consejos y Audio","note.tab.omniref":"🖼️ Omni [13/14]","note.tab.basics":"🎓 Bases y Foundry","note.tab.changelog":"📜 Historial","note.tab.compiled":"📄 Salida de Texto","note.tab.custom":"📝 Notas Propias","note.placeholder":"Escribe tus notas de proyecto, semillas o ideas de prompts aquí...","pill.hub_sending":"⚡ HUB ENVIANDO","pill.hub_idle":"💤 HUB INACTIVO","pill.hub_override":"⚠️ [10] ANULACIÓN ACTIVA","pill.local_wins":"🛡️ SELECCIÓN LOCAL GANA","omni.slot1_header":"[1] IMAGEN PRINCIPAL // INPAINT / KEYPOINT-173 / CANNY / MATTE","omni.slot2_header":"[2] PERSONA // REACTOR ONNX / KREA2 ROSTRO ADETAILER","omni.slot3_header":"[3] ROPA // GUÍA DE VESTUARIO Y MATERIAL QWEN3-VL (SIN COLLAGE)","omni.slot4_header":"[4] FONDO // DEPTH-ANYTHING / MIDAS / GUÍA DE ENTORNO VLM","omni.slot5_header":"[5] VIDEO DE REFERENCIA // CAPTURA DE MOVIMIENTO Y GUÍA CINÉTICA","omni.slot1_badge":"[1] IMAGEN PRINCIPAL // COMPOSICIÓN","omni.slot2_badge":"[2] PERSONA","omni.slot3_badge":"[3] ROPA","omni.slot4_badge":"[4] FONDO","omni.slot5_badge":"[5] VIDEO","omni.upload_btn":"📂 Subir","omni.empty_slot1":"+ Haz clic aquí o elige imagen arriba — arrastra un recuadro para máscara Inpaint","omni.empty_person":"+ Elegir / Subir\nPersona","omni.empty_clothing":"+ Elegir / Subir\nRopa","omni.empty_background":"+ Elegir / Subir\nFondo","omni.empty_video":"+ Elegir / Subir\nMP4 / MOV / WEBP","canvas01.preview_title":"🖼️ VISTA PREVIA DE IMAGEN BASE ([01] I2I / I2V)","canvas01.empty_hint":"+ Selecciona en source_image o haz clic aquí para subir archivo","viewer.keyframe":"🖼️ FOTOGRAMA CLAVE","viewer.anatomy_mask":"🧬 MÁSCARA ANATÓMICA","viewer.show_anatomy_mask":"🧬 VER MÁSCARA ANATÓMICA","viewer.master_player":"🎬 PRODUCTO FINAL // REPRODUCTOR MASTER","viewer.save_open_master":"⬇ GUARDAR / ABRIR MASTER","viewer.window":"VENTANA","viewer.step":"PASO","qwen.neg_drawer_title":"🛡️ PROMPT NEGATIVO","qwen.neg_hidden":"OCULTO — CLIC PARA VER / EDITAR","qwen.neg_open":"ABIERTO","qwen.neg_auto":"⚡ AUTO","qwen.neg_manual":"🔒 MANUAL ACTIVO","qwen.neg_lock_edit":"🔒 Bloquear para editar","qwen.neg_reset_auto":"↺ Volver a Auto","suno.build_mv_btn":"🎬 Crear Prompt MV ➔ [02]","suno.story_mv":"🎬 Story-MV (Cambios de Escena)","suno.scene_mv":"🎤 Escena-MV (Cámara Fija)","suno.ready":"LISTO","suno.bypass_badge":"🔇 BYPASS ACTIVO (0% AUDIO)","switchboard.remote_header":"🎛️ CONMUTADOR REMOTO DE PIPELINE","switchboard.mode_img":"🖼️ SOLO IMAGEN","switchboard.mode_full":"🎬 ESTUDIO COMPLETO","switchboard.mode_vid":"🎞️ SOLO VIDEO","switchboard.active_count":"ACTIVOS","switchboard.bypass_count":"BYPASS","picker.filter_placeholder":"Filtrar lista...","picker.none_selected":"Sin referencia (None)","picker.empty_list":"No hay archivos coincidentes en ComfyUI/input","demo.02.user_input":"Un guerrero cinematográfico de pie en un patio bajo lluvia de neón.","demo.11.custom_notes":"🎬 Notas de Estudio / v3.10.20 y Open-Core v1.5.21 Consejos y Trucos:\n- ¡NUEVO! 🎥 EZ [16] Cobertura de Escena y Re-Voicing 40 Hz con Lip-Sync: Genera primeros planos, OTS y cambio de timbre vocal en 1 pase con presupuesto dinámico de VRAM.\n- 🔁 Diálogo H3 + Bucle BGM a -24.0 dB y Fade-Out A/V Sincronizado ([02]/[12] ➔ [08]): Elige 'sfx_speech_and_bgm_underlay' en [02] y carga un clip corto (ej. 15s) en [12] ('Local Audio File' + 'Cinematic_Story_Soundtrack' + 'Sync Audio Slice to Timeline [02]') para bucle con crossfade coseno de 0.75s en cama fija de -24.0 dB ('bgm_underlay_volume_db', cero bombeo) bajo diálogo H3; escribe 'fades out' / 'fade to black' en la toma final para fundido sincronizado de video y audio.\n- 🎭 Monólogos Continuos, Guardia Melancólica y Voice LoRA ([02]/[05]/[06]): Usa 'continuous_one_shot' para evitar saltos '[SCENE CUT]'; omite 'smile'/'half-smile'/'coughs' en escenas tristes ('somber_anti_laugh_guard'); ajusta Voice LoRAs H3 (~7-8 epochs) a Audio=1.00, Video=0.00 en [05] (mezclas visuales en Audio=0.00, local_priority).\n- 💡 Ranura [5] Video ([13]) y SeedVR2 ([08]): Elige 'VLM_Action_And_Event_To_Prompt_Only' (0% sangrado) + entrada temporizada y Puente 3D; SeedVR2 4n+1 antes de RIFE 2x (Safetensors > GGUF, enable_frequency_polish = false por defecto).","demo.12.song_style_tags":"synthwave cyberpunk oscuro, voz femenina potente, subgraves profundos, 124 bpm","demo.16.focus_subject_or_action":"ojos del personaje, expresión emocional sutil y reflejos de luz ambiental","mp.drawer_title":"📋 SECUENCIADOR MULTI-PROMPT Y ESCENAS","mp.add_scene":"+ Nueva Escena","mp.paste_list":"📋 Pegar Lista","mp.run_seq":"▶ Ejecutar Secuencia (1 Clic)","mp.stop_seq":"⏹ Detener","mp.stitch_master":"🎬 Unir Master MP4","mp.rerun_scene":"🔄 Repetir","mp.cont_start":"Inicio","mp.cont_seamless":"🔗 Último Fotograma + RefPack","mp.cont_hardcut":"✂️ Corte Seco · Solo RefPack","mp.cont_standalone":"Independiente","mp.mode_image":"🖼️ Lote de Imágenes","mp.mode_video":"🎬 Video Película","mp.import_json":"📂 Importar","mp.export_json":"💾 Exportar"},"DE":{"suite.name":"EZ Cinematrix Core v3.10 — Virtuelle Produktion & Generative VFX-Suite","suite.edition.freemium":"Community Open-Core Edition (Freemium — 16 Studio-Nodes [01]–[16] & Unbegrenzte Länge)","suite.edition.pro":"Pro Studio Edition (allan_ballan_core.enc + EZ [17] Multitrack-Timeline & Vibe-Movie Studio)","suite.pro_upgrade_hook":"🔓 [EZ Cinematrix 16-Node Open-Core] Unbegrenzte Videolänge, EZ [16] Kamerawinkel-Coverage & 40-Hz Sound-Pack Lip-Sync Re-Voicing aktiv. Upgrade auf EZ Cinematrix PRO (allan_ballan_core.enc) für EZ [17] 6-Spur-Timeline & Vibe-Movie Studio, Sovereign Regie-Matrix & 2-Personen-Dialog-Routing.","node.01.title":"🖼️ EZ [01] Canvas- & Seitenverhältnis-Ingest","node.02.title":"🧠 EZ [02] Qwen3-VL Master-Timeline-Compiler","node.03.title":"🧬 EZ [03] Bildmodell & Dual-Stage LoRA-Stacker","node.04.title":"🎨 EZ [04] Multi-Arch Keyframe-Sampler","node.05.title":"🎞️ EZ [05] Videomodell & Dual-Slot LoRA-Stacker","node.06.title":"🎬 EZ [06] Video Director & Multi-Fenster-Timeline","node.07.title":"⚡ EZ [07] Joint Audio-Video Sampler & PRISM-Sperre","node.08.title":"🏛️ EZ [08] Cinema Vault, 4x➔2x Upscaler & RIFE Master","node.09.title":"🩺 EZ [09] Neuronales Anatomie- & Pose-Dock","node.10.title":"🌐 EZ [10] Civitai & Modell-Hub Controller","node.11.title":"📝 EZ [11] Studio-Notizen, How-To & Modell-Handbuch","node.12.title":"🎵 EZ [12] Suno Musikvideo & Whisper ASR-Studio","node.13.title":"🖼️ EZ [13] Omni-Reference 5-Slot Bildlade- & Kontrollstudio","node.14.title":"🎛️ EZ [14] Pipeline-Switchboard & Schnell-Bypass-Fernbedienung","node.15.title":"📦 EZ [15] Multimodaler RefPack-Builder","node.16.title":"🎥 EZ [16] Szenen-Coverage & Kamerawinkel","switchboard.title":"🎛️ EZ [14] PIPELINE-FERNBEDIENUNG // SCHNELL-BYPASS","widget.content_rating_mode":"inhaltsmodus (SFW / Unzensiert / NSFW)","widget.production_mode":"produktionsmodus (I2VA / REF2VA / T2VA)","widget.i2i_denoise":"i2i_denoise (Bildtreue — 0.01-Schritte)","widget.handoff_percent":"handoff_percent (Stufe 1➔2 Übergabe % — 0.01-Schritte)","widget.stage3_handoff_percent":"stage3_handoff_percent (Stufe 2➔3 Übergabe % — 0.01-Schritte)","widget.subject_stance_posture":"subject_stance_posture (Körperhaltung & Szene)","widget.body_choreography_preset":"body_choreography_preset (Choreografie & Bewegung)","widget.camera_trajectory_arc":"camera_trajectory_arc (Kamerabahn & Höhenbogen)","widget.enable_style_lora_1":"aktiviere_style_lora_1","widget.enable_style_lora_2":"aktiviere_style_lora_2","widget.enable_style_lora_3":"aktiviere_style_lora_3","widget.enable_style_lora_4":"aktiviere_style_lora_4","widget.style_clip_strength_1":"style_clip_staerke_1 (CLIP)","widget.style_clip_strength_2":"style_clip_staerke_2 (CLIP)","widget.style_clip_strength_3":"style_clip_staerke_3 (CLIP)","widget.style_clip_strength_4":"style_clip_staerke_4 (CLIP)","widget.enable_turbo_lora":"aktiviere_turbo_lora","widget.turbo_acceleration_lora":"turbo_acceleration_lora (Stufe 2)","widget.turbo_strength":"turbo_staerke","widget.enable_video_lora_1":"aktiviere_video_lora_1","widget.enable_video_lora_2":"aktiviere_video_lora_2","widget.enable_video_lora_3":"aktiviere_video_lora_3","widget.enable_video_lora_4":"aktiviere_video_lora_4","widget.enable_video_turbo_lora":"aktiviere_video_turbo_lora","widget.video_turbo_lora":"video_turbo_lora (4-8 Schritte)","widget.video_turbo_strength":"video_turbo_staerke","widget.bgm_underlay_volume_db":"bgm_hintergrund_lautstaerke_db (-24 dB Kinobett)","hub.title":"🌐 EZ [10] CIVITAI & MODELL-HUB WEB-STUDIO","hub.open_webwin":"🗖 WEB-FENSTER ÖFFNEN","hub.tab.stack":"🎛️ Aktiver Stack","hub.tab.local":"🗂️ Lokale Bank","hub.tab.civitai":"🌐 Civitai","hub.tab.downloads":"⬇️ Downloads","hub.tab.recipes":"💾 Rezepte","hub.tab.settings":"🔑 API & Sprache","hub.modal.local":"🗂️ Lokale Modellbank","hub.modal.civitai":"🌐 Civitai Live-Katalog","hub.modal.downloads":"⬇️ Downloads & Warteschlange","hub.modal.recipes":"💾 Rezepte","hub.modal.settings":"🔑 API, Cache & Sprache","hub.modal.fullscreen":"⛶ VOLLBILD","hub.modal.restore":"🗗 WIEDERHERSTELLEN","hub.modal.close":"✕ SCHLIESSEN","hub.active_rig":"🎛️ AKTIVES RIG & LORA-STACK (LIVE)","hub.arch":"Architektur:","hub.strength":"Stärke:","hub.local_btn":"🗂️ Lokal","hub.civitai_btn":"🌐 Civitai","hub.pick_model":"🗂️ Modell wählen","hub.companions":"🧩 Automatisch zugeordnete VAE & CLIP","hub.match_btn":"🔄 Prüfen","hub.dl_companions":"⬇️ Fehlende VAE/CLIP laden","hub.missing":"⚠️ Fehlt","hub.none_selected":"— Nicht ausgewählt (Klicken zum Wählen) —","hub.search_placeholder":"Auf Civitai suchen...","hub.local_search_placeholder":"Installierte Dateien in ComfyUI filtern...","hub.search_btn":"🔍 SUCHEN","hub.scan_btn":"🔄 Scannen","hub.dl_only":"⬇️ Laden","hub.send_to_slot":"📤 Senden","hub.dl_activate":"⬇️ Laden & Aktivieren","hub.equip_slot":"💉 Slot","hub.sort.downloads":"🔥 Meiste Downloads","hub.sort.rated":"⭐ Beste Bewertung","hub.sort.newest":"🆕 Neueste","hub.save_recipe":"💾 Aktives Rig speichern","hub.TriggerWords":"Trigger-Wörter (Auto-Injektion in [03] & [05]):","hub.ready":"Bereit im Civitai Controller Web-Studio","hub.modality_lock_footer":"🔒 Modalitäts-Sperre Aktiv: BILD (KREA2/Flux) ⇄ VIDEO (MiniMax H3/Wan) strikt getrennt","vault.archived":"Archiviert","vault.plays_in_07":"➔ Spielt in [07] Sampler","vault.open_master":"⬇ MASTER ÖFFNEN","suno.title":"🎵 EZ [12] SUNO MUSIKVIDEO & WHISPER ASR-STUDIO","omni.title":"🖼️ EZ [13] OMNI-REFERENCE 5-SLOT KONTROLLSTUDIO","flowchart.title":"🗺️ EZ CINEMATRIX CORE — VERKABELUNGSGUIDE & ABLAUFPLAN","menu.flowchart":"🗺️ EZ Cinematrix Ablaufplan & Guide anzeigen","menu.autowire":"⚡ EZ Cinematrix Pipeline automatisch erstellen (1-Klick)","note.title":"📝 EZ [11] STUDIO-NOTIZEN, HOW-TO & MODELL-HANDBUCH","note.open_webwin":"🗖 HANDBUCH ÖFFNEN","note.tab.howto":"🗺️ How-To Ablauf","note.tab.suno":"🎵 Suno MV [12]","note.tab.models":"🧬 Modelle & LoRA","note.tab.prism_recipes":"⚗️ PRISM-Rezepte","note.tab.upscale":"🚀 4x/1x Upscale","note.tab.tips":"💡 Tipps & Audio","note.tab.omniref":"🖼️ Omni [13/14]","note.tab.basics":"🎓 Basics & Foundry","note.tab.changelog":"📜 Änderungsprotokoll","note.tab.compiled":"📄 Textausgabe","note.tab.custom":"📝 Eigene Notizen","note.placeholder":"Eigene Projektnotizen, Seeds oder Prompt-Ideen hier eingeben...","pill.hub_sending":"⚡ HUB SENDET","pill.hub_idle":"💤 HUB BEREIT","pill.hub_override":"⚠️ [10] OVERRIDE AKTIV","pill.local_wins":"🛡️ LOKALE WAHL GEWINNT","omni.slot1_header":"[1] HAUPTBILD // INPAINT / KEYPOINT-173 / CANNY / MATTE","omni.slot2_header":"[2] PERSON // REACTOR ONNX / KREA2 GESICHTS-ADETAILER","omni.slot3_header":"[3] KLEIDUNG // QWEN3-VL OUTFIT- & MATERIALGUIDE (KEINE COLLAGE)","omni.slot4_header":"[4] HINTERGRUND // DEPTH-ANYTHING / MIDAS / VLM UMGEBUNGSGUIDE","omni.slot5_header":"[5] REFERENZVIDEO // MOTION CAPTURE & KINETIK-GUIDE","omni.slot1_badge":"[1] HAUPTBILD // MASTER-COMPOSITE","omni.slot2_badge":"[2] PERSON","omni.slot3_badge":"[3] KLEIDUNG","omni.slot4_badge":"[4] HINTERGRUND","omni.slot5_badge":"[5] VIDEO","omni.upload_btn":"📂 Hochladen","omni.empty_slot1":"+ Hier klicken oder oben Bild wählen — Rahmen ziehen für Inpaint-Maske","omni.empty_person":"+ Wählen / Laden\nPerson","omni.empty_clothing":"+ Wählen / Laden\nKleidung","omni.empty_background":"+ Wählen / Laden\nHintergrund","omni.empty_video":"+ Wählen / Laden\nMP4 / MOV / WEBP","canvas01.preview_title":"🖼️ QUELLBILD-VORSCHAU ([01] I2I / I2V)","canvas01.empty_hint":"+ In source_image wählen oder hier zum Hochladen klicken","viewer.keyframe":"🖼️ KEYFRAME","viewer.anatomy_mask":"🧬 ANATOMIE-MASKE","viewer.show_anatomy_mask":"🧬 ANATOMIE-MASKE ZEIGEN","viewer.master_player":"🎬 ENDPRODUKT // MASTER-VIDEOPLAYER","viewer.save_open_master":"⬇ MASTER SPEICHERN / ÖFFNEN","viewer.window":"FENSTER","viewer.step":"SCHRITT","qwen.neg_drawer_title":"🛡️ NEGATIVER PROMPT","qwen.neg_hidden":"AUSGEBLENDET — KLICKEN ZUM ANZEIGEN / BEARBEITEN","qwen.neg_open":"GEÖFFNET","qwen.neg_auto":"⚡ AUTO","qwen.neg_manual":"🔒 MANUELLER OVERRIDE","qwen.neg_lock_edit":"🔒 Für Bearbeitung sperren","qwen.neg_reset_auto":"↺ Auf Auto zurücksetzen","suno.build_mv_btn":"🎬 MV-Prompt erstellen ➔ [02]","suno.story_mv":"🎬 Story-MV (Szenenwechsel)","suno.scene_mv":"🎤 Szenen-MV (Feste Kamera)","suno.ready":"BEREIT","suno.bypass_badge":"🔇 BYPASS AKTIV (0% AUDIO)","switchboard.remote_header":"🎛️ PIPELINE-FERNSTEUERUNG","switchboard.mode_img":"🖼️ NUR BILD","switchboard.mode_full":"🎬 VOLLES STUDIO","switchboard.mode_vid":"🎞️ NUR VIDEO","switchboard.active_count":"AKTIV","switchboard.bypass_count":"BYPASS","picker.filter_placeholder":"Liste filtern...","picker.none_selected":"Keine Referenz (None)","picker.empty_list":"Keine passenden Dateien in ComfyUI/input","demo.02.user_input":"Ein filmischer Krieger, der in einem regennassen Neon-Innenhof steht.","demo.11.custom_notes":"🎬 Studio-Notizen / v3.10.20 & Open-Core v1.5.21 Tipps & Tricks:\n- NEU! 🎥 EZ [16] Szenen-Coverage & 40-Hz Sound-Pack Lip-Sync Re-Voicing: Erzeuge Nahaufnahmen, OTS-Winkel und 1-Pass Stimmtausch mit dynamischem VRAM-Budget.\n- 🔁 Gleichzeitiger H3-Dialog + -24.0 dB BGM-Loop & Synchrones A/V Fade-Out ([02]/[12] ➔ [08]): Wähle 'sfx_speech_and_bgm_underlay' in [02] & lade kurze Musikclips (z.B. 15s) in [12] ('Local Audio File' + 'Cinematic_Story_Soundtrack' + 'Sync Audio Slice to Timeline [02]') für 0.75s Cosinus-Crossfade-Loop auf statischem -24.0 dB Kinobett ('bgm_underlay_volume_db', null Pumpen) unter H3-Dialog; schreibe 'fades out' / 'fade to black' im letzten Shot für synchrones Video- & Audio-Fade-Out.\n- 🎭 One-Shot-Monologe, Melancholie-Schutz & Voice LoRA ([02]/[05]/[06]): Nutze 'continuous_one_shot' gegen '[SCENE CUT]' Jump-Cuts; vermeide 'smile'/'half-smile'/'coughs' in traurigen Szenen ('somber_anti_laugh_guard'); setze H3 Voice LoRAs (~7-8 Epochen) in [05] auf Audio=1.00, Video=0.00 (visuelle Merges Audio=0.00, local_priority).\n- 💡 Slot [5] Video ([13]) & SeedVR2 ([08]): Wähle 'VLM_Action_And_Event_To_Prompt_Only' (0% Pixel-Bleed) + 'slot5_timeline_entry_sec' & 3D Pose-Bridge; SeedVR2 (4n+1 vor RIFE 2x, Safetensors > GGUF, enable_frequency_polish = false Standard).","demo.12.song_style_tags":"dunkler Cyberpunk-Synthwave, kraftvolle Frauenstimme, tiefer Subbass, 124 bpm","demo.16.focus_subject_or_action":"Augen der Figur, subtiler Gefühlsausdruck und Umgebungslichtreflexionen","mp.drawer_title":"📋 MULTI-PROMPT- & SZENEN-SEQUENZER","mp.add_scene":"+ Neue Szene","mp.paste_list":"📋 Liste einfügen","mp.run_seq":"▶ Sequenz starten (1-Klick)","mp.stop_seq":"⏹ Stopp","mp.stitch_master":"🎬 Master-MP4 verbinden","mp.rerun_scene":"🔄 Neu rendern","mp.cont_start":"Start","mp.cont_seamless":"🔗 Letztes Bild + RefPack","mp.cont_hardcut":"✂️ Harter Schnitt · Nur RefPack","mp.cont_standalone":"Eigenständig","mp.mode_image":"🖼️ Bild-Batch","mp.mode_video":"🎬 Langfilm-Video","mp.import_json":"📂 Import","mp.export_json":"💾 Export"},"FR":{"suite.name":"EZ Cinematrix Core v3.10 — Suite de Production Virtuelle & VFX Génératif","suite.edition.freemium":"Édition Open-Core (Freemium — 16 Nœuds Studio [01]–[16] & Durée Illimitée)","suite.edition.pro":"Édition Pro Studio (allan_ballan_core.enc + EZ [17] Studio Multipiste & Vibe-Movie)","suite.pro_upgrade_hook":"🔓 [EZ Cinematrix 16 Nœuds Open-Core] Durée vidéo illimitée, EZ [16] Angles Caméra & Re-Voicing Lip-Sync 40 Hz actifs. Passez à EZ Cinematrix PRO (allan_ballan_core.enc) pour débloquer EZ [17] Studio Timeline Multipiste 6 Pistes & Vibe-Movie, la Matrice Réalisateur Sovereign et le Routage 2 Locuteurs.","node.01.title":"🖼️ EZ [01] Ingest de Canevas & Format d'Image","node.02.title":"🧠 EZ [02] Compilateur de Timeline Maître Qwen3-VL","node.03.title":"🧬 EZ [03] Modèle d'Image & Empileur LoRA Double Étape","node.04.title":"🎨 EZ [04] Échantillonneur Keyframe Multi-Arch","node.05.title":"🎞️ EZ [05] Modèle Vidéo & Empileur LoRA Double Slot","node.06.title":"🎬 EZ [06] Réalisateur Vidéo & Timeline Multi-Fenêtres","node.07.title":"⚡ EZ [07] Échantillonneur Audio-Vidéo Conjoint & Verrou PRISM","node.08.title":"🏛️ EZ [08] Cinémathèque, Upscaler 4x➔2x & Master RIFE","node.09.title":"🩺 EZ [09] Dock d'Anatomie Neuronale & Pose","node.10.title":"🌐 EZ [10] Contrôleur Civitai & Hub de Modèles","node.11.title":"📝 EZ [11] Notes Studio, Guide How-To & Manuel des Modèles","node.12.title":"🎵 EZ [12] Studio Clip Musical Suno & Whisper ASR","node.13.title":"🖼️ EZ [13] Studio de Contrôle & Chargement Omni-Reference (5 Slots)","node.14.title":"🎛️ EZ [14] Commutateur de Pipeline & Bypass Rapide","node.15.title":"📦 EZ [15] Constructeur de RefPacks Multimodaux","node.16.title":"🎥 EZ [16] Couverture de Scène & Angles de Caméra","switchboard.title":"🎛️ EZ [14] TÉLÉCOMMANDE DE PIPELINE // BYPASS RAPIDE","widget.content_rating_mode":"mode_classification (SFW / Sans Censure / NSFW)","widget.production_mode":"mode_production (I2VA / REF2VA / T2VA)","widget.i2i_denoise":"i2i_denoise (Fidélité d'Image — Pas de 0.01)","widget.handoff_percent":"handoff_percent (Transition Étape 1➔2 % — Pas de 0.01)","widget.stage3_handoff_percent":"stage3_handoff_percent (Transition Étape 2➔3 % — Pas de 0.01)","widget.subject_stance_posture":"subject_stance_posture (Posture & Mise en Scène)","widget.body_choreography_preset":"body_choreography_preset (Chorégraphie & Mouvement)","widget.camera_trajectory_arc":"camera_trajectory_arc (Trajectoire & Arc Caméra)","widget.enable_style_lora_1":"activer_style_lora_1","widget.enable_style_lora_2":"activer_style_lora_2","widget.enable_style_lora_3":"activer_style_lora_3","widget.enable_style_lora_4":"activer_style_lora_4","widget.style_clip_strength_1":"force_style_clip_1 (CLIP)","widget.style_clip_strength_2":"force_style_clip_2 (CLIP)","widget.style_clip_strength_3":"force_style_clip_3 (CLIP)","widget.style_clip_strength_4":"force_style_clip_4 (CLIP)","widget.enable_turbo_lora":"activer_turbo_lora","widget.turbo_acceleration_lora":"turbo_acceleration_lora (Étape 2)","widget.turbo_strength":"force_turbo","widget.enable_video_lora_1":"activer_video_lora_1","widget.enable_video_lora_2":"activer_video_lora_2","widget.enable_video_lora_3":"activer_video_lora_3","widget.enable_video_lora_4":"activer_video_lora_4","widget.enable_video_turbo_lora":"activer_video_turbo_lora","widget.video_turbo_lora":"video_turbo_lora (4-8 Étapes)","widget.video_turbo_strength":"force_video_turbo","widget.bgm_underlay_volume_db":"volume_lit_musical_bgm_db (-24 dB lit cinéma)","hub.title":"🌐 EZ [10] STUDIO WEB CIVITAI & HUB DE MODÈLES","hub.open_webwin":"🗖 OUVRIR FENÊTRE WEB","hub.tab.stack":"🎛️ Pile Active","hub.tab.local":"🗂️ Banque Locale","hub.tab.civitai":"🌐 Civitai","hub.tab.downloads":"⬇️ Téléchargements","hub.tab.recipes":"💾 Recettes","hub.tab.settings":"🔑 API & Langue","hub.modal.local":"🗂️ Banque Locale de Modèles","hub.modal.civitai":"🌐 Catalogue Civitai en Direct","hub.modal.downloads":"⬇️ Téléchargements & File","hub.modal.recipes":"💾 Recettes","hub.modal.settings":"🔑 API, Cache & Langue","hub.modal.fullscreen":"⛶ PLEIN ÉCRAN","hub.modal.restore":"🗗 RESTAURER","hub.modal.close":"✕ FERMER","hub.active_rig":"🎛️ RIG ACTIF & PILE LORA (LIVE)","hub.arch":"Architecture :","hub.strength":"Force :","hub.local_btn":"🗂️ Local","hub.civitai_btn":"🌐 Civitai","hub.pick_model":"🗂️ Choisir Modèle","hub.companions":"🧩 VAE & CLIP Associés Automatiquement","hub.match_btn":"🔄 Associer","hub.dl_companions":"⬇️ Télécharger VAE/CLIP manquant","hub.missing":"⚠️ Manquant","hub.none_selected":"— Aucun sélectionné (Cliquer pour choisir) —","hub.search_placeholder":"Rechercher sur Civitai...","hub.local_search_placeholder":"Filtrer les fichiers installés dans ComfyUI...","hub.search_btn":"🔍 CHERCHER","hub.scan_btn":"🔄 Scanner","hub.dl_only":"⬇️ Télécharger","hub.send_to_slot":"📤 Envoyer","hub.dl_activate":"⬇️ Télécharger & Activer","hub.equip_slot":"💉 Slot","hub.sort.downloads":"🔥 Plus Téléchargés","hub.sort.rated":"⭐ Mieux Notés","hub.sort.newest":"🆕 Plus Récents","hub.save_recipe":"💾 Sauver Rig Actif","hub.TriggerWords":"Mots-Clés Trigger (Auto-injectés dans [03] & [05]) :","hub.ready":"Prêt dans Civitai Controller Web-Studio","hub.modality_lock_footer":"🔒 Verrou de Modalité Actif : IMAGE (KREA2/Flux) ⇄ VIDÉO (MiniMax H3/Wan) isolés","vault.archived":"Archivé","vault.plays_in_07":"➔ Lecture dans [07] Sampler","vault.open_master":"⬇ OUVRIR MASTER","suno.title":"🎵 EZ [12] STUDIO MUSICAL SUNO & WHISPER ASR","omni.title":"🖼️ EZ [13] STUDIO DE CONTRÔLE OMNI-REFERENCE (5 SLOTS)","flowchart.title":"🗺️ EZ CINEMATRIX CORE — GUIDE DE CÂBLAGE & SCHÉMA","menu.flowchart":"🗺️ Afficher le Schéma de Câblage EZ Cinematrix","menu.autowire":"⚡ Auto-Créer & Câbler tout le flux EZ Cinematrix (1-Clic)","note.title":"📝 EZ [11] NOTES STUDIO, GUIDE HOW-TO & MODÈLES","note.open_webwin":"🗖 OUVRIR MANUEL","note.tab.howto":"🗺️ Guide How-To","note.tab.suno":"🎵 Suno MV [12]","note.tab.models":"🧬 Modèles & LoRA","note.tab.prism_recipes":"⚗️ Recettes PRISM","note.tab.upscale":"🚀 Upscale 4x/1x","note.tab.tips":"💡 Astuces & Audio","note.tab.omniref":"🖼️ Omni [13/14]","note.tab.basics":"🎓 Bases & Foundry","note.tab.changelog":"📜 Journal","note.tab.compiled":"📄 Sortie Texte","note.tab.custom":"📝 Notes Perso","note.placeholder":"Écrivez vos notes de projet, seeds ou idées de prompts ici...","pill.hub_sending":"⚡ HUB EN ENVOI","pill.hub_idle":"💤 HUB VEILLE","pill.hub_override":"⚠️ [10] PRIORITÉ HUB ACTIVE","pill.local_wins":"🛡️ CHOIX LOCAUX PRIORITAIRES","omni.slot1_header":"[1] IMAGE PRINCIPALE // INPAINT / KEYPOINT-173 / CANNY / MATTE","omni.slot2_header":"[2] PERSONNE // REACTOR ONNX / KREA2 VISAGE ADETAILER","omni.slot3_header":"[3] VÊTEMENTS // GUIDE TENUE & MATIÈRE QWEN3-VL (ZÉRO COLLAGE)","omni.slot4_header":"[4] ARRIÈRE-PLAN // DEPTH-ANYTHING / MIDAS / GUIDE DÉCOR VLM","omni.slot5_header":"[5] VIDÉO DE RÉFÉRENCE // CAPTURE DE MOUVEMENT & GUIDE CINÉTIQUE","omni.slot1_badge":"[1] IMAGE PRINCIPALE // COMPOSITE","omni.slot2_badge":"[2] PERSONNE","omni.slot3_badge":"[3] VÊTEMENTS","omni.slot4_badge":"[4] ARRIÈRE-PLAN","omni.slot5_badge":"[5] VIDÉO","omni.upload_btn":"📂 Importer","omni.empty_slot1":"+ Cliquez ici ou choisissez une image ci-dessus — tracez un cadre pour le masque Inpaint","omni.empty_person":"+ Choisir / Charger\nPersonne","omni.empty_clothing":"+ Choisir / Charger\nVêtements","omni.empty_background":"+ Choisir / Charger\nArrière-plan","omni.empty_video":"+ Choisir / Charger\nMP4 / MOV / WEBP","canvas01.preview_title":"🖼️ APERÇU IMAGE SOURCE ([01] I2I / I2V)","canvas01.empty_hint":"+ Sélectionnez dans source_image ou cliquez ici pour importer","viewer.keyframe":"🖼️ IMAGE CLÉ","viewer.anatomy_mask":"🧬 MASQUE ANATOMIQUE","viewer.show_anatomy_mask":"🧬 VOIR MASQUE ANATOMIQUE","viewer.master_player":"🎬 RENDU FINAL // LECTEUR VIDÉO MASTER","viewer.save_open_master":"⬇ ENREGISTRER / OUVRIR MASTER","viewer.window":"FENÊTRE","viewer.step":"ÉTAPE","qwen.neg_drawer_title":"🛡️ PROMPT NÉGATIF","qwen.neg_hidden":"MASQUÉ — CLIQUER POUR VOIR / ÉDITER","qwen.neg_open":"OUVERT","qwen.neg_auto":"⚡ AUTO","qwen.neg_manual":"🔒 MANUEL ACTIF","qwen.neg_lock_edit":"🔒 Verrouiller pour éditer","qwen.neg_reset_auto":"↺ Réinitialiser en Auto","suno.build_mv_btn":"🎬 Créer Prompt MV ➔ [02]","suno.story_mv":"🎬 Story-MV (Changements de Scène)","suno.scene_mv":"🎤 Scène-MV (Caméra Fixe)","suno.ready":"PRÊT","suno.bypass_badge":"🔇 BYPASS ACTIF (0% AUDIO)","switchboard.remote_header":"🎛️ COMMUTATEUR DISTANT DU PIPELINE","switchboard.mode_img":"🖼️ IMAGE SEULE","switchboard.mode_full":"🎬 STUDIO COMPLET","switchboard.mode_vid":"🎞️ VIDÉO SEULE","switchboard.active_count":"ACTIFS","switchboard.bypass_count":"BYPASS","picker.filter_placeholder":"Filtrer la liste...","picker.none_selected":"Aucune référence (None)","picker.empty_list":"Aucun fichier correspondant dans ComfyUI/input","demo.02.user_input":"Un guerrier cinématographique debout dans une cour sous une pluie de néons.","demo.11.custom_notes":"🎬 Notes de Studio / v3.10.20 & Open-Core v1.5.21 Astuces & Conseils :\n- NOUVEAU ! 🎥 EZ [16] Couverture de Scène & Re-Voicing Lip-Sync 40 Hz : Générez gros plans, angles OTS et changement de timbre vocal en 1 passe avec budget VRAM dynamique.\n- 🔁 Dialogue H3 + Boucle BGM à -24.0 dB & Fondu A/V Synchronisé ([02]/[12] ➔ [08]) : Choisissez 'sfx_speech_and_bgm_underlay' dans [02] et chargez un extrait court (ex. 15s) dans [12] ('Local Audio File' + 'Cinematic_Story_Soundtrack' + 'Sync Audio Slice to Timeline [02]') pour bouclage cosinus 0.75s sur un lit fixe à -24.0 dB ('bgm_underlay_volume_db', zéro pompage) sous la voix H3 ; écrivez 'fades out' / 'fade to black' au dernier plan pour un fondu vidéo + audio synchronisé.\n- 🎭 Monologues Continus, Garde Mélancolique & Voice LoRA ([02]/[05]/[06]) : Utilisez 'continuous_one_shot' pour éviter les sauts '[SCENE CUT]' ; évitez 'smile'/'half-smile'/'coughs' dans les scènes tristes ('somber_anti_laugh_guard') ; réglez les Voice LoRAs H3 (~7-8 epochs) sur Audio=1.00, Video=0.00 dans [05] (fusions visuelles Audio=0.00, local_priority).\n- 💡 Slot [5] Vidéo ([13]) & SeedVR2 ([08]) : Choisissez 'VLM_Action_And_Event_To_Prompt_Only' (0 % fuite) + entrée temporisée et Pont 3D ; SeedVR2 4n+1 avant RIFE 2x (Safetensors > GGUF, enable_frequency_polish = false par défaut).","demo.12.song_style_tags":"synthwave cyberpunk sombre, voix féminine puissante, sous-basses profondes, 124 bpm","demo.16.focus_subject_or_action":"regard du personnage, expression émotionnelle subtile et reflets lumineux ambiants","mp.drawer_title":"📋 SÉQUENCEUR MULTI-PROMPT & SCÈNES","mp.add_scene":"+ Nouvelle Scène","mp.paste_list":"📋 Coller Liste","mp.run_seq":"▶ Lancer Séquence (1-Clic)","mp.stop_seq":"⏹ Arrêter","mp.stitch_master":"🎬 Assembler Master MP4","mp.rerun_scene":"🔄 Relancer","mp.cont_start":"Début","mp.cont_seamless":"🔗 Dernière Image + RefPack","mp.cont_hardcut":"✂️ Coupe Franche · RefPack Seul","mp.cont_standalone":"Indépendant","mp.mode_image":"🖼️ Lot d'Images","mp.mode_video":"🎬 Film Long Vidéo","mp.import_json":"📂 Importer","mp.export_json":"💾 Exporter"}};
let EZ_LOCALES_HYDRATED = false;
let EZ_ACTIVE_LOCALE = (typeof localStorage !== "undefined" && localStorage.getItem("ez_cinematrix_locale")) || "EN";
if (!EZ_SUPPORTED_LOCALES.includes(EZ_ACTIVE_LOCALE)) EZ_ACTIVE_LOCALE = "EN";

function ezTr(key, fallback = "") {
    const langDict = EZ_PROJECT_TRANSLATIONS[EZ_ACTIVE_LOCALE] || EZ_PROJECT_TRANSLATIONS.EN;
    if (langDict && typeof langDict[key] === "string" && langDict[key]) return langDict[key];
    const enDict = EZ_PROJECT_TRANSLATIONS.EN;
    if (enDict && typeof enDict[key] === "string" && enDict[key]) return enDict[key];
    return fallback || key;
}

const EZ_UI_I18N = {
    EN: {
        "pill.recipe_tag": "RECIPE", "pill.zero_loras": "0 LORAS",
        "picker.video": "Video", "picker.media_file": "Media file",
        "omni.upload_tip": "Upload media file from disk", "omni.clear_tip": "Clear slot (None)", "omni.pick_tip": "Click to choose from input media with thumbnails",
        "note.no_manual": "No manual text available.", "note.compiled_tab": "📋 Compiled Guide", "note.compiled_title": "📋 Compiled Guide Output (Node [11])",
        "note.copied": "✓ Copied!", "note.replaces_preview": "Replaces any open preview window", "note.search_ph": "🔎 Search handbook, PRISM, LoRA, Suno, Upscale...",
        "note.copy_chapter": "📋 Copy Chapter", "note.restore": "🗗 Restore", "note.fullscreen": "⛶ Fullscreen", "note.chapters_hdr": "CHAPTERS & GUIDES",
        "note.raw_toggle_tip": "Show/Hide raw custom_notes textbox",
        "suno.splitter_tip": "Vocal/Instrumental stem separation in [12]",
        "suno.mv_style_auto": "⚡ Auto (Story / Stage)", "suno.mv_style_story": "🎬 Story-MV (Visual Narrative)", "suno.mv_style_stage": "🎤 Stage-MV (Artist & Lip-Sync)",
        "suno.mv_building": "⏳ Building MV-Prompt...", "suno.mv_ok_llm": "✅ MV-Prompt (LLM) ➔ [02]!", "suno.mv_ok": "✅ MV-Prompt ➔ [02]!",
        "suno.mv_copied_no02": "📋 Copied (no [02] in graph)", "suno.mv_missing": "⚠️ Paste lyrics or Suno URL first!", "suno.mv_err": "❌ Error compiling MV-Prompt",
        "suno.bypass_badge_mute": "🔇 MUTED", "suno.bypass_badge_byp": "🔇 BYPASSED (CTRL+B)", "suno.bypass_badge_off": "🔇 SUNO OFF / BYPASS", "suno.bypass_badge_auto": "💤 AUTO-BYPASS (NO SOURCE)",
        "suno.bypass_src": "0% Cache Leak — Standard Video / H3 Audio", "suno.bypass_tip": "Bypass active — switch source_mode or press Ctrl+B to enable Suno",
        "suno.bypass_body": "🔇 Suno Music Video Studio [12] is bypassed (0% cache leak).\nNode [02], [06] and [08] run standard video & H3 audio without old Suno metadata.\nSelect 'Suno Song URL' or 'Local Audio File' in source_mode to reactivate.",
        "suno.mv_ready": "🎬 MV-Prompt Ready", "suno.ready_sync": "Ready to Sync", "suno.no_tags": "No style tags specified", "suno.style_lbl": "Style", "suno.format_lbl": "Format",
        "suno.mv_hdr": "🎬 COMPILED VISUAL MV-PROMPT (SENT TO [02] — ZERO TTS/KARAOKE):", "suno.lyr_hdr": "🎤 RAW LYRICS / VOCAL SCRIPT (LIP-SYNC ONLY):",
        "suno.empty_hint": "Paste a Suno link or lyrics and click Build MV-Prompt ➔ [02] to build your music video!",
        "neg.hint": "Auto-built by [02] until you lock a manual override.", "neg.placeholder": "Optional manual Negative Prompt (leave unlocked for automatic mode in [02])...", "neg.auto_preview": "(Built automatically when [02] executes — type here to override manually)",
        "neg.tab_img": "Image [04]", "neg.tab_vid": "Video [06]/[07]", "neg.hint_vid": "Video Negative for [06]/[07] (MiniMax H3 / Wan + NAG). Clean, weight-free & zero CJK spam:", "neg.hint_img": "Image Negative for [04] (Krea 2 / Flux / MOSS + NAG). Still-image terms only, weight-free:",
        "lora.fold": "▲ Collapse", "lora.unfold": "▼ Expand (12)",
        "pitch.menu_on": "🎬 Pitch-Safe Screen UI: ON (Hide Adult Presets)", "pitch.menu_off": "🎬 Pitch-Safe Screen UI: OFF (Full Studio)",
        "hub.routed_vlm": "🧠 Routed VLM {name} ➔ Node [02] (vlm_model_name)", "hub.routed_clip": "🧬 Routed CLIP/Encoder {name} ➔ Node {target}", "hub.routed_vae": "🎞️ Routed VAE {name} ➔ Node {target}",
        "hub.linked_to": "✓ Linked {name} ➔ {slot} (Strength: {str})", "hub.applied_opt": "⚡ Applied optimal steps/CFG/sampler to [04] & [07]: {msg}",
        "hub.dl_complete": "✅ Download Complete — Rescanned local models!", "hub.dl_error": "❌ Download Error: {err}", "hub.downloading": "⬇️ Downloading {name} ({pct}%)",
        "hub.dl_companions_start": "🧬 Downloading {arch} CLIP + VAE ({tier})...", "hub.dl_companions_done": "⬇️ Started {count} companion downloads ({files})", "hub.dl_companions_exists": "✅ All {arch} CLIP + VAE companions already exist on disk!",
        "hub.deleting": "🗑️ Deleting {name} from disk...", "hub.deleted": "✅ Deleted {name} ({mb} MB freed)", "hub.delete_err": "❌ Could not delete: {err}",
        "hub.gguf_req_title": "⚠️ GGUF Format Selected:", "hub.gguf_req_msg": "SafeTensors (.safetensors) is always preferred first for maximum speed & native PRISM/LoRA compatibility. Confirm only if you specifically want GGUF.",
        "hub.gguf_confirm_yes": "✅ Yes, Use GGUF Anyway", "hub.gguf_confirm_no": "✖ Cancel (Keep SafeTensors)", "hub.gguf_cancelled": "🛡️ GGUF selection cancelled — SafeTensors priority kept.",
        "hub.no_dl_url": "⚠️ Missing download URL on model card.", "hub.recipe_saved": "💾 Saved recipe: {name}", "hub.recipe_loaded": "✅ Loaded recipe: {name}",
        "hub.toggle_bypass_tip": "Enable / Bypass slot without losing model choice", "hub.clear_slot_tip": "Clear slot (None)", "hub.on_disk": "on disk",
        "hub.detecting_gpu": "Detecting GPU...", "hub.no_qwen_disk": "⚠️ None on disk — Download in 🌐 HuggingFace tab!",
        "hub.health_green": "✅ Optimal Stack Ready", "hub.health_yellow": "⚠️ Action Recommended", "hub.health_red": "❌ Critical Missing Companion",
        "hub.comp_check_hdr": "🩺 Companion & Precision Check ({arch})", "hub.equip_all_tip": "Auto-select optimal CLIP + VAE on disk into Node [03] & [05]", "hub.equip_all_btn": "🪄 Equip Optimal CLIP + VAE ➔ [03]/[05]",
        "hub.actual_sys": "🖥️ Actual System:", "hub.proj_tier": "🎯 Project Target Tier:", "hub.dl_qwen_hf": "📥 Download Qwen3-VL in HuggingFace", "hub.link_to_02": "🔗 Link ➔ [02]",
        "hub.img_res_hdr": "🖼️ Image Resources ([03] / [04])", "hub.vid_res_hdr": "🎬 Video Resources ([05] / [07])", "hub.models_lbl": "Models", "hub.res_lbl": "Resources", "hub.dups_lbl": "Duplicates",
        "hub.dyn_opt_hdr": "⚡ Dynamic Sampler & CFG Optimization ([04] & [07])", "hub.apply_opt_tip": "Write optimal steps, CFG & sampler into connected Node [04] & [07]",
        "hub.active_lora_prof": "🏷️ Active LoRA Profiles & Trigger Words:", "hub.no_triggers": "no trigger words",
        "hub.cleared_slot": "🧹 Cleared {slot} ➔ None", "hub.equipped_opt": "🪄 Equipped optimal CLIP/VAE on disk: {list}",
        "hub.confirm_del_btn": "⚠️ Confirm Delete?", "hub.del_from_disk_tip": "Delete file from disk (requires 2 clicks)",
        "hub.dup_keep": "✅ KEEP (Highest Priority)", "hub.dup_remove": "⚠️ DUPLICATE", "hub.dup_of": "Duplicate of:",
        "hub.no_dups_found": "✅ Zero duplicate weights found on disk! Your model library is clean.", "hub.no_local_match": "No matching local models/LoRAs found. Click 🔄 Rescan or check your filter.",
        "hub.all_pill": "All", "hub.dl_cancelled": "🛑 Download cancelled.", "hub.cancel_dl_btn": "✖ Cancel", "hub.select_gguf_btn": "⚠️ Select GGUF (2-Click)"
    },
    SV: {
        "pill.recipe_tag": "RECEPT", "pill.zero_loras": "0 LORAS",
        "picker.video": "Video", "picker.media_file": "Mediafil",
        "omni.upload_tip": "Ladda upp mediafil från disk", "omni.clear_tip": "Rensa slot (None)", "omni.pick_tip": "Klicka för att välja från input-mappen med miniatyrer",
        "note.no_manual": "Ingen manualtext tillgänglig.", "note.compiled_tab": "📋 Kompilerad Guide", "note.compiled_title": "📋 Kompilerad Guide-Utdata (Nod [11])",
        "note.copied": "✓ Kopierad!", "note.replaces_preview": "Ersätter ev. öppet preview-fönster", "note.search_ph": "🔎 Sök i handboken, PRISM, LoRA, Suno, Upscale...",
        "note.copy_chapter": "📋 Kopiera Kapitel", "note.restore": "🗗 Återställ", "note.fullscreen": "⛶ Fullskärm", "note.chapters_hdr": "KAPITEL & GUIDER",
        "note.raw_toggle_tip": "Visa/Dölj rå custom_notes textruta",
        "suno.splitter_tip": "Vokal-/Instrumental-separation i [12]",
        "suno.mv_style_auto": "⚡ Auto (Story / Scen)", "suno.mv_style_story": "🎬 Story-MV (Visuell Handling)", "suno.mv_style_stage": "🎤 Scen-MV (Artist & Lip-Sync)",
        "suno.mv_building": "⏳ Bygger MV-Prompt...", "suno.mv_ok_llm": "✅ MV-Prompt (LLM) ➔ [02]!", "suno.mv_ok": "✅ MV-Prompt ➔ [02]!",
        "suno.mv_copied_no02": "📋 Kopierad (ingen [02] i grafen)", "suno.mv_missing": "⚠️ Klistra in låttext eller Suno-URL först!", "suno.mv_err": "❌ Fel vid MV-kompilering",
        "suno.bypass_badge_mute": "🔇 MUTAD", "suno.bypass_badge_byp": "🔇 BYPASSAD (CTRL+B)", "suno.bypass_badge_off": "🔇 SUNO AV / BYPASS", "suno.bypass_badge_auto": "💤 AUTO-BYPASS (INGEN KÄLLA)",
        "suno.bypass_src": "0 % Cache-läckage — Standard Video / H3-Ljud", "suno.bypass_tip": "Bypass aktiv — byt source_mode eller tryck Ctrl+B för att aktivera Suno",
        "suno.bypass_body": "🔇 Suno Music Video Studio [12] är förbikopplad (0 % cache-läckage).\nNod [02], [06] och [08] kör vanlig video & H3-ljud utan gammal Suno-metadata.\nVälj 'Suno Song URL' eller 'Local Audio File' i source_mode för att aktivera igen.",
        "suno.mv_ready": "🎬 MV-Prompt Klar", "suno.ready_sync": "Redo att synka", "suno.no_tags": "Inga stiltaggar angivna", "suno.style_lbl": "Stil", "suno.format_lbl": "Format",
        "suno.mv_hdr": "🎬 KOMPILERAD VISUELL MV-PROMPT (SKICKAD TILL [02] — NOLL TTS/KARAOKE):", "suno.lyr_hdr": "🎤 RÅ LÅTTEXT / SÅNGMANUS (ENDAST FÖR LIP-SYNC):",
        "suno.empty_hint": "Klistra in Suno-länk eller låttext och klicka på Skapa MV-Prompt ➔ [02] för att bygga musikvideon!",
        "neg.hint": "Byggs automatiskt av [02] tills du låser egen text.", "neg.placeholder": "Valfri manuell Negative Prompt (lämna olåst för automatiskt läge i [02])...", "neg.auto_preview": "(Byggs automatiskt vid körning av [02] — skriv här för att överstyra manuellt)",
        "neg.tab_img": "Bild [04]", "neg.tab_vid": "Video [06]/[07]", "neg.hint_vid": "Video-Negativ för [06]/[07] (MiniMax H3 / Wan + NAG). Fri från :1.9-vikter & CJK-spam:", "neg.hint_img": "Bild-Negativ för [04] (Krea 2 / Flux / MOSS + NAG). Endast stillbildstermer, inga :1.9-vikter:",
        "lora.fold": "▲ Fäll ihop", "lora.unfold": "▼ Fäll ut (12)",
        "pitch.menu_on": "🎬 Pitch-Säkert Skärmläge: PÅ (Dölj Vuxen-Presets)", "pitch.menu_off": "🎬 Pitch-Säkert Skärmläge: AV (Full Studio)",
        "hub.routed_vlm": "🧠 Routade VLM {name} ➔ Nod [02] (vlm_model_name)", "hub.routed_clip": "🧬 Routade CLIP/Encoder {name} ➔ Nod {target}", "hub.routed_vae": "🎞️ Routade VAE {name} ➔ Nod {target}",
        "hub.linked_to": "✓ Länkade {name} ➔ {slot} (Styrka: {str})", "hub.applied_opt": "⚡ Applicerade optimala steps/CFG/sampler till [04] & [07]: {msg}",
        "hub.dl_complete": "✅ Nedladdning klar — Skannade om lokala modeller!", "hub.dl_error": "❌ Nedladdningsfel: {err}", "hub.downloading": "⬇️ Laddar ner {name} ({pct}%)",
        "hub.dl_companions_start": "🧬 Laddar ner {arch} CLIP + VAE ({tier})...", "hub.dl_companions_done": "⬇️ Startade {count} companion-nedladdningar ({files})", "hub.dl_companions_exists": "✅ Alla {arch} CLIP + VAE finns redan på disk!",
        "hub.deleting": "🗑️ Raderar {name} från disk...", "hub.deleted": "✅ Raderade {name} ({mb} MB frigjort)", "hub.delete_err": "❌ Kunde inte radera: {err}",
        "hub.gguf_req_title": "⚠️ GGUF-format valt:", "hub.gguf_req_msg": "SafeTensors (.safetensors) prioriteras alltid först för maximal hastighet & PRISM/LoRA-kompatibilitet. Bekräfta endast om du specifikt vill använda GGUF.",
        "hub.gguf_confirm_yes": "✅ Ja, använd GGUF ändå", "hub.gguf_confirm_no": "✖ Avbryt (Behåll SafeTensors)", "hub.gguf_cancelled": "🛡️ GGUF-val avbrutet — SafeTensors-prioritet behålls.",
        "hub.no_dl_url": "⚠️ Saknar nedladdnings-URL på modellkortet.", "hub.recipe_saved": "💾 Sparade recept: {name}", "hub.recipe_loaded": "✅ Laddade recept: {name}",
        "hub.toggle_bypass_tip": "Aktivera / Bypassa slot utan att tappa modellvalet", "hub.clear_slot_tip": "Rensa slot (None)", "hub.on_disk": "på disk",
        "hub.detecting_gpu": "Detekterar GPU...", "hub.no_qwen_disk": "⚠️ Ingen på disk — Ladda ner i 🌐 HuggingFace-fliken!",
        "hub.health_green": "✅ Optimal Stack Redo", "hub.health_yellow": "⚠️ Åtgärd Rekommenderas", "hub.health_red": "❌ Kritisk Companion Saknas",
        "hub.comp_check_hdr": "🩺 Companion- & Precisionskontroll ({arch})", "hub.equip_all_tip": "Välj automatiskt optimal CLIP + VAE på disk i Nod [03] & [05]", "hub.equip_all_btn": "🪄 Utrusta Optimal CLIP + VAE ➔ [03]/[05]",
        "hub.actual_sys": "🖥️ Faktisk Dator:", "hub.proj_tier": "🎯 Projektets Målnivå:", "hub.dl_qwen_hf": "📥 Ladda ner Qwen3-VL i HuggingFace", "hub.link_to_02": "🔗 Länka ➔ [02]",
        "hub.img_res_hdr": "🖼️ Bildresurser ([03] / [04])", "hub.vid_res_hdr": "🎬 Videoresurser ([05] / [07])", "hub.models_lbl": "Modeller", "hub.res_lbl": "Resurser", "hub.dups_lbl": "Dubbletter",
        "hub.dyn_opt_hdr": "⚡ Dynamisk Sampler- & CFG-Optimering ([04] & [07])", "hub.apply_opt_tip": "Skriv optimala steps, CFG & sampler till anslutna Nod [04] & [07]",
        "hub.active_lora_prof": "🏷️ Aktiva LoRA-Profiler & Triggerord:", "hub.no_triggers": "inga triggerord",
        "hub.cleared_slot": "🧹 Rensade {slot} ➔ None", "hub.equipped_opt": "🪄 Utrustade optimal CLIP/VAE på disk: {list}",
        "hub.confirm_del_btn": "⚠️ Bekräfta Radering?", "hub.del_from_disk_tip": "Radera fil från disk (kräver 2 klick)",
        "hub.dup_keep": "✅ BEHÅLL (Högst Prioritet)", "hub.dup_remove": "⚠️ DUBBLETT", "hub.dup_of": "Dubblett av:",
        "hub.no_dups_found": "✅ Noll dubblettvikter hittades på disk! Ditt modellbibliotek är rent.", "hub.no_local_match": "Inga matchande lokala modeller/LoRAs hittades. Klicka på 🔄 Skanna om eller kontrollera filtret.",
        "hub.all_pill": "Alla", "hub.dl_cancelled": "🛑 Nedladdning avbruten.", "hub.cancel_dl_btn": "✖ Avbryt", "hub.select_gguf_btn": "⚠️ Välj GGUF (2-Klick)"
    },
    ZH: {
        "pill.recipe_tag": "配方", "pill.zero_loras": "0 LORA",
        "picker.video": "视频", "picker.media_file": "媒体文件",
        "omni.upload_tip": "从本地磁盘上传媒体文件", "omni.clear_tip": "清空插槽 (None)", "omni.pick_tip": "点击从带缩略图的输入媒体中选择",
        "note.no_manual": "暂无手册内容。", "note.compiled_tab": "📋 编译指南", "note.compiled_title": "📋 节点 [11] 编译指南输出",
        "note.copied": "✓ 已复制！", "note.replaces_preview": "替换已打开的预览窗口", "note.search_ph": "🔎 搜索手册、PRISM、LoRA、Suno、放大...",
        "note.copy_chapter": "📋 复制章节", "note.restore": "🗗 还原", "note.fullscreen": "⛶ 全屏", "note.chapters_hdr": "章节与指南",
        "note.raw_toggle_tip": "显示/隐藏原始 custom_notes 文本框",
        "suno.splitter_tip": "在 [12] 中进行人声/伴奏分离",
        "suno.mv_style_auto": "⚡ 自动 (剧情 / 舞台)", "suno.mv_style_story": "🎬 剧情MV (视觉叙事)", "suno.mv_style_stage": "🎤 舞台MV (歌手与口型同步)",
        "suno.mv_building": "⏳ 正在生成 MV 提示词...", "suno.mv_ok_llm": "✅ MV提示词 (LLM) ➔ [02]！", "suno.mv_ok": "✅ MV提示词 ➔ [02]！",
        "suno.mv_copied_no02": "📋 已复制 (工作流中无 [02])", "suno.mv_missing": "⚠️ 请先粘贴歌词或 Suno 链接！", "suno.mv_err": "❌ 编译 MV 提示词出错",
        "suno.bypass_badge_mute": "🔇 已静音", "suno.bypass_badge_byp": "🔇 已旁路 (CTRL+B)", "suno.bypass_badge_off": "🔇 SUNO 关闭 / 旁路", "suno.bypass_badge_auto": "💤 自动旁路 (无音源)",
        "suno.bypass_src": "0% 缓存泄漏 — 标准视频 / H3 原生音频", "suno.bypass_tip": "旁路已启用 — 切换 source_mode 或按 Ctrl+B 启用 Suno",
        "suno.bypass_body": "🔇 Suno 音乐视频工作室 [12] 已旁路 (0% 缓存泄漏)。\n节点 [02]、[06] 与 [08] 将运行标准视频与 H3 音频，不残留旧 Suno 元数据。\n在 source_mode 中选择 'Suno Song URL' 或 'Local Audio File' 即可重新启用。",
        "suno.mv_ready": "🎬 MV提示词就绪", "suno.ready_sync": "准备同步", "suno.no_tags": "未指定风格标签", "suno.style_lbl": "风格", "suno.format_lbl": "格式",
        "suno.mv_hdr": "🎬 已编译视觉 MV 提示词 (已发送至 [02] — 零朗读/零字幕)：", "suno.lyr_hdr": "🎤 原始歌词 / 演唱脚本 (仅用于口型同步)：",
        "suno.empty_hint": "粘贴 Suno 链接或歌词，点击 生成MV提示词 ➔ [02] 构建音乐视频！",
        "neg.hint": "由 [02] 自动生成，锁定后使用手动覆盖。", "neg.placeholder": "可选手动反向提示词 (未锁定时由 [02] 自动生成)...", "neg.auto_preview": "(运行 [02] 时自动构建 — 在此输入可手动覆盖)",
        "neg.tab_img": "图像 [04]", "neg.tab_vid": "视频 [06]/[07]", "neg.hint_vid": "[06]/[07] 视频反向提示词 (MiniMax H3 / Wan + NAG)，无权重括号与冗余标签：", "neg.hint_img": "[04] 图像反向提示词 (Krea 2 / Flux / MOSS + NAG)，仅静态图像术语：",
        "lora.fold": "▲ 收起", "lora.unfold": "▼ 展开 (12)",
        "pitch.menu_on": "🎬 演示安全界面: 开启 (隐藏成人预设)", "pitch.menu_off": "🎬 演示安全界面: 关闭 (完整工作室)",
        "hub.routed_vlm": "🧠 已路由 VLM {name} ➔ 节点 [02] (vlm_model_name)", "hub.routed_clip": "🧬 已路由 CLIP/编码器 {name} ➔ 节点 {target}", "hub.routed_vae": "🎞️ 已路由 VAE {name} ➔ 节点 {target}",
        "hub.linked_to": "✓ 已连接 {name} ➔ {slot} (强度: {str})", "hub.applied_opt": "⚡ 已将最佳步数/CFG/采样器应用至 [04] 与 [07]: {msg}",
        "hub.dl_complete": "✅ 下载完成 — 已重新扫描本地模型！", "hub.dl_error": "❌ 下载错误: {err}", "hub.downloading": "⬇️ 正在下载 {name} ({pct}%)",
        "hub.dl_companions_start": "🧬 正在下载 {arch} CLIP + VAE ({tier})...", "hub.dl_companions_done": "⬇️ 已启动 {count} 个配套下载 ({files})", "hub.dl_companions_exists": "✅ 所有 {arch} CLIP + VAE 配套权重已在本地磁盘！",
        "hub.deleting": "🗑️ 正在从磁盘删除 {name}...", "hub.deleted": "✅ 已删除 {name} (释放 {mb} MB)", "hub.delete_err": "❌ 无法删除: {err}",
        "hub.gguf_req_title": "⚠️ 已选择 GGUF 格式：", "hub.gguf_req_msg": "系统始终优先推荐 SafeTensors (.safetensors) 以获得最高速度与原生 PRISM/LoRA 兼容性。仅在确需 GGUF 时确认。",
        "hub.gguf_confirm_yes": "✅ 是，仍然使用 GGUF", "hub.gguf_confirm_no": "✖ 取消 (保持 SafeTensors)", "hub.gguf_cancelled": "🛡️ 已取消选择 GGUF — 保持 SafeTensors 优先。",
        "hub.no_dl_url": "⚠️ 模型卡片缺少下载链接。", "hub.recipe_saved": "💾 已保存配方: {name}", "hub.recipe_loaded": "✅ 已加载配方: {name}",
        "hub.toggle_bypass_tip": "启用 / 旁路此插槽并保留模型选择", "hub.clear_slot_tip": "清空插槽 (None)", "hub.on_disk": "在磁盘",
        "hub.detecting_gpu": "正在检测 GPU...", "hub.no_qwen_disk": "⚠️ 本地未安装 — 请前往 🌐 HuggingFace 标签页下载！",
        "hub.health_green": "✅ 最佳模型栈已就绪", "hub.health_yellow": "⚠️ 建议优化配置", "hub.health_red": "❌ 缺少关键配套组件",
        "hub.comp_check_hdr": "🩺 配套组件与精度检查 ({arch})", "hub.equip_all_tip": "自动将本地最佳 CLIP + VAE 装载至节点 [03] 与 [05]", "hub.equip_all_btn": "🪄 一键装载最佳 CLIP + VAE ➔ [03]/[05]",
        "hub.actual_sys": "🖥️ 当前硬件：", "hub.proj_tier": "🎯 项目目标档位：", "hub.dl_qwen_hf": "📥 在 HuggingFace 下载 Qwen3-VL", "hub.link_to_02": "🔗 链接 ➔ [02]",
        "hub.img_res_hdr": "🖼️ 图像资源 ([03] / [04])", "hub.vid_res_hdr": "🎬 视频资源 ([05] / [07])", "hub.models_lbl": "模型", "hub.res_lbl": "资源", "hub.dups_lbl": "重复项",
        "hub.dyn_opt_hdr": "⚡ 动态采样器与 CFG 优化 ([04] & [07])", "hub.apply_opt_tip": "将最佳步数、CFG 与采样器写入已连接的节点 [04] 与 [07]",
        "hub.active_lora_prof": "🏷️ 当前激活 LoRA 配置与触发词：", "hub.no_triggers": "无触发词",
        "hub.cleared_slot": "🧹 已清空 {slot} ➔ None", "hub.equipped_opt": "🪄 已装载本地最佳 CLIP/VAE: {list}",
        "hub.confirm_del_btn": "⚠️ 确认删除？", "hub.del_from_disk_tip": "从磁盘永久删除文件 (需点击2次)",
        "hub.dup_keep": "✅ 保留 (最高优先级)", "hub.dup_remove": "⚠️ 重复权重", "hub.dup_of": "重复于：",
        "hub.no_dups_found": "✅ 本地磁盘未发现重复模型权重！您的模型库非常整洁。", "hub.no_local_match": "未找到匹配的本地模型或 LoRA。请点击 🔄 重新扫描 或检查筛选条件。",
        "hub.all_pill": "全部", "hub.dl_cancelled": "🛑 下载已取消。", "hub.cancel_dl_btn": "✖ 取消", "hub.select_gguf_btn": "⚠️ 选择 GGUF (需2次确认)"
    },
    JA: {
        "pill.recipe_tag": "レシピ", "pill.zero_loras": "0 LORA",
        "picker.video": "動画", "picker.media_file": "メディアファイル",
        "omni.upload_tip": "ディスクからメディアファイルをアップロード", "omni.clear_tip": "スロットをクリア (None)", "omni.pick_tip": "クリックしてサムネイル付き入力メディアから選択",
        "note.no_manual": "マニュアルテキストがありません。", "note.compiled_tab": "📋 コンパイル済ガイド", "note.compiled_title": "📋 コンパイル済ガイド出力 (ノード [11])",
        "note.copied": "✓ コピー完了！", "note.replaces_preview": "開いているプレビューウィンドウを置換", "note.search_ph": "🔎 ハンドブック・PRISM・LoRA・Suno・高画質化を検索...",
        "note.copy_chapter": "📋 章をコピー", "note.restore": "🗗 元に戻す", "note.fullscreen": "⛶ 全画面", "note.chapters_hdr": "チャプター & ガイド",
        "note.raw_toggle_tip": "生の custom_notes 入力欄を表示/非表示",
        "suno.splitter_tip": "[12] でボーカル/インスト分離を実行",
        "suno.mv_style_auto": "⚡ 自動 (ストーリー / ステージ)", "suno.mv_style_story": "🎬 ストーリーMV (映像物語)", "suno.mv_style_stage": "🎤 ステージMV (歌唱 & リップシンク)",
        "suno.mv_building": "⏳ MVプロンプト生成中...", "suno.mv_ok_llm": "✅ MVプロンプト (LLM) ➔ [02]！", "suno.mv_ok": "✅ MVプロンプト ➔ [02]！",
        "suno.mv_copied_no02": "📋 コピー済 ([02] 未配置)", "suno.mv_missing": "⚠️ 先に歌詞またはSuno URLを入力してください！", "suno.mv_err": "❌ MVプロンプト生成エラー",
        "suno.bypass_badge_mute": "🔇 ミュート中", "suno.bypass_badge_byp": "🔇 バイパス中 (CTRL+B)", "suno.bypass_badge_off": "🔇 SUNO オフ / バイパス", "suno.bypass_badge_auto": "💤 自動バイパス (音源なし)",
        "suno.bypass_src": "キャッシュ漏れ 0% — 通常動画 / H3音声", "suno.bypass_tip": "バイパス有効 — source_mode変更またはCtrl+BでSunoを有効化",
        "suno.bypass_body": "🔇 Suno Music Video Studio [12] はバイパス中です (キャッシュ漏れ 0%)。\nノード [02]・[06]・[08] は古いSunoメタデータなしで通常動画 & H3音声を実行します。\nsource_mode で 'Suno Song URL' または 'Local Audio File' を選択すると再開します。",
        "suno.mv_ready": "🎬 MVプロンプト完了", "suno.ready_sync": "同期準備完了", "suno.no_tags": "スタイルタグなし", "suno.style_lbl": "スタイル", "suno.format_lbl": "形式",
        "suno.mv_hdr": "🎬 コンパイル済ビジュアルMVプロンプト ([02]へ送信済 — 朗読/字幕ゼロ):", "suno.lyr_hdr": "🎤 生歌詞 / ボーカルスクリプト (リップシンク専用):",
        "suno.empty_hint": "Sunoリンクまたは歌詞を貼り付けて「MVプロンプト作成 ➔ [02]」をクリックしてください！",
        "neg.hint": "手動ロックするまで [02] が自動構築します。", "neg.placeholder": "任意のネガティブプロンプト (ロック解除時は [02] 自動モード)...", "neg.auto_preview": "([02] 実行時に自動生成 — ここに入力すると手動上書き)",
        "neg.tab_img": "画像 [04]", "neg.tab_vid": "動画 [06]/[07]", "neg.hint_vid": "[06]/[07] 動画ネガティブ (MiniMax H3 / Wan + NAG)。重み括弧なしのクリーン設定:", "neg.hint_img": "[04] 画像ネガティブ (Krea 2 / Flux / MOSS + NAG)。静止画専用・重み括弧なし:",
        "lora.fold": "▲ 折りたたむ", "lora.unfold": "▼ 展開 (12)",
        "pitch.menu_on": "🎬 ピッチ安全UI: ON (成人向けプリセット非表示)", "pitch.menu_off": "🎬 ピッチ安全UI: OFF (フルスタジオ)",
        "hub.routed_vlm": "🧠 VLM {name} をノード [02] へルーティングしました", "hub.routed_clip": "🧬 CLIP/Encoder {name} ➔ ノード {target}", "hub.routed_vae": "🎞️ VAE {name} ➔ ノード {target}",
        "hub.linked_to": "✓ {name} ➔ {slot} に接続 (強度: {str})", "hub.applied_opt": "⚡ 最適ステップ/CFG/サンプラーを [04] & [07] に適用: {msg}",
        "hub.dl_complete": "✅ ダウンロード完了 — ローカルモデルを再スキャンしました！", "hub.dl_error": "❌ ダウンロードエラー: {err}", "hub.downloading": "⬇️ {name} をダウンロード中 ({pct}%)",
        "hub.dl_companions_start": "🧬 {arch} 用 CLIP + VAE ({tier}) を取得中...", "hub.dl_companions_done": "⬇️ {count} 件の必須モデル取得を開始 ({files})", "hub.dl_companions_exists": "✅ {arch} 用の全 CLIP + VAE が既にディスク上にあります！",
        "hub.deleting": "🗑️ ディスクから {name} を削除中...", "hub.deleted": "✅ {name} を削除しました ({mb} MB 解放)", "hub.delete_err": "❌ 削除失敗: {err}",
        "hub.gguf_req_title": "⚠️ GGUF形式が選択されました:", "hub.gguf_req_msg": "最高速度とネイティブPRISM/LoRA互換性のため、常に SafeTensors (.safetensors) が優先されます。GGUFが必要な場合のみ確定してください。",
        "hub.gguf_confirm_yes": "✅ はい、GGUFを使用", "hub.gguf_confirm_no": "✖ キャンセル (SafeTensors維持)", "hub.gguf_cancelled": "🛡️ GGUF選択をキャンセル — SafeTensors優先を維持します。",
        "hub.no_dl_url": "⚠️ モデルカードにダウンロードURLがありません。", "hub.recipe_saved": "💾 レシピ保存: {name}", "hub.recipe_loaded": "✅ レシピ読込: {name}",
        "hub.toggle_bypass_tip": "モデル選択を保持したままスロットを有効/バイパス切替", "hub.clear_slot_tip": "スロットをクリア (None)", "hub.on_disk": "保存済",
        "hub.detecting_gpu": "GPU検出中...", "hub.no_qwen_disk": "⚠️ 未インストール — 🌐 HuggingFaceタブから取得してください！",
        "hub.health_green": "✅ 最適スタック準備完了", "hub.health_yellow": "⚠️ 設定推奨あり", "hub.health_red": "❌ 必須コンパニオン不足",
        "hub.comp_check_hdr": "🩺 コンパニオン & 精度チェック ({arch})", "hub.equip_all_tip": "ディスク上の最適 CLIP + VAE をノード [03] & [05] に自動セット", "hub.equip_all_btn": "🪄 最適 CLIP + VAE を一括装着 ➔ [03]/[05]",
        "hub.actual_sys": "🖥️ 実機スペック:", "hub.proj_tier": "🎯 ターゲット階層:", "hub.dl_qwen_hf": "📥 HuggingFaceで Qwen3-VL を取得", "hub.link_to_02": "🔗 [02] へ接続",
        "hub.img_res_hdr": "🖼️ 画像リソース ([03] / [04])", "hub.vid_res_hdr": "🎬 動画リソース ([05] / [07])", "hub.models_lbl": "モデル", "hub.res_lbl": "リソース", "hub.dups_lbl": "重複",
        "hub.dyn_opt_hdr": "⚡ 動的サンプラー & CFG最適化 ([04] & [07])", "hub.apply_opt_tip": "最適なステップ・CFG・サンプラーをノード [04] & [07] に反映",
        "hub.active_lora_prof": "🏷️ 有効なLoRAプロファイル & トリガーワード:", "hub.no_triggers": "トリガーなし",
        "hub.cleared_slot": "🧹 {slot} をクリア ➔ None", "hub.equipped_opt": "🪄 最適 CLIP/VAE をセット: {list}",
        "hub.confirm_del_btn": "⚠️ 削除を確定？", "hub.del_from_disk_tip": "ディスクから完全削除 (2回クリック)",
        "hub.dup_keep": "✅ 保持 (最優先)", "hub.dup_remove": "⚠️ 重複ファイル", "hub.dup_of": "重複元:",
        "hub.no_dups_found": "✅ 重複モデルは見つかりませんでした！ライブラリはクリーンです。", "hub.no_local_match": "一致するローカルモデル/LoRAがありません。🔄 再スキャンをお試しください。",
        "hub.all_pill": "すべて", "hub.dl_cancelled": "🛑 ダウンロードを中止しました。", "hub.cancel_dl_btn": "✖ 中止", "hub.select_gguf_btn": "⚠️ GGUFを選択 (2段階確認)"
    },
    ES: {
        "pill.recipe_tag": "RECETA", "pill.zero_loras": "0 LORAS",
        "picker.video": "Vídeo", "picker.media_file": "Archivo multimedia",
        "omni.upload_tip": "Subir archivo multimedia desde disco", "omni.clear_tip": "Limpiar ranura (None)", "omni.pick_tip": "Haz clic para elegir entre medios de entrada con miniaturas",
        "note.no_manual": "No hay texto de manual disponible.", "note.compiled_tab": "📋 Guía Compilada", "note.compiled_title": "📋 Salida de Guía Compilada (Nodo [11])",
        "note.copied": "✓ ¡Copiado!", "note.replaces_preview": "Reemplaza cualquier ventana de vista previa abierta", "note.search_ph": "🔎 Buscar en manual, PRISM, LoRA, Suno, Upscale...",
        "note.copy_chapter": "📋 Copiar Capítulo", "note.restore": "🗗 Restaurar", "note.fullscreen": "⛶ Pantalla Completa", "note.chapters_hdr": "CAPÍTULOS Y GUÍAS",
        "note.raw_toggle_tip": "Mostrar/Ocultar cuadro de texto custom_notes",
        "suno.splitter_tip": "Separación vocal/instrumental en [12]",
        "suno.mv_style_auto": "⚡ Auto (Historia / Escenario)", "suno.mv_style_story": "🎬 Story-MV (Narrativa Visual)", "suno.mv_style_stage": "🎤 Stage-MV (Artista y Lip-Sync)",
        "suno.mv_building": "⏳ Creando Prompt MV...", "suno.mv_ok_llm": "✅ Prompt MV (LLM) ➔ [02]!", "suno.mv_ok": "✅ Prompt MV ➔ [02]!",
        "suno.mv_copied_no02": "📋 Copiado (sin [02] en el grafo)", "suno.mv_missing": "⚠️ ¡Pega primero la letra o URL de Suno!", "suno.mv_err": "❌ Error al compilar Prompt MV",
        "suno.bypass_badge_mute": "🔇 SILENCIADO", "suno.bypass_badge_byp": "🔇 OMITIDO (CTRL+B)", "suno.bypass_badge_off": "🔇 SUNO OFF / BYPASS", "suno.bypass_badge_auto": "💤 AUTO-BYPASS (SIN FUENTE)",
        "suno.bypass_src": "0% Fuga de Caché — Vídeo Estándar / Audio H3", "suno.bypass_tip": "Bypass activo — cambia source_mode o pulsa Ctrl+B para activar Suno",
        "suno.bypass_body": "🔇 Suno Music Video Studio [12] está en bypass (0% fuga de caché).\nLos nodos [02], [06] y [08] ejecutan vídeo estándar y audio H3 sin metadatos antiguos.\nSelecciona 'Suno Song URL' o 'Local Audio File' en source_mode para reactivar.",
        "suno.mv_ready": "🎬 Prompt MV Listo", "suno.ready_sync": "Listo para Sincronizar", "suno.no_tags": "Sin etiquetas de estilo", "suno.style_lbl": "Estilo", "suno.format_lbl": "Formato",
        "suno.mv_hdr": "🎬 PROMPT VISUAL MV COMPILADO (ENVIADO A [02] — CERO TTS/KARAOKE):", "suno.lyr_hdr": "🎤 LETRA ORIGINAL / GUION VOCAL (SOLO LIP-SYNC):",
        "suno.empty_hint": "¡Pega un enlace de Suno o letra y haz clic en Crear Prompt MV ➔ [02] para crear tu videoclip!",
        "neg.hint": "Generado automáticamente por [02] hasta bloquear edición manual.", "neg.placeholder": "Prompt negativo manual opcional (déjalo desbloqueado para modo automático en [02])...", "neg.auto_preview": "(Se construye automáticamente al ejecutar [02] — escribe aquí para anular manualmente)",
        "neg.tab_img": "Imagen [04]", "neg.tab_vid": "Vídeo [06]/[07]", "neg.hint_vid": "Negativo de Vídeo para [06]/[07] (MiniMax H3 / Wan + NAG). Sin pesos ni ruido:", "neg.hint_img": "Negativo de Imagen para [04] (Krea 2 / Flux / MOSS + NAG). Solo términos de imagen fija:",
        "lora.fold": "▲ Contraer", "lora.unfold": "▼ Expandir (12)",
        "pitch.menu_on": "🎬 UI Segura para Pitch: ON (Ocultar Adultos)", "pitch.menu_off": "🎬 UI Segura para Pitch: OFF (Estudio Completo)",
        "hub.routed_vlm": "🧠 VLM {name} enrutado ➔ Nodo [02] (vlm_model_name)", "hub.routed_clip": "🧬 CLIP/Codificador {name} ➔ Nodo {target}", "hub.routed_vae": "🎞️ VAE {name} ➔ Nodo {target}",
        "hub.linked_to": "✓ Vinculado {name} ➔ {slot} (Fuerza: {str})", "hub.applied_opt": "⚡ Pasos/CFG/sampler óptimos aplicados a [04] y [07]: {msg}",
        "hub.dl_complete": "✅ Descarga completada — ¡Modelos locales reescaneados!", "hub.dl_error": "❌ Error de descarga: {err}", "hub.downloading": "⬇️ Descargando {name} ({pct}%)",
        "hub.dl_companions_start": "🧬 Descargando CLIP + VAE de {arch} ({tier})...", "hub.dl_companions_done": "⬇️ Iniciadas {count} descargas complementarias ({files})", "hub.dl_companions_exists": "✅ ¡Todos los CLIP + VAE de {arch} ya existen en disco!",
        "hub.deleting": "🗑️ Eliminando {name} del disco...", "hub.deleted": "✅ Eliminado {name} ({mb} MB liberados)", "hub.delete_err": "❌ No se pudo eliminar: {err}",
        "hub.gguf_req_title": "⚠️ Formato GGUF seleccionado:", "hub.gguf_req_msg": "Siempre se prefiere SafeTensors (.safetensors) para máxima velocidad y compatibilidad nativa con PRISM/LoRA. Confirma solo si deseas usar GGUF.",
        "hub.gguf_confirm_yes": "✅ Sí, usar GGUF igualmente", "hub.gguf_confirm_no": "✖ Cancelar (Mantener SafeTensors)", "hub.gguf_cancelled": "🛡️ Selección GGUF cancelada — prioridad SafeTensors mantenida.",
        "hub.no_dl_url": "⚠️ Falta URL de descarga en la tarjeta.", "hub.recipe_saved": "💾 Receta guardada: {name}", "hub.recipe_loaded": "✅ Receta cargada: {name}",
        "hub.toggle_bypass_tip": "Activar / Omitir ranura sin perder la selección", "hub.clear_slot_tip": "Limpiar ranura (None)", "hub.on_disk": "en disco",
        "hub.detecting_gpu": "Detectando GPU...", "hub.no_qwen_disk": "⚠️ Ninguno en disco — ¡Descárgalo en la pestaña 🌐 HuggingFace!",
        "hub.health_green": "✅ Stack Óptimo Listo", "hub.health_yellow": "⚠️ Acción Recomendada", "hub.health_red": "❌ Falta Componente Crítico",
        "hub.comp_check_hdr": "🩺 Control de Componentes y Precisión ({arch})", "hub.equip_all_tip": "Seleccionar automáticamente CLIP + VAE óptimos en Nodo [03] y [05]", "hub.equip_all_btn": "🪄 Equipar CLIP + VAE Óptimos ➔ [03]/[05]",
        "hub.actual_sys": "🖥️ Sistema Actual:", "hub.proj_tier": "🎯 Nivel Objetivo:", "hub.dl_qwen_hf": "📥 Descargar Qwen3-VL en HuggingFace", "hub.link_to_02": "🔗 Vincular ➔ [02]",
        "hub.img_res_hdr": "🖼️ Recursos de Imagen ([03] / [04])", "hub.vid_res_hdr": "🎬 Recursos de Vídeo ([05] / [07])", "hub.models_lbl": "Modelos", "hub.res_lbl": "Recursos", "hub.dups_lbl": "Duplicados",
        "hub.dyn_opt_hdr": "⚡ Optimización Dinámica de Sampler y CFG ([04] y [07])", "hub.apply_opt_tip": "Escribir pasos, CFG y sampler óptimos en Nodos [04] y [07]",
        "hub.active_lora_prof": "🏷️ Perfiles LoRA Activos y Palabras Clave:", "hub.no_triggers": "sin palabras clave",
        "hub.cleared_slot": "🧹 Ranura {slot} limpiada ➔ None", "hub.equipped_opt": "🪄 CLIP/VAE óptimos equipados: {list}",
        "hub.confirm_del_btn": "⚠️ ¿Confirmar Borrado?", "hub.del_from_disk_tip": "Eliminar archivo del disco (requiere 2 clics)",
        "hub.dup_keep": "✅ CONSERVAR (Máxima Prioridad)", "hub.dup_remove": "⚠️ DUPLICADO", "hub.dup_of": "Duplicado de:",
        "hub.no_dups_found": "✅ ¡Cero pesos duplicados en disco! Tu biblioteca está limpia.", "hub.no_local_match": "No se encontraron modelos/LoRAs locales. Haz clic en 🔄 Re-escanear o revisa el filtro.",
        "hub.all_pill": "Todos", "hub.dl_cancelled": "🛑 Descarga cancelada.", "hub.cancel_dl_btn": "✖ Cancelar", "hub.select_gguf_btn": "⚠️ Elegir GGUF (2 Clics)"
    },
    DE: {
        "pill.recipe_tag": "REZEPT", "pill.zero_loras": "0 LORAS",
        "picker.video": "Video", "picker.media_file": "Mediendatei",
        "omni.upload_tip": "Mediendatei von Festplatte hochladen", "omni.clear_tip": "Slot leeren (None)", "omni.pick_tip": "Klicken, um Eingabemedien mit Miniaturansicht zu wählen",
        "note.no_manual": "Kein Handbuchtext verfügbar.", "note.compiled_tab": "📋 Kompilierter Guide", "note.compiled_title": "📋 Kompilierte Guide-Ausgabe (Node [11])",
        "note.copied": "✓ Kopiert!", "note.replaces_preview": "Ersetzt ein geöffnetes Vorschaufenster", "note.search_ph": "🔎 Handbuch, PRISM, LoRA, Suno, Upscale durchsuchen...",
        "note.copy_chapter": "📋 Kapitel kopieren", "note.restore": "🗗 Wiederherstellen", "note.fullscreen": "⛶ Vollbild", "note.chapters_hdr": "KAPITEL & GUIDES",
        "note.raw_toggle_tip": "Rohes custom_notes-Textfeld ein-/ausblenden",
        "suno.splitter_tip": "Vokal-/Instrumental-Trennung in [12]",
        "suno.mv_style_auto": "⚡ Auto (Story / Bühne)", "suno.mv_style_story": "🎬 Story-MV (Visuelle Handlung)", "suno.mv_style_stage": "🎤 Bühnen-MV (Artist & Lip-Sync)",
        "suno.mv_building": "⏳ MV-Prompt wird erstellt...", "suno.mv_ok_llm": "✅ MV-Prompt (LLM) ➔ [02]!", "suno.mv_ok": "✅ MV-Prompt ➔ [02]!",
        "suno.mv_copied_no02": "📋 Kopiert (kein [02] im Graph)", "suno.mv_missing": "⚠️ Bitte zuerst Songtext oder Suno-URL einfügen!", "suno.mv_err": "❌ Fehler beim MV-Prompt-Bau",
        "suno.bypass_badge_mute": "🔇 STUMM", "suno.bypass_badge_byp": "🔇 ÜBERBRÜCKT (STRG+B)", "suno.bypass_badge_off": "🔇 SUNO AUS / BYPASS", "suno.bypass_badge_auto": "💤 AUTO-BYPASS (KEINE QUELLE)",
        "suno.bypass_src": "0 % Cache-Leck — Standard-Video / H3-Audio", "suno.bypass_tip": "Bypass aktiv — source_mode ändern oder Strg+B drücken, um Suno zu aktivieren",
        "suno.bypass_body": "🔇 Suno Music Video Studio [12] ist überbrückt (0 % Cache-Leck).\nNode [02], [06] und [08] laufen mit Standard-Video & H3-Audio ohne alte Suno-Metadaten.\nWähle 'Suno Song URL' oder 'Local Audio File' in source_mode zum Reaktivieren.",
        "suno.mv_ready": "🎬 MV-Prompt Bereit", "suno.ready_sync": "Bereit zur Synchronisation", "suno.no_tags": "Keine Stil-Tags angegeben", "suno.style_lbl": "Stil", "suno.format_lbl": "Format",
        "suno.mv_hdr": "🎬 KOMPILIERTER VISUELLER MV-PROMPT (AN [02] GESENDET — NULL TTS/KARAOKE):", "suno.lyr_hdr": "🎤 ROHER SONGTEXT / GESANGSSKRIPT (NUR LIP-SYNC):",
        "suno.empty_hint": "Suno-Link oder Songtext einfügen und MV-Prompt ➔ [02] klicken, um das Musikvideo zu bauen!",
        "neg.hint": "Wird automatisch von [02] erstellt, bis manuell gesperrt.", "neg.placeholder": "Optionaler manueller Negativ-Prompt (ungesperrt lassen für Automatik in [02])...", "neg.auto_preview": "(Wird bei Ausführung von [02] automatisch gebaut — hier tippen zum Überschreiben)",
        "neg.tab_img": "Bild [04]", "neg.tab_vid": "Video [06]/[07]", "neg.hint_vid": "Video-Negativ für [06]/[07] (MiniMax H3 / Wan + NAG). Ohne Gewichtungs-Spam:", "neg.hint_img": "Bild-Negativ für [04] (Krea 2 / Flux / MOSS + NAG). Nur Standbild-Begriffe:",
        "lora.fold": "▲ Einklappen", "lora.unfold": "▼ Aufklappen (12)",
        "pitch.menu_on": "🎬 Pitch-Sichere UI: AN (Erwachsenen-Presets ausblenden)", "pitch.menu_off": "🎬 Pitch-Sichere UI: AUS (Vollstudio)",
        "hub.routed_vlm": "🧠 VLM {name} geroutet ➔ Node [02] (vlm_model_name)", "hub.routed_clip": "🧬 CLIP/Encoder {name} ➔ Node {target}", "hub.routed_vae": "🎞️ VAE {name} ➔ Node {target}",
        "hub.linked_to": "✓ Verknüpft {name} ➔ {slot} (Stärke: {str})", "hub.applied_opt": "⚡ Optimale Steps/CFG/Sampler auf [04] & [07] angewendet: {msg}",
        "hub.dl_complete": "✅ Download abgeschlossen — Lokale Modelle neu gescannt!", "hub.dl_error": "❌ Download-Fehler: {err}", "hub.downloading": "⬇️ Lade {name} herunter ({pct}%)",
        "hub.dl_companions_start": "🧬 Lade {arch} CLIP + VAE ({tier}) herunter...", "hub.dl_companions_done": "⬇️ {count} Begleit-Downloads gestartet ({files})", "hub.dl_companions_exists": "✅ Alle {arch} CLIP + VAE sind bereits auf der Festplatte vorhanden!",
        "hub.deleting": "🗑️ Lösche {name} von Festplatte...", "hub.deleted": "✅ {name} gelöscht ({mb} MB freigegeben)", "hub.delete_err": "❌ Löschen fehlgeschlagen: {err}",
        "hub.gguf_req_title": "⚠️ GGUF-Format gewählt:", "hub.gguf_req_msg": "SafeTensors (.safetensors) wird für maximale Geschwindigkeit & native PRISM/LoRA-Kompatibilität immer bevorzugt. Nur bestätigen, wenn gezielt GGUF gewünscht ist.",
        "hub.gguf_confirm_yes": "✅ Ja, trotzdem GGUF nutzen", "hub.gguf_confirm_no": "✖ Abbrechen (SafeTensors behalten)", "hub.gguf_cancelled": "🛡️ GGUF-Auswahl abgebrochen — SafeTensors-Priorität aktiv.",
        "hub.no_dl_url": "⚠️ Download-URL auf Modellkarte fehlt.", "hub.recipe_saved": "💾 Rezept gespeichert: {name}", "hub.recipe_loaded": "✅ Rezept geladen: {name}",
        "hub.toggle_bypass_tip": "Slot aktivieren / überbrücken ohne Modellwahl zu verlieren", "hub.clear_slot_tip": "Slot leeren (None)", "hub.on_disk": "auf Disk",
        "hub.detecting_gpu": "GPU wird erkannt...", "hub.no_qwen_disk": "⚠️ Nicht installiert — Im Tab 🌐 HuggingFace herunterladen!",
        "hub.health_green": "✅ Optimaler Stack Bereit", "hub.health_yellow": "⚠️ Aktion Empfohlen", "hub.health_red": "❌ Kritische Begleitdatei Fehlt",
        "hub.comp_check_hdr": "🩺 Begleitdateien- & Präzisions-Check ({arch})", "hub.equip_all_tip": "Optimale CLIP + VAE automatisch in Node [03] & [05] einsetzen", "hub.equip_all_btn": "🪄 Optimale CLIP + VAE ausrüsten ➔ [03]/[05]",
        "hub.actual_sys": "🖥️ Aktuelles System:", "hub.proj_tier": "🎯 Projekt-Zielstufe:", "hub.dl_qwen_hf": "📥 Qwen3-VL von HuggingFace laden", "hub.link_to_02": "🔗 Mit [02] verknüpfen",
        "hub.img_res_hdr": "🖼️ Bild-Ressourcen ([03] / [04])", "hub.vid_res_hdr": "🎬 Video-Ressourcen ([05] / [07])", "hub.models_lbl": "Modelle", "hub.res_lbl": "Ressourcen", "hub.dups_lbl": "Duplikate",
        "hub.dyn_opt_hdr": "⚡ Dynamische Sampler- & CFG-Optimierung ([04] & [07])", "hub.apply_opt_tip": "Optimale Steps, CFG & Sampler in verbundene Node [04] & [07] schreiben",
        "hub.active_lora_prof": "🏷️ Aktive LoRA-Profile & Triggerwörter:", "hub.no_triggers": "keine Triggerwörter",
        "hub.cleared_slot": "🧹 Slot {slot} geleert ➔ None", "hub.equipped_opt": "🪄 Optimale CLIP/VAE ausgerüstet: {list}",
        "hub.confirm_del_btn": "⚠️ Löschen bestätigen?", "hub.del_from_disk_tip": "Datei von Festplatte löschen (erfordert 2 Klicks)",
        "hub.dup_keep": "✅ BEHALTEN (Höchste Priorität)", "hub.dup_remove": "⚠️ DUPLIKAT", "hub.dup_of": "Duplikat von:",
        "hub.no_dups_found": "✅ Keine doppelten Modellgewichte gefunden! Deine Bibliothek ist sauber.", "hub.no_local_match": "Keine passenden lokalen Modelle/LoRAs gefunden. Klicke auf 🔄 Neu scannen.",
        "hub.all_pill": "Alle", "hub.dl_cancelled": "🛑 Download abgebrochen.", "hub.cancel_dl_btn": "✖ Abbrechen", "hub.select_gguf_btn": "⚠️ GGUF wählen (2-Klick)"
    },
    FR: {
        "pill.recipe_tag": "RECETTE", "pill.zero_loras": "0 LORAS",
        "picker.video": "Vidéo", "picker.media_file": "Fichier média",
        "omni.upload_tip": "Importer un fichier média depuis le disque", "omni.clear_tip": "Vider l'emplacement (None)", "omni.pick_tip": "Cliquer pour choisir parmi les médias d'entrée avec miniatures",
        "note.no_manual": "Aucun texte de manuel disponible.", "note.compiled_tab": "📋 Guide Compilé", "note.compiled_title": "📋 Sortie du Guide Compilé (Nœud [11])",
        "note.copied": "✓ Copié !", "note.replaces_preview": "Remplace toute fenêtre d'aperçu ouverte", "note.search_ph": "🔎 Rechercher dans le manuel, PRISM, LoRA, Suno, Upscale...",
        "note.copy_chapter": "📋 Copier le Chapitre", "note.restore": "🗗 Restaurer", "note.fullscreen": "⛶ Plein Écran", "note.chapters_hdr": "CHAPITRES & GUIDES",
        "note.raw_toggle_tip": "Afficher/Masquer la zone de texte brute custom_notes",
        "suno.splitter_tip": "Séparation voix/instrumental dans [12]",
        "suno.mv_style_auto": "⚡ Auto (Histoire / Scène)", "suno.mv_style_story": "🎬 Story-MV (Récit Visuel)", "suno.mv_style_stage": "🎤 Stage-MV (Artiste & Lip-Sync)",
        "suno.mv_building": "⏳ Création du Prompt MV...", "suno.mv_ok_llm": "✅ Prompt MV (LLM) ➔ [02] !", "suno.mv_ok": "✅ Prompt MV ➔ [02] !",
        "suno.mv_copied_no02": "📋 Copié (aucun [02] dans le graphe)", "suno.mv_missing": "⚠️ Collez d'abord les paroles ou l'URL Suno !", "suno.mv_err": "❌ Erreur de compilation du Prompt MV",
        "suno.bypass_badge_mute": "🔇 MUET", "suno.bypass_badge_byp": "🔇 DÉSACTIVÉ (CTRL+B)", "suno.bypass_badge_off": "🔇 SUNO OFF / BYPASS", "suno.bypass_badge_auto": "💤 AUTO-BYPASS (SANS SOURCE)",
        "suno.bypass_src": "0 % Fuite de Cache — Vidéo Standard / Audio H3", "suno.bypass_tip": "Bypass actif — changez source_mode ou appuyez sur Ctrl+B pour activer Suno",
        "suno.bypass_body": "🔇 Suno Music Video Studio [12] est contourné (0 % fuite de cache).\nLes nœuds [02], [06] et [08] exécutent la vidéo standard et l'audio H3 sans métadonnées Suno.\nSélectionnez 'Suno Song URL' ou 'Local Audio File' dans source_mode pour réactiver.",
        "suno.mv_ready": "🎬 Prompt MV Prêt", "suno.ready_sync": "Prêt à Synchroniser", "suno.no_tags": "Aucun tag de style spécifié", "suno.style_lbl": "Style", "suno.format_lbl": "Format",
        "suno.mv_hdr": "🎬 PROMPT VISUEL MV COMPILÉ (ENVOYÉ À [02] — ZÉRO TTS/KARAOKÉ) :", "suno.lyr_hdr": "🎤 PAROLES BRUTES / SCRIPT VOCAL (LIP-SYNC UNIQUEMENT) :",
        "suno.empty_hint": "Collez un lien Suno ou des paroles et cliquez sur Créer Prompt MV ➔ [02] pour générer votre clip !",
        "neg.hint": "Généré automatiquement par [02] jusqu'au verrouillage manuel.", "neg.placeholder": "Prompt négatif manuel optionnel (laisser déverrouillé pour le mode auto de [02])...", "neg.auto_preview": "(Construit automatiquement à l'exécution de [02] — saisissez ici pour remplacer)",
        "neg.tab_img": "Image [04]", "neg.tab_vid": "Vidéo [06]/[07]", "neg.hint_vid": "Négatif Vidéo pour [06]/[07] (MiniMax H3 / Wan + NAG). Propre et sans poids superflus :", "neg.hint_img": "Négatif Image pour [04] (Krea 2 / Flux / MOSS + NAG). Termes image fixe uniquement :",
        "lora.fold": "▲ Réduire", "lora.unfold": "▼ Déplier (12)",
        "pitch.menu_on": "🎬 Interface Pitch-Safe : ON (Masquer Adultes)", "pitch.menu_off": "🎬 Interface Pitch-Safe : OFF (Studio Complet)",
        "hub.routed_vlm": "🧠 VLM {name} routé ➔ Nœud [02] (vlm_model_name)", "hub.routed_clip": "🧬 CLIP/Encodeur {name} ➔ Nœud {target}", "hub.routed_vae": "🎞️ VAE {name} ➔ Nœud {target}",
        "hub.linked_to": "✓ Lié {name} ➔ {slot} (Force : {str})", "hub.applied_opt": "⚡ Étapes/CFG/sampler optimaux appliqués à [04] et [07] : {msg}",
        "hub.dl_complete": "✅ Téléchargement terminé — Modèles locaux re-scannés !", "hub.dl_error": "❌ Erreur de téléchargement : {err}", "hub.downloading": "⬇️ Téléchargement de {name} ({pct}%)",
        "hub.dl_companions_start": "🧬 Téléchargement des CLIP + VAE {arch} ({tier})...", "hub.dl_companions_done": "⬇️ {count} téléchargements complémentaires lancés ({files})", "hub.dl_companions_exists": "✅ Tous les CLIP + VAE {arch} sont déjà présents sur le disque !",
        "hub.deleting": "🗑️ Suppression de {name} du disque...", "hub.deleted": "✅ {name} supprimé ({mb} Mo libérés)", "hub.delete_err": "❌ Impossible de supprimer : {err}",
        "hub.gguf_req_title": "⚠️ Format GGUF sélectionné :", "hub.gguf_req_msg": "SafeTensors (.safetensors) est toujours privilégié pour une vitesse maximale et une compatibilité PRISM/LoRA native. Confirmez uniquement si vous voulez GGUF.",
        "hub.gguf_confirm_yes": "✅ Oui, utiliser GGUF quand même", "hub.gguf_confirm_no": "✖ Annuler (Garder SafeTensors)", "hub.gguf_cancelled": "🛡️ Sélection GGUF annulée — priorité SafeTensors conservée.",
        "hub.no_dl_url": "⚠️ URL de téléchargement manquante sur la fiche.", "hub.recipe_saved": "💾 Recette enregistrée : {name}", "hub.recipe_loaded": "✅ Recette chargée : {name}",
        "hub.toggle_bypass_tip": "Activer / Contourner l'emplacement sans perdre le modèle choisi", "hub.clear_slot_tip": "Vider l'emplacement (None)", "hub.on_disk": "sur disque",
        "hub.detecting_gpu": "Détection du GPU...", "hub.no_qwen_disk": "⚠️ Aucun sur disque — Téléchargez via l'onglet 🌐 HuggingFace !",
        "hub.health_green": "✅ Stack Optimal Prêt", "hub.health_yellow": "⚠️ Action Recommandée", "hub.health_red": "❌ Composant Critique Manquant",
        "hub.comp_check_hdr": "🩺 Vérification des Composants & Précision ({arch})", "hub.equip_all_tip": "Équiper automatiquement les meilleurs CLIP + VAE dans les Nœuds [03] et [05]", "hub.equip_all_btn": "🪄 Équiper CLIP + VAE Optimaux ➔ [03]/[05]",
        "hub.actual_sys": "🖥️ Système Actuel :", "hub.proj_tier": "🎯 Palier Cible :", "hub.dl_qwen_hf": "📥 Télécharger Qwen3-VL sur HuggingFace", "hub.link_to_02": "🔗 Lier ➔ [02]",
        "hub.img_res_hdr": "🖼️ Ressources Image ([03] / [04])", "hub.vid_res_hdr": "🎬 Ressources Vidéo ([05] / [07])", "hub.models_lbl": "Modèles", "hub.res_lbl": "Ressources", "hub.dups_lbl": "Doublons",
        "hub.dyn_opt_hdr": "⚡ Optimisation Dynamique Sampler & CFG ([04] & [07])", "hub.apply_opt_tip": "Appliquer étapes, CFG et sampler optimaux aux Nœuds [04] et [07]",
        "hub.active_lora_prof": "🏷️ Profils LoRA Actifs & Mots-Clés :", "hub.no_triggers": "aucun mot-clé",
        "hub.cleared_slot": "🧹 Emplacement {slot} vidé ➔ None", "hub.equipped_opt": "🪄 CLIP/VAE optimaux équipés : {list}",
        "hub.confirm_del_btn": "⚠️ Confirmer la suppression ?", "hub.del_from_disk_tip": "Supprimer le fichier du disque (2 clics requis)",
        "hub.dup_keep": "✅ GARDER (Priorité Maximale)", "hub.dup_remove": "⚠️ DOUBLON", "hub.dup_of": "Doublon de :",
        "hub.no_dups_found": "✅ Aucun poids en doublon trouvé sur le disque ! Votre bibliothèque est propre.", "hub.no_local_match": "Aucun modèle/LoRA local correspondant. Cliquez sur 🔄 Re-scanner.",
        "hub.all_pill": "Tous", "hub.dl_cancelled": "🛑 Téléchargement annulé.", "hub.cancel_dl_btn": "✖ Annuler", "hub.select_gguf_btn": "⚠️ Choisir GGUF (2 Clics)"
    }
};

function ezUi(key, fallback = "") {
    const d = EZ_UI_I18N[EZ_ACTIVE_LOCALE] || EZ_UI_I18N.EN;
    if (d && typeof d[key] === "string" && d[key]) return d[key];
    if (EZ_UI_I18N.EN && typeof EZ_UI_I18N.EN[key] === "string" && EZ_UI_I18N.EN[key]) return EZ_UI_I18N.EN[key];
    return fallback || key;
}

function ingestEzLocalesPayload(payload) {
    if (!payload || typeof payload !== "object") return;
    if (payload.supported_languages && typeof payload.supported_languages === "object") {
        for (const [k, v] of Object.entries(payload.supported_languages)) {
            const code = String(k || "").trim().toUpperCase();
            if (!code) continue;
            EZ_LOCALE_LABELS[code] = String(v || `🌐 ${code}`);
            if (!EZ_SUPPORTED_LOCALES.includes(code)) EZ_SUPPORTED_LOCALES.push(code);
        }
    }
    if (payload.translations && typeof payload.translations === "object") {
        for (const [k, tbl] of Object.entries(payload.translations)) {
            const code = String(k || "").trim().toUpperCase();
            if (code && tbl && typeof tbl === "object") {
                EZ_PROJECT_TRANSLATIONS[code] = Object.assign({}, EZ_PROJECT_TRANSLATIONS[code] || {}, tbl);
            }
        }
    }
    const storedLoc = (typeof localStorage !== "undefined" && localStorage.getItem("ez_cinematrix_locale")) || "";
    if (!storedLoc && payload.active_locale) {
        const srvLoc = String(payload.active_locale).trim().toUpperCase();
        if (EZ_SUPPORTED_LOCALES.includes(srvLoc)) EZ_ACTIVE_LOCALE = srvLoc;
    }
}

async function hydrateEzProjectLocalesFromBackend() {
    if (EZ_LOCALES_HYDRATED) return;
    EZ_LOCALES_HYDRATED = true;
    try {
        if (api && typeof api.fetchApi === "function") {
            const r = await api.fetchApi("/ez_cinematrix/civitai/locales");
            if (r && r.status === 200) {
                const d = await r.json();
                ingestEzLocalesPayload(d);
            }
        }
    } catch (e) {}
}

const EZ_WIDGET_LOCALE_MAP = {
    content_rating_mode: { EN: "content_rating_mode (SFW/Uncensored/NSFW)", SV: "innehållsläge (SFW/Uncensored/NSFW)", ZH: "内容分级 (SFW/无审查/NSFW)", JA: "コンテンツモード (SFW/無検閲/NSFW)", ES: "modo_contenido (SFW/SinCensura/NSFW)", DE: "Inhaltsmodus (SFW/Unzensiert/NSFW)", FR: "mode_contenu (SFW/SansCensure/NSFW)" },
    generation_mode: { EN: "generation_mode", SV: "genereringsläge", ZH: "生成模式", JA: "生成モード", ES: "modo_generación", DE: "Generierungsmodus", FR: "mode_génération" },
    production_mode: { EN: "production_mode", SV: "produktionsläge", ZH: "制作模式", JA: "制作モード (I2VA/REF2VA)", ES: "modo_producción", DE: "Produktionsmodus", FR: "mode_production" },
    i2i_denoise: { EN: "i2i_denoise (Image Fidelity 0.01)", SV: "i2i_denoise (Bildtrohet 0.01)", ZH: "图生图重绘幅度 (i2i_denoise 0.01)", JA: "i2i_denoise (元画像維持度 0.01)", ES: "i2i_denoise (Fidelidad 0.01)", DE: "i2i_denoise (Bildtreue 0.01)", FR: "i2i_denoise (Fidélité 0.01)" },
    handoff_percent: { EN: "handoff_percent (Stage 1➔2 % 0.01)", SV: "handoff_percent (Steg 1➔2 % 0.01)", ZH: "阶段1➔2交接% (handoff_percent 0.01)", JA: "Stage 1➔2 移行% (handoff 0.01)", ES: "handoff_percent (Etapa 1➔2 % 0.01)", DE: "handoff_percent (Stufe 1➔2 % 0.01)", FR: "handoff_percent (Étape 1➔2 % 0.01)" },
    stage3_handoff_percent: { EN: "stage3_handoff_percent (Stage 2➔3 % 0.01)", SV: "stage3_handoff_percent (Steg 2➔3 % 0.01)", ZH: "阶段2➔3交接% (stage3_handoff 0.01)", JA: "Stage 2➔3 移行% (stage3 0.01)", ES: "stage3_handoff_percent (Etapa 2➔3 % 0.01)", DE: "stage3_handoff_percent (Stufe 2➔3 % 0.01)", FR: "stage3_handoff_percent (Étape 2➔3 % 0.01)" },
    subject_stance_posture: { EN: "subject_stance_posture (Posture)", SV: "subject_stance_posture (Kroppshållning)", ZH: "角色姿态与场景 (stance_posture)", JA: "姿勢 & シーン構成 (stance_posture)", ES: "postura_sujeto", DE: "Körperhaltung", FR: "posture_sujet" },
    body_choreography_preset: { EN: "body_choreography_preset (Choreo)", SV: "body_choreography_preset (Rörelseschema)", ZH: "动作与舞蹈编排 (choreography)", JA: "モーション & 振付 (choreography)", ES: "coreografía_cuerpo", DE: "Körper-Choreografie", FR: "chorégraphie_corps" },
    camera_trajectory_arc: { EN: "camera_trajectory_arc (Camera Arc)", SV: "camera_trajectory_arc (Kamerabana)", ZH: "镜头轨迹与升降 (camera_arc)", JA: "カメラ軌道 & アーク (camera_arc)", ES: "trayectoria_cámara", DE: "Kamera-Flugbahn", FR: "trajectoire_caméra" },
    scene_continuity_mode: { EN: "scene_continuity_mode (Stage / One-Shot / Multi-Cut)", SV: "scene_continuity_mode (Låst Scen / One-Shot / Scenklipp)", ZH: "场景连续性模式 (锁定 / 一镜到底 / 多场景剪辑)", JA: "シーン連続性モード (固定 / ワンカット / マルチシーン)", ES: "modo_continuidad_escena (Fijo / One-Shot / Cortes)", DE: "Szenen-Kontinuität (Fixiert / One-Shot / Schnitte)", FR: "mode_continuité_scène (Fixe / Plan-Séquence / Coupes)" },
    temporal_window_horizon: { EN: "temporal_window_horizon (PRO Focus Seam / 5s / 10s)", SV: "temporal_window_horizon (PRO Fokus-Skarv / 5s / 10s)", ZH: "时间窗口跨度 (PRO焦点接缝 / 5s / 10s)", JA: "時間ウィンドウ幅 (PROフォーカス継目 / 5s / 10s)", ES: "horizonte_ventana_temporal (PRO / 5s / 10s)", DE: "Zeitfenster-Horizont (PRO Fokus / 5s / 10s)", FR: "horizon_fenêtre_temporelle (PRO / 5s / 10s)" },
    rife_model: { EN: "rife_model", SV: "rife_modell", ZH: "RIFE补帧模型", JA: "RIFE補間モデル", ES: "modelo_rife", DE: "RIFE-Modell", FR: "modèle_rife" },
    rife_multiplier: { EN: "rife_multiplier", SV: "rife_multiplikator", ZH: "RIFE补帧倍率", JA: "RIFE補間倍率", ES: "multiplicador_rife", DE: "RIFE-Multiplikator", FR: "multiplicateur_rife" },
    rife_strength: { EN: "rife_strength", SV: "rife_styrka", ZH: "RIFE运动强度", JA: "RIFE補間強度", ES: "fuerza_rife", DE: "RIFE-Stärke", FR: "force_rife" },
    style_clip_strength_1: { EN: "style_clip_strength_1 (CLIP)", SV: "style_clip_strength_1 (CLIP)", ZH: "CLIP强度 1", JA: "CLIP強度 1", ES: "fuerza_clip_1", DE: "CLIP-Stärke 1", FR: "force_clip_1" },
    style_clip_strength_2: { EN: "style_clip_strength_2 (CLIP)", SV: "style_clip_strength_2 (CLIP)", ZH: "CLIP强度 2", JA: "CLIP強度 2", ES: "fuerza_clip_2", DE: "CLIP-Stärke 2", FR: "force_clip_2" },
    style_clip_strength_3: { EN: "style_clip_strength_3 (CLIP)", SV: "style_clip_strength_3 (CLIP)", ZH: "CLIP强度 3", JA: "CLIP強度 3", ES: "fuerza_clip_3", DE: "CLIP-Stärke 3", FR: "force_clip_3" },
    style_clip_strength_4: { EN: "style_clip_strength_4 (CLIP)", SV: "style_clip_strength_4 (CLIP)", ZH: "CLIP强度 4", JA: "CLIP強度 4", ES: "fuerza_clip_4", DE: "CLIP-Stärke 4", FR: "force_clip_4" },
    lora_1_vis_strength: { EN: "lora_1_vis_strength (VIS)", SV: "lora_1_vis_strength (VIS)", ZH: "LoRA 1 视觉强度 (VIS)", JA: "LoRA 1 視覚強度 (VIS)", ES: "lora_1_vis (VIS)", DE: "LoRA 1 VIS-Stärke", FR: "lora_1_vis (VIS)" },
    lora_2_vis_strength: { EN: "lora_2_vis_strength (VIS)", SV: "lora_2_vis_strength (VIS)", ZH: "LoRA 2 视觉强度 (VIS)", JA: "LoRA 2 視覚強度 (VIS)", ES: "lora_2_vis (VIS)", DE: "LoRA 2 VIS-Stärke", FR: "lora_2_vis (VIS)" },
    lora_3_vis_strength: { EN: "lora_3_vis_strength (VIS)", SV: "lora_3_vis_strength (VIS)", ZH: "LoRA 3 视觉强度 (VIS)", JA: "LoRA 3 視覚強度 (VIS)", ES: "lora_3_vis (VIS)", DE: "LoRA 3 VIS-Stärke", FR: "lora_3_vis (VIS)" },
    lora_4_vis_strength: { EN: "lora_4_vis_strength (VIS)", SV: "lora_4_vis_strength (VIS)", ZH: "LoRA 4 视觉强度 (VIS)", JA: "LoRA 4 視覚強度 (VIS)", ES: "lora_4_vis (VIS)", DE: "LoRA 4 VIS-Stärke", FR: "lora_4_vis (VIS)" },
    detailer_1x_model_name: { EN: "detailer_1x_model_name (1x Skin/Detail)", SV: "detailer_1x_model_name (1x Hud/Detalj)", ZH: "1x皮肤细节模型", JA: "1x肌ディテールモデル", ES: "modelo_detalle_1x", DE: "1x-Detailer-Modell", FR: "modèle_détail_1x" },
    coverage_preset: { EN: "coverage_preset (Camera Angle)", SV: "coverage_preset (Kameravinkel)", ZH: "机位覆盖预设 (coverage_preset)", JA: "カメラアングル設定 (coverage_preset)", ES: "angulo_camara (coverage_preset)", DE: "Kamerawinkel-Preset", FR: "angle_caméra (coverage_preset)" },
    focus_subject_or_action: { EN: "focus_subject_or_action", SV: "fokus_motiv_eller_handling", ZH: "特写焦点主体或动作", JA: "フォーカス対象・アクション", ES: "enfoque_sujeto_o_accion", DE: "Fokus-Subjekt oder Aktion", FR: "sujet_ou_action_cible" },
    axis_continuity_rule: { EN: "axis_continuity_rule (180° Axis)", SV: "axis_continuity_rule (180°-regeln)", ZH: "180°轴线连续性规则", JA: "180度イマジナリーライン規則", ES: "regla_eje_180", DE: "180°-Achsen-Kontinuität", FR: "règle_axe_180" },
    revoice_mode: { EN: "revoice_mode (40 Hz Lip-Sync)", SV: "röstbytesläge (40 Hz Lip-Sync)", ZH: "40Hz口型换声模式", JA: "40Hz口パク声質変換モード", ES: "modo_redoblaje_40hz", DE: "40-Hz-Neuvertonungsmodus", FR: "mode_redoublage_40hz" },
    sound_pack_name: { EN: "sound_pack_name (Voice Pack)", SV: "sound_pack_name (Röstpaket)", ZH: "声音包选择 (Sound Pack)", JA: "サウンドパック選択", ES: "paquete_voz (Sound Pack)", DE: "Sound-Pack-Auswahl", FR: "pack_vocal (Sound Pack)" },
    revoice_timbre_strength: { EN: "revoice_timbre_strength", SV: "röstklang_styrka", ZH: "音色替换强度", JA: "声質変換強度", ES: "fuerza_timbre_voz", DE: "Stimmklang-Stärke", FR: "force_timbre_vocal" }
};

const EZ_COVERAGE_AUTOWIRE_BTN_I18N = {
    EN: "⚡ Auto-Wire Scene Coverage Rig ([05]➔[16]➔[06]➔[07]➔[08])",
    SV: "⚡ Auto-Koppla Scen-Täckningsrigg ([05]➔[16]➔[06]➔[07]➔[08])",
    ZH: "⚡ 一键连接多机位覆盖管线 ([05]➔[16]➔[06]➔[07]➔[08])",
    JA: "⚡ シーンカバレッジ [16] リグを自動配線 ([05]➔[16]➔[06]➔[07]➔[08])",
    ES: "⚡ Auto-Conectar Rig de Cobertura ([05]➔[16]➔[06]➔[07]➔[08])",
    DE: "⚡ Szenen-Coverage-Rig automatisch verkabeln ([05]➔[16]➔[06]➔[07]➔[08])",
    FR: "⚡ Auto-Câbler le Rig Couverture de Scène ([05]➔[16]➔[06]➔[07]➔[08])"
};

const EZ_REFPACK_AUTOWIRE_BTN_I18N = {
    EN: "📦 Auto-Wire Standalone RefPack Rig",
    SV: "📦 Auto-Koppla Fristående RefPack-Rigg",
    ZH: "📦 一键连接独立 RefPack 构建管线",
    JA: "📦 スタンドアロン RefPack リグを自動配線",
    ES: "📦 Auto-Conectar Rig RefPack Independiente",
    DE: "📦 Eigenständiges RefPack-Rig automatisch verkabeln",
    FR: "📦 Auto-Câbler le Rig RefPack Autonome"
};

const EZ_DEMO_WIDGET_BINDINGS = [
    {
        classes: ["EZCinematrixQwenVLTimelineCompiler", "EZCinematrixQwen3VLMasterTimeline"],
        widgetName: "user_input",
        demoKey: "demo.02.user_input",
        legacyDefaults: []
    },
    {
        classes: ["EZCinematrixStudioNoteAndGuide"],
        widgetName: "custom_notes",
        demoKey: "demo.11.custom_notes",
        legacyDefaults: [
            "🎬 Studio Notes / PRO v3.10.0 Tips & Tricks:\n• EZ [01] T2I (Empty Canvas) is 100% sovereign — blocks all [01]/[13] reference bleed.\n• EZ [13] Slot [5] supports VLM Action->Prompt (0% pixel bleed), Timed Entry (slot5_timeline_entry_sec), and automatic 3D Pose-Bridge.\n• EZ [08] runs native SeedVR2 (4n+1 temporal diffusion) before RIFE 2x with enable_frequency_polish = false default.",
            "🎬 Studio Notes / PRO v3.10.20 & Open-Core v1.5.21:\n• EZ [16] Scene Coverage (Free & PRO): generate 8 matching camera angles (Close-Up, OTS, Hero, Overhead, Wide, Follow, 0px Re-Dub) from 1 shot via <Video 1>.\n• EZ [17] Vibe-Movie Studio (PRO): write 2–4 lines of vibe text to auto-script a 6-track NLE edit (V1–V3 / A1–A3) with 0.38s J/L-cuts & 512x512 Small-Face Refiner.\n• EZ [12] + [05] 40 Hz Sound Pack Lip-Sync Re-Voicing on the 39+51k AV clock + dynamic live-probed 8–80 GB+ system VRAM scaling."
        ]
    },
    {
        classes: ["EZCinematrixSunoMusicVideoStudio"],
        widgetName: "song_style_tags",
        demoKey: "demo.12.song_style_tags",
        legacyDefaults: []
    },
    {
        classes: ["EZCinematrixSceneCoverageAndAngles"],
        widgetName: "focus_subject_or_action",
        demoKey: "demo.16.focus_subject_or_action",
        legacyDefaults: []
    }
];

function normalizeEzDemoCandidateText(val) {
    return String(val == null ? "" : val).replace(/\s+/g, " ").trim();
}

function syncEzDemoTextWidgetsForNode(node, baseType) {
    if (!node || !Array.isArray(node.widgets)) return;
    for (const binding of EZ_DEMO_WIDGET_BINDINGS) {
        if (!binding.classes.includes(baseType)) continue;
        const w = node.widgets.find(item => item && item.name === binding.widgetName);
        if (!w || typeof w.value !== "string") continue;
        const curNorm = normalizeEzDemoCandidateText(w.value);
        if (!curNorm) continue;
        const knownNorms = new Set();
        for (const loc of Object.keys(EZ_PROJECT_TRANSLATIONS)) {
            const tbl = EZ_PROJECT_TRANSLATIONS[loc];
            if (tbl && typeof tbl[binding.demoKey] === "string") {
                knownNorms.add(normalizeEzDemoCandidateText(tbl[binding.demoKey]));
            }
        }
        for (const leg of binding.legacyDefaults) {
            knownNorms.add(normalizeEzDemoCandidateText(leg));
        }
        if (knownNorms.has(curNorm)) {
            const targetVal = ezTr(binding.demoKey, "");
            if (targetVal && w.value !== targetVal) {
                w.value = targetVal;
            }
        }
    }
}

const EZ_NODE_TITLE_KEY_MAP = {
    "EZCinematrixCanvasIngest": "node.01.title",
    "EZCinematrixQwenVLTimelineCompiler": "node.02.title",
    "EZCinematrixImageModelAndLoraSplitter": "node.03.title",
    "EZCinematrixKrea2ThreeStageSampler": "node.04.title",
    "EZCinematrixVideoEngineAndLoraStack": "node.05.title",
    "EZCinematrixVideoDirectorAndGuide": "node.06.title",
    "EZCinematrixJointAVTemporalSampler": "node.07.title",
    "EZCinematrixCinemaVaultPostAndCombine": "node.08.title",
    "EZCinematrixNeuralAnatomyContinuityDock": "node.09.title",
    "EZCinematrixCivitaiController": "node.10.title",
    "EZCinematrixStudioNoteAndGuide": "node.11.title",
    "EZCinematrixSunoMusicVideoStudio": "node.12.title",
    "EZCinematrixOmniReferenceLoader": "node.13.title",
    "EZ_13_Cinematrix_Omni_Reference_Loader": "node.13.title",
    "EZCinematrixPipelineSwitchboard": "node.14.title",
    "EZCinematrixRefPackBuilder": "node.15.title",
    "EZCinematrixSceneCoverageAndAngles": "node.16.title"
};

function resolveLocalizedSectionHeaderText(node, w) {
    const wName = w && typeof w.name === "string" ? w.name : "";
    if (wName === "rubrik_slot_1") return `═══ 🖼️ ${ezTr("omni.slot1_header", "[1] MAIN IMAGE // INPAINT / KEYPOINT-173 / CANNY / MATTE")} ═══`;
    if (wName === "rubrik_slot_2") return `═══ 👤 ${ezTr("omni.slot2_header", "[2] PERSON // REACTOR ONNX / KREA2 ADETAILER FACE-PASS")} ═══`;
    if (wName === "rubrik_slot_3") return `═══ 👗 ${ezTr("omni.slot3_header", "[3] CLOTHING // QWEN3-VL OUTFIT & MATERIAL GUIDE (ZERO COLLAGE)")} ═══`;
    if (wName === "rubrik_slot_4") return `═══ 🌆 ${ezTr("omni.slot4_header", "[4] BACKGROUND // DEPTH-ANYTHING / MIDAS / VLM ENVIRONMENT GUIDE")} ═══`;
    if (wName === "rubrik_slot_5") return `═══ 🎬 ${ezTr("omni.slot5_header", "[5] REFERENCE VIDEO // MOTION CAPTURE & KINETIC GUIDE")} ═══`;
    const initDefs = (node && node._ezInitialWidgetDefaults) || {};
    return String(initDefs[wName] || (w && w.value) || wName);
}

function applyEzLocaleToNode(node) {
    if (!node) return;
    const rawType = getEzNodeRawType(node);
    const baseType = stripEzEditionSuffix(rawType);
    const titleKey = EZ_NODE_TITLE_KEY_MAP[baseType] || EZ_NODE_TITLE_KEY_MAP[rawType];
    if (titleKey) {
        if (!node._ezOrigTitle) node._ezOrigTitle = String(node.title || "");
        const locTitle = ezTr(titleKey, "");
        if (locTitle) {
            let suffix = "";
            if (/\[Freemium\]/i.test(node._ezOrigTitle) || /_Freemium$/i.test(rawType)) {
                suffix = " [Freemium]";
            } else if (/—\s*PRO\b/i.test(node._ezOrigTitle) || /_PRO$/i.test(rawType)) {
                suffix = " — PRO";
            }
            node.title = locTitle.includes(suffix.trim()) && suffix ? locTitle : `${locTitle}${suffix}`;
        }
    }
    if (Array.isArray(node.widgets)) {
        for (const w of node.widgets) {
            if (!w || !w.name) continue;
            const entry = EZ_WIDGET_LOCALE_MAP[w.name];
            if (entry && entry[EZ_ACTIVE_LOCALE]) {
                w.label = entry[EZ_ACTIVE_LOCALE];
            } else if (entry) {
                w.label = w.name;
            }
        }
    }
    if (node._ezCoverageAutoWireBtn && typeof node._ezCoverageAutoWireBtn === "object") {
        node._ezCoverageAutoWireBtn.label = EZ_COVERAGE_AUTOWIRE_BTN_I18N[EZ_ACTIVE_LOCALE] || EZ_COVERAGE_AUTOWIRE_BTN_I18N.EN;
    }
    if (node._ezRefPackAutoWireBtn && typeof node._ezRefPackAutoWireBtn === "object") {
        node._ezRefPackAutoWireBtn.label = EZ_REFPACK_AUTOWIRE_BTN_I18N[EZ_ACTIVE_LOCALE] || EZ_REFPACK_AUTOWIRE_BTN_I18N.EN;
    }
    syncEzDemoTextWidgetsForNode(node, baseType);
    if (typeof node._ezRefreshOmniLocale === "function") node._ezRefreshOmniLocale();
    if (typeof node._ezRefreshCanvas01Locale === "function") node._ezRefreshCanvas01Locale();
    if (typeof node._ezRefreshLiveMonitorLocale === "function") node._ezRefreshLiveMonitorLocale();
    if (typeof node._ezRefreshVaultLocale === "function") node._ezRefreshVaultLocale();
    if (typeof node._ezRefreshKrea2Locale === "function") node._ezRefreshKrea2Locale();
    if (typeof node._ezRefreshSunoLocale === "function") node._ezRefreshSunoLocale();
    if (typeof node._ezRefreshSwitchboardLocale === "function") node._ezRefreshSwitchboardLocale();
    if (typeof node._ezRefreshNegDrawer === "function") node._ezRefreshNegDrawer();
    if (typeof node._ezRefreshMultiPromptLocale === "function") node._ezRefreshMultiPromptLocale();
    if (typeof node._ezOnApplyLocale === "function") node._ezOnApplyLocale(EZ_ACTIVE_LOCALE);
}

const EZ_STUDIO_NOTE_I18N = {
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

function collapseEzStudioNoteNativeWidgets(node, hideRaw = true) {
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

const EZ_SWITCHBOARD_GROUPS = {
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

function syncEzSwitchboardToGraph(node) {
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

function mountEzPipelineSwitchboardWidget(node) {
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
            info.btn.innerHTML = `<span>${info.label}</span><span style="font-size:9px;padding:1px 4px;border-radius:3px;background:${isOn ? "#065f46" : "#581c87"};color:#fff;">${isOn ? "ON" : offLbl}</span>`;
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

function mountEzStudioNoteWidget(node, execMeta = null) {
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

function mountEzSunoStudioHudWidget(node, sm = null) {
    if (!node) return;
    if (sm && typeof sm === "object") {
        node._ezLastSunoMeta = sm;
    }
    const meta = sm || node._ezLastSunoMeta || null;
    if (typeof node._ezSunoSplitRatio !== "number") {
        const savedRatio = parseFloat(localStorage.getItem("ez_suno_split_ratio") || "0.42");
        node._ezSunoSplitRatio = (!isNaN(savedRatio) && savedRatio >= 0.20 && savedRatio <= 0.78) ? savedRatio : 0.42;
    }
    const computeSunoHudHeight = () => {
        const nodeH = Array.isArray(node.size) ? Number(node.size[1] || 700) : 700;
        const fixedOverhead = 340;
        const flexArea = Math.max(320, nodeH - fixedOverhead);
        const ratio = Math.max(0.22, Math.min(0.78, Number(node._ezSunoSplitRatio || 0.44)));
        return Math.round(Math.max(225, Math.min(flexArea - 80, flexArea * ratio)));
    };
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
            <span class="ez-suno-title" style="font-size:11px;color:#f0abfc;font-weight:bold;letter-spacing:0.3px;">🎵 SUNO MASTER AUDIO PLAYER (48 kHz STEREO)</span>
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
          <div class="ez-suno-lyr-box" style="flex:1;min-height:48px;overflow-y:auto;overflow-x:hidden;background:#0c0d12;border:1px solid #1e293b;border-radius:5px;padding:6px 8px;font-size:9.5px;line-height:1.45;color:#94a3b8;white-space:pre-wrap;word-break:break-word;"></div>
        `;
        forwardRightClickToNode(wrap, node);
        node._ezSunoHudDom = wrap;
        const mvBarEl = wrap.querySelector(".ez-suno-mv-bar");
        if (mvBarEl) {
            for (const evName of ["pointerdown", "mousedown", "click"]) {
                mvBarEl.addEventListener(evName, (ev) => ev.stopPropagation());
            }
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
            metaBar.innerHTML = `<span>🎼 <b>${ezUi("suno.style_lbl", "Style:")}</b> ${tagsTxt.slice(0, 68).replace(/</g, "&lt;")}</span><span>•</span><span>🔊 <b>${ezUi("suno.format_lbl", "Format:")}</b> 48 kHz Stereo WAV</span>`;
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

let EZ_PITCH_SAFE_MODE = (typeof localStorage !== "undefined" && localStorage.getItem("ez_cinematrix_pitch_safe") === "1");
const EZ_PITCH_EXPLICIT_RE = /\b(?:nsfw|erotic|explicit|intimate|vulva|labia|genital|penetration|orgy|threesome|masturbat\w*|nude|nudity)\b/i;

function applyEzPitchSafeFilterToNode(node) {
    if (!node || !Array.isArray(node.widgets)) return;
    for (const w of node.widgets) {
        if (!w || !w.options || !Array.isArray(w.options.values) || w.options.values.length < 2) continue;
        if (!Array.isArray(w._ezFullComboValues)) {
            w._ezFullComboValues = [...w.options.values];
        }
        const fullVals = w._ezFullComboValues;
        const hasExplicit = fullVals.some(v => EZ_PITCH_EXPLICIT_RE.test(String(v || "")));
        if (!hasExplicit) continue;
        if (EZ_PITCH_SAFE_MODE) {
            const safeVals = fullVals.filter(v => !EZ_PITCH_EXPLICIT_RE.test(String(v || "")));
            if (safeVals.length > 0) {
                w.options.values = safeVals;
                if (EZ_PITCH_EXPLICIT_RE.test(String(w.value || ""))) {
                    w._ezPrePitchValue = w.value;
                    w.value = safeVals[0];
                }
            }
        } else {
            w.options.values = [...fullVals];
            if (w._ezPrePitchValue && fullVals.includes(w._ezPrePitchValue)) {
                w.value = w._ezPrePitchValue;
                w._ezPrePitchValue = null;
            }
        }
    }
}

function setEzPitchSafeMode(enabled) {
    EZ_PITCH_SAFE_MODE = Boolean(enabled);
    try { localStorage.setItem("ez_cinematrix_pitch_safe", EZ_PITCH_SAFE_MODE ? "1" : "0"); } catch (e) {}
    if (app && app.graph && Array.isArray(app.graph._nodes)) {
        for (const n of app.graph._nodes) {
            applyEzPitchSafeFilterToNode(n);
        }
        app.graph.setDirtyCanvas(true, true);
    }
}

function setEzActiveLocale(nextLoc) {
    const cleanLoc = String(nextLoc || "").trim().toUpperCase();
    if (!cleanLoc) return;
    if (!EZ_SUPPORTED_LOCALES.includes(cleanLoc)) EZ_SUPPORTED_LOCALES.push(cleanLoc);
    EZ_ACTIVE_LOCALE = cleanLoc;
    try { localStorage.setItem("ez_cinematrix_locale", EZ_ACTIVE_LOCALE); } catch (e) {}
    try {
        if (api && typeof api.fetchApi === "function") {
            api.fetchApi("/ez_cinematrix/civitai/locales", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ active_locale: EZ_ACTIVE_LOCALE })
            }).catch(() => {});
        }
    } catch (e) {}
    const activeGraph = (app && app.canvas && app.canvas.graph) || (app && app.graph) || null;
    const gNodes = getEzGraphNodesList(activeGraph);
    if (gNodes.length > 0) {
        for (const n of gNodes) {
            applyEzLocaleToNode(n);
            if (typeof n._ezRenderStudioNote === "function") n._ezRenderStudioNote();
            if (typeof n._ezSyncCivitaiHubViews === "function") n._ezSyncCivitaiHubViews();
            if (typeof n._ezRefreshLoraExtender === "function") n._ezRefreshLoraExtender(false);
            if (typeof n._ezRefreshNegDrawer === "function") n._ezRefreshNegDrawer();
        }
        if (activeGraph && typeof activeGraph.setDirtyCanvas === "function") {
            activeGraph.setDirtyCanvas(true, true);
        }
    }
}

const EZ_NODE_DATA_REGISTRY = {};

function extractEzWidgetSpecs(nodeData) {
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

function styleEzSectionHeaderWidget(node, w) {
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

const EZ_NEW_LORA4_AND_BYPASS_WIDGETS = new Set([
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

const EZ_INSERTED_WIDGET_NAMES = new Set([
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

function setEzLoraWidgetCollapsed(w, collapsed) {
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

function getEzExtraLoraSlotWidgetNames(isVideo, slotIdx) {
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

function mountEzLoraExtenderWidget(node, baseTypeName) {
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

function hideRawCustomNegativeWidget(node, targetName = "custom_negative_prompt") {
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

const EZ_MULTI_PROMPT_RUNNER_STATE = {
    running: false,
    abortRequested: false,
    activeProjectId: "",
    activeSceneIndex: 0,
    totalScenes: 0,
    cachedRefpacks: ["Follow [13]", "None"],
    refpacksLoaded: false,
};

function ezSplitTextToSceneCardsLocal(rawText, mode = "video_movie", defaultDur = 10.0) {
    const txt = String(rawText || "").replace(/\r\n/g, "\n").replace(/\r/g, "\n").trim();
    if (!txt) return [];
    let blocks = [];
    if (/^\s*(?:---+|===+|\*\*\*+)\s*$/m.test(txt)) {
        blocks = txt.split(/^\s*(?:---+|===+|\*\*\*+)\s*$/m).map(s => s.trim()).filter(Boolean);
    } else if (/^\s*\[?\s*(?:scene|scen|prompt|shot|akt|act)\s*\d+\s*[\]:\-]?/im.test(txt)) {
        blocks = txt
            .split(/^(?=\s*\[?\s*(?:scene|scen|prompt|shot|akt|act)\s*\d+\s*[\]:\-]?)/im)
            .map(s => s.replace(/^\s*\[?\s*(?:scene|scen|prompt|shot|akt|act)\s*\d+\s*[\]:\-]?\s*/i, "").trim())
            .filter(Boolean);
    } else if ((txt.match(/^\s*\d+[\.\)]\s+\S+/gm) || []).length >= 2) {
        blocks = txt
            .split(/^(?=\s*\d+[\.\)]\s+)/m)
            .map(s => s.replace(/^\s*\d+[\.\)]\s+/, "").trim())
            .filter(Boolean);
    } else if (txt.includes("\n\n")) {
        const cands = txt.split(/\n\s*\n+/).map(s => s.trim()).filter(Boolean);
        blocks = cands.length >= 2 ? cands : [txt];
    } else {
        blocks = [txt];
    }
    return blocks.map((blk, i) => {
        let p = blk;
        let refpack = "Follow [13]";
        let dur = Number(defaultDur) || 10;
        let cont = mode === "image_batch" ? "standalone" : (i === 0 ? "start" : "seamless_frame_and_refpack");
        const mRp = p.match(/\[\s*refpack\s*:\s*([^\]]+)\]/i);
        if (mRp) { refpack = mRp[1].trim(); p = (p.slice(0, mRp.index) + p.slice(mRp.index + mRp[0].length)).trim(); }
        const mDur = p.match(/\[\s*(?:dur|duration|length)\s*:\s*(\d+(?:\.\d+)?)\s*s?\s*\]/i);
        if (mDur) { dur = Math.max(2, Math.min(180, parseFloat(mDur[1]) || dur)); p = (p.slice(0, mDur.index) + p.slice(mDur.index + mDur[0].length)).trim(); }
        const mCut = p.match(/\[\s*(?:cut|continuity|mode)\s*:\s*([^\]]+)\]/i);
        if (mCut) {
            const cLow = mCut[1].trim().toLowerCase();
            if (cLow.includes("hard") || cLow.includes("refpack_only")) cont = "hard_cut_refpack_only";
            else if (cLow.includes("standalone") || cLow.includes("frist")) cont = "standalone";
            else if (cLow.includes("seamless") || cLow.includes("frame")) cont = "seamless_frame_and_refpack";
            p = (p.slice(0, mCut.index) + p.slice(mCut.index + mCut[0].length)).trim();
        }
        return {
            id: `scene_${String(i + 1).padStart(2, "0")}`,
            index: i + 1,
            enabled: true,
            prompt: p.replace(/\s{2,}/g, " ").trim(),
            negative_override: "",
            refpack_file: refpack,
            refpack_role_filter: "ALL",
            continuity_mode: cont,
            duration_sec: dur,
            seed_offset: 0,
            status: "pending",
            video_path: "",
            last_frame_path: "",
            staged_input_name: "",
        };
    }).filter(c => c.prompt);
}

async function ezFetchSequencerRefpacks() {
    try {
        const resp = await api.fetchApi("/ez_cinematrix/multi_prompt/refpacks");
        if (resp && resp.ok) {
            const data = await resp.json();
            if (data && Array.isArray(data.refpacks) && data.refpacks.length > 0) {
                EZ_MULTI_PROMPT_RUNNER_STATE.cachedRefpacks = data.refpacks;
                EZ_MULTI_PROMPT_RUNNER_STATE.refpacksLoaded = true;
                return data.refpacks;
            }
        }
    } catch (e) {}
    return EZ_MULTI_PROMPT_RUNNER_STATE.cachedRefpacks;
}

function ezFindSiblingNodeByBaseType(anchorNode, baseTypeName) {
    if (!app || !app.graph || !Array.isArray(app.graph._nodes)) return null;
    const myEd = detectEzNodeEdition(anchorNode);
    const sameEd = app.graph._nodes.find(n => n && stripEzEditionSuffix(n.type) === baseTypeName && detectEzNodeEdition(n) === myEd);
    return sameEd || app.graph._nodes.find(n => n && stripEzEditionSuffix(n.type) === baseTypeName) || null;
}

function ezSetNodeWidgetValue(targetNode, widgetName, val) {
    if (!targetNode || !Array.isArray(targetNode.widgets)) return false;
    const w = targetNode.widgets.find(x => x && x.name === widgetName);
    if (!w) return false;
    w.value = val;
    targetNode.properties = targetNode.properties || {};
    targetNode.properties._ez_widget_map = targetNode.properties._ez_widget_map || {};
    targetNode.properties._ez_widget_map[widgetName] = val;
    if (typeof w.callback === "function") {
        try { w.callback(val, app.canvas, targetNode, [0, 0], null); } catch (e) {}
    }
    return true;
}

function ezWaitForSingleComfyQueueCompletion(vaultNodeId) {
    return new Promise((resolve, reject) => {
        let settled = false;
        let capturedVaultOutput = null;
        let capturedImagesOutput = null;
        const cleanup = () => {
            try { api.removeEventListener("executed", onExecuted); } catch (e) {}
            try { api.removeEventListener("executing", onExecuting); } catch (e) {}
            try { api.removeEventListener("execution_error", onError); } catch (e) {}
            try { api.removeEventListener("execution_interrupted", onInterrupted); } catch (e) {}
        };
        const finishOk = () => {
            if (settled) return;
            settled = true;
            cleanup();
            resolve({ vault: capturedVaultOutput, images: capturedImagesOutput });
        };
        const finishErr = (msg) => {
            if (settled) return;
            settled = true;
            cleanup();
            reject(new Error(msg));
        };
        const onExecuted = (ev) => {
            const d = (ev && ev.detail) || {};
            const out = d.output || {};
            if (Array.isArray(out.ez_video) && out.ez_video.length > 0) {
                capturedVaultOutput = out.ez_video[0];
            } else if (vaultNodeId && String(d.node) === String(vaultNodeId) && Array.isArray(out.gifs) && out.gifs.length > 0) {
                capturedVaultOutput = out.gifs[0];
            }
            if (Array.isArray(out.ez_images) && out.ez_images.length > 0) {
                capturedImagesOutput = out.ez_images;
            }
        };
        const onExecuting = (ev) => {
            const d = ev ? ev.detail : null;
            if (d === null || (typeof d === "object" && d && d.node === null)) {
                setTimeout(finishOk, 120);
            }
        };
        const onError = (ev) => {
            const d = (ev && ev.detail) || {};
            finishErr(d.exception_message || "ComfyUI execution error");
        };
        const onInterrupted = () => finishErr("Execution interrupted by user");
        api.addEventListener("executed", onExecuted);
        api.addEventListener("executing", onExecuting);
        api.addEventListener("execution_error", onError);
        api.addEventListener("execution_interrupted", onInterrupted);
    });
}

function mountEzMultiPromptSequencerWidget(node, defaultMode = "image_batch") {
    if (!node) return;
    hideRawCustomNegativeWidget(node, "multi_prompt_queue_json");
    const getBackingWidget = () => (Array.isArray(node.widgets) ? node.widgets.find(w => w && w.name === "multi_prompt_queue_json") : null);

    const makeDefaultState = () => ({
        schema: "ez_multi_prompt_queue_v1",
        project_id: `movie_${new Date().toISOString().slice(0, 19).replace(/[-:T]/g, "").slice(0, 14)}`,
        mode: defaultMode === "video_movie" ? "video_movie" : "image_batch",
        global_seed_step: "increment",
        stitch_transition: "micro_audio_xfade",
        vlm_compile_mode: "auto",
        bgm_audio_path: "",
        master_video_info: null,
        scenes: [],
    });

    const loadStateFromWidget = () => {
        const w = getBackingWidget();
        const raw = w ? String(w.value || "").trim() : "";
        if (raw && raw.startsWith("{")) {
            try {
                const parsed = JSON.parse(raw);
                if (parsed && typeof parsed === "object") {
                    const st = Object.assign(makeDefaultState(), parsed);
                    st.scenes = Array.isArray(parsed.scenes) ? parsed.scenes : [];
                    return st;
                }
            } catch (e) {}
        }
        return makeDefaultState();
    };

    const persistState = (st) => {
        node._ezMpState = st;
        const w = getBackingWidget();
        const payload = (st.scenes && st.scenes.length > 0) ? JSON.stringify(st) : "";
        if (w) {
            w.value = payload;
            node.properties = node.properties || {};
            node.properties._ez_widget_map = node.properties._ez_widget_map || {};
            node.properties._ez_widget_map.multi_prompt_queue_json = payload;
        }
    };

    if (!node._ezMpState) {
        node._ezMpState = loadStateFromWidget();
    }

    if (!node._ezMpDom) {
        const wrap = document.createElement("div");
        wrap.style.cssText = "background:#090b12;border:1px solid rgba(56,189,248,0.45);border-radius:6px;padding:6px;margin-top:4px;font-family:monospace;color:#e2e8f0;display:flex;flex-direction:column;gap:6px;box-sizing:border-box;width:100%;";
        wrap.innerHTML = `
          <div style="display:flex;align-items:center;gap:6px;">
            <button type="button" class="ez-mp-toggle-btn" style="flex:1;background:linear-gradient(90deg,#0f172a,#172554);color:#bae6fd;border:1px solid #38bdf8;border-radius:4px;padding:5px 8px;font-size:10px;font-weight:bold;cursor:pointer;display:flex;justify-content:space-between;align-items:center;gap:6px;">
              <span class="ez-mp-title">📋 MULTI-PROMPT & SCENE SEQUENCER</span>
              <span class="ez-mp-badge" style="background:#0c4a6e;color:#7dd3fc;border:1px solid #38bdf8;border-radius:3px;padding:1px 6px;font-size:9px;">0 SCENES</span>
            </button>
          </div>
          <div class="ez-mp-body" style="display:none;flex-direction:column;gap:6px;border-top:1px solid #1e293b;padding-top:6px;">
            <div style="display:flex;gap:4px;flex-wrap:wrap;align-items:center;">
              <select class="ez-mp-mode-sel" style="background:#0f172a;color:#38bdf8;border:1px solid #334155;border-radius:4px;padding:3px 5px;font-size:9.5px;font-weight:bold;">
                <option value="image_batch">🖼️ Image Batch</option>
                <option value="video_movie">🎬 Long-Film Video</option>
              </select>
              <button type="button" class="ez-mp-add-btn" style="background:#065f46;color:#d1fae5;border:1px solid #10b981;border-radius:4px;padding:3px 7px;font-size:9.5px;font-weight:bold;cursor:pointer;">+ Add Scene</button>
              <button type="button" class="ez-mp-paste-btn" style="background:#1e1b4b;color:#c7d2fe;border:1px solid #6366f1;border-radius:4px;padding:3px 7px;font-size:9.5px;font-weight:bold;cursor:pointer;">📋 Paste List</button>
              <button type="button" class="ez-mp-import-btn" style="background:#1e293b;color:#cbd5e1;border:1px solid #475569;border-radius:4px;padding:3px 6px;font-size:9px;cursor:pointer;">📂 Import</button>
              <button type="button" class="ez-mp-export-btn" style="background:#1e293b;color:#cbd5e1;border:1px solid #475569;border-radius:4px;padding:3px 6px;font-size:9px;cursor:pointer;">💾 Export</button>
              <button type="button" class="ez-mp-clear-btn" style="margin-left:auto;background:#450a0a;color:#fecaca;border:1px solid #b91c1c;border-radius:4px;padding:3px 6px;font-size:9px;cursor:pointer;">✕</button>
            </div>
            <div class="ez-mp-paste-drawer" style="display:none;flex-direction:column;gap:4px;background:#0d1321;border:1px solid #4f46e5;border-radius:5px;padding:6px;">
              <div style="font-size:9px;color:#a5b4fc;">Separate prompts with <b>---</b>, <b>Scene 1:</b>, <b>1. ...</b> or blank lines. Optional tags: <code>[refpack: name]</code> <code>[duration: 12s]</code> <code>[cut: hard|seamless|standalone]</code></div>
              <textarea class="ez-mp-paste-ta" rows="4" placeholder="Scene 1: Warrior arrives at neon temple [duration: 10s]\n---\nScene 2: Draws glowing blade in rain [cut: seamless] [duration: 10s]" style="width:100%;box-sizing:border-box;background:#06080f;color:#e2e8f0;border:1px solid #334155;border-radius:4px;padding:5px;font-family:monospace;font-size:10px;resize:vertical;"></textarea>
              <div style="display:flex;gap:4px;">
                <button type="button" class="ez-mp-paste-apply" style="flex:1;background:#4f46e5;color:#fff;border:none;border-radius:4px;padding:4px 8px;font-size:9.5px;font-weight:bold;cursor:pointer;">⚡ Split into Scene Cards</button>
                <button type="button" class="ez-mp-paste-cancel" style="background:#1e293b;color:#94a3b8;border:1px solid #334155;border-radius:4px;padding:4px 8px;font-size:9.5px;cursor:pointer;">Close</button>
              </div>
            </div>
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:4px;background:#0f172a;padding:4px;border-radius:4px;border:1px solid #1e293b;">
              <label style="display:flex;flex-direction:column;gap:2px;font-size:8.5px;color:#94a3b8;">Project ID
                <input type="text" class="ez-mp-pid" style="background:#06080f;color:#e2e8f0;border:1px solid #334155;border-radius:3px;padding:2px 4px;font-size:9px;font-family:monospace;" />
              </label>
              <label style="display:flex;flex-direction:column;gap:2px;font-size:8.5px;color:#94a3b8;">VLM Speed Mode ([02])
                <select class="ez-mp-vlm-sel" style="background:#06080f;color:#38bdf8;border:1px solid #334155;border-radius:3px;padding:2px 4px;font-size:9px;font-weight:bold;">
                  <option value="auto">⚡ Auto (Compact Img / Full Vid)</option>
                  <option value="compact_image_only">🖼️ Compact Image VLM (~220t)</option>
                  <option value="direct_bypass">🚀 Direct Bypass (0s VLM)</option>
                  <option value="full_timeline">🎬 Full Video Timeline</option>
                </select>
              </label>
              <label style="display:flex;flex-direction:column;gap:2px;font-size:8.5px;color:#94a3b8;">Seed Mode
                <select class="ez-mp-seed-sel" style="background:#06080f;color:#e2e8f0;border:1px solid #334155;border-radius:3px;padding:2px 4px;font-size:9px;">
                  <option value="increment">Increment (+1)</option>
                  <option value="random">Random / Scene</option>
                  <option value="fixed">Fixed Seed</option>
                </select>
              </label>
              <label style="display:flex;flex-direction:column;gap:2px;font-size:8.5px;color:#94a3b8;">Master Stitch
                <select class="ez-mp-stitch-sel" style="background:#06080f;color:#e2e8f0;border:1px solid #334155;border-radius:3px;padding:2px 4px;font-size:9px;">
                  <option value="micro_audio_xfade">25ms Audio Xfade</option>
                  <option value="hard_cut">Hard Cut (Exact)</option>
                  <option value="short_dissolve">0.25s Dissolve</option>
                </select>
              </label>
            </div>
            <div class="ez-mp-cards" style="display:flex;flex-direction:column;gap:5px;max-height:300px;overflow-y:auto;padding-right:2px;"></div>
            <div style="display:flex;gap:5px;align-items:center;flex-wrap:wrap;border-top:1px solid #1e293b;padding-top:5px;">
              <button type="button" class="ez-mp-run-btn" style="flex:1;background:linear-gradient(90deg,#0284c7,#7c3aed);color:#fff;border:none;border-radius:4px;padding:6px 10px;font-size:10px;font-weight:bold;cursor:pointer;">▶ Run Sequence (1-Click)</button>
              <button type="button" class="ez-mp-stop-btn" style="display:none;background:#b91c1c;color:#fff;border:none;border-radius:4px;padding:6px 10px;font-size:10px;font-weight:bold;cursor:pointer;">⏹ Stop</button>
              <button type="button" class="ez-mp-stitch-btn" style="background:#0f766e;color:#ccfbf1;border:1px solid #14b8a6;border-radius:4px;padding:6px 9px;font-size:9.5px;font-weight:bold;cursor:pointer;">🎬 Stitch Master MP4</button>
            </div>
            <div class="ez-mp-status" style="font-size:9px;color:#7dd3fc;min-height:14px;"></div>
            <div class="ez-mp-master-box" style="display:none;flex-direction:column;gap:4px;background:#052e16;border:1px solid #22c55e;border-radius:5px;padding:5px;">
              <div style="display:flex;justify-content:space-between;align-items:center;font-size:9.5px;color:#86efac;font-weight:bold;">
                <span class="ez-mp-master-lbl">🎬 MASTER FILM READY</span>
                <a class="ez-mp-master-link" target="_blank" style="color:#38bdf8;text-decoration:underline;font-size:9px;">⬇ OPEN MP4</a>
              </div>
              <video class="ez-mp-master-vid" controls playsinline style="width:100%;max-height:220px;background:#000;border-radius:4px;"></video>
            </div>
          </div>
        `;
        forwardRightClickToNode(wrap, node);
        node._ezMpDom = wrap;
        if (typeof node.addDOMWidget === "function") {
            node.addDOMWidget("ez_multi_prompt_sequencer", "div", wrap, { serialize: false, hideOnZoom: false });
        }

        const toggleBtn = wrap.querySelector(".ez-mp-toggle-btn");
        const titleSpan = wrap.querySelector(".ez-mp-title");
        const badgeSpan = wrap.querySelector(".ez-mp-badge");
        const bodyEl = wrap.querySelector(".ez-mp-body");
        const modeSel = wrap.querySelector(".ez-mp-mode-sel");
        const addBtn = wrap.querySelector(".ez-mp-add-btn");
        const pasteBtn = wrap.querySelector(".ez-mp-paste-btn");
        const pasteDrawer = wrap.querySelector(".ez-mp-paste-drawer");
        const pasteTa = wrap.querySelector(".ez-mp-paste-ta");
        const pasteApply = wrap.querySelector(".ez-mp-paste-apply");
        const pasteCancel = wrap.querySelector(".ez-mp-paste-cancel");
        const importBtn = wrap.querySelector(".ez-mp-import-btn");
        const exportBtn = wrap.querySelector(".ez-mp-export-btn");
        const clearBtn = wrap.querySelector(".ez-mp-clear-btn");
        const pidInp = wrap.querySelector(".ez-mp-pid");
        const vlmSel = wrap.querySelector(".ez-mp-vlm-sel");
        const seedSel = wrap.querySelector(".ez-mp-seed-sel");
        const stitchSel = wrap.querySelector(".ez-mp-stitch-sel");
        const cardsBox = wrap.querySelector(".ez-mp-cards");
        const runBtn = wrap.querySelector(".ez-mp-run-btn");
        const stopBtn = wrap.querySelector(".ez-mp-stop-btn");
        const stitchBtn = wrap.querySelector(".ez-mp-stitch-btn");
        const statusEl = wrap.querySelector(".ez-mp-status");
        const masterBox = wrap.querySelector(".ez-mp-master-box");
        const masterLbl = wrap.querySelector(".ez-mp-master-lbl");
        const masterLink = wrap.querySelector(".ez-mp-master-link");
        const masterVid = wrap.querySelector(".ez-mp-master-vid");

        const setStatus = (msg, color = "#7dd3fc") => {
            if (statusEl) { statusEl.textContent = msg; statusEl.style.color = color; }
        };

        const showMasterVideo = (res) => {
            if (!res || !res.filename) return;
            const url = buildViewUrl(res.filename, res.subfolder || "", res.type || "output");
            masterBox.style.display = "flex";
            masterLbl.textContent = `🎬 MASTER READY (${res.clip_count || 1} scenes · ${res.total_duration_sec || "?"}s)`;
            masterLink.href = url;
            masterVid.src = url;
        };

        const updateHeaderLocaleAndBadge = () => {
            const st = node._ezMpState || makeDefaultState();
            const enCount = (st.scenes || []).filter(s => s && s.enabled !== false && String(s.prompt || "").trim()).length;
            const totalCount = (st.scenes || []).length;
            if (titleSpan) titleSpan.textContent = ezTr("mp.drawer_title", "📋 MULTI-PROMPT & SCENE SEQUENCER");
            if (addBtn) addBtn.textContent = ezTr("mp.add_scene", "+ Add Scene");
            if (pasteBtn) pasteBtn.textContent = ezTr("mp.paste_list", "📋 Paste List");
            if (runBtn) runBtn.textContent = ezTr("mp.run_seq", "▶ Run Sequence (1-Click)");
            if (stopBtn) stopBtn.textContent = ezTr("mp.stop_seq", "⏹ Stop");
            if (stitchBtn) stitchBtn.textContent = ezTr("mp.stitch_master", "🎬 Stitch Master MP4");
            if (importBtn) importBtn.textContent = ezTr("mp.import_json", "📂 Import");
            if (exportBtn) exportBtn.textContent = ezTr("mp.export_json", "💾 Export");
            if (modeSel && modeSel.options.length >= 2) {
                modeSel.options[0].textContent = ezTr("mp.mode_image", "🖼️ Image Batch");
                modeSel.options[1].textContent = ezTr("mp.mode_video", "🎬 Long-Film Video");
            }
            if (badgeSpan) {
                const modeTag = st.mode === "video_movie" ? "VIDEO" : "IMAGE";
                const vlmTag = st.vlm_compile_mode === "direct_bypass" ? " · 0s VLM" : (st.vlm_compile_mode === "compact_image_only" ? " · COMPACT" : "");
                badgeSpan.textContent = totalCount > 0 ? `⚡ ${enCount}/${totalCount} · ${modeTag}${vlmTag}` : "0 SCENES";
                badgeSpan.style.background = enCount >= 2 ? "#064e3b" : "#0c4a6e";
                badgeSpan.style.color = enCount >= 2 ? "#34d399" : "#7dd3fc";
            }
        };

        const executeSingleVideoScenePass = async (st, scIdx, prevStagedInputName) => {
            const sc = st.scenes[scIdx];
            if (!sc) return prevStagedInputName;
            const node01 = ezFindSiblingNodeByBaseType(node, "EZCinematrixCanvasIngest");
            const node02 = stripEzEditionSuffix(node.type) === "EZCinematrixQwenVLTimelineCompiler"
                ? node : ezFindSiblingNodeByBaseType(node, "EZCinematrixQwenVLTimelineCompiler");
            const node13 = ezFindSiblingNodeByBaseType(node, "EZCinematrixOmniReferenceLoader");
            const node14 = ezFindSiblingNodeByBaseType(node, "EZCinematrixPipelineSwitchboard");
            const node08 = ezFindSiblingNodeByBaseType(node, "EZCinematrixCinemaVault");

            // Check Switchboard [14] RefPack bypass shield
            let rpBypassed14 = false;
            if (node14 && Array.isArray(node14.widgets)) {
                const wRp15 = node14.widgets.find(w => w && w.name === "enable_refpack_builder_15");
                if (wRp15 && wRp15.value === false) rpBypassed14 = true;
            }

            // Configure [02] with fresh scene prompt + duration (clear queue JSON so [02] runs 1 fresh context pass)
            const savedQueue02 = node02 && Array.isArray(node02.widgets)
                ? ((node02.widgets.find(w => w && w.name === "multi_prompt_queue_json") || {}).value || "")
                : "";
            if (node02) {
                ezSetNodeWidgetValue(node02, "user_input", sc.prompt);
                ezSetNodeWidgetValue(node02, "multi_prompt_queue_json", "");
                if (sc.duration_sec > 0) {
                    ezSetNodeWidgetValue(node02, "master_duration", "custom");
                    ezSetNodeWidgetValue(node02, "custom_duration_seconds", Number(sc.duration_sec));
                }
                const wSeed02 = node02.widgets && node02.widgets.find(w => w && w.name === "compiler_seed");
                if (wSeed02 && st.global_seed_step !== "fixed") {
                    const baseS = Number(wSeed02.value) || 42;
                    ezSetNodeWidgetValue(node02, "compiler_seed", st.global_seed_step === "random" ? Math.floor(Math.random() * 1e9) : baseS + 1);
                }
            }

            // Configure [13] RefPack per card (respecting [14] BYPASS)
            if (node13 && !rpBypassed14) {
                const rpVal = String(sc.refpack_file || "Follow [13]").trim();
                if (sc.continuity_mode === "standalone" || rpVal.toLowerCase() === "none") {
                    ezSetNodeWidgetValue(node13, "h3_refpack_file", "None");
                } else if (rpVal && rpVal !== "Follow [13]") {
                    ezSetNodeWidgetValue(node13, "h3_refpack_file", rpVal);
                }
            }

            // Configure [01] Seamless Last-Frame handoff vs Hard Cut T2I
            if (node01) {
                if (sc.continuity_mode === "seamless_frame_and_refpack" && prevStagedInputName) {
                    const wMode01 = node01.widgets && node01.widgets.find(w => w && w.name === "generation_mode");
                    const opts01 = (wMode01 && wMode01.options && Array.isArray(wMode01.options.values)) ? wMode01.options.values : [];
                    const i2iOpt = opts01.find(v => /I2I|I2V/i.test(String(v))) || "I2I / I2V (From Source Image)";
                    ezSetNodeWidgetValue(node01, "generation_mode", i2iOpt);
                    const wSrc01 = node01.widgets && node01.widgets.find(w => w && w.name === "source_image");
                    if (wSrc01 && wSrc01.options && Array.isArray(wSrc01.options.values) && !wSrc01.options.values.includes(prevStagedInputName)) {
                        wSrc01.options.values.push(prevStagedInputName);
                    }
                    ezSetNodeWidgetValue(node01, "source_image", prevStagedInputName);
                } else if (sc.continuity_mode === "hard_cut_refpack_only" || sc.continuity_mode === "standalone") {
                    const wMode01 = node01.widgets && node01.widgets.find(w => w && w.name === "generation_mode");
                    const opts01 = (wMode01 && wMode01.options && Array.isArray(wMode01.options.values)) ? wMode01.options.values : [];
                    const t2iOpt = opts01.find(v => /^T2I/i.test(String(v))) || "T2I (Empty Canvas)";
                    ezSetNodeWidgetValue(node01, "generation_mode", t2iOpt);
                    ezSetNodeWidgetValue(node01, "source_image", "None");
                }
            }

            sc.status = "running";
            renderCards();
            setStatus(`⏳ Rendering ${sc.id.toUpperCase()} (${scIdx + 1}/${st.scenes.length}) — fresh Qwen3-VL + H3 context...`, "#fbbf24");

            const waitP = ezWaitForSingleComfyQueueCompletion(node08 ? node08.id : null);
            try {
                await app.queuePrompt(0, 1);
                const result = await waitP;
                const vOut = (result && result.vault) || {};
                const ckResp = await api.fetchApi("/ez_cinematrix/multi_prompt/record_checkpoint", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        project_id: st.project_id,
                        scene_id: sc.id,
                        scene_index: scIdx + 1,
                        prompt: sc.prompt,
                        video_path: vOut.video_path || "",
                        last_frame_path: vOut.last_frame_path || "",
                        refpack_file: sc.refpack_file || "Follow [13]",
                        continuity_mode: sc.continuity_mode || "seamless_frame_and_refpack",
                        duration_sec: sc.duration_sec || 10,
                    }),
                });
                let stagedNext = vOut.staged_input_name || "";
                if (ckResp && ckResp.ok) {
                    const ckData = await ckResp.json();
                    if (ckData && ckData.scene) {
                        sc.video_path = ckData.scene.video_path || sc.video_path;
                        sc.last_frame_path = ckData.scene.last_frame_path || sc.last_frame_path;
                        stagedNext = ckData.scene.staged_input_name || stagedNext;
                        sc.staged_input_name = stagedNext;
                    }
                }
                sc.status = "done";
                persistState(st);
                renderCards();
                return stagedNext;
            } finally {
                if (node02 && savedQueue02) {
                    const wQ = node02.widgets && node02.widgets.find(w => w && w.name === "multi_prompt_queue_json");
                    if (wQ) wQ.value = savedQueue02;
                }
            }
        };

        const runMasterStitch = async (st) => {
            setStatus("🎬 Stitching scenes into Master MP4 via FFmpeg...", "#38bdf8");
            try {
                const clipPaths = (st.scenes || [])
                    .filter(s => s && s.enabled !== false && s.video_path)
                    .map(s => s.video_path);
                const resp = await api.fetchApi("/ez_cinematrix/multi_prompt/stitch", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        project_id: st.project_id,
                        scene_video_paths: clipPaths.length > 0 ? clipPaths : null,
                        transition_mode: st.stitch_transition || "micro_audio_xfade",
                        crossfade_ms: 25,
                        bgm_audio_path: st.bgm_audio_path || "",
                    }),
                });
                const data = await resp.json();
                if (resp.ok && data.status === "ok") {
                    st.master_video_info = data;
                    persistState(st);
                    showMasterVideo(data);
                    setStatus(`✅ Master MP4 stitched: ${data.filename} (${data.clip_count} scenes, ${data.total_duration_sec}s)`, "#4ade80");
                } else {
                    setStatus(`⚠️ Stitch failed: ${(data && data.message) || "No completed clips yet"}`, "#f87171");
                }
            } catch (e) {
                setStatus(`⚠️ Stitch error: ${e.message || e}`, "#f87171");
            }
        };

        const renderCards = () => {
            const st = node._ezMpState || makeDefaultState();
            if (modeSel) modeSel.value = st.mode || "image_batch";
            if (pidInp) pidInp.value = st.project_id || "";
            if (vlmSel) vlmSel.value = st.vlm_compile_mode || "auto";
            if (seedSel) seedSel.value = st.global_seed_step || "increment";
            if (stitchSel) stitchSel.value = st.stitch_transition || "micro_audio_xfade";
            if (st.master_video_info) showMasterVideo(st.master_video_info);
            cardsBox.innerHTML = "";
            const rpChoices = EZ_MULTI_PROMPT_RUNNER_STATE.cachedRefpacks || ["Follow [13]", "None"];
            (st.scenes || []).forEach((sc, idx) => {
                sc.index = idx + 1;
                if (!sc.id) sc.id = `scene_${String(idx + 1).padStart(2, "0")}`;
                const card = document.createElement("div");
                const stColor = sc.status === "done" ? "#22c55e" : (sc.status === "running" ? "#f59e0b" : (sc.status === "error" ? "#ef4444" : "#334155"));
                card.style.cssText = `background:#0f172a;border:1px solid ${stColor};border-radius:5px;padding:5px;display:flex;flex-direction:column;gap:4px;opacity:${sc.enabled === false ? "0.52" : "1"};`;

                const topRow = document.createElement("div");
                topRow.style.cssText = "display:flex;align-items:center;gap:4px;flex-wrap:wrap;";
                const chk = document.createElement("input");
                chk.type = "checkbox";
                chk.checked = sc.enabled !== false;
                chk.onchange = () => { sc.enabled = chk.checked; persistState(st); renderCards(); };

                const numTag = document.createElement("span");
                numTag.textContent = `S${String(idx + 1).padStart(2, "0")}`;
                numTag.style.cssText = "background:#1e293b;color:#38bdf8;border:1px solid #38bdf8;border-radius:3px;padding:1px 4px;font-size:9px;font-weight:bold;";

                const rpSel = document.createElement("select");
                rpSel.style.cssText = "background:#06080f;color:#e2e8f0;border:1px solid #334155;border-radius:3px;padding:2px 4px;font-size:8.5px;max-width:125px;";
                const allRp = rpChoices.includes(sc.refpack_file) ? rpChoices : [...rpChoices, sc.refpack_file].filter(Boolean);
                allRp.forEach(rp => {
                    const o = document.createElement("option");
                    o.value = rp; o.textContent = rp;
                    if (rp === (sc.refpack_file || "Follow [13]")) o.selected = true;
                    rpSel.appendChild(o);
                });
                rpSel.onchange = () => { sc.refpack_file = rpSel.value; persistState(st); };

                const contSel = document.createElement("select");
                contSel.style.cssText = "background:#06080f;color:#cbd5e1;border:1px solid #334155;border-radius:3px;padding:2px 4px;font-size:8.5px;";
                const contOpts = [
                    ["start", ezTr("mp.cont_start", "Start")],
                    ["seamless_frame_and_refpack", ezTr("mp.cont_seamless", "🔗 Last Frame + RefPack")],
                    ["hard_cut_refpack_only", ezTr("mp.cont_hardcut", "✂️ Hard Cut · RefPack Only")],
                    ["standalone", ezTr("mp.cont_standalone", "Standalone")],
                ];
                contOpts.forEach(([val, lbl]) => {
                    const o = document.createElement("option");
                    o.value = val; o.textContent = lbl;
                    if (val === sc.continuity_mode) o.selected = true;
                    contSel.appendChild(o);
                });
                contSel.onchange = () => { sc.continuity_mode = contSel.value; persistState(st); };

                const durInp = document.createElement("input");
                durInp.type = "number";
                durInp.min = "2"; durInp.max = "180"; durInp.step = "1";
                durInp.value = String(sc.duration_sec || 10);
                durInp.title = "Duration (s)";
                durInp.style.cssText = "width:42px;background:#06080f;color:#fbbf24;border:1px solid #334155;border-radius:3px;padding:2px 3px;font-size:8.5px;text-align:center;";
                durInp.onchange = () => { sc.duration_sec = Math.max(2, Math.min(180, parseFloat(durInp.value) || 10)); persistState(st); };

                const ctrlWrap = document.createElement("div");
                ctrlWrap.style.cssText = "margin-left:auto;display:flex;gap:2px;align-items:center;";
                const mkMiniBtn = (txt, title, bg, fn) => {
                    const b = document.createElement("button");
                    b.type = "button"; b.textContent = txt; b.title = title;
                    b.style.cssText = `background:${bg};color:#e2e8f0;border:1px solid #334155;border-radius:3px;padding:1px 4px;font-size:8.5px;cursor:pointer;`;
                    b.onclick = fn;
                    return b;
                };
                ctrlWrap.appendChild(mkMiniBtn("↑", "Move Up", "#1e293b", () => {
                    if (idx > 0) { const t = st.scenes[idx - 1]; st.scenes[idx - 1] = sc; st.scenes[idx] = t; persistState(st); renderCards(); }
                }));
                ctrlWrap.appendChild(mkMiniBtn("↓", "Move Down", "#1e293b", () => {
                    if (idx < st.scenes.length - 1) { const t = st.scenes[idx + 1]; st.scenes[idx + 1] = sc; st.scenes[idx] = t; persistState(st); renderCards(); }
                }));
                ctrlWrap.appendChild(mkMiniBtn("⧉", "Duplicate", "#1e293b", () => {
                    const cp = Object.assign({}, sc, { id: `scene_${String(st.scenes.length + 1).padStart(2, "0")}`, status: "pending", video_path: "", last_frame_path: "" });
                    st.scenes.splice(idx + 1, 0, cp); persistState(st); renderCards();
                }));
                ctrlWrap.appendChild(mkMiniBtn(ezTr("mp.rerun_scene", "🔄"), "Re-run this scene", "#1e3a8a", async () => {
                    if (EZ_MULTI_PROMPT_RUNNER_STATE.running) return;
                    EZ_MULTI_PROMPT_RUNNER_STATE.running = true;
                    try {
                        const prevStage = idx > 0 ? (st.scenes[idx - 1].staged_input_name || "") : "";
                        await executeSingleVideoScenePass(st, idx, prevStage);
                        setStatus(`✅ Re-ran ${sc.id.toUpperCase()}! Click Stitch Master MP4 to update film.`, "#4ade80");
                    } catch (err) {
                        sc.status = "error"; renderCards();
                        setStatus(`⚠️ Re-run error: ${err.message || err}`, "#f87171");
                    } finally {
                        EZ_MULTI_PROMPT_RUNNER_STATE.running = false;
                    }
                }));
                ctrlWrap.appendChild(mkMiniBtn("✕", "Delete", "#450a0a", () => {
                    st.scenes.splice(idx, 1); persistState(st); renderCards();
                }));

                topRow.append(chk, numTag, rpSel, contSel, durInp, ctrlWrap);

                const ta = document.createElement("textarea");
                ta.rows = 2;
                ta.value = sc.prompt || "";
                ta.placeholder = "Describe this scene / prompt...";
                ta.style.cssText = "width:100%;box-sizing:border-box;background:#06080f;color:#f1f5f9;border:1px solid #1e293b;border-radius:4px;padding:4px 5px;font-family:monospace;font-size:10px;resize:vertical;";
                ta.oninput = () => { sc.prompt = ta.value; persistState(st); updateHeaderLocaleAndBadge(); };

                card.append(topRow, ta);
                cardsBox.appendChild(card);
            });
            updateHeaderLocaleAndBadge();
        };

        toggleBtn.onclick = () => {
            const open = bodyEl.style.display !== "none";
            bodyEl.style.display = open ? "none" : "flex";
            if (!open) {
                if (!EZ_MULTI_PROMPT_RUNNER_STATE.refpacksLoaded) {
                    ezFetchSequencerRefpacks().then(() => renderCards());
                }
                renderCards();
            }
            if (app.graph) app.graph.setDirtyCanvas(true, true);
        };

        modeSel.onchange = () => { node._ezMpState.mode = modeSel.value; persistState(node._ezMpState); updateHeaderLocaleAndBadge(); };
        pidInp.onchange = () => { node._ezMpState.project_id = pidInp.value.trim() || makeDefaultState().project_id; persistState(node._ezMpState); };
        if (vlmSel) vlmSel.onchange = () => { node._ezMpState.vlm_compile_mode = vlmSel.value || "auto"; persistState(node._ezMpState); updateHeaderLocaleAndBadge(); };
        seedSel.onchange = () => { node._ezMpState.global_seed_step = seedSel.value; persistState(node._ezMpState); };
        stitchSel.onchange = () => { node._ezMpState.stitch_transition = stitchSel.value; persistState(node._ezMpState); };

        addBtn.onclick = () => {
            const st = node._ezMpState || makeDefaultState();
            const nIdx = st.scenes.length + 1;
            st.scenes.push({
                id: `scene_${String(nIdx).padStart(2, "0")}`,
                index: nIdx,
                enabled: true,
                prompt: "",
                negative_override: "",
                refpack_file: "Follow [13]",
                refpack_role_filter: "ALL",
                continuity_mode: st.mode === "image_batch" ? "standalone" : (nIdx === 1 ? "start" : "seamless_frame_and_refpack"),
                duration_sec: 10,
                seed_offset: 0,
                status: "pending",
            });
            persistState(st);
            renderCards();
        };

        pasteBtn.onclick = () => {
            pasteDrawer.style.display = pasteDrawer.style.display === "none" ? "flex" : "none";
        };
        pasteCancel.onclick = () => { pasteDrawer.style.display = "none"; };
        pasteApply.onclick = () => {
            const st = node._ezMpState || makeDefaultState();
            const cards = ezSplitTextToSceneCardsLocal(pasteTa.value, st.mode, 10);
            if (cards.length > 0) {
                st.scenes = cards;
                persistState(st);
                pasteDrawer.style.display = "none";
                renderCards();
                setStatus(`✅ Loaded ${cards.length} scene cards from pasted text.`, "#4ade80");
            }
        };

        exportBtn.onclick = () => {
            const st = node._ezMpState || makeDefaultState();
            const blob = new Blob([JSON.stringify(st, null, 2)], { type: "application/json" });
            const a = document.createElement("a");
            a.href = URL.createObjectURL(blob);
            a.download = `${st.project_id || "ez_storyboard"}.json`;
            a.click();
            setTimeout(() => URL.revokeObjectURL(a.href), 1500);
        };

        importBtn.onclick = () => {
            const inp = document.createElement("input");
            inp.type = "file";
            inp.accept = ".json,.txt";
            inp.onchange = async () => {
                const f = inp.files && inp.files[0];
                if (!f) return;
                const txt = await f.text();
                const st = node._ezMpState || makeDefaultState();
                if (txt.trim().startsWith("{")) {
                    try {
                        const parsed = JSON.parse(txt);
                        if (Array.isArray(parsed.scenes)) {
                            node._ezMpState = Object.assign(makeDefaultState(), parsed);
                            persistState(node._ezMpState);
                            renderCards();
                            setStatus(`📂 Imported ${node._ezMpState.scenes.length} scenes from ${f.name}`, "#4ade80");
                            return;
                        }
                    } catch (e) {}
                }
                const cards = ezSplitTextToSceneCardsLocal(txt, st.mode, 10);
                if (cards.length > 0) {
                    st.scenes = cards;
                    persistState(st);
                    renderCards();
                    setStatus(`📂 Imported ${cards.length} scenes from ${f.name}`, "#4ade80");
                }
            };
            inp.click();
        };

        clearBtn.onclick = () => {
            const st = node._ezMpState || makeDefaultState();
            st.scenes = [];
            st.master_video_info = null;
            masterBox.style.display = "none";
            persistState(st);
            renderCards();
            setStatus("Cleared queue (normal single-prompt mode active).", "#94a3b8");
        };

        stopBtn.onclick = () => {
            EZ_MULTI_PROMPT_RUNNER_STATE.abortRequested = true;
            try { api.interrupt(); } catch (e) {}
            setStatus("⏹ Aborting sequence...", "#f87171");
        };

        stitchBtn.onclick = () => runMasterStitch(node._ezMpState || makeDefaultState());

        runBtn.onclick = async () => {
            const st = node._ezMpState || makeDefaultState();
            const enabledIdxList = (st.scenes || []).map((s, i) => ({ s, i })).filter(x => x.s && x.s.enabled !== false && String(x.s.prompt || "").trim());
            if (enabledIdxList.length === 0) {
                setStatus("⚠️ Add at least 1 scene prompt first.", "#fbbf24");
                return;
            }
            persistState(st);

            // Detect if [14] Switchboard is in Image-Only mode vs Video Active
            let videoEnabledInGraph = (st.mode === "video_movie");
            const node14 = ezFindSiblingNodeByBaseType(node, "EZCinematrixPipelineSwitchboard");
            if (node14 && Array.isArray(node14.widgets)) {
                const wVid = node14.widgets.find(w => w && w.name === "enable_minimax_video_05_08");
                if (wVid && wVid.value === false) videoEnabledInGraph = false;
            }

            if (!videoEnabledInGraph || st.mode === "image_batch") {
                // Zero-reload native internal batch inside EZ [02] -> EZ [04]
                const node02 = stripEzEditionSuffix(node.type) === "EZCinematrixQwenVLTimelineCompiler"
                    ? node : ezFindSiblingNodeByBaseType(node, "EZCinematrixQwenVLTimelineCompiler");
                if (node02) {
                    const imgPayload = Object.assign({}, st, { mode: "image_batch", force_active: true });
                    ezSetNodeWidgetValue(node02, "multi_prompt_queue_json", JSON.stringify(imgPayload));
                }
                setStatus(`🚀 Queuing ${enabledIdxList.length} prompts in Zero-Reload Image Batch ([02] ➔ [04])...`, "#38bdf8");
                try {
                    await app.queuePrompt(0, 1);
                } catch (err) {
                    setStatus(`⚠️ Queue error: ${err.message || err}`, "#f87171");
                }
                return;
            }

            // 1-Click Long-Film Sequential Video Runner (fresh context window per scene + checkpoint + FFmpeg Master Stitch)
            if (EZ_MULTI_PROMPT_RUNNER_STATE.running) return;
            EZ_MULTI_PROMPT_RUNNER_STATE.running = true;
            EZ_MULTI_PROMPT_RUNNER_STATE.abortRequested = false;
            runBtn.style.display = "none";
            stopBtn.style.display = "inline-block";
            let prevStagedInput = "";
            try {
                for (let k = 0; k < enabledIdxList.length; k++) {
                    if (EZ_MULTI_PROMPT_RUNNER_STATE.abortRequested) break;
                    const { i } = enabledIdxList[k];
                    prevStagedInput = await executeSingleVideoScenePass(st, i, prevStagedInput);
                }
                if (!EZ_MULTI_PROMPT_RUNNER_STATE.abortRequested) {
                    await runMasterStitch(st);
                } else {
                    setStatus("⏹ Sequence stopped. Completed scenes are saved on disk — click Stitch Master MP4 anytime.", "#fbbf24");
                }
            } catch (err) {
                setStatus(`⚠️ Sequence error: ${err.message || err}`, "#f87171");
            } finally {
                EZ_MULTI_PROMPT_RUNNER_STATE.running = false;
                EZ_MULTI_PROMPT_RUNNER_STATE.abortRequested = false;
                runBtn.style.display = "inline-block";
                stopBtn.style.display = "none";
            }
        };

        node._ezRefreshMultiPromptLocale = updateHeaderLocaleAndBadge;
        node._ezRefreshMultiPromptCards = renderCards;
    } else {
        node._ezMpState = loadStateFromWidget();
        if (typeof node._ezRefreshMultiPromptCards === "function") node._ezRefreshMultiPromptCards();
    }
    if (typeof node._ezRefreshMultiPromptLocale === "function") node._ezRefreshMultiPromptLocale();
}

function mountEzQwenNegativePromptToggleWidget(node, promptData = null) {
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
                const serW = node.widgets.filter(x => !(x.options && x.options.serialize === false));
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
                    : ezUi("neg.hint_img", "Image Negative for [04] (Krea 2 / Flux / MOSS + NAG). Still-image terms only, weight-free:");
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

function isDynamicEzAssetComboName(wName) {
    if (!wName || typeof wName !== "string") return false;
    return (
        wName === "unet_name" ||
        wName === "video_unet_fl2va" ||
        wName === "video_unet_ref2va" ||
        wName === "image_unet_name" ||
        wName === "clip_name" ||
        wName === "video_clip_name" ||
        wName === "vae_name" ||
        wName === "video_vae_name" ||
        wName === "audio_vae_name" ||
        wName === "vlm_model_name" ||
        wName === "source_image" ||
        wName === "h3_refpack_file" ||
        wName === "h3_refmod_file" ||
        wName === "active_recipe_name" ||
        wName === "local_audio_file" ||
        wName === "local_audio_folder" ||
        wName === "acestep_checkpoint" ||
        wName === "acestep_lora_name" ||
        wName === "upscale_model_name" ||
        wName === "rife_model" ||
        wName === "lead_sound_pack" ||
        wName.startsWith("slot") ||
        wName.includes("lora")
    );
}

function normalizeEzRestoredWidgetValue(val, w, spec) {
    if (val === undefined || val === null) return { valid: false, value: val };
    const choices = (w && w.options && Array.isArray(w.options.values)) ? w.options.values : (spec && spec.choices);
    if (Array.isArray(choices) && choices.length > 0) {
        if (choices.includes(val)) return { valid: true, value: val };
        if (typeof val === "string" && val.trim().length > 0) {
            const normVal = val.replace(/\\/g, "/").toLowerCase();
            const matchedOpt = choices.find(c => String(c).replace(/\\/g, "/").toLowerCase() === normVal);
            if (matchedOpt !== undefined) return { valid: true, value: matchedOpt };
            if (w && isDynamicEzAssetComboName(w.name)) {
                if (w.options && Array.isArray(w.options.values) && !w.options.values.includes(val)) {
                    w.options.values.push(val);
                }
                return { valid: true, value: val };
            }
        }
        return { valid: false, value: val };
    }
    const kind = spec ? spec.kind : "";
    if (kind === "INT" || kind === "FLOAT" || (w && (w.type === "number" || w._ezOrigType === "number"))) {
        const num = typeof val === "number" ? val : (typeof val === "string" && val.trim() !== "" ? Number(val) : NaN);
        if (!Number.isFinite(num)) return { valid: false, value: val };
        let clamped = num;
        if (spec && typeof spec.min === "number" && clamped < spec.min) clamped = spec.min;
        if (spec && typeof spec.max === "number" && clamped > spec.max) clamped = spec.max;
        if (kind === "INT") clamped = Math.round(clamped);
        return { valid: true, value: clamped };
    }
    if (kind === "BOOLEAN" || (w && (w.type === "toggle" || w._ezOrigType === "toggle"))) {
        if (typeof val === "boolean") return { valid: true, value: val };
        if (val === "true") return { valid: true, value: true };
        if (val === "false") return { valid: true, value: false };
        return { valid: false, value: val };
    }
    if (kind === "STRING" || (w && (w.type === "text" || w.type === "customtext" || w._ezOrigType === "text" || w._ezOrigType === "customtext"))) {
        if (typeof val === "string") return { valid: true, value: val };
        if (typeof val === "number" && Number.isFinite(val)) return { valid: true, value: String(val) };
        return { valid: false, value: val };
    }
    return { valid: true, value: val };
}

function isValueValidForEzWidget(val, w, spec) {
    return normalizeEzRestoredWidgetValue(val, w, spec).valid;
}

function resolveDefaultForEzWidget(w, spec, fallbackMap) {
    if (w && typeof w.name === "string") {
        if (w.name.startsWith("enable_")) return true;
        if (/^(style_lora_|video_lora_|image_style_lora_)\d+$/.test(w.name)) return "None";
    }
    if (spec && spec.defaultVal !== undefined) return spec.defaultVal;
    if (fallbackMap && w && fallbackMap[w.name] !== undefined) return fallbackMap[w.name];
    if (w && w.options && Array.isArray(w.options.values) && w.options.values.length > 0) return w.options.values[0];
    if (w && (w.type === "number" || w._ezOrigType === "number")) return 0;
    if (w && (w.type === "toggle" || w._ezOrigType === "toggle")) return false;
    return "";
}

function healAndSyncEzNodeWidgets(node, nodeData, savedInfo, resetToDefaults = false) {
    if (!node || !Array.isArray(node.widgets)) return;
    const specs = extractEzWidgetSpecs(nodeData || EZ_NODE_DATA_REGISTRY[node.type]);
    const initDefaults = node._ezInitialWidgetDefaults || {};
    const convertedInputNames = new Set(
        Array.isArray(node.inputs) ? node.inputs.map(inp => inp && inp.name).filter(Boolean) : []
    );

    // 1. Update combo options & numeric bounds on existing widgets, and inject any missing schema widgets in-place
    let createdAnyMissingWidget = false;
    for (const [specName, spec] of Object.entries(specs)) {
        if (!spec || !spec.isWidgetCapable) continue;
        let existingW = node.widgets.find(x => x && x.name === specName);
        if (existingW) {
            if (spec.kind === "COMBO" && Array.isArray(spec.choices)) {
                existingW.options = existingW.options || {};
                const curVal = existingW.value;
                const prevValues = Array.isArray(existingW.options.values) ? existingW.options.values : [];
                const nextChoices = [...spec.choices];
                if (specName === "source_image" || EZ_OMNI_IMAGE_SLOT_NAMES.includes(specName)) {
                    appendUniqueMediaValues(nextChoices, Array.from(EZ_LIVE_UPLOADED_IMAGES));
                } else if (specName === "slot5_reference_video") {
                    appendUniqueMediaValues(nextChoices, Array.from(EZ_LIVE_UPLOADED_VIDEOS));
                }
                if (isDynamicEzAssetComboName(specName)) {
                    for (const pv of prevValues) {
                        if (pv && typeof pv === "string" && !nextChoices.includes(pv)) {
                            nextChoices.push(pv);
                        }
                    }
                    if (curVal && typeof curVal === "string" && !nextChoices.includes(curVal)) {
                        nextChoices.push(curVal);
                    }
                }
                existingW.options.values = nextChoices;
            } else if ((spec.kind === "INT" || spec.kind === "FLOAT") && existingW.options) {
                if (typeof spec.min === "number") existingW.options.min = spec.min;
                if (typeof spec.max === "number") existingW.options.max = spec.max;
            }
            if (spec.defaultVal !== undefined && initDefaults[specName] === undefined) {
                initDefaults[specName] = spec.defaultVal;
            }
            styleEzSectionHeaderWidget(node, existingW);
        } else if (!convertedInputNames.has(specName) && typeof node.addWidget === "function") {
            const defVal = spec.defaultVal !== undefined ? spec.defaultVal : "";
            initDefaults[specName] = defVal;
            let newW = null;
            if (spec.kind === "COMBO" && Array.isArray(spec.choices)) {
                newW = node.addWidget("combo", specName, defVal, () => {}, { values: [...spec.choices] });
            } else if (spec.kind === "INT" || spec.kind === "FLOAT") {
                const numOpts = {
                    min: typeof spec.min === "number" ? spec.min : 0,
                    max: typeof spec.max === "number" ? spec.max : 999999,
                    step: typeof spec.step === "number" ? spec.step : (spec.kind === "INT" ? 10 : 0.1),
                    precision: spec.kind === "INT" ? 0 : 2
                };
                newW = node.addWidget("number", specName, Number(defVal) || 0, () => {}, numOpts);
            } else if (spec.kind === "BOOLEAN") {
                newW = node.addWidget("toggle", specName, Boolean(defVal), () => {}, {});
            } else if (spec.kind === "STRING") {
                newW = node.addWidget("text", specName, String(defVal || ""), () => {}, {});
            }
            if (newW) {
                styleEzSectionHeaderWidget(node, newW);
                createdAnyMissingWidget = true;
            }
        }
    }

    if (createdAnyMissingWidget) {
        const nonSerWidgets = node.widgets.filter(w => !isSerializableEzWidget(w));
        const stdWidgets = node.widgets.filter(isSerializableEzWidget);
        stdWidgets.sort((a, b) => {
            const oa = specs[a.name] ? specs[a.name].orderIndex : 9999;
            const ob = specs[b.name] ? specs[b.name].orderIndex : 9999;
            return oa - ob;
        });
        node.widgets = [...stdWidgets, ...nonSerWidgets];
    }

    const serWidgets = node.widgets.filter(isSerializableEzWidget);
    if (savedInfo && savedInfo.properties && savedInfo.properties._ez_widget_map && savedInfo.properties._ez_widget_map.style_target === "dark-fantasy") {
        savedInfo.properties._ez_widget_map.style_target = "dark-fantasy-real";
    }
    if (savedInfo && Array.isArray(savedInfo.widgets_values)) {
        for (let vi = 0; vi < savedInfo.widgets_values.length; vi++) {
            if (savedInfo.widgets_values[vi] === "dark-fantasy") savedInfo.widgets_values[vi] = "dark-fantasy-real";
        }
    }
    for (const w of serWidgets) {
        if (w && w.name === "style_target" && w.value === "dark-fantasy") w.value = "dark-fantasy-real";
    }
    const currentSchemaSig = serWidgets.map(w => w.name).join("|");
    const wMap = (savedInfo && savedInfo.properties && savedInfo.properties._ez_widget_map && typeof savedInfo.properties._ez_widget_map === "object")
        ? savedInfo.properties._ez_widget_map
        : null;
    let candidatePosVals = (savedInfo && Array.isArray(savedInfo.widgets_values)) ? savedInfo.widgets_values : null;
    if (candidatePosVals && candidatePosVals.length > serWidgets.length && savedInfo && savedInfo.properties && typeof savedInfo.properties._ez_schema_sig === "string") {
        const oldSigParts = savedInfo.properties._ez_schema_sig.split("|");
        if (oldSigParts.length === candidatePosVals.length && oldSigParts.includes("upload")) {
            const filteredVals = [];
            for (let oi = 0; oi < oldSigParts.length; oi++) {
                if (oldSigParts[oi] !== "upload") filteredVals.push(candidatePosVals[oi]);
            }
            if (filteredVals.length === serWidgets.length) {
                candidatePosVals = filteredVals;
            }
        }
    }
    const hasAlignedPositional = Boolean(candidatePosVals && candidatePosVals.length === serWidgets.length);
    let performedLegacyPositionalMigration = false;
    if (resetToDefaults) {
        for (const w of serWidgets) {
            w.value = resolveDefaultForEzWidget(w, specs[w.name], initDefaults);
        }
    } else if (hasAlignedPositional) {
        for (let wIdx = 0; wIdx < serWidgets.length; wIdx++) {
            const w = serWidgets[wIdx];
            const spec = specs[w.name];
            const posRes = normalizeEzRestoredWidgetValue(candidatePosVals[wIdx], w, spec);
            if (posRes.valid) {
                w.value = posRes.value;
            } else if (wMap && Object.prototype.hasOwnProperty.call(wMap, w.name)) {
                const mapRes = normalizeEzRestoredWidgetValue(wMap[w.name], w, spec);
                w.value = mapRes.valid ? mapRes.value : resolveDefaultForEzWidget(w, spec, initDefaults);
            } else {
                w.value = resolveDefaultForEzWidget(w, spec, initDefaults);
            }
        }
    } else if (wMap) {
        for (const w of serWidgets) {
            const spec = specs[w.name];
            if (Object.prototype.hasOwnProperty.call(wMap, w.name)) {
                const mapRes = normalizeEzRestoredWidgetValue(wMap[w.name], w, spec);
                w.value = mapRes.valid ? mapRes.value : resolveDefaultForEzWidget(w, spec, initDefaults);
            } else {
                w.value = resolveDefaultForEzWidget(w, spec, initDefaults);
            }
        }
    } else if (candidatePosVals && candidatePosVals.length !== serWidgets.length) {
        performedLegacyPositionalMigration = true;
        const oldVals = candidatePosVals;
        let vIdx = 0;
        const missingCount = serWidgets.length - oldVals.length;
        const newWidgetCountInNode = serWidgets.filter(sw => EZ_NEW_LORA4_AND_BYPASS_WIDGETS.has(sw.name)).length;
        const useStrictNewSet = missingCount > 0 && missingCount <= newWidgetCountInNode;
        for (let wIdx = 0; wIdx < serWidgets.length; wIdx++) {
            const w = serWidgets[wIdx];
            const spec = specs[w.name];
            while (vIdx < oldVals.length && oldVals[vIdx] === null && oldVals.length - vIdx > serWidgets.length - wIdx) {
                vIdx++;
            }
            const cand = vIdx < oldVals.length ? oldVals[vIdx] : undefined;
            const remWidgets = serWidgets.length - wIdx;
            const remVals = oldVals.length - vIdx;
            if (remWidgets > remVals && vIdx < oldVals.length) {
                const isInserted = useStrictNewSet
                    ? EZ_NEW_LORA4_AND_BYPASS_WIDGETS.has(w.name)
                    : EZ_INSERTED_WIDGET_NAMES.has(w.name);
                if (isInserted) {
                    w.value = resolveDefaultForEzWidget(w, spec, initDefaults);
                    continue;
                }
                const nextW = serWidgets[wIdx + 1];
                const nextSpec = nextW ? specs[nextW.name] : null;
                if (!isValueValidForEzWidget(cand, w, spec) && nextW && isValueValidForEzWidget(cand, nextW, nextSpec)) {
                    w.value = resolveDefaultForEzWidget(w, spec, initDefaults);
                    continue;
                }
            }
            const candRes = normalizeEzRestoredWidgetValue(cand, w, spec);
            if (candRes.valid) {
                w.value = candRes.value;
                vIdx++;
            } else {
                w.value = resolveDefaultForEzWidget(w, spec, initDefaults);
                if (remWidgets <= remVals) vIdx++;
            }
        }
    } else {
        for (const w of serWidgets) {
            const spec = specs[w.name];
            const curRes = normalizeEzRestoredWidgetValue(w.value, w, spec);
            w.value = curRes.valid ? curRes.value : resolveDefaultForEzWidget(w, spec, initDefaults);
        }
    }
    const byName = {};
    for (const w of serWidgets) {
        byName[w.name] = w;
        if (w && (w.name === "seed" || w.name === "random_seed" || w.name === "compiler_seed")) {
            if (w.options && typeof w.options === "object") {
                if (!w.options.max || w.options.max > 9007199254740991) w.options.max = 9007199254740991;
                w.options.step = 10;
                w.options.precision = 0;
            }
            const numSeed = Number(w.value);
            if (!Number.isFinite(numSeed) || numSeed > 9007199254740991 || numSeed < 0) {
                w.value = 860481191328700;
            } else {
                w.value = Math.round(numSeed);
            }
        } else if (w && (w.name === "i2i_denoise" || w.name === "handoff_percent" || w.name === "stage3_handoff_percent" || w.name === "skin_polish_opacity" || w.name === "skin_texture_strength")) {
            if (w.options && typeof w.options === "object") {
                w.options.step = 0.01;
                w.options.precision = 2;
                w.options.round = 0.01;
            }
        }
    }
    const baseNodeType = stripEzEditionSuffix(node.type);
        hideRawCustomNegativeWidget(node);
    }
    if (baseNodeType === "EZCinematrixVideoEngineAndLoraStack" && performedLegacyPositionalMigration) {
        for (let idx = 1; idx <= 12; idx++) {
            const wLora = byName[`video_lora_${idx}`];
            const wStr = byName[`lora_${idx}_video_strength`];
            const wVis = byName[`lora_${idx}_vis_strength`];
            const wAud = byName[`lora_${idx}_audio_strength`];
            const wClip = byName[`lora_${idx}_clip_strength`];
            const lName = String((wLora && wLora.value) || "").toLowerCase();
            const isAudioLora = /audio|voice|vocal|sound|sfx|music|speech|moan|moaw/.test(lName);
            const hasExplicitAudWeight = wAud && Math.abs(Number(wAud.value)) >= 0.01;
            if (wStr && wVis && !isAudioLora && !hasExplicitAudWeight && Math.abs(Number(wVis.value) - Number(wStr.value)) < 0.001 && Number(wStr.value) < 0.95) {
                wVis.value = 1.0;
            }
            if (wAud && !isAudioLora && Math.abs(Number(wAud.value) - 1.0) < 0.001) {
                wAud.value = 0.0;
            }
            if (wClip && Math.abs(Number(wClip.value) - Number(wStr ? wStr.value : 1.0)) < 0.001) {
                wClip.value = 0.0;
            }
        }
        if (byName.turbo_video_strength && Math.abs(Number(byName.turbo_video_strength.value) - 0.9) < 0.01) {
            byName.turbo_video_strength.value = 1.0;
        }
        if (byName.turbo_vis_strength && Math.abs(Number(byName.turbo_vis_strength.value) - 0.9) < 0.01) {
            byName.turbo_vis_strength.value = 1.0;
        }
        if (byName.turbo_audio_strength && Math.abs(Number(byName.turbo_audio_strength.value)) < 0.01) {
            byName.turbo_audio_strength.value = 1.0;
        }
        const wTurbo = byName.video_turbo_lora_LOCKED;
        if (wTurbo && String(wTurbo.value || "None") !== "None") {
            if (byName.shift_video && Math.abs(Number(byName.shift_video.value) - 11.0) < 0.01) byName.shift_video.value = 5.0;
            if (byName.shift_audio && Math.abs(Number(byName.shift_audio.value) - 4.0) < 0.01) byName.shift_audio.value = 3.0;
        }
    } else if (baseNodeType === "EZCinematrixSunoMusicVideoStudio") {
        if (byName.lyrics_or_prompt) {
            const curLyr = String(byName.lyrics_or_prompt.value || "").trim();
            if (/listen and make your own on suno/i.test(curLyr) || /^\$[0-9a-f]{1,8}$/i.test(curLyr)) {
                byName.lyrics_or_prompt.value = "";
            }
        }
        if (byName.song_style_tags && typeof byName.song_style_tags.value === "string" && byName.song_style_tags.value.includes("\\u")) {
            byName.song_style_tags.value = byName.song_style_tags.value.replace(/\\u([0-9a-fA-F]{4})/g, (_, h) => String.fromCharCode(parseInt(h, 16)));
        }
    }
    if (typeof node._ezOrderOmniSlotWidgets === "function") {
        node._ezOrderOmniSlotWidgets();
    }
    const syncedSer = node.widgets.filter(isSerializableEzWidget);
    node.properties = node.properties || {};
    const syncedMap = {};
    for (const sw of syncedSer) {
        if (sw && sw.name) syncedMap[sw.name] = sw.value;
    }
    node.properties._ez_widget_map = syncedMap;
    node.properties._ez_schema_sig = syncedSer.map(sw => sw.name).join("|");
    node.widgets_values = syncedSer.map(sw => sw.value);
}

async function syncAllEzNodesWidgetsWithSchema(resetDefaults = false) {
    if (!app || !app.graph || !Array.isArray(app.graph._nodes)) return;
    try {
        let freshDefs = null;
        if (api && typeof api.getNodeDefs === "function") {
            freshDefs = await api.getNodeDefs();
        } else if (api && typeof api.fetchApi === "function") {
            const resp = await api.fetchApi("/object_info");
            if (resp && resp.status === 200) freshDefs = await resp.json();
        }
        if (freshDefs && typeof freshDefs === "object") {
            for (const [k, defObj] of Object.entries(freshDefs)) {
                if (k.startsWith("EZ") || (defObj && String(defObj.category || "").startsWith("EZ_Cinematrix"))) {
                    EZ_NODE_DATA_REGISTRY[k] = defObj;
                }
            }
        }
    } catch (e) {
        console.warn("[EZ Schema Sync] Could not fetch live /object_info, using cached registry:", e);
    }
    for (const n of app.graph._nodes) {
        if (n && EZ_NODE_DATA_REGISTRY[n.type]) {
            const curMap = {};
            if (Array.isArray(n.widgets)) {
                for (const w of n.widgets) {
                    if (isSerializableEzWidget(w)) {
                        curMap[w.name] = w.value;
                    }
                }
            }
            const syntheticSaved = {
                properties: { _ez_widget_map: Object.assign({}, (n.properties && n.properties._ez_widget_map) || {}, curMap) },
                widgets_values: n.widgets_values
            };
            healAndSyncEzNodeWidgets(n, EZ_NODE_DATA_REGISTRY[n.type], syntheticSaved, resetDefaults);
            applyEzLocaleToNode(n);
            if (typeof n._ezRefreshOmniPreviews === "function") {
                n._ezRefreshOmniPreviews();
            }
            if (typeof n._ezRefreshNegDrawer === "function") {
                n._ezRefreshNegDrawer();
            }
        }
    }
    app.graph.setDirtyCanvas(true, true);
}

function buildEzContextMenuItems(targetNode = null) {
    const MENU_I18N = {
        EN: {
            flow: "🗺️ Show EZ Cinematrix Flowchart & Wiring Guide",
            wire: "⚡ Auto-Build & Wire Full EZ Cinematrix Pipeline (1-Click)",
            refpackRig: "📦 Auto-Wire Standalone RefPack Rig (VAE + Reference Loaders)",
            coverageRig: "🎥 Auto-Wire Scene Coverage & Camera Angles Rig ([05]➔[16]➔[06]➔[07]➔[08])",
            heal: "🔄 Sync & Self-Heal All EZ Widgets (Zero Recreate)",
            lang: `🌐 Language / Locale (${EZ_ACTIVE_LOCALE})`
        },
        SV: {
            flow: "🗺️ Visa EZ Cinematrix Flödesschema & Kopplingsguide",
            wire: "⚡ Auto-Skapa & Koppla hela EZ Cinematrix-flödet (1-Klick)",
            refpackRig: "📦 Auto-Koppla Fristående RefPack-Rigg (VAE + Referensladdare)",
            coverageRig: "🎥 Auto-Koppla Scen-Täckning & Kameravinklar-Rigg ([05]➔[16]➔[06]➔[07]➔[08])",
            heal: "🔄 Synka & Självläk Alla EZ-Widgets (Utan Recreate)",
            lang: `🌐 Språk / Locale (${EZ_ACTIVE_LOCALE})`
        },
        ZH: {
            flow: "🗺️ 显示 EZ Cinematrix 流程图与连线指南",
            wire: "⚡ 一键自动创建并连接完整 EZ Cinematrix 工作流",
            refpackRig: "📦 一键自动连接独立 RefPack 构建器组件 (VAE + 参考图加载器)",
            coverageRig: "🎥 一键自动连接多机位与换声工作流 ([05]➔[16]➔[06]➔[07]➔[08])",
            heal: "🔄 同步并自愈所有 EZ 节点组件 (免重建)",
            lang: `🌐 界面语言 / Locale (${EZ_ACTIVE_LOCALE})`
        },
        JA: {
            flow: "🗺️ EZ Cinematrix 配線ガイド & フローチャートを表示",
            wire: "⚡ EZ Cinematrix 全ノードをワンクリック自動構築・配線",
            refpackRig: "📦 RefPack 単体ミニリグを自動配線 (VAE + 参照画像ローダー)",
            coverageRig: "🎥 シーンカバレッジ & アングル [16] リグを自動配線 ([05]➔[16]➔[06]➔[07]➔[08])",
            heal: "🔄 全EZウィジェットを同期・自己修復 (再作成不要)",
            lang: `🌐 言語設定 / Locale (${EZ_ACTIVE_LOCALE})`
        },
        ES: {
            flow: "🗺️ Mostrar Guía de Conexión EZ Cinematrix",
            wire: "⚡ Auto-Crear y Conectar Flujo EZ Cinematrix (1-Clic)",
            refpackRig: "📦 Auto-Conectar Rig RefPack Independiente (VAE + Cargadores)",
            coverageRig: "🎥 Auto-Conectar Rig de Cobertura y Ángulos [16] ([05]➔[16]➔[06]➔[07]➔[08])",
            heal: "🔄 Sincronizar y Auto-Reparar Widgets EZ",
            lang: `🌐 Idioma / Locale (${EZ_ACTIVE_LOCALE})`
        },
        DE: {
            flow: "🗺️ EZ Cinematrix Ablaufplan & Guide anzeigen",
            wire: "⚡ EZ Cinematrix Pipeline automatisch erstellen (1-Klick)",
            refpackRig: "📦 Eigenständiges RefPack-Rig automatisch verkabeln (VAE + Loader)",
            coverageRig: "🎥 Szenen-Coverage & Kamerawinkel-Rig [16] automatisch verkabeln ([05]➔[16]➔[06]➔[07]➔[08])",
            heal: "🔄 Alle EZ-Widgets synchronisieren & reparieren",
            lang: `🌐 Sprache / Locale (${EZ_ACTIVE_LOCALE})`
        },
        FR: {
            flow: "🗺️ Afficher le Schéma de Câblage EZ Cinematrix",
            wire: "⚡ Auto-Créer & Câbler tout le flux EZ Cinematrix (1-Clic)",
            refpackRig: "📦 Auto-Câbler le Rig RefPack Autonome (VAE + Chargeurs)",
            coverageRig: "🎥 Auto-Câbler le Rig Couverture & Angles [16] ([05]➔[16]➔[06]➔[07]➔[08])",
            heal: "🔄 Synchroniser & Réparer tous les Widgets EZ",
            lang: `🌐 Langue / Locale (${EZ_ACTIVE_LOCALE})`
        }
    };
    const capturedNode = isEzGraphNodeLike(targetNode) ? targetNode : null;
    const mLoc = MENU_I18N[EZ_ACTIVE_LOCALE] || MENU_I18N.EN;
    const activeGraph = (capturedNode && capturedNode.graph) || (app && app.canvas && app.canvas.graph) || (app && app.graph);
    const clickedEdition = capturedNode ? detectEzNodeEdition(capturedNode) : detectDefaultInstalledEzEdition(activeGraph);
    const editionTag = clickedEdition === "FREEMIUM" ? " [Freemium v1.5]" : " [PRO v3.10]";
    const capturedBase = capturedNode ? stripEzEditionSuffix(getEzNodeRawType(capturedNode)) : "";
    const isRefPackNode = Boolean(capturedBase === "EZCinematrixRefPackBuilder");
    const isCoverageNode = Boolean(capturedBase === "EZCinematrixSceneCoverageAndAngles");
    const items = [
        { _ezMenuTag: "ez_cinematrix_menu", content: mLoc.flow, callback: () => showEzFlowchartModal() },
        { _ezMenuTag: "ez_cinematrix_menu", content: `${mLoc.wire}${editionTag}`, callback: () => autoBuildAndWireCinematrixSuite(capturedNode) }
    ];
    if (isRefPackNode) {
        items.push({
            _ezMenuTag: "ez_cinematrix_menu",
            content: mLoc.refpackRig,
            callback: () => autoBuildStandaloneRefPackRig(capturedNode)
        });
    }
    if (isCoverageNode) {
        items.push({
            _ezMenuTag: "ez_cinematrix_menu",
            content: mLoc.coverageRig,
            callback: () => autoBuildSceneCoverageRig(capturedNode)
        });
    }
    if (capturedNode && typeof capturedNode._ezGetExtraContextMenuItems === "function") {
        try {
            const extraItems = capturedNode._ezGetExtraContextMenuItems(EZ_ACTIVE_LOCALE);
            if (Array.isArray(extraItems)) {
                for (const ex of extraItems) {
                    if (ex && typeof ex.content === "string" && typeof ex.callback === "function") {
                        items.push({ _ezMenuTag: "ez_cinematrix_menu", content: ex.content, callback: ex.callback });
                    }
                }
            }
        } catch (e) {}
    }
    items.push(
        { _ezMenuTag: "ez_cinematrix_menu", content: mLoc.heal, callback: () => syncAllEzNodesWidgetsWithSchema(false) },
        {
            _ezMenuTag: "ez_cinematrix_menu",
            content: mLoc.lang,
            submenu: {
                options: EZ_SUPPORTED_LOCALES.map(loc => ({
                    content: `${loc === EZ_ACTIVE_LOCALE ? "✓ " : ""}${EZ_LOCALE_LABELS[loc] || loc}`,
                    callback: () => setEzActiveLocale(loc)
                }))
            }
        },
        {
            _ezMenuTag: "ez_cinematrix_menu",
            content: EZ_PITCH_SAFE_MODE
                ? ezUi("pitch.menu_on", "🎬 Pitch-Safe Screen UI: ON (Hide Adult Presets)")
                : ezUi("pitch.menu_off", "🎬 Pitch-Safe Screen UI: OFF (Full Studio)"),
            callback: () => setEzPitchSafeMode(!EZ_PITCH_SAFE_MODE)
        }
    );
    return items;
}

function appendEzContextMenuOptions(options, targetNode = null) {
    if (!Array.isArray(options)) return;
    for (let i = options.length - 1; i >= 0; i--) {
        if (options[i] === undefined) options.splice(i, 1);
    }
    const alreadyAdded = options.some(
        o => o && (o._ezMenuTag === "ez_cinematrix_menu" || (typeof o.content === "string" && o.content.includes("EZ Cinematrix") && o.content.includes("🗺️")))
    );
    if (!alreadyAdded) {
        options.push(null, ...buildEzContextMenuItems(targetNode));
    }
}

let _ezLastCanvasExtraMenuTs = 0;

function installEzCanvasContextMenuHook() {
    const lg = getEzLiteGraph();
    const canvasProto = (app && app.canvas && Object.getPrototypeOf(app.canvas))
        || (lg && lg.LGraphCanvas && lg.LGraphCanvas.prototype)
        || null;
    if (!canvasProto || canvasProto._ezCanvasMenuHooked) return;
    canvasProto._ezCanvasMenuHooked = true;
    const origGetCanvasMenu = canvasProto.getCanvasMenuOptions;
    if (typeof origGetCanvasMenu === "function") {
        canvasProto.getCanvasMenuOptions = function () {
            const opts = origGetCanvasMenu.apply(this, arguments);
            if (Array.isArray(opts)) {
                _ezLastCanvasExtraMenuTs = Date.now();
                appendEzContextMenuOptions(opts, null);
            }
            return opts;
        };
    }
}

const EZ_SUITE_UPDATE_STATE = {
    checked: false,
    update_available: false,
    edition: "",
    installed_version: "",
    latest_version: "",
    download_url: "https://nordicquantumlabs.com/#editions",
    release_notes_summary: "",
    entitled: true
};

const EZ_UPDATE_BADGE_LABELS = {
    EN: "⬆ UPDATE AVAILABLE",
    SV: "⬆ UPPDATERING FINNS",
    DE: "⬆ UPDATE VERFÜGBAR",
    FR: "⬆ MISE À JOUR DISPO",
    ES: "⬆ ACTUALIZACIÓN DISP.",
    JA: "⬆ 更新あり",
    ZH: "⬆ 有可用更新"
};

function getEzUpdateBadgeLabel() {
    const baseLbl = EZ_UPDATE_BADGE_LABELS[EZ_ACTIVE_LOCALE] || EZ_UPDATE_BADGE_LABELS.EN;
    const ver = String(EZ_SUITE_UPDATE_STATE.latest_version || "").trim();
    return ver ? `${baseLbl} v${ver}` : baseLbl;
}

function openEzSuiteUpdateBanner() {
    if (typeof document === "undefined" || !EZ_SUITE_UPDATE_STATE.update_available) return;
    const existing = document.getElementById("ez-cinematrix-update-banner");
    if (existing) existing.remove();

    const banner = document.createElement("dialog");
    banner.id = "ez-cinematrix-update-banner";
    banner.setAttribute("aria-label", "EZ Cinematrix Update Available");
    Object.assign(banner.style, {
        position: "fixed",
        top: "20px",
        right: "20px",
        left: "auto",
        margin: "0",
        zIndex: "99999",
        maxWidth: "410px",
        background: "linear-gradient(145deg, #0f172a 0%, #1e1b4b 100%)",
        color: "#f8fafc",
        border: "1.5px solid #fbbf24",
        borderRadius: "10px",
        padding: "14px 16px",
        boxShadow: "0 18px 40px rgba(0, 0, 0, 0.65)",
        fontFamily: "system-ui, -apple-system, sans-serif",
        fontSize: "12.5px"
    });

    const titleRow = document.createElement("div");
    Object.assign(titleRow.style, {
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
        gap: "10px",
        marginBottom: "8px"
    });
    const titleEl = document.createElement("strong");
    titleEl.style.color = "#fbbf24";
    titleEl.style.fontSize = "13px";
    titleEl.textContent = `${getEzUpdateBadgeLabel()} (${EZ_SUITE_UPDATE_STATE.edition || "SUITE"})`;

    const closeBtn = document.createElement("button");
    closeBtn.type = "button";
    closeBtn.setAttribute("aria-label", "Close update notification");
    closeBtn.textContent = "✕";
    Object.assign(closeBtn.style, {
        background: "transparent",
        border: "1px solid #475569",
        color: "#cbd5e1",
        borderRadius: "5px",
        cursor: "pointer",
        padding: "2px 7px",
        fontSize: "11px"
    });
    closeBtn.addEventListener("click", () => banner.remove());
    titleRow.appendChild(titleEl);
    titleRow.appendChild(closeBtn);

    const bodyEl = document.createElement("div");
    bodyEl.style.color = "#e2e8f0";
    bodyEl.style.lineHeight = "1.45";
    bodyEl.style.marginBottom = "10px";
    const instV = EZ_SUITE_UPDATE_STATE.installed_version ? `v${EZ_SUITE_UPDATE_STATE.installed_version}` : "current";
    const latV = EZ_SUITE_UPDATE_STATE.latest_version ? `v${EZ_SUITE_UPDATE_STATE.latest_version}` : "latest";
    const extraNote = EZ_SUITE_UPDATE_STATE.release_notes_summary
        ? ` — ${EZ_SUITE_UPDATE_STATE.release_notes_summary}`
        : "";
    bodyEl.textContent = `EZ Cinematrix (${instV} ➔ ${latV})${extraNote}`;

    const actionsRow = document.createElement("div");
    Object.assign(actionsRow.style, {
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
        gap: "8px"
    });
    const dlLink = document.createElement("a");
    dlLink.href = EZ_SUITE_UPDATE_STATE.download_url || "https://nordicquantumlabs.com/#editions";
    dlLink.target = "_blank";
    dlLink.rel = "noopener noreferrer";
    dlLink.textContent = EZ_ACTIVE_LOCALE === "SV" ? "⬇ Hämta ny version" : "⬇ Download Latest Release";
    Object.assign(dlLink.style, {
        display: "inline-block",
        background: "#fbbf24",
        color: "#0f172a",
        fontWeight: "700",
        textDecoration: "none",
        padding: "6px 12px",
        borderRadius: "6px",
        fontSize: "12px"
    });
    const optHint = document.createElement("span");
    optHint.style.color = "#94a3b8";
    optHint.style.fontSize = "10.5px";
    optHint.textContent = "Opt-out: EZ_DISABLE_UPDATE_CHECK=1";

    actionsRow.appendChild(dlLink);
    actionsRow.appendChild(optHint);
    banner.appendChild(titleRow);
    banner.appendChild(bodyEl);
    banner.appendChild(actionsRow);
    document.body.appendChild(banner);
    banner.open = true;
}

async function fetchEzSuiteUpdateStatus() {
    try {
        const resp = await api.fetchApi("/ez_cinematrix/update_status");
        if (!resp || !resp.ok) return;
        const data = await resp.json();
        if (!data || typeof data !== "object") return;
        EZ_SUITE_UPDATE_STATE.checked = true;
        EZ_SUITE_UPDATE_STATE.update_available = Boolean(data.update_available);
        EZ_SUITE_UPDATE_STATE.edition = String(data.edition || "");
        EZ_SUITE_UPDATE_STATE.installed_version = String(data.installed_version || "");
        EZ_SUITE_UPDATE_STATE.latest_version = String(data.latest_version || "");
        EZ_SUITE_UPDATE_STATE.download_url = String(data.download_url || "https://nordicquantumlabs.com/#editions");
        EZ_SUITE_UPDATE_STATE.release_notes_summary = String(data.release_notes_summary || "");
        EZ_SUITE_UPDATE_STATE.entitled = data.entitled !== false;
        if (EZ_SUITE_UPDATE_STATE.update_available && app && app.graph && typeof app.graph.setDirtyCanvas === "function") {
            app.graph.setDirtyCanvas(true, true);
        }
    } catch (_err) {
        // Silent offline / opt-out resilience
    }
}

app.registerExtension({
    name: "EZStudio.CinematrixCore.Theme",
    async setup() {
        if (app && typeof app.loadGraphData === "function" && !app._ezLoadGraphWrapped) {
            app._ezLoadGraphWrapped = true;
            const origLoadGraphData = app.loadGraphData.bind(app);
            app.loadGraphData = function () {
                _ezGraphRestoreDepth++;
                _ezGraphRestoreUntilTs = Math.max(_ezGraphRestoreUntilTs, Date.now() + 1400);
                try {
                    const out = origLoadGraphData.apply(this, arguments);
                    if (out && typeof out.then === "function") {
                        return out.finally(() => {
                            _ezGraphRestoreDepth = Math.max(0, _ezGraphRestoreDepth - 1);
                            _ezGraphRestoreUntilTs = Math.max(_ezGraphRestoreUntilTs, Date.now() + 650);
                        });
                    }
                    _ezGraphRestoreDepth = Math.max(0, _ezGraphRestoreDepth - 1);
                    _ezGraphRestoreUntilTs = Math.max(_ezGraphRestoreUntilTs, Date.now() + 650);
                    return out;
                } catch (err) {
                    _ezGraphRestoreDepth = Math.max(0, _ezGraphRestoreDepth - 1);
                    throw err;
                }
            };
        }
        hydrateEzProjectLocalesFromBackend();
        fetchEzSuiteUpdateStatus();
        installEzGlobalMediaSyncAndThumbnailMenu();
        installEzCanvasContextMenuHook();
        api.addEventListener("ez_cinematrix_live_preview", (ev) => {
            const d = ev && ev.detail;
            if (!d || !app.graph) return;
            const gNodes = getEzGraphNodesList(app.graph);
            const n = gNodes.find(x => stripEzEditionSuffix(getEzNodeRawType(x)) === "EZCinematrixJointAVTemporalSampler")
                || gNodes.find(x => /joint_av|temporal_sampler|minipyav|video.*sampler/i.test(getEzNodeRawType(x)));
            if (n) mountEzLiveStreamWidget(n, d);
        });
        api.addEventListener("ez_cinematrix_vault_ready", (ev) => {
            const d = ev && ev.detail;
            if (!d || !app.graph) return;
            const gNodes = getEzGraphNodesList(app.graph);
            const n = gNodes.find(x => stripEzEditionSuffix(getEzNodeRawType(x)) === "EZCinematrixCinemaVaultPostAndCombine")
                || gNodes.find(x => /vault|combine/i.test(getEzNodeRawType(x)));
            if (n) mountEzVaultArchiveHudWidget(n, d);
        });
        api.addEventListener("ez_cinematrix_krea2_ready", (ev) => {
            const d = ev && ev.detail;
            if (!d || !app.graph) return;
            const gNodes = getEzGraphNodesList(app.graph);
            const n = gNodes.find(x => stripEzEditionSuffix(getEzNodeRawType(x)) === "EZCinematrixKrea2ThreeStageSampler")
                || gNodes.find(x => /krea2|three_stage/i.test(getEzNodeRawType(x)));
            if (n) mountEzKrea2PreviewWidget(n, d);
        });
    },
    getCanvasMenuItems() {
        if (_ezLastCanvasExtraMenuTs && (Date.now() - _ezLastCanvasExtraMenuTs) < 80) {
            return [];
        }
        return [null, ...buildEzContextMenuItems(null)];
    },
    getNodeMenuItems(node) {
        if (!node) return [];
        const rawT = getEzNodeRawType(node);
        const catT = String(node.category || (node.constructor && node.constructor.category) || "");
        if (!rawT.startsWith("EZ") && !catT.startsWith("EZ_Cinematrix")) return [];
        if (node._ezLastExtraMenuTs && (Date.now() - node._ezLastExtraMenuTs) < 80) {
            return [];
        }
        return [null, ...buildEzContextMenuItems(node)];
    },
    async beforeRegisterNodeDef(nodeType, nodeData) {
        const typeName = String((nodeData && nodeData.name) || "");
        const baseTypeName = stripEzEditionSuffix(typeName);
        const category = String((nodeData && nodeData.category) || "");
        if (!typeName.startsWith("EZ") && !category.startsWith("EZ_Cinematrix")) {
            return;
        }
        EZ_NODE_DATA_REGISTRY[typeName] = nodeData;
        EZ_NODE_CTORS[typeName] = nodeType;

        const protoExtraMenu = nodeType.prototype.getExtraMenuOptions;
        nodeType.prototype.getExtraMenuOptions = function (canvas, options) {
            let ret;
            try {
                if (Array.isArray(this.imgs) && this.imgs.length > 0 && (this.imageIndex == null || this.imageIndex >= this.imgs.length)) {
                    this.imageIndex = 0;
                }
                if (typeof protoExtraMenu === "function") {
                    ret = protoExtraMenu.apply(this, arguments);
                }
            } catch (e) {}
            if (this && typeof this === "object") {
                this._ezLastExtraMenuTs = Date.now();
            }
            appendEzContextMenuOptions(options, this);
            return ret;
        };

        const origOnNodeCreated = nodeType.prototype.onNodeCreated;
        nodeType.prototype.onNodeCreated = function () {
            this._ezOnNodeCreatedRan = true;
            const res = origOnNodeCreated ? origOnNodeCreated.apply(this, arguments) : undefined;
            const pal = this._ezCustomPalette || resolveEzPalette(typeName);
            this.color = pal.color;
            this.bgcolor = pal.bgcolor;
            this.boxcolor = pal.boxcolor;
            const lgRef = getEzLiteGraph();
            this.shape = (lgRef && lgRef.ROUND_SHAPE !== undefined) ? lgRef.ROUND_SHAPE : 2;
            this._ezInitialWidgetDefaults = {};
            if (Array.isArray(this.widgets)) {
                for (const w of this.widgets) {
                    if (w && w.name) this._ezInitialWidgetDefaults[w.name] = w.value;
                }
            }
            const selfNode = this;
            if (baseTypeName === "EZCinematrixSceneCoverageAndAngles" && typeof this.addWidget === "function" && !this._ezCoverageAutoWireBtn) {
                const covBtn = this.addWidget(
                    "button",
                    "⚡ Auto-Wire Scene Coverage Rig ([05]➔[16]➔[06]➔[07]➔[08])",
                    null,
                    () => autoBuildSceneCoverageRig(selfNode),
                    { serialize: false }
                );
                if (covBtn) covBtn.serialize = false;
                this._ezCoverageAutoWireBtn = covBtn || true;
            }
            if (baseTypeName === "EZCinematrixRefPackBuilder" && typeof this.addWidget === "function" && !this._ezRefPackAutoWireBtn) {
                const rpBtn = this.addWidget(
                    "button",
                    "📦 Auto-Wire Standalone RefPack Rig",
                    null,
                    () => autoBuildStandaloneRefPackRig(selfNode),
                    { serialize: false }
                );
                if (rpBtn) rpBtn.serialize = false;
                this._ezRefPackAutoWireBtn = rpBtn || true;
                if (!this._ezRefPackConnHooked) {
                    this._ezRefPackConnHooked = true;
                    const origRpConn = this.onConnectionsChange;
                    this.onConnectionsChange = function (connType, slotIdx, isConnected, linkInfo, ioSlot) {
                        const rConn = origRpConn ? origRpConn.apply(this, arguments) : undefined;
                        if (isConnected && Number(connType) === 1) {
                            const slotName = (ioSlot && ioSlot.name) || (Array.isArray(selfNode.inputs) && selfNode.inputs[slotIdx] && selfNode.inputs[slotIdx].name) || "";
                            if (["character_1", "character_2", "character_3", "outfit", "location", "item", "style", "voice_audio"].includes(String(slotName))) {
                                const graphRef = selfNode.graph || (app && app.graph);
                                let isDownstreamSamplerWire = false;
                                if (graphRef && linkInfo && linkInfo.origin_id != null && typeof graphRef.getNodeById === "function") {
                                    const origNode = graphRef.getNodeById(linkInfo.origin_id);
                                    const origBase = origNode ? stripEzEditionSuffix(getEzNodeRawType(origNode)) : "";
                                    if (origBase === "EZCinematrixKrea2ThreeStageSampler" || origBase === "EZCinematrixJointAVTemporalSampler") {
                                        isDownstreamSamplerWire = true;
                                    }
                                }
                                if (!isDownstreamSamplerWire && !isEzGraphRestoring(selfNode)) {
                                    syncEz13RefPackFileFromEz15(selfNode);
                                }
                            }
                        }
                        return rConn;
                    };
                }
            }
            setTimeout(() => {
                if (baseTypeName === "EZCinematrixCivitaiController") {
                    mountEzCivitaiControllerWidget(selfNode);
                }
                if (baseTypeName === "EZCinematrixStudioNoteAndGuide") {
                    mountEzStudioNoteWidget(selfNode);
                }
                if (baseTypeName === "EZCinematrixPipelineSwitchboard" || baseTypeName === "EZ_14_Cinematrix_Pipeline_Switchboard") {
                    mountEzPipelineSwitchboardWidget(selfNode);
                }
                if (baseTypeName === "EZCinematrixOmniReferenceLoader" || baseTypeName === "EZ_13_Cinematrix_Omni_Reference_Loader") {
                    mountEzOmniReferencePreviewStrip(selfNode);
                }
                if (baseTypeName === "EZCinematrixCanvasIngest") {
                    mountEzCanvasIngestPreviewCard(selfNode);
                }
                if (!selfNode._ezHasConfigured) {
                    healAndSyncEzNodeWidgets(selfNode, nodeData, null, false);
                }
                if (baseTypeName === "EZCinematrixQwenVLTimelineCompiler") {
                    mountEzQwenNegativePromptToggleWidget(selfNode, null);
                    mountEzMultiPromptSequencerWidget(selfNode, "image_batch");
                }
                    mountEzMultiPromptSequencerWidget(selfNode, "video_movie");
                }
                applyEzLocaleToNode(selfNode);
                if (typeof selfNode._ezRefreshOmniPreviews === "function") {
                    selfNode._ezRefreshOmniPreviews();
                }
                if (typeof selfNode._ezRefreshCanvasIngestPreview === "function") {
                    selfNode._ezRefreshCanvasIngestPreview();
                }
                if (Array.isArray(selfNode.widgets)) {
                    for (const w of selfNode.widgets) {
                        styleEzSectionHeaderWidget(selfNode, w);
                    }
                    const wFps = selfNode.widgets.find(w => w.name === "frame_rate");
                    const wCustomFps = selfNode.widgets.find(w => w.name === "custom_frame_rate");
                    if (wFps && wCustomFps && !wFps._ezBound) {
                        wFps._ezBound = true;
                        const origFpsCb = wFps.callback;
                        wFps.callback = function (val) {
                            const m = String(val || "").match(/^\s*([0-9]+(?:\.[0-9]+)?)/);
                            if (m && !/custom/i.test(String(val))) {
                                wCustomFps.value = parseFloat(m[1]);
                            }
                            if (origFpsCb) origFpsCb.apply(this, arguments);
                        };
                        const origCustFpsCb = wCustomFps.callback;
                        wCustomFps.callback = function (val) {
                            if (wFps.options && Array.isArray(wFps.options.values)) {
                                const custOpt = wFps.options.values.find(v => /custom/i.test(String(v)));
                                if (custOpt) wFps.value = custOpt;
                            }
                            if (origCustFpsCb) origCustFpsCb.apply(this, arguments);
                        };
                    }
                    const wQual = selfNode.widgets.find(w => w.name === "quality");
                    const wCustomQual = selfNode.widgets.find(w => w.name === "custom_quality_crf");
                    if (wQual && wCustomQual && !wQual._ezBound) {
                        wQual._ezBound = true;
                        const origQualCb = wQual.callback;
                        wQual.callback = function (val) {
                            const m = String(val || "").match(/CRF\s*([0-9]+)/i);
                            if (m && !/custom/i.test(String(val))) {
                                wCustomQual.value = parseInt(m[1], 10);
                            }
                            if (origQualCb) origQualCb.apply(this, arguments);
                        };
                        const origCustQualCb = wCustomQual.callback;
                        wCustomQual.callback = function (val) {
                            if (wQual.options && Array.isArray(wQual.options.values)) {
                                const custOpt = wQual.options.values.find(v => /custom/i.test(String(v)));
                                if (custOpt) wQual.value = custOpt;
                            }
                            if (origCustQualCb) origCustQualCb.apply(this, arguments);
                        };
                    }
                    const wMasterDur = selfNode.widgets.find(w => w.name === "master_duration");
                    const wDurSec = selfNode.widgets.find(w => w.name === "duration_seconds" || w.name === "custom_duration_seconds");
                    if (wMasterDur && !wMasterDur._ezDurBound) {
                        wMasterDur._ezDurBound = true;
                        const syncTimelineToDirector = (durLabel, numSec) => {
                            if (!app.graph || !Array.isArray(app.graph._nodes)) return;
                            const myEdition = detectEzNodeEdition(selfNode);
                            const dirNode = app.graph._nodes.find(n => n && stripEzEditionSuffix(n.type) === "EZCinematrixVideoDirectorAndGuide" && detectEzNodeEdition(n) === myEdition);
                            if (dirNode && Array.isArray(dirNode.widgets)) {
                                const dDrop = dirNode.widgets.find(w => w.name === "master_duration");
                                const dSec = dirNode.widgets.find(w => w.name === "duration_seconds");
                                if (dDrop && durLabel) dDrop.value = durLabel;
                                if (dSec && typeof numSec === "number" && numSec > 0) dSec.value = numSec;
                            }
                            const sunoNode = app.graph._nodes.find(n => n && stripEzEditionSuffix(n.type) === "EZCinematrixSunoMusicVideoStudio" && detectEzNodeEdition(n) === myEdition);
                            if (sunoNode && Array.isArray(sunoNode.widgets) && typeof numSec === "number" && numSec > 0) {
                                const sMode = sunoNode.widgets.find(w => w.name === "duration_sync_mode");
                                const sSec = sunoNode.widgets.find(w => w.name === "custom_duration_sec");
                                if (sSec && (!sMode || String(sMode.value || "").startsWith("Sync Audio Slice"))) {
                                    sSec.value = numSec;
                                }
                            }
                            app.graph.setDirtyCanvas(true, true);
                        };
                        const origMdCb = wMasterDur.callback;
                        wMasterDur.callback = function (val) {
                            const m = String(val || "").match(/([0-9]+(?:\.[0-9]+)?)/);
                            const parsedSec = m ? parseFloat(m[1]) : 0;
                            if (wDurSec && wDurSec.name === "duration_seconds" && parsedSec > 0 && !/custom/i.test(String(val))) {
                                wDurSec.value = parsedSec;
                            }
                            if (baseTypeName === "EZCinematrixQwenVLTimelineCompiler") {
                                syncTimelineToDirector(val, parsedSec || (wDurSec ? parseFloat(wDurSec.value) : 20.0));
                            }
                            if (origMdCb) origMdCb.apply(this, arguments);
                        };
                        if (wDurSec && !wDurSec._ezDurSecBound) {
                            wDurSec._ezDurSecBound = true;
                            const origSecCb = wDurSec.callback;
                            wDurSec.callback = function (val) {
                                const numV = parseFloat(val) || 0.0;
                                if (numV > 0) {
                                    const matchPreset = `${Math.round(numV)}-second`;
                                    if (wMasterDur.options && Array.isArray(wMasterDur.options.values)) {
                                        if (wMasterDur.options.values.includes(matchPreset)) {
                                            wMasterDur.value = matchPreset;
                                        } else {
                                            wMasterDur.value = "custom";
                                        }
                                    }
                                    if (baseTypeName === "EZCinematrixQwenVLTimelineCompiler") {
                                        syncTimelineToDirector(wMasterDur.value, numV);
                                    }
                                }
                                if (origSecCb) origSecCb.apply(this, arguments);
                            };
                        }
                    }
                    for (const w of selfNode.widgets) {
                        if (w && w.name && isSerializableEzWidget(w) && !w._ezLiveMapBound) {
                            w._ezLiveMapBound = true;
                            const origWCb = w.callback;
                            w.callback = function (val) {
                                selfNode.properties = selfNode.properties || {};
                                selfNode.properties._ez_widget_map = selfNode.properties._ez_widget_map || {};
                                selfNode.properties._ez_widget_map[w.name] = val;
                                const serList = selfNode.widgets.filter(isSerializableEzWidget);
                                selfNode.widgets_values = serList.map(x => x.value);
                                if (typeof selfNode._ezRefreshLoraExtender === "function" && /(style_lora_|video_lora_)/.test(w.name)) {
                                    selfNode._ezRefreshLoraExtender(false);
                                }
                                const cbRes = origWCb ? origWCb.apply(this, arguments) : undefined;
                                if (baseTypeName !== "EZCinematrixCivitaiController") {
                                    notifyEzCivitaiHubsOfGraphChange(selfNode, "widget_edit", w.name);
                                }
                                return cbRes;
                            };
                        }
                    }
                    if (baseTypeName === "EZCinematrixImageModelAndLoraSplitter" || baseTypeName.includes("03_Cinematrix")) {
                        const wUnet03 = selfNode.widgets.find(w => w && w.name === "unet_name");
                        const wClipType03 = selfNode.widgets.find(w => w && w.name === "clip_type");
                        const wClipSkip03 = selfNode.widgets.find(w => w && w.name === "stop_at_clip_layer");
                        if (wUnet03 && !wUnet03._ezMultiArchSyncBound) {
                            wUnet03._ezMultiArchSyncBound = true;
                            const origUnetCb03 = wUnet03.callback;
                            wUnet03.callback = function (val) {
                                if (val && val !== "None") {
                                    const inf03 = inferEzImageArchFromUnetName(val);
                                    if (wClipType03 && (!wClipType03.options || !Array.isArray(wClipType03.options.values) || wClipType03.options.values.includes(inf03.clipType))) {
                                        wClipType03.value = inf03.clipType;
                                    }
                                    if (wClipSkip03) {
                                        wClipSkip03.value = inf03.clipSkip;
                                    }
                                    if (!EZ_CIVITAI_HUB_PUSH_LOCK) {
                                        ensureEzNodeLocalPriorityNonBlocking(selfNode);
                                    }
                                    if (app && app.graph && Array.isArray(app.graph._nodes)) {
                                        const myEd03 = detectEzNodeEdition(selfNode);
                                        for (const gn10 of app.graph._nodes) {
                                            if (!gn10 || detectEzNodeEdition(gn10) !== myEd03) continue;
                                            if (stripEzEditionSuffix(gn10.type) === "EZCinematrixCivitaiController" && typeof gn10._ezSyncFromImageLoader === "function") {
                                                gn10._ezSyncFromImageLoader(val, inf03);
                                            }
                                        }
                                    }
                                    if (app && app.graph) app.graph.setDirtyCanvas(true, true);
                                } else {
                                    notifyEzCivitaiHubsOfGraphChange(selfNode, "widget_edit", "unet_name");
                                }
                                if (origUnetCb03) return origUnetCb03.apply(this, arguments);
                            };
                        }
                        mountEzLoraExtenderWidget(selfNode, baseTypeName);
                        notifyEzCivitaiHubsOfGraphChange(selfNode, "node_created", "");
                    }
                    if (baseTypeName === "EZCinematrixVideoEngineAndLoraStack" || baseTypeName.includes("05_Cinematrix")) {
                        const wUnet05 = selfNode.widgets.find(w => w && w.name === "video_unet_fl2va");
                        const wClipType05 = selfNode.widgets.find(w => w && w.name === "clip_type");
                        if (wUnet05 && !wUnet05._ezVidArchSyncBound) {
                            wUnet05._ezVidArchSyncBound = true;
                            const origUnetCb05 = wUnet05.callback;
                            wUnet05.callback = function (val) {
                                if (val && val !== "None") {
                                    const inf05 = inferEzVideoArchFromUnetName(val);
                                    if (wClipType05 && (!wClipType05.options || !Array.isArray(wClipType05.options.values) || wClipType05.options.values.includes(inf05.clipType))) {
                                        wClipType05.value = inf05.clipType;
                                    }
                                }
                                if (!EZ_CIVITAI_HUB_PUSH_LOCK) {
                                    ensureEzNodeLocalPriorityNonBlocking(selfNode);
                                }
                                notifyEzCivitaiHubsOfGraphChange(selfNode, "widget_edit", "video_unet_fl2va");
                                if (origUnetCb05) return origUnetCb05.apply(this, arguments);
                            };
                        }
                        mountEzLoraExtenderWidget(selfNode, baseTypeName);
                        notifyEzCivitaiHubsOfGraphChange(selfNode, "node_created", "");
                    }
                    if (baseTypeName === "EZCinematrixQwenVLTimelineCompiler") {
                        const wAudMode = selfNode.widgets.find(w => w && w.name === "audio_soundtrack_mode");
                        if (wAudMode && !wAudMode._ezSunoSyncBound) {
                            wAudMode._ezSunoSyncBound = true;
                            const origAudCb = wAudMode.callback;
                            const syncSunoNodeFromAudioDropdown = (rawAudVal) => {
                                if (!app || !app.graph || !Array.isArray(app.graph._nodes)) return;
                                const audLow = String(rawAudVal || "").trim().toLowerCase();
                                const isPureSfxOnly = audLow.startsWith("sfx_only");
                                const isSpeechWithBgmUnderlay = audLow.startsWith("sfx_speech_and_bgm_underlay");
                                const isSpeechMode = audLow.startsWith("sfx_and_speech") && !isSpeechWithBgmUnderlay;
                                const myEdition = detectEzNodeEdition(selfNode);
                                let shouldBypassSuno = isPureSfxOnly;
                                if (isSpeechWithBgmUnderlay) {
                                    shouldBypassSuno = false;
                                } else if (isSpeechMode) {
                                    let sunoHasSpeechMedia = false;
                                    for (const gnCheck of app.graph._nodes) {
                                        if (!gnCheck || detectEzNodeEdition(gnCheck) !== myEdition || stripEzEditionSuffix(gnCheck.type) !== "EZCinematrixSunoMusicVideoStudio" || !Array.isArray(gnCheck.widgets)) continue;
                                        const wPerf = gnCheck.widgets.find(x => x && x.name === "performance_mode");
                                        const wLoc = gnCheck.widgets.find(x => x && x.name === "local_audio_file");
                                        const wFolder = gnCheck.widgets.find(x => x && x.name === "local_audio_folder");
                                        const wCust = gnCheck.widgets.find(x => x && x.name === "custom_audio_path");
                                        const perfLow = wPerf ? String(wPerf.value || "").toLowerCase() : "";
                                        const locStr = wLoc ? String(wLoc.value || "").trim() : "";
                                        const folderStr = wFolder ? String(wFolder.value || "").trim() : "";
                                        const custStr = wCust ? String(wCust.value || "").trim() : "";
                                        const hasFolderSpeech = Boolean(folderStr && !folderStr.startsWith("(") && !folderStr.toLowerCase().startsWith("none"));
                                        const hasLocalSpeech = Boolean(custStr || hasFolderSpeech || (locStr && !locStr.startsWith("(") && !locStr.toLowerCase().startsWith("none")));
                                        if (perfLow.startsWith("spoken_word") || hasLocalSpeech) {
                                            sunoHasSpeechMedia = true;
                                            break;
                                        }
                                    }
                                    shouldBypassSuno = !sunoHasSpeechMedia;
                                }
                                for (const gn of app.graph._nodes) {
                                    if (!gn || detectEzNodeEdition(gn) !== myEdition || !Array.isArray(gn.widgets)) continue;
                                    const gBase = stripEzEditionSuffix(gn.type);
                                    if (gBase === "EZCinematrixSunoMusicVideoStudio") {
                                        const wSunoMode = gn.widgets.find(x => x && x.name === "source_mode");
                                        if (isSpeechWithBgmUnderlay) {
                                            const wPerfBgm = gn.widgets.find(x => x && x.name === "performance_mode");
                                            const curPerfLow = wPerfBgm ? String(wPerfBgm.value || "").trim().toLowerCase() : "";
                                            if (wPerfBgm && (curPerfLow.startsWith("lead_vocal") || curPerfLow.startsWith("spoken_word"))) {
                                                const perfOpts = (wPerfBgm.options && Array.isArray(wPerfBgm.options.values)) ? wPerfBgm.options.values : [];
                                                const soundtrackOpt = perfOpts.find(x => String(x || "").toLowerCase().startsWith("cinematic_story_soundtrack"));
                                                wPerfBgm.value = soundtrackOpt || "Cinematic_Story_Soundtrack (Mood & Pacing Only)";
                                                gn.properties = gn.properties || {};
                                                gn.properties._ez_widget_map = gn.properties._ez_widget_map || {};
                                                gn.properties._ez_widget_map.performance_mode = wPerfBgm.value;
                                            }
                                        }
                                        if (wSunoMode && !shouldBypassSuno) {
                                            const curModeLow = String(wSunoMode.value || "").trim().toLowerCase();
                                            if (!curModeLow || curModeLow.startsWith("bypass")) {
                                                const wLoc = gn.widgets.find(x => x && x.name === "local_audio_file");
                                                const wFolder = gn.widgets.find(x => x && x.name === "local_audio_folder");
                                                const wCust = gn.widgets.find(x => x && x.name === "custom_audio_path");
                                                const wUrl = gn.widgets.find(x => x && x.name === "suno_song_url_or_id");
                                                const locStr = wLoc ? String(wLoc.value || "").trim() : "";
                                                const folderStr = wFolder ? String(wFolder.value || "").trim() : "";
                                                const custStr = wCust ? String(wCust.value || "").trim() : "";
                                                const urlStr = wUrl ? String(wUrl.value || "").trim() : "";
                                                const preferFolder = Boolean(folderStr && !folderStr.startsWith("(") && !folderStr.toLowerCase().startsWith("none") && !urlStr);
                                                const preferLocal = Boolean((custStr || (locStr && !locStr.startsWith("(") && !locStr.toLowerCase().startsWith("none"))) && !urlStr);
                                                const targetMode = preferFolder
                                                    ? "Local Audio Folder (Batch / Speech Clips Directory)"
                                                    : (preferLocal
                                                        ? "Local Audio File (.mp3 / .wav / .flac)"
                                                        : "Suno Song URL or ID (Auto-Fetch Audio + Lyrics)");
                                                wSunoMode.value = targetMode;
                                                gn.properties = gn.properties || {};
                                                gn.properties._ez_widget_map = gn.properties._ez_widget_map || {};
                                                gn.properties._ez_widget_map.source_mode = targetMode;
                                            }
                                        }
                                        if (isSpeechWithBgmUnderlay || (wSunoMode && !shouldBypassSuno)) {
                                            const serSuno = gn.widgets.filter(isSerializableEzWidget);
                                            gn.widgets_values = serSuno.map(x => x.value);
                                        }
                                        if (shouldBypassSuno) {
                                            gn._ezLastSunoMeta = { suno_bypassed: true };
                                        } else if (gn._ezLastSunoMeta && gn._ezLastSunoMeta.suno_bypassed) {
                                            gn._ezLastSunoMeta = null;
                                        }
                                        gn.mode = shouldBypassSuno ? 4 : 0;
                                        mountEzSunoStudioHudWidget(gn, null);
                                        if (typeof gn.setDirtyCanvas === "function") gn.setDirtyCanvas(true, true);
                                    } else if (gBase === "EZCinematrixPipelineSwitchboard") {
                                        const wSwSuno = gn.widgets.find(x => x && x.name === "enable_suno_music_12");
                                        if (wSwSuno && Boolean(wSwSuno.value) !== !shouldBypassSuno) {
                                            wSwSuno.value = !shouldBypassSuno;
                                            gn.properties = gn.properties || {};
                                            gn.properties._ez_widget_map = gn.properties._ez_widget_map || {};
                                            gn.properties._ez_widget_map.enable_suno_music_12 = !shouldBypassSuno;
                                            syncEzSwitchboardToGraph(gn);
                                        }
                                    }
                                }
                            };
                            wAudMode.callback = function (val) {
                                syncSunoNodeFromAudioDropdown(val);
                                if (origAudCb) return origAudCb.apply(this, arguments);
                            };
                        }
                    }
                    if (baseTypeName === "EZCinematrixSunoMusicVideoStudio") {
                        mountEzSunoStudioHudWidget(selfNode, null);
                        const wMode = selfNode.widgets.find(w => w.name === "source_mode");
                        const wSunoUrl = selfNode.widgets.find(w => w.name === "suno_song_url_or_id");
                        const wLocalAud = selfNode.widgets.find(w => w.name === "local_audio_file");
                        const wLocalFolder = selfNode.widgets.find(w => w.name === "local_audio_folder");
                        const wCustomAud = selfNode.widgets.find(w => w.name === "custom_audio_path");
                        const wTag = selfNode.widgets.find(w => w.name === "song_style_tags");
                        const wLyr = selfNode.widgets.find(w => w.name === "lyrics_or_prompt");
                        const syncTimelineAudioModeForSuno = () => {
                            if (!app || !app.graph || !Array.isArray(app.graph._nodes)) return;
                            const isBypassed = wMode && String(wMode.value || "").toLowerCase().startsWith("bypass");
                            if (isBypassed) return;
                            const wPerfSelf = selfNode.widgets.find(w => w && w.name === "performance_mode");
                            const isSpokenPerf = wPerfSelf && String(wPerfSelf.value || "").toLowerCase().startsWith("spoken_word");
                            const myEdition = detectEzNodeEdition(selfNode);
                            for (const gn of app.graph._nodes) {
                                if (!gn || stripEzEditionSuffix(gn.type) !== "EZCinematrixQwenVLTimelineCompiler" || detectEzNodeEdition(gn) !== myEdition || !Array.isArray(gn.widgets)) continue;
                                const wAud = gn.widgets.find(w => w && w.name === "audio_soundtrack_mode");
                                const curAudLow = wAud ? String(wAud.value || "").toLowerCase() : "";
                                if (wAud && !curAudLow.startsWith("sfx_speech_and_bgm_underlay") && (curAudLow.startsWith("sfx_only") || (!isSpokenPerf && curAudLow.startsWith("sfx_and_speech")))) {
                                    const autoOpt = (wAud.options && Array.isArray(wAud.options.values))
                                        ? wAud.options.values.find(x => String(x).toLowerCase().startsWith("auto_from_prompt_or_suno"))
                                        : null;
                                    wAud.value = autoOpt || "auto_from_prompt_or_suno (Auto from Prompt / Suno [12])";
                                    if (gn.properties && gn.properties._ez_widget_map) {
                                        gn.properties._ez_widget_map.audio_soundtrack_mode = wAud.value;
                                    }
                                }
                            }
                        };
                        const activateSunoNodeInGraph = (preferredModePrefix = null) => {
                            if (selfNode._ezLastSunoMeta && selfNode._ezLastSunoMeta.suno_bypassed) {
                                selfNode._ezLastSunoMeta = null;
                            }
                            if (preferredModePrefix && wMode && String(wMode.value || "").toLowerCase().startsWith("bypass")) {
                                const opts = (wMode.options && Array.isArray(wMode.options.values)) ? wMode.options.values : [];
                                const matchedOpt = opts.find(x => String(x || "").toLowerCase().startsWith(preferredModePrefix.toLowerCase()));
                                const nextModeVal = matchedOpt || (preferredModePrefix.toLowerCase().startsWith("local")
                                    ? "Local Audio File (.mp3 / .wav / .flac)"
                                    : "Suno Song URL or ID (Auto-Fetch Audio + Lyrics)");
                                wMode.value = nextModeVal;
                                selfNode.properties = selfNode.properties || {};
                                selfNode.properties._ez_widget_map = selfNode.properties._ez_widget_map || {};
                                selfNode.properties._ez_widget_map.source_mode = nextModeVal;
                                const serSuno = selfNode.widgets.filter(isSerializableEzWidget);
                                selfNode.widgets_values = serSuno.map(x => x.value);
                            }
                            if (selfNode.mode === 4 || selfNode.mode === 2) {
                                selfNode.mode = 0;
                            }
                            if (app && app.graph && Array.isArray(app.graph._nodes)) {
                                const myEdition = detectEzNodeEdition(selfNode);
                                for (const gn of app.graph._nodes) {
                                    if (!gn || detectEzNodeEdition(gn) !== myEdition || !Array.isArray(gn.widgets)) continue;
                                    if (stripEzEditionSuffix(gn.type) === "EZCinematrixPipelineSwitchboard") {
                                        const wSwSuno = gn.widgets.find(x => x && x.name === "enable_suno_music_12");
                                        if (wSwSuno && !Boolean(wSwSuno.value)) {
                                            wSwSuno.value = true;
                                            gn.properties = gn.properties || {};
                                            gn.properties._ez_widget_map = gn.properties._ez_widget_map || {};
                                            gn.properties._ez_widget_map.enable_suno_music_12 = true;
                                            syncEzSwitchboardToGraph(gn);
                                        }
                                    }
                                }
                            }
                            syncTimelineAudioModeForSuno();
                        };
                        if (wMode && !wMode._ezSunoModeBound) {
                            wMode._ezSunoModeBound = true;
                            const origModeCb = wMode.callback;
                            wMode.callback = function (val) {
                                if (String(val || "").toLowerCase().startsWith("bypass")) {
                                    selfNode._ezLastSunoMeta = { suno_bypassed: true };
                                } else {
                                    activateSunoNodeInGraph(null);
                                }
                                mountEzSunoStudioHudWidget(selfNode, null);
                                if (origModeCb) origModeCb.apply(this, arguments);
                            };
                        }
                        if (wSunoUrl && !wSunoUrl._ezSunoFetchBound) {
                            wSunoUrl._ezSunoFetchBound = true;
                            const origSunoCb = wSunoUrl.callback;
                            const triggerLiveSunoMetaFetch = async (rawVal, allowGraphActivation = true) => {
                                const v = String(rawVal || "").trim();
                                if (!v) {
                                    mountEzSunoStudioHudWidget(selfNode, null);
                                    return;
                                }
                                if (allowGraphActivation && !isEzGraphRestoring(selfNode)) {
                                    activateSunoNodeInGraph("suno song url");
                                }
                                mountEzSunoStudioHudWidget(selfNode, null);
                                if (v === selfNode._lastFetchedSunoUrl) return;
                                selfNode._lastFetchedSunoUrl = v;
                                try {
                                    const r = await api.fetchApi("/ez_cinematrix/suno/fetch_meta", {
                                        method: "POST",
                                        headers: { "Content-Type": "application/json" },
                                        body: JSON.stringify({ suno_song_url_or_id: v })
                                    });
                                    const d = await r.json();
                                    if (d && d.status === "ok") {
                                        const curTagNow = wTag ? String(wTag.value || "").trim() : "";
                                        const curLyrNow = wLyr ? String(wLyr.value || "").trim() : "";
                                        if (wTag && d.tags && (allowGraphActivation || !curTagNow || curTagNow.includes("\\u"))) {
                                            wTag.value = d.tags;
                                        }
                                        if (wLyr && (allowGraphActivation || !curLyrNow || /^\$[0-9a-f]{1,8}$/i.test(curLyrNow))) {
                                            wLyr.value = d.lyrics || "";
                                        }
                                        mountEzSunoStudioHudWidget(selfNode, {
                                            active: !Boolean(d.suno_fetch_blocked),
                                            suno_bypassed: false,
                                            suno_fetch_blocked: Boolean(d.suno_fetch_blocked),
                                            suno_fetch_reason: d.suno_fetch_reason || "",
                                            source_name: d.title || d.cached_file || v,
                                            filename: d.filename || "",
                                            type: d.type || "temp",
                                            bpm: 124,
                                            duration_sec: d.duration_sec || 20,
                                            lyrics: d.lyrics || "",
                                            tags: d.tags || ""
                                        });
                                        if (app.graph) app.graph.setDirtyCanvas(true, true);
                                    }
                                } catch (e) {}
                            };
                            wSunoUrl.callback = function (val) {
                                triggerLiveSunoMetaFetch(val, true);
                                if (origSunoCb) origSunoCb.apply(this, arguments);
                            };
                            const curLyr = wLyr ? String(wLyr.value || "").trim() : "";
                            const curTag = wTag ? String(wTag.value || "") : "";
                            const isBypassNow = (wMode && String(wMode.value || "").toLowerCase().startsWith("bypass")) || selfNode.mode === 4 || selfNode.mode === 2;
                            if (!isBypassNow && wSunoUrl.value && (!curLyr || /^\$[0-9a-f]{1,8}$/i.test(curLyr) || curTag.includes("\\u"))) {
                                triggerLiveSunoMetaFetch(wSunoUrl.value, false);
                            }
                        }
                        if (!selfNode._ezSunoModeChangeHooked) {
                            selfNode._ezSunoModeChangeHooked = true;
                            const origOnModeChange = selfNode.onModeChange;
                            selfNode.onModeChange = function (newMode) {
                                if (newMode === 4 || newMode === 2) {
                                    selfNode._ezLastSunoMeta = { suno_bypassed: true };
                                } else if (selfNode._ezLastSunoMeta && selfNode._ezLastSunoMeta.suno_bypassed) {
                                    selfNode._ezLastSunoMeta = null;
                                }
                                mountEzSunoStudioHudWidget(selfNode, null);
                                if (origOnModeChange) return origOnModeChange.apply(this, arguments);
                            };
                        }
                        for (const wLoc of [wLocalAud, wLocalFolder, wCustomAud]) {
                            if (wLoc && !wLoc._ezLocalAudBound) {
                                wLoc._ezLocalAudBound = true;
                                const origLocCb = wLoc.callback;
                                wLoc.callback = function (val) {
                                    const sVal = String(val || "").trim();
                                    if (sVal && !sVal.startsWith("(") && !sVal.toLowerCase().startsWith("none")) {
                                        if (wLoc === wLocalFolder) {
                                            activateSunoNodeInGraph("local audio folder");
                                        } else if (wLoc === wLocalAud || wLoc === wCustomAud) {
                                            activateSunoNodeInGraph("local audio file");
                                        }
                                    }
                                    mountEzSunoStudioHudWidget(selfNode, null);
                                    if (origLocCb) origLocCb.apply(this, arguments);
                                };
                            }
                        }
                    }
                }
                applyEzPitchSafeFilterToNode(selfNode);
            }, 0);
            return res;
        };

        const origOnConfigure = nodeType.prototype.onConfigure;
        nodeType.prototype.onConfigure = function (info) {
            this._ezRestoringUntilTs = Date.now() + 950;
            const res = origOnConfigure ? origOnConfigure.apply(this, arguments) : undefined;
            this._ezHasConfigured = true;
            try {
                healAndSyncEzNodeWidgets(this, nodeData, info, false);
                if (baseTypeName === "EZCinematrixQwenVLTimelineCompiler") {
                    mountEzQwenNegativePromptToggleWidget(this, null);
                    mountEzMultiPromptSequencerWidget(this, "image_batch");
                }
                    mountEzMultiPromptSequencerWidget(this, "video_movie");
                }
                if (baseTypeName === "EZCinematrixImageModelAndLoraSplitter" || baseTypeName === "EZCinematrixVideoEngineAndLoraStack") {
                    mountEzLoraExtenderWidget(this, baseTypeName);
                }
                applyEzLocaleToNode(this);
                applyEzPitchSafeFilterToNode(this);
                if (typeof this._ezRefreshOmniPreviews === "function") {
                    setTimeout(() => this._ezRefreshOmniPreviews(), 20);
                }
                if (typeof this._ezRefreshCanvasIngestPreview === "function") {
                    setTimeout(() => this._ezRefreshCanvasIngestPreview(), 20);
                }
                const cfgSelf = this;
                setTimeout(() => {
                    if (baseTypeName === "EZCinematrixCivitaiController") {
                        if (typeof cfgSelf._ezSyncFromDownstreamGraph === "function") {
                            cfgSelf._ezSyncFromDownstreamGraph({ reason: "configure" });
                        }
                    } else {
                        notifyEzCivitaiHubsOfGraphChange(cfgSelf, "configure", "");
                    }
                }, 25);
            } catch (e) {}
            return res;
        };

        const origOnConnectionsChange = nodeType.prototype.onConnectionsChange;
        nodeType.prototype.onConnectionsChange = function () {
            const res = origOnConnectionsChange ? origOnConnectionsChange.apply(this, arguments) : undefined;
            const connSelf = this;
            setTimeout(() => {
                if (baseTypeName === "EZCinematrixCivitaiController") {
                    if (typeof connSelf._ezSyncFromDownstreamGraph === "function") {
                        connSelf._ezSyncFromDownstreamGraph({ reason: "connections" });
                    }
                } else {
                    notifyEzCivitaiHubsOfGraphChange(connSelf, "connections", "");
                }
            }, 15);
            return res;
        };

        const origOnSerialize = nodeType.prototype.onSerialize;
        nodeType.prototype.onSerialize = function (o) {
            if (origOnSerialize) origOnSerialize.apply(this, arguments);
            if (o && Array.isArray(this.widgets)) {
                o.properties = o.properties || {};
                const wMap = {};
                const serW = this.widgets.filter(isSerializableEzWidget);
                for (const w of serW) {
                    if (w && w.name) wMap[w.name] = w.value;
                }
                o.properties._ez_widget_map = wMap;
                o.properties._ez_schema_sig = serW.map(w => w.name).join("|");
                o.widgets_values = serW.map(w => w.value);
                if (this.properties && typeof this.properties._ez_extra_lora_slots === "number") {
                    o.properties._ez_extra_lora_slots = this.properties._ez_extra_lora_slots;
                }
            }
        };

        const origOnMouseDown = nodeType.prototype.onMouseDown;
        nodeType.prototype.onMouseDown = function (e, localPos) {
            if (localPos && this._ezLocalePillBounds) {
                const b = this._ezLocalePillBounds;
                if (localPos[0] >= b.x && localPos[0] <= b.x + b.w && localPos[1] >= b.y && localPos[1] <= b.y + b.h) {
                    const idx = (EZ_SUPPORTED_LOCALES.indexOf(EZ_ACTIVE_LOCALE) + 1) % EZ_SUPPORTED_LOCALES.length;
                    setEzActiveLocale(EZ_SUPPORTED_LOCALES[idx]);
                    return true;
                }
            }
            if (localPos && this._ezUpdatePillBounds && EZ_SUITE_UPDATE_STATE.update_available) {
                const ub = this._ezUpdatePillBounds;
                if (localPos[0] >= ub.x && localPos[0] <= ub.x + ub.w && localPos[1] >= ub.y && localPos[1] <= ub.y + ub.h) {
                    openEzSuiteUpdateBanner();
                    return true;
                }
            }
            return origOnMouseDown ? origOnMouseDown.apply(this, arguments) : false;
        };

        const origOnExecuted = nodeType.prototype.onExecuted;
        nodeType.prototype.onExecuted = function (output) {
            try {
                if (origOnExecuted) origOnExecuted.apply(this, arguments);
            } catch (e) {}
            if (output && Array.isArray(output.ez_qwen_prompts) && output.ez_qwen_prompts.length > 0) {
                mountEzQwenNegativePromptToggleWidget(this, output.ez_qwen_prompts[0]);
            }
            if (output && Array.isArray(output.ez_video) && output.ez_video.length > 0) {
                mountEzVaultArchiveHudWidget(this, output.ez_video[0]);
            }
            if (output && Array.isArray(output.ez_images) && output.ez_images.length > 0) {
                mountEzKrea2PreviewWidget(this, output.ez_images);
            }
            if (output && Array.isArray(output.ez_studio_note) && output.ez_studio_note.length > 0) {
                mountEzStudioNoteWidget(this, output.ez_studio_note[0]);
            }
            if (output && Array.isArray(output.ez_suno_studio) && output.ez_suno_studio.length > 0) {
                const sm = output.ez_suno_studio[0];
                if (sm && sm.active && sm.filename && Array.isArray(this.widgets)) {
                    const wMode = this.widgets.find(w => w && w.name === "source_mode");
                    const isSunoUrlMode = !wMode || String(wMode.value || "").startsWith("Suno Song URL");
                    const wLyr = this.widgets.find(w => w && w.name === "lyrics_or_prompt");
                    const curLyrVal = wLyr ? String(wLyr.value || "").trim() : "";
                    if (wLyr && (/listen and make your own on suno/i.test(curLyrVal) || /^\$[0-9a-f]{1,8}$/i.test(curLyrVal))) {
                        wLyr.value = "";
                    }
                    if (sm.lyrics && !/listen and make your own on suno/i.test(String(sm.lyrics)) && !/^\$[0-9a-f]{1,8}$/i.test(String(sm.lyrics).trim())) {
                        if (wLyr && (isSunoUrlMode || !String(wLyr.value || "").trim())) wLyr.value = sm.lyrics;
                    }
                    if (sm.tags) {
                        const wTag = this.widgets.find(w => w && w.name === "song_style_tags");
                        if (wTag && (isSunoUrlMode || !String(wTag.value || "").trim() || String(wTag.value).startsWith("dark cyberpunk"))) {
                            wTag.value = sm.tags;
                        }
                    }
                }
                mountEzSunoStudioHudWidget(this, sm);
            }
        };

        const computeEzHubStatusPill = (nd, bType) => {
            if (!nd) return null;
            const getW = ( target, nm ) => (Array.isArray(target && target.widgets) ? target.widgets.find(w => w && w.name === nm) : null);
            const isSet = (v) => Boolean(v && String(v).trim() && String(v).trim() !== "None");
            const countHubActive = (hubNode) => {
                if (!hubNode || !Array.isArray(hubNode.widgets)) return { img: 0, vid: 0, recipe: false };
                let imgC = isSet((getW(hubNode, "image_unet_name") || {}).value) ? 1 : 0;
                for (let i = 1; i <= 4; i++) {
                    const en = getW(hubNode, `enable_image_lora_${i}`);
                    const lw = getW(hubNode, `image_style_lora_${i}`);
                    if ((!en || en.value !== false) && lw && isSet(lw.value)) imgC++;
                }
                const itEn = getW(hubNode, "enable_image_turbo_lora");
                const itLw = getW(hubNode, "image_turbo_lora");
                if ((!itEn || itEn.value !== false) && itLw && isSet(itLw.value)) imgC++;
                let vidC = isSet((getW(hubNode, "video_unet_fl2va") || {}).value) ? 1 : 0;
                for (let i = 1; i <= 4; i++) {
                    const en = getW(hubNode, `enable_video_lora_${i}`);
                    const lw = getW(hubNode, `video_lora_${i}`);
                    if ((!en || en.value !== false) && lw && isSet(lw.value)) vidC++;
                }
                const vtEn = getW(hubNode, "enable_video_turbo_lora");
                const vtLw = getW(hubNode, "video_turbo_lora");
                if ((!vtEn || vtEn.value !== false) && vtLw && isSet(vtLw.value)) vidC++;
                const rec = isSet((getW(hubNode, "active_recipe_name") || {}).value);
                return { img: imgC, vid: vidC, recipe: rec };
            };
            if (bType === "EZCinematrixCivitaiController") {
                const st = countHubActive(nd);
                if (st.img > 0 || st.vid > 0 || st.recipe) {
                    const recTag = st.recipe ? ` | ${ezUi("pill.recipe_tag", "RECIPE")}` : "";
                    return { text: `${ezTr("pill.hub_sending", "⚡ HUB SENDING")} (IMG:${st.img} | VID:${st.vid}${recTag})`, color: "#facc15", bg: "rgba(66, 32, 6, 0.95)" };
                }
                return { text: `${ezTr("pill.hub_idle", "💤 HUB IDLE")} (${ezUi("pill.zero_loras", "0 LORAS")})`, color: "#94a3b8", bg: "rgba(15, 23, 42, 0.92)" };
            }
            if (bType === "EZCinematrixImageModelAndLoraSplitter" || bType === "EZCinematrixVideoEngineAndLoraStack") {
                const isVid = bType === "EZCinematrixVideoEngineAndLoraStack";
                const specPorts = isVid ? ["video_model_spec", "video_lora_spec"] : ["image_model_spec", "image_lora_spec"];
                let upstreamHub = null;
                if (Array.isArray(nd.inputs) && app && app.graph) {
                    for (const pName of specPorts) {
                        const inp = nd.inputs.find(x => x && x.name === pName && x.link != null);
                        if (inp && app.graph.links && app.graph.links[inp.link]) {
                            const lnk = app.graph.links[inp.link];
                            const srcN = app.graph.getNodeById ? app.graph.getNodeById(lnk.origin_id) : null;
                            if (srcN) { upstreamHub = srcN; break; }
                        }
                    }
                }
                if (!upstreamHub) return null;
                const st = countHubActive(upstreamHub);
                const activeCnt = isVid ? st.vid : st.img;
                const modeW = getW(nd, "remote_hub_mode");
                const isOverride = modeW && String(modeW.value || "").toLowerCase().startsWith("hub_override");
                if (isOverride && (activeCnt > 0 || st.recipe)) {
                    return { text: `${ezTr("pill.hub_override", "⚠️ [10] OVERRIDE ACTIVE")} (${activeCnt})`, color: "#fbbf24", bg: "rgba(120, 53, 15, 0.96)" };
                }
                return { text: ezTr("pill.local_wins", "🛡️ LOCAL CHOICES WIN"), color: "#34d399", bg: "rgba(6, 78, 59, 0.92)" };
            }
            return null;
        };

        const origDrawForeground = nodeType.prototype.onDrawForeground;
        nodeType.prototype.onDrawForeground = function (ctx) {
            if (origDrawForeground) {
                origDrawForeground.apply(this, arguments);
            }
            if (this.flags && this.flags.collapsed) return;
            const pal = this._ezCustomPalette || resolveEzPalette(typeName);
            const customGuideMap = this._ezCustomWiringI18n || null;
            const customGuide = customGuideMap ? (customGuideMap[EZ_ACTIVE_LOCALE] || customGuideMap.EN || null) : null;
            const guide = customGuide || getLocalizedWiringGuide(baseTypeName) || getLocalizedWiringGuide(typeName);
            ctx.save();
            ctx.font = "bold 9px monospace";
            const tagText = guide ? `${guide.step} // ${pal.badge}` : pal.badge;
            const textWidth = ctx.measureText(tagText).width;
            const pillW = textWidth + 12;
            const pillH = 15;
            const pillX = this.size[0] - pillW - 8;
            const pillY = -22;
            ctx.fillStyle = "rgba(12, 13, 18, 0.92)";
            ctx.strokeStyle = pal.badgeColor;
            ctx.lineWidth = 1;
            ctx.beginPath();
            if (ctx.roundRect) {
                ctx.roundRect(pillX, pillY, pillW, pillH, 4);
            } else {
                ctx.rect(pillX, pillY, pillW, pillH);
            }
            ctx.fill();
            ctx.stroke();
            ctx.fillStyle = pal.badgeColor;
            ctx.fillText(tagText, pillX + 6, pillY + 10.5);

            const locText = `🌐 ${EZ_ACTIVE_LOCALE}`;
            const locW = ctx.measureText(locText).width + 10;
            const locX = pillX - locW - 6;
            this._ezLocalePillBounds = { x: locX, y: pillY, w: locW, h: pillH };
            ctx.fillStyle = "rgba(15, 23, 42, 0.94)";
            ctx.strokeStyle = "#38bdf8";
            ctx.beginPath();
            if (ctx.roundRect) {
                ctx.roundRect(locX, pillY, locW, pillH, 4);
            } else {
                ctx.rect(locX, pillY, locW, pillH);
            }
            ctx.fill();
            ctx.stroke();
            ctx.fillStyle = "#38bdf8";
            ctx.fillText(locText, locX + 5, pillY + 10.5);

            let leftMostHeaderPillX = locX;
            const hubPill = computeEzHubStatusPill(this, baseTypeName);
            if (hubPill && this.size[0] > 320) {
                const hpW = ctx.measureText(hubPill.text).width + 12;
                const hpX = locX - hpW - 6;
                if (hpX > 110) {
                    leftMostHeaderPillX = hpX;
                    ctx.fillStyle = hubPill.bg;
                    ctx.strokeStyle = hubPill.color;
                    ctx.beginPath();
                    if (ctx.roundRect) {
                        ctx.roundRect(hpX, pillY, hpW, pillH, 4);
                    } else {
                        ctx.rect(hpX, pillY, hpW, pillH);
                    }
                    ctx.fill();
                    ctx.stroke();
                    ctx.fillStyle = hubPill.color;
                    ctx.fillText(hubPill.text, hpX + 6, pillY + 10.5);
                }
            }

            if (EZ_SUITE_UPDATE_STATE.update_available) {
                ctx.strokeStyle = "rgba(251, 191, 36, 0.78)";
                ctx.lineWidth = 1.6;
                ctx.strokeRect(-0.5, -29.5, this.size[0] + 1, this.size[1] + 30);

                const updText = getEzUpdateBadgeLabel();
                const updW = ctx.measureText(updText).width + 12;
                let updX = leftMostHeaderPillX - updW - 6;
                let updY = pillY;
                if (updX <= 128) {
                    updX = Math.max(8, this.size[0] - updW - 8);
                    updY = Math.max(4, this.size[1] - 18);
                }
                this._ezUpdatePillBounds = { x: updX, y: updY, w: updW, h: pillH };
                ctx.fillStyle = "rgba(120, 53, 15, 0.96)";
                ctx.strokeStyle = "#fbbf24";
                ctx.lineWidth = 1.1;
                ctx.beginPath();
                if (ctx.roundRect) {
                    ctx.roundRect(updX, updY, updW, pillH, 4);
                } else {
                    ctx.rect(updX, updY, updW, pillH);
                }
                ctx.fill();
                ctx.stroke();
                ctx.fillStyle = "#fde68a";
                ctx.fillText(updText, updX + 6, updY + 10.5);
            } else {
                this._ezUpdatePillBounds = null;
            }

            if (guide && this.size[0] > 180) {
                ctx.font = "bold 9.5px monospace";
                ctx.fillStyle = "rgba(12, 13, 18, 0.94)";
                ctx.strokeStyle = pal.badgeColor;
                ctx.fillRect(6, this.size[1] + 2, this.size[0] - 12, 16);
                ctx.strokeRect(6, this.size[1] + 2, this.size[0] - 12, 16);
                ctx.fillStyle = "#e2e8f0";
                ctx.fillText(guide.next.slice(0, 68), 12, this.size[1] + 13);
            }
            if ((baseTypeName === "EZCinematrixOmniReferenceLoader" || baseTypeName === "EZ_13_Cinematrix_Omni_Reference_Loader" || baseTypeName === "EZCinematrixCanvasIngest") && Array.isArray(this.widgets)) {
                const thumbSlots = baseTypeName === "EZCinematrixCanvasIngest" ? ["source_image"] : EZ_OMNI_IMAGE_SLOT_NAMES;
                for (const sName of thumbSlots) {
                    const sw = this.widgets.find(x => x && x.name === sName);
                    if (!sw || typeof sw.last_y !== "number") continue;
                    const sVal = String(sw.value || "None").trim();
                    if (!sVal || sVal === "None" || !isEzImageFilename(sVal)) continue;
                    const tIm = getCachedEzThumbImage(sVal);
                    if (tIm && tIm.complete && tIm.naturalWidth > 0) {
                        const tx = Math.max(80, this.size[0] - 46);
                        const ty = sw.last_y + 1;
                        ctx.fillStyle = "#050608";
                        ctx.strokeStyle = "#22d3ee";
                        ctx.lineWidth = 1;
                        ctx.fillRect(tx - 1, ty - 1, 20, 20);
                        ctx.drawImage(tIm, tx, ty, 18, 18);
                        ctx.strokeRect(tx - 1, ty - 1, 20, 20);
                    }
                }
            }
            ctx.restore();
        };
    }
});

