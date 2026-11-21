# BÁO CÁO SỬ DỤNG TRÍ TUỆ NHÂN TẠO

**Dự án:** Phân tích thị trường Airbnb tại Cape Town  
**Môn học:** UET.DSE2049 — Lập trình cho Xử lý Dữ liệu  
**Nhóm:** Nhóm 02 — Lớp DSE2049 7  

## I. CÔNG CỤ AI VÀ MỤC ĐÍCH SỬ DỤNG

Nhóm sử dụng AI để hỗ trợ viết mã, giải thích lỗi, rà soát
logic xử lý dữ liệu và trình bày tài liệu.

| Công cụ / Model | Mục đích sử dụng |
|---|---|
| ChatGPT & Claude & Gemini | Giải thích lỗi và gợi ý cách xử lý dữ liệu |
| Codex & Antigravity CLI | Hỗ trợ tổng hợp yêu cầu và rà soát tài liệu |
| Antigravity IDE | Gợi ý mã nguồn trong quá trình lập trình |


## II. CÁC PROMPT THEN CHỐT VÀ CÁCH SỬ DỤNG KẾT QUẢ

### 0. Mẫu [Mục đích sử dụng]

**Công cụ / Model:**  

**Tệp liên quan:** [Ví dụ: src/qa.py]

**Prompt then chốt:**
> [Ghi lại prompt đã sử dụng.]

**Kết quả AI hỗ trợ:**
> [Mô tả ngắn gọn đoạn code, lời giải thích AI đưa ra.]

**Cách nhóm sử dụng:**
> [Ghi rõ phần đã áp dụng, chỉnh sửa, tự bổ sung hoặc loại bỏ.]

---

### 1. Hỗ trợ phát hiện và sửa lỗi

**Công cụ / Model:** Codex 

**Tệp liên quan:** download.py

**Prompt then chốt:**
> Gợi ý cách kiểm tra khi thư mục dữ liệu của dự án đã có một số tệp nhưng vẫn còn thiếu các tệp khác. Chương trình cần bỏ qua tệp đã tồn tại và chỉ tải những tệp còn thiếu theo danh sách trong cấu hình.

**Kết quả AI hỗ trợ:**
> AI gợi ý kiểm tra sự tồn tại của từng tệp trước khi tải. Hàm download_file() dùng os.path.exists(file_path) để bỏ qua tệp đã có; các tệp còn thiếu được tải bằng requests.get() với chế độ stream. Chương trình kiểm tra lỗi HTTP bằng raise_for_status() và báo lỗi nếu quá trình tải thất bại.

**Cách nhóm sử dụng:**
> Nhóm áp dụng việc kiểm tra riêng từng tệp trong danh sách download_files ở mỗi snapshot. Nhờ đó, khi chạy lại pipeline, chương trình có thể tải bổ sung các tệp còn thiếu mà không cần tải lại toàn bộ dữ liệu.

---

### 2. Rà soát dữ liệu thực tế và xây dựng quy chuẩn làm sạch

**Công cụ / Model:** Google Antigravity 

**Tệp liên quan:** data/processed/silver/, docs/qa_cleaning_spec.md

**Prompt then chốt:**
> Hãy viết script đọc t rực tiếp các file Parquet ở 4 snapshot mốc thời gian để kiểm tra xem cột nào thực sự có lỗi (thiếu giá, dính ký tự $, %, dính thẻ HTML, boolean lạ) để lập bảng quy chuẩn làm sạch.

**Kết quả AI hỗ trợ:**
> AI hỗ trợ viết script kiểm tra dữ liệu ở 4 snapshot và tổng hợp các vấn đề cần xử lý. Kết quả được dùng để xây dựng quy chuẩn làm sạch cho các bảng listings, calendar, reviews, neighbourhoods, handle_label và từ điển mã cờ QA.

**Cách nhóm sử dụng:**
> .Nhóm chạy kiểm tra trực tiếp trên dữ liệu và dùng kết quả thực nghiệm để điều chỉnh quy chuẩn. Bản ghi kiểm tra tình trạng thiếu giá ở 4 mốc lần lượt là 33 dòng, 100%, 21 dòng và 20 dòng. Nhóm lựa chọn giữ dòng và gắn cờ đối với dữ liệu thiếu giá. Nhóm cũng rà soát lại danh mục cột trong đặc tả, phân biệt các phép biến đổi kiểu dữ liệu, xử lý số và làm sạch văn bản để nội dung dễ theo dõi.

---

### 3. Xử lý lỗi hiển thị ký tự khi xuất dữ liệu review

**Công cụ / Model:** Google Antigravity / Gemini 3.8 Flash

**Tệp liên quan:** src/qa.py, handle_label.csv, llm_label.csv

**Prompt then chốt:**
> Khi lưu review bằng csv, phần comments có vài ký tự lỗi do excel, hướng dẫn tôi sửa.

