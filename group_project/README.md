# Nhóm B6 — University Services RAG Chatbot

| Thông tin | Nội dung |
|---|---|
| Lớp | E402 |
| Nhóm | B6 |
| Chủ đề | University Services RAG Chatbot |
| Phương án phân công | Phương án B — Nhóm 5 thành viên, chuyên sâu Retrieval |
| Ngày hoàn thiện báo cáo | 04/08/2026 |

## 1. Mục tiêu

Nhóm B6 xây dựng hệ thống RAG end-to-end hỗ trợ hỏi đáp về chính sách và dịch vụ đại học, gồm học phí, hồ sơ nhập học, hỗ trợ sinh viên, thư viện và sự kiện. Hệ thống thu thập dữ liệu nguồn, chuẩn hóa sang Markdown, lập chỉ mục, kết hợp semantic search với BM25, hợp nhất kết quả bằng RRF và dùng OpenAI để sinh câu trả lời có trích dẫn.

Sản phẩm nhóm gồm:

- Chatbot Streamlit hỗ trợ hội thoại nhiều lượt.
- Câu trả lời có citation và danh sách chunks nguồn.
- Hybrid retrieval: OpenAI Embedding + ChromaDB + BM25 + RRF.
- PageIndex vectorless fallback khi điểm semantic thấp, kèm local fallback dự phòng.
- Golden dataset 17 câu hỏi.
- Evaluation với 4 metrics và so sánh A/B hai cấu hình.

## 2. Thành viên và phân công

| Role | Thành viên | MSSV | Phụ trách | Trạng thái |
|---|---|---|---|---|
| Role 1 — Team Leader & RAG Architect | Trần Anh Quân | 2A202601997 | Quản lý chung; tích hợp pipeline; Task 9; kiểm thử và hoàn thiện báo cáo | Hoàn thành |
| Role 2 — Data & Dense Search Developer | Lê Hà Hải Vân | 2A202601587 | Task 1–3; Task 4 ChromaDB; Task 5 Semantic Search và HyDE | Hoàn thành |
| Role 3 — Sparse Search & Advanced Reranking Developer | Tạ Minh Đức | 2A202601497 | Task 6 BM25; Task 7 RRF/MMR; Task 8 vectorless fallback | Hoàn thành |
| Role 4 — Frontend & Chatbot Developer | Phạm Thành Long | 2A202601259 | Streamlit `app.py`; Task 10 generation có citation; hiển thị nguồn | Hoàn thành |
| Role 5 — Evaluation & QA Engineer | Nguyễn Trần Quang Mạnh | 2A202601035 | Golden dataset; 4 metrics; A/B evaluation; `results.md` | Hoàn thành |

## 3. Kiến trúc hệ thống

```text
PDF/Website → Landing PDF/JSON → Markdown → Chunking 800/100
                                              │
                         ┌────────────────────┴───────────────────┐
                         ▼                                        ▼
        OpenAI Embedding + ChromaDB                      BM25 Lexical Search
                         └────────────────────┬───────────────────┘
                                              ▼
                                         RRF Fusion
                                              │
                              semantic cosine < 0.48?
                                  ┌───────────┴───────────┐
                                 Không                    Có
                                  │                       ▼
                                  │              PageIndex Vectorless
                                  │                       │
                                  │            API lỗi → Local Structured BM25
                                  └───────────┬───────────┘
                                              ▼
                                    Document Reordering
                                              │
                                              ▼
                                  OpenAI Responses API
                                              │
                                              ▼
                           Answer + Citations + Sources → Streamlit UI
```

### Lựa chọn kỹ thuật

- `RecursiveCharacterTextSplitter`, chunk size `800`, overlap `100`: giữ đủ ngữ cảnh và hạn chế mất ý tại biên chunk.
- `text-embedding-3-small`: dùng trực tiếp OpenAI API, hỗ trợ tiếng Việt và tiếng Anh.
- ChromaDB: vector store cục bộ, dễ triển khai và không cần dịch vụ database riêng.
- BM25: bổ sung exact-match cho số liệu, tên riêng, số điện thoại và mã phòng.
- RRF: hợp nhất thứ hạng dense/sparse mà không cần chuẩn hóa hai loại score khác thang đo.
- Ngưỡng cosine `0.48`: dùng score semantic gốc, không dùng score RRF.
- PageIndex: 8 tài liệu đã upload và sẵn sàng retrieval; live smoke test trả đúng evidence.
- OpenAI Responses API: sinh câu trả lời tiếng Việt có citation và từ chối khi thiếu bằng chứng.

## 4. Kết quả Task 1–10

