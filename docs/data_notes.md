# Data Notes — DSE2049 C07 G02

## 1. Dataset identity

| Thuộc tính | Giá trị |
|---|---|
| Class | `UET.DSE2049 7` |
| Group | `02` |
| City | Cape Town |
| Country | South Africa |
| Currency | ZAR |
| Data code | `DSE2049-C07-G02-cape-town` |
| Source | Inside Airbnb |
| Base URL | `https://data.insideairbnb.com/south-africa/wc/cape-town/` |

---

# 2. Snapshot dates

Nhóm được giao:

```text
2025-09-28
2025-12-29
2026-03-30
2026-06-29
```

URL file theo hướng dẫn:

```text
<base_url><snapshot>/data/<filename>
```

Ví dụ:

```text
https://data.insideairbnb.com/south-africa/wc/cape-town/2025-09-28/data/listings.csv.gz
```

Các file cần tải ở mỗi snapshot:

```text
listings.csv.gz
calendar.csv.gz
reviews.csv.gz
```

---

# 3. Quy tắc lọc dữ liệu của nhóm

## 3.1 Listings

Sheet `Listing` của file hướng dẫn chứa danh sách ID dành cho từng lớp + nhóm.

Nhóm 02 của lớp 7 có:

```text
1,000 listing_id
```

Phải dùng **cùng 1.000 ID ở cả bốn snapshot**.

Sau khi lọc:

```text
1,000 rows/snapshot
```

Gắn:

```text
analysis_area
```

theo sheet `Listing`.

---

# 4. Calendar

Lọc bằng:

```text
calendar.listing_id ∈ group_listing_ids
```

Mục tiêu:

```text
1,000 listings × 365 ngày
= 365,000 rows/snapshot
```

Khóa logic:

```text
listing_id + date
```

---

# 5. Reviews

Sheet `Review` cung cấp 5.000 `review_id` cho nhóm.

Phải giữ cùng tập 5.000 review qua bốn snapshot.

Mục tiêu:

```text
5,000 rows/snapshot
```

Trong 5.000 review:

```text
1,000 → Mẫu LLM = x
100   → Nhãn tay = x
```

100 review nhãn tay nằm trong mẫu LLM.

---

# 6. Các kiểm tra dữ liệu bắt buộc

Sau khi lọc mỗi snapshot, kiểm tra:

### Listings

```text
Total = 1,000
Entire home/apt = 875
Private room = 125
```

### Listings có zero reviews

Theo thứ tự snapshot:

```text
2025-09-28 → 50
2025-12-29 → 30
2026-03-30 → 25
2026-06-29 → 25
```

### Missing price

Snapshot cuối:

```text
2026-06-29
```

phải có:

```text
20 listings thiếu price
```

### Analysis area

Mỗi vùng:

```text
120–130 listings
```

Nếu các con số trên sai, cần kiểm tra lại:

- class;
- group;
- data code;
- ID type;
- cách filter;
- duplicate;
- đọc nhầm sheet.

---

# 7. Data dictionary — các trường chính

## Listings

| Field | Ý nghĩa | Đơn vị / kiểu | Ghi chú |
|---|---|---|---|
| `id` / `listing_id` | ID listing | ID | Chuẩn hóa thành `listing_id` trong processed |
| `price` | Giá | ZAR | Cần xử lý missing/type |
| `latitude` | Vĩ độ | degrees | Spatial analysis |
| `longitude` | Kinh độ | degrees | Spatial analysis |
| `room_type` | Loại phòng | categorical | Validation 875/125 theo đề |
| `number_of_reviews` | Số review | count | Validation theo snapshot |
| `neighbourhood_cleansed` | Khu vực | categorical | Dùng nếu có trong nguồn và được chọn cho KPI |
| `analysis_area` | Vùng A01–A08 | categorical | Gán theo danh sách nhóm |
| `snapshot_date` | Mốc chụp | date | Bắt buộc trong processed |

---

## Calendar

| Field | Ý nghĩa | Kiểu |
|---|---|---|
| `listing_id` | Listing | ID |
| `date` | Ngày | date |
| `available` | Có sẵn | boolean/categorical |
| `price` | Giá ngày | numeric |
| `adjusted_price` | Giá điều chỉnh | numeric |
| `minimum_nights` | Số đêm tối thiểu | numeric |
| `maximum_nights` | Số đêm tối đa | numeric |
| `snapshot_date` | Mốc chụp | date |

Không nhất thiết phải giữ mọi trường trong processed; chỉ giữ trường phục vụ QA/KPI/phân tích.

---

## Reviews

| Field | Ý nghĩa | Kiểu |
|---|---|---|
| `review_id` | ID review | ID |
| `listing_id` | Listing được review | ID |
| `date` | Ngày review | date |
| `reviewer_name` | Người review | string |
| `comments` | Nội dung review | text |
| `snapshot_date` | Mốc chụp | date |

LLM tối thiểu cần:

```text
review_id
comments
```

và có thể join metadata:

```text
listing_id
analysis_area
snapshot_date
```

---

# 8. Analysis areas

Các vùng là **hình chữ nhật phục vụ phân tích**, không phải ranh giới hành chính.

Cape Town có 8 vùng:

```text
A01
A02
A03
A04
A05
A06
A07
A08
```

Bảng tọa độ được lấy từ sheet `Vùng`.

