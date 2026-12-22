"""Helpers for the upload folder (no Streamlit imports, so they are easy to test)."""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Optional


def file_hash(data: bytes) -> str:
    """Content hash - identifies a file even if it is renamed."""
    return hashlib.md5(data).hexdigest()


def size_error(name: str, size_bytes: int, max_mb: int) -> Optional[str]:
    """Return an error message if the file is too big, else None."""
    if size_bytes > max_mb * 1024 * 1024:
        return f"{name} is {size_bytes / 1024 / 1024:.1f} MB - the limit is {max_mb} MB per file."
    return None


def unique_name(folder: Path, name: str) -> str:
    """Return `name`, or name_1, name_2 ... if a file with that name already exists in `folder`."""
    name = Path(name).name  # never allow path parts
    p = Path(name)
    candidate, i = name, 1
    while (folder / candidate).exists():
        candidate = f"{p.stem}_{i}{p.suffix}"
        i += 1
    return candidate


def save_upload(folder: Path, name: str, data: bytes) -> Path:
    """Save an uploaded file into `folder` without overwriting anything."""
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / unique_name(folder, name)
    target.write_bytes(data)
    return target


def count_files(folder: Path) -> int:
    return sum(1 for p in folder.iterdir() if p.is_file()) if folder.exists() else 0
