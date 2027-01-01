# -*- coding: utf-8 -*-
"""
EZ Cinematrix Multi-Prompt & Long-Film Scene Sequencer Engine (v3.5 / v200).

Provides:
- Unified Scene Card schema & quick-paste text splitter (`---`, `===`, `Scene N:`, numbered lists)
- Deterministic per-scene seed calculation & continuity mode normalization
- Disk-checkpointed project manifests (`Cinematrix_Movies/<project_id>/manifest.json`)
- Crisp last-frame PNG extraction & ComfyUI input staging for seamless `[01]` handoff
- FFmpeg Master Film Stitcher with frame-accurate cuts, click-free 25 ms audio crossfades,
  short dissolves, and optional continuous BGM underlay
- ComfyUI PromptServer HTTP routes for the EZ [02] / EZ [17] visual Scene Card Sequencer UI
"""
import asyncio
import json
import math
import os
import re
import shutil
import subprocess
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

_EZ_DIAG_WARN_COUNTS = {}


def _ez_diag_warn(scope: str, exc: Exception) -> None:
    try:
        cnt = _EZ_DIAG_WARN_COUNTS.get(scope, 0) + 1
        _EZ_DIAG_WARN_COUNTS[scope] = cnt
        if cnt <= 3:
            print(f'[EZ-SEQUENCER] [DIAG-WARN] {scope}: {type(exc).__name__}: {exc}')
    except Exception:
        pass

MULTI_PROMPT_SCHEMA_VERSION = 'ez_multi_prompt_queue_v1'

CONTINUITY_MODES = (
    'start',
    'seamless_i2v_direct',
    'seamless_frame_and_refpack',
    'hard_cut_refpack_only',
    'standalone',
)

DEFAULT_CONTINUITY_STRATEGIES = (
    'auto_location',
    'always_direct_i2v',
    'always_krea2_i2i',
)

REFPACK_ROLE_KEYS = (
    'character',
    'outfit',
    'location',
    'item',
    'style',
    'voice',
)

STITCH_TRANSITION_MODES = (
    'micro_audio_xfade',
    'hard_cut',
    'short_dissolve',
)

SEED_STEP_MODES = (
    'increment',
    'random',
    'fixed',
)

VLM_COMPILE_MODES = (
    'auto',
    'compact_image_only',
    'direct_bypass',
    'full_timeline',
)

FREEMIUM_MAX_CHARACTER_BANK = 1
_CHARACTER_TAG_ALIAS_RE = re.compile(
    r'(?i)<\s*(?:main[_\s-]*subject|character|char|karakt(?:ä|a)r|subject)\s*(\d+)\s*>'
)
_CACHED_CHARFRAME_FACE_ANALYZER = None
_CACHED_CHARFRAME_FACE_ANALYZER_INIT = False


def is_sequencer_freemium_runtime() -> bool:
    """Deterministically detects Freemium Open-Core runtime vs PRO Studio runtime."""
    env_ed = str(os.environ.get('EZ_CINEMATRIX_EDITION', '') or '').strip().lower()
    if env_ed == 'freemium':
        return True
    if env_ed == 'pro':
        return False
    try:
        pkg_root = Path(__file__).resolve().parent.parent
        if (pkg_root / '.ez_freemium_edition').is_file():
            return True
        if 'freemium' in pkg_root.name.lower():
            return True
    except Exception:
        pass
    return False


def normalize_character_id(raw_id: Any) -> str:
    txt = str(raw_id or '').strip().lower()
    m = re.search(r'(\d+)', txt)
    idx = max(1, min(16, int(m.group(1)))) if m else 1
    return f'char_{idx}'


def extract_character_tags_from_prompt(prompt_text: str, is_freemium: Optional[bool] = None) -> Dict[str, Any]:
    """
    Extracts canonical character IDs (`char_1`, `char_2`, ...) from any alias tag
    (`<Character N>`, `<Subject N>`, `<Main_Subject N>`, `<Char N>`, `<Karaktär N>`).
    Enforces Freemium 1-character cap while flagging `freemium_multi_char_capped` for UI hints.
    """
    free_flag = is_sequencer_freemium_runtime() if is_freemium is None else bool(is_freemium)
    txt = str(prompt_text or '')
    found_nums: List[int] = []
    labels: Dict[str, str] = {}
    for m in _CHARACTER_TAG_ALIAS_RE.finditer(txt):
        try:
            n = max(1, min(16, int(m.group(1))))
        except Exception:
            continue
        if n not in found_nums:
            found_nums.append(n)
        cid = f'char_{n}'
        if cid not in labels:
            # Look for short label/description immediately after "<Character N>: desc" or before ", <Character N>"
            after = txt[m.end():m.end() + 90]
            m_after = re.match(r'\s*(?::|is\s+|-\s*)\s*([^.;\n,]{3,48})', after)
            if m_after:
                cand = re.sub(r'\s{2,}', ' ', m_after.group(1)).strip(' ,.:;-')
                if cand:
                    labels[cid] = f'Character {n} ({cand[:36]})'
            if cid not in labels:
                labels[cid] = f'Character {n}'

    raw_count = len(found_nums)
    capped = False
    if not found_nums:
        # Check if prompt is purely environment/landscape/object with no human/character cues
        has_human_cue = bool(re.search(
            r'(?i)\b(?:woman|man|girl|boy|person|character|protagonist|hero|heroine|she|he|her|his|face|eyes|portrait|speaking|speaks|walks|stands|sits|dancer|singer|warrior|detective|kvinn|mannen|flicka|pojke|karaktär|hon|han)\b',
            txt,
        ))
        active_ids = ['char_1'] if (has_human_cue or not txt.strip()) else []
        if active_ids:
            labels.setdefault('char_1', 'Character 1')
    else:
        ordered = sorted(found_nums)
        if free_flag and (len(ordered) > FREEMIUM_MAX_CHARACTER_BANK or any(n > FREEMIUM_MAX_CHARACTER_BANK for n in ordered)):
            capped = True
            ordered = [1]
        active_ids = [f'char_{n}' for n in ordered]
        for cid in active_ids:
            labels.setdefault(cid, f"Character {cid.split('_')[-1]}")

    primary_cid = active_ids[0] if active_ids else ''
    return {
        'active_characters': active_ids,
        'primary_character_id': primary_cid,
        'character_labels': {cid: labels.get(cid, f"Character {cid.split('_')[-1]}") for cid in active_ids},
        'raw_tagged_count': raw_count,
        'freemium_multi_char_capped': bool(capped),
        'is_freemium': bool(free_flag),
    }

_UNCLOTHED_OR_WARDROBE_SHIFT_RE = re.compile(
    r'(?i)\b(?:'
    r'nude|naked|unclothed|undressed|bare\s+(?:skin|body|back|chest|shoulders)|topless|bottomless|'
    r'avklädd|naken|utan\s+kläder|klädbyte|byter\s+kläder|tar\s+av\s+sig|'
    r'strips?\s+(?:off|down)|undress(?:es|ing)?|takes?\s+off\s+(?:her|his|their)\s+(?:clothes|jacket|coat|dress|shirt|top)|'
    r'changes?\s+into|new\s+outfit|different\s+outfit|showering|in\s+the\s+shower|bathtub|lingerie|bikini|swimsuit|bathrobe|towel\s+wrapped'
    r')\b'
)


_UNCLOTHED_STRICT_RE = re.compile(
    r'(?i)\b(?:'
    r'nude|naked|unclothed|undressed|bare\s+(?:skin|body|back|chest|shoulders)|topless|bottomless|'
    r'avklädd|naken|utan\s+kläder|tar\s+av\s+sig|'
    r'strips?\s+(?:off|down)|undress(?:es|ing)?|showering|in\s+the\s+shower|bathtub'
    r')\b'
)

_FLASHBACK_OR_TIMESKIP_RE = re.compile(
    r'(?i)\b(?:'
    r'flashback|memory\s+sequence|in\s+(?:her|his|their|a)\s+memory|childhood\s+memory|'
    r'minnessekvens|minnesbild|tillbakablick|i\s+(?:hennes|hans)\s+minne|'
    r'dream\s+sequence|in\s+(?:her|his|a)\s+dream|drömsekvens|i\s+drömmen|'
    r'(?:years?|months?|weeks?|days?)\s+(?:earlier|later|ago|before|after)|'
    r'(?:år|månader|veckor|dagar)\s+(?:tidigare|senare|sedan)|'
    r'next\s+(?:morning|day|evening)|the\s+following\s+(?:morning|day)|'
    r'nästa\s+(?:morgon|dag|kväll)|'
    r'as\s+a\s+(?:child|teenager|kid)|(?:younger|older)\s+version|som\s+barn'
    r')\b'
)

_HAIR_CHANGE_RE = re.compile(
    r'(?i)\b(?:'
    r'cuts?\s+(?:her|his|their)\s+hair|new\s+haircut|new\s+hairstyle|'
    r'short\s+bob|pixie\s+cut|buzz\s*cut|shaved\s+head|'
    r'hair\s+(?:tied|pulled)\s+(?:up|back)(?:\s+in(?:to)?\s+a\s+(?:bun|ponytail))?|'
    r'ponytail|messy\s+bun|braided\s+hair|dyes?\s+(?:her|his|their)\s+hair|'
    r'klipper\s+håret|ny\s+frisyr|uppsatt\s+hår|hästsvans|kort\s+hår|färgar\s+håret'
    r')\b'
)

_WARDROBE_CHANGE_EXPLICIT_RE = re.compile(
    r'(?i)\b(?:'
    r'changes?\s+into|now\s+wearing|dressed\s+in\s+(?:a|an)\s+|puts?\s+on\s+(?:a|an)\s+|'
    r'byter\s+om\s+till|nu\s+klädd\s+i|sätter\s+på\s+sig\s+(?:en|ett)\s+|'
    r'pyjamas|pajamas|nightgown|morgonrock|evening\s+(?:gown|dress)|wedding\s+dress|uniform|suit\s+and\s+tie'
    r')\b'
)


def normalize_refpack_roles(raw_roles: Any = None) -> Dict[str, bool]:
    base = {k: True for k in REFPACK_ROLE_KEYS}
    if isinstance(raw_roles, dict):
        for k in REFPACK_ROLE_KEYS:
            if k in raw_roles:
                base[k] = bool(raw_roles[k])
    elif isinstance(raw_roles, str) and raw_roles.strip():
        low = raw_roles.strip().lower()
        if low not in ('all', '*'):
            toks = {t.strip() for t in re.split(r'[,+|/\s]+', low) if t.strip()}
            alias = {
                'char': 'character', 'character': 'character', 'face': 'character', 'person': 'character',
                'outfit': 'outfit', 'clothes': 'outfit', 'kläder': 'outfit',
                'loc': 'location', 'location': 'location', 'env': 'location', 'miljö': 'location', 'bg': 'location',
                'item': 'item', 'prop': 'item', 'props': 'item', 'prylar': 'item',
                'style': 'style', 'stil': 'style',
                'voice': 'voice', 'audio': 'voice', 'röst': 'voice',
            }
            resolved = {alias[t] for t in toks if t in alias}
            if resolved:
                for k in REFPACK_ROLE_KEYS:
                    base[k] = k in resolved
    return base


def detect_unclothed_or_wardrobe_shift(text: str) -> bool:
    return bool(_UNCLOTHED_OR_WARDROBE_SHIFT_RE.search(str(text or '')))


def detect_story_continuity_shift(
    scene_text: str,
    no_outfit_tag: bool = False,
    base_wardrobe_anchor: str = '',
    base_hair_anchor: str = '',
) -> Dict[str, Any]:
    """
    Story-aware continuity analyzer:
    - Default (when NOT prompted): assumes same character in the same timeline -> preserves
      face, full hair length/style, eye color, accessories, AND base wardrobe across Hard Cuts.
    - Prompted flashback / memory sequence / time skip / explicit hair or wardrobe change:
      automatically relaxes ONLY the prompted aspect(s) without ever hardcoding away creativity!
    """
    txt = str(scene_text or '')
    m_fb = _FLASHBACK_OR_TIMESKIP_RE.search(txt)
    m_hair = _HAIR_CHANGE_RE.search(txt)
    m_unclothed = _UNCLOTHED_STRICT_RE.search(txt)
    m_wshift = _UNCLOTHED_OR_WARDROBE_SHIFT_RE.search(txt)
    m_wexp = _WARDROBE_CHANGE_EXPLICIT_RE.search(txt)

    # Do not falsely trigger hair_change if Scene 1's own hair anchor already contains the exact same phrase
    is_hair_change = False
    if m_hair:
        h_cue = m_hair.group(0).strip().lower()
        if not base_hair_anchor or (h_cue not in str(base_hair_anchor).lower()):
            is_hair_change = True

    is_flashback = bool(m_fb)
    is_wardrobe_change = bool(no_outfit_tag or m_unclothed or m_wshift or m_wexp)
    relax_wardrobe = bool(is_wardrobe_change or is_flashback)
    relax_hair = bool(is_hair_change or is_flashback)

    matched_cues: List[str] = []
    if m_fb:
        matched_cues.append(m_fb.group(0).strip())
    if is_hair_change and m_hair:
        matched_cues.append(m_hair.group(0).strip())
    if m_unclothed:
        matched_cues.append(m_unclothed.group(0).strip())
    elif m_wshift:
        matched_cues.append(m_wshift.group(0).strip())
    elif m_wexp:
        matched_cues.append(m_wexp.group(0).strip())

    if no_outfit_tag:
        reason_code = 'no_outfit_tag'
    elif is_flashback:
        reason_code = 'flashback_memory'
    elif is_wardrobe_change and is_hair_change:
        reason_code = 'wardrobe_and_hair_change'
    elif is_wardrobe_change:
        reason_code = 'wardrobe_change'
    elif is_hair_change:
        reason_code = 'hair_change'
    else:
        reason_code = 'same_timeline'

    return {
        'is_flashback_or_timeskip': bool(is_flashback),
        'is_hair_change': bool(is_hair_change),
        'is_wardrobe_change': bool(is_wardrobe_change),
        'relax_wardrobe': bool(relax_wardrobe),
        'relax_hair': bool(relax_hair),
        'story_timeline_lock': not bool(relax_wardrobe or relax_hair),
        'continuity_shift_detected': bool(relax_wardrobe or relax_hair),
        'reason_code': reason_code,
        'matched_cues': matched_cues[:4],
    }


def build_default_scene_refpack_roles(
    prompt_text: str,
    location_shifted: bool = False,
    has_pack_b: bool = False,
    scene_index: int = 1,
) -> Tuple[Dict[str, bool], bool]:
    roles = {k: True for k in REFPACK_ROLE_KEYS}
    is_strict_unclothed = bool(_UNCLOTHED_STRICT_RE.search(str(prompt_text or '')))
    shift_info = detect_story_continuity_shift(prompt_text)
    is_wardrobe_shift = bool(shift_info['relax_wardrobe'])
    outfit_auto_off = is_strict_unclothed or (is_wardrobe_shift and not has_pack_b)
    if outfit_auto_off:
        roles['outfit'] = False
    if int(scene_index) >= 2 and location_shifted and not has_pack_b:
        roles['location'] = False
    return roles, bool(outfit_auto_off)


def sanitize_project_id(raw_id: str) -> str:
    clean = re.sub(r'[^a-zA-Z0-9_-]+', '_', str(raw_id or '').strip()).strip('_-')
    if not clean:
        clean = f"movie_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    return clean[:64]


def _resolve_comfy_output_dir(base_dir: str = '') -> Path:
    if base_dir:
        p = Path(base_dir)
        p.mkdir(parents=True, exist_ok=True)
        return p
    try:
        import folder_paths  # type: ignore
        out_dir = Path(folder_paths.get_output_directory())
        out_dir.mkdir(parents=True, exist_ok=True)
        return out_dir
    except Exception:
        fallback = Path.cwd() / 'output'
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback


def _resolve_comfy_input_dir(base_dir: str = '') -> Path:
    if base_dir:
        p = Path(base_dir)
        p.mkdir(parents=True, exist_ok=True)
        return p
    try:
        import folder_paths  # type: ignore
        in_dir = Path(folder_paths.get_input_directory())
        in_dir.mkdir(parents=True, exist_ok=True)
        return in_dir
    except Exception:
        fallback = Path.cwd() / 'input'
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback


def get_movies_output_root(base_dir: str = '') -> Path:
    root = _resolve_comfy_output_dir(base_dir) / 'Cinematrix_Movies'
    root.mkdir(parents=True, exist_ok=True)
    return root


def discover_available_refpacks_for_sequencer() -> List[str]:
    found: List[str] = []
    try:
        from .engine_ez_h3_refpack import list_h3_refpacks
        for item in (list_h3_refpacks(include_none=False) or []):
            s = str(item or '').strip()
            if s and s.lower() != 'none' and s not in found:
                found.append(s)
    except Exception as _ez_diag_err:
        _ez_diag_warn('discover_available_refpacks_for_sequencer:189', _ez_diag_err)
    if not found:
        try:
            import folder_paths  # type: ignore
            models_root = getattr(folder_paths, 'models_dir', None)
            if models_root:
                rp_dir = Path(str(models_root)) / 'refpacks'
                if rp_dir.is_dir():
                    for p in sorted(rp_dir.rglob('*')):
                        if p.is_file() and p.suffix.lower() in ('.safetensors', '.ezref'):
                            rel = str(p.relative_to(rp_dir)).replace('\\', '/')
                            if rel not in found:
                                found.append(rel)
        except Exception as _ez_diag_err:
            _ez_diag_warn('discover_available_refpacks_for_sequencer:203', _ez_diag_err)
    return ['Follow [13]', 'None'] + found


def normalize_continuity_mode(raw_mode: str, scene_index: int = 1, queue_mode: str = 'video_movie') -> str:
    low = str(raw_mode or '').strip().lower()
    if low in CONTINUITY_MODES:
        return low
    if any(k in low for k in ('direct_i2v', 'direkt_i2v', 'i2v_direct', '0-jump', '0-hopp', 'direct', 'direkt')):
        return 'seamless_i2v_direct'
    if any(k in low for k in ('krea', 'i2i', 'seamless', 'last_frame', 'sista', 'frame_and_refpack', 'continue')):
        return 'seamless_frame_and_refpack'
    if any(k in low for k in ('hard_cut', 'hard', 'refpack_only', 'bara_refpack', 'cut', 'klipp')):
        return 'hard_cut_refpack_only'
    if any(k in low for k in ('standalone', 'frist', 'independent', 'none')):
        return 'standalone'
    if str(queue_mode or '').strip().lower() == 'image_batch':
        return 'standalone'
    return 'start' if int(scene_index) <= 1 else 'seamless_i2v_direct'


def build_scene_seed(base_seed: int, scene_index: int, seed_step_mode: str = 'increment', scene_seed_offset: int = 0) -> int:
    b = max(0, int(base_seed or 0))
    idx = max(1, int(scene_index or 1))
    off = int(scene_seed_offset or 0)
    mode = str(seed_step_mode or 'increment').strip().lower()
    if mode == 'fixed':
        return max(0, b + off)
    if mode == 'random':
        # Deterministic reproducible per-scene hash mix when offset is 0, shifted by scene index
        mix = ((b + 1) * 6364136223846793005 + idx * 1442695040888963407 + off * 2654435761) & 0xFFFFFFFFFFFF
        return int(mix % 9007199254740991)
    return max(0, (b + (idx - 1) + off) % 9007199254740991)


_TOP_SCENE_HEADER_RE = re.compile(
    r'(?im)^\s*(?:\[\s*(?:scene|scen|akt|act)\s*\d+\s*\](?:\s*[:\-])?|(?:scene|scen|akt|act)\s*\d+\s*[:\-])'
)
_NESTED_SHOT_HEADER_RE = re.compile(
    r'(?im)^\s*(?:\[\s*shot\s*\d+\s*\](?:\s*[:\-])?|shot\s*\d+\s*[:\-])'
)
_LOCATION_CUE_RE = re.compile(
    r'(?i)\b(street|road|sidewalk|car|vehicle|taxi|cab|stairwell|stairs|staircase|landing|'
    r'hallway|corridor|apartment|bedroom|bathroom|shower|kitchen|living\s+room|window|doorway|building|outside|'
    r'rain(?:-slicked|-streaked)?|drizzle|streetlight|tail-?light|table\s+lamp|plaster\s+wall|'
    r'bar|cafe|forest|beach|rooftop|office|alley|train|station|lobby|elevator|club|park|hotel|'
    r'gata(?:n)?|gränd(?:en)?|bil(?:en)?|trapphus(?:et)?|trappa(?:n)?|lägenhet(?:en)?|hall(?:en)?|'
    r'kök(?:et)?|sovrum(?:met)?|badrum(?:met)?|dusch(?:en)?|vardagsrum(?:met)?|kontor(?:et)?|'
    r'klubb(?:en)?|strand(?:en)?|skog(?:en)?|hotell(?:et)?|fönster|dörr(?:en)?|regn(?:et)?|gatlykta)\b'
)
_FRAMING_LOCK_CLAUSE_RE = re.compile(
    r'(?i)(?:captured\s+in\s+a\s+tight|tight,?\s*artistic\s+crop|does\s+not\s+fully\s+fit|'
    r'top\s+of\s+(?:her|his|their)\s+head|curve\s+of\s+(?:her|his|their)\s+chin|'
    r'extend\s+beyond\s+the\s+edges|fragmented\s+composition|slight\s+dutch\s+angle|'
    r'subtle\s+disorientation|fine\s+art\s+digital\s+portraiture|reminiscent\s+of\s+fine\s+art|'
    r'composition\s+emphasizes|charged,?\s*magnetic\s+pull|ethereal,?\s*captivating|'
    r'almost\s+obsidian\s+background)'
)
_DIALOGUE_CUE_RE = re.compile(
    r'(?i)(?:<d>[\s\S]{1,400}</d>|["“”«»„「『][^"“”«»„「』\n]{2,}["“”«»”」』]|\b(?:whispers?|whispered|murmurs?|murmured|mutters?|muttered|asks?|asked|says?|said|speaks?|spoke|replies?|replied|answers?|answered|shouts?|shouted|cries?|cried|dialogue|monologue|dialog|viskar|viskade|säger|sa|sade|frågar|frågade|svarar|svarade|mumlar|mumlade|talar|talade|pratar|pratade|ropar|ropade|skriker|skrek)\b)'
)
_SEQ_QUOTED_DIALOGUE_RE = re.compile(
    r'"([^"\n]{2,260})"'
    r'|“([^“”\n]{2,260})”'
    r'|”([^“”\n]{2,260})”'
    r'|«([^«»\n]{2,260})»'
    r'|„([^„“”\n]{2,260})[“”]'
    r'|「([^「」\n]{2,260})」'
    r'|『([^『』\n]{2,260})』'
)
_SEQ_SIGNAGE_GUARD_RE = re.compile(
    r'(?i)\b(?:neon(?:\s+sign)?|sign(?:age|board)?|billboard|banner|poster|placard|marquee|'
    r't-?shirt|shirt|hoodie|jacket|cap|hat|tattoo|graffiti|screen|monitor|display|hud|'
    r'logo|badge|emblem|label(?:ed|led)?|engraved|inscribed|printed|stamped|embossed|'
    r'stenciled|written|reads?|reading|titled|entitled|called|named|phrase|word|lettering|'
    r'text(?:en)?|skylt(?:en)?|tryck(?:t)?|graverad|stod\s+det|står\s+det)\b'
)
_SEQ_SPEECH_PRE_RE = re.compile(
    r'(?i)\b(?:says?|said|saying|speaks?|spoke|speaking|whispers?|whispered|whispering|'
    r'murmurs?|murmured|murmuring|mutters?|muttered|muttering|utters?|uttered|'
    r'asks?|asked|asking|replies?|replied|replying|answers?|answered|answering|'
    r'tells?|told|telling|calls?|called|calling|shouts?|shouted|shouting|'
    r'yells?|yelled|yelling|screams?|screamed|screaming|cries?|cried|exclaims?|exclaimed|'
    r'sighs?|sighed|mumbles?|mumbled|breathes?|breathed|adds?|added|continues?|continued|'
    r'sa|sade|säger|säga|viskar|viskade|mumlar|mumlade|frågar|frågade|svarar|svarade|'
    r'ropar|ropade|skriker|skrek|talar|talade|pratar|pratade|berättar|berättade|'
    r'suckar|suckade|tillägger|tillade|utbrister|utbrast|väser|väste)\b'
)
_SEQ_SPEECH_POST_RE = re.compile(
    r'(?i)^\s*(?:[,;—\-–]\s*)?(?:(?:she|he|they|i|we|hon|han|de|jag|<Subject\s*\d+>|[A-ZÅÄÖ][a-zåäö]{1,18})\s+)?'
    r'(?:softly\s+|quietly\s+|gently\s+|faintly\s+|slowly\s+|tyst\s+|sakta\s+|lågt\s+)?'
    r'(?:says?|said|speaks?|spoke|whispers?|whispered|murmurs?|murmured|mutters?|muttered|'
    r'asks?|asked|replies?|replied|answers?|answered|tells?|told|calls?|called|'
    r'shouts?|shouted|yells?|yelled|screams?|screamed|cries?|cried|exclaims?|exclaimed|'
    r'sa|sade|säger|viskar|viskade|mumlar|mumlade|frågar|frågade|svarar|svarade|'
    r'ropar|ropade|skriker|skrek|talar|talade|pratar|pratade|suckar|suckade|tillade|utbrast)\b'
)


def _detect_seq_quote_language(sample: str, fallback: str = 'English') -> str:
    txt = str(sample or '').strip()
    if not txt:
        return fallback
    if re.search(r'[\u3040-\u30ff]', txt):
        return 'Japanese'
    if re.search(r'[\u4e00-\u9fff]', txt):
        return 'Chinese'
    if re.search(r'[\uac00-\ud7af]', txt):
        return 'Korean'
    en_score = len(re.findall(
        r"(?i)\b(?:i|i'm|i've|i'll|you|you're|your|we|they|he|she|it|the|and|but|that|this|with|from|don't|can't|miss|love|sorry|please|stay|wait|never|always|is|are|was|were|not|for|of|to|in|my|me|what|when|where|why|how)\b",
        txt,
    ))
    sv_score = (2 if re.search(r'[åÅ]', txt) else 0) + len(re.findall(
        r'(?i)\b(?:jag|du|hon|han|vi|ni|mig|dig|oss|och|att|inte|vill|kan|ska|det|är|var|har|här|där|kommer|kom|gå|från|med|för|som|när|hör|viskar|viskade|säger|sa|sade|frågar|varför|eller|men|mitt|mina|ditt|dina|saknar|älskar|förlåt|hej|snälla|stanna|vänta|aldrig|alltid|bara|tack|nej|nu|kvar|igen|bort|känns|händer|tänker|hjärta)\b',
        txt,
    ))
    de_score = (2 if re.search(r'[ß]', txt) else 0) + (1 if re.search(r'[üÜ]', txt) else 0) + len(re.findall(
        r'(?i)\b(?:ich|du|er|sie|wir|mich|dich|und|nicht|ist|sind|das|der|die|ein|eine|mit|für|vermisse|liebe|bitte|nein)\b',
        txt,
    ))
    fr_score = (2 if re.search(r'[œæçŒÆÇ]', txt) else 0) + (1 if re.search(r'[éèêëàùûîïÉÈÊËÀÙÛÎÏ]', txt) else 0) + len(re.findall(
        r'(?i)\b(?:je|tu|il|elle|nous|vous|est|sont|pas|dans|avec|pour|une|des|les|mais|mon|ton|manques|aime)\b',
        txt,
    ))
    es_score = (2 if re.search(r'[¿¡ñÑ]', txt) else 0) + (1 if re.search(r'[áíóúÁÍÓÚ]', txt) else 0) + len(re.findall(
        r'(?i)\b(?:yo|tú|él|ella|está|son|con|por|para|una|los|las|pero|hola|extraño|amo)\b',
        txt,
    ))
    best_lang, best_score = max(
        [('Swedish', sv_score), ('German', de_score), ('French', fr_score), ('Spanish', es_score)],
        key=lambda item: item[1],
    )
    if best_score > 0 and best_score > en_score:
        return best_lang
    if best_score == 0 and en_score == 0:
        if re.search(r'[ßüÜ]', txt):
            return 'German'
        if re.search(r'[åäöÅÄÖ]', txt):
            return 'Swedish'
        if re.search(r'[¿¡ñÑáíóúÁÍÓÚ]', txt):
            return 'Spanish'
        if re.search(r'[œæçŒÆÇéèêëàùûîïÉÈÊËÀÙÛÎÏ]', txt):
            return 'French'
        if fallback and fallback != 'English':
            return fallback
    return 'English'


def auto_wrap_quoted_dialogue_tags(text: str) -> str:
    """
    Translates natural quoted spoken dialogue (e.g. `hon sa "jag saknar dig"`,
    `she whispered, "I miss you."`, `"I miss you," she said`, `Anya: "Wait!"`)
    into MiniMax-H3 `<d>[Lang] "..."</d>` tags while preserving existing `<d>`
    blocks and skipping visual signage/neon/printed text labels.
    """
    raw = str(text or '')
    if not raw or not _SEQ_QUOTED_DIALOGUE_RE.search(raw):
        return raw
    fallback_lang = _detect_seq_quote_language(raw, fallback='English')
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
            if _SEQ_SIGNAGE_GUARD_RE.search(before_clause[-44:]):
                return m.group(0)
            has_pre_verb = bool(_SEQ_SPEECH_PRE_RE.search(before_clause))
            has_speaker_colon = bool(re.search(r'(?:^|[\n.!?]\s*)(?:<Subject\s*\d+>|[A-ZÅÄÖ][A-Za-zÅÄÖåäö0-9_\- ]{0,22})\s*:\s*$', before_full))
            has_post_verb = bool(_SEQ_SPEECH_POST_RE.search(after_ctx))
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
            q_lang = _detect_seq_quote_language(inner, fallback=fallback_lang)
            return f'<d>[{q_lang}] "{inner}"</d>'
        out_parts.append(_SEQ_QUOTED_DIALOGUE_RE.sub(_repl, part))
    return ''.join(out_parts)
_STOPWORDS_DEDUP = frozenset((
    'a', 'an', 'the', 'of', 'in', 'on', 'at', 'to', 'for', 'with', 'and', 'or', 'as', 'by',
    'is', 'are', 'her', 'his', 'their', 'she', 'he', 'they', 'from', 'into', 'that', 'this',
    'same', 'very', 'just', 'almost', 'subtle', 'soft',
))


def _norm_token_set(text: str) -> set:
    toks = re.findall(r'[a-zåäö0-9]+', str(text or '').lower())
    return {t for t in toks if len(t) > 2 and t not in _STOPWORDS_DEDUP}


def _jaccard_sim(a_set: set, b_set: set) -> float:
    if not a_set or not b_set:
        return 0.0
    inter = len(a_set & b_set)
    union = len(a_set | b_set)
    return float(inter) / float(union) if union else 0.0


def _split_sentences_clean(text: str) -> List[str]:
    flat = re.sub(r'\s+', ' ', str(text or '')).strip()
    if not flat:
        return []
    return [s.strip() for s in re.split(r'(?<=[.!?])\s+', flat) if s.strip()]


def _extract_location_tokens(text: str) -> List[str]:
    seen: List[str] = []
    for m in _LOCATION_CUE_RE.finditer(str(text or '')):
        tok = re.sub(r'\s+', ' ', m.group(1).lower()).strip()
        if tok.startswith('rain'):
            tok = 'rain'
        elif tok in ('stairs', 'staircase'):
            tok = 'stairwell'
        elif tok in ('taxi', 'cab', 'vehicle'):
            tok = 'car'
        elif tok in ('tail-light', 'taillight'):
            tok = 'tail-light'
        if tok and tok not in seen:
            seen.append(tok)
    return seen


def _extract_character_continuity_profile(scene1_preamble: str) -> Dict[str, str]:
    """
    Extracts structured character continuity anchors from Scene 1's preamble:
      - identity_anchor: age/subject, eye color & glow, facial makeup/freckles, piercings/jewelry
      - hair_anchor: FULL hair length + texture + color + bangs/style (NEVER truncating 'long black hair' to 'dark hair'!)
      - wardrobe_anchor: base outerwear/top/necklace so same-timeline stories preserve full clothing across Hard Cuts
      - full_anchor: combined same-timeline continuity anchor
    """
    txt = re.sub(r'\s+', ' ', str(scene1_preamble or '')).strip()
    if not txt:
        return {'identity_anchor': '', 'hair_anchor': '', 'wardrobe_anchor': '', 'full_anchor': ''}

    def _norm_trait(val: str) -> str:
        v = re.sub(r'\s+', ' ', str(val or '')).strip(' ,.;:')
        if v and v[0].isupper() and not re.match(
            r'^(?:Swedish|Norwegian|Danish|Finnish|Japanese|Korean|American|British|French|Italian|German)\b', v
        ):
            v = v[0].lower() + v[1:]
        return v

    def _add_unique(bucket: List[str], val: str) -> None:
        v = _norm_trait(val)
        if not v:
            return
        vl = v.lower()
        for existing in bucket:
            el = existing.lower()
            if vl == el or vl in el:
                return
        bucket[:] = [ex for ex in bucket if ex.lower() not in vl]
        bucket.append(v)

    id_traits: List[str] = []
    m_subj = re.search(
        r'(?i)\b(?:portrait\s+of\s+(?:a|an|the)\s+(?:same\s+)?)?((?:young|old|middle-aged|\d+-year-old)\s+(?:[a-z\-]+\s+)?(?:woman|man|girl|boy|person))',
        txt,
    )
    if m_subj:
        _add_unique(id_traits, m_subj.group(1))

    eye_and_face_patterns = (
        r'(?i)\b((?:bright\s+|piercing\s+|luminous\s+|striking\s+)?(?:glowing\s+)?(?:icy\s+|electric\s+|vivid\s+|pale\s+|deep\s+)?(?:cyan|blue|green|emerald|brown|hazel|amber|grey|gray|dark|violet)\s+eyes(?:\s+with\s+a\s+[a-z\s]{2,20}glow)?)\b',
        r'(?i)\b((?:sharp,?\s*)?(?:dramatic\s+)?(?:black\s+)?winged\s+eyeliner)\b',
        r'(?i)\b((?:soft\s+|light\s+)?freckles(?:\s+across\s+(?:the\s+bridge\s+of\s+)?(?:her|his|their)\s+nose(?:\s+and\s+cheeks)?)?)\b',
        r'(?i)\b((?:small\s+|tiny\s+|thin\s+)?(?:gold|silver|black|steel)\s+(?:hoop\s+)?(?:septum|nose|lip|eyebrow)\s+(?:ring|piercing))\b',
        r'(?i)\b((?:small\s+|delicate\s+|ornate\s+|silver\s+|gold\s+|blue-?black\s+|dark\s+){1,3}(?:pendant\s+|choker\s+)?(?:necklace|earrings|studs|choker))\b',
    )
    for pat in eye_and_face_patterns:
        for m in re.finditer(pat, txt):
            _add_unique(id_traits, m.group(1))

    hair_traits: List[str] = []
    hair_patterns = (
        r'(?i)\b((?:very\s+)?(?:long|waist-length|chest-length|shoulder-length|mid-length|short|cropped|flowing|cascading)(?:,?\s+(?:straight|wavy|curly|sleek|layered|thick|messy|windswept|loose)){0,2}(?:,?\s+(?:jet[-\s]?black|pitch[-\s]?black|raven|dark|black|blonde|golden|platinum|auburn|red|ginger|chestnut|brown|brunette|silver|white|grey|gray)){1,2}\s+hair(?:,?\s+(?:with\s+|and\s+)?(?:soft\s+|wispy\s+|feathered\s+|curtain\s+|side-swept\s+)?(?:bangs|fringe))?)\b',
        r'(?i)\b((?:jet[-\s]?black|pitch[-\s]?black|raven|dark|black|blonde|golden|platinum|auburn|red|ginger|chestnut|brown|brunette|silver|white|grey|gray)(?:,?\s+(?:very\s+long|long|waist-length|chest-length|shoulder-length|mid-length|short|cropped|straight|wavy|curly|sleek|layered|thick|messy|windswept|flowing|cascading|loose)){1,3}\s+hair(?:,?\s+(?:with\s+|and\s+)?(?:soft\s+|wispy\s+|feathered\s+|curtain\s+|side-swept\s+)?(?:bangs|fringe))?)\b',
        r'(?i)\b((?:straight|wavy|curly|sleek|flowing|loose)(?:,?\s+(?:jet[-\s]?black|dark|black|blonde|red|brown|brunette|silver|white))\s+hair(?:,?\s+(?:with\s+|and\s+)?(?:soft\s+|wispy\s+)?(?:bangs|fringe))?)\b',
        r'(?i)\b((?:dark|black|blonde|red|brown|silver|wispy|feathered|curtain)(?:,?\s+(?:wispy|soft|dark|black|blonde|red|brown))?\s+(?:bangs|fringe))\b',
        r'(?i)\b((?:jet[-\s]?black|dark|black|blonde|red|brown|silver)\s+hair)\b',
    )
    for pat in hair_patterns:
        m = re.search(pat, txt)
        if m:
            _add_unique(hair_traits, m.group(1))

    wardrobe_traits: List[str] = []
    wardrobe_patterns = (
        r'(?i)\b((?:worn\s+|fitted\s+|oversized\s+|cropped\s+|heavy\s+|long\s+|sleek\s+|ornate\s+|high[-\s]?collared\s+)?(?:black|dark|brown|navy|grey|gray|white|red|green|olive|beige|tan|burgundy|charcoal|denim|cream)(?:,?\s+(?:black|dark|leather|suede|wool|denim|knitted|cotton|silk|velvet|ribbed|matte|high[-\s]?collar|collared|ornate)){0,2}\s+(?:leather\s+jacket|biker\s+jacket|moto\s+jacket|denim\s+jacket|trench\s+coat|wool\s+coat|overcoat|coat|jacket|blazer|hoodie|sweater|turtleneck|cardigan|shirt|t-?shirt|blouse|tank\s+top|crop\s+top|top|dress|jumpsuit|collar))\b',
        r'(?i)\b((?:black|dark|blue|grey|gray|ripped|fitted|high-waisted|matte\s+black)\s+(?:jeans|trousers|pants|leggings|skirt|cargo\s+pants|ankle\s+boots|combat\s+boots|boots))\b',
    )
    for pat in wardrobe_patterns:
        for m in re.finditer(pat, txt):
            _add_unique(wardrobe_traits, m.group(1))

    art_style_anchor = ''
    m_style = re.search(
        r'(?i)\b((?:hyper[-\s]?realistic|photorealistic|cinematic\s+35mm|fine\s+art\s+digital\s+portraiture|live[-\s]?action\s+cinema|editorial\s+photography|realistic\s+film\s+still))\b',
        txt,
    )
    if m_style:
        art_style_anchor = re.sub(r'\s+', ' ', m_style.group(1)).strip(' ,;:')

    identity_str = ', '.join(id_traits[:5])
    hair_str = ', '.join(hair_traits[:2])
    wardrobe_str = ', '.join(wardrobe_traits[:4])
    combined_parts = [p for p in (identity_str, hair_str, wardrobe_str) if p]
    full_str = ', '.join(combined_parts)
    if not full_str:
        for sent in _split_sentences_clean(txt):
            if not _FRAMING_LOCK_CLAUSE_RE.search(sent):
                words = sent.split()
                full_str = ' '.join(words[:24]).rstrip(' ,;:')
                identity_str = full_str
                break
    return {
        'identity_anchor': identity_str,
        'hair_anchor': hair_str,
        'wardrobe_anchor': wardrobe_str,
        'art_style_anchor': art_style_anchor,
        'full_anchor': full_str,
    }


