
from pathlib import Path
from typing import Optional
import numpy as np
import pandas as pd
import logging
import re

logger = logging.getLogger(__name__)

CALENDAR_COLS = [
    "listing_id", "date", "available", "minimum_nights",
    "snapshot_date", "qa_valid",
]

REVIEW_COLS = ["listing_id", "id", "date", "comments", "qa_valid"]

# sau qa.py:
# listing: price, estimated_revenue_l365d, latitude, longitude (float); 
        # has_availability, host_is_superhost (bool);
        # first_review, last_review, last_scraped (datetime); 
        # các cột đếm (Int64); chuỗi rỗng -> None;
        # snapshot_date (datetime)
# calendar: date (datetime), available (bool), minimum_nights (int64), snapshot_date (datetime)
# review: date (datetime)
# mọi bảng: luôn có qa_valid (bool), qa_flags (str)

def load_table(config: dict, snapshot: str, name: str, columns=None) -> pd.DataFrame:
    """Đọc gold/<snapshot>/<name>.parquet"""
    path = Path(config["data_processed"]) / "gold" / snapshot / f"{name}.parquet"
    if not path.exists():
        raise FileNotFoundError(f"Thiếu {path}. Hãy chạy bước QA  trước.")
    return pd.read_parquet(path, columns=columns)

def filter_valid(df: pd.DataFrame, keep_missing_price: bool = False) -> pd.DataFrame:
    """Lọc theo cờ QA: giữ dòng qa_valid == True.
    keep_missing_price=True: giữ thêm dòng chỉ bị cờ MISSING_PRICE (để còn bù được giá thiếu)."""
    keep = df["qa_valid"].fillna(False).astype(bool)
    if keep_missing_price:
        keep |= df["qa_flags"].fillna("").astype(str).str.strip().eq("MISSING_PRICE")
    return df[keep]

def load_all(
    config: dict, table: str, columns=None, keep_missing_price: bool = False
) -> dict:
    """Trả về {snapshot: DataFrame đã lọc QA} cho tất cả snapshot trong config."""
    return {
        s: filter_valid(load_table(config, s, table, columns), keep_missing_price)
        for s in config["snapshots"]
    }


def _need(df: pd.DataFrame, cols: list, kpi: str) -> None:
    """Báo lỗi rõ ràng nếu thiếu cột (thay vì KeyError)."""
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise KeyError(f"{kpi}: thiếu cột {missing}")


def _has_text(s: pd.Series) -> pd.Series:
    """True nếu ô có nội dung thật: NaN, '', '  ', 'nan', 'None', 'null' đều tính là không có.
    (Dùng cho cột qa.py chưa làm sạch, ví dụ license.)"""
    t = s.fillna("").astype(str).str.strip().str.lower()
    return ~t.isin(["", "nan", "none", "null"])


def _safe_pct(new, old):
    return np.nan if (old is None or pd.isna(old) or old == 0) else (new - old) / old * 100


def impute_missing_prices(df_listings: pd.DataFrame, df_reviews: Optional[pd.DataFrame] = None) -> pd.DataFrame:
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

    # 1. first/last review từ bảng reviews
    if df_reviews is not None and not df_reviews.empty:
        rev_bounds = (df_reviews.groupby("listing_id")["date"].agg(rev_min="min", rev_max="max"))
        df = df.merge(rev_bounds, left_on="id", right_index=True, how="left") #right_index=True, không tạo cột phụ
        df["first_review"] = df["first_review"].fillna(df["rev_min"])
        df["last_review"] = df["last_review"].fillna(df["rev_max"])
        df = df.drop(columns=["rev_min", "rev_max"])

    # 2. Sắp xếp chuỗi thời gian tăng dần
    df = df.sort_values(by=["id", "snapshot_date"]).reset_index(drop=True)

    # 3. Kiểm tra is_active
    cond_in_review_range = (
        df["first_review"].notna()
        & df["last_review"].notna()
        & (df["snapshot_date"] >= df["first_review"])
        & (df["snapshot_date"] <= df["last_review"])
    )
    cond_available = df["has_availability"]
    n_l30d = df["number_of_reviews_l30d"].fillna(0)
    n_ltm = df["number_of_reviews_ltm"].fillna(0)
    cond_recent_traffic = (n_l30d > 0) | (n_ltm > 0)
    # phải đang mở & có bằng chứng hoạt động (nếu chỉ cần has_availability thì gần như listing nào cũng active)
    is_active = cond_available & (cond_in_review_range | cond_recent_traffic)

    # 4. Nội suy tuyến tính mốc ở giữa
    price_inside_interp = (df.set_index("snapshot_date")
                           .groupby("id")["price"]
                           .transform(lambda s: s.interpolate(method="time", limit_area="inside"))
                           .reset_index(drop=True))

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

    # 7. Bù estimated_revenue_l365d bị thiếu bằng price * estimated_occupancy_l365d
    if {"estimated_revenue_l365d", "estimated_occupancy_l365d"}.issubset(df.columns):
        occ = df["estimated_occupancy_l365d"].astype("float64")   # Int64 -> float64 để phép nhân giữ kiểu float
        df["estimated_revenue_l365d"] = df["estimated_revenue_l365d"].fillna(df["price"] * occ)

    return df


def load_listings_imputed(config: dict, reviews_by_snap: Optional[dict] = None) -> dict:
    """Đọc toàn bộ snapshot listing, nội suy giá thiếu rồi tách lại thành {snapshot: df}."""
    raw_listings = load_all(config, "listing", keep_missing_price=True)
    frames = []
    for snap, df in raw_listings.items():
        tmp = df.copy()
        tmp["_snap_key"] = snap
        frames.append(tmp)

    all_listings = pd.concat(frames, ignore_index=True)
    all_reviews = (pd.concat(reviews_by_snap.values(), ignore_index=True) if reviews_by_snap else None)
    imputed = impute_missing_prices(all_listings, all_reviews)
    # sau khi đã nội suy giá: listing đang hoạt động nhưng giá > Q3 + k*IQR -> không hoạt động
    k = _kpi_params(config, "active_listing").get("price_outlier_iqr_k", 3)
    imputed = flag_price_outliers(imputed, "_snap_key", k)

    return {
        snap: grp.drop(columns=["_snap_key"]).reset_index(drop=True)
        for snap, grp in imputed.groupby("_snap_key")
    }

