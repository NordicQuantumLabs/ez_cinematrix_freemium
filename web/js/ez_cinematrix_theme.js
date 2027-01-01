// EZ Cinematrix Core — Modular ComfyUI Web Extension Entry Orchestrator
// Loads cohesive ES feature modules from ./modules/* while registering exactly once in ComfyUI.
import { app } from "../../scripts/app.js";
import { api } from "../../scripts/api.js";
import {
    EZ_SUITE_VERSION,
    EZ_THEME_PALETTE,
    EZ_NODE_CTORS,
    EZ_NODE_DATA_REGISTRY,
    EZ_GRAPH_RESTORE_STATE,
    getEzGraphNodesList,
    stripEzEditionSuffix,
    detectEzNodeEdition,
    resolveEzPalette,
    isEzGraphRestoring,
    isSerializableEzWidget,
    installEzGlobalWheelBridge,
    getEzLiteGraph,
    getEzNodeRawType,
    isEzControlAfterGenerateWidget,
} from "./modules/ez_shared_state.js";
import {
    EZ_ACTIVE_LOCALE,
    EZ_COVERAGE_AUTOWIRE_BTN_I18N,
    EZ_REFPACK_AUTOWIRE_BTN_I18N,
    ezTr,
    ezUi,
    hydrateEzProjectLocalesFromBackend,
    applyEzLocaleToNode,
    applyEzPitchSafeFilterToNode,
    syncEzDemoTextWidgetsForNode,
    EZ_PITCH_SAFE_MODE,
    EZ_SUPPORTED_LOCALES,
    setEzActiveLocale,
    setEzPitchSafeMode,
} from "./modules/ez_i18n_and_locales.js";
import {
    getLocalizedWiringGuide,
    showEzFlowchartModal,
    ensureEz01CanvasIngestReferenceMode,
    syncEz13RefPackFileFromEz15,
    autoBuildStandaloneRefPackRig,
    autoBuildSceneCoverageRig,
    autoBuildAndWireCinematrixSuite,
    mountEzLiveStreamWidget,
    mountEzVaultArchiveHudWidget,
    mountEzKrea2PreviewWidget,
    EZ_OMNI_IMAGE_SLOT_NAMES,
    EZ_OMNI_ALL_SLOT_NAMES,
    EZ_OMNI_UPLOAD_BTN_SPECS,
    syncEzLiveInputMediaFromServer,
    uploadFileToEzNodeSlot,
    openEzThumbnailMediaPicker,
    installEzGlobalMediaSyncAndThumbnailMenu,
    mountEzOmniReferencePreviewStrip,
    mountEzCanvasIngestPreviewCard,
    getCachedEzThumbImage,
    inferEzImageArchFromUnetName,
    inferEzVideoArchFromUnetName,
    isEzImageFilename,
} from "./modules/ez_wiring_and_media.js";
import {
    EZ_CIVITAI_HUB_PUSH_LOCK,
    notifyEzCivitaiHubsOfGraphChange,
    collapseEzCivitaiNativeWidgets,
    mountEzCivitaiControllerWidget,
    ensureEzNodeLocalPriorityNonBlocking,
} from "./modules/ez_civitai_hub.js";
import {
    collapseEzStudioNoteNativeWidgets,
    syncEzSwitchboardToGraph,
    mountEzPipelineSwitchboardWidget,
    mountEzStudioNoteWidget,
    mountEz17PolishHudWidget,
    mountEzSunoStudioHudWidget,
    styleEzSectionHeaderWidget,
    mountEzLoraExtenderWidget,
    hideRawCustomNegativeWidget,
    mountEzQwenNegativePromptToggleWidget,
} from "./modules/ez_studio_huds.js";
import {
    EZ_MULTI_PROMPT_RUNNER_STATE,
    mountEzMultiPromptSequencerWidget,
} from "./modules/ez_multi_prompt_sequencer.js";
import {
    healAndSyncEzNodeWidgets,
    syncAllEzNodesWidgetsWithSchema,
    appendEzContextMenuOptions,
    installEzCanvasContextMenuHook,
    fetchEzSuiteUpdateStatus,
    EZ_SUITE_UPDATE_STATE,
    getEzUpdateBadgeLabel,
    openEzSuiteUpdateBanner,
} from "./modules/ez_widget_healer_and_updater.js";

installEzGlobalWheelBridge();

