// EZ Cinematrix Core — Widget Schema Healer, Canvas Context Menu & Suite Update Banner
import { app } from "../../../scripts/app.js";
import { api } from "../../../scripts/api.js";
import {
    ezEscHtml,
    EZ_SUITE_VERSION,
    EZ_NODE_DATA_REGISTRY,
    getEzGraphNodesList,
    stripEzEditionSuffix,
    detectEzNodeEdition,
    isEzControlAfterGenerateWidget,
    isSerializableEzWidget,
    EZ_CONTROL_AFTER_GENERATE_CHOICES,
    getEzLiteGraph,
    getEzNodeRawType,
    isEzGraphNodeLike,
} from "./ez_shared_state.js";
import {
    EZ_ACTIVE_LOCALE,
    EZ_SUPPORTED_LOCALES,
    EZ_LOCALE_LABELS,
    EZ_PITCH_SAFE_MODE,
    ezTr,
    applyEzLocaleToNode,
    applyEzPitchSafeFilterToNode,
    setEzPitchSafeMode,
    setEzActiveLocale,
    ezUi,
} from "./ez_i18n_and_locales.js";
import {
    showEzFlowchartModal,
    autoBuildAndWireCinematrixSuite,
    autoBuildSceneCoverageRig,
    autoBuildStandaloneRefPackRig,
    EZ_LIVE_UPLOADED_IMAGES,
    EZ_LIVE_UPLOADED_VIDEOS,
    EZ_OMNI_IMAGE_SLOT_NAMES,
    appendUniqueMediaValues,
    detectDefaultInstalledEzEdition,
} from "./ez_wiring_and_media.js";
import {
    extractEzWidgetSpecs,
    styleEzSectionHeaderWidget,
    EZ_NEW_LORA4_AND_BYPASS_WIDGETS,
    EZ_INSERTED_WIDGET_NAMES,
    hideRawCustomNegativeWidget,
} from "./ez_studio_huds.js";