def _extract_character_identity_anchor(scene1_preamble: str) -> str:
    """
    Backward-compatible helper returning the full physical character identity anchor
    (face, eyes, full hair length/style, piercings/accessories, and base wardrobe).
    """
    prof = _extract_character_continuity_profile(scene1_preamble)
    return str(prof.get('full_anchor') or '')


def _deduplicate_scene_preamble(
    preamble: str,
    ref_sentences: List[set],
    ref_clauses: List[set],
    char_anchor: str,
    ref_locs: Optional[set] = None,
    char_profile: Optional[Dict[str, str]] = None,
    continuity_shift: Optional[Dict[str, Any]] = None,
) -> Tuple[str, bool]:
    """
    Removes sentences/clauses repeated verbatim from Scene 1's preamble (especially
    static close-up/crop/background locks) so Scenes 2..N lead with their new location,
    lighting, and action while preserving story-aware Character Continuity:
      - Same timeline (default): preserves full facial identity, hair length/style, eye color,
        accessories, AND base wardrobe across Hard Cuts!
      - Prompted flashback / memory / time-skip / hair or outfit change: relaxes ONLY the
        prompted trait(s) while keeping core facial identity locked.
    """
    sents = _split_sentences_clean(preamble)
    shift = continuity_shift if isinstance(continuity_shift, dict) else {}
    relax_wardrobe = bool(shift.get('relax_wardrobe', False))
    relax_hair = bool(shift.get('relax_hair', False))

    if isinstance(char_profile, dict) and any(char_profile.values()):
        anchor_pieces: List[str] = []
        if char_profile.get('identity_anchor'):
            anchor_pieces.append(char_profile['identity_anchor'])
        if (not relax_hair) and char_profile.get('hair_anchor'):
            anchor_pieces.append(char_profile['hair_anchor'])
        if (not relax_wardrobe) and char_profile.get('wardrobe_anchor'):
            anchor_pieces.append(f"wearing the same {char_profile['wardrobe_anchor']}")
        eff_char_anchor = ', '.join([p for p in anchor_pieces if p]).strip()
    else:
        eff_char_anchor = str(char_anchor or '').strip()

    if not sents or not ref_sentences:
        return preamble.strip(), False

    base_locs = set(ref_locs or ())
    kept_parts: List[str] = []
    deduped = False
    for sent in sents:
        s_toks = _norm_token_set(sent)
        sent_new_locs = [t for t in _extract_location_tokens(sent) if t not in base_locs]
        max_sent_sim = max((_jaccard_sim(s_toks, rs) for rs in ref_sentences), default=0.0)
        if max_sent_sim >= 0.72 and not sent_new_locs:
            deduped = True
            continue
        if max_sent_sim >= 0.22 or _FRAMING_LOCK_CLAUSE_RE.search(sent):
            raw_clauses = [
                c.strip(' ,;—-')
                for c in re.split(r'\s*(?:—|;|,(?=\s*(?:captured|where|creating|emphasizing|blending|cast\s+by|contrasting|highlighting|adding|framed|with\s+her|the\s+top)))\s*', sent)
                if c.strip(' ,;—-')
            ]
            kept_clauses: List[str] = []
            for cl in raw_clauses:
                cl_new_locs = [t for t in _extract_location_tokens(cl) if t not in base_locs]
                if _FRAMING_LOCK_CLAUSE_RE.search(cl) and not cl_new_locs:
                    deduped = True
                    continue
                cl_clean = re.sub(
                    r'(?i)^(?:a\s+)?hyper-?realistic\s+close-?up\s+portrait\s+of\s+(?:the\s+same\s+|a\s+)?',
                    '',
                    cl,
                ).strip(' ,;—-')
                cl_clean = re.sub(
                    r'(?i)^(?:the\s+lighting\s+is\s+soft\s+and\s+cinematic,?\s*)',
                    '',
                    cl_clean,
                ).strip(' ,;—-')
                if cl_clean != cl:
                    deduped = True
                if not cl_clean:
                    continue
                c_toks = _norm_token_set(cl_clean)
                if not c_toks:
                    continue
                max_cl_sim = max((_jaccard_sim(c_toks, rc) for rc in ref_clauses), default=0.0)
                if max_cl_sim >= 0.58 and not cl_new_locs:
                    deduped = True
                    continue
                if len(raw_clauses) >= 2 and len(c_toks) <= 2 and not cl_new_locs:
                    deduped = True
                    continue
                kept_clauses.append(cl_clean)
            if kept_clauses:
                cleaned_clauses = [kc.rstrip('.') for kc in kept_clauses if kc.strip(' .')]
                if cleaned_clauses:
                    joined = ', '.join(cleaned_clauses).strip()
                    if joined and joined[-1] not in '.!?':
                        joined += '.'
                    kept_parts.append(joined)
        else:
            kept_parts.append(sent)

    if not deduped:
        return preamble.strip(), False

    # Merge any trailing participial fragment (e.g. "contrasting against...") cleanly onto the prior sentence
    merged_parts: List[str] = []
    for part in kept_parts:
        p_s = part.strip()
        if not p_s:
            continue
        if merged_parts and p_s[0].islower():
            merged_parts[-1] = f"{merged_parts[-1].rstrip('. ')}, {p_s}"
        else:
            if p_s[0].islower():
                p_s = p_s[0].upper() + p_s[1:]
            merged_parts.append(p_s)

    location_lead = ' '.join(merged_parts).strip()
    if location_lead:
        location_lead = location_lead[0].upper() + location_lead[1:]
    return location_lead or preamble.strip(), True


def _parse_hierarchical_movie_script(
    txt: str,
    q_mode: str,
    default_duration_sec: float,
    default_refpack: str,
    continuity_strategy: str = 'auto_location',
) -> Optional[List[Dict]]:
    """
    Detects and parses nested `Scene N:` + `[Shot K]` movie scripts into one Scene Card per Scene:
    - Keeps all nested `[Shot K]` blocks grouped inside their parent Scene card
    - Renumbers nested shots to `[Shot 1]..[Shot M]` inside each scene for 1-to-1 H3 5s window alignment
    - Auto-sizes scene duration to `M * 5s` (clamped 5..60s) unless `[duration: Xs]` is explicitly set
    - Deduplicates repeated portrait boilerplate across Scenes 2..N into a compact Character Identity Anchor
    - Supports continuity strategies (`auto_location`, `always_direct_i2v`, `always_krea2_i2i`)
    - Supports Dual RefPacks (`Pack A` + `Pack B`) and smart 6-role defaults (`outfit=False` on unclothed/wardrobe shifts, `location=False` on location shifts without Pack B)
    """
    scene_matches = list(_TOP_SCENE_HEADER_RE.finditer(txt))
    shot_matches = list(_NESTED_SHOT_HEADER_RE.finditer(txt))
    if not scene_matches:
        return None
    if len(scene_matches) < 2 and len(shot_matches) < 1:
        return None

    strat = str(continuity_strategy or 'auto_location').strip().lower()
    if strat not in DEFAULT_CONTINUITY_STRATEGIES:
        strat = 'auto_location'

    raw_scenes: List[Tuple[str, str]] = []
    for i, m in enumerate(scene_matches):
        start_body = m.end()
        end_body = scene_matches[i + 1].start() if (i + 1) < len(scene_matches) else len(txt)
        title = re.sub(r'[\[\]:\-]+', ' ', m.group(0)).strip()
        title = re.sub(r'\s+', ' ', title)
        body = txt[start_body:end_body].strip()
        if body:
            raw_scenes.append((title, body))

    if not raw_scenes:
        return None

    parsed_scenes: List[Dict] = []
    for idx, (sc_title, body) in enumerate(raw_scenes, start=1):
        work = body
        rp_file = str(default_refpack or 'Follow [13]').strip() or 'Follow [13]'
        rp_b_file = 'None'
        bgm_loop_file = 'Follow Global'
        bgm_vol_override: Optional[float] = None
        explicit_roles_raw = ''
        no_outfit_tag = False
        no_loc_tag = False
        explicit_dur: Optional[float] = None
        cont_raw = ''

        m_rpb = re.search(r'(?i)\[\s*(?:refpack_b|pack_b|scene_pack)\s*:\s*([^\]]+)\]', work)
        if m_rpb:
            rp_b_file = m_rpb.group(1).strip() or 'None'
            work = (work[:m_rpb.start()] + work[m_rpb.end():]).strip()

        m_rp = re.search(r'(?i)\[\s*(?:refpack|refpack_a|pack_a)\s*:\s*([^\]]+)\]', work)
        if m_rp:
            rp_file = m_rp.group(1).strip()
            work = (work[:m_rp.start()] + work[m_rp.end():]).strip()

        m_bgm = re.search(r'(?i)\[\s*(?:bgm|ambient|ambient_loop|music|bgm_loop)\s*:\s*([^\]]+)\]', work)
        if m_bgm:
            raw_bgm_val = m_bgm.group(1).strip()
            bgm_loop_file = 'None' if raw_bgm_val.lower() in ('none', 'off', 'silent', 'mute', 'ingen') else (raw_bgm_val or 'Follow Global')
            work = (work[:m_bgm.start()] + work[m_bgm.end():]).strip()

        m_bgmdb = re.search(r'(?i)\[\s*(?:bgm_db|ambient_db|bgm_vol)\s*:\s*(-?\d+(?:\.\d+)?)\s*(?:db)?\s*\]', work)
        if m_bgmdb:
            try:
                bgm_vol_override = round(max(-42.0, min(-6.0, float(m_bgmdb.group(1)))), 1)
            except Exception:
                bgm_vol_override = None
            work = (work[:m_bgmdb.start()] + work[m_bgmdb.end():]).strip()

        m_roles = re.search(r'(?i)\[\s*roles?\s*:\s*([^\]]+)\]', work)
        if m_roles:
            explicit_roles_raw = m_roles.group(1).strip()
            work = (work[:m_roles.start()] + work[m_roles.end():]).strip()

        if re.search(r'(?i)\[\s*no[_\s-]?outfit\s*\]', work):
            no_outfit_tag = True
            work = re.sub(r'(?i)\[\s*no[_\s-]?outfit\s*\]', '', work).strip()

        if re.search(r'(?i)\[\s*no[_\s-]?(?:location|loc)\s*\]', work):
            no_loc_tag = True
            work = re.sub(r'(?i)\[\s*no[_\s-]?(?:location|loc)\s*\]', '', work).strip()

        m_dur = re.search(r'(?i)\[\s*(?:dur|duration|length)\s*:\s*(\d+(?:\.\d+)?)\s*s?\s*\]', work)
        if m_dur:
            try:
                explicit_dur = max(2.0, min(180.0, float(m_dur.group(1))))
            except Exception:
                explicit_dur = None
            work = (work[:m_dur.start()] + work[m_dur.end():]).strip()

        m_cut = re.search(r'(?i)\[\s*(?:cut|continuity|mode)\s*:\s*([^\]]+)\]', work)
        if m_cut:
            cont_raw = m_cut.group(1).strip()
            work = (work[:m_cut.start()] + work[m_cut.end():]).strip()

        nested_m = list(_NESTED_SHOT_HEADER_RE.finditer(work))
        if nested_m:
            preamble = work[:nested_m[0].start()].strip()
            shots: List[str] = []
            for s_i, sm in enumerate(nested_m):
                s_start = sm.end()
                s_end = nested_m[s_i + 1].start() if (s_i + 1) < len(nested_m) else len(work)
                s_body = re.sub(r'\s*\n\s*', ' ', work[s_start:s_end].strip())
                s_body = re.sub(r'\s{2,}', ' ', s_body).strip()
                if s_body:
                    shots.append(s_body)
        else:
            preamble = work.strip()
            shots = []

        parsed_scenes.append({
            'index': idx,
            'title': sc_title or f'Scene {idx}',
            'preamble': re.sub(r'\s+', ' ', preamble).strip(),
            'shots': shots,
            'rp_file': rp_file,
            'rp_b_file': rp_b_file,
            'bgm_loop_file': bgm_loop_file,
            'bgm_volume_db': bgm_vol_override,
            'explicit_roles_raw': explicit_roles_raw,
            'no_outfit_tag': no_outfit_tag,
            'no_loc_tag': no_loc_tag,
            'explicit_dur': explicit_dur,
            'cont_raw': cont_raw,
            'has_dialogue': bool(_DIALOGUE_CUE_RE.search(work)),
            'loc_tokens': _extract_location_tokens(preamble + ' ' + ' '.join(shots)),
            'preamble_locs': _extract_location_tokens(preamble),
        })

    # Build Scene 1 boilerplate reference & Story-Aware Full Character Continuity Profile for Scenes 2..N
    scene1_pre = parsed_scenes[0]['preamble'] if parsed_scenes else ''
    scene1_full_text = (scene1_pre + ' ' + ' '.join(parsed_scenes[0].get('shots') or [])).strip() if parsed_scenes else ''
    char_profile = _extract_character_continuity_profile(scene1_full_text or scene1_pre) if len(parsed_scenes) >= 2 else {'identity_anchor': '', 'hair_anchor': '', 'wardrobe_anchor': '', 'full_anchor': ''}
    char_anchor = str(char_profile.get('full_anchor') or '')
    ref_sents = [_norm_token_set(s) for s in _split_sentences_clean(scene1_pre)]
    ref_clauses: List[set] = []
    for s in _split_sentences_clean(scene1_pre):
        for cl in re.split(r'\s*(?:—|;|,)\s*', s):
            ct = _norm_token_set(cl)
            if ct:
                ref_clauses.append(ct)

    scene1_pre_locs = set(parsed_scenes[0]['preamble_locs']) if parsed_scenes else set()
    cards: List[Dict] = []
    prev_locs: set = set()
    for idx, ps in enumerate(parsed_scenes, start=1):
        raw_scene_combined = (ps['preamble'] + '\n' + '\n'.join(ps['shots'])).strip()
        shift_info = (
            detect_story_continuity_shift(
                raw_scene_combined,
                no_outfit_tag=bool(ps['no_outfit_tag']),
                base_wardrobe_anchor=str(char_profile.get('wardrobe_anchor') or ''),
                base_hair_anchor=str(char_profile.get('hair_anchor') or ''),
            )
            if idx >= 2
            else {
                'is_flashback_or_timeskip': False,
                'is_hair_change': False,
                'is_wardrobe_change': bool(ps['no_outfit_tag']),
                'relax_wardrobe': bool(ps['no_outfit_tag']),
                'relax_hair': False,
                'story_timeline_lock': not bool(ps['no_outfit_tag']),
                'continuity_shift_detected': bool(ps['no_outfit_tag']),
                'reason_code': 'no_outfit_tag' if ps['no_outfit_tag'] else 'same_timeline',
                'matched_cues': [],
            }
        )
        preamble_out = ps['preamble']
        deduped_flag = False
        if idx >= 2 and len(parsed_scenes) >= 2 and preamble_out:
            s1_chars = extract_character_tags_from_prompt(scene1_full_text or scene1_pre, is_freemium=False).get('active_characters') or []
            cur_chars = extract_character_tags_from_prompt(raw_scene_combined, is_freemium=False).get('active_characters') or []
            shares_s1_char = (not cur_chars) or (not s1_chars) or bool(set(s1_chars) & set(cur_chars))
            preamble_out, deduped_flag = _deduplicate_scene_preamble(
                preamble_out,
                ref_sents,
                ref_clauses,
                char_anchor if shares_s1_char else '',
                ref_locs=scene1_pre_locs,
                char_profile=char_profile if shares_s1_char else {},
                continuity_shift=shift_info,
            )

        shots = ps['shots']
        shot_count = len(shots)
        if ps['explicit_dur'] is not None:
            dur_s = ps['explicit_dur']
        elif shot_count >= 1:
            dur_s = max(5.0, min(60.0, float(shot_count * 5)))
        else:
            dur_s = max(2.0, min(180.0, float(default_duration_sec or 10.0)))

        # Count dialogue vs silent (SFX-only) 5s shots for UI status visibility
        if shot_count >= 1:
            vocal_shot_count = sum(1 for s_txt in shots if _DIALOGUE_CUE_RE.search(str(s_txt or '')))
            silent_shot_count = max(0, shot_count - vocal_shot_count)
        else:
            est_wins = max(1, int(round(dur_s / 5.0)))
            vocal_shot_count = est_wins if ps['has_dialogue'] else 0
            silent_shot_count = 0 if ps['has_dialogue'] else est_wins

        cur_locs = set(ps['loc_tokens'])
        cur_pre_locs = set(ps['preamble_locs'])
        new_locs = [t for t in ps['loc_tokens'] if t not in prev_locs]
        location_shifted = False
        if idx >= 2:
            if new_locs and (len(cur_pre_locs - prev_locs) > 0 or _jaccard_sim(cur_locs, prev_locs) < 0.5):
                location_shifted = True
            elif deduped_flag and new_locs:
                location_shifted = True

        if ps['cont_raw']:
            cont_mode = normalize_continuity_mode(ps['cont_raw'], scene_index=idx, queue_mode=q_mode)
        elif q_mode == 'image_batch':
            cont_mode = 'standalone'
        elif idx == 1:
            cont_mode = 'start'
        elif strat == 'always_direct_i2v':
            cont_mode = 'seamless_i2v_direct'
        elif strat == 'always_krea2_i2i':
            cont_mode = 'seamless_frame_and_refpack'
        elif location_shifted:
            cont_mode = 'hard_cut_refpack_only'
        else:
            cont_mode = 'seamless_i2v_direct'

        prompt_sections: List[str] = []
        if preamble_out:
            prompt_sections.append(preamble_out)
        for s_num, s_txt in enumerate(shots, start=1):
            prompt_sections.append(f'[Shot {s_num}]\n{s_txt}')
        final_prompt = auto_wrap_quoted_dialogue_tags('\n\n'.join(prompt_sections).strip())
        if not final_prompt:
            continue

        has_pack_b = bool(ps['rp_b_file'] and ps['rp_b_file'].lower() not in ('none', 'follow [13]'))
        if ps['explicit_roles_raw']:
            rp_roles = normalize_refpack_roles(ps['explicit_roles_raw'])
            outfit_auto_off = False
        else:
            rp_roles, outfit_auto_off = build_default_scene_refpack_roles(
                final_prompt, location_shifted=location_shifted, has_pack_b=has_pack_b, scene_index=idx
            )
        if ps['no_outfit_tag'] or (idx >= 2 and shift_info['relax_wardrobe'] and not has_pack_b):
            rp_roles['outfit'] = False
            outfit_auto_off = True
        if ps['no_loc_tag']:
            rp_roles['location'] = False

        loc_summary = ', '.join((new_locs or ps['loc_tokens'])[:4])
        char_meta_sc = extract_character_tags_from_prompt(final_prompt)
        cards.append({
            'id': f'scene_{idx:02d}',
            'index': idx,
            'scene_title': ps['title'],
            'enabled': True,
            'prompt': final_prompt,
            'negative_override': '',
            'refpack_file': ps['rp_file'],
            'refpack_b_file': ps['rp_b_file'],
            'bgm_loop_file': ps.get('bgm_loop_file', 'Follow Global'),
            'bgm_volume_db': ps.get('bgm_volume_db', None),
            'refpack_roles': rp_roles,
            'outfit_auto_disabled': bool(outfit_auto_off),
            'refpack_role_filter': 'ALL',
            'continuity_mode': cont_mode,
            'duration_sec': round(dur_s, 2),
            'shot_count': shot_count,
            'vocal_shot_count': int(vocal_shot_count),
            'silent_shot_count': int(silent_shot_count),
            'location_summary': loc_summary,
            'boilerplate_deduped': bool(deduped_flag),
            'has_dialogue': bool(ps['has_dialogue']),
            'active_characters': list(char_meta_sc['active_characters']),
            'primary_character_id': str(char_meta_sc['primary_character_id']),
            'character_labels': dict(char_meta_sc['character_labels']),
            'freemium_multi_char_capped': bool(char_meta_sc['freemium_multi_char_capped']),
            'story_timeline_lock': bool(shift_info['story_timeline_lock']),
            'continuity_shift_detected': bool(shift_info['continuity_shift_detected']),
            'continuity_shift_reason': str(shift_info['reason_code']),
            'continuity_shift_cues': list(shift_info['matched_cues']),
            'relax_wardrobe': bool(shift_info['relax_wardrobe']),
            'relax_hair': bool(shift_info['relax_hair']),
            'seed_offset': 0,
            'status': 'pending',
        })
        prev_locs = cur_locs or prev_locs

    return cards if cards else None


def split_text_to_scene_cards(
    raw_text: str,
    mode: str = 'video_movie',
    default_duration_sec: float = 10.0,
    default_refpack: str = 'Follow [13]',
    continuity_strategy: str = 'auto_location',
) -> List[Dict]:
    """
    Splits plain-text multi-prompt lists or structured movie scripts into normalized Scene Cards.
    Supports:
    - Explicit horizontal separators (`---`, `===`, `***`)
    - Hierarchical Movie Scripts (`Scene N:` with nested `[Shot K]` blocks — auto-grouped,
      renumbered `[Shot 1]..[Shot M]`, auto-sized `M * 5s`, boilerplate-deduped, and auto Hard-Cut
      on location changes)
    - Flat scene/prompt/shot headers (`[Scene 1]`, `Prompt 2:`, `[Shot 1]`)
    - Numbered lists (`1. ...`, `2) ...`)
    - Blank-line separated paragraphs (when 2+ paragraphs exist)
    - Optional inline directives inside a block:
      `[refpack: name.safetensors]`, `[duration: 12s]`, `[cut: hard|seamless|standalone]`
    """
    txt = str(raw_text or '').replace('\r\n', '\n').replace('\r', '\n').strip()
    if not txt:
        return []

    q_mode = 'image_batch' if str(mode or '').strip().lower() == 'image_batch' else 'video_movie'
    has_hr = bool(re.search(r'(?m)^\s*(?:---+|===+|\*\*\*+)\s*$', txt))

    if not has_hr:
        hier_cards = _parse_hierarchical_movie_script(
            txt, q_mode, default_duration_sec, default_refpack, continuity_strategy=continuity_strategy
        )
        if hier_cards is not None and len(hier_cards) >= 1:
            return hier_cards

    strat = str(continuity_strategy or 'auto_location').strip().lower()
    if strat not in DEFAULT_CONTINUITY_STRATEGIES:
        strat = 'auto_location'

    raw_blocks: List[str] = []
    if has_hr:
        raw_blocks = [b.strip() for b in re.split(r'(?m)^\s*(?:---+|===+|\*\*\*+)\s*$', txt) if b.strip()]
    elif re.search(r'(?im)^\s*(?:\[?\s*(?:scene|scen|prompt|shot|akt|act)\s*\d+\s*[\]:\-]?)', txt):
        parts = re.split(r'(?im)^(?=\s*\[?\s*(?:scene|scen|prompt|shot|akt|act)\s*\d+\s*[\]:\-]?)', txt)
        for p in parts:
            cleaned = re.sub(r'(?im)^\s*\[?\s*(?:scene|scen|prompt|shot|akt|act)\s*\d+\s*[\]:\-]?\s*', '', p.strip(), count=1).strip()
            if cleaned:
                raw_blocks.append(cleaned)
    elif len(re.findall(r'(?m)^\s*\d+[\.\)]\s+\S+', txt)) >= 2:
        parts = re.split(r'(?m)^(?=\s*\d+[\.\)]\s+)', txt)
        for p in parts:
            cleaned = re.sub(r'(?m)^\s*\d+[\.\)]\s+', '', p.strip(), count=1).strip()
            if cleaned:
                raw_blocks.append(cleaned)
    elif '\n\n' in txt:
        cands = [b.strip() for b in re.split(r'\n\s*\n+', txt) if b.strip()]
        raw_blocks = cands if len(cands) >= 2 else [txt]
    else:
        raw_blocks = [txt]

    cards: List[Dict] = []
    for idx, block in enumerate(raw_blocks, start=1):
        prompt_text = block
        rp_file = str(default_refpack or 'Follow [13]').strip() or 'Follow [13]'
        rp_b_file = 'None'
        bgm_loop_file = 'Follow Global'
        bgm_vol_override: Optional[float] = None
        explicit_roles_raw = ''
        no_outfit_tag = False
        no_loc_tag = False
        dur_s = max(2.0, min(180.0, float(default_duration_sec or 10.0)))
        explicit_dur = False
        cont_raw = ''

        m_rpb = re.search(r'(?i)\[\s*(?:refpack_b|pack_b|scene_pack)\s*:\s*([^\]]+)\]', prompt_text)
        if m_rpb:
            rp_b_file = m_rpb.group(1).strip() or 'None'
            prompt_text = (prompt_text[:m_rpb.start()] + prompt_text[m_rpb.end():]).strip()

        m_rp = re.search(r'(?i)\[\s*(?:refpack|refpack_a|pack_a)\s*:\s*([^\]]+)\]', prompt_text)
        if m_rp:
            rp_file = m_rp.group(1).strip()
            prompt_text = (prompt_text[:m_rp.start()] + prompt_text[m_rp.end():]).strip()

        m_bgm = re.search(r'(?i)\[\s*(?:bgm|ambient|ambient_loop|music|bgm_loop)\s*:\s*([^\]]+)\]', prompt_text)
        if m_bgm:
            raw_bgm_val = m_bgm.group(1).strip()
            bgm_loop_file = 'None' if raw_bgm_val.lower() in ('none', 'off', 'silent', 'mute', 'ingen') else (raw_bgm_val or 'Follow Global')
            prompt_text = (prompt_text[:m_bgm.start()] + prompt_text[m_bgm.end():]).strip()

        m_bgmdb = re.search(r'(?i)\[\s*(?:bgm_db|ambient_db|bgm_vol)\s*:\s*(-?\d+(?:\.\d+)?)\s*(?:db)?\s*\]', prompt_text)
        if m_bgmdb:
            try:
                bgm_vol_override = round(max(-42.0, min(-6.0, float(m_bgmdb.group(1)))), 1)
            except Exception:
                bgm_vol_override = None
            prompt_text = (prompt_text[:m_bgmdb.start()] + prompt_text[m_bgmdb.end():]).strip()

        m_roles = re.search(r'(?i)\[\s*roles?\s*:\s*([^\]]+)\]', prompt_text)
        if m_roles:
            explicit_roles_raw = m_roles.group(1).strip()
            prompt_text = (prompt_text[:m_roles.start()] + prompt_text[m_roles.end():]).strip()

        if re.search(r'(?i)\[\s*no[_\s-]?outfit\s*\]', prompt_text):
            no_outfit_tag = True
            prompt_text = re.sub(r'(?i)\[\s*no[_\s-]?outfit\s*\]', '', prompt_text).strip()

        if re.search(r'(?i)\[\s*no[_\s-]?(?:location|loc)\s*\]', prompt_text):
            no_loc_tag = True
            prompt_text = re.sub(r'(?i)\[\s*no[_\s-]?(?:location|loc)\s*\]', '', prompt_text).strip()

        m_dur = re.search(r'(?i)\[\s*(?:dur|duration|length)\s*:\s*(\d+(?:\.\d+)?)\s*s?\s*\]', prompt_text)
        if m_dur:
            try:
                dur_s = max(2.0, min(180.0, float(m_dur.group(1))))
                explicit_dur = True
            except Exception as _ez_diag_err:
                _ez_diag_warn('split_text_to_scene_cards:927', _ez_diag_err)
            prompt_text = (prompt_text[:m_dur.start()] + prompt_text[m_dur.end():]).strip()

        m_cut = re.search(r'(?i)\[\s*(?:cut|continuity|mode)\s*:\s*([^\]]+)\]', prompt_text)
        if m_cut:
            cont_raw = m_cut.group(1).strip()
            prompt_text = (prompt_text[:m_cut.start()] + prompt_text[m_cut.end():]).strip()

        nested_shots = list(_NESTED_SHOT_HEADER_RE.finditer(prompt_text))
        shot_count = len(nested_shots)
        if (not explicit_dur) and shot_count >= 2:
            dur_s = max(5.0, min(60.0, float(shot_count * 5)))

        prompt_text = auto_wrap_quoted_dialogue_tags(re.sub(r'[ \t]{2,}', ' ', prompt_text).strip())
        if not prompt_text:
            continue

        if cont_raw:
            cont_mode = normalize_continuity_mode(cont_raw, scene_index=idx, queue_mode=q_mode)
        elif q_mode == 'image_batch':
            cont_mode = 'standalone'
        elif idx == 1:
            cont_mode = 'start'
        elif strat == 'always_krea2_i2i':
            cont_mode = 'seamless_frame_and_refpack'
        else:
            cont_mode = 'seamless_i2v_direct'

        has_pack_b = bool(rp_b_file and rp_b_file.lower() not in ('none', 'follow [13]'))
        if explicit_roles_raw:
            rp_roles = normalize_refpack_roles(explicit_roles_raw)
            outfit_auto_off = False
        else:
            rp_roles, outfit_auto_off = build_default_scene_refpack_roles(
                prompt_text, location_shifted=False, has_pack_b=has_pack_b, scene_index=idx
            )
        if no_outfit_tag:
            rp_roles['outfit'] = False
            outfit_auto_off = True
        if no_loc_tag:
            rp_roles['location'] = False

        char_meta_sc2 = extract_character_tags_from_prompt(prompt_text)
        cards.append({
            'id': f'scene_{idx:02d}',
            'index': idx,
            'scene_title': f'Scene {idx}',
            'enabled': True,
            'prompt': prompt_text,
            'negative_override': '',
            'refpack_file': rp_file,
            'refpack_b_file': rp_b_file,
            'bgm_loop_file': bgm_loop_file,
            'bgm_volume_db': bgm_vol_override,
            'refpack_roles': rp_roles,
            'outfit_auto_disabled': bool(outfit_auto_off),
            'refpack_role_filter': 'ALL',
            'continuity_mode': cont_mode,
            'duration_sec': round(dur_s, 2),
            'shot_count': shot_count,
            'location_summary': ', '.join(_extract_location_tokens(prompt_text)[:4]),
            'boilerplate_deduped': False,
            'has_dialogue': bool(_DIALOGUE_CUE_RE.search(prompt_text)),
            'active_characters': list(char_meta_sc2['active_characters']),
            'primary_character_id': str(char_meta_sc2['primary_character_id']),
            'character_labels': dict(char_meta_sc2['character_labels']),
            'freemium_multi_char_capped': bool(char_meta_sc2['freemium_multi_char_capped']),
            'seed_offset': 0,
            'status': 'pending',
        })
    return cards


def has_inline_multi_prompt_markers(raw_text: str) -> bool:
    txt = str(raw_text or '').replace('\r\n', '\n').replace('\r', '\n').strip()
    if not txt:
        return False
    if re.search(r'(?m)^\s*(?:---+|===+)\s*$', txt):
        parts = [b.strip() for b in re.split(r'(?m)^\s*(?:---+|===+)\s*$', txt) if b.strip()]
        return len(parts) >= 2
    return False


def parse_multi_prompt_queue(
    raw_queue_json: str = '',
    fallback_text: str = '',
    default_duration_sec: float = 10.0,
    default_mode: str = 'image_batch',
) -> Dict:
    """
    Parses structured `multi_prompt_queue_json` (from the UI Scene Card panel) OR
    auto-detects explicit `---` / `===` multi-prompt delimiters in `fallback_text`.
    Returns a normalized queue dict with `active: bool` (True when >= 2 enabled scenes or
    explicit structured queue with >= 1 enabled scene).
    """
    raw_j = str(raw_queue_json or '').strip()
    q_mode = 'image_batch' if str(default_mode or '').strip().lower() == 'image_batch' else 'video_movie'
    parsed_obj = None

    if raw_j:
        if raw_j.startswith('{') or raw_j.startswith('['):
            try:
                cand = json.loads(raw_j)
                if isinstance(cand, dict):
                    parsed_obj = cand
                elif isinstance(cand, list):
                    parsed_obj = {'scenes': cand}
            except Exception:
                parsed_obj = None
        else:
            cards = split_text_to_scene_cards(raw_j, mode=q_mode, default_duration_sec=default_duration_sec)
            if cards:
                parsed_obj = {'scenes': cards, 'mode': q_mode}

    if parsed_obj is None and has_inline_multi_prompt_markers(fallback_text):
        cards = split_text_to_scene_cards(fallback_text, mode=q_mode, default_duration_sec=default_duration_sec)
        if len(cards) >= 2:
            parsed_obj = {'scenes': cards, 'mode': q_mode, 'from_inline_delimiters': True}

    if not isinstance(parsed_obj, dict):
        return {
            'schema': MULTI_PROMPT_SCHEMA_VERSION,
            'active': False,
            'project_id': '',
            'mode': q_mode,
            'global_seed_step': 'increment',
            'stitch_transition': 'micro_audio_xfade',
            'vlm_compile_mode': 'auto',
            'scenes': [],
            'enabled_scenes': [],
        }

    eff_mode = str(parsed_obj.get('mode') or q_mode).strip().lower()
    if eff_mode not in ('image_batch', 'video_movie'):
        eff_mode = q_mode
    seed_step = str(parsed_obj.get('global_seed_step') or 'increment').strip().lower()
    if seed_step not in SEED_STEP_MODES:
        seed_step = 'increment'
    stitch_tr = str(parsed_obj.get('stitch_transition') or 'micro_audio_xfade').strip().lower()
    if stitch_tr not in STITCH_TRANSITION_MODES:
        stitch_tr = 'micro_audio_xfade'
    vlm_cmode = str(parsed_obj.get('vlm_compile_mode') or 'auto').strip().lower()
    if vlm_cmode not in VLM_COMPILE_MODES:
        vlm_cmode = 'auto'

    norm_scenes: List[Dict] = []
    for raw_idx, item in enumerate(parsed_obj.get('scenes') or [], start=1):
        if isinstance(item, str):
            p_txt = item.strip()
            if not p_txt:
                continue
            item = {'prompt': p_txt}
        if not isinstance(item, dict):
            continue
        p_txt = str(item.get('prompt') or '').strip()
        if not p_txt:
            continue
        sc_idx = len(norm_scenes) + 1
        sc_id = re.sub(r'[^a-zA-Z0-9_-]+', '_', str(item.get('id') or f'scene_{sc_idx:02d}')).strip('_-') or f'scene_{sc_idx:02d}'
        try:
            dur_val = max(2.0, min(180.0, float(item.get('duration_sec') or default_duration_sec or 10.0)))
        except Exception:
            dur_val = float(default_duration_sec or 10.0)
        try:
            seed_off = int(item.get('seed_offset') or 0)
        except Exception:
            seed_off = 0
        try:
            shot_cnt_val = int(item.get('shot_count') or len(list(_NESTED_SHOT_HEADER_RE.finditer(p_txt))))
        except Exception:
            shot_cnt_val = 0
        char_meta_q = extract_character_tags_from_prompt(p_txt)
        raw_active_chars = item.get('active_characters')
        eff_active_chars = (
            [normalize_character_id(c) for c in raw_active_chars if str(c or '').strip()]
            if isinstance(raw_active_chars, list) and raw_active_chars
            else list(char_meta_q['active_characters'])
        )
        if is_sequencer_freemium_runtime():
            eff_active_chars = [c for c in eff_active_chars if c == 'char_1'][:1] or (['char_1'] if char_meta_q['active_characters'] else [])
        eff_primary_char = normalize_character_id(item.get('primary_character_id')) if item.get('primary_character_id') else (eff_active_chars[0] if eff_active_chars else '')
        if is_sequencer_freemium_runtime() and eff_primary_char:
            eff_primary_char = 'char_1'
        norm_scenes.append({
            'id': sc_id,
            'index': sc_idx,
            'scene_title': str(item.get('scene_title') or f'Scene {sc_idx}').strip(),
            'enabled': bool(item.get('enabled', True)),
            'prompt': p_txt,
            'negative_override': str(item.get('negative_override') or '').strip(),
            'refpack_file': str(item.get('refpack_file') or 'Follow [13]').strip() or 'Follow [13]',
            'refpack_b_file': str(item.get('refpack_b_file') or 'None').strip() or 'None',
            'refpack_roles': normalize_refpack_roles(item.get('refpack_roles')),
            'outfit_auto_disabled': bool(item.get('outfit_auto_disabled', False)),
            'refpack_role_filter': str(item.get('refpack_role_filter') or 'ALL').strip() or 'ALL',
            'continuity_mode': normalize_continuity_mode(item.get('continuity_mode', ''), scene_index=sc_idx, queue_mode=eff_mode),
            'duration_sec': round(dur_val, 2),
            'shot_count': max(0, shot_cnt_val),
            'location_summary': str(item.get('location_summary') or '').strip(),
            'boilerplate_deduped': bool(item.get('boilerplate_deduped', False)),
            'has_dialogue': bool(item.get('has_dialogue', bool(_DIALOGUE_CUE_RE.search(p_txt)))),
            'active_characters': eff_active_chars,
            'primary_character_id': eff_primary_char,
            'character_labels': dict(char_meta_q['character_labels']),
            'freemium_multi_char_capped': bool(char_meta_q['freemium_multi_char_capped']),
            'seed_offset': seed_off,
            'status': str(item.get('status') or 'pending').strip().lower(),
            'last_output_video': str(item.get('last_output_video') or '').strip(),
            'last_output_image': str(item.get('last_output_image') or '').strip(),
            'last_frame_path': str(item.get('last_frame_path') or '').strip(),
            'staged_input_name': str(item.get('staged_input_name') or '').strip(),
        })

    enabled_scenes = [s for s in norm_scenes if s['enabled']]
    is_active = len(enabled_scenes) >= 2 or (bool(parsed_obj.get('force_active', False)) and len(enabled_scenes) >= 1)
    proj_id = sanitize_project_id(str(parsed_obj.get('project_id') or '')) if is_active else str(parsed_obj.get('project_id') or '').strip()
    cont_strat = str(parsed_obj.get('continuity_strategy') or 'auto_location').strip().lower()
    if cont_strat not in DEFAULT_CONTINUITY_STRATEGIES:
        cont_strat = 'auto_location'

    return {
        'schema': MULTI_PROMPT_SCHEMA_VERSION,
        'active': bool(is_active),
        'project_id': proj_id,
        'mode': eff_mode,
        'global_seed_step': seed_step,
        'stitch_transition': stitch_tr,
        'vlm_compile_mode': vlm_cmode,
        'continuity_strategy': cont_strat,
        'hero_character_refpack': str(parsed_obj.get('hero_character_refpack') or 'Follow [13]').strip() or 'Follow [13]',
        'lock_slot1_character_chain': bool(parsed_obj.get('lock_slot1_character_chain', True)),
        'from_inline_delimiters': bool(parsed_obj.get('from_inline_delimiters', False)),
        'scenes': norm_scenes,
        'enabled_scenes': enabled_scenes,
    }


