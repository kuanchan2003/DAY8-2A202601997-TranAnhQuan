"""Task 8 — Vectorless fallback compatible with the PageIndex checkpoint.

The lab asks for PageIndex, but that service needs a separate API key.  This
module therefore has two backends behind the same ``pageindex_search`` API:

1. PageIndex, when ``PAGEINDEX_API_KEY`` and uploaded document ids exist.
2. A local, structure-aware BM25 fallback when only ``OPENAI_API_KEY`` is
   available.  Markdown headings become sections, so this path is vectorless
   and requires no embedding model or external account.

Both backends return the schema required by Tasks 8 and 9 and mark results
with ``source='pageindex'`` for backward compatibility with the assignment.
The metadata field ``backend`` tells the UI which backend actually ran.
"""

from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path

from dotenv import load_dotenv
from rank_bm25 import BM25Okapi

load_dotenv()

PROJECT_DIR = Path(__file__).parent.parent
STANDARDIZED_DIR = PROJECT_DIR / "data" / "standardized"
DOC_IDS_FILE = PROJECT_DIR / "data" / "pageindex_doc_ids.json"
PDF_STAGING_DIR = PROJECT_DIR / "data" / "pageindex_pdf"
PAGEINDEX_API_KEY = os.getenv("PAGEINDEX_API_KEY", "").strip()

_SECTION_CORPUS: list[dict] | None = None
_SECTION_INDEX: BM25Okapi | None = None


def _tokenize(text: str) -> list[str]:
    """Tokenize English/Vietnamese text while preserving numbers and symbols."""
    return re.findall(r"[\wÀ-ỹ%+.-]+", text.lower(), flags=re.UNICODE)


def _load_structured_sections() -> list[dict]:
    """Split Markdown files at headings and retain source/section metadata."""
    sections: list[dict] = []
    for md_file in sorted(STANDARDIZED_DIR.rglob("*.md")):
        lines = md_file.read_text(encoding="utf-8", errors="replace").splitlines()
        heading = md_file.stem
        buffer: list[str] = []

        def flush() -> None:
            content = "\n".join(buffer).strip()
            if content:
                sections.append(
                    {
                        "content": content,
                        "metadata": {
                            "source": md_file.name,
                            "path": str(md_file.relative_to(STANDARDIZED_DIR)),
                            "type": "legal" if "legal" in md_file.parts else "news",
                            "section": heading,
                            "backend": "local_structural",
                        },
                    }
                )

        for line in lines:
            if line.lstrip().startswith("#"):
                flush()
                buffer = []
                heading = line.lstrip("# ").strip() or heading
            buffer.append(line)
        flush()
    return sections


def _local_vectorless_search(query: str, top_k: int) -> list[dict]:
    """Rank Markdown sections using BM25; no embeddings or external API."""
    global _SECTION_CORPUS, _SECTION_INDEX
    if _SECTION_CORPUS is None:
        _SECTION_CORPUS = _load_structured_sections()
        tokenized = [_tokenize(item["content"]) for item in _SECTION_CORPUS]
        _SECTION_INDEX = BM25Okapi(tokenized) if tokenized else None

    if not _SECTION_CORPUS or _SECTION_INDEX is None:
        return []

    scores = _SECTION_INDEX.get_scores(_tokenize(query))
    ranked = sorted(range(len(scores)), key=lambda idx: scores[idx], reverse=True)
    results: list[dict] = []
    for idx in ranked:
        if scores[idx] <= 0:
            continue
        item = _SECTION_CORPUS[idx]
        results.append(
            {
                "content": item["content"],
                "score": float(scores[idx]),
                "metadata": dict(item["metadata"]),
                "source": "pageindex",
            }
        )
        if len(results) >= top_k:
            break
    return results


