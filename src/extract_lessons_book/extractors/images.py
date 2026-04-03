from __future__ import annotations

import tempfile
import zipfile
from pathlib import Path

from ..formats import IMAGE_SUFFIXES, SourceKind
from ..models import BookDocument, BookSection, BookSegment
from ..ocr import GlmOcrCLI
from ..utils import natural_sort_key


def extract_image_document(path: Path, kind: SourceKind, ocr_engine: GlmOcrCLI | None) -> BookDocument:
    if ocr_engine is None:
        raise RuntimeError("Image-based inputs require GLM-OCR. Install glmocr or pass --ocr-mode never only for non-image inputs.")

    if kind == SourceKind.IMAGE:
        pages = [path]
    elif kind == SourceKind.IMAGE_DIR:
        pages = sorted(
            [child for child in path.iterdir() if child.suffix.lower() in IMAGE_SUFFIXES],
            key=lambda child: natural_sort_key(child.name),
        )
    elif kind == SourceKind.CBZ:
        return _extract_cbz(path, ocr_engine)
    else:
        raise ValueError(f"No image extractor for {kind.value}")

    return _ocr_pages(pages, source_format=kind.value, source_path=str(path), book_title=path.stem, ocr_engine=ocr_engine)


def _extract_cbz(path: Path, ocr_engine: GlmOcrCLI) -> BookDocument:
    with tempfile.TemporaryDirectory(prefix="cbz-pages-") as tmp_dir_name:
        tmp_dir = Path(tmp_dir_name)
        with zipfile.ZipFile(path) as archive:
            archive.extractall(tmp_dir)
        pages = sorted(
            [child for child in tmp_dir.rglob("*") if child.is_file() and child.suffix.lower() in IMAGE_SUFFIXES],
            key=lambda child: natural_sort_key(child.name),
        )
        return _ocr_pages(pages, source_format=SourceKind.CBZ.value, source_path=str(path), book_title=path.stem, ocr_engine=ocr_engine)


def _ocr_pages(
    pages: list[Path],
    source_format: str,
    source_path: str,
    book_title: str,
    ocr_engine: GlmOcrCLI,
) -> BookDocument:
    segments = []
    for page_number, page in enumerate(pages, start=1):
        parsed = ocr_engine.parse_document(page)
        segments.append(BookSegment(source="ocr", text=parsed.markdown, page=page_number))

    section = BookSection(
        section_id="pages",
        title="Pages",
        page_start=1 if segments else None,
        page_end=len(segments) if segments else None,
        segments=segments,
    )
    return BookDocument(book_title=book_title, source_format=source_format, source_path=source_path, sections=[section])
