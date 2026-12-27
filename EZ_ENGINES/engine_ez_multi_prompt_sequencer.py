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
import json
import math
import os
import re
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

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


def build_default_scene_refpack_roles(
    prompt_text: str,
    location_shifted: bool = False,
    has_pack_b: bool = False,
    scene_index: int = 1,
) -> Tuple[Dict[str, bool], bool]:
    roles = {k: True for k in REFPACK_ROLE_KEYS}
    is_strict_unclothed = bool(_UNCLOTHED_STRICT_RE.search(str(prompt_text or '')))
    is_wardrobe_shift = detect_unclothed_or_wardrobe_shift(prompt_text)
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
    except Exception:
        pass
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
        except Exception:
            pass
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


def _extract_character_identity_anchor(scene1_preamble: str) -> str:
    """
    Extracts a concise physical character identity anchor (face, eyes, hair, piercings, age)
    from Scene 1's preamble while excluding static framing/background lock phrases.
    """
    txt = re.sub(r'\s+', ' ', str(scene1_preamble or '')).strip()
    if not txt:
        return ''
    traits: List[str] = []
    m_subj = re.search(
        r'(?i)\b(?:portrait\s+of\s+(?:a|an|the)\s+(?:same\s+)?)((?:young|old|middle-aged|\d+-year-old)\s+[a-z\-]+\s+(?:woman|man|girl|boy|person)|(?:woman|man|girl|boy))',
        txt,
    )
    if m_subj:
        traits.append(m_subj.group(1).strip())
    trait_patterns = (
        r'(?i)\b((?:piercing\s+)?(?:icy\s+)?(?:blue|green|brown|hazel|amber|grey|gray|dark)\s+eyes)\b',
        r'(?i)\b((?:sharp,?\s*)?(?:dramatic\s+)?(?:black\s+)?winged\s+eyeliner)\b',
        r'(?i)\b((?:soft\s+)?freckles(?:\s+across\s+the\s+bridge\s+of\s+(?:her|his)\s+nose)?)\b',
        r'(?i)\b((?:small\s+)?(?:gold|silver)\s+(?:hoop\s+)?septum\s+ring)\b',
        r'(?i)\b((?:dark|blonde|red|brown|black|silver),?\s*(?:wispy\s+)?(?:bangs|hair))\b',
    )
    for pat in trait_patterns:
        m = re.search(pat, txt)
        if m:
            val = re.sub(r'\s+', ' ', m.group(1)).strip(' ,.')
            if val and val.lower() not in [t.lower() for t in traits]:
                traits.append(val.lower() if val[0].isupper() and not re.match(r'^(?:Swedish|Norwegian|Danish|Finnish|Japanese|Korean|American|British|French|Italian|German)\b', val) else val)
    if traits:
        return ', '.join(traits[:6])
    for sent in _split_sentences_clean(txt):
        if not _FRAMING_LOCK_CLAUSE_RE.search(sent):
            words = sent.split()
            return ' '.join(words[:24]).rstrip(' ,;:')
    return ''


def _deduplicate_scene_preamble(
    preamble: str,
    ref_sentences: List[set],
    ref_clauses: List[set],
    char_anchor: str,
    ref_locs: Optional[set] = None,
) -> Tuple[str, bool]:
    """
    Removes sentences/clauses repeated verbatim from Scene 1's preamble (especially
    static close-up/crop/background locks) so Scenes 2..N lead with their new location,
    lighting, and action while retaining a concise Character Identity Anchor.
    """
    sents = _split_sentences_clean(preamble)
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
            # Split cleanly on em-dash / semicolon / comma before framing boilerplate or conjunctions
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
                if len(c_toks) <= 2 and not cl_new_locs:
                    deduped = True
                    continue
                kept_clauses.append(cl_clean)
            if kept_clauses:
                joined = '; '.join(kept_clauses).strip()
                if joined and joined[-1] not in '.!?':
                    joined += '.'
                kept_parts.append(joined)
        else:
            kept_parts.append(sent)

    if not deduped:
        return preamble.strip(), False

    location_lead = ' '.join(kept_parts).strip()
    if location_lead:
        location_lead = location_lead[0].upper() + location_lead[1:]
    if char_anchor:
        if location_lead:
            return f'New Location & Setting: {location_lead} (Character continuity: {char_anchor}.)', True
        return f'Character continuity: {char_anchor}.', True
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

    # Build Scene 1 boilerplate reference & Character Identity Anchor for Scenes 2..N
    scene1_pre = parsed_scenes[0]['preamble'] if parsed_scenes else ''
    char_anchor = _extract_character_identity_anchor(scene1_pre) if len(parsed_scenes) >= 2 else ''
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
        preamble_out = ps['preamble']
        deduped_flag = False
        if idx >= 2 and len(parsed_scenes) >= 2 and preamble_out:
            preamble_out, deduped_flag = _deduplicate_scene_preamble(
                preamble_out, ref_sents, ref_clauses, char_anchor, ref_locs=scene1_pre_locs
            )

        shots = ps['shots']
        shot_count = len(shots)
        if ps['explicit_dur'] is not None:
            dur_s = ps['explicit_dur']
        elif shot_count >= 1:
            dur_s = max(5.0, min(60.0, float(shot_count * 5)))
        else:
            dur_s = max(2.0, min(180.0, float(default_duration_sec or 10.0)))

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
        if ps['no_outfit_tag']:
            rp_roles['outfit'] = False
            outfit_auto_off = True
        if ps['no_loc_tag']:
            rp_roles['location'] = False

        loc_summary = ', '.join((new_locs or ps['loc_tokens'])[:4])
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
            'location_summary': loc_summary,
            'boilerplate_deduped': bool(deduped_flag),
            'has_dialogue': bool(ps['has_dialogue']),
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
            except Exception:
                pass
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


