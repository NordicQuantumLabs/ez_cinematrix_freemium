# -*- coding: utf-8 -*-
"""
EZ Cinematrix Suite — ComfyUI About Page Installed Model Version Registry.

Scans locally installed ComfyUI models (diffusion_models, unet, checkpoints,
text_encoders, vae, refmods) plus EZ Cinematrix Suite edition/version and
exposes live JSON badge descriptors via PromptServer at:
  - GET /ez_cinematrix/about_versions
  - GET /api/ez_cinematrix/about_versions

Consumed by `web/js/ez_cinematrix_about_badges.js` which registers
`aboutPageBadges` in ComfyUI Settings -> About (matching DaSiWa Nodes).
"""

import importlib.util
import json
import os
import re
import struct
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

_ABOUT_CACHE = {
    'ts': 0.0,
    'payload': None,
}
_ABOUT_CACHE_TTL_SEC = 15.0

_UPDATE_CACHE = {
    'ts': 0.0,
    'key': '',
    'payload': None,
}
_UPDATE_CACHE_TTL_SEC = 1800.0

_EZ_SUITE_REPO_URL = 'https://github.com/NordicQuantumLabs/ez_cinematrix_freemium'
_EZ_STOREFRONT_RELEASES_URL = 'https://nordicquantumlabs.com/#vault'
_EZ_EDGE_UPDATE_URL = 'https://releases.nordicquantumlabs.com/releases/update-check'
_EZ_EDGE_PRO_FALLBACK_URL = 'https://releases.nordicquantumlabs.com/pro/latest-release'
_EZ_GITHUB_FREEMIUM_LATEST_URL = 'https://api.github.com/repos/NordicQuantumLabs/ez_cinematrix_freemium/releases/latest'

_INTERNAL_BUILD_MASTER_KEYS = frozenset({
    'EZ-T4-PRO-RELEASE-MASTER',
    'EZ-MASTER-SOVEREIGN-ARCHITECT-0001',
})

_MODEL_VERSION_RE = re.compile(
    r'(?:^|[\s_\-\.])(v\d+(?:\.\d+)*(?:[a-z]{0,3}\d*)?|r\d+|step\d+|fp8|bf16|fp16|int8|nvfp4|awq|5b|9b|32b|4b)(?:$|[\s_\-\.])',
    re.IGNORECASE,
)


def _read_suite_version_from_pyproject(suite_root: Path) -> str:
    try:
        for cand in (suite_root / 'pyproject.toml', suite_root.parent / 'pyproject.toml'):
            if cand.is_file():
                txt = cand.read_text(encoding='utf-8', errors='ignore')
                m = re.search(r'(?m)^\s*version\s*=\s*["\']([^"\']+)["\']', txt)
                if m:
                    return str(m.group(1)).strip()
    except Exception:
        pass
    return ''


def parse_ez_semver_tuple(ver_str: str) -> tuple:
    m = re.search(r'(\d+)\.(\d+)\.(\d+)', str(ver_str or ''))
    if not m:
        return (0, 0, 0)
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)))


def format_ez_semver_string(ver_str: str) -> str:
    tup = parse_ez_semver_tuple(ver_str)
    if tup == (0, 0, 0):
        return ''
    return f'{tup[0]}.{tup[1]}.{tup[2]}'


def is_remote_version_newer(installed_ver: str, remote_ver: str) -> bool:
    inst_t = parse_ez_semver_tuple(installed_ver)
    rem_t = parse_ez_semver_tuple(remote_ver)
    if inst_t == (0, 0, 0) or rem_t == (0, 0, 0):
        return False
    return rem_t > inst_t


def _is_update_check_disabled() -> bool:
    raw = str(os.environ.get('EZ_DISABLE_UPDATE_CHECK', '') or '').strip().lower()
    return raw in ('1', 'true', 'yes', 'on')


