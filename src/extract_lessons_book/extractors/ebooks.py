from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

from ebooklib import ITEM_DOCUMENT, epub

from ..formats import SourceKind
from ..models import BookDocument, IngestionOptions
from ..utils import slugify
from .native import sections_from_html


def extract_ebook(path: Path, kind: SourceKind, options: IngestionOptions) -> BookDocument:
    if kind == SourceKind.EPUB:
        return extract_epub(path, source_format=kind.value)
    if kind in {SourceKind.MOBI, SourceKind.AZW3}:
        if not options.allow_calibre:
            raise RuntimeError(f"{kind.value} requires Calibre conversion; remove --disable-calibre to allow it.")
        with tempfile.TemporaryDirectory(prefix="ebook-convert-") as tmp_dir_name:
            tmp_dir = Path(tmp_dir_name)
            converted = tmp_dir / f"{path.stem}.epub"
            _convert_with_calibre(path, converted, options.calibre_command)
            book = extract_epub(converted, source_format=kind.value)
            book.metadata["converted_from"] = kind.value
            return book
    raise ValueError(f"No ebook extractor for {kind.value}")


def extract_epub(path: Path, source_format: str = SourceKind.EPUB.value) -> BookDocument:
    book = epub.read_epub(str(path))
    title = _first_metadata(book, "title") or path.stem
    author = _first_metadata(book, "creator")
    sections = []

    for item_id, _linear in book.spine:
        item = book.get_item_with_id(item_id)
        if item is None or item.get_type() != ITEM_DOCUMENT:
            continue
        item_properties = set(getattr(item, "properties", []) or [])
        file_name = str(getattr(item, "file_name", item_id)).lower()
        if "nav" in item_properties or file_name in {"nav.xhtml", "toc.xhtml"}:
            continue
        html = item.get_content().decode("utf-8", errors="ignore")
        item_title = Path(getattr(item, "file_name", item_id)).stem.replace("_", " ").strip() or title
        _page_title, item_sections = sections_from_html(html, fallback_title=item_title)
        sections.extend(item_sections)

    if not sections:
        raise RuntimeError(f"No readable XHTML content found in EPUB: {path}")

    for index, section in enumerate(sections, start=1):
        if not section.section_id:
            section.section_id = slugify(f"section-{index}")

    return BookDocument(
        book_title=title,
        author=author,
        source_format=source_format,
        source_path=str(path),
        metadata={"spine_length": len(book.spine)},
        sections=sections,
    )


def _first_metadata(book: epub.EpubBook, name: str) -> str | None:
    matches = book.get_metadata("DC", name)
    if not matches:
        return None
    value = matches[0][0]
    return value.strip() if isinstance(value, str) else None


def _convert_with_calibre(source: Path, target: Path, command: str) -> None:
    completed = subprocess.run(
        [command, str(source), str(target)],
        capture_output=True,
        text=True,
        check=False,
    )
    if completed.returncode != 0:
        raise RuntimeError(
            f"Calibre conversion failed for {source}.\nstdout:\n{completed.stdout}\nstderr:\n{completed.stderr}"
        )
