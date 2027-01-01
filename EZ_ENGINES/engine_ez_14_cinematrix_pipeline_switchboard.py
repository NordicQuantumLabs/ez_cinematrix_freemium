# -*- coding: utf-8 -*-
from typing import Any, Dict, List, Tuple

PIPELINE_EXECUTION_MODE_CHOICES: List[str] = [
    "full_studio_image_and_video (Full Studio: Image [03-04] + Video [05-08])",
    "image_only_krea2_studio (Image Only: Run Krea 2 [03-04] — Bypass Video [05-08])",
    "video_only_direct_i2v (Video Only: Run Video [05-08] — Bypass Krea 2 [03-04])",
    "custom_manual_switches (Manual Module Switches Below)",
]

BYPASS_BEHAVIOR_CHOICES: List[str] = [
    "bypass_mode_4 (ComfyUI Bypass — Pass data through node, 0s / 0 VRAM)",
    "mute_mode_2 (ComfyUI Mute — Silence node completely)",
]

SWITCHBOARD_THERMAL_CHOICES: List[str] = [
    "follow_01_canvas_shield (Follow [01] Canvas Thermal Guard — Recommended)",
    "auto_devops_shield (Auto DevOps Shield — GPU 78°C / CPU 85°C + Smart Cool Pause)",
    "cool_quiet_safe (Cool & Safe Anti-Crash — GPU 72°C / CPU 80°C + Active Pacing)",
    "balanced_studio (Balanced Studio — GPU 76°C / CPU 84°C)",
    "turbo_high_ceiling (Turbo — Critical Emergency Stop Only at GPU 83°C / CPU 88°C)",
    "disabled (Disabled — No Thermal Throttling)",
]

SWITCHBOARD_TARGET_NODE_GROUPS: Dict[str, Tuple[str, ...]] = {
    "qwenvl_02": ("EZCinematrixQwenVLTimelineCompiler",),
    "krea2_image_03_04": (
        "EZCinematrixImageModelAndLoraSplitter",
        "EZCinematrixKrea2ThreeStageSampler",
        "EZCinematrixKrea2DualStageSampler",
    ),
    "minimax_video_05_08": (
        "EZCinematrixVideoEngineAndLoraStack",
        "EZCinematrixVideoDirectorAndGuide",
        "EZCinematrixJointAVTemporalSampler",
        "EZCinematrixCinemaVaultPostAndCombine",
    ),
    "suno_music_12": ("EZCinematrixSunoMusicVideoStudio",),
    "omni_reference_13": ("EZCinematrixOmniReferenceLoader",),
    "anatomy_dock_09": ("EZCinematrixNeuralAnatomyContinuityDock",),
    "civitai_hub_10": ("EZCinematrixCivitaiController",),
    "refpack_builder_15": ("EZCinematrixRefPackBuilder",),
    "scene_coverage_16": ("EZCinematrixSceneCoverageAndAngles",),
}


