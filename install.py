# -*- coding: utf-8 -*-
import importlib.util
import json
import os
import platform
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

REQUIRED_PACKAGES = (
    ("numpy", "numpy>=1.24.0"),
    ("scipy", "scipy>=1.11.0"),
    ("PIL", "Pillow>=10.0.0"),
    ("safetensors", "safetensors>=0.4.2"),
    ("psutil", "psutil>=5.9.0"),
    ("cryptography", "cryptography>=41.0.0"),
    ("av", "av>=11.0.0"),
    ("imageio_ffmpeg", "imageio-ffmpeg>=0.4.9"),
    ("spandrel", "spandrel>=0.3.0"),
    ("transformers", "transformers>=4.44.0"),
    ("accelerate", "accelerate>=0.30.0"),
    ("requests", "requests>=2.31.0"),
    ("huggingface_hub", "huggingface-hub>=0.25.0"),
    ("yt_dlp", "yt-dlp>=2025.1.15"),
)

OPTIONAL_PACKAGES = (
    ("faster_whisper", "faster-whisper>=1.0.0"),
)

JAMEPENG_RELEASES_API_URL = "https://api.github.com/repos/JamePeng/llama-cpp-python/releases?per_page=30"
JAMEPENG_ALLOWED_DOWNLOAD_PREFIX = "https://github.com/JamePeng/llama-cpp-python/releases/download/"
_LLAMA_CPP_MARKER_FILENAME = ".ez_llama_cpp_jamepeng_tag.txt"


def _is_module_installed(mod_name: str) -> bool:
    try:
        return importlib.util.find_spec(mod_name) is not None
    except Exception:
        return False


def _pip_install_single(pkg_spec: str, optional: bool = False) -> bool:
    cmd = [
        sys.executable,
        "-m",
        "pip",
        "install",
        "--quiet",
        "--disable-pip-version-check",
        "--no-warn-script-location",
        pkg_spec,
    ]
    try:
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=300, check=False)
        if res.returncode == 0:
            print(f"[EZ Cinematrix Installer] + Installed {pkg_spec}")
            return True
        level = "OPTIONAL NOTICE" if optional else "WARNING"
        err_tail = (res.stderr or res.stdout or "").strip().splitlines()[-1:]
        print(f"[EZ Cinematrix Installer] [{level}] Could not install {pkg_spec}: {err_tail}")
        return False
    except Exception as exc:
        print(f"[EZ Cinematrix Installer] Notice while installing {pkg_spec}: {exc}")
        return False


def _normalize_cuda_tag(raw_cuda: str) -> str:
    s = str(raw_cuda or "").strip().lower()
    if not s or s in ("none", "cpu"):
        return "cpu"
    m = re.search(r"(\d+)\.(\d+)", s)
    if m:
        return f"cu{m.group(1)}{m.group(2)}"
    m2 = re.search(r"cu(\d{3})", s)
    if m2:
        return f"cu{m2.group(1)}"
    return "cpu"


def _build_cuda_preference_order(cuda_tag: str) -> list:
    ct = _normalize_cuda_tag(cuda_tag)
    if ct == "cpu":
        return ["cpu", "openblas"]
    known_ladder = ["cu130", "cu128", "cu126", "cu124", "cu122", "cu121", "cu118"]
    out = [ct]
    m_cur = re.match(r"cu(\d{3})", ct)
    cur_num = int(m_cur.group(1)) if m_cur else 0
    for cand in known_ladder:
        if cand == ct:
            continue
        c_num = int(cand[2:])
        if cur_num <= 0 or c_num <= cur_num:
            out.append(cand)
    return out