export function isDynamicEzAssetComboName(wName) {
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

export function normalizeEzRestoredWidgetValue(val, w, spec) {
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

export function isValueValidForEzWidget(val, w, spec) {
    return normalizeEzRestoredWidgetValue(val, w, spec).valid;
}

export function resolveDefaultForEzWidget(w, spec, fallbackMap) {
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

export function healAndSyncEzNodeWidgets(node, nodeData, savedInfo, resetToDefaults = false) {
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
        let existingW = node.widgets.find(x => x && (x.name === specName || (specName === "control_after_generate" && isEzControlAfterGenerateWidget(x))));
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
    const getSpecForEzWidget = (w) => {
        if (!w) return undefined;
        return isEzControlAfterGenerateWidget(w) ? (specs.control_after_generate || specs[w.name]) : specs[w.name];
    };
    const getMapValForEzWidget = (mapObj, w) => {
        if (!mapObj || !w) return { found: false, value: undefined };
        if (Object.prototype.hasOwnProperty.call(mapObj, w.name)) return { found: true, value: mapObj[w.name] };
        if (isEzControlAfterGenerateWidget(w)) {
            if (Object.prototype.hasOwnProperty.call(mapObj, "control_after_generate")) return { found: true, value: mapObj.control_after_generate };
            if (Object.prototype.hasOwnProperty.call(mapObj, "control after generate")) return { found: true, value: mapObj["control after generate"] };
        }
        return { found: false, value: undefined };
    };
    let performedLegacyPositionalMigration = false;
    if (resetToDefaults) {
        for (const w of serWidgets) {
            w.value = resolveDefaultForEzWidget(w, getSpecForEzWidget(w), initDefaults);
        }
    } else if (hasAlignedPositional) {
        for (let wIdx = 0; wIdx < serWidgets.length; wIdx++) {
            const w = serWidgets[wIdx];
            const spec = getSpecForEzWidget(w);
            const posRes = normalizeEzRestoredWidgetValue(candidatePosVals[wIdx], w, spec);
            if (posRes.valid) {
                w.value = posRes.value;
            } else {
                const mEntry = getMapValForEzWidget(wMap, w);
                if (mEntry.found) {
                    const mapRes = normalizeEzRestoredWidgetValue(mEntry.value, w, spec);
                    w.value = mapRes.valid ? mapRes.value : resolveDefaultForEzWidget(w, spec, initDefaults);
                } else {
                    w.value = resolveDefaultForEzWidget(w, spec, initDefaults);
                }
            }
        }
    } else if (wMap) {
        for (const w of serWidgets) {
            const spec = getSpecForEzWidget(w);
            const mEntry = getMapValForEzWidget(wMap, w);
            if (mEntry.found) {
                const mapRes = normalizeEzRestoredWidgetValue(mEntry.value, w, spec);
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
            const spec = getSpecForEzWidget(w);
            while (vIdx < oldVals.length && oldVals[vIdx] === null && oldVals.length - vIdx > serWidgets.length - wIdx) {
                vIdx++;
            }
            const cand = vIdx < oldVals.length ? oldVals[vIdx] : undefined;
            const remWidgets = serWidgets.length - wIdx;
            const remVals = oldVals.length - vIdx;
            if (remWidgets > remVals && vIdx < oldVals.length) {
                if (isEzControlAfterGenerateWidget(w) && !isValueValidForEzWidget(cand, w, spec)) {
                    w.value = resolveDefaultForEzWidget(w, spec, initDefaults);
                    continue;
                }
                const isInserted = useStrictNewSet
                    ? EZ_NEW_LORA4_AND_BYPASS_WIDGETS.has(w.name)
                    : (EZ_INSERTED_WIDGET_NAMES.has(w.name) || isEzControlAfterGenerateWidget(w));
                if (isInserted) {
                    w.value = resolveDefaultForEzWidget(w, spec, initDefaults);
                    continue;
                }
                const nextW = serWidgets[wIdx + 1];
                const nextSpec = getSpecForEzWidget(nextW);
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
            const spec = getSpecForEzWidget(w);
            const curRes = normalizeEzRestoredWidgetValue(w.value, w, spec);
            w.value = curRes.valid ? curRes.value : resolveDefaultForEzWidget(w, spec, initDefaults);
        }
    }
    const byName = {};
    for (const w of serWidgets) {
        byName[w.name] = w;
        if (isEzControlAfterGenerateWidget(w)) {
            w.options = w.options || {};
            if (!Array.isArray(w.options.values) || w.options.values.length === 0) {
                w.options.values = [...EZ_CONTROL_AFTER_GENERATE_CHOICES];
            }
            if (!EZ_CONTROL_AFTER_GENERATE_CHOICES.includes(String(w.value || ""))) {
                const mCtrl = getMapValForEzWidget(wMap, w);
                w.value = (mCtrl.found && EZ_CONTROL_AFTER_GENERATE_CHOICES.includes(String(mCtrl.value || "")))
                    ? String(mCtrl.value)
                    : "randomize";
            }
        } else if (w && (w.name === "seed" || w.name === "random_seed" || w.name === "compiler_seed")) {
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
    if (baseNodeType === "EZCinematrixQwenVLTimelineCompiler") {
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

export async function syncAllEzNodesWidgetsWithSchema(resetDefaults = false) {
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

export function buildEzContextMenuItems(targetNode = null) {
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

export function appendEzContextMenuOptions(options, targetNode = null) {
    if (!Array.isArray(options)) return false;
    for (let i = options.length - 1; i >= 0; i--) {
        if (options[i] === undefined) options.splice(i, 1);
    }
    const alreadyAdded = options.some(
        o => o && (o._ezMenuTag === "ez_cinematrix_menu" || (typeof o.content === "string" && o.content.includes("EZ Cinematrix") && o.content.includes("🗺️")))
    );
    if (!alreadyAdded) {
        options.push(null, ...buildEzContextMenuItems(targetNode));
    }
    return options.some(
        o => o && (o._ezMenuTag === "ez_cinematrix_menu" || (typeof o.content === "string" && o.content.includes("EZ Cinematrix") && o.content.includes("🗺️")))
    );
}

let _ezLastCanvasExtraMenuTs = 0;

export function installEzCanvasContextMenuHook() {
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
                if (appendEzContextMenuOptions(opts, null)) {
                    _ezLastCanvasExtraMenuTs = Date.now();
                }
            }
            return opts;
        };
    }
    const origGetNodeMenu = canvasProto.getNodeMenuOptions;
    if (typeof origGetNodeMenu === "function") {
        canvasProto.getNodeMenuOptions = function (node) {
            const opts = origGetNodeMenu.apply(this, arguments);
            if (node && Array.isArray(opts)) {
                const rawT = getEzNodeRawType(node);
                const catT = String(node.category || (node.constructor && node.constructor.category) || "");
                if (rawT.startsWith("EZ") || catT.startsWith("EZ_Cinematrix")) {
                    if (appendEzContextMenuOptions(opts, node)) {
                        node._ezLastExtraMenuTs = Date.now();
                        node._ezLastExtraMenuOpts = opts;
                    }
                }
            }
            return opts;
        };
    }
}

const EZ_DISMISSED_UPDATE_STORAGE_KEY = "ez_cinematrix_dismissed_update_v1";

function getDismissedEzUpdateVersion() {
    try {
        return typeof localStorage !== "undefined" ? String(localStorage.getItem(EZ_DISMISSED_UPDATE_STORAGE_KEY) || "").trim() : "";
    } catch (_err) {
        return "";
    }
}

function setDismissedEzUpdateVersion(verStr) {
    try {
        if (typeof localStorage !== "undefined" && verStr) {
            localStorage.setItem(EZ_DISMISSED_UPDATE_STORAGE_KEY, String(verStr).trim());
        }
    } catch (_err) {
        // Ignore storage restrictions
    }
}

export const EZ_SUITE_UPDATE_STATE = {
    checked: false,
    update_available: false,
    edition: "",
    installed_version: "",
    latest_version: "",
    published_at_utc: "",
    download_url: "https://nordicquantumlabs.com/#vault",
    changelog_summary: [],
    release_notes_summary: "",
    entitled: true,
    auto_shown_for_version: ""
};

export const EZ_UPDATE_BADGE_LABELS = {
    EN: "⬆ UPDATE AVAILABLE",
    SV: "⬆ UPPDATERING FINNS",
    DE: "⬆ UPDATE VERFÜGBAR",
    FR: "⬆ MISE À JOUR DISPO",
    ES: "⬆ ACTUALIZACIÓN DISP.",
    JA: "⬆ 更新あり",
    ZH: "⬆ 有可用更新"
};

export function getEzUpdateBadgeLabel() {
    const baseLbl = EZ_UPDATE_BADGE_LABELS[EZ_ACTIVE_LOCALE] || EZ_UPDATE_BADGE_LABELS.EN;
    const ver = String(EZ_SUITE_UPDATE_STATE.latest_version || "").trim();
    return ver ? `${baseLbl} v${ver}` : baseLbl;
}

export function openEzSuiteUpdateBanner() {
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
        maxWidth: "460px",
        width: "calc(100vw - 40px)",
        background: "#0f172a",
        color: "#f8fafc",
        border: "1px solid rgba(251, 191, 36, 0.55)",
        borderRadius: "10px",
        padding: "16px 18px",
        boxShadow: "0 18px 42px rgba(0, 0, 0, 0.72)",
        fontFamily: "system-ui, -apple-system, sans-serif",
        fontSize: "12.5px"
    });

    const titleRow = document.createElement("div");
    Object.assign(titleRow.style, {
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
        gap: "10px",
        marginBottom: "8px",
        paddingBottom: "8px",
        borderBottom: "1px solid rgba(148, 163, 184, 0.18)"
    });
    const titleEl = document.createElement("strong");
    titleEl.style.color = "#fbbf24";
    titleEl.style.fontSize = "13.5px";
    titleEl.textContent = `${getEzUpdateBadgeLabel()} · ${EZ_SUITE_UPDATE_STATE.edition || "SUITE"}`;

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

    const metaEl = document.createElement("div");
    metaEl.style.color = "#94a3b8";
    metaEl.style.fontFamily = "ui-monospace, SFMono-Regular, Menlo, monospace";
    metaEl.style.fontSize = "11.5px";
    metaEl.style.marginBottom = "10px";
    const instV = EZ_SUITE_UPDATE_STATE.installed_version ? `v${EZ_SUITE_UPDATE_STATE.installed_version}` : "current";
    const latV = EZ_SUITE_UPDATE_STATE.latest_version ? `v${EZ_SUITE_UPDATE_STATE.latest_version}` : "latest";
    const pubDate = EZ_SUITE_UPDATE_STATE.published_at_utc ? ` · ${String(EZ_SUITE_UPDATE_STATE.published_at_utc).slice(0, 10)}` : "";
    metaEl.textContent = `EZ Cinematrix (${instV} → ${latV})${pubDate}`;

    const notesWrap = document.createElement("div");
    notesWrap.style.marginBottom = "12px";
    const notesArr = Array.isArray(EZ_SUITE_UPDATE_STATE.changelog_summary)
        ? EZ_SUITE_UPDATE_STATE.changelog_summary.filter((x) => String(x || "").trim())
        : [];
    if (notesArr.length > 0) {
        const ul = document.createElement("ul");
        Object.assign(ul.style, {
            margin: "0",
            paddingLeft: "18px",
            color: "#e2e8f0",
            lineHeight: "1.5"
        });
        notesArr.slice(0, 6).forEach((line) => {
            const li = document.createElement("li");
            li.style.marginBottom = "4px";
            li.textContent = String(line);
            ul.appendChild(li);
        });
        notesWrap.appendChild(ul);
    } else if (EZ_SUITE_UPDATE_STATE.release_notes_summary) {
        const p = document.createElement("div");
        p.style.color = "#e2e8f0";
        p.style.lineHeight = "1.45";
        p.textContent = String(EZ_SUITE_UPDATE_STATE.release_notes_summary);
        notesWrap.appendChild(p);
    }

    const actionsRow = document.createElement("div");
    Object.assign(actionsRow.style, {
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
        flexWrap: "wrap",
        gap: "8px"
    });
    const rawHref = String(EZ_SUITE_UPDATE_STATE.download_url || "").trim();
    const safeHref = /^https:\/\/[^\s"'<>]+$/i.test(rawHref)
        ? rawHref
        : (EZ_SUITE_UPDATE_STATE.edition === "FREEMIUM"
            ? "https://github.com/NordicQuantumLabs/ez_cinematrix_freemium/releases/latest"
            : "https://nordicquantumlabs.com/#vault");
    const dlLink = document.createElement("a");
    dlLink.href = safeHref;
    dlLink.target = "_blank";
    dlLink.rel = "noopener noreferrer";
    const isFree = String(EZ_SUITE_UPDATE_STATE.edition || "").toUpperCase() === "FREEMIUM";
    dlLink.textContent = EZ_ACTIVE_LOCALE === "SV"
        ? (isFree ? "⬇ Öppna GitHub Releases" : "⬇ Öppna Kundportal & Ladda ner")
        : (isFree ? "⬇ Open GitHub Releases" : "⬇ Open Customer Vault & Download");
    Object.assign(dlLink.style, {
        display: "inline-block",
        background: "#fbbf24",
        color: "#0f172a",
        fontWeight: "700",
        textDecoration: "none",
        padding: "7px 13px",
        borderRadius: "6px",
        fontSize: "12px",
        whiteSpace: "nowrap"
    });

    const dismissBtn = document.createElement("button");
    dismissBtn.type = "button";
    dismissBtn.textContent = EZ_ACTIVE_LOCALE === "SV" ? `Påminn ej om ${latV}` : `Dismiss for ${latV}`;
    Object.assign(dismissBtn.style, {
        background: "transparent",
        border: "1px solid rgba(148, 163, 184, 0.3)",
        color: "#cbd5e1",
        borderRadius: "6px",
        cursor: "pointer",
        padding: "6px 10px",
        fontSize: "11.5px",
        whiteSpace: "nowrap"
    });
    dismissBtn.addEventListener("click", () => {
        if (EZ_SUITE_UPDATE_STATE.latest_version) {
            setDismissedEzUpdateVersion(EZ_SUITE_UPDATE_STATE.latest_version);
        }
        banner.remove();
    });

    const footerHint = document.createElement("div");
    footerHint.style.color = "#64748b";
    footerHint.style.fontSize = "10.5px";
    footerHint.style.marginTop = "10px";
    footerHint.textContent = "Opt-out: EZ_DISABLE_UPDATE_CHECK=1";

    actionsRow.appendChild(dlLink);
    actionsRow.appendChild(dismissBtn);
    banner.appendChild(titleRow);
    banner.appendChild(metaEl);
    banner.appendChild(notesWrap);
    banner.appendChild(actionsRow);
    banner.appendChild(footerHint);
    document.body.appendChild(banner);
    banner.open = true;
}

export async function fetchEzSuiteUpdateStatus() {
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
        EZ_SUITE_UPDATE_STATE.published_at_utc = String(data.published_at_utc || "");
        EZ_SUITE_UPDATE_STATE.download_url = String(data.download_url || "https://nordicquantumlabs.com/#vault");
        EZ_SUITE_UPDATE_STATE.changelog_summary = Array.isArray(data.changelog_summary) ? data.changelog_summary : [];
        EZ_SUITE_UPDATE_STATE.release_notes_summary = String(data.release_notes_summary || "");
        EZ_SUITE_UPDATE_STATE.entitled = data.entitled !== false;
        if (EZ_SUITE_UPDATE_STATE.update_available && app && app.graph && typeof app.graph.setDirtyCanvas === "function") {
            app.graph.setDirtyCanvas(true, true);
        }
        const latVer = EZ_SUITE_UPDATE_STATE.latest_version;
        if (
            EZ_SUITE_UPDATE_STATE.update_available &&
            latVer &&
            latVer !== getDismissedEzUpdateVersion() &&
            EZ_SUITE_UPDATE_STATE.auto_shown_for_version !== latVer
        ) {
            EZ_SUITE_UPDATE_STATE.auto_shown_for_version = latVer;
            setTimeout(() => openEzSuiteUpdateBanner(), 1800);
        }
    } catch (_err) {
        // Silent offline / opt-out resilience
    }
}

