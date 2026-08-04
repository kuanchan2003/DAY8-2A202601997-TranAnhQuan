"""
Task 8 — PageIndex Vectorless RAG.

Đăng ký tài khoản tại: https://pageindex.ai/
SDK & sample code: https://github.com/VectifyAI/PageIndex

PageIndex cho phép RAG mà không cần vector store — sử dụng
structural understanding của document thay vì embedding.

Cài đặt:
    pip install pageindex

Hướng dẫn:
    1. Đăng ký account tại pageindex.ai
    2. Lấy API key
    3. Upload documents
    4. Query sử dụng PageIndex API

Lưu ý: API `/retrieval` của PageIndex hiện đã deprecated (vẫn hoạt động, nhưng response
có field "deprecation" cảnh báo) và trả kết quả trong "retrieved_nodes" — mỗi node có
"relevant_contents": list[list[{section_title, relevant_content}]]. In response thật ra
(json.dumps(...)) trước khi viết logic parse, đừng đoán schema từ ví dụ code cũ.
"""

import json
import os
import time
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

PAGEINDEX_API_KEY = os.getenv("PAGEINDEX_API_KEY", "")
STANDARDIZED_DIR = Path(__file__).parent.parent / "data" / "standardized"
PROJECT_DIR = Path(__file__).parent.parent
UPLOAD_DIR = PROJECT_DIR / "data" / "pageindex_uploads"
DOCUMENTS_FILE = PROJECT_DIR / "data" / "pageindex_documents.json"


def _client():
    if not PAGEINDEX_API_KEY:
        raise RuntimeError("Thiếu PAGEINDEX_API_KEY trong file .env")
    try:
        from pageindex import PageIndexClient
    except ImportError as exc:
        raise RuntimeError("Chưa cài PageIndex SDK: pip install pageindex") from exc
    return PageIndexClient(api_key=PAGEINDEX_API_KEY)


def _markdown_to_pdf(md_file: Path) -> Path:
    """Convert Markdown to a simple Unicode PDF accepted by PageIndex."""
    try:
        from fpdf import FPDF
    except ImportError as exc:
        raise RuntimeError('Chưa cài fpdf2: pip install "fpdf2>=2.7.0"') from exc

    font_candidates = [
        Path("C:/Windows/Fonts/arial.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    ]
    font_path = next((path for path in font_candidates if path.exists()), None)
    if font_path is None:
        raise RuntimeError("Không tìm thấy font Unicode Arial/DejaVu để tạo PDF")

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    relative_name = "_".join(md_file.relative_to(STANDARDIZED_DIR).parts)
    pdf_path = UPLOAD_DIR / f"{Path(relative_name).stem}.pdf"
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    pdf.add_font("PageIndexFont", fname=str(font_path))
    pdf.set_font("PageIndexFont", size=11)
    for line in md_file.read_text(encoding="utf-8").splitlines():
        pdf.multi_cell(0, 6, text=line or " ")
    pdf.output(str(pdf_path))
    return pdf_path


def upload_documents():
    """
    Upload toàn bộ markdown documents lên PageIndex.
    """
    md_files = [p for p in STANDARDIZED_DIR.rglob("*.md") if p.stat().st_size]
    if not md_files:
        raise RuntimeError(
            "Không có file Markdown trong data/standardized; hãy chạy Task 3 trước"
        )

    client = _client()
    uploaded = []
    for md_file in md_files:
        pdf_path = _markdown_to_pdf(md_file)
        response = client.submit_document(str(pdf_path))
        doc_id = response.get("doc_id") or response.get("id")
        if not doc_id:
            raise RuntimeError(f"PageIndex không trả doc_id cho {md_file.name}")
        item = {"doc_id": doc_id, "source": str(md_file.relative_to(PROJECT_DIR))}
        uploaded.append(item)
        print(f"  ✓ Uploaded: {md_file.name} -> {doc_id}")

    DOCUMENTS_FILE.write_text(
        json.dumps(uploaded, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return uploaded


def _iter_relevant_items(value):
    """Flatten both current and older nested relevant_contents schemas."""
    if isinstance(value, dict):
        if value.get("relevant_content"):
            yield value
        for child in value.values():
            yield from _iter_relevant_items(child)
    elif isinstance(value, list):
        for child in value:
            yield from _iter_relevant_items(child)


def pageindex_search(query: str, top_k: int = 5) -> list[dict]:
    """
    Vectorless retrieval sử dụng PageIndex.
    Dùng làm fallback khi hybrid search không có kết quả tốt.

    Args:
        query: Câu truy vấn
        top_k: Số lượng kết quả tối đa

    Returns:
        List of {
            'content': str,
            'score': float,
            'metadata': dict,
            'source': 'pageindex'   # Đánh dấu nguồn retrieval
        }
    """
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query phải là chuỗi không rỗng")
    if top_k <= 0:
        return []
    if not DOCUMENTS_FILE.exists():
        raise RuntimeError("Chưa có doc_id; hãy chạy upload_documents() trước")

    documents = json.loads(DOCUMENTS_FILE.read_text(encoding="utf-8"))
    if not documents:
        return []
    client = _client()
    results = []

    for document in documents:
        doc_id = document["doc_id"]
        if not client.is_retrieval_ready(doc_id):
            continue
        response = client.submit_query(doc_id=doc_id, query=query.strip())
        retrieval_id = response.get("retrieval_id") or response.get("id")
        if not retrieval_id:
            continue

        deadline = time.monotonic() + 90
        retrieval = {}
        while time.monotonic() < deadline:
            retrieval = client.get_retrieval(retrieval_id)
            status = retrieval.get("status", "").lower()
            if status == "completed":
                break
            if status in {"failed", "error", "cancelled"}:
                break
            time.sleep(2)

        for node in retrieval.get("retrieved_nodes", []):
            for item in _iter_relevant_items(node.get("relevant_contents", [])):
                content = item.get("relevant_content", "").strip()
                if content:
                    rank = len(results) + 1
                    results.append({
                        "content": content,
                        "score": 1.0 / rank,
                        "metadata": {
                            "section": item.get("section_title") or node.get("title"),
                            "page": item.get("page_index"),
                            "doc_id": doc_id,
                            "document": document.get("source"),
                        },
                        "source": "pageindex",
                    })

    return results[:top_k]


if __name__ == "__main__":
    if not PAGEINDEX_API_KEY:
        print("⚠ Hãy set PAGEINDEX_API_KEY trong file .env")
        print("  Đăng ký tại: https://pageindex.ai/")
    else:
        print("Uploading documents...")
        upload_documents()

        print("\nTest query:")
        results = pageindex_search("tuition fee payment methods", top_k=3)
        for r in results:
            print(f"[{r['score']:.3f}] {r['content'][:100]}...")
