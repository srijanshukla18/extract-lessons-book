Design Doc

Title

Full-Book Nonfiction Advice Extraction from Common Ebook Formats Using Format-Native Extraction + GLM-OCR + Frontier Long-Context LLM

Goal

Given a nonfiction book in a common non-DRM format, build a pipeline that:

- accepts PDF, EPUB, TXT, Markdown, HTML, DOCX, RTF, and common image-based document inputs
- extracts clean full-book text using the right path for each format
- uses GLM-OCR only when OCR is actually needed
- feeds the normalized book text into a frontier long-context LLM
- returns either:
  - a bullet list of practical advice
  - a single flowchart of advice
  - or both

Why This Revision Exists

The previous plan treated GLM-OCR as the ingestion layer for the whole system.
That is too narrow.

GLM-OCR is a document parsing OCR model, not a universal ebook parser.
Based on the current official docs and model card, it is best used for:

- PDFs
- page images
- complex document layouts
- structured document parsing output

That means EPUB, TXT, Markdown, HTML, and other text-native formats should not go through OCR first.
They should be parsed directly and only normalized into the same downstream text representation.

Core Decisions

Decision 1

Support common ebook formats with a format router in front of OCR.

Decision 2

Prefer native text extraction whenever the source already contains usable text.

Decision 3

Use GLM-OCR for:

- scanned PDFs
- image-only pages
- mixed PDFs where some pages have poor or missing text layers
- cases where layout-aware Markdown extraction is materially better than plain text extraction

Decision 4

Normalize every source into one shared intermediate book representation before LLM analysis.

Decision 5

Prefer a single full-book LLM pass when the book fits the target model context window.
If it does not fit, fall back to chapter-level or section-level passes plus a final synthesis pass.

Decision 6

Do not claim support for DRM-protected formats.
Support only files the user can legally read and export.

Supported Input Formats

Tier 1: should work well

- PDF
- EPUB
- TXT
- Markdown
- HTML / HTM
- DOCX
- RTF

Tier 2: worth supporting if easy in the implementation

- MOBI
- AZW3
- FB2
- TIFF
- PNG / JPG / JPEG
- CBZ / image bundles

Non-Goals

- DRM removal
- perfect layout reconstruction for reflowable ebooks
- preserving every visual styling detail from the source
- using OCR on text-native files when plain extraction is available

High-Level Pipeline

Book file
   ->
Format detection + routing
   ->
Native text extraction OR PDF text extraction OR GLM-OCR
   ->
Normalized book representation
   ->
Light cleanup
   ->
Full-book assembly
   ->
Frontier long-context LLM
   ->
1) practical advice bullets
2) optional flowchart

Step 0: Format Detection and Routing

Before extraction, inspect:

- file extension
- MIME type
- whether the file is a container format
- whether a PDF has a usable text layer
- whether the source is page-based or reflowable

Routing rules:

1. If the file is text-native, parse directly.
2. If the file is an ebook container, unpack or convert it, then parse the ordered text content directly.
3. If the file is a PDF, choose between direct text extraction and OCR.
4. If the file is image-based, use GLM-OCR.

Step 1: Native Text Extraction Path

Use direct extraction for:

- TXT
- Markdown
- HTML
- EPUB
- DOCX
- RTF
- FB2
- other clearly text-bearing formats

Required behavior:

- preserve reading order
- preserve chapter or section breaks where possible
- preserve headings when available
- strip boilerplate that comes from packaging rather than book content

This path should avoid OCR entirely.

Step 2: Ebook Container Path

Use a container-aware parser or conversion step for:

- EPUB
- MOBI
- AZW3
- FB2

Required behavior:

- recover the spine or reading order
- extract the textual content of each chapter or section
- preserve chapter titles if present
- retain lightweight metadata such as title and author when available

If a format is difficult to parse natively, convert it to a simpler intermediate text-bearing format first, then continue with the normal pipeline.

Step 3: PDF Path

PDFs need a hybrid strategy.

Case A: Digital PDF with good text layer

Use direct PDF text extraction if:

- text density is high
- extracted text is readable
- the page is not mostly image content

Case B: Scanned PDF or broken text layer

Use GLM-OCR if:

- extracted text is missing
- extracted text is mostly garbage
- the document is image-based
- layout-aware extraction is needed

Case C: Mixed PDF

Route page-by-page:

- direct text extraction for clean digital pages
- GLM-OCR for pages that fail quality checks

This avoids paying the OCR cost for every page when only part of the book needs it.

Step 4: Image-Based Path

Use GLM-OCR for:

- PNG
- JPG / JPEG
- TIFF
- page image folders
- image bundles such as CBZ after expansion

For page-sequenced image inputs, preserve page order explicitly.

Step 5: GLM-OCR Usage Model

GLM-OCR should be treated as a document parsing component, not the reasoning model.

