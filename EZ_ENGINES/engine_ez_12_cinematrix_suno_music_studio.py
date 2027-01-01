# -*- coding: utf-8 -*-
import datetime
import hashlib
import html
import importlib
import json
import math
import os
import random
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import wave
from pathlib import Path
from typing import Optional
import numpy as np
import torch
import torch.nn.functional as F
import folder_paths
from .engine_ez_h3_av_revoice_and_clock import (
    REVOICE_MODES,
    discover_cinematrix_sound_packs,
    load_sound_pack_reference_audio,
    build_prompt_sound_pack_directive,
)

_EZ_DIAG_WARN_COUNTS = {}


def _ez_diag_warn(scope: str, exc: Exception) -> None:
    try:
        cnt = _EZ_DIAG_WARN_COUNTS.get(scope, 0) + 1
        _EZ_DIAG_WARN_COUNTS[scope] = cnt
        if cnt <= 3:
            print(f'[EZ-12-SUNO] [DIAG-WARN] {scope}: {type(exc).__name__}: {exc}')
    except Exception:
        pass

SUNO_SOURCE_MODES = [
    'Suno Song URL or ID (Auto-Fetch Audio + Lyrics)',
    'Local Audio File (.mp3 / .wav / .flac)',
    'Local Audio Folder (Batch / Speech Clips Directory)',
    'Suno API Generate (v4 / v4.5 / v3.5)',
    'ACE-Step 1.5 Local Generate (100% Offline ComfyUI)',
    'Bypass / Off (Standard Video)',
    'YouTube / Media URL (yt-dlp Audio + Optional Video -> Slot 5)',
    'Shared Mo-Cap & Mic Capture Library (Local WAV / MP4)',
]

_EZ12_FREEMIUM_MAX_CLIP_SEC = 15.0
_EZ12_PRO_MAX_CLIP_SEC = 600.0
_EZ12_MAX_UPLOAD_BYTES = 250 * 1024 * 1024
_EZ12_MEDIA_URL_RE = re.compile(
    r'(?i)^https?://(?:www\.|m\.|music\.)?(?:youtube\.com|youtu\.be|vimeo\.com|soundcloud\.com|twitch\.tv|dailymotion\.com|bandcamp\.com|tiktok\.com)/'
)


def _is_freemium_edition_runtime() -> bool:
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


def _validate_public_media_url_ez12(raw_url: str, resolve_dns: bool = False):
    """Validates user-supplied media URLs (blocks non-http(s), credentials, shell chars, loopback/private/metadata IPs)."""
    import ipaddress
    import socket
    from urllib.parse import urlparse

    u = str(raw_url or '').strip()
    if not u:
        return False, '', 'URL is empty.'
    if len(u) > 2048:
        return False, '', 'URL exceeds maximum allowed length.'
    if u.startswith('-') or any(ch in u for ch in ('\r', '\n', '\x00', '`', '$', ';', '|')):
        return False, '', 'URL contains disallowed characters.'
    try:
        parsed = urlparse(u)
    except Exception:
        return False, '', 'Malformed URL.'
    if (parsed.scheme or '').lower() not in ('http', 'https'):
        return False, '', 'Only http:// and https:// URLs are permitted.'
    if parsed.username or parsed.password:
        return False, '', 'Embedded credentials in URL are blocked.'
    host = (parsed.hostname or '').strip().lower().rstrip('.')
    if not host or host in ('localhost', 'localhost.localdomain', 'metadata.google.internal', 'metadata'):
        return False, '', 'Local or metadata hosts are blocked.'
    if host.endswith(('.local', '.internal', '.localhost', '.lan', '.home.arpa')):
        return False, '', 'Internal local network domains are blocked.'

    def _bad_ip(ip_obj):
        return bool(ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_multicast or ip_obj.is_reserved or ip_obj.is_unspecified)

    try:
        if _bad_ip(ipaddress.ip_address(host.strip('[]'))):
            return False, '', 'Private, loopback, or link-local IP addresses are blocked.'
    except ValueError:
        if '.' not in host:
            return False, '', 'Public domain name required.'
        if resolve_dns:
            try:
                for inf in socket.getaddrinfo(host, None):
                    if _bad_ip(ipaddress.ip_address(inf[4][0].split('%')[0])):
                        return False, '', 'Resolved host points to a private or loopback IP.'
            except socket.gaierror:
                pass
    return True, u, ''


def _is_youtube_or_media_url_ez12(raw_url: str) -> bool:
    return bool(_EZ12_MEDIA_URL_RE.match(str(raw_url or '').strip()))


def _safe_path_under_ez12(base_dir: Path, *parts: str) -> Path:
    root_res = Path(base_dir).resolve()
    cand = root_res.joinpath(*parts).resolve()
    prefix = str(root_res) + ('' if str(root_res).endswith(os.sep) else os.sep)
    if str(cand) != str(root_res) and not str(cand).startswith(prefix):
        raise ValueError('Path escapes confined EZ [12] media directory.')
    return cand


def _resolve_ez12_shared_media_root(is_freemium: Optional[bool] = None) -> Path:
    free_flag = _is_freemium_edition_runtime() if is_freemium is None else bool(is_freemium)
    sub_name = 'ez_mocap_freemium' if free_flag else 'ez_mocap_media'
    try:
        in_dir = Path(folder_paths.get_input_directory()).resolve()
    except Exception:
        in_dir = Path(__file__).resolve().parent.parent / 'input'
    lib = in_dir / sub_name
    for sub in ('audio', 'motion_5s', 'keyframes', 'skeletons', 'raw'):
        (lib / sub).mkdir(parents=True, exist_ok=True)
    return lib


def _find_ffmpeg_bin_ez12() -> Optional[str]:
    found = shutil.which('ffmpeg')
    if found:
        return found
    for cand in (
        Path(sys.executable).parent / 'ffmpeg.exe',
        Path(sys.executable).parent / 'ffmpeg',
        Path('/usr/bin/ffmpeg'),
    ):
        if cand.is_file():
            return str(cand)
    try:
        import imageio_ffmpeg
        ff_exe = imageio_ffmpeg.get_ffmpeg_exe()
        if ff_exe and Path(ff_exe).is_file():
            return str(ff_exe)
    except Exception:
        pass
    return None


def _find_ytdlp_cmd_ez12() -> Optional[list]:
    exe = shutil.which('yt-dlp')
    if exe:
        return [exe]
    for cand in (
        Path(sys.executable).parent / 'Scripts' / 'yt-dlp.exe',
        Path(sys.executable).parent / 'yt-dlp.exe',
        Path(sys.executable).parent / 'yt-dlp',
    ):
        if cand.is_file():
            return [str(cand)]
    try:
        import importlib.util
        if importlib.util.find_spec('yt_dlp') is not None:
            return [sys.executable, '-m', 'yt_dlp']
    except Exception:
        pass
    return None


_EZ12_YTDLP_INSTALL_LOCK = threading.Lock()


def _install_or_upgrade_ytdlp_ez12(ensure_ffmpeg: bool = True) -> dict:
    """1-Click install or upgrade of yt-dlp (+ optional imageio-ffmpeg) in ComfyUI's Python runtime. Strictly shell=False."""
    if not _EZ12_YTDLP_INSTALL_LOCK.acquire(blocking=False):
        return {
            'ok': False,
            'busy': True,
            'error': 'yt-dlp installation is already in progress. Please wait a moment.',
        }
    try:
        was_installed = bool(_find_ytdlp_cmd_ez12())
        pkgs = ['yt-dlp']
        if ensure_ffmpeg and not _find_ffmpeg_bin_ez12():
            pkgs.append('imageio-ffmpeg')
        cmd = [
            sys.executable,
            '-m',
            'pip',
            'install',
            '-U',
            '--disable-pip-version-check',
            '--no-warn-script-location',
            *pkgs,
        ]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=240, shell=False)
        except subprocess.TimeoutExpired:
            return {'ok': False, 'error': 'pip timed out while installing yt-dlp. Check internet access and retry.'}
        except Exception as exc:
            return {'ok': False, 'error': f'Failed to run pip for yt-dlp: {exc}'}
        if proc.returncode != 0:
            err_tail = (proc.stderr or proc.stdout or 'pip exited with an error.').strip()[-300:]
            return {'ok': False, 'error': f'pip install failed: {err_tail}'}
        importlib.invalidate_caches()
        yt_cmd = _find_ytdlp_cmd_ez12()
        ff_bin = _find_ffmpeg_bin_ez12()
        yt_ver = ''
        if yt_cmd:
            try:
                vp = subprocess.run([*yt_cmd, '--version'], capture_output=True, text=True, timeout=15, shell=False)
                if vp.returncode == 0 and (vp.stdout or '').strip():
                    yt_ver = vp.stdout.strip().splitlines()[0].strip()
            except Exception:
                yt_ver = ''
        if not yt_cmd:
            return {'ok': False, 'error': 'pip completed, but yt-dlp was not detected in the active ComfyUI Python environment.'}
        return {
            'ok': True,
            'action': 'updated' if was_installed else 'installed',
            'packages': pkgs,
            'version': yt_ver,
            'ytdlp_available': True,
            'ffmpeg_available': bool(ff_bin),
            'message': f"{'Updated' if was_installed else 'Installed'} yt-dlp{(' ' + yt_ver) if yt_ver else ''}. Ready immediately!",
        }
    finally:
        _EZ12_YTDLP_INSTALL_LOCK.release()


_EZ12_ALLOWED_BROWSERS = (
    'chrome',
    'edge',
    'firefox',
    'brave',
    'opera',
    'vivaldi',
    'chromium',
    'safari',
)
_EZ12_SPONSORBLOCK_CATS = 'sponsor,intro,outro,selfpromo,interaction'
_EZ12_MAX_COOKIES_BYTES = 5 * 1024 * 1024


def _resolve_ez12_private_auth_dir(override_dir: Optional[Path] = None) -> Path:
    """Private user-local directory shared with Model Foundry Track 7 (strictly outside workspace/Patch ZIPs)."""
    if override_dir is not None:
        p = Path(override_dir).resolve()
    else:
        env_p = str(os.environ.get('EZ_YOUTUBE_AUTH_DIR', '') or '').strip()
        p = Path(env_p).resolve() if env_p else (Path.home() / '.ez_studio_private_auth').resolve()
    p.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(p, 0o700)
    except Exception:
        pass
    return p


def _validate_ez12_cookies_path(raw_path: str):
    p_str = str(raw_path or '').strip()
    if not p_str:
        return False, '', 'Cookies file path is empty.'
    if p_str.startswith('-') or any(ch in p_str for ch in ('\r', '\n', '\x00', '`', '|', ';')):
        return False, '', 'Cookies file path contains disallowed characters.'
    cand = Path(p_str).expanduser().resolve()
    if cand.suffix.lower() != '.txt':
        return False, '', 'Cookies file must be a .txt file (Netscape format).'
    if not cand.is_file():
        return False, '', 'Cookies file does not exist on disk.'
    try:
        sz = cand.stat().st_size
        if sz <= 0 or sz > _EZ12_MAX_COOKIES_BYTES:
            return False, '', 'Cookies file is empty or exceeds the 5 MB safety limit.'
    except Exception:
        return False, '', 'Could not read cookies file metadata.'
    return True, str(cand), ''


def _load_ez12_yt_auth_profile(override_dir: Optional[Path] = None) -> dict:
    auth_dir = _resolve_ez12_private_auth_dir(override_dir=override_dir)
    cfg_p = _safe_path_under_ez12(auth_dir, 'youtube_auth_profile.json')
    def_c = _safe_path_under_ez12(auth_dir, 'youtube_cookies.txt')
    prof = {
        'auth_mode': 'none',
        'browser_name': 'chrome',
        'cookies_txt_path': str(def_c) if def_c.is_file() else '',
        'has_cookies_file': def_c.is_file(),
        'remove_sponsorblock': True,
        'sponsorblock_categories': _EZ12_SPONSORBLOCK_CATS,
    }
    if cfg_p.is_file():
        try:
            raw = json.loads(cfg_p.read_text(encoding='utf-8'))
            if isinstance(raw, dict):
                m = str(raw.get('auth_mode') or 'none').strip().lower()
                if m in ('none', 'browser', 'cookies_file'):
                    prof['auth_mode'] = m
                b = str(raw.get('browser_name') or 'chrome').strip().lower()
                if b in _EZ12_ALLOWED_BROWSERS:
                    prof['browser_name'] = b
                cp = str(raw.get('cookies_txt_path') or '').strip()
                if cp:
                    ok_c, cl_c, _ = _validate_ez12_cookies_path(cp)
                    if ok_c:
                        prof['cookies_txt_path'] = cl_c
                        prof['has_cookies_file'] = True
                if 'remove_sponsorblock' in raw:
                    prof['remove_sponsorblock'] = bool(raw.get('remove_sponsorblock'))
        except Exception:
            pass
    return prof


def _save_ez12_yt_auth_profile(
    auth_mode: str = 'none',
    browser_name: str = 'chrome',
    cookies_txt_path: str = '',
    remove_sponsorblock: bool = True,
    is_freemium: Optional[bool] = None,
    override_dir: Optional[Path] = None,
) -> dict:
    free_flag = _is_freemium_edition_runtime() if is_freemium is None else bool(is_freemium)
    mode = str(auth_mode or 'none').strip().lower()
    if mode not in ('none', 'browser', 'cookies_file'):
        return {'ok': False, 'error': 'Unsupported YouTube auth mode.'}
    if free_flag and mode != 'none':
        return {
            'ok': False,
            'pro_required': True,
            'error': 'YouTube Account / Premium sign-in requires EZ Cinematrix PRO v3.5. SponsorBlock ad/sponsor removal works free in Freemium!',
        }
    br = str(browser_name or 'chrome').strip().lower()
    if br not in _EZ12_ALLOWED_BROWSERS:
        return {'ok': False, 'error': f"Browser '{br}' is not supported."}
    auth_dir = _resolve_ez12_private_auth_dir(override_dir=override_dir)
    clean_c = ''
    if cookies_txt_path:
        ok_c, cl_c, c_err = _validate_ez12_cookies_path(cookies_txt_path)
        if not ok_c:
            return {'ok': False, 'error': c_err}
        clean_c = cl_c
    else:
        def_c = _safe_path_under_ez12(auth_dir, 'youtube_cookies.txt')
        if def_c.is_file():
            clean_c = str(def_c)
    if mode == 'cookies_file' and not clean_c:
        return {'ok': False, 'error': 'Upload a local cookies.txt file first.'}
    payload = {
        'auth_mode': mode,
        'browser_name': br,
        'cookies_txt_path': clean_c,
        'remove_sponsorblock': bool(remove_sponsorblock),
        'sponsorblock_categories': _EZ12_SPONSORBLOCK_CATS,
        'updated_at': datetime.datetime.now().isoformat(timespec='seconds'),
    }
    cfg_p = _safe_path_under_ez12(auth_dir, 'youtube_auth_profile.json')
    cfg_p.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding='utf-8')
    try:
        os.chmod(cfg_p, 0o600)
    except Exception:
        pass
    out = _load_ez12_yt_auth_profile(override_dir=override_dir)
    out['ok'] = True
    out['is_freemium'] = free_flag
    return out


def _save_ez12_uploaded_cookies_bytes(
    raw_bytes: bytes,
    is_freemium: Optional[bool] = None,
    override_dir: Optional[Path] = None,
) -> dict:
    free_flag = _is_freemium_edition_runtime() if is_freemium is None else bool(is_freemium)
    if free_flag:
        return {
            'ok': False,
            'pro_required': True,
            'error': 'YouTube Account / Premium cookies.txt sign-in is exclusive to EZ Cinematrix PRO v3.5.',
        }
    if not raw_bytes or len(raw_bytes) < 16:
        return {'ok': False, 'error': 'Uploaded cookies.txt is empty.'}
    if len(raw_bytes) > _EZ12_MAX_COOKIES_BYTES:
        return {'ok': False, 'error': 'Uploaded cookies.txt exceeds 5 MB safety cap.'}
    try:
        txt = raw_bytes.decode('utf-8', errors='strict')
    except UnicodeDecodeError:
        return {'ok': False, 'error': 'cookies.txt must be valid UTF-8 text.'}
    lines = [ln.strip() for ln in txt.splitlines() if ln.strip()]
    has_row = any(
        (not ln.startswith('#') and ln.count('\t') >= 6)
        or ln.lower().startswith('# netscape http cookie file')
        for ln in lines[:200]
    )
    if not has_row:
        return {'ok': False, 'error': 'File does not look like Netscape cookies.txt format.'}
    auth_dir = _resolve_ez12_private_auth_dir(override_dir=override_dir)
    dst = _safe_path_under_ez12(auth_dir, 'youtube_cookies.txt')
    dst.write_bytes(raw_bytes)
    try:
        os.chmod(dst, 0o600)
    except Exception:
        pass
    cur = _load_ez12_yt_auth_profile(override_dir=override_dir)
    return _save_ez12_yt_auth_profile(
        auth_mode='cookies_file',
        browser_name=cur.get('browser_name', 'chrome'),
        cookies_txt_path=str(dst),
        remove_sponsorblock=bool(cur.get('remove_sponsorblock', True)),
        is_freemium=False,
        override_dir=override_dir,
    )


def _build_ez12_ytdlp_extra_args(
    remove_sponsorblock: Optional[bool] = None,
    yt_auth_mode: Optional[str] = None,
    yt_auth_browser: Optional[str] = None,
    yt_cookies_path: Optional[str] = None,
    is_freemium: Optional[bool] = None,
    override_dir: Optional[Path] = None,
):
    free_flag = _is_freemium_edition_runtime() if is_freemium is None else bool(is_freemium)
    prof = _load_ez12_yt_auth_profile(override_dir=override_dir)
    eff_sb = bool(prof.get('remove_sponsorblock', True)) if remove_sponsorblock is None else bool(remove_sponsorblock)
    eff_mode = str(yt_auth_mode if yt_auth_mode is not None else prof.get('auth_mode', 'none') or 'none').strip().lower()
    eff_br = str(yt_auth_browser if yt_auth_browser is not None else prof.get('browser_name', 'chrome') or 'chrome').strip().lower()
    eff_cp = str(yt_cookies_path if yt_cookies_path is not None else prof.get('cookies_txt_path', '') or '').strip()

    extra = []
    meta = {'sponsorblock_active': False, 'auth_active': False, 'auth_mode': 'none', 'pro_required': False}

    if free_flag and eff_mode in ('browser', 'cookies_file'):
        if yt_auth_mode is not None:
            meta['pro_required'] = True
            return False, [], meta, 'YouTube Account / Premium sign-in requires EZ Cinematrix PRO v3.5. SponsorBlock works free in Freemium.'
        eff_mode = 'none'

    if eff_sb:
        extra.extend(['--sponsorblock-remove', _EZ12_SPONSORBLOCK_CATS])
        meta['sponsorblock_active'] = True

    if not free_flag:
        if eff_mode == 'browser':
            if eff_br not in _EZ12_ALLOWED_BROWSERS:
                return False, [], meta, f"Unsupported browser '{eff_br}'."
            extra.extend(['--cookies-from-browser', eff_br])
            meta['auth_active'] = True
            meta['auth_mode'] = f'browser:{eff_br}'
        elif eff_mode == 'cookies_file':
            ok_c, cl_c, c_err = _validate_ez12_cookies_path(eff_cp)
            if not ok_c:
                return False, [], meta, c_err
            extra.extend(['--cookies', cl_c])
            meta['auth_active'] = True
            meta['auth_mode'] = 'cookies_file'

    return True, extra, meta, ''


def _format_ez12_ytdlp_error_hint(raw_stderr: str) -> str:
    txt = str(raw_stderr or '').strip()
    low = txt.lower()
    if any(k in low for k in ('could not copy chrome cookie database', 'dpapi', 'database is locked', 'failed to decrypt', 'cookie database')):
        return 'Browser cookie DB locked on Windows while Chrome/Edge is open. Close browser briefly OR upload a local cookies.txt file.'
    if 'sign in to confirm' in low or 'not a bot' in low:
        return "YouTube requested account verification ('not a bot'). Enable PRO YT-Auth (Browser or cookies.txt) and retry."
    return (txt or 'yt-dlp download failed.')[-350:]


def _fetch_youtube_or_media_url_ez12(
    raw_url: str,
    start_offset_sec: float = 0.0,
    duration_sec: float = 15.0,
    include_video: bool = False,
    is_freemium: Optional[bool] = None,
    remove_sponsorblock: Optional[bool] = None,
    yt_auth_mode: Optional[str] = None,
    yt_auth_browser: Optional[str] = None,
    yt_cookies_path: Optional[str] = None,
) -> dict:
    """Safely fetches & trims YouTube/public media URL into 48 kHz WAV (+ optional PRO Slot 5 24fps MP4) with SponsorBlock & PRO local YouTube auth."""
    free_flag = _is_freemium_edition_runtime() if is_freemium is None else bool(is_freemium)
    ok_u, clean_url, u_err = _validate_public_media_url_ez12(raw_url, resolve_dns=True)
    if not ok_u:
        return {'ok': False, 'error': f'Blocked unsafe URL: {u_err}'}
    ok_fl, extra_args, auth_meta, fl_err = _build_ez12_ytdlp_extra_args(
        remove_sponsorblock=remove_sponsorblock,
        yt_auth_mode=yt_auth_mode,
        yt_auth_browser=yt_auth_browser,
        yt_cookies_path=yt_cookies_path,
        is_freemium=free_flag,
    )
    if not ok_fl:
        return {'ok': False, 'pro_required': bool(auth_meta.get('pro_required')), 'error': fl_err}
    yt_cmd = _find_ytdlp_cmd_ez12()
    if not yt_cmd:
        return {'ok': False, 'missing_ytdlp': True, 'error': 'yt-dlp is not installed (run: pip install -U yt-dlp).'}
    ffmpeg_bin = _find_ffmpeg_bin_ez12()
    if not ffmpeg_bin:
        return {'ok': False, 'error': 'FFmpeg not found (checked PATH and bundled imageio-ffmpeg).'}

    s_sec = max(0.0, float(start_offset_sec or 0.0))
    req_dur = max(1.0, float(duration_sec or 15.0))
    freemium_notice = ''
    freemium_capped = False
    eff_video = bool(include_video)
    if free_flag:
        if req_dur > _EZ12_FREEMIUM_MAX_CLIP_SEC:
            req_dur = _EZ12_FREEMIUM_MAX_CLIP_SEC
            freemium_capped = True
            freemium_notice = 'Freemium caps YouTube/URL clips to 15s audio. Upgrade to PRO for unlimited length + Slot 5 video capture.'
        if eff_video:
            eff_video = False
            freemium_capped = True
            freemium_notice = 'YouTube Video -> Slot 5 Motion Reference is a PRO feature (Freemium fetched 15s audio).'
    else:
        req_dur = min(_EZ12_PRO_MAX_CLIP_SEC, req_dur)

    auth_only_args = []
    idx = 0
    while idx < len(extra_args):
        tok = extra_args[idx]
        if tok in ('--cookies-from-browser', '--cookies') and idx + 1 < len(extra_args):
            auth_only_args.extend([tok, extra_args[idx + 1]])
            idx += 2
        else:
            idx += 1

    lib_root = _resolve_ez12_shared_media_root(is_freemium=free_flag)
    sb_key = 'sb1' if auth_meta.get('sponsorblock_active') else 'sb0'
    url_hash = hashlib.sha256(f'{clean_url}|{s_sec:.2f}|{req_dur:.2f}|{int(eff_video)}|{sb_key}'.encode('utf-8')).hexdigest()[:10]
    title_str = f'yt_{url_hash}'
    try:
        mp = subprocess.run(
            yt_cmd + ['--no-playlist', '--dump-single-json', '--no-warnings'] + auth_only_args + ['--', clean_url],
            capture_output=True, text=True, timeout=25, shell=False,
        )
        if mp.returncode == 0 and mp.stdout.strip():
            j_info = json.loads(mp.stdout.strip().splitlines()[-1])
            t_raw = str(j_info.get('title') or '').strip()
            if t_raw:
                title_str = t_raw[:100]
    except Exception:
        pass

    slug = re.sub(r'[^a-zA-Z0-9_-]+', '_', title_str).strip('_')[:28] or f'yt_{url_hash}'
    wav_name = f'EZ_YT_{slug}_{int(s_sec)}s_{url_hash[:6]}.wav'
    wav_dst = _safe_path_under_ez12(lib_root, 'audio', wav_name)
    vid_name = f'EZ_YT_{slug}_{int(s_sec)}s_{url_hash[:6]}.mp4'
    vid_dst = _safe_path_under_ez12(lib_root, 'motion_5s', vid_name)

    sponsorblock_fallback_notice = ''
    if not (wav_dst.is_file() and wav_dst.stat().st_size > 1024 and (not eff_video or vid_dst.is_file())):
        raw_tpl = str(_safe_path_under_ez12(lib_root, 'raw', f'yt_{url_hash}.%(ext)s'))
        fmt_sel = 'bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/best[height<=1080]/best' if eff_video else 'bestaudio/best'
        dl = subprocess.run(
            yt_cmd + [
                '--no-playlist', '--no-warnings', '--ffmpeg-location', ffmpeg_bin,
                '--force-keyframes-at-cuts',
                '--download-sections', f'*{s_sec:.2f}-{s_sec + req_dur:.2f}',
                '-f', fmt_sel, '-o', raw_tpl,
            ] + extra_args + ['--', clean_url],
            capture_output=True, text=True, timeout=240, shell=False,
        )
        cands = sorted(
            [p for p in (lib_root / 'raw').glob(f'yt_{url_hash}.*') if p.is_file() and not p.name.endswith('.part') and p.stat().st_size > 512],
            key=lambda p: p.stat().st_size, reverse=True,
        )
        if (dl.returncode != 0 or not cands) and auth_meta.get('sponsorblock_active'):
            dl_r = subprocess.run(
                yt_cmd + [
                    '--no-playlist', '--no-warnings', '--ffmpeg-location', ffmpeg_bin,
                    '--force-keyframes-at-cuts',
                    '--download-sections', f'*{s_sec:.2f}-{s_sec + req_dur:.2f}',
                    '-f', fmt_sel, '-o', raw_tpl,
                ] + auth_only_args + ['--', clean_url],
                capture_output=True, text=True, timeout=240, shell=False,
            )
            r_cands = sorted(
                [p for p in (lib_root / 'raw').glob(f'yt_{url_hash}.*') if p.is_file() and not p.name.endswith('.part') and p.stat().st_size > 512],
                key=lambda p: p.stat().st_size, reverse=True,
            )
            if dl_r.returncode == 0 and r_cands:
                dl = dl_r
                cands = r_cands
                auth_meta['sponsorblock_active'] = False
                sponsorblock_fallback_notice = 'Chosen time window was 100% sponsor/intro; fetched cleanly without SponsorBlock cut.'
        if dl.returncode != 0 or not cands:
            return {'ok': False, 'error': _format_ez12_ytdlp_error_hint(dl.stderr or dl.stdout)}
        raw_f = cands[0]
        a_proc = subprocess.run(
            [ffmpeg_bin, '-y', '-i', str(raw_f), '-t', f'{req_dur:.3f}', '-vn', '-acodec', 'pcm_s16le', '-ar', '48000', '-ac', '2', str(wav_dst)],
            capture_output=True, text=True, timeout=180, shell=False,
        )
        if a_proc.returncode != 0 or not wav_dst.is_file():
            return {'ok': False, 'error': (a_proc.stderr or 'FFmpeg audio trim failed.')[-350:]}
        if eff_video:
            subprocess.run(
                [
                    ffmpeg_bin, '-y', '-i', str(raw_f), '-t', f'{min(15.0, req_dur):.3f}',
                    '-vf', "scale='min(1280,iw)':-2:flags=lanczos,fps=24",
                    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18', '-preset', 'fast',
                    '-c:a', 'aac', '-ar', '48000', '-b:a', '192k', '-movflags', '+faststart', str(vid_dst),
                ],
                capture_output=True, text=True, timeout=240, shell=False,
            )

    rel_aud = f'{lib_root.name}/audio/{wav_name}'
    rel_vid = f'{lib_root.name}/motion_5s/{vid_name}' if (eff_video and vid_dst.is_file()) else ''
    return {
        'ok': True,
        'title': title_str,
        'audio_path': str(wav_dst),
        'rel_audio_file': rel_aud,
        'audio_rel_path': rel_aud,
        'video_path': str(vid_dst) if rel_vid else '',
        'rel_video_file': rel_vid,
        'slot5_rel_path': rel_vid,
        'duration_sec': round(req_dur, 2),
        'is_freemium': free_flag,
        'freemium_capped': freemium_capped,
        'freemium_notice': freemium_notice,
        'sponsorblock_active': bool(auth_meta.get('sponsorblock_active')),
        'sponsorblock_fallback_notice': sponsorblock_fallback_notice,
        'auth_mode': str(auth_meta.get('auth_mode') or 'none'),
    }


