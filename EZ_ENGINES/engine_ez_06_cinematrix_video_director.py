# -*- coding: utf-8 -*-

import re
import math
import gc
import torch
import comfy.utils
import comfy.model_management

MASTER_DURATION_PRESETS = ['5-second', '10-second', '15-second', '20-second', '25-second', '30-second', '45-second', '60-second']
MOTION_PHYSICS_MODES = [
    'auto_from_style_and_audio (Auto from Style & Audio)',
    'natural_organic (Natural Biological Physics & Weight)',
    'expressive_vocal_mocap (Music Video & Expressive Lip-Sync)',
    'stylized_2d_sakuga (Anime / Cartoon "On-Twos" Snap)',
    'hyper_kinetic_unnatural (Hyper-Kinetic / Explosive / Creature Motion)',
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
TEMPORAL_WINDOW_HORIZON_MODES = [
    'auto_pro_focus_adaptive (PRO Dynamic Focus-Seam — Locks Window Seam & Character LoRA on Face Focus)',
    '5s_precision_anchor (5s Fixed Interval — 124r / 37t — Tight Identity Lock & 4 Acts/20s)',
    '10s_native_long_take (10s Fixed Interval — 243r / 72t — Native Long-Take & Fewer Seams)',
]
SCENE_CONTINUITY_MODES = [
    'auto_from_prompt (Auto from Prompt — Locked Stage / One-Shot / Multi-Scene Cuts)',
    'locked_stage_environment (Locked Room & Stage — Same Set, Lighting & Location)',
    'continuous_one_shot (Continuous One-Shot — Unbroken Camera Move Across Environments)',
    'hollywood_multi_scene_cuts (Hollywood Multi-Scene Cuts — True Editorial Cuts Between Acts)',
]
H3_PHASE_LOCK_CYCLE_MODES = [
    'auto_from_overlap (Auto from Overlap — 5f / 22f / 39f)',
    '0_cycles_5f (0 Cycles — 5 Frames / 2 Tokens — Fast & Minimal Cost)',
    '1_cycle_22f (1 Cycle — 22 Frames / 7 Tokens — Motion & Camera Momentum)',
    '2_cycles_39f (2 Cycles — 39 Frames / 12 Tokens — Max Camera Inertia)',
]


def resolve_h3_phase_lock_config(
    overlap_frames: int = 8,
    h3_phase_lock_cycles: str = '',
    h3_soft_ramp_tokens: int = 0,
) -> dict:
    mode_low = str(h3_phase_lock_cycles or '').strip().lower()
    if mode_low.startswith('0_') or mode_low == '0':
        total_cycles = 0
    elif mode_low.startswith('1_') or mode_low == '1':
        total_cycles = 1
    elif mode_low.startswith('2_') or mode_low == '2':
        total_cycles = 2
    else:
        ov_in = max(0, int(overlap_frames or 0))
        if ov_in < 14:
            total_cycles = 0
        elif ov_in < 31:
            total_cycles = 1
        else:
            total_cycles = 2
    copied_tokens = 2 + 5 * total_cycles
    copied_frames = 5 + 17 * total_cycles
    req_ramp = max(0, int(h3_soft_ramp_tokens or 0))
    # Only apply soft noise-mask ramp strictly inside copied latents when at least 1 full 17f cycle is locked
    ramp_tokens = min(req_ramp, 2, max(0, copied_tokens - 5)) if total_cycles >= 1 else 0
    hard_lock_tokens = copied_tokens - ramp_tokens
    q_h, r_h = divmod(max(0, hard_lock_tokens), 5)
    hard_lock_frames = 17 * q_h + sum((1, 4, 4, 4, 4)[:r_h])
    return {
        'total_cycles': int(total_cycles),
        'copied_tokens': int(copied_tokens),
        'copied_frames': int(copied_frames),
        'ramp_tokens': int(ramp_tokens),
        'hard_lock_tokens': int(hard_lock_tokens),
        'hard_lock_frames': int(hard_lock_frames),
        'mode_label': str(h3_phase_lock_cycles or H3_PHASE_LOCK_CYCLE_MODES[0]),
    }



def resolve_scene_continuity_mode(
    scene_continuity_mode: str = '',
    user_scene_input: str = '',
    subject_stance_posture: str = '',
    body_choreography_preset: str = '',
    camera_trajectory_arc: str = '',
) -> str:
    try:
        from .engine_ez_02_cinematrix_qwenvl_timeline import resolve_scene_continuity_mode as _ez02_resolve_cont
        return _ez02_resolve_cont(
            scene_continuity_mode=scene_continuity_mode,
            user_scene_input=user_scene_input,
            subject_stance_posture=subject_stance_posture,
            body_choreography_preset=body_choreography_preset,
            camera_trajectory_arc=camera_trajectory_arc,
        )
    except Exception:
        m_low = str(scene_continuity_mode or '').strip().lower()
        if m_low.startswith('locked_stage'):
            return 'locked_stage_environment'
        if m_low.startswith('continuous_one_shot'):
            return 'continuous_one_shot'
        if m_low.startswith('hollywood_multi_scene'):
            return 'hollywood_multi_scene_cuts'
        return 'locked_stage_environment'


def _split_general_narrative_beats(user_scene_input: str, num_shots: int, continuity_mode: str = 'locked_stage_environment') -> list:
    try:
        from .engine_ez_02_cinematrix_qwenvl_timeline import _split_general_narrative_beats as _ez02_split_beats
        return _ez02_split_beats(user_scene_input, num_shots, continuity_mode=continuity_mode)
    except Exception:
        return []


_NEGATED_MUSIC_PHRASE_RE_06 = re.compile(
    r'(?i)\b(?:zero|no|without|free\s+of|absence\s+of|suppress(?:ed|ing)?|avoid(?:ing)?)\s+'
    r'(?:background\s+|diegetic\s+|ambient\s+|instrumental\s+|synthesized\s+|unrequested\s+)?'
    r'(?:music|musical\s+score|soundtrack|score|piano(?:\s+chords)?|synth(?:\s+pads?)?|melody|strings|orchestra|song|singing|vocals|instruments?)\b'
)

_EXPLICIT_DIEGETIC_MUSIC_RE_06 = re.compile(
    r'(?i)\b(?:'
    r'play(?:s|ing)?\s+(?:the\s+|a\s+|an\s+|on\s+(?:the\s+|a\s+)?)?(?:grand\s+|upright\s+|electric\s+|acoustic\s+)?'
    r'(?:piano|guitar|violin|cello|drums?|drum\s*kit|saxophone|trumpet|flute|harp|bass|keyboard|synthesizer|organ|accordion|banjo|ukulele|harmonica|instrument)'
    r'|(?:grand|upright)\s+piano|(?:acoustic|electric|bass)\s+guitar|violinist|pianist|guitarist|drummer|cellist|saxophonist|musician|orchestra|symphony|string\s+quartet'
    r'|(?:live\s+)?(?:jazz\s+|rock\s+|pop\s+|metal\s+|acoustic\s+|street\s+)?band|concert(?:\s+hall|\s+stage)?|music\s+(?:festival|video|club|hall|studio|playing)'
    r'|sing(?:s|ing)\s+(?:a\s+|the\s+|her\s+|his\s+|their\s+|softly|loudly|passionately|expressively|on\s+stage|into\s+(?:a|the)\s+mic|a\s+song|a\s+melody|a\s+ballad|a\s+lullaby|opera|karaoke)'
    r'|singer|opera|choir|choral|karaoke|rap(?:s|ping)|beatbox(?:es|ing)|dj\s+(?:booth|set|mixing|spins|turntable)|turntable|vinyl\s+record|record\s+player|jukebox|boombox|car\s+stereo|radio\s+playing\s+music'
    r'|(?:piano|guitar|jazz|classical|ambient|orchestral|violin|club|dance|rock|synth|lofi|lo-fi)\s+(?:music|melody|chords|score|track|beat|rhythm)'
    r'|musical\s+performance|nightclub\s+music|club\s+music|dance\s+music'
    r'|(?:spelar|sjunger)\s+(?:piano|gitarr|fiol|trummor|musik|en\s+l[aå]t|en\s+s[aå]ng|konsert)'
    r')\b'
)


def _prompt_requests_diegetic_music(prompt_text: str, user_scene_input: str = '') -> bool:
    """Return True when the user's prompt explicitly asks for on-screen/diegetic music, instruments, singing, or concerts (ignoring negated anti-music clauses)."""
    combined = f"{str(user_scene_input or '')}\n{str(prompt_text or '')}".strip()
    if not combined:
        return False
    cleaned = _NEGATED_MUSIC_PHRASE_RE_06.sub(' ', combined)
    return bool(_EXPLICIT_DIEGETIC_MUSIC_RE_06.search(cleaned))


def extract_editorial_scenecut_window_indices(act_prompts: list, continuity_mode: str = 'locked_stage_environment', allow_slot5_camera_cuts: bool = False) -> list:
    is_hollywood = str(continuity_mode or '').strip().lower() == 'hollywood_multi_scene_cuts'
    if ((not is_hollywood) and (not allow_slot5_camera_cuts)) or not isinstance(act_prompts, list):
        return []
    cut_indices = []
    if is_hollywood:
        cut_pat = re.compile(
            r'(?i)(?:\[\s*(?:SCENE[\s_-]*CUT|HARD[\s_-]*CUT|SMASH[\s_-]*CUT|MATCH[\s_-]*CUT)\s*\]|\beditorial\s+scene\s+cut\b|\bcinematic\s+scene\s+cut\b|\bsmash\s+cut\s+to\b|\bmatch\s+cut\s+to\b|\bhard\s+cut\s+to\b|\bcut\s+to\s*:)',
        )
    else:
        # Universal Slot #5 reference-video camera-cut detector:
        # Fires ONLY on windows where the reference video explicitly cuts or abruptly shifts shot scale
        # (e.g. wide -> extreme close-up, shot/reverse-shot angle cut). One-shot continuous reference videos return [].
        cut_pat = re.compile(
            r'(?i)(?:\[\s*(?:SCENE[\s_-]*CUT|HARD[\s_-]*CUT|SMASH[\s_-]*CUT|MATCH[\s_-]*CUT)\s*\]'
            r'|\b(?:the\s+)?(?:camera|view|shot|frame)\s+(?:abruptly\s+|suddenly\s+|cleanly\s+)?cuts?\s+to\b'
            r'|\b(?:the\s+)?(?:camera|view|shot|frame)\s+(?:abruptly\s+|suddenly\s+)?shifts?\s+to\s+(?:an?\s+)?(?:extreme|tight|macro|overhead|top[-\s]?down|low[-\s]?angle|high[-\s]?angle|reverse|wide|over[-\s]?the[-\s]?shoulder)\s+(?:close[-\s]?up|shot|angle|view|framing)\b'
            r'|\bhard\s+cut\s+to\b|\bsmash\s+cut\s+to\b|\bmatch\s+cut\s+to\b|\beditorial\s+scene\s+cut\b|\bcinematic\s+scene\s+cut\b|\bcut\s+to\s*:)',
        )
    _explicit_hard_cut_pat = re.compile(
        r'(?i)(?:\[\s*(?:HARD[\s_-]*CUT|SMASH[\s_-]*CUT|MATCH[\s_-]*CUT)\s*\]'
        r'|\b(?:hard\s+cut\s+to|smash\s+cut\s+to|match\s+cut\s+to|jump\s+cut'
        r'|meanwhile|flashback|flash[-\s]?forward|cut\s+back\s+to'
        r'|hours\s+later|minutes\s+later|later\s+that\s+(?:night|evening|day|morning)|the\s+next\s+(?:day|morning|night)'
        r'|(?:another|different|second|other)\s+(?:car|vehicle|sedan|room|apartment|flat|office|cafe|building))\b)'
    )
    _env_families = (
        ('vehicle', re.compile(r'(?i)\b(?:inside\s+(?:a\s+|the\s+)?(?:dim\s+|dark\s+|quiet\s+)?(?:interior\s+of\s+(?:a\s+|the\s+)?)?(?:parked\s+|moving\s+|dark\s+)?(?:car|vehicle|sedan|cabin)|interior\s+of\s+(?:a\s+|the\s+)?(?:parked\s+|moving\s+|dark\s+)?(?:car|vehicle|sedan)|car\s+(?:interior|cabin|moves|slows|idling|windows?|seats?)|windshield|side\s+windows?|rain[-\s]?streaked\s+(?:car\s+)?glass|cheek\s+against\s+the\s+cool\s+glass|dashboard|steering\s+wheel|rear[-\s]?view\s+mirror|back\s+seat|passenger\s+seat|driver\'?s?\s+seat)\b')),
        ('stairwell_hallway', re.compile(r'(?i)\b(?:stairwell|staircase|stairway|stairs|hallway|corridor|landing|railing|banister|elevator|foyer|building\s+lobby|apartment\s+hall(?:way)?)\b')),
        ('kitchen', re.compile(r'(?i)\b(?:kitchen|stove|countertop|fridge|refrigerator|kitchen\s+sink|dining\s+table)\b')),
        ('bedroom', re.compile(r'(?i)\b(?:bedroom|bedside|mattress|pillow|headboard|under\s+the\s+covers|on\s+the\s+bed)\b')),
        ('bathroom', re.compile(r'(?i)\b(?:bathroom|shower|bathtub|bathroom\s+mirror|vanity\s+sink|tiled\s+bathroom)\b')),
        ('living_room', re.compile(r'(?i)\b(?:living\s+room|couch|sofa|armchair|coffee\s+table|bookshelf)\b')),
        ('balcony', re.compile(r'(?i)\b(?:balcony|terrace|patio|rooftop)\b')),
        ('office_cafe', re.compile(r'(?i)\b(?:office|workspace|conference\s+room|cubicle|cafe|coffee\s+shop|diner|restaurant|bar\s+counter|booth\s+table|studio\s+room)\b')),
        ('generic_room', re.compile(r'(?i)\b(?:inside\s+(?:the\s+|her\s+|his\s+|their\s+)?(?:apartment|flat|room)|apartment\s+interior|warmly\s+lit\s+(?:room|apartment|interior)|lamp[-\s]?lit\s+(?:room|apartment|interior))\b')),
    )
    _subrooms = {'kitchen', 'bedroom', 'bathroom', 'living_room', 'balcony'}
    _env_exit_pat = re.compile(r'(?i)\b(?:steps?\s+out\s+of\s+the\s+(?:car|vehicle|building|apartment|room|elevator)|gets?\s+out\s+of\s+the\s+(?:car|vehicle)|exits?\s+the\s+(?:car|vehicle|building|apartment|room)|standing\s+outside(?:\s+on\s+the\s+street|\s+the\s+car)?|walks?\s+out(?:side)?\s+onto\s+the\s+(?:street|sidewalk|alley)|enters?\s+the\s+(?:car|vehicle|building|apartment|stairwell|room|kitchen|bedroom|bathroom|living\s+room)|steps?\s+inside\s+the\s+(?:apartment|room|car|building|kitchen|bedroom|bathroom))\b')

    def _detect_env_family(txt: str) -> str:
        for fam_name, fam_rx in _env_families:
            if fam_rx.search(txt):
                return fam_name
        return ''

    for w_idx, act_txt in enumerate(act_prompts):
        if w_idx <= 0:
            continue
        cur_s = str(act_txt or '')
        if cut_pat.search(cur_s):
            # Explicit [HARD CUT]/[SMASH CUT]/[MATCH CUT], parallel action, or time-jump cues ALWAYS take precedence.
            if _explicit_hard_cut_pat.search(cur_s):
                cut_indices.append(int(w_idx))
                continue
            # Guard against redundant consecutive [SCENE CUT] tags inside the exact same enclosed sub-environment
            # while allowing distinct sub-room transitions (e.g. kitchen -> bedroom) and exit/entry transitions.
            if is_hollywood and w_idx >= 1 and not allow_slot5_camera_cuts:
                prev_s = str(act_prompts[w_idx - 1] or '')
                prev_fam = _detect_env_family(prev_s)
                cur_fam = _detect_env_family(cur_s)
                same_env = bool(
                    prev_fam and cur_fam and (
                        prev_fam == cur_fam
                        or (prev_fam in _subrooms and cur_fam == 'generic_room')
                        or (prev_fam == 'generic_room' and cur_fam in _subrooms and not _env_exit_pat.search(cur_s))
                    )
                )
                if same_env and not _env_exit_pat.search(cur_s):
                    continue
            cut_indices.append(int(w_idx))
    return cut_indices


_FLAT_2D_STYLE_DRIFT_PAT = re.compile(
    r'(?i)(?:'
    r'Authentic\s+flat\s+2D\s+(?:Japanese\s+TV\s+)?anime(?:\s+cel-shaded)?\s+(?:animation\s+sequence|keyframe(?:\s+screenshot)?|style)(?:\s+with\s+[^.]+)?\.?'
    r'|Flat\s+2D\s+traditional\s+cel-shaded\s+cartoon\s+animation\s+sequence(?:\s+with\s+[^.]+)?\.?'
    r'|\bJapanese\s+TV\s+anime\b'
    r'|\bconsistent\s+flat\s+2D\s+(?:Japanese\s+TV\s+)?anime\s+visual\s+style(?:\s+throughout)?\.?'
    r'|\bstrictly\s+flat\s+2D\s+(?:Japanese\s+TV\s+)?cel-animation\s+frame[^.)]*'
    r'|\bflat\s+2D\s+(?:Japanese\s+TV\s+)?(?:cel-shaded\s+)?anime\s+(?:style|visual\s+style|cel-shading|linework|color\s+fills)[^.,;)]*'
    r'|\bcrisp\s+(?:hand-drawn\s+)?(?:cel-shaded\s+linework|black\s+ink\s+lineart(?:\s+outlines)?)\b'
    r'|\bdiscrete\s+2-tone\s+flat\s+cel\s+shadow(?:s|\s+steps)?\b'
    r'|\bflat\s+matte\s+2D\s+anime\s+color\s+fills\s+without\s+3D\s+gradients\b'
    r')'
)


def _reconcile_video_style_for_keyframe_vs_t2v(prompt_text: str, has_keyframe_image: bool, style_target: str = '') -> str:
    txt = str(prompt_text or '')
    if not txt:
        return ''
    # Always strip nationality word 'Japanese' from video anime descriptors so MiniMax-H3 audio never drifts into Japanese speech
    txt = re.sub(r'(?i)\bJapanese\s+TV\s+anime\b', 'anime', txt)
    txt = re.sub(r'(?i)\bJapanese\s+cel-shaded\s+anime\b', 'cel-shaded anime', txt)
    if not has_keyframe_image:
        # Pure T2V (no keyframe image from EZ [04]): preserve full text style_target directive!
        return txt
    # I2I -> I2V pipeline: keyframe_image ALREADY embodies the rendered style from EZ [04].
    # Prevent flat-2D cel-shading directives OR photorealistic directives from fighting a stylized/semi-real keyframe across Windows 2..N.
    anchor = 'Faithfully preserving the exact visual rendering style, shading depth, lighting, and color palette of <Picture 1>.'
    st_low_06 = str(style_target or '').strip().lower()
    changed_style = False
    if _FLAT_2D_STYLE_DRIFT_PAT.search(txt):
        txt = _FLAT_2D_STYLE_DRIFT_PAT.sub(anchor, txt)
        changed_style = True
    if st_low_06 in ('semi-real', 'semi_real', 'anime', 'cartoonish', '2d', 'stylized', 'illustration'):
        photo_clash_pat = re.compile(
            r'(?i)\b(?:a\s+)?(?:hyper[-\s]?realistic|ultra[-\s]?realistic|photorealistic|photo[-\s]?realistic|raw\s+(?:candid\s+)?photograph(?:ic)?|live[-\s]?action\s+photo(?:graph)?)\b'
        )
        if photo_clash_pat.search(txt):
            txt = photo_clash_pat.sub('a stylized', txt)
            if anchor.lower() not in txt.lower():
                txt = f'{anchor} {txt}'.strip()
            changed_style = True
    if changed_style:
        # Collapse duplicate anchor sentences if replaced multiple times
        first_seen = False
        def _dedup_anchor(m):
            nonlocal first_seen
            if not first_seen:
                first_seen = True
                return m.group(0)
            return ''
        txt = re.sub(re.escape(anchor), _dedup_anchor, txt)
        txt = re.sub(r'\ba\s+a\s+stylized\b', 'a stylized', txt, flags=re.IGNORECASE)
        txt = re.sub(r'\.\s*(?:,\s*)+', '. ', txt)
        txt = re.sub(r',\s*,+', ', ', txt)
        txt = re.sub(r'\s{2,}', ' ', txt).strip()
    return txt


def _reconcile_video_negative_for_keyframe_i2v(neg_text: str, has_keyframe_image: bool, style_target: str = '') -> str:
    neg = str(neg_text or '').strip()
    if not neg or not has_keyframe_image:
        return neg
    st_low = str(style_target or '').strip().lower()
    if st_low in ('anime', 'cartoonish'):
        # In I2V mode, the keyframe may intentionally have 2.5D/anireal shading — do not let video negative prompt fight it
        neg = re.sub(r'(?i)\b(?:semi-realistic|2\.5d|glossy\s+3d\s+skin)\b\s*,?\s*', '', neg)
        neg = re.sub(r',\s*,+', ', ', neg).strip(' ,')
    return neg



def resolve_effective_window_horizon_seconds(
    temporal_window_horizon: str = '',
    video_arch: str = 'minimax_h3',
    video_width: int = 768,
    video_height: int = 512,
    duration_seconds: float = 20.0,
    timeline_prompt: str = '',
    subject_stance_posture: str = '',
    body_choreography_preset: str = '',
    camera_trajectory_arc: str = '',
    is_vocal_scene: bool = False,
    is_licensed: bool = True,
) -> float:
    mode_low = str(temporal_window_horizon or '').strip().lower()
    if mode_low.startswith(('5s', '5_sec', '5-sec')):
        return 5.0
    if mode_low.startswith(('10s', '10_sec', '10-sec')):
        return 10.0 if str(video_arch or '').lower() == 'minimax_h3' else 5.0
    if str(video_arch or '').lower() != 'minimax_h3':
        return 5.0
    dur_val = float(duration_seconds or 20.0)
    if dur_val <= 6.0:
        return max(5.0, dur_val)
    return 5.0


def _apply_3axis_window_directives_to_acts(acts: list, subject_stance_posture: str = '', body_choreography_preset: str = '', camera_trajectory_arc: str = '', motion_physics_mode: str = '', resolved_physics_mode: str = '', continuity_mode: str = '') -> list:
    if not isinstance(acts, list) or not acts:
        return acts
    st_low = str(subject_stance_posture or '').strip().lower()
    ch_low = str(body_choreography_preset or '').strip().lower()
    arc_low = str(camera_trajectory_arc or '').strip().lower()
    mp_low = str(motion_physics_mode or '').strip().lower()
    cont_low = str(continuity_mode or '').strip().lower()
    is_multi_cut_arc = (cont_low == 'hollywood_multi_scene_cuts')
    has_explicit_phys = bool(mp_low) and not mp_low.startswith('auto')
    if (not st_low or st_low.startswith('auto')) and (not ch_low or ch_low.startswith('auto')) and (not arc_low or arc_low.startswith(('follow_02', 'auto'))) and (not has_explicit_phys):
        return acts
    eff_phys_key = str(resolved_physics_mode or '').strip()
    if eff_phys_key not in KINEMATIC_MOTION_PROTOTYPES:
        eff_phys_key = resolve_effective_motion_physics_mode(motion_physics_mode)
    phys_pos_cue = str(KINEMATIC_MOTION_PROTOTYPES.get(eff_phys_key, {}).get('pos', '') or '').strip().rstrip('.')
    n_wins = len(acts)
    out = []
    for (idx, a_txt) in enumerate(acts):
        cur_act = str(a_txt or '')
        w_tags = []
        act_has_own_shot_cam = bool(
            re.search(
                r'(?i)\b(?:close[-\s]?up|extreme\s+close[-\s]?up|inside\s+the\s+cockpit|cockpit\s+interior|interior\s+of\s+the|holds?\s+steady|locked[-\s]?off|crane\s+shot|aerial|lifts?\s+off|ascends?\s+into|soars?\s+into|hover[-\s]?car|spacecraft|flying\s+car|starfighter)\b',
                cur_act,
            )
        )
        skip_global_track_for_act = (is_multi_cut_arc and idx >= 1) or act_has_own_shot_cam
        if arc_low.startswith('outro_track_to_follow') and not skip_global_track_for_act:
            is_low_to_high = 'low_to_high' in arc_low
            is_mid_to_low = 'mid_to_low' in arc_low
            is_low_to_low = 'low_to_low' in arc_low
            lead_pitch = 'low heroic angle' if (is_low_to_high or is_low_to_low) else 'steady eye-level mid-angle'
            outro_pitch = 'ascending from low to high aerial angle' if is_low_to_high else ('descending into a low-angle perspective' if is_mid_to_low else ('holding a low heroic perspective' if is_low_to_low else 'holding a balanced eye-level mid-angle'))
            if idx < max(1, n_wins - 1):
                w_tags.append(f'Smooth leading Steadicam ({lead_pitch}) gliding ahead of the forward-moving subject as the subject strides naturally forward in their direction of travel with zero backward walking')
            else:
                w_tags.append(f'Smooth 180-degree camera orbit transitioning into a dynamic rear follow-cam ({outro_pitch}) tracking behind the subject moving forward into the horizon')
        elif arc_low.startswith('backward_track_') and not skip_global_track_for_act:
            if 'low_to_high' in arc_low:
                bt_pitch = 'sweeping vertically from a low heroic angle up to an elevated high angle'
            elif 'mid_to_low' in arc_low:
                bt_pitch = 'descending smoothly from eye-level mid-angle down to a low heroic angle'
            elif 'low_to_mid' in arc_low:
                bt_pitch = 'rising smoothly from a low heroic angle up to steady eye-level mid-framing'
            elif 'high_to_low' in arc_low:
                bt_pitch = 'sweeping vertically from an elevated high angle down to a low heroic angle'
            else:
                bt_pitch = 'gliding steadily at constant eye-level mid-framing'
            w_tags.append(f'Smooth leading camera gliding ahead of the forward-moving subject while {bt_pitch}, keeping the subject moving naturally forward in their direction of travel with zero backward walking')
        elif arc_low.startswith('crane_ascent') and not skip_global_track_for_act:
            if idx == 0:
                w_tags.append('Street-level tracking camera establishing the subject')
            elif idx < n_wins - 1:
                w_tags.append('Ascending cinema crane camera rising smoothly above street level')
            else:
                w_tags.append('High-altitude aerial drone/crane perspective overlooking the expansive environment')
        if st_low.startswith('story_vehicle'):
            if idx == 0:
                w_tags.append('Act 1 initial environment setup transitioning smoothly from Frame 0 (<Picture 1>)')
            elif idx < n_wins - 1:
                w_tags.append('Act 2 mid-sequence spatial or vehicle transition')
            else:
                w_tags.append('Act 3 culminating motion or destination sequence')
        elif st_low.startswith('standing_upright'):
            cur_act = re.sub(r'(?i)\b(?:kneeling\s+low\s+on\s+(?:their|her|his|the)\s+knees|crouching\s+low|sitting\s+(?:down|on)|seated\s+comfortably|lying\s+(?:horizontally|flat)|reclining\s+back)\b', 'standing tall and upright in a grounded full-body stance', cur_act)
            if idx == 0:
                w_tags.append('Posture Transition: Starting from the initial posture of Frame 0 (<Picture 1>), the subject smoothly transitions into a balanced, grounded upright standing posture')
            else:
                w_tags.append('Posture Lock: Having transitioned into the target posture, the subject remains standing tall and upright in a grounded full-body stance')
        elif st_low.startswith('kneeling_crouching'):
            if idx == 0:
                w_tags.append('Posture Transition: Starting from the initial posture of Frame 0 (<Picture 1>), the subject smoothly lowers onto their knees into a grounded kneeling/crouching posture')
            else:
                cur_act = re.sub(r'(?i)\b(?:standing\s+in\s+a\s+wide(?:\s*,\s*grounded)?\s+combat\s+stance|standing\s+tall(?:\s+and\s+upright)?|stands?\s+tall(?:\s+and\s+upright)?|standing\s+upright|maintains?\s+(?:her|his|their)\s+grounded\s+stance|staying\s+upright(?:\s+in\s+(?:her|his|their)\s+grounded\s+raised-leg\s+stance)?)\b', 'kneeling low on their knees in a grounded crouching posture on the ground', cur_act)
                w_tags.append('Posture Lock: Having transitioned into the target posture, the subject remains kneeling low in a grounded crouching posture')
        elif st_low.startswith('sitting_'):
            if idx == 0:
                w_tags.append('Posture Transition: Starting from the initial posture of Frame 0 (<Picture 1>), the subject smoothly settles into a natural seated posture')
            else:
                cur_act = re.sub(r'(?i)\b(?:standing\s+tall(?:\s+and\s+upright)?|stands?\s+tall(?:\s+and\s+upright)?|standing\s+upright|standing\s+in\s+a\s+wide(?:\s*,\s*grounded)?\s+combat\s+stance|staying\s+upright|lying\s+flat\s+on\s+the\s+floor)\b', 'seated comfortably in a grounded sitting posture', cur_act)
                w_tags.append('Posture Lock: Having transitioned into the target posture, the subject remains seated comfortably with natural upper-body articulation')
        elif st_low.startswith('reclining_'):
            if idx == 0:
                w_tags.append('Posture Transition: Starting from the initial posture of Frame 0 (<Picture 1>), the subject smoothly leans back into a relaxed reclining posture')
            else:
                cur_act = re.sub(r'(?i)\b(?:standing\s+tall(?:\s+and\s+upright)?|stands?\s+tall(?:\s+and\s+upright)?|standing\s+upright|standing\s+in\s+a\s+wide(?:\s*,\s*grounded)?\s+combat\s+stance|staying\s+upright)\b', 'reclining comfortably in a relaxed lounging posture', cur_act)
                w_tags.append('Posture Lock: Having transitioned into the target posture, the subject remains in a relaxed reclining/lounging posture')
        elif st_low.startswith('lying_'):
            if idx == 0:
                w_tags.append('Posture Transition: Starting from the initial posture of Frame 0 (<Picture 1>), the subject smoothly lowers into a horizontal lying posture')
            else:
                cur_act = re.sub(r'(?i)\b(?:standing\s+tall(?:\s+and\s+upright)?|stands?\s+tall(?:\s+and\s+upright)?|standing\s+upright|standing\s+in\s+a\s+wide(?:\s*,\s*grounded)?\s+combat\s+stance|staying\s+upright|sitting\s+upright)\b', 'lying horizontally in a continuous supine/prone posture', cur_act)
                w_tags.append('Posture Lock: Having transitioned into the target posture, the subject remains lying horizontally with natural body weight')
        elif st_low.startswith(('standing_social', 'epic_battlefield')):
            if idx == 0:
                w_tags.append('Posture Transition: Starting from the initial posture of Frame 0 (<Picture 1>), the primary subject establishes a poised foreground stance amidst the surrounding cast')
            else:
                w_tags.append('Posture Lock: The primary subject maintains a poised foreground stance with coherent background ensemble continuity')
        elif st_low.startswith('nsfw_solo'):
            w_tags.append('Stance: Intimate solo or two-person adult staging preserving full anatomical continuity, natural skin contact, and prompted body positioning from Frame 0 (<Picture 1>)')
        elif st_low.startswith('nsfw_threesome'):
            w_tags.append('Stance: Multi-participant intimate group staging (3-5 participants) keeping distinct individual identities, clear spatial layering, and coherent anatomical interaction')
        elif st_low.startswith('nsfw_orgy'):
            w_tags.append('Stance: Ensemble adult harem/group staging (6+ participants) preserving foreground lead clarity alongside coherent multi-figure background arrangement')
        if ch_low.startswith('dance_sensual_club'):
            w_tags.append('Choreography: Sensual club dance with fluid body-rolls, rhythmic hip-sway, and expressive torso articulation')
        elif ch_low.startswith('dance_music_video'):
            w_tags.append('Choreography: Beat-synchronized music-video dance groove with rhythmic shoulder, arm, and hip motion')
        elif ch_low.startswith('catwalk_runway'):
            w_tags.append('Choreography: Confident forward catwalk stride toward the camera with rhythmic hip counterbalance and poised posture')
        elif ch_low.startswith('running_action'):
            w_tags.append('Choreography: High-energy athletic forward sprint with driving arm-pump mechanics and grounded stride momentum')
        elif ch_low.startswith('combat_guard'):
            w_tags.append('Choreography: Balanced martial combat guard, crisp defensive parries, agile footwork pivots, and reactive close-quarters counters')
        elif ch_low.startswith('combat_heavy'):
            w_tags.append('Choreography: High-momentum heavy weapon swings and committed multi-strike combinations with grounded kinetic follow-through')
        elif ch_low.startswith('social_toast'):
            w_tags.append('Choreography: Natural conversational gestures, raising a glass or utensil, expressive upper-body articulation, and relaxed social interaction')
        elif ch_low.startswith('story_multi_act'):
            if idx == 0:
                w_tags.append('Choreography: Act 1 opening narrative action departing smoothly from the initial state of Frame 0 (<Picture 1>)')
            elif idx < n_wins - 1:
                w_tags.append('Choreography: Act 2 progressive narrative escalation advancing the prompted physical action cleanly')
            else:
                w_tags.append('Choreography: Act 3 culminating narrative resolution completing the prompted physical trajectory')
        elif ch_low.startswith('nsfw_sensual_solo'):
            w_tags.append('Choreography: Unhurried sensual solo body articulation, smooth posture shifts, expressive tactile motion, and natural anatomical continuity')
        elif ch_low.startswith('nsfw_rhythmic_intimate'):
            w_tags.append('Choreography: Continuous rhythmic intimate motion, synchronized coupled or solo pelvic and torso kinematics, and uninterrupted anatomical contact')
        if has_explicit_phys and phys_pos_cue:
            w_tags.append(f'Kinematics: {phys_pos_cue}')
        if w_tags:
            prefix = ' | '.join(w_tags)
            if '[Shot 1]\n' in cur_act:
                cur_act = cur_act.replace('[Shot 1]\n', f'[Shot 1]\n[{prefix}] ', 1)
            else:
                cur_act = f'[{prefix}] {cur_act}'.strip()
        out.append(cur_act)
    return out

KINEMATIC_MOTION_PROTOTYPES = {
    'natural_organic': {
        'pos': 'Fluid natural biological biomechanics, realistic physical weight and momentum, smooth organic joint articulation, natural micro-breathing, grounded center of gravity without temporal jitter.',
        'anti': 'jerky unnatural movement, robotic twitching, floating weightless limbs, temporal flickering, morphing body mass, chaotic frame-to-frame distortion.',
        'alpha': 0.22,
        'token_prefix_len': 14,
    },
    'expressive_vocal_mocap': {
        'pos': 'Expressive on-camera musical performance, phoneme-accurate jaw and lip articulation, dynamic facial micro-expressions, beat-synchronized shoulder and torso groove locked to the rhythm.',
        'anti': 'static frozen mouth, ventriloquist dummy jaw, out-of-sync lip movement, stiff lifeless posture, closed mouth during vocals.',
        'alpha': 0.26,
        'token_prefix_len': 16,
    },
    'stylized_2d_sakuga': {
        'pos': 'Dynamic 2D keyframe animation kinematics, crisp expressive pose-to-pose sakuga timing, snappy anime mouth and eye articulation, clean cel-animated motion arcs.',
        'anti': 'uncanny 3d motion interpolation, floaty soap-opera effect, blurry in-between frames, muddy 3d cg movement.',
        'alpha': 0.25,
        'token_prefix_len': 14,
    },
    'hyper_kinetic_unnatural': {
        'pos': 'Hyper-kinetic explosive physical motion, intense high-velocity impact dynamics, visceral creature and combat momentum, extreme dynamic range of motion.',
        'anti': 'static pose, sluggish slow movement, stiff motionless figure, frozen frame.',
        'alpha': 0.28,
        'token_prefix_len': 14,
    },
}


def resolve_effective_motion_physics_mode(motion_physics_mode: str, style_target: str = '', is_vocal_perf: bool = False) -> str:
    m_low = str(motion_physics_mode or '').strip().lower()
    s_low = str(style_target or '').strip().lower()
    if m_low.startswith('stylized_2d'):
        return 'stylized_2d_sakuga'
    if m_low.startswith('hyper_kinetic'):
        return 'hyper_kinetic_unnatural'
    if m_low.startswith('expressive_vocal'):
        return 'expressive_vocal_mocap'
    if s_low in ('anime', 'cartoonish'):
        return 'stylized_2d_sakuga'
    if is_vocal_perf:
        return 'expressive_vocal_mocap'
    if m_low.startswith('natural_organic'):
        return 'natural_organic'
    return 'natural_organic'


_DIRECTOR_EROTIC_REGEX = re.compile(
    r'(?i)\b(?:nude|nudity|naked|topless|bottomless|unclothed|undressed|undress(?:es|ing)?|pussy|vagina|labia|vulva|clit(?:oris)?|penis|dick|cock|erection|phallus|testicles?|anus|anal|genitals?|genitalia|sex|sexual|erotic|nsfw|intercourse|penetration|blowjob|fellatio|cunnilingus|handjob|masturbat(?:e|es|ing|ion)|thrust(?:s|ing)?|cowgirl|doggy(?:\s*style)?|missionary|orgasm|cum(?:ming)?|semen|sperm|milky\s+liquid|spread\s+legs|naken|nakna|samlag|älskog|knulla(?:r)?|kuk|fitta|bröstvårt\w*|orgie|trekant|avklädd(?:a)?|klär\s+av|tar\s+av\s+sig|onani|onanerar|suger|slickar|runkar|stönar)\b'
)


def _resolve_content_rating_tier(content_rating_mode: str, timeline_prompt: str = '', subject_stance_posture: str = '', body_choreography_preset: str = '') -> str:
    m_low = str(content_rating_mode or '').strip().lower()
    if m_low.startswith('sfw'):
        return 'sfw'
    if 'explicit' in m_low or 'erotic' in m_low or m_low.startswith('nsfw'):
        return 'nsfw_explicit'
    st_low = str(subject_stance_posture or '').strip().lower()
    ch_low = str(body_choreography_preset or '').strip().lower()
    if st_low.startswith('nsfw_') or ch_low.startswith('nsfw_'):
        return 'nsfw_explicit'
    if m_low.startswith('uncensored'):
        return 'uncensored_action'
    return 'uncensored_action'


_DIRECTOR_HUMAN_REGEX = re.compile(
    r'(?i)\b(?:woman|women|man|men|girl|boy|person|people|lady|gentleman|human|humanoid|cyborg|android|elf|elven|orc|half[-\s]?orc|dwarf|goblin|tiefling|vampire|princess|prince|queen|king|priestess|heroine|warrior|knight|bartender|anchor|singer|vocalist|dancer|lover|couple|she|her|he|him|kvinna|kvinnor|manlig|män|tjej|flicka|kille|pojke|människ\w*)\b'
)
_DIRECTOR_AVIAN_REGEX = re.compile(
    r'(?i)\b(?:bird|birds|sparrow|robin|finch|swallow|hummingbird|eagle|hawk|falcon|owl|crow|raven|magpie|parrot|macaw|cockatoo|swan|duck|goose|seagull|pigeon|dove|peacock|penguin|phoenix|griffin|fågel|fåglar|sparv|örn|hök|falk|uggla|kråka|korp|skata|papegoja|svan|anka|mås|duva)\b'
)
_DIRECTOR_ANIMAL_REGEX = re.compile(
    r'(?i)\b(?:mouse|mice|rat|rats|rodent|hamster|gerbil|squirrel|chipmunk|beaver|rabbit|bunny|hare|hedgehog|ferret|otter|badger|weasel|stoat|cat|cats|kitten|feline|lion|tiger|panther|leopard|cheetah|jaguar|lynx|cougar|dog|dogs|puppy|hound|canine|wolf|wolves|fox|foxes|coyote|bear|bears|panda|koala|horse|stallion|mare|foal|pony|deer|stag|doe|fawn|moose|elk|reindeer|caribou|elephant|rhino|rhinoceros|hippo|giraffe|zebra|bison|buffalo|cow|bull|goat|sheep|ram|pig|boar|hog|monkey|chimp|ape|gorilla|orangutan|lemur|sloth|bat|whale|dolphin|orca|seal|walrus|shark|fish|salmon|koi|goldfish|octopus|squid|jellyfish|crab|lobster|shrimp|turtle|tortoise|frog|toad|salamander|axolotl|snake|serpent|cobra|viper|python|lizard|gecko|iguana|chameleon|crocodile|alligator|dinosaur|raptor|t-rex|trex|dragon|wyvern|hydra|kaiju|butterfly|moth|bee|bumblebee|wasp|beetle|ladybug|ant|spider|tarantula|scorpion|mantis|dragonfly|snail|mus|möss|råtta|råttor|gnagare|ekorre|bäver|kanin|hare|igelkott|utter|grävling|katt|katter|kattunge|lejon|tiger|panter|lodjur|hund|hundar|valp|varg|vargar|räv|björn|häst|hjort|rådjur|älg|ren|elefant|nosörning|flodhäst|giraff|apa|gorilla|val|delfin|säl|haj|fisk|bläckfisk|krabba|sköldpadda|groda|padda|orm|ödla|krokodil|dinosaurie|drake|fjäril|bi|humla|geting|skalbagge|myra|spindel|snigel)\b'
)
_DIRECTOR_VEHICLE_REGEX = re.compile(
    r'(?i)\b(?:sports\s+car|race\s+car|vehicle|automobile|sedan|suv|truck|pickup|motorcycle|motorbike|spaceship|starship|spacecraft|fighter\s+jet|airliner|aircraft|helicopter|drone|mecha|submarine|battleship|sailboat|yacht|locomotive|train|sportbil|racerbil|svävare|lastbil|motorcykel|rymdskepp|flygplan|stridsflygplan|helikopter|drönare|ubåt|segelbåt|lokomotiv|tåg)\b'
)
_DIRECTOR_METAMORPH_REGEX = re.compile(
    r'(?i)\b(?:transform(?:s|ing|ed)?\s+into|morph(?:s|ing|ed)?\s+into|turn(?:s|ing|ed)?\s+into|shapeshift\w*|metamorphos\w*|transmut(?:e|es|ing|ed)\s+into|förvandlas\s+till|förvandlar\s+sig\s+till|blir\s+till\s+en)\b'
)


def _build_director_preset_and_species_authority(
    timeline_prompt: str = '',
    user_scene_input: str = '',
    subject_stance_posture: str = '',
    body_choreography_preset: str = '',
    camera_trajectory_arc: str = '',
    motion_physics_mode: str = '',
    resolved_physics_mode: str = '',
    allow_camera_movement: bool = False,
    has_keyframe_ref: bool = False,
    existing_negative: str = '',
) -> dict:
    u_txt = str(user_scene_input or '').strip()
    t_txt = str(timeline_prompt or '').strip()
    scan_u = u_txt if u_txt else t_txt
    scan_all = f'{u_txt} {t_txt}'.strip()
    allows_meta = bool(_DIRECTOR_METAMORPH_REGEX.search(scan_u))
    u_has_human = bool(_DIRECTOR_HUMAN_REGEX.search(scan_u)) or bool(re.search(r'(?i)\b\d{1,2}-year-old\b', u_txt))
    u_av = _DIRECTOR_AVIAN_REGEX.search(scan_u)
    u_an = _DIRECTOR_ANIMAL_REGEX.search(scan_u)
    u_vh = _DIRECTOR_VEHICLE_REGEX.search(scan_u)
    t_has_human = bool(_DIRECTOR_HUMAN_REGEX.search(t_txt))
    av_m = u_av or (_DIRECTOR_AVIAN_REGEX.search(t_txt) if not u_has_human else None)
    an_m = u_an or (_DIRECTOR_ANIMAL_REGEX.search(t_txt) if not u_has_human else None)
    vh_m = u_vh or (_DIRECTOR_VEHICLE_REGEX.search(t_txt) if not u_has_human else None)
    has_avian_prompted = bool(av_m) or bool(re.search(r'(?i)\b(?:wings?|winged|feathers?|feathered|beak|talons?|vingar|fjädrar|näbb)\b', scan_u))
    is_animal = bool(av_m or an_m) and (not u_has_human) and (bool(u_av or u_an) or not t_has_human)
    is_vehicle = (not is_animal) and bool(vh_m) and (not u_has_human) and (bool(u_vh) or not t_has_human)
    is_non_human = bool(is_animal or is_vehicle)
    matched_sp = av_m.group(0).lower() if av_m else (an_m.group(0).lower() if an_m else (vh_m.group(0).lower() if vh_m else ''))
    neg_parts = []
    if is_animal:
        surf_sp = 'natural plumage and feathers' if bool(av_m) else 'natural coat, fur, or skin texture'
        species_lock_phrase = (
            f'exact {matched_sp} species anatomy, {surf_sp}, head morphology, and authentic biological proportions'
            if matched_sp else
            f'exact animal species morphology, {surf_sp}, and authentic biological proportions'
        )
        def _get_ext_neg_06(section: str, key: str) -> str:
            try:
                from .engine_ez_02_cinematrix_qwenvl_timeline import get_negative_prompt_entry
                return get_negative_prompt_entry(section, key)
            except Exception:
                try:
                    from engine_ez_02_cinematrix_qwenvl_timeline import get_negative_prompt_entry
                    return get_negative_prompt_entry(section, key)
                except Exception:
                    return ''

        if not allows_meta:
            if bool(av_m) or has_avian_prompted:
                v_sp = _get_ext_neg_06('DIRECTOR_OVERRIDES', 'species_animal_avian')
                if v_sp:
                    neg_parts.append(v_sp)
            else:
                v_sp = _get_ext_neg_06('DIRECTOR_OVERRIDES', 'species_animal_general')
                if v_sp:
                    neg_parts.append(v_sp)
    elif is_vehicle:
        def _get_ext_neg_06(section: str, key: str) -> str:
            try:
                from .engine_ez_02_cinematrix_qwenvl_timeline import get_negative_prompt_entry
                return get_negative_prompt_entry(section, key)
            except Exception:
                try:
                    from engine_ez_02_cinematrix_qwenvl_timeline import get_negative_prompt_entry
                    return get_negative_prompt_entry(section, key)
                except Exception:
                    return ''

        species_lock_phrase = f'exact {matched_sp or "object"} mechanical geometry, chassis proportions, and physical surface materials'
        if not allows_meta:
            v_sp = _get_ext_neg_06('DIRECTOR_OVERRIDES', 'species_vehicle')
            if v_sp:
                neg_parts.append(v_sp)
    else:
        def _get_ext_neg_06(section: str, key: str) -> str:
            try:
                from .engine_ez_02_cinematrix_qwenvl_timeline import get_negative_prompt_entry
                return get_negative_prompt_entry(section, key)
            except Exception:
                try:
                    from engine_ez_02_cinematrix_qwenvl_timeline import get_negative_prompt_entry
                    return get_negative_prompt_entry(section, key)
                except Exception:
                    return ''

        species_lock_phrase = ''
        if has_keyframe_ref and not allows_meta and not has_avian_prompted:
            v_sp = _get_ext_neg_06('DIRECTOR_OVERRIDES', 'species_mutation')
            if v_sp:
                neg_parts.append(v_sp)
    def _push_ext_neg_06(section: str, key: str) -> None:
        val = _get_ext_neg_06(section, key)
        if val:
            neg_parts.append(val)
    st_low = str(subject_stance_posture or '').strip().lower()
    ch_low = str(body_choreography_preset or '').strip().lower()
    arc_low = str(camera_trajectory_arc or '').strip().lower()
    mp_low = str(motion_physics_mode or '').strip().lower()
    st_pat = ''
    st_repl = ''
    if st_low.startswith('standing_upright'):
        _push_ext_neg_06('DIRECTOR_OVERRIDES', 'stance_standing_upright')
        st_pat = r'(?i)\b(?:kneeling\s+low\s+on\s+(?:their|her|his|the)\s+knees|crouching\s+low|sitting\s+(?:down|on)|seated\s+comfortably|lying\s+(?:horizontally|flat)|reclining\s+back)\b'
        st_repl = 'standing tall and upright in a grounded full-body stance'
    elif st_low.startswith('sitting_'):
        _push_ext_neg_06('DIRECTOR_OVERRIDES', 'stance_sitting')
        st_pat = r'(?i)\b(?:standing\s+tall(?:\s+and\s+upright)?|stands?\s+tall(?:\s+and\s+upright)?|standing\s+upright|standing\s+in\s+a\s+wide(?:\s*,\s*grounded)?\s+combat\s+stance|staying\s+upright|lying\s+flat\s+on\s+the\s+floor)\b'
        st_repl = 'seated comfortably in a grounded sitting posture'
    elif st_low.startswith('reclining_'):
        _push_ext_neg_06('DIRECTOR_OVERRIDES', 'stance_reclining')
        st_pat = r'(?i)\b(?:standing\s+tall(?:\s+and\s+upright)?|stands?\s+tall(?:\s+and\s+upright)?|standing\s+upright|standing\s+in\s+a\s+wide(?:\s*,\s*grounded)?\s+combat\s+stance|staying\s+upright)\b'
        st_repl = 'reclining comfortably in a relaxed lounging posture'
    elif st_low.startswith('lying_'):
        _push_ext_neg_06('DIRECTOR_OVERRIDES', 'stance_lying')
        st_pat = r'(?i)\b(?:standing\s+tall(?:\s+and\s+upright)?|stands?\s+tall(?:\s+and\s+upright)?|standing\s+upright|standing\s+in\s+a\s+wide(?:\s*,\s*grounded)?\s+combat\s+stance|staying\s+upright|sitting\s+upright)\b'
        st_repl = 'lying horizontally in a continuous supine/prone posture'
    elif st_low.startswith('kneeling_crouching'):
        _push_ext_neg_06('DIRECTOR_OVERRIDES', 'stance_kneeling_crouching')
        st_pat = r'(?i)\b(?:standing\s+in\s+a\s+wide(?:\s*,\s*grounded)?\s+combat\s+stance(?:\s+with\s+one\s+leg\s+raised)?|standing\s+tall(?:\s+and\s+upright)?|stands?\s+tall(?:\s+and\s+upright)?|standing\s+upright|maintains?\s+(?:her|his|their)\s+grounded\s+stance|staying\s+upright(?:\s+in\s+frame)?)\b'
        st_repl = 'kneeling low on their knees in a grounded crouching posture on the ground'
    elif st_low.startswith('nsfw_solo'):
        _push_ext_neg_06('DIRECTOR_OVERRIDES', 'stance_nsfw_solo')
    elif st_low.startswith(('nsfw_threesome', 'nsfw_orgy')):
        _push_ext_neg_06('DIRECTOR_OVERRIDES', 'stance_nsfw_group')
    if ch_low.startswith(('dance_sensual_club', 'dance_music_video')):
        _push_ext_neg_06('DIRECTOR_OVERRIDES', 'choreo_dance')
    elif ch_low.startswith('catwalk_runway'):
        _push_ext_neg_06('DIRECTOR_OVERRIDES', 'choreo_catwalk')
    elif ch_low.startswith('running_action'):
        _push_ext_neg_06('DIRECTOR_OVERRIDES', 'choreo_running')
    elif ch_low.startswith(('combat_guard', 'combat_heavy')):
        _push_ext_neg_06('DIRECTOR_OVERRIDES', 'choreo_combat')
    elif ch_low.startswith('social_toast'):
        _push_ext_neg_06('DIRECTOR_OVERRIDES', 'choreo_social_toast')
    elif ch_low.startswith('nsfw_sensual_solo'):
        _push_ext_neg_06('DIRECTOR_OVERRIDES', 'choreo_nsfw_solo')
    elif ch_low.startswith('nsfw_rhythmic_intimate'):
        _push_ext_neg_06('DIRECTOR_OVERRIDES', 'choreo_nsfw_intimate')
    if arc_low.startswith(('outro_track_to_follow', 'backward_track_', 'crane_ascent')):
        _push_ext_neg_06('AUDIO_AND_CAMERA_GUARDS', 'camera_moving_lock')
    elif not allow_camera_movement:
        _push_ext_neg_06('AUDIO_AND_CAMERA_GUARDS', 'camera_static_lock')
    if mp_low and not mp_low.startswith('auto'):
        eff_p = str(resolved_physics_mode or '').strip()
        if eff_p not in KINEMATIC_MOTION_PROTOTYPES:
            eff_p = resolve_effective_motion_physics_mode(motion_physics_mode)
        anti_p = str(KINEMATIC_MOTION_PROTOTYPES.get(eff_p, {}).get('anti', '') or '').strip().rstrip('.')
        if anti_p:
            neg_parts.append(anti_p)
    eyewear_pos_pat = r'(?i)\b(?:glasses|eyeglasses|sunglasses|spectacles|eyewear|goggles|monocle|pince-nez|cat-eye|horn-rimmed|wire-framed|red-framed|black-framed|gold-framed|glasögon|solglasögon|bågar)\b'
    has_eyewear_pos = bool(re.search(eyewear_pos_pat, scan_all))
    has_asian_pos = bool(re.search(r'(?i)\b(?:asian|east\s+asian|japanese|korean|chinese|vietnamese|thai|filipina|taiwanese|k-pop|j-pop|hanfu|kimono|asiatisk|japansk|koreansk|kinesisk)\b', scan_all))
    has_tattoo_pos = bool(re.search(r'(?i)\b(?:tattoos?|tattooed|inked\s+arms?|floral\s+tattoo|tatuering(?:ar)?)\b', scan_all))
    if not is_non_human:
        _push_ext_neg_06('DIRECTOR_OVERRIDES', 'human_hands_pelvis')
        if not has_asian_pos:
            _push_ext_neg_06('DIRECTOR_OVERRIDES', 'human_ethnicity_outfit')
        if has_eyewear_pos:
            _push_ext_neg_06('ANATOMY_AND_SUBJECT_GUARDS', 'missing_glasses')
        if has_tattoo_pos:
            _push_ext_neg_06('ANATOMY_AND_SUBJECT_GUARDS', 'tattoo_lock')
    base_neg = str(existing_negative or '').strip()
    base_low = base_neg.lower()
    fresh_injections = [np_item for np_item in neg_parts if np_item[:26].lower() not in base_low]
    merged_neg = (', '.join(fresh_injections) + (f', {base_neg}' if base_neg else '')) if fresh_injections else base_neg
    if merged_neg and has_eyewear_pos:
        merged_neg = re.sub(r'(?i)(?<!missing\s)(?<!disappearing\s)(?<!vanishing\s)(?<!lost\s)\b(?:eyeglasses|sunglasses|spectacles|reading\s+glasses|glasses)\b\s*,?\s*', '', merged_neg)
        merged_neg = re.sub(r',\s*,+', ', ', merged_neg)
        merged_neg = re.sub(r'\(\s*,\s*', '(', merged_neg)
        merged_neg = re.sub(r',\s*:\s*', ':', merged_neg).strip(' ,')
    return {
        'merged_negative': merged_neg,
        'neg_injections': fresh_injections,
        'is_non_human': is_non_human,
        'is_animal': is_animal,
        'is_avian': bool(av_m),
        'matched_species': matched_sp,
        'species_lock_phrase': species_lock_phrase,
        'stance_conflict_pat': st_pat,
        'stance_conflict_repl': st_repl,
    }


def _deconflict_vocal_negative_prompt(neg_text: str, is_vocal_active: bool = False, inject_vocal_antifreeze: bool = True) -> str:
    s = str(neg_text or '').strip()
    if not is_vocal_active:
        return s
    try:
        from .engine_ez_02_cinematrix_qwenvl_timeline import get_negative_prompt_entry
        vocal_anti_lead = get_negative_prompt_entry('AUDIO_AND_CAMERA_GUARDS', 'vocal_antifreeze')
    except Exception:
        try:
            from engine_ez_02_cinematrix_qwenvl_timeline import get_negative_prompt_entry
            vocal_anti_lead = get_negative_prompt_entry('AUDIO_AND_CAMERA_GUARDS', 'vocal_antifreeze')
        except Exception:
            vocal_anti_lead = ''
    if s:
        s = re.sub(r'(?i)closed\s+mouth\s+during\s*:', 'closed mouth during vocals:', s)
        s = re.sub(
            r'(?i)\(\s*static\s+frozen\s+mouth,\s*ventriloquist\s+dummy\s+jaw,\s*out-of-sync\s+lip\s+movement,\s*stiff\s+lifeless\s+posture,\s*closed\s+mouth\s+during(?:\s+vocals)?\s*:\s*1\.70\s*\)\s*,?\s*',
            '',
            s,
        )
        s = re.sub(r'(?i)closed\s+mouth\s+during\s+vocals', '__EZ_CLOSED_MOUTH_VOCALS__', s)
        s = re.sub(
            r'(?i)\b(?:open\s+mouth\s+singing|open\s+mouth(?!\s+breathing)|spoken\s+voiceover\s+narration|lead\s+vocals|song\s+lyrics|musical\s+ballad|singing|vocals|lyrics|choir|ballad|opera|chanting)\b\s*,?\s*',
            '',
            s,
        )
        s = s.replace('__EZ_CLOSED_MOUTH_VOCALS__', 'closed mouth during vocals')
        s = re.sub(r',\s*,+', ', ', s)
        s = re.sub(r'\(\s*,\s*', '(', s)
        s = re.sub(r',\s*:\s*', ':', s).strip(' ,')
    if inject_vocal_antifreeze and vocal_anti_lead and 'closed mouth during vocals' not in s.lower():
        s = f'{vocal_anti_lead}, {s}' if s else vocal_anti_lead
    return s


_SILENT_WINDOW_ANTI_BABBLE_NEG_LEAD = (
    'talking, speaking, whispering, murmuring, gibberish speech, babbling, voiceover narration, '
    'unprompted vocals, lip movement, moving mouth, open mouth speaking, singing'
)


def _build_silent_window_negative_prompt(neg_text: str) -> str:
    s = str(neg_text or '').strip()
    s = re.sub(
        r'(?i)\b(?:static\s+frozen\s+mouth|closed\s+mouth\s+during\s+vocals|unmoving\s+lips|ventriloquist\s+stillness|frozen\s+jaw)\b\s*,?\s*',
        '',
        s,
    )
    s = re.sub(r',\s*,+', ', ', s)
    s = re.sub(r'\(\s*,\s*', '(', s)
    s = re.sub(r',\s*:\s*', ':', s).strip(' ,')
    if 'gibberish speech' not in s.lower():
        s = f'{_SILENT_WINDOW_ANTI_BABBLE_NEG_LEAD}, {s}' if s else _SILENT_WINDOW_ANTI_BABBLE_NEG_LEAD
    return s


def _compute_window_vocal_flags(
    act_prompts: list,
    is_vocal_scene: bool = False,
    audio_soundtrack_mode: str = '',
    has_continuous_external_vocals: bool = False,
) -> list:
    acts = list(act_prompts or [])
    n_w = max(1, len(acts))
    if not is_vocal_scene:
        return [False] * n_w
    aud_low = str(audio_soundtrack_mode or '').strip().lower()
    if has_continuous_external_vocals or aud_low.startswith(('singing', 'music_video', 'vocal_song')):
        return [True] * n_w
    singing_pat = re.compile(
        r'(?i)\b(?:sings?\s+(?:the\s+|a\s+|into\s+|expressively)|singing\s+(?:the\s+|lead\s+|expressively|into)|lead\s+vocals|music\s+video|phoneme-accurate\s+singing)\b'
    )
    dialogue_pat = re.compile(r'(?is)<d>\s*(?:\[[^\]]+\]\s*)?[^<]{1,}?</d>')
    flags = []
    for a in acts:
        a_str = str(a or '')
        body_part = a_str.split('\n\n[', 1)[0]
        is_voc_w = bool(dialogue_pat.search(body_part) or singing_pat.search(body_part))
        flags.append(is_voc_w)
    if not any(flags):
        for idx_f, a in enumerate(acts):
            body_part = str(a or '').split('\n\n[', 1)[0]
            if re.search(r'["“”«»][^"“”«»\n]{2,}["“”«»]', body_part):
                flags[idx_f] = True
    return flags



_DIRECTOR_LOWERED_POSTURE_PAT = re.compile(
    r'(?i)\b(?:'
    r'sits?\s+down|seated\s+(?:on|near|upon)|lies?\s+down|lays?\s+down|lying\s+(?:down|horizontally|flat|back|on\s+(?:her|his|their)\s+(?:back|side|stomach))|'
    r'kneels?(?:\s+down|\s+low)?|drops?\s+(?:down\s+)?(?:to|onto)\s+(?:her\s+|his\s+|their\s+|the\s+)?(?:knees|hands\s+and\s+knees|all\s+fours)|'
    r'(?:onto|on)\s+(?:her\s+|his\s+|their\s+)?(?:hands\s+and\s+knees|all\s+fours)|crouches?(?:\s+down|\s+low)?|squats?(?:\s+down|\s+low)?|'
    r'reclines?(?:\s+back)?|lowers?\s+(?:her|his|their|the)\s+(?:body|hips|torso|knees|hands)\s+(?:to|toward|onto)|'
    r'sätter\s+sig|lägger\s+sig|går\s+ner\s+på\s+(?:knä|alla\s+fyra)|på\s+alla\s+fyra|hukar\s+sig|lutar\s+sig\s+bakåt'
    r')\b'
)
_DIRECTOR_UPRIGHT_RECOVERY_PAT = re.compile(
    r'(?i)\b(?:stands?\s+(?:back\s+)?up|rises?\s+(?:back\s+)?(?:up|to\s+(?:her|his|their)\s+feet)|gets?\s+(?:back\s+)?up\s+to\s+stand|reser\s+sig(?:\s+upp)?|ställer\s+sig\s+upp)\b'
)
_DIRECTOR_STANDING_FOOT_REVERSION_PAT = re.compile(
    r'(?i)\b(?:'
    r'shifts?\s+(?:her\s+|his\s+|their\s+)?weight\s+(?:smoothly\s+|gently\s+|naturally\s+|slowly\s+|subtly\s+)?(?:to|onto|between|from)\s+(?:her\s+|his\s+|their\s+|the\s+)?(?:left\s+|right\s+|one\s+|other\s+)?foot(?:\s+to\s+(?:her\s+|his\s+|their\s+|the\s+)?(?:left\s+|right\s+|other\s+)?foot)?|'
    r'(?:remains?|stays?)\s+standing(?:\s+tall|\s+upright|\s+in\s+place)?|'
    r'stands?\s+tall(?:\s+and\s+upright)?|'
    r'with\s+(?:both\s+)?feet\s+planted(?:\s+firmly)?(?:\s+standing)?'
    r')\b'
)


def _normalize_nested_subject_tags_06(text_in: str) -> str:
    s = str(text_in or '')
    if not s or '<' not in s:
        return s
    for _ in range(4):
        prev = s
        s = re.sub(
            r'(?i)<+\s*<\s*(main[_\s-]*)?subject\s*(\d+)\s*>(?:\s*\d+)*\s*>+',
            lambda m: f"<Main_Subject {m.group(2)}>" if m.group(1) else f"<Subject {m.group(2)}>",
            s,
        )
        s = re.sub(
            r'(?i)<+\s*(main[_\s-]*)?subject\s*(\d+)\s*>(?:\s*\d+\s*>+)+',
            lambda m: f"<Main_Subject {m.group(2)}>" if m.group(1) else f"<Subject {m.group(2)}>",
            s,
        )
        s = re.sub(r'(?i)<+\s*(?:the\s+)?protagonist\s*(\d+)\s*>+', r'<Subject \1>', s)
        s = re.sub(r'(?i)<{2,}\s*((?:Main[_\s-]*)?Subject|Character|Char|Karakt(?:ä|a)r)\s*(\d+)\s*>{2,}', r'<\1 \2>', s)
        if s == prev:
            break
    return s


def _scrub_unrequested_genital_hallucinations(text_in: str, user_scene_input: str = '') -> str:
    s = str(text_in or '')
    u_low = str(user_scene_input or '').lower()
    if _DIRECTOR_EROTIC_REGEX.search(u_low) or any(k in u_low for k in ('nip slip', 'nipple', 'panties', 'crotchless')):
        return s.strip()
    s = re.sub(
        r'(?i)\bthat\s+(?:partially\s+|barely\s+)?(?:occludes|covers|hides|conceals|exposes|reveals)\s+(?:her|his|their)\s+[^.,;]*',
        'resting naturally in place',
        s,
    )
    s = re.sub(
        r'(?i)\b(?:briefly\s+|partially\s+|fully\s+)?(?:exposing|revealing|showing|baring)\s+(?:her|his|their)\s+(?:bare\s+|wet\s+|glistening\s+|shaven\s+|anatomical\s+)?(?:vulva|vagina|labia|pussy|clit(?:oris)?|genitals?|genitalia|groin|pelvis|anus|penis|cock|dick)\b',
        'maintaining modest wardrobe coverage',
        s,
    )
    s = re.sub(
        r'(?i)\b(?:vulva|vagina|labia(?:\s+majora|\s+minora)?|pussy|clit(?:oris)?|penis|cock|dick|erection|testicles?|anus|anal|genitals?|genitalia|bottomless|crotchless|intercourse|penetration|orgasm|climax|cum|semen|sperm|milky\s+liquid)\b',
        'modest attire',
        s,
    )
    return re.sub(r'(?:modest attire[\s,]*){2,}', 'modest attire ', s).strip()


def _scrub_sfx_vocal_triggers(text_in: str, user_scene_input: str = '') -> str:
    s = str(text_in or '')
    u_low = str(user_scene_input or '').lower()
    if any(k in u_low for k in ('sing', 'sings', 'singing', 'lyrics', 'choir', 'chant', 'sjunger', 'sång')):
        return s
    s = re.sub(
        r'(?i)\b(?:singing\s+(?:aloud|the\s+lead\s+vocals|the\s+lyrics|expressively)|belting\s+out\s+lyrics|choir\s+singing|lip[-\s]?syncing\s+(?:to\s+)?(?:the\s+)?lyrics)\b',
        'expressing natural physical emotion',
        s,
    )
    return s


def _scrub_director_vlm_refusal_and_crowd(
    text_in: str,
    user_scene_input: str = '',
    has_posture_or_garment_trans: bool = False,
    use_framing_follow: bool = False,
    allow_crowd: bool = False,
    is_indoor: bool = True,
) -> str:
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
    if not bool(re.search(r'(?i)\b(?:hands?\s+(?:toward|near|over|covering)\s+(?:her\s+|his\s+|their\s+)?chest|recoils?|recoiling|unseen\s+stimulus|täcker\s+bröstet|ryggar\s+tillbaka)\b', u_low)):
        s = re.sub(
            r'(?i)(?:(?:<Subject\s*1>|the\s+primary\s+protagonist\s*\(?<Main_Subject\s*1>\)?|she|he)\s+)?(?:abruptly\s+|suddenly\s+)?raises?\s+both\s+hands\s+toward\s+(?:her\s+|his\s+|their\s+)?chest[^.!?]*[.!?]?\s*',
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
    if not allow_crowd:
        repl_amb = 'subtle studio room acoustics' if is_indoor else 'natural ambient air'
        s = re.sub(
            r'(?i)\b(?:ambient\s+crowd(?:\s+noise|\s+murmur|\s+chatter|\s+ambience)?|distant\s+crowd(?:\s+noise|\s+murmur|\s+cheering)?|crowd\s+(?:noise|murmur|chatter|cheering|applause|roar|ambience)|audience\s+(?:murmur|applause|cheering|noise|chatter|reaction)|cheering\s+(?:crowd|audience|spectators)|live\s+audience(?:\s+noise|\s+applause)?)\b',
            repl_amb,
            s,
        )
    s = re.sub(r',\s*,+', ', ', s)
    s = re.sub(r'\s+([.,;!?])', r'\1', s)
    return re.sub(r'\s{2,}', ' ', s).strip(' ,;:-')


def project_video_kinematic_conditioning(
    video_clip,
    positive_cond,
    negative_cond,
    resolved_physics_mode: str = 'natural_organic',
    is_nsfw: bool = True,
    video_arch: str = 'minimax_h3',
    motion_physics_mode: str = None,
    motion_strength: float = 0.65,
):
    if not isinstance(positive_cond, list) or len(positive_cond) == 0:
        return (positive_cond, negative_cond)
    try:
        import torch.nn.functional as F
        eff_mode = str(motion_physics_mode or resolved_physics_mode or 'natural_organic').strip()
        if eff_mode not in KINEMATIC_MOTION_PROTOTYPES:
            eff_mode = resolve_effective_motion_physics_mode(eff_mode)
        proto = KINEMATIC_MOTION_PROTOTYPES.get(eff_mode, KINEMATIC_MOTION_PROTOTYPES['natural_organic'])
        alpha = float(proto.get('alpha', 0.22)) * max(0.15, min(1.35, float(motion_strength or 0.65) / 0.65))
        prefix_len = max(4, int(proto.get('token_prefix_len', 14)))
        t0 = positive_cond[0][0] if isinstance(positive_cond[0], (list, tuple)) and len(positive_cond[0]) >= 1 else None
        if not isinstance(t0, torch.Tensor) or t0.ndim != 3 or int(t0.shape[1]) < 2 or video_clip is None:
            return (positive_cond, negative_cond)
        real_clip = getattr(video_clip, '_real', video_clip)
        cache_dict = getattr(real_clip, '_ez_kinematic_proto_cache', None)
        if not isinstance(cache_dict, dict):
            cache_dict = {}
            try:
                setattr(real_clip, '_ez_kinematic_proto_cache', cache_dict)
            except Exception:
                pass
        dim_d = int(t0.shape[-1])
        ckey = (eff_mode, dim_d)
        dir_vec = cache_dict.get(ckey)
        if not isinstance(dir_vec, torch.Tensor):
            pos_tok = real_clip.tokenize(str(proto['pos']))
            anti_tok = real_clip.tokenize(str(proto['anti']))
            pos_enc = real_clip.encode_from_tokens_scheduled(pos_tok)
            anti_enc = real_clip.encode_from_tokens_scheduled(anti_tok)
            p_t = pos_enc[0][0].detach().cpu().float() if isinstance(pos_enc, list) and len(pos_enc) > 0 and isinstance(pos_enc[0][0], torch.Tensor) else None
            a_t = anti_enc[0][0].detach().cpu().float() if isinstance(anti_enc, list) and len(anti_enc) > 0 and isinstance(anti_enc[0][0], torch.Tensor) else None
            if isinstance(p_t, torch.Tensor) and isinstance(a_t, torch.Tensor) and p_t.shape[-1] == dim_d and a_t.shape[-1] == dim_d:
                raw_diff = p_t.mean(dim=1, keepdim=True) - a_t.mean(dim=1, keepdim=True)
                dir_vec = F.normalize(raw_diff, p=2.0, dim=-1).detach().cpu()
                cache_dict[ckey] = dir_vec
        if not isinstance(dir_vec, torch.Tensor):
            return (positive_cond, negative_cond)
        is_h3_proj = (str(video_arch or '').lower() == 'minimax_h3')
        out_pos = []
        for item in positive_cond:
            if isinstance(item, (list, tuple)) and len(item) >= 2 and isinstance(item[0], torch.Tensor) and item[0].ndim == 3 and int(item[0].shape[-1]) == dim_d:
                ct = item[0].clone()
                seq_len = int(ct.shape[1])
                plen = min(seq_len, prefix_len)
                if is_h3_proj:
                    t_start = max(1, seq_len - plen) if seq_len > (plen + 8) else max(1, seq_len // 2)
                    sub = ct[:, t_start:, :].float()
                    orig_norm = torch.norm(sub, p=2.0, dim=-1, keepdim=True).clamp(min=1e-05)
                    dv = dir_vec.to(device=sub.device, dtype=torch.float32)
                    shifted = F.normalize(sub + dv * (orig_norm * alpha * 0.12), p=2.0, dim=-1) * orig_norm
                    ct[:, t_start:, :] = shifted.to(dtype=ct.dtype)
                else:
                    sub = ct[:, :plen, :].float()
                    orig_norm = torch.norm(sub, p=2.0, dim=-1, keepdim=True).clamp(min=1e-05)
                    dv = dir_vec.to(device=sub.device, dtype=torch.float32)
                    shifted = F.normalize(sub + dv * (orig_norm * alpha * 0.18), p=2.0, dim=-1) * orig_norm
                    ct[:, :plen, :] = shifted.to(dtype=ct.dtype)
                out_pos.append([ct, item[1]])
            else:
                out_pos.append(item)
        return (out_pos, negative_cond)
    except Exception:
        return (positive_cond, negative_cond)


def _synthesize_start_mid_end_keyframes(
    start_kf: torch.Tensor,
    reference_motion_video: torch.Tensor = None,
    anatomical_zones: dict = None,
    target_w: int = 768,
    target_h: int = 512,
    mid_kf_opt: torch.Tensor = None,
    end_kf_opt: torch.Tensor = None,
    allow_camera_movement: bool = False,
) -> list:
    if not isinstance(start_kf, torch.Tensor) or start_kf.ndim != 4 or float(start_kf.detach().abs().max().item()) <= 1e-04:
        return []
    import torch.nn.functional as F
    w = max(64, int(target_w))
    h = max(64, int(target_h))

    def _align_to_start(cand_t: torch.Tensor, blend_w: float = 0.25) -> torch.Tensor:
        nchw = cand_t[-1:, :, :, :3].detach().cpu().float().movedim(-1, 1)
        if int(nchw.shape[2]) != h or int(nchw.shape[3]) != w:
            nchw = comfy.utils.common_upscale(nchw, w, h, 'lanczos', 'center')
        bhwc = torch.clamp(nchw.movedim(1, -1).contiguous(), 0.0, 1.0)
        s_mean = s0.mean(dim=(1, 2), keepdim=True)
        s_std = torch.clamp(s0.std(dim=(1, 2), keepdim=True), min=1e-04)
        c_mean = bhwc.mean(dim=(1, 2), keepdim=True)
        c_std = torch.clamp(bhwc.std(dim=(1, 2), keepdim=True), min=1e-04)
        relit = torch.clamp((bhwc - c_mean) * (s_std / c_std) + s_mean, 0.0, 1.0)
        return torch.clamp(torch.lerp(s0, relit, max(0.05, min(0.85, float(blend_w)))), 0.0, 1.0)

    s0_nchw = start_kf[-1:, :, :, :3].detach().cpu().float().movedim(-1, 1)
    if int(s0_nchw.shape[2]) != h or int(s0_nchw.shape[3]) != w:
        s0_nchw = comfy.utils.common_upscale(s0_nchw, w, h, 'lanczos', 'center')
    s0 = torch.clamp(s0_nchw.movedim(1, -1).contiguous(), 0.0, 1.0)

    if isinstance(mid_kf_opt, torch.Tensor) and mid_kf_opt.ndim == 4 and float(mid_kf_opt.detach().abs().max().item()) > 1e-04:
        mid_kf = _align_to_start(mid_kf_opt, blend_w=0.65)
    elif isinstance(reference_motion_video, torch.Tensor) and reference_motion_video.ndim == 4 and int(reference_motion_video.shape[0]) >= 3:
        mid_idx = int(reference_motion_video.shape[0]) // 2
        mid_kf = _align_to_start(reference_motion_video[mid_idx:mid_idx + 1], blend_w=0.28)
    elif not allow_camera_movement:
        mid_kf = s0.clone()
    else:
        rig = anatomical_zones.get('skeletal_rig', {}) if isinstance(anatomical_zones, dict) and isinstance(anatomical_zones.get('skeletal_rig'), dict) else {}
        t_box = rig.get('torso_box_norm', (0.24, 0.18, 0.68, 0.82))
        yy = torch.linspace(-1.0, 1.0, steps=h, dtype=torch.float32).view(1, h, 1, 1).expand(1, h, w, 1)
        xx = torch.linspace(-1.0, 1.0, steps=w, dtype=torch.float32).view(1, 1, w, 1).expand(1, h, w, 1)
        cy = (float(t_box[0]) + float(t_box[2])) - 1.0
        cx = (float(t_box[1]) + float(t_box[3])) - 1.0
        ry = max(0.18, float(t_box[2]) - float(t_box[0]))
        rx = max(0.18, float(t_box[3]) - float(t_box[1]))
        torso_bell = torch.exp(-(((yy - cy) / ry) ** 2 + ((xx - cx) / rx) ** 2))
        dy = -0.0085 * torso_bell
        dx = 0.0045 * torso_bell * (xx - cx)
        grid = torch.cat([xx + dx, yy + dy], dim=-1)
        warped_nchw = F.grid_sample(s0.movedim(-1, 1), grid, mode='bilinear', padding_mode='border', align_corners=True)
        mid_kf = torch.clamp(warped_nchw.movedim(1, -1).contiguous(), 0.0, 1.0)

    if isinstance(end_kf_opt, torch.Tensor) and end_kf_opt.ndim == 4 and float(end_kf_opt.detach().abs().max().item()) > 1e-04:
        end_kf = _align_to_start(end_kf_opt, blend_w=0.65)
    elif isinstance(reference_motion_video, torch.Tensor) and reference_motion_video.ndim == 4 and int(reference_motion_video.shape[0]) >= 3:
        end_kf = _align_to_start(reference_motion_video[-1:], blend_w=0.22)
    elif not allow_camera_movement:
        end_kf = s0.clone()
    else:
        end_kf = torch.clamp(torch.lerp(s0, mid_kf, 0.25), 0.0, 1.0)

    return [s0, mid_kf, end_kf]


def _resolve_window_fl2va_start_mid_end(anchors: list, seg_idx: int, total_wins: int, handoff_img: torch.Tensor = None) -> tuple:
    valid_a = [a for a in (anchors or []) if isinstance(a, torch.Tensor) and a.ndim == 4]
    if not valid_a:
        return (handoff_img, handoff_img, None)
    s_kf = valid_a[0]
    m_kf = valid_a[1] if len(valid_a) >= 2 else s_kf
    e_kf = valid_a[2] if len(valid_a) >= 3 else s_kf
    start_out = handoff_img if isinstance(handoff_img, torch.Tensor) and handoff_img.ndim == 4 else s_kf
    n_wins = max(1, int(total_wins))
    idx = max(0, min(n_wins - 1, int(seg_idx)))
    if n_wins == 1:
        return (start_out, m_kf, e_kf)
    if n_wins == 2:
        if idx == 0:
            return (start_out, torch.lerp(s_kf, m_kf, 0.5), m_kf)
        return (start_out, torch.lerp(m_kf, e_kf, 0.5), e_kf)
    if idx == 0:
        return (start_out, torch.lerp(s_kf, m_kf, 0.5), m_kf)
    if idx < n_wins - 1:
        end_mid = torch.lerp(m_kf, e_kf, 0.60)
        return (start_out, m_kf, end_mid)
    return (start_out, torch.lerp(m_kf, e_kf, 0.80), e_kf)


def _encode_video_vae_temporal_chunks(video_vae, vae_in_v: torch.Tensor, tile_sz: int = 512, chunk_frames: int = 49, overlap_frames: int = 5) -> torch.Tensor:
    n_f = int(vae_in_v.shape[0])
    c_len = max(9, ((int(chunk_frames) - 1) // 4) * 4 + 1)
    ov_f = max(5, ((int(overlap_frames) - 1) // 4) * 4 + 1)
    if ov_f >= c_len:
        ov_f = 5
    def _enc_single(seg_bhwc: torch.Tensor) -> torch.Tensor:
        try:
            e_t = video_vae.encode(seg_bhwc).detach().cpu().float()
        except Exception:
            e_t = video_vae.encode_tiled(seg_bhwc, tile_x=int(tile_sz), tile_y=int(tile_sz)).detach().cpu().float()
        if e_t.ndim == 4:
            e_t = e_t.unsqueeze(0).movedim(1, 2)
        return e_t
    if n_f <= c_len + 16:
        return _enc_single(vae_in_v)
    step_f = max(4, c_len - ov_f)
    lat_chunks = []
    pos = 0
    while pos < n_f:
        end_p = min(n_f, pos + c_len)
        seg = vae_in_v[pos:end_p]
        if int(seg.shape[0]) < 5 and pos > 0:
            break
        enc_seg = _enc_single(seg)
        if enc_seg.ndim != 5 or int(enc_seg.shape[2]) < 1:
            break
        if lat_chunks:
            drop_t = min(max(1, (ov_f - 1) // 4), max(0, int(enc_seg.shape[2]) - 1))
            enc_seg = enc_seg[:, :, drop_t:, :, :]
        if int(enc_seg.shape[2]) > 0:
            lat_chunks.append(enc_seg)
        if end_p >= n_f:
            break
        pos += step_f
        try:
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except Exception:
            pass
    if not lat_chunks:
        return _enc_single(vae_in_v[:min(n_f, c_len)])
    return torch.cat(lat_chunks, dim=2).contiguous()


def _extract_latent_motion_capture_deltas(reference_motion_video: torch.Tensor, video_vae, target_w: int, target_h: int, target_latent_t: int, tile_sz: int = 512, target_first_frame: torch.Tensor = None, slot5_focus_mode: str = ''):
    if not isinstance(reference_motion_video, torch.Tensor) or reference_motion_video.ndim != 4 or reference_motion_video.shape[0] < 2 or video_vae is None or int(target_latent_t) < 2:
        return None
    try:
        import torch.nn.functional as F
        from .engine_ez_04_cinematrix_krea2_sampler import _gaussian_blur_2d, compute_downscaled_latent_anatomy_zones
        s5_mode_low = str(slot5_focus_mode or '').strip().lower()
        if 'first_video_frame_only' in s5_mode_low:
            return None
        src_n_f = int(reference_motion_video.shape[0])
        max_in_frames = min(src_n_f, max(9, min(2401, (int(target_latent_t) - 1) * 4 + 1)))
        if src_n_f > max_in_frames:
            sub_idx = torch.linspace(0, src_n_f - 1, steps=max_in_frames).long()
            sel_v = reference_motion_video.index_select(0, sub_idx)[:, :, :, :3].detach().cpu().float()
        else:
            sel_v = reference_motion_video[:, :, :, :3].detach().cpu().float()
        nchw_v = sel_v.movedim(-1, 1)
        vh_src, vw_src = int(nchw_v.shape[2]), int(nchw_v.shape[3])
        tw_dst, th_dst = max(64, int(target_w)), max(64, int(target_h))
        src_ar = float(vw_src) / max(1.0, float(vh_src))
        dst_ar = float(tw_dst) / max(1.0, float(th_dst))
        valid_lat_mask = None
        if abs(math.log(max(0.05, src_ar) / max(0.05, dst_ar))) <= 0.06:
            resized_chunks = []
            for r0 in range(0, int(nchw_v.shape[0]), 64):
                resized_chunks.append(comfy.utils.common_upscale(nchw_v[r0:r0 + 64], tw_dst, th_dst, 'bilinear', 'center').movedim(1, -1))
            resized_v = torch.cat(resized_chunks, dim=0).contiguous()
        else:
            fit_scale = min(float(tw_dst) / max(1.0, float(vw_src)), float(th_dst) / max(1.0, float(vh_src)))
            fit_w = max(16, min(tw_dst, int(round(float(vw_src) * fit_scale))))
            fit_h = max(16, min(th_dst, int(round(float(vh_src) * fit_scale))))
            pad_top = max(0, (th_dst - fit_h) // 2)
            pad_bot = max(0, th_dst - fit_h - pad_top)
            pad_left = max(0, (tw_dst - fit_w) // 2)
            pad_right = max(0, tw_dst - fit_w - pad_left)
            resized_chunks = []
            for r0 in range(0, int(nchw_v.shape[0]), 64):
                fitted_nchw = F.interpolate(nchw_v[r0:r0 + 64], size=(fit_h, fit_w), mode='bilinear', align_corners=False)
                padded_nchw = F.pad(fitted_nchw, (pad_left, pad_right, pad_top, pad_bot), mode='replicate')
                resized_chunks.append(torch.clamp(padded_nchw.movedim(1, -1), 0.0, 1.0))
            resized_v = torch.cat(resized_chunks, dim=0).contiguous()
            px_valid = torch.zeros((1, 1, th_dst, tw_dst), dtype=torch.float32)
            px_valid[:, :, pad_top:pad_top + fit_h, pad_left:pad_left + fit_w] = 1.0
            valid_lat_mask = px_valid
        px_diff_chunks = []
        n_res = int(resized_v.shape[0])
        for d0 in range(0, max(1, n_res - 1), 64):
            d1 = min(n_res - 1, d0 + 64)
            px_diff_chunks.append((resized_v[d0 + 1:d1 + 1] - resized_v[d0:d1]).abs().mean(dim=-1, keepdim=True).permute(0, 3, 1, 2))
        px_diff = torch.cat(px_diff_chunks, dim=0) if px_diff_chunks else torch.zeros((1, 1, th_dst, tw_dst), dtype=torch.float32)
        vae_in_v = resized_v
        if isinstance(target_first_frame, torch.Tensor) and target_first_frame.ndim == 4:
            t_ref = target_first_frame[:1, :, :, :3].detach().cpu().float()
            t_mean = t_ref.mean(dim=(1, 2), keepdim=True)
            t_std = torch.clamp(t_ref.std(dim=(1, 2), keepdim=True), min=0.04)
            vae_chunks = []
            for v0 in range(0, n_res, 64):
                rv_c = resized_v[v0:v0 + 64]
                luma_v = 0.299 * rv_c[..., 0:1] + 0.587 * rv_c[..., 1:2] + 0.114 * rv_c[..., 2:3]
                l_mean = luma_v.mean(dim=(1, 2), keepdim=True)
                l_std = torch.clamp(luma_v.std(dim=(1, 2), keepdim=True), min=0.04)
                vae_chunks.append(torch.clamp((luma_v - l_mean) * (t_std / l_std) + t_mean, 0.0, 1.0))
            vae_in_v = torch.cat(vae_chunks, dim=0)
        enc_v = _encode_video_vae_temporal_chunks(video_vae, vae_in_v, tile_sz=tile_sz, chunk_frames=49, overlap_frames=5)
        if enc_v.ndim != 5 or enc_v.shape[2] < 2:
            return None
        if int(enc_v.shape[2]) != int(target_latent_t):
            enc_v = F.interpolate(enc_v, size=(int(target_latent_t), int(enc_v.shape[3]), int(enc_v.shape[4])), mode='trilinear', align_corners=False)
        (b_sz, c_ch, t_len, lh, lw) = enc_v.shape
        px_saliency = F.interpolate(px_diff.unsqueeze(0).permute(0, 2, 1, 3, 4), size=(t_len - 1, lh, lw), mode='trilinear', align_corners=False)
        lat_valid_2d = None
        if isinstance(valid_lat_mask, torch.Tensor):
            lat_valid_2d = F.interpolate(valid_lat_mask, size=(lh, lw), mode='bilinear', align_corners=False)
            px_saliency = px_saliency * lat_valid_2d.view(1, 1, 1, lh, lw)
        s_p90 = float(torch.quantile(px_saliency.flatten()[::max(1, px_saliency.numel() // 65536)], 0.90).item()) if px_saliency.numel() > 16 else 0.1
        s_floor = 0.12 * max(1e-04, s_p90)
        motion_gate = torch.clamp((px_saliency - s_floor) / max(1e-04, 0.88 * s_p90), 0.0, 1.0)
        ref_zones = compute_downscaled_latent_anatomy_zones(resized_v[:1], lh, lw)
        if isinstance(lat_valid_2d, torch.Tensor) and isinstance(ref_zones, dict):
            for zk in ('face', 'mouth', 'anat_core'):
                if isinstance(ref_zones.get(zk), torch.Tensor) and ref_zones[zk].shape[-2:] == (lh, lw):
                    ref_zones[zk] = ref_zones[zk] * lat_valid_2d.view_as(ref_zones[zk])
        is_vocal_s5 = 'facial_and_vocal' in s5_mode_low
        is_action_only_s5 = s5_mode_low.startswith('action_only_choreography_override')
        is_full_body_s5 = 'full_body_choreography' in s5_mode_low
        if is_vocal_s5 and isinstance(ref_zones.get('face'), torch.Tensor):
            face_z = ref_zones['face'].view(1, 1, 1, lh, lw)
            mouth_z = ref_zones['mouth'].view(1, 1, 1, lh, lw) if isinstance(ref_zones.get('mouth'), torch.Tensor) else face_z
            head_gate = torch.clamp(face_z * 1.35 + mouth_z * 1.55, 0.0, 1.0)
            fg_gate = torch.clamp((head_gate - 0.06) / 0.94, 0.0, 1.0)
        elif (is_action_only_s5 or is_full_body_s5) and isinstance(ref_zones.get('anat_core'), torch.Tensor):
            ref_core = ref_zones['anat_core'].view(1, 1, 1, lh, lw)
            base_fg = torch.clamp((ref_core - 0.05) / 0.95, 0.0, 1.0)
            fg_gate = torch.clamp(torch.maximum(base_fg, motion_gate * 0.85), 0.0, 1.0)
        elif isinstance(ref_zones.get('anat_core'), torch.Tensor):
            ref_core = ref_zones['anat_core'].view(1, 1, 1, lh, lw)
            fg_gate = torch.clamp((ref_core - 0.08) / 0.92, 0.0, 1.0)
        else:
            fg_gate = (motion_gate > 0.05).to(dtype=motion_gate.dtype)
        if float(fg_gate.max().item()) <= 1e-04:
            fg_gate = (motion_gate > 0.05).to(dtype=motion_gate.dtype)
        motion_gate = torch.clamp(motion_gate * fg_gate, 0.0, 1.0)
        flat_2d = enc_v.permute(0, 2, 1, 3, 4).reshape(b_sz * t_len, c_ch, lh, lw)
        if is_vocal_s5:
            blur_sigma = 1.15
        elif is_action_only_s5:
            blur_sigma = 1.60
        elif is_full_body_s5:
            blur_sigma = 1.75
        else:
            blur_sigma = 2.35
        blur_chunks = []
        for b0 in range(0, int(flat_2d.shape[0]), 64):
            blur_chunks.append(_gaussian_blur_2d(flat_2d[b0:b0 + 64], blur_sigma))
        blurred_2d = torch.cat(blur_chunks, dim=0)
        low_2d = blurred_2d.reshape(b_sz, t_len, c_ch, lh, lw).permute(0, 2, 1, 3, 4)
        raw_deltas = (low_2d[:, :, 1:, :, :] - low_2d[:, :, :-1, :, :]) * motion_gate
        if (not is_full_body_s5) and isinstance(target_first_frame, torch.Tensor) and isinstance(ref_zones.get('anat_core'), torch.Tensor):
            tgt_zones = compute_downscaled_latent_anatomy_zones(target_first_frame[:1], lh, lw)
            if isinstance(tgt_zones.get('anat_core'), torch.Tensor):
                gy = torch.linspace(0.0, 1.0, steps=lh).view(1, 1, lh, 1)
                gx = torch.linspace(0.0, 1.0, steps=lw).view(1, 1, 1, lw)
                rc = ref_zones['face'] if (is_vocal_s5 and isinstance(ref_zones.get('face'), torch.Tensor)) else ref_zones['anat_core']
                tc = tgt_zones['face'] if (is_vocal_s5 and isinstance(tgt_zones.get('face'), torch.Tensor)) else tgt_zones['anat_core']
                if float(rc.sum().item()) > 1e-03 and float(tc.sum().item()) > 1e-03:
                    ry = float((rc * gy).sum().item() / rc.sum().item())
                    rx = float((rc * gx).sum().item() / rc.sum().item())
                    ty = float((tc * gy).sum().item() / tc.sum().item())
                    tx = float((tc * gx).sum().item() / tc.sum().item())
                    shift_y = max(-(lh - 1), min(lh - 1, int(round((ty - ry) * lh))))
                    shift_x = max(-(lw - 1), min(lw - 1, int(round((tx - rx) * lw))))
                    if abs(shift_y) >= 1 or abs(shift_x) >= 1:
                        shifted = torch.zeros_like(raw_deltas)
                        shifted_fg = torch.zeros_like(fg_gate)
                        sy0 = max(0, -shift_y)
                        sy1 = lh - max(0, shift_y)
                        dy0 = max(0, shift_y)
                        dy1 = dy0 + (sy1 - sy0)
                        sx0 = max(0, -shift_x)
                        sx1 = lw - max(0, shift_x)
                        dx0 = max(0, shift_x)
                        dx1 = dx0 + (sx1 - sx0)
                        if sy1 > sy0 and sx1 > sx0:
                            shifted[:, :, :, dy0:dy1, dx0:dx1] = raw_deltas[:, :, :, sy0:sy1, sx0:sx1]
                            shifted_fg[:, :, :, dy0:dy1, dx0:dx1] = fg_gate[:, :, :, sy0:sy1, sx0:sx1]
                        raw_deltas = shifted
                        fg_gate = shifted_fg
        if not is_vocal_s5 and int(c_ch) >= 8:
            ch_shared = raw_deltas.mean(dim=1, keepdim=True)
            if is_action_only_s5 or is_full_body_s5:
                raw_deltas = (raw_deltas * 0.55 + ch_shared * 0.45) * fg_gate
            else:
                raw_deltas = (raw_deltas * 0.42 + ch_shared * 0.58) * fg_gate
        fg_bin = (fg_gate > 1e-04).to(dtype=raw_deltas.dtype)
        fg_denom = torch.clamp(fg_bin.sum(dim=(-2, -1), keepdim=True), min=1.0)
        raw_mean_fg = (raw_deltas * fg_bin).sum(dim=(-2, -1), keepdim=True) / fg_denom
        raw_deltas = (raw_deltas - raw_mean_fg) * fg_gate
        fg_tok_count = torch.clamp(fg_bin.sum(dim=(-3, -2, -1), keepdim=True) * float(max(1, int(raw_deltas.shape[2]))), min=1.0)
        fg_var = ((raw_deltas ** 2) * fg_bin).sum(dim=(-3, -2, -1), keepdim=True) / fg_tok_count
        d_std = torch.clamp(torch.sqrt(torch.clamp(fg_var, min=1e-08)), min=1e-04)
        norm_deltas = torch.tanh(raw_deltas / (2.2 * d_std)) * (1.20 * d_std) * fg_gate
        norm_mean_fg = (norm_deltas * fg_bin).sum(dim=(-2, -1), keepdim=True) / fg_denom
        norm_deltas = (norm_deltas - norm_mean_fg) * fg_gate
        return norm_deltas.detach().cpu()
    except Exception as mocap_err:
        print(f'[EZ-DIRECTOR-06] Reference motion video extraction notice: {mocap_err}')
        return None


def _ez_bandlimited_resample_audio(wave_bct: torch.Tensor, sr_in: int, sr_out: int) -> torch.Tensor:
    sr_src = max(1000, int(sr_in or 32000))
    sr_dst = max(1000, int(sr_out or 32000))
    n_in = int(wave_bct.shape[-1])
    if sr_src == sr_dst or n_in <= 16:
        return wave_bct.contiguous()
    tgt_len = max(64, int(round(float(n_in) * float(sr_dst) / float(sr_src))))
    try:
        import torchaudio.functional as TAF
        res = TAF.resample(wave_bct.float(), orig_freq=sr_src, new_freq=sr_dst, lowpass_filter_width=16)
        if int(res.shape[-1]) > tgt_len:
            res = res[..., :tgt_len]
        elif int(res.shape[-1]) < tgt_len:
            res = torch.nn.functional.pad(res, (0, tgt_len - int(res.shape[-1])))
        return res.contiguous()
    except Exception:
        pass
    try:
        spec = torch.fft.rfft(wave_bct.float(), dim=-1)
        n_bins_in = int(spec.shape[-1])
        n_bins_out = tgt_len // 2 + 1
        keep_bins = min(n_bins_in, n_bins_out)
        if sr_dst < sr_src and keep_bins > 8:
            taper_start = max(4, int(round(float(keep_bins) * 0.90)))
            taper_len = max(1, keep_bins - taper_start)
            ramp = 0.5 * (1.0 + torch.cos(torch.linspace(0.0, math.pi, taper_len, device=spec.device, dtype=torch.float32)))
            spec = spec.clone()
            spec[..., taper_start:keep_bins] = spec[..., taper_start:keep_bins] * ramp
        out_spec = torch.zeros((*spec.shape[:-1], n_bins_out), dtype=spec.dtype, device=spec.device)
        out_spec[..., :keep_bins] = spec[..., :keep_bins]
        scale = float(tgt_len) / float(n_in)
        return (torch.fft.irfft(out_spec, n=tgt_len, dim=-1) * scale).contiguous()
    except Exception:
        return torch.nn.functional.interpolate(wave_bct.float(), size=tgt_len, mode='linear', align_corners=False).contiguous()


def _ez_extract_vocal_conditioning_wave(wave_32k: torch.Tensor, sr_32k: int = 32000) -> torch.Tensor:
    import torch.nn.functional as F
    w = wave_32k.detach().cpu().float()
    if w.ndim == 2:
        w = w.unsqueeze(0)
    n_s = int(w.shape[-1])
    if n_s < 128:
        return w.contiguous()
    if int(w.shape[1]) >= 2:
        ch_l = w[:, 0:1, :]
        ch_r = w[:, 1:2, :]
        mid = 0.5 * (ch_l + ch_r)
        side = 0.5 * (ch_l - ch_r)
        side_rms = float(torch.sqrt(torch.mean(side ** 2) + 1e-12).item())
        mid_rms = float(torch.sqrt(torch.mean(mid ** 2) + 1e-12).item())
        has_stereo = (side_rms > 0.015 * max(1e-05, mid_rms))
    else:
        mid = w[:, 0:1, :]
        side = torch.zeros_like(mid)
        has_stereo = False
    spec_m = torch.fft.rfft(mid, dim=-1)
    freqs = torch.fft.rfftfreq(n_s, d=1.0 / float(max(8000, int(sr_32k or 32000))))
    if has_stereo:
        spec_s = torch.fft.rfft(side, dim=-1)
        m_pow = spec_m.real ** 2 + spec_m.imag ** 2
        s_pow = spec_s.real ** 2 + spec_s.imag ** 2
        center_mask = torch.clamp(m_pow / (m_pow + 1.35 * s_pow + 1e-12), 0.18, 1.0)
        spec_m = spec_m * center_mask
    hp_u = torch.clamp((freqs - 120.0) / 140.0, 0.0, 1.0)
    hp_gain = 0.12 + 0.88 * (0.5 - 0.5 * torch.cos(hp_u * math.pi))
    pres_lo = torch.clamp((freqs - 900.0) / 600.0, 0.0, 1.0)
    pres_hi = torch.clamp((5600.0 - freqs) / 1200.0, 0.0, 1.0)
    pres_bell = (0.5 - 0.5 * torch.cos(pres_lo * math.pi)) * (0.5 - 0.5 * torch.cos(pres_hi * math.pi))
    lp_u = torch.clamp((freqs - 7500.0) / 4000.0, 0.0, 1.0)
    lp_gain = 1.0 - 0.65 * (0.5 - 0.5 * torch.cos(lp_u * math.pi))
    eq_curve = hp_gain * (1.0 + 0.50 * pres_bell) * lp_gain
    vox_mono = torch.fft.irfft(spec_m * eq_curve.view(1, 1, -1), n=n_s, dim=-1)
    win_k = max(65, int(round(0.050 * float(max(8000, int(sr_32k or 32000))))) | 1)
    pad_k = win_k // 2
    env_rms = torch.sqrt(F.avg_pool1d(vox_mono ** 2, kernel_size=win_k, stride=1, padding=pad_k)[..., :n_s] + 1e-08)
    gate_w = torch.clamp((env_rms - 0.006) / 0.014, 0.0, 1.0)
    target_rms = 0.18
    raw_gain = torch.clamp(target_rms / (env_rms + 0.025), 0.65, 3.0)
    eff_gain = 1.0 + (raw_gain - 1.0) * gate_w
    vox_leveled = torch.tanh((vox_mono * eff_gain) * 1.10) * 0.92
    v_pk = float(vox_leveled.abs().max().item())
    if v_pk > 1e-05:
        vox_leveled = (vox_leveled / v_pk) * min(0.94, max(0.55, v_pk))
    if int(w.shape[1]) >= 2:
        return vox_leveled.repeat(1, 2, 1).contiguous()
    return vox_leveled.contiguous()


def _build_reference_video_audio_packet(reference_video_audio, duration_seconds: float=20.0, frame_rate: float=24.0, timeline_entry_sec: float=0.0) -> dict:
    if not isinstance(reference_video_audio, dict) or not isinstance(reference_video_audio.get('waveform'), torch.Tensor):
        return {'active': False}
    try:
        import torch.nn.functional as F
        raw_w = reference_video_audio['waveform'].detach().cpu().float()
        sr_in = max(8000, int(reference_video_audio.get('sample_rate', 32000) or 32000))
        eff_entry_aud = max(
            0.0,
            float(
                timeline_entry_sec
                if float(timeline_entry_sec or 0.0) > 0.0
                else (reference_video_audio.get('timeline_entry_sec', 0.0) or 0.0)
            ),
        )
        if raw_w.ndim == 1:
            raw_w = raw_w.unsqueeze(0).unsqueeze(0)
        elif raw_w.ndim == 2:
            raw_w = raw_w.unsqueeze(0)
        elif raw_w.ndim > 3:
            raw_w = raw_w.reshape(1, int(raw_w.shape[-2]), int(raw_w.shape[-1]))
        if int(raw_w.shape[1]) > 2 and int(raw_w.shape[-1]) <= 2:
            raw_w = raw_w.transpose(1, 2).contiguous()
        if int(raw_w.shape[1]) == 1:
            raw_w = raw_w.repeat(1, 2, 1)
        elif int(raw_w.shape[1]) > 2:
            raw_w = raw_w[:, :2, :]
        sr_32k = 32000
        if sr_in != sr_32k and int(raw_w.shape[-1]) > 16:
            wave_32k = _ez_bandlimited_resample_audio(raw_w, sr_in, sr_32k)
        else:
            wave_32k = raw_w
        peak = float(wave_32k.abs().max().item())
        if peak > 1e-05:
            wave_32k = (wave_32k / peak) * min(0.95, max(0.35, peak))
        dur_in_sec = float(wave_32k.shape[-1]) / float(sr_32k)
        eff_dur = max(1.0, float(duration_seconds or (eff_entry_aud + dur_in_sec) or 20.0))
        need_samples_32k = max(3200, int(round(eff_dur * float(sr_32k))))
        entry_samples_32k = min(max(0, need_samples_32k - 1), max(0, int(round(eff_entry_aud * float(sr_32k)))))
        if entry_samples_32k > 0 and int(wave_32k.shape[-1]) > 0:
            wave_32k = F.pad(wave_32k, (entry_samples_32k, 0)).contiguous()
        if int(wave_32k.shape[-1]) < need_samples_32k and int(wave_32k.shape[-1]) > 0:
            wave_32k = F.pad(wave_32k, (0, need_samples_32k - int(wave_32k.shape[-1]))).contiguous()
        elif int(wave_32k.shape[-1]) > need_samples_32k:
            wave_32k = wave_32k[:, :, :need_samples_32k].contiguous()
        dur_out_sec = float(wave_32k.shape[-1]) / float(sr_32k)
        eff_exit_aud = min(dur_out_sec, eff_entry_aud + dur_in_sec)
        vocal_cond_32k = _ez_extract_vocal_conditioning_wave(wave_32k, sr_32k=sr_32k)
        if entry_samples_32k > 0:
            vocal_cond_32k[:, :, :entry_samples_32k] = 0.0
        exit_samples_32k = min(int(vocal_cond_32k.shape[-1]), max(entry_samples_32k, int(round(eff_exit_aud * float(sr_32k)))))
        if exit_samples_32k < int(vocal_cond_32k.shape[-1]):
            vocal_cond_32k[:, :, exit_samples_32k:] = 0.0
        master_wav_str = ''
        try:
            import hashlib
            import wave
            from pathlib import Path
            import numpy as np
            import folder_paths
            sr_48k = 48000
            need_48k = max(4800, int(round(eff_dur * float(sr_48k))))
            entry_48k = min(max(0, need_48k - 1), max(0, int(round(eff_entry_aud * float(sr_48k)))))
            w_48k = _ez_bandlimited_resample_audio(raw_w, sr_in, sr_48k) if sr_in != sr_48k else raw_w
            pk48 = float(w_48k.abs().max().item())
            if pk48 > 1e-05:
                w_48k = (w_48k / pk48) * min(0.95, max(0.35, pk48))
            if entry_48k > 0 and int(w_48k.shape[-1]) > 0:
                w_48k = F.pad(w_48k, (entry_48k, 0))
            if int(w_48k.shape[-1]) < need_48k:
                w_48k = F.pad(w_48k, (0, need_48k - int(w_48k.shape[-1])))
            elif int(w_48k.shape[-1]) > need_48k:
                w_48k = w_48k[:, :, :need_48k]
            arr48 = w_48k[0, :2, :].detach().cpu().float().numpy().T
            if hasattr(arr48, 'shape') and len(arr48.shape) == 2 and arr48.shape[0] >= 16:
                pcm48 = np.clip(arr48 * 32767.0, -32768, 32767).astype(np.int16)
                t_dir = Path(folder_paths.get_temp_directory())
                t_dir.mkdir(parents=True, exist_ok=True)
                sig48 = hashlib.md5(f'{int(raw_w.shape[-1])}|{sr_in}|{eff_dur:.2f}|{eff_entry_aud:.2f}|{pk48:.5f}'.encode('utf-8')).hexdigest()[:10]
                m_wav_p = t_dir / f'ez_slot5_ref_master_{sig48}.wav'
                with wave.open(str(m_wav_p), 'wb') as wf:
                    wf.setnchannels(int(pcm48.shape[1]))
                    wf.setsampwidth(2)
                    wf.setframerate(sr_48k)
                    wf.writeframes(pcm48.tobytes())
                if m_wav_p.exists() and m_wav_p.stat().st_size > 1024:
                    master_wav_str = str(m_wav_p)
        except Exception:
            master_wav_str = ''
        tot_v_frames = max(9, int(round(eff_dur * max(8.0, float(frame_rate or 24.0)))))
        mono = vocal_cond_32k.mean(dim=1)
        win_hop = max(64, int(round(float(sr_32k) / max(8.0, float(frame_rate or 24.0)))))
        need_samples = tot_v_frames * win_hop
        if int(mono.shape[-1]) < need_samples:
            mono_pad = F.pad(mono, (0, need_samples - int(mono.shape[-1])))
        else:
            mono_pad = mono[:, :need_samples]
        frames_audio = mono_pad.view(tot_v_frames, win_hop)
        rms_jaw = torch.sqrt(torch.mean(frames_audio ** 2, dim=-1) + 1e-07)
        diff1 = torch.abs(frames_audio[:, 1:] - frames_audio[:, :-1])
        high_sib = torch.mean(diff1, dim=-1)
        smooth_a = F.avg_pool1d(frames_audio.unsqueeze(1), kernel_size=5, stride=1, padding=2).squeeze(1)
        mid_vowel = torch.sqrt(torch.mean((frames_audio - smooth_a * 0.5) ** 2, dim=-1) + 1e-07)
        onset_tr = F.pad(torch.clamp(rms_jaw[1:] - rms_jaw[:-1], min=0.0), (1, 0))
        vis_4d = torch.stack([rms_jaw, mid_vowel, high_sib, onset_tr], dim=0)
        for ch_i in range(4):
            c_max = float(vis_4d[ch_i].max().item())
            if c_max > 1e-05:
                vis_4d[ch_i] = torch.clamp(vis_4d[ch_i] / c_max, 0.0, 1.0)
        entry_f_idx = min(tot_v_frames, max(0, int(round(eff_entry_aud * max(8.0, float(frame_rate or 24.0))))))
        exit_f_idx = min(tot_v_frames, max(entry_f_idx, int(round(eff_exit_aud * max(8.0, float(frame_rate or 24.0))))))
        if entry_f_idx > 0:
            vis_4d[:, :entry_f_idx] = 0.0
        if exit_f_idx < tot_v_frames:
            vis_4d[:, exit_f_idx:] = 0.0
        return {
            'active': True,
            'is_reference_video_audio': True,
            'wants_lipsync': True,
            'lock_video_duration': False,
            'duration_sec': dur_out_sec,
            'clip_speech_duration_sec': dur_in_sec,
            'timeline_entry_sec': eff_entry_aud,
            'timeline_exit_sec': eff_exit_aud,
            'master_wav_path': master_wav_str,
            'sample_rate_32k': sr_32k,
            'waveform_32k': wave_32k.detach().cpu(),
            'vocal_cond_waveform_32k': vocal_cond_32k.detach().cpu(),
            'viseme_envelope_4d': vis_4d.detach().cpu(),
            'prompt_injection': '',
        }
    except Exception as ref_aud_err:
        print(f'[EZ-DIRECTOR-06] Reference video audio packet notice: {ref_aud_err}')
        return {'active': False}


def _analyze_pro_voice_and_scenecut_identity_routing(
    reference_motion_video,
    reference_video_audio,
    num_windows: int=1,
    duration_seconds: float=20.0,
    frame_rate: float=24.0,
    is_licensed: bool=True,
    has_second_person_ref: bool=False,
    allow_multi_speaker_cuts: bool=False,
) -> dict:
    """Freemium Open-Source v1.0: Multi-Character Voice-to-Identity Diarization is exclusive to EZ Cinematrix PRO v3.5."""
    n_wins = max(1, int(num_windows or 1))
    return {
        'active': False,
        'edition': 'FREEMIUM_v1.0',
        'tier': 'FREEMIUM_OPEN_SOURCE_V1_0',
        'has_speaker_switches': False,
        'windows': [],
        'window_speaker_ids': [0] * n_wins,
        'scenecut_window_indices': [],
        'speaker_tags': ['<Picture 1>'] * n_wins,
    }


def _parse_structured_continuity_parts(raw_text: str, is_ref2va: bool=False) -> list:
    parts_iter = list(re.finditer(r'(?im)^\s*(?:-{3,}\s*)?Continuity\s+part\s*#\s*(\d+)[^\n]*$', raw_text))
    if not parts_iter:
        return []
    parsed_acts = []
    for idx, m in enumerate(parts_iter):
        start_pos = m.end()
        end_pos = parts_iter[idx + 1].start() if idx + 1 < len(parts_iter) else len(raw_text)
        chunk = raw_text[start_pos:end_pos].strip()
        if not chunk:
            continue
        m_imd = re.search(r'(?is)integrated_multimodal_description\s*:\s*([\s\S]*?)(?=\boverall_soundscape\s*:|\bnon_diegetic_music\s*:|\Z)', chunk)
        m_os = re.search(r'(?is)overall_soundscape\s*:\s*([\s\S]*?)(?=\bnon_diegetic_music\s*:|\Z)', chunk)
        m_ndm = re.search(r'(?is)non_diegetic_music\s*:\s*([\s\S]*?)\Z', chunk)
        shot_desc = re.sub(r'\s+', ' ', m_imd.group(1) if m_imd else chunk).strip()
        shot_desc = re.sub(r'(?i)^\[\s*Shot\s*\d+\s*\]\s*', '', shot_desc).strip()
        if is_ref2va:
            shot_desc = re.sub(r'(?i)<\s*(?:main[_\s-]*subject|character|char|karakt(?:ä|a)r)\s*(\d+)\s*>', r'<Subject \1>', shot_desc)
        else:
            shot_desc = re.sub(r'(?i)\(\s*<\s*(?:main[_\s-]*subject|character|char|karakt(?:ä|a)r|subject)\s*\d+\s*>\s*\)', '', shot_desc)
            shot_desc = re.sub(r"(?i)<\s*(?:main[_\s-]*subject|character|char|karakt(?:ä|a)r|subject)\s*1\s*>\s*['’]s\b", "the primary character's", shot_desc)
            shot_desc = re.sub(r"(?i)<\s*(?:main[_\s-]*subject|character|char|karakt(?:ä|a)r|subject)\s*2\s*>\s*['’]s\b", "the second character's", shot_desc)
            shot_desc = re.sub(r'(?i)<\s*(?:main[_\s-]*subject|character|char|karakt(?:ä|a)r|subject)\s*1\s*>', 'the primary character', shot_desc)
            shot_desc = re.sub(r'(?i)<\s*(?:main[_\s-]*subject|character|char|karakt(?:ä|a)r|subject)\s*2\s*>', 'the second character', shot_desc)
            shot_desc = re.sub(r'(?i)<\s*(?:main[_\s-]*subject|character|char|karakt(?:ä|a)r|subject)\s*(\d+)\s*>', r'character \1', shot_desc)
        if idx == 0 and is_ref2va and '<picture 1>' not in shot_desc.lower():
            shot_desc = f'<Picture 1> (from [Shot 1]) is fully referenced. {shot_desc}'
        out_blocks = [f'[Shot 1]\n{shot_desc}']
        if m_os and m_os.group(1).strip():
            os_clean = re.sub(r'\s+', ' ', m_os.group(1)).strip()
            out_blocks.append(f'[Overall Soundscape]\n{os_clean}')
        if m_ndm and m_ndm.group(1).strip():
            ndm_clean = re.sub(r'\s+', ' ', m_ndm.group(1)).strip()
            out_blocks.append(f'[Non-Diegetic Music]\n{ndm_clean}')
        parsed_acts.append('\n\n'.join(out_blocks))
    return parsed_acts


def _parse_shot_numbers_from_clause(clause: str, max_shot: int = 32, return_scope_tuple: bool = False):
    txt = str(clause or '')
    def _expand_spec(raw_spec: str) -> set:
        nums = set()
        s_clean = str(raw_spec or '').strip()
        if not s_clean:
            return nums
        for m_onw in re.finditer(r'(\d+)\s*(?:\+|and\s+beyond|and\s+later|onwards?|or\s+later)', s_clean, flags=re.IGNORECASE):
            start_i = max(1, min(max_shot, int(m_onw.group(1))))
            for k_i in range(start_i, max_shot + 1):
                nums.add(k_i)
        s_no_onw = re.sub(r'\d+\s*(?:\+|and\s+beyond|and\s+later|onwards?|or\s+later)', ' ', s_clean, flags=re.IGNORECASE)
        for m_rng in re.finditer(r'(\d+)\s*(?:[-–—]|to|through)\s*(\d+)', s_no_onw, flags=re.IGNORECASE):
            a_i = max(1, int(m_rng.group(1)))
            b_i = min(max_shot, int(m_rng.group(2)))
            for k_i in range(min(a_i, b_i), max(a_i, b_i) + 1):
                nums.add(k_i)
        rem_spec = re.sub(r'\d+\s*(?:[-–—]|to|through)\s*\d+', ' ', s_no_onw, flags=re.IGNORECASE)
        for m_single in re.finditer(r'\b(\d+)\b', rem_spec):
            v_i = int(m_single.group(1))
            if 1 <= v_i <= max_shot:
                nums.add(v_i)
        return nums

    excl = set()
    neg_pat = re.compile(
        r'(?i)\b(?:never|not|none|absent|forbidden|except|excluding|without)\s+'
        r'(?:appear(?:s|ing)?\s+|present\s+|visible\s+|shown\s+)?'
        r'(?:in|for|during|on|at)\s+(?:shots?|acts?|scenes?|windows?)\s*'
        r'([0-9+,\s&andtohrugbeynlw\-–—]+?)(?=[.,;:!?)]|\s+(?:while|where|but|as)\b|$)'
    )
    for m_neg in neg_pat.finditer(txt):
        excl |= _expand_spec(m_neg.group(1))
    txt_pos = neg_pat.sub(' ', txt)
    incl = set()
    tag_groups = re.findall(
        r'(?i)(?:\(\s*(?:shots?|acts?|scenes?|windows?)\s*([0-9+,\s&andtohrugbeynlw\-–—]+?)(?=[;)]|$)|'
        r'\b(?:only\s+)?(?:in|for|during|on|at|across|from)\s+(?:shots?|acts?|scenes?|windows?)\s*'
        r'([0-9+,\s&andtohrugbeynlw\-–—]+?)(?=[.,;:!?)]|\s+[a-z]{4,}|$))',
        txt_pos,
    )
    for g1, g2 in tag_groups:
        incl |= _expand_spec(g1 or g2 or '')
    has_ref = bool(incl or excl)
    if not has_ref:
        return (False, set()) if return_scope_tuple else set()
    resolved = (incl - excl) if incl else (set(range(1, max_shot + 1)) - excl)
    return (True, resolved) if return_scope_tuple else resolved


def _resolve_clause_shot_scope(clause: str, max_shot: int = 32) -> tuple:
    return _parse_shot_numbers_from_clause(clause, max_shot=max_shot, return_scope_tuple=True)


def _strip_shot_tag_annotations(clause: str) -> str:
    s = str(clause or '').strip()
    s = re.sub(r'(?i)\s*\([^()]*(?:shots?|acts?|scenes?|windows?)\s*\d+[^()]*\)', '', s)
    s = re.sub(
        r'(?i),?\s*(?:and\s+|but\s+)?\b(?:never|not|none|absent|forbidden|except|excluding)\s+'
        r'(?:appear(?:s|ing)?\s+|present\s+|visible\s+|shown\s+)?'
        r'(?:in|for|during|on|at)\s+(?:shots?|acts?|scenes?|windows?)\s*[0-9+,\s&andtohrugbeynlw\-–—]+',
        '',
        s,
    )
    s = re.sub(r'(?i)^\s*(?:while\s+|and\s+|then\s+)?(?:only\s+)?(?:in|for|during|on|at|from)\s+(?:shots?|acts?|scenes?|windows?)\s*\d+(?:\s*(?:\+|and\s+beyond|onwards?|[-–—]|to|through|,|and|&)\s*(?:(?:shots?|acts?|scenes?|windows?)\s*)?\d*)*\s*[:,;\-]?\s*', '', s)
    s = re.sub(r'(?i)\s+(?:only\s+)?(?:in|for|during|across|from)\s+(?:shots?|acts?|scenes?|windows?)\s*\d+(?:\s*(?:\+|and\s+beyond|onwards?|[-–—]|to|through|,|and|&)\s*(?:(?:shots?|acts?|scenes?|windows?)\s*)?\d*)*(?=[.,;!?]|$)', '', s)
    s = re.sub(r'\s{2,}', ' ', s).strip(' ,;:-')
    if s and s[0].islower():
        s = s[0].upper() + s[1:]
    if s and s[-1] not in '.!?':
        s = s + '.'
    return s


def _filter_tail_context_for_window(tail_ctx: str, win_idx: int, total_wins: int, orig_shot_count: int = 0, win_scale: str = 'character_foreground', win_is_vocal: bool = True, is_speech_scene: bool = False) -> str:
    raw_tail = str(tail_ctx or '').strip()
    if not raw_tail:
        return ''
    n_wins = max(1, int(total_wins or 1))
    w_i = max(0, min(n_wins - 1, int(win_idx or 0)))
    orig_n = int(orig_shot_count or 0)
    if orig_n <= 0 or orig_n == n_wins:
        active_shots = {w_i + 1}
    elif orig_n < n_wins:
        active_shots = {min(orig_n, w_i + 1), w_i + 1}
    else:
        s0 = (w_i * orig_n) // n_wins
        s1 = max(s0 + 1, ((w_i + 1) * orig_n) // n_wins)
        active_shots = {k_s + 1 for k_s in range(s0, s1)}
    sec_parts = list(re.finditer(r'\[([^\]]+)\]', raw_tail))
    if not sec_parts:
        return raw_tail
    rebuilt_blocks = []
    max_s = max(32, n_wins + 8, orig_n + 8)
    is_non_char_win = win_scale in ('exterior_vehicle_or_aerial', 'environment_cutaway')
    char_anatomy_constraint_pat = re.compile(
        r'(?i)\b(?:facial\s+identity|facial\s+bone|cheekbones|expressive\s+gaze|hair\s+color|flowing\s+(?:[\w\'-]+\s+){0,2}hair|'
        r'wardrobe|armor\s+remains|anatomical\s+traits|pedestrians|background\s+extras|skeletal\s+rigging|<main[_\s-]*subject|<\s*subject)\b'
    )
    for idx_p, m_sec in enumerate(sec_parts):
        hdr_raw = m_sec.group(0)
        hdr_low = m_sec.group(1).strip().lower()
        b_start = m_sec.end()
        b_end = sec_parts[idx_p + 1].start() if idx_p + 1 < len(sec_parts) else len(raw_tail)
        body = raw_tail[b_start:b_end].strip()
        if not body:
            continue
        if any(k in hdr_low for k in ('overall soundscape', 'non-diegetic music', 'constraints')):
            if 'constraints' in hdr_low:
                body = re.sub(
                    r'(?i)\bacross\s+all\s+editorial\s+scene\s+cuts\s+throughout\s+the\s+\d+(?:\.\d+)?s\s*\(\d+-window\)\s+film\s+sequence\b',
                    'throughout this single continuous unbroken shot',
                    body,
                )
            has_shot_refs = bool(re.search(r'(?i)\b(?:shots?|acts?|scenes?|windows?)\s*\d+', body))
            if has_shot_refs or ('constraints' in hdr_low and is_non_char_win):
                coarse_segs = [seg.strip() for seg in re.split(r'(?:;\s*(?![^()]*\))|(?<=[.!?])\s+)', body) if seg.strip()]
                fine_clauses = []
                for seg in coarse_segs:
                    sub_parts = re.split(
                        r'(?i)(?<=\))\s*(?:,\s*(?:and\s+)?|\s+and\s+)|,\s*(?=(?:while\s+|and\s+|then\s+)?(?:only\s+)?(?:in|for|during|on|at|from)\s+(?:shots?|acts?|scenes?|windows?)\s*\d+\b)',
                        seg,
                    )
                    for sp in sub_parts:
                        if sp and sp.strip():
                            fine_clauses.append(sp.strip())
                kept = []
                for cl in fine_clauses:
                    if 'constraints' in hdr_low and is_non_char_win and char_anatomy_constraint_pat.search(cl):
                        continue
                    (has_c_ref, c_shots) = _resolve_clause_shot_scope(cl, max_shot=max_s)
                    if (not has_c_ref) or bool(c_shots & active_shots):
                        cleaned_cl = _strip_shot_tag_annotations(cl) if has_c_ref else (cl if cl[-1] in '.!?' else cl.rstrip(',;:- ') + '.')
                        if cleaned_cl:
                            kept.append(cleaned_cl)
                if kept:
                    body = ' '.join(kept)
                elif 'overall soundscape' in hdr_low:
                    body = 'Crisp diegetic environmental acoustics and natural physical foley synchronized strictly with this shot\'s visual action.'
                elif 'constraints' in hdr_low and is_non_char_win:
                    body = 'Consistent visual medium, lighting continuity, and smooth unbroken camera motion with coherent exterior geometry.'
                else:
                    continue
            body = re.sub(r'(?i)</?d>', '', body).strip()
            if 'overall soundscape' in hdr_low and (not win_is_vocal):
                body = re.sub(
                    r'(?i)\b(?:Her|His|Their)\s+(?:whispered|spoken|murmured|softly\s+spoken|voiced)\s+(?:lines?|words?|dialogue|phrases?)\s+(?:are|is)\s+accompanied\s+by\s+',
                    'Ambient ',
                    body,
                )
                body = re.sub(
                    r'(?i)[^.;!?]*\b(?:Spoken\s+dialogue\s+language\s+strictly\s+locked|Clear,\s*natural\s+[A-Za-z]+\s+spoken\s+voice|spoken\s+dialogue\s+with\s+syllable-accurate|phoneme\s+articulation|lip-sync\s+matching\s+the\s+(?:<d>|spoken))[^.;!?]*[.;!?]?\s*',
                    '',
                    body,
                ).strip()
                body = re.sub(
                    r'(?i)(?:,?\s*(?:and|with)\s+)?(?:the\s+)?(?:faint,?\s*)?(?:soft,?\s*)?(?:breathy\s+)?(?:whisper|murmur|echo|sound|resonance)\s+of\s+(?:her|his|their)\s+(?:voice|whispered\s+words?|spoken\s+words?|words?)',
                    '',
                    body,
                )
                body = re.sub(
                    r'(?i)\b(?:clear\s+spoken\s+voice|spoken\s+dialogue|whispered\s+lines?|whispered\s+dialogue|vocal\s+articulation|voiceover|(?:her|his|their)\s+(?:faint\s+|soft\s+|breathy\s+)?(?:voice|whisper(?:ing)?)|piano\s+(?:notes?|chords?|melody)|musical\s+chords?)\b',
                    'natural environmental ambience',
                    body,
                ).strip(' ,;:-')
                body = re.sub(r'\s*,\s*,+', ', ', body)
                body = re.sub(r'\s{2,}', ' ', body).strip(' ,;:-')
                if body and body[0].islower():
                    body = body[0].upper() + body[1:]
                if body and body[-1] not in '.!?':
                    body = body + '.'
                silent_sc_clause = 'Quiet ambient environmental room tone and natural foley.'
                body = f'{body} {silent_sc_clause}'.strip() if body else silent_sc_clause
        rebuilt_blocks.append(f'{hdr_raw}\n{body}')
    return '\n\n'.join(rebuilt_blocks).strip()


def _extract_cut_safe_style_anchor(theme_text: str) -> str:
    raw_t = str(theme_text or '').strip()
    if not raw_t:
        return ''
    sents = [s.strip() for s in re.split(r'(?<=[.!?])\s+', raw_t) if s.strip()]
    safe_sents = []
    style_tok_pat = re.compile(
        r'(?i)\b(?:2d|3d|anime|cel[-\s]?shaded|hand[-\s]?drawn|lineart|ink\s+line|cartoon|comic|illustrative|painterly|watercolor|'
        r'unreal\s+engine|pixar|cgi|stylized|35mm|live[-\s]?action|kodak|anamorphic|motion\s+picture|cinematography|aesthetic|visual\s+medium|game\s+cinematic)\b'
    )
    spatial_pose_leak_pat = re.compile(
        r'(?i)(?:^\s*(?:medium|wide|extreme|tight|close[-\s]?up|full[-\s]?body|establishing|low[-\s]?angle|high[-\s]?angle|overhead)\b|'
        r'\banchor\s+from\b|'
        r'\b(?:standing|stands|sitting|sits|seated|kneeling|kneels|crouching|lying|lies|walking|walks|running|wading|stepping|climbing|holding|holds|gripping|carrying|'
        r'inside|into|onto|across|through|beneath|beside|amidst|surrounded\s+by|in\s+the\s+middle\s+of|in\s+front\s+of|flooded|abandoned)\b)'
    )
    for sent in sents:
        if style_tok_pat.search(sent) and not spatial_pose_leak_pat.search(sent):
            safe_sents.append(sent if sent[-1] in '.!?' else sent + '.')
    out = ' '.join(safe_sents[:2]).strip()
    if len(out) > 240 and '.' in out[:240]:
        out = out[:240].rsplit('.', 1)[0].strip() + '.'
    return out


_DIRECTOR_EXTERIOR_AERIAL_REGEX = re.compile(
    r'(?i)\b(?:crane[-\s]?to[-\s]?aerial|wide\s+aerial|high[-\s]?angle\s+aerial|aerial\s+(?:pursuit|tracking|shot|view|perspective|establishing)|'
    r'drone\s+(?:shot|view|pursuit)|(?:wide\s+(?:rear\s+|front\s+|side\s+)?)?exterior\s+(?:wide|aerial|pursuit|tracking|establishing|shot)|'
    r'pulls?\s+back\s+to\s+a\s+wide\s+aerial|upper\s+(?:atmosphere|stratosphere)|stratosphere|'
    r'skyscrapers\s+loom\s+below|sprawling\s+mosaic\s+of\s+lights\s+below|'
    r'soaring\s+(?:away|high)\s+into\s+the\s+(?:[\w\'-]+\s+){0,3}(?:sky|skyline|clouds)|ascends?\s+(?:further\s+)?into\s+the\s+(?:[\w\'-]+\s+){0,3}(?:atmosphere|stratosphere|sky|clouds))\b'
)
_DIRECTOR_ENCLOSED_VEHICLE_REGEX = re.compile(
    r'(?i)\b(?:hover[-\s]?car|spinner|sports\s+car|car|sedan|coupe|suv|truck|van|bus|train|locomotive|'
    r'aircraft|airship|jet|fighter\s+jet|spaceship|starship|shuttle|dropship|pod|craft|helicopter|gunship|submarine|vessel|mech)\b'
)
_DIRECTOR_INTERIOR_COCKPIT_REGEX = re.compile(
    r'(?i)\b(?:inside\s+the\s+(?:[\w\'-]+\s+){0,2}(?:cockpit|cabin|car|interior)|interior\s+(?:cockpit|cabin)|'
    r'cockpit\s+(?:close[-\s]?up|view|interior)|from\s+inside\s+the\s+(?:cockpit|cabin)|'
    r'climbs?\s+(?:smoothly\s+)?into\s+the\s+(?:[\w\'-]+\s+){0,2}(?:cockpit|seat|cabin)|'
    r'(?:canopy|door)\s+(?:hisses|swings|slides)\s+open|grips?\s+the\s+(?:flight\s+yoke|steering\s+wheel|controls))\b'
)


def _classify_window_shot_scale(shot_text: str, win_idx: int = 0, total_wins: int = 1, continuity_mode: str = '') -> str:
    s = re.sub(r'(?is)\n\s*\[(?:Constraints|Overall\s+Soundscape|Non-Diegetic\s+Music|Continuity)[\s\S]*$', '', str(shot_text or '')).strip()
    if not s:
        return 'character_foreground'
    if _DIRECTOR_EXTERIOR_AERIAL_REGEX.search(s) and _DIRECTOR_ENCLOSED_VEHICLE_REGEX.search(s) and not _DIRECTOR_INTERIOR_COCKPIT_REGEX.search(s):
        return 'exterior_vehicle_or_aerial'
    body_only = re.sub(r'(?i)\s*Single\s+continuous\s+unbroken[\s\S]*$', '', s).strip()
    has_subj = bool(re.search(r'(?i)(?:<subject\s*\d+>|<main[_\s-]*subject\s*\d+>|<character\s*\d+>|<char\s*\d+>|<karakt(?:ä|a)r\s*\d+>|<\s*extra\s*\d+\s*>|\bthe\s+primary\s+(?:subject|protagonist|character)\b|\bshe\b|\bhe\b|\bher\b|\bhis\b|\bwoman\b|\bman\b|\bgirl\b|\bboy\b|\blady\b|\bgentleman\b|\bdancer\b|\bsinger\b|\bvocalist\b|\bperformer\b|\bandroid\b|\bcharacter\b|\bface\b|\beyes\b|\blips\b|\bhair\b|\bhands\b|\barms\b|\bhips\b|\btorso\b|\bdancing\b|\bdances\b|\bsinging\b|\bdiner\b|\bchef\b|\bpedestrians?\b|\bcrowds?\b|\bpatrons?\b|\bpeople\b|\bbystanders?\b|\bstatister\b)', body_only))
    if not has_subj and len(body_only) > 12 and str(continuity_mode or '').strip().lower() != 'locked_stage_environment':
        return 'environment_cutaway'
    return 'character_foreground'


def _sanitize_exterior_window_prose(shot_text: str, vehicle_desc_hint: str = '') -> str:
    s = str(shot_text or '').strip()
    if not s:
        return s
    cut_prefix = ''
    m_cut = re.match(r'(?i)^(\[\s*SCENE[\s_-]*CUT\s*\]\s*)', s)
    if m_cut:
        cut_prefix = '[SCENE CUT] '
        s = s[m_cut.end():].strip()
    s = re.sub(
        r'(?i)^Continuing\s+seamlessly\s+in\s+one\s+unbroken\s+take,\s*continuing\s+the\s+coherent\s+single-take\s+anamorphic\s+framing\s+following\s+[^,]+,\s*',
        'Continuing seamlessly in one unbroken aerial tracking shot, ',
        s,
    )
    sents = [seg.strip() for seg in re.split(r'(?<=[.!?])\s+', s) if seg.strip()]
    leaked_interior_pat = re.compile(
        r'(?i)(?:^\s*(?:her|his|their)\s+(?:expression|gaze|eyes|silhouette|face|lips|posture)\b|'
        r'\bon\s+the\s+dashboard\b|\bcasting\s+a\s+(?:[\w\'-]+\s+){0,2}glow\s+on\s+(?:her|his|their)\s+face\b|'
        r'\b(?:the\s+primary\s+subject|<subject\s*1>)\s+preserves\s+exact\s+facial\s+bone\s+structure\b)'
    )
    kept = [seg for seg in sents if not leaked_interior_pat.search(seg)]
    if not kept:
        kept = sents[:1]
    rebuilt = ' '.join(kept)
    rebuilt = re.sub(r'(?i)\bfollows\s+(?:her|him|the\s+primary\s+subject|<subject\s*1>)\s+from\s+a\b', 'follows the enclosed craft from a', rebuilt)
    rebuilt = re.sub(
        r'(?i)\b(?:she|he|the\s+primary\s+subject|<subject\s*1>)\s+(banks|glides|soars|ascends|reaches|cruises|accelerates|flies)\b',
        r'the enclosed craft \1',
        rebuilt,
    )
    rebuilt = re.sub(r'(?i),?\s*her\s+posture\s+still,?\s*her\s+gaze\s+distant\b', '', rebuilt)
    rebuilt = re.sub(
        r'(?i)\bas\s+the\s+([\w\'-]+\s*){0,3}(hover[-\s]?car|spinner|car|craft|spaceship|starship|shuttle|aircraft|jet)\s+lifts\s+off\s+from\s+the\s+crowded\s+[^.,;]+',
        r'as the enclosed \1\2 climbs smoothly in mid-air above the glowing cityscape',
        rebuilt,
    )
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


_DIRECTOR_TURN_OR_REAR_REQ_PAT = re.compile(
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

_DIRECTOR_REAR_ACTIVE_PAT = re.compile(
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

_DIRECTOR_FRONT_REC_PAT = re.compile(
    r'(?i)\b(?:'
    r'turns?\s+back(?:\s+around)?(?:\s+to\s+face|\s+toward)?|turning\s+back(?:\s+around)?|'
    r'faces?\s+(?:the\s+)?(?:camera|viewer)(?:\s+again)?|completes?\s+(?:a\s+|her\s+|his\s+|their\s+)?(?:full\s+)?(?:360|spin|turn)(?:\s+to\s+face)?|'
    r'close[-\s]?up(?:,|\s)+(?:framing|of|on|portrait\s+of)\s+(?:(?:the|her|his|their|<\s*subject\s*\d+\s*>[\'’]?s?)\s+)?(?:upper\s+torso\s+and\s+)?face|framing\s+(?:the|her|his|their)\s+(?:upper\s+torso\s+and\s+)?face|'
    r'above\s+(?:her|his|their)\s+(?:[\w\-]+\s+){0,3}eyes\s+and\s+(?:dark\s+)?lashes|(?:her|his|their)\s+lips\s+part(?:\s+slightly)?|'
    r'(?:looking|gazes?|gazing|locks?\s+eyes)\s+(?:back\s+)?into\s+the\s+(?:viewer[\'’]?s?\s+eyes|camera)|'
    r'stares?\s+directly\s+forward|to\s+stare\s+directly\s+forward|'
    r'vänder\s+sig\s+tillbaka|möter\s+kameran\s+igen'
    r')\b'
)


_DIRECTOR_EXPLICIT_BACKWARD_PAT = re.compile(
    r'(?i)\b(?:(?:walks?|walking|runs?|running|rides?|riding|moves?|moving|steps?|stepping)\s+backwards?|baklänges|backs?\s+(?:up|away)|backing\s+(?:up|away)|(?:drives?|driving)\s+in\s+reverse|moonwalk\w*|backar)\b'
)

_DIRECTOR_FORWARD_LOCOMOTION_PAT = re.compile(
    r'(?i)\b(?:'
    r'walks?(?:\s+(?:slowly|quietly|calmly|briskly|up|down|along|across|through|into|toward|away|forward|ahead|on))?|'
    r'walking|start(?:s|ing)?\s+(?:to\s+)?walk(?:ing)?|strides?|striding|strolls?|strolling|hikes?|hiking|marches?|marching|'
    r'runs?|running|sprints?|sprinting|jogs?|jogging|dashes?|dashing|flees?|fleeing|chases?|chasing|'
    r'rides?|riding|drives?|driving|cycles?|cycling|pedals?|pedaling|skates?|skating|skis?|skiing|surfs?|surfing|gallops?|galloping|'
    r'climbs?\s+(?:up|down|the\s+stairs)|climbing\s+(?:up|down|the\s+stairs)|ascends?\s+(?:the\s+stairs)?|ascending\s+(?:the\s+stairs)?|'
    r'går|promenerar|vandrar|springer|joggar|rusar|åker|kör|rider|cyklar|klättrar'
    r')\b'
)


def _text_requests_forward_locomotion_06(text_in: str) -> bool:
    s = str(text_in or '').split('[Continuity', 1)[0]
    if not s.strip():
        return False
    return bool(_DIRECTOR_FORWARD_LOCOMOTION_PAT.search(s) and not _DIRECTOR_EXPLICIT_BACKWARD_PAT.search(s))


def _text_requests_turn_or_rear_06(text_in: str) -> bool:
    return bool(_DIRECTOR_TURN_OR_REAR_REQ_PAT.search(str(text_in or '')))


def _shot_holds_rear_view_06(shot_txt: str, prev_rear_latched: bool = False) -> bool:
    raw_s = str(shot_txt or '').split('[Continuity', 1)[0]
    if not raw_s.strip():
        return bool(prev_rear_latched)
    is_editorial_cut = bool(re.search(r'(?i)^\s*(?:\[Shot\s*\d+\]\s*)?\[\s*SCENE[\s_-]*CUT\s*\]', raw_s))
    eff_prev = False if is_editorial_cut else bool(prev_rear_latched)
    has_rear = bool(_DIRECTOR_REAR_ACTIVE_PAT.search(raw_s))
    has_front_rec = bool(_DIRECTOR_FRONT_REC_PAT.search(raw_s))
    if has_rear and has_front_rec:
        last_rear = max((m.end() for m in _DIRECTOR_REAR_ACTIVE_PAT.finditer(raw_s)), default=-1)
        last_rec = max((m.end() for m in _DIRECTOR_FRONT_REC_PAT.finditer(raw_s)), default=-1)
        return bool(last_rear > last_rec)
    if has_front_rec:
        return False
    if has_rear:
        return True
    return eff_prev


def _is_closeup_face_framing_06(camera_zoom: str = '', user_scene_input: str = '', timeline_prompt: str = '') -> bool:
    z_low = str(camera_zoom or '').strip().lower()
    src_user = str(user_scene_input or '').strip()
    src_all = f'{src_user} {str(timeline_prompt or "").strip()}'.strip()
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


def _extract_chronological_shot_prompts(timeline_prompt: str, num_windows: int=3, is_ref2va: bool=False, is_vocal_override: bool=False, user_scene_input: str='', allow_camera_movement: bool=False, subject_stance_posture: str='', scene_continuity_mode: str='', rating_tier: str='uncensored_action', slot5_cross_slot_geometry: dict=None, slot5_timeline_entry_sec: float=0.0, duration_seconds: float=20.0, slot5_allows_turn_or_rear: bool=False, camera_zoom: str='', has_keyframe_image: bool=True, style_target: str='', has_identity_anchor_pack: bool=False, no_model_music: bool=False) -> list:
    raw = _normalize_nested_subject_tags_06(str(timeline_prompt or '').strip())
    if not raw:
        return []
    raw = _reconcile_video_style_for_keyframe_vs_t2v(raw, has_keyframe_image=bool(has_keyframe_image), style_target=style_target)
    has_explicit_user_scene_06 = bool(str(user_scene_input or '').strip())
    if not has_explicit_user_scene_06:
        user_scene_input = raw
    else:
        user_scene_input = _normalize_nested_subject_tags_06(user_scene_input)
    tier_low_extract = str(rating_tier or 'uncensored_action').strip().lower()
    eff_cont_mode = resolve_scene_continuity_mode(
        scene_continuity_mode=scene_continuity_mode,
        user_scene_input=user_scene_input or raw,
        subject_stance_posture=subject_stance_posture,
    )
    is_locked_stage_06 = (eff_cont_mode == 'locked_stage_environment')
    is_one_shot_06 = (eff_cont_mode == 'continuous_one_shot')
    is_multi_cut_06 = (eff_cont_mode == 'hollywood_multi_scene_cuts')
    if not is_locked_stage_06:
        allow_camera_movement = True
    target_wins = max(1, int(num_windows or 1))
    structured_acts = _parse_structured_continuity_parts(raw, is_ref2va=is_ref2va)
    if structured_acts:
        while len(structured_acts) < target_wins:
            structured_acts.append(structured_acts[-1])
        return structured_acts[:max(target_wins, len(structured_acts))]
    if tier_low_extract == 'sfw':
        raw = _scrub_unrequested_genital_hallucinations(raw, '')
    ref_pic_lbl = '<Picture 1>' if is_ref2va else 'the initial keyframe'
    ref_subj_lbl = '<Subject 1>' if is_ref2va else 'the primary subject'
    raw = re.sub('(?i)\\[\\s*Master\\s+Scene[^\\]\\n]*\\][\\s:*#\\-]*', '\n[Master Scene & Visual Theme]\n', raw)
    max_shot_scan = max(16, target_wins + 4)
    for idx in range(1, max_shot_scan + 1):
        raw = re.sub(f'(?i)\\[\\s*Shot\\s*{idx}\\b[^\\]\\n]*\\][\\s:*#\\-]*', f'\n[Shot {idx}]\n', raw)
        raw = re.sub(f'(?im)^\\s*[#*\\-\\s]*Shot\\s*{idx}\\b(?:\\s*\\([^)\\n]*\\))?\\s*(?:[:\\-]+\\s*|\\s*$)', f'[Shot {idx}]\n', raw)
    raw = re.sub('(?i)\\[\\s*Constraints[^\\]\\n]*\\][\\s:*#\\-]*', '\n[Constraints]\n', raw)
    raw = re.sub('(?im)^\\s*[#*\\-\\s]*Constraints\\s*(?:[:\\-]+\\s*|\\s*$)', '[Constraints]\n', raw)
    raw = re.sub('(?i)\\[\\s*Overall\\s+Soundscape[^\\]\\n]*\\][\\s:*#\\-]*', '\n[Overall Soundscape]\n', raw)
    raw = re.sub('(?im)^\\s*[#*\\-\\s]*Overall\\s+Soundscape\\s*(?:[:\\-]+\\s*|\\s*$)', '[Overall Soundscape]\n', raw)
    raw = re.sub('(?i)\\[\\s*Non-Diegetic\\s+Music[^\\]\\n]*\\][\\s:*#\\-]*', '\n[Non-Diegetic Music]\n', raw)
    raw = re.sub('(?im)^\\s*[#*\\-\\s]*Non-Diegetic\\s+Music\\s*(?:[:\\-]+\\s*|\\s*$)', '[Non-Diegetic Music]\n', raw)
    cg_06 = dict(slot5_cross_slot_geometry or {})
    is_pose_bridge_06 = bool(cg_06.get('requires_kinematic_pose_bridge', False))
    requires_framing_follow_06 = bool(cg_06.get('requires_vertical_framing_follow', False))
    has_slot5_ref_06 = bool(
        cg_06
        or slot5_allows_turn_or_rear
        or is_pose_bridge_06
        or requires_framing_follow_06
        or float(slot5_timeline_entry_sec or 0.0) > 0.0
    )
    if (not is_multi_cut_06) and (not has_slot5_ref_06):
        raw = re.sub(r'(?i)\[\s*(?:SCENE[\s_-]*CUT|HARD[\s_-]*CUT|SMASH[\s_-]*CUT|MATCH[\s_-]*CUT)\s*\]\s*', '', raw)
        raw = re.sub('(?i)following\\s+a\\s+(?:sudden\\s+cinematic\\s+smash|secondary\\s+rapid\\s+cinematic)\\s+cut\\s*,?', 'continuing seamlessly in the exact same continuous shot and camera distance,', raw)
        raw = re.sub('(?i)\\b(?:smash\\s+cut|rapid\\s+cut|jump\\s+cut|hard\\s+cut|cuts?\\s+to)\\b', 'smoothly transitions within the same continuous camera framing', raw)
    if (not allow_camera_movement) and (not has_slot5_ref_06):
        raw = re.sub('(?i)\\blow-angle\\s+cutaway\\s+shot\\s+of\\s+(?:her|his|the)\\s+(?:feet|boots)\\b', 'steady camera framing keeping the subject centered in frame', raw)
    if not is_ref2va:
        raw = re.sub('(?i)<Picture\\s*1>', 'the initial keyframe', raw)
        raw = re.sub('(?i)<Subject\\s*1>', 'the primary subject', raw)
    master_theme = ''
    m_theme = re.search('\\[Master Scene & Visual Theme\\]\\s*([\\s\\S]*?)(?=\\[Shot\\s*1\\]|\\Z)', raw, flags=re.IGNORECASE)
    if m_theme:
        master_theme = re.sub('\\s+', ' ', m_theme.group(1)).strip()
        master_theme = re.sub(r'(?is)\[SUNO\s+RHYTHMIC[\s\S]*$', '', master_theme).strip()
        master_theme = re.sub(r'(?i)\bAct\s*\d+\s*\(\d+(?:\.\d+)?s\s*-\s*\d+(?:\.\d+)?s[^)]*\)\s*:\s*', '', master_theme)
        master_theme = re.sub(r'(?i)\s*\[(?:\d+(?:\.\d+)?s-\d+(?:\.\d+)?s:[A-Z_]+(?:,\s*)?)+\]', '', master_theme)
        master_theme = re.sub('(?i)\\bRAW\\s+candid\\s+35mm\\s+live-action\\s+photograph\\b', 'Cinematic 35mm live-action motion picture sequence', master_theme)
        master_theme = re.sub('(?i)\\b(?:authentic|visible)\\s+(?:human\\s+)?skin\\s+pores,?\\s*', 'authentic epidermal micro-texture, ', master_theme)
        theme_sents = [
            s.strip()
            for s in re.split('(?<=[.!?])\\s+', master_theme)
            if s.strip()
            and not re.search(
                r'(?i)\b(?:midpoint|sequence\s+starting|initiates\s+a\s+sudden|explosively\s+swinging|slams\s+violently|use\s+this\s+audio\s+blueprint|critical\s+audio-waveform|unbox(?:es|ing)?|unpack(?:s|ing)?|takes?\s+out|pulls?\s+out|lifts?\s+out|turns?\s+180|pulls?\s+down\s+(?:her|his|their)|takes?\s+off\s+(?:her|his|their))\b',
                s,
            )
        ]
        master_theme = ' '.join(theme_sents[:4]).strip()
        if len(master_theme) > 420:
            master_theme = master_theme[:420].rsplit('.', 1)[0].strip() + '.'
    is_speech_perf = bool(re.search(r'(?is)<d>\s*(?:\[[^\]]+\]\s*)?[^<]{2,}?</d>|["“”«»][^"“”«»\n]{2,}["“”«»]|\b(?:spoken\s+dialogue|spoken\s+voice|speaks\s+expressively|syllable[-\s]?accurate\s+lip[-\s]?sync|open[-\s]?mouth\s+lip[-\s]?sync\s+matching\s+the\s+(?:<d>|spoken)\s+dialogue|speaks?\s+with\s+natural\s+phoneme\s+articulation|interview(?:ing|s|ed)?|late-night\s+television\s+news\s+anchor|teleprompter|speaks?\s+(?:to|softly|aloud|directly)|talking\s+to\s+camera)\b', raw))
    has_explicit_singing_06 = bool(re.search(r'(?i)\b(?:suno\s+rhythmic|32khz\s+vocal\s+waveform|phoneme[-\s]?accurate\s+lip[-\s]?sync|studio\s+lead\s+vocals|expressive\s+singing|singing\s+expressively|singing\s+naturally|vocal\s+envelope)\b', raw))
    if bool(is_vocal_override) and not has_explicit_singing_06 and not is_speech_perf:
        is_speech_perf = True
    is_vocal_perf = bool(is_vocal_override) or is_speech_perf or has_explicit_singing_06
    is_indoor_06 = is_locked_stage_06 and bool(
        re.search(r'(?i)\b(?:studio|news\s+desk|broadcast|indoor|indoors|interior|room|office|tavern|bar|cockpit|interview(?:ing)?|anchor|teleprompter|desk)\b', raw)
    ) and not bool(re.search(r'(?i)\b(?:wind|windy|breeze|storm|gale|blizzard)\b', str(user_scene_input or '')))
    combined_06_txt = raw + ' ' + str(user_scene_input or '')
    main_subj_tags_06 = [int(m.group(1)) for m in re.finditer(r'(?i)<\s*(?:main[_\s-]*subject|character|char|karakt(?:ä|a)r)\s*(\d+)\s*>', combined_06_txt)]
    subj_tags_06 = [int(m.group(1)) for m in re.finditer(r'(?i)<\s*subject\s*(\d+)\s*>', combined_06_txt)]
    extra_tags_06 = [int(m.group(1)) for m in re.finditer(r'(?i)<\s*extra\s*(\d+)\s*>', combined_06_txt)]
    has_bg_extras_06 = bool(extra_tags_06) or bool(subj_tags_06 and main_subj_tags_06) or bool(re.search(r'(?i)\b(?:statister|background\s+extras|bar/tavern\s+patrons|city\s+pedestrians|brawling\s+combatants|studio\s+audience|group\s+participants)\b', combined_06_txt))
    has_dual_subj_06 = (max(main_subj_tags_06) >= 2 if main_subj_tags_06 else (max(subj_tags_06) >= 2 if (subj_tags_06 and not extra_tags_06) else False)) or bool(
        re.search(
            r'(?i)(?:<\s*(?:main[_\s-]*subject|character|char|karakt(?:ä|a)r|subject)\s*2\s*>|\binterview(?:ing|s|ed)?\b|\bco-?anchor\b|\btwo[-\s]?shot\b|\btwo\s+(?:characters|people|women|men|lovers)\b|\bthree\s+(?:characters|people)\b|\btvå\s+(?:personer|karaktärer|kvinnor|män)\b|\bbeside\s+(?:her|him)\b|\bacross\s+from\s+(?:her|him)\b|\b(?:brawl|fistfight|duel(?:ing)?|sparring|making\s+love|lovemaking|passionate\s+kiss(?:ing)?|lovers|couple|threesome|foursome|orgy|harem|slagsmål|älskog|samlag|trekant|orgie)\b)',
            combined_06_txt,
        )
    )
    if is_ref2va:
        raw = re.sub(r'(?i)<\s*(?:main[_\s-]*subject|character|char|karakt(?:ä|a)r)\s*(\d+)\s*>', r'<Subject \1>', raw)
        if has_dual_subj_06:
            ref_subj_lbl = '<Subject 1> and <Subject 2>'
    else:
        raw = re.sub(r'(?i)\(\s*<\s*(?:main[_\s-]*subject|character|char|karakt(?:ä|a)r|subject)\s*\d+\s*>\s*\)', '', raw)
        raw = re.sub(r"(?i)<\s*(?:main[_\s-]*subject|character|char|karakt(?:ä|a)r|subject)\s*1\s*>\s*['’]s\b", "the primary character's", raw)
        raw = re.sub(r"(?i)<\s*(?:main[_\s-]*subject|character|char|karakt(?:ä|a)r|subject)\s*2\s*>\s*['’]s\b", "the second character's", raw)
        raw = re.sub(r'(?i)<\s*(?:main[_\s-]*subject|character|char|karakt(?:ä|a)r|subject)\s*1\s*>', 'the primary character', raw)
        raw = re.sub(r'(?i)<\s*(?:main[_\s-]*subject|character|char|karakt(?:ä|a)r|subject)\s*2\s*>', 'the second character', raw)
        raw = re.sub(r'(?i)<\s*(?:main[_\s-]*subject|character|char|karakt(?:ä|a)r|subject)\s*(\d+)\s*>', r'character \1', raw)
        if has_dual_subj_06:
            ref_subj_lbl = 'both foreground characters (the primary character on the left and the second character on the right)'
    vocal_action_gerund = 'speaking the dialogue with syllable-accurate open-mouth lip-sync and active lower-jaw articulation' if is_speech_perf else 'singing the lead vocals with natural lip-sync articulation'
    win_dur_extract_06 = max(2.5, float(duration_seconds or 20.0) / float(max(1, target_wins)))
    eff_entry_extract_06 = max(0.0, float(slot5_timeline_entry_sec or 0.0))
    if eff_entry_extract_06 < 0.5 or target_wins <= 1:
        min_pose_bridge_idx_06 = 0
    else:
        raw_pb_idx_06 = int(round(eff_entry_extract_06 / max(1.0, win_dur_extract_06)))
        if eff_entry_extract_06 >= 1.5:
            raw_pb_idx_06 = max(1, raw_pb_idx_06)
        min_pose_bridge_idx_06 = min(target_wins - 1, max(0, raw_pb_idx_06))
    has_identity_anchor_06 = bool(has_identity_anchor_pack or is_ref2va)
    wants_forward_locomotion_06 = bool(_text_requests_forward_locomotion_06(user_scene_input) or _text_requests_forward_locomotion_06(raw))
    allows_turn_or_rear_06 = bool(
        slot5_allows_turn_or_rear
        or bool(cg_06.get('allows_turn_or_rear_view', False))
        or _text_requests_turn_or_rear_06(user_scene_input)
        or _text_requests_turn_or_rear_06(raw)
        or wants_forward_locomotion_06
    )
    if is_vocal_perf:
        if is_locked_stage_06 and not is_pose_bridge_06 and not allows_turn_or_rear_06 and not wants_forward_locomotion_06:
            raw = re.sub(
                r'(?i)\b(?:turns?\s+around(?:\s+and\s+walks?\s+away)?|turning\s+around|spins?\s+around|spinning\s+around|twirls?(?:\s+around)?|twirling|pirouettes?|360[-\s]?degree|turns?\s+180(?:[-\s°]*(?:degrees?|deg|grader))?|turning\s+180(?:[-\s°]*(?:degrees?|deg|grader))?|leaps?\s+(?:high\s+)?(?:into\s+the\s+air|up|forward)|leaping\s+(?:into\s+the\s+air|up)|jumps?\s+(?:high\s+)?(?:into\s+the\s+air|up)|jumping\s+(?:into\s+the\s+air|up)|swings?\s+(?:her|his|their|the)\s+(?:heavy\s+|battle\s+)?(?:axe|sword|weapon|hammer)|walks?\s+away(?:\s+from\s+(?:the\s+)?camera)?|walking\s+away(?:\s+from\s+(?:the\s+)?camera)?|with\s+(?:her|his|their)\s+back\s+(?:turned|to\s+the\s+camera)|from\s+behind|rear[-\s]?view|back\s+of\s+(?:her|his|their)\s+head)\b',
                f'remaining strictly facing the camera lens in the exact constant shot distance of {ref_pic_lbl}',
                raw,
            )
        raw = re.sub(
            r'(?i)(?:None\.\s*Purely\s+diegetic\s+environmental\s+ambience[^.\n]*\.|strictly\s+no\s+singing,?\s*no\s+vocals[^.\n]*\.)',
            f'Continuous spoken dialogue and expressive vocal articulation synchronized frame-for-frame with {ref_subj_lbl} from 0.0s.' if is_speech_perf else f'Continuous studio lead vocals and expressive singing synchronized frame-for-frame with {ref_subj_lbl} from 0.0s.',
            raw,
        )
    if is_indoor_06:
        raw = re.sub(
            r'(?i)\b(?:wind[-\s]?swept\s+hair(?:\s+motion|\s+movement)?|hair\s+blowing\s+in\s+the\s+wind|blowing\s+in\s+the\s+(?:cold\s+|icy\s+)?wind|fluid\s+hair\s+motion\s+in\s+the\s+wind|in\s+the\s+howling\s+wind|cold\s+wind\s+gusts|howling\s+wind\s+gusts)\b',
            'calm indoor studio air with naturally settled hair',
            raw,
        )
    tail_ctx = ''
    tail_match = re.search('(\\[(?:Constraints|Overall Soundscape|Non-Diegetic Music|SUNO RHYTHMIC)\\][\\s\\S]*)$', raw, flags=re.IGNORECASE)
    if tail_match:
        tail_ctx = tail_match.group(1).strip()
        narrative_body = raw[:tail_match.start()].strip()
    else:
        narrative_body = raw
    if tail_ctx:
        tail_ctx = re.sub(r'(?i)\bAct\s*\d+\s*\(\d+(?:\.\d+)?s\s*-\s*\d+(?:\.\d+)?s[^)]*\)\s*:\s*', '', tail_ctx)
        tail_ctx = re.sub(r'(?i)\s*\|\s*(?=[A-Z<])', '. ', tail_ctx)
        tail_ctx = re.sub(r'(?i)\s*\[(?:\d+(?:\.\d+)?s-\d+(?:\.\d+)?s:[A-Z_]+(?:,\s*)?)+\]', '', tail_ctx)
        tail_ctx = re.sub(r'(?i)\bfrom\s+0(?:\.0)?s\s+through\s+\d+(?:\.\d+)?s\b', 'throughout the entire continuous shot', tail_ctx)
    if is_vocal_perf:
        vocal_lock_clause = (
            f'[Overall Soundscape]\nClear upfront spoken dialogue and authentic studio voice synchronized frame-for-frame with {ref_subj_lbl} articulating every syllable with natural open-mouth, lip, and lower-jaw lip-sync motion.'
            if is_speech_perf else
            f'[Overall Soundscape]\nUpfront studio-grade lead vocals and expressive live singing synchronized frame-for-frame with {ref_subj_lbl} articulating every lyric phrase with natural open-mouth, lip, and jaw lip-sync motion.'
        )
        if '[overall soundscape]' not in tail_ctx.lower():
            tail_ctx = f'{tail_ctx}\n{vocal_lock_clause}'.strip() if tail_ctx else vocal_lock_clause
        else:
            tail_ctx = re.sub(r'(?i)(?:None\.\s*)?Purely\s+(?:diegetic|physical)\s+environmental[^.\n]*\.?', vocal_lock_clause.split('\n', 1)[1], tail_ctx)
    else:
        sfx_pure_clause = (
            'Purely physical indoor studio foley acoustics: quiet room ambience and subtle fabric and floor movement.'
            if is_indoor_06 else
            'Purely physical environmental foley acoustics: natural ambient atmosphere and subtle garment and body movement.'
        )
        if '[overall soundscape]' not in tail_ctx.lower():
            sfx_lock = f'[Overall Soundscape]\nCrisp high-definition environmental foley recording: realistic room acoustics and body movement friction synchronized with the visual action. {sfx_pure_clause}'
            tail_ctx = f'{tail_ctx}\n{sfx_lock}'.strip() if tail_ctx else sfx_lock
        else:
            if is_indoor_06:
                tail_ctx = re.sub(r'(?i)\bcrunching\s+snow(?:\s+underfoot)?,?\s*', 'quiet room ambience, ', tail_ctx)
            tail_ctx = re.sub(r'(?i);?\s*(?:strictly\s+)?(?:zero|no)\s+(?:spoken\s+dialogue|human\s+voice|voiceover|narration|singing|background\s+music|instrumental\s+score|music|vocals)[^.\n]*\.?', '', tail_ctx).strip()
    dir_auth_06 = _build_director_preset_and_species_authority(
        timeline_prompt=raw,
        user_scene_input=user_scene_input,
        subject_stance_posture=subject_stance_posture,
        allow_camera_movement=allow_camera_movement,
    )
    is_non_human_06 = bool(dir_auth_06['is_non_human'])
    is_fem_subj = (not is_non_human_06) and bool(re.search(r'(?i)\b(?:she|her|female|woman|girl|queen|goddess|heroine|priestess|kvinna|hon|hennes|tjej|flicka)\b', combined_06_txt))
    is_male_subj = (not is_non_human_06) and (not is_fem_subj) and bool(re.search(r'(?i)\b(?:he|him|his|male|man|boy|king|prince|gentleman|han|honom|hans|manlig|kille)\b', combined_06_txt))
    subj_poss = 'her' if is_fem_subj else ('his' if is_male_subj else 'their')
    has_orc_tusk = (not is_non_human_06) and bool(re.search(r'(?i)\b(?:orc|half[-\s]?orc|tusks?|boar[-\s]?headed|minotaur|ogre|troll|dragon)\b', raw))
    m_age_06 = re.search(r'(?i)\b(\d{1,2}-year-old|ageless-cyborg)\b', raw)
    active_age_06 = m_age_06.group(1) if m_age_06 else '25-year-old'
    m_num_06 = re.search(r'(\d{1,2})', active_age_06)
    age_num_06 = int(m_num_06.group(1)) if m_num_06 else 25
    is_stylized_2d_06 = (
        bool(re.search(r'(?i)\b(?:2d\s+anime|anime\s+illustration|cel[-\s]?shaded|cartoon\s+style|comic\s+book\s+style|manga\s+style|watercolor\s+painting|oil\s+painting\s+style)\b', master_theme or ''))
        and not bool(re.search(r'(?i)\b(?:photorealistic|live-action|photographic|raw\s+camera|35mm|cinematic\s+realism)\b', master_theme or ''))
    )
    skin_age_adj = (
        ('youthful smooth' if age_num_06 <= 20 else ('smooth' if age_num_06 <= 29 else ('poised mature' if age_num_06 <= 37 else 'seasoned mature')))
        if is_stylized_2d_06 else
        ('youthful natural-textured' if age_num_06 <= 20 else ('natural fine-textured' if age_num_06 <= 29 else ('poised mature' if age_num_06 <= 37 else 'seasoned mature')))
    )
    gender_face_noun = 'feminine face' if is_fem_subj else ('masculine face' if is_male_subj else 'facial structure')
    face_desc_tag = (
        (dir_auth_06['species_lock_phrase'] or 'exact biological species morphology and natural surface texture')
        if is_non_human_06 else (
            f'{skin_age_adj} {active_age_06} facial structure and protruding lower-jaw tusks'
            if has_orc_tusk else
            f'{skin_age_adj} {active_age_06} {gender_face_noun}'
        )
    )
    cam_lock_clause = '' if (allow_camera_movement or has_slot5_ref_06) else ' at a constant camera distance'
    if is_non_human_06:
        sp_lbl_06 = dir_auth_06['matched_species'] or 'subject'
        fem_face_lock = f' Preserve the exact {sp_lbl_06} species anatomy, head/body morphology, natural coat/surface texture, and proportions from Frame 0{cam_lock_clause} without species mutation.'
    elif has_dual_subj_06:
        fem_face_lock = f' Preserve the distinct individual facial identities, species, skin tones, and anatomical proportions of all foreground characters from Frame 0{cam_lock_clause} without merging or cloning faces.'
    elif has_orc_tusk:
        fem_face_lock = f' Preserve {subj_poss} single unified {skin_age_adj} {active_age_06} facial structure, skin tone, and protruding tusks from Frame 0{cam_lock_clause}.'
    elif is_fem_subj or is_male_subj:
        fem_face_lock = f' Preserve {subj_poss} single unified {skin_age_adj} {active_age_06} {gender_face_noun} and proportions from Frame 0{cam_lock_clause}.'
    else:
        fem_face_lock = ''
    bg_env_label = 'indoor background environment' if is_indoor_06 else 'background environment'
    wants_dynamic_vertical_choreo_06 = bool(
        re.search(
            r'(?i)\b(?:squats?|squatting|kneels?|kneeling|crouches?|crouching|bends?|bending|dance|dancing|dances|jumps?|jumping|bounces?|bouncing|twirls?|hips?\s+sway(?:ing)?|thrust(?:s|ing)?|rid(?:es?|ing)|lay(?:s|ing)?\s+down|lie(?:s)?\s+down|lying(?:\s+down|\s+on)?|moves?\s+to\s+lay|reclin(?:es?|ing)|stands?\s+up|sits?\s+down|på\s+huk|hukar|hukande|knäböj(?:er|ande)?|på\s+knä|böjer|dansar|hoppar|snurrar|sitt(?:er|ande)|sätter\s+sig|ligg(?:er|ande)|lägger\s+sig|reser\s+sig)\b',
            combined_06_txt,
        )
    )
    stance_low_early_06 = str(subject_stance_posture or '').strip().lower()
    action_only_06_txt = re.sub(r'(?is)\[Constraints\].*?(?=\[(?:Overall Soundscape|Non-Diegetic Music|Shot\s*\d+)\]|$)', ' ', combined_06_txt)
    action_only_06_txt = re.sub(
        r'(?i)\b(?:unless\s+(?:explicitly\s+)?(?:removed|adjusted|taken\s+off|undressed|changed)|without\s+(?:removing|taking\s+off|adjusting|changing)|never\s+(?:removed|takes?\s+off|undresses?)|not\s+(?:removed|removing|taken\s+off)|remains?\s+(?:100%\s+|strictly\s+|completely\s+)?(?:unchanged|intact|untouched)(?:\s+unless[^.;\n]*)?)\b',
        ' ',
        action_only_06_txt,
    )
    wants_undress_or_erotic_06 = stance_low_early_06.startswith('nsfw_') or (tier_low_extract == 'nsfw_explicit') or bool(_DIRECTOR_EROTIC_REGEX.search(action_only_06_txt)) or bool(re.search(r'(?i)\b(?:remove(?:s|d)?|removing|takes?\s+off|taking\s+off|unbutton(?:s|ing)?|unzip(?:s|ping)?|drop(?:s|ping)?\s+(?:her|his|their)|klär\s+av|tar\s+av)\b', action_only_06_txt))
    wants_garment_dynamics_06 = wants_undress_or_erotic_06 or bool(
        re.search(
            r'(?i)\b(?:'
            r'(?:slip(?:s|ping)?|shift(?:s|ing)?|part(?:s|ing)?|lift(?:s|ing)?|pull(?:s|ing)?\s+(?:up|down|aside|off)|adjust(?:s|ing)?|open(?:s|ing)?|tug(?:s|ging)?|unfasten(?:s|ing)?)'
            r'\s+(?:her|his|their|the|a)?\s*(?:[\w-]+\s+){0,2}(?:top|shirt|blouse|skirt|dress|clothing|garment|hem|straps?|bra|lingerie|panties|underwear|shorts|pants|jeans|jacket|coat|robe|kimono|corset|bodice|zipper|buttons?|collar|fabric|cloth)'
            r'|(?:clothing|garment|wardrobe|outfit|dress|skirt|shirt|top|robe|strap|hem|lingerie|bra|panties)\s+(?:slip(?:s|ping)?|shift(?:s|ing)?|part(?:s|ing)?|lift(?:s|ing)?|fall(?:s|ing)?|drop(?:s|ping)?|reveal(?:s|ing)?)'
            r'|peek(?:s|ing)?\s+(?:out\s+)?(?:from\s+)?(?:under|beneath|through)\s+(?:her|his|their|the)\s+(?:top|shirt|skirt|dress|clothing|garment|lingerie|bra|robe|jacket|coat)'
            r')\b',
            action_only_06_txt,
        )
    )
    allow_crowd_06 = bool(extra_tags_06) or bool(
        re.search(
            r'(?i)\b(?:crowd|audience|spectators|statister|background\s+extras|bar/tavern\s+patrons|city\s+pedestrians|studio\s+audience|group\s+participants|publik|åskådare|folkmassa)\b',
            str(user_scene_input or ''),
        )
    )
    if tail_ctx:
        tail_ctx = _scrub_director_vlm_refusal_and_crowd(
            tail_ctx,
            user_scene_input=user_scene_input,
            has_posture_or_garment_trans=bool(wants_dynamic_vertical_choreo_06 or wants_garment_dynamics_06 or is_pose_bridge_06),
            use_framing_follow=bool(requires_framing_follow_06),
            allow_crowd=allow_crowd_06,
            is_indoor=is_indoor_06,
        )
    is_closeup_framing_06 = (
        _is_closeup_face_framing_06(camera_zoom, user_scene_input, raw)
        and (not wants_dynamic_vertical_choreo_06)
        and (not wants_garment_dynamics_06)
    )
    outfit_lock_tag = (
        'tight close-up facial framing and surface detail continuity'
        if is_closeup_framing_06 else (
            'anatomical proportions and skin continuity'
            if wants_undress_or_erotic_06 else (
                'outfit design and fabric colors'
                if wants_garment_dynamics_06 else
                'outfit continuity'
            )
        )
    )
    if is_non_human_06:
        id_lock_phrase = f'keeping {face_desc_tag}'
    elif has_dual_subj_06:
        id_lock_phrase = f'keeping both characters\' distinct facial identities, species anatomy, and {outfit_lock_tag}'
    else:
        id_lock_phrase = f'keeping {subj_poss} exact facial identity, {face_desc_tag}, hair color and style, and {outfit_lock_tag}'
    rear_id_lock_phrase = (
        f'keeping {face_desc_tag}'
        if is_non_human_06 else (
            f'keeping both characters\' distinct hairstyle silhouettes, body proportions, and {outfit_lock_tag}'
            if has_dual_subj_06 else
            f'keeping {subj_poss} exact hairstyle silhouette, hair color, head-to-body proportions, and {outfit_lock_tag}'
        )
    )
    rear_silhouette_lock = (
        fem_face_lock
        if is_non_human_06 else (
            f' Preserve both characters\' distinct hairstyle silhouettes, hair colors, skin tones, and natural 3D body proportions from Frame 0{cam_lock_clause} as they turn or angle naturally without forcing front-facing eye contact or merging faces.'
            if has_dual_subj_06 else
            f' Preserve {subj_poss} unified head-to-body proportions, hairstyle silhouette, hair color, and {outfit_lock_tag} from Frame 0{cam_lock_clause}.'
        )
    )
    def _build_window_continuity_footer(win_has_extras: bool, win_scale_mode: str, win_framing_follow: bool = False, win_rear_view: bool = False, win_is_vocal: bool = False, win_has_locomotion: bool = False) -> str:
        if win_scale_mode in ('exterior_vehicle_or_aerial', 'environment_cutaway'):
            return (
                '\n[Continuity, Single-Take Window Lock & Exterior Geometry]\n'
                'Render this scene as one coherent unbroken camera take with zero mid-window jump cuts, preserving consistent visual medium, lighting, and solid enclosed exterior vehicle and environment proportions moving smoothly forward without floating limbs or exposed human body parts.'
            )
        eff_id_lock = rear_id_lock_phrase if win_rear_view else id_lock_phrase
        eff_face_lock = rear_silhouette_lock if win_rear_view else fem_face_lock
        is_spoken_only_06 = bool(is_speech_perf and not has_explicit_singing_06)
        eff_vocal_clause = (
            (
                'delivering the spoken dialogue naturally while maintaining 3D rear-view body continuity'
                if is_spoken_only_06 else
                'performing expressive rear-view body performance synchronized with continuous studio vocals'
            )
            if win_rear_view else (
                (
                    'articulating the spoken dialogue with natural syllable-accurate lip-sync, active lower-jaw motion, and subtle close-up facial micro-movements'
                    if is_spoken_only_06 else
                    'performing natural open-mouth vocal lip-sync, active lower-jaw articulation, and subtle expressive close-up facial micro-movements'
                )
                if is_closeup_framing_06 else (
                    'articulating the spoken dialogue with natural syllable-accurate lip-sync, active lower-jaw motion, and natural body posture'
                    if is_spoken_only_06 else
                    'performing natural open-mouth vocal lip-sync, active lower-jaw articulation, and expressive body performance'
                )
            )
        )
        loco_heading_guard = (
            ' Keep body, stride, and travel heading aligned naturally forward in the true direction of movement — never walking, running, or riding backwards.'
            if win_has_locomotion else
            ''
        )
        if has_dual_subj_06 and win_has_extras:
            w_subj_lock = 'Keep all foreground main characters distinct alongside the coherent background extras (statister)'
        elif has_dual_subj_06 and (has_slot5_ref_06 or wants_dynamic_vertical_choreo_06):
            w_subj_lock = 'Keep both foreground characters distinct in identity and proportions as they move naturally through the scene'
        elif has_dual_subj_06:
            w_subj_lock = 'Maintain both distinct foreground main characters in clear focus at natural matching scale'
        elif win_has_extras:
            w_subj_lock = 'Maintain the foreground protagonist in clear focus while preserving coherent background extras (statister)'
        else:
            w_subj_lock = 'Maintain one single solitary foreground subject in frame without unrequested background people'
        if is_multi_cut_06:
            return (
                f'\n[Continuity, Single-Take Window Lock, Subject Identity & Vocal Performance]\nRender this scene as one coherent unbroken camera take with zero mid-window jump cuts while keeping {ref_subj_lbl} {eff_id_lock} consistent with {ref_pic_lbl} and {eff_vocal_clause}.{eff_face_lock}{loco_heading_guard}'
                if win_is_vocal else
                f'\n[Continuity, Single-Take Window Lock, Subject Identity & Morphology]\nRender this scene as one coherent unbroken camera take with zero mid-window jump cuts. {w_subj_lock} {eff_id_lock} consistent with {ref_pic_lbl} with zero spoken dialogue or vocals.{eff_face_lock}{loco_heading_guard}'
            )
        if is_one_shot_06:
            return (
                f'\n[Continuity, Continuous One-Shot Journey, Subject Identity & Vocal Lock]\nContinuous unbroken single-take tracking camera following {ref_subj_lbl} seamlessly through the evolving spatial journey without hard cuts while {eff_vocal_clause}.{eff_face_lock}{loco_heading_guard} Keep {eff_id_lock} consistent with {ref_pic_lbl}.'
                if win_is_vocal else
                f'\n[Continuity, Continuous One-Shot Journey, Subject Identity & Proportion Lock]\nContinuous unbroken single-take tracking camera following {ref_subj_lbl} seamlessly through the evolving spatial journey without hard cuts. {w_subj_lock} {eff_id_lock} consistent with {ref_pic_lbl} throughout every second in quiet silence.{eff_face_lock}{loco_heading_guard}'
            )
        if allow_camera_movement:
            cam_face_clause = (
                f'{eff_id_lock} while {eff_vocal_clause}'
                if (win_rear_view or win_has_locomotion) else
                'facing the camera lens with natural open-mouth lip-sync and jaw articulation'
            )
            cam_hdr_lbl = '3D Body Continuity & Vocal Lock' if (win_rear_view or win_has_locomotion) else 'Front-Facing, Anatomy & Lip-Sync Lock'
            scale_lock_tok = 'tight close-up facial scale' if is_closeup_framing_06 else 'subject anatomy, head-to-body scale'
            return (
                f'\n[Continuity, Intentional Camera Trajectory, {cam_hdr_lbl}]\nContinuous single-take cinema camera following the requested camera movement smoothly. {w_subj_lock} {cam_face_clause}.{eff_face_lock}{loco_heading_guard} Keep {scale_lock_tok}, surface tone, color grading, and {bg_env_label} locked to {ref_pic_lbl}.'
                if win_is_vocal else
                f'\n[Continuity, Intentional Camera Trajectory, Subject Identity & Proportion Lock]\nContinuous single-take cinema camera executing the requested camera movement smoothly. {w_subj_lock} {eff_id_lock} consistent with {ref_pic_lbl} throughout every second.{eff_face_lock}{loco_heading_guard}'
            )
        dyn_surface_lbl = 'natural surface dynamics' if is_non_human_06 else 'natural garment dynamics'
        outfit_footer_clause = 'natural coat and surface details' if is_non_human_06 else ('outfit design and fabric colors' if wants_garment_dynamics_06 else 'outfit proportions')
        if has_slot5_ref_06:
            clean_face_ref = re.sub(r'\s+at\s+a\s+constant\s+camera\s+distance', '', eff_face_lock)
            return (
                f'\n[Continuity & Reference-Matched Motion]\nAdaptive cinema camera following the prompted choreography, camera viewpoints, and {dyn_surface_lbl}. {w_subj_lock}, {eff_id_lock} consistent with {ref_pic_lbl}, while {eff_vocal_clause}.{clean_face_ref}{loco_heading_guard}'
                if win_is_vocal else
                f'\n[Continuity & Reference-Matched Motion]\nAdaptive cinema camera following the prompted choreography, camera viewpoints, and framing transitions naturally. {w_subj_lock}, {eff_id_lock} consistent with {ref_pic_lbl}.{clean_face_ref}{loco_heading_guard}'
            )
        if win_framing_follow:
            fem_face_follow = re.sub(r'\s+at\s+a\s+constant\s+camera\s+distance', '', eff_face_lock)
            return (
                f'\n[Continuity, Smooth Framing Follow & Vocal Lock]\nFluid single-take camera following {ref_subj_lbl}\'s natural motion and {dyn_surface_lbl}. {w_subj_lock}, {eff_vocal_clause}.{fem_face_follow}{loco_heading_guard} Keep {outfit_footer_clause}, lighting, and {bg_env_label} consistent with {ref_pic_lbl}.'
                if win_is_vocal else
                f'\n[Continuity & Smooth Framing Follow]\nFluid single-take camera following {ref_subj_lbl}\'s natural motion and {dyn_surface_lbl}. {w_subj_lock}, {eff_id_lock} consistent with {ref_pic_lbl}.{fem_face_follow}{loco_heading_guard}'
            )
        if is_closeup_framing_06:
            return (
                f'\n[Continuity, Constant Close-Up Framing, Facial Scale & Lip-Sync Lock]\nStatic locked-off camera on a heavy tripod maintaining the exact tight close-up facial framing, camera distance, and lens focal length of {ref_pic_lbl} from start to finish (face and head only, zero zoom-out to torso or full body). {w_subj_lock} at the exact close-up facial crop of {ref_pic_lbl} {eff_vocal_clause}.{eff_face_lock} Keep facial structure, close-up facial scale, surface details, lighting, and {bg_env_label} locked to {ref_pic_lbl}.'
                if win_is_vocal else
                f'\n[Continuity, Constant Close-Up Framing, Subject Identity & Facial Scale Lock]\nStatic locked-off camera on a heavy tripod maintaining the exact tight close-up facial framing, camera distance, and lens focal length of {ref_pic_lbl} from start to finish (face and head only, zero zoom-out to torso or full body). {w_subj_lock} {eff_id_lock} at the exact close-up facial crop of {ref_pic_lbl} throughout every second.{eff_face_lock}'
            )
        posture_scale_clause = (
            f'at the exact constant camera distance of {ref_pic_lbl} while executing the prompted full-body choreography, 3D body rotation, vertical posture transitions, and {dyn_surface_lbl}'
            if (wants_dynamic_vertical_choreo_06 or wants_garment_dynamics_06 or win_rear_view) else
            f'at the exact camera distance and vertical proportions of {ref_pic_lbl}'
        )
        return (
            f'\n[Continuity, Constant Camera Distance, Full-Posture Scale & Lip-Sync Lock]\nStatic locked-off camera on a heavy tripod maintaining the exact constant camera distance and lens focal length of {ref_pic_lbl} from start to finish. {w_subj_lock} {posture_scale_clause} {eff_vocal_clause}.{eff_face_lock}{loco_heading_guard} Keep subject anatomy, {outfit_footer_clause}, head-to-body scale, surface tone, and {bg_env_label} locked to {ref_pic_lbl}.'
            if win_is_vocal else
            f'\n[Continuity, Constant Camera Distance, Subject Identity & Proportion Lock]\nStatic locked-off camera on a heavy tripod maintaining the exact constant camera distance and lens focal length of {ref_pic_lbl} from start to finish. {w_subj_lock} {eff_id_lock} {posture_scale_clause} throughout every second.{eff_face_lock}{loco_heading_guard}'
        )
    shot_matches = list(re.finditer('\\[Shot\\s*\\d+[^\\]]*\\]', narrative_body, flags=re.IGNORECASE))
    raw_bodies = []
    if len(shot_matches) >= 1:
        for (idx, m) in enumerate(shot_matches):
            start_pos = m.end()
            end_pos = shot_matches[idx + 1].start() if idx + 1 < len(shot_matches) else len(narrative_body)
            body = re.sub('\\s+', ' ', narrative_body[start_pos:end_pos]).strip()
            if body:
                raw_bodies.append(body)
    narrative_beats_06 = _split_general_narrative_beats(user_scene_input or narrative_body, target_wins, eff_cont_mode) if (is_one_shot_06 or is_multi_cut_06) else []
    if len(raw_bodies) < 2 and len(narrative_beats_06) >= 2:
        raw_bodies = []
        for b_info in narrative_beats_06:
            b_txt_item = str(b_info.get('text', '') or '').strip()
            if not is_ref2va:
                b_txt_item = re.sub(r'(?i)<Subject\s*1>', 'the primary subject', b_txt_item)
            if is_multi_cut_06 and bool(b_info.get('is_scene_cut', False)):
                b_txt_item = f'[SCENE CUT] {b_txt_item}'
            raw_bodies.append(b_txt_item)
    elif len(raw_bodies) == 0:
        clean_narr = re.sub('(?im)^\\s*BLOCK\\s*\\d+\\s*$', '', narrative_body).strip()
        clean_narr = re.sub('\\[Master Scene & Visual Theme\\]', '', clean_narr, flags=re.IGNORECASE).strip()
        paras = [p.strip() for p in re.split(r'\n\s*\n', clean_narr) if p.strip()]
        act_pat = r'(?i)(?:^\s*(?:a\s+sequence\s+starting|at\s+the\s+midpoint|from\s+00:|at\s+00:|in\s+shot\s+\d|then\s+she|then\s+he|suddenly)|\b(?:sequence\s+starting\s+with|midpoint\s+of\s+the\s+sequence|initiates\s+a\s+sudden|explosively\s+swinging)\b)'
        static_ps = [p for p in paras if not re.search(act_pat, p)]
        action_ps = [p for p in paras if re.search(act_pat, p)]
        if static_ps and action_ps:
            if not master_theme:
                static_sents = [s.strip() for s in re.split('(?<=[.!?])\\s+', re.sub(r'\s+', ' ', ' '.join(static_ps)).strip()) if s.strip()]
                master_theme = ' '.join(static_sents[:3]).strip()
                if len(master_theme) > 380:
                    master_theme = master_theme[:380].rsplit('.', 1)[0].strip() + '.'
            clean_narr = ' '.join(action_ps)
        _d_shield_map_06 = {}
        def _shield_d_06(m_ds):
            tok_ds = f'__EZD_SHIELD_{len(_d_shield_map_06)}__'
            _d_shield_map_06[tok_ds] = m_ds.group(0)
            return tok_ds
        clean_narr_shielded = re.sub(r'(?is)<d>.*?</d>', _shield_d_06, re.sub('\\s+', ' ', clean_narr))
        raw_sents = [s.strip() for s in re.split('(?<=[.!?])\\s+', clean_narr_shielded) if s.strip()]
        sents = []
        for rs_i in raw_sents:
            for k_ds, v_ds in _d_shield_map_06.items():
                if k_ds in rs_i:
                    rs_i = rs_i.replace(k_ds, v_ds)
            sents.append(rs_i)
        if len(sents) >= target_wins and target_wins > 3:
            raw_bodies = []
            for s_idx in range(target_wins):
                c_start = int(round(s_idx * len(sents) / float(target_wins)))
                c_end = int(round((s_idx + 1) * len(sents) / float(target_wins)))
                raw_bodies.append(' '.join(sents[c_start:max(c_start + 1, c_end)]))
        elif len(sents) >= 3:
            mid_idx = next((i for (i, s) in enumerate(sents) if i > 0 and re.search(r'(?i)\b(?:at\s+the\s+midpoint|midpoint\s+of\s+the\s+sequence|initiates\s+a\s+sudden|suddenly)\b', s)), None)
            if mid_idx is not None and mid_idx < len(sents) - 1:
                if len(sents) - mid_idx >= 3:
                    raw_bodies = [' '.join(sents[:mid_idx]), ' '.join(sents[mid_idx:-1]), sents[-1]]
                else:
                    raw_bodies = [' '.join(sents[:mid_idx]), sents[mid_idx], ' '.join(sents[mid_idx + 1:])]
            else:
                c1 = max(1, len(sents) // 3)
                c2 = max(c1 + 1, 2 * len(sents) // 3)
                raw_bodies = [' '.join(sents[:c1]), ' '.join(sents[c1:c2]), ' '.join(sents[c2:])]
        elif len(sents) == 2:
            raw_bodies = [sents[0], sents[1]]
        else:
            raw_bodies = [clean_narr or raw]
    def _strip_dialogue_for_silent_continuation_06(txt_s: str) -> str:
        out_s = str(txt_s or '')
        if not out_s:
            return ''
        out_s = re.sub(r'(?is)<d>.*?</d>', '', out_s)
        out_s = re.sub(r'(?i)</?d>', '', out_s)
        out_s = re.sub(r'["“”«»„「『][^"“”«»„「』\n]*["“”«»”」』]', '', out_s)
        out_s = re.sub(
            r'(?i)(?:,?\s+|\s+)(?:as|while|and)\s+(?:(?:she|he|they|<subject\s*\d+>|<main_subject\s*\d+>|the\s+[\w\-]+)\s+)?'
            r'(?:(?:softly|quietly|gently|calmly|breathily|barely\s+audibly|warmly|tenderly)\s+)*'
            r'(?:whispers?|murmurs?|speaks?|says?|asks?|adds?|utters?|replies?|mutters?|tells?|answers?)\b[^.!?;]*',
            '',
            out_s,
        )
        out_s = re.sub(
            r'(?i)\b(?:she|he|they|<subject\s*\d+>|<main_subject\s*\d+>)\s+'
            r'(?:(?:softly|quietly|gently|calmly|breathily|warmly|tenderly)\s+)*'
            r'(?:whispers?|murmurs?|speaks?|says?|asks?|adds?|utters?|replies?|mutters?|tells?|answers?)\b[^.!?;]*',
            '',
            out_s,
        )
        out_s = re.sub(r'(?i)\b(?:in\s+a\s+(?:barely\s+audible|soft|quiet|low|gentle)\s+voice)\b\s*,?', '', out_s)
        out_s = re.sub(r'\s{2,}', ' ', re.sub(r',\s*,+', ', ', out_s)).strip(' ,;:-')
        return out_s

    def _synthesize_terminal_state_continuation_shot_06(prev_shot_body: str, next_shot_num: int) -> str:
        one_time_setup_06 = re.compile(
            r'(?i)\b(?:'
            r'unbox(?:es|ed|ing)?|unpack(?:s|ed|ing)?|unwrap(?:s|ped|ping)?'
            r'|open(?:s|ed|ing)?\s+(?:up\s+)?(?:a\s+|an\s+|the\s+|her\s+|his\s+|their\s+)?(?:[a-z\-]+\s+){0,2}(?:box|package|parcel|case|pouch|bag|container|drawer)'
            r'|(?:takes?|taking|pulls?|pulling|lifts?|lifting|draws?|drawing|extracts?|extracting|retrieves?|retrieving)\s+(?:it\s+)?out(?:\s+of\b)?'
            r'|(?:takes?|taking|slips?|slipping|strips?|stripping|peels?|peeling)\s+off\s+(?:her|his|their|the)\b'
            r'|(?:pulls?|pulling|slides?|sliding|pushes?|pushing|drops?|dropping)\s+down\s+(?:her|his|their|the)\s+(?:[a-z\-]+\s+){0,3}(?:panties|underwear|briefs|thong|shorts|skirt|pants|trousers|leggings|tights|bottoms)'
            r'|removes?\s+(?:her|his|their|the)\s+(?:[a-z\-]+\s+){0,3}(?:panties|underwear|briefs|thong|shorts|skirt|pants|trousers|top|shirt|bra|dress|clothing|garments?)'
            r')\b'
        )
        prev_visual_only = _strip_dialogue_for_silent_continuation_06(prev_shot_body)
        prev_sents = [ps.strip() for ps in re.split(r'(?<=[.!?])\s+', prev_visual_only) if ps.strip()]
        kept_clauses = []
        for ps in prev_sents:
            for cl in re.split(r'(?:;\s*|\s*,\s*(?=(?:then|before|after|unboxing|unpacking|opening|taking\s+out|pulling\s+out|lifting\s+out|taking\s+off|pulling\s+down|removing)\b))', ps):
                if one_time_setup_06.search(cl):
                    continue
                cl_norm = re.sub(
                    r'(?i)\bturns?\s+180[-\s°]*(?:degrees?|deg|grader)?(?:\s+away\s+from\s+(?:the\s+)?camera)?\b',
                    'remains turned 180 degrees away from the camera in rear-view',
                    cl.strip(' ,;'),
                )
                if cl_norm and len(cl_norm) >= 12:
                    kept_clauses.append(cl_norm)
        rear_hold = _text_requests_turn_or_rear_06(prev_shot_body)
        orient_anchor = 'remaining turned 180 degrees away from the camera in rear-view' if rear_hold else 'maintaining the established posture and orientation'
        tail_action = kept_clauses[-1] if kept_clauses else f'{ref_subj_lbl} sustains natural, evolving physical movement with coherent rhythm and weight shifts'
        if tail_action and tail_action[-1] not in '.!?':
            tail_action += '.'
        return f'Continuing organically from the terminal posture of Shot {next_shot_num - 1} ({orient_anchor}), {tail_action}'
    orig_shot_count = len(raw_bodies)
    if raw_bodies:
        if len(raw_bodies) >= 2:
            while len(raw_bodies) < target_wins:
                prev_b = re.sub(r'(?i)^\s*\[\s*SCENE[\s_-]*CUT\s*\]\s*', '', raw_bodies[-1]).strip()
                next_win_num = len(raw_bodies) + 1
                raw_bodies.append(_synthesize_terminal_state_continuation_shot_06(prev_b, next_win_num))
            if len(raw_bodies) > target_wins:
                merged_bodies = []
                for w_i in range(target_wins):
                    b_start = (w_i * len(raw_bodies)) // target_wins
                    b_end = max(b_start + 1, ((w_i + 1) * len(raw_bodies)) // target_wins)
                    merged_bodies.append(' '.join(raw_bodies[b_start:b_end]))
                raw_bodies = merged_bodies
            else:
                raw_bodies = raw_bodies[:target_wins]
        else:
            primary_shot_body = raw_bodies[0]
            if target_wins <= 1:
                raw_bodies = [primary_shot_body]
            else:
                d_spans = list(re.finditer(r'(?is)<d>.*?</d>', primary_shot_body))
                if len(d_spans) >= 2:
                    # Distribute distinct <d> beats cleanly across windows instead of cloning all lines into every window
                    vis_base = _strip_dialogue_for_silent_continuation_06(primary_shot_body) or primary_shot_body
                    raw_bodies = []
                    for w_i in range(target_wins):
                        if w_i < len(d_spans):
                            d_tok = d_spans[w_i].group(0).strip()
                            if w_i == 0:
                                raw_bodies.append(f'{vis_base.rstrip(". ")}. {ref_subj_lbl} speaks naturally, {d_tok}.')
                            else:
                                raw_bodies.append(f'Continuing organically from Shot {w_i}, {ref_subj_lbl} speaks naturally, {d_tok}.')
                        else:
                            prev_b = re.sub(r'(?i)^\s*\[\s*SCENE[\s_-]*CUT\s*\]\s*', '', raw_bodies[-1]).strip()
                            raw_bodies.append(_synthesize_terminal_state_continuation_shot_06(prev_b, w_i + 1))
                else:
                    # Keep the single <d> dialogue beat strictly in Window 0; synthesize silent visual continuations for W1..WN
                    raw_bodies = [primary_shot_body]
                    while len(raw_bodies) < target_wins:
                        prev_b = re.sub(r'(?i)^\s*\[\s*SCENE[\s_-]*CUT\s*\]\s*', '', raw_bodies[-1]).strip()
                        raw_bodies.append(_synthesize_terminal_state_continuation_shot_06(prev_b, len(raw_bodies) + 1))
    # Final cross-window <d> deduplication guard: never repeat the exact same spoken <d> line across consecutive/padded windows
    if len(raw_bodies) >= 2:
        seen_d_norms_06 = set()
        for w_dedup_i in range(len(raw_bodies)):
            w_txt_d = str(raw_bodies[w_dedup_i] or '')
            d_hits_w = list(re.finditer(r'(?is)<d>(?:\s*\[[^\]]+\]\s*)?(.*?)</d>', w_txt_d))
            if not d_hits_w:
                continue
            all_dups_w = True
            for m_dh in d_hits_w:
                norm_dl = re.sub(r'\W+', ' ', str(m_dh.group(1) or '')).strip().lower()
                if norm_dl and norm_dl not in seen_d_norms_06:
                    all_dups_w = False
                    seen_d_norms_06.add(norm_dl)
            if all_dups_w:
                cleaned_dup_w = _strip_dialogue_for_silent_continuation_06(w_txt_d)
                raw_bodies[w_dedup_i] = cleaned_dup_w or f'Continuing organically from Shot {w_dedup_i}, {ref_subj_lbl} sustains natural silent physical motion.'
    if is_multi_cut_06 and len(raw_bodies) >= 2 and len(narrative_beats_06) == len(raw_bodies):
        if not any(re.search(r'(?i)\[\s*(?:SCENE[\s_-]*CUT|HARD[\s_-]*CUT|SMASH[\s_-]*CUT|MATCH[\s_-]*CUT)\s*\]|\beditorial\s+scene\s+cut\b', b_s) for b_s in raw_bodies[1:]):
            for b_i, b_info in enumerate(narrative_beats_06):
                if b_i >= 1 and bool(b_info.get('is_scene_cut', False)):
                    raw_bodies[b_i] = f"[SCENE CUT] {raw_bodies[b_i].lstrip()}"
    concise_id_theme = master_theme.strip()

    dolly_drift_pat = (
        r'(?i)(?<!without\s)(?<!unrequested\s)(?<!no\s)(?<!zero\s)\b(?:slowly\s+drifting\s+in\s+a\s+dolly-in\s+motion|dolly-in\s+motion|dolly-in|push-in|zoom-in|zooming\s+in|zooms?\s+in|anamorphic\s+push-in|camera\s+(?:pushes|moves|glides|drifts)\s+(?:closer|in|toward))\b'
        if is_closeup_framing_06 else
        r'(?i)(?<!without\s)(?<!unrequested\s)(?<!no\s)(?<!zero\s)\b(?:steady\s+85mm\s+portrait\s+lens(?:\s+at\s+f/1\.4)?\s+slowly\s+drifting\s+in\s+a\s+dolly-in\s+motion|slowly\s+drifting\s+in\s+a\s+dolly-in\s+motion|dolly-in\s+motion|dolly-in|push-in|zoom-in|zooming\s+in|zooms?\s+in|anamorphic\s+push-in|85mm\s+portrait\s+lens(?:\s+at\s+f/1\.4)?|85mm\s+medium\s+close-up\s+portrait\s+framing|waist-up\s+medium\s+portrait\s+camera|extreme\s+macro\s+close-up|extreme\s+close-up|tight\s+close-up(?:\s+portrait)?|macro\s+close-up|medium\s+close-up\s+portrait|close-up\s+portrait(?:\s+framing)?|close-up\s+on\s+(?:<subject\s*1>|her|his|the)\s+(?:face|lips|mouth|eyes)|camera\s+(?:pushes|moves|glides|drifts)\s+(?:closer|in|toward))\b'
    )
    if (not allow_camera_movement) and (not has_slot5_ref_06):
        master_theme = re.sub(dolly_drift_pat, f'steady locked-off camera at the exact constant shot distance of {ref_pic_lbl}', master_theme)
        concise_id_theme = re.sub(dolly_drift_pat, f'steady locked-off camera at the exact constant shot distance of {ref_pic_lbl}', concise_id_theme)
    if tier_low_extract == 'sfw':
        master_theme = _scrub_unrequested_genital_hallucinations(master_theme, '')
        concise_id_theme = _scrub_unrequested_genital_hallucinations(concise_id_theme, '')
    # Unconditionally scrub <d> dialogue tags and quoted speech from [Master Scene & Visual Theme] so dialogue NEVER bleeds into every window
    def _scrub_theme_spoken_leak_06(th_s: str) -> str:
        if not th_s:
            return th_s
        out_th = re.sub(r'(?is)<d>.*?</d>', '', th_s)
        out_th = re.sub(r'(?i)</?d>', '', out_th)
        out_th = re.sub(r'["“”«»][^"“”«»\n]*["“”«»]', '', out_th)
        out_th = re.sub(
            r'(?i)(?:,?\s+|\s+)(?:as|while|and)\s+(?:(?:she|he|they|<subject\s*\d+>|<main_subject\s*\d+>|the\s+[\w\-]+)\s+)?'
            r'(?:softly\s+|quietly\s+|gently\s+|calmly\s+|breathily\s+)?'
            r'(?:whispers?|murmurs?|speaks?|says?|utters?|replies?|mutters?)\b[^.!?]*',
            '',
            out_th,
        )
        return re.sub(r'\s{2,}', ' ', out_th).strip(' ,;:-')
    master_theme = _scrub_theme_spoken_leak_06(master_theme)
    concise_id_theme = _scrub_theme_spoken_leak_06(concise_id_theme)
    _style_low_th_06 = str(style_target or '').strip().lower()
    if bool(is_stylized_2d_06 or _style_low_th_06 in ('semi-real', 'semi_real', 'semireal', 'anime', 'cartoonish', '2d', 'illustration', 'stylized', 'painterly')):
        _style_rep_th_06 = 'refined semi-real stylized' if 'semi' in _style_low_th_06 else 'clean stylized'
        _photo_th_pat_06 = r'(?i)\b(?:hyper[-\s]?realistic|photorealistic|authentic\s+epidermal\s+micro-texture|visible\s+(?:human\s+)?skin\s+pores|authentic\s+(?:human\s+)?skin\s+pores)\b'
        master_theme = re.sub(_photo_th_pat_06, _style_rep_th_06, master_theme)
        concise_id_theme = re.sub(_photo_th_pat_06, _style_rep_th_06, concise_id_theme)
    if is_vocal_perf:
        lip_rep_phrase = 'expressive parted lips and active jaw articulation speaking the dialogue with natural lip-sync' if is_speech_perf else 'expressive parted lips singing the lead vocals with natural lip-sync articulation'
        master_theme = re.sub(r'(?i)\b(?:a\s+)?(?:firmly\s+|tightly\s+)?closed\s+(?:mouth|lips)(?:\s+and\s+a\s+(?:fierce|serene)\s+silent\s+expression)?\b', lip_rep_phrase, master_theme)
        concise_id_theme = re.sub(r'(?i)\b(?:a\s+)?(?:firmly\s+|tightly\s+)?closed\s+(?:mouth|lips)(?:\s+and\s+a\s+(?:fierce|serene)\s+silent\s+expression)?\b', lip_rep_phrase, concise_id_theme)

    stance_low_06 = str(subject_stance_posture or '').strip().lower()
    has_explicit_stance_06 = bool(stance_low_06) and not stance_low_06.startswith('auto')
    wants_kneeling_06 = stance_low_06.startswith('kneeling_crouching') or (
        is_locked_stage_06
        and bool(re.search(r'(?i)\b(?:staged\s+kneeling\s+or\s+crouching|kneels?|kneeling|crouches?|crouching|squats?|squatting|på\s+huk|hukar|hukande|knäböj(?:er|ande)?|på\s+knä)\b', combined_06_txt))
    )
    prompted_follow_win_idx_06 = None
    win0_starts_low_06 = bool(_DIRECTOR_LOWERED_POSTURE_PAT.search(str(raw_bodies[0] or '')) and not re.search(r'(?i)\b(?:stands?\s+upright|standing\s+upright|stands?\s+tall)\b', str(raw_bodies[0] or ''))) if raw_bodies else False
    for (w_scan_i, w_scan_txt) in enumerate(raw_bodies):
        if w_scan_i >= 1 and prompted_follow_win_idx_06 is None and (not win0_starts_low_06) and _DIRECTOR_LOWERED_POSTURE_PAT.search(str(w_scan_txt or '')):
            prompted_follow_win_idx_06 = w_scan_i
    eff_requires_follow_06 = bool(requires_framing_follow_06 or (prompted_follow_win_idx_06 is not None))
    eff_min_follow_idx_06 = min_pose_bridge_idx_06 if requires_framing_follow_06 else (int(prompted_follow_win_idx_06) if prompted_follow_win_idx_06 is not None else 0)

    if master_theme:
        master_theme = _scrub_director_vlm_refusal_and_crowd(
            master_theme,
            user_scene_input=user_scene_input,
            has_posture_or_garment_trans=bool(wants_dynamic_vertical_choreo_06 or wants_garment_dynamics_06 or is_pose_bridge_06),
            use_framing_follow=bool(eff_requires_follow_06),
            allow_crowd=allow_crowd_06,
            is_indoor=is_indoor_06,
        )
    if concise_id_theme:
        concise_id_theme = _scrub_director_vlm_refusal_and_crowd(
            concise_id_theme,
            user_scene_input=user_scene_input,
            has_posture_or_garment_trans=bool(wants_dynamic_vertical_choreo_06 or wants_garment_dynamics_06 or is_pose_bridge_06),
            use_framing_follow=bool(eff_requires_follow_06),
            allow_crowd=allow_crowd_06,
            is_indoor=is_indoor_06,
        )

    def _sanitize_upright_eye_level_action(txt_in: str, shot_idx: int = 0) -> str:
        s = _scrub_unrequested_genital_hallucinations(txt_in, '') if tier_low_extract == 'sfw' else str(txt_in or '')
        s = _scrub_director_vlm_refusal_and_crowd(
            s,
            user_scene_input=user_scene_input,
            has_posture_or_garment_trans=bool(wants_dynamic_vertical_choreo_06 or wants_garment_dynamics_06 or is_pose_bridge_06),
            use_framing_follow=bool(eff_requires_follow_06 and shot_idx >= eff_min_follow_idx_06),
            allow_crowd=allow_crowd_06,
            is_indoor=is_indoor_06,
        )
        explicit_hard_cut_06 = bool(is_multi_cut_06 and shot_idx >= 1 and re.search(r'(?i)(?:\[\s*(?:HARD[\s_-]*CUT|SMASH[\s_-]*CUT|MATCH[\s_-]*CUT)\s*\]|\bsmash\s+cut\s+to\b|\bmatch\s+cut\s+to\b|\bhard\s+cut\s+to\b)', s))
        preserve_cut_marker = bool(explicit_hard_cut_06 or (is_multi_cut_06 and shot_idx >= 1 and re.search(r'(?i)(?:\[\s*SCENE[\s_-]*CUT\s*\]|\beditorial\s+scene\s+cut\b|\bcuts?\s+to\b)', s)))
        s = re.sub(r'(?i)\[\s*(?:SCENE[\s_-]*CUT|HARD[\s_-]*CUT|SMASH[\s_-]*CUT|MATCH[\s_-]*CUT)\s*\]\s*', '', s)
        s = re.sub(r'(?i)^\s*Cutting\s+to\s+a\s+new\s+cinematic\s+angle[^:.\n]*:\s*', '', s)
        s = re.sub(r'(?i)^\s*(?:Following\s+an?\s+)?(?:editorial\s+scene\s+cut|sudden\s+cinematic\s+smash\s+cut|smash\s+cut|hard\s+cut|match\s+cut)\s*(?:to\b)?\s*[:,;\-]?\s*', '', s)
        s = re.sub(r'(?i)\bcinematic\s+anamorphic\s+multi-angle\s+editorial\s+framing\b', 'coherent single-take anamorphic framing', s)
        s = re.sub(r'(?i)\bacross\s+the\s+multi-scene\s+editorial\s+cinematography\b', 'throughout this single unbroken shot with zero internal jump cuts', s)
        s = re.sub(r'(?<=[a-z])\s+(Locked\s+to\s+|Captured\s+with\s+fluid\s+center-of-mass\s+framing\s+follow\s+)', r'. \1', s)
        s = re.sub(r'(?i)\s*(?:Locked\s+to|Captured\s+with\s+fluid\s+center-of-mass\s+framing\s+follow\s+from)\s+[^.]*\baesthetic(?:\s*\([^)]*\))?\.\s*', ' ', s)
        s = re.sub(r'(?i)\s*<Subject\s*1>\s+preserves\s+[^.]*\bzero\s+(?:hard\s+)?scene\s+cuts\.\s*', ' ', s)
        s = re.sub(r'(?i)\bFrom\s+the\s+first\s+frame\s+of\s+Shot\s+\d+,?\s*', '', s)
        s = re.sub(r'(?i)\bContinuing\s+seamlessly\s+from\s+the\s+final\s+frame\s+of\s+Shot\s+\d+(?:\s*\([^.\n]*?\))*,?\s*', '' if preserve_cut_marker else 'Continuing seamlessly in one unbroken take, ', s)
        s = re.sub(r'(?:\)\s*,\s*(?:<Subject\s*1>|the\s+primary\s+subject)\s*)+', ', ', s, flags=re.IGNORECASE)
        s = re.sub(r'[()]', '', s)
        s = re.sub(r'(?i)\bMaintaining\s+the\s+exact\s+[^,]+,\s*lighting,\s*and\s+original\s+style\s+of\s+Shot\s+\d+\s+with\s+zero\s+hard\s+cuts,?\s*', '', s)
        if shot_idx > 0 or wants_dynamic_vertical_choreo_06 or wants_garment_dynamics_06 or not is_locked_stage_06:
            s = re.sub(r'(?i)\bHer\s+left\s+hand\s+gently\s+touches\s+her\s+temple\s+while\s+her\s+right\s+arm\s+rests\s+near\s+her\s+hip,?\s*(?:posture\s+poised\s+and\s+slightly\s+coy)?[.,;]?\s*', '', s)
            s = re.sub(r'(?i)<Subject\s*1>\s+maintains\s+(?:her|his|their)\s+exact\s+initial\s+stance,?\s*clothing,?\s*and\s+framing[^.]*\.\s*', '', s)
        s = re.sub(r'(?i)\s*aligned\s+to\s+acoustic\s+vocal\s+envelope\s*\[[^\]]*\]', '', s)
        s = re.sub(r'(?i)\s*\[(?:\d+(?:\.\d+)?s-\d+(?:\.\d+)?s:[A-Z_]+(?:,\s*)?)+\]', '', s)
        s = re.sub(r'(?i)\bAct\s*\d+\s*\(\d+(?:\.\d+)?s\s*-\s*\d+(?:\.\d+)?s[^)]*\)\s*:\s*', '', s)
        s = re.sub(r'(?i)\b(?:at|from|after|until|up\s+to|around)\s+(?:\d+(?:\.\d+)?\s*(?:s|sec|seconds?)|event_[12])\s*(?:to\s+\d+(?:\.\d+)?\s*(?:s|sec|seconds?))?\s*,?\s*', '', s)
        if is_multi_cut_06:
            s = re.sub(r'(?i)\b(?:sudden\s+cinematic\s+smash\s+cut|secondary\s+rapid\s+cinematic\s+cut|smash\s+cut|jump\s+cut|hard\s+cut)\b', 'continuous unbroken motion', s)
        elif not has_slot5_ref_06:
            s = re.sub(r'(?i)\b(?:sudden\s+cinematic\s+smash\s+cut|secondary\s+rapid\s+cinematic\s+cut|smash\s+cut|jump\s+cut|scene\s+cut|cut\s+transition|cuts?\s+to|switches?\s+to)\b', 'continuous unbroken single-take motion', s)
        style_low_san_06 = str(style_target or '').strip().lower()
        is_non_photo_san_06 = bool(is_stylized_2d_06 or style_low_san_06 in ('semi-real', 'semi_real', 'semireal', 'anime', 'cartoonish', '2d', 'illustration', 'stylized', 'painterly'))
        if is_non_photo_san_06:
            style_rep_san_06 = 'refined semi-real stylized shading' if 'semi' in style_low_san_06 else 'clean stylized shading'
            s = re.sub(r'(?i)\b(?:hyper[-\s]?realistic|photorealistic|authentic\s+epidermal\s+micro-texture|visible\s+(?:human\s+)?skin\s+pores|authentic\s+(?:human\s+)?skin\s+pores)\b', style_rep_san_06, s)
        else:
            s = re.sub(r'(?i)\b(?:authentic|visible)\s+(?:human\s+)?skin\s+pores,?\s*', 'authentic epidermal micro-texture, ', s)
        if is_indoor_06:
            s = re.sub(
                r'(?i)\b(?:wind[-\s]?swept\s+hair(?:\s+motion|\s+movement)?|hair\s+blowing\s+in\s+the\s+wind|blowing\s+in\s+the\s+(?:cold\s+|icy\s+)?wind|fluid\s+hair\s+motion\s+in\s+the\s+wind|in\s+the\s+howling\s+wind|cold\s+wind\s+gusts|howling\s+wind\s+gusts)\b',
                'calm indoor air' if is_non_human_06 else 'settled indoor hair in calm studio air',
                s,
            )
        if shot_idx >= 1 and not re.search(r'(?i)\b(?:bun|updo|topknot|ponytail|knut|hästsvans)\b', str(user_scene_input or '')):
            s = re.sub(
                r'(?i),?\s*(?:with\s+)?(?:her|his|their)\s+hair\s+(?:tied|pulled|pinned|gathered|styled|swept)\s+(?:up\s+)?in(?:to)?\s+(?:a\s+)?(?:loose\s+|messy\s+|high\s+|low\s+|neat\s+|tight\s+)?(?:bun|ponytail|updo|topknot)',
                f', {subj_poss} hair flowing naturally as in {ref_pic_lbl}',
                s,
            )
        if shot_idx >= 1 and not re.search(r'(?i)\b(?:lace\s+gloves|fingerless\s+gloves|spetshandskar)\b', str(user_scene_input or '')):
            s = re.sub(
                r'(?i),?\s*(?:wearing\s+|with\s+)?(?:black\s+|sheer\s+|floral\s+)?(?:lace\s+)?fingerless\s+(?:lace\s+)?gloves|,?\s*(?:wearing\s+|with\s+)?(?:black\s+|sheer\s+)lace\s+gloves',
                '',
                s,
            )
        if is_vocal_perf and is_locked_stage_06 and is_pose_bridge_06 and shot_idx < min_pose_bridge_idx_06 and not allows_turn_or_rear_06 and not wants_forward_locomotion_06:
            s = re.sub(
                r'(?i)\b(?:turns?\s+around(?:\s+and\s+walks?\s+away)?|turning\s+around|spins?\s+around|spinning\s+around|twirls?(?:\s+around)?|twirling|pirouettes?|360[-\s]?degree|walks?\s+away(?:\s+from\s+(?:the\s+)?camera)?|walking\s+away(?:\s+from\s+(?:the\s+)?camera)?|with\s+(?:her|his|their)\s+back\s+(?:turned|to\s+the\s+camera)|from\s+behind|rear[-\s]?view|back\s+of\s+(?:her|his|their)\s+head)\b',
                f'remaining strictly facing the camera lens in the exact constant shot distance of {ref_pic_lbl}',
                s,
            )
        if (not allow_camera_movement) and (not has_slot5_ref_06) and not (eff_requires_follow_06 and shot_idx >= eff_min_follow_idx_06):
            s = re.sub(dolly_drift_pat, f'steady locked-off camera at the exact constant shot distance of {ref_pic_lbl}', s)
        if has_explicit_stance_06 and dir_auth_06.get('stance_conflict_pat') and dir_auth_06.get('stance_conflict_repl') and (shot_idx > 0 or stance_low_06.startswith('standing_upright')) and not (is_pose_bridge_06 and shot_idx >= min_pose_bridge_idx_06):
            s = re.sub(dir_auth_06['stance_conflict_pat'], dir_auth_06['stance_conflict_repl'], s)
        elif wants_kneeling_06 and shot_idx > 0 and not (is_pose_bridge_06 and shot_idx >= min_pose_bridge_idx_06):
            s = re.sub(
                r'(?i)\b(?:standing\s+in\s+a\s+wide(?:\s*,\s*grounded)?\s+combat\s+stance(?:\s+with\s+one\s+leg\s+raised)?|stands?\s+tall\s+and\s+upright|maintains?\s+(?:her|his|their)\s+grounded\s+stance|staying\s+upright(?:\s+in\s+frame)?)\b',
                'kneeling low on their knees in a grounded crouching posture on the ground',
                s,
            )
        shot_is_rear_06 = _shot_holds_rear_view_06(s) if allows_turn_or_rear_06 else False
        shot_has_dialogue_06 = bool(re.search(r'(?is)<d>\s*(?:\[[^\]]+\]\s*)?[^<]{1,}?</d>|["“”«»][^"“”«»\n]{2,}["“”«»]', s))
        shot_is_vocal_06 = bool(has_explicit_singing_06 or (is_speech_perf and shot_has_dialogue_06))
        if shot_is_vocal_06:
            if not shot_is_rear_06:
                lip_rep_s = 'expressive parted lips and active jaw articulation speaking the dialogue with natural lip-sync' if is_speech_perf else 'expressive parted lips singing the lead vocals with natural lip-sync articulation'
                m_br_06 = re.match(r'^(\s*Continuing\s+seamlessly\s+[^.,\n]{0,160},\s*)(.*)$', s, flags=re.IGNORECASE | re.DOTALL)
                if m_br_06:
                    br_p = re.sub(r'(?i)\bwithout\s+speaking(?:\s+or\s+singing)?\b', 'in quiet poise', m_br_06.group(1))
                    bd_p = re.sub(r'(?i)\b(?:a\s+)?(?:firmly\s+|tightly\s+)?closed\s+(?:mouth|lips)(?:\s+and\s+a\s+(?:fierce|serene)\s+silent\s+expression)?\b', lip_rep_s, m_br_06.group(2))
                    bd_p = re.sub(r'(?i)\b(?:in\s+silent\s+reverence|fierce\s+silent\s+expression|serene\s+silent\s+expression|silent\s+expression|without\s+speaking\s+or\s+singing)\b', lip_rep_s, bd_p)
                    s = f'{br_p}{bd_p}'
                else:
                    s = re.sub(r'(?i)\b(?:a\s+)?(?:firmly\s+|tightly\s+)?closed\s+(?:mouth|lips)(?:\s+and\s+a\s+(?:fierce|serene)\s+silent\s+expression)?\b', lip_rep_s, s)
                    s = re.sub(r'(?i)\b(?:in\s+silent\s+reverence|fierce\s+silent\s+expression|serene\s+silent\s+expression|silent\s+expression|without\s+speaking\s+or\s+singing)\b', lip_rep_s, s)
        elif is_speech_perf:
            s = re.sub(
                r'(?i)(?:,?\s+|\s+)(?:as|while)\s+(?:she|he|they|<subject\s*\d+>|<main_subject\s*\d+>|the\s+[\w\-]+)\s+'
                r'(?:softly\s+|quietly\s+|gently\s+|calmly\s+|breathily\s+)?'
                r'(?:whispers?|murmurs?|speaks?|says?|utters?|replies?|mutters?|sighs?\s+and\s+(?:says?|whispers?))'
                r'(?:\s+(?:softly|quietly|gently|aloud|to\s+[\w\s]+))?(?=[,.;:!?\)]|$)',
                '',
                s,
            )
            s = re.sub(
                r'(?i)\s*<Subject\s*1>\s+speaks\s+in\s+clear,\s*natural\s+[A-Za-z]+\s+with\s+syllable-accurate\s+open-mouth\s+lip-sync[^.]*\.?',
                '',
                s,
            )
        else:
            s = re.sub(r'(?i);?\s*(?:strictly\s+)?(?:zero|no)\s+(?:spoken\s+dialogue|human\s+voice|voiceover|narration|singing|vocals)[^.\n]*\.?', '', s)
        s = re.sub(r',\s*(?:the|a|an|in|into|out|to|of|and|with|at|on|from)\s*([.!?])', r'\1', s, flags=re.IGNORECASE)
        s = re.sub(r'\s{2,}', ' ', s).strip()
        if s and s[-1] not in '.!?':
            s = s.rstrip(',;:- ') + '.'
        if preserve_cut_marker:
            s = f"[{'HARD CUT' if explicit_hard_cut_06 else 'SCENE CUT'}] {s}"
        return s

    acts = []
    hair_motion_clause = 'natural organic surface and limb motion' if is_non_human_06 else ('settled indoor hair' if is_indoor_06 else 'natural hair movement')
    lead_id_clause = (
        f"the exact {dir_auth_06['matched_species'] or 'subject'} species morphology and proportions"
        if is_non_human_06 else (
            'both characters\' distinct facial identities and proportions'
            if has_dual_subj_06 else
            f'{subj_poss} {face_desc_tag} and anatomical proportions'
        )
    )
    posture_lock_clause = (
        'tight close-up facial framing'
        if is_closeup_framing_06 else (
            'subject anatomy'
            if (has_explicit_stance_06 or wants_dynamic_vertical_choreo_06 or wants_garment_dynamics_06 or is_non_human_06) else
            'posture framing'
        )
    )
    vocal_body_clause = (
        'subtle expressive close-up facial micro-movements'
        if is_closeup_framing_06 else (
            'active full-body choreography and expressive performance'
            if (wants_dynamic_vertical_choreo_06 or wants_garment_dynamics_06) else
            'expressive body performance'
        )
    )
    wants_room_or_outfit_swap = (not is_locked_stage_06) or wants_garment_dynamics_06 or bool(re.search(r'(?i)\b(?:changes?\s+(?:into|(?:her|his|their)\s+outfit|clothes|rooms?)|teleports?\s+to|cuts?\s+to\s+another\s+room)\b', str(user_scene_input or '')))
    surf_cont_lbl = 'natural coat and surface continuity' if is_non_human_06 else ('facial framing and surface continuity' if is_closeup_framing_06 else 'outfit continuity')
    attire_cont_lbl = 'natural coat and surface continuity' if is_non_human_06 else ('facial framing and surface continuity' if is_closeup_framing_06 else 'attire continuity')
    subj_id_lbl = 'species identity' if is_non_human_06 else 'character identity'
    if is_one_shot_06:
        env_garment_lock = f', and {subj_id_lbl} of {ref_pic_lbl} across the continuous camera journey' if wants_undress_or_erotic_06 else f', {subj_id_lbl}, and {surf_cont_lbl} of {ref_pic_lbl} across the continuous camera journey'
    elif is_multi_cut_06:
        env_garment_lock = f', and {subj_id_lbl} of {ref_pic_lbl}' if wants_undress_or_erotic_06 else f', {subj_id_lbl}, and {surf_cont_lbl} of {ref_pic_lbl}'
    else:
        env_garment_lock = '' if wants_room_or_outfit_swap else f', background environment, and {attire_cont_lbl} of {ref_pic_lbl}'
    if is_multi_cut_06:
        non_vocal_unified_lead = f'Single continuous unbroken shot for this scene preserving {lead_id_clause}{env_garment_lock} and {hair_motion_clause} in natural proportion.'
        unified_lead = (
            f'Single continuous unbroken shot for this scene preserving {lead_id_clause}{env_garment_lock} as {ref_subj_lbl} performs {vocal_action_gerund} with {vocal_body_clause}.'
            if is_vocal_perf else
            non_vocal_unified_lead
        )
    elif is_one_shot_06:
        non_vocal_unified_lead = f'Single continuous unbroken one-shot tracking take preserving {lead_id_clause}{env_garment_lock} and {hair_motion_clause} while gliding smoothly through the evolving environment.'
        unified_lead = (
            f'Single continuous unbroken one-shot tracking take preserving {lead_id_clause}{env_garment_lock} while following {ref_subj_lbl} smoothly through the evolving environment {vocal_action_gerund}.'
            if is_vocal_perf else
            non_vocal_unified_lead
        )
    elif allow_camera_movement:
        cam_lead_pose_clause = f'moves naturally {vocal_action_gerund}' if (allows_turn_or_rear_06 or wants_forward_locomotion_06) else f'faces the camera lens {vocal_action_gerund}'
        non_vocal_unified_lead = f'Single continuous unbroken shot maintaining the exact shading, lighting{env_garment_lock} while executing the requested camera movement smoothly with {lead_id_clause} and {hair_motion_clause} locked in proportion.'
        unified_lead = (
            f'Single continuous unbroken shot maintaining the exact shading, lighting{env_garment_lock} while executing the requested camera movement smoothly as {ref_subj_lbl} {cam_lead_pose_clause} with {vocal_body_clause}.'
            if is_vocal_perf else
            non_vocal_unified_lead
        )
    elif has_slot5_ref_06:
        non_vocal_unified_lead = f'Single continuous unbroken shot following the prompted choreography, natural 3D body orientations, lighting, and {posture_lock_clause}{env_garment_lock} while preserving {lead_id_clause} in natural proportion.'
        unified_lead = (
            f'Single continuous unbroken shot following the prompted choreography, natural 3D body orientations, and {bg_env_label}{env_garment_lock} as {ref_subj_lbl} performs {vocal_action_gerund} with {vocal_body_clause}.'
            if is_vocal_perf else
            non_vocal_unified_lead
        )
    else:
        non_vocal_unified_lead = f'Single continuous locked-off tripod shot maintaining the exact camera angle, lighting, {posture_lock_clause}{env_garment_lock} while keeping {lead_id_clause} locked in proportion.'
        unified_lead = (
            f'Single continuous locked-off tripod shot maintaining the exact camera angle, {bg_env_label}{env_garment_lock} as {ref_subj_lbl} performs {vocal_action_gerund} with {vocal_body_clause}.'
            if is_vocal_perf else
            non_vocal_unified_lead
        )
    non_vocal_pose_follow_lead = f'Single continuous unbroken shot maintaining the exact lens focal length, lighting, subject anatomy{env_garment_lock} while smoothly tilting and tracking {ref_subj_lbl}\'s shifting 3D center of mass with {lead_id_clause} locked in proportion.'
    pose_follow_unified_lead = (
        f'Single continuous unbroken shot maintaining the exact lens focal length, lighting, {bg_env_label}{env_garment_lock} while smoothly tilting and tracking {ref_subj_lbl}\'s shifting 3D center of mass as {ref_subj_lbl} performs {vocal_action_gerund} with active full-body choreography.'
        if is_vocal_perf else
        non_vocal_pose_follow_lead
    )
    exterior_unified_lead = 'Single continuous unbroken shot for this scene maintaining consistent visual medium, shading, coherent exterior vehicle and environment geometry, and smooth forward trajectory.'
    use_theme_full = concise_id_theme if concise_id_theme else master_theme
    compact_theme = (use_theme_full[:240].rsplit('.', 1)[0].strip() + '.') if len(use_theme_full) > 240 and '.' in use_theme_full[:240] else use_theme_full[:240].strip()
    cut_style_theme = _extract_cut_safe_style_anchor(use_theme_full)
    veh_desc_06 = ''
    veh_pat_06 = re.compile(
        r'(?i)\b((?:(?:sleek|armored|futuristic|vintage|rusted|chrome|matte[-\s]?black|jet[-\s]?black|obsidian|crimson|white|silver|metallic|cyberpunk|heavy|compact)\s+){1,4}'
        r'(?:hover[-\s]?car|spinner|sports\s+car|car|sedan|coupe|suv|truck|van|spaceship|starship|shuttle|aircraft|jet|helicopter|ship|vessel|mech))\b'
    )
    for b_scan in raw_bodies:
        m_v06 = veh_pat_06.search(str(b_scan or ''))
        if m_v06:
            veh_desc_06 = re.sub(r'\s+', ' ', m_v06.group(1)).strip()
            break
    win_extras_pat = re.compile(
        r'(?i)(?:<\s*extra\s*\d+\s*>|\b(?:crowds?|crowded|pedestrians?|bystanders?|passersby|patrons|studio\s+audience|background\s+extras|statister|people\s+(?:move|walk|in\s+the\s+background)|umbrellas\s+move\s+past|brawling\s+combatants)\b)'
    )
    seen_editorial_cut_06 = False
    n_win_bodies = max(1, len(raw_bodies))
    if tail_ctx and wants_garment_dynamics_06:
        tail_ctx = re.sub(
            r'(?i)(?:the\s+)?[^.;:\n]*?\b(?:wardrobe|outfit|clothing|attire|garments?|underwear|panties|lingerie|bra|crop\s+top|stockings|skirt|dress|shorts|jeans|pants)\b[^.;:\n]*?\bremains?\s+(?:100%\s+|strictly\s+|completely\s+)?(?:unchanged|untouched|static|fixed|intact)(?:\s+throughout\s+the\s+(?:entire\s+)?sequence)?',
            'Garment materiality and anatomical proportions remain consistent throughout the natural wardrobe transition',
            tail_ctx,
        )
        tail_ctx = re.sub(
            r'(?i)\b(?:no\s+clothing\s+(?:swaps?|changes?)(?:\s+or\s+exposure\s+changes?)?|zero\s+clothing\s+(?:swaps?|changes?)(?:\s+or\s+exposure\s+changes?)?|no\s+exposure\s+changes?)\b',
            'consistent fabric materiality and anatomical proportions',
            tail_ctx,
        )
    master_wardrobe_anchors_06 = []
    master_eyewear_anchors_06 = []
    if (not wants_garment_dynamics_06) and (not is_non_human_06):
        anchor_scan_src_06 = f"{master_theme}\n{raw_bodies[0] if raw_bodies else ''}\n{tail_ctx}"
        for m_eye_06 in re.finditer(r'(?i)\b((?:(?:round|thin[-\s]?rimmed|wire[-\s]?rimmed|thick[-\s]?rimmed|black|red|gold|silver|dark|tinted|rectangular|cat[-\s]?eye|oversized|clear)\s+){0,2}(?:eyeglasses|sunglasses|glasses|spectacles))\b', anchor_scan_src_06):
            eye_tok_06 = re.sub(r'\s+', ' ', m_eye_06.group(1)).strip()
            if eye_tok_06 and not any(eye_tok_06.lower() in ex.lower() or ex.lower() in eye_tok_06.lower() for ex in master_eyewear_anchors_06):
                master_eyewear_anchors_06.append(eye_tok_06)
        m_incl_06 = re.search(r'(?i)\b(?:all\s+)?(?:clothing|wardrobe|outfit|attire)\s*,?\s*including\s+(?:the\s+)?([^.;\n]+?)(?:,\s*remains?\b|\s+remains?\b|[.;\n])', tail_ctx or '')
        if m_incl_06:
            raw_items_06 = re.split(r'\s*,\s*(?:and\s+)?|\s+and\s+', m_incl_06.group(1))
            for it_raw in raw_items_06:
                it_c = re.sub(r'(?i)^(?:the|a|an|her|his|their)\s+', '', it_raw.strip(' ,.')).strip()
                if len(it_c) >= 4 and len(it_c) <= 56 and not any(it_c.lower() in ex.lower() or ex.lower() in it_c.lower() for ex in master_wardrobe_anchors_06):
                    master_wardrobe_anchors_06.append(it_c)
        if len(master_wardrobe_anchors_06) < 6:
            for m_garm_06 in re.finditer(
                r'(?i)\b((?:(?:cropped|black|white|red|blue|silver|gold|dark|sheer|lace|fishnet|mesh|leather|latex|vinyl|denim|pleated|mini|micro|tight|fitted|striped|graphic|skull|printed|matching|studded|high[-\s]?waisted|low[-\s]?rise|thigh[-\s]?high)\s+){1,3}'
                r'(?:t-shirt|tee|shirt|crop\s+top|halter\s+top|tank\s+top|bikini\s+top|bikini\s+bottoms?|bikini|top|blouse|choker|collar|necklace|harness|straps?|belt(?:\s+buckle)?|garter\s+belt|garter|lingerie|stockings|fishnets|hotpants|shorts|skirt|dress|pants|trousers|jeans|leggings|bottoms|bodysuit|corset|jacket|coat|hoodie|sweater|panties|briefs|bra))\b',
                f"{raw_bodies[0] if raw_bodies else ''}\n{master_theme}",
            ):
                g_tok_06 = re.sub(r'\s+', ' ', m_garm_06.group(1)).strip()
                if g_tok_06 and not any(g_tok_06.lower() in ex.lower() or ex.lower() in g_tok_06.lower() for ex in master_wardrobe_anchors_06):
                    master_wardrobe_anchors_06.append(g_tok_06)
                if len(master_wardrobe_anchors_06) >= 6:
                    break
    _PUSH_IN_MOTION_06_PAT = re.compile(
        r'(?i)\b(?:anamorphic\s+push[-\s]?in|push[-\s]?in|pushes\s+in|pushing\s+in|dolly[-\s]?in|dollies\s+in|zoom[-\s]?in|zooms\s+in|glides?\s+closer|moves?\s+closer\s+into\s+(?:a\s+)?(?:tight\s+|graceful\s+)?close[-\s]?up)\b'
    )
    _CLOSEUP_HOLD_06_PAT = re.compile(
        r'(?i)\b(?:reaches\s+a\s+(?:graceful\s+|tight\s+|intimate\s+)?close[-\s]?up|same\s+unbroken\s+close[-\s]?up|unbroken\s+close[-\s]?up|tight\s+close[-\s]?up|intimate\s+close[-\s]?up|close[-\s]?up\s+on\s+(?:her|his|their|the|<subject\s*1>\'?s?|<main_subject\s*1>\'?s?|primary\s+protagonist\'?s?)\s+(?:[\w\-]+\s+){0,2}face)\b'
    )
    _EXPLICIT_ZOOM_OUT_06_PAT = re.compile(
        r'(?i)\b(?:pull[-\s]?back|pulls?\s+back|pulling\s+back|zoom[-\s]?out|zooms?\s+out|zooming\s+out|dolly[-\s]?out|dollies?\s+out|widens?\s+(?:out|back|to)|cranes?\s+(?:back|out)|steps?\s+back\s+into\s+a\s+(?:wide|medium|full)|reveals?(?:ing)?\s+(?:her|his|their|the)\s+full[-\s]?body|full[-\s]?body\s+wide\s+shot|head[-\s]?to[-\s]?toe|zoomar\s+ut|backar\s+ut|glider\s+bakåt|åkning\s+bakåt|helbild)\b'
    )
    _LOWER_BODY_WAIST_GARMENT_06_PAT = re.compile(
        r'(?i)\b(?:belt|buckle|garter|shorts|hotpants|skirt|pants|trousers|jeans|leggings|stockings|fishnets|panties|briefs|bikini\s+bottoms?|bottoms|boots|shoes|heels|socks)\b'
    )
    w0_starts_wide_or_medium_06 = bool(
        re.search(
            r'(?i)\b(?:waist[-\s]?up|thigh[-\s]?up|knees[-\s]?up|hip[-\s]?up|medium\s+shot|full[-\s]?body|wide\s+shot|establishing\s+shot)\b',
            f"{master_theme} {raw_bodies[0] if raw_bodies else ''}",
        )
    )
    detected_dialogue_lang_06 = 'English'
    if is_speech_perf:
        try:
            from .engine_ez_02_cinematrix_qwenvl_timeline import _detect_spoken_dialogue_language as _ez02_det_lang
            detected_dialogue_lang_06 = _ez02_det_lang(f'{user_scene_input}\n{raw}')
        except Exception:
            detected_dialogue_lang_06 = 'Swedish' if re.search(r'[åäöÅÄÖ]', f'{user_scene_input}\n{raw}') else 'English'
    preview_rear_flags_06 = []
    latched_prev_rear_scan = False
    for b_prev_i, b_prev_txt in enumerate(raw_bodies):
        c_prev = _sanitize_upright_eye_level_action(b_prev_txt, shot_idx=b_prev_i)
        latched_prev_rear_scan = _shot_holds_rear_view_06(c_prev, prev_rear_latched=latched_prev_rear_scan) if allows_turn_or_rear_06 else False
        preview_rear_flags_06.append(bool(latched_prev_rear_scan))
    seen_push_in_prior_06 = False
    latched_pushed_closeup_06 = False
    active_lowered_win_06 = False
    active_rear_win_06 = False
    seen_rear_before_06 = False
    for (idx, b_txt) in enumerate(raw_bodies):
        if _DIRECTOR_UPRIGHT_RECOVERY_PAT.search(str(b_txt or '')):
            active_lowered_win_06 = False
        win_enters_low_06 = bool(_DIRECTOR_LOWERED_POSTURE_PAT.search(str(b_txt or '')))
        if active_lowered_win_06 and not _DIRECTOR_UPRIGHT_RECOVERY_PAT.search(str(b_txt or '')):
            b_txt = _DIRECTOR_STANDING_FOOT_REVERSION_PAT.sub('shifts weight smoothly within the active grounded posture', str(b_txt or ''))
        if win_enters_low_06:
            active_lowered_win_06 = True
        clean_b = _sanitize_upright_eye_level_action(b_txt, shot_idx=idx)
        if is_speech_perf:
            try:
                from .engine_ez_02_cinematrix_qwenvl_timeline import _normalize_dialogue_tags_and_language as _ez02_norm_dlg
                clean_b, _ = _ez02_norm_dlg(clean_b, spoken_lang=detected_dialogue_lang_06)
            except Exception:
                clean_b = re.sub(r'(?i)\bmatching\s+the\s+<d>\s+dialogue\b', 'matching the spoken dialogue', clean_b)
        active_rear_win_06 = _shot_holds_rear_view_06(clean_b, prev_rear_latched=active_rear_win_06) if allows_turn_or_rear_06 else False
        post_rear_reentry_06 = bool(seen_rear_before_06 and (not active_rear_win_06))
        if active_rear_win_06:
            seen_rear_before_06 = True
        win_has_locomotion_i = _text_requests_forward_locomotion_06(clean_b)
        win_scale_i = _classify_window_shot_scale(clean_b, idx, n_win_bodies, continuity_mode=eff_cont_mode)
        if win_scale_i == 'exterior_vehicle_or_aerial':
            clean_b = _sanitize_exterior_window_prose(clean_b, vehicle_desc_hint=veh_desc_06)
        is_cut_act = bool(is_multi_cut_06 and idx >= 1 and clean_b.startswith('[SCENE CUT]'))
        if is_cut_act:
            seen_editorial_cut_06 = True
            latched_pushed_closeup_06 = False
        is_non_char_i = win_scale_i in ('exterior_vehicle_or_aerial', 'environment_cutaway')
        win_has_explicit_zoom_out_i = bool(_EXPLICIT_ZOOM_OUT_06_PAT.search(clean_b))
        if win_has_explicit_zoom_out_i:
            latched_pushed_closeup_06 = False
        elif idx >= 1 and (not is_cut_act) and (not is_non_char_i) and (seen_push_in_prior_06 or latched_pushed_closeup_06):
            if _CLOSEUP_HOLD_06_PAT.search(clean_b) or latched_pushed_closeup_06:
                latched_pushed_closeup_06 = True
        win_holds_pushed_closeup_i = bool(
            idx >= 1
            and latched_pushed_closeup_06
            and (not is_cut_act)
            and (not is_non_char_i)
            and (not win_has_explicit_zoom_out_i)
            and (not active_rear_win_06)
        )
        if _PUSH_IN_MOTION_06_PAT.search(clean_b) or _CLOSEUP_HOLD_06_PAT.search(clean_b):
            seen_push_in_prior_06 = True
            if _CLOSEUP_HOLD_06_PAT.search(clean_b) and (not win_has_explicit_zoom_out_i):
                latched_pushed_closeup_06 = True
        if win_holds_pushed_closeup_i:
            clean_b = re.sub(
                r'(?i)\bcontinuing\s+the\s+smooth\s+crane-up\s+reveal\s+transitioning\s+into\s+an?\s+anamorphic\s+push-in\b',
                'maintaining the established intimate close-up framing',
                clean_b,
            )
            clean_b = re.sub(
                r'(?i)\bCaptured\s+with\s+smooth\s+crane-up\s+reveal\s+transitioning\s+into\s+an?\s+anamorphic\s+push-in\b',
                'Captured in steady unbroken close-up framing',
                clean_b,
            )
            clean_b = re.sub(
                r'(?i)\bas\s+the\s+camera\s+glides\s+closer\s+and\s+reaches\s+a\s+graceful\s+close-up\b',
                'holding the established graceful close-up',
                clean_b,
            )
        win_follow_i = bool((not is_non_char_i) and is_locked_stage_06 and (not allow_camera_movement) and eff_requires_follow_06 and idx >= eff_min_follow_idx_06)
        # v149: Check if THIS specific window actually contains spoken dialogue (<d>...</d> or quoted speech)
        win_has_dialogue_i = bool(re.search(r'(?is)<d>\s*(?:\[[^\]]+\]\s*)?[^<]{2,}?</d>|["“”«»„「『][^"“”«»„「』\n]{2,}["“”«»”」』]', clean_b))
        win_is_vocal_i = bool(has_explicit_singing_06 or (is_speech_perf and win_has_dialogue_i))
        if not win_is_vocal_i:
            clean_b = re.sub(r'(?i)</?d>', '', clean_b).strip()
        else:
            if (not has_explicit_singing_06) and re.search(r'["“”«»„「『][^"“”«»„「』\n]{2,}["“”«»”」』]', clean_b):
                try:
                    from .engine_ez_02_cinematrix_qwenvl_timeline import _wrap_quoted_dialogue_to_d_tags as _wrap_q06
                    clean_b = _wrap_q06(clean_b)
                except Exception:
                    pass
            if idx == n_win_bodies - 1 and n_win_bodies >= 2 and is_speech_perf and (not has_explicit_singing_06) and ('finishes every syllable' not in clean_b.lower()):
                ref_subj_cap_fin = (ref_subj_lbl[0].upper() + ref_subj_lbl[1:]) if ref_subj_lbl else '<Subject 1>'
                clean_b = f'{clean_b.rstrip()} {ref_subj_cap_fin} begins delivering the spoken line promptly at the start of this final shot and finishes every syllable cleanly before holding a calm closing breath prior to the end frame.'
        if win_has_locomotion_i and (not is_non_char_i):
            clean_b = re.sub(r'(?i)\bremaining\s+strictly\s+facing\s+the\s+camera\s+lens\b', 'moving naturally forward in the direction of travel', clean_b)
            if 'direction of travel' not in clean_b.lower() and 'never moving backwards' not in clean_b.lower():
                ref_subj_cap_loc = (ref_subj_lbl[0].upper() + ref_subj_lbl[1:]) if ref_subj_lbl else '<Subject 1>'
                clean_b = f'{clean_b.rstrip()} {ref_subj_cap_loc} faces and moves naturally forward in the true direction of travel with anatomically grounded forward stride — never moving backwards.'
        next_returns_frontal_06 = bool(
            active_rear_win_06
            and (idx + 1 < len(preview_rear_flags_06))
            and (not preview_rear_flags_06[idx + 1])
            and (not is_non_char_i)
        )
        if next_returns_frontal_06 and (not has_identity_anchor_06):
            # Pure single-frame FL2VA/I2V fallback (neither RefPack nor Ref2VA active): glance naturally over the shoulder at the end of the beat to anchor facial handoff
            if 'over her shoulder' not in clean_b.lower() and 'over his shoulder' not in clean_b.lower() and 'over their shoulder' not in clean_b.lower():
                clean_b = f'{clean_b.rstrip()} Toward the final moment of this shot, {ref_subj_lbl} glances naturally over {subj_poss} shoulder toward the camera lens to bridge facial continuity into the next shot.'
        eff_theme = (cut_style_theme if is_non_char_i else (use_theme_full if (idx == 0 or post_rear_reentry_06) else (cut_style_theme if (is_cut_act or seen_editorial_cut_06) else compact_theme)))
        if win_holds_pushed_closeup_i and eff_theme and w0_starts_wide_or_medium_06:
            eff_theme = re.sub(
                r'(?i)(?:^|(?<=[.!?]\s))(?:balanced\s+|cinematic\s+)?(?:waist[-\s]?up|thigh[-\s]?up|knees[-\s]?up|hip[-\s]?up|full[-\s]?body|wide|establishing)\s+(?:medium\s+)?shot\s+framing\s+[^.!?]*[.!?]\s*',
                '',
                eff_theme,
            ).strip()
            eff_theme = re.sub(
                r'(?i)(?:^|(?<=[.!?]\s))medium\s+shot\s+framing\s+the\s+subject\s+from\s+the\s+waist[^.!?]*[.!?]\s*',
                '',
                eff_theme,
            ).strip()
        if win_follow_i and eff_theme:
            eff_theme = re.sub(r'(?i)\bsteady\s+locked-off\s+camera\s+at\s+the\s+exact\s+constant\s+shot\s+distance\s+of\s+(?:<Picture\s*1>|the\s+initial\s+keyframe)\b', 'fluid cinema camera smoothly tracking the subject\'s center of mass', eff_theme)
        if (active_rear_win_06 or win_has_locomotion_i) and eff_theme:
            eff_theme = re.sub(r'(?i)\bfacing\s+the\s+camera(?:\s+directly|\s+lens)?\b', 'oriented naturally in 3D space along the direction of movement', eff_theme)
        # v127: Keep user multi-shot story beats dominant (avoid diluting Shots 2..N with repeated full theme prose)
        if is_multi_cut_06 and orig_shot_count >= 2 and idx >= 1 and not post_rear_reentry_06:
            shot_theme_suffix = f' {cut_style_theme}' if (cut_style_theme and cut_style_theme[:28].lower() not in clean_b.lower()) else ''
        else:
            shot_theme_suffix = f' {eff_theme}' if eff_theme and eff_theme[:32].lower() not in clean_b.lower() else ''
        if (idx == 0 or is_cut_act) and is_ref2va and (not is_non_char_i) and '(from [shot 1]) is fully referenced' not in clean_b.lower():
            pic1_ref_prefix = '<Picture 1> (from [Shot 1]) is fully referenced for the two-character master scene, <Picture 2> anchors <Subject 2> on the right, and <Picture 3> anchors <Subject 1> on the left. ' if has_dual_subj_06 else '<Picture 1> (from [Shot 1]) is fully referenced. '
        else:
            pic1_ref_prefix = ''
        if is_non_char_i:
            eff_lead_i = exterior_unified_lead
        elif is_multi_cut_06 and orig_shot_count >= 2 and idx >= 1:
            eff_lead_i = (
                f'Preserving exact character identity and rendering style from {ref_pic_lbl} with clear lip-sync for spoken dialogue.'
                if win_is_vocal_i else
                f'Preserving exact character identity and rendering style from {ref_pic_lbl} with coherent natural motion.'
            )
        elif win_follow_i:
            eff_lead_i = pose_follow_unified_lead if win_is_vocal_i else non_vocal_pose_follow_lead
        else:
            eff_lead_i = unified_lead if win_is_vocal_i else non_vocal_unified_lead
        if win_holds_pushed_closeup_i and eff_lead_i:
            eff_lead_i = re.sub(
                r'(?i)\bat\s+the\s+exact\s+constant\s+shot\s+distance\s+of\s+(?:<Picture\s*1>|the\s+initial\s+keyframe)\b',
                'within the established close-up framing of the incoming handoff frame',
                eff_lead_i,
            )
        if not win_is_vocal_i and is_speech_perf and not is_non_char_i:
            eff_lead_i = re.sub(r'(?i)\s*(?:as|while)\s+[^.,;]*?\b(?:speaking\s+the\s+dialogue|performs\s+speaking\s+the\s+dialogue)[^.]*', '', eff_lead_i).strip()
            eff_lead_i = re.sub(r'(?i)\bwith\s+syllable-accurate\s+open-mouth\s+lip-sync\s+and\s+active\s+lower-jaw\s+articulation\b', 'with natural facial expression', eff_lead_i)
            if not re.search(r'(?i)\b(?:closed\s+lips|remains?\s+silent|in\s+quiet\s+silence|quiet,\s+composed\s+expression)\b', clean_b):
                ref_subj_cap_s = (ref_subj_lbl[0].upper() + ref_subj_lbl[1:]) if ref_subj_lbl else '<Subject 1>'
                clean_b = f'{clean_b.rstrip()} {ref_subj_cap_s} holds a quiet, composed expression with softly closed lips while natural physical footsteps, fabric rustle, and calm room ambience remain audible.'
        if (active_rear_win_06 or win_has_locomotion_i) and not is_non_char_i:
            if active_rear_win_06:
                rear_lead_rep = (
                    'both characters\' distinct hairstyle silhouettes, natural 3D body orientations, and anatomical proportions'
                    if has_dual_subj_06 else
                    f'{subj_poss} hairstyle silhouette, hair color, and anatomical proportions'
                )
                eff_lead_i = eff_lead_i.replace(lead_id_clause, rear_lead_rep)
                eff_lead_i = re.sub(r'(?i)\bwith\s+syllable-accurate\s+open-mouth\s+lip-sync\s+and\s+active\s+lower-jaw\s+articulation\b', 'with expressive vocal phrasing', eff_lead_i)
                eff_lead_i = re.sub(r'(?i)\bwith\s+natural\s+lip-sync\s+articulation\b', 'with expressive vocal phrasing', eff_lead_i)
            eff_lead_i = re.sub(r'(?i)\bfaces\s+the\s+camera\s+lens\b', 'moves naturally forward along the travel path', eff_lead_i)
        elif post_rear_reentry_06 and not is_non_char_i and not is_non_human_06:
            reentry_guard = f'Upon facing forward, {ref_subj_lbl} strictly restores 100% of {ref_pic_lbl}\'s exact original non-morphed facial bone structure, eye geometry, iris color, eyewear, skin markings, loose hair flow, and upper garment with crisp five-finger hand anatomy.'
            eff_lead_i = f'{eff_lead_i} {reentry_guard}'
        wardrobe_carryover_clause = ''
        if idx >= 1 and (not wants_garment_dynamics_06) and (not is_non_char_i) and (not is_non_human_06) and (not is_closeup_framing_06) and (not is_cut_act):
            clean_b_low = clean_b.lower()
            missing_items_i = []
            if not active_rear_win_06:
                for eye_it in master_eyewear_anchors_06:
                    if not re.search(r'\b(?:glasses|eyeglasses|sunglasses|spectacles|eyewear)\b', clean_b_low):
                        missing_items_i.append(eye_it)
                        break
            for g_it in master_wardrobe_anchors_06:
                if win_holds_pushed_closeup_i and _LOWER_BODY_WAIST_GARMENT_06_PAT.search(g_it):
                    continue
                g_words = [w for w in re.findall(r'[a-z0-9-]+', g_it.lower()) if len(w) >= 4 and w not in ('black', 'white', 'dark', 'with', 'from', 'that', 'this')]
                if g_words and not any(gw in clean_b_low for gw in g_words[-2:]):
                    missing_items_i.append(g_it)
            if missing_items_i:
                joined_missing = ', '.join(missing_items_i[:5])
                skin_note = '' if is_stylized_2d_06 else ', authentic natural skin texture,'
                ref_subj_cap = (ref_subj_lbl[0].upper() + ref_subj_lbl[1:]) if ref_subj_lbl else 'The subject'
                wardrobe_carryover_clause = f' {ref_subj_cap} continuously wears the exact unchanged {joined_missing} from {ref_pic_lbl}{skin_note} with zero wardrobe or accessory swaps.'
        if is_cut_act:
            clean_b_body = re.sub(r'(?i)^\[\s*SCENE[\s_-]*CUT\s*\]\s*', '', clean_b).strip()
            anchored = f'[Shot 1]\n[SCENE CUT] {pic1_ref_prefix}{clean_b_body}{wardrobe_carryover_clause} {eff_lead_i}{shot_theme_suffix}'.strip()
        else:
            anchored = f'[Shot 1]\n{pic1_ref_prefix}{clean_b}{wardrobe_carryover_clause} {eff_lead_i}{shot_theme_suffix}'.strip()
        win_has_extras_i = bool(has_bg_extras_06 and (not is_non_char_i) and win_extras_pat.search(clean_b))
        win_footer_i = _build_window_continuity_footer(win_has_extras_i, win_scale_i, win_framing_follow=win_follow_i, win_rear_view=active_rear_win_06, win_is_vocal=win_is_vocal_i, win_has_locomotion=win_has_locomotion_i)
        if not win_is_vocal_i and is_speech_perf:
            win_footer_i = re.sub(r'(?i)\s*(?:Continuous\s+spoken\s+dialogue[^.\n]*\.?|Clear\s+upfront\s+spoken\s+dialogue[^.\n]*\.?)', '', win_footer_i).strip()
            win_footer_i = win_footer_i.replace('& Lip-Sync Lock]', '& Silent Expression Lock]')
        if win_holds_pushed_closeup_i:
            win_footer_i = f'{win_footer_i} Maintain the established close-up facial scale from the incoming handoff frame with zero unrequested zoom-out.'.strip()
        filtered_tail_i = _filter_tail_context_for_window(
            tail_ctx,
            idx,
            n_win_bodies,
            orig_shot_count=orig_shot_count,
            win_scale=win_scale_i,
            win_is_vocal=win_is_vocal_i,
            is_speech_scene=bool(is_speech_perf and not has_explicit_singing_06),
        ) if tail_ctx else ''
        if win_holds_pushed_closeup_i and filtered_tail_i:
            filtered_tail_i = re.sub(
                r'(?i)(?:\s*,\s*(?:and\s+)?|\s+and\s+)(?:the\s+|her\s+|his\s+|their\s+|matching\s+)?(?:[\w\-]+\s+){0,2}(?:belt(?:\s+buckle)?|buckle|garter(?:\s+belt)?|shorts|hotpants|skirt|pants|trousers|jeans|leggings|stockings|fishnets|panties|briefs|bikini\s+bottoms?|bottoms)\b',
                '',
                filtered_tail_i,
            )
        if win_follow_i and filtered_tail_i:
            filtered_tail_i = re.sub(r'(?i)\bconstant\s+camera\s+distance\b', 'smooth center-of-mass framing follow', filtered_tail_i)
            filtered_tail_i = re.sub(
                r'(?i)\b(?:camera\s+remains?\s+(?:a\s+)?(?:strictly\s+|completely\s+)?(?:static\s+)?locked-off\s+tripod(?:\s+throughout)?|(?:strictly\s+|static\s+)?locked-off\s+tripod(?:\s+camera)?)\b',
                'consistent lens focal length with smooth center-of-mass framing follow',
                filtered_tail_i,
            )
        if no_model_music:
            _negated_music_scrub_06 = re.compile(
                r'(?i)\b(?:strictly\s+)?(?:dry\s+diegetic\s+audio\s+only\s*:\s*)?(?:no|zero|without)\s+'
                r'(?:diegetic\s+|background\s+|instrumental\s+|ambient\s+)?'
                r'(?:music|musical\s+score|score|soundtrack|piano|synth(?:\s+pads?)?|strings?|guitar|drums?|orchestra(?:l)?)[^.;]*[.;]?'
            )
            _music_leak_scrub_06 = re.compile(
                r'(?i)\b(?:'
                r'(?:(?:cinematic|atmospheric|ambient|melancholic|melancholy|subtle|soft|dark|moody|emotional|rising|gentle|pulsing|driving)\s+)*'
                r'(?:background\s+music|musical\s+score|film\s+score|instrumental\s+(?:score|underscore|music|track|soundtrack)|'
                r'synth\s+pads?|ambient\s+synth|piano\s+(?:chords?|melody|underscore)|string\s+(?:motif|swell|underscore)|'
                r'orchestral\s+(?:strings|score|underscore)|music\s+bed|soundtrack\s+bed|lo[-\s]?fi\s+beat|electronic\s+rhythm)'
                r'|(?:at\s+)?\d{2,3}\s*bpm(?:\s+[a-z0-9/\-]{1,20}){0,3}(?:\s+(?:rhythm|synth|beat|track|score|music))?)\b',
            )
            anchored = _negated_music_scrub_06.sub('', anchored)
            anchored = re.sub(r'[ \t]{2,}', ' ', _music_leak_scrub_06.sub('natural quiet room ambience', anchored)).strip()
            if filtered_tail_i:
                filtered_tail_i = _negated_music_scrub_06.sub('', filtered_tail_i)
                filtered_tail_i = re.sub(r'[ \t]{2,}', ' ', _music_leak_scrub_06.sub('natural quiet room ambience', filtered_tail_i)).strip()
            if win_footer_i:
                win_footer_i = _negated_music_scrub_06.sub('', win_footer_i).strip()
        win_tail_ctx = f'{filtered_tail_i}\n{win_footer_i}'.strip() if filtered_tail_i else win_footer_i.strip()
        full_act = f'{anchored}\n\n{win_tail_ctx}'.strip() if win_tail_ctx else anchored.strip()
        acts.append(full_act)
    return acts[:max(1, target_wins)]

def _snap_h3_native_frame_count(frames: int) -> int:
    f_val = max(5, int(frames))
    k_periods = max(0, int(round(float(f_val - 5) / 17.0)))
    return 17 * k_periods + 5

def _h3_frames_to_video_tokens(frames: int) -> int:
    (q_per, r_rem) = divmod(max(5, int(frames)), 17)
    return 5 * q_per + (2 if r_rem >= 5 else max(1, (r_rem + 3) // 4))

def _h3_frames_to_audio_tokens(frames: int, fps: float = 24.0) -> int:
    return max(1, int(round(float(max(1, int(frames))) * 40.0 / max(1.0, float(fps)))))

_UNIVERSAL_STATE_SHIFT_ACT_PAT = re.compile(
    r'(?i)\b(?:'
    r'kneels?\s+down|drops?\s+to\s+(?:her|his|their)\s+knees|crouches?\s+down|sits?\s+down|lies?\s+(?:down|back)|reclines?|stands?\s+up|rises?\s+up|'
    r'turns?\s+around|turning\s+around|turned\s+around|spins?\s+around|spinning\s+around|twirls?(?:\s+around)?|walks?\s+away|'
    r'(?:with\s+)?(?:her|his|their)\s+back\s+(?:turned|to\s+(?:the\s+)?camera|facing\s+(?:the\s+)?camera)|shows?(?:ing)?\s+(?:her|his|their)\s+back|from\s+behind|rear[-\s]?view|'
    r'vänder\s+sig(?:\s+om)?|snurrar\s+runt|med\s+ryggen\s+mot|visar\s+ryggen|bakifrån|går\s+bort|'
    r'lowers?\s+(?:herself|himself|themselves)|settles?\s+down|eases?\s+(?:herself|himself|themselves)?\s*down|'
    r'bends?\s+(?:forward|down|over)|leans?\s+(?:forward|back|down|in)|lowers?\s+(?:her|his|their)\s+(?:right\s+|left\s+|both\s+)?(?:hands?|arms?|torso|body)|'
    r'raises?\s+(?:her|his|their)\s+(?:right\s+|left\s+|both\s+)?(?:hands?|arms?)|grips?\s+the\s+edge|'
    r'jumps?\s+back|steps?\s+back\s+sharply|dives?\s+aside|collapses?|falls?\s+back|'
    r'unbuttons?|unzips?|opens?\s+(?:her|his|their)\s+(?:jacket|shirt|coat|top|blouse)|takes?\s+off|slips?\s+off|pulls?\s+(?:off|down|up)|removes?\s+(?:her|his|their)|lifts?\s+(?:her|his|their)\s+hem|'
    r'picks?\s+up|grabs?\s+the|drops?\s+the|catches?\s+the|transitioning\s+smoothly\s+(?:into\s+a\s+visibly\s+shifted\s+posture|from\b)'
    r')\b'
)


def _compute_window_rear_view_flags(act_prompts: list, allows_turn_or_rear: bool = True) -> list:
    n_w = max(1, len(act_prompts or []))
    if not allows_turn_or_rear:
        return [False] * n_w
    flags = [False] * n_w
    latched_rear = False
    for w_i in range(n_w):
        p_txt = str((act_prompts or [])[w_i] or '')
        latched_rear = _shot_holds_rear_view_06(p_txt, prev_rear_latched=latched_rear)
        flags[w_i] = bool(latched_rear)
    return flags


def _inject_universal_window_identity_and_eye_lock(
    act_prompts: list,
    window_rear_view_flags: list = None,
    character_identity_sheet: dict = None,
    user_scene_input: str = '',
    full_prompt: str = '',
    is_non_human: bool = False,
) -> list:
    if not act_prompts or is_non_human:
        return list(act_prompts or [])
    src_combo = f'{user_scene_input or ""} {full_prompt or ""}'
    u_low = str(user_scene_input or '').lower()
    wants_supernatural_eyes = bool(re.search(
        r'(?i)\b(?:glowing\s+eyes?|red\s+eyes?|orange\s+eyes?|fiery\s+eyes?|demon\s+eyes?|cat[-\s]?slit|cyborg\s+eyes?|laser\s+eyes?|vampire\s+eyes?|lysande\s+ögon|röda\s+ögon)\b',
        u_low,
    ))
    wants_haircut_override = bool(re.search(
        r'(?i)\b(?:bob\s+cut|short\s+bob|pixie\s+cut|short\s+hair|shaved\s+head|haircut|new\s+hairstyle|kort\s+hår|pagefrisyr)\b',
        u_low,
    ))
    sheet = character_identity_sheet if isinstance(character_identity_sheet, dict) else {}
    eye_col = str(sheet.get('eye_color') or '').strip()
    if not eye_col:
        m_e06 = re.search(
            r'(?i)\b((?:natural\s+)?(?:piercing\s+|bright\s+|deep\s+|pale\s+|soft\s+|icy[-\s]?|steel[-\s]?|emerald[-\s]?|sapphire[-\s]?)?(?:blue|green|hazel|brown|grey|gray|amber|blue[-\s]?green|blue[-\s]?grey)\s+eyes?)\b',
            src_combo,
        )
        if m_e06:
            cand_e = re.sub(r'\s+', ' ', m_e06.group(1)).strip(' .,:;-')
            if cand_e and not re.search(r'(?i)\b(?:glowing|fiery|laser|neon|demon|red|orange)\b', cand_e):
                eye_col = cand_e
    if eye_col:
        eye_col = re.sub(r'(?i)\b(?:piercing|bright|glowing|luminous|radiant|electric|neon|vivid|fiery|laser|demon)\b\s*', '', eye_col).strip(' .,:;-')
    hair_st = str(sheet.get('hair_style') or '').strip()
    if not hair_st:
        m_h06 = re.search(
            r'(?i)\b((?:very\s+long|long|waist[-\s]?length|chest[-\s]?length|shoulder[-\s]?length)(?:[\s,-]+(?:wavy|straight|curly|flowing|layered|dark|black|brown|blonde|red|auburn|silver|white)){0,4}\s+hair)\b',
            src_combo,
        )
        if m_h06:
            hair_st = re.sub(r'\s+', ' ', m_h06.group(1)).strip(' .,:;-')
    rear_list = list(window_rear_view_flags or [])
    out_prompts = []
    for w_i, raw_p in enumerate(act_prompts):
        p_s = str(raw_p or '').strip()
        if not p_s:
            out_prompts.append(p_s)
            continue
        if not wants_supernatural_eyes:
            # Strip any leaked negated glowing-eye phrases so DiT/CLIP encoders never attend to 'glowing' or 'red/orange'
            p_s = re.sub(
                r'(?i)\s*\([^()]*\b(?:never\s+glowing|not\s+glowing|no\s+glowing|non[-\s]?glowing|unlit\s+irises|zero\s+eye[-\s]?color\s+shift|red/orange)\b[^()]*\)',
                '',
                p_s,
            )
            p_s = re.sub(
                r'(?i),?\s*\b(?:never\s+glowing(?:\s+or\s+red/orange)?|not\s+glowing|no\s+glowing\s+eyes?|non[-\s]?glowing\s+(?:eyes?|irises)|natural\s+unlit\s+irises|zero\s+eye[-\s]?color\s+shift)\b',
                '',
                p_s,
            )
            p_s = re.sub(r'\s{2,}', ' ', p_s).strip()
        p_low = p_s.lower()
        is_ext_vehicle_only = bool(
            re.search(r'(?i)\b(?:exterior\s+(?:wide|aerial)|enclosed\s+exterior\s+vehicle|vehicle\s+hull|establishing\s+landscape\s+without\s+people)\b', p_low)
            and not re.search(r'(?i)(?:<subject\s*1>|<main_subject\s*1>|\b(?:she|he|her|his|woman|man|face|eyes|hair)\b)', p_low)
        )
        if is_ext_vehicle_only:
            out_prompts.append(p_s)
            continue
        is_rear = bool(rear_list[w_i]) if w_i < len(rear_list) else False
        clauses = []
        if (not is_rear) and (not wants_supernatural_eyes) and ('soft natural matte irises' not in p_low):
            if eye_col:
                eye_norm = eye_col if eye_col.lower().startswith('natural ') else f'natural {eye_col}'
                clauses.append(f'keeping {eye_norm} with soft natural matte irises')
            else:
                clauses.append('keeping soft natural matte irises with consistent natural eye color')
        if hair_st and (not wants_haircut_override):
            hair_has_ref = bool(re.search(r'(?i)\b(?:long|waist[-\s]?length|shoulder[-\s]?length)\b', p_low) and ('hair' in p_low))
            if (not hair_has_ref) and (hair_st.lower() not in p_low):
                clauses.append(f'preserving exact {hair_st}')
        if clauses:
            p_s = f"{p_s.rstrip('. ')}. Visual identity continuity: {', '.join(clauses)}."
        out_prompts.append(p_s)
    return out_prompts


def _compute_universal_window_state_shift_flags(act_prompts: list, bus_state_flags: list = None, entry_sec: float = 0.0, duration_sec: float = 20.0, cross_slot_geometry: dict = None) -> list:
    n_w = max(1, len(act_prompts or []))
    flags = [False] * n_w
    if n_w <= 1:
        return flags
    win_dur = max(2.5, float(duration_sec or 20.0) / float(n_w))
    eff_e_shift = max(0.0, float(entry_sec or 0.0))
    min_shift_idx = min(n_w - 1, max(1, int(round(eff_e_shift / max(1.0, win_dur))))) if eff_e_shift >= 0.5 else 1
    geom_bridge = bool((cross_slot_geometry or {}).get('requires_kinematic_pose_bridge', False))
    latched = False
    src_flags = list(bus_state_flags or [])
    w0_body = str((act_prompts or [])[0] or '').split('[Continuity', 1)[0]
    w0_shifted = bool(_UNIVERSAL_STATE_SHIFT_ACT_PAT.search(w0_body))
    w0_already_low = bool((not w0_shifted) and _DIRECTOR_LOWERED_POSTURE_PAT.search(w0_body) and not re.search(r'(?i)\b(?:stands?\s+upright|standing\s+upright|stands?\s+tall)\b', w0_body))
    if w0_shifted and eff_e_shift < 0.5:
        latched = True
    for w_i in range(n_w):
        if w_i < min_shift_idx:
            flags[w_i] = False
            continue
        b_flag = bool(src_flags[min(len(src_flags) - 1, w_i)]) if src_flags else False
        p_txt = str((act_prompts or [])[w_i] or '').split('[Continuity', 1)[0]
        p_flag = bool(_UNIVERSAL_STATE_SHIFT_ACT_PAT.search(p_txt) or ((not w0_already_low) and _DIRECTOR_LOWERED_POSTURE_PAT.search(p_txt)))
        if geom_bridge or b_flag or p_flag:
            latched = True
        flags[w_i] = bool(latched)
    return flags


_VL_MAJOR_STATE_SHIFT_ACT_PAT = re.compile(
    r'(?i)\b(?:'
    r'kneels?\s+down|drops?\s+to\s+(?:her|his|their)\s+knees|crouches?\s+down|sits?\s+down|lies?\s+(?:down|back)|reclines?|'
    r'turns?\s+around|turning\s+around|turned\s+around|spins?\s+around|spinning\s+around|walks?\s+away|'
    r'(?:with\s+)?(?:her|his|their)\s+back\s+(?:turned|to\s+(?:the\s+)?camera|facing\s+(?:the\s+)?camera)|shows?(?:ing)?\s+(?:her|his|their)\s+back|from\s+behind|rear[-\s]?view|'
    r'vänder\s+sig(?:\s+om)?|med\s+ryggen\s+mot|visar\s+ryggen|bakifrån|går\s+bort|'
    r'unbuttons?|unzips?|takes?\s+off\s+(?:her|his|their)|slips?\s+off\s+(?:her|his|their)|pulls?\s+(?:off|down)\s+(?:her|his|their)|removes?\s+(?:her|his|their)|undress(?:es|ing)?|klär\s+av|tar\s+av'
    r')\b'
)


def _compute_window_vl_handoff_flags(act_prompts: list, rear_flags: list = None, entry_sec: float = 0.0, duration_sec: float = 20.0, cross_slot_geometry: dict = None) -> list:
    n_w = max(1, len(act_prompts or []))
    flags = [False] * n_w
    if n_w <= 1:
        return flags
    win_dur = max(2.5, float(duration_sec or 20.0) / float(n_w))
    eff_e_shift = max(0.0, float(entry_sec or 0.0))
    min_shift_idx = min(n_w - 1, max(1, int(round(eff_e_shift / max(1.0, win_dur))))) if eff_e_shift >= 0.5 else 1
    geom_bridge = bool((cross_slot_geometry or {}).get('requires_kinematic_pose_bridge', False))
    r_flags = list(rear_flags or [])
    latched_wardrobe_or_posture = False
    w0_raw = str((act_prompts or [])[0] or '')
    seen_scale_push_in = bool(
        re.search(
            r'(?i)\b(?:anamorphic\s+push[-\s]?in|push[-\s]?in|pushes\s+in|pushing\s+in|dolly[-\s]?in|zoom[-\s]?in|glides?\s+closer|reaches\s+a\s+(?:graceful\s+|tight\s+)?close[-\s]?up)\b',
            w0_raw,
        )
    )
    latched_closeup_scale = False
    for w_i in range(n_w):
        is_rear_i = bool(r_flags[w_i]) if w_i < len(r_flags) else False
        if w_i < min_shift_idx:
            flags[w_i] = bool(is_rear_i)
            continue
        full_w_txt = str((act_prompts or [])[w_i] or '')
        p_txt = full_w_txt.split('[Continuity', 1)[0]
        p_txt = re.sub(r'(?is)\[Constraints\].*$', ' ', p_txt)
        p_txt = re.sub(r'(?i)\b(?:unless\s+(?:explicitly\s+)?(?:removed|adjusted|taken\s+off)|without\s+removing|never\s+removed|zero\s+wardrobe)\b', ' ', p_txt)
        if geom_bridge or bool(_VL_MAJOR_STATE_SHIFT_ACT_PAT.search(p_txt)):
            latched_wardrobe_or_posture = True
        has_zoom_out_i = bool(
            re.search(
                r'(?i)\b(?:pull[-\s]?back|pulls?\s+back|pulling\s+back|zoom[-\s]?out|zooms?\s+out|zooming\s+out|dolly[-\s]?out|dollies?\s+out|widens?\s+(?:out|back|to)|cranes?\s+(?:back|out)|reveals?(?:ing)?\s+(?:her|his|their|the)\s+full[-\s]?body|full[-\s]?body\s+wide\s+shot|head[-\s]?to[-\s]?toe|zoomar\s+ut|backar\s+ut|glider\s+bakåt|åkning\s+bakåt|helbild)\b',
                p_txt,
            )
        )
        if has_zoom_out_i:
            latched_closeup_scale = False
        elif seen_scale_push_in or bool(
            re.search(
                r'(?i)\b(?:established\s+(?:intimate\s+|graceful\s+)?close[-\s]?up|same\s+unbroken\s+close[-\s]?up|steady\s+unbroken\s+close[-\s]?up|zero\s+unrequested\s+zoom[-\s]?out|reaches\s+a\s+(?:graceful\s+|tight\s+)?close[-\s]?up)\b',
                full_w_txt,
            )
        ):
            latched_closeup_scale = True
        if re.search(r'(?i)\b(?:anamorphic\s+push[-\s]?in|push[-\s]?in|pushes\s+in|dolly[-\s]?in|zoom[-\s]?in)\b', p_txt):
            seen_scale_push_in = True
        flags[w_i] = bool(is_rear_i or latched_wardrobe_or_posture or latched_closeup_scale)
    return flags


def _is_true_ref2va_video_model(cand_ref_model, primary_fl2va_model=None) -> bool:
    if cand_ref_model is None:
        return False
    r_opts = getattr(cand_ref_model, 'model_options', {}) if hasattr(cand_ref_model, 'model_options') and isinstance(getattr(cand_ref_model, 'model_options'), dict) else {}
    def_spec = r_opts.get('ez_deferred_ref2va_spec') if isinstance(r_opts.get('ez_deferred_ref2va_spec'), dict) else {}
    ref_id_low = str(def_spec.get('ref_path') or r_opts.get('ez_unet_name') or '').strip().lower()
    if ref_id_low:
        return any(tok in ref_id_low for tok in ('ref2va', 'r2va', 'ref_to_video', 'reference')) and ('fl2va' not in ref_id_low)
    return cand_ref_model is not primary_fl2va_model


def build_temporal_director_conditioning_and_latent(video_model_fl2va, video_model_ref2va, video_clip, video_vae, production_mode: str, timeline_prompt: str, negative_prompt: str, video_width: int, video_height: int, duration_seconds: float, frame_rate: float, overlap_frames: int, keyframe_image=None, audio_vae=None, tier_profile: dict=None, ref_image_2_person=None, ref_image_3_clothing=None, ref_image_4_background=None, motion_physics_mode: str='auto_from_style_and_audio (Auto från Stil & Ljud)', motion_transfer_strength: float=0.65, reference_motion_video=None, reference_video_audio=None, style_target: str='', is_nsfw: bool=True, allow_camera_movement: bool=False, subject_stance_posture: str='auto_from_prompt (Auto från Prompt / Bild)', body_choreography_preset: str='auto_from_prompt_or_audio (Auto från Prompt / Ljud)', camera_trajectory_arc: str='follow_02_camera_setting (Följ [02] Kamerainställning / Auto)', rating_tier: str='uncensored_action', temporal_window_horizon: str=TEMPORAL_WINDOW_HORIZON_MODES[0], slot5_focus_mode: str='', user_scene_input: str='', scene_continuity_mode: str=SCENE_CONTINUITY_MODES[0], slot5_timeline_entry_sec: float=0.0, slot5_window_state_shift_flags: list=None, slot5_cross_slot_geometry: dict=None, slot5_allows_turn_or_rear: bool=False, slot5_actual_duration_sec: float=0.0, camera_zoom: str='', h3_refmod_spec: dict=None, h3_phase_lock_cycles: str=H3_PHASE_LOCK_CYCLE_MODES[0], h3_soft_ramp_tokens: int=0, cinematrix_bus: dict=None):
    prof = dict(tier_profile) if isinstance(tier_profile, dict) else {}
    tile_sz = int(prof.get('tile_size', 512) or 512)
    is_licensed = bool(prof.get('is_licensed', True))
    max_dur = float(prof.get('max_duration_seconds', 86400.0))
    eff_duration = min(float(duration_seconds), max_dur)
    aggressive_purge = bool(prof.get('aggressive_vram_purge', not is_licensed))
    try:
        cur_res = int(getattr(comfy.model_management, 'EXTRA_RESERVED_VRAM', 0) or 0)
        if cur_res > 900 * 1024 * 1024:
            comfy.model_management.EXTRA_RESERVED_VRAM = 600 * 1024 * 1024
    except Exception:
        pass
    if aggressive_purge or not bool(prof.get('persistent_vram_weights', False)):
        if hasattr(comfy.model_management, 'unload_all_models'):
            comfy.model_management.unload_all_models()
        comfy.model_management.soft_empty_cache()
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    def _has_real_ref_pixels(img_t) -> bool:
        return isinstance(img_t, torch.Tensor) and img_t.ndim == 4 and float(img_t.detach().abs().max().item()) > 1e-04
    ref_image_2_person = ref_image_2_person if _has_real_ref_pixels(ref_image_2_person) else None
    ref_image_3_clothing = ref_image_3_clothing if _has_real_ref_pixels(ref_image_3_clothing) else None
    ref_image_4_background = ref_image_4_background if _has_real_ref_pixels(ref_image_4_background) else None
    has_extra_refs = any((x is not None for x in (ref_image_2_person, ref_image_3_clothing, ref_image_4_background)))
    has_true_ref2va_unet = _is_true_ref2va_video_model(video_model_ref2va, video_model_fl2va)
    req_prod_upper = str(production_mode or 'I2VA').strip().upper()
    req_auto_mode = req_prod_upper.startswith('AUTO')
    req_ref2va_mode = req_prod_upper.startswith('REF2VA')
    if req_auto_mode:
        bus_auto_06 = cinematrix_bus if isinstance(cinematrix_bus, dict) else {}
        auto_free_cam = bool(bus_auto_06.get('coverage_free_3d_camera', False))
        auto_has_kf = _has_real_ref_pixels(keyframe_image)
        if has_true_ref2va_unet and (auto_free_cam or (not auto_has_kf and (has_extra_refs or bool(h3_refmod_spec)))):
            eff_production_mode = 'REF2VA'
            use_ref_model = True
        else:
            eff_production_mode = 'I2VA'
            use_ref_model = False
        print(f'[EZ-DIRECTOR-06] ⚡ AUTO production_mode -> {eff_production_mode} (keyframe={auto_has_kf}, free_cam={auto_free_cam}, ref2va_unet={has_true_ref2va_unet})')
    elif req_ref2va_mode and not has_true_ref2va_unet:
        print('[EZ-DIRECTOR-06] 🛡️ REF2VA UNet-vakt: Vald modell i video_unet_ref2va är en FL2VA/Primary-UNet (saknar dedikerad Ref2VA-träning) -> växlar automatiskt till I2VA med låst Frame-0 ankarbild så scen, ljus och identitet aldrig kollapsar!')
        eff_production_mode = 'I2VA'
        use_ref_model = False
    else:
        eff_production_mode = str(production_mode or 'I2VA')
        use_ref_model = req_ref2va_mode and has_true_ref2va_unet
    active_model = video_model_ref2va if use_ref_model else (video_model_fl2va if video_model_fl2va is not None else video_model_ref2va)
    m_opts = getattr(active_model, 'model_options', {}) if hasattr(active_model, 'model_options') and isinstance(getattr(active_model, 'model_options'), dict) else {}
    video_arch = str(m_opts.get('ez_video_arch', '') or '').lower()
    if not video_arch:
        m_cfg_cls = str(getattr(getattr(getattr(active_model, 'model', None), 'model_config', None), '__class__', type(None)).__name__).lower()
        if 'wan22' in m_cfg_cls or 'wan_22' in m_cfg_cls:
            video_arch = 'wan22'
        elif 'wan' in m_cfg_cls:
            video_arch = 'wan21'
        elif 'ltx' in m_cfg_cls:
            video_arch = 'ltxv'
        elif 'hunyuan' in m_cfg_cls:
            video_arch = 'hunyuan_video'
        else:
            video_arch = 'minimax_h3'
    w = max(64, int(round(video_width / 32.0) * 32))
    h = max(64, int(round(video_height / 32.0) * 32))
    clean_full_prompt = str(timeline_prompt or '').strip()
    eff_user_scene_in = str(user_scene_input or '').strip() or clean_full_prompt
    resolved_continuity_mode = resolve_scene_continuity_mode(
        scene_continuity_mode=scene_continuity_mode,
        user_scene_input=eff_user_scene_in,
        subject_stance_posture=subject_stance_posture,
        body_choreography_preset=body_choreography_preset,
        camera_trajectory_arc=camera_trajectory_arc,
    )
    if resolved_continuity_mode != 'locked_stage_environment':
        allow_camera_movement = True
    tier_low_06 = str(rating_tier or '').strip().lower()
    st_low_dir = str(subject_stance_posture or '').strip().lower()
    ch_low_dir = str(body_choreography_preset or '').strip().lower()
    if tier_low_06 != 'sfw' and (st_low_dir.startswith('nsfw_') or ch_low_dir.startswith('nsfw_') or bool(_DIRECTOR_EROTIC_REGEX.search(eff_user_scene_in))):
        tier_low_06 = 'nsfw_explicit'
        rating_tier = 'nsfw_explicit'
    if tier_low_06 == 'sfw':
        clean_full_prompt = _scrub_unrequested_genital_hallucinations(clean_full_prompt, '')
    bus_aud_dir_06 = str((cinematrix_bus or {}).get('audio_soundtrack_mode', '') if isinstance(cinematrix_bus, dict) else '').strip().lower()
    bgm_underlay_bus_06 = bool(
        bus_aud_dir_06.startswith('sfx_speech_and_bgm_underlay')
        or (isinstance(cinematrix_bus, dict) and bool(cinematrix_bus.get('bgm_underlay_mix_mode', False)))
    )
    if bgm_underlay_bus_06:
        prompt_wants_diegetic_music_06 = _prompt_requests_diegetic_music('', eff_user_scene_in) if str(eff_user_scene_in or '').strip() else False
    else:
        prompt_wants_diegetic_music_06 = _prompt_requests_diegetic_music(clean_full_prompt, eff_user_scene_in)
    no_model_music_06 = bool(
        (bgm_underlay_bus_06 or bus_aud_dir_06.startswith(('sfx_and_speech', 'sfx_speech_and_bgm_underlay', 'sfx_only')))
        and (not prompt_wants_diegetic_music_06)
    )
    has_real_ref_audio_06 = False
    if isinstance(reference_video_audio, dict) and isinstance(reference_video_audio.get('waveform'), torch.Tensor):
        ref_orig_06 = str(reference_video_audio.get('ez_audio_origin', '') or '').strip().lower()
        if ref_orig_06 not in ('ez17_silent_passthrough', 'ez17_bgm_underlay', 'ez12_bgm_bypassed'):
            try:
                wf_chk_06 = reference_video_audio['waveform']
                has_real_ref_audio_06 = int(wf_chk_06.numel()) >= 64 and float(wf_chk_06.detach().float().abs().max().item()) > 1e-4
            except Exception:
                has_real_ref_audio_06 = True
    elif reference_video_audio is not None:
        has_real_ref_audio_06 = True
    has_spoken_dialogue_06 = bool(
        not bus_aud_dir_06.startswith(('sfx_only', 'instrumental_bgm'))
        and re.search(
            r'(?is)<d>\s*(?:\[[^\]]+\]\s*)?[^<]{2,}?</d>|["“”«»][^"“”«»\n]{2,}["“”«»]|\b(?:open[-\s]?mouth\s+lip[-\s]?sync\s+matching\s+the\s+(?:<d>|spoken)\s+dialogue|speaks?\s+with\s+natural\s+phoneme\s+articulation)\b',
            clean_full_prompt,
        )
    )
    is_vocal_scene = (
        bool(str(motion_physics_mode or '').strip().lower().startswith('expressive_vocal'))
        or bool(has_real_ref_audio_06)
        or has_spoken_dialogue_06
        or bool(re.search(r'(?i)\b(?:suno\s+rhythmic|32khz\s+vocal\s+waveform|phoneme[-\s]?accurate\s+lip[-\s]?sync|studio\s+lead\s+vocals|expressive\s+singing|singing\s+expressively|vocal\s+envelope)\b', clean_full_prompt))
    )
    resolved_physics_mode = resolve_effective_motion_physics_mode(motion_physics_mode, style_target=style_target, is_vocal_perf=is_vocal_scene)
    if resolved_physics_mode == 'expressive_vocal_mocap':
        is_vocal_scene = True
    if not is_vocal_scene:
        clean_full_prompt = _scrub_sfx_vocal_triggers(clean_full_prompt, eff_user_scene_in)
    eff_horizon_sec = resolve_effective_window_horizon_seconds(
        temporal_window_horizon=temporal_window_horizon,
        video_arch=video_arch,
        video_width=w,
        video_height=h,
        duration_seconds=eff_duration,
        timeline_prompt=clean_full_prompt,
        subject_stance_posture=subject_stance_posture,
        body_choreography_preset=body_choreography_preset,
        camera_trajectory_arc=camera_trajectory_arc,
        is_vocal_scene=is_vocal_scene,
        is_licensed=is_licensed,
    )
    pro_focus_seam_active = bool(is_licensed) and str(temporal_window_horizon or 'auto').strip().lower().startswith('auto')
    raw_frames = max(9, int(round(float(eff_duration) * float(frame_rate))))
    h3_phase_cfg = resolve_h3_phase_lock_config(overlap_frames=overlap_frames, h3_phase_lock_cycles=h3_phase_lock_cycles, h3_soft_ramp_tokens=h3_soft_ramp_tokens)
    if video_arch == 'minimax_h3':
        total_frames = _snap_h3_native_frame_count(raw_frames)
        eff_overlap_t = int(h3_phase_cfg['copied_tokens'])
        ov_px = int(h3_phase_cfg['copied_frames'])
        win_5s_frames = _snap_h3_native_frame_count(max(73, ov_px + 34, int(round(float(eff_horizon_sec) * float(frame_rate)))))
        max_seg_frames = win_5s_frames
        num_macro_segments = max(1, int(math.ceil(float(total_frames - ov_px) / float(max(17, max_seg_frames - ov_px))))) if total_frames > max_seg_frames else 1
        seg_raw_frames = int(math.ceil(float(total_frames + (num_macro_segments - 1) * ov_px) / float(num_macro_segments))) if num_macro_segments > 1 else total_frames
        seg1_frames = min(max_seg_frames, _snap_h3_native_frame_count(max(22, ov_px + 17, seg_raw_frames)))
    else:
        total_frames = max(5, (raw_frames - 1) // 4 * 4 + 1)
        eff_overlap_t = max(2, min(5, max(2, (int(overlap_frames) + 3) // 4)))
        ov_px = (eff_overlap_t - 1) * 4 + 1
        win_5s_frames = max(81, int(round(5.0 * float(frame_rate))) // 4 * 4 + 1)
        max_seg_frames = win_5s_frames
        num_macro_segments = max(1, int(math.ceil(float(total_frames - 1) / float(max(1, max_seg_frames - 4))))) if total_frames > max_seg_frames else 1
        seg_raw_frames = int(math.ceil(float(total_frames + (num_macro_segments - 1) * 4) / float(num_macro_segments))) if num_macro_segments > 1 else total_frames
        seg1_frames = min(max_seg_frames + ov_px - 1, max(9, (seg_raw_frames - 1) // 4 * 4 + 1))
    latent_fmt = active_model.get_model_object('latent_format') if hasattr(active_model, 'get_model_object') else None
    sp_down = int(getattr(latent_fmt, 'spacial_downscale_ratio', 16 if video_arch in ('minimax_h3', 'wan22') else 8) or 16)
    latent_t = _h3_frames_to_video_tokens(seg1_frames) if video_arch == 'minimax_h3' else max(1, (seg1_frames - 1) // 4 + 1)
    latent_h = max(1, h // sp_down)
    latent_w = max(1, w // sp_down)
    dir_auth_full = _build_director_preset_and_species_authority(
        timeline_prompt=clean_full_prompt,
        user_scene_input=eff_user_scene_in,
        subject_stance_posture=subject_stance_posture,
        body_choreography_preset=body_choreography_preset,
        camera_trajectory_arc=camera_trajectory_arc,
        motion_physics_mode=motion_physics_mode,
        resolved_physics_mode=resolved_physics_mode,
        allow_camera_movement=bool(allow_camera_movement),
        has_keyframe_ref=_has_real_ref_pixels(keyframe_image),
        existing_negative=negative_prompt,
    )
    has_kf_img_06 = bool(_has_real_ref_pixels(keyframe_image))
    clean_full_prompt = _reconcile_video_style_for_keyframe_vs_t2v(clean_full_prompt, has_keyframe_image=has_kf_img_06, style_target=str(style_target or ''))
    negative_prompt = _reconcile_video_negative_for_keyframe_i2v(
        _deconflict_vocal_negative_prompt(dir_auth_full['merged_negative'], is_vocal_active=bool(is_vocal_scene)),
        has_keyframe_image=has_kf_img_06,
        style_target=str(style_target or ''),
    )
    if no_model_music_06:
        _anti_music_nag_06 = (
            'background music, musical score, film score, soundtrack, piano, synthesizer, synth pad, '
            'strings, violin, cello, guitar, drums, percussion, orchestra, instrumental music, melody'
        )
        if 'background music' not in str(negative_prompt or '').lower() or 'piano' not in str(negative_prompt or '').lower():
            negative_prompt = f'{_anti_music_nag_06}, {negative_prompt}'.strip(' ,')
    has_s5_turn_context_06 = (
        bool(slot5_allows_turn_or_rear)
        or bool((slot5_cross_slot_geometry or {}).get('allows_turn_or_rear_view', False))
        or (isinstance(reference_motion_video, torch.Tensor) and reference_motion_video.ndim == 4 and int(reference_motion_video.shape[0]) >= 2)
    )
    wants_forward_locomotion_dir_06 = bool(_text_requests_forward_locomotion_06(eff_user_scene_in) or _text_requests_forward_locomotion_06(clean_full_prompt))
    allows_turn_dir_06 = bool(
        _text_requests_turn_or_rear_06(eff_user_scene_in)
        or wants_forward_locomotion_dir_06
        or (has_s5_turn_context_06 and _text_requests_turn_or_rear_06(clean_full_prompt))
    )
    if allows_turn_dir_06 and negative_prompt:
        negative_prompt = re.sub(r'(?i)\b(?:turned\s+back,\s*|spinning\s+around,\s*|walking\s+away\s+from\s+camera,\s*|rear\s+view,\s*|back\s+of\s+head,\s*)', '', str(negative_prompt))
    if wants_forward_locomotion_dir_06 and negative_prompt and 'walking backwards' not in negative_prompt.lower():
        negative_prompt = f'walking backwards, running backwards, riding backwards, moonwalking backward stride, {negative_prompt}'.strip(' ,')
    eff_cross_geom_06 = dict(slot5_cross_slot_geometry or {})
    if not eff_cross_geom_06.get('has_slot1_geometry') and has_kf_img_06 and isinstance(reference_motion_video, torch.Tensor) and reference_motion_video.ndim == 4 and int(reference_motion_video.shape[0]) >= 2:
        try:
            from .engine_ez_13_cinematrix_omni_reference_loader import _compute_cross_slot_geometric_divergence
            eff_cross_geom_06 = _compute_cross_slot_geometric_divergence(keyframe_image[:1], reference_motion_video)
        except Exception:
            eff_cross_geom_06 = dict(slot5_cross_slot_geometry or {})
    has_slot5_ref_cut_auth = bool(
        (isinstance(reference_motion_video, torch.Tensor) and reference_motion_video.ndim == 4 and int(reference_motion_video.shape[0]) >= 2)
        or (isinstance(eff_cross_geom_06, dict) and bool(eff_cross_geom_06))
        or float(slot5_actual_duration_sec or 0.0) > 0.0
    )
    if has_slot5_ref_cut_auth and negative_prompt:
        negative_prompt = re.sub(
            r'(?i)\b(?:camera\s+zoom[-\s]?in|dolly[-\s]?in|push[-\s]?in|whip[-\s]?pan|zoom[-\s]?out|hard\s+jump\s+cut|scene\s+cut|camera\s+cut|jump\s+cut)\b\s*,?\s*',
            '',
            str(negative_prompt),
        )
        negative_prompt = re.sub(r'\s*,\s*,+', ', ', negative_prompt).strip(' ,')
    has_refpack_or_ref2va_anchor_06 = bool(
        has_true_ref2va_unet
        or (isinstance(h3_refmod_spec, dict) and bool(h3_refmod_spec.get('enabled', False)))
        or (isinstance(cinematrix_bus, dict) and isinstance(cinematrix_bus.get('h3_refmod_spec'), dict) and bool(cinematrix_bus['h3_refmod_spec'].get('enabled', False)))
    )
    act_prompts = _extract_chronological_shot_prompts(clean_full_prompt, num_windows=num_macro_segments, is_ref2va=bool(use_ref_model), is_vocal_override=is_vocal_scene, user_scene_input=eff_user_scene_in, allow_camera_movement=bool(allow_camera_movement), subject_stance_posture=subject_stance_posture, scene_continuity_mode=resolved_continuity_mode, rating_tier=tier_low_06, slot5_cross_slot_geometry=eff_cross_geom_06, slot5_timeline_entry_sec=float(slot5_timeline_entry_sec or 0.0), duration_seconds=float(eff_duration), slot5_allows_turn_or_rear=allows_turn_dir_06, camera_zoom=str(camera_zoom or ''), has_keyframe_image=has_kf_img_06, style_target=str(style_target or ''), has_identity_anchor_pack=has_refpack_or_ref2va_anchor_06, no_model_music=bool(no_model_music_06))
    editorial_scenecut_indices = extract_editorial_scenecut_window_indices(act_prompts, resolved_continuity_mode, allow_slot5_camera_cuts=has_slot5_ref_cut_auth)
    act_prompts = [re.sub(r'(?i)\[\s*(?:SCENE[\s_-]*CUT|HARD[\s_-]*CUT|SMASH[\s_-]*CUT|MATCH[\s_-]*CUT)\s*\]\s*', '', str(a or '')).strip() for a in act_prompts]
    act_prompts = _apply_3axis_window_directives_to_acts(act_prompts, subject_stance_posture=subject_stance_posture, body_choreography_preset=body_choreography_preset, camera_trajectory_arc=camera_trajectory_arc, motion_physics_mode=motion_physics_mode, resolved_physics_mode=resolved_physics_mode, continuity_mode=resolved_continuity_mode)
    vid_char_trigs = [str(t).strip() for t in (m_opts.get('ez_video_trigger_words') or []) if str(t or '').strip()]
    if vid_char_trigs and act_prompts:
        _next_act_prompts = []
        for _ap_06 in act_prompts:
            _ap_low = str(_ap_06 or '').lower()
            _missing_vt = [vt for vt in vid_char_trigs if vt.lower() not in _ap_low]
            _next_act_prompts.append(f"{', '.join(_missing_vt)}, {_ap_06}" if _missing_vt else _ap_06)
        act_prompts = _next_act_prompts
    window_shot_scales = [_classify_window_shot_scale(a, i, len(act_prompts), continuity_mode=resolved_continuity_mode) for (i, a) in enumerate(act_prompts)]
    has_ext_vocals_06 = bool(
        reference_video_audio is not None
        and not bus_aud_dir_06.startswith(('sfx_speech_and_bgm', 'sfx_and_speech', 'sfx_only', 'instrumental_bgm'))
    )
    window_vocal_flags = _compute_window_vocal_flags(
        act_prompts,
        is_vocal_scene=bool(is_vocal_scene),
        audio_soundtrack_mode=bus_aud_dir_06,
        has_continuous_external_vocals=has_ext_vocals_06,
    )
    vid_voice_trigs = [str(t).strip() for t in (m_opts.get('ez_voice_trigger_words') or []) if str(t or '').strip()]
    if vid_voice_trigs and act_prompts:
        _vocal_injected_acts = []
        for _wi_06, _ap_06 in enumerate(act_prompts):
            _is_vwin_06 = bool(window_vocal_flags[_wi_06]) if _wi_06 < len(window_vocal_flags) else bool(is_vocal_scene)
            if _is_vwin_06:
                _ap_low = str(_ap_06 or '').lower()
                _missing_voice_t = [vt for vt in vid_voice_trigs if vt.lower() not in _ap_low]
                _vocal_injected_acts.append(f"{', '.join(_missing_voice_t)}, {_ap_06}" if _missing_voice_t else _ap_06)
            else:
                _vocal_injected_acts.append(_ap_06)
        act_prompts = _vocal_injected_acts
    window_rear_view_flags = _compute_window_rear_view_flags(act_prompts, allows_turn_or_rear=allows_turn_dir_06)
    char_sheet_06 = cinematrix_bus.get('character_identity_sheet') if isinstance(cinematrix_bus, dict) and isinstance(cinematrix_bus.get('character_identity_sheet'), dict) else {}
    is_non_human_06 = bool(cinematrix_bus.get('is_non_human_subject', False)) if isinstance(cinematrix_bus, dict) else False
    act_prompts = _inject_universal_window_identity_and_eye_lock(
        act_prompts,
        window_rear_view_flags=window_rear_view_flags,
        character_identity_sheet=char_sheet_06,
        user_scene_input=eff_user_scene_in,
        full_prompt=clean_full_prompt,
        is_non_human=is_non_human_06,
    )
    window_state_shift_flags = _compute_universal_window_state_shift_flags(
        act_prompts,
        bus_state_flags=slot5_window_state_shift_flags,
        entry_sec=float(slot5_timeline_entry_sec or 0.0),
        duration_sec=float(eff_duration),
        cross_slot_geometry=eff_cross_geom_06,
    )
    window_vl_handoff_flags = _compute_window_vl_handoff_flags(
        act_prompts,
        rear_flags=window_rear_view_flags,
        entry_sec=float(slot5_timeline_entry_sec or 0.0),
        duration_sec=float(eff_duration),
        cross_slot_geometry=eff_cross_geom_06,
    )
    win_dur_06_f = max(2.5, float(eff_duration) / float(max(1, len(act_prompts))))
    eff_e_follow_06 = max(0.0, float(slot5_timeline_entry_sec or 0.0))
    if eff_e_follow_06 < 0.5 or len(act_prompts) <= 1:
        min_follow_idx_06 = 0
    else:
        raw_flw_06 = int(round(eff_e_follow_06 / max(1.0, win_dur_06_f)))
        if eff_e_follow_06 >= 1.5:
            raw_flw_06 = max(1, raw_flw_06)
        min_follow_idx_06 = min(max(0, len(act_prompts) - 1), max(0, raw_flw_06))
    window_framing_follow_flags = [
        bool(
            (eff_cross_geom_06.get('requires_vertical_framing_follow', False) and w_i >= min_follow_idx_06)
            or ('Smooth Center-of-Mass Framing Follow' in str(act_prompts[w_i] if w_i < len(act_prompts) else ''))
        )
        for w_i in range(max(1, len(act_prompts)))
    ]
    if any(window_framing_follow_flags) and not allow_camera_movement:
        negative_prompt = re.sub(r'(?i)\bcamera\s+pan\b\s*,?\s*', '', str(negative_prompt or ''))
        negative_prompt = re.sub(r',\s*([):])', r'\1', negative_prompt).strip(' ,')
    has_dual_subj_early = bool(re.search(r'(?i)(?:<\s*(?:(?:main[_\s-]*)?subject|character|char|karakt(?:ä|a)r)\s*[2-9]\s*>|\bcharacter\s*2\b|\binterview(?:ing|s|ed)?\b|\bco-?anchor\b|\btwo[-\s]?shot\b|\btwo\s+(?:characters|people|lovers)\b|\btvå\s+(?:personer|karaktärer)\b)', clean_full_prompt))
    pro_speaker_routing = _analyze_pro_voice_and_scenecut_identity_routing(
        reference_motion_video,
        reference_video_audio,
        num_windows=num_macro_segments,
        duration_seconds=eff_duration,
        frame_rate=float(frame_rate or 24.0),
        is_licensed=is_licensed,
        has_second_person_ref=(ref_image_2_person is not None),
        allow_multi_speaker_cuts=(resolved_continuity_mode == 'hollywood_multi_scene_cuts' and has_dual_subj_early),
    )
    if pro_speaker_routing.get('active') and pro_speaker_routing.get('has_speaker_switches'):
        win_routes = pro_speaker_routing.get('windows', [])
        for w_info in win_routes:
            w_idx = int(w_info.get('window_idx', 0))
            if 0 <= w_idx < len(act_prompts) and int(w_info.get('speaker_id', 0)) == 1:
                act_prompts[w_idx] = (
                    act_prompts[w_idx]
                    .replace('<Picture 1>', '<Picture 2>')
                    .replace('<Subject 1>', '<Subject 2>')
                )
    if clean_full_prompt:
        clean_full_prompt = re.sub(r'(?i)\[\s*(?:SCENE[\s_-]*CUT|HARD[\s_-]*CUT|SMASH[\s_-]*CUT|MATCH[\s_-]*CUT)\s*\]\s*', '', clean_full_prompt)
        if resolved_continuity_mode != 'hollywood_multi_scene_cuts' and (not has_slot5_ref_cut_auth):
            clean_full_prompt = re.sub('(?i)following\\s+a\\s+(?:sudden\\s+cinematic\\s+smash|secondary\\s+rapid\\s+cinematic)\\s+cut\\s*,?', 'continuing seamlessly in the exact same continuous shot and lighting,', clean_full_prompt)
            clean_full_prompt = re.sub('(?i)\\b(?:smash\\s+cut|rapid\\s+cut|jump\\s+cut|hard\\s+cut|cuts?\\s+to)\\b', 'smoothly transitions within the same continuous camera framing and exposure', clean_full_prompt)
        if is_vocal_scene:
            clean_full_prompt = re.sub('(?i);?\\s*strictly\\s+no\\s+singing,?\\s*no\\s+vocals,?\\s*(?:no\\s+human\\s+voice,?\\s*)?(?:and\\s+)?no\\s+lyrics\\.?', '.', clean_full_prompt)
        else:
            clean_full_prompt = re.sub(r'(?i);?\s*(?:strictly\s+)?(?:zero|no)\s+(?:spoken\s+dialogue|human\s+voice|voiceover|narration|singing|vocals)[^.\n]*\.?', '', clean_full_prompt)
        if not use_ref_model:
            clean_full_prompt = re.sub(r'(?i)\(\s*<\s*(?:main[_\s-]*subject|character|char|karakt(?:ä|a)r|subject)\s*\d+\s*>\s*\)', '', clean_full_prompt)
            clean_full_prompt = re.sub(r'(?i)<\s*(?:main[_\s-]*subject|character|char|karakt(?:ä|a)r|subject)\s*1\s*>', 'the primary character', clean_full_prompt)
            clean_full_prompt = re.sub(r'(?i)<\s*(?:main[_\s-]*subject|character|char|karakt(?:ä|a)r|subject)\s*2\s*>', 'the second character', clean_full_prompt)
            clean_full_prompt = re.sub(r'(?i)<\s*(?:main[_\s-]*subject|character|char|karakt(?:ä|a)r|subject)\s*(\d+)\s*>', r'character \1', clean_full_prompt)
            clean_full_prompt = re.sub(r'\s{2,}', ' ', clean_full_prompt).strip()
    if not use_ref_model and act_prompts:
        _cleaned_acts_06 = []
        for _ap_i in act_prompts:
            _s_ap = re.sub(r'(?i)\(\s*<\s*(?:main[_\s-]*subject|character|char|karakt(?:ä|a)r|subject)\s*\d+\s*>\s*\)', '', str(_ap_i or ''))
            _s_ap = re.sub(r'(?i)<\s*(?:main[_\s-]*subject|character|char|karakt(?:ä|a)r|subject)\s*1\s*>', 'the primary character', _s_ap)
            _s_ap = re.sub(r'(?i)<\s*(?:main[_\s-]*subject|character|char|karakt(?:ä|a)r|subject)\s*2\s*>', 'the second character', _s_ap)
            _s_ap = re.sub(r'(?i)<\s*(?:main[_\s-]*subject|character|char|karakt(?:ä|a)r|subject)\s*(\d+)\s*>', r'character \1', _s_ap)
            _cleaned_acts_06.append(re.sub(r'\s{2,}', ' ', _s_ap).strip())
        act_prompts = _cleaned_acts_06
    first_act_prompt = act_prompts[0] if (num_macro_segments > 1 and act_prompts) else (act_prompts[0] if act_prompts else clean_full_prompt)
    if has_extra_refs and video_arch == 'minimax_h3' and use_ref_model:
        ref_tags = []
        if keyframe_image is not None and '<picture 1>' not in first_act_prompt.lower():
            ref_tags.append('<Picture 1> defines the primary subject/keyframe')
        if ref_image_2_person is not None and '<picture 2>' not in first_act_prompt.lower():
            ref_tags.append('<Picture 2> defines the second person/character identity')
        if ref_image_3_clothing is not None and '<picture 3>' not in first_act_prompt.lower():
            ref_tags.append('<Picture 3> defines the clothing/outfit style')
        if ref_image_4_background is not None and '<picture 4>' not in first_act_prompt.lower():
            ref_tags.append('<Picture 4> defines the background environment and lighting')
        if ref_tags:
            first_act_prompt = f"{'; '.join(ref_tags)}.\n\n{first_act_prompt}".strip()
    positive_cond = None
    negative_cond = None
    base_latent = None
    first_frame_in = None
    r2_in = None
    r3_in = None
    r4_in = None
    h3_noise_mask = None
    pre_encoded_clip_cache = {}
    act_tensors = []

    def _prep_ref_img(img_t):
        if not _has_real_ref_pixels(img_t):
            return None
        nchw_r = img_t[:, :, :, :3].movedim(-1, 1)
        return comfy.utils.common_upscale(nchw_r, w, h, 'lanczos', 'center').movedim(1, -1).detach().cpu()

    def _sanitize_patchify_obj(val):
        if isinstance(val, torch.Tensor):
            t_cpu = val.detach().cpu()
            if t_cpu.ndim in (4, 5) and int(t_cpu.shape[1]) in (16, 20, 24, 32, 36, 48, 64, 128) and int(t_cpu.shape[-2]) > 4 and int(t_cpu.shape[-1]) > 4 and ((int(t_cpu.shape[-2]) % 2 != 0) or (int(t_cpu.shape[-1]) % 2 != 0)):
                if int(t_cpu.shape[-1]) > 0 and (int(t_cpu.shape[-1]) % 2 != 0):
                    t_cpu = torch.cat([t_cpu, t_cpu[..., -1:]], dim=-1)
                if int(t_cpu.shape[-2]) > 0 and (int(t_cpu.shape[-2]) % 2 != 0):
                    t_cpu = torch.cat([t_cpu, t_cpu[..., -1:, :]], dim=-2)
            return t_cpu
        if isinstance(val, dict):
            d_out = {k: _sanitize_patchify_obj(v) for (k, v) in val.items()}
            lat_t = d_out.get('latent')
            if isinstance(lat_t, torch.Tensor) and lat_t.ndim in (4, 5) and str(d_out.get('kind', '') or '').strip().lower() != 'audio' and int(lat_t.shape[1]) in (16, 20, 24, 32, 36, 48, 64, 128) and int(lat_t.shape[-2]) > 4 and int(lat_t.shape[-1]) > 4:
                new_lh = int(lat_t.shape[-2])
                new_lw = int(lat_t.shape[-1])
                new_lt = int(lat_t.shape[2]) if lat_t.ndim == 5 else 1
                orig_lat = val.get('latent')
                old_lh = int(orig_lat.shape[-2]) if isinstance(orig_lat, torch.Tensor) and orig_lat.ndim in (4, 5) else None
                old_lw = int(orig_lat.shape[-1]) if isinstance(orig_lat, torch.Tensor) and orig_lat.ndim in (4, 5) else None
                if 'latent_h' in d_out:
                    d_out['latent_h'] = new_lh
                if 'latent_w' in d_out:
                    d_out['latent_w'] = new_lw
                if 'latent_t' in d_out and isinstance(d_out['latent_t'], int):
                    d_out['latent_t'] = new_lt
                if 'latent_shape' in d_out:
                    shp_l = [int(x) for x in lat_t.shape]
                    d_out['latent_shape'] = tuple(shp_l) if isinstance(d_out['latent_shape'], tuple) else shp_l
                for hk in ('h', 'height'):
                    if hk in d_out and isinstance(d_out[hk], int):
                        if old_lh is not None and d_out[hk] == old_lh * 8:
                            d_out[hk] = new_lh * 8
                        elif old_lh is None or d_out[hk] == old_lh or (d_out[hk] % 2 != 0 and d_out[hk] + 1 == new_lh):
                            d_out[hk] = new_lh
                for wk in ('w', 'width'):
                    if wk in d_out and isinstance(d_out[wk], int):
                        if old_lw is not None and d_out[wk] == old_lw * 8:
                            d_out[wk] = new_lw * 8
                        elif old_lw is None or d_out[wk] == old_lw or (d_out[wk] % 2 != 0 and d_out[wk] + 1 == new_lw):
                            d_out[wk] = new_lw
                for th_k in ('token_h', 'patch_h', 'grid_h'):
                    if th_k in d_out and isinstance(d_out[th_k], int):
                        d_out[th_k] = new_lh // 2
                for tw_k in ('token_w', 'patch_w', 'grid_w'):
                    if tw_k in d_out and isinstance(d_out[tw_k], int):
                        d_out[tw_k] = new_lw // 2
                for nt_k in ('num_tokens', 'video_tokens'):
                    if nt_k in d_out and isinstance(d_out[nt_k], int):
                        d_out[nt_k] = new_lt * (new_lh // 2) * (new_lw // 2)
            return d_out
        if isinstance(val, list):
            return [_sanitize_patchify_obj(x) for x in val]
        if isinstance(val, tuple):
            return tuple((_sanitize_patchify_obj(x) for x in val))
        return val

    def _offload_cond_list(c_list):
        if not isinstance(c_list, list):
            return c_list
        out_c = []
        for item in c_list:
            if isinstance(item, (list, tuple)) and len(item) >= 2:
                t0 = _sanitize_patchify_obj(item[0])
                m0 = _sanitize_patchify_obj(item[1]) if isinstance(item[1], dict) else item[1]
                out_c.append([t0, m0])
            else:
                out_c.append(_sanitize_patchify_obj(item))
        return out_c

    class _BatchPreEncodeClipWrapper:

        def __init__(self, real_clip, acts_list, neg_text, multi_segment: bool=False):
            self._real = real_clip
            self._acts = list(acts_list) if multi_segment else []
            self._neg_text = str(neg_text or '').strip()
            self._multi_seg = bool(multi_segment)
            self._last_text = ''
            self._last_tok_kwargs = {}
            self.act_cond_lists = []
            self.neg_cond_list = None
            self._did_batch = False

        def tokenize(self, text, **kwargs):
            self._last_text = str(text or '')
            self._last_tok_kwargs = dict(kwargs)
            return self._real.tokenize(text, **kwargs)

        def encode_from_tokens_scheduled(self, tokens, **kwargs):
            try:
                from .engine_ez_01_cinematrix_canvas_ingest import enforce_cinematrix_thermal_shield
            except Exception:
                enforce_cinematrix_thermal_shield = None
            if callable(enforce_cinematrix_thermal_shield):
                try:
                    enforce_cinematrix_thermal_shield('Director-H3-TE-Act1', tier_profile=prof, force_inter_stage_pause=True)
                except Exception:
                    pass
            primary_out = _offload_cond_list(self._real.encode_from_tokens_scheduled(tokens, **kwargs))
            if not self._did_batch:
                self._did_batch = True
                self.act_cond_lists.append(primary_out)
                pre_encoded_clip_cache['__EZ_MASTER_KF_COND__'] = primary_out
                pre_encoded_clip_cache['__EZ_WIN_ACT_0__'] = primary_out
                pre_encoded_clip_cache[self._last_text] = primary_out
                if first_act_prompt:
                    pre_encoded_clip_cache[first_act_prompt] = primary_out
                if self._acts:
                    pre_encoded_clip_cache[self._acts[0]] = primary_out
                if self._multi_seg and len(self._acts) >= 2:
                    base_str = self._acts[0]
                    for (act_i, extra_act) in enumerate(self._acts[1:], start=1):
                        try:
                            if base_str and base_str in self._last_text:
                                cand_txt = self._last_text.replace(base_str, extra_act, 1)
                            else:
                                cand_txt = extra_act
                            if cand_txt == self._last_text or cand_txt in pre_encoded_clip_cache:
                                cached_enc = pre_encoded_clip_cache.get(cand_txt, primary_out)
                                self.act_cond_lists.append(cached_enc)
                                pre_encoded_clip_cache[f'__EZ_WIN_ACT_{act_i}__'] = cached_enc
                                pre_encoded_clip_cache[extra_act] = cached_enc
                                pre_encoded_clip_cache[cand_txt] = cached_enc
                                continue
                            if callable(enforce_cinematrix_thermal_shield):
                                try:
                                    enforce_cinematrix_thermal_shield(
                                        f'Director-H3-TE-Act{act_i + 1}/{len(self._acts)}',
                                        tier_profile=prof,
                                        force_inter_stage_pause=True,
                                    )
                                except Exception:
                                    pass
                            extra_tok = self._real.tokenize(cand_txt, **self._last_tok_kwargs)
                            extra_enc = _offload_cond_list(self._real.encode_from_tokens_scheduled(extra_tok, **kwargs))
                            self.act_cond_lists.append(extra_enc)
                            pre_encoded_clip_cache[f'__EZ_WIN_ACT_{act_i}__'] = extra_enc
                            pre_encoded_clip_cache[extra_act] = extra_enc
                            pre_encoded_clip_cache[cand_txt] = extra_enc
                        except Exception:
                            pass
            return primary_out

        def __getattr__(self, name):
            return getattr(self._real, name)
    if keyframe_image is not None and (eff_production_mode in ('I2VA', 'FL2VA', 'I2V', 'REF2VA') or has_extra_refs):
        first_frame_in = _prep_ref_img(keyframe_image)
    r2_in = _prep_ref_img(ref_image_2_person)
    r3_in = _prep_ref_img(ref_image_3_clothing)
    r4_in = _prep_ref_img(ref_image_4_background)
    if has_extra_refs and first_frame_in is None:
        try:
            from .engine_ez_04_cinematrix_krea2_sampler import _compose_multi_reference_canvas
            first_frame_in = _compose_multi_reference_canvas(first_frame_in, r2_in, r3_in, r4_in, target_w=w, target_h=h)
        except Exception:
            if first_frame_in is None:
                first_frame_in = r2_in if r2_in is not None else (r4_in if r4_in is not None else r3_in)
    anatomical_latent_zones = {}
    anat_src_img = keyframe_image if _has_real_ref_pixels(keyframe_image) else first_frame_in
    if isinstance(anat_src_img, torch.Tensor):
        try:
            from .engine_ez_04_cinematrix_krea2_sampler import compute_downscaled_latent_anatomy_zones
            anatomical_latent_zones = compute_downscaled_latent_anatomy_zones(anat_src_img, latent_h, latent_w)
        except Exception:
            anatomical_latent_zones = {}
    anat_face_crop = _prep_ref_img(anatomical_latent_zones.get('face_crop_bhwc')) if isinstance(anatomical_latent_zones, dict) else None
    anat_torso_crop = _prep_ref_img(anatomical_latent_zones.get('torso_crop_bhwc')) if isinstance(anatomical_latent_zones, dict) else None
    anat_pelvic_crop = _prep_ref_img(anatomical_latent_zones.get('pelvic_crop_bhwc')) if isinstance(anatomical_latent_zones, dict) else None
    has_dual_subj_dir = bool(re.search(r'(?i)(?:<\s*(?:(?:main[_\s-]*)?subject|character|char|karakt(?:ä|a)r)\s*[2-9]\s*>|\bcharacter\s*2\b|\binterview(?:ing|s|ed)?\b|\bco-?anchor\b|\btwo[-\s]?shot\b|\btwo\s+(?:characters|people|lovers)\b|\btvå\s+(?:personer|karaktärer)\b)', clean_full_prompt))
    primary_anchor_in = first_frame_in if first_frame_in is not None else r2_in
    allow_ref_vid_pixel_end = bool(str(production_mode).upper() == 'FL2VA' and not has_dual_subj_dir and primary_anchor_in is None)
    keyframe_relay_anchors = _synthesize_start_mid_end_keyframes(
        primary_anchor_in,
        reference_motion_video=reference_motion_video if allow_ref_vid_pixel_end else None,
        anatomical_zones=anatomical_latent_zones,
        target_w=w,
        target_h=h,
        allow_camera_movement=bool(allow_camera_movement),
    )
    (win0_start_img, win0_mid_img, win0_end_img) = _resolve_window_fl2va_start_mid_end(
        keyframe_relay_anchors,
        seg_idx=0,
        total_wins=num_macro_segments,
        handoff_img=primary_anchor_in,
    )
    has_explicit_fl2va_end = bool(allow_ref_vid_pixel_end and isinstance(reference_motion_video, torch.Tensor) and reference_motion_video.ndim == 4 and int(reference_motion_video.shape[0]) >= 3)
    h3_refmod_bundle = None
    if video_arch == 'minimax_h3' and isinstance(h3_refmod_spec, dict):
        try:
            from .engine_ez_h3_refpack import resolve_h3_refpack_bundle
            rm_src_06 = first_frame_in if isinstance(first_frame_in, torch.Tensor) else r2_in
            h3_refmod_bundle = resolve_h3_refpack_bundle(
                h3_refmod_spec,
                vae=video_vae,
                source_images=rm_src_06,
                audio_vae=audio_vae,
                arch='minimax_h3',
            )
            rm_hint_06 = str((h3_refmod_bundle or {}).get('prompt_hint') or '').strip()
            if rm_hint_06:
                if rm_hint_06.lower() not in str(first_act_prompt or '').lower():
                    first_act_prompt = f'{rm_hint_06}, {first_act_prompt}'.strip(', ')
                for _ai in range(len(act_prompts)):
                    if rm_hint_06.lower() not in str(act_prompts[_ai] or '').lower():
                        act_prompts[_ai] = f'{rm_hint_06}, {act_prompts[_ai]}'.strip(', ')
        except Exception:
            h3_refmod_bundle = None
    # Auto-synthesize a persistent FULL-CHARACTER Hero H3 RefPack visual anchor from r2_in (Slot 1/2 Hero Portrait)
    # whenever MiniMax H3 has a hero character image and no 'character' RefPack latent is loaded yet (or Hero Chain Lock is active).
    # This keeps full hairstyle length, eye color/glow, facial structure, and accessories locked across ALL 5s windows (W0..WN)!
    _bus_dict_06_rp = cinematrix_bus if isinstance(cinematrix_bus, dict) else {}
    _seq_ctx_06_rp = _bus_dict_06_rp.get('ez_sequencer_scene_ctx') if isinstance(_bus_dict_06_rp.get('ez_sequencer_scene_ctx'), dict) else {}
    hero_char_refpack_all_win_06 = bool(
        _bus_dict_06_rp.get('hero_char_refpack_all_windows', False)
        or _seq_ctx_06_rp.get('hero_char_refpack_all_windows', False)
    )
    post_stitch_bgm_expected_06 = bool(
        _bus_dict_06_rp.get('post_stitch_bgm_expected', False)
        or _seq_ctx_06_rp.get('post_stitch_bgm_expected', False)
    )
    story_timeline_lock_06 = bool(
        _bus_dict_06_rp.get('story_timeline_lock', _seq_ctx_06_rp.get('story_timeline_lock', True))
    )
    has_live_hero_char_anchor_06 = False
    if video_arch == 'minimax_h3' and _has_real_ref_pixels(r2_in) and video_vae is not None and (not is_crowd_mode):
        try:
            raw_ref_meta_r2 = ((h3_refmod_bundle or {}).get('minimax_refs') or (h3_refmod_bundle or {}).get('entries') or [])
            existing_roles_r2 = {
                str(ent.get('role') or '').strip().lower()
                for ent in raw_ref_meta_r2
                if isinstance(ent, dict) and str(ent.get('kind', 'image')) != 'audio'
            }
            if ('character' not in existing_roles_r2) or hero_char_refpack_all_win_06:
                from .engine_ez_h3_refpack import resolve_h3_refpack_bundle
                r2_hero_bundle = resolve_h3_refpack_bundle(
                    {
                        'enabled': True,
                        'force_live_rebuild': True,
                        'live_rgb_slots': {'character': r2_in[:1]},
                        'strength': 0.88,
                        'copies': 1,
                        'role_filter': 'ALL',
                        'step_curve': str((h3_refmod_bundle or {}).get('step_curve') or 'constant'),
                    },
                    vae=video_vae,
                    arch='minimax_h3',
                )
                if isinstance(r2_hero_bundle, dict) and r2_hero_bundle.get('latents'):
                    for _hm in (r2_hero_bundle.get('minimax_refs') or []):
                        if isinstance(_hm, dict) and _hm.get('kind') != 'audio':
                            _hm['is_hero_char_anchor'] = True
                            _hm['subject_id'] = 1
                    for _he in (r2_hero_bundle.get('entries') or []):
                        if isinstance(_he, dict) and _he.get('kind') != 'audio':
                            _he['is_hero_char_anchor'] = True
                            _he['subject_id'] = 1
                    if isinstance(h3_refmod_bundle, dict) and (h3_refmod_bundle.get('latents') or h3_refmod_bundle.get('audio_latent') is not None):
                        h3_refmod_bundle = dict(h3_refmod_bundle)
                        prev_mm_r2 = list(h3_refmod_bundle.get('minimax_refs') or [])
                        kept_vis_r2 = [m['latent'] for m in prev_mm_r2 if isinstance(m, dict) and m.get('kind') != 'audio' and str(m.get('role', '')).lower() != 'character' and isinstance(m.get('latent'), torch.Tensor)]
                        kept_mm_r2 = [m for m in prev_mm_r2 if isinstance(m, dict) and (m.get('kind') == 'audio' or str(m.get('role', '')).lower() != 'character')]
                        kept_ent_r2 = [m for m in (h3_refmod_bundle.get('entries') or prev_mm_r2) if isinstance(m, dict) and m.get('kind') != 'audio' and str(m.get('role', '')).lower() != 'character']
                        h3_refmod_bundle['latents'] = list(r2_hero_bundle.get('latents') or []) + kept_vis_r2
                        h3_refmod_bundle['minimax_refs'] = list(r2_hero_bundle.get('minimax_refs') or []) + [m for m in kept_mm_r2 if m.get('kind') != 'audio'] + [m for m in kept_mm_r2 if m.get('kind') == 'audio']
                        h3_refmod_bundle['entries'] = list(r2_hero_bundle.get('entries') or []) + kept_ent_r2
                    else:
                        h3_refmod_bundle = r2_hero_bundle
                    has_live_hero_char_anchor_06 = True
                    print('[EZ-06-HERO-REFPACK] 🧬 Auto-kodade hel hjältebild (Slot #2 r2_in) som beständigt H3 RefPack-karaktärsankare för samtliga 5s-fönster (W0..WN)!')
        except Exception:
            pass
    if video_arch == 'minimax_h3' and isinstance(r3_in, torch.Tensor) and video_vae is not None:
        try:
            omni_bus_06 = (cinematrix_bus.get('omni_reference_bundle') if (isinstance(cinematrix_bus, dict) and isinstance(cinematrix_bus.get('omni_reference_bundle'), dict)) else {})
            explicit_s3_override_06 = bool(omni_bus_06.get('has_explicit_slot3_override', False))
            raw_ref_meta_06 = ((h3_refmod_bundle or {}).get('minimax_refs') or (h3_refmod_bundle or {}).get('entries') or [])
            existing_roles_06 = {
                str(ent.get('role') or '').strip().lower()
                for ent in raw_ref_meta_06
                if isinstance(ent, dict) and str(ent.get('kind', 'image')) != 'audio'
            }
            if ('outfit' not in existing_roles_06) or explicit_s3_override_06:
                from .engine_ez_h3_refpack import resolve_h3_refpack_bundle
                s3_outfit_bundle = resolve_h3_refpack_bundle(
                    {
                        'enabled': True,
                        'force_live_rebuild': True,
                        'live_rgb_slots': {'outfit': r3_in},
                        'strength': 0.90,
                        'copies': 1,
                        'role_filter': 'ALL',
                        'step_curve': str((h3_refmod_bundle or {}).get('step_curve') or 'constant'),
                    },
                    vae=video_vae,
                    arch='minimax_h3',
                )
                if isinstance(s3_outfit_bundle, dict) and s3_outfit_bundle.get('latents'):
                    if isinstance(h3_refmod_bundle, dict) and (h3_refmod_bundle.get('latents') or h3_refmod_bundle.get('audio_latent') is not None):
                        h3_refmod_bundle = dict(h3_refmod_bundle)
                        prev_mm = list(h3_refmod_bundle.get('minimax_refs') or [])
                        if explicit_s3_override_06 and prev_mm:
                            kept_vis_lats = [m['latent'] for m in prev_mm if isinstance(m, dict) and m.get('kind') != 'audio' and str(m.get('role', '')).lower() != 'outfit' and isinstance(m.get('latent'), torch.Tensor)]
                            kept_mm = [m for m in prev_mm if isinstance(m, dict) and (m.get('kind') == 'audio' or str(m.get('role', '')).lower() != 'outfit')]
                            kept_ent = [m for m in (h3_refmod_bundle.get('entries') or prev_mm) if isinstance(m, dict) and m.get('kind') != 'audio' and str(m.get('role', '')).lower() != 'outfit']
                        else:
                            kept_vis_lats = list(h3_refmod_bundle.get('latents') or [])
                            kept_mm = prev_mm
                            kept_ent = list(h3_refmod_bundle.get('entries') or [])
                        h3_refmod_bundle['latents'] = kept_vis_lats + list(s3_outfit_bundle.get('latents') or [])
                        h3_refmod_bundle['minimax_refs'] = [m for m in kept_mm if m.get('kind') != 'audio'] + list(s3_outfit_bundle.get('minimax_refs') or []) + [m for m in kept_mm if m.get('kind') == 'audio']
                        h3_refmod_bundle['entries'] = kept_ent + list(s3_outfit_bundle.get('entries') or [])
                    else:
                        h3_refmod_bundle = s3_outfit_bundle
        except Exception:
            pass
    # Align RefPack tokens cleanly with the rendered keyframe_image while NEVER overwriting an explicit
    # Hero Character Anchor (r2_in / hero_char_refpack_all_win_06) with a potentially drifted Hard-Cut keyframe!
    #   1. Preserve 'is_hero_char_anchor' (or explicit hero RefPack character when hero_char_refpack_all_win_06 is ON)
    #      so original long hair, glowing eye color, and facial structure persist across ALL 5s windows (W0..WN).
    #   2. Align & deduplicate 'outfit' RefPack token to anat_torso_crop (from keyframe_image) unless overridden.
    #   3. Drop unaligned background 'location' visual tokens from H3 reference_latents.
    if video_arch == 'minimax_h3' and isinstance(h3_refmod_bundle, dict) and _has_real_ref_pixels(keyframe_image) and video_vae is not None:
        try:
            mm_after_06 = list(h3_refmod_bundle.get('minimax_refs') or [])
            roles_after_06 = {str(m.get('role') or '').lower() for m in mm_after_06 if isinstance(m, dict) and m.get('kind') != 'audio'}
            preserve_hero_char_token_06 = bool(has_live_hero_char_anchor_06 or hero_char_refpack_all_win_06)
            needs_char_align_06 = ('character' in roles_after_06) and (not preserve_hero_char_token_06)
            if needs_char_align_06 or ('outfit' in roles_after_06) or ('location' in roles_after_06):
                from .engine_ez_h3_refpack import _encode_visual_tensor, _pad_visual_latent_even, apply_blur_strength_to_ref_latent
                rm_str_06 = float(h3_refmod_bundle.get('strength', 1.0) or 1.0)
                kf_char_lat = _pad_visual_latent_even(
                    apply_blur_strength_to_ref_latent(
                        _encode_visual_tensor(video_vae, keyframe_image[:1]),
                        strength=rm_str_06,
                    )
                ) if needs_char_align_06 else None
                kf_outfit_src_06 = (
                    anat_torso_crop[:1]
                    if (isinstance(anat_torso_crop, torch.Tensor) and anat_torso_crop.ndim == 4 and int(anat_torso_crop.shape[0]) >= 1)
                    else keyframe_image[:1]
                )
                kf_outfit_lat = _pad_visual_latent_even(
                    apply_blur_strength_to_ref_latent(
                        _encode_visual_tensor(video_vae, kf_outfit_src_06),
                        strength=rm_str_06,
                    )
                ) if ('outfit' in roles_after_06) else None
                new_lats_06 = []
                new_mm_06 = []
                emitted_aligned_char_06 = False
                emitted_aligned_outfit_06 = False
                for m_item in mm_after_06:
                    if not isinstance(m_item, dict):
                        continue
                    m_copy = dict(m_item)
                    if m_copy.get('kind') != 'audio':
                        m_role_low = str(m_copy.get('role') or '').lower()
                        if m_role_low == 'location':
                            continue
                        if m_role_low == 'character' and needs_char_align_06 and (not bool(m_copy.get('is_hero_char_anchor', False))) and kf_char_lat is not None:
                            if emitted_aligned_char_06:
                                continue
                            emitted_aligned_char_06 = True
                            m_copy['latent'] = kf_char_lat.clone()
                            m_copy['latent_h'] = int(kf_char_lat.shape[-2])
                            m_copy['latent_w'] = int(kf_char_lat.shape[-1])
                            m_copy['subject_id'] = 1
                        elif m_role_low == 'outfit' and kf_outfit_lat is not None:
                            if emitted_aligned_outfit_06:
                                continue
                            emitted_aligned_outfit_06 = True
                            m_copy['latent'] = kf_outfit_lat.clone()
                            m_copy['latent_h'] = int(kf_outfit_lat.shape[-2])
                            m_copy['latent_w'] = int(kf_outfit_lat.shape[-1])
                        if isinstance(m_copy.get('latent'), torch.Tensor):
                            new_lats_06.append(m_copy['latent'])
                    new_mm_06.append(m_copy)
                h3_refmod_bundle = dict(h3_refmod_bundle)
                h3_refmod_bundle['latents'] = new_lats_06
                h3_refmod_bundle['minimax_refs'] = new_mm_06
                h3_refmod_bundle['entries'] = [dict(m) for m in new_mm_06 if m.get('kind') != 'audio']
        except Exception:
            pass
    # Detect whether an active dedicated Voice LoRA is loaded in EZ [05] so competing RefPack / Sound Pack
    # voice conditioning tracks (<Audio 1>) never fight the Voice LoRA's dialect/timbre across windows.
    has_dedicated_voice_lora_06 = False
    try:
        bus_vchk_06 = cinematrix_bus if isinstance(cinematrix_bus, dict) else {}
        for _vm_c06 in (active_model, video_model_fl2va, video_model_ref2va):
            _mo_c06 = getattr(_vm_c06, 'model_options', None) if _vm_c06 is not None else None
            if isinstance(_mo_c06, dict) and (bool(_mo_c06.get('ez_has_voice_lora', False)) or bool(_mo_c06.get('ez_voice_lora_names'))):
                has_dedicated_voice_lora_06 = True
                break
        if not has_dedicated_voice_lora_06 and (bool(bus_vchk_06.get('has_voice_lora', False)) or bool(bus_vchk_06.get('active_voice_loras'))):
            has_dedicated_voice_lora_06 = True
        if not has_dedicated_voice_lora_06:
            try:
                from .engine_ez_05_cinematrix_video_lora_stack import _is_voice_lora_name_or_meta as _is_vl_06
            except Exception:
                _is_vl_06 = lambda nm, _m=None: any(tk in str(nm or '').lower() for tk in ('voice', 'vocal', 'accent', 'audio_lora', 'speaker'))
            for _av_e06 in (bus_vchk_06.get('active_video_loras') or []):
                if isinstance(_av_e06, (list, tuple)) and len(_av_e06) >= 3:
                    _avn_06 = str(_av_e06[0] or '')
                    _av_v06 = abs(float(_av_e06[1] or 0.0))
                    _av_a06 = abs(float(_av_e06[2] or 0.0))
                    _av_vis06 = abs(float(_av_e06[3] if len(_av_e06) >= 4 else 1.0))
                    if _av_a06 >= 1e-04 and (_is_vl_06(_avn_06) or (_av_v06 * _av_vis06 < 1e-05)):
                        has_dedicated_voice_lora_06 = True
                        break
                elif isinstance(_av_e06, str) and _is_vl_06(_av_e06):
                    has_dedicated_voice_lora_06 = True
                    break
    except Exception:
        pass
    # Quarantine poisoned RefPack audio_latent if Suno [12] BGM Underlay / Instrumental was accidentally
    # baked into an existing disk RefPack's voice_audio, OR suppress competing RefPack voice when a dedicated
    # EZ [05] Voice LoRA is active (so <Audio 1> never fights the Voice LoRA's accent/timbre).
    _ref_has_audio_06 = bool(
        isinstance(h3_refmod_bundle, dict)
        and (
            h3_refmod_bundle.get('audio_latent') is not None
            or any(isinstance(m, dict) and str(m.get('kind', 'image')) == 'audio' for m in (h3_refmod_bundle.get('minimax_refs') or []))
        )
    )
    if video_arch == 'minimax_h3' and _ref_has_audio_06:
        try:
            cand_aud_lat_06 = h3_refmod_bundle.get('audio_latent')
            bus_chk_06 = cinematrix_bus if isinstance(cinematrix_bus, dict) else {}
            suno_chk_06 = bus_chk_06.get('suno_music_studio') if isinstance(bus_chk_06.get('suno_music_studio'), dict) else {}
            suno_is_bgm_underlay_06 = bool(
                suno_chk_06.get('active')
                and (
                    bool(suno_chk_06.get('instrumental_only', False))
                    or ('bgm_underlay' in str(suno_chk_06.get('performance_mode', '') or '').lower())
                    or str(bus_aud_dir_06 or '').strip().lower().startswith('sfx_speech_and_bgm_underlay')
                )
            )
            aud_lat_t_len_06 = int(cand_aud_lat_06.shape[-1]) if isinstance(cand_aud_lat_06, torch.Tensor) and cand_aud_lat_06.ndim >= 2 else 0
            suno_dur_06 = float(suno_chk_06.get('duration_sec', 0.0) or 0.0)
            exp_suno_aud_t_06 = int(round(suno_dur_06 * 25.0)) if suno_dur_06 > 1.0 else 0
            matches_suno_bgm_len_06 = bool(
                suno_is_bgm_underlay_06
                and aud_lat_t_len_06 >= 300
                and exp_suno_aud_t_06 > 0
                and abs(aud_lat_t_len_06 - exp_suno_aud_t_06) <= 25
            )
            if matches_suno_bgm_len_06:
                h3_refmod_bundle = dict(h3_refmod_bundle)
                h3_refmod_bundle['audio_latent'] = None
                h3_refmod_bundle['minimax_refs'] = [
                    m for m in (h3_refmod_bundle.get('minimax_refs') or [])
                    if isinstance(m, dict) and str(m.get('kind', 'image')) != 'audio'
                ]
                print(
                    f'[EZ-06-VOICE-GUARD] 🛡️ Detekterade att RefPack audio_latent ({aud_lat_t_len_06} tokens) matchar aktivt Suno [12] BGM-underlägg '
                    f'({exp_suno_aud_t_06} tokens) -> Stänger av BGM-kontaminerad RefPack-röst så syntackord aldrig läcker in i H3-dialogen!'
                )
            elif has_dedicated_voice_lora_06:
                h3_refmod_bundle = dict(h3_refmod_bundle)
                h3_refmod_bundle['audio_latent'] = None
                h3_refmod_bundle['minimax_refs'] = [
                    m for m in (h3_refmod_bundle.get('minimax_refs') or [])
                    if isinstance(m, dict) and str(m.get('kind', 'image')) != 'audio'
                ]
                print(
                    f'[EZ-06-VOICE-PRIORITY] 🎙️ Aktiv Voice LoRA i EZ [05] detekterad -> Kopplar bort konkurrerande RefPack-röstspår '
                    f'({aud_lat_t_len_06} tokens) så att röst-LoRAn styr dialekt & klangfärg exklusivt (visuell RefPack behålls 100%).'
                )
        except Exception:
            pass
    # Support EZ [12] / [16] Sound Pack reference audio in BOTH I2VA (FL2VA) and REF2VA modes
    # (yields automatically when a dedicated EZ [05] Voice LoRA is active so two voice identities never collide)
    if video_arch == 'minimax_h3' and audio_vae is not None and (not has_dedicated_voice_lora_06) and not (isinstance(h3_refmod_bundle, dict) and h3_refmod_bundle.get('audio_latent') is not None):
        try:
            bus_sp_06 = cinematrix_bus if isinstance(cinematrix_bus, dict) else {}
            suno_sp_06 = bus_sp_06.get('suno_music_studio') if isinstance(bus_sp_06.get('suno_music_studio'), dict) else {}
            sp_aud_cand_06 = bus_sp_06.get('sound_pack_ref_audio') or suno_sp_06.get('sound_pack_ref_audio')
            if isinstance(sp_aud_cand_06, dict) and isinstance(sp_aud_cand_06.get('waveform'), torch.Tensor):
                from .engine_ez_h3_refpack import is_bgm_or_non_voice_audio_input, _encode_audio_input
                if not is_bgm_or_non_voice_audio_input(sp_aud_cand_06)[0]:
                    sp_aud_lat_06 = _encode_audio_input(audio_vae, sp_aud_cand_06)
                    if isinstance(sp_aud_lat_06, torch.Tensor) and sp_aud_lat_06.numel() > 0:
                        if not isinstance(h3_refmod_bundle, dict):
                            h3_refmod_bundle = {'latents': [], 'minimax_refs': [], 'entries': [], 'step_curve': 'constant', 'role_filter': 'voice'}
                        else:
                            h3_refmod_bundle = dict(h3_refmod_bundle)
                        h3_refmod_bundle['audio_latent'] = sp_aud_lat_06
                        mm_cur_06 = list(h3_refmod_bundle.get('minimax_refs') or [])
                        mm_cur_06.append({'kind': 'audio', 'latent': sp_aud_lat_06, 'slot_label': 'voice_audio'})
                        h3_refmod_bundle['minimax_refs'] = mm_cur_06
                        print(f'[EZ-06-VOICE-PACK] 🎙️ Kodade Sound Pack / Voice Pack-referens ({tuple(sp_aud_lat_06.shape)}) för aktiv H3-röstinjektion.')
        except Exception:
            pass
    batch_clip = _BatchPreEncodeClipWrapper(video_clip, act_prompts, negative_prompt, multi_segment=(num_macro_segments > 1))
    ref2va_w0_kf_lat = None
    has_explicit_extra_refs = any((isinstance(im, torch.Tensor) and im.ndim == 4 for im in (r2_in, r3_in, r4_in)))
    if video_arch == 'minimax_h3':
        try:
            from comfy_extras.nodes_minimax_h3 import MiniMaxH3ImageToVideo
            h3_res = None
            if use_ref_model and audio_vae is not None:
                try:
                    from comfy_extras.nodes_minimax_h3 import MiniMaxH3ReferenceToVideo
                    bus_dict_06 = cinematrix_bus if isinstance(cinematrix_bus, dict) else {}
                    suno_bus_06 = bus_dict_06.get('suno_music_studio') if isinstance(bus_dict_06.get('suno_music_studio'), dict) else {}
                    cov_free_cam_06 = bool(bus_dict_06.get('coverage_free_3d_camera', False))
                    from .engine_ez_h3_refpack import is_bgm_or_non_voice_audio_input
                    cov_ref_vid_06 = bus_dict_06.get('coverage_ref_video')
                    cov_ref_vid_aud_06 = bus_dict_06.get('coverage_ref_video_audio')
                    if is_bgm_or_non_voice_audio_input(cov_ref_vid_aud_06)[0]:
                        cov_ref_vid_aud_06 = None
                    sp_ref_aud_06 = None if has_dedicated_voice_lora_06 else (bus_dict_06.get('sound_pack_ref_audio') or suno_bus_06.get('sound_pack_ref_audio'))
                    if sp_ref_aud_06 is not None and is_bgm_or_non_voice_audio_input(sp_ref_aud_06)[0]:
                        sp_ref_aud_06 = None
                    ref_vids_arg_06 = [cov_ref_vid_06] if isinstance(cov_ref_vid_06, torch.Tensor) and cov_ref_vid_06.ndim == 4 and int(cov_ref_vid_06.shape[0]) >= 2 else None
                    ref_vid_auds_arg_06 = [cov_ref_vid_aud_06] if (ref_vids_arg_06 is not None and isinstance(cov_ref_vid_aud_06, dict) and isinstance(cov_ref_vid_aud_06.get('waveform'), torch.Tensor)) else None
                    ref_auds_arg_06 = [sp_ref_aud_06] if ((not has_dedicated_voice_lora_06) and isinstance(sp_ref_aud_06, dict) and isinstance(sp_ref_aud_06.get('waveform'), torch.Tensor)) else None
                    if (not cov_free_cam_06) and isinstance(first_frame_in, torch.Tensor) and first_frame_in.ndim == 4:
                        eff_kf_outfit_06 = (
                            anat_torso_crop
                            if (isinstance(anat_torso_crop, torch.Tensor) and anat_torso_crop.ndim == 4 and isinstance(r3_in, torch.Tensor))
                            else None
                        )
                        ref_list = [im for im in (first_frame_in, r2_in, eff_kf_outfit_06) if isinstance(im, torch.Tensor) and im.ndim == 4]
                        try:
                            enc_r0 = video_vae.encode(first_frame_in).detach().cpu()
                            if enc_r0.ndim == 4:
                                enc_r0 = enc_r0.unsqueeze(2)
                            if enc_r0.ndim == 5 and int(enc_r0.shape[2]) >= 1:
                                ref2va_w0_kf_lat = enc_r0[:, :, 0:1, :, :].float()
                        except Exception:
                            ref2va_w0_kf_lat = None
                    else:
                        eff_r2 = r2_in if isinstance(r2_in, torch.Tensor) else anat_face_crop
                        eff_r3 = r3_in if isinstance(r3_in, torch.Tensor) else anat_torso_crop
                        eff_r4 = r4_in if isinstance(r4_in, torch.Tensor) else (anat_pelvic_crop if is_nsfw else None)
                        ref_list = [im for im in (eff_r2, eff_r3, eff_r4) if isinstance(im, torch.Tensor) and im.ndim == 4]
                    ref_batch = torch.cat(ref_list, dim=0) if ref_list else None
                    h3_res = MiniMaxH3ReferenceToVideo.execute(batch_clip, video_vae, audio_vae, first_act_prompt, w, h, seg1_frames, 'match', ref_batch, ref_vids_arg_06, ref_vid_auds_arg_06, ref_auds_arg_06)
                    if h3_res is not None and video_model_ref2va is not None:
                        try:
                            from .engine_ez_05_cinematrix_video_lora_stack import materialize_deferred_ref2va_model
                            active_model = materialize_deferred_ref2va_model(video_model_ref2va)
                        except Exception:
                            active_model = video_model_ref2va
                except Exception:
                    h3_res = None
            if h3_res is None:
                if use_ref_model and video_model_fl2va is not None:
                    active_model = video_model_fl2va
                start_img = win0_start_img if win0_start_img is not None else primary_anchor_in
                use_dual_anchor = bool(has_explicit_fl2va_end)
                end_img_arg = (win0_end_img if win0_end_img is not None else start_img) if (start_img is not None and use_dual_anchor) else None
                h3_res = MiniMaxH3ImageToVideo.execute(batch_clip, video_vae, first_act_prompt, w, h, seg1_frames, start_img, end_img_arg)
            positive_cond = _offload_cond_list(h3_res[0])
            h3_lat_dict = h3_res[1]
            base_latent = h3_lat_dict['samples'] if isinstance(h3_lat_dict, dict) and 'samples' in h3_lat_dict else h3_lat_dict
            if isinstance(h3_lat_dict, dict) and 'noise_mask' in h3_lat_dict:
                h3_noise_mask = h3_lat_dict['noise_mask']
                if isinstance(h3_noise_mask, torch.Tensor) and h3_noise_mask.ndim == 5 and int(h3_noise_mask.shape[2]) >= 3 and end_img_arg is not None:
                    h3_noise_mask = h3_noise_mask.clone()
                    end_min_noise = 0.28 if has_explicit_fl2va_end else 0.45
                    h3_noise_mask[:, :, -1:, :, :] = torch.clamp(h3_noise_mask[:, :, -1:, :, :], min=end_min_noise)
            if str(negative_prompt or '').strip() and video_clip is not None:
                try:
                    pos_meta_h3 = dict(positive_cond[0][1]) if positive_cond and len(positive_cond[0]) > 1 and isinstance(positive_cond[0][1], dict) else {}
                    win0_is_vocal_06 = bool(window_vocal_flags[0]) if window_vocal_flags else bool(is_vocal_scene)
                    eff_w0_neg_06 = (
                        _build_silent_window_negative_prompt(negative_prompt)
                        if (bool(is_vocal_scene) and not win0_is_vocal_06)
                        else str(negative_prompt).strip()
                    )
                    neg_clean_h3 = str(eff_w0_neg_06).strip()
                    try:
                        from .engine_ez_02_cinematrix_qwenvl_timeline import sanitize_modern_dit_negative_prompt
                        neg_clean_h3 = sanitize_modern_dit_negative_prompt(neg_clean_h3, strip_audio_video=False, strip_cjk=True, max_terms=64) or neg_clean_h3
                    except Exception:
                        pass
                    raw_neg_h3 = None
                    try:
                        from .engine_ez_multi_prompt_sequencer import get_or_encode_cached_conditioning
                        (raw_neg_h3, neg_h3_hit) = get_or_encode_cached_conditioning(
                            video_clip,
                            neg_clean_h3,
                            namespace=f'video_{video_arch}',
                            role='vid_neg',
                            offload_cpu=True,
                        )
                        if not neg_h3_hit:
                            try:
                                from .engine_ez_01_cinematrix_canvas_ingest import enforce_cinematrix_thermal_shield
                                enforce_cinematrix_thermal_shield('Director-H3-TE-Neg', tier_profile=prof, force_inter_stage_pause=True)
                            except Exception:
                                pass
                    except Exception:
                        raw_neg_h3 = _offload_cond_list(video_clip.encode_from_tokens_scheduled(video_clip.tokenize(neg_clean_h3)))
                    pre_encoded_clip_cache[f'__EZ_PURE_TEXT__::{neg_clean_h3}'] = raw_neg_h3
                    negative_cond = [[item[0], {**pos_meta_h3, **(dict(item[1]) if len(item) > 1 and isinstance(item[1], dict) else {})}] for item in raw_neg_h3]
                except Exception:
                    negative_cond = [[torch.zeros_like(t[0]), dict(t[1])] for t in positive_cond]
            else:
                negative_cond = [[torch.zeros_like(t[0]), dict(t[1])] for t in positive_cond]
            for enc_act in batch_clip.act_cond_lists:
                if isinstance(enc_act, list) and len(enc_act) > 0 and isinstance(enc_act[0][0], torch.Tensor):
                    act_tensors.append(enc_act[0][0].detach().cpu())
        except Exception:
            positive_cond = None
            negative_cond = None
            base_latent = None
    elif video_arch in ('wan22', 'wan21'):
        try:
            pos_tokens = batch_clip.tokenize(first_act_prompt)
            pos_raw = _offload_cond_list(batch_clip.encode_from_tokens_scheduled(pos_tokens))
            try:
                from .engine_ez_multi_prompt_sequencer import get_or_encode_cached_conditioning
                (neg_raw, _) = get_or_encode_cached_conditioning(
                    video_clip,
                    str(negative_prompt or ''),
                    namespace=f'video_{video_arch}',
                    role='vid_neg',
                    offload_cpu=True,
                )
            except Exception:
                neg_tokens = video_clip.tokenize(str(negative_prompt or ''))
                neg_raw = _offload_cond_list(video_clip.encode_from_tokens_scheduled(neg_tokens))
            import comfy_extras.nodes_wan as nodes_wan
            if video_arch == 'wan22' and hasattr(nodes_wan, 'Wan22ImageToVideoLatent'):
                wan_lat_res = nodes_wan.Wan22ImageToVideoLatent.execute(video_vae, w, h, seg1_frames, 1, first_frame_in)
                w_dict = wan_lat_res[0]
                positive_cond = pos_raw
                negative_cond = neg_raw
                base_latent = w_dict['samples']
                h3_noise_mask = w_dict.get('noise_mask')
            elif hasattr(nodes_wan, 'WanImageToVideo'):
                wan_end_arg = win0_end_img if has_explicit_fl2va_end else None
                wan_res = nodes_wan.WanImageToVideo.execute(pos_raw, neg_raw, video_vae, w, h, seg1_frames, 1, first_frame_in, wan_end_arg)
                positive_cond = _offload_cond_list(wan_res[0])
                negative_cond = _offload_cond_list(wan_res[1])
                w_dict = wan_res[2]
                base_latent = w_dict['samples'] if isinstance(w_dict, dict) and 'samples' in w_dict else w_dict
                h3_noise_mask = w_dict.get('noise_mask') if isinstance(w_dict, dict) else None
            for enc_act in batch_clip.act_cond_lists:
                if isinstance(enc_act, list) and len(enc_act) > 0 and isinstance(enc_act[0][0], torch.Tensor):
                    act_tensors.append(enc_act[0][0].detach().cpu())
        except Exception:
            positive_cond = None
            negative_cond = None
            base_latent = None
    if positive_cond is None or negative_cond is None or base_latent is None:
        pos_tokens = batch_clip.tokenize(first_act_prompt)
        positive_cond = _offload_cond_list(batch_clip.encode_from_tokens_scheduled(pos_tokens))
        if str(negative_prompt or '').strip() and video_clip is not None:
            try:
                pos_meta_fb = dict(positive_cond[0][1]) if positive_cond and len(positive_cond[0]) > 1 and isinstance(positive_cond[0][1], dict) else {}
                neg_clean_fb = str(negative_prompt).strip()
                try:
                    from .engine_ez_multi_prompt_sequencer import get_or_encode_cached_conditioning
                    (raw_neg_fb, _) = get_or_encode_cached_conditioning(
                        video_clip,
                        neg_clean_fb,
                        namespace=f'video_{video_arch}_fb',
                        role='vid_neg',
                        offload_cpu=True,
                    )
                except Exception:
                    neg_tokens = video_clip.tokenize(neg_clean_fb)
                    raw_neg_fb = _offload_cond_list(video_clip.encode_from_tokens_scheduled(neg_tokens))
                pre_encoded_clip_cache[f'__EZ_PURE_TEXT__::{neg_clean_fb}'] = raw_neg_fb
                negative_cond = [[item[0], {**pos_meta_fb, **(dict(item[1]) if len(item) > 1 and isinstance(item[1], dict) else {})}] for item in raw_neg_fb]
            except Exception:
                negative_cond = [[torch.zeros_like(t[0]), dict(t[1])] for t in positive_cond]
        else:
            negative_cond = [[torch.zeros_like(t[0]), dict(t[1])] for t in positive_cond]
        pre_encoded_clip_cache[first_act_prompt] = positive_cond
        latent_ch = int(getattr(latent_fmt, 'latent_channels', getattr(video_vae, 'latent_channels', 16 if video_arch in ('wan21', 'hunyuan_video') else 48 if video_arch == 'wan22' else 24)))
        fsm = getattr(video_vae, 'first_stage_model', None)
        if hasattr(fsm, 'latents_mean') and getattr(fsm.latents_mean, 'ndim', 0) >= 2:
            latent_ch = int(fsm.latents_mean.shape[1])
        base_latent = torch.zeros((1, latent_ch, latent_t, latent_h, latent_w), dtype=torch.float32, device='cpu')
        if first_frame_in is not None and eff_production_mode in ('I2VA', 'FL2VA', 'I2V', 'REF2VA'):
            try:
                try:
                    encoded_kf = video_vae.encode(first_frame_in).detach().cpu()
                except Exception:
                    if aggressive_purge:
                        comfy.model_management.soft_empty_cache()
                    encoded_kf = video_vae.encode_tiled(first_frame_in, tile_x=tile_sz, tile_y=tile_sz).detach().cpu()
                if encoded_kf.ndim == 4:
                    encoded_kf = encoded_kf.unsqueeze(2)
                ch = min(base_latent.shape[1], encoded_kf.shape[1])
                t_copy = min(base_latent.shape[2], encoded_kf.shape[2])
                base_latent[:, :ch, :t_copy, :, :] = encoded_kf[:, :ch, :t_copy, :latent_h, :latent_w]
                h3_noise_mask = torch.ones((1, 1, latent_t, 1, 1), dtype=torch.float32, device='cpu')
                h3_noise_mask[:, :, :t_copy, :, :] = 0.0
            except Exception:
                pass
    try:
        from .engine_ez_01_cinematrix_canvas_ingest import enforce_cinematrix_thermal_shield
        enforce_cinematrix_thermal_shield('Director-H3-Kinematic-Proj', tier_profile=prof, force_inter_stage_pause=True)
    except Exception:
        pass
    s5_focus_low_06 = str(slot5_focus_mode or '').strip().lower()
    is_s5_prompt_only_06 = s5_focus_low_06.startswith('vlm_action_and_event_to_prompt_only')
    is_s5_hybrid_pulse_06 = s5_focus_low_06.startswith('hybrid_vlm_event_prompt')
    is_s5_action_only_06 = s5_focus_low_06.startswith('action_only_choreography_override')
    if is_s5_prompt_only_06 or is_s5_action_only_06:
        eff_motion_transfer_str = 0.0
        if reference_motion_video is not None or is_s5_action_only_06:
            print(f"[EZ-06-SLOT5-ACTION-ONLY] 🛡️ Pure Action-Only / Prompt-Only Choreography active (eff_motion_transfer_strength=0.00, 0% 3DVAE ref-video background/appearance bleed — 100% Slot #4/Keyframe + VLM choreography).")
    elif is_s5_hybrid_pulse_06:
        eff_motion_transfer_str = min(0.42, float(motion_transfer_strength))
    else:
        eff_motion_transfer_str = float(motion_transfer_strength)
    (positive_cond, negative_cond) = project_video_kinematic_conditioning(video_clip, positive_cond, negative_cond, resolved_physics_mode, is_nsfw=is_nsfw, video_arch=video_arch, motion_physics_mode=motion_physics_mode, motion_strength=float(eff_motion_transfer_str if eff_motion_transfer_str > 0.0 else motion_transfer_strength))
    if video_arch == 'minimax_h3' and isinstance(h3_refmod_bundle, dict) and (h3_refmod_bundle.get('latents') or h3_refmod_bundle.get('audio_latent') is not None):
        try:
            from .engine_ez_h3_refpack import inject_h3_refpacks_into_conditioning
            rm_curve_06 = str(h3_refmod_bundle.get('step_curve', 'constant') or 'constant')
            win0_allow_voice_ref_06 = bool(window_vocal_flags[0]) if window_vocal_flags else bool(is_vocal_scene)
            raw_mm_06 = h3_refmod_bundle.get('minimax_refs')
            if win0_allow_voice_ref_06:
                rm_mm_06 = raw_mm_06
                rm_aud_06 = h3_refmod_bundle.get('audio_latent')
            else:
                rm_mm_06 = [m for m in (raw_mm_06 or []) if isinstance(m, dict) and str(m.get('kind', 'image')) != 'audio'] if isinstance(raw_mm_06, list) else raw_mm_06
                rm_aud_06 = None
            if (h3_refmod_bundle.get('latents') or rm_aud_06 is not None):
                rm_mm_neg_06 = [m for m in (rm_mm_06 or []) if isinstance(m, dict) and str(m.get('kind', 'image')) != 'audio'] if isinstance(rm_mm_06, list) else rm_mm_06
                positive_cond = inject_h3_refpacks_into_conditioning(
                    positive_cond,
                    h3_refmod_bundle.get('latents') or [],
                    step_curve=rm_curve_06,
                    is_video=True,
                    minimax_refs=rm_mm_06,
                    audio_latent=rm_aud_06,
                )
                # Exclude RefPack/Sound Pack audio_latent from negative_cond so NAG/CFG never cancels out voice reference guidance
                if h3_refmod_bundle.get('latents') or rm_mm_neg_06:
                    negative_cond = inject_h3_refpacks_into_conditioning(
                        negative_cond,
                        h3_refmod_bundle.get('latents') or [],
                        step_curve=rm_curve_06,
                        is_video=True,
                        minimax_refs=rm_mm_neg_06,
                        audio_latent=None,
                    )
                positive_cond = _offload_cond_list(positive_cond)
                negative_cond = _offload_cond_list(negative_cond)
            print(
                f"[EZ-06-H3-REFPACK] 📦 Injicerade {len(h3_refmod_bundle.get('latents') or [])} RefPack-latenter "
                f"(audio={'YES' if rm_aud_06 is not None else 'MUTED_SILENT_W0'}, role_filter={h3_refmod_bundle.get('role_filter', 'ALL')}, curve={rm_curve_06}) i EZ [06] Director."
            )
        except Exception:
            pass
    total_latent_t = _h3_frames_to_video_tokens(total_frames) if video_arch == 'minimax_h3' else max(1, (total_frames - 1) // 4 + 1)
    eff_entry_s_06 = max(0.0, float(slot5_timeline_entry_sec or 0.0))
    eff_s5_dur_06 = max(0.0, float(slot5_actual_duration_sec or 0.0))
    eff_exit_s_06 = (
        min(float(eff_duration), eff_entry_s_06 + eff_s5_dur_06)
        if eff_s5_dur_06 > 0.15
        else float(eff_duration)
    )
    has_subspan_mocap_bounds = (eff_entry_s_06 >= 0.5) or (eff_exit_s_06 < float(eff_duration) - 0.35)
    pose_div_06 = float(eff_cross_geom_06.get('cross_slot_pose_divergence', 0.0) or 0.0)
    if is_s5_prompt_only_06 or is_s5_action_only_06 or reference_motion_video is None:
        mocap_latent_deltas = None
    elif has_subspan_mocap_bounds and float(eff_duration) > 1.0 and total_latent_t >= 3:
        entry_lat_idx = (
            min(total_latent_t - 2, max(1, int(round((eff_entry_s_06 / max(1.0, float(eff_duration))) * float(total_latent_t)))))
            if eff_entry_s_06 >= 0.5
            else 0
        )
        exit_lat_idx = (
            min(total_latent_t, max(entry_lat_idx + 2, int(round((eff_exit_s_06 / max(1.0, float(eff_duration))) * float(total_latent_t)))))
            if eff_exit_s_06 < float(eff_duration) - 0.35
            else total_latent_t
        )
        span_lat_t = max(2, exit_lat_idx - entry_lat_idx)
        sub_deltas = _extract_latent_motion_capture_deltas(reference_motion_video, video_vae, w, h, span_lat_t, tile_sz=tile_sz, target_first_frame=first_frame_in, slot5_focus_mode=slot5_focus_mode)
        if isinstance(sub_deltas, torch.Tensor) and sub_deltas.ndim == 5:
            mocap_latent_deltas = torch.zeros((int(sub_deltas.shape[0]), int(sub_deltas.shape[1]), int(total_latent_t), int(sub_deltas.shape[3]), int(sub_deltas.shape[4])), dtype=sub_deltas.dtype, device=sub_deltas.device)
            copy_t = min(span_lat_t, int(sub_deltas.shape[2]), total_latent_t - entry_lat_idx)
            mocap_latent_deltas[:, :, entry_lat_idx:entry_lat_idx + copy_t, :, :] = sub_deltas[:, :, :copy_t, :, :]
            if pose_div_06 >= 0.24 and copy_t >= 2:
                ramp_len = min(copy_t, max(2, int(round(float(total_latent_t) / float(max(1, num_macro_segments))))))
                atten = max(0.35, 1.0 - 0.55 * pose_div_06)
                for r_i in range(ramp_len):
                    w_r = atten * 0.5 * (1.0 - math.cos(math.pi * float(r_i + 1) / float(ramp_len)))
                    mocap_latent_deltas[:, :, entry_lat_idx + r_i:entry_lat_idx + r_i + 1, :, :] = mocap_latent_deltas[:, :, entry_lat_idx + r_i:entry_lat_idx + r_i + 1, :, :] * float(w_r)
            if (entry_lat_idx + copy_t) < total_latent_t and copy_t >= 3:
                fade_len = min(max(2, copy_t // 4), 4)
                for f_i in range(fade_len):
                    idx_f = entry_lat_idx + copy_t - fade_len + f_i
                    w_out = 0.5 * (1.0 + math.cos(math.pi * float(f_i + 1) / float(fade_len + 1)))
                    mocap_latent_deltas[:, :, idx_f:idx_f + 1, :, :] = mocap_latent_deltas[:, :, idx_f:idx_f + 1, :, :] * float(w_out)
        else:
            mocap_latent_deltas = None
    else:
        mocap_latent_deltas = _extract_latent_motion_capture_deltas(reference_motion_video, video_vae, w, h, total_latent_t, tile_sz=tile_sz, target_first_frame=first_frame_in, slot5_focus_mode=slot5_focus_mode)
        if isinstance(mocap_latent_deltas, torch.Tensor) and mocap_latent_deltas.ndim == 5 and pose_div_06 >= 0.24 and int(mocap_latent_deltas.shape[2]) >= 2:
            ramp_len = min(int(mocap_latent_deltas.shape[2]), max(2, int(round(float(total_latent_t) / float(max(1, num_macro_segments))))))
            atten = max(0.35, 1.0 - 0.55 * pose_div_06)
            for r_i in range(ramp_len):
                w_r = atten * 0.5 * (1.0 - math.cos(math.pi * float(r_i + 1) / float(ramp_len)))
                mocap_latent_deltas[:, :, r_i:r_i + 1, :, :] = mocap_latent_deltas[:, :, r_i:r_i + 1, :, :] * float(w_r)
    if video_arch == 'minimax_h3':
        try:
            from comfy.nested_tensor import NestedTensor
            t_existing = list(base_latent.tensors) if hasattr(base_latent, 'tensors') else ([base_latent] if isinstance(base_latent, torch.Tensor) else [])
            if len(t_existing) == 1 and isinstance(t_existing[0], torch.Tensor):
                vid_5d = t_existing[0]
                aud_t_len = _h3_frames_to_audio_tokens(seg1_frames, frame_rate)
                aud_4d = torch.zeros((int(vid_5d.shape[0]), 32, 2, aud_t_len), dtype=vid_5d.dtype, device=vid_5d.device)
                base_latent = NestedTensor([vid_5d, aud_4d])
                if isinstance(h3_noise_mask, torch.Tensor):
                    am_4d = torch.ones((int(vid_5d.shape[0]), 1, 1, aud_t_len), dtype=h3_noise_mask.dtype, device=h3_noise_mask.device)
                    h3_noise_mask = NestedTensor([h3_noise_mask, am_4d])
        except Exception:
            pass
    try:
        if len(act_tensors) > 0 and '' not in pre_encoded_clip_cache:
            pre_encoded_clip_cache[''] = [[torch.zeros_like(act_tensors[0]), {}]]
        if len(act_tensors) >= 2 and isinstance(positive_cond, list) and (len(positive_cond) > 0) and (len(positive_cond[0]) > 1) and isinstance(positive_cond[0][1], dict):
            positive_cond[0][1]['ez_chronological_act_tensors'] = act_tensors
    except Exception:
        pass
    if aggressive_purge or not bool(prof.get('persistent_vram_weights', False)):
        loaded_list = getattr(comfy.model_management, 'current_loaded_models', None)
        if isinstance(loaded_list, list):
            while len(loaded_list) > 0:
                lm = loaded_list.pop()
                try:
                    lm.currently_used = False
                    lm.model_unload()
                except Exception:
                    pass
        if hasattr(comfy.model_management, 'unload_all_models'):
            comfy.model_management.unload_all_models()
        comfy.model_management.soft_empty_cache()
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    s_kf_out = keyframe_relay_anchors[0] if len(keyframe_relay_anchors) >= 1 else first_frame_in
    m_kf_out = keyframe_relay_anchors[1] if len(keyframe_relay_anchors) >= 2 else s_kf_out
    e_kf_out = keyframe_relay_anchors[2] if len(keyframe_relay_anchors) >= 3 else s_kf_out
    is_crowd_mode = any(str(subject_stance_posture or '').strip().lower().startswith(k) for k in ('standing_social', 'epic_battlefield', 'nsfw_threesome', 'nsfw_orgy'))
    cont_ctx = {'video_arch': video_arch, 'video_clip': video_clip, 'video_vae': video_vae, 'audio_vae': audio_vae, 'video_model_ref2va': video_model_ref2va if has_true_ref2va_unet else None, 'has_true_ref2va_unet': bool(has_true_ref2va_unet), 'has_slot5_ref_video': bool(has_slot5_ref_cut_auth), 'has_dedicated_voice_lora': bool(has_dedicated_voice_lora_06), 'width': int(w), 'height': int(h), 'frame_rate': float(frame_rate), 'production_mode': str(eff_production_mode), 'requested_production_mode': str(production_mode), 'style_target': str(style_target or ''), 'camera_zoom': str(camera_zoom or ''), 'vid_char_trigs': list(vid_char_trigs), 'vid_voice_trigs': list(vid_voice_trigs), 'has_explicit_fl2va_end': bool(has_explicit_fl2va_end), 'has_explicit_extra_refs': bool(has_explicit_extra_refs), 'ref2va_w0_kf_latent': ref2va_w0_kf_lat, 'act_prompts': list(act_prompts), 'window_shot_scales': list(window_shot_scales), 'window_vocal_flags': list(window_vocal_flags), 'audio_soundtrack_mode': str(bus_aud_dir_06 or ''), 'no_model_music': bool(no_model_music_06), 'prompt_wants_diegetic_music': bool(prompt_wants_diegetic_music_06), 'post_stitch_bgm_expected': bool(post_stitch_bgm_expected_06), 'hero_char_refpack_all_windows': bool(hero_char_refpack_all_win_06), 'story_timeline_lock': bool(story_timeline_lock_06), 'window_state_shift_flags': list(window_state_shift_flags), 'window_vl_handoff_flags': list(window_vl_handoff_flags), 'window_rear_view_flags': list(window_rear_view_flags), 'window_framing_follow_flags': list(window_framing_follow_flags), 'slot5_cross_slot_geometry': dict(eff_cross_geom_06), 'slot5_timeline_entry_sec': float(eff_entry_s_06), 'slot5_actual_duration_sec': float(eff_s5_dur_06), 'slot5_timeline_exit_sec': float(eff_exit_s_06), 'slot5_focus_mode': str(slot5_focus_mode or ''), 'sanitizer_version': 'v151_prompt_aware_music_and_cut_guard', 'timeline_prompt': str(clean_full_prompt or first_act_prompt or ''), 'raw_timeline_prompt': str(timeline_prompt or ''), 'user_scene_input': str(eff_user_scene_in), 'rating_tier': str(rating_tier or 'uncensored_action'), 'negative_prompt': str(negative_prompt or ''), 'raw_motion_physics_mode': str(motion_physics_mode or ''), 'is_non_human_subject': bool(dir_auth_full['is_non_human']), 'tile_size': int(tile_sz), 'first_frame_in': first_frame_in, 'start_keyframe': s_kf_out, 'mid_keyframe': m_kf_out, 'end_keyframe': e_kf_out, 'r2_in': r2_in, 'r3_in': r3_in, 'r4_in': r4_in, 'anat_face_crop': anat_face_crop, 'anat_torso_crop': anat_torso_crop, 'anat_pelvic_crop': anat_pelvic_crop if is_nsfw else None, 'keyframe_relay_anchors': keyframe_relay_anchors, 'pre_encoded_clip_cache': pre_encoded_clip_cache, 'num_macro_segments': int(num_macro_segments), 'macro_segment_frames': int(seg1_frames), 'total_target_frames': int(total_frames), 'window_horizon_seconds': float(eff_horizon_sec), 'temporal_window_horizon': str(temporal_window_horizon), 'pro_focus_seam_active': bool(pro_focus_seam_active), 'motion_physics_mode': resolved_physics_mode, 'motion_transfer_strength': float(eff_motion_transfer_str), 'mocap_latent_deltas': mocap_latent_deltas, 'anatomical_latent_zones': anatomical_latent_zones, 'pro_speaker_routing': pro_speaker_routing, 'is_nsfw': bool(is_nsfw), 'is_vocal_scene': bool(is_vocal_scene), 'allow_camera_movement': bool(allow_camera_movement), 'subject_stance_posture': str(subject_stance_posture), 'body_choreography_preset': str(body_choreography_preset), 'camera_trajectory_arc': str(camera_trajectory_arc), 'scene_continuity_mode': str(scene_continuity_mode), 'resolved_scene_continuity_mode': str(resolved_continuity_mode), 'editorial_scenecut_indices': list(editorial_scenecut_indices), 'is_multi_subject_crowd': bool(is_crowd_mode), 'h3_refpack_bundle': h3_refmod_bundle, 'h3_refpack_spec': h3_refmod_spec, 'h3_refmod_bundle': h3_refmod_bundle, 'h3_refmod_spec': h3_refmod_spec, 'h3_phase_lock_cycles': str(h3_phase_lock_cycles or H3_PHASE_LOCK_CYCLE_MODES[0]), 'h3_total_cycles': int(h3_phase_cfg['total_cycles']), 'h3_soft_ramp_tokens': int(h3_phase_cfg['ramp_tokens']), 'h3_overlap_tokens': int(eff_overlap_t), 'h3_overlap_frames': int(ov_px), 'h3_hard_lock_tokens': int(h3_phase_cfg['hard_lock_tokens'])}
    latent_dict = {'samples': base_latent, 'overlap_frames': int(ov_px if video_arch == 'minimax_h3' else overlap_frames), 'h3_phase_lock_cycles': str(h3_phase_lock_cycles or H3_PHASE_LOCK_CYCLE_MODES[0]), 'h3_total_cycles': int(h3_phase_cfg['total_cycles']), 'h3_soft_ramp_tokens': int(h3_phase_cfg['ramp_tokens']), 'h3_overlap_tokens': int(eff_overlap_t), 'h3_overlap_frames': int(ov_px), 'h3_hard_lock_tokens': int(h3_phase_cfg['hard_lock_tokens']), 'total_frames': int(total_frames), 'frame_rate': float(frame_rate), 'production_mode': str(eff_production_mode), 'requested_production_mode': str(production_mode), 'has_true_ref2va_unet': bool(has_true_ref2va_unet), 'has_slot5_ref_video': bool(has_slot5_ref_cut_auth), 'has_dedicated_voice_lora': bool(has_dedicated_voice_lora_06), 'style_target': str(style_target or ''), 'camera_zoom': str(camera_zoom or ''), 'hardware_tier_profile': prof, 'window_horizon_seconds': float(eff_horizon_sec), 'temporal_window_horizon': str(temporal_window_horizon), 'pro_focus_seam_active': bool(pro_focus_seam_active), 'motion_physics_mode': resolved_physics_mode, 'raw_motion_physics_mode': str(motion_physics_mode or ''), 'motion_transfer_strength': float(eff_motion_transfer_str), 'mocap_latent_deltas': mocap_latent_deltas, 'anatomical_latent_zones': anatomical_latent_zones, 'pro_speaker_routing': pro_speaker_routing, 'is_vocal_scene': bool(is_vocal_scene), 'is_non_human_subject': bool(dir_auth_full['is_non_human']), 'allow_camera_movement': bool(allow_camera_movement), 'subject_stance_posture': str(subject_stance_posture), 'body_choreography_preset': str(body_choreography_preset), 'camera_trajectory_arc': str(camera_trajectory_arc), 'scene_continuity_mode': str(scene_continuity_mode), 'resolved_scene_continuity_mode': str(resolved_continuity_mode), 'editorial_scenecut_indices': list(editorial_scenecut_indices), 'window_shot_scales': list(window_shot_scales), 'window_vocal_flags': list(window_vocal_flags), 'post_stitch_bgm_expected': bool(post_stitch_bgm_expected_06), 'hero_char_refpack_all_windows': bool(hero_char_refpack_all_win_06), 'story_timeline_lock': bool(story_timeline_lock_06), 'window_state_shift_flags': list(window_state_shift_flags), 'window_vl_handoff_flags': list(window_vl_handoff_flags), 'window_rear_view_flags': list(window_rear_view_flags), 'window_framing_follow_flags': list(window_framing_follow_flags), 'slot5_cross_slot_geometry': dict(eff_cross_geom_06), 'slot5_timeline_entry_sec': float(eff_entry_s_06), 'slot5_actual_duration_sec': float(eff_s5_dur_06), 'slot5_timeline_exit_sec': float(eff_exit_s_06), 'is_multi_subject_crowd': bool(is_crowd_mode), 'ez_continuation_ctx': cont_ctx}
    if h3_noise_mask is not None:
        latent_dict['noise_mask'] = h3_noise_mask
    return (active_model, positive_cond, negative_cond, latent_dict, float(frame_rate))