Recommended usage:

- use the official SDK rather than raw model-only inference for document parsing
- keep the Markdown output
- optionally retain layout JSON for debugging or future improvements

Operational constraints to respect:

- as of 2026-03-28, the official GLM-OCR docs list hosted input limits of:
  - single image up to 10 MB
  - PDF up to 50 MB
  - PDF length up to 100 pages
- large PDFs should be split into page batches before OCR when needed
- OCR results from multiple batches should be reassembled in exact order

Step 6: Normalized Intermediate Representation

All ingestion paths should converge into a single intermediate representation.

Recommended shape:

{
  "book_title": "",
  "author": "",
  "source_format": "",
  "sections": [
    {
      "section_id": "",
      "title": "",
      "page_start": null,
      "page_end": null,
      "segments": [
        {
          "source": "native|pdf_text|ocr",
          "page": null,
          "text": ""
        }
      ]
    }
  ]
}

Why this matters:

- every upstream parser can target the same structure
- the LLM prompt can remain stable across formats
- provenance is preserved for debugging and quality analysis

Step 7: Light Cleanup

Apply only simple cleanup before LLM analysis.

Examples:

- normalize whitespace
- remove repeated headers
- remove repeated footers
- remove standalone page numbers when safe
- repair common line-break and hyphenation artifacts
- drop empty or near-empty segments

Avoid heavy semantic rewriting before the LLM sees the text.

Step 8: Full-Book Assembly

Assemble the final text blob in a structure that preserves weak grounding.

Recommended format:

[BOOK TITLE]
...

[SECTION 1: Introduction]
...

[PAGE 12][SOURCE=ocr]
...

[PAGE 13][SOURCE=pdf_text]
...

[SECTION 2: ...]
...

This keeps the final prompt simple while preserving enough structure for traceability.

Step 9: LLM Reading Strategy

Primary path:

- send the whole normalized book text into a frontier long-context LLM

Fallback path:

- if the book exceeds context limits, summarize by chapter or section first
- then perform a final synthesis pass over the summaries

This is better than a hard "no chunking ever" rule because the system should still work on long books and messy source files.

Step 10A: Advice Bullet Extraction

Primary output mode:

A ranked bullet list of practical advice from the book.

Desired output shape

{
  "book_title": "",
  "advice_bullets": [
    {
      "action": "",
      "when": "",
      "why": ""
    }
  ]
}

Intended behavior

The model should:

- extract reusable practical advice
- compress repetition
- phrase ideas clearly
- preserve the author’s intended meaning
- distinguish advice from anecdotes, examples, and filler

Step 10B: Flowchart Extraction

Optional second output mode:

Turn the book’s practical advice into one coherent flowchart.

This flowchart should represent:

- decisions
- steps
- rules
- loops
- ordered action logic

Desired output shape

Mermaid example:

flowchart TD
  A[Problem appears] --> B{What kind of problem?}
  B -->|Type 1| C[Do action X]
  B -->|Type 2| D[Do action Y]
  C --> E[Review result]
  D --> E

Prompt 1: Extract Advice

You are reading the normalized full text of a nonfiction book.

Task:
Read the entire book and extract the most practical, reusable advice from it.

Requirements:
- Focus on actionable advice, principles, methods, and decision rules.
- Rewrite them clearly and tersely.
- Merge repeated ideas.
- Infer obvious OCR mistakes from context when needed.
- Keep the author’s intended meaning intact.
- Return the output as a ranked bullet list of practical advice.

Output JSON:
{
  "book_title": "",
  "advice_bullets": [
    {
      "action": "",
      "when": "",
      "why": ""
    }
  ]
}

Prompt 2: Generate Flowchart

You are given the distilled practical advice from a nonfiction book.

Task:
Convert the advice into one coherent flowchart.

Requirements:
- represent the practical system of the book
- use decisions where conditions matter
- use actions where the book recommends concrete steps
- keep it compact
- do not introduce outside ideas

Return Mermaid flowchart syntax.

Implementation Notes

- The ingestion layer is now the critical system boundary, not OCR alone.
- GLM-OCR is one extraction backend inside that ingestion layer.
- For PDFs, direct text extraction should be attempted before OCR.
- For EPUB and other reflowable formats, chapter-aware parsing is more important than page fidelity.
- For very large OCR jobs, page batching and deterministic reassembly are mandatory.

Acceptance Criteria

The system should be considered correct when it can:

- ingest a normal EPUB and produce full-book text without OCR
- ingest a normal TXT file and produce full-book text without OCR
- ingest a digital PDF and mostly avoid OCR
- ingest a scanned PDF and use GLM-OCR successfully
- ingest a mixed PDF and combine direct extraction with OCR
- preserve chapter or section order across all supported formats
- produce the same downstream advice extraction output shape regardless of source format
