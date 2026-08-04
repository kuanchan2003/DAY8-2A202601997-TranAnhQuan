# Báo cáo đánh giá University Services RAG Chatbot

| Thông tin | Nội dung |
|---|---|
| Nhóm | B6 |
| Lớp | E402 |
| Người phụ trách | Nguyễn Trần Quang Mạnh — 2A202601035 — Role 5 |
| Golden dataset | 17 câu hỏi |
| Ngày báo cáo | 04/08/2026 |
| Loại kết quả | Kết quả chạy thật |

## 1. Mục tiêu đánh giá

Báo cáo đo lường khả năng retrieval và generation của chatbot trên các câu hỏi thực tế về hồ sơ nhập học, học phí, Student Connect, Student Academic Success, thư viện và sự kiện tại RMIT Việt Nam.

Các mục tiêu chính:

1. Kiểm tra câu trả lời có bám sát context hay không.
2. Kiểm tra câu trả lời có đúng trọng tâm câu hỏi không.
3. Đánh giá retriever có lấy đủ bằng chứng cần thiết không.
4. Đánh giá tỷ lệ chunks thực sự hữu ích.
5. So sánh hybrid retrieval với dense-only.

## 2. Phương pháp

Nhóm sử dụng **OpenAI LLM-as-judge** với `gpt-4o-mini`, `temperature=0` và structured JSON output. Giảng viên không bắt buộc dùng riêng RAGAS, DeepEval hoặc TruLens, vì vậy nhóm triển khai trực tiếp bốn metrics theo nguyên lý LLM-as-judge để giảm dependency và dùng duy nhất `OPENAI_API_KEY`.

Mỗi metric trả score từ `0.0` đến `1.0`:

- **Faithfulness**: các khẳng định trong answer có được context hỗ trợ không.
- **Answer Relevancy**: answer có giải quyết đúng câu hỏi không.
- **Context Recall**: context có chứa đủ bằng chứng để suy ra expected answer không.
- **Context Precision**: tỷ lệ chunks retrieval thực sự hữu ích cho câu hỏi.

## 3. Golden dataset

Golden dataset gồm **17 cặp Q&A**, vượt yêu cầu tối thiểu 15 cặp. Mỗi item có:

- `question`.
- `expected_answer`.
- `expected_context`.

Dữ liệu được xây dựng từ corpus thật trong `data/standardized/`, gồm:

- Application checklist for undergraduate programs.
- Student Fees and Charges Guide 2026.
- Student Connect.
- Student Academic Success.
- Library Friends 2026.
- World Questival 2026.
- AVPI policy briefing.

## 4. Cấu hình A/B

### Cấu hình A — `hybrid_rerank`

```text
Semantic Search + BM25 → RRF Fusion → Vectorless Fallback
```

- Dense retrieval bằng OpenAI embedding và ChromaDB.
- Lexical retrieval bằng BM25.
- Hợp nhất thứ hạng bằng RRF.
- Fallback khi cosine semantic gốc `< 0.48`.

### Cấu hình B — `dense_only`

```text
Semantic Search only
```

- Chỉ dùng OpenAI embedding và ChromaDB.
- Không BM25, RRF hoặc vectorless fallback.

Hai cấu hình dùng cùng model generation, system prompt, document reordering và `top_k`, nhờ đó phép so sánh tập trung vào ảnh hưởng của retrieval.

## 5. Kết quả tổng thể

| Config | Faithfulness | Answer Relevancy | Context Recall | Context Precision | Trung bình |
|---|---:|---:|---:|---:|---:|
| hybrid_rerank | 1.000 | 1.000 | 0.912 | 0.953 | 0.966 |
| dense_only | 1.000 | 0.941 | 0.818 | 0.871 | 0.908 |

Hybrid retrieval đạt trung bình **0.966**, cao hơn dense-only **0.058 điểm**.

## 6. Phân tích A/B

| Metric | Hybrid | Dense-only | Chênh lệch | Nhận xét |
|---|---:|---:|---:|---|
| Faithfulness | 1.000 | 1.000 | +0.000 | Hai cấu hình đều tuân thủ context và chống bịa đặt tốt |
| Answer Relevancy | 1.000 | 0.941 | +0.059 | Hybrid trả lời đúng trọng tâm ổn định hơn |
| Context Recall | 0.912 | 0.818 | +0.094 | BM25 và RRF giúp lấy thêm bằng chứng quan trọng |
| Context Precision | 0.953 | 0.871 | +0.082 | Hybrid giảm tỷ lệ chunks không hữu ích |

Kết quả cho thấy BM25 bổ sung hiệu quả cho dense retrieval, đặc biệt với:

- Số tiền và tỷ lệ phần trăm.
- Số điện thoại.
- Mã phòng như `1.01.028`.
- Ngày tháng và tên sự kiện.
- Cụm từ chính xác trong chính sách.

