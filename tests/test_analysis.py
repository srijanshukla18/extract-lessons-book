from extract_lessons_book.models import BookDocument, BookSection, BookSegment, LLMSettings
from extract_lessons_book.pipeline import analyze_document


class FakeLLM:
    def __init__(self):
        self.advice_calls = []
        self.synthesis_calls = []
        self.flowchart_calls = []

    def extract_advice(self, book_title: str, book_text: str) -> str:
        self.advice_calls.append((book_title, book_text))
        return "- Keep going."

    def synthesize_advice(self, book_title: str, chunk_markdown: list[str]) -> str:
        self.synthesis_calls.append((book_title, chunk_markdown))
        return "- Final advice."

    def generate_flowchart(self, book_title: str, advice_markdown: str) -> str:
        self.flowchart_calls.append((book_title, advice_markdown))
        return "flowchart TD\n  A --> B"


def test_analyze_document_uses_hierarchical_mode_for_long_books(monkeypatch):
    book = BookDocument(
        book_title="Long Book",
        source_format="txt",
        sections=[
            BookSection(section_id="one", title="One", segments=[BookSegment(source="native", text="A" * 200)]),
            BookSection(section_id="two", title="Two", segments=[BookSegment(source="native", text="B" * 200)]),
        ],
    )
    fake_llm = FakeLLM()
    monkeypatch.setattr("extract_lessons_book.pipeline.OpenAICompatibleLLM", lambda settings: fake_llm)

    result = analyze_document(
        book,
        LLMSettings(model="fake-model", api_key="test", max_single_pass_chars=100, max_chunk_chars=150),
        analysis_mode="both",
    )

    assert result.metadata["strategy"] == "hierarchical"
    assert len(fake_llm.advice_calls) == 2
    assert len(fake_llm.synthesis_calls) == 1
    assert result.flowchart_mermaid == "flowchart TD\n  A --> B"