def _probe_python_env_for_llama_cpp(python_exe: str = None) -> dict:
    target_py = str(python_exe or sys.executable)
    same_py = False
    try:
        same_py = Path(target_py).resolve() == Path(sys.executable).resolve()
    except Exception:
        same_py = (target_py == sys.executable)

    if same_py:
        py_tag = f"cp{sys.version_info.major}{sys.version_info.minor}"
        sys_os = platform.system().lower()
        arch = platform.machine().lower()
        cuda_raw = ""
        has_torch = False
        try:
            import torch  # type: ignore
            has_torch = True
            cuda_raw = str(getattr(getattr(torch, "version", None), "cuda", "") or "")
        except Exception:
            pass
        has_llama = _is_module_installed("llama_cpp")
        llama_ver = ""
        if has_llama:
            try:
                import importlib.metadata
                llama_ver = str(importlib.metadata.version("llama-cpp-python") or "")
            except Exception:
                llama_ver = ""
        return {
            "python_exe": target_py,
            "py_tag": py_tag,
            "os": sys_os,
            "arch": arch,
            "cuda_tag": _normalize_cuda_tag(cuda_raw),
            "has_torch": has_torch,
            "has_llama_cpp": has_llama,
            "llama_cpp_version": llama_ver,
        }

    probe_code = (
        "import importlib.metadata, importlib.util, json, platform, sys\n"
        "has_torch, cuda_raw = False, ''\n"
        "try:\n"
        "    import torch\n"
        "    has_torch = True\n"
        "    cuda_raw = str(getattr(getattr(torch, 'version', None), 'cuda', '') or '')\n"
        "except Exception:\n"
        "    pass\n"
        "has_llama = importlib.util.find_spec('llama_cpp') is not None\n"
        "llama_ver = ''\n"
        "if has_llama:\n"
        "    try:\n"
        "        llama_ver = str(importlib.metadata.version('llama-cpp-python') or '')\n"
        "    except Exception:\n"
        "        pass\n"
        "print(json.dumps({\n"
        "    'py_tag': f'cp{sys.version_info.major}{sys.version_info.minor}',\n"
        "    'os': platform.system().lower(),\n"
        "    'arch': platform.machine().lower(),\n"
        "    'cuda_raw': cuda_raw,\n"
        "    'has_torch': has_torch,\n"
        "    'has_llama_cpp': has_llama,\n"
        "    'llama_cpp_version': llama_ver,\n"
        "}))\n"
    )
    try:
        res = subprocess.run(
            [target_py, "-c", probe_code],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=30,
            check=False,
        )
        lines = [ln.strip() for ln in (res.stdout or "").splitlines() if ln.strip().startswith("{")]
        if res.returncode == 0 and lines:
            parsed = json.loads(lines[-1])
            return {
                "python_exe": target_py,
                "py_tag": str(parsed.get("py_tag") or ""),
                "os": str(parsed.get("os") or "").lower(),
                "arch": str(parsed.get("arch") or "").lower(),
                "cuda_tag": _normalize_cuda_tag(parsed.get("cuda_raw", "")),
                "has_torch": bool(parsed.get("has_torch", False)),
                "has_llama_cpp": bool(parsed.get("has_llama_cpp", False)),
                "llama_cpp_version": str(parsed.get("llama_cpp_version") or ""),
            }
    except Exception:
        pass
    return {
        "python_exe": target_py,
        "py_tag": "",
        "os": platform.system().lower(),
        "arch": platform.machine().lower(),
        "cuda_tag": "cpu",
        "has_torch": False,
        "has_llama_cpp": False,
        "llama_cpp_version": "",
    }