## 7. Worst performers

| Câu hỏi | Avg | Faithfulness | Answer Relevancy | Context Recall | Context Precision |
|---|---:|---:|---:|---:|---:|
| Chứng chỉ IELTS/TOEFL/PTE trong hồ sơ cần còn hạn bao lâu? | 0.750 | 1.000 | 1.000 | 0.000 | 1.000 |
| Lệ phí xét hồ sơ nhập học tại RMIT Việt Nam là bao nhiêu? | 0.775 | 1.000 | 1.000 | 0.500 | 0.600 |
| Student Connect hoạt động vào những khung giờ nào? | 0.950 | 1.000 | 1.000 | 1.000 | 0.800 |

### 7.1 Hạn chứng chỉ tiếng Anh

Expected answer “trong vòng hai năm” nằm trong file application checklist tương đối ngắn. Các chunks từ tài liệu học phí dài và có nhiều thuật ngữ nhập học có thể lấn át tài liệu này. Context Precision vẫn đạt 1.000 nhưng Context Recall bằng 0.000, cho thấy chunks retrieval có liên quan nhưng bỏ sót bằng chứng quyết định.

### 7.2 Lệ phí xét hồ sơ

Corpus chứa nhiều con số và khoản phí khác nhau. Query có thể retrieval các chunks nói về học phí/phụ phí thay vì đúng khoản phí xét hồ sơ `2.000.000 VND`, dẫn đến Context Recall 0.500 và Context Precision 0.600.

### 7.3 Giờ hoạt động Student Connect

Context Recall đạt 1.000 nhưng một số chunks bổ sung không trực tiếp cần thiết, làm Context Precision còn 0.800.

## 8. Faithfulness và cơ chế từ chối

Faithfulness đạt `1.000` ở cả hai cấu hình vì system prompt yêu cầu:

- Chỉ dùng thông tin có trong context.
- Mỗi khẳng định cần citation.
- Không suy luận hoặc tự điền số liệu.
- Trả lời không thể xác minh khi thiếu bằng chứng.

Do đó, câu từ chối không nhất thiết là lỗi. Ví dụ:

- “Cách đăng ký học phần qua myRMIT?”: corpus không chứa các bước thao tác cụ thể.
- “Học phí RMIT là bao nhiêu?”: không có một mức phí duy nhất; mức phí phụ thuộc chương trình và cohort.

Năm chunks gần nghĩa không đảm bảo có chunk chứa câu trả lời chính xác.

## 9. Đề xuất cải tiến

1. Bổ sung tài liệu hướng dẫn đăng ký học phần qua myRMIT và bảng học phí theo chương trình.
2. Thay câu hỏi gợi ý bằng các câu đã có bằng chứng trong golden dataset.
3. Dùng MMR hoặc giới hạn số chunks trên mỗi document để tăng document diversity.
4. Thêm metadata filtering theo loại tài liệu và chủ đề.
5. Tách query rewriting khỏi conversation history để tránh trộn chủ đề lượt trước.
6. Tăng candidate pool trước RRF rồi mới chọn `top_k` cuối.
7. Calibrate lại ngưỡng cosine khi corpus hoặc embedding model thay đổi.

## 10. Kết luận

Cấu hình `hybrid_rerank` tốt hơn `dense_only` trên Answer Relevancy, Context Recall và Context Precision, trong khi vẫn giữ Faithfulness tuyệt đối. Kết quả xác nhận kiến trúc Semantic + BM25 + RRF phù hợp với corpus chính sách chứa nhiều số liệu và tên riêng.

Pipeline evaluation đã đáp ứng:

- [x] Golden dataset ≥15 Q&A.
- [x] Bốn metrics.
- [x] Hai cấu hình A/B.
- [x] Bảng điểm tổng thể.
- [x] Phân tích worst performers.
- [x] Đề xuất cải tiến.
- [x] Kết quả chạy thật.

## 11. Xác nhận PageIndex sau evaluation

Sau lần chạy A/B nói trên, nhóm đã bổ sung `PAGEINDEX_API_KEY` và xác nhận Task 8 bằng live API:

- 8/8 tài liệu đã upload và ở trạng thái retrieval ready.
- Smoke query “Lệ phí xét hồ sơ nhập học tại RMIT Việt Nam là bao nhiêu?” trả đúng đoạn evidence `2.000.000 VND` từ `application-checklist-for-undergraduate-programs.md`.
- Metadata kết quả xác nhận `backend=pageindex_api`.

Bảng A/B trong báo cáo vẫn là kết quả chạy thật trước thời điểm bật PageIndex API và chưa được chạy lại, vì vậy các số liệu không bị thay đổi hồi tố.
