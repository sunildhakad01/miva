"""Record the environment with every result so numbers are traceable."""

from __future__ import annotations

import datetime as _dt
import platform
import subprocess


def _pkg_version(name: str) -> str | None:
    try:
        from importlib.metadata import version

        return version(name)
    except Exception:
        return None


def _git_sha() -> str | None:
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], text=True, stderr=subprocess.DEVNULL).strip()
    except Exception:
        return None


def collect(extra_packages: tuple[str, ...] = ()) -> dict:
    info = {
        "utc_time": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "git_sha": _git_sha(),
        "gpu": None,
        "gpu_memory_gb": None,
    }
    try:
        import torch

        info["torch"] = torch.__version__
        if torch.cuda.is_available():
            p = torch.cuda.get_device_properties(0)
            info["gpu"] = p.name
            info["gpu_memory_gb"] = round(p.total_memory / 1024**3, 1)
    except Exception:
        pass
    for pkg in ("transformers", "faster-whisper", "onnxruntime", "onnxruntime-gpu", "kokoro", "parler_tts", *extra_packages):
        v = _pkg_version(pkg)
        if v:
            info[pkg] = v
    return info
