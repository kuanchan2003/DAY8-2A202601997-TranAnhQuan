"""
RAG Evaluation Pipeline.

Framework: custom LLM-as-judge (dùng trực tiếp OpenAI client, không qua RAGAS).

Lý do không dùng RAGAS: `pip install ragas` (mọi phiên bản 0.1.x/0.2.x/0.4.x đã thử) trong
môi trường này bị lỗi import cứng `langchain_community.chat_models.vertexai` — module
không tồn tại trong bản langchain_community mà pip resolve, kể cả sau khi cài thêm
`langchain-google-vertexai`. Đây là bug đóng gói trong chuỗi import của ragas, không phải
lỗi cấu hình có thể sửa bằng cách cài thêm dependency. Thay vì tiếp tục tốn thời gian
cài đặt (mỗi lần thử tốn nhiều phút, có lần bị treo do pip resolver backtrack), pipeline
này tự implement 4 metrics tương đương bằng LLM-as-judge (kỹ thuật RAGAS cũng dùng nội bộ),
chạy trên hạ tầng OpenAI client đã có sẵn và đang hoạt động ổn định (Task 10).

Yêu cầu:
    1. Load golden_dataset.json (≥15 Q&A pairs)
    2. Chạy RAG pipeline trên từng question
    3. Evaluate với 4 metrics: faithfulness, answer_relevancy, context_recall, context_precision
    4. So sánh A/B ít nhất 2 configs
    5. Export results ra results.md

Mỗi metric = 1 lời gọi LLM (gpt-4o-mini, temperature=0, response_format=json_object) trả về
{"score": 0.0-1.0, "reasoning": str}. Với 17 câu hỏi x 2 configs x 4 metrics = 136 lời gọi
đánh giá + 34 lời gọi generation — dùng OPENAI_API_KEY trực tiếp (không qua OpenRouter free
tier) nên không bị giới hạn 50 request/ngày.
"""

import json
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from dotenv import load_dotenv  # noqa: E402

load_dotenv()

GOLDEN_DATASET_PATH = Path(__file__).parent / "golden_dataset.json"
RESULTS_PATH = Path(__file__).parent / "results.md"

JUDGE_MODEL = "gpt-4o-mini"

# 2 configs so sánh A/B — dùng chung LLM/prompt của Task 10 (generate_with_citation),
# chỉ khác retrieval_fn để cô lập ảnh hưởng của hybrid search + RRF + fallback:
#   - hybrid_rerank: Semantic (Task 5) + BM25 (Task 6) -> RRF merge (Task 7)
#                    -> vectorless fallback nếu cosine < 0.48 (Task 9, retrieve())
#   - dense_only:    Chỉ Semantic Search (Task 5), bỏ qua BM25/RRF/PageIndex fallback
CONFIGS = ["hybrid_rerank", "dense_only"]
METRIC_COLS = ["faithfulness", "answer_relevancy", "context_recall", "context_precision"]


