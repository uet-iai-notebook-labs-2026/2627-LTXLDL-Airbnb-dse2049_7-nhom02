import warnings
from pathlib import Path
from typing import Optional
import numpy as np
import pandas as pd
import logging

logger = logging.getLogger(__name__)

CALENDAR_COLS = [
    "listing_id", "date", "available", "minimum_nights",
    "snapshot_date", "qa_valid",
]

REVIEW_COLS = ["listing_id", "date", "qa_valid"]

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
    k = _kpi_params(config, "active_listing").get("price_outlier_iqr_k", 1.5)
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
    Mặc định k=1.5 (Q3 + 1.5*IQR); đổi qua config kpi.active_listing.params.price_outlier_iqr_k.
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

    kpi_1 = compute_kpi_1(listings, _kpi_params(config, "kpi_1"))
    kpi_2_daily, kpi_2_monthly = compute_kpi_2(calendars, listings, _kpi_params(config, "kpi_2"))
    kpi_3_summary, kpi_3_top_hosts = compute_kpi_3(listings, _kpi_params(config, "kpi_3"))
    kpi_4_nb, kpi_4_area, kpi_4_points = compute_kpi_4(listings, neighbourhoods, _kpi_params(config, "kpi_4"))

    outputs = {
        "kpi_1.csv": kpi_1,
        "kpi_2_daily.csv": kpi_2_daily,
        "kpi_2_monthly.csv": kpi_2_monthly,
        "kpi_3_summary.csv": kpi_3_summary,
        "kpi_3_top_hosts.csv": kpi_3_top_hosts,
        "kpi_4_by_neighbourhood.csv": kpi_4_nb,
        "kpi_4_by_area.csv": kpi_4_area,
        "kpi_4_points.csv": kpi_4_points,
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