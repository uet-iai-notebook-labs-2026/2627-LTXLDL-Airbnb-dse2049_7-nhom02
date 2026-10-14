# Project Flow — DSE2049 C07 G02

## 1. Thông tin dự án

- **Lớp:** UET.DSE2049 7
- **Nhóm:** 02
- **Thành phố:** Cape Town
- **Quốc gia:** South Africa
- **Tiền tệ:** ZAR
- **Mã dữ liệu:** `DSE2049-C07-G02-cape-town`
- **Nhóm trưởng:** Đỗ Văn Thái

Bài toán là xây dựng một pipeline xử lý dữ liệu Airbnb có thể chạy lại bằng một lệnh, có QA, KPI, trực quan hóa, thành phần LLM và khả năng kiểm chứng trên snapshot khác.

---

# 2. Mục tiêu của pipeline

Pipeline phải biến dữ liệu nguồn thành các sản phẩm phân tích:

```text
Inside Airbnb
      │
      ▼
Download
      │
      ▼
Raw data
      │
      ▼
Filtering + standardization
      │
      ▼
QA
      │
      ├──────────────► QA report
      │
      ▼
Processed data
      │
      ├──────────────► KPI
      │                    │
      │                    ▼
      │                 Figures
      │
      └──────────────► Reviews
                           │
                           ▼
                       LLM sample
                           │
                    ┌──────┴──────┐
                    ▼             ▼
                  LLM          Baseline
                    │             │
                    └──────┬──────┘
                           ▼
                       Evaluation
                           │
                           ▼
                     LLM KPI/Figure
```

Cuối cùng:

```text
python run_pipeline.py --config configs/cape-town.yaml
```

phải điều phối được quy trình.

---

# 3. Các snapshot của nhóm

| # | Snapshot |
|---|---|
| 1 | `2025-09-28` |
| 2 | `2025-12-29` |
| 3 | `2026-03-30` |
| 4 | `2026-06-29` |

Thông tin này nằm trong config, không hard-code trong source code.

---

# 4. Cấu trúc dữ liệu

## Raw

```text
data/raw/cape-town/2025-09-28/
├── listings.csv.gz
├── calendar.csv.gz
└── reviews.csv.gz
```

Tương tự cho 3 snapshot còn lại.

Raw data không commit vào Git.

---

## Processed

Ví dụ:

```text
data/processed/
├── listings/
├── calendar/
├── reviews/
├── llm_results.csv
├── gold_labels.csv
└── kpi_*.csv
```

Cấu trúc thư mục cụ thể có thể được Tech Lead chốt, nhưng interface dữ liệu phải tuân theo `data_contract.md`.

---

# 5. Pipeline stages

## Stage 1 — Config

Input:

```text
configs/cape-town.yaml
```

Config chứa:

- city;
- snapshot dates;
- data root;
- tham số QA;
- tham số sampling;
- cấu hình LLM nếu cần.

Không chứa API key thật.

---

## Stage 2 — Download

Module:

```text
src/download.py
```

Nhiệm vụ:

1. Đọc config.
2. Tạo URL theo city + snapshot.
3. Tải 3 file:
   - listings;
   - calendar;
   - reviews.
4. Lưu vào `data/raw/`.
5. Cache file đã tải.
6. Kiểm tra file tồn tại.
7. Kiểm tra có dòng.
8. Kiểm tra cột khóa.
9. Tránh tải lại nếu cache hợp lệ.

---

## Stage 3 — Filter & standardize

Từ dữ liệu raw:

### Listings

Giữ đúng 1.000 `listing_id` của nhóm.

### Calendar

Giữ dòng có `listing_id` thuộc 1.000 listing.

Kỳ vọng:

```text
365,000 rows/snapshot
```

### Reviews

Giữ đúng 5.000 `review_id` của nhóm.

Đồng thời gắn:

```text
snapshot_date
analysis_area
```

khi phù hợp.

---

# 6. Stage 4 — QA

Module:

```text
src/qa.py
```

Kiểm tra:

- missing;
- outlier;
- duplicate trong snapshot;
- duplicate giữa snapshot;
- sai kiểu;
- danh mục không nhất quán;
- tọa độ bất thường;
- giá bất thường;
- số đêm bất thường.

Mỗi rule phải có:

```text
Tên
→ Điều kiện
→ Lý do
→ Hành động
```

Ưu tiên `flag` thay vì xóa dữ liệu nếu có thể.

Output:

```text
reports/qa_report.csv
```

Báo cáo tác động phải có:

- số dòng;
- tỷ lệ;
- KPI trước QA;
- KPI sau QA.

---

# 7. Stage 5 — LLM

Module:

```text
src/llm.py
```

Input:

```text
review sample
```

Output có cấu trúc:

```text
review_id
sentiment
positive_aspects
negative_aspects
language
```

Cần:

- structured output;
- enum;
- cache;
- retry;
- sample cố định;
- seed;
- `--skip-llm`.

Nếu chạy:

```bash
python run_pipeline.py --config configs/cape-town.yaml --skip-llm
```

pipeline phải đọc kết quả LLM đã lưu nếu kết quả phù hợp tồn tại.

Nếu không có:

```text
CẦN KẾT QUẢ LLM
```

nhưng vẫn phải tạo các sản phẩm không phụ thuộc LLM.

---

# 8. Stage 6 — Baseline

Module:

```text
src/baseline.py
```

Dùng:

- regex;
- keyword;
- emotion dictionary.

Mục đích không phải thay thế LLM mà làm phương pháp đối chứng.

---

# 9. Stage 7 — Evaluation

Module:

```text
src/evaluate.py
```

So sánh:

```text
gold label
     │
     ├── LLM
     │
     └── baseline
```

Báo cáo:

- Accuracy hoặc F1;
- lỗi theo loại;
- trường hợp LLM tốt hơn;
- trường hợp baseline tốt hơn;
- hallucination.

Phải có ít nhất một lỗi hallucination thật mà nhóm đã bắt được.

---

# 10. Stage 8 — KPI

Module:

```text
src/kpi.py
```

Có 5–8 KPI.

Mỗi KPI:

```text
Tên
→ Mục tiêu
→ Công thức
→ Đơn vị
```

Tính sau QA.

Ít nhất một KPI phải phân tích theo:

```text
analysis_area
+
time
+
comparison city
```

Ít nhất một KPI sử dụng kết quả LLM.

Output:

```text
data/processed/kpi_*.csv
```

và có:

```text
snapshot_date
```

---

# 11. Stage 9 — Visualization

Module:

```text
src/viz.py
```

Sinh hình tự động vào:

```text
figures/
```

Phải phủ:

1. Không gian.
2. Thời gian.
3. So sánh thành phố.
4. LLM.

Mỗi hình có:

- title mang thông điệp;
- axis label;
- đơn vị;
- source;
- snapshot;
- phần giải thích 2–4 câu.

Không chỉnh hình thủ công ngoài pipeline.

---

# 12. Stage 10 — Report

PDF:

```text
reports/report.pdf
```

10–15 trang.

Phải có:

- thông tin nhóm;
- thành phố;
- snapshot;
- commit;
- stakeholder;
- câu hỏi;
- data;
- QA;
- KPI;
- LLM;
- kết quả;
- comparison;
- limitations;
- references.

Cách kể nên bắt đầu bằng kết luận thay vì kể tuần tự theo quá trình làm.

---

# 13. Phân chia 5 role

## Role 1 — Data Engineer

Ownership:

```text
configs/
data/raw/
data/processed input
src/download.py
data contract
```

Trách nhiệm:

- download;
- snapshot;
- cache;
- filtering;
- schema;
- reproducibility.

---

## Role 2 — Data Quality Engineer

Ownership:

```text
src/qa.py
reports/qa_report.csv
```

Trách nhiệm:

- QA rules;
- validation;
- before/after QA;
- data quality report.

---

## Role 3 — LLM & Evaluation Engineer

Ownership:

```text
src/llm.py
src/baseline.py
src/evaluate.py
data/processed/llm_results.csv
```

Trách nhiệm:

- sampling;
- LLM;
- cache;
- gold labels;
- baseline;
- evaluation;
- hallucination analysis;
- cost estimation.

---

## Role 4 — Data Analyst & Visualization

Ownership:

```text
src/kpi.py
src/viz.py
figures/
```

Trách nhiệm:

- stakeholder questions;
- KPI;
- statistical summaries;
- spatial/time/comparison analysis;
- visualization;
- insight.

---

## Role 5 — Tech Lead / Integration

