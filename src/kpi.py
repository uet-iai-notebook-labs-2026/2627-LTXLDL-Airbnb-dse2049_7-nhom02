from pathlib import Path
from typing import Optional
import numpy as np
import pandas as pd

CALENDAR_COLS = [
    "listing_id", "date", "available", "minimum_nights",
    "snapshot_date", "qa_valid",
]


def load_table(config: dict, snapshot: str, name: str, columns=None, keep_missing_price: bool = False,
) -> pd.DataFrame:
    """Đọc gold/<snapshot>/<name>.parquet và lọc QA."""
    path = Path(config["data_processed"]) / "gold" / snapshot / f"{name}.parquet"
    if not path.exists():
        raise FileNotFoundError(f"Thiếu {path}. Hãy chạy bước QA  trước.")
    df = pd.read_parquet(path, columns=columns)
    if "qa_valid" in df.columns:
        valid = df["qa_valid"].fillna(False).astype(bool)
        if keep_missing_price and "qa_flags" in df.columns:
            only_missing_price = df["qa_flags"].fillna("").astype(str).str.strip().eq("MISSING_PRICE")
            df = df[valid | only_missing_price]
        else:
            df = df[valid]
    return df


def load_all(
    config: dict, table: str, columns=None, keep_missing_price: bool = False
) -> dict:
    """Trả về {snapshot: DataFrame} cho tất cả snapshot trong config."""
    return {
        s: load_table(config, s, table, columns, keep_missing_price=keep_missing_price)
        for s in config["snapshots"]
    }


def _need(df: pd.DataFrame, cols: list, kpi: str) -> None:
    """Báo lỗi rõ ràng nếu thiếu cột (thay vì KeyError)."""
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise KeyError(f"{kpi}: thiếu cột {missing}")


def _as_bool(s: pd.Series) -> pd.Series:
    """Chuẩn hoá cột t/f hoặc True/False về bool (NaN -> False)."""
    if s.dtype == bool:
        return s
    return s.astype(str).str.lower().isin(["t", "true", "1"])


def _safe_pct(new, old):
    return np.nan if (old is None or pd.isna(old) or old == 0) else (new - old) / old * 100


def impute_missing_prices(
    df_listings: pd.DataFrame, df_reviews: Optional[pd.DataFrame] = None
) -> pd.DataFrame:
    """
    Fill giá thiếu qua chuỗi snapshot thời gian.
    Quy tắc:
    1. Không xóa listing mới gia nhập (chỉ xuất hiện ở 1 snapshot).
    2. Nội suy tuyến tính các mốc nằm giữa 2 snapshot có giá.
    3. Lấp rìa khi có bằng chứng căn nhà thực tế đang mở cửa:
       - snapshot_date nằm trong khoảng [first_review, last_review]
       - has_availability is True
       - number_of_reviews_l30d > 0 hoặc number_of_reviews_ltm > 0
    
    tham số:
    df_listings : pd.DataFrame
        Bảng listings chứa dữ liệu nhiều snapshot (chứa 'id', 'snapshot_date', 'price',...).
    df_reviews : Optional[pd.DataFrame], optional
        Bảng reviews để đối soát first/last review nếu listings bị thiếu, mặc định None.
        
    return: pd.DataFrame
        DataFrame với cột 'price' đã được nội suy hợp lý.
    """
    df = df_listings.copy()

    # 1. Đảm bảo cột tồn tại và chuyển kiểu dữ liệu thời gian
    if "snapshot_date" not in df.columns and "last_scraped" in df.columns:
        df["snapshot_date"] = df["last_scraped"]
    if "last_review" not in df.columns:
        df["last_review"] = pd.NaT

    df["snapshot_date"] = pd.to_datetime(df["snapshot_date"], errors="coerce")
    df["first_review"] = pd.to_datetime(df["first_review"], errors="coerce")
    df["last_review"] = pd.to_datetime(df["last_review"], errors="coerce")
    df["price"] = pd.to_numeric(df["price"], errors="coerce")

    # first/last review từ bảng reviews
    if df_reviews is not None and not df_reviews.empty:
        df_rev = df_reviews.copy()
        df_rev["date"] = pd.to_datetime(df_rev["date"], errors="coerce")
        rev_bounds = (
            df_rev.groupby("listing_id")["date"]
            .agg(rev_min="min", rev_max="max")
            .reset_index()
        )
        df = df.merge(rev_bounds, left_on="id", right_on="listing_id", how="left")
        df["first_review"] = df["first_review"].fillna(df["rev_min"])
        df["last_review"] = df["last_review"].fillna(df["rev_max"])
        df = df.drop(columns=["rev_min", "rev_max", "listing_id"], errors="ignore")

    # 2. Sắp xếp chuỗi thời gian tăng dần
    df = df.sort_values(by=["id", "snapshot_date"]).reset_index(drop=True)

    # 3. Kiểm tra is_active
    cond_in_review_range = (
        df["first_review"].notna()
        & df["last_review"].notna()
        & (df["snapshot_date"] >= df["first_review"])
        & (df["snapshot_date"] <= df["last_review"])
    )
    cond_available = _as_bool(df["has_availability"])
    n_l30d = pd.to_numeric(df["number_of_reviews_l30d"], errors="coerce").fillna(0)
    n_ltm = pd.to_numeric(df["number_of_reviews_ltm"], errors="coerce").fillna(0)
    cond_recent_traffic = (n_l30d > 0) | (n_ltm > 0)
    is_active = cond_in_review_range | cond_available | cond_recent_traffic

    # 4. Nội suy tuyến tính mốc ở giữa
    price_inside_interp = df.groupby("id")["price"].transform(
        lambda s: s.interpolate(method="linear", limit_area="inside")
    )

    # 5. ffill, bfill nếu đủ đk
    price_ffill = df.groupby("id")["price"].transform(lambda s: s.ffill())
    price_bfill = df.groupby("id")["price"].transform(lambda s: s.bfill())

    is_trailing_edge = price_inside_interp.isna() & price_ffill.notna()
    is_leading_edge = price_inside_interp.isna() & price_ffill.isna() & price_bfill.notna()

    # 6. Hợp nhất giá trị hoàn chỉnh
    conditions = [
        price_inside_interp.notna(),
        is_trailing_edge & is_active,
        is_leading_edge & is_active,
    ]
    choices = [price_inside_interp, price_ffill, price_bfill]
    df["price"] = np.select(conditions, choices, default=np.nan)

    return df