def _select_best_jamepeng_wheel(releases: list, env_info: dict):
    py_tag = str((env_info or {}).get("py_tag") or "").lower()
    os_name = str((env_info or {}).get("os") or "").lower()
    arch = str((env_info or {}).get("arch") or "").lower()
    cuda_tag = _normalize_cuda_tag((env_info or {}).get("cuda_tag") or "cpu")
    if not py_tag or not isinstance(releases, list):
        return None

    is_win = "win" in os_name
    is_linux = "linux" in os_name
    is_mac = "darwin" in os_name or "mac" in os_name
    is_arm = any(k in arch for k in ("arm", "aarch64"))

    cuda_prefs = _build_cuda_preference_order(cuda_tag)
    non_cuda_backends = ("rocm", "vulkan", "sycl", "metal", "musa", "kompute", "hip")
    candidates = []

    for rel_idx, rel in enumerate(releases):
        if not isinstance(rel, dict) or rel.get("draft"):
            continue
        rel_tag = str(rel.get("tag_name") or "").strip()
        rel_tag_low = rel_tag.lower()
        assets = rel.get("assets") or []
        if not isinstance(assets, list):
            continue
        for asset in assets:
            if not isinstance(asset, dict):
                continue
            a_name = str(asset.get("name") or "").strip()
            a_low = a_name.lower()
            dl_url = str(asset.get("browser_download_url") or "").strip()
            if not a_low.endswith(".whl") or "llama_cpp_python" not in a_low:
                continue
            if not dl_url.startswith(JAMEPENG_ALLOWED_DOWNLOAD_PREFIX) or not dl_url.lower().endswith(".whl"):
                continue
            if (f"-{py_tag}-{py_tag}-" not in a_low) and (f"-{py_tag}-abi3-" not in a_low):
                continue
            if is_win and "win_amd64" not in a_low:
                continue
            if is_linux:
                if is_arm and "aarch64" not in a_low:
                    continue
                if (not is_arm) and ("x86_64" not in a_low):
                    continue
            if is_mac and "macosx" not in a_low:
                continue

            combined = f"{rel_tag_low} {a_low}"
            if cuda_tag != "cpu":
                if any(bk in combined for bk in non_cuda_backends):
                    continue
                if "cpu" in rel_tag_low and "cu" not in rel_tag_low:
                    continue
                matched_rank = None
                matched_cuda = ""
                for pref_i, pref_cu in enumerate(cuda_prefs):
                    if re.search(rf"(?<![a-z0-9]){re.escape(pref_cu)}(?![0-9])", combined):
                        matched_rank = pref_i
                        matched_cuda = pref_cu
                        break
                if matched_rank is None:
                    continue
            else:
                if re.search(r"(?<![a-z0-9])cu\d{3}(?![0-9])", combined) or any(bk in combined for bk in non_cuda_backends):
                    continue
                matched_rank = 0
                matched_cuda = "cpu"

            # Prefer standard Basic / AVX2 release builds over experimental variants, and newer releases (lower rel_idx)
            variant_penalty = 0
            if "basic" in rel_tag_low:
                variant_penalty = 0
            elif "avx2" in rel_tag_low:
                variant_penalty = 1
            elif "avx512" in rel_tag_low:
                variant_penalty = 2
            else:
                variant_penalty = 1

            candidates.append((
                matched_rank,
                rel_idx,
                variant_penalty,
                {
                    "tag_name": rel_tag,
                    "asset_name": a_name,
                    "download_url": dl_url,
                    "cuda_matched": matched_cuda,
                    "py_tag": py_tag,
                },
            ))

    if not candidates:
        return None
    candidates.sort(key=lambda x: (x[0], x[1], x[2]))
    return candidates[0][3]


def _fetch_jamepeng_releases(timeout_sec: float = 8.0) -> list:
    req = urllib.request.Request(
        JAMEPENG_RELEASES_API_URL,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "EZ-Cinematrix-AutoUpdater/1.0",
        },
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
        if getattr(resp, "status", 200) == 200:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
            if isinstance(data, list):
                return data
    return []


def ensure_latest_llama_cpp_python(
    python_exe: str = None,
    force_upgrade: bool = False,
    releases_override: list = None,
    label: str = "EZ Cinematrix Installer",
) -> dict:
    if str(os.environ.get("EZ_SKIP_LLAMA_CPP_AUTOUPDATE", "")).strip().lower() in ("1", "true", "yes"):
        return {"status": "skipped_env", "updated": False}

    target_py = str(python_exe or sys.executable)
    if not Path(target_py).exists():
        return {"status": "python_missing", "updated": False, "python_exe": target_py}

    env_info = _probe_python_env_for_llama_cpp(target_py)
    py_tag = env_info.get("py_tag", "")
    cuda_tag = env_info.get("cuda_tag", "cpu")
    if not py_tag:
        return {"status": "probe_failed", "updated": False, "python_exe": target_py}

    try:
        releases = releases_override if isinstance(releases_override, list) else _fetch_jamepeng_releases(timeout_sec=8.0)
    except Exception as fetch_err:
        print(f"[{label}] ℹ️ Skipped llama-cpp-python auto-update check (offline/GitHub API unreachable: {fetch_err})")
        return {"status": "offline_skipped", "updated": False, "env": env_info}

    best = _select_best_jamepeng_wheel(releases, env_info)
    if not best:
        print(f"[{label}] ℹ️ No matching JamePeng llama-cpp-python wheel found for {py_tag}/{cuda_tag}/{env_info.get('os', '')}.")
        return {"status": "no_matching_wheel", "updated": False, "env": env_info}

    marker_path = Path(target_py).resolve().parent / _LLAMA_CPP_MARKER_FILENAME
    cached_tag = ""
    try:
        if marker_path.exists():
            cached_tag = marker_path.read_text(encoding="utf-8", errors="ignore").strip()
    except Exception:
        cached_tag = ""

    if (not force_upgrade) and env_info.get("has_llama_cpp") and cached_tag == best["tag_name"]:
        print(f"[{label}] ✅ llama-cpp-python already up-to-date ({best['tag_name']} | {py_tag}/{best['cuda_matched']}).")
        return {
            "status": "up_to_date",
            "updated": False,
            "tag_name": best["tag_name"],
            "download_url": best["download_url"],
            "cuda_matched": best["cuda_matched"],
            "env": env_info,
        }

    print(
        f"[{label}] 🔄 Auto-updating llama-cpp-python ({py_tag} / {best['cuda_matched']}) "
        f"-> {best['tag_name']} ({best['asset_name']})..."
    )
    cmd = [
        target_py,
        "-m",
        "pip",
        "install",
        "--upgrade",
        "--force-reinstall",
        "--no-deps",
        "--disable-pip-version-check",
        "--no-warn-script-location",
        best["download_url"],
    ]
    try:
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=420, check=False)
        if res.returncode == 0:
            try:
                marker_path.write_text(best["tag_name"], encoding="utf-8")
            except Exception:
                pass
            print(f"[{label}] ✅ Updated llama-cpp-python -> {best['tag_name']} ({py_tag}/{best['cuda_matched']}).")
            return {
                "status": "updated",
                "updated": True,
                "tag_name": best["tag_name"],
                "asset_name": best["asset_name"],
                "download_url": best["download_url"],
                "cuda_matched": best["cuda_matched"],
                "env": env_info,
            }
        err_tail = (res.stderr or res.stdout or "").strip().splitlines()[-3:]
        print(f"[{label}] ⚠️ llama-cpp-python wheel install returned exit={res.returncode}: {err_tail}")
        return {
            "status": "install_failed",
            "updated": False,
            "returncode": res.returncode,
            "error": err_tail,
            "tag_name": best["tag_name"],
            "env": env_info,
        }
    except Exception as inst_err:
        print(f"[{label}] ⚠️ llama-cpp-python auto-update error: {inst_err}")
        return {"status": "install_exception", "updated": False, "error": str(inst_err), "env": env_info}


