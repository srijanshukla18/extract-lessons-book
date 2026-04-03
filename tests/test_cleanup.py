from extract_lessons_book.cleanup import clean_book
from extract_lessons_book.models import BookDocument, BookSection, BookSegment


def test_cleanup_removes_repeated_headers_footers_and_page_numbers():
    book = BookDocument(
        book_title="Test",
        source_format="pdf",
        sections=[
            BookSection(
                section_id="pages",
                title="Pages",
                segments=[
                    BookSegment(source="pdf_text", page=1, text="Book Header\n1\nUseful text one\nFooter"),
                    BookSegment(source="pdf_text", page=2, text="Book Header\n2\nUseful text two\nFooter"),
                    BookSegment(source="pdf_text", page=3, text="Book Header\n3\nUseful text three\nFooter"),
                ],
            )
        ],
    )

    cleaned = clean_book(book)
    texts = [segment.text for segment in cleaned.sections[0].segments]
    assert texts == ["Useful text one", "Useful text two", "Useful text three"]
