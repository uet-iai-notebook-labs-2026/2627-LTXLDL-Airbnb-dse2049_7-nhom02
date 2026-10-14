# Data Contract — DSE2049 C07 G02

## 1. Thông tin dự án

| Trường | Giá trị |
|---|---|
| Môn học | UET.DSE2049 — Programming for Data Processing |
| Lớp | UET.DSE2049 7 |
| Nhóm | 02 |
| Thành phố chính | Cape Town |
| Quốc gia | South Africa |
| Tiền tệ | ZAR |
| Mã dữ liệu | `DSE2049-C07-G02-cape-town` |
| Nguồn dữ liệu | Inside Airbnb |
| Thành phố đối chứng | **Chưa được giao / chưa có trong file hướng dẫn** |

### Thành viên

- Đỗ Văn Thái — Nhóm trưởng
- Nguyễn Thị Ngọc Anh
- Đồng Xuân Vũ
- Nguyễn Thị Hải Yến
- Trần Thanh An

> Phân công kỹ thuật 5 role trong project có thể được nhóm chốt riêng. Data Contract này chỉ mô tả interface dữ liệu, không khóa cứng người sở hữu module.

---

## 2. Mục đích của Data Contract

Data Contract là thỏa thuận chung giữa các module trong pipeline về:

- dữ liệu đầu vào;
- tên và kiểu dữ liệu của các cột;
- khóa định danh;
- `snapshot_date`;
- quy tắc lọc dữ liệu;
- dữ liệu đầu ra tối thiểu;
- các invariant dùng để kiểm tra.

Mục tiêu là để Data Engineer, QA, LLM, Analyst và Integration có thể phát triển song song mà không tự ý đổi schema làm hỏng module của nhau.

**Nguyên tắc:** thay đổi schema phải được thông báo và review trước khi merge.

---

# 3. Phạm vi dữ liệu

Theo file hướng dẫn được cung cấp, mỗi snapshot cần tải từ Inside Airbnb:

1. `listings.csv.gz`
2. `calendar.csv.gz`
3. `reviews.csv.gz`

Nguồn mẫu:

```text
https://data.insideairbnb.com/south-africa/wc/cape-town/
```

Mỗi snapshot có URL dạng:

```text
<URL gốc><snapshot>/data/<tệp>
```

Ví dụ:

```text
https://data.insideairbnb.com/south-africa/wc/cape-town/2025-09-28/data/listings.csv.gz
```

**Không tự cào dữ liệu từ airbnb.com.**

---

# 4. Snapshot contract

Nhóm 02 được giao 4 snapshot:

| Snapshot | Ngày |
|---|---|
| Snapshot 1 | `2025-09-28` |
| Snapshot 2 | `2025-12-29` |
| Snapshot 3 | `2026-03-30` |
| Snapshot 4 | `2026-06-29` |

Mỗi bản ghi trong dữ liệu đã xử lý phải có hoặc có thể truy xuất rõ `snapshot_date`.

Khuyến nghị chuẩn hóa thành:

```text
YYYY-MM-DD
```

Ví dụ:

```text
2025-09-28
```

Không hard-code snapshot trong logic xử lý; snapshot phải lấy từ file cấu hình.

---

# 5. Listings contract

## 5.1. Khóa

Khóa logic của listing:

```text
listing_id
```

Trong file nguồn `listings.csv.gz`, cột tương ứng là `id`.

Trong dữ liệu đã xử lý, nên chuẩn hóa:

```text
id → listing_id
```

## 5.2. Quy tắc lọc

Theo hướng dẫn:

- giữ đúng các listing có `listing_id` nằm trong sheet `Listing`;
- giữ **1.000 listing mỗi snapshot**;
- cùng một tập **1.000 listing** được sử dụng ở cả bốn snapshot;
- thêm `analysis_area` theo sheet `Listing`.

## 5.3. Các trường tối thiểu cần giữ

