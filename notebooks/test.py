# %% [markdown]
# # BỘ KIỂM TRA ĐIỀU KIỆN LỌC DỮ LIỆU & RÀNG BUỘC BẤT BIẾN (INVARIANTS)
# **Học phần:** Lập trình xử lý dữ liệu (UET.DSE2049) - Nhóm 02 - Cape Town
# **Nội dung kiểm tra:**
# 1. Kích thước dữ liệu từng mốc: Listings (1.000), Calendar (365.000), Reviews (5.000), LLM (1.000), Nhãn tay (100).
# 2. Ràng buộc bất biến: 875 Entire home/apt và 125 Private room.
# 3. Số listing 0 review lần lượt: 50, 30, 25, 25 ở bốn mốc.
# 4. Mốc cuối (2026-06-29) có đúng 20 listing thiếu price.
# 5. Phân vùng phân tích: Mỗi vùng A01 - A08 có từ 120 - 130 listing.
# 6. Nhãn tay là tập con của mẫu LLM; cùng 1.000 ID listing và 5.000 ID review lặp lại qua cả 4 mốc.

# %%
import pandas as pd
from pathlib import Path

# Tự động nhận diện thư mục gốc của dự án
project_root = Path.cwd() if (Path.cwd() / "data").exists() else Path.cwd().parent
snapshots = ["2025-09-28", "2025-12-29", "2026-03-30", "2026-06-29"]

# Từ điển kỳ vọng số listing có 0 review theo đề bài
EXPECTED_ZERO_REVIEWS = {
    "2025-09-28": 50,
    "2025-12-29": 30,
    "2026-03-30": 25,
    "2026-06-29": 25,
}

print("=" * 85)
print("  KIỂM TRA TỰ ĐỘNG CÁC ĐIỀU KIỆN ĐỀ BÀI (MỤC 3 & 4) THEO TỪNG SNAPSHOT")
print("=" * 85)

# Danh sách lưu trữ ID để kiểm tra tính nhất quán chéo (Cross-snapshot)
cross_listing_ids = []
cross_review_ids = []
all_snapshot_summaries = []

