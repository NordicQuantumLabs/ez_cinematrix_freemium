// EZ Cinematrix Core — Civitai Model Hub & Architecture Sync Controller ([10])
import { app } from "../../../scripts/app.js";
import { api } from "../../../scripts/api.js";
import {
    ezEscHtml,
    EZ_NODE_DATA_REGISTRY,
    getEzGraphNodesList,
    stripEzEditionSuffix,
    detectEzNodeEdition,
    isEzGraphRestoring,
    isSerializableEzWidget,
    forwardRightClickToNode,
} from "./ez_shared_state.js";
import {
    EZ_ACTIVE_LOCALE,
    EZ_PITCH_SAFE_MODE,
    ezTr,
    ezUi,
    EZ_LOCALE_LABELS,
    EZ_SUPPORTED_LOCALES,
    hydrateEzProjectLocalesFromBackend,
    ingestEzLocalesPayload,
    setEzActiveLocale,
} from "./ez_i18n_and_locales.js";
import {
    inferEzImageArchFromUnetName,
    inferEzVideoArchFromUnetName,
} from "./ez_wiring_and_media.js";

export let EZ_CIVITAI_HUB_PUSH_LOCK = false;
export function withEzCivitaiHubPushLock(fn) {
    const prev = EZ_CIVITAI_HUB_PUSH_LOCK;
    EZ_CIVITAI_HUB_PUSH_LOCK = true;
    try {
        return fn();
    } finally {
        EZ_CIVITAI_HUB_PUSH_LOCK = prev;
    }
}

export function ensureEzNodeLocalPriorityNonBlocking(targetNode) {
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

export function notifyEzCivitaiHubsOfGraphChange(sourceNode, reason = "widget_edit", changedWidgetName = "") {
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
export function collapseEzCivitaiNativeWidgets(node, hideRaw = true) {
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

export function mountEzCivitaiControllerWidget(node) {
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

