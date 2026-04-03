from __future__ import annotations

import re
import tempfile
from pathlib import Path

from pypdf import PdfReader, PdfWriter

from ..models import BookDocument, BookSection, BookSegment, IngestionOptions
from ..ocr import GlmOcrCLI

EMPTY_FENCE_RE = re.compile(r"^\s*```(?:[a-zA-Z0-9_-]+)?\s*```?\s*$", re.DOTALL)


def extract_pdf_document(path: Path, options: IngestionOptions, ocr_engine: GlmOcrCLI | None) -> BookDocument:
    reader = PdfReader(str(path))
    metadata = reader.metadata or {}
    title = str(metadata.get("/Title") or path.stem).strip() or path.stem
    author = metadata.get("/Author")
    warnings: list[str] = []
    segments: list[BookSegment] = []

    with tempfile.TemporaryDirectory(prefix="pdf-pages-") as tmp_dir_name:
        tmp_dir = Path(tmp_dir_name)
        for page_number, page in enumerate(reader.pages, start=1):
            extracted_text = page.extract_text() or ""
            quality = score_text_quality(extracted_text, options.pdf_min_text_chars)
            use_ocr = _should_use_ocr(quality, options, ocr_engine)

            source = "pdf_text"
            final_text = extracted_text
            page_metadata = {"quality_score": round(quality, 3)}

            if use_ocr:
                if ocr_engine is None:
                    warnings.append(
                        f"Page {page_number} looked OCR-worthy but GLM-OCR was unavailable; kept direct PDF text."
                    )
                else:
                    single_page_pdf = tmp_dir / f"page-{page_number:04d}.pdf"
                    writer = PdfWriter()
                    writer.add_page(page)
                    with single_page_pdf.open("wb") as handle:
                        writer.write(handle)
                    parsed = ocr_engine.parse_document(single_page_pdf)
                    source, final_text, decision = choose_pdf_page_text(
                        base_text=extracted_text,
                        ocr_text=parsed.markdown,
                        force_replace=options.ocr_mode == "force",
                    )
                    page_metadata["ocr_attempted"] = True
                    page_metadata["ocr_decision"] = decision["reason"]
                    page_metadata["base_utility_score"] = round(decision["base_utility"], 3)
                    page_metadata["ocr_utility_score"] = round(decision["ocr_utility"], 3)
                    page_metadata["ocr_text_changed"] = decision["text_changed"]
                    if parsed.layout_json is not None:
                        page_metadata["ocr_layout"] = True

            segments.append(BookSegment(source=source, text=final_text, page=page_number, metadata=page_metadata))

    section = BookSection(
        section_id="pages",
        title="Pages",
        page_start=1 if segments else None,
        page_end=len(segments) if segments else None,
        segments=segments,
    )
    return BookDocument(
        book_title=title,
        author=str(author).strip() if author else None,
        source_format="pdf",
        source_path=str(path),
        metadata={"page_count": len(reader.pages)},
        warnings=warnings,
        sections=[section],
    )


def score_text_quality(text: str, min_chars: int) -> float:
    stripped = text.strip()
    if len(stripped) < min_chars:
        return 0.0

    non_space = [ch for ch in stripped if not ch.isspace()]
    if not non_space:
        return 0.0

    alnum_ratio = sum(ch.isalnum() for ch in non_space) / len(non_space)
    printable_ratio = sum(ch.isprintable() for ch in non_space) / len(non_space)
    word_lengths = [len(token) for token in stripped.split()]
    long_word_penalty = sum(length > 30 for length in word_lengths) / max(len(word_lengths), 1)
    density_score = min(len(stripped) / 1200, 1.0)

    score = (0.4 * alnum_ratio) + (0.3 * printable_ratio) + (0.3 * density_score) - (0.4 * long_word_penalty)
    return max(0.0, min(score, 1.0))


def _should_use_ocr(quality: float, options: IngestionOptions, ocr_engine: GlmOcrCLI | None) -> bool:
    if options.ocr_mode == "never":
        return False
    if options.ocr_mode == "force":
        return True
    if options.prefer_layout_ocr and ocr_engine is not None:
        return True
    return quality < options.pdf_quality_threshold


def choose_pdf_page_text(base_text: str, ocr_text: str, force_replace: bool = False) -> tuple[str, str, dict[str, float | bool | str]]:
    base_utility = score_page_utility(base_text)
    ocr_utility = score_page_utility(ocr_text)
    base_canonical = canonicalize_text(base_text)
    ocr_canonical = canonicalize_text(ocr_text)

    decision = {
        "base_utility": base_utility,
        "ocr_utility": ocr_utility,
        "text_changed": base_canonical != ocr_canonical,
        "reason": "",
    }

    if ocr_utility <= 0:
        decision["reason"] = "ocr_rejected_no_useful_text"
        return "pdf_text", base_text, decision

    if force_replace:
        decision["reason"] = "ocr_accepted_forced_mode"
        return "ocr", ocr_text, decision

    if not base_canonical:
        decision["reason"] = "ocr_accepted_empty_base"
        return "ocr", ocr_text, decision

    if ocr_canonical == base_canonical:
        if ocr_utility > base_utility + 0.2:
            decision["reason"] = "ocr_accepted_same_text_higher_utility"
            return "ocr", ocr_text, decision
        decision["reason"] = "ocr_rejected_no_material_change"
        return "pdf_text", base_text, decision

    if ocr_utility + 0.05 >= base_utility:
        decision["reason"] = "ocr_accepted_better_or_equivalent"
        return "ocr", ocr_text, decision

    decision["reason"] = "ocr_rejected_lower_utility"
    return "pdf_text", base_text, decision


def score_page_utility(text: str) -> float:
    stripped = text.strip()
    if not stripped or is_placeholder_text(stripped):
        return 0.0

    non_space = [ch for ch in stripped if not ch.isspace()]
    if not non_space:
        return 0.0

    alnum_ratio = sum(ch.isalnum() for ch in non_space) / len(non_space)
    alpha_ratio = sum(ch.isalpha() for ch in non_space) / len(non_space)
    markup_ratio = sum(ch in "<>`|" for ch in non_space) / len(non_space)
    word_count = len(re.findall(r"\b[\w’'-]+\b", stripped))
    char_score = min(len(stripped) / 500, 1.0)
    word_score = min(word_count / 60, 1.0)

    score = (0.35 * alnum_ratio) + (0.25 * alpha_ratio) + (0.2 * char_score) + (0.2 * word_score) - (0.4 * markup_ratio)
    return max(0.0, min(score, 1.0))


def is_placeholder_text(text: str) -> bool:
    stripped = text.strip()
    if not stripped:
        return True
    if EMPTY_FENCE_RE.match(stripped):
        return True
    if "<" in stripped and ">" in stripped:
        without_tags = re.sub(r"<[^>]+>", "", stripped).strip()
        if not without_tags:
            return True
    return False


def canonicalize_text(text: str) -> str:
    return "".join(ch.lower() for ch in text if ch.isalnum())