def _extract_local_pro_license_key(suite_root: Path, suite_tier: str) -> str:
    """
    GDPR Art. 5.1(c) & Art. 6.1(b) Strict Minimization:
    - Returns '' immediately for FREEMIUM Open-Core (100% anonymous version checks).
    - For PRO, extracts ONLY the contractual EZ-* license token (never email, name,
      hostname, OS username, IP, or hardware fingerprint) from EZ_LICENSE_KEY,
      ez_online_license.json, or personalized signature.enc, skipping internal build
      master placeholder tokens.
    """
    if 'PRO' not in str(suite_tier or '').strip().upper():
        return ''
    env_key = str(os.environ.get('EZ_LICENSE_KEY', '') or '').strip().upper()
    if env_key.startswith('EZ-') and env_key not in _INTERNAL_BUILD_MASTER_KEYS:
        return env_key
    try:
        root_p = Path(suite_root).resolve() if suite_root is not None else Path(__file__).resolve().parent.parent
        search_dirs = (root_p, root_p.parent)

        # 1. Check persisted online PRO activation file (ez_online_license.json) first
        # so real customer seats are never shadowed by the generic build signature.enc.
        for cand_dir in search_dirs:
            online_p = cand_dir / 'ez_online_license.json'
            if not online_p.is_file():
                continue
            try:
                raw_online = json.loads(online_p.read_text(encoding='utf-8'))
                rec_obj = raw_online.get('record') if isinstance(raw_online, dict) and isinstance(raw_online.get('record'), dict) else raw_online
                if isinstance(rec_obj, dict):
                    cand_key = str(rec_obj.get('license_key', '') or '').strip().upper()
                    if cand_key.startswith('EZ-') and cand_key not in _INTERNAL_BUILD_MASTER_KEYS:
                        return cand_key
            except Exception:
                pass

        # 2. Fallback to guardian verification (handles personalized offline signature.enc & online cache)
        has_any_license_file = any(
            (cand / 'signature.enc').is_file() or (cand / 'ez_online_license.json').is_file()
            for cand in search_dirs
        )
        if not has_any_license_file:
            return ''
        guardian_candidates = (
            root_p / 'ez_client_guardian.py',
            root_p / 'EZ_ENGINES' / 'ez_client_guardian.py',
            root_p.parent / 'ez_client_guardian.py',
            root_p.parent.parent / 'EZ_LICENSE' / 'ez_client_guardian.py',
        )
        for g_path in guardian_candidates:
            if not g_path.is_file():
                continue
            spec = importlib.util.spec_from_file_location('_ez_client_guardian_upd', str(g_path))
            if spec is None or spec.loader is None:
                continue
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            g_cls = getattr(mod, 'EZClientRuntimeGuardian', None)
            if g_cls is None:
                continue
            status = g_cls(engine_dir=root_p).verify_license_status(requested_tier=1)
            if isinstance(status, dict) and status.get('valid'):
                lic_key = str(status.get('license_key', '') or '').strip().upper()
                if lic_key.startswith('EZ-') and lic_key not in _INTERNAL_BUILD_MASTER_KEYS:
                    return lic_key
            break
    except Exception:
        pass
    return ''


def _default_http_get_json(url: str, headers: dict = None, timeout_sec: float = 3.0) -> dict:
    req_headers = {
        'Accept': 'application/json',
        'User-Agent': 'EZ-Cinematrix-Suite-UpdateCheck/1.0',
    }
    if isinstance(headers, dict):
        for hk, hv in headers.items():
            if hk and hv is not None and str(hv).strip():
                req_headers[str(hk)] = str(hv).strip()
    req = urllib.request.Request(url, headers=req_headers, method='GET')
    with urllib.request.urlopen(req, timeout=float(timeout_sec)) as resp:
        raw = resp.read().decode('utf-8', errors='ignore')
        data = json.loads(raw)
        return data if isinstance(data, dict) else {}