SAFETENSORS_VLM_STACK_PACKAGES = (
    "transformers",
    "safetensors",
    "accelerate",
    "bitsandbytes",
)
_SAFETENSORS_STACK_MARKER_FILENAME = ".ez_safetensors_vlm_stack_stamp.txt"


def _fetch_pypi_latest_version(pkg_name: str, timeout_sec: float = 6.0) -> str:
    url = f"https://pypi.org/pypi/{pkg_name}/json"
    req = urllib.request.Request(
        url,
        headers={"Accept": "application/json", "User-Agent": "EZ-Cinematrix-AutoUpdater/1.0"},
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
        if getattr(resp, "status", 200) == 200:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
            return str((data.get("info") or {}).get("version") or "").strip()
    return ""


def _probe_installed_package_versions(python_exe: str, pkg_names: tuple) -> dict:
    probe_code = (
        "import importlib.metadata, json, sys\n"
        f"pkgs = {list(pkg_names)!r}\n"
        "out = {}\n"
        "for p in pkgs:\n"
        "    try:\n"
        "        out[p] = str(importlib.metadata.version(p) or '')\n"
        "    except Exception:\n"
        "        out[p] = ''\n"
        "print(json.dumps(out))\n"
    )
    try:
        res = subprocess.run(
            [str(python_exe), "-c", probe_code],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=25,
            check=False,
        )
        lines = [ln.strip() for ln in (res.stdout or "").splitlines() if ln.strip().startswith("{")]
        if res.returncode == 0 and lines:
            parsed = json.loads(lines[-1])
            if isinstance(parsed, dict):
                return parsed
    except Exception:
        pass
    return {p: "" for p in pkg_names}


def ensure_latest_safetensors_vlm_stack(
    python_exe: str = None,
    force_upgrade: bool = False,
    label: str = "EZ Cinematrix Installer",
    latest_transformers_override: str = None,
) -> dict:
    if str(os.environ.get("EZ_SKIP_SAFETENSORS_AUTOUPDATE", "")).strip().lower() in ("1", "true", "yes"):
        return {"status": "skipped_env", "updated": False}

    target_py = str(python_exe or sys.executable)
    if not Path(target_py).exists():
        return {"status": "python_missing", "updated": False, "python_exe": target_py}

    installed = _probe_installed_package_versions(target_py, SAFETENSORS_VLM_STACK_PACKAGES)
    missing_pkgs = [p for p in SAFETENSORS_VLM_STACK_PACKAGES if not installed.get(p)]

    latest_tf = ""
    if isinstance(latest_transformers_override, str) and latest_transformers_override.strip():
        latest_tf = latest_transformers_override.strip()
    else:
        try:
            latest_tf = _fetch_pypi_latest_version("transformers", timeout_sec=6.0)
        except Exception as pypi_err:
            if not missing_pkgs and not force_upgrade:
                print(f"[{label}] ℹ️ Skipped Safetensors VLM stack check (offline/PyPI unreachable: {pypi_err})")
                return {"status": "offline_skipped", "updated": False, "installed": installed}

    marker_path = Path(target_py).resolve().parent / _SAFETENSORS_STACK_MARKER_FILENAME
    cached_tf = ""
    try:
        if marker_path.exists():
            cached_tf = marker_path.read_text(encoding="utf-8", errors="ignore").strip()
    except Exception:
        cached_tf = ""

    cur_tf = str(installed.get("transformers") or "").strip()
    already_latest = bool(
        (not force_upgrade)
        and (not missing_pkgs)
        and cur_tf
        and latest_tf
        and (cur_tf == latest_tf or cached_tf == latest_tf)
    )
    if already_latest:
        print(f"[{label}] ✅ Safetensors VLM stack already up-to-date (transformers=={cur_tf}, safetensors=={installed.get('safetensors')}).")
        return {"status": "up_to_date", "updated": False, "installed": installed, "latest_transformers": latest_tf}

    print(
        f"[{label}] 🔄 Auto-updating Safetensors VLM stack ({', '.join(SAFETENSORS_VLM_STACK_PACKAGES)}) "
        f"[current transformers={cur_tf or 'missing'} -> latest={latest_tf or 'latest'}]..."
    )
    cmd = [
        target_py,
        "-m",
        "pip",
        "install",
        "--upgrade",
        "--disable-pip-version-check",
        "--no-warn-script-location",
        *SAFETENSORS_VLM_STACK_PACKAGES,
    ]
    try:
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=420, check=False)
        if res.returncode == 0:
            refreshed = _probe_installed_package_versions(target_py, SAFETENSORS_VLM_STACK_PACKAGES)
            new_tf = str(refreshed.get("transformers") or latest_tf or "").strip()
            if new_tf:
                try:
                    marker_path.write_text(new_tf, encoding="utf-8")
                except Exception:
                    pass
            print(f"[{label}] ✅ Updated Safetensors VLM stack -> transformers=={new_tf}, safetensors=={refreshed.get('safetensors')}.")
            return {"status": "updated", "updated": True, "installed": refreshed, "latest_transformers": new_tf}
        err_tail = (res.stderr or res.stdout or "").strip().splitlines()[-3:]
        print(f"[{label}] ⚠️ Safetensors VLM stack upgrade returned exit={res.returncode}: {err_tail}")
        return {"status": "install_failed", "updated": False, "returncode": res.returncode, "error": err_tail}
    except Exception as inst_err:
        print(f"[{label}] ⚠️ Safetensors VLM stack auto-update error: {inst_err}")
        return {"status": "install_exception", "updated": False, "error": str(inst_err)}