**Kết quả AI hỗ trợ:**
> AI hướng dẫn sử dụng mã hóa utf-8-sig khi lưu CSV để hỗ trợ hiển thị ký tự trong Excel.

**Cách nhóm sử dụng:**
> Nhóm áp dụng cách xuất CSV bằng utf-8-sig, sau đó mở trực tiếp handle_label.csv và llm_label.csv bằng Microsoft Excel để kiểm tra văn bản tiếng Anh, ký tự đặc biệt và emoji.

---

### 4. Tối ưu mã làm sạch các cột có cùng định dạng
**Công cụ / Model:** Google Antigravity / Gemini 3.8 Flash

**Tệp liên quan:** src/qa.py

**Prompt then chốt:**
> Hàm clean_listing_df có nhiều cột cần làm sạch cùng định dạng (int, strip, float, bool, ...), hãy tạo vòng for để code gọn hơn.

**Kết quả AI hỗ trợ:**
> AI gợi ý gom các cột có cùng cách xử lý thành từng nhóm và sử dụng vòng lặp để giảm những đoạn mã lặp lại trong hàm clean_listing_df.

**Cách nhóm sử dụng:**
> Nhóm sử dụng gợi ý để tổ chức lại mã làm sạch theo định dạng của từng nhóm cột. Các phép biến đổi được đối chiếu với quy chuẩn QA, cấu hình và dữ liệu thực tế trước khi áp dụng.

## III. SAI SÓT CỦA AI VÀ CÁCH XỬ LÝ

### Trường hợp 0: Mẫu [Tên vấn đề, nếu có]

**Đề xuất của AI:**
> [...]

**Cách nhóm phát hiện:**
> [...]

**Cách sửa:**
> [...]

**Kết quả sau khi sửa:**
> [...]

---

### Trường hợp 1: Bỏ qua bước tải dữ liệu khi thư mục đã tồn tại

**Đề xuất của AI:**
> AI ban đầu gợi ý kiểm tra sự tồn tại của thư mục snapshot để quyết định có tải dữ liệu hay không. 

**Cách nhóm phát hiện:**
> Nhóm đọc lại và thấy cách này chưa phù hợp vì thư mục có thể đã được tạo nhưng vẫn thiếu một số tệp, chẳng hạn do lần tải trước bị gián đoạn.

**Cách sửa:**
> Nhóm chuyển sang kiểm tra từng tệp trong danh sách download_files. Trong src/download.py, hàm download_file() sử dụng os.path.exists(file_path) để bỏ qua riêng tệp đã tồn tại và tải các tệp còn thiếu. Việc thư mục snapshot đã có không làm bỏ qua toàn bộ bước tải.

**Kết quả sau khi sửa:**
> chương trình giữ nguyên các tệp đã có và tải bổ sung thành công tệp còn thiếu ở snapshot cụ thể.

--- 

### Trường hợp 2. Đưa quá nhiều cột vào bảng quy chuẩn làm sạch

**Đề xuất của AI:**
> AI ban đầu đưa toàn bộ 53 cột của bảng listings vào bảng quy tắc làm sạch, bao gồm các cột metadata và văn bản như amenities, license, host_verifications.

**Cách nhóm phát hiện:**
> Khi rà soát đặc tả, nhóm nhận thấy nhiều cột được liệt kê dù không có phép biến đổi số học hoặc quy tắc xử lý tương ứng cần mô tả.

**Cách sửa:**
> Nhóm yêu cầu tinh giản bảng đặc tả, phân biệt nhóm biến đổi kiểu dữ liệu và xử lý số với nhóm làm sạch văn bản, đồng thời loại bỏ các mục không cần thiết.

**Kết quả sau khi sửa:**
> Bảng quy chuẩn tập trung hơn vào các phép xử lý cần thực hiện, giúp nhóm dễ đối chiếu với mã nguồn và yêu cầu nghiệp vụ.

---

### Trường hợp 3. Biểu thức làm sạch khoảng trắng làm mất dấu câu trong review
**Đề xuất của AI:**
> AI gợi ý sử dụng biểu thức r'\W\s+' trong bước xử lý khoảng trắng của văn bản review.

**Cách nhóm phát hiện:**
> Nhóm rà soát và nhận thấy biểu thức này có thể làm mất dấu câu trong văn bản, ảnh hưởng đến thông tin cảm xúc phục vụ gán nhãn bằng LLM.

**Cách sửa:**
> Nhóm thay biểu thức bằng r'\s+' để chuẩn hóa khoảng trắng, đồng thời giữ các dấu câu và emoji trong review.

**Kết quả sau khi sửa:**
> Bước làm sạch khoảng trắng được điều chỉnh để giữ lại dấu câu và emoji, bảo toàn thêm thông tin ngữ nghĩa của review cho quá trình gán nhãn.

## END 