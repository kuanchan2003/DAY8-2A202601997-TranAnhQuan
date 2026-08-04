"""
Task 4 — Chunking & Indexing vào Vector Store.

Hướng dẫn:
    1. Đọc toàn bộ markdown files từ data/standardized/
    2. Chọn 1 chunking strategy (giải thích lý do)
    3. Chọn 1 embedding model (giải thích lý do)
    4. Index vào vector store (ChromaDB khuyến cáo — đơn giản, local, không cần Docker)

Chunking options (langchain-text-splitters):
    - RecursiveCharacterTextSplitter: an toàn, phổ biến
    - MarkdownHeaderTextSplitter: tốt cho file có heading
    - SemanticChunker: dùng embedding để tách (nâng cao)

Embedding model options:
    - sentence-transformers/all-MiniLM-L6-v2 (384 dim, nhẹ)
    - BAAI/bge-m3 (1024 dim, multilingual, tốt cho cả tiếng Việt lẫn tiếng Anh)
    - OpenAI text-embedding-3-small (1536 dim, API)

Vector store options:
    - ChromaDB (khuyến cáo: đơn giản, local persistent, không cần Docker)
    - Weaviate (hỗ trợ hybrid search built-in, cần Docker/Cloud)
    - FAISS (chỉ dense search)

Cài đặt:
    pip install langchain-text-splitters chromadb openai

Lưu ý quan trọng: nếu sau này đổi corpus (đổi chủ đề, thêm/bớt tài liệu), phải XÓA
chroma_db/ cũ trước khi reindex — nếu không, chunk cũ và mới sẽ tồn tại lẫn lộn
trong cùng collection, retrieval sẽ trả về kết quả rác từ dữ liệu cũ.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

STANDARDIZED_DIR = Path(__file__).parent.parent / "data" / "standardized"
CHROMA_DIR = Path(__file__).parent.parent / "chroma_db"


# =============================================================================
# CONFIGURATION — Giải thích lựa chọn của bạn trong comment
# =============================================================================

# Chọn RecursiveCharacterTextSplitter vì:
# - An toàn, phổ biến, phù hợp với mọi loại văn bản
# - Tự động ưu tiên tách tại ranh giới ngữ nghĩa tự nhiên (đoạn văn, câu, từ)
# - chunk_size=800 đủ context cho một đoạn văn hoàn chỉnh
# - chunk_overlap=100 đảm bảo không bị mất thông tin tại ranh giới chunk
CHUNK_SIZE = 800        # 800 ký tự: vừa đủ context, không quá dài gây lost-in-the-middle
CHUNK_OVERLAP = 100     # 100 ký tự overlap: đảm bảo câu/ý không bị cắt đứt giữa 2 chunk
CHUNKING_METHOD = "recursive"  # "recursive" | "markdown_header" | "semantic"

# Chọn OpenAI text-embedding-3-small (qua API) vì:
# - Đã có sẵn OPENAI_API_KEY, không cần tải model local (~2-3GB, mạng chậm)
# - 1536 dimensions, chất lượng tốt, hỗ trợ đa ngôn ngữ (tiếng Việt + tiếng Anh)
# - Chi phí rất thấp (~$0.02 / 1M tokens), phù hợp corpus nhỏ của bài lab
EMBEDDING_MODEL = "text-embedding-3-small"
EMBEDDING_DIM = 1536

# ChromaDB: đơn giản, local persistent, không cần Docker, dễ dùng
VECTOR_STORE = "chromadb"
COLLECTION_NAME = "university_services_docs"


# =============================================================================
# IMPLEMENTATION
# =============================================================================

def get_openai_client():
    """Lazy-init OpenAI client (singleton)."""
    from openai import OpenAI
    return OpenAI(api_key=os.getenv("OPENAI_API_KEY"))


def embed_texts(texts: list[str]) -> list[list[float]]:
    """
    Embed một danh sách text bằng OpenAI text-embedding-3-small (API).

    Batch theo nhóm 100 texts/request (API cho phép tới 2048, nhưng giữ nhỏ
    để tránh timeout/rate-limit và dễ debug khi có lỗi).
    """
    client = get_openai_client()
    embeddings: list[list[float]] = []
    batch_size = 100
    for start in range(0, len(texts), batch_size):
        batch = texts[start:start + batch_size]
        response = client.embeddings.create(model=EMBEDDING_MODEL, input=batch)
        embeddings.extend([d.embedding for d in response.data])
    return embeddings


def get_collection():
    """Lấy ChromaDB collection (lazy init)."""
    import chromadb
    CHROMA_DIR.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )
    return collection


def load_documents() -> list[dict]:
    """
    Đọc toàn bộ markdown files từ data/standardized/.

    Returns:
        List of {'content': str, 'metadata': {'source': str, 'type': str}}
    """
    documents = []
    for md_file in STANDARDIZED_DIR.rglob("*.md"):
        content = md_file.read_text(encoding="utf-8")
        doc_type = "legal" if "legal" in str(md_file) else "news"
        documents.append({
            "content": content,
            "metadata": {
                "source": md_file.name,
                "type": doc_type,
                "path": str(md_file.relative_to(STANDARDIZED_DIR)),
            }
        })
    return documents


def chunk_documents(documents: list[dict]) -> list[dict]:
    """
    Chunk documents theo RecursiveCharacterTextSplitter.

    Returns:
        List of {'content': str, 'metadata': dict} — mỗi item là 1 chunk
    """
    from langchain_text_splitters import RecursiveCharacterTextSplitter

    # RecursiveCharacterTextSplitter ưu tiên tách tại ranh giới tự nhiên:
    # paragraph > newline > sentence > space > character
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        separators=["\n\n", "\n", ". ", " ", ""]
    )

    chunks = []
    for doc in documents:
        splits = splitter.split_text(doc["content"])
        for i, chunk_text in enumerate(splits):
            chunks.append({
                "content": chunk_text,
                "metadata": {**doc["metadata"], "chunk_index": i}
            })
    return chunks


def embed_chunks(chunks: list[dict]) -> list[dict]:
    """
    Embed toàn bộ chunks bằng OpenAI text-embedding-3-small (API).

    Returns:
        Mỗi chunk dict được thêm key 'embedding': list[float]
    """
    texts = [c["content"] for c in chunks]
    print(f"  Embedding {len(texts)} chunks với model {EMBEDDING_MODEL} (API)...")
    embeddings = embed_texts(texts)
    for chunk, emb in zip(chunks, embeddings):
        chunk["embedding"] = emb
    return chunks


def index_to_vectorstore(chunks: list[dict]):
    """
    Lưu chunks vào ChromaDB.
    """
    collection = get_collection()

    # Build IDs, documents, embeddings, metadatas
    ids = []
    for c in chunks:
        src = c["metadata"].get("source", "unknown")
        idx = c["metadata"].get("chunk_index", 0)
        ids.append(f"{src}_chunk_{idx}")

    # ChromaDB upsert in batches (max 5461 items per batch)
    batch_size = 500
    total = len(chunks)
    for start in range(0, total, batch_size):
        end = min(start + batch_size, total)
        batch_chunks = chunks[start:end]
        batch_ids = ids[start:end]

        collection.upsert(
            ids=batch_ids,
            documents=[c["content"] for c in batch_chunks],
            embeddings=[c["embedding"] for c in batch_chunks],
            metadatas=[c["metadata"] for c in batch_chunks],
        )
        print(f"  Indexed {end}/{total} chunks...")

    print(f"  ✓ Total in collection: {collection.count()} chunks")


def run_pipeline():
    """Chạy toàn bộ pipeline: load → chunk → embed → index."""
    print("=" * 50)
    print("Task 4: Chunking & Indexing")
    print(f"  Chunking: {CHUNKING_METHOD} (size={CHUNK_SIZE}, overlap={CHUNK_OVERLAP})")
    print(f"  Embedding: {EMBEDDING_MODEL} (dim={EMBEDDING_DIM})")
    print(f"  Vector Store: {VECTOR_STORE}")
    print("=" * 50)

    docs = load_documents()
    print(f"\n✓ Loaded {len(docs)} documents")

    if not docs:
        print("⚠ Không có documents! Hãy chạy Task 1, 2, 3 trước.")
        return

    chunks = chunk_documents(docs)
    print(f"✓ Created {len(chunks)} chunks")

    chunks = embed_chunks(chunks)
    print(f"✓ Embedded {len(chunks)} chunks")

    index_to_vectorstore(chunks)
    print("✓ Indexed to vector store")
    print(f"\n✓ Done! ChromaDB at: {CHROMA_DIR}")


if __name__ == "__main__":
    run_pipeline()
