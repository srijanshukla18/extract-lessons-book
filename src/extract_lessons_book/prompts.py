from __future__ import annotations

from textwrap import dedent


SYSTEM_PROMPT = dedent(
    """
    You read nonfiction books carefully and rewrite their practical advice for humans.
    Keep the author's meaning intact, compress repetition, and prefer concise Markdown over JSON.
    """
).strip()


def build_advice_prompt(book_title: str, book_text: str) -> str:
    return dedent(
        f"""
        Book title: {book_title}

        Task:
        Read the supplied nonfiction book text and extract the most practical, reusable advice.

        Requirements:
        - Return human-readable Markdown, not JSON.
        - Use a ranked bullet list.
        - Each bullet should be concrete and actionable.
        - Merge repeated ideas.
        - Ignore anecdotes unless they change the advice.
        - Infer obvious OCR mistakes from context when needed.
        - Keep the list compact and high signal.

        Book text:
        {book_text}
        """
    ).strip()


def build_synthesis_prompt(book_title: str, chunk_markdown: list[str]) -> str:
    chunks = "\n\n".join(
        f"### Chunk {index + 1}\n{markdown.strip()}" for index, markdown in enumerate(chunk_markdown)
    )
    return dedent(
        f"""
        Book title: {book_title}

        Task:
        You are given chunk-level practical advice extracted from one nonfiction book.
        Merge them into a single ranked Markdown bullet list for a human reader.

        Requirements:
        - Return Markdown only.
        - Remove overlap and duplication.
        - Preserve the strongest actionable ideas.
        - Keep the final list concise.

        Chunk advice:
        {chunks}
        """
    ).strip()


def build_flowchart_prompt(book_title: str, advice_markdown: str) -> str:
    return dedent(
        f"""
        Book title: {book_title}

        Task:
        Convert the distilled practical advice below into one coherent Mermaid flowchart.

        Requirements:
        - Return Mermaid flowchart syntax only.
        - Represent decisions where conditions matter.
        - Represent actions where the book recommends concrete steps.
        - Keep it compact.
        - Do not introduce ideas that are not in the advice.

        Advice:
        {advice_markdown}
        """
    ).strip()
