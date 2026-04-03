from __future__ import annotations

from .models import AdviceReport, AnalysisResult, BookDocument


def assemble_book_text(book: BookDocument) -> str:
    parts: list[str] = [f"[BOOK TITLE]\n{book.book_title}"]
    if book.author:
        parts.append(f"[AUTHOR]\n{book.author}")
    parts.append(f"[SOURCE FORMAT]\n{book.source_format}")

    for section in book.sections:
        parts.append(f"[SECTION: {section.title}]")
        for segment in section.segments:
            marker = None
            if segment.page is not None:
                marker = f"[PAGE {segment.page}][SOURCE={segment.source}]"
            elif segment.source:
                marker = f"[SOURCE={segment.source}]"
            if marker:
                parts.append(marker)
            if segment.text.strip():
                parts.append(segment.text.strip())

    return "\n\n".join(part for part in parts if part.strip()).strip() + "\n"


def render_advice_markdown(report: AdviceReport) -> str:
    return f"# {report.book_title}\n\n## Practical Advice\n\n{report.markdown.strip()}\n"


def render_analysis_markdown(result: AnalysisResult) -> str:
    parts = [f"# {result.book.book_title}", "", "## Source", "", f"- Format: `{result.book.source_format}`"]
    if result.book.author:
        parts.append(f"- Author: {result.book.author}")
    if result.book.warnings:
        parts.extend(["", "## Warnings", ""])
        parts.extend(f"- {warning}" for warning in result.book.warnings)

    if result.advice is not None:
        parts.extend(["", "## Practical Advice", "", result.advice.markdown.strip()])
    if result.flowchart_mermaid:
        parts.extend(["", "## Flowchart", "", "```mermaid", result.flowchart_mermaid.strip(), "```"])
    return "\n".join(parts).rstrip() + "\n"
