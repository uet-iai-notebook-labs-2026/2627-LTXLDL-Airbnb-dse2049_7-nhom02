# BÁO CÁO SỬ DỤNG TRÍ TUỆ NHÂN TẠO (AI_USAGE.md)

> **Dự án:** Phân tích thị trường Airbnb thành phố Cape Town (`DSE2049-C07-G02-cape-town`)  
> **Môn học:** UET.DSE2049 — Lập trình cho Xử lý Dữ liệu (Học kỳ 1, 2026–2027)  
> **Nhóm thực hiện:** Nhóm 02 — Lớp DSE2049 7  
> **Nguyên tắc sử dụng AI:** AI đóng vai trò trợ lý hỗ trợ tăng tốc viết code boilerplate, rà soát lỗi cú pháp và tổng hợp tài liệu; sinh viên luôn giữ quyền kiểm soát, tự đối soát dữ liệu thực nghiệm và chịu trách nhiệm 100% về tính đúng đắn của toàn bộ pipeline.

---

## 1. Công cụ đã dùng vào việc gì

Trong dự án này, nhóm đã sử dụng trợ lý AI (**Google Antigravity / Gemini 3.8 FLash**) để hỗ trợ các đầu việc kỹ thuật cụ thể sau:

1. **Tổng hợp và cấu trúc hóa yêu cầu từ tài liệu Word của nhóm:**
   * Đọc và trích xuất thông tin từ các file Word thiết kế ban đầu của nhóm (`docs/kpi.docx`, `docs/QA`).docx`.
   * Tự động phân loại và đối chiếu toàn bộ danh mục **53 cột bắt buộc (`required_columns`)** và logic tính toán của **6 bài toán KPI (`kpi_1` đến `kpi_6`)** để đưa vào file cấu hình [configs/city.yaml].
2. **Xây dựng tài liệu Quy chuẩn Làm sạch và Kiểm định chất lượng:**
   * Hỗ trợ soạn thảo tài liệu `docs/qa_cleaning_spec.md` dựa trên `docs\Qa.docx` quy định chi tiết kỹ thuật làm sạch cho từng bảng (`listings`, `calendar`, `reviews`, `neighbourhoods`, `handle_label`) và từ điển mã cờ QA hỗ trợ cleaning data.
3. **Phát triển và tối ưu hóa mã nguồn Pipeline Data Engineering & QA:**
   * Hỗ trợ tra từ điển các hàm và thuộc tính hàm trong `extract_guide_file`.
   * Trích xuất bản đồ ranh giới 116 phường từ file GeoJSON (`neighbourhoods.geojson`) thành bảng dữ liệu chuẩn để quan sát trực quan.
4. **Debug và giải quyết các lỗi kỹ thuật phát sinh trong quá trình chạy thực tế:**
   * Khắc phục cảnh báo `FutureWarning: Downcasting object dtype arrays on .fillna` trong Pandas 2.2+.
   * Xử lý lỗi vỡ font mã hóa Mojibake (`utf-8-sig`).

---

## 2. Prompt then chốt

| STT | Bước thực hiện | Tệp tác động | Nội dung Prompt then chốt |
|:---:|---|---|---|
| **P1** | Chốt Data Contract & Cấu hình | `configs/city.yaml`<br>`docs/kpi.docx`<br>`docs/cột cho kpi.docx` | *"Đọc các file Word 'kpi.docx' và 'cột cho kpi.docx' của nhóm, đối soát và liệt kê đầy đủ danh mục required_columns cho các bảng listings, calendar, reviews, neighbourhoods và cấu trúc chi tiết 6 bài toán KPI vào file configs/city.yaml."* |
| **P2** |Rà soát dữ liệu thô thực tế | `data/processed/silver/`<br>`docs/qa_cleaning_spec.md` | *"Hãy viết script đọc trực tiếp các file Parquet ở 4 snapshot mốc thời gian để kiểm tra xem cột nào thực sự có lỗi (thiếu giá, dính ký tự $, %, dính thẻ HTML, boolean lạ) để lập bảng quy chuẩn làm sạch."* |
| **P3** | Trích xuất bảng ranh giới địa bàn | `src/qa.py`<br>`neighbourhoods.geojson` | *"Bảng neighbourhoods có cần tải thêm hay lọc theo ID không?"* |
|**P4**| Lỗi font mã hóa | `src/qa.py` | *Khi lưu review bằng csv, phần comments có vài ký tự lỗi do excel, hướng dẫn tôi sửa.*|
|**P5**| Tối ưu hóa code | `src/qa.py` | *Hàm `clean_listing_df` có nhiều cột cần làm sạch cùng định dạng (int, strip, float, bool, ...), hãy tạo vòng for để code gọn hơn.*|
---

## 3. AI sai ở đâu

Trong quá trình đồng hành, nhóm đã phát hiện và uốn nắn nhiều chỗ AI bị "ảo giác", đề xuất máy móc hoặc hiểu sai đặc thù dữ liệu:

1. **AI đề xuất quy tắc kiểm tra giá trên bảng `calendar` một cách máy móc:**
   * *Sai sót của AI:* Khi xây dựng quy chuẩn ban đầu, AI mặc định bảng `calendar` có cột `price` và đề xuất regex bóc tách ký tự tiền tệ trên calendar.
   * *Nhóm phát hiện & chỉnh sửa:* Nhóm chạy script kiểm tra thực nghiệm và phát hiện trong dữ liệu Inside Airbnb của Cape Town, cột `price` trong calendar **bị rỗng 100%**. Nhóm đã chủ động điều chỉnh thiết kế trong `city.yaml` và code: **lấy giá niêm yết từ `listings.price`** để tính doanh thu theo ngày cho KPI 2.
2. **AI liệt kê thừa thãi các cột thụ động vào bảng quy chuẩn làm sạch:**
   * *Sai sót của AI:* Ban đầu AI gom toàn bộ 53 cột của bảng listings vào bảng quy tắc làm sạch, bao gồm cả các cột metadata/văn bản tĩnh (`amenities`, `license`, `host_verifications`...) dù chúng không có bất kỳ phép biến đổi số học nào.
   * *Nhóm phát hiện & chỉnh sửa:* Nhóm yêu cầu AI phải tinh giản, tách bạch rõ ràng giữa **Nhóm biến đổi kiểu/số học** và **Nhóm làm sạch văn bản**, loại bỏ các cột không cần thiết để bảng đặc tả tập trung, dễ theo dõi.
4. **AI đề xuất dùng biểu thức `r'\W\s+'` làm mất dấu câu của văn bản:**
   * *Sai sót của AI:* Trong một gợi ý xử lý khoảng trắng, biểu thức `r'\W\s+'` vô tình xóa sạch các dấu chấm câu, dấu chấm than `!`, dấu hỏi `?` và dấu nháy đơn `'` trong review.
   * *Nhóm phát hiện & chỉnh sửa:* Nhóm nhận diện điều này sẽ phá hủy ngữ nghĩa cảm xúc của mô hình LLM, và đã sửa lại thành `r'\s+'` kết hợp giữ nguyên các dấu câu và icon emoji.