### KPI 1 - Tốc độ tăng trưởng số listing
def _base_active(df: pd.DataFrame) -> pd.Series:
    """Hoạt động theo lịch/review: còn mở lịch & (còn ngày trống | có review 12 tháng gần đây)."""
    avail = df["availability_365"].fillna(0) > 0
    recent = df["number_of_reviews_ltm"].fillna(0) > 0
    return df["has_availability"] & (avail | recent)

def flag_price_outliers(df: pd.DataFrame, group_col: str, k: float = 1.5, min_priced: int = 8) -> pd.DataFrame:
    """Gắn cờ listing đang hoạt động nhưng giá(sau nội suy) > Q3 + k*IQR
    Ngưỡng tính riêng từng snapshot, chỉ trên listing đang hoạt động và có giá.
    Mặc định k=3 (Q3 + 3*IQR); đổi qua config kpi.active_listing.params.price_outlier_iqr_k.
    Nếu snapshot có ít hơn min_priced listing có giá thì không đủ cơ sở -> không gắn cờ.

    Thêm 3 cột:
      price_outlier           : True -> không hoạt động vì giá vượt ngưỡng
      price_outlier_threshold : ngưỡng của snapshot (Nan nếu không đủ dữ liệu)
      is_active               : định nghĩa hoạt động dùng chung cho mọi KPI (_base_active và không bị cờ giá)
    Listing hoạt động nhưng thiếu giá (nội suy -> NaN) không bị cờ: không đủ cơ sở để kết luận.
    """
    df = df.copy()
    base = _base_active(df).astype(bool)
    g = df["price"].where(base).groupby(df[group_col])
    q1 = g.transform(lambda s: s.quantile(0.25))
    q3 = g.transform(lambda s: s.quantile(0.75))
    thr = (q3 + k * (q3 - q1)).where(g.transform("count") >= min_priced)
    df["price_outlier_threshold"] = thr
    df["price_outlier"] = (base & (df["price"] > thr)).astype(bool)   # thr NaN -> so sánh False
    df["is_active"] = base & ~df["price_outlier"]
    return df


def _active_mask(df: pd.DataFrame) -> pd.Series:
    """Listing đang hoạt động = _base_active - price_outlier
    (cờ do load_listings_imputed gắn; chưa có thì chỉ dùng _base_active)."""
    base = _base_active(df)
    return base & ~df["price_outlier"] if "price_outlier" in df.columns else base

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
        scraped = df["last_scraped"].max()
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