def _load_doc_ids() -> dict[str, str]:
    if not DOC_IDS_FILE.exists():
        return {}
    data = json.loads(DOC_IDS_FILE.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


def _save_doc_ids(doc_ids: dict[str, str]) -> None:
    """Persist PageIndex ids locally; the file is ignored by Git."""
    DOC_IDS_FILE.parent.mkdir(parents=True, exist_ok=True)
    DOC_IDS_FILE.write_text(
        json.dumps(doc_ids, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def _markdown_to_pdf(md_file: Path, pdf_file: Path) -> None:
    """Create a simple Unicode PDF when no matching source PDF is available."""
    from fpdf import FPDF

    font_candidates = [
        Path("C:/Windows/Fonts/tahoma.ttf"),
        Path("C:/Windows/Fonts/arial.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    ]
    font_path = next((path for path in font_candidates if path.exists()), None)
    if font_path is None:
        raise RuntimeError("Không tìm thấy font Unicode để tạo PDF cho PageIndex")

    pdf_file.parent.mkdir(parents=True, exist_ok=True)
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    pdf.add_font("PageIndexUnicode", fname=str(font_path))
    pdf.set_font("PageIndexUnicode", size=10)

    for raw_line in md_file.read_text(encoding="utf-8", errors="replace").splitlines():
        # fpdf2 can only wrap at whitespace. Split very long URLs/tokens first.
        words = []
        for word in raw_line.split():
            words.extend(word[pos:pos + 45] for pos in range(0, len(word), 45))
        line = " ".join(words) or " "
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(0, 5, text=line)
    pdf.output(str(pdf_file))


def upload_documents(wait_until_ready: bool = False, timeout_s: int = 900) -> dict[str, str]:
    """Upload all standardized documents once and persist their PageIndex ids.

    Existing PDFs in ``data/pageindex_pdf`` are reused. A Markdown file is
    converted to a simple PDF only when its matching PDF does not exist.
    """
    if not PAGEINDEX_API_KEY:
        raise RuntimeError("Thiếu PAGEINDEX_API_KEY trong .env")

    from pageindex import PageIndexClient

    md_files = sorted(path for path in STANDARDIZED_DIR.rglob("*.md") if path.stat().st_size)
    if not md_files:
        raise RuntimeError("Không có Markdown trong data/standardized; chạy Task 3 trước")

    client = PageIndexClient(api_key=PAGEINDEX_API_KEY)
    doc_ids = _load_doc_ids()

    for md_file in md_files:
        relative_path = md_file.relative_to(STANDARDIZED_DIR).as_posix()
        if doc_ids.get(relative_path):
            print(f"  [skip] {relative_path} đã có doc_id")
            continue

        pdf_file = PDF_STAGING_DIR / f"{md_file.stem}.pdf"
        if not pdf_file.exists():
            _markdown_to_pdf(md_file, pdf_file)

        response = client.submit_document(str(pdf_file))
        doc_id = response.get("doc_id") or response.get("id")
        if not doc_id:
            raise RuntimeError(f"PageIndex không trả doc_id cho {relative_path}: {response}")
        doc_ids[relative_path] = str(doc_id)
        _save_doc_ids(doc_ids)
        print(f"  [uploaded] {relative_path} -> {doc_id}")

    if wait_until_ready:
        pending = dict(doc_ids)
        deadline = time.monotonic() + timeout_s
        while pending and time.monotonic() < deadline:
            for relative_path, doc_id in list(pending.items()):
                try:
                    if client.is_retrieval_ready(doc_id):
                        print(f"  [ready] {relative_path}")
                        pending.pop(relative_path)
                except Exception as exc:
                    print(f"  [waiting] {relative_path}: {exc}")
            if pending:
                time.sleep(10)
        if pending:
            names = ", ".join(pending)
            raise TimeoutError(f"PageIndex chưa xử lý xong sau {timeout_s}s: {names}")

    return doc_ids


def _pageindex_search(query: str, top_k: int) -> list[dict]:
    """Query already-uploaded PageIndex documents when that backend is configured."""
    from pageindex.client import PageIndexClient

    doc_ids = _load_doc_ids()
    if not doc_ids:
        return []

    client = PageIndexClient(api_key=PAGEINDEX_API_KEY)
    results: list[dict] = []
    for relative_path, doc_id in doc_ids.items():
        response = client.submit_query(doc_id=doc_id, query=query)
        retrieval_id = response.get("retrieval_id") or response.get("id")
        if not retrieval_id:
            continue

        deadline = time.monotonic() + 60
        retrieval: dict = {}
        while time.monotonic() < deadline:
            retrieval = client.get_retrieval(retrieval_id)
            status = str(retrieval.get("status", "")).lower()
            if status == "completed":
                break
            if status in {"failed", "error", "cancelled"}:
                retrieval = {}
                break
            time.sleep(2)

        for node in retrieval.get("retrieved_nodes", []):
            groups = node.get("relevant_contents", [])
            for group in groups:
                items = group if isinstance(group, list) else [group]
                for item in items:
                    if not isinstance(item, dict):
                        continue
                    content = str(item.get("relevant_content", "")).strip()
                    if not content:
                        continue
                    results.append(
                        {
                            "content": content,
                            "score": 1.0 / (len(results) + 1),
                            "metadata": {
                                "source": relative_path,
                                "section": item.get("section_title") or node.get("title"),
                                "doc_id": doc_id,
                                "backend": "pageindex_api",
                            },
                            "source": "pageindex",
                        }
                    )
                    if len(results) >= top_k:
                        return results
    return results


def pageindex_search(query: str, top_k: int = 5) -> list[dict]:
    """Return vectorless retrieval results for the Task 9 fallback."""
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query phải là chuỗi không rỗng")
    if not isinstance(top_k, int) or isinstance(top_k, bool):
        raise TypeError("top_k phải là số nguyên")
    if top_k <= 0:
        return []

    if PAGEINDEX_API_KEY:
        try:
            api_results = _pageindex_search(query.strip(), top_k)
            if api_results:
                return api_results
        except Exception as exc:
            print(f"  [warning] PageIndex API không khả dụng ({exc}); dùng local vectorless fallback")

    return _local_vectorless_search(query.strip(), top_k)


if __name__ == "__main__":
    if PAGEINDEX_API_KEY:
        upload_documents(wait_until_ready=True)
    for result in pageindex_search("tuition fee payment", top_k=3):
        backend = result["metadata"].get("backend")
        print(f"[{result['score']:.3f}] [{backend}] {result['content'][:100]}...")
