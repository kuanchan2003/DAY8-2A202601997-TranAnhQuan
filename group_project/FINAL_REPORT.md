# BÁO CÁO TỔNG KẾT DỰ ÁN

## UNIVERSITY SERVICES RAG CHATBOT

| Thông tin | Nội dung |
|---|---|
| Nhóm | B6 |
| Lớp | E402 |
| Phương án | Nhóm 5 thành viên — Chuyên sâu Retrieval |
| Ngày báo cáo | 04/08/2026 |

## Thành viên

| STT | Họ và tên | MSSV | Vai trò |
|---:|---|---|---|
| 1 | Trần Anh Quân | 2A202601997 | Role 1 — Team Leader & RAG Architect |
| 2 | Lê Hà Hải Vân | 2A202601587 | Role 2 — Data & Dense Search Developer |
| 3 | Tạ Minh Đức | 2A202601497 | Role 3 — Sparse Search & Advanced Reranking Developer |
| 4 | Phạm Thành Long | 2A202601259 | Role 4 — Frontend & Chatbot Developer |
| 5 | Nguyễn Trần Quang Mạnh | 2A202601035 | Role 5 — Evaluation & QA Engineer |

---

## 1. Tóm tắt

Dự án xây dựng chatbot RAG trả lời câu hỏi về dịch vụ và chính sách đại học từ dữ liệu công khai của RMIT Việt Nam. Pipeline bao gồm thu thập dữ liệu, chuẩn hóa Markdown, chunking, OpenAI embedding, ChromaDB semantic search, BM25 lexical search, RRF/MMR reranking, PageIndex vectorless fallback và OpenAI Responses API để sinh câu trả lời có citation.

Hệ thống đạt **35/35 kiểm thử Task 1–10**. Bài đánh giá trên 17 câu hỏi cho thấy hybrid retrieval đạt điểm trung bình **0.966**, cao hơn dense-only **0.908**.

## 2. Bài toán

Thông tin dịch vụ đại học phân tán trên nhiều tài liệu PDF và trang web. Người dùng phải tự tìm kiếm trong các tài liệu dài, song ngữ và chứa nhiều chính sách tương tự nhau. Tìm kiếm từ khóa đơn thuần khó xử lý câu hỏi diễn đạt khác tài liệu; semantic search lại có thể bỏ sót số liệu hoặc tên riêng.

Nhóm giải quyết bằng kiến trúc hybrid RAG:

- Semantic search để hiểu ý nghĩa câu hỏi.
- BM25 để khớp từ khóa, số liệu và tên riêng.
- RRF để hợp nhất hai danh sách kết quả.
- Fallback để xử lý khi semantic score thấp.
- Grounded generation để hạn chế hallucination.

## 3. Dữ liệu

Corpus gồm hai nhóm:

1. Văn bản chính sách: hồ sơ nhập học, học phí và policy briefing.
2. Tin tức/dịch vụ: Student Connect, Student Academic Success, Library Friends và World Questival.

Quy trình dữ liệu:

```text
PDF/Website → Landing PDF/JSON → Markdown → Chunks → Embeddings/Indexes
```

Kết quả CP1:

- Đủ tối thiểu 3 tài liệu legal.
- Đủ tối thiểu 5 bài news.
- Có 8 tài liệu Markdown chuẩn hóa.

## 4. Thiết kế pipeline

### 4.1 Chunking và indexing

Nhóm sử dụng `RecursiveCharacterTextSplitter`:

- Chunk size: 800 ký tự.
- Overlap: 100 ký tự.
- Embedding: `text-embedding-3-small`.
- Vector store: ChromaDB persistent.

### 4.2 Dense retrieval

Semantic search embedding query bằng cùng model với corpus, sau đó truy vấn ChromaDB theo cosine distance. Score dùng cho fallback được tính đúng theo:

```text
cosine_similarity = 1 - cosine_distance
```

### 4.3 Sparse retrieval

BM25 xếp hạng dựa trên term frequency, inverse document frequency và document length normalization. Phương pháp này đặc biệt phù hợp với số điện thoại, phần trăm, VND, ngày tháng và mã phòng.

### 4.4 Reranking

RRF hợp nhất dense và sparse ranking:

```text
RRF(d) = Σ 1 / (60 + rank(d))
```

Điểm RRF chỉ dùng để xếp hạng, không dùng quyết định fallback. Code có thêm MMR để hỗ trợ diversity giữa documents.

### 4.5 Fallback

Nếu semantic top-1 có cosine `< 0.48`, pipeline gọi PageIndex vectorless fallback. Nhóm đã upload 8/8 tài liệu, lưu document IDs cục bộ và xác nhận tất cả ở trạng thái ready. Live smoke test với câu hỏi lệ phí xét hồ sơ trả đúng evidence “2.000.000 VND”. Nếu PageIndex không khả dụng, hệ thống tự chuyển sang tìm kiếm theo cấu trúc heading Markdown kết hợp BM25.

### 4.6 Generation

Task 10 thực hiện:

1. Retrieve top chunks.
2. Reorder theo chiến lược chống “lost in the middle”.
3. Gắn source metadata vào context.
4. Gọi OpenAI Responses API.
5. Trả answer, citation, sources và retrieval backend.

System prompt yêu cầu model không bịa đặt và từ chối nếu context không đủ bằng chứng.

## 5. Giao diện chatbot

Streamlit UI hỗ trợ:

- Chat input và lịch sử hội thoại.
- Câu hỏi gợi ý.
- Điều chỉnh `top_k`.
- Xóa lịch sử.
- Hiển thị source name, document type, score và snippet.
- Citation trong câu trả lời.