---

## 4. Nhóm kiểm chứng thế nào

Toàn bộ các đề xuất của AI đều phải vượt qua quy trình kiểm định 3 lớp nghiêm ngặt của nhóm trước khi được đưa vào codebase chính thức:

1. **Lớp 1 — Kiểm chứng thực nghiệm trên dữ liệu thật:**
   * Không tin vào giả định lý thuyết, nhóm luôn viết các câu lệnh Python độc lập kiểm tra trực tiếp trên các file `.parquet` và `.csv.gz` tầng Raw/Silver/Gold.
   * Đo đạc chính xác số lượng dòng missing giá (mốc 1 thiếu 33 dòng, mốc 2 thiếu 100% giá, mốc 3 thiếu 21 dòng, mốc 4 thiếu 20 dòng) để quyết định phương án giữ dòng và gắn cờ thay vì `dropna()`.
2. **Lớp 2 — Kiểm tra trực quan bằng công cụ bên ngoài:**
   * Mở trực tiếp các file kết quả `handle_label.csv` và `llm_label.csv` bằng Microsoft Excel để kiểm tra mắt người: xác thực font chữ tiếng Anh/emoji hiển thị chuẩn xác, không bị lỗi mã hóa Mojibake khi lưu bằng `utf-8-sig`.
4. **Lớp 4 — Đối chiếu chéo 3 bên:**
   * Mọi cột dữ liệu và luật QA đều được đối chiếu chéo giữa **Tài liệu Word nghiệp vụ của nhóm** $\leftrightarrow$ **File cấu hình `city.yaml`** $\leftrightarrow$ **Mã nguồn thực thi trong `src/qa.py`**, đảm bảo tính thống nhất xuyên suốt toàn bộ đề tài.