app.registerExtension({
    name: "EZStudio.CinematrixCore.Theme",
    async setup() {
        if (app && typeof app.loadGraphData === "function" && !app._ezLoadGraphWrapped) {
            app._ezLoadGraphWrapped = true;
            const origLoadGraphData = app.loadGraphData.bind(app);
            app.loadGraphData = function () {
                EZ_GRAPH_RESTORE_STATE.depth++;
                EZ_GRAPH_RESTORE_STATE.untilTs = Math.max(EZ_GRAPH_RESTORE_STATE.untilTs, Date.now() + 1400);
                try {
                    const out = origLoadGraphData.apply(this, arguments);
                    if (out && typeof out.then === "function") {
                        return out.finally(() => {
                            EZ_GRAPH_RESTORE_STATE.depth = Math.max(0, EZ_GRAPH_RESTORE_STATE.depth - 1);
                            EZ_GRAPH_RESTORE_STATE.untilTs = Math.max(EZ_GRAPH_RESTORE_STATE.untilTs, Date.now() + 650);
                        });
                    }
                    EZ_GRAPH_RESTORE_STATE.depth = Math.max(0, EZ_GRAPH_RESTORE_STATE.depth - 1);
                    EZ_GRAPH_RESTORE_STATE.untilTs = Math.max(EZ_GRAPH_RESTORE_STATE.untilTs, Date.now() + 650);
                    return out;
                } catch (err) {
                    EZ_GRAPH_RESTORE_STATE.depth = Math.max(0, EZ_GRAPH_RESTORE_STATE.depth - 1);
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
        const hasRecentTaggedMenu = Boolean(
            node._ezLastExtraMenuTs
            && (Date.now() - node._ezLastExtraMenuTs) < 80
            && Array.isArray(node._ezLastExtraMenuOpts)
            && node._ezLastExtraMenuOpts.some(o => o && o._ezMenuTag === "ez_cinematrix_menu")
        );
        if (hasRecentTaggedMenu) {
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
            const appended = appendEzContextMenuOptions(options, this);
            if (this && typeof this === "object" && appended) {
                this._ezLastExtraMenuTs = Date.now();
                this._ezLastExtraMenuOpts = options;
            }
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
                if (false) {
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
                                if (EZ_MULTI_PROMPT_RUNNER_STATE && EZ_MULTI_PROMPT_RUNNER_STATE.running) return;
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
                                if (EZ_MULTI_PROMPT_RUNNER_STATE && EZ_MULTI_PROMPT_RUNNER_STATE.running) {
                                    if (origModeCb) return origModeCb.apply(this, arguments);
                                    return;
                                }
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
                                            audio_path: d.audio_path || d.source_audio_path || d.master_wav_path || "",
                                            source_audio_path: d.source_audio_path || "",
                                            master_wav_path: d.master_wav_path || "",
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
                if (false) {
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
                    if (w && w.name) {
                        wMap[w.name] = w.value;
                        if (isEzControlAfterGenerateWidget(w)) wMap.control_after_generate = w.value;
                    }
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
            if (localPos && this._ezPitchSafePillBounds && EZ_PITCH_SAFE_MODE) {
                const pb = this._ezPitchSafePillBounds;
                if (localPos[0] >= pb.x && localPos[0] <= pb.x + pb.w && localPos[1] >= pb.y && localPos[1] <= pb.y + pb.h) {
                    setEzPitchSafeMode(false);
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
            if (output && Array.isArray(output.ez_pro_timeline_studio) && output.ez_pro_timeline_studio.length > 0) {
                mountEz17PolishHudWidget(this, output.ez_pro_timeline_studio[0]);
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
            if (false) {
                const opW = getW(nd, "operation_mode");
                const llmW = getW(nd, "enable_llm_polish");
                const opStr = String((opW && opW.value) || "auto_complement_or_standalone").toLowerCase();
                const llmOn = Boolean(llmW && llmW.value === true);
                let hasActive02 = false;
                if (app && app.graph && Array.isArray(app.graph._nodes)) {
                    for (const gn of app.graph._nodes) {
                        if (!gn) continue;
                        const gType = String(gn.type || gn.comfyClass || "");
                        if (gType === "EZCinematrixQwenVLTimelineCompiler") {
                            const gMode = Number(gn.mode || 0);
                            if (gMode !== 2 && gMode !== 4) {
                                hasActive02 = true;
                                break;
                            }
                        }
                    }
                }
                const isComp = opStr.startsWith("complement_polish") || (!opStr.startsWith("standalone_vibe") && hasActive02);
                if (isComp) {
                    if (llmOn) {
                        return { text: "✨ COMPLEMENT [02] + 🧠 LLM", color: "#22d3ee", bg: "rgba(8, 51, 68, 0.95)" };
                    }
                    return { text: "✨ COMPLEMENT [02] POLISH", color: "#34d399", bg: "rgba(6, 78, 59, 0.94)" };
                }
                return { text: "🎬 STANDALONE VIBE-MOVIE", color: "#d8b4fe", bg: "rgba(59, 7, 100, 0.94)" };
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

            if (EZ_PITCH_SAFE_MODE && Number(this._ezPitchSafeFilteredCount || 0) > 0 && this.size[0] > 260) {
                const psText = "🎬 PITCH-SAFE: ON";
                const psW = ctx.measureText(psText).width + 10;
                const psX = leftMostHeaderPillX - psW - 6;
                if (psX > 90) {
                    leftMostHeaderPillX = psX;
                    this._ezPitchSafePillBounds = { x: psX, y: pillY, w: psW, h: pillH };
                    ctx.fillStyle = "rgba(120, 53, 15, 0.96)";
                    ctx.strokeStyle = "#f59e0b";
                    ctx.beginPath();
                    if (ctx.roundRect) {
                        ctx.roundRect(psX, pillY, psW, pillH, 4);
                    } else {
                        ctx.rect(psX, pillY, psW, pillH);
                    }
                    ctx.fill();
                    ctx.stroke();
                    ctx.fillStyle = "#fde68a";
                    ctx.fillText(psText, psX + 5, pillY + 10.5);
                } else {
                    this._ezPitchSafePillBounds = null;
                }
            } else {
                this._ezPitchSafePillBounds = null;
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