def load_listings_imputed(
    config: dict, reviews_by_snap: Optional[dict] = None
) -> dict:
    """Đọc toàn bộ snapshot listing, nội suy giá thiếu rồi tách lại thành {snapshot: df}."""
    raw_listings = load_all(config, "listing", keep_missing_price=True)
    frames = []
    for snap, df in raw_listings.items():
        tmp = df.copy()
        tmp["_snap_key"] = snap
        frames.append(tmp)

    all_listings = pd.concat(frames, ignore_index=True)
    all_reviews = (
        pd.concat(reviews_by_snap.values(), ignore_index=True)
        if reviews_by_snap
        else None
    )
    imputed = impute_missing_prices(all_listings, all_reviews)

    return {
        snap: grp.drop(columns=["_snap_key"]).reset_index(drop=True)
        for snap, grp in imputed.groupby("_snap_key")
    }

### KPI 1 - Tốc độ tăng trưởng số listing
def _active_mask(df: pd.DataFrame) -> pd.Series:
    """Listing đang hoạt động: còn mở lịch & (còn ngày trống | có review 12 tháng gần đây)."""
    has_av = _as_bool(df["has_availability"])
    avail = df["availability_365"].fillna(0) > 0
    recent = df["number_of_reviews_ltm"].fillna(0) > 0
    return has_av & (avail | recent)


def compute_kpi_1(listings: dict, params: Optional[dict] = None) -> pd.DataFrame:
    """So sánh với snapshot liền trước.
    n_listings         : số id duy nhất
    n_active           : số listing đang hoạt động (xem _active_mask)
    n_new / n_dropped  : id xuất hiện mới / biến mất so với snapshot trước
    n_first_review_new : số listing có first_review rơi vào khoảng (trước, hiện tại]
    *_growth_pct       : % thay đổi so với snapshot trước
    *_growth_per_day   : thay đổi trung bình mỗi ngày giữa hai lần scrape
    """
    need = ["id", "last_scraped", "first_review", "has_availability",
            "availability_365", "number_of_reviews_ltm"]
    rows, prev = [], None
    for snap in sorted(listings):
        df = listings[snap]
        _need(df, need, "kpi_1")

        ids = set(df["id"].dropna())
        scraped = pd.to_datetime(df["last_scraped"], errors="coerce").max()
        if pd.isna(scraped):                      # dự phòng nếu cột ngày hỏng
            scraped = pd.Timestamp(snap)
        n_active = int(_active_mask(df).sum())

        row = {"snapshot": snap, "last_scraped": scraped.date(),
               "n_listings": len(ids), "n_active": n_active,
               "n_new": np.nan, "n_dropped": np.nan, "n_first_review_new": np.nan,
               "days_since_prev": np.nan,
               "listing_growth_pct": np.nan, "listing_growth_per_day": np.nan,
               "active_growth_pct": np.nan, "active_growth_per_day": np.nan}

        if prev is not None:
            days = (scraped - prev["scraped"]).days
            fr = df["first_review"]
            row.update({
                "n_new": len(ids - prev["ids"]),
                "n_dropped": len(prev["ids"] - ids),
                "n_first_review_new": int(((fr > prev["scraped"]) & (fr <= scraped)).sum()),
                "days_since_prev": days,
                "listing_growth_pct": _safe_pct(len(ids), len(prev["ids"])),
                "listing_growth_per_day": (len(ids) - len(prev["ids"])) / days if days > 0 else np.nan,
                "active_growth_pct": _safe_pct(n_active, prev["n_active"]),
                "active_growth_per_day": (n_active - prev["n_active"]) / days if days > 0 else np.nan,
            })
        rows.append(row)
        prev = {"ids": ids, "scraped": scraped, "n_active": n_active}
    return pd.DataFrame(rows)


if __name__ == "__main__":
    import yaml

    # Đổi lại đúng tên file yaml trong thư mục configs/ của nhóm bạn
    config_path = Path("configs/city.yaml")  
    with open(config_path, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    print("1. Đang đọc dữ liệu reviews và listings (có nội suy giá)...")
    reviews = load_all(config, "review")
    listings = load_listings_imputed(config, reviews)

    for snap, df in listings.items():
        n_na = df["price"].isna().sum()
        print(f"   - Snapshot {snap}: {len(df)} dòng | còn thiếu giá: {n_na}")

    print("\n2. Đang tính KPI 1...")
    kpi1 = compute_kpi_1(listings)
    print(kpi1.to_string(index=False))