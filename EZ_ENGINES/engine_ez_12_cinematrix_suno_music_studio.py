# -*- coding: utf-8 -*-
import hashlib
import html
import json
import math
import os
import re
import shutil
import subprocess
import time
import urllib.request
import wave
from pathlib import Path
import numpy as np
import torch
import folder_paths

SUNO_SOURCE_MODES = [
    'Suno Song URL or ID (Auto-Fetch Audio + Lyrics)',
    'Local Audio File (.mp3 / .wav / .flac)',
    'Suno API Generate (v4 / v4.5 / v3.5)',
    'Bypass / Off (Standard Video)',
]

SUNO_PERFORMANCE_MODES = [
    'Auto_Detect_Audio_And_Generate_Scene (Speech / Song / Genre Auto-Prompt)',
    'Lead_Vocal_LipSync (Character Sings Lyrics)',
    'Spoken_Word_Or_Interview_LipSync (Speech / Celebrity / Monologue)',
    'Rhythm_And_Dance (Beat-Driven Motion Only)',
    'Cinematic_Story_Soundtrack (Mood & Pacing Only)',
]

SUNO_DURATION_SYNC_MODES = [
    'Sync Audio Slice to Timeline [02] / Director [06] (Short Clip)',
    'Custom Slice Duration in [12] (Start Offset + Seconds)',
    'Match Full Audio Track Length (Full-Length Music Video)',
]

SUNO_MODEL_PRESETS = [
    'chirp-v4 (Suno v4 Studio)',
    'chirp-v3-5 (Suno v3.5)',
    'chirp-v3-0 (Suno v3.0)',
]

SUNO_LYRICS_MV_PROMPT_MODES = [
    'Auto (Use Lyrics When [02] Prompt Is Empty)',
    'Always Merge Lyrics Storyboard Into [02] Scene',
    'Off (Beat & Lip-Sync Only, Ignore Lyrics for Visual Scene)',
]

_UUID_PATTERN = re.compile(
    r'([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})'
)

_ACTIVE_SUNO_SESSION_CACHE = {'packet': None}


def get_active_suno_session_packet() -> dict:
    pkt = _ACTIVE_SUNO_SESSION_CACHE.get('packet')
    return dict(pkt) if isinstance(pkt, dict) and pkt.get('active') else {}


def _resolve_ffmpeg_binary() -> str:
    found = shutil.which('ffmpeg')
    if found:
        return found
    try:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and os.path.exists(exe):
            return exe
    except Exception:
        pass
    here = Path(__file__).resolve()
    for parent in here.parents:
        for cand in (
            parent / 'ffmpeg' / 'bin' / 'ffmpeg.exe',
            parent / 'ffmpeg.exe',
            parent / 'python_embeded' / 'Scripts' / 'ffmpeg.exe',
            parent / 'python_embeded' / 'Library' / 'bin' / 'ffmpeg.exe',
            parent / 'python_embedded' / 'Scripts' / 'ffmpeg.exe',
            parent / 'python_embedded' / 'Library' / 'bin' / 'ffmpeg.exe',
        ):
            if cand.exists():
                return str(cand)
    return ''


def discover_local_audio_files() -> list:
    discovered = ['None (Use Suno URL, Custom Path or API)']
    audio_exts = ('.mp3', '.wav', '.flac', '.ogg', '.m4a')
    search_roots = []
    try:
        in_dir = Path(folder_paths.get_input_directory())
        search_roots.extend([in_dir, in_dir / 'music', in_dir / 'suno_cache'])
    except Exception:
        pass
    try:
        out_dir = Path(folder_paths.get_output_directory())
        search_roots.append(out_dir)
    except Exception:
        pass
    try:
        models_dir = Path(folder_paths.models_dir)
        search_roots.append(models_dir / 'music')
    except Exception:
        pass
    seen = set(discovered)
    for root in search_roots:
        if not root or not root.exists():
            continue
        try:
            for f in sorted(root.rglob('*')):
                if f.is_file() and f.suffix.lower() in audio_exts:
                    try:
                        rel = str(
                            f.relative_to(root.parent if root.name in ('music', 'suno_cache') else root)
                        ).replace('\\', '/')
                    except Exception:
                        rel = f.name
                    if rel not in seen:
                        seen.add(rel)
                        discovered.append(rel)
        except Exception:
            continue
    return discovered


def _resolve_suno_credentials_file() -> Path:
    here = Path(__file__).resolve().parent
    pkg_root = here.parent
    for cand_dir in (
        pkg_root.parent.parent / 'CONFIG',
        Path('D:/ComfyUI_windows_portable/EZ_Studio_DevTools/CONFIG'),
        Path('D:/EZ_Studio_DevTools/CONFIG'),
        pkg_root,
    ):
        if cand_dir.exists():
            return cand_dir / 'suno_credentials.json'
    return pkg_root / 'suno_credentials.json'


def _load_or_save_suno_credentials(api_endpoint: str, api_key: str) -> tuple:
    cfg_path = _resolve_suno_credentials_file()
    saved = {}
    if cfg_path.exists():
        try:
            saved = json.loads(cfg_path.read_text(encoding='utf-8', errors='ignore'))
        except Exception:
            saved = {}
    clean_ep = str(api_endpoint or '').strip()
    clean_key = str(api_key or '').strip()
    updated = False
    if clean_ep and clean_ep != saved.get('suno_api_endpoint', ''):
        saved['suno_api_endpoint'] = clean_ep
        updated = True
    elif not clean_ep:
        clean_ep = str(saved.get('suno_api_endpoint', 'https://api.sunoapi.org/api/v1/generate')).strip()
    if clean_key and not clean_key.startswith('***') and clean_key != saved.get('suno_api_key', ''):
        saved['suno_api_key'] = clean_key
        updated = True
    elif not clean_key or clean_key.startswith('***'):
        clean_key = str(saved.get('suno_api_key', os.environ.get('SUNO_API_KEY', ''))).strip()
    if updated:
        try:
            cfg_path.parent.mkdir(parents=True, exist_ok=True)
            cfg_path.write_text(json.dumps(saved, indent=2), encoding='utf-8')
        except Exception:
            pass
    return (clean_ep, clean_key)


def _save_sidecar_metadata(audio_path: Path, lyrics: str, tags: str, title: str = '') -> None:
    if not audio_path or not audio_path.parent.exists():
        return
    try:
        meta_path = audio_path.with_suffix('.suno.json')
        payload = {
            'title': str(title or audio_path.stem),
            'lyrics': str(lyrics or '').strip(),
            'tags': str(tags or '').strip(),
            'audio_file': audio_path.name,
        }
        meta_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding='utf-8')
    except Exception:
        pass


def _decode_unicode_escapes(raw_str: str) -> str:
    txt = str(raw_str or '').strip()
    if '\\u' in txt:
        txt = re.sub(r'\\u([0-9a-fA-F]{4})', lambda m: chr(int(m.group(1), 16)), txt)
    return html.unescape(txt).strip()


def _clean_suno_lyrics_str(raw_str: str) -> str:
    txt = _decode_unicode_escapes(raw_str)
    if not txt or 'listen and make your own on suno' in txt.lower():
        return ''
    if re.match(r'^\$[0-9a-fA-F]{1,8}$', txt):
        return ''
    return txt


def _resolve_rsc_flight_pointer(pointer_str: str, flight_stream: str) -> str:
    val = str(pointer_str or '').strip()
    if not re.match(r'^\$[0-9a-fA-F]{1,8}$', val) or not flight_stream:
        return val
    ref_id = val[1:]
    m_t = re.search(rf'(?:^|\n){re.escape(ref_id)}:T([0-9a-fA-F]+),', flight_stream)
    if m_t:
        byte_len = int(m_t.group(1), 16)
        raw_slice = flight_stream[m_t.end():].encode('utf-8')[:byte_len]
        return raw_slice.decode('utf-8', errors='ignore').strip()
    m_q = re.search(rf'(?:^|\n){re.escape(ref_id)}:"((?:[^"\\]|\\.)*)"', flight_stream)
    if m_q:
        return _decode_unicode_escapes(m_q.group(1).replace('\\n', '\n').replace('\\"', '"'))
    return ''


def _load_sidecar_or_embedded_lyrics(audio_path: Path) -> tuple:
    if not audio_path or not audio_path.exists():
        return ('', '', '')
    for ext in ('.suno.json', '.json', '.txt', '.lrc'):
        cand = audio_path.with_suffix(ext)
        if cand.exists():
            try:
                raw = cand.read_text(encoding='utf-8', errors='ignore').strip()
                if ext.endswith('.json'):
                    data = json.loads(raw)
                    return (
                        _clean_suno_lyrics_str(data.get('lyrics') or data.get('prompt') or ''),
                        _decode_unicode_escapes(data.get('tags') or ''),
                        _decode_unicode_escapes(data.get('title') or audio_path.stem),
                    )
                if raw:
                    return (_clean_suno_lyrics_str(raw), '', audio_path.stem)
            except Exception:
                pass
    ffmpeg_bin = _resolve_ffmpeg_binary()
    ffprobe_bin = ffmpeg_bin.replace('ffmpeg.exe', 'ffprobe.exe') if ffmpeg_bin.endswith('ffmpeg.exe') else (shutil.which('ffprobe') or '')
    if ffprobe_bin and os.path.exists(ffprobe_bin):
        try:
            cmd = [ffprobe_bin, '-v', 'quiet', '-print_format', 'json', '-show_format', str(audio_path)]
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=10, check=False)
            if proc.stdout:
                fmt_tags = json.loads(proc.stdout).get('format', {}).get('tags', {})
                if isinstance(fmt_tags, dict):
                    lyr = ''
                    genre = ''
                    title = ''
                    for k, v in fmt_tags.items():
                        kl = str(k).lower()
                        if 'lyric' in kl or 'unsynced' in kl or kl == 'comment':
                            lyr = str(v).strip()
                        elif kl in ('genre', 'style'):
                            genre = str(v).strip()
                        elif kl == 'title':
                            title = str(v).strip()
                    if lyr:
                        return (lyr, genre, title)
        except Exception:
            pass
    return ('', '', audio_path.stem)


def _is_valid_media_magic_bytes(raw_bytes: bytes) -> bool:
    if not raw_bytes or len(raw_bytes) < 4096:
        return False
    head = raw_bytes[:16]
    if head.startswith(b'ID3') or head.startswith(b'RIFF') or head.startswith(b'fLaC') or head.startswith(b'OggS'):
        return True
    if len(head) >= 8 and head[4:8] in (b'ftyp', b'moov', b'mdat'):
        return True
    if head[0] == 0xFF and (head[1] & 0xE0) == 0xE0:
        return True
    return False