def load_or_init_project_manifest(
    project_id: str,
    scenes: Optional[List[Dict]] = None,
    mode: str = 'video_movie',
    stitch_transition: str = 'micro_audio_xfade',
    base_dir: str = '',
) -> Tuple[Path, Dict]:
    clean_pid = sanitize_project_id(project_id)
    proj_dir = get_movies_output_root(base_dir) / clean_pid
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
            'master_video_path': '',
        }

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
            for keep_k in ('video_path', 'image_path', 'last_frame_path', 'staged_input_name', 'status', 'seed'):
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
    except Exception:
        pass
    return ''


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
) -> Dict:
    """
    Records a completed scene checkpoint into `manifest.json`, copies the clip into the
    project directory (`scene_XX.mp4`), ensures `scene_XX_last_frame.png` exists, and stages
    that last frame into ComfyUI's `input/ez_sequencer/` folder for the next scene.
    """
    proj_dir, manifest = load_or_init_project_manifest(project_id, base_dir=base_dir)
    clean_sid = re.sub(r'[^a-zA-Z0-9_-]+', '_', str(scene_id or f'scene_{scene_index:02d}')).strip('_-') or f'scene_{scene_index:02d}'

    stored_video = str(video_path or '').strip()
    if stored_video and Path(stored_video).is_file():
        src_v = Path(stored_video)
        dst_v = proj_dir / f'{clean_sid}{src_v.suffix or ".mp4"}'
        if src_v.resolve() != dst_v.resolve():
            shutil.copy2(str(src_v), str(dst_v))
        stored_video = str(dst_v)

    stored_image = str(image_path or '').strip()
    if stored_image and Path(stored_image).is_file():
        src_i = Path(stored_image)
        dst_i = proj_dir / f'{clean_sid}_keyframe{src_i.suffix or ".png"}'
        if src_i.resolve() != dst_i.resolve():
            shutil.copy2(str(src_i), str(dst_i))
        stored_image = str(dst_i)

    stored_last = str(last_frame_path or '').strip()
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

    scenes = list(manifest.get('scenes') or [])
    entry = None
    for s in scenes:
        if isinstance(s, dict) and str(s.get('id')) == clean_sid:
            entry = s
            break
    if entry is None:
        entry = {'id': clean_sid, 'index': int(scene_index or len(scenes) + 1), 'enabled': True}
        scenes.append(entry)

    entry.update({
        'index': int(scene_index or entry.get('index') or 1),
        'prompt': str(prompt or entry.get('prompt') or ''),
        'video_path': stored_video,
        'image_path': stored_image,
        'last_frame_path': stored_last,
        'staged_input_name': staged_input,
        'refpack_file': str(refpack_file or entry.get('refpack_file') or ''),
        'continuity_mode': str(continuity_mode or entry.get('continuity_mode') or ''),
        'duration_sec': float(duration_sec or entry.get('duration_sec') or 0.0),
        'seed': int(seed or entry.get('seed') or 0),
        'status': 'done',
        'completed_at': datetime.now().isoformat(timespec='seconds'),
    })
    scenes.sort(key=lambda x: int(x.get('index') or 0))
    manifest['scenes'] = scenes
    manifest['updated_at'] = datetime.now().isoformat(timespec='seconds')
    (proj_dir / 'manifest.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding='utf-8')
    return {
        'status': 'ok',
        'project_id': manifest['project_id'],
        'scene': entry,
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
        except Exception:
            pass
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
        except Exception:
            pass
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
    except Exception:
        pass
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
            except Exception:
                pass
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
    except Exception:
        pass
    return None


def _first_audio_in_dir(dir_path: Path) -> Optional[Path]:
    """Returns the first sorted supported audio file inside a directory, or None."""
    try:
        if dir_path.is_dir():
            for child in sorted(dir_path.iterdir(), key=lambda x: x.name.lower()):
                if child.is_file() and child.suffix.lower() in _SEQUENCER_AUDIO_EXTS:
                    return child
    except Exception:
        pass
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
    except Exception:
        pass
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
    except Exception:
        pass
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

    # 2. Suno Song URL / ID when selected or provided without explicit local file override
    prefer_suno_url = bool(suno_u) and (('suno' in mode_low and 'local' not in mode_low) or not _is_valid_sel(loc_f))
    if prefer_suno_url:
        try:
            from .engine_ez_12_cinematrix_suno_music_studio import _fetch_suno_song_by_url_or_id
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
            print(f'[EZ-SEQ] ⚠️ Suno URL pre-resolve failed ({suno_u}): {exc}')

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

    # 5. Suno URL fallback if local_audio_file didn't resolve
    if suno_u and not prefer_suno_url:
        try:
            from .engine_ez_12_cinematrix_suno_music_studio import _fetch_suno_song_by_url_or_id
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
            print(f'[EZ-SEQ] ⚠️ Suno URL fallback pre-resolve failed ({suno_u}): {exc}')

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
    if has_bgm and any_audio:
        try:
            from .engine_ez_08_cinematrix_cinema_vault import (
                _read_wav_stereo_f32 as _ez08_read_wav,
                _write_wav_stereo_f32 as _ez08_write_wav,
                suppress_leaked_music_preserve_speech_sfx as _ez08_strip_music,
            )
            clean_ts = datetime.now().strftime('%Y%m%d_%H%M%S')
            for i, (c, m) in enumerate(zip(clips, metas)):
                if not m.get('has_audio'):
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
                        clean_arr, strip_d = _ez08_strip_music(raw_arr, sr=48000, strength=0.88)
                        if strip_d.get('applied') and _ez08_write_wav(tmp_ca, clean_arr, sr=48000):
                            cleaned_audio_wavs[i] = tmp_ca
                        else:
                            tmp_ca.unlink(missing_ok=True)
                    else:
                        tmp_ca.unlink(missing_ok=True)
                else:
                    tmp_ca.unlink(missing_ok=True)
            if cleaned_audio_wavs:
                print(f'[EZ-STITCH] 🧹 Rensade läckta musiktoner på {len(cleaned_audio_wavs)} scen(er) före Master Stitch BGM-mix (tal & SFX bevarade).')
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
                filter_parts.append(f'[{a_src_idx}:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo[a{i}]')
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
            # Gentle cinema dialogue ducking only when loud speech hits (preserve audible BGM bed) + stereo mix
            filter_parts.append(f'{a_out_lbl}asplit=2[dlg_main][dlg_sc]')
            filter_parts.append('[bgm][dlg_sc]sidechaincompress=threshold=0.10:ratio=1.5:attack=35:release=450:makeup=1[bgm_duck]')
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
) -> Dict[str, Any]:
    """
    1-Click Hero/Scene RefPack Builder from an existing ComfyUI input image (e.g. EZ [13] Slot 1).
    Encodes the image with MiniMax-H3 Video VAE into `ComfyUI/models/refpacks/<pack_name>.safetensors`
    (+ contact-sheet `.png`) without executing Krea-2 or Video generation, then releases temporary VAE VRAM.
    """
    clean_img = str(image_name or '').strip()
    if not clean_img or clean_img.lower() == 'none':
        return {'status': 'error', 'message': 'No Slot 1 / source image selected to build RefPack from.'}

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

    try:
        from .engine_ez_h3_refpack import build_and_save_h3_refpack
        safe_pack = sanitize_project_id(pack_name or 'hero_character_pack')
        res = build_and_save_h3_refpack(
            vae=video_vae,
            pack_name=safe_pack,
            slots=[{'role': clean_role, 'label': f'{clean_role}_1', 'image': img_tensor}],
            prompt_hint=str(prompt_hint or '').strip(),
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
    return {
        'status': 'ok',
        'filename': fname,
        'path': str(res.get('path') or ''),
        'preview_path': str(res.get('preview_path') or ''),
        'roles': list(res.get('roles') or [clean_role]),
        'refpacks': refpacks,
    }


def register_multi_prompt_promptserver_routes() -> None:
    try:
        from aiohttp import web
        from server import PromptServer
        if getattr(PromptServer, 'instance', None) is None:
            return
        if getattr(PromptServer.instance, '_ez_multi_prompt_routes_bound', False):
            return
        setattr(PromptServer.instance, '_ez_multi_prompt_routes_bound', True)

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
                    ),
                )
                status_code = 200 if res.get('status') == 'ok' else 400
                return web.json_response(res, status=status_code)
            except Exception as exc:
                return web.json_response({'status': 'error', 'message': str(exc)}, status=500)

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
                )
                return web.json_response(res)
            except Exception as exc:
                return web.json_response({'status': 'error', 'message': str(exc)}, status=500)

        @PromptServer.instance.routes.post('/ez_cinematrix/multi_prompt/stitch')
        async def _ez_mp_stitch_route(request):
            try:
                body = await request.json()
                res = stitch_project_scenes_to_master_mp4(
                    project_id=str(body.get('project_id') or ''),
                    scene_video_paths=body.get('scene_video_paths') if isinstance(body.get('scene_video_paths'), list) else None,
                    transition_mode=str(body.get('transition_mode') or 'micro_audio_xfade'),
                    crossfade_ms=int(body.get('crossfade_ms') or 25),
                    bgm_audio_path=str(body.get('bgm_audio_path') or ''),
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
                proj_dir, manifest = load_or_init_project_manifest(pid)
                return web.json_response({'status': 'ok', 'manifest': manifest, 'project_dir': str(proj_dir)})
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
