# Project Deadline Plan — DSE2049 C07 G02

## 1. Thông tin chung

| Trường | Giá trị |
|---|---|
| Môn | UET.DSE2049 — Programming for Data Processing |
| Lớp | DSE2049 7 |
| Nhóm | 02 |
| Thành phố | Cape Town |
| Data code | `DSE2049-C07-G02-cape-town` |
| Số role | 5 |
| Mục tiêu | Hoàn thành pipeline end-to-end, report, figures và chuẩn bị vấn đáp |

> **Cách dùng:** Deadline dưới đây bám theo **tuần học** trong lịch giảng dạy được cung cấp, thay vì tự đoán ngày lịch cụ thể. Nếu giảng viên công bố ngày nộp chính thức, nhóm thay ngày đó vào cột "Ngày thực tế" nhưng giữ nguyên thứ tự milestone.

---

# 2. Nguyên tắc phân bổ thời gian

Nhóm không làm theo kiểu:

```text
Role 1 xong → Role 2 bắt đầu → Role 3 bắt đầu → ...
```

Mà làm theo mô hình:

```text
             DATA CONTRACT
                  │
       ┌──────────┼───────────┐
       ▼          ▼           ▼
      DE          QA       LLM/BASELINE
       │          │           │
       │          └─────┐     │
       │                ▼     │
       └────────────► ANALYSIS
                       │
                       ▼
                  INTEGRATION
                       │
                       ▼
                 REPORT + VIVA
```

Khoảng **70–80% công việc có thể song song**.

Chỉ có một số checkpoint phải khóa interface:

1. Data Contract.
2. Input/output schema.
3. Processed data chính.
4. KPI cuối.
5. Full pipeline integration.
6. Final validation.

---

# 3. Năm role

| Role | Ownership chính | File/module chính |
|---|---|---|
| R1 — Data Engineer | Download, snapshot, filtering, data pipeline | `src/download.py`, config, processed input |
| R2 — Data Quality Engineer | QA, validation, QA report | `src/qa.py`, `reports/qa_report.csv` |
| R3 — LLM & Evaluation Engineer | LLM, baseline, gold labels, evaluation | `src/llm.py`, `baseline.py`, `evaluate.py` |
| R4 — Data Analyst & Visualization | KPI, insight, figures | `src/kpi.py`, `src/viz.py`, `figures/` |
| R5 — Tech Lead / Integration | Orchestration, Git, testing, README, final integration | `run_pipeline.py`, README, tests |

---

# 4. Tổng quan deadline

| Milestone | Deadline | Kết quả bắt buộc |
|---|---|---|
| M0 — Chốt scope | Cuối tuần 4 | Data contract + role + câu hỏi phân tích |
| M1 — Data foundation | Cuối tuần 5 | Download/filter 4 snapshot + mock interfaces |
| M2 — QA foundation | Cuối tuần 7 | QA rules + QA pipeline chạy được |
| M3 — LLM foundation | Cuối tuần 8 | LLM + baseline + 100 gold labels |
| M4 — Analytics | Cuối tuần 9 | KPI draft + figures draft |
| M5 — Full integration | Giữa tuần 10 | One-command pipeline |
| M6 — Freeze | Cuối tuần 10 | Code/data/figures freeze |
| M7 — Rehearsal | Sau tuần 10 trước vấn đáp | Demo + report + viva rehearsal |

---

# 5. WEEK 1–3 — Chuẩn bị kiến thức

## Mục tiêu chung

Chưa cần chạy full project.

Tập trung học:

- Python xử lý dữ liệu;
- NumPy;
- pandas;
- đọc dữ liệu;
- xử lý chuỗi;
- datetime;
- cấu trúc dữ liệu;
- Git/GitHub.

### R1 — Data Engineer

**Việc:**
- đọc cấu trúc CSV;
- pandas;
- `merge`;
- `groupby`;
- xử lý file;
- tìm hiểu cách download dữ liệu.

**Deadline:** cuối tuần 3.

**Done khi:**
- có thể đọc 3 loại dataset;
- biết join `listing_id`;
- hiểu snapshot là gì;
- hiểu raw/processed.

**Nâng cấp nếu dư thời gian:**
- viết prototype downloader nhỏ;
- thử checksum/file validation.

### R2 — Data Quality

**Việc:**
- học missing value;
- duplicate;
- outlier;
- datatype;
- categorical validation.

**Deadline:** cuối tuần 3.

**Done khi:**
- lập được danh sách QA rule ban đầu.

### R3 — LLM & Evaluation

