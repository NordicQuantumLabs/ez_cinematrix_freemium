# -*- coding: utf-8 -*-
from ..EZ_ENGINES.engine_ez_03_cinematrix_image_lora_splitter import _get_convrot_hadamard_matrix, _is_anima_name, _is_non_unet_or_video_only_for_image, _is_baked_krea2_turbo_unet, _is_flux_dedistilled_unet, _classify_image_unet_architecture, _resolve_canonical_image_arch_tag, list_dynamic_image_models, list_dynamic_clip_encoders, list_dynamic_vaes, list_dynamic_loras_by_role, apply_krea2_dynamic_shift_patch, _parse_comfy_quant_tensor, _pre_dequantize_convrot_state_dict, _dequantize_rowwise_module_fallback, _ensure_int8_convrot_quant_compat, _load_diffusion_model_convrot_safe, load_and_split_image_models_with_loras, _H4_BASE, _CONVROT_HADAMARD_CACHE

_HUMAN_SUBJECT_HINT_RE_03 = None
def _prompt_has_human_subject_03(prompt_text: str, raw_user_text: str = '', has_char_lora: bool = False, is_non_human_bus: bool = False) -> bool:
    global _HUMAN_SUBJECT_HINT_RE_03
    if has_char_lora:
        return True
    if is_non_human_bus:
        return False
    raw_u = str(raw_user_text or '').strip()
    target_txt = raw_u if raw_u else str(prompt_text or '').strip()
    if not target_txt:
        return False
    if _HUMAN_SUBJECT_HINT_RE_03 is None:
        import re as _re_h03
        _HUMAN_SUBJECT_HINT_RE_03 = _re_h03.compile(
            r'(?i)\b(?:woman|women|man|men|girl|girls|boy|boys|person|people|human|humans|portrait|face|faces|character|characters|'
            r'warrior|knight|elf|orc|wizard|mage|witch|samurai|ninja|soldier|queen|king|princess|prince|lady|gentleman|hero|heroine|'
            r'model|dancer|singer|couple|child|teen|adult|elder|vampire|demon|angel|mermaid|cyborg|android|humanoid|astronaut|pilot|'
            r'detective|doctor|nurse|chef|artist|athlete|student|teacher|bride|groom|mother|father|daughter|son|sister|brother|crowd|'
            r'she|her|hers|he|him|his|1girl|1boy|2girls|2boys|solo\s+female|solo\s+male|'
            r'kvinna|kvinnor|flicka|pojke|karaktär|krigare|ansikte|porträtt|människa|personer)\b'
        )
    return bool(_HUMAN_SUBJECT_HINT_RE_03.search(target_txt))

import json
import math
import os
import gc
import torch
import folder_paths
import comfy.sd
import comfy.utils
import comfy.model_management
import comfy.model_sampling
import comfy.ops