def _save_ez12_live_capture_bytes(
    raw_bytes: bytes,
    filename: str = 'capture.webm',
    capture_kind: str = 'microphone',
    is_freemium: Optional[bool] = None,
) -> dict:
    """Persists and normalizes inline EZ [12] live microphone or PRO webcam Mo-Cap browser uploads."""
    free_flag = _is_freemium_edition_runtime() if is_freemium is None else bool(is_freemium)
    kind = str(capture_kind or 'microphone').strip().lower()
    if kind not in ('microphone', 'webcam', 'sfx'):
        kind = 'microphone'
    if free_flag and kind == 'webcam':
        return {
            'ok': False,
            'pro_required': True,
            'error': 'Live Webcam Mo-Cap on EZ [12] is exclusive to PRO Edition. Freemium supports Live Microphone capture (up to 15s).',
        }
    if not raw_bytes:
        return {'ok': False, 'error': 'Empty capture payload.'}
    if len(raw_bytes) > _EZ12_MAX_UPLOAD_BYTES:
        return {'ok': False, 'error': 'Capture exceeds 250 MB upload cap.'}

    ffmpeg_bin = _find_ffmpeg_bin_ez12()
    lib_root = _resolve_ez12_shared_media_root(is_freemium=free_flag)
    ts = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    ext = Path(str(filename or 'capture.webm')).suffix.lower()
    if ext not in {'.webm', '.wav', '.mp3', '.ogg', '.m4a', '.mp4', '.mov'}:
        ext = '.webm'
    slug = re.sub(r'[^a-zA-Z0-9_-]+', '_', Path(str(filename or kind)).stem).strip('_')[:24] or kind
    raw_dst = _safe_path_under_ez12(lib_root, 'raw', f'ez12_{kind}_{ts}_{slug}{ext}')
    raw_dst.write_bytes(raw_bytes)

    max_dur = _EZ12_FREEMIUM_MAX_CLIP_SEC if free_flag else _EZ12_PRO_MAX_CLIP_SEC
    wav_name = f'EZ_LIVE_{kind.upper()}_{ts}_{slug}.wav'
    wav_dst = _safe_path_under_ez12(lib_root, 'audio', wav_name)
    vid_name = f'EZ_MOCAP_LIVE_{ts}_{slug}.mp4'
    vid_dst = _safe_path_under_ez12(lib_root, 'motion_5s', vid_name)

    if ffmpeg_bin:
        subprocess.run(
            [ffmpeg_bin, '-y', '-i', str(raw_dst), '-t', f'{max_dur:.3f}', '-vn', '-acodec', 'pcm_s16le', '-ar', '48000', '-ac', '2', str(wav_dst)],
            capture_output=True, text=True, timeout=180, shell=False,
        )
        if kind == 'webcam':
            subprocess.run(
                [
                    ffmpeg_bin, '-y', '-i', str(raw_dst), '-t', f'{min(15.0, max_dur):.3f}',
                    '-vf', "scale='min(1280,iw)':-2:flags=lanczos,fps=24",
                    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18', '-preset', 'fast',
                    '-c:a', 'aac', '-ar', '48000', '-b:a', '192k', '-movflags', '+faststart', str(vid_dst),
                ],
                capture_output=True, text=True, timeout=240, shell=False,
            )
    elif ext == '.wav':
        shutil.copy2(raw_dst, wav_dst)

    rel_aud = f'{lib_root.name}/audio/{wav_name}' if wav_dst.is_file() else ''
    rel_vid = f'{lib_root.name}/motion_5s/{vid_name}' if (kind == 'webcam' and vid_dst.is_file()) else ''
    return {
        'ok': bool(rel_aud or rel_vid),
        'capture_kind': kind,
        'audio_path': str(wav_dst) if rel_aud else '',
        'rel_audio_file': rel_aud,
        'video_path': str(vid_dst) if rel_vid else '',
        'rel_video_file': rel_vid,
        'is_freemium': free_flag,
        'max_duration_sec': max_dur,
        'error': '' if (rel_aud or rel_vid) else 'FFmpeg conversion failed for uploaded recording.',
    }

ACESTEP_BACKEND_MODES = [
    'Suno + ACE-Step 1.5 Local Fallback (Auto)',
    'ACE-Step 1.5 Local Only (100% Offline)',
    'Suno Cloud / Local File Only',
]

SUNO_TAIL_EXTENSION_MODES = [
    'Beat-Phase / ACE-Step Musical Outpaint (Seamless)',
    'Standard Cosine Loop (0.75s Crossfade)',
]

SUNO_AUDIO_FOLDER_MODES = [
    'Concatenate All Clips in Order (Seamless Speech / Playlist)',
    'Select Single Clip by Index',
    'Shuffle / Random Clip Order (Concatenate All)',
]

SUNO_REF_VIDEO_COMBINE_MODES = [
    'Sequential Montage (Beat-Synced Multi-Clip Timeline)',
    'Evenly Distributed Keyframe Acts (Style & Motion Cuts)',
    'Loop / Extend Across Full Audio Duration',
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

SUNO_LYRICS_EXPORT_FORMATS = [
    'TXT (.lyrics.txt)',
    'Markdown (.lyrics.md)',
    'JSON (.lyrics.json)',
]

_UUID_PATTERN = re.compile(
    r'([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})'
)

_ACTIVE_SUNO_SESSION_CACHE = {'packet': None}
_LAST_SUNO_FETCH_STATE = {'blocked': False, 'reason': '', 'http_status': 0, 'song_uuid': ''}


def get_active_suno_session_packet() -> dict:
    pkt = _ACTIVE_SUNO_SESSION_CACHE.get('packet')
    return dict(pkt) if isinstance(pkt, dict) and pkt.get('active') else {}


def save_suno_lyrics_document(
    lyrics: str,
    tags: str = '',
    title: str = '',
    bpm: float = 0.0,
    duration_sec: float = 0.0,
    start_offset_sec: float = 0.0,
    suno_url: str = '',
    music_video_prompt: str = '',
    export_format: str = 'TXT (.lyrics.txt)',
    output_dir=None,
    exact_stem: str = '',
) -> Path:
    out_folder = Path(output_dir) if output_dir else Path.cwd()
    out_folder.mkdir(parents=True, exist_ok=True)
    safe_stem = re.sub(r'[^A-Za-z0-9._-]+', '_', str(exact_stem or title or 'suno_track').strip()).strip('._') or 'suno_track'
    fmt_low = str(export_format or '').lower()
    if 'json' in fmt_low:
        out_path = out_folder / f'{safe_stem}.lyrics.json'
        payload = {
            'title': str(title or safe_stem),
            'tags': str(tags or ''),
            'bpm': round(float(bpm or 0.0), 2),
            'duration_sec': round(float(duration_sec or 0.0), 3),
            'start_offset_sec': round(float(start_offset_sec or 0.0), 3),
            'suno_url': str(suno_url or ''),
            'lyrics': str(lyrics or ''),
            'music_video_prompt': str(music_video_prompt or ''),
        }
        out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding='utf-8')
        return out_path
    if 'md' in fmt_low or 'markdown' in fmt_low:
        out_path = out_folder / f'{safe_stem}.lyrics.md'
        md_lines = [
            f'# {title or safe_stem}',
            '',
            f'- **Style Tags:** {tags or "N/A"}',
            f'- **BPM:** {float(bpm or 0.0):.1f}',
            f'- **Duration:** {float(duration_sec or 0.0):.2f}s (Offset: {float(start_offset_sec or 0.0):.2f}s)',
        ]
        if suno_url:
            md_lines.append(f'- **Suno Source:** {suno_url}')
        if lyrics:
            md_lines.extend(['', '## Lyrics', '', str(lyrics).strip()])
        if music_video_prompt:
            md_lines.extend(['', '## Music Video Prompt', '', str(music_video_prompt).strip()])
        out_path.write_text('\n'.join(md_lines) + '\n', encoding='utf-8')
        return out_path
    out_path = out_folder / f'{safe_stem}.lyrics.txt'
    txt_lines = [
        f'Title: {title or safe_stem}',
        f'Style Tags: {tags or "N/A"}',
        f'BPM: {float(bpm or 0.0):.1f} | Duration: {float(duration_sec or 0.0):.2f}s | Offset: {float(start_offset_sec or 0.0):.2f}s',
    ]
    if suno_url:
        txt_lines.append(f'Suno Source: {suno_url}')
    if lyrics:
        txt_lines.extend(['', '--- LYRICS ---', str(lyrics).strip()])
    if music_video_prompt:
        txt_lines.extend(['', '--- MUSIC VIDEO PROMPT ---', str(music_video_prompt).strip()])
    out_path.write_text('\n'.join(txt_lines) + '\n', encoding='utf-8')
    return out_path


def _resolve_ffmpeg_binary() -> str:
    found = shutil.which('ffmpeg')
    if found:
        return found
    try:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and os.path.exists(exe):
            return exe
    except Exception as _ez_diag_err:
        _ez_diag_warn('_resolve_ffmpeg_binary:177', _ez_diag_err)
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


_AUDIO_EXTS = ('.mp3', '.wav', '.flac', '.ogg', '.m4a')
_VIDEO_EXTS = ('.mp4', '.mkv', '.webp', '.mov', '.webm', '.avi', '.gif')


def _natural_sort_key(value: str) -> list:
    parts = re.split(r'(\d+)', str(value or '').lower())
    return [int(p) if p.isdigit() else p for p in parts]


def discover_local_audio_files() -> list:
    discovered = ['None (Use Suno URL, Custom Path or API)']
    search_roots = []
    try:
        in_dir = Path(folder_paths.get_input_directory())
        shared_dir = _resolve_ez12_shared_media_root()
        search_roots.extend([shared_dir / 'audio', in_dir, in_dir / 'music', in_dir / 'suno_cache'])
    except Exception as _ez_diag_err:
        _ez_diag_warn('discover_local_audio_files:209', _ez_diag_err)
    try:
        out_dir = Path(folder_paths.get_output_directory())
        search_roots.append(out_dir)
    except Exception as _ez_diag_err:
        _ez_diag_warn('discover_local_audio_files:214', _ez_diag_err)
    try:
        models_dir = Path(folder_paths.models_dir)
        search_roots.append(models_dir / 'music')
    except Exception as _ez_diag_err:
        _ez_diag_warn('discover_local_audio_files:219', _ez_diag_err)
    seen = set(discovered)
    for root in search_roots:
        if not root or not root.exists():
            continue
        try:
            for f in sorted(root.rglob('*'), key=lambda p: _natural_sort_key(str(p))):
                if f.is_file() and f.suffix.lower() in _AUDIO_EXTS:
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


def discover_local_audio_folders() -> list:
    discovered = ['None (Use Single Audio File, Custom Path or Suno URL)']
    search_roots = []
    try:
        in_dir = Path(folder_paths.get_input_directory())
        search_roots.append((in_dir, 'input'))
    except Exception as _ez_diag_err:
        _ez_diag_warn('discover_local_audio_folders:248', _ez_diag_err)
    try:
        out_dir = Path(folder_paths.get_output_directory())
        search_roots.append((out_dir, 'output'))
    except Exception as _ez_diag_err:
        _ez_diag_warn('discover_local_audio_folders:253', _ez_diag_err)
    try:
        models_dir = Path(folder_paths.models_dir) / 'music'
        search_roots.append((models_dir, 'models'))
    except Exception as _ez_diag_err:
        _ez_diag_warn('discover_local_audio_folders:258', _ez_diag_err)
    seen = set(discovered)
    for root, root_tag in search_roots:
        if not root or not root.exists():
            continue
        try:
            folder_counts = {}
            for dirpath, _dirnames, filenames in os.walk(str(root)):
                aud_cnt = sum(1 for fn in filenames if Path(fn).suffix.lower() in _AUDIO_EXTS)
                if aud_cnt > 0:
                    folder_counts[Path(dirpath)] = aud_cnt
            for folder_p in sorted(folder_counts.keys(), key=lambda p: _natural_sort_key(str(p))):
                try:
                    rel = str(folder_p.relative_to(root)).replace('\\', '/')
                except Exception:
                    rel = folder_p.name
                if rel in ('', '.'):
                    rel = '.'
                cnt = folder_counts[folder_p]
                suffix_tag = f' [{root_tag}]' if root_tag != 'input' else ''
                label = f'{rel} ({cnt} files){suffix_tag}'
                if label not in seen:
                    seen.add(label)
                    discovered.append(label)
        except Exception:
            continue
    return discovered


def discover_local_reference_videos(include_none: bool = True) -> list:
    files = []
    seen = set()
    try:
        in_dir = folder_paths.get_input_directory()
        for root, _dirs, fnames in os.walk(in_dir):
            for fname in fnames:
                if Path(fname).suffix.lower() in _VIDEO_EXTS:
                    rel_p = os.path.relpath(os.path.join(root, fname), in_dir).replace('\\', '/')
                    if rel_p not in seen:
                        seen.add(rel_p)
                        files.append(rel_p)
    except Exception as _ez_diag_err:
        _ez_diag_warn('discover_local_reference_videos:300', _ez_diag_err)
    try:
        out_dir = folder_paths.get_output_directory()
        for root, _dirs, fnames in os.walk(out_dir):
            for fname in fnames:
                if Path(fname).suffix.lower() in _VIDEO_EXTS:
                    rel_p = os.path.relpath(os.path.join(root, fname), out_dir).replace('\\', '/')
                    tagged = f'{rel_p} [output]'
                    if tagged not in seen:
                        seen.add(tagged)
                        files.append(tagged)
    except Exception as _ez_diag_err:
        _ez_diag_warn('discover_local_reference_videos:312', _ez_diag_err)
    sorted_files = sorted(files, key=_natural_sort_key)
    if include_none:
        return ['None'] + sorted_files
    return sorted_files if sorted_files else ['None']


def _resolve_suno_credentials_file() -> Path:
    here = Path(__file__).resolve().parent
    pkg_root = here.parent
    cand_dirs = [pkg_root.parent.parent / 'CONFIG']
    env_dt = str(os.environ.get('EZ_STUDIO_DEVTOOLS_DIR', '') or '').strip()
    if env_dt:
        cand_dirs.append(Path(env_dt) / 'CONFIG')
    for anc in pkg_root.parents:
        cand_dt_cfg = anc / 'EZ_Studio_DevTools' / 'CONFIG'
        if cand_dt_cfg.is_dir():
            cand_dirs.append(cand_dt_cfg)
            break
    cand_dirs.append(pkg_root)
    for cand_dir in cand_dirs:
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
        except Exception as _ez_diag_err:
            _ez_diag_warn('_load_or_save_suno_credentials:364', _ez_diag_err)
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
    except Exception as _ez_diag_err:
        _ez_diag_warn('_save_sidecar_metadata:381', _ez_diag_err)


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
            except Exception as _ez_diag_err:
                _ez_diag_warn('_load_sidecar_or_embedded_lyrics:434', _ez_diag_err)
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
        except Exception as _ez_diag_err:
            _ez_diag_warn('_load_sidecar_or_embedded_lyrics:458', _ez_diag_err)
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


def _resolve_suno_session_auth_headers(api_key: str = '') -> tuple:
    """Resolve optional user-supplied Suno Bearer JWT or Clerk session cookie (from suno_api_key or env SUNO_JWT / SUNO_COOKIE).

    Never logs credential values. Returns (auth_headers_dict, auth_mode_label).
    """
    raw_cred = str(api_key or '').strip()
    if not raw_cred:
        raw_cred = str(
            os.environ.get('SUNO_JWT')
            or os.environ.get('SUNO_BEARER_TOKEN')
            or os.environ.get('SUNO_COOKIE')
            or os.environ.get('SUNO_SESSION_COOKIE')
            or ''
        ).strip()
    if not raw_cred:
        return ({}, 'public')
    ua = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'
    base_h = {
        'User-Agent': ua,
        'Origin': 'https://suno.com',
        'Referer': 'https://suno.com/',
        'Accept': 'application/json',
    }
    clean_tok = raw_cred[7:].strip() if raw_cred.lower().startswith('bearer ') else raw_cred
    # Case 1: Direct Suno Clerk Bearer JWT (three dot-separated base64url segments starting with eyJ)
    if clean_tok.startswith('eyJ') and clean_tok.count('.') == 2 and ';' not in clean_tok:
        base_h['Authorization'] = f'Bearer {clean_tok}'
        return (base_h, 'suno_bearer_jwt')
    # Case 2: Suno Browser Cookie string (contains __client= or __session= or Cookie:)
    cookie_str = raw_cred[7:].strip() if raw_cred.lower().startswith('cookie:') else raw_cred
    if ('__client=' in cookie_str) or ('__session=' in cookie_str):
        # Extract __session JWT directly if present as immediate fallback
        sess_m = re.search(r'(?:^|;\s*)__session=(eyJ[^;\s]+)', cookie_str)
        jwt_tok = sess_m.group(1).strip() if sess_m else ''
        # Exchange __client cookie via Clerk for a fresh short-lived Bearer JWT
        if '__client=' in cookie_str:
            try:
                clerk_h = {
                    'User-Agent': ua,
                    'Cookie': cookie_str,
                    'Origin': 'https://suno.com',
                    'Referer': 'https://suno.com/',
                    'Accept': 'application/json',
                }
                c_req = urllib.request.Request(
                    'https://clerk.suno.com/v1/client?_clerk_js_version=5.15.0',
                    headers=clerk_h,
                )
                with urllib.request.urlopen(c_req, timeout=12) as c_resp:
                    c_data = json.loads(c_resp.read().decode('utf-8', errors='ignore'))
                resp_obj = c_data.get('response') if isinstance(c_data, dict) else {}
                if not isinstance(resp_obj, dict):
                    resp_obj = {}
                sid = str(resp_obj.get('last_active_session_id') or '').strip()
                if not sid and isinstance(resp_obj.get('sessions'), list) and resp_obj['sessions']:
                    sid = str((resp_obj['sessions'][0] or {}).get('id') or '').strip()
                if sid:
                    t_req = urllib.request.Request(
                        f'https://clerk.suno.com/v1/client/sessions/{sid}/tokens?_clerk_js_version=5.15.0',
                        data=b'',
                        headers=clerk_h,
                        method='POST',
                    )
                    with urllib.request.urlopen(t_req, timeout=12) as t_resp:
                        t_data = json.loads(t_resp.read().decode('utf-8', errors='ignore'))
                    fresh_jwt = str((t_data or {}).get('jwt') or '').strip()
                    if fresh_jwt:
                        jwt_tok = fresh_jwt
            except Exception as _ez_diag_err:
                _ez_diag_warn('_resolve_suno_session_auth_headers:544', _ez_diag_err)
        base_h['Cookie'] = cookie_str
        if jwt_tok:
            base_h['Authorization'] = f'Bearer {jwt_tok}'
            return (base_h, 'suno_clerk_cookie_jwt')
        return (base_h, 'suno_cookie_only')
    # Third-party API key (e.g. sunoapi.org) — do not send to suno.com directly
    return ({}, 'third_party_api_key')


def _fetch_suno_song_by_url_or_id(
    suno_url_or_id: str,
    api_endpoint: str = '',
    api_key: str = '',
) -> tuple:
    _LAST_SUNO_FETCH_STATE.update({'blocked': False, 'reason': '', 'http_status': 0, 'song_uuid': ''})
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
    auth_headers, auth_mode = _resolve_suno_session_auth_headers(api_key=api_key)
    api_headers = {
        'User-Agent': headers['User-Agent'],
        'Accept': 'application/json',
        'Origin': 'https://suno.com',
        'Referer': 'https://suno.com/',
    }
    if auth_headers:
        api_headers.update(auth_headers)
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
        _LAST_SUNO_FETCH_STATE.update({'blocked': True, 'reason': 'invalid_or_unresolved_suno_url'})
        return (Path(''), '', '', '')
    _LAST_SUNO_FETCH_STATE['song_uuid'] = song_uuid
    cached_wav = cache_dir / f'suno_{song_uuid}.wav'
    cached_mp3 = cache_dir / f'suno_{song_uuid}.mp3'
    cached_mp4 = cache_dir / f'suno_{song_uuid}.mp4'
    cached_m4a = cache_dir / f'suno_{song_uuid}.m4a'
    for cand_cached in (cached_wav, cached_mp3, cached_mp4, cached_m4a):
        if cand_cached.exists() and cand_cached.stat().st_size > 16384:
            c_lyr, c_tags, c_title = _load_sidecar_or_embedded_lyrics(cand_cached)
            c_lyr = _clean_suno_lyrics_str(c_lyr)
            c_tags = _decode_unicode_escapes(c_tags)
            print(f'[EZ-SUNO-12] ⚡ Loaded cached Suno track & metadata for {song_uuid} ({c_title or cand_cached.name})')
            return (cand_cached, c_lyr, c_tags, c_title)
    lyrics_found = ''
    tags_found = ''
    title_found = ''
    audio_url_found = ''
    wav_url_found = ''
    video_url_found = f'https://cdn1.suno.ai/{song_uuid}.mp4'
    unencrypted_media_url = ''
    suno_api_forbidden = False

    def _ingest_suno_clip_dict(clip_obj: dict) -> None:
        nonlocal title_found, tags_found, lyrics_found, audio_url_found, video_url_found, unencrypted_media_url, suno_api_forbidden
        if not isinstance(clip_obj, dict):
            return
        if not title_found:
            title_found = str(clip_obj.get('title') or '').strip()
        meta_j = clip_obj.get('metadata') if isinstance(clip_obj.get('metadata'), dict) else {}
        if not tags_found:
            tags_found = _decode_unicode_escapes(meta_j.get('tags') or clip_obj.get('tags') or '')
        if not lyrics_found:
            raw_pr_j = str(meta_j.get('prompt') or clip_obj.get('prompt') or '').strip()
            if raw_pr_j:
                lyrics_found = _clean_suno_lyrics_str(raw_pr_j)
        raw_aurl_j = str(clip_obj.get('audio_url') or '').strip()
        if 'forbidden' in raw_aurl_j.lower():
            suno_api_forbidden = True
        elif raw_aurl_j.startswith('http'):
            audio_url_found = raw_aurl_j
            suno_api_forbidden = False
        raw_vurl_j = str(clip_obj.get('video_url') or '').strip()
        if raw_vurl_j.startswith('http') and 'forbidden' not in raw_vurl_j.lower():
            video_url_found = raw_vurl_j
        if not unencrypted_media_url:
            for m_item in (clip_obj.get('media_urls') or []):
                if isinstance(m_item, dict):
                    mu = str(m_item.get('url') or '').strip()
                    if mu.startswith('http') and not m_item.get('encoding') and 'forbidden' not in mu.lower():
                        unencrypted_media_url = mu
                        break

    # Authenticated Suno account endpoints first (when user supplied SUNO_JWT / SUNO_COOKIE or pasted it into suno_api_key)
    if auth_headers:
        for feed_url in (
            f'https://studio-api.prod.suno.com/api/feed/v2?ids={song_uuid}',
            f'https://studio-api.prod.suno.com/api/feed/?ids={song_uuid}',
        ):
            try:
                f_req = urllib.request.Request(feed_url, headers=api_headers)
                with urllib.request.urlopen(f_req, timeout=15) as f_resp:
                    f_json = json.loads(f_resp.read().decode('utf-8', errors='ignore'))
                if isinstance(f_json, dict) and isinstance(f_json.get('clips'), list) and f_json['clips']:
                    _ingest_suno_clip_dict(f_json['clips'][0])
                elif isinstance(f_json, list) and f_json and isinstance(f_json[0], dict):
                    _ingest_suno_clip_dict(f_json[0])
                if audio_url_found:
                    break
            except Exception:
                continue
        if not audio_url_found:
            try:
                wav_req = urllib.request.Request(
                    f'https://studio-api.prod.suno.com/api/gen/{song_uuid}/wav_file/',
                    headers=api_headers,
                )
                with urllib.request.urlopen(wav_req, timeout=15) as w_resp:
                    w_json = json.loads(w_resp.read().decode('utf-8', errors='ignore'))
                if isinstance(w_json, dict):
                    cand_w = str(w_json.get('wav_file_url') or w_json.get('url') or '').strip()
                    if cand_w.startswith('http') and 'forbidden' not in cand_w.lower():
                        wav_url_found = cand_w
            except Exception as _ez_diag_err:
                _ez_diag_warn('_fetch_suno_song_by_url_or_id:680', _ez_diag_err)
    try:
        clip_req = urllib.request.Request(
            f'https://studio-api.prod.suno.com/api/clip/{song_uuid}',
            headers=api_headers,
        )
        with urllib.request.urlopen(clip_req, timeout=15) as clip_resp:
            clip_json = json.loads(clip_resp.read().decode('utf-8', errors='ignore'))
        if isinstance(clip_json, dict):
            _ingest_suno_clip_dict(clip_json)
    except Exception as _ez_diag_err:
        _ez_diag_warn('_fetch_suno_song_by_url_or_id:691', _ez_diag_err)
    if not page_html and (not lyrics_found or not audio_url_found):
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
            except Exception as _ez_diag_err:
                _ez_diag_warn('_fetch_suno_song_by_url_or_id:711', _ez_diag_err)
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
        if '"audio_url":"https://studio-api.prod.suno.com/api/forbidden"' in schema_win or 'api/forbidden' in schema_win:
            suno_api_forbidden = True
        m_vurl = re.search(r'"video_url"\s*:\s*"(https://[^"]+\.mp4(?:\?[^"]*)?)"', schema_win)
        if m_vurl:
            video_url_found = m_vurl.group(1).strip()
        m_aurl = re.search(r'"audio_url"\s*:\s*"(https://[^"]+\.(?:mp3|m4a|wav|ogg)(?:\?[^"]*)?)"', schema_win)
        if m_aurl and 'forbidden' not in m_aurl.group(1).lower():
            audio_url_found = m_aurl.group(1).strip()
        if not unencrypted_media_url:
            for m_med in re.finditer(r'\{[^{}]{10,600}"url"\s*:\s*"(https://[^"]+)"[^{}]{0,400}\}', schema_win):
                obj_txt = m_med.group(0)
                cand_u = m_med.group(1).strip()
                if '"encoding"' not in obj_txt and 'forbidden' not in cand_u.lower() and 'sil-100.mp3' not in cand_u.lower():
                    unencrypted_media_url = cand_u
                    break
        if not title_found:
            m_ti = re.search(r'"title"\s*:\s*"((?:[^"\\]|\\.){1,240})"', schema_win)
            if m_ti:
                raw_ti = _decode_unicode_escapes(m_ti.group(1)).replace('\\"', '"').strip()
                title_found = _resolve_rsc_flight_pointer(raw_ti, unescaped).strip()
        if not tags_found:
            m_tg = re.search(r'"tags"\s*:\s*"((?:[^"\\]|\\.){2,800})"', schema_win)
            if m_tg:
                raw_tg = _decode_unicode_escapes(m_tg.group(1)).replace('\\"', '"').rstrip('\\').strip()
                tags_found = _resolve_rsc_flight_pointer(raw_tg, unescaped).strip()
        if not lyrics_found:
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
    for cand_c in (cached_wav, cached_mp4, cached_mp3, cached_m4a):
        if cand_c.exists() and cand_c.stat().st_size > 16384:
            active_cached = cand_c
            break
    last_http_status = 0
    if active_cached is None:
        download_candidates = []
        if wav_url_found:
            download_candidates.append((wav_url_found, cached_wav))
        if audio_url_found and 'forbidden' not in audio_url_found.lower():
            ext_a = cached_wav if '.wav' in audio_url_found.lower() else (cached_m4a if '.m4a' in audio_url_found.lower() else cached_mp3)
            download_candidates.append((audio_url_found, ext_a))
        if unencrypted_media_url:
            ext_target = cached_mp4 if '.mp4' in unencrypted_media_url.lower() else (cached_m4a if '.m4a' in unencrypted_media_url.lower() else cached_mp3)
            download_candidates.append((unencrypted_media_url, ext_target))
        download_candidates.extend([
            (video_url_found, cached_mp4),
            (f'https://cdn1.suno.ai/{song_uuid}.mp4', cached_mp4),
            (f'https://cdn2.suno.ai/{song_uuid}.mp4', cached_mp4),
            (f'https://cdn1.suno.ai/{song_uuid}.mp3', cached_mp3),
            (f'https://cdn2.suno.ai/{song_uuid}.mp3', cached_mp3),
        ])
        dl_headers = dict(headers)
        if auth_headers:
            for hk in ('Authorization', 'Cookie', 'Origin'):
                if hk in auth_headers:
                    dl_headers[hk] = auth_headers[hk]
        seen_urls = set()
        for cdn_url, target_file in download_candidates:
            if not cdn_url or cdn_url in seen_urls or 'forbidden' in cdn_url.lower() or 'sil-100.mp3' in cdn_url.lower():
                continue
            seen_urls.add(cdn_url)
            try:
                dl_req = urllib.request.Request(cdn_url, headers=dl_headers)
                with urllib.request.urlopen(dl_req, timeout=60) as dl_resp:
                    raw_bytes = dl_resp.read()
                if _is_valid_media_magic_bytes(raw_bytes):
                    target_file.write_bytes(raw_bytes)
                    active_cached = target_file
                    break
            except Exception as dl_err:
                code_val = int(getattr(dl_err, 'code', 0) or 0)
                if code_val:
                    last_http_status = code_val
                continue
    if active_cached is not None and active_cached.exists() and active_cached.stat().st_size > 16384:
        _save_sidecar_metadata(active_cached, lyrics_found, tags_found, title_found or song_uuid)
        auth_tag = f' [auth={auth_mode}]' if auth_headers else ''
        print(
            f'[EZ-SUNO-12] 🎵 Fetched Suno Song ({title_found or song_uuid}) [{active_cached.name}]{auth_tag} — Lyrics: {len(lyrics_found)} chars, Tags: {tags_found}'
        )
        return (active_cached, lyrics_found, tags_found, title_found or song_uuid)
    if suno_api_forbidden or last_http_status == 403:
        _LAST_SUNO_FETCH_STATE.update({
            'blocked': True,
            'reason': 'suno_cdn_403_forbidden',
            'http_status': 403,
            'song_uuid': song_uuid,
        })
        print(
            f'[EZ-SUNO-12] ⚠️ Suno CDN blocked direct audio download (HTTP 403 / api/forbidden) for "{title_found or song_uuid}" (auth={auth_mode}). '
            f'Lyrics & tags were fetched ({len(lyrics_found)} chars). Either select the downloaded MP3/WAV in local_audio_file/custom_audio_path, '
            f'or supply your Suno session Cookie/Bearer JWT via suno_api_key (or env SUNO_COOKIE / SUNO_JWT).'
        )
    elif last_http_status:
        _LAST_SUNO_FETCH_STATE.update({
            'blocked': True,
            'reason': f'suno_cdn_http_{last_http_status}',
            'http_status': last_http_status,
            'song_uuid': song_uuid,
        })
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


