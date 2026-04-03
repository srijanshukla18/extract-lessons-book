from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from .assembly import assemble_book_text, render_advice_markdown, render_analysis_markdown
from .models import IngestionOptions, LLMSettings
from .pipeline import analyze_book, ingest_book
from .utils import ensure_directory, resolve_api_key, write_json


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "ingest":
            return _run_ingest(args)
        if args.command in {"analyze", "run"}:
            return _run_analyze(args)
        parser.error(f"Unknown command: {args.command}")
        return 2
    except Exception as exc:
        parser.exit(1, f"error: {exc}\n")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="extract-lessons-book")
    subparsers = parser.add_subparsers(dest="command", required=True)

    ingest_parser = subparsers.add_parser("ingest", help="Ingest a book and write normalized artifacts.")
    _add_ingestion_arguments(ingest_parser)

    analyze_parser = subparsers.add_parser("analyze", help="Run the full extraction and analysis pipeline.")
    _add_ingestion_arguments(analyze_parser)
    _add_analysis_arguments(analyze_parser)

    run_parser = subparsers.add_parser("run", help="Alias for analyze.")
    _add_ingestion_arguments(run_parser)
    _add_analysis_arguments(run_parser)
    return parser


def _add_ingestion_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("source", help="Path to the source book or directory.")
    parser.add_argument("--output", default="./out", help="Output directory.")
    parser.add_argument("--ocr-mode", choices=["auto", "force", "never"], default="auto")
    parser.add_argument("--glmocr-command", default="glmocr", help="GLM-OCR CLI command.")
    parser.add_argument("--glmocr-config", default=None, help="Optional GLM-OCR config YAML.")
    parser.add_argument("--glmocr-api-key", default=None, help="Optional GLM-OCR MaaS API key.")
    parser.add_argument("--glmocr-mode", choices=["maas", "selfhosted"], default=None, help="GLM-OCR mode.")
    parser.add_argument("--glmocr-ollama-model", default=None, help="Use Ollama as the self-hosted GLM-OCR backend with this model.")
    parser.add_argument("--glmocr-ollama-host", default="localhost", help="Ollama host for self-hosted GLM-OCR.")
    parser.add_argument("--glmocr-ollama-port", type=int, default=11434, help="Ollama port for self-hosted GLM-OCR.")
    parser.add_argument("--glmocr-ollama-path", default="/api/generate", help="Ollama generate API path.")
    parser.add_argument("--glmocr-enable-layout", action="store_true", help="Enable GLM-OCR layout detection in self-hosted mode.")
    parser.add_argument("--prefer-layout-ocr", action="store_true", help="Use OCR for PDFs even when text extraction succeeds.")
    parser.add_argument("--disable-calibre", action="store_true", help="Disable Calibre-based conversion for mobi/azw3.")
    parser.add_argument("--calibre-command", default="ebook-convert", help="Calibre conversion command.")


def _add_analysis_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--llm-model", required=True, help="Long-context analysis model.")
    parser.add_argument(
        "--llm-base-url",
        default=os.getenv("OPENAI_BASE_URL") or os.getenv("LLM_BASE_URL") or "https://api.openai.com/v1",
        help="OpenAI-compatible base URL.",
    )
    parser.add_argument("--llm-api-key", default=None, help="API key. Falls back to OPENAI_API_KEY or LLM_API_KEY.")
    parser.add_argument("--analysis-mode", choices=["advice", "flowchart", "both"], default="both")
    parser.add_argument("--max-single-pass-chars", type=int, default=400_000)
    parser.add_argument("--max-chunk-chars", type=int, default=150_000)
    parser.add_argument("--temperature", type=float, default=0.1)
    parser.add_argument("--timeout-seconds", type=int, default=300)


def _ingestion_options_from_args(args: argparse.Namespace) -> IngestionOptions:
    glmocr_mode = args.glmocr_mode
    glmocr_enable_layout = None
    glmocr_ocr_api_mode = None
    glmocr_ocr_api_host = None
    glmocr_ocr_api_port = None
    glmocr_ocr_api_path = None
    glmocr_ocr_api_url = None
    glmocr_ocr_model = None

    if args.glmocr_ollama_model:
        glmocr_mode = glmocr_mode or "selfhosted"
        glmocr_ocr_api_mode = "ollama_generate"
        glmocr_ocr_api_host = args.glmocr_ollama_host
        glmocr_ocr_api_port = args.glmocr_ollama_port
        glmocr_ocr_api_path = args.glmocr_ollama_path
        glmocr_ocr_model = args.glmocr_ollama_model
    if args.glmocr_enable_layout:
        glmocr_enable_layout = True

    return IngestionOptions(
        ocr_mode=args.ocr_mode,
        glmocr_command=args.glmocr_command,
        glmocr_config=args.glmocr_config,
        glmocr_api_key=args.glmocr_api_key,
        glmocr_mode=glmocr_mode,
        glmocr_enable_layout=glmocr_enable_layout,
        glmocr_ocr_api_mode=glmocr_ocr_api_mode,
        glmocr_ocr_api_host=glmocr_ocr_api_host,
        glmocr_ocr_api_port=glmocr_ocr_api_port,
        glmocr_ocr_api_path=glmocr_ocr_api_path,
        glmocr_ocr_api_url=glmocr_ocr_api_url,
        glmocr_ocr_model=glmocr_ocr_model,
        allow_calibre=not args.disable_calibre,
        calibre_command=args.calibre_command,
        prefer_layout_ocr=args.prefer_layout_ocr,
        output_dir=Path(args.output).expanduser().resolve(),
    )


def _run_ingest(args: argparse.Namespace) -> int:
    options = _ingestion_options_from_args(args)
    output_dir = ensure_directory(options.output_dir or Path(args.output).resolve())

    book = ingest_book(args.source, options)
    assembled = assemble_book_text(book)

    write_json(output_dir / "normalized-book.json", book.as_dict())
    (output_dir / "assembled-book.txt").write_text(assembled, encoding="utf-8")
    write_json(
        output_dir / "run-metadata.json",
        {
            "command": "ingest",
            "source": str(Path(args.source).expanduser()),
            "warnings": book.warnings,
            "source_format": book.source_format,
        },
    )
    return 0


def _run_analyze(args: argparse.Namespace) -> int:
    options = _ingestion_options_from_args(args)
    output_dir = ensure_directory(options.output_dir or Path(args.output).resolve())
    llm_settings = LLMSettings(
        model=args.llm_model,
        base_url=args.llm_base_url,
        api_key=resolve_api_key(args.llm_api_key),
        timeout_seconds=args.timeout_seconds,
        temperature=args.temperature,
        max_single_pass_chars=args.max_single_pass_chars,
        max_chunk_chars=args.max_chunk_chars,
    )

    result = analyze_book(args.source, options, llm_settings, analysis_mode=args.analysis_mode)
    write_json(output_dir / "normalized-book.json", result.book.as_dict())
    (output_dir / "assembled-book.txt").write_text(result.assembled_text, encoding="utf-8")
    if result.advice is not None and args.analysis_mode in {"advice", "both", "flowchart"}:
        (output_dir / "advice.md").write_text(render_advice_markdown(result.advice), encoding="utf-8")
    if result.flowchart_mermaid is not None:
        (output_dir / "flowchart.mmd").write_text(result.flowchart_mermaid.strip() + "\n", encoding="utf-8")
    (output_dir / "analysis.md").write_text(render_analysis_markdown(result), encoding="utf-8")
    write_json(output_dir / "run-metadata.json", result.as_dict())
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
