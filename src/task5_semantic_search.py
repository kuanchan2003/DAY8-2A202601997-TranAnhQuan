"""Task 5 - dense semantic retrieval with cosine similarity and optional HyDE."""

from __future__ import annotations

import os
from functools import lru_cache

from .task4_chunking_indexing import CHROMA_DIR, COLLECTION_NAME, EMBEDDING_MODEL


@lru_cache(maxsize=1)
def get_embedding_model():
    """Load and reuse the same embedding model configured by Task 4."""
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError as exc:
        raise RuntimeError(
            "sentence-transformers is not installed. Run: pip install -r requirements.txt"
        ) from exc
    return SentenceTransformer(EMBEDDING_MODEL)


@lru_cache(maxsize=1)
def get_collection():
    """Open the persistent Chroma collection created by Task 4."""
    try:
        import chromadb
    except ImportError as exc:
        raise RuntimeError(
            "chromadb is not installed. Run: pip install -r requirements.txt"
        ) from exc

    client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    return client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )


def generate_hypothetical_document(query: str) -> str:
    """Generate a hypothetical answer for HyDE, falling back to the query."""
    try:
        from openai import OpenAI

        response = OpenAI().chat.completions.create(
            model=os.getenv("HYDE_MODEL", "gpt-4o-mini"),
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Write a short factual passage that could answer the user's "
                        "question. Do not mention that it is hypothetical."
                    ),
                },
                {"role": "user", "content": query},
            ],
            temperature=0,
        )
        text = response.choices[0].message.content
        return text.strip() if text and text.strip() else query
    except Exception:
        # HyDE is optional; retrieval still works without an API key/network.
        return query


def _hyde_enabled() -> bool:
    return os.getenv("ENABLE_HYDE", "").strip().lower() in {"1", "true", "yes", "on"}


def semantic_search(query: str, top_k: int = 10) -> list[dict]:
    """Return top-k chunks ordered by cosine similarity.

    Set ENABLE_HYDE=true to embed a hypothetical answer instead of the raw query.
    The returned score is the original cosine similarity required by Task 9.
    """
    if not isinstance(query, str):
        raise TypeError("query must be a string")
    if not isinstance(top_k, int) or isinstance(top_k, bool):
        raise TypeError("top_k must be an integer")
    if not query.strip() or top_k <= 0:
        return []

    collection = get_collection()
    collection_size = collection.count()
    if collection_size == 0:
        return []

    search_text = generate_hypothetical_document(query) if _hyde_enabled() else query
    query_vector = get_embedding_model().encode(search_text).tolist()

    results = collection.query(
        query_embeddings=[query_vector],
        n_results=min(top_k, collection_size),
        include=["documents", "metadatas", "distances"],
    )

    documents = (results.get("documents") or [[]])[0]
    metadatas = (results.get("metadatas") or [[]])[0]
    distances = (results.get("distances") or [[]])[0]

    output = []
    for document, metadata, distance in zip(documents, metadatas, distances):
        # Chroma cosine distance -> cosine similarity.
        score = min(1.0, max(0.0, 1.0 - float(distance)))
        output.append(
            {
                "content": document,
                "score": round(score, 4),
                "metadata": metadata or {},
            }
        )

    output.sort(key=lambda item: item["score"], reverse=True)
    return output[:top_k]


if __name__ == "__main__":
    for item in semantic_search("what is the tuition fee", top_k=5):
        print(f"[{item['score']:.3f}] {item['content'][:100]}...")
