#!/usr/bin/env python3
"""Fail if the repository tracks files that must never be committed.

Blocks model weights, audio (call recordings), real env files, private keys and
oversized files. Runs in CI and via ``make hygiene``. Usage::

    python scripts/check_repo_hygiene.py [PATH ...]

With no paths it checks every file tracked by git.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

MAX_BYTES = 5 * 1024 * 1024

FORBIDDEN_SUFFIXES = {
    # model weights and checkpoints
    ".safetensors",
    ".bin",
    ".pt",
    ".pth",
    ".ckpt",
    ".onnx",
    ".gguf",
    ".ggml",
    ".h5",
    ".pkl",
    ".pickle",
    ".npz",
    ".engine",
    ".plan",
    # audio: possible call recordings or voice data
    ".wav",
    ".mp3",
    ".flac",
    ".ogg",
    ".opus",
    ".m4a",
    ".aac",
    ".amr",
    ".webm",
    # credentials
    ".pem",
    ".key",
    ".p12",
    ".pfx",
    ".jks",
    # data dumps
    ".sqlite",
    ".sqlite3",
    ".db",
    ".dump",
    ".parquet",
}

ALLOWED_ENV_FILES = {".env.example"}

PRIVATE_KEY_RE = re.compile(rb"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----")


def problems_for(path: Path, data: bytes | None = None) -> list[str]:
    """Return the reasons ``path`` must not be committed (empty if it is fine)."""
    found: list[str] = []
    name = path.name
    if path.suffix.lower() in FORBIDDEN_SUFFIXES:
        found.append(f"forbidden file type {path.suffix!r}")
    if (name == ".env" or name.startswith(".env.")) and name not in ALLOWED_ENV_FILES:
        found.append("environment file (only .env.example may be committed)")
    if data is None and path.is_file():
        data = path.read_bytes()
    if data is not None:
        if len(data) > MAX_BYTES:
            found.append(f"larger than {MAX_BYTES // (1024 * 1024)} MB")
        if PRIVATE_KEY_RE.search(data):
            found.append("contains a private key")
    return found


def tracked_files() -> list[Path]:
    out = subprocess.run(["git", "ls-files", "-z"], check=True, capture_output=True).stdout.decode()
    return [Path(p) for p in out.split("\0") if p]


def main(argv: list[str]) -> int:
    paths = [Path(a) for a in argv] or tracked_files()
    failures = 0
    for path in paths:
        if not path.exists():
            continue  # deleted in the working tree
        for reason in problems_for(path):
            print(f"{path}: {reason}")
            failures += 1
    if failures:
        print(f"\nRepository hygiene check failed: {failures} problem(s).")
        return 1
    print(f"Repository hygiene check passed ({len(paths)} files).")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
