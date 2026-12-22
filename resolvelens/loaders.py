"""Document ingestion: discover files and extract text from .txt / .pdf / .docx."""
from __future__ import annotations

import logging
from pathlib import Path
from typing import List, Tuple

from .config import SUPPORTED_EXTENSIONS

logger = logging.getLogger(__name__)


class DocumentLoadError(Exception):
    """Raised when a file cannot be read or contains no text."""


def discover_files(input_dir: Path) -> Tuple[List[Path], List[Path]]:
    """Return (supported_files, skipped_files) found in input_dir."""
    if not input_dir.exists():
        raise FileNotFoundError(f"Input folder not found: {input_dir}")
    supported, skipped = [], []
    for p in sorted(input_dir.iterdir()):
        if not p.is_file() or p.name.startswith((".", "~$")):
            continue
        (supported if p.suffix.lower() in SUPPORTED_EXTENSIONS else skipped).append(p)
    return supported, skipped


def _read_txt(path: Path) -> str:
    for enc in ("utf-8", "utf-8-sig", "latin-1"):
        try:
            return path.read_text(encoding=enc)
        except UnicodeDecodeError:
            continue
    raise DocumentLoadError("Could not decode text file")


def _read_pdf(path: Path) -> str:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    if reader.is_encrypted:
        raise DocumentLoadError("PDF is password protected")
    return "\n".join((page.extract_text() or "") for page in reader.pages)


def _read_docx(path: Path) -> str:
    import docx

    document = docx.Document(str(path))
    parts = [p.text for p in document.paragraphs]
    for table in document.tables:  # include table content too
        for row in table.rows:
            parts.append(" | ".join(cell.text.strip() for cell in row.cells))
    return "\n".join(parts)


_READERS = {".txt": _read_txt, ".pdf": _read_pdf, ".docx": _read_docx}


def load_document(path: Path) -> str:
    """Extract text from one file. Raises DocumentLoadError on any problem."""
    reader = _READERS.get(path.suffix.lower())
    if reader is None:
        raise DocumentLoadError(f"Unsupported file type: {path.suffix}")
    try:
        text = reader(path).strip()
    except DocumentLoadError:
        raise
    except Exception as exc:  # corrupted file, missing lib, etc.
        raise DocumentLoadError(f"Failed to read {path.name}: {exc}") from exc
    if not text:
        raise DocumentLoadError("No extractable text (empty or scanned document)")
    logger.info("Loaded %s (%d characters)", path.name, len(text))
    return text