def check_ez_suite_update_status(
    suite_version: str = 'v3.12.12 PRO',
    suite_tier: str = 'PRO',
    suite_root: Path = None,
    force_refresh: bool = False,
    http_get_json=None,
) -> dict:
    """
    Non-blocking GDPR/LEK-compliant release update checker:
    - Honors EZ_DISABLE_UPDATE_CHECK=1 with zero network activity.
    - FREEMIUM mode sends zero license/device/user identifiers.
    - PRO mode sends only X-EZ-Installed-Version and (if personalized) X-EZ-License-Key
      to verify update-window entitlement and mark the contractual seat as tested in ComfyUI.
    """
    root_p = Path(suite_root) if suite_root is not None else Path(__file__).resolve().parent.parent
    edition = 'PRO' if 'PRO' in str(suite_tier or '').upper() else 'FREEMIUM'
    pyproj_ver = _read_suite_version_from_pyproject(root_p)
    installed_semver = format_ez_semver_string(pyproj_ver) or format_ez_semver_string(suite_version) or '0.0.0'
    default_dl_url = _EZ_STOREFRONT_RELEASES_URL if edition == 'PRO' else f'{_EZ_SUITE_REPO_URL}/releases/latest'

    if _is_update_check_disabled():
        return {
            'status': 'disabled',
            'edition': edition,
            'installed_version': installed_semver,
            'latest_version': installed_semver,
            'update_available': False,
            'update_check_disabled': True,
            'entitled': True,
            'download_url': default_dl_url,
            'published_at_utc': '',
            'changelog_summary': [],
            'release_notes_summary': '',
            'privacy_mode': 'OPT_OUT_ZERO_NETWORK',
        }

    cache_key = f'{edition}:{installed_semver}'
    now_t = time.time()
    if (
        not force_refresh
        and http_get_json is None
        and _UPDATE_CACHE['payload'] is not None
        and _UPDATE_CACHE['key'] == cache_key
        and (now_t - float(_UPDATE_CACHE['ts'])) < _UPDATE_CACHE_TTL_SEC
    ):
        return _UPDATE_CACHE['payload']

    fetcher = http_get_json if callable(http_get_json) else _default_http_get_json
    pro_key = _extract_local_pro_license_key(root_p, edition) if edition == 'PRO' else ''

    req_headers = {}
    if edition == 'PRO':
        req_headers['X-EZ-Installed-Version'] = installed_semver
        if pro_key:
            req_headers['X-EZ-License-Key'] = pro_key

    query_qs = urllib.parse.urlencode({
        'edition': edition,
        'installed_version': installed_semver,
    })
    primary_url = f'{_EZ_EDGE_UPDATE_URL}?{query_qs}'

    remote_data = {}
    source_used = 'cloudflare_edge'
    try:
        remote_data = fetcher(primary_url, req_headers, 3.0) or {}
    except Exception:
        remote_data = {}

    if not remote_data or not (remote_data.get('latest_version') or remote_data.get('tag_name')):
        fallback_url = _EZ_EDGE_PRO_FALLBACK_URL if edition == 'PRO' else _EZ_GITHUB_FREEMIUM_LATEST_URL
        source_used = 'edge_pro_fallback' if edition == 'PRO' else 'github_releases_fallback'
        try:
            remote_data = fetcher(fallback_url, {}, 3.0) or {}
        except Exception:
            remote_data = {}

    latest_raw = str(
        remote_data.get('latest_version')
        or remote_data.get('version')
        or remote_data.get('tag_name')
        or ''
    ).strip()
    latest_semver = format_ez_semver_string(latest_raw)

    if not latest_semver:
        offline_payload = {
            'status': 'offline',
            'edition': edition,
            'installed_version': installed_semver,
            'latest_version': installed_semver,
            'update_available': False,
            'update_check_disabled': False,
            'entitled': True,
            'download_url': default_dl_url,
            'published_at_utc': '',
            'changelog_summary': [],
            'release_notes_summary': '',
            'privacy_mode': 'PRO_CONTRACT_MINIMIZED' if (edition == 'PRO' and pro_key) else 'ANONYMOUS_ZERO_ID',
        }
        if http_get_json is None:
            _UPDATE_CACHE['ts'] = now_t
            _UPDATE_CACHE['key'] = cache_key
            _UPDATE_CACHE['payload'] = offline_payload
        return offline_payload

    newer_flag = is_remote_version_newer(installed_semver, latest_semver)
    entitled_flag = bool(remote_data.get('entitled', True))
    dl_url = str(
        remote_data.get('download_url')
        or remote_data.get('html_url')
        or default_dl_url
    ).strip() or default_dl_url
    raw_changelog = remote_data.get('changelog_summary')
    changelog_items = []
    if isinstance(raw_changelog, list):
        for item in raw_changelog[:6]:
            txt = str(item or '').strip()[:240]
            if txt:
                changelog_items.append(txt)
    notes_summary = str(
        remote_data.get('release_notes_summary')
        or (changelog_items[0] if changelog_items else '')
        or remote_data.get('name')
        or ''
    ).strip()[:240]
    published_at_utc = str(
        remote_data.get('published_at_utc')
        or remote_data.get('published_at')
        or ''
    ).strip()[:48]

    result_payload = {
        'status': 'ok',
        'source': source_used,
        'edition': edition,
        'installed_version': installed_semver,
        'latest_version': latest_semver,
        'update_available': bool(newer_flag),
        'update_check_disabled': False,
        'entitled': entitled_flag,
        'activation_recorded': bool(remote_data.get('activation_recorded', False)),
        'download_url': dl_url,
        'published_at_utc': published_at_utc,
        'changelog_summary': changelog_items,
        'release_notes_summary': notes_summary,
        'privacy_mode': 'PRO_CONTRACT_MINIMIZED' if (edition == 'PRO' and pro_key) else 'ANONYMOUS_ZERO_ID',
    }
    if http_get_json is None:
        _UPDATE_CACHE['ts'] = now_t
        _UPDATE_CACHE['key'] = cache_key
        _UPDATE_CACHE['payload'] = result_payload
    return result_payload