**Việc:**
- học xử lý text;
- regex;
- keyword;
- sentiment dictionary;
- đọc notebook bài 11;
- hiểu structured output.

**Deadline:** cuối tuần 3.

**Done khi:**
- chạy thử được baseline sentiment;
- hiểu input/output của LLM.

### R4 — Analyst & Visualization

**Việc:**
- pandas aggregation;
- matplotlib;
- seaborn nếu môn cho phép;
- KPI;
- cách đọc biểu đồ;
- bài 12–13.

**Deadline:** cuối tuần 3.

**Done khi:**
- có thể biến một DataFrame thành KPI + chart.

### R5 — Tech Lead

**Việc:**
- Git/GitHub;
- branch;
- pull request;
- requirements;
- `.gitignore`;
- README;
- hiểu project structure.

**Deadline:** cuối tuần 3.

**Done khi:**
```text
repo/
├── src/
├── data/
├── docs/
├── figures/
├── reports/
└── README.md
```
đã được tạo.

---

# 6. WEEK 4 — Chốt Data Contract

Đây là checkpoint quan trọng nhất trước khi code nhiều.

## Cả nhóm

**Deadline: cuối tuần 4**

Chốt:

- 4 snapshot;
- 1.000 listing;
- 5.000 review;
- key;
- schema;
- `snapshot_date`;
- `analysis_area`;
- raw/processed;
- input/output từng role;
- cách sampling;
- cách lưu LLM result.

Files:

```text
docs/data_contract.md
docs/project_flow.md
docs/data_notes.md
```

### R1

- hoàn thiện data contract phần input;
- config schema.

### R2

- hoàn thiện QA rule specification.

### R3

- hoàn thiện LLM output schema;
- baseline output schema.

### R4

- draft KPI list;
- draft analytical questions.

### R5

- review toàn bộ contract;
- tạo issue/task board;
- quy định branch/PR.

**Checkpoint:** Sau tuần 4 không được tự ý đổi key/schema mà không báo cả nhóm.

---

# 7. WEEK 5 — Data Foundation

## R1 — Data Engineer

**Deadline: cuối tuần 5**

Phải hoàn thành:

- downloader;
- 4 snapshot;
- cache download;
- file existence check;
- row check;
- key check;
- filtering;
- standardization;
- `snapshot_date`.

Expected:

```text
4 snapshots
×
1,000 listings
```

và:

```text
4 snapshots
×
5,000 reviews
```

Calendar:

```text
4 snapshots
×
365,000 rows
```

nếu dữ liệu đầy đủ theo yêu cầu.

### R2

Không chờ R1.

Dùng mock data để viết:

- `qa.py`;
- validation functions;
- QA report schema.

### R3

Không chờ R1.

Dùng mock reviews:

- prompt;
- structured schema;
- parser;
- cache;
- retry;
- baseline.

### R4

Không chờ R1.

Dùng mock table:

- KPI formulas;
- chart prototypes.

### R5

- tích hợp module bằng mock;
- kiểm tra import;
- tạo test skeleton.

**Checkpoint:** cuối tuần 5 có thể thay mock bằng real data mà không phải viết lại module.

---

# 8. WEEK 6 — Giữa kỳ / ổn định interface

Không mở feature lớn.

## Cả nhóm

**Mục tiêu:**

- kiểm tra tiến độ;
- sửa dependency;
- review code;
- xác nhận schema.

### R1

- kiểm tra 4 snapshot;
- kiểm tra reproducibility.

### R2

- test QA với dữ liệu thật nếu đã có;
- sửa rule.

### R3

- test LLM trên sample nhỏ;
- kiểm tra output invalid.

### R4

- kiểm tra KPI với processed sample.

### R5

- merge các branch ổn định;
- kiểm tra repository.

---

# 9. WEEK 7 — QA hoàn chỉnh

Bài 10 là mốc tự nhiên để khóa phần QA.

## R2 — Data Quality Engineer

**Deadline: cuối tuần 7**

Hoàn thành:

- missing;
- price outlier;
- nights outlier;
- coordinate outlier;
- duplicate trong snapshot;
- duplicate giữa snapshot;
- datatype;
- category inconsistency.

Mỗi rule:

```text
Tên
→ Điều kiện
→ Lý do
→ Hành động
```

Output:

```text
reports/qa_report.csv
```

Phải có:

```text
row_count
error_count
error_rate
before_QA
after_QA
```

### R1

- cung cấp processed input ổn định;
- sửa data issues do QA phát hiện.

### R3

- QA review phần reviews;
- xử lý empty/malformed comments.

### R4