# %%
for s in snapshots:
    print(f"\n{'#' * 85}")
    print(f"  SNAPSHOT: {s}")
    print(f"{'#' * 85}")

    # Ưu tiên kiểm tra tầng gold nếu có, fallback về silver
    gold_dir = project_root / f"data/processed/gold/{s}"
    silver_dir = project_root / f"data/processed/silver/{s}"
    target_dir = gold_dir if (gold_dir / "listing.parquet").exists() else silver_dir
    print(f"[Nguồn dữ liệu kiểm tra]: {target_dir.relative_to(project_root)}")

    # 1. Đọc dữ liệu
    p_listing = target_dir / "listing.parquet"
    p_calendar = target_dir / "calendar.parquet"
    p_review = target_dir / "review.parquet"
    p_llm = target_dir / "llm_label.csv"
    p_handle = target_dir / "handle_label.csv"

    df_listing = pd.read_parquet(p_listing)
    df_calendar = pd.read_parquet(p_calendar)
    df_review = pd.read_parquet(p_review)
    df_llm = pd.read_csv(p_llm)
    df_handle = pd.read_csv(p_handle)

    # Thu thập ID phục vụ kiểm tra chéo
    cross_listing_ids.append(set(df_listing["id"]))
    cross_review_ids.append(set(df_review["id"]))

    # Danh sách các tiêu chí kiểm tra cho snapshot này
    checks = []

    # --- TIÊU CHÍ 1: KÍCH THƯỚC CÁC BẢNG (MỤC 3) ---
    checks.append({
        "Tiêu chí kiểm tra": "Số lượng Listings",
        "Kỳ vọng": 1000,
        "Thực tế": len(df_listing),
        "Kết quả": "PASS" if len(df_listing) == 1000 else "FAIL"
    })
    checks.append({
        "Tiêu chí kiểm tra": "Số lượng Calendar (365 ngày x 1.000)",
        "Kỳ vọng": 365000,
        "Thực tế": len(df_calendar),
        "Kết quả": "PASS" if len(df_calendar) == 365000 else "FAIL"
    })
    checks.append({
        "Tiêu chí kiểm tra": "Số lượng Reviews",
        "Kỳ vọng": 5000,
        "Thực tế": len(df_review),
        "Kết quả": "PASS" if len(df_review) == 5000 else "FAIL"
    })
    checks.append({
        "Tiêu chí kiểm tra": "Số lượng Mẫu LLM",
        "Kỳ vọng": 1000,
        "Thực tế": len(df_llm),
        "Kết quả": "PASS" if len(df_llm) == 1000 else "FAIL"
    })
    checks.append({
        "Tiêu chí kiểm tra": "Số lượng Mẫu Nhãn tay",
        "Kỳ vọng": 100,
        "Thực tế": len(df_handle),
        "Kết quả": "PASS" if len(df_handle) == 100 else "FAIL"
    })

    # --- TIÊU CHÍ 2: CƠ CẤU LOẠI PHÒNG (MỤC 4) ---
    n_entire = (df_listing["room_type"] == "Entire home/apt").sum()
    n_private = (df_listing["room_type"] == "Private room").sum()
    checks.append({
        "Tiêu chí kiểm tra": "Cơ cấu phòng: Entire home/apt",
        "Kỳ vọng": 875,
        "Thực tế": n_entire,
        "Kết quả": "PASS" if n_entire == 875 else "FAIL"
    })
    checks.append({
        "Tiêu chí kiểm tra": "Cơ cấu phòng: Private room",
        "Kỳ vọng": 125,
        "Thực tế": n_private,
        "Kết quả": "PASS" if n_private == 125 else "FAIL"
    })

    # --- TIÊU CHÍ 3: SỐ LISTING CÓ 0 REVIEW (MỤC 4) ---
    n_zero_rev = (df_listing["number_of_reviews"] == 0).sum()
    exp_zero = EXPECTED_ZERO_REVIEWS[s]
    checks.append({
        "Tiêu chí kiểm tra": "Số listing có number_of_reviews = 0",
        "Kỳ vọng": exp_zero,
        "Thực tế": n_zero_rev,
        "Kết quả": "PASS" if n_zero_rev == exp_zero else "FAIL"
    })

    # --- TIÊU CHÍ 4: THIẾU GIÁ (MỤC 4) ---
    n_missing_price = df_listing["price"].isna().sum()
    if s == "2026-06-29":
        # Mốc cuối yêu cầu đúng 20 listing thiếu price
        checks.append({
            "Tiêu chí kiểm tra": "Thiếu giá mốc cuối (Missing price)",
            "Kỳ vọng": 20,
            "Thực tế": n_missing_price,
            "Kết quả": "PASS" if n_missing_price == 20 else "FAIL"
        })
    else:
        # Các mốc khác in ra ghi nhận thực tế
        checks.append({
            "Tiêu chí kiểm tra": "Số listing thiếu price",
            "Kỳ vọng": "Ghi nhận",
            "Thực tế": n_missing_price,
            "Kết quả": "INFO"
        })

    # --- TIÊU CHÍ 5: PHÂN VÙNG A01 - A08 (MỤC 4) ---
    area_counts = df_listing["analysis_area"].value_counts().sort_index()
    area_in_range = all(120 <= count <= 130 for count in area_counts)
    has_8_areas = len(area_counts) == 8 and list(area_counts.index) == [f"A0{i}" for i in range(1, 9)]
    checks.append({
        "Tiêu chí kiểm tra": "Đủ 8 vùng (A01 - A08) và mỗi vùng 120-130 listing",
        "Kỳ vọng": "Đủ 8 vùng [120-130]",
        "Thực tế": f"Đủ {len(area_counts)} vùng [Min: {area_counts.min()}, Max: {area_counts.max()}]",
        "Kết quả": "PASS" if (area_in_range and has_8_areas) else "FAIL"
    })

    # --- TIÊU CHÍ 6: TẬP CON NHÃN TAY NẰM TRONG MẪU LLM (MỤC 3) ---
    is_handle_subset = set(df_handle["id"]).issubset(set(df_llm["id"]))
    checks.append({
        "Tiêu chí kiểm tra": "100 Nhãn tay nằm trong 1.000 Mẫu LLM",
        "Kỳ vọng": True,
        "Thực tế": is_handle_subset,
        "Kết quả": "PASS" if is_handle_subset else "FAIL"
    })

    # In bảng kết quả chi tiết
    df_checks = pd.DataFrame(checks)
    print("\n" + df_checks.to_string(index=False))

    # In chi tiết phân bố từng vùng A01 - A08
    print(f"\n[Chi tiết phân bố 8 vùng {s}]:")
    print("  " + " | ".join([f"{k}: {v}" for k, v in area_counts.items()]))

    # Đếm số lượng PASS
    n_pass = (df_checks["Kết quả"] == "PASS").sum()
    n_fail = (df_checks["Kết quả"] == "FAIL").sum()
    all_snapshot_summaries.append({"snapshot": s, "pass": n_pass, "fail": n_fail})

