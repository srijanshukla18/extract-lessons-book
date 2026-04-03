from __future__ import annotations

import re
from collections import Counter

from .models import BookDocument, BookSection, BookSegment
from .utils import collapse_blank_lines, strip_control_chars

PAGE_NUMBER_RE = re.compile(r"^\s*(?:page\s+)?(?:\d+|[ivxlcdm]+)\s*$", re.IGNORECASE)


def clean_book(book: BookDocument) -> BookDocument:
    repeated_top, repeated_bottom = _repeated_edge_lines(book)
    cleaned_sections: list[BookSection] = []
    for section in book.sections:
        cleaned_segments: list[BookSegment] = []
        for segment in section.segments:
            cleaned_segments.append(
                BookSegment(
                    source=segment.source,
                    page=segment.page,
                    metadata=dict(segment.metadata),
                    text=_clean_segment_text(segment.text, repeated_top, repeated_bottom),
                )
            )
        cleaned_sections.append(
            BookSection(
                section_id=section.section_id,
                title=section.title,
                page_start=section.page_start,
                page_end=section.page_end,
                metadata=dict(section.metadata),
                segments=cleaned_segments,
            )
        )

    return BookDocument(
        book_title=book.book_title,
        author=book.author,
        source_format=book.source_format,
        source_path=book.source_path,
        metadata=dict(book.metadata),
        warnings=list(book.warnings),
        sections=cleaned_sections,
    )


def _repeated_edge_lines(book: BookDocument) -> tuple[set[str], set[str]]:
    paged_segments = [segment for section in book.sections for segment in section.segments if segment.page is not None]
    if len(paged_segments) < 3:
        return set(), set()

    top_counter: Counter[str] = Counter()
    bottom_counter: Counter[str] = Counter()
    for segment in paged_segments:
        lines = [line.strip() for line in segment.text.splitlines() if line.strip()]
        if not lines:
            continue
        top_counter[lines[0]] += 1
        bottom_counter[lines[-1]] += 1

    threshold = max(3, int(len(paged_segments) * 0.2))
    top = {line for line, count in top_counter.items() if count >= threshold and len(line) <= 120}
    bottom = {line for line, count in bottom_counter.items() if count >= threshold and len(line) <= 120}
    return top, bottom


def _clean_segment_text(text: str, repeated_top: set[str], repeated_bottom: set[str]) -> str:
    text = strip_control_chars(text.replace("\r\n", "\n").replace("\r", "\n").replace("\u00ad", ""))
    text = re.sub(r"(?<=\w)-\n(?=[a-z])", "", text)
    lines = [line.rstrip() for line in text.splitlines()]
    lines = [line for line in lines if not PAGE_NUMBER_RE.match(line)]

    while lines and lines[0].strip() in repeated_top:
        lines.pop(0)
    while lines and lines[-1].strip() in repeated_bottom:
        lines.pop()

    cleaned = "\n".join(line.strip() for line in lines)
    cleaned = re.sub(r"[ \t]+\n", "\n", cleaned)
    return collapse_blank_lines(cleaned)
