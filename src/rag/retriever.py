"""
Retrieval logic used by the AI agent's `search_knowledge_base` tool.

Applies a distance threshold so weakly-related chunks are dropped rather
than fed to the LLM as if they were confident matches — this reduces
hallucinated "grounded" answers.
"""
from dataclasses import dataclass

from src.rag.vectorstore import query

MAX_DISTANCE = 0.8  # cosine distance; lower = more similar. Empirically tuned; revisit with real traffic.


@dataclass
class RetrievedChunk:
    text: str
    source: str
    distance: float


def retrieve(question: str, top_k: int = 4) -> list[RetrievedChunk]:
    hits = query(question, n_results=top_k)
    results = []
    for hit in hits:
        if hit["distance"] is not None and hit["distance"] > MAX_DISTANCE:
            continue
        results.append(
            RetrievedChunk(
                text=hit["text"],
                source=hit["metadata"].get("source", "unknown"),
                distance=hit["distance"],
            )
        )
    return results


def format_context(chunks: list[RetrievedChunk]) -> str:
    if not chunks:
        return "No relevant knowledge base articles were found."
    parts = []
    for i, c in enumerate(chunks, start=1):
        parts.append(f"[{i}] (source: {c.source})\n{c.text}")
    return "\n\n".join(parts)
