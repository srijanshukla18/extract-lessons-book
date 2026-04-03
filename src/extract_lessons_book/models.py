from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class BookSegment:
    source: str
    text: str
    page: int | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class BookSection:
    section_id: str
    title: str
    segments: list[BookSegment]
    page_start: int | None = None
    page_end: int | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class BookDocument:
    book_title: str
    source_format: str
    sections: list[BookSection]
    author: str | None = None
    source_path: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class IngestionOptions:
    ocr_mode: str = "auto"
    glmocr_command: str = "glmocr"
    glmocr_config: str | None = None
    glmocr_api_key: str | None = None
    glmocr_mode: str | None = None
    glmocr_enable_layout: bool | None = None
    glmocr_ocr_api_mode: str | None = None
    glmocr_ocr_api_host: str | None = None
    glmocr_ocr_api_port: int | None = None
    glmocr_ocr_api_path: str | None = None
    glmocr_ocr_api_url: str | None = None
    glmocr_ocr_model: str | None = None
    allow_calibre: bool = True
    calibre_command: str = "ebook-convert"
    prefer_layout_ocr: bool = False
    pdf_min_text_chars: int = 80
    pdf_quality_threshold: float = 0.45
    output_dir: Path | None = None


@dataclass
class LLMSettings:
    model: str
    base_url: str = "https://api.openai.com/v1"
    api_key: str | None = None
    timeout_seconds: int = 300
    temperature: float = 0.1
    max_single_pass_chars: int = 400_000
    max_chunk_chars: int = 150_000


@dataclass
class AdviceReport:
    book_title: str
    markdown: str
    strategy: str
    chunk_count: int = 1

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class AnalysisResult:
    book: BookDocument
    assembled_text: str
    advice: AdviceReport | None = None
    flowchart_mermaid: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["book"] = self.book.as_dict()
        if self.advice is not None:
            payload["advice"] = self.advice.as_dict()
        return payload