def _fetch_suno_song_by_url_or_id(
    suno_url_or_id: str,
    api_endpoint: str = '',
    api_key: str = '',
) -> tuple:
    raw_in = str(suno_url_or_id or '').strip()
    if not raw_in:
        return (Path(''), '', '', '')
    in_dir = Path(folder_paths.get_input_directory())
    cache_dir = in_dir / 'suno_cache'
    cache_dir.mkdir(parents=True, exist_ok=True)
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8',
        'Referer': 'https://suno.com/',
    }
    page_html = ''
    resolved_url = raw_in
    uuid_match = _UUID_PATTERN.search(raw_in)
    song_uuid = uuid_match.group(1).lower() if uuid_match else ''
    if raw_in.startswith('http') and not song_uuid:
        try:
            req = urllib.request.Request(raw_in, headers=headers)
            with urllib.request.urlopen(req, timeout=25) as resp:
                resolved_url = resp.geturl()
                page_html = resp.read().decode('utf-8', errors='ignore')
            m2 = _UUID_PATTERN.search(resolved_url) or _UUID_PATTERN.search(page_html)
            if m2:
                song_uuid = m2.group(1).lower()
        except Exception as url_err:
            print(f'[EZ-SUNO-12] Shortlink resolve notice: {url_err}')
    if not song_uuid:
        return (Path(''), '', '', '')
    cached_mp3 = cache_dir / f'suno_{song_uuid}.mp3'
    cached_mp4 = cache_dir / f'suno_{song_uuid}.mp4'
    for cand_cached in (cached_mp3, cached_mp4):
        if cand_cached.exists() and cand_cached.stat().st_size > 16384:
            c_lyr, c_tags, c_title = _load_sidecar_or_embedded_lyrics(cand_cached)
            c_lyr = _clean_suno_lyrics_str(c_lyr)
            c_tags = _decode_unicode_escapes(c_tags)
            if c_lyr:
                print(f'[EZ-SUNO-12] ⚡ Loaded cached Suno track & metadata for {song_uuid} ({c_title})')
                return (cand_cached, c_lyr, c_tags, c_title)
    lyrics_found = ''
    tags_found = ''
    title_found = ''
    audio_url_found = ''
    video_url_found = f'https://cdn1.suno.ai/{song_uuid}.mp4'
    unencrypted_media_url = ''
    if not page_html:
        for page_cand in (
            f'https://suno.com/song/{song_uuid}',
            f'https://suno.com/embed/{song_uuid}',
        ):
            try:
                req = urllib.request.Request(page_cand, headers=headers)
                with urllib.request.urlopen(req, timeout=25) as resp:
                    page_html = resp.read().decode('utf-8', errors='ignore')
                if page_html and len(page_html) > 500:
                    break
            except Exception:
                continue
    if page_html:
        flight_parts = []
        for m_fl in re.finditer(r'self\.__next_f\.push\(\[\s*1\s*,\s*"((?:[^"\\]|\\.)*)"\s*\]\)', page_html):
            try:
                flight_parts.append(json.loads('"' + m_fl.group(1) + '"'))
            except Exception:
                pass
        flight_stream = ''.join(flight_parts)
        unescaped = (
            flight_stream
            if len(flight_stream) > 500
            else _decode_unicode_escapes(page_html.replace('\\"', '"').replace('\\n', '\n'))
        )
        schema_idx = unescaped.find('"entity_type":"song_schema"')
        schema_win = (
            unescaped[max(0, schema_idx - 450):min(len(unescaped), schema_idx + 14000)]
            if schema_idx != -1
            else unescaped
        )
        m_vurl = re.search(r'"video_url"\s*:\s*"(https://[^"]+\.mp4)"', schema_win)
        if m_vurl:
            video_url_found = m_vurl.group(1).strip()
        m_aurl = re.search(r'"audio_url"\s*:\s*"(https://[^"]+\.(?:mp3|m4a|wav|ogg))"', schema_win)
        if m_aurl and 'forbidden' not in m_aurl.group(1).lower():
            audio_url_found = m_aurl.group(1).strip()
        for m_med in re.finditer(r'\{[^{}]{10,600}"url"\s*:\s*"(https://[^"]+)"[^{}]{0,400}\}', schema_win):
            obj_txt = m_med.group(0)
            cand_u = m_med.group(1).strip()
            if '"encoding"' not in obj_txt and 'forbidden' not in cand_u.lower():
                unencrypted_media_url = cand_u
                break
        m_ti = re.search(r'"title"\s*:\s*"((?:[^"\\]|\\.){1,240})"', schema_win)
        if m_ti:
            raw_ti = _decode_unicode_escapes(m_ti.group(1)).replace('\\"', '"').strip()
            title_found = _resolve_rsc_flight_pointer(raw_ti, unescaped).strip()
        m_tg = re.search(r'"tags"\s*:\s*"((?:[^"\\]|\\.){2,800})"', schema_win)
        if m_tg:
            raw_tg = _decode_unicode_escapes(m_tg.group(1)).replace('\\"', '"').rstrip('\\').strip()
            tags_found = _resolve_rsc_flight_pointer(raw_tg, unescaped).strip()
        m_pr = re.search(r'"prompt"\s*:\s*"((?:[^"\\]|\\.){1,8000})"', schema_win, re.DOTALL)
        m_gpt = re.search(r'"gpt_description_prompt"\s*:\s*"((?:[^"\\]|\\.){1,3000})"', schema_win, re.DOTALL)
        if m_pr:
            raw_pr = _decode_unicode_escapes(m_pr.group(1)).replace('\\"', '"').rstrip('\\').strip()
            lyrics_found = _clean_suno_lyrics_str(_resolve_rsc_flight_pointer(raw_pr, unescaped))
        if m_gpt:
            raw_gpt = _decode_unicode_escapes(m_gpt.group(1)).replace('\\"', '"').replace('\\[', '[').rstrip('\\').strip()
            gpt_txt = _resolve_rsc_flight_pointer(raw_gpt, unescaped)
            if not lyrics_found or lyrics_found.lower() == '[instrumental]':
                lyrics_found = f'[Instrumental]\n{gpt_txt}'.strip() if gpt_txt else '[Instrumental]'
        if not title_found:
            m_og_t = re.search(
                r'<meta[^>]+property=["\']og:title["\'][^>]+content=["\']([^"\']+)["\']',
                page_html,
                re.IGNORECASE,
            )
            if m_og_t:
                title_found = html.unescape(m_og_t.group(1)).replace(' | Suno', '').strip()
        if not lyrics_found:
            m_og_d = re.search(
                r'<meta[^>]+property=["\']og:description["\'][^>]+content=["\']([^"\']+)["\']',
                page_html,
                re.IGNORECASE,
            )
            if m_og_d:
                desc_txt = html.unescape(m_og_d.group(1)).strip()
                if len(desc_txt) > 20 and 'listen and make your own on suno' not in desc_txt.lower():
                    lyrics_found = desc_txt
        if 'vocal' in title_found.lower() and 'no vocal' not in title_found.lower():
            tags_found = re.sub(r'(?i),?\s*\bno\s+vocals?\b', '', tags_found).strip(', ')
            if lyrics_found.lower().startswith('[instrumental]'):
                lyrics_found = re.sub(r'(?i)^\[instrumental\]\s*', '', lyrics_found).strip()
    active_cached = None
    for cand_c in (cached_mp4, cached_mp3):
        if cand_c.exists() and cand_c.stat().st_size > 16384:
            active_cached = cand_c
            break
    if active_cached is None:
        download_candidates = []
        if audio_url_found and 'forbidden' not in audio_url_found.lower():
            download_candidates.append((audio_url_found, cached_mp3))
        if unencrypted_media_url:
            ext_target = cached_mp4 if unencrypted_media_url.lower().endswith('.mp4') else cached_mp3
            download_candidates.append((unencrypted_media_url, ext_target))
        download_candidates.extend([
            (video_url_found, cached_mp4),
            (f'https://cdn1.suno.ai/{song_uuid}.mp4', cached_mp4),
            (f'https://cdn2.suno.ai/{song_uuid}.mp4', cached_mp4),
            (f'https://cdn1.suno.ai/{song_uuid}.mp3', cached_mp3),
            (f'https://cdn2.suno.ai/{song_uuid}.mp3', cached_mp3),
        ])
        seen_urls = set()
        for cdn_url, target_file in download_candidates:
            if not cdn_url or cdn_url in seen_urls or 'forbidden' in cdn_url.lower():
                continue
            seen_urls.add(cdn_url)
            try:
                dl_req = urllib.request.Request(cdn_url, headers=headers)
                with urllib.request.urlopen(dl_req, timeout=60) as dl_resp:
                    raw_bytes = dl_resp.read()
                if _is_valid_media_magic_bytes(raw_bytes):
                    target_file.write_bytes(raw_bytes)
                    active_cached = target_file
                    break
            except Exception:
                continue
    if active_cached is not None and active_cached.exists() and active_cached.stat().st_size > 16384:
        _save_sidecar_metadata(active_cached, lyrics_found, tags_found, title_found or song_uuid)
        print(
            f'[EZ-SUNO-12] 🎵 Fetched Suno Song ({title_found or song_uuid}) [{active_cached.name}] — Lyrics: {len(lyrics_found)} chars, Tags: {tags_found}'
        )
        return (active_cached, lyrics_found, tags_found, title_found or song_uuid)
    return (Path(''), lyrics_found, tags_found, title_found)


def _write_silent_pcm_wav(out_wav: Path, duration_sec: float, sr: int = 48000) -> Path:
    dur = max(5.0, min(120.0, float(duration_sec or 20.0)))
    n_samples = int(dur * sr)
    pcm = np.zeros((n_samples, 2), dtype=np.int16)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_wav), 'wb') as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return out_wav


def _generate_or_fetch_suno_api_track(
    api_endpoint: str,
    api_key: str,
    suno_model: str,
    song_style_tags: str,
    lyrics_or_prompt: str,
    instrumental_only: bool,
    target_duration_sec: float,
) -> tuple:
    in_dir = Path(folder_paths.get_input_directory())
    cache_dir = in_dir / 'suno_cache'
    cache_dir.mkdir(parents=True, exist_ok=True)
    model_id = str(suno_model or 'chirp-v4').split(' ')[0].strip()
    sig_raw = f'{model_id}|{song_style_tags}|{lyrics_or_prompt}|{bool(instrumental_only)}'
    sig_hash = hashlib.sha256(sig_raw.encode('utf-8')).hexdigest()[:12]
    cached_mp3 = cache_dir / f'suno_{model_id}_{sig_hash}.mp3'
    cached_wav = cache_dir / f'suno_{model_id}_{sig_hash}.wav'
    for cand in (cached_mp3, cached_wav):
        if cand.exists() and cand.stat().st_size > 4096:
            c_lyr, c_tags, c_title = _load_sidecar_or_embedded_lyrics(cand)
            return (cand, c_lyr or lyrics_or_prompt, c_tags or song_style_tags, c_title)
    api_lyrics = str(lyrics_or_prompt or '').strip()
    api_tags = str(song_style_tags or '').strip()
    api_title = f'EZ_Cinematrix_{sig_hash}'
    if api_endpoint.startswith('http') and api_key:
        try:
            payload = {
                'prompt': api_lyrics,
                'tags': api_tags or 'cinematic synthwave, 124 bpm',
                'mv': model_id,
                'model': model_id,
                'make_instrumental': bool(instrumental_only),
                'customMode': True,
                'instrumental': bool(instrumental_only),
                'title': api_title,
            }
            headers = {
                'Content-Type': 'application/json',
                'Authorization': f'Bearer {api_key}',
                'api-key': api_key,
            }
            req = urllib.request.Request(
                api_endpoint,
                data=json.dumps(payload).encode('utf-8'),
                headers=headers,
                method='POST',
            )
            with urllib.request.urlopen(req, timeout=90) as resp:
                body = json.loads(resp.read().decode('utf-8', errors='ignore'))
            audio_url = ''
            clip_obj = {}
            if isinstance(body, dict):
                clip_obj = body
                audio_url = str(body.get('audio_url') or body.get('song_path') or '')
                if isinstance(body.get('data'), list) and body['data'] and isinstance(body['data'][0], dict):
                    clip_obj = body['data'][0]
                    audio_url = str(clip_obj.get('audio_url') or clip_obj.get('stream_audio_url') or audio_url)
                elif isinstance(body.get('clips'), list) and body['clips'] and isinstance(body['clips'][0], dict):
                    clip_obj = body['clips'][0]
                    audio_url = str(clip_obj.get('audio_url') or audio_url)
            meta_sub = clip_obj.get('metadata', {}) if isinstance(clip_obj.get('metadata'), dict) else {}
            returned_lyrics = str(
                clip_obj.get('lyric')
                or clip_obj.get('lyrics')
                or meta_sub.get('prompt')
                or clip_obj.get('prompt')
                or api_lyrics
            ).strip()
            returned_tags = str(
                clip_obj.get('tags')
                or meta_sub.get('tags')
                or api_tags
            ).strip()
            returned_title = str(clip_obj.get('title') or api_title).strip()
            if returned_lyrics:
                api_lyrics = returned_lyrics
            if returned_tags:
                api_tags = returned_tags
            if audio_url.startswith('http'):
                dl_req = urllib.request.Request(audio_url, headers={'User-Agent': 'Mozilla/5.0'})
                with urllib.request.urlopen(dl_req, timeout=90) as dl_resp:
                    raw_bytes = dl_resp.read()
                if len(raw_bytes) > 4096:
                    target_f = cached_wav if audio_url.lower().endswith('.wav') else cached_mp3
                    target_f.write_bytes(raw_bytes)
                    _save_sidecar_metadata(target_f, api_lyrics, api_tags, returned_title)
                    return (target_f, api_lyrics, api_tags, returned_title)
        except Exception as api_err:
            print(f'[EZ-SUNO-12] Suno API notice: {api_err}')
    return (Path(''), api_lyrics, api_tags, api_title)


def _resolve_local_audio_path(local_audio_file: str, custom_audio_path: str) -> Path:
    cust = str(custom_audio_path or '').strip().strip('"').strip("'")
    if cust:
        cp = Path(cust)
        if cp.exists() and cp.is_file():
            return cp
    sel = str(local_audio_file or '').strip()
    if sel and not sel.startswith('None'):
        for base in (
            Path(folder_paths.get_input_directory()),
            Path(folder_paths.get_output_directory()),
            Path(folder_paths.models_dir) / 'music',
        ):
            cand = base / sel
            if cand.exists() and cand.is_file():
                return cand
            cand_direct = base / Path(sel).name
            if cand_direct.exists() and cand_direct.is_file():
                return cand_direct
    return Path('')