# %% [markdown]
# ## KIỂM TRA TÍNH NHẤT QUÁN CHÉO GIỮA 4 SNAPSHOT (CROSS-SNAPSHOT VALIDATION)
# Đề bài yêu cầu:
# - Cùng 1.000 listing_id ở cả 4 mốc.
# - Cùng 5.000 review_id lặp lại ở cả 4 mốc.

# %%
print("\n" + "=" * 85)
print("  KIỂM TRA TÍNH NHẤT QUÁN CHÉO GIỮA CẢ 4 SNAPSHOT (CROSS-SNAPSHOT)")
print("=" * 85)

same_listings = all(ids == cross_listing_ids[0] for ids in cross_listing_ids)
same_reviews = all(ids == cross_review_ids[0] for ids in cross_review_ids)

cross_checks = [
    {
        "Tiêu chí kiểm tra": "Cùng 1.000 listing_id lặp lại ở cả 4 snapshot",
        "Kỳ vọng": True,
        "Thực tế": same_listings,
        "Kết quả": "PASS" if same_listings else "FAIL"
    },
    {
        "Tiêu chí kiểm tra": "Cùng 5.000 review_id lặp lại ở cả 4 snapshot",
        "Kỳ vọng": True,
        "Thực tế": same_reviews,
        "Kết quả": "PASS" if same_reviews else "FAIL"
    }
]

df_cross = pd.DataFrame(cross_checks)
print("\n" + df_cross.to_string(index=False))

# %% [markdown]
# ## TỔNG KẾT BÀI KIỂM THỬ

# %%
print("\n" + "=" * 85)
print("  TỔNG KẾT BÀI KIỂM THỬ TOÀN DỰ ÁN")
print("=" * 85)
for item in all_snapshot_summaries:
    status = "HOÀN HẢO (100% PASS)" if item["fail"] == 0 else f"CẦN KIỂM TRA ({item['fail']} FAIL)"
    print(f" - Snapshot {item['snapshot']}: {item['pass']} tiêu chí đạt | {status}")

total_fails = sum(i["fail"] for i in all_snapshot_summaries) + (0 if (same_listings and same_reviews) else 1)
if total_fails == 0:
    print("\n[CHÚC MỪNG]: Dữ liệu của nhóm bạn hoàn toàn chính xác và tuân thủ 100% yêu cầu đề bài!")
else:
    print(f"\n[CẢNH BÁO]: Có {total_fails} tiêu chí chưa khớp với yêu cầu đề bài.")
 