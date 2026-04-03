from __future__ import annotations

from enum import Enum
from pathlib import Path


class SourceKind(str, Enum):
    TXT = "txt"
    MARKDOWN = "markdown"
    HTML = "html"
    EPUB = "epub"
    DOCX = "docx"
    RTF = "rtf"
    FB2 = "fb2"
    PDF = "pdf"
    MOBI = "mobi"
    AZW3 = "azw3"
    IMAGE = "image"
    IMAGE_DIR = "image_dir"
    CBZ = "cbz"


IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".webp", ".bmp"}


def detect_source_kind(path: Path) -> SourceKind:
    if path.is_dir():
        image_children = [child for child in path.iterdir() if child.suffix.lower() in IMAGE_SUFFIXES]
        if image_children:
            return SourceKind.IMAGE_DIR
        raise ValueError(f"Unsupported directory input: {path}")

    suffix = path.suffix.lower()
    mapping = {
        ".txt": SourceKind.TXT,
        ".md": SourceKind.MARKDOWN,
        ".markdown": SourceKind.MARKDOWN,
        ".html": SourceKind.HTML,
        ".htm": SourceKind.HTML,
        ".epub": SourceKind.EPUB,
        ".docx": SourceKind.DOCX,
        ".rtf": SourceKind.RTF,
        ".fb2": SourceKind.FB2,
        ".pdf": SourceKind.PDF,
        ".mobi": SourceKind.MOBI,
        ".azw3": SourceKind.AZW3,
        ".cbz": SourceKind.CBZ,
    }
    if suffix in IMAGE_SUFFIXES:
        return SourceKind.IMAGE
    if suffix not in mapping:
        raise ValueError(f"Unsupported input format: {path.suffix or path.name}")
    return mapping[suffix]
