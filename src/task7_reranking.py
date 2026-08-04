"""
Task 7 — Reranking Module.

Chọn 1 trong các phương pháp:
    - Cross-encoder reranker: Jina Reranker v2 (multilingual) hoặc Qwen3-Reranker
    - MMR (Maximal Marginal Relevance): tự implement
    - RRF (Reciprocal Rank Fusion): tự implement — khuyến nghị vì không cần API key

Nếu dùng MMR hoặc RRF, đảm bảo hiểu và giải thích được cơ chế.

Lưu ý quan trọng về RRF (sẽ dùng lại ở Task 9): điểm RRF fused CHỈ phụ thuộc thứ hạng,
không phải độ tương đồng thật. Top-1 sau khi fuse luôn xấp xỉ 1/(k+1) ≈ 0.0164 (k=60),
bất kể nội dung đó có thật sự liên quan đến câu hỏi hay không. Đừng dùng điểm RRF để
quyết định fallback ở Task 9 — xem ghi chú ở đó.
"""

import math


def rerank_cross_encoder(
    query: str, candidates: list[dict], top_k: int = 5
) -> list[dict]:
    """
    Rerank candidates sử dụng cross-encoder model.

    Args:
        query: Câu truy vấn
        candidates: List of {'content': str, 'score': float, 'metadata': dict}
        top_k: Số lượng kết quả sau rerank

    Returns:
        List of top_k candidates, re-scored và sorted by rerank_score descending.
    """
    raise RuntimeError(
        "Cross-encoder không phải phương án được chọn cho dự án này; "
        "hãy dùng method='rrf' (mặc định) hoặc method='mmr'."
    )


def _cosine_similarity(left: list[float], right: list[float]) -> float:
    """Cosine similarity without NumPy, keeping the default install lightweight."""
    if len(left) != len(right) or not left:
        raise ValueError("Embedding vectors phải cùng dimension và không rỗng")
    dot = sum(a * b for a, b in zip(left, right))
    left_norm = math.sqrt(sum(value * value for value in left))
    right_norm = math.sqrt(sum(value * value for value in right))
    if left_norm == 0 or right_norm == 0:
        return 0.0
    return dot / (left_norm * right_norm)


def rerank_mmr(
    query_embedding: list[float],
    candidates: list[dict],
    top_k: int = 5,
    lambda_param: float = 0.7,
) -> list[dict]:
    """
    Maximal Marginal Relevance — chọn candidates vừa relevant vừa diverse.

    MMR = λ * sim(query, doc) - (1-λ) * max(sim(doc, selected_docs))

    Args:
        query_embedding: Vector embedding của query
        candidates: List of {'content': str, 'score': float, 'embedding': list, 'metadata': dict}
        top_k: Số lượng kết quả
        lambda_param: Trade-off giữa relevance (1.0) và diversity (0.0)

    Returns:
        List of top_k candidates selected by MMR.
    """
    if top_k <= 0 or not candidates:
        return []
    if not 0.0 <= lambda_param <= 1.0:
        raise ValueError("lambda_param phải nằm trong [0, 1]")
    if any("embedding" not in item for item in candidates):
        raise ValueError("Mỗi candidate phải có embedding để chạy MMR")

    selected: list[int] = []
    remaining = list(range(len(candidates)))
    selected_scores: dict[int, float] = {}

    while remaining and len(selected) < top_k:
        best_idx = remaining[0]
        best_score = float("-inf")
        for idx in remaining:
            embedding = candidates[idx]["embedding"]
            relevance = _cosine_similarity(query_embedding, embedding)
            diversity_penalty = max(
                (
                    _cosine_similarity(embedding, candidates[chosen]["embedding"])
                    for chosen in selected
                ),
                default=0.0,
            )
            score = lambda_param * relevance - (1.0 - lambda_param) * diversity_penalty
            if score > best_score:
                best_idx, best_score = idx, score
        selected.append(best_idx)
        remaining.remove(best_idx)
        selected_scores[best_idx] = best_score

    results = []
    for idx in selected:
        item = candidates[idx].copy()
        item["score"] = selected_scores[idx]
        results.append(item)
    return results


