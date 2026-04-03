from pathlib import Path

from docx import Document
from ebooklib import epub

from extract_lessons_book.extractors.ebooks import extract_ebook
from extract_lessons_book.extractors.native import extract_docx, extract_markdown
from extract_lessons_book.formats import SourceKind
from extract_lessons_book.models import IngestionOptions


def test_markdown_extractor_splits_headings(tmp_path: Path):
    path = tmp_path / "book.md"
    path.write_text("# Book Title\n\n## Start\nDo this.\n\n## Next\nDo that.\n", encoding="utf-8")

    book = extract_markdown(path)
    assert book.book_title == "Book Title"
    assert [section.title for section in book.sections] == ["Start", "Next"]


def test_docx_extractor_uses_heading_styles(tmp_path: Path):
    path = tmp_path / "book.docx"
    document = Document()
    document.add_heading("Book Title", level=1)
    document.add_paragraph("Opening paragraph.")
    document.add_heading("Second Section", level=2)
    document.add_paragraph("Follow-up paragraph.")
    document.save(path)

    book = extract_docx(path)
    assert book.book_title == "Book Title"
    assert [section.title for section in book.sections] == ["Book Title", "Second Section"]


def test_epub_extractor_reads_spine_order(tmp_path: Path):
    path = tmp_path / "book.epub"
    book = epub.EpubBook()
    book.set_identifier("test-id")
    book.set_title("EPUB Title")
    book.add_author("Author Name")

    chapter1 = epub.EpubHtml(title="Start", file_name="start.xhtml", content="<h1>Start</h1><p>First chapter.</p>")
    chapter2 = epub.EpubHtml(title="Finish", file_name="finish.xhtml", content="<h1>Finish</h1><p>Second chapter.</p>")
    book.add_item(chapter1)
    book.add_item(chapter2)
    book.toc = (chapter1, chapter2)
    book.spine = ["nav", chapter1, chapter2]
    book.add_item(epub.EpubNcx())
    book.add_item(epub.EpubNav())
    epub.write_epub(str(path), book)

    extracted = extract_ebook(path, SourceKind.EPUB, IngestionOptions())
    assert extracted.book_title == "EPUB Title"
    assert extracted.author == "Author Name"
    assert [section.title for section in extracted.sections] == ["Start", "Finish"]