Ownership:

```text
run_pipeline.py
README.md
requirements.txt
.gitignore
integration tests
```

Trách nhiệm:

- orchestration;
- integration;
- testing;
- Git workflow;
- reproducibility;
- final package.

---

# 14. Làm việc song song

Không dùng mô hình:

```text
DE → QA → LLM → Analyst → Integration
```

vì sẽ khiến các role phải chờ nhau.

Mô hình nên là:

```text
             DATA CONTRACT
                  │
       ┌──────────┼──────────┐
       ▼          ▼          ▼
      QA         LLM      ANALYST
       │          │          │
       │          │          │
       └──────────┼──────────┘
                  ▼
             INTEGRATION
```

## Mock-first

Khi Data Engineer chưa có dữ liệu thật:

- QA dùng mock data;
- LLM dùng mock reviews;
- Analyst dùng mock tables;
- Integration dùng stub.

Khi interface ổn định, thay mock bằng real data.

---

# 15. Checkpoints

## Checkpoint 1 — Data Contract

Điều kiện:

- schema chốt;
- keys chốt;
- snapshot chốt;
- input/output của module chốt.

## Checkpoint 2 — Data Pipeline

Điều kiện:

- 4 snapshot tải được;
- filter đúng;
- cache;
- integrity check.

## Checkpoint 3 — QA

Điều kiện:

- QA chạy được trên toàn bộ snapshot;
- `qa_report.csv`;
- before/after QA.

## Checkpoint 4 — LLM

Điều kiện:

- 1.000 sample;
- 100 gold labels;
- LLM;
- baseline;
- evaluation;
- cache.

## Checkpoint 5 — Analytics

Điều kiện:

- 5–8 KPI;
- đủ 4 góc visualization;
- ít nhất một KPI dùng LLM.

## Checkpoint 6 — E2E

Điều kiện:

```bash
python run_pipeline.py --config configs/cape-town.yaml
```

chạy được trên máy sạch theo README.

---

# 16. Luồng dependency

### Dependency cứng

```text
Data Contract
      ↓
Download / Filter
      ↓
QA
      ↓
Final KPI
```

và:

```text
Review schema
      ↓
LLM
      ↓
LLM KPI / Figure
```

### Dependency mềm

Các role có thể dùng mock data trước khi upstream hoàn thành.

Ví dụ:

```text
DE chưa xong
   ↓
LLM vẫn làm schema + prompt + cache
```

```text
QA chưa xong
   ↓
Analyst vẫn làm KPI prototype
```

---

# 17. Definition of Done

Project chỉ được coi là hoàn thành khi:

- [ ] Chạy bằng một lệnh.
- [ ] Không hard-code city/snapshot.
- [ ] Download có cache.
- [ ] LLM có cache.
- [ ] Có `--skip-llm`.
- [ ] Có deterministic sampling.
- [ ] Có QA.
- [ ] Có `qa_report.csv`.
- [ ] Có 5–8 KPI.
- [ ] Có KPI dùng LLM.
- [ ] Có 4 góc visualization.
- [ ] Có LLM vs baseline.
- [ ] Có ít nhất 100 gold labels.
- [ ] Có hallucination thật.
- [ ] Có cost estimation.
- [ ] Có report PDF.
- [ ] Không commit raw data.
- [ ] Có README.
- [ ] Pipeline chạy được với snapshot mới chỉ bằng sửa config.

---

# 18. Held-out snapshot

Một kiểm tra quan trọng là giả lập việc giảng viên đổi snapshot.

Không sửa source code.

Chỉ đổi:

```yaml
snapshots:
  - <new snapshot>
```

Pipeline phải:

```text
download
→ QA
→ KPI
→ figures
```

vẫn hoạt động.

LLM không được tự gọi API khi chấm.

---

# 19. Nguyên tắc vận hành của nhóm

1. Interface trước, implementation sau.
2. Mock data trước, real data sau.
3. Mỗi module có owner.
4. Không tự ý đổi schema.
5. Pull Request phải được review.
6. Không commit API key.
7. Không commit raw data.
8. Mọi output quan trọng phải có reproducibility.
9. Mỗi kết luận trong report phải dẫn đến hình/bảng.
10. Tuần cuối không phát triển feature lớn; chỉ integration, QA, report và rehearsal.