def rerank_rrf(
    ranked_lists: list[list[dict]], top_k: int = 5, k: int = 60
) -> list[dict]:
    """
    Reciprocal Rank Fusion — gộp kết quả từ nhiều ranker.

    RRF(d) = Σ 1 / (k + rank_r(d))

    Args:
        ranked_lists: List of ranked result lists (mỗi list từ 1 ranker)
        top_k: Số lượng kết quả cuối cùng
        k: Smoothing constant (default=60, từ paper Cormack et al. 2009)

    Returns:
        List of top_k candidates sorted by RRF score descending.
    """
    if not isinstance(top_k, int) or isinstance(top_k, bool):
        raise TypeError("top_k must be an integer")
    if not isinstance(k, int) or isinstance(k, bool):
        raise TypeError("k must be an integer")
    if k < 0:
        raise ValueError("k must be non-negative")
    if top_k <= 0 or not ranked_lists:
        return []

    rrf_scores: dict[str, float] = {}
    content_map: dict[str, dict] = {}
    first_seen: dict[str, int] = {}

    for ranked_list in ranked_lists:
        seen_in_ranker: set[str] = set()
        for rank, item in enumerate(ranked_list, start=1):
            if "content" not in item:
                raise ValueError("Every candidate must contain a 'content' field")

            key = item["content"]
            # Count a document at most once per ranker, but once for every
            # independent ranked list in which it appears.
            if key in seen_in_ranker:
                continue
            seen_in_ranker.add(key)

            if key not in content_map:
                content_map[key] = item.copy()
                first_seen[key] = len(first_seen)
            rrf_scores[key] = rrf_scores.get(key, 0.0) + 1.0 / (k + rank)

    ranked_contents = sorted(
        rrf_scores,
        key=lambda content: (-rrf_scores[content], first_seen[content]),
    )

    results = []
    for content in ranked_contents[:top_k]:
        result = content_map[content].copy()
        result["score"] = rrf_scores[content]
        results.append(result)
    return results


# =============================================================================
# Main rerank interface
# =============================================================================

def rerank(
    query: str,
    candidates: list[dict],
    top_k: int = 5,
    method: str = "rrf",  # "cross_encoder" | "mmr" | "rrf"
) -> list[dict]:
    """
    Unified reranking interface.

    Args:
        query: Câu truy vấn
        candidates: Danh sách candidates từ retrieval
        top_k: Số lượng kết quả sau rerank
        method: Phương pháp reranking

    Returns:
        List of top_k reranked candidates.
    """
    if method == "cross_encoder":
        return rerank_cross_encoder(query, candidates, top_k)
    elif method == "mmr":
        from .task4_chunking_indexing import embed_texts

        prepared = [item.copy() for item in candidates]
        missing = [idx for idx, item in enumerate(prepared) if "embedding" not in item]
        if missing:
            embeddings = embed_texts([prepared[idx]["content"] for idx in missing])
            for idx, embedding in zip(missing, embeddings):
                prepared[idx]["embedding"] = embedding
        query_embedding = embed_texts([query])[0]
        return rerank_mmr(query_embedding, prepared, top_k=top_k)
    elif method == "rrf":
        # A single candidate list is also a valid RRF input. Task 9 passes
        # multiple retrieval lists directly to rerank_rrf().
        return rerank_rrf([candidates], top_k=top_k)
    else:
        raise ValueError(f"Unknown rerank method: {method}")


if __name__ == "__main__":
    # Test with dummy data
    dummy_candidates = [
        {"content": "Tuition fee payment schedule", "score": 0.8, "metadata": {}},
        {"content": "Scholarship eligibility requirements", "score": 0.6, "metadata": {}},
        {"content": "Library study room booking guide", "score": 0.5, "metadata": {}},
    ]
    results = rerank("tuition fee payment", dummy_candidates, top_k=2)
    for r in results:
        print(f"[{r['score']:.3f}] {r['content']}")