def run_cross_platform_install() -> int:
    os_name = platform.system()
    arch = platform.machine()
    print(f"[EZ Cinematrix Installer] Checking environment on {os_name} ({arch}) via {sys.executable}...")
    if not _is_module_installed("torch"):
        print("[EZ Cinematrix Installer] WARNING: PyTorch is not detected in this Python environment. Install CUDA/ROCm/MPS PyTorch first.")
    missing_req = [spec for (mod, spec) in REQUIRED_PACKAGES if not _is_module_installed(mod)]
    missing_opt = [spec for (mod, spec) in OPTIONAL_PACKAGES if not _is_module_installed(mod)]
    if not missing_req and not missing_opt:
        print("[EZ Cinematrix Installer] All required & optional base dependencies are already satisfied.")
    else:
        for spec in missing_req:
            _pip_install_single(spec, optional=False)
        for spec in missing_opt:
            _pip_install_single(spec, optional=True)
    # Safetensors VLM stack FIRST (preferred), then GGUF llama-cpp-python wheel!
    ensure_latest_safetensors_vlm_stack(python_exe=sys.executable, force_upgrade=False, label="EZ Cinematrix Installer")
    ensure_latest_llama_cpp_python(python_exe=sys.executable, force_upgrade=False, label="EZ Cinematrix Installer")
    return 0


if __name__ == "__main__":
    raise SystemExit(run_cross_platform_install())
