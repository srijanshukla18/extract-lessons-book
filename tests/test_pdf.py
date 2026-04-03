from extract_lessons_book.extractors.pdf import choose_pdf_page_text


def test_choose_pdf_page_text_accepts_ocr_when_base_is_empty():
    source, text, decision = choose_pdf_page_text("", "LEAN THINKING\nBANISH WASTE")
    assert source == "ocr"
    assert text == "LEAN THINKING\nBANISH WASTE"
    assert decision["reason"] == "ocr_accepted_empty_base"


def test_choose_pdf_page_text_rejects_placeholder_ocr():
    source, text, decision = choose_pdf_page_text("", "```markdown\n\n```")
    assert source == "pdf_text"
    assert text == ""
    assert decision["reason"] == "ocr_rejected_no_useful_text"


def test_choose_pdf_page_text_rejects_same_text_without_material_gain():
    source, text, decision = choose_pdf_page_text("PART I\nLEAN PRINCIPLES", "PART I\n\nLEAN PRINCIPLES")
    assert source == "pdf_text"
    assert text == "PART I\nLEAN PRINCIPLES"
    assert decision["reason"] == "ocr_rejected_no_material_change"


def test_choose_pdf_page_text_accepts_ocr_when_it_fixes_a_low_quality_heading():
    source, text, decision = choose_pdf_page_text(
        "PARTJI\nFROM THINKING\nTO ACTION:\nTHE  LEAN  LEAP",
        "PART II\n\nFROM THINKING\nTO ACTION:\nTHE LEAN LEAP",
    )
    assert source == "ocr"
    assert text.startswith("PART II")
    assert decision["reason"] == "ocr_accepted_better_or_equivalent"