- bắt đầu tính KPI chính trên data sau QA.

### R5

- integration test QA stage.

**Checkpoint:** QA chạy được trên cả 4 snapshot.

---

# 10. WEEK 8 — LLM hoàn chỉnh

Bài 11 là mốc chính.

## R3 — LLM & Evaluation Engineer

**Deadline: cuối tuần 8**

Hoàn thành:

### Sampling

```text
1,000 reviews
```

Có:

- fixed seed;
- saved `review_id`;
- sampling rationale.

### Gold labels

```text
≥ 100 reviews
```

Có:

- hướng dẫn gán;
- xử lý disagreement;
- ghi nhận việc dịch máy nếu dùng.

### LLM

Có:

- structured output;
- enum;
- cache;
- retry;
- token/request counting;
- cost estimation.

### Baseline

- regex;
- keyword;
- sentiment dictionary.

### Evaluation

- Accuracy/F1;
- error analysis;
- LLM vs baseline;
- ít nhất 1 hallucination thật.

### R1

- bảo đảm review data ổn định;
- giúp xác định cache identity/config hash nếu cần.

### R2

- kiểm tra output LLM malformed/missing.

### R4

- xác định KPI dùng LLM.

### R5

- tích hợp `--skip-llm`.

**Checkpoint:** người chấm có thể chạy:

```bash
python run_pipeline.py --config configs/cape-town.yaml --skip-llm
```

mà không cần API key và các phần không phụ thuộc LLM vẫn chạy.

---

# 11. WEEK 9 — KPI + Visualization

Bài 12–13 là mốc chính.

## R4 — Data Analyst & Visualization

**Deadline: cuối tuần 9**

Hoàn thành:

### KPI

5–8 KPI.

Mỗi KPI:

```text
Tên
Mục tiêu
Công thức
Đơn vị
```

Phải có:

- time;
- spatial;
- comparison;
- ít nhất 1 KPI LLM.

### Figures

Phải phủ:

1. Không gian.
2. Thời gian.
3. Đối chứng.
4. LLM.

Mỗi figure:

- title mang thông điệp;
- axis;
- unit;
- source;
- snapshot;
- 2–4 câu interpretation.

### R1

- đảm bảo KPI input có `snapshot_date`;
- hỗ trợ city comparison.

### R2

- kiểm tra KPI dùng data sau QA.

### R3

- cung cấp LLM result cho KPI/figure.

### R5

- kiểm tra figures sinh tự động.

**Checkpoint:** không còn figure quan trọng nào cần tạo thủ công.

---

# 12. WEEK 10 — Data Storytelling + Final Integration

Bài 14 là tuần cuối.

## R5 — Tech Lead / Integration

**Deadline: giữa tuần 10**

Phải chạy được:

```bash
python run_pipeline.py --config configs/cape-town.yaml
```

Một lần chạy phải điều phối:

```text
download
→ validation
→ processing
→ QA
→ LLM/cache
→ KPI
→ figures
```

Có:

- `--skip-llm`;
- deterministic behavior;
- error handling;
- logging;
- README.

---

## R1

**Deadline: giữa tuần 10**

- freeze downloader;
- freeze config;
- freeze processed schema;
- kiểm tra máy sạch.

---

## R2

**Deadline: giữa tuần 10**

- freeze QA rules;
- QA report final;
- kiểm tra tất cả snapshot.

---

## R3

**Deadline: giữa tuần 10**

- freeze LLM output;
- freeze gold labels;
- evaluation final;
- cost report;
- hallucination example.

---

## R4

**Deadline: giữa tuần 10**

- freeze KPI;
- freeze figures;
- freeze analytical conclusions.

---

# 13. WEEK 10 — Freeze

## Cuối tuần 10

**Code freeze.**

Không thêm:

- KPI mới;
- feature mới;
- model mới;
- chart mới chỉ vì "cho đẹp";
- refactor lớn.

Chỉ sửa:

- bug;
- reproducibility;
- lỗi formatting;
- lỗi report;
- lỗi pipeline.

Tag:

```text
v1.0-final
```

---

# 14. Sau tuần 10 — Report & Vấn đáp

## R5

Chủ trì:

- final report;
- README;
- demo;
- Git cleanup.

## R1

Phải giải thích được:

- snapshot;
- raw vs processed;
- cache;
- config;
- reproducibility;
- pipeline.

## R2

Phải giải thích được:

- tại sao chọn QA rule;
- tại sao flag thay vì delete;
- tác động trước/sau QA.

## R3

Phải giải thích được:

- LLM;
- baseline;
- sampling;
- gold label;
- Accuracy/F1;
- hallucination;
- cost;
- `--skip-llm`.

## R4

Phải giải thích được:

- stakeholder;
- KPI;
- công thức;
- insight;
- limitation;
- tại sao chọn figure.

## R5

Phải giải thích được:

- orchestration;
- dependency;
- testing;
- one-command;
- reproducibility;
- Git workflow.

---

# 15. Bảng deadline riêng cho từng role

## R1 — Data Engineer

| Deadline | Việc | Mức hoàn thành |
|---|---|---|
| Cuối W3 | Học pandas/file processing + prototype | 20% |
| Cuối W4 | Data Contract + config schema | 30% |
| Cuối W5 | Download + cache + filter 4 snapshot | 60% |
| Cuối W6 | Reproducibility + validation | 70% |
| Cuối W7 | Input ổn định cho QA/KPI | 80% |
| Giữa W8 | Review pipeline interface | 85% |
| Giữa W10 | Freeze data pipeline | 100% |
| Sau W10 | Rehearsal DE | Final |

### Nếu dư thời gian

- checksum;
- manifest file;
- structured logging;
- config validation;
- retry download;
- parallel download có kiểm soát.

---

# 16. R2 — Data Quality Engineer

| Deadline | Việc | Mức hoàn thành |
|---|---|---|
| Cuối W3 | Học QA patterns | 15% |
| Cuối W4 | QA specification | 30% |
| Cuối W5 | QA module trên mock | 45% |
| Cuối W6 | Test real sample | 60% |
| Cuối W7 | QA full 4 snapshot | 85% |
| Giữa W10 | Final QA report | 100% |
| Sau W10 | Rehearsal QA | Final |

### Nếu dư thời gian

- data quality score;
- validation dashboard;
- cross-snapshot anomaly detection;
- automated regression tests.

---

# 17. R3 — LLM & Evaluation Engineer

| Deadline | Việc | Mức hoàn thành |
|---|---|---|
| Cuối W3 | Baseline + LLM concept | 15% |
| Cuối W4 | LLM contract + taxonomy | 30% |
| Cuối W5 | Mock LLM + cache | 45% |
| Cuối W6 | Small real sample | 55% |
| Cuối W7 | Sampling + gold-label workflow | 70% |
| Cuối W8 | Full LLM + baseline + evaluation | 90% |
| Giữa W10 | Freeze result + cost report | 100% |
| Sau W10 | Rehearsal LLM | Final |

### Nếu dư thời gian

- confidence/uncertainty analysis;
- per-language error analysis;
- per-area error analysis;
- cache fingerprint;
- batch processing optimization.

---

# 18. R4 — Data Analyst & Visualization

| Deadline | Việc | Mức hoàn thành |
|---|---|---|
| Cuối W3 | Học KPI/chart | 15% |
| Cuối W4 | Stakeholder questions + KPI draft | 30% |
| Cuối W5 | KPI prototype | 45% |
| Cuối W7 | KPI trên QA data | 60% |
| Cuối W8 | LLM KPI | 70% |
| Cuối W9 | KPI + figures complete | 90% |
| Giữa W10 | Freeze insight/figures | 100% |
| Sau W10 | Rehearsal analysis | Final |

### Nếu dư thời gian

- uncertainty/error bars;
- sensitivity analysis;
- richer spatial visualization;
- compare multiple snapshots more rigorously;
- automate figure captions/metadata.

---

# 19. R5 — Tech Lead / Integration

| Deadline | Việc | Mức hoàn thành |
|---|---|---|
| Cuối W3 | Git/repo/README skeleton | 20% |
| Cuối W4 | Issue board + contract review | 30% |
| Cuối W5 | Integration skeleton | 45% |
| Cuối W6 | Tests + branch integration | 60% |
| Cuối W7 | QA integration | 70% |
| Cuối W8 | `--skip-llm` integration | 80% |
| Cuối W9 | KPI/figure integration | 90% |
| Giữa W10 | One-command E2E | 100% |
| Sau W10 | Demo + viva | Final |

### Nếu dư thời gian

- CI;
- automated tests;
- pipeline logging;
- run manifest;
- environment check;
- held-out snapshot test.

---

# 20. Mức độ hoàn thành dùng chung

| Mức | Ý nghĩa |
|---|---|
| 0% | Chưa bắt đầu |
| 20% | Đã học/đọc requirement |
| 30% | Đã thiết kế interface |
| 45% | Prototype/mock chạy được |
| 60% | Chạy được với một phần dữ liệu thật |
| 70% | Module chính đã hoạt động |
| 80% | Chạy ổn định + review |
| 90% | Đã tích hợp |
| 100% | Freeze + tested |
| Final | Đã rehearsal và sẵn sàng vấn đáp |