Conversation history được giới hạn ở các lượt gần nhất để tránh prompt tăng không giới hạn. Một hạn chế hiện tại là nối trực tiếp lịch sử vào retrieval query có thể làm nhiễu khi người dùng đổi chủ đề.

## 6. Kiểm thử

Lệnh kiểm thử:

```powershell
uv run pytest tests/test_individual.py -v
```

Kết quả:

```text
35 passed
```

Bộ test xác nhận:

- Tệp dữ liệu và Markdown tồn tại.
- Chunking đúng giới hạn.
- Semantic/BM25 search đúng schema và sorting.
- Reranking đúng `top_k`.
- Fallback không làm pipeline crash.
- Generation trả object đúng schema.

Kiểm thử tự động chủ yếu kiểm tra chức năng và interface; chất lượng nội dung được đánh giá riêng bằng golden dataset.

## 7. Evaluation

### 7.1 Thiết lập

- Golden dataset: 17 câu hỏi.
- Judge: OpenAI `gpt-4o-mini`.
- Metrics: Faithfulness, Answer Relevancy, Context Recall, Context Precision.
- Cấu hình A: hybrid + RRF + fallback.
- Cấu hình B: dense-only.

### 7.2 Kết quả

| Config | Faithfulness | Answer Relevancy | Context Recall | Context Precision | Trung bình |
|---|---:|---:|---:|---:|---:|
| Hybrid | 1.000 | 1.000 | 0.912 | 0.953 | 0.966 |
| Dense-only | 1.000 | 0.941 | 0.818 | 0.871 | 0.908 |

Hybrid tốt hơn:

- Answer Relevancy: `+0.059`.
- Context Recall: `+0.094`.
- Context Precision: `+0.082`.

### 7.3 Nhận xét

- Faithfulness tuyệt đối chứng minh prompt chống bịa hoạt động tốt.
- BM25 cải thiện retrieval với exact-match.
- RRF giúp kết hợp ưu điểm của semantic và lexical search.
- Câu hỏi có bằng chứng nằm trong file ngắn vẫn có nguy cơ bị file dài lấn át.

## 8. Trạng thái checkpoint

| CP | Deliverable | Kết quả |
|---|---|---|
| CP0 | Môi trường và API key | Hoàn thành |
| CP1 | Data và Markdown | Hoàn thành |
| CP2 | Chunking, ChromaDB, Semantic, BM25 | Hoàn thành |
| CP3 | RRF/MMR và PageIndex fallback | Hoàn thành; 8/8 documents ready và live query thành công |
| CP4 | Pipeline, citation và tests | Hoàn thành — 35/35 |
| CP5 | UI và evaluation | Hoàn thành |
| CP6 | Demo và nộp GitHub | Chờ nhóm thực hiện khi nộp |

## 9. Hạn chế

1. Corpus chưa bao phủ mọi câu hỏi gợi ý, ví dụ hướng dẫn từng bước trên myRMIT.
2. Một số câu hỏi quá rộng như “Học phí RMIT là bao nhiêu?” không có một đáp án duy nhất.
3. Conversation history có thể làm retrieval nhiễu khi đổi chủ đề.
4. PageIndex retrieval bất đồng bộ có latency cao hơn local retrieval và phụ thuộc dịch vụ bên ngoài.
5. Evaluation bằng LLM-as-judge có chi phí API và có thể có sai số từ judge model.
6. ChromaDB hiện gắn với corpus đã index; thay đổi tài liệu cần reindex.

## 10. Hướng phát triển

- Bổ sung dữ liệu myRMIT, học bổng, ký túc xá và bảng học phí theo ngành.
- Dùng LLM query rewriting cho follow-up questions.
- Áp dụng metadata filtering và document diversity.
- So sánh RRF với MMR trên cùng golden dataset.
- Thêm citation validation tự động.
- Theo dõi latency, token usage và chi phí.
- Deploy lên Hugging Face Spaces hoặc Render.
- Phát triển knowledge graph cho câu hỏi nhiều bước.

## 11. Kịch bản demo đề xuất

### Phần 1 — Tổng quan

- Giới thiệu nhóm B6 và bài toán.
- Trình bày kiến trúc hybrid RAG.

### Phần 2 — Demo truy vấn

Nên dùng các câu hỏi có evidence rõ:

1. “Lệ phí xét hồ sơ nhập học tại RMIT Việt Nam là bao nhiêu?”
2. “Student Connect hoạt động vào những khung giờ nào?”
3. “Số điện thoại Student Connect là gì?”
4. “Sinh viên có người thân từng học tại RMIT được giảm bao nhiêu phần trăm học phí?”
5. “Văn phòng Student Academic Success ở phòng nào?”

Mở expander để chứng minh source chunks và score.

### Phần 3 — Demo chống hallucination

Hỏi một câu ngoài corpus và giải thích vì sao hệ thống từ chối thay vì bịa đặt.

### Phần 4 — Evaluation

- Trình bày bảng A/B.
- Nhấn mạnh Context Recall tăng `0.094`.
- Phân tích một worst performer.

## 12. Kết luận

Nhóm B6 đã xây dựng pipeline RAG hoàn chỉnh từ dữ liệu đến giao diện và evaluation. Kết quả kiểm thử và A/B cho thấy hybrid retrieval hiệu quả hơn dense-only, đặc biệt với corpus chính sách chứa nhiều số liệu. Hệ thống ưu tiên tính grounded và minh bạch nguồn; khi không đủ bằng chứng, chatbot từ chối xác minh thay vì tạo thông tin không có trong tài liệu.
