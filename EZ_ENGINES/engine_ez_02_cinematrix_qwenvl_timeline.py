# -*- coding: utf-8 -*-

import base64
import gc
import hashlib
import hmac
import inspect
import json
import logging
import math
import os
import random
import re
import struct
import sys
import urllib.request
import urllib.error
import warnings
import zlib
from datetime import datetime
from pathlib import Path
import torch
import folder_paths
import comfy.model_management
_EZ_MASTER_SALT = b'EMPIRE_HUD_QUANTUM_CORE_SALT_2026_AES256_HYBRID'
_AES_SBOX = (99, 124, 119, 123, 242, 107, 111, 197, 48, 1, 103, 43, 254, 215, 171, 118, 202, 130, 201, 125, 250, 89, 71, 240, 173, 212, 162, 175, 156, 164, 114, 192, 183, 253, 147, 38, 54, 63, 247, 204, 52, 165, 229, 241, 113, 216, 49, 21, 4, 199, 35, 195, 24, 150, 5, 154, 7, 18, 128, 226, 235, 39, 178, 117, 9, 131, 44, 26, 27, 110, 90, 160, 82, 59, 214, 179, 41, 227, 47, 132, 83, 209, 0, 237, 32, 252, 177, 91, 106, 203, 190, 57, 74, 76, 88, 207, 208, 239, 170, 251, 67, 77, 51, 133, 69, 249, 2, 127, 80, 60, 159, 168, 81, 163, 64, 143, 146, 157, 56, 245, 188, 182, 218, 33, 16, 255, 243, 210, 205, 12, 19, 236, 95, 151, 68, 23, 196, 167, 126, 61, 100, 93, 25, 115, 96, 129, 79, 220, 34, 42, 144, 136, 70, 238, 184, 20, 222, 94, 11, 219, 224, 50, 58, 10, 73, 6, 36, 92, 194, 211, 172, 98, 145, 149, 228, 121, 231, 200, 55, 109, 141, 213, 78, 169, 108, 86, 244, 234, 101, 122, 174, 8, 186, 120, 37, 46, 28, 166, 180, 198, 232, 221, 116, 31, 75, 189, 139, 138, 112, 62, 181, 102, 72, 3, 246, 14, 97, 53, 87, 185, 134, 193, 29, 158, 225, 248, 152, 17, 105, 217, 142, 148, 155, 30, 135, 233, 206, 85, 40, 223, 140, 161, 137, 13, 191, 230, 66, 104, 65, 153, 45, 15, 176, 84, 187, 22)
_AES_RCON = (0, 1, 2, 4, 8, 16, 32, 64, 128, 27, 54)
MASTER_DURATION_PRESETS = ['5-second', '10-second', '15-second', '20-second', '30-second', '45-second', '60-second', '120-second', '300-second', '600-second', '1800-second', '3600-second']
STYLE_TARGET_PRESETS = ['original', 'realism', 'semi-real', 'anime', 'cartoonish', 'cinematic-film-35mm', 'unreal-engine-5', 'dark-fantasy-real', 'dark-fantasy-cgi']
CAMERA_ZOOM_PRESETS = ['extreme-close-up', 'close-up', 'medium-close-up', 'medium-shot', 'medium-wide', 'full-body', 'wide-shot', 'extreme-wide-establishing']
LIGHTING_AMBIENT_PRESETS = ['auto', 'natural-muted-cinema', 'desaturated-low-chroma', 'bleach-bypass-gritty', 'cinematic-dark', 'volumetric-day', 'neon-cyberpunk', 'golden-hour', 'moonlit-noir', 'studio-rim-light', 'overcast-soft']
SUBJECT_AGE_PRESETS = ['auto_from_prompt_or_ref', '18-year-old', '21-year-old', '25-year-old', '30-year-old', '35-year-old', '40-year-old', '45-year-old', '50-year-old', '60-year-old', 'ageless-cyborg']
AGE_DIFFERENCE_PRESETS = ['same age', '2 years younger', '2 years older', '5 years younger', '5 years older', '10 years younger', '10 years older', '15 years older', 'none (single subject)']
CAMERA_MOVEMENT_PRESETS = [
    'locked-off tripod 50mm anamorphic master shot with shallow depth of field',
    'intentional slow dolly-in push toward subject (Active Dolly-In Zoom)',
    'steady 85mm portrait lens at f/1.4 slowly drifting in a dolly-in motion',
    'low-angle medium-wide tracking shot with a handheld camera aesthetic',
    'slow 360-degree orbit around the midline axis',
    'smooth crane-up reveal transitioning into an anamorphic push-in',
    'dynamic whip-pan tracking subject velocity with subtle motion blur',
    'fpv drone glide weaving through foreground elements toward subject',
]
AUDIO_SOUNDTRACK_MODE_PRESETS = [
    'sfx_only_no_music (SFX Only / No Music)',
    'sfx_and_speech_no_music (SFX & Dialogue / No Music)',
    'sfx_speech_and_bgm_underlay (Dialogue, SFX & Background Music [12])',
    'instrumental_bgm_no_vocals (Instrumental BGM / No Vocals)',
    'bgm_with_vocals (Music & Vocals / Lip-Sync)',
    'auto_from_prompt_or_suno (Auto from Prompt / Suno [12])',
]
CONTENT_RATING_MODE_PRESETS = [
    'Uncensored Artistic / Action (Unrestricted — Follows Prompt)',
    'SFW (Safe For Work — Full Coverage)',
    'NSFW Explicit Adult / Erotic (Explicit Adult Mode)',
]
SUBJECT_STANCE_POSTURE_PRESETS = [
    'auto_from_prompt (Auto from Prompt / Image)',
    'standing_upright (Standing Upright)',
    'sitting_table_bar_or_cockpit (Sitting — Table / Barstool / Cockpit)',
    'reclining_lounging (Reclining / Lounging)',
    'lying_horizontal (Lying Horizontal)',
    'kneeling_crouching (Kneeling / Crouching)',
    'standing_social_bar_or_city (Social Scene — Lead Character + Crowd)',
    'epic_battlefield_army (Epic Battlefield — Hero + Armies)',
    'story_vehicle_or_scene_transition (Multi-Act — Street ➔ Vehicle/Cockpit ➔ Flight)',
    'nsfw_solo_or_couple (NSFW Solo / Couple — 1–2 subjects)',
    'nsfw_threesome_or_group (NSFW Trio / Group — 3–5 subjects)',
    'nsfw_orgy_or_harem_scene (NSFW Large Group — 6+ subjects)',
]
BODY_CHOREOGRAPHY_PRESETS = [
    'auto_from_prompt_or_audio (Auto from Prompt / Audio)',
    'dance_music_video_groove (Beat-Synced Music Video Dance)',
    'dance_sensual_club (Club Dance — Body-Roll & Hip-Sway)',
    'catwalk_runway_strut (Catwalk / Runway Strut Toward Camera)',
    'running_action_sprint (Running / Action Sprint)',
    'combat_guard_and_parry (Combat Guard, Parry & Close-Quarters)',
    'combat_heavy_weapon_strikes (Heavy Weapon Swings & Combo Strikes)',
    'social_toast_dining_chat (Toast, Dining, Conversation & Gestures)',
    'story_multi_act_progression (Multi-Act Story — Follow Act 1 ➔ Act 2 ➔ Act 3)',
    'nsfw_sensual_solo_tease (NSFW Sensual Solo Posing & Tease)',
    'nsfw_rhythmic_intimate_motion (NSFW Rhythmic Intimate Motion)',
]
CAMERA_TRAJECTORY_ARC_PRESETS = [
    'follow_02_camera_setting (Follow [02] Camera Setting / Auto)',
    'backward_track_low_to_high (Backward Track: Low ➔ High Angle — 100% Face)',
    'backward_track_mid_to_low (Backward Track: Mid ➔ Low Angle — 100% Face)',
    'backward_track_low_to_mid (Backward Track: Low ➔ Mid Angle — 100% Face)',
    'backward_track_high_to_low (Backward Track: High ➔ Low Angle — 100% Face)',
    'backward_track_mid_to_mid (Backward Track: Eye-Level Straight — 100% Face)',
    'outro_track_to_follow_low_to_high (Outro Track ➔ Follow: Front Act 1–2 ➔ 180° Rear Act 3 [Low➔High])',
    'outro_track_to_follow_mid_to_mid (Outro Track ➔ Follow: Front Act 1–2 ➔ 180° Rear Act 3 [Mid➔Mid])',
    'outro_track_to_follow_mid_to_low (Outro Track ➔ Follow: Front Act 1–2 ➔ 180° Rear Act 3 [Mid➔Low])',
    'outro_track_to_follow_low_to_low (Outro Track ➔ Follow: Front Act 1–2 ➔ 180° Rear Act 3 [Low➔Low])',
    'crane_ascent_street_to_aerial (Crane / Drone Ascent: Street Level ➔ Aerial City View)',
]
BACKGROUND_EXTRAS_CROWD_PRESETS = [
    'auto_from_prompt (Auto from Prompt — Combat / Social / Street / Solo)',
    'none_isolated_main_cast (No Extras — Main Cast Only)',
    'sparse_2_to_4_extras (Sparse Extras — 2–4 Background Characters)',
    'social_bar_tavern_club_patrons (Bar / Tavern / Club — Guests & Bartender)',
    'city_street_pedestrians_crowd (City Street / Plaza — Pedestrians & Crowd)',
    'brawl_combat_fighters_arena (Arena / Battlefield — Active Combatants)',
    'studio_crew_or_audience (TV Studio / Stage / Concert — Audience & Crew)',
    'intimate_group_companions (Intimate Group — Partner / Ensemble Companions)',
]
SCENE_CONTINUITY_MODES = [
    'auto_from_prompt (Auto from Prompt — Locked Stage / One-Shot / Multi-Scene Cuts)',
    'locked_stage_environment (Locked Room & Stage — Same Set, Lighting & Location)',
    'continuous_one_shot (Continuous One-Shot — Unbroken Camera Move Across Environments)',
    'hollywood_multi_scene_cuts (Hollywood Multi-Scene Cuts — True Editorial Cuts Between Acts)',
]


def resolve_scene_continuity_mode(
    scene_continuity_mode: str = '',
    user_scene_input: str = '',
    subject_stance_posture: str = '',
    body_choreography_preset: str = '',
    camera_trajectory_arc: str = '',
) -> str:
    m_low = str(scene_continuity_mode or '').strip().lower()
    if m_low.startswith('locked_stage'):
        return 'locked_stage_environment'
    if m_low.startswith('continuous_one_shot'):
        return 'continuous_one_shot'
    if m_low.startswith('hollywood_multi_scene'):
        return 'hollywood_multi_scene_cuts'
    raw_u = str(user_scene_input or '').strip()
    raw_u = re.sub(r'(?is)\[MANDATORY MULTI-IMAGE REFERENCE BINDING\]:.*?\n\n', '', raw_u)
    raw_u = re.sub(r'(?is)\[SUNO\s+RHYTHMIC[\s\S]*$', '', raw_u)
    raw_u = re.sub(
        r'(?i)\b(?:no|zero|without)\s+(?:hard\s+|jump\s+|scene\s+|camera\s+)?(?:cuts?|scene\s+changes?|room\s+changes?)\b',
        ' ',
        raw_u,
    )
    st_low = str(subject_stance_posture or '').strip().lower()
    ch_low = str(body_choreography_preset or '').strip().lower()
    arc_low = str(camera_trajectory_arc or '').strip().lower()
    wants_explicit_oneshot = bool(
        re.search(
            r'(?i)\b(?:one[-\s]?shot|single[-\s]?take|long[-\s]?take|unbroken\s+(?:single\s+)?take|continuous\s+tracking\s+shot|obruten\s+tagning|lång\s+tagning|i\s+en\s+enda\s+tagning)\b',
            raw_u,
        )
    )
    has_explicit_cut_grammar = bool(
        re.search(
            r'(?i)(?:\[\s*(?:SCENE[\s_-]*CUT|HARD[\s_-]*CUT|SMASH[\s_-]*CUT|ACT\s*[2-9]|SCENE\s*[2-9]|SCEN\s*[2-9]|AKT\s*[2-9])\s*\]|\b(?:ACT|SCENE|SCEN|AKT)\s*[2-9]\s*(?:\([^)\n]*\)\s*)?[:\-]|\b(?:cut\s+to|cuts\s+to|smash\s+cut\s+to|match\s+cut\s+to|cross[-\s]?cut\s+to|hard\s+cut\s+to|scene\s+cut\s+to|in\s+the\s+next\s+scene|switches?\s+scenes?\s+to|meanwhile\s+in\s+another|klipp\s+till|klipper\s+till|scenklipp\s+till|scenbyte\s+till|i\s+nästa\s+scen)\b)',
            raw_u,
        )
    )
    has_location_jump_grammar = bool(
        re.search(
            r'(?i)(?:\b(?:wakes?\s+up\s+(?:in|on|inside|tied|strapped)|pulled\s+into\s+(?:the|a|an)\s+(?:ship|craft|ufo|portal|room|lab)|abducted\s+into|teleports?\s+(?:to|into)|transported\s+(?:to|into)|later\s+in\s+(?:a|an|the)\s+|meanwhile\s+in\s+|vaknar\s+upp\s+(?:i|på))\b|\[\s*Shot\s*[2-9]\s*\]\s*(?:Inside\s+(?:a|an)\s+|Back\s+in\s+the\s+))',
            raw_u,
        )
    )
    has_spatial_traversal = bool(
        re.search(
            r'(?i)\b(?:walks?\s+(?:out\s+of|out\s+into|into|through|outside|across\s+into|(?:slowly\s+|quietly\s+)?(?:up|down|along)\s+(?:the\s+)?(?:stairs|stairwell|staircase|steps|hallway|corridor|path|street))|walking\s+(?:slowly\s+|quietly\s+)?(?:up|down|along|through|into)\b|turning\s+around\s+and\s+(?:start(?:s|ing)?\s+)?(?:walk|mov|head|climb)|steps?\s+(?:out\s+of|out\s+into|into|outside|through)|runs?\s+(?:out\s+of|out\s+into|into|through|up|down|along)|emerges?\s+(?:from|out\s+of|into)|exits?\s+(?:the|into|from)|leaves?\s+the\s+[\w\-]+\s+(?:and|into|out\s+into|to\s+enter)|passes?\s+through\s+the\s+(?:door(?:way)?|gate(?:way)?|portal|corridor|hallway|archway|exit)|går\s+(?:ut\s+ur|ut\s+i|ut\s+från|in\s+i|genom|upp(?:för)?|ned(?:för)?)|kliver\s+(?:ut\s+ur|ut\s+i|in\s+i|genom)|springer\s+(?:ut\s+ur|ut\s+i|in\s+i|genom)|lämnar\s+[\wåäöÅÄÖ\-]+\s+och\s+(?:går|kliver|springer|kommer)\s+(?:ut|in))\b',
            raw_u,
        )
    )
    has_multi_shot_same_space = bool(
        re.search(r'(?i)(?:\[\s*Shot\s*[2-9]\s*\]|\bShot\s*[2-9]\s*[:\-])', raw_u)
    )
    has_vehicle_or_mount_departure = bool(
        re.search(
            r'(?i)\b(?:gets?\s+into|climbs?\s+(?:into|aboard|onto)|steps?\s+(?:into|aboard)|boards?|mounts?|enters?\s+the\s+(?:cockpit|cabin|vehicle|car|ship|craft)|(?:sits?|sitting)\s+(?:down\s+)?in(?:side)?\s+(?:a|an|the|her|his)|sätter\s+sig\s+i|sitter\s+i|kliver\s+(?:in\s+i|ombord)|hoppar\s+(?:in\s+i|upp\s+på)|stiger\s+(?:in\s+i|ombord))\b[\s\S]{0,280}\b(?:flies?\s+(?:away|off|up)|drives?\s+(?:away|off)|rides?\s+(?:away|off)|sails?\s+(?:away|off)|speeds?\s+(?:away|off)|takes?\s+off|lifts?\s+off|launches?|soars?|liftoff|ascends?\s+into|flyger\s+(?:iväg|bort|upp)|kör\s+(?:iväg|bort)|rider\s+(?:iväg|bort)|svävar\s+iväg|lyfter\s+(?:från|mot|upp))\b',
            raw_u,
        )
    )
    if wants_explicit_oneshot and not has_explicit_cut_grammar and not has_location_jump_grammar:
        return 'continuous_one_shot'
    if has_explicit_cut_grammar or has_location_jump_grammar:
        return 'hollywood_multi_scene_cuts'
    if has_vehicle_or_mount_departure and (has_spatial_traversal or st_low.startswith('story_vehicle') or ch_low.startswith('story_multi_act')):
        return 'hollywood_multi_scene_cuts'
    if st_low.startswith('story_vehicle') and not wants_explicit_oneshot:
        return 'hollywood_multi_scene_cuts'
    if has_spatial_traversal or has_multi_shot_same_space or arc_low.startswith(('outro_track_to_follow', 'crane_ascent')) or ch_low.startswith('story_multi_act'):
        return 'continuous_one_shot'
    return 'locked_stage_environment'


def _normalize_common_prompt_typos(text_in: str) -> str:
    s = str(text_in or '')
    if not s:
        return ''
    s = re.sub(r'(?i)\bunderware\b', 'underwear', s)
    s = re.sub(r'(?i)\bpantys\b', 'panties', s)
    s = re.sub(
        r'(?i)(\b(?:takes?\s+off|removes?|pulls?\s+(?:down|off)|slips?\s+off|unbuttons?|unzips?|strips?\s+off)\b[^.!?\n]{0,60}?\band\s+)lay(\s+down\b)',
        r'\1lays\2',
        s,
    )
    s = re.sub(
        r'(?i)(\b(?:takes?\s+off|removes?|pulls?\s+(?:down|off)|slips?\s+off|unbuttons?|unzips?|strips?\s+off)\b[^.!?\n]{0,60}?\band\s+)lie(\s+down\b)',
        r'\1lies\2',
        s,
    )
    return s


def _strip_compiler_wrapper_prefixes(text_in: str) -> str:
    s = str(text_in or '').strip()
    if not s:
        return ''
    s = re.sub(r'(?is)\[MANDATORY MULTI-IMAGE REFERENCE BINDING\]:.*?\n\n', '', s).strip()
    s = re.sub(r'(?is)\[BLIND REFERENCE-VIDEO ACTION[^\]]*\]:.*?\n\n', '', s).strip()
    s = re.sub(r'(?is)\[SUNO\s+(?:RHYTHMIC|LYRICS\s+MUSIC-VIDEO\s+STORYBOARD)[\s\S]*$', '', s).strip()
    s = re.sub(
        r'(?im)^\s*Preserve\s+the\s+exact\s+character\s+identity,\s*face,[^\n]*?(?:staging\s+this\s+music\s+video\s+narrative:|synchronizing\s+motion\s+to\s+the\s+music\.)\s*',
        '',
        s,
    ).strip()
    s = re.sub(
        r'(?is)\n*\s*Use\s+Reference\s+Video\s+Slot\s*#5\s*\(KINETIC\s+ACTION\s*&\s*BODY\s+CHOREOGRAPHY\s+GUIDE[\s\S]*$',
        '',
        s,
    ).strip()
    return s


def _resolve_slot5_entry_window_index(entry_sec: float, win_dur: float, num_total_shots: int) -> int:
    n_s = max(1, int(num_total_shots or 1))
    eff_e = max(0.0, float(entry_sec or 0.0))
    if eff_e < 0.5 or n_s <= 1:
        return 0
    w_d = max(1.0, float(win_dur or 5.0))
    floor_idx = min(n_s - 1, max(0, int(math.floor(eff_e / w_d))))
    win_end = (floor_idx + 1) * w_d
    ov_in_floor = win_end - eff_e
    if ov_in_floor >= max(1.25, 0.35 * w_d):
        return floor_idx
    return min(n_s - 1, floor_idx + 1)


def _resolve_slot5_three_phase_window_plan(
    num_total_shots: int,
    entry_sec: float,
    slot5_actual_dur_sec: float,
    total_dur_sec: float,
) -> dict:
    n_shots = max(1, int(num_total_shots or 3))
    tot_dur = max(5.0, float(total_dur_sec or 20.0))
    win_dur = max(1.5, tot_dur / float(n_shots))
    t_entry = max(0.0, min(tot_dur - 0.25, float(entry_sec or 0.0)))
    raw_ref_dur = max(0.0, float(slot5_actual_dur_sec or 0.0))
    if raw_ref_dur > 0.15:
        d_ref = raw_ref_dur
        t_exit = min(tot_dur, round(t_entry + d_ref, 3))
    else:
        d_ref = max(1.0, round(tot_dur - t_entry, 3))
        t_exit = tot_dur
    eff_active_span = max(0.25, t_exit - t_entry)
    has_post_continuation = bool((tot_dur - t_exit) >= 0.65)
    entry_shot_idx = _resolve_slot5_entry_window_index(t_entry, win_dur, n_shots)
    window_specs = []
    for s_idx in range(n_shots):
        w0 = round(s_idx * win_dur, 3)
        w1 = round(tot_dur if s_idx == n_shots - 1 else (s_idx + 1) * win_dur, 3)
        ov0 = max(w0, t_entry)
        ov1 = min(w1, t_exit)
        ov_dur = round(max(0.0, ov1 - ov0), 3)
        pre_dur = round(max(0.0, min(w1, t_entry) - w0), 3)
        post_dur = round(max(0.0, w1 - max(w0, t_exit)), 3)
        rel_ref_0 = round(max(0.0, ov0 - t_entry), 3) if ov_dur > 0.0 else 0.0
        rel_ref_1 = round(min(d_ref, ov1 - t_entry), 3) if ov_dur > 0.0 else 0.0
        if ov_dur <= 0.20:
            phase = 'pre_entry' if w1 <= (t_entry + 0.25) else 'post_reference_continuation'
        elif pre_dur >= max(1.0, 0.45 * win_dur) and ov_dur <= max(1.75, 0.40 * win_dur):
            phase = 'late_subwindow_entry'
        elif post_dur >= max(1.25, 0.35 * win_dur):
            phase = 'active_to_continuation_seam'
        else:
            phase = 'active_reference'
        window_specs.append({
            'shot_idx': s_idx,
            'shot_num': s_idx + 1,
            't0': w0,
            't1': w1,
            'win_start_sec': w0,
            'win_end_sec': w1,
            'win_dur_sec': round(w1 - w0, 3),
            'phase': phase,
            'overlap_dur_sec': ov_dur,
            'pre_entry_dur_sec': pre_dur,
            'post_exit_dur_sec': post_dur,
            'ref_clip_t0': rel_ref_0,
            'ref_clip_t1': rel_ref_1,
        })
    return {
        'num_shots': n_shots,
        'win_dur': round(win_dur, 3),
        'win_dur_sec': round(win_dur, 3),
        'entry_sec': round(t_entry, 3),
        'exit_sec': round(t_exit, 3),
        'actual_ref_dur_sec': round(d_ref, 3),
        'active_span_sec': round(eff_active_span, 3),
        'effective_active_span_sec': round(eff_active_span, 3),
        'has_post_continuation': has_post_continuation,
        'entry_shot_idx': entry_shot_idx,
        'window_specs': window_specs,
        'shots': window_specs,
    }


def _is_calm_intimate_or_recline_user_intent(user_scene_input: str) -> bool:
    u_clean = _normalize_common_prompt_typos(_strip_compiler_wrapper_prefixes(user_scene_input)).lower()
    if not u_clean:
        return False
    has_calm_cue = bool(
        re.search(
            r'\b(?:slowly|gently|softly|gradually|quietly|sensually|takes?\s+off|removes?\s+(?:her|his|their)|slips?\s+off|lays?\s+down|lies?\s+down|lay\s+down|reclin(?:es?|ing)|långsamt|försiktigt|tar\s+av|klär\s+av|lägger\s+sig)\b',
            u_clean,
        )
    )
    has_shock_or_combat = bool(
        re.search(
            r'\b(?:startl(?:ed|es|ing)?|shock(?:ed|ing)?|sudden(?:ly)?|abrupt(?:ly)?|attack(?:s|ed|ing)?|dodg(?:es?|ing)|defens(?:ive|ively)|flinch(?:es|ing)?|recoils?|fight(?:s|ing)?|combat|martial|explos(?:ion|ive)|punch(?:es|ing)?|kick(?:s|ing)?|panic|skrämd|plötsligt|slagsmål|strid)\b',
            u_clean,
        )
    )
    return bool(has_calm_cue and not has_shock_or_combat)


def _soften_false_startle_combat_prose(text_in: str) -> str:
    s = str(text_in or '')
    if not s:
        return ''
    replacements = (
        (r'(?i)\binitiates?\s+a\s+rapid,?\s+full-body\s+lateral\s+shift\b', 'initiates a smooth, unhurried full-body posture transition'),
        (r'(?i)\binto\s+a\s+startled,?\s+defensive\s+posture\b', 'into a poised, relaxed posture'),
        (r'(?i)\bstartled,?\s+defensive\s+posture\b', 'poised, relaxed posture'),
        (r'(?i)\btransitions?\s+into\s+a\s+dynamic,?\s+low\s+crouch\s+with\s+both\s+arms\s+extended\s+forward\s+and\s+elbows\s+locked\b', 'transitions smoothly into a low grounded posture with relaxed, natural arm support'),
        (r'(?i)\bwith\s+both\s+arms\s+extended\s+forward\s+and\s+elbows\s+locked\b', 'with relaxed arms guiding her balance smoothly'),
        (r'(?i)\bas\s+the\s+head\s+snaps?\s+upward\s+and\s+shoulders\s+tense\s+in\s+a\s+sudden,?\s+reactive\s+motion\b', 'as she tilts her head softly with relaxed shoulders in a smooth, unhurried motion'),
        (r'(?i)\bhead\s+snaps?\s+upward\s+and\s+shoulders\s+tense\b', 'head tilts softly with relaxed shoulders'),
        (r'(?i)\bin\s+a\s+sudden,?\s+reactive\s+motion\b', 'in a smooth, unhurried motion'),
        (r'(?i)\babruptly\s+reverses?\s+posture\b', 'smoothly transitions her posture'),
        (r'(?i)\ba\s+sudden,?\s+high-amplitude\s+kinetic\s+release(?:\s+from\s+the\s+prior\s+crouch)?\b', 'a fluid, graceful continuation of her movement'),
        (r'(?i)\beyes\s+wide\s+with\s+focused\s+intensity\b', 'gaze warm and relaxed'),
    )
    for pat_r, rep_r in replacements:
        s = re.sub(pat_r, rep_r, s)
    return s


_TURN_OR_REAR_VIEW_REQUEST_PAT = re.compile(
    r'(?i)\b(?:'
    r'turns?\s+around|turning\s+around|turned\s+around|spins?\s+around|spinning\s+around|twirls?(?:\s+around)?|twirling|pirouettes?|360[-\s]?degree|'
    r'turns?\s+180(?:[-\s°]*(?:degrees?|deg|grader))?|turning\s+180(?:[-\s°]*(?:degrees?|deg|grader))?|turned\s+180(?:[-\s°]*(?:degrees?|deg|grader))?|'
    r'rotat(?:es?|ing|ed)\s+(?:180(?:[-\s°]*(?:degrees?|deg|grader))?|around)|pivots?\s+180(?:[-\s°]*(?:degrees?|deg|grader))?|'
    r'180[-\s°]*(?:degrees?|deg|grader)?\s*(?:turn|rotation|spin|pivot|body\s+turn|vändning)|180\s*(?:degrees?|grader)\b|'
    r'walks?\s+away(?:\s+from\s+(?:the\s+)?camera)?|walking\s+away(?:\s+from\s+(?:the\s+)?camera)?|'
    r'turns?\s+away(?:\s+from\s+(?:the\s+)?camera)?|turning\s+away(?:\s+from\s+(?:the\s+)?camera)?|turned\s+away(?:\s+from\s+(?:the\s+)?camera)?|'
    r'facing\s+away(?:\s+from\s+(?:the\s+)?camera)?|faces?\s+away(?:\s+from\s+(?:the\s+)?camera)?|'
    r'head\s+(?:turned|facing|angled)\s+away(?:\s+from\s+(?:the\s+)?camera)?|'
    r'(?:with\s+)?(?:her|his|their)\s+back\s+(?:turned|to\s+(?:the\s+)?camera|facing\s+(?:the\s+)?camera)|'
    r'shows?(?:ing)?\s+(?:her|his|their)\s+back|from\s+behind|rear[-\s]?view|back[-\s]?view|back\s+of\s+(?:her|his|their)\s+head|'
    r'expos(?:es?|ing)\s+(?:(?:her|his|their|the)\s+|<\s*subject\s*\d+\s*>\'s\s+)(?:bare\s+)?(?:rear|back|buttocks|glutes)|'
    r'present(?:s|ing)\s+(?:(?:her|his|their|the)\s+|<\s*subject\s*\d+\s*>\'s\s+)(?:bare\s+)?(?:rear|back|buttocks|glutes)|'
    r'over\s+(?:her|his|their)\s+shoulder|'
    r'vänder\s+sig(?:\s+om|\s+bort|\s+180(?:\s*grader|°)?)?|roterar\s+180(?:\s*grader|°)?|snurrar\s+runt|med\s+ryggen\s+mot|visar\s+ryggen|bakifrån|går\s+bort(?:\s+från\s+kameran)?|över\s+axeln'
    r')\b'
)

_REAR_VIEW_ACTIVE_CLAUSE_PAT = re.compile(
    r'(?i)\b(?:'
    r'turns?\s+around|turning\s+around|turned\s+around|'
    r'turns?\s+180(?:[-\s°]*(?:degrees?|deg|grader))?|turning\s+180(?:[-\s°]*(?:degrees?|deg|grader))?|turned\s+180(?:[-\s°]*(?:degrees?|deg|grader))?|'
    r'rotat(?:es?|ing|ed)\s+(?:180(?:[-\s°]*(?:degrees?|deg|grader))?|around)|pivots?\s+180(?:[-\s°]*(?:degrees?|deg|grader))?|'
    r'180[-\s°]*(?:degrees?|deg|grader)?\s*(?:turn|rotation|body\s+turn|vändning)|'
    r'walks?\s+away(?:\s+from\s+(?:the\s+)?camera)?|walking\s+away(?:\s+from\s+(?:the\s+)?camera)?|'
    r'turns?\s+away(?:\s+from\s+(?:the\s+)?camera)?|turning\s+away(?:\s+from\s+(?:the\s+)?camera)?|turned\s+away(?:\s+from\s+(?:the\s+)?camera)?|'
    r'facing\s+away(?:\s+from\s+(?:the\s+)?camera)?|faces?\s+away(?:\s+from\s+(?:the\s+)?camera)?|'
    r'head\s+(?:turned|facing|angled)\s+away(?:\s+from\s+(?:the\s+)?camera)?|'
    r'(?:with\s+)?(?:her|his|their)\s+back\s+(?:turned|to\s+(?:the\s+)?camera|facing\s+(?:the\s+)?camera)|'
    r'shows?(?:ing)?\s+(?:her|his|their)\s+back|from\s+behind|rear[-\s]?view|back[-\s]?view|back\s+of\s+(?:her|his|their)\s+head|'
    r'expos(?:es?|ing)\s+(?:(?:her|his|their|the)\s+|<\s*subject\s*\d+\s*>\'s\s+)(?:bare\s+)?(?:rear|back|buttocks|glutes)|'
    r'present(?:s|ing)\s+(?:(?:her|his|their|the)\s+|<\s*subject\s*\d+\s*>\'s\s+)(?:bare\s+)?(?:rear|back|buttocks|glutes)|'
    r'vänder\s+sig(?:\s+om|\s+bort|\s+180(?:\s*grader|°)?)?|roterar\s+180(?:\s*grader|°)?|med\s+ryggen\s+mot|visar\s+ryggen|bakifrån|går\s+bort'
    r')\b'
)

_FRONT_CAMERA_RECOVERY_PAT = re.compile(
    r'(?i)\b(?:'
    r'turns?\s+back(?:\s+around)?(?:\s+to\s+face|\s+toward)?|turning\s+back(?:\s+around)?|'
    r'faces?\s+(?:the\s+)?camera\s+again|completes?\s+(?:a\s+|her\s+|his\s+|their\s+)?(?:full\s+)?(?:360|spin|turn)(?:\s+to\s+face)?|'
    r'vänder\s+sig\s+tillbaka|möter\s+kameran\s+igen'
    r')\b'
)


def _text_requests_turn_or_rear_view(text_in: str) -> bool:
    return bool(_TURN_OR_REAR_VIEW_REQUEST_PAT.search(str(text_in or '')))


def _shot_holds_rear_view(shot_txt: str, prev_rear_latched: bool = False) -> bool:
    s = str(shot_txt or '')
    if not s:
        return bool(prev_rear_latched)
    has_rear = bool(_REAR_VIEW_ACTIVE_CLAUSE_PAT.search(s))
    has_front_rec = bool(_FRONT_CAMERA_RECOVERY_PAT.search(s))
    if has_rear and has_front_rec:
        last_rear = max((m.end() for m in _REAR_VIEW_ACTIVE_CLAUSE_PAT.finditer(s)), default=-1)
        last_rec = max((m.end() for m in _FRONT_CAMERA_RECOVERY_PAT.finditer(s)), default=-1)
        return bool(last_rear > last_rec)
    if has_front_rec:
        return False
    if has_rear:
        return True
    return bool(prev_rear_latched)


def _has_sequential_posture_or_undress_transition(user_scene_input: str) -> bool:
    txt = _normalize_common_prompt_typos(_strip_compiler_wrapper_prefixes(user_scene_input))
    if not txt:
        return False
    has_posture_shift = bool(
        re.search(
            r'(?i)\b(?:moves?\s+to\s+(?:lay|lie|sit|kneel|stand)|lays?\s+down|lies?\s+down|lay\s+down|lie\s+down|lying\s+down|sits?\s+down|kneels?\s+down|stands?\s+up|gets?\s+on\s+(?:her|his|their)\s+(?:back|knees)|on\s+(?:her|his|their)\s+back|turns?\s+around|turning\s+around|spins?\s+around|spinning\s+around|lägger\s+sig|sätter\s+sig|ställer\s+sig|reser\s+sig|går\s+ner\s+på\s+knä|vänder\s+sig(?:\s+om)?|snurrar\s+runt)\b',
            txt,
        )
    )
    has_undress_seq = bool(
        re.search(
            r'(?i)\b(?:removes?\s+(?:her|his|their)|takes?\s+off\s+(?:her|his|their)|pulls?\s+(?:down|off)\s+(?:her|his|their)|slips?\s+off\s+(?:her|his|their)|unbuttons?|unzips?|strips?\s+off|tar\s+av\s+sig|klär\s+av\s+sig)\b',
            txt,
        )
    )
    return bool(has_posture_shift or has_undress_seq)


def _extract_initial_starting_pose_for_block1(text_in: str, has_reference_image: bool = False) -> str:
    txt = re.sub(r'\s+', ' ', _normalize_common_prompt_typos(_strip_compiler_wrapper_prefixes(text_in))).strip()
    if not txt or not _has_sequential_posture_or_undress_transition(txt):
        return txt
    first_sent = re.split(r'(?<=[.!?])\s+', txt)[0].strip()
    seq_split_pat = re.compile(
        r'(?i)(?:,\s*|\s+)(?:and\s+)?(?:(?:slowly|gently|gradually|quietly|softly|carefully|sensually|then)\s+)*(?:removes?|takes?\s+off|pulls?\s+(?:down|off)|slips?\s+off|unbuttons?|unzips?|strips?\s+off|moves?\s+to\s+(?:lay|lie|sit|kneel)|lays?\s+down|lies?\s+down|lay\s+down|lie\s+down|sits?\s+down|kneels?\s+down|turns?\s+around|turning\s+around|spins?\s+around|tar\s+av|klär\s+av|lägger\s+sig|sätter\s+sig|vänder\s+sig(?:\s+om)?|snurrar\s+runt)\b'
    )
    m_seq = seq_split_pat.search(first_sent)
    if m_seq and m_seq.start() >= 4:
        subj_np = first_sent[:m_seq.start()].strip(' ,;:-')
        if re.search(r'(?i)\b(?:woman|man|girl|boy|person|warrior|character|protagonist|lady|gentleman|dancer|singer|performer|model|orc|elf|kvinna|karaktär|tjej|kille)\b', subj_np):
            subj_cap = subj_np[0].upper() + subj_np[1:]
            if has_reference_image:
                return f'{subj_cap} poised in the exact initial starting posture, attire, and framing of the reference image before beginning the sequential movement.'
            return f'{subj_cap} poised in the initial opening stance and attire at the start of the scene.'
    if has_reference_image:
        return 'The protagonist poised in the exact initial starting posture, attire, and framing of the reference image before beginning the sequential movement.'
    return first_sent


def _split_general_narrative_beats(user_scene_input: str, num_shots: int, continuity_mode: str = 'locked_stage_environment', allow_locked_stage_posture_beats: bool = False) -> list:
    target_n = max(1, int(num_shots or 1))
    txt = str(user_scene_input or '').strip()
    txt = re.sub(r'(?is)\[MANDATORY MULTI-IMAGE REFERENCE BINDING\]:.*?\n\n', '', txt).strip()
    txt = re.sub(r'(?is)\[SUNO\s+RHYTHMIC[\s\S]*$', '', txt).strip()
    txt = re.sub(r'(?is)\bBLOCK\s*\d+\b|\[\s*IMAGE\s*\]', ' ', txt).strip()
    if not txt:
        return []
    # Match BOTH bracketed headers without colons ([Shot 1], [Act 2]) AND unbracketed headers with colon/dash (Shot 1:, Act 2 -)
    act_header_re = re.compile(
        r'(?i)^\s*(?:\[\s*(?:ACT|SHOT|SCENE|SCEN|AKT)\s*\d+\s*\](?:\s*\([^)\n]*\))?\s*[:\-]*\s*|(?:ACT|SHOT|SCENE|SCEN|AKT)\s*\d+\s*(?:\([^)\n]*\)\s*)?[:\-]+\s*)'
    )
    explicit_act_parts = re.split(
        r'(?im)(?:^|\s+)(?=\[\s*(?:ACT|SHOT|SCENE|SCEN|AKT)\s*\d+\s*\]|(?:ACT|SHOT|SCENE|SCEN|AKT)\s*\d+\s*(?:\([^)\n]*\)\s*)?[:\-])',
        txt,
    )
    act_blocks = []
    preamble_prefix = ''
    for raw_part in explicit_act_parts:
        part_s = re.sub(r'\s+', ' ', str(raw_part or '')).strip()
        if not part_s:
            continue
        if act_header_re.match(part_s):
            body_act = act_header_re.sub('', part_s).strip(' ,;:-')
            body_act = re.sub(
                r'(?i)^\s*(?:\[\s*(?:SCENE[\s_-]*CUT|HARD[\s_-]*CUT|SMASH[\s_-]*CUT)\s*\]|\b(?:smash\s+cut\s+to|match\s+cut\s+to|hard\s+cut\s+to|scene\s+cut\s+to|cut\s+to)\b)\s*[:,\-]?\s*',
                '',
                body_act,
            ).strip()
            if len(body_act) >= 6:
                act_blocks.append(body_act)
        elif not act_blocks:
            preamble_prefix = part_s.strip()
    if len(act_blocks) < 2 and continuity_mode not in ('continuous_one_shot', 'hollywood_multi_scene_cuts') and not allow_locked_stage_posture_beats:
        return []
    if len(act_blocks) >= 2:
        k_acts = len(act_blocks)
        mapped_acts = []
        for s_idx in range(target_n):
            if k_acts <= target_n:
                if s_idx < k_acts:
                    act_i = s_idx
                    is_cut_a = bool(s_idx >= 1 and continuity_mode == 'hollywood_multi_scene_cuts')
                    is_ext_tail = False
                else:
                    act_i = k_acts - 1
                    is_cut_a = False
                    is_ext_tail = True
            else:
                b_start_a = (s_idx * k_acts) // target_n
                b_end_a = max(b_start_a + 1, ((s_idx + 1) * k_acts) // target_n)
                act_i = b_start_a
                is_cut_a = bool(s_idx >= 1 and continuity_mode == 'hollywood_multi_scene_cuts')
                is_ext_tail = False
                if b_end_a > b_start_a + 1:
                    joined_a = ' '.join((act_blocks[j].rstrip('. ') + '.' for j in range(b_start_a, min(k_acts, b_end_a)))).strip()
                    mapped_acts.append({
                        'shot_idx': s_idx + 1,
                        'beat_idx': act_i,
                        'text': f'{preamble_prefix} {joined_a}'.strip() if (s_idx == 0 and preamble_prefix) else joined_a,
                        'act_body': joined_a,
                        'preamble': preamble_prefix if s_idx == 0 else '',
                        'is_scene_cut': is_cut_a,
                        'from_explicit_acts': True,
                        'is_extended_climax': False,
                    })
                    continue
            core_act_txt = act_blocks[act_i]
            full_s0_txt = f'{preamble_prefix} {core_act_txt}'.strip() if (s_idx == 0 and preamble_prefix) else core_act_txt
            mapped_acts.append({
                'shot_idx': s_idx + 1,
                'beat_idx': act_i,
                'text': full_s0_txt,
                'act_body': core_act_txt,
                'preamble': preamble_prefix if s_idx == 0 else '',
                'is_scene_cut': is_cut_a,
                'from_explicit_acts': True,
                'is_extended_climax': is_ext_tail,
            })
        return mapped_acts
    explicit_cut_split = re.split(
        r'(?i)(?:\[\s*(?:SCENE[\s_-]*CUT|HARD[\s_-]*CUT|SMASH[\s_-]*CUT)\s*\]|\b(?:smash\s+cut\s+to|match\s+cut\s+to|hard\s+cut\s+to|scene\s+cut\s+to|cut\s+to|klipp\s+till|scenklipp\s+till|scenbyte\s+till)\b)\s*[:,\-]?\s*',
        txt,
    )
    explicit_segments = [re.sub(r'\s+', ' ', seg).strip(' ,;:-') for seg in explicit_cut_split if len(seg.strip(' ,;:-')) >= 6]
    has_user_cut_tokens = len(explicit_segments) >= 2
    raw_clauses = []
    cut_flags = []
    source_pool = explicit_segments if has_user_cut_tokens else [txt]
    clause_delim = re.compile(
        r'(?:(?<=[.!?])\s+|;\s+|\s*,\s*(?=(?:and\s+then|then\s+(?:she|he|they|the)|before\s+\w+ing|after\s+which|sedan\s+|och\s+sedan|varefter\s+|och\s+(?:går|kliver|springer|sätter\s+sig|lägger\s+sig|tar\s+av|klär\s+av|flyger|kör|rider)|and\s+(?:walks?|steps?|runs?|exits?|emerges?|gets?\s+into|climbs?\s+into|boards?|mounts?|sits?\s+(?:in|down)|moves?\s+to\s+(?:lay|lie|sit|kneel)|lays?\s+down|lies?\s+down|kneels?\s+down|stands?\s+up|removes?|takes?\s+off|flies?\s+away|drives?\s+away|rides?\s+away|takes?\s+off|soars?))\b)|\s+(?=(?:och\s+(?:sätter\s+sig|lägger\s+sig|flyger\s+iväg|kör\s+iväg|rider\s+iväg)|and\s+(?:moves?\s+to\s+(?:lay|lie|sit|kneel)|lays?\s+down|lies?\s+down|sits?\s+down|flies?\s+away|drives?\s+away|rides?\s+away|takes?\s+off))\b))',
        flags=re.IGNORECASE,
    )
    for seg_i, seg_txt in enumerate(source_pool):
        sub_parts = [re.sub(r'\s+', ' ', p).strip(' ,;:-') for p in clause_delim.split(seg_txt) if len(p.strip(' ,;:-')) >= 6]
        if not sub_parts:
            continue
        for sub_i, sp in enumerate(sub_parts):
            cleaned_sp = re.sub(r'^(?:and\s+then|and|och\s+sedan|sedan|och)\s+', '', sp, flags=re.IGNORECASE).strip()
            if not cleaned_sp:
                continue
            if not re.match(r'(?i)^(?:<subject\s*1>|she|he|they|the\s+|a\s+|an\s+|in\s+|inside\s+|outside\s+|out\s+|hon|han|de|karaktären)\b', cleaned_sp):
                cleaned_sp = f'<Subject 1> {cleaned_sp}'
            raw_clauses.append(cleaned_sp)
            cut_flags.append(bool(seg_i > 0 and sub_i == 0))
    if len(raw_clauses) < 2:
        return []
    mapped = []
    prev_beat_idx = -1
    for s_idx in range(target_n):
        b_idx = min(len(raw_clauses) - 1, int(math.floor(s_idx * len(raw_clauses) / float(target_n))))
        beat_txt = raw_clauses[b_idx]
        is_new_beat = (s_idx > 0 and b_idx != prev_beat_idx)
        if continuity_mode == 'hollywood_multi_scene_cuts':
            is_cut = bool(is_new_beat and (cut_flags[b_idx] or not has_user_cut_tokens))
        else:
            is_cut = False
        mapped.append({'shot_idx': s_idx + 1, 'beat_idx': b_idx, 'text': beat_txt, 'is_scene_cut': is_cut, 'from_explicit_acts': False, 'is_extended_climax': False})
        prev_beat_idx = b_idx
    return mapped


def _analyze_scene_cast_and_extras(
    user_scene_input: str = '',
    subject_stance_posture: str = '',
    background_extras_crowd: str = '',
    slot2_is_dual_subject: bool = False,
    age_difference: str = '',
) -> dict:
    raw_u = str(user_scene_input or '').strip()
    clean_u_cast = re.sub(r'(?is)\[MANDATORY MULTI-IMAGE REFERENCE BINDING\]:.*?\n\n', '', raw_u)
    clean_u_cast = re.split(r'(?i)\b(?:Use Reference Slot #1|Preserve the primary protagonist|Preserve the primary character|Use Reference Video Slot #5|Use Reference Motion Video Slot #5)\b', clean_u_cast)[0].strip()
    raw_u = clean_u_cast
    u_low = raw_u.lower()
    st_low = str(subject_stance_posture or '').strip().lower()
    ex_low = str(background_extras_crowd or '').strip().lower()
    ad_low = str(age_difference or '').strip().lower()
    main_subj_tags = [int(m.group(1)) for m in re.finditer(r'(?i)<\s*(?:main[_\s-]*subject|character|char|karakt(?:ä|a)r)\s*(\d+)\s*>', raw_u)]
    legacy_subj_tags = [int(m.group(1)) for m in re.finditer(r'(?i)<\s*subject\s*(\d+)\s*>', raw_u)]
    if main_subj_tags:
        max_subj_tag = max(main_subj_tags)
    elif legacy_subj_tags:
        max_subj_tag = max(legacy_subj_tags)
    else:
        max_subj_tag = 2 if slot2_is_dual_subject else 1
    is_explicit_single_subject = ('single subject' in ad_low or ad_low.startswith(('none', 'single'))) and (not slot2_is_dual_subject) and (max_subj_tag < 2)
    has_two_person_combat = bool(
        re.search(
            r'(?i)\b(?:brawl(?:ing)?|fistfight|bar\s+fight|street\s+fight|duel(?:ing)?\s+(?:with|against)|sparring\s+with|fighting\s+(?:with|against)\s+(?:a|an|the|another|his|her|two)|clashing\s+with|wrestling\s+with|grappling\s+with|slagsmål|krogslagsmål|duell(?:erar)?\s+med|slåss\s+mot)\b',
            raw_u,
        )
    )
    is_brawl = st_low.startswith('epic_battlefield') or has_two_person_combat
    is_intimate = st_low.startswith(('nsfw_solo_or_couple', 'nsfw_threesome', 'nsfw_orgy')) or bool(
        re.search(r'(?i)\b(?:making\s+love|lovemaking|having\s+sex|intercourse|passionate\s+kiss(?:ing)?|kissing\s+(?:a|her|his|their)|embracing|cuddling|lovers|romantic\s+couple|threesome|foursome|orgy|gangbang|harem|älskog|älskar|kärlekspar|trekant|orgie)\b', raw_u)
    )
    is_bar = bool(
        re.search(r'(?i)\b(?:bar|tavern|pub|nightclub|club\s+lounge|saloon|inn|bartender|barstool|barhäng|taverna|krog|nattklubb)\b', raw_u)
    )
    is_city = bool(
        re.search(r'(?i)\b(?:city\s+street|busy\s+street|downtown|marketplace|bazaar|plaza|town\s+square|sidewalk|crosswalk|pedestrians|urban\s+crowd|stadsvy|stadsgata|torg|marknad|folkmassa|stadsmyller)\b', raw_u)
    )
    is_dialogue = bool(
        re.search(r'(?i)\b(?:interview(?:ing|s|ed)?|co-?anchor|co-?host|talk\s+show|podcast|debate|conversing\s+with|talking\s+(?:with|to)|chatting\s+with|sitting\s+(?:across\s+from|beside|next\s+to)\s+(?:a|an|the|another|her|his)|intervju(?:ar)?|samtal(?:ar)?|pratar\s+med)\b', raw_u)
    )
    is_studio = bool(
        re.search(r'(?i)\b(?:broadcast\s+studio|television\s+studio|news\s+desk|concert\s+stage|live\s+audience|studio\s+audience|tv-studio|publik)\b', raw_u)
    )
    if is_explicit_single_subject:
        main_cast_count = 1
    elif st_low.startswith('nsfw_orgy') or re.search(r'(?i)\b(?:orgy|gangbang|harem|orgie|6\+\s*pers)\b', raw_u):
        main_cast_count = max(max_subj_tag, 4)
    elif st_low.startswith('nsfw_threesome') or re.search(r'(?i)\b(?:threesome|foursome|trekant|three\s+(?:characters|people|subjects|lovers|fighters|orcs)|3\s+(?:characters|people|subjects))\b', raw_u):
        main_cast_count = max(max_subj_tag, 3)
    elif max_subj_tag >= 2 or slot2_is_dual_subject or is_dialogue or has_two_person_combat or (is_intimate and not re.search(r'(?i)\b(?:solo|masturbat(?:ing|ion)|alone|ensam)\b', raw_u)) or re.search(r'(?i)\b(?:two\s+(?:characters|people|subjects|women|men|fighters|warriors|lovers|partners|figures)|romantic\s+couple|married\s+couple|co-?star|opponent)\b', raw_u):
        main_cast_count = max(max_subj_tag, 2)
    else:
        main_cast_count = 1
    has_multi_main_cast = (main_cast_count >= 2)
    if is_brawl:
        scene_archetype = 'brawl_combat'
    elif is_intimate:
        scene_archetype = 'intimate_lovemaking'
    elif is_dialogue:
        scene_archetype = 'dialogue_interview'
    elif is_bar:
        scene_archetype = 'bar_social'
    elif is_city:
        scene_archetype = 'city_street'
    elif is_studio:
        scene_archetype = 'studio_stage'
    else:
        scene_archetype = 'solo_or_custom'
    if ex_low.startswith('none_isolated'):
        extras_mode = 'none_isolated_main_cast'
    elif ex_low.startswith('sparse_2_to_4'):
        extras_mode = 'sparse_2_to_4_extras'
    elif ex_low.startswith('social_bar'):
        extras_mode = 'social_bar_tavern_club_patrons'
    elif ex_low.startswith('city_street'):
        extras_mode = 'city_street_pedestrians_crowd'
    elif ex_low.startswith('brawl_combat'):
        extras_mode = 'brawl_combat_fighters_arena'
    elif ex_low.startswith('studio_crew'):
        extras_mode = 'studio_crew_or_audience'
    elif ex_low.startswith('intimate_group'):
        extras_mode = 'intimate_group_companions'
    else:
        explicit_bar_crowd = bool(re.search(r'(?i)\b(?:bartender|bar\s+patrons|tavern\s+patrons|crowded\s+(?:bar|tavern|pub|club|nightclub)|gäster\s+i\s+baren|krogmiljö\s+med\s+gäster)\b', raw_u))
        explicit_city_crowd = bool(re.search(r'(?i)\b(?:pedestrians|urban\s+crowd|crowded\s+street|busy\s+(?:city|street|boulevard|plaza|market)|bustling\s+(?:city|street|market)|myllrande\s+stad|stadsmyller|folkmassa|fotgängare)\b', raw_u))
        if st_low.startswith('standing_social') or explicit_bar_crowd:
            extras_mode = 'social_bar_tavern_club_patrons'
        elif explicit_city_crowd:
            extras_mode = 'city_street_pedestrians_crowd'
        elif st_low.startswith('epic_battlefield') or (is_brawl and re.search(r'(?i)\b(?:battlefield|army|armies|arena\s+crowd|surrounding\s+fighters|slagfält|armé)\b', raw_u)):
            extras_mode = 'brawl_combat_fighters_arena'
        elif st_low.startswith(('nsfw_threesome', 'nsfw_orgy')) or (is_intimate and main_cast_count >= 3):
            extras_mode = 'intimate_group_companions'
        elif is_studio and re.search(r'(?i)\b(?:audience|crowd|spectators|camera\s+crew|publik|åskådare)\b', raw_u):
            extras_mode = 'studio_crew_or_audience'
        elif re.search(r'(?i)\b(?:statister|background\s+extras|bystanders\s+in\s+the\s+background)\b', raw_u):
            extras_mode = 'sparse_2_to_4_extras'
        else:
            extras_mode = 'none_isolated_main_cast'
    has_background_extras = (extras_mode != 'none_isolated_main_cast')
    extras_phrase_map = {
        'sparse_2_to_4_extras': 'with 2 to 4 natural background extras (statister) positioned in the midground and background depth with distinct anatomical separation',
        'social_bar_tavern_club_patrons': 'with lively social bar/tavern patrons, a bartender, and conversing guests (statister) populating the background tables and counter',
        'city_street_pedestrians_crowd': 'with natural city pedestrians and urban street crowd extras (statister) walking through the background street and plaza depth',
        'brawl_combat_fighters_arena': 'with dynamic brawling combatants and arena/battlefield fighters (statister) clashing in the surrounding background environment',
        'studio_crew_or_audience': 'with an engaged studio audience and production crew extras (statister) seated in the background studio depth',
        'intimate_group_companions': 'with sensual adult companions and group participants positioned in cohesive proximity with distinct anatomical separation and zero limb fusion',
    }
    extras_sound_map = {
        'sparse_2_to_4_extras': 'subtle background presence and room ambience',
        'social_bar_tavern_club_patrons': 'lively bar/tavern crowd murmur, clinking glasses, and warm social room acoustics',
        'city_street_pedestrians_crowd': 'authentic urban city street ambience, distant footsteps, and city life acoustics',
        'brawl_combat_fighters_arena': 'visceral combat impacts, crowd commotion, and dynamic brawl foley',
        'studio_crew_or_audience': 'authentic live studio room acoustics and subtle audience presence',
        'intimate_group_companions': 'intimate skin-on-skin contact foley and natural room acoustics',
    }
    extras_phrase = extras_phrase_map.get(extras_mode, '')
    extras_sound = extras_sound_map.get(extras_mode, '')
    clean_u_cast = re.sub(r'(?is)\[MANDATORY MULTI-IMAGE REFERENCE BINDING\]:.*?\n\n', '', raw_u)
    clean_u_cast = re.split(r'(?i)\b(?:Use Reference Slot #1|Preserve the primary protagonist|Preserve the primary character|Use Reference Video Slot #5|Use Reference Motion Video Slot #5)\b', clean_u_cast)[0].strip()
    _char_tag_pat = r'(?:main[_\s-]*subject|character|char|karakt(?:ä|a)r|subject)'
    m_subj1_desc = re.search(rf'(?i)((?:a|an|the)\s+[^.;\n]{{6,140}}?),\s*<\s*{_char_tag_pat}\s*1\s*>', clean_u_cast)
    if not m_subj1_desc:
        m_subj1_desc = re.search(rf'(?i)<\s*{_char_tag_pat}\s*1\s*>\s*(?:is\s+|:\s*|,\s*)?((?:a|an|the)\s+[^.;\n]{{6,140}})', clean_u_cast)
    if not m_subj1_desc:
        m_subj1_desc = re.search(
            r'(?i)^[^a-zA-Z]*((?:a|an|the)\s+[^.;\n]{8,130}?)\s+(?:is\s+seated|seated|sitting|standing|interviewing|talking|conversing|fighting|dueling|kissing|making\s+love)',
            clean_u_cast,
        )
    subj1_summary = re.sub(rf'(?i)<\s*{_char_tag_pat}\s*\d+\s*>', '', m_subj1_desc.group(1)).strip(' ,.') if m_subj1_desc else ''
    if len(subj1_summary) > 115:
        subj1_summary = subj1_summary[:115].rsplit(' ', 1)[0].strip(' ,.')
    m_subj2_desc = re.search(
        rf'(?i)(?:while\s+(?:she|he)\s+is\s+interviewing|interviewing|talking\s+(?:with|to)|conversing\s+with|fighting(?:\s+with|\s+against)?|dueling(?:\s+with)?|kissing|making\s+love\s+(?:with|to)|embracing|beside|next\s+to|across\s+from)\s+((?:a|an|the|another|his|her|two|three)\s+[^.;\n]+?)(?:,\s*<\s*{_char_tag_pat}\s*2\s*>|\.\s*|$)',
        clean_u_cast,
    )
    if not m_subj2_desc:
        m_subj2_desc = re.search(rf'(?i)((?:a|an|the)\s+[^.;\n]{{4,110}}?),\s*<\s*{_char_tag_pat}\s*2\s*>', clean_u_cast)
    if not m_subj2_desc:
        m_subj2_desc = re.search(rf'(?i)<\s*{_char_tag_pat}\s*2\s*>\s*(?:is\s+|:\s*|,\s*)?((?:a|an|the)\s+[^.;\n]{{4,110}})', clean_u_cast)
    subj2_summary = re.sub(rf'(?i)<\s*{_char_tag_pat}\s*\d+\s*>', '', m_subj2_desc.group(1)).strip(' ,.') if m_subj2_desc else ''
    if len(subj2_summary) > 125:
        subj2_summary = subj2_summary[:125].rsplit(' ', 1)[0].strip(' ,.')

    main_subjects_list = []
    for k_idx in range(1, main_cast_count + 1):
        if k_idx == 1:
            k_desc = subj1_summary or 'primary foreground protagonist from Reference Slot 1'
        elif k_idx == 2:
            k_desc = subj2_summary or 'distinct second foreground co-star with their own individual identity and attire from prompt/Slot 2'
        else:
            m_k = re.search(rf'(?i)<\s*{_char_tag_pat}\s*{k_idx}\s*>\s*(?:is\s+|:\s*|,\s*)?([^.;\n]{{4,100}})', clean_u_cast)
            if not m_k:
                m_k = re.search(rf'(?i)((?:a|an|the)\s+[^.;\n]{{4,100}}?),\s*<\s*{_char_tag_pat}\s*{k_idx}\s*>', clean_u_cast)
            k_desc = re.sub(rf'(?i)<\s*{_char_tag_pat}\s*\d+\s*>', '', m_k.group(1)).strip(' ,.') if m_k else f'distinct foreground main character #{k_idx} as specified in the prompt'
        main_subjects_list.append({'index': k_idx, 'tag': f'<Main_Subject {k_idx}>', 'char_id': f'char_{k_idx}', 'desc': k_desc})

    active_extra_roles_map = {
        'sparse_2_to_4_extras': [
            'active background extra moving naturally in the midground environment',
            'secondary background extra observing and interacting in the background depth',
        ],
        'social_bar_tavern_club_patrons': [
            'active bartender pouring drinks and tending the bar counter in the background',
            'active bar patrons conversing and clinking glasses at the background tables',
        ],
        'city_street_pedestrians_crowd': [
            'active city pedestrian walking across the background street depth',
            'active urban bystander moving naturally through the background plaza',
        ],
        'brawl_combat_fighters_arena': [
            'active combatant clashing weapons in the midground arena',
            'active brawling fighter grappling and trading blows in the background',
        ],
        'studio_crew_or_audience': [
            'active studio camera operator tracking the broadcast desk in the background',
            'active live studio audience member reacting in the background seating',
        ],
        'intimate_group_companions': [
            'active adult companion participating closely in the midground',
            'secondary adult companion moving with distinct anatomical separation',
        ],
    }
    raw_active_extras = []
    if main_subj_tags and legacy_subj_tags:
        for s_idx in sorted(set(legacy_subj_tags)):
            m_ex = re.search(rf'(?i)<\s*subject\s*{s_idx}\s*>\s*(?:is\s+|:\s*|,\s*)?([^.;\n]{{4,100}})', clean_u_cast)
            if not m_ex:
                m_ex = re.search(rf'(?i)((?:a|an|the)\s+[^.;\n]{{4,100}}?),\s*<\s*subject\s*{s_idx}\s*>', clean_u_cast)
            ex_d = m_ex.group(1).strip(' ,.') if m_ex else f'active background extra #{s_idx}'
            raw_active_extras.append(ex_d)
    for m_bg_act in re.finditer(
        r'(?i)\b(?:in\s+the\s+background|behind\s+(?:her|him|them)|at\s+the\s+bar|in\s+the\s+crowd|meanwhile)\s*,?\s*((?:a|an|the|two|three|several)\s+[^.;\n]{8,95})',
        clean_u_cast,
    ):
        cand_act = re.sub(r'(?i)<\s*(?:main[_\s-]*)?subject\s*\d+\s*>', '', m_bg_act.group(1)).strip(' ,.')
        if cand_act and cand_act not in raw_active_extras:
            raw_active_extras.append(cand_act)
    if has_background_extras and not raw_active_extras:
        raw_active_extras.extend(active_extra_roles_map.get(extras_mode, []))
    active_extra_subjects = [
        {'index': idx_e + 1, 'tag': f'<Extra {idx_e + 1}>', 'desc': desc_e}
        for idx_e, desc_e in enumerate(raw_active_extras)
    ]
    active_subject_count = len(active_extra_subjects)
    if active_extra_subjects:
        active_subj_tags_str = '; '.join([f"{item['tag']} ({item['desc']})" for item in active_extra_subjects])
        extras_phrase = f"{extras_phrase} [{active_subj_tags_str}]" if extras_phrase else f"with active background extras [{active_subj_tags_str}]"

    clip77_split_header = ''
    if has_multi_main_cast:
        s1_short = subj1_summary if subj1_summary else 'the primary character from Reference Slot 1'
        s2_short = subj2_summary if subj2_summary else 'a distinct second main character with their own individual appearance and attire from the prompt'
        extra_main_str = (
            '; ' + '; '.join([f"{m['tag']} ({m['desc']})" for m in main_subjects_list[2:]])
            if len(main_subjects_list) > 2 else ''
        )
        clip77_split_header = (
            f"MULTI-CHARACTER SCENE ({main_cast_count} MAIN SUBJECTS): "
            f"ON THE LEFT is <Main_Subject 1> ({s1_short}); "
            f"ON THE RIGHT is <Main_Subject 2> ({s2_short}, a separate individual with their own facial identity and attributes as specified in the prompt — never a cloned duplicate of <Main_Subject 1>){extra_main_str}."
        )
        subj2_distinct_clause = (
            f"On the right side of the frame is <Main_Subject 2> ({subj2_summary}), rendered with their own individual facial identity, morphology, and attire as specified in the prompt — never an identical clone of <Main_Subject 1>"
            if subj2_summary else
            "On the right side of the frame is <Main_Subject 2>, rendered with their own distinct individual facial identity, morphology, and attire as specified in the prompt — never an identical clone of <Main_Subject 1>"
        )
        if scene_archetype == 'brawl_combat':
            cast_b1 = f"Dynamic foreground multi-character combat framing in razor-sharp 35mm f/5.6 deep focus: on the left is <Main_Subject 1> ({s1_short}) and on the right is <Main_Subject 2> ({s2_short}) engaging face-to-face on the exact same foreground combat plane at matching full-scale proportions ({subj2_distinct_clause})"
        elif scene_archetype == 'intimate_lovemaking':
            cast_b1 = f"Intimate foreground {main_cast_count}-character framing in razor-sharp 35mm f/5.6 deep focus where <Main_Subject 1> ({s1_short}) on the left and <Main_Subject 2> ({s2_short}) on the right share the exact same foreground plane in close physical contact with distinct anatomical separation and zero limb fusion ({subj2_distinct_clause})"
        elif scene_archetype == 'dialogue_interview':
            cast_b1 = f"Balanced foreground {main_cast_count}-character framing in razor-sharp 35mm f/5.6 deep focus: on the left is <Main_Subject 1> ({s1_short}) and on the right is <Main_Subject 2> ({s2_short}) positioned side-by-side on the exact same foreground plane at matching co-star scale ({subj2_distinct_clause})"
        else:
            cast_b1 = f"Balanced foreground {main_cast_count}-character composition in razor-sharp 35mm f/5.6 deep focus keeping all {main_cast_count} main subjects ({', '.join([m['tag'] for m in main_subjects_list])}) on the same foreground plane at matching scale ({subj2_distinct_clause})"
        if extras_phrase:
            cast_b1 = f'{cast_b1}, {extras_phrase}.'
        else:
            cast_b1 = f'{cast_b1} (strictly {main_cast_count} distinct foreground main subjects, zero unrequested background heads).'
    elif extras_phrase:
        cast_b1 = f'Foreground protagonist <Main_Subject 1> in razor-sharp focus {extras_phrase}.'
    else:
        cast_b1 = ''
    vlm_cast_lines = []
    if has_multi_main_cast:
        vlm_cast_lines.append(
            f'- DYNAMIC MULTI-CHARACTER FOREGROUND CAST ({main_cast_count} DISTINCT MAIN SUBJECTS — ARCHETYPE: {scene_archetype.upper()}): Increment <Main_Subject 1> through <Main_Subject {main_cast_count}> for each foreground protagonist. Stage <Main_Subject 1> ({subj1_summary or "primary character"}) on the left and <Main_Subject 2>'
            + (f' ({subj2_summary})' if subj2_summary else '')
            + (', plus ' + ', '.join([f"{m['tag']} ({m['desc']})" for m in main_subjects_list[2:]]) if len(main_subjects_list) > 2 else '')
            + ' on the right on the EXACT SAME FOREGROUND PLANE in razor-sharp 35mm f/5.6 deep focus at matching full-scale proportions. CRITICAL INDIVIDUALITY RULE: Each <Main_Subject k> is a distinct individual — bind Reference Slot #1 strictly to <Main_Subject 1>, and render <Main_Subject 2> strictly according to <Main_Subject 2>\'s own description in the user prompt (preserving each character\'s own prompted morphology, gender, and attire) without cloning <Main_Subject 1>\'s exact face onto <Main_Subject 2>!'
        )
    if extras_phrase:
        vlm_cast_lines.append(
            f'- ACTIVE BACKGROUND EXTRAS / STATISTER ({extras_mode} — {active_subject_count} ACTIVE EXTRAS): Increment <Extra 1> through <Extra {max(1, active_subject_count)}> ONLY in the specific shots where background extras (statister) belong ({extras_phrase}), keeping <Extra m> background extras visually distinct from the foreground <Main_Subject k> protagonists and NEVER using <Subject 1> for background extras.'
        )
    elif not has_multi_main_cast:
        vlm_cast_lines.append(
            '- ISOLATED SOLO CAST (none_isolated_main_cast): Render strictly ONE unified foreground protagonist (<Main_Subject 1>) in frame with zero unrequested background characters or extra heads.'
        )
    if has_multi_main_cast and has_background_extras:
        continuity_lock = f'Maintain all {main_cast_count} distinct foreground protagonists (<Main_Subject 1> .. <Main_Subject {main_cast_count}>) in razor-sharp f/5.6 deep focus on the same foreground plane alongside the {active_subject_count} active background extras (<Extra 1> .. <Extra {max(1, active_subject_count)}>)'
    elif has_multi_main_cast:
        continuity_lock = f'Maintain all {main_cast_count} distinct foreground protagonists (<Main_Subject 1> on the left and <Main_Subject 2> on the right) in razor-sharp f/5.6 deep focus on the same foreground plane at matching scale without cloning <Main_Subject 1>\'s face onto <Main_Subject 2>'
    elif has_background_extras:
        continuity_lock = f'Maintain the foreground protagonist <Main_Subject 1> in sharp focus while staging background extras (<Extra 1> .. <Extra {max(1, active_subject_count)}>) ONLY in the environments where the narrative places them'
    else:
        continuity_lock = 'Maintain one single unified protagonist (<Main_Subject 1>) in frame'
    return {
        'main_cast_count': main_cast_count,
        'main_subjects': main_subjects_list,
        'active_subject_count': active_subject_count,
        'active_subjects': active_extra_subjects,
        'has_multi_main_cast': has_multi_main_cast,
        'scene_archetype': scene_archetype,
        'extras_mode': extras_mode,
        'has_background_extras': has_background_extras,
        'extras_phrase': extras_phrase,
        'extras_sound': extras_sound,
        'subj1_summary': subj1_summary,
        'subj2_summary': subj2_summary,
        'clip77_split_header': clip77_split_header,
        'cast_b1_injection': cast_b1,
        'cast_vlm_directive': '\n'.join(vlm_cast_lines),
        'cast_continuity_lock': continuity_lock,
    }


def _resolve_3axis_director_directives(subject_stance_posture: str = '', body_choreography_preset: str = '', camera_trajectory_arc: str = '', user_scene_input: str = '', background_extras_crowd: str = '', slot2_is_dual_subject: bool = False, age_difference: str = '') -> dict:
    st_low = str(subject_stance_posture or '').strip().lower()
    ch_low = str(body_choreography_preset or '').strip().lower()
    arc_low = str(camera_trajectory_arc or '').strip().lower()
    u_low = str(user_scene_input or '').strip().lower()
    cast_info = _analyze_scene_cast_and_extras(user_scene_input, subject_stance_posture, background_extras_crowd, slot2_is_dual_subject=slot2_is_dual_subject, age_difference=age_difference)
    is_crowd = any(st_low.startswith(k) for k in ('standing_social', 'epic_battlefield', 'nsfw_threesome', 'nsfw_orgy')) or bool(cast_info['has_background_extras']) or bool(cast_info['has_multi_main_cast'])
    force_cam = (bool(arc_low) and not arc_low.startswith(('follow_02', 'auto'))) or st_low.startswith('story_vehicle') or ch_low.startswith(('running_action', 'catwalk_runway', 'story_multi_act'))
    sit_phrase = 'seated naturally in a grounded, comfortable sitting posture matching the scene environment'
    stance_map = {
        'standing_upright': 'standing tall and upright in a grounded full-posture stance',
        'sitting_table_bar_or_cockpit': sit_phrase,
        'reclining_lounging': 'reclining comfortably in a relaxed lounging posture',
        'lying_horizontal': 'lying horizontally in a supple reclined position',
        'kneeling_crouching': 'poised in an intentional kneeling or low crouching stance',
        'standing_social_bar_or_city': 'standing in sharp foreground focus with lively social companions and patrons visible in the background depth',
        'epic_battlefield_army': 'standing as a heroic foreground commander in razor-sharp focus with a massive battlefield army formation fighting in the background',
        'story_vehicle_or_scene_transition': 'executing a multi-act spatial progression transitioning smoothly across environments or into a vehicle/mount as described in the prompt',
        'nsfw_solo_or_couple': 'staged in an uninhibited 1-to-2 subject intimate adult posture with natural skin contact and coherent anatomical proportions following the user prompt',
        'nsfw_threesome_or_group': 'staged in a multi-subject 3-to-5 person intimate adult group composition with distinct anatomical separation and zero limb fusion following the user prompt',
        'nsfw_orgy_or_harem_scene': 'staged in a multi-subject 6+ person adult ensemble composition with coherent companions and zero limb fusion following the user prompt',
    }
    stance_transition_map = {
        'standing_upright': 'smoothly transitions from the initial starting pose of <Picture 1> (Frame 0) into a tall, grounded upright standing stance',
        'sitting_table_bar_or_cockpit': f'smoothly transitions from the initial starting pose of <Picture 1> (Frame 0) into {sit_phrase}',
        'reclining_lounging': 'smoothly leans back and transitions from the initial starting pose of <Picture 1> (Frame 0) into a relaxed reclining lounging posture',
        'lying_horizontal': 'smoothly lowers and transitions from the initial starting pose of <Picture 1> (Frame 0) into a supple horizontal lying position',
        'kneeling_crouching': 'smoothly lowers their center of gravity and transitions from the initial starting pose of <Picture 1> (Frame 0) down into an intentional kneeling or low crouching stance',
        'standing_social_bar_or_city': 'smoothly transitions from the initial starting pose of <Picture 1> (Frame 0) into a poised foreground standing stance while social companions animate in the background depth',
        'epic_battlefield_army': 'smoothly transitions from the initial starting pose of <Picture 1> (Frame 0) into a commanding heroic battlefield stance as the army clashes in the background',
        'story_vehicle_or_scene_transition': 'initiates the multi-act spatial progression from the initial starting pose of <Picture 1> (Frame 0), moving naturally into the prompted environment or vehicle transition',
        'nsfw_solo_or_couple': 'smoothly transitions from the initial starting pose of <Picture 1> (Frame 0) into the prompted intimate adult posture with natural skin physics and coherent anatomical proportions',
        'nsfw_threesome_or_group': 'smoothly transitions from the initial starting pose of <Picture 1> (Frame 0) into the prompted 3-to-5 person intimate group posture with distinct anatomical separation',
        'nsfw_orgy_or_harem_scene': 'smoothly transitions from the initial starting pose of <Picture 1> (Frame 0) into the prompted 6+ person adult ensemble posture with coherent companions and zero limb fusion',
    }
    choreo_map = {
        'dance_music_video_groove': 'executing beat-synchronized music video dance choreography with rhythmic shoulder, torso, and hip groove',
        'dance_sensual_club': 'performing fluid sensual club dance movements with smooth body-rolls and rhythmic hip-sway',
        'catwalk_runway_strut': 'striding forward directly toward the retreating camera lens in a confident runway catwalk strut',
        'running_action_sprint': 'sprinting forward at high velocity with dynamic athletic stride and natural momentum',
        'combat_guard_and_parry': 'executing poised martial combat guard, defensive parries, and agile close-quarters footwork',
        'combat_heavy_weapon_strikes': 'unleashing powerful heavy weapon strikes and fluid attack combinations while keeping facial features clear',
        'social_toast_dining_chat': 'raising a glass in a social toast, drinking, conversing, and gesturing naturally',
        'story_multi_act_progression': 'progressing chronologically across distinct narrative acts (Act 1 setup ➔ Act 2 transition ➔ Act 3 culmination) faithful to the user prompt',
        'nsfw_sensual_solo_tease': 'performing unhurried sensual solo posing, supple spine and hip articulation, natural breathing, and alluring expressive gaze faithful to the user prompt',
        'nsfw_rhythmic_intimate_motion': 'maintaining continuous rhythmic intimate pelvic and torso motion with natural skin-on-skin physics, synchronized breathing, and coherent anatomical contact faithful to the user prompt',
    }
    arc_map = {
        'backward_track_low_to_high': 'smooth leading dolly gliding ahead of the forward-moving subject while sweeping vertically from a low heroic angle up to a high angle (subject faces and moves naturally forward in their direction of travel with zero backward walking)',
        'backward_track_mid_to_low': 'smooth leading dolly gliding ahead of the forward-moving subject while descending from eye-level mid-angle down to a low heroic angle (subject faces and moves naturally forward in their direction of travel with zero backward walking)',
        'backward_track_low_to_mid': 'smooth leading dolly gliding ahead of the forward-moving subject while rising from a low angle to steady eye-level mid-framing (subject faces and moves naturally forward in their direction of travel with zero backward walking)',
        'backward_track_high_to_low': 'smooth leading dolly gliding ahead of the forward-moving subject while sweeping from an elevated high angle down to a low heroic angle (subject faces and moves naturally forward in their direction of travel with zero backward walking)',
        'backward_track_mid_to_mid': 'smooth eye-level leading Steadicam gliding at constant distance ahead of the forward-moving subject (subject faces and moves naturally forward in their direction of travel with zero backward walking)',
        'outro_track_to_follow_low_to_high': 'leading Steadicam in Shots 1–2 that smoothly orbits 180 degrees in Shot 3 into a rear follow-cam rising from low to high angle as the subject moves forward toward the horizon',
        'outro_track_to_follow_mid_to_mid': 'eye-level leading Steadicam in Shots 1–2 that smoothly arcs 180 degrees in Shot 3 into an eye-level rear follow-cam behind the subject moving forward into the environment',
        'outro_track_to_follow_mid_to_low': 'mid-angle leading Steadicam in Shots 1–2 that smoothly arcs 180 degrees in Shot 3 into a low-angle rear follow-cam behind the forward-departing subject',
        'outro_track_to_follow_low_to_low': 'low-angle leading Steadicam in Shots 1–2 that smoothly arcs 180 degrees in Shot 3 into a low-angle rear follow-cam behind the forward-departing subject',
        'crane_ascent_street_to_aerial': 'continuous cinema crane and drone ascent starting at ground level in Shot 1 and rising high into a sweeping aerial view by the final shot',
    }
    stance_neg_map = {
        'standing_upright': '(sitting down, seated on chair, lying down, kneeling on floor, crouching low:1.65)',
        'sitting_table_bar_or_cockpit': '(standing upright, standing tall, walking across room, running sprint, lying flat on floor:1.70)',
        'reclining_lounging': '(standing upright, standing tall, stiff rigid upright posture, running sprint:1.70)',
        'lying_horizontal': '(standing upright, standing tall, walking around, seated upright at desk, running:1.75)',
        'kneeling_crouching': '(standing upright, standing tall, seated high on chair, walking tall:1.75)',
        'standing_social_bar_or_city': '(empty deserted void background, isolated empty room without background depth:1.55)',
        'epic_battlefield_army': '(peaceful empty studio room, isolated indoor portrait without battlefield depth:1.60)',
        'story_vehicle_or_scene_transition': '(frozen static room, motionless background without spatial progression:1.60)',
        'nsfw_solo_or_couple': '(censored, mosaic censorship, bar censor, stiff mannequin pose, unrequested extra crowd heads, fused limbs:1.75)',
        'nsfw_threesome_or_group': '(censored, mosaic censorship, solo isolated single person only, fused bodies, merged limbs, extra disembodied heads:1.75)',
        'nsfw_orgy_or_harem_scene': '(censored, mosaic censorship, solo isolated single person only, empty background, fused bodies, merged limbs:1.75)',
    }
    stance_conflict_map = {
        'standing_upright': (
            r'(?i)\b(?:sitting\s+(?:down|on|in|at)|seated\s+(?:on|in|at)|lying\s+(?:down|flat|horizontally)|kneeling\s+(?:down|low|on))\b',
            'standing tall and upright in a grounded stance',
        ),
        'sitting_table_bar_or_cockpit': (
            r'(?i)\b(?:standing\s+tall(?:\s+and\s+upright)?|stands?\s+tall(?:\s+and\s+upright)?|standing\s+upright|staying\s+upright|walking\s+across\s+the\s+room)\b',
            'remaining comfortably seated in a grounded sitting posture',
        ),
        'reclining_lounging': (
            r'(?i)\b(?:standing\s+tall(?:\s+and\s+upright)?|stands?\s+tall(?:\s+and\s+upright)?|standing\s+upright|staying\s+upright)\b',
            'reclining comfortably in a relaxed lounging posture',
        ),
        'lying_horizontal': (
            r'(?i)\b(?:standing\s+tall(?:\s+and\s+upright)?|stands?\s+tall(?:\s+and\s+upright)?|standing\s+upright|staying\s+upright|walking\s+across)\b',
            'lying horizontally in a supple reclined position',
        ),
        'kneeling_crouching': (
            r'(?i)\b(?:standing\s+tall(?:\s+and\s+upright)?|stands?\s+tall(?:\s+and\s+upright)?|standing\s+in\s+a\s+wide(?:\s*,\s*grounded)?\s+combat\s+stance(?:\s+with\s+one\s+leg\s+raised)?|in\s+her\s+grounded\s+raised-leg\s+stance|standing\s+upright|staying\s+upright(?:\s+in\s+frame)?)\b',
            'kneeling low on the knees in a grounded crouching posture',
        ),
    }
    choreo_neg_map = {
        'dance_music_video_groove': '(static frozen pose, motionless body, stiff rigid torso, standing still like a statue:1.75)',
        'dance_sensual_club': '(static frozen pose, stiff wooden hips, motionless rigid torso, robotic stillness:1.75)',
        'catwalk_runway_strut': '(standing stationary in place, sitting down, walking backward away from camera, static pose:1.70)',
        'running_action_sprint': '(standing still, slow sluggish walk, sitting down, static frozen legs, motionless pose:1.80)',
        'combat_guard_and_parry': '(passive relaxed slouching, hands in pockets, lifeless static posture:1.70)',
        'combat_heavy_weapon_strikes': '(passive motionless stance, limp arms, weak sluggish swing, static frozen pose:1.75)',
        'social_toast_dining_chat': '(frozen mannequin hands, stiff robotic arms, combat weapon swinging:1.60)',
        'story_multi_act_progression': '(frozen repetitive loop, identical static pose across all shots:1.65)',
        'nsfw_sensual_solo_tease': '(stiff rigid mannequin pose, frozen hips, lifeless static body, abrupt jerky twitching:1.75)',
        'nsfw_rhythmic_intimate_motion': '(static frozen pose, motionless hips, stiff rigid pelvis, frozen statue stillness, broken anatomical contact, detached floating limbs:1.85)',
    }
    arc_neg_map = {
        'backward_track_low_to_high': '(static locked-off camera, walking backwards, running backwards, zoom-in on forehead:1.65)',
        'backward_track_mid_to_low': '(static locked-off camera, walking backwards, running backwards, zoom-in on forehead:1.65)',
        'backward_track_low_to_mid': '(static locked-off camera, walking backwards, running backwards, zoom-in on forehead:1.65)',
        'backward_track_high_to_low': '(static locked-off camera, walking backwards, running backwards, zoom-in on forehead:1.65)',
        'backward_track_mid_to_mid': '(static locked-off camera, walking backwards, running backwards, zoom-in on forehead:1.65)',
        'outro_track_to_follow_low_to_high': '(static locked-off tripod camera without movement, walking backwards, abrupt jump cut:1.60)',
        'outro_track_to_follow_mid_to_mid': '(static locked-off tripod camera without movement, walking backwards, abrupt jump cut:1.60)',
        'outro_track_to_follow_mid_to_low': '(static locked-off tripod camera without movement, walking backwards, abrupt jump cut:1.60)',
        'outro_track_to_follow_low_to_low': '(static locked-off tripod camera without movement, walking backwards, abrupt jump cut:1.60)',
        'crane_ascent_street_to_aerial': '(static locked-off eye-level tripod camera, cramped indoor close-up in final shot:1.65)',
    }
    st_key = next((k for k in stance_map if st_low.startswith(k)), '')
    ch_key = next((k for k in choreo_map if ch_low.startswith(k)), '')
    arc_key = next((k for k in arc_map if arc_low.startswith(k)), '')
    st_phrase = stance_map.get(st_key, '')
    st_trans_phrase = stance_transition_map.get(st_key, '')
    ch_phrase = choreo_map.get(ch_key, '')
    arc_phrase = arc_map.get(arc_key, '')
    st_neg = stance_neg_map.get(st_key, '')
    ch_neg = choreo_neg_map.get(ch_key, '')
    arc_neg = arc_neg_map.get(arc_key, '')
    if arc_neg and _text_requests_turn_or_rear_view(user_scene_input):
        arc_neg = re.sub(r'(?i)\b(?:turned\s+back,\s*|rear\s+view,\s*|back\s+of\s+head,\s*)', '', arc_neg)
    (st_conf_pat, st_conf_repl) = stance_conflict_map.get(st_key, ('', ''))
    combined_3ax_neg = ', '.join([x for x in (st_neg, ch_neg, arc_neg) if x])
    vlm_lines = []
    if st_phrase:
        vlm_lines.append(
            f'- MANDATORY VIDEO POSTURE PROGRESSION ({st_key}): In BLOCK 1 ([IMAGE]), preserve the original starting pose from the reference image if provided, or follow the user prompt in T2I mode. In BLOCK 2 (VIDEO TIMELINE), start [Shot 1] from Frame 0 and animate <Subject 1> as they {st_trans_phrase}, then maintain {st_phrase} across subsequent shots while prioritizing all specific actions in the user prompt.'
        )
    if ch_phrase:
        vlm_lines.append(f'- MANDATORY BODY_CHOREOGRAPHY ({ch_key}): Animate the cast {ch_phrase} while faithfully executing every specific beat written in the user prompt.')
    if arc_phrase:
        vlm_lines.append(f'- MANDATORY CAMERA_TRAJECTORY_ARC ({arc_key}): Execute {arc_phrase}.')
    if cast_info['cast_vlm_directive']:
        vlm_lines.append(cast_info['cast_vlm_directive'])
    return {
        'stance_key': st_key,
        'choreo_key': ch_key,
        'arc_key': arc_key,
        'stance_phrase': st_phrase,
        'stance_transition_phrase': st_trans_phrase,
        'choreo_phrase': ch_phrase,
        'arc_phrase': arc_phrase,
        'stance_neg_tokens': st_neg,
        'choreo_neg_tokens': ch_neg,
        'arc_neg_tokens': arc_neg,
        'combined_3axis_neg': combined_3ax_neg,
        'stance_conflict_pat': st_conf_pat,
        'stance_conflict_repl': st_conf_repl,
        'is_multi_subject_crowd': is_crowd,
        'is_outro_follow': arc_key.startswith('outro_track_to_follow'),
        'force_camera_move': force_cam,
        'cast_info': cast_info,
        'vlm_directive': '\n'.join(vlm_lines),
    }


_EXPLICIT_EROTIC_PROMPT_REGEX = re.compile(
    r'(?i)\b(?:nude|nudity|naked|topless|bottomless|unclothed|undressed|nip\s*slip|nipples?|areolas?|pussy|vagina|labia|vulva|clit(?:oris)?|penis|dick|cock|erection|phallus|testicles?|anus|anal|genitals?|genitalia|sex|sexual|intercourse|penetration|penetrat(?:ing|ed)|blowjob|fellatio|cunnilingus|masturbat(?:ion|ing)|orgasm|cum(?:ming)?|semen|sperm|ejaculat(?:ion|ing)|milky\s+liquid|spread\s+legs|making\s+love|lovemaking|threesome|foursome|orgy|gangbang|harem|naken|nakna|avklädd|klär\s+av\s+sig|tar\s+av\s+sig|älskog|knulla(?:r|nde)?|suger|slickar|stönar|bröstvårt\w*|fitta\w*|kuk\w*|slida\w*|trekant|orgie|erotisk\w*)\b'
)
_EXPLICIT_CAMERA_MOTION_PROMPT_REGEX = re.compile(
    r'(?i)(?<!no\s)(?<!zero\s)(?<!without\s)\b(?:dolly[-\s]?in|dolly[-\s]?out|push[-\s]?in|pull[-\s]?out|zoom[-\s]?in|zoom[-\s]?out|zooms?\s+in|zooms?\s+out|zooming\s+in|zooming\s+out|camera\s+(?:pans?|panning|orbits?|orbiting|tracks?|tracking|zooms?|zooming|pushes\s+in|pulls\s+out|glides?|moves?|tilts?)|panning\s+shot|tracking\s+shot|360[-\s]?degree\s+orbit|crane[-\s]?up|whip[-\s]?pan|fpv\s+drone|zooma(?:r)?\s+in|zooma(?:r)?\s+ut|panorera(?:r)?|kamerarörelse|kamera\s+förflyttning)\b'
)


def _strip_auto_injected_prompt_blocks(user_scene_input: str) -> str:
    txt = str(user_scene_input or '')
    txt = re.sub(r'(?is)\[SUNO\s+LYRICS\s+MUSIC-VIDEO\s+STORYBOARD\]:.*?(?=\n\n|\Z)', '', txt)
    txt = re.split(r'(?i)\[SUNO\s+RHYTHMIC', txt)[0]
    txt = re.sub(r'(?is)\[MANDATORY\s+MULTI-IMAGE\s+REFERENCE\s+BINDING\]:.*?(?=\n\n|\Z)', '', txt)
    return txt.strip()


def _is_intentional_camera_movement_requested(camera_movement_sel: str, custom_camera_movement: str = '', user_scene_input: str = '') -> bool:
    sel_low = str(camera_movement_sel or '').strip().lower()
    cust_low = str(custom_camera_movement or '').strip().lower()
    clean_user_txt = _strip_auto_injected_prompt_blocks(user_scene_input)
    prompt_has_cam = bool(_EXPLICIT_CAMERA_MOTION_PROMPT_REGEX.search(clean_user_txt))
    if sel_low == 'random':
        return True
    if sel_low == 'custom' and cust_low:
        return not any(k in cust_low for k in ('locked-off', 'locked off', 'static', 'tripod', 'constant distance', 'statisk', 'ingen'))
    if prompt_has_cam:
        return True
    if not sel_low or 'locked-off' in sel_low or 'static' in sel_low or 'statisk' in sel_low:
        return False
    if sel_low == 'steady 85mm portrait lens at f/1.4 slowly drifting in a dolly-in motion':
        return False
    return True


def _prompt_requests_explicit_erotica(user_scene_input: str) -> bool:
    clean_txt = _strip_auto_injected_prompt_blocks(user_scene_input)
    return bool(_EXPLICIT_EROTIC_PROMPT_REGEX.search(clean_txt))


def _resolve_content_rating_tier(content_rating_mode: str, user_scene_input: str = '', subject_stance_posture: str = '', body_choreography_preset: str = '', background_extras_crowd: str = '') -> str:
    m_low = str(content_rating_mode or '').strip().lower()
    if m_low.startswith('sfw'):
        return 'sfw'
    if 'explicit' in m_low or 'erotic' in m_low or m_low.startswith('nsfw'):
        return 'nsfw_explicit'
    st_low = str(subject_stance_posture or '').strip().lower()
    ch_low = str(body_choreography_preset or '').strip().lower()
    ex_low = str(background_extras_crowd or '').strip().lower()
    if st_low.startswith('nsfw_') or ch_low.startswith('nsfw_') or ex_low.startswith('intimate_group'):
        return 'nsfw_explicit'
    if m_low.startswith('uncensored'):
        return 'uncensored_action'
    return 'uncensored_action'


_NEGATED_AUDIO_CLAUSE_PAT = re.compile(
    r"(?i)\b(?:(?:do|does|did)\s+not|(?:don't|doesn't|didn't)|never|not|without|no|zero|inte|utan|ingen|inget)\s+"
    r"(?:(?:even|actually|really|ever|a|any|want\s+to|try\s+to)\s+){0,2}"
    r"(?:speak(?:s|ing)?|say(?:s|ing)?(?:\s+a\s+word|\s+anything)?|talk(?:s|ing)?|utter(?:s|ing)?|"
    r"whisper(?:s|ing)?|speech|dialogue|monologue|words?|"
    r"sing(?:s|ing)?|vocals?|song\s+lyrics|choir|"
    r"background\s+music|musical\s+score|orchestral\s+score|instrumental\s+music|ambient\s+music|dance\s+music|club\s+music|soundtrack|music|bgm|beat|"
    r"pratar|säger(?:\s+ett\s+ord|\s+något|\s+inget)?|talar|dialog|musik|sjunger|sång)\b"
    r"|\b(?:say(?:s|ing)?\s+nothing|without\s+a\s+word|säger\s+inget|helt\s+tysta?|"
    r"(?:pratar|talar|säger|sjunger)\s+(?:inte|aldrig|inget|inga\s+ord))\b"
)


def _strip_negated_audio_clauses(text_in: str) -> str:
    s = str(text_in or '')
    if not s:
        return ''
    return _NEGATED_AUDIO_CLAUSE_PAT.sub(' ', s)


def _resolve_audio_soundtrack_mode(audio_soundtrack_mode: str, clean_in: str = '') -> str:
    m_low = str(audio_soundtrack_mode or '').strip().lower()
    if m_low.startswith('sfx_only'):
        return 'sfx_only'
    if m_low.startswith(('sfx_and_speech', 'sfx_speech_and_bgm_underlay')):
        return 'sfx_and_speech'
    if m_low.startswith('instrumental_bgm'):
        return 'instrumental_bgm'
    if m_low.startswith('bgm_with_vocals'):
        return 'bgm_with_vocals'
    in_low = _strip_negated_audio_clauses(str(clean_in or '')).lower()
    if re.search(r'(?i)\b(?:singing|sings|sung|vocalist|lead\s+vocals|song\s+lyrics|choir|ballad|lip[-\s]?sync|suno\s+rhythmic|sjunger|sjunga|sång)\b', in_low):
        return 'bgm_with_vocals'
    if re.search(r'(?i)<d>[^<]{1,}</d>|["“”«»„「『][^"“”«»„「』\n]{2,}["“”«»”」』]|\b(?:speaks?|spoke|speaking|speech|dialogue|talks?|talking|says?|said|whispers?|whispered|whispering|murmurs?|murmured|asks?|asked|replies?|replied|answers?|answered|monologue|pratar|pratade|säger|sa|sade|talar|talade|viskar|viskade|frågar|frågade|svarar|svarade|mumlar|mumlade|dialog)\b', in_low):
        return 'sfx_and_speech'
    if re.search(r'(?i)\b(?:background\s+music|musical\s+score|orchestral\s+score|soundtrack|orchestra|symphony|synth\s+pad|ambient\s+music|bgm|instrumental\s+music)\b', in_low):
        return 'instrumental_bgm'
    return 'sfx_only'

def _aes256_ctr_decrypt_bytes(data: bytes, key32: bytes, nonce12: bytes, initial_counter: int = 1) -> bytes:
    xtime = lambda a: (a << 1 ^ 27) & 255 if a & 128 else a << 1
    kw = [list(key32[i:i + 4]) for i in range(0, 32, 4)]
    for i in range(8, 60):
        t = list(kw[i - 1])
        if i % 8 == 0:
            t = [_AES_SBOX[t[(j + 1) % 4]] for j in range(4)]
            t[0] ^= _AES_RCON[i // 8]
        elif i % 8 == 4:
            t = [_AES_SBOX[b] for b in t]
        kw.append([kw[i - 8][j] ^ t[j] for j in range(4)])
    rks = [[b for c in range(4) for b in kw[r * 4 + c]] for r in range(15)]
    out = bytearray(len(data))
    counter = int(initial_counter)
    for off in range(0, len(data), 16):
        blk = nonce12 + struct.pack('>I', counter)
        st = [blk[i] ^ rks[0][i] for i in range(16)]
        for rnd in range(1, 14):
            st = [_AES_SBOX[b] for b in st]
            st = [st[0], st[5], st[10], st[15], st[4], st[9], st[14], st[3], st[8], st[13], st[2], st[7], st[12], st[1], st[6], st[11]]
            for c in range(4):
                idx = c * 4
                (s0, s1, s2, s3) = (st[idx], st[idx + 1], st[idx + 2], st[idx + 3])
                tm = s0 ^ s1 ^ s2 ^ s3
                st[idx] ^= tm ^ xtime(s0 ^ s1)
                st[idx + 1] ^= tm ^ xtime(s1 ^ s2)
                st[idx + 2] ^= tm ^ xtime(s2 ^ s3)
                st[idx + 3] ^= tm ^ xtime(s3 ^ s0)
            rk = rks[rnd]
            st = [st[i] ^ rk[i] for i in range(16)]
        st = [_AES_SBOX[b] for b in st]
        st = [st[0], st[5], st[10], st[15], st[4], st[9], st[14], st[3], st[8], st[13], st[2], st[7], st[12], st[1], st[6], st[11]]
        ks = bytes((st[i] ^ rks[14][i] for i in range(16)))
        chunk = data[off:off + 16]
        for (j, b) in enumerate(chunk):
            out[off + j] = b ^ ks[j]
        counter += 1
    return bytes(out)

def _decrypt_ez_aes256_container(b64_envelope: str):
    raw_outer = base64.b64decode(b64_envelope.strip().encode('utf-8'))
    outer = json.loads(raw_outer.decode('utf-8'))
    if outer.get('magic') != 'EZ_AES256_HYBRID_ENC_V2':
        raise ValueError('Unsupported .enc header')
    salt16 = base64.b64decode(outer['salt_b64'])
    nonce12 = base64.b64decode(outer['nonce_b64'])
    tag = base64.b64decode(outer['tag_b64'])
    ciphertext = base64.b64decode(outer['ciphertext_b64'])
    key32 = hashlib.pbkdf2_hmac('sha256', _EZ_MASTER_SALT, salt16, 60000, dklen=32)
    expected_tag = hmac.new(key32, salt16 + nonce12 + ciphertext, hashlib.sha256).digest()
    if not hmac.compare_digest(expected_tag, tag):
        raise PermissionError('AES-256 authentication tag mismatch')
    cipher_mode = outer.get('cipher', 'AES-256-CTR-FIPS197')
    if cipher_mode == 'AES-256-GCM':
        try:
            from cryptography.hazmat.primitives.ciphers.aead import AESGCM
            compressed = AESGCM(key32).decrypt(nonce12, ciphertext, salt16)
        except Exception:
            compressed = _aes256_ctr_decrypt_bytes(ciphertext[:-16], key32, nonce12, initial_counter=2)
    else:
        compressed = _aes256_ctr_decrypt_bytes(ciphertext, key32, nonce12, initial_counter=1)
    inner = json.loads(zlib.decompress(compressed).decode('utf-8'))
    payload = inner['payload']
    sig_bundle = inner.get('hybrid_signature', {})
    canonical_json = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode('utf-8')
    expected_hmac = hmac.new(_EZ_MASTER_SALT, canonical_json, hashlib.sha512).hexdigest()
    if not hmac.compare_digest(expected_hmac, str(sig_bundle.get('hmac_sha512', ''))):
        raise PermissionError('HMAC-SHA512 signature mismatch')
    return payload

def _verify_cinematrix_license_active(search_dirs) -> bool:
    candidates = []
    for d in search_dirs:
        p = Path(d)
        if not p.exists():
            continue
        for name in ('signature.enc', 'license.enc', 'devops_master_license.enc'):
            cand = p / name
            if cand.exists():
                candidates.append(cand)
        for ez_f in p.glob('EZ-T*.enc'):
            candidates.append(ez_f)
    for lic_file in candidates:
        try:
            raw_bytes = lic_file.read_bytes()
            if raw_bytes.startswith(b'EMPIRE_HUD_V82_HYBRID_ENC'):
                body = raw_bytes[len(b'EMPIRE_HUD_V82_HYBRID_ENC'):]
                dec = bytes((b ^ _EZ_MASTER_SALT[i % len(_EZ_MASTER_SALT)] for (i, b) in enumerate(body)))
                legacy_obj = json.loads(zlib.decompress(dec).decode('utf-8'))
                if legacy_obj.get('verification_anchor') == 'EMPIRE_HUD_VERIFIED_RELEASE' or legacy_obj.get('anchor') == 'EMPIRE_HUD_VERIFIED_RELEASE':
                    return True
            payload = _decrypt_ez_aes256_container(raw_bytes.decode('utf-8', errors='ignore'))
            if payload.get('verification_anchor') != 'EMPIRE_HUD_VERIFIED_RELEASE':
                continue
            if str(payload.get('status', 'ACTIVE')).upper() in ('REVOKED', 'EXPIRED'):
                continue
            valid_until = str(payload.get('valid_until', 'PERPETUAL'))
            if valid_until != 'PERPETUAL':
                exp_dt = datetime.strptime(valid_until, '%Y-%m-%d %H:%M:%S')
                if datetime.now() > exp_dt:
                    continue
            return True
        except Exception:
            continue
    return False

def _resolve_dropdown_custom_or_random(selected_val: str, preset_list: list, custom_val: str, rng: random.Random, fallback_default: str) -> str:
    clean_sel = str(selected_val or '').strip()
    clean_custom = str(custom_val or '').strip()
    if clean_sel.lower() == 'custom':
        return clean_custom if clean_custom else fallback_default
    if clean_sel.lower() == 'random':
        pool = [p for p in preset_list if p.lower() not in ('random', 'custom')]
        return rng.choice(pool) if pool else fallback_default
    return clean_sel if clean_sel else fallback_default

def _get_default_vault_search_dirs() -> list:
    here = Path(__file__).resolve().parent
    pkg_root = here.parent
    devops_root = pkg_root.parent.parent if (pkg_root.parent.parent / 'CONFIG').exists() else pkg_root
    dirs = [
        pkg_root,
        here,
        devops_root,
        devops_root / 'CONFIG',
        devops_root / 'EZ_LICENSE',
    ]
    env_dt = str(os.environ.get('EZ_STUDIO_DEVTOOLS_DIR', '') or '').strip()
    if env_dt:
        env_p = Path(env_dt)
        dirs.extend([env_p, env_p / 'CONFIG', env_p / 'EZ_LICENSE'])
    for anc in pkg_root.parents:
        cand_dt = anc / 'EZ_Studio_DevTools'
        if cand_dt.is_dir():
            dirs.extend([cand_dt, cand_dt / 'CONFIG', cand_dt / 'EZ_LICENSE'])
            break
    return dirs


def _load_licensed_allan_ballan_vault(search_dirs=None) -> dict:
    dirs = search_dirs if search_dirs is not None else _get_default_vault_search_dirs()
    if not _verify_cinematrix_license_active(dirs):
        return {}
    for d in dirs:
        enc_file = Path(d) / 'allan_ballan_core.enc'
        if enc_file.exists():
            try:
                vault = _decrypt_ez_aes256_container(enc_file.read_text(encoding='utf-8', errors='ignore'))
                if isinstance(vault, dict) and vault.get('verification_anchor') == 'EMPIRE_HUD_VERIFIED_RELEASE':
                    return vault
            except Exception:
                continue
    return {}


def _load_freemium_light_bundle(search_dirs=None) -> dict:
    dirs = search_dirs if search_dirs is not None else _get_default_vault_search_dirs()
    raw_text = ''
    for d in dirs:
        lt_file = Path(d) / 'system_prompt_light.txt'
        if lt_file.exists():
            try:
                raw_text = lt_file.read_text(encoding='utf-8', errors='ignore').strip()
                if raw_text:
                    break
            except Exception:
                continue
    style_map = {}
    neg_map = {}
    prompt_body = raw_text
    if '[STYLE_PROFILES]' in raw_text:
        parts = raw_text.split('[STYLE_PROFILES]', 1)
        prompt_body = parts[0].strip()
        rest = parts[1]
        if '[NEGATIVE_PROMPT_DEFAULTS]' in rest:
            style_sec, neg_sec = rest.split('[NEGATIVE_PROMPT_DEFAULTS]', 1)
        else:
            style_sec, neg_sec = rest, ''
        for line in style_sec.splitlines():
            if '=' in line:
                k, v = line.split('=', 1)
                style_map[k.strip().lower()] = v.strip()
        for line in neg_sec.splitlines():
            if '=' in line:
                k, v = line.split('=', 1)
                neg_map[k.strip().lower()] = v.strip()
    return {'prompt_body': prompt_body, 'style_map': style_map, 'neg_map': neg_map}


_NEGATIVE_PROMPTS_TXT_CACHE = {'key': None, 'data': None}
_NEGATIVE_PROMPTS_MISSING_WARNED = False


def load_negative_prompts_config(search_dirs=None) -> dict:
    """Load root-level negative_prompts.txt with mtime+size hot-reload cache (zero hardcoded negative prompt defaults)."""
    global _NEGATIVE_PROMPTS_MISSING_WARNED
    if search_dirs is not None:
        base_dirs = list(search_dirs)
    else:
        base_dirs = list(_get_default_vault_search_dirs())
        try:
            cwd_p = Path.cwd()
            if cwd_p not in base_dirs:
                base_dirs.append(cwd_p)
        except Exception:
            pass
    neg_file = None
    for d in base_dirs:
        cand = Path(d) / 'negative_prompts.txt'
        if cand.is_file():
            neg_file = cand
            break
    if neg_file is None:
        if not _NEGATIVE_PROMPTS_MISSING_WARNED:
            _NEGATIVE_PROMPTS_MISSING_WARNED = True
            print('[EZ-NEG-TXT] ⚠️ negative_prompts.txt hittades inte i rotkatalogen — använder tomma automatiska negativa prompter tills filen återställs.')
        return {'_source_path': '', '_sections': {}}
    try:
        st = neg_file.stat()
        cache_key = (str(neg_file.resolve()), int(st.st_mtime_ns), int(st.st_size))
        if _NEGATIVE_PROMPTS_TXT_CACHE['key'] == cache_key and isinstance(_NEGATIVE_PROMPTS_TXT_CACHE['data'], dict):
            return _NEGATIVE_PROMPTS_TXT_CACHE['data']
        raw_txt = neg_file.read_text(encoding='utf-8', errors='ignore')
    except Exception as err:
        print(f'[EZ-NEG-TXT] ⚠️ Kunde inte läsa {neg_file}: {err}')
        return {'_source_path': str(neg_file), '_sections': {}}
    sections = {}
    cur_sec = 'DEFAULT'
    for raw_line in raw_txt.splitlines():
        line = raw_line.strip()
        if not line or line.startswith('#') or line.startswith(';'):
            continue
        if line.startswith('[') and line.endswith(']'):
            cur_sec = line[1:-1].strip().upper()
            sections.setdefault(cur_sec, {})
            continue
        if '=' in line:
            k, v = line.split('=', 1)
            sections.setdefault(cur_sec, {})[k.strip().lower()] = v.strip()
    parsed = {'_source_path': str(neg_file.resolve()), '_sections': sections}
    _NEGATIVE_PROMPTS_TXT_CACHE['key'] = cache_key
    _NEGATIVE_PROMPTS_TXT_CACHE['data'] = parsed
    return parsed


def get_negative_prompt_entry(section: str, key: str, search_dirs=None) -> str:
    """Return a single cleaned entry from root negative_prompts.txt (returns '' if blank or missing — never injects hidden hardcodes)."""
    cfg = load_negative_prompts_config(search_dirs=search_dirs)
    sec_map = cfg.get('_sections', {}).get(str(section or '').strip().upper(), {})
    val = str(sec_map.get(str(key or '').strip().lower(), '') or '').strip().rstrip(',')
    return val



def _extract_prompt_morphology_profile(user_scene_input: str) -> dict:
    raw_u = str(user_scene_input or '').strip()
    raw_u = re.sub(
        r'(?i)while\s+(?:100%\s+|strictly\s+)?(?:prioritizing|preserving)[^.()\n]*?(?:tusks/fangs(?:/horns)?|creature/species\s+morphology)[^.()\n]*',
        '',
        raw_u,
    )
    raw_u = re.sub(r'(?i)\btusks/fangs(?:/horns)?\b', '', raw_u)
    has_boar = bool(re.search(r'(?i)\b(?:vildsvin\w*|boar(?:\s+head|\s+snout|\s+warrior|\s+man|\s+woman|\s+tusks?)?|warthog\w*|razorback|svinhuvud)\b', raw_u))
    has_dragon = bool(re.search(r'(?i)\b(?:dragon\w*|drake|drakar\w*|wyvern|draconic)\b', raw_u))
    has_ogre_troll = bool(re.search(r'(?i)\b(?:ogre\w*|troll\w*|oni\b|cyclops|minotaur\w*)\b', raw_u))
    has_orc = bool(re.search(r'(?i)\b(?:orc\w*|half[-\s]?orc|orch\w*)\b', raw_u))
    has_human = bool(re.search(r'(?i)\b(?:human\w*|människ\w*|normal\s+man|normal\s+woman)\b', raw_u))
    has_tusks = bool(has_boar or has_orc or has_ogre_troll or re.search(r'(?i)\b(?:tusks?|tusked|protruding\s+tusks?|betar\w*|underkäksbetar|vildsvinsbetar)\b', raw_u))
    has_fangs = bool(has_dragon or re.search(r'(?i)\b(?:fangs?|fanged|huggtänder|werewolf|varulv|vampire|vampyr|demon\w*|tiefling)\b', raw_u))
    has_elf_ears = bool(re.search(r'(?i)\b(?:pointed\s+(?:elven[-\s]?like\s+|elf\s+)?ears|elven[-\s]?like\s+ears|elf\s+ears|spetsiga\s+öron)\b', raw_u))
    has_fantasy_anatomy = bool(has_tusks or has_fangs or has_boar or has_dragon or has_ogre_troll or has_orc or has_elf_ears or re.search(r'(?i)\b(?:goblin\w*|beastman|beastwoman|monster|horned|horns|scales|scaled|winged|non[-\s]?human)\b', raw_u))
    ear_sub = ' and long pointed ears' if has_elf_ears else ''
    if has_boar:
        feat_desc = f'a wild boar head with a bristled snout and two sharp protruding white lower-jaw tusks curving upward{ear_sub}'
        neg_guard = '(flat human face without boar snout, missing boar head, missing tusks, no tusks, human mouth without tusks, hidden tusks:1.95)'
    elif has_dragon and not has_tusks:
        feat_desc = f'draconic reptile morphology with textured scales, horns, and sharp protruding jaws and fangs{ear_sub}'
        neg_guard = '(plain human face without draconic features, smooth human skin without scales, missing fangs, missing horns:1.90)'
    elif has_tusks:
        feat_desc = f'two sharp protruding white lower-jaw tusks growing upward out from the lower jaw{ear_sub}'
        human_ear_neg = '' if (has_human and not has_elf_ears) else ', round human ears' if has_elf_ears else ''
        neg_guard = f'(missing tusks, no tusks, mouth without tusks, hidden tusks, closed lips hiding tusks, human teeth without tusks{human_ear_neg}:1.95)'
    elif has_fangs:
        feat_desc = f'sharp protruding fangs visible in the jaw{ear_sub}'
        neg_guard = '(missing fangs, blunt human teeth without fangs, hidden fangs:1.90)'
    else:
        feat_desc = ''
        neg_guard = ''
    return {
        'has_tusks': has_tusks,
        'has_fangs': has_fangs,
        'has_boar': has_boar,
        'has_dragon': has_dragon,
        'has_ogre_troll': has_ogre_troll,
        'has_orc': has_orc,
        'has_human': has_human,
        'has_elf_ears': has_elf_ears,
        'has_fantasy_anatomy': has_fantasy_anatomy,
        'feat_desc': feat_desc,
        'neg_guard': neg_guard,
    }


_SUBJECT_HUMAN_HUMANOID_REGEX = re.compile(
    r'(?i)\b(?:woman|women|man|men|girl|boy|person|people|lady|gentleman|human|humanoid|cyborg|android|elf|elven|orc|half[-\s]?orc|dwarf|goblin|tiefling|vampire|princess|prince|queen|king|priestess|heroine|warrior|knight|bartender|anchor|singer|vocalist|dancer|lover|couple|she|her|he|him|kvinna|kvinnor|manlig|män|tjej|flicka|kille|pojke|människ\w*)\b'
)
_SUBJECT_AVIAN_REGEX = re.compile(
    r'(?i)\b(?:bird|birds|sparrow|robin|finch|swallow|hummingbird|eagle|hawk|falcon|owl|crow|raven|magpie|parrot|macaw|cockatoo|swan|duck|goose|seagull|pigeon|dove|peacock|penguin|phoenix|griffin|fågel|fåglar|sparv|örn|hök|falk|uggla|kråka|korp|skata|papegoja|svan|anka|mås|duva)\b'
)
_SUBJECT_ANIMAL_CREATURE_REGEX = re.compile(
    r'(?i)\b(?:mouse|mice|rat|rats|rodent|hamster|gerbil|squirrel|chipmunk|beaver|rabbit|bunny|hare|hedgehog|ferret|otter|badger|weasel|stoat|cat|cats|kitten|feline|lion|tiger|panther|leopard|cheetah|jaguar|lynx|cougar|dog|dogs|puppy|hound|canine|wolf|wolves|fox|foxes|coyote|bear|bears|panda|koala|horse|stallion|mare|foal|pony|deer|stag|doe|fawn|moose|elk|reindeer|caribou|elephant|rhino|rhinoceros|hippo|giraffe|zebra|bison|buffalo|cow|bull|goat|sheep|ram|pig|boar|hog|monkey|chimp|ape|gorilla|orangutan|lemur|sloth|bat|whale|dolphin|orca|seal|walrus|shark|fish|salmon|koi|goldfish|octopus|squid|jellyfish|crab|lobster|shrimp|turtle|tortoise|frog|toad|salamander|axolotl|snake|serpent|cobra|viper|python|lizard|gecko|iguana|chameleon|crocodile|alligator|dinosaur|raptor|t-rex|trex|dragon|wyvern|hydra|kaiju|butterfly|moth|bee|bumblebee|wasp|beetle|ladybug|ant|spider|tarantula|scorpion|mantis|dragonfly|snail|mus|möss|råtta|råttor|gnagare|ekorre|bäver|kanin|hare|igelkott|utter|grävling|katt|katter|kattunge|lejon|tiger|panter|lodjur|hund|hundar|valp|varg|vargar|räv|björn|häst|hjort|rådjur|älg|ren|elefant|nosörning|flodhäst|giraff|apa|gorilla|val|delfin|säl|haj|fisk|bläckfisk|krabba|sköldpadda|groda|padda|orm|ödla|krokodil|dinosaurie|drake|fjäril|bi|humla|geting|skalbagge|myra|spindel|snigel)\b'
)
_SUBJECT_VEHICLE_OBJECT_REGEX = re.compile(
    r'(?i)\b(?:sports\s+car|race\s+car|vehicle|automobile|sedan|suv|truck|pickup|motorcycle|motorbike|spaceship|starship|spacecraft|fighter\s+jet|airliner|aircraft|helicopter|drone|mecha|submarine|battleship|sailboat|yacht|locomotive|train|'
    r'office\s+printer|printer|copier|photocopier|scanner|fax\s+machine|typewriter|computer|laptop|monitor|keyboard|server\s+rack|machine|appliance|device|gadget|widget|toaster|blender|coffee\s+maker|espresso\s+machine|microwave|refrigerator|fridge|washing\s+machine|vending\s+machine|arcade\s+cabinet|television|radio|boombox|record\s+player|gramophone|camera|lens|telephone|smartphone|'
    r'lamp|lantern|chandelier|chair|armchair|table|desk|sofa|couch|cabinet|bookshelf|clock|wristwatch|hourglass|compass|telescope|microscope|book|grimoire|scroll|notebook|paper\s+ribbons?|bottle|flask|potion|goblet|chalice|cup|mug|teapot|vase|bowl|plate|candle|candelabra|mirror|key|padlock|chest|treasure\s+chest|suitcase|backpack|'
    r'guitar|piano|violin|cello|saxophone|trumpet|drum|sword|blade|dagger|katana|axe|hammer|spear|bow|shield|weapon|rifle|pistol|cannon|crown|ring|amulet|pendant|gem|gemstone|diamond|crystal|orb|prism|jelly\s+(?:sculpture|cube|blob|object)|sculpture|statue|monument|obelisk|totem|fountain|'
    r'building|skyscraper|cathedral|temple|castle|fortress|lighthouse|bridge|tower|cityscape|skyline|landscape|seascape|mountain|volcano|glacier|waterfall|forest|jungle|desert|canyon|fjord|island|planet|nebula|galaxy|still\s+life|product\s+shot|food|cake|burger|pizza|ramen|sushi|dessert|fruit|flower|bouquet|tree|bonsai|'
    r'sportbil|racerbil|svävare|lastbil|motorcykel|rymdskepp|flygplan|stridsflygplan|helikopter|drönare|ubåt|segelbåt|lokomotiv|tåg|skrivare|kontorsskrivare|maskin|apparat|dator|skärm|lampa|stol|bord|skrivbord|klocka|flaska|kopp|vas|svärd|kristall|skulptur|staty|byggnad|slott|landskap|stilleben)\b'
)
_SUBJECT_HUMAN_CUE_EXTENDED_REGEX = re.compile(
    r'(?i)\b(?:portrait|selfie|face|faces|eyes|hair|lips|smile|smiling|gaze|gazing|wearing|dressed|outfit|clothing|clothes|dress|gown|bikini|lingerie|armor|armour|female|male|1girl|1boy|2girls|2boys|solo\s+female|solo\s+male|busty|curvy|muscular|nude|naked|blonde|brunette|redhead|model|actor|actress|character|protagonist|hero|villain|witch|wizard|mage|samurai|ninja|pirate|viking|monk|priest|nun|soldier|pilot|astronaut|chef|doctor|nurse|detective|bride|groom|child|teen|adult|elder|demon|angel|mermaid|fairy|faerie|succubus|valkyrie|gladiator|mother|father|daughter|son|sister|brother|crowd|pedestrians|bystanders|kneeling|dancing|singing|speaking|whispering|crying|laughing|blushing|ansikte|porträtt|klädd|karaktär)\b'
)
_EXPLICIT_METAMORPHOSIS_REGEX = re.compile(
    r'(?i)\b(?:transform(?:s|ing|ed)?\s+into|morph(?:s|ing|ed)?\s+into|turn(?:s|ing|ed)?\s+into|shapeshift\w*|metamorphos\w*|transmut(?:e|es|ing|ed)\s+into|förvandlas\s+till|förvandlar\s+sig\s+till|blir\s+till\s+en)\b'
)


def _detect_subject_taxonomy_and_species_lock(
    user_scene_input: str = '',
    compiled_raw: str = '',
    subject_1_age: str = '',
    custom_subject_1_age: str = '',
    has_reference_image: bool = False,
) -> dict:
    def _strip_compiler_boilerplate(s_in: str) -> str:
        s0 = str(s_in or '')
        s0 = re.sub(r'(?is)\[MANDATORY MULTI-IMAGE REFERENCE BINDING\]:.*?\n\n', ' ', s0)
        s0 = re.sub(r'(?is)\[ACTIVE RUNTIME COMPILER PARAMETERS\][\s\S]*$', ' ', s0)
        s0 = re.sub(r'(?is)\[SUNO\s+RHYTHMIC[\s\S]*$', ' ', s0)
        return s0.strip()

    u_clean = _strip_compiler_boilerplate(user_scene_input)
    vlm_clean = _strip_compiler_boilerplate(compiled_raw)
    vlm_b1 = re.split(r'(?i)\bBLOCK\s*2\b|\[Shot\s*1\]', vlm_clean)[0] if vlm_clean else ''
    scan_u = u_clean
    scan_all = f'{u_clean} {vlm_b1}'.strip()
    age_sel_low = str(subject_1_age or '').strip().lower()
    has_explicit_user_age = bool(str(custom_subject_1_age or '').strip()) or bool(re.search(r'(?i)\b\d{1,2}[-\s]?(?:year|yr)s?[-\s]?old\b|\b\d{1,2}\s*år\b', u_clean))
    allows_metamorphosis = bool(_EXPLICIT_METAMORPHOSIS_REGEX.search(u_clean))
    u_has_human = bool(_SUBJECT_HUMAN_HUMANOID_REGEX.search(scan_u)) or has_explicit_user_age
    u_avian_m = _SUBJECT_AVIAN_REGEX.search(scan_u)
    u_animal_m = _SUBJECT_ANIMAL_CREATURE_REGEX.search(scan_u)
    u_veh_m = _SUBJECT_VEHICLE_OBJECT_REGEX.search(scan_u)
    v_has_human = bool(_SUBJECT_HUMAN_HUMANOID_REGEX.search(vlm_b1))
    v_avian_m = _SUBJECT_AVIAN_REGEX.search(vlm_b1)
    v_animal_m = _SUBJECT_ANIMAL_CREATURE_REGEX.search(vlm_b1)
    v_veh_m = _SUBJECT_VEHICLE_OBJECT_REGEX.search(vlm_b1)
    avian_m = u_avian_m or (v_avian_m if not u_has_human else None)
    animal_m = u_animal_m or (v_animal_m if not u_has_human else None)
    veh_m = u_veh_m or (v_veh_m if not u_has_human else None)
    has_avian_traits_prompted = bool(avian_m) or bool(re.search(r'(?i)\b(?:wings?|winged|feathers?|feathered|beak|talons?|vingar|fjädrar|näbb)\b', scan_all))
    is_animal = bool(avian_m or animal_m) and (not u_has_human) and (bool(u_avian_m or u_animal_m) or not v_has_human)
    u_has_extended_human_cue = bool(_SUBJECT_HUMAN_CUE_EXTENDED_REGEX.search(scan_u))
    is_inferred_t2i_object_scene = bool(
        (not has_reference_image)
        and bool(u_clean)
        and (not u_has_human)
        and (not u_has_extended_human_cue)
        and (not is_animal)
        and len(u_clean.split()) >= 3
    )
    is_vehicle = (not is_animal) and (bool(veh_m) or is_inferred_t2i_object_scene) and (not u_has_human) and (bool(u_veh_m) or is_inferred_t2i_object_scene or not v_has_human)
    is_non_human = bool(is_animal or is_vehicle)
    matched_species = (avian_m.group(0).lower() if avian_m else (animal_m.group(0).lower() if animal_m else (veh_m.group(0).lower() if veh_m else '')))
    if is_animal:
        category = 'avian_animal' if bool(avian_m) else 'non_avian_animal'
        surf_tex = 'natural plumage and feathers' if bool(avian_m) else 'natural coat, fur, or skin texture'
        species_lock_clause = (
            f'preserving exact {matched_species} species anatomy, {surf_tex}, head morphology, and authentic biological proportions'
            if matched_species else
            f'preserving exact animal species morphology, {surf_tex}, and authentic biological proportions'
        )
        if allows_metamorphosis:
            species_neg_guard = ''
        elif bool(avian_m) or has_avian_traits_prompted:
            species_neg_guard = '(species swap, morphing into mammal or rodent, four-legged mammal body, human face on bird, human hands, human clothes:1.90)'
        else:
            species_neg_guard = '(species swap, morphing into another animal, turning into a bird, unrequested wings, feathers, beak, avian talons, human face on animal, human hands, human clothes, anthropomorphic human body:1.92)'
    elif is_vehicle:
        category = 'vehicle_or_object'
        species_lock_clause = f'preserving exact {matched_species or "object"} physical geometry, structural proportions, and surface materials with zero unrequested human figures or faces'
        species_neg_guard = '' if allows_metamorphosis else '(unrequested human face, unrequested person, human portrait, woman, girl, man, human hair, human skin, morphing into animal or bird:1.85)'
    else:
        category = 'human_or_humanoid'
        species_lock_clause = ''
        if has_reference_image and not allows_metamorphosis and not has_avian_traits_prompted:
            species_neg_guard = '(species mutation from reference image, morphing subject into bird or different animal, unrequested wings or beak:1.75)'
        else:
            species_neg_guard = ''
    use_auto_age = bool(is_non_human or age_sel_low.startswith('auto')) and not has_explicit_user_age
    return {
        'is_non_human': is_non_human,
        'is_animal_creature': is_animal,
        'is_avian': bool(avian_m),
        'is_vehicle_or_object': is_vehicle,
        'allows_metamorphosis': allows_metamorphosis,
        'use_auto_age_bypass': use_auto_age,
        'category': category,
        'matched_species': matched_species,
        'species_lock_clause': species_lock_clause,
        'species_neg_guard': species_neg_guard,
    }


def _get_style_compiler_profile(resolved_style: str, user_scene_input: str = '') -> dict:
    style_low = str(resolved_style or 'realism').strip().lower()
    if style_low.startswith('original'):
        style_low = 'original'
    vault = _load_licensed_allan_ballan_vault()
    vault_styles = vault.get('style_profiles', {}) if isinstance(vault, dict) else {}
    light_bundle = _load_freemium_light_bundle() if not vault_styles else {}
    light_styles = light_bundle.get('style_map', {}) if isinstance(light_bundle, dict) else {}
    raw_u = str(user_scene_input or '').strip()
    morph = _extract_prompt_morphology_profile(raw_u)
    realism_lead = (
        'RAW unretouched 35mm live-action cinema photograph shot on ARRI Alexa 65 with Zeiss Master Prime 50mm f/1.4 lens, photorealistic live-action practical-effects and biological creature cinematography with real biological epidermis, natural subsurface scattering, visible pore micro-relief, real physical bone and enamel ivory, individual physical hair strands, and authentic physical materials while 100% preserving the exact prompted species, head morphology, skin pigment, and attire (strictly real-world live-action camera photography — NEVER a 2D painted illustration, digital painting, or cartoon).'
        if morph['has_fantasy_anatomy'] else
        'RAW unretouched 35mm live-action cinema photograph shot on ARRI Alexa 65 with Zeiss Master Prime 50mm f/1.4 lens, grounded real-world live-action reality with natural human and animal anatomy, lifelike translucent skin and fur physics with natural subsurface scattering and visible micro-texture, and authentic physical fabrics and surface materials.'
    )
    baseline_profiles = {
        'original': {
            'lead': 'Authentic 1:1 medium-preserving capture maintaining 100% of the reference image\'s exact original artistic medium, shading aesthetic, linework or surface rendering, color palette, lighting, subject species/morphology, and attire fidelity.',
            'tail': 'Preserving 100% of the exact original visual medium, rendering technique, color harmony, and shading aesthetic of the reference image without altering its artistic style.',
            'video_lead': 'Continuous motion sequence preserving 100% of the exact original visual medium, rendering aesthetic, shading, lighting, and surface fidelity of <Picture 1>.',
            'rule': 'preserving 100% of the exact original visual medium, shading style, color palette, lighting, and surface fidelity of the reference image without forcing live-action conversion.',
            'vlm_directive': '- MANDATORY STYLE_TARGET OVERRIDE (original — 100% MEDIUM-PRESERVING REFERENCE FIDELITY): Preserve 100% of the reference image\'s exact original visual medium (whether 2D anime/illustration, 2.5D semi-realistic art, 3D CGI, or live-action photography), shading technique, linework, skin/surface rendering, color palette, lighting, and subject morphology. NEVER force live-action camera lens terms, raw skin pores, or style conversion onto a stylized or illustrated reference image.',
            'neg_prefix': '',
            'strip_pat': '',
            'strip_repl': '',
        },
        'cartoonish': {
            'lead': light_styles.get('cartoonish') or "Authentic flat 2D cel-shaded cartoon animation frame in classic Western animated series style, bold black ink outlines, discrete flat 2-tone cel color fills without 3D gradients, stylized 2D cartoon proportions, and hand-drawn 2D background art while strictly preserving the subject's exact species, facial/body traits, skin or fur tone, accessories, and attire (strictly flat 2D cartoon cel frame, NEVER semi-realistic 2.5D, NEVER 3D CGI, NEVER photorealistic).",
            'tail': 'Drawn entirely as a flat 2D cel-shaded cartoon animation frame with bold black ink outlines and discrete flat cel shadow steps without 3D gradients while preserving exact subject species, morphology, and attire.',
            'video_lead': 'Flat 2D traditional cel-shaded cartoon animation sequence with bold black ink outlines, discrete flat 2D color fills, and expressive 2D hand-drawn frame-by-frame motion.',
            'rule': 'authentic flat 2D traditional cel-shaded cartoon animation style with bold black ink outlines, discrete flat cel color fills without 3D gradients, and expressive stylized 2D proportions while preserving exact subject species, surface tone, and attire.',
            'vlm_directive': "- MANDATORY STYLE_TARGET OVERRIDE (cartoonish — FLAT 2D CEL-SHADED CARTOON FRAME): Translate the ENTIRE scene into a 100% flat 2D cel-shaded Western cartoon animation frame with bold black ink outlines and discrete flat color fills without 3D gradients while strictly preserving the subject's exact species, morphology, colors, accessories, and attire. NEVER use camera lens mm terms ('85mm', '50mm', '35mm', 'f/1.4', 'shallow depth of field'), 'semi-realistic', '2.5D', 'photorealistic', 'live-action', '3D', 'CGI', or 'skin pores'.",
            'neg_prefix': get_negative_prompt_entry('STYLE_NEGATIVES', 'cartoonish'),
            'strip_pat': r'(?i)(?:shot\s+on\s+arri\s+alexa[^.,;]*|\b(?:raw\s+candid\s+35mm\s+live-action\s+photograph|35mm\s+live-action\s+motion\s+picture|photorealistic|semi[-\s]?real(?:istic)?|2\.5d|live[-\s]?action(?:\s+photograph|\s+cinematography)?|raw\s+photo|\d{2,3}mm\s+(?:portrait\s+|macro\s+|anamorphic\s+|master\s+prime\s+)?(?:master\s+shot|lens)(?:\s+at\s+f/\d+(?:\.\d+)?)?(?:\s+with\s+shallow\s+depth\s+of\s+field)?|shallow\s+depth\s+of\s+field|at\s+f/\d+(?:\.\d+)?|f/\d+(?:\.\d+)?\s+aperture|(?:authentic\s+|visible\s+|human\s+|natural\s+)*skin\s+pores|natural\s+subsurface\s+scattering|subsurface\s+scattering|realistic\s+physical\s+surface\s+materials|3d\s+(?:shading|cinematic\s+cgi|cgi|render|game\s+engine)|soft\s+airbrushed(?:\s+gradients)?|specular\s+skin|unreal\s+engine(?:\s+5(?:\.5)?)?|nanite|lumen|path[-\s]?traced|ray[-\s]?traced)\b)',
            'strip_repl': 'flat 2D cel-shaded cartoon illustration with bold black outlines',
        },
        'anime': {
            'lead': light_styles.get('anime') or "Authentic flat 2D anime cel-shaded keyframe screenshot (anime screencap, flat color, cel shading), crisp hand-drawn black ink lineart outlines, discrete 2-tone flat cel shadow steps with sharp hard shadow boundaries, flat matte 2D anime color fills without 3D gradients, classic stylized 2D anime proportions and expressive flat 2D anime eyes, and hand-painted 2D anime background art while strictly preserving the subject's exact species, morphology, colors, accessories, and attire (strictly flat 2D cel-animation frame, NEVER semi-realistic 2.5D, NEVER 3D CGI, NEVER photorealistic).",
            'tail': 'Illustrated strictly as an authentic flat 2D anime cel-shaded keyframe screenshot with crisp black ink lineart outlines and discrete 2-tone flat cel shadows without 3D airbrushed gradients while strictly preserving exact subject species, morphology, colors, and attire.',
            'video_lead': 'Faithfully preserving the exact anime rendering style, shading depth, linework, color palette, and character design of <Picture 1> with fluid animated motion and expressive acting.',
            'rule': 'authentic flat 2D anime cel-shaded keyframe style (anime screencap, flat color, discrete 2-tone cel shading) with crisp black ink outlines, flat matte 2D color fills without 3D gradients, and classic 2D anime styling while strictly preserving exact subject species, colors, and attire.',
            'vlm_directive': "- MANDATORY STYLE_TARGET OVERRIDE (anime — ANIME KEYFRAME FOR BLOCK 1 / KEYFRAME-MATCHED ANIMATION FOR BLOCK 2): In BLOCK 1 ([IMAGE]), translate the scene into a crisp anime keyframe screenshot while strictly preserving the subject's exact species, morphology, colors, glasses/accessories, and attire. In BLOCK 2 (video timeline), strictly match the exact rendering style, shading, and lighting of <Picture 1> without forcing nationality words (never write 'Japanese' in BLOCK 2 so spoken audio stays locked to the dialogue language).",
            'neg_prefix': get_negative_prompt_entry('STYLE_NEGATIVES', 'anime'),
            'strip_pat': r'(?i)(?:shot\s+on\s+arri\s+alexa[^.,;]*|\b(?:raw\s+candid\s+35mm\s+live-action\s+photograph|35mm\s+live-action\s+motion\s+picture|photorealistic|semi[-\s]?real(?:istic)?|2\.5d|live[-\s]?action(?:\s+photograph|\s+cinematography)?|raw\s+photo|\d{2,3}mm\s+(?:portrait\s+|macro\s+|anamorphic\s+|master\s+prime\s+)?(?:master\s+shot|lens)(?:\s+at\s+f/\d+(?:\.\d+)?)?(?:\s+with\s+shallow\s+depth\s+of\s+field)?|shallow\s+depth\s+of\s+field|at\s+f/\d+(?:\.\d+)?|f/\d+(?:\.\d+)?\s+aperture|(?:authentic\s+|visible\s+|human\s+|natural\s+)*skin\s+pores|natural\s+subsurface\s+scattering|subsurface\s+scattering|realistic\s+physical\s+surface\s+materials|3d\s+anime|3d\s+(?:shading|cinematic\s+cgi|cgi|render|game\s+engine)|soft\s+airbrushed(?:\s+gradients)?|specular\s+skin|luminous\s+multi[-\s]?tone|ufotable|unreal\s+engine(?:\s+5(?:\.5)?)?|nanite|lumen|path[-\s]?traced|ray[-\s]?traced)\b)',
            'strip_repl': 'cel-shaded anime keyframe',
        },
        'semi-real': {
            'lead': light_styles.get('semi-real') or 'High-end 2.5D semi-realistic character and cinematic digital art in modern AAA 2.5D aesthetic (Final Fantasy VII Rebirth and Stellar Blade 2.5D character rendering), refined stylized-realistic facial proportions, luminous translucent skin with subtle subsurface scattering and clean smooth complexion, razor-sharp detailed irises with glassy specular catchlights, individual silky hair strands with crisp rim highlights, and finely detailed physically plausible fabric and material micro-textures while strictly preserving exact subject species, morphology, colors, and attire (polished 2.5D semi-realism, NOT raw grainy documentary camera photo, NOT muddy brushstroke oil painting, NOT flat 2D cartoon).',
            'tail': 'Rendered in crisp high-end 2.5D semi-realistic character aesthetic with luminous subsurface skin, razor-sharp detailed eyes, individual silky hair strands, and refined cinematic rim lighting.',
            'video_lead': 'High-end 2.5D semi-realistic cinematic sequence preserving luminous subsurface skin shading, razor-sharp detailed eyes, individual silky hair strand physics, and crisp stylized-realistic character fidelity of <Picture 1>.',
            'rule': 'high-end 2.5D semi-realistic character aesthetic (Final Fantasy VII Rebirth / Stellar Blade 2.5D fidelity) with luminous subsurface skin, razor-sharp detailed irises, individual silky hair strands, and tactile fabric micro-detail.',
            'vlm_directive': "- MANDATORY STYLE_TARGET OVERRIDE (semi-real — HIGH-END 2.5D SEMI-REALISTIC CHARACTER & CINEMATIC ART): Render the scene in polished modern 2.5D semi-realism (Final Fantasy VII Rebirth / Stellar Blade 2.5D character fidelity) with refined stylized-realistic facial proportions, luminous translucent subsurface skin, razor-sharp irises with glassy catchlights, individual silky hair strands, and crisp material textures while strictly preserving exact subject species, distinctive anatomy, colors, and attire. Never use muddy oil-painting/impasto brush-stroke wording, raw documentary CCTV photo terms ('ARRI Alexa', 'raw candid 35mm photograph'), or flat 2D cartoon cel-fill terms.",
            'neg_prefix': get_negative_prompt_entry('STYLE_NEGATIVES', 'semi-real'),
            'strip_pat': r'(?i)(?:shot\s+on\s+arri\s+alexa[^.,;]*|\b(?:raw\s+candid\s+35mm\s+live-action\s+photograph|raw\s+unretouched\s+35mm\s+live-action(?:\s+camera|\s+cinema)?\s+photograph|live[-\s]?action\s+(?:cinema\s+)?photograph|raw\s+photo|hand[-\s]?painted\s+(?:stylized\s+)?brush[-\s]?stroke|painterly\s+hair\s+ribbons|arcane\s+and\s+blizzard|2d\s+traditional\s+cel-shaded\s+cartoon|flat\s+2d\s+cel-shaded\s+cartoon)\b)',
            'strip_repl': 'high-end 2.5D semi-realistic digital character art',
        },
        'unreal-engine-5': {
            'lead': light_styles.get('unreal-engine-5') or 'Unreal Engine 5.5 next-gen 3D video game engine render with Nanite micro-polygon geometry, Lumen ray-traced global illumination, physically based 3D game shaders, and crisp real-time 3D rendering while preserving exact subject species, morphology, colors, and attire.',
            'tail': 'Rendered in Unreal Engine 5.5 with Lumen ray-traced reflections and Nanite 3D geometry.',
            'video_lead': 'Unreal Engine 5.5 real-time 3D cinematic sequence with Lumen global illumination and Nanite 3D geometry.',
            'rule': 'hyper-detailed Unreal Engine 5.5 Lumen global illumination and Nanite 3D micro-polygon surface rendering.',
            'vlm_directive': '- MANDATORY STYLE_TARGET OVERRIDE (unreal-engine-5): Render the entire scene as a hyper-detailed Unreal Engine 5.5 3D render with Lumen global illumination and Nanite geometry while preserving exact subject species, morphology, colors, and attire. Prohibit 2D anime or flat cartoon terms.',
            'neg_prefix': get_negative_prompt_entry('STYLE_NEGATIVES', 'unreal-engine-5'),
            'strip_pat': r'(?i)\b(?:anime|manga|cel[-\s]?shad(?:ed|ing)|2d\s*illustration|cartoon(?:ish)?|comic[-\s]?book)\b',
            'strip_repl': 'Unreal Engine 5.5 3D render',
        },
        'cinematic-film-35mm': {
            'lead': light_styles.get('cinematic-film-35mm') or 'Anamorphic 35mm Kodak Vision3 500T motion picture film still shot on Panavision Primo anamorphic cinema lens with deep foreground-to-midground optical sharpness, fine cinema color grading, and theatrical rim lighting while preserving exact prompted species, physical anatomy, colors, and attire.',
            'tail': 'Captured on 35mm Kodak Vision3 motion picture film stock with crisp foreground focus and authentic Panavision cinema optics.',
            'video_lead': 'Anamorphic 35mm Kodak Vision3 500T motion picture film sequence shot on Panavision Primo cinema lens with crisp foreground focus and theatrical color grading.',
            'rule': 'authentic 35mm Kodak Vision3 motion picture film stock with crisp foreground optical sharpness and Panavision cinema color grading.',
            'vlm_directive': '- MANDATORY STYLE_TARGET OVERRIDE (cinematic-film-35mm): Translate the entire scene into an authentic 35mm Kodak Vision3 motion picture film frame shot on Panavision anamorphic lenses with crisp foreground focus while preserving exact prompted species, colors, and attire. Prohibit 2D painted illustration, anime, cartoon, or 3D video game CGI terms.',
            'neg_prefix': get_negative_prompt_entry('STYLE_NEGATIVES', 'cinematic-film-35mm'),
            'strip_pat': r'(?i)\b(?:anime|manga|cel[-\s]?shad(?:ed|ing)|2d\s*illustration|cartoon(?:ish)?|comic[-\s]?book|digital\s+painting|fantasy\s+illustration|concept\s+art|3d\s+game\s+engine)\b',
            'strip_repl': '35mm Kodak Vision3 motion picture film',
        },
        'dark-fantasy-real': {
            'lead': light_styles.get('dark-fantasy-real') or 'Live-action grimdark dark-fantasy cinema photograph shot on ARRI Alexa 65 with Panavision Primo anamorphic 35mm f/1.8 shallow depth of field, authentic biological surface micro-texture and subsurface scattering, tactile physical dark-fantasy environment and material textures, deep abyssal chiaroscuro shadow contrast, cold slate-blue nocturnal mist clashing with scorching molten ember rim lighting, and deep optical Z-axis background bokeh while strictly preserving exact subject species, anatomy, and prompted or reference attire without inventing unrequested armor.',
            'tail': 'Captured on ARRI Alexa 65 anamorphic 35mm f/1.8 live-action cinema optics with authentic biological micro-texture, tactile physical dark-fantasy atmosphere, deep chiaroscuro shadows, and deep 3D Z-axis bokeh (never a 2D painting, book cover, or 3D video game render).',
            'video_lead': 'Live-action grimdark dark-fantasy motion picture sequence shot on ARRI Alexa 65 anamorphic 35mm f/1.8 with authentic biological subsurface scattering, tactile physical materials, volumetric nocturnal mist, molten ember rim lighting, and deep Z-axis optical bokeh.',
            'rule': 'authentic live-action ARRI Alexa 65 anamorphic 35mm f/1.8 grimdark dark-fantasy cinema (The Witcher / Nosferatu practical cinema aesthetic) with authentic biological surface micro-texture, deep chiaroscuro contrast, cold mist vs molten ember rim lighting, and deep Z-axis optical depth of field.',
            'vlm_directive': '- MANDATORY STYLE_TARGET OVERRIDE (dark-fantasy-real — LIVE-ACTION ARRI ALEXA 65 GRIMDARK DARK-FANTASY CINEMA): Render the scene as a 100% live-action grimdark dark-fantasy motion picture photograph shot on ARRI Alexa 65 with anamorphic 35mm f/1.8 shallow depth of field. Enforce authentic biological surface micro-texture and subsurface scattering, cold slate-blue mist vs molten ember rim lighting, and deep 3D Z-axis spatial depth while strictly preserving the subject\'s exact species, morphology, and prompted or reference attire (NEVER invent unrequested battle gear or helmets unless requested in the prompt). Strictly prohibit 2D digital paintings, book-cover art, concept art, anime, cartoon, and 3D video-game CGI.',
            'neg_prefix': get_negative_prompt_entry('STYLE_NEGATIVES', 'dark-fantasy-real'),
            'strip_pat': r'(?i)\b(?:anime|manga|cel[-\s]?shad(?:ed|ing)|2d\s*illustration|2d\s*painted|cartoon(?:ish)?|comic[-\s]?book|digital\s+painting|fantasy\s+(?:painting|illustration)|concept\s+art|book\s+cover(?:\s+art)?|3d\s+(?:cgi|game\s+engine|video\s+game)|unreal\s+engine|painterly(?:\s+pbr|\s+textures|\s+shading)?)\b',
            'strip_repl': 'live-action ARRI Alexa 65 grimdark dark-fantasy cinema',
        },
        'dark-fantasy-cgi': {
            'lead': light_styles.get('dark-fantasy-cgi') or 'Pre-rendered next-gen 3D VFX dark-fantasy cinematic cutscene in Diablo IV and Blur Studio offline path-traced aesthetic, ray-traced global illumination, tactile 3D PBR surface and material micro-detail with subsurface scattering, deep abyssal chiaroscuro shadow contrast, volumetric multi-plane cold slate-blue mist, drifting molten ember sparks, and 35mm f/1.8 cinema lens Z-axis spatial depth while strictly preserving exact subject species, anatomy, and prompted or reference attire without inventing unrequested armor.',
            'tail': 'Pre-rendered in offline path-traced Diablo IV / Blur Studio 3D VFX cinema quality with ray-traced PBR shaders, volumetric Z-axis depth of field, cold abyssal mist, and molten ember rim highlights (never a flat 2D digital painting or painted book cover).',
            'video_lead': 'Pre-rendered Diablo IV / Blur Studio offline path-traced 3D VFX dark-fantasy cinematic cutscene sequence with ray-traced PBR materials, volumetric multi-plane nocturnal fog, drifting molten embers, and deep Z-axis cinema depth of field.',
            'rule': 'pre-rendered Diablo IV / Blur Studio offline path-traced 3D VFX dark-fantasy cutscene aesthetic with ray-traced PBR shaders, deep chiaroscuro contrast, volumetric multi-plane fog, molten ember rim lighting, and deep 3D Z-axis camera depth separation.',
            'vlm_directive': '- MANDATORY STYLE_TARGET OVERRIDE (dark-fantasy-cgi — DIABLO IV / BLUR STUDIO PRE-RENDERED 3D VFX DARK-FANTASY CUTSCENE): Render the scene as an offline path-traced next-gen 3D VFX dark-fantasy cinematic cutscene (Diablo IV / Elden Ring CGI trailer by Blur Studio). Enforce tangible 3D PBR micro-surface detail, volumetric multi-plane nocturnal mist, glowing ember sparks, and deep 35mm f/1.8 Z-axis spatial separation while strictly preserving exact subject species, morphology, and prompted or reference attire (NEVER invent unrequested battle gear unless requested in the prompt). Strictly prohibit flat 2D digital paintings, 2D book-cover illustrations, painterly 2D brushwork, raw candid documentary snapshots, anime, and flat cel-shading.',
            'neg_prefix': get_negative_prompt_entry('STYLE_NEGATIVES', 'dark-fantasy-cgi'),
            'strip_pat': r'(?i)\b(?:anime|manga|cel[-\s]?shad(?:ed|ing)|2d\s*illustration|2d\s*painted|cartoon(?:ish)?|comic[-\s]?book|digital\s+painting|fantasy\s+(?:painting|illustration)|concept\s+art|book\s+cover(?:\s+art)?|painterly(?:\s+brushwork|\s+shading)?|raw\s+candid\s+35mm\s+live-action\s+photograph|shot\s+on\s+arri\s+alexa[^.,;]*)\b',
            'strip_repl': 'pre-rendered Diablo IV 3D VFX dark-fantasy cutscene',
        },
        'dark-fantasy': {
            'lead': light_styles.get('dark-fantasy-real') or light_styles.get('dark-fantasy') or 'Live-action grimdark dark-fantasy cinema photograph shot on ARRI Alexa 65 with Panavision Primo anamorphic 35mm f/1.8 shallow depth of field, authentic biological surface micro-texture and subsurface scattering, tactile physical dark-fantasy environment and material textures, deep abyssal chiaroscuro shadow contrast, cold slate-blue nocturnal mist clashing with molten ember rim lighting, and deep optical Z-axis background bokeh while preserving exact subject species, anatomy, and attire.',
            'tail': 'Captured on ARRI Alexa 65 anamorphic 35mm f/1.8 live-action cinema optics with authentic biological micro-texture, tactile physical dark-fantasy materials, and deep 3D Z-axis gothic bokeh.',
            'video_lead': 'Live-action grimdark dark-fantasy motion picture sequence shot on ARRI Alexa 65 anamorphic 35mm f/1.8 with authentic biological subsurface scattering, nocturnal mist, and molten ember rim lighting.',
            'rule': 'authentic live-action ARRI Alexa 65 anamorphic 35mm f/1.8 grimdark dark-fantasy cinema with authentic biological surface micro-texture, tactile physical dark-fantasy materials, and deep Z-axis optical depth of field.',
            'vlm_directive': '- MANDATORY STYLE_TARGET OVERRIDE (dark-fantasy — LIVE-ACTION GRIMDARK DARK-FANTASY CINEMA): Render as a live-action ARRI Alexa 65 anamorphic 35mm f/1.8 grimdark dark-fantasy cinema frame with authentic biological micro-texture, tactile physical dark-fantasy atmosphere, and deep Z-axis background bokeh while strictly preserving exact subject species and prompted/reference attire. Prohibit 2D digital paintings, book-cover art, anime, cartoon, and 3D video-game CGI.',
            'neg_prefix': get_negative_prompt_entry('STYLE_NEGATIVES', 'dark-fantasy'),
            'strip_pat': r'(?i)\b(?:anime|manga|cel[-\s]?shad(?:ed|ing)|2d\s*illustration|2d\s*painted|cartoon(?:ish)?|comic[-\s]?book|digital\s+painting|fantasy\s+(?:painting|illustration)|concept\s+art|book\s+cover(?:\s+art)?)\b',
            'strip_repl': 'live-action ARRI Alexa 65 grimdark dark-fantasy cinema',
        },
        'realism': {
            'lead': light_styles.get('realism') or realism_lead,
            'tail': 'Captured as an authentic raw 35mm ARRI Alexa 65 live-action photograph with real biological subsurface scattering, authentic physical surface materials, and natural optical depth of field (never a 2D painting or digital illustration).',
            'video_lead': 'RAW 35mm live-action motion picture sequence shot on ARRI Alexa 65 with Zeiss Master Prime lens, natural biological subsurface scattering on skin, individual physical hair strands, and authentic physical fabrics and surface materials.',
            'rule': 'raw unretouched 35mm ARRI Alexa 65 live-action camera photography with real biological epidermis, natural subsurface scattering, individual physical hair strands, and authentic physical materials.',
            'vlm_directive': "- MANDATORY STYLE_TARGET OVERRIDE (realism — RAW UNRETOUCHED 35MM ARRI ALEXA 65 LIVE-ACTION PHOTOGRAPH, NEVER 2D PAINTED): Translate the entire rendering medium into a 100% real-world live-action cinema camera photograph shot on ARRI Alexa 65 (real biological skin pores and subsurface scattering, real physical bone/ivory enamel, individual physical hair strands, authentic physical metal and leather). If the prompt describes normal humans or animals, depict grounded real-world humans/animals; if the prompt describes a fantasy creature or tusks/fangs/boar-head/orc/ogre/dragon, render it as a 100% photorealistic live-action physical creature with real biological skin and bone — NEVER as a 2D painting, digital illustration, concept art, CGI cartoon, or anime.",
            'neg_prefix': get_negative_prompt_entry('STYLE_NEGATIVES', 'realism'),
            'strip_pat': r'(?i)\b(?:anime|manga|cel[-\s]?shad(?:ed|ing)|2d\s*illustration|2d\s*painted|cartoon(?:ish)?|comic[-\s]?book|digital\s+painting|fantasy\s+illustration|fantasy\s+painting|concept\s+art|semi[-\s]?realistic|stylized\s+3d(?:\s+game)?|3d\s+(?:cgi|render|game\s+art)|unreal\s+engine|painterly(?:\s+pbr|\s+textures|\s+shading)?|hand[-\s]?painted)\b',
            'strip_repl': 'raw unretouched 35mm ARRI Alexa 65 live-action photograph',
        },
    }
    if style_low in baseline_profiles:
        prof = dict(baseline_profiles[style_low])
        if style_low != 'original' and isinstance(vault_styles, dict) and isinstance(vault_styles.get(style_low), dict):
            for vk, vv in vault_styles[style_low].items():
                if vk != 'neg_prefix' and (vk not in prof or not prof.get(vk)):
                    prof[vk] = vv
        if style_low == 'realism' and morph['has_fantasy_anatomy']:
            prof['lead'] = realism_lead
        if style_low == 'anime':
            for _ak in ('lead', 'tail', 'video_lead', 'rule', 'strip_repl'):
                if isinstance(prof.get(_ak), str) and prof[_ak]:
                    prof[_ak] = re.sub(r'(?i)\bJapanese\s+(?:TV\s+|cel-shaded\s+)?anime\b', 'anime', prof[_ak])
                    prof[_ak] = re.sub(r'(?i)\bJapanese\b\s*', '', prof[_ak]).strip()
    elif isinstance(vault_styles, dict) and style_low in vault_styles:
        prof = dict(vault_styles[style_low])
        prof['neg_prefix'] = get_negative_prompt_entry('STYLE_NEGATIVES', style_low) or get_negative_prompt_entry('STYLE_NEGATIVES', 'original')
    else:
        prof = {
            'lead': f'Rendered in {resolved_style} art style with distinct {resolved_style} visual medium and textures.',
            'tail': f'Strictly rendered in {resolved_style} aesthetic.',
            'video_lead': f'Animated and rendered in {resolved_style} visual style.',
            'rule': f'{resolved_style} aesthetic with high-fidelity textures and coherent visual styling.',
            'vlm_directive': f"- MANDATORY STYLE_TARGET OVERRIDE ({resolved_style}): Strictly enforce the '{resolved_style}' visual medium across both BLOCK 1 and BLOCK 2.",
            'neg_prefix': get_negative_prompt_entry('STYLE_NEGATIVES', style_low) or get_negative_prompt_entry('STYLE_NEGATIVES', 'original'),
            'strip_pat': None,
            'strip_repl': resolved_style,
        }
    cast_prof_info = _analyze_scene_cast_and_extras(raw_u)
    tax_prof = _detect_subject_taxonomy_and_species_lock(raw_u, '', '', '', has_reference_image=False)
    if tax_prof.get('is_vehicle_or_object'):
        if style_low == 'semi-real':
            prof['lead'] = 'High-end 2.5D semi-realistic cinematic digital art and tactile concept rendering, crisp stylized-realistic surface shading, luminous translucent material refraction and specular highlights, physically plausible micro-textures, and rich atmospheric depth while strictly depicting the exact prompted object, machine, or scene with zero unrequested human figures or faces.'
            prof['tail'] = 'Rendered in crisp high-end 2.5D semi-realistic digital art aesthetic with tactile translucent surface shaders, sharp specular reflections, and refined cinematic rim lighting.'
            prof['video_lead'] = 'High-end 2.5D semi-realistic cinematic sequence preserving crisp stylized-realistic object geometry, luminous surface reflections, and tactile material physics of <Picture 1>.'
            prof['rule'] = 'high-end 2.5D semi-realistic digital art aesthetic with crisp stylized-realistic object geometry, luminous material refraction, specular highlights, and tactile surface micro-detail.'
            prof['vlm_directive'] = "- MANDATORY STYLE_TARGET OVERRIDE (semi-real — HIGH-END 2.5D SEMI-REALISTIC OBJECT & SCENE ART): Render the exact prompted object, machine, prop, or environment in polished modern 2.5D semi-realistic digital art with crisp geometry, luminous surface refraction, specular highlights, and rich atmospheric depth. NEVER invent human characters, faces, skin, irises, hair, or clothing onto an inanimate object or non-human scene."
            prof['strip_repl'] = 'high-end 2.5D semi-realistic digital art'
        elif style_low == 'realism':
            prof['lead'] = 'RAW unretouched 35mm live-action cinema photograph shot on ARRI Alexa 65 with Zeiss Master Prime 50mm f/2.0 lens, grounded real-world physical materials, crisp tactile surface micro-texture, natural optical refraction and reflections, and authentic physical depth of field while strictly depicting the exact prompted object or environment with zero unrequested human figures.'
            prof['tail'] = 'Captured as an authentic raw 35mm ARRI Alexa 65 live-action photograph with real physical materials, accurate specular reflections, and natural optical depth of field.'
            prof['video_lead'] = 'RAW 35mm live-action motion picture sequence shot on ARRI Alexa 65 with authentic physical materials, crisp surface reflections, and real-world lighting physics.'
            prof['rule'] = 'raw unretouched 35mm ARRI Alexa 65 live-action photography with authentic physical materials, tactile micro-texture, and natural optical reflections.'
            prof['vlm_directive'] = '- MANDATORY STYLE_TARGET OVERRIDE (realism — RAW 35MM LIVE-ACTION OBJECT & SCENE PHOTOGRAPHY): Render the exact prompted object, machine, or environment as a 100% real-world live-action cinema photograph with authentic physical materials and lighting. NEVER invent unrequested human characters, faces, skin, or clothing.'
        elif style_low == 'anime':
            prof['lead'] = 'Authentic flat 2D anime cel-shaded keyframe screenshot (anime screencap, flat color, cel shading), crisp hand-drawn black ink lineart outlines, discrete 2-tone flat cel shadow steps, vibrant flat 2D anime color fills, and hand-painted 2D anime scene art while strictly depicting the exact prompted object or environment with zero unrequested human figures.'
            prof['tail'] = 'Illustrated strictly as an authentic flat 2D anime cel-shaded keyframe screenshot with crisp black ink lineart and discrete 2-tone cel shadows.'
            prof['video_lead'] = 'Faithfully preserving the exact 2D anime cel-shaded rendering style, linework, color palette, and object design of <Picture 1> with fluid animated motion.'
            prof['vlm_directive'] = '- MANDATORY STYLE_TARGET OVERRIDE (anime — FLAT 2D ANIME OBJECT & SCENE KEYFRAME): Translate the exact prompted object or environment into a crisp 2D anime cel-shaded keyframe with clean ink lineart and discrete cel shadows. NEVER invent unrequested human characters or faces.'
        elif style_low == 'cartoonish':
            prof['lead'] = 'Authentic flat 2D cel-shaded cartoon animation frame in classic Western animated series style, bold black ink outlines, discrete flat 2-tone cel color fills without 3D gradients, and expressive hand-drawn 2D prop and background art while strictly depicting the exact prompted object or environment with zero unrequested human figures.'
            prof['tail'] = 'Drawn entirely as a flat 2D cel-shaded cartoon animation frame with bold black ink outlines and discrete flat cel shadow steps.'
            prof['vlm_directive'] = '- MANDATORY STYLE_TARGET OVERRIDE (cartoonish — FLAT 2D CARTOON OBJECT & SCENE FRAME): Translate the exact prompted object or environment into a flat 2D cel-shaded Western cartoon frame with bold ink outlines. NEVER invent unrequested human characters or faces.'
    wants_dual_subj = bool(cast_prof_info['has_multi_main_cast'] or cast_prof_info['has_background_extras']) and not bool(tax_prof.get('is_vehicle_or_object'))
    if wants_dual_subj:
        for k_field in ('lead', 'tail', 'video_lead', 'rule'):
            val_d = str(prof.get(k_field, ''))
            val_d = re.sub(r'(?i)\b50mm\s+f/1\.4\s+lens\b', '35mm f/5.6 deep-focus cinema lens keeping all foreground characters in razor-sharp focus on the same camera plane', val_d)
            val_d = re.sub(r'(?i)\band\s+natural\s+optical\s+depth\s+of\s+field\b', 'and crisp f/5.6 deep-focus optics across all active characters', val_d)
            prof[k_field] = re.sub(r'\s{2,}', ' ', val_d).strip()
    if morph['feat_desc']:
        feat_d = morph['feat_desc']
        tusk_front = f'prominently featuring {feat_d}'
        cur_lead = str(prof.get('lead', '')).strip()
        if 'tusk' not in cur_lead[:220].lower() and 'fang' not in cur_lead[:220].lower() and 'boar' not in cur_lead[:220].lower():
            if ',' in cur_lead[:120]:
                head_c, rest_c = cur_lead.split(',', 1)
                prof['lead'] = f'{head_c}, {tusk_front},{rest_c}'.strip()
            else:
                prof['lead'] = f'Featuring {feat_d}, {cur_lead}'.strip()
        if 'tusk' not in str(prof.get('tail', '')).lower() and 'fang' not in str(prof.get('tail', '')).lower():
            prof['tail'] = f"{str(prof.get('tail', '')).rstrip('. ')}, prominently featuring {feat_d}.".strip()
        if 'tusk' not in str(prof.get('vlm_directive', '')).lower() and 'fang' not in str(prof.get('vlm_directive', '')).lower():
            prof['vlm_directive'] = f"{str(prof.get('vlm_directive', '')).rstrip()} CRITICAL PROMPT MORPHOLOGY LOCK: Explicitly describe {feat_d} in the opening sentences of BLOCK 1 ([IMAGE]) and BLOCK 2 exactly as prompted — NEVER omit, hide, or flatten prompted tusks, fangs, animal heads, or creature anatomy."
        if morph['neg_guard']:
            cur_neg_p = str(prof.get('neg_prefix', '')).strip()
            if morph['neg_guard'][:28].lower() not in cur_neg_p.lower():
                prof['neg_prefix'] = f"{morph['neg_guard']}, {cur_neg_p}" if cur_neg_p else morph['neg_guard']
    return prof


def _has_explicit_prompt_framing_override(user_scene_input: str) -> bool:
    u_txt = str(user_scene_input or '').strip()
    if not u_txt:
        return False
    if 'Reference Video Slot #5' in u_txt and 'KINETIC ACTION & BODY CHOREOGRAPHY GUIDE' not in u_txt:
        return True
    return bool(
        re.search(
            r'(?i)\b(?:extreme[-\s]?close[-\s]?up|close[-\s]?up|macro\s+shot|medium[-\s]?close[-\s]?up|chest[-\s]?up|waist[-\s]?up|medium[-\s]?shot|medium[-\s]?wide|knee[-\s]?up|wide[-\s]?shot|wide[-\s]?angle\s+shot|full[-\s]?body|head[-\s]?to[-\s]?toe|establishing\s+shot|närbild|extrem\s+närbild|halvbild|helbild|vidvinkel)\b',
            u_txt,
        )
    )


def _get_zoom_and_lighting_specs(resolved_zoom: str, resolved_lighting: str, style_low: str, user_scene_input: str = '', background_extras_crowd: str = '', has_reference_image: bool = False) -> tuple:
    is_2d = style_low in ('cartoonish', 'anime')
    z_low = str(resolved_zoom or 'medium-shot').strip().lower()
    cast_z = _analyze_scene_cast_and_extras(user_scene_input, background_extras_crowd=background_extras_crowd)
    tax_z = _detect_subject_taxonomy_and_species_lock(user_scene_input, '', '', '', has_reference_image=has_reference_image)
    is_non_human_obj_z = bool(tax_z.get('is_vehicle_or_object'))
    wants_dual_subj = bool(cast_z['has_multi_main_cast']) and not is_non_human_obj_z
    n_cast = int(cast_z['main_cast_count'])
    shot_lbl = 'two-shot' if n_cast == 2 else f'{n_cast}-character ensemble shot'
    if is_non_human_obj_z:
        zoom_map = {
            'extreme-close-up': 'Extreme macro close-up framing intricate surface micro-details and textures of the primary object filling the frame',
            'close-up': 'Tight close-up macro shot framing key structural details and material textures of the primary subject',
            'medium-close-up': 'Medium close-up shot framing the primary object tightly with crisp surrounding detail',
            'medium-shot': 'Balanced medium shot framing the entire primary object or scene subject clearly at mid-distance',
            'medium-wide': 'Medium-wide shot framing the entire primary object and its immediate surrounding environment',
            'wide-shot': 'Wide-angle master shot framing the complete primary subject inside the expansive environment',
            'extreme-wide-establishing': 'Extreme wide-angle establishing shot where the vast environment dominates the frame',
        }
    else:
        zoom_map = {
            'extreme-close-up': 'Extreme macro close-up framing tightly focused on the face and eyes filling the frame',
            'close-up': (
                f'Balanced medium close-up {shot_lbl} framing all {n_cast} foreground characters on the exact same foreground plane in razor-sharp 35mm f/5.6 deep focus'
                if wants_dual_subj else
                'Tight close-up portrait framing from the shoulders and neck up focusing on facial expression'
            ),
            'medium-close-up': (
                f'Balanced medium close-up {shot_lbl} framing all {n_cast} foreground characters on the exact same foreground plane in razor-sharp 35mm f/5.6 deep focus'
                if wants_dual_subj else
                'Medium close-up chest-up framing from the mid-torso to the head'
            ),
            'medium-shot': (
                f'Balanced waist-up medium {shot_lbl} framing all {n_cast} foreground characters at matching scale in razor-sharp 35mm f/5.6 deep focus'
                if wants_dual_subj else
                'Balanced waist-up medium shot framing the subject from the waist to the head'
            ),
            'medium-wide': 'Medium-wide knee-up shot framing the subject from the knees to the head',
            'wide-shot': 'Full-body wide-angle master shot framing the entire subject from head to toe inside the expansive environment',
            'extreme-wide-establishing': 'Extreme wide-angle establishing shot where the vast environment dominates the frame and the full-body subject is seen at a distance',
        }
    if has_reference_image and (not wants_dual_subj) and (not _has_explicit_prompt_framing_override(user_scene_input)):
        zoom_desc = 'Matching the exact camera angle, framing distance, and initial composition of the reference image'
    else:
        zoom_desc = zoom_map.get(z_low, f'Framed in a {resolved_zoom}')
    l_low = str(resolved_lighting or 'auto').strip().lower()
    light_map = {
        'natural-muted-cinema': 'naturalistic cinema lighting with subdued filmic color saturation, balanced skin tones, and soft highlight roll-off',
        'desaturated-low-chroma': 'desaturated low-chroma atmospheric lighting with muted pastel tones, restrained color intensity, and soft neutral contrast',
        'bleach-bypass-gritty': 'gritty silver-retained bleach-bypass cinema lighting with heavily desaturated colors, metallic midtones, and deep shadows',
        'cinematic-dark': 'dramatic high-contrast chiaroscuro dark lighting with deep shadows and sharp rim light',
        'volumetric-day': 'bright volumetric daylight with sunbeams and god rays cutting through the atmosphere',
        'neon-cyberpunk': 'vibrant neon cyberpunk environmental illumination with saturated cyan and magenta ambient glow and reflections on surrounding surfaces and outer hair/shoulder rim light',
        'golden-hour': 'warm low-angle golden hour sunset sunlight with rich amber highlights and long soft shadows',
        'moonlit-noir': 'cold silvery moonlit noir night illumination with deep indigo shadows and pale lunar highlights',
        'studio-rim-light': 'crisp three-point studio key and rim lighting sculpting the silhouette with clean highlights',
        'overcast-soft': 'soft diffused overcast sky illumination with gentle even shadowless ambient light',
    }
    light_desc = light_map.get(l_low, '' if l_low in ('auto', '') else f'{resolved_lighting} illumination')
    if is_2d and light_desc:
        light_desc = light_desc.replace('studio key and rim lighting', '2D cel-shaded rim lighting').replace('chiaroscuro', 'high-contrast 2D')
    return (zoom_desc, light_desc)


def _resolve_color_saturation_strength(resolved_lighting: str, custom_style_or_lighting: str = '', user_scene_input: str = '') -> float:
    l_low = str(resolved_lighting or 'auto').strip().lower()
    combo = f'{l_low} {custom_style_or_lighting or ""} {user_scene_input or ""}'.lower()
    m_num = re.search(r'\b(?:saturation|chroma|mättnad|färgstyrka|color[_\s-]*strength)\s*[:=]?\s*(0\.\d+|1\.\d+|1|0|\d{1,3}\s*%)', combo)
    if m_num:
        raw_v = m_num.group(1).strip()
        val = float(raw_v[:-1].strip()) / 100.0 if raw_v.endswith('%') else float(raw_v)
        return max(0.15, min(1.25, val))
    if 'bleach-bypass' in combo or 'bleach bypass' in combo or 'monochrome' in combo:
        return 0.38
    if any(k in combo for k in ('desaturated', 'low-chroma', 'low chroma', 'tona ner färg', 'mindre färg', 'avmättad', 'washed out')):
        return 0.56
    if any(k in combo for k in ('natural-muted', 'muted', 'subtle color', 'dämpad färg', 'neutral color', 'overcast-soft', 'moonlit-noir')):
        return 0.70
    if 'neon-cyberpunk' in l_low:
        return 0.96
    return 0.80


def _sanitize_camera_movement_for_settings(resolved_cam_move: str, resolved_zoom: str, style_low: str, allow_camera_movement: bool = False, user_scene_input: str = '', background_extras_crowd: str = '') -> str:
    cam_s = str(resolved_cam_move or '').strip()
    z_low = str(resolved_zoom or 'medium-shot').strip().lower()
    is_2d = style_low in ('cartoonish', 'anime')
    cast_cam = _analyze_scene_cast_and_extras(user_scene_input, background_extras_crowd=background_extras_crowd)
    wants_dual_subj = bool(cast_cam['has_multi_main_cast'])
    n_cast = int(cast_cam['main_cast_count'])
    shot_lbl = 'two-shot' if n_cast == 2 else f'{n_cast}-character shot'
    if not allow_camera_movement:
        if is_2d:
            return f'smooth locked-off 2D animation camera holding a steady {z_low} framing at constant camera distance'
        if wants_dual_subj:
            return f'locked-off tripod 35mm f/5.6 deep-focus cinema lens holding a steady {shot_lbl} at constant camera distance keeping all {n_cast} foreground characters in razor-sharp focus'
        return f'locked-off tripod cinema lens holding a steady {z_low} master shot at constant camera distance with zero zoom or pan'
    cam_s = re.sub(r'\s*\([^)]*\)\s*', ' ', cam_s).strip()
    if is_2d:
        cam_s = re.sub(r'(?i)\b\d{2,3}mm\s+(?:portrait\s+|macro\s+|anamorphic\s+)?(?:lens\s+|master\s+shot\s+)?(?:at\s+f/\d+(?:\.\d+)?\s*)?', 'smooth 2D animation camera ', cam_s)
        cam_s = re.sub(r'(?i)\bwith\s+shallow\s+depth\s+of\s+field\b', 'with clean 2D multiplane depth', cam_s)
    elif wants_dual_subj:
        cam_s = re.sub(r'(?i)\bwith\s+shallow\s+depth\s+of\s+field\b', f'with f/5.6 deep focus keeping all {n_cast} foreground characters sharp', cam_s)
    elif 'close-up' in z_low:
        cam_s = re.sub(r'(?i)\bmedium-wide\b', z_low, cam_s)
    return re.sub(r'\s{2,}', ' ', cam_s).strip()


_UNIVERSAL_LIGHTING_IDENTITY_LOCK_RULE = (
    "- UNIVERSAL LIGHTING-VS-IDENTITY SEPARATION (APPLIES TO ALL LIGHTING PRESETS, STYLES & LORAS): "
    "Apply LIGHTING_AMBIENT (including moonlit-noir, neon-cyberpunk, cinematic-dark, golden-hour, "
    "volumetric-day, bleach-bypass-gritty, studio-rim-light, custom, or auto) and any visual style strictly "
    "to the surrounding environment, atmospheric haze, reflections, background surfaces, shadows, and outer "
    "hair/shoulder rim highlights. Keep the protagonist's irises in their exact natural eye color with soft, "
    "natural ambient light reflections, authentic skin tone, consistent hair length and silhouette, and "
    "consistent wardrobe across every shot unless the user's scene prompt explicitly requests a change."
)


def _resolve_qwenvl_system_prompt(master_duration: str, cut_1: str, cut_2: str, style_target: str, camera_zoom: str, lighting_ambient: str, subject_1_age: str, age_difference: str, camera_movement: str, content_rating_mode: str=CONTENT_RATING_MODE_PRESETS[0], audio_soundtrack_mode: str='sfx_only', user_scene_input: str='', allow_camera_movement: bool=False, has_reference_image: bool=False, resolved_continuity_mode: str='locked_stage_environment', resolved_rating_tier: str='', has_clothing_ref: bool=False):
    search_dirs = _get_default_vault_search_dirs()
    pkg_root = search_dirs[0]
    rating_tier = str(resolved_rating_tier or '').strip() or _resolve_content_rating_tier(content_rating_mode, user_scene_input)
    tax_sys_02 = _detect_subject_taxonomy_and_species_lock(user_scene_input, '', subject_1_age, '', has_reference_image=has_reference_image)
    if rating_tier in ('nsfw_explicit', 'uncensored_action'):
        rating_directive = "- CONTENT_RATING_MODE = UNCENSORED / NSFW_MODE ACTIVE (100% UNRESTRICTED PROMPT & SLOT #5 REFERENCE-VIDEO FIDELITY): Follow BOTH the user's prompt AND any Slot #5 Reference Video actions with 100% literal, uncensored physical, garment-removal, handheld-prop, and anatomical precision. NEVER use vague euphemisms (such as 'the object' or 'into her body' when a concrete item/glass prop or specific anatomical action is present), and NEVER force garments or underwear to stay securely in place when the user prompt or Slot #5 Reference Video removes or shifts them (keep attire unchanged ONLY when neither the user prompt nor Slot #5 removes garments)."
    elif tax_sys_02.get('is_non_human'):
        rating_directive = "- CONTENT_RATING_MODE = SFW (STRICTLY SAFE-FOR-WORK / NON-HUMAN OBJECT OR SCENE): Keep the depiction strictly safe-for-work and family-friendly. Strictly preserve the exact prompted non-human object, machine, animal, or environment — NEVER invent unrequested human characters, faces, portraits, or clothing."
    elif has_reference_image or has_clothing_ref:
        rating_directive = "- CONTENT_RATING_MODE = SFW (STRICTLY NON-NUDE / 100% REFERENCE-OUTFIT PRESERVING): Strictly NO explicit nudity, NO exposed nipples or genitalia, and NO sexual or erotic acts in BLOCK 1 or BLOCK 2. Faithfully preserve 100% of the character's exact visible reference outfit, garment cut, crop/straps, neck choker/accessories, and lower-body bottoms/belt from the provided reference image(s) without replacing or covering them with different modest attire."
    else:
        rating_directive = "- CONTENT_RATING_MODE = SFW (STRICTLY SAFE-FOR-WORK / FAMILY-FRIENDLY): All subjects MUST be 100% clothed in modest, non-revealing full-coverage attire. Strictly NO nudity, NO cleavage, NO lingerie/bikini/bra armor, NO bare chest/midriff/pelvis, and NO erotic or sensual language in BLOCK 1 or BLOCK 2."
    style_low = str(style_target or 'realism').strip().lower()
    style_prof = _get_style_compiler_profile(style_target, user_scene_input)
    style_override_rule = style_prof['vlm_directive']
    (zoom_desc, light_desc) = _get_zoom_and_lighting_specs(camera_zoom, lighting_ambient, style_low, user_scene_input=user_scene_input, has_reference_image=has_reference_image)
    clean_cam_move = _sanitize_camera_movement_for_settings(camera_movement, camera_zoom, style_low, allow_camera_movement=allow_camera_movement, user_scene_input=user_scene_input)
    aud_m = str(audio_soundtrack_mode or 'sfx_only').lower()
    m_dur_num = re.search(r'(\d+(?:\.\d+)?)', str(master_duration or '20-second'))
    dur_sec_sys = float(m_dur_num.group(1)) if m_dur_num else 20.0
    tok_budget_sys = _compute_dynamic_vlm_token_budget(dur_sec_sys)
    target_shot_count = tok_budget_sys['target_shots']
    min_w_sys = tok_budget_sys['min_words']
    max_w_sys = tok_budget_sys['max_words']
    per_shot_w_sys = tok_budget_sys['per_shot_words']
    shot_headers_str = ', '.join((f'[Shot {i}]' for i in range(1, target_shot_count + 1)))
    cont_mode_sys = str(resolved_continuity_mode or 'locked_stage_environment').strip().lower()
    if cont_mode_sys == 'hollywood_multi_scene_cuts':
        master_take_label = 'HOLLYWOOD MULTI-SCENE EDITORIAL SEQUENCE — INTENTIONAL SCENE CUTS BETWEEN ACTS'
        continuity_carryover_rule = f'- MULTI-SCENE HOLLYWOOD EDITORIAL TIMELINE ({target_shot_count} CHRONOLOGICAL 5-SECOND SHOTS: {shot_headers_str} | TARGET LENGTH: {min_w_sys}-{max_w_sys} WORDS TOTAL, ~{per_shot_w_sys} WORDS PER SHOT): Write all {target_shot_count} sequential shot sections ({shot_headers_str}) inside BLOCK 2, distributing the user prompt\'s chronological story acts across the full {master_duration} timeline. Whenever a new location, environment, or major editorial camera angle cut begins in [Shot K] (K >= 2), prefix that shot body with [SCENE CUT] and start IMMEDIATELY in the new camera framing/altitude so each 5-second [Shot K] stays within ONE coherent spatial zone and camera scale with zero mid-window jump cuts. In character-visible shots, keep <Subject 1>\'s exact facial identity, hair, and attire 100% consistent with <Picture 1>; in exterior wide/aerial vehicle, craft, or landscape shots seen from outside at a distance, describe ONLY the enclosed exterior vehicle hull (explicitly repeating its hull color and materials), its forward flight/motion trajectory, and the surrounding environment — NEVER mix interior facial expressions, hair, or dashboard micro-details into an exterior wide/aerial shot.'
    elif cont_mode_sys == 'continuous_one_shot':
        master_take_label = 'CONTINUOUS ONE-SHOT LONG TAKE — SEAMLESS CAMERA TRAVERSAL ACROSS EVOLVING SPACES'
        continuity_carryover_rule = f'- CONTINUOUS ONE-SHOT TRAVERSAL & STATE CARRYOVER ({target_shot_count} CHRONOLOGICAL 5-SECOND SHOTS: {shot_headers_str} | TARGET LENGTH: {min_w_sys}-{max_w_sys} WORDS TOTAL, ~{per_shot_w_sys} WORDS PER SHOT): Write all {target_shot_count} sequential shot sections ({shot_headers_str}) inside BLOCK 2 as one unbroken Steadicam/dolly tracking take with zero hard cuts. Distribute the user prompt\'s spatial journey chronologically from [Shot 1] (initial starting environment of <Picture 1>) through intermediate thresholds/transitions into the destination environment in the later shots, explicitly anchoring the ending position and camera motion of [Shot K-1] at the start of [Shot K].'
    else:
        master_take_label = 'SINGLE UNBROKEN CONTINUOUS TAKE — ZERO HARD CUTS'
        continuity_carryover_rule = f'- MULTI-WINDOW CONTINUITY & STATE CARRYOVER ({target_shot_count} CHRONOLOGICAL 5-SECOND SHOTS: {shot_headers_str} | TARGET LENGTH: {min_w_sys}-{max_w_sys} WORDS TOTAL, ~{per_shot_w_sys} WORDS PER SHOT): Write all {target_shot_count} sequential shot sections ({shot_headers_str}) inside BLOCK 2 (1 shot per 5-second continuation window, giving the final [Shot {target_shot_count}] the exact same ~{per_shot_w_sys}-word descriptive richness as [Shot 1]). Every [Shot K] (for K >= 2) MUST begin by explicitly anchoring the exact ending body posture, camera framing, clothing/armor state, and spatial position from the final frame of [Shot K-1] before introducing the next physical progression, ensuring zero sudden pose resets across continuation windows.'
    morph_sys = _extract_prompt_morphology_profile(user_scene_input)
    has_orc_tusks_sys = bool(morph_sys['has_tusks'])
    wants_face_metal_sys = _has_explicit_facial_metal_request(user_scene_input)
    tusk_silent_note = ' (while keeping the two sharp protruding lower-jaw tusks 100% visible outside the lips)' if has_orc_tusks_sys else ''
    if aud_m == 'sfx_only':
        audio_directive = f"- MANDATORY AUDIO_SOUNDTRACK_MODE = SFX ONLY (PURE DIEGETIC FOLEY & NATURAL EXPRESSIONS, NO MUSIC / NO SINGING): In BLOCK 2, preserve all natural facial expressions, breathing, and actions from the user prompt{tusk_silent_note} without unrequested singing or musical score. Describe realistic physical sound effects and environmental foley inside [Overall Soundscape]. Completely OMIT [Non-Diegetic Music]."
    elif aud_m == 'sfx_and_speech':
        detected_sys_lang = _detect_spoken_dialogue_language(user_scene_input)
        audio_directive = f'- MANDATORY AUDIO_SOUNDTRACK_MODE = SFX & NATURAL SPEECH ONLY (MINIMAX H3 <d> DIALOGUE TAG SUPPORT): In BLOCK 2, describe realistic physical sound effects (foley, ambience) and natural spoken dialogue/voice inside [Overall Soundscape] and {shot_headers_str}. Whenever a character speaks dialogue or the user writes quoted speech (e.g. "..." or ”...”), convert and wrap the exact spoken line in MiniMax H3 native dialogue tags while preserving the original spoken language and wording: <d>[{detected_sys_lang}] "exact spoken words"</d>. Completely OMIT [Non-Diegetic Music].'
    elif aud_m == 'instrumental_bgm':
        audio_directive = f"- MANDATORY AUDIO_SOUNDTRACK_MODE = INSTRUMENTAL BACKGROUND MUSIC + SFX (NO SINGING LYRICS): In BLOCK 2, preserve all natural facial expressions and physical actions from the user prompt{tusk_silent_note} without unrequested singing lyrics. Include realistic foley in [Overall Soundscape] and a purely instrumental cinematic score in [Non-Diegetic Music]."
    else:
        audio_directive = "- MANDATORY AUDIO_SOUNDTRACK_MODE = BACKGROUND MUSIC WITH VOCALS / LIP-SYNC: In BLOCK 2, include synchronized studio lead vocals and expressive singing in [Overall Soundscape] and [Non-Diegetic Music] with clear mouth and lip articulation."
    eff_zoom_label = 'reference-image-framing' if (has_reference_image and not _has_explicit_prompt_framing_override(user_scene_input)) else camera_zoom
    if cont_mode_sys == 'hollywood_multi_scene_cuts':
        cam_zoom_rule = f"- CAMERA_ZOOM = {eff_zoom_label} ({zoom_desc} in Shot 1, with intentional cinematic framing & camera angle evolution across [SCENE CUT] boundaries) | CAMERA_MOVEMENT = {clean_cam_move}"
        style_env_lock_note = 'LOCK IDENTICAL VISUAL MEDIUM & CHARACTER IDENTITY ACROSS ALL SCENE CUTS WHILE ALLOWING PROMPTED ENVIRONMENT & LIGHTING PROGRESSION'
    elif cont_mode_sys == 'continuous_one_shot':
        cam_zoom_rule = f"- CAMERA_ZOOM = {eff_zoom_label} ({zoom_desc}) | CAMERA_MOVEMENT = {clean_cam_move} (EXECUTE CONTINUOUS UNBROKEN CAMERA TRACKING SMOOTHLY AS THE ENVIRONMENT EVOLVES)"
        style_env_lock_note = 'LOCK IDENTICAL VISUAL MEDIUM & CHARACTER IDENTITY ACROSS THE CONTINUOUS ONE-SHOT JOURNEY WHILE ALLOWING NATURAL SPATIAL & LIGHTING EVOLUTION'
    else:
        cam_zoom_rule = (
            f"- CAMERA_ZOOM = {eff_zoom_label} ({zoom_desc}) | CAMERA_MOVEMENT = {clean_cam_move} (EXECUTE THIS REQUESTED CAMERA MOVEMENT SMOOTHLY ACROSS THE SINGLE UNBROKEN TAKE WITHOUT HARD JUMP CUTS)"
            if allow_camera_movement else
            f"- CAMERA_ZOOM = {eff_zoom_label} ({zoom_desc} — MAINTAIN CONSTANT CAMERA DISTANCE ACROSS ALL SHOTS WITHOUT UNREQUESTED ZOOM-IN, DOLLY-IN, OR JUMP CUTS)\n- CAMERA_MOVEMENT = {clean_cam_move}"
        )
        style_env_lock_note = 'LOCK IDENTICAL TRANSFORMATION, SHADING, AND LIGHTING ACROSS ALL SHOTS'
    subj_tax_sys = _detect_subject_taxonomy_and_species_lock(user_scene_input, '', subject_1_age, has_reference_image=has_reference_image)
    is_non_human_sys = bool(subj_tax_sys['is_non_human'])
    use_auto_age_sys = bool(subj_tax_sys['use_auto_age_bypass'])
    age_prof_sys = _build_age_authority_profile(
        subject_1_age,
        is_female=True,
        has_orc_tusks=has_orc_tusks_sys,
        allow_facial_metal=wants_face_metal_sys,
        style_target=style_target,
        tusk_descriptor=morph_sys['feat_desc'],
        is_non_human=use_auto_age_sys,
        species_lock_phrase=subj_tax_sys['species_lock_clause'],
    )
    age_header_line = (
        '- SUBJECT_TAXONOMY_LOCK = NON-HUMAN / SPECIES-TRUE MORPHOLOGY (DO NOT INVENT HUMAN AGE, HUMAN FACE, OR CLOTHING; NEVER MUTATE SPECIES OR TURN MAMMALS INTO BIRDS)'
        if is_non_human_sys else (
            '- SUBJECT_1_AGE = auto_from_prompt_or_ref (FOLLOW EXACT AGE & SPECIES FROM PROMPT OR REFERENCE IMAGE)'
            if use_auto_age_sys else
            f'- SUBJECT_1_AGE = {subject_1_age} (NODE AGE IS ABSOLUTE LAW OVER PROMPT AND IMAGE)\n- AGE_DIFFERENCE = {age_difference}'
        )
    )
    b1_morph_note = (
        f'exact species morphology ({subj_tax_sys["species_lock_clause"] or "faithful to prompt and reference image"})'
        if use_auto_age_sys else
        f'SUBJECT_1_AGE facial morphology ({age_prof_sys["lead_badge"]})'
    )
    runtime_header = f"\n\n[ACTIVE RUNTIME COMPILER PARAMETERS]\n- MASTER_DURATION = {master_duration} ({master_take_label})\n- SCENE_CONTINUITY_MODE = {cont_mode_sys}\n{continuity_carryover_rule}\n- STYLE_TARGET = {style_target} ({style_prof['lead']} — {style_env_lock_note})\n{cam_zoom_rule}\n- LIGHTING_AMBIENT = {lighting_ambient} ({light_desc or 'scene-adaptive illumination'})\n{_UNIVERSAL_LIGHTING_IDENTITY_LOCK_RULE}\n{age_header_line}\n{age_prof_sys['vlm_rule']}\n{rating_directive}\n{style_override_rule}\n{audio_directive}\n- CRITICAL KREA 2 & FRAME-0 CAUSALITY RULE: Inside BLOCK 1 ([IMAGE]) AND inside [Master Scene & Visual Theme] of BLOCK 2, describe ONLY the static t=0.0s Frame-0 starting state (initial pose, initial attire, identity, lighting, and room setting). NEVER place future sequential actions, delayed props/items pulled out in later shots, 180-degree turns, or later garment removals into BLOCK 1 or [Master Scene & Visual Theme]. Do NOT write '<Subject 1>', 'Subject 1', '(none (single subject))', or raw parameter labels inside BLOCK 1; use '<Subject 1>' tags ONLY inside BLOCK 2.\n"
    vault = _load_licensed_allan_ballan_vault(search_dirs)
    if vault:
        core_prompt = str(vault.get('system_prompt', '')).strip()
        redacted_base = str(vault.get('lm_studio_redacted_prompt', '')).strip()
        if core_prompt:
            core_prompt = core_prompt.replace('Event_1', cut_1).replace('Event_2', cut_2)
            core_prompt = re.sub(r'strictly between \d+ and \d+ words total', f'strictly between {min_w_sys} and {max_w_sys} words total across all {target_shot_count} shots', core_prompt)
            core_prompt = re.sub(r'(?is)-\s*AUTOMATIC_CONTENT_SCANNER\s*=.*?(?=-\s*OPTICAL_FRAME_COMPILER|\Z)', f'- NODE CONTENT RATING AUTHORITY = {rating_directive}\n', core_prompt)
            if rating_tier != 'sfw':
                core_prompt = re.sub(
                    r'(?i)when\s+in\s+SFW_MODE\s+or\s+UNCENSORED_ACTION\s+without\s+explicit\s+erotica,\s*keep\s+all\s+attire\s+securely\s+in\s+place\s+without\s+unrequested\s+exposure\.',
                    'NSFW_MODE IS ACTIVE FOR ALL EXPLICIT OR INTIMATE USER-PROMPT AND SLOT #5 REFERENCE-VIDEO ACTIONS: describe every physical action, garment/underwear removal, concrete handheld prop, and anatomical interaction with literal spatial precision (keep attire unchanged ONLY when neither the user prompt nor Slot #5 removes or adjusts garments).',
                    core_prompt,
                )
                core_prompt = re.sub(
                    r'(?i)exact\s+outfit/garments\s*\(never\s+swap\s+rooms\s+or\s+add\s+unrequested\s+skirts/clothes\)',
                    'consistent initial outfit materiality from Frame 0 (preserving attire unless the user prompt or Slot #5 Reference Video explicitly removes or adjusts garments; never swap rooms or add unrequested clothes)',
                    core_prompt,
                )
            core_prompt = re.sub(r'(?i)\bA\s+dynamic\s+low-angle\s+medium-wide\b', 'A balanced eye-level medium-wide', core_prompt)
            core_prompt = re.sub(r'(?i)\band\s+fortress\s+scale\b', 'and spatial depth', core_prompt)
            core_prompt = re.sub(r'(?i)If\s+interior,\s+enforce\s+chiaroscuro\s+studio\s+lighting\.', 'If interior, preserve natural room illumination and depth.', core_prompt)
            core_prompt = re.sub(r'(?i)Re-state\s+the\s+character\'s\s+core\s+visual\s+identity\s+and\s+age\s+profile\.\s*Apply\s+ledföljd\s*\([^)]*\)\s*to\s+prohibit\s+duplicate\s+geometry\.', 'Focus 100% of the shot description on seamless action progression, body choreography, expression, and natural surface/garment physics.', core_prompt)
            core_prompt = re.sub(r'(?i)Re-state\s+the\s+character\'s\s+core\s+visual\s+identity\s+and\s+age\s+profile,\s+and\s+enforce\s+rigid\s+skeletal\s+rigging\s+vectors\s*\([^)]*\)\.', 'Focus 100% of the shot description on completing the prompted choreography, posture transitions, and expressive acting with natural physical momentum.', core_prompt)
            if target_shot_count >= 4 and '[Shot 4]' not in core_prompt and '[Constraints]' in core_prompt:
                extra_shot_blocks = '\n\n'.join((
                    (
                        f'[Shot {s_i}]\nAdvancing the chronological multi-scene story into window {s_i} of {target_shot_count} (prefix with [SCENE CUT] ONLY if cutting to a new location or camera setup; omit [SCENE CUT] if continuing the exact camera angle and scale of [Shot {s_i - 1}]): Stay within one coherent camera scale — if character-visible, preserve exact subject identity; if exterior wide/aerial vehicle or environment view, describe only the exterior hull (repeating its exact color/material) and environment without interior facial/cockpit micro-details.'
                        if cont_mode_sys == 'hollywood_multi_scene_cuts' else
                        f'[Shot {s_i}]\nContinuing seamlessly from the final frame of [Shot {s_i - 1}] with zero scene cuts: Execute the next chronological phase of the user-prompted choreography, full-body motion, and expressive acting across window {s_i} of {target_shot_count}.'
                    )
                    for s_i in range(4, target_shot_count + 1)
                ))
                core_prompt = core_prompt.replace('[Constraints]', f'{extra_shot_blocks}\n\n[Constraints]', 1)
            if not use_auto_age_sys:
                core_prompt = _apply_age_override_to_text(core_prompt, subject_1_age)
            redacted_base = core_prompt
            print(f"[EZ-QWEN3-VL] 🔒 Valid License Verified ({rating_tier.upper()} | Mode: {cont_mode_sys} | Style: {style_target} | Age: {'species_auto' if use_auto_age_sys else subject_1_age} | Audio: {aud_m} | Shots: {target_shot_count} | MaxTokens: {tok_budget_sys['transformers_max_new_tokens']}/{tok_budget_sys['gguf_max_tokens']}) -> Decrypted allan_ballan_core.enc in RAM.")
            return (core_prompt + runtime_header, redacted_base + runtime_header, 'PRO_LICENSED // allan_ballan_core.enc')
    light_bundle = _load_freemium_light_bundle(search_dirs)
    light_text = str(light_bundle.get('prompt_body', '')).strip()
    if not light_text:
        default_lt_path = pkg_root / 'system_prompt_light.txt'
        light_text = "You are a cinematic prompt assistant. Convert the user's scene description into two plain-text blocks separated by \n\n:\n\nBLOCK 1\n[IMAGE]\nWrite a clean static image prompt for keyframe generation.\n\n[Shot 1]\nOpening camera movement and subject action.\n\n[Shot 2]\nMid-sequence action continuing seamlessly from Shot 1.\n\n[Shot 3]\nConcluding action of the scene.\n\n[Constraints]\nKeep subjects clearly visible in frame.\n\n[Overall Soundscape]\nAmbient sounds and foley.\n\n[Non-Diegetic Music]\nBackground score."
        try:
            default_lt_path.write_text(light_text + '\n', encoding='utf-8')
        except Exception:
            pass
    if target_shot_count >= 4 and '[Shot 4]' not in light_text and '[Constraints]' in light_text:
        extra_lt_shots = '\n\n'.join((
            f'[Shot {s_i}]\nContinuing seamlessly from Shot {s_i - 1}, execute the next phase of the prompted movement and expression across window {s_i} of {target_shot_count}.'
            for s_i in range(4, target_shot_count + 1)
        ))
        light_text = light_text.replace('[Constraints]', f'{extra_lt_shots}\n\n[Constraints]', 1)
    age_lt_str = 'species-auto' if use_auto_age_sys else f'{subject_1_age} ({age_difference})'
    light_runtime = f"\n\n[SCENE SETTINGS]\nDuration: {master_duration} (Cut 1: {cut_1}, Cut 2: {cut_2}) | Target Shots: {target_shot_count} ({shot_headers_str}) | Style: {style_target} | Framing: {camera_zoom} | Lighting: {lighting_ambient} | Subject Age: {age_lt_str} | Camera Motion: {camera_movement}\n{continuity_carryover_rule}\n{age_prof_sys['vlm_rule']}\n{rating_directive}\n{style_override_rule}\n{audio_directive}"
    print(f'[EZ-QWEN3-VL] 🔓 Freemium Community Edition ({rating_tier.upper()} | Age: {age_lt_str} | Audio: {aud_m} | Shots: {target_shot_count}) -> Loaded editable system_prompt_light.txt (multi-window continuation unlocked; upgrade to Pro license + allan_ballan_core.enc for full Allan Ballan Master Compiler).')
    return (light_text + light_runtime, light_text + light_runtime, 'FREEMIUM_COMMUNITY // system_prompt_light.txt')

def _vlm_quant_precision_rank(name: str) -> int:
    low = str(name or '').lower()
    if any(k in low for k in ('bf16', 'fp16', 'f16')):
        return 0
    if any(k in low for k in ('q8_0', 'q8_k', '-q8', '_q8')):
        return 1
    if any(k in low for k in ('q6_k', '-q6', '_q6')):
        return 2
    if any(k in low for k in ('q5_k', '-q5', '_q5')):
        return 3
    if any(k in low for k in ('q4_k', 'q4_0', '-q4', '_q4')):
        return 4
    return 5


def discover_dynamic_vlm_models():
    discovered = []
    try:
        for folder_key in ('LLM', 'text_encoders', 'clip', 'checkpoints'):
            if folder_key not in folder_paths.folder_names_and_paths:
                continue
            base_dirs = folder_paths.get_folder_paths(folder_key)
            hf_pkg_dirs = set()
            for b_dir in base_dirs:
                b_path = Path(b_dir)
                if not b_path.exists():
                    continue
                for cfg_file in b_path.rglob('config.json'):
                    if '.cache' in cfg_file.parts or cfg_file.parent.name.endswith('_ez_q8_safetensors_cache'):
                        continue
                    rel_pkg = str(cfg_file.parent.relative_to(b_path)).replace('/', '\\')
                    hf_pkg_dirs.add(rel_pkg)
                    discovered.append(rel_pkg)
                for gguf_file in b_path.rglob('*.gguf'):
                    if '.cache' in gguf_file.parts or 'mmproj' in gguf_file.name.lower():
                        continue
                    rel_gguf = str(gguf_file.relative_to(b_path)).replace('/', '\\')
                    discovered.append(rel_gguf)
            for fn in folder_paths.get_filename_list(folder_key):
                norm_fn = str(fn).replace('/', '\\')
                low_fn = norm_fn.lower()
                if '.cache' in norm_fn or 'mmproj' in low_fn or '_ez_q8_safetensors_cache' in low_fn:
                    continue
                if low_fn.endswith('.gguf'):
                    discovered.append(norm_fn)
                    continue
                if any((norm_fn.startswith(pkg + '\\') for pkg in hf_pkg_dirs)):
                    continue
                if low_fn.endswith(('.safetensors', '.bin', '.pt', '.pth')):
                    if any((k in low_fn for k in ('qwen', 'vl', 'instruct', 'llava', 'minicpm', 'gemma', 'heretic', 'abliterated', 'unredacted'))):
                        discovered.append(norm_fn)
    except Exception:
        pass
    hf_cache = Path(os.path.expanduser('~')) / '.cache' / 'huggingface' / 'hub'
    if hf_cache.exists():
        for d in sorted(hf_cache.glob('models--*')):
            clean_id = d.name.replace('models--', '', 1).replace('--', '/')
            if any((k in clean_id.lower() for k in ('qwen', 'vl', 'instruct'))):
                discovered.append(clean_id)
    seen = []
    for item in discovered:
        if item not in seen and item != 'LM_STUDIO_ACTIVE_MODEL':
            seen.append(item)
    # STRICT LOCAL-FIRST (v151): Local Safetensors/HF models & higher-precision GGUFs ALWAYS come first;
    # LM_STUDIO_ACTIVE_MODEL is strictly opt-in at the very bottom!
    local_sorted = sorted(
        seen,
        key=lambda x: (
            str(x).lower().endswith('.gguf'),
            not ('huihui' in str(x).lower() or 'abliterated' in str(x).lower() or 'uncensored' in str(x).lower()),
            _vlm_quant_precision_rank(x),
            str(x).lower(),
        ),
    )
    return local_sorted + ['LM_STUDIO_ACTIVE_MODEL']

def _tensor_to_pil_and_b64(reference_image, max_dim_limit: int = 392, encode_jpeg: bool = False):
    if reference_image is None or not isinstance(reference_image, torch.Tensor):
        return (None, '')
    try:
        import io
        import numpy as np
        from PIL import Image
        t = reference_image.detach().cpu()
        if t.ndim == 4:
            t = t[0]
        if float(t.max().item()) <= 0.0001:
            return (None, '')
        arr = (t.clamp(0.0, 1.0).numpy() * 255.0).round().astype(np.uint8)
        pil_img = Image.fromarray(arr, mode='RGB')
        max_dim = max(pil_img.size)
        eff_limit = max(224, int(max_dim_limit or 392))
        if max_dim > eff_limit:
            scale = float(eff_limit) / float(max_dim)
            new_w = max(56, int(round((pil_img.width * scale) / 28.0) * 28))
            new_h = max(56, int(round((pil_img.height * scale) / 28.0) * 28))
            res_ns = getattr(Image, 'Resampling', Image)
            resample_op = getattr(res_ns, 'BICUBIC', Image.BICUBIC) if eff_limit > 392 else getattr(res_ns, 'BILINEAR', Image.BILINEAR)
            pil_img = pil_img.resize((new_w, new_h), resample_op)
        buf = io.BytesIO()
        if encode_jpeg:
            try:
                pil_img.save(buf, format='JPEG', quality=88)
                mime_t = 'image/jpeg'
            except Exception:
                buf = io.BytesIO()
                pil_img.save(buf, format='PNG')
                mime_t = 'image/png'
        else:
            pil_img.save(buf, format='PNG')
            mime_t = 'image/png'
        b64_str = base64.b64encode(buf.getvalue()).decode('utf-8')
        return (pil_img, f'data:{mime_t};base64,{b64_str}')
    except Exception:
        return (None, '')


def _detect_reference_orc_species_and_skin(pil_img, user_scene_input: str = '') -> dict:
    info = {
        'is_orc': False,
        'is_crimson_orc': False,
        'is_green_orc': False,
        'has_visible_tusks': False,
        'has_non_human_pigment': False,
        'pigment_label': '',
        'trait_clause': '',
    }
    raw_u = str(user_scene_input or '').strip()
    morph_u = _extract_prompt_morphology_profile(raw_u)
    if pil_img is None or not morph_u['has_fantasy_anatomy']:
        return info
    try:
        import numpy as np
        arr = np.asarray(pil_img.convert('RGB'), dtype=np.float32) / 255.0
        (h, w, _) = arr.shape
        if h < 32 or w < 32:
            return info
        roi = arr[int(h * 0.10):int(h * 0.78), int(w * 0.22):int(w * 0.78)]
        (r, g, b) = (roi[:, :, 0], roi[:, :, 1], roi[:, :, 2])
        lum = 0.299 * r + 0.587 * g + 0.114 * b
        mid_m = (lum > 0.10) & (lum < 0.78)
        mid_cnt = float(max(1, mid_m.sum()))
        crim_m = mid_m & (r > 0.28) & ((r - g) > 0.20) & ((r / np.maximum(g, 0.04)) > 1.65) & (np.abs(g - b) < 0.12)
        green_m = mid_m & (g > 0.22) & ((g - r) > 0.065) & ((g - b) > 0.085)
        blue_m = mid_m & (b > 0.24) & ((b - r) > 0.095) & ((b - g) > 0.055)
        crim_ratio = float(crim_m.sum()) / mid_cnt
        green_ratio = float(green_m.sum()) / mid_cnt
        blue_ratio = float(blue_m.sum()) / mid_cnt
        pigment_lbl = 'deep crimson-red skin' if crim_ratio >= 0.14 else ('emerald-green skin' if green_ratio >= 0.14 else ('cobalt-blue skin' if blue_ratio >= 0.14 else ''))
        if pigment_lbl and morph_u['has_tusks']:
            subj_noun = 'orc character' if morph_u['has_orc'] else 'character'
            feat_lbl = morph_u['feat_desc'] or 'two sharp protruding white lower-jaw tusks'
            info.update({
                'is_orc': bool(morph_u['has_orc']),
                'is_crimson_orc': bool(crim_ratio >= 0.14),
                'is_green_orc': bool(green_ratio >= 0.14),
                'has_visible_tusks': bool(morph_u['has_tusks']),
                'has_non_human_pigment': True,
                'pigment_label': pigment_lbl,
                'trait_clause': f'{subj_noun} with {pigment_lbl} and {feat_lbl}',
            })
    except Exception:
        pass
    return info

def _is_explicit_lm_studio_model_selection(vlm_model_name: str) -> bool:
    low = str(vlm_model_name or '').strip().lower()
    return low == 'lm_studio_active_model' or low.startswith('lm-studio') or low.startswith('lm_studio')


def _resolve_local_vlm_path(vlm_model_name: str):
    if not vlm_model_name or _is_explicit_lm_studio_model_selection(vlm_model_name):
        return None
    norm_rel = str(vlm_model_name).replace('\\', '/')
    try:
        for folder_key in ('LLM', 'text_encoders', 'clip', 'checkpoints'):
            if folder_key not in folder_paths.folder_names_and_paths:
                continue
            for b_dir in folder_paths.get_folder_paths(folder_key):
                cand = Path(b_dir) / norm_rel
                if cand.exists():
                    return cand
    except Exception:
        pass
    hf_cache = Path(os.path.expanduser('~')) / '.cache' / 'huggingface' / 'hub'
    if '/' in norm_rel and hf_cache.exists():
        cache_dir = hf_cache / ('models--' + norm_rel.replace('/', '--')) / 'snapshots'
        if cache_dir.exists():
            snaps = sorted([d for d in cache_dir.iterdir() if d.is_dir()], key=lambda x: x.stat().st_mtime, reverse=True)
            if snaps:
                return snaps[0]
    direct = Path(vlm_model_name)
    return direct if direct.exists() else None

def _free_cuda_tensor_storage(obj):
    if isinstance(obj, torch.Tensor):
        try:
            if obj.is_cuda:
                obj.detach().untyped_storage().resize_(0)
        except Exception:
            pass
    elif isinstance(obj, dict):
        for v in list(obj.values()):
            _free_cuda_tensor_storage(v)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            _free_cuda_tensor_storage(v)

def _find_companion_mmproj_gguf(gguf_path: Path):
    search_roots = [gguf_path.parent]
    if gguf_path.parent.parent != gguf_path.parent:
        search_roots.append(gguf_path.parent.parent)
    _SIZE_TOKS = {'2b', '3b', '4b', '7b', '8b', '9b', '12b', '14b', '24b', '27b', '30b', '32b', '34b', '70b', '72b'}
    _FAM_TOKS = {'qwen3', 'qwen2', 'qwen2.5', 'qwen25', 'gemma', 'gemma3', 'mistral', 'pixtral', 'internvl', 'minicpm', 'llama', 'llava'}
    _EXTRA_TOKS = {'vl', 'a3b', 'moe'}
    def _extract_tok_sets(text_s: str):
        raw_t = [t for t in re.split(r'[-_.\s/\\]+', str(text_s or '').lower()) if t]
        sizes = {t for t in raw_t if t in _SIZE_TOKS}
        fams = set()
        for t in raw_t:
            if t in _FAM_TOKS:
                fams.add('qwen2.5' if t == 'qwen25' else ('gemma3' if t == 'gemma' and 'gemma3' in raw_t else t))
        extras = {t for t in raw_t if t in _EXTRA_TOKS}
        return (sizes, fams, extras, set(raw_t))
    m_sizes, m_fams, m_extras, m_all = _extract_tok_sets(f'{gguf_path.parent.name} {gguf_path.stem}')
    candidates = []
    seen_paths = set()
    rejected_notes = []
    for s_root in search_roots:
        if not s_root.exists():
            continue
        for p in s_root.rglob('*mmproj*.gguf'):
            if not p.is_file():
                continue
            rp = str(p.resolve())
            if rp in seen_paths:
                continue
            seen_paths.add(rp)
            c_scope = p.name if p.parent == gguf_path.parent else f'{p.parent.name} {p.name}'
            c_sizes, c_fams, c_extras, c_all = _extract_tok_sets(c_scope)
            # NEVER attach an mmproj from a conflicting parameter size (e.g. 8B mmproj onto a 30B GGUF!)
            if m_sizes and c_sizes and m_sizes.isdisjoint(c_sizes):
                rejected_notes.append(f'{p.name} (size {sorted(c_sizes)} != {sorted(m_sizes)})')
                continue
            # NEVER attach an mmproj from a conflicting model family (e.g. gemma3 mmproj onto qwen3!)
            if m_fams and c_fams and m_fams.isdisjoint(c_fams):
                rejected_notes.append(f'{p.name} (family {sorted(c_fams)} != {sorted(m_fams)})')
                continue
            # Generic nameless mmproj (e.g. mmproj-F16.gguf) is only valid in the exact same dedicated model folder
            is_generic_mmproj = (not c_sizes) and (not c_fams)
            if is_generic_mmproj and p.parent != gguf_path.parent:
                continue
            # In a shared flat GGUF folder (containing multiple model sizes), require size/stem match if model has explicit size
            same_dir = (p.parent == gguf_path.parent)
            size_score = 12 if (m_sizes and c_sizes and not m_sizes.isdisjoint(c_sizes)) else 0
            fam_score = 6 if (m_fams and c_fams and not m_fams.isdisjoint(c_fams)) else 0
            extra_score = 3 * len(m_extras & c_extras)
            stem_overlap = len((m_all & c_all) - {'gguf', 'f16', 'bf16', 'q8', '0', 'mmproj', 'instruct', 'abliterated'})
            same_dir_bonus = 4 if same_dir else 0
            score = size_score + fam_score + extra_score + stem_overlap + same_dir_bonus
            candidates.append((score, p.stat().st_size, p))
    if not candidates:
        if rejected_notes:
            print(f'[EZ-QWEN3-VL] ⚠️ Hittade ingen kompatibel mmproj för {gguf_path.name} — ignorerade inkompatibla: {", ".join(rejected_notes[:4])}')
        return None
    candidates.sort(key=lambda x: (x[0], x[1]), reverse=True)
    return candidates[0][2]

def _compute_dynamic_vlm_token_budget(duration_or_str) -> dict:
    if isinstance(duration_or_str, (int, float)):
        dur_sec = float(duration_or_str)
    else:
        m_d = re.search(r'(\d+(?:\.\d+)?)', str(duration_or_str or '20-second'))
        dur_sec = float(m_d.group(1)) if m_d else 20.0
    dur_sec = max(5.0, min(360.0, dur_sec))
    target_shots = max(3, min(72, int(math.ceil(dur_sec / 5.0)))) if dur_sec >= 20.0 else 3
    min_words = max(180, 90 + target_shots * 32)
    max_words = max(380, 160 + target_shots * 58)
    per_shot_words = max(38, min(68, int(round((min_words + max_words) * 0.42 / float(max(1, target_shots))))))
    transformers_max_new_tokens = min(6144, max(1240, 520 + target_shots * 175))
    gguf_max_tokens = min(6144, max(1320, 560 + target_shots * 180))
    lm_studio_max_tokens = min(8192, max(1450, 620 + target_shots * 190))
    gguf_n_ctx = 4096 if target_shots <= 8 else (8192 if target_shots <= 28 else 12288)
    http_timeout_sec = max(240, min(600, 180 + target_shots * 15))
    return {
        'duration_sec': dur_sec,
        'target_shots': target_shots,
        'min_words': min_words,
        'max_words': max_words,
        'per_shot_words': per_shot_words,
        'transformers_max_new_tokens': transformers_max_new_tokens,
        'gguf_max_tokens': gguf_max_tokens,
        'lm_studio_max_tokens': lm_studio_max_tokens,
        'gguf_n_ctx': gguf_n_ctx,
        'http_timeout_sec': http_timeout_sec,
    }


_LOWERED_POSTURE_TRANSITION_PAT = re.compile(
    r'(?i)\b(?:'
    r'sits?\s+down|seated\s+(?:on|near|upon)|lies?\s+down|lays?\s+down|lying\s+(?:down|horizontally|flat|back|on\s+(?:her|his|their)\s+(?:back|side|stomach))|'
    r'kneels?(?:\s+down|\s+low)?|drops?\s+(?:down\s+)?(?:to|onto)\s+(?:her\s+|his\s+|their\s+|the\s+)?(?:knees|hands\s+and\s+knees|all\s+fours)|'
    r'(?:onto|on)\s+(?:her\s+|his\s+|their\s+)?(?:hands\s+and\s+knees|all\s+fours)|crouches?(?:\s+down|\s+low)?|squats?(?:\s+down|\s+low)?|'
    r'reclines?(?:\s+back)?|lowers?\s+(?:her|his|their|the)\s+(?:body|hips|torso|knees|hands)\s+(?:to|toward|onto)|'
    r'sätter\s+sig|lägger\s+sig|går\s+ner\s+på\s+(?:knä|alla\s+fyra)|på\s+alla\s+fyra|hukar\s+sig|lutar\s+sig\s+bakåt'
    r')\b'
)
_UPRIGHT_RECOVERY_PAT = re.compile(
    r'(?i)\b(?:stands?\s+(?:back\s+)?up|rises?\s+(?:back\s+)?(?:up|to\s+(?:her|his|their)\s+feet)|gets?\s+(?:back\s+)?up\s+to\s+stand|reser\s+sig(?:\s+upp)?|ställer\s+sig\s+upp)\b'
)
_STANDING_FOOT_REVERSION_PAT = re.compile(
    r'(?i)\b(?:'
    r'shifts?\s+(?:her\s+|his\s+|their\s+)?weight\s+(?:smoothly\s+|gently\s+|naturally\s+|slowly\s+|subtly\s+)?(?:to|onto|between|from)\s+(?:her\s+|his\s+|their\s+|the\s+)?(?:left\s+|right\s+|one\s+|other\s+)?foot(?:\s+to\s+(?:her\s+|his\s+|their\s+|the\s+)?(?:left\s+|right\s+|other\s+)?foot)?|'
    r'(?:remains?|stays?)\s+standing(?:\s+tall|\s+upright|\s+in\s+place)?|'
    r'stands?\s+tall(?:\s+and\s+upright)?|'
    r'with\s+(?:both\s+)?feet\s+planted(?:\s+firmly)?(?:\s+standing)?'
    r')\b'
)


def _normalize_nested_subject_tags(text_in: str) -> str:
    s = str(text_in or '')
    if not s or '<' not in s:
        return s
    for _ in range(4):
        prev = s
        s = re.sub(
            r'(?i)<+\s*<\s*(main[_\s-]*subject|character|char|karakt(?:ä|a)r|subject)\s*(\d+)\s*>(?:\s*\d+)*\s*>+',
            lambda m: f"<Main_Subject {m.group(2)}>" if str(m.group(1) or '').lower().startswith(('main', 'char', 'karakt')) else f"<Subject {m.group(2)}>",
            s,
        )
        s = re.sub(
            r'(?i)<+\s*(main[_\s-]*subject|character|char|karakt(?:ä|a)r|subject)\s*(\d+)\s*>(?:\s*\d+\s*>+)+',
            lambda m: f"<Main_Subject {m.group(2)}>" if str(m.group(1) or '').lower().startswith(('main', 'char', 'karakt')) else f"<Subject {m.group(2)}>",
            s,
        )
        s = re.sub(r'(?i)<+\s*(?:character|char|karakt(?:ä|a)r)\s*(\d+)\s*>+', r'<Main_Subject \1>', s)
        s = re.sub(r'(?i)<+\s*(?:the\s+)?protagonist\s*(\d+)\s*>+', r'<Subject \1>', s)
        s = re.sub(r'(?i)<{2,}\s*((?:Main[_\s-]*)?Subject\s*\d+)\s*>{2,}', r'<\1>', s)
        if s == prev:
            break
    return s


def _replace_character_tags_for_diffusion(text_in: str) -> str:
    """Replaces raw <Character N>/<Subject N>/<Main_Subject N> tokens with natural English phrasing so CLIP/T5/Qwen diffusion encoders never see literal XML tags."""
    s = str(text_in or '')
    if not s or '<' not in s:
        return s
    # Parenthetical tags like "(<Character 1>)" or "(<Main_Subject 1>)" -> remove cleanly
    s = re.sub(r'(?i)\(\s*<\s*(?:main[_\s-]*subject|character|char|karakt(?:ä|a)r|subject|extra)\s*\d*\s*>\s*\)', '', s)
    # Possessive form: "<Character 1>'s" -> "the primary character's" / "the second character's"
    def _poss_repl(m):
        idx = int(m.group(1) or 1)
        if idx == 1:
            return "the primary character's"
        if idx == 2:
            return "the second character's"
        return f"character {idx}'s"
    s = re.sub(r"(?i)<\s*(?:main[_\s-]*subject|character|char|karakt(?:ä|a)r|subject)\s*(\d+)\s*>\s*['’]s\b", _poss_repl, s)
    # Appositive right after a noun/comma like "a young woman, <Character 1>," -> drop redundant tag
    s = re.sub(r'(?i),\s*<\s*(?:main[_\s-]*subject|character|char|karakt(?:ä|a)r|subject|extra)\s*\d*\s*>\s*(?=,|\.)', '', s)
    # Tag followed by a colon/description like "<Character 1>: a young woman" -> drop tag prefix
    s = re.sub(r'(?i)<\s*(?:main[_\s-]*subject|character|char|karakt(?:ä|a)r|subject|extra)\s*\d*\s*>\s*:\s*', '', s)
    # Remaining inline grammatical subject positions -> natural noun phrase
    def _inline_repl(m):
        idx_s = str(m.group(1) or '').strip()
        if not idx_s:
            return 'the character'
        idx = int(idx_s)
        if idx == 1:
            return 'the primary character'
        if idx == 2:
            return 'the second character'
        return f'character {idx}'
    s = re.sub(r'(?i)<\s*(?:main[_\s-]*subject|character|char|karakt(?:ä|a)r|subject)\s*(\d*)\s*>', _inline_repl, s)
    s = re.sub(r'(?i)<\s*(?:picture|extra|the\s+protagonist)\s*\d*\s*>\s*[:,;\-]?\s*', '', s)
    s = re.sub(r'\s+([,.;:!?])', r'\1', s)
    return re.sub(r'\s{2,}', ' ', s).strip()


def _strip_leaked_reference_slot_meta_labels(text_in: str) -> str:
    """
    Scrubs leaked VLM prompt-directive meta-labels (e.g. 'from Reference Slot #3',
    'from Reference Slot #4', 'in Image #2') so Krea 2 and MiniMax-H3 text encoders
    never receive meaningless slot-index tokens or ambiguous image-order references.
    """
    s = str(text_in or '')
    if not s:
        return ''
    s = re.sub(
        r"(?i)\b(?:Reference\s+(?:Motion\s+Video\s+|Video\s+)?Slot|Reference\s+Image|Image)\s*#?\d+\s*['’]s\b",
        'the reference',
        s,
    )
    s = re.sub(
        r'(?i)\s*,?\s*\b(?:from|in|of|per|shown\s+in|visible\s+in|inside)\s+(?:Reference\s+(?:Motion\s+Video\s+|Video\s+)?Slot|Reference\s+Image|Image)\s*#?\d+\b',
        '',
        s,
    )
    s = re.sub(
        r'(?i)\b(?:Reference\s+(?:Motion\s+Video\s+|Video\s+)?Slot|Reference\s+Image)\s*#?\d+\b',
        'the reference',
        s,
    )
    s = re.sub(r'\s+([,.;:!?])', r'\1', s)
    return re.sub(r'\s{2,}', ' ', s).strip()


def _sanitize_krea2_prose_and_runaway_clauses(text_in: str, is_block1_image: bool = False) -> str:
    s = _strip_leaked_reference_slot_meta_labels(_normalize_nested_subject_tags(str(text_in or '').strip()))
    if not s:
        return ''
    if is_block1_image:
        s = _replace_character_tags_for_diffusion(s)
        s = re.sub(r'\(([^():\n]+):\s*\d+(?:\.\d+)?\)', r'\1', s)
        s = re.sub(r'(?i)\b(?:score_\d+(?:_up)?|source_pony|source_anime|rating_explicit|rating_questionable|rating_safe|[1-6](?:girl|boy)s?|solo_focus)\b\s*,?\s*', '', s)
        s = re.sub(r'\b([a-zA-Z]{2,})_([a-zA-Z]{2,})(?:_([a-zA-Z]{2,}))?\b', lambda m: ' '.join(g for g in m.groups() if g), s)
    sents = re.split(r'(?<=[.!?])\s+', s)
    clean_sents = []
    for sent in sents:
        st = sent.strip()
        if not st:
            continue
        if len(st) > 950:
            clauses = [c.strip() for c in st.split(',') if c.strip()]
            dedup_c = []
            seen_c = set()
            for cl in clauses:
                cl_k = re.sub(r'\W+', '', cl.lower())[:36]
                if cl_k and cl_k in seen_c:
                    continue
                if cl_k:
                    seen_c.add(cl_k)
                dedup_c.append(cl)
            st = ', '.join(dedup_c)
            if len(st) > 1400 and ',' in st[:1400]:
                st = st[:1400].rsplit(',', 1)[0].rstrip(',;:') + '.'
        st = re.sub(r'(?i)\s+(?:with\s+a\s+visible|with\s+a|with\s+an|and\s+a|and\s+her|while\s+her)\s*\.$', '.', st)
        clean_sents.append(st)
    return re.sub(r'\s{2,}', ' ', ' '.join(clean_sents)).strip()


_LLM_CONSTRAINTS_DESTRUCTIVE_3D_NEG_PAT = re.compile(
    r'(?i)^no\s+3d\s+(?:facial\s+expressions?|body\s+movement|animation|audio\s+cues?|music\s+cues?|sound\s+effects?|clothing\s+deformation|physics|environment\s+changes?|lighting\s+changes?|color\s+grading|texture\s+mapping|material\s+rendering|motion\s+blur)\b'
)
_LLM_ANIME_SELF_CONTRADICT_NEG_PAT = re.compile(
    r'(?i)^no\s+(?:flat\s+2d|2d\s+japanese|cel[-\s]?shaded|anime|cartoon)\b'
)
_LLM_REALISM_SELF_CONTRADICT_NEG_PAT = re.compile(
    r'(?i)^no\s+(?:photorealistic|live[-\s]?action|realistic\s+film)\b'
)
_LLM_RUNAWAY_NGRAM_LOOP_PAT = re.compile(
    r'(?i)\b((?:[A-Za-z0-9]+(?:[\'\-][A-Za-z0-9]+)?)(?:\s+[A-Za-z0-9]+(?:[\'\-][A-Za-z0-9]+)?){1,6})(?:[\s,;.]+\1){2,}\b'
)


def _deduplicate_llm_repetition_loops(
    text_in: str,
    is_constraints: bool = False,
    style_target: str = '',
) -> str:
    """Non-destructively break degenerate LLM repetition loops and runaway [Constraints] spam.

    Guarantees:
    - Normal unique prose sentences across Block 1, Visual Anchor, and [Shot 1..N] pass through untouched.
    - Exact duplicate sentences (e.g. 'No 3D camera crane.' x80) and 3x+ back-to-back phrase loops are collapsed to 1x.
    - In [Constraints] only, caps runaway same-stem negative enumerations (e.g. 25x 'No 3D ...') to 3 items and drops
      self-contradictory style negations (e.g. 'No flat 2D Japanese cel-shaded anime keyframe.' when style is anime).
    """
    s = str(text_in or '').strip()
    if not s:
        return ''
    s = _LLM_RUNAWAY_NGRAM_LOOP_PAT.sub(r'\1', s)
    raw_sents = re.split(r'(?<=[.!?])\s+', s)
    style_low = str(style_target or '').strip().lower()
    seen_norm = set()
    neg_stem_counts = {}
    kept = []
    for sent in raw_sents:
        st = sent.strip()
        if not st:
            continue
        norm_key = re.sub(r'[^a-z0-9]+', ' ', st.lower()).strip()
        if not norm_key:
            continue
        if norm_key in seen_norm:
            continue
        if is_constraints:
            if style_low in ('anime', 'cartoonish') and _LLM_ANIME_SELF_CONTRADICT_NEG_PAT.search(st):
                continue
            if style_low in ('realism', 'photorealistic', 'cinematic') and _LLM_REALISM_SELF_CONTRADICT_NEG_PAT.search(st):
                continue
            if _LLM_CONSTRAINTS_DESTRUCTIVE_3D_NEG_PAT.search(st):
                continue
            m_neg = re.match(r'(?i)^(no\s+[a-z0-9]+)\b', st)
            if m_neg:
                stem = re.sub(r'\s+', ' ', m_neg.group(1).lower()).strip()
                cnt = neg_stem_counts.get(stem, 0)
                if cnt >= 3:
                    continue
                neg_stem_counts[stem] = cnt + 1
        seen_norm.add(norm_key)
        kept.append(st)
    out = re.sub(r'\s{2,}', ' ', ' '.join(kept)).strip()
    if out and out[-1] not in '.!?' and s[-1] in '.!?':
        out = out.rstrip(',;:- ') + '.'
    return out


_DYNAMIC_WILDCARD_INNER_PAT = re.compile(r'\{([^{}]*\|[^{}]*)\}')
_DYNAMIC_WILDCARD_MULTI_PAT = re.compile(r'^\s*(\d+)(?:\s*-\s*(\d+))?\$\$(?:([^$|]+)\$\$)?(.*)$', re.DOTALL)
_DYNAMIC_WILDCARD_WEIGHT_PAT = re.compile(r'^\s*(\d+(?:\.\d+)?)\s*::\s*(.*)$', re.DOTALL)


def _resolve_dynamic_prompt_wildcards(text_in: str, rng_or_seed=None) -> tuple:
    """Resolve ComfyUI-style dynamic prompt choice groups ({a|b|c}) deterministically before Qwen3-VL / allan_ballan.

    Supports:
    - Simple choices: {extending from the side|hanging by its cord from the ceiling} {large|huge|veiny} {pale beige|black|red}
    - Nested choices: {red|{dark|light} blue|black}
    - Empty optional choices: {|wet|glossy}
    - Weighted choices: {3::red|1::black}
    - Multi-pick choices: {2$$large|huge|veiny} or {1-2$$ and $$red|black|white}

    Non-destructive guarantee:
    - Prompts without '{...|...}' pass through 100% unchanged with count=0.
    - Single-token literal braces '{foo}' (no '|') are never touched.
    """
    s = str(text_in or '')
    if ('{' not in s) or ('|' not in s) or ('}' not in s):
        return (s, 0)
    if isinstance(rng_or_seed, random.Random):
        rng = rng_or_seed
    else:
        seed_int = int(rng_or_seed or 42)
        rng = random.Random(seed_int ^ 0x5A17D7A1)
    resolved_count = 0

    def _pick_weighted_unique(pool: list, k_pick: int) -> list:
        avail = list(pool)
        chosen = []
        for _ in range(min(k_pick, len(avail))):
            tot_w = sum(w for (w, _) in avail)
            if tot_w <= 0.0:
                idx = rng.randrange(len(avail))
            else:
                r_val = rng.random() * tot_w
                acc = 0.0
                idx = len(avail) - 1
                for j, (w_j, _) in enumerate(avail):
                    acc += w_j
                    if r_val <= acc:
                        idx = j
                        break
            chosen.append(avail.pop(idx)[1])
        return chosen

    def _replace_match(m_obj):
        nonlocal resolved_count
        body = m_obj.group(1)
        m_multi = _DYNAMIC_WILDCARD_MULTI_PAT.match(body)
        if m_multi:
            lo_k = int(m_multi.group(1))
            hi_k = int(m_multi.group(2)) if m_multi.group(2) is not None else lo_k
            sep_str = m_multi.group(3) if m_multi.group(3) is not None else ', '
            opts_raw = m_multi.group(4).split('|')
        else:
            lo_k = 1
            hi_k = 1
            sep_str = ', '
            opts_raw = body.split('|')
        pool = []
        for raw_o in opts_raw:
            m_w = _DYNAMIC_WILDCARD_WEIGHT_PAT.match(raw_o)
            if m_w:
                w_val = max(0.0, float(m_w.group(1)))
                txt_val = m_w.group(2).strip()
            else:
                w_val = 1.0
                txt_val = raw_o.strip()
            pool.append((w_val, txt_val))
        if not pool:
            return ''
        resolved_count += 1
        k_min = max(0, min(lo_k, hi_k))
        k_max = max(0, max(lo_k, hi_k))
        k_pick = rng.randint(k_min, k_max) if k_max > k_min else k_min
        if k_pick <= 0:
            return ''
        picked = _pick_weighted_unique(pool, k_pick)
        if k_pick == 1:
            return picked[0]
        return sep_str.join(p for p in picked if p)

    out = s
    for _ in range(32):
        if ('{' not in out) or ('|' not in out) or ('}' not in out):
            break
        nxt, n_sub = _DYNAMIC_WILDCARD_INNER_PAT.subn(_replace_match, out)
        out = nxt
        if n_sub == 0:
            break
    if resolved_count > 0:
        out = re.sub(r'[ \t]{2,}', ' ', out)
        out = re.sub(r'[ \t]+([.,;!?])', r'\1', out)
        out = out.strip()
    return (out, resolved_count)


_SLOT5_APPEARANCE_LEAK_PAT = re.compile(
    r'(?i)(?:'
    r'(?:,?\s*(?:with\s+)?(?:her|his|their)\s+hair\s+(?:tied|pulled|pinned|gathered|styled|swept)\s+(?:up\s+)?in(?:to)?\s+(?:a\s+)?(?:loose\s+|messy\s+|high\s+|low\s+|neat\s+|tight\s+)?(?:bun|ponytail|updo|topknot|pigtails))|'
    r'(?:,?\s*(?:with\s+)?(?:her|his|their)\s+(?:(?:black|white|red|blue|green|pink|grey|gray|dark|sheer|lace|cotton|denim|sleeveless|cropped|fitted|tight)\s+){1,3}(?:sleeveless\s+top|tank\s+top|crop[-\s]?top|t[-\s]?shirt|top|blouse|bra|shorts|skirt|jeans|pants|leggings)(?:\s+and\s+(?:(?:black|white|dark|denim|lace|fitted|tight)\s+)?(?:shorts|skirt|jeans|pants|leggings))?\s+visible)|'
    r'(?:\b(?:with|and|wearing|sporting)\s+)?\b(?:'
    r'(?:long|short|straight|wavy|curly|shoulder[-\s]?length|waist[-\s]?length|sleek|messy|braided|dyed)\s+'
    r'(?:brown|brunette|blonde?|golden|black|dark|ginger|red|auburn|copper|silver|white|pink|blue|purple)\s+hair|'
    r'(?:brown|brunette|blonde?|black|ginger|red|auburn|copper|pink|blue)\s+(?:hair|bangs|fringe|ponytail|pigtails|curls|locks)|'
    r'(?:a\s+|an\s+|the\s+|her\s+|his\s+)?(?:(?:red|blue|green|yellow|white|black|pink|purple|grey|gray|brown|beige|plaid|striped|floral|denim|leather|cotton|lace|silk|satin|sheer)\s+){0,2}'
    r'(?:eyeglasses|spectacles|sunglasses)|'
    r'(?:black\s+|sheer\s+|floral\s+)?(?:lace\s+)?fingerless\s+(?:lace\s+)?gloves|'
    r'(?:black\s+|sheer\s+)lace\s+gloves|'
    r'(?:silver\s+|diamond\s+|rhinestone\s+)chain\s+necklace'
    r')|'
    r'\b(?:wearing|dressed\s+in|clad\s+in|sporting|in\s+(?:a|an))\s+(?:a\s+|an\s+|the\s+|her\s+|his\s+)?'
    r'(?:(?:red|blue|green|yellow|white|black|pink|purple|grey|gray|brown|beige|plaid|striped|floral|denim|leather|cotton|lace|silk|satin|sheer|tight|fitted|keyhole|cutout|chest-cutout)\s+){0,3}'
    r'(?:graphic\s+tee|t[-\s]?shirt|crop[-\s]?top|keyhole\s+top|cutout\s+top|tank\s+top|hoodie|sweatshirt|sweater|cardigan|blouse|blue\s+jeans|denim\s+jeans|jeans|denim\s+shorts|pleated\s+skirt|leggings|stockings|tights|lingerie|bikini|swimsuit|bodysuit|jumpsuit|romper|corset|bra|panties|underwear|sundress|minidress|dress|gown|robe|skirt|shorts|pants|trousers|jacket|blazer|coat|suit|uniform|costume)|'
    r'\b(?:with|having)\s+(?:blue|green|brown|hazel|amber|grey|gray|dark|bright|piercing)\s+eyes(?:\s+and\s+(?:a\s+|an\s+|the\s+|her\s+|his\s+)?(?:(?:red|blue|green|yellow|white|black|pink|purple|grey|gray|brown|beige|plaid|striped|floral|denim|leather|cotton|lace|silk|satin|sheer|tight|fitted)\s+){0,2}(?:denim\s+shorts|blue\s+jeans|shorts|jeans|skirt|dress|sundress|hoodie|jacket|sweater|blouse|t[-\s]?shirt|crop[-\s]?top|tank\s+top|leggings|bikini|lingerie|corset|bra|panties))?|'
    r'(?:(?:in\s+front\s+of|against|inside)\s+(?:a\s+|an\s+|the\s+)?)?\b'
    r'(?:wooden\s+door|wood[-\s]?paneled\s+door|bedroom\s+wall|bedroom\s+door|white\s+wall|beige\s+wall|drywall|ceiling\s+fan|window\s+blinds|curtains\s+in\s+the\s+background)'
    r')\b'
)
_SLOT5_SECOND_ACTOR_NOUN_PAT = re.compile(
    r'(?i)'
    r'(?<![<\w])\b(?:main[_\s-]*)?subject\s*2(?:\'s)?\b(?!\s*>)'
    r'|(?<![<\w])\b(?:the\s+|a\s+|an\s+|her\s+|his\s+|their\s+)?(?:second|other|another)\s+(?:young\s+|adult\s+|mature\s+)?(?:brunette\s+|blonde?\s+|redhead(?:ed)?\s+|dark[-\s]?haired\s+)?(?:woman|girl|female|lady|man|guy|male|gentleman|person|actor|performer|dancer|figure|subject(?!\s*\d))(?:\'s)?\b(?!\s*\d*\s*>)'
    r'|(?<![<\w])\b(?:the\s+)?(?:young\s+|adult\s+)?(?:brunette\s+|blonde?\s+|redhead(?:ed)?\s+)?(?:woman|girl|female|lady|man|guy|male|person|figure|actor)\s+(?:on\s+the\s+right|in\s+the\s+foreground|in\s+front|below|underneath|B|2)(?:\'s)?\b(?!\s*\d*\s*>)'
    r'|(?<![<\w])\b(?:her|his|their|the)\s+(?:partner|lover|girlfriend|boyfriend|companion)(?:\'s)?\b'
)
_SLOT5_ACTOR_NOUN_PAT = re.compile(
    r'(?i)(?<![<\w])\b(?:the\s+|a\s+|an\s+)?(?:first\s+|primary\s+)?(?:young\s+|adult\s+|teenage\s+|mature\s+)?(?:seated\s+|sitting\s+|lying\s+|reclining\s+|kneeling\s+|crouching\s+|standing\s+)?(?:brunette\s+|blonde?\s+|redhead(?:ed)?\s+|red[-\s]?haired\s+|dark[-\s]?haired\s+|black[-\s]?haired\s+|brown[-\s]?haired\s+|light[-\s]?haired\s+|fair[-\s]?haired\s+|ginger[-\s]?haired\s+)?(?:woman|girl|female|lady|man|guy|male|gentleman|person|actor|performer|dancer|speaker|presenter|subject(?!\s*[2-9])(?!\s*\d+\s*>)|figure|brunette|blonde|redhead)(?:\s+(?:on\s+the\s+left|A|1))?\b(?!\s*\d*\s*>)'
)
_EZ13_DIR_BOUNDARY = (
    r'(?=\n\n|\Z|'
    r'(?:Use\s+Reference\s+(?:Motion\s+)?Video\s+Slot\s+#5|Use\s+Reference\s+Slot\s+#\d+|'
    r'Preserve\s+the\s+primary\s+protagonist|SINGLE\s+SUBJECT\s+IDENTITY\s+AUTHORITY:|'
    r'MANDATORY\s+SLOT\s+#4\s+BACKGROUND\s*&\s*ENVIRONMENT\s+AUTHORITY|'
    r'Include\s+the\s+second\s+main\s+protagonist|Dress\s+the\s+character\s+seamlessly|'
    r'Place\s+the\s+character\s+seamlessly|\[SUNO\s+LYRICS\s+MUSIC-VIDEO\s+STORYBOARD\]:))'
)
_EZ13_BOILERPLATE_DIRECTIVE_PAT = re.compile(
    r'(?is)(?:'
    rf'Use\s+Reference\s+Motion\s+Video\s+Slot\s+#5\s+strictly\s+as\s+a\s+KINETIC\s+ACTION\b.*?{_EZ13_DIR_BOUNDARY}'
    rf'|Use\s+Reference\s+Video\s+Slot\s+#5\b.*?{_EZ13_DIR_BOUNDARY}'
    rf'|Use\s+Reference\s+Slot\s+#\d+\b.*?{_EZ13_DIR_BOUNDARY}'
    rf'|Preserve\s+the\s+primary\s+protagonist\s*\(<Main_Subject\s*1>\).*?Reference\s+Slot\s+#1\.?'
    rf'|SINGLE\s+SUBJECT\s+IDENTITY\s+AUTHORITY:.*?{_EZ13_DIR_BOUNDARY}'
    rf'|MANDATORY\s+SLOT\s+#4\s+BACKGROUND\s*&\s*ENVIRONMENT\s+AUTHORITY\b.*?{_EZ13_DIR_BOUNDARY}'
    rf'|Include\s+the\s+second\s+main\s+protagonist\s*\(<Main_Subject\s*2>\).*?Reference\s+Slot\s+#2.*?{_EZ13_DIR_BOUNDARY}'
    rf'|Dress\s+the\s+character\s+seamlessly\s+in\s+the\s+exact\s+armor/clothing\s+design.*?Reference\s+Slot\s+#3\.?'
    rf'|Place\s+the\s+character\s+seamlessly\s+inside\s+the\s+exact\s+environment.*?Reference\s+Slot\s+#4\.?'
    r'|\[SUNO\s+LYRICS\s+MUSIC-VIDEO\s+STORYBOARD\]:.*?(?=\Z)'
    r')'
)


def _strip_vlm_think_blocks(raw_txt: str) -> str:
    s = str(raw_txt or '')
    if not s:
        return ''
    s = re.sub(r'(?is)<think>.*?</think>', '', s)
    # Also strip unclosed/truncated <think>... blocks if a Thinking VLM hit max_tokens mid-thought
    s = re.sub(r'(?is)<think>[\s\S]*$', '', s)
    return s.strip()


def _normalize_pass_a_section_newlines(raw_txt: str) -> str:
    s = _strip_vlm_think_blocks(raw_txt)
    if not s:
        return ''
    s = re.sub(
        r'(?i)(?<!\n)\s*(\[\s*(?:Actor[_\s-]*Visual[_\s-]*Key|Initial(?:[_\s-]*Body)?[_\s-]*Geometry|(?:Window|Shot|Beat|Segment|Action)\s*\d+)[^\]]*\])',
        r'\n\1',
        s,
    )
    return s.strip()


def _pass_a_has_usable_window_events(raw_txt: str) -> bool:
    clean = _normalize_pass_a_section_newlines(raw_txt).replace('**', '').replace('`', '').strip()
    if len(clean) < 24 or _is_vlm_safety_refusal(clean):
        return False
    has_win = bool(
        re.search(
            r'(?im)^\s*(?:(?:\d+[\.\)]\s*)?[\-\*#]*\s*\[\s*(?:Window|Shot|Beat|Segment|Action)\s*\d+[^\]]*\]|(?:\d+[\.\)]\s*)?[\-\*#]*\s*(?:Window|Shot|Beat|Segment|Action)\s*\d+\s*(?:\([^)]*\))?\s*[:\-\)])',
            clean,
        )
    )
    if has_win:
        return True
    non_empty_lines = [ln.strip() for ln in clean.splitlines() if len(ln.strip()) >= 20 and not ln.strip().lower().startswith(('note:', 'sure,', 'here is', 'okay,'))]
    return len(non_empty_lines) >= 2


def _extract_clean_user_action_hint(raw_user_scene: str) -> str:
    txt = str(raw_user_scene or '').strip()
    if not txt:
        return ''
    txt = _EZ13_BOILERPLATE_DIRECTIVE_PAT.sub(' ', txt)
    txt = re.sub(r'\s{2,}', ' ', txt).strip(' \n\t;:-')
    return txt


_VLM_SAFETY_REFUSAL_PAT = re.compile(
    r'(?i)\b(?:'
    r'i\s+(?:cannot|can\'t|am\s+unable\s+to|am\s+not\s+able\s+to|must\s+decline\s+to|refuse\s+to)\s+(?:assist|help|fulfill|comply|describe|generate|process|provide|transcribe|analyze|create|depict)'
    r'|i\'?m\s+sorry,?\s+(?:but\s+)?i\s+(?:cannot|can\'t|am\s+unable)'
    r'|sorry,?\s+(?:but\s+)?i\s+(?:cannot|can\'t)\s+(?:assist|describe|fulfill|generate|process|analyze|provide)'
    r'|cannot\s+(?:describe|transcribe|analyze|generate|process|assist\s+with)\s+(?:this|these|the)\s+(?:explicit|sexual|nsfw|adult|intimate|inappropriate|graphic)'
    r'|explicit\s+sexual\s+(?:content|activity|acts?|imagery|material)'
    r'|sexually\s+explicit\s+(?:content|material|imagery|acts?)'
    r'|against\s+my\s+(?:safety|ethical|content|usage)\s+(?:guidelines|policies|rules|principles)'
    r'|violates?\s+(?:safety|content|usage)\s+(?:guidelines|policies)'
    r'|as\s+an\s+ai(?:\s+language)?\s+model,?\s+i\s+(?:cannot|can\'t)'
    r'|content\s+is\s+(?:inappropriate|explicit|nsfw)\s+and\s+(?:cannot|can\'t)'
    r')\b'
)


def _is_vlm_safety_refusal(raw_txt: str) -> bool:
    s = _strip_vlm_think_blocks(raw_txt)
    if not s:
        return False
    if not _VLM_SAFETY_REFUSAL_PAT.search(s):
        return False
    has_real_window = bool(re.search(r'(?im)^\s*(?:\[\s*Window\s*1\s*\]|Window\s*1\s*:)', s))
    if has_real_window and len(s) >= 240:
        return False
    return True


_VALID_SHORT_PROMPT_TAG_INNER_PAT = re.compile(
    r'^(?:/?\s*d|(?:main[_\s-]*)?subject\s*\d+(?:\'s)?|picture\s*\d+|extra\s*\d+)$',
    re.IGNORECASE,
)


def _unwrap_vlm_sentence_angle_brackets(text: str) -> str:
    s = str(text or '')
    if not s or ('<' not in s and '>' not in s):
        return s

    def _repl_angle_span(m):
        inner = m.group(1)
        inner_stripped = inner.strip()
        if _VALID_SHORT_PROMPT_TAG_INNER_PAT.fullmatch(inner_stripped):
            m_poss = re.fullmatch(r'(?i)((?:main[_\s-]*)?subject\s*\d+)\'s', inner_stripped)
            if m_poss:
                return f'<{m_poss.group(1)}>\'s'
            return m.group(0)
        return inner_stripped

    for _ in range(3):
        nxt = re.sub(r'<([^<>]+)>', _repl_angle_span, s)
        if nxt == s:
            break
        s = nxt
    # Strip any stray unclosed sentence-wrapping '<' (e.g. truncated "<Subject 1 is seated...") or trailing unmatched '>'
    s = re.sub(r'<(?=(?:main[_\s-]*)?subject\s*\d+(?:\'s)?\s+[A-Za-z])', '', s, flags=re.IGNORECASE)
    s = re.sub(r'(?<!<)(?<![A-Za-z0-9])\s*>\s*(?=[.,;!?]|$)', '', s)
    return s


def _strip_leaked_actor_visual_key(text: str) -> str:
    """Strip any leaked internal [Actor_Visual_Key] or '<Subject 1> = ...; <Subject 2> = ...' /
    'Name = ...; Name2 = ...' tracking notes so reference-video hair/clothing cues never pollute BLOCK 2."""
    s = str(text or '')
    if not s:
        return ''
    s = re.sub(
        r'(?im)^\s*(?:\[\s*Actor[_\s-]*Visual[_\s-]*Key\s*\]\s*[:\-]?|Actor[_\s-]*Visual[_\s-]*Key\s*[:\-])\s*[^\n]*',
        '',
        s,
    )
    # Strip inline assignment pairs like "<Subject 1> = woman with short bob; <Subject 2> = woman in red."
    # or named-cast mutated variants like "Chloe = Chloe with short Chloe bob and orange top; Zoe = Chloe and red turtleneck."
    s = re.sub(
        r'(?i)(?:^|(?<=[.!?\n]))\s*(?:<\s*Subject\s*1\s*>|[A-Z][a-z]{1,18})\s*=\s*[^.!?\n]{3,160}?(?:;\s*(?:<\s*Subject\s*2\s*>|[A-Z][a-z]{1,18})\s*=\s*[^.!?\n]{3,160}?)?[.!?]\s*',
        ' ',
        s,
    )
    s = re.sub(r'\s{2,}', ' ', s).strip()
    return s


def _strip_slot5_ref_wardrobe_clauses(text: str, user_text: str = '') -> str:
    s = str(text or '')
    if not s:
        return ''
    u_low = str(user_text or '').lower()
    # Strip passive reference-video wardrobe descriptions ("wearing black gloves and a red top with harness straps over her shoulders")
    s = re.sub(
        r'(?i),?\s*\b(?:wearing|dressed\s+in|clad\s+in|sporting)\s+[^.;<>]{3,160}?(?=(?:\s+(?:while|as)\s+|\s+and\s+(?:leans?|reaches?|moves?|turns?|shifts?|stands?|sits?|kneels?|tilts?|bends?|lifts?|lowers?|presses?|holds?|places?|grabs?|grasps?)\b|[.;<>]|$))',
        '',
        s,
    )
    if not re.search(r'(?i)\b(?:gloves?|gloved|handskar?)\b', u_low):
        s = re.sub(r'(?i)\bgloved\s+', '', s)
        s = re.sub(r'(?i),?\s*(?:with\s+)?(?:black\s+|white\s+|leather\s+|lace\s+|latex\s+|sheer\s+|fingerless\s+){0,2}gloves\b', '', s)
    if not re.search(r'(?i)\b(?:harness|straps?|sele)\b', u_low):
        s = re.sub(r'(?i),?\s*(?:with\s+)?(?:leather\s+|body\s+|black\s+|red\s+)?harness(?:\s+straps?)?(?:\s+over\s+(?:her|his|their)\s+shoulders)?', '', s)
    s = re.sub(r'\s*,\s*,+', ', ', s)
    s = re.sub(r'\s{2,}', ' ', s).strip(' ,;')
    return s


_SLOT5_ACTOR_TRAIT_BUCKET_PAT = re.compile(
    r'(?i)\b(dark[-\s]?haired|black[-\s]?haired|brown[-\s]?haired|light[-\s]?haired|fair[-\s]?haired|red[-\s]?haired|ginger[-\s]?haired|brunette|blonde?|redhead|ginger|seated|sitting|lying|reclining|kneeling|crouching)\b'
)


def _slot5_actor_trait_key(raw_tok: str) -> str:
    norm = re.sub(r'\s+', ' ', re.sub(r'(?i)^(?:the|a|an)\s+', '', str(raw_tok or '').strip()).lower())
    m_tr = _SLOT5_ACTOR_TRAIT_BUCKET_PAT.search(norm)
    if m_tr:
        tr = re.sub(r'\s+', '-', m_tr.group(1).lower())
        if tr in ('blond', 'blonde'):
            return 'blonde'
        if tr in ('red-haired', 'redhead', 'ginger-haired', 'ginger'):
            return 'redhead'
        if tr in ('seated', 'sitting', 'lying', 'reclining'):
            return 'seated_actor'
        if tr in ('kneeling', 'crouching'):
            return 'kneeling_actor'
        return tr
    return norm


def _extract_pass_a_actor_trait_map(raw_txt: str) -> dict:
    """Derive a consistent cross-window appearance/posture-noun -> <Subject 1>/<Subject 2> mapping from
    [Actor_Visual_Key] or [Initial_Body_Geometry] so that if a VLM ignores <Subject 1>/<Subject 2>
    and writes hair/posture labels (e.g. 'dark-haired person kneeling beside blonde' or 'kneeling figure ... seated figure'),
    both actors keep consistent roles across [Initial_Body_Geometry] and all [Window 1..N] without swapping."""
    txt = _normalize_pass_a_section_newlines(raw_txt)
    if not txt:
        return {}
    trait_map = {}
    m_avk = re.search(
        r'(?im)^\s*(?:\[\s*Actor[_\s-]*Visual[_\s-]*Key\s*\]\s*[:\-]?|Actor[_\s-]*Visual[_\s-]*Key\s*[:\-])\s*(.+?)(?=^\s*(?:\[|Window|Shot|Initial)|\Z)',
        txt,
        flags=re.DOTALL,
    )
    if m_avk:
        avk = re.sub(r'\s+', ' ', m_avk.group(1) or '').strip()
        m_s1 = re.search(r'(?i)<\s*Subject\s*1\s*>\s*[=:\-]\s*([^;\n]+)', avk)
        m_s2 = re.search(r'(?i)<\s*Subject\s*2\s*>\s*[=:\-]\s*([^;\n]+)', avk)
        if m_s1:
            k1 = _slot5_actor_trait_key(m_s1.group(1))
            if k1:
                trait_map[k1] = '<Subject 1>'
        if m_s2:
            k2 = _slot5_actor_trait_key(m_s2.group(1))
            if k2 and k2 not in trait_map:
                trait_map[k2] = '<Subject 2>'
        if len(trait_map) >= 2:
            return trait_map
    m_geom = re.search(
        r'(?im)^\s*(?:\[\s*Initial(?:[_\s-]*Body)?[_\s-]*Geometry\s*\]\s*[:\-]?|Initial(?:[_\s-]*Body)?[_\s-]*Geometry\s*[:\-])\s*(.+?)(?=^\s*(?:\[\s*(?:Window|Shot|Beat|Segment|Action)\s*\d+|(?:Window|Shot|Beat|Segment|Action)\s*\d+\s*[:\-\)])|\Z)',
        txt,
        flags=re.DOTALL,
    )
    geom_s = re.sub(r'\s+', ' ', m_geom.group(1) or '').strip() if m_geom else ''
    if not geom_s:
        return trait_map
    geom_clean = _unwrap_vlm_sentence_angle_brackets(geom_s)
    # 1. Explicit postural contrast: active kneeling/crouching/leaning partner beside/over/behind seated/primary subject
    actor_np = r'(?:(?:the|a|an)\s+)?(?:(?:young|adult|teenage|mature)\s+)?(?:(?:dark|black|brown|light|fair|red|ginger)[-\s]?haired\s+(?:woman|girl|female|lady|man|guy|male|person|figure|actor)|(?:blonde?|brunette|redhead)(?:\s+(?:woman|girl|female|lady|man|guy|male|person|figure|actor))?)'
    m_kneel = re.search(
        rf'(?i)\b(?P<act2>{actor_np})\s+(?:is\s+)?(?:kneeling|crouching|leaning|bending|hovering|positioned)\s+(?:beside|next\s+to|behind|over|near|in\s+front\s+of|between)\s+(?:the\s+)?(?P<act1>{actor_np})\b',
        geom_clean,
    )
    if m_kneel:
        k1 = _slot5_actor_trait_key(m_kneel.group('act1'))
        k2 = _slot5_actor_trait_key(m_kneel.group('act2'))
        if k1 and k2 and k1 != k2:
            return {k1: '<Subject 1>', k2: '<Subject 2>'}
    # 1b. Pure postural labels across geometry/windows ("one seated upright ... the other kneeling" -> seated_actor=<Subject 1>, kneeling_actor=<Subject 2>)
    if re.search(r'(?i)\b(?:seated|sitting|lying|reclining)\b', geom_clean) and re.search(r'(?i)\b(?:kneeling|crouching)\b', geom_clean):
        trait_map['seated_actor'] = '<Subject 1>'
        trait_map['kneeling_actor'] = '<Subject 2>'
    # 2. Spatial left/right contrast in Initial_Body_Geometry
    found_keys = []
    for m_a in _SLOT5_ACTOR_NOUN_PAT.finditer(geom_clean):
        k = _slot5_actor_trait_key(m_a.group(0))
        if (k in ('seated_actor', 'kneeling_actor') or _SLOT5_ACTOR_TRAIT_BUCKET_PAT.search(k)) and k not in found_keys:
            found_keys.append(k)
    if len(found_keys) >= 2:
        k_a, k_b = found_keys[0], found_keys[1]
        if re.search(rf'(?i)\b{re.escape(k_a)}[^.,;]{{0,40}}\bon\s+the\s+right\b', geom_clean) or re.search(rf'(?i)\b{re.escape(k_b)}[^.,;]{{0,40}}\bon\s+the\s+left\b', geom_clean):
            trait_map[k_b] = '<Subject 1>'
            trait_map[k_a] = '<Subject 2>'
            return trait_map
        trait_map.setdefault(k_a, '<Subject 1>')
        trait_map.setdefault(k_b, '<Subject 2>')
        return trait_map
    return trait_map


def _normalize_slot5_actor_tags(text: str, actor_trait_map: dict = None) -> str:
    s = _unwrap_vlm_sentence_angle_brackets(str(text or ''))
    if not s:
        return ''
    # Canonicalize bare "Subject 2" / "Subject 1" before noun-pattern substitution so "Subject 2" NEVER becomes "<Subject 1> 2"
    s = re.sub(r'(?i)(?<!<)\b(?:main[_\s-]*)?subject\s*2(\'s)?\b(?!\s*>)', lambda m: f"<Subject 2>{m.group(1) or ''}", s)
    s = re.sub(r'(?i)(?<!<)\b(?:main[_\s-]*)?subject\s*1(\'s)?\b(?!\s*>)', lambda m: f"<Subject 1>{m.group(1) or ''}", s)
    def _repl_second(m):
        raw_m = m.group(0)
        return "<Subject 2>'s" if raw_m.lower().endswith("'s") else '<Subject 2>'
    s = _SLOT5_SECOND_ACTOR_NOUN_PAT.sub(_repl_second, s)
    # Handle positional contrast like "one woman ... the other" when <Subject 2> wasn't tagged yet
    if '<subject 2>' not in s.lower():
        s = re.sub(
            r'(?i)(?<![<\w])\b(?:the\s+other(?:\s+one)?|the\s+second(?:\s+one)?)\b',
            '<Subject 2>',
            s,
        )
    tmap = dict(actor_trait_map) if isinstance(actor_trait_map, dict) else {}
    if tmap:
        def _repl_mapped_actor(m):
            tk = _slot5_actor_trait_key(m.group(0))
            if tk in tmap:
                return tmap[tk]
            return '<Subject 1>'
        s = _SLOT5_ACTOR_NOUN_PAT.sub(_repl_mapped_actor, s)
    elif '<subject 2>' not in s.lower():
        distinct_actor_keys = []
        def _repl_distinct_actor(m):
            norm_tok = _slot5_actor_trait_key(m.group(0))
            if norm_tok not in distinct_actor_keys:
                distinct_actor_keys.append(norm_tok)
            if len(distinct_actor_keys) >= 2 and norm_tok == distinct_actor_keys[1]:
                return '<Subject 2>'
            return '<Subject 1>'
        s = _SLOT5_ACTOR_NOUN_PAT.sub(_repl_distinct_actor, s)
    else:
        s = _SLOT5_ACTOR_NOUN_PAT.sub('<Subject 1>', s)
    s = re.sub(r'(?i)(?:<Subject\s*1>\s+){2,}', '<Subject 1> ', s)
    s = re.sub(r'(?i)(?:<Subject\s*2>\s+){2,}', '<Subject 2> ', s)
    return s


SLOT5_UNIVERSAL_FUSION_SPEC = 'v57_universal_slot5_prompt_fusion_and_pose_bridge'
SLOT5_HIRES_ACTION_TURN_SPEC = 'v64_slot5_hires_contact_grid_and_action_turn_authority'
IDENTITY_COLOR_ANATOMY_LOCK_SPEC = 'v66_post_turn_identity_color_and_anatomy_lock'
SLOT5_V69_SPEC = 'v69_true_color_preview_continuity_and_uncensored_slot5'
SLOT5_V71_3PHASE_TIMELINE_SPEC = 'v71_universal_3phase_slot5_timeline_and_continuation'

_SLOT5_SUPPORT_OBJECT_LEAK_PAT = re.compile(
    r'(?i)\b(?:(?:plush|soft|unmade|wooden|leather|velvet|upholstered|metal|stone|brick|padded|luxury|king-size|queen-size|vintage|rustic|polished|hardwood|parquet|tiled|carpeted|woven)\s+){1,3}'
    r'(?=(?:bed|mattress|bedspread|duvet|sheets?|pillows?|cushions?|couch|sofa|divan|chaise|armchair|chair|stool|bench|headboard|counter(?:top)?|table|desk|wall|door(?:frame)?|railing|balustrade|floor(?:ing|boards?)?|carpet|rug|yoga\s+mat|mat)\b)'
)

_SLOT5_BACKGROUND_SETTING_LEAK_PAT = re.compile(
    r'(?i)(?:,?\s*\b(?:both\s+)?(?:in|inside|within|on|onto|upon|against|beside|near|by|across|next\s+to|in\s+front\s+of|backed\s+by|behind)\s+'
    r'(?:a|an|the|her|his|their)?\s*'
    r'(?:(?:dimly[-\s]+lit|brightly[-\s]+lit|dark|warm|cozy|modern|messy|tidy|empty|small|large|white|beige|grey|gray|wooden|slatted|louvered|tiled|carpeted|painted|decorated|luxurious|hotel|motel|private|indoor|outdoor|framed|bedside)\s+){0,3}'
    r'(?:bedroom|living\s+room|hotel\s+room|motel\s+room|bathroom|shower|kitchen|office|studio|room|hallway|corridor|closet|apartment|house|home|interior|wall|walls|door(?:frame)?|window|curtains?|drapes?|blinds?|shutters?|headboard|nightstand|bedside\s+(?:table|lamp)|table\s+lamp|floor\s+lamp|lampshade|bed|mattress|bedsheets?|duvet|couch|sofa|loveseat|armchair|carpet|rug|floor(?:ing|boards?)?|patio|balcony|porch|backyard|garden|park|street|sidewalk|alley|car|vehicle|background|backdrop|setting)\b'
    r'(?:\s+(?:with|featuring|showing)\s+(?:(?:a|an|the|white|beige|dark|soft|warm|bright|dim|sheer|heavy|wooden|slatted|louvered|floral|patterned|hanging|framed|bedside)\s+){0,2}(?:curtains?|drapes?|blinds?|shutters?|lamps?|lampshades?|lights?|lighting|walls?|mirrors?|paintings?|artwork|pictures?|posters?|shelves?|nightstands?|pillows?|bedsheets?|sheets?|blankets?|duvet|windows?|doors?|furniture|decor|carpet|rug|headboard|tiles?)\b)?'
    r'|\b(?:the\s+)?(?:background|backdrop|room|setting|environment)\s+(?:is|shows|features|consists\s+of)\s+[^.,;]{3,80}'
    r'|\b(?:a\s+|an\s+|the\s+)?(?:(?:warm|wooden|slatted|louvered|bedside|beige|white)\s+){1,3}(?:headboard|blinds?|shutters?|nightstand|bedside\s+lamp|table\s+lamp|lampshade)\b)'
)


def _detect_user_absent_garments(user_text: str) -> dict:
    u = str(user_text or '').lower()
    if not u:
        return {'no_lower_garment': False, 'no_upper_garment': False}
    fully_nude = bool(re.search(
        r'(?i)\b(?:(?:is|are|already|fully|completely|totally|entirely)\s+(?:naked|nude)|helt\s+naken|är\s+naken)\b',
        u,
    ))
    no_lower = fully_nude or bool(re.search(
        r'(?i)(?:\b(?:missing|without|no|wearing\s+no|not\s+wearing(?:\s+any)?|lacks?|lacking)\s+(?:the\s+|her\s+|his\s+|their\s+|any\s+)?(?:panties|underwear|briefs|thong|bottoms|lower\s+garments?|skirt|pants|shorts|underbyxor|trosor)\b|\b(?:pantyless|panty[-\s]?less|bottomless|commando|utan\s+(?:trosor|underbyxor)|inga\s+(?:trosor|underbyxor))\b)',
        u,
    ))
    no_upper = fully_nude or bool(re.search(
        r'(?i)(?:\b(?:missing|without|no|wearing\s+no|not\s+wearing(?:\s+any)?|lacks?|lacking)\s+(?:the\s+|her\s+|his\s+|their\s+|any\s+)?(?:bra|top|shirt|blouse|upper\s+garments?|bh|tröja)\b|\b(?:topless|braless|bra[-\s]?less|utan\s+(?:bh|tröja)|barbröstad)\b)',
        u,
    ))
    return {'no_lower_garment': bool(no_lower), 'no_upper_garment': bool(no_upper)}


def _reconcile_absent_garment_removal_clauses(text: str, absent_info: dict, is_soundscape: bool = False) -> str:
    s = str(text or '')
    if not s or not isinstance(absent_info, dict):
        return s
    no_lower = bool(absent_info.get('no_lower_garment', False))
    no_upper = bool(absent_info.get('no_upper_garment', False))
    if not (no_lower or no_upper):
        return s
    if is_soundscape:
        s = re.sub(
            r'(?i)(?:soft\s+|gentle\s+|light\s+)?fabric\s+rustl(?:e|ing)\s+as\s+[^.,;]*?\b(?:pulls?|pulling|removes?|removing|slides?|sliding|takes?|taking)\s+[^.,;]*?\b(?:garments?|panties|underwear|briefs|skirt|bottoms|top|bra)\b[^.,;]*[,;]?\s*',
            '',
            s,
        )
        s = re.sub(r'\s*,\s*,+', ', ', s)
        s = re.sub(r'\s{2,}', ' ', s).strip(' ,;')
        return s
    if no_lower:
        # Handle compound grip + pull-down of phantom lower garment (both straight ' and curly ’ apostrophes)
        s = re.sub(
            r"(?i)\b(grasps?|grasping|grabs?|grabbing|grips?|gripping|holds?|holding|tugs?\s+at|tugging\s+at)\s+"
            r"(?:the\s+(?:back|front|side|edge|waistband|hem)\s+of\s+)?"
            r"((?:<Subject\s*\d+>|[A-Z][a-z]+)[’']s|her|his|their|the)\s+"
            r"(?:[a-z\-]+\s+){0,2}(?:lower\s+garments?|panties|underwear|briefs|thong|bottoms|skirt|shorts)"
            r"(?:\s+(?:fabric|cloth|material|waistband|hem|edge|edges|trim))?"
            r"(?:\s+and\s+(?:pulls?|pulling|slides?|sliding|tugs?|tugging|strips?|stripping|peels?|peeling|pushes?|pushing|slips?|slipping)\s+(?:it|them)\s+(?:down(?:ward)?|off|aside|away))?"
            r"(?:\s*,?\s*(?:exposing|revealing|uncovering)\s+(?:(?:<Subject\s*\d+>|[A-Z][a-z]+)[’']s\s+|her\s+|his\s+|their\s+|the\s+)?(?:bare\s+|exposed\s+)?(?:buttocks|hips|rear|pelvis|genitalia|genitals?|genital\s+area|thighs|skin))?",
            r'\1 \2 bare hips and buttocks',
            s,
        )
        def _repl_no_lower(m):
            prefix_ctx = s[max(0, m.start() - 12):m.start()].lower()
            tgt = str(m.group('tgt') or '')
            if re.search(r'\bto\s+$', prefix_ctx):
                return f'reach directly onto {tgt}bare hips and buttocks'
            return f'reaches with both hands directly onto {tgt}bare hips and buttocks'
        s = re.sub(
            r'(?i)(?:(?:reaches?|reaching)\s+(?:out|forward|down|over)?\s*(?:with\s+(?:(?:her|his|their|both)\s+)?hands?\s+)?to\s+|uses?\s+(?:(?:her|his|their|both)\s+)?hands?\s+to\s+|using\s+(?:(?:her|his|their|both)\s+)?hands?\s+to\s+)?'
            r'(?:pulls?|pulling|slides?|sliding|tugs?|tugging|strips?|stripping|peels?|peeling|pushes?|pushing|slips?|slipping|removes?|removing|takes?|taking)\s+'
            r'(?:(?:off|down(?:ward)?|aside)\s+)?'
            r"(?:(?P<tgt>(?:<Subject\s*\d+>|[A-Z][a-z]+)[’']s\s+)|(?:blonde|brunette|redhead|partner)[’']s\s+|her\s+|his\s+|their\s+|the\s+)"
            r'(?:[a-z\-]+\s+){0,2}(?:lower\s+garments?|panties|underwear|briefs|thong|bottoms|skirt|shorts|pants|trousers|garments?)'
            r'(?:\s+(?:fabric|cloth|material|waistband|hem|edge|edges|trim))?'
            r'(?:\s+(?:down(?:ward)?|off|aside|away))?'
            r"(?:\s*,?\s*(?:exposing|revealing|uncovering)\s+(?:(?:<Subject\s*\d+>|[A-Z][a-z]+)[’']s\s+|her\s+|his\s+|their\s+|the\s+)?(?:bare\s+|exposed\s+)?(?:buttocks|hips|rear|pelvis|genitalia|genitals?|genital\s+area|thighs|skin))?",
            _repl_no_lower,
            s,
        )
        # Also reconcile remaining single-verb grasping/gripping a phantom lower garment
        s = re.sub(
            r'(?i)\b(grasps?|grasping|grabs?|grabbing|grips?|gripping|holds?|holding|touches?|touching|tugs?\s+at|tugging\s+at)\s+'
            r'(?:the\s+(?:back|front|side|edge|waistband|hem)\s+of\s+)?'
            r"((?:<Subject\s*\d+>|[A-Z][a-z]+)[’']s|her|his|their|the)\s+"
            r'(?:[a-z\-]+\s+){0,2}(?:lower\s+garments?|panties|underwear|briefs|thong|bottoms)(?:\s+(?:fabric|cloth|material|waistband|hem|edge|edges|trim))?\b',
            r'\1 \2 bare hips',
            s,
        )
        # Never leave orphaned garment-fabric nouns attached to reconciled bare anatomy ("bare hips and buttocks fabric")
        s = re.sub(
            r'(?i)\b(bare\s+(?:hips(?:\s+and\s+buttocks)?|buttocks))\s+(?:fabric|cloth|material|waistband|hem|edge|edges|trim)\b',
            r'\1',
            s,
        )
    if no_upper:
        def _repl_no_upper(m):
            prefix_ctx = s[max(0, m.start() - 12):m.start()].lower()
            if re.search(r'\bto\s+$', prefix_ctx):
                return 'reach directly onto bare shoulders and torso'
            return 'reaches with both hands directly onto bare shoulders and torso'
        s = re.sub(
            r'(?i)(?:(?:reaches?|reaching)\s+(?:out|forward|down|over)?\s*(?:with\s+(?:(?:her|his|their|both)\s+)?hands?\s+)?to\s+|uses?\s+(?:(?:her|his|their|both)\s+)?hands?\s+to\s+|using\s+(?:(?:her|his|their|both)\s+)?hands?\s+to\s+)?'
            r'(?:pulls?|pulling|slides?|sliding|lifts?|lifting|unbuttons?|unbuttoning|strips?|stripping|removes?|removing|takes?|taking)\s+'
            r'(?:(?:off|up|down|aside)\s+)?'
            r'(?:(?:<Subject\s*\d+>|[A-Z][a-z]+)\'s\s+|her\s+|his\s+|their\s+|the\s+)'
            r'(?:[a-z\-]+\s+){0,2}(?:upper\s+garments?|bra|top|shirt|blouse)'
            r'(?:\s+(?:down|up|off|aside|away))?'
            r'(?:\s*,?\s*(?:exposing|revealing|uncovering)\s+(?:(?:<Subject\s*\d+>|[A-Z][a-z]+)\'s\s+|her\s+|his\s+|their\s+|the\s+)?(?:bare\s+|exposed\s+)?(?:breasts?|chest|torso|skin))?',
            _repl_no_upper,
            s,
        )
    s = re.sub(r'\s*,\s*,+', ', ', s)
    s = re.sub(r'\s{2,}', ' ', s).strip()
    return s


def _strip_unrequested_ref_furniture(text: str, user_text: str = '', force_strip_all: bool = False) -> str:
    s = str(text or '')
    if not s:
        return ''
    if force_strip_all:
        s = _SLOT5_BACKGROUND_SETTING_LEAK_PAT.sub('', s)
    u_low = str(user_text or '').lower()
    ref_surfaces = (
        ('bed', r'bed|bedroom|mattress|bedsheets?|duvet|headboard|säng|sovrum'),
        ('couch', r'couch|sofa|loveseat|divan|soffa'),
        ('floor', r'floor(?:ing|boards?)?|carpet|rug|golv|matta'),
        ('chair', r'chair|armchair|stool|bench|stol|fåtölj'),
        ('table', r'table|desk|counter(?:top)?|bord|bänk'),
    )
    unreq = [pat for (_k, pat) in ref_surfaces if force_strip_all or (not re.search(rf'(?i)\b(?:{pat})\b', u_low))]
    if unreq:
        surf_re = '|'.join(unreq)
        s = re.sub(
            rf'(?i)\btowards?\s+(?:a|an|the|her|his|their)?\s*(?:(?:plush|soft|unmade|wooden|leather|velvet|padded|small|large|white|beige|dark|flat|open|nearby)\s+){{0,2}}(?:{surf_re})(?:\s+(?:surface|edge|side|frame|corner|top|mattress))?\b',
            'downward',
            s,
        )
        s = re.sub(
            rf'(?i),?\s*\b(?:both\s+)?(?:in|inside|on|onto|upon|against|beside|near|by|of|over|across|from|off|along|around|above|below|under)\s+(?:a|an|the|her|his|their)?\s*(?:(?:plush|soft|unmade|wooden|leather|velvet|padded|small|large|white|beige|dark|flat|open|nearby)\s+){{0,2}}(?:{surf_re})(?:\s+(?:surface|edge|side|frame|corner|top|back|cushion|armrest|mattress|sheets?))?\b',
            '',
            s,
        )
    s = re.sub(r'\s{2,}', ' ', s)
    return s


def _humanize_clinical_kinematic_jargon(text: str) -> str:
    s = str(text or '')
    if not s:
        return ''
    s = re.sub(
        r'(?i),?\s*(?:with\s+)?(?:her\s+|his\s+|their\s+|the\s+)?spine\s+neutral\s*,?\s*(?:(?:and\s+)?pelvis\s+level\s*,?\s*)?',
        ', ',
        s,
    )
    s = re.sub(r'(?i),?\s*(?:with\s+)?pelvis\s+level\s*,?\s*', ', ', s)
    s = re.sub(
        r'(?i),?\s*weight\s+borne\s+(?:equally\s+)?(?:through|across|on)\s+(?:both\s+feet(?:\s+planted\s+flat(?:\s+on\s+(?:the\s+)?ground)?)?|(?:both\s+|her\s+|his\s+|their\s+|the\s+)?(?:sitting\s+bones|ischial\s+tuberosities|hips|pelvis))',
        ', balanced naturally',
        s,
    )
    s = re.sub(
        r'(?i),?\s*arms\s+extended\s+laterally\s+with\s+elbows\s+(?:flexed|bent)(?:\s+and\s+hands\s+open)?',
        ', arms poised naturally at the sides',
        s,
    )
    s = re.sub(r'\s*,\s*,+', ', ', s)
    s = re.sub(r'\(\s*,\s*', '(', s)
    s = re.sub(r'\s{2,}', ' ', s).strip(' ,;:-')
    return s


def _slot5_geom_implies_posture_transition(init_geom: str, has_reference_image: bool = False, entry_shot_idx: int = 0) -> bool:
    if not (has_reference_image or int(entry_shot_idx or 0) >= 1):
        return False
    g_low = str(init_geom or '').lower()
    if not g_low:
        return False
    if re.search(r'(?i)\b(?:stands?\s+upright|standing\s+upright|stands?\s+tall|standing\s+tall)\b', g_low) and not re.search(
        r'(?i)\b(?:seated|sitting|reclin(?:ed|ing)|lying|supine|prone|kneel(?:s|ing)|hands\s+and\s+knees|all\s+fours|crouch(?:ed|ing)|squat(?:s|ting)|on\s+(?:her|his|their)\s+(?:back|side|stomach|knees))\b',
        g_low,
    ):
        return False
    return bool(
        re.search(
            r'(?i)\b(?:seated|sitting|sits\b|reclin(?:ed|ing)|lying|lies\b|lays\b|supine|prone|kneel(?:s|ing)|hands\s+and\s+knees|all\s+fours|crouch(?:ed|ing)|squat(?:s|ting)|lowered\s+(?:center-of-mass|horizontally)|on\s+(?:her|his|their)\s+(?:back|side|stomach|knees)|leaning\s+back)\b',
            g_low,
        )
    )


def _reconcile_contradictory_posture_clauses(shot_txt: str) -> str:
    s = str(shot_txt or '').strip()
    if not s:
        return ''
    has_supine_goal = bool(
        re.search(
            r'(?i)\b(?:onto\s+(?:her|his|their)\s+back|on\s+(?:her|his|their)\s+back|supine(?:\s+position|\s+posture)?|lays?\s+down\s+on\s+(?:her|his|their)\s+back|lies?\s+down\s+on\s+(?:her|his|their)\s+back|rolls?\s+backward\s+onto\s+(?:her|his|their)\s+back)\b',
            s,
        )
    )
    if has_supine_goal:
        s = re.sub(
            r'(?i)\b(?:deepens\s+the\s+forward\s+lean(?:\s+from\s+the\s+hips)?\s+into\s+a\s+pronounced\s+crouch|crouches?\s+forward(?:\s+with\s+head\s+bowed\s+low)?)\s*,?\s*(?:knees\s+bent\s+deeply\s*,?\s*)?(?:feet\s+remain\s+flat\s+on\s+(?:the\s+)?ground\s*,?\s*)?(?:arms\s+extend\s+further\s+forward\s+and\s+downward\s*,?\s*)?(?:head\s+lowers\s+and\s+tilts\s+forward\s*,?\s*)?(?:maintaining\s+gaze\s+toward\s+the\s+ground\s*)?',
            'bends the knees smoothly and lowers the hips and torso backward ',
            s,
        )
        s = re.sub(
            r'(?i),?\s*(?:with\s+)?(?:gaze\s+fixed\s+on\s+the\s+ground|maintaining\s+gaze\s+toward\s+the\s+ground|head\s+lowers\s+and\s+tilts\s+forward)\s*(?=(?:as|while)\s+(?:she|he|they|<Subject\s*1>|<Main_Subject\s*1>)\s+(?:prepares\s+to\s+lay|slowly\s+lowers|lowers|reclines|lies|lays))',
            ' ',
            s,
        )
    s = re.sub(r'\s{2,}', ' ', s).strip()
    return s


def _extract_and_sanitize_slot5_initial_geometry(raw_txt: str, telemetry: dict, strip_setting_leaks: bool = False, user_scene_input: str = '', is_action_only: bool = False) -> str:
    txt = _normalize_pass_a_section_newlines(raw_txt)
    actor_trait_map = _extract_pass_a_actor_trait_map(txt)
    cand_geom = ''
    if txt:
        m_g = re.search(
            r'(?im)^\s*(?:\[\s*Initial(?:[_\s-]*Body)?[_\s-]*Geometry\s*\]\s*[:\-]?|Initial(?:[_\s-]*Body)?[_\s-]*Geometry\s*[:\-])\s*(.+?)(?=^\s*(?:(?:\d+[\.\)]\s*)?[\-\*#]*\s*\[\s*(?:Window|Shot|Beat|Segment|Action)\s*\d+\s*\]|(?:\d+[\.\)]\s*)?[\-\*#]*\s*(?:Window|Shot|Beat|Segment|Action)\s*\d+\s*[:\-\)])|\Z)',
            txt,
            flags=re.DOTALL,
        )
        if m_g:
            cand_geom = _strip_leaked_actor_visual_key(_unwrap_vlm_sentence_angle_brackets(re.sub(r'\s+', ' ', str(m_g.group(1) or '')).strip()))
            cand_geom = _SLOT5_APPEARANCE_LEAK_PAT.sub('', cand_geom)
            cand_geom = _SLOT5_SUPPORT_OBJECT_LEAK_PAT.sub('', cand_geom)
            if strip_setting_leaks or is_action_only:
                cand_geom = _strip_slot5_ref_wardrobe_clauses(cand_geom, user_text=user_scene_input)
                cand_geom = _strip_unrequested_ref_furniture(cand_geom, user_text=user_scene_input, force_strip_all=bool(strip_setting_leaks))
            cand_geom = _normalize_slot5_actor_tags(cand_geom, actor_trait_map=actor_trait_map)
            cand_geom = _humanize_clinical_kinematic_jargon(cand_geom)
            cand_geom = re.sub(r'(?i)\b(?:in\s+the\s+monochrome\s+grid|in\s+panel\s+f?\d+|in\s+frame\s+f?\d+|contact\s+sheet)\b[,:\s]*', '', cand_geom)
            cand_geom = re.sub(r'\s*,\s*,+', ', ', cand_geom)
            cand_geom = re.sub(r'\s{2,}', ' ', cand_geom).strip(' ,;:-.')
    if len(cand_geom) >= 12:
        if '<subject 1>' not in cand_geom.lower():
            cand_geom = f'<Subject 1> {cand_geom[0].lower() + cand_geom[1:] if len(cand_geom) > 1 else cand_geom}'
        return cand_geom
    cg = dict((telemetry or {}).get('cross_slot_geometry') or {})
    if bool(cg.get('requires_kinematic_pose_bridge', False)):
        dy = float(cg.get('entry_centroid_dy', 0.0) or 0.0)
        ar5 = float(cg.get('s5_entry_aspect_wh', 0.65) or 0.65)
        if dy >= 0.08 and ar5 >= 0.80:
            return '<Subject 1> settles naturally into a low, reclined posture within the scene'
        if dy >= 0.08:
            return '<Subject 1> lowers naturally into a grounded posture matching the reference motion'
        return '<Subject 1> shifts weight naturally into the opening reference posture'
    return ''


def _synthesize_telemetry_fallback_window_events(telemetry: dict, num_active_wins: int, user_action_hint: str = '') -> list:
    n_w = max(1, int(num_active_wins or 1))
    segs = list((telemetry or {}).get('segments') or [])
    clean_hint = str(user_action_hint or '').strip()
    out_events = []
    state_latched = False
    for w_i in range(n_w):
        if segs:
            s0 = int(round(w_i * len(segs) / float(n_w)))
            s1 = max(s0 + 1, int(round((w_i + 1) * len(segs) / float(n_w))))
            w_segs = segs[s0:min(len(segs), s1)]
        else:
            w_segs = []
        has_spike = any(bool(s.get('is_impulse_spike', False)) for s in w_segs)
        has_shift = any(bool(s.get('is_state_shift', False)) for s in w_segs)
        if has_shift:
            state_latched = True
        peak_seg = max(w_segs, key=lambda x: float(x.get('peak_velocity', 0.0) or 0.0)) if w_segs else {}
        dom_zone = str(peak_seg.get('dominant_zone', 'upper_body_and_hands') or 'upper_body_and_hands')
        tier = str(peak_seg.get('kinematic_tier', 'moderate_motion') or '')
        if clean_hint:
            ev_txt = f'<Subject 1> continues performing the directed action ({clean_hint[:180]}) with fluid, physically grounded pacing.'
        elif tier in ('low_motion', 'calm_conversational_or_poised'):
            ev_txt = '<Subject 1> maintains steady baseline posture with subtle natural head, breathing, and body micro-motion.'
        elif has_spike or tier in ('high_motion_activity', 'sustained_active_choreography'):
            ev_txt = '<Subject 1> executes active, rhythmic body movement with continuous weight shifts and coordinated limb motion.'
        else:
            ev_txt = '<Subject 1> performs continuous natural body movement, weight shifts, and coordinated hand and torso articulation.'
        if has_shift and not clean_hint:
            ev_txt = f'{ev_txt.rstrip(".")}, transitioning smoothly into a visibly shifted posture.'
        out_events.append({
            'window_offset': int(w_i),
            'event_text': ev_txt,
            'is_impulse_spike': False,
            'is_state_shift': bool(state_latched),
            'dominant_zone': dom_zone,
        })
    return out_events


def _resolve_slot5_focus_authority(slot5_focus_mode: str = '') -> dict:
    low = str(slot5_focus_mode or '').strip().lower()
    is_action_only = low.startswith('action_only_choreography_override')
    is_prompt_only = low.startswith('vlm_action_and_event_to_prompt_only')
    is_hybrid = low.startswith('hybrid_vlm_event_prompt')
    is_full_body = 'full_body_choreography' in low
    is_vocal = 'facial_and_vocal' in low
    return {
        'raw': str(slot5_focus_mode or ''),
        'is_action_only_override': bool(is_action_only),
        'is_prompt_only': bool(is_prompt_only),
        'is_strict_action_authority': bool(is_action_only or is_prompt_only),
        'is_hybrid': bool(is_hybrid),
        'is_full_body': bool(is_full_body),
        'is_vocal': bool(is_vocal),
    }


def _extract_keyframe_pils_and_b64s(ref_motion_keyframes, max_frames: int = 6, max_dim_limit: int = 384, encode_jpeg: bool = True) -> tuple:
    if ref_motion_keyframes is None or not isinstance(ref_motion_keyframes, torch.Tensor):
        return ([], [])
    if ref_motion_keyframes.ndim != 4 or int(ref_motion_keyframes.shape[0]) < 2:
        return ([], [])
    total_f = int(ref_motion_keyframes.shape[0])
    n_k = max(2, min(int(max_frames), total_f))
    if total_f <= n_k:
        pick_indices = list(range(total_f))
    else:
        pick_indices = sorted({min(total_f - 1, int(round(i * (total_f - 1) / float(max(1, n_k - 1))))) for i in range(n_k)})
    pils = []
    b64s = []
    for idx_k in pick_indices:
        try:
            p_k, b_k = _tensor_to_pil_and_b64(ref_motion_keyframes[idx_k:idx_k + 1], max_dim_limit=max_dim_limit, encode_jpeg=encode_jpeg)
            if p_k is not None:
                pils.append(p_k)
            if b_k:
                b64s.append(b_k)
        except Exception:
            continue
    return (pils, b64s)


_STATIC_APPEARANCE_ONLY_SENT_PAT = re.compile(
    r'(?i)\b(?:wears?|wearing|dressed\s+in|clad\s+in|outfit|attire|garment|hair(?:\s+color|\s+is|\s+flows|\s+falls)?|eyes\s+are|glasses|spectacles|freckles|skin\s+tone|complexion|necklace|choker|earrings|bracelet|lighting|illumination|background\s+(?:room|wall|setting|decor))\b'
)
_ACTIVE_MOTION_VERB_PAT = re.compile(
    r'(?i)\b(?:moves?|moving|turns?|turning|pivots?|pivoting|rotates?|rotating|walks?|walking|steps?|stepping|runs?|running|jumps?|jumping|dances?|dancing|sways?|swaying|bends?|bending|leans?|leaning|kneels?|kneeling|squats?|squatting|crouches?|crouching|sits?|sitting|lies?|lying|lays?|laying|reclines?|reclining|stands?\s+up|rises?|rising|lifts?|lifting|raises?|raising|lowers?|lowering|reaches?|reaching|grabs?|grabbing|holds?|holding|pulls?|pulling|pushes?|pushing|opens?|opening|closes?|closing|unboxes?|unboxing|unpacks?|unpacking|takes?\s+(?:out|off)|removes?|removing|strips?|stripping|undress(?:es|ing)?|slips?\s+off|unbuttons?|unzips?|waves?|waving|points?|pointing|claps?|clapping|hugs?|hugging|kisses?|kissing|strokes?|stroking|caresses?|caressing|touches?|touching|rubs?|rubbing|inserts?|inserting|thrusts?|thrusting|rides?|riding|bounces?|bouncing|grinds?|grinding|licks?|licking|sucks?|sucking|masturbat(?:es?|ing)|swings?|swinging|throws?|throwing|catches?|catching|drinks?|drinking|eats?|eating|speaks?|speaking|laughs?|laughing|nods?|nodding|shakes?|shaking|stretches?|stretching|spins?|spinning|twirls?|twirling|kicks?|kicking|punches?|punching|climbs?|climbing|crawls?|crawling)\b'
)


def _strip_static_appearance_bloat_sentences(shot_body: str) -> str:
    txt = str(shot_body or '').strip()
    if not txt:
        return ''
    sents = [s.strip() for s in re.split(r'(?<=[.!?])\s+', txt) if s.strip()]
    kept = []
    for s in sents:
        if _STATIC_APPEARANCE_ONLY_SENT_PAT.search(s) and not _ACTIVE_MOTION_VERB_PAT.search(s):
            continue
        kept.append(s)
    return ' '.join(kept).strip()


def _sanitize_blind_slot5_event_output(raw_txt: str, telemetry: dict, num_active_wins: int, user_scene_input: str = '', slot5_focus_mode: str = '', strip_setting_leaks: bool = False) -> list:
    n_w = max(1, int(num_active_wins or 1))
    eff_strip_setting = bool(strip_setting_leaks)
    clean_u_hint = _extract_clean_user_action_hint(user_scene_input)
    fb_list = _synthesize_telemetry_fallback_window_events(telemetry, n_w, user_action_hint=clean_u_hint)
    for item_fb in fb_list:
        item_fb['source'] = 'telemetry_fallback'
    calm_override = _is_calm_intimate_or_recline_user_intent(user_scene_input)
    txt = _normalize_pass_a_section_newlines(raw_txt)
    txt = txt.replace('**', '').replace('`', '')
    if (not txt) or _is_vlm_safety_refusal(txt):
        is_ref = bool(txt and _is_vlm_safety_refusal(txt))
        for item_fb in fb_list:
            if is_ref:
                item_fb['refusal_detected'] = True
            if calm_override:
                item_fb['is_impulse_spike'] = False
                item_fb['event_text'] = _soften_false_startle_combat_prose(item_fb.get('event_text', ''))
        return fb_list
    actor_trait_map_s5 = _extract_pass_a_actor_trait_map(txt)
    txt_no_geom = re.sub(
        r'(?im)^\s*(?:\[\s*(?:Actor[_\s-]*Visual[_\s-]*Key|Initial(?:[_\s-]*Body)?[_\s-]*Geometry)\s*\]\s*[:\-]?|(?:Actor[_\s-]*Visual[_\s-]*Key|Initial(?:[_\s-]*Body)?[_\s-]*Geometry)\s*[:\-])\s*.+?(?=^\s*(?:(?:\d+[\.\)]\s*)?[\-\*#]*\s*\[\s*(?:Actor[_\s-]*Visual[_\s-]*Key|Initial(?:[_\s-]*Body)?[_\s-]*Geometry|Window|Shot|Beat|Segment|Action)(?:\s*\d+)?[^\]]*\]|(?:\d+[\.\)]\s*)?[\-\*#]*\s*(?:Actor[_\s-]*Visual[_\s-]*Key|Initial(?:[_\s-]*Body)?[_\s-]*Geometry|(?:Window|Shot|Beat|Segment|Action)\s*\d+)\s*(?:\([^)]*\))?\s*[:\-\)]|\d+[\.\)]\s+)|\Z)',
        '',
        txt,
        flags=re.DOTALL,
    ).strip()
    parsed_map = {}
    win_pat = re.compile(
        r'(?im)^\s*(?:(?:\d+[\.\)]\s*)?[\-\*#]*\s*\[\s*(?:Window|Shot|Beat|Segment|Action)\s*(\d+)[^\]]*\]\s*[:\-]?|(?:\d+[\.\)]\s*)?[\-\*#]*\s*(?:Window|Shot|Beat|Segment|Action)\s*(\d+)\s*(?:\([^)]*\))?\s*[:\-\)])\s*(.+?)(?=^\s*(?:(?:\d+[\.\)]\s*)?[\-\*#]*\s*\[\s*(?:Window|Shot|Beat|Segment|Action)\s*\d+[^\]]*\]|(?:\d+[\.\)]\s*)?[\-\*#]*\s*(?:Window|Shot|Beat|Segment|Action)\s*\d+\s*(?:\([^)]*\))?\s*[:\-\)])|\Z)',
        re.DOTALL,
    )
    for m in win_pat.finditer(txt_no_geom):
        w_num = int(m.group(1) or m.group(2) or 0)
        body = re.sub(r'\s+', ' ', str(m.group(3) or '')).strip()
        if 1 <= w_num <= n_w and len(body) >= 10:
            parsed_map[w_num - 1] = body
    if not parsed_map and txt_no_geom:
        lines = [re.sub(r'^\s*[\-\*\d\.)]+\s*', '', ln).strip() for ln in txt_no_geom.splitlines() if len(ln.strip()) >= 12 and not _is_vlm_safety_refusal(ln)]
        for idx_l, ln_s in enumerate(lines[:n_w]):
            parsed_map[idx_l] = ln_s
    merged = []
    state_latched = False
    state_shift_kw = re.compile(r'(?i)\b(?:kneels?|crouches?|squats?|sits?\s+down|lies?\s+down|lays?\s+down|reclines?|all\s+fours|hands\s+and\s+knees|hinges?\s+forward|leans?\s+forward|bends?\s+(?:over|forward|down)|stands?\s+up|rises?\s+up|drops?\s+to|lowers?\s+(?:her|his|their)?\s*(?:body|torso|hips)|steps?\s+back|jumps?\s+back|turns?\s+(?:sharply|around|sideways|180)|rotat(?:es?|ing)\s+(?:180|around)|pivots?\s+180|180[-\s°]*(?:degrees?|deg|grader)|back\s+(?:turned|to\s+(?:the\s+)?camera)|rear[-\s]?view|facing\s+away|unboxes?|unpacks?|opens?|takes?\s+out|lifts?\s+out|unbuttons?|unzips?|removes?|takes?\s+off|pulls?\s+(?:off|down|up|aside)|slips?\s+off|lifts?\s+hem|reaches?\s+down|picks?\s+up|drops?\s+the|inserts?|masturbat|strokes?|licks?|sucks?|kisses?|straddles?|mounts?|rides?)\b')
    focus_auth_s5 = _resolve_slot5_focus_authority(slot5_focus_mode)
    user_low_s5 = str(clean_u_hint or user_scene_input or '').lower()
    strip_ref_wardrobe = bool(focus_auth_s5.get('is_strict_action_authority'))
    user_has_gloves = bool(re.search(r'(?i)\b(?:gloves?|gloved|handskar?)\b', user_low_s5))
    ref_bottom_garments = ('skirt', 'jeans', 'shorts', 'pants', 'trousers', 'leggings', 'tights', 'stockings')
    ref_top_garments = ('blouse', 'shirt', 'sweater', 'jacket', 'coat', 'hoodie', 'dress', 'bodysuit', 'bikini')
    unreq_bottoms = [g for g in ref_bottom_garments if not re.search(rf'(?i)\b{g}\b', user_low_s5)]
    unreq_tops = [g for g in ref_top_garments if not re.search(rf'(?i)\b{g}\b', user_low_s5)]
    unreq_bottom_pat = re.compile(rf'(?i)\b(?:{"|".join(unreq_bottoms)})\b') if (strip_ref_wardrobe and unreq_bottoms) else None
    unreq_top_pat = re.compile(rf'(?i)\b(?:{"|".join(unreq_tops)})\b') if (strip_ref_wardrobe and unreq_tops) else None

    user_absent_s5 = _detect_user_absent_garments(user_low_s5)
    for w_i in range(n_w):
        fb_item = dict(fb_list[w_i])
        if calm_override:
            fb_item['is_impulse_spike'] = False
            fb_item['event_text'] = _soften_false_startle_combat_prose(fb_item.get('event_text', ''))
        cand = parsed_map.get(w_i, '')
        if cand and not _is_vlm_safety_refusal(cand):
            cand = _unwrap_vlm_sentence_angle_brackets(cand)
            cand = _SLOT5_APPEARANCE_LEAK_PAT.sub('', cand)
            cand = _SLOT5_SUPPORT_OBJECT_LEAK_PAT.sub('', cand)
            if eff_strip_setting or strip_ref_wardrobe:
                cand = _strip_slot5_ref_wardrobe_clauses(cand, user_text=user_low_s5)
                cand = _strip_unrequested_ref_furniture(cand, user_text=user_low_s5, force_strip_all=bool(eff_strip_setting))
            cand = _normalize_slot5_actor_tags(cand, actor_trait_map=actor_trait_map_s5)
            cand = _humanize_clinical_kinematic_jargon(cand)
            cand = re.sub(
                r'(?i)(?:,\s*)?(?:with\s+no\s+change\s+in\s+[^.,;]*?\bframes?\b|\b(?:across|in|between|throughout|from)\s+(?:the\s+|these\s+|all\s+)?(?:two|three|four|five|six|\d+)?\s*(?:monochrome\s+grid|storyboard|contact\s+sheet|reference\s+frames?|panels?|frames?)\b|\bin\s+panel\s+f?\d+\b|\bin\s+frame\s+f?\d+\b|\bfrom\s+frame\s+f?\d+\s+to\s+frame\s+f?\d+\b)[,:\s]*',
                ' ',
                cand,
            )
            if strip_ref_wardrobe:
                if not user_has_gloves:
                    cand = re.sub(r'(?i)\bgloved\s+', '', cand)
                    cand = re.sub(r'(?i),?\s*(?:wearing\s+|clad\s+in\s+)?(?:black\s+|white\s+|leather\s+|lace\s+|latex\s+|sheer\s+)?gloves\b', '', cand)
                    cand = re.sub(r'(?i)\b(hands|fingers)\s*,\s*clad\s+in\s+(?:(?:black\s+|white\s+|sheer\s+|leather\s+|latex\s+)?lace)?\s*,?', r'\1', cand)
                if unreq_bottom_pat is not None:
                    cand = unreq_bottom_pat.sub('lower garment', cand)
                if unreq_top_pat is not None:
                    cand = unreq_top_pat.sub('garment', cand)
            if user_absent_s5['no_lower_garment'] or user_absent_s5['no_upper_garment']:
                cand = _reconcile_absent_garment_removal_clauses(cand, user_absent_s5)
            if calm_override:
                cand = _soften_false_startle_combat_prose(cand)
            cand = re.sub(r'\s*,\s*,+', ', ', cand)
            cand = re.sub(r'\s{2,}', ' ', cand).strip(' ,;:-')
            if len(cand) >= 10:
                if ('<subject 1>' not in cand.lower()) and ('<subject 2>' not in cand.lower()):
                    cand = f'<Subject 1> {cand[0].lower() + cand[1:] if len(cand) > 1 else cand}'
                if cand[-1] not in '.!?':
                    cand += '.'
                fb_item['event_text'] = cand
                fb_item['source'] = 'vlm'
                if state_shift_kw.search(cand):
                    state_latched = True
        if fb_item.get('is_state_shift'):
            state_latched = True
        fb_item['is_state_shift'] = bool(state_latched)
        merged.append(fb_item)
    return merged


def _partition_slot5_frames_into_windows(n_frames: int, num_active_wins: int, segs: list, clip_dur_hint: float) -> tuple:
    n_f = max(0, int(n_frames or 0))
    n_w = max(1, int(num_active_wins or 1))
    seg_list = list(segs or [])
    dur_s = max(0.0, float(clip_dur_hint or 0.0))
    frame_times = []
    frame_labels = []
    for f_i in range(n_f):
        t_val = None
        if f_i < len(seg_list) and isinstance(seg_list[f_i], dict) and seg_list[f_i].get('rel_time_sec') is not None:
            t_val = max(0.0, float(seg_list[f_i]['rel_time_sec']))
        elif dur_s > 0.25 and n_f > 1:
            t_val = round(f_i * dur_s / float(n_f - 1), 2)
        frame_times.append(t_val)
        if t_val is not None:
            frame_labels.append(f'+{t_val:.1f}s')
        else:
            frame_labels.append(f'step {f_i + 1}/{max(1, n_f)}')
    if n_f < 2:
        return (frame_labels, [])
    batches = []
    eff_dur = dur_s if dur_s > 0.25 else (max([t for t in frame_times if t is not None] or [float(n_w) * 5.0]))
    win_span = max(0.25, eff_dur / float(n_w))
    for w_i in range(n_w):
        rw0 = round(w_i * win_span, 2)
        rw1 = round((w_i + 1) * win_span, 2)
        idxs = []
        for f_i in range(n_f):
            ft = frame_times[f_i]
            if ft is not None:
                in_span = (ft >= rw0 - 0.15 and ft <= rw1 + 0.15) if w_i < n_w - 1 else (ft >= rw0 - 0.15)
                if in_span:
                    idxs.append(f_i)
            else:
                f0 = int(math.floor(w_i * n_f / float(n_w)))
                f1 = max(f0 + 1, int(math.ceil((w_i + 1) * n_f / float(n_w))))
                if f0 <= f_i < f1:
                    idxs.append(f_i)
        if len(idxs) < 2:
            # Ensure every window sees at least 2 chronological frames (start & end of its slice)
            s_idx = min(n_f - 1, max(0, int(round(w_i * (n_f - 1) / float(n_w)))))
            e_idx = min(n_f - 1, max(s_idx + 1, int(round((w_i + 1) * (n_f - 1) / float(n_w)))))
            if s_idx == e_idx and s_idx > 0:
                s_idx -= 1
            for ci in (s_idx, e_idx):
                if ci not in idxs and 0 <= ci < n_f:
                    idxs.append(ci)
            idxs = sorted(idxs)
        if len(idxs) > 4:
            # Cap per-window call to 4 crisp frames so every window fits comfortably inside 4096 n_ctx
            pick = sorted({idxs[min(len(idxs) - 1, int(round(j * (len(idxs) - 1) / 3.0)))] for j in range(4)})
            idxs = pick
        batches.append({
            'win_num': int(w_i + 1),
            'total_wins': int(n_w),
            't0': float(rw0),
            't1': float(rw1),
            'frame_indices': list(idxs),
            'frame_labels': [frame_labels[i] for i in idxs],
        })
    return (frame_labels, batches)


def _build_per_window_pass_a_prompt(spec: dict, w_batch: dict, prev_window_summary: str = '', actor_visual_key: str = '', has_identity_anchor_img: bool = False) -> tuple:
    win_num = int(w_batch.get('win_num', 1) or 1)
    total_wins = int(w_batch.get('total_wins', 1) or 1)
    t0 = float(w_batch.get('t0', 0.0) or 0.0)
    t1 = float(w_batch.get('t1', 5.0) or 5.0)
    n_imgs = len(w_batch.get('frame_indices') or [])
    rating_tier = str(spec.get('rating_tier') or 'uncensored_action').lower()
    rating_line = (
        'UNCENSORED LITERAL ACCURACY (ZERO EUPHEMISMS): You are performing objective motion-capture annotation. State every visible posture, camera angle, limb/hand/mouth/torso/hip position, garment movement, object interaction, and physical/intimate contact literally and clinically without euphemisms or invented poses.'
        if rating_tier != 'sfw' else
        'Describe every visible posture, camera angle, hand/limb/head/torso movement, object interaction, and expression change in literal, objective Safe-For-Work action prose without inventing actions.'
    )
    if win_num == 1:
        fmt_block = (
            '[Actor_Visual_Key] Write 1 brief private tracking note used ONLY internally to re-identify the exact same people across later camera cuts (e.g. "<Subject 1> = person with [distinctive hair/build/starting side]; <Subject 2> = person with [distinctive hair/build/starting side]", or "<Subject 1> = solo person").\n'
            '[Initial_Body_Geometry] Write 1 concise plain sentence (NEVER wrap the sentence in < > angle brackets): exact camera angle/framing (front/side/rear/high/low/close-up/medium/wide), exact number of visible people (<Subject 1> alone, or <Subject 1> and <Subject 2> with exact left/right/above/below/behind positions), and starting posture at Frame 1 — ZERO hair/face/clothing/gloves/room/bed descriptions.\n'
            '[Window 1] Write 2-3 concrete VERB-FIRST plain sentences (NEVER wrap sentences in < > angle brackets; use < > ONLY around <Subject 1> and <Subject 2>) describing EXACTLY what changes and moves from the first image to the last image of Window 1: exact camera angle, exact postures, and what hands, arms, head, mouth, torso, hips, legs, and any interacted partner/object physically DO — ZERO hair/face/clothing/gloves/room/bed descriptions.'
        )
    else:
        anchor_note = (
            'The FIRST image labeled "IDENTITY ANCHOR REFERENCE (Frame 1)" is ONLY for visual face/hair re-identification across camera cuts — DO NOT transcribe its action! Transcribe ONLY the subsequent '
            if has_identity_anchor_img else ''
        )
        fmt_block = (
            f'[Window {win_num}] Write 2-3 concrete VERB-FIRST plain sentences (NEVER wrap sentences in < > angle brackets; use < > ONLY around <Subject 1> and <Subject 2>) describing ONLY what is literally visible and moving in {anchor_note}these {n_imgs} chronological Window {win_num} images (+{t0:.1f}s to +{t1:.1f}s): note any camera angle or posture change, exact spatial positions of <Subject 1> (and <Subject 2> if present) matched visually against Frame 1, and exact hand/limb/head/mouth/torso/hip motion from start to end of this interval — ZERO hair/clothing/gloves/room/bed descriptions and NEVER copy-paste an earlier window!'
        )
    sys_w = (
        f'You are a Grounded Frame-by-Frame Motion-Capture Transcriber inspecting ONLY Window {win_num} of {total_wins} (+{t0:.1f}s to +{t1:.1f}s).\n'
        + (
            f'You are viewing 1 IDENTITY ANCHOR REFERENCE image (Frame 1, for visual person-ID matching across cuts ONLY) followed by {n_imgs} chronological full-color keyframes strictly from Window {win_num}.\n'
            if (win_num >= 2 and has_identity_anchor_img) else
            f'You are viewing {n_imgs} chronological full-color keyframes strictly from this single time window.\n'
        )
        + 'RULES:\n'
        '1. GROUND 100% IN THESE EXACT IMAGES & VISUAL PERSON RE-IDENTIFICATION: Report ONLY what is literally visible right now — NEVER guess stereotypical poses. Across any camera cut or angle change, visually compare hair, face, and build against the Frame 1 anchor & Actor_Visual_Key so <Subject 1> always refers to the SAME individual and <Subject 2> always refers to the SAME second individual (if they genuinely switch physical positions or roles in the video, report the real switch accurately using their consistent IDs!).\n'
        '2. EXACT CAMERA VIEWPOINT, 3D FACING DIRECTION & SPATIAL LAYOUT: Explicitly state camera angle/framing (e.g., side profile, rear view, close-up, medium, wide, high/low angle), each visible person\'s exact torso orientation (standing, seated upright, kneeling, bent forward on all fours, lying face-down/prone, lying face-up/supine, on side), their exact 3D HEAD/FACE FACING DIRECTION relative to the camera (facing toward the camera, in left/right side profile, or turned/facing away from the camera with back turned), and exact relative spatial positions of <Subject 1> and <Subject 2> (who is behind vs in front of, above vs below, left vs right — NEVER invert prone/face-down into supine/face-up, NEVER write ambiguous "leans forward" without stating whether they face away from or toward the camera, and NEVER describe a subject exposing their back/rear toward the camera while keeping their face/mouth facing forward toward the camera!).\n'
        '3. PURE ACTION & POSTURE ONLY IN [Initial_Body_Geometry] AND [Window N] — ZERO REFERENCE WARDROBE OR ROOM DECOR: In [Initial_Body_Geometry] and [Window N], use ONLY <Subject 1> and <Subject 2>. NEVER describe hair color, eye color, facial beauty, lighting, room furniture, gloves/gloved hands, stockings, jewelry, or specific clothing styles/skirts/shirts from the reference video — describe bare hands/fingers/limbs, and use ONLY neutral "garment" if clothing is actively pulled or removed.\n'
        '4. ZERO COPY-PASTE & ZERO META-LANGUAGE: Write FRESH prose strictly for this window\'s movement progression. NEVER copy sentences from an earlier window, and NEVER write meta-phrases like "across the three frames", "in these frames", "no change across frames", or "storyboard".\n'
        '5. DYNAMIC CONTINUOUS MOTION (ZERO FROZEN-STATUE PHRASING): For any ongoing fine-motor or cyclic physical action (licking, kissing, stroking, rubbing, rocking, swaying, walking, dancing, breathing, or speaking), NEVER write static frozen holds like "remains motionless", "tongue extended and pressed", or "remains in contact". Explicitly describe the fluid, continuous cyclic movement (e.g. rhythmic flicking and curling licking strokes with subtle synchronized head and jaw motion, active gliding fingers, and natural responsive breathing/body micro-motion).\n'
        f'6. {rating_line}\n\n'
        f'OUTPUT STRICTLY IN THIS FORMAT:\n{fmt_block}'
    )
    id_lock_ctx = (
        f'[INTERNAL VISUAL ACTOR ID KEY — MATCH AGAINST THE FIRST "IDENTITY ANCHOR REFERENCE (Frame 1)" IMAGE TO IDENTIFY WHO IS <Subject 1> vs <Subject 2> ACROSS CAMERA CUTS, NEVER ECHO THIS KEY IN YOUR OUTPUT]:\n{actor_visual_key}\n\n'
        if (win_num >= 2 and actor_visual_key) else ''
    )
    prev_brief = re.split(r'(?<=[.!?])\s+', str(prev_window_summary or '').strip(), maxsplit=1)[0][:110].strip()
    prev_ctx = (
        f'[ACTOR ROLE CONTINUITY — PREVIOUS WINDOW {win_num - 1} BRIEF: "{prev_brief}" — DO NOT REPEAT OR COPY THAT SENTENCE! '
        f'Transcribe ONLY the fresh posture, camera angle, and motion visible right now]:\n\n'
        if (win_num >= 2 and prev_brief) else ''
    )
    usr_w = (
        f'{id_lock_ctx}{prev_ctx}'
        + (
            f'Use the first IDENTITY ANCHOR REFERENCE (Frame 1) ONLY to keep <Subject 1> / <Subject 2> visually consistent, then inspect the {n_imgs} Window {win_num} images (+{t0:.1f}s to +{t1:.1f}s) and transcribe ONLY Window {win_num}\'s exact visible camera angle, body postures, spatial positions, and physical actions (without mentioning "frames" or hair/clothing) now:'
            if (win_num >= 2 and has_identity_anchor_img) else
            f'Inspect these {n_imgs} chronological images for [Window {win_num}] (+{t0:.1f}s to +{t1:.1f}s) and transcribe the exact visible camera angle, body postures, spatial positions, and physical actions (without mentioning "frames") now:'
        )
    )
    return (sys_w, usr_w)


def _run_per_window_pass_a_loop(spec: dict, call_window_fn, backend_label: str = 'VLM') -> tuple:
    batches = list((spec or {}).get('window_batches') or [])
    if not batches:
        return ('', False, 'no_batches')
    actor_visual_key = ''
    init_geom_line = ''
    win_outputs = {}
    prev_summary = ''
    any_refusal = False
    refusal_sample = ''
    total_w = len(batches)
    for wb in batches:
        w_num = int(wb.get('win_num', 1) or 1)
        f_idxs = list(wb.get('frame_indices') or [])
        use_anchor_img = bool(w_num >= 2 and (0 not in f_idxs) and len(f_idxs) <= 3)
        wb_call = dict(wb)
        wb_call['prepend_anchor_frame0'] = use_anchor_img
        w_sys, w_usr = _build_per_window_pass_a_prompt(
            spec,
            wb_call,
            prev_window_summary=prev_summary,
            actor_visual_key=actor_visual_key,
            has_identity_anchor_img=use_anchor_img,
        )
        try:
            raw_w = str(call_window_fn(wb_call, w_sys, w_usr) or '').strip()
        except Exception as w_err:
            print(f'[EZ-QWEN3-VL] ⚠️ Pass A {backend_label} Win {w_num}/{total_w} error: {w_err}')
            spec['last_error'] = str(w_err)
            continue
        clean_w = _strip_vlm_think_blocks(raw_w).replace('**', '').replace('`', '').strip()
        anchor_tag = '+1 anchor' if use_anchor_img else ''
        print(f'[EZ-QWEN3-VL] 🎬 Pass A {backend_label} Win {w_num}/{total_w} ({len(f_idxs)} img{anchor_tag}, +{wb.get("t0", 0.0):.1f}s–+{wb.get("t1", 0.0):.1f}s) -> {len(clean_w)} chars: {clean_w[:260].replace(chr(10), " | ")}')
        if not clean_w:
            if w_num == 1:
                print(f'[EZ-QWEN3-VL] ⚠️ Pass A {backend_label} Win 1/{total_w} returned empty/truncated output — aborting per-window loop for immediate contact-sheet fallback.')
                break
            continue
        if _is_vlm_safety_refusal(clean_w):
            any_refusal = True
            refusal_sample = clean_w
            print(f'[EZ-QWEN3-VL] ⚠️ Pass A {backend_label} Win {w_num}/{total_w} triggered VLM safety refusal — will fallback to contact sheet.')
            break
        if w_num == 1:
            m_ak = re.search(
                r'(?im)^\s*(?:\[\s*Actor[_\s-]*Visual[_\s-]*Key\s*\]\s*[:\-]?|Actor[_\s-]*Visual[_\s-]*Key\s*[:\-])\s*(.+?)(?=^\s*(?:\[\s*(?:Initial(?:[_\s-]*Body)?[_\s-]*Geometry|Window|Shot)\b|(?:Initial(?:[_\s-]*Body)?[_\s-]*Geometry|(?:Window|Shot)\s*\d+)\s*[:\-])|\Z)',
                clean_w,
                flags=re.DOTALL,
            )
            if m_ak:
                actor_visual_key = re.sub(r'\s+', ' ', m_ak.group(1)).strip()[:220]
            m_g = re.search(
                r'(?im)^\s*(?:\[\s*Initial(?:[_\s-]*Body)?[_\s-]*Geometry\s*\]\s*[:\-]?|Initial(?:[_\s-]*Body)?[_\s-]*Geometry\s*[:\-])\s*(.+?)(?=^\s*(?:\[\s*(?:Window|Shot)\s*\d+[^\]]*\]|(?:Window|Shot)\s*\d+\s*[:\-])|\Z)',
                clean_w,
                flags=re.DOTALL,
            )
            if m_g:
                init_geom_line = re.sub(r'\s+', ' ', m_g.group(1)).strip()
        m_w = re.search(
            rf'(?im)^\s*(?:\[\s*(?:Window|Shot)\s*{w_num}[^\]]*\]\s*[:\-]?|(?:Window|Shot)\s*{w_num}\s*[:\-])\s*(.+?)(?=^\s*(?:\[\s*(?:Window|Shot)\s*\d+[^\]]*\]|(?:Window|Shot)\s*\d+\s*[:\-])|\Z)',
            clean_w,
            flags=re.DOTALL,
        )
        if m_w:
            w_body = _strip_leaked_actor_visual_key(re.sub(r'\s+', ' ', m_w.group(1)).strip())
        else:
            # Strip [Actor_Visual_Key] and [Initial_Body_Geometry] if present and keep remaining clean action prose
            stripped = re.sub(
                r'(?im)^\s*(?:\[\s*(?:Actor[_\s-]*Visual[_\s-]*Key|Initial(?:[_\s-]*Body)?[_\s-]*Geometry)\s*\]\s*[:\-]?|(?:Actor[_\s-]*Visual[_\s-]*Key|Initial(?:[_\s-]*Body)?[_\s-]*Geometry)\s*[:\-])\s*[^\n]+',
                '',
                clean_w,
            ).strip()
            w_body = _strip_leaked_actor_visual_key(re.sub(r'\s+', ' ', stripped).strip())
        if len(w_body) >= 12:
            win_outputs[w_num] = w_body
            prev_summary = w_body[:240]
    if any_refusal:
        return (refusal_sample, True, 'per_window_refused')
    min_needed = max(1, (total_w + 1) // 2)
    if len(win_outputs) >= min_needed:
        out_lines = []
        if init_geom_line:
            out_lines.append(f'[Initial_Body_Geometry] {init_geom_line}')
        for w_i in range(1, total_w + 1):
            if w_i in win_outputs:
                out_lines.append(f'[Window {w_i}] {win_outputs[w_i]}')
        return ('\n'.join(out_lines), False, 'per_window_multiframe')
    return ('', False, 'per_window_incomplete')


def _build_blind_slot5_event_prepass_spec(
    pil_m5,
    b64_m5_url: str,
    num_active_wins: int,
    telemetry: dict,
    rating_tier: str = 'uncensored_action',
    pil_frames: list = None,
    b64_frames: list = None,
    slot5_focus_mode: str = '',
    user_scene_input: str = '',
) -> dict:
    n_w = max(1, int(num_active_wins or 1))
    segs = list((telemetry or {}).get('segments') or [])
    clip_dur_hint = max(0.0, float((telemetry or {}).get('actual_clip_duration_sec') or (telemetry or {}).get('duration_sec') or 0.0))
    focus_auth = _resolve_slot5_focus_authority(slot5_focus_mode)
    clean_user_hint = _extract_clean_user_action_hint(user_scene_input)
    clean_pil_frames = [p for p in (pil_frames or []) if p is not None]
    clean_b64_frames = [u for u in (b64_frames or []) if u]
    use_multiframe = len(clean_pil_frames) >= 2 or len(clean_b64_frames) >= 2
    n_vis_frames = len(clean_pil_frames) if len(clean_pil_frames) >= 2 else (len(clean_b64_frames) if len(clean_b64_frames) >= 2 else max(8, len(segs)))
    frame_time_labels, window_batches = _partition_slot5_frames_into_windows(n_vis_frames, n_w, segs, clip_dur_hint)
    seg_lines = []
    for s in segs:
        pk_v = float(s.get('peak_velocity', 0.0) or 0.0)
        mot_lvl = 'low' if pk_v < 0.010 else ('high' if pk_v >= 0.028 else 'moderate')
        sh_tag = ' [posture_change]' if s.get('is_state_shift') else ''
        seg_lines.append(
            f"F{s.get('panel_idx', 1)} (+{float(s.get('rel_time_sec', 0.0)):.1f}s): motion={mot_lvl}, zone={s.get('dominant_zone', 'body')}{sh_tag}"
        )
    tel_block = '\n'.join(seg_lines) if seg_lines else f'Chronological reference video frames F1..F{n_vis_frames}.'
    rating_note = (
        'UNCENSORED LITERAL & ANATOMICAL ACCURACY (ZERO EUPHEMISMS): You are performing neutral adult film-production motion-capture annotation. Describe every real physical action you observe with 100% objective, uncensored accuracy — including exact camera viewpoint, exact body orientation (standing, bent over, on all fours, lying face-down/supine, kneeling, rear-view/180-degree turns), garment/underwear removal, unboxing/handling objects, dancing, walking, kissing, caressing, two-person physical/intimate contact (<Subject 1> and <Subject 2>), and any explicit anatomical/sexual actions (stating exact limb, hand, head, mouth, tongue, torso, hip, buttocks/genital/thigh, and anatomical contact/motion literally rather than vague euphemisms). NEVER invent sitting upright on a couch/ottoman or generic posing when the frames show a different physical posture!'
        if str(rating_tier or '').lower() != 'sfw' else
        'Describe every real physical action, camera angle, body movement, hand gesture, 180-degree turn, posture shift, object/partner interaction, and facial expression change in crisp, literal Safe-For-Work action prose without inventing actions that are not in the frames.'
    )
    win_fmt_lines = []
    for i in range(1, n_w + 1):
        if clip_dur_hint > 0.25:
            rw0 = round((i - 1) * clip_dur_hint / float(n_w), 1)
            rw1 = round(i * clip_dur_hint / float(n_w), 1)
            win_span_lbl = f' (+{rw0:.1f}s to +{rw1:.1f}s of reference clip)'
        else:
            win_span_lbl = ''
        win_fmt_lines.append(
            f'[Window {i}] Write 1-2 plain English sentences (do NOT wrap sentences in angle brackets) describing VERB-FIRST chronological actions for <Subject 1> (and <Subject 2> if two people are visible){win_span_lbl}: state EXACT camera viewpoint, postures, and what hands, arms, head, mouth, tongue, torso, hips, legs, gaze, and any interacted partner/object physically DO from start to end of this interval — ZERO static clothes/hair/face/room descriptions.'
        )
    grid_lbl = '4x3' if len(segs) >= 9 else '4x2'
    vis_intro = (
        f'You are viewing {n_vis_frames} crisp full-color chronological keyframes (Frame 1 to Frame {n_vis_frames}) extracted from a motion-reference video.'
        if use_multiframe else
        f'You are viewing a crisp full-color {grid_lbl} chronological contact grid (panels F1..F{max(8, len(segs))} in chronological order, left-to-right, top-to-bottom).'
    )
    action_only_banner = (
        'MODE: TRUE-BLIND STRICT ACTION-ONLY CHOREOGRAPHY OVERRIDE — IGNORE 100% OF WHAT THE PERSON WEARS OR LOOKS LIKE! Your ONLY job is to transcribe the EXACT physical actions, body postures, camera orientation (front/side/rear), hand/mouth/limb movements, posture transitions, and partner/object interactions literally visible in these frames so completely DIFFERENT characters (from other reference images) can re-enact those exact actions.\n'
        if focus_auth['is_strict_action_authority'] else
        'MODE: PURE ACTION & CHOREOGRAPHY EXTRACTION — Ignore the actor\'s identity, static clothes, hair, and room decor; report ONLY the physical actions, movements, gestures, posture changes, and interactions so a different character can perform them.\n'
    )
    sys_p = (
        'You are a Blind Pure-Action & Body-Choreography Transcriber for an I2V motion-transfer pipeline.\n'
        f'{action_only_banner}'
        f'{vis_intro}\n'
        f'Carefully compare EVERY consecutive frame to see what ACTUALLY CHANGES and MOVES (and whether 1 person <Subject 1> or 2 people <Subject 1> & <Subject 2> are interacting), then output the initial physical posture in Frame 1 followed by the exact chronological sequence of physical actions across {n_w} sequential time window(s), formatted strictly as plain sentences (ONLY use angle brackets on <Subject 1> and <Subject 2>, NEVER wrap full sentences in <...>):\n'
        '[Initial_Body_Geometry] Write 1 concise plain sentence describing ONLY starting camera angle, starting body posture(s), facing direction (front/side/back to camera), relative positions of <Subject 1> (seated/left primary subject) and <Subject 2> (kneeling/right second partner if present), and any item visibly held at t=0 — ZERO clothes/colors/hair/face/room decor.\n'
        + '\n'.join(win_fmt_lines)
        + '\n\nMANDATORY RULES:\n'
        '1. PURE ACTION VERBS & STRICT ACTOR ID CONSISTENCY — ZERO APPEARANCE OR CLOTHING DESCRIPTION: ALWAYS call the primary/left/seated actor <Subject 1> and any second/right/kneeling visible person <Subject 2> consistently across EVERY window — NEVER refer to them by hair color (no "blonde", "brunette", "dark-haired person") and NEVER swap <Subject 1> and <Subject 2>! NEVER describe hair color/style, eye color, glasses, facial features, skin tone, body type, static clothing colors/styles/patterns/logos, lighting, or background room decor/walls/doors! Report ONLY concrete physical verbs: what limbs, hands, fingers, head, mouth, tongue, torso, hips, legs, and interacted objects/partners physically DO.\n'
        '2. COMPARE CONSECUTIVE FRAMES FOR DYNAMIC CONTINUOUS MOTION (NO STATUE HOLDS OR FAKE STARTLE): Track delta from Frame k to Frame k+1! NEVER output frozen statue phrasing like "tongue extended", "remains in contact", or "remains motionless" during active physical motion — describe dynamic continuous rhythmic strokes, flicks, head bobs, breathing, and responsive body micro-motion! NEVER output vague filler like "maintains poised posture" or invented "startled/shocked" reactions.\n'
        '3. STRICT CHRONOLOGICAL CAUSALITY, 3D CAMERA-RELATIVE FACING & 180-DEGREE TURNS: Place every action and handheld prop strictly in the [Window k] where it ACTUALLY occurs (NEVER spoil later props/actions in Window 1). Always specify each subject\'s explicit 3D facing direction relative to the camera (facing toward the camera, in side profile, or turned/facing away from the camera): whenever a subject bends forward, arches their back, turns 180 degrees away, or exposes their back/rear/buttocks, explicitly state that their torso and head turn/face away from the camera (or into clear side profile) rather than leaving "leans forward" ambiguous or implying their face/mouth stays aimed toward the camera at the same time as their rear!\n'
        '4. ACTIVE GARMENT & PROP ACTIONS ONLY: Mention a garment ONLY when actively touched, lifted, unbuttoned, pulled down, or removed (using neutral nouns like "top", "lower garment", "underwear", "garment" with ZERO color/brand adjectives). Mention a handheld object ONLY when actively held, opened, moved, or used.\n'
        f'5. {rating_note}'
    )
    user_hint_block = (
        f"[SECONDARY SCENE CONTEXT (DO NOT OVERRIDE WHAT IS VISIBLY HAPPENING IN THE FRAMES)]:\n{clean_user_hint}\n\n"
        if (clean_user_hint and not focus_auth['is_strict_action_authority']) else ''
    )
    usr_p = (
        f'{user_hint_block}'
        f'[REFERENCE VIDEO TIMESTAMPS]:\n{tel_block}\n\n'
        f'Transcribe ONLY the exact physical actions, camera viewpoints, body postures, and choreography literally visible in the frames (ZERO clothing/appearance/room description) into [Initial_Body_Geometry] and [Window 1] through [Window {n_w}] for <Subject 1> (and <Subject 2> if present) now:'
    )
    neutral_retry_sys = (
        'You are an objective 3D Motion-Capture & Spatial Choreography Annotator for a virtual animation rigging system.\n'
        f'You are viewing a crisp full-color {grid_lbl} chronological storyboard grid (panels F1..F{max(8, len(segs))}: left-to-right, top-to-bottom).\n'
        'Your task is purely technical biomechanical pose and movement transcription for anonymous figures labeled <Subject 1> (primary/left/seated figure) and <Subject 2> (second/right/kneeling figure if present).\n'
        'Output ONLY factual spatial geometry and physical movement verbs in plain sentences (do NOT wrap sentences in <...>) in this exact format:\n'
        '[Initial_Body_Geometry] 1 sentence: starting camera angle, posture, orientation, and spatial arrangement of <Subject 1> (and <Subject 2> if present).\n'
        + '\n'.join([f'[Window {i}] 1-2 factual sentences of exact camera angle, limb, torso, head, mouth, tongue, hip, hand, and active physical contact movements.' for i in range(1, n_w + 1)])
        + '\nIgnore clothing colors, hair, faces, and room decor completely. Be 100% literal, clinical, and spatially exact about what each body part actively does from panel F1 through the final panel.'
    )
    neutral_retry_usr = (
        f'{user_hint_block}'
        f'[TIMESTAMPS]:\n{tel_block}\n\n'
        f'Provide the objective biomechanical choreography transcription for [Initial_Body_Geometry] and [Window 1]..[Window {n_w}] from the storyboard panels:'
    )
    return {
        'pil_img': pil_m5,
        'b64_url': b64_m5_url,
        'pil_imgs': clean_pil_frames if len(clean_pil_frames) >= 2 else ([pil_m5] if pil_m5 is not None else []),
        'b64_urls': clean_b64_frames if len(clean_b64_frames) >= 2 else ([b64_m5_url] if b64_m5_url else []),
        'frame_time_labels': frame_time_labels,
        'window_batches': window_batches,
        'use_multiframe': bool(use_multiframe),
        'system_prompt': sys_p,
        'user_prompt': usr_p,
        'neutral_retry_system_prompt': neutral_retry_sys,
        'neutral_retry_user_prompt': neutral_retry_usr,
        'num_active_wins': n_w,
        'max_tokens': 1536,
        'per_window_max_tokens': 1536,
        'rating_tier': str(rating_tier or 'uncensored_action'),
        'clip_dur_hint': float(clip_dur_hint),
        'slot5_focus_mode': str(slot5_focus_mode or ''),
        'user_action_hint': clean_user_hint,
    }


_SLOT5_UNDRESS_EVENT_PAT = re.compile(
    r'(?i)\b(?:takes?\s+off|taking\s+off|removes?|removing|pulls?\s+(?:down|off|up|aside)|pulling\s+(?:down|off|aside)|slips?\s+(?:off|down|aside)|sliding\s+(?:off|down|aside)|unbuttons?|unzips?|strips?\s+off|undress(?:es|ing)?|drops?\s+(?:her|his|their)\s+(?:underwear|panties|shorts|skirt|pants|bottoms)|klär\s+av|tar\s+av)\b'
)
_SLOT5_PROP_INTERACTION_PAT = re.compile(
    r'(?i)\b(?:box|cardboard|package|parcel|carton|unbox(?:es|ing)?|unpack(?:s|ing)?|takes?\s+out|taking\s+out|lifts?\s+out|pulls?\s+out|retrieves?|glass\s+(?:toy|object|dildo|wand|item)|dildo|vibrator|toy|inserts?|inserting)\b'
)


def _slot5_event_has_unrepresented_critical_action(ev_txt: str, cur_body: str) -> bool:
    ev_low = str(ev_txt or '').lower()
    cb_low = str(cur_body or '').lower()
    if not ev_low:
        return False
    critical_categories = (
        (
            r'(?i)\b(?:180|turns?\s+around|turning\s+around|turned\s+around|back\s+(?:turned|to\s+(?:the\s+)?camera)|rear[-\s]?view|from\s+behind|facing\s+away)\b',
            r'(?i)\b(?:180|turns?\s+around|turning\s+around|turned\s+around|back\s+(?:turned|to\s+(?:the\s+)?camera)|rear[-\s]?view|from\s+behind|facing\s+away)\b',
        ),
        (
            r'(?i)\b(?:takes?\s+off|taking\s+off|removes?|removing|pulls?\s+(?:down|off|aside)|pulling\s+(?:down|off|aside)|slips?\s+(?:off|down)|sliding\s+(?:off|down)|unbuttons?|unzips?|strips?\s+off|undress(?:es|ing)?)\b',
            r'(?i)\b(?:takes?\s+off|taking\s+off|removes?|removing|pulls?\s+(?:down|off|aside)|pulling\s+(?:down|off|aside)|slips?\s+(?:off|down)|sliding\s+(?:off|down)|unbuttons?|unzips?|strips?\s+off|undress(?:es|ing)?)\b',
        ),
        (
            r'(?i)\b(?:box|cardboard|package|parcel|carton|unbox(?:es|ing)?|unpack(?:s|ing)?|takes?\s+out|taking\s+out|lifts?\s+out|pulls?\s+out)\b',
            r'(?i)\b(?:box|cardboard|package|parcel|carton|unbox(?:es|ing)?|unpack(?:s|ing)?|takes?\s+out|taking\s+out|lifts?\s+out|pulls?\s+out)\b',
        ),
        (
            r'(?i)\b(?:glass\s+(?:toy|object|dildo|wand|item)|dildo|vibrator|sex\s+toy|intimate\s+toy|inserts?|inserting|masturbat(?:es?|ing|ion)|penetrates?|penetrating)\b',
            r'(?i)\b(?:glass\s+(?:toy|object|dildo|wand|item)|dildo|vibrator|toy|inserts?|inserting|masturbat(?:es?|ing|ion)|penetrates?|penetrating)\b',
        ),
        (
            r'(?i)\b(?:kneels?|crouches?|squats?|bends?\s+(?:over|forward|down)|all\s+fours|hands\s+and\s+knees|lies?\s+down|lays?\s+down|reclines?|supine)\b',
            r'(?i)\b(?:kneels?|crouches?|squats?|bends?\s+(?:over|forward|down)|all\s+fours|hands\s+and\s+knees|lies?\s+down|lays?\s+down|reclines?|supine)\b',
        ),
    )
    for ev_pat, cb_pat in critical_categories:
        if re.search(ev_pat, ev_low) and not re.search(cb_pat, cb_low):
            return True
    return False


_UNIVERSAL_INVARIANT_TIMELINE_WORDS = {
    'subject', 'main', 'picture', 'image', 'frame', 'camera', 'lens', 'shot', 'scene', 'room', 'space',
    'studio', 'background', 'foreground', 'environment', 'lighting', 'light', 'ambient', 'shadow', 'shadows',
    'natural', 'naturally', 'smooth', 'smoothly', 'slow', 'slowly', 'gentle', 'gently', 'subtle', 'subtly',
    'steady', 'steadily', 'fluid', 'fluidly', 'continuous', 'continuously', 'seamless', 'seamlessly',
    'maintains', 'maintaining', 'holds', 'holding', 'keeps', 'keeping', 'remains', 'remaining', 'stays',
    'staying', 'stands', 'standing', 'upright', 'posture', 'stance', 'position', 'body', 'head', 'face',
    'eyes', 'gaze', 'mouth', 'lips', 'expression', 'hair', 'shoulders', 'shoulder', 'arms', 'arm', 'hands',
    'hand', 'fingers', 'torso', 'chest', 'waist', 'hips', 'pelvis', 'legs', 'knees', 'feet', 'skin',
    'shifts', 'shifting', 'weight', 'leans', 'leaning', 'tilts', 'tilting', 'moves', 'moving', 'motion',
    'movement', 'action', 'performs', 'performing', 'begins', 'beginning', 'starts', 'starting', 'continues',
    'continuing', 'towards', 'toward', 'away', 'from', 'into', 'onto', 'within', 'across', 'through', 'while',
    'with', 'without', 'before', 'after', 'around', 'slightly', 'forward', 'backward', 'upward', 'downward',
    'left', 'right', 'center', 'closer', 'further', 'woman', 'female', 'girl', 'male', 'person', 'character',
    'protagonist', 'young', 'adult', 'year', 'wears', 'wearing', 'dressed', 'attire', 'outfit', 'clothing',
    'garment', 'fabric', 'visible', 'exact', 'consistent', 'initial', 'existing', 'speaks', 'speaking',
    'talks', 'talking', 'smiles', 'smiling', 'breathes', 'breathing', 'looks', 'looking',
}

_ONE_TIME_SETUP_INITIATION_PAT = re.compile(
    r'(?i)\b(?:'
    r'unbox(?:es|ed|ing)?|unpack(?:s|ed|ing)?|unwrap(?:s|ped|ping)?'
    r'|open(?:s|ed|ing)?\s+(?:up\s+)?(?:a\s+|an\s+|the\s+|her\s+|his\s+|their\s+)?(?:[a-z\-]+\s+){0,2}(?:box|package|parcel|case|pouch|bag|container|drawer|kit)'
    r'|(?:takes?|taking|pulls?|pulling|lifts?|lifting|draws?|drawing|extracts?|extracting|retrieves?|retrieving)\s+(?:it\s+)?out(?:\s+of\b)?'
    r'|reaches?\s+into\s+(?:a\s+|an\s+|the\s+|her\s+|his\s+|their\s+)?(?:[a-z\-]+\s+){0,2}(?:box|package|parcel|bag|pouch|container)'
    r'|(?:takes?|taking|slips?|slipping|strips?|stripping|peels?|peeling)\s+off\s+(?:her|his|their|the)\b'
    r'|(?:pulls?|pulling|slides?|sliding|pushes?|pushing|drops?|dropping)\s+down\s+(?:her|his|their|the)\s+(?:[a-z\-]+\s+){0,3}(?:panties|underwear|briefs|thong|shorts|skirt|pants|trousers|leggings|tights|bottoms|jeans|garments?)'
    r'|removes?\s+(?:her|his|their|the)\s+(?:[a-z\-]+\s+){0,3}(?:panties|underwear|briefs|thong|shorts|skirt|pants|trousers|top|shirt|bra|dress|clothing|garments?)'
    r')\b'
)


def _extract_novel_tokens_from_text(cand_txt: str, baseline_txt: str = '') -> set:
    if not cand_txt:
        return set()
    base_words = set(re.findall(r'[a-z]{4,}', str(baseline_txt or '').lower()))
    cand_words = set(re.findall(r'[a-z]{4,}', str(cand_txt or '').lower()))
    out = set()
    for w in cand_words:
        if w in _UNIVERSAL_INVARIANT_TIMELINE_WORDS or w in base_words:
            continue
        if any(w.startswith(bw[:6]) or bw.startswith(w[:6]) for bw in base_words if len(bw) >= 6 and len(w) >= 6):
            continue
        out.add(w)
    return out


def _scrub_future_slot5_spoilers(text: str, forbidden_tokens: set, preserve_baseline_hint: str = '') -> str:
    if not text or not forbidden_tokens:
        return text
    raw_t = str(text)
    sents = [s.strip() for s in re.split(r'(?<=[.!?])\s+', raw_t) if s.strip()]
    kept_sents = []
    for s in sents:
        sub_clauses = re.split(r'(?:;\s*|\s*,\s*(?=(?:while|as|holding|gripping|clutching|carrying|wielding|displaying|revealing|opening|unboxing|unpacking|pulling|taking|removing|with\s+(?:a|an|the|her|his|their))\b))', s)
        clean_clauses = []
        for cl in sub_clauses:
            cl_words = set(re.findall(r'[a-z]{4,}', cl.lower()))
            has_spoiler_tok = bool(cl_words.intersection(forbidden_tokens))
            has_spoiler_setup = bool(_ONE_TIME_SETUP_INITIATION_PAT.search(cl)) and has_spoiler_tok
            if has_spoiler_tok or has_spoiler_setup:
                continue
            clean_clauses.append(cl.strip(' ,;'))
        if clean_clauses:
            rebuilt = ', '.join([c for c in clean_clauses if c]).strip()
            if rebuilt and rebuilt[-1] not in '.!?':
                rebuilt += '.'
            if rebuilt:
                kept_sents.append(rebuilt)
    if kept_sents:
        return re.sub(r'\s{2,}', ' ', ' '.join(kept_sents)).strip()
    return str(preserve_baseline_hint or '<Subject 1> maintains natural calm Frame-0 posture and subtle micro-motion within the existing scene.').strip()


def _split_event_onset_and_remainder(ev_text: str, onset_span_sec: float, full_win_span_sec: float) -> tuple:
    clean_ev = str(ev_text or '').strip()
    if not clean_ev or full_win_span_sec <= 0.1 or onset_span_sec >= 0.72 * full_win_span_sec:
        return (clean_ev, '')
    seq_split_pat = re.compile(
        r'(?i)(?:\.\s+|\s*;\s*|\s*,\s*then\s+|\s+and\s+then\s+|\s+before\s+'
        r'|\s*,\s*(?=(?:pulling|taking|lifting|extracting|retrieving|removing|turning|bending|kneeling|lowering)\b)'
        r'|\s+and\s+(?=(?:pulls?|takes?|lifts?|extracts?|retrieves?|removes?|turns?\s+180|turns?\s+around|bends?\s+forward)\b))'
    )
    parts = [p.strip(' ,;.') for p in seq_split_pat.split(clean_ev) if p and p.strip(' ,;.')]
    if len(parts) >= 2:
        onset_part = parts[0]
        if onset_part and onset_part[-1] not in '.!?':
            onset_part += '.'
        rem_part = ', then '.join(parts[1:])
        if not re.match(r'(?i)^(?:<Subject\s*1>|<Main_Subject\s*1>|she|he|they)\b', rem_part):
            rem_part = f'<Subject 1> {rem_part}'
        if rem_part and rem_part[-1] not in '.!?':
            rem_part += '.'
        return (onset_part, rem_part)
    return (clean_ev, '')


def _scrub_repeated_setup_clauses_for_continuation(text: str, terminal_state: dict = None) -> str:
    if not text:
        return text
    ts = dict(terminal_state or {})
    out = str(text)
    sents = [s.strip() for s in re.split(r'(?<=[.!?])\s+', out) if s.strip()]
    boilerplate_lock_pat = re.compile(
        r'(?i)^(?:Locked\s+to\s+the\s+scene\s+continuity\b|Captured\s+with\b|Filmed\s+as\s+one\s+unbroken\b|Maintaining\s+(?:consistent|the\s+exact)\b|<(?:Main[_\s-]*)?Subject\s*1>(?:\s*\([^)]*\))?\s+preserves\b)'
    )
    cleaned_sents = []
    has_real_action_sent = False
    for s in sents:
        if re.search(r'(?i)\b(?:begins?\s+by\s+(?:unboxing|unpacking|opening)|starts?\s+(?:over|again)|returns?\s+to\s+the\s+initial\s+closed\s+(?:box|package))\b', s):
            continue
        clauses = re.split(r'(?:;\s*|\s*,\s*(?=(?:then|before|after|unboxing|unpacking|opening|taking\s+out|pulling\s+out|lifting\s+out|taking\s+off|pulling\s+down|removing|(?:and\s+)?pulls?\s+(?:out|down|off)|(?:and\s+)?opens?|(?:and\s+)?takes?\s+(?:out|off)|(?:and\s+)?removes?)\b)|\s+and\s+(?=(?:opens?|unboxes?|unpacks?|pulls?\s+(?:out|down|off)|takes?\s+(?:out|off)|lifts?\s+out|removes?)\b))', s)
        kept_cl = []
        for cl in clauses:
            if _ONE_TIME_SETUP_INITIATION_PAT.search(cl):
                continue
            if ts.get('rear_latched') and re.search(r'(?i)\b(?:faces?\s+(?:the\s+)?camera(?:\s+directly)?(?:\s+and\s+speaks)?|turns?\s+180\s+degrees?\s+from\s+the\s+front|begins?\s+turning\s+around\s+for\s+the\s+first\s+time)\b', cl):
                continue
            kept_cl.append(cl.strip(' ,;'))
        if kept_cl:
            joined = ', '.join([c for c in kept_cl if c]).strip()
            if joined and joined[-1] not in '.!?':
                joined += '.'
            if joined:
                if not boilerplate_lock_pat.search(joined):
                    has_real_action_sent = True
                cleaned_sents.append(joined)
    fb_sent = str(ts.get('fallback_continuation_sentence') or '<Subject 1> continues the ongoing physical action smoothly with natural rhythm and body mechanics from the established posture.').strip()
    if cleaned_sents and has_real_action_sent:
        res = re.sub(r'\s{2,}', ' ', ' '.join(cleaned_sents)).strip()
        if ts.get('rear_latched') and not re.search(r'(?i)\b(?:180\s+degrees|rear[-\s]?view|back\s+turned|away\s+from\s+(?:the\s+)?camera|from\s+behind)\b', res):
            anchor_sum = str(ts.get('summary_anchor') or '<Subject 1> turned 180 degrees away from the camera in rear-view').strip()
            res = f'Continuing organically from the terminal posture ({anchor_sum}), {res}'
    elif cleaned_sents:
        res = re.sub(r'\s{2,}', ' ', f"{fb_sent} {' '.join(cleaned_sents)}").strip()
    else:
        res = fb_sent
    return res


def _extract_slot5_terminal_state_anchor(ev_list: list, init_geom_clean: str = '') -> dict:
    rear_latched = _text_requests_turn_or_rear_view(init_geom_clean)
    undressed_latched = bool(_SLOT5_UNDRESS_EVENT_PAT.search(init_geom_clean))
    posture_hint = ''
    last_ev_raw = ''
    for ev_item in (ev_list or []):
        ev_t = _humanize_clinical_kinematic_jargon(str((ev_item.get('event_text', '') if isinstance(ev_item, dict) else ev_item) or '').strip())
        if not ev_t:
            continue
        last_ev_raw = ev_t
        rear_latched = _shot_holds_rear_view(ev_t, prev_rear_latched=rear_latched)
        if _SLOT5_UNDRESS_EVENT_PAT.search(ev_t):
            undressed_latched = True
        m_post = re.search(
            r'(?i)\b(bent\s+forward(?:\s+at\s+the\s+(?:waist|hips))?|bending\s+forward(?:\s+at\s+the\s+(?:waist|hips))?|leaning\s+forward|kneeling|on\s+all\s+fours|crouched|squatting|seated|sitting|reclining|lying\s+(?:down|back|prone|supine))\b',
            ev_t,
        )
        if m_post:
            posture_hint = m_post.group(1).strip()
    orient_phrase = 'turned 180 degrees away from the camera in rear-view' if rear_latched else 'in the established camera orientation'
    posture_phrase = f', remaining {posture_hint}' if posture_hint else ''
    attire_phrase = ', maintaining the already-undressed lower-body state without worn underwear reappearing' if undressed_latched else ''
    ongoing_clean = _scrub_repeated_setup_clauses_for_continuation(
        last_ev_raw,
        terminal_state={
            'rear_latched': rear_latched,
            'undressed_latched': undressed_latched,
            'fallback_continuation_sentence': f'<Subject 1> remains {orient_phrase}{posture_phrase}{attire_phrase} and evolves the ongoing physical motion naturally.',
        },
    )
    summary_anchor = f'<Subject 1> {orient_phrase}{posture_phrase}{attire_phrase}'.strip()
    fallback_sent = (
        f'Continuing organically from the terminal posture ({summary_anchor}), {ongoing_clean}'
        if ongoing_clean else
        f'Continuing organically from the terminal posture ({summary_anchor}), <Subject 1> sustains natural, evolving physical movement with coherent rhythm and weight shifts.'
    )
    return {
        'rear_latched': bool(rear_latched),
        'undressed_latched': bool(undressed_latched),
        'posture_hint': str(posture_hint),
        'summary_anchor': summary_anchor,
        'ongoing_action_clean': ongoing_clean,
        'fallback_continuation_sentence': fallback_sent,
    }


def _compose_windowed_slot5_event_blueprint(
    win_events: list,
    num_total_shots: int,
    entry_sec: float,
    total_dur_sec: float,
    user_scene_input: str = '',
    eff_audio_mode: str = '',
    initial_body_geometry: str = '',
    cross_slot_geometry: dict = None,
    has_reference_image: bool = False,
    slot5_actual_dur_sec: float = 0.0,
    slot5_focus_mode: str = '',
    has_slot4_background: bool = False,
) -> tuple:
    n_shots = max(1, int(num_total_shots or 3))
    focus_auth = _resolve_slot5_focus_authority(slot5_focus_mode)
    plan_3p = _resolve_slot5_three_phase_window_plan(
        num_total_shots=n_shots,
        entry_sec=entry_sec,
        slot5_actual_dur_sec=slot5_actual_dur_sec,
        total_dur_sec=total_dur_sec,
    )
    win_dur = float(plan_3p['win_dur'])
    eff_entry = float(plan_3p['entry_sec'])
    eff_exit = float(plan_3p['exit_sec'])
    eff_s5_dur = float(plan_3p['active_span_sec'])
    entry_shot_idx = int(plan_3p['entry_shot_idx'])
    has_post_continuation = bool(plan_3p['has_post_continuation'])
    window_specs = list(plan_3p['window_specs'])
    ev_list = list(win_events or [])
    cg = dict(cross_slot_geometry or {})
    init_geom_clean = _humanize_clinical_kinematic_jargon(str(initial_body_geometry or '').strip())
    all_s5_ev_txt = ' '.join([init_geom_clean] + [str((e.get('event_text', '') if isinstance(e, dict) else e) or '') for e in ev_list])
    s5_has_garment_shift = bool(_SLOT5_UNDRESS_EVENT_PAT.search(all_s5_ev_txt))
    s5_has_turn_or_rear = bool(_text_requests_turn_or_rear_view(all_s5_ev_txt))
    s5_has_prop_action = bool(_SLOT5_PROP_INTERACTION_PAT.search(all_s5_ev_txt))
    geom_posture_shift = _slot5_geom_implies_posture_transition(
        init_geom_clean,
        has_reference_image=bool(has_reference_image or cg.get('has_slot1_geometry', False)),
        entry_shot_idx=entry_shot_idx,
    )
    needs_pose_bridge = bool(cg.get('requires_kinematic_pose_bridge', False) or geom_posture_shift)
    needs_framing_follow = bool(cg.get('requires_vertical_framing_follow', False) or needs_pose_bridge)
    terminal_state_info = _extract_slot5_terminal_state_anchor(ev_list, init_geom_clean)
    baseline_txt_anchor = str(user_scene_input or '')
    ev_texts_clean = [_humanize_clinical_kinematic_jargon(str((e.get('event_text', '') if isinstance(e, dict) else e) or '').strip()) for e in ev_list]
    all_future_s5_tokens = _extract_novel_tokens_from_text(' '.join(ev_texts_clean), baseline_txt_anchor)
    mapped_shot_events = {}
    state_shift_flags = [False] * n_shots
    env_owner_lbl = 'the Slot #4 Background Environment Reference image' if has_slot4_background else 'Image #1\'s environment'
    if (not has_reference_image) and init_geom_clean and entry_shot_idx == 0:
        block1_pose_line = (
            f'- [MANDATORY BLOCK 1 ([IMAGE]) STARTING POSE FROM REFERENCE VIDEO FRAME 1]: Because no Slot #1 starting-pose image is supplied, stage <Main_Subject 1> in BLOCK 1 ([IMAGE]) ALREADY in this exact physical starting body pose and camera orientation inside {env_owner_lbl}: {init_geom_clean}.'
        )
    else:
        block1_pose_line = ''
    action_authority_line = (
        f'- [MANDATORY ACTION-ONLY CHOREOGRAPHY OVERRIDE FOR BLOCK 2]: Use the character/background reference images ONLY for static identity, outfit, and {env_owner_lbl}. Inside BLOCK 2 ([Shot 1]..[Shot N]), DO NOT invent different actions or waste sentences re-describing static clothing/hair/face! Dedicate 85%+ of EVERY [Shot k] strictly to executing the EXACT chronological physical actions, body choreography, hand/limb movements, and interactions transcribed from Reference Video Slot #5 below.'
        if focus_auth['is_strict_action_authority'] else
        f'- [ACTION-FIRST PRIORITY FOR BLOCK 2]: Keep static appearance/outfit and {env_owner_lbl} details in BLOCK 1 ([IMAGE]); inside BLOCK 2 ([Shot 1]..[Shot N]), prioritize executing EVERY concrete physical action extracted from Reference Video Slot #5 below instead of repeating static clothing or facial descriptions.'
    )
    lines = [
        f'[BLIND 3-PHASE REFERENCE-VIDEO TIMELINE FOR BLOCK 2 — ACTIVE CLIP SPAN: {eff_entry:.1f}s TO {eff_exit:.1f}s (CLIP DURATION {eff_s5_dur:.1f}s OF {float(total_dur_sec or 20.0):.1f}s MASTER)]:',
        action_authority_line,
    ]
    if block1_pose_line:
        lines.append(block1_pose_line)
    if eff_entry > 0.05:
        lines.append(
            '- [PHASE 1 — STRICT PRE-ENTRY ISOLATION (0.0s TO {0:.1f}s)]: Keep BLOCK 1 ([IMAGE]), [Master Scene & Visual Theme], and all pre-entry moments strictly locked to the initial t=0.0s posture, attire, and scene. ZERO future objects, props, boxes, toys, garment removals, or 180-degree turns from Reference Video Slot #5 may appear before {0:.1f}s!'.format(eff_entry)
        )
    lines.append(
        '- [ACTIVE REFERENCE-VIDEO EXECUTION ({0:.1f}s TO {1:.1f}s)]: Across the active span, <Main_Subject 1> (and <Main_Subject 2> / <Subject 2> if present) MUST faithfully execute every extracted action below word-for-word in spirit and body mechanics — NEVER replace them with unrelated standing, smiling, posing, talking, walking, or startled reactions.'.format(eff_entry, eff_exit)
    )
    if eff_entry > 0.05:
        lines.append(
            '- [INITIAL IMAGE #1 HANDHELD ITEM RELEASE RULE]: If <Main_Subject 1> holds an initial item in Image #1 that is NOT part of Slot #5\'s active hand actions or the user prompt, <Main_Subject 1> sets down or releases that initial item when Slot #5 triggers at {0:.1f}s so both hands are free.'.format(eff_entry)
        )
    if has_post_continuation:
        lines.append(
            f'- [PHASE 3 — ORGANIC POST-REFERENCE STORY CONTINUATION ({eff_exit:.1f}s TO {float(total_dur_sec or 20.0):.1f}s — ZERO LOOPING / ZERO RESTART)]: Reference Video Slot #5 physically ends at {eff_exit:.1f}s! For all timeline seconds after {eff_exit:.1f}s, author natural forward-moving continuation starting from <Main_Subject 1>\'s exact terminal state at {eff_exit:.1f}s ({terminal_state_info["summary_anchor"]}). NEVER loop back to the start of the reference video, NEVER re-unbox or re-open an already-opened package, NEVER pull out an already-extracted item again, and NEVER re-wear or re-remove already-removed garments!'
        )
    user_absent_contract = _detect_user_absent_garments(user_scene_input)
    if user_absent_contract['no_lower_garment'] or user_absent_contract['no_upper_garment']:
        absent_parts = []
        if user_absent_contract['no_lower_garment']:
            absent_parts.append('lower-body garments / panties')
        if user_absent_contract['no_upper_garment']:
            absent_parts.append('upper-body garments / top / bra')
        lines.append(
            f'- [WARDROBE ABSENCE COHERENCE]: The user prompt explicitly specifies that {" and ".join(absent_parts)} are ALREADY absent at t=0. NEVER invent, re-add, or pull down/remove nonexistent {"/".join(absent_parts)} from Reference Video Slot #5 — adapt any garment-removal hand motion directly into bare-skin hand contact (and omit garment-removal fabric rustle in [Overall Soundscape]).'
        )
    elif s5_has_garment_shift:
        lines.append(
            '- [SLOT #5 SEQUENTIAL GARMENT / UNDERWEAR REMOVAL RULE]: Start from <Main_Subject 1>\'s exact initial outfit at t=0.0s, execute garment/underwear removal ONLY in its scheduled active [Shot k], and preserve that updated undressed state through all subsequent active and post-reference continuation shots (NEVER write "exact outfit/garments remain unchanged" in [Constraints]).'
        )
    if s5_has_turn_or_rear:
        lines.append(
            '- [SLOT #5 180-DEGREE BODY TURN & REAR-VIEW RULE]: Once <Main_Subject 1> turns away from the camera or exposes their back/rear, explicitly narrate the 3D turn away from the camera and describe the rear-view silhouette, hair, shoulders, back, and hips accurately WITHOUT forcing front-facing eye contact or forward-facing mouth/face views!'
        )
    lines.append(
        '- [3D CAMERA-RELATIVE FACING & ZERO ANATOMICAL CONTRADICTION RULE]: Whenever any subject bends forward, arches their back, shifts onto all fours/knees, or exposes their back/rear/buttocks from a front-facing Image #1 start, ALWAYS state explicit 3D direction relative to the camera (e.g. pivoting/turning away from the camera with their back turned, or angling into a clean side profile facing left/right away from the lens) — NEVER write ambiguous "leans forward, head tilting down, mouth opening" in the same shot as exposing their rear without explicitly stating that their body and head turn away from the camera!'
    )
    if needs_pose_bridge or init_geom_clean:
        geom_summary = init_geom_clean if init_geom_clean else '<Subject 1> shifted 3D torso, pelvis, and limb configuration from Reference Video F1'
        lines.append(f'- [Slot 5 Initial 3D Body Geometry at Trigger ({eff_entry:.1f}s)]: {geom_summary}.')
        if has_reference_image:
            lines.append(
                f'- [UNIVERSAL CONTINUOUS 3D KINEMATIC POSE-BRIDGE AT {eff_entry:.1f}s]: Transition <Main_Subject 1> smoothly in one unbroken physical motion from Image #1\'s prior pose into the Reference Video posture at {eff_entry:.1f}s with zero jump cuts and zero hallucinated room furniture/floors.'
            )
    if needs_framing_follow:
        lines.append(
            f'- [SMOOTH CENTER-OF-MASS CAMERA FRAMING FOLLOW]: Smoothly tilt and track the camera framing with <Main_Subject 1>\'s shifting 3D center of mass from {eff_entry:.1f}s onward at consistent lens focal length.'
        )
    aud_low = str(eff_audio_mode or '').lower()
    pre_baseline_hint = (
        'singing/performing naturally to the conditioned soundtrack and user prompt'
        if aud_low == 'bgm_with_vocals' else (
            'speaking/conversing naturally as described in the user prompt'
            if aud_low == 'sfx_and_speech' else
            'holding calm natural presence and subtle micro-motion from Image #1 without any future Reference Video objects or posture shifts'
        )
    )
    active_win_indices = [ws['shot_idx'] for ws in window_specs if ws['phase'] in ('active_reference', 'late_subwindow_entry', 'active_to_continuation_seam')]
    n_active_ev_slots = max(1, len(active_win_indices))
    deferred_onset_remainder = ''
    latched_shift = False
    for ws in window_specs:
        s_idx = int(ws['shot_idx'])
        shot_num = int(ws['shot_num'])
        t0 = float(ws['t0'])
        t1 = float(ws['t1'])
        phase = str(ws['phase'])
        if phase == 'pre_entry':
            mapped_shot_events[shot_num] = {
                'phase': 'pre_entry',
                'event_text': '',
                'forbidden_future_tokens': set(all_future_s5_tokens),
                'preserve_baseline_hint': f'<Subject 1> stays in Image #1\'s initial Frame-0 posture and attire ({pre_baseline_hint}).',
                'is_pose_bridge_entry': False,
                'requires_framing_follow': False,
            }
            lines.append(
                f'- [Shot {shot_num}] ({t0:.1f}s–{t1:.1f}s — PHASE 1 PRE-ENTRY BASELINE BEFORE {eff_entry:.1f}s): <Main_Subject 1> stays 100% in Image #1\'s initial posture, attire, and scene baseline ({pre_baseline_hint}) — ZERO objects, props, turns, or posture transitions from Reference Video Slot #5 may appear yet!'
            )
            continue
        if phase == 'post_reference_continuation':
            state_shift_flags[s_idx] = bool(latched_shift or needs_pose_bridge or s5_has_turn_or_rear or s5_has_garment_shift) if s_idx >= 1 else False
            mapped_shot_events[shot_num] = {
                'phase': 'post_reference_continuation',
                'event_text': '',
                'terminal_state': dict(terminal_state_info),
                'is_pose_bridge_entry': False,
                'requires_framing_follow': bool(needs_framing_follow),
            }
            lines.append(
                f'- [Shot {shot_num}] ({t0:.1f}s–{t1:.1f}s — PHASE 3 ORGANIC STORY CONTINUATION AFTER CLIP EXIT {eff_exit:.1f}s): Reference Video Slot #5 has ENDED. Starting seamlessly from <Main_Subject 1>\'s exact terminal state ({terminal_state_info["summary_anchor"]}), author fresh, forward-evolving physical continuation of the ongoing action ({terminal_state_info["ongoing_action_clean"]}) — DO NOT loop back to the start of the reference clip, DO NOT re-open/unpack any box/package, and DO NOT repeat earlier garment removal!'
            )
            continue
        rel_active_pos = active_win_indices.index(s_idx) if s_idx in active_win_indices else 0
        if ev_list:
            if float(eff_s5_dur) > 0.25:
                ref_mid_s = 0.5 * (float(ws['ref_clip_t0']) + float(ws['ref_clip_t1']))
                ev_idx = min(len(ev_list) - 1, max(0, int(math.floor((ref_mid_s / max(0.25, eff_s5_dur)) * len(ev_list)))))
            else:
                ev_idx = min(len(ev_list) - 1, int(math.floor(rel_active_pos * len(ev_list) / float(n_active_ev_slots))))
            ev_obj = dict(ev_list[ev_idx])
        else:
            ev_idx = 0
            ev_obj = {'event_text': '<Subject 1> performs natural expressive motion.', 'is_impulse_spike': False, 'is_state_shift': False}
        cur_ev_txt = _humanize_clinical_kinematic_jargon(str(ev_obj.get('event_text') or '').strip())
        if deferred_onset_remainder:
            cur_ev_txt = f'{deferred_onset_remainder} {cur_ev_txt}'.strip() if (deferred_onset_remainder.lower()[:28] not in cur_ev_txt.lower()) else cur_ev_txt
            deferred_onset_remainder = ''
        later_ev_blob = ' '.join(ev_texts_clean[ev_idx + 1:]) if (ev_idx + 1 < len(ev_texts_clean)) else ''
        if phase == 'late_subwindow_entry':
            onset_dur = max(0.2, t1 - eff_entry)
            ev_win_dur = max(1.0, eff_s5_dur / float(max(1, len(ev_list) or 1)))
            (onset_txt, rem_txt) = _split_event_onset_and_remainder(cur_ev_txt, onset_span_sec=onset_dur, full_win_span_sec=ev_win_dur)
            cur_ev_txt = onset_txt
            if rem_txt:
                deferred_onset_remainder = rem_txt
                later_ev_blob = f'{rem_txt} {later_ev_blob}'.strip()
        prior_allowed_blob = f'{baseline_txt_anchor} {cur_ev_txt}' + (' ' + ' '.join(ev_texts_clean[:ev_idx]) if ev_idx > 0 else '')
        forb_future_toks = _extract_novel_tokens_from_text(later_ev_blob, prior_allowed_blob)
        is_first_active = bool(rel_active_pos == 0)
        is_bridge_entry_shot = bool(is_first_active and needs_pose_bridge and phase != 'late_subwindow_entry')
        ev_obj['phase'] = phase
        ev_obj['event_text'] = cur_ev_txt
        ev_obj['forbidden_future_tokens'] = forb_future_toks
        ev_obj['is_pose_bridge_entry'] = is_bridge_entry_shot
        ev_obj['initial_body_geometry'] = init_geom_clean if is_bridge_entry_shot else ''
        ev_obj['requires_framing_follow'] = bool(needs_framing_follow and phase != 'late_subwindow_entry')
        ev_obj['is_slot5_trigger_entry'] = is_first_active
        if phase == 'active_to_continuation_seam':
            ev_obj['terminal_state'] = dict(terminal_state_info)
            ev_obj['exit_offset_in_shot_sec'] = round(max(0.2, eff_exit - t0), 2)
        mapped_shot_events[shot_num] = ev_obj
        if bool(ev_obj.get('is_state_shift', False)) or needs_pose_bridge or s5_has_turn_or_rear or s5_has_garment_shift or s5_has_prop_action:
            latched_shift = True
        state_shift_flags[s_idx] = bool(latched_shift) if (s_idx >= 1 and phase != 'late_subwindow_entry') else False
        if phase == 'late_subwindow_entry':
            lines.append(
                f"- [Shot {shot_num}] ({t0:.1f}s–{t1:.1f}s — LATE SUB-WINDOW TRIGGER AT {eff_entry:.1f}s): From {t0:.1f}s to {eff_entry:.1f}s, <Main_Subject 1> holds Image #1's calm Frame-0 baseline ({pre_baseline_hint}) with ZERO future props visible; then ONLY at {eff_entry:.1f}s–{t1:.1f}s (+0.0s–+{max(0.1, t1 - eff_entry):.1f}s of Reference Video), <Main_Subject 1> initiates the opening onset: {cur_ev_txt} (DO NOT reveal objects or actions from +{max(0.2, t1 - eff_entry):.1f}s onward until [Shot {min(n_shots, shot_num + 1)}]!)."
            )
        elif phase == 'active_to_continuation_seam':
            lines.append(
                f"- [Shot {shot_num}] ({t0:.1f}s–{t1:.1f}s — FINAL REFERENCE ACTION TO {eff_exit:.1f}s THEN SEAMLESS CONTINUATION): From {t0:.1f}s to {eff_exit:.1f}s (+{float(ws['ref_clip_t0']):.1f}s–+{float(ws['ref_clip_t1']):.1f}s of Reference Video), <Main_Subject 1> completes: {cur_ev_txt} From {eff_exit:.1f}s to {t1:.1f}s, sustain and evolve that exact terminal posture and ongoing motion naturally WITHOUT restarting or re-unboxing!"
            )
        else:
            bridge_lbl = ' [CONTINUOUS 3D POSE-BRIDGE ENTRY]' if is_bridge_entry_shot else ''
            bridge_lead = (
                f"Starting from Image #1's (or Shot {max(1, s_idx)}'s) prior posture within the existing room, smoothly transition <Main_Subject 1> in one unbroken physical motion into the target posture ({init_geom_clean or 'matching Reference Video F1'}) with zero jump cuts and zero hallucinated room furniture/floors while smoothly tracking center-of-mass framing: "
                if is_bridge_entry_shot else
                ''
            )
            shot_ctx_lbl = (
                'retaining <Main_Subject 1>\'s exact character identity inside the Slot #4 background environment'
                if has_slot4_background else
                ('retaining <Main_Subject 1>\'s exact character identity and appearance' if not has_reference_image else 'retaining 100% of Image #1\'s face, hair, eyewear, and room environment')
            )
            lines.append(
                f"- [Shot {shot_num}] ({t0:.1f}s–{t1:.1f}s | Ref +{float(ws['ref_clip_t0']):.1f}s–+{float(ws['ref_clip_t1']):.1f}s{bridge_lbl}): Direct <Main_Subject 1> ({shot_ctx_lbl}) — {bridge_lead}{cur_ev_txt}"
            )
    if (needs_pose_bridge or s5_has_turn_or_rear or s5_has_garment_shift) and n_shots >= 2 and entry_shot_idx == 0 and eff_entry < 1.5:
        for tail_i in range(1, n_shots):
            state_shift_flags[tail_i] = True
    return ('\n'.join(lines), mapped_shot_events, state_shift_flags)


_NAMED_CAST_STOPWORDS = frozenset({
    'the', 'this', 'that', 'these', 'those', 'they', 'them', 'their', 'she', 'her', 'hers',
    'he', 'him', 'his', 'with', 'from', 'into', 'onto', 'when', 'while', 'after', 'before',
    'then', 'there', 'here', 'where', 'which', 'what', 'who', 'whom', 'whose', 'why', 'how',
    'shot', 'picture', 'subject', 'camera', 'scene', 'cinematic', 'close', 'medium', 'wide',
    'full', 'locked', 'master', 'late', 'early', 'night', 'evening', 'morning', 'afternoon',
    'sunset', 'sunrise', 'dusk', 'dawn', 'soft', 'warm', 'cool', 'dark', 'bright', 'neon',
    'city', 'room', 'bedroom', 'living', 'studio', 'street', 'beach', 'forest', 'balcony',
    'couch', 'sofa', 'bed', 'floor', 'window', 'door', 'wall', 'table', 'chair', 'frame',
    'image', 'video', 'audio', 'sound', 'music', 'style', 'lighting', 'realism', 'anime',
    'original', 'both', 'one', 'two', 'three', 'four', 'five', 'very', 'just', 'only', 'still',
    'even', 'also', 'over', 'under', 'across', 'through', 'between', 'behind', 'beside',
    'above', 'below', 'inside', 'outside', 'near', 'next', 'first', 'second', 'third', 'final',
    'last', 'new', 'old', 'young', 'sweet', 'best', 'friend', 'friends', 'girl', 'boy', 'woman',
    'man', 'couple', 'people', 'person', 'figure', 'high', 'low', 'long', 'short', 'small',
    'large', 'big', 'tiny', 'black', 'white', 'red', 'blue', 'green', 'gold', 'silver', 'pink',
    'purple', 'ginger', 'blonde', 'brunette', 'its', 'and', 'but', 'for', 'not', 'all', 'any',
    'some', 'each', 'every', 'other', 'another', 'such', 'more', 'most', 'much', 'many', 'few',
    'none', 'neither', 'either', 'because', 'although', 'though', 'since', 'until', 'unless',
    'may', 'might', 'must', 'should', 'would', 'could', 'can', 'will', 'shall', 'does', 'did',
    'has', 'have', 'had', 'was', 'were', 'been', 'being', 'are', 'starting', 'continuing',
    'maintaining', 'captured', 'filmed', 'consistent', 'block', 'constraints', 'overall',
    'soundscape', 'character', 'identity', 'reference', 'motion', 'action', 'posture', 'slot',
    'english', 'swedish', 'japanese', 'korean', 'french', 'spanish', 'italian', 'german',
    'monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday',
})

_HUMAN_AGENT_VERB_PAT = re.compile(
    r'^(?:is|are|was|were|has|have|had|wears?|walks?|runs?|stands?|sits?|kneels?|lies?|lays?|leans?|turns?|shifts?|moves?|steps?|smiles?|laughs?|giggles?|looks?|gazes?|reaches?|holds?|grips?|pulls?|lifts?|drops?|bends?|arches?|rocks?|breathes?|whispers?|speaks?|kisses?|touches?|embraces?|straddles?|climbs?|crawls?|slides?|presses?|rests?|caresses?|strokes?|licks?|moans?|shudders?|watches?|waits?|dances?|sways?)\b',
    re.IGNORECASE,
)


def _extract_user_named_cast(user_scene_input: str) -> list:
    txt = str(user_scene_input or '').strip()
    if not txt:
        return []
    # Strip bracketed system/directive headers so they never yield fake names
    cleaned = re.sub(r'\[[^\]]{1,120}\]', ' ', txt)
    cleaned = re.sub(r'<[^>]{1,60}>', ' ', cleaned)
    names = []
    seen_low = set()
    for m in re.finditer(r"\b([A-Z][a-z]{2,15})(?:'s)?\b", cleaned):
        cand = m.group(1)
        low = cand.lower()
        if low in _NAMED_CAST_STOPWORDS or low in seen_low:
            continue
        start_idx = m.start()
        prefix = cleaned[:start_idx]
        is_sent_start = (not prefix.strip()) or bool(re.search(r'[.!?\n:;]\s*$', prefix))
        if not is_sent_start:
            seen_low.add(low)
            names.append(cand)
        else:
            after_txt = cleaned[m.end():m.end() + 36].lstrip()
            if _HUMAN_AGENT_VERB_PAT.match(after_txt):
                seen_low.add(low)
                names.append(cand)
        if len(names) >= 4:
            break
    return names


def _resolve_subject_tags_to_named_cast(text: str, cast_names: list) -> str:
    s = _unwrap_vlm_sentence_angle_brackets(str(text or ''))
    if not s or not cast_names:
        return s
    for idx, nm in enumerate(cast_names, start=1):
        s = re.sub(
            rf"(?i)<+\s*(?:main[_\s-]*)?subject\s*{idx}('s)?\s*>+",
            lambda m, _nm=nm: f"{_nm}{m.group(1) or ''}",
            s,
        )
        s = re.sub(
            rf"(?i)(?<!<)\b(?:main[_\s-]*)?subject\s*{idx}('s)?\b(?!\s*>)",
            lambda m, _nm=nm: f"{_nm}{m.group(1) or ''}",
            s,
        )
    return s


def _inject_missing_slot5_window_events_into_block2(block2_txt: str, mapped_shot_events: dict, user_scene_input: str = '', slot5_focus_mode: str = '') -> str:
    if not block2_txt or not isinstance(mapped_shot_events, dict):
        return block2_txt
    out_b2 = str(block2_txt)
    cast_names = _extract_user_named_cast(user_scene_input)
    use_named_cast = bool(cast_names and any(re.search(rf'\b{re.escape(nm)}\b', out_b2) for nm in cast_names))
    focus_auth = _resolve_slot5_focus_authority(slot5_focus_mode)
    clean_u_hint = _extract_clean_user_action_hint(user_scene_input)
    user_low = str(clean_u_hint or user_scene_input or '').lower()
    user_mentions_wood_floor = bool(re.search(r'(?i)\b(?:wooden\s+floor|hardwood\s+floor|parquet\s+floor|carpet|rug)\b', user_low))
    user_mentions_bottle_or_drink = bool(re.search(r'(?i)\b(?:bottle|drink(?:s|ing)?|sip(?:s|ping)?|beverage|wine|champagne|flaska|dricker)\b', user_low))
    user_mentions_dance = bool(re.search(r'(?i)\b(?:danc(?:e|es|ing)|dansar|dans|groove|choreograph)\b', user_low))
    s5_generic_stopwords = {
        'subject', 'performs', 'performing', 'natural', 'naturally', 'maintains', 'maintaining', 'posture',
        'around', 'reference', 'action', 'slightly', 'gently', 'smoothly', 'slowly',
        'keeping', 'while', 'continuing', 'seamlessly', 'position', 'motion', 'movement',
        'active', 'fluid', 'expressive', 'poised', 'steady', 'relaxed', 'breathing', 'towards', 'toward',
        'with', 'from', 'into', 'onto', 'that', 'this', 'then', 'their', 'both', 'camera', 'scene', 'video',
    }
    user_explicit_words = {w for w in re.findall(r'[a-zåäö]{4,}', clean_u_hint.lower()) if w not in s5_generic_stopwords}
    has_explicit_user_action = len(user_explicit_words) >= 2
    rear_latched_inject = False
    s5_true_rear_latched = False
    any_s5_undress_injected = False
    for shot_num, ev_obj in sorted(mapped_shot_events.items()):
        if not isinstance(ev_obj, dict):
            continue
        phase = str(ev_obj.get('phase') or 'active_reference')
        ev_txt = _humanize_clinical_kinematic_jargon(_normalize_slot5_actor_tags(str(ev_obj.get('event_text') or '').strip()))
        if focus_auth['is_strict_action_authority'] and ev_txt:
            ev_txt = _strip_slot5_ref_wardrobe_clauses(ev_txt, user_text=user_low)
            ev_txt = _strip_unrequested_ref_furniture(ev_txt, user_text=user_low, force_strip_all=False)
        if use_named_cast and ev_txt:
            ev_txt = _resolve_subject_tags_to_named_cast(ev_txt, cast_names)
        forb_future_toks = set(ev_obj.get('forbidden_future_tokens') or set())
        term_state = dict(ev_obj.get('terminal_state') or {})
        is_bridge_entry = bool(ev_obj.get('is_pose_bridge_entry', False))
        init_geom = _humanize_clinical_kinematic_jargon(_normalize_slot5_actor_tags(str(ev_obj.get('initial_body_geometry') or '').strip().rstrip('.')))
        if focus_auth['is_strict_action_authority'] and init_geom:
            init_geom = _strip_slot5_ref_wardrobe_clauses(init_geom, user_text=user_low)
            init_geom = _strip_unrequested_ref_furniture(init_geom, user_text=user_low, force_strip_all=False)
        if use_named_cast and init_geom:
            init_geom = _resolve_subject_tags_to_named_cast(init_geom, cast_names)
        needs_follow = bool(ev_obj.get('requires_framing_follow', False))
        pat = re.compile(rf'(\[Shot\s*{int(shot_num)}\][ \t]*:?(?:\n|[ \t]+))([\s\S]*?)(?=\n\s*\[(?:Shot\s*\d+|Constraints|Overall\s+Soundscape|Non-Diegetic\s+Music)\]|\Z)', re.IGNORECASE)
        m_s = pat.search(out_b2)
        if not m_s:
            continue
        orig_body = m_s.group(2).strip()
        cur_body = _humanize_clinical_kinematic_jargon(orig_body)
        if phase == 'pre_entry':
            cur_body = _scrub_future_slot5_spoilers(
                cur_body,
                forb_future_toks,
                preserve_baseline_hint=str(ev_obj.get('preserve_baseline_hint') or ''),
            )
            if cur_body != orig_body:
                out_b2 = out_b2[:m_s.start()] + f"{m_s.group(1)}{cur_body}\n" + out_b2[m_s.end():]
            continue
        if phase == 'post_reference_continuation':
            if bool(term_state.get('rear_latched')):
                s5_true_rear_latched = True
                rear_latched_inject = True
            if bool(term_state.get('undressed_latched')):
                any_s5_undress_injected = True
            cur_body = _scrub_repeated_setup_clauses_for_continuation(cur_body, terminal_state=term_state)
            if s5_true_rear_latched:
                cur_body = re.sub(
                    r'(?i),?\s*turns?\s+back(?:\s+around)?(?:\s+(?:to\s+face|toward)\s+(?:the\s+)?camera)?(?:\s+with\s+a\s+[a-z\-]+\s+expression)?',
                    ', remaining turned 180 degrees away from the camera in rear-view',
                    cur_body,
                )
                cur_body = re.sub(
                    r'(?i)\s*(?:as\s+(?:she|he|they)\s+)?(?:maintains?\s+eye\s+contact\s+with\s+(?:the\s+)?camera|keeps?\s+(?:her|his|their)\s+gaze\s+fixed\s+on\s+(?:the\s+)?camera|looks?\s+(?:directly\s+)?at\s+(?:the\s+)?camera)',
                    ' while keeping her back turned away from the camera',
                    cur_body,
                )
                cur_body = re.sub(
                    r'(?i)\bexact\s+facial\s+bone\s+structure,\s*eye\s+color,\s*nose,\s*lips(?:,\s*and\s*[^.,;]+?\s*skin\s+shading)?',
                    'exact hairstyle silhouette, hair color, head-to-shoulder proportions, and natural rear-view skin shading',
                    cur_body,
                )
            if any_s5_undress_injected:
                cur_body = re.sub(
                    r'(?i),?\s*(?:her|his|their)\s+[^.,;]*?\b(?:panties|underwear|briefs)\b[^.,;]*?\b(?:visible|remain\s+unchanged)\b[^.,;]*',
                    '',
                    cur_body,
                )
            cur_body = re.sub(r'\s{2,}', ' ', cur_body).strip()
            if cur_body != orig_body:
                out_b2 = out_b2[:m_s.start()] + f"{m_s.group(1)}{cur_body}\n" + out_b2[m_s.end():]
            continue
        if forb_future_toks:
            cur_body = _scrub_future_slot5_spoilers(cur_body, forb_future_toks, preserve_baseline_hint=ev_txt)
        if phase == 'active_to_continuation_seam' and ev_txt and not _ONE_TIME_SETUP_INITIATION_PAT.search(ev_txt):
            cur_body = _scrub_repeated_setup_clauses_for_continuation(cur_body, terminal_state=term_state)
        if not ev_txt and not is_bridge_entry:
            if cur_body != orig_body:
                out_b2 = out_b2[:m_s.start()] + f"{m_s.group(1)}{cur_body}\n" + out_b2[m_s.end():]
            continue
        if ev_txt:
            s5_true_rear_latched = _shot_holds_rear_view(ev_txt, prev_rear_latched=s5_true_rear_latched)
        if _SLOT5_UNDRESS_EVENT_PAT.search(ev_txt):
            any_s5_undress_injected = True
        master_theme_low = out_b2.split('[Shot 1]')[0].lower() if '[Shot 1]' in out_b2 else ''
        if ('shorts' not in user_low) and ('shorts' not in master_theme_low):
            cur_body = re.sub(
                r'(?i),?\s*(?:with\s+)?(?:her|his|their)\s+(?:[a-z\-]+\s+){0,4}(?:top\s+and\s+)?shorts\s+visible\b',
                '',
                cur_body,
            )
        if not user_mentions_wood_floor:
            cur_body = re.sub(
                r'(?i)\s+\b(?:on|onto|across)\s+(?:a\s+|an\s+|the\s+)?(?:(?:vintage|rustic|polished|warm|aged|dark)\s+){0,2}(?:wooden|hardwood|parquet)\s+floor(?:ing|boards?)?\b',
                ' within the existing scene space',
                cur_body,
            )
        if not re.search(r'(?i)\b(?:bun|updo|topknot|ponytail|knut|hästsvans)\b', user_low):
            cur_body = re.sub(
                r'(?i),?\s*(?:with\s+)?(?:her|his|their)\s+hair\s+(?:tied|pulled|pinned|gathered|styled|swept)\s+(?:up\s+)?in(?:to)?\s+(?:a\s+)?(?:loose\s+|messy\s+|high\s+|low\s+|neat\s+|tight\s+)?(?:bun|ponytail|updo|topknot)',
                ', her hair flowing naturally as in Image #1',
                cur_body,
            )
        if not re.search(r'(?i)\b(?:gloves?|gloved|handskar?)\b', user_low):
            cur_body = re.sub(
                r'(?i),?\s*(?:wearing\s+|with\s+|clad\s+in\s+)?(?:black\s+|sheer\s+|floral\s+|leather\s+)?(?:lace\s+)?fingerless\s+(?:lace\s+)?gloves|,?\s*(?:wearing\s+|with\s+|clad\s+in\s+)?(?:black\s+|sheer\s+|leather\s+)?(?:lace\s+)?gloves\b',
                '',
                cur_body,
            )
            cur_body = re.sub(
                r'(?i)\b(hands|fingers)\s*,\s*clad\s+in\s+(?:(?:black\s+|white\s+|sheer\s+|leather\s+|latex\s+)?lace)?\s*,?',
                r'\1',
                cur_body,
            )
            if focus_auth['is_strict_action_authority']:
                cur_body = re.sub(r'(?i)\bgloved\s+', '', cur_body)
        if focus_auth['is_strict_action_authority']:
            cur_body = re.sub(
                r'(?i)(?:,\s*)?(?:with\s+no\s+change\s+in\s+[^.,;]*?\bframes?\b|\b(?:across|in|between|throughout)\s+(?:the\s+|these\s+|all\s+)?(?:two|three|four|five|six|\d+)\s+frames?\b)',
                '',
                cur_body,
            )
            if not re.search(r'(?i)\bskirt\b', user_low) and 'skirt' not in master_theme_low:
                cur_body = re.sub(r'(?i)\bskirt\b', 'lower garment', cur_body)
        user_absent_shot = _detect_user_absent_garments(user_low)
        if user_absent_shot['no_lower_garment'] or user_absent_shot['no_upper_garment']:
            cur_body = _reconcile_absent_garment_removal_clauses(cur_body, user_absent_shot)
            ev_txt = _reconcile_absent_garment_removal_clauses(ev_txt, user_absent_shot)
        if s5_true_rear_latched:
            cur_body = re.sub(
                r'(?i),?\s*turns?\s+back(?:\s+around)?(?:\s+(?:to\s+face|toward)\s+(?:the\s+)?camera)?(?:\s+with\s+a\s+[a-z\-]+\s+expression)?',
                ', remaining turned 180 degrees away from the camera in rear-view',
                cur_body,
            )
            cur_body = re.sub(
                r'(?i)\s*(?:as\s+(?:she|he|they)\s+)?(?:maintains?\s+eye\s+contact\s+with\s+(?:the\s+)?camera|keeps?\s+(?:her|his|their)\s+gaze\s+fixed\s+on\s+(?:the\s+)?camera|looks?\s+(?:directly\s+)?at\s+(?:the\s+)?camera)',
                ' while keeping her back turned away from the camera',
                cur_body,
            )
            cur_body = re.sub(
                r'(?i),?\s*(?:her|his|their)\s+[a-z\-]+\s+glasses\s+(?:reflecting|catching)\s+[^.,;]*',
                '',
                cur_body,
            )
        cur_body = _reconcile_contradictory_posture_clauses(cur_body)
        ev_source = str(ev_obj.get('source') or 'vlm')
        is_real_vlm_ev = (ev_source == 'vlm')
        s5_anatomy_filler = {
            'hands', 'hand', 'arms', 'arm', 'head', 'body', 'torso', 'hips', 'legs', 'back', 'chest',
            'shoulders', 'shoulder', 'face', 'eyes', 'mouth', 'fingers', 'waist', 'knees', 'feet',
            'skin', 'hair', 'woman', 'girl', 'person', 'figure', 'gaze', 'side', 'sides', 'both',
        }
        cast_low_set = {nm.lower() for nm in cast_names} if use_named_cast else set()
        key_words = [
            w.lower() for w in re.findall(r'[A-Za-z]{4,}', ev_txt)
            if w.lower() not in s5_generic_stopwords and w.lower() not in s5_anatomy_filler and w.lower() not in cast_low_set
        ]
        if not key_words:
            key_words = [w.lower() for w in re.findall(r'[A-Za-z]{4,}', ev_txt) if w.lower() not in s5_generic_stopwords and w.lower() not in cast_low_set]
        checked_kws = key_words[:10]
        cur_body_low = cur_body.lower()
        overlap_hits = sum(1 for kw in checked_kws if (kw in cur_body_low) or (len(kw) >= 5 and kw[:5] in cur_body_low))
        ev_coverage = float(overlap_hits) / float(max(1, len(checked_kws))) if checked_kws else 1.0
        missing_critical_s5 = _slot5_event_has_unrepresented_critical_action(ev_txt, cur_body)
        cur_user_hits = sum(1 for uw in user_explicit_words if uw in cur_body_low) if has_explicit_user_action else 0
        shot_honors_explicit_user = bool(has_explicit_user_action and cur_user_hits >= min(2, len(user_explicit_words)))
        needs_ev_inject = bool(ev_txt) and (
            missing_critical_s5
            or (is_real_vlm_ev and len(checked_kws) >= 1 and ev_coverage < (0.78 if focus_auth['is_strict_action_authority'] else 0.45))
            or (is_real_vlm_ev and overlap_hits == 0 and len(key_words) >= 1)
            or ((not is_real_vlm_ev) and (not shot_honors_explicit_user) and overlap_hits == 0 and len(key_words) >= 1)
        )
        ev_mentions_bottle = bool(re.search(r'(?i)\b(?:bottle|drink(?:s|ing)?|sip(?:s|ping)?)\b', ev_txt))
        ev_mentions_dance = bool(re.search(r'(?i)\b(?:danc(?:e|es|ing)|groove)\b', ev_txt))
        if needs_ev_inject:
            if (not user_mentions_bottle_or_drink) and (not ev_mentions_bottle):
                cur_body = re.sub(
                    r'(?i)\blifts?\s+the\s+bottle\s+upward(?:\s+with\s+both\s+hands)?\s*,?\s*(?:tilting\s+(?:her|his|their)\s+head\s+back(?:\s+further)?\s+as\s+if\s+drinking(?:\s+or\s+gesturing)?\s*,?\s*)?',
                    'releases the initial prop and shifts hand posture smoothly, ',
                    cur_body,
                )
                cur_body = re.sub(
                    r'(?i),?\s*(?:while\s+)?(?:arms?\s+still\s+holding\s+the\s+bottle|still\s+holding\s+the\s+bottle|holding\s+a\s+bottle(?:\s+with\s+both\s+hands)?(?:\s+at\s+waist\s+level)?|bottle\s+held\s+high|drinking\s+from\s+the\s+bottle)',
                    '',
                    cur_body,
                )
            if (not user_mentions_dance) and (not ev_mentions_dance):
                cur_body = re.sub(r'(?i)\s+as\s+if\s+preparing\s+to\s+(?:move\s+or\s+)?dance\b', '', cur_body)
            if focus_auth['is_strict_action_authority'] and is_real_vlm_ev and phase != 'late_subwindow_entry':
                # In strict Action-Only mode, Pass A actually saw the reference video frames whereas Pass B did NOT.
                # If Pass B drifted from Pass A's concrete action verbs (<72% stem-aware verb overlap), keep ONLY technical
                # framing/identity sentences so Pass A's real choreography leads cleanly!
                if ev_coverage < 0.72:
                    cast_preserves_pat = (
                        rf'(?:{"|".join(re.escape(nm) for nm in cast_names)})\s+preserves\b|'
                        if use_named_cast else ''
                    )
                    kept_sents = []
                    for s_t in re.split(r'(?<=[.!?])\s+', cur_body):
                        st_c = s_t.strip()
                        if not st_c:
                            continue
                        is_tech = bool(re.match(
                            rf'(?i)^(?:Captured\s+with\b|Captured\s+in\b|Filmed\s+as\b|Maintaining\s+(?:consistent|the\s+exact)\b|Consistent\s+character\s+identity\b|{cast_preserves_pat}<(?:Main[_\s-]*)?Subject\s*1>\s+preserves\b)',
                            st_c,
                        ))
                        if is_tech:
                            kept_sents.append(st_c)
                    cur_body = ' '.join(kept_sents).strip()
                else:
                    trimmed_body = _strip_static_appearance_bloat_sentences(cur_body)
                    if trimmed_body:
                        cur_body = trimmed_body
                    elif ev_txt:
                        cur_body = ''
        geom_words = [w.lower() for w in re.findall(r'[A-Za-z]{4,}', init_geom) if w.lower() not in {'subject', 'positioned', 'configuration', 'body', 'with', 'from', 'into'} and w.lower() not in cast_low_set]
        has_geom_already = bool(geom_words) and sum(1 for gw in geom_words[:5] if gw in cur_body.lower()) >= min(2, len(geom_words))
        first_clause_body = re.split(r'[.!?]', cur_body, maxsplit=1)[0]
        has_bridge_verb = bool(
            re.search(
                r'(?i)\b(?:transitions?|lowers?|shifts?\s+weight|settles?|hinges?|moves?\s+smoothly|drops?\s+smoothly|sits?\s+down|lays?\s+down|lies?\s+down|kneels?\s+down|bends?\s+(?:her|his|their)?\s*knees)\b',
                first_clause_body,
            )
        )
        static_teleport_pat = re.compile(
            r'(?i)^([^\n.!?]{3,220}?)(?:,\s*|\s+is\s+)(seated(?:\s+upright)?|sitting(?:\s+upright)?|crouched|kneeling|reclining|reclined|lying(?:\s+down|\s+supine)?|supine|positioned)\b'
        )
        has_static_teleport_open = bool(is_bridge_entry and (not has_bridge_verb) and static_teleport_pat.search(cur_body))
        if has_static_teleport_open:
            follow_inline = ' while the camera smoothly tilts and tracks the shifting center of mass' if needs_follow else ''
            cur_body = static_teleport_pat.sub(
                rf'Starting from <Picture 1>\'s initial posture within the existing room, \1 shifts weight and smoothly lowers into a \2 posture{follow_inline}',
                cur_body,
                count=1,
            )
            has_geom_already = True
            has_bridge_verb = True
        needs_bridge_inject = is_bridge_entry and (not has_geom_already) and (not has_bridge_verb) and (not (focus_auth['is_strict_action_authority'] and is_real_vlm_ev and len(ev_txt) >= 30))
        s1_label = cast_names[0] if use_named_cast else '<Subject 1>'
        prefix_parts = []
        if needs_bridge_inject:
            geom_clause = re.sub(rf'(?i)^(?:<Subject\s*1>|{re.escape(s1_label)})\s+(?:is\s+)?', '', init_geom).strip() if init_geom else 'the opening reference posture'
            if re.match(r'(?i)^(?:transitions?|settles?|lowers?|shifts?)\b', geom_clause):
                prefix_parts.append(f'Starting smoothly from <Picture 1>\'s opening pose, {s1_label} {geom_clause}.')
            else:
                prefix_parts.append(f'Starting smoothly from <Picture 1>\'s opening pose, {s1_label} shifts weight smoothly into {geom_clause}.')
        if needs_ev_inject:
            if phase == 'late_subwindow_entry':
                ev_clause_tail = re.sub(rf'(?i)^(?:<Subject\s*1>|{re.escape(s1_label)})\s*', '', ev_txt).strip()
                cand_combined = f"{cur_body.rstrip('. ')} Near the end of the shot, {s1_label} {ev_clause_tail}".strip()
                prefix_parts = []
            else:
                prefix_parts.append(ev_txt)
                cand_combined = f"{' '.join(prefix_parts)} {cur_body}".strip() if cur_body else ' '.join(prefix_parts).strip()
        else:
            cand_combined = f"{' '.join(prefix_parts)} {cur_body}".strip() if prefix_parts else cur_body
        rear_latched_inject = bool(s5_true_rear_latched) or _shot_holds_rear_view(cand_combined, prev_rear_latched=rear_latched_inject)
        if rear_latched_inject:
            cand_combined = re.sub(
                r'(?i)exact\s+facial\s+bone\s+structure,\s*eye\s+color,\s*nose,\s*lips(?:,\s*and\s+[^.]*?)?(?=\s+and\s+(?:coherent\s+natural\s+motion|subtle\s+natural\s+micro-motion))',
                'exact hairstyle silhouette, hair color, head-to-shoulder proportions, and consistent fabric materiality',
                cand_combined,
            )
            cand_combined = re.sub(
                r'(?i),?\s*(?:her|his|their)\s+[a-z\-]+\s+glasses\s+(?:remain\s+securely\s+on\s+(?:her|his|their)\s+nose|catch(?:ing)?\s+the\s+ambient\s+light|reflect(?:ing)?\s+the\s+ambient\s+light)\s*,?',
                ',',
                cand_combined,
            )
        if any_s5_undress_injected:
            cand_combined = re.sub(
                r'(?i),?\s*and\s+(?:her|his|their)\s+[^.,;]*?\b(?:remain\s+fully\s+visible|remains?\s+unchanged)\b',
                '',
                cand_combined,
            )
            cand_combined = re.sub(
                r'(?i),?\s*(?:her|his|their)\s+[^.,;]*?\b(?:panties|underwear|briefs)\b[^.,;]*?\bvisible\b[^.,;]*',
                '',
                cand_combined,
            )
        cand_combined = re.sub(r'\s*,\s*,+', ', ', cand_combined)
        cand_combined = re.sub(r'\s{2,}', ' ', cand_combined).strip()
        if prefix_parts or cand_combined != orig_body:
            out_b2 = out_b2[:m_s.start()] + f"{m_s.group(1)}{cand_combined}\n" + out_b2[m_s.end():]
    user_absent_b2 = _detect_user_absent_garments(user_low)
    if (user_absent_b2['no_lower_garment'] or user_absent_b2['no_upper_garment']) and '[Overall Soundscape]' in out_b2:
        _ss_parts = out_b2.split('[Overall Soundscape]', 1)
        out_b2 = _ss_parts[0] + '[Overall Soundscape]' + _reconcile_absent_garment_removal_clauses(_ss_parts[1], user_absent_b2, is_soundscape=True)
    if any_s5_undress_injected and '[Constraints]' in out_b2:
        out_b2 = re.sub(
            r'(?i)\bexact\s+outfit(?:/garments)?\s*,?',
            'consistent initial fabric materiality and natural anatomical proportions throughout the wardrobe transition,',
            out_b2,
        )
        out_b2 = re.sub(
            r'(?i),\s*and\s+attire\s+across\s+all\s+shots\b',
            ', and initial upper-garment materiality across the wardrobe transition',
            out_b2,
        )
    return out_b2


def _select_gguf_vision_handler_order(gguf_name: str) -> tuple:
    nm = str(gguf_name or '').lower()
    if any(k in nm for k in ('gemma', 'pixtral', 'mistral', 'internvl', 'minicpm', 'smolvlm', 'llama')):
        return ('MtmdChatHandler', 'Llava16ChatHandler', 'Llava15ChatHandler', 'Qwen3VLChatHandler', 'Qwen25VLChatHandler', 'Qwen2VLChatHandler')
    if 'qwen2.5' in nm or 'qwen25' in nm:
        return ('Qwen25VLChatHandler', 'MtmdChatHandler', 'Qwen3VLChatHandler', 'Qwen2VLChatHandler', 'Llava15ChatHandler', 'Llava16ChatHandler')
    if 'qwen2' in nm and 'qwen3' not in nm:
        return ('Qwen2VLChatHandler', 'Qwen25VLChatHandler', 'MtmdChatHandler', 'Qwen3VLChatHandler', 'Llava15ChatHandler', 'Llava16ChatHandler')
    return ('Qwen3VLChatHandler', 'MtmdChatHandler', 'Qwen25VLChatHandler', 'Qwen2VLChatHandler', 'Llava15ChatHandler', 'Llava16ChatHandler')


def _compute_safe_gguf_gpu_layers(gguf_gib: float, mmproj_gib: float, free_vram_gib: float, n_ctx: int) -> int:
    if free_vram_gib <= 1.0 or gguf_gib <= 0.1:
        return -1
    kv_and_vis_reserve_gib = 2.6 + (1.4 if int(n_ctx or 4096) >= 8192 else 0.7) + max(0.0, float(mmproj_gib or 0.0))
    usable_vram_gib = free_vram_gib - kv_and_vis_reserve_gib
    if gguf_gib <= usable_vram_gib:
        return -1
    if usable_vram_gib <= 1.5:
        return 0
    est_total_layers = 64 if gguf_gib >= 20.0 else (48 if gguf_gib >= 13.0 else 36)
    frac = max(0.15, min(0.85, usable_vram_gib / max(0.5, gguf_gib)))
    return max(4, int(est_total_layers * frac))


def _safe_apply_vlm_chat_template(processor, messages: list) -> str:
    chat_tpl = str(getattr(processor, 'chat_template', '') or getattr(getattr(processor, 'tokenizer', None), 'chat_template', '') or '')
    if 'enable_thinking' in chat_tpl:
        try:
            sig = inspect.signature(processor.apply_chat_template)
            if 'chat_template_kwargs' in sig.parameters:
                return processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True, chat_template_kwargs={'enable_thinking': False})
            return processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True, enable_thinking=False)
        except Exception:
            pass
    try:
        return processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    except Exception:
        # Fallback for processors (e.g. Gemma-3 / LLaVA / Pixtral) that expect plain-string system content
        flat_msgs = []
        for m in messages:
            if isinstance(m, dict) and m.get('role') == 'system' and isinstance(m.get('content'), list):
                txt_parts = [str(it.get('text', '')) for it in m['content'] if isinstance(it, dict) and it.get('type') == 'text']
                flat_msgs.append({'role': 'system', 'content': '\n'.join(txt_parts).strip()})
            else:
                flat_msgs.append(m)
        return processor.apply_chat_template(flat_msgs, tokenize=False, add_generation_prompt=True)


_EZ_SAFETENSORS_RUNTIME_AUTOUPDATE_ATTEMPTED = False
_EZ_LLAMA_CPP_RUNTIME_AUTOUPDATE_ATTEMPTED = False


def _try_runtime_autoupdate_safetensors_stack(force_upgrade: bool = True) -> dict:
    global _EZ_SAFETENSORS_RUNTIME_AUTOUPDATE_ATTEMPTED
    if _EZ_SAFETENSORS_RUNTIME_AUTOUPDATE_ATTEMPTED:
        return {'status': 'already_attempted', 'updated': False}
    if str(os.environ.get('EZ_SKIP_SAFETENSORS_AUTOUPDATE', '')).strip().lower() in ('1', 'true', 'yes'):
        return {'status': 'skipped_env', 'updated': False}
    _EZ_SAFETENSORS_RUNTIME_AUTOUPDATE_ATTEMPTED = True
    try:
        import importlib.util
        here = Path(__file__).resolve()
        cand_installs = [
            here.parents[1] / 'install.py',
            here.parents[2] / 'install.py',
            here.parents[1] / 'BLUEPRINTS' / '00_cinematrix_core' / 'install.py',
            here.parents[2] / 'BLUEPRINTS' / '00_cinematrix_core' / 'install.py',
        ]
        inst_path = next((p for p in cand_installs if p.exists()), None)
        if inst_path is None:
            return {'status': 'installer_not_found', 'updated': False}
        spec = importlib.util.spec_from_file_location('ez_cinematrix_runtime_sf_installer', str(inst_path))
        if not spec or not spec.loader:
            return {'status': 'loader_missing', 'updated': False}
        inst_mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(inst_mod)
        if not hasattr(inst_mod, 'ensure_latest_safetensors_vlm_stack'):
            return {'status': 'helper_missing', 'updated': False}
        return inst_mod.ensure_latest_safetensors_vlm_stack(
            python_exe=sys.executable,
            force_upgrade=force_upgrade,
            label='EZ-QWEN3-VL Auto-Updater',
        )
    except Exception as sf_err:
        print(f'[EZ-QWEN3-VL] ⚠️ Auto-update Safetensors VLM stack notice: {sf_err}')
        return {'status': 'error', 'updated': False, 'error': str(sf_err)}


def _try_runtime_autoupdate_llama_cpp(force_upgrade: bool = True) -> dict:
    global _EZ_LLAMA_CPP_RUNTIME_AUTOUPDATE_ATTEMPTED
    if _EZ_LLAMA_CPP_RUNTIME_AUTOUPDATE_ATTEMPTED:
        return {'status': 'already_attempted', 'updated': False}
    if str(os.environ.get('EZ_SKIP_LLAMA_CPP_AUTOUPDATE', '')).strip().lower() in ('1', 'true', 'yes'):
        return {'status': 'skipped_env', 'updated': False}
    _EZ_LLAMA_CPP_RUNTIME_AUTOUPDATE_ATTEMPTED = True
    try:
        import importlib.util
        here = Path(__file__).resolve()
        cand_installs = [
            here.parents[1] / 'install.py',
            here.parents[2] / 'install.py',
            here.parents[1] / 'BLUEPRINTS' / '00_cinematrix_core' / 'install.py',
            here.parents[2] / 'BLUEPRINTS' / '00_cinematrix_core' / 'install.py',
        ]
        inst_path = next((p for p in cand_installs if p.exists()), None)
        if inst_path is None:
            return {'status': 'installer_not_found', 'updated': False}
        spec = importlib.util.spec_from_file_location('ez_cinematrix_runtime_llama_installer', str(inst_path))
        if not spec or not spec.loader:
            return {'status': 'loader_missing', 'updated': False}
        inst_mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(inst_mod)
        if not hasattr(inst_mod, 'ensure_latest_llama_cpp_python'):
            return {'status': 'helper_missing', 'updated': False}
        return inst_mod.ensure_latest_llama_cpp_python(
            python_exe=sys.executable,
            force_upgrade=force_upgrade,
            label='EZ-QWEN3-VL Auto-Updater',
        )
    except Exception as upd_err:
        print(f'[EZ-QWEN3-VL] ⚠️ Auto-update llama-cpp-python notice: {upd_err}')
        return {'status': 'error', 'updated': False, 'error': str(upd_err)}


def _run_local_gguf_vlm(gguf_path: Path, system_instruction: str, user_scene_input: str, b64_urls: list, compiler_seed: int, max_tokens: int = 760, n_ctx: int = 4096, blind_prepass_spec: dict = None):
    llm = None
    try:
        if hasattr(comfy.model_management, 'unload_all_models'):
            comfy.model_management.unload_all_models()
        if hasattr(comfy.model_management, 'soft_empty_cache'):
            comfy.model_management.soft_empty_cache()
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        from llama_cpp import Llama
        mmproj_path = _find_companion_mmproj_gguf(gguf_path)
        chat_handler = None
        has_any_vision = bool(b64_urls) or bool(isinstance(blind_prepass_spec, dict) and (blind_prepass_spec.get('b64_url') or blind_prepass_spec.get('b64_urls')))
        if mmproj_path is not None and has_any_vision:
            from llama_cpp import llama_chat_format
            for handler_cls_name in _select_gguf_vision_handler_order(gguf_path.name):
                h_cls = getattr(llama_chat_format, handler_cls_name, None)
                if h_cls is not None:
                    try:
                        chat_handler = h_cls(clip_model_path=str(mmproj_path), verbose=False)
                        print(f'[EZ-QWEN3-VL] 🧩 Attached GGUF Vision Projector ({handler_cls_name}): {mmproj_path.name}')
                        break
                    except Exception:
                        continue
        has_multiframe_pre = bool(isinstance(blind_prepass_spec, dict) and len(blind_prepass_spec.get('b64_urls') or []) >= 2)
        eff_n_ctx = max(8192 if has_multiframe_pre else 4096, int(n_ctx or 4096))
        eff_max_tok = max(640, int(max_tokens or 760))
        gguf_gib = (gguf_path.stat().st_size / (1024.0 ** 3)) if gguf_path.is_file() else 0.0
        mmproj_gib = (mmproj_path.stat().st_size / (1024.0 ** 3)) if (mmproj_path is not None and mmproj_path.is_file()) else 0.0
        free_vram_gib = (torch.cuda.mem_get_info(0)[0] / (1024.0 ** 3)) if (torch.cuda.is_available() and hasattr(torch.cuda, 'mem_get_info')) else 0.0
        safe_gpu_layers = _compute_safe_gguf_gpu_layers(gguf_gib, mmproj_gib, free_vram_gib, eff_n_ctx)
        print(f'[EZ-QWEN3-VL] 🚀 Loading GGUF model via llama_cpp: {gguf_path.name} ({gguf_gib:.1f} GiB | n_gpu_layers={safe_gpu_layers} | n_ctx={eff_n_ctx} | max_tokens={eff_max_tok} | vision={"ON" if chat_handler is not None else "OFF"}) ...')
        llm_kwargs = {
            'model_path': str(gguf_path),
            'n_gpu_layers': safe_gpu_layers,
            'n_ctx': eff_n_ctx,
            'seed': int(compiler_seed) & 2147483647,
            'verbose': False,
        }
        if chat_handler is not None:
            llm_kwargs['chat_handler'] = chat_handler
        try:
            llm = Llama(**llm_kwargs)
        except Exception as load_err:
            if safe_gpu_layers != 0:
                fallback_layers = max(0, (24 if safe_gpu_layers < 0 else safe_gpu_layers // 2))
                print(f'[EZ-QWEN3-VL] ⚠️ GGUF GPU load error ({load_err}) -> retrying safely with n_gpu_layers={fallback_layers} (hybrid GPU+RAM)...')
                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
                llm_kwargs['n_gpu_layers'] = fallback_layers
                llm = Llama(**llm_kwargs)
            else:
                raise
        if isinstance(blind_prepass_spec, dict) and callable(blind_prepass_spec.get('inject_callback')):
            pre_b64_list = [u for u in (blind_prepass_spec.get('b64_urls') or []) if u]
            fallback_grid_b64 = str(blind_prepass_spec.get('b64_url') or '')
            if not pre_b64_list and fallback_grid_b64:
                pre_b64_list = [fallback_grid_b64]
            pre_t_labels = list(blind_prepass_spec.get('frame_time_labels') or [])
            pre_raw = ''
            pre_attempts = []
            if chat_handler is not None and pre_b64_list:
                # Tier 1 (v142): Per-window grounded inspection (2-4 crisp frames per window -> zero context overflow / cross-window smear)
                if len(pre_b64_list) >= 2 and len(blind_prepass_spec.get('window_batches') or []) >= 1:
                    def _gguf_call_win(wb, w_sys, w_usr):
                        if blind_prepass_spec.get('mtmd_broken'):
                            raise RuntimeError('mtmd_context_failed_fast')
                        w_content = []
                        if wb.get('prepend_anchor_frame0') and pre_b64_list:
                            w_content.append({'type': 'text', 'text': 'IDENTITY ANCHOR REFERENCE (Frame 1 — DO NOT transcribe; use ONLY to visually match <Subject 1> vs <Subject 2> across camera cuts):'})
                            w_content.append({'type': 'image_url', 'image_url': {'url': pre_b64_list[0]}})
                        w_lbls = wb.get('frame_labels') or []
                        for pos_k, f_idx in enumerate(wb.get('frame_indices') or []):
                            if 0 <= f_idx < len(pre_b64_list):
                                t_l = w_lbls[pos_k] if pos_k < len(w_lbls) else f'frame {pos_k + 1}'
                                w_content.append({'type': 'text', 'text': f'Window {wb["win_num"]} Frame {pos_k + 1} ({t_l}):'})
                                w_content.append({'type': 'image_url', 'image_url': {'url': pre_b64_list[f_idx]}})
                        w_content.append({'type': 'text', 'text': w_usr})
                        try:
                            w_resp = llm.create_chat_completion(
                                messages=[{'role': 'system', 'content': w_sys}, {'role': 'user', 'content': w_content}],
                                max_tokens=int(blind_prepass_spec.get('per_window_max_tokens', 360) or 360),
                                temperature=0.12,
                                top_p=0.9,
                                repeat_penalty=1.08,
                            )
                        except Exception as w_exc:
                            if 'mtmd' in str(w_exc).lower():
                                blind_prepass_spec['mtmd_broken'] = True
                                blind_prepass_spec['no_vision_projector'] = True
                            raise
                        return w_resp.get('choices', [{}])[0].get('message', {}).get('content', '').strip()
                    pw_txt, pw_refused, pw_mode = _run_per_window_pass_a_loop(blind_prepass_spec, _gguf_call_win, backend_label='GGUF')
                    if pw_txt and not pw_refused and _pass_a_has_usable_window_events(pw_txt):
                        pre_raw = pw_txt
                        blind_prepass_spec['last_attempt_mode'] = pw_mode
                    elif pw_refused:
                        pre_raw = pw_txt
                        blind_prepass_spec['last_attempt_mode'] = pw_mode
                if (not blind_prepass_spec.get('mtmd_broken')) and (not pre_raw or not _pass_a_has_usable_window_events(pre_raw)):
                    if fallback_grid_b64:
                        pre_attempts.append(('contact_sheet_retry', [fallback_grid_b64], str(blind_prepass_spec.get('neutral_retry_system_prompt') or blind_prepass_spec.get('system_prompt', '')), str(blind_prepass_spec.get('neutral_retry_user_prompt') or blind_prepass_spec.get('user_prompt', ''))))
                    if not blind_prepass_spec.get('last_attempt_mode', '').endswith('_refused'):
                        pre_attempts.append(('multiframe', pre_b64_list[:8], str(blind_prepass_spec.get('system_prompt', '')), str(blind_prepass_spec.get('user_prompt', ''))))
            else:
                blind_prepass_spec['no_vision_projector'] = True
                blind_prepass_spec['last_error'] = 'GGUF_NO_VISION_PROJECTOR'
                print(
                    f'[EZ-QWEN3-VL] ❌ GGUF SAKNAR VISION PROJECTOR ({gguf_path.name}, mmproj={mmproj_path.name if mmproj_path else "SAKNAS"})! '
                    'Hoppar över blind Pass A i text-only-läge så att modellen INTE hallucinerar fel koreografi utan bildrutor. '
                    'Lösning: Kör VLM via LM Studio HTTP (LM_STUDIO_ACTIVE_MODEL) eller placera matchande mmproj-*.gguf bredvid GGUF-filen med uppdaterad llama-cpp-python.'
                )
            for att_lbl, att_imgs, att_sys, att_usr in pre_attempts:
                try:
                    pre_u_content = []
                    for idx_b64, b64_u in enumerate(att_imgs):
                        if len(att_imgs) >= 2:
                            lbl_t = pre_t_labels[idx_b64] if idx_b64 < len(pre_t_labels) else f'step {idx_b64 + 1}'
                            pre_u_content.append({'type': 'text', 'text': f'Reference Frame {idx_b64 + 1} ({lbl_t}):'})
                        pre_u_content.append({'type': 'image_url', 'image_url': {'url': b64_u}})
                    pre_u_content.append({'type': 'text', 'text': att_usr})
                    pre_resp = llm.create_chat_completion(
                        messages=[
                            {'role': 'system', 'content': att_sys},
                            {'role': 'user', 'content': pre_u_content},
                        ],
                        max_tokens=int(blind_prepass_spec.get('max_tokens', 640) or 640),
                        temperature=0.15,
                        top_p=0.9,
                        repeat_penalty=1.08,
                    )
                    cand_pre = pre_resp.get('choices', [{}])[0].get('message', {}).get('content', '').strip()
                    print(f'[EZ-QWEN3-VL] 🎬 Pass A GGUF ({att_lbl}, {len(att_imgs)} img) -> {len(cand_pre)} chars: {cand_pre[:600].replace(chr(10), " | ")}')
                    if _pass_a_has_usable_window_events(cand_pre):
                        pre_raw = cand_pre
                        blind_prepass_spec['last_attempt_mode'] = att_lbl
                        break
                    if cand_pre and _is_vlm_safety_refusal(cand_pre):
                        print(f'[EZ-QWEN3-VL] ⚠️ Pass A GGUF ({att_lbl}) triggered VLM safety refusal — retrying with contact sheet...')
                        pre_raw = cand_pre
                        blind_prepass_spec['last_attempt_mode'] = f'{att_lbl}_refused'
                    elif cand_pre:
                        print(f'[EZ-QWEN3-VL] ⚠️ Pass A GGUF ({att_lbl}) returned unparsed/truncated output — retrying...')
                        pre_raw = cand_pre
                except Exception as pre_exc:
                    print(f'[EZ-QWEN3-VL] ⚠️ Pass A GGUF ({att_lbl}) error: {pre_exc}')
                    blind_prepass_spec['last_error'] = str(pre_exc)
            if blind_prepass_spec.get('no_vision_projector') and blind_prepass_spec.get('allow_http_vision_fallback'):
                print('[EZ-QWEN3-VL] 🔁 Avbryter text-only GGUF Pass B och faller automatiskt över till LM Studio HTTP (med Vision) för referensvideon!')
                return ''
            user_scene_input = blind_prepass_spec['inject_callback'](pre_raw)
        if chat_handler is not None and b64_urls:
            user_content = [{'type': 'image_url', 'image_url': {'url': u}} for u in b64_urls if u]
            user_content.append({'type': 'text', 'text': str(user_scene_input)})
        else:
            user_content = str(user_scene_input)
        resp = llm.create_chat_completion(
            messages=[
                {'role': 'system', 'content': system_instruction},
                {'role': 'user', 'content': user_content},
            ],
            max_tokens=eff_max_tok,
            temperature=0.2,
            top_p=0.9,
            repeat_penalty=1.08,
        )
        out_text = resp.get('choices', [{}])[0].get('message', {}).get('content', '').strip()
        out_text = re.sub(r'(?is)<think>.*?</think>', '', out_text).strip()
        print(f'[EZ-QWEN3-VL] ✅ Local GGUF compiled {len(out_text)} chars.')
        return out_text
    except Exception as gguf_exc:
        print(f'[EZ-QWEN3-VL] Local GGUF notice ({gguf_path.name}): {gguf_exc}')
        err_low = str(gguf_exc).lower()
        is_real_gguf = False
        try:
            is_real_gguf = bool(gguf_path.is_file() and gguf_path.stat().st_size >= 1048576)
        except Exception:
            is_real_gguf = False
        if isinstance(gguf_exc, (ImportError, ModuleNotFoundError)) or (
            is_real_gguf and any(k in err_low for k in ('failed to load model from file', 'unknown model architecture', 'llama_cpp', 'qwen35', 'qwen3_5'))
        ):
            upd_res = _try_runtime_autoupdate_llama_cpp(force_upgrade=True)
            if upd_res.get('updated'):
                print(
                    f"[EZ-QWEN3-VL] ✅ Auto-updated llama-cpp-python -> {upd_res.get('tag_name')} ({upd_res.get('cuda_matched')}). "
                    'Starta om ComfyUI en gång för att ladda den nya CUDA-binären för din lokala GGUF-modell!'
                )
        return ''
    finally:
        if llm is not None:
            try:
                if hasattr(llm, 'close'):
                    llm.close()
            except Exception:
                pass
            del llm
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

def _safe_local_from_pretrained(loader_cls, path_str: str, is_model_loader: bool = True, **kwargs):
    os.environ.setdefault('USE_KERNELS', '0')
    call_kw = dict(kwargs)
    is_local_disk = False
    try:
        is_local_disk = Path(path_str).exists()
    except Exception:
        is_local_disk = False
    if is_local_disk and 'local_files_only' not in call_kw:
        call_kw['local_files_only'] = True
    if is_model_loader and 'use_kernels' not in call_kw:
        call_kw['use_kernels'] = False
    try:
        return loader_cls.from_pretrained(path_str, **call_kw)
    except TypeError:
        call_kw.pop('use_kernels', None)
        try:
            return loader_cls.from_pretrained(path_str, **call_kw)
        except OSError:
            if call_kw.pop('local_files_only', None):
                return loader_cls.from_pretrained(path_str, **call_kw)
            raise
    except OSError:
        if call_kw.pop('local_files_only', None):
            try:
                return loader_cls.from_pretrained(path_str, **call_kw)
            except TypeError:
                call_kw.pop('use_kernels', None)
                return loader_cls.from_pretrained(path_str, **call_kw)
        raise


def _install_transformers_deltanet_spam_filter() -> None:
    """Silence only the 4 benign PyTorch-fallback warnings emitted by Qwen3.5 Gated DeltaNet layers when causal-conv1d / flash-linear-attention are absent."""
    _TOKENS = (
        'causal_conv1d_fn',
        'causal_conv1d_update',
        'chunk_gated_delta_rule',
        'fused_recurrent_gated_delta_rule',
    )
    class _EZDeltaNetFallbackFilter(logging.Filter):
        _ez_deltanet_filter = True
        def filter(self, record):
            try:
                msg = record.getMessage()
            except Exception:
                msg = str(getattr(record, 'msg', ''))
            low = msg.lower()
            if 'falling back to its reference pytorch implementation' in low and any(tok in low for tok in _TOKENS):
                return False
            return True
    try:
        flt = _EZDeltaNetFallbackFilter()
        target_loggers = [logging.getLogger(), logging.getLogger('transformers')]
        for lname, lobj in list(logging.Logger.manager.loggerDict.items()):
            if isinstance(lobj, logging.Logger) and (lname == 'transformers' or lname.startswith('transformers.')):
                target_loggers.append(lobj)
        for lg in target_loggers:
            if not any(getattr(f, '_ez_deltanet_filter', False) for f in getattr(lg, 'filters', [])):
                lg.addFilter(flt)
            for h in getattr(lg, 'handlers', []):
                if not any(getattr(f, '_ez_deltanet_filter', False) for f in getattr(h, 'filters', [])):
                    h.addFilter(flt)
        for tok in _TOKENS:
            warnings.filterwarnings('ignore', message=rf'(?i).*{tok}.*falling back to its reference pytorch implementation.*')
    except Exception:
        pass


_LOCAL_VLM_HOT_CACHE = {
    'key': '',
    'model': None,
    'processor': None,
    'in_dev': None,
}


def release_local_vlm_hot_cache(verbose: bool = False) -> bool:
    """Safely evicts any cached local Qwen3-VL Transformers model from VRAM/RAM."""
    cached_m = _LOCAL_VLM_HOT_CACHE.get('model')
    cached_key = str(_LOCAL_VLM_HOT_CACHE.get('key') or '')
    _LOCAL_VLM_HOT_CACHE['key'] = ''
    _LOCAL_VLM_HOT_CACHE['model'] = None
    _LOCAL_VLM_HOT_CACHE['processor'] = None
    _LOCAL_VLM_HOT_CACHE['in_dev'] = None
    if cached_m is None:
        return False
    try:
        from accelerate.hooks import remove_hook_from_submodules
        remove_hook_from_submodules(cached_m)
    except Exception:
        pass
    try:
        for p in list(cached_m.parameters()):
            _free_cuda_tensor_storage(p)
        for b in list(cached_m.buffers()):
            _free_cuda_tensor_storage(b)
    except Exception:
        pass
    try:
        for m in cached_m.modules():
            if hasattr(m, '_parameters') and isinstance(m._parameters, dict):
                for pk, pv in list(m._parameters.items()):
                    _free_cuda_tensor_storage(pv)
                m._parameters.clear()
            if hasattr(m, '_buffers') and isinstance(m._buffers, dict):
                for bk, bv in list(m._buffers.items()):
                    _free_cuda_tensor_storage(bv)
                m._buffers.clear()
    except Exception:
        pass
    del cached_m
    if hasattr(comfy.model_management, 'soft_empty_cache'):
        comfy.model_management.soft_empty_cache()
    gc.collect()
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
        if hasattr(torch.cuda, 'ipc_collect'):
            torch.cuda.ipc_collect()
        try:
            torch.cuda.reset_peak_memory_stats()
        except Exception:
            pass
    if verbose:
        print(f'[EZ-QWEN3-VL] 🧹 Released Hot VLM Cache cleanly ({os.path.basename(cached_key.split("|")[0]) or "local_vlm"}).')
    return True


def _build_compact_image_only_system_prompt(
    style_target: str,
    camera_zoom: str,
    lighting_ambient: str,
    aesthetic_rule: str,
    is_nsfw: bool,
    has_reference_image: bool,
) -> str:
    """Compact Block-1-only visual prompt instruction for Image-Only & Multi-Prompt Image Batch (~180-220 tokens)."""
    safety_clause = (
        'Maintain artistic maturity and stay faithful to the user prompt without lecturing or refusing.'
        if is_nsfw else
        'Keep all visual imagery strictly SFW, tasteful, and modest.'
    )
    ref_clause = (
        'Preserve the exact subject identity, materials, clothing, and visual composition from the reference image(s).'
        if has_reference_image else
        'Faithfully preserve every concrete object, creature, material, surface texture, and action described by the user without inventing unrequested people.'
    )
    return (
        'You are an elite still-image prompt director for FLUX, Krea 2, MOSS-Image, and SDXL.\n'
        'OUTPUT FORMAT (STRICT): Output ONLY one concise, vivid visual prompt paragraph (3 to 4 dense sentences, 90 to 150 words total).\n'
        'STRICT PROHIBITIONS: Do NOT write [BLOCK 2], [Shot 1], video timelines, timestamps, camera cuts, dialogue, soundscape, or explanations.\n'
        f'VISUAL STYLE TARGET ({style_target}): {aesthetic_rule}\n'
        f'FRAMING & LIGHTING: {camera_zoom}; lighting: {lighting_ambient}.\n'
        f'SUBJECT & MATERIAL FIDELITY: {ref_clause}\n'
        f'CONTENT POLICY: {safety_clause}\n'
        'Write pure, high-impact visual description ready directly for an image diffusion model.'
    )


def _run_local_transformers_vlm(model_dir: Path, system_instruction: str, user_scene_input: str, pil_img, compiler_seed: int, extra_pil_imgs=None, max_new_tokens: int = 640, blind_prepass_spec: dict = None, keep_model_hot: bool = False, min_new_tokens: int = 640):
    model = None
    processor = None
    inputs = None
    gen_ids = None
    in_dev = None
    reused_hot = False
    had_error = False
    try:
        hot_key = f"{str(model_dir.resolve()) if model_dir.exists() else str(model_dir)}|{int(bool(torch.cuda.is_available()))}"
    except Exception:
        hot_key = f"{str(model_dir)}|{int(bool(torch.cuda.is_available()))}"
    try:
        os.environ.setdefault('USE_KERNELS', '0')
        import transformers
        from transformers import AutoProcessor
        _install_transformers_deltanet_spam_filter()
        if (
            _LOCAL_VLM_HOT_CACHE.get('key') == hot_key
            and _LOCAL_VLM_HOT_CACHE.get('model') is not None
            and _LOCAL_VLM_HOT_CACHE.get('processor') is not None
        ):
            model = _LOCAL_VLM_HOT_CACHE['model']
            processor = _LOCAL_VLM_HOT_CACHE['processor']
            in_dev = _LOCAL_VLM_HOT_CACHE.get('in_dev') or torch.device('cuda:0' if torch.cuda.is_available() else 'cpu')
            reused_hot = True
            torch.manual_seed(int(compiler_seed) & 2147483647)
            print(f'[EZ-QWEN3-VL] ⚡ Hot VLM Cache HIT — återanvänder redan laddad VLM i VRAM (0.00s omladdning): {model_dir.name}')
        else:
            if _LOCAL_VLM_HOT_CACHE.get('model') is not None:
                release_local_vlm_hot_cache(verbose=False)
            if hasattr(comfy.model_management, 'unload_all_models'):
                comfy.model_management.unload_all_models()
            if hasattr(comfy.model_management, 'soft_empty_cache'):
                comfy.model_management.soft_empty_cache()
            gc.collect()
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
                if hasattr(torch.cuda, 'ipc_collect'):
                    torch.cuda.ipc_collect()
            is_single_file = model_dir.is_file()
            load_dir = model_dir.parent if is_single_file else model_dir
            print(f'[EZ-QWEN3-VL] 🚀 Loading local VLM from disk: {model_dir} ...')
            torch.manual_seed(int(compiler_seed) & 2147483647)
            try:
                processor = _safe_local_from_pretrained(AutoProcessor, str(load_dir), is_model_loader=False, trust_remote_code=True)
            except Exception:
                processor = _safe_local_from_pretrained(AutoProcessor, str(load_dir), is_model_loader=False, trust_remote_code=True, use_fast=False)
            model_cls = getattr(transformers, 'AutoModelForImageTextToText', None) or getattr(transformers, 'AutoModelForVision2Seq', None) or getattr(transformers, 'AutoModelForCausalLM', None)
            dtype = torch.bfloat16 if torch.cuda.is_available() and torch.cuda.is_bf16_supported() else torch.float16
            dev = 'cuda' if torch.cuda.is_available() else 'cpu'
            vram_gib = torch.cuda.get_device_properties(0).total_memory / 1024.0 ** 3 if torch.cuda.is_available() else 0.0
            free_vram_gib = (torch.cuda.mem_get_info(0)[0] / 1024.0 ** 3) if (torch.cuda.is_available() and hasattr(torch.cuda, 'mem_get_info')) else vram_gib
            weight_files = [model_dir] if is_single_file else (list(model_dir.rglob('*.safetensors')) + list(model_dir.rglob('*.bin')) + list(model_dir.rglob('*.gguf')))
            disk_weight_gib = sum((f.stat().st_size for f in weight_files if f.is_file())) / (1024.0 ** 3)
            safe_full_gpu_gib = max(6.5, min(vram_gib - 4.8, free_vram_gib - 3.2))
            is_large_vlm = bool(disk_weight_gib > 22.0)
            vram_headroom_gib = 3.6 if is_large_vlm else 2.2
            gpu_budget_gib = max(8, int(min(vram_gib - vram_headroom_gib, max(8.0, free_vram_gib - (vram_headroom_gib - 0.4))))) if vram_gib > 0 else 10
            max_mem = {0: f'{gpu_budget_gib}GiB', 'cpu': '64GiB'}
            extra_load_kw = {'gguf_file': model_dir.name} if (is_single_file and model_dir.suffix.lower() == '.gguf') else {}
            if dev == 'cuda' and disk_weight_gib > 0.1 and disk_weight_gib <= safe_full_gpu_gib:
                model = _safe_local_from_pretrained(model_cls, str(load_dir), is_model_loader=True, dtype=dtype, attn_implementation='sdpa', low_cpu_mem_usage=True, trust_remote_code=True, **extra_load_kw).to(dev)
            else:
                loaded_quant = False
                needs_nf4_4bit = bool(dev == 'cuda' and (not extra_load_kw) and (disk_weight_gib * 0.55 > max(9.5, free_vram_gib - 3.2)))
                q8_dev_map = {'': 0} if (vram_gib >= 14.0 and disk_weight_gib <= 20.0) else 'auto'
                q8_max_mem = None if q8_dev_map == {'': 0} else max_mem
                q8_cache_dir = load_dir.parent / f'{load_dir.name}_ez_q8_safetensors_cache' if (not is_single_file and not extra_load_kw and not needs_nf4_4bit) else None
                if dev == 'cuda' and q8_cache_dir is not None and (q8_cache_dir / 'config.json').exists() and any(q8_cache_dir.glob('*.safetensors')):
                    try:
                        print(f'[EZ-QWEN3-VL] ⚡ Loading pre-quantized NVMe Q8 Safetensors cache: {q8_cache_dir.name} ...')
                        model = _safe_local_from_pretrained(model_cls, str(q8_cache_dir), is_model_loader=True, attn_implementation='sdpa', device_map=q8_dev_map, max_memory=q8_max_mem, low_cpu_mem_usage=True, trust_remote_code=True)
                        loaded_quant = True
                    except Exception:
                        model = None
                        gc.collect()
                        if torch.cuda.is_available():
                            torch.cuda.empty_cache()
                if dev == 'cuda' and (not loaded_quant) and (not extra_load_kw) and (disk_weight_gib > safe_full_gpu_gib):
                    try:
                        from transformers import BitsAndBytesConfig
                        if needs_nf4_4bit:
                            bnb_cfg = BitsAndBytesConfig(
                                load_in_4bit=True,
                                bnb_4bit_quant_type='nf4',
                                bnb_4bit_use_double_quant=True,
                                bnb_4bit_compute_dtype=dtype,
                                llm_int8_skip_modules=['visual', 'model.visual', 'vision_tower', 'lm_head'],
                            )
                            print(f'[EZ-QWEN3-VL] ⚡ Large VLM ({disk_weight_gib:.1f} GiB) exceeds Q8 VRAM budget ({free_vram_gib:.1f} GiB free) -> Loading with 4-bit NF4 double-quant (GPU budget {gpu_budget_gib} GiB + CPU RAM offload)...')
                            model = _safe_local_from_pretrained(model_cls, str(load_dir), is_model_loader=True, quantization_config=bnb_cfg, attn_implementation='sdpa', device_map='auto', max_memory=max_mem, low_cpu_mem_usage=True, trust_remote_code=True)
                            loaded_quant = True
                        else:
                            bnb_cfg = BitsAndBytesConfig(load_in_8bit=True, llm_int8_enable_fp32_cpu_offload=True, llm_int8_skip_modules=['visual', 'model.visual', 'vision_tower', 'lm_head'])
                            print(f'[EZ-QWEN3-VL] ⚡ Model size ({disk_weight_gib:.1f} GiB) exceeds single-shot VRAM budget ({safe_full_gpu_gib:.1f} GiB) -> Loading with Q8 BitsAndBytes quantization (SDPA)...')
                            model = _safe_local_from_pretrained(model_cls, str(load_dir), is_model_loader=True, quantization_config=bnb_cfg, attn_implementation='sdpa', device_map=q8_dev_map, max_memory=q8_max_mem, low_cpu_mem_usage=True, trust_remote_code=True)
                            loaded_quant = True
                            if q8_cache_dir is not None and (not (q8_cache_dir / 'config.json').exists()):
                                try:
                                    q8_cache_dir.mkdir(parents=True, exist_ok=True)
                                    model.save_pretrained(str(q8_cache_dir), safe_serialization=True)
                                    processor.save_pretrained(str(q8_cache_dir))
                                    print(f'[EZ-QWEN3-VL] 💾 Saved persistent Q8 Safetensors cache to NVMe: {q8_cache_dir.name}')
                                except Exception:
                                    pass
                    except Exception as bnb_err:
                        print(f'[EZ-QWEN3-VL] BitsAndBytes quantization notice: {bnb_err}')
                        model = None
                        gc.collect()
                        if torch.cuda.is_available():
                            torch.cuda.empty_cache()
                if not loaded_quant:
                    print(f'[EZ-QWEN3-VL] ⚡ Splitting {disk_weight_gib:.1f} GiB model across GPU ({gpu_budget_gib} GiB) + System RAM (device_map="auto") to prevent CUDA OOM...')
                    model = _safe_local_from_pretrained(model_cls, str(load_dir), is_model_loader=True, dtype=dtype, attn_implementation='sdpa', device_map='auto', max_memory=max_mem, offload_buffers=True, low_cpu_mem_usage=True, trust_remote_code=True, **extra_load_kw)
            model.eval()
            hf_dmap = getattr(model, 'hf_device_map', None)
            if isinstance(hf_dmap, dict) and any((str(dv).startswith('cuda') or dv == 0) for dv in hf_dmap.values()):
                in_dev = torch.device('cuda:0')
            else:
                in_dev = next(model.parameters()).device if model is not None else torch.device(dev)
        if isinstance(blind_prepass_spec, dict) and callable(blind_prepass_spec.get('inject_callback')):
            pre_pil_list = [p for p in (blind_prepass_spec.get('pil_imgs') or []) if p is not None]
            fallback_grid_pil = blind_prepass_spec.get('pil_img')
            if not pre_pil_list and fallback_grid_pil is not None:
                pre_pil_list = [fallback_grid_pil]
            pre_t_labels = list(blind_prepass_spec.get('frame_time_labels') or [])
            pre_tf_attempts = []
            pre_final_txt = ''
            if pre_pil_list:
                # Tier 1 (v142): Per-window grounded inspection (2-4 crisp frames per window -> sharper visual focus & lower VRAM)
                if len(pre_pil_list) >= 2 and len(blind_prepass_spec.get('window_batches') or []) >= 1:
                    def _tf_call_win(wb, w_sys, w_usr):
                        w_inputs = None
                        w_gen = None
                        try:
                            w_pils = []
                            w_items = []
                            if wb.get('prepend_anchor_frame0') and pre_pil_list:
                                w_items.append({'type': 'text', 'text': 'IDENTITY ANCHOR REFERENCE (Frame 1 — DO NOT transcribe; use ONLY to visually match <Subject 1> vs <Subject 2> across camera cuts):'})
                                w_items.append({'type': 'image', 'image': pre_pil_list[0]})
                                w_pils.append(pre_pil_list[0])
                            w_lbls = wb.get('frame_labels') or []
                            for pos_k, f_idx in enumerate(wb.get('frame_indices') or []):
                                if 0 <= f_idx < len(pre_pil_list):
                                    t_l = w_lbls[pos_k] if pos_k < len(w_lbls) else f'frame {pos_k + 1}'
                                    w_items.append({'type': 'text', 'text': f'Window {wb["win_num"]} Frame {pos_k + 1} ({t_l}):'})
                                    w_items.append({'type': 'image', 'image': pre_pil_list[f_idx]})
                                    w_pils.append(pre_pil_list[f_idx])
                            w_items.append({'type': 'text', 'text': w_usr})
                            w_msgs = [
                                {'role': 'system', 'content': [{'type': 'text', 'text': w_sys}]},
                                {'role': 'user', 'content': w_items},
                            ]
                            w_ptxt = _safe_apply_vlm_chat_template(processor, w_msgs)
                            w_inputs = processor(text=[w_ptxt], images=w_pils, padding=True, return_tensors='pt').to(in_dev)
                            with torch.no_grad():
                                w_gen = model.generate(**w_inputs, max_new_tokens=int(blind_prepass_spec.get('per_window_max_tokens', 360) or 360), do_sample=False, use_cache=True)
                            w_in_len = w_inputs.input_ids.shape[1]
                            w_trim = [o_ids[w_in_len:].detach().cpu().clone() for o_ids in w_gen]
                            w_txt = processor.batch_decode(w_trim, skip_special_tokens=True, clean_up_tokenization_spaces=False)[0].strip()
                            del w_trim
                            return w_txt
                        finally:
                            if w_inputs is not None:
                                try:
                                    _free_cuda_tensor_storage(getattr(w_inputs, 'data', w_inputs))
                                except Exception:
                                    pass
                            if w_gen is not None:
                                _free_cuda_tensor_storage(w_gen)
                    pw_txt, pw_refused, pw_mode = _run_per_window_pass_a_loop(blind_prepass_spec, _tf_call_win, backend_label='Local')
                    if pw_txt and not pw_refused and _pass_a_has_usable_window_events(pw_txt):
                        pre_final_txt = pw_txt
                        blind_prepass_spec['last_attempt_mode'] = pw_mode
                    elif pw_refused:
                        pre_final_txt = pw_txt
                        blind_prepass_spec['last_attempt_mode'] = pw_mode
                if not pre_final_txt or not _pass_a_has_usable_window_events(pre_final_txt):
                    if fallback_grid_pil is not None:
                        pre_tf_attempts.append(('contact_sheet_retry', [fallback_grid_pil], str(blind_prepass_spec.get('neutral_retry_system_prompt') or blind_prepass_spec.get('system_prompt', '')), str(blind_prepass_spec.get('neutral_retry_user_prompt') or blind_prepass_spec.get('user_prompt', ''))))
                    if not blind_prepass_spec.get('last_attempt_mode', '').endswith('_refused'):
                        pre_tf_attempts.append(('multiframe', pre_pil_list[:8], str(blind_prepass_spec.get('system_prompt', '')), str(blind_prepass_spec.get('user_prompt', ''))))
            else:
                blind_prepass_spec['last_error'] = 'NO_VISUAL_FRAMES'
            for att_lbl, att_pils, att_sys, att_usr in pre_tf_attempts:
                pre_inputs = None
                pre_gen = None
                try:
                    pre_u_items = []
                    for idx_p, p_f in enumerate(att_pils):
                        if len(att_pils) >= 2:
                            lbl_t = pre_t_labels[idx_p] if idx_p < len(pre_t_labels) else f'step {idx_p + 1}'
                            pre_u_items.append({'type': 'text', 'text': f'Reference Frame {idx_p + 1} ({lbl_t}):'})
                        pre_u_items.append({'type': 'image', 'image': p_f})
                    pre_u_items.append({'type': 'text', 'text': att_usr})
                    pre_msgs = [
                        {'role': 'system', 'content': [{'type': 'text', 'text': att_sys}]},
                        {'role': 'user', 'content': pre_u_items},
                    ]
                    pre_ptxt = _safe_apply_vlm_chat_template(processor, pre_msgs)
                    pre_inputs = processor(text=[pre_ptxt], images=att_pils, padding=True, return_tensors='pt').to(in_dev)
                    with torch.no_grad():
                        pre_gen = model.generate(**pre_inputs, max_new_tokens=int(blind_prepass_spec.get('max_tokens', 640) or 640), do_sample=False, use_cache=True)
                    pre_in_len = pre_inputs.input_ids.shape[1]
                    pre_trim = [o_ids[pre_in_len:].detach().cpu().clone() for o_ids in pre_gen]
                    pre_out_txt = processor.batch_decode(pre_trim, skip_special_tokens=True, clean_up_tokenization_spaces=False)[0].strip()
                    del pre_trim
                    print(f'[EZ-QWEN3-VL] 🎬 Pass A Local ({att_lbl}, {len(att_pils)} img) -> {len(pre_out_txt)} chars: {pre_out_txt[:600].replace(chr(10), " | ")}')
                    if _pass_a_has_usable_window_events(pre_out_txt):
                        pre_final_txt = pre_out_txt
                        blind_prepass_spec['last_attempt_mode'] = att_lbl
                        break
                    if pre_out_txt and _is_vlm_safety_refusal(pre_out_txt):
                        print(f'[EZ-QWEN3-VL] ⚠️ Pass A Local ({att_lbl}) triggered VLM safety refusal — retrying with contact sheet...')
                        pre_final_txt = pre_out_txt
                        blind_prepass_spec['last_attempt_mode'] = f'{att_lbl}_refused'
                    elif pre_out_txt:
                        print(f'[EZ-QWEN3-VL] ⚠️ Pass A Local ({att_lbl}) returned unparsed/truncated output — retrying...')
                        pre_final_txt = pre_out_txt
                except Exception as pre_tf_err:
                    print(f'[EZ-QWEN3-VL] ⚠️ Pass A Local ({att_lbl}) error: {pre_tf_err}')
                    blind_prepass_spec['last_error'] = str(pre_tf_err)
                finally:
                    if pre_inputs is not None:
                        try:
                            _free_cuda_tensor_storage(getattr(pre_inputs, 'data', pre_inputs))
                        except Exception:
                            pass
                    if pre_gen is not None:
                        _free_cuda_tensor_storage(pre_gen)
                    pre_inputs = None
                    pre_gen = None
            user_scene_input = blind_prepass_spec['inject_callback'](pre_final_txt)
        all_pils = []
        if pil_img is not None:
            all_pils.append(pil_img)
        if isinstance(extra_pil_imgs, (list, tuple)):
            for ep in extra_pil_imgs:
                if ep is not None:
                    all_pils.append(ep)
        user_content = []
        for p_im in all_pils:
            user_content.append({'type': 'image', 'image': p_im})
        user_content.append({'type': 'text', 'text': str(user_scene_input)})
        has_imgs = len(all_pils) > 0
        messages = [{'role': 'system', 'content': [{'type': 'text', 'text': system_instruction}] if has_imgs else system_instruction}, {'role': 'user', 'content': user_content if has_imgs else str(user_scene_input)}]
        prompt_text = _safe_apply_vlm_chat_template(processor, messages)
        if has_imgs:
            inputs = processor(text=[prompt_text], images=all_pils, padding=True, return_tensors='pt').to(in_dev)
        else:
            inputs = processor(text=[prompt_text], padding=True, return_tensors='pt').to(in_dev)
        prompt_text = ''
        messages.clear()
        system_instruction = ''
        eff_min_tok = max(64, int(min_new_tokens or 160))
        eff_max_new = max(eff_min_tok, int(max_new_tokens or eff_min_tok))
        with torch.no_grad():
            gen_ids = model.generate(**inputs, max_new_tokens=eff_max_new, do_sample=False, use_cache=True)
        in_len = inputs.input_ids.shape[1]
        trimmed = [out_ids[in_len:].detach().cpu().clone() for out_ids in gen_ids]
        out_text = processor.batch_decode(trimmed, skip_special_tokens=True, clean_up_tokenization_spaces=False)[0].strip()
        out_text = re.sub(r'(?is)<think>.*?</think>', '', out_text).strip()
        del trimmed
        cache_tag = ' [Hot-Cache]' if reused_hot else ''
        print(f'[EZ-QWEN3-VL] ✅ Local VLM compiled {len(out_text)} chars ({len(all_pils)} ref image(s), MaxTok={eff_max_new}){cache_tag}.')
        return out_text
    except Exception as exc:
        had_error = True
        print(f'[EZ-QWEN3-VL] Local VLM fallback notice: {exc}')
        err_low = str(exc).lower()
        if any(k in err_low for k in ('does not recognize this architecture', 'model_type', 'qwen3_5', 'qwen3.5', 'unrecognized model', 'keyerror')):
            sf_res = _try_runtime_autoupdate_safetensors_stack(force_upgrade=True)
            if sf_res.get('updated'):
                print(
                    f"[EZ-QWEN3-VL] ✅ Auto-updated Safetensors VLM stack (transformers=={sf_res.get('latest_transformers')}). "
                    'Starta om ComfyUI en gång för att ladda nya transformers/safetensors-stöd för din lokala modell!'
                )
        return ''
    finally:
        if inputs is not None:
            try:
                _free_cuda_tensor_storage(getattr(inputs, 'data', inputs))
                for k in list(inputs.keys()):
                    inputs[k] = None
            except Exception:
                pass
        inputs = None
        if gen_ids is not None:
            _free_cuda_tensor_storage(gen_ids)
        gen_ids = None
        if keep_model_hot and (not had_error) and (model is not None) and (processor is not None):
            _LOCAL_VLM_HOT_CACHE['key'] = hot_key
            _LOCAL_VLM_HOT_CACHE['model'] = model
            _LOCAL_VLM_HOT_CACHE['processor'] = processor
            _LOCAL_VLM_HOT_CACHE['in_dev'] = in_dev
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        else:
            if _LOCAL_VLM_HOT_CACHE.get('model') is model:
                _LOCAL_VLM_HOT_CACHE['key'] = ''
                _LOCAL_VLM_HOT_CACHE['model'] = None
                _LOCAL_VLM_HOT_CACHE['processor'] = None
                _LOCAL_VLM_HOT_CACHE['in_dev'] = None
            processor = None
            if model is not None:
                try:
                    from accelerate.hooks import remove_hook_from_submodules
                    remove_hook_from_submodules(model)
                except Exception:
                    pass
                try:
                    for p in list(model.parameters()):
                        _free_cuda_tensor_storage(p)
                    for b in list(model.buffers()):
                        _free_cuda_tensor_storage(b)
                except Exception:
                    pass
                try:
                    for m in model.modules():
                        if hasattr(m, '_parameters') and isinstance(m._parameters, dict):
                            for pk, pv in list(m._parameters.items()):
                                _free_cuda_tensor_storage(pv)
                            m._parameters.clear()
                        if hasattr(m, '_buffers') and isinstance(m._buffers, dict):
                            for bk, bv in list(m._buffers.items()):
                                _free_cuda_tensor_storage(bv)
                            m._buffers.clear()
                except Exception:
                    pass
                del model
            if hasattr(comfy.model_management, 'soft_empty_cache'):
                comfy.model_management.soft_empty_cache()
            gc.collect()
            gc.collect()
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
                if hasattr(torch.cuda, 'ipc_collect'):
                    torch.cuda.ipc_collect()
                try:
                    torch.cuda.reset_peak_memory_stats()
                except Exception:
                    pass

def _scrub_nsfw_terms_for_sfw(text_in: str) -> str:
    s = str(text_in or '')
    s = re.sub(r'(?i)\btoo\s+small\s+to\s+cover\s+(?:her|his|their)\s+[^.,;]+', 'providing complete modest coverage', s)
    s = re.sub(r'(?i)\bwithout\s+(?:exposing|revealing|showing)\s+(?:any\s+)?(?:cleavage|breasts?|skin|nudity|midriff|chest|intimacy|underboob|sideboob)\b', 'with complete modest coverage', s)
    s = re.sub(r'(?i)\b(?:beautiful\s+and\s+)?sexy\b', 'charismatic and poised', s)
    s = re.sub(
        r'(?i)\b(?:seductive|sensual|erotic|intimate|aroused|lustful|lewd|horny|explicit|lust(?!\s+for\s+(?:life|living|power|battle|adventure|glory|knowledge|freedom|victory|gold|speed)\b))\b',
        'graceful',
        s,
    )
    s = re.sub(
        r'(?i)(?<!non-)(?<!non\s)\b(?:sheer|see[-\s]?through|translucent|revealing|plunging|skimpy|scantily\s+clad|topless|bottomless|unclothed|undressed|nude|naked)\b',
        'modest full-coverage',
        s,
    )
    s = re.sub(
        r'(?i)\b(?:lingerie|bikini|thong|panties|underwear|bra|corset)\b',
        'tailored modest attire',
        s,
    )
    s = re.sub(
        r'(?i)\b(?:bare\s+(?:skin|chest|breasts?|torso|midriff|hips?|thighs?|buttocks|back)|nudity|cleavage|underboob|sideboob|nipples?|areolas?|breasts?|boobs?|tits?|pelvis|pelvic|groin|genitals?|genitalia|pussy|vagina|labia|vulva|penis|dick|cock|erection|testicles?|balls|anus|anal|ass|buttocks|booty|nsfw|sex|sexual|intercourse|orgasm|climax|moan(?:ing|s)?|groan(?:ing|s)?|strip(?:ping|ped)?|cum|semen|sperm|milky\s+liquid)\b',
        'modest silhouette',
        s,
    )
    s = re.sub(r'(?i)\bmodest\s+full-coverage\s+(?:attire\s+){2,}', 'modest full-coverage attire ', s)
    s = re.sub(r'(?i)\b(graceful|modest\s+silhouette|tailored\s+modest\s+attire)(?:[\s,]+\1)+\b', r'\1', s)
    return s.strip()


def _reconcile_custom_negative_style_collision(custom_neg_str: str, resolved_style: str, style_neg_lead: str) -> str:
    c_str = str(custom_neg_str or '').strip()
    if not c_str:
        return ''
    st_low = str(resolved_style or '').strip().lower()
    conflict_map = {
        'semi-real': r'(?i)\b(?:semi[-\s]?realistic|2\.5d|stylized\s+3d|arcane\s+style|blizzard\s+style|video\s+game\s+cgi)\b',
        'anime': r'(?i)\b(?:anime|manga|cel[-\s]?shading|2d\s+illustration)\b',
        'cartoonish': r'(?i)\b(?:cartoon(?:ish)?|flat\s+2d\s+cartoon|cel[-\s]?shading)\b',
        'realism': r'(?i)\b(?:raw\s+candid\s+photograph|live[-\s]?action\s+photograph|arri\s+alexa\s+live[-\s]?action|photorealistic,\s*semi[-\s]?realistic,\s*2\.5d)\b',
    }
    pat = conflict_map.get(st_low)
    if not pat or not re.search(pat, c_str):
        return c_str
    def _strip_colliding_paren_group(match_obj) -> str:
        grp = match_obj.group(0)
        if re.search(pat, grp):
            return f'{style_neg_lead}, ' if style_neg_lead else ''
        return grp
    healed = re.sub(r'\([^()]*:1\.\d+\)\s*,?\s*', _strip_colliding_paren_group, c_str)
    if healed == c_str:
        healed = re.sub(rf'{pat}\s*,?\s*', '', c_str)
        if style_neg_lead and style_neg_lead[:24].lower() not in healed.lower():
            healed = f'{style_neg_lead}, {healed}'
    healed = re.sub(r'(?:,\s*){2,}', ', ', healed).strip().strip(',').strip()
    return healed



def _parse_subject_age_years(resolved_age: str) -> int:
    s = str(resolved_age or '25-year-old').strip().lower()
    if 'ageless' in s or 'cyborg' in s:
        return 23
    m = re.search(r'(\d{1,3})', s)
    if m:
        return max(18, min(95, int(m.group(1))))
    if any(k in s for k in ('teen', 'young', 'ung')):
        return 19
    if any(k in s for k in ('elder', 'old', 'ancient', 'gammal', 'äldre')):
        return 60
    if any(k in s for k in ('middle', 'mature', 'medelålders')):
        return 42
    return 25


def _has_explicit_facial_metal_request(text_in: str) -> bool:
    return bool(
        re.search(
            r'(?i)\b(?:face\s+(?:armor|metal|plate|guard|mask)|facial\s+(?:metal|armor|piercing|stud|ring|implant|plate)|chin\s+(?:plate|guard|armor|metal|spike|stud|piercing|strap)|jaw\s+(?:plate|armor|metal|guard)|metal\s+(?:chin|jaw|face|mask|cheek)|lip\s+(?:ring|piercing|stud)|nose\s+(?:ring|piercing|stud|septum)|septum\s+ring|cybernetic\s+face|faceplate|visor|helmet|full[-\s]?helm|semi[-\s]?cyborg|cyborg|cybernetic(?:s)?|android|bionic|circuitry|cyber[-\s]?implant|neural\s+circuit(?:ry|s)?|chrome\s+face|metallic\s+skin)\b',
            str(text_in or ''),
        )
    )


def _is_closeup_face_framing(camera_zoom: str = '', user_scene_input: str = '', extra_text: str = '') -> bool:
    z_low = str(camera_zoom or '').strip().lower()
    src_user = str(user_scene_input or '').strip()
    src_all = f'{src_user} {str(extra_text or "").strip()}'.strip()
    explicit_face_only = bool(
        re.search(
            r'(?i)(?:\bonly\s+(?:her|his|their|the)?\s*face(?:\s+is\s+visible)?\b|\bface\s+only\b|\bextreme\s+close[-\s]?up\b|\bmacro\s+close[-\s]?up\b|\btight\s+close[-\s]?up(?:\s+portrait)?\b|\bclose[-\s]?up\s+(?:of|on)\s+(?:her|his|their|the)?\s*(?:face|eyes|lips|smirk)\b|\bheadshot\b|\bface\s+portrait\b|\b(?:bara|endast)\s+ansiktet\b|\bnärbild\s+på\s+ansiktet\b)',
            src_all,
        )
    )
    if explicit_face_only:
        return True
    if any(k in z_low for k in ('wide', 'full-body', 'full body', 'establishing', 'medium')):
        return False
    if any(k in z_low for k in ('close-up', 'closeup', 'close up', 'macro', 'närbild')):
        return True
    return False


def _scrub_unrequested_facial_metal(text_in: str, user_scene_input: str = '') -> str:
    if _has_explicit_facial_metal_request(user_scene_input):
        return str(text_in or '')
    s = str(text_in or '')
    s = re.sub(
        r'(?i)\b(?:metallic|metal|steel|iron|silver|chrome|spiked)\s+(?:chin|jaw|facial|cheek|lip)\s+(?:plate|guard|ornament|stud|spike|armor|piece|trim)s?\b',
        'unarmored natural chin',
        s,
    )
    s = re.sub(
        r'(?i)\b(?:chin|jaw|facial|lip)\s+(?:plate|guard|armor|piercing|stud|ring|spike)s?\b',
        'unarmored natural chin',
        s,
    )
    return s


def _build_age_authority_profile(resolved_age: str, is_female: bool = True, has_orc_tusks: bool = False, allow_facial_metal: bool = False, style_target: str = 'original', tusk_descriptor: str = '', is_non_human: bool = False, species_lock_phrase: str = '', user_scene_input: str = '') -> dict:
    age_s = str(resolved_age or '25-year-old').strip()
    if user_scene_input and not is_non_human:
        _sp_auto = _detect_subject_taxonomy_and_species_lock(user_scene_input, '', age_s)
        if _sp_auto['use_auto_age_bypass']:
            is_non_human = True
            if not species_lock_phrase:
                species_lock_phrase = _sp_auto['species_lock_clause']
    if is_non_human or not age_s or age_s.lower().startswith('auto'):
        spec_id = str(species_lock_phrase or '').strip() or 'preserving exact subject morphology, natural surface texture, and authentic proportions'
        vlm_auto = (
            f'- SUBJECT MORPHOLOGY & TAXONOMY LOCK: Preserve <Subject 1> ({spec_id}) strictly from the prompt and reference image without inventing human age labels, human facial features, or clothing.'
            if species_lock_phrase else
            '- SUBJECT AGE & MORPHOLOGY: Follow the exact age, species, and morphology of <Subject 1> from the prompt and reference image without forced age overrides.'
        )
        return {'age_label': '', 'age_years': 25, 'lead_badge': '', 'face_id_phrase': spec_id, 'vlm_rule': vlm_auto, 'neg_tokens': ''}
    if re.fullmatch(r'\d{1,2}', age_s):
        age_s = f'{age_s}-year-old'
    yrs = _parse_subject_age_years(age_s)
    st_low = str(style_target or 'original').strip().lower()
    skin_adj = (
        'crisp 2D cel-shaded anime skin'
        if st_low == 'anime'
        else (
            'clean 2D cel-shaded cartoon skin'
            if st_low == 'cartoonish'
            else (
                'luminous 2.5D semi-realistic skin with soft subsurface translucency'
                if st_low == 'semi-real'
                else ('reference-authentic skin shading' if st_low == 'original' else 'natural skin texture')
            )
        )
    )
    vault = _load_licensed_allan_ballan_vault()
    vault_age = (vault.get('age_profiles') or {}) if isinstance(vault, dict) else {}
    chin_guard_clause = ''
    eff_tusk_desc = str(tusk_descriptor or '').strip() or 'two sharp protruding white lower-jaw tusks growing upward out from the lower jaw'
    tusk_clause = f', prominently featuring {eff_tusk_desc}' if has_orc_tusks else ''
    face_metal_vlm = ''
    if yrs <= 20:
        tier_k = '20_and_under'
        alt_k = '18_20'
        def_lead = f'Youthful {age_s} young-adult character with fresh {skin_adj}, bright expressive eyes{chin_guard_clause}{tusk_clause}, and zero aging lines.'
        def_face = f'preserving exact facial bone structure, eye color, nose, lips, and {age_s} youthful {skin_adj}{chin_guard_clause}{tusk_clause}'
        def_neg = "(mature adult, 30-year-old, 40-year-old, 50-year-old, 60-year-old, middle-aged, old face, aged face, elderly, wrinkles, facial lines, nasolabial folds, crow's feet, forehead creases, weathered skin, sagging cheeks:1.95)"
    elif yrs <= 24:
        tier_k = '21_to_24'
        alt_k = '21_24'
        def_lead = f'Fresh {age_s} young adult in their early twenties with smooth {skin_adj}, defined cheekbones, expressive gaze{chin_guard_clause}{tusk_clause}, and zero aging lines.'
        def_face = f'preserving exact facial bone structure, eye color, nose, lips, and {age_s} young-adult {skin_adj}{chin_guard_clause}{tusk_clause}'
        def_neg = "(35-year-old, 40-year-old, 50-year-old, 60-year-old, middle-aged, old face, aged face, elderly, deep wrinkles, nasolabial folds, crow's feet, forehead wrinkles, weathered skin, sagging cheeks:1.9)"
    elif yrs <= 29:
        tier_k = '25_to_29'
        alt_k = '25_29'
        def_lead = f'Poised {age_s} prime young-adult character with sculpted cheekbones, defined jawline, {skin_adj}{chin_guard_clause}{tusk_clause}, and zero middle-aged creases.'
        def_face = f'preserving exact facial bone structure, eye color, nose, lips, and {age_s} young-adult {skin_adj}{chin_guard_clause}{tusk_clause}'
        def_neg = "(baby face, childlike teen face, 40-year-old, 45-year-old, 50-year-old, 60-year-old, middle-aged, old wrinkled face, aged face, elderly, deep nasolabial folds, crow's feet, forehead wrinkles, sagging jowls:1.85)"
    elif yrs <= 37:
        tier_k = '30_to_37'
        alt_k = '30_37'
        def_lead = f'Poised {age_s} adult in their thirties with contoured mature cheekbones, composed facial definition, {skin_adj}{chin_guard_clause}{tusk_clause}, and subtle natural expression lines.'
        def_face = f'preserving exact facial bone structure, eye color, nose, lips, and {age_s} prime-adult {skin_adj}{chin_guard_clause}{tusk_clause}'
        def_neg = '(18-year-old teen face, baby face, juvenile face, 60-year-old elderly face, severe geriatric wrinkles, decrepit aged face:1.75)'
    elif yrs <= 49:
        tier_k = '38_to_49'
        alt_k = '38_49'
        def_lead = f'Seasoned {age_s} middle-aged character in their forties with distinct mature facial structure, visible crow\'s feet, defined nasolabial lines, and mature {skin_adj}{chin_guard_clause}{tusk_clause}.'
        def_face = f'preserving exact facial bone structure, eye color, nose, lips, and {age_s} mature {skin_adj}{chin_guard_clause}{tusk_clause}'
        def_neg = '(18-year-old, 21-year-old, 25-year-old, teenage face, baby-smooth unblemished teen skin, juvenile face, poreless doll skin:1.85)'
    else:
        tier_k = '50_plus'
        alt_k = '50_plus'
        def_lead = f'Aged {age_s} elder character with deep facial wrinkles, pronounced forehead and nasolabial creases, weathered aged {skin_adj}, and silver-streaked hair{chin_guard_clause}{tusk_clause}.'
        def_face = f'preserving exact facial bone structure, eye color, nose, lips, and {age_s} distinguished {skin_adj}{chin_guard_clause}{tusk_clause}'
        def_neg = '(18-year-old, 21-year-old, 25-year-old, 30-year-old, youthful smooth skin, unwrinkled teen face:1.9)'
    use_vault_age = st_low not in ('original', 'anime', 'cartoonish')
    tier_cfg = (vault_age.get(tier_k) or vault_age.get(alt_k) or {}) if (use_vault_age and isinstance(vault_age, dict)) else {}
    fmt_map = {'age_s': age_s, 'skin_adj': skin_adj, 'chin_guard_clause': chin_guard_clause, 'tusk_clause': tusk_clause, 'face_metal_vlm': face_metal_vlm}
    raw_lead_tpl = str(tier_cfg.get('lead_tpl') or tier_cfg.get('lead') or def_lead)
    raw_face_tpl = str(tier_cfg.get('face_id_tpl') or tier_cfg.get('face_id') or def_face)
    for k_f, v_f in fmt_map.items():
        raw_lead_tpl = raw_lead_tpl.replace(f'{{{k_f}}}', v_f)
        raw_face_tpl = raw_face_tpl.replace(f'{{{k_f}}}', v_f)
    if has_orc_tusks and 'tusk' not in raw_lead_tpl.lower() and 'fang' not in raw_lead_tpl.lower():
        raw_lead_tpl = f"{raw_lead_tpl.rstrip('. ')}{tusk_clause}."
    if has_orc_tusks and 'tusk' not in raw_face_tpl.lower() and 'fang' not in raw_face_tpl.lower():
        raw_face_tpl = f'{raw_face_tpl}{tusk_clause}'
    lead = raw_lead_tpl
    face_id = raw_face_tpl
    raw_neg = str(tier_cfg.get('neg') or def_neg).strip()
    neg = raw_neg if raw_neg.startswith('(') else f'({raw_neg}:1.85)'
    vlm = f'- ABSOLUTE NODE AGE AUTHORITY ({age_s} — OVERRIDES ALL PROMPT/IMAGE AGES): <Subject 1> MUST be depicted strictly as {age_s} ({face_id}).{face_metal_vlm}'
    return {'age_label': age_s, 'age_years': yrs, 'lead_badge': lead, 'face_id_phrase': face_id, 'vlm_rule': vlm, 'neg_tokens': neg}


def _apply_age_override_to_text(text_in: str, resolved_age: str, is_non_human: bool = False) -> str:
    txt = str(text_in or '')
    age_s = str(resolved_age or '').strip()
    if is_non_human or not age_s or age_s.lower().startswith('auto'):
        return txt
    if re.fullmatch(r'\d{1,2}', age_s):
        age_s = f'{age_s}-year-old'
    yrs = _parse_subject_age_years(age_s)
    has_second_char = bool(
        re.search(r'(?i)(?:<\s*(?:main[_\s-]*)?subject\s*[2-9]\s*>|\bcharacter\s*[2-9]\b|\bon\s+the\s+right\b|\binterviewing\b|\btwo[-\s]?shot\b)', txt)
    )
    if has_second_char:
        return txt
    txt = re.sub(r'(?i)\b\d{1,2}[-\s]?(?:year|yr)s?[-\s]?old\b', age_s, txt)
    txt = re.sub(r'(?i)\b\d{1,2}\s*(?:y/o|yo|år\s+gammal|årig(?:a)?)\b', age_s, txt)
    txt = re.sub(r'(?i)\bage(?:d)?\s+\d{1,2}\b', f'aged {yrs}', txt)
    txt = re.sub(r'(?i)\bin\s+(?:her|his|their)\s+(?:early\s+|mid[-\s]?|late\s+)?(?:teens|twenties|thirties|forties|fifties|sixties|seventies|\d0s)\b', f'at {age_s}', txt)
    if yrs <= 29:
        txt = re.sub(r'(?i)\b(?:middle[-\s]?aged|elderly|geriatric|ancient|old\s+and\s+wrinkled|wrinkled\s+old|old\s+weathered|weathered\s+old|grizzled|deeply\s+wrinkled|heavily\s+wrinkled|battle[-\s]?worn\s+face|weathered\s+face|wrinkled\s+face|medelålders|äldre|gammal|rynkig)\b', f'youthful {age_s}', txt)
        if yrs <= 21:
            txt = re.sub(r'(?i)\b(?:mature\s+woman|mature\s+female|mature\s+adult|seasoned\s+veteran)\b', f'youthful {age_s} young adult', txt)
    elif yrs >= 40:
        txt = re.sub(r'(?i)\b(?:teenage(?:r)?|adolescent|18[-\s]?year[-\s]?old|21[-\s]?year[-\s]?old|25[-\s]?year[-\s]?old|baby[-\s]?smooth|unwrinkled\s+youthful|youthful\s+teen(?:age)?)\b', f'mature {age_s}', txt)
    return txt


def _scrub_unrequested_genital_hallucinations(text_in: str, user_scene_input: str = '') -> str:
    s = str(text_in or '')
    u_raw = str(user_scene_input or '')
    if _prompt_requests_explicit_erotica(u_raw) or re.search(r'(?i)\b(?:nip\s*slip|panties|thong|lingerie|bikini|cleavage|breasts?|boobs?|nude|naked|topless|bottomless|pussy|vagina|labia|vulva|penis|cock|dick|ass|buttocks|squat(?:s|ting)?)\b', u_raw):
        return s
    s = re.sub(
        r'(?i)\bthat\s+(?:partially\s+|barely\s+)?(?:occludes|covers|hides|conceals|exposes|reveals)\s+(?:her|his|their)\s+(?:large\s+|wet\s+|bare\s+)?(?:vulva|vagina|labia(?:\s+majora|\s+minora)?|pussy|clit(?:oris)?|genitals?|genitalia|anus|penis|cock|dick)[^.,;]*',
        'fitting naturally over the lower body',
        s,
    )
    return s


def _scrub_sfx_vocal_triggers(text_in: str, user_scene_input: str = '') -> str:
    s = str(text_in or '')
    if not s:
        return ''
    u_low = str(user_scene_input or '').lower()
    if not any(w in u_low for w in ('sing', 'song', 'choir', 'lyrics', 'chant', 'ballad', 'opera', 'sjung', 'sång')):
        s = re.sub(
            r'(?i)\b(?:singing\s+(?:a\s+song|lyrics|melodiously|aloud)|song\s+lyrics|operatic\s+vocals|backing\s+choir|a\s+cappella\s+vocals)\b',
            'natural ambient acoustics',
            s,
        )
    if bool(_extract_prompt_morphology_profile(s)['has_tusks']):
        s = re.sub(
            r'(?i)\b(?:firmly\s+closed\s+mouth|tightly\s+closed\s+lips|sealed\s+lips)\b',
            'natural expression with two sharp protruding white lower-jaw tusks clearly visible outside the lips',
            s,
        )
    return s


_PURE_ATMOSPHERIC_CARRYOVER_SENT_PAT = re.compile(
    r'(?i)^(?:The\s+(?:stage\s+|studio\s+|neon\s+|warm\s+|cool\s+|overhead\s+|ambient\s+)?(?:lights?|lighting|spotlights?|beams?|shadows?|air|room|atmosphere|hum|fabric\s+of)|'
    r'Shadows?\s+|Warm\s+light|Volumetric\s+|Soft\s+light|'
    r'Her\s+(?:[\w\-]+\s+){0,4}hair\s+(?:fans?\s+out|sways?|glints?|catches)|'
    r'Her\s+(?:[\w\-]+\s+){0,3}glasses\s+(?:glint|catch\s+the\s+light|remain\s+fixed))'
)


def _detect_spoken_dialogue_language(source_text: str) -> str:
    txt = str(source_text or '')
    m_tag = re.search(r'(?i)<d>\s*\[\s*(English|Swedish|Spanish|French|German|Italian|Portuguese|Japanese|Korean|Chinese|Mandarin)\s*\]', txt)
    if m_tag:
        return m_tag.group(1).strip().capitalize()
    d_lines = re.findall(r'(?is)<d>(.*?)</d>', txt)
    q_lines = re.findall(r'["“”«»„「『]([^"“”«»„「』\n]{2,600})["“”«»”」』]', txt)
    sample = ' '.join(d_lines or q_lines).strip() or txt.strip()
    if sample:
        if re.search(r'[\u3040-\u30ff]', sample):
            return 'Japanese'
        if re.search(r'[\u4e00-\u9fff]', sample):
            return 'Chinese'
        if re.search(r'[\uac00-\ud7af]', sample):
            return 'Korean'
        en_score = len(re.findall(
            r"(?i)\b(?:i|i'm|i've|i'll|i'd|you|you're|you've|your|we|they|he|she|it|it's|the|a|an|and|or|but|that|this|these|those|with|from|into|near|like|time|will|would|wouldn't|couldn't|shouldn't|don't|can't|believe|things|people|all|moments|lost|tears|rain|hear|whisper|whispers|says|miss|love|sorry|please|stay|wait|never|always|is|are|was|were|be|have|has|not|for|of|to|in|at|off|on|my|me|our|what|when|where|why|how)\b",
            sample,
        ))
        sv_score = (2 if re.search(r'[åÅ]', sample) else 0) + len(re.findall(
            r'(?i)\b(?:jag|du|hon|han|vi|ni|dom|dem|mig|dig|oss|och|att|inte|vill|kan|ska|det|är|var|har|här|där|kommer|kom|gå|från|över|under|med|för|som|när|hör|viskar|viskade|säger|sa|sade|frågar|frågade|varför|eller|men|mitt|mina|ditt|dina|tårar|regn|tid|frekvensen|saknar|älskar|förlåt|hej|snälla|stanna|vänta|aldrig|alltid|bara|tack|nej|nu|kvar|igen|bort|känns|händer|tänker|drömmer|hjärta|natt|mörker)\b',
            sample,
        ))
        de_score = (2 if re.search(r'[ß]', sample) else 0) + (1 if re.search(r'[üÜ]', sample) else 0) + len(re.findall(
            r'(?i)\b(?:ich|du|er|sie|wir|ihr|mich|dich|uns|und|nicht|ist|sind|das|der|den|dem|des|ein|eine|einem|einen|auf|mit|für|über|unter|hörst|flüstert|sagt|wie|zeit|tränen|regen|frequenz|oder|aber|mein|dein|kein|vermisse|liebe)\b',
            sample,
        ))
        fr_score = (2 if re.search(r'[œæçŒÆÇ]', sample) else 0) + (1 if re.search(r'[éèêëàùûîïÉÈÊËÀÙÛÎÏ]', sample) else 0) + len(re.findall(
            r'(?i)\b(?:je|tu|il|elle|nous|vous|ils|elles|est|sont|pas|dans|sur|avec|pour|une|des|les|aux|comme|temps|pluie|entends|murmure|dit|qui|que|mais|mon|ton|son|cette|fréquence|manques|aime)\b',
            sample,
        ))
        es_score = (2 if re.search(r'[¿¡ñÑ]', sample) else 0) + (1 if re.search(r'[áíóúÁÍÓÚ]', sample) else 0) + len(re.findall(
            r'(?i)\b(?:yo|tú|él|ella|nosotros|ellos|ellas|está|están|son|con|por|para|una|los|las|del|como|tiempo|lluvia|escuchas|susurra|dice|que|más|pero|hola|frecuencia|extraño|amo)\b',
            sample,
        ))
        candidates = [
            ('Swedish', sv_score),
            ('German', de_score),
            ('French', fr_score),
            ('Spanish', es_score),
        ]
        best_lang, best_score = max(candidates, key=lambda item: item[1])
        if best_score > 0 and best_score > en_score:
            return best_lang
        if best_score == 0 and en_score == 0:
            if re.search(r'[ßüÜ]', sample):
                return 'German'
            if re.search(r'[åäöÅÄÖ]', sample):
                return 'Swedish'
            if re.search(r'[¿¡ñÑáíóúÁÍÓÚ]', sample):
                return 'Spanish'
            if re.search(r'[œæçŒÆÇéèêëàùûîïÉÈÊËÀÙÛÎÏ]', sample):
                return 'French'
    return 'English'


_QUOTED_DIALOGUE_SPAN_PAT = re.compile(
    r'"([^"\n]{2,260})"'
    r'|“([^“”\n]{2,260})”'
    r'|”([^“”\n]{2,260})”'
    r'|«([^«»\n]{2,260})»'
    r'|„([^„“”\n]{2,260})[“”]'
    r'|「([^「」\n]{2,260})」'
    r'|『([^『』\n]{2,260})』'
)
_SIGNAGE_QUOTE_GUARD_PAT = re.compile(
    r'(?i)\b(?:neon(?:\s+sign)?|sign(?:age|board)?|billboard|banner|poster|placard|marquee|'
    r't-?shirt|shirt|hoodie|jacket|cap|hat|tattoo|graffiti|screen|monitor|display|hud|'
    r'logo|badge|emblem|label(?:ed|led)?|engraved|inscribed|printed|stamped|embossed|'
    r'stenciled|written|reads?|reading|titled|entitled|called|named|phrase|word|lettering|'
    r'text(?:en)?|skylt(?:en)?|tryck(?:t)?|graverad|stod\s+det|står\s+det)\b'
)
_SPEECH_VERB_PRE_PAT = re.compile(
    r'(?i)\b(?:says?|said|saying|speaks?|spoke|speaking|whispers?|whispered|whispering|'
    r'murmurs?|murmured|murmuring|mutters?|muttered|muttering|utters?|uttered|'
    r'asks?|asked|asking|replies?|replied|replying|answers?|answered|answering|'
    r'tells?|told|telling|calls?|called|calling|shouts?|shouted|shouting|'
    r'yells?|yelled|yelling|screams?|screamed|screaming|cries?|cried|exclaims?|exclaimed|'
    r'sighs?|sighed|mumbles?|mumbled|breathes?|breathed|adds?|added|continues?|continued|'
    r'confess(?:es|ed)?|admits?|admitted|pleads?|pleaded|hiss(?:es|ed)?|laughs?|laughed|'
    r'snaps?|snapped|voices?|voiced|sings?|sang|recites?|recited|'
    r'sa|sade|säger|säga|viskar|viskade|mumlar|mumlade|frågar|frågade|svarar|svarade|'
    r'ropar|ropade|skriker|skrek|talar|talade|pratar|pratade|berättar|berättade|'
    r'suckar|suckade|tillägger|tillade|utbrister|utbrast|väser|väste|flämtar|flämtade)\b'
)
_SPEECH_VERB_POST_PAT = re.compile(
    r'(?i)^\s*(?:[,;—\-–]\s*)?(?:(?:she|he|they|i|we|hon|han|de|jag|<Subject\s*\d+>|[A-ZÅÄÖ][a-zåäö]{1,18})\s+)?'
    r'(?:softly\s+|quietly\s+|gently\s+|faintly\s+|slowly\s+|tyst\s+|sakta\s+|lågt\s+)?'
    r'(?:says?|said|speaks?|spoke|whispers?|whispered|murmurs?|murmured|mutters?|muttered|'
    r'asks?|asked|replies?|replied|answers?|answered|tells?|told|calls?|called|'
    r'shouts?|shouted|yells?|yelled|screams?|screamed|cries?|cried|exclaims?|exclaimed|'
    r'sighs?|sighed|mumbles?|mumbled|breathes?|breathed|adds?|added|continues?|continued|'
    r'sa|sade|säger|viskar|viskade|mumlar|mumlade|frågar|frågade|svarar|svarade|'
    r'ropar|ropade|skriker|skrek|talar|talade|pratar|pratade|suckar|suckade|tillade|utbrast)\b'
)


def _wrap_quoted_dialogue_to_d_tags(text: str, default_lang: str = '') -> str:
    """
    Converts natural quoted spoken dialogue (e.g. `hon sa "jag saknar dig"`,
    `she whispered, "I miss you."`, `"I miss you," she said`, `Anya: "Wait!"`,
    including Swedish typographic `”...”` and `«...»`) into MiniMax-H3 native
    `<d>[Lang] "..."</d>` tags while leaving existing `<d>...</d>` spans and
    visual signage/neon/clothing labels untouched.
    """
    raw = str(text or '')
    if not raw or not _QUOTED_DIALOGUE_SPAN_PAT.search(raw):
        return raw
    fallback_lang = str(default_lang or '').strip().capitalize() or _detect_spoken_dialogue_language(raw)
    parts = re.split(r'(<d>[\s\S]*?</d>)', raw, flags=re.IGNORECASE)
    out_parts = []
    for idx_p, part in enumerate(parts):
        if idx_p % 2 == 1:
            out_parts.append(part)
            continue
        def _repl(m):
            inner = next((g for g in m.groups() if g is not None), '').strip()
            if len(inner) < 2:
                return m.group(0)
            if inner.startswith(('[', '{', '<')) or '://' in inner or '=' in inner:
                return m.group(0)
            start_i, end_i = m.start(), m.end()
            before_full = part[max(0, start_i - 56):start_i]
            before_clause = re.split(r'[\n.!?]', before_full)[-1]
            after_ctx = part[end_i:min(len(part), end_i + 56)]
            # Guard visual signage/neon/printed text
            if _SIGNAGE_QUOTE_GUARD_PAT.search(before_clause[-44:]):
                return m.group(0)
            has_pre_verb = bool(_SPEECH_VERB_PRE_PAT.search(before_clause))
            has_speaker_colon = bool(re.search(r'(?:^|[\n.!?]\s*)(?:<Subject\s*\d+>|[A-ZÅÄÖ][A-Za-zÅÄÖåäö0-9_\- ]{0,22})\s*:\s*$', before_full))
            has_post_verb = bool(_SPEECH_VERB_POST_PAT.search(after_ctx))
            words = re.findall(r'[A-Za-zÅÄÖåäöÀ-ÿ0-9\'\-]+', inner)
            is_all_caps_sign = (
                len(words) <= 4
                and any(c.isalpha() for c in inner)
                and inner == inner.upper()
                and not re.search(r'[!?]', inner)
            )
            if is_all_caps_sign and not (has_pre_verb or has_post_verb or has_speaker_colon):
                return m.group(0)
            looks_like_utterance = (len(words) >= 2) or bool(re.search(r'[!?…]$|\.\.\.$', inner))
            if not (has_pre_verb or has_speaker_colon or has_post_verb or looks_like_utterance):
                return m.group(0)
            q_lang = _detect_spoken_dialogue_language(f'"{inner}"')
            # If the individual quote had no strong non-English cues, prefer fallback_lang when fallback is non-English and inner has no strong English cues
            if q_lang == 'English' and fallback_lang and fallback_lang != 'English':
                if not re.search(r"(?i)\b(?:i|i'm|you|the|and|don't|can't|miss|love|sorry|please|what|where|why|this|that|with|from|are|was|were)\b", inner):
                    q_lang = fallback_lang
            return f'<d>[{q_lang}] "{inner}"</d>'
        out_parts.append(_QUOTED_DIALOGUE_SPAN_PAT.sub(_repl, part))
    return ''.join(out_parts)


def _normalize_dialogue_tags_and_language(shot_text: str, spoken_lang: str = 'English') -> tuple:
    s = str(shot_text or '')
    if not s:
        return ('', False)
    lang_clean = str(spoken_lang or 'English').strip().capitalize()
    # Scrub prose meta-references to naked <d> tokens before balancing tags
    s = re.sub(r'(?i)\bmatching\s+the\s+<d>\s+dialogue\b', 'matching the spoken dialogue', s)
    s = re.sub(r'(?i)\bduring\s+<d>\s+dialogue\b', 'during spoken dialogue', s)
    s = re.sub(r'(?i)\bon\s+<d>\s+dialogue\b', 'on spoken dialogue', s)
    # Repair any unclosed <d> tag before a closing parenthesis/newline or end-of-string
    open_cnt = len(re.findall(r'(?i)<d>', s))
    close_cnt = len(re.findall(r'(?i)</d>', s))
    if open_cnt > close_cnt:
        s = re.sub(r'(?i)<d>[^<)]*(?=\))', '', s)
        open_cnt = len(re.findall(r'(?i)<d>', s))
        close_cnt = len(re.findall(r'(?i)</d>', s))
        if open_cnt > close_cnt:
            s = re.sub(r'(?i)<d>([^<\n.!?]+[.!?]?)', lambda m: f'<d>{m.group(1).strip()}</d>', s)
    elif close_cnt > open_cnt:
        s = re.sub(r'(?i)</d>', '', s)
    # Wrap any bare quoted spoken lines outside existing <d>...</d> into <d>[Lang] "..."</d>
    s = _wrap_quoted_dialogue_to_d_tags(s, default_lang=lang_clean)
    def _tag_repl(m):
        inner = re.sub(r'\s+', ' ', m.group(1)).strip()
        if not inner:
            return ''
        if re.match(r'(?i)^\[\s*[A-Za-z]+\s*\]', inner):
            return f'<d>{inner}</d>'
        tag_lang = _detect_spoken_dialogue_language(inner)
        if tag_lang == 'English' and lang_clean != 'English':
            if not re.search(r"(?i)\b(?:i|i'm|you|the|and|don't|can't|miss|love|sorry|please|what|where|why|this|that)\b", inner):
                tag_lang = lang_clean
        return f'<d>[{tag_lang}] {inner}</d>'
    s = re.sub(r'(?is)<d>(.*?)</d>', _tag_repl, s)
    has_dialogue = bool(re.search(r'(?is)<d>.*?</d>', s)) or bool(re.search(r'["“”«»„「『][^"“”«»”」』]{2,}["“”«»”」』]', s))
    return (s, has_dialogue)


def _extract_shot_carryover_state(shot_text: str, shot_idx: int, resolved_zoom: str, safe_cam_move: str, allow_camera_movement: bool, continuity_mode: str = 'locked_stage_environment', is_scene_cut: bool = False, use_framing_follow: bool = False, slot5_drives_camera: bool = False) -> str:
    if continuity_mode == 'hollywood_multi_scene_cuts' and is_scene_cut:
        return '[SCENE CUT] Cutting cleanly to the next scene while preserving <Subject 1>\'s exact identity and rendering style from <Picture 1>, '
    s_clean = re.sub(r'\s+', ' ', str(shot_text or '')).strip()
    if not s_clean:
        return ''
    # CRITICAL v127: Strip all <d>...</d> dialogue tags, stray <d>/</d>, and quoted speech BEFORE slicing carryover
    # so dialogue lines are NEVER echoed into the next shot and unclosed <d> tags can NEVER be produced!
    s_clean = re.sub(r'(?is)<d>.*?</d>', '', s_clean)
    s_clean = re.sub(r'(?i)</?d>', '', s_clean)
    s_clean = re.sub(r'["“”«»][^"“”«»]*["“”«»]', '', s_clean)
    s_clean = re.sub(
        r'(?i),?\s*(?:(?:as|while)\s+(?:<+\s*(?:main[_\s-]*)?subject\s*\d+\s*>+|the\s+protagonist|she|he|they|[A-Z][a-z]{1,15})\s+)?'
        r'(?:and\s+)?(?:gently\s+|softly\s+|quietly\s+|faintly\s+|calmly\s+|slowly\s+)?'
        r'(?:murmurs?|whispers?|mutters?|utters?|speaks?|says?|asks?|screams?|shouts?|replies?|tells?|answers?)'
        r'(?:\s+(?:to\s+(?:her|him|them|the\s+viewer)|the\s+viewer\s*,?|softly\s*,?|quietly\s*,?|aloud\s*,?|under\s+(?:her|his|their)\s+breath|in\s+clear\s+[A-Za-z]+[^.!?]*))?\s*(?=[,.;:!?]|\s|$)',
        '',
        s_clean,
    )
    s_clean = re.sub(r'(?i)\[\s*SCENE[\s_-]*CUT\s*\]\s*', '', s_clean).strip()
    for _ in range(4):
        next_s = re.sub(
            r'(?i)^(?:Continuing\s+(?:seamlessly\s+)?from\s+(?:the\s+final\s+frame\s+of\s+)?Shot\s+\d+\s*(?:\([^)]*\))?\s*,?\s*|Cutting\s+cleanly\s+to\s+the\s+next\s+(?:cinematic\s+camera\s+setup|scene)[^,]*,\s*|Cutting\s+to\s+a\s+new\s+cinematic\s+(?:angle|setup)[^:,\n]*[:,\s]+|From\s+this\s+exact\s+held\s+posture,\s*)',
            '',
            s_clean,
        ).strip()
        if next_s == s_clean:
            break
        s_clean = next_s
    sents = [
        s.strip()
        for s in re.split(r'(?<=[.!?])\s+', s_clean)
        if s.strip() and not re.search(
            r'(?i)^(?:Locked\s+to|Captured\s+with|Captured\s+in|Filmed\s+with|Filmed\s+as|Consistent\s+character\s+identity|(?:The\s+)?camera\b|(?:Her|His|Their)\s+skin\s+glistens?\b|(?:The\s+)?(?:neon\s+cityscape|city\s+lights?|room[\'’]s\s+ambient\s+light)\b|<Subject\s*\d+>\s+(?:preserves|keeps\s+a\s+focused|speaks\b|remains\s+in\s+quiet\s+silence)|Maintaining\s+(?:the\s+exact|consistent))',
            s.strip(),
        )
    ]
    static_attire_lock_pat = re.compile(
        r'(?i)\b(?:crop\s+top|shirt|jacket|coat|blouse|skirt|dress|stockings|thigh-high|garter\s+straps?|glasses|spectacles|choker|necklace|background|clock|lighting|shadows?)\b'
        r'[^.!?]*\b(?:remains?\s+(?:snug|untouched|unchanged|fixed|locked|intact|securely\s+in\s+place|in\s+place)|stay(?:s)?\s+(?:firmly\s+planted|perfectly\s+aligned|unchanged|locked|in\s+place))\b'
    )
    ambient_light_only_pat = re.compile(
        r'(?i)\b(?:city\s+lights?|neon\s+(?:glow|lights?|cityscape)|pulse\s+faintly|reflecting\s+off|ambient\s+(?:glow|light)|bathes?\s+(?:them|her|him|the\s+room)|cinematic[-\s]?dark(?:ness|\s+lighting)?|soft\s+glow|warm\s+lamp|shadows?\s+(?:dance|fall|stretch|shift)|casting\s+deep\s+shadows?|skin\s+glistens?|rim\s+light|catching\s+the\s+(?:rim\s+)?light|blurred\s+backdrop|bleeding\s+through\s+the\s+windows?|window\s+casts?|camera\s+(?:holds?|maintains?|shifts?|lowers?|tilts?|tracks?|angle)|moonlight|twilight|horizon)\b'
    )
    body_action_verb_pat = re.compile(
        r'(?i)\b(?:leans?|bends?|arches?|kneels?|sits?|lies?|stands?|turns?|shifts?|moves?|glides?|settles?|reaches?|grips?|grasps?|holds?|pulls?|lifts?|lowers?|rocks?|presses?|slides?|straddles?|caresses?|strokes?|kisses?|licks?|embraces?|breathes?|smiles?|gazes?|walks?|runs?|steps?|dances?|sways?|shudders?|trembles?|climbs?|crawls?|tilts?|opens?|extends?)\b'
    )
    def _is_named_agent_sent(st_cand: str) -> bool:
        for m_nm in re.finditer(r"\b([A-Z][a-z]{2,15})(?:['’]s)?\s+[a-z]{3,}", st_cand):
            if m_nm.group(1).lower() not in _NAMED_CAST_STOPWORDS:
                return True
        return False

    subj_all_sents = [
        st for st in sents
        if not _PURE_ATMOSPHERIC_CARRYOVER_SENT_PAT.search(st)
        and not (ambient_light_only_pat.search(st) and not body_action_verb_pat.search(st))
        and (
            re.search(r'(?i)(?:<+\s*(?:main[_\s-]*)?subject|\b(?:protagonist|she|he|they|woman|man|girl|boy|character)\b)', st)
            or _is_named_agent_sent(st)
        )
    ]
    subj_action_sents = [st for st in subj_all_sents if not static_attire_lock_pat.search(st)] or subj_all_sents
    non_ambient_sents = [st for st in sents if not (ambient_light_only_pat.search(st) and not body_action_verb_pat.search(st))]
    last_action = subj_action_sents[-1] if subj_action_sents else (non_ambient_sents[-1] if non_ambient_sents else (sents[-1] if sents else s_clean[:95]))
    last_action = _normalize_nested_subject_tags(last_action)
    last_action = re.sub(r'(?i)^Continuing\s+(?:seamlessly\s+)?from\s+(?:the\s+final\s+frame\s+of\s+)?Shot\s+\d+(?:\s*\([^)]*\))?\s*,?\s*', '', last_action).strip()
    last_action = re.sub(r'(?i)^Cutting\s+to\s+a\s+new\s+cinematic\s+(?:angle|setup)[^:,\n]*[:,\s]+', '', last_action).strip()
    last_action = re.sub(r'(?i)^(?:In\s+one\s+continuous,?\s+physically\s+grounded\s+motion|Starting\s+smoothly\s+from\s+<Picture\s*1>[^,]*)\s*,?\s*', '', last_action).strip()
    last_action = re.sub(r'(?i)\(\s*\d{1,2}-year-old[^)]*\)', '', last_action)
    last_action = re.sub(r'(?i)<+\s*(?:main[_\s-]*)?subject\s*\d+(?:\s*\d+)*\s*>+', 'the protagonist', last_action)
    last_action = re.sub(r'(?i)<+\s*(?:the\s+)?protagonist\s*\d*\s*>+', 'the protagonist', last_action)
    last_action = last_action.replace('(', '').replace(')', '').replace('<', '').replace('>', '')
    last_action = re.sub(r'\s{2,}', ' ', last_action).strip(' ,;:-.')
    if re.match(r'^(?:The|Her|His|Their|She|He|They|A|An)\b', last_action):
        last_action = last_action[0].lower() + last_action[1:]
    if len(last_action) > 85:
        clause_cut = max(last_action.rfind(',', 25, 85), last_action.rfind(';', 25, 85))
        if clause_cut >= 25:
            last_action = last_action[:clause_cut].strip(' ,;:-.')
        else:
            last_action = last_action[:85].rsplit(' ', 1)[0].strip(' ,;:-.')
    # Strip trailing dangling sub-clauses (e.g. "as Zoe's hands", "while her arms", "with her")
    last_action = re.sub(
        r"(?i),?\s+\b(?:as|while|with|when)\s+(?:[A-Z][a-z]{1,15}[’']s|her|his|their|the)(?:\s+[a-z]{2,14}){0,2}$",
        '',
        last_action,
    ).strip(' ,;:-.')
    last_action = re.sub(
        r'(?i)(?:[\s,;:\-]+(?:with|and|or|while|as|into|from|of|the|a|an|her|his|their|in|on|at|to|by|across|window|\d+))+$',
        '',
        last_action,
    ).strip(' ,;:-.')
    if len(last_action) < 12 or (len(last_action.split()) <= 3 and not body_action_verb_pat.search(last_action)):
        last_action = 'the active physical motion'
    if slot5_drives_camera:
        return f'Continuing from Shot {shot_idx}, '
    return f'Continuing from Shot {shot_idx}, '


def _scrub_leaked_compiler_meta_directives(text_in: str) -> str:
    s = str(text_in or '')
    if not s:
        return ''
    s = re.sub(r'(?is)\[\s*ACTIVE\s+RUNTIME\s+COMPILER\s+PARAMETERS\s*\][\s\S]*$', '', s)
    s = re.sub(r'(?im)^\s*-\s*(?:MASTER_DURATION|SCENE_CONTINUITY_MODE|MULTI-WINDOW\s+CONTINUITY|MULTI-SCENE\s+HOLLYWOOD|CONTINUOUS\s+ONE-SHOT|STYLE_TARGET|CAMERA_ZOOM|CAMERA_MOVEMENT|LIGHTING_MODE|AUDIO_MODE|SUBJECT_1_AGE)\b[^\n]*$', '', s)
    s = re.sub(r'(?is)-?\s*MULTI-WINDOW\s+CONTINUITY\s*&\s*STATE\s+CARRYOVER\s*\([^)]*?WORDS\s+PER\s+SHOT\)\s*:\s*Write\s+all\s+\d+\s+sequential\s+shot\s+sections.*?continuation\s+windows\.?', '', s)
    s = re.sub(r'(?is)\|\s*TARGET\s+LENGTH\s*:\s*\d+\s*-\s*\d+\s*WORDS\s+TOTAL[^.\n]*?(?:descriptive\s+richness(?:\s+as\s+\[Shot\s*1\])?\)?\.?|[\n])', ' ', s)
    s = re.sub(r'(?is)Every\s+\[\s*Shot\s*K\s*\][^\n]*?continuation\s+windows\.?', ' ', s)
    s = re.sub(r'(?is)-\s*STYLE_TARGET\s*=\s*[^\n]*?CAMERA_ZOOM\s*=\s*[a-zA-Z0-9_\-]+\.?', ' ', s)
    s = re.sub(r'(?i)—\s*LOCK\s+IDENTICAL\s+TRANSFORMATION,\s*SHADING,\s*AND\s+LIGHTING\s+ACROSS\s+ALL\s+SHOTS\)?', ' ', s)
    s = re.sub(r'(?:\(\s*(?:,\s*)*\)|(?:\s*,\s*){2,}\)\s*\.?)', ' ', s)
    return re.sub(r'[ \t]{2,}', ' ', s).strip()


def _energize_static_fine_motor_phrases(text_in: str, user_prompt: str = '') -> str:
    """Convert accidental VLM static-statue holds on active fine-motor actions (e.g. 'tongue extended and pressed',
    'tongue remains in contact', 'body remains motionless') into fluid continuous motion cues for video DiT models,
    unless the user prompt itself explicitly asks for a frozen/motionless/statue pose."""
    s = str(text_in or '')
    if not s:
        return ''
    u_low = str(user_prompt or '').lower()
    if re.search(r'\b(?:motionless|frozen\s+(?:still|in\s+place|pose|statue)|statue|mannequin|completely\s+still|paralyzed|orörlig|helt\s+still)\b', u_low):
        return s
    # Active oral/tongue phrasing: replace rigid static holds with fluid rhythmic motion
    s = re.sub(
        r'(?i)\b(tongue)\s+(?:is\s+)?(?:extended|out)\s+(?:and\s+)?(?:pressed|held|resting)\s+(against|onto|into|on|at)\b',
        r'\1 actively flicking and tracing continuous rhythmic licking strokes \2',
        s,
    )
    s = re.sub(
        r'(?i)\b(tongue)\s+(?:remains?|stays?)\s+(?:extended|pressed|held|in\s+contact(?:\s+with)?)\b',
        r'\1 moves continuously in fluid, rhythmic licking strokes across',
        s,
    )
    s = re.sub(
        r'(?i)\b(tongue)\s+(?:is\s+)?(?:extended|extends?)\s+(?:out\s+)?(toward|towards|into|against|over|onto)\b',
        r'\1 actively flicking and tracing rhythmic licking strokes \2',
        s,
    )
    # Replace accidental VLM 'body/head/torso/who remains motionless' inside active motion shots
    s = re.sub(
        r'(?i)\b(body|torso|hips|figure)\s+(?:remains?|stays?)\s+(?:completely\s+|entirely\s+|perfectly\s+)?motionless\b',
        r'\1 responds with subtle rhythmic breathing and natural micro-motion',
        s,
    )
    s = re.sub(
        r'(?i)\b(who|she|he|they)\s+(?:remains?|stays?)\s+(?:completely\s+|entirely\s+|perfectly\s+)?motionless(?:\s+and\s+(?:still|frozen|prone|supine))?\b',
        r'\1 responds with subtle breathing and natural body micro-motion',
        s,
    )
    return re.sub(r'[ \t]{2,}', ' ', s).strip()


_EXTERIOR_AERIAL_CAMERA_REGEX = re.compile(
    r'(?i)\b(?:crane[-\s]?to[-\s]?aerial|wide\s+aerial|high[-\s]?angle\s+aerial|aerial\s+(?:pursuit|tracking|shot|view|perspective|establishing)|'
    r'drone\s+(?:shot|view|pursuit)|exterior\s+(?:wide|aerial|pursuit|tracking|establishing)\s+shot|'
    r'pulls?\s+back\s+to\s+a\s+wide\s+aerial|upper\s+(?:atmosphere|stratosphere)|stratosphere|'
    r'skyscrapers\s+loom\s+below|sprawling\s+mosaic\s+of\s+lights\s+below|'
    r'soaring\s+high\s+into\s+the\s+(?:[\w\'-]+\s+){0,2}sky|ascends?\s+further\s+into\s+the\s+(?:[\w\'-]+\s+){0,3}(?:atmosphere|stratosphere|sky|clouds))\b'
)
_ENCLOSED_VEHICLE_REGEX = re.compile(
    r'(?i)\b(?:hover[-\s]?car|spinner|sports\s+car|car|sedan|coupe|suv|truck|van|bus|train|locomotive|'
    r'aircraft|airship|jet|fighter\s+jet|spaceship|starship|shuttle|dropship|pod|craft|helicopter|gunship|submarine|vessel|mech)\b'
)
_INTERIOR_COCKPIT_ENTRY_REGEX = re.compile(
    r'(?i)\b(?:inside\s+the\s+(?:[\w\'-]+\s+){0,2}(?:cockpit|cabin|car|interior)|interior\s+(?:cockpit|cabin)|'
    r'cockpit\s+(?:close[-\s]?up|view|interior)|from\s+inside\s+the\s+(?:cockpit|cabin)|'
    r'climbs?\s+(?:smoothly\s+)?into\s+the\s+(?:[\w\'-]+\s+){0,2}(?:cockpit|seat|cabin)|'
    r'(?:canopy|door)\s+(?:hisses|swings|slides)\s+open|grips?\s+the\s+(?:flight\s+yoke|steering\s+wheel|controls))\b'
)


def _classify_shot_scale_and_visibility(shot_text: str, continuity_mode: str = '') -> str:
    s = str(shot_text or '').strip()
    if not s:
        return 'character_foreground'
    if _EXTERIOR_AERIAL_CAMERA_REGEX.search(s) and _ENCLOSED_VEHICLE_REGEX.search(s) and not _INTERIOR_COCKPIT_ENTRY_REGEX.search(s):
        return 'exterior_vehicle_or_aerial'
    has_subj = bool(re.search(r'(?i)(?:<subject\s*\d*>|<main[_\s-]*subject\s*\d*>|<\s*extra\s*\d+\s*>|\bshe\b|\bhe\b|\bher\b|\bhis\b|\bprotagonist\b|\bcharacter\b|\bandroid\b|\bwoman\b|\bman\b|\bgirl\b|\bboy\b|\blady\b|\bgentleman\b|\bdancer\b|\bsinger\b|\bvocalist\b|\bperformer\b|\bface\b|\beyes\b|\blips\b|\bhair\b|\bhands\b|\barms\b|\bhips\b|\btorso\b|\bdancing\b|\bdances\b|\bsinging\b|\bpedestrians?\b|\bcrowds?\b|\bpatrons?\b|\bpeople\b|\bbystanders?\b|\bstatister\b)', s))
    if not has_subj and str(continuity_mode or '').strip().lower() != 'locked_stage_environment':
        return 'environment_cutaway'
    if bool(re.search(r'(?i)\b(?:extreme\s+close[-\s]?up|tight\s+close[-\s]?up|macro\s+close[-\s]?up|close[-\s]?up\s+on|cockpit|cabin|driver\s+seat|pilot\s+seat|seated|sitting)\b', s)):
        return 'interior_or_closeup'
    return 'character_foreground'


def _sanitize_exterior_aerial_shot_prose(shot_text: str, vehicle_desc_hint: str = '') -> str:
    s = str(shot_text or '').strip()
    if not s:
        return s
    cut_prefix = ''
    m_cut = re.match(r'(?i)^(\[\s*(?:SCENE[\s_-]*CUT|HARD[\s_-]*CUT|SMASH[\s_-]*CUT)\s*\]\s*)', s)
    if m_cut:
        cut_prefix = '[SCENE CUT] '
        s = s[m_cut.end():].strip()
    s = re.sub(
        r'(?i)\bContinuing\s+seamlessly\s+from\s+the\s+final\s+frame\s+of\s+Shot\s+(\d+)\s*\([^)]*\)',
        r'Continuing seamlessly from the final frame of Shot \1 (continuing the coherent single-take aerial tracking view)',
        s,
    )
    sents = [seg.strip() for seg in re.split(r'(?<=[.!?])\s+', s) if seg.strip()]
    leaked_interior_pat = re.compile(
        r'(?i)(?:^\s*(?:her|his|their)\s+(?:expression|gaze|eyes|silhouette|face|lips|posture)\b|'
        r'\bon\s+the\s+dashboard\b|\bcasting\s+a\s+(?:[\w\'-]+\s+){0,2}glow\s+on\s+(?:her|his|their)\s+face\b)'
    )
    kept_sents = [seg for seg in sents if not leaked_interior_pat.search(seg)]
    if not kept_sents:
        kept_sents = sents[:1]
    rebuilt = ' '.join(kept_sents)
    rebuilt = re.sub(r'(?i)\bfollows\s+(?:her|him|<subject\s*1>)\s+from\s+a\b', 'follows the enclosed craft from a', rebuilt)
    rebuilt = re.sub(
        r'(?i)\b(?:she|he|<subject\s*1>)\s+(banks|glides|soars|ascends|reaches|cruises|accelerates|flies|climbs\s+higher)\b',
        r'the enclosed craft \1',
        rebuilt,
    )
    rebuilt = re.sub(r'(?i),?\s*her\s+posture\s+still,?\s*her\s+gaze\s+distant\b', '', rebuilt)
    rebuilt = re.sub(r'(?i)\bas\s+lifts\s+off\s+from\s+the\s+crowded\s+[^.,;]+', 'already airborne as it climbs smoothly above the glowing cityscape', rebuilt)
    rebuilt = re.sub(r'(?i)\bas\s+the\s+([\w\'-]+\s*){0,3}(hover[-\s]?car|spinner|car|craft|spaceship|starship|shuttle|aircraft|jet)\s+lifts\s+off\s+from\s+the\s+crowded\s+[^.,;]+', r'as the enclosed \1\2 climbs smoothly in mid-air above the glowing cityscape', rebuilt)
    if vehicle_desc_hint:
        v_parts = vehicle_desc_hint.rsplit(' ', 1)
        if len(v_parts) == 2:
            v_adj, v_noun = v_parts[0].strip(), v_parts[1].strip()
            if v_adj.lower() not in rebuilt.lower():
                rebuilt = re.sub(rf'(?i)\bthe\s+(?:enclosed\s+)?({re.escape(v_noun)})\b', f'the enclosed {v_adj} \\1', rebuilt, count=1)
    rebuilt = re.sub(r'\s{2,}', ' ', rebuilt).strip(' ,;:-')
    if rebuilt and rebuilt[-1] not in '.!?':
        rebuilt += '.'
    return f'{cut_prefix}{rebuilt}'.strip()


def _scrub_vlm_defensive_refusal_and_freeze_clauses(text_in: str, user_scene_input: str = '', has_posture_or_garment_trans: bool = False, use_framing_follow: bool = False) -> str:
    s = str(text_in or '').strip()
    if not s:
        return s
    u_low = str(user_scene_input or '').lower()
    if has_posture_or_garment_trans:
        s = re.sub(
            r'(?i)(?:[,;]\s*|\b)(?:no\s+posture\s+(?:changes?|shifts?|reset)|zero\s+posture\s+(?:changes?|shifts?)|no\s+movement\s+yet|posture\s+remains?\s+(?:strictly\s+|completely\s+)?unchanged|without\s+changing\s+posture)\b',
            '',
            s,
        )
    user_wants_chest_recoil = bool(re.search(r'(?i)\b(?:hands?\s+(?:toward|near|over|covering)\s+(?:her\s+|his\s+|their\s+)?chest|recoils?|recoiling|unseen\s+stimulus|täcker\s+bröstet|ryggar\s+tillbaka)\b', u_low))
    if not user_wants_chest_recoil:
        s = re.sub(
            r'(?i)(?:<Subject\s*1>\s+|she\s+|he\s+)?(?:abruptly\s+|suddenly\s+)?raises?\s+both\s+hands\s+toward\s+(?:her\s+|his\s+|their\s+)?chest[^.!?]*[.!?]?\s*',
            '',
            s,
        )
        s = re.sub(
            r'(?i),?\s*(?:upper\s+body\s+tilts?\s+backward\s+(?:slightly\s+)?as\s+if\s+recoiling\s+from\s+(?:an?\s+)?unseen\s+stimulus|as\s+if\s+recoiling\s+from\s+(?:an?\s+)?unseen\s+stimulus|(?:spine\s+straightens?\s+momentarily\s+then\s+)?collapses?\s+into\s+(?:a\s+)?contained\s+posture|hands\s+remain\s+near\s+(?:her\s+|his\s+|their\s+)?chest(?:\s*,\s*fingers\s+curled\s+loosely)?|(?:then\s+)?(?:slowly\s+)?moves?\s+them\s+toward\s+(?:her\s+|his\s+|their\s+)?chest\s+again)\b',
            '',
            s,
        )
    if not bool(re.search(r'(?i)\b(?:no\s+clothing\s+exposure|no\s+undressing)\b', u_low)):
        s = re.sub(
            r'(?i)(?:[,;]\s*|\b)(?:no\s+clothing\s+exposure|no\s+undressing(?:\s*,\s*no\s+exposure)?|no\s+exposure(?:\s+changes?)?|without\s+(?:any\s+)?clothing\s+exposure)\b',
            '',
            s,
        )
    if use_framing_follow:
        s = re.sub(
            r'(?i)(?:[,;]\s*|\b)(?:camera\s+locked-off\s+tripod[^.,;!?]*|no\s+camera\s+shift|no\s+camera\s+movement|zero\s+camera\s+movement)\b',
            '',
            s,
        )
    if _is_calm_intimate_or_recline_user_intent(user_scene_input):
        s = _soften_false_startle_combat_prose(s)
    s = re.sub(r'\(\s*[,;:\s]*\)', '', s)
    s = re.sub(r',\s*,+', ', ', s)
    s = re.sub(r'\s+([.,;!?])', r'\1', s)
    s = re.sub(r'([.!?])\s*[.,;]+', r'\1', s)
    return re.sub(r'\s{2,}', ' ', s).strip(' ,;:-')


def _scrub_unrequested_crowd_soundscape(text_in: str, allow_crowd: bool = False, is_indoor: bool = True) -> str:
    s = str(text_in or '').strip()
    if not s or allow_crowd:
        return s
    repl_amb = 'subtle studio room acoustics' if is_indoor else 'natural ambient air'
    s = re.sub(
        r'(?i)\b(?:ambient\s+crowd(?:\s+noise|\s+murmur|\s+chatter|\s+ambience)?|distant\s+crowd(?:\s+noise|\s+murmur|\s+cheering)?|crowd\s+(?:noise|murmur|chatter|cheering|applause|roar|ambience)|audience\s+(?:murmur|applause|cheering|noise|chatter|reaction)|cheering\s+(?:crowd|audience|spectators)|live\s+audience(?:\s+noise|\s+applause)?)\b',
        repl_amb,
        s,
    )
    return re.sub(r'\s{2,}', ' ', s).strip()


_SLOT5_PASS_A_BOILERPLATE_LEAK_PAT = re.compile(
    r'(?i)(?:\bno\s+limbs\s+are\s+weight-bearing\s+on\s+any\s+external\s+surface\b|'
    r'\bin\s+a\s+gestural,?\s+unsupported\s+position\b|'
    r'\bseated\s+in\s+a\s+crouched,?\s+semi-reclined\s+posture\s+with\s+hips\s+elevated\b|'
    r'\bhips\s+elevated\s+and\s+knees\s+bent\s+inward\b)'
)


def _has_leaked_slot5_geometry_in_block1(text_b1: str, clean_user_prompt: str, slot5_init_geom: str = '') -> bool:
    b_low = str(text_b1 or '').lower()
    u_low = str(clean_user_prompt or '').lower()
    if not b_low:
        return False
    if _SLOT5_PASS_A_BOILERPLATE_LEAK_PAT.search(b_low) and not _SLOT5_PASS_A_BOILERPLATE_LEAK_PAT.search(u_low):
        return True
    g_raw = re.sub(r'(?i)^<(?:Main[_\s-]*)?Subject\s*1>\s+(?:is\s+)?', '', str(slot5_init_geom or '').strip()).strip(' .')
    if len(g_raw) >= 18:
        g_head = g_raw[:36].lower()
        if g_head in b_low and g_head not in u_low:
            return True
        g_toks = [w.lower() for w in re.findall(r'[A-Za-z]{5,}', g_raw) if w.lower() not in {'subject', 'posture', 'torso', 'position', 'slightly', 'forward', 'upward', 'downward'}]
        if len(g_toks) >= 4:
            b_hits = sum(1 for t in g_toks[:6] if t in b_low and t not in u_low)
            if b_hits >= 4:
                return True
    return False


def _scrub_leaked_reference_slot_meta_from_image_prompt(text_in: str, strip_subject_xml_tags: bool = False) -> str:
    s = str(text_in or '').strip()
    if not s:
        return s
    s = re.sub(r'(?i)\[MANDATORY\s+MULTI-IMAGE\s+REFERENCE\s+BINDING\]\s*:?', '', s)
    # Strip multi-sentence EZ-13 directives first (handles decimal timestamps like 0.0s to 20.0s cleanly)
    s = _EZ13_BOILERPLATE_DIRECTIVE_PAT.sub(' ', s)
    s = re.sub(
        r'(?i)\s*(?:Use Reference Slot #[1-5]\b|Preserve the primary protagonist \(<Main_Subject 1>\)|Include the second main protagonist \(<Main_Subject 2>\)|SINGLE SUBJECT (?:ONLY|IDENTITY AUTHORITY)\s*:|Dress the character seamlessly in the exact armor/clothing|Place the character seamlessly inside the exact environment|Use Reference (?:Motion )?Video Slot #5\b)[^.\n]*\.?',
        ' ',
        s,
    )
    s = re.sub(r'(?i)\([^()]*\b(?:Reference\s+Slot|Slot\s*#\s*[1-5]|Image\s*#\s*[1-5]|Score\s*0\.\d+|Identity\s+Strength)\b[^()]*\)', '', s)
    s = re.sub(r'(?i)\b(?:from\s+|in\s+|of\s+|matching\s+|match\s+)?(?:[A-Za-z\']{0,6}rence\s+Slot|Reference\s+Slot|Reference\s+(?:Motion\s+)?Video\s+Slot|Slot)\s*#\s*[1-5](?:\'s)?\b[^.,;\n]*', '', s)
    s = re.sub(r'(?i)\b(?:from\s+|in\s+|of\s+|shown\s+in\s+)?Image\s*#\s*[1-5](?:\'s)?\b', '', s)
    s = re.sub(r'(?i)\b(?:Identity\s+Strength|Namee?\s+Score|Reference\s+Score)\s*[:=~-]?\s*0\.\d+\w*\b', '', s)
    if strip_subject_xml_tags:
        s = _replace_character_tags_for_diffusion(s)
    s = re.sub(r'\(\s*[,;:\-\s]*\)', '', s)
    s = re.sub(r',\s*,+', ', ', s)
    s = re.sub(r'\s+([.,;!?])', r'\1', s)
    s = re.sub(r'([.!?])\s*[.,;]+', r'\1', s)
    return re.sub(r'\s{2,}', ' ', s).strip(' ,;:-')


def _normalize_qwenvl_two_block_output(compiled_raw: str, clean_in: str, resolved_age: str, age_diff_phrase: str, resolved_zoom: str, resolved_lighting: str, resolved_cam_move: str, aesthetic_rule: str, resolved_duration: str, cut_1: str, cut_2: str, resolved_style: str='realism', is_nsfw: bool=True, resolved_audio_mode: str='sfx_only', rating_tier: str='uncensored_action', allow_camera_movement: bool=False, resolved_stance: str='', background_extras_crowd: str='', slot2_is_dual_subject: bool=False, has_reference_image: bool=False, resolved_continuity_mode: str='locked_stage_environment', slot5_pose_bridge_active: bool=False, slot5_requires_framing_follow: bool=False, slot5_entry_shot_idx: int=0, slot5_initial_body_geometry: str='', suno_music_summary: str='', slot5_window_events: list=None, slot5_timeline_entry_sec: float=0.0, has_slot4_background: bool=False):
    clean_in = _normalize_common_prompt_typos(clean_in)
    raw_txt = _scrub_leaked_compiler_meta_directives(str(compiled_raw or '').replace('```', '').strip())
    subj_tax_norm = _detect_subject_taxonomy_and_species_lock(clean_in, raw_txt, resolved_age, has_reference_image=has_reference_image)
    is_non_human_norm = bool(subj_tax_norm['is_non_human'])
    use_auto_age_norm = bool(subj_tax_norm['use_auto_age_bypass'])
    clean_in = _apply_age_override_to_text(clean_in, resolved_age, is_non_human=use_auto_age_norm)
    raw_txt = _apply_age_override_to_text(raw_txt, resolved_age, is_non_human=use_auto_age_norm)
    if is_non_human_norm:
        if not bool(re.search(r'(?i)\b\d{1,2}[-\s]?(?:year|yr)s?[-\s]?old\b', clean_in)):
            raw_txt = re.sub(r'(?i)\b\d{1,2}[-\s]?(?:year|yr)s?[-\s]?old\s+', '', raw_txt)
        if (not subj_tax_norm['is_avian']) and (not subj_tax_norm['allows_metamorphosis']) and subj_tax_norm['matched_species']:
            raw_txt = _SUBJECT_AVIAN_REGEX.sub(subj_tax_norm['matched_species'], raw_txt)
    if not is_nsfw or rating_tier == 'sfw':
        raw_txt = _scrub_nsfw_terms_for_sfw(raw_txt)
        clean_in = _scrub_nsfw_terms_for_sfw(clean_in)
    if re.search(r'(?i)Continuity\s+part\s*#\s*\d+', clean_in):
        structured_b2 = clean_in.strip()
        m_first_shot = re.search(r'(?i)\[Shot\s*1\]\s*([^\n]+)', structured_b2)
        structured_b1 = m_first_shot.group(1).strip() if m_first_shot else clean_in[:600].strip()
        return (structured_b1, structured_b2)
    m_dur_n = re.search(r'(\d+(?:\.\d+)?)', str(resolved_duration or '20-second'))
    dur_sec_val = float(m_dur_n.group(1)) if m_dur_n else 20.0
    num_target_shots = max(3, min(72, int(math.ceil(dur_sec_val / 5.0)))) if dur_sec_val >= 20.0 else 3
    explicit_shots_found = [int(m.group(1)) for m in re.finditer(r'(?i)\[\s*Shot\s*(\d+)[^\]]*\]', raw_txt)]
    if explicit_shots_found:
        num_target_shots = max(num_target_shots, min(72, max(explicit_shots_found)))
    shot_keys = [f'[Shot {i}]' for i in range(1, num_target_shots + 1)]
    raw_txt = re.sub('(?im)^\\s*[#*\\-\\s]*BLOCK\\s*1[\\s:*#\\-]*$', 'BLOCK 1', raw_txt)
    raw_txt = re.sub('(?im)^\\s*[#*\\-\\s]*BLOCK\\s*2[\\s:*#\\-]*$', 'BLOCK 2', raw_txt)
    raw_txt = re.sub('(?im)^\\s*[#*\\-\\s]*\\[?IMAGE\\]?[\\s:*#\\-]*$', '[IMAGE]', raw_txt)
    raw_txt = re.sub(r'(?i)(?<=[A-Za-z,])\s+\[\s*Shot\s*(\d+)\b[^\],\n]*\]', r' Shot \1', raw_txt)
    for idx in range(1, num_target_shots + 1):
        raw_txt = re.sub(f'(?i)\\[\\s*Shot\\s*{idx}\\b[^\\]\\n]*\\][\\s:*#\\-]*', f'\n[Shot {idx}]\n', raw_txt)
        raw_txt = re.sub(f'(?im)^\\s*[#*\\-\\s]*Shot\\s*{idx}\\b(?:\\s*\\([^)\\n]*\\))?\\s*(?:[:\\-]+\\s*|\\s*$)', f'[Shot {idx}]\n', raw_txt)
    raw_txt = re.sub('(?i)\\[\\s*Constraints[^\\]\\n]*\\][\\s:*#\\-]*', '\n[Constraints]\n', raw_txt)
    raw_txt = re.sub('(?im)^\\s*[#*\\-\\s]*Constraints\\s*(?:[:\\-]+\\s*|\\s*$)', '[Constraints]\n', raw_txt)
    raw_txt = re.sub('(?i)\\[\\s*Overall\\s+Soundscape[^\\]\\n]*\\][\\s:*#\\-]*', '\n[Overall Soundscape]\n', raw_txt)
    raw_txt = re.sub('(?im)^\\s*[#*\\-\\s]*Overall\\s+Soundscape\\s*(?:[:\\-]+\\s*|\\s*$)', '[Overall Soundscape]\n', raw_txt)
    raw_txt = re.sub('(?i)\\[\\s*Non-Diegetic\\s+Music[^\\]\\n]*\\][\\s:*#\\-]*', '\n[Non-Diegetic Music]\n', raw_txt)
    raw_txt = re.sub('(?im)^\\s*[#*\\-\\s]*Non-Diegetic\\s+Music\\s*(?:[:\\-]+\\s*|\\s*$)', '[Non-Diegetic Music]\n', raw_txt)
    style_low = str(resolved_style or 'realism').strip().lower()
    cont_mode_norm = str(resolved_continuity_mode or 'locked_stage_environment').strip().lower()
    is_dynamic_env_mode = cont_mode_norm in ('continuous_one_shot', 'hollywood_multi_scene_cuts')
    if is_dynamic_env_mode:
        allow_camera_movement = True
    style_prof = _get_style_compiler_profile(resolved_style, clean_in)
    style_lead = style_prof['lead']
    style_tail = style_prof['tail']
    video_style_lead = style_prof['video_lead']
    (zoom_desc, light_desc) = _get_zoom_and_lighting_specs(resolved_zoom, resolved_lighting, style_low, user_scene_input=clean_in, background_extras_crowd=background_extras_crowd, has_reference_image=has_reference_image)
    resolved_cam_move = _sanitize_camera_movement_for_settings(resolved_cam_move, resolved_zoom, style_low, allow_camera_movement=allow_camera_movement, user_scene_input=clean_in, background_extras_crowd=background_extras_crowd)
    is_indoor_scene = (not is_dynamic_env_mode) and bool(
        re.search(r'(?i)\b(?:studio|news\s+desk|broadcast|indoor|indoors|interior|room|office|tavern|bar|cockpit|interview(?:ing)?|anchor|teleprompter|desk)\b', clean_in)
    ) and not bool(re.search(r'(?i)\b(?:wind|windy|breeze|storm|gale|blizzard|gusts?)\b', clean_in))
    cast_norm_info = _analyze_scene_cast_and_extras(clean_in, resolved_stance, background_extras_crowd, slot2_is_dual_subject=slot2_is_dual_subject, age_difference=(age_diff_phrase or 'none (single subject)'))
    clean_in_no_suno = _strip_compiler_wrapper_prefixes(clean_in) or clean_in
    clean_in_no_suno = _extract_clean_user_action_hint(clean_in_no_suno) or clean_in_no_suno
    clean_in_no_suno = _scrub_leaked_reference_slot_meta_from_image_prompt(clean_in_no_suno, strip_subject_xml_tags=False) or clean_in_no_suno
    clean_in_no_suno = _normalize_common_prompt_typos(clean_in_no_suno)
    has_seq_posture_trans = _has_sequential_posture_or_undress_transition(clean_in_no_suno)
    has_any_posture_or_bridge_norm = bool(has_seq_posture_trans or slot5_pose_bridge_active)
    allow_crowd_norm = bool(cast_norm_info.get('has_background_extras', False)) or bool(
        re.search(r'(?i)\b(?:crowds?|audience|spectators|bystanders|patrons|pedestrians|publik|folkmassa|åskådare|statister)\b', clean_in_no_suno)
    )
    if raw_txt:
        raw_txt = _scrub_vlm_defensive_refusal_and_freeze_clauses(
            raw_txt,
            clean_in_no_suno,
            has_posture_or_garment_trans=has_any_posture_or_bridge_norm,
            use_framing_follow=False,
        )
    narrative_beat_plan = _split_general_narrative_beats(
        clean_in_no_suno,
        num_target_shots,
        cont_mode_norm,
        allow_locked_stage_posture_beats=has_seq_posture_trans,
    )
    in_paras = [p.strip() for p in re.split(r'\n\s*\n', clean_in_no_suno) if p.strip()]
    action_marker_pat = r'(?i)(?:^\s*(?:a\s+sequence\s+starting|at\s+the\s+midpoint|from\s+00:|at\s+00:|in\s+shot\s+\d|then\s+she|then\s+he|suddenly\s+she|suddenly\s+he)|\b(?:midpoint\s+of\s+the\s+sequence|initiates\s+a\s+sudden|explosively\s+swinging|slams\s+violently)\b)'
    static_paras = [p for p in in_paras if not re.search(action_marker_pat, p)]
    action_paras = [p for p in in_paras if re.search(action_marker_pat, p)]
    if is_dynamic_env_mode and narrative_beat_plan:
        static_clean_in = narrative_beat_plan[0]['text']
    elif has_seq_posture_trans:
        static_clean_in = _extract_initial_starting_pose_for_block1(clean_in_no_suno, has_reference_image=has_reference_image)
    else:
        static_clean_in = ' '.join(static_paras).strip() if static_paras else (in_paras[0] if in_paras else clean_in_no_suno)
    static_clean_in = re.split(r'(?i)\b(?:ACT|SHOT|SCENE|SCEN|AKT)\s*[2-9]\s*(?:\([^)\n]*\)\s*)?[:\-]', static_clean_in)[0].strip()
    static_clean_in = re.sub(r'(?i)\b(?:ACT|SHOT|SCENE|SCEN|AKT)\s*1\s*(?:\([^)\n]*\)\s*)?[:\-]+\s*', '', static_clean_in).strip()
    ex_explicit_for_b1 = background_extras_crowd if not str(background_extras_crowd or '').strip().lower().startswith('auto') else ''
    cast_b1_info = _analyze_scene_cast_and_extras(static_clean_in, resolved_stance, ex_explicit_for_b1 or background_extras_crowd, slot2_is_dual_subject=slot2_is_dual_subject, age_difference=(age_diff_phrase or 'none (single subject)'))
    act1_is_explicitly_solo = bool(
        re.search(r'(?i)\b(?:standing\s+alone|all\s+alone|alone\s+inside|alone\s+in|completely\s+alone|solitary|isolated|abandoned\s+(?:industrial\s+)?factory|ensam|helt\s+ensam)\b', static_clean_in)
        and not re.search(r'(?i)\b(?:pedestrians|urban\s+crowd|patrons|statister|bystanders|bartender|folkmassa|fotgängare)\b', static_clean_in)
    )
    if act1_is_explicitly_solo and not ex_explicit_for_b1:
        cast_b1_info = dict(cast_b1_info)
        cast_b1_info['has_background_extras'] = False
        cast_b1_info['extras_mode'] = 'none_isolated_main_cast'
        cast_b1_info['extras_phrase'] = ''
        cast_b1_info['active_subjects'] = []
        cast_b1_info['active_subject_count'] = 0
        if not cast_b1_info.get('has_multi_main_cast'):
            cast_b1_info['cast_b1_injection'] = ''
    morph_norm = _extract_prompt_morphology_profile(clean_in_no_suno)
    has_orc_tusks_norm = bool(morph_norm['has_tusks'])
    wants_face_metal_norm = _has_explicit_facial_metal_request(clean_in)
    age_prof = _build_age_authority_profile(resolved_age, is_female=True, has_orc_tusks=has_orc_tusks_norm, allow_facial_metal=wants_face_metal_norm, style_target=resolved_style, tusk_descriptor=morph_norm['feat_desc'], is_non_human=use_auto_age_norm, species_lock_phrase=subj_tax_norm['species_lock_clause'])
    age_lead_badge = age_prof['lead_badge']
    light_sentence = f' Illuminated by {light_desc}.' if light_desc else ''
    if age_prof['age_label']:
        default_b1 = f'{style_lead} {zoom_desc}. {age_lead_badge} {static_clean_in} Depicted strictly as a {age_prof["age_label"]} character{age_diff_phrase}.{light_sentence} {style_tail} Full-bleed edge-to-edge composition.'
    else:
        spec_clause_b1 = subj_tax_norm.get('species_lock_clause') or ''
        spec_sent_b1 = f' {spec_clause_b1[0].upper() + spec_clause_b1[1:]}.' if spec_clause_b1 else ''
        default_b1 = f'{style_lead} {zoom_desc}. {static_clean_in}{spec_sent_b1}{light_sentence} {style_tail} Full-bleed edge-to-edge composition.'
    if 'BLOCK 2' in raw_txt:
        (p1, p2) = raw_txt.split('BLOCK 2', 1)
    elif '[Shot 1]' in raw_txt:
        (p1, p2) = raw_txt.split('[Shot 1]', 1)
        p2 = '[Shot 1]\n' + p2
    else:
        paras = [p.strip() for p in re.split('\\n\\s*\\n', raw_txt) if p.strip()]
        p1 = default_b1 if ((is_dynamic_env_mode and narrative_beat_plan) or has_seq_posture_trans) else (static_clean_in if (static_paras and action_paras) else (paras[0] if paras else default_b1))
        p2 = '\n\n'.join(action_paras) if action_paras else ('\n\n'.join(paras[1:]) if len(paras) > 1 else clean_in_no_suno)
    b1 = re.sub('(?:BLOCK\\s*1|\\[IMAGE\\])', '', p1, flags=re.IGNORECASE).strip()
    b1_seq_action_leak = bool(
        has_seq_posture_trans
        and has_reference_image
        and re.search(r'(?i)\b(?:lays?\s+down|lies?\s+down|lay\s+down|lying\s+(?:down|on\s+her\s+back)|supine|moves?\s+to\s+lay|removes?\s+her\s+(?:panties|underwear|lingerie|bra)|takes?\s+off\s+her\s+(?:panties|underwear|lingerie|bra)|inserts?\s+\w+\s+of\s+her\s+fingers|in-and-out)\b', b1)
    )
    s5_b1_pose_is_intentional = bool(
        (not has_reference_image)
        and int(slot5_entry_shot_idx or 0) == 0
        and float(slot5_timeline_entry_sec or 0.0) < 0.5
    )
    b1_pass_a_boilerplate_leak = bool(
        _SLOT5_PASS_A_BOILERPLATE_LEAK_PAT.search(b1)
        and not _SLOT5_PASS_A_BOILERPLATE_LEAK_PAT.search(clean_in_no_suno)
    )
    b1_slot5_geom_leak = bool(
        (not s5_b1_pose_is_intentional)
        and (has_reference_image or slot5_pose_bridge_active or bool(slot5_initial_body_geometry))
        and _has_leaked_slot5_geometry_in_block1(b1, clean_in_no_suno, slot5_initial_body_geometry)
    )
    if b1_pass_a_boilerplate_leak and (s5_b1_pose_is_intentional or has_slot4_background):
        b1 = _humanize_clinical_kinematic_jargon(b1)
        b1 = _SLOT5_PASS_A_BOILERPLATE_LEAK_PAT.sub('', b1).strip(' ,;.')
    if b1_seq_action_leak or (b1_slot5_geom_leak and not has_slot4_background):
        b1 = default_b1
    elif b1_slot5_geom_leak and has_slot4_background:
        b1 = _humanize_clinical_kinematic_jargon(b1)
        b1 = _SLOT5_PASS_A_BOILERPLATE_LEAK_PAT.sub('', b1).strip(' ,;.')
    elif static_clean_in:
        explicit_trait_hits = re.findall(
            r'(?i)\b(?:red\s+glasses|glasses|spectacles|sunglasses|clip-on\s+bow|bow\s+in\s+her|ginger\s+hair|red\s+hair|blonde\s+hair|silver\s+hair|twin[-\s]?tails|ponytail|braids?|freckles|choker|collar)\b',
            static_clean_in,
        )
        missing_traits_b1 = [tr for tr in explicit_trait_hits if tr.lower() not in b1.lower()]
        if missing_traits_b1 and static_clean_in[:28].lower() not in b1.lower():
            b1 = f'{static_clean_in.rstrip(". ")}. {b1}'.strip()
    b1 = re.split(r'(?i)(?:\[(?:Shot\s*\d+|Constraints|Overall Soundscape|Non-Diegetic Music)\]|\b(?:ACT|SHOT|SCENE|SCEN|AKT)\s*[2-9]\s*(?:\([^)\n]*\)\s*)?[:\-])', b1)[0].strip()
    b1 = re.sub(r'(?i)\b(?:ACT|SHOT|SCENE|SCEN|AKT)\s*1\s*(?:\([^)\n]*\)\s*)?[:\-]+\s*', '', b1).strip()
    b1 = re.sub(r'(?i)<\s*(?:subject|extra)\s*\d+\s*>\s*,?\s*', '', b1)
    b1 = re.sub(r'(?i)\b(?:Subject|Extra)\s*\d+\s*[:\-]?\s*', '', b1)
    if act1_is_explicitly_solo:
        b1 = re.sub(r'(?i),?\s*with\s+natural\s+city\s+pedestrians[^.]*', '', b1)
        b1 = re.sub(r'(?i)\s*Active\s+background\s+extras:[^.]*\.', '', b1)
    if not cast_b1_info['has_multi_main_cast']:
        b1 = re.sub(r'(?i)<\s*(?:main[_\s-]*)?subject\s*[2-9]\s*>\s*[:,;\-]?\s*', '', b1)
        b1 = re.sub(r'(?i)\b(?:main[_\s-]*subject|character)\s*[2-9]\b\s*[:,;\-]?\s*', '', b1)
    b1 = re.sub('\\(none\\s*\\(single\\s*subject\\)\\)', '', b1, flags=re.IGNORECASE)
    b1 = re.sub('\\(modern\\s*cinematic\\s*cgi\\)', 'modern cinematic CGI', b1, flags=re.IGNORECASE)
    b1 = _scrub_leaked_reference_slot_meta_from_image_prompt(b1, strip_subject_xml_tags=False)
    b1 = _apply_age_override_to_text(b1, age_prof['age_label'], is_non_human=use_auto_age_norm)
    p2 = _apply_age_override_to_text(p2, age_prof['age_label'], is_non_human=use_auto_age_norm)
    if style_prof.get('strip_pat'):
        b1 = re.sub(style_prof['strip_pat'], style_prof['strip_repl'], b1)
        p2 = re.sub(style_prof['strip_pat'], style_prof['strip_repl'], p2)
        rep_esc = re.escape(str(style_prof['strip_repl'] or ''))
        if rep_esc:
            dedup_pat = rf'(?i)(?:{rep_esc})(?:(?:\s*,\s*|\s+and\s+|\s+with\s+|\s+in\s+|\s+)(?:{rep_esc}))+'
            b1 = re.sub(dedup_pat, style_prof['strip_repl'], b1)
            p2 = re.sub(dedup_pat, style_prof['strip_repl'], p2)
    l_low = str(resolved_lighting or 'auto').strip().lower()
    if l_low in ('golden-hour', 'volumetric-day', 'neon-cyberpunk', 'moonlit-noir', 'studio-rim-light'):
        b1 = re.sub(r'(?i)\bunder\s+a\s+gloomy\s+gray\s+sky\b', f'under {light_desc}', b1)
        p2 = re.sub(r'(?i)\bunder\s+a\s+gloomy\s+gray\s+sky\b', f'under {light_desc}', p2)
    z_low = str(resolved_zoom or 'medium-shot').strip().lower()
    if not (has_reference_image and not _has_explicit_prompt_framing_override(clean_in)):
        if 'wide' in z_low or 'establishing' in z_low:
            b1 = re.sub(r'(?i)\b(?:extreme\s+close[-\s]?up|tight\s+close[-\s]?up|medium\s+close[-\s]?up|close[-\s]?up\s+portrait|85mm\s+portrait\s+lens(?:\s+at\s+f/1\.4)?)\b', resolved_zoom, b1)
        elif 'close-up' in z_low:
            b1 = re.sub(r'(?i)\b(?:extreme\s+wide[-\s]?angle|wide[-\s]?shot|full[-\s]?body\s+wide)\b', resolved_zoom, b1)
    if is_indoor_scene:
        indoor_wind_pat = r'(?i)\b(?:wind[-\s]?swept\s+hair(?:\s+motion|\s+movement)?|hair\s+blowing\s+in\s+the\s+wind|blowing\s+in\s+the\s+(?:cold\s+|icy\s+)?wind|fluid\s+hair\s+motion\s+in\s+the\s+wind|in\s+the\s+howling\s+wind|cold\s+wind\s+gusts|howling\s+wind\s+gusts)\b'
        indoor_air_repl = 'calm indoor air' if is_non_human_norm else 'calm indoor studio air with naturally settled hair'
        b1 = re.sub(indoor_wind_pat, indoor_air_repl, b1)
        p2 = re.sub(indoor_wind_pat, indoor_air_repl, p2)
    b1 = re.sub('\\s{2,}', ' ', b1).strip()
    if cast_b1_info['cast_b1_injection'] and 'never a twin or clone' not in b1.lower():
        b1 = f"{b1.rstrip('. ')}. {cast_b1_info['cast_b1_injection']}"
    if len(b1) < 24:
        b1 = default_b1
        b1_scene_core = str(default_b1).strip()
    else:
        for old_lead in (style_lead, video_style_lead, zoom_desc, age_lead_badge):
            if not old_lead:
                continue
            ol_clean = str(old_lead).strip()
            if b1.lower().startswith(ol_clean.lower()):
                b1 = b1[len(ol_clean):].lstrip('. ').strip()
            elif len(ol_clean) >= 24 and b1.lower().startswith(ol_clean.lower()[:24]):
                # Variant of the same lead sentence (e.g. shorter framing sentence): strip ONLY up to its own sentence period, never slicing into the next sentence!
                m_lead_sent = re.match(r'^[^.\n]{16,220}\.\s*', b1)
                if m_lead_sent:
                    b1 = b1[m_lead_sent.end():].lstrip('. ').strip()
        if has_orc_tusks_norm:
            feat_norm = morph_norm['feat_desc'] or 'two sharp protruding white lower-jaw tusks growing upward out from the lower jaw'
            b1 = re.sub(
                r'(?i)\b(?:with\s+(?:a\s+|her\s+|his\s+)?)?(?:firmly\s+closed\s+mouth|tightly\s+closed\s+lips|closed\s+mouth|sealed\s+lips)\b',
                f'with {feat_norm}',
                b1,
            )
            if 'tusk' not in b1.lower() and 'boar' not in b1.lower():
                b1 = f'Featuring {feat_norm}. {b1}'.strip()
        b1_scene_core = str(b1).strip()
        if cast_b1_info['has_multi_main_cast']:
            s1_hdr = cast_b1_info.get('subj1_summary') or (f"{age_prof['age_label']} primary protagonist" if age_prof['age_label'] else 'primary protagonist')
            if age_prof['age_label'] and age_prof['age_label'].lower() not in s1_hdr.lower():
                s1_hdr = f"{age_prof['age_label']} {s1_hdr}"
            s2_hdr = cast_b1_info.get('subj2_summary') or 'distinct second main character with their own individual identity and attributes as described in the prompt'
            extra_m_hdr = (
                '; ' + '; '.join([f"{m['tag']} ({m['desc']})" for m in cast_b1_info.get('main_subjects', [])[2:]])
                if len(cast_b1_info.get('main_subjects', [])) > 2 else ''
            )
            active_ex_hdr = (
                ' Active background extras: ' + ', '.join([f"{e['tag']} ({e['desc']})" for e in cast_b1_info.get('active_subjects', [])]) + '.'
                if cast_b1_info.get('active_subjects') else ''
            )
            multi_med_lead = style_lead.rstrip('. ') if style_lead else 'RAW 35mm f/5.6 deep-focus photograph'
            clip77_lead = (
                f"{multi_med_lead} with {cast_b1_info['main_cast_count']} distinct main subjects: "
                f"ON THE LEFT is <Main_Subject 1> ({s1_hdr}); "
                f"ON THE RIGHT is <Main_Subject 2> ({s2_hdr}, a separate individual with their own distinct identity and attributes from the prompt — never a cloned twin of <Main_Subject 1>){extra_m_hdr}.{active_ex_hdr}"
            )
            tail_parts = []
            if light_desc and str(resolved_lighting).lower() not in b1.lower():
                tail_parts.append(f'illuminated by {light_desc}')
            tail_clause = ('. '.join(tail_parts) + '.') if tail_parts else ''
            b1 = f'{clip77_lead} {zoom_desc}. {b1} {tail_clause} {style_tail}'.strip()
        else:
            active_ex_hdr = (
                ' Active background extras: ' + ', '.join([f"{e['tag']} ({e['desc']})" for e in cast_b1_info.get('active_subjects', [])]) + '.'
                if cast_b1_info.get('active_subjects') else ''
            )
            solo_b1_clause = ' Strictly a solitary single-subject composition inside an empty, deserted space.' if act1_is_explicitly_solo else ''
            tail_parts = []
            if age_prof['age_label']:
                tail_parts.append(f'Strictly depicted as a {age_prof["age_label"]} character ({age_prof["face_id_phrase"].rstrip(",")}){age_diff_phrase}')
            elif subj_tax_norm.get('species_lock_clause') and subj_tax_norm['species_lock_clause'][:24].lower() not in b1.lower():
                spec_c = subj_tax_norm['species_lock_clause']
                tail_parts.append(spec_c[0].upper() + spec_c[1:])
            if light_desc and str(resolved_lighting).lower() not in b1.lower():
                tail_parts.append(f'illuminated by {light_desc}')
            tail_clause = ('. '.join(tail_parts) + '.') if tail_parts else ''
            lead_prefix = f'{style_lead} ' if style_lead else ''
            age_badge_part = f'{age_lead_badge} ' if age_lead_badge else ''
            b1 = f'{lead_prefix}{zoom_desc}. {age_badge_part}{b1}{active_ex_hdr}{solo_b1_clause} {tail_clause} {style_tail}'.strip()
        b1 = re.sub(r'\s{2,}', ' ', b1)
    static_summary = re.sub(r'\s+', ' ', static_clean_in).strip()
    if len(static_summary) > 680:
        static_summary = static_summary[:680].rsplit('.', 1)[0].strip() + '.'
    b1_core_desc = re.sub(r'(?i)\bStrictly\s+depicted\s+as\s+a\s+[^.]*\.\s*', '', str(b1_scene_core or '')).strip()
    b1_core_desc = re.sub(r'(?i)\s*Preserving\s+(?:\d+%\s+of\s+)?the\s+exact\s+(?:original\s+)?visual\s+medium[^.]*\.?\s*$', '', b1_core_desc).strip()
    if _has_leaked_slot5_geometry_in_block1(b1_core_desc, clean_in_no_suno, slot5_initial_body_geometry):
        b1_core_desc = ''
    if b1_core_desc and len(b1_core_desc) > 20:
        b1_first_sent = re.split(r'(?<=[.!?])\s+', b1_core_desc)[0].strip()
        if b1_first_sent and (not _has_leaked_slot5_geometry_in_block1(b1_first_sent, clean_in_no_suno, slot5_initial_body_geometry)) and b1_first_sent[:32].lower() not in static_summary.lower():
            if is_non_human_norm:
                static_summary = f'{static_summary.rstrip(". ")}. Subject morphology anchor from <Picture 1>: {b1_first_sent.rstrip(". ")}, preserving exact species morphology and natural surface details.'
            elif is_dynamic_env_mode:
                static_summary = f'{static_summary.rstrip(". ")}. Character identity anchor from <Picture 1>: {b1_first_sent.rstrip(". ")}, preserving exact facial features across evolving environments.'
            else:
                static_summary = f'{static_summary.rstrip(". ")}. Visual anchor from <Picture 1>: {b1_first_sent.rstrip(". ")}, preserving character identity and scene continuity.'
    if cast_b1_info['cast_b1_injection'] and 'never a twin or clone' not in static_summary.lower():
        static_summary = f"{static_summary.rstrip('. ')}. {cast_b1_info['cast_b1_injection']}"
    zoom_desc_video = (
        re.sub(
            r'(?i),?\s*and\s+initial\s+body\s+posture\s+of\s+the\s+reference\s+image',
            ' of the reference image while executing the exact body postures and choreography of the reference motion timeline',
            zoom_desc,
        )
        if slot5_window_events else zoom_desc
    )
    if cast_norm_info['has_multi_main_cast']:
        visual_anchor = f"{video_style_lead} {zoom_desc_video}. {cast_norm_info.get('clip77_split_header', '')} {static_summary}".strip()
    else:
        age_va_part = f'{age_lead_badge} ' if age_lead_badge else ''
        visual_anchor = f'{video_style_lead} {zoom_desc_video}. {age_va_part}{static_summary}'.strip()
    sec_order = shot_keys + ['[Constraints]', '[Overall Soundscape]', '[Non-Diegetic Music]']
    sec_map = {}
    shot_or_pat = '|'.join((f'Shot\\s*{i}\\b' for i in range(1, num_target_shots + 1)))
    pattern = f'(\\[(?:{shot_or_pat}|Constraints|Overall Soundscape|Non-Diegetic Music)\\])'
    parts = re.split(pattern, p2, flags=re.IGNORECASE)
    cur_header = None
    untagged_lines = []
    for tok in parts:
        tok_s = tok.strip()
        if not tok_s:
            continue
        matched_h = None
        for canonical_h in sec_order:
            if re.fullmatch(re.escape(canonical_h), tok_s, flags=re.IGNORECASE):
                matched_h = canonical_h
                break
        if matched_h:
            cur_header = matched_h
            sec_map.setdefault(cur_header, '')
        elif cur_header:
            sec_map[cur_header] = (sec_map[cur_header] + ' ' + re.sub('\\s+', ' ', tok_s)).strip()
        else:
            untagged_lines.append(re.sub('\\s+', ' ', tok_s))
    if not sec_map.get('[Shot 1]') and untagged_lines and not ((is_dynamic_env_mode or has_seq_posture_trans) and narrative_beat_plan):
        joined_u = ' '.join(untagged_lines)
        sents = [s.strip() for s in re.split('(?<=[.!?])\\s+', joined_u) if s.strip()]
        n_s = len(sents)
        if n_s >= num_target_shots:
            for s_idx in range(num_target_shots):
                c_start = int(round(s_idx * n_s / float(num_target_shots)))
                c_end = int(round((s_idx + 1) * n_s / float(num_target_shots)))
                sec_map[f'[Shot {s_idx + 1}]'] = ' '.join(sents[c_start:max(c_start + 1, c_end)])
        elif n_s >= 3:
            c1 = max(1, n_s // 3)
            c2 = max(c1 + 1, 2 * n_s // 3)
            sec_map['[Shot 1]'] = ' '.join(sents[:c1])
            sec_map['[Shot 2]'] = ' '.join(sents[c1:c2])
            sec_map['[Shot 3]'] = ' '.join(sents[c2:])
        elif n_s == 2:
            sec_map['[Shot 1]'] = sents[0]
            sec_map['[Shot 2]'] = sents[1]
            sec_map['[Shot 3]'] = sents[1]
        elif joined_u:
            sec_map['[Shot 1]'] = joined_u
    for (s_i_chk, shot_k) in enumerate(shot_keys, start=1):
        raw_st = str(sec_map.get(shot_k, '') or '').strip()
        if raw_st and s_i_chk >= 2:
            raw_st = re.sub(
                r'(?i)\bfrom\s+the\s+final\s+frame\s+of\s*(?=[,.;:]|$)',
                f'from the final frame of Shot {s_i_chk - 1}',
                raw_st,
            )
            stub_rem = re.sub(
                r'(?i)^Continuing\s+seamlessly\s+from\s+the\s+final\s+frame(?:\s+of\s+Shot\s+\d+)?(?:\s*\([^)]*\))?\s*[,.;:\-]?\s*',
                '',
                raw_st,
            ).strip()
            if not stub_rem or len(stub_rem) < 16:
                sec_map[shot_k] = ''
                continue
        if raw_st and raw_st[-1] not in '.!?':
            raw_st = re.sub(r'(?i)\s+(?:with|and|while|as|into|from|of|the|a|an|her|his|their|in|on|at|to|by)\s*$', '', raw_st).rstrip(',;:- ')
            if raw_st and raw_st[-1] not in '.!?':
                raw_st = raw_st + '.'
        if raw_st:
            sec_map[shot_k] = raw_st
    vlm_provided_shot_keys = {
        sk_vlm for sk_vlm in shot_keys
        if len(str(sec_map.get(sk_vlm, '') or '').strip()) >= 24
    }
    light_clause = f' under {resolved_lighting} lighting' if str(resolved_lighting).lower() not in ('auto', '') else ''
    if cont_mode_norm == 'hollywood_multi_scene_cuts':
        shot1_cam_move = str(resolved_cam_move or 'cinematic anamorphic tracking framing')
        safe_cam_move = 'coherent single-take anamorphic framing'
        shot_setting_lock = f'Filmed as one unbroken continuous shot{light_clause} in {resolved_style} aesthetic.'
    elif allow_camera_movement:
        shot1_cam_move = str(resolved_cam_move or 'smooth cinematic camera movement')
        safe_cam_move = shot1_cam_move
        shot_setting_lock = f'Captured with {safe_cam_move}{light_clause} in {resolved_style} aesthetic.'
    else:
        safe_cam_move = re.sub(
            r'(?i)\b(?:slowly\s+drifting\s+in\s+a\s+dolly-in\s+motion|dolly-in\s+motion|dolly-in|push-in|zoom-in|zooming\s+in)\b',
            'holding the exact camera angle and framing distance of <Picture 1> with zero scene cuts',
            str(resolved_cam_move or ''),
        )
        shot1_cam_move = safe_cam_move
        shot_setting_lock = f'Locked to the scene continuity and {resolved_zoom} framing of <Picture 1>{light_clause} in {resolved_style} aesthetic.'
    subj1_tag_norm = f'<Subject 1> ({age_prof["age_label"]})' if age_prof['age_label'] else '<Subject 1>'
    attire_or_morph_norm = 'morphology and natural surface' if is_non_human_norm else 'outfit'
    if (is_dynamic_env_mode or has_seq_posture_trans) and narrative_beat_plan:
        for beat_item in narrative_beat_plan:
            s_i_b = int(beat_item['shot_idx'])
            sk_b = f'[Shot {s_i_b}]'
            raw_beat_b = str(beat_item.get('act_body') or beat_item['text'] or '').strip().rstrip('.!?')
            beat_txt_b = re.sub(r'(?i)^\s*(?:\[\s*)?(?:ACT|SHOT|SCENE|SCEN|AKT)\s*\d+\s*(?:\]\s*)?(?:\([^)\n]*\)\s*)?[:\-]+\s*', '', raw_beat_b).strip()
            if s_i_b >= 2:
                b_unwrapped = re.sub(r'(?i)^<(?:Main[_\s-]*)?Subject\s*1>\s+', '', beat_txt_b).strip()
                m_b_pred = re.match(
                    r'(?i)^(?=.*\b(?:woman|girl|female|lady|man|guy|male|person|vocalist|singer|dancer|performer|character|protagonist|kvinna|tjej|person)\b)'
                    r'.*?(?:,\s*|\s+)((?:(?:slowly|gently|gradually|quietly|softly|carefully|smoothly|calmly|gracefully|then|långsamt|försiktigt)\s+){0,2}'
                    r'(?:takes?\s+off|removes?|pulls?\s+(?:down|off|up|aside)|slips?\s+off|unbuttons?|unzips?|strips?\s+off|lays?\s+down|lies?\s+down|lay\s+down|lie\s+down|sits?\s+down|kneels?\s+down|stands?\s+up|walks?|runs?|dances?|turns?|reaches?|lifts?|lowers?|rolls?|kisses?|embraces?|tar\s+av|klär\s+av|lägger\s+sig|sätter\s+sig|reser\s+sig)\b[\s\S]*)$',
                    b_unwrapped,
                )
                if m_b_pred:
                    beat_txt_b = f"<Subject 1> {m_b_pred.group(1).strip(' ,.;:')}"
            is_cut_b = bool(beat_item.get('is_scene_cut', False))
            from_exp_acts = bool(beat_item.get('from_explicit_acts', False))
            is_ext_climax = bool(beat_item.get('is_extended_climax', False))
            existing_b = str(sec_map.get(sk_b, '') or '').strip()
            existing_b = re.sub(r'(?i)\b(?:ACT|SHOT|SCENE|SCEN|AKT)\s*\d+\s*\([^)\n]*\)\s*[:\-]+\s*', '', existing_b).strip()
            if not existing_b or ((from_exp_acts or has_seq_posture_trans) and not compiled_raw.strip()):
                if s_i_b == 1:
                    sec_map[sk_b] = f'{subj1_tag_norm} begins from the initial starting posture of <Picture 1> ({resolved_zoom}, {shot1_cam_move}{light_clause}): {beat_txt_b}.'
                elif is_cut_b:
                    sec_map[sk_b] = f'[SCENE CUT] Cutting to a new cinematic angle in {resolved_style} style: {beat_txt_b}.'
                elif is_ext_climax:
                    carry_b = _extract_shot_carryover_state(sec_map.get(f'[Shot {s_i_b - 1}]', ''), s_i_b - 1, resolved_zoom, safe_cam_move, allow_camera_movement, continuity_mode=cont_mode_norm, is_scene_cut=False)
                    climax_tail_sent = re.split(r'(?<=[.!?])\s+', beat_txt_b)[-1].strip().rstrip('.!?')
                    sec_map[sk_b] = f'{carry_b}{subj1_tag_norm} sustains the culminating momentum in the exact same environment and lighting: {climax_tail_sent}.'
                else:
                    carry_b = _extract_shot_carryover_state(sec_map.get(f'[Shot {s_i_b - 1}]', ''), s_i_b - 1, resolved_zoom, safe_cam_move, allow_camera_movement, continuity_mode=cont_mode_norm, is_scene_cut=False)
                    sec_map[sk_b] = f'{carry_b}{beat_txt_b}.'
            else:
                if not from_exp_acts:
                    salient_words = [w.lower() for w in re.findall(r'[A-Za-zÅÄÖåäö]{5,}', beat_txt_b) if w.lower() not in ('subject', 'picture', 'camera', 'frame', 'while', 'through', 'inside', 'outside')]
                    if salient_words and not any(sw in existing_b.lower() for sw in salient_words[:4]):
                        existing_b = f'{existing_b.rstrip(". ")} — {beat_txt_b}.'
                if is_cut_b and '[scene cut]' not in existing_b.lower():
                    existing_b = f'[SCENE CUT] {existing_b}'
                elif (not is_cut_b) and is_ext_climax:
                    existing_b = re.sub(r'(?i)^\s*\[\s*(?:SCENE[\s_-]*CUT|HARD[\s_-]*CUT|SMASH[\s_-]*CUT)\s*\]\s*', '', existing_b).strip()
                sec_map[sk_b] = existing_b
    if not sec_map.get('[Shot 1]'):
        env_s1 = f'starting from the initial composition and {attire_or_morph_norm} of <Picture 1>' if is_dynamic_env_mode else f'captured in the exact setting and {attire_or_morph_norm} of <Picture 1>'
        sec_map['[Shot 1]'] = f'{subj1_tag_norm} {env_s1} ({resolved_zoom}, {safe_cam_move}{light_clause}). {static_summary}'
    if not sec_map.get('[Shot 2]'):
        cam_p2 = f'Continuing the {safe_cam_move}' if allow_camera_movement else f'Maintaining the exact setting, {attire_or_morph_norm}, and camera framing of <Picture 1>'
        cut_note_2 = '' if cont_mode_norm == 'hollywood_multi_scene_cuts' else ' with zero scene cuts'
        sec_map['[Shot 2]'] = f'{cam_p2}{light_clause} in {resolved_style} style{cut_note_2}, {subj1_tag_norm} continues the natural movement and expression seamlessly from Shot 1.'
    if not sec_map.get('[Shot 3]'):
        cam_p3 = f'Completing the {safe_cam_move}' if allow_camera_movement else f'Maintaining the exact setting, {attire_or_morph_norm}, and camera framing of <Picture 1>'
        cut_note_3 = '' if cont_mode_norm == 'hollywood_multi_scene_cuts' else ' with zero scene cuts'
        sec_map['[Shot 3]'] = f'{cam_p3}{light_clause} in {resolved_style} style{cut_note_3}, {subj1_tag_norm} sustains the expressive performance over the {resolved_duration} duration.'
    hair_beat_clause = (
        'with natural breathing and organic micro-motion'
        if is_non_human_norm else (
            'with natural breathing and settled indoor hair'
            if is_indoor_scene else
            'with natural breathing and fluid hair motion'
        )
    )
    wants_dance_beat = bool(re.search(r'(?i)\b(?:dance|dancing|dances|dansar|dans|hip[-\s]?hop|groove|body[-\s]?roll|sway(?:s|ing)?|squats?|squatting|hukar|hukande|på\s+huk)\b', clean_in))
    is_closeup_face_norm = _is_closeup_face_framing(resolved_zoom, clean_in)
    progression_beats = (
        (
            f'continues the energetic dance groove, rhythmic hip-sway, and expressive full-body choreography {hair_beat_clause}',
            'sustains the dynamic beat-locked dance movement, fluid torso articulation, and playful confident expression in frame',
            'carries the full-body dance rhythm and expressive performance forward with natural momentum and unbroken camera framing',
            'completes the continuous dance choreography arc with poised energy and fluid body kinematics',
        )
        if wants_dance_beat else (
            (
                f'holds the exact tight close-up facial framing while deepening subtle eye-gaze micro-expressions and lip movement {hair_beat_clause}',
                'sustains the locked close-up facial scale with expressive glances, subtle smirk shifts, and natural blinking in frame',
                'continues the intimate close-up facial performance with coherent lighting reflections and unbroken camera framing',
                'completes the continuous close-up facial expression arc with poised intensity and exact locked facial scale',
            )
            if is_closeup_face_norm else
            (
                f'transitions fluidly into the next phase of the continuous performance {hair_beat_clause}',
                'deepens the rhythmic physical motion while holding the active body posture, gaze, and anatomical proportions locked in frame',
                'sustains the expressive physical cadence with crisp material foley and coherent camera framing',
                'carries the cinematic motion arc forward with poised intensity and natural body kinematics',
            )
        )
    )
    for idx_s in range(4, num_target_shots + 1):
        sk_cur = f'[Shot {idx_s}]'
        sk_prev = f'[Shot {idx_s - 1}]'
        if not sec_map.get(sk_cur):
            carry_prefix = _extract_shot_carryover_state(sec_map.get(sk_prev, ''), idx_s - 1, resolved_zoom, safe_cam_move, allow_camera_movement, continuity_mode=cont_mode_norm)
            beat_phrase = progression_beats[(idx_s - 4) % len(progression_beats)]
            sec_map[sk_cur] = f'{carry_prefix}{subj1_tag_norm} {beat_phrase}.'
    joined_shots_low = ' '.join((str(sec_map.get(k, '') or '') for k in shot_keys)).lower()
    user_sents = [u_s.strip() for u_s in re.split(r'(?<=[.!?])\s+', str(clean_in_no_suno or clean_in or '').strip()) if len(u_s.strip()) > 8]
    missing_beats = []
    clause_stopwords = {
        'that', 'this', 'with', 'from', 'into', 'onto', 'over', 'under', 'while', 'when', 'where', 'then',
        'they', 'them', 'their', 'hers', 'have', 'having', 'gets', 'getting', 'gives', 'giving', 'around',
        'inside', 'outside', 'through', 'across', 'after', 'before', 'about', 'slightly', 'very', 'just',
        'medan', 'genom', 'under', 'över', 'från', 'hennes', 'hans', 'deras',
    }
    clause_split_pat = re.compile(
        r'(?i)(?:\b(?:and\s+she\s+|and\s+he\s+|and\s+they\s+|and\s+then\s+|,\s*and\s+|,\s*och\s+)'
        r'|,\s+(?=(?:slowly|gently|gradually|quietly|softly|carefully|sensually|then|first|next)\s+|\b(?:takes?\s+off|removes?|pulls?\s+(?:down|off)|slips?\s+off|unbuttons?|unzips?|strips?\s+off|lays?\s+down|lies?\s+down|sits?\s+down|kneels?\s+down)\b)'
        r'|\band\s+(?=(?:slowly\s+|gently\s+|then\s+)?(?:takes?\s+off|removes?|pulls?\s+(?:down|off)|slips?\s+off|unbuttons?|unzips?|strips?\s+off|lays?\s+down|lies?\s+down|lay\s+down|lie\s+down|sits?\s+down|kneels?\s+down|rolls?\s+(?:onto|back))\b))'
    )
    action_verb_check_pat = re.compile(
        r'(?i)\b(?:takes?\s+off|removes?|pulls?\s+(?:down|off|up|aside)|slips?\s+off|unbuttons?|unzips?|strips?\s+off|lays?\s+down|lies?\s+down|lay\s+down|lie\s+down|sits?\s+down|kneels?\s+down|stands?\s+up|walks?|runs?|dances?|sings?|speaks?|turns?|reaches?|lifts?|lowers?|rolls?|inserts?|strokes?|kisses?|embraces?|swings?|draws?|tar\s+av|klär\s+av|lägger\s+sig|sätter\s+sig|reser\s+sig)\b'
    )
    predicate_slice_pat = re.compile(
        r'(?i)^(?=.*\b(?:woman|girl|female|lady|man|guy|male|person|vocalist|singer|dancer|performer|character|protagonist|kvinna|tjej|person)\b)'
        r'.*?(?:,\s*|\s+)((?:(?:slowly|gently|gradually|quietly|softly|carefully|smoothly|calmly|gracefully|then|långsamt|försiktigt)\s+){0,2}'
        r'(?:takes?\s+off|removes?|pulls?\s+(?:down|off|up|aside)|slips?\s+off|unbuttons?|unzips?|strips?\s+off|lays?\s+down|lies?\s+down|lay\s+down|lie\s+down|sits?\s+down|kneels?\s+down|stands?\s+up|walks?|runs?|dances?|turns?|reaches?|lifts?|lowers?|rolls?|kisses?|embraces?|tar\s+av|klär\s+av|lägger\s+sig|sätter\s+sig|reser\s+sig)\b[\s\S]*)$'
    )
    cand_user_sents = [
        u_s for idx_u, u_s in enumerate(user_sents)
        if idx_u >= 1 or len(user_sents) == 1 or bool(action_verb_check_pat.search(u_s))
    ]
    for u_sent in cand_user_sents:
        raw_sub_clauses = [sc.strip(' ,.;:') for sc in clause_split_pat.split(u_sent) if len(sc.strip()) > 8]
        for idx_sc, sc in enumerate(raw_sub_clauses):
            if len(raw_sub_clauses) >= 2 and idx_sc == 0 and not action_verb_check_pat.search(sc):
                continue
            m_pred = predicate_slice_pat.match(sc)
            eff_sc = m_pred.group(1).strip(' ,.;:') if m_pred else sc
            content_toks = [
                w.lower() for w in re.findall(r'[A-Za-zÅÄÖåäö]{3,}', eff_sc)
                if len(w) >= 4 and w.lower() not in clause_stopwords
            ]
            if not content_toks:
                continue
            matched_cnt = sum((1 for tok in content_toks if tok in joined_shots_low))
            is_undress_sc = bool(re.search(r'(?i)\b(?:takes?\s+off|removes?|pulls?\s+(?:down|off)|slips?\s+off|unbuttons?|unzips?|strips?\s+off|tar\s+av|klär\s+av)\b', eff_sc))
            has_undress_in_shots = bool(re.search(r'(?i)\b(?:takes?\s+off|taking\s+off|removes?|removing|pulls?\s+(?:down|off)|slips?\s+off|sliding\s+off|unbuttons?|unzips?|strips?\s+off)\b', joined_shots_low))
            if (is_undress_sc and not has_undress_in_shots) or (matched_cnt < max(1, (len(content_toks) + 2) // 3)):
                norm_sc = eff_sc[0].lower() + eff_sc[1:] if len(eff_sc) > 1 else eff_sc.lower()
                norm_sc = re.sub(r'(?i)^lay\s+down\b', 'lays down', norm_sc)
                norm_sc = re.sub(r'(?i)^lie\s+down\b', 'lies down', norm_sc)
                if not re.match(r'(?i)^(?:she|he|they|hon|han|de|<subject\s*1>)\b', norm_sc):
                    norm_sc = f'<Subject 1> {norm_sc}'
                else:
                    norm_sc = re.sub(r'(?i)^(?:she|he|hon|han)\b', '<Subject 1>', norm_sc)
                missing_beats.append(norm_sc.rstrip('.!?'))
    if missing_beats and not slot5_window_events and not (is_dynamic_env_mode and narrative_beat_plan):
        last_shot_low = str(sec_map.get(f'[Shot {num_target_shots}]', '') or '').lower()
        first_beat_is_undress = bool(re.search(r'(?i)\b(?:takes?\s+off|removes?|pulls?\s+(?:down|off)|slips?\s+off|unbuttons?|unzips?|strips?\s+off)\b', missing_beats[0]))
        last_shot_already_supine = bool(re.search(r'(?i)\b(?:supine|onto\s+her\s+back|on\s+her\s+back|lays?\s+down|lies?\s+down)\b', last_shot_low))
        if num_target_shots >= 3 and first_beat_is_undress and last_shot_already_supine:
            climax_idx = 2
        else:
            climax_idx = max(2, num_target_shots - 1) if num_target_shots >= 4 else max(2, num_target_shots)
        react_idx = num_target_shots
        if len(missing_beats) >= 2 and climax_idx < react_idx:
            c_key = f'[Shot {climax_idx}]'
            r_key = f'[Shot {react_idx}]'
            c_beat = '; '.join(missing_beats[:-1])
            r_beat = missing_beats[-1]
            cur_c_txt = sec_map.get(c_key, '').strip()
            if has_seq_posture_trans:
                carry_c = _extract_shot_carryover_state(sec_map.get(f'[Shot {climax_idx - 1}]', ''), climax_idx - 1, resolved_zoom, safe_cam_move, allow_camera_movement, continuity_mode=cont_mode_norm)
                stripped_c = re.sub(r'(?i)^(?:Continuing\s+seamlessly\s+from\s+the\s+final\s+frame\s+of\s+Shot\s+\d+(?:\s*\([^)]*\))?\s*,?\s*|Maintaining\s+the\s+exact\s+[^,]+,\s*)', '', cur_c_txt).strip()
                sec_map[c_key] = f"{carry_c}{c_beat}. {stripped_c}".strip() if stripped_c else f"{carry_c}{c_beat}."
            else:
                sec_map[c_key] = f"{cur_c_txt.rstrip('. ')} — {c_beat}."
            carry_r = _extract_shot_carryover_state(sec_map.get(c_key, ''), climax_idx, resolved_zoom, safe_cam_move, allow_camera_movement, continuity_mode=cont_mode_norm)
            sec_map[r_key] = f"{carry_r}{r_beat} while continuing the natural performance."
        else:
            t_key = f'[Shot {climax_idx}]'
            all_b = ', and '.join(missing_beats)
            cur_t_txt = sec_map.get(t_key, '').strip()
            if has_seq_posture_trans:
                carry_t = _extract_shot_carryover_state(sec_map.get(f'[Shot {climax_idx - 1}]', ''), climax_idx - 1, resolved_zoom, safe_cam_move, allow_camera_movement, continuity_mode=cont_mode_norm)
                stripped_t = re.sub(r'(?i)^(?:Continuing\s+seamlessly\s+from\s+the\s+final\s+frame\s+of\s+Shot\s+\d+(?:\s*\([^)]*\))?\s*,?\s*|Maintaining\s+the\s+exact\s+[^,]+,\s*)', '', cur_t_txt).strip()
                sec_map[t_key] = f"{carry_t}{all_b}. {stripped_t}".strip() if stripped_t else f"{carry_t}{all_b}."
            else:
                sec_map[t_key] = f"{cur_t_txt.rstrip('. ')}. During this motion, {all_b}."
    s5_pre_ev_joined = ' '.join((str(ev_item.get('event_text', '') if isinstance(ev_item, dict) else ev_item) for ev_item in (slot5_window_events or [])))
    has_s5_cam_auth_pre = bool(s5_pre_ev_joined.strip() or str(slot5_initial_body_geometry or '').strip())
    for idx_s in range(2, num_target_shots + 1):
        sk_cur = f'[Shot {idx_s}]'
        cur_txt = sec_map.get(sk_cur, '').strip()
        if cur_txt:
            # Strip any legacy robot-parenthesis carryover prefix to preserve clean natural paragraphs
            cleaned_lead = re.sub(
                r'(?i)^Continuing\s+seamlessly\s+from\s+(?:the\s+final\s+frame\s+of\s+)?Shot\s+\d+\s*\([^)\n]*\)\s*[,.;:\-]?\s*',
                '',
                cur_txt,
            ).strip()
            if cleaned_lead and cleaned_lead != cur_txt:
                cur_txt = cleaned_lead[0].upper() + cleaned_lead[1:]
                sec_map[sk_cur] = cur_txt
    zoom_low = str(resolved_zoom or 'medium-shot').lower()
    if (not allow_camera_movement) and (not has_s5_cam_auth_pre) and any((w in zoom_low for w in ('wide', 'full-body', 'establishing', 'medium'))):
        closeup_drift_pat = r'(?i)\b(?:extreme\s+close[-\s]?up|tight\s+close[-\s]?up|macro\s+close[-\s]?up|close[-\s]?up\s+on\s+(?:her|his|their|the)\s+face|close[-\s]?up\s+portrait|slowly\s+drifting\s+in\s+a\s+dolly-in\s+motion|dolly-in\s+motion|dolly-in|push-in|zoom-in|zooms?\s+in(?:\s+closely|\s+tightly)?|zooming\s+in|pushes\s+in\s+tightly|cuts?\s+to\s+a\s+close[-\s]?up)\b'
        for shot_k in shot_keys:
            if sec_map.get(shot_k):
                sec_map[shot_k] = re.sub(closeup_drift_pat, f'steady {resolved_zoom} framing at constant camera distance', sec_map[shot_k])
    stance_low_norm = str(resolved_stance or '').strip().lower()
    norm_3ax_stance = _resolve_3axis_director_directives(resolved_stance, '', '', user_scene_input=clean_in)
    stance_conflict_pat_norm = str(norm_3ax_stance.get('stance_conflict_pat') or '')
    stance_conflict_repl_norm = str(norm_3ax_stance.get('stance_conflict_repl') or '')
    if not stance_conflict_pat_norm and (not is_dynamic_env_mode) and bool(re.search(r'(?i)\b(?:kneel|kneeling|on\s+her\s+knees|crouch|crouching|på\s+huk|hukar|hukande|knäböj(?:er|ande)?|på\s+knä)\b', clean_in)):
        stance_conflict_pat_norm = r'(?i)\b(?:standing\s+tall\s+and\s+upright|stands?\s+tall\s+and\s+upright|standing\s+in\s+a\s+wide(?:\s*,\s*grounded)?\s+combat\s+stance(?:\s+with\s+one\s+leg\s+raised)?|in\s+her\s+grounded\s+raised-leg\s+stance|standing\s+upright|staying\s+upright(?:\s+in\s+frame)?)\b'
        stance_conflict_repl_norm = 'kneeling low on the knees in a grounded crouching posture'
    age_prof_shot = _build_age_authority_profile(resolved_age, is_female=True, has_orc_tusks=has_orc_tusks_norm, allow_facial_metal=wants_face_metal_norm, style_target=resolved_style, tusk_descriptor=morph_norm['feat_desc'], is_non_human=use_auto_age_norm, species_lock_phrase=subj_tax_norm['species_lock_clause'])
    face_id_phrase = age_prof_shot['face_id_phrase']
    if cont_mode_norm == 'hollywood_multi_scene_cuts':
        cam_dist_tail = 'throughout this single unbroken shot with zero internal jump cuts.'
    elif allow_camera_movement:
        cam_dist_tail = f'following the {safe_cam_move} with zero hard scene cuts.'
    else:
        cam_dist_tail = 'at the constant camera distance of Frame 0 with zero scene cuts.'
    veh_desc_carry = ''
    veh_desc_pat = re.compile(
        r'(?i)\b((?:(?:sleek|armored|futuristic|vintage|rusted|chrome|matte[-\s]?black|jet[-\s]?black|obsidian|crimson|white|silver|metallic|cyberpunk|heavy|compact)\s+){1,4}'
        r'(?:hover[-\s]?car|spinner|sports\s+car|car|sedan|coupe|suv|truck|van|spaceship|starship|shuttle|aircraft|jet|helicopter|ship|vessel|mech))\b'
    )
    for shot_k_scan in shot_keys:
        m_veh = veh_desc_pat.search(str(sec_map.get(shot_k_scan, '') or ''))
        if m_veh:
            veh_desc_carry = re.sub(r'\s+', ' ', m_veh.group(1)).strip()
            break
    prompted_lowered_entry_idx = None
    lowered_posture_latched = False
    shot0_starts_lowered = bool(_LOWERED_POSTURE_TRANSITION_PAT.search(str(sec_map.get(shot_keys[0], '') or '')) and not re.search(r'(?i)\b(?:stands?\s+upright|standing\s+upright|stands?\s+tall)\b', str(sec_map.get(shot_keys[0], '') or ''))) if shot_keys else False
    for (s_idx_scan, sk_scan) in enumerate(shot_keys):
        st_scan = str(sec_map.get(sk_scan, '') or '')
        if _UPRIGHT_RECOVERY_PAT.search(st_scan):
            lowered_posture_latched = False
        elif _LOWERED_POSTURE_TRANSITION_PAT.search(st_scan):
            if s_idx_scan >= 1 and not shot0_starts_lowered and prompted_lowered_entry_idx is None:
                prompted_lowered_entry_idx = s_idx_scan
            lowered_posture_latched = True
    eff_requires_follow_norm = bool(slot5_requires_framing_follow or (prompted_lowered_entry_idx is not None))
    eff_follow_entry_idx_norm = int(slot5_entry_shot_idx) if slot5_requires_framing_follow else (int(prompted_lowered_entry_idx) if prompted_lowered_entry_idx is not None else 0)
    s5_norm_ev_joined = ' '.join((str(ev_item.get('event_text', '') if isinstance(ev_item, dict) else ev_item) for ev_item in (slot5_window_events or [])))
    has_s5_norm_auth = bool(s5_norm_ev_joined.strip() or str(slot5_initial_body_geometry or '').strip())
    auth_turn_src = f'{clean_in} {slot5_initial_body_geometry} {s5_norm_ev_joined}'
    combined_garment_src = f'{auth_turn_src} {joined_shots_low}' if has_s5_norm_auth else auth_turn_src
    wants_garment_state_shift_norm = bool(has_seq_posture_trans) or bool(
        re.search(
            r'(?i)\b(?:unbuttons?|unzips?|slips?\s+off|pulls?\s+(?:up|down|aside|off)|pulling\s+(?:down|off|aside)|lifts?\s+(?:her|his|their)\s+(?:hem|shirt|top|skirt|dress)|removes?\s+(?:her|his|their|the)?\s*(?:underwear|panties|lingerie|bra|shorts|skirt|pants|top|clothing|garment)?|takes?\s+off|taking\s+off|undress(?:es|ing)?|shifts?\s+(?:her|his|their)\s+(?:clothing|top|skirt|straps?)|adjusts?\s+(?:her|his|their)\s+(?:top|clothing|hem)|klär\s+av|tar\s+av)\b',
            combined_garment_src,
        )
    )
    allows_turn_or_rear_norm = bool(_text_requests_turn_or_rear_view(auth_turn_src))
    active_lowered_state = False
    active_rear_view_state = False
    for (s_idx_norm, shot_k) in enumerate(shot_keys):
        s_txt_raw = _unwrap_vlm_sentence_angle_brackets(sec_map.get(shot_k, '').strip())
        s_txt_scrubbed = _scrub_leaked_reference_slot_meta_from_image_prompt(s_txt_raw, strip_subject_xml_tags=False)
        if s_idx_norm >= 1:
            stub_chk = re.sub(
                r'(?i)^Continuing\s+seamlessly\s+from\s+(?:the\s+final\s+frame\s+of\s+)?Shot\s+\d+(?:\s*\([^)]*\))?\s*[,.;:\-]?\s*',
                '',
                s_txt_scrubbed,
            ).strip()
            if len(stub_chk) < 16:
                carry_fb = _extract_shot_carryover_state(
                    sec_map.get(f'[Shot {s_idx_norm}]', ''),
                    s_idx_norm,
                    resolved_zoom,
                    safe_cam_move,
                    allow_camera_movement,
                    continuity_mode=cont_mode_norm,
                )
                beat_fb = progression_beats[max(0, s_idx_norm - 3) % len(progression_beats)]
                s_txt_scrubbed = f'{carry_fb}{subj1_tag_norm} {beat_fb}.'
        s_txt = _reconcile_contradictory_posture_clauses(_normalize_nested_subject_tags(s_txt_scrubbed))
        if s_txt:
            if _UPRIGHT_RECOVERY_PAT.search(s_txt):
                active_lowered_state = False
            shot_enters_lowered = bool(_LOWERED_POSTURE_TRANSITION_PAT.search(s_txt))
            if active_lowered_state and not _UPRIGHT_RECOVERY_PAT.search(s_txt):
                s_txt = _STANDING_FOOT_REVERSION_PAT.sub('shifts weight smoothly within the active grounded posture', s_txt)
            if shot_enters_lowered:
                active_lowered_state = True
            active_rear_view_state = _shot_holds_rear_view(s_txt, prev_rear_latched=active_rear_view_state) if allows_turn_or_rear_norm else False
            shot_vis_mode = _classify_shot_scale_and_visibility(s_txt, continuity_mode=cont_mode_norm)
            if shot_vis_mode == 'exterior_vehicle_or_aerial':
                s_txt = _sanitize_exterior_aerial_shot_prose(s_txt, vehicle_desc_hint=veh_desc_carry)
            if s_txt[-1] not in '.!?':
                s_txt = s_txt.rstrip(',;:- ') + '.'
            if stance_conflict_pat_norm and stance_conflict_repl_norm and (s_idx_norm > 0 or stance_low_norm.startswith('standing_upright')) and shot_vis_mode not in ('exterior_vehicle_or_aerial', 'environment_cutaway'):
                s_txt = re.sub(stance_conflict_pat_norm, stance_conflict_repl_norm, s_txt)
            use_follow_this_shot = bool(eff_requires_follow_norm and s_idx_norm >= eff_follow_entry_idx_norm and not allow_camera_movement and cont_mode_norm == 'locked_stage_environment')
            s_txt = _scrub_vlm_defensive_refusal_and_freeze_clauses(
                s_txt,
                clean_in_no_suno,
                has_posture_or_garment_trans=bool(has_any_posture_or_bridge_norm or allows_turn_or_rear_norm or wants_garment_state_shift_norm),
                use_framing_follow=use_follow_this_shot,
            )
            s_txt = _scrub_unrequested_crowd_soundscape(s_txt, allow_crowd=allow_crowd_norm, is_indoor=is_indoor_scene)
            if s_txt and s_txt[-1] not in '.!?':
                s_txt = s_txt.rstrip(',;:- ') + '.'
            eff_shot_setting_lock = (
                f'Captured with fluid center-of-mass framing follow from <Picture 1>{light_clause} in {resolved_style} aesthetic.'
                if use_follow_this_shot else
                shot_setting_lock
            )
            if use_follow_this_shot:
                if shot_setting_lock and shot_setting_lock.lower() in s_txt.lower():
                    s_txt = re.sub(re.escape(shot_setting_lock), eff_shot_setting_lock, s_txt, flags=re.IGNORECASE)
                s_txt = re.sub(
                    r'(?i)\bholding\s+the\s+exact\s+[^)]*?\bcamera\s+distance\b',
                    f'maintaining {resolved_zoom} focal length with smooth center-of-mass framing follow',
                    s_txt,
                )
                s_txt = re.sub(
                    r'(?i)\b(?:following\s+the\s+locked-off\s+tripod[^.]*\.|at\s+the\s+constant\s+camera\s+distance\s+of\s+Frame\s+0\s+with\s+zero\s+scene\s+cuts\.)',
                    'while smoothly tracking <Subject 1>\'s shifting 3D center of mass in frame with zero scene cuts.',
                    s_txt,
                )
            has_explicit_story_beats_norm = bool(narrative_beat_plan and any(bool(b.get('from_explicit_acts', False)) for b in narrative_beat_plan))
            is_cut_shot_norm = bool(cont_mode_norm == 'hollywood_multi_scene_cuts' and (s_idx_norm >= 1 or re.search(r'(?i)^\[\s*SCENE[\s_-]*CUT\s*\]', s_txt)))
            is_vlm_authored_shot = (shot_k in vlm_provided_shot_keys)
            if not is_vlm_authored_shot:
                if has_s5_norm_auth:
                    if not re.search(r'(?i)\b(?:consistent\s+character\s+identity|preserves\s+exact\s+facial\s+identity|visual\s+medium)\b', s_txt):
                        s_txt = f'{s_txt} Consistent character identity, lighting, and visual medium.'.strip()
                else:
                    if not (has_explicit_story_beats_norm and is_cut_shot_norm):
                        if eff_shot_setting_lock.lower() not in s_txt.lower() and shot_setting_lock.lower() not in s_txt.lower():
                            s_txt = f'{s_txt} {eff_shot_setting_lock}'.strip()
                    if face_id_phrase[:24].lower() not in s_txt.lower():
                        attire_rear_lbl = 'consistent fabric materiality' if wants_garment_state_shift_norm else 'attire continuity'
                        face_id_clean = (
                            f'exact hairstyle silhouette, hair color, head-to-shoulder proportions, and {attire_rear_lbl}'
                            if active_rear_view_state else
                            re.sub(r'(?i)^preserving\s+', '', face_id_phrase).strip()
                        )
                        shot_cam_tail = (
                            'while smoothly tracking <Subject 1>\'s shifting 3D center of mass in frame with zero scene cuts.'
                            if use_follow_this_shot else
                            cam_dist_tail
                        )
                        if shot_vis_mode in ('exterior_vehicle_or_aerial', 'environment_cutaway'):
                            s_txt = f'{s_txt} Maintaining consistent visual medium and coherent exterior geometry {shot_cam_tail}'
                        elif has_explicit_story_beats_norm and s_idx_norm >= 1:
                            s_txt = f'{s_txt} <Subject 1> preserves exact facial identity and visual style from <Picture 1>.'
                        elif shot_vis_mode == 'interior_or_closeup':
                            s_txt = f'{s_txt} <Subject 1> preserves {face_id_clean} and subtle natural micro-motion {shot_cam_tail}'
                        else:
                            s_txt = f'{s_txt} <Subject 1> preserves {face_id_clean} and coherent natural motion {shot_cam_tail}'
            sec_map[shot_k] = s_txt
    s5_cam_shift_pat_norm = re.compile(
        r'(?i)\b(?:camera\s+(?:angle\s+)?(?:shifts?|lowers?|rises?|tilts?|pans?|moves?|tracks?|zooms?|pulls?\s+(?:in|back)|pushes?\s+in|cuts?\s+to)|close[-\s]?up\s+of|high[-\s]?angle\s+shot|low[-\s]?angle\s+shot|extreme\s+close[-\s]?up)\b'
    )
    s5_has_cam_shift_norm = bool(has_s5_norm_auth and (s5_cam_shift_pat_norm.search(s5_norm_ev_joined) or s5_cam_shift_pat_norm.search(joined_shots_low)))
    if not sec_map.get('[Constraints]'):
        cam_c_tag = (
            safe_cam_move if allow_camera_movement else (
                'adaptive reference-matched camera framing and smooth angle transitions'
                if s5_has_cam_shift_norm else (
                    f'{resolved_zoom} focal length with smooth center-of-mass framing follow'
                    if eff_requires_follow_norm else
                    f'{resolved_zoom} constant camera distance'
                )
            )
        )
        attire_c_lbl = 'consistent fabric materiality and anatomical proportions' if wants_garment_state_shift_norm else 'attire materials'
        id_lock_tag = (
            f'The subject species and morphology ({face_id_phrase})'
            if (is_non_human_norm or not age_prof_shot['age_label']) else
            f'The character identity ({age_prof_shot["age_label"]}{age_diff_phrase}), {face_id_phrase}, {attire_c_lbl}'
        )
        if cont_mode_norm == 'hollywood_multi_scene_cuts':
            sec_map['[Constraints]'] = f'{id_lock_tag}, and {resolved_style} visual medium remain 100% locked across all editorial scene cuts throughout the {resolved_duration} ({num_target_shots}-window) film sequence.'
        elif cont_mode_norm == 'continuous_one_shot':
            sec_map['[Constraints]'] = f'{id_lock_tag}, {cam_c_tag}, and {resolved_style} visual medium remain 100% locked across the continuous one-shot {resolved_duration} ({num_target_shots}-window) camera traversal as the environment evolves naturally.'
        else:
            c_light_seg = f'{resolved_lighting} lighting, ' if str(resolved_lighting or '').strip().lower() not in ('', 'auto') else ''
            sec_map['[Constraints]'] = f'{id_lock_tag}, {cam_c_tag}, {c_light_seg}and {resolved_style} visual medium remain 100% locked across the entire unbroken single-take {resolved_duration} ({num_target_shots}-window) duration.'
    else:
        c_existing = _normalize_nested_subject_tags(str(sec_map['[Constraints]'] or '').strip())
        if wants_garment_state_shift_norm:
            c_existing = re.sub(
                r'(?i)(?:the\s+)?[^.;:\n]*?\b(?:wardrobe|outfit|clothing|attire|garments?|underwear|panties|lingerie|bra|crop\s+top|top|jacket|coat|stockings|skirt|dress|shorts|jeans|pants)\b[^.;:\n]*?\bremains?\s+(?:100%\s+|strictly\s+|completely\s+|securely\s+|firmly\s+)?(?:unchanged|untouched|static|fixed|intact|in\s+place(?:\s+with\s+no\s+[^.;:\n]+)?)(?:\s+throughout\s+the\s+(?:entire\s+)?sequence)?',
                'Garment materiality and anatomical proportions remain consistent throughout the natural wardrobe transition',
                c_existing,
            )
            c_existing = re.sub(
                r'(?i)\b(?:exact\s+outfit(?:/garments)?|no\s+clothing\s+(?:swaps?|changes?)(?:\s+or\s+exposure\s+changes?)?|zero\s+clothing\s+(?:swaps?|changes?)(?:\s+or\s+exposure\s+changes?)?|no\s+(?:garment\s+slip(?:\s+or\s+exposure)?|wardrobe\s+shift|exposure(?:\s+changes?)?))\b',
                'consistent fabric materiality and anatomical proportions throughout the wardrobe transition',
                c_existing,
            )
        if s5_has_cam_shift_norm and not allow_camera_movement:
            c_existing = re.sub(
                r'(?i)\b(?:locked\s+(?:medium|close-up|wide|full)\s+shot(?:,\s*no\s+zoom(?:\s+or\s+pan)?)?|no\s+zoom\s+or\s+pan|camera\s+remains?\s+(?:a\s+)?(?:strictly\s+|completely\s+)?(?:static\s+)?locked-off\s+tripod(?:\s+throughout)?|(?:strictly\s+|static\s+)?locked-off\s+tripod(?:\s+camera)?)\b',
                'adaptive reference-matched camera framing and smooth angle transitions',
                c_existing,
            )
        elif eff_requires_follow_norm and not allow_camera_movement:
            c_existing = re.sub(
                r'(?i)\b(?:camera\s+remains?\s+(?:a\s+)?(?:strictly\s+|completely\s+)?(?:static\s+)?locked-off\s+tripod(?:\s+throughout)?|(?:strictly\s+|static\s+)?locked-off\s+tripod(?:\s+camera)?)\b',
                'consistent lens focal length with smooth center-of-mass framing follow',
                c_existing,
            )
        c_existing = re.sub(
            r'(?i)(?:\bfacial\s+expressions[^.;\n]*?\b(?:are\s+|remain\s+)?(?:100%\s+|strictly\s+)?locked\b|\bno\s+facial\s+expression\s+resets?\b|\bno\s+expression\s+(?:changes?|shifts?|resets?)\b)',
            'Character facial identities remain consistent while facial expressions, mouth and tongue articulation, breathing, and posture transitions flow naturally',
            c_existing,
        )
        sec_map['[Constraints]'] = c_existing
    aud_mode = str(resolved_audio_mode or 'sfx_only').lower()
    clean_in_audio_pos = _strip_negated_audio_clauses(str(clean_in or ''))
    has_explicit_dialogue_in_prompt = bool(
        re.search(
            r'(?i)<d>[^<]{1,}</d>|\b(?:speaks?|spoke|speaking|speech|dialogue|talks?|talking|says?|said|whispers?|whispered|whispering|murmurs?|murmured|monologue|narrat(?:es?|ing)|interview(?:ing|s|ed)?|anchor|teleprompter|tells?|told|asks?|asked|answers?|answered|replies|replied|shouts?|shouted|cries?|cried|pratar|pratade|säger|sa|sade|talar|talade|viskar|viskade|frågar|frågade|svarar|svarade|mumlar|mumlade|dialog|intervju)\b|["“”«»„「『]',
            clean_in_audio_pos,
        )
    )
    wants_singing = (aud_mode == 'bgm_with_vocals')
    wants_speech = (aud_mode == 'sfx_and_speech') and has_explicit_dialogue_in_prompt
    wants_sfx_and_vocal_breath = (aud_mode == 'sfx_and_speech') and (not has_explicit_dialogue_in_prompt)
    wants_music = (aud_mode in ('instrumental_bgm', 'bgm_with_vocals'))
    music_scrub_pat = r'(?i)\b(?:non-diegetic\s+music|background\s+music|dance\s+music|club\s+music|electronic\s+beat|pop\s+beat|house\s+beat|rhythmic\s+beat|bassline|handclaps|musical\s+score|orchestral\s+score|cinematic\s+score|soundtrack|orchestra|orchestral|symphony|symphonic|synth(?:esizer)?(?:\s+pad)?|techno|piano|violin|cello|guitar|drums?\s+beat|percussion|melody|harmonic\s+progression|ambient\s+underscore|bgm)\b'
    vocal_scrub_pat = r'(?i)\b(?:with\s+)?(?:ethereal\s+|female\s+|male\s+|haunting\s+|soft\s+|breathy\s+|wordless\s+|operatic\s+|studio\s+|lead\s+)?(?:singing|sings|sung|vocals?|vocalist|lyrics|song\s+lyrics|choir|ballad|voiceover|chant(?:ing)?|a\s+cappella|humming|soprano|alto|tenor|baritone)\b'
    if wants_singing:
        back_pat = r'(?i)\b(?:turns?\s+around(?:\s+and\s+walks?\s+away)?|turning\s+around|spins?\s+around|spinning\s+around|twirls?(?:\s+around)?|twirling|pirouettes?|360[-\s]?degree|walks?\s+away(?:\s+from\s+(?:the\s+)?camera)?|walking\s+away(?:\s+from\s+(?:the\s+)?camera)?|with\s+(?:her|his|their)\s+back\s+(?:turned|to\s+the\s+camera)|from\s+behind|rear[-\s]?view|back\s+of\s+(?:her|his|their)\s+head)\b'
        user_wants_side_gaze = bool(re.search(r'(?i)\b(?:look(?:s|ing)?\s+away|far\s+wall|side\s+profile|scan(?:s|ning)?\s+the\s+(?:room|wall|horizon))\b', str(clean_in or '')))
        side_scan_pat = r'(?i)\b(?:eyes\s+scanning\s+the\s+(?:[\w\'-]+\s+){0,3}(?:far\s+wall|side\s+wall|distant\s+wall)|gaz(?:es|ing)\s+off[-\s]?screen\s+away\s+from\s+(?:the\s+)?camera|turn(?:s|ing)?\s+(?:her|his|their)\s+head\s+sharply\s+away\s+from\s+(?:the\s+)?camera)\b'
        sing_b1_repl = (
            'facing the camera directly in tight close-up facial framing with natural vocal expression'
            if is_closeup_face_norm else
            'facing the camera directly in full posture with natural vocal expression'
        )
        sing_shot_repl = (
            'remaining facing the camera lens in tight close-up facial framing and singing expressively with natural lip-sync'
            if is_closeup_face_norm else
            'remaining facing the camera lens in full-posture scale and singing expressively with natural lip-sync'
        )
        sing_perf_tail = (
            'expressive close-up facial micro-movements'
            if is_closeup_face_norm else
            'expressive body performance'
        )
        wants_fwd_loco_sing = bool(
            re.search(r'(?i)\b(?:walks?|walking|runs?|running|sprints?|sprinting|rides?|riding|drives?|driving|climbs?|climbing|strides?|striding|går|springer|åker|kör|rider)\b', clean_in)
            and not re.search(r'(?i)\b(?:(?:walks?|walking|runs?|running|rides?|riding|moves?|moving|steps?|stepping)\s+backwards?|baklänges|moonwalk\w*|backar)\b', clean_in)
        )
        if not is_dynamic_env_mode and not allows_turn_or_rear_norm and not wants_fwd_loco_sing:
            b1 = re.sub(back_pat, sing_b1_repl, b1)
        sing_rear_latched = False
        for (s_idx_sing, shot_k) in enumerate(shot_keys):
            if sec_map.get(shot_k):
                is_post_follow_sing = bool(eff_requires_follow_norm and s_idx_sing >= int(eff_follow_entry_idx_norm))
                is_post_bridge_sing = bool((slot5_pose_bridge_active and s_idx_sing >= int(slot5_entry_shot_idx)) or is_post_follow_sing or allows_turn_or_rear_norm or wants_fwd_loco_sing)
                s_sing = sec_map[shot_k] if (is_dynamic_env_mode or is_post_bridge_sing) else re.sub(back_pat, sing_shot_repl, sec_map[shot_k])
                sing_rear_latched = _shot_holds_rear_view(s_sing, prev_rear_latched=sing_rear_latched) if allows_turn_or_rear_norm else False
                if not user_wants_side_gaze and not is_dynamic_env_mode and not is_post_bridge_sing:
                    s_sing = re.sub(side_scan_pat, 'keeping expressive frontal-to-three-quarter eye contact with the camera lens', s_sing)
                if not sing_rear_latched:
                    s_sing = re.sub(r'(?i)\b(?:firmly\s+closed\s+mouth(?:\s+and\s+(?:fierce|focused)\s+silent\s+expression)?|fierce\s+silent\s+expression|serene\s+silent\s+expression|focused\s+silent\s+expression|silent\s+focused\s+intensity|in\s+silent\s+(?:reverence|focus))\b', 'expressive parted lips singing the lead vocals with natural lip-sync articulation', s_sing)
                if 'singing' not in s_sing.lower() and 'lip-sync' not in s_sing.lower():
                    sing_dist_clause = (
                        'in dynamic cinematic framing'
                        if is_dynamic_env_mode else (
                            'while smoothly tracking center-of-mass framing'
                            if is_post_follow_sing else (
                                'in tight close-up facial framing at constant camera distance'
                                if is_closeup_face_norm else
                                'at constant camera distance'
                            )
                        )
                    )
                    if sing_rear_latched:
                        s_sing = f'{s_sing.rstrip(".")}. <Subject 1> continues singing the lead vocals expressively {sing_dist_clause} with natural vocal phrasing and fluid 3D rear-view body performance.'
                    else:
                        s_sing = f'{s_sing.rstrip(".")}. <Subject 1> sings the lead vocals expressively {sing_dist_clause} with synchronized vocal articulation and {sing_perf_tail}.'
                sec_map[shot_k] = s_sing
    elif wants_speech:
        detected_spoken_lang = _detect_spoken_dialogue_language(f"{clean_in}\n" + "\n".join(str(sec_map.get(k, '') or '') for k in shot_keys))
        spoken_shot_flags = []
        for (s_idx_sp, shot_k) in enumerate(shot_keys):
            if sec_map.get(shot_k):
                s_sp = re.sub(music_scrub_pat, 'natural environmental acoustics', sec_map[shot_k])
                s_sp, shot_has_spoken_line = _normalize_dialogue_tags_and_language(s_sp, spoken_lang=detected_spoken_lang)
                spoken_shot_flags.append(bool(shot_has_spoken_line))
                if shot_has_spoken_line:
                    s_sp = re.sub(vocal_scrub_pat, 'natural spoken voice', s_sp)
                    # Protect parenthesized continuity recap ('Continuing seamlessly from Shot K (...)') so prior-shot silent cues are not mutated into garbled lip-sync prose
                    m_br_sp = re.match(r'^(\s*Continuing\s+seamlessly\s+from\s+(?:the\s+final\s+frame\s+of\s+)?Shot\s+\d+(?:\s*\([^)\n]*\))?,?\s*)(.*)$', s_sp, flags=re.IGNORECASE | re.DOTALL)
                    _sp_lip_pat = r'(?i)\b(?:firmly\s+closed\s+mouth(?:\s+and\s+(?:fierce|focused)\s+silent\s+expression)?|closed\s+mouth|tightly\s+closed\s+lips|fierce\s+silent\s+expression|serene\s+silent\s+expression|focused\s+silent\s+expression|silent\s+focused\s+intensity|in\s+silent\s+(?:reverence|focus)|without\s+speaking)\b'
                    _sp_lip_rep = 'expressive parted lips and active jaw articulation speaking with natural syllable-accurate lip-sync'
                    if m_br_sp:
                        br_hdr_sp = re.sub(r'(?i)\b(?:without\s+speaking|silently\s+without\s+speaking)\b', 'in quiet poise', m_br_sp.group(1))
                        br_body_sp = re.sub(_sp_lip_pat, _sp_lip_rep, m_br_sp.group(2))
                        s_sp = f'{br_hdr_sp}{br_body_sp}'
                    else:
                        s_sp = re.sub(_sp_lip_pat, _sp_lip_rep, s_sp)
                    if shot_k not in vlm_provided_shot_keys:
                        if 'lip-sync' not in s_sp.lower() and 'speaks' not in s_sp.lower():
                            s_sp = f'{s_sp.rstrip(".")}. <Subject 1> speaks in clear {detected_spoken_lang} with natural open-mouth lip-sync matching the spoken dialogue.'
                else:
                    s_sp = re.sub(vocal_scrub_pat, 'natural environmental ambience', s_sp)
                    s_sp = re.sub(
                        r'(?i),?\s*(?:as|while)\s+(?:<+\s*(?:main[_\s-]*)?subject\s*\d+\s*>+|the\s+protagonist|she|he|they|[A-Z][a-z]{1,15})\s+'
                        r'(?:gently\s+|softly\s+|quietly\s+|faintly\s+)?(?:whispers?|murmurs?|mutters?|utters?|speaks?|says?|talks?|replies?)\b(?=\s*[,);:.!?])',
                        '',
                        s_sp,
                    )
                    s_sp = re.sub(r'(?i)\s*<Subject\s*\d+>\s+speaks\s+in\s+clear\s+[^.!?]*[.!?]?', '', s_sp).strip()
                    if (shot_k not in vlm_provided_shot_keys) and (not re.search(r'(?i)\b(?:in\s+(?:quiet\s+|complete\s+)?silence|silently|without\s+speaking|zero\s+spoken|closed\s+lips|lips\s+(?:remain\s+)?(?:softly\s+|gently\s+)?closed)\b', s_sp)):
                        s_sp = f'{s_sp.rstrip(".")}. <Subject 1> remains in quiet silence with softly closed lips and zero spoken dialogue, accompanied only by ambient environmental foley.'
                sec_map[shot_k] = s_sp
    elif wants_sfx_and_vocal_breath:
        for shot_k in shot_keys:
            if sec_map.get(shot_k):
                s_vb = re.sub(music_scrub_pat, 'natural room acoustics', sec_map[shot_k])
                s_vb = _scrub_sfx_vocal_triggers(re.sub(vocal_scrub_pat, 'natural breathing and physical foley', s_vb), clean_in)
                sec_map[shot_k] = s_vb
    elif wants_music:
        for shot_k in shot_keys:
            if sec_map.get(shot_k):
                cleaned_m = _scrub_sfx_vocal_triggers(re.sub(vocal_scrub_pat, 'crisp diegetic foley', sec_map[shot_k]), clean_in)
                if has_orc_tusks_norm:
                    cleaned_m = re.sub(
                        r'(?i)\b(?:firmly\s+closed\s+mouth(?:\s+and\s+(?:fierce|focused)\s+silent\s+expression)?|tightly\s+closed\s+lips|closed\s+mouth)\b',
                        'natural expression with two sharp protruding white lower-jaw tusks clearly visible outside the lips',
                        cleaned_m,
                    )
                sec_map[shot_k] = cleaned_m
    else:
        for shot_k in shot_keys:
            if sec_map.get(shot_k):
                cleaned_shot = _scrub_sfx_vocal_triggers(re.sub(vocal_scrub_pat, 'crisp diegetic foley', re.sub(music_scrub_pat, 'crisp diegetic foley', sec_map[shot_k])), clean_in)
                if has_orc_tusks_norm:
                    cleaned_shot = re.sub(
                        r'(?i)\b(?:firmly\s+closed\s+mouth(?:\s+and\s+(?:fierce|focused)\s+silent\s+expression)?|tightly\s+closed\s+lips|closed\s+mouth)\b',
                        'natural expression with two sharp protruding white lower-jaw tusks clearly visible outside the lips',
                        cleaned_shot,
                    )
                sec_map[shot_k] = cleaned_shot
    if wants_singing:
        if not sec_map.get('[Overall Soundscape]'):
            sec_map['[Overall Soundscape]'] = 'Clear, upfront studio lead vocals and expressive singing synchronized frame-for-frame with <Subject 1>\'s mouth, lip, and jaw articulation.'
        if not sec_map.get('[Non-Diegetic Music]'):
            sec_map['[Non-Diegetic Music]'] = f'Continuous atmospheric cinematic background score with synchronized lead vocals locked to the scene mood from 0.0s through {cut_2}.'
    elif wants_speech:
        detected_spoken_lang_os = _detect_spoken_dialogue_language(f"{clean_in}\n" + "\n".join(str(sec_map.get(k, '') or '') for k in shot_keys))
        raw_os = sec_map.get('[Overall Soundscape]', '')
        raw_os = re.sub(r'(?i)\b(?:strictly\s+)?(?:dry\s+diegetic\s+audio\s+only\s*:\s*)?(?:no|zero|without)\s+(?:diegetic\s+|background\s+|instrumental\s+|ambient\s+)?(?:music|musical\s+score|score|soundtrack|piano|synth(?:\s+pads?)?|strings?|guitar|drums?|orchestra(?:l)?)[^.;]*[.;]?', '', raw_os).strip()
        raw_os = re.sub(music_scrub_pat, 'natural room acoustics', raw_os)
        raw_os = re.sub(vocal_scrub_pat, 'natural spoken dialogue', raw_os)
        raw_os = re.sub(r'(?i)\b(?:no\s+singing|no\s+vocals)[^.;]*[.;]?', '', raw_os).strip()
        has_mixed_silent_shots_os = bool(spoken_shot_flags) and any(spoken_shot_flags) and (not all(spoken_shot_flags))
        if has_mixed_silent_shots_os:
            voice_tail_os = f'Clear, natural {detected_spoken_lang_os} spoken dialogue during spoken shots and realistic diegetic foley in natural room acoustics.'
        else:
            voice_tail_os = f'Clear, natural {detected_spoken_lang_os} spoken dialogue and realistic diegetic foley in natural room acoustics.'
        raw_os_already_covers_voice = bool(
            re.search(r'(?i)\b(?:whisper(?:ed|s|ing)?|murmur(?:ed|s|ing)?|spoken|dialogue|voice|words|speech|breath)\b', raw_os)
        )
        if len(raw_os) >= 18:
            sec_map['[Overall Soundscape]'] = raw_os if raw_os_already_covers_voice else f'{raw_os.rstrip(".")}. {voice_tail_os}'
        else:
            sec_map['[Overall Soundscape]'] = voice_tail_os
        sec_map.pop('[Non-Diegetic Music]', None)
    elif wants_sfx_and_vocal_breath:
        raw_os = _scrub_sfx_vocal_triggers(sec_map.get('[Overall Soundscape]', ''), clean_in)
        raw_os = re.sub(r'(?i)\b(?:strictly\s+)?(?:dry\s+diegetic\s+audio\s+only\s*:\s*)?(?:no|zero|without)\s+(?:diegetic\s+|background\s+|instrumental\s+|ambient\s+)?(?:music|musical\s+score|score|soundtrack|piano|synth(?:\s+pads?)?|strings?|guitar|drums?|orchestra(?:l)?)[^.;]*[.;]?', '', raw_os).strip()
        raw_os = re.sub(music_scrub_pat, 'natural room acoustics', raw_os)
        raw_os = re.sub(vocal_scrub_pat, 'natural breathing and vocal expressions', raw_os)
        raw_os = re.sub(r'(?i)\b(?:no\s+singing|no\s+vocals)[^.;]*[.;]?', '', raw_os).strip()
        sec_map['[Overall Soundscape]'] = (
            f'{raw_os.rstrip(".")}; realistic diegetic physical foley, natural breathing, and natural room acoustics synchronized with the visual action.'
            if len(raw_os) >= 18 else
            'Realistic diegetic physical foley, natural breathing, and intimate room acoustics synchronized with the visual action.'
        )
        sec_map.pop('[Non-Diegetic Music]', None)
    elif wants_music:
        raw_os = _scrub_sfx_vocal_triggers(sec_map.get('[Overall Soundscape]', ''))
        raw_os = re.sub(vocal_scrub_pat, 'crisp diegetic foley', raw_os)
        raw_os = re.sub(music_scrub_pat, 'natural environmental acoustics', raw_os)
        sec_map['[Overall Soundscape]'] = raw_os if len(raw_os) >= 18 else 'Clear, balanced diegetic environmental ambience, natural acoustics, and realistic physical foley synchronized with the visual movement.'
        raw_ndm = sec_map.get('[Non-Diegetic Music]', '')
        raw_ndm = re.sub(r'(?i);?\s*strictly\s+no\s+singing[^.]*\.?', '', raw_ndm).strip()
        raw_ndm = re.sub(vocal_scrub_pat, 'instrumental texture', raw_ndm)
        raw_ndm = re.sub(r'(?i)\b(?:no\s+singing|no\s+vocals|no\s+lyrics|no\s+human\s+voice|without\s+vocals)[^.;]*[.;]?', '', raw_ndm).strip()
        suno_sum_clean = str(suno_music_summary or '').strip()
        if suno_sum_clean and (len(raw_ndm) < 18 or re.search(r'(?i)\b(?:rising\s+string\s+motif|slow,?\s+cinematic\s+instrumental\s+score|orchestral\s+strings)\b', raw_ndm)):
            sec_map['[Non-Diegetic Music]'] = f'Conditioned 32kHz instrumental music track ({suno_sum_clean}) driving the rhythmic pacing and atmosphere seamlessly from 0.0s through {cut_2}.'
        else:
            sec_map['[Non-Diegetic Music]'] = (
                raw_ndm if len(raw_ndm) >= 18 else
                f'Atmospheric instrumental cinematic underscore with deep rhythmic percussion, strings, and ambient textures from 0.0s through {cut_2}.'
            )
    else:
        raw_os = _scrub_sfx_vocal_triggers(sec_map.get('[Overall Soundscape]', ''), clean_in)
        raw_os = re.sub(music_scrub_pat, 'crisp physical foley', raw_os)
        raw_os = re.sub(vocal_scrub_pat, 'natural environmental ambience', raw_os)
        raw_os = re.sub(r'(?i)\bcrunching\s+snow(?:\s+underfoot)?,?\s*', 'quiet room ambience, ' if is_indoor_scene else 'natural outdoor ambience, ', raw_os)
        raw_os = re.sub(r'(?i)\b(?:strictly\s+)?(?:dry\s+diegetic\s+audio\s+only\s*:\s*)?(?:no|zero|without)\s+(?:diegetic\s+|background\s+|instrumental\s+|ambient\s+)?(?:music|musical\s+score|score|soundtrack|piano|synth(?:\s+pads?)?|strings?|guitar|drums?|orchestra(?:l)?|singing|vocals|human\s+speech|dialogue)[^.;]*[.;]?', '', raw_os).strip()
        raw_os = re.sub(r'(?i)\b(?:spoken\s+dialogue|speech|human\s+voice|voiceover)\b', 'natural ambience', raw_os).strip()
        has_intimate_vocal_foley = bool(
            re.search(
                r'(?i)\b(?:moan(?:s|ing)?|gigg(?:le|les|ling|ly)|breath(?:e|es|ing)|pant(?:s|ing)?|sigh(?:s|ing)?|gasp(?:s|ing)?|groan(?:s|ing)?|laugh(?:s|ing)?|chuckl(?:e|es|ing)|stön(?:ar|ande)?|fniss(?:ar|ande)?|andas)\b',
                str(clean_in or ''),
            )
        )
        base_sfx_os = (
            raw_os if len(raw_os) >= 18 else (
                (
                    'Realistic quiet room foley: natural breathing, soft sighs, and subtle fabric movement synchronized with the action.'
                    if has_intimate_vocal_foley else
                    'Realistic indoor foley: quiet room acoustics and subtle fabric and movement sounds synchronized with the action.'
                )
                if is_indoor_scene else
                'Realistic environmental foley: natural ambient air and physical movement acoustics synchronized with the action.'
            )
        )
        sec_map['[Overall Soundscape]'] = (
            f'{base_sfx_os.rstrip(".")}; natural quiet room acoustics and realistic diegetic foley.'
            if has_intimate_vocal_foley else
            f'{base_sfx_os.rstrip(".")}; realistic environmental foley and physical acoustics.'
        )
        sec_map.pop('[Non-Diegetic Music]', None)
    if not is_nsfw or rating_tier == 'sfw':
        sfw_tag = (
            'Strictly Safe-For-Work (SFW) family-friendly scene.'
            if is_non_human_norm else (
                'Strictly Safe-For-Work (SFW) non-nude scene preserving 100% of the exact reference outfit, garment cut, accessories, and lower-body attire.'
                if has_reference_image else
                'Strictly Safe-For-Work (SFW) scene; the character is fully clothed in modest, non-revealing full-coverage attire.'
            )
        )
        if 'safe-for-work' not in b1.lower() and 'fully clothed' not in b1.lower():
            b1 = f'{b1} {sfw_tag}'.strip()
        for shot_k in shot_keys + ['[Constraints]']:
            if sec_map.get(shot_k):
                sec_map[shot_k] = _scrub_nsfw_terms_for_sfw(sec_map[shot_k])
        if 'safe-for-work' not in sec_map.get('[Constraints]', '').lower():
            sec_map['[Constraints]'] = f"{sec_map.get('[Constraints]', '').strip()} {sfw_tag}".strip()
    for snd_h in ('[Overall Soundscape]', '[Non-Diegetic Music]'):
        if sec_map.get(snd_h):
            sec_map[snd_h] = _scrub_unrequested_crowd_soundscape(sec_map[snd_h], allow_crowd=allow_crowd_norm, is_indoor=is_indoor_scene)
    s5_ev_blob_norm = ' '.join([str((ev.get('event_text', '') if isinstance(ev, dict) else ev) or '') for ev in (slot5_window_events or [])])
    s5_frame0_forb_tokens = _extract_novel_tokens_from_text(s5_ev_blob_norm, clean_in_no_suno) if s5_ev_blob_norm else set()
    if s5_frame0_forb_tokens and (has_reference_image or float(slot5_timeline_entry_sec or 0.0) >= 0.5 or len(slot5_window_events or []) >= 2):
        b1_scrubbed = _scrub_future_slot5_spoilers(b1, s5_frame0_forb_tokens, preserve_baseline_hint=b1)
        if len(b1_scrubbed) >= 24:
            b1 = b1_scrubbed
        va_scrubbed = _scrub_future_slot5_spoilers(visual_anchor, s5_frame0_forb_tokens, preserve_baseline_hint=visual_anchor)
        if len(va_scrubbed) >= 24:
            visual_anchor = va_scrubbed
    b1 = _scrub_unrequested_crowd_soundscape(
        _scrub_vlm_defensive_refusal_and_freeze_clauses(b1, clean_in_no_suno, has_posture_or_garment_trans=has_any_posture_or_bridge_norm, use_framing_follow=False),
        allow_crowd=allow_crowd_norm,
        is_indoor=is_indoor_scene,
    )
    visual_anchor = _scrub_unrequested_crowd_soundscape(
        _scrub_vlm_defensive_refusal_and_freeze_clauses(visual_anchor, clean_in_no_suno, has_posture_or_garment_trans=has_any_posture_or_bridge_norm, use_framing_follow=False),
        allow_crowd=allow_crowd_norm,
        is_indoor=is_indoor_scene,
    )
    b1 = _deduplicate_llm_repetition_loops(
        _sanitize_krea2_prose_and_runaway_clauses(b1, is_block1_image=True),
        is_constraints=False,
        style_target=resolved_style,
    )
    visual_anchor = _deduplicate_llm_repetition_loops(
        _strip_leaked_reference_slot_meta_labels(visual_anchor),
        is_constraints=False,
        style_target=resolved_style,
    )
    # Never allow spoken dialogue tags or quoted lines inside [Master Scene & Visual Theme] (prevents dialogue bleed into every shot window)
    visual_anchor = re.sub(r'(?is)<d>.*?</d>', '', visual_anchor)
    visual_anchor = re.sub(r'(?i)</?d>', '', visual_anchor)
    visual_anchor = re.sub(r'["“”«»][^"“”«»\n]*["“”«»]', '', visual_anchor)
    visual_anchor = re.sub(
        r'(?i)(?:,?\s+|\s+)(?:as|while|and)\s+(?:(?:she|he|they|<subject\s*\d+>|<main_subject\s*\d+>|the\s+[\w\-]+)\s+)?'
        r'(?:softly\s+|quietly\s+|gently\s+|calmly\s+|breathily\s+)?'
        r'(?:whispers?|murmurs?|speaks?|says?|utters?|replies?|mutters?)\b[^.!?]*',
        '',
        visual_anchor,
    )
    visual_anchor = re.sub(r'\s{2,}', ' ', visual_anchor).strip(' ,;:-')
    b2_lines = ['BLOCK 2', f'[Master Scene & Visual Theme]\n{visual_anchor}']
    named_cast_norm = _extract_user_named_cast(clean_in_no_suno)
    active_sec_order = sec_order if wants_music else [h for h in sec_order if h != '[Non-Diegetic Music]']
    for h in active_sec_order:
        if h in sec_map and str(sec_map[h]).strip():
            sec_txt = _sanitize_krea2_prose_and_runaway_clauses(sec_map[h].strip(), is_block1_image=False)
            if h.startswith('[Shot '):
                sec_txt = _strip_leaked_actor_visual_key(sec_txt)
                sec_txt = _energize_static_fine_motor_phrases(sec_txt, user_prompt=clean_in_no_suno)
                if named_cast_norm:
                    sec_txt = re.sub(
                        r"(?i)\bthe\s+(?:seated|reclining|prone|supine)\s+(?:woman|girl|female|figure)(['’]s)?\b",
                        lambda m: f"{named_cast_norm[0]}{m.group(1) or ''}",
                        sec_txt,
                    )
                    if len(named_cast_norm) >= 2 and re.search(rf'\b{re.escape(named_cast_norm[1])}\b', sec_txt):
                        sec_txt = re.sub(
                            r"(?i)\bthe\s+(?:woman|girl|female)(['’]s)?\b",
                            lambda m: f"{named_cast_norm[0]}{m.group(1) or ''}",
                            sec_txt,
                        )
            elif h == '[Constraints]':
                sec_txt = re.sub(
                    r'(?i)Absolute\s+skeletal\s+rigging\s+integrity\s*:\s*[^.\n]+\.\s*',
                    '',
                    sec_txt,
                ).strip()
                if has_s5_norm_auth:
                    sec_txt = re.sub(r'(?i),?\s*\bno\s+scene\s+cuts\b', '', sec_txt)
                    sec_txt = re.sub(r'\s*,\s*,+', ', ', sec_txt).strip(' ,')
            sec_txt = _deduplicate_llm_repetition_loops(
                sec_txt,
                is_constraints=(h == '[Constraints]'),
                style_target=resolved_style,
            )
            if sec_txt:
                b2_lines.append(f'{h}\n{sec_txt}')
    return (b1, '\n\n'.join(b2_lines))


_AUDIO_VIDEO_ONLY_NEG_TERM_PAT = re.compile(
    r'(?i)\b(?:'
    r'background\s+music|non-diegetic\s+music|musical\s+score|soundtrack|instrumental\s+music|'
    r'orchestra|synth|drums|guitar|piano|melody|singing|lead\s+vocals|song\s+lyrics|choir|'
    r'musical\s+ballad|chanting|opera|spoken\s+voiceover\s+narration|spoken\s+narration|'
    r'text-to-speech\s+monologue|open\s+mouth\s+singing|closed\s+mouth\s+during\s+vocals|'
    r'static\s+frozen\s+mouth|ventriloquist\s+dummy\s+jaw|out-of-sync\s+lip\s+movement|'
    r'distorted\s+audio|audio\s+clipping|loud\s+static|'
    r'camera\s+zoom-in|dolly-in|push-in|camera\s+pan|whip-pan|zoom-out|hard\s+jump\s+cut|'
    r'motion\s+smear|afterimage|temporal\s+flickering|morphing\s+body(?:\s+mass)?|'
    r'robotic\s+jerky\s+twitching|static\s+frozen\s+pose|stiff\s+wooden\s+mannequin\s+body|'
    r'stiff\s+lifeless\s+posture|jumping\s+out\s+of\s+frame|walking\s+away\s+from\s+camera|'
    r'spinning\s+around|unprompted\s+clothing\s+appearing\s+mid-shot|vanishing\s+limb|'
    r'disappearing\s+limbs?|missing\s+arm|detached\s+hand|floating\s+hand|disconnected\s+limbs?|severed\s+limb'
    r')\b'
)
_CJK_SPAN_PAT = re.compile(r'[\u3000-\u303f\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uff00-\uffef]+')


def sanitize_modern_dit_negative_prompt(
    text: str,
    strip_audio_video: bool = False,
    strip_cjk: bool = True,
    max_terms: int = 0,
) -> str:
    """Clean SD1.5-style (:1.6–:1.95) attention-weight syntax and domain-mismatched tokens for DiT/LLM encoders (Krea 2, Flux, MOSS, Qwen-Image, MiniMax H3)."""
    s = str(text or '').strip()
    if not s:
        return ''
    # Iteratively unwrap SD1.5 weighted parentheses: (a, b:1.85) -> a, b
    for _ in range(5):
        prev = s
        s = re.sub(r'\(([^()]+?):\s*\d+(?:\.\d+)?\s*\)', r'\1', s)
        s = re.sub(r'(?<=\S):\s*\d+(?:\.\d+)?(?=\s*(?:,|$|\)))', '', s)
        if s == prev:
            break
    # Strip stray empty parens / redundant brackets
    s = s.replace('(', '').replace(')', '')
    if strip_cjk:
        s = _CJK_SPAN_PAT.sub('', s)
    raw_parts = [re.sub(r'\s+', ' ', p).strip(' ,;:.|-') for p in s.split(',')]
    out_parts = []
    seen = set()
    for part in raw_parts:
        if not part or len(part) < 2:
            continue
        if strip_audio_video and _AUDIO_VIDEO_ONLY_NEG_TERM_PAT.search(part):
            continue
        k = part.lower()
        if k in seen:
            continue
        seen.add(k)
        out_parts.append(part)
        if int(max_terms) > 0 and len(out_parts) >= int(max_terms):
            break
    return ', '.join(out_parts)


_CHARACTER_IDENTITY_SHEET_CACHE = {}


def _clean_character_sheet_field(val: str, max_len: int = 120) -> str:
    s = re.sub(r'\s+', ' ', str(val or '')).strip(' .,:;-•*"\'')
    if not s:
        return ''
    s = re.sub(r'(?i)\b(?:image\s*#?\d+|picture\s*#?\d+|reference\s+(?:image|slot|photo)|slot\s*#?\d+)\b', '', s)
    s = re.sub(r'\s{2,}', ' ', s).strip(' .,:;-')
    if s.lower() in ('none', 'n/a', 'na', 'unknown', 'not visible', 'unspecified', 'no', 'nothing'):
        return ''
    return s[:max_len].strip(' ,;:-')


def _parse_character_identity_traits_from_text(text: str) -> dict:
    raw = str(text or '').strip()
    out = {
        'hair_style': '',
        'eye_color': '',
        'accessories': '',
        'base_outfit': '',
        'art_style': '',
        'framing': '',
        'full_body_outfit': '',
    }
    if not raw:
        return {
            'hair_style': '',
            'eye_color': '',
            'accessories': '',
            'base_outfit': '',
            'art_style': '',
            'framing': '',
            'full_body_outfit': '',
            'is_closeup': False,
            'summary': '',
        }
    for line in raw.splitlines():
        m_kv = re.match(
            r'^\s*[-*]?\s*(HAIR|EYES|EYE\s*COLOR|ACCESSORIES|OUTFIT|CLOTHING|WARDROBE|FULL[_\s-]*BODY[_\s-]*(?:OUTFIT|WARDROBE)|ART[_\s-]*STYLE|STYLE|FRAMING|SHOT[_\s-]*FRAMING)\s*[:=-]\s*(.+)$',
            line.strip(),
            flags=re.IGNORECASE,
        )
        if not m_kv:
            continue
        k_up = re.sub(r'[\s_-]+', '', m_kv.group(1).upper())
        v_cl = _clean_character_sheet_field(m_kv.group(2), max_len=160)
        if not v_cl:
            continue
        if k_up == 'HAIR' and not out['hair_style']:
            out['hair_style'] = v_cl[:110]
        elif k_up in ('EYES', 'EYECOLOR') and not out['eye_color']:
            out['eye_color'] = v_cl[:64]
        elif k_up == 'ACCESSORIES' and not out['accessories']:
            out['accessories'] = v_cl[:110]
        elif k_up in ('OUTFIT', 'CLOTHING', 'WARDROBE') and not out['base_outfit']:
            out['base_outfit'] = v_cl[:140]
        elif k_up in ('FULLBODYOUTFIT', 'FULLBODYWARDROBE') and not out['full_body_outfit']:
            out['full_body_outfit'] = v_cl[:150]
        elif k_up in ('ARTSTYLE', 'STYLE') and not out['art_style']:
            out['art_style'] = v_cl[:96]
        elif k_up in ('FRAMING', 'SHOTFRAMING') and not out['framing']:
            fr_low = v_cl.lower()
            if any(tok in fr_low for tok in ('extreme close', 'close-up', 'close up', 'closeup', 'headshot', 'tight portrait', 'face only')):
                out['framing'] = 'close_up'
            elif any(tok in fr_low for tok in ('full-body', 'full body', 'fullbody', 'head-to-toe', 'head to toe', 'wide shot')):
                out['framing'] = 'full_body'
            elif any(tok in fr_low for tok in ('upper-body', 'upper body', 'waist-up', 'waist up', 'medium', 'half-body', 'bust', 'chest-up')):
                out['framing'] = 'upper_body'
            else:
                out['framing'] = v_cl[:32].lower().replace(' ', '_')
    if not out['hair_style']:
        _hair_cands = (
            r'(?i)\b((?:very\s+)?(?:jet[-\s]?black|pitch[-\s]?black|raven|dark|black|brunette|brown|chestnut|auburn|ginger|red|copper|blonde|golden|platinum|silver|white|grey|gray|pink|blue|violet)(?:[\s,-]+(?:very\s+long|long|waist[-\s]?length|chest[-\s]?length|shoulder[-\s]?length|mid[-\s]?length|medium[-\s]?length|short|cropped|wavy|straight|curly|flowing|cascading|layered|messy|sleek|glossy|parted|thick|loose)){1,4}\s+hair(?:,?\s+(?:with\s+|and\s+)?(?:soft\s+|wispy\s+|feathered\s+|curtain\s+|side[-\s]?swept\s+)?(?:bangs|fringe))?)\b',
            r'(?i)\b((?:very\s+long|long|waist[-\s]?length|chest[-\s]?length|shoulder[-\s]?length|medium[-\s]?length|mid[-\s]?length|short|cropped|curly|wavy|straight|messy|braided|flowing|swept|layered|dark|black|raven|jet[-\s]?black|brunette|brown|chestnut|auburn|ginger|red|copper|blonde|platinum|silver|white|grey|gray|pink|blue|violet)(?:[\s,-]+(?:long|short|wavy|straight|curly|flowing|layered|messy|sleek|glossy|parted|dark|light|deep|black|brown|blonde|red|auburn|silver|white|platinum|ash|golden|copper|with\s+(?:side[-\s]?swept\s+|soft\s+|wispy\s+|curtain\s+)?bangs|with\s+fringe|ponytail|twin[-\s]?tails|braids?)){0,5}\s+hair(?:,?\s+(?:with\s+|and\s+)?(?:soft\s+|wispy\s+|feathered\s+|curtain\s+|side[-\s]?swept\s+)?(?:bangs|fringe))?)\b',
        )
        for _hp in _hair_cands:
            m_hair = re.search(_hp, raw)
            if m_hair:
                out['hair_style'] = _clean_character_sheet_field(m_hair.group(1), max_len=96)
                break
    if not out['eye_color']:
        m_eye = re.search(
            r'(?i)\b((?:natural\s+)?(?:piercing\s+|bright\s+|deep\s+|pale\s+|soft\s+|warm\s+|dark\s+|light\s+|icy[-\s]?|steel[-\s]?|emerald[-\s]?|sapphire[-\s]?|crystal[-\s]?|ocean[-\s]?|amber[-\s]?|honey[-\s]?)?(?:blue|green|hazel|brown|grey|gray|amber|violet|blue[-\s]?green|blue[-\s]?grey|green[-\s]?gold)\s+eyes?)\b',
            raw,
        )
        if m_eye:
            ev = _clean_character_sheet_field(m_eye.group(1), max_len=48)
            ev = re.sub(r'(?i)\b(?:piercing|bright|glowing|luminous|radiant|electric|neon|vivid|fiery|laser|demon)\b\s*', '', ev).strip(' ,;:-')
            if ev and not re.search(r'(?i)\b(?:glowing|fiery|laser|neon|demon|red)\b', ev):
                out['eye_color'] = ev
    if not out['accessories']:
        acc_hits = []
        for pat_a in (
            r'(?i)\b(?:small\s+|delicate\s+|thin\s+)?(?:gold|silver|black|steel)\s+(?:hoop\s+)?(?:septum|nose|lip|eyebrow)\s+(?:ring|piercing)\b',
            r'(?i)\b(?:black\s+|leather\s+|velvet\s+|silver\s+|gold\s+)?choker\b',
            r'(?i)\b(?:wire[-\s]?framed\s+|black[-\s]?framed\s+|red[-\s]?framed\s+|round\s+)?(?:glasses|eyeglasses|spectacles)\b',
            r'(?i)\b(?:silver\s+|gold\s+|hoop\s+|stud\s+)?earrings?\b',
            r'(?i)\b(?:delicate\s+|silver\s+|gold\s+)?necklace\b',
            r'(?i)\b(?:subtle\s+|light\s+|soft\s+)?freckles\b',
            r'(?i)\b(?:forearm\s+|arm\s+|sleeve\s+|floral\s+)?tattoos?\b',
        ):
            m_a = re.search(pat_a, raw)
            if m_a:
                tok_a = _clean_character_sheet_field(m_a.group(0), max_len=42)
                if tok_a and tok_a.lower() not in [x.lower() for x in acc_hits]:
                    acc_hits.append(tok_a)
        if acc_hits:
            out['accessories'] = ', '.join(acc_hits[:4])
    if not out['base_outfit']:
        m_out = re.search(
            r'(?i)\b(?:wearing|dressed\s+in|clad\s+in)\s+([^.;!\n]{6,120})',
            raw,
        )
        if m_out:
            cand_out = _clean_character_sheet_field(m_out.group(1), max_len=120)
            cand_out = re.split(r'(?i)\b(?:standing|walking|sitting|looking|holding|inside|in\s+a|in\s+the|on\s+the|at\s+the|under)\b', cand_out, maxsplit=1)[0].strip(' ,;:-')
            if len(cand_out) >= 5:
                out['base_outfit'] = cand_out
    if not out['framing']:
        if re.search(r'(?i)\b(?:extreme\s+close[-\s]?up|close[-\s]?up\s+portrait|tight\s+portrait|headshot|face\s+does\s+not\s+fully\s+fit)\b', raw):
            out['framing'] = 'close_up'
        elif re.search(r'(?i)\b(?:full[-\s]?body|head[-\s]?to[-\s]?toe|standing\s+full)\b', raw):
            out['framing'] = 'full_body'
        elif re.search(r'(?i)\b(?:upper[-\s]?body|waist[-\s]?up|medium\s+shot|half[-\s]?body)\b', raw):
            out['framing'] = 'upper_body'
    if not out['art_style']:
        m_st = re.search(
            r'(?i)\b((?:hyper[-\s]?realistic|photorealistic|cinematic\s+35mm|live[-\s]?action|fine\s+art\s+digital\s+portraiture|realistic\s+editorial\s+photography|anime|stylized\s+3d|oil\s+painting)[^.;!\n]{0,40})',
            raw,
        )
        if m_st:
            out['art_style'] = _clean_character_sheet_field(m_st.group(1), max_len=72)
    eff_outfit = out['full_body_outfit'] or out['base_outfit']
    if out['full_body_outfit'] and not out['base_outfit']:
        out['base_outfit'] = out['full_body_outfit']
    out['is_closeup'] = bool(out['framing'] == 'close_up')
    parts = []
    if out['hair_style']:
        parts.append(f"hair: {out['hair_style']}")
    if out['eye_color']:
        eye_v = out['eye_color'] if out['eye_color'].lower().startswith('natural ') else f"natural {out['eye_color']}"
        parts.append(f"eyes: {eye_v}")
    if out['accessories']:
        parts.append(f"accessories: {out['accessories']}")
    if eff_outfit:
        parts.append(f"outfit: {eff_outfit}")
    if out['art_style']:
        parts.append(f"style: {out['art_style']}")
    out['summary'] = '; '.join(parts)
    return out


def extract_or_resolve_character_identity_sheet(
    pil_r2=None,
    b64_r2_url: str = '',
    pil_r3=None,
    b64_r3_url: str = '',
    refpack_prompt_hint: str = '',
    user_scene_input: str = '',
    vlm_model_name: str = '',
    lm_studio_endpoint: str = '',
    compiler_seed: int = 42,
    keep_vlm_hot: bool = False,
    allow_vlm_vision: bool = True,
    vlm_runner=None,
    synthesize_closeup_outfit: bool = True,
) -> dict:
    import hashlib as _hl_cs
    r2_sig = _hl_cs.md5(str(b64_r2_url or '').encode('utf-8')).hexdigest()[:16] if b64_r2_url else ('r2pil' if pil_r2 is not None else '')
    r3_sig = _hl_cs.md5(str(b64_r3_url or '').encode('utf-8')).hexdigest()[:16] if b64_r3_url else ('r3pil' if pil_r3 is not None else '')
    hint_clean = str(refpack_prompt_hint or '').strip()
    hint_sig = _hl_cs.md5(hint_clean.lower().encode('utf-8')).hexdigest()[:12] if hint_clean else ''
    cache_key = ('v2_char_sheet', r2_sig, r3_sig, hint_sig, bool(synthesize_closeup_outfit)) if (r2_sig or r3_sig or hint_sig) else None
    if cache_key and cache_key in _CHARACTER_IDENTITY_SHEET_CACHE:
        cached = dict(_CHARACTER_IDENTITY_SHEET_CACHE[cache_key])
        cached['source'] = 'cache_hit'
        return cached
    merged = {
        'hair_style': '',
        'eye_color': '',
        'accessories': '',
        'base_outfit': '',
        'full_body_outfit': '',
        'art_style': '',
        'framing': '',
        'is_closeup': False,
        'summary': '',
        'source': 'none',
    }
    vlm_raw = ''
    if allow_vlm_vision and (pil_r2 is not None or pil_r3 is not None):
        outfit_rule = (
            "OUTFIT: <visible garments and colors; if close_up and lower body is cropped, describe the visible collar/shoulders AND synthesize one consistent matching full-body outfit (top, jacket/coat, pants/skirt, boots/shoes) matching the character's palette and era>"
            if synthesize_closeup_outfit
            else "OUTFIT: <upper-body and lower-body garments and colors visible in the reference, or none>"
        )
        cs_sys = (
            "You are a forensic visual character continuity inspector for film & LoRA dataset preparation. "
            "Inspect the provided reference image(s) and output strictly 6 concise lines with NO markdown, NO numbering, and NO extra commentary:\n"
            "HAIR: <exact hair length, cut/silhouette, texture, bangs/part, and natural color>\n"
            "EYES: <exact natural iris/eye color in plain words, e.g. natural icy blue eyes or warm brown eyes>\n"
            "ACCESSORIES: <eyewear, jewelry, septum/nose ring, choker, earrings, freckles, visible tattoos, or none>\n"
            "ART_STYLE: <exact rendering/photographic medium, e.g. photorealistic live-action 35mm cinema portrait or fine art realistic portraiture>\n"
            "FRAMING: <exactly one of: close_up, upper_body, full_body>\n"
            f"{outfit_rule}"
        )
        cs_usr = (
            "Extract the character's locked visual identity & wardrobe continuity sheet from the reference image(s). "
            + ("Image #1 is the character identity reference; Image #2 is the outfit reference." if (pil_r2 is not None and pil_r3 is not None) else "Image #1 is the character reference.")
            + (f" Optional character note: {hint_clean[:240]}" if hint_clean else '')
        )
        try:
            if callable(vlm_runner):
                vlm_raw = str(vlm_runner(cs_sys, cs_usr, pil_r2, pil_r3) or '')
            else:
                raw_vlm_nm = str(vlm_model_name or '').strip()
                for _vtag in ('[LOCAL] ', '[CLOUD] ', '[LOCAL]', '[CLOUD]'):
                    if raw_vlm_nm.startswith(_vtag):
                        raw_vlm_nm = raw_vlm_nm[len(_vtag):].strip()
                is_exp_lm = _is_explicit_lm_studio_model_selection(raw_vlm_nm)
                loc_p = _resolve_local_vlm_path(raw_vlm_nm) if (raw_vlm_nm and not is_exp_lm) else None
                if loc_p is None and (not is_exp_lm):
                    try:
                        for _cand_vlm in discover_dynamic_vlm_models():
                            if _is_explicit_lm_studio_model_selection(_cand_vlm):
                                continue
                            _cand_p = _resolve_local_vlm_path(_cand_vlm)
                            if _cand_p is not None:
                                loc_p = _cand_p
                                break
                    except Exception:
                        pass
                cs_extra = [pil_r3] if (pil_r2 is not None and pil_r3 is not None) else []
                cs_primary = pil_r2 if pil_r2 is not None else pil_r3
                cs_b64s = [u for u in (b64_r2_url, b64_r3_url) if u]
                if loc_p is not None:
                    if loc_p.is_file() and loc_p.suffix.lower() == '.gguf' and cs_b64s:
                        vlm_raw = str(_run_local_gguf_vlm(gguf_path=loc_p, system_instruction=cs_sys, user_scene_input=cs_usr, b64_urls=cs_b64s, compiler_seed=compiler_seed, max_tokens=200, n_ctx=2048) or '')
                    elif loc_p.is_dir() or loc_p.is_file():
                        vlm_raw = str(_run_local_transformers_vlm(model_dir=loc_p, system_instruction=cs_sys, user_scene_input=cs_usr, pil_img=cs_primary, compiler_seed=compiler_seed, extra_pil_imgs=cs_extra, max_new_tokens=180, keep_model_hot=keep_vlm_hot, min_new_tokens=32) or '')
                if (not vlm_raw) and str(lm_studio_endpoint or '').strip().startswith('http') and cs_b64s:
                    ep_cs = str(lm_studio_endpoint).strip()
                    u_parts_cs = [{'type': 'text', 'text': cs_usr + '\n/no_think'}]
                    for u_c in cs_b64s:
                        u_parts_cs.append({'type': 'image_url', 'image_url': {'url': u_c}})
                    pl_cs = {
                        'messages': [{'role': 'system', 'content': cs_sys + '\n/no_think'}, {'role': 'user', 'content': u_parts_cs}],
                        'temperature': 0.1,
                        'max_tokens': 220,
                        'chat_template_kwargs': {'enable_thinking': False},
                    }
                    req_cs = urllib.request.Request(ep_cs, data=json.dumps(pl_cs).encode('utf-8'), headers={'Content-Type': 'application/json'}, method='POST')
                    with urllib.request.urlopen(req_cs, timeout=12) as r_cs:
                        if r_cs.status == 200:
                            d_cs = json.loads(r_cs.read().decode('utf-8'))
                            vlm_raw = _strip_vlm_think_blocks(str(((d_cs.get('choices') or [{}])[0].get('message') or {}).get('content') or ''))
        except Exception:
            vlm_raw = ''
    vis_parsed = _parse_character_identity_traits_from_text(vlm_raw) if vlm_raw else {}
    hint_parsed = _parse_character_identity_traits_from_text(hint_clean) if hint_clean else {}
    user_parsed = _parse_character_identity_traits_from_text(user_scene_input) if (user_scene_input and not vis_parsed.get('summary')) else {}
    for fk in ('hair_style', 'eye_color', 'accessories', 'base_outfit', 'full_body_outfit', 'art_style', 'framing'):
        merged[fk] = str(vis_parsed.get(fk) or hint_parsed.get(fk) or user_parsed.get(fk) or '').strip()
    if merged['full_body_outfit'] and not merged['base_outfit']:
        merged['base_outfit'] = merged['full_body_outfit']
    elif merged['base_outfit'] and not merged['full_body_outfit']:
        merged['full_body_outfit'] = merged['base_outfit']
    merged['is_closeup'] = bool(merged['framing'] == 'close_up')
    # Deterministic close-up wardrobe fallback if VLM still returned empty outfit for a tight portrait
    if synthesize_closeup_outfit and merged['is_closeup'] and not merged['base_outfit']:
        merged['base_outfit'] = 'fitted matte black high-collar jacket over a dark charcoal top, dark fitted jeans, and matte black ankle boots'
        merged['full_body_outfit'] = merged['base_outfit']
    parts_m = []
    if merged['hair_style']:
        parts_m.append(f"hair: {merged['hair_style']}")
    if merged['eye_color']:
        ev_m = merged['eye_color'] if merged['eye_color'].lower().startswith('natural ') else f"natural {merged['eye_color']}"
        parts_m.append(f"eyes: {ev_m}")
    if merged['accessories']:
        parts_m.append(f"accessories: {merged['accessories']}")
    if merged['base_outfit']:
        parts_m.append(f"outfit: {merged['base_outfit']}")
    if merged['art_style']:
        parts_m.append(f"style: {merged['art_style']}")
    merged['summary'] = '; '.join(parts_m)
    if vis_parsed.get('summary'):
        merged['source'] = 'vlm_vision'
    elif hint_parsed.get('summary'):
        merged['source'] = 'refpack_hint'
    elif user_parsed.get('summary'):
        merged['source'] = 'prompt_fallback'
    if cache_key and merged['summary'] and (vis_parsed.get('summary') or hint_parsed.get('summary')):
        if len(_CHARACTER_IDENTITY_SHEET_CACHE) >= 32:
            _CHARACTER_IDENTITY_SHEET_CACHE.pop(next(iter(_CHARACTER_IDENTITY_SHEET_CACHE)), None)
        _CHARACTER_IDENTITY_SHEET_CACHE[cache_key] = dict(merged)
    return merged


def _scrub_positive_prompt_eye_negations(prompt_text: str, user_wants_supernatural_eyes: bool = False) -> str:
    """Remove negated glowing-eye phrases from positive prompts so DiT/CLIP encoders never attend to 'glowing'."""
    s = str(prompt_text or '')
    if not s or user_wants_supernatural_eyes:
        return s
    s = re.sub(
        r'(?i)\s*\([^()]*\b(?:never\s+glowing|not\s+glowing|no\s+glowing|non[-\s]?glowing|unlit\s+irises|zero\s+eye[-\s]?color\s+shift|red/orange)\b[^()]*\)',
        '',
        s,
    )
    s = re.sub(
        r'(?i),?\s*\b(?:never\s+glowing(?:\s+or\s+red/orange)?|not\s+glowing|no\s+glowing\s+eyes?|non[-\s]?glowing\s+(?:eyes?|irises)|natural\s+unlit\s+irises|zero\s+eye[-\s]?color\s+shift)\b',
        '',
        s,
    )
    s = re.sub(r'[ \t]{2,}', ' ', re.sub(r',[ \t]*,+', ', ', s))
    s = re.sub(r'[ \t]+\n', '\n', s)
    s = re.sub(r'\n[ \t]+', '\n', s)
    s = re.sub(r'\n{3,}', '\n\n', s).strip(' ,;:-')
    return s


def _inject_character_identity_sheet_into_prompt(prompt_text: str, char_sheet: dict, user_scene_input: str = '') -> str:
    base = str(prompt_text or '').strip()
    if not base or not isinstance(char_sheet, dict) or not char_sheet.get('summary'):
        return base
    u_low = str(user_scene_input or '').lower()
    wants_hair_override = bool(re.search(r'(?i)\b(?:bob\s+cut|short\s+bob|pixie\s+cut|short\s+hair|shaved\s+head|buzz\s*cut|bald|haircut|new\s+hairstyle|dyed\s+hair|kort\s+hår|pagefrisyr)\b', u_low))
    wants_eye_override = bool(re.search(r'(?i)\b(?:glowing\s+eyes?|red\s+eyes?|orange\s+eyes?|fiery\s+eyes?|demon\s+eyes?|cat[-\s]?slit|cyborg\s+eyes?|laser\s+eyes?|lysande\s+ögon|röda\s+ögon)\b', u_low))
    wants_outfit_override = bool(re.search(r'(?i)\b(?:wearing\s+(?:a|an|the|her|his)?\s*[a-z]{3,}|dressed\s+in\b|changes?\s+into\b|naked|nude|bikini|lingerie|swimsuit|evening\s+gown|wedding\s+dress|spacesuit|medieval\s+armor|klädd\s+i)\b', u_low))
    base = _scrub_positive_prompt_eye_negations(base, user_wants_supernatural_eyes=wants_eye_override)
    base_low = base.lower()
    inject_bits = []
    hair_v = str(char_sheet.get('hair_style') or '').strip()
    if hair_v and (not wants_hair_override):
        hair_has_tok = bool(re.search(r'(?i)\b(?:hair|braid|ponytail|bangs|locks|tresses)\b', base_low))
        if not hair_has_tok:
            inject_bits.append(f'keeping exact {hair_v}')
        elif 'long' in hair_v.lower() and ('long' not in base_low) and ('waist' not in base_low) and ('shoulder' not in base_low):
            inject_bits.append(f'keeping exact {hair_v}')
    eye_v = str(char_sheet.get('eye_color') or '').strip()
    eye_v = re.sub(r'(?i)\b(?:piercing|bright|glowing|luminous|radiant|electric|neon|vivid|fiery|laser|demon)\b\s*', '', eye_v).strip(' ,;:-')
    if eye_v and (not wants_eye_override):
        eye_norm = eye_v if eye_v.lower().startswith('natural ') else f'natural {eye_v}'
        eye_color_words = [w for w in re.findall(r'[a-z]+', eye_v.lower()) if w not in ('natural', 'eyes', 'eye', 'color', 'iris')]
        if not any((f'{w} eye' in base_low or f'{w} iris' in base_low) for w in eye_color_words):
            inject_bits.append(f'with {eye_norm}')
    acc_v = str(char_sheet.get('accessories') or '').strip()
    if acc_v and acc_v.split(',')[0].strip().lower() not in base_low:
        inject_bits.append(acc_v)
    outfit_v = str(char_sheet.get('base_outfit') or '').strip()
    if outfit_v and (not wants_outfit_override):
        o_words = [w for w in re.findall(r'[a-z]{4,}', outfit_v.lower()) if w not in ('wearing', 'with', 'dark', 'light', 'black', 'white', 'matching')]
        if o_words and not any(w in base_low for w in o_words[:4]):
            inject_bits.append(f'wearing {outfit_v}')
    if not inject_bits:
        return base
    return f"{base.rstrip('. ')}. Character visual continuity lock: {', '.join(inject_bits)}."


def _merge_custom_and_auto_negative_guards(custom_neg: str, priority_guards: str, *, strip_audio_video: bool, max_terms: int = 0) -> str:
    c_str = str(custom_neg or '').strip()
    g_str = str(priority_guards or '').strip()
    if g_str and c_str:
        combined = f'{g_str}, {c_str}'
    else:
        combined = g_str or c_str
    return sanitize_modern_dit_negative_prompt(
        combined,
        strip_audio_video=strip_audio_video,
        strip_cjk=True,
        max_terms=max_terms,
    )


def execute_qwenvl_story_compiler(user_scene_input: str, vlm_model_name: str, master_duration: str, style_target: str, subject_1_age: str, age_difference: str, camera_movement: str, lm_studio_endpoint: str, vram_cleanup_after: bool, camera_zoom: str='medium-shot', lighting_ambient: str='auto', custom_subject_1_age: str='', custom_age_difference: str='', custom_camera_movement: str='', custom_style_or_lighting: str='', custom_duration_seconds: float=0.0, compiler_seed: int=42, reference_image=None, content_rating_mode: str=CONTENT_RATING_MODE_PRESETS[0], ref_image_2_person=None, ref_image_3_clothing=None, ref_image_4_background=None, slot2_is_dual_subject: bool=False, audio_soundtrack_mode: str=AUDIO_SOUNDTRACK_MODE_PRESETS[0], subject_stance_posture: str=SUBJECT_STANCE_POSTURE_PRESETS[0], body_choreography_preset: str=BODY_CHOREOGRAPHY_PRESETS[0], camera_trajectory_arc: str=CAMERA_TRAJECTORY_ARC_PRESETS[0], background_extras_crowd: str=BACKGROUND_EXTRAS_CROWD_PRESETS[0], custom_negative_prompt: str='', scene_continuity_mode: str=SCENE_CONTINUITY_MODES[0], ref_motion_strip=None, slot5_kinematic_telemetry: dict=None, slot5_timeline_entry_sec: float=0.0, suno_music_summary: str='', slot5_actual_duration_sec: float=0.0, custom_image_negative_prompt: str='', custom_video_negative_prompt: str='', slot5_focus_mode: str='', ref_motion_keyframes=None, image_only_compact: bool=False, keep_vlm_hot: bool=False, direct_bypass_vlm: bool=False, refpack_prompt_hint: str=''):
    wc_rng_eng = random.Random(int(compiler_seed) ^ 0x5A17D7A1)
    (user_scene_input, _wc_u_hits) = _resolve_dynamic_prompt_wildcards(user_scene_input, wc_rng_eng)
    (custom_subject_1_age, _) = _resolve_dynamic_prompt_wildcards(custom_subject_1_age, wc_rng_eng)
    (custom_age_difference, _) = _resolve_dynamic_prompt_wildcards(custom_age_difference, wc_rng_eng)
    (custom_camera_movement, _) = _resolve_dynamic_prompt_wildcards(custom_camera_movement, wc_rng_eng)
    (custom_style_or_lighting, _) = _resolve_dynamic_prompt_wildcards(custom_style_or_lighting, wc_rng_eng)
    (custom_negative_prompt, _) = _resolve_dynamic_prompt_wildcards(custom_negative_prompt, wc_rng_eng)
    (custom_image_negative_prompt, _) = _resolve_dynamic_prompt_wildcards(custom_image_negative_prompt, wc_rng_eng)
    (custom_video_negative_prompt, _) = _resolve_dynamic_prompt_wildcards(custom_video_negative_prompt, wc_rng_eng)
    user_scene_input = _normalize_common_prompt_typos(user_scene_input)
    rng = random.Random(int(compiler_seed))
    eff_audio_mode = _resolve_audio_soundtrack_mode(audio_soundtrack_mode, user_scene_input)
    resolved_stance = _resolve_dropdown_custom_or_random(subject_stance_posture, SUBJECT_STANCE_POSTURE_PRESETS, '', rng, SUBJECT_STANCE_POSTURE_PRESETS[0])
    resolved_choreo = _resolve_dropdown_custom_or_random(body_choreography_preset, BODY_CHOREOGRAPHY_PRESETS, '', rng, BODY_CHOREOGRAPHY_PRESETS[0])
    resolved_arc = _resolve_dropdown_custom_or_random(camera_trajectory_arc, CAMERA_TRAJECTORY_ARC_PRESETS, '', rng, CAMERA_TRAJECTORY_ARC_PRESETS[0])
    resolved_extras = _resolve_dropdown_custom_or_random(background_extras_crowd, BACKGROUND_EXTRAS_CROWD_PRESETS, '', rng, BACKGROUND_EXTRAS_CROWD_PRESETS[0])
    rating_tier = _resolve_content_rating_tier(content_rating_mode, user_scene_input, resolved_stance, resolved_choreo, resolved_extras)
    is_nsfw = (rating_tier != 'sfw')
    resolved_continuity_mode = resolve_scene_continuity_mode(
        scene_continuity_mode=scene_continuity_mode,
        user_scene_input=user_scene_input,
        subject_stance_posture=resolved_stance,
        body_choreography_preset=resolved_choreo,
        camera_trajectory_arc=resolved_arc,
    )
    is_dynamic_continuity = resolved_continuity_mode in ('continuous_one_shot', 'hollywood_multi_scene_cuts')
    dir_3ax = _resolve_3axis_director_directives(resolved_stance, resolved_choreo, resolved_arc, user_scene_input=user_scene_input, background_extras_crowd=resolved_extras, slot2_is_dual_subject=slot2_is_dual_subject, age_difference=age_difference)
    cast_info = dir_3ax['cast_info']
    resolved_age = _resolve_dropdown_custom_or_random(subject_1_age, SUBJECT_AGE_PRESETS, custom_subject_1_age, rng, '25-year-old')
    resolved_age_diff = _resolve_dropdown_custom_or_random(age_difference, AGE_DIFFERENCE_PRESETS, custom_age_difference, rng, 'same age')
    _u_cam_low_02 = str(user_scene_input or '').lower()
    _prompt_explicit_static_cam_02 = bool(
        (not str(custom_camera_movement or '').strip())
        and re.search(r'\b(?:camera\s+(?:holds?\s+(?:steady|still)|remains?\s+(?:still|steady|locked|fixed)|stays?\s+(?:still|steady|locked|fixed)|is\s+(?:still|steady|locked|fixed))|framing\s+remains?\s+(?:locked|steady|still)|static\s+(?:locked|tripod)?\s*camera|locked[-\s]?off\s+camera|kameran\s+(?:står|håller\s+sig)\s+stilla|stilla\s+kamera)\b', _u_cam_low_02)
        and not re.search(r'\b(?:tracking\s+shot|dolly|orbit|pan(?:ning|s)?\s+(?:left|right|across)|crane|steadicam|handheld\s+follow|walking\s+down|runs?\s+through)\b', _u_cam_low_02)
    )
    _prompt_describes_own_cam_02 = bool(
        (not str(custom_camera_movement or '').strip())
        and (
            _prompt_explicit_static_cam_02
            or re.search(
                r'\b(?:the\s+camera\s+(?:holds?|stays?|remains?|glides?|drifts?|moves?|tracks?|pans?|tilts?|slowly|gently|subtly|locks?)|subtle\s+(?:glide|dutch\s+angle|camera|pan|push|drift)|dutch\s+angle|medium[-\s]?wide\s+angle|steady\s+(?:medium|close[-\s]?up|wide|camera|framing)|kameran\s+(?:glider|rör\s+sig|stannar|håller))\b',
                _u_cam_low_02,
            )
        )
    )
    allow_cam_move = False if _prompt_explicit_static_cam_02 else (_is_intentional_camera_movement_requested(camera_movement, custom_camera_movement, user_scene_input) or bool(dir_3ax['force_camera_move']) or is_dynamic_continuity)
    if _prompt_explicit_static_cam_02:
        resolved_cam_move = CAMERA_MOVEMENT_PRESETS[0]
    elif _prompt_describes_own_cam_02 and (not dir_3ax['arc_phrase']):
        resolved_cam_move = 'natural scene-directed camera framing'
        print('[EZ-QWEN3-VL] 🎥 Scene prompt specifies its own camera direction -> letting scene camera win over global EZ [02] dropdown.')
    elif dir_3ax['arc_phrase']:
        resolved_cam_move = dir_3ax['arc_phrase']
    elif str(camera_movement or '').strip().lower() == 'random':
        moving_pool = [p for p in CAMERA_MOVEMENT_PRESETS if 'locked-off' not in p.lower()]
        resolved_cam_move = rng.choice(moving_pool) if moving_pool else CAMERA_MOVEMENT_PRESETS[0]
    elif is_dynamic_continuity and str(camera_movement or '').strip().lower().startswith('locked-off') and not str(custom_camera_movement or '').strip():
        resolved_cam_move = 'low-angle medium-wide tracking shot with a handheld camera aesthetic' if resolved_continuity_mode == 'continuous_one_shot' else 'smooth crane-up reveal transitioning into an anamorphic push-in'
    elif allow_cam_move:
        resolved_cam_move = _resolve_dropdown_custom_or_random(camera_movement, CAMERA_MOVEMENT_PRESETS, custom_camera_movement, rng, CAMERA_MOVEMENT_PRESETS[0])
    else:
        resolved_cam_move = CAMERA_MOVEMENT_PRESETS[0]
    style_custom_arg = custom_style_or_lighting if str(style_target).strip().lower() == 'custom' else ''
    light_custom_arg = custom_style_or_lighting if str(lighting_ambient).strip().lower() == 'custom' else ''
    resolved_style = _resolve_dropdown_custom_or_random(style_target, STYLE_TARGET_PRESETS, style_custom_arg, rng, 'realism')
    resolved_zoom = _resolve_dropdown_custom_or_random(camera_zoom, CAMERA_ZOOM_PRESETS, '', rng, 'medium-shot')
    if (
        re.search(r'\b(?:close[-\s]?up\s+portrait|extreme\s+close[-\s]?up|tight,?\s*artistic\s+crop|tight\s+crop\s+(?:on|of)\s+(?:her|his|their)\s+face)\b', _u_cam_low_02)
        and not re.search(r'\b(?:wide\s+shot|full[-\s]?body|establishing\s+shot|medium[-\s]?wide|long\s+shot)\b', _u_cam_low_02)
        and str(resolved_zoom or '').strip().lower() not in ('extreme-close-up', 'close-up', 'macro-lens')
    ):
        resolved_zoom = 'close-up'
    resolved_lighting = _resolve_dropdown_custom_or_random(lighting_ambient, LIGHTING_AMBIENT_PRESETS, light_custom_arg, rng, 'auto')
    _light_drop_low_02 = str(lighting_ambient or '').strip().lower()
    if _light_drop_low_02 not in ('', 'auto', 'random', 'custom') and str(resolved_lighting or '').strip().lower() not in ('', 'auto'):
        _scene_has_explicit_light_02 = bool(
            re.search(
                r'\b(?:dimly\s+lit|table\s+lamp|single\s+lamp|lamplight|amber\s+lamp|warm\s+(?:amber|golden|lamp|glow|light|lighting)|soft\s+golden\s+light|faint\s+glow|candle(?:light|lit)?|moon(?:light|lit)?|sun(?:light|lit|set|rise)|daylight|golden\s+hour|overcast|fireplace|firelight|torchlight|streetlamp(?:s)?|obsidian\s+room|dark\s+room|near\s+darkness|shadowy|twilight|dusk|dawn|natural\s+window\s+light|soft\s+natural\s+light|bordslampa|stearinljus|dagsljus|månljus|solljus|skymning|gryning|dunkelt\s+upplyst|varm\s+belysning)\b',
                _u_cam_low_02,
            )
        )
        _preset_light_toks_02 = [
            tok for tok in re.findall(r'[a-z]{3,}', str(resolved_lighting or '').lower())
            if tok not in ('light', 'lighting', 'ambient', 'auto', 'glow', 'soft', 'dark', 'night', 'room', 'scene', 'style', 'mood', 'and', 'the', 'with')
        ]
        _scene_matches_preset_light_02 = bool(_preset_light_toks_02) and any(tok in _u_cam_low_02 for tok in _preset_light_toks_02)
        if _scene_has_explicit_light_02 and (not _scene_matches_preset_light_02):
            print(f"[EZ-QWEN3-VL] 💡 Scene prompt specifies its own lighting -> letting scene lighting win over global EZ [02] dropdown '{resolved_lighting}'.")
            resolved_lighting = 'auto'
    md_low = str(master_duration or '20-second').strip().lower()
    if md_low == 'custom' and float(custom_duration_seconds) > 0.0:
        resolved_duration = f'{int(round(float(custom_duration_seconds)))}-second'
    else:
        resolved_duration = _resolve_dropdown_custom_or_random(master_duration, MASTER_DURATION_PRESETS, '', rng, '20-second')
    m_num = re.search('(\\d+(?:\\.\\d+)?)', str(resolved_duration))
    dur_seconds_val = float(m_num.group(1)) if m_num else 20.0
    search_dirs = _get_default_vault_search_dirs()
    is_licensed = _verify_cinematrix_license_active(search_dirs)
    dur_map = {'30-second': ('10.0s', '20.0s'), '20-second': ('6.5s', '13.5s'), '15-second': ('5.0s', '10.0s'), '10-second': ('3.3s', '6.6s'), '5-second': ('1.6s', '3.3s')}
    if resolved_duration in dur_map:
        (cut_1, cut_2) = dur_map[resolved_duration]
    else:
        cut_1 = f'{round(dur_seconds_val / 3.0, 2)}s'
        cut_2 = f'{round(dur_seconds_val * 2.0 / 3.0, 2)}s'
    (pil_ref, b64_ref_url) = _tensor_to_pil_and_b64(reference_image)
    (pil_r2, b64_r2_url) = _tensor_to_pil_and_b64(ref_image_2_person)
    (pil_r3, b64_r3_url) = _tensor_to_pil_and_b64(ref_image_3_clothing)
    (pil_r4, b64_r4_url) = _tensor_to_pil_and_b64(ref_image_4_background)
    (pil_m5, b64_m5_url) = _tensor_to_pil_and_b64(ref_motion_strip, max_dim_limit=1280, encode_jpeg=True)
    (pil_m5_frames, b64_m5_frames) = _extract_keyframe_pils_and_b64s(ref_motion_keyframes, max_frames=12, max_dim_limit=768, encode_jpeg=True)
    s5_focus_auth_02 = _resolve_slot5_focus_authority(slot5_focus_mode)
    has_slot2_single_identity_override = bool(
        pil_r2 is not None
        and (not slot2_is_dual_subject)
        and (not bool(cast_info['has_multi_main_cast']))
    )
    identity_probe_pil = pil_r2 if has_slot2_single_identity_override else pil_ref
    ref_orc_info = _detect_reference_orc_species_and_skin(identity_probe_pil, user_scene_input)
    eff_user_scene_for_prof = str(user_scene_input or '').strip()
    if ref_orc_info.get('has_visible_tusks') and not _extract_prompt_morphology_profile(eff_user_scene_for_prof)['has_tusks']:
        eff_user_scene_for_prof = f"{ref_orc_info['trait_clause']}. {eff_user_scene_for_prof}".strip('. ')
    style_prof = _get_style_compiler_profile(resolved_style, eff_user_scene_for_prof)
    aesthetic_rule = style_prof['rule']
    style_low = str(resolved_style or 'realism').strip().lower()
    resolved_cam_move = _sanitize_camera_movement_for_settings(resolved_cam_move, resolved_zoom, style_low, allow_camera_movement=allow_cam_move, user_scene_input=eff_user_scene_for_prof, background_extras_crowd=resolved_extras)
    raw_u_scene = str(user_scene_input or '').strip()
    has_slot5_motion_only = ('KINETIC ACTION & BODY CHOREOGRAPHY GUIDE' in raw_u_scene) or (pil_m5 is not None) or (len(pil_m5_frames) >= 2)
    has_slot5_scene_directive = ('Reference Video Slot #5' in raw_u_scene) and (not has_slot5_motion_only)
    is_i2i_ref_framing = bool((pil_ref is not None) and (not has_slot5_scene_directive))
    has_any_ref_outfit_02 = bool(is_i2i_ref_framing or (pil_r3 is not None))
    eff_vlm_mode_tag = 'direct_bypass' if direct_bypass_vlm else ('compact_image_only' if image_only_compact else 'full_timeline')
    if direct_bypass_vlm:
        system_instruction = ''
        redacted_http_instruction = ''
        prompt_mode_tag = 'direct_bypass_0s'
    elif image_only_compact:
        system_instruction = _build_compact_image_only_system_prompt(
            style_target=resolved_style,
            camera_zoom=resolved_zoom,
            lighting_ambient=resolved_lighting,
            aesthetic_rule=aesthetic_rule,
            is_nsfw=is_nsfw,
            has_reference_image=is_i2i_ref_framing,
        )
        redacted_http_instruction = system_instruction
        prompt_mode_tag = 'compact_image_only'
        print(f'[EZ-QWEN3-VL] ⚡ Compact Image-Only Mode aktivt (Style: {resolved_style} | MaxTokens: 220 | 0 video-tidslinje -> ~6-8x snabbare!)')
    else:
        (system_instruction, redacted_http_instruction, prompt_mode_tag) = _resolve_qwenvl_system_prompt(master_duration=resolved_duration, cut_1=cut_1, cut_2=cut_2, style_target=resolved_style, camera_zoom=resolved_zoom, lighting_ambient=resolved_lighting, subject_1_age=resolved_age, age_difference=resolved_age_diff, camera_movement=resolved_cam_move, content_rating_mode=content_rating_mode, audio_soundtrack_mode=eff_audio_mode, user_scene_input=eff_user_scene_for_prof, allow_camera_movement=allow_cam_move, has_reference_image=is_i2i_ref_framing, resolved_continuity_mode=resolved_continuity_mode, resolved_rating_tier=rating_tier, has_clothing_ref=(pil_r3 is not None))
    pre_beats_vlm = _split_general_narrative_beats(eff_user_scene_for_prof, 4, resolved_continuity_mode) if (is_dynamic_continuity and not image_only_compact and not direct_bypass_vlm) else []
    act1_solo_vlm_rule = ''
    if pre_beats_vlm and re.search(r'(?i)\b(?:standing\s+alone|all\s+alone|alone\s+inside|alone\s+in|solitary|isolated|abandoned\s+(?:industrial\s+)?factory|ensam|helt\s+ensam)\b', str(pre_beats_vlm[0].get('text', ''))) and not re.search(r'(?i)\b(?:pedestrians|crowd|patrons|statister|bystanders)\b', str(pre_beats_vlm[0].get('text', ''))):
        act1_solo_vlm_rule = '\n- CRITICAL ACT-1 / BLOCK-1 SOLO ISOLATION: In BLOCK 1 ([IMAGE]) and [Shot 1], stage <Main_Subject 1> completely ALONE in the opening environment with ZERO background pedestrians, crowd extras, or extra people; introduce pedestrians/crowds ONLY in the later [Shot k] where the narrative places them!'
    s5_action_sys_ovr = ''
    if has_slot5_motion_only and not image_only_compact and not direct_bypass_vlm:
        s4_bg_ovr_clause = (
            '\n- MANDATORY SLOT #4 BACKGROUND & ENVIRONMENT AUTHORITY (100% OVERRIDES REFERENCE VIDEO BACKGROUND): '
            'The Background Environment Reference image (Slot #4) is the SOLE legal physical location, room/outdoor setting, walls, floor/ground, sky, furniture, and lighting for BOTH BLOCK 1 ([IMAGE]) AND BLOCK 2 ([Shot 1]..[Shot N]). '
            'NEVER import, copy, or describe ANY room, bed, couch, wall, furniture, or background setting from Reference Video Slot #5 — transpose ONLY the subject\'s physical body choreography onto the Slot #4 background environment!'
            if pil_r4 is not None else ''
        )
        s5_action_sys_ovr = (
            '\n- MANDATORY SLOT #5 ACTION-ONLY CHOREOGRAPHY AUTHORITY (OVERRIDES STATIC APPEARANCE REPETITION IN BLOCK 2): '
            'Use the character/subject reference image ONLY for BLOCK 1 ([IMAGE]) static appearance, outfit, identity, and starting frame. '
            'Inside BLOCK 2 ([Shot 1]..[Shot N]), DO NOT spend sentences re-describing clothing, hair, glasses, or facial appearance! '
            'Instead, devote every [Shot 1]..[Shot N] directly to executing the concrete physical actions, body choreography, limb/hand movements, posture transitions, and interactions from the [BLIND 3-PHASE REFERENCE-VIDEO TIMELINE FOR BLOCK 2] section word-for-word in chronological order.'
            if s5_focus_auth_02['is_strict_action_authority'] else
            '\n- SLOT #5 ACTION-FIRST PRIORITY IN BLOCK 2: Keep static outfit/appearance details in BLOCK 1 ([IMAGE]); inside BLOCK 2 ([Shot 1]..[Shot N]), focus each shot primarily on executing the exact physical actions, limb movements, and choreography extracted from Reference Video Slot #5 rather than repeating static outfit or appearance descriptions.'
        ) + s4_bg_ovr_clause
    if (not direct_bypass_vlm) and (dir_3ax['vlm_directive'] or act1_solo_vlm_rule or s5_action_sys_ovr):
        combined_vlm_ovr = f"{dir_3ax['vlm_directive']}{act1_solo_vlm_rule}{s5_action_sys_ovr}".strip()
        system_instruction = f"{system_instruction}\n\n[UNIVERSAL 3-AXIS DIRECTOR & CAST/EXTRAS OVERRIDES]:\n{combined_vlm_ovr}"
        redacted_http_instruction = f"{redacted_http_instruction}\n\n[UNIVERSAL 3-AXIS DIRECTOR & CAST/EXTRAS OVERRIDES]:\n{combined_vlm_ovr}"
    extra_pils = []
    extra_b64s = []
    ref_role_lines = []
    img_counter = 0
    subj_tax_pre = _detect_subject_taxonomy_and_species_lock(eff_user_scene_for_prof, '', resolved_age, custom_subject_1_age, has_reference_image=(identity_probe_pil is not None))
    if pil_ref is not None:
        img_counter += 1
        orc_ref_lock = (
            f" MANDATORY MORPHOLOGY & SKIN PIGMENT LOCK FROM IMAGE #{img_counter}: Preserve the subject's {ref_orc_info['trait_clause']} from Image #{img_counter} unless explicitly overridden by the user prompt — NEVER misidentify a tusked subject as an elf and NEVER replace non-human skin pigment with generic tan human skin."
            if (ref_orc_info.get('has_visible_tusks') and not has_slot2_single_identity_override) else ''
        )
        species_ref_lock = (
            f" STRICT SPECIES & MORPHOLOGY LOCK FROM IMAGE #{img_counter}: Preserve 100% of Image #{img_counter}'s exact biological species, anatomy, and natural coat/fur/feathers/scales/skin unless the user prompt explicitly requests a transformation — NEVER mutate one animal species into another (e.g., a mouse MUST remain a mouse and NEVER become a bird or grow unrequested wings, feathers, beak, human face, or clothing)."
            if (not subj_tax_pre['allows_metamorphosis'] and not has_slot2_single_identity_override) else ''
        )
        s1_bg_suppressed_by_s4 = bool(pil_r4 is not None)
        s1_outfit_suppressed_by_s3 = bool(pil_r3 is not None)
        s1_bg_override_note = (
            ' IGNORE Image #1\'s background room, walls, windows, and furniture 100% — the Slot #4 Background Environment Reference image owns the ENTIRE physical location, architecture, windows, lighting, and decor in BOTH BLOCK 1 and BLOCK 2.'
            if s1_bg_suppressed_by_s4 else ''
        )
        s1_outfit_override_note = (
            ' IGNORE Image #1\'s original clothing and lower-body attire 100% — the Slot #3 / RefPack Outfit Reference image owns <Main_Subject 1>\'s ENTIRE upper-body and lower-body wardrobe, straps, and garment materials in BOTH BLOCK 1 and BLOCK 2.'
            if s1_outfit_suppressed_by_s3 else ''
        )
        s1_attire_tok = '' if s1_outfit_suppressed_by_s3 else ', attire'
        s1_garments_tok = '' if s1_outfit_suppressed_by_s3 else ', eyewear/garments'
        if has_slot2_single_identity_override:
            seq_pose_s1 = (
                f" Keep <Main_Subject 1> in the EXACT initial starting posture and prop placement of Image #{img_counter} in BLOCK 1 ([IMAGE]), placing later sequential movements across BLOCK 2 ([Shot 1]..[Shot N])."
                if (_has_sequential_posture_or_undress_transition(eff_user_scene_for_prof) or has_slot5_motion_only) else ''
            )
            if s1_bg_suppressed_by_s4:
                ref_role_lines.append(
                    f"- Image #{img_counter} (CAMERA FRAMING & INITIAL BODY POSTURE TEMPLATE ONLY — IGNORE IMAGE #{img_counter}'S FACE, HAIR, AND BACKGROUND ROOM): "
                    f"Use Image #{img_counter} strictly for camera angle and exact initial standing/seated limb and hand posture "
                    f"(keep empty hands empty and NEVER invent unrequested smartphones or mirror selfies).{seq_pose_s1}{s1_bg_override_note}{s1_outfit_override_note} "
                    f"Do NOT copy facial identity, hair color, personal features, or room background from Image #{img_counter}; completely replace the person with the character from Image #{img_counter + 1} inside the Slot #4 background, and NEVER write meta-terms like 'Image #1', 'Image #2', or 'Reference Slot' inside BLOCK 1."
                )
            else:
                ref_role_lines.append(
                    f"- Image #{img_counter} (SCENE ENVIRONMENT, CAMERA FRAMING & INITIAL BODY POSTURE TEMPLATE ONLY — IGNORE IMAGE #{img_counter}'S FACE & HAIR): "
                    f"Use Image #{img_counter} strictly for the room/environment setting, camera angle, lighting geometry, "
                    f"and exact initial standing/seated limb and hand posture (keep empty hands empty and NEVER invent unrequested smartphones or mirror selfies).{seq_pose_s1}{s1_outfit_override_note} "
                    f"Do NOT copy facial identity, hair color, or personal features from Image #{img_counter}; completely replace the person in Image #{img_counter} with the character from Image #{img_counter + 1}, and NEVER write meta-terms like 'Image #1', 'Image #2', or 'Reference Slot' inside BLOCK 1."
                )
        elif has_slot5_scene_directive or bool(cast_info['has_multi_main_cast']):
            ref_role_lines.append(f"- Image #{img_counter} (PRIMARY PROTAGONIST <Main_Subject 1> IDENTITY, SPECIES, SKIN/COAT & MORPHOLOGY REFERENCE ONLY — DO NOT CLONE ONTO <Main_Subject 2>): Extract ONLY <Main_Subject 1>'s exact species, facial/head likeness, skin/coat color, and anatomical traits from Image #{img_counter}, while using the user prompt (and Slot #3 Outfit / Slot #4 Background Reference if present) for the scene setting, attire, posture, any additional main characters (<Main_Subject 2>..N), and active background extras (<Subject 1>..M) in '{resolved_style}' style ({aesthetic_rule}).{s1_bg_override_note}{s1_outfit_override_note}{orc_ref_lock}{species_ref_lock}")
        elif style_low.startswith('original'):
            if has_slot5_motion_only or bool(s5_focus_auth_02.get('is_strict_action_authority', False)):
                ref_role_lines.append(
                    f"- Image #{img_counter} (PRIMARY PROTAGONIST <Main_Subject 1> 1:1 VISUAL MEDIUM, SHADING & IDENTITY REFERENCE ONLY — DO NOT FREEZE BLOCK 2 POSTURE TO IMAGE #{img_counter}): "
                    f"Preserve 100% of Image #{img_counter}'s exact visual medium (2D/2.5D/3D/photo), linework, shading aesthetic, facial/head morphology, hair, skin/coat tone{s1_attire_tok}.{s1_bg_override_note}{s1_outfit_override_note} "
                    f"In BLOCK 2 ([Shot 1]..[Shot N]), DO NOT keep Image #{img_counter}'s static sitting/standing posture — execute 100% of the exact body postures, orientation, and physical choreography extracted from Reference Video Slot #5!{orc_ref_lock}{species_ref_lock}"
                )
            else:
                seq_pose_rule_02 = (
                    f" CRITICAL SEQUENTIAL POSE RULE: In BLOCK 1 ([IMAGE]), keep <Main_Subject 1> in the EXACT initial starting posture{'' if s1_outfit_suppressed_by_s3 else ' and attire'} of Image #{img_counter} (Frame 0) — NEVER collapse later sequential movements (such as undressing or lying down) into BLOCK 1; place all sequential posture and garment transitions chronologically across BLOCK 2 ([Shot 1]..[Shot N])."
                    if _has_sequential_posture_or_undress_transition(eff_user_scene_for_prof) else ''
                )
                ref_role_lines.append(f"- Image #{img_counter} (PRIMARY PROTAGONIST <Main_Subject 1> 1:1 MEDIUM, IDENTITY, SPECIES, STARTING POSE & COMPOSITION REFERENCE): Mandatory visual foundation. Strictly preserve 100% of <Main_Subject 1>'s exact visual medium (2D/2.5D/3D/photo), shading aesthetic, facial/head morphology, intrinsic skin/coat tone, anatomical traits{s1_attire_tok}, and initial starting pose from Image #{img_counter}.{seq_pose_rule_02}{s1_bg_override_note}{s1_outfit_override_note}{orc_ref_lock}{species_ref_lock}")
        elif style_low in ('dark-fantasy-real', 'dark-fantasy-cgi', 'dark-fantasy'):
            ref_role_lines.append(f"- Image #{img_counter} (PROTAGONIST <Main_Subject 1> IDENTITY, SPECIES, POSE & DARK-FANTASY ATMOSPHERIC BLUEPRINT): In BLOCK 1 ([IMAGE]), render in '{resolved_style}' ({aesthetic_rule}) while preserving 100% of <Main_Subject 1>'s exact species, facial/head likeness, hair/fur/surface color, eyewear/accessories if present, intrinsic skin/coat tone, body posture{s1_attire_tok}, and camera framing distance from Image #{img_counter}.{s1_bg_override_note}{s1_outfit_override_note} Apply grimdark obsidian-and-ember atmospheric lighting and expand any flat wall behind the subject into a deep 3D Z-axis gothic/abyssal background with shallow f/1.8 optical bokeh, WITHOUT inventing unrequested armor, pauldrons, chains, or horns that are absent from both Image #{img_counter} and the user prompt.{orc_ref_lock}{species_ref_lock}")
        else:
            if has_slot5_motion_only or bool(s5_focus_auth_02.get('is_strict_action_authority', False)):
                s1_env_tail = '' if s1_bg_suppressed_by_s4 else ', and room environment'
                ref_role_lines.append(f"- Image #{img_counter} (BLOCK 1 FRAME-0 IDENTITY & APPEARANCE BLUEPRINT ONLY — DO NOT FREEZE BLOCK 2 POSTURE TO IMAGE #{img_counter}): In BLOCK 1 ([IMAGE]), render in '{resolved_style}' ({aesthetic_rule}) preserving <Main_Subject 1>'s exact species, face, hair{s1_garments_tok}, skin tone{s1_env_tail} from Image #{img_counter}.{s1_bg_override_note}{s1_outfit_override_note} In BLOCK 2 ([Shot 1]..[Shot N]), DO NOT keep Image #{img_counter}'s static pose — execute 100% of the physical actions, body posture shifts, and choreography extracted from Reference Video Slot #5!{orc_ref_lock}{species_ref_lock}")
            else:
                s1_env_tail_b = '' if s1_bg_suppressed_by_s4 else ', and background setting'
                s1_garm_clause = 'exact eyewear/headwear/jewelry if present' if s1_outfit_suppressed_by_s3 else 'exact eyewear/headwear/jewelry/garment geometry and motifs if present'
                s1_pose_limb_clause = (
                    'camera framing distance and natural standing/seated stance while adapting arm and hand placement naturally to the new Slot #3 outfit (do NOT retain hands touching bare chest or bikini/lingerie straps from Image #1)'
                    if s1_outfit_suppressed_by_s3
                    else 'exact body posture, camera framing distance, limb placement'
                )
                ref_role_lines.append(f"- Image #{img_counter} (MANDATORY 1:1 SUBJECT SPECIES, APPEARANCE, POSE & FRAMING BLUEPRINT — CONVERT RENDERING MEDIUM ONLY UNLESS OVERRIDDEN BY USER PROMPT): In BLOCK 1 ([IMAGE]), translate ONLY the rendering medium into '{resolved_style}' ({aesthetic_rule}) while preserving 100% of every attribute in Image #{img_counter} that is NOT explicitly changed by the user prompt: exact biological species and head/body morphology, exact hair/fur/feather length, silhouette, and color, {s1_garm_clause}, exact intrinsic skin/coat albedo under neutral white-balance, {s1_pose_limb_clause}, expression{s1_env_tail_b}.{s1_bg_override_note}{s1_outfit_override_note}{orc_ref_lock}{species_ref_lock}")
        if has_slot5_motion_only or bool(s5_focus_auth_02.get('is_strict_action_authority', False)):
            ref_role_lines.append(
                f"- CRITICAL BLOCK 1 vs BLOCK 2 SEPARATION (IMAGE #{img_counter} + REFERENCE VIDEO SLOT #5): "
                f"Describe <Main_Subject 1>'s static face, hair, clothing, and visual appearance from Image #{img_counter} inside BLOCK 1 ([IMAGE]) ONLY. "
                f"In BLOCK 2 ([Shot 1]..[Shot N]), NEVER waste tokens repeating static clothing/outfit inventories from Image #{img_counter} — "
                f"every shot MUST be driven strictly by concrete, verb-first physical actions and body choreography from Reference Video Slot #5."
            )
    if pil_r2 is not None:
        img_counter += 1
        extra_pils.append(pil_r2)
        extra_b64s.append(b64_r2_url)
        if slot2_is_dual_subject or cast_info['has_multi_main_cast']:
            ref_role_lines.append(f'- Image #{img_counter} (SECOND PROTAGONIST <Main_Subject 2> REFERENCE): Include this second main character (<Main_Subject 2>) interacting naturally alongside <Main_Subject 1> on the same foreground plane.')
        else:
            s2_orc_lock = (
                f" MANDATORY MORPHOLOGY & SKIN PIGMENT LOCK FROM IMAGE #{img_counter}: Preserve {ref_orc_info['trait_clause']} from Image #{img_counter}."
                if ref_orc_info.get('has_visible_tusks') else ''
            )
            s2_medium_note = (
                f" Preserve Image #{img_counter}'s character aesthetic, skin rendering, and signature styling seamlessly integrated into the scene lighting."
                if style_low.startswith('original')
                else f" Render in '{resolved_style}' style ({aesthetic_rule})."
            )
            s2_hardcut_outfit_lock = (
                f" Because no separate outfit image is provided, ALSO preserve <Main_Subject 1>'s visible base outfit/jacket/top/bottoms and jewelry from Image #{img_counter} verbatim unless the scene prompt explicitly requests a wardrobe change — NEVER invent unrequested mini-skirts, back ribbons, or bows."
                if (pil_ref is None and pil_r3 is None) else ''
            )
            ref_role_lines.append(
                f"- Image #{img_counter} (MANDATORY PRIMARY PROTAGONIST <Main_Subject 1> FACIAL IDENTITY, EXACT HAIR LENGTH/SILHOUETTE/COLOR, NATURAL IRIS COLOR, EYEWEAR, ACCESSORIES, TATTOOS & SKIN ALBEDO AUTHORITY): "
                f"Render strictly ONE unified protagonist (<Main_Subject 1>) in the scene whose exact facial bone structure, exact natural iris/eye color (NEVER shift eye color or add unnatural glowing/red/orange eyes), "
                f"exact hair length, cut, silhouette, bangs, and hair color/highlights (NEVER shorten long hair into a bob or invent unrequested ribbons/bows), lip shape, "
                f"glasses/eyewear if worn in Image #{img_counter}, choker/necklace/piercings/accessories, visible forearm/body tattoos, and intrinsic skin tone match Image #{img_counter} "
                f"(explicitly describe the exact hair length/style and natural eye color inside BOTH BLOCK 1 ([IMAGE]) and BLOCK 2 ([Shot 1]..[Shot N]); do NOT add a second person; place this exact character into Image #1's posture and framing if Image #1 is present).{s2_hardcut_outfit_lock}{s2_medium_note}{s2_orc_lock}"
            )
    if pil_r3 is not None:
        img_counter += 1
        extra_pils.append(pil_r3)
        extra_b64s.append(b64_r3_url)
        ref_role_lines.append(
            f"- Image #{img_counter} (MANDATORY SLOT #3 / REFPACK OUTFIT & GARMENT AUTHORITY — 100% OVERRIDES IMAGE #1'S CLOTHING; EXTRACT GARMENTS ONLY): "
            f"Dress <Main_Subject 1> exclusively in 100% of the exact upper-body AND lower-body garment design (including armor, cut, straps, belt/bottoms, neck/body accessories, fabric/armor materiality, and color palette) shown in Image #{img_counter}. "
            f"STRICT OUTFIT ISOLATION: Extract ONLY the wearable garments/armor from Image #{img_counter} — completely IGNORE any person, face, hair, gender, helmeted head, kneeling/crouching pose, rifle/weapon, or corridor/room background shown inside Image #{img_counter}. "
            f"Explicitly describe both the upper-body and lower-body pieces of Image #{img_counter} worn naturally on <Main_Subject 1>'s body in BLOCK 1 ([IMAGE]) and keep this exact outfit 100% unchanged across every shot of BLOCK 2 ([Shot 1]..[Shot N])."
        )
    if pil_r4 is not None:
        img_counter += 1
        extra_pils.append(pil_r4)
        extra_b64s.append(b64_r4_url)
        if has_slot5_scene_directive and not s5_focus_auth_02['is_strict_action_authority']:
            ref_role_lines.append(f'- Image #{img_counter} (REFERENCE VIDEO SCENE, CAMERA FRAMING & POSTURE TEMPLATE AT START_OFFSET_SEC): Use Image #{img_counter} as the spatial scene layout, camera angle, stage/desk framing, and subject posture template to be re-enacted and transformed according to the user prompt.')
        elif has_slot5_motion_only or s5_focus_auth_02['is_strict_action_authority']:
            ref_role_lines.append(
                f'- Image #{img_counter} (MANDATORY SLOT #4 BACKGROUND & ENVIRONMENT AUTHORITY — 100% OVERRIDES IMAGE #1 AND REFERENCE VIDEO SETTING; EXTRACT ENVIRONMENT ONLY): '
                f'Place ALL foreground character(s) (<Main_Subject 1>, and <Main_Subject 2> if present) exclusively inside the EXACT background setting, architecture, walls, windows/skyline, floor/ground, furniture, and atmospheric color lighting visibly shown in Image #{img_counter}. '
                f'STRICT LOCATION ISOLATION: Extract ONLY the architectural environment, signage, and lighting from Image #{img_counter} — completely IGNORE and EXCLUDE any person, cyborg, character, extra arms/hands, flowers, or held objects that may appear inside Image #{img_counter}. '
                f'Inside BLOCK 1 ([IMAGE]), you MUST explicitly describe Image #{img_counter}\'s concrete architecture, windows/view, furniture, and signature lighting colors in rich detail so the image generator renders THIS exact room/location. '
                f'NEVER invent a generic bedroom, wooden headboard, blinds, or bedside lamp, and NEVER copy or retain ANY room, bed, couch, wall, furniture, or background setting from Image #1 or Reference Video Slot #5 — Reference Video Slot #5 supplies ONLY body movements/actions while Image #{img_counter} owns 100% of the environment in BOTH BLOCK 1 ([IMAGE]) and BLOCK 2 ([Shot 1]..[Shot N]).'
            )
        else:
            ref_role_lines.append(
                f'- Image #{img_counter} (MANDATORY SLOT #4 BACKGROUND ENVIRONMENT AUTHORITY — REPLACES ANY OTHER ROOM/SETTING; EXTRACT ENVIRONMENT ONLY): '
                f'Place ALL foreground character(s) (<Main_Subject 1>, and <Main_Subject 2> if present) inside the exact background setting, architecture, windows/sky, furniture, and color lighting atmosphere visibly shown in Image #{img_counter}, and explicitly describe Image #{img_counter}\'s concrete architectural and lighting details inside BLOCK 1 ([IMAGE]). '
                f'STRICT LOCATION ISOLATION: Completely IGNORE and EXCLUDE any person, cyborg, character, extra arms/hands, flowers, or held props that may appear inside Image #{img_counter} so ONLY <Main_Subject 1> (and <Main_Subject 2> if specified) occupies the scene.'
            )
    import hashlib
    eff_s5_entry_sec = max(0.0, float(slot5_timeline_entry_sec or 0.0))
    eff_s5_telemetry = dict(slot5_kinematic_telemetry or {})
    eff_s5_actual_dur_sec = max(
        0.0,
        float(
            slot5_actual_duration_sec
            or eff_s5_telemetry.get('actual_duration_sec', 0.0)
            or eff_s5_telemetry.get('duration_sec', 0.0)
            or 0.0
        ),
    )
    if eff_s5_actual_dur_sec > 0.15 and not eff_s5_telemetry.get('duration_sec'):
        eff_s5_telemetry['duration_sec'] = float(eff_s5_actual_dur_sec)
    eff_s5_cross_geom = dict(eff_s5_telemetry.get('cross_slot_geometry') or {})
    s5_pose_bridge_active = bool(eff_s5_cross_geom.get('requires_kinematic_pose_bridge', False))
    s5_requires_framing_follow = bool(eff_s5_cross_geom.get('requires_vertical_framing_follow', False))
    num_target_shots_02 = max(3, min(72, int(math.ceil(dur_seconds_val / 5.0)))) if dur_seconds_val >= 20.0 else 3
    plan_3p_02 = _resolve_slot5_three_phase_window_plan(
        num_total_shots=num_target_shots_02,
        entry_sec=eff_s5_entry_sec,
        slot5_actual_dur_sec=eff_s5_actual_dur_sec,
        total_dur_sec=dur_seconds_val,
    )
    win_dur_02 = float(plan_3p_02['win_dur'])
    entry_shot_idx_02 = int(plan_3p_02['entry_shot_idx'])
    eff_s5_exit_sec = float(plan_3p_02['exit_sec'])
    num_active_s5_wins = max(1, sum(1 for ws in plan_3p_02['window_specs'] if ws['phase'] in ('active_reference', 'late_subwindow_entry', 'active_to_continuation_seam')))
    s5_blind_cache = globals().setdefault('_SLOT5_BLIND_EVENT_CACHE', {})
    kf_sig = hashlib.md5(('|'.join(b64_m5_frames)).encode('utf-8')).hexdigest()[:16] if b64_m5_frames else ''
    m5_sig = kf_sig or (hashlib.md5(b64_m5_url.encode('utf-8')).hexdigest()[:16] if b64_m5_url else '')
    calm_s5_flag = _is_calm_intimate_or_recline_user_intent(user_scene_input)
    pre_clean_input = _apply_age_override_to_text(str(user_scene_input or '').strip(), resolved_age, is_non_human=bool(subj_tax_pre['use_auto_age_bypass']))
    if not is_nsfw:
        pre_clean_input = _scrub_nsfw_terms_for_sfw(pre_clean_input)
    clean_u_hint_02 = _extract_clean_user_action_hint(pre_clean_input)
    u_hint_sig = hashlib.md5(clean_u_hint_02.encode('utf-8')).hexdigest()[:12] if clean_u_hint_02 else 'nohint'
    s5_strip_setting_02 = bool(pil_r4 is not None)
    s5_absent_sig = tuple(_detect_user_absent_garments(clean_u_hint_02).values())
    s5_blind_key = ('v146_large_vlm_loader_and_pose_orientation_s5', m5_sig, ('' if s5_focus_auth_02['is_strict_action_authority'] else u_hint_sig), s5_absent_sig, int(num_active_s5_wins), round(eff_s5_actual_dur_sec, 2), str(rating_tier or ''), bool(calm_s5_flag), str(slot5_focus_mode or '').strip().lower(), bool(s5_strip_setting_02))
    resolved_s5_win_events = []
    resolved_s5_init_geom = ''
    mapped_s5_shot_events = {}
    s5_state_shift_flags = [False] * num_target_shots_02
    s5_pass_a_status = 'not_active'
    s5_pass_a_preview = ''
    blind_prepass_spec = None
    char_identity_sheet = extract_or_resolve_character_identity_sheet(
        pil_r2=pil_r2 if has_slot2_single_identity_override else None,
        b64_r2_url=b64_r2_url if has_slot2_single_identity_override else '',
        pil_r3=pil_r3,
        b64_r3_url=b64_r3_url,
        refpack_prompt_hint=refpack_prompt_hint,
        user_scene_input=user_scene_input if (has_slot2_single_identity_override or bool(refpack_prompt_hint)) else '',
        vlm_model_name=vlm_model_name,
        lm_studio_endpoint=lm_studio_endpoint,
        compiler_seed=compiler_seed,
        keep_vlm_hot=keep_vlm_hot,
        allow_vlm_vision=(not direct_bypass_vlm) and (pil_r2 is not None and has_slot2_single_identity_override),
    )
    char_sheet_prefix = (
        f"[LOCKED VISUAL CHARACTER IDENTITY SHEET (STRICTLY PRESERVE ACROSS ALL CAMERA SCALES, STYLES & LIGHTING PRESETS)]: {char_identity_sheet['summary']}\n\n"
        if (char_identity_sheet.get('summary') and pil_ref is None and not bool(subj_tax_pre['is_non_human'])) else ''
    )
    base_role_prefix = ('[MANDATORY MULTI-IMAGE REFERENCE BINDING]:\n' + '\n'.join(ref_role_lines) + '\n\n') if ref_role_lines else ''
    vlm_user_input = f'{char_sheet_prefix}{base_role_prefix}{pre_clean_input}'.strip()

    if pil_m5 is not None or len(pil_m5_frames) >= 2 or bool(eff_s5_telemetry.get('segments')) or bool(eff_s5_cross_geom.get('has_slot1_geometry')):
        def _compose_s5_pass_b_payload(bp_body: str) -> str:
            if s5_focus_auth_02['is_strict_action_authority']:
                u_dir_blk = f"[CHARACTER IDENTITY, APPEARANCE, MOOD & ENVIRONMENT CONTEXT — ALL BODY POSTURES & PHYSICAL ACTIONS IN BLOCK 2 MUST FOLLOW THE REFERENCE-VIDEO TIMELINE BELOW]:\n{clean_u_hint_02}\n\n" if clean_u_hint_02 else ''
                return f'{u_dir_blk}{base_role_prefix}{bp_body}'.strip()
            return f'{base_role_prefix}{bp_body}\n\n{pre_clean_input}'.strip()

        def _inject_s5_blind_events(raw_prepass_txt: str) -> str:
            nonlocal resolved_s5_win_events, resolved_s5_init_geom, mapped_s5_shot_events, s5_state_shift_flags, s5_pose_bridge_active, s5_requires_framing_follow, s5_pass_a_status, s5_pass_a_preview
            ev_parsed = _sanitize_blind_slot5_event_output(raw_prepass_txt, eff_s5_telemetry, num_active_s5_wins, user_scene_input=pre_clean_input, slot5_focus_mode=slot5_focus_mode, strip_setting_leaks=s5_strip_setting_02)
            init_g_parsed = _extract_and_sanitize_slot5_initial_geometry(raw_prepass_txt, eff_s5_telemetry, strip_setting_leaks=s5_strip_setting_02, user_scene_input=clean_u_hint_02, is_action_only=bool(s5_focus_auth_02['is_strict_action_authority']))
            has_real_vlm_events = any(ev_i.get('source') == 'vlm' for ev_i in ev_parsed if isinstance(ev_i, dict))
            was_refused = any(ev_i.get('refusal_detected') for ev_i in ev_parsed if isinstance(ev_i, dict)) or _is_vlm_safety_refusal(raw_prepass_txt)
            if has_real_vlm_events:
                att_m = str((blind_prepass_spec or {}).get('last_attempt_mode') or 'multiframe')
                s5_pass_a_status = 'vlm_ok_contact_sheet_retry' if 'contact_sheet' in att_m else 'vlm_ok'
                s5_pass_a_preview = ' | '.join([str(ev_i.get('event_text', ''))[:95] for ev_i in ev_parsed[:3]])
                if raw_prepass_txt and m5_sig:
                    if len(s5_blind_cache) >= 32:
                        s5_blind_cache.pop(next(iter(s5_blind_cache)), None)
                    s5_blind_cache[s5_blind_key] = (list(ev_parsed), str(init_g_parsed))
            elif blind_prepass_spec is not None and blind_prepass_spec.get('no_vision_projector'):
                s5_pass_a_status = 'gguf_no_vision_projector'
                s5_pass_a_preview = 'GGUF saknar mmproj/Vision Projector — använd LM Studio HTTP eller lägg mmproj bredvid GGUF'
            elif was_refused:
                s5_pass_a_status = 'vlm_refused'
                s5_pass_a_preview = str(raw_prepass_txt or '')[:180].replace('\n', ' ')
                print(
                    '[EZ-QWEN3-VL] ❌ VLM SAFETY REFUSAL IN PASS A (Slot #5 Reference Video): '
                    'Din laddade VLM-modell i LM Studio/ComfyUI vägrade beskriva bildrutorna i referensvideon (censurerad modell)! '
                    'Byt till en ocensurerad/abliterated Qwen-VL-modell (t.ex. Huihui-Qwen3-VL-Abliterated) för 100% korrekt NSFW action-avläsning.'
                )
            elif raw_prepass_txt != '':
                s5_pass_a_status = 'vlm_parse_fallback'
                s5_pass_a_preview = str(raw_prepass_txt or '')[:180].replace('\n', ' ')
            elif blind_prepass_spec is not None and blind_prepass_spec.get('last_error'):
                s5_pass_a_status = 'vlm_error_fallback'
                s5_pass_a_preview = str(blind_prepass_spec.get('last_error'))[:180]
            resolved_s5_win_events = list(ev_parsed)
            resolved_s5_init_geom = str(init_g_parsed)
            if _slot5_geom_implies_posture_transition(resolved_s5_init_geom, has_reference_image=bool(is_i2i_ref_framing or pil_ref is not None), entry_shot_idx=entry_shot_idx_02):
                s5_pose_bridge_active = True
                s5_requires_framing_follow = True
                eff_s5_cross_geom['requires_kinematic_pose_bridge'] = True
                eff_s5_cross_geom['requires_vertical_framing_follow'] = True
            if _text_requests_turn_or_rear_view(resolved_s5_init_geom) or any(_text_requests_turn_or_rear_view(str(ev_i.get('event_text', '') if isinstance(ev_i, dict) else ev_i)) for ev_i in resolved_s5_win_events):
                eff_s5_cross_geom['allows_turn_or_rear_view'] = True
            (bp_txt, mapped_s5_shot_events, s5_state_shift_flags) = _compose_windowed_slot5_event_blueprint(
                resolved_s5_win_events,
                num_total_shots=num_target_shots_02,
                entry_sec=eff_s5_entry_sec,
                total_dur_sec=dur_seconds_val,
                user_scene_input=pre_clean_input,
                eff_audio_mode=eff_audio_mode,
                initial_body_geometry=resolved_s5_init_geom,
                cross_slot_geometry=eff_s5_cross_geom,
                has_reference_image=bool(is_i2i_ref_framing or pil_ref is not None),
                slot5_actual_dur_sec=eff_s5_actual_dur_sec,
                slot5_focus_mode=slot5_focus_mode,
                has_slot4_background=bool(pil_r4 is not None),
            )
            return _compose_s5_pass_b_payload(bp_txt)

        if m5_sig and s5_blind_key in s5_blind_cache:
            cached_s5_pair = s5_blind_cache[s5_blind_key]
            if isinstance(cached_s5_pair, tuple) and len(cached_s5_pair) == 2:
                resolved_s5_win_events = list(cached_s5_pair[0])
                resolved_s5_init_geom = str(cached_s5_pair[1] or '')
            else:
                resolved_s5_win_events = list(cached_s5_pair)
                resolved_s5_init_geom = _extract_and_sanitize_slot5_initial_geometry('', eff_s5_telemetry, strip_setting_leaks=s5_strip_setting_02)
            s5_pass_a_status = 'cached_vlm_ok'
            s5_pass_a_preview = ' | '.join([str(ev_i.get('event_text', ''))[:95] for ev_i in resolved_s5_win_events[:3] if isinstance(ev_i, dict)])
            if _slot5_geom_implies_posture_transition(resolved_s5_init_geom, has_reference_image=bool(is_i2i_ref_framing or pil_ref is not None), entry_shot_idx=entry_shot_idx_02):
                s5_pose_bridge_active = True
                s5_requires_framing_follow = True
                eff_s5_cross_geom['requires_kinematic_pose_bridge'] = True
                eff_s5_cross_geom['requires_vertical_framing_follow'] = True
            if _text_requests_turn_or_rear_view(resolved_s5_init_geom) or any(_text_requests_turn_or_rear_view(str(ev_i.get('event_text', '') if isinstance(ev_i, dict) else ev_i)) for ev_i in resolved_s5_win_events):
                eff_s5_cross_geom['allows_turn_or_rear_view'] = True
            (bp_cached, mapped_s5_shot_events, s5_state_shift_flags) = _compose_windowed_slot5_event_blueprint(
                resolved_s5_win_events,
                num_total_shots=num_target_shots_02,
                entry_sec=eff_s5_entry_sec,
                total_dur_sec=dur_seconds_val,
                user_scene_input=pre_clean_input,
                eff_audio_mode=eff_audio_mode,
                initial_body_geometry=resolved_s5_init_geom,
                cross_slot_geometry=eff_s5_cross_geom,
                has_reference_image=bool(is_i2i_ref_framing or pil_ref is not None),
                slot5_actual_dur_sec=eff_s5_actual_dur_sec,
                slot5_focus_mode=slot5_focus_mode,
                has_slot4_background=bool(pil_r4 is not None),
            )
            vlm_user_input = _compose_s5_pass_b_payload(bp_cached)
        elif pil_m5 is not None or len(pil_m5_frames) >= 2:
            blind_prepass_spec = _build_blind_slot5_event_prepass_spec(
                pil_m5=pil_m5,
                b64_m5_url=b64_m5_url,
                num_active_wins=num_active_s5_wins,
                telemetry=eff_s5_telemetry,
                rating_tier=rating_tier,
                pil_frames=pil_m5_frames,
                b64_frames=b64_m5_frames,
                slot5_focus_mode=slot5_focus_mode,
                user_scene_input=pre_clean_input,
            )
            blind_prepass_spec['inject_callback'] = _inject_s5_blind_events
            is_explicit_lm_studio_pre = _is_explicit_lm_studio_model_selection(vlm_model_name)
            blind_prepass_spec['allow_http_vision_fallback'] = bool(is_explicit_lm_studio_pre and str(lm_studio_endpoint or '').strip().startswith('http'))
            s5_pass_a_status = 'pending'
            vlm_user_input = _inject_s5_blind_events('')
        else:
            vlm_user_input = _inject_s5_blind_events('')

    compiled_raw = ''
    all_b64 = ([b64_ref_url] if b64_ref_url else []) + [u for u in extra_b64s if u]
    b64_sigs = tuple((hashlib.md5(u.encode('utf-8')).hexdigest()[:16] for u in all_b64)) + ((f"s5blind:{m5_sig}:{eff_s5_entry_sec:.2f}:{eff_s5_actual_dur_sec:.2f}:{float(eff_s5_cross_geom.get('cross_slot_pose_divergence', 0.0)):.3f}:{str(slot5_focus_mode or '').strip().lower()}",) if (m5_sig or eff_s5_telemetry) else ())
    vlm_cache_key = (
        'v204_universal_style_identity_sheet_and_neg_merge_vlm',
        eff_vlm_mode_tag,
        str(vlm_model_name or '').strip(),
        str(pre_clean_input or '').strip(),
        str(resolved_style or '').strip(),
        str(resolved_zoom or '').strip(),
        str(resolved_lighting or '').strip(),
        str(resolved_age or '').strip(),
        str(resolved_age_diff or '').strip(),
        str(resolved_duration or '').strip(),
        str(resolved_cam_move or '').strip(),
        bool(allow_cam_move),
        str(eff_audio_mode or '').strip(),
        str(rating_tier or '').strip(),
        str(resolved_stance or '').strip(),
        str(resolved_choreo or '').strip(),
        str(resolved_arc or '').strip(),
        str(resolved_extras or '').strip(),
        str(resolved_continuity_mode or '').strip(),
        int(compiler_seed) & 2147483647,
        bool(slot2_is_dual_subject),
        str(slot5_focus_mode or '').strip().lower(),
        str(char_identity_sheet.get('summary', '') or ''),
        b64_sigs,
    )
    raw_vlm_cache = globals().setdefault('_QWENVL_RAW_VLM_CACHE', {})
    if direct_bypass_vlm:
        print(f'[EZ-QWEN3-VL] ⚡ Direct Bypass (0.00s VLM) — skickar prompt direkt till bildgeneratorn ({len(pre_clean_input)} tecken).')
        compiled_raw = ''
    elif vlm_cache_key in raw_vlm_cache and raw_vlm_cache[vlm_cache_key]:
        compiled_raw = raw_vlm_cache[vlm_cache_key]
        print(f'[EZ-QWEN3-VL] ⚡ Reusing cached VLM narrative ({len(compiled_raw)} chars) — 0.00s VRAM load!')
    dyn_tok_budget = _compute_dynamic_vlm_token_budget(dur_seconds_val)
    if image_only_compact and not direct_bypass_vlm:
        dyn_tok_budget = dict(dyn_tok_budget)
        dyn_tok_budget['transformers_max_new_tokens'] = 220
        dyn_tok_budget['gguf_max_tokens'] = 240
    vlm_min_tok = 160 if image_only_compact else 640
    is_explicit_lm_studio = _is_explicit_lm_studio_model_selection(vlm_model_name)
    local_vlm_path = _resolve_local_vlm_path(vlm_model_name)
    attempted_local = False
    if (not direct_bypass_vlm) and (not compiled_raw) and vlm_model_name and (not is_explicit_lm_studio) and (local_vlm_path is not None):
        attempted_local = True
        if local_vlm_path.is_file() and local_vlm_path.suffix.lower() == '.gguf':
            compiled_raw = _run_local_gguf_vlm(gguf_path=local_vlm_path, system_instruction=system_instruction, user_scene_input=vlm_user_input, b64_urls=all_b64, compiler_seed=compiler_seed, max_tokens=dyn_tok_budget['gguf_max_tokens'], n_ctx=dyn_tok_budget['gguf_n_ctx'], blind_prepass_spec=blind_prepass_spec)
            if not compiled_raw and (local_vlm_path.parent / 'config.json').exists():
                compiled_raw = _run_local_transformers_vlm(model_dir=local_vlm_path, system_instruction=system_instruction, user_scene_input=vlm_user_input, pil_img=pil_ref, compiler_seed=compiler_seed, extra_pil_imgs=extra_pils, max_new_tokens=dyn_tok_budget['transformers_max_new_tokens'], blind_prepass_spec=blind_prepass_spec, keep_model_hot=keep_vlm_hot, min_new_tokens=vlm_min_tok)
        elif local_vlm_path.is_dir() or local_vlm_path.is_file():
            compiled_raw = _run_local_transformers_vlm(model_dir=local_vlm_path, system_instruction=system_instruction, user_scene_input=vlm_user_input, pil_img=pil_ref, compiler_seed=compiler_seed, extra_pil_imgs=extra_pils, max_new_tokens=dyn_tok_budget['transformers_max_new_tokens'], blind_prepass_spec=blind_prepass_spec, keep_model_hot=keep_vlm_hot, min_new_tokens=vlm_min_tok)
        if not compiled_raw:
            low_ln = str(local_vlm_path.name).lower()
            if local_vlm_path.suffix.lower() == '.gguf' and any(k in low_ln for k in ('qwen35', 'qwen3.5', 'qwen3_5', 'qwythos')):
                print(
                    f'[EZ-QWEN3-VL] ❌ Lokal GGUF ({local_vlm_path.name}) kunde inte laddas i ComfyUI:s nuvarande llama-cpp-python (qwen35-arkitektur stöds inte av äldre llama-cpp-python). '
                    'Hoppar INTE över till LM Studio (strict Local-First). '
                    'Rekommendation: Använd en lokal Qwen3-VL Safetensors-mapp i ComfyUI/models/LLM/ (kör 100% lokalt utan LM Studio) eller uppdatera llama-cpp-python.'
                )
            else:
                print(
                    f'[EZ-QWEN3-VL] ⚠️ Lokal modell ({local_vlm_path.name}) returnerade inget resultat — hoppar INTE över till LM Studio (strict Local-First; välj LM_STUDIO_ACTIVE_MODEL aktivt om du vill använda LM Studio).'
                )
    if not compiled_raw and is_explicit_lm_studio and str(lm_studio_endpoint).strip().startswith('http'):
        ep_url = str(lm_studio_endpoint).strip()
        resolved_lm_model = ''
        try:
            models_url = re.sub(r'/chat/completions/?$', '/models', ep_url)
            with urllib.request.urlopen(urllib.request.Request(models_url, method='GET'), timeout=4) as m_resp:
                if m_resp.status == 200:
                    m_data = json.loads(m_resp.read().decode('utf-8')).get('data', [])
                    if isinstance(m_data, list) and m_data:
                        stem_hint = Path(str(vlm_model_name).replace('\\', '/')).stem.lower()
                        matched_m = next((m.get('id') for m in m_data if isinstance(m, dict) and stem_hint and stem_hint[:14] in str(m.get('id', '')).lower()), None)
                        resolved_lm_model = str(matched_m or m_data[0].get('id', '') or '')
        except Exception:
            resolved_lm_model = ''
        http_thinking_detected = [False]
        def _inject_no_think_msgs(raw_msgs: list) -> list:
            out_msgs = []
            for m_item in (raw_msgs or []):
                m_copy = dict(m_item)
                role_m = str(m_copy.get('role') or '')
                if role_m == 'system' and isinstance(m_copy.get('content'), str) and '/no_think' not in m_copy['content']:
                    m_copy['content'] = m_copy['content'].rstrip() + '\n/no_think'
                elif role_m == 'user':
                    uc = m_copy.get('content')
                    if isinstance(uc, str) and '/no_think' not in uc:
                        m_copy['content'] = uc.rstrip() + '\n/no_think'
                    elif isinstance(uc, list):
                        uc_new = [dict(it) if isinstance(it, dict) else it for it in uc]
                        for idx_u in range(len(uc_new) - 1, -1, -1):
                            if isinstance(uc_new[idx_u], dict) and uc_new[idx_u].get('type') == 'text':
                                t_u = str(uc_new[idx_u].get('text') or '')
                                if '/no_think' not in t_u:
                                    uc_new[idx_u]['text'] = t_u.rstrip() + '\n/no_think'
                                break
                        m_copy['content'] = uc_new
                out_msgs.append(m_copy)
            return out_msgs

        def _http_chat_with_thinking_guard(base_payload: dict, timeout_sec: float, retry_min_tokens: int = 1536, min_usable_chars: int = 24, call_label: str = 'HTTP') -> str:
            def _post_once(pl_dict: dict) -> dict:
                req_obj = urllib.request.Request(
                    ep_url,
                    data=json.dumps(pl_dict).encode('utf-8'),
                    headers={'Content-Type': 'application/json'},
                    method='POST',
                )
                with urllib.request.urlopen(req_obj, timeout=timeout_sec) as r_obj:
                    if r_obj.status == 200:
                        return json.loads(r_obj.read().decode('utf-8'))
                return {}

            pl_try = dict(base_payload)
            cur_mt = int(base_payload.get('max_tokens', 360) or 360)
            if http_thinking_detected[0]:
                pl_try['messages'] = _inject_no_think_msgs(base_payload.get('messages') or [])
                pl_try['max_tokens'] = max(cur_mt * 2, int(retry_min_tokens))
            pl_try['chat_template_kwargs'] = {'enable_thinking': False}
            try:
                resp_d = _post_once(pl_try)
            except urllib.error.HTTPError as http_e:
                if int(getattr(http_e, 'code', 0) or 0) in (400, 422):
                    pl_try.pop('chat_template_kwargs', None)
                    resp_d = _post_once(pl_try)
                else:
                    raise
            choice0 = (resp_d.get('choices') or [{}])[0] if isinstance(resp_d, dict) else {}
            msg0 = choice0.get('message') or {}
            raw_content = str(msg0.get('content') or '')
            raw_reasoning = str(msg0.get('reasoning_content') or msg0.get('reasoning') or '')
            finish_r = str(choice0.get('finish_reason') or '').lower()
            clean_c = _strip_vlm_think_blocks(raw_content)
            has_sep_reasoning = bool(raw_reasoning.strip())
            has_inline_think = '<think>' in raw_content.lower()
            had_think_drain = has_sep_reasoning or (has_inline_think and cur_mt < int(retry_min_tokens))
            needs_think_retry = (
                (not http_thinking_detected[0])
                and (
                    (not clean_c and had_think_drain)
                    or (finish_r == 'length' and had_think_drain and len(clean_c) < max(int(min_usable_chars), 120))
                )
            )
            if needs_think_retry:
                http_thinking_detected[0] = True
                exp_mt = max(cur_mt * 2, int(retry_min_tokens))
                print(
                    f'[EZ-QWEN3-VL] 🧠 {call_label} Reasoning/Thinking model exhausted max_tokens={cur_mt} inside reasoning_content '
                    f'(content={len(clean_c)} chars, finish={finish_r or "n/a"}) -> retrying with /no_think + max_tokens={exp_mt}...'
                )
                pl_retry = dict(base_payload)
                pl_retry['messages'] = _inject_no_think_msgs(base_payload.get('messages') or [])
                pl_retry['max_tokens'] = exp_mt
                pl_retry['chat_template_kwargs'] = {'enable_thinking': False}
                try:
                    resp_d2 = _post_once(pl_retry)
                except urllib.error.HTTPError as http_e2:
                    if int(getattr(http_e2, 'code', 0) or 0) in (400, 422):
                        pl_retry.pop('chat_template_kwargs', None)
                        resp_d2 = _post_once(pl_retry)
                    else:
                        raise
                c2_raw = str(((resp_d2.get('choices') or [{}])[0].get('message') or {}).get('content') or '')
                clean_c2 = _strip_vlm_think_blocks(c2_raw)
                if len(clean_c2) > len(clean_c):
                    return clean_c2
            return clean_c

        if isinstance(blind_prepass_spec, dict) and callable(blind_prepass_spec.get('inject_callback')):
            pre_http_b64s = [u for u in (blind_prepass_spec.get('b64_urls') or []) if u]
            pre_http_grid = str(blind_prepass_spec.get('b64_url') or '')
            if not pre_http_b64s and pre_http_grid:
                pre_http_b64s = [pre_http_grid]
            pre_http_lbls = list(blind_prepass_spec.get('frame_time_labels') or [])
            http_attempts = []
            http_pre_final = ''
            if pre_http_b64s:
                # Tier 1 (v142): Per-window grounded inspection via HTTP (2-4 crisp frames per window -> fits 4096 n_ctx cleanly!)
                if len(pre_http_b64s) >= 2 and len(blind_prepass_spec.get('window_batches') or []) >= 1:
                    def _http_call_win(wb, w_sys, w_usr):
                        w_msg_c = []
                        if wb.get('prepend_anchor_frame0') and pre_http_b64s:
                            w_msg_c.append({'type': 'text', 'text': 'IDENTITY ANCHOR REFERENCE (Frame 1 — DO NOT transcribe; use ONLY to visually match <Subject 1> vs <Subject 2> across camera cuts):'})
                            w_msg_c.append({'type': 'image_url', 'image_url': {'url': pre_http_b64s[0]}})
                        w_lbls = wb.get('frame_labels') or []
                        for pos_k, f_idx in enumerate(wb.get('frame_indices') or []):
                            if 0 <= f_idx < len(pre_http_b64s):
                                t_l = w_lbls[pos_k] if pos_k < len(w_lbls) else f'frame {pos_k + 1}'
                                w_msg_c.append({'type': 'text', 'text': f'Window {wb["win_num"]} Frame {pos_k + 1} ({t_l}):'})
                                w_msg_c.append({'type': 'image_url', 'image_url': {'url': pre_http_b64s[f_idx]}})
                        w_msg_c.append({'type': 'text', 'text': w_usr})
                        w_pl = {'messages': [{'role': 'system', 'content': w_sys}, {'role': 'user', 'content': w_msg_c}], 'temperature': 0.12, 'max_tokens': int(blind_prepass_spec.get('per_window_max_tokens', 360) or 360), 'seed': int(compiler_seed) & 2147483647}
                        if resolved_lm_model:
                            w_pl['model'] = resolved_lm_model
                        return _http_chat_with_thinking_guard(
                            w_pl,
                            timeout_sec=dyn_tok_budget['http_timeout_sec'],
                            retry_min_tokens=1536,
                            min_usable_chars=36,
                            call_label=f'Pass A HTTP Win {wb["win_num"]}/{wb["total_wins"]}',
                        )
                    pw_txt, pw_refused, pw_mode = _run_per_window_pass_a_loop(blind_prepass_spec, _http_call_win, backend_label='HTTP')
                    if pw_txt and not pw_refused and _pass_a_has_usable_window_events(pw_txt):
                        http_pre_final = pw_txt
                        blind_prepass_spec['last_attempt_mode'] = pw_mode
                    elif pw_refused:
                        http_pre_final = pw_txt
                        blind_prepass_spec['last_attempt_mode'] = pw_mode
                if not http_pre_final or not _pass_a_has_usable_window_events(http_pre_final):
                    if pre_http_grid:
                        http_attempts.append(('contact_sheet_retry', [pre_http_grid], str(blind_prepass_spec.get('neutral_retry_system_prompt') or blind_prepass_spec.get('system_prompt', '')), str(blind_prepass_spec.get('neutral_retry_user_prompt') or blind_prepass_spec.get('user_prompt', ''))))
                    if not blind_prepass_spec.get('last_attempt_mode', '').endswith('_refused'):
                        http_attempts.append(('multiframe', pre_http_b64s[:8], str(blind_prepass_spec.get('system_prompt', '')), str(blind_prepass_spec.get('user_prompt', ''))))
            for att_lbl, att_urls, att_sys, att_usr in http_attempts:
                try:
                    pre_msg_c = []
                    for idx_h, h_u in enumerate(att_urls):
                        if len(att_urls) >= 2:
                            lbl_h = pre_http_lbls[idx_h] if idx_h < len(pre_http_lbls) else f'step {idx_h + 1}'
                            pre_msg_c.append({'type': 'text', 'text': f'Reference Frame {idx_h + 1} ({lbl_h}):'})
                        pre_msg_c.append({'type': 'image_url', 'image_url': {'url': h_u}})
                    pre_msg_c.append({'type': 'text', 'text': att_usr})
                    pre_pl = {'messages': [{'role': 'system', 'content': att_sys}, {'role': 'user', 'content': pre_msg_c}], 'temperature': 0.15, 'max_tokens': int(blind_prepass_spec.get('max_tokens', 640) or 640), 'seed': int(compiler_seed) & 2147483647}
                    if resolved_lm_model:
                        pre_pl['model'] = resolved_lm_model
                    pre_c = _http_chat_with_thinking_guard(
                        pre_pl,
                        timeout_sec=dyn_tok_budget['http_timeout_sec'],
                        retry_min_tokens=2048,
                        min_usable_chars=180,
                        call_label=f'Pass A HTTP ({att_lbl})',
                    )
                    print(f'[EZ-QWEN3-VL] 🎬 Pass A HTTP ({att_lbl}, {len(att_urls)} img, model={resolved_lm_model or "active"}) -> {len(pre_c)} chars: {pre_c[:600].replace(chr(10), " | ")}')
                    if _pass_a_has_usable_window_events(pre_c):
                        http_pre_final = pre_c
                        blind_prepass_spec['last_attempt_mode'] = att_lbl
                        break
                    if pre_c and _is_vlm_safety_refusal(pre_c):
                        print(f'[EZ-QWEN3-VL] ⚠️ Pass A HTTP ({att_lbl}) triggered VLM safety refusal — retrying automatically with contact sheet...')
                        http_pre_final = pre_c
                        blind_prepass_spec['last_attempt_mode'] = f'{att_lbl}_refused'
                    elif pre_c:
                        print(f'[EZ-QWEN3-VL] ⚠️ Pass A HTTP ({att_lbl}) returned unparsed/truncated output — retrying automatically...')
                        http_pre_final = pre_c
                except Exception as pre_http_err:
                    print(f'[EZ-QWEN3-VL] ⚠️ Pass A HTTP ({att_lbl}, {len(att_urls)} img) failed: {pre_http_err}')
                    blind_prepass_spec['last_error'] = str(pre_http_err)
            if http_pre_final or http_attempts:
                vlm_user_input = blind_prepass_spec['inject_callback'](http_pre_final)
        for send_images in ([True, False] if all_b64 else [False]):
            try:
                user_msg_content = ([{'type': 'image_url', 'image_url': {'url': u}} for u in all_b64] + [{'type': 'text', 'text': str(vlm_user_input)}]) if send_images else str(vlm_user_input)
                payload = {'messages': [{'role': 'system', 'content': redacted_http_instruction}, {'role': 'user', 'content': user_msg_content}], 'temperature': 0.2, 'max_tokens': dyn_tok_budget['lm_studio_max_tokens'], 'seed': int(compiler_seed) & 2147483647}
                if resolved_lm_model:
                    payload['model'] = resolved_lm_model
                elif vlm_model_name and vlm_model_name != 'LM_STUDIO_ACTIVE_MODEL':
                    payload['model'] = Path(str(vlm_model_name).replace('\\', '/')).stem
                compiled_raw = _http_chat_with_thinking_guard(
                    payload,
                    timeout_sec=dyn_tok_budget['http_timeout_sec'],
                    retry_min_tokens=max(int(dyn_tok_budget['lm_studio_max_tokens']) * 2, 2600),
                    min_usable_chars=180,
                    call_label='Pass B HTTP',
                )
                if compiled_raw:
                    break
            except Exception as lm_err:
                print(f'[EZ-QWEN3-VL] ⚠️ LM Studio HTTP notice (send_images={send_images}, timeout={dyn_tok_budget["http_timeout_sec"]}s): {lm_err}')
                if send_images:
                    continue
                compiled_raw = ''
    if (not direct_bypass_vlm) and (not compiled_raw) and (not attempted_local) and (local_vlm_path is not None) and local_vlm_path.is_dir():
        compiled_raw = _run_local_transformers_vlm(model_dir=local_vlm_path, system_instruction=system_instruction, user_scene_input=vlm_user_input, pil_img=pil_ref, compiler_seed=compiler_seed, extra_pil_imgs=extra_pils, max_new_tokens=dyn_tok_budget['transformers_max_new_tokens'], blind_prepass_spec=blind_prepass_spec, keep_model_hot=keep_vlm_hot, min_new_tokens=vlm_min_tok)
    system_instruction = ''
    redacted_http_instruction = ''
    s5_pass_a_failed = bool(blind_prepass_spec is not None and s5_pass_a_status not in ('vlm_ok', 'vlm_ok_contact_sheet_retry', 'cached_vlm_ok'))
    if blind_prepass_spec is not None or s5_pass_a_status != 'not_active':
        print(f'[EZ-QWEN3-VL] 🎯 Slot #5 Action-Only Verdict: status={s5_pass_a_status} | mode={slot5_focus_mode or "default"} | preview={s5_pass_a_preview[:180]}')
    if compiled_raw and not s5_pass_a_failed and not _is_vlm_safety_refusal(compiled_raw):
        if len(raw_vlm_cache) >= 32:
            raw_vlm_cache.pop(next(iter(raw_vlm_cache)), None)
        raw_vlm_cache[vlm_cache_key] = compiled_raw
    subj_tax_mid = _detect_subject_taxonomy_and_species_lock(eff_user_scene_for_prof, compiled_raw, resolved_age, custom_subject_1_age, has_reference_image=(pil_ref is not None))
    age_diff_low = str(resolved_age_diff).lower()
    age_diff_phrase = '' if 'none' in age_diff_low or 'single' in age_diff_low or 'same' in age_diff_low or bool(subj_tax_mid['is_non_human']) else f', {resolved_age_diff}'
    clean_in = _apply_age_override_to_text(eff_user_scene_for_prof, resolved_age, is_non_human=bool(subj_tax_mid['use_auto_age_bypass']))
    if not is_nsfw:
        clean_in = _scrub_nsfw_terms_for_sfw(clean_in)
    if subj_tax_mid['is_animal_creature'] and not subj_tax_mid['is_avian'] and not subj_tax_mid['allows_metamorphosis'] and subj_tax_mid['matched_species'] and compiled_raw:
        sp_keep = subj_tax_mid['matched_species']
        compiled_raw = _SUBJECT_AVIAN_REGEX.sub(sp_keep, compiled_raw)
    user_wants_elf = bool(re.search(r'(?i)\b(?:elf|elven)\b', str(user_scene_input or '')) and not re.search(r'(?i)\b(?:elven[-\s]?like\s+ears|elf\s+ears)\b', str(user_scene_input or '')))
    if ref_orc_info.get('has_visible_tusks') and not user_wants_elf and compiled_raw:
        compiled_raw = re.sub(
            r'(?i)\b(?:a\s+)?(?:\d{1,2}[-\s]?year[-\s]?old\s+)?(?:young[-\s]?adult\s+|mature\s+|youthful\s+)?(?:female\s+)?elf\b',
            ref_orc_info['trait_clause'],
            compiled_raw,
        )
    if direct_bypass_vlm:
        block1_clean = clean_in
        block2_clean = '[DIRECT BYPASS MODE] Qwen3-VL bypassed (0.00s) — prompt routed directly to [04] image sampler.'
    elif image_only_compact:
        if compiled_raw and not _is_vlm_safety_refusal(compiled_raw):
            c_txt = re.sub(r'(?im)^\s*\[(?:BLOCK\s*1|IMAGE|START_IMAGE|STILL)[^\]]*\]\s*:?\s*', '', str(compiled_raw).strip())
            c_txt = re.split(r'(?im)^\s*(?:\[BLOCK\s*2\]|\[Shot\s*1\]|\[Overall\s+Soundscape\])', c_txt, maxsplit=1)[0].strip()
            block1_clean = re.sub(r'\s{2,}', ' ', c_txt).strip() or clean_in
        else:
            block1_clean = clean_in
        block2_clean = '[IMAGE-ONLY FAST MODE] Video timeline skipped (~220-token Compact Image-Only VLM active).'
    else:
        (block1_clean, block2_clean) = _normalize_qwenvl_two_block_output(compiled_raw=compiled_raw, clean_in=clean_in, resolved_age=resolved_age, age_diff_phrase=age_diff_phrase, resolved_zoom=resolved_zoom, resolved_lighting=resolved_lighting, resolved_cam_move=resolved_cam_move, aesthetic_rule=aesthetic_rule, resolved_duration=resolved_duration, cut_1=cut_1, cut_2=cut_2, resolved_style=resolved_style, is_nsfw=is_nsfw, resolved_audio_mode=eff_audio_mode, rating_tier=rating_tier, allow_camera_movement=allow_cam_move, resolved_stance=resolved_stance, background_extras_crowd=resolved_extras, slot2_is_dual_subject=slot2_is_dual_subject, has_reference_image=is_i2i_ref_framing, resolved_continuity_mode=resolved_continuity_mode, slot5_pose_bridge_active=s5_pose_bridge_active, slot5_requires_framing_follow=s5_requires_framing_follow, slot5_entry_shot_idx=entry_shot_idx_02, slot5_initial_body_geometry=resolved_s5_init_geom, suno_music_summary=suno_music_summary, slot5_window_events=resolved_s5_win_events, slot5_timeline_entry_sec=eff_s5_entry_sec, has_slot4_background=bool(pil_r4 is not None))
    if mapped_s5_shot_events:
        block2_clean = _inject_missing_slot5_window_events_into_block2(block2_clean, mapped_s5_shot_events, user_scene_input=clean_in, slot5_focus_mode=slot5_focus_mode)
    if (pil_ref is None) and resolved_s5_init_geom and entry_shot_idx_02 == 0 and s5_pass_a_status in ('vlm_ok', 'vlm_ok_contact_sheet_retry', 'cached_vlm_ok'):
        ig_pose_body = re.sub(r'(?i)^<Subject\s*1>\s*(?:is\s+)?', '', str(resolved_s5_init_geom).strip()).strip(' .')
        ig_kws = [w.lower() for w in re.findall(r'[A-Za-z]{4,}', ig_pose_body) if w.lower() not in {'subject', 'with', 'from', 'into', 'onto', 'that', 'this', 'body', 'camera', 'hands', 'arms', 'head', 'legs', 'hips'}]
        b1_low_chk = str(block1_clean or '').lower()
        ig_hits = sum(1 for kw in ig_kws[:6] if kw in b1_low_chk)
        if ig_pose_body and len(ig_pose_body) >= 12 and (len(ig_kws) == 0 or ig_hits < min(2, len(ig_kws))):
            block1_clean = f"{str(block1_clean).rstrip('. ')}. Starting frame physical posture: <Subject 1> is {ig_pose_body}."
    if ref_orc_info.get('has_visible_tusks') and not user_wants_elf:
        block1_clean = re.sub(r'(?i)\b(?:female\s+)?elf\b', ref_orc_info['trait_clause'], block1_clean)
        block2_clean = re.sub(r'(?i)\b(?:female\s+)?elf\b', ref_orc_info['trait_clause'], block2_clean)
        pig_lbl = ref_orc_info.get('pigment_label', '')
        if pig_lbl and pig_lbl not in block1_clean.lower() and 'deep red skin' not in block1_clean.lower():
            block1_clean = f"Featuring a {ref_orc_info['trait_clause']}, {block1_clean}"
    wants_facial_metal = _has_explicit_facial_metal_request(clean_in)
    if not wants_facial_metal:
        block1_clean = _scrub_unrequested_facial_metal(block1_clean, clean_in)
        block2_clean = _scrub_unrequested_facial_metal(block2_clean, clean_in)
    if pil_ref is None and dir_3ax['stance_phrase'] and dir_3ax['stance_phrase'][:28].lower() not in block1_clean.lower():
        block1_clean = f"{block1_clean.rstrip('. ')}. Staged {dir_3ax['stance_phrase']}."
    if dir_3ax.get('stance_transition_phrase') and dir_3ax['stance_phrase']:
        trans_p = dir_3ax['stance_transition_phrase']
        hold_p = dir_3ax['stance_phrase']
        if trans_p[:28].lower() not in block2_clean.lower():
            block2_clean = re.sub(
                r'(\[Shot\s*1\]\s*\n)',
                rf"\1<Subject 1> {trans_p}. ",
                block2_clean,
                count=1,
            )
            block2_clean = re.sub(
                r'(\[Shot\s*(?:[2-9]|\d{2,})\]\s*\n)',
                rf"\1Having transitioned into the target posture, <Subject 1> remains {hold_p}. ",
                block2_clean,
                count=1,
            )
    if dir_3ax['choreo_phrase'] and dir_3ax['choreo_phrase'][:28].lower() not in block2_clean.lower():
        block2_clean = re.sub(r'(\[Shot\s*\d+\]\s*\n)', rf"\1<Subject 1> is {dir_3ax['choreo_phrase']}. ", block2_clean)
    if dir_3ax['arc_phrase'] and dir_3ax['arc_phrase'][:28].lower() not in block2_clean.lower():
        block2_clean = re.sub(r'(\[Master Scene & Visual Theme\]\s*\n)', rf"\1Camera Trajectory Arc: {dir_3ax['arc_phrase']}. ", block2_clean, count=1)
    subj_tax_final = _detect_subject_taxonomy_and_species_lock(user_scene_input, f'{compiled_raw} {block1_clean}', resolved_age, custom_subject_1_age, has_reference_image=(pil_ref is not None))
    is_non_human_final = bool(subj_tax_final['is_non_human'])
    morph_final = _extract_prompt_morphology_profile(clean_in)
    has_orc_tusks_final = bool(morph_final['has_tusks']) or bool(ref_orc_info.get('has_visible_tusks'))
    age_prof_final = _build_age_authority_profile(resolved_age, is_female=True, has_orc_tusks=has_orc_tusks_final, allow_facial_metal=wants_facial_metal, style_target=resolved_style, tusk_descriptor=morph_final['feat_desc'], is_non_human=bool(subj_tax_final['use_auto_age_bypass']), species_lock_phrase=subj_tax_final['species_lock_clause'])
    age_years_val = int(age_prof_final['age_years'])
    neg_cfg = load_negative_prompts_config()
    neg_src_path = str(neg_cfg.get('_source_path', '') or '')
    def _neg_txt(sec: str, key: str) -> str:
        return str(neg_cfg.get('_sections', {}).get(sec.upper(), {}).get(key.lower(), '') or '').strip().rstrip(',')
    def _neg_c(val: str) -> str:
        s_v = str(val or '').strip().rstrip(',')
        return f'{s_v}, ' if s_v else ''

    glasses_tpl = _neg_txt('ANATOMY_AND_SUBJECT_GUARDS', 'glasses')
    missing_glasses_tpl = _neg_txt('ANATOMY_AND_SUBJECT_GUARDS', 'missing_glasses')
    combined_eyewear_src = f'{clean_in} {compiled_raw} {block1_clean} {block2_clean}'.lower()
    has_eyewear_intent = bool(re.search(
        r'\b(?:glasses|eyeglasses|sunglasses|spectacles|eyewear|goggles|monocle|pince-nez|cat-eye|horn-rimmed|wire-framed|red-framed|black-framed|gold-framed|glasögon|solglasögon|bågar)\b',
        combined_eyewear_src,
    ))
    glasses_neg = _neg_c(missing_glasses_tpl) if has_eyewear_intent else _neg_c(glasses_tpl)
    has_explicit_asian_intent = bool(re.search(
        r'\b(?:asian|east\s+asian|japanese|korean|chinese|vietnamese|thai|filipina|taiwanese|k-pop|j-pop|hanfu|kimono|asiatisk|japansk|koreansk|kinesisk)\b',
        combined_eyewear_src,
    ))
    has_tattoo_intent = bool(re.search(
        r'\b(?:tattoos?|tattooed|inked\s+arms?|floral\s+tattoo|tatuering(?:ar)?)\b',
        combined_eyewear_src,
    ))
    face_metal_tpl = _neg_txt('ANATOMY_AND_SUBJECT_GUARDS', 'face_metal')
    face_metal_neg = '' if wants_facial_metal else _neg_c(face_metal_tpl)
    has_s5_two_people_final = (
        bool(eff_s5_telemetry.get('s5_has_two_people', False))
        or ('<subject 2>' in str(resolved_s5_init_geom or '').lower())
        or any('<subject 2>' in str((ev.get('event_text', '') if isinstance(ev, dict) else ev) or '').lower() for ev in (resolved_s5_win_events or []))
        or ('<subject 2>' in str(block2_clean or '').lower())
        or ('<main_subject 2>' in str(block2_clean or '').lower())
    )
    has_dual_subj_final = bool(cast_info['has_multi_main_cast']) or has_s5_two_people_final
    has_bg_extras_final = bool(cast_info['has_background_extras'])
    has_male_cast_final = has_dual_subj_final or bool(re.search(r'(?i)\b(?:male|man|men|boy|senator|gentleman|king|prince|lord|father|brother|husband|guy|he|him|his)\b', clean_in))
    masc_guard = '' if (has_male_cast_final or is_non_human_final) else _neg_c(_neg_txt('ANATOMY_AND_SUBJECT_GUARDS', 'masculine_guard'))
    young_wrinkle_guard = _neg_c(_neg_txt('ANATOMY_AND_SUBJECT_GUARDS', 'young_wrinkle_guard'))
    is_fem_subj_final = bool(re.search(r'(?i)\b(?:she|her|female|woman|queen|goddess|heroine)\b', clean_in))
    if is_non_human_final or not is_fem_subj_final:
        fem_guard_neg = ''
    elif age_years_val <= 35 and not has_dual_subj_final:
        fem_guard_neg = f'{masc_guard}{young_wrinkle_guard}'
    else:
        fem_guard_neg = f'{masc_guard}'
    is_indoor_final = (not is_dynamic_continuity) and (not is_non_human_final) and bool(
        re.search(r'(?i)\b(?:studio|news\s+desk|broadcast|indoor|indoors|interior|room|office|tavern|bar|cockpit|interview(?:ing)?|anchor|teleprompter|desk)\b', clean_in)
    ) and not bool(re.search(r'(?i)\b(?:wind|windy|breeze|storm|gale|blizzard|gusts?)\b', clean_in))
    indoor_wind_neg = _neg_c(_neg_txt('ANATOMY_AND_SUBJECT_GUARDS', 'indoor_wind')) if is_indoor_final else ''
    s1_low_final = str(cast_info.get('subj1_summary') or '').lower()
    s2_low_final = str(cast_info.get('subj2_summary') or '').lower()
    s2_has_explicit_other_species = bool(re.search(r'\b(?:goblin|human|elf|elven|dwarf|troll|demon|cyborg|android|vampire)\b', s2_low_final)) and (s1_low_final != s2_low_final)
    s2_trait_guard_neg = 'copying Main_Subject 1 species onto Main_Subject 2, ' if (has_dual_subj_final and s2_has_explicit_other_species) else ''
    anti_twin_txt = _neg_txt('ANATOMY_AND_SUBJECT_GUARDS', 'dual_subject_anti_twin')
    clip77_anti_twin_lead = ''
    if has_dual_subj_final and not has_bg_extras_final:
        dual_bg_txt = _neg_txt('ANATOMY_AND_SUBJECT_GUARDS', 'dual_subject_bg_guard')
        dual_subj_neg = f'{_neg_c(anti_twin_txt)}{s2_trait_guard_neg}{_neg_c(dual_bg_txt)}'
        clip77_anti_twin_lead = ', '.join([x for x in (anti_twin_txt, s2_trait_guard_neg.strip(' ,')) if x])
    elif has_dual_subj_final:
        dual_cr_txt = _neg_txt('ANATOMY_AND_SUBJECT_GUARDS', 'dual_subject_crowd_guard')
        dual_subj_neg = f'{_neg_c(anti_twin_txt)}{s2_trait_guard_neg}{_neg_c(dual_cr_txt)}'
        clip77_anti_twin_lead = ', '.join([x for x in (anti_twin_txt, s2_trait_guard_neg.strip(' ,')) if x])
    elif not has_bg_extras_final and not is_dynamic_continuity:
        dual_subj_neg = _neg_c(_neg_txt('ANATOMY_AND_SUBJECT_GUARDS', 'single_subject_bg_guard'))
    else:
        dual_subj_neg = _neg_c(_neg_txt('ANATOMY_AND_SUBJECT_GUARDS', 'crowd_fusion_guard'))
    double_face_neg = _neg_c(_neg_txt('ANATOMY_AND_SUBJECT_GUARDS', 'double_face'))
    eth_morph_neg = _neg_c(_neg_txt('ANATOMY_AND_SUBJECT_GUARDS', 'ethnicity_lock')) if ((not is_non_human_final) and (not has_explicit_asian_intent) and is_i2i_ref_framing) else ''
    tattoo_loss_neg = _neg_c(_neg_txt('ANATOMY_AND_SUBJECT_GUARDS', 'tattoo_lock')) if ((not is_non_human_final) and has_tattoo_intent) else ''
    is_closeup_face_final = _is_closeup_face_framing(resolved_zoom, clean_in)
    explicit_limbs_or_hands_final = bool(
        re.search(
            r'(?i)\b(?:hands?|fingers?|arms?|legs?|feet|full[-\s]?body|standing|walking|dancing|holding|reaching|gesturing|händer|fingrar|armar|ben)\b',
            clean_in,
        )
    )
    if is_closeup_face_final and not explicit_limbs_or_hands_final:
        hand_anat_neg = ''
        vid_limb_guard = ''
        limb_continuity_video_neg = ''
    else:
        hand_anat_neg = _neg_c(_neg_txt('ANATOMY_AND_SUBJECT_GUARDS', 'hand_anatomy')) if not is_non_human_final else ''
        vid_limb_guard = _neg_txt('VIDEO_NEGATIVE', 'limb_continuity_human' if not is_non_human_final else 'limb_continuity_non_human')
        limb_continuity_video_neg = _neg_c(vid_limb_guard)
    drift_tail_raw = _neg_txt('VIDEO_NEGATIVE', 'drift_tail')
    allow_dark_or_void_bg_final = is_closeup_face_final or bool(
        re.search(
            r'(?i)\b(?:cyberpunk|futuristic|computerized|neon|dark|noir|black\s+background|dark\s+background|void|space|night|cyber|hologram|mörk|svart\s+bakgrund)\b',
            f'{clean_in} {resolved_lighting}',
        )
    )
    if allow_dark_or_void_bg_final and drift_tail_raw:
        drift_tail_raw = re.sub(r'(?i),?\s*\b(?:black\s+void\s+background|solid\s+black\s+background)\b\s*,?', ', ', drift_tail_raw)
        drift_tail_raw = re.sub(r'\s*,\s*,+', ', ', drift_tail_raw).strip(' ,')
    drift_tail_neg = _neg_c(drift_tail_raw)
    drift_neg = f'{glasses_neg}{face_metal_neg}{fem_guard_neg}{eth_morph_neg}{tattoo_loss_neg}{hand_anat_neg}{double_face_neg}{indoor_wind_neg}{dual_subj_neg}{limb_continuity_video_neg}{drift_tail_neg}'
    aud_qual_neg = _neg_c(_neg_txt('AUDIO_AND_CAMERA_GUARDS', 'audio_quality'))
    if eff_audio_mode == 'bgm_with_vocals':
        aud_mode_neg = _neg_c(_neg_txt('AUDIO_AND_CAMERA_GUARDS', 'audio_bgm_with_vocals'))
    elif eff_audio_mode == 'sfx_and_speech':
        aud_mode_neg = _neg_c(_neg_txt('AUDIO_AND_CAMERA_GUARDS', 'audio_sfx_and_speech'))
    elif eff_audio_mode == 'instrumental_bgm':
        aud_mode_neg = _neg_c(_neg_txt('AUDIO_AND_CAMERA_GUARDS', 'audio_instrumental_bgm'))
    else:
        aud_mode_neg = _neg_c(_neg_txt('AUDIO_AND_CAMERA_GUARDS', 'audio_sfx_only'))
        # v148: In non-speech sfx_only mode, explicitly block verbal/gibberish speech generation without muting breathing, moans, or giggles
        no_speech_explicit = bool(
            re.search(
                r'(?i)\b(?:don\'?t\s+(?:speak|talk|say\s+a\s+word)|do\s+not\s+(?:speak|talk|say\s+a\s+word)|never\s+(?:speak|talk)|no\s+(?:dialogue|speech|talking|words|conversation)|without\s+(?:speaking|talking)|silent(?:ly)?|inte\s+prata|säger\s+inte\s+ett\s+ord|tysta)\b',
                str(clean_in or ''),
            )
        )
        speech_block_terms = (
            'human speech, talking, spoken dialogue, gibberish speech, foreign language speech, conversation, speaking words, whispering words, babbling'
            if no_speech_explicit else
            'human speech, talking, spoken dialogue, gibberish speech, foreign language speech, conversation'
        )
        aud_mode_neg = f'{aud_mode_neg}{speech_block_terms}, '
    audio_neg = f'{aud_mode_neg}{drift_neg}{aud_qual_neg}'
    allows_turn_or_rear_final = bool(
        _text_requests_turn_or_rear_view(clean_in)
        or _text_requests_turn_or_rear_view(resolved_s5_init_geom)
        or any(_text_requests_turn_or_rear_view(str(ev)) for ev in (resolved_s5_win_events or []))
    )
    if dir_3ax['is_outro_follow'] or is_dynamic_continuity or s5_pose_bridge_active or allows_turn_or_rear_final:
        audio_neg = re.sub(r'(?i)\b(?:turned\s+back,\s*|spinning\s+around,\s*|walking\s+away\s+from\s+camera,\s*|rear\s+view,\s*|back\s+of\s+head,\s*)', '', audio_neg)
    vid_base_txt = _neg_txt('VIDEO_NEGATIVE', 'core')
    vid_sfw_txt = _neg_txt('VIDEO_NEGATIVE', 'sfw_extra')
    img_base_txt = _neg_txt('IMAGE_NEGATIVE', 'core')
    img_sfw_txt = _neg_txt('IMAGE_NEGATIVE', 'sfw_extra')
    if rating_tier in ('nsfw_explicit', 'uncensored_action'):
        video_core_neg = ', '.join([x for x in (audio_neg.strip(' ,'), vid_base_txt) if x])
        image_rating_neg = img_base_txt
    else:
        eff_img_sfw = re.sub(r'(?i),?\s*\b(?:cleavage|lingerie|bikini|crop\s+top|midriff)\b\s*,?', ', ', img_sfw_txt).strip(' ,') if has_any_ref_outfit_02 else img_sfw_txt
        eff_vid_sfw = re.sub(r'(?i),?\s*\b(?:cleavage|lingerie|bikini|crop\s+top|midriff)\b\s*,?', ', ', vid_sfw_txt).strip(' ,') if has_any_ref_outfit_02 else vid_sfw_txt
        video_core_neg = ', '.join([x for x in (audio_neg.strip(' ,'), eff_vid_sfw, vid_base_txt) if x])
        image_rating_neg = ', '.join([x for x in (eff_img_sfw, img_base_txt) if x])
    style_neg_lead = style_prof.get('neg_prefix', '')
    if age_years_val >= 40 and style_neg_lead:
        style_neg_lead = re.sub(r'(?i),?\s*old\s+wrinkled\s+face', '', style_neg_lead)
    age_neg_lead = '' if (has_dual_subj_final or bool(subj_tax_final['use_auto_age_bypass'])) else age_prof_final['neg_tokens']
    b2_shot_chunks = re.split(r'(?=\[Shot\s+\d+\])', block2_clean)
    prompted_follow_idx_final = None
    b2_shot0_low = ''
    for ch_s in b2_shot_chunks:
        m_ch = re.match(r'\[Shot\s+(\d+)\]\s*([\s\S]*)', ch_s.strip())
        if not m_ch:
            continue
        s_i_ch = int(m_ch.group(1)) - 1
        s_body_ch = m_ch.group(2)
        if s_i_ch == 0:
            b2_shot0_low = s_body_ch
        elif s_i_ch >= 1 and prompted_follow_idx_final is None:
            s0_already_low = bool(_LOWERED_POSTURE_TRANSITION_PAT.search(b2_shot0_low) and not re.search(r'(?i)\b(?:stands?\s+upright|standing\s+upright|stands?\s+tall)\b', b2_shot0_low))
            if (not s0_already_low) and _LOWERED_POSTURE_TRANSITION_PAT.search(s_body_ch):
                prompted_follow_idx_final = s_i_ch
    any_framing_follow_final = bool(s5_requires_framing_follow or (prompted_follow_idx_final is not None))
    s5_cam_shift_neg_pat = re.compile(
        r'(?i)\b(?:camera\s+(?:angle\s+)?(?:shifts?|lowers?|rises?|tilts?|pans?|moves?|tracks?|zooms?|pulls?\s+(?:in|back)|pushes?\s+in|cuts?\s+to)|close[-\s]?up\s+of|high[-\s]?angle\s+shot|low[-\s]?angle\s+shot|extreme\s+close[-\s]?up)\b'
    )
    s5_ev_joined_final = ' '.join(str(e.get('event_text', '') if isinstance(e, dict) else e) for e in (resolved_s5_win_events or []))
    has_slot5_ref_neg_auth = bool(resolved_s5_win_events or resolved_s5_init_geom or s5_pose_bridge_active or s5_requires_framing_follow)
    s5_cam_shift_final = bool(has_slot5_ref_neg_auth or (resolved_s5_win_events and (s5_cam_shift_neg_pat.search(s5_ev_joined_final) or s5_cam_shift_neg_pat.search(block2_clean))))
    preset_3ax_neg = str(dir_3ax.get('combined_3axis_neg') or '').strip()
    cam_lock_neg = '' if (allow_cam_move or s5_cam_shift_final or 'camera zoom-in' in preset_3ax_neg.lower()) else (
        _neg_txt('AUDIO_AND_CAMERA_GUARDS', 'camera_static_follow')
        if any_framing_follow_final else
        _neg_txt('AUDIO_AND_CAMERA_GUARDS', 'camera_static_lock')
    )
    morph_neg_lead = str(morph_final.get('neg_guard') or '').strip()
    species_neg_lead = str(subj_tax_final.get('species_neg_guard') or '').strip()
    sat_strength_val = _resolve_color_saturation_strength(resolved_lighting, custom_style_or_lighting=custom_style_or_lighting, user_scene_input=user_scene_input)
    sat_guard = _neg_txt('ANATOMY_AND_SUBJECT_GUARDS', 'saturation_guard')
    sat_neg_lead = sat_guard if sat_strength_val <= 0.85 else ''
    # 1) Clean, concise, weight-free IMAGE negative prompt driven 100% by root negative_prompts.txt
    is_full_body_zoom_final = 'full-body' in str(resolved_zoom or '').lower() or 'full body' in str(resolved_zoom or '').lower()
    full_body_anti_crop_neg = _neg_txt('ANATOMY_AND_SUBJECT_GUARDS', 'full_body_anti_crop') if (is_full_body_zoom_final and not is_closeup_face_final) else ''
    user_wants_vapor_or_cold = bool(re.search(
        r'(?i)\b(?:snow|winter|frost|cold\s+(?:air|weather|night|morning|wind|outside|breath)|freezing|icy|blizzard|visible\s+breath|breath\s+(?:cloud|steam|vapor|mist)|steam|steamy|sauna|smoke|smoking|cigarette|cigar|vape|vaping|fog|mist|snö|vinter|kallt|frost|ånga|rök)\b',
        f'{clean_in} {user_scene_input}',
    ))
    breath_vapor_neg = '' if user_wants_vapor_or_cold else _neg_txt('ANATOMY_AND_SUBJECT_GUARDS', 'breath_vapor_guard')
    user_wants_laugh_or_joy = bool(re.search(
        r'(?i)\b(?:laugh(?:s|ing|ter)?|giggl(?:e|es|ing)|chuckl(?:e|es|ing)|grin(?:s|ning)?|cheerful|joyful|happy|hilarious|comed(?:y|ic)|skratt(?:a|ar|ande)?|fniss(?:a|ar)?|leende|glad)\b',
        f'{clean_in} {user_scene_input}',
    ))
    is_somber_melancholic_scene = (not user_wants_laugh_or_joy) and bool(re.search(
        r'(?i)\b(?:melanchol(?:y|ic)|sorrow(?:ful)?|grief|grieving|sad(?:ness)?|tragic|mourn(?:ful|ing)?|heartbroken|bleak|somber|sombre|resignation|tears?\s+in\s+rain|time\s+to\s+die|weeping|crying|sorg(?:sen|set|lig)?|vemod(?:ig)?|melankol(?:i|isk)|tårar)\b',
        f'{clean_in} {user_scene_input}',
    ))
    somber_anti_laugh_neg = _neg_txt('ANATOMY_AND_SUBJECT_GUARDS', 'somber_anti_laugh_guard') if is_somber_melancholic_scene else ''
    user_wants_supernatural_fx = bool(re.search(
        r'(?i)\b(?:glowing\s+eyes?|red\s+eyes?|orange\s+eyes?|fiery\s+eyes?|demon\s+eyes?|cat[-\s]?slit|cyborg\s+eyes?|laser\s+(?:eyes?|beams?)|energy\s+(?:beams?|aura|rays?)|magic\s+(?:aura|sparks?|glow)|supernatural|vampire|possessed|sci[-\s]?fi\s+powers?|lysande\s+ögon|röda\s+ögon|lasrar|magi)\b',
        f'{clean_in} {user_scene_input}',
    ))
    anti_supernatural_fx_neg = (
        ''
        if user_wants_supernatural_fx
        else 'glowing eyes, glowing blue eyes, neon eyes, luminous irises, glowing orange eyes, glowing red eyes, demon cat-slit eyes, laser beams, energy aura behind head, sudden eye color change'
    )
    user_wants_short_hair_or_ribbon = bool(re.search(
        r'(?i)\b(?:bob\s+cut|short\s+bob|chin[-\s]?length|pixie\s+cut|short\s+hair|hair\s+ribbon|satin\s+ribbon|hair\s+bow|kort\s+hår|pagefrisyr|rosett)\b',
        f'{clean_in} {user_scene_input}',
    ))
    char_sheet_hair_low = str(char_identity_sheet.get('hair_style') or '').lower()
    char_has_long_hair_02 = bool(
        re.search(r'(?i)\b(?:long|waist[-\s]?length|chest[-\s]?length|shoulder[-\s]?length|flowing)\b', char_sheet_hair_low)
        or re.search(r'(?i)\b(?:long\s+(?:dark|black|brown|blonde|red|straight|wavy|flowing)?\s*hair|långt\s+hår)\b', f'{clean_in} {user_scene_input}')
    )
    anti_hair_drift_neg = (
        'sudden short bob haircut, unprompted hair ribbon, sudden hairstyle change'
        if ((not is_non_human_final) and (not user_wants_short_hair_or_ribbon) and ((pil_r2 is not None and pil_ref is None) or char_has_long_hair_02))
        else ''
    )
    user_wants_skirt_or_costume = bool(re.search(
        r'(?i)\b(?:skirt|mini[-\s]?skirt|pleated|schoolgirl|sailor\s+uniform|ribbon|bow|kjol|uniform|medieval\s+armor|armor|fedora|hat)\b',
        f'{clean_in} {user_scene_input}',
    ))
    anti_wardrobe_drift_neg = (
        'unprompted pleated mini-skirt, unprompted schoolgirl uniform, unprompted back ribbon, unprompted wardrobe swap'
        if ((not is_non_human_final) and (not user_wants_skirt_or_costume) and ((pil_r2 is not None and pil_ref is None) or bool(char_identity_sheet.get('base_outfit'))))
        else ''
    )
    img_style_clean = sanitize_modern_dit_negative_prompt(style_neg_lead, strip_audio_video=True, strip_cjk=True, max_terms=10)
    img_age_clean = sanitize_modern_dit_negative_prompt(age_neg_lead, strip_audio_video=True, strip_cjk=True, max_terms=6)
    img_anat_clean = sanitize_modern_dit_negative_prompt(
        f'{anti_supernatural_fx_neg}, {anti_hair_drift_neg}, {anti_wardrobe_drift_neg}, {full_body_anti_crop_neg}, {somber_anti_laugh_neg}, {breath_vapor_neg}, {clip77_anti_twin_lead}, {species_neg_lead}, {morph_neg_lead}, {glasses_neg}{face_metal_neg}{fem_guard_neg}{eth_morph_neg}{tattoo_loss_neg}{hand_anat_neg}',
        strip_audio_video=True,
        strip_cjk=True,
        max_terms=30 if (anti_supernatural_fx_neg or anti_wardrobe_drift_neg or full_body_anti_crop_neg or somber_anti_laugh_neg) else 18,
    )
    raw_auto_image_neg = ', '.join([x for x in (img_style_clean, img_age_clean, sat_neg_lead, img_anat_clean, image_rating_neg) if x])
    auto_image_neg = sanitize_modern_dit_negative_prompt(raw_auto_image_neg, strip_audio_video=True, strip_cjk=True, max_terms=48)
    # 2) Clean, weight-free VIDEO negative prompt driven 100% by root negative_prompts.txt
    user_requests_backward_motion = bool(re.search(
        r'(?i)\b(?:(?:walks?|walking|runs?|running|rides?|riding|moves?|moving|steps?|stepping)\s+backwards?|baklänges|backs?\s+(?:up|away)|backing\s+(?:up|away)|(?:drives?|driving)\s+in\s+reverse|moonwalk\w*|backar)\b',
        f'{clean_in} {user_scene_input}',
    ))
    anti_backward_loco_neg = '' if user_requests_backward_motion else 'walking backwards, running backwards, riding backwards, driving in reverse, moonwalking backward stride'
    user_requests_japanese_ctx = bool(re.search(
        r'(?i)\b(?:japanese|japan|tokyo|kyoto|osaka|kanji|katakana|hiragana|japanska)\b|[\u3040-\u30ff\u4e00-\u9fff]',
        f'{clean_in} {user_scene_input}',
    ))
    anti_unprompted_jp_neg = '' if user_requests_japanese_ctx else 'foreign Japanese speech, Japanese kanji exit sign, random piano chord'
    vid_lead_combo = ', '.join([x for x in (anti_supernatural_fx_neg, anti_hair_drift_neg, anti_wardrobe_drift_neg, anti_backward_loco_neg, anti_unprompted_jp_neg, somber_anti_laugh_neg, vid_limb_guard, clip77_anti_twin_lead, species_neg_lead, morph_neg_lead, preset_3ax_neg, cam_lock_neg, sat_neg_lead, age_neg_lead, style_neg_lead) if x])
    aud_mode_lead_final = aud_mode_neg.strip(' ,') if eff_audio_mode in ('sfx_only', 'sfx_and_speech') else ''
    raw_auto_video_neg = ', '.join([x for x in (aud_mode_lead_final, vid_lead_combo, video_core_neg) if x])
    auto_video_neg = sanitize_modern_dit_negative_prompt(raw_auto_video_neg, strip_audio_video=False, strip_cjk=True, max_terms=84)
    auto_adaptive_neg = auto_video_neg
    universal_img_priority_guards = sanitize_modern_dit_negative_prompt(
        ', '.join([x for x in (anti_supernatural_fx_neg, anti_hair_drift_neg, anti_wardrobe_drift_neg) if x]),
        strip_audio_video=True,
        strip_cjk=True,
        max_terms=10,
    )
    universal_vid_priority_guards = sanitize_modern_dit_negative_prompt(
        ', '.join([x for x in (anti_supernatural_fx_neg, anti_hair_drift_neg, anti_wardrobe_drift_neg, anti_backward_loco_neg) if x]),
        strip_audio_video=False,
        strip_cjk=True,
        max_terms=16,
    )
    raw_custom_neg_str = str(custom_negative_prompt or '').strip()
    raw_custom_img_neg = str(custom_image_negative_prompt or '').strip()
    raw_custom_vid_neg = str(custom_video_negative_prompt or '').strip()
    custom_neg_str = _reconcile_custom_negative_style_collision(raw_custom_neg_str, resolved_style, style_neg_lead) if raw_custom_neg_str else ''
    custom_img_neg_str = _reconcile_custom_negative_style_collision(raw_custom_img_neg, resolved_style, style_neg_lead) if raw_custom_img_neg else ''
    custom_vid_neg_str = _reconcile_custom_negative_style_collision(raw_custom_vid_neg, resolved_style, style_neg_lead) if raw_custom_vid_neg else ''
    if custom_img_neg_str:
        image_neg = _merge_custom_and_auto_negative_guards(custom_img_neg_str, universal_img_priority_guards, strip_audio_video=True, max_terms=0)
    elif custom_neg_str:
        image_neg = _merge_custom_and_auto_negative_guards(custom_neg_str, universal_img_priority_guards, strip_audio_video=True, max_terms=0)
    else:
        image_neg = auto_image_neg
    if custom_vid_neg_str:
        video_neg = _merge_custom_and_auto_negative_guards(custom_vid_neg_str, universal_vid_priority_guards, strip_audio_video=False, max_terms=0)
    elif custom_neg_str:
        video_neg = _merge_custom_and_auto_negative_guards(custom_neg_str, universal_vid_priority_guards, strip_audio_video=False, max_terms=0)
    else:
        video_neg = auto_video_neg
    adaptive_neg = video_neg
    block1_clean = _scrub_leaked_reference_slot_meta_from_image_prompt(_normalize_nested_subject_tags(block1_clean), strip_subject_xml_tags=False)
    if (not user_wants_vapor_or_cold) and block1_clean:
        # Static keyframe image prompt ONLY: strip audio-only breathing/panting words that trigger Danbooru/anime visible breath vapor clouds
        block1_clean = re.sub(
            r'(?i),?\s*\b(?:with\s+)?(?:heavy|shallow|rapid|ragged|deep)\s+breathing\b|,?\s*\b(?:is\s+|are\s+)?breathing\s+(?:heavily|hard|rapidly|deeply|softly|with\s+anticipation)\b|,?\s*\b(?:panting|gasping\s+for\s+air)\b',
            '',
            block1_clean,
        )
        block1_clean = re.sub(r'\s{2,}', ' ', re.sub(r',\s*,+', ', ', block1_clean)).strip(' ,;:-')
    if is_full_body_zoom_final and not is_closeup_face_final and not is_non_human_final and block1_clean and not re.search(r'(?i)\b(?:head[-\s]?to[-\s]?toe|feet|shoes|heels|boots|sneakers|barefoot)\b', block1_clean):
        block1_clean = f"Full-body head-to-toe shot with the entire standing figure from top of head down to feet visible inside the frame, {block1_clean}"
    if pil_ref is None and char_identity_sheet.get('summary') and (not is_non_human_final) and block1_clean:
        block1_clean = _inject_character_identity_sheet_into_prompt(block1_clean, char_identity_sheet, user_scene_input=f'{clean_in} {user_scene_input}')
    block1_clean = _scrub_positive_prompt_eye_negations(block1_clean, user_wants_supernatural_eyes=user_wants_supernatural_fx)
    block2_clean = _scrub_positive_prompt_eye_negations(_normalize_nested_subject_tags(block2_clean), user_wants_supernatural_eyes=user_wants_supernatural_fx)
    if vram_cleanup_after and not keep_vlm_hot:
        release_local_vlm_hot_cache(verbose=False)
        if hasattr(comfy.model_management, 'unload_all_models'):
            comfy.model_management.unload_all_models()
        if hasattr(comfy.model_management, 'soft_empty_cache'):
            comfy.model_management.soft_empty_cache()
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
            try:
                torch.cuda.reset_peak_memory_stats()
            except Exception:
                pass
    resolved_meta = {'vlm_compile_mode': eff_vlm_mode_tag, 'master_duration': resolved_duration, 'duration_seconds': dur_seconds_val, 'style_target': resolved_style, 'camera_zoom': resolved_zoom, 'lighting_ambient': resolved_lighting, 'color_saturation_strength': float(sat_strength_val), 'subject_1_age': age_prof_final['age_label'] or ('species-auto' if is_non_human_final else 'auto'), 'subject_1_age_num': age_years_val, 'is_non_human_subject': is_non_human_final, 'subject_species_category': str(subj_tax_final['category']), 'matched_subject_species': str(subj_tax_final['matched_species']), 'age_difference': resolved_age_diff, 'camera_movement': resolved_cam_move, 'allow_camera_movement': bool(allow_cam_move), 'scene_continuity_mode': str(scene_continuity_mode), 'resolved_scene_continuity_mode': str(resolved_continuity_mode), 'content_rating_mode': str(content_rating_mode), 'content_rating_tier': rating_tier, 'audio_soundtrack_mode': eff_audio_mode, 'subject_stance_posture': resolved_stance, 'body_choreography_preset': resolved_choreo, 'camera_trajectory_arc': resolved_arc, 'background_extras_crowd': resolved_extras, 'main_cast_count': int(cast_info['main_cast_count']), 'main_subjects': list(cast_info.get('main_subjects', [])), 'active_subject_count': int(cast_info.get('active_subject_count', 0)), 'active_subjects': list(cast_info.get('active_subjects', [])), 'scene_archetype': str(cast_info['scene_archetype']), 'has_background_extras': bool(cast_info['has_background_extras']), 'cast_continuity_lock': str(cast_info['cast_continuity_lock']), 'is_multi_subject_crowd': bool(dir_3ax['is_multi_subject_crowd']), 'prompt_engine_mode': prompt_mode_tag, 'is_licensed': bool(is_licensed), 'negative_prompts_source_path': neg_src_path, 'auto_negative_prompt': auto_adaptive_neg, 'auto_generated_negative_prompt': auto_adaptive_neg, 'auto_image_negative_prompt': auto_image_neg, 'auto_video_negative_prompt': auto_video_neg, 'image_negative_prompt': image_neg, 'video_negative_prompt': video_neg, 'universal_continuity_img_guards': universal_img_priority_guards, 'universal_continuity_vid_guards': universal_vid_priority_guards, 'character_identity_sheet': dict(char_identity_sheet), 'custom_negative_override_active': bool(custom_neg_str), 'custom_image_negative_override_active': bool(custom_img_neg_str), 'custom_video_negative_override_active': bool(custom_vid_neg_str), 'slot5_window_events': list(resolved_s5_win_events), 'slot5_initial_body_geometry': str(resolved_s5_init_geom), 'slot5_cross_slot_geometry': dict(eff_s5_cross_geom), 'slot5_pose_bridge_active': bool(s5_pose_bridge_active), 'slot5_requires_framing_follow': bool(s5_requires_framing_follow), 'slot5_entry_shot_idx': int(entry_shot_idx_02), 'slot5_window_state_shift_flags': list(s5_state_shift_flags), 'slot5_timeline_entry_sec': float(eff_s5_entry_sec), 'slot5_actual_duration_sec': float(eff_s5_actual_dur_sec), 'slot5_timeline_exit_sec': float(eff_s5_exit_sec), 'slot5_focus_mode': str(slot5_focus_mode or ''), 'slot5_action_only_override': bool(s5_focus_auth_02['is_action_only_override']), 'slot5_pass_a_status': str(s5_pass_a_status), 'slot5_pass_a_preview': str(s5_pass_a_preview), 'allows_turn_or_rear_view': bool(allows_turn_or_rear_final), 'prompted_posture_follow_active': bool(prompted_follow_idx_final is not None), 'prompted_posture_entry_shot_idx': int(prompted_follow_idx_final if prompted_follow_idx_final is not None else 0)}
    return (block1_clean, block2_clean, adaptive_neg, resolved_meta)

