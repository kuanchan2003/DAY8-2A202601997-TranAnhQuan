"""
Task 6 — Lexical Search Module (BM25).

Mặc định sử dụng BM25. Nếu dùng phương pháp khác (TF-IDF, Elasticsearch,
Weaviate BM25 built-in), hãy giải thích cơ chế trong buổi demo → +5 bonus.

Cài đặt:
    pip install rank-bm25

BM25 hoạt động thế nào:
    - Term Frequency (TF): từ xuất hiện nhiều trong document → điểm cao
    - Inverse Document Frequency (IDF): từ hiếm → quan trọng hơn
    - Document length normalization: document dài không bị ưu tiên quá mức
    - Formula: score(q,d) = Σ IDF(qi) * (tf(qi,d) * (k1+1)) / (tf(qi,d) + k1*(1-b+b*|d|/avgdl))
    - k1=1.5 (term saturation), b=0.75 (length normalization) — mặc định của rank_bm25.BM25Okapi

Corpus dùng chung chunk_size/overlap với Task 4 (load_documents + chunk_documents từ
task4_chunking_indexing) để lexical search và semantic search (Task 5) so sánh trên
cùng đơn vị granularity — cần thiết cho RRF fusion ở Task 9.
"""

from rank_bm25 import BM25Okapi

from .task4_chunking_indexing import load_documents, chunk_documents

# Lazy-built singleton: (bm25_index, corpus) — tránh rebuild lại mỗi lần gọi search
_bm25_index: BM25Okapi | None = None
_corpus: list[dict] = []


def build_bm25_index(corpus: list[dict]) -> BM25Okapi:
    """
    Xây dựng BM25 index từ corpus.

    Args:
        corpus: List of {'content': str, 'metadata': dict}
    """
    tokenized_corpus = [doc["content"].lower().split() for doc in corpus]
    return BM25Okapi(tokenized_corpus)


def _get_index() -> tuple[BM25Okapi | None, list[dict]]:
    """Lazy-load corpus (từ data/standardized/, chunk giống Task 4) và build BM25 index."""
    global _bm25_index, _corpus
    if _bm25_index is None:
        documents = load_documents()
        _corpus = chunk_documents(documents)
        if _corpus:
            _bm25_index = build_bm25_index(_corpus)
    return _bm25_index, _corpus


def lexical_search(query: str, top_k: int = 10) -> list[dict]:
    """
    Tìm kiếm từ khóa sử dụng BM25.

    Args:
        query: Câu truy vấn
        top_k: Số lượng kết quả tối đa

    Returns:
        List of {
            'content': str,
            'score': float,      # BM25 score
            'metadata': dict
        }
        Sorted by score descending.
    """
    bm25, corpus = _get_index()
    if bm25 is None or not corpus:
        return []

    tokenized_query = query.lower().split()
    scores = bm25.get_scores(tokenized_query)

    ranked_indices = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)

    results = []
    for idx in ranked_indices[:top_k]:
        if scores[idx] <= 0:
            continue
        results.append({
            "content": corpus[idx]["content"],
            "score": float(scores[idx]),
            "metadata": corpus[idx]["metadata"],
        })
    return results


if __name__ == "__main__":
    # Test
    results = lexical_search("tuition fee payment methods", top_k=5)
    for r in results:
        print(f"[{r['score']:.3f}] {r['content'][:100]}...")
