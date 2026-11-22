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

---

### 5. Cải tiến trực quan hóa biểu đồ Doanh thu theo vùng phân tích qua các snapshot(KPI 4)

**Công cụ / Model:**  Gemini 4 Neon

**Tệp liên quan:** src/viz.py, data/processed/kpi_4_by_area.csv, figures/kpi4_revenue_by_region.png

**Prompt then chốt:**
> Kiểu biểu đồ nào trình bày truyền tải được ý nghĩa tốt hơn cho người xem. Tôi thấy dạng biểu đồ này không tốt (nhất là 1 mốc có tận 4 cột). Dựa vào dữ liệu, thử tạo biểu đồ Heatmap (Bản đồ nhiệt có ghi số) và Biểu đồ đường cho tôi xem và so sánh xem cái nào tốt nhất.

**Kết quả AI hỗ trợ:**
> AI phân tích nhược điểm của biểu đồ cột nhóm cũ (32 cột đứng sát nhau cho 8 vùng × 4 mốc, khó theo dõi xu hướng thời gian) và đề xuất 3 phương án thay thế: Heatmap, Multi-line chart và Small Multiples. Sau đó, AI đọc dữ liệu thực tế từ kpi_4_by_area.csv, vẽ song song 2 biểu đồ Heatmap và Multi-line chart để so sánh trực quan.

**Cách nhóm sử dụng:**
> Nhóm đối chiếu trực tiếp 2 biểu đồ thử nghiệm trên dữ liệu thật, quyết định chọn phương án 2 (Multi-line chart tô đậm Top 4 vùng có doanh thu cao nhất tại snapshot mới nhất, làm mờ 4 vùng còn lại và gắn nhãn trực tiếp ở đầu mút bên phải).

---

## III. SAI SÓT CỦA AI VÀ CÁCH XỬ LÝ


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

---

### Trường hợp 4: Đề xuất của AI chưa tối ưu cho mục tiêu thể hiện xu hướng chuỗi thời gian ở KPI 4

**Đề xuất của AI:**
> Khi nhóm phản ánh biểu đồ cột nhóm ở kpi4_revenue_by_region.png khó đọc, AI ban đầu khuyên dùng Phương án 1: Heatmap (Bản đồ nhiệt có ghi số) làm lựa chọn ưu tiên.

**Cách nhóm phát hiện:**
> Nhóm không áp dụng ngay mà cung cấp dữ liệu kpi_4_by_area.csv yêu cầu AI vẽ thử cả hai phương án để đối chiếu. Khi quan sát hình thực tế, nhóm nhận thấy Heatmap tuy hiện rõ số từng ô nhưng khó cảm nhận trực quan độ dốc tăng/giảm, tính mùa vụ theo quý và sự phân tầng giữa các nhóm vùng bằng biểu đồ đường.

**Cách sửa:**
> Nhóm loại bỏ đề xuất ưu tiên ban đầu của AI (Heatmap) và chọn Phương án 2 (Biểu đồ đường Multi-line chart). Nhóm đưa 4 mốc snapshot lên trục hoành, tô màu nổi bật Top 4 vùng dẫn đầu, làm mờ 4 vùng thấp hơn và tự động giãn nhãn ở cuối đường để tránh đè chữ.

**Kết quả sau khi sửa:**
> Biểu đồ mới trong kpi4_revenue_by_region.png thoáng mắt hơn hẳn, giúp người đọc nhận ra ngay 3 thông điệp chính: thị trường tách thành 2 tầng doanh thu rõ rệt, đỉnh mùa vụ rơi vào mốc 2026-03-30 (đặc biệt là cú bứt tốc của A06), và sự đổi ngôi giữa A01 với A05 tại mốc 2026-06-29.

---

## END 