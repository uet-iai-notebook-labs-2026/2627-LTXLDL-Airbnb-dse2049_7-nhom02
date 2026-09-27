# 2627-LTXLDL-Airbnb-<TenNhom>

**Bài tập lớn cuối kỳ — Inside Airbnb**
**Môn học:** Lập trình xử lý dữ liệu (UET.DSE2049), học kỳ 1, năm học 2026–2027.
**Đề bài chính thức:** [Bài tập lớn Inside Airbnb](https://courses.iaidev.com/programming-for-data-processing/2627-1/projects/project_airbnb.html)

Phân tích thị trường Airbnb cho thành phố **<Tên thành phố chính>**.

---

## 1. Thông tin nhóm

- **Mã lớp:** <TODO: Mã lớp>
- **Tên/mã nhóm:** <TODO: Tên nhóm>
- **Thành phố được phân công:** <TODO: Tên thành phố được phân công>
- **Bên đặt hàng phân tích:** <TODO: Bên đặt hàng (chính quyền thành phố, quỹ đầu tư, hiệp hội du lịch...)>
- **Bốn mốc dữ liệu:** <TODO: Bốn mốc dữ liệu theo đề bài (ví dụ: 2025-09-14, 2025-12-14, 2026-03-21, 2026-06-24)>

**Thành viên & Công việc phụ trách:**
*(Yêu cầu: Mỗi thành viên phải tự giải thích được toàn bộ mã nguồn và số liệu mà nhóm đã nộp trong quá trình vấn đáp)*

| Họ tên | MSSV | GitHub username | Công việc phụ trách |
|---|---|---|---|
| Đỗ Văn Thái | <TODO> | <TODO> | Thu thập dữ liệu và chuẩn bị, làm sạch dữ liệu |
| Nguyễn Thị Hải Yến | <TODO> | <TODO> | Hoàn thiện KPI, insight, visualization |
| Nguyễn Thị Ngọc Anh | <TODO> | <TODO> | Đảm bảo chất lượng và độ sạch của dữ liệu (QA) |
| Trần Thanh An | <TODO> | <TODO> | Sử dụng LLM biến review thành dữ liệu có cấu trúc, đảm bảo AI chính xác, tin cậy |
| Đồng Xuân Vũ | <TODO> | <TODO> | Kết nối các thành phần, đảm bảo hệ thống hoạt động ổn định, kiểm chứng |

---

## 2. Môi trường đã kiểm thử

- **Hệ điều hành:** <vd Windows 11 23H2 / macOS 14.5 / Ubuntu 22.04>
- **Kiến trúc máy:** <vd x86_64 / arm64>
- **Phiên bản Python:** Xem file `.python-version` (cài bằng `pyenv` hoặc `uv`)
- **Công cụ cài thư viện:** <vd pip 24.0 + venv>

---

## 3. Hướng dẫn cài đặt (Chỉ làm 1 lần)

### Bước 1: Cài đúng phiên bản Python
Xem phiên bản trong `.python-version`. Có 3 cách:

**Cách A - dùng `pyenv` (Khuyến nghị nếu máy chưa có Python đúng bản):**
```bash
pyenv install $(cat .python-version)
pyenv local $(cat .python-version)
```

**Cách B - dùng `uv` (Nhanh, tự tải Python nếu thiếu):**
```bash
uv python install
```

**Cách C - Máy đã có sẵn đúng bản Python:** 
Bỏ qua bước này, chỉ cần đảm bảo lệnh `python --version` khớp với `.python-version`.

### Bước 2: Tạo môi trường ảo (Virtual Environment)
```bash
python -m venv .venv

# Kích hoạt môi trường ảo:
# Trên Windows (PowerShell):
.venv\Scripts\Activate.ps1
# Trên macOS / Linux:
source .venv/bin/activate
```
> **Lưu ý:** Luôn kiểm tra thấy `(.venv)` ở đầu dòng lệnh trước khi làm bước tiếp theo.

### Bước 3: Cài đặt thư viện
```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### Bước 4: Khai báo khoá API (Dùng cho phần trích xuất LLM)
```bash
cp .env.example .env
```
Mở `.env`, điền `GEMINI_API_KEY=<khoá của bạn>` (xin khoá miễn phí tại Google AI Studio).
> *File `.env` đã được loại trừ trong `.gitignore` để bảo mật. Pipeline sẽ đọc khóa API từ biến môi trường để giảng viên có thể chạy lại bằng khóa riêng.*

### Bước 5: Kiểm tra cài đặt thành công
```bash
python -c "import pandas, geopandas, sklearn; print('OK')"
```

---

## 4. Chạy Pipeline xử lý

Pipeline xử lý được thiết kế chạy bằng một lệnh duy nhất. Mọi cấu hình (đường dẫn dữ liệu, các mốc thời gian, tham số QA, LLM) được đọc từ file YAML trong `configs/`.

**Chạy đầy đủ (Có gọi API đến LLM để trích xuất đánh giá):**
*Yêu cầu phải có khoá API hợp lệ trong `.env`.*
```bash
python run_pipeline.py --config configs/<city>.yaml
```

**Chạy KHÔNG gọi LLM (Dùng cho chấm điểm và test):**
*Dùng kết quả LLM đã cache sẵn trong `data/processed/llm_cache.jsonl`, không tốn chi phí API.*
```bash
python run_pipeline.py --config configs/<city>.yaml --skip-llm
```

**Các tệp kết quả (Output) sinh ra:**
- `data/processed/kpi_*.csv` — 5-8 chỉ số KPI (theo không gian, thời gian, và ít nhất 1 KPI dùng kết quả LLM).
- `figures/*.png` — Hình ảnh trực quan hoá sinh tự động.
- `reports/qa_report.csv` — Báo cáo các bước QA và tác động (số dòng bị loại, thay đổi KPI).

---

## 5. Cấu hình dùng để chấm lại

- **Cấu hình chính thức:** `configs/<city>.yaml` (Chứa các thông tin như: `data_root`, danh sách `snapshots`, `qa` rules, thông số `llm` và `kpi`).
- **Mốc chụp kiểm chứng (Held-out):** Khi chấm, giảng viên có thể thay thế bằng file cấu hình trỏ vào một snapshot khác chưa được nhóm xử lý. Mã nguồn đảm bảo chạy bình thường khi đổi tham số `--config` mà không cần chỉnh sửa code (`run_pipeline.py`).

---

## 6. Tự kiểm tra trước khi nộp (Checklist)

Để đảm bảo quy trình đạt chuẩn chấm điểm, nhóm cần thực hiện mô phỏng:
- [ ] Thành viên khác trong nhóm (hoặc tự tạo folder mới) clone repo về máy.
- [ ] Cài đặt môi trường sạch tuân thủ đúng Mục 3 (Không copy thư mục `.venv` hay `.env` cũ).
- [ ] Chạy pipeline: `python run_pipeline.py --config configs/<city>.yaml --skip-llm` **mà không cần cấu hình khoá API**.
- [ ] Đảm bảo toàn bộ số liệu KPI, báo cáo QA, và hình vẽ sinh ra khớp hoàn toàn với báo cáo `.pdf` đã nộp.
- [ ] Đảm bảo dữ liệu thô (raw) được script `src/download.py` tự động tải từ Inside Airbnb (có báo lỗi nếu thiếu file).

---

## 7. Cấu trúc thư mục của dự án

Tuân thủ nghiêm ngặt theo yêu cầu từ đề bài:
```text
.
├── configs/              # Các tệp cấu hình YAML (chứa dataRoot, snapshots, biến QA/KPI/LLM)
│   └── <city>.yaml
├── data/
│   ├── raw/              # Dữ liệu thô tải từ Inside Airbnb (TUYỆT ĐỐI KHÔNG COMMIT, nằm trong .gitignore)
│   ├── processed/        # Dữ liệu sạch, bảng kpi_*.csv, và llm_cache.jsonl (Commit vì < 50MB)
│   └── samples/          # Tập mẫu để test + gold_labels.csv (≥100 nhãn gán bằng tay)
├── src/                  # Mã nguồn tách module:
│   ├── download.py       # Tải và kiểm tra tính toàn vẹn của dữ liệu
│   ├── qa.py             # Làm sạch, áp dụng rule QA, xuất qa_report.csv
│   ├── kpi.py            # Tính toán 5-8 chỉ số KPI
│   ├── llm.py            # Gọi LLM API trích xuất cảm xúc/khía cạnh từ reviews (có cache)
│   ├── baseline.py       # Phương pháp đối chứng (không dùng LLM)
│   ├── evaluate.py       # Đánh giá LLM vs baseline trên gold_labels.csv (tính Accuracy/F1)
│   └── viz.py            # Render hình ảnh tự động
├── figures/              # Biểu đồ/đồ thị được lưu tự động (không vẽ tay)
├── reports/              # Lưu trữ report.pdf (tối đa 10 trang), slides.pdf, qa_report.csv
├── notebooks/            # (Tùy chọn) Chứa các file Jupyter Notebook dùng để EDA, khảo sát nháp
├── run_pipeline.py       # (Entry point) Lệnh duy nhất để kích hoạt tuần tự toàn bộ các module src/
├── .python-version       # Ghi nhận chính xác 1 dòng phiên bản Python đã test (VD: 3.10.12)
├── .env.example          # Template biến môi trường
├── .gitignore            # Chặn data/raw/, .venv/, .env
├── AI_USAGE.md           # BẮT BUỘC: Nhật ký khai báo rõ ràng cách sử dụng AI, prompt, và công cụ
├── README.md             # Tài liệu dự án (File này)
└── requirements.txt      # Khóa cứng (pinned) các thư viện cần thiết
```

---

## 8. Quy định nộp bài

- Commit và push thường xuyên từ đầu kỳ để lưu vết phân công công việc.
- Cập nhật liên tục file `AI_USAGE.md` (giấu/khai man sẽ vi phạm quy chế minh bạch AI của môn học).
- **Mốc 2 (Nộp bản cuối):** Tạo tag và push lên nhánh chính:

```bash
git tag final
git push origin final
```

- Ghi lại **commit SHA** của tag `final` vào báo cáo kỹ thuật. Vấn đáp cá nhân theo chế độ ĐÓNG (không dùng AI, độc lập bảo vệ code và số liệu).
