"""
Thin wrapper around ChromaDB so the rest of the app depends on a small,
stable interface rather than the ChromaDB client API directly.
"""
from functools import lru_cache

import chromadb
from chromadb.utils import embedding_functions

from src.config import get_settings

COLLECTION_NAME = "support_knowledge_base"


@lru_cache
def get_chroma_client() -> chromadb.ClientAPI:
    settings = get_settings()
    return chromadb.PersistentClient(path=settings.chroma_persist_dir)


@lru_cache
def get_embedding_function():
    settings = get_settings()
    return embedding_functions.SentenceTransformerEmbeddingFunction(model_name=settings.embedding_model)


def get_collection():
    client = get_chroma_client()
    return client.get_or_create_collection(
        name=COLLECTION_NAME,
        embedding_function=get_embedding_function(),
        metadata={"hnsw:space": "cosine"},
    )


def upsert_chunks(ids: list[str], documents: list[str], metadatas: list[dict]) -> None:
    collection = get_collection()
    collection.upsert(ids=ids, documents=documents, metadatas=metadatas)


def query(text: str, n_results: int = 4) -> list[dict]:
    collection = get_collection()
    result = collection.query(query_texts=[text], n_results=n_results)
    hits = []
    docs = result.get("documents", [[]])[0]
    metas = result.get("metadatas", [[]])[0]
    dists = result.get("distances", [[]])[0]
    for doc, meta, dist in zip(docs, metas, dists):
        hits.append({"text": doc, "metadata": meta, "distance": dist})
    return hits
