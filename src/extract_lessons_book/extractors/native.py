from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path

from bs4 import BeautifulSoup
from docx import Document
from striprtf.striprtf import rtf_to_text

from ..formats import SourceKind
from ..models import BookDocument, BookSection, BookSegment
from ..utils import collapse_blank_lines, read_text, slugify

HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")


def extract_native_document(path: Path, kind: SourceKind) -> BookDocument:
    dispatch = {
        SourceKind.TXT: extract_txt,
        SourceKind.MARKDOWN: extract_markdown,
        SourceKind.HTML: extract_html,
        SourceKind.DOCX: extract_docx,
        SourceKind.RTF: extract_rtf,
        SourceKind.FB2: extract_fb2,
    }
    if kind not in dispatch:
        raise ValueError(f"No native extractor for {kind.value}")
    return dispatch[kind](path)


def extract_txt(path: Path) -> BookDocument:
    title = path.stem.replace("_", " ").replace("-", " ").strip() or "Untitled"
    text = collapse_blank_lines(read_text(path))
    section = BookSection(
        section_id="section-1",
        title=title,
        segments=[BookSegment(source="native", text=text)],
    )
    return BookDocument(book_title=title, source_format=SourceKind.TXT.value, source_path=str(path), sections=[section])


def extract_markdown(path: Path) -> BookDocument:
    title = path.stem.replace("_", " ").replace("-", " ").strip() or "Untitled"
    sections: list[BookSection] = []
    current_title = title
    current_lines: list[str] = []
    first_heading_used_as_title = False

    for raw_line in read_text(path).splitlines():
        match = HEADING_RE.match(raw_line)
        if not match:
            current_lines.append(raw_line)
            continue

        heading_text = match.group(2).strip()
        if match.group(1) == "#" and not first_heading_used_as_title and not current_lines and not sections:
            title = heading_text
            current_title = heading_text
            first_heading_used_as_title = True
            continue

        if _has_nonempty_content(current_lines):
            sections.append(
                BookSection(
                    section_id=slugify(current_title),
                    title=current_title,
                    segments=[BookSegment(source="native", text=collapse_blank_lines("\n".join(current_lines)))],
                )
            )
        current_title = heading_text
        current_lines = []

    if _has_nonempty_content(current_lines) or not sections:
        sections.append(
            BookSection(
                section_id=slugify(current_title),
                title=current_title,
                segments=[BookSegment(source="native", text=collapse_blank_lines("\n".join(current_lines)))],
            )
        )

    return BookDocument(
        book_title=title,
        source_format=SourceKind.MARKDOWN.value,
        source_path=str(path),
        sections=sections,
    )


def extract_html(path: Path) -> BookDocument:
    html = read_text(path)
    title, sections = sections_from_html(html, fallback_title=path.stem)
    return BookDocument(
        book_title=title,
        source_format=SourceKind.HTML.value,
        source_path=str(path),
        sections=sections,
    )


def sections_from_html(html: str, fallback_title: str) -> tuple[str, list[BookSection]]:
    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.get_text(" ", strip=True) if soup.title else fallback_title
    body = soup.body or soup

    sections: list[BookSection] = []
    current_title = title
    current_lines: list[str] = []

    for node in body.find_all(["h1", "h2", "h3", "h4", "h5", "h6", "p", "li", "blockquote", "pre"]):
        text = node.get_text(" ", strip=True)
        if not text:
            continue
        if node.name and node.name.startswith("h"):
            if current_lines:
                sections.append(
                    BookSection(
                        section_id=slugify(current_title),
                        title=current_title,
                        segments=[BookSegment(source="native", text=collapse_blank_lines("\n".join(current_lines)))],
                    )
                )
            current_title = text
            current_lines = []
        else:
            current_lines.append(text)

    if current_lines or not sections:
        fallback_text = collapse_blank_lines(body.get_text("\n", strip=True))
        text = collapse_blank_lines("\n".join(current_lines)) if current_lines else fallback_text
        sections.append(
            BookSection(
                section_id=slugify(current_title),
                title=current_title,
                segments=[BookSegment(source="native", text=text)],
            )
        )

    return title, sections


def _has_nonempty_content(lines: list[str]) -> bool:
    return any(line.strip() for line in lines)


def extract_docx(path: Path) -> BookDocument:
    document = Document(str(path))
    title = path.stem
    sections: list[BookSection] = []
    current_title = title
    current_lines: list[str] = []

    for paragraph in document.paragraphs:
        text = paragraph.text.strip()
        if not text:
            continue
        style_name = (paragraph.style.name or "").lower()
        if style_name.startswith("heading"):
            if current_lines:
                sections.append(
                    BookSection(
                        section_id=slugify(current_title),
                        title=current_title,
                        segments=[BookSegment(source="native", text=collapse_blank_lines("\n".join(current_lines)))],
                    )
                )
            current_title = text
            if not sections:
                title = text
            current_lines = []
        else:
            current_lines.append(text)

    if current_lines or not sections:
        sections.append(
            BookSection(
                section_id=slugify(current_title),
                title=current_title,
                segments=[BookSegment(source="native", text=collapse_blank_lines("\n".join(current_lines)))],
            )
        )

    return BookDocument(
        book_title=title,
        source_format=SourceKind.DOCX.value,
        source_path=str(path),
        sections=sections,
    )


def extract_rtf(path: Path) -> BookDocument:
    title = path.stem
    text = collapse_blank_lines(rtf_to_text(read_text(path)))
    section = BookSection(
        section_id=slugify(title),
        title=title,
        segments=[BookSegment(source="native", text=text)],
    )
    return BookDocument(book_title=title, source_format=SourceKind.RTF.value, source_path=str(path), sections=[section])


def extract_fb2(path: Path) -> BookDocument:
    root = ET.parse(path).getroot()
    namespace = {}
    if root.tag.startswith("{"):
        namespace = {"fb": root.tag.split("}")[0].strip("{")}

    title_node = root.find(".//fb:description/fb:title-info/fb:book-title", namespace) or root.find(".//book-title")
    title = title_node.text.strip() if title_node is not None and title_node.text else path.stem

    sections: list[BookSection] = []
    candidates = root.findall(".//fb:body/fb:section", namespace) or root.findall(".//body/section")
    for index, section_node in enumerate(candidates, start=1):
        heading_node = section_node.find("./fb:title", namespace) or section_node.find("./title")
        heading = " ".join(part.strip() for part in heading_node.itertext()) if heading_node is not None else f"Section {index}"
        text = " ".join(part.strip() for part in section_node.itertext())
        text = collapse_blank_lines(text.replace(heading, "", 1).strip())
        if not text:
            continue
        sections.append(
            BookSection(
                section_id=slugify(heading or f"section-{index}"),
                title=heading or f"Section {index}",
                segments=[BookSegment(source="native", text=text)],
            )
        )

    if not sections:
        fallback_text = collapse_blank_lines(" ".join(part.strip() for part in root.itertext()))
        sections.append(
            BookSection(
                section_id=slugify(title),
                title=title,
                segments=[BookSegment(source="native", text=fallback_text)],
            )
        )

    return BookDocument(
        book_title=title,
        source_format=SourceKind.FB2.value,
        source_path=str(path),
        sections=sections,
    )