---

# 21. Quy tắc quản lý công việc

Mỗi task trên GitHub Project/Issue nên có:

```text
Owner
Deadline
Input
Output
Dependency
Acceptance Criteria
Status
Reviewer
```

Ví dụ:

```text
Task: Download Cape Town snapshots

Owner: R1
Deadline: W5
Input: configs/cape-town.yaml
Output: data/raw/cape-town/<snapshot>/
Dependency: Data Contract
Reviewer: R5
Acceptance:
- 4 snapshots
- 3 files/snapshot
- cache
- key validation
```

---

# 22. Quy tắc không để người khác phải chờ

Nếu upstream chưa xong:

### R1 chưa có real data

R2 dùng:

```text
mock listings
mock calendar
```

R3 dùng:

```text
mock reviews
```

R4 dùng:

```text
mock KPI table
```

R5 dùng:

```text
mock module outputs
```

Khi interface chính thức ổn định:

```text
mock → real
```

Không viết lại toàn bộ module.

---

# 23. Weekly meeting

Mỗi tuần chỉ cần một buổi ngắn khoảng 20–30 phút.

Mỗi người trả lời 4 câu:

1. Đã hoàn thành gì?
2. Đang làm gì?
3. Đang bị block bởi gì?
4. Tuần tới phải giao output gì?

Không dùng meeting để cùng nhau code từng module.

---

# 24. Definition of Ready

Task chỉ được bắt đầu khi có:

- input;
- output;
- owner;
- acceptance criteria;
- dependency rõ ràng.

---

# 25. Definition of Done

Task chỉ được đánh dấu Done khi:

- code chạy;
- output đúng schema;
- có test/check;
- đã review;
- không phá module khác;
- tài liệu liên quan đã cập nhật.

---

# 26. Final checklist

## Pipeline

- [ ] One-command.
- [ ] City không hard-code.
- [ ] Snapshot không hard-code.
- [ ] Download cache.
- [ ] LLM cache.
- [ ] `--skip-llm`.
- [ ] Deterministic sampling.
- [ ] Clean-machine setup.

## Data

- [ ] 4 snapshots.
- [ ] 1.000 listings/snapshot.
- [ ] 5.000 reviews/snapshot.
- [ ] Calendar được filter đúng.
- [ ] Raw data không commit.
- [ ] Processed data < 50 MB nếu commit.

## QA

- [ ] Missing.
- [ ] Outlier.
- [ ] Duplicate.
- [ ] Cross-snapshot duplicate.
- [ ] Datatype.
- [ ] Category consistency.
- [ ] `qa_report.csv`.

## LLM

- [ ] Structured output.
- [ ] 1.000 sample.
- [ ] ≥100 gold labels.
- [ ] Baseline.
- [ ] Accuracy/F1.
- [ ] Error analysis.
- [ ] Hallucination example.
- [ ] Cost estimation.

## Analytics

- [ ] 5–8 KPI.
- [ ] Spatial.
- [ ] Temporal.
- [ ] City comparison.
- [ ] LLM KPI.
- [ ] 4 visualization angles.
- [ ] Automated figures.

## Deliverables

- [ ] `README.md`
- [ ] `AI_USAGE.md`
- [ ] `docs/data_contract.md`
- [ ] `docs/project_flow.md`
- [ ] `docs/data_notes.md`
- [ ] `reports/qa_report.csv`
- [ ] `reports/report.pdf`
- [ ] `figures/`
- [ ] final Git commit/tag
- [ ] viva rehearsal

---

# 27. Ưu tiên nếu nhóm bị trễ

Nếu tiến độ bị trễ, ưu tiên theo thứ tự:

```text
1. One-command pipeline
2. Data correctness
3. QA
4. LLM + evaluation
5. KPI
6. Required figures
7. Report
8. Extra features
```

**Không hy sinh data correctness hoặc reproducibility để làm thêm biểu đồ/feature.**

---

# 28. Ưu tiên nếu nhóm đang dư thời gian

Không tự động thêm nhiều chart.

Ưu tiên:

```text
1. Held-out snapshot test
2. Reproducibility test
3. Better QA
4. Better LLM error analysis
5. Sensitivity analysis
6. Automated tests
7. Better documentation
8. UI/visual polish
```

Đây là những nâng cấp có giá trị cao hơn việc tăng số lượng biểu đồ.