| Cột | Kiểu logic | Ý nghĩa | Dùng cho |
|---|---|---|---|
| `listing_id` | integer/string ID | ID duy nhất của listing | join, QA, KPI |
| `price` | numeric | Giá listing | KPI giá |
| `latitude` | numeric | Vĩ độ | spatial analysis |
| `longitude` | numeric | Kinh độ | spatial analysis |
| `neighbourhood_cleansed` | string | Khu vực của listing nếu có trong nguồn | KPI/analysis |
| `room_type` | categorical | Loại hình phòng | QA/KPI |
| `number_of_reviews` | integer | Số review | QA/KPI |
| `analysis_area` | categorical | Vùng A01–A08 được gán từ sheet `Listing` | spatial analysis |
| `snapshot_date` | date | Mốc chụp | time analysis |

> Các cột ngoài danh sách này chỉ giữ khi thực sự được KPI/QA/LLM/visualization sử dụng.

---

# 6. Calendar contract

## 6.1. Khóa

Khóa logic:

```text
listing_id + date
```

Trong file nguồn, `listing_id` nối với `listings.id`.

## 6.2. Quy tắc lọc

- Chỉ giữ những dòng có `listing_id` thuộc 1.000 listing của nhóm.
- Mỗi snapshot kỳ vọng:

```text
1,000 listings × 365 days = 365,000 rows
```

## 6.3. Trường tối thiểu

| Cột | Kiểu | Ý nghĩa |
|---|---|---|
| `listing_id` | integer/string | Listing tương ứng |
| `date` | date | Ngày lịch |
| `available` | boolean/categorical | Có sẵn hay không |
| `price` | numeric | Giá theo ngày nếu dùng |
| `adjusted_price` | numeric | Giá điều chỉnh nếu dùng |
| `minimum_nights` | numeric | Số đêm tối thiểu nếu dùng |
| `maximum_nights` | numeric | Số đêm tối đa nếu dùng |
| `snapshot_date` | date | Mốc chụp |

Nếu một cột không được dùng trong QA/KPI/phân tích, có thể không đưa vào processed dataset.

---

# 7. Reviews contract

## 7.1. Khóa

Khóa chính:

```text
review_id
```

Khóa liên kết:

```text
listing_id
```

## 7.2. Quy tắc lọc

- Chỉ giữ các review có `review_id` nằm trong sheet `Review`.
- Giữ **5.000 review** mỗi snapshot.
- Đây là cùng tập **5.000 review** lặp lại ở bốn snapshot theo hướng dẫn.
- Trong 5.000 review:
  - **1.000 review** có `Mẫu LLM = x`;
  - **100 review** có `Nhãn tay = x`;
  - 100 review nhãn tay nằm trong mẫu LLM.

## 7.3. Trường tối thiểu

| Cột | Kiểu | Ý nghĩa |
|---|---|---|
| `review_id` | integer/string | ID review |
| `listing_id` | integer/string | Listing được review |
| `date` | date | Ngày review nếu có |
| `reviewer_name` | string | Tên reviewer nếu cần |
| `comments` | text | Nội dung review |
| `snapshot_date` | date | Mốc chụp |

LLM chủ yếu nhận:

```text
review_id
comments
```

và các metadata cần thiết cho phân tích, ví dụ:

```text
listing_id
analysis_area
snapshot_date
```

---

# 8. LLM output contract

LLM phải biến một mẫu review thành dữ liệu có cấu trúc.

Schema tối thiểu theo đề:

| Cột | Giá trị hợp lệ |
|---|---|
| `review_id` | ID review gốc |
| `sentiment` | `positive`, `mixed`, `negative` |
| `positive_aspects` | danh sách khía cạnh |
| `negative_aspects` | danh sách khía cạnh |
| `language` | mã/tên ngôn ngữ thống nhất |

Có thể thêm:

```text
is_spam
```

nếu nhóm quyết định sử dụng.

### Nguyên tắc

- Không tự tạo enum ngoài schema.
- Không suy diễn từ review rỗng.
- Không làm mất `review_id`.
- Kết quả LLM phải cache.
- Phải có cách xác định kết quả tương ứng với dataset/config hiện tại.