def _read_safetensors_meta_fast(fpath: Path) -> dict:
    if not fpath.is_file() or fpath.suffix.lower() not in ('.safetensors', '.sft'):
        return {}
    try:
        st = fpath.stat()
        if st.st_size < 16:
            return {}
        with open(fpath, 'rb') as fh:
            h_len = struct.unpack('<Q', fh.read(8))[0]
            if h_len <= 0 or h_len > 64 * 1024 * 1024 or (8 + h_len > st.st_size):
                return {}
            hdr = json.loads(fh.read(h_len).decode('utf-8', errors='ignore'))
        if not isinstance(hdr, dict):
            return {}
        meta = hdr.get('__metadata__')
        t_keys = [k for k in hdr.keys() if k != '__metadata__']
        return {
            'meta': meta if isinstance(meta, dict) else {},
            'keys_sample': t_keys[:160],
            'all_keys_len': len(t_keys),
            'has_anima': any('llm_adapter.' in k for k in t_keys),
            'has_moss': any(
                ('shared_block_modulation' in k or 'video_head_modulation' in k or 'proj.ffn_up_gate' in k)
                for k in t_keys
            ),
            'has_h3_core': any(('condition_proj.' in k or 'vid_in.' in k or 'joint_blocks.' in k) for k in t_keys),
            'has_h3_audio': any(('audio_in.' in k or 'audio_out.' in k or 'audio_blocks.' in k) for k in t_keys),
        }
    except Exception:
        return {}