def _get_allowed_sequencer_media_roots(base_dir: str = '', input_base_dir: str = '') -> List[Path]:
    roots: List[Path] = []
    for cand in (get_movies_output_root(base_dir), _resolve_comfy_input_dir(input_base_dir)):
        try:
            roots.append(cand.resolve())
        except Exception as _ez_diag_err:
            _ez_diag_warn('_get_allowed_sequencer_media_roots:1149', _ez_diag_err)
    try:
        import folder_paths  # type: ignore
        for getter in ('get_output_directory', 'get_input_directory', 'get_temp_directory'):
            fn = getattr(folder_paths, getter, None)
            if callable(fn):
                d = fn()
                if d:
                    roots.append(Path(d).resolve())
        mdir = getattr(folder_paths, 'models_dir', None)
        if mdir:
            roots.append((Path(mdir) / 'music').resolve())
    except Exception as _ez_diag_err:
        _ez_diag_warn('_get_allowed_sequencer_media_roots:1162', _ez_diag_err)
    if base_dir:
        try:
            roots.append(Path(base_dir).resolve())
        except Exception as _ez_diag_err:
            _ez_diag_warn('_get_allowed_sequencer_media_roots:1167', _ez_diag_err)
    if input_base_dir:
        try:
            roots.append(Path(input_base_dir).resolve())
        except Exception as _ez_diag_err:
            _ez_diag_warn('_get_allowed_sequencer_media_roots:1172', _ez_diag_err)
    return roots


def _is_path_within_root(candidate: Path, root: Path) -> bool:
    try:
        cand_nc = os.path.normcase(os.path.abspath(str(candidate)))
        root_nc = os.path.normcase(os.path.abspath(str(root)))
        return os.path.commonpath([cand_nc, root_nc]) == root_nc
    except (ValueError, OSError):
        return False


def _validate_confined_media_path(raw_path: str, base_dir: str = '', input_base_dir: str = '') -> str:
    txt = str(raw_path or '').strip()
    if not txt:
        return ''
    try:
        abs_p = Path(os.path.abspath(txt))
        resolved = abs_p.resolve()
    except Exception:
        return ''
    if not resolved.is_file():
        return ''
    allowed_roots = _get_allowed_sequencer_media_roots(base_dir=base_dir, input_base_dir=input_base_dir)
    # Also include raw (pre-resolve) roots so Windows junctions/symlinks inside ComfyUI input/output work reliably.
    raw_roots: List[Path] = []
    for raw_cand in (get_movies_output_root(base_dir), _resolve_comfy_input_dir(input_base_dir)):
        try:
            raw_roots.append(Path(os.path.abspath(str(raw_cand))))
        except Exception:
            pass
    if base_dir:
        raw_roots.append(Path(os.path.abspath(str(base_dir))))
    if input_base_dir:
        raw_roots.append(Path(os.path.abspath(str(input_base_dir))))

    for root in allowed_roots:
        if _is_path_within_root(resolved, root) or _is_path_within_root(abs_p, root):
            return str(resolved)
    for root in raw_roots:
        if _is_path_within_root(abs_p, root):
            return str(resolved)
    print(f'[EZ-SEQUENCER] [WARN] Blocked out-of-bounds media path outside ComfyUI roots: {txt}')
    return ''


def load_or_init_project_manifest(
    project_id: str,
    scenes: Optional[List[Dict]] = None,
    mode: str = 'video_movie',
    stitch_transition: str = 'micro_audio_xfade',
    base_dir: str = '',
) -> Tuple[Path, Dict]:
    clean_pid = sanitize_project_id(project_id)
    movies_root = get_movies_output_root(base_dir).resolve()
    proj_dir = (movies_root / clean_pid).resolve()
    if not _is_path_within_root(proj_dir, movies_root):
        raise ValueError(f'Unsafe project_id resolved outside movies output root: {project_id!r}')
    proj_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = proj_dir / 'manifest.json'
    manifest: Dict = {}
    if manifest_path.is_file():
        try:
            loaded = json.loads(manifest_path.read_text(encoding='utf-8'))
            if isinstance(loaded, dict):
                manifest = loaded
        except Exception:
            manifest = {}

    if not manifest:
        manifest = {
            'schema': MULTI_PROMPT_SCHEMA_VERSION,
            'project_id': clean_pid,
            'mode': str(mode or 'video_movie'),
            'stitch_transition': str(stitch_transition or 'micro_audio_xfade'),
            'created_at': datetime.now().isoformat(timespec='seconds'),
            'updated_at': datetime.now().isoformat(timespec='seconds'),
            'scenes': [],
            'character_bank': {},
            'master_video_path': '',
        }
    elif not isinstance(manifest.get('character_bank'), dict):
        manifest['character_bank'] = {}

    if isinstance(scenes, list) and scenes:
        existing_by_id = {
            str(s.get('id')): s
            for s in (manifest.get('scenes') or [])
            if isinstance(s, dict) and s.get('id')
        }
        merged = []
        for idx, sc in enumerate(scenes, start=1):
            sc_copy = dict(sc)
            sid = str(sc_copy.get('id') or f'scene_{idx:02d}')
            prev = existing_by_id.get(sid) or {}
            for keep_k in ('video_path', 'image_path', 'last_frame_path', 'staged_input_name', 'extracted_character_frames', 'status', 'seed'):
                if not sc_copy.get(keep_k) and prev.get(keep_k):
                    sc_copy[keep_k] = prev[keep_k]
            merged.append(sc_copy)
        manifest['scenes'] = merged

    manifest['updated_at'] = datetime.now().isoformat(timespec='seconds')
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding='utf-8')
    return proj_dir, manifest


def stage_frame_to_comfy_input(frame_path: Path, project_id: str, scene_id: str, input_base_dir: str = '') -> str:
    """
    Copies a scene's last-frame PNG into ComfyUI's input directory (`ez_sequencer/...`)
    so EZ [01] `source_image` can load it directly on the next scene pass.
    Returns the relative filename suitable for `LoadImage` / `EZ [01].source_image`.
    """
    if not frame_path.is_file():
        return ''
    in_root = _resolve_comfy_input_dir(input_base_dir)
    stage_dir = in_root / 'ez_sequencer'
    stage_dir.mkdir(parents=True, exist_ok=True)
    clean_pid = sanitize_project_id(project_id)
    clean_sid = re.sub(r'[^a-zA-Z0-9_-]+', '_', str(scene_id or 'scene')).strip('_-') or 'scene'
    dest_name = f'{clean_pid}_{clean_sid}_last_frame.png'
    dest_path = stage_dir / dest_name
    shutil.copy2(str(frame_path), str(dest_path))
    return f'ez_sequencer/{dest_name}'


def extract_and_save_last_frame_from_tensor(frames_bhwc, out_path: Path) -> str:
    """
    Saves the final RGB frame from a `[F, H, W, C]` float tensor (0..1) or numpy array as PNG.
    """
    try:
        import numpy as np
        from PIL import Image
        arr = frames_bhwc
        if hasattr(arr, 'detach'):
            arr = arr.detach().cpu().float().numpy()
        arr = np.asarray(arr)
        if arr.ndim == 4 and arr.shape[0] > 0:
            last_f = arr[-1]
        elif arr.ndim == 3:
            last_f = arr
        else:
            return ''
        if last_f.shape[-1] >= 3:
            last_f = last_f[..., :3]
        if last_f.dtype != np.uint8:
            if float(last_f.max()) <= 1.5:
                last_f = np.clip(last_f * 255.0, 0, 255).astype(np.uint8)
            else:
                last_f = np.clip(last_f, 0, 255).astype(np.uint8)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(last_f).save(str(out_path))
        return str(out_path)
    except Exception:
        return ''


def _resolve_ffmpeg_bin() -> str:
    ff = shutil.which('ffmpeg')
    if ff:
        return ff
    try:
        import imageio_ffmpeg  # type: ignore
        return str(imageio_ffmpeg.get_ffmpeg_exe() or '')
    except Exception:
        return ''


def _resolve_ffprobe_bin(ffmpeg_bin: str = '') -> str:
    fp = shutil.which('ffprobe')
    if fp:
        return fp
    if ffmpeg_bin:
        cand = Path(ffmpeg_bin).with_name('ffprobe' + Path(ffmpeg_bin).suffix)
        if cand.is_file():
            return str(cand)
    return ''


def extract_last_frame_from_video_ffmpeg(video_path: str, out_png_path: Path) -> str:
    ff = _resolve_ffmpeg_bin()
    if not ff or not video_path or not Path(video_path).is_file():
        return ''
    out_png_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ff, '-y', '-hide_banner', '-loglevel', 'error',
        '-sseof', '-0.12',
        '-i', str(video_path),
        '-update', '1',
        '-frames:v', '1',
        str(out_png_path),
    ]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if res.returncode == 0 and out_png_path.is_file() and out_png_path.stat().st_size > 64:
            return str(out_png_path)
    except Exception as _ez_diag_err:
        _ez_diag_warn('extract_last_frame_from_video_ffmpeg:1342', _ez_diag_err)
    return ''


def _is_auto_sequencer_staged_image_name(image_name: str) -> bool:
    norm = str(image_name or '').strip().replace('\\', '/').lower()
    if not norm:
        return False
    base = norm.rsplit('/', 1)[-1]
    if norm.startswith('ez_sequencer/') or '/ez_sequencer/' in norm:
        return True
    return base.endswith('_char_frame.png') or base.endswith('_last_frame.png')


def _is_manual_pin_character_frame_name(image_name: str) -> bool:
    """Returns True ONLY for explicitly user-picked manual_pin Character Bank frames (never auto-captured scene frames)."""
    norm = str(image_name or '').strip().replace('\\', '/').lower()
    if not norm:
        return False
    base = norm.rsplit('/', 1)[-1]
    return '_manual_pin_' in base and base.endswith('_char_frame.png')


def stage_character_frame_to_comfy_input(
    frame_path: Path,
    project_id: str,
    char_id: str,
    input_base_dir: str = '',
    scene_id: str = '',
    revision_tag: str = '',
) -> str:
    """
    Copies a character's latest sharp CharacterFrame PNG into ComfyUI's input directory
    with a unique per-scene/revision filename (`ez_sequencer/{project_id}_{char_id}_{tag}_char_frame.png`)
    so ComfyUI's browser thumbnail cache and node IS_CHANGED signature never serve a stale
    earlier scene's frame. Removes superseded auto-staged files for the same (project, char).
    """
    if not frame_path.is_file():
        return ''
    in_root = _resolve_comfy_input_dir(input_base_dir)
    stage_dir = in_root / 'ez_sequencer'
    stage_dir.mkdir(parents=True, exist_ok=True)
    clean_pid = sanitize_project_id(project_id)
    clean_cid = normalize_character_id(char_id)
    clean_sid = re.sub(r'[^a-zA-Z0-9_-]+', '_', str(scene_id or '').strip()).strip('_')
    clean_rev = re.sub(r'[^a-zA-Z0-9_-]+', '', str(revision_tag or '').strip())
    if not clean_rev:
        clean_rev = uuid.uuid4().hex[:6]
    tag_part = f'{clean_sid}_{clean_rev}' if clean_sid else clean_rev
    dest_name = f'{clean_pid}_{clean_cid}_{tag_part}_char_frame.png'
    dest_path = stage_dir / dest_name
    # Remove legacy / superseded auto-staged CharacterFrame files for this (project, char)
    prefix = f'{clean_pid}_{clean_cid}_'
    legacy_name = f'{clean_pid}_{clean_cid}_char_frame.png'
    try:
        for old_p in stage_dir.iterdir():
            if not old_p.is_file() or old_p.name == dest_name:
                continue
            if old_p.name == legacy_name or (old_p.name.startswith(prefix) and old_p.name.endswith('_char_frame.png')):
                try:
                    old_p.unlink()
                except Exception:
                    pass
    except Exception:
        pass
    shutil.copy2(str(frame_path), str(dest_path))
    return f'ez_sequencer/{dest_name}'


def _get_cached_charframe_face_analyzer():
    """Lazy singleton for InsightFace buffalo_l face detector/embedder (reuses ComfyUI models/insightface)."""
    global _CACHED_CHARFRAME_FACE_ANALYZER, _CACHED_CHARFRAME_FACE_ANALYZER_INIT
    if _CACHED_CHARFRAME_FACE_ANALYZER_INIT:
        return _CACHED_CHARFRAME_FACE_ANALYZER
    _CACHED_CHARFRAME_FACE_ANALYZER_INIT = True
    try:
        import insightface  # type: ignore
        models_root = None
        try:
            import folder_paths  # type: ignore
            if getattr(folder_paths, 'models_dir', None):
                models_root = Path(folder_paths.models_dir)
        except Exception:
            models_root = None
        if models_root is None:
            models_root = Path(__file__).resolve().parents[3] / 'models'
        if_root = models_root / 'insightface'
        if not if_root.exists():
            return None
        providers = ['CUDAExecutionProvider', 'CPUExecutionProvider']
        try:
            import onnxruntime as ort  # type: ignore
            avail = set(ort.get_available_providers() or [])
            providers = [p for p in providers if p in avail] or ['CPUExecutionProvider']
        except Exception:
            providers = ['CPUExecutionProvider']
        app_if = insightface.app.FaceAnalysis(name='buffalo_l', root=str(if_root), providers=providers)
        app_if.prepare(ctx_id=0 if 'CUDAExecutionProvider' in providers else -1, det_size=(640, 640))
        _CACHED_CHARFRAME_FACE_ANALYZER = app_if
        return app_if
    except Exception as _ez_diag_err:
        _ez_diag_warn('_get_cached_charframe_face_analyzer', _ez_diag_err)
        _CACHED_CHARFRAME_FACE_ANALYZER = None
        return None


def _compute_laplacian_sharpness_rgb(crop_rgb_u8) -> float:
    """Fast pure-numpy 3x3 discrete Laplacian variance on luminance channel (zero external cv2 hard-dep)."""
    try:
        import numpy as np
        arr = np.asarray(crop_rgb_u8, dtype=np.float32)
        if arr.ndim == 3 and arr.shape[-1] >= 3:
            gray = 0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2]
        elif arr.ndim == 2:
            gray = arr
        else:
            return 0.0
        if gray.shape[0] < 6 or gray.shape[1] < 6:
            return 0.0
        lap = (
            gray[:-2, 1:-1] + gray[2:, 1:-1] + gray[1:-1, :-2] + gray[1:-1, 2:]
            - 4.0 * gray[1:-1, 1:-1]
        )
        return float(np.var(lap))
    except Exception:
        return 0.0


def _score_face_candidate_on_rgb(rgb_u8, bbox, kps=None, det_score: float = 0.8) -> Dict[str, float]:
    """
    Scores a detected face candidate on an RGB uint8 frame:
    - size_score: rejects tiny/distant faces
    - frontal_score: uses 5-pt landmarks (left_eye, right_eye, nose, left_mouth, right_mouth)
      to reject extreme side profiles / back-of-head false positives
    - sharpness_score: Laplacian variance inside face crop (rejects motion blur)
    - exposure_score: rejects blown-out neon glare or pitch-black silhouette
    """
    import numpy as np
    h_img, w_img = int(rgb_u8.shape[0]), int(rgb_u8.shape[1])
    x1, y1, x2, y2 = [float(v) for v in bbox[:4]]
    x1_c = max(0, min(w_img - 1, int(round(x1))))
    y1_c = max(0, min(h_img - 1, int(round(y1))))
    x2_c = max(x1_c + 1, min(w_img, int(round(x2))))
    y2_c = max(y1_c + 1, min(h_img, int(round(y2))))
    fw = float(x2_c - x1_c)
    fh = float(y2_c - y1_c)
    area_ratio = (fw * fh) / float(max(1, w_img * h_img))
    size_score = max(0.0, min(1.0, (min(fw, fh) / max(1.0, min(w_img, h_img) * 0.16))))
    if fw < 36.0 or fh < 36.0 or area_ratio < 0.004:
        size_score *= 0.25

    frontal_score = 0.72
    if kps is not None:
        try:
            kp = np.asarray(kps, dtype=np.float32)
            if kp.shape[0] >= 5 and kp.shape[1] >= 2:
                le, re_pt, nose, lm, rm = kp[0], kp[1], kp[2], kp[3], kp[4]
                eye_dx = abs(float(re_pt[0] - le[0]))
                eye_mid_x = 0.5 * (float(le[0]) + float(re_pt[0]))
                eye_mid_y = 0.5 * (float(le[1]) + float(re_pt[1]))
                mouth_mid_y = 0.5 * (float(lm[1]) + float(rm[1]))
                yaw_ratio = abs(float(nose[0]) - eye_mid_x) / max(1.0, eye_dx)
                eye_span_ratio = eye_dx / max(1.0, fw)
                # Natural frontal / gentle 3/4 view has yaw_ratio <= 0.48 and eye_span_ratio >= 0.24
                yaw_pen = max(0.0, min(1.0, 1.0 - max(0.0, yaw_ratio - 0.18) * 1.15))
                span_bonus = max(0.0, min(1.0, eye_span_ratio / 0.34))
                vert_ok = 1.0 if (mouth_mid_y > float(nose[1]) > eye_mid_y - 2.0) else 0.35
                frontal_score = max(0.0, min(1.0, (0.55 * yaw_pen + 0.45 * span_bonus) * vert_ok))
        except Exception:
            frontal_score = 0.65

    crop = rgb_u8[y1_c:y2_c, x1_c:x2_c, :3]
    lap_var = _compute_laplacian_sharpness_rgb(crop)
    sharpness_score = max(0.0, min(1.0, lap_var / 140.0))

    mean_luma = float(np.mean(crop)) if crop.size > 0 else 0.0
    if mean_luma < 22.0 or mean_luma > 242.0:
        exposure_score = 0.25
    elif mean_luma < 38.0 or mean_luma > 228.0:
        exposure_score = 0.65
    else:
        exposure_score = 1.0

    det_s = max(0.0, min(1.0, float(det_score or 0.75)))
    combined = (
        0.28 * det_s
        + 0.27 * frontal_score
        + 0.25 * sharpness_score
        + 0.12 * size_score
        + 0.08 * exposure_score
    )
    return {
        'quality_score': round(float(combined), 4),
        'frontal_score': round(float(frontal_score), 4),
        'sharpness_score': round(float(sharpness_score), 4),
        'size_score': round(float(size_score), 4),
        'exposure_score': round(float(exposure_score), 4),
        'center_x': round(float((x1_c + x2_c) * 0.5 / max(1, w_img)), 4),
    }


def _detect_faces_on_rgb_frame(rgb_u8, face_analyzer=None) -> List[Dict[str, Any]]:
    """
    Detects faces on an RGB uint8 frame using InsightFace (preferred, returns 512-d embedding + 5-pt kps)
    or OpenCV Haar cascade fallback (when InsightFace is unavailable).
    """
    import numpy as np
    analyzer = face_analyzer if face_analyzer is not None else _get_cached_charframe_face_analyzer()
    results: List[Dict[str, Any]] = []
    if analyzer is not None:
        try:
            bgr = rgb_u8[..., ::-1].copy()
            faces = analyzer.get(bgr) or []
            for f in faces:
                bbox = getattr(f, 'bbox', None)
                if bbox is None and isinstance(f, dict):
                    bbox = f.get('bbox')
                if bbox is None:
                    continue
                kps = getattr(f, 'kps', None) if not isinstance(f, dict) else f.get('kps')
                det_s = float(getattr(f, 'det_score', 0.8) if not isinstance(f, dict) else f.get('det_score', 0.8))
                emb = getattr(f, 'normed_embedding', None) if not isinstance(f, dict) else f.get('normed_embedding')
                if emb is None:
                    raw_emb = getattr(f, 'embedding', None) if not isinstance(f, dict) else f.get('embedding')
                    if raw_emb is not None:
                        v = np.asarray(raw_emb, dtype=np.float32)
                        nrm = float(np.linalg.norm(v))
                        if nrm > 1e-6:
                            emb = v / nrm
                emb_list = [round(float(x), 5) for x in np.asarray(emb, dtype=np.float32).reshape(-1).tolist()] if emb is not None else []
                metrics = _score_face_candidate_on_rgb(rgb_u8, bbox, kps=kps, det_score=det_s)
                results.append({
                    'bbox': [float(v) for v in bbox[:4]],
                    'det_score': det_s,
                    'embedding': emb_list,
                    **metrics,
                })
            return results
        except Exception as _ez_diag_err:
            _ez_diag_warn('_detect_faces_on_rgb_frame:insightface', _ez_diag_err)

    # OpenCV Haar cascade fallback (works cleanly when InsightFace models are absent)
    try:
        import cv2  # type: ignore
        cascade_path = getattr(cv2.data, 'haarcascades', '') + 'haarcascade_frontalface_default.xml'
        if cascade_path and Path(cascade_path).is_file():
            clf = cv2.CascadeClassifier(cascade_path)
            gray = cv2.cvtColor(rgb_u8, cv2.COLOR_RGB2GRAY)
            rects = clf.detectMultiScale(gray, scaleFactor=1.12, minNeighbors=5, minSize=(42, 42))
            for (x, y, w, h) in (rects if rects is not None else []):
                bbox = [float(x), float(y), float(x + w), float(y + h)]
                metrics = _score_face_candidate_on_rgb(rgb_u8, bbox, kps=None, det_score=0.78)
                results.append({
                    'bbox': bbox,
                    'det_score': 0.78,
                    'embedding': [],
                    **metrics,
                })
    except Exception:
        pass
    return results


def _cosine_similarity_vecs(vec_a: List[float], vec_b: List[float]) -> float:
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    try:
        import numpy as np
        a = np.asarray(vec_a, dtype=np.float32)
        b = np.asarray(vec_b, dtype=np.float32)
        denom = float(np.linalg.norm(a) * np.linalg.norm(b))
        if denom <= 1e-6:
            return 0.0
        return float(np.dot(a, b) / denom)
    except Exception:
        try:
            dot = sum(float(x) * float(y) for x, y in zip(vec_a, vec_b))
            na = math.sqrt(sum(float(x) * float(x) for x in vec_a))
            nb = math.sqrt(sum(float(y) * float(y) for y in vec_b))
            denom = na * nb
            return float(dot / denom) if denom > 1e-6 else 0.0
        except Exception:
            return 0.0


def _compute_image_face_embedding(image_path: str, face_analyzer=None) -> List[float]:
    if not image_path or not Path(image_path).is_file():
        return []
    try:
        import numpy as np
        from PIL import Image
        rgb = np.asarray(Image.open(image_path).convert('RGB'), dtype=np.uint8)
        faces = _detect_faces_on_rgb_frame(rgb, face_analyzer=face_analyzer)
        if not faces:
            return []
        faces.sort(key=lambda d: float(d.get('quality_score', 0.0)), reverse=True)
        return list(faces[0].get('embedding') or [])
    except Exception:
        return []


def _to_rgb_uint8_frame(frame_arr):
    import numpy as np
    f = frame_arr
    if hasattr(f, 'detach'):
        f = f.detach().cpu().float().numpy()
    f = np.asarray(f)
    if f.ndim == 3 and f.shape[-1] >= 3:
        f = f[..., :3]
    if f.dtype != np.uint8:
        if f.size > 0 and float(f.max()) <= 1.5:
            f = np.clip(f * 255.0, 0, 255).astype(np.uint8)
        else:
            f = np.clip(f, 0, 255).astype(np.uint8)
    return f