def resolve_switchboard_execution_flags(
    pipeline_execution_mode: str,
    enable_qwenvl_compiler_02: bool = True,
    enable_krea2_image_03_04: bool = True,
    enable_minimax_video_05_08: bool = True,
    enable_suno_music_12: bool = True,
    enable_omni_reference_13: bool = True,
    enable_anatomy_dock_09: bool = True,
    bypass_behavior: str = "bypass_mode_4 (ComfyUI Bypass — Skicka data genom noden, 0s / 0 VRAM)",
    enable_civitai_hub_10: bool = True,
    enable_refpack_builder_15: bool = True,
    enable_scene_coverage_16: bool = True,
) -> Dict[str, Any]:
    raw_mode = str(pipeline_execution_mode or "").strip().lower()
    eff_krea2 = bool(enable_krea2_image_03_04)
    eff_video = bool(enable_minimax_video_05_08)
    resolved_preset = "custom_manual_switches"

    if raw_mode.startswith("image_only") or "endast bild" in raw_mode:
        eff_krea2 = True
        eff_video = False
        resolved_preset = "image_only_krea2_studio"
    elif raw_mode.startswith("video_only") or "endast video" in raw_mode:
        eff_krea2 = False
        eff_video = True
        resolved_preset = "video_only_direct_i2v"
    elif raw_mode.startswith("full_studio") or "full studio" in raw_mode:
        eff_krea2 = True
        eff_video = True
        resolved_preset = "full_studio_image_and_video"

    use_mute = str(bypass_behavior or "").strip().lower().startswith("mute_mode_2")
    inactive_litegraph_mode = 2 if use_mute else 4

    node_modes: Dict[str, int] = {}
    group_states = {
        "qwenvl_02": bool(enable_qwenvl_compiler_02),
        "krea2_image_03_04": bool(eff_krea2),
        "minimax_video_05_08": bool(eff_video),
        "suno_music_12": bool(enable_suno_music_12),
        "omni_reference_13": bool(enable_omni_reference_13),
        "anatomy_dock_09": bool(enable_anatomy_dock_09),
        "civitai_hub_10": bool(enable_civitai_hub_10),
        "refpack_builder_15": bool(enable_refpack_builder_15),
        "scene_coverage_16": bool(enable_scene_coverage_16),
    }
    for grp_key, cls_tuple in SWITCHBOARD_TARGET_NODE_GROUPS.items():
        is_on = group_states.get(grp_key, True)
        lg_mode = 0 if is_on else inactive_litegraph_mode
        for cls_name in cls_tuple:
            node_modes[cls_name] = lg_mode

    return {
        "resolved_preset": resolved_preset,
        "inactive_litegraph_mode": inactive_litegraph_mode,
        "enable_qwenvl_compiler_02": bool(enable_qwenvl_compiler_02),
        "enable_krea2_image_03_04": bool(eff_krea2),
        "enable_minimax_video_05_08": bool(eff_video),
        "enable_suno_music_12": bool(enable_suno_music_12),
        "enable_omni_reference_13": bool(enable_omni_reference_13),
        "enable_anatomy_dock_09": bool(enable_anatomy_dock_09),
        "enable_civitai_hub_10": bool(enable_civitai_hub_10),
        "enable_refpack_builder_15": bool(enable_refpack_builder_15),
        "enable_scene_coverage_16": bool(enable_scene_coverage_16),
        "node_modes": node_modes,
    }


