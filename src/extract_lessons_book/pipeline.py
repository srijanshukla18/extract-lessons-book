from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .assembly import assemble_book_text
from .cleanup import clean_book
from .formats import SourceKind, detect_source_kind
from .llm import OpenAICompatibleLLM
from .models import AdviceReport, AnalysisResult, BookDocument, IngestionOptions, LLMSettings
from .ocr import GlmOcrCLI
from .extractors.ebooks import extract_ebook
from .extractors.images import extract_image_document
from .extractors.native import extract_native_document
from .extractors.pdf import extract_pdf_document


@dataclass
class TextChunk:
    label: str
    text: str


def ingest_book(source: str | Path, options: IngestionOptions | None = None) -> BookDocument:
    options = options or IngestionOptions()
    path = Path(source).expanduser().resolve()
    if not path.exists():
        raise FileNotFoundError(path)

    kind = detect_source_kind(path)
    ocr_engine = _maybe_build_ocr_engine(kind, options)

    if kind in {
        SourceKind.TXT,
        SourceKind.MARKDOWN,
        SourceKind.HTML,
        SourceKind.DOCX,
        SourceKind.RTF,
        SourceKind.FB2,
    }:
        book = extract_native_document(path, kind)
    elif kind in {SourceKind.EPUB, SourceKind.MOBI, SourceKind.AZW3}:
        book = extract_ebook(path, kind, options)
    elif kind == SourceKind.PDF:
        book = extract_pdf_document(path, options, ocr_engine)
    elif kind in {SourceKind.IMAGE, SourceKind.IMAGE_DIR, SourceKind.CBZ}:
        book = extract_image_document(path, kind, ocr_engine)
    else:
        raise ValueError(f"Unsupported input kind: {kind.value}")

    book.source_path = str(path)
    book.metadata["detected_kind"] = kind.value
    return clean_book(book)


def analyze_book(
    source: str | Path,
    ingestion_options: IngestionOptions,
    llm_settings: LLMSettings,
    analysis_mode: str = "both",
) -> AnalysisResult:
    book = ingest_book(source, ingestion_options)
    return analyze_document(book, llm_settings, analysis_mode=analysis_mode)


def analyze_document(book: BookDocument, llm_settings: LLMSettings, analysis_mode: str = "both") -> AnalysisResult:
    assembled_text = assemble_book_text(book)
    llm = OpenAICompatibleLLM(llm_settings)
    chunks = _chunk_book(book, llm_settings.max_chunk_chars)

    if len(assembled_text) <= llm_settings.max_single_pass_chars:
        advice_markdown = llm.extract_advice(book.book_title, assembled_text)
        strategy = "single_pass"
    else:
        partials = [llm.extract_advice(book.book_title, chunk.text) for chunk in chunks]
        advice_markdown = llm.synthesize_advice(book.book_title, partials)
        strategy = "hierarchical"

    advice = AdviceReport(
        book_title=book.book_title,
        markdown=advice_markdown.strip(),
        strategy=strategy,
        chunk_count=1 if strategy == "single_pass" else len(chunks),
    )

    flowchart = None
    if analysis_mode in {"flowchart", "both"}:
        flowchart = llm.generate_flowchart(book.book_title, advice.markdown).strip()

    return AnalysisResult(
        book=book,
        assembled_text=assembled_text,
        advice=advice if analysis_mode in {"advice", "both", "flowchart"} else None,
        flowchart_mermaid=flowchart,
        metadata={
            "analysis_mode": analysis_mode,
            "strategy": strategy,
            "chunk_count": 1 if strategy == "single_pass" else len(chunks),
        },
    )


def _maybe_build_ocr_engine(kind: SourceKind, options: IngestionOptions) -> GlmOcrCLI | None:
    needs_ocr = kind in {SourceKind.PDF, SourceKind.IMAGE, SourceKind.IMAGE_DIR, SourceKind.CBZ} or options.prefer_layout_ocr
    if not needs_ocr or options.ocr_mode == "never":
        return None
    engine = GlmOcrCLI(
        command=options.glmocr_command,
        config_path=options.glmocr_config,
        api_key=options.glmocr_api_key,
        mode=options.glmocr_mode,
        enable_layout=options.glmocr_enable_layout,
        ocr_api_mode=options.glmocr_ocr_api_mode,
        ocr_api_host=options.glmocr_ocr_api_host,
        ocr_api_port=options.glmocr_ocr_api_port,
        ocr_api_path=options.glmocr_ocr_api_path,
        ocr_api_url=options.glmocr_ocr_api_url,
        ocr_model=options.glmocr_ocr_model,
    )
    if engine.available():
        return engine
    if kind in {SourceKind.IMAGE, SourceKind.IMAGE_DIR, SourceKind.CBZ} or options.ocr_mode == "force":
        raise RuntimeError(
            f"GLM-OCR is required for {kind.value} inputs or forced OCR, but '{options.glmocr_command}' was not found."
        )
    return None


def _chunk_book(book: BookDocument, max_chars: int) -> list[TextChunk]:
    chunks: list[TextChunk] = []
    current_parts: list[str] = []
    current_size = 0
    current_labels: list[str] = []

    for section in book.sections:
        section_text = _render_section(section)
        if len(section_text) > max_chars:
            for piece_index, piece in enumerate(_chunk_section(section, max_chars), start=1):
                if current_parts:
                    chunks.append(TextChunk(label=", ".join(current_labels), text="\n\n".join(current_parts)))
                    current_parts = []
                    current_size = 0
                    current_labels = []
                chunks.append(TextChunk(label=f"{section.title} part {piece_index}", text=piece))
            continue

        if current_size + len(section_text) > max_chars and current_parts:
            chunks.append(TextChunk(label=", ".join(current_labels), text="\n\n".join(current_parts)))
            current_parts = []
            current_size = 0
            current_labels = []

        current_parts.append(section_text)
        current_labels.append(section.title)
        current_size += len(section_text)

    if current_parts:
        chunks.append(TextChunk(label=", ".join(current_labels), text="\n\n".join(current_parts)))

    return chunks or [TextChunk(label="full-book", text=assemble_book_text(book))]


def _chunk_section(section, max_chars: int) -> list[str]:
    pieces: list[str] = []
    current = [f"[SECTION: {section.title}]"]
    current_size = len(current[0])
    for segment in section.segments:
        marker = f"[PAGE {segment.page}][SOURCE={segment.source}]" if segment.page is not None else f"[SOURCE={segment.source}]"
        payload = f"{marker}\n{segment.text.strip()}".strip()
        if current_size + len(payload) > max_chars and len(current) > 1:
            pieces.append("\n\n".join(current))
            current = [f"[SECTION: {section.title}]"]
            current_size = len(current[0])
        current.append(payload)
        current_size += len(payload)
    if len(current) > 1:
        pieces.append("\n\n".join(current))
    return pieces


def _render_section(section) -> str:
    parts = [f"[SECTION: {section.title}]"]
    for segment in section.segments:
        if segment.page is not None:
            parts.append(f"[PAGE {segment.page}][SOURCE={segment.source}]")
        else:
            parts.append(f"[SOURCE={segment.source}]")
        parts.append(segment.text.strip())
    return "\n\n".join(part for part in parts if part.strip())