def _extract_version_tag_from_name_and_meta(fname: str, meta: dict) -> str:
    if isinstance(meta, dict):
        for mk in ('modelspec.version', 'ez_model_version', 'version', 'ss_base_model_version', 'modelspec.title'):
            mv = str(meta.get(mk, '') or '').strip()
            if mv and len(mv) <= 40:
                m_ver = re.search(r'(v\d+(?:\.\d+)*(?:[a-z0-9\-]*)?)', mv, re.IGNORECASE)
                if m_ver:
                    return m_ver.group(1)
    stem = Path(str(fname or '')).stem
    m_v = re.search(r'(?:^|[_\-\.\s])(v\d+(?:\.\d+)*(?:[a-z]{0,3}\d*)?)(?:$|[_\-\.\s])', stem, re.IGNORECASE)
    if m_v:
        return m_v.group(1)
    tags = []
    low = stem.lower()
    for tok, disp in (
        ('nvfp4', 'NVFP4'),
        ('int8', 'INT8'),
        ('fp8', 'FP8'),
        ('bf16', 'BF16'),
        ('fp16', 'FP16'),
        ('gguf', 'GGUF'),
    ):
        if tok in low:
            tags.append(disp)
            break
    return tags[0] if tags else 'Installed'


def _classify_installed_model_family(rel_name: str, folder_cat: str, header_info: dict = None) -> tuple:
    """
    Returns (family_key, display_family, icon_name) or (None, None, None) if ignored.
    """
    info = header_info if isinstance(header_info, dict) else {}
    low = str(rel_name or '').replace('\\', '/').lower()
    base = os.path.basename(low)
    if any(skip in base for skip in ('_ez_fp8_e4m3fn_cache', '_ez_fp16_vae_cache', '_ez_hadamard_v2')):
        return (None, None, None)

    if folder_cat == 'refmods':
        return ('h3_refmods', 'MiniMax-H3 RefMods', 'icon-[lucide--fingerprint]')

    if folder_cat in ('diffusion_models', 'unet', 'checkpoints', 'unet_gguf'):
        _is_anima_nm = ('animatediff' not in low and 'inanime' not in low) and bool(re.search(r'(?:^|[/\s_\-.])anima(?:[/\s_\-.]|$|v\d|\d)', low) or 'circlestone' in low)
        if info.get('has_anima') or _is_anima_nm:
            return ('anima', 'Anima', 'icon-[lucide--sparkles]')
        if info.get('has_moss') or any(k in low for k in ('moss_image', 'moss-image', 'mossimage', 'moss_5b', 'moss-5b', '/moss/')):
            return ('moss_image', 'MOSS-Image', 'icon-[lucide--sparkles]')
        is_h3_img_name = ('minimax' in low or 'h3' in low) and ('image' in low) and not any(v in low for v in ('fl2va', 'ref2va', 'i2va', 'video'))
        if (info.get('has_h3_core') and not info.get('has_h3_audio')) or is_h3_img_name:
            return ('minimax_image', 'MiniMax-H3 Image', 'icon-[lucide--image]')
        if info.get('has_h3_core') or any(k in low for k in ('minimax', 'fl2va', 'ref2va', 'hailuo', 'dasiwa_minimax', 'singularity')):
            return ('minimax_h3', 'MiniMax-H3 Video', 'icon-[lucide--film]')
        if any(k in low for k in ('krea', 'musebystableyogi')):
            return ('krea2', 'Krea 2', 'icon-[lucide--palette]')
        if any(k in low for k in ('qwen_image', 'qwen-image', 'qwenimage')):
            return ('qwen_image', 'Qwen-Image', 'icon-[lucide--layers]')
        if any(k in low for k in ('flux2', 'flux.2')):
            return ('flux2', 'FLUX.2', 'icon-[lucide--zap]')
        if any(k in low for k in ('flux1', 'flux.1', 'flux-dev', 'flux_dev', 'flux-schnell', 'chroma')):
            return ('flux1', 'FLUX.1', 'icon-[lucide--zap]')
        if any(k in low for k in ('wan2.2', 'wan22', 'wan2.1', 'wan21', 'wan_2')):
            return ('wan', 'Wan Video', 'icon-[lucide--video]')
        if any(k in low for k in ('illustrious', 'ilxl', 'noobai', 'wai-nsfw', 'wai_nsfw')):
            return ('illustrious', 'Illustrious XL', 'icon-[lucide--gem]')
        if any(k in low for k in ('pony', 'pdxl')):
            return ('pony', 'Pony XL', 'icon-[lucide--gem]')
        if 'sdxl' in low:
            return ('sdxl', 'SDXL', 'icon-[lucide--box]')
        return (None, None, None)

    if folder_cat in ('text_encoders', 'clip', 'clip_gguf'):
        if any(k in low for k in ('qwen3vl', 'qwen3-vl', 'qwen3_vl')) and '32b' in low:
            return ('te_qwen3vl_32b', 'TE Qwen3-VL 32B', 'icon-[lucide--brain]')
        if any(k in low for k in ('qwen3.5', 'qwen3_5', 'qwen-3.5')) or ('9b' in low and 'qwen' in low):
            return ('te_qwen35_9b', 'TE Qwen3.5 9B', 'icon-[lucide--brain]')
        if any(k in low for k in ('06b', '0.6b')) and ('qwen' in low or 'anima' in low):
            return ('te_qwen3_06b', 'TE Qwen3 0.6B (Anima)', 'icon-[lucide--brain]')
        if any(k in low for k in ('qwen3', 'krea2', '4b')) and 'qwen' in low:
            return ('te_qwen3_4b', 'TE Qwen3 4B', 'icon-[lucide--brain]')
        return (None, None, None)

    if folder_cat == 'vae':
        if 'minimax' in low and 'image' in low:
            return ('vae_minimax_image', 'VAE MiniMax-Image', 'icon-[lucide--aperture]')
        if 'minimax' in low and 'video' in low:
            return ('vae_minimax_video', 'VAE MiniMax-Video', 'icon-[lucide--aperture]')
        if 'minimax' in low and 'audio' in low:
            return ('vae_minimax_audio', 'VAE MiniMax-Audio', 'icon-[lucide--audio-waveform]')
        if any(k in low for k in ('flux2-vae', 'flux2_vae', 'flux2')):
            return ('vae_flux2', 'VAE FLUX.2 / MOSS', 'icon-[lucide--aperture]')
        return (None, None, None)

    return (None, None, None)


