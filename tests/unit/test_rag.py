from src.rag.ingest import chunk_text
from src.rag.retriever import RetrievedChunk, format_context


def test_chunk_text_empty_returns_no_chunks():
    assert chunk_text("") == []


def test_chunk_text_short_text_single_chunk():
    text = "word " * 50
    chunks = chunk_text(text, chunk_size=220, overlap=40)
    assert len(chunks) == 1


def test_chunk_text_long_text_creates_overlapping_chunks():
    text = " ".join(f"word{i}" for i in range(500))
    chunks = chunk_text(text, chunk_size=220, overlap=40)
    assert len(chunks) >= 3
    # Overlap check: last words of chunk 1 should reappear at start of chunk 2.
    first_chunk_words = chunks[0].split()
    second_chunk_words = chunks[1].split()
    assert first_chunk_words[-1] in second_chunk_words[:45]


def test_format_context_empty_chunks_returns_fallback_message():
    result = format_context([])
    assert "No relevant" in result


def test_format_context_includes_source_labels():
    chunks = [RetrievedChunk(text="Refunds take 5-7 days.", source="faq.md", distance=0.1)]
    result = format_context(chunks)
    assert "faq.md" in result
    assert "Refunds take 5-7 days." in result