def _resolve_local_audio_path(local_audio_file: str, custom_audio_path: str = '') -> Path:
    cust = str(custom_audio_path or '').strip().strip('"').strip("'")
    if cust:
        cp = Path(cust)
        if cp.exists() and cp.is_file():
            return cp
    sel = str(local_audio_file or '').strip().strip('"').strip("'")
    if sel and not sel.lower().startswith('none') and not sel.startswith('('):
        direct_sel = Path(sel)
        if direct_sel.exists() and direct_sel.is_file():
            return direct_sel
        clean_sel = sel.replace('\\', '/').lstrip('/')
        rel_variants = [clean_sel]
        low_sel = clean_sel.lower()
        for pfx in ('@base/', '@input/', '@output/', '@models/', 'music/', 'audio/', 'suno_audio/', 'bgm/'):
            if low_sel.startswith(pfx):
                stripped = clean_sel[len(pfx):].lstrip('/')
                if stripped and stripped not in rel_variants:
                    rel_variants.append(stripped)
        base_fname = Path(clean_sel).name
        if base_fname and base_fname not in rel_variants:
            rel_variants.append(base_fname)

        import sys as _sys
        _fp_mod = _sys.modules.get('folder_paths') or globals().get('folder_paths')
        search_bases = []
        in_dir = None
        out_dir = None
        models_dir = None
        base_dir = None
        if _fp_mod is not None:
            try:
                in_dir = Path(_fp_mod.get_input_directory())
                search_bases.extend([
                    in_dir,
                    in_dir / 'music',
                    in_dir / 'audio',
                    in_dir / 'suno_audio',
                    in_dir / 'bgm',
                    in_dir / 'suno_cache',
                ])
            except Exception:
                in_dir = None
            try:
                out_dir = Path(_fp_mod.get_output_directory())
                search_bases.append(out_dir)
            except Exception:
                out_dir = None
            try:
                models_dir = Path(_fp_mod.models_dir)
                search_bases.extend([models_dir, models_dir / 'music'])
            except Exception:
                models_dir = None
            try:
                base_dir_str = getattr(_fp_mod, 'base_path', '')
                if base_dir_str:
                    base_dir = Path(base_dir_str)
                    search_bases.extend([base_dir, base_dir / 'music', base_dir / 'audio'])
            except Exception:
                base_dir = None

        seen_bases = set()
        dedup_bases = []
        for b in search_bases:
            if not b:
                continue
            bk = str(b)
            if bk not in seen_bases:
                seen_bases.add(bk)
                dedup_bases.append(b)

        for base in dedup_bases:
            if not base.exists():
                continue
            for rel_try in rel_variants:
                if not rel_try:
                    continue
                cand = base / rel_try
                if cand.exists() and cand.is_file():
                    return cand

        # Recursive nested-subfolder lookup (handles e.g. @BASE/Cyber - Electronica/EXTRAS/Track.wav)
        if base_fname:
            target_low = base_fname.lower()
            rglob_roots = [
                b for b in (
                    in_dir,
                    (base_dir / 'music') if base_dir else None,
                    (base_dir / 'audio') if base_dir else None,
                    (models_dir / 'music') if models_dir else None,
                    out_dir,
                )
                if b and b.exists()
            ]
            for root_b in rglob_roots:
                try:
                    for hit in root_b.rglob('*'):
                        if hit.is_file() and hit.name.lower() == target_low:
                            return hit
                except Exception:
                    continue
    return Path('')


def _resolve_local_audio_folder_path(local_audio_folder: str = '', custom_audio_path: str = '') -> Path:
    cust = str(custom_audio_path or '').strip().strip('"').strip("'")
    if cust:
        cp = Path(cust)
        if cp.exists() and cp.is_dir():
            return cp
    sel = str(local_audio_folder or '').strip().strip('"').strip("'")
    if not sel or sel.lower().startswith('none') or sel.startswith('('):
        return Path('')
    direct_p = Path(sel)
    if direct_p.exists() and direct_p.is_dir():
        return direct_p
    tag_m = re.search(r'\s+\[(input|output|models)\]$', sel, flags=re.IGNORECASE)
    tag_type = tag_m.group(1).lower() if tag_m else ''
    clean_sel = sel[:tag_m.start()].strip() if tag_m else sel
    clean_sel = re.sub(r'\s+\(\d+\s+files?\)$', '', clean_sel, flags=re.IGNORECASE).strip()
    roots = []
    try:
        in_dir = Path(folder_paths.get_input_directory())
    except Exception:
        in_dir = None
    try:
        out_dir = Path(folder_paths.get_output_directory())
    except Exception:
        out_dir = None
    try:
        mod_dir = Path(folder_paths.models_dir) / 'music'
    except Exception:
        mod_dir = None
    if tag_type == 'output':
        roots.extend([out_dir, in_dir, mod_dir])
    elif tag_type == 'models':
        roots.extend([mod_dir, in_dir, out_dir])
    else:
        roots.extend([in_dir, out_dir, mod_dir])
    for base in roots:
        if not base or not base.exists():
            continue
        cand = base if clean_sel in ('', '.') else (base / clean_sel)
        if cand.exists() and cand.is_dir():
            return cand
    return Path('')


def _list_audio_files_in_folder(folder_path: Path) -> list:
    if not folder_path or not folder_path.exists() or not folder_path.is_dir():
        return []
    clips = [
        p for p in folder_path.iterdir()
        if p.is_file() and p.suffix.lower() in _AUDIO_EXTS and p.stat().st_size >= 128
    ]
    return sorted(clips, key=lambda p: _natural_sort_key(p.name))


