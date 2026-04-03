"""Book ingestion and lesson extraction pipeline."""

from .pipeline import analyze_book, ingest_book

__all__ = ["analyze_book", "ingest_book"]