class EzCinematrixImageLoaderAdapter:
    """Adapter orchestrating dynamic model loading, Stage 1/2 LoRA splitting, and CLIP encoding."""

    @staticmethod
    def execute_hub(unet_name, clip_name, clip_type, vae_name, stop_at_clip_layer, sampling_mode, style_lora_1, style_strength_1, style_lora_2, style_strength_2, style_lora_3, style_strength_3, turbo_acceleration_lora_LOCKED, turbo_strength, positive_prompt='', negative_prompt='', style_clip_strength_1=1.0, style_clip_strength_2=1.0, style_clip_strength_3=1.0, style_lora_4='None', style_strength_4=0.4, style_clip_strength_4=0.35, enable_style_lora_1=True, enable_style_lora_2=True, enable_style_lora_3=True, enable_style_lora_4=True, enable_turbo_lora=True, cinematrix_bus=None, image_model_spec=None, image_lora_spec=None, remote_hub_mode='local_priority', **_extra_kwargs):
        bus = dict(cinematrix_bus) if isinstance(cinematrix_bus, dict) else {}
        hub_override = str(remote_hub_mode or 'local_priority').strip().lower().startswith('hub_override')
        m_spec = image_model_spec if isinstance(image_model_spec, dict) else None
        l_spec = image_lora_spec if isinstance(image_lora_spec, dict) else None
        local_arch_03 = _resolve_canonical_image_arch_tag(str(unet_name or ''), str(clip_type or 'krea2'))
        has_local_unet = bool(unet_name and str(unet_name).strip() not in ('', 'None'))
        had_initial_local_unet = has_local_unet
        m_spec_arch_mismatch = False
        if isinstance(m_spec, dict):
            if str(m_spec.get('modality', 'IMAGE')).upper() != 'IMAGE':
                raise ValueError('[EZ-MODALITY-LOCK] Video-checkpoint får EJ skickas till EZ [03] Image Loader!')
            spec_unet = str(m_spec.get('unet_name', 'None') or 'None').strip()
            has_spec_unet = bool(spec_unet and spec_unet != 'None' and (not _is_non_unet_or_video_only_for_image(spec_unet)))
            spec_arch_hint = str(m_spec.get('clip_type') or m_spec.get('architecture') or 'krea2')
            spec_arch_03 = _resolve_canonical_image_arch_tag(spec_unet if has_spec_unet else spec_arch_hint, spec_arch_hint)
            m_spec_arch_mismatch = bool((not hub_override) and has_local_unet and spec_arch_03 and local_arch_03 and spec_arch_03 != local_arch_03)
            if has_spec_unet:
                if hub_override or (not has_local_unet):
                    tag_im = 'HUB-OVERRIDE' if hub_override else 'HUB-FALLBACK'
                    print(f'[EZ-03-{tag_im}] 🌐 Använder Bild-UNet från [10]: {spec_unet}')
                    unet_name = spec_unet
                    if m_spec.get('clip_type'):
                        clip_type = str(m_spec['clip_type'])
                    local_arch_03 = _resolve_canonical_image_arch_tag(str(unet_name or ''), str(clip_type or 'krea2'))
                    m_spec_arch_mismatch = False
                elif str(unet_name).strip() != spec_unet:
                    print(f'[EZ-03-LOCAL-PRIORITY] 🛡️ Behåller lokal Bild-UNet "{unet_name}" (ignorerar [10] "{spec_unet}")')
            if m_spec_arch_mismatch:
                print(f'[EZ-03-ARCH-GUARD] 🛡️ [03] kör "{local_arch_03}" medan [10] skickade "{spec_arch_03}" -> Blockerar inkompatibel CLIP/VAE från [10]!')
            else:
                if (not clip_name or clip_name == 'None') and m_spec.get('clip_name') and (m_spec['clip_name'] != 'None'):
                    clip_name = str(m_spec['clip_name'])
                if (not vae_name or vae_name == 'None') and m_spec.get('vae_name') and (m_spec['vae_name'] != 'None'):
                    vae_name = str(m_spec['vae_name'])
        raw_style_pairs = [
            (style_lora_1, style_strength_1, style_clip_strength_1),
            (style_lora_2, style_strength_2, style_clip_strength_2),
            (style_lora_3, style_strength_3, style_clip_strength_3),
            (style_lora_4, style_strength_4, style_clip_strength_4),
        ]
        slot_enables = [bool(enable_style_lora_1), bool(enable_style_lora_2), bool(enable_style_lora_3), bool(enable_style_lora_4)]
        for extra_idx in range(5, 13):
            ex_lora = _extra_kwargs.get(f'style_lora_{extra_idx}', 'None')
            ex_str = float(_extra_kwargs.get(f'style_strength_{extra_idx}', 0.5))
            ex_clip = float(_extra_kwargs.get(f'style_clip_strength_{extra_idx}', 0.5))
            ex_en = bool(_extra_kwargs.get(f'enable_style_lora_{extra_idx}', True))
            raw_style_pairs.append((ex_lora, ex_str, ex_clip))
            slot_enables.append(ex_en)
        turbo_enabled = bool(enable_turbo_lora)
        trig_extra = ''
        if isinstance(l_spec, dict):
            if str(l_spec.get('modality', 'IMAGE')).upper() != 'IMAGE':
                raise ValueError('[EZ-MODALITY-LOCK] Video-LoRA får EJ skickas till EZ [03] Image Loader!')
            l_arch_hint = str(l_spec.get('architecture') or '')
            l_arch_03 = _resolve_canonical_image_arch_tag(l_arch_hint, l_arch_hint or 'krea2') if l_arch_hint else local_arch_03
            l_spec_arch_mismatch = bool((not hub_override) and has_local_unet and (m_spec_arch_mismatch or (l_arch_03 and local_arch_03 and l_arch_03 != local_arch_03)))
            if l_spec_arch_mismatch:
                print(f'[EZ-03-ARCH-GUARD] 🛡️ [03] kör "{local_arch_03}" medan [10] LoRA-spec är "{l_arch_03}" -> Ignorerar [10]:s inkompatibla LoRAs, Turbo-LoRA och trigger-ord!')
            else:
                allow_hub_lora_fallback = (not hub_override) and (not had_initial_local_unet)
                spec_loras = l_spec.get('style_loras') if isinstance(l_spec.get('style_loras'), list) else []
                spec_enables = l_spec.get('style_enables') if isinstance(l_spec.get('style_enables'), list) else [True] * len(raw_style_pairs)
                merged_sloras = list(raw_style_pairs)
                any_spec_applied = False
                for idx in range(min(len(raw_style_pairs), len(spec_loras))):
                    it = spec_loras[idx]
                    if not (isinstance(it, (list, tuple)) and len(it) >= 2):
                        continue
                    rem_name = str(it[0] or 'None').strip()
                    rem_en = bool(spec_enables[idx]) if idx < len(spec_enables) else True
                    if not rem_en or rem_name in ('', 'None'):
                        continue
                    rem_pair = (rem_name, float(it[1]), float(it[2]) if len(it) >= 3 else float(it[1]))
                    loc_name = str(raw_style_pairs[idx][0] or 'None').strip()
                    has_loc = loc_name not in ('', 'None')
                    if hub_override:
                        merged_sloras[idx] = rem_pair
                        slot_enables[idx] = True
                        any_spec_applied = True
                        print(f'[EZ-03-HUB-OVERRIDE] 🌐 [10] Recipe Hub styr Style-LoRA Slot {idx + 1}: {rem_name} ({rem_pair[1]:.2f})')
                    elif allow_hub_lora_fallback and (not has_loc) and slot_enables[idx]:
                        merged_sloras[idx] = rem_pair
                        any_spec_applied = True
                        print(f'[EZ-03-HUB-FALLBACK] 🌐 Fyller tom Style-LoRA Slot {idx + 1} från [10]: {rem_name} ({rem_pair[1]:.2f})')
                    elif has_loc and loc_name != rem_name:
                        print(f'[EZ-03-LOCAL-PRIORITY] 🛡️ Behåller lokal Style-LoRA Slot {idx + 1} "{loc_name}" (ignorerar [10] "{rem_name}")')
                raw_style_pairs = merged_sloras
                rem_turbo = str(l_spec.get('turbo_lora') or 'None').strip()
                rem_turbo_en = bool(l_spec.get('enable_turbo_lora', True))
                loc_turbo = str(turbo_acceleration_lora_LOCKED or 'None').strip()
                if rem_turbo_en and rem_turbo not in ('', 'None'):
                    if hub_override or (allow_hub_lora_fallback and loc_turbo in ('', 'None') and turbo_enabled):
                        turbo_acceleration_lora_LOCKED = rem_turbo
                        turbo_enabled = True
                        turbo_strength = float(l_spec.get('turbo_strength', turbo_strength))
                        any_spec_applied = True
                if any_spec_applied or hub_override:
                    trig_extra = str(l_spec.get('trigger_words', '') or '').strip()
        style_pairs = []
        for idx_s, sp in enumerate(raw_style_pairs):
            is_on = slot_enables[idx_s] if idx_s < len(slot_enables) else True
            if not is_on:
                if sp[0] and sp[0] != 'None':
                    print(f"[EZ-03-BYPASS] 🔇 Style LoRA {idx_s + 1} Bypassed (OFF): {sp[0]}")
                style_pairs.append(('None', 0.0, 0.0))
            else:
                style_pairs.append(sp)
        if not turbo_enabled:
            if turbo_acceleration_lora_LOCKED and turbo_acceleration_lora_LOCKED != 'None':
                print(f"[EZ-03-BYPASS] 🔇 Image Turbo LoRA Bypassed (OFF): {turbo_acceleration_lora_LOCKED}")
            turbo_acceleration_lora_LOCKED = 'None'
            turbo_strength = 0.0
        w = int(bus.get('base_width', 1248) or 1248)
        h = int(bus.get('base_height', 832) or 832)
        tier_prof = dict(bus.get('hardware_tier_profile', {})) if isinstance(bus.get('hardware_tier_profile'), dict) else {}
        is_nsfw = not str(bus.get('content_rating_mode', 'Uncensored')).strip().lower().startswith('sfw')
        if not is_nsfw:
            nsfw_lora_pat = (
                'nsfw', 'xxx', 'mysticxxx', 'nude', 'naked', 'sex', 'erotic', 'hentai', 'porn',
                'cum', 'boob', 'tit', 'pussy', 'vag_', '_vag', 'vulva', 'labia', 'vagina',
                'genital', 'clit', 'penis', 'anal', 'nipple', 'areola', 'underboob',
                'blowjob', 'fuck', 'slut', 'lewd',
            )
            filtered_pairs = []
            for lp in style_pairs:
                ln_low = str(lp[0] or '').lower()
                if any((tok in ln_low for tok in nsfw_lora_pat)):
                    print(f"[EZ-SFW-GUARD] 🛡️ SFW-läge aktivt i [03] -> Inaktiverar NSFW/Anatomi Bild-LoRA: {lp[0]}")
                    filtered_pairs.append(('None', 0.0, 0.0))
                else:
                    filtered_pairs.append(lp)
            style_pairs = filtered_pairs
            if any((tok in trig_extra.lower() for tok in nsfw_lora_pat)):
                trig_extra = ''
        raw_bus_style = str(bus.get('style_target', '') or '').strip().lower()
        raw_bus_age = str(bus.get('subject_1_age', '') or '').strip()
        live_qwen_style = ''
        live_qwen_age = ''
        try:
            from .adapter_ez_02_cinematrix_qwenvl_timeline import _ACTIVE_QWENVL_SCENE_STATE
            if isinstance(_ACTIVE_QWENVL_SCENE_STATE, dict):
                live_qwen_style = str(_ACTIVE_QWENVL_SCENE_STATE.get('style_target', '') or '').strip().lower()
                live_qwen_age = str(_ACTIVE_QWENVL_SCENE_STATE.get('subject_1_age', '') or '').strip()
        except Exception:
            pass
        try:
            from server import PromptServer
            ps = getattr(PromptServer, 'instance', None)
            pq = getattr(ps, 'prompt_queue', None) if ps is not None else None
            running = getattr(pq, 'currently_running', None) if pq is not None else None
            if isinstance(running, dict) and len(running) > 0:
                active_item = next(iter(running.values()))
                p_graph = active_item[2] if isinstance(active_item, (list, tuple)) and len(active_item) > 2 and isinstance(active_item[2], dict) else None
                if isinstance(p_graph, dict):
                    for n_def in p_graph.values():
                        if isinstance(n_def, dict) and ('QwenVL' in str(n_def.get('class_type', '')) or 'EZ_02' in str(n_def.get('class_type', ''))):
                            n_in = n_def.get('inputs') if isinstance(n_def.get('inputs'), dict) else {}
                            cand_st = str(n_in.get('style_target', '') or '').strip().lower()
                            if cand_st and not isinstance(n_in.get('style_target'), list) and cand_st not in ('random', 'custom'):
                                live_qwen_style = cand_st
                            cand_age = str(n_in.get('custom_subject_1_age', '') or '').strip() or str(n_in.get('subject_1_age', '') or '').strip()
                            if cand_age and not isinstance(n_in.get('subject_1_age'), list):
                                live_qwen_age = cand_age
                            break
        except Exception:
            pass
        if live_qwen_style:
            raw_bus_style = live_qwen_style
        if live_qwen_age:
            raw_bus_age = live_qwen_age
        style_low = raw_bus_style or 'realism'
        if style_low.startswith('original'):
            style_low = 'original'
        import re
        from ..EZ_ENGINES.engine_ez_02_cinematrix_qwenvl_timeline import (
            _parse_subject_age_years,
            _build_age_authority_profile,
            _extract_prompt_morphology_profile,
            get_negative_prompt_entry,
            sanitize_modern_dit_negative_prompt,
        )
        eff_pos = str(positive_prompt or '').strip() or str(bus.get('krea2_image_prompt', '') or '').strip()
        raw_user_03 = str(bus.get('raw_user_scene_input', '') or '').strip()
        morph_03 = _extract_prompt_morphology_profile(raw_user_03 if raw_user_03 else eff_pos)
        has_orc_tusks_03 = bool(morph_03['has_tusks'])
        if not has_orc_tusks_03 and eff_pos:
            eff_pos = re.sub(r'(?i)^Featuring\s+a\s+orc\s+warrior\s+with\s+deep\s+crimson-red\s+skin\s+and\s+two\s+sharp\s+protruding\s+white\s+lower-jaw\s+tusks[^,]*,\s*', '', eff_pos).strip()
        age_years = int(bus.get('subject_1_age_num') or _parse_subject_age_years(raw_bus_age or '25-year-old'))
        age_prof_03 = _build_age_authority_profile(raw_bus_age or f'{age_years}-year-old', has_orc_tusks=has_orc_tusks_03, style_target=style_low, tusk_descriptor=morph_03['feat_desc'])
        unscaled_style_pairs = list(style_pairs)
        from ..EZ_ENGINES.engine_ez_03_cinematrix_image_lora_splitter import (
            scale_style_loras_for_target,
            inspect_image_lora_role_and_trigger,
            parse_lora_trigger_config,
        )
        style_pairs = scale_style_loras_for_target(unscaled_style_pairs, style_low, age_years=age_years, has_orc_tusks=has_orc_tusks_03)
        trig_cfg_03 = parse_lora_trigger_config(_extra_kwargs.get('lora_trigger_config', '{}'))
        local_char_triggers = []
        muted_triggers_03 = []
        active_char_loras = []
        for slot_i0, sp_item in enumerate(style_pairs):
            slot_key = str(slot_i0 + 1)
            if isinstance(sp_item, (list, tuple)) and len(sp_item) >= 2 and sp_item[0] and sp_item[0] != 'None' and (abs(float(sp_item[1])) > 1e-05 or (len(sp_item) >= 3 and abs(float(sp_item[2])) > 1e-05)):
                r_inf = inspect_image_lora_role_and_trigger(sp_item[0])
                if r_inf['is_character_lora']:
                    active_char_loras.append(str(sp_item[0]))
                slot_tcfg = trig_cfg_03.get(slot_key)
                trig_enabled = bool(slot_tcfg['enabled']) if isinstance(slot_tcfg, dict) else True
                custom_trig = str(slot_tcfg.get('trigger') or '').strip(' ,;') if isinstance(slot_tcfg, dict) else ''
                tw_cand = custom_trig or str(r_inf.get('trigger_word') or '').strip()
                if not trig_enabled:
                    if tw_cand:
                        muted_triggers_03.append(f"S{slot_key}:{tw_cand}")
                    continue
                if tw_cand and (is_nsfw or not any((nt in tw_cand.lower() for nt in ('nsfw', 'xxx', 'nude', 'naked', 'sex', 'erotic', 'hentai', 'porn')))):
                    if all((tw_cand.lower() != ex.lower() for ex in local_char_triggers)):
                        local_char_triggers.append(tw_cand)
        if turbo_acceleration_lora_LOCKED and turbo_acceleration_lora_LOCKED != 'None' and abs(float(turbo_strength)) > 1e-05:
            turbo_tcfg = trig_cfg_03.get('turbo')
            if isinstance(turbo_tcfg, dict) and bool(turbo_tcfg.get('enabled', False)):
                t_info = inspect_image_lora_role_and_trigger(turbo_acceleration_lora_LOCKED)
                t_cand = str(turbo_tcfg.get('trigger') or t_info.get('trigger_word') or '').strip(' ,;')
                if t_cand and all((t_cand.lower() != ex.lower() for ex in local_char_triggers)):
                    local_char_triggers.append(t_cand)
        if muted_triggers_03:
            print(f"[EZ-03-TRIGGER-OFF] 🔇 Trigger-ord inaktiverade av användaren: {', '.join(muted_triggers_03)}")
        if local_char_triggers:
            print(f"[EZ-03-CHAR-TRIGGER] 🧬 Aktiva LoRA Trigger-ord: {', '.join(local_char_triggers)}")
        elif active_char_loras:
            print(f"[EZ-03-CHAR-ALWAYS-ON] ⚡ Trigger-Free Always-On Karaktärs-LoRA aktiv: {', '.join(active_char_loras)} (0-Token viktbias & 100% styrkelås aktivt)")
        bus['character_lora_triggers'] = list(local_char_triggers)
        bus['has_character_lora'] = bool(len(active_char_loras) > 0)
        combined_trigs_03 = []
        for t_raw in ([trig_extra] + local_char_triggers):
            t_s = str(t_raw or '').strip(' ,')
            if t_s and all((t_s.lower() != c.lower() for c in combined_trigs_03)):
                combined_trigs_03.append(t_s)
        effective_img_trig_str = ', '.join(combined_trigs_03)
        neg_fb_03 = get_negative_prompt_entry('IMAGE_NEGATIVE', 'fallback')
        neg_sfw_03 = '' if is_nsfw else get_negative_prompt_entry('IMAGE_NEGATIVE', 'sfw_extra')
        default_core_neg = ', '.join([p for p in (neg_sfw_03, neg_fb_03) if p])
        if eff_pos and combined_trigs_03:
            missing_trigs_03 = [t_c for t_c in combined_trigs_03 if t_c.lower() not in eff_pos.lower()]
            if missing_trigs_03:
                eff_pos = f"{', '.join(missing_trigs_03)}, {eff_pos}".strip(', ')
        if has_orc_tusks_03 and eff_pos and ('tusk' not in eff_pos[:320].lower()) and morph_03['feat_desc']:
            eff_pos = f"Featuring {morph_03['feat_desc']}, {eff_pos}"
        resolved_arch_03 = _resolve_canonical_image_arch_tag(unet_name, clip_type)
        (is_pony_mode, is_illustrious_mode, is_sdxl_base_mode, is_sdxl_any_mode) = _classify_image_unet_architecture(unet_name, clip_type)
        if resolved_arch_03 == 'illustrious':
            (is_illustrious_mode, is_sdxl_any_mode) = (True, True)
        elif resolved_arch_03 == 'pony':
            (is_pony_mode, is_sdxl_any_mode) = (True, True)
        elif resolved_arch_03 == 'sdxl':
            (is_sdxl_base_mode, is_sdxl_any_mode) = (True, True)
        is_flux_mode = (resolved_arch_03 == 'flux')
        is_moss_mode = (resolved_arch_03 == 'moss_image')
        is_minimax_img_mode = (resolved_arch_03 == 'minimax_image')
        is_anima_mode = (resolved_arch_03 == 'anima')
        is_flux_dedistilled_03 = bool(is_flux_mode and _is_flux_dedistilled_unet(unet_name))
        is_flux_schnell_03 = bool(is_flux_mode and (not is_flux_dedistilled_03) and 'schnell' in str(unet_name or '').lower())
        clip_type = resolved_arch_03 if resolved_arch_03 in ('krea2', 'flux', 'moss_image', 'minimax_image', 'anima', 'qwen_image', 'illustrious', 'pony', 'sdxl') else clip_type
        is_baked_krea_turbo = (not is_sdxl_any_mode) and (not is_moss_mode) and (not is_minimax_img_mode) and (not is_anima_mode) and (not is_flux_dedistilled_03) and _is_baked_krea2_turbo_unet(unet_name)
        is_baked_sdxl_turbo = bool(is_sdxl_any_mode and _is_baked_krea2_turbo_unet(unet_name))
        if is_sdxl_any_mode and turbo_acceleration_lora_LOCKED and turbo_acceleration_lora_LOCKED != 'None':
            t_low_03 = str(turbo_acceleration_lora_LOCKED).lower()
            if any((dk in t_low_03 for dk in ('krea', 'flux', 'qwen', 'snofs', 'raw_to_turbo', 'moss'))) or _is_anima_name(t_low_03):
                print(f'[EZ-03-{resolved_arch_03.upper()}] 🛡️ Kopplar ur DiT Turbo-LoRA "{os.path.basename(str(turbo_acceleration_lora_LOCKED))}" vid körning av {resolved_arch_03.upper()} (använd Single-Stage eller dmd2_sdxl_4step_lora).')
                turbo_acceleration_lora_LOCKED = 'None'
                turbo_strength = 0.0
        elif is_anima_mode and turbo_acceleration_lora_LOCKED and turbo_acceleration_lora_LOCKED != 'None':
            t_low_03 = str(turbo_acceleration_lora_LOCKED).lower()
            if not _is_anima_name(t_low_03):
                print(f'[EZ-03-ANIMA] 🛡️ Kopplar ur inkompatibel Turbo-LoRA "{os.path.basename(str(turbo_acceleration_lora_LOCKED))}" vid körning av Anima (Single-Stage ER-SDE/Simple CFG 4.5).')
                turbo_acceleration_lora_LOCKED = 'None'
                turbo_strength = 0.0
        elif is_moss_mode and turbo_acceleration_lora_LOCKED and turbo_acceleration_lora_LOCKED != 'None':
            t_low_03 = str(turbo_acceleration_lora_LOCKED).lower()
            if ('moss' not in t_low_03 and 'lodestone' not in t_low_03) or any((st in t_low_03 for st in ('sdxl', 'pony', 'illustrious', 'ilxl', 'noobai'))):
                print(f'[EZ-03-MOSS-IMAGE] 🛡️ Kopplar ur inkompatibel Turbo-LoRA "{os.path.basename(str(turbo_acceleration_lora_LOCKED))}" vid körning av MOSS-Image (Single-Stage Euler/Simple CFG 3.0).')
                turbo_acceleration_lora_LOCKED = 'None'
                turbo_strength = 0.0
        elif is_minimax_img_mode and turbo_acceleration_lora_LOCKED and turbo_acceleration_lora_LOCKED != 'None':
            t_low_03 = str(turbo_acceleration_lora_LOCKED).lower()
            if 'minimax' not in t_low_03 and 'h3' not in t_low_03:
                print(f'[EZ-03-MINIMAX-IMAGE] 🛡️ Kopplar ur inkompatibel Turbo-LoRA "{os.path.basename(str(turbo_acceleration_lora_LOCKED))}" vid körning av MiniMax-H3 Image (nativ 6-stegs CFG 1.0).')
                turbo_acceleration_lora_LOCKED = 'None'
                turbo_strength = 0.0
        elif is_flux_mode and turbo_acceleration_lora_LOCKED and turbo_acceleration_lora_LOCKED != 'None':
            t_low_03 = str(turbo_acceleration_lora_LOCKED).lower()
            if any((dk in t_low_03 for dk in ('krea', 'raw_to_turbo', 'snofs', 'qwen', 'dmd2', 'sdxl', 'pony', 'illustrious', 'moss', 'auraflow', 'lodestone', 'minimax', 'h3'))) or _is_anima_name(t_low_03):
                print(f'[EZ-03-FLUX-AUTO] 🛡️ Kopplar ur inkompatibel Turbo-LoRA "{os.path.basename(str(turbo_acceleration_lora_LOCKED))}" vid körning av FLUX.1.')
                turbo_acceleration_lora_LOCKED = 'None'
                turbo_strength = 0.0
        if is_baked_krea_turbo:
            if turbo_acceleration_lora_LOCKED and turbo_acceleration_lora_LOCKED != 'None' and (abs(float(turbo_strength)) > 1e-05):
                print(f'[EZ-03-TURBO-GUARD] ⚡ Bild-UNet "{os.path.basename(str(unet_name))}" har redan inbakad Turbo-destillering -> kopplar ur extern Stage-2 Turbo-LoRA ({float(turbo_strength):.2f} -> 0.00) och låser sampling_mode="turbo_fixed".')
            turbo_acceleration_lora_LOCKED = 'None'
            turbo_strength = 0.0
            if str(sampling_mode or '').strip().lower() != 'bypass':
                sampling_mode = 'turbo_fixed'
        if is_pony_mode and eff_pos and ('score_9' not in eff_pos.lower()):
            pony_2d_tag = 'source_anime, anime coloring, flat color, cel shading, ' if style_low in ('anime', 'cartoonish') else ''
            eff_pos = f'score_9, score_8_up, score_7_up, {pony_2d_tag}{eff_pos}'
        elif is_illustrious_mode and eff_pos and ('masterpiece' not in eff_pos.lower() and 'absurdres' not in eff_pos.lower()):
            ilxl_2d_tag = 'anime coloring, anime screencap, cel shading, flat color, crisp lineart, ' if style_low in ('anime', 'cartoonish') else ''
            eff_pos = f'masterpiece, best quality, newest, absurdres, highres, {ilxl_2d_tag}{eff_pos}'
        elif is_sdxl_base_mode and eff_pos and ('best quality' not in eff_pos.lower() and 'ultra-detailed' not in eff_pos.lower()):
            for stale_p in ('score_9,', 'score_8_up,', 'score_7_up,', 'score_9', 'score_8_up', 'score_7_up'):
                eff_pos = eff_pos.replace(stale_p, '').strip(', ')
            eff_pos = f'masterpiece, best quality, ultra-detailed, sharp focus, {eff_pos}'
        elif not is_pony_mode and not is_illustrious_mode and not is_sdxl_base_mode and eff_pos:
            for stale_tag in ('score_9,', 'score_8_up,', 'score_7_up,', 'score_9', 'score_8_up', 'score_7_up', 'source_pony,', 'absurdres,'):
                if stale_tag in eff_pos:
                    eff_pos = eff_pos.replace(stale_tag, '').strip(', ')
            eff_pos = re.sub(r'\(([^():\n]+):\s*\d+(?:\.\d+)?\)', r'\1', eff_pos)
        if (is_pony_mode or is_illustrious_mode) and eff_pos:
            eff_pos = re.sub(r'(?<!\\)\(([a-zA-Z0-9_\s\-]{2,28})(?<!\\)\)(?!\s*:)', lambda m: m.group(0) if ':' in m.group(1) else f'\\({m.group(1)}\\)', eff_pos)
        has_human_subj_03 = _prompt_has_human_subject_03(eff_pos, raw_user_03, has_char_lora=bool(len(active_char_loras) > 0), is_non_human_bus=bool(bus.get('is_non_human_subject', False)))
        if not is_nsfw and 'safe-for-work' not in eff_pos.lower() and 'fully clothed' not in eff_pos.lower():
            if has_human_subj_03:
                eff_pos = f'{eff_pos} Strictly Safe-For-Work (SFW), subject is wearing complete, modest, full-coverage clothing.'.strip()
            else:
                eff_pos = f'{eff_pos} Strictly Safe-For-Work (SFW).'.strip()
        eff_neg = str(negative_prompt or '').strip() or str(bus.get('image_negative_prompt', '') or bus.get('adaptive_negative_prompt', '') or default_core_neg).strip()
        if not has_orc_tusks_03 and eff_neg:
            eff_neg = re.sub(r'(?i)\([^()]*missing\s+tusks[^()]*\),\s*', '', eff_neg).strip()
        eff_neg = re.sub(r'(?i)\bmale\s+orc\s+face\b', 'masculine male jaw', eff_neg)
        age_neg_clean_03 = sanitize_modern_dit_negative_prompt(age_prof_03['neg_tokens'], strip_audio_video=True, strip_cjk=True, max_terms=6) if has_human_subj_03 else ''
        if age_neg_clean_03 and age_neg_clean_03[:24].lower() not in eff_neg.lower():
            eff_neg = f'{age_neg_clean_03}, {eff_neg}' if eff_neg else age_neg_clean_03
        if is_pony_mode and 'score_4' not in eff_neg.lower():
            pony_neg_03 = get_negative_prompt_entry('ARCH_NEGATIVES', 'pony')
            if pony_neg_03:
                eff_neg = f'{pony_neg_03}, {eff_neg}' if eff_neg else pony_neg_03
        elif is_illustrious_mode and 'worst quality' not in eff_neg.lower():
            ilxl_neg_03 = get_negative_prompt_entry('ARCH_NEGATIVES', 'illustrious')
            ilxl_neg_2d = get_negative_prompt_entry('ARCH_NEGATIVES', 'illustrious_2d_extra') if style_low in ('anime', 'cartoonish') else ''
            arch_parts_03 = [p for p in (ilxl_neg_03, ilxl_neg_2d, eff_neg) if p]
            eff_neg = ', '.join(arch_parts_03)
        elif is_sdxl_base_mode and 'worst quality' not in eff_neg.lower():
            sdxl_neg_03 = get_negative_prompt_entry('ARCH_NEGATIVES', 'sdxl')
            if sdxl_neg_03:
                eff_neg = f'{sdxl_neg_03}, {eff_neg}' if eff_neg else sdxl_neg_03
        elif is_anima_mode and 'worst quality' not in eff_neg.lower():
            anima_neg_03 = get_negative_prompt_entry('ARCH_NEGATIVES', 'anima')
            if anima_neg_03:
                eff_neg = f'{anima_neg_03}, {eff_neg}' if eff_neg else anima_neg_03
        old_wrinkled_tok = get_negative_prompt_entry('ANATOMY_AND_SUBJECT_GUARDS', 'young_wrinkle_guard') if (has_human_subj_03 and age_years <= 37) else ''
        tusk_neg_tok = sanitize_modern_dit_negative_prompt(morph_03['neg_guard'], strip_audio_video=True, strip_cjk=True) if (has_orc_tusks_03 and morph_03['neg_guard']) else ''
        eff_neg_head_03 = eff_neg[:260].lower()
        style_neg_03 = get_negative_prompt_entry('STYLE_NEGATIVES', style_low)
        if style_neg_03:
            style_probe_03 = style_neg_03.split(',')[0].strip().lower()
            if style_probe_03 and style_probe_03 not in eff_neg_head_03:
                eff_neg = f'{style_neg_03}, {eff_neg}' if eff_neg else style_neg_03
        if old_wrinkled_tok and old_wrinkled_tok.split(',')[0].strip().lower() not in eff_neg.lower():
            eff_neg = f'{old_wrinkled_tok}, {eff_neg}' if eff_neg else old_wrinkled_tok
        if tusk_neg_tok and 'missing tusks' not in eff_neg.lower():
            eff_neg = f'{tusk_neg_tok}, {eff_neg}' if eff_neg else tusk_neg_tok
        eff_neg = sanitize_modern_dit_negative_prompt(eff_neg, strip_audio_video=True, strip_cjk=True, max_terms=0 if is_sdxl_any_mode else 32)
        import hashlib
        import weakref as _ez_wr03
        stable_pos_sig = str(bus.get('krea2_image_config_sig') or eff_pos)
        bypass_krea_turbo_2d = bool((style_low in ('cartoonish', 'anime')) and (not is_sdxl_any_mode) and (not is_flux_mode) and (not is_moss_mode) and (not is_minimax_img_mode) and (not is_anima_mode) and (not is_baked_krea_turbo))
        if bypass_krea_turbo_2d and turbo_acceleration_lora_LOCKED and turbo_acceleration_lora_LOCKED != 'None' and (abs(float(turbo_strength)) > 1e-05):
            print(f'[EZ-03-ANIME-TURBO-BYPASS] 🎨 2D Anime/Cartoon aktivt på Krea 2 -> Kopplar ur Stage-2 Turbo-LoRA "{os.path.basename(str(turbo_acceleration_lora_LOCKED))}" så Steg 2 kör full CFG & negativ prompt mot 3D-skuggning.')
        eff_turbo_name = 'None' if bypass_krea_turbo_2d else turbo_acceleration_lora_LOCKED
        eff_turbo_str = 0.0 if bypass_krea_turbo_2d else float(turbo_strength)
        loader_sig_raw = json.dumps(['v26_multi_arch_weakref_anima_moss_turbo_trig', unet_name, clip_name, clip_type, vae_name, int(stop_at_clip_layer), sampling_mode, w, h, style_pairs, eff_turbo_name, round(eff_turbo_str, 4), stable_pos_sig, effective_img_trig_str, style_low, int(age_years), bool(has_orc_tusks_03), is_nsfw, bool(is_baked_krea_turbo), resolved_arch_03], ensure_ascii=False)
        loader_03_sig = hashlib.sha256(loader_sig_raw.encode('utf-8')).hexdigest()[:24]
        cached_03 = getattr(EzCinematrixImageLoaderAdapter, '_last_loader_cache', None)
        cache_hit_03 = None
        if isinstance(cached_03, dict) and cached_03.get('sig') == loader_03_sig and isinstance(cached_03.get('refs'), tuple):
            try:
                (r_s1, r_s2, r_vae, r_clip) = cached_03['refs']
                c_s1 = r_s1() if callable(r_s1) else None
                c_s2 = r_s2() if callable(r_s2) else None
                c_vae = r_vae() if callable(r_vae) else None
                c_clip = r_clip() if callable(r_clip) else None
                if c_s1 is not None and c_s2 is not None and c_vae is not None and c_clip is not None:
                    cache_hit_03 = (c_s1, c_s2, cached_03.get('pos_c'), cached_03.get('neg_c'), c_vae, c_clip)
            except Exception:
                cache_hit_03 = None
        if cache_hit_03 is not None:
            (s1_m, s2_m, pos_c, neg_c, vae_obj, clip_obj) = cache_hit_03
        else:
            EzCinematrixImageLoaderAdapter._last_loader_cache = None
            (s1_m, s2_m, pos_c, neg_c, vae_obj, clip_obj) = load_and_split_image_models_with_loras(unet_name=unet_name, clip_name=clip_name, clip_type_str=clip_type, vae_name=vae_name, stop_at_clip_layer=stop_at_clip_layer, sampling_mode=sampling_mode, width=w, height=h, style_loras=style_pairs, turbo_lora_name=eff_turbo_name, turbo_strength=eff_turbo_str, positive_text=eff_pos, negative_text=eff_neg, tier_profile=tier_prof)
            loaded_arch_03 = str(getattr(s1_m, '_ez_image_arch', '') or resolved_arch_03).strip().lower()
            if loaded_arch_03 and loaded_arch_03 != resolved_arch_03:
                resolved_arch_03 = loaded_arch_03
                is_sdxl_any_mode = resolved_arch_03 in ('illustrious', 'pony', 'sdxl')
                is_flux_mode = (resolved_arch_03 == 'flux')
                is_moss_mode = (resolved_arch_03 == 'moss_image')
                is_minimax_img_mode = (resolved_arch_03 == 'minimax_image')
                is_anima_mode = (resolved_arch_03 == 'anima')
                is_flux_dedistilled_03 = bool(is_flux_mode and _is_flux_dedistilled_unet(unet_name))
                is_flux_schnell_03 = bool(is_flux_mode and (not is_flux_dedistilled_03) and 'schnell' in str(unet_name or '').lower())
                is_baked_krea_turbo = (not is_sdxl_any_mode) and (not is_moss_mode) and (not is_minimax_img_mode) and (not is_anima_mode) and (not is_flux_dedistilled_03) and _is_baked_krea2_turbo_unet(unet_name)
                is_baked_sdxl_turbo = bool(is_sdxl_any_mode and _is_baked_krea2_turbo_unet(unet_name))
            for m_obj in (s1_m, s2_m):
                if m_obj is not None:
                    setattr(m_obj, '_ez_baked_in_turbo', bool(is_baked_krea_turbo))
                    setattr(m_obj, '_ez_baked_sdxl_turbo', bool(is_baked_sdxl_turbo))
                    setattr(m_obj, '_ez_flux_dedistilled_active', bool(is_flux_dedistilled_03))
                    setattr(m_obj, '_ez_flux_schnell_active', bool(is_flux_schnell_03))
                    setattr(m_obj, '_ez_image_arch', resolved_arch_03)
                    setattr(m_obj, '_ez_raw_style_loras', list(unscaled_style_pairs))
                    setattr(m_obj, '_ez_active_image_unet', str(unet_name or ''))
                    setattr(m_obj, '_ez_active_style_loras', list(style_pairs))
                    setattr(m_obj, '_ez_turbo_spec', (turbo_acceleration_lora_LOCKED, float(turbo_strength), 'bypass' if is_sdxl_any_mode else sampling_mode, int(w), int(h), bool(is_sdxl_any_mode)))
                    setattr(m_obj, '_ez_applied_style_low', style_low)
                    setattr(m_obj, '_ez_applied_style_age_key', f'{style_low}:{age_years}:{int(bool(has_orc_tusks_03))}')
            try:
                EzCinematrixImageLoaderAdapter._last_loader_cache = {
                    'sig': loader_03_sig,
                    'refs': (
                        _ez_wr03.ref(s1_m) if s1_m is not None else None,
                        _ez_wr03.ref(s2_m) if s2_m is not None else None,
                        _ez_wr03.ref(vae_obj) if vae_obj is not None else None,
                        _ez_wr03.ref(clip_obj) if clip_obj is not None else None,
                    ),
                    'pos_c': pos_c,
                    'neg_c': neg_c,
                }
            except TypeError:
                EzCinematrixImageLoaderAdapter._last_loader_cache = None
        if s1_m is not None and getattr(s1_m, '_ez_image_arch', None):
            resolved_arch_03 = str(getattr(s1_m, '_ez_image_arch')).strip().lower()
            is_sdxl_any_mode = resolved_arch_03 in ('illustrious', 'pony', 'sdxl')
            is_flux_mode = (resolved_arch_03 == 'flux')
            is_moss_mode = (resolved_arch_03 == 'moss_image')
            is_minimax_img_mode = (resolved_arch_03 == 'minimax_image')
            is_anima_mode = (resolved_arch_03 == 'anima')
        sdxl_dmd2_flag = bool(is_baked_sdxl_turbo or getattr(s1_m, '_ez_sdxl_dmd2_active', False))
        flux_dedist_flag = bool(is_flux_dedistilled_03 or getattr(s1_m, '_ez_flux_dedistilled_active', False))
        flux_turbo_flag = bool(getattr(s1_m, '_ez_flux_turbo_lora_active', False))
        moss_turbo_flag = bool(getattr(s1_m, '_ez_moss_dmd_turbo_active', False))
        anima_turbo_flag = bool(getattr(s1_m, '_ez_anima_turbo_active', False))
        eff_active_turbo_bus = eff_turbo_name if ((not is_sdxl_any_mode and not is_flux_mode) or sdxl_dmd2_flag or flux_turbo_flag or moss_turbo_flag or anima_turbo_flag) else 'None'
        bus.update({'active_image_unet': unet_name, 'active_image_arch': resolved_arch_03, 'sdxl_dmd2_active': sdxl_dmd2_flag, 'flux_dedistilled_active': flux_dedist_flag, 'flux_schnell_active': bool(is_flux_schnell_03 and not flux_dedist_flag), 'flux_turbo_lora_active': flux_turbo_flag, 'moss_dmd_turbo_active': moss_turbo_flag, 'anima_turbo_active': anima_turbo_flag, 'active_turbo_lora': eff_active_turbo_bus, 'baked_in_image_turbo': bool(is_baked_krea_turbo), 'active_style_loras': style_pairs, 'style_target': style_low, 'image_trigger_words': effective_img_trig_str, 'image_clip_obj': clip_obj, 'krea2_loader_03_sig': loader_03_sig, 'subject_1_age': age_prof_03['age_label'], 'subject_1_age_num': age_years, 'pre_encoded_pos_cond': pos_c, 'pre_encoded_neg_cond': neg_c, 'pre_encoded_pos_str': eff_pos, 'pre_encoded_neg_str': eff_neg, 'pre_encoded_arch': resolved_arch_03, 'pre_encoded_clip_ns': getattr(clip_obj, '_ez_clip_ns', None)})
        return (s1_m, s2_m, pos_c, neg_c, vae_obj, clip_obj, bus)