def _decode_audio_clip_to_stereo_int16(source_path: Path, target_sr: int = 48000) -> np.ndarray:
    if not source_path or not source_path.exists() or not source_path.is_file():
        return np.zeros((0, 2), dtype=np.int16)
    if source_path.suffix.lower() == '.wav':
        try:
            with wave.open(str(source_path), 'rb') as wf:
                n_ch = wf.getnchannels()
                sw = wf.getsampwidth()
                sr_in = wf.getframerate()
                n_frames = wf.getnframes()
                raw_bytes = wf.readframes(n_frames)
            if sw == 2 and n_frames > 0 and sr_in > 0:
                arr_f = np.frombuffer(raw_bytes, dtype=np.int16).astype(np.float32) / 32768.0
                if n_ch >= 2:
                    arr_f = arr_f.reshape(-1, n_ch)[:, :2]
                else:
                    arr_f = np.stack([arr_f, arr_f], axis=-1)
                if sr_in != int(target_sr):
                    t_in = torch.from_numpy(arr_f.T).unsqueeze(0)
                    new_len = max(1, int(round(arr_f.shape[0] * float(target_sr) / float(sr_in))))
                    t_out = F.interpolate(t_in, size=new_len, mode='linear', align_corners=False)
                    arr_f = t_out[0].T.numpy()
                return np.clip(arr_f * 32767.0, -32768.0, 32767.0).astype(np.int16)
        except Exception as _ez_diag_err:
            _ez_diag_warn('_decode_audio_clip_to_stereo_int16:1144', _ez_diag_err)
    temp_dir = Path(folder_paths.get_temp_directory())
    temp_dir.mkdir(parents=True, exist_ok=True)
    clip_sig = hashlib.md5(f'{source_path}|{source_path.stat().st_size}|{target_sr}'.encode('utf-8')).hexdigest()[:10]
    tmp_wav = temp_dir / f'ez_suno_clip_{clip_sig}.wav'
    ffmpeg_bin = _resolve_ffmpeg_binary()
    if ffmpeg_bin:
        try:
            subprocess.run(
                [ffmpeg_bin, '-y', '-i', str(source_path), '-vn', '-ac', '2', '-ar', str(int(target_sr)), '-c:a', 'pcm_s16le', str(tmp_wav)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
        except Exception as _ez_diag_err:
            _ez_diag_warn('_decode_audio_clip_to_stereo_int16:1159', _ez_diag_err)
    if not tmp_wav.exists() or tmp_wav.stat().st_size < 128:
        _decode_audio_with_pyav_fallback(source_path, tmp_wav, 0.0, 3600.0, target_sr=int(target_sr))
    out_arr = np.zeros((0, 2), dtype=np.int16)
    if tmp_wav.exists() and tmp_wav.stat().st_size >= 64:
        try:
            with wave.open(str(tmp_wav), 'rb') as wf:
                n_ch = wf.getnchannels()
                raw = wf.readframes(wf.getnframes())
            pcm = np.frombuffer(raw, dtype=np.int16)
            if n_ch >= 2:
                out_arr = pcm.reshape(-1, n_ch)[:, :2].copy()
            else:
                out_arr = np.stack([pcm, pcm], axis=-1)
        except Exception:
            out_arr = np.zeros((0, 2), dtype=np.int16)
        try:
            tmp_wav.unlink()
        except Exception:
            pass
    return out_arr


def _build_folder_audio_source(
    folder_path: Path,
    audio_folder_mode: str = SUNO_AUDIO_FOLDER_MODES[0],
    audio_folder_clip_index: int = 0,
    audio_folder_gap_sec: float = 0.35,
) -> tuple:
    clips = _list_audio_files_in_folder(folder_path)
    if not clips:
        return (Path(''), '', '', '', [])
    mode_low = str(audio_folder_mode or '').strip().lower()
    if 'single clip' in mode_low or 'by index' in mode_low:
        pick_idx = int(audio_folder_clip_index or 0) % len(clips)
        picked = clips[pick_idx]
        lyr, tags, title = _load_sidecar_or_embedded_lyrics(picked)
        return (picked, lyr, tags, title or picked.stem, [picked])
    ordered = list(clips)
    if 'shuffle' in mode_low or 'random' in mode_low:
        rng = random.Random(int(audio_folder_clip_index or 0))
        rng.shuffle(ordered)
    target_sr = 48000
    gap_val = max(0.0, min(10.0, float(audio_folder_gap_sec if audio_folder_gap_sec is not None else 0.35)))
    gap_samples = int(round(gap_val * target_sr))
    silence_pad = np.zeros((gap_samples, 2), dtype=np.int16) if gap_samples > 0 else None
    pcm_chunks = []
    lyric_parts = []
    tag_parts = []
    used_clips = []
    sig_items = []
    for clip_p in ordered:
        pcm = _decode_audio_clip_to_stereo_int16(clip_p, target_sr=target_sr)
        if pcm.shape[0] < 64:
            continue
        if pcm_chunks and silence_pad is not None:
            pcm_chunks.append(silence_pad)
        pcm_chunks.append(pcm)
        used_clips.append(clip_p)
        sig_items.append(f'{clip_p.name}:{clip_p.stat().st_size}')
        c_lyr, c_tags, _ = _load_sidecar_or_embedded_lyrics(clip_p)
        if c_lyr:
            lyric_parts.append(c_lyr.strip())
        if c_tags and c_tags not in tag_parts:
            tag_parts.append(c_tags)
    if not pcm_chunks:
        return (Path(''), '', '', '', [])
    merged_pcm = np.concatenate(pcm_chunks, axis=0)
    temp_dir = Path(folder_paths.get_temp_directory())
    temp_dir.mkdir(parents=True, exist_ok=True)
    folder_sig = hashlib.md5(f'{folder_path}|{mode_low}|{audio_folder_clip_index}|{gap_val:.2f}|{"|".join(sig_items)}'.encode('utf-8')).hexdigest()[:12]
    out_wav = temp_dir / f'ez_suno_folder_{folder_sig}.wav'
    with wave.open(str(out_wav), 'wb') as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(target_sr)
        wf.writeframes(merged_pcm.tobytes())
    merged_lyrics = '\n'.join(lyric_parts).strip()
    merged_tags = ', '.join(tag_parts).strip()
    folder_title = f'{folder_path.name} ({len(used_clips)} clips)'
    return (out_wav, merged_lyrics, merged_tags, folder_title, used_clips)


def _resolve_reference_video_path(choice_or_path: str) -> Path:
    raw = str(choice_or_path or '').strip().strip('"').strip("'")
    if not raw or raw.lower() == 'none' or raw.startswith('('):
        return Path('')
    direct_p = Path(raw)
    if direct_p.exists():
        return direct_p
    try:
        ann = folder_paths.get_annotated_filepath(raw)
        if ann and Path(ann).exists():
            return Path(ann)
    except Exception as _ez_diag_err:
        _ez_diag_warn('_resolve_reference_video_path:1254', _ez_diag_err)
    tag_m = re.search(r'\s+\[(input|output|temp)\]$', raw, flags=re.IGNORECASE)
    clean_rel = raw[:tag_m.start()].strip() if tag_m else raw
    tag_type = tag_m.group(1).lower() if tag_m else 'input'
    roots = []
    try:
        if tag_type == 'output':
            roots.append(Path(folder_paths.get_output_directory()))
        elif tag_type == 'temp':
            roots.append(Path(folder_paths.get_temp_directory()))
        roots.append(Path(folder_paths.get_input_directory()))
        roots.append(Path(folder_paths.get_output_directory()))
    except Exception as _ez_diag_err:
        _ez_diag_warn('_resolve_reference_video_path:1267', _ez_diag_err)
    for r in roots:
        if r and r.exists():
            cand = r / clean_rel
            if cand.exists():
                return cand
    return Path('')


def _compute_ref_video_dims(orig_w: int, orig_h: int, max_long_edge: int = 768) -> tuple:
    ow = max(16, int(orig_w or 512))
    oh = max(16, int(orig_h or 512))
    cap = max(256, min(1024, int(max_long_edge or 768)))
    scale = min(1.0, float(cap) / float(max(1, max(ow, oh))))
    out_w = max(64, int(round((float(ow) * scale) / 16.0) * 16))
    out_h = max(64, int(round((float(oh) * scale) / 16.0) * 16))
    return (out_w, out_h)


def _probe_video_duration_seconds(video_path: Path) -> float:
    if not video_path or not video_path.exists() or not video_path.is_file():
        return 0.0
    try:
        import av
        with av.open(str(video_path)) as container:
            v_stream = next((s for s in container.streams if s.type == 'video'), None)
            if v_stream is not None and v_stream.duration is not None and v_stream.time_base is not None:
                d_val = float(v_stream.duration * v_stream.time_base)
                if d_val > 0.05:
                    return d_val
            if getattr(container, 'duration', None):
                d_val = float(container.duration) / 1000000.0
                if d_val > 0.05:
                    return d_val
    except Exception:
        pass
    ffmpeg_bin = _resolve_ffmpeg_binary()
    if ffmpeg_bin:
        ffprobe_cand = str(Path(ffmpeg_bin).with_name('ffprobe.exe' if os.name == 'nt' else 'ffprobe'))
        if not os.path.isfile(ffprobe_cand):
            ffprobe_cand = shutil.which('ffprobe') or ''
        if ffprobe_cand:
            try:
                proc = subprocess.run(
                    [ffprobe_cand, '-v', 'error', '-show_entries', 'format=duration', '-of', 'default=noprint_wrappers=1:nokey=1', str(video_path)],
                    capture_output=True,
                    text=True,
                    check=False,
                    timeout=10,
                )
                out_s = str(proc.stdout or '').strip()
                if out_s:
                    d_val = float(out_s)
                    if math.isfinite(d_val) and d_val > 0.05:
                        return d_val
            except Exception as _ez_diag_err:
                _ez_diag_warn('_probe_video_duration_seconds:1323', _ez_diag_err)
    return 0.0


def _compute_longform_suno_ref_video_budget(total_dur_sec: float, n_items: int = 1) -> tuple:
    dur_s = max(1.0, float(total_dur_sec or 20.0))
    cnt = max(1, int(n_items or 1))
    if dur_s <= 100.0:
        total_cap = min(481, max(96, int(round(dur_s * 4.8)) + 1))
    elif dur_s <= 360.0:
        total_cap = min(1200, max(481, int(round(dur_s * 3.0)) + 1))
    else:
        total_cap = min(2400, max(1080, int(round(dur_s * 2.0)) + 1))
    per_clip_cap = max(16, min(total_cap, int(math.ceil(float(total_cap) / float(cnt)))))
    eff_edge = 512 if total_cap > 600 else 768
    return (int(total_cap), int(per_clip_cap), int(eff_edge))


def _decode_reference_video_file(video_path: Path, max_frames: int = 96, max_long_edge: int = 768, max_duration_sec: float = 3600.0) -> tuple:
    if not video_path or not video_path.exists() or not video_path.is_file():
        return (None, 0.0)
    cap_n = max(2, min(2400, int(max_frames or 96)))
    max_dur_lim = max(1.0, float(max_duration_sec or 3600.0))
    eff_edge = min(int(max_long_edge or 768), 512 if cap_n > 600 else 768)
    frames_np = []
    dur_s = 0.0
    try:
        import av
        from PIL import Image
        with av.open(str(video_path)) as container:
            v_stream = next((s for s in container.streams if s.type == 'video'), None)
            if v_stream is not None:
                v_stream.thread_type = 'AUTO'
                fps_est = float(getattr(v_stream, 'average_rate', None) or getattr(v_stream, 'base_rate', None) or 24.0)
                if v_stream.duration is not None and v_stream.time_base is not None:
                    dur_s = float(v_stream.duration * v_stream.time_base)
                elif getattr(container, 'duration', None):
                    dur_s = float(container.duration) / 1000000.0
                eff_span_s = min(dur_s, max_dur_lim) if dur_s > 0.05 else 0.0
                sample_step_s = (eff_span_s / float(max(1, cap_n - 1))) if eff_span_s > 0.5 else 0.0
                next_sample_t = 0.0
                kept_pil = []
                res_dims = None
                first_pts_s = None
                last_pts_s = None
                last_kept_pts_s = -1.0
                last_frame_ref = None
                online_stride = 1
                total_seen = 0
                for f_idx, frame in enumerate(container.decode(v_stream)):
                    f_time = float(frame.pts * v_stream.time_base) if (frame.pts is not None and v_stream.time_base is not None) else (float(f_idx) / max(1.0, fps_est))
                    if f_time > max_dur_lim + 0.05 and len(kept_pil) >= 2:
                        break
                    if first_pts_s is None:
                        first_pts_s = f_time
                    last_pts_s = f_time
                    total_seen += 1
                    take_now = False
                    if sample_step_s > 0.0:
                        if not kept_pil or (f_time + 1e-03 >= next_sample_t and len(kept_pil) < cap_n):
                            take_now = True
                            while next_sample_t <= f_time + 1e-03:
                                next_sample_t += sample_step_s
                    else:
                        if (f_idx % online_stride) == 0:
                            take_now = True
                    if take_now:
                        p_im = frame.to_image().convert('RGB')
                        if res_dims is None:
                            res_dims = _compute_ref_video_dims(p_im.width, p_im.height, max_long_edge=eff_edge)
                        if p_im.size != res_dims:
                            p_im = p_im.resize(res_dims, Image.Resampling.BILINEAR)
                        kept_pil.append(p_im)
                        last_kept_pts_s = f_time
                        last_frame_ref = None
                        if sample_step_s <= 0.0 and len(kept_pil) >= cap_n * 2:
                            kept_pil = kept_pil[::2]
                            online_stride *= 2
                    else:
                        last_frame_ref = frame
                if last_frame_ref is not None and last_pts_s is not None and (last_pts_s - last_kept_pts_s) > max(0.05, sample_step_s * 0.35):
                    try:
                        p_end = last_frame_ref.to_image().convert('RGB')
                        if res_dims is None:
                            res_dims = _compute_ref_video_dims(p_end.width, p_end.height, max_long_edge=eff_edge)
                        if p_end.size != res_dims:
                            p_end = p_end.resize(res_dims, Image.Resampling.BILINEAR)
                        if len(kept_pil) >= cap_n:
                            kept_pil[-1] = p_end
                        else:
                            kept_pil.append(p_end)
                    except Exception as _ez_diag_err:
                        _ez_diag_warn('_decode_reference_video_file:1415', _ez_diag_err)
                if kept_pil:
                    if dur_s <= 0.05:
                        if first_pts_s is not None and last_pts_s is not None and last_pts_s > first_pts_s:
                            dur_s = (last_pts_s - first_pts_s) + (1.0 / max(1.0, fps_est))
                        else:
                            dur_s = float(max(total_seen, len(kept_pil))) / max(1.0, fps_est)
                    else:
                        dur_s = min(dur_s, max_dur_lim)
                    if len(kept_pil) > cap_n:
                        idxs = np.linspace(0, len(kept_pil) - 1, num=cap_n).round().astype(int).tolist()
                        kept_pil = [kept_pil[i] for i in idxs]
                    frames_np = [np.asarray(im, dtype=np.float32) / 255.0 for im in kept_pil]
    except Exception:
        frames_np = []
    if not frames_np and video_path.suffix.lower() in ('.webp', '.gif'):
        try:
            from PIL import Image
            with Image.open(str(video_path)) as im:
                n_f = max(1, getattr(im, 'n_frames', 1))
                idxs = np.linspace(0, n_f - 1, num=min(n_f, cap_n)).round().astype(int).tolist()
                res_dims = None
                for idx in idxs:
                    im.seek(idx)
                    fr = im.convert('RGB')
                    if res_dims is None:
                        res_dims = _compute_ref_video_dims(fr.width, fr.height, max_long_edge=eff_edge)
                    if fr.size != res_dims:
                        fr = fr.resize(res_dims, Image.Resampling.BILINEAR)
                    frames_np.append(np.asarray(fr, dtype=np.float32) / 255.0)
                dur_s = max(dur_s, float(n_f) / 12.0)
        except Exception:
            frames_np = []
    if not frames_np:
        ffmpeg_bin = _resolve_ffmpeg_binary()
        if ffmpeg_bin:
            try:
                from PIL import Image
                probed_d = _probe_video_duration_seconds(video_path)
                span_d = min(probed_d, max_dur_lim) if probed_d > 0.5 else 0.0
                dyn_fps = max(0.25, min(6.0, float(cap_n) / max(1.0, span_d))) if span_d > 0.5 else 4.0
                tmp_dir = Path(folder_paths.get_temp_directory()) / f'ez_suno_rv_{hashlib.md5(str(video_path).encode("utf-8")).hexdigest()[:8]}'
                tmp_dir.mkdir(parents=True, exist_ok=True)
                for old_f in tmp_dir.glob('f_*.jpg'):
                    try:
                        old_f.unlink()
                    except Exception:
                        pass
                ff_cmd = [
                    ffmpeg_bin, '-y', '-i', str(video_path),
                    '-t', f'{max_dur_lim:.2f}',
                    '-vf', f'fps={dyn_fps:.4f},scale={eff_edge}:-2:force_original_aspect_ratio=decrease',
                    '-vframes', str(cap_n),
                    str(tmp_dir / 'f_%05d.jpg'),
                ]
                subprocess.run(
                    ff_cmd,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    check=False,
                    timeout=180,
                )
                jpgs = sorted(tmp_dir.glob('f_*.jpg'))
                res_dims = None
                for jp in jpgs:
                    with Image.open(str(jp)) as fr_im:
                        fr = fr_im.convert('RGB')
                        if res_dims is None:
                            res_dims = _compute_ref_video_dims(fr.width, fr.height, max_long_edge=eff_edge)
                        if fr.size != res_dims:
                            fr = fr.resize(res_dims, Image.Resampling.BILINEAR)
                        frames_np.append(np.asarray(fr, dtype=np.float32) / 255.0)
                    try:
                        jp.unlink()
                    except Exception:
                        pass
                if frames_np:
                    dur_s = span_d if span_d > 0.5 else max(dur_s, float(len(frames_np)) / max(0.25, dyn_fps))
            except Exception:
                frames_np = []
    if len(frames_np) < 2:
        if len(frames_np) == 1:
            frames_np.append(frames_np[0].copy())
        else:
            return (None, 0.0)
    tensor_v = torch.from_numpy(np.stack(frames_np, axis=0)).clamp(0.0, 1.0).contiguous()
    return (tensor_v, round(max(0.1, float(dur_s)), 2))


def _collect_and_stitch_reference_videos(
    ref_video_1: str = 'None',
    ref_video_2: str = 'None',
    ref_video_3: str = 'None',
    ref_video_4: str = 'None',
    ref_video_paths: str = '',
    opt_ref_video_1=None,
    opt_ref_video_2=None,
    opt_ref_video_3=None,
    opt_ref_video_4=None,
    combine_mode: str = SUNO_REF_VIDEO_COMBINE_MODES[0],
    target_duration_sec: float = 20.0,
    motion_strength: float = 0.65,
    existing_bus_video=None,
) -> dict:
    raw_items = []
    seen_paths = set()
    if isinstance(existing_bus_video, torch.Tensor) and existing_bus_video.ndim == 4 and int(existing_bus_video.shape[0]) >= 2:
        raw_items.append({'kind': 'tensor', 'label': 'bus_reference_video', 'tensor': existing_bus_video.detach().cpu().float()[:, :, :, :3]})
    for idx_t, opt_t in enumerate((opt_ref_video_1, opt_ref_video_2, opt_ref_video_3, opt_ref_video_4), start=1):
        if isinstance(opt_t, torch.Tensor) and opt_t.ndim == 4 and int(opt_t.shape[0]) >= 1 and float(opt_t.detach().abs().max().item()) > 1e-04:
            t_cpu = torch.clamp(opt_t.detach().cpu().float()[:, :, :, :3], 0.0, 1.0)
            if int(t_cpu.shape[0]) == 1:
                t_cpu = torch.cat([t_cpu, t_cpu], dim=0)
            raw_items.append({'kind': 'tensor', 'label': f'opt_ref_video_{idx_t}', 'tensor': t_cpu})
    candidate_entries = [ref_video_1, ref_video_2, ref_video_3, ref_video_4]
    if str(ref_video_paths or '').strip():
        for line in str(ref_video_paths).splitlines():
            clean_ln = line.strip().strip('"').strip("'")
            if clean_ln:
                candidate_entries.append(clean_ln)
    for entry in candidate_entries:
        resolved_p = _resolve_reference_video_path(entry)
        if not resolved_p or not str(resolved_p).strip():
            continue
        if resolved_p.is_dir():
            dir_vids = sorted(
                [p for p in resolved_p.iterdir() if p.is_file() and p.suffix.lower() in _VIDEO_EXTS],
                key=lambda p: _natural_sort_key(p.name),
            )
            for vp in dir_vids:
                vp_key = str(vp.resolve())
                if vp_key not in seen_paths:
                    seen_paths.add(vp_key)
                    raw_items.append({'kind': 'file', 'label': vp.name, 'path': vp})
        elif resolved_p.is_file():
            vp_key = str(resolved_p.resolve())
            if vp_key not in seen_paths:
                seen_paths.add(vp_key)
                raw_items.append({'kind': 'file', 'label': resolved_p.name, 'path': resolved_p})
    if not raw_items:
        return {'active': False, 'count': 0, 'stitched_video': None, 'per_video_tensors': [], 'sources': [], 'paths': [], 'clip_spans': [], 'combine_mode': str(combine_mode or SUNO_REF_VIDEO_COMBINE_MODES[0]), 'motion_strength': float(motion_strength or 0.65), 'total_frames': 0, 'total_duration_est_sec': 0.0, 'prompt_directive': ''}
    probed_total_dur = 0.0
    for item in raw_items:
        if item['kind'] == 'file':
            item['probed_dur'] = _probe_video_duration_seconds(item['path'])
            probed_total_dur += float(item['probed_dur'] or 0.0)
        else:
            item['probed_dur'] = float(item['tensor'].shape[0]) / 12.0
            probed_total_dur += item['probed_dur']
    eff_budget_dur = max(float(target_duration_sec or 20.0), probed_total_dur)
    n_items = len(raw_items)
    total_frame_cap, default_per_clip_budget, eff_long_edge = _compute_longform_suno_ref_video_budget(eff_budget_dur, n_items)
    decoded_clips = []
    source_labels = []
    file_paths = []
    total_dur_est = 0.0
    for item in raw_items:
        if probed_total_dur > 1.0 and float(item.get('probed_dur', 0.0)) > 0.5 and n_items > 1:
            clip_share = float(item['probed_dur']) / probed_total_dur
            clip_budget = max(16, min(total_frame_cap, int(round(float(total_frame_cap) * clip_share))))
        else:
            clip_budget = default_per_clip_budget
        if item['kind'] == 'tensor':
            v_t = item['tensor']
            if int(v_t.shape[0]) > clip_budget:
                idx_s = torch.linspace(0, int(v_t.shape[0]) - 1, steps=clip_budget).long()
                v_t = v_t.index_select(0, idx_s)
            dur_est = round(float(v_t.shape[0]) / 12.0, 2)
            decoded_clips.append((v_t, item['label'], '', dur_est))
            source_labels.append(item['label'])
            total_dur_est += dur_est
        else:
            v_t, dur_est = _decode_reference_video_file(item['path'], max_frames=clip_budget, max_long_edge=eff_long_edge, max_duration_sec=3600.0)
            if isinstance(v_t, torch.Tensor) and v_t.ndim == 4 and int(v_t.shape[0]) >= 2:
                decoded_clips.append((v_t, item['label'], str(item['path']), dur_est))
                source_labels.append(item['label'])
                file_paths.append(str(item['path']))
                total_dur_est += dur_est
    if not decoded_clips:
        return {'active': False, 'count': 0, 'stitched_video': None, 'per_video_tensors': [], 'sources': [], 'paths': [], 'clip_spans': [], 'combine_mode': str(combine_mode or SUNO_REF_VIDEO_COMBINE_MODES[0]), 'motion_strength': float(motion_strength or 0.65), 'total_frames': 0, 'total_duration_est_sec': 0.0, 'prompt_directive': ''}
    ref_h = int(decoded_clips[0][0].shape[1])
    ref_w = int(decoded_clips[0][0].shape[2])
    mode_low = str(combine_mode or '').strip().lower()
    aligned_tensors = []
    even_target_f = max(4, min(default_per_clip_budget, min(int(c[0].shape[0]) for c in decoded_clips))) if 'evenly' in mode_low else 0
    for v_t, _lbl, _fp, _dur in decoded_clips:
        cur_t = v_t
        if even_target_f > 0 and int(cur_t.shape[0]) != even_target_f:
            idx_e = torch.linspace(0, int(cur_t.shape[0]) - 1, steps=even_target_f).long()
            cur_t = cur_t.index_select(0, idx_e)
        if int(cur_t.shape[1]) != ref_h or int(cur_t.shape[2]) != ref_w:
            cur_t = F.interpolate(cur_t.permute(0, 3, 1, 2), size=(ref_h, ref_w), mode='bilinear', align_corners=False).permute(0, 2, 3, 1).contiguous()
        aligned_tensors.append(torch.clamp(cur_t, 0.0, 1.0))
    stitched = torch.cat(aligned_tensors, dim=0)
    if 'loop' in mode_low and target_duration_sec > total_dur_est + 0.5 and int(stitched.shape[0]) < total_frame_cap:
        repeats = max(1, min(12, int(math.ceil(float(target_duration_sec) / max(1.0, total_dur_est)))))
        if repeats > 1:
            stitched = stitched.repeat(repeats, 1, 1, 1)[:total_frame_cap]
    if int(stitched.shape[0]) > total_frame_cap:
        idx_cap = torch.linspace(0, int(stitched.shape[0]) - 1, steps=total_frame_cap).long()
        stitched = stitched.index_select(0, idx_cap)
    clip_spans = []
    cursor_f = 0
    for (v_al, (_, lbl, fp, dur_est)) in zip(aligned_tensors, decoded_clips):
        f_cnt = int(v_al.shape[0])
        clip_spans.append({
            'label': lbl,
            'path': fp,
            'start_frame': cursor_f,
            'end_frame': cursor_f + f_cnt,
            'frame_count': f_cnt,
            'duration_sec': dur_est,
        })
        cursor_f += f_cnt
    directive = (
        f"[SUNO MULTI-REFERENCE VIDEO GUIDE — {len(decoded_clips)} reference clip(s), {total_dur_est:.1f}s total: {', '.join(source_labels[:6])}] "
        f"Synchronize scene choreography, camera pacing, and transitions across the full {total_dur_est:.1f}s timeline of the {len(decoded_clips)} reference video clips ({str(combine_mode or SUNO_REF_VIDEO_COMBINE_MODES[0])})."
    )
    return {
        'active': True,
        'count': len(decoded_clips),
        'stitched_video': stitched.contiguous(),
        'per_video_tensors': aligned_tensors,
        'sources': source_labels,
        'paths': file_paths,
        'clip_spans': clip_spans,
        'combine_mode': str(combine_mode or SUNO_REF_VIDEO_COMBINE_MODES[0]),
        'motion_strength': float(motion_strength if motion_strength is not None else 0.65),
        'total_frames': int(stitched.shape[0]),
        'total_duration_est_sec': round(float(total_dur_est), 2),
        'prompt_directive': directive,
    }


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
            except Exception as _ez_diag_err:
                _ez_diag_warn('_decode_audio_with_pyav_fallback:1715', _ez_diag_err)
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


def _decode_wav_with_stdlib_fallback(
    source_path: Path,
    out_wav: Path,
    offset_sec: float,
    req_dur_sec: float,
    target_sr: int = 48000,
) -> bool:
    if not source_path or not source_path.exists() or source_path.suffix.lower() != '.wav':
        return False
    try:
        pcm = _decode_audio_clip_to_stereo_int16(source_path, target_sr=int(target_sr))
        if pcm.shape[0] < 64:
            return False
        start_idx = max(0, int(round(max(0.0, float(offset_sec or 0.0)) * int(target_sr))))
        max_len = max(256, int(round(max(0.5, float(req_dur_sec or 20.0)) * int(target_sr))))
        sliced = pcm[start_idx:start_idx + max_len]
        if sliced.shape[0] < 64:
            return False
        out_wav.parent.mkdir(parents=True, exist_ok=True)
        with wave.open(str(out_wav), 'wb') as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(int(target_sr))
            wf.writeframes(sliced.tobytes())
        return out_wav.exists() and out_wav.stat().st_size > 128
    except Exception:
        return False


_ACESTEP_CKPT_REGEX = re.compile(r'(?i)(?:ace[_\s-]*step|acestep)')
_ACESTEP_LORA_PRIORITY_REGEX = re.compile(r'(?i)(?:^aud[_-]|ace[_\s-]*step|acestep|vocal|voice|music|sing|song|choir|synth|audio)')
_ACESTEP_COMPANION_ONLY_TOKENS = (
    'qwen_0.6b_ace15',
    'qwen_1.7b_ace15',
    'qwen_4b_ace15',
    'ace_1.5_vae',
    'ace15_vae',
)

ACESTEP_AUTODOWNLOAD_CHOICES = [
    'Auto-Download: ace_step_1.5_turbo_aio.safetensors (Official Comfy-Org HF)',
    'Auto-Download: ACE-Step 1.5 Split Turbo Pack (HF)',
    'Auto-Download: ace_step_v1_3.5b.safetensors (Compact v1 HF)',
]

_ACESTEP15_ROOT_MAP = {
    'c': 'C', 'c#': 'C#', 'db': 'Db', 'd': 'D', 'd#': 'D#', 'eb': 'Eb',
    'e': 'E', 'f': 'F', 'f#': 'F#', 'gb': 'Gb', 'g': 'G', 'g#': 'G#',
    'ab': 'Ab', 'a': 'A', 'a#': 'A#', 'bb': 'Bb', 'b': 'B',
}


def _is_acestep_companion_only_file(name_str: str) -> bool:
    low = os.path.basename(str(name_str or '').replace('\\', '/')).lower()
    return any(tok in low for tok in _ACESTEP_COMPANION_ONLY_TOKENS)


def discover_local_acestep_checkpoints(include_autodownload: bool = True) -> list:
    found = []
    seen = set()
    for folder_key in ('checkpoints', 'diffusion_models', 'unet', 'audio', 'acestep'):
        try:
            cand_list = folder_paths.get_filename_list(folder_key)
        except Exception:
            cand_list = []
        for rel_name in cand_list or []:
            s_name = str(rel_name or '').strip()
            if (
                s_name
                and _ACESTEP_CKPT_REGEX.search(s_name)
                and not _is_acestep_companion_only_file(s_name)
                and s_name.lower().endswith(('.safetensors', '.ckpt', '.pt'))
            ):
                norm_k = s_name.replace('\\', '/').lower()
                if norm_k not in seen:
                    seen.add(norm_k)
                    found.append(s_name)
    try:
        m_root = Path(getattr(folder_paths, 'models_dir', '') or '')
        if m_root.exists() and m_root.is_dir():
            for sub_n in ('checkpoints', 'diffusion_models', 'unet', 'audio', 'acestep'):
                sub_p = m_root / sub_n
                if sub_p.exists() and sub_p.is_dir():
                    for fp in sorted(sub_p.rglob('*.safetensors')):
                        if _ACESTEP_CKPT_REGEX.search(fp.name) and not _is_acestep_companion_only_file(fp.name):
                            rel_str = str(fp.relative_to(sub_p))
                            norm_k = rel_str.replace('\\', '/').lower()
                            if norm_k not in seen:
                                seen.add(norm_k)
                                found.append(rel_str)
    except Exception as _ez_diag_err:
        _ez_diag_warn('discover_local_acestep_checkpoints:1823', _ez_diag_err)
    base_list = ['Auto (Detect Local ACE-Step 1.5 / v1 Checkpoint)'] + found
    if include_autodownload:
        for opt in ACESTEP_AUTODOWNLOAD_CHOICES:
            if opt not in base_list:
                base_list.append(opt)
    return base_list


def discover_local_acestep_loras() -> list:
    priority_loras = []
    other_loras = []
    seen = set()
    raw_candidates = []
    try:
        raw_candidates.extend(folder_paths.get_filename_list('loras') or [])
    except Exception as _ez_diag_err:
        _ez_diag_warn('discover_local_acestep_loras:1840', _ez_diag_err)
    try:
        m_root = Path(getattr(folder_paths, 'models_dir', '') or '')
        lora_dir = m_root / 'loras'
        if lora_dir.exists() and lora_dir.is_dir():
            for fp in sorted(lora_dir.rglob('*.safetensors')):
                raw_candidates.append(str(fp.relative_to(lora_dir)))
    except Exception as _ez_diag_err:
        _ez_diag_warn('discover_local_acestep_loras:1848', _ez_diag_err)
    for item in raw_candidates:
        s_name = str(item or '').strip()
        if not s_name or not s_name.lower().endswith(('.safetensors', '.ckpt', '.pt')):
            continue
        norm_k = s_name.replace('\\', '/').lower()
        if norm_k in seen:
            continue
        seen.add(norm_k)
        if _ACESTEP_LORA_PRIORITY_REGEX.search(s_name):
            priority_loras.append(s_name)
        else:
            other_loras.append(s_name)
    return ['None (No ACE-Step LoRA)'] + sorted(priority_loras, key=_natural_sort_key) + sorted(other_loras, key=_natural_sort_key)


def _find_model_file_in_folders(rel_or_name: str, folder_keys: tuple) -> tuple:
    clean = str(rel_or_name or '').strip()
    if not clean:
        return ('', '')
    base_only = Path(clean.replace('\\', '/')).name.lower()
    for fk in folder_keys:
        try:
            fp = folder_paths.get_full_path(fk, clean)
            if fp and os.path.exists(fp):
                return (fk, clean)
        except Exception as _ez_diag_err:
            _ez_diag_warn('_find_model_file_in_folders:1875', _ez_diag_err)
        try:
            for item in (folder_paths.get_filename_list(fk) or []):
                s_item = str(item or '').strip()
                if s_item.lower() == clean.lower() or Path(s_item.replace('\\', '/')).name.lower() == base_only:
                    return (fk, s_item)
        except Exception as _ez_diag_err:
            _ez_diag_warn('_find_model_file_in_folders:1882', _ez_diag_err)
    try:
        m_root = Path(getattr(folder_paths, 'models_dir', '') or '')
        if m_root.exists() and m_root.is_dir():
            for fk in folder_keys:
                sub_p = m_root / fk
                if sub_p.exists() and sub_p.is_dir():
                    direct = sub_p / clean
                    if direct.exists() and direct.is_file():
                        return (fk, clean)
                    for fp in sub_p.rglob('*'):
                        if fp.is_file() and fp.name.lower() == base_only:
                            return (fk, str(fp.relative_to(sub_p)))
    except Exception as _ez_diag_err:
        _ez_diag_warn('_find_model_file_in_folders:1896', _ez_diag_err)
    return ('', '')


def _resolve_local_acestep_checkpoint_name(checkpoint_hint: str = '') -> str:
    choices = discover_local_acestep_checkpoints(include_autodownload=False)
    real_ckpts = [c for c in choices if not c.startswith('Auto (') and not c.startswith('Auto-Download:')]
    if not real_ckpts:
        return ''
    hint = str(checkpoint_hint or '').strip()
    if hint and not hint.startswith('Auto (') and not hint.startswith('Auto-Download:'):
        for c in real_ckpts:
            if c.lower() == hint.lower() or Path(c.replace('\\', '/')).name.lower() == Path(hint.replace('\\', '/')).name.lower():
                return c
    preferred = sorted(
        real_ckpts,
        key=lambda x: (
            0 if ('1.5' in x.lower() or '1_5' in x.lower() or 'v15' in x.lower()) else 1,
            0 if 'aio' in x.lower() else 1,
            0 if 'turbo' in x.lower() else 1,
            0 if ('bf16' in x.lower() or 'fp16' in x.lower()) else 1,
            len(x),
        ),
    )
    return preferred[0]


def _resolve_local_acestep_checkpoint_spec(checkpoint_hint: str = '', allow_auto_download: bool = False) -> dict:
    hint = str(checkpoint_hint or '').strip()
    if hint.startswith('Auto-Download:') and allow_auto_download:
        try:
            from .engine_ez_10_cinematrix_civitai_controller import download_acestep_official_bundle
            dl_res = download_acestep_official_bundle(hint)
            dl_primary = str((dl_res or {}).get('primary_filename') or '').strip()
            if dl_primary:
                hint = dl_primary
        except Exception as dl_exc:
            print(f'[EZ-SUNO-12] ℹ️ ACE-Step auto-download notice: {dl_exc}')
    ckpt_name = _resolve_local_acestep_checkpoint_name(hint)
    if not ckpt_name:
        return {}
    low = ckpt_name.replace('\\', '/').lower()
    ckpt_folder, resolved_rel = _find_model_file_in_folders(
        ckpt_name,
        ('checkpoints', 'diffusion_models', 'unet', 'audio', 'acestep'),
    )
    if resolved_rel:
        ckpt_name = resolved_rel
        low = ckpt_name.replace('\\', '/').lower()
    is_split_15 = (
        ckpt_folder in ('diffusion_models', 'unet')
        or (low.startswith('acestep_v1.5') and 'aio' not in low and ckpt_folder != 'checkpoints')
    )
    ace_version = '1.5' if (is_split_15 or '1.5' in low or '1_5' in low or 'v15' in low or 'ace15' in low) else '1.0'
    is_turbo = ('turbo' in low) if ace_version == '1.5' else False
    clip_1_name = ''
    clip_2_name = ''
    vae_name = ''
    if is_split_15:
        wants_xl = 'xl' in low
        pref_c2 = 'qwen_4b_ace15.safetensors' if wants_xl else 'qwen_1.7b_ace15.safetensors'
        alt_c2 = 'qwen_1.7b_ace15.safetensors' if wants_xl else 'qwen_4b_ace15.safetensors'
        _, clip_1_name = _find_model_file_in_folders('qwen_0.6b_ace15.safetensors', ('text_encoders', 'clip'))
        _, clip_2_name = _find_model_file_in_folders(pref_c2, ('text_encoders', 'clip'))
        if not clip_2_name:
            _, clip_2_name = _find_model_file_in_folders(alt_c2, ('text_encoders', 'clip'))
        _, vae_name = _find_model_file_in_folders('ace_1.5_vae.safetensors', ('vae',))
        if (not clip_1_name or not clip_2_name or not vae_name) and allow_auto_download:
            try:
                from .engine_ez_10_cinematrix_civitai_controller import download_acestep_official_bundle
                download_acestep_official_bundle('ACE-Step 1.5 Split XL Companions' if wants_xl else 'Auto-Download: ACE-Step 1.5 Split Turbo Pack (HF)')
                _, clip_1_name = _find_model_file_in_folders('qwen_0.6b_ace15.safetensors', ('text_encoders', 'clip'))
                _, clip_2_name = _find_model_file_in_folders(pref_c2, ('text_encoders', 'clip'))
                if not clip_2_name:
                    _, clip_2_name = _find_model_file_in_folders(alt_c2, ('text_encoders', 'clip'))
                _, vae_name = _find_model_file_in_folders('ace_1.5_vae.safetensors', ('vae',))
            except Exception as _ez_diag_err:
                _ez_diag_warn('_resolve_local_acestep_checkpoint_spec:1973', _ez_diag_err)
        clip_1_name = clip_1_name or 'qwen_0.6b_ace15.safetensors'
        clip_2_name = clip_2_name or pref_c2
        vae_name = vae_name or 'ace_1.5_vae.safetensors'
    return {
        'ckpt_name': ckpt_name,
        'loader_kind': 'split_15' if is_split_15 else 'aio',
        'ace_version': ace_version,
        'is_turbo': bool(is_turbo),
        'clip_1': clip_1_name,
        'clip_2': clip_2_name,
        'vae_name': vae_name,
    }


def _unwrap_comfy_node_output(raw_out) -> tuple:
    for attr_n in ('args', 'result'):
        val = getattr(raw_out, attr_n, None)
        if isinstance(val, (tuple, list)):
            return tuple(val)
    if isinstance(raw_out, tuple):
        return raw_out
    if isinstance(raw_out, list):
        return tuple(raw_out)
    return (raw_out,)


def _invoke_comfy_node(node_cls, method_names: tuple, *args) -> tuple:
    inst = node_cls()
    for m_name in method_names:
        fn = getattr(inst, m_name, None)
        if callable(fn):
            return _unwrap_comfy_node_output(fn(*args))
    exec_fn = getattr(node_cls, 'execute', None) or getattr(inst, 'execute', None)
    if callable(exec_fn):
        return _unwrap_comfy_node_output(exec_fn(*args))
    fn_attr = str(getattr(node_cls, 'FUNCTION', '') or '').strip()
    if fn_attr and hasattr(inst, fn_attr):
        return _unwrap_comfy_node_output(getattr(inst, fn_attr)(*args))
    raise AttributeError(f'ComfyUI node {node_cls} has none of {method_names} or execute()')


def _infer_acestep15_musical_params(
    clean_tags: str,
    clean_lyrics: str,
    target_duration_sec: float,
    instrumental_only: bool = False,
) -> dict:
    tags_str = str(clean_tags or '')
    tags_low = tags_str.lower()
    lyr_str = str(clean_lyrics or '')
    bpm_m = re.search(r'\b(\d{2,3})\s*bpm\b', tags_str, re.IGNORECASE)
    bpm_val = int(bpm_m.group(1)) if bpm_m else 120
    bpm_val = max(40, min(240, bpm_val))
    ts_m = re.search(r'\b([2346])\s*/\s*(?:4|8)\b', tags_str)
    timesig = ts_m.group(1) if ts_m else ('3' if 'waltz' in tags_low else '4')
    keyscale = ''
    ks_m = re.search(
        r'\b([A-Ga-g](?:#|b)?)\s*(major|minor|maj|min|m)\b',
        tags_str,
    )
    if ks_m:
        raw_root = ks_m.group(1).lower()
        raw_qual = ks_m.group(2)
        norm_root = _ACESTEP15_ROOT_MAP.get(raw_root, 'C')
        is_min = (raw_qual == 'm') or (raw_qual.lower() in ('minor', 'min'))
        keyscale = f"{norm_root} {'minor' if is_min else 'major'}"
    if not keyscale:
        if any(k in tags_low for k in ('dark', 'minor', 'cyberpunk', 'melanchol', 'sad', 'noir', 'epic', 'thriller', 'phonk', 'trap')):
            keyscale = 'A minor'
        else:
            keyscale = 'C major'
    combined_txt = f'{tags_low}\n{lyr_str.lower()}'
    if bool(instrumental_only) or lyr_str.strip().lower() == '[instrumental]':
        lang = 'en'
    elif any(ch in lyr_str.lower() for ch in ('å', 'ä', 'ö')) or 'swedish' in combined_txt or 'svenska' in combined_txt:
        lang = 'sv'
    elif re.search(r'[\u3040-\u30ff]', lyr_str) or 'japanese' in combined_txt:
        lang = 'ja'
    elif re.search(r'[\uac00-\ud7af]', lyr_str) or 'korean' in combined_txt or 'k-pop' in tags_low:
        lang = 'ko'
    elif re.search(r'[\u4e00-\u9fff]', lyr_str) or 'chinese' in combined_txt or 'mandarin' in combined_txt:
        lang = 'zh'
    elif 'spanish' in combined_txt:
        lang = 'es'
    elif 'french' in combined_txt:
        lang = 'fr'
    elif 'german' in combined_txt:
        lang = 'de'
    else:
        lang = 'en'
    return {
        'bpm': int(bpm_val),
        'timesignature': str(timesig),
        'keyscale': str(keyscale),
        'language': str(lang),
        'duration': round(max(4.0, min(240.0, float(target_duration_sec or 20.0))), 2),
    }


def generate_or_outpaint_with_local_acestep(
    song_style_tags: str,
    lyrics_or_prompt: str,
    target_duration_sec: float,
    instrumental_only: bool = False,
    seed: int = 0,
    source_wav_for_outpaint: Path = None,
    acestep_checkpoint_hint: str = '',
    acestep_lora_name: str = 'None (No ACE-Step LoRA)',
    acestep_lora_strength: float = 0.85,
    allow_auto_download: bool = True,
) -> tuple:
    spec = _resolve_local_acestep_checkpoint_spec(
        checkpoint_hint=acestep_checkpoint_hint,
        allow_auto_download=bool(allow_auto_download),
    )
    ckpt_name = str(spec.get('ckpt_name') or '').strip()
    if not ckpt_name:
        return (Path(''), '', '', '')
    req_dur = max(4.0, min(240.0, float(target_duration_sec or 20.0)))
    clean_tags = _decode_unicode_escapes(song_style_tags).strip() or 'cinematic modern soundtrack, rich stereo production, 120 bpm'
    raw_clean_lyr = _clean_suno_lyrics_str(lyrics_or_prompt)
    is_inst = bool(instrumental_only) or (not raw_clean_lyr) or (raw_clean_lyr.strip().lower() == '[instrumental]')
    clean_lyrics = '[instrumental]' if is_inst else raw_clean_lyr
    lora_str_raw = str(acestep_lora_name or '').strip()
    use_lora = bool(lora_str_raw and not lora_str_raw.lower().startswith('none') and abs(float(acestep_lora_strength or 0.0)) > 1e-4)
    eff_lora_strength = round(max(-2.0, min(2.0, float(acestep_lora_strength if acestep_lora_strength is not None else 0.85))), 3)
    resolved_lora_name = ''
    if use_lora:
        _, found_lora = _find_model_file_in_folders(lora_str_raw, ('loras',))
        resolved_lora_name = found_lora or lora_str_raw
    eff_seed = int(seed if seed and int(seed) > 0 else (int(hashlib.md5(f'{clean_tags}|{clean_lyrics}|{req_dur:.1f}'.encode('utf-8')).hexdigest()[:12], 16) % 2147483647))
    temp_dir = Path(folder_paths.get_temp_directory())
    temp_dir.mkdir(parents=True, exist_ok=True)
    is_outpaint = bool(source_wav_for_outpaint is not None and source_wav_for_outpaint.exists())
    outpaint_sig = f'{source_wav_for_outpaint}:{source_wav_for_outpaint.stat().st_size}' if is_outpaint else 'gen'
    lora_sig = f'{resolved_lora_name}:{eff_lora_strength:.2f}' if resolved_lora_name else 'nolora'
    cache_hash = hashlib.md5(
        f"acestep|{spec.get('ace_version')}|{spec.get('loader_kind')}|{ckpt_name}|{lora_sig}|{clean_tags}|{clean_lyrics}|{req_dur:.1f}|{eff_seed}|{outpaint_sig}".encode('utf-8')
    ).hexdigest()[:12]
    out_wav = temp_dir / f'ez_acestep15_{cache_hash}.wav'
    ver_lbl = '1.5' if spec.get('ace_version') == '1.5' else 'v1'
    title_lbl = f"ACE-Step_{ver_lbl}_{'Outpaint' if is_outpaint else 'Studio'}_{cache_hash[:6]}"
    if out_wav.exists() and out_wav.stat().st_size > 4096:
        return (out_wav, clean_lyrics, clean_tags, title_lbl)
    try:
        import comfy.model_management
        import nodes as comfy_nodes
        from comfy_extras import nodes_ace
        if spec.get('loader_kind') == 'split_15':
            unet_cls = getattr(comfy_nodes, 'UNETLoader', None)
            dclip_cls = getattr(comfy_nodes, 'DualCLIPLoader', None)
            vae_cls = getattr(comfy_nodes, 'VAELoader', None)
            if unet_cls is None or dclip_cls is None or vae_cls is None:
                return (Path(''), '', '', '')
            ace_model = _invoke_comfy_node(unet_cls, ('load_unet',), ckpt_name, 'default')[0]
            ace_clip = _invoke_comfy_node(dclip_cls, ('load_clip',), spec['clip_1'], spec['clip_2'], 'ace')[0]
            ace_vae = _invoke_comfy_node(vae_cls, ('load_vae',), spec['vae_name'])[0]
        else:
            ckpt_cls = getattr(comfy_nodes, 'CheckpointLoaderSimple', None)
            if ckpt_cls is None:
                return (Path(''), '', '', '')
            ace_model, ace_clip, ace_vae = _invoke_comfy_node(ckpt_cls, ('load_checkpoint',), ckpt_name)[:3]
        if resolved_lora_name:
            lora_applied = False
            lora_cls = getattr(comfy_nodes, 'LoraLoader', None)
            if lora_cls is not None:
                try:
                    ace_model, ace_clip = _invoke_comfy_node(
                        lora_cls,
                        ('load_lora',),
                        ace_model,
                        ace_clip,
                        resolved_lora_name,
                        eff_lora_strength,
                        eff_lora_strength,
                    )[:2]
                    lora_applied = True
                except Exception:
                    lora_applied = False
            if not lora_applied:
                lora_model_only_cls = getattr(comfy_nodes, 'LoraLoaderModelOnly', None)
                if lora_model_only_cls is not None:
                    try:
                        ace_model = _invoke_comfy_node(
                            lora_model_only_cls,
                            ('load_lora_model_only',),
                            ace_model,
                            resolved_lora_name,
                            eff_lora_strength,
                        )[0]
                        lora_applied = True
                    except Exception as lora_exc:
                        print(f'[EZ-SUNO-12] ℹ️ ACE-Step LoRA "{resolved_lora_name}" skipped ({lora_exc}).')
        text_enc_15_cls = getattr(nodes_ace, 'TextEncodeAceStepAudio15', None)
        empty_lat_15_cls = getattr(nodes_ace, 'EmptyAceStep15LatentAudio', None)
        use_v15_nodes = (
            spec.get('ace_version') == '1.5'
            and text_enc_15_cls is not None
            and empty_lat_15_cls is not None
        )
        if use_v15_nodes:
            target_sr = 48000
            aura_cls = getattr(comfy_nodes, 'ModelSamplingAuraFlow', None)
            if aura_cls is None:
                try:
                    from comfy_extras import nodes_model_advanced
                    aura_cls = getattr(nodes_model_advanced, 'ModelSamplingAuraFlow', None)
                except Exception:
                    aura_cls = None
            if aura_cls is not None:
                try:
                    ace_model = _invoke_comfy_node(aura_cls, ('patch_aura',), ace_model, 3.0)[0]
                except Exception:
                    pass
            m_params = _infer_acestep15_musical_params(
                clean_tags=clean_tags,
                clean_lyrics=clean_lyrics,
                target_duration_sec=req_dur,
                instrumental_only=is_inst,
            )
            lyrics_for_15 = '' if is_inst else clean_lyrics
            gen_audio_codes = not is_outpaint
            pos_cond = _invoke_comfy_node(
                text_enc_15_cls,
                ('encode',),
                ace_clip,
                clean_tags,
                lyrics_for_15,
                eff_seed,
                int(m_params['bpm']),
                float(m_params['duration']),
                str(m_params['timesignature']),
                str(m_params['language']),
                str(m_params['keyscale']),
                bool(gen_audio_codes),
                2.0,
                0.85,
                0.9,
                0,
                0.0,
            )[0]
            zero_out_cls = getattr(comfy_nodes, 'ConditioningZeroOut', None)
            if zero_out_cls is not None:
                neg_cond = _invoke_comfy_node(zero_out_cls, ('zero_out',), pos_cond)[0]
            else:
                neg_cond = _invoke_comfy_node(
                    text_enc_15_cls,
                    ('encode',),
                    ace_clip,
                    'low quality, distorted, clipping, harsh static',
                    '',
                    eff_seed,
                    int(m_params['bpm']),
                    float(m_params['duration']),
                    str(m_params['timesignature']),
                    str(m_params['language']),
                    str(m_params['keyscale']),
                    False,
                    2.0,
                    0.85,
                    0.9,
                    0,
                    0.0,
                )[0]
            target_latent = dict(_invoke_comfy_node(empty_lat_15_cls, ('generate',), float(req_dur), 1)[0])
            sample_steps = 8 if bool(spec.get('is_turbo')) else 32
            sample_cfg = 1.0 if bool(spec.get('is_turbo')) else 3.5
        else:
            target_sr = 44100
            text_enc_cls = getattr(nodes_ace, 'TextEncodeAceStepAudio', None)
            empty_lat_cls = getattr(nodes_ace, 'EmptyAceStepLatentAudio', None)
            if text_enc_cls is None or empty_lat_cls is None:
                return (Path(''), '', '', '')
            pos_cond = _invoke_comfy_node(text_enc_cls, ('encode',), ace_clip, clean_tags, clean_lyrics, 1.0)[0]
            neg_cond = _invoke_comfy_node(
                text_enc_cls,
                ('encode',),
                ace_clip,
                'low quality, distorted, clipping, robotic noise, harsh static',
                '',
                1.0,
            )[0]
            target_latent = dict(_invoke_comfy_node(empty_lat_cls, ('generate',), float(req_dur), 1)[0])
            sample_steps = 28
            sample_cfg = 4.0
        vae_enc_cls = getattr(comfy_nodes, 'VAEEncodeAudio', None) or getattr(nodes_ace, 'VAEEncodeAudio', None)
        if is_outpaint and vae_enc_cls is not None:
            try:
                pcm_src = _decode_audio_clip_to_stereo_int16(source_wav_for_outpaint, target_sr=target_sr)
                if pcm_src.shape[0] > 2048:
                    wf_src = torch.from_numpy((pcm_src.astype(np.float32) / 32768.0).T).unsqueeze(0).contiguous()
                    src_lat_dict = _invoke_comfy_node(
                        vae_enc_cls,
                        ('encode',),
                        ace_vae,
                        {'waveform': wf_src, 'sample_rate': int(target_sr)},
                    )[0]
                    src_lat = src_lat_dict['samples'] if isinstance(src_lat_dict, dict) else None
                    tgt_s = target_latent.get('samples')
                    if isinstance(src_lat, torch.Tensor) and isinstance(tgt_s, torch.Tensor) and src_lat.ndim == tgt_s.ndim and src_lat.shape[-1] < tgt_s.shape[-1]:
                        keep_t = int(src_lat.shape[-1])
                        fade_t = min(max(2, keep_t // 10), max(2, int(tgt_s.shape[-1]) - keep_t))
                        merged = tgt_s.clone()
                        merged[..., :keep_t] = src_lat.to(device=merged.device, dtype=merged.dtype)
                        mask = torch.ones_like(merged[:, :1, ...])
                        mask[..., :max(0, keep_t - fade_t)] = 0.0
                        if fade_t > 1 and keep_t >= fade_t:
                            ramp = torch.linspace(0.0, 1.0, fade_t, device=mask.device, dtype=mask.dtype)
                            mask[..., keep_t - fade_t:keep_t] = ramp
                        target_latent['samples'] = merged
                        target_latent['noise_mask'] = mask
            except Exception as _ez_diag_err:
                _ez_diag_warn('generate_or_outpaint_with_local_acestep:2286', _ez_diag_err)
        ksampler_cls = getattr(comfy_nodes, 'KSampler', None)
        if ksampler_cls is None:
            return (Path(''), '', '', '')
        sampled_lat = _invoke_comfy_node(
            ksampler_cls,
            ('sample',),
            ace_model,
            eff_seed,
            int(sample_steps),
            float(sample_cfg),
            'euler',
            'simple',
            pos_cond,
            neg_cond,
            target_latent,
            1.0,
        )[0]
        vae_dec_cls = getattr(comfy_nodes, 'VAEDecodeAudio', None) or getattr(nodes_ace, 'VAEDecodeAudio', None)
        if vae_dec_cls is None:
            return (Path(''), '', '', '')
        audio_out = _invoke_comfy_node(vae_dec_cls, ('decode',), ace_vae, sampled_lat)[0]
        wf_out = audio_out.get('waveform') if isinstance(audio_out, dict) else None
        sr_out = int((audio_out.get('sample_rate') if isinstance(audio_out, dict) else target_sr) or target_sr)
        if not isinstance(wf_out, torch.Tensor) or wf_out.numel() < 256:
            return (Path(''), '', '', '')
        arr = wf_out[0].detach().cpu().float().numpy()
        if arr.ndim == 1:
            arr = np.stack([arr, arr], axis=0)
        elif arr.shape[0] == 1:
            arr = np.concatenate([arr, arr], axis=0)
        else:
            arr = arr[:2]
        peak = float(np.max(np.abs(arr)) + 1e-8)
        if peak > 0.92:
            arr = arr * (0.90 / peak)
        pcm16 = np.clip(arr.T * 32767.0, -32768.0, 32767.0).astype(np.int16)
        with wave.open(str(out_wav), 'wb') as wf_file:
            wf_file.setnchannels(2)
            wf_file.setsampwidth(2)
            wf_file.setframerate(sr_out)
            wf_file.writeframes(pcm16.tobytes())
        del ace_model, ace_clip, ace_vae
        comfy.model_management.soft_empty_cache()
        if out_wav.exists() and out_wav.stat().st_size > 2048:
            mode_tag = f"ACE-Step {ver_lbl} {'Split' if spec.get('loader_kind') == 'split_15' else 'AIO'} ({sample_steps} steps @ CFG {sample_cfg:.1f})"
            print(f'[EZ-SUNO-12] 🎹 {mode_tag} genererade lokalt ljudspår ({req_dur:.1f}s @ {sr_out}Hz) via "{ckpt_name}" -> {out_wav.name}')
            return (out_wav, clean_lyrics, clean_tags, title_lbl)
    except Exception as ace_exc:
        print(f'[EZ-SUNO-12] ℹ️ ACE-Step lokal exekvering kunde inte slutföras ({ace_exc}).')
    return (Path(''), '', '', '')


def extend_audio_seamless_beat_phase_outpaint(
    arr_2n: np.ndarray,
    target_samples: int,
    sr: int,
    bpm_hint: float = 0.0,
) -> np.ndarray:
    if not isinstance(arr_2n, np.ndarray) or arr_2n.size == 0 or target_samples <= 0:
        return arr_2n
    x = np.asarray(arr_2n, dtype=np.float32)
    if x.ndim == 1:
        x = np.stack([x, x], axis=0)
    elif x.shape[0] == 1:
        x = np.concatenate([x, x], axis=0)
    else:
        x = x[:2]
    n_cur = int(x.shape[1])
    eff_sr = max(8000, int(sr or 48000))
    if n_cur >= target_samples or n_cur < 512:
        return x[:, :target_samples] if n_cur >= target_samples else x
    mono = 0.5 * (x[0] + x[1])
    hop = max(64, eff_sr // 200)
    n_env = max(4, n_cur // hop)
    rms_env = np.sqrt(np.mean(mono[:n_env * hop].reshape(n_env, hop) ** 2, axis=1) + 1e-9)
    onset = np.maximum(0.0, np.diff(rms_env, prepend=rms_env[0]))
    env_fps = float(eff_sr) / float(hop)
    if float(bpm_hint or 0.0) >= 55.0 and float(bpm_hint or 0.0) <= 200.0:
        bpm_est = float(bpm_hint)
    else:
        min_l = max(2, int(round(env_fps * 60.0 / 172.0)))
        max_l = min(n_env - 2, int(round(env_fps * 60.0 / 72.0)))
        bpm_est = 120.0
        if max_l > min_l + 2:
            c_on = onset - float(np.mean(onset))
            best_l = min_l
            best_c = -1e12
            for lag in range(min_l, max_l + 1):
                val = float(np.dot(c_on[:-lag], c_on[lag:]))
                if val > best_c:
                    best_c = val
                    best_l = lag
            bpm_est = float(env_fps * 60.0 / float(best_l))
    beat_samples = max(int(0.25 * eff_sr), int(round(float(eff_sr) * 60.0 / max(60.0, min(190.0, bpm_est)))))
    global_rms = float(np.sqrt(np.mean(mono ** 2) + 1e-10))
    active_env_idx = np.where(rms_env >= 0.20 * global_rms)[0]
    if active_env_idx.size >= 4:
        tail_limit = min(n_cur - max(64, eff_sr // 20), int(active_env_idx[-1]) * hop)
    else:
        tail_limit = int(0.94 * n_cur)
    tail_limit = max(min(n_cur - 32, int(0.65 * n_cur)), tail_limit)
    xf_len = min(max(int(0.18 * eff_sr), beat_samples // 2), max(64, tail_limit // 5))
    if tail_limit <= xf_len * 3:
        return _loop_stereo_pcm_with_crossfade(x, target_samples, eff_sr, crossfade_sec=0.75)
    anchor_end = tail_limit
    ref_win = mono[anchor_end - xf_len:anchor_end]
    ref_norm = float(np.linalg.norm(ref_win) + 1e-8)
    bar_unit = beat_samples * 4 if (anchor_end >= beat_samples * 6) else (beat_samples * 2 if anchor_end >= beat_samples * 3 else beat_samples)
    best_jump_start = max(xf_len, anchor_end - bar_unit)
    best_score = -1e9
    max_bars = max(1, (anchor_end - xf_len) // max(1, beat_samples))
    search_radius = min(max(32, eff_sr // 25), beat_samples // 5)
    ds = max(1, eff_sr // 4000)
    ref_ds = ref_win[::ds]
    ref_ds_norm = float(np.linalg.norm(ref_ds) + 1e-8)
    for k_mult in range(1, max_bars + 1):
        cand_center = anchor_end - k_mult * beat_samples
        if cand_center < xf_len + int(0.08 * n_cur):
            break
        if (anchor_end - cand_center) < max(beat_samples, int(1.2 * eff_sr)) and (anchor_end > int(2.5 * eff_sr)):
            continue
        bar_bonus = 0.14 if (k_mult % 4 == 0) else (0.06 if (k_mult % 2 == 0) else 0.0)
        lo_c = max(xf_len, cand_center - search_radius)
        hi_c = min(anchor_end - max(xf_len, beat_samples // 2), cand_center + search_radius)
        step_c = max(1, search_radius // 12)
        for c_pos in range(lo_c, hi_c + 1, step_c):
            c_ds = mono[c_pos - xf_len:c_pos:ds]
            if c_ds.shape[0] != ref_ds.shape[0]:
                continue
            c_norm = float(np.linalg.norm(c_ds) + 1e-8)
            amp_match = min(ref_norm, c_norm * math.sqrt(ds)) / max(ref_norm, c_norm * math.sqrt(ds), 1e-8)
            corr = float(np.dot(ref_ds, c_ds)) / (ref_ds_norm * c_norm)
            score = corr * (0.65 + 0.35 * amp_match) + bar_bonus
            if score > best_score:
                best_score = score
                best_jump_start = c_pos
    zc_radius = min(128, xf_len // 4)
    best_zc = best_jump_start
    target_val = float(mono[anchor_end - 1])
    target_slope = float(mono[anchor_end - 1] - mono[max(0, anchor_end - 2)])
    best_zc_err = 1e9
    for off_z in range(-zc_radius, zc_radius + 1):
        idx_z = best_jump_start + off_z
        if xf_len <= idx_z < anchor_end - xf_len:
            slope_z = float(mono[idx_z] - mono[idx_z - 1])
            slope_pen = 0.0 if (slope_z * target_slope >= 0.0) else 0.15
            err = abs(float(mono[idx_z]) - target_val) + slope_pen
            if err < best_zc_err:
                best_zc_err = err
                best_zc = idx_z
    best_jump_start = best_zc
    loop_span = anchor_end - best_jump_start
    if loop_span < max(128, xf_len):
        return _loop_stereo_pcm_with_crossfade(x, target_samples, eff_sr, crossfade_sec=0.75)
    theta = np.linspace(0.0, 0.5 * np.pi, xf_len, dtype=np.float32)[None, :]
    fade_out = np.cos(theta)
    fade_in = np.sin(theta)
    corr_gain = 1.0 / np.maximum(0.85, fade_out + fade_in) * (0.5 + 0.5 * (fade_out + fade_in))
    acc = x[:, :anchor_end].copy()
    seg_pre_xf = x[:, best_jump_start - xf_len:best_jump_start]
    seg_body = x[:, best_jump_start:anchor_end]
    while int(acc.shape[1]) < target_samples:
        blended_xf = (acc[:, -xf_len:] * fade_out + seg_pre_xf * fade_in) * corr_gain
        acc = np.concatenate([acc[:, :-xf_len], blended_xf, seg_body], axis=1)
    out = acc[:, :target_samples]
    tail_fade = min(int(0.04 * eff_sr), max(16, target_samples // 40))
    if tail_fade > 8 and int(out.shape[1]) > tail_fade * 2:
        out[:, -tail_fade:] *= np.linspace(1.0, 0.96, tail_fade, dtype=np.float32)[None, :]
    return out.astype(np.float32)


def separate_vocal_and_instrumental_stems_dsp(waveform_32k: torch.Tensor, sr: int = 32000) -> dict:
    if not isinstance(waveform_32k, torch.Tensor) or waveform_32k.numel() < 512:
        z = waveform_32k.clone() if isinstance(waveform_32k, torch.Tensor) else torch.zeros((1, 2, 32000), dtype=torch.float32)
        return {'vocal_stem_32k': z, 'instrumental_stem_32k': z.clone(), 'vocal_dominance_ratio': 0.0}
    wf = waveform_32k.detach().cpu().float()
    if wf.ndim == 2:
        wf = wf.unsqueeze(0)
    if int(wf.shape[1]) == 1:
        wf_st = wf.repeat(1, 2, 1)
        is_dual_stereo = False
    else:
        wf_st = wf[:, :2, :]
        is_dual_stereo = float((wf_st[:, 0, :] - wf_st[:, 1, :]).abs().mean().item()) > 1e-4
    n_samples = int(wf_st.shape[-1])
    eff_sr = max(8000, int(sr or 32000))
    mid = 0.5 * (wf_st[0, 0] + wf_st[0, 1])
    side = 0.5 * (wf_st[0, 0] - wf_st[0, 1])
    n_fft = 1024 if n_samples >= 2048 else 256
    hop = n_fft // 4
    win = torch.hann_window(n_fft, dtype=torch.float32)
    stft_mid = torch.stft(mid, n_fft=n_fft, hop_length=hop, win_length=n_fft, window=win, return_complex=True)
    mag_mid = stft_mid.abs()
    if is_dual_stereo:
        stft_side = torch.stft(side, n_fft=n_fft, hop_length=hop, win_length=n_fft, window=win, return_complex=True)
        mag_side = stft_side.abs()
        center_mask = (mag_mid ** 2) / (mag_mid ** 2 + 1.70 * (mag_side ** 2) + 1e-10)
    else:
        center_mask = torch.ones_like(mag_mid)
    mag_4d = mag_mid.unsqueeze(0).unsqueeze(0)
    k_t = min(9, max(3, int(mag_mid.shape[-1]) | 1))
    if k_t % 2 == 0:
        k_t = max(1, k_t - 1)
    k_f = min(11, max(3, int(mag_mid.shape[-2]) | 1))
    if k_f % 2 == 0:
        k_f = max(1, k_f - 1)
    harm_env = F.avg_pool2d(mag_4d, kernel_size=(1, k_t), stride=1, padding=(0, k_t // 2))[0, 0, :mag_mid.shape[0], :mag_mid.shape[1]]
    perc_env = F.avg_pool2d(mag_4d, kernel_size=(k_f, 1), stride=1, padding=(k_f // 2, 0))[0, 0, :mag_mid.shape[0], :mag_mid.shape[1]]
    harmonic_mask = (harm_env ** 2) / (harm_env ** 2 + 1.35 * (perc_env ** 2) + 1e-10)
    freqs = torch.linspace(0.0, 0.5 * float(eff_sr), int(mag_mid.shape[0]), dtype=torch.float32).unsqueeze(1)
    hp_vox = 0.5 - 0.5 * torch.cos(torch.clamp((freqs - 135.0) / 115.0, 0.0, 1.0) * math.pi)
    lp_vox = 1.0 - 0.82 * (0.5 - 0.5 * torch.cos(torch.clamp((freqs - 4600.0) / 2800.0, 0.0, 1.0) * math.pi))
    formant_boost = 1.0 + 0.14 * (
        (0.5 - 0.5 * torch.cos(torch.clamp((freqs - 320.0) / 280.0, 0.0, 1.0) * math.pi))
        * (0.5 - 0.5 * torch.cos(torch.clamp((3800.0 - freqs) / 800.0, 0.0, 1.0) * math.pi))
    )
    vox_mask = torch.clamp(center_mask * harmonic_mask * hp_vox * lp_vox * formant_boost, 0.0, 1.0)
    vox_mono = torch.istft(stft_mid * vox_mask, n_fft=n_fft, hop_length=hop, win_length=n_fft, window=win, length=n_samples)
    vocal_stem = torch.stack([vox_mono, vox_mono], dim=0).unsqueeze(0).contiguous()
    inst_stem = torch.clamp(wf_st - 0.88 * vocal_stem, -1.0, 1.0).contiguous()
    tot_e = float(torch.mean(wf_st ** 2).item() + 1e-10)
    vox_e = float(torch.mean(vocal_stem ** 2).item())
    return {
        'vocal_stem_32k': vocal_stem,
        'instrumental_stem_32k': inst_stem,
        'vocal_dominance_ratio': round(min(1.0, vox_e / tot_e), 4),
    }


def _loop_stereo_pcm_with_crossfade(arr_2n: np.ndarray, target_samples: int, sr: int, crossfade_sec: float = 0.75) -> np.ndarray:
    if not isinstance(arr_2n, np.ndarray) or arr_2n.size == 0 or target_samples <= 0:
        return arr_2n
    n_cur = int(arr_2n.shape[1])
    if n_cur >= target_samples or n_cur < 64:
        return arr_2n[:, :target_samples] if n_cur >= target_samples else arr_2n
    xf = min(int(round(max(0.05, float(crossfade_sec)) * float(max(8000, sr)))), max(0, n_cur // 4))
    if xf < 32:
        reps = max(1, (target_samples + n_cur - 1) // n_cur)
        return np.tile(arr_2n, (1, reps))[:, :target_samples]
    t_lin = np.linspace(0.0, np.pi, xf, dtype=np.float32)[None, :]
    f_out = 0.5 * (1.0 + np.cos(t_lin))
    f_in = 0.5 * (1.0 - np.cos(t_lin))
    acc = arr_2n.astype(np.float32, copy=True)
    while int(acc.shape[1]) < target_samples:
        nxt = arr_2n.astype(np.float32, copy=True)
        ov = acc[:, -xf:] * f_out + nxt[:, :xf] * f_in
        acc = np.concatenate([acc[:, :-xf], ov, nxt[:, xf:]], axis=1)
    return acc[:, :target_samples]


def _probe_source_audio_duration_sec(source_path: Path, ffmpeg_bin: str = '') -> float:
    if not source_path or not source_path.exists() or not source_path.is_file():
        return 0.0
    if source_path.suffix.lower() == '.wav':
        try:
            with wave.open(str(source_path), 'rb') as wf:
                sr = max(1, int(wf.getframerate() or 48000))
                n_fr = int(wf.getnframes() or 0)
                if n_fr > 0:
                    return float(n_fr) / float(sr)
        except Exception as _ez_diag_err:
            _ez_diag_warn('_probe_source_audio_duration_sec:2548', _ez_diag_err)
    if ffmpeg_bin:
        try:
            ff_p = Path(ffmpeg_bin)
            fp_cand = ff_p.with_name('ffprobe.exe' if ff_p.suffix.lower() == '.exe' else 'ffprobe')
            ffprobe_bin = str(fp_cand) if fp_cand.is_file() else (shutil.which('ffprobe') or '')
            if ffprobe_bin:
                res = subprocess.run(
                    [ffprobe_bin, '-v', 'error', '-show_entries', 'format=duration', '-of', 'default=noprint_wrappers=1:nokey=1', str(source_path)],
                    capture_output=True, text=True, timeout=12,
                )
                if res.returncode == 0 and res.stdout.strip():
                    val = float(res.stdout.strip().splitlines()[0])
                    if val > 0.05:
                        return val
        except Exception as _ez_diag_err:
            _ez_diag_warn('_probe_source_audio_duration_sec:2564', _ez_diag_err)
        try:
            res = subprocess.run([ffmpeg_bin, '-hide_banner', '-i', str(source_path)], capture_output=True, text=True, timeout=12)
            m = re.search(r'Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)', res.stderr or '')
            if m:
                val = int(m.group(1)) * 3600.0 + int(m.group(2)) * 60.0 + float(m.group(3))
                if val > 0.05:
                    return val
        except Exception as _ez_diag_err:
            _ez_diag_warn('_probe_source_audio_duration_sec:2573', _ez_diag_err)
    try:
        import av
        with av.open(str(source_path)) as container:
            if container.duration and container.duration > 0:
                return float(container.duration) / float(av.time_base)
    except Exception:
        pass
    return 0.0


def _decode_full_audio_to_stereo_pcm(source_path: Path, target_sr: int, ffmpeg_bin: str = '') -> Optional[np.ndarray]:
    if not source_path or not source_path.exists() or not source_path.is_file():
        return None
    temp_dir = Path(folder_paths.get_temp_directory())
    temp_dir.mkdir(parents=True, exist_ok=True)
    sig = hashlib.md5(f'full|{source_path}|{target_sr}|{time.time_ns() // 1000000000}'.encode('utf-8')).hexdigest()[:10]
    tmp_wav = temp_dir / f'ez_suno_full_{target_sr}_{sig}.wav'
    try:
        if ffmpeg_bin:
            subprocess.run(
                [ffmpeg_bin, '-y', '-i', str(source_path), '-vn', '-ac', '2', '-ar', str(int(target_sr)), '-c:a', 'pcm_s16le', str(tmp_wav)],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
            )
        if not tmp_wav.exists() or tmp_wav.stat().st_size < 1024:
            _decode_audio_with_pyav_fallback(source_path, tmp_wav, 0.0, 600.0, target_sr=int(target_sr))
        if not tmp_wav.exists() or tmp_wav.stat().st_size < 1024:
            _decode_wav_with_stdlib_fallback(source_path, tmp_wav, 0.0, 600.0, target_sr=int(target_sr))
        if not tmp_wav.exists() or tmp_wav.stat().st_size < 1024:
            return None
        with wave.open(str(tmp_wav), 'rb') as wf:
            n_ch = wf.getnchannels()
            raw = wf.readframes(wf.getnframes())
        arr = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
        if arr.size < 64:
            return None
        return arr.reshape(-1, n_ch)[:, :2].T if n_ch >= 2 else np.stack([arr, arr], axis=0)
    except Exception:
        return None
    finally:
        try:
            if tmp_wav.exists():
                tmp_wav.unlink()
        except Exception:
            pass


def _write_stereo_float_pcm_to_wav(out_path: Path, arr_2n: np.ndarray, sr: int) -> bool:
    try:
        pcm16 = np.clip(arr_2n.T * 32767.0, -32768.0, 32767.0).astype(np.int16)
        with wave.open(str(out_path), 'wb') as wf_out:
            wf_out.setnchannels(2)
            wf_out.setsampwidth(2)
            wf_out.setframerate(int(sr))
            wf_out.writeframes(pcm16.tobytes())
        return out_path.exists() and out_path.stat().st_size > 1024
    except Exception:
        return False


def _decode_and_slice_audio_to_wav(
    source_path: Path,
    start_offset_sec: float,
    target_duration_sec: float,
    loop_to_target: bool = False,
    tail_extension_mode: str = SUNO_TAIL_EXTENSION_MODES[0],
    bpm_hint: float = 0.0,
    acestep_backend_mode: str = ACESTEP_BACKEND_MODES[0],
    song_style_tags: str = '',
    lyrics_or_prompt: str = '',
    instrumental_only: bool = False,
    acestep_checkpoint: str = '',
    acestep_lora_name: str = 'None (No ACE-Step LoRA)',
    acestep_lora_strength: float = 0.85,
) -> tuple:
    temp_dir = Path(folder_paths.get_temp_directory())
    temp_dir.mkdir(parents=True, exist_ok=True)
    ffmpeg_bin = _resolve_ffmpeg_binary()
    offset = max(0.0, float(start_offset_sec or 0.0))
    req_dur = max(2.0, float(target_duration_sec or 20.0))
    use_beat_outpaint = not str(tail_extension_mode or '').lower().startswith('standard cosine')
    sig = hashlib.md5(
        f'{source_path}|{offset:.2f}|{req_dur:.2f}|{int(bool(loop_to_target))}|{int(use_beat_outpaint)}|{time.time_ns() // 1000000000}'.encode('utf-8')
    ).hexdigest()[:10]
    master_wav = temp_dir / f'ez_suno_master_{sig}.wav'
    vae_wav = temp_dir / f'ez_suno_32k_{sig}.wav'
    wrapped_loop_handled = False
    if source_path and source_path.exists() and source_path.is_file():
        src_dur = _probe_source_audio_duration_sec(source_path, ffmpeg_bin=ffmpeg_bin)
        # Continuous multi-scene phase-locked wrap-around for short loops:
        # When offset reaches/crosses EOF on a short loop track (e.g. 15s loop at Scene 2 offset=20s),
        # build a cosine-crossfaded periodic loop bed and slice at exact phase_offset so scenes flow
        # sample-accurately with ZERO EOF silence (while full-length vocal songs where offset+req<=src_dur
        # stay 100% untouched linear slices for exact lip-sync!).
        if loop_to_target and src_dur > 0.5 and req_dur <= 300.0 and (offset >= (src_dur - 0.15) or (offset > 0.05 and (offset + req_dur) > (src_dur + 0.05))):
            xfade_s = min(0.75, max(0.05, src_dur * 0.18))
            eff_period = max(0.5, src_dur - xfade_s)
            phase_offset = offset % eff_period
            full_48k = _decode_full_audio_to_stereo_pcm(source_path, 48000, ffmpeg_bin=ffmpeg_bin)
            full_32k = _decode_full_audio_to_stereo_pcm(source_path, 32000, ffmpeg_bin=ffmpeg_bin)
            if full_48k is not None and full_32k is not None and int(full_48k.shape[1]) >= 256 and int(full_32k.shape[1]) >= 256:
                st_48 = int(round(phase_offset * 48000.0))
                need_48 = st_48 + int(round(req_dur * 48000.0))
                bed_48 = _loop_stereo_pcm_with_crossfade(full_48k, need_48, 48000, crossfade_sec=xfade_s)
                slice_48 = bed_48[:, st_48:need_48]
                st_32 = int(round(phase_offset * 32000.0))
                need_32 = st_32 + int(round(req_dur * 32000.0))
                bed_32 = _loop_stereo_pcm_with_crossfade(full_32k, need_32, 32000, crossfade_sec=xfade_s)
                slice_32 = bed_32[:, st_32:need_32]
                if _write_stereo_float_pcm_to_wav(master_wav, slice_48, 48000) and _write_stereo_float_pcm_to_wav(vae_wav, slice_32, 32000):
                    wrapped_loop_handled = True
                    print(f'[EZ-12-SUNO] 🔁 Seamless phase-locked loop wrap: src={src_dur:.2f}s, offset={offset:.2f}s -> phase={phase_offset:.2f}s, dur={req_dur:.2f}s')
        if not wrapped_loop_handled:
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
                except Exception as _ez_diag_err:
                    _ez_diag_warn('_decode_and_slice_audio_to_wav:2703', _ez_diag_err)
            if not master_wav.exists() or master_wav.stat().st_size < 1024:
                _decode_audio_with_pyav_fallback(source_path, master_wav, offset, req_dur, target_sr=48000)
            if not vae_wav.exists() or vae_wav.stat().st_size < 1024:
                _decode_audio_with_pyav_fallback(source_path, vae_wav, offset, req_dur, target_sr=32000)
            if not master_wav.exists() or master_wav.stat().st_size < 1024:
                _decode_wav_with_stdlib_fallback(source_path, master_wav, offset, req_dur, target_sr=48000)
            if not vae_wav.exists() or vae_wav.stat().st_size < 1024:
                _decode_wav_with_stdlib_fallback(source_path, vae_wav, offset, req_dur, target_sr=32000)
    if not master_wav.exists() or master_wav.stat().st_size < 1024:
        print(f'[EZ-12-SUNO] ⚠️ Kunde inte avkoda ljudfil {source_path} — faller tillbaka på tyst WAV.')
        _write_silent_pcm_wav(master_wav, req_dur, sr=48000)
    if not vae_wav.exists() or vae_wav.stat().st_size < 1024:
        _write_silent_pcm_wav(vae_wav, req_dur, sr=32000)
    if (not wrapped_loop_handled) and loop_to_target and req_dur <= 300.0 and master_wav.exists() and master_wav.stat().st_size > 1024:
        try:
            with wave.open(str(master_wav), 'rb') as mwf:
                m_ch = mwf.getnchannels()
                m_sr = max(8000, int(mwf.getframerate() or 48000))
                m_raw = mwf.readframes(mwf.getnframes())
            m_arr = np.frombuffer(m_raw, dtype=np.int16).astype(np.float32) / 32768.0
            m_2n = m_arr.reshape(-1, m_ch)[:, :2].T if m_ch >= 2 else np.stack([m_arr, m_arr], axis=0)
            tgt_m_s = int(round(req_dur * float(m_sr)))
            if 64 <= int(m_2n.shape[1]) < tgt_m_s - int(0.10 * m_sr):
                ace_outpainted = False
                can_outpaint_ace = bool(
                    _resolve_local_acestep_checkpoint_name(acestep_checkpoint)
                    or str(acestep_checkpoint or '').strip().startswith('Auto-Download:')
                )
                if use_beat_outpaint and str(acestep_backend_mode or '').startswith('ACE-Step 1.5 Local Only') and can_outpaint_ace:
                    ace_wav, _, _, _ = generate_or_outpaint_with_local_acestep(
                        song_style_tags=song_style_tags,
                        lyrics_or_prompt=lyrics_or_prompt,
                        target_duration_sec=req_dur,
                        instrumental_only=instrumental_only,
                        source_wav_for_outpaint=master_wav,
                        acestep_checkpoint_hint=acestep_checkpoint,
                        acestep_lora_name=acestep_lora_name,
                        acestep_lora_strength=acestep_lora_strength,
                    )
                    if ace_wav and ace_wav.exists() and ace_wav.stat().st_size > 2048:
                        _decode_audio_with_pyav_fallback(ace_wav, master_wav, 0.0, req_dur, target_sr=m_sr) or _decode_wav_with_stdlib_fallback(ace_wav, master_wav, 0.0, req_dur, target_sr=m_sr)
                        _decode_audio_with_pyav_fallback(ace_wav, vae_wav, 0.0, req_dur, target_sr=32000) or _decode_wav_with_stdlib_fallback(ace_wav, vae_wav, 0.0, req_dur, target_sr=32000)
                        ace_outpainted = True
                if not ace_outpainted:
                    m_looped = (
                        extend_audio_seamless_beat_phase_outpaint(m_2n, tgt_m_s, m_sr, bpm_hint=bpm_hint)
                        if use_beat_outpaint
                        else _loop_stereo_pcm_with_crossfade(m_2n, tgt_m_s, m_sr, crossfade_sec=0.75)
                    )
                    m_pcm16 = np.clip(m_looped.T * 32767.0, -32768.0, 32767.0).astype(np.int16)
                    with wave.open(str(master_wav), 'wb') as mwf_out:
                        mwf_out.setnchannels(2)
                        mwf_out.setsampwidth(2)
                        mwf_out.setframerate(m_sr)
                        mwf_out.writeframes(m_pcm16.tobytes())
        except Exception as _ez_diag_err:
            _ez_diag_warn('_decode_and_slice_audio_to_wav:2760', _ez_diag_err)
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
    if (not wrapped_loop_handled) and loop_to_target and req_dur <= 300.0:
        tgt_32_s = int(round(req_dur * float(max(8000, sr))))
        if 64 <= int(arr.shape[1]) < tgt_32_s - int(0.10 * max(8000, sr)):
            arr = (
                extend_audio_seamless_beat_phase_outpaint(arr, tgt_32_s, max(8000, sr), bpm_hint=bpm_hint)
                if use_beat_outpaint
                else _loop_stereo_pcm_with_crossfade(arr, tgt_32_s, max(8000, sr), crossfade_sec=0.75)
            )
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
    except Exception as _ez_diag_err:
        _ez_diag_warn('_transcribe_audio_speech_to_text:2801', _ez_diag_err)
    try:
        import whisper
        w_model = whisper.load_model('base', device='cpu')
        res = w_model.transcribe(str(audio_wav_path), fp16=False)
        txt = str(res.get('text', '') or '').strip()
        if txt:
            return txt
    except Exception as _ez_diag_err:
        _ez_diag_warn('_transcribe_audio_speech_to_text:2810', _ez_diag_err)
    try:
        from transformers import pipeline
        m_dir = Path(folder_paths.models_dir) / 'whisper'
        local_ckpts = [p for p in (m_dir.glob('*') if m_dir.exists() else []) if p.is_dir()]
        if local_ckpts:
            asr = pipeline('automatic-speech-recognition', model=str(local_ckpts[0]), device='cpu')
            out = asr(str(audio_wav_path))
            if isinstance(out, dict) and out.get('text'):
                return str(out['text']).strip()
    except Exception as _ez_diag_err:
        _ez_diag_warn('_transcribe_audio_speech_to_text:2821', _ez_diag_err)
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


def extract_4band_viseme_and_beat_envelope(
    waveform_32k: torch.Tensor,
    sr: int = 32000,
    fps: float = 24.0,
    vocal_waveform_32k: torch.Tensor = None,
) -> torch.Tensor:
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
    if isinstance(vocal_waveform_32k, torch.Tensor) and vocal_waveform_32k.numel() >= n_frames * win_len:
        v_mono = vocal_waveform_32k[0].mean(dim=0).detach().cpu().float().numpy()
        v_trim = v_mono[:n_frames * win_len].reshape(n_frames, win_len)
        v_specs = np.abs(np.fft.rfft(v_trim * hann, axis=1))
    else:
        v_specs = specs
    freqs = np.fft.rfftfreq(win_len, d=1.0 / float(eff_sr))
    m_jaw = (freqs >= 300.0) & (freqs <= 1000.0)
    m_lip = (freqs > 1000.0) & (freqs <= 3000.0)
    m_sib = (freqs > 3000.0) & (freqs <= 7500.0)
    m_beat = (freqs >= 40.0) & (freqs < 180.0)
    e_jaw = np.sqrt(np.mean(v_specs[:, m_jaw] ** 2, axis=1) + 1e-10) if np.any(m_jaw) else np.zeros(n_frames, dtype=np.float32)
    e_lip = np.sqrt(np.mean(v_specs[:, m_lip] ** 2, axis=1) + 1e-10) if np.any(m_lip) else np.zeros(n_frames, dtype=np.float32)
    e_sib = np.sqrt(np.mean(v_specs[:, m_sib] ** 2, axis=1) + 1e-10) if np.any(m_sib) else np.zeros(n_frames, dtype=np.float32)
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
        loop_to_target=bool(tgt_dur <= 300.0 and not suno_cfg.get('lock_video_duration', False)),
        tail_extension_mode=str(suno_cfg.get('tail_extension_mode') or SUNO_TAIL_EXTENSION_MODES[0]),
        bpm_hint=float(suno_cfg.get('bpm', 0.0) or 0.0),
        acestep_backend_mode=str(suno_cfg.get('acestep_backend_mode') or ACESTEP_BACKEND_MODES[0]),
        song_style_tags=str(suno_cfg.get('song_style_tags', '') or ''),
        lyrics_or_prompt=str(suno_cfg.get('lyrics_or_prompt', '') or ''),
        instrumental_only=bool(suno_cfg.get('instrumental_only', False)),
        acestep_checkpoint=str(suno_cfg.get('acestep_checkpoint', '') or ''),
        acestep_lora_name=str(suno_cfg.get('acestep_lora_name', 'None (No ACE-Step LoRA)') or 'None (No ACE-Step LoRA)'),
        acestep_lora_strength=float(suno_cfg.get('acestep_lora_strength', 0.85) if suno_cfg.get('acestep_lora_strength') is not None else 0.85),
    )
    stems = separate_vocal_and_instrumental_stems_dsp(waveform_32k, sr=int(sr_32k))
    updated = dict(suno_cfg)
    updated['master_wav_path'] = str(master_wav)
    updated['waveform_32k'] = waveform_32k
    updated['vocal_stem_32k'] = stems['vocal_stem_32k']
    updated['instrumental_stem_32k'] = stems['instrumental_stem_32k']
    updated['viseme_envelope_4d'] = extract_4band_viseme_and_beat_envelope(
        waveform_32k,
        sr=int(sr_32k),
        fps=24.0,
        vocal_waveform_32k=stems['vocal_stem_32k'] if bool(updated.get('wants_lipsync', False)) else None,
    )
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
    except Exception as _ez_diag_err:
        _ez_diag_warn('_detect_active_reference_and_gen_mode_from_bus_or_graph:3599', _ez_diag_err)
    fallback_gm = str(bus.get('generation_mode') or 'T2I') if isinstance(bus, dict) else 'T2I'
    return (False, fallback_gm)


def resolve_or_preexecute_active_suno_packet(bus: dict = None, target_duration_sec: float = 0.0) -> dict:
    bus_aud_low = str(bus.get('audio_soundtrack_mode', '') or '').strip().lower() if isinstance(bus, dict) else ''
    if isinstance(bus, dict):
        if bool(bus.get('bypass_suno_music', False)):
            _ACTIVE_SUNO_SESSION_CACHE['packet'] = None
            bus['suno_bypassed'] = True
            bus.pop('suno_music_studio', None)
            return {}
        if bool(bus.get('suno_bypassed', False)) and (bus_aud_low.startswith(('sfx_only', 'sfx_and_speech')) or ('no_music' in bus_aud_low)):
            _ACTIVE_SUNO_SESSION_CACHE['packet'] = None
            bus.pop('suno_music_studio', None)
            return {}
        if isinstance(bus.get('suno_music_studio'), dict) and bus['suno_music_studio'].get('active'):
            pkt = dict(bus['suno_music_studio'])
            pkt_mod = str(pkt.get('audio_modality', '')).upper()
            pkt_is_inst = bool(pkt.get('instrumental_only', False)) or pkt_mod == 'INSTRUMENTAL_MUSIC'
            pkt_is_speech_or_ref = (pkt_mod == 'SPOKEN_WORD') or bool(pkt.get('is_reference_video_audio', False))
            pkt_wired = bool(bus.get('suno_wired_active', False) or pkt.get('suno_wired_active', False))
            pkt_allows_bgm = pkt_is_inst or (not bool(pkt.get('wants_lipsync', True))) or pkt_wired or bool(pkt.get('is_reference_video_audio', False))
            pkt_underlay = bool(bus.get('bgm_underlay_mix_mode', False) or pkt.get('bgm_underlay_mix_mode', False) or bus_aud_low.startswith('sfx_speech_and_bgm_underlay'))
            if (bus_aud_low.startswith(('sfx_only', 'sfx_and_speech')) or ('no_music' in bus_aud_low)) and not pkt_is_speech_or_ref and not pkt_wired and not pkt_underlay:
                _ACTIVE_SUNO_SESSION_CACHE['packet'] = None
                bus['suno_bypassed'] = True
                bus.pop('suno_music_studio', None)
                return {}
            if bus_aud_low.startswith('instrumental_bgm') and not pkt_allows_bgm:
                bus['suno_bypassed'] = True
                bus.pop('suno_music_studio', None)
                return {}
            if bus_aud_low.startswith(('instrumental_bgm', 'sfx_speech_and_bgm_underlay')) or pkt_underlay:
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
                loc_folder_val = str(suno_node_inputs.get('local_audio_folder', '') or '').strip() if not isinstance(suno_node_inputs.get('local_audio_folder'), list) else ''
                folder_mode_val = str(suno_node_inputs.get('audio_folder_mode', SUNO_AUDIO_FOLDER_MODES[0]) or SUNO_AUDIO_FOLDER_MODES[0]) if not isinstance(suno_node_inputs.get('audio_folder_mode'), list) else SUNO_AUDIO_FOLDER_MODES[0]
                folder_idx_val = int(suno_node_inputs.get('audio_folder_clip_index', 0) or 0) if not isinstance(suno_node_inputs.get('audio_folder_clip_index'), list) else 0
                folder_gap_val = float(suno_node_inputs.get('audio_folder_gap_sec', 0.35) if suno_node_inputs.get('audio_folder_gap_sec') is not None else 0.35) if not isinstance(suno_node_inputs.get('audio_folder_gap_sec'), list) else 0.35
                rv1_val = str(suno_node_inputs.get('ref_video_1', 'None') or 'None').strip() if not isinstance(suno_node_inputs.get('ref_video_1'), list) else 'None'
                rv2_val = str(suno_node_inputs.get('ref_video_2', 'None') or 'None').strip() if not isinstance(suno_node_inputs.get('ref_video_2'), list) else 'None'
                rv3_val = str(suno_node_inputs.get('ref_video_3', 'None') or 'None').strip() if not isinstance(suno_node_inputs.get('ref_video_3'), list) else 'None'
                rv4_val = str(suno_node_inputs.get('ref_video_4', 'None') or 'None').strip() if not isinstance(suno_node_inputs.get('ref_video_4'), list) else 'None'
                rv_paths_val = str(suno_node_inputs.get('ref_video_paths', '') or '').strip() if not isinstance(suno_node_inputs.get('ref_video_paths'), list) else ''
                rv_mode_val = str(suno_node_inputs.get('ref_video_combine_mode', SUNO_REF_VIDEO_COMBINE_MODES[0]) or SUNO_REF_VIDEO_COMBINE_MODES[0]) if not isinstance(suno_node_inputs.get('ref_video_combine_mode'), list) else SUNO_REF_VIDEO_COMBINE_MODES[0]
                rv_str_val = float(suno_node_inputs.get('ref_video_motion_strength', 0.65) if suno_node_inputs.get('ref_video_motion_strength') is not None else 0.65) if not isinstance(suno_node_inputs.get('ref_video_motion_strength'), list) else 0.65
                cpath_val = str(suno_node_inputs.get('custom_audio_path', '') or '').strip() if not isinstance(suno_node_inputs.get('custom_audio_path'), list) else ''
                inst_val = bool(suno_node_inputs.get('instrumental_only', False)) if not isinstance(suno_node_inputs.get('instrumental_only'), list) else False
                off_val = float(suno_node_inputs.get('start_offset_sec', 0.0) or 0.0) if not isinstance(suno_node_inputs.get('start_offset_sec'), list) else 0.0
                lyr_val = str(suno_node_inputs.get('lyrics_or_prompt', '') or '') if not isinstance(suno_node_inputs.get('lyrics_or_prompt'), list) else ''
                tag_val = str(suno_node_inputs.get('song_style_tags', '') or '') if not isinstance(suno_node_inputs.get('song_style_tags'), list) else ''
                perf_val = str(suno_node_inputs.get('performance_mode', SUNO_PERFORMANCE_MODES[0]) or SUNO_PERFORMANCE_MODES[0]) if not isinstance(suno_node_inputs.get('performance_mode'), list) else SUNO_PERFORMANCE_MODES[0]
                mv_mode_val = str(suno_node_inputs.get('lyrics_to_mv_prompt_mode', SUNO_LYRICS_MV_PROMPT_MODES[0]) or SUNO_LYRICS_MV_PROMPT_MODES[0]) if not isinstance(suno_node_inputs.get('lyrics_to_mv_prompt_mode'), list) else SUNO_LYRICS_MV_PROMPT_MODES[0]
                bgm_vol_val = float(suno_node_inputs.get('bgm_underlay_volume_db', -14.0) if suno_node_inputs.get('bgm_underlay_volume_db') is not None else -14.0) if not isinstance(suno_node_inputs.get('bgm_underlay_volume_db'), list) else -14.0
                ace_mode_val = str(suno_node_inputs.get('acestep_backend_mode', ACESTEP_BACKEND_MODES[0]) or ACESTEP_BACKEND_MODES[0]) if not isinstance(suno_node_inputs.get('acestep_backend_mode'), list) else ACESTEP_BACKEND_MODES[0]
                tail_ext_val = str(suno_node_inputs.get('tail_extension_mode', SUNO_TAIL_EXTENSION_MODES[0]) or SUNO_TAIL_EXTENSION_MODES[0]) if not isinstance(suno_node_inputs.get('tail_extension_mode'), list) else SUNO_TAIL_EXTENSION_MODES[0]
                ace_ckpt_val = str(suno_node_inputs.get('acestep_checkpoint', '') or '').strip() if not isinstance(suno_node_inputs.get('acestep_checkpoint'), list) else ''
                ace_lora_val = str(suno_node_inputs.get('acestep_lora_name', 'None (No ACE-Step LoRA)') or 'None (No ACE-Step LoRA)').strip() if not isinstance(suno_node_inputs.get('acestep_lora_name'), list) else 'None (No ACE-Step LoRA)'
                ace_lstr_val = float(suno_node_inputs.get('acestep_lora_strength', 0.85) if suno_node_inputs.get('acestep_lora_strength') is not None else 0.85) if not isinstance(suno_node_inputs.get('acestep_lora_strength'), list) else 0.85
                has_ref_sig, gen_m_sig = _detect_active_reference_and_gen_mode_from_bus_or_graph(bus)
                meta_hash = hashlib.md5(f'{lyr_val.strip()}|{tag_val.strip()}|{perf_val}|{mv_mode_val}|{int(has_ref_sig)}|{gen_m_sig[:3].upper()}|{loc_folder_val}|{folder_mode_val}|{folder_idx_val}|{folder_gap_val:.2f}|{rv1_val}|{rv2_val}|{rv3_val}|{rv4_val}|{rv_paths_val}|{rv_mode_val}|{rv_str_val:.2f}|{bgm_vol_val:.2f}|{ace_mode_val}|{tail_ext_val}|{ace_ckpt_val}|{ace_lora_val}|{ace_lstr_val:.2f}'.encode('utf-8')).hexdigest()[:10]
                cur_sig = f'{src_m or SUNO_SOURCE_MODES[0]}|{url_val}|{loc_val}|{cpath_val}|{inst_val}|{meta_hash}'
                loc_has_media = bool(loc_val and not loc_val.startswith('None') and not loc_val.startswith('('))
                folder_has_media = bool(loc_folder_val and not loc_folder_val.startswith('None') and not loc_folder_val.startswith('('))
                rv_has_media = bool(rv_paths_val or any(v and v != 'None' and not v.startswith('(') for v in (rv1_val, rv2_val, rv3_val, rv4_val)))
                api_key_val = str(suno_node_inputs.get('suno_api_key', '') or '').strip() if not isinstance(suno_node_inputs.get('suno_api_key'), list) else ''
                ace_direct_graph = (src_m or '').lower().startswith('ace-step') or ace_mode_val.startswith('ACE-Step 1.5 Local Only')
                ace_has_ckpt_or_dl = bool(_resolve_local_acestep_checkpoint_name(ace_ckpt_val) or ace_ckpt_val.startswith('Auto-Download:'))
                has_graph_media = bool(
                    url_val
                    or loc_has_media
                    or folder_has_media
                    or rv_has_media
                    or cpath_val
                    or ((src_m or '').lower().startswith('suno api') and (api_key_val or ace_has_ckpt_or_dl))
                    or (ace_direct_graph and ace_has_ckpt_or_dl)
                )
                if (bus_aud_low.startswith(('sfx_only', 'sfx_and_speech', 'sfx_speech_and_bgm_underlay')) or ('no_music' in bus_aud_low)) and not has_graph_media:
                    _ACTIVE_SUNO_SESSION_CACHE['packet'] = None
                    if isinstance(bus, dict):
                        bus['suno_bypassed'] = True
                        bus.pop('suno_music_studio', None)
                        bus.pop('suno_wired_active', None)
                    return {}
                if cached_p.get('active') and cached_p.get('request_signature') == cur_sig and abs(float(cached_p.get('start_offset_sec', 0.0)) - off_val) < 0.05:
                    ret_cached = dict(cached_p)
                    ret_cached['suno_wired_active'] = True
                    if bus_aud_low.startswith(('instrumental_bgm', 'sfx_speech_and_bgm_underlay')) or bool((bus or {}).get('bgm_underlay_mix_mode', False)):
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
                    local_audio_folder=loc_folder_val,
                    audio_folder_mode=folder_mode_val,
                    audio_folder_clip_index=folder_idx_val,
                    audio_folder_gap_sec=folder_gap_val,
                    ref_video_1=rv1_val,
                    ref_video_2=rv2_val,
                    ref_video_3=rv3_val,
                    ref_video_4=rv4_val,
                    ref_video_paths=rv_paths_val,
                    ref_video_combine_mode=rv_mode_val,
                    ref_video_motion_strength=rv_str_val,
                    bgm_underlay_volume_db=bgm_vol_val,
                    acestep_backend_mode=ace_mode_val,
                    tail_extension_mode=tail_ext_val,
                    acestep_checkpoint=ace_ckpt_val,
                    acestep_lora_name=ace_lora_val,
                    acestep_lora_strength=ace_lstr_val,
                )
                if isinstance(out_bus, dict) and isinstance(out_bus.get('suno_music_studio'), dict) and out_bus['suno_music_studio'].get('active'):
                    ret_pkt = dict(out_bus['suno_music_studio'])
                    ret_pkt['suno_wired_active'] = True
                    if bus_aud_low.startswith(('instrumental_bgm', 'sfx_speech_and_bgm_underlay')) or bool((bus or {}).get('bgm_underlay_mix_mode', False)):
                        ret_pkt['wants_lipsync'] = False
                    if isinstance(bus, dict):
                        bus['suno_wired_active'] = True
                        bus['suno_bypassed'] = False
                    return ret_pkt
    except Exception as _ez_diag_err:
        _ez_diag_warn('resolve_or_preexecute_active_suno_packet:3810', _ez_diag_err)
    if isinstance(bus, dict) and (bus_aud_low.startswith(('sfx_only', 'sfx_and_speech')) or ('no_music' in bus_aud_low)) and not bool(bus.get('bgm_underlay_mix_mode', False)):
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
    local_audio_folder: str = '',
    audio_folder_mode: str = SUNO_AUDIO_FOLDER_MODES[0],
    audio_folder_clip_index: int = 0,
    audio_folder_gap_sec: float = 0.35,
    ref_video_1: str = 'None',
    ref_video_2: str = 'None',
    ref_video_3: str = 'None',
    ref_video_4: str = 'None',
    ref_video_paths: str = '',
    opt_ref_video_1=None,
    opt_ref_video_2=None,
    opt_ref_video_3=None,
    opt_ref_video_4=None,
    ref_video_combine_mode: str = SUNO_REF_VIDEO_COMBINE_MODES[0],
    ref_video_motion_strength: float = 0.65,
    revoice_mode: str = REVOICE_MODES[0],
    sound_pack_name: str = 'None (Use Audio LoRA / Prompt Timbre Only)',
    revoice_timbre_strength: float = 0.96,
    sound_pack_audio=None,
    bgm_underlay_volume_db: float = -14.0,
    acestep_backend_mode: str = ACESTEP_BACKEND_MODES[0],
    tail_extension_mode: str = SUNO_TAIL_EXTENSION_MODES[0],
    acestep_checkpoint: str = 'Auto (Detect Local ACE-Step 1.5 / v1 Checkpoint)',
    acestep_lora_name: str = 'None (No ACE-Step LoRA)',
    acestep_lora_strength: float = 0.85,
) -> tuple:
    bus = dict(cinematrix_bus) if isinstance(cinematrix_bus, dict) else {}
    has_suno_link = bool(str(suno_song_url_or_id or '').strip())
    loc_file_str = str(local_audio_file or '').strip()
    loc_folder_str = str(local_audio_folder or '').strip()
    cust_path_str = str(custom_audio_path or '').strip()
    has_loc_file = bool(loc_file_str and not loc_file_str.startswith('None') and not loc_file_str.startswith('('))
    has_loc_folder = bool(loc_folder_str and not loc_folder_str.startswith('None') and not loc_folder_str.startswith('('))
    has_local_override = bool(cust_path_str or has_loc_file or has_loc_folder)
    has_any_ref_video_input = bool(
        str(ref_video_paths or '').strip()
        or any(str(v or '').strip() and str(v or '').strip() != 'None' and not str(v or '').strip().startswith('(') for v in (ref_video_1, ref_video_2, ref_video_3, ref_video_4))
        or any(isinstance(t, torch.Tensor) and t.ndim == 4 and int(t.shape[0]) >= 1 for t in (opt_ref_video_1, opt_ref_video_2, opt_ref_video_3, opt_ref_video_4))
    )
    eff_source_mode = str(source_mode or '').strip()
    eff_acestep_mode = str(acestep_backend_mode or ACESTEP_BACKEND_MODES[0]).strip()
    eff_tail_ext_mode = str(tail_extension_mode or SUNO_TAIL_EXTENSION_MODES[0]).strip()
    eff_acestep_ckpt = str(acestep_checkpoint or '').strip()
    eff_acestep_lora = str(acestep_lora_name or 'None (No ACE-Step LoRA)').strip()
    try:
        eff_acestep_lora_str = float(0.85 if acestep_lora_strength is None else acestep_lora_strength)
    except Exception:
        eff_acestep_lora_str = 0.85
    allows_acestep_fallback = not eff_acestep_mode.lower().startswith('suno cloud')
    is_acestep_direct_mode = eff_source_mode.lower().startswith('ace-step') or eff_acestep_mode.startswith('ACE-Step 1.5 Local Only')
    wants_acestep_autodownload = eff_acestep_ckpt.startswith('Auto-Download:')
    has_local_acestep_ckpt = (
        bool(_resolve_local_acestep_checkpoint_name(eff_acestep_ckpt) or wants_acestep_autodownload)
        if (allows_acestep_fallback or is_acestep_direct_mode)
        else False
    )
    has_explicit_suno_media = (
        has_suno_link
        or has_local_override
        or has_any_ref_video_input
        or (eff_source_mode.lower().startswith('suno api') and (bool(str(suno_api_key or '').strip()) or has_local_acestep_ckpt))
        or (is_acestep_direct_mode and has_local_acestep_ckpt)
    )
    explicit_bus_bypass = bool(bus.get('bypass_suno_music', False))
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
        except Exception as _ez_diag_err:
            _ez_diag_warn('execute_suno_music_video_studio:3937', _ez_diag_err)
    if explicit_bus_bypass:
        eff_source_mode = 'Bypass / Off (Standard Video)'
    elif (timeline_aud_mode.startswith(('sfx_only', 'sfx_and_speech', 'sfx_speech_and_bgm_underlay')) or 'no_music' in timeline_aud_mode) and not has_explicit_suno_media:
        eff_source_mode = 'Bypass / Off (Standard Video)'

    eff_revoice_mode_early = str(revoice_mode or REVOICE_MODES[0]).strip()
    sp_name_clean_12 = str(sound_pack_name or '').strip()
    has_explicit_sp_12 = bool(
        (sp_name_clean_12 and not sp_name_clean_12.lower().startswith('none'))
        or (isinstance(sound_pack_audio, dict) and isinstance(sound_pack_audio.get('waveform'), torch.Tensor) and int(sound_pack_audio['waveform'].numel()) > 0)
    )

    def _return_clean_bypass(status_msg: str, ref_bundle_info: dict = None, fetch_blocked: bool = False, blocked_reason: str = '', fetched_title: str = '', fetched_lyrics_txt: str = '', fetched_tags_txt: str = ''):
        bus.pop('suno_music_studio', None)
        bus.pop('suno_wired_active', None)
        bus['suno_bypassed'] = True
        _ACTIVE_SUNO_SESSION_CACHE['packet'] = None
        empty_audio = {
            'waveform': torch.zeros((1, 2, 32000), dtype=torch.float32),
            'sample_rate': 32000,
            'ez_audio_origin': 'ez12_bgm_bypassed',
        }
        rb = ref_bundle_info if isinstance(ref_bundle_info, dict) else {}
        bypass_prompt_out = str(rb.get('prompt_directive', '') or '')
        sp_active_bypass = False
        if has_explicit_sp_12 or (not eff_revoice_mode_early.lower().startswith('off')):
            try:
                sp_ref_bypass = load_sound_pack_reference_audio(
                    sound_pack_name=sp_name_clean_12,
                    direct_audio=sound_pack_audio,
                    target_sr=32000,
                )
                if isinstance(sp_ref_bypass, dict) and isinstance(sp_ref_bypass.get('waveform'), torch.Tensor) and int(sp_ref_bypass['waveform'].numel()) > 0:
                    bus['sound_pack_ref_audio'] = sp_ref_bypass
                    bus['sound_pack_name'] = sp_name_clean_12
                    bus['bgm_deferred_to_master_stitch'] = True
                    sp_active_bypass = True
                    bypass_prompt_out = build_prompt_sound_pack_directive(
                        base_prompt=bypass_prompt_out,
                        sound_pack_name=sp_name_clean_12,
                        has_ref_audio_1=True,
                        revoice_mode=eff_revoice_mode_early,
                    )
                    print(f"[EZ-SUNO-12] 🎙️ Voice/Sound Pack aktivt ('{sp_name_clean_12 or 'Direct Audio'}') medan Suno BGM är pausad/delegerad till Master Stitch.")
            except Exception as _sp_err:
                print(f'[EZ-SUNO-12] ⚠️ Kunde inte ladda Voice/Sound Pack i BGM-bypass-läge: {_sp_err}')
        eff_status = f"VOICE PACK ACTIVE ({sp_name_clean_12 or 'Audio'}) // BGM Bypassed" if sp_active_bypass else status_msg
        ui_meta = {
            'active': False,
            'suno_bypassed': True,
            'sound_pack_active': sp_active_bypass,
            'sound_pack_name': sp_name_clean_12 if sp_active_bypass else '',
            'suno_fetch_blocked': bool(fetch_blocked),
            'suno_fetch_reason': str(blocked_reason or ''),
            'status': eff_status,
            'bpm': 0.0,
            'beat_count': 0,
            'duration_sec': 0.0,
            'filename': '',
            'subfolder': '',
            'type': 'temp',
            'performance_mode': eff_status,
            'source_name': str(fetched_title or ''),
            'lyrics': str(fetched_lyrics_txt or ''),
            'tags': str(fetched_tags_txt or ''),
            'music_video_prompt': '',
            'audio_source_kind': 'voice_pack_only' if sp_active_bypass else 'none',
            'audio_folder_clip_count': 0,
            'ref_video_count': int(rb.get('count', 0) or 0),
            'ref_video_names': list(rb.get('sources', []) or []),
        }
        return (empty_audio, bypass_prompt_out, str(fetched_lyrics_txt or ''), 0.0, bus, ui_meta)

    if eff_source_mode.lower().startswith('bypass'):
        print('[EZ-SUNO-12] 🔇 Bypass / Off selected — Suno BGM [12] is bypassed (Voice/Sound Pack preserved if selected).')
        return _return_clean_bypass('BYPASSED // Standard Video Audio Mode')

    source_mode = eff_source_mode
    clean_ep, clean_key = _load_or_save_suno_credentials(suno_api_endpoint, suno_api_key)
    bus_dur = float(bus.get('duration_seconds', 0.0) or 0.0)
    sync_mode_str = str(duration_sync_mode or '')
    if sync_mode_str.startswith('Sync Audio Slice') or sync_mode_str.startswith('Sync to Timeline'):
        target_dur = bus_dur if bus_dur > 0.0 else max(5.0, float(custom_duration_sec or 20.0))
        lock_video_dur = False
    elif sync_mode_str.startswith('Match Full Audio') or sync_mode_str.startswith('Use Audio Track'):
        target_dur = 3600.0
        lock_video_dur = True
    else:
        target_dur = max(5.0, float(custom_duration_sec or 20.0))
        lock_video_dur = True

    ref_video_bundle = {'active': False, 'count': 0, 'stitched_video': None, 'per_video_tensors': [], 'sources': [], 'paths': [], 'clip_spans': [], 'combine_mode': str(ref_video_combine_mode or SUNO_REF_VIDEO_COMBINE_MODES[0]), 'motion_strength': float(ref_video_motion_strength if ref_video_motion_strength is not None else 0.65), 'total_frames': 0, 'total_duration_est_sec': 0.0, 'prompt_directive': ''}
    if has_any_ref_video_input:
        ref_video_bundle = _collect_and_stitch_reference_videos(
            ref_video_1=ref_video_1,
            ref_video_2=ref_video_2,
            ref_video_3=ref_video_3,
            ref_video_4=ref_video_4,
            ref_video_paths=ref_video_paths,
            opt_ref_video_1=opt_ref_video_1,
            opt_ref_video_2=opt_ref_video_2,
            opt_ref_video_3=opt_ref_video_3,
            opt_ref_video_4=opt_ref_video_4,
            combine_mode=ref_video_combine_mode,
            target_duration_sec=float(target_dur) if float(target_dur or 0.0) <= 3600.0 else float(custom_duration_sec or 20.0),
            motion_strength=ref_video_motion_strength,
            existing_bus_video=bus.get('reference_motion_video'),
        )
        if ref_video_bundle.get('active') and isinstance(ref_video_bundle.get('stitched_video'), torch.Tensor):
            bus['reference_motion_video'] = ref_video_bundle['stitched_video']
            bus['has_reference_motion_video'] = True
            bus['reference_motion_videos_list'] = list(ref_video_bundle['per_video_tensors'])
            bus['reference_video_paths'] = list(ref_video_bundle['paths'])
            bus['reference_video_count'] = int(ref_video_bundle['count'])
            suno_rv_dur_s = float(ref_video_bundle.get('total_duration_est_sec', 0.0) or 0.0)
            if suno_rv_dur_s > 0.1 and float(bus.get('slot5_actual_duration_sec', 0.0) or 0.0) <= 0.1:
                bus['slot5_actual_duration_sec'] = suno_rv_dur_s
                bus['slot5_loaded_duration_sec'] = suno_rv_dur_s
            bus['suno_reference_videos'] = {
                'active': True,
                'count': int(ref_video_bundle['count']),
                'sources': list(ref_video_bundle['sources']),
                'paths': list(ref_video_bundle['paths']),
                'clip_spans': list(ref_video_bundle['clip_spans']),
                'combine_mode': str(ref_video_bundle['combine_mode']),
                'motion_strength': float(ref_video_bundle['motion_strength']),
                'total_frames': int(ref_video_bundle['total_frames']),
                'total_duration_est_sec': round(suno_rv_dur_s, 2),
                'prompt_directive': str(ref_video_bundle['prompt_directive']),
            }
            if 'slot5_motion_strength' not in bus:
                bus['slot5_motion_strength'] = float(ref_video_bundle['motion_strength'])
            print(f"[EZ-SUNO-12] 🎬 Multi-Reference Videos aktiva: {ref_video_bundle['count']} klipp ({ref_video_bundle['total_frames']} frames / {suno_rv_dur_s:.1f}s) -> {', '.join(ref_video_bundle['sources'][:4])}")

    eff_lyrics = _clean_suno_lyrics_str(lyrics_or_prompt)
    eff_tags = _decode_unicode_escapes(song_style_tags)
    song_title = ''
    src_path = Path('')
    audio_source_kind = 'single_file'
    audio_folder_resolved = Path('')
    audio_folder_files = []
    acestep_req_dur = target_dur if target_dur <= 180.0 else float(custom_duration_sec or 20.0)
    acestep_seed_hint = int(bus.get('canvas_seed', bus.get('master_seed', 0)) or 0)

    resolved_folder_cand = _resolve_local_audio_folder_path(loc_folder_str, cust_path_str)
    wants_folder_mode = (
        str(source_mode or '').startswith('Local Audio Folder')
        or (bool(cust_path_str) and Path(cust_path_str.strip('"').strip("'")).is_dir())
        or (bool(resolved_folder_cand and str(resolved_folder_cand).strip()) and not has_loc_file and not (bool(cust_path_str) and Path(cust_path_str.strip('"').strip("'")).is_file()))
    )

    if is_acestep_direct_mode and not has_local_override:
        audio_source_kind = 'acestep_1_5_local'
        src_path, ace_lyr, ace_tags, song_title = generate_or_outpaint_with_local_acestep(
            song_style_tags=eff_tags,
            lyrics_or_prompt=eff_lyrics,
            target_duration_sec=acestep_req_dur,
            instrumental_only=bool(instrumental_only),
            seed=acestep_seed_hint,
            acestep_checkpoint_hint=eff_acestep_ckpt,
            acestep_lora_name=eff_acestep_lora,
            acestep_lora_strength=eff_acestep_lora_str,
        )
        if ace_lyr and not eff_lyrics:
            eff_lyrics = ace_lyr
        if ace_tags and not eff_tags:
            eff_tags = ace_tags
    elif wants_folder_mode and resolved_folder_cand and resolved_folder_cand.exists() and resolved_folder_cand.is_dir():
        audio_source_kind = 'folder'
        audio_folder_resolved = resolved_folder_cand
        src_path, folder_lyr, folder_tags, folder_title, used_clips = _build_folder_audio_source(
            folder_path=resolved_folder_cand,
            audio_folder_mode=audio_folder_mode,
            audio_folder_clip_index=audio_folder_clip_index,
            audio_folder_gap_sec=audio_folder_gap_sec,
        )
        audio_folder_files = [str(p.name) for p in used_clips]
        if folder_lyr and not eff_lyrics:
            eff_lyrics = folder_lyr
        if folder_tags and not eff_tags:
            eff_tags = folder_tags
        song_title = folder_title or resolved_folder_cand.name
        if src_path and src_path.exists():
            print(f'[EZ-SUNO-12] 📁 Ljudmapp inläst: {resolved_folder_cand} ({len(used_clips)} ljudklipp // läge: {audio_folder_mode})')
    elif (
        str(source_mode or '').startswith('YouTube / Media URL')
        or (has_suno_link and _is_youtube_or_media_url_ez12(suno_song_url_or_id) and not str(source_mode or '').startswith('Local Audio'))
    ):
        yt_want_vid = (not _is_freemium_edition_runtime()) and (str(ref_video_1 or 'None') in ('None', ''))
        yt_res = _fetch_youtube_or_media_url_ez12(
            raw_url=suno_song_url_or_id,
            start_offset_sec=float(start_offset_sec or 0.0),
            duration_sec=float(custom_duration_sec or 15.0),
            include_video=yt_want_vid,
        )
        if yt_res.get('ok') and yt_res.get('audio_path') and Path(yt_res['audio_path']).is_file():
            audio_source_kind = 'youtube_media_url'
            src_path = Path(yt_res['audio_path'])
            song_title = str(yt_res.get('title') or src_path.stem)
            start_offset_sec = 0.0  # Already trimmed cleanly at fetch time
            if yt_res.get('freemium_notice'):
                print(f"[EZ-12-MEDIA] 🆓 {yt_res['freemium_notice']}")
            if yt_res.get('video_path') and Path(yt_res['video_path']).is_file() and not ref_video_bundle.get('active'):
                ref_video_bundle = {
                    'active': True,
                    'count': 1,
                    'paths': [str(yt_res['video_path'])],
                    'combine_mode': str(ref_video_combine_mode),
                    'motion_strength': float(ref_video_motion_strength),
                    'source': 'youtube_media_url',
                }
            print(f"[EZ-12-MEDIA] 🌐 YouTube/URL clip ready: {song_title} ({yt_res.get('duration_sec')}s -> {src_path.name})")
        else:
            print(f"[EZ-12-MEDIA] ⚠️ YouTube/URL fetch issue: {yt_res.get('error', 'unknown error')}")
            return _return_clean_bypass(f"URL FETCH ERROR // {str(yt_res.get('error') or 'Check yt-dlp / URL')[:90]}")
    elif str(source_mode or '').startswith('Suno Song URL') or (has_suno_link and not str(source_mode or '').startswith('Local Audio')):
        if not has_suno_link:
            if has_local_override:
                src_path = _resolve_local_audio_path(local_audio_file, custom_audio_path)
            else:
                if ref_video_bundle.get('active'):
                    print('[EZ-SUNO-12] 🎬 Referensvideor kopplade utan separat ljudfil — skickar multi-referensvideor på bussen med standard H3-ljud.')
                    return _return_clean_bypass(f"REF VIDEOS ACTIVE ({ref_video_bundle['count']} clips) // Native H3 Audio", ref_bundle_info=ref_video_bundle)
                print('[EZ-SUNO-12] ℹ️ Ingen Suno-länk angiven — auto-bypass aktiveras så att inbyggt H3-ljud bevaras.')
                return _return_clean_bypass('IDLE // Ingen Suno-länk (Inbyggt H3-ljud aktivt)')
        else:
            audio_source_kind = 'suno_url'
            src_path, fetched_lyr, fetched_tags, song_title = _fetch_suno_song_by_url_or_id(
                suno_url_or_id=suno_song_url_or_id,
                api_endpoint=clean_ep,
                api_key=clean_key,
            )
            if fetched_lyr:
                eff_lyrics = _clean_suno_lyrics_str(fetched_lyr)
            if fetched_tags:
                eff_tags = _decode_unicode_escapes(fetched_tags)
            if (not src_path or not str(src_path).strip() or not src_path.exists()) and has_local_override:
                if resolved_folder_cand and resolved_folder_cand.exists() and resolved_folder_cand.is_dir():
                    audio_source_kind = 'folder'
                    audio_folder_resolved = resolved_folder_cand
                    src_path, folder_lyr, folder_tags, folder_title, used_clips = _build_folder_audio_source(
                        folder_path=resolved_folder_cand,
                        audio_folder_mode=audio_folder_mode,
                        audio_folder_clip_index=audio_folder_clip_index,
                        audio_folder_gap_sec=audio_folder_gap_sec,
                    )
                    audio_folder_files = [str(p.name) for p in used_clips]
                    if not song_title:
                        song_title = folder_title or resolved_folder_cand.name
                else:
                    src_path = _resolve_local_audio_path(local_audio_file, custom_audio_path)
                    if src_path and src_path.exists():
                        audio_source_kind = 'suno_url_plus_local_audio'
                        print(f'[EZ-SUNO-12] 🎵 Using local audio file "{src_path.name}" paired with Suno lyrics/tags ({song_title or "Suno Track"}).')
            if (not src_path or not str(src_path).strip() or not src_path.exists()) and allows_acestep_fallback and has_local_acestep_ckpt and (eff_lyrics or eff_tags):
                src_path, ace_lyr, ace_tags, ace_title = generate_or_outpaint_with_local_acestep(
                    song_style_tags=eff_tags,
                    lyrics_or_prompt=eff_lyrics,
                    target_duration_sec=acestep_req_dur,
                    instrumental_only=bool(instrumental_only),
                    seed=acestep_seed_hint,
                    acestep_checkpoint_hint=eff_acestep_ckpt,
                    acestep_lora_name=eff_acestep_lora,
                    acestep_lora_strength=eff_acestep_lora_str,
                )
                if src_path and src_path.exists():
                    audio_source_kind = 'acestep_1_5_fallback'
                    song_title = song_title or ace_title
    elif str(source_mode or '').startswith('Suno API') and not has_local_override:
        if not clean_key and not has_suno_link:
            if allows_acestep_fallback and has_local_acestep_ckpt:
                audio_source_kind = 'acestep_1_5_fallback'
                src_path, ace_lyr, ace_tags, song_title = generate_or_outpaint_with_local_acestep(
                    song_style_tags=eff_tags,
                    lyrics_or_prompt=eff_lyrics,
                    target_duration_sec=acestep_req_dur,
                    instrumental_only=bool(instrumental_only),
                    seed=acestep_seed_hint,
                    acestep_checkpoint_hint=eff_acestep_ckpt,
                    acestep_lora_name=eff_acestep_lora,
                    acestep_lora_strength=eff_acestep_lora_str,
                )
                if ace_lyr and not eff_lyrics:
                    eff_lyrics = ace_lyr
                if ace_tags and not eff_tags:
                    eff_tags = ace_tags
            else:
                if ref_video_bundle.get('active'):
                    return _return_clean_bypass(f"REF VIDEOS ACTIVE ({ref_video_bundle['count']} clips) // Native H3 Audio", ref_bundle_info=ref_video_bundle)
                print('[EZ-SUNO-12] ℹ️ No Suno API key or URL provided — auto-bypass active so native H3 audio is preserved.')
                return _return_clean_bypass('IDLE // No Suno API Key (Native H3 Audio Active)')
        else:
            audio_source_kind = 'suno_api'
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
            if (not src_path or not str(src_path).strip() or not src_path.exists()) and allows_acestep_fallback and has_local_acestep_ckpt:
                src_path, ace_lyr, ace_tags, ace_title = generate_or_outpaint_with_local_acestep(
                    song_style_tags=eff_tags,
                    lyrics_or_prompt=eff_lyrics,
                    target_duration_sec=acestep_req_dur,
                    instrumental_only=bool(instrumental_only),
                    seed=acestep_seed_hint,
                    acestep_checkpoint_hint=eff_acestep_ckpt,
                    acestep_lora_name=eff_acestep_lora,
                    acestep_lora_strength=eff_acestep_lora_str,
                )
                if src_path and src_path.exists():
                    audio_source_kind = 'acestep_1_5_fallback'
                    song_title = song_title or ace_title
    else:
        src_path = _resolve_local_audio_path(local_audio_file, custom_audio_path)
        emb_lyr, emb_tags, emb_title = _load_sidecar_or_embedded_lyrics(src_path)
        if emb_lyr and not eff_lyrics:
            eff_lyrics = emb_lyr
        if emb_tags and not eff_tags:
            eff_tags = emb_tags
        song_title = emb_title

    if not src_path or not str(src_path).strip() or not src_path.exists() or not src_path.is_file() or src_path.stat().st_size < 128:
        if ref_video_bundle.get('active'):
            print(f"[EZ-SUNO-12] 🎬 Multi-Reference Videos ({ref_video_bundle['count']} clips) loaded on cinematrix_bus without separate audio track.")
            return _return_clean_bypass(f"REF VIDEOS ACTIVE ({ref_video_bundle['count']} clips) // Native H3 Audio", ref_bundle_info=ref_video_bundle)
        if has_suno_link and bool(_LAST_SUNO_FETCH_STATE.get('blocked', False)):
            reason_code = str(_LAST_SUNO_FETCH_STATE.get('reason', 'suno_cdn_403_forbidden'))
            msg_blocked = (
                f"SUNO CDN 403 BLOCKED ({song_title or _LAST_SUNO_FETCH_STATE.get('song_uuid', '')}) — "
                "Download MP3/WAV from suno.com and select it in local_audio_file or custom_audio_path (lyrics & tags synced)."
            )
            print(f'[EZ-SUNO-12] ⚠️ {msg_blocked}')
            return _return_clean_bypass(
                msg_blocked,
                fetch_blocked=True,
                blocked_reason=reason_code,
                fetched_title=song_title,
                fetched_lyrics_txt=eff_lyrics,
                fetched_tags_txt=eff_tags,
            )
        print('[EZ-SUNO-12] ⚠️ No valid audio file or audio folder found for Suno [12] — auto-bypass active to preserve native H3 audio.')
        return _return_clean_bypass('IDLE // No Valid Audio Source (Native H3 Audio Active)')
    bus['suno_bypassed'] = False
    bpm_tag_hint_m = re.search(r'(\d{2,3})\s*bpm', str(eff_tags or ''), re.IGNORECASE)
    bpm_tag_hint = float(bpm_tag_hint_m.group(1)) if bpm_tag_hint_m else 0.0
    master_wav, waveform_32k, actual_dur, sr_32k = _decode_and_slice_audio_to_wav(
        source_path=src_path,
        start_offset_sec=start_offset_sec,
        target_duration_sec=target_dur,
        loop_to_target=bool((not lock_video_dur) and float(target_dur) <= 300.0),
        tail_extension_mode=eff_tail_ext_mode,
        bpm_hint=bpm_tag_hint,
        acestep_backend_mode=eff_acestep_mode,
        song_style_tags=eff_tags,
        lyrics_or_prompt=eff_lyrics,
        instrumental_only=bool(instrumental_only),
        acestep_checkpoint=eff_acestep_ckpt,
        acestep_lora_name=eff_acestep_lora,
        acestep_lora_strength=eff_acestep_lora_str,
    )
    has_vocal_title = 'vocal' in str(song_title or '').lower() and 'no vocal' not in str(song_title or '').lower()
    if has_vocal_title:
        eff_tags = re.sub(r'(?i),?\s*\bno\s+vocals?\b', '', eff_tags).strip(', ')
        if eff_lyrics.lower().startswith('[instrumental]'):
            eff_lyrics = ''
    perf_low_early = str(performance_mode or '').strip().lower()
    is_explicit_vocal_perf = perf_low_early.startswith(('lead_vocal_lipsync', 'spoken_word'))
    is_bgm_or_dance_perf = (
        perf_low_early.startswith(('cinematic_story_soundtrack', 'rhythm_and_dance'))
        or ('mood & pacing' in perf_low_early)
        or timeline_aud_mode.startswith(('sfx_speech_and_bgm_underlay', 'instrumental_bgm'))
        or bool(bus.get('bgm_underlay_mix_mode', False))
    )
    src_name_probe = f"{song_title or ''} {src_path.name if src_path else ''} {loc_file_str or ''}".lower()
    looks_like_ambient_or_bgm_file = bool(
        re.search(r'(?:^|[^a-z])(?:ambient|synth|bgm|instrumental|underscore|soundtrack|score|drone|pad|atmos|ost|loop|backing)(?:[^a-z]|$)', src_name_probe)
    ) and (not has_vocal_title) and (not is_explicit_vocal_perf)
    if not eff_lyrics and not bool(instrumental_only) and not is_bgm_or_dance_perf and not looks_like_ambient_or_bgm_file:
        transcribed_txt = _transcribe_audio_speech_to_text(master_wav)
        if transcribed_txt:
            eff_lyrics = transcribed_txt
            print(f'[EZ-SUNO-12] 🎙️ ASR Taligenkänning extraherade text: {eff_lyrics[:120]}...')
    is_inst_track = (
        bool(instrumental_only)
        or looks_like_ambient_or_bgm_file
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
    stems_32k = separate_vocal_and_instrumental_stems_dsp(waveform_32k, sr=int(sr_32k))
    # Auto_Detect safeguard: if no lyrics were found, no vocal title, and vocal stem dominance is low,
    # treat local ambient/synth files as instrumental BGM instead of vocal lip-sync.
    if perf_low_early.startswith('auto_detect') and (not eff_lyrics) and (not has_vocal_title) and float(stems_32k.get('vocal_dominance_ratio', 0.0) or 0.0) < 0.38:
        is_inst_track = True
    wants_lipsync_final = bool(analysis['wants_lipsync']) and (not is_inst_track) and (not is_bgm_or_dance_perf)
    viseme_env_4d = extract_4band_viseme_and_beat_envelope(
        waveform_32k,
        sr=int(sr_32k),
        fps=24.0,
        vocal_waveform_32k=stems_32k['vocal_stem_32k'] if wants_lipsync_final else None,
    )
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
    prompt_inj_final = str(analysis['prompt_injection'])
    if ref_video_bundle.get('active') and ref_video_bundle.get('prompt_directive'):
        prompt_inj_final = f"{prompt_inj_final}\n{ref_video_bundle['prompt_directive']}"
    eff_revoice_mode = str(revoice_mode or REVOICE_MODES[0]).strip()
    revoice_swap_active = not eff_revoice_mode.lower().startswith('off')
    resolved_sound_pack_audio = None
    if revoice_swap_active or has_explicit_sp_12:
        resolved_sound_pack_audio = load_sound_pack_reference_audio(
            sound_pack_name=str(sound_pack_name or ''),
            direct_audio=sound_pack_audio,
            target_sr=int(sr_32k),
        )
        prompt_inj_final = build_prompt_sound_pack_directive(
            base_prompt=prompt_inj_final,
            sound_pack_name=str(sound_pack_name or ''),
            has_ref_audio_1=bool(isinstance(resolved_sound_pack_audio, dict) and isinstance(resolved_sound_pack_audio.get('waveform'), torch.Tensor)),
            revoice_mode=eff_revoice_mode,
        )
    try:
        eff_bgm_vol_db = float(-14.0 if bgm_underlay_volume_db is None or str(bgm_underlay_volume_db).strip() == '' else bgm_underlay_volume_db)
    except Exception:
        eff_bgm_vol_db = -14.0
    eff_bgm_vol_db = round(max(-42.0, min(-3.0, eff_bgm_vol_db)), 2)
    meta_sig_hash = hashlib.md5(f'{str(lyrics_or_prompt or "").strip()}|{str(song_style_tags or "").strip()}|{performance_mode}|{eff_mv_mode}|{int(has_bus_ref)}|{resolved_gen_m[:3].upper()}|{loc_folder_str}|{audio_folder_mode}|{audio_folder_clip_index}|{float(audio_folder_gap_sec or 0.35):.2f}|{ref_video_1}|{ref_video_2}|{ref_video_3}|{ref_video_4}|{ref_video_paths}|{ref_video_combine_mode}|{float(ref_video_motion_strength or 0.65):.2f}|{eff_revoice_mode}|{sound_pack_name}|{float(revoice_timbre_strength or 0.96):.2f}|{eff_bgm_vol_db:.2f}|{eff_acestep_mode}|{eff_tail_ext_mode}|{eff_acestep_ckpt}|{eff_acestep_lora}|{eff_acestep_lora_str:.2f}'.encode('utf-8')).hexdigest()[:10]
    suno_packet = {
        'active': True,
        'suno_wired_active': True,
        'source_mode': str(source_mode),
        'acestep_backend_mode': eff_acestep_mode,
        'acestep_checkpoint': eff_acestep_ckpt,
        'acestep_lora_name': eff_acestep_lora,
        'acestep_lora_strength': eff_acestep_lora_str,
        'tail_extension_mode': eff_tail_ext_mode,
        'audio_source_kind': str(audio_source_kind),
        'audio_folder_path': str(audio_folder_resolved) if audio_source_kind == 'folder' else '',
        'audio_folder_mode': str(audio_folder_mode) if audio_source_kind == 'folder' else '',
        'audio_folder_clip_count': len(audio_folder_files),
        'audio_folder_files': list(audio_folder_files),
        'revoice_mode': eff_revoice_mode,
        'revoice_timbre_swap_active': bool(revoice_swap_active),
        'revoice_timbre_strength': float(max(0.0, min(1.0, float(revoice_timbre_strength or 0.96)))),
        'sound_pack_name': str(sound_pack_name or ''),
        'sound_pack_ref_audio': resolved_sound_pack_audio,
        'bgm_underlay_volume_db': eff_bgm_vol_db,
        'reference_videos': {
            'active': bool(ref_video_bundle.get('active', False)),
            'count': int(ref_video_bundle.get('count', 0) or 0),
            'sources': list(ref_video_bundle.get('sources', []) or []),
            'paths': list(ref_video_bundle.get('paths', []) or []),
            'clip_spans': list(ref_video_bundle.get('clip_spans', []) or []),
            'combine_mode': str(ref_video_bundle.get('combine_mode', '')),
            'motion_strength': float(ref_video_bundle.get('motion_strength', 0.65)),
            'total_frames': int(ref_video_bundle.get('total_frames', 0) or 0),
        },
        'performance_mode': str(eff_perf_mode),
        'duration_sync_mode': sync_mode_str,
        'lyrics_to_mv_prompt_mode': eff_mv_mode,
        'lock_video_duration': bool(lock_video_dur),
        'wants_lipsync': wants_lipsync_final,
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
        'prompt_injection': prompt_inj_final,
        'auto_scene_prompt': str(compiled_mv_prompt or analysis['auto_scene_prompt']),
        'audio_modality': str(analysis['audio_modality']),
        'voice_profile': str(analysis['voice_profile']),
        'master_wav_path': str(master_wav),
        'source_audio_path': str(src_path) if src_path else '',
        'waveform_32k': waveform_32k,
        'vocal_stem_32k': stems_32k['vocal_stem_32k'],
        'instrumental_stem_32k': stems_32k['instrumental_stem_32k'],
        'vocal_dominance_ratio': float(stems_32k['vocal_dominance_ratio']),
        'viseme_envelope_4d': viseme_env_4d,
        'sample_rate_32k': int(sr_32k),
        'duration_sec': round(float(actual_dur), 2),
        'start_offset_sec': float(start_offset_sec or 0.0),
        'audio_hash': hashlib.md5(f'{master_wav}|{compiled_mv_prompt}|{ref_video_bundle.get("total_frames", 0)}|{eff_revoice_mode}|{sound_pack_name}|{eff_tail_ext_mode}'.encode('utf-8')).hexdigest()[:12],
        'request_signature': f'{source_mode}|{str(suno_song_url_or_id or "").strip()}|{loc_file_str}|{cust_path_str}|{bool(instrumental_only)}|{meta_sig_hash}',
    }
    _ACTIVE_SUNO_SESSION_CACHE['packet'] = dict(suno_packet)
    bus['suno_music_studio'] = suno_packet
    bus['revoice_timbre_swap_active'] = bool(revoice_swap_active)
    if resolved_sound_pack_audio is not None:
        bus['sound_pack_ref_audio'] = resolved_sound_pack_audio
    bus['suno_wired_active'] = True
    cur_bus_aud_low = str(bus.get('audio_soundtrack_mode', '') or '').strip().lower()
    if (cur_bus_aud_low.startswith(('sfx_only', 'sfx_and_speech')) or 'no_music' in cur_bus_aud_low) and not cur_bus_aud_low.startswith('sfx_speech_and_bgm_underlay'):
        bus['audio_soundtrack_mode'] = 'auto_from_prompt_or_suno (Auto from Prompt / Suno [12])'
    if lock_video_dur:
        bus['duration_seconds'] = round(float(actual_dur), 2)
        bus['master_duration'] = f'{int(round(actual_dur))}-second'
    comfy_audio = {
        'waveform': waveform_32k,
        'sample_rate': int(sr_32k),
        'ez_audio_origin': 'suno_12',
        'suno_performance_mode': str(eff_perf_mode),
        'suno_instrumental_only': bool(is_inst_track),
        'suno_source_name': str(song_title or (src_path.name if src_path and src_path.name else master_wav.name)),
        'bgm_underlay_volume_db': float(eff_bgm_vol_db),
    }
    eff_audio_path_str = str(src_path) if (src_path and src_path.exists() and src_path.is_file()) else (str(master_wav) if (master_wav and master_wav.exists()) else '')
    ui_meta = {
        'active': True,
        'filename': master_wav.name,
        'audio_path': eff_audio_path_str,
        'source_audio_path': str(src_path) if (src_path and src_path.exists() and src_path.is_file()) else '',
        'master_wav_path': str(master_wav) if (master_wav and master_wav.exists()) else '',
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
        'audio_source_kind': str(audio_source_kind),
        'audio_folder_clip_count': len(audio_folder_files),
        'ref_video_count': int(ref_video_bundle.get('count', 0) or 0),
        'ref_video_names': list(ref_video_bundle.get('sources', []) or []),
    }
    return (comfy_audio, prompt_inj_final, str(eff_lyrics or analysis['auto_scene_prompt']), float(analysis['bpm']), bus, ui_meta)


def register_suno_promptserver_routes() -> None:
    try:
        import asyncio
        from aiohttp import web
        from server import PromptServer
        if getattr(PromptServer, 'instance', None) is None:
            return
        _this_is_freemium = bool(_is_freemium_edition_runtime())
        if not _this_is_freemium:
            setattr(PromptServer.instance, '_ez_cinematrix_pro_runtime_loaded', True)
        _existing_owner = str(getattr(PromptServer.instance, '_ez_suno_routes_owner', '') or '').strip().lower()
        _already_bound = bool(getattr(PromptServer.instance, '_ez_suno_routes_bound', False))
        if _already_bound:
            if _this_is_freemium or _existing_owner == 'pro':
                return
            try:
                _route_items = getattr(PromptServer.instance.routes, '_items', None)
                if isinstance(_route_items, list):
                    _route_items[:] = [
                        _it for _it in _route_items
                        if not str(getattr(_it, 'path', '') or '').startswith(('/ez_cinematrix/suno/', '/ez_cinematrix/media/'))
                    ]
            except Exception:
                pass
        PromptServer.instance._ez_suno_routes_bound = True
        setattr(PromptServer.instance, '_ez_suno_routes_owner', 'freemium' if _this_is_freemium else 'pro')

        def _resolve_ez12_route_is_freemium(req_ed: str) -> bool:
            if str(req_ed or '').strip().lower() == 'freemium':
                return True
            if bool(getattr(PromptServer.instance, '_ez_cinematrix_pro_runtime_loaded', False)):
                return False
            return bool(_is_freemium_edition_runtime())

        @PromptServer.instance.routes.post('/ez_cinematrix/suno/fetch_meta')
        async def _ez_suno_fetch_meta(request):
            try:
                body = await request.json()
                url_or_id = str(body.get('suno_song_url_or_id') or '').strip()
                if not url_or_id:
                    return web.json_response({'status': 'empty', 'tags': '', 'lyrics': '', 'title': ''})
                src_p, lyr, tags, title = await asyncio.to_thread(_fetch_suno_song_by_url_or_id, url_or_id)
                preview_filename = ''
                preview_wav_path = ''
                preview_dur = 20.0
                if src_p and str(src_p).strip() and src_p.exists() and src_p.is_file():
                    try:
                        p_wav, _, p_dur, _ = await asyncio.to_thread(_decode_and_slice_audio_to_wav, src_p, 0.0, 45.0)
                        if p_wav and p_wav.exists():
                            preview_filename = str(p_wav.name)
                            preview_wav_path = str(p_wav)
                            preview_dur = round(float(p_dur or 20.0), 2)
                    except Exception:
                        preview_filename = ''
                        preview_wav_path = ''
                resolved_src_path = str(src_p) if (src_p and src_p.exists() and src_p.is_file()) else ''
                return web.json_response({
                    'status': 'ok',
                    'title': str(title or ''),
                    'tags': str(tags or ''),
                    'lyrics': _clean_suno_lyrics_str(lyr),
                    'cached_file': str(src_p.name) if src_p and src_p.name else '',
                    'audio_path': resolved_src_path or preview_wav_path,
                    'source_audio_path': resolved_src_path,
                    'master_wav_path': preview_wav_path,
                    'filename': preview_filename,
                    'type': 'temp',
                    'duration_sec': preview_dur,
                    'suno_fetch_blocked': bool(_LAST_SUNO_FETCH_STATE.get('blocked', False)) and not bool(preview_filename),
                    'suno_fetch_reason': str(_LAST_SUNO_FETCH_STATE.get('reason', '') or ''),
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

        @PromptServer.instance.routes.post('/ez_cinematrix/media/fetch_url')
        async def _ez_media_fetch_url(request):
            try:
                body = await request.json()
                raw_url = str(body.get('media_url') or body.get('url') or body.get('suno_song_url_or_id') or '').strip()
                s_sec = float(body.get('start_sec') if body.get('start_sec') is not None else (body.get('start_offset_sec') or 0.0))
                dur_s = float(body.get('duration_sec') or body.get('custom_duration_sec') or 15.0)
                inc_vid = bool(body.get('include_video_slot5', body.get('include_video', False)))
                rem_sb = body.get('remove_sponsorblock')
                auth_m = body.get('auth_mode')
                auth_b = body.get('browser_name')
                req_ed = str(body.get('edition') or '').strip().lower()
                eff_free = _resolve_ez12_route_is_freemium(req_ed)
                res = await asyncio.to_thread(
                    _fetch_youtube_or_media_url_ez12,
                    raw_url, s_sec, dur_s, inc_vid, eff_free, rem_sb, auth_m, auth_b, None,
                )
                st = 403 if res.get('pro_required') else (200 if res.get('ok') else 400)
                return web.json_response(res, status=st)
            except Exception as exc:
                return web.json_response({'ok': False, 'error': str(exc)}, status=500)

        @PromptServer.instance.routes.post('/ez_cinematrix/media/upload_capture')
        async def _ez_media_upload_capture(request):
            try:
                kind = str(request.query.get('kind') or 'microphone').strip().lower()
                fname = str(request.query.get('filename') or f'{kind}.webm').strip()
                req_ed = str(request.query.get('edition') or '').strip().lower()
                ctype = str(request.headers.get('Content-Type') or '').lower()
                if 'multipart/form-data' in ctype:
                    post_d = await request.post()
                    f_field = post_d.get('file')
                    raw_b = f_field.file.read() if (f_field is not None and hasattr(f_field, 'file')) else b''
                    fname = str(getattr(f_field, 'filename', fname) or fname)
                    kind = str(post_d.get('capture_kind') or kind).strip().lower()
                    req_ed = str(post_d.get('edition') or req_ed).strip().lower()
                else:
                    raw_b = await request.read()
                eff_free = _resolve_ez12_route_is_freemium(req_ed)
                res = await asyncio.to_thread(_save_ez12_live_capture_bytes, raw_b, fname, kind, eff_free)
                if res.get('ok'):
                    res.setdefault('audio_rel_path', res.get('rel_audio_file', ''))
                    res.setdefault('slot5_rel_path', res.get('rel_video_file', ''))
                st_code = 403 if res.get('pro_required') else (200 if res.get('ok') else 400)
                return web.json_response(res, status=st_code)
            except Exception as exc:
                return web.json_response({'ok': False, 'error': str(exc)}, status=500)

        @PromptServer.instance.routes.get('/ez_cinematrix/media/list_shared')
        async def _ez_media_list_shared(request):
            try:
                req_ed = str(request.query.get('edition') or '').strip().lower()
                free_flag = _resolve_ez12_route_is_freemium(req_ed)
                lib_root = _resolve_ez12_shared_media_root(is_freemium=free_flag)
                def _list_sub(sub_n, exts):
                    d = lib_root / sub_n
                    if not d.is_dir():
                        return []
                    items = []
                    for fp in sorted(d.iterdir(), key=lambda x: x.stat().st_mtime if x.is_file() else 0.0, reverse=True)[:40]:
                        if fp.is_file() and fp.suffix.lower() in exts:
                            items.append({
                                'name': fp.name,
                                'filename': fp.name,
                                'abs_path': str(fp),
                                'rel_path': f'{lib_root.name}/{sub_n}/{fp.name}',
                                'size_kb': round(fp.stat().st_size / 1024.0, 1),
                            })
                    return items
                return web.json_response({
                    'ok': True,
                    'is_freemium': free_flag,
                    'freemium_max_sec': _EZ12_FREEMIUM_MAX_CLIP_SEC,
                    'library_root': str(lib_root),
                    'audio': _list_sub('audio', _AUDIO_EXTS),
                    'motion_5s': [] if free_flag else _list_sub('motion_5s', _VIDEO_EXTS),
                    'keyframes': [] if free_flag else _list_sub('keyframes', {'.png', '.jpg', '.jpeg', '.webp'}),
                })
            except Exception as exc:
                return web.json_response({'ok': False, 'error': str(exc)}, status=500)

        @PromptServer.instance.routes.get('/ez_cinematrix/media/yt_auth_config')
        async def _ez_media_get_yt_auth(request):
            try:
                req_ed = str(request.query.get('edition') or '').strip().lower()
                free_flag = _resolve_ez12_route_is_freemium(req_ed)
                prof = _load_ez12_yt_auth_profile()
                return web.json_response({
                    'ok': True,
                    'is_freemium': free_flag,
                    'auth_mode': 'none' if free_flag else prof.get('auth_mode', 'none'),
                    'browser_name': prof.get('browser_name', 'chrome'),
                    'has_cookies_file': False if free_flag else bool(prof.get('has_cookies_file')),
                    'remove_sponsorblock': bool(prof.get('remove_sponsorblock', True)),
                    'sponsorblock_categories': _EZ12_SPONSORBLOCK_CATS,
                    'ytdlp_available': bool(_find_ytdlp_cmd_ez12()),
                    'ffmpeg_available': bool(_find_ffmpeg_bin_ez12()),
                })
            except Exception as exc:
                return web.json_response({'ok': False, 'error': str(exc)}, status=500)

        @PromptServer.instance.routes.post('/ez_cinematrix/media/install_ytdlp')
        async def _ez_media_install_ytdlp(request):
            try:
                res = await asyncio.to_thread(_install_or_upgrade_ytdlp_ez12, True)
                st = 409 if res.get('busy') else (200 if res.get('ok') else 500)
                return web.json_response(res, status=st)
            except Exception as exc:
                return web.json_response({'ok': False, 'error': str(exc)}, status=500)

        @PromptServer.instance.routes.post('/ez_cinematrix/media/yt_auth_config')
        async def _ez_media_set_yt_auth(request):
            try:
                body = await request.json()
                req_ed = str(body.get('edition') or '').strip().lower()
                free_flag = _resolve_ez12_route_is_freemium(req_ed)
                res = await asyncio.to_thread(
                    _save_ez12_yt_auth_profile,
                    str(body.get('auth_mode') or 'none'),
                    str(body.get('browser_name') or 'chrome'),
                    str(body.get('cookies_txt_path') or ''),
                    bool(body.get('remove_sponsorblock', True)),
                    free_flag,
                )
                st = 403 if res.get('pro_required') else (200 if res.get('ok') else 400)
                return web.json_response(res, status=st)
            except Exception as exc:
                return web.json_response({'ok': False, 'error': str(exc)}, status=500)

        @PromptServer.instance.routes.post('/ez_cinematrix/media/upload_cookies')
        async def _ez_media_upload_cookies(request):
            try:
                req_ed = str(request.query.get('edition') or '').strip().lower()
                ctype = str(request.headers.get('Content-Type') or '').lower()
                if 'multipart/form-data' in ctype:
                    post_d = await request.post()
                    f_field = post_d.get('file')
                    raw_b = f_field.file.read() if (f_field is not None and hasattr(f_field, 'file')) else b''
                    req_ed = str(post_d.get('edition') or req_ed).strip().lower()
                else:
                    raw_b = await request.read()
                free_flag = _resolve_ez12_route_is_freemium(req_ed)
                res = await asyncio.to_thread(_save_ez12_uploaded_cookies_bytes, raw_b, free_flag)
                st = 403 if res.get('pro_required') else (200 if res.get('ok') else 400)
                return web.json_response(res, status=st)
            except Exception as exc:
                return web.json_response({'ok': False, 'error': str(exc)}, status=500)
    except Exception as _ez_diag_err:
        _ez_diag_warn('register_suno_promptserver_routes:4579', _ez_diag_err)


register_suno_promptserver_routes()

