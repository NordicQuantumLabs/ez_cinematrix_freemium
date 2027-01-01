// EZ Cinematrix Core — Shared State, Safe HTML Escaping & Managed Listener Registry
import { app } from "../../../scripts/app.js";
import { api } from "../../../scripts/api.js";

export function ezEscHtml(value) {
    return String(value ?? "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;");
}

const _EZ_MANAGED_LISTENERS = new Map();

export function ezRegisterManagedListener(target, eventName, handler, options = false, key = "") {
    if (!target || typeof target.addEventListener !== "function" || typeof handler !== "function") return () => {};
    const k = key || `${eventName}_${Date.now()}_${Math.random().toString(36).slice(2, 7)}`;
    if (_EZ_MANAGED_LISTENERS.has(k)) {
        const prev = _EZ_MANAGED_LISTENERS.get(k);
        try { prev.target.removeEventListener(prev.eventName, prev.handler, prev.options); } catch (_e) {}
        _EZ_MANAGED_LISTENERS.delete(k);
    }
    target.addEventListener(eventName, handler, options);
    const rec = { target, eventName, handler, options };
    _EZ_MANAGED_LISTENERS.set(k, rec);
    return () => {
        try { target.removeEventListener(eventName, handler, options); } catch (_e) {}
        if (_EZ_MANAGED_LISTENERS.get(k) === rec) _EZ_MANAGED_LISTENERS.delete(k);
    };
}

export function ezUnregisterManagedListener(key) {
    const prev = _EZ_MANAGED_LISTENERS.get(key);
    if (!prev) return;
    try { prev.target.removeEventListener(prev.eventName, prev.handler, prev.options); } catch (_e) {}
    _EZ_MANAGED_LISTENERS.delete(key);
}

export const EZ_GRAPH_RESTORE_STATE = {
    depth: 0,
    untilTs: 0,
};

export function isEzGraphRestoring(node) {
    if (EZ_GRAPH_RESTORE_STATE.depth > 0) return true;
    if (Date.now() < EZ_GRAPH_RESTORE_STATE.untilTs) return true;
    if (node && node._ezRestoringWidgets) return true;
    if (app && app.configuringGraph) return true;
    return false;
}

export const EZ_NODE_DATA_REGISTRY = {};

export const EZ_SUITE_VERSION = "v2.6";
export const EZ_THEME_PALETTE = {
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

export const EZ_NODE_CTORS = {};

export function getEzLiteGraph() {
    if (typeof LiteGraph !== "undefined" && LiteGraph) return LiteGraph;
    if (typeof globalThis !== "undefined" && globalThis.LiteGraph) return globalThis.LiteGraph;
    if (typeof window !== "undefined" && window.LiteGraph) return window.LiteGraph;
    return null;
}

export function getEzNodeRawType(nodeOrType) {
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

export function isEzGraphNodeLike(obj) {
    if (!obj || typeof obj !== "object") return false;
    const rt = getEzNodeRawType(obj);
    if (rt.startsWith("EZ")) return true;
    return typeof obj.connect === "function" || Array.isArray(obj.inputs) || Array.isArray(obj.outputs) || Array.isArray(obj.widgets);
}

export function getEzGraphNodesList(graph) {
    if (!graph) return [];
    if (Array.isArray(graph._nodes)) return graph._nodes;
    if (Array.isArray(graph.nodes)) return graph.nodes;
    return [];
}

export function stripEzEditionSuffix(typeName) {
    return String(typeName || "").replace(/_(?:PRO|Freemium)$/i, "");
}

export function detectEzNodeEdition(nodeOrType) {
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

export function resolveEditionNodeType(baseCls, targetEdition) {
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

export function createEzNodeInstance(targetType) {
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

export function resolveEzPalette(nodeName) {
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


export const EZ_CONTROL_AFTER_GENERATE_CHOICES = ["fixed", "increment", "decrement", "randomize"];

export function isEzControlAfterGenerateWidget(w) {
    if (!w || typeof w.name !== "string") return false;
    const n = w.name.trim().toLowerCase();
    return n === "control_after_generate" || n === "control after generate";
}

export function isSerializableEzWidget(w) {
    if (!w) return false;
    // ComfyUI's built-in seed control widget sets options.serialize = false ONLY to omit it
    // from Python /prompt payloads, while LiteGraph STILL serializes & restores it in workflow
    // widgets_values. Never drop it from serWidgets or saved workflows shift by -1 slot!
    if (isEzControlAfterGenerateWidget(w)) return w.serialize !== false;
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


export function buildViewUrl(filename, subfolder, type) {
    const p = new URLSearchParams({ filename: String(filename || ""), subfolder: String(subfolder || ""), type: String(type || "output") });
    const path = `/view?${p.toString()}&t=${Date.now()}`;
    return (api && typeof api.apiURL === "function") ? api.apiURL(path) : path;
}

export function forwardWheelEventToCanvas(e) {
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

export function installEzGlobalWheelBridge() {
    if (typeof window === "undefined") return;
    ezRegisterManagedListener(window, "wheel", (e) => {
        const t = e && e.target;
        if (!t || typeof t.closest !== "function") return;
        if (t.tagName === "IMG" || t.tagName === "VIDEO" || t.closest(".dom-widget, .comfy-multiline-input, [class*='ez-']")) {
            forwardWheelEventToCanvas(e);
        }
    }, { capture: true, passive: false }, "ez_global_canvas_wheel_bridge");
}

export function forwardRightClickToNode(domEl, node) {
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