def extract_character_frames_backward_from_tensor(
    frames_bhwc,
    out_dir: Path,
    project_id: str,
    scene_id: str,
    active_characters: Optional[List[str]] = None,
    existing_character_bank: Optional[Dict[str, Any]] = None,
    character_labels: Optional[Dict[str, str]] = None,
    seed_slot2_image_path: str = '',
    fps: float = 24.0,
    is_freemium: Optional[bool] = None,
    face_analyzer_override=None,
    min_quality_score: float = 0.42,
) -> Dict[str, Dict[str, Any]]:
    """
    Backward-scans decoded RGB video frames (`N-1` -> `0`) to capture the LATEST sharp,
    clear frontal/3-4 CharacterFrame for each active unpinned character.

    - Strictly distinct from `last_frame.png` (which is always `frames[-1]` for motion continuity).
    - Never overwrites a character's previous CharacterFrame if the scene has no clean visible face
      (e.g., rear-view walkout, cutaway prop, pure landscape) or if the character is `pinned=True`.
    - Freemium runtime: tracks `char_1` automatically (max 1 character).
    - PRO runtime: tracks `char_1..N` with InsightFace 512-d cosine-similarity disambiguation.
    """
    try:
        from PIL import Image
    except Exception:
        return {}

    if frames_bhwc is None:
        return {}
    try:
        total_f = int(frames_bhwc.shape[0]) if hasattr(frames_bhwc, 'shape') and len(frames_bhwc.shape) >= 4 else len(frames_bhwc)
    except Exception:
        return {}
    if total_f <= 0:
        return {}

    free_flag = is_sequencer_freemium_runtime() if is_freemium is None else bool(is_freemium)
    bank = existing_character_bank if isinstance(existing_character_bank, dict) else {}
    lbl_map = character_labels if isinstance(character_labels, dict) else {}
    clean_sid = re.sub(r'[^a-zA-Z0-9_-]+', '_', str(scene_id or 'scene_01')).strip('_-') or 'scene_01'

    targets = [normalize_character_id(c) for c in (active_characters or []) if str(c or '').strip()]
    if not targets:
        return {}
    if free_flag:
        targets = ['char_1'] if 'char_1' in targets else targets[:1]
        if targets and targets[0] != 'char_1':
            targets = ['char_1']

    # Skip characters explicitly locked/pinned in PRO Character Bank
    unpinned_targets: List[str] = []
    for cid in targets:
        prev_entry = bank.get(cid) if isinstance(bank.get(cid), dict) else None
        if prev_entry and bool(prev_entry.get('pinned', False)) and not free_flag:
            continue
        if cid not in unpinned_targets:
            unpinned_targets.append(cid)
    if not unpinned_targets:
        return {}

    # Seed reference embeddings for PRO identity disambiguation (prevents char_1/char_2 swaps!)
    known_embeds: Dict[str, List[float]] = {}
    for cid, entry in bank.items():
        if isinstance(entry, dict) and isinstance(entry.get('embedding_vec'), list) and len(entry['embedding_vec']) >= 32:
            known_embeds[normalize_character_id(cid)] = entry['embedding_vec']
    if 'char_1' not in known_embeds and seed_slot2_image_path and Path(seed_slot2_image_path).is_file():
        s2_emb = _compute_image_face_embedding(seed_slot2_image_path, face_analyzer=face_analyzer_override)
        if s2_emb:
            known_embeds['char_1'] = s2_emb

    # Build backward scan schedule: dense near the tail, adaptive stride across full clip
    stride = max(1, total_f // 28)
    scan_indices: List[int] = list(range(total_f - 1, -1, -stride))
    if 0 not in scan_indices:
        scan_indices.append(0)

    best_per_char: Dict[str, Dict[str, Any]] = {}
    remaining = set(unpinned_targets)

    def _assign_faces_for_frame(f_idx: int, rgb_u8) -> None:
        faces = _detect_faces_on_rgb_frame(rgb_u8, face_analyzer=face_analyzer_override)
        valid_faces = [
            f for f in faces
            if float(f.get('quality_score', 0.0)) >= float(min_quality_score)
            and float(f.get('frontal_score', 0.0)) >= 0.40
        ]
        if not valid_faces:
            return

        # 1. PRO InsightFace cosine-similarity matching for characters with known embeddings
        used_face_idxs = set()
        if not free_flag:
            match_pairs: List[Tuple[float, str, int]] = []
            for cid in list(remaining):
                ref_emb = known_embeds.get(cid)
                if not ref_emb:
                    continue
                for fi, fobj in enumerate(valid_faces):
                    f_emb = fobj.get('embedding') or []
                    if not f_emb:
                        continue
                    sim = _cosine_similarity_vecs(ref_emb, f_emb)
                    if sim >= 0.36:
                        match_pairs.append((sim, cid, fi))
            match_pairs.sort(key=lambda t: t[0], reverse=True)
            matched_cids = set()
            for sim, cid, fi in match_pairs:
                if cid in matched_cids or fi in used_face_idxs:
                    continue
                fobj = valid_faces[fi]
                cand_score = float(fobj.get('quality_score', 0.0))
                prev_b = best_per_char.get(cid)
                # Prefer latest passing frame (keep earlier frame only if current is significantly sharper within local window)
                if prev_b is None or (abs(int(prev_b['frame_index']) - f_idx) <= stride and cand_score > float(prev_b['quality_score'])):
                    best_per_char[cid] = {
                        'frame_index': int(f_idx),
                        'rgb': rgb_u8,
                        'quality_score': cand_score,
                        'frontal_score': float(fobj.get('frontal_score', 0.0)),
                        'sharpness_score': float(fobj.get('sharpness_score', 0.0)),
                        'similarity': round(float(sim), 4),
                        'embedding_vec': list(fobj.get('embedding') or ref_emb),
                    }
                used_face_idxs.add(fi)
                matched_cids.add(cid)

        # 2. Unmatched characters without known embeddings (or Freemium char_1 auto)
        unmatched_faces = [
            (fi, fobj) for fi, fobj in enumerate(valid_faces)
            if fi not in used_face_idxs
        ]
        # Sort left-to-right when multiple unseen characters exist in same frame, else by quality_score
        if len(unmatched_faces) >= 2 and len(remaining) >= 2:
            unmatched_faces.sort(key=lambda p: float(p[1].get('center_x', 0.5)))
        else:
            unmatched_faces.sort(key=lambda p: float(p[1].get('quality_score', 0.0)), reverse=True)

        for cid in sorted(list(remaining)):
            if cid in best_per_char and abs(int(best_per_char[cid]['frame_index']) - f_idx) > stride:
                continue
            if (not free_flag) and (cid in known_embeds) and len(unmatched_faces) > 0:
                # Character already has a known embedding and none of the faces matched >= 0.36 -> do not assign wrong person!
                has_any_emb = any(bool(fobj.get('embedding')) for _, fobj in unmatched_faces)
                if has_any_emb:
                    continue
            if not unmatched_faces:
                break
            fi, fobj = unmatched_faces.pop(0)
            cand_score = float(fobj.get('quality_score', 0.0))
            prev_b = best_per_char.get(cid)
            if prev_b is None or (abs(int(prev_b['frame_index']) - f_idx) <= stride and cand_score > float(prev_b['quality_score'])):
                best_per_char[cid] = {
                    'frame_index': int(f_idx),
                    'rgb': rgb_u8,
                    'quality_score': cand_score,
                    'frontal_score': float(fobj.get('frontal_score', 0.0)),
                    'sharpness_score': float(fobj.get('sharpness_score', 0.0)),
                    'similarity': 1.0,
                    'embedding_vec': list(fobj.get('embedding') or []),
                }
                if fobj.get('embedding') and cid not in known_embeds:
                    known_embeds[cid] = list(fobj['embedding'])

    # Primary backward pass
    for f_idx in scan_indices:
        rgb_u8 = _to_rgb_uint8_frame(frames_bhwc[f_idx])
        _assign_faces_for_frame(f_idx, rgb_u8)
        # Lock in characters that found a strong recent frame so we keep the LATEST good frame!
        for cid in list(remaining):
            b = best_per_char.get(cid)
            if b is not None and float(b['quality_score']) >= 0.56:
                # Quick local refinement +/- stride//2 around this latest passing frame
                refine_lo = max(0, int(b['frame_index']) - max(1, stride // 2))
                refine_hi = min(total_f - 1, int(b['frame_index']) + max(1, stride // 2))
                for rf_i in range(refine_hi, refine_lo - 1, -max(1, stride // 4)):
                    if rf_i == int(b['frame_index']):
                        continue
                    _assign_faces_for_frame(rf_i, _to_rgb_uint8_frame(frames_bhwc[rf_i]))
                remaining.discard(cid)
        if not remaining:
            break

    if not best_per_char:
        return {}

    out_dir.mkdir(parents=True, exist_ok=True)
    saved_map: Dict[str, Dict[str, Any]] = {}
    eff_fps = max(1.0, float(fps or 24.0))
    for cid, info in best_per_char.items():
        sc_png = out_dir / f'{clean_sid}_{cid}_char_frame.png'
        try:
            Image.fromarray(info['rgb']).save(str(sc_png))
        except Exception:
            continue
        f_idx = int(info['frame_index'])
        saved_map[cid] = {
            'char_id': cid,
            'display_label': str(lbl_map.get(cid) or f"Character {cid.split('_')[-1]}"),
            'frame_path': str(sc_png),
            'source_scene_id': clean_sid,
            'frame_index': f_idx,
            'total_frames': total_f,
            'timestamp_sec': round(float(f_idx) / eff_fps, 2),
            'quality_score': round(float(info['quality_score']), 4),
            'frontal_score': round(float(info['frontal_score']), 4),
            'sharpness_score': round(float(info['sharpness_score']), 4),
            'embedding_vec': list(info.get('embedding_vec') or []) if not free_flag else [],
            'pinned': False,
            'updated_at': datetime.now().isoformat(timespec='seconds'),
        }
    return saved_map


def extract_character_frames_backward_from_video(
    video_path: str,
    out_dir: Path,
    project_id: str,
    scene_id: str,
    active_characters: Optional[List[str]] = None,
    existing_character_bank: Optional[Dict[str, Any]] = None,
    character_labels: Optional[Dict[str, str]] = None,
    seed_slot2_image_path: str = '',
    is_freemium: Optional[bool] = None,
    max_sampled_frames: int = 24,
) -> Dict[str, Dict[str, Any]]:
    """
    Fallback video-file backward CharacterFrame extractor used when a checkpoint is recorded
    without an in-memory decoded tensor (e.g., via HTTP API). Samples frames sparsely via OpenCV/PyAV/FFmpeg.
    """
    if not video_path or not Path(video_path).is_file():
        return {}
    frames_list = []
    fps_val = 24.0
    # 1. Try OpenCV VideoCapture (fast random-access seek)
    try:
        import cv2  # type: ignore
        cap = cv2.VideoCapture(str(video_path))
        if cap.isOpened():
            total_n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
            fps_c = float(cap.get(cv2.CAP_PROP_FPS) or 24.0)
            if fps_c > 1.0:
                fps_val = fps_c
            if total_n > 0:
                step = max(1, total_n // max(6, int(max_sampled_frames)))
                idxs = list(range(0, total_n, step))
                if (total_n - 1) not in idxs:
                    idxs.append(total_n - 1)
                for idx_v in idxs:
                    cap.set(cv2.CAP_PROP_POS_FRAMES, idx_v)
                    ok, bgr = cap.read()
                    if ok and bgr is not None:
                        frames_list.append(bgr[..., ::-1].copy())
            cap.release()
    except Exception:
        frames_list = []

    if not frames_list:
        return {}

    import numpy as np
    arr = np.stack(frames_list, axis=0)
    return extract_character_frames_backward_from_tensor(
        frames_bhwc=arr,
        out_dir=out_dir,
        project_id=project_id,
        scene_id=scene_id,
        active_characters=active_characters,
        existing_character_bank=existing_character_bank,
        character_labels=character_labels,
        seed_slot2_image_path=seed_slot2_image_path,
        fps=fps_val,
        is_freemium=is_freemium,
    )


def _sanitize_character_bank_for_client(bank: Dict[str, Any], is_freemium: bool) -> Dict[str, Any]:
    """Returns client-safe Character Bank JSON (omits raw 512-d float vectors to keep UI payload tiny)."""
    out: Dict[str, Any] = {}
    if not isinstance(bank, dict):
        return out
    for raw_cid, entry in bank.items():
        if not isinstance(entry, dict):
            continue
        cid = normalize_character_id(raw_cid)
        if is_freemium and cid != 'char_1':
            continue
        out[cid] = {
            'char_id': cid,
            'display_label': str(entry.get('display_label') or f"Character {cid.split('_')[-1]}"),
            'appearance_note': str(entry.get('appearance_note') or ''),
            'hair_lock': str(entry.get('hair_lock') or ''),
            'outfit_lock': str(entry.get('outfit_lock') or ''),
            'art_style_lock': str(entry.get('art_style_lock') or ''),
            'framing_type': str(entry.get('framing_type') or ''),
            'is_closeup': bool(entry.get('is_closeup', False)),
            'vlm_caption_source': str(entry.get('vlm_caption_source') or ''),
            'sheet_views': dict(entry.get('sheet_views')) if isinstance(entry.get('sheet_views'), dict) else {},
            'lora_dataset_dir': str(entry.get('lora_dataset_dir') or ''),
            'refpack_file': str(entry.get('refpack_file') or ''),
            'frame_path': str(entry.get('frame_path') or ''),
            'staged_input_name': str(entry.get('staged_input_name') or ''),
            'source_scene_id': str(entry.get('source_scene_id') or ''),
            'timestamp_sec': float(entry.get('timestamp_sec') or 0.0),
            'quality_score': float(entry.get('quality_score') or 0.0),
            'pinned': bool(entry.get('pinned', False)) if not is_freemium else False,
            'has_embedding': bool(entry.get('embedding_vec')),
            'updated_at': str(entry.get('updated_at') or ''),
        }
    return out


def get_project_character_bank(
    project_id: str,
    base_dir: str = '',
    is_freemium: Optional[bool] = None,
) -> Dict[str, Any]:
    free_flag = is_sequencer_freemium_runtime() if is_freemium is None else bool(is_freemium)
    _, manifest = load_or_init_project_manifest(project_id, base_dir=base_dir)
    raw_bank = manifest.get('character_bank') if isinstance(manifest.get('character_bank'), dict) else {}
    return {
        'status': 'ok',
        'project_id': manifest['project_id'],
        'is_freemium': bool(free_flag),
        'max_characters': FREEMIUM_MAX_CHARACTER_BANK if free_flag else 16,
        'character_bank': _sanitize_character_bank_for_client(raw_bank, is_freemium=free_flag),
    }


def set_character_bank_pin(
    project_id: str,
    char_id: str,
    pinned: bool,
    base_dir: str = '',
    is_freemium: Optional[bool] = None,
) -> Dict[str, Any]:
    free_flag = is_sequencer_freemium_runtime() if is_freemium is None else bool(is_freemium)
    if free_flag:
        return {
            'status': 'pro_required',
            'pro_required': True,
            'is_freemium': True,
            'message': 'CharacterFrame Lock/Pin & Multi-Character Bank are PRO features. Freemium runs automatic Hero CharacterFrame for Character 1.',
        }
    proj_dir, manifest = load_or_init_project_manifest(project_id, base_dir=base_dir)
    bank = manifest.get('character_bank') if isinstance(manifest.get('character_bank'), dict) else {}
    cid = normalize_character_id(char_id)
    if cid not in bank or not isinstance(bank[cid], dict):
        return {'status': 'error', 'message': f'Character {cid} not found in project character bank.'}
    bank[cid]['pinned'] = bool(pinned)
    bank[cid]['updated_at'] = datetime.now().isoformat(timespec='seconds')
    manifest['character_bank'] = bank
    manifest['updated_at'] = datetime.now().isoformat(timespec='seconds')
    (proj_dir / 'manifest.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding='utf-8')
    return {
        'status': 'ok',
        'project_id': manifest['project_id'],
        'char_id': cid,
        'pinned': bool(pinned),
        'character_bank': _sanitize_character_bank_for_client(bank, is_freemium=False),
    }


def set_character_bank_custom_frame(
    project_id: str,
    char_id: str,
    image_name_or_path: str = '',
    display_label: str = '',
    appearance_note: str = '',
    refpack_file: str = '',
    action: str = 'set',
    base_dir: str = '',
    input_base_dir: str = '',
    is_freemium: Optional[bool] = None,
) -> Dict[str, Any]:
    """
    Character Bank frame & entry management:
    - action='set': resolves image in ComfyUI input or project output, copies to project dir,
      stages into `ez_sequencer/{pid}_{cid}_manual_pin_{rev}_char_frame.png`, computes InsightFace embedding, and pins it.
      Invalidates cached `refpack_file` so stale face RefPacks are never reused after a photo swap.
    - action='reset': unpins so the next rendered scene refreshes the CharacterFrame automatically.
    - action='add' / 'update_meta': creates or updates a character's display_label, appearance_note & refpack_file without requiring an image.
    - action='delete' / 'clear': removes the character entry from manifest.json and deletes its saved/staged CharacterFrame files.
    """
    free_flag = is_sequencer_freemium_runtime() if is_freemium is None else bool(is_freemium)
    cid = normalize_character_id(char_id)
    act = str(action or 'set').strip().lower()
    if free_flag and not (act in ('delete', 'clear') and cid == 'char_1'):
        return {
            'status': 'pro_required',
            'pro_required': True,
            'is_freemium': True,
            'message': 'Manual CharacterFrame override & multi-character management are PRO features.',
        }
    proj_dir, manifest = load_or_init_project_manifest(project_id, base_dir=base_dir)
    bank = manifest.get('character_bank') if isinstance(manifest.get('character_bank'), dict) else {}

    if act in ('delete', 'clear'):
        bank.pop(cid, None)
        # Clean up stored project CharacterFrame and any staged ComfyUI input copies for (project, cid)
        try:
            cf_file = proj_dir / f'{cid}_char_frame.png'
            if cf_file.is_file():
                cf_file.unlink()
        except Exception:
            pass
        try:
            clean_pid = sanitize_project_id(project_id)
            stage_dir = _resolve_comfy_input_dir(input_base_dir) / 'ez_sequencer'
            if stage_dir.is_dir():
                prefix = f'{clean_pid}_{cid}_'
                for old_f in list(stage_dir.glob(f'{prefix}*char_frame.png')):
                    try:
                        if old_f.is_file():
                            old_f.unlink()
                    except Exception:
                        pass
                legacy_f = stage_dir / f'{clean_pid}_{cid}_char_frame.png'
                if legacy_f.is_file():
                    legacy_f.unlink()
        except Exception:
            pass
        manifest['character_bank'] = bank
        manifest['updated_at'] = datetime.now().isoformat(timespec='seconds')
        (proj_dir / 'manifest.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding='utf-8')
        return {
            'status': 'ok',
            'project_id': manifest['project_id'],
            'char_id': cid,
            'deleted': True,
            'character_bank': _sanitize_character_bank_for_client(bank, is_freemium=free_flag),
        }

    if act == 'reset':
        if cid in bank and isinstance(bank[cid], dict):
            bank[cid]['pinned'] = False
            bank[cid]['updated_at'] = datetime.now().isoformat(timespec='seconds')
        manifest['character_bank'] = bank
        manifest['updated_at'] = datetime.now().isoformat(timespec='seconds')
        (proj_dir / 'manifest.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding='utf-8')
        return {
            'status': 'ok',
            'project_id': manifest['project_id'],
            'char_id': cid,
            'character_bank': _sanitize_character_bank_for_client(bank, is_freemium=False),
        }

    if act in ('add', 'update_meta'):
        prev = bank.get(cid) if isinstance(bank.get(cid), dict) else {}
        clean_lbl = str(display_label or prev.get('display_label') or f"Character {cid.split('_')[-1]}").strip()[:80]
        clean_note = str(appearance_note if act == 'update_meta' else (appearance_note or prev.get('appearance_note') or '')).strip()[:640]
        clean_rp = str(refpack_file if refpack_file else prev.get('refpack_file') or '').strip()[:260]
        bank[cid] = {
            **prev,
            'char_id': cid,
            'display_label': clean_lbl or f"Character {cid.split('_')[-1]}",
            'appearance_note': clean_note,
            'refpack_file': clean_rp,
            'frame_path': str(prev.get('frame_path') or ''),
            'staged_input_name': str(prev.get('staged_input_name') or ''),
            'source_scene_id': str(prev.get('source_scene_id') or ''),
            'timestamp_sec': float(prev.get('timestamp_sec') or 0.0),
            'quality_score': float(prev.get('quality_score') or 0.0),
            'embedding_vec': list(prev.get('embedding_vec') or []),
            'pinned': bool(prev.get('pinned', False)),
            'updated_at': datetime.now().isoformat(timespec='seconds'),
        }
        manifest['character_bank'] = bank
        manifest['updated_at'] = datetime.now().isoformat(timespec='seconds')
        (proj_dir / 'manifest.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding='utf-8')
        return {
            'status': 'ok',
            'project_id': manifest['project_id'],
            'char_id': cid,
            'character_bank': _sanitize_character_bank_for_client(bank, is_freemium=False),
        }

    raw_img = str(image_name_or_path or '').strip()
    if not raw_img:
        return {'status': 'error', 'message': 'image_name_or_path is required.'}
    raw_norm = raw_img.replace('\\', '/')
    cand_paths: List[Path] = []
    p_raw = Path(raw_img)
    if p_raw.is_absolute():
        cand_paths.append(p_raw)
    else:
        rel_parts = [seg for seg in raw_norm.split('/') if seg and seg != '.']
        in_root = _resolve_comfy_input_dir(input_base_dir)
        out_root = _resolve_comfy_output_dir(base_dir)
        if rel_parts:
            cand_paths.append(in_root.joinpath(*rel_parts))
            cand_paths.append(proj_dir.joinpath(*rel_parts))
            cand_paths.append(out_root.joinpath(*rel_parts))
        else:
            cand_paths.append(in_root / raw_img)

    safe_src = ''
    for cand_p in cand_paths:
        safe_src = _validate_confined_media_path(str(cand_p), base_dir=base_dir, input_base_dir=input_base_dir)
        if safe_src and Path(safe_src).is_file():
            break
    if not safe_src or not Path(safe_src).is_file():
        return {'status': 'error', 'message': f'Image not found or outside allowed ComfyUI folders: {raw_img}'}

    dst_cf = proj_dir / f'{cid}_char_frame.png'
    tmp_cf = proj_dir / f'{cid}_char_frame.{uuid.uuid4().hex[:8]}.tmp.png'
    try:
        saved_tmp = False
        try:
            from PIL import Image
            with Image.open(safe_src) as _src_im:
                rgb_im = _src_im.convert('RGB')
                rgb_im.save(str(tmp_cf), format='PNG')
            saved_tmp = tmp_cf.is_file()
        except Exception:
            saved_tmp = False
        if not saved_tmp:
            shutil.copy2(safe_src, str(tmp_cf))
        try:
            os.replace(str(tmp_cf), str(dst_cf))
        except OSError:
            # Windows file handle lock fallback: promote to uniquely named project frame file.
            alt_cf = proj_dir / f'{cid}_char_frame_{uuid.uuid4().hex[:6]}.png'
            os.replace(str(tmp_cf), str(alt_cf))
            dst_cf = alt_cf
    finally:
        if tmp_cf.is_file():
            try:
                tmp_cf.unlink()
            except Exception:
                pass

    staged_cf = stage_character_frame_to_comfy_input(dst_cf, project_id, cid, input_base_dir=input_base_dir, scene_id='manual_pin')
    try:
        emb_vec = _compute_image_face_embedding(str(dst_cf))
    except Exception as _emb_exc:
        _ez_diag_warn('set_character_bank_custom_frame:face_embedding', _emb_exc)
        emb_vec = []
    prev = bank.get(cid) if isinstance(bank.get(cid), dict) else {}
    bank[cid] = {
        **prev,
        'char_id': cid,
        'display_label': str(display_label or prev.get('display_label') or f"Character {cid.split('_')[-1]}").strip()[:80],
        'appearance_note': str(appearance_note or prev.get('appearance_note') or '').strip()[:640],
        'refpack_file': '',  # Invalidate cached RefPack whenever the reference photo changes
        'frame_path': str(dst_cf),
        'staged_input_name': staged_cf,
        'source_scene_id': 'manual_pin',
        'timestamp_sec': 0.0,
        'quality_score': 1.0,
        'embedding_vec': emb_vec,
        'pinned': True,
        'updated_at': datetime.now().isoformat(timespec='seconds'),
    }
    manifest['character_bank'] = bank
    manifest['updated_at'] = datetime.now().isoformat(timespec='seconds')
    (proj_dir / 'manifest.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding='utf-8')
    return {
        'status': 'ok',
        'project_id': manifest['project_id'],
        'char_id': cid,
        'character_bank': _sanitize_character_bank_for_client(bank, is_freemium=False),
    }


_INPUT_IMAGE_META_CACHE: Dict[str, Tuple[int, int, int, int]] = {}
_ALLOWED_INPUT_IMAGE_EXTS = {'.png', '.jpg', '.jpeg', '.webp', '.bmp', '.gif'}


def list_comfy_input_images_metadata(
    input_base_dir: str = '',
    query: str = '',
    limit: int = 400,
) -> Dict[str, Any]:
    """
    Scan ComfyUI's input directory and return image entries with header-only width/height
    dimensions (mtime-cached so repeated picker opens complete in a few milliseconds).
    Strictly confined to ComfyUI's input directory root.
    """
    root = _resolve_comfy_input_dir(input_base_dir)
    if not root.is_dir():
        return {'status': 'ok', 'images': [], 'total': 0}
    try:
        root_res = root.resolve()
    except Exception:
        root_res = root
    q_low = str(query or '').strip().lower()
    cap = max(1, min(1000, int(limit or 400)))
    try:
        from PIL import Image as _PilImg
    except Exception:
        _PilImg = None

    items: List[Dict[str, Any]] = []
    for dirpath, dirnames, filenames in os.walk(str(root_res)):
        dirnames[:] = [d for d in dirnames if not d.startswith('.') and d != '__pycache__']
        for fn in filenames:
            ext = os.path.splitext(fn)[1].lower()
            if ext not in _ALLOWED_INPUT_IMAGE_EXTS:
                continue
            full_p = Path(dirpath) / fn
            try:
                res_p = full_p.resolve()
                rel_p = res_p.relative_to(root_res)
            except Exception:
                continue
            rel_posix = rel_p.as_posix()
            if q_low and q_low not in rel_posix.lower():
                continue
            try:
                st_info = res_p.stat()
            except Exception:
                continue
            mtime_ns = int(st_info.st_mtime_ns)
            size_b = int(st_info.st_size)
            cache_k = str(res_p)
            cached = _INPUT_IMAGE_META_CACHE.get(cache_k)
            if cached and cached[0] == mtime_ns and cached[1] == size_b:
                w, h = cached[2], cached[3]
            else:
                w, h = 0, 0
                if _PilImg is not None:
                    try:
                        with _PilImg.open(str(res_p)) as im:
                            w, h = int(im.size[0]), int(im.size[1])
                    except Exception:
                        w, h = 0, 0
                if len(_INPUT_IMAGE_META_CACHE) >= 4000:
                    _INPUT_IMAGE_META_CACHE.clear()
                _INPUT_IMAGE_META_CACHE[cache_k] = (mtime_ns, size_b, w, h)
            sub_dir = rel_p.parent.as_posix()
            if sub_dir == '.':
                sub_dir = ''
            items.append({
                'name': rel_posix,
                'filename': fn,
                'subfolder': sub_dir,
                'width': w,
                'height': h,
                'mtime': round(float(st_info.st_mtime), 2),
                'size_bytes': size_b,
            })

    items.sort(key=lambda x: (-float(x.get('mtime') or 0.0), str(x.get('name') or '').lower()))
    total_cnt = len(items)
    return {'status': 'ok', 'images': items[:cap], 'total': total_cnt}


def record_scene_checkpoint(
    project_id: str,
    scene_id: str,
    scene_index: int = 1,
    prompt: str = '',
    video_path: str = '',
    image_path: str = '',
    last_frame_path: str = '',
    refpack_file: str = '',
    continuity_mode: str = '',
    duration_sec: float = 0.0,
    seed: int = 0,
    base_dir: str = '',
    input_base_dir: str = '',
    character_frames: Optional[Dict[str, Dict[str, Any]]] = None,
    active_characters: Optional[List[str]] = None,
    seed_slot2_image_path: str = '',
    is_freemium: Optional[bool] = None,
) -> Dict:
    """
    Records a completed scene checkpoint into `manifest.json`, copies the clip into the
    project directory (`scene_XX.mp4`), ensures `scene_XX_last_frame.png` exists (for motion
    continuity), stages it into ComfyUI's `input/ez_sequencer/`, and updates the separate
    per-character `CharacterFrame` bank (respecting PRO pinned locks & Freemium 1-char cap).
    """
    free_flag = is_sequencer_freemium_runtime() if is_freemium is None else bool(is_freemium)
    proj_dir, manifest = load_or_init_project_manifest(project_id, base_dir=base_dir)
    clean_sid = re.sub(r'[^a-zA-Z0-9_-]+', '_', str(scene_id or f'scene_{scene_index:02d}')).strip('_-') or f'scene_{scene_index:02d}'

    stored_video = _validate_confined_media_path(video_path, base_dir=base_dir, input_base_dir=input_base_dir)
    if stored_video and Path(stored_video).is_file():
        src_v = Path(stored_video)
        dst_v = proj_dir / f'{clean_sid}{src_v.suffix or ".mp4"}'
        if src_v.resolve() != dst_v.resolve():
            shutil.copy2(str(src_v), str(dst_v))
        stored_video = str(dst_v)

    stored_image = _validate_confined_media_path(image_path, base_dir=base_dir, input_base_dir=input_base_dir)
    if stored_image and Path(stored_image).is_file():
        src_i = Path(stored_image)
        dst_i = proj_dir / f'{clean_sid}_keyframe{src_i.suffix or ".png"}'
        if src_i.resolve() != dst_i.resolve():
            shutil.copy2(str(src_i), str(dst_i))
        stored_image = str(dst_i)

    stored_last = _validate_confined_media_path(last_frame_path, base_dir=base_dir, input_base_dir=input_base_dir)
    dst_last = proj_dir / f'{clean_sid}_last_frame.png'
    if stored_last and Path(stored_last).is_file():
        if Path(stored_last).resolve() != dst_last.resolve():
            shutil.copy2(stored_last, str(dst_last))
        stored_last = str(dst_last)
    elif stored_video and Path(stored_video).is_file():
        extracted = extract_last_frame_from_video_ffmpeg(stored_video, dst_last)
        if extracted:
            stored_last = extracted
    elif stored_image and Path(stored_image).is_file():
        shutil.copy2(stored_image, str(dst_last))
        stored_last = str(dst_last)

    staged_input = ''
    if stored_last and Path(stored_last).is_file():
        staged_input = stage_frame_to_comfy_input(Path(stored_last), project_id, clean_sid, input_base_dir=input_base_dir)

    # Resolve active characters for this scene & update persistent Character Bank (strictly separate from last_frame!)
    tag_info = extract_character_tags_from_prompt(prompt, is_freemium=free_flag)
    eff_active_chars = (
        [normalize_character_id(c) for c in active_characters if str(c or '').strip()]
        if isinstance(active_characters, list) and active_characters
        else list(tag_info['active_characters'])
    )
    if free_flag:
        eff_active_chars = ['char_1'] if eff_active_chars else []

    bank = manifest.get('character_bank') if isinstance(manifest.get('character_bank'), dict) else {}
    incoming_cf = character_frames
    if incoming_cf is None and stored_video and Path(stored_video).is_file() and eff_active_chars:
        incoming_cf = extract_character_frames_backward_from_video(
            video_path=stored_video,
            out_dir=proj_dir,
            project_id=project_id,
            scene_id=clean_sid,
            active_characters=eff_active_chars,
            existing_character_bank=bank,
            character_labels=tag_info.get('character_labels'),
            seed_slot2_image_path=seed_slot2_image_path,
            is_freemium=free_flag,
        )

    scene_char_frames_summary: Dict[str, Dict[str, Any]] = {}
    if isinstance(incoming_cf, dict):
        for raw_cid, cf_obj in incoming_cf.items():
            if not isinstance(cf_obj, dict):
                continue
            cid = normalize_character_id(raw_cid)
            if free_flag and cid != 'char_1':
                continue
            prev_bank_entry = bank.get(cid) if isinstance(bank.get(cid), dict) else None
            if prev_bank_entry and bool(prev_bank_entry.get('pinned', False)) and not free_flag:
                continue
            raw_cf_path = str(cf_obj.get('frame_path') or '').strip()
            safe_cf = _validate_confined_media_path(raw_cf_path, base_dir=base_dir, input_base_dir=input_base_dir)
            if not safe_cf or not Path(safe_cf).is_file():
                continue
            dst_sc_cf = proj_dir / f'{clean_sid}_{cid}_char_frame.png'
            dst_latest_cf = proj_dir / f'{cid}_char_frame.png'
            if Path(safe_cf).resolve() != dst_sc_cf.resolve():
                shutil.copy2(safe_cf, str(dst_sc_cf))
            shutil.copy2(str(dst_sc_cf), str(dst_latest_cf))
            staged_cf = stage_character_frame_to_comfy_input(dst_latest_cf, project_id, cid, input_base_dir=input_base_dir, scene_id=clean_sid)
            prev_lbl = (prev_bank_entry or {}).get('display_label')
            prev_note = str((prev_bank_entry or {}).get('appearance_note') or '').strip()
            prev_rp = str((prev_bank_entry or {}).get('refpack_file') or '').strip()
            lbl = str(prev_lbl or cf_obj.get('display_label') or tag_info.get('character_labels', {}).get(cid) or f"Character {cid.split('_')[-1]}")
            emb_vec = list(cf_obj.get('embedding_vec') or (prev_bank_entry or {}).get('embedding_vec') or []) if not free_flag else []
            bank[cid] = {
                'char_id': cid,
                'display_label': lbl,
                'appearance_note': prev_note,
                'refpack_file': prev_rp,
                'frame_path': str(dst_latest_cf),
                'scene_frame_path': str(dst_sc_cf),
                'staged_input_name': staged_cf,
                'source_scene_id': clean_sid,
                'timestamp_sec': float(cf_obj.get('timestamp_sec') or 0.0),
                'quality_score': float(cf_obj.get('quality_score') or 0.0),
                'embedding_vec': emb_vec,
                'pinned': False,
                'updated_at': datetime.now().isoformat(timespec='seconds'),
            }
            scene_char_frames_summary[cid] = {
                'char_id': cid,
                'frame_path': str(dst_sc_cf),
                'staged_input_name': staged_cf,
                'timestamp_sec': float(cf_obj.get('timestamp_sec') or 0.0),
                'quality_score': float(cf_obj.get('quality_score') or 0.0),
            }

    scenes = list(manifest.get('scenes') or [])
    entry = None
    for s in scenes:
        if isinstance(s, dict) and str(s.get('id')) == clean_sid:
            entry = s
            break
    if entry is None:
        entry = {'id': clean_sid, 'index': int(scene_index or len(scenes) + 1), 'enabled': True}
        scenes.append(entry)

    actual_video_dur = 0.0
    if stored_video and Path(stored_video).is_file():
        try:
            _pm = _probe_video_meta(stored_video)
            actual_video_dur = round(float(_pm.get('duration') or 0.0), 3)
        except Exception:
            actual_video_dur = 0.0

    entry.update({
        'index': int(scene_index or entry.get('index') or 1),
        'prompt': str(prompt or entry.get('prompt') or ''),
        'video_path': stored_video,
        'image_path': stored_image,
        'last_frame_path': stored_last,
        'staged_input_name': staged_input,
        'active_characters': eff_active_chars,
        'primary_character_id': eff_active_chars[0] if eff_active_chars else '',
        'extracted_character_frames': scene_char_frames_summary or entry.get('extracted_character_frames') or {},
        'refpack_file': str(refpack_file or entry.get('refpack_file') or ''),
        'continuity_mode': str(continuity_mode or entry.get('continuity_mode') or ''),
        'duration_sec': float(duration_sec or entry.get('duration_sec') or 0.0),
        'actual_duration_sec': float(actual_video_dur if actual_video_dur > 0.1 else (duration_sec or entry.get('actual_duration_sec') or entry.get('duration_sec') or 0.0)),
        'seed': int(seed or entry.get('seed') or 0),
        'status': 'done',
        'completed_at': datetime.now().isoformat(timespec='seconds'),
    })
    scenes.sort(key=lambda x: int(x.get('index') or 0))
    manifest['scenes'] = scenes
    manifest['character_bank'] = bank
    manifest['updated_at'] = datetime.now().isoformat(timespec='seconds')
    (proj_dir / 'manifest.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding='utf-8')
    return {
        'status': 'ok',
        'project_id': manifest['project_id'],
        'scene': entry,
        'character_bank': _sanitize_character_bank_for_client(bank, is_freemium=free_flag),
        'is_freemium': bool(free_flag),
        'max_characters': FREEMIUM_MAX_CHARACTER_BANK if free_flag else 16,
        'manifest_path': str(proj_dir / 'manifest.json'),
    }


def _probe_video_meta(video_path: str, ffmpeg_bin: str = '') -> Dict:
    meta = {'duration': 0.0, 'width': 0, 'height': 0, 'fps': 24.0, 'has_audio': False}
    fp = _resolve_ffprobe_bin(ffmpeg_bin)
    if fp:
        try:
            cmd = [
                fp, '-v', 'error', '-print_format', 'json',
                '-show_streams', '-show_format', str(video_path),
            ]
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
            if res.returncode == 0 and res.stdout.strip():
                info = json.loads(res.stdout)
                fmt = info.get('format') or {}
                if fmt.get('duration'):
                    meta['duration'] = float(fmt['duration'])
                for st in (info.get('streams') or []):
                    ct = str(st.get('codec_type') or '')
                    if ct == 'video' and meta['width'] == 0:
                        meta['width'] = int(st.get('width') or 0)
                        meta['height'] = int(st.get('height') or 0)
                        r_fps = str(st.get('avg_frame_rate') or st.get('r_frame_rate') or '24/1')
                        if '/' in r_fps:
                            num, den = r_fps.split('/', 1)
                            if float(den) > 0:
                                meta['fps'] = round(float(num) / float(den), 3)
                        if meta['duration'] <= 0.0 and st.get('duration'):
                            meta['duration'] = float(st['duration'])
                    elif ct == 'audio':
                        meta['has_audio'] = True
                return meta
        except Exception as _ez_diag_err:
            _ez_diag_warn('_probe_video_meta:1479', _ez_diag_err)
    # Fallback via ffmpeg stderr probe if ffprobe is missing
    if ffmpeg_bin:
        try:
            res = subprocess.run([ffmpeg_bin, '-hide_banner', '-i', str(video_path)], capture_output=True, text=True, timeout=15)
            txt = res.stderr or ''
            m_dur = re.search(r'Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)', txt)
            if m_dur:
                meta['duration'] = int(m_dur.group(1)) * 3600 + int(m_dur.group(2)) * 60 + float(m_dur.group(3))
            m_wh = re.search(r'Video:.*?,\s*(\d{2,5})x(\d{2,5})', txt)
            if m_wh:
                meta['width'] = int(m_wh.group(1))
                meta['height'] = int(m_wh.group(2))
            if 'Audio:' in txt:
                meta['has_audio'] = True
        except Exception as _ez_diag_err:
            _ez_diag_warn('_probe_video_meta:1495', _ez_diag_err)
    return meta


_SEQUENCER_AUDIO_EXTS = ('.mp3', '.wav', '.flac', '.ogg', '.m4a')


def discover_available_audio_loops_for_sequencer(input_base_dir: str = '') -> List[str]:
    """
    Returns available local ambient/music loop files matching EZ [12]'s audio scanner
    (`Follow [12]`, `None`, plus discovered `.mp3/.wav/.flac/.ogg/.m4a` files).
    """
    items: List[str] = ['Follow [12]', 'None']
    seen = {'follow [12]', 'none'}
    raw_found: List[str] = []
    try:
        from .engine_ez_12_cinematrix_suno_music_studio import discover_local_audio_files
        raw_found.extend(discover_local_audio_files() or [])
    except Exception as _ez_diag_err:
        _ez_diag_warn('discover_available_audio_loops_for_sequencer:1514', _ez_diag_err)
    in_dir = _resolve_comfy_input_dir(input_base_dir)
    for cand_dir in (in_dir / 'audio', in_dir / 'suno_audio', in_dir / 'bgm', in_dir):
        if cand_dir.is_dir():
            try:
                for p in sorted(cand_dir.rglob('*')):
                    if p.is_file() and p.suffix.lower() in _SEQUENCER_AUDIO_EXTS:
                        try:
                            rel = str(p.relative_to(in_dir)).replace('\\', '/')
                        except Exception:
                            rel = p.name
                        raw_found.append(rel)
            except Exception as _ez_diag_err:
                _ez_diag_warn('discover_available_audio_loops_for_sequencer:1527', _ez_diag_err)
    for entry in raw_found:
        s = str(entry or '').strip()
        if not s or s.startswith('(') or s.lower().startswith('none'):
            continue
        if s.lower() not in seen:
            seen.add(s.lower())
            items.append(s)
    return items


def _resolve_active_suno_session_audio_path() -> Optional[Path]:
    """Returns an existing audio file from the active EZ [12] Suno session cache if available."""
    try:
        from .engine_ez_12_cinematrix_suno_music_studio import get_active_suno_session_packet
        pkt = get_active_suno_session_packet()
        if isinstance(pkt, dict) and pkt.get('active') and not pkt.get('suno_bgm_bypassed'):
            for k in ('source_audio_path', 'master_wav_path'):
                cand_str = str(pkt.get(k) or '').strip()
                if cand_str:
                    cand_p = Path(cand_str)
                    if cand_p.is_file() and cand_p.suffix.lower() in _SEQUENCER_AUDIO_EXTS:
                        return cand_p
    except Exception as _ez_diag_err:
        _ez_diag_warn('_resolve_active_suno_session_audio_path:1551', _ez_diag_err)
    return None


def _first_audio_in_dir(dir_path: Path) -> Optional[Path]:
    """Returns the first sorted supported audio file inside a directory, or None."""
    try:
        if dir_path.is_dir():
            for child in sorted(dir_path.iterdir(), key=lambda x: x.name.lower()):
                if child.is_file() and child.suffix.lower() in _SEQUENCER_AUDIO_EXTS:
                    return child
    except Exception as _ez_diag_err:
        _ez_diag_warn('_first_audio_in_dir:1563', _ez_diag_err)
    return None


def resolve_sequencer_bgm_audio_path(file_or_path: str, input_base_dir: str = '') -> Optional[Path]:
    """Safely resolves a local audio filename, folder, temp Suno master, or active EZ [12] session track."""
    raw = str(file_or_path or '').strip().strip('"').strip("'")
    low = raw.lower()
    if not raw or low in ('none', 'off', 'silent', 'mute', 'tyst', 'follow global'):
        return None
    if low in ('follow [12]', 'follow_12', 'suno_12', '__active_suno_12__'):
        return _resolve_active_suno_session_audio_path()
    direct = Path(raw)
    if direct.is_file() and direct.suffix.lower() in _SEQUENCER_AUDIO_EXTS:
        return direct
    if direct.is_dir():
        first_in = _first_audio_in_dir(direct)
        if first_in is not None:
            return first_in
    try:
        from .engine_ez_12_cinematrix_suno_music_studio import _resolve_local_audio_path, _resolve_local_audio_folder_path
        p12 = _resolve_local_audio_path(raw, '')
        if isinstance(p12, Path) and str(p12).strip() not in ('', '.') and p12.is_file() and p12.suffix.lower() in _SEQUENCER_AUDIO_EXTS:
            return p12
        if Path(raw).suffix.lower() not in _SEQUENCER_AUDIO_EXTS:
            f12 = _resolve_local_audio_folder_path(raw, '')
            if isinstance(f12, Path) and str(f12).strip() not in ('', '.') and f12.is_dir():
                first_f12 = _first_audio_in_dir(f12)
                if first_f12 is not None:
                    return first_f12
    except Exception as _ez_diag_err:
        _ez_diag_warn('resolve_sequencer_bgm_audio_path:1594', _ez_diag_err)
    in_dir = _resolve_comfy_input_dir(input_base_dir)
    clean_rel = raw.replace('\\', '/').lstrip('/')
    rel_variants: List[str] = [clean_rel]
    low_rel = clean_rel.lower()
    for pfx in ('@base/', '@input/', '@output/', '@models/', 'music/', 'audio/', 'suno_audio/', 'bgm/'):
        if low_rel.startswith(pfx):
            stripped_v = clean_rel[len(pfx):].lstrip('/')
            if stripped_v and stripped_v not in rel_variants:
                rel_variants.append(stripped_v)
    base_fname = Path(clean_rel).name
    if base_fname and base_fname not in rel_variants:
        rel_variants.append(base_fname)

    search_bases: List[Path] = [in_dir, in_dir / 'music', in_dir / 'audio', in_dir / 'suno_audio', in_dir / 'bgm', in_dir / 'suno_cache']
    try:
        import folder_paths as _fp
        m_dir = Path(_fp.models_dir)
        search_bases.extend([m_dir, m_dir / 'music'])
        b_path_str = getattr(_fp, 'base_path', '')
        if b_path_str:
            b_dir = Path(b_path_str)
            search_bases.extend([b_dir, b_dir / 'music', b_dir / 'audio'])
        for getter in ('get_temp_directory', 'get_output_directory'):
            fn = getattr(_fp, getter, None)
            if callable(fn):
                d_val = Path(fn())
                search_bases.extend([d_val, d_val / 'suno_cache', d_val / 'audio', d_val / 'music'])
    except Exception as _ez_diag_err:
        _ez_diag_warn('resolve_sequencer_bgm_audio_path:1623', _ez_diag_err)
    import tempfile as _tf
    tmp_root = Path(_tf.gettempdir())
    search_bases.extend([tmp_root, tmp_root / 'suno_cache'])
    seen_bases = set()
    dedup_bases: List[Path] = []
    for base in search_bases:
        b_key = str(base)
        if b_key in seen_bases:
            continue
        seen_bases.add(b_key)
        dedup_bases.append(base)
        if not base.exists():
            continue
        for rel_try in rel_variants:
            if not rel_try:
                continue
            cand = (base / rel_try).resolve()
            if cand.is_file() and cand.suffix.lower() in _SEQUENCER_AUDIO_EXTS:
                return cand
            if cand.is_dir():
                first_cand = _first_audio_in_dir(cand)
                if first_cand is not None:
                    return first_cand
    if base_fname and Path(base_fname).suffix.lower() in _SEQUENCER_AUDIO_EXTS:
        target_low = base_fname.lower()
        for base in dedup_bases:
            if not base.exists():
                continue
            # Avoid scanning huge generic system temp root recursively; scan ComfyUI media folders only
            if base == tmp_root:
                continue
            try:
                for hit in base.rglob('*'):
                    if hit.is_file() and hit.name.lower() == target_low:
                        return hit.resolve()
            except Exception:
                continue
    return None


def resolve_sequencer_node12_bgm(
    source_mode: str = '',
    custom_audio_path: str = '',
    local_audio_file: str = '',
    local_audio_folder: str = '',
    suno_song_url_or_id: str = '',
    input_base_dir: str = '',
    suno_api_base_url: str = '',
    suno_api_key: str = '',
    song_style_tags: str = '',
    lyrics_or_prompt: str = '',
    instrumental_only: bool = True,
    acestep_backend_mode: str = '',
    acestep_checkpoint: str = '',
    acestep_lora_name: str = '',
    acestep_lora_strength: float = 0.85,
    custom_duration_sec: float = 30.0,
) -> Dict[str, Any]:
    """
    Pre-resolves EZ [12] Suno/Local/Folder/API/ACE-Step BGM to a concrete on-disk audio file path
    BEFORE Scene 1 of a Master Stitch sequence starts, so bypassing [12] per scene can NEVER lose
    the track or double-mix Scene 1.
    """
    mode_low = str(source_mode or '').strip().lower()
    if mode_low.startswith('bypass'):
        return {'status': 'bypassed', 'audio_path': '', 'filename': '', 'source_kind': 'bypass'}

    cust = str(custom_audio_path or '').strip()
    loc_f = str(local_audio_file or '').strip()
    loc_d = str(local_audio_folder or '').strip()
    suno_u = str(suno_song_url_or_id or '').strip()

    def _is_valid_sel(v: str) -> bool:
        vl = v.strip().lower()
        if not vl or vl.startswith(('none', '(', 'off (', 'auto (', 'concatenate all clips', 'single clip')):
            return False
        return True

    # 1. Explicit custom audio path (file or directory)
    if _is_valid_sel(cust):
        p = resolve_sequencer_bgm_audio_path(cust, input_base_dir=input_base_dir)
        if p is not None:
            return {'status': 'ok', 'audio_path': str(p), 'filename': p.name, 'source_kind': 'custom_path'}

    # 2. Suno / YouTube / Media URL when selected or provided without explicit local file override
    is_yt_mode = ('youtube' in mode_low) or ('media url' in mode_low) or ('yt-dlp' in mode_low)
    prefer_suno_url = bool(suno_u) and (is_yt_mode or ('suno' in mode_low and 'local' not in mode_low) or not _is_valid_sel(loc_f))
    if prefer_suno_url:
        try:
            from .engine_ez_12_cinematrix_suno_music_studio import (
                _fetch_suno_song_by_url_or_id,
                _fetch_youtube_or_media_url_ez12,
                _is_youtube_or_media_url_ez12,
            )
            if is_yt_mode or _is_youtube_or_media_url_ez12(suno_u):
                yt_res = _fetch_youtube_or_media_url_ez12(
                    media_url=suno_u,
                    start_sec=0.0,
                    duration_sec=max(5.0, float(custom_duration_sec or 30.0)),
                    include_video_slot5=False,
                )
                yt_audio_p = Path(str(yt_res.get('audio_path') or ''))
                if yt_res.get('ok') and yt_audio_p.is_file() and yt_audio_p.stat().st_size > 256:
                    return {
                        'status': 'ok',
                        'audio_path': str(yt_audio_p),
                        'filename': yt_audio_p.name,
                        'title': str(yt_res.get('title') or yt_audio_p.stem),
                        'source_kind': 'youtube_media_url',
                    }
            else:
                src_p, _, _, title = _fetch_suno_song_by_url_or_id(suno_u)
                if isinstance(src_p, Path) and src_p.is_file() and src_p.stat().st_size > 256:
                    return {
                        'status': 'ok',
                        'audio_path': str(src_p),
                        'filename': src_p.name,
                        'title': str(title or src_p.stem),
                        'source_kind': 'suno_url',
                    }
        except Exception as exc:
            print(f'[EZ-SEQ] ⚠️ Suno/YouTube URL pre-resolve failed ({suno_u}): {exc}')

    # 3. Local audio file dropdown
    if _is_valid_sel(loc_f):
        p = resolve_sequencer_bgm_audio_path(loc_f, input_base_dir=input_base_dir)
        if p is not None:
            return {'status': 'ok', 'audio_path': str(p), 'filename': p.name, 'source_kind': 'local_file'}

    # 4. Local audio folder dropdown
    if _is_valid_sel(loc_d):
        p = resolve_sequencer_bgm_audio_path(loc_d, input_base_dir=input_base_dir)
        if p is not None:
            return {'status': 'ok', 'audio_path': str(p), 'filename': p.name, 'source_kind': 'local_folder'}

    # 5. Suno / YouTube URL fallback if local_audio_file didn't resolve
    if suno_u and not prefer_suno_url:
        try:
            from .engine_ez_12_cinematrix_suno_music_studio import (
                _fetch_suno_song_by_url_or_id,
                _fetch_youtube_or_media_url_ez12,
                _is_youtube_or_media_url_ez12,
            )
            if _is_youtube_or_media_url_ez12(suno_u):
                yt_res = _fetch_youtube_or_media_url_ez12(
                    media_url=suno_u,
                    start_sec=0.0,
                    duration_sec=max(5.0, float(custom_duration_sec or 30.0)),
                    include_video_slot5=False,
                )
                yt_audio_p = Path(str(yt_res.get('audio_path') or ''))
                if yt_res.get('ok') and yt_audio_p.is_file() and yt_audio_p.stat().st_size > 256:
                    return {
                        'status': 'ok',
                        'audio_path': str(yt_audio_p),
                        'filename': yt_audio_p.name,
                        'title': str(yt_res.get('title') or yt_audio_p.stem),
                        'source_kind': 'youtube_media_url',
                    }
            else:
                src_p, _, _, title = _fetch_suno_song_by_url_or_id(suno_u)
                if isinstance(src_p, Path) and src_p.is_file() and src_p.stat().st_size > 256:
                    return {
                        'status': 'ok',
                        'audio_path': str(src_p),
                        'filename': src_p.name,
                        'title': str(title or src_p.stem),
                        'source_kind': 'suno_url',
                    }
        except Exception as exc:
            print(f'[EZ-SEQ] ⚠️ Suno/YouTube URL fallback pre-resolve failed ({suno_u}): {exc}')

    # 6. Active EZ [12] session packet (covers Suno API, ACE-Step, or previously executed [12] run)
    sess_p = _resolve_active_suno_session_audio_path()
    if sess_p is not None:
        return {'status': 'ok', 'audio_path': str(sess_p), 'filename': sess_p.name, 'source_kind': 'active_suno_session'}

    # 7. Generative EZ [12] modes (Suno API / Local ACE-Step) when no cached song exists yet in session:
    #    generate once upfront before Scene 1 so every scene stays dry and Master Stitch mixes cleanly.
    is_gen_mode = ('suno_api' in mode_low) or ('suno api' in mode_low) or ('ace-step' in mode_low) or ('acestep' in mode_low)
    if is_gen_mode and (str(song_style_tags or '').strip() or str(lyrics_or_prompt or '').strip()):
        try:
            from .engine_ez_12_cinematrix_suno_music_studio import execute_suno_music_video_studio
            exec_kwargs: Dict[str, Any] = {
                'source_mode': str(source_mode),
                'performance_mode': 'Cinematic_Story_Soundtrack (Mood & Pacing Only)',
                'duration_sync_mode': 'Custom Slice Duration',
                'local_audio_file': 'None (Use Suno URL, Custom Path or API)',
                'custom_duration_sec': max(10.0, min(180.0, float(custom_duration_sec or 30.0))),
                'suno_api_endpoint': str(suno_api_base_url or 'https://api.sunoapi.org/api/v1/generate'),
                'suno_api_key': str(suno_api_key or ''),
                'song_style_tags': str(song_style_tags or ''),
                'lyrics_or_prompt': str(lyrics_or_prompt or ''),
                'instrumental_only': bool(instrumental_only),
                'cinematrix_bus': {},
            }
            if str(acestep_backend_mode or '').strip():
                exec_kwargs['acestep_backend_mode'] = str(acestep_backend_mode)
            if str(acestep_checkpoint or '').strip():
                exec_kwargs['acestep_checkpoint'] = str(acestep_checkpoint)
            if str(acestep_lora_name or '').strip():
                exec_kwargs['acestep_lora_name'] = str(acestep_lora_name)
                exec_kwargs['acestep_lora_strength'] = float(acestep_lora_strength if acestep_lora_strength is not None else 0.85)
            _, _, _, _, _, ui_meta = execute_suno_music_video_studio(**exec_kwargs)
            gen_path_str = str(
                (ui_meta or {}).get('audio_path')
                or (ui_meta or {}).get('source_audio_path')
                or (ui_meta or {}).get('master_wav_path')
                or ''
            ).strip()
            if gen_path_str and Path(gen_path_str).is_file():
                gp = Path(gen_path_str)
                return {'status': 'ok', 'audio_path': str(gp), 'filename': gp.name, 'source_kind': 'generated_suno_or_acestep'}
        except Exception as exc:
            print(f'[EZ-SEQ] ⚠️ Upfront Suno API / ACE-Step BGM generation failed: {exc}')

    return {
        'status': 'empty',
        'audio_path': '',
        'filename': '',
        'source_kind': 'none',
        'reason': 'No local file, folder, Suno URL, or active EZ [12] session audio could be resolved.',
    }


def _group_bgm_scene_spans(
    scene_durations: List[float],
    bgm_segments: List[Dict],
    default_volume_db: float = -14.0,
    input_base_dir: str = '',
) -> List[Dict]:
    """
    Merges adjacent scenes sharing the exact same resolved audio file and volume into
    a single continuous timeline span so the ambient loop NEVER restarts across cuts.
    Distinct adjacent loops stay separate spans so equal-power crossfades bridge the cut.
    """
    spans: List[Dict] = []
    cursor_s = 0.0
    for idx, dur_raw in enumerate(scene_durations):
        dur_s = max(0.1, float(dur_raw or 0.1))
        seg = bgm_segments[idx] if idx < len(bgm_segments) and isinstance(bgm_segments[idx], dict) else {}
        raw_file = str(seg.get('file') or seg.get('bgm_loop_file') or '').strip()
        resolved_path = resolve_sequencer_bgm_audio_path(raw_file, input_base_dir=input_base_dir)
        vol_raw = seg.get('volume_db')
        try:
            vol_db = float(default_volume_db if vol_raw is None or str(vol_raw).strip() == '' else vol_raw)
        except Exception:
            vol_db = float(default_volume_db)
        vol_db = round(max(-42.0, min(-3.0, vol_db)), 2)
        path_key = str(resolved_path.resolve()) if resolved_path is not None else ''
        if spans and spans[-1]['path_key'] == path_key and abs(spans[-1]['volume_db'] - vol_db) < 0.05:
            spans[-1]['end_sec'] = round(cursor_s + dur_s, 4)
            spans[-1]['duration_sec'] = round(spans[-1]['end_sec'] - spans[-1]['start_sec'], 4)
            spans[-1]['scene_indices'].append(idx + 1)
        else:
            spans.append({
                'path': resolved_path,
                'path_key': path_key,
                'volume_db': vol_db,
                'start_sec': round(cursor_s, 4),
                'end_sec': round(cursor_s + dur_s, 4),
                'duration_sec': round(dur_s, 4),
                'scene_indices': [idx + 1],
            })
        cursor_s += dur_s
    return spans


def _read_stereo_48k_f32_samples(audio_path: Path, ffmpeg_bin: str) -> Tuple[List[float], List[float]]:
    """Decodes any audio file (.mp3/.wav/.flac/.ogg/.m4a) to 48 kHz stereo float lists in [-1, 1]."""
    import array as _arr
    import tempfile as _tf
    import wave as _wave
    tmp_wav = Path(_tf.gettempdir()) / f'ez_tmp_dec_{os.getpid()}_{abs(hash(str(audio_path))) % 1000000}.wav'
    use_path = audio_path
    created_tmp = False
    try:
        if ffmpeg_bin:
            cmd = [
                ffmpeg_bin, '-y', '-hide_banner', '-loglevel', 'error',
                '-i', str(audio_path), '-vn', '-ac', '2', '-ar', '48000', '-c:a', 'pcm_s16le', str(tmp_wav),
            ]
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=False)
            if res.returncode == 0 and tmp_wav.is_file() and tmp_wav.stat().st_size > 44:
                use_path = tmp_wav
                created_tmp = True
            elif res.returncode != 0:
                print(f'[EZ-STITCH] ⚠️ FFmpeg audio decode failed for {audio_path}: {(res.stderr or "")[-240:]}')
        if use_path.suffix.lower() != '.wav':
            print(f'[EZ-STITCH] ⚠️ Unable to decode non-WAV BGM without FFmpeg: {audio_path}')
            return [], []
        with _wave.open(str(use_path), 'rb') as wf:
            nch = wf.getnchannels()
            sw = wf.getsampwidth()
            nframes = wf.getnframes()
            raw = wf.readframes(nframes)
        if sw != 2 or nframes < 64:
            return [], []
        pcm = _arr.array('h')
        pcm.frombytes(raw)
        scale = 1.0 / 32768.0
        if nch >= 2:
            left = [pcm[i] * scale for i in range(0, len(pcm) - (nch - 1), nch)]
            right = [pcm[i + 1] * scale for i in range(0, len(pcm) - (nch - 1), nch)]
        else:
            left = [s * scale for s in pcm]
            right = list(left)
        return left, right
    finally:
        if created_tmp and tmp_wav.exists():
            try:
                tmp_wav.unlink()
            except Exception:
                pass


def _loop_stereo_samples_cosine(
    left: List[float],
    right: List[float],
    target_samples: int,
    sr: int = 48000,
    crossfade_sec: float = 0.75,
) -> Tuple[List[float], List[float]]:
    """Seamlessly loops a stereo audio buffer to `target_samples` with cosine crossfade."""
    import math as _math
    src_n = min(len(left), len(right))
    if src_n < 16 or target_samples <= 0:
        return [0.0] * max(0, target_samples), [0.0] * max(0, target_samples)
    if src_n >= target_samples:
        return left[:target_samples], right[:target_samples]
    xf_n = min(int(round(max(0.05, float(crossfade_sec)) * sr)), src_n // 4)
    step = max(1, src_n - xf_n)
    out_l = [0.0] * target_samples
    out_r = [0.0] * target_samples
    pos = 0
    first = True
    while pos < target_samples:
        avail = min(src_n, target_samples - pos)
        if first or xf_n < 8:
            out_l[pos:pos + avail] = left[:avail]
            out_r[pos:pos + avail] = right[:avail]
            first = False
        else:
            ov = min(xf_n, avail)
            for k in range(ov):
                t = float(k) / float(max(1, ov - 1))
                w_in = 0.5 * (1.0 - _math.cos(_math.pi * t))
                w_out = 1.0 - w_in
                idx = pos + k
                out_l[idx] = out_l[idx] * w_out + left[k] * w_in
                out_r[idx] = out_r[idx] * w_out + right[k] * w_in
            if avail > ov:
                out_l[pos + ov:pos + avail] = left[ov:avail]
                out_r[pos + ov:pos + avail] = right[ov:avail]
        pos += step
    return out_l, out_r


def synthesize_multi_ambient_bgm_wav(
    scene_durations: List[float],
    bgm_segments: List[Dict],
    out_wav_path: Path,
    ffmpeg_bin: str = '',
    default_volume_db: float = -14.0,
    internal_loop_xfade_sec: float = 0.75,
    scene_crossfade_sec: float = 1.2,
    outro_fade_sec: float = 1.0,
    input_base_dir: str = '',
) -> Dict[str, Any]:
    """
    Synthesizes one continuous 48 kHz stereo multi-ambient score WAV covering all scenes:
    - Adjacent scenes sharing the same loop run as ONE unbroken loop (0 restarts at 0:00).
    - Distinct adjacent loops transition smoothly via an equal-power cosine crossfade.
    - Silent scenes fade cleanly out and back in.
    """
    import array as _arr
    import math as _math
    import wave as _wave

    sr = 48000
    spans = _group_bgm_scene_spans(
        scene_durations, bgm_segments, default_volume_db=default_volume_db, input_base_dir=input_base_dir
    )
    active_spans = [sp for sp in spans if sp['path'] is not None]
    if not active_spans:
        return {'created': False, 'active_span_count': 0, 'unique_loop_count': 0, 'spans': []}

    total_sec = sum(max(0.1, float(d or 0.1)) for d in scene_durations)
    total_samples = max(sr // 4, int(round(total_sec * sr)))
    mix_l = [0.0] * total_samples
    mix_r = [0.0] * total_samples
    decoded_cache: Dict[str, Tuple[List[float], List[float]]] = {}
    xf_half_s = max(0.05, min(2.0, float(scene_crossfade_sec or 1.2) * 0.5))

    for sp_idx, sp in enumerate(spans):
        if sp['path'] is None:
            continue
        pk = sp['path_key']
        if pk not in decoded_cache:
            decoded_cache[pk] = _read_stereo_48k_f32_samples(sp['path'], ffmpeg_bin)
        src_l, src_r = decoded_cache[pk]
        if len(src_l) < 64:
            continue
        has_prev = sp_idx > 0
        has_next = (sp_idx + 1) < len(spans)
        pad_pre = min(xf_half_s, sp['duration_sec'] * 0.35) if has_prev else 0.0
        pad_post = min(xf_half_s, sp['duration_sec'] * 0.35) if has_next else 0.0
        s_start = max(0, int(round((sp['start_sec'] - pad_pre) * sr)))
        s_end = min(total_samples, int(round((sp['end_sec'] + pad_post) * sr)))
        seg_n = max(64, s_end - s_start)
        loop_l, loop_r = _loop_stereo_samples_cosine(
            src_l, src_r, seg_n, sr=sr, crossfade_sec=internal_loop_xfade_sec
        )
        gain = float(10.0 ** (float(sp['volume_db']) / 20.0))
        fade_in_n = int(round((pad_pre * 2.0) * sr)) if has_prev else min(int(round(0.25 * sr)), seg_n // 6)
        fade_out_n = int(round((pad_post * 2.0) * sr)) if has_next else 0
        fade_in_n = min(fade_in_n, seg_n // 2)
        fade_out_n = min(fade_out_n, seg_n // 2)
        for k in range(seg_n):
            env = gain
            if fade_in_n > 1 and k < fade_in_n:
                env *= _math.sin(0.5 * _math.pi * (float(k) / float(fade_in_n - 1)))
            if fade_out_n > 1 and k >= (seg_n - fade_out_n):
                rem = (seg_n - 1) - k
                env *= _math.sin(0.5 * _math.pi * (float(rem) / float(fade_out_n - 1)))
            dst = s_start + k
            mix_l[dst] += loop_l[k] * env
            mix_r[dst] += loop_r[k] * env

    # Smooth cosine outro fade at film end
    outro_n = min(int(round(max(0.15, float(outro_fade_sec or 1.0)) * sr)), total_samples // 4)
    if outro_n > 16:
        base_out = total_samples - outro_n
        for k in range(outro_n):
            c_w = 0.5 * (1.0 + _math.cos(_math.pi * (float(k) / float(outro_n - 1))))
            mix_l[base_out + k] *= c_w
            mix_r[base_out + k] *= c_w

    interleaved = _arr.array('h')
    interleaved.extend([0] * (total_samples * 2))
    for i in range(total_samples):
        vl = max(-0.999, min(0.999, mix_l[i]))
        vr = max(-0.999, min(0.999, mix_r[i]))
        interleaved[i * 2] = int(round(vl * 32767.0))
        interleaved[i * 2 + 1] = int(round(vr * 32767.0))

    out_wav_path.parent.mkdir(parents=True, exist_ok=True)
    with _wave.open(str(out_wav_path), 'wb') as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(interleaved.tobytes())

    uniq_loops = sorted({sp['path'].name for sp in active_spans if sp['path'] is not None})
    return {
        'created': out_wav_path.is_file() and out_wav_path.stat().st_size > 44,
        'wav_path': str(out_wav_path),
        'active_span_count': len(active_spans),
        'unique_loop_count': len(uniq_loops),
        'unique_loops': uniq_loops,
        'spans': [
            {
                'file': sp['path'].name if sp['path'] is not None else 'None',
                'start_sec': sp['start_sec'],
                'end_sec': sp['end_sec'],
                'volume_db': sp['volume_db'],
                'scenes': sp['scene_indices'],
            }
            for sp in spans
        ],
    }


def stitch_project_scenes_to_master_mp4(
    project_id: str,
    scene_video_paths: Optional[List[str]] = None,
    transition_mode: str = 'micro_audio_xfade',
    crossfade_ms: int = 25,
    bgm_audio_path: str = '',
    bgm_volume_db: float = -14.0,
    bgm_segments: Optional[List[Dict]] = None,
    bgm_scene_crossfade_sec: float = 1.2,
    base_dir: str = '',
) -> Dict:
    """
    Concatenates all completed scene videos for a project into one frame-accurate
    `EZ_Movie_<project_id>_MASTER.mp4` using FFmpeg, with optional 25 ms click-free audio
    crossfade, 0.25s video dissolve, and optional continuous single- or multi-ambient BGM score.
    """
    proj_dir, manifest = load_or_init_project_manifest(project_id, base_dir=base_dir)
    clips: List[Path] = []
    if isinstance(scene_video_paths, list) and scene_video_paths:
        for p_str in scene_video_paths:
            p = Path(str(p_str or '').strip())
            if p.is_file():
                clips.append(p)
    else:
        for sc in sorted(manifest.get('scenes') or [], key=lambda x: int(x.get('index') or 0)):
            if not isinstance(sc, dict) or not sc.get('enabled', True):
                continue
            vp = str(sc.get('video_path') or '').strip()
            if vp and Path(vp).is_file():
                clips.append(Path(vp))

    if not clips:
        return {'status': 'error', 'message': 'No completed scene clips found to stitch.', 'clip_count': 0}

    ff = _resolve_ffmpeg_bin()
    if not ff:
        return {'status': 'error', 'message': 'FFmpeg binary not found on system PATH or imageio_ffmpeg.', 'clip_count': len(clips)}

    clean_pid = manifest['project_id']
    master_fname = f'EZ_Movie_{clean_pid}_MASTER.mp4'
    master_path = proj_dir / master_fname

    tr_mode = str(transition_mode or manifest.get('stitch_transition') or 'micro_audio_xfade').strip().lower()
    if tr_mode not in STITCH_TRANSITION_MODES:
        tr_mode = 'micro_audio_xfade'

    metas = [_probe_video_meta(str(c), ff) for c in clips]
    ref_w = next((m['width'] for m in metas if m['width'] > 0), 832)
    ref_h = next((m['height'] for m in metas if m['height'] > 0), 480)
    ref_fps = next((m['fps'] for m in metas if m['fps'] > 1.0), 24.0)
    any_audio = any(m['has_audio'] for m in metas)
    clip_durs = [max(0.1, float(m['duration'] or 0.1)) for m in metas]
    total_dur_est = sum(clip_durs)

    # Synthesize multi-ambient continuous 48 kHz score bed if per-scene bgm_segments are supplied
    multi_bgm_wav = proj_dir / f'.ez_multi_ambient_bed_{clean_pid}.wav'
    multi_bgm_info: Dict[str, Any] = {}
    use_multi_bgm = False
    bgm_warning = ''
    bgm_requested = bool(str(bgm_audio_path or '').strip()) or (
        isinstance(bgm_segments, list)
        and any(
            isinstance(seg, dict)
            and str(seg.get('file') or seg.get('bgm_loop_file') or '').strip().lower() not in ('', 'none', 'off', 'silent', 'mute', 'tyst')
            for seg in bgm_segments
        )
    )
    if isinstance(bgm_segments, list) and len(bgm_segments) > 0:
        eff_durs = list(clip_durs)
        if tr_mode == 'short_dissolve' and len(eff_durs) >= 2 and all(d >= 0.8 for d in eff_durs):
            eff_durs = [eff_durs[0]] + [max(0.1, d - 0.25) for d in eff_durs[1:]]
        elif tr_mode == 'micro_audio_xfade' and len(eff_durs) >= 2 and all(d >= 0.15 for d in eff_durs):
            axf_ov = max(0.010, min(0.080, float(crossfade_ms or 25) / 1000.0))
            eff_durs = [eff_durs[0]] + [max(0.1, d - axf_ov) for d in eff_durs[1:]]
        try:
            multi_bgm_info = synthesize_multi_ambient_bgm_wav(
                scene_durations=eff_durs,
                bgm_segments=bgm_segments,
                out_wav_path=multi_bgm_wav,
                ffmpeg_bin=ff,
                default_volume_db=float(bgm_volume_db if bgm_volume_db is not None else -14.0),
                internal_loop_xfade_sec=0.75,
                scene_crossfade_sec=float(bgm_scene_crossfade_sec if bgm_scene_crossfade_sec is not None else 1.2),
                outro_fade_sec=1.0,
            )
            use_multi_bgm = bool(multi_bgm_info.get('created', False))
        except Exception as exc:
            use_multi_bgm = False
            bgm_warning = f'Multi-ambient BGM synthesis error: {exc}'
            print(f'[EZ-STITCH] ⚠️ {bgm_warning}')

    resolved_single_bgm = None if use_multi_bgm else resolve_sequencer_bgm_audio_path(bgm_audio_path)
    if (not use_multi_bgm) and (resolved_single_bgm is None) and bgm_requested:
        # Safety net: if a scene requested BGM (e.g. Follow [12]) and segment paths couldn't resolve,
        # recover the active EZ [12] Suno session track before giving up.
        resolved_single_bgm = _resolve_active_suno_session_audio_path()
        if resolved_single_bgm is not None:
            print(f'[EZ-STITCH] 🎵 Recovered active EZ [12] Suno session BGM for Master Stitch: {resolved_single_bgm.name}')
    has_single_bgm = resolved_single_bgm is not None
    has_bgm = use_multi_bgm or has_single_bgm
    if bgm_requested and not has_bgm and not bgm_warning:
        bgm_warning = 'BGM was requested but no audio file could be resolved on disk (check EZ [12] Suno URL/file).'
        print(f'[EZ-STITCH] ⚠️ {bgm_warning}')

    cleaned_audio_wavs: Dict[int, Path] = {}
    cleaned_audio_input_idx: Dict[int, int] = {}
    precleaned_vault_indices: set = set()
    if has_bgm and any_audio:
        try:
            from .engine_ez_08_cinematrix_cinema_vault import (
                _read_wav_stereo_f32 as _ez08_read_wav,
                _write_wav_stereo_f32 as _ez08_write_wav,
                suppress_leaked_music_preserve_speech_sfx as _ez08_strip_music,
            )
            # Map each rendered clip back to its manifest scene so silent/establishing scenes get maximum music stripping
            _manifest_scenes = sorted(
                [sc for sc in (manifest.get('scenes') or []) if isinstance(sc, dict)],
                key=lambda x: int(x.get('index') or 0),
            )
            _dlg_cue_re = re.compile(
                r'(?is)<d>[^<]{2,}</d>|["“”«»][^"“”«»\n]{2,}["“”«»]|\b(?:speaks?|says?|whispers?|murmurs?|asks?|replies?|dialogue|pratar|säger|viskar|dialog)\b'
            )

            def _match_manifest_scene(clip_path: Path, clip_idx: int) -> Optional[dict]:
                matched_sc = None
                try:
                    c_res = str(clip_path.resolve()).lower()
                except Exception:
                    c_res = str(clip_path).lower()
                c_name = clip_path.name.lower()
                for sc_m in _manifest_scenes:
                    vp_m = str(sc_m.get('video_path') or '').strip()
                    if not vp_m:
                        continue
                    try:
                        v_res = str(Path(vp_m).resolve()).lower()
                    except Exception:
                        v_res = vp_m.lower()
                    if v_res == c_res or Path(vp_m).name.lower() == c_name:
                        matched_sc = sc_m
                        break
                if matched_sc is None and 0 <= clip_idx < len(_manifest_scenes):
                    enabled_scs = [s for s in _manifest_scenes if s.get('enabled', True)]
                    if 0 <= clip_idx < len(enabled_scs):
                        matched_sc = enabled_scs[clip_idx]
                return matched_sc if isinstance(matched_sc, dict) else None

            def _resolve_clip_has_dialogue(clip_path: Path, clip_idx: int) -> Optional[bool]:
                matched_sc = _match_manifest_scene(clip_path, clip_idx)
                if not isinstance(matched_sc, dict):
                    return None
                sc_p = str(matched_sc.get('prompt') or '')
                if bool(matched_sc.get('has_dialogue')) or bool(_dlg_cue_re.search(sc_p)):
                    return True
                if sc_p.strip():
                    return False
                return None

            def _is_clip_already_precleaned_in_vault(clip_path: Path, clip_idx: int) -> bool:
                """Detect clips already stripped pre-reverb in EZ [08] so Master Stitch NEVER double-gates whispers."""
                matched_sc = _match_manifest_scene(clip_path, clip_idx)
                if isinstance(matched_sc, dict):
                    if bool(matched_sc.get('post_stitch_bgm_expected')) or bool(matched_sc.get('vault_pre_cleaned_audio')):
                        return True
                    sc_ctx = matched_sc.get('ez_sequencer_scene_ctx')
                    if isinstance(sc_ctx, dict) and bool(sc_ctx.get('post_stitch_bgm_expected')):
                        return True
                _fp_bin = _resolve_ffprobe_bin(ff)
                if _fp_bin:
                    try:
                        pr_meta = subprocess.run(
                            [_fp_bin, '-v', 'quiet', '-show_entries', 'format_tags=comment', '-of', 'default=noprint_wrappers=1:nokey=1', str(clip_path)],
                            capture_output=True,
                            text=True,
                            timeout=12,
                        )
                        cmt_txt = str(pr_meta.stdout or '')
                        if re.search(r'"post_stitch_bgm_expected"\s*:\s*true', cmt_txt, re.IGNORECASE):
                            return True
                    except Exception:
                        pass
                return False

            clean_ts = datetime.now().strftime('%Y%m%d_%H%M%S')
            att_vals: List[float] = []
            used_methods: set = set()
            for i, (c, m) in enumerate(zip(clips, metas)):
                if not m.get('has_audio'):
                    continue
                if _is_clip_already_precleaned_in_vault(c, i):
                    precleaned_vault_indices.add(i)
                    continue
                tmp_ca = proj_dir / f'_tmp_clean_dlg_{clean_ts}_{i}.wav'
                ex_res = subprocess.run(
                    [ff, '-y', '-hide_banner', '-loglevel', 'error', '-i', str(c), '-vn', '-ac', '2', '-ar', '48000', '-c:a', 'pcm_s16le', str(tmp_ca)],
                    capture_output=True,
                    text=True,
                    timeout=90,
                )
                if ex_res.returncode == 0 and tmp_ca.is_file() and tmp_ca.stat().st_size > 256:
                    raw_arr = _ez08_read_wav(tmp_ca, target_sr=48000)
                    if raw_arr is not None and int(raw_arr.shape[0]) >= 4096:
                        sc_has_dlg = _resolve_clip_has_dialogue(c, i)
                        clean_arr, strip_d = _ez08_strip_music(
                            raw_arr,
                            sr=48000,
                            strength=0.86,
                            bgm_underlay_mode=True,
                            scene_has_dialogue=sc_has_dlg,
                        )
                        if strip_d.get('applied') and _ez08_write_wav(tmp_ca, clean_arr, sr=48000):
                            cleaned_audio_wavs[i] = tmp_ca
                            att_vals.append(float(strip_d.get('attenuation_db', 0.0) or 0.0))
                            used_methods.add(str(strip_d.get('method', 'spectral_hpss_vad_v2')))
                        else:
                            tmp_ca.unlink(missing_ok=True)
                    else:
                        tmp_ca.unlink(missing_ok=True)
                else:
                    tmp_ca.unlink(missing_ok=True)
            if precleaned_vault_indices:
                print(f'[EZ-STITCH] ✅ Behåller förrensat EZ [08] Post-Stitch-ljud på {len(precleaned_vault_indices)} scen(er) (hoppar över dubbel-gate så svaga viskningar & SFX bevaras 100%).')
            if cleaned_audio_wavs:
                avg_att = sum(att_vals) / max(1, len(att_vals))
                m_lbl = '+'.join(sorted(used_methods)) or 'spectral_hpss_vad_v2'
                print(f'[EZ-STITCH] 🧹 Rensade läckt modellmusik på {len(cleaned_audio_wavs)} scen(er) före Master Stitch BGM-mix ({avg_att:+.1f} dB avg, motor={m_lbl}, tal & SFX bevarade).')
        except Exception as strip_exc:
            print(f'[EZ-STITCH] ⚠️ Harmonic music strip fallback (uses raw scene audio): {strip_exc}')

    cmd: List[str] = [ff, '-y', '-hide_banner', '-loglevel', 'error']
    for c in clips:
        cmd.extend(['-i', str(c)])
    next_in_idx = len(clips)
    for ci in sorted(cleaned_audio_wavs.keys()):
        cleaned_audio_input_idx[ci] = next_in_idx
        cmd.extend(['-i', str(cleaned_audio_wavs[ci])])
        next_in_idx += 1
    bgm_idx = -1
    if use_multi_bgm:
        bgm_idx = next_in_idx
        cmd.extend(['-i', str(multi_bgm_wav)])
        next_in_idx += 1
    elif has_single_bgm:
        bgm_idx = next_in_idx
        cmd.extend(['-stream_loop', '-1', '-i', str(resolved_single_bgm)])
        next_in_idx += 1

    filter_parts: List[str] = []
    for i, m in enumerate(metas):
        filter_parts.append(
            f'[{i}:v]scale={ref_w}:{ref_h}:force_original_aspect_ratio=decrease,'
            f'pad={ref_w}:{ref_h}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={ref_fps:.3f},format=yuv420p[v{i}]'
        )
        if any_audio or has_bgm:
            if m['has_audio']:
                a_src_idx = cleaned_audio_input_idx.get(i, i)
                hp_fb = ',highpass=f=150:p=2' if (has_bgm and i not in cleaned_audio_input_idx and i not in precleaned_vault_indices) else ''
                filter_parts.append(f'[{a_src_idx}:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo{hp_fb}[a{i}]')
            else:
                sil_d = max(0.2, float(m['duration'] or 1.0))
                filter_parts.append(f'anullsrc=r=48000:cl=stereo:d={sil_d:.3f}[a{i}]')

    n_clips = len(clips)
    if n_clips == 1:
        v_out_lbl = '[v0]'
        a_out_lbl = '[a0]' if (any_audio or has_bgm) else ''
    elif tr_mode == 'short_dissolve' and all(m['duration'] >= 0.8 for m in metas):
        xf_s = 0.25
        cur_v = '[v0]'
        cur_a = '[a0]' if (any_audio or has_bgm) else ''
        running_offset = max(0.1, metas[0]['duration'] - xf_s)
        for i in range(1, n_clips):
            nxt_v = f'[vx{i}]'
            filter_parts.append(f'{cur_v}[v{i}]xfade=transition=fade:duration={xf_s:.3f}:offset={running_offset:.3f}{nxt_v}')
            cur_v = nxt_v
            if any_audio or has_bgm:
                nxt_a = f'[ax{i}]'
                filter_parts.append(f'{cur_a}[a{i}]acrossfade=d={xf_s:.3f}:c1=tri:c2=tri{nxt_a}')
                cur_a = nxt_a
            running_offset = max(0.1, running_offset + metas[i]['duration'] - xf_s)
        v_out_lbl = cur_v
        a_out_lbl = cur_a
    else:
        v_inputs = ''.join(f'[v{i}]' for i in range(n_clips))
        filter_parts.append(f'{v_inputs}concat=n={n_clips}:v=1:a=0[vcat]')
        v_out_lbl = '[vcat]'
        a_out_lbl = ''
        if any_audio or has_bgm:
            if tr_mode == 'micro_audio_xfade' and all(m['duration'] >= 0.15 for m in metas):
                axf_s = max(0.010, min(0.080, float(crossfade_ms or 25) / 1000.0))
                cur_a = '[a0]'
                for i in range(1, n_clips):
                    nxt_a = f'[amx{i}]'
                    filter_parts.append(f'{cur_a}[a{i}]acrossfade=d={axf_s:.3f}:c1=tri:c2=tri{nxt_a}')
                    cur_a = nxt_a
                a_out_lbl = cur_a
            else:
                a_inputs = ''.join(f'[a{i}]' for i in range(n_clips))
                filter_parts.append(f'{a_inputs}concat=n={n_clips}:v=0:a=1[acat]')
                a_out_lbl = '[acat]'

    if has_bgm and bgm_idx >= 0:
        if use_multi_bgm:
            # Multi-ambient WAV already has exact per-scene dB gain, continuous loops, crossfades & outro fade
            filter_parts.append(f'[{bgm_idx}:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo[bgm]')
        else:
            bgm_db = max(-42.0, min(-3.0, float(bgm_volume_db if bgm_volume_db is not None else -14.0)))
            filter_parts.append(f'[{bgm_idx}:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,volume={bgm_db:.1f}dB[bgm]')
        if a_out_lbl and any_audio:
            # Gentle cinema dialogue ducking only when real speech hits (BGM carries pauses cleanly) + stereo mix
            filter_parts.append(f'{a_out_lbl}asplit=2[dlg_main][dlg_sc]')
            filter_parts.append('[bgm][dlg_sc]sidechaincompress=threshold=0.12:ratio=1.5:attack=35:release=450:makeup=1[bgm_duck]')
            filter_parts.append('[dlg_main][bgm_duck]amix=inputs=2:duration=first:dropout_transition=2:normalize=0,alimiter=limit=0.96[amixout]')
            a_out_lbl = '[amixout]'
        elif a_out_lbl:
            filter_parts.append(f'{a_out_lbl}[bgm]amix=inputs=2:duration=first:dropout_transition=2:normalize=0[amixout]')
            a_out_lbl = '[amixout]'
        else:
            a_out_lbl = '[bgm]'

    cmd.extend(['-filter_complex', ';'.join(filter_parts), '-map', v_out_lbl])
    if a_out_lbl:
        cmd.extend(['-map', a_out_lbl, '-c:a', 'aac', '-b:a', '256k'])
    else:
        cmd.append('-an')
    cmd.extend([
        '-c:v', 'libx264', '-preset', 'medium', '-crf', '18',
        '-pix_fmt', 'yuv420p', '-movflags', '+faststart',
        str(master_path),
    ])

    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        if res.returncode != 0 or not master_path.is_file():
            return {
                'status': 'error',
                'message': f'FFmpeg stitch failed (code {res.returncode}): {(res.stderr or "")[-400:]}',
                'clip_count': n_clips,
            }
    except Exception as exc:
        return {'status': 'error', 'message': f'FFmpeg stitch exception: {exc}', 'clip_count': n_clips}
    finally:
        if multi_bgm_wav.exists():
            try:
                multi_bgm_wav.unlink()
            except Exception:
                pass
        for tmp_ca_p in cleaned_audio_wavs.values():
            try:
                if tmp_ca_p.exists():
                    tmp_ca_p.unlink()
            except Exception:
                pass

    final_meta = _probe_video_meta(str(master_path), ff)
    manifest['master_video_path'] = str(master_path)
    manifest['master_video_filename'] = master_fname
    manifest['stitch_transition'] = tr_mode
    if use_multi_bgm:
        manifest['multi_ambient_bgm'] = multi_bgm_info.get('spans', [])
    manifest['updated_at'] = datetime.now().isoformat(timespec='seconds')
    (proj_dir / 'manifest.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding='utf-8')

    return {
        'status': 'ok',
        'project_id': clean_pid,
        'master_video_path': str(master_path),
        'filename': master_fname,
        'subfolder': f'Cinematrix_Movies/{clean_pid}',
        'type': 'output',
        'clip_count': n_clips,
        'transition_mode': tr_mode,
        'bgm_mode': 'multi_ambient' if use_multi_bgm else ('single_bgm' if has_single_bgm else 'none'),
        'bgm_unique_loops': multi_bgm_info.get('unique_loops', []) if use_multi_bgm else ([resolved_single_bgm.name] if has_single_bgm and resolved_single_bgm is not None else []),
        'bgm_requested': bool(bgm_requested),
        'bgm_warning': str(bgm_warning or ''),
        'total_duration_sec': round(float(final_meta.get('duration') or total_dur_est), 2),
        'width': int(final_meta.get('width') or ref_w),
        'height': int(final_meta.get('height') or ref_h),
    }


def build_hero_refpack_from_input_image(
    image_name: str,
    pack_name: str = 'hero_character_pack',
    vae_name: str = '',
    prompt_hint: str = '',
    default_strength: float = 1.0,
    default_copies: int = 2,
    role: str = 'character',
    input_base_dir: str = '',
    models_root=None,
    vae_override=None,
    allow_manual_pin: bool = False,
    project_id: str = '',
    char_id: str = '',
    base_dir: str = '',
) -> Dict[str, Any]:
    """
    1-Click Hero/Character RefPack Builder from an existing ComfyUI input image (e.g. EZ [13] Slot 1
    or an explicitly user-pinned Character Bank `manual_pin` photo when `allow_manual_pin=True`).
    Encodes the image with MiniMax-H3 Video VAE into `ComfyUI/models/refpacks/<pack_name>.safetensors`
    (+ contact-sheet `.png`) without executing image or video generation, then releases temporary VAE VRAM.
    """
    clean_img = str(image_name or '').strip()
    if not clean_img or clean_img.lower() == 'none':
        return {'status': 'error', 'message': 'No Slot 1 / source image selected to build RefPack from.'}
    is_auto_staged = _is_auto_sequencer_staged_image_name(clean_img)
    is_allowed_manual_pin = bool(allow_manual_pin and _is_manual_pin_character_frame_name(clean_img))
    if is_auto_staged and not is_allowed_manual_pin:
        return {
            'status': 'error',
            'message': f'Refusing to encode auto-staged sequencer frame ({clean_img}) as Hero RefPack. Select your clean original character image in EZ [13] Slot 1 or Slot 2.',
        }

    clean_role = str(role or 'character').strip().lower()
    if clean_role not in ('character', 'outfit', 'location', 'item', 'style'):
        clean_role = 'character'

    in_dir = _resolve_comfy_input_dir(input_base_dir)
    img_path = Path(clean_img)
    if not img_path.is_file():
        img_path = (in_dir / clean_img.replace('\\', '/')).resolve()
    if not img_path.is_file():
        return {'status': 'error', 'message': f'Input image not found: {clean_img}'}

    try:
        import numpy as np
        import torch
        from PIL import Image, ImageOps
    except Exception as exc:
        return {'status': 'error', 'message': f'Required image/torch libraries unavailable: {exc}'}

    try:
        with Image.open(str(img_path)) as im:
            im_rgb = ImageOps.exif_transpose(im).convert('RGB')
            arr = np.asarray(im_rgb, dtype=np.float32) / 255.0
        img_tensor = torch.from_numpy(arr).unsqueeze(0)
    except Exception as exc:
        return {'status': 'error', 'message': f'Failed to decode image {img_path.name}: {exc}'}

    video_vae = vae_override
    loaded_temp_vae = False
    if video_vae is None:
        try:
            import folder_paths  # type: ignore
        except Exception as exc:
            return {'status': 'error', 'message': f'ComfyUI folder_paths unavailable: {exc}'}

        cand_vae = str(vae_name or '').strip()
        for v_tag in ('[LOCAL] ', '[CLOUD] '):
            if v_tag in cand_vae:
                cand_vae = cand_vae.replace(v_tag, '').strip()

        v_vae_path = folder_paths.get_full_path('vae', cand_vae) if cand_vae and cand_vae.lower() != 'none' else None
        if not v_vae_path:
            all_vaes = list(folder_paths.get_filename_list('vae') or [])
            preferred = [
                v for v in all_vaes
                if ('h3' in v.lower() or 'minimax' in v.lower()) and 'audio' not in v.lower() and 'int8' not in v.lower()
            ] or [
                v for v in all_vaes
                if ('h3' in v.lower() or 'minimax' in v.lower()) and 'audio' not in v.lower()
            ]
            if preferred:
                cand_vae = preferred[0]
                v_vae_path = folder_paths.get_full_path('vae', cand_vae)
        if not v_vae_path:
            return {'status': 'error', 'message': 'MiniMax-H3 Video VAE not found in models/vae/ (select a valid video_vae_name in EZ [05]).'}

        try:
            from .engine_ez_05_cinematrix_video_lora_stack import _load_video_vae_convrot_safe
            video_vae = _load_video_vae_convrot_safe(v_vae_path)
            loaded_temp_vae = True
        except Exception:
            try:
                import comfy.sd  # type: ignore
                import comfy.utils  # type: ignore
                sd_obj = comfy.utils.load_torch_file(str(v_vae_path), return_metadata=True)
                sd_w, sd_m = sd_obj if isinstance(sd_obj, tuple) and len(sd_obj) == 2 else (sd_obj, None)
                try:
                    video_vae = comfy.sd.VAE(sd=sd_w, metadata=sd_m)
                except TypeError:
                    video_vae = comfy.sd.VAE(sd=sd_w)
                loaded_temp_vae = True
            except Exception as exc:
                return {'status': 'error', 'message': f'Failed to load H3 Video VAE ({cand_vae}): {exc}'}

    effective_prompt_hint = str(prompt_hint or '').strip()
    if not effective_prompt_hint and str(project_id or '').strip() and str(char_id or '').strip():
        try:
            _, _m_hint = load_or_init_project_manifest(str(project_id).strip(), base_dir=base_dir)
            _b_hint = _m_hint.get('character_bank') if isinstance(_m_hint.get('character_bank'), dict) else {}
            _e_hint = _b_hint.get(normalize_character_id(char_id))
            if isinstance(_e_hint, dict):
                effective_prompt_hint = str(_e_hint.get('appearance_note') or '').strip()
        except Exception:
            pass

    try:
        from .engine_ez_h3_refpack import build_and_save_h3_refpack
        safe_pack = sanitize_project_id(pack_name or 'hero_character_pack')
        res = build_and_save_h3_refpack(
            vae=video_vae,
            pack_name=safe_pack,
            slots=[{'role': clean_role, 'label': f'{clean_role}_1', 'image': img_tensor}],
            prompt_hint=effective_prompt_hint,
            default_strength=max(0.0, min(1.5, float(default_strength if default_strength is not None else 1.0))),
            default_copies=max(1, min(4, int(default_copies or 2))),
            step_curve='constant',
            overwrite=True,
            arch='minimax_h3',
            models_root=models_root,
        )
    except Exception as exc:
        return {'status': 'error', 'message': f'RefPack encoding failed: {exc}'}
    finally:
        if loaded_temp_vae:
            try:
                del video_vae
            except Exception:
                pass
            try:
                import gc
                gc.collect()
                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
            except Exception:
                pass

    if not res.get('saved'):
        return {'status': 'error', 'message': str(res.get('error') or 'RefPack save returned saved=False')}

    fname = str(res.get('filename') or Path(str(res.get('path') or '')).name).strip()
    refpacks = discover_available_refpacks_for_sequencer()
    if fname and fname not in refpacks:
        refpacks.append(fname)

    updated_bank = None
    clean_pid = str(project_id or '').strip()
    clean_cid_raw = str(char_id or '').strip()
    if clean_pid and clean_cid_raw and fname:
        try:
            proj_dir, manifest = load_or_init_project_manifest(clean_pid, base_dir=base_dir)
            bank = manifest.get('character_bank') if isinstance(manifest.get('character_bank'), dict) else {}
            cid = normalize_character_id(clean_cid_raw)
            prev = bank.get(cid) if isinstance(bank.get(cid), dict) else {}
            bank[cid] = {
                **prev,
                'char_id': cid,
                'display_label': str(prev.get('display_label') or f"Character {cid.split('_')[-1]}"),
                'appearance_note': str(effective_prompt_hint or prev.get('appearance_note') or ''),
                'refpack_file': fname,
                'frame_path': str(prev.get('frame_path') or ''),
                'staged_input_name': str(prev.get('staged_input_name') or ''),
                'source_scene_id': str(prev.get('source_scene_id') or ''),
                'timestamp_sec': float(prev.get('timestamp_sec') or 0.0),
                'quality_score': float(prev.get('quality_score') or 0.0),
                'embedding_vec': list(prev.get('embedding_vec') or []),
                'pinned': bool(prev.get('pinned', False)),
                'updated_at': datetime.now().isoformat(timespec='seconds'),
            }
            manifest['character_bank'] = bank
            manifest['updated_at'] = datetime.now().isoformat(timespec='seconds')
            (proj_dir / 'manifest.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding='utf-8')
            updated_bank = _sanitize_character_bank_for_client(bank, is_freemium=False)
        except Exception as _ez_diag_err:
            _ez_diag_warn('build_hero_refpack_from_input_image:char_bank_save', _ez_diag_err)

    out_payload = {
        'status': 'ok',
        'filename': fname,
        'path': str(res.get('path') or ''),
        'preview_path': str(res.get('preview_path') or ''),
        'roles': list(res.get('roles') or [clean_role]),
        'refpacks': refpacks,
    }
    if updated_bank is not None:
        out_payload['character_bank'] = updated_bank
    return out_payload


def _resolve_sequencer_image_candidate(
    image_ref: str,
    input_base_dir: str = '',
    base_dir: str = '',
) -> Optional[Path]:
    """Safely resolves a ComfyUI input/output/temp image filename or confined absolute path."""
    raw = str(image_ref or '').strip()
    if not raw or raw.lower() == 'none':
        return None
    norm_rel = raw.replace('\\', '/').lstrip('/')
    # 1. Direct confined path check
    cand_direct = _validate_confined_media_path(raw, base_dir=base_dir, input_base_dir=input_base_dir)
    if cand_direct and Path(cand_direct).is_file():
        return Path(cand_direct)
    # 2. Search standard ComfyUI directories (input, output, temp, movies root)
    search_dirs: List[Path] = [_resolve_comfy_input_dir(input_base_dir), get_movies_output_root(base_dir)]
    try:
        import folder_paths  # type: ignore
        for getter in ('get_input_directory', 'get_output_directory', 'get_temp_directory'):
            fn = getattr(folder_paths, getter, None)
            if callable(fn):
                d = fn()
                if d:
                    search_dirs.append(Path(d))
    except Exception:
        pass
    seen: set = set()
    for root_d in search_dirs:
        try:
            r_res = root_d.resolve()
        except Exception:
            continue
        if str(r_res) in seen:
            continue
        seen.add(str(r_res))
        cand = (r_res / norm_rel).resolve()
        if _is_path_within_root(cand, r_res) and cand.is_file():
            return cand
    return None


def _encode_pil_image_to_data_url(pil_img, max_side: int = 768) -> str:
    """Encodes a PIL RGB image into a compact JPEG base64 data URL for local GGUF / LM Studio VLMs."""
    import base64
    import io
    im = pil_img.convert('RGB')
    w, h = im.size
    if max(w, h) > max_side:
        scale = float(max_side) / float(max(w, h))
        im = im.resize((max(64, int(round(w * scale))), max(64, int(round(h * scale)))))
    buf = io.BytesIO()
    im.save(buf, format='JPEG', quality=90)
    b64 = base64.b64encode(buf.getvalue()).decode('ascii')
    return f'data:image/jpeg;base64,{b64}'


def _build_full_body_sheet_prompts_from_sheet(
    sheet: Dict[str, Any],
    display_label: str = 'Character 1',
    scene1_prompt: str = '',
) -> Dict[str, str]:
    """
    Constructs 3 clean, LoRA-dataset-grade full-body reference sheet prompts from the locked
    character continuity sheet (Front Full-Body, 3/4 Outfit View, Profile/Hair-Length View).
    """
    hair = str(sheet.get('hair_style') or '').strip()
    eyes = str(sheet.get('eye_color') or '').strip()
    acc = str(sheet.get('accessories') or '').strip()
    outfit = str(sheet.get('full_body_outfit') or sheet.get('base_outfit') or '').strip()
    style = str(sheet.get('art_style') or '').strip() or 'photorealistic live-action 35mm cinema still, crisp natural skin texture'

    if not outfit:
        outfit = 'fitted matte black high-collar jacket over a dark charcoal top, dark fitted jeans, and matte black ankle boots'

    subj_desc = ''
    if scene1_prompt:
        prof = _extract_character_continuity_profile(scene1_prompt)
        subj_desc = str(prof.get('identity_anchor') or '').strip()
    if not subj_desc:
        subj_desc = str(display_label or 'the exact same subject from the reference image').strip()

    traits = [subj_desc]
    if hair:
        traits.append(f'exact same hair ({hair})')
    if eyes:
        traits.append(f'exact same {eyes}')
    if acc:
        traits.append(f'exact same details ({acc})')
    traits.append(f'wearing {outfit}')
    trait_str = ', '.join([t for t in traits if t])

    return {
        'front_full': (
            f"Full-body front-facing character reference photograph of {trait_str}. "
            f"Head-to-toe framing showing full silhouette, full hair length, complete outfit from collar to boots, "
            f"standing naturally facing the camera against a clean neutral soft-lit studio backdrop, even key lighting, "
            f"{style}. No cropped head, no cropped feet, single person only."
        ),
        'three_quarter_outfit': (
            f"Full-body three-quarter angle wardrobe reference photograph of {trait_str}. "
            f"Head-to-toe framing turned 35 degrees to highlight exact jacket/top tailoring, pants/skirt fit, footwear, "
            f"and consistent facial identity and hair silhouette against a clean neutral studio backdrop, even cinematic lighting, "
            f"{style}. Single person only, exact same outfit and accessories."
        ),
        'profile_full': (
            f"Full-body side-profile to back-three-quarter reference photograph of {trait_str}. "
            f"Head-to-toe framing clearly showing exact full hair length down the back/shoulders, facial profile, "
            f"and complete matching outfit silhouette from head to boots against a clean neutral studio backdrop, even lighting, "
            f"{style}. Single person only, zero outfit change."
        ),
    }


def _resolve_lora_dataset_export_root(
    explicit_root: str = '',
    project_dir: Optional[Path] = None,
) -> Path:
    """
    Resolves the Model Foundry `RAW_SAMPLE_DROPS` directory if available in the local workspace,
    otherwise falls back to `<project_dir>/lora_dataset` so LoRA dataset export always succeeds cleanly.
    """
    candidates: List[Path] = []
    if str(explicit_root or '').strip():
        candidates.append(Path(str(explicit_root).strip()))
    env_raw = str(os.environ.get('EZ_FOUNDRY_RAW_DROPS_DIR') or '').strip()
    if env_raw:
        candidates.append(Path(env_raw))
    try:
        here = Path(__file__).resolve()
        for anc in [here.parent, *here.parents][:6]:
            cand_raw = anc / 'RAW_SAMPLE_DROPS'
            if cand_raw.is_dir():
                candidates.append(cand_raw)
                break
            cand_foundry = anc / 'EZ_MODEL_FOUNDRY' / 'RAW_SAMPLE_DROPS'
            if cand_foundry.is_dir():
                candidates.append(cand_foundry)
                break
    except Exception:
        pass
    for c in candidates:
        try:
            c.mkdir(parents=True, exist_ok=True)
            return c.resolve()
        except Exception:
            continue
    if project_dir is not None:
        fallback = (project_dir / 'lora_dataset').resolve()
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback
    fallback_m = (get_movies_output_root() / '_lora_datasets').resolve()
    fallback_m.mkdir(parents=True, exist_ok=True)
    return fallback_m


def _classify_local_sheet_image_arch(raw_name: str) -> Tuple[str, str, int, int]:
    """
    Classifies a local ComfyUI image model filename into:
    (clip_type, display_arch, clip_skip, sheet_quality_priority).
    Higher priority = better anatomy, face-ID preservation & wardrobe fidelity for 3-view character sheets.
    """
    low = str(raw_name or '').replace('\\', '/').lower()
    if not low or low == 'none':
        return ('krea2', 'Krea-2', -1, 0)
    if re.search(r'(?:krea[\s_\-]?2|krea2|flux1[\s_\-]?krea|flux[\s_\-]?2|flux2|musebystableyogi|cutedisaster.*krea|snofs.*krea)', low):
        return ('krea2', 'Krea-2', -1, 100)
    if re.search(r'(?:kontext)', low):
        return ('flux', 'Flux Kontext', -1, 96)
    if re.search(r'(?:qwen[\s_\-]?image|qwenimage)', low):
        return ('qwen_image', 'Qwen-Image', -1, 92)
    if re.search(r'(?:^|[\\/\s_\-.])moss(?:[\s_\-.]?(?:image|sft|base|5b|dmd|turbo|edit)|[\\/\s_\-.]|$)', low):
        return ('moss_image', 'MOSS-Image', -1, 88)
    if re.search(r'(?:flux1[\s_\-]?schnell|flux\.1[\s_\-]?schnell|schnell)', low):
        return ('flux', 'Flux.1 Schnell', -1, 82)
    if re.search(r'(?:flux|chroma|shuttle|pixelwave)', low):
        return ('flux', 'Flux.1 Dev', -1, 90)
    if re.search(r'(?:sdxl|juggernaut|realvis|lustify|bigasp|biglust|epicrealism|dreamshaperxl|cyberrealistic)', low):
        return ('sdxl', 'SDXL', -1, 78)
    if re.search(r'(?:illustrious|ilxl|noobai|wainsfw|wai[\s_\-]?illustrious|wai[\s_\-]?nsfw|inanime|arblend|hassaku|oneobsession)', low):
        return ('illustrious', 'Illustrious', -2, 74)
    if re.search(r'(?:pony|pdxl|autismmix|ponydiffusion)', low):
        return ('pony', 'Pony', -2, 70)
    if (not re.search(r'(?:animatediff|inanime)', low)) and re.search(r'(?:^|[\\/\s_\-.])anima(?:[\\/\s_\-.]|$|v\d|\d)|circlestone', low):
        return ('anima', 'Anima', -1, 68)
    if re.search(r'(?:sd3|sd3\.5)', low):
        return ('sd3', 'SD3', -1, 64)
    return ('krea2', 'Image UNet', -1, 50)


def _is_video_only_model_name(raw_name: str) -> bool:
    low = str(raw_name or '').replace('\\', '/').lower()
    if not low or low == 'none':
        return True
    if any(k in low for k in ('mmproj', '_ez_fp16_vae_cache', '_ez_hadamard_v2', '.cache')):
        return True
    if re.search(r'(?:minimax|hailuo|h3_video|h3_dit|wan2\.?1|wan2\.?2|wan_video|wan_i2v|wan_t2v|ltxv|ltx[\s_\-]?video|hunyuan[\s_\-]?video|cogvideo|mochi|svd_xt|animatediff)', low):
        if not re.search(r'(?:h3_image|minimax_image)', low):
            return True
    return False


def _pick_compatible_clip_and_vae(
    clip_type: str,
    clips: List[str],
    vaes: List[str],
    hint_clip: str = '',
    hint_vae: str = '',
) -> Tuple[str, str]:
    ct = str(clip_type or 'krea2').strip().lower()
    clean_clips = [str(c).strip() for c in (clips or []) if str(c or '').strip() and str(c).strip().lower() != 'none']
    clean_vaes = [str(v).strip() for v in (vaes or []) if str(v or '').strip() and str(v).strip().lower() != 'none']

    def _first_match(pool: List[str], patterns: List[str], exclude: Tuple[str, ...] = ()) -> str:
        for pat in patterns:
            for item in pool:
                low = item.lower()
                if exclude and any(ex in low for ex in exclude):
                    continue
                if re.search(pat, low):
                    return item
        return ''

    chosen_clip = ''
    if hint_clip and hint_clip in clean_clips:
        chosen_clip = hint_clip
    if not chosen_clip:
        if ct in ('krea2', 'minimax_image'):
            chosen_clip = _first_match(clean_clips, [r'qwen.*3.*vl', r'qwen.*vl', r'qwen.*fp8', r'qwen', r't5xxl'], exclude=('umt5', '2560'))
        elif ct == 'qwen_image':
            chosen_clip = _first_match(clean_clips, [r'qwen.*2\.5.*vl', r'qwen.*image', r'qwen.*vl', r'qwen'])
        elif ct == 'flux':
            chosen_clip = _first_match(clean_clips, [r't5xxl.*fp8', r't5xxl', r'clip_l', r'qwen'])
        elif ct == 'moss_image':
            chosen_clip = _first_match(clean_clips, [r'moss', r'qwen.*3', r'qwen'])
        elif ct in ('sdxl', 'pony', 'illustrious'):
            chosen_clip = _first_match(clean_clips, [r'clip_g', r'clip_l', r'sdxl'])
        if not chosen_clip and clean_clips:
            chosen_clip = clean_clips[0]

    chosen_vae = ''
    if hint_vae and hint_vae in clean_vaes:
        chosen_vae = hint_vae
    if not chosen_vae:
        if ct in ('krea2', 'flux'):
            chosen_vae = _first_match(clean_vaes, [r'\bae\.safetensors', r'flux.*vae', r'qwen_image_vae', r'krea.*vae'], exclude=('audio', 'h3', 'minimax', 'wan'))
        elif ct == 'qwen_image':
            chosen_vae = _first_match(clean_vaes, [r'qwen_image_vae', r'qwen.*vae', r'\bae\.safetensors'], exclude=('audio', 'h3', 'minimax'))
        elif ct in ('sdxl', 'pony', 'illustrious'):
            chosen_vae = _first_match(clean_vaes, [r'sdxl.*vae', r'fix.*fp16', r'vae.*sdxl'], exclude=('audio', 'h3', 'minimax', 'wan'))
        elif ct == 'moss_image':
            chosen_vae = _first_match(clean_vaes, [r'moss.*vae', r'qwen_image_vae', r'\bae\.safetensors'], exclude=('audio',))
        if not chosen_vae:
            chosen_vae = _first_match(clean_vaes, [r'\bae\.safetensors', r'qwen_image_vae', r'sdxl.*vae', r'.*'], exclude=('audio', 'h3_audio'))
    return (chosen_clip, chosen_vae)


def discover_best_local_sheet_models(
    current_image_unet: str = '',
    current_vlm: str = '',
) -> Dict[str, Any]:
    """
    Scans local ComfyUI models via EZ [10] Civitai Local Catalog + ComfyUI folder_paths + EZ [02] VLM discovery
    to pick the single BEST installed local ComfyUI Image model (plus compatible CLIP & VAE) for 3-view
    Full-Body Character Sheet generation, and discovers all local VLMs independently.
    """
    def _strip_badge(s: str) -> str:
        out = str(s or '').strip()
        for tag in ('[LOCAL] ', '[CLOUD] ', '[LOCAL]', '[CLOUD]'):
            if out.startswith(tag):
                out = out[len(tag):].strip()
        return out

    cur_img_clean = _strip_badge(current_image_unet)
    cur_vlm_clean = _strip_badge(current_vlm)

    civitai_models: List[Dict[str, Any]] = []
    civitai_resources: List[Dict[str, Any]] = []
    scan_source = 'folder_paths'
    try:
        try:
            from .engine_ez_10_cinematrix_civitai_controller import scan_local_comfyui_assets
        except ImportError:
            from engine_ez_10_cinematrix_civitai_controller import scan_local_comfyui_assets  # type: ignore
        cat = scan_local_comfyui_assets()
        if isinstance(cat, dict):
            civitai_models = list(cat.get('models') or [])
            civitai_resources = list(cat.get('resources') or [])
            scan_source = 'civitai_catalog'
    except Exception:
        pass

    # Collect local CLIPs & VAEs from Civitai catalog + folder_paths / EZ [03]
    clip_list: List[str] = []
    vae_list: List[str] = []
    for res_it in civitai_resources:
        role_r = str(res_it.get('resource_role') or '').upper()
        nm_r = str(res_it.get('name') or '').strip()
        if not nm_r:
            continue
        if role_r == 'CLIP' and nm_r not in clip_list:
            clip_list.append(nm_r)
        elif role_r == 'VAE' and nm_r not in vae_list:
            vae_list.append(nm_r)

    try:
        try:
            from .engine_ez_03_cinematrix_image_lora_splitter import (
                list_dynamic_image_models,
                list_dynamic_clip_encoders,
                list_dynamic_vaes,
            )
        except ImportError:
            from engine_ez_03_cinematrix_image_lora_splitter import (  # type: ignore
                list_dynamic_image_models,
                list_dynamic_clip_encoders,
                list_dynamic_vaes,
            )
        for c_nm in list_dynamic_clip_encoders():
            if c_nm and c_nm != 'None' and c_nm not in clip_list:
                clip_list.append(c_nm)
        for v_nm in list_dynamic_vaes():
            if v_nm and v_nm != 'None' and v_nm not in vae_list:
                vae_list.append(v_nm)
        e03_images = [m for m in list_dynamic_image_models() if m and m != 'None']
    except Exception:
        e03_images = []
        try:
            import folder_paths  # type: ignore
            for fk in ('diffusion_models', 'unet', 'checkpoints', 'unet_gguf'):
                if fk in folder_paths.folder_names_and_paths:
                    e03_images.extend(folder_paths.get_filename_list(fk))
            for fk in ('text_encoders', 'clip', 'clip_gguf'):
                if fk in folder_paths.folder_names_and_paths:
                    for c_nm in folder_paths.get_filename_list(fk):
                        if c_nm not in clip_list:
                            clip_list.append(c_nm)
            if 'vae' in folder_paths.folder_names_and_paths:
                for v_nm in folder_paths.get_filename_list('vae'):
                    if v_nm not in vae_list:
                        vae_list.append(v_nm)
        except Exception:
            pass

    # Merge image models from Civitai catalog (rich metadata + tier optimality) + EZ [03] folder scan
    img_by_name: Dict[str, Dict[str, Any]] = {}
    for m_it in civitai_models:
        nm = str(m_it.get('name') or '').strip()
        if not nm or _is_video_only_model_name(nm):
            continue
        mod_u = str(m_it.get('modality') or '').upper()
        if mod_u == 'VIDEO':
            continue
        clip_t, arch_lbl, clip_skip, prio = _classify_local_sheet_image_arch(nm)
        is_opt = bool(m_it.get('is_optimal_for_tier', False))
        opt_cfg = m_it.get('optimal_settings') if isinstance(m_it.get('optimal_settings'), dict) else {}
        hint_clip = str(opt_cfg.get('recommended_clip') or '').strip()
        hint_vae = str(opt_cfg.get('recommended_vae') or '').strip()
        c_match, v_match = _pick_compatible_clip_and_vae(clip_t, clip_list, vae_list, hint_clip=hint_clip, hint_vae=hint_vae)
        quant_bonus = 8 if any(q in nm.lower() for q in ('convrot', 'int8', 'fp8_scaled', 'fp8')) else (4 if 'bf16' in nm.lower() else 0)
        score = prio + (12 if is_opt else 0) + quant_bonus
        img_by_name[nm] = {
            'name': nm,
            'short_name': str(m_it.get('short_name') or Path(nm).stem),
            'category': str(m_it.get('category') or 'diffusion_models'),
            'arch_label': arch_lbl,
            'clip_type': clip_t,
            'clip_skip': clip_skip,
            'clip_name': c_match,
            'vae_name': v_match,
            'size_mb': float(m_it.get('size_mb') or 0.0),
            'is_optimal': is_opt,
            'tier_badge': str(m_it.get('optimal_tier_badge') or f'{arch_lbl}'),
            'score': score,
            'is_current': bool(cur_img_clean and nm == cur_img_clean),
        }

    for nm in e03_images:
        nm_s = str(nm or '').strip()
        if not nm_s or nm_s in img_by_name or _is_video_only_model_name(nm_s):
            continue
        clip_t, arch_lbl, clip_skip, prio = _classify_local_sheet_image_arch(nm_s)
        c_match, v_match = _pick_compatible_clip_and_vae(clip_t, clip_list, vae_list)
        quant_bonus = 8 if any(q in nm_s.lower() for q in ('convrot', 'int8', 'fp8_scaled', 'fp8')) else 0
        img_by_name[nm_s] = {
            'name': nm_s,
            'short_name': Path(nm_s).stem,
            'category': 'diffusion_models',
            'arch_label': arch_lbl,
            'clip_type': clip_t,
            'clip_skip': clip_skip,
            'clip_name': c_match,
            'vae_name': v_match,
            'size_mb': 0.0,
            'is_optimal': bool(quant_bonus > 0),
            'tier_badge': f'{arch_lbl} (Local)',
            'score': prio + quant_bonus,
            'is_current': bool(cur_img_clean and nm_s == cur_img_clean),
        }

    ranked_images = sorted(
        img_by_name.values(),
        key=lambda d: (
            int(d.get('score', 0)) + (6 if d.get('is_current') and int(d.get('score', 0)) >= 70 else 0),
            float(d.get('size_mb', 0.0)),
            d.get('name', '').lower(),
        ),
        reverse=True,
    )
    recommended_img = ranked_images[0] if ranked_images else None

    # Discover installed local VLMs via EZ [02] + Civitai catalog (independent from ComfyUI image models!)
    vlm_entries: List[Dict[str, Any]] = []
    seen_vlm: set = set()
    for res_it in civitai_resources:
        if str(res_it.get('resource_role') or '').upper() == 'VLM':
            v_nm = str(res_it.get('name') or '').strip()
            if v_nm and v_nm.lower() not in seen_vlm:
                seen_vlm.add(v_nm.lower())
                vlm_entries.append({
                    'name': v_nm,
                    'vision_ready': bool(res_it.get('vision_ready', True)),
                    'mmproj_match': str(res_it.get('mmproj_match') or ''),
                    'is_current': bool(cur_vlm_clean and v_nm == cur_vlm_clean),
                })
    m02 = _import_ez02_timeline_engine()
    if m02 is not None and hasattr(m02, 'discover_dynamic_vlm_models'):
        try:
            for v_nm in m02.discover_dynamic_vlm_models():
                v_s = str(v_nm or '').strip()
                if not v_s or v_s == 'LM_STUDIO_ACTIVE_MODEL' or v_s.lower() in seen_vlm:
                    continue
                seen_vlm.add(v_s.lower())
                vlm_entries.append({
                    'name': v_s,
                    'vision_ready': True,
                    'mmproj_match': '',
                    'is_current': bool(cur_vlm_clean and v_s == cur_vlm_clean),
                })
        except Exception:
            pass
    vlm_entries.sort(key=lambda x: (bool(x.get('vision_ready', True)), bool(x.get('is_current', False)), not str(x.get('name', '')).lower().endswith('.gguf')), reverse=True)
    recommended_vlm = vlm_entries[0]['name'] if vlm_entries else ''

    return {
        'status': 'ok',
        'scan_source': scan_source,
        'image_models': ranked_images[:30],
        'recommended_image_model': recommended_img,
        'clips': clip_list[:30],
        'vaes': vae_list[:30],
        'local_vlms': vlm_entries[:15],
        'recommended_vlm': recommended_vlm,
        'has_local_image_models': bool(ranked_images),
        'has_local_vlm': bool(vlm_entries),
    }


def caption_character_from_slot1_vlm(
    image_name: str,
    outfit_image_name: str = '',
    project_id: str = '',
    char_id: str = 'char_1',
    display_label: str = '',
    existing_prompt: str = '',
    vlm_model_name: str = '',
    lm_studio_endpoint: str = '',
    allow_vlm_vision: bool = True,
    synthesize_closeup_outfit: bool = True,
    vlm_runner=None,
    input_base_dir: str = '',
    base_dir: str = '',
) -> Dict[str, Any]:
    """
    Runs EZ [02]'s forensic VLM Character Continuity Inspector directly on EZ [13] Slot 1
    (and optional Slot 3 outfit reference) to lock HAIR, EYES, ACCESSORIES, ART_STYLE,
    FRAMING, and a full-body OUTFIT (synthesizing a coherent full-body wardrobe when Slot 1
    is a tight close-up portrait). Persists the locked caption into Character Bank (`manifest.json`)
    and returns 3 ready-to-run full-body sheet prompts.
    Always succeeds cleanly even if no VLM is active — ComfyUI image generation never depends on VLM!
    """
    clean_img = str(image_name or '').strip()
    img_path = _resolve_sequencer_image_candidate(clean_img, input_base_dir=input_base_dir, base_dir=base_dir)
    if img_path is None:
        return {'status': 'error', 'message': f'Slot 1 / character image not found: {clean_img or "(empty)"}'}

    outfit_path = (
        _resolve_sequencer_image_candidate(outfit_image_name, input_base_dir=input_base_dir, base_dir=base_dir)
        if str(outfit_image_name or '').strip()
        else None
    )

    try:
        from PIL import Image, ImageOps
        with Image.open(str(img_path)) as im1:
            pil_r2 = ImageOps.exif_transpose(im1).convert('RGB')
        b64_r2 = _encode_pil_image_to_data_url(pil_r2)
        pil_r3 = None
        b64_r3 = ''
        if outfit_path is not None:
            with Image.open(str(outfit_path)) as im2:
                pil_r3 = ImageOps.exif_transpose(im2).convert('RGB')
            b64_r3 = _encode_pil_image_to_data_url(pil_r3)
    except Exception as exc:
        return {'status': 'error', 'message': f'Failed to decode image {img_path.name}: {exc}'}

    sheet: Dict[str, Any] = {}
    eff_vlm_name = str(vlm_model_name or '').strip()
    for _vt in ('[LOCAL] ', '[CLOUD] ', '[LOCAL]', '[CLOUD]'):
        if eff_vlm_name.startswith(_vt):
            eff_vlm_name = eff_vlm_name[len(_vt):].strip()
    vlm_warning = ''
    try:
        try:
            from .engine_ez_02_cinematrix_qwenvl_timeline import (
                extract_or_resolve_character_identity_sheet,
                discover_dynamic_vlm_models,
                _is_explicit_lm_studio_model_selection,
            )
        except ImportError:
            from engine_ez_02_cinematrix_qwenvl_timeline import (  # type: ignore
                extract_or_resolve_character_identity_sheet,
                discover_dynamic_vlm_models,
                _is_explicit_lm_studio_model_selection,
            )

        # Auto-discover best local VLM via EZ [02] scanner if caller left it blank
        if not eff_vlm_name or eff_vlm_name.lower() == 'none':
            try:
                dyn_vlms = [v for v in discover_dynamic_vlm_models() if not _is_explicit_lm_studio_model_selection(v)]
                if dyn_vlms:
                    eff_vlm_name = dyn_vlms[0]
            except Exception:
                pass

        sheet = extract_or_resolve_character_identity_sheet(
            pil_r2=pil_r2,
            b64_r2_url=b64_r2,
            pil_r3=pil_r3,
            b64_r3_url=b64_r3,
            refpack_prompt_hint='',
            user_scene_input=str(existing_prompt or '').strip(),
            vlm_model_name=eff_vlm_name,
            lm_studio_endpoint=str(lm_studio_endpoint or '').strip(),
            compiler_seed=42,
            keep_vlm_hot=False,
            allow_vlm_vision=bool(allow_vlm_vision),
            vlm_runner=vlm_runner,
            synthesize_closeup_outfit=bool(synthesize_closeup_outfit),
        )
    except Exception as _vlm_err:
        vlm_warning = str(_vlm_err)
        _ez_diag_warn('caption_character_from_slot1_vlm:vlm_sheet', _vlm_err)
        sheet = {}

    # Deterministic prompt + Slot 1 visual heuristic fallback so caption is NEVER empty
    if not str(sheet.get('summary') or '').strip():
        prof = _extract_character_continuity_profile(str(existing_prompt or ''))
        w_img, h_img = pil_r2.size
        has_cu_text = bool(re.search(
            r'(?i)\b(?:close[-\s]?up|portrait|headshot|face\s+does\s+not\s+fully\s+fit)\b',
            str(existing_prompt or ''),
        ))
        inferred_framing = 'close_up' if (has_cu_text or (w_img > 0 and h_img > 0 and abs(w_img - h_img) / float(max(w_img, h_img)) < 0.35)) else 'upper_body'
        eff_outfit = str(prof.get('wardrobe_anchor') or '').strip()
        if synthesize_closeup_outfit and (not eff_outfit or 'collar' in eff_outfit.lower()):
            collar_prefix = f'{eff_outfit} paired with ' if eff_outfit else ''
            eff_outfit = f'{collar_prefix}a fitted matte black high-collar jacket over a dark charcoal top, dark fitted jeans, and matte black ankle boots'
        hair_fb = str(prof.get('hair_anchor') or '').strip()
        ident_fb = str(prof.get('identity_anchor') or '').strip()
        style_fb = str(prof.get('art_style_anchor') or '').strip() or 'photorealistic live-action 35mm cinema still'
        src_tag = 'scene_prompt_caption' if (hair_fb or ident_fb or prof.get('wardrobe_anchor')) else 'visual_baseline'
        sheet = {
            'hair_style': hair_fb,
            'eye_color': '',
            'accessories': ident_fb,
            'base_outfit': eff_outfit,
            'full_body_outfit': eff_outfit,
            'art_style': style_fb,
            'framing': inferred_framing,
            'is_closeup': bool(inferred_framing == 'close_up'),
            'source': src_tag,
        }
        parts_fb = []
        if sheet['hair_style']:
            parts_fb.append(f"hair: {sheet['hair_style']}")
        if sheet['accessories']:
            parts_fb.append(f"identity: {sheet['accessories']}")
        if sheet['full_body_outfit']:
            parts_fb.append(f"outfit: {sheet['full_body_outfit']}")
        if sheet['art_style']:
            parts_fb.append(f"style: {sheet['art_style']}")
        sheet['summary'] = '; '.join(parts_fb) or f"consistent character matching Slot 1 anchor; outfit: {eff_outfit}; style: {style_fb}"

    appearance_note = str(sheet.get('summary') or '').strip()[:640]
    cid = normalize_character_id(char_id or 'char_1')
    sheet_prompts = _build_full_body_sheet_prompts_from_sheet(
        sheet,
        display_label=display_label or f"Character {cid.split('_')[-1]}",
        scene1_prompt=existing_prompt,
    )

    updated_bank = None
    clean_pid = str(project_id or '').strip()
    if clean_pid:
        try:
            proj_dir, manifest = load_or_init_project_manifest(clean_pid, base_dir=base_dir)
            bank = manifest.get('character_bank') if isinstance(manifest.get('character_bank'), dict) else {}
            prev = bank.get(cid) if isinstance(bank.get(cid), dict) else {}
            bank[cid] = {
                **prev,
                'char_id': cid,
                'display_label': str(display_label or prev.get('display_label') or f"Character {cid.split('_')[-1]}").strip()[:80],
                'appearance_note': appearance_note,
                'hair_lock': str(sheet.get('hair_style') or '').strip()[:140],
                'outfit_lock': str(sheet.get('full_body_outfit') or sheet.get('base_outfit') or '').strip()[:220],
                'art_style_lock': str(sheet.get('art_style') or '').strip()[:120],
                'framing_type': str(sheet.get('framing') or '').strip()[:32],
                'is_closeup': bool(sheet.get('is_closeup', False)),
                'vlm_caption_source': str(sheet.get('source') or 'vlm_vision'),
                'updated_at': datetime.now().isoformat(timespec='seconds'),
            }
            manifest['character_bank'] = bank
            manifest['updated_at'] = datetime.now().isoformat(timespec='seconds')
            (proj_dir / 'manifest.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding='utf-8')
            updated_bank = _sanitize_character_bank_for_client(bank, is_freemium=False)
        except Exception as _save_err:
            _ez_diag_warn('caption_character_from_slot1_vlm:save', _save_err)

    out_res: Dict[str, Any] = {
        'status': 'ok',
        'char_id': cid,
        'image_name': img_path.name,
        'appearance_note': appearance_note,
        'summary': appearance_note,
        'hair_style': str(sheet.get('hair_style') or ''),
        'eye_color': str(sheet.get('eye_color') or ''),
        'accessories': str(sheet.get('accessories') or ''),
        'base_outfit': str(sheet.get('base_outfit') or ''),
        'full_body_outfit': str(sheet.get('full_body_outfit') or sheet.get('base_outfit') or ''),
        'art_style': str(sheet.get('art_style') or ''),
        'framing': str(sheet.get('framing') or ''),
        'is_closeup': bool(sheet.get('is_closeup', False)),
        'source': str(sheet.get('source') or 'vlm_vision'),
        'vlm_used': str(sheet.get('source') or '') in ('vlm_vision', 'cache_hit'),
        'vlm_model_resolved': eff_vlm_name,
        'vlm_warning': vlm_warning,
        'sheet_prompts': sheet_prompts,
    }
    if updated_bank is not None:
        out_res['character_bank'] = updated_bank
    return out_res


def build_character_sheet_refpack_and_lora(
    slot1_image_name: str,
    sheet_images: Optional[List[Dict[str, Any]]] = None,
    pack_name: str = 'hero_fullbody_sheet_pack',
    project_id: str = '',
    char_id: str = 'char_1',
    display_label: str = '',
    appearance_note: str = '',
    hair_lock: str = '',
    outfit_lock: str = '',
    art_style_lock: str = '',
    framing_type: str = '',
    vae_name: str = '',
    default_strength: float = 1.0,
    default_copies: int = 2,
    export_lora_dataset: bool = False,
    lora_trigger_word: str = '',
    lora_dataset_root: str = '',
    input_base_dir: str = '',
    base_dir: str = '',
    models_root=None,
    vae_override=None,
) -> Dict[str, Any]:
    """
    Encodes Slot 1 + Full-Body Multi-Angle Character Sheet images (`front_full`,
    `three_quarter_outfit`, `profile_full`) into a single Multi-Slot MiniMax-H3 Hero RefPack
    containing BOTH `character` AND `outfit` latent slots + locked `prompt_hint`.
    Optionally exports the complete paired PNG + `.txt` LoRA training dataset directly into
    `RAW_SAMPLE_DROPS/<character_slug>/` for 1-click Character LoRA training in Model Foundry.
    """
    cid = normalize_character_id(char_id or 'char_1')
    clean_pid = str(project_id or '').strip()

    slot1_path = _resolve_sequencer_image_candidate(slot1_image_name, input_base_dir=input_base_dir, base_dir=base_dir)
    if slot1_path is None:
        return {'status': 'error', 'message': f'Slot 1 anchor image not found: {slot1_image_name or "(empty)"}'}

    # Normalize sheet view entries
    resolved_views: List[Dict[str, Any]] = [
        {
            'view_key': 'slot1_identity',
            'role': 'character',
            'label': 'character_1',
            'caption_prefix': 'close-up portrait identity anchor',
            'path': slot1_path,
        }
    ]
    role_plan = {
        'front_full': ('outfit', 'outfit_1', 'full-body front-facing standing reference view, head-to-toe'),
        'three_quarter_outfit': ('outfit', 'outfit_2', 'full-body three-quarter wardrobe reference view, head-to-toe'),
        'profile_full': ('character', 'character_2', 'full-body side-profile and hair-length reference view, head-to-toe'),
    }
    raw_sheet_list = sheet_images if isinstance(sheet_images, list) else []
    for idx_v, item in enumerate(raw_sheet_list):
        if isinstance(item, str):
            v_key = ('front_full', 'three_quarter_outfit', 'profile_full')[min(idx_v, 2)]
            v_ref = item
        elif isinstance(item, dict):
            v_key = str(item.get('view_key') or item.get('key') or f'view_{idx_v + 1}').strip().lower()
            v_ref = str(item.get('image_name') or item.get('path') or item.get('filename') or '').strip()
        else:
            continue
        vp = _resolve_sequencer_image_candidate(v_ref, input_base_dir=input_base_dir, base_dir=base_dir)
        if vp is None:
            continue
        r_role, r_lbl, r_cap = role_plan.get(
            v_key,
            ('outfit' if idx_v == 0 else 'character', f'sheet_{idx_v + 1}', f'full-body character reference view ({v_key})'),
        )
        resolved_views.append({
            'view_key': v_key,
            'role': r_role,
            'label': r_lbl,
            'caption_prefix': r_cap,
            'path': vp,
        })

    # Copy sheet views into the project folder so previews stay permanently accessible
    saved_sheet_views: Dict[str, str] = {}
    proj_dir: Optional[Path] = None
    manifest: Dict[str, Any] = {}
    if clean_pid:
        proj_dir, manifest = load_or_init_project_manifest(clean_pid, base_dir=base_dir)
        sheet_dir = (proj_dir / 'character_sheets' / cid).resolve()
        sheet_dir.mkdir(parents=True, exist_ok=True)
        for idx_s, v in enumerate(resolved_views, start=1):
            dst_view = sheet_dir / f"{idx_s:02d}_{re.sub(r'[^a-zA-Z0-9_-]+', '_', v['view_key'])}.png"
            try:
                from PIL import Image, ImageOps
                with Image.open(str(v['path'])) as im_cp:
                    ImageOps.exif_transpose(im_cp).convert('RGB').save(str(dst_view), format='PNG')
                saved_sheet_views[v['view_key']] = str(dst_view)
            except Exception:
                shutil.copy2(str(v['path']), str(dst_view))
                saved_sheet_views[v['view_key']] = str(dst_view)

    # Encode Multi-Slot RefPack (character + outfit) if torch/H3 VAE is available
    clean_note = str(appearance_note or '').strip()[:640]
    refpack_fname = ''
    refpack_path = ''
    refpack_preview = ''
    refpack_roles: List[str] = []
    refpack_error = ''

    try:
        import numpy as np
        import torch
        from PIL import Image, ImageOps
        slots_payload: List[Dict[str, Any]] = []
        for v in resolved_views[:5]:
            with Image.open(str(v['path'])) as im_enc:
                im_rgb = ImageOps.exif_transpose(im_enc).convert('RGB')
                arr = np.asarray(im_rgb, dtype=np.float32) / 255.0
            t_img = torch.from_numpy(arr).unsqueeze(0)
            slots_payload.append({
                'role': v['role'],
                'label': v['label'],
                'image': t_img,
            })

        video_vae = vae_override
        loaded_temp_vae = False
        if video_vae is None:
            import folder_paths  # type: ignore
            cand_vae = str(vae_name or '').strip()
            for v_tag in ('[LOCAL] ', '[CLOUD] '):
                if v_tag in cand_vae:
                    cand_vae = cand_vae.replace(v_tag, '').strip()
            v_vae_path = folder_paths.get_full_path('vae', cand_vae) if cand_vae and cand_vae.lower() != 'none' else None
            if not v_vae_path:
                all_vaes = list(folder_paths.get_filename_list('vae') or [])
                preferred = [
                    vn for vn in all_vaes
                    if ('h3' in vn.lower() or 'minimax' in vn.lower()) and 'audio' not in vn.lower() and 'int8' not in vn.lower()
                ] or [
                    vn for vn in all_vaes
                    if ('h3' in vn.lower() or 'minimax' in vn.lower()) and 'audio' not in vn.lower()
                ]
                if preferred:
                    cand_vae = preferred[0]
                    v_vae_path = folder_paths.get_full_path('vae', cand_vae)
            if not v_vae_path:
                raise RuntimeError('MiniMax-H3 Video VAE not found in models/vae/')
            try:
                from .engine_ez_05_cinematrix_video_lora_stack import _load_video_vae_convrot_safe
                video_vae = _load_video_vae_convrot_safe(v_vae_path)
                loaded_temp_vae = True
            except Exception:
                import comfy.sd  # type: ignore
                import comfy.utils  # type: ignore
                sd_obj = comfy.utils.load_torch_file(str(v_vae_path), return_metadata=True)
                sd_w, sd_m = sd_obj if isinstance(sd_obj, tuple) and len(sd_obj) == 2 else (sd_obj, None)
                try:
                    video_vae = comfy.sd.VAE(sd=sd_w, metadata=sd_m)
                except TypeError:
                    video_vae = comfy.sd.VAE(sd=sd_w)
                loaded_temp_vae = True

        try:
            try:
                from .engine_ez_h3_refpack import build_and_save_h3_refpack
            except ImportError:
                from engine_ez_h3_refpack import build_and_save_h3_refpack  # type: ignore
            safe_pack = sanitize_project_id(pack_name or f'{clean_pid or "hero"}_{cid}_fullbody_pack')
            res_rp = build_and_save_h3_refpack(
                vae=video_vae,
                pack_name=safe_pack,
                slots=slots_payload,
                prompt_hint=clean_note,
                default_strength=max(0.0, min(1.5, float(default_strength if default_strength is not None else 1.0))),
                default_copies=max(1, min(4, int(default_copies or 2))),
                step_curve='constant',
                overwrite=True,
                arch='minimax_h3',
                models_root=models_root,
            )
            if res_rp.get('saved'):
                refpack_fname = str(res_rp.get('filename') or Path(str(res_rp.get('path') or '')).name).strip()
                refpack_path = str(res_rp.get('path') or '')
                refpack_preview = str(res_rp.get('preview_path') or '')
                refpack_roles = list(res_rp.get('roles') or [s['role'] for s in slots_payload])
            else:
                refpack_error = str(res_rp.get('error') or 'RefPack encoding returned saved=False')
        finally:
            if loaded_temp_vae:
                try:
                    del video_vae
                except Exception:
                    pass
                try:
                    import gc
                    gc.collect()
                    if torch.cuda.is_available():
                        torch.cuda.empty_cache()
                except Exception:
                    pass
    except Exception as exc:
        refpack_error = str(exc)

    # Optional LoRA dataset export -> RAW_SAMPLE_DROPS/<slug>/ with paired .png + .txt captions
    lora_export_dir = ''
    lora_exported_files: List[str] = []
    if export_lora_dataset:
        try:
            from PIL import Image, ImageOps
            raw_drops_root = _resolve_lora_dataset_export_root(
                explicit_root=lora_dataset_root,
                project_dir=proj_dir,
            )
            base_slug = re.sub(
                r'[^a-zA-Z0-9_-]+',
                '_',
                str(lora_trigger_word or display_label or pack_name or f'{clean_pid}_{cid}').strip().lower(),
            ).strip('_-') or f'{cid}_character'
            target_dir = (raw_drops_root / f'ez_seq_{base_slug}').resolve()
            target_dir.mkdir(parents=True, exist_ok=True)
            trigger_tok = str(lora_trigger_word or base_slug).strip()
            for idx_l, v in enumerate(resolved_views, start=1):
                stem = f"{idx_l:02d}_{re.sub(r'[^a-zA-Z0-9_-]+', '_', v['view_key'])}"
                dst_png = target_dir / f'{stem}.png'
                dst_txt = target_dir / f'{stem}.txt'
                with Image.open(str(v['path'])) as im_l:
                    ImageOps.exif_transpose(im_l).convert('RGB').save(str(dst_png), format='PNG')
                cap_parts = [p for p in (trigger_tok, v['caption_prefix'], clean_note) if p]
                dst_txt.write_text(', '.join(cap_parts), encoding='utf-8')
                lora_exported_files.append(dst_png.name)
            manifest_lora = {
                'schema': 'EZ_SEQUENCER_LORA_DATASET_V1',
                'created_at': datetime.now().isoformat(timespec='seconds'),
                'project_id': clean_pid,
                'char_id': cid,
                'trigger_word': trigger_tok,
                'appearance_note': clean_note,
                'hair_lock': str(hair_lock or ''),
                'outfit_lock': str(outfit_lock or ''),
                'art_style_lock': str(art_style_lock or ''),
                'refpack_file': refpack_fname,
                'images': lora_exported_files,
            }
            (target_dir / 'dataset_manifest.json').write_text(
                json.dumps(manifest_lora, indent=2, ensure_ascii=False),
                encoding='utf-8',
            )
            lora_export_dir = str(target_dir)
        except Exception as _lora_err:
            _ez_diag_warn('build_character_sheet_refpack_and_lora:lora_export', _lora_err)

    if not refpack_fname and not lora_export_dir:
        return {
            'status': 'error',
            'message': refpack_error or 'Failed to encode Multi-Slot RefPack.',
        }

    refpacks = discover_available_refpacks_for_sequencer()
    if refpack_fname and refpack_fname not in refpacks:
        refpacks.append(refpack_fname)

    updated_bank = None
    if clean_pid and proj_dir is not None:
        try:
            bank = manifest.get('character_bank') if isinstance(manifest.get('character_bank'), dict) else {}
            prev = bank.get(cid) if isinstance(bank.get(cid), dict) else {}
            bank[cid] = {
                **prev,
                'char_id': cid,
                'display_label': str(display_label or prev.get('display_label') or f"Character {cid.split('_')[-1]}").strip()[:80],
                'appearance_note': str(clean_note or prev.get('appearance_note') or ''),
                'hair_lock': str(hair_lock or prev.get('hair_lock') or ''),
                'outfit_lock': str(outfit_lock or prev.get('outfit_lock') or ''),
                'art_style_lock': str(art_style_lock or prev.get('art_style_lock') or ''),
                'framing_type': str(framing_type or prev.get('framing_type') or 'full_body'),
                'is_closeup': False if len(resolved_views) >= 2 else bool(prev.get('is_closeup', False)),
                'refpack_file': refpack_fname or str(prev.get('refpack_file') or ''),
                'sheet_views': saved_sheet_views or (prev.get('sheet_views') if isinstance(prev.get('sheet_views'), dict) else {}),
                'lora_dataset_dir': lora_export_dir or str(prev.get('lora_dataset_dir') or ''),
                'updated_at': datetime.now().isoformat(timespec='seconds'),
            }
            manifest['character_bank'] = bank
            manifest['updated_at'] = datetime.now().isoformat(timespec='seconds')
            (proj_dir / 'manifest.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding='utf-8')
            updated_bank = _sanitize_character_bank_for_client(bank, is_freemium=False)
        except Exception as _save_err2:
            _ez_diag_warn('build_character_sheet_refpack_and_lora:save', _save_err2)

    out_payload: Dict[str, Any] = {
        'status': 'ok',
        'filename': refpack_fname,
        'path': refpack_path,
        'preview_path': refpack_preview,
        'roles': refpack_roles,
        'slot_count': len(resolved_views),
        'sheet_views': saved_sheet_views,
        'refpacks': refpacks,
        'lora_dataset_dir': lora_export_dir,
        'lora_exported_files': lora_exported_files,
        'refpack_warning': refpack_error if (refpack_error and lora_export_dir) else '',
    }
    if updated_bank is not None:
        out_payload['character_bank'] = updated_bank
    return out_payload


def register_multi_prompt_promptserver_routes() -> None:
    try:
        from aiohttp import web
        from server import PromptServer
        if getattr(PromptServer, 'instance', None) is None:
            return
        _this_is_freemium = bool(is_sequencer_freemium_runtime())
        if not _this_is_freemium:
            setattr(PromptServer.instance, '_ez_cinematrix_pro_runtime_loaded', True)
        _existing_owner = str(getattr(PromptServer.instance, '_ez_multi_prompt_routes_owner', '') or '').strip().lower()
        _already_bound = bool(getattr(PromptServer.instance, '_ez_multi_prompt_routes_bound', False))
        if _already_bound:
            if _this_is_freemium or _existing_owner == 'pro':
                return
            try:
                _route_items = getattr(PromptServer.instance.routes, '_items', None)
                if isinstance(_route_items, list):
                    _route_items[:] = [
                        _it for _it in _route_items
                        if not str(getattr(_it, 'path', '') or '').startswith('/ez_cinematrix/multi_prompt/')
                    ]
            except Exception:
                pass
        setattr(PromptServer.instance, '_ez_multi_prompt_routes_bound', True)
        setattr(PromptServer.instance, '_ez_multi_prompt_routes_owner', 'freemium' if _this_is_freemium else 'pro')

        def _resolve_route_is_freemium(req_ed: str) -> bool:
            if str(req_ed or '').strip().lower() == 'freemium':
                return True
            if bool(getattr(PromptServer.instance, '_ez_cinematrix_pro_runtime_loaded', False)):
                return False
            return bool(is_sequencer_freemium_runtime())

        @PromptServer.instance.routes.get('/ez_cinematrix/multi_prompt/refpacks')
        async def _ez_mp_refpacks_route(request):
            try:
                return web.json_response({'status': 'ok', 'refpacks': discover_available_refpacks_for_sequencer()})
            except Exception as exc:
                return web.json_response({'status': 'error', 'message': str(exc)}, status=500)

        @PromptServer.instance.routes.get('/ez_cinematrix/multi_prompt/audio_files')
        async def _ez_mp_audio_files_route(request):
            try:
                return web.json_response({'status': 'ok', 'audio_files': discover_available_audio_loops_for_sequencer()})
            except Exception as exc:
                return web.json_response({'status': 'error', 'message': str(exc)}, status=500)

        @PromptServer.instance.routes.post('/ez_cinematrix/multi_prompt/resolve_suno_bgm')
        async def _ez_mp_resolve_suno_bgm_route(request):
            try:
                import asyncio
                body = await request.json()
                loop = asyncio.get_running_loop()
                res = await loop.run_in_executor(
                    None,
                    lambda: resolve_sequencer_node12_bgm(
                        source_mode=str(body.get('source_mode') or ''),
                        custom_audio_path=str(body.get('custom_audio_path') or ''),
                        local_audio_file=str(body.get('local_audio_file') or ''),
                        local_audio_folder=str(body.get('local_audio_folder') or ''),
                        suno_song_url_or_id=str(body.get('suno_song_url_or_id') or ''),
                        suno_api_base_url=str(body.get('suno_api_base_url') or ''),
                        suno_api_key=str(body.get('suno_api_key') or ''),
                        song_style_tags=str(body.get('song_style_tags') or ''),
                        lyrics_or_prompt=str(body.get('lyrics_or_prompt') or ''),
                        instrumental_only=bool(body.get('instrumental_only', True)),
                        acestep_backend_mode=str(body.get('acestep_backend_mode') or ''),
                        acestep_checkpoint=str(body.get('acestep_checkpoint') or ''),
                        acestep_lora_name=str(body.get('acestep_lora_name') or ''),
                        acestep_lora_strength=float(body.get('acestep_lora_strength') if body.get('acestep_lora_strength') is not None else 0.85),
                        custom_duration_sec=float(body.get('custom_duration_sec') or 30.0),
                    ),
                )
                return web.json_response(res)
            except Exception as exc:
                return web.json_response({'status': 'error', 'audio_path': '', 'message': str(exc)}, status=500)

        @PromptServer.instance.routes.post('/ez_cinematrix/multi_prompt/build_hero_refpack')
        async def _ez_mp_build_hero_refpack_route(request):
            try:
                import asyncio
                body = await request.json()
                loop = asyncio.get_running_loop()
                res = await loop.run_in_executor(
                    None,
                    lambda: build_hero_refpack_from_input_image(
                        image_name=str(body.get('image_name') or ''),
                        pack_name=str(body.get('pack_name') or 'hero_character_pack'),
                        vae_name=str(body.get('vae_name') or ''),
                        prompt_hint=str(body.get('prompt_hint') or ''),
                        default_strength=float(body.get('default_strength') if body.get('default_strength') is not None else 1.0),
                        default_copies=int(body.get('default_copies') or 2),
                        role=str(body.get('role') or 'character'),
                        allow_manual_pin=bool(body.get('allow_manual_pin', False)),
                        project_id=str(body.get('project_id') or ''),
                        char_id=str(body.get('char_id') or ''),
                    ),
                )
                status_code = 200 if res.get('status') == 'ok' else 400
                return web.json_response(res, status=status_code)
            except Exception as exc:
                return web.json_response({'status': 'error', 'message': str(exc)}, status=500)

        @PromptServer.instance.routes.get('/ez_cinematrix/multi_prompt/discover_sheet_models')
        @PromptServer.instance.routes.post('/ez_cinematrix/multi_prompt/discover_sheet_models')
        async def _ez_mp_discover_sheet_models_route(request):
            try:
                import asyncio
                cur_img = str(request.query.get('current_image_unet') or '').strip()
                cur_vlm = str(request.query.get('current_vlm') or '').strip()
                if request.method == 'POST':
                    try:
                        body = await request.json()
                        cur_img = str(body.get('current_image_unet') or cur_img).strip()
                        cur_vlm = str(body.get('current_vlm') or cur_vlm).strip()
                    except Exception:
                        pass
                loop = asyncio.get_running_loop()
                res = await loop.run_in_executor(
                    None,
                    lambda: discover_best_local_sheet_models(
                        current_image_unet=cur_img,
                        current_vlm=cur_vlm,
                    ),
                )
                return web.json_response(res)
            except Exception as exc:
                return web.json_response({'status': 'error', 'message': str(exc)}, status=500)

        @PromptServer.instance.routes.post('/ez_cinematrix/multi_prompt/caption_character_sheet')
        async def _ez_mp_caption_character_sheet_route(request):
            try:
                import asyncio
                body = await request.json()
                loop = asyncio.get_running_loop()
                res = await loop.run_in_executor(
                    None,
                    lambda: caption_character_from_slot1_vlm(
                        image_name=str(body.get('image_name') or ''),
                        outfit_image_name=str(body.get('outfit_image_name') or ''),
                        project_id=str(body.get('project_id') or ''),
                        char_id=str(body.get('char_id') or 'char_1'),
                        display_label=str(body.get('display_label') or ''),
                        existing_prompt=str(body.get('existing_prompt') or ''),
                        vlm_model_name=str(body.get('vlm_model_name') or ''),
                        lm_studio_endpoint=str(body.get('lm_studio_endpoint') or ''),
                        allow_vlm_vision=bool(body.get('allow_vlm_vision', True)),
                        synthesize_closeup_outfit=bool(body.get('synthesize_closeup_outfit', True)),
                    ),
                )
                status_code = 200 if res.get('status') == 'ok' else 400
                return web.json_response(res, status=status_code)
            except Exception as exc:
                return web.json_response({'status': 'error', 'message': str(exc)}, status=500)

        @PromptServer.instance.routes.post('/ez_cinematrix/multi_prompt/build_character_sheet_refpack')
        async def _ez_mp_build_character_sheet_refpack_route(request):
            try:
                import asyncio
                body = await request.json()
                loop = asyncio.get_running_loop()
                res = await loop.run_in_executor(
                    None,
                    lambda: build_character_sheet_refpack_and_lora(
                        slot1_image_name=str(body.get('slot1_image_name') or body.get('image_name') or ''),
                        sheet_images=body.get('sheet_images') if isinstance(body.get('sheet_images'), list) else [],
                        pack_name=str(body.get('pack_name') or 'hero_fullbody_sheet_pack'),
                        project_id=str(body.get('project_id') or ''),
                        char_id=str(body.get('char_id') or 'char_1'),
                        display_label=str(body.get('display_label') or ''),
                        appearance_note=str(body.get('appearance_note') or ''),
                        hair_lock=str(body.get('hair_lock') or ''),
                        outfit_lock=str(body.get('outfit_lock') or ''),
                        art_style_lock=str(body.get('art_style_lock') or ''),
                        framing_type=str(body.get('framing_type') or ''),
                        vae_name=str(body.get('vae_name') or ''),
                        default_strength=float(body.get('default_strength') if body.get('default_strength') is not None else 1.0),
                        default_copies=int(body.get('default_copies') or 2),
                        export_lora_dataset=bool(body.get('export_lora_dataset', False)),
                        lora_trigger_word=str(body.get('lora_trigger_word') or ''),
                        lora_dataset_root=str(body.get('lora_dataset_root') or ''),
                    ),
                )
                status_code = 200 if res.get('status') == 'ok' else 400
                return web.json_response(res, status=status_code)
            except Exception as exc:
                return web.json_response({'status': 'error', 'message': str(exc)}, status=500)

        @PromptServer.instance.routes.get('/ez_cinematrix/multi_prompt/character_sheet/preview')
        async def _ez_mp_character_sheet_preview_route(request):
            try:
                pid = str(request.query.get('project_id') or '').strip()
                cid = normalize_character_id(request.query.get('char_id') or 'char_1')
                vkey = str(request.query.get('view_key') or '').strip().lower()
                if not pid or not vkey:
                    return web.Response(status=400, text='project_id and view_key required')
                _, manifest = load_or_init_project_manifest(pid)
                bank = manifest.get('character_bank') if isinstance(manifest.get('character_bank'), dict) else {}
                entry = bank.get(cid) if isinstance(bank.get(cid), dict) else {}
                views = entry.get('sheet_views') if isinstance(entry.get('sheet_views'), dict) else {}
                raw_p = str(views.get(vkey) or '').strip()
                safe_p = _validate_confined_media_path(raw_p)
                if not safe_p or not Path(safe_p).is_file():
                    return web.Response(status=404, text='sheet view not found')
                return web.FileResponse(
                    path=safe_p,
                    headers={'Cache-Control': 'no-store, no-cache, must-revalidate, max-age=0'},
                )
            except Exception as exc:
                return web.Response(status=500, text=str(exc))

        @PromptServer.instance.routes.post('/ez_cinematrix/multi_prompt/parse_text')
        async def _ez_mp_parse_text_route(request):
            try:
                body = await request.json()
                cards = split_text_to_scene_cards(
                    raw_text=str(body.get('text') or ''),
                    mode=str(body.get('mode') or 'video_movie'),
                    default_duration_sec=float(body.get('default_duration_sec') or 10.0),
                    default_refpack=str(body.get('default_refpack') or 'Follow [13]'),
                    continuity_strategy=str(body.get('continuity_strategy') or 'auto_location'),
                )
                return web.json_response({'status': 'ok', 'scenes': cards})
            except Exception as exc:
                return web.json_response({'status': 'error', 'message': str(exc)}, status=500)

        @PromptServer.instance.routes.post('/ez_cinematrix/multi_prompt/record_checkpoint')
        async def _ez_mp_record_checkpoint_route(request):
            try:
                body = await request.json()
                req_ed = str(body.get('edition') or '').strip().lower()
                free_override = _resolve_route_is_freemium(req_ed)
                res = record_scene_checkpoint(
                    project_id=str(body.get('project_id') or ''),
                    scene_id=str(body.get('scene_id') or ''),
                    scene_index=int(body.get('scene_index') or 1),
                    prompt=str(body.get('prompt') or ''),
                    video_path=str(body.get('video_path') or ''),
                    image_path=str(body.get('image_path') or ''),
                    last_frame_path=str(body.get('last_frame_path') or ''),
                    refpack_file=str(body.get('refpack_file') or ''),
                    continuity_mode=str(body.get('continuity_mode') or ''),
                    duration_sec=float(body.get('duration_sec') or 0.0),
                    seed=int(body.get('seed') or 0),
                    character_frames=body.get('character_frames') if isinstance(body.get('character_frames'), dict) else None,
                    active_characters=body.get('active_characters') if isinstance(body.get('active_characters'), list) else None,
                    seed_slot2_image_path=str(body.get('seed_slot2_image_path') or ''),
                    is_freemium=free_override,
                )
                return web.json_response(res)
            except Exception as exc:
                return web.json_response({'status': 'error', 'message': str(exc)}, status=500)

        @PromptServer.instance.routes.get('/ez_cinematrix/multi_prompt/character_bank')
        async def _ez_mp_character_bank_get_route(request):
            try:
                pid = str(request.query.get('project_id') or '').strip()
                if not pid:
                    return web.json_response({'status': 'error', 'message': 'project_id required'}, status=400)
                req_ed = str(request.query.get('edition') or '').strip().lower()
                free_override = _resolve_route_is_freemium(req_ed)
                res = get_project_character_bank(pid, is_freemium=free_override)
                return web.json_response(res)
            except Exception as exc:
                return web.json_response({'status': 'error', 'message': str(exc)}, status=500)

        @PromptServer.instance.routes.post('/ez_cinematrix/multi_prompt/character_bank/pin')
        async def _ez_mp_character_bank_pin_route(request):
            try:
                body = await request.json()
                req_ed = str(body.get('edition') or '').strip().lower()
                free_override = _resolve_route_is_freemium(req_ed)
                res = set_character_bank_pin(
                    project_id=str(body.get('project_id') or ''),
                    char_id=str(body.get('char_id') or 'char_1'),
                    pinned=bool(body.get('pinned', True)),
                    is_freemium=free_override,
                )
                code = 403 if res.get('pro_required') else (200 if res.get('status') == 'ok' else 400)
                return web.json_response(res, status=code)
            except Exception as exc:
                return web.json_response({'status': 'error', 'message': str(exc)}, status=500)

        @PromptServer.instance.routes.post('/ez_cinematrix/multi_prompt/character_bank/set_frame')
        async def _ez_mp_character_bank_set_frame_route(request):
            try:
                body = await request.json()
                req_ed = str(body.get('edition') or '').strip().lower()
                free_override = _resolve_route_is_freemium(req_ed)
                res = await asyncio.to_thread(
                    set_character_bank_custom_frame,
                    project_id=str(body.get('project_id') or ''),
                    char_id=str(body.get('char_id') or 'char_1'),
                    image_name_or_path=str(body.get('image_name') or body.get('image_path') or ''),
                    display_label=str(body.get('display_label') or ''),
                    appearance_note=str(body.get('appearance_note') or ''),
                    refpack_file=str(body.get('refpack_file') or ''),
                    action=str(body.get('action') or 'set'),
                    is_freemium=free_override,
                )
                code = 403 if res.get('pro_required') else (200 if res.get('status') == 'ok' else 400)
                return web.json_response(res, status=code)
            except Exception as exc:
                return web.json_response({'status': 'error', 'message': str(exc)}, status=500)

        @PromptServer.instance.routes.get('/ez_cinematrix/multi_prompt/character_bank/preview')
        async def _ez_mp_character_bank_preview_route(request):
            try:
                pid = str(request.query.get('project_id') or '').strip()
                cid = normalize_character_id(request.query.get('char_id') or 'char_1')
                if not pid:
                    return web.Response(status=400, text='project_id required')
                _, manifest = load_or_init_project_manifest(pid)
                bank = manifest.get('character_bank') if isinstance(manifest.get('character_bank'), dict) else {}
                entry = bank.get(cid) if isinstance(bank.get(cid), dict) else None
                raw_p = str((entry or {}).get('frame_path') or '').strip()
                safe_p = _validate_confined_media_path(raw_p)
                if (not safe_p or not Path(safe_p).is_file()) and entry:
                    staged_rel = str(entry.get('staged_input_name') or '').strip().replace('\\', '/')
                    if staged_rel:
                        cand_staged = _resolve_comfy_input_dir().joinpath(*[s for s in staged_rel.split('/') if s and s != '.'])
                        safe_p = _validate_confined_media_path(str(cand_staged))
                if not safe_p or not Path(safe_p).is_file():
                    return web.Response(status=404, text='character frame not found')
                return web.FileResponse(
                    path=safe_p,
                    headers={
                        'Cache-Control': 'no-store, no-cache, must-revalidate, max-age=0',
                        'Pragma': 'no-cache',
                    },
                )
            except Exception as exc:
                return web.Response(status=500, text=str(exc))

        @PromptServer.instance.routes.get('/ez_cinematrix/multi_prompt/input_images')
        async def _ez_mp_input_images_route(request):
            try:
                q_str = str(request.query.get('q') or '').strip()
                try:
                    lim = int(request.query.get('limit') or 400)
                except Exception:
                    lim = 400
                res = list_comfy_input_images_metadata(query=q_str, limit=lim)
                return web.json_response(res)
            except Exception as exc:
                return web.json_response({'status': 'error', 'message': str(exc)}, status=500)

        @PromptServer.instance.routes.post('/ez_cinematrix/multi_prompt/stitch')
        async def _ez_mp_stitch_route(request):
            try:
                body = await request.json()
                raw_scene_paths = body.get('scene_video_paths') if isinstance(body.get('scene_video_paths'), list) else None
                safe_scene_paths = None
                if raw_scene_paths is not None:
                    safe_scene_paths = [
                        p for p in (_validate_confined_media_path(str(x or '')) for x in raw_scene_paths)
                        if p
                    ]
                raw_bgm = str(body.get('bgm_audio_path') or '').strip()
                safe_bgm = _validate_confined_media_path(raw_bgm) if (raw_bgm and Path(raw_bgm).is_absolute()) else raw_bgm
                res = stitch_project_scenes_to_master_mp4(
                    project_id=str(body.get('project_id') or ''),
                    scene_video_paths=safe_scene_paths,
                    transition_mode=str(body.get('transition_mode') or 'micro_audio_xfade'),
                    crossfade_ms=int(body.get('crossfade_ms') or 25),
                    bgm_audio_path=safe_bgm,
                    bgm_volume_db=float(body.get('bgm_volume_db') if body.get('bgm_volume_db') is not None else -14.0),
                    bgm_segments=body.get('bgm_segments') if isinstance(body.get('bgm_segments'), list) else None,
                    bgm_scene_crossfade_sec=float(body.get('bgm_scene_crossfade_sec') if body.get('bgm_scene_crossfade_sec') is not None else 1.2),
                )
                status_code = 200 if res.get('status') == 'ok' else 400
                return web.json_response(res, status=status_code)
            except Exception as exc:
                return web.json_response({'status': 'error', 'message': str(exc)}, status=500)

        @PromptServer.instance.routes.get('/ez_cinematrix/multi_prompt/manifest')
        async def _ez_mp_manifest_route(request):
            try:
                pid = str(request.query.get('project_id') or '').strip()
                if not pid:
                    return web.json_response({'status': 'error', 'message': 'project_id required'}, status=400)
                req_ed = str(request.query.get('edition') or '').strip().lower()
                free_override = _resolve_route_is_freemium(req_ed)
                proj_dir, manifest = load_or_init_project_manifest(pid)
                safe_bank = _sanitize_character_bank_for_client(manifest.get('character_bank') or {}, is_freemium=free_override)
                return web.json_response({
                    'status': 'ok',
                    'manifest': {**manifest, 'character_bank': safe_bank},
                    'character_bank': safe_bank,
                    'is_freemium': bool(free_override),
                    'max_characters': FREEMIUM_MAX_CHARACTER_BANK if free_override else 16,
                    'project_dir': str(proj_dir),
                })
            except Exception as exc:
                return web.json_response({'status': 'error', 'message': str(exc)}, status=500)

        @PromptServer.instance.routes.post('/ez_cinematrix/multi_prompt/vibe_expand_script')
        async def _ez_mp_vibe_expand_script_route(request):
            try:
                import asyncio
                body = await request.json()
                loop = asyncio.get_running_loop()
                res = await loop.run_in_executor(
                    None,
                    lambda: expand_vibe_prompt_to_movie_script(
                        vibe_prompt=str(body.get('vibe_prompt') or ''),
                        scene_count=int(body.get('scene_count') or 4),
                        scene_duration_mode=str(body.get('scene_duration_mode') or body.get('scene_duration_sec') or '20'),
                        temporal_window_horizon=str(body.get('temporal_window_horizon') or 'auto'),
                        dialogue_mode=str(body.get('dialogue_mode') or 'follow_02'),
                        continuity_strategy=str(body.get('continuity_strategy') or 'auto_location'),
                        style_target=str(body.get('style_target') or 'cinematic 35mm'),
                        lighting_ambient=str(body.get('lighting_ambient') or 'auto'),
                        camera_movement=str(body.get('camera_movement') or 'auto'),
                        camera_zoom=str(body.get('camera_zoom') or 'medium-shot'),
                        subject_1_age=str(body.get('subject_1_age') or ''),
                        audio_soundtrack_mode=str(body.get('audio_soundtrack_mode') or 'sfx_and_speech'),
                        content_rating_mode=str(body.get('content_rating_mode') or ''),
                        vlm_model_name=str(body.get('vlm_model_name') or ''),
                        lm_studio_endpoint=str(body.get('lm_studio_endpoint') or ''),
                        has_hero_slot1=bool(body.get('has_hero_slot1', False)),
                        default_refpack=str(body.get('default_refpack') or 'Follow [13]'),
                        compiler_seed=int(body.get('compiler_seed') or 42),
                        use_llm=bool(body.get('use_llm', True)),
                    ),
                )
                status_code = 200 if res.get('status') == 'ok' else 400
                return web.json_response(res, status=status_code)
            except Exception as exc:
                return web.json_response({'status': 'error', 'message': str(exc)}, status=500)

        @PromptServer.instance.routes.post('/ez_cinematrix/multi_prompt/expand_scene_shots')
        async def _ez_mp_expand_scene_shots_route(request):
            try:
                import asyncio
                body = await request.json()
                loop = asyncio.get_running_loop()
                res = await loop.run_in_executor(
                    None,
                    lambda: expand_single_scene_missing_shots(
                        scene_prompt=str(body.get('scene_prompt') or ''),
                        target_shots=int(body.get('target_shots') or 0),
                        scene_duration_sec=float(body.get('scene_duration_sec') or 20.0),
                        temporal_window_horizon=str(body.get('temporal_window_horizon') or 'auto'),
                        dialogue_mode=str(body.get('dialogue_mode') or 'follow_02'),
                        style_target=str(body.get('style_target') or 'cinematic 35mm'),
                        lighting_ambient=str(body.get('lighting_ambient') or 'auto'),
                        camera_movement=str(body.get('camera_movement') or 'auto'),
                        audio_soundtrack_mode=str(body.get('audio_soundtrack_mode') or 'sfx_and_speech'),
                        content_rating_mode=str(body.get('content_rating_mode') or ''),
                        vlm_model_name=str(body.get('vlm_model_name') or ''),
                        lm_studio_endpoint=str(body.get('lm_studio_endpoint') or ''),
                        compiler_seed=int(body.get('compiler_seed') or 42),
                        use_llm=bool(body.get('use_llm', True)),
                    ),
                )
                status_code = 200 if res.get('status') == 'ok' else 400
                return web.json_response(res, status=status_code)
            except Exception as exc:
                return web.json_response({'status': 'error', 'message': str(exc)}, status=500)
    except Exception:
        return


# ==============================================================================
# AUTO SHOT-SYNC (NON-DESTRUCTIVE PAUSE/RESTORE) & ALLAN BALLAN VIBE SCRIPT
# ==============================================================================

def resolve_shot_window_step_seconds(temporal_window_horizon: str = 'auto') -> float:
    """Matches EZ [06] resolve_effective_window_horizon_seconds: 10s horizon -> 10.0s/shot, Auto/5s -> 5.0s/shot."""
    low = str(temporal_window_horizon or 'auto').strip().lower()
    if low.startswith(('10s', '10_sec', '10-sec')):
        return 10.0
    return 5.0


def compute_target_shot_budget(duration_sec: float, temporal_window_horizon: str = 'auto') -> int:
    """Computes target shot count for a scene duration given the active EZ [06] window horizon."""
    step_s = resolve_shot_window_step_seconds(temporal_window_horizon)
    dur_s = max(2.0, min(180.0, float(duration_sec or 10.0)))
    return max(1, min(36, int(math.ceil((dur_s / step_s) - 1e-6))))


def split_scene_prompt_preamble_and_shots(prompt_text: str) -> Tuple[str, List[str]]:
    """Splits a scene card prompt into (preamble_text, [shot_body_1, shot_body_2, ...])."""
    work = str(prompt_text or '').replace('\r\n', '\n').replace('\r', '\n').strip()
    if not work:
        return '', []
    matches = list(_NESTED_SHOT_HEADER_RE.finditer(work))
    if not matches:
        return work, []
    preamble = work[:matches[0].start()].strip()
    shots: List[str] = []
    for i, m in enumerate(matches):
        s_end = matches[i + 1].start() if (i + 1) < len(matches) else len(work)
        body = re.sub(r'\s*\n\s*', ' ', work[m.end():s_end].strip())
        body = re.sub(r'\s{2,}', ' ', body).strip()
        if body:
            shots.append(body)
    return preamble, shots


def compose_scene_prompt_from_parts(preamble: str, shots: List[str]) -> str:
    """Reassembles a clean scene card prompt from preamble + sequentially numbered [Shot 1..N] blocks."""
    sections: List[str] = []
    pre_clean = str(preamble or '').strip()
    if pre_clean:
        sections.append(pre_clean)
    for idx, s_body in enumerate(shots or [], start=1):
        clean_b = re.sub(r'\s+', ' ', str(s_body or '')).strip()
        if clean_b:
            sections.append(f'[Shot {idx}]\n{clean_b}')
    return '\n\n'.join(sections).strip()


def sync_scene_card_shots_to_duration(
    prompt_text: str,
    paused_shots: Optional[List[str]] = None,
    duration_sec: float = 10.0,
    temporal_window_horizon: str = 'auto',
) -> Dict[str, Any]:
    """
    Non-destructively synchronizes a scene card's active [Shot N] blocks to the target shot budget:
    - If active > target: moves trailing shots into `paused_shots` (preserving exact chronological order).
    - If active < target and `paused_shots` exist: restores paused shots from the front first.
    - Plain prose scenes without [Shot N] tags are left untouched so manual free-form prompts never break.
    """
    target_shots = compute_target_shot_budget(duration_sec, temporal_window_horizon)
    preamble, active_shots = split_scene_prompt_preamble_and_shots(prompt_text)
    paused_list = [re.sub(r'\s+', ' ', str(x or '')).strip() for x in (paused_shots or []) if str(x or '').strip()]

    if not active_shots:
        return {
            'prompt': str(prompt_text or '').strip(),
            'paused_shots': paused_list,
            'active_shot_count': 0,
            'target_shot_budget': target_shots,
            'missing_shots': max(0, target_shots - 1) if str(prompt_text or '').strip() else target_shots,
            'paused_count': len(paused_list),
            'changed': False,
        }

    orig_active = list(active_shots)
    orig_paused = list(paused_list)

    if len(active_shots) > target_shots:
        excess = active_shots[target_shots:]
        active_shots = active_shots[:target_shots]
        paused_list = excess + paused_list
    elif len(active_shots) < target_shots and paused_list:
        need = target_shots - len(active_shots)
        restored = paused_list[:need]
        paused_list = paused_list[need:]
        active_shots = active_shots + restored

    changed = (active_shots != orig_active) or (paused_list != orig_paused)
    out_prompt = compose_scene_prompt_from_parts(preamble, active_shots) if changed else str(prompt_text or '').strip()
    return {
        'prompt': out_prompt,
        'paused_shots': paused_list,
        'active_shot_count': len(active_shots),
        'target_shot_budget': target_shots,
        'missing_shots': max(0, target_shots - len(active_shots)),
        'paused_count': len(paused_list),
        'changed': changed,
    }


def _import_ez02_timeline_engine():
    for mod_name in (
        'EZ_ENGINES.engine_ez_02_cinematrix_qwenvl_timeline',
        'engine_ez_02_cinematrix_qwenvl_timeline',
    ):
        try:
            import importlib
            return importlib.import_module(mod_name)
        except Exception:
            continue
    try:
        from . import engine_ez_02_cinematrix_qwenvl_timeline as m02  # type: ignore
        return m02
    except Exception:
        return None


def _detect_vibe_language(text: str) -> str:
    txt = str(text or '')
    if re.search(r'[åäöÅÄÖ]|\b(?:och|med|som|inte|hon|han|gatan|staden|regn|flicka|kvinna|man|kväll|natt|ensam|ledsen|framtid)\b', txt, flags=re.IGNORECASE):
        return 'Swedish'
    return 'English'


def _should_include_dialogue(dialogue_mode: str, audio_soundtrack_mode: str) -> bool:
    dm = str(dialogue_mode or 'follow_02').strip().lower()
    if dm in ('with_dialogue', 'dialogue', 'speech', 'yes', 'on'):
        return True
    if dm in ('silent_sfx', 'silent', 'sfx_only', 'no', 'off'):
        return False
    am = str(audio_soundtrack_mode or '').strip().lower()
    if am.startswith('sfx_only') or am.startswith('instrumental_bgm'):
        return False
    return True


def _strip_thinking_tags(text: str) -> str:
    s = str(text or '').strip()
    s = re.sub(r'(?is)<think>[\s\S]*?</think>', '', s).strip()
    s = re.sub(r'(?is)^```(?:text|markdown|md)?\s*', '', s)
    s = re.sub(r'(?is)\s*```$', '', s)
    return s.strip()


def _call_lm_studio_text_completion(
    endpoint: str,
    model_hint: str,
    system_prompt: str,
    user_prompt: str,
    max_tokens: int = 2400,
    seed: int = 42,
    timeout_sec: float = 90.0,
) -> str:
    ep_url = str(endpoint or '').strip()
    if not ep_url.startswith(('http://', 'https://')):
        return ''
    resolved_model = ''
    try:
        models_url = re.sub(r'/chat/completions/?$', '/models', ep_url)
        with urllib.request.urlopen(urllib.request.Request(models_url, method='GET'), timeout=3.0) as resp:
            if resp.status == 200:
                m_data = json.loads(resp.read().decode('utf-8')).get('data', [])
                if isinstance(m_data, list) and m_data:
                    stem = Path(str(model_hint or '').replace('\\', '/')).stem.lower()
                    matched = next(
                        (m.get('id') for m in m_data if isinstance(m, dict) and stem and stem[:12] in str(m.get('id', '')).lower()),
                        None,
                    )
                    resolved_model = str(matched or m_data[0].get('id', '') or '')
    except Exception:
        return ''

    payload: Dict[str, Any] = {
        'messages': [
            {'role': 'system', 'content': system_prompt + '\n/no_think'},
            {'role': 'user', 'content': user_prompt + '\n/no_think'},
        ],
        'temperature': 0.65,
        'top_p': 0.9,
        'max_tokens': int(max_tokens),
        'seed': int(seed) & 2147483647,
        'chat_template_kwargs': {'enable_thinking': False},
    }
    if resolved_model:
        payload['model'] = resolved_model

    def _post(pl: Dict[str, Any]) -> Dict[str, Any]:
        req = urllib.request.Request(
            ep_url,
            data=json.dumps(pl).encode('utf-8'),
            headers={'Content-Type': 'application/json'},
            method='POST',
        )
        with urllib.request.urlopen(req, timeout=timeout_sec) as r:
            if r.status == 200:
                return json.loads(r.read().decode('utf-8'))
        return {}

    try:
        try:
            data = _post(payload)
        except urllib.error.HTTPError as he:
            if int(getattr(he, 'code', 0) or 0) in (400, 422):
                payload.pop('chat_template_kwargs', None)
                data = _post(payload)
            else:
                return ''
        c0 = (data.get('choices') or [{}])[0] if isinstance(data, dict) else {}
        raw = str((c0.get('message') or {}).get('content') or '')
        return _strip_thinking_tags(raw)
    except Exception:
        return ''


def _run_local_allan_ballan_text_llm(
    system_prompt: str,
    user_prompt: str,
    vlm_model_name: str = '',
    lm_studio_endpoint: str = '',
    compiler_seed: int = 42,
    max_tokens: int = 2400,
    use_llm: bool = True,
) -> Tuple[str, str, bool]:
    """
    Executes text-only script/shot generation using the exact same local engine stack as EZ [02]:
    1. Explicit LM Studio endpoint (when selected in [02])
    2. Local GGUF or Transformers Qwen3-VL in fast text-only mode
    3. Reachable LM Studio fallback (if local model missing)
    Returns (generated_text, backend_label, is_allan_ballan_pro).
    """
    m02 = _import_ez02_timeline_engine()
    is_pro_vault = False
    pro_director_hint = ''
    if m02 is not None and hasattr(m02, '_load_licensed_allan_ballan_vault'):
        try:
            vault = m02._load_licensed_allan_ballan_vault()
            if isinstance(vault, dict) and bool(vault.get('valid')):
                is_pro_vault = True
                pro_director_hint = (
                    '\n[ALLAN BALLAN PRO DIRECTOR DNA ACTIVE]: Maintain cinema-grade 35mm spatial continuity, '
                    'tactile lighting coherence, physically grounded blocking, natural micro-expressions, and crisp '
                    'single-take framing per shot with zero repetitive boilerplate.'
                )
        except Exception:
            is_pro_vault = False

    eff_sys = system_prompt + pro_director_hint
    if not use_llm:
        return '', 'deterministic_fallback', is_pro_vault

    ep_clean = str(lm_studio_endpoint or '').strip()
    is_explicit_lm = False
    if m02 is not None and hasattr(m02, '_is_explicit_lm_studio_model_selection'):
        try:
            is_explicit_lm = bool(m02._is_explicit_lm_studio_model_selection(vlm_model_name))
        except Exception:
            is_explicit_lm = False

    # 1. Explicit LM Studio mode
    if is_explicit_lm and ep_clean.startswith(('http://', 'https://')):
        txt = _call_lm_studio_text_completion(ep_clean, vlm_model_name, eff_sys, user_prompt, max_tokens=max_tokens, seed=compiler_seed)
        if txt:
            return txt, ('allan_ballan_lm_studio' if is_pro_vault else 'lm_studio_llm'), is_pro_vault

    # 2. Local GGUF / Transformers VLM (text-only mode, zero image encoder overhead)
    if m02 is not None and hasattr(m02, '_resolve_local_vlm_path'):
        try:
            local_p = m02._resolve_local_vlm_path(vlm_model_name)
        except Exception:
            local_p = None
        if local_p is not None:
            try:
                if local_p.is_file() and local_p.suffix.lower() == '.gguf' and hasattr(m02, '_run_local_gguf_vlm'):
                    out = m02._run_local_gguf_vlm(
                        gguf_path=local_p,
                        system_instruction=eff_sys,
                        user_scene_input=user_prompt,
                        b64_urls=[],
                        compiler_seed=int(compiler_seed),
                        max_tokens=max(1024, int(max_tokens)),
                        n_ctx=8192,
                        blind_prepass_spec=None,
                    )
                    clean_out = _strip_thinking_tags(out)
                    if clean_out:
                        return clean_out, ('allan_ballan_local_gguf' if is_pro_vault else 'local_gguf_llm'), is_pro_vault
                elif (local_p.is_dir() or local_p.is_file()) and hasattr(m02, '_run_local_transformers_vlm'):
                    out = m02._run_local_transformers_vlm(
                        model_dir=local_p,
                        system_instruction=eff_sys,
                        user_scene_input=user_prompt,
                        pil_img=None,
                        compiler_seed=int(compiler_seed),
                        extra_pil_imgs=None,
                        max_new_tokens=max(1024, int(max_tokens)),
                        blind_prepass_spec=None,
                        keep_model_hot=False,
                        min_new_tokens=220,
                    )
                    clean_out = _strip_thinking_tags(out)
                    if clean_out:
                        return clean_out, ('allan_ballan_local_vlm' if is_pro_vault else 'local_transformers_llm'), is_pro_vault
            except Exception as exc:
                print(f'[EZ-VIBE] ⚠️ Local text LLM notice: {exc}')

    # 3. Opportunistic reachable LM Studio fallback if user has LM Studio running locally
    if ep_clean.startswith(('http://', 'https://')):
        txt = _call_lm_studio_text_completion(ep_clean, vlm_model_name, eff_sys, user_prompt, max_tokens=max_tokens, seed=compiler_seed)
        if txt:
            return txt, ('allan_ballan_lm_studio' if is_pro_vault else 'lm_studio_llm'), is_pro_vault

    return '', 'deterministic_fallback', is_pro_vault


def _compute_vibe_scene_durations(scene_count: int, scene_duration_mode: str) -> List[float]:
    n = max(1, min(12, int(scene_count or 4)))
    raw = str(scene_duration_mode or '20').strip().lower()
    if raw in ('auto', 'auto_mixed', 'mixed'):
        # Dynamic cinematic pacing: strong establishing opening & finale, tighter middle scenes
        if n == 1:
            return [20.0]
        if n == 2:
            return [20.0, 20.0]
        if n == 3:
            return [20.0, 15.0, 20.0]
        durs: List[float] = []
        for idx in range(n):
            if idx == 0 or idx == n - 1:
                durs.append(20.0)
            elif idx % 2 == 1:
                durs.append(10.0)
            else:
                durs.append(15.0)
        return durs
    m_num = re.search(r'(\d+(?:\.\d+)?)', raw)
    val = float(m_num.group(1)) if m_num else 20.0
    val = max(5.0, min(60.0, val))
    return [val for _ in range(n)]


def _build_deterministic_vibe_movie_script(
    vibe_prompt: str,
    scene_durations: List[float],
    shots_per_scene: List[int],
    include_dialogue: bool,
    style_target: str,
    lighting_ambient: str,
    camera_movement: str,
    has_hero_slot1: bool,
) -> str:
    """
    Production-grade deterministic cinematic screenwriter fallback when no local LLM is reachable.
    Builds rich, varied, non-repetitive Scene 1..N blocks with exact [Shot 1..M] budgets.
    """
    clean_vibe = re.sub(r'\s+', ' ', str(vibe_prompt or '').strip())
    low = clean_vibe.lower()
    lang = _detect_vibe_language(clean_vibe)
    style_clean = str(style_target or 'cinematic 35mm').strip()
    if style_clean.lower().startswith('auto'):
        style_clean = 'cinematic 35mm live-action film'
    light_clean = str(lighting_ambient or '').strip()
    if not light_clean or light_clean.lower() == 'auto':
        if any(k in low for k in ('cyber', 'futur', 'neon', 'sci-fi', 'scifi', 'night', 'rain', 'natt', 'regn', 'framtid')):
            light_clean = 'moody neon-lit rain reflections and cool cyan-amber night contrast'
        elif any(k in low for k in ('forest', 'woods', 'nature', 'meadow', 'skog', 'natur', 'beach', 'strand')):
            light_clean = 'soft natural golden-hour sunlight filtering through atmospheric haze'
        elif any(k in low for k in ('sad', 'lonely', 'melanchol', 'grief', 'ledsen', 'ensam', 'sorg')):
            light_clean = 'overcast twilight blue ambient light with warm distant practical highlights'
        else:
            light_clean = 'cinematic motivated practical lighting with subtle volumetric depth'
    cam_clean = str(camera_movement or '').strip()
    if not cam_clean or cam_clean.lower() == 'auto':
        cam_clean = 'fluid handheld Steadicam and gentle slow push-in'

    # Detect thematic environment progression based on user vibe
    is_futuristic = any(k in low for k in ('futur', 'cyber', 'neon', 'sci-fi', 'scifi', 'blade', 'dystop', 'framtid', 'hologram'))
    is_sad = any(k in low for k in ('sad', 'lonely', 'cry', 'tear', 'melanchol', 'heartbreak', 'alone', 'ledsen', 'ensam', 'gråt', 'sorg'))
    is_action = any(k in low for k in ('chase', 'fight', 'battle', 'escape', 'war', 'jakt', 'strid', 'flykt', 'action'))
    is_nature = any(k in low for k in ('forest', 'mountain', 'ocean', 'beach', 'desert', 'snow', 'skog', 'berg', 'hav', 'strand', 'snö'))

    if is_futuristic:
        stage_locs = [
            ('rain-slicked elevated neon skywalk overlooking towering holographic megastructures', 'distant hovering transit hum and steady rainfall on glass'),
            ('dimly lit autonomous maglev train interior gliding past blurred neon skyscrapers', 'low magnetic rail hum and rain tapping against tinted glass'),
            ('narrow glowing alleyway beside steaming street-food vents and flickering holographic billboards', 'soft hiss of warm steam vents and muffled city echoes'),
            ('quiet high-rise rooftop terrace overlooking the glowing nocturnal skyline at dawn', 'cool high-altitude breeze and distant fading city ambience'),
        ]
    elif is_nature:
        stage_locs = [
            ('mist-covered open landscape path with tall swaying grass and distant treeline', 'soft wind through leaves and unhurried footsteps'),
            ('sheltered wooden overlook beside calm water reflecting the changing sky', 'gentle lapping water and distant natural ambience'),
            ('quiet clearing bathed in shifting light beneath overhanging branches', 'rustling foliage and soft breath in the cool air'),
            ('elevated ridge opening onto a vast panoramic horizon as light breaks through', 'wide open wind and serene atmospheric stillness'),
        ]
    elif is_action:
        stage_locs = [
            ('shadowed urban street corner tense with impending movement', 'low distant traffic rumble and quick measured breathing'),
            ('narrow industrial corridor lit by pulsing overhead emergency lamps', 'echoing footsteps and sharp metallic resonance'),
            ('rain-soaked open courtyard with dramatic backlighting and drifting mist', 'rushing wind and tense rhythmic movement'),
            ('quiet elevated vantage point as the dust settles over the city below', 'deep steady exhales and distant fading sirens'),
        ]
    else:
        stage_locs = [
            ('rain-streaked city sidewalk glowing with reflected warm storefront light', 'gentle rain pattering on pavement and distant muted traffic'),
            ('quiet dimly lit transit cabin or cafe booth beside a condensation-beaded window', 'soft interior room tone and muffled outdoor ambience'),
            ('narrow warmly lit hallway leading toward a half-open wooden doorway', 'quiet floorboards and hushed indoor acoustics'),
            ('intimate lamp-lit apartment window overlooking the quiet night outside', 'soft rain on window glass and calm lingering stillness'),
        ]

    subj_ref = '<Main_Subject 1> (matching the Slot 1 hero character identity)' if has_hero_slot1 else 'the protagonist'
    mood_desc = 'quietly melancholic, reflective, and emotionally vulnerable' if is_sad else ('focused, tense, and kinetic' if is_action else 'expressive, atmospheric, and grounded')

    if lang == 'Swedish':
        dlg_pool = [
            '<d>[Swedish] "Ibland känns det som att hela staden rör sig, men jag står kvar på samma plats."</d>',
            '<d>[Swedish] "Bara ett steg till... sen får det bli tyst."</d>',
            '<d>[Swedish] "Jag trodde alltid att ljuset här ute skulle kännas varmare."</d>',
            '<d>[Swedish] "Kanske börjar något nytt precis här."</d>',
        ]
    else:
        dlg_pool = [
            '<d>[English] "Everything out here keeps moving, like nobody notices who gets left behind."</d>',
            '<d>[English] "Just one more stop... then I can finally breathe."</d>',
            '<d>[English] "I thought the lights would feel warmer up close."</d>',
            '<d>[English] "Maybe tomorrow looks different from here."</d>',
        ]

    shot_beats_templates = [
        'Wide establishing medium-wide framing introducing {subj} inside the {loc}, capturing posture, subtle breathing, and environmental depth with {cam}.',
        'Smooth push-in to a medium close-up on {subj}, eyes taking in the surroundings with a {mood} expression as subtle light shifts across the face.{dlg}',
        'Intimate close-up focusing on tactile detail — fingers resting against glass or coat fabric, shoulder tension softening, and authentic micro-expressions in real time.',
        'Measured lingering pull-back framing {subj} moving purposefully toward the next threshold of the {loc}, closing the beat with poised visual continuity.',
    ]

    scene_blocks: List[str] = []
    total_scenes = len(scene_durations)
    for s_idx in range(total_scenes):
        loc_desc, sound_desc = stage_locs[s_idx % len(stage_locs)]
        n_shots = max(1, int(shots_per_scene[s_idx]))
        dur_s = float(scene_durations[s_idx])
        preamble = (
            f'{style_clean} capturing "{clean_vibe}". '
            f'Set in a {loc_desc}, illuminated by {light_clean}. '
            f'Subject mood: {mood_desc}. Soundscape: {sound_desc}.'
        )
        lines = [f'Scene {s_idx + 1}:', f'[duration: {int(round(dur_s))}s]', preamble]
        for sh_i in range(n_shots):
            tpl = shot_beats_templates[sh_i % len(shot_beats_templates)]
            dlg_insert = ''
            if include_dialogue and (sh_i == 1 or (n_shots == 1 and sh_i == 0)):
                dlg_insert = ' ' + dlg_pool[s_idx % len(dlg_pool)]
            shot_txt = tpl.format(subj=subj_ref, loc=loc_desc, cam=cam_clean, mood=mood_desc, dlg=dlg_insert)
            lines.append(f'[Shot {sh_i + 1}]')
            lines.append(shot_txt)
        scene_blocks.append('\n'.join(lines))

    return '\n\n'.join(scene_blocks).strip()


def expand_vibe_prompt_to_movie_script(
    vibe_prompt: str,
    scene_count: int = 4,
    scene_duration_mode: str = '20',
    temporal_window_horizon: str = 'auto',
    dialogue_mode: str = 'follow_02',
    continuity_strategy: str = 'auto_location',
    style_target: str = 'cinematic 35mm',
    lighting_ambient: str = 'auto',
    camera_movement: str = 'auto',
    camera_zoom: str = 'medium-shot',
    subject_1_age: str = '',
    audio_soundtrack_mode: str = 'sfx_and_speech',
    content_rating_mode: str = '',
    vlm_model_name: str = '',
    lm_studio_endpoint: str = '',
    has_hero_slot1: bool = False,
    default_refpack: str = 'Follow [13]',
    compiler_seed: int = 42,
    use_llm: bool = True,
) -> Dict[str, Any]:
    """
    Expands a short 1-3 line Vibe idea (e.g. 'sad girl in a futuristic city') into complete,
    editable Multi-Prompt Sequencer Scene Cards powered by Allan Ballan / local EZ [02] LLM
    (with seamless deterministic fallback when offline).
    """
    clean_vibe = str(vibe_prompt or '').strip()
    if not clean_vibe:
        return {'status': 'error', 'message': 'Skriv en kort vibe-idé först (t.ex. "sad girl in a futuristic city").', 'scenes': []}

    n_scenes = max(1, min(12, int(scene_count or 4)))
    scene_durs = _compute_vibe_scene_durations(n_scenes, scene_duration_mode)
    shots_per_scene = [compute_target_shot_budget(d, temporal_window_horizon) for d in scene_durs]
    include_dialogue = _should_include_dialogue(dialogue_mode, audio_soundtrack_mode)
    vibe_lang = _detect_vibe_language(clean_vibe)
    win_step = resolve_shot_window_step_seconds(temporal_window_horizon)

    scene_spec_lines = [
        f'- Scene {i + 1}: {int(round(scene_durs[i]))}s total -> EXACTLY {shots_per_scene[i]} shot(s): '
        + ', '.join(f'[Shot {k}]' for k in range(1, shots_per_scene[i] + 1))
        for i in range(n_scenes)
    ]
    dialogue_rule = (
        f'Include natural, emotionally grounded spoken dialogue in {vibe_lang} wrapped in double quotes (1 concise spoken line in key scenes).'
        if include_dialogue else
        'Strictly NO spoken dialogue and NO singing — pure visual storytelling and physical environmental foley only.'
    )
    hero_rule = (
        'A Hero Character reference image is loaded in Slot 1 — keep the exact same protagonist identity, face, hair, and outfit across all scenes.'
        if has_hero_slot1 else
        'Establish one consistent protagonist in Scene 1 and keep their identity, hair, and wardrobe coherent across all scenes.'
    )

    sys_prompt = (
        'You are an elite Hollywood screenwriter and cinematography director writing a multi-scene video script for EZ Cinematrix.\n'
        'STRICT OUTPUT FORMAT:\n'
        '- Output ONLY the formatted script starting directly with `Scene 1:` (no intro text, no markdown fences, no commentary).\n'
        '- Write EVERY requested scene `Scene 1:` through `Scene N:` with a concise 1-2 sentence setting/lighting preamble followed by the EXACT requested `[Shot 1]`..`[Shot M]` headers.\n'
        '- Tag the recurring main protagonist consistently as `<Character 1>` (and any recurring second main character as `<Character 2>`) in scene preambles so the CharacterFrame continuity bank tracks each actor cleanly across scenes.\n'
        '- Keep all shots INSIDE a single scene in ONE coherent physical environment with smooth visual continuity (no random teleporting inside a scene).\n'
        '- Change location or progression meaningfully between scenes so the short film has a clear beginning, middle, and emotional resolution.\n'
        '- Write rich, concrete visual descriptions (framing, lighting, gaze, posture, physical movement, ambient sound) in English, while keeping any spoken dialogue quotes in the user\'s language.\n'
    )
    user_prompt = (
        f'USER VIBE IDEA: {clean_vibe}\n'
        f'VISUAL STYLE: {style_target or "cinematic 35mm"} | LIGHTING: {lighting_ambient or "auto"} | CAMERA: {camera_movement or "auto"} ({camera_zoom or "medium-shot"})\n'
        f'SUBJECT AGE HINT: {subject_1_age or "match vibe"} | RATING TIER: {content_rating_mode or "cinematic"} | WINDOW HORIZON: {int(win_step)}s/shot\n'
        f'CONTINUITY: {hero_rule}\n'
        f'DIALOGUE RULE: {dialogue_rule}\n'
        f'REQUIRED STRUCTURE ({n_scenes} SCENES):\n' + '\n'.join(scene_spec_lines) + '\n'
    )

    total_shots = sum(shots_per_scene)
    max_tok = max(1400, min(5600, 380 + total_shots * 145))
    llm_raw, backend_used, is_pro_vault = _run_local_allan_ballan_text_llm(
        system_prompt=sys_prompt,
        user_prompt=user_prompt,
        vlm_model_name=vlm_model_name,
        lm_studio_endpoint=lm_studio_endpoint,
        compiler_seed=compiler_seed,
        max_tokens=max_tok,
        use_llm=use_llm,
    )

    cards: List[Dict[str, Any]] = []
    raw_script = ''
    if llm_raw:
        parsed_llm = split_text_to_scene_cards(
            raw_text=llm_raw,
            mode='video_movie',
            default_duration_sec=scene_durs[0],
            default_refpack=default_refpack,
            continuity_strategy=continuity_strategy,
        )
        if parsed_llm and len(parsed_llm) >= max(1, min(2, n_scenes)):
            cards = parsed_llm[:n_scenes]
            raw_script = llm_raw

    if not cards:
        raw_script = _build_deterministic_vibe_movie_script(
            vibe_prompt=clean_vibe,
            scene_durations=scene_durs,
            shots_per_scene=shots_per_scene,
            include_dialogue=include_dialogue,
            style_target=style_target,
            lighting_ambient=lighting_ambient,
            camera_movement=camera_movement,
            has_hero_slot1=has_hero_slot1,
        )
        cards = split_text_to_scene_cards(
            raw_text=raw_script,
            mode='video_movie',
            default_duration_sec=scene_durs[0],
            default_refpack=default_refpack,
            continuity_strategy=continuity_strategy,
        )
        backend_used = 'deterministic_fallback'

    # Enforce exact requested durations & shot budgets on every card
    for idx, card in enumerate(cards):
        dur_target = scene_durs[idx] if idx < len(scene_durs) else scene_durs[-1]
        card['duration_sec'] = round(float(dur_target), 2)
        synced = sync_scene_card_shots_to_duration(
            prompt_text=str(card.get('prompt') or ''),
            paused_shots=[],
            duration_sec=dur_target,
            temporal_window_horizon=temporal_window_horizon,
        )
        card['prompt'] = synced['prompt']
        card['paused_shots'] = synced['paused_shots']
        card['shot_count'] = synced['active_shot_count']
        card['target_shot_budget'] = synced['target_shot_budget']

    return {
        'status': 'ok',
        'scenes': cards,
        'raw_script': raw_script,
        'backend_used': backend_used,
        'allan_ballan_pro': bool(is_pro_vault),
        'window_step_sec': win_step,
    }


def _build_deterministic_continuation_shots(
    preamble: str,
    existing_shots: List[str],
    need_count: int,
    include_dialogue: bool,
) -> List[str]:
    """Generates clean, non-repetitive continuation shots continuing the exact scene state."""
    ctx = f'{preamble} {" ".join(existing_shots)}'.strip()
    lang = _detect_vibe_language(ctx)
    has_car = bool(re.search(r'(?i)\b(?:car|vehicle|sedan|windshield|dashboard|passenger|bil)\b', ctx))
    has_stairs = bool(re.search(r'(?i)\b(?:stair|hallway|corridor|landing|trapp|korridor)\b', ctx))
    env_hint = 'inside the dimly lit vehicle cabin' if has_car else ('along the quiet stairwell and corridor' if has_stairs else 'within the exact same environment and lighting')
    cont_templates = [
        f'Continuing seamlessly from the ending posture of the previous shot {env_hint}, the camera gently glides closer as the subject shifts weight, lets out a slow measured breath, and takes in the surrounding light with subtle natural micro-expressions.',
        f'Holding coherent spatial continuity {env_hint}, a steady medium close-up tracks a deliberate small physical action — fingers adjusting fabric or resting against a nearby surface — keeping wardrobe, hair, and room atmosphere 100% unchanged.',
        f'Slow lingering camera framing {env_hint} as the emotional beat settles into quiet stillness, capturing natural eye movement, ambient dust or rain reflections, and an unhurried visual transition toward the end of the scene.',
        f'Measured closing angle {env_hint} pulling back slightly to frame the subject in full environmental context, preserving lighting direction and physical posture cleanly to the final frame.',
    ]
    out: List[str] = []
    for k in range(max(0, int(need_count))):
        body = cont_templates[(len(existing_shots) + k) % len(cont_templates)]
        if include_dialogue and k == 0 and not re.search(r'<d>|["“”]', existing_shots[-1] if existing_shots else ''):
            line = '<d>[Swedish] "Bara en sekund till..."</d>' if lang == 'Swedish' else '<d>[English] "Just a second more..."</d>'
            body = f'{body} {line}'
        out.append(body)
    return out


def expand_single_scene_missing_shots(
    scene_prompt: str,
    target_shots: int = 0,
    scene_duration_sec: float = 20.0,
    temporal_window_horizon: str = 'auto',
    dialogue_mode: str = 'follow_02',
    style_target: str = 'cinematic 35mm',
    lighting_ambient: str = 'auto',
    camera_movement: str = 'auto',
    audio_soundtrack_mode: str = 'sfx_and_speech',
    content_rating_mode: str = '',
    vlm_model_name: str = '',
    lm_studio_endpoint: str = '',
    compiler_seed: int = 42,
    use_llm: bool = True,
) -> Dict[str, Any]:
    """
    Expands an existing scene card by generating ONLY the missing continuation [Shot K..T] blocks
    needed to fill the scene's target shot budget when duration is increased.
    """
    raw_in = str(scene_prompt or '').strip()
    if not raw_in:
        return {'status': 'error', 'message': 'Scenkortet saknar prompttext att utöka.'}

    budget = int(target_shots) if int(target_shots or 0) > 0 else compute_target_shot_budget(scene_duration_sec, temporal_window_horizon)
    budget = max(1, min(36, budget))
    preamble, existing_shots = split_scene_prompt_preamble_and_shots(raw_in)

    # If the user wrote plain prose without [Shot 1], convert prose to [Shot 1] cleanly so new shots append naturally
    if not existing_shots:
        existing_shots = [preamble]
        preamble = ''

    need = max(0, budget - len(existing_shots))
    if need == 0:
        final_p = compose_scene_prompt_from_parts(preamble, existing_shots)
        return {
            'status': 'ok',
            'prompt': final_p,
            'added_shots': [],
            'shot_count': len(existing_shots),
            'target_shot_budget': budget,
            'backend_used': 'noop_already_full',
        }

    include_dialogue = _should_include_dialogue(dialogue_mode, audio_soundtrack_mode)
    start_num = len(existing_shots) + 1
    end_num = budget
    needed_headers = ', '.join(f'[Shot {k}]' for k in range(start_num, end_num + 1))

    sys_prompt = (
        'You are an elite cinematography continuity writer extending ONE existing scene in EZ Cinematrix.\n'
        'STRICT RULES:\n'
        f'- Output ONLY the new continuation shot blocks: {needed_headers}.\n'
        '- Do NOT rewrite or repeat earlier shots, do NOT change location, do NOT repeat outfit inventories.\n'
        '- Continue seamlessly from the exact ending posture, lighting, mood, and physical environment of the previous shot.\n'
        '- Each shot should be 1-3 concrete visual sentences describing framing, natural movement, expression, and sound.\n'
    )
    user_prompt = (
        f'EXISTING SCENE CONTEXT:\n{raw_in}\n\n'
        f'STYLE: {style_target or "cinematic 35mm"} | LIGHTING: {lighting_ambient or "auto"} | CAMERA: {camera_movement or "auto"} | RATING: {content_rating_mode or "cinematic"}\n'
        f'DIALOGUE: {"Optional natural brief continuation line if it fits organically." if include_dialogue else "Strictly NO dialogue, pure visual & foley only."}\n'
        f'TASK: Write ONLY {needed_headers} ({need} new continuation shot(s)) matching this exact scene.\n'
    )

    llm_raw, backend_used, is_pro_vault = _run_local_allan_ballan_text_llm(
        system_prompt=sys_prompt,
        user_prompt=user_prompt,
        vlm_model_name=vlm_model_name,
        lm_studio_endpoint=lm_studio_endpoint,
        compiler_seed=compiler_seed,
        max_tokens=max(700, 260 * need),
        use_llm=use_llm,
    )

    new_shots: List[str] = []
    if llm_raw:
        _, parsed_new = split_scene_prompt_preamble_and_shots(llm_raw)
        if parsed_new:
            new_shots = parsed_new[:need]
        else:
            # Fallback split by blank paragraphs if LLM omitted [Shot K] brackets
            paras = [re.sub(r'\s+', ' ', p).strip() for p in re.split(r'\n\s*\n+', llm_raw) if p.strip()]
            new_shots = paras[:need]

    if len(new_shots) < need:
        extra = _build_deterministic_continuation_shots(
            preamble=preamble,
            existing_shots=existing_shots + new_shots,
            need_count=need - len(new_shots),
            include_dialogue=include_dialogue,
        )
        new_shots.extend(extra)
        if not llm_raw:
            backend_used = 'deterministic_fallback'

    all_shots = existing_shots + new_shots[:need]
    merged_prompt = auto_wrap_quoted_dialogue_tags(compose_scene_prompt_from_parts(preamble, all_shots))
    return {
        'status': 'ok',
        'prompt': merged_prompt,
        'added_shots': new_shots[:need],
        'shot_count': len(all_shots),
        'target_shot_budget': budget,
        'backend_used': backend_used,
        'allan_ballan_pro': bool(is_pro_vault),
    }


_EZ_SHARED_COND_CACHE: Dict[str, Any] = {}
_EZ_SHARED_COND_CACHE_MAX = 64


def offload_conditioning_to_cpu(cond_obj: Any) -> Any:
    """Safely detaches and moves ComfyUI conditioning tensors (and pooled_output dicts) to CPU RAM."""
    if cond_obj is None:
        return None
    try:
        import torch as _t
    except Exception:
        _t = None

    def _mv(v):
        if _t is not None and isinstance(v, _t.Tensor):
            return v.detach().cpu()
        if isinstance(v, dict):
            return {k: _mv(val) for k, val in v.items()}
        if isinstance(v, list):
            return [_mv(x) for x in v]
        if isinstance(v, tuple):
            return tuple(_mv(x) for x in v)
        return v

    return _mv(cond_obj)


def clear_shared_conditioning_cache() -> int:
    count = len(_EZ_SHARED_COND_CACHE)
    _EZ_SHARED_COND_CACHE.clear()
    return count


def get_or_encode_cached_conditioning(
    clip_obj: Any,
    text: str,
    *,
    namespace: str = 'default',
    role: str = 'pos',
    validator=None,
    offload_cpu: bool = True,
) -> Tuple[Any, bool]:
    """
    Bounded CPU-backed conditioning cache shared by Image [04] and Video [05]/[06] multi-prompt batches.
    Deduplicates identical prompt/negative encodings (e.g. 20 cards sharing 1 negative prompt = 1 CLIP call).
    Returns (conditioning, cache_hit_bool).
    """
    import hashlib
    clean_txt = str(text or '')
    clip_uid = str(getattr(clip_obj, '_ez_clip_ns', None) or id(clip_obj))
    txt_hash = hashlib.sha256(clean_txt.encode('utf-8', errors='ignore')).hexdigest()[:24]
    c_key = f'{namespace}|{role}|{clip_uid}|{txt_hash}'
    cached = _EZ_SHARED_COND_CACHE.get(c_key)
    if cached is not None:
        if validator is None or bool(validator(cached)):
            # Refresh LRU insertion order
            _EZ_SHARED_COND_CACHE.pop(c_key, None)
            _EZ_SHARED_COND_CACHE[c_key] = cached
            return cached, True
        _EZ_SHARED_COND_CACHE.pop(c_key, None)
    toks = clip_obj.tokenize(clean_txt)
    encoded = clip_obj.encode_from_tokens_scheduled(toks)
    if offload_cpu:
        encoded = offload_conditioning_to_cpu(encoded)
    if validator is None or bool(validator(encoded)):
        while len(_EZ_SHARED_COND_CACHE) >= _EZ_SHARED_COND_CACHE_MAX:
            oldest_k = next(iter(_EZ_SHARED_COND_CACHE))
            _EZ_SHARED_COND_CACHE.pop(oldest_k, None)
        _EZ_SHARED_COND_CACHE[c_key] = encoded
    return encoded, False


register_multi_prompt_promptserver_routes()
