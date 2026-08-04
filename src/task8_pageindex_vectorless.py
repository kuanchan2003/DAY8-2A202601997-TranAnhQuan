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
    2. Lấy API key, set PAGEINDEX_API_KEY trong .env
    3. Chạy `python -m src.task8_pageindex_vectorless` để upload documents + test query

Lưu ý: API `/retrieval` của PageIndex hiện đã deprecated (vẫn hoạt động, nhưng response
có field "deprecation" cảnh báo) và trả kết quả trong "retrieved_nodes" — mỗi node có
"relevant_contents": list[list[{section_title, relevant_content}]].

PageIndex chỉ nhận PDF (không nhận .md trực tiếp) — upload_documents() convert markdown
sang PDF bằng fpdf2 trước, dùng font Tahoma (Windows) để giữ được dấu tiếng Việt thay vì
font core Helvetica (chỉ hỗ trợ latin-1, sẽ làm hỏng chữ có dấu).
"""

import json
import os
import time
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

PAGEINDEX_API_KEY = os.getenv("PAGEINDEX_API_KEY", "")
STANDARDIZED_DIR = Path(__file__).parent.parent / "data" / "standardized"
<<<<<<< HEAD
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
=======
PDF_STAGING_DIR = Path(__file__).parent.parent / "data" / "pageindex_pdf"
DOC_IDS_FILE = Path(__file__).parent.parent / "data" / "pageindex_doc_ids.json"

# Font Unicode có sẵn trên Windows, hỗ trợ dấu tiếng Việt (core font Helvetica của
# fpdf2 chỉ hỗ trợ latin-1 → mất dấu). Nếu không tìm thấy, fallback về Helvetica.
_UNICODE_FONT_PATH = Path(r"C:\Windows\Fonts\tahoma.ttf")
>>>>>>> 23adc0f341f75638fc69ab0df8cad2f0dd5dca9e


def _wrap_long_tokens(line: str, max_len: int = 25) -> str:
    """Chèn khoảng trắng vào các "từ" quá dài (không có space) — vd dot-leader kiểu
    ToC "Payment Methods ....................." — vì fpdf2 chỉ wrap tại space và sẽ
    lỗi FPDFException nếu 1 token dài hơn bề rộng trang."""
    words = line.split(" ")
    fixed = []
    for w in words:
        if len(w) > max_len:
            fixed.extend(w[i:i + max_len] for i in range(0, len(w), max_len))
        else:
            fixed.append(w)
    return " ".join(fixed)


def _markdown_to_pdf(md_path: Path, pdf_path: Path) -> None:
    """Convert 1 file markdown sang PDF đơn giản (giữ nguyên text, bỏ syntax markdown)."""
    from fpdf import FPDF

    text = md_path.read_text(encoding="utf-8")

    pdf = FPDF()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)

    if _UNICODE_FONT_PATH.exists():
        pdf.add_font("Tahoma", "", str(_UNICODE_FONT_PATH))
        pdf.set_font("Tahoma", size=11)
        encode = lambda s: s  # noqa: E731 — unicode font, không cần fallback encode
    else:
        pdf.set_font("Helvetica", size=11)
        encode = lambda s: s.encode("latin-1", errors="replace").decode("latin-1")  # noqa: E731

    for line in text.split("\n"):
        # set_x trước mỗi dòng: nếu lần thử trước đó raise exception giữa chừng,
        # con trỏ x của fpdf2 có thể bị kẹt gần mép phải trang, khiến MỌI lần thử
        # sau đó (kể cả với token rất ngắn) đều lỗi "not enough horizontal space".
        pdf.set_x(pdf.l_margin)
        safe_line = encode(_wrap_long_tokens(line)) or " "
        try:
            pdf.multi_cell(0, 6, safe_line)
        except Exception:
            # Vẫn còn 1 token quá dài cho page width hiện tại (vd URL rất dài) —
            # chẻ nhỏ hơn nữa thay vì để cả file conversion crash vì 1 dòng.
            pdf.set_x(pdf.l_margin)
            pdf.multi_cell(0, 6, encode(_wrap_long_tokens(line, max_len=10)) or " ")

    pdf.output(str(pdf_path))


def _load_doc_ids() -> dict:
    if DOC_IDS_FILE.exists():
        return json.loads(DOC_IDS_FILE.read_text(encoding="utf-8"))
    return {}


def _save_doc_ids(doc_ids: dict) -> None:
    DOC_IDS_FILE.parent.mkdir(parents=True, exist_ok=True)
    DOC_IDS_FILE.write_text(json.dumps(doc_ids, indent=2, ensure_ascii=False), encoding="utf-8")


def upload_documents() -> dict:
    """
    Upload toàn bộ markdown documents (data/standardized/) lên PageIndex.

    Convert từng .md sang PDF tạm (data/pageindex_pdf/), submit lên PageIndex,
    lưu doc_id trả về vào data/pageindex_doc_ids.json để pageindex_search()
    dùng lại mà không cần upload lại mỗi lần.

    Returns:
        dict {relative_md_path: doc_id}
    """
<<<<<<< HEAD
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
=======
    if not PAGEINDEX_API_KEY:
        raise NotImplementedError(
            "PAGEINDEX_API_KEY chưa được set trong .env — đăng ký tại https://pageindex.ai/"
        )

    from pageindex.client import PageIndexClient

    client = PageIndexClient(api_key=PAGEINDEX_API_KEY)
    PDF_STAGING_DIR.mkdir(parents=True, exist_ok=True)

    doc_ids = _load_doc_ids()
    md_files = sorted(STANDARDIZED_DIR.rglob("*.md"))

    for md_file in md_files:
        rel_path = str(md_file.relative_to(STANDARDIZED_DIR))
        if rel_path in doc_ids:
            print(f"  ↷ Skip (đã upload): {rel_path}")
            continue

        pdf_path = PDF_STAGING_DIR / f"{md_file.stem}.pdf"
        _markdown_to_pdf(md_file, pdf_path)

        resp = client.submit_document(str(pdf_path))
        doc_id = resp.get("doc_id") or resp.get("id")
        doc_ids[rel_path] = doc_id
        print(f"  ✓ Uploaded: {rel_path} -> {doc_id}")

    _save_doc_ids(doc_ids)
    return doc_ids


def _wait_for_retrieval(client, retrieval_id: str, timeout_s: int = 60, poll_interval_s: int = 3) -> dict:
    """Poll get_retrieval() cho đến khi status == 'completed' hoặc hết timeout."""
    elapsed = 0
    while elapsed < timeout_s:
        result = client.get_retrieval(retrieval_id)
        if result.get("status") == "completed":
            return result
        time.sleep(poll_interval_s)
        elapsed += poll_interval_s
    raise TimeoutError(f"PageIndex retrieval {retrieval_id} không hoàn thành sau {timeout_s}s")
>>>>>>> 23adc0f341f75638fc69ab0df8cad2f0dd5dca9e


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
<<<<<<< HEAD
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
=======
    if not PAGEINDEX_API_KEY:
        raise NotImplementedError(
            "PAGEINDEX_API_KEY chưa được set trong .env — đăng ký tại https://pageindex.ai/"
        )

    doc_ids = _load_doc_ids()
    if not doc_ids:
        raise NotImplementedError("Chưa có document nào được upload — chạy upload_documents() trước")

    from pageindex.client import PageIndexClient

    client = PageIndexClient(api_key=PAGEINDEX_API_KEY)

    results: list[dict] = []
    rank = 0
    for rel_path, doc_id in doc_ids.items():
        submit_resp = client.submit_query(doc_id=doc_id, query=query)
        retrieval_id = submit_resp.get("retrieval_id") or submit_resp.get("id")
        retrieval = _wait_for_retrieval(client, retrieval_id)

        for node in retrieval.get("retrieved_nodes", []):
            for group in node.get("relevant_contents", []):
                for item in group:
                    rank += 1
                    # PageIndex không trả score trực tiếp — gán theo thứ hạng
                    # xuất hiện (giảm dần), tương tự cách RRF suy ra thứ hạng.
                    results.append({
                        "content": item.get("relevant_content", ""),
                        "score": round(1.0 / rank, 4),
                        "metadata": {
                            "source": rel_path,
                            "section": item.get("section_title"),
>>>>>>> 23adc0f341f75638fc69ab0df8cad2f0dd5dca9e
                        },
                        "source": "pageindex",
                    })

<<<<<<< HEAD
=======
    results.sort(key=lambda r: r["score"], reverse=True)
>>>>>>> 23adc0f341f75638fc69ab0df8cad2f0dd5dca9e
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