def load_golden_dataset() -> list[dict]:
    """Load golden dataset từ JSON file."""
    with open(GOLDEN_DATASET_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def _run_config(question: str, config: str, top_k: int = 5) -> dict:
    """Chạy generate_with_citation() với 1 trong 2 retrieval config để so sánh A/B."""
    from src.task10_generation import generate_with_citation
    from src.task9_retrieval_pipeline import retrieve
    from src.task5_semantic_search import semantic_search

    if config == "hybrid_rerank":
        return generate_with_citation(question, top_k=top_k, retrieval_fn=retrieve)
    elif config == "dense_only":
        return generate_with_citation(question, top_k=top_k, retrieval_fn=semantic_search)
    else:
        raise ValueError(f"Unknown config: {config}")


# =============================================================================
# LLM-as-judge — 4 metrics tương đương RAGAS, tự implement bằng OpenAI client
# =============================================================================

def _get_judge_client():
    from openai import OpenAI
    return OpenAI(api_key=os.getenv("OPENAI_API_KEY"))


def _judge(system_prompt: str, user_prompt: str) -> float:
    """Gọi LLM judge, trả về score [0.0, 1.0]. Lỗi parse -> 0.0 (fail-safe, không bịa điểm cao)."""
    client = _get_judge_client()
    try:
        response = client.chat.completions.create(
            model=JUDGE_MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0,
            response_format={"type": "json_object"},
        )
        data = json.loads(response.choices[0].message.content)
        score = float(data.get("score", 0.0))
        return max(0.0, min(1.0, score))
    except Exception as e:
        print(f"    ⚠ Judge lỗi ({e}), score = 0.0")
        return 0.0


def _score_faithfulness(answer: str, contexts: list[str]) -> float:
    """Answer có được context hỗ trợ đầy đủ không (không bịa đặt)?"""
    context_block = "\n---\n".join(contexts)
    return _judge(
        system_prompt=(
            "Bạn là giám khảo đánh giá RAG. Đánh giá xem CÂU TRẢ LỜI có được CONTEXT hỗ trợ "
            "đầy đủ hay không — mọi khẳng định trong câu trả lời phải kiểm chứng được từ context, "
            "không có chi tiết bịa đặt/suy diễn ngoài context. Nếu câu trả lời là kiểu 'không thể "
            "xác minh thông tin' và context thực sự không chứa câu trả lời, cho điểm 1.0 (từ chối "
            "đúng là faithful). Trả về JSON: {\"score\": 0.0-1.0, \"reasoning\": \"...\"}"
        ),
        user_prompt=f"Context:\n{context_block}\n\n---\n\nCâu trả lời cần đánh giá:\n{answer}",
    )


def _score_answer_relevancy(question: str, answer: str) -> float:
    """Answer có thực sự trả lời đúng câu hỏi không (không lạc đề)?"""
    return _judge(
        system_prompt=(
            "Bạn là giám khảo đánh giá RAG. Đánh giá mức độ liên quan giữa CÂU TRẢ LỜI và CÂU HỎI "
            "— câu trả lời có giải quyết đúng những gì câu hỏi yêu cầu không, có lạc đề/thừa thiếu "
            "không. Trả về JSON: {\"score\": 0.0-1.0, \"reasoning\": \"...\"}"
        ),
        user_prompt=f"Câu hỏi: {question}\n\nCâu trả lời: {answer}",
    )


def _score_context_recall(contexts: list[str], ground_truth: str) -> float:
    """Context có chứa đủ thông tin để suy ra ground_truth không?"""
    context_block = "\n---\n".join(contexts)
    return _judge(
        system_prompt=(
            "Bạn là giám khảo đánh giá RAG. Cho CONTEXT đã retrieval được và CÂU TRẢ LỜI THAM CHIẾU "
            "(ground truth), đánh giá bao nhiêu phần trăm thông tin trong ground truth có thể tìm "
            "thấy/suy ra được từ context. 1.0 = context chứa đầy đủ thông tin cần thiết để trả lời "
            "đúng như ground truth; 0.0 = context hoàn toàn không liên quan. Trả về JSON: "
            "{\"score\": 0.0-1.0, \"reasoning\": \"...\"}"
        ),
        user_prompt=f"Ground truth: {ground_truth}\n\n---\n\nContext:\n{context_block}",
    )


def _score_context_precision(question: str, contexts: list[str]) -> float:
    """Bao nhiêu % context chunks retrieval được thực sự hữu ích cho câu hỏi?"""
    numbered = "\n---\n".join(f"[Chunk {i+1}]\n{c}" for i, c in enumerate(contexts))
    return _judge(
        system_prompt=(
            "Bạn là giám khảo đánh giá RAG. Cho CÂU HỎI và danh sách các CHUNK đã retrieval được "
            "(đánh số), đánh giá tỷ lệ phần trăm chunk thực sự hữu ích/liên quan để trả lời câu hỏi "
            "(so với tổng số chunk). 1.0 = tất cả chunk đều hữu ích; 0.0 = không chunk nào liên quan. "
            "Trả về JSON: {\"score\": 0.0-1.0, \"reasoning\": \"...\"}"
        ),
        user_prompt=f"Câu hỏi: {question}\n\n---\n\n{numbered}",
    )


def evaluate_with_llm_judge(golden_dataset: list[dict], config: str = "hybrid_rerank") -> list[dict]:
    """
    Chạy RAG pipeline (1 config) trên toàn bộ golden dataset, chấm 4 metrics bằng LLM judge.

    Returns:
        List of {question, faithfulness, answer_relevancy, context_recall, context_precision}
    """
    rows = []
    for item in golden_dataset:
        print(f"    - {item['question'][:60]}...")
        result = _run_config(item["question"], config)
        contexts = [c["content"] for c in result["sources"]] or ["(no context retrieved)"]

        rows.append({
            "question": item["question"],
            "answer": result["answer"],
            "faithfulness": _score_faithfulness(result["answer"], contexts),
            "answer_relevancy": _score_answer_relevancy(item["question"], result["answer"]),
            "context_recall": _score_context_recall(contexts, item["expected_answer"]),
            "context_precision": _score_context_precision(item["question"], contexts),
        })
    return rows


# =============================================================================
# A/B Comparison
# =============================================================================

def compare_configs(golden_dataset: list[dict]) -> dict:
    """
    So sánh A/B giữa hybrid_rerank (Task 9 pipeline đầy đủ) vs dense_only
    (chỉ Semantic Search — Task 5, không BM25/RRF/PageIndex fallback).

    Returns:
        dict {config_name: list[dict]} (mỗi dict là 1 row kết quả theo câu hỏi)
    """
    results = {}
    for config in CONFIGS:
        print(f"\n=== Evaluating config: {config} ===")
        results[config] = evaluate_with_llm_judge(golden_dataset, config=config)
    return results


# =============================================================================
# Export Results
# =============================================================================

def _avg(rows: list[dict], metric: str) -> float:
    return sum(r[metric] for r in rows) / len(rows) if rows else 0.0


def export_results(comparison: dict) -> None:
    """Export evaluation results (A/B comparison) to results.md"""
    n_questions = len(next(iter(comparison.values())))

    content = "# RAG Evaluation Results\n\n"
    content += "## Framework sử dụng\n\n"
    content += (
        "**Custom LLM-as-judge** (không dùng RAGAS — xem lý do trong docstring "
        "`group_project/evaluation/eval_pipeline.py`: mọi phiên bản RAGAS thử được đều lỗi import "
        "`langchain_community.chat_models.vertexai`, một bug đóng gói không sửa được bằng cài thêm "
        "dependency). 4 metrics tự implement bằng lời gọi LLM riêng biệt (model `gpt-4o-mini`, "
        "temperature=0, structured JSON output) — cùng nguyên lý LLM-as-judge mà RAGAS dùng nội bộ.\n\n"
    )
    content += (
        f"Golden dataset: **{n_questions} câu hỏi** (`group_project/evaluation/golden_dataset.json`), "
        "xây dựng từ nội dung THẬT trong `data/standardized/` (đơn xin nhập học RMIT, hướng dẫn học "
        "phí 2026, các bài viết Student Connect/SAS/Library) — không phải câu hỏi giả định.\n\n"
    )

    content += "---\n\n## Overall Scores (trung bình toàn bộ dataset)\n\n"
    content += "| Config | Faithfulness | Answer Relevancy | Context Recall | Context Precision |\n"
    content += "|---|---|---|---|---|\n"
    for name, rows in comparison.items():
        row = " | ".join(f"{_avg(rows, m):.3f}" for m in METRIC_COLS)
        content += f"| {name} | {row} |\n"

    content += "\n---\n\n## So sánh A/B\n\n"
    content += (
        "- **hybrid_rerank**: Semantic (Task 5) + BM25 (Task 6) → RRF merge (Task 7) "
        "→ vectorless fallback nếu cosine gốc < 0.48 (Task 9)\n"
    )
    content += "- **dense_only**: Chỉ Semantic Search (Task 5), bỏ qua BM25/RRF/PageIndex fallback\n\n"

    if set(CONFIGS) <= set(comparison):
        for metric in METRIC_COLS:
            a = _avg(comparison["hybrid_rerank"], metric)
            b = _avg(comparison["dense_only"], metric)
            delta = a - b
            sign = "+" if delta >= 0 else ""
            content += f"- **{metric}**: hybrid_rerank `{a:.3f}` vs dense_only `{b:.3f}` ({sign}{delta:.3f})\n"

    content += "\n---\n\n## Worst Performers (config: hybrid_rerank)\n\n"
    rows = comparison.get("hybrid_rerank", next(iter(comparison.values())))
    ranked = sorted(rows, key=lambda r: sum(r[m] for m in METRIC_COLS) / len(METRIC_COLS))
    content += "| Question | Avg Score | Faithfulness | Answer Relevancy | Context Recall | Context Precision |\n"
    content += "|---|---|---|---|---|---|\n"
    for r in ranked[:3]:
        avg_score = sum(r[m] for m in METRIC_COLS) / len(METRIC_COLS)
        q = r["question"][:80].replace("|", "/")
        content += (
            f"| {q} | {avg_score:.3f} | {r['faithfulness']:.3f} | "
            f"{r['answer_relevancy']:.3f} | {r['context_recall']:.3f} | {r['context_precision']:.3f} |\n"
        )

    content += "\n---\n\n## Đề xuất cải tiến\n\n"
    content += (
        "- Nếu `context_precision` thấp: corpus có nhiều đoạn hành chính/thủ tục lặp lại "
        "(vd nhiều mục chính sách giảm học phí tương tự nhau) khiến retrieval trả về chunk "
        "gần nghĩa nhưng không phải chunk chứa câu trả lời chính xác — cân nhắc chunk nhỏ hơn "
        "hoặc tăng weight cho BM25 khi query chứa số liệu cụ thể (%, VND, ngày).\n"
        "- Nếu `dense_only` kém hơn `hybrid_rerank` rõ rệt ở các câu hỏi có số liệu/tên riêng "
        "(vd \"Room 1.01.028\", \"+84 28 3776 1306\"): xác nhận đúng giả thuyết BM25 mạnh hơn "
        "dense embedding với exact-match, chứng minh giá trị của hybrid search.\n"
        "- Nếu `faithfulness` thấp ở vài câu: kiểm tra SYSTEM_PROMPT (Task 10) có đang bị model "
        "diễn giải/suy luận thêm ngoài context không, có thể cần strict hơn.\n"
    )

    RESULTS_PATH.write_text(content, encoding="utf-8")
    print(f"\n✓ Results written to {RESULTS_PATH}")


if __name__ == "__main__":
    golden_dataset = load_golden_dataset()
    print(f"Loaded {len(golden_dataset)} test cases")

    comparison = compare_configs(golden_dataset)
    export_results(comparison)