def collect_installed_model_versions(
    suite_version: str = 'v3.10.20 PRO',
    suite_tier: str = 'PRO',
    suite_root: Path = None,
    models_root: Path = None,
    force_refresh: bool = False,
) -> dict:
    """
    Collects EZ Cinematrix suite version + installed ComfyUI model versions and
    builds ComfyUI `aboutPageBadges` entries.
    """
    now_t = time.time()
    if (
        not force_refresh
        and models_root is None
        and _ABOUT_CACHE['payload'] is not None
        and (now_t - float(_ABOUT_CACHE['ts'])) < _ABOUT_CACHE_TTL_SEC
    ):
        return _ABOUT_CACHE['payload']

    root_p = Path(suite_root) if suite_root is not None else Path(__file__).resolve().parent.parent
    pyproj_ver = _read_suite_version_from_pyproject(root_p)

    m_root = Path(models_root) if models_root is not None else None
    folder_lists = {}
    if m_root is None:
        try:
            import folder_paths
            m_root = Path(folder_paths.models_dir)
            for cat in ('diffusion_models', 'unet', 'checkpoints', 'unet_gguf', 'text_encoders', 'clip', 'vae'):
                if cat in folder_paths.folder_names_and_paths:
                    folder_lists[cat] = list(folder_paths.get_filename_list(cat) or [])
        except Exception:
            folder_lists = {}

    if m_root is not None and m_root.is_dir() and not folder_lists:
        exts = ('.safetensors', '.sft', '.gguf', '.ckpt', '.pt', '.pth')
        for cat in ('diffusion_models', 'unet', 'checkpoints', 'text_encoders', 'clip', 'vae', 'refmods'):
            sub_d = m_root / cat
            if sub_d.is_dir():
                folder_lists[cat] = [
                    str(fp.relative_to(sub_d)).replace('\\', '/')
                    for fp in sorted(sub_d.rglob('*'))
                    if fp.is_file() and fp.suffix.lower() in exts
                ]
    elif m_root is not None and (m_root / 'refmods').is_dir():
        ref_d = m_root / 'refmods'
        folder_lists['refmods'] = [
            str(fp.relative_to(ref_d)).replace('\\', '/')
            for fp in sorted(ref_d.rglob('*.safetensors'))
            if fp.is_file()
        ]

    families = {}
    installed_models = []
    seen_files = set()

    for cat in ('diffusion_models', 'unet', 'checkpoints', 'unet_gguf', 'text_encoders', 'clip', 'vae', 'refmods'):
        for rel in folder_lists.get(cat, []):
            rel_s = str(rel or '').strip()
            if not rel_s or rel_s == 'None':
                continue
            dedup_key = f'{cat}:{rel_s.lower()}'
            if dedup_key in seen_files:
                continue
            seen_files.add(dedup_key)

            full_p = None
            if m_root is not None:
                cand_p = m_root / cat / rel_s
                if cand_p.is_file():
                    full_p = cand_p
            if full_p is None:
                try:
                    import folder_paths
                    fp_str = folder_paths.get_full_path(cat, rel_s)
                    if fp_str and os.path.isfile(fp_str):
                        full_p = Path(fp_str)
                except Exception:
                    full_p = None

            hdr_info = {}
            if full_p is not None and cat in ('diffusion_models', 'unet', 'checkpoints') and full_p.suffix.lower() in ('.safetensors', '.sft'):
                hdr_info = _read_safetensors_meta_fast(full_p)

            fam_key, fam_label, fam_icon = _classify_installed_model_family(rel_s, cat, header_info=hdr_info)
            if not fam_key:
                continue

            ver_tag = _extract_version_tag_from_name_and_meta(rel_s, hdr_info.get('meta', {}))
            item = {
                'family': fam_key,
                'family_label': fam_label,
                'category': cat,
                'filename': os.path.basename(rel_s),
                'rel_path': rel_s,
                'version': ver_tag,
                'icon': fam_icon,
            }
            installed_models.append(item)
            grp = families.setdefault(
                fam_key,
                {'label': fam_label, 'icon': fam_icon, 'versions': [], 'files': []},
            )
            if ver_tag and ver_tag not in grp['versions']:
                grp['versions'].append(ver_tag)
            grp['files'].append(os.path.basename(rel_s))

    suite_badge_label = f'EZ Cinematrix {suite_version}' + (f' (pkg {pyproj_ver})' if pyproj_ver and pyproj_ver not in str(suite_version) else '')
    badges = [
        {
            'label': suite_badge_label,
            'url': _EZ_SUITE_REPO_URL,
            'icon': 'icon-[lucide--clapperboard]',
        }
    ]
    cached_upd = _UPDATE_CACHE.get('payload')
    if isinstance(cached_upd, dict) and cached_upd.get('update_available') and cached_upd.get('latest_version'):
        badges.append({
            'label': f"Update Available: v{cached_upd['latest_version']} ({cached_upd.get('edition', suite_tier)})",
            'url': str(cached_upd.get('download_url') or _EZ_STOREFRONT_RELEASES_URL),
            'icon': 'icon-[lucide--arrow-up-circle]',
        })

    display_order = (
        'minimax_h3',
        'minimax_image',
        'moss_image',
        'anima',
        'krea2',
        'qwen_image',
        'flux2',
        'flux1',
        'wan',
        'illustrious',
        'pony',
        'sdxl',
        'h3_refmods',
        'te_qwen3vl_32b',
        'te_qwen35_9b',
        'te_qwen3_4b',
        'te_qwen3_06b',
        'vae_minimax_video',
        'vae_minimax_image',
        'vae_minimax_audio',
        'vae_flux2',
    )
    for fk in display_order:
        grp = families.get(fk)
        if not grp:
            continue
        count_n = len(grp['files'])
        if fk == 'h3_refmods':
            badge_lbl = f"{grp['label']}: {count_n} installed"
        else:
            ver_preview = ', '.join(grp['versions'][:3])
            suffix = f' ({count_n})' if count_n > 1 else ''
            badge_lbl = f"{grp['label']}: {ver_preview}{suffix}"
        badges.append({
            'label': badge_lbl,
            'url': _EZ_SUITE_REPO_URL,
            'icon': grp['icon'],
        })

    payload = {
        'status': 'ok',
        'suite_version': str(suite_version),
        'suite_tier': str(suite_tier),
        'pyproject_version': pyproj_ver,
        'model_count': len(installed_models),
        'families': {k: {'label': v['label'], 'versions': v['versions'], 'count': len(v['files']), 'files': v['files'][:12]} for k, v in families.items()},
        'models': installed_models[:128],
        'badges': badges,
    }
    if models_root is None:
        _ABOUT_CACHE['ts'] = now_t
        _ABOUT_CACHE['payload'] = payload
    return payload