def _decode_audio_with_pyav_fallback(
    source_path: Path,
    out_wav: Path,
    offset_sec: float,
    req_dur_sec: float,
    target_sr: int = 48000,
) -> bool:
    if not source_path or not source_path.exists():
        return False
    try:
        import av
        container = av.open(str(source_path), mode='r')
        if not container.streams.audio:
            container.close()
            return False
        a_stream = container.streams.audio[0]
        resampler = av.AudioResampler(format='fltp', layout='stereo', rate=int(target_sr))
        max_samples = max(256, int(round(req_dur_sec * target_sr)))
        skip_samples = max(0, int(round(offset_sec * target_sr)))
        collected = []
        total_collected = 0
        seen_samples = 0

        def _drain_frames(out_frames) -> bool:
            nonlocal total_collected, seen_samples
            if not isinstance(out_frames, list):
                out_frames = [out_frames] if out_frames is not None else []
            for of in out_frames:
                arr_f = np.asarray(of.to_ndarray(), dtype=np.float32)
                if arr_f.ndim == 2 and arr_f.shape[0] == 2:
                    arr_f = arr_f.T
                elif arr_f.ndim == 2 and arr_f.shape[0] == 1 and arr_f.shape[1] % 2 == 0:
                    arr_f = arr_f.reshape(-1, 2)
                elif arr_f.ndim == 1:
                    arr_f = arr_f.reshape(-1, 2) if arr_f.size % 2 == 0 else np.stack([arr_f, arr_f], axis=-1)
                elif arr_f.ndim != 2 or arr_f.shape[1] != 2:
                    flat = arr_f.reshape(-1)
                    pair_n = (flat.size // 2) * 2
                    if pair_n < 2:
                        continue
                    arr_f = flat[:pair_n].reshape(-1, 2)
                n_s = int(arr_f.shape[0])
                if seen_samples + n_s <= skip_samples:
                    seen_samples += n_s
                    continue
                if seen_samples < skip_samples:
                    cut = skip_samples - seen_samples
                    arr_f = arr_f[cut:]
                    seen_samples = skip_samples
                need = max_samples - total_collected
                if arr_f.shape[0] > need:
                    arr_f = arr_f[:need]
                arr_i16 = np.clip(np.nan_to_num(arr_f, nan=0.0, posinf=1.0, neginf=-1.0) * 32767.0, -32768.0, 32767.0).astype(np.int16)
                collected.append(arr_i16)
                total_collected += int(arr_i16.shape[0])
                if total_collected >= max_samples:
                    return True
            return False

        for frame in container.decode(a_stream):
            if _drain_frames(resampler.resample(frame)):
                break
        if total_collected < max_samples:
            try:
                _drain_frames(resampler.resample(None))
            except Exception:
                pass
        container.close()
        if not collected or total_collected < 256:
            return False
        pcm = np.concatenate(collected, axis=0)
        out_wav.parent.mkdir(parents=True, exist_ok=True)
        with wave.open(str(out_wav), 'wb') as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(int(target_sr))
            wf.writeframes(pcm.tobytes())
        return out_wav.exists() and out_wav.stat().st_size > 1024
    except Exception as pyav_exc:
        print(f'[EZ-12-SUNO] ⚠️ PyAV ljudavkodning avbröts för {source_path}: {pyav_exc}')
        return False


def _decode_and_slice_audio_to_wav(
    source_path: Path,
    start_offset_sec: float,
    target_duration_sec: float,
) -> tuple:
    temp_dir = Path(folder_paths.get_temp_directory())
    temp_dir.mkdir(parents=True, exist_ok=True)
    ffmpeg_bin = _resolve_ffmpeg_binary()
    offset = max(0.0, float(start_offset_sec or 0.0))
    req_dur = max(2.0, float(target_duration_sec or 20.0))
    sig = hashlib.md5(
        f'{source_path}|{offset:.2f}|{req_dur:.2f}|{time.time_ns() // 1000000000}'.encode('utf-8')
    ).hexdigest()[:10]
    master_wav = temp_dir / f'ez_suno_master_{sig}.wav'
    vae_wav = temp_dir / f'ez_suno_32k_{sig}.wav'
    if source_path and source_path.exists() and source_path.is_file():
        if ffmpeg_bin:
            try:
                cmd_master = [
                    ffmpeg_bin, '-y', '-i', str(source_path),
                    '-ss', f'{offset:.3f}', '-t', f'{req_dur:.3f}',
                    '-vn', '-ac', '2', '-ar', '48000',
                    '-c:a', 'pcm_s16le', str(master_wav),
                ]
                subprocess.run(cmd_master, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
                cmd_32k = [
                    ffmpeg_bin, '-y', '-i', str(source_path),
                    '-ss', f'{offset:.3f}', '-t', f'{req_dur:.3f}',
                    '-vn', '-ac', '2', '-ar', '32000',
                    '-c:a', 'pcm_s16le', str(vae_wav),
                ]
                subprocess.run(cmd_32k, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
            except Exception:
                pass
        if not master_wav.exists() or master_wav.stat().st_size < 1024:
            _decode_audio_with_pyav_fallback(source_path, master_wav, offset, req_dur, target_sr=48000)
        if not vae_wav.exists() or vae_wav.stat().st_size < 1024:
            _decode_audio_with_pyav_fallback(source_path, vae_wav, offset, req_dur, target_sr=32000)
    if not master_wav.exists() or master_wav.stat().st_size < 1024:
        print(f'[EZ-12-SUNO] ⚠️ Kunde inte avkoda ljudfil {source_path} — faller tillbaka på tyst WAV.')
        _write_silent_pcm_wav(master_wav, req_dur, sr=48000)
    if not vae_wav.exists() or vae_wav.stat().st_size < 1024:
        _write_silent_pcm_wav(vae_wav, req_dur, sr=32000)
    with wave.open(str(vae_wav), 'rb') as wf:
        n_ch = wf.getnchannels()
        sr = wf.getframerate()
        n_frames = wf.getnframes()
        raw_pcm = wf.readframes(n_frames)
    arr = np.frombuffer(raw_pcm, dtype=np.int16).astype(np.float32) / 32768.0
    if n_ch >= 2:
        arr = arr.reshape(-1, n_ch)[:, :2].T
    else:
        arr = np.stack([arr, arr], axis=0)
    actual_dur = float(arr.shape[1]) / float(max(1, sr))
    waveform_32k = torch.from_numpy(arr).unsqueeze(0).contiguous()
    try:
        vae_wav.unlink()
    except Exception:
        pass
    return (master_wav, waveform_32k, actual_dur, sr)


def _transcribe_audio_speech_to_text(audio_wav_path: Path) -> str:
    if not audio_wav_path or not audio_wav_path.exists():
        return ''
    try:
        from faster_whisper import WhisperModel
        m_dir = Path(folder_paths.models_dir) / 'whisper'
        model_id = str(m_dir) if m_dir.exists() and any(m_dir.iterdir()) else 'base'
        wm = WhisperModel(model_id, device='cpu', compute_type='int8')
        segments, _ = wm.transcribe(str(audio_wav_path), beam_size=3, vad_filter=True)
        lines = [seg.text.strip() for seg in segments if seg.text and seg.text.strip()]
        if lines:
            return '\n'.join(lines)
    except Exception:
        pass
    try:
        import whisper
        w_model = whisper.load_model('base', device='cpu')
        res = w_model.transcribe(str(audio_wav_path), fp16=False)
        txt = str(res.get('text', '') or '').strip()
        if txt:
            return txt
    except Exception:
        pass
    try:
        from transformers import pipeline
        m_dir = Path(folder_paths.models_dir) / 'whisper'
        local_ckpts = [p for p in (m_dir.glob('*') if m_dir.exists() else []) if p.is_dir()]
        if local_ckpts:
            asr = pipeline('automatic-speech-recognition', model=str(local_ckpts[0]), device='cpu')
            out = asr(str(audio_wav_path))
            if isinstance(out, dict) and out.get('text'):
                return str(out['text']).strip()
    except Exception:
        pass
    return ''


def _classify_acoustic_voice_and_scene_blueprint(
    waveform_32k: torch.Tensor,
    sr: int,
    bpm_est: float,
    song_style_tags: str,
    lyrics_or_prompt: str,
    performance_mode: str,
    song_title: str = '',
) -> dict:
    mono = waveform_32k[0].mean(dim=0).detach().cpu().numpy()
    n_s = min(len(mono), int(sr * 12))
    seg = mono[:max(1024, n_s)]
    spec = np.abs(np.fft.rfft(seg))
    freqs = np.fft.rfftfreq(len(seg), d=1.0 / float(max(1, sr)))
    total_e = float(np.sum(spec ** 2) + 1e-9)
    voice_mask = (freqs >= 250.0) & (freqs <= 3400.0)
    sub_mask = (freqs >= 35.0) & (freqs < 180.0)
    voice_ratio = float(np.sum(spec[voice_mask] ** 2)) / total_e
    bass_ratio = float(np.sum(spec[sub_mask] ** 2)) / total_e
    f0_mask = (freqs >= 85.0) & (freqs <= 310.0)
    f0_hz = float(freqs[f0_mask][np.argmax(spec[f0_mask])]) if np.any(f0_mask) else 165.0
    if f0_hz < 145.0:
        voice_desc = 'performer with a deep, resonant baritone vocal timbre'
    elif f0_hz < 180.0:
        voice_desc = 'performer with a warm, natural mid-tenor vocal timbre'
    else:
        voice_desc = 'performer with a clear, emotive alto/soprano vocal timbre'
    perf_str = str(performance_mode or '')
    tags_low = str(song_style_tags or '').lower()
    lyr_low = str(lyrics_or_prompt or '').lower()
    is_inst = ('[instrumental]' in lyr_low) or ('no vocals' in tags_low)
    is_spoken = (
        perf_str.startswith('Spoken_Word')
        or any(k in tags_low for k in ('spoken', 'podcast', 'interview', 'monologue', 'speech', 'talk', 'narration'))
        or (not is_inst and voice_ratio > 0.58 and bass_ratio < 0.16)
    )
    modality = 'SPOKEN_WORD' if is_spoken else ('INSTRUMENTAL_MUSIC' if is_inst else 'VOCAL_SONG')
    clean_dialogue = ' '.join(
        [ln.strip() for ln in str(lyrics_or_prompt or '').splitlines() if ln.strip() and not ln.strip().startswith('[')]
    )[:260]
    vocal_framing = (
        f'preserving the exact camera framing and character anatomy of <Picture 1> with <Subject 1> ({voice_desc}) facing the camera directly, '
        f'direct eye contact, and expressive parted lips actively singing on-camera from 0.0s'
        if modality == 'VOCAL_SONG' and not perf_str.startswith('Rhythm_And_Dance')
        else f'featuring <Subject 1> ({voice_desc})'
    )
    if modality == 'SPOKEN_WORD':
        scene_env = (
            f'Cinematic 35mm sequence of <Subject 1> ({voice_desc}) speaking directly and naturally on camera '
            f'with authentic facial micro-expressions, subtle head nods, and accurate phoneme-level lip-sync'
        )
        if clean_dialogue:
            scene_env += f' delivering the spoken lines: "{clean_dialogue}"'
    elif any(g in tags_low for g in ('cyber', 'synthwave', 'industrial', 'dark synth', 'electro', 'techno')):
        scene_env = (
            f'Cinematic neon-drenched cyberpunk metropolis at night ({bpm_est} BPM {song_style_tags}), '
            f'rain-slicked reflections, volumetric cyan and magenta lighting, {vocal_framing}'
        )
    elif any(g in tags_low for g in ('rock', 'metal', 'punk', 'grunge', 'guitar')):
        scene_env = (
            f'High-energy concert stage with dramatic volumetric spotlights, atmospheric haze, and intense '
            f'{bpm_est} BPM rock performance aesthetics ({song_style_tags}), {vocal_framing}'
        )
    elif any(g in tags_low for g in ('hip hop', 'hip-hop', 'rap', 'trap', 'boom bap', 'drill')):
        scene_env = (
            f'Stylized urban night cinematography with moody anamorphic street lighting, steady framing, '
            f'and rhythmic {bpm_est} BPM hip-hop performance energy ({song_style_tags}), {vocal_framing}'
        )
    elif any(g in tags_low for g in ('pop', 'dance', 'disco', 'house', 'edm', 'club')):
        scene_env = (
            f'Vibrant high-fashion music video studio set with dynamic synchronized LED light walls and '
            f'{bpm_est} BPM performance energy ({song_style_tags}), {vocal_framing}'
        )
    else:
        scene_env = (
            f'Cinematic 35mm music video sequence matching the {bpm_est} BPM mood and genre ({song_style_tags or song_title}), '
            f'dramatic atmospheric lighting and steady framing, {vocal_framing}'
        )
    return {
        'modality': modality,
        'f0_hz': round(f0_hz, 1),
        'voice_profile': voice_desc,
        'auto_scene_prompt': scene_env,
        'is_spoken_word': bool(is_spoken),
    }


_LYRIC_VISUAL_MOTIF_LEXICON = [
    (
        r'\b(?:ocean|sea|waves?|tide|shore|coast|harbor|deep\s+blue|hav|havet|vågor|strand|stranden|kust|djupet)\b',
        'wind-swept coastal horizon with rolling dark ocean waves, sea mist, and shimmering moonlit water reflections',
    ),
    (
        r'\b(?:rain|raining|storm|thunder|lightning|downpour|wet\s+streets?|regn|regnar|stormen|åska|blixt|oväder|våta\s+gator)\b',
        'rain-slicked surfaces with glistening water droplets, dark storm clouds, and crisp specular reflections',
    ),
    (
        r'\b(?:neon|city|skyline|streetlights?|highway|asphalt|downtown|streets|stad|staden|gator|gatljus|motorväg|asfalt)\b',
        'nocturnal urban skyline with glowing neon signage, wet street reflections, and deep anamorphic bokeh lights',
    ),
    (
        r'\b(?:fire|flames?|burning|burn|ashes|embers?|smoke|sparks?|eld|elden|lågor|brinner|aska|glöd|rök|gnistor)\b',
        'drifting golden embers, atmospheric volumetric smoke haze, and dramatic warm amber firelight contrast',
    ),
    (
        r'\b(?:snow|snowing|ice|icy|frost|winter|frozen|blizzard|snö|snöar|is|frost|vinter|frusen|kallt)\b',
        'drifting snow particles in crisp winter air, crystalline frost textures, and cool steel-blue rim lighting',
    ),
    (
        r'\b(?:forest|woods|trees|pine|mountain|valley|meadow|dawn|sunrise|golden\s+hour|skog|skogen|träd|berg|bergen|gryning|soluppgång|äng)\b',
        'misty atmospheric forest and mountain horizon with volumetric golden sunbeams filtering through foliage',
    ),
    (
        r'\b(?:stars?|starlight|moon|moonlight|galaxy|cosmos|space|eclipse|orbit|midnight|natt|natten|midnatt|stjärna|stjärnor|måne|månen|rymden|kosmos|natthimmel)\b',
        'vast starlit night sky with luminous silver lunar rim lighting and deep nocturnal atmospheric haze',
    ),
    (
        r'\b(?:shadow|shadows|throne|crown|cathedral|ruins|castle|sword|gothic|abyss|skugga|skuggor|tron|krona|katedral|ruiner|slott|svärd|mörker)\b',
        'monumental gothic stone architecture with chiaroscuro shafts of light and drifting low floor mist',
    ),
    (
        r'\b(?:dance|dancing|club|strobe|laser|bass|stage|spotlight|crowd|dansa|dansar|klubb|scen|strålkastare|publik)\b',
        'concert-grade music video stage with synchronized volumetric spotlight beams and pulsing atmospheric haze',
    ),
    (
        r'\b(?:mirror|bedroom|window|lonely|tears|whisper|memory|heartbreak|spegel|fönster|ensam|tårar|viskar|minnen|hjärta)\b',
        'intimate moody interior lit by warm tungsten practical lamps near a rain-misted window with shallow f/1.4 bokeh',
    ),
    (
        r'\b(?:drive|driving|car|headlights|train|run|running|escape|chasing|kör|bil|strålkastare|tåg|springer|flyr|jagar)\b',
        'kinetic forward motion along a lit night corridor with streaking ambient lights and wind-swept movement',
    ),
    (
        r'\b(?:cyber|cyberpunk|chrome|digital|machine|matrix|future|wires|hologram|framtid|maskin|krom)\b',
        'sleek futuristic cyberpunk architecture with cyan-and-magenta volumetric fog and brushed chrome reflections',
    ),
]


def _parse_suno_lyric_sections(lyrics_text: str) -> list:
    cleaned = _clean_suno_lyrics_str(lyrics_text)
    if not cleaned:
        return []
    sections = []
    cur_label = 'Opening'
    cur_role = 'verse'
    cur_lines = []

    def _classify_tag(tag_raw: str) -> tuple:
        t_low = tag_raw.strip('[]() ').lower()
        if any(k in t_low for k in ('chorus', 'refräng', 'hook', 'drop', 'climax')):
            return (tag_raw.strip('[] '), 'chorus')
        if any(k in t_low for k in ('pre-chorus', 'pre chorus', 'build', 'brygga')):
            return (tag_raw.strip('[] '), 'pre_chorus')
        if any(k in t_low for k in ('bridge', 'stick', 'interlude', 'solo', 'break')):
            return (tag_raw.strip('[] '), 'bridge')
        if any(k in t_low for k in ('intro', 'opening', 'prelude')):
            return (tag_raw.strip('[] '), 'intro')
        if any(k in t_low for k in ('outro', 'ending', 'fade', 'coda')):
            return (tag_raw.strip('[] '), 'outro')
        return (tag_raw.strip('[] ') or 'Verse', 'verse')

    for raw_ln in cleaned.splitlines():
        ln = raw_ln.strip()
        if not ln:
            if len(cur_lines) >= 3:
                sections.append({'label': cur_label, 'role': cur_role, 'lines': list(cur_lines)})
                cur_lines = []
                cur_label = 'Verse'
                cur_role = 'verse'
            continue
        if re.match(r'^\[[^\]]{1,48}\]$', ln):
            if cur_lines:
                sections.append({'label': cur_label, 'role': cur_role, 'lines': list(cur_lines)})
                cur_lines = []
            if re.search(r'(?i)\b(?:instrumental|guitar\s+solo|synth\s+solo|drum\s+break|drop)\b', ln):
                lbl, rl = _classify_tag(ln)
                sections.append({'label': lbl, 'role': 'instrumental_break', 'lines': []})
                cur_label, cur_role = ('Verse', 'verse')
            else:
                cur_label, cur_role = _classify_tag(ln)
            continue
        stripped_adlib = re.sub(r'\((?:x\d+|\d+x|repeat|ooh+|aah+|yeah+|oh+)\)', '', ln, flags=re.IGNORECASE).strip()
        if stripped_adlib:
            cur_lines.append(stripped_adlib)
    if cur_lines:
        sections.append({'label': cur_label, 'role': cur_role, 'lines': list(cur_lines)})
    return sections


def _extract_visual_motifs_from_lyrics(lyrics_text: str, song_style_tags: str = '', song_title: str = '') -> list:
    lyric_corpus = f'{song_title or ""}\n{lyrics_text or ""}'.lower()
    full_corpus = f'{lyric_corpus}\n{song_style_tags or ""}'.lower()
    scored = []
    for idx, (pat, visual_desc) in enumerate(_LYRIC_VISUAL_MOTIF_LEXICON):
        lyr_hits = len(re.findall(pat, lyric_corpus, flags=re.IGNORECASE))
        all_hits = len(re.findall(pat, full_corpus, flags=re.IGNORECASE))
        if all_hits > 0:
            scored.append((lyr_hits * 3 + all_hits, -idx, visual_desc))
    scored.sort(reverse=True)
    motifs = [desc for _, _, desc in scored[:4]]
    if not motifs:
        tags_low = str(song_style_tags or '').lower()
        if any(g in tags_low for g in ('rock', 'metal', 'punk', 'grunge')):
            motifs.append('dramatic concert stage backlighting, atmospheric haze, and high-contrast anamorphic lens flares')
        elif any(g in tags_low for g in ('pop', 'dance', 'disco', 'edm', 'house')):
            motifs.append('stylized contemporary music video set with dynamic architectural lighting and rich color contrast')
        elif any(g in tags_low for g in ('acoustic', 'folk', 'indie', 'ballad', 'country', 'visa')):
            motifs.append('warm golden-hour natural light, organic textures, and intimate shallow depth-of-field cinematography')
        else:
            motifs.append('atmospheric 35mm anamorphic music video lighting, deep spatial depth, and moody color grading')
    return motifs


def _summarize_section_visual_action(sec: dict, motif_str: str, bpm_val: float, is_locked_stage: bool, wants_lipsync: bool) -> str:
    role = str(sec.get('role', 'verse'))
    sec_text = ' '.join(sec.get('lines', [])).lower()
    sec_scored = []
    for idx, (pat, v_desc) in enumerate(_LYRIC_VISUAL_MOTIF_LEXICON):
        hits = len(re.findall(pat, sec_text, flags=re.IGNORECASE))
        if hits > 0:
            sec_scored.append((hits, -idx, v_desc))
    sec_scored.sort(reverse=True)
    local_motifs = [d for _, _, d in sec_scored[:2]]
    env_clause = ' paired with '.join(local_motifs) if local_motifs else motif_str
    perf_tail = (
        '<Subject 1> sings expressively on camera with natural open-mouth vocal articulation synchronized to the 32kHz audio waveform'
        if wants_lipsync else
        f'<Subject 1> moves with expressive cinematic presence locked to the {bpm_val:.0f} BPM rhythm'
    )
    if is_locked_stage:
        if role == 'chorus':
            return f'Peak chorus intensity ({bpm_val:.0f} BPM) inside {env_clause} with heightened rim lighting while maintaining constant camera framing; {perf_tail}.'
        if role in ('intro', 'bridge', 'outro'):
            return f'Moody atmospheric {role} lighting across {env_clause} at constant camera distance; {perf_tail}.'
        return f'Steady rhythmic {role} performance framed in {env_clause} maintaining consistent shot scale; {perf_tail}.'
    if role == 'chorus':
        return f'High-energy chorus visual crescendo set in {env_clause} with sweeping cinematic camera energy ({bpm_val:.0f} BPM) and dramatic lighting intensity; {perf_tail}.'
    if role == 'pre_chorus':
        return f'Rising visual tension across {env_clause} with subtle push-in momentum building toward the chorus; {perf_tail}.'
    if role == 'bridge':
        return f'Atmospheric contrast bridge scene in {env_clause} with intimate dramatic lighting shift; {perf_tail}.'
    if role == 'instrumental_break':
        return f'Dynamic instrumental visual interlude showcasing {env_clause} and beat-locked physical choreography ({bpm_val:.0f} BPM).'
    if role == 'intro':
        return f'Atmospheric opening establishing shot of {env_clause} introducing <Subject 1> as the music begins; {perf_tail}.'
    if role == 'outro':
        return f'Lingering cinematic finale in {env_clause} with soft atmospheric light falloff; {perf_tail}.'
    return f'Narrative verse scene unfolding within {env_clause} paced to {bpm_val:.0f} BPM; {perf_tail}.'


def compile_music_video_prompt_from_lyrics(
    lyrics_or_prompt: str,
    song_style_tags: str = '',
    song_title: str = '',
    performance_mode: str = '',
    duration_sec: float = 20.0,
    bpm: float = 124.0,
    start_offset_sec: float = 0.0,
    mv_visual_style: str = 'auto',
    lm_studio_endpoint: str = '',
    vlm_model_name: str = '',
    has_reference_subject: bool = False,
    use_llm: bool = False,
) -> dict:
    clean_lyrics = _clean_suno_lyrics_str(lyrics_or_prompt)
    clean_tags = _decode_unicode_escapes(song_style_tags).strip()
    clean_title = _decode_unicode_escapes(song_title).strip()
    eff_dur = max(5.0, float(duration_sec or 20.0))
    eff_bpm = float(bpm or 124.0)
    bpm_m = re.search(r'(\d{2,3})\s*bpm', clean_tags, re.IGNORECASE)
    if bpm_m and (not bpm or abs(eff_bpm - 124.0) < 0.05):
        eff_bpm = float(bpm_m.group(1))
    perf_low = str(performance_mode or '').lower()
    is_inst = ('[instrumental]' in clean_lyrics.lower()) or ('no vocals' in clean_tags.lower())
    wants_lipsync = (not is_inst) and not perf_low.startswith(('rhythm_and_dance', 'cinematic_story_soundtrack'))
    style_low = str(mv_visual_style or 'auto').strip().lower()
    if style_low in ('locked_stage', 'stage', 'performance', 'locked'):
        is_locked_stage = True
    elif style_low in ('story_cuts', 'story', 'multi_scene', 'narrative'):
        is_locked_stage = False
    else:
        is_locked_stage = bool(has_reference_subject and perf_low.startswith('lead_vocal_lipsync'))
    sections = _parse_suno_lyric_sections(clean_lyrics)
    motifs = _extract_visual_motifs_from_lyrics(clean_lyrics, clean_tags, clean_title)
    primary_motif = motifs[0]
    secondary_motif = motifs[1] if len(motifs) > 1 else primary_motif
    n_beats = 3 if eff_dur >= 12.0 else (2 if eff_dur >= 8.0 else 1)
    selected_secs = []
    if sections:
        total_secs = len(sections)
        est_song_len = max(eff_dur + float(start_offset_sec or 0.0), total_secs * 18.0, 90.0)
        start_ratio = min(0.85, max(0.0, float(start_offset_sec or 0.0) / est_song_len))
        base_idx = int(start_ratio * total_secs)
        rem_secs = sections[base_idx:] if base_idx < total_secs else sections
        for b_i in range(n_beats):
            pick_i = min(len(rem_secs) - 1, int(b_i * len(rem_secs) / max(1, n_beats)))
            selected_secs.append(rem_secs[pick_i])
    else:
        selected_secs = [{'label': 'Main Performance', 'role': 'chorus' if eff_bpm >= 118 else 'verse', 'lines': []}]
    ref_clause = (
        'preserving the exact character identity, facial features, species, and outfit from the reference image while '
        if has_reference_subject else ''
    )
    raw_genre_label = clean_tags if clean_tags else (clean_title if clean_title else 'cinematic modern music video')
    genre_with_bpm = raw_genre_label if re.search(r'\bbpm\b', raw_genre_label, re.IGNORECASE) else f'{raw_genre_label}, {eff_bpm:.0f} BPM'
    used_llm = False
    llm_prompt_out = ''
    if use_llm and clean_lyrics and str(lm_studio_endpoint or '').strip().startswith('http'):
        ep_url = str(lm_studio_endpoint).strip()
        try:
            models_url = re.sub(r'/chat/completions/?$', '/models', ep_url)
            resolved_model = ''
            with urllib.request.urlopen(urllib.request.Request(models_url, method='GET'), timeout=1.8) as m_resp:
                if m_resp.status == 200:
                    m_list = json.loads(m_resp.read().decode('utf-8')).get('data', [])
                    if isinstance(m_list, list) and m_list:
                        stem_h = Path(str(vlm_model_name or '').replace('\\', '/')).stem.lower()
                        matched = next((m.get('id') for m in m_list if isinstance(m, dict) and stem_h and stem_h[:12] in str(m.get('id', '')).lower()), None)
                        resolved_model = str(matched or m_list[0].get('id', '') or '')
            if resolved_model or '/chat/completions' in ep_url:
                mode_instr = (
                    'Write ONE continuous locked-stage performance music video scene keeping constant camera framing and cohesive environment.'
                    if is_locked_stage else
                    f'Write a {int(round(eff_dur))}-second cinematic music video visual treatment across {n_beats} chronological visual acts (Opening -> Development -> Chorus Crescendo) inspired by the imagery, emotions, and story of the lyrics.'
                )
                sys_dir = (
                    'You are an elite Music Video Director translating song lyrics and musical style tags into pure visual cinema descriptions in English for an AI video generator. '
                    f'{mode_instr} '
                    'CRITICAL RULES: (1) Translate lyrical themes and metaphors into concrete visual environments, lighting, weather, camera movement, and expressive physical performance by <Subject 1>. '
                    '(2) NEVER quote raw lyrics, NEVER include quotation marks with spoken/sung words, and NEVER request on-screen text, titles, or subtitles. '
                    f"{'(3) State that <Subject 1> sings expressively on camera synchronized to the vocal soundtrack. ' if wants_lipsync else '(3) Focus on purely visual storytelling and rhythmic motion without singing lip-sync. '}"
                    f"{'(4) Preserve the exact character identity and outfit from the reference image. ' if has_reference_subject else ''}"
                    'Output ONLY the clean visual scene prompt paragraph(s) with no markdown commentary.'
                )
                usr_dir = (
                    f"Song Title: {clean_title or 'Untitled'}\n"
                    f"Musical Style & Tempo: {genre_with_bpm}\n"
                    f"Target Clip Duration: {eff_dur:.0f}s (starting at {float(start_offset_sec or 0.0):.1f}s)\n"
                    f"Lyrics:\n{clean_lyrics[:2400]}"
                )
                payload = {
                    'messages': [{'role': 'system', 'content': sys_dir}, {'role': 'user', 'content': usr_dir}],
                    'temperature': 0.35,
                    'max_tokens': 420,
                }
                if resolved_model:
                    payload['model'] = resolved_model
                req = urllib.request.Request(ep_url, data=json.dumps(payload).encode('utf-8'), headers={'Content-Type': 'application/json'}, method='POST')
                with urllib.request.urlopen(req, timeout=18) as c_resp:
                    if c_resp.status == 200:
                        c_data = json.loads(c_resp.read().decode('utf-8'))
                        cand = str(c_data.get('choices', [{}])[0].get('message', {}).get('content', '') or '').strip()
                        cand = re.sub(r'(?is)<think>.*?</think>', '', cand).strip()
                        cand = re.sub(r'"[^"\n]{4,120}"', '', cand)
                        cand = re.sub(r'\s{2,}', ' ', cand).strip()
                        if len(cand) >= 45:
                            llm_prompt_out = cand
                            used_llm = True
        except Exception:
            llm_prompt_out = ''
            used_llm = False
    beat_summaries = []
    for idx, sec in enumerate(selected_secs):
        m_pick = motifs[min(idx, len(motifs) - 1)]
        beat_summaries.append(_summarize_section_visual_action(sec, m_pick, eff_bpm, is_locked_stage, wants_lipsync))
    if llm_prompt_out:
        mv_prompt = llm_prompt_out
    elif is_locked_stage:
        safe_title = clean_title.replace('"', '').replace("'", '').strip()
        title_clause = f' inspired by {safe_title}' if safe_title else ''
        mv_prompt = (
            f'Cinematic 35mm music video performance{title_clause} ({genre_with_bpm}), {ref_clause}'
            f'set within {primary_motif}. {" ".join(beat_summaries)} '
            f'Pure visual cinematography with zero on-screen text or subtitles.'
        ).strip()
    else:
        act_clauses = []
        for a_i, b_sum in enumerate(beat_summaries):
            act_lbl = 'Opening Scene' if a_i == 0 else ('Chorus Crescendo' if a_i == len(beat_summaries) - 1 and len(beat_summaries) > 1 else f'Scene {a_i + 1}')
            act_clauses.append(f'{act_lbl}: {b_sum}')
        atmosphere_bridge = f' seamlessly connecting {primary_motif} with {secondary_motif}' if secondary_motif != primary_motif else f' anchored in {primary_motif}'
        mv_prompt = (
            f'Cinematic {int(round(eff_dur))}-second music video storyboard ({genre_with_bpm}), {ref_clause}'
            f'visually driven by the song\'s lyrical mood and imagery{atmosphere_bridge}.\n'
            + '\n'.join(act_clauses)
            + '\nPure visual storytelling with expressive performance and zero on-screen text, titles, or subtitles.'
        ).strip()
    rec_cont = (
        'locked_stage_environment (Locked Stage & Environment — Music Video / Studio / Dialogue)'
        if is_locked_stage else
        'hollywood_multi_scene_cuts (Hollywood Multi-Scene — Automatic Scene Cuts)'
    )
    rec_audio = (
        'instrumental_bgm_no_vocals (Instrumental Soundtrack — No Vocals)'
        if is_inst else
        'bgm_with_vocals (Music Video / Vocals with Lip-Sync)'
    )
    return {
        'mv_prompt': mv_prompt,
        'section_breakdown': [{'label': s['label'], 'role': s['role'], 'line_count': len(s['lines'])} for s in selected_secs],
        'visual_motifs': motifs,
        'used_llm': used_llm,
        'is_locked_stage': is_locked_stage,
        'wants_lipsync': wants_lipsync,
        'recommended_continuity_mode': rec_cont,
        'recommended_audio_mode': rec_audio,
    }


def extract_4band_viseme_and_beat_envelope(waveform_32k: torch.Tensor, sr: int = 32000, fps: float = 24.0) -> torch.Tensor:
    if not isinstance(waveform_32k, torch.Tensor) or waveform_32k.numel() < 256:
        return torch.zeros((4, 24), dtype=torch.float32)
    mono = waveform_32k[0].mean(dim=0).detach().cpu().float().numpy()
    eff_sr = max(8000, int(sr or 32000))
    eff_fps = max(8.0, float(fps or 24.0))
    win_len = max(256, int(round(eff_sr / eff_fps)))
    n_frames = max(1, len(mono) // win_len)
    trimmed = mono[:n_frames * win_len].reshape(n_frames, win_len)
    hann = np.hanning(win_len).reshape(1, win_len)
    specs = np.abs(np.fft.rfft(trimmed * hann, axis=1))
    freqs = np.fft.rfftfreq(win_len, d=1.0 / float(eff_sr))
    m_jaw = (freqs >= 300.0) & (freqs <= 1000.0)
    m_lip = (freqs > 1000.0) & (freqs <= 3000.0)
    m_sib = (freqs > 3000.0) & (freqs <= 7500.0)
    m_beat = (freqs >= 40.0) & (freqs < 180.0)
    e_jaw = np.sqrt(np.mean(specs[:, m_jaw] ** 2, axis=1) + 1e-10) if np.any(m_jaw) else np.zeros(n_frames, dtype=np.float32)
    e_lip = np.sqrt(np.mean(specs[:, m_lip] ** 2, axis=1) + 1e-10) if np.any(m_lip) else np.zeros(n_frames, dtype=np.float32)
    e_sib = np.sqrt(np.mean(specs[:, m_sib] ** 2, axis=1) + 1e-10) if np.any(m_sib) else np.zeros(n_frames, dtype=np.float32)
    e_beat_raw = np.sqrt(np.mean(specs[:, m_beat] ** 2, axis=1) + 1e-10) if np.any(m_beat) else np.zeros(n_frames, dtype=np.float32)
    e_beat = np.maximum(0.0, np.diff(e_beat_raw, prepend=e_beat_raw[0])) * 1.65 + 0.35 * e_beat_raw
    channels = []
    for arr in (e_jaw, e_lip, e_sib, e_beat):
        p95 = float(np.percentile(arr, 95)) if len(arr) > 2 else float(np.max(arr))
        denom = max(1e-05, p95)
        norm_c = np.clip(arr / denom, 0.0, 1.0).astype(np.float32)
        channels.append(norm_c)
    return torch.from_numpy(np.stack(channels, axis=0)).contiguous()


def _analyze_waveform_bpm_and_acts(
    waveform_32k: torch.Tensor,
    duration_sec: float,
    lyrics_or_prompt: str,
    performance_mode: str,
    song_style_tags: str,
    song_title: str = '',
    continuity_hint: str = '',
) -> dict:
    w = waveform_32k[0].detach().cpu().numpy() if (isinstance(waveform_32k, torch.Tensor) and waveform_32k.ndim >= 3) else np.zeros((2, 32000), dtype=np.float32)
    mono = waveform_32k[0].mean(dim=0).detach().cpu().numpy()
    sr = 32000
    hop = 512
    n_frames = max(1, len(mono) // hop)
    trimmed = mono[:n_frames * hop].reshape(n_frames, hop)
    rms_env = np.sqrt(np.mean(trimmed ** 2, axis=1) + 1e-8)
    onset_env = np.maximum(0.0, np.diff(rms_env, prepend=rms_env[0]))
    env_fps = float(sr) / float(hop)
    min_lag = max(1, int(round(env_fps * 60.0 / 175.0)))
    max_lag = min(len(onset_env) - 1, int(round(env_fps * 60.0 / 72.0)))
    bpm_est = 124.0
    if max_lag > min_lag + 2:
        centered = onset_env - np.mean(onset_env)
        best_lag = min_lag
        best_corr = -1e9
        for lag in range(min_lag, max_lag + 1):
            c = float(np.dot(centered[:-lag], centered[lag:]))
            if c > best_corr:
                best_corr = c
                best_lag = lag
        bpm_est = round(float(env_fps * 60.0 / float(best_lag)), 1)
    bpm_tag = re.search(r'(\d{2,3})\s*bpm', str(song_style_tags or ''), re.IGNORECASE)
    if bpm_tag:
        bpm_est = float(bpm_tag.group(1))
    voice_scene = _classify_acoustic_voice_and_scene_blueprint(
        waveform_32k=waveform_32k,
        sr=sr,
        bpm_est=bpm_est,
        song_style_tags=song_style_tags,
        lyrics_or_prompt=lyrics_or_prompt,
        performance_mode=performance_mode,
        song_title=song_title,
    )
    thresh = float(np.mean(onset_env) + 1.15 * np.std(onset_env))
    beat_times = []
    last_beat_t = -1.0
    min_beat_gap = 60.0 / max(80.0, min(180.0, bpm_est)) * 0.75
    for idx, val in enumerate(onset_env):
        t_sec = float(idx) / env_fps
        if val >= thresh and (t_sec - last_beat_t) >= min_beat_gap:
            beat_times.append(round(t_sec, 2))
            last_beat_t = t_sec
    raw_lines = [
        ln.strip()
        for ln in str(lyrics_or_prompt or '').splitlines()
        if ln.strip() and not ln.strip().startswith('[')
    ]
    n_acts = max(1, int(math.ceil(max(5.0, duration_sec) / 5.0)))
    global_rms_mean = float(np.mean(rms_env) + 1e-6)
    acts = []
    perf_str = str(performance_mode or '')
    is_spoken = voice_scene['is_spoken_word'] or perf_str.startswith('Spoken_Word')
    is_auto = perf_str.startswith('Auto_Detect')
    is_lipsync = (
        perf_str.startswith('Lead_Vocal_LipSync')
        or is_spoken
        or (is_auto and voice_scene['modality'] in ('SPOKEN_WORD', 'VOCAL_SONG'))
    )
    is_dance = perf_str.startswith('Rhythm_And_Dance') or (is_auto and voice_scene['modality'] == 'INSTRUMENTAL_MUSIC')
    center_w = 0.5 * (w[0] + w[1]) if (w.ndim == 2 and w.shape[0] >= 2) else mono
    for act_i in range(n_acts):
        s_t = round(act_i * 5.0, 1)
        e_t = round(min(duration_sec, (act_i + 1) * 5.0), 1)
        i0 = int(s_t * env_fps)
        i1 = max(i0 + 1, int(e_t * env_fps))
        seg_rms = float(np.mean(rms_env[i0:min(len(rms_env), i1)])) if i0 < len(rms_env) else global_rms_mean
        ratio = seg_rms / global_rms_mean
        w_s0 = min(len(center_w), int(s_t * sr))
        w_s1 = min(len(center_w), max(w_s0 + 1, int(e_t * sr)))
        act_slice = center_w[w_s0:w_s1]
        sub_cues = []
        act_voc_active = 0
        n_secs = max(1, int(round(e_t - s_t)))
        for sec_k in range(n_secs):
            k0 = min(len(act_slice), int(sec_k * sr))
            k1 = min(len(act_slice), int((sec_k + 1) * sr))
            sec_w = act_slice[k0:k1]
            if len(sec_w) >= 256:
                spec_s = np.abs(np.fft.rfft(sec_w * np.hanning(len(sec_w))))
                f_s = np.fft.rfftfreq(len(sec_w), d=1.0 / float(sr))
                tot_e = float(np.sum(spec_s ** 2)) + 1e-09
                voc_e = float(np.sum(spec_s[(f_s >= 280.0) & (f_s <= 3400.0)] ** 2))
                sec_rms = float(np.sqrt(np.mean(sec_w ** 2)))
                is_v_sec = (voc_e / tot_e >= 0.34) and (sec_rms >= global_rms_mean * 0.48)
            else:
                is_v_sec = ratio >= 0.85
            if is_v_sec:
                act_voc_active += 1
            sub_cues.append(f'{s_t + sec_k:.0f}s-{min(e_t, s_t + sec_k + 1):.0f}s:{"VOCAL_SYLLABLES" if is_v_sec else "INSTRUMENTAL_BREATH"}')
        voc_density = float(act_voc_active) / float(max(1, n_secs))
        if is_spoken:
            energy_tag = 'EMPHATIC_SPEECH' if ratio >= 1.12 else 'CALM_DIALOGUE'
            cam_cue = 'Continuous static camera framing locked to <Picture 1> maintaining constant medium-wide shot distance'
        elif is_lipsync:
            energy_tag = 'HIGH_DROP_CHORUS' if ratio >= 1.15 else ('LOW_INTRO_BRIDGE' if ratio <= 0.85 else 'MID_VERSE_VOCAL')
            cam_cue = f'Continuous static tripod master camera framing ({bpm_est} BPM) preserving the exact constant wide-to-medium camera distance, full posture scale, character anatomy, and outfit of <Picture 1>'
        elif ratio >= 1.18:
            energy_tag = 'HIGH_DROP_CHORUS'
            cam_cue = f'High-energy {bpm_est} BPM chorus groove with vibrant lighting reactivity while preserving the exact framing of <Picture 1>'
        elif ratio <= 0.85:
            energy_tag = 'LOW_INTRO_BRIDGE'
            cam_cue = f'Atmospheric {bpm_est} BPM melodic intro/bridge preserving the continuous camera framing of <Picture 1>'
        else:
            energy_tag = 'MID_VERSE_GROOVE'
            cam_cue = f'Steady {bpm_est} BPM verse groove with beat-locked subject movement in the exact framing of <Picture 1>'
        lyric_slice = ''
        if raw_lines:
            l_start = int(act_i * len(raw_lines) / max(1, n_acts))
            l_end = max(l_start + 1, int((act_i + 1) * len(raw_lines) / max(1, n_acts)))
            lyric_slice = ' / '.join(raw_lines[l_start:min(len(raw_lines), max(l_start + 1, min(l_end, l_start + 2)))])
        env_window_str = ', '.join(sub_cues)
        if is_spoken:
            perf_cue = '<Subject 1> remains in the exact posture and shot distance of <Picture 1> with natural vocal phrasing synchronized to the 32kHz audio waveform without synthetic text-to-speech narration'
        elif is_lipsync:
            perf_cue = '<Subject 1> remains in the exact posture, full-body scale, and camera distance of <Picture 1>, singing naturally in frame-accurate synchronization with the conditioned 32kHz vocal waveform (never zooming in, never cutting to a face close-up, never turning back, and never reading raw text strings aloud)'
        elif is_dance:
            perf_cue = f'<Subject 1> moves in tight physical synchronization with the {bpm_est} BPM beat transients'
        else:
            perf_cue = f'Cinematic visual pacing synchronized to the {bpm_est} BPM soundtrack ({energy_tag})'
        acts.append({
            'act': act_i + 1,
            'start_s': s_t,
            'end_s': e_t,
            'energy': energy_tag,
            'vocal_density': round(voc_density, 2),
            'envelope_cues': env_window_str,
            'lyric': lyric_slice,
            'directive': f'{cam_cue}; {perf_cue}.',
        })
    shot_lyrics = []
    shot_vocal_cues = []
    for s_idx in range(3):
        shot_vocal_cues.append('')
        shot_lyrics.append('')
    cont_hint_low = str(continuity_hint or '').strip().lower()
    is_dynamic_mv_cont = any(k in cont_hint_low for k in ('hollywood_multi_scene', 'multi_scene', 'story_cuts', 'continuous_one_shot'))
    if is_dynamic_mv_cont:
        lipsync_rule = (
            '\nCRITICAL AUDIO-WAVEFORM VOCAL SYNC: Synchronize on-camera vocal phrasing and natural mouth articulation strictly to the conditioned 32kHz audio latent waveform while keeping lips naturally at rest during silent or instrumental beats.'
            if is_lipsync else ''
        )
        prompt_injection = (
            f"[SUNO RHYTHMIC & VOCAL TIMING SYNC — {voice_scene['modality']} // {bpm_est} BPM // Timbre: {voice_scene['voice_profile']}]\n"
            f"VISUAL STYLE & IDENTITY CONTINUITY: Preserve the visual medium, lighting mood, and character identity/species of <Picture 1> across every scene.{lipsync_rule}"
        )
    else:
        lipsync_rule = (
            '\nCRITICAL AUDIO-WAVEFORM VOCAL SYNC & CONSTANT SHOT DISTANCE LOCK: Synchronize <Subject 1>\'s natural vocal phrasing strictly to the conditioned 32kHz audio latent waveform (keeping lips naturally closed in silence) while keeping the camera locked at the medium-wide shot distance and posture scale of <Picture 1> (strictly zero zoom-in and zero close-up cuts).'
            if is_lipsync else ''
        )
        prompt_injection = (
            f"[SUNO RHYTHMIC & VOCAL TIMING SYNC — {voice_scene['modality']} // {bpm_est} BPM // Timbre: {voice_scene['voice_profile']}]\n"
            f"STRICT VISUAL STYLE & CAMERA DISTANCE LOCK: Visual style, constant medium-wide camera distance, environment, and subject anatomy/species are governed strictly by <Picture 1> in one continuous unbroken shot.{lipsync_rule}"
        )
    return {
        'bpm': bpm_est,
        'beat_count': len(beat_times),
        'beat_times': beat_times[:64],
        'acts': acts,
        'shot_lyrics': shot_lyrics,
        'shot_vocal_cues': shot_vocal_cues,
        'prompt_injection': prompt_injection,
        'auto_scene_prompt': voice_scene['auto_scene_prompt'],
        'audio_modality': voice_scene['modality'],
        'voice_profile': voice_scene['voice_profile'],
        'wants_lipsync': bool(is_lipsync),
    }


def reslice_suno_packet_to_duration(suno_cfg: dict, target_duration_sec: float) -> dict:
    if not isinstance(suno_cfg, dict) or not suno_cfg.get('active'):
        return suno_cfg
    tgt_dur = max(1.0, float(target_duration_sec or 0.0))
    cur_dur = float(suno_cfg.get('duration_sec', 0.0) or 0.0)
    if abs(cur_dur - tgt_dur) <= 0.12:
        return suno_cfg
    src_str = str(suno_cfg.get('source_audio_path') or suno_cfg.get('master_wav_path') or '').strip()
    src_path = Path(src_str) if src_str else Path('')
    if not src_path or not src_path.exists() or not src_path.is_file():
        return suno_cfg
    start_off = float(suno_cfg.get('start_offset_sec', 0.0) or 0.0)
    master_wav, waveform_32k, actual_dur, sr_32k = _decode_and_slice_audio_to_wav(
        source_path=src_path,
        start_offset_sec=start_off,
        target_duration_sec=tgt_dur,
    )
    updated = dict(suno_cfg)
    updated['master_wav_path'] = str(master_wav)
    updated['waveform_32k'] = waveform_32k
    updated['viseme_envelope_4d'] = extract_4band_viseme_and_beat_envelope(waveform_32k, sr=int(sr_32k), fps=24.0)
    updated['sample_rate_32k'] = int(sr_32k)
    updated['duration_sec'] = round(float(actual_dur), 2)
    _ACTIVE_SUNO_SESSION_CACHE['packet'] = dict(updated)
    return updated


def get_active_suno_session_package() -> dict:
    return get_active_suno_session_packet()


def _detect_active_reference_and_gen_mode_from_bus_or_graph(bus: dict = None) -> tuple:
    def _is_nonempty_media_str(val) -> bool:
        if not isinstance(val, str):
            return False
        s = val.strip()
        return bool(s and not s.lower().startswith('none') and not s.startswith('('))

    if isinstance(bus, dict):
        if bool(bus.get('canvas_01_executed', False)) and str(bus.get('canvas_01_generation_mode', '') or '').strip().upper().startswith('T2I'):
            return (False, 'T2I')
        bypass_omni = bool(bus.get('bypass_omni_reference', False))
        bus_omni = {} if bypass_omni else (bus.get('omni_reference_bundle') if isinstance(bus.get('omni_reference_bundle'), dict) else {})
        ing_t = bus.get('ingest_image')
        has_ing_px = isinstance(ing_t, torch.Tensor) and ing_t.numel() > 0 and float(ing_t.detach().abs().max().item()) > 1e-04
        has_omni_px = bool(bus_omni.get('active') and bus_omni.get('has_image_slots', False) and not bus_omni.get('suppressed_by_01_t2i', False))
        if bool(bus.get('has_source_image', False)) or has_ing_px or has_omni_px:
            return (True, 'I2I')
        if bool(bus.get('canvas_01_executed', False)):
            return (False, str(bus.get('canvas_01_generation_mode') or 'I2I'))

    try:
        from server import PromptServer
        ps = getattr(PromptServer, 'instance', None)
        pq = getattr(ps, 'prompt_queue', None) if ps is not None else None
        running = getattr(pq, 'currently_running', None) if pq is not None else None
        if isinstance(running, dict) and len(running) > 0:
            active_item = next(iter(running.values()))
            prompt_graph = None
            if isinstance(active_item, (list, tuple)):
                for elem in active_item:
                    if isinstance(elem, dict) and any(isinstance(v, dict) and 'class_type' in v for v in elem.values()):
                        prompt_graph = elem
                        break
            elif hasattr(active_item, 'prompt') and isinstance(getattr(active_item, 'prompt'), dict):
                prompt_graph = getattr(active_item, 'prompt')
            if isinstance(prompt_graph, dict):
                sw_disables_omni = bool(bus.get('bypass_omni_reference', False)) if isinstance(bus, dict) else False
                ingest_inputs = None
                omni_inputs = None
                qwen_inputs = None
                for node_def in prompt_graph.values():
                    if not isinstance(node_def, dict):
                        continue
                    ct = str(node_def.get('class_type', '') or '')
                    n_inp = node_def.get('inputs') if isinstance(node_def.get('inputs'), dict) else {}
                    if 'PipelineSwitchboard' in ct or 'EZ_14' in ct:
                        if n_inp.get('enable_omni_reference_13') is False:
                            sw_disables_omni = True
                    elif 'CanvasIngest' in ct or 'StudioIngestAndCanvas' in ct or 'EZ_01' in ct:
                        ingest_inputs = n_inp
                    elif 'OmniReferenceLoader' in ct or 'EZ_13' in ct:
                        omni_inputs = n_inp
                    elif 'QwenVL' in ct or 'EZ_02' in ct:
                        qwen_inputs = n_inp
                omni_has_any_slot = False
                if omni_inputs is not None and not sw_disables_omni:
                    for s_key in ('slot1_master_image', 'slot2_person_image', 'slot3_clothing_image', 'slot4_background_image', 'slot5_reference_video', 'slot1_image'):
                        if _is_nonempty_media_str(omni_inputs.get(s_key)):
                            omni_has_any_slot = True
                            break
                    if not omni_has_any_slot:
                        for opt_key in ('opt_slot1_image', 'opt_slot2_person', 'opt_slot3_clothing', 'opt_slot4_background', 'opt_slot5_video'):
                            if isinstance(omni_inputs.get(opt_key), list):
                                omni_has_any_slot = True
                                break
                if ingest_inputs is not None:
                    gm_raw = ingest_inputs.get('generation_mode')
                    gm_str = gm_raw.strip() if isinstance(gm_raw, str) else ''
                    if gm_str.upper().startswith('T2I'):
                        return (False, 'T2I')
                    if _is_nonempty_media_str(ingest_inputs.get('source_image')) or _is_nonempty_media_str(ingest_inputs.get('image')):
                        return (True, 'I2I')
                    for link_k in ('optional_image', 'ref_image_2_person', 'ref_image_3_clothing', 'ref_image_4_background'):
                        lk = ingest_inputs.get(link_k)
                        if isinstance(lk, list) and len(lk) >= 1:
                            src_nid = str(lk[0])
                            src_ndef = prompt_graph.get(src_nid) if isinstance(prompt_graph.get(src_nid), dict) else {}
                            src_ct = str(src_ndef.get('class_type', '') or '')
                            if 'OmniReferenceLoader' in src_ct or 'EZ_13' in src_ct:
                                if omni_has_any_slot:
                                    return (True, 'I2I')
                            else:
                                return (True, 'I2I')
                    if gm_str.upper().startswith('I2I') and omni_has_any_slot:
                        return (True, 'I2I')
                    return (False, gm_str or 'I2I')
                if omni_has_any_slot:
                    return (True, 'I2I')
                if qwen_inputs is not None and isinstance(qwen_inputs.get('reference_image'), list) and len(qwen_inputs['reference_image']) >= 1:
                    ref_nid = str(qwen_inputs['reference_image'][0])
                    ref_ndef = prompt_graph.get(ref_nid) if isinstance(prompt_graph.get(ref_nid), dict) else {}
                    ref_ct = str(ref_ndef.get('class_type', '') or '')
                    if not ('CanvasIngest' in ref_ct or 'StudioIngestAndCanvas' in ref_ct or 'EZ_01' in ref_ct or 'OmniReferenceLoader' in ref_ct or 'EZ_13' in ref_ct):
                        return (True, 'I2I')
    except Exception:
        pass
    fallback_gm = str(bus.get('generation_mode') or 'T2I') if isinstance(bus, dict) else 'T2I'
    return (False, fallback_gm)


def resolve_or_preexecute_active_suno_packet(bus: dict = None, target_duration_sec: float = 0.0) -> dict:
    bus_aud_low = str(bus.get('audio_soundtrack_mode', '') or '').strip().lower() if isinstance(bus, dict) else ''
    if isinstance(bus, dict):
        if bool(bus.get('suno_bypassed', False)) or bool(bus.get('bypass_suno_music', False)):
            _ACTIVE_SUNO_SESSION_CACHE['packet'] = None
            bus['suno_bypassed'] = True
            bus.pop('suno_music_studio', None)
            return {}
        if isinstance(bus.get('suno_music_studio'), dict) and bus['suno_music_studio'].get('active'):
            pkt = dict(bus['suno_music_studio'])
            pkt_mod = str(pkt.get('audio_modality', '')).upper()
            pkt_is_inst = bool(pkt.get('instrumental_only', False)) or pkt_mod == 'INSTRUMENTAL_MUSIC'
            pkt_is_speech_or_ref = (pkt_mod == 'SPOKEN_WORD') or bool(pkt.get('is_reference_video_audio', False))
            pkt_wired = bool(bus.get('suno_wired_active', False) or pkt.get('suno_wired_active', False))
            pkt_allows_bgm = pkt_is_inst or (not bool(pkt.get('wants_lipsync', True))) or pkt_wired or bool(pkt.get('is_reference_video_audio', False))
            if (bus_aud_low.startswith(('sfx_only', 'sfx_and_speech')) or ('no_music' in bus_aud_low)) and not pkt_is_speech_or_ref and not pkt_wired:
                _ACTIVE_SUNO_SESSION_CACHE['packet'] = None
                bus['suno_bypassed'] = True
                bus.pop('suno_music_studio', None)
                return {}
            if bus_aud_low.startswith('instrumental_bgm') and not pkt_allows_bgm:
                bus['suno_bypassed'] = True
                bus.pop('suno_music_studio', None)
                return {}
            if bus_aud_low.startswith('instrumental_bgm'):
                pkt['wants_lipsync'] = False
            if target_duration_sec > 0.0 and not bool(pkt.get('lock_video_duration')) and not bool(pkt.get('is_reference_video_audio', False)):
                pkt = reslice_suno_packet_to_duration(pkt, target_duration_sec)
            bus['suno_music_studio'] = pkt
            return pkt
    try:
        from server import PromptServer
        ps = getattr(PromptServer, 'instance', None)
        pq = getattr(ps, 'prompt_queue', None) if ps is not None else None
        running = getattr(pq, 'currently_running', None) if pq is not None else None
        if isinstance(running, dict) and len(running) > 0:
            active_item = next(iter(running.values()))
            prompt_graph = None
            if isinstance(active_item, (list, tuple)):
                for elem in active_item:
                    if isinstance(elem, dict) and any(isinstance(v, dict) and 'class_type' in v for v in elem.values()):
                        prompt_graph = elem
                        break
            elif hasattr(active_item, 'prompt') and isinstance(getattr(active_item, 'prompt'), dict):
                prompt_graph = getattr(active_item, 'prompt')
            if isinstance(prompt_graph, dict):
                suno_node_id = None
                suno_node_inputs = None
                sw_disables_suno = False
                for nid_k, node_def in prompt_graph.items():
                    if not isinstance(node_def, dict):
                        continue
                    ct = str(node_def.get('class_type', '') or '')
                    n_inp = node_def.get('inputs') if isinstance(node_def.get('inputs'), dict) else {}
                    if 'PipelineSwitchboard' in ct or 'EZ_14' in ct:
                        if n_inp.get('enable_suno_music_12') is False:
                            sw_disables_suno = True
                    if 'SunoMusic' in ct or 'EZ_12' in ct or 'Suno_Music' in ct:
                        suno_node_id = str(nid_k)
                        suno_node_inputs = n_inp
                suno_is_wired_downstream = False
                if suno_node_id is not None:
                    for other_id, other_def in prompt_graph.items():
                        if str(other_id) == suno_node_id or not isinstance(other_def, dict):
                            continue
                        o_inp = other_def.get('inputs') if isinstance(other_def.get('inputs'), dict) else {}
                        for val_in in o_inp.values():
                            if isinstance(val_in, (list, tuple)) and len(val_in) >= 1 and str(val_in[0]) == suno_node_id:
                                suno_is_wired_downstream = True
                                break
                        if suno_is_wired_downstream:
                            break
                if sw_disables_suno or suno_node_inputs is None or not suno_is_wired_downstream:
                    _ACTIVE_SUNO_SESSION_CACHE['packet'] = None
                    if isinstance(bus, dict):
                        bus['suno_bypassed'] = True
                        bus.pop('suno_music_studio', None)
                        bus.pop('suno_wired_active', None)
                    return {}
                src_m = str(suno_node_inputs.get('source_mode', '') or '').strip()
                if src_m.lower().startswith('bypass'):
                    _ACTIVE_SUNO_SESSION_CACHE['packet'] = None
                    if isinstance(bus, dict):
                        bus['suno_bypassed'] = True
                        bus.pop('suno_music_studio', None)
                        bus.pop('suno_wired_active', None)
                    return {}
                eff_dur = float(target_duration_sec or (bus.get('duration_seconds', 0.0) if isinstance(bus, dict) else 0.0) or suno_node_inputs.get('custom_duration_sec', 20.0) or 20.0)
                cached_p = get_active_suno_session_packet()
                url_val = str(suno_node_inputs.get('suno_song_url_or_id', '') or '').strip() if not isinstance(suno_node_inputs.get('suno_song_url_or_id'), list) else ''
                loc_val = str(suno_node_inputs.get('local_audio_file', '') or '').strip() if not isinstance(suno_node_inputs.get('local_audio_file'), list) else ''
                cpath_val = str(suno_node_inputs.get('custom_audio_path', '') or '').strip() if not isinstance(suno_node_inputs.get('custom_audio_path'), list) else ''
                inst_val = bool(suno_node_inputs.get('instrumental_only', False)) if not isinstance(suno_node_inputs.get('instrumental_only'), list) else False
                off_val = float(suno_node_inputs.get('start_offset_sec', 0.0) or 0.0) if not isinstance(suno_node_inputs.get('start_offset_sec'), list) else 0.0
                lyr_val = str(suno_node_inputs.get('lyrics_or_prompt', '') or '') if not isinstance(suno_node_inputs.get('lyrics_or_prompt'), list) else ''
                tag_val = str(suno_node_inputs.get('song_style_tags', '') or '') if not isinstance(suno_node_inputs.get('song_style_tags'), list) else ''
                perf_val = str(suno_node_inputs.get('performance_mode', SUNO_PERFORMANCE_MODES[0]) or SUNO_PERFORMANCE_MODES[0]) if not isinstance(suno_node_inputs.get('performance_mode'), list) else SUNO_PERFORMANCE_MODES[0]
                mv_mode_val = str(suno_node_inputs.get('lyrics_to_mv_prompt_mode', SUNO_LYRICS_MV_PROMPT_MODES[0]) or SUNO_LYRICS_MV_PROMPT_MODES[0]) if not isinstance(suno_node_inputs.get('lyrics_to_mv_prompt_mode'), list) else SUNO_LYRICS_MV_PROMPT_MODES[0]
                has_ref_sig, gen_m_sig = _detect_active_reference_and_gen_mode_from_bus_or_graph(bus)
                meta_hash = hashlib.md5(f'{lyr_val.strip()}|{tag_val.strip()}|{perf_val}|{mv_mode_val}|{int(has_ref_sig)}|{gen_m_sig[:3].upper()}'.encode('utf-8')).hexdigest()[:10]
                cur_sig = f'{src_m or SUNO_SOURCE_MODES[0]}|{url_val}|{loc_val}|{cpath_val}|{inst_val}|{meta_hash}'
                loc_has_media = bool(loc_val and not loc_val.startswith('None') and not loc_val.startswith('('))
                api_key_val = str(suno_node_inputs.get('suno_api_key', '') or '').strip() if not isinstance(suno_node_inputs.get('suno_api_key'), list) else ''
                has_graph_media = bool(url_val or loc_has_media or cpath_val or ((src_m or '').lower().startswith('suno api') and api_key_val))
                if (bus_aud_low.startswith(('sfx_only', 'sfx_and_speech')) or ('no_music' in bus_aud_low)) and not has_graph_media:
                    _ACTIVE_SUNO_SESSION_CACHE['packet'] = None
                    if isinstance(bus, dict):
                        bus['suno_bypassed'] = True
                        bus.pop('suno_music_studio', None)
                        bus.pop('suno_wired_active', None)
                    return {}
                if cached_p.get('active') and cached_p.get('request_signature') == cur_sig and abs(float(cached_p.get('start_offset_sec', 0.0)) - off_val) < 0.05:
                    ret_cached = dict(cached_p)
                    ret_cached['suno_wired_active'] = True
                    if bus_aud_low.startswith('instrumental_bgm'):
                        ret_cached['wants_lipsync'] = False
                    if isinstance(bus, dict):
                        bus['suno_wired_active'] = True
                        bus['suno_bypassed'] = False
                    if target_duration_sec > 0.0 and not bool(ret_cached.get('lock_video_duration')):
                        return reslice_suno_packet_to_duration(ret_cached, target_duration_sec)
                    return ret_cached
                sim_bus = dict(bus) if isinstance(bus, dict) else {}
                if has_graph_media and (bus_aud_low.startswith(('sfx_only', 'sfx_and_speech')) or ('no_music' in bus_aud_low)):
                    sim_bus['audio_soundtrack_mode'] = 'auto_from_prompt_or_suno (Auto from Prompt / Suno [12])'
                if eff_dur > 0.0:
                    sim_bus['duration_seconds'] = eff_dur
                _, _, _, _, out_bus, _ = execute_suno_music_video_studio(
                    source_mode=src_m or SUNO_SOURCE_MODES[0],
                    performance_mode=perf_val,
                    duration_sync_mode=str(suno_node_inputs.get('duration_sync_mode', SUNO_DURATION_SYNC_MODES[0]) or SUNO_DURATION_SYNC_MODES[0]),
                    local_audio_file=loc_val,
                    suno_song_url_or_id=url_val,
                    custom_audio_path=cpath_val,
                    start_offset_sec=off_val,
                    custom_duration_sec=float(suno_node_inputs.get('custom_duration_sec', 20.0) or 20.0) if not isinstance(suno_node_inputs.get('custom_duration_sec'), list) else 20.0,
                    suno_model=str(suno_node_inputs.get('suno_model', SUNO_MODEL_PRESETS[0]) or SUNO_MODEL_PRESETS[0]),
                    song_style_tags=tag_val,
                    lyrics_or_prompt=lyr_val,
                    instrumental_only=inst_val,
                    suno_api_endpoint=str(suno_node_inputs.get('suno_api_endpoint', 'https://api.sunoapi.org/api/v1/generate') or ''),
                    suno_api_key=api_key_val,
                    cinematrix_bus=sim_bus,
                    lyrics_to_mv_prompt_mode=mv_mode_val,
                )
                if isinstance(out_bus, dict) and isinstance(out_bus.get('suno_music_studio'), dict) and out_bus['suno_music_studio'].get('active'):
                    ret_pkt = dict(out_bus['suno_music_studio'])
                    ret_pkt['suno_wired_active'] = True
                    if bus_aud_low.startswith('instrumental_bgm'):
                        ret_pkt['wants_lipsync'] = False
                    if isinstance(bus, dict):
                        bus['suno_wired_active'] = True
                        bus['suno_bypassed'] = False
                    return ret_pkt
    except Exception:
        pass
    if isinstance(bus, dict) and (bus_aud_low.startswith(('sfx_only', 'sfx_and_speech')) or ('no_music' in bus_aud_low)):
        _ACTIVE_SUNO_SESSION_CACHE['packet'] = None
        bus['suno_bypassed'] = True
        bus.pop('suno_music_studio', None)
        return {}
    if isinstance(bus, dict) and (bool(bus.get('suno_bypassed', False)) or bool(bus.get('bypass_suno_music', False)) or not bool(bus.get('suno_wired_active', False))):
        return {}
    fallback_pkt = get_active_suno_session_packet()
    if isinstance(bus, dict) and fallback_pkt.get('active'):
        fb_aud_low = str(bus.get('audio_soundtrack_mode', '') or '').strip().lower()
        fb_is_inst = bool(fallback_pkt.get('instrumental_only', False)) or str(fallback_pkt.get('audio_modality', '')).upper() == 'INSTRUMENTAL_MUSIC'
        fb_wired = bool(bus.get('suno_wired_active', False) or fallback_pkt.get('suno_wired_active', False))
        fb_allows_bgm = fb_is_inst or (not bool(fallback_pkt.get('wants_lipsync', True))) or fb_wired or bool(fallback_pkt.get('is_reference_video_audio', False))
        if fb_aud_low.startswith('instrumental_bgm') and not fb_allows_bgm:
            bus['suno_bypassed'] = True
            return {}
        if fb_aud_low.startswith('instrumental_bgm'):
            fallback_pkt = dict(fallback_pkt)
            fallback_pkt['wants_lipsync'] = False
    return fallback_pkt


def execute_suno_music_video_studio(
    source_mode: str,
    performance_mode: str,
    duration_sync_mode: str,
    local_audio_file: str,
    suno_song_url_or_id: str = '',
    custom_audio_path: str = '',
    start_offset_sec: float = 0.0,
    custom_duration_sec: float = 20.0,
    suno_model: str = 'chirp-v4 (Suno v4 Studio)',
    song_style_tags: str = 'dark cyberpunk synthwave, powerful female vocals, heavy sub-bass, 124 bpm',
    lyrics_or_prompt: str = '',
    instrumental_only: bool = False,
    suno_api_endpoint: str = 'https://api.sunoapi.org/api/v1/generate',
    suno_api_key: str = '',
    cinematrix_bus: dict = None,
    lyrics_to_mv_prompt_mode: str = SUNO_LYRICS_MV_PROMPT_MODES[0],
) -> tuple:
    bus = dict(cinematrix_bus) if isinstance(cinematrix_bus, dict) else {}
    has_suno_link = bool(str(suno_song_url_or_id or '').strip())
    loc_file_str = str(local_audio_file or '').strip()
    has_local_override = bool(
        str(custom_audio_path or '').strip()
        or (loc_file_str and not loc_file_str.startswith('None') and not loc_file_str.startswith('('))
    )
    eff_source_mode = str(source_mode or '').strip()
    has_explicit_suno_media = (
        has_suno_link
        or has_local_override
        or (eff_source_mode.lower().startswith('suno api') and bool(str(suno_api_key or '').strip()))
    )
    explicit_bus_bypass = bool(bus.get('suno_bypassed', False) or bus.get('bypass_suno_music', False))
    timeline_aud_mode = str(bus.get('audio_soundtrack_mode', '') or '').strip().lower()
    if not timeline_aud_mode:
        try:
            import server
            p_srv = getattr(server, 'PromptServer', None)
            inst = getattr(p_srv, 'instance', None) if p_srv else None
            q_obj = getattr(inst, 'prompt_queue', None) if inst else None
            curr = getattr(q_obj, 'currently_running', None) if q_obj else None
            if isinstance(curr, dict):
                for _, item in curr.items():
                    prompt_graph = item[2] if isinstance(item, (list, tuple)) and len(item) > 2 else None
                    if isinstance(prompt_graph, dict):
                        for _, n_def in prompt_graph.items():
                            c_type = str(n_def.get('class_type', '')) if isinstance(n_def, dict) else ''
                            if c_type.startswith('EZCinematrixQwenVLTimelineCompiler'):
                                n_in = n_def.get('inputs', {}) if isinstance(n_def.get('inputs'), dict) else {}
                                cand_aud = str(n_in.get('audio_soundtrack_mode', '') or '').strip().lower()
                                if cand_aud:
                                    timeline_aud_mode = cand_aud
                                    break
                    if timeline_aud_mode:
                        break
        except Exception:
            pass
    if (timeline_aud_mode.startswith(('sfx_only', 'sfx_and_speech')) or 'no_music' in timeline_aud_mode) and (explicit_bus_bypass or not has_explicit_suno_media):
        eff_source_mode = 'Bypass / Off (Standard Video)'

    def _return_clean_bypass(status_msg: str):
        bus.pop('suno_music_studio', None)
        bus.pop('suno_wired_active', None)
        bus['suno_bypassed'] = True
        _ACTIVE_SUNO_SESSION_CACHE['packet'] = None
        empty_audio = {'waveform': torch.zeros((1, 2, 32000), dtype=torch.float32), 'sample_rate': 32000}
        ui_meta = {
            'active': False,
            'suno_bypassed': True,
            'status': status_msg,
            'bpm': 0.0,
            'beat_count': 0,
            'duration_sec': 0.0,
            'filename': '',
            'subfolder': '',
            'type': 'temp',
            'performance_mode': status_msg,
            'source_name': '',
            'lyrics': '',
            'tags': '',
            'music_video_prompt': '',
        }
        return (empty_audio, '', '', 0.0, bus, ui_meta)

    if eff_source_mode.lower().startswith('bypass'):
        print('[EZ-SUNO-12] 🔇 Bypass / Off är valt — Suno [12] är helt urkopplad och standard H3-ljud används.')
        return _return_clean_bypass('BYPASSED // Standard Video Audio Mode')

    source_mode = eff_source_mode
    clean_ep, clean_key = _load_or_save_suno_credentials(suno_api_endpoint, suno_api_key)
    bus_dur = float(bus.get('duration_seconds', 0.0) or 0.0)
    sync_mode_str = str(duration_sync_mode or '')
    if sync_mode_str.startswith('Sync Audio Slice') or sync_mode_str.startswith('Sync to Timeline'):
        target_dur = bus_dur if bus_dur > 0.0 else max(5.0, float(custom_duration_sec or 20.0))
        lock_video_dur = False
    elif sync_mode_str.startswith('Match Full Audio') or sync_mode_str.startswith('Use Audio Track'):
        target_dur = 600.0
        lock_video_dur = True
    else:
        target_dur = max(5.0, float(custom_duration_sec or 20.0))
        lock_video_dur = True
    eff_lyrics = _clean_suno_lyrics_str(lyrics_or_prompt)
    eff_tags = _decode_unicode_escapes(song_style_tags)
    song_title = ''
    src_path = Path('')
    if str(source_mode or '').startswith('Suno Song URL') or (has_suno_link and not str(source_mode or '').startswith('Local Audio')):
        if not has_suno_link:
            if has_local_override:
                src_path = _resolve_local_audio_path(local_audio_file, custom_audio_path)
            else:
                print('[EZ-SUNO-12] ℹ️ Ingen Suno-länk angiven — auto-bypass aktiveras så att inbyggt H3-ljud bevaras.')
                return _return_clean_bypass('IDLE // Ingen Suno-länk (Inbyggt H3-ljud aktivt)')
        else:
            src_path, fetched_lyr, fetched_tags, song_title = _fetch_suno_song_by_url_or_id(
                suno_url_or_id=suno_song_url_or_id,
                api_endpoint=clean_ep,
                api_key=clean_key,
            )
            if fetched_lyr:
                eff_lyrics = _clean_suno_lyrics_str(fetched_lyr)
            if fetched_tags:
                eff_tags = _decode_unicode_escapes(fetched_tags)
    elif str(source_mode or '').startswith('Suno API') and not has_local_override:
        if not clean_key and not has_suno_link:
            print('[EZ-SUNO-12] ℹ️ Ingen Suno API-nyckel eller länk angiven — auto-bypass aktiveras så att inbyggt H3-ljud bevaras.')
            return _return_clean_bypass('IDLE // Ingen Suno API-nyckel (Inbyggt H3-ljud aktivt)')
        src_path, api_lyr, api_tags, song_title = _generate_or_fetch_suno_api_track(
            api_endpoint=clean_ep,
            api_key=clean_key,
            suno_model=suno_model,
            song_style_tags=eff_tags,
            lyrics_or_prompt=eff_lyrics,
            instrumental_only=instrumental_only,
            target_duration_sec=target_dur if target_dur <= 120.0 else float(custom_duration_sec or 20.0),
        )
        if api_lyr:
            eff_lyrics = api_lyr
        if api_tags:
            eff_tags = api_tags
    else:
        src_path = _resolve_local_audio_path(local_audio_file, custom_audio_path)
        emb_lyr, emb_tags, emb_title = _load_sidecar_or_embedded_lyrics(src_path)
        if emb_lyr and not eff_lyrics:
            eff_lyrics = emb_lyr
        if emb_tags and not eff_tags:
            eff_tags = emb_tags
        song_title = emb_title
    if not src_path or not str(src_path).strip() or not src_path.exists() or not src_path.is_file() or src_path.stat().st_size < 128:
        print('[EZ-SUNO-12] ⚠️ Ingen giltig ljudfil hittades för Suno [12] — auto-bypass aktiveras för att inte tysta H3-ljudet!')
        return _return_clean_bypass('IDLE // Ingen giltig ljudkälla (Inbyggt H3-ljud aktivt)')
    bus['suno_bypassed'] = False
    master_wav, waveform_32k, actual_dur, sr_32k = _decode_and_slice_audio_to_wav(
        source_path=src_path,
        start_offset_sec=start_offset_sec,
        target_duration_sec=target_dur,
    )
    has_vocal_title = 'vocal' in str(song_title or '').lower() and 'no vocal' not in str(song_title or '').lower()
    if has_vocal_title:
        eff_tags = re.sub(r'(?i),?\s*\bno\s+vocals?\b', '', eff_tags).strip(', ')
        if eff_lyrics.lower().startswith('[instrumental]'):
            eff_lyrics = ''
    if not eff_lyrics and not bool(instrumental_only):
        transcribed_txt = _transcribe_audio_speech_to_text(master_wav)
        if transcribed_txt:
            eff_lyrics = transcribed_txt
            print(f'[EZ-SUNO-12] 🎙️ ASR Taligenkänning extraherade text: {eff_lyrics[:120]}...')
    is_inst_track = (
        bool(instrumental_only)
        or (not has_vocal_title and (('[instrumental]' in eff_lyrics.lower()) or ('no vocals' in eff_tags.lower())))
    )
    eff_perf_mode = (
        'Rhythm_And_Dance (Beat-Driven Motion Only)'
        if (is_inst_track and str(performance_mode or '').startswith('Lead_Vocal_LipSync'))
        else performance_mode
    )
    bus_cont_hint = str(bus.get('resolved_scene_continuity_mode') or bus.get('scene_continuity_mode') or '').strip()
    analysis = _analyze_waveform_bpm_and_acts(
        waveform_32k=waveform_32k,
        duration_sec=actual_dur,
        lyrics_or_prompt=eff_lyrics,
        performance_mode=eff_perf_mode,
        song_style_tags=eff_tags,
        song_title=song_title,
        continuity_hint=bus_cont_hint,
    )
    viseme_env_4d = extract_4band_viseme_and_beat_envelope(waveform_32k, sr=int(sr_32k), fps=24.0)
    eff_mv_mode = str(lyrics_to_mv_prompt_mode or SUNO_LYRICS_MV_PROMPT_MODES[0]).strip()
    has_bus_ref, resolved_gen_m = _detect_active_reference_and_gen_mode_from_bus_or_graph(bus)
    mv_compiled = (
        compile_music_video_prompt_from_lyrics(
            lyrics_or_prompt=eff_lyrics,
            song_style_tags=eff_tags,
            song_title=song_title,
            performance_mode=eff_perf_mode,
            duration_sec=actual_dur,
            bpm=float(analysis['bpm']),
            start_offset_sec=float(start_offset_sec or 0.0),
            mv_visual_style='auto',
            has_reference_subject=has_bus_ref,
            use_llm=False,
        )
        if (not eff_mv_mode.lower().startswith('off') and (eff_lyrics or eff_tags))
        else {'mv_prompt': '', 'visual_motifs': [], 'section_breakdown': []}
    )
    compiled_mv_prompt = str(mv_compiled.get('mv_prompt', '') or '').strip()
    meta_sig_hash = hashlib.md5(f'{str(lyrics_or_prompt or "").strip()}|{str(song_style_tags or "").strip()}|{performance_mode}|{eff_mv_mode}|{int(has_bus_ref)}|{resolved_gen_m[:3].upper()}'.encode('utf-8')).hexdigest()[:10]
    suno_packet = {
        'active': True,
        'suno_wired_active': True,
        'source_mode': str(source_mode),
        'performance_mode': str(eff_perf_mode),
        'duration_sync_mode': sync_mode_str,
        'lyrics_to_mv_prompt_mode': eff_mv_mode,
        'lock_video_duration': bool(lock_video_dur),
        'wants_lipsync': bool(analysis['wants_lipsync']) and not is_inst_track,
        'instrumental_only': bool(is_inst_track),
        'song_title': str(song_title or (src_path.stem if src_path and src_path.name else 'Suno_Track')),
        'song_style_tags': str(eff_tags),
        'lyrics_or_prompt': str(eff_lyrics),
        'music_video_prompt': compiled_mv_prompt,
        'bpm': float(analysis['bpm']),
        'beat_times': list(analysis['beat_times']),
        'acts': list(analysis['acts']),
        'shot_lyrics': list(analysis.get('shot_lyrics', [])),
        'shot_vocal_cues': list(analysis.get('shot_vocal_cues', [])),
        'prompt_injection': str(analysis['prompt_injection']),
        'auto_scene_prompt': str(compiled_mv_prompt or analysis['auto_scene_prompt']),
        'audio_modality': str(analysis['audio_modality']),
        'voice_profile': str(analysis['voice_profile']),
        'master_wav_path': str(master_wav),
        'source_audio_path': str(src_path) if src_path else '',
        'waveform_32k': waveform_32k,
        'viseme_envelope_4d': viseme_env_4d,
        'sample_rate_32k': int(sr_32k),
        'duration_sec': round(float(actual_dur), 2),
        'start_offset_sec': float(start_offset_sec or 0.0),
        'audio_hash': hashlib.md5(f'{master_wav}|{compiled_mv_prompt}'.encode('utf-8')).hexdigest()[:12],
        'request_signature': f'{source_mode}|{str(suno_song_url_or_id or "").strip()}|{loc_file_str}|{str(custom_audio_path or "").strip()}|{bool(instrumental_only)}|{meta_sig_hash}',
    }
    _ACTIVE_SUNO_SESSION_CACHE['packet'] = dict(suno_packet)
    bus['suno_music_studio'] = suno_packet
    bus['suno_wired_active'] = True
    cur_bus_aud_low = str(bus.get('audio_soundtrack_mode', '') or '').strip().lower()
    if cur_bus_aud_low.startswith(('sfx_only', 'sfx_and_speech')) or 'no_music' in cur_bus_aud_low:
        bus['audio_soundtrack_mode'] = 'auto_from_prompt_or_suno (Auto from Prompt / Suno [12])'
    if lock_video_dur:
        bus['duration_seconds'] = round(float(actual_dur), 2)
        bus['master_duration'] = f'{int(round(actual_dur))}-second'
    comfy_audio = {'waveform': waveform_32k, 'sample_rate': int(sr_32k)}
    ui_meta = {
        'active': True,
        'filename': master_wav.name,
        'subfolder': '',
        'type': 'temp',
        'bpm': float(analysis['bpm']),
        'beat_count': int(analysis['beat_count']),
        'duration_sec': round(float(actual_dur), 2),
        'performance_mode': f"{analysis['audio_modality']} // {eff_perf_mode}",
        'source_name': str(song_title or (src_path.name if src_path and src_path.name else master_wav.name)),
        'lyrics': str(eff_lyrics or analysis['auto_scene_prompt']),
        'tags': str(eff_tags),
        'music_video_prompt': compiled_mv_prompt or str(analysis['auto_scene_prompt']),
    }
    return (comfy_audio, str(analysis['prompt_injection']), str(eff_lyrics or analysis['auto_scene_prompt']), float(analysis['bpm']), bus, ui_meta)


def register_suno_promptserver_routes() -> None:
    try:
        import asyncio
        from aiohttp import web
        from server import PromptServer
        if getattr(PromptServer.instance, '_ez_suno_routes_bound', False):
            return
        PromptServer.instance._ez_suno_routes_bound = True

        @PromptServer.instance.routes.post('/ez_cinematrix/suno/fetch_meta')
        async def _ez_suno_fetch_meta(request):
            try:
                body = await request.json()
                url_or_id = str(body.get('suno_song_url_or_id') or '').strip()
                if not url_or_id:
                    return web.json_response({'status': 'empty', 'tags': '', 'lyrics': '', 'title': ''})
                src_p, lyr, tags, title = await asyncio.to_thread(_fetch_suno_song_by_url_or_id, url_or_id)
                preview_filename = ''
                preview_dur = 20.0
                if src_p and str(src_p).strip() and src_p.exists() and src_p.is_file():
                    try:
                        p_wav, _, p_dur, _ = await asyncio.to_thread(_decode_and_slice_audio_to_wav, src_p, 0.0, 45.0)
                        if p_wav and p_wav.exists():
                            preview_filename = str(p_wav.name)
                            preview_dur = round(float(p_dur or 20.0), 2)
                    except Exception:
                        preview_filename = ''
                return web.json_response({
                    'status': 'ok',
                    'title': str(title or ''),
                    'tags': str(tags or ''),
                    'lyrics': _clean_suno_lyrics_str(lyr),
                    'cached_file': str(src_p.name) if src_p and src_p.name else '',
                    'filename': preview_filename,
                    'type': 'temp',
                    'duration_sec': preview_dur,
                })
            except Exception as exc:
                return web.json_response({'status': 'error', 'message': str(exc)}, status=500)

        @PromptServer.instance.routes.post('/ez_cinematrix/suno/compile_mv_prompt')
        async def _ez_suno_compile_mv_prompt(request):
            try:
                body = await request.json()
                url_or_id = str(body.get('suno_song_url_or_id') or '').strip()
                lyr = str(body.get('lyrics_or_prompt') or '').strip()
                tags = str(body.get('song_style_tags') or '').strip()
                title = str(body.get('song_title') or '').strip()
                perf_m = str(body.get('performance_mode') or SUNO_PERFORMANCE_MODES[0])
                dur_s = float(body.get('custom_duration_sec') or 20.0)
                off_s = float(body.get('start_offset_sec') or 0.0)
                mv_style = str(body.get('mv_visual_style') or 'auto')
                lm_ep = str(body.get('lm_studio_endpoint') or '')
                vlm_m = str(body.get('vlm_model_name') or '')
                has_ref = bool(body.get('has_reference_subject', False))
                use_llm = bool(body.get('use_llm', True))
                if not lyr and url_or_id:
                    _, fetched_lyr, fetched_tags, fetched_title = await asyncio.to_thread(_fetch_suno_song_by_url_or_id, url_or_id)
                    if fetched_lyr:
                        lyr = _clean_suno_lyrics_str(fetched_lyr)
                    if fetched_tags and not tags:
                        tags = _decode_unicode_escapes(fetched_tags)
                    if fetched_title and not title:
                        title = str(fetched_title)
                if not lyr and not tags:
                    return web.json_response({
                        'status': 'empty',
                        'message': 'Skriv eller hämta låttext (eller stiltaggar) i Suno [12] först.',
                        'mv_prompt': '',
                    })
                compiled = await asyncio.to_thread(
                    compile_music_video_prompt_from_lyrics,
                    lyr,
                    tags,
                    title,
                    perf_m,
                    dur_s,
                    124.0,
                    off_s,
                    mv_style,
                    lm_ep,
                    vlm_m,
                    has_ref,
                    use_llm,
                )
                return web.json_response({
                    'status': 'ok',
                    'mv_prompt': compiled['mv_prompt'],
                    'lyrics': _clean_suno_lyrics_str(lyr),
                    'tags': tags,
                    'title': title,
                    'used_llm': compiled['used_llm'],
                    'is_locked_stage': compiled['is_locked_stage'],
                    'recommended_continuity_mode': compiled['recommended_continuity_mode'],
                    'recommended_audio_mode': compiled['recommended_audio_mode'],
                    'visual_motifs': compiled['visual_motifs'],
                })
            except Exception as exc:
                return web.json_response({'status': 'error', 'message': str(exc)}, status=500)
    except Exception:
        pass


register_suno_promptserver_routes()

