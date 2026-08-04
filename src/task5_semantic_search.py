"""
Task 5 — Semantic Search Module + HyDE (Hypothetical Document Embeddings).

from __future__ import annotations

Yêu cầu:
    - Input: query string + top_k
    - Output: danh sách chunks có score, sorted descending
    - Phải tương thích với embedding model và vector store ở Task 4

Bonus (Role 2 — Data & Dense Search Dev): HyDE — thay vì embed thẳng câu hỏi
ngắn, dùng LLM sinh một đoạn văn bản "giả định" trả lời câu hỏi, rồi embed
đoạn đó để search. Văn phong của đoạn giả định gần với văn phong tài liệu thật
hơn văn phong câu hỏi, nên thường cho kết quả sát nghĩa hơn (Gao et al., 2022).
"""

import os

from dotenv import load_dotenv

from .task4_chunking_indexing import get_collection, get_embedding_model

load_dotenv()


def semantic_search(query: str, top_k: int = 10) -> list[dict]:
    """Return top-k chunks ordered by cosine similarity.

    Set ENABLE_HYDE=true to embed a hypothetical answer instead of the raw query.
    The returned score is the original cosine similarity required by Task 9.
    """
    Tìm kiếm ngữ nghĩa sử dụng vector similarity (Dense Retrieval).

    Sử dụng BAAI/bge-m3 để embed query, sau đó truy vấn ChromaDB theo
    Cosine Similarity để tìm các chunks có nội dung ngữ nghĩa tương đồng.

    Args:
        query: Câu truy vấn
        top_k: Số lượng kết quả tối đa

    Returns:
        List of {
            'content': str,      # Nội dung chunk
            'score': float,      # Cosine similarity score [0, 1]
            'metadata': dict     # source, doc_type, chunk_index
        }
        Sorted by score descending.
    """
    # Bước 1: Embed query bằng cùng model ở Task 4 (BAAI/bge-m3)
    model = get_embedding_model()
    query_vector = model.encode(query).tolist()

    # Bước 2: Query ChromaDB bằng cosine similarity
    collection = get_collection()

    # Kiểm tra collection có data không
    if collection.count() == 0:
        return []

    results = collection.query(
        query_embeddings=[query_vector],
        n_results=min(top_k, collection.count()),
        include=["documents", "metadatas", "distances"],
    )

    # Bước 3: Convert distances → similarity scores và return top_k
    # ChromaDB với hnsw:space=cosine trả về cosine DISTANCE [0, 2]
    # Cosine similarity = 1 - (cosine distance / 2) để normalize về [0, 1]
    output = []
    for doc, meta, dist in zip(
        results["documents"][0], results["metadatas"][0], results["distances"][0]
    ):
        score = max(0.0, 1.0 - dist / 2.0)
        output.append({
            "content": doc,
            "score": round(score, 4),
            "metadata": meta,
        })

    # Sort by score descending (should already be sorted, but ensure it)
    output.sort(key=lambda x: x["score"], reverse=True)
    return output[:top_k]


# =============================================================================
# HyDE — Hypothetical Document Embeddings
# =============================================================================

# Model qua OpenRouter dùng để sinh đoạn văn bản giả định (":free" để không tốn credit)
HYDE_MODEL = "google/gemma-3-27b-it:free"

HYDE_SYSTEM_PROMPT = """Bạn viết một đoạn văn bản ngắn (3-5 câu) trả lời giả định
cho câu hỏi của người dùng, như thể đoạn đó được trích từ một tài liệu chính sách
hoặc thông báo chính thức của một trường đại học (học phí, học bổng, ký túc xá,
thư viện, đăng ký học phần...). Đoạn văn không cần chính xác tuyệt đối về số liệu —
mục đích chỉ là tạo ra văn phong và từ vựng gần với tài liệu thật, phục vụ cho việc
tìm kiếm ngữ nghĩa (không hiển thị cho người dùng cuối)."""


def _generate_hypothetical_document(query: str) -> str:
    """
    Sinh 1 đoạn văn bản giả định trả lời cho query, dùng làm "mồi" để embed.

    Trực giác HyDE: khoảng cách ngữ nghĩa giữa một câu hỏi ngắn và một đoạn
    tài liệu dài (văn phong khác nhau) thường lớn hơn khoảng cách giữa hai
    đoạn văn bản cùng văn phong. Cho LLM "đoán" trước một câu trả lời rồi
    embed câu trả lời đó thường bắt được các chunk liên quan tốt hơn embed
    thẳng câu hỏi gốc — đặc biệt hữu ích khi câu hỏi ngắn/mơ hồ.

    Không có OPENROUTER_API_KEY/OPENAI_API_KEY → fallback: trả lại chính query
    gốc, để semantic_search_hyde() suy biến về hành vi giống semantic_search()
    thường thay vì crash pipeline.
    """
    api_key = os.getenv("OPENROUTER_API_KEY") or os.getenv("OPENAI_API_KEY")
    if not api_key:
        return query

    try:
        from openai import OpenAI

        client = OpenAI(api_key=api_key, base_url="https://openrouter.ai/api/v1")
        response = client.chat.completions.create(
            model=HYDE_MODEL,
            messages=[
                {"role": "system", "content": HYDE_SYSTEM_PROMPT},
                {"role": "user", "content": query},
            ],
            temperature=0.3,
            max_tokens=200,
        )
        hypothetical = (response.choices[0].message.content or "").strip()
        return hypothetical or query
    except Exception as e:
        print(f"  ⚠ HyDE generation lỗi ({e}), fallback về embed query gốc")
        return query


def semantic_search_hyde(query: str, top_k: int = 10) -> list[dict]:
    """
    Semantic search dùng HyDE: embed đoạn văn bản giả định (do LLM sinh)
    thay vì embed thẳng câu hỏi gốc.

    Pipeline:
        1. LLM sinh đoạn văn bản giả định trả lời cho query
        2. Embed đoạn văn bản giả định bằng cùng model ở Task 4 (BAAI/bge-m3)
        3. Query ChromaDB bằng embedding đó (giống semantic_search)

    Args:
        query: Câu truy vấn gốc của người dùng
        top_k: Số lượng kết quả tối đa

    Returns:
        Cùng format với semantic_search(): list of
        {'content': str, 'score': float, 'metadata': dict}, sorted descending.
    """
    hypothetical_doc = _generate_hypothetical_document(query)

    model = get_embedding_model()
    query_vector = model.encode(hypothetical_doc).tolist()

    collection = get_collection()
    if collection.count() == 0:
        return []

    results = collection.query(
        query_embeddings=[query_vector],
        n_results=min(top_k, collection.count()),
        include=["documents", "metadatas", "distances"],
    )

    output = []
    for doc, meta, dist in zip(
        results["documents"][0], results["metadatas"][0], results["distances"][0]
    ):
        score = max(0.0, 1.0 - dist / 2.0)
        output.append({
            "content": doc,
            "score": round(score, 4),
            "metadata": meta,
        })

    output.sort(key=lambda x: x["score"], reverse=True)
    return output[:top_k]


if __name__ == "__main__":
    # Test
    queries = [
        "what is the tuition fee for engineering programs",
        "how to apply for scholarship at RMIT Vietnam",
        "library study room booking",
    ]
    for q in queries:
        print(f"\nQuery: {q}")
        print("  -- semantic_search (query gốc) --")
        results = semantic_search(q, top_k=3)
        for r in results:
            print(f"    [{r['score']:.3f}] {r['metadata'].get('source', '?')} | {r['content'][:80]}...")

        print("  -- semantic_search_hyde (HyDE) --")
        hyde_results = semantic_search_hyde(q, top_k=3)
        for r in hyde_results:
            print(f"    [{r['score']:.3f}] {r['metadata'].get('source', '?')} | {r['content'][:80]}...")
