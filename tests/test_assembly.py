from extract_lessons_book.assembly import assemble_book_text
from extract_lessons_book.models import BookDocument, BookSection, BookSegment


def test_assemble_book_text_includes_section_and_page_markers():
    book = BookDocument(
        book_title="My Book",
        author="Ada",
        source_format="epub",
        sections=[
            BookSection(
                section_id="intro",
                title="Intro",
                segments=[
                    BookSegment(source="native", text="Hello world"),
                    BookSegment(source="ocr", page=5, text="Scanned page"),
                ],
            )
        ],
    )

    assembled = assemble_book_text(book)
    assert "[BOOK TITLE]" in assembled
    assert "[SECTION: Intro]" in assembled
    assert "[PAGE 5][SOURCE=ocr]" in assembled