### KPI 2 - Tổng nguồn thu thị trường theo ngày
def compute_kpi_2(calendars: dict, listings: dict, params: Optional[dict] = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Trả về (daily, monthly).
    Quy ước: 
    1. đêm đã đặt => available == False (calendar không phân biệt đã đặt và chủ chặn
    lịch => cận trên của doanh thu thật). 
    2. Loại dòng minimum_nights > max_minimum_nights (lịch chặn ảo, rule R_OUT_02)
    3. Các snapshot chồng lấn ngày (R_DUP_02): với mỗi (listing_id, date) giữ dòng của
    snapshot mới nhất.
    """
    params = params or {}
    max_min_nights = params.get("max_minimum_nights", 365)

    cal = pd.concat(calendars.values(), ignore_index=True)
    _need(cal, ["listing_id", "date", "available", "minimum_nights", "snapshot_date"], "kpi_2")
    cal = (cal.sort_values("snapshot_date").drop_duplicates(["listing_id", "date"], keep="last"))

    price = pd.concat([df[["id", "snapshot_date", "price"]].rename(columns={"id": "listing_id"}) for df in listings.values()], ignore_index=True)
    # snapshot_date của calendar, listings (sau impute_missing_prices) là datetime(sau qa) nên merge đc
    cal = cal.merge(price, on=["listing_id", "snapshot_date"], how="left")

    cal["is_unrealistic"] = cal["minimum_nights"].fillna(0) > max_min_nights
    cal["is_booked"] = ~cal["available"] & ~cal["is_unrealistic"]
    cal["revenue"] = np.where(cal["is_booked"], cal["price"], 0.0)
    cal["booked_no_price"] = cal["is_booked"] & cal["price"].isna()

    valid = cal[~cal["is_unrealistic"]]
    daily = (valid.groupby("date")
             .agg(n_listings=("listing_id", "size"),
                  n_booked=("is_booked", "sum"),
                  est_revenue=("revenue", "sum"),
                  n_booked_no_price=("booked_no_price", "sum"))
             .reset_index())
    daily["occupancy_rate"] = daily["n_booked"] / daily["n_listings"]
    # đêm đã đặt nhưng thiếu giá (n_booked_no_price > 0) -> giá trung bình sẽ bị kéo tụt xuống thấp hơn thực tế
    # -> trừ phần thiếu giá ra ở mẫu số
    booked_with_price = (daily["n_booked"] - daily["n_booked_no_price"]).replace(0, np.nan)
    daily["avg_price_booked"] = daily["est_revenue"] / booked_with_price

    monthly = (daily.assign(month=daily["date"].dt.to_period("M").astype(str))
               .groupby("month")
               .agg(n_days=("date", "nunique"),
                    est_revenue=("est_revenue", "sum"),
                    avg_occupancy=("occupancy_rate", "mean"))
               .reset_index())
    return daily, monthly

### KPI 3 - Mức tập trung chủ nhà đa sở hữu
def compute_kpi_3(listings: dict, params: Optional[dict] = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Trả về (summary theo snapshot, top_hosts theo snapshot).
    Host 'đa sở hữu' = calculated_host_listings_count >= multi_host_threshold.
    HHI = tổng bình phương thị phần doanh thu của host (thang 0-10.000).
    """
    params = params or {}
    thr = params.get("multi_host_threshold", 3)
    top_n = params.get("top_n_hosts", 10)
    need = ["id", "host_id", "calculated_host_listings_count", "estimated_revenue_l365d", "host_is_superhost", "license"]

    summaries, tops = [], []
    for snap in sorted(listings):
        df = listings[snap].copy()
        _need(df, need, "kpi_3")

        df["n_host_listings"] = df["calculated_host_listings_count"].fillna(1)
        df["is_multi"] = df["n_host_listings"] >= thr
        df["revenue"] = df["estimated_revenue_l365d"].fillna(0)
        df["has_license"] = _has_text(df["license"])       # license chưa được qa.py làm sạch
        total_rev = df["revenue"].sum()

        host = (df.groupby("host_id")
                .agg(host_name=("host_name", "first") if "host_name" in df.columns else ("host_id", "first"),
                     n_listings_city=("n_host_listings", "max"),
                     n_listings_in_data=("id", "nunique"),
                     revenue=("revenue", "sum"),
                     is_superhost=("host_is_superhost", "max"))
                .reset_index()
                .sort_values("revenue", ascending=False))
        host["revenue_share"] = host["revenue"] / total_rev if total_rev else np.nan

        summaries.append({
            "snapshot": snap,
            "n_listings": len(df),
            "n_hosts": len(host),
            "multi_host_threshold": thr,
            "share_listings_multi_host": df["is_multi"].mean(),
            "share_revenue_multi_host": df.loc[df["is_multi"], "revenue"].sum() / total_rev if total_rev else np.nan,
            # min_count=1: nếu mọi thị phần là NaN (total_rev == 0) thì trả NaN, không phải 0.0
            f"top{top_n}_host_revenue_share": host["revenue_share"].head(top_n).sum(min_count=1),
            "hhi_revenue": float((host["revenue_share"] ** 2).sum(min_count=1) * 10_000),
            "share_superhost_listings": df["host_is_superhost"].mean(),
            "share_with_license": df["has_license"].mean(),
        })
        tops.append(host.head(top_n).assign(snapshot=snap, rank=range(1, min(top_n, len(host)) + 1)))

    return pd.DataFrame(summaries), pd.concat(tops, ignore_index=True)

### KPI 4 - Tổng doanh thu ước tính theo khu vực
def _mode_or_nan(s: pd.Series):
    """Giá trị xuất hiện nhiều nhất (NaN nếu cả cột rỗng)."""
    m = s.dropna().mode()
    return m.iat[0] if not m.empty else np.nan


def _aggregate_region(df: pd.DataFrame, key: str, snap: str, scraped: pd.Timestamp) -> pd.DataFrame:
    """Gom một snapshot theo cột key (không còn nan)
    n_listings       : số listing duy nhất trong khu vực
    n_with_revenue   : số listing có doanh thu (revenue khác nan)
    revenue_total    : tổng doanh thu ước tính 365 ngày (nan nếu không listing nào có doanh thu)
    revenue_mean/median : TB / trung vị doanh thu trên các listing có doanh thu
    revenue_share    : thị phần trong tổng doanh thu cả thành phố
    listing_share    : thị phần số listing (so với revenue_share để thấy khu vực hiệu quả hơn mức trung bình)
    revenue_coverage : n_with_revenue / n_listings (độ tin cậy của revenue_total)
    revenue_rank     : hạng theo revenue_total (1 = cao nhất)
    """
    out = (df.groupby(key)
           .agg(n_listings=("id", "nunique"),
                n_with_revenue=("revenue", "count"),
                revenue_total=("revenue", lambda s: s.sum(min_count=1)),
                revenue_mean=("revenue", "mean"),
                revenue_median=("revenue", "median"),
                latitude=("latitude", "mean"),
                longitude=("longitude", "mean"))
           .reset_index()
           .rename(columns={key: "region"}))
    total = out["revenue_total"].sum(min_count=1)
    out["revenue_share"] = (out["revenue_total"] / total) if (pd.notna(total) and total) else np.nan
    out["listing_share"] = out["n_listings"] / out["n_listings"].sum()
    out["revenue_coverage"] = out["n_with_revenue"] / out["n_listings"]
    out["revenue_rank"] = out["revenue_total"].rank(ascending=False, method="min")
    out.insert(0, "snapshot", snap)
    out.insert(1, "last_scraped", scraped.date())
    return out


def _add_revenue_growth(tbl: pd.DataFrame, key: str) -> pd.DataFrame:
    """% thay đổi revenue_total so với snapshot liền trước có mặt của cùng khu vực."""
    tbl = tbl.sort_values([key, "snapshot"]).reset_index(drop=True)
    prev = tbl.groupby(key)["revenue_total"].shift(1)
    tbl["revenue_growth_pct"] = np.where(prev > 0, (tbl["revenue_total"] - prev) / prev * 100, np.nan)
    return tbl.sort_values(["snapshot", "revenue_rank", key]).reset_index(drop=True)


def compute_kpi_4(listings: dict, neighbourhoods: Optional[pd.DataFrame] = None, params: Optional[dict] = None) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Return (by_neighbourhood, by_area, points).
    - by_neighbourhood : theo neighbourhood_cleansed (cột chính theo city.yaml)
    - by_area          : theo analysis_area (A01-A08)
    - points           : toạ độ + doanh thu từng listing để vẽ bản đồ

    Lưu ý khi đọc kết quả:
    * estimated_revenue_l365d là doanh thu 365 ngày gần nhất tại mỗi snapshot -> không cộng dồn giữa các snapshot.
    * Listing thiếu doanh thu (kể cả sau khi bù price * occupancy) k bị tính là 0: bỏ qua khỏi tổng/TB và được phản ánh ở n_with_revenue / revenue_coverage.
    * neighbourhood_group_cleansed trong listing có thể rỗng -> tra thêm từ bảng `neighbourhoods`.
    """
    params = params or {}
    unknown = params.get("unknown_label", "Không xác định")
    need = ["id", "last_scraped", "estimated_revenue_l365d", "neighbourhood_cleansed", "analysis_area", "latitude", "longitude"]

    nb_group = {}
    if neighbourhoods is not None and {"neighbourhood", "neighbourhood_group"}.issubset(neighbourhoods.columns):
        nb_group = dict(zip(neighbourhoods["neighbourhood"], neighbourhoods["neighbourhood_group"]))

    nb_parts, area_parts, point_parts = [], [], []
    for snap in sorted(listings):
        df = listings[snap].copy()
        _need(df, need, "kpi_4")

        scraped = df["last_scraped"].max()
        if pd.isna(scraped):
            scraped = pd.Timestamp(snap)

        # qa.py đã ép số cho doanh thu/toạ độ;chuỗi rỗng ->None -> chỉ cần điền nhãn thiếu
        rev = df["estimated_revenue_l365d"]
        df["revenue"] = rev.where(rev >= 0)                      # doanh thu âm là vô lý -> NaN
        df["neighbourhood"] = df["neighbourhood_cleansed"].fillna(unknown)
        df["area"] = df["analysis_area"].fillna(unknown)
        grp = (df["neighbourhood_group_cleansed"] if "neighbourhood_group_cleansed" in df.columns
               else pd.Series(np.nan, index=df.index, dtype=object))
        df["group"] = grp.fillna(df["neighbourhood"].map(nb_group)).fillna(unknown)

        nb = _aggregate_region(df, "neighbourhood", snap, scraped)
        meta = (df.groupby("neighbourhood")
                .agg(neighbourhood_group=("group", _mode_or_nan), analysis_area=("area", _mode_or_nan))
                .reset_index().rename(columns={"neighbourhood": "region"}))
        nb = nb.merge(meta, on="region", how="left").rename(columns={"region": "neighbourhood"})
        nb_parts.append(nb)

        area = _aggregate_region(df, "area", snap, scraped).rename(columns={"region": "analysis_area"})
        area["n_neighbourhoods"] = area["analysis_area"].map(df.groupby("area")["neighbourhood"].nunique())
        area_parts.append(area)

        point_parts.append(
            df[["id", "latitude", "longitude", "revenue", "neighbourhood", "area"]]
            .rename(columns={"revenue": "estimated_revenue_l365d", "area": "analysis_area"})
            .assign(snapshot=snap))

    by_nb = _add_revenue_growth(pd.concat(nb_parts, ignore_index=True), "neighbourhood")
    by_area = _add_revenue_growth(pd.concat(area_parts, ignore_index=True), "analysis_area")
    points = pd.concat(point_parts, ignore_index=True)
    return by_nb, by_area, points

### KPI 5 - Tỷ lệ review tích cực theo khu vực
SUBSCORE_COLS = {
    "accuracy": "review_scores_accuracy",
    "cleanliness": "review_scores_cleanliness",
    "checkin": "review_scores_checkin",
    "communication": "review_scores_communication",
    "location": "review_scores_location",
    "value": "review_scores_value",
}

# Khía cạnh LLM: tên -> (cột trong llm_labels.csv, nhãn tích cực, nhãn tiêu cực)
LLM_ASPECTS = {
    "equipment": ("assets_state_equipment", "equipped", "inadequate"),
    "cleanliness": ("assets_state_cleanliness", "clean", "dirty"),
    "description": ("accuracy_description", "as_described", "not_as_described"),
    "responsiveness": ("communication_responsiveness", "helpful", "unresponsive"),
    "transport": ("location_transport", "convenient", "need vehicle"),
    "noise_safety": ("location_noise_safety", "quiet_&_safe", "loud"),
}


def _llm_labels_path(config: dict) -> Path:
    """Đường dẫn file nhãn LLM: config['llm_labels_path'], <data_processed>/llm_labels.csv."""
    p = config.get("llm_labels_path")
    return Path(p) if p else Path(config["data_processed"]) / "llm_labels.csv"


def load_llm_labels(config: dict) -> pd.DataFrame:
    """Đọc nhãn LLM; chỉ giữ review phân loại thành công và có sentiment hợp lệ."""
    path = _llm_labels_path(config)
    if not path.is_file():
        raise FileNotFoundError(f"Thiếu {path}. Hãy chạy bước LLM (run_pipeline.py) hoặc đặt llm_labels_path trong YAML.")
    df = pd.read_csv(path, encoding="utf-8-sig")
    keep = df["sentiment"].isin(["good", "bad", "neutral"])
    if "_classification_status" in df.columns:
        keep &= df["_classification_status"].eq("classified")
    if "qa_valid" in df.columns:
        keep &= df["qa_valid"].fillna(False).astype(bool)
    df = df[keep].drop_duplicates("id").copy()
    df["snapshot_date"] = pd.to_datetime(df["snapshot_date"]).dt.strftime("%Y-%m-%d")
    return df


def _geo_table(listings: dict, unknown: str) -> pd.DataFrame:
    """listing_id -> neighbourhood, area (lấy bản ghi của snapshot mới nhất có listing đó)."""
    parts = [df[["id", "neighbourhood_cleansed", "analysis_area"]] for _, df in sorted(listings.items())]
    geo = pd.concat(parts, ignore_index=True).drop_duplicates("id", keep="last")
    geo = geo.rename(columns={"id": "listing_id", "neighbourhood_cleansed": "neighbourhood", "analysis_area": "area"})
    geo["neighbourhood"] = geo["neighbourhood"].fillna(unknown)
    geo["area"] = geo["area"].fillna(unknown)
    geo["listing_id"] = geo["listing_id"].astype("int64")
    return geo


def _wilson(k, n, z: float = 1.96):
    """Khoảng tin cậy Wilson 95% cho tỷ lệ k/n ( n = 0 -> NaN)."""
    k = np.asarray(k, dtype=float)
    n = np.asarray(n, dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        p = k / n
        d = 1 + z ** 2 / n
        c = (p + z ** 2 / (2 * n)) / d
        h = z * np.sqrt(p * (1 - p) / n + z ** 2 / (4 * n ** 2)) / d
    return c - h, c + h


def _weighted_mean(df: pd.DataFrame, value_col: str, weight_col: str, by: str) -> pd.Series:
    """Trung bình có trọng số theo nhóm; bỏ dòng thiếu giá trị hoặc trọng số <= 0."""
    m = df[value_col].notna() & (df[weight_col] > 0)
    tmp = df.loc[m, [by, value_col, weight_col]].copy()
    tmp["_wx"] = tmp[value_col] * tmp[weight_col]
    g = tmp.groupby(by)
    return g["_wx"].sum() / g[weight_col].sum()


def _score_table(df: pd.DataFrame, key: str, threshold: float) -> pd.DataFrame:
    """Chỉ số dựa trên điểm số của listing (review_scores_*), trọng số = number_of_reviews."""
    d = df.copy()
    d["_w"] = d["number_of_reviews"].fillna(0).astype(float)
    d["_rated"] = d["review_scores_rating"].notna()
    d["_pos"] = d["review_scores_rating"] >= threshold          # NaN -> False
    out = (d.groupby(key)
           .agg(n_listings=("id", "nunique"),
                n_rated=("_rated", "sum"),
                n_score_positive=("_pos", "sum"),
                n_reviews_total=("_w", "sum"))
           .reset_index())
    out["score_positive_rate"] = out["n_score_positive"] / out["n_rated"].replace(0, np.nan)
    for name, col in {"rating": "review_scores_rating", **SUBSCORE_COLS}.items():
        out[f"{name}_wavg"] = out[key].map(_weighted_mean(d.assign(**{col: pd.to_numeric(d[col], errors="coerce")}), col, "_w", key))
    return out


def _llm_table(lab: pd.DataFrame, key: str, min_n: int) -> pd.DataFrame:
    """Tỷ lệ sentiment LLM theo khu vực + khoảng tin cậy Wilson."""
    s = lab["sentiment"]
    tmp = pd.DataFrame({key: lab[key], "good": s.eq("good"), "bad": s.eq("bad"), "neutral": s.eq("neutral")})
    out = (tmp.groupby(key)
           .agg(n_llm_reviews=("good", "size"), n_good=("good", "sum"), n_bad=("bad", "sum"), n_neutral=("neutral", "sum"))
           .reset_index())
    out["llm_positive_rate"] = out["n_good"] / out["n_llm_reviews"]
    out["llm_negative_rate"] = out["n_bad"] / out["n_llm_reviews"]
    out["llm_neutral_rate"] = out["n_neutral"] / out["n_llm_reviews"]
    out["llm_positive_ci_low"], out["llm_positive_ci_high"] = _wilson(out["n_good"], out["n_llm_reviews"])
    out["llm_low_sample"] = out["n_llm_reviews"] < min_n
    return out


def _aspect_table(lab: pd.DataFrame, snap: str) -> pd.DataFrame:
    """Long-format: mỗi (khu vực, khía cạnh) -> số review khen/chê."""
    rows = []
    groups = [("Toàn thành phố", lab)] + list(lab.groupby("area"))
    for area, g in groups:
        n = len(g)
        for aspect, (col, pos, neg) in LLM_ASPECTS.items():
            if col not in g.columns:
                continue
            n_pos, n_neg = int((g[col] == pos).sum()), int((g[col] == neg).sum())
            rows.append({
                "snapshot": snap, "analysis_area": area, "aspect": aspect,
                "n_llm_reviews": n, "n_positive": n_pos, "n_negative": n_neg,
                "n_mentioned": n_pos + n_neg,
                "negative_share": n_neg / (n_pos + n_neg) if (n_pos + n_neg) else np.nan,
                "negative_per_100": n_neg / n * 100 if n else np.nan,
                "positive_per_100": n_pos / n * 100 if n else np.nan,
            })
    return pd.DataFrame(rows)


def compute_kpi_5(listings: dict, llm: pd.DataFrame, params: Optional[dict] = None) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Return (by_neighbourhood, by_area, aspects).
    Hai nhóm chỉ số, đặt cạnh nhau (không trộn thành 1 điểm để còn đối chiếu):
      * Theo điểm số listing (mọi snapshot): rating_wavg (TB có trọng số number_of_reviews),
        score_positive_rate (tỷ lệ listing có rating >= positive_rating_threshold), điểm thành phần *_wavg.
      * Theo nội dung review (LLM): llm_positive_rate = số review 'good' / số review đã gán nhãn,
        kèm khoảng tin cậy Wilson; llm_low_sample = True nếu n_llm_reviews < min_llm_reviews.
    Lưu ý: nhãn LLM chỉ có cho mẫu review của nhóm (thường 1 snapshot) -> các snapshot còn lại
    n_llm_reviews = 0 và các cột llm_* là NaN. Review của listing bị QA loại cũng bị loại khỏi phần LLM.
    """
    params = params or {}
    thr = params.get("positive_rating_threshold", 4.5)
    min_n = params.get("min_llm_reviews", 10)
    unknown = params.get("unknown_label", "Không xác định")
    need = ["id", "neighbourhood_cleansed", "analysis_area", "number_of_reviews", "review_scores_rating"] \
        + list(SUBSCORE_COLS.values())

    geo = _geo_table(listings, unknown)
    lab_all = llm.merge(geo, on="listing_id", how="inner")
    if len(lab_all) < len(llm):
        logger.info("[KPI 5] Bỏ %d/%d review LLM vì listing không còn sau lọc QA", len(llm) - len(lab_all), len(llm))

    nb_parts, area_parts, asp_parts = [], [], []
    count_cols = ["n_llm_reviews", "n_good", "n_bad", "n_neutral"]
    for snap in sorted(listings):
        df = listings[snap].copy()
        _need(df, need, "kpi_5")
        df["neighbourhood"] = df["neighbourhood_cleansed"].fillna(unknown)
        df["area"] = df["analysis_area"].fillna(unknown)
        lab = lab_all[lab_all["snapshot_date"] == snap]

        for key, parts in (("neighbourhood", nb_parts), ("area", area_parts)):
            tbl = _score_table(df, key, thr).merge(_llm_table(lab, key, min_n), on=key, how="left")
            tbl[count_cols] = tbl[count_cols].fillna(0).astype(int)
            tbl["llm_low_sample"] = tbl["llm_low_sample"].astype("boolean").fillna(True).astype(bool)
            tbl.insert(0, "snapshot", snap)
            tbl["rating_threshold"] = thr
            parts.append(tbl)

        if len(lab):
            asp_parts.append(_aspect_table(lab, snap))

        # neighbourhood -> analysis_area (để lọc/tô màu theo vùng)
        meta = df.groupby("neighbourhood")["area"].agg(_mode_or_nan)
        nb_parts[-1]["analysis_area"] = nb_parts[-1]["neighbourhood"].map(meta)

    by_nb = pd.concat(nb_parts, ignore_index=True)
    by_area = pd.concat(area_parts, ignore_index=True).rename(columns={"area": "analysis_area"})
    aspects = pd.concat(asp_parts, ignore_index=True) if asp_parts else pd.DataFrame(
        columns=["snapshot", "analysis_area", "aspect", "n_llm_reviews", "n_positive", "n_negative", "n_mentioned", "negative_share", "negative_per_100", "positive_per_100"])
    return by_nb, by_area, aspects


### KPI 6 - Rủi ro xung đột dân cư và mất an ninh trật tự
# Mẫu từ khóa phàn nàn. Ghi đè được qua config kpi.kpi_6.params.complaint_patterns.
COMPLAINT_PATTERNS = {
    "noise": r"\b(noisy|noise|noises|loud|loudly|racket|blaring|thin walls?|barking|nightclub)\b",
    "party": r"\b(parties|partying|partied|drunk\w*|rowdy|rave (party|parties|music)|"
             r"party (next|upstairs|downstairs|noise|music|all night|until|going)|"
             r"(loud|big|wild|late|noisy) party|(throw|threw|throwing|had|having|hosting|host) (a |the )?party)\b",
    "theft": r"\b(burgl\w+|break[- ]?in|broke into|robbed|robbery|stolen|stole(?! (our|my|his|her|their) hearts?)|theft|thie(f|ves)|"
             r"mugg\w+|pickpocket\w*|hijack\w*)\b",
    "unsafe": r"\b(unsafe|not (very |really |that )?safe|dangerous|sketchy|crime|gunshots?|shooting|gangs?|"
              r"felt threatened)\b",
    "police": r"\b((called|call|calling|involved|report(ed)? to|reporting to) (the )?(police|cops)|"
              r"police (came|arrived|were called|raid\w*)|cops|saps)\b",
}
# Phủ định đứng trước từ khóa trong cùng mệnh đề (<= 40 ký tự, không vượt qua dấu câu / 'but', 'because'...):
# 'no noise', 'not too loud', 'low crime', 'away from the noise', "didn't hear any street noise or internal noise".
_NEGATION = re.compile(
    r"(\b(no|not|never|without|nothing|zero|low|hardly|barely|neither|nor|(away|far|free) (from|of))\b|n['’]t\b)"
    r"(?:(?!\b(?:but|however|although|though|because|except|when|while)\b)[^.!?;,]){0,40}$", re.I)
_HOUSE_RULE = re.compile(
    r"\bno (parties|party|events|gatherings)\b|quiet hours|\bhouse rules?\b|noise (policy|restriction)s?|"
    r"respect (the )?neighbou?rs", re.I)

PILLARS = ["complaint", "capacity", "turnover", "host", "service"]
DEFAULT_RISK_WEIGHTS = {"complaint": 0.35, "capacity": 0.20, "turnover": 0.15, "host": 0.20, "service": 0.10}
RESPONSE_TIME_RISK = {"within an hour": 0.0, "within a few hours": 0.33, "within a day": 0.67, "a few days or more": 1.0}


def _has_unnegated(text: str, pat: re.Pattern) -> bool:
    """True nếu có ít nhất một lần khớp không bị phủ định ngay phía trước."""
    for m in pat.finditer(text):
        if not _NEGATION.search(text[max(0, m.start() - 50):m.start()]):
            return True
    return False


def flag_complaints(comments: pd.Series, patterns: Optional[dict] = None) -> pd.DataFrame:
    """Cột bool c_<theme> cho từng review + c_any (có ít nhất một phàn nàn)."""
    pats = {k: re.compile(v, re.I) for k, v in (patterns or COMPLAINT_PATTERNS).items()}
    txt = comments.fillna("").astype(str)
    out = pd.DataFrame(index=comments.index)
    for theme, pat in pats.items():
        out[f"c_{theme}"] = txt.map(lambda t, p=pat: _has_unnegated(t, p)).astype(bool)
    out["c_any"] = out.any(axis=1)
    return out


def validate_noise_keywords(llm: pd.DataFrame, patterns: Optional[dict] = None) -> pd.DataFrame:
    """Đối chiếu từ khóa 'noise' với nhãn LLM location_noise_safety == 'loud' trên mẫu đã gán nhãn."""
    fl = flag_complaints(llm["comments"], patterns)
    truth = llm["location_noise_safety"].eq("loud")
    pred = fl["c_noise"]
    tp, fp, fn = int((pred & truth).sum()), int((pred & ~truth).sum()), int((~pred & truth).sum())
    return pd.DataFrame([{
        "check": "keyword noise vs LLM loud", "n_reviews": len(llm),
        "n_llm_loud": int(truth.sum()), "n_keyword_noise": int(pred.sum()),
        "true_pos": tp, "false_pos": fp, "false_neg": fn,
        "precision": tp / (tp + fp) if (tp + fp) else np.nan,
        "recall": tp / (tp + fn) if (tp + fn) else np.nan,
    }])


def _num(df: pd.DataFrame, col: str) -> pd.Series:
    if col not in df.columns:
        return pd.Series(np.nan, index=df.index)
    return pd.to_numeric(df[col], errors="coerce").astype(float)


def _flag01(df: pd.DataFrame, col: str) -> pd.Series:
    """Cột t/f hoặc bool -> 1.0/0.0; thiếu -> NaN."""
    if col not in df.columns:
        return pd.Series(np.nan, index=df.index)
    m = df[col].astype(str).str.strip().str.lower().map({"t": 1.0, "true": 1.0, "1": 1.0, "f": 0.0, "false": 0.0, "0": 0.0})
    return m.astype(float)


def _scale(s: pd.Series, q: float = 0.95) -> pd.Series:
    """Đưa biến số về 0-1: chia cho phân vị q (cắt ở 1) để ngoại lai không làm bẹp phần còn lại."""
    s = pd.to_numeric(s, errors="coerce").astype(float)
    hi = s.quantile(q)
    if not (hi > 0):
        hi = s.max()
    return (s / hi).clip(0, 1) if (hi > 0) else s * 0.0


def _mean_cols(cols: list, index) -> pd.Series:
    """TB các thành phần 0-1 (bỏ cột toàn NaN hoặc hằng số vì không phân biệt được listing)."""
    keep = [c for c in cols if c.notna().any() and c.nunique(dropna=True) > 1]
    if not keep:
        return pd.Series(np.nan, index=index)
    return pd.concat(keep, axis=1).mean(axis=1, skipna=True)


def _listing_pillars(df: pd.DataFrame, cbl: pd.DataFrame, params: dict, city: str) -> pd.DataFrame:
    """5 trụ cột rủi ro (0-1, cao = rủi ro cao) cho từng listing của 1 snapshot."""
    idx = df.index
    thr_multi = params.get("multi_host_threshold", 3)
    short_nights = params.get("short_stay_nights", 2)
    prior_m = params.get("complaint_prior_strength", 5)

    # 1. Phàn nàn trong review: n_phàn_nàn / (n_review + m). m "review ảo" không phàn nàn -> listing ít review
    #    không bị đẩy điểm lên bởi 1 review lẻ; listing chưa có review = 0 (chưa có bằng chứng).
    n_rev = df["id"].map(cbl["n_reviews"]).fillna(0)
    n_cmp = df["id"].map(cbl["n_complaint"]).fillna(0)
    complaint = _scale(n_cmp / (n_rev + prior_m))

    # 2. Quy mô nhóm khách -> nguy cơ tiệc tùng
    entire = (df["room_type"] == "Entire home/apt").astype(float)
    capacity = _mean_cols([_scale(_num(df, "accommodates")), 
                           _scale(_num(df, "bedrooms")), entire], idx)

    # 3. Quay vòng khách / thuê ngắn ngày
    short = (_num(df, "minimum_nights") <= short_nights).astype(float).where(_num(df, "minimum_nights").notna())
    turnover = _mean_cols([short, _scale(_num(df, "number_of_reviews_l30d")),
                           _scale(_num(df, "estimated_occupancy_l365d"))], idx)

    # 4. Chủ nhà vắng mặt, quy mô quản lý, xác minh danh tính, nội quy
    loc = df["host_location"].fillna("").astype(str) if "host_location" in df.columns else pd.Series("", index=idx)
    absent = (~loc.str.contains(city, case=False, regex=False)).astype(float).where(loc.str.strip() != "")
    multi = (_num(df, "calculated_host_listings_count") >= thr_multi).astype(float).where(
        _num(df, "calculated_host_listings_count").notna())
    no_license = (~_has_text(df["license"])).astype(float) if "license" in df.columns else pd.Series(np.nan, index=idx)
    desc = df["description"].fillna("").astype(str) if "description" in df.columns else pd.Series("", index=idx)
    no_rule = (~desc.map(lambda t: bool(_HOUSE_RULE.search(t)))).astype(float).where(desc.str.strip() != "")
    host = _mean_cols([absent, multi, 1 - _flag01(df, "host_identity_verified"),
                       1 - _flag01(df, "host_has_profile_pic"), _flag01(df, "instant_bookable"),
                       no_license, no_rule], idx)

    # 5. Chất lượng phản hồi / giao tiếp
    resp_rate = (1 - _num(df, "host_response_rate") / 100).clip(0, 1)
    resp_time = (df["host_response_time"].map(RESPONSE_TIME_RISK).astype(float)
                 if "host_response_time" in df.columns else pd.Series(np.nan, index=idx))
    service = _mean_cols([resp_rate, resp_time, _scale(5 - _num(df, "review_scores_communication")),
                          _scale(5 - _num(df, "review_scores_checkin"))], idx)

    return pd.DataFrame({"complaint": complaint, "capacity": capacity, "turnover": turnover, "host": host, "service": service})


def _aggregate_risk(lst: pd.DataFrame, key: str, themes: list) -> pd.DataFrame:
    agg = {"n_listings": ("id", "nunique"), "risk_mean": ("risk_score", "mean"),
           "risk_median": ("risk_score", "median"), "n_high_risk": ("is_high_risk", "sum"),
           "n_reviews_scanned": ("n_reviews", "sum"), "n_complaint_reviews": ("n_complaint", "sum"),
           "latitude": ("latitude", "mean"), "longitude": ("longitude", "mean")}
    agg.update({f"contrib_{p}": (f"contrib_{p}", "mean") for p in PILLARS})
    agg.update({f"n_{t}": (f"n_{t}", "sum") for t in themes})
    out = lst.groupby(key).agg(**agg).reset_index()
    base = out["n_reviews_scanned"].replace(0, np.nan)
    out["high_risk_share"] = out["n_high_risk"] / out["n_listings"]
    out["complaint_rate"] = out["n_complaint_reviews"] / base
    for t in themes:
        out[f"rate_{t}"] = out[f"n_{t}"] / base
    out["risk_rank"] = out["risk_mean"].rank(ascending=False, method="min")
    return out


def compute_kpi_6(listings: dict, reviews: dict, llm: Optional[pd.DataFrame] = None,
                  params: Optional[dict] = None, city: str = "") -> tuple:
    """Return (listing_risk, by_neighbourhood, by_area, complaints_by_year, keyword_validation).

    risk_score (0-1) = trung bình có trọng số của 5 trụ cột (DEFAULT_RISK_WEIGHTS, đổi qua params.weights):
      complaint 35% : tỷ lệ review có từ khóa ồn ào / tiệc tùng / trộm cắp / mất an ninh / công an (đã xử lý phủ định)
      capacity  20% : số khách, số phòng ngủ, nhà nguyên căn   | turnover 15% : thuê ngắn ngày, review 30 ngày, lấp đầy
      host      20% : chủ nhà vắng mặt, đa sở hữu, chưa xác minh, instant book, thiếu license, thiếu nội quy
      service   10% : phản hồi chậm, điểm giao tiếp / nhận phòng thấp
    Trụ cột thiếu dữ liệu ở 1 listing thì bỏ ra và chia lại trọng số. is_high_risk = top (1 - high_risk_quantile).
    Đây là chỉ số tương đối trong từng snapshot (so listing với nhau), không phải xác suất xảy ra sự cố.
    """
    params = params or {}
    weights = {**DEFAULT_RISK_WEIGHTS, **params.get("weights", {})}
    high_q = params.get("high_risk_quantile", 0.9)
    unknown = params.get("unknown_label", "Không xác định")
    patterns = params.get("complaint_patterns")
    need = ["id", "room_type", "neighbourhood_cleansed", "analysis_area", "latitude", "longitude"]
    w = pd.Series(weights).reindex(PILLARS)

    # Gắn cờ từ khóa một lần cho mỗi review duy nhất (review lặp lại ở nhiều snapshot)
    rev_all = (pd.concat(reviews.values(), ignore_index=True)[["id", "listing_id", "date", "comments"]]
               .drop_duplicates("id").reset_index(drop=True))
    flags = flag_complaints(rev_all["comments"], patterns)
    themes = [c[2:] for c in flags.columns if c != "c_any"]
    rev_all = pd.concat([rev_all, flags], axis=1)

    parts = []
    for snap in sorted(listings):
        df = listings[snap].reset_index(drop=True).copy()
        _need(df, need, "kpi_6")
        rv = rev_all[rev_all["id"].isin(reviews[snap]["id"])]
        cbl = rv.groupby("listing_id").agg(
            n_reviews=("id", "size"), n_complaint=("c_any", "sum"),
            **{f"n_{t}": (f"c_{t}", "sum") for t in themes})

        P = _listing_pillars(df, cbl, params, city)
        avail = P.notna().mul(w, axis=1).sum(axis=1)
        contrib = P.fillna(0).mul(w, axis=1).div(avail.replace(0, np.nan), axis=0)
        risk = contrib.sum(axis=1).where(avail > 0)

        out = pd.DataFrame({
            "snapshot": snap, "id": df["id"],
            "neighbourhood": df["neighbourhood_cleansed"].fillna(unknown),
            "analysis_area": df["analysis_area"].fillna(unknown),
            "latitude": df["latitude"], "longitude": df["longitude"],
        })
        for c in ["n_reviews", "n_complaint"] + [f"n_{t}" for t in themes]:
            out[c] = df["id"].map(cbl[c]).fillna(0).astype(int)
        for p in PILLARS:
            out[f"score_{p}"] = P[p]
            out[f"contrib_{p}"] = contrib[p]
        out["risk_score"] = risk
        out["is_high_risk"] = (risk >= risk.quantile(high_q)) & risk.notna()
        parts.append(out)

    lst = pd.concat(parts, ignore_index=True)
    by_nb = pd.concat([_aggregate_risk(g, "neighbourhood", themes).assign(snapshot=s)
                       for s, g in lst.groupby("snapshot")], ignore_index=True)
    by_area = pd.concat([_aggregate_risk(g, "analysis_area", themes).assign(snapshot=s)
                         for s, g in lst.groupby("snapshot")], ignore_index=True)
    for t in (by_nb, by_area):
        t.insert(0, "snapshot", t.pop("snapshot"))

    # Xu hướng phàn nàn theo năm (review duy nhất của các listing còn lại sau QA)
    ok = rev_all[rev_all["listing_id"].isin(lst["id"].unique()) & rev_all["date"].notna()].copy()
    ok["year"] = ok["date"].dt.year
    by_year = ok.groupby("year").agg(n_reviews=("id", "size"), **{f"n_{t}": (f"c_{t}", "sum") for t in themes},
                                     n_any=("c_any", "sum")).reset_index()
    for t in themes + ["any"]:
        by_year[f"rate_{t}"] = by_year[f"n_{t}"] / by_year["n_reviews"]

    validation = validate_noise_keywords(llm, patterns) if llm is not None and len(llm) else pd.DataFrame()
    return lst, by_nb, by_area, by_year, validation

def _load_neighbourhoods(config: dict) -> Optional[pd.DataFrame]:
    """Đọc gold/<snapshot>/neighbourhoods.parquet để tra neighbourhood_group."""
    for snap in config.get("snapshots", []):
        try:
            return load_table(config, snap, "neighbourhoods")
        except FileNotFoundError:
            continue
    logger.warning(
        "[KPI 4] Thiếu neighbourhoods.parquet. "
        "Tiếp tục tính với thông tin nhóm khu vực có sẵn trong bảng listing."
    )
    return None

def _kpi_params(config: dict, key: str) -> dict:
    """Lấy dict tham số của từng KPI từ config."""
    return config.get("kpi", {}).get(key, {}).get("params") or {}


def main(config: dict) -> dict[str, pd.DataFrame]:
    """Tính toàn bộ KPI hiện có và xuất csv vào config['data_processed']."""
    out_dir = Path(config["data_processed"])
    out_dir.mkdir(parents=True, exist_ok=True)

    logger.debug("[KPI] Đọc dữ liệu Gold và nội suy giá listing")
    reviews = load_all(config, "review", columns=REVIEW_COLS)
    listings = load_listings_imputed(config, reviews)
    calendars = load_all(config, "calendar", columns=CALENDAR_COLS)
    neighbourhoods = _load_neighbourhoods(config)
    llm = load_llm_labels(config)

    kpi_1 = compute_kpi_1(listings, _kpi_params(config, "kpi_1"))
    kpi_2_daily, kpi_2_monthly = compute_kpi_2(calendars, listings, _kpi_params(config, "kpi_2"))
    kpi_3_summary, kpi_3_top_hosts = compute_kpi_3(listings, _kpi_params(config, "kpi_3"))
    kpi_4_nb, kpi_4_area, kpi_4_points = compute_kpi_4(listings, neighbourhoods, _kpi_params(config, "kpi_4"))
    kpi_5_nb, kpi_5_area, kpi_5_aspects = compute_kpi_5(listings, llm, _kpi_params(config, "kpi_5"))
    kpi_6_listings, kpi_6_nb, kpi_6_area, kpi_6_year, kpi_6_check = compute_kpi_6(
        listings, reviews, llm, _kpi_params(config, "kpi_6"), config.get("city", ""))
    
    outputs = {
        "kpi_1.csv": kpi_1,
        "kpi_2_daily.csv": kpi_2_daily,
        "kpi_2_monthly.csv": kpi_2_monthly,
        "kpi_3_summary.csv": kpi_3_summary,
        "kpi_3_top_hosts.csv": kpi_3_top_hosts,
        "kpi_4_by_neighbourhood.csv": kpi_4_nb,
        "kpi_4_by_area.csv": kpi_4_area,
        "kpi_4_points.csv": kpi_4_points,
        "kpi_5_by_neighbourhood.csv": kpi_5_nb,
        "kpi_5_by_area.csv": kpi_5_area,
        "kpi_5_aspects.csv": kpi_5_aspects,
        "kpi_6_listings.csv": kpi_6_listings,
        "kpi_6_by_neighbourhood.csv": kpi_6_nb,
        "kpi_6_by_area.csv": kpi_6_area,
        "kpi_6_complaints_by_year.csv": kpi_6_year,
        "kpi_6_keyword_check.csv": kpi_6_check,
    }

    logger.debug("[KPI] Ghi các tệp CSV vào %s", out_dir)
    for filename, df in outputs.items():
        path = out_dir / filename
        df.to_csv(path, index=False, encoding="utf-8-sig")
        logger.debug("[KPI] Đã lưu %s · %d dòng", path, len(df))

    return outputs


if __name__ == "__main__":
    import yaml

    config_path = Path("configs/city.yaml")
    with config_path.open("r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    main(config)