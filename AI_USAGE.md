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

## END 