| Area | lon_min | lat_min | lon_max | lat_max |
|---|---:|---:|---:|---:|
| A01 | 18.311160 | -34.262960 | 18.429455 | -33.960346 |
| A02 | 18.311160 | -33.960346 | 18.429455 | -33.926215 |
| A03 | 18.429455 | -34.262960 | 18.468958 | -33.926215 |
| A04 | 18.468958 | -34.262960 | 18.948240 | -33.926215 |
| A05 | 18.311160 | -33.926215 | 18.407836 | -33.645760 |
| A06 | 18.407836 | -33.926215 | 18.421794 | -33.645760 |
| A07 | 18.421794 | -33.926215 | 18.491525 | -33.645760 |
| A08 | 18.491525 | -33.926215 | 18.948240 | -33.645760 |

---

# 9. Raw vs processed

## Raw

```text
data/raw/cape-town/<snapshot>/
```

Chứa dữ liệu tải trực tiếp từ Inside Airbnb.

Đặc điểm:

- nặng;
- có thể tái tạo;
- không commit Git;
- nằm trong `.gitignore`.

## Processed

```text
data/processed/
```

Chứa dữ liệu sau:

```text
filter
→ standardize
→ QA
→ LLM/KPI outputs
```

Chỉ commit khi cần cho reproducibility/chấm và nhỏ hơn 50 MB theo yêu cầu.

---

# 10. Sample data

```text
data/samples/
```

Dùng để:

- phát triển module;
- test;
- debug;
- prototype LLM;
- test pipeline trước khi chạy full data.

Sample phải có cách tái tạo rõ ràng.

Nếu sampling:

- cố định seed;
- lưu danh sách `review_id`;
- ghi cách chọn mẫu.

---

# 11. LLM sample

Nhóm được chỉ định:

```text
1,000 reviews
```

có:

```text
Mẫu LLM = x
```

Đây là tập mẫu chính để LLM xử lý.

Trong đó:

```text
100 reviews
```

có:

```text
Nhãn tay = x
```

để làm gold standard.

---

# 12. Tiền tệ

Thành phố chính dùng:

```text
ZAR
```

Khi so sánh với thành phố đối chứng, phải xử lý khác biệt tiền tệ hoặc dùng KPI không phụ thuộc đơn vị.

**Thành phố đối chứng hiện chưa có trong file hướng dẫn nhóm được cung cấp.**

Do đó không nên hard-code tên thành phố đối chứng vào data contract ở thời điểm này.

---

# 13. Nguồn và bản quyền

Nguồn dữ liệu:

```text
Inside Airbnb
```

Theo file hướng dẫn:

- tải từ Inside Airbnb;
- dữ liệu được cung cấp theo giấy phép CC BY 4.0;
- phải ghi nguồn trong báo cáo;
- không tự cào dữ liệu từ airbnb.com.

---

# 14. Các vấn đề cần đặc biệt chú ý khi code

## ID

ID có thể xuất hiện dưới dạng số hoặc string tùy cách pandas đọc.

Không nên để:

```python
listing_id == 12345
```

ở một module và:

```python
listing_id == "12345"
```

ở module khác mà không chuẩn hóa.

Nên thống nhất một representation trong processed data.

---

## Price

`price` có thể:

- là numeric;
- chứa missing;
- cần xử lý khi đọc dữ liệu.

Không được âm hoặc bằng 0 nếu QA rule của nhóm xác định đó là giá bất hợp lệ.

Không được âm thầm biến missing thành 0.

---

## Snapshot

Không suy ra snapshot từ tên file nếu config đã cung cấp snapshot.

Nguồn sự thật:

```text
configs/cape-town.yaml
```

Processed data phải giữ:

```text
snapshot_date
```

để các KPI/time-series có thể tái tạo.

---

## Analysis area

`analysis_area` là vùng do bài tập quy định, không phải `neighbourhood_cleansed`.

Không được tự thay thế hai khái niệm này.

---

# 15. Expected folder structure

```text
.
├── configs/
│   └── cape-town.yaml
│
├── data/
│   ├── raw/
│   │   └── cape-town/
│   │       ├── 2025-09-28/
│   │       ├── 2025-12-29/
│   │       ├── 2026-03-30/
│   │       └── 2026-06-29/
│   │
│   ├── processed/
│   └── samples/
│
├── src/
│   ├── download.py
│   ├── qa.py
│   ├── kpi.py
│   ├── llm.py
│   ├── baseline.py
│   ├── evaluate.py
│   └── viz.py
│
├── figures/
├── reports/
├── notebooks/
│
├── run_pipeline.py
├── README.md
├── AI_USAGE.md
├── requirements.txt
└── .gitignore
```

---

# 16. Chưa được xác định — không tự đoán

Theo tài liệu nhóm được cung cấp, các mục sau cần nhóm/giảng viên xác nhận:

1. Thành phố đối chứng.
2. Snapshot held-out dùng khi chấm.
3. Bộ KPI cuối cùng.
4. Danh mục aspect cho LLM.
5. Có cần GeoJSON riêng ngoài 8 vùng hình chữ nhật hay không.
6. Schema processed cuối cùng ngoài các trường tối thiểu.

Các quyết định mới phải được cập nhật lại vào:

```text
docs/data_contract.md
```

để mọi role sử dụng cùng một nguồn sự thật.
