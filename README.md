# Extract Lessons Book

`extract-lessons-book` ingests common ebook and document formats, normalizes them into one book representation, optionally uses `glmocr` for OCR-heavy inputs, and produces human-readable advice summaries and flowcharts with a long-context LLM.

## Supported Inputs

- `pdf`
- `epub`
- `txt`
- `md`
- `html`
- `docx`
- `rtf`
- `fb2`
- image folders
- `cbz`
- `mobi` and `azw3` through optional Calibre conversion

## Install

```bash
uv venv
source .venv/bin/activate
uv pip install -e ".[dev]"
```

If you want OCR support, install the `glmocr` CLI separately:

```bash
pip install glmocr
```

If you want `mobi` or `azw3` support, install Calibre so `ebook-convert` is available on `PATH`.

## Usage

Ingest a book and write normalized artifacts:

```bash
extract-lessons-book ingest ./book.epub --output ./out
```

Run the full pipeline with an OpenAI-compatible API:

```bash
export OPENAI_API_KEY=...
extract-lessons-book analyze ./book.pdf \
  --output ./out \
  --llm-model gpt-4.1 \
  --llm-base-url https://api.openai.com/v1
```

Run OCR-heavy ingestion with GLM-OCR MaaS explicitly:

```bash
extract-lessons-book ingest ./scan.pdf \
  --output ./out \
  --ocr-mode auto \
  --glmocr-mode maas \
  --glmocr-api-key "$ZHIPU_API_KEY"
```

Use Ollama as the self-hosted backend for GLM-OCR:

```bash
extract-lessons-book ingest ./scan.pdf \
  --output ./out \
  --ocr-mode auto \
  --glmocr-command .venv/bin/glmocr \
  --glmocr-ollama-model glm-ocr \
  --glmocr-ollama-host localhost \
  --glmocr-ollama-port 11434
```

This pipeline is specifically intended for low-confidence PDF pages: direct text extraction first, then GLM-OCR through Ollama only for the pages that score poorly.

### Ollama Note

The project still uses the official `glmocr` CLI and SDK for OCR orchestration. Ollama is the local model backend behind that pipeline.

The analyzer writes:

- `normalized-book.json`
- `assembled-book.txt`
- `advice.md`
- `flowchart.mmd` when requested
- `analysis.md`
- `run-metadata.json`

## Notes

- Human-readable Markdown is the default end-user output.
- JSON is still written for intermediate artifacts and debugging.
- PDF routing is hybrid: direct text extraction first, OCR only where needed.