| Task | Kết quả |
|---|---|
| Task 1 | Có tối thiểu 3 tài liệu chính sách trong `data/landing/legal/` |
| Task 2 | Có tối thiểu 5 bài viết kèm URL, tiêu đề và thời gian crawl trong `data/landing/news/` |
| Task 3 | 8 tài liệu Markdown trong `data/standardized/` |
| Task 4 | Chunking 800/100, OpenAI embedding và persistent ChromaDB |
| Task 5 | Semantic search trả kết quả có content, score và metadata |
| Task 6 | BM25 lexical search hoạt động và sắp xếp score giảm dần |
| Task 7 | RRF fusion hoàn chỉnh; có thêm MMR để tăng diversity |
| Task 8 | 8 tài liệu đã upload PageIndex; query API hoạt động; local fallback dự phòng |
| Task 9 | Hybrid retrieval và fallback dựa trên cosine gốc `< 0.48` |
| Task 10 | Reordering, OpenAI Responses API, citation và chống hallucination |

Kết quả kiểm thử tự động: **35/35 tests passed**.

## 5. Sản phẩm chatbot

Chatbot được xây dựng bằng Streamlit và cung cấp:

- Giao diện chat và câu hỏi gợi ý.
- Conversation history tối đa các lượt gần nhất.
- Điều chỉnh `top_k` từ sidebar.
- Hiển thị tên nguồn, loại tài liệu, score và nội dung chunk.
- Câu trả lời tiếng Việt có citation.
- Thông báo không thể xác minh khi corpus không có bằng chứng.

Lưu ý: số chunks được retrieval không đồng nghĩa context chứa câu trả lời. Những câu hỏi quá rộng hoặc nằm ngoài corpus sẽ được từ chối theo đúng chính sách chống bịa đặt.

## 6. Evaluation

Nhóm sử dụng OpenAI LLM-as-judge. Giảng viên không bắt buộc sử dụng riêng RAGAS, DeepEval hoặc TruLens. Bộ đánh giá gồm 17 câu hỏi thực tế và 4 metrics:

- Faithfulness.
- Answer Relevancy.
- Context Recall.
- Context Precision.

Hai cấu hình A/B:

- `hybrid_rerank`: Semantic + BM25 + RRF + vectorless fallback.
- `dense_only`: chỉ Semantic Search.

| Config | Faithfulness | Answer Relevancy | Context Recall | Context Precision |
|---|---:|---:|---:|---:|
| hybrid_rerank | 1.000 | 1.000 | 0.912 | 0.953 |
| dense_only | 1.000 | 0.941 | 0.818 | 0.871 |

Kết quả chi tiết xem tại `group_project/evaluation/results.md`.

## 7. Trạng thái checkpoint

| Checkpoint | Nội dung | Trạng thái |
|---|---|---|
| CP0 | Python 3.11, dependency và `OPENAI_API_KEY` | Hoàn thành |
| CP1 | Thu thập và chuẩn hóa dữ liệu | Hoàn thành |
| CP2 | Chunking, indexing, semantic và lexical search | Hoàn thành |
| CP3 | RRF/MMR và PageIndex vectorless fallback | Hoàn thành; 8/8 tài liệu ready và live query thành công |
| CP4 | Retrieval pipeline, generation và 35 tests | Hoàn thành |
| CP5 | Chatbot, 17 Q&A, 4 metrics và A/B report | Hoàn thành |
| CP6 | Demo, commit/push và nộp bài | Nhóm thực hiện khi nộp |

## 8. Hướng dẫn chạy

Yêu cầu: Python 3.11 và OpenAI API key có credit.

```powershell
uv sync
Copy-Item .env.example .env
# Điền OPENAI_API_KEY trong .env
```

Nếu corpus thay đổi, lập chỉ mục lại:

```powershell
uv run python -m src.task4_chunking_indexing
```

Chạy chatbot:

```powershell
uv run streamlit run app.py
```

Chạy kiểm thử:

```powershell
uv run pytest tests/test_individual.py -v
```

Chạy lại evaluation — thao tác này phát sinh nhiều lượt OpenAI API:

```powershell
uv run python -m group_project.evaluation.eval_pipeline
```

## 9. Hạn chế và hướng phát triển

- Corpus chưa có hướng dẫn từng bước cho một số câu hỏi như đăng ký học phần qua myRMIT.
- Câu hỏi học phí quá rộng không có một con số duy nhất vì mức phí phụ thuộc chương trình và cohort.
- Conversation history cần query rewriting tốt hơn để tránh đưa chủ đề cũ vào retrieval không cần thiết.
- PageIndex retrieval bất đồng bộ có latency cao hơn local retrieval; local structured BM25 được giữ làm phương án dự phòng.
- Có thể cải thiện Context Recall bằng document-level diversity/MMR và metadata filtering.
- Giai đoạn sau có thể mở rộng knowledge graph để xử lý câu hỏi nhiều bước và quan hệ phức tạp.

## 10. Deliverables

- [x] `app.py` — Streamlit chatbot.
- [x] `src/task1_...py` đến `src/task10_...py`.
- [x] `group_project/evaluation/golden_dataset.json` — 17 Q&A.
- [x] `group_project/evaluation/eval_pipeline.py` — 4 metrics và A/B.
- [x] `group_project/evaluation/results.md` — kết quả chạy thật và phân tích.
- [x] `group_project/FINAL_REPORT.md` — báo cáo tổng kết.
- [x] `35/35` kiểm thử Task 1–10.
- [ ] Commit/push repository và demo trực tiếp.
