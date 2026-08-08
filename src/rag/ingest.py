"""
Knowledge-base ingestion pipeline.

Flow: raw document -> clean text -> fixed-size overlapping chunks -> embed
(via ChromaDB's embedding function) -> upsert into the vector store.

Chunking strategy: simple word-count windows with overlap. This is
intentionally simple and dependency-light; swap in a semantic/recursive
splitter (e.g. LangChain's RecursiveCharacterTextSplitter) if document
quality demands it.
"""
import hashlib
from pathlib import Path

from src.rag.vectorstore import upsert_chunks
from src.utils.logger import get_logger

logger = get_logger(__name__)

CHUNK_SIZE_WORDS = 220
CHUNK_OVERLAP_WORDS = 40


def chunk_text(text: str, chunk_size: int = CHUNK_SIZE_WORDS, overlap: int = CHUNK_OVERLAP_WORDS) -> list[str]:
    words = text.split()
    if not words:
        return []
    chunks = []
    start = 0
    while start < len(words):
        end = start + chunk_size
        chunks.append(" ".join(words[start:end]))
        if end >= len(words):
            break
        start = end - overlap
    return chunks


def _chunk_id(source: str, index: int, chunk: str) -> str:
    digest = hashlib.sha256(f"{source}:{index}:{chunk[:50]}".encode()).hexdigest()[:16]
    return f"{Path(source).stem}-{index}-{digest}"


def ingest_document(source_path: str, category: str = "general") -> int:
    """Ingest a single text/markdown file into the vector store. Returns chunk count."""
    text = Path(source_path).read_text(encoding="utf-8")
    chunks = chunk_text(text)
    if not chunks:
        logger.warning("empty_document_skipped", source=source_path)
        return 0

    ids = [_chunk_id(source_path, i, c) for i, c in enumerate(chunks)]
    metadatas = [{"source": Path(source_path).name, "category": category, "chunk_index": i} for i in range(len(chunks))]

    upsert_chunks(ids=ids, documents=chunks, metadatas=metadatas)
    logger.info("document_ingested", source=source_path, chunks=len(chunks))
    return len(chunks)


def ingest_directory(directory: str, category: str = "general") -> int:
    """Ingest every .md/.txt file in a directory. Returns total chunk count."""
    total = 0
    for path in sorted(Path(directory).glob("**/*")):
        if path.suffix.lower() in {".md", ".txt"} and path.is_file():
            total += ingest_document(str(path), category=category)
    return total