def register_ez_about_routes(suite_version: str = 'v3.10.20 PRO', suite_tier: str = 'PRO', suite_root: Path = None) -> bool:
    """
    Registers `/ez_cinematrix/about_versions`, `/api/ez_cinematrix/about_versions`,
    `/ez_cinematrix/update_status`, and `/api/ez_cinematrix/update_status`
    on ComfyUI's PromptServer instance without failing when run headless/outside ComfyUI.
    Also activates the live locale-aware EZ terminal stream proxy and warms the
    non-blocking background update/activation check (unless EZ_DISABLE_UPDATE_CHECK=1).
    """
    try:
        from .engine_ez_locales import install_ez_terminal_locale_stream
        install_ez_terminal_locale_stream()
    except Exception:
        pass
    try:
        from aiohttp import web
        import server
        ps_cls = getattr(server, 'PromptServer', None)
        ps = getattr(ps_cls, 'instance', None) if ps_cls is not None else None
        if ps is None:
            return False
        if getattr(ps, '_ez_about_versions_registered', False):
            return True
        ps._ez_about_versions_registered = True

        async def _ez_about_versions_handler(request):
            refresh = str(request.query.get('refresh', '') or '').strip().lower() in ('1', 'true', 'yes')
            data = collect_installed_model_versions(
                suite_version=suite_version,
                suite_tier=suite_tier,
                suite_root=suite_root,
                force_refresh=refresh,
            )
            return web.json_response(data)

        async def _ez_update_status_handler(request):
            refresh = str(request.query.get('refresh', '') or '').strip().lower() in ('1', 'true', 'yes')
            data = check_ez_suite_update_status(
                suite_version=suite_version,
                suite_tier=suite_tier,
                suite_root=suite_root,
                force_refresh=refresh,
            )
            return web.json_response(data)

        for route_path in ('/ez_cinematrix/about_versions', '/api/ez_cinematrix/about_versions'):
            ps.routes.get(route_path)(_ez_about_versions_handler)
        for upd_route_path in ('/ez_cinematrix/update_status', '/api/ez_cinematrix/update_status'):
            ps.routes.get(upd_route_path)(_ez_update_status_handler)

        if not _is_update_check_disabled():
            def _ez_warm_update_cache():
                try:
                    check_ez_suite_update_status(
                        suite_version=suite_version,
                        suite_tier=suite_tier,
                        suite_root=suite_root,
                        force_refresh=False,
                    )
                except Exception:
                    pass

            threading.Thread(
                target=_ez_warm_update_cache,
                name='ez_cinematrix_update_check',
                daemon=True,
            ).start()
        return True
    except Exception:
        return False