def compile_pipeline_switchboard_state(
    pipeline_execution_mode: str,
    enable_qwenvl_compiler_02: bool = True,
    enable_krea2_image_03_04: bool = True,
    enable_minimax_video_05_08: bool = True,
    enable_suno_music_12: bool = True,
    enable_omni_reference_13: bool = True,
    enable_anatomy_dock_09: bool = True,
    bypass_behavior: str = BYPASS_BEHAVIOR_CHOICES[0],
    thermal_protection_mode: str = SWITCHBOARD_THERMAL_CHOICES[0],
    cinematrix_bus: Dict[str, Any] | None = None,
    enable_civitai_hub_10: bool = True,
    enable_refpack_builder_15: bool = True,
    enable_scene_coverage_16: bool = True,
) -> Tuple[Dict[str, Any], str, Dict[str, Any]]:
    flags = resolve_switchboard_execution_flags(
        pipeline_execution_mode=pipeline_execution_mode,
        enable_qwenvl_compiler_02=enable_qwenvl_compiler_02,
        enable_krea2_image_03_04=enable_krea2_image_03_04,
        enable_minimax_video_05_08=enable_minimax_video_05_08,
        enable_suno_music_12=enable_suno_music_12,
        enable_omni_reference_13=enable_omni_reference_13,
        enable_anatomy_dock_09=enable_anatomy_dock_09,
        bypass_behavior=bypass_behavior,
        enable_civitai_hub_10=enable_civitai_hub_10,
        enable_refpack_builder_15=enable_refpack_builder_15,
        enable_scene_coverage_16=enable_scene_coverage_16,
    )
    updated_bus = dict(cinematrix_bus) if isinstance(cinematrix_bus, dict) else {}
    try:
        from .engine_ez_01_cinematrix_canvas_ingest import (
            resolve_cinematrix_thermal_shield_config,
            _THERMAL_SENTINEL_CACHE,
        )
        tier_str = str(updated_bus.get("hardware_tier", "1"))
        upstream_cfg = updated_bus.get("thermal_shield") if isinstance(updated_bus.get("thermal_shield"), dict) else None
        raw_sw_mode = str(thermal_protection_mode or "").strip().lower()
        is_follow_01 = raw_sw_mode.startswith(("follow_01", "inherit")) or "följ [01]" in raw_sw_mode
        if is_follow_01 and isinstance(upstream_cfg, dict):
            t_cfg = dict(upstream_cfg)
        else:
            cand_cfg = resolve_cinematrix_thermal_shield_config(
                thermal_protection_mode=("auto_devops_shield" if is_follow_01 else thermal_protection_mode),
                tier_id=tier_str,
            )
            if (
                isinstance(upstream_cfg, dict)
                and bool(upstream_cfg.get("enabled", True))
                and bool(cand_cfg.get("enabled", True))
                and float(upstream_cfg.get("trigger_gpu_c", 99.0)) < float(cand_cfg.get("trigger_gpu_c", 99.0))
            ):
                t_cfg = dict(upstream_cfg)
            else:
                t_cfg = cand_cfg
        _THERMAL_SENTINEL_CACHE["active_mode"] = str(t_cfg.get("mode_key", "auto_devops_shield"))
        _THERMAL_SENTINEL_CACHE["active_tier_id"] = str(t_cfg.get("tier_id", tier_str))
        _THERMAL_SENTINEL_CACHE["active_shield_cfg"] = t_cfg
        updated_bus["thermal_protection_mode"] = t_cfg["mode_key"]
        updated_bus["thermal_shield"] = t_cfg
        if isinstance(updated_bus.get("hardware_tier_profile"), dict):
            hp = dict(updated_bus["hardware_tier_profile"])
            hp["thermal_protection_mode"] = t_cfg["mode_key"]
            hp["thermal_shield"] = t_cfg
            updated_bus["hardware_tier_profile"] = hp
    except Exception:
        t_cfg = {"mode_key": "auto_devops_shield", "trigger_gpu_c": 78.0}
    updated_bus["pipeline_switchboard"] = dict(flags)
    updated_bus["bypass_krea2_image"] = not bool(flags["enable_krea2_image_03_04"])
    updated_bus["bypass_minimax_video"] = not bool(flags["enable_minimax_video_05_08"])
    updated_bus["bypass_qwenvl_compiler"] = not bool(flags["enable_qwenvl_compiler_02"])
    updated_bus["bypass_suno_music"] = not bool(flags["enable_suno_music_12"])
    if not bool(flags["enable_suno_music_12"]):
        updated_bus["suno_bypassed"] = True
        updated_bus.pop("suno_music_studio", None)
        updated_bus.pop("suno_wired_active", None)
        updated_bus.pop("suno_direct_audio", None)
        try:
            from .engine_ez_12_cinematrix_suno_music_studio import _ACTIVE_SUNO_SESSION_CACHE
            _ACTIVE_SUNO_SESSION_CACHE["packet"] = None
        except Exception:
            pass
    else:
        updated_bus["suno_bypassed"] = False
    updated_bus["bypass_omni_reference"] = not bool(flags["enable_omni_reference_13"])
    updated_bus["bypass_anatomy_dock"] = not bool(flags["enable_anatomy_dock_09"])
    updated_bus["bypass_civitai_hub"] = not bool(flags["enable_civitai_hub_10"])
    updated_bus["bypass_refpack_builder"] = not bool(flags["enable_refpack_builder_15"])
    _rp_bus_14 = updated_bus.get("h3_refpack_spec") or updated_bus.get("h3_refmod_spec")
    if not isinstance(_rp_bus_14, dict) and isinstance(updated_bus.get("omni_reference_bundle"), dict):
        _rp_bus_14 = updated_bus["omni_reference_bundle"].get("h3_refpack_spec") or updated_bus["omni_reference_bundle"].get("h3_refmod_spec")
    _keep_explicit_ez13_rp_14 = bool(
        (not updated_bus["bypass_omni_reference"])
        and isinstance(_rp_bus_14, dict)
        and bool(_rp_bus_14.get("explicit_ez13_refpack", False))
        and not bool(_rp_bus_14.get("auto_bridged_from_ez15", False))
        and (
            str(_rp_bus_14.get("file", "None") or "None").strip() not in ("", "None")
            or str(_rp_bus_14.get("file_b", "None") or "None").strip() not in ("", "None")
        )
    )
    if updated_bus["bypass_refpack_builder"] and not _keep_explicit_ez13_rp_14:
        updated_bus.pop("h3_refpack_spec", None)
        updated_bus.pop("h3_refmod_spec", None)
        if isinstance(updated_bus.get("omni_reference_bundle"), dict):
            _ob14 = dict(updated_bus["omni_reference_bundle"])
            _ob14["h3_refpack_spec"] = None
            _ob14["h3_refmod_spec"] = None
            _ob14["t2i_free_refpack_mode"] = False
            if bool(_ob14.get("slot1_from_refpack", False)):
                _ob14["master_composite_image"] = None
                _ob14["raw_slot1_fullres"] = None
                _ob14["clean_slot1_image"] = None
                _ob14["slot1_character_ref_image"] = None
                _ob14["has_slot1_image"] = False
                _ob14["slot1_from_refpack"] = False
                if not bool(updated_bus.get("has_direct_01_source_image", False)):
                    updated_bus["ingest_image"] = None
                    updated_bus["has_source_image"] = False
            if bool(_ob14.get("slot2_from_refpack", False)):
                _ob14["slot2_person_image"] = None
                _ob14["slot2_raw_fullres_image"] = None
                _ob14["slot2_face_crop"] = None
                _ob14["slot2_from_refpack"] = False
                updated_bus["ref_image_2_person"] = None
                updated_bus["has_ref_image_2"] = False
            if bool(_ob14.get("slot3_from_refpack", False)):
                _ob14["slot3_clothing_image"] = None
                _ob14["slot3_raw_image"] = None
                _ob14["slot3_from_refpack"] = False
                updated_bus["ref_image_3_clothing"] = None
                updated_bus["has_ref_image_3"] = False
            if bool(_ob14.get("slot4_from_refpack", False)):
                _ob14["slot4_background_image"] = None
                _ob14["slot4_from_refpack"] = False
                updated_bus["ref_image_4_background"] = None
                updated_bus["has_ref_image_4"] = False
            updated_bus["omni_reference_bundle"] = _ob14
    updated_bus["bypass_scene_coverage"] = not bool(flags["enable_scene_coverage_16"])

    badge = lambda ok: "ON" if ok else ("MUTE" if flags["inactive_litegraph_mode"] == 2 else "BYPASS")
    summary = (
        f"[EZ-SWITCHBOARD-14] Mode={flags['resolved_preset']} | Thermal={t_cfg.get('mode_key', 'auto')} ({t_cfg.get('trigger_gpu_c', 78.0):.0f}°C) | "
        f"[02] Qwen3-VL: {badge(flags['enable_qwenvl_compiler_02'])} | "
        f"[03-04] Image: {badge(flags['enable_krea2_image_03_04'])} | "
        f"[05-08] Video: {badge(flags['enable_minimax_video_05_08'])} | "
        f"[09] Anatomy: {badge(flags['enable_anatomy_dock_09'])} | "
        f"[10] Civitai: {badge(flags['enable_civitai_hub_10'])} | "
        f"[12] Suno: {badge(flags['enable_suno_music_12'])} | "
        f"[13] OmniRef: {badge(flags['enable_omni_reference_13'])} | "
        f"[15] RefPack: {badge(flags['enable_refpack_builder_15'])} | "
        f"[16] Angles: {badge(flags['enable_scene_coverage_16'])}"
    )
    ui_payload = {
        "preset": flags["resolved_preset"],
        "summary": summary,
        "flags": flags,
    }
    return updated_bus, summary, ui_payload

