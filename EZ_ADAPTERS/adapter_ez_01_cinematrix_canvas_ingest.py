# -*- coding: utf-8 -*-
from ..EZ_ENGINES.engine_ez_01_cinematrix_canvas_ingest import compute_cinematrix_dual_dimensions, resolve_i2i_source_aspect_dimensions, execute_canvas_ingest_and_pad, _check_canvas_license_active, resolve_cinematrix_hardware_tier_profile, FIXED_ASPECT_RATIOS, RANDOM_ASPECT_RATIO_MODES, THERMAL_SHIELD_PRESETS

import math
import os
import random
import gc
from pathlib import Path
import torch
import numpy as np
from PIL import Image, ImageOps
import folder_paths
import comfy.model_management
import comfy.utils

class EzCinematrixCanvasAdapter:
    """Adapter bridging dynamic aspect ratio math, outpaint padding, and Tier 1-4 hardware profiling."""

    @staticmethod
    def process(generation_mode: str, image_name: str, aspect_ratio: str, base_megapixels: float, final_megapixels: float, multiple: int, outpaint_align_pct: int, random_seed: int, seed_sync_mode: str='individual_per_node (Separate Seeds for [02], [04], [07])', hardware_tier: str='auto_from_devops_tier', thermal_protection_mode: str='auto_devops_shield', optional_image=None, ref_image_2_person=None, ref_image_3_clothing=None, ref_image_4_background=None, cinematrix_bus=None):
        bus = dict(cinematrix_bus) if isinstance(cinematrix_bus, dict) else {}
        eff_thermal = str(thermal_protection_mode or bus.get('thermal_protection_mode') or 'auto_devops_shield')
        tier_profile = resolve_cinematrix_hardware_tier_profile(hardware_tier, thermal_protection_mode=eff_thermal)
        (base_w, base_h, final_w, final_h, resolved_ratio) = compute_cinematrix_dual_dimensions(aspect_ratio, base_megapixels, final_megapixels, multiple, random_seed)
        is_i2i_mode = str(generation_mode or '').strip().upper().startswith('I2I')
        _sb14_01 = {}
        try:
            from ..EZ_ENGINES.engine_ez_13_cinematrix_omni_reference_loader import _detect_graph_switchboard_14_bypass_flags
            _sb14_01 = _detect_graph_switchboard_14_bypass_flags()
        except Exception:
            _sb14_01 = {}
        bypass_omni_01 = bool(bus.get('bypass_omni_reference', False) or _sb14_01.get('bypass_omni_reference', False))
        bypass_refpack_01 = bool(bus.get('bypass_refpack_builder', False) or _sb14_01.get('bypass_refpack_builder', False))
        if bypass_refpack_01:
            bus['bypass_refpack_builder'] = True
            bus.pop('h3_refpack_spec', None)
            bus.pop('h3_refmod_spec', None)
        omni_b = {} if bypass_omni_01 else (dict(bus.get('omni_reference_bundle')) if isinstance(bus.get('omni_reference_bundle'), dict) else {})
        if bypass_refpack_01 and omni_b:
            omni_b['h3_refpack_spec'] = None
            omni_b['h3_refmod_spec'] = None
            omni_b['t2i_free_refpack_mode'] = False
            if bool(omni_b.get('slot1_from_refpack', False)):
                omni_b['master_composite_image'] = None
                omni_b['raw_slot1_fullres'] = None
                omni_b['clean_slot1_image'] = None
                omni_b['slot1_character_ref_image'] = None
                omni_b['has_slot1_image'] = False
                omni_b['slot1_from_refpack'] = False
            if bool(omni_b.get('slot2_from_refpack', False)):
                omni_b['slot2_person_image'] = None
                omni_b['slot2_raw_fullres_image'] = None
                omni_b['slot2_face_crop'] = None
                omni_b['slot2_from_refpack'] = False
                bus['ref_image_2_person'] = None
                bus['has_ref_image_2'] = False
            if bool(omni_b.get('slot3_from_refpack', False)):
                omni_b['slot3_clothing_image'] = None
                omni_b['slot3_raw_image'] = None
                omni_b['slot3_from_refpack'] = False
                bus['ref_image_3_clothing'] = None
                bus['has_ref_image_3'] = False
            if bool(omni_b.get('slot4_from_refpack', False)):
                omni_b['slot4_background_image'] = None
                omni_b['slot4_from_refpack'] = False
                bus['ref_image_4_background'] = None
                bus['has_ref_image_4'] = False
            bus['omni_reference_bundle'] = omni_b
        def _has_real_px(t):
            return isinstance(t, torch.Tensor) and t.numel() > 0 and float(t.detach().abs().max().item()) > 1e-04
        eff_opt_img = optional_image if (is_i2i_mode and _has_real_px(optional_image)) else None
        clean_img_name = str(image_name or '').strip()
        has_disk_name = bool(clean_img_name and not clean_img_name.lower().startswith('none'))
        if is_i2i_mode and eff_opt_img is None and not has_disk_name and omni_b.get('active') and omni_b.get('has_image_slots', True):
            raw_s1 = omni_b.get('raw_slot1_fullres')
            master_comp = omni_b.get('master_composite_image')
            eff_opt_img = master_comp if _has_real_px(master_comp) else (raw_s1 if _has_real_px(raw_s1) else None)
        if is_i2i_mode:
            src_dim_w, src_dim_h = 0, 0
            if _has_real_px(eff_opt_img) and eff_opt_img.ndim >= 3:
                src_dim_h, src_dim_w = int(eff_opt_img.shape[-3]), int(eff_opt_img.shape[-2])
            elif has_disk_name:
                try:
                    img_p = folder_paths.get_annotated_filepath(clean_img_name)
                    with Image.open(img_p) as pil_probe:
                        pil_probe = ImageOps.exif_transpose(pil_probe)
                        src_dim_w, src_dim_h = int(pil_probe.width), int(pil_probe.height)
                except Exception:
                    src_dim_w, src_dim_h = 0, 0
            if src_dim_w >= 16 and src_dim_h >= 16:
                ar_str = str(aspect_ratio or '3:2').strip()
                omni_auto_fmt = str(bus.get('omni_auto_format_mode') or '').strip().lower().startswith('auto_match')
                force_match = ar_str.lower().startswith(('match', 'auto')) or omni_auto_fmt
                src_ar = float(src_dim_w) / max(1.0, float(src_dim_h))
                ui_ar = float(base_w) / max(1.0, float(base_h))
                if force_match or (ar_str == '3:2' and abs(math.log(max(0.05, ui_ar) / max(0.05, src_ar))) > 0.06):
                    (base_w, base_h, final_w, final_h, resolved_ratio) = resolve_i2i_source_aspect_dimensions(src_dim_w, src_dim_h, base_megapixels, final_megapixels, multiple)
        (canvas_img, outpaint_mask) = execute_canvas_ingest_and_pad(generation_mode, image_name, base_w, base_h, outpaint_align_pct, eff_opt_img)
        sync_all_active = str(seed_sync_mode or '').lower().startswith('sync_all')
        has_valid_img = is_i2i_mode and _has_real_px(canvas_img)
        if not is_i2i_mode:
            if isinstance(bus.get('omni_reference_bundle'), dict):
                omni_copy = dict(bus['omni_reference_bundle'])
                omni_copy['master_composite_image'] = None
                omni_copy['raw_slot1_fullres'] = None
                omni_copy['clean_slot1_image'] = None
                omni_copy['slot1_character_ref_image'] = None
                omni_copy['slot2_person_image'] = None
                omni_copy['slot2_raw_fullres_image'] = None
                omni_copy['slot2_face_crop'] = None
                omni_copy['slot3_clothing_image'] = None
                omni_copy['slot3_raw_image'] = None
                omni_copy['slot4_background_image'] = None
                omni_copy['has_image_slots'] = False
                omni_copy['has_inpaint_mask'] = False
                omni_copy['suppressed_by_01_t2i'] = True
                if bypass_refpack_01 or not bool(omni_copy.get('t2i_free_refpack_mode', False)):
                    omni_copy['h3_refpack_spec'] = None
                    omni_copy['h3_refmod_spec'] = None
                    omni_copy['t2i_free_refpack_mode'] = False
                    bus.pop('h3_refpack_spec', None)
                    bus.pop('h3_refmod_spec', None)
                if not omni_copy.get('has_video_scene_template') and omni_copy.get('slot5_reference_video') is None:
                    omni_copy['prompt_directives'] = ''
                bus['omni_reference_bundle'] = omni_copy
            bus.pop('has_ref_image_2', None)
            bus.pop('has_ref_image_3', None)
            bus.pop('has_ref_image_4', None)
            eff_r2 = None
            eff_r3 = None
            eff_r4 = None
        else:
            eff_r2 = ref_image_2_person if _has_real_px(ref_image_2_person) else (omni_b.get('slot2_person_image') if _has_real_px(omni_b.get('slot2_person_image')) else None)
            eff_r3 = ref_image_3_clothing if _has_real_px(ref_image_3_clothing) else (omni_b.get('slot3_clothing_image') if _has_real_px(omni_b.get('slot3_clothing_image')) else None)
            eff_r4 = ref_image_4_background if _has_real_px(ref_image_4_background) else (omni_b.get('slot4_background_image') if _has_real_px(omni_b.get('slot4_background_image')) else None)
        bus.update({'generation_mode': generation_mode, 'canvas_01_executed': True, 'canvas_01_generation_mode': str(generation_mode or ''), 'has_direct_01_source_image': bool(is_i2i_mode and has_disk_name), 'aspect_ratio': resolved_ratio, 'base_width': base_w, 'base_height': base_h, 'final_width': final_w, 'final_height': final_h, 'canvas_seed': int(random_seed), 'master_seed': int(random_seed), 'seed_sync_mode': str(seed_sync_mode), 'sync_all_seeds': bool(sync_all_active), 'hardware_tier': tier_profile['tier_id'], 'hardware_tier_profile': tier_profile, 'thermal_protection_mode': tier_profile.get('thermal_protection_mode', 'auto_devops_shield'), 'thermal_shield': tier_profile.get('thermal_shield', {}), 'has_source_image': bool(has_valid_img), 'ingest_image': canvas_img if has_valid_img else None, 'outpaint_mask': outpaint_mask if has_valid_img else None, 'ref_image_2_person': eff_r2, 'ref_image_3_clothing': eff_r3, 'ref_image_4_background': eff_r4})
        return (canvas_img, outpaint_mask, base_w, base_h, final_w, final_h, bus)
