# RAG Evaluation Results

## Framework sử dụng

**Custom LLM-as-judge** (không dùng RAGAS — xem lý do trong docstring `group_project/evaluation/eval_pipeline.py`: mọi phiên bản RAGAS thử được đều lỗi import `langchain_community.chat_models.vertexai`, một bug đóng gói không sửa được bằng cài thêm dependency). 4 metrics tự implement bằng lời gọi LLM riêng biệt (model `gpt-4o-mini`, temperature=0, structured JSON output) — cùng nguyên lý LLM-as-judge mà RAGAS dùng nội bộ.

Golden dataset: **17 câu hỏi** (`group_project/evaluation/golden_dataset.json`), xây dựng từ nội dung THẬT trong `data/standardized/` (đơn xin nhập học RMIT, hướng dẫn học phí 2026, các bài viết Student Connect/SAS/Library) — không phải câu hỏi giả định.

---

## Overall Scores (trung bình toàn bộ dataset)

| Config | Faithfulness | Answer Relevancy | Context Recall | Context Precision |
|---|---|---|---|---|
| hybrid_rerank | 1.000 | 1.000 | 0.912 | 0.953 |
| dense_only | 1.000 | 0.941 | 0.818 | 0.871 |

---

## So sánh A/B

- **hybrid_rerank**: Semantic (Task 5) + BM25 (Task 6) → RRF merge (Task 7) → PageIndex fallback nếu cosine gốc < 0.65 (Task 9)
- **dense_only**: Chỉ Semantic Search (Task 5), bỏ qua BM25/RRF/PageIndex fallback

- **faithfulness**: hybrid_rerank `1.000` vs dense_only `1.000` (+0.000)
- **answer_relevancy**: hybrid_rerank `1.000` vs dense_only `0.941` (+0.059)
- **context_recall**: hybrid_rerank `0.912` vs dense_only `0.818` (+0.094)
- **context_precision**: hybrid_rerank `0.953` vs dense_only `0.871` (+0.082)

---

## Worst Performers (config: hybrid_rerank)

| Question | Avg Score | Faithfulness | Answer Relevancy | Context Recall | Context Precision |
|---|---|---|---|---|---|
| Chứng chỉ tiếng Anh (IELTS/TOEFL/PTE) nộp trong hồ sơ nhập học cần còn hạn trong | 0.750 | 1.000 | 1.000 | 0.000 | 1.000 |
| Lệ phí xét hồ sơ nhập học tại RMIT Việt Nam là bao nhiêu? | 0.775 | 1.000 | 1.000 | 0.500 | 0.600 |
| Student Connect hoạt động vào những khung giờ nào trong tuần? | 0.950 | 1.000 | 1.000 | 1.000 | 0.800 |

---

## Đề xuất cải tiến

- **Hybrid search thắng dense-only trên cả 3 metric có chênh lệch** (answer_relevancy +0.059, context_recall +0.094, context_precision +0.082) — xác nhận giả thuyết ban đầu: BM25 (Task 6) đóng góp thật, đặc biệt hữu ích với các câu hỏi chứa số liệu/tên riêng chính xác (vd "Room 1.01.028", số điện thoại, mốc %) mà dense embedding một mình dễ bỏ sót vì các đoạn văn bản đó không mang nhiều "ngữ nghĩa" để so khớp cosine.
- **Faithfulness đạt tuyệt đối 1.000 ở cả 2 config** — SYSTEM_PROMPT chống bịa đặt (Task 10) hoạt động đúng thiết kế: model không suy diễn ngoài context, kể cả khi model chọn cách trả lời "không thể xác minh" thay vì đoán số liệu (như trường hợp câu hỏi học phí cụ thể ở CP4).
- **Context recall thấp nhất (0.000) ở câu hỏi về hạn chứng chỉ tiếng Anh** — nội dung liên quan ("hai năm") nằm trong `application-checklist-for-undergraduate-programs.md`, một file rất ngắn (~80 dòng) dễ bị các chunk dài hơn từ `student-fees-and-charges-guide-06-2026.md` (nhiều hơn, dày đặc số liệu tương tự) lấn át trong top-k. Cải thiện khả dĩ: tăng top_k trước khi rerank, hoặc thêm document-level diversity (MMR — đã có sẵn code Task 7 nhưng chưa dùng trong Task 9) để tránh 5 kết quả cùng đến từ 1 file.
- **Context precision thấp nhất (0.600) ở câu hỏi lệ phí xét hồ sơ** — corpus có nhiều đoạn hành chính lặp cấu trúc (nhiều mục ưu đãi/miễn giảm học phí khác nhau dùng chung từ vựng "học phí", "miễn/giảm") khiến RRF fusion đôi khi giữ lại chunk gần nghĩa nhưng không đúng trọng tâm câu hỏi.