---

# 9. Gold-label contract

Có ít nhất 100 review được nhóm gán nhãn tay.

Mỗi dòng tối thiểu:

| Cột | Ý nghĩa |
|---|---|
| `review_id` | Review được gán |
| `gold_sentiment` | Nhãn chuẩn do người gán |
| `annotator` | Người gán nếu nhóm muốn lưu |
| `notes` | Ghi chú/bất đồng nếu cần |

Nếu dùng dịch máy để hỗ trợ đọc review không phải tiếng Anh, con người vẫn là người quyết định nhãn.

---

# 10. Baseline contract

Phương pháp đối chứng không dùng LLM phải tạo output có thể so sánh với LLM.

Ví dụ:

| Cột | Ý nghĩa |
|---|---|
| `review_id` | Review |
| `baseline_sentiment` | Nhãn từ regex/từ khóa/từ điển cảm xúc |

`evaluate.py` có thể join:

```text
gold_labels
      │
      ├── LLM prediction
      │
      └── baseline prediction
```

để tính Accuracy/F1 và phân tích lỗi.

---

# 11. Analysis area contract

Nhóm được cung cấp **8 vùng hình chữ nhật**, không phải ranh giới hành chính:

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

Vùng được xác định bởi:

```text
lon_min
lat_min
lon_max
lat_max
```

Cho Cape Town:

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

`analysis_area` được gán theo sheet `Listing` trong file hướng dẫn.

---

# 12. Validation invariants

Đây là các kiểm tra bắt buộc sau khi lọc dữ liệu.

## Listings

Mỗi snapshot:

```text
1,000 listings
875 Entire home/apt
125 Private room
```

## Listings không có review

Theo bốn snapshot lần lượt:

| Snapshot | `number_of_reviews = 0` |
|---|---:|
| `2025-09-28` | 50 |
| `2025-12-29` | 30 |
| `2026-03-30` | 25 |
| `2026-06-29` | 25 |

## Missing price

Ở snapshot cuối:

```text
2026-06-29
```

phải có đúng:

```text
20 listings thiếu price
```

## Analysis area

Mỗi vùng phải có:

```text
120–130 listings
```

Nếu sai các số lượng trên, phải kiểm tra lại:

- cặp `Lớp + Nhóm`;
- mã dữ liệu;
- cách đọc ID;
- cách lọc;
- kiểu dữ liệu của ID.

---

# 13. Quy ước processed data

Raw data:

```text
data/raw/<city>/<snapshot_date>/
```

**Không commit Git.**

Processed data:

```text
data/processed/
```

Có thể commit nếu:

- cần cho pipeline/chấm;
- kích thước nhỏ hơn 50 MB;
- không chứa dữ liệu raw không cần thiết.

Sample:

```text
data/samples/
```

dùng cho:

- phát triển;
- test;
- LLM sampling;
- reproducibility.

---

# 14. Quy tắc thay đổi contract

Mọi thay đổi ảnh hưởng đến:

- tên cột;
- datatype;
- key;
- snapshot;
- output schema;
- folder structure;

phải:

1. cập nhật `docs/data_contract.md`;
2. thông báo cho role bị ảnh hưởng;
3. kiểm tra module downstream;
4. chạy lại validation;
5. review trước khi merge.

Không tự ý đổi:

```text
listing_id
review_id
snapshot_date
analysis_area
```

sang tên khác ở giữa pipeline.

---

# 15. Open items cần nhóm chốt

Các mục sau **chưa được xác định trong file hướng dẫn** và không nên tự đoán:

- Thành phố đối chứng.
- Bộ KPI cuối cùng.
- Danh mục `positive_aspects` / `negative_aspects`.
- Tên/format chính xác của một số trường processed ngoài trường tối thiểu.
- Có dùng thêm GeoJSON riêng hay không; file hướng dẫn hiện tại chỉ nêu 3 file Inside Airbnb và 8 vùng hình chữ nhật trong sheet `Vùng`.

Các mục này cần được nhóm thống nhất trước khi freeze Data Contract.
