import warnings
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

def _to_num(df: pd.DataFrame, col: str, kpi: str) -> pd.Series:
    """Ép về số; giá trị không ép được -> NaN nhưng CÓ CẢNH BÁO (tránh mất dữ liệu âm thầm)."""
    raw = df[col]
    out = pd.to_numeric(raw, errors="coerce")
    has_value = raw.notna() & raw.astype(str).str.strip().ne("")
    n_bad = int((out.isna() & has_value).sum())
    if n_bad:
        warnings.warn(f"{kpi}: {n_bad} giá trị của '{col}' không ép được sang số (đã thành NaN)")
    return out


def _has_text(s: pd.Series) -> pd.Series:
    """True nếu ô có nội dung thật: NaN, '', '  ', 'nan', 'None', 'null' đều tính là không có."""
    t = s.fillna("").astype(str).str.strip().str.lower()
    return ~t.isin(["", "nan", "none", "null"])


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
        )
        df = df.merge(rev_bounds, left_on="id", right_index=True, how="left") #right_index=True, không tạo cột phụ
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
        rev = pd.to_numeric(df["estimated_revenue_l365d"], errors="coerce")
        occ = pd.to_numeric(df["estimated_occupancy_l365d"], errors="coerce")
        df["estimated_revenue_l365d"] = rev.fillna(df["price"] * occ)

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

    price = pd.concat(
        [df[["id", "snapshot_date", "price"]].rename(columns={"id": "listing_id"})
         for df in listings.values()], ignore_index=True)
    # qua impute_missing_prices, cột snapshot_date bị ép sang kiểu datetime64[ns]
    # -> ép cal["snapshot_date"] sang datetime trước khi sort và merge
    cal["snapshot_date"] = pd.to_datetime(cal["snapshot_date"], errors="coerce")
    cal["date"] = pd.to_datetime(cal["date"], errors="coerce")
    cal = cal.merge(price, on=["listing_id", "snapshot_date"], how="left")

    cal["is_unrealistic"] = cal["minimum_nights"].fillna(0) > max_min_nights
    cal["is_booked"] = ~_as_bool(cal["available"]) & ~cal["is_unrealistic"]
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
    need = ["id", "host_id", "calculated_host_listings_count",
            "estimated_revenue_l365d", "host_is_superhost", "license"]

    summaries, tops = [], []
    for snap in sorted(listings):
        df = listings[snap].copy()
        _need(df, need, "kpi_3")

        df["n_host_listings"] = _to_num(df, "calculated_host_listings_count", "kpi_3").fillna(1)
        df["is_multi"] = df["n_host_listings"] >= thr
        df["revenue"] = _to_num(df, "estimated_revenue_l365d", "kpi_3").fillna(0)
        df["is_superhost"] = _as_bool(df["host_is_superhost"])   # chuẩn hoá trước groupby
        df["has_license"] = _has_text(df["license"])
        total_rev = df["revenue"].sum()

        host = (df.groupby("host_id")
                .agg(host_name=("host_name", "first") if "host_name" in df.columns
                     else ("host_id", "first"),
                     n_listings_city=("n_host_listings", "max"),
                     n_listings_in_data=("id", "nunique"),
                     revenue=("revenue", "sum"),
                     is_superhost=("is_superhost", "max"))
                .reset_index()
                .sort_values("revenue", ascending=False))
        host["revenue_share"] = host["revenue"] / total_rev if total_rev else np.nan

        summaries.append({
            "snapshot": snap,
            "n_listings": len(df),
            "n_hosts": len(host),
            "multi_host_threshold": thr,
            "share_listings_multi_host": df["is_multi"].mean(),
            "share_revenue_multi_host": df.loc[df["is_multi"], "revenue"].sum() / total_rev
            if total_rev else np.nan,
            # min_count=1: nếu mọi thị phần là NaN (total_rev == 0) thì trả NaN, không phải 0.0
            f"top{top_n}_host_revenue_share": host["revenue_share"].head(top_n).sum(min_count=1),
            "hhi_revenue": float((host["revenue_share"] ** 2).sum(min_count=1) * 10_000),
            "share_superhost_listings": df["is_superhost"].mean(),
            "share_with_license": df["has_license"].mean(),
        })
        tops.append(host.head(top_n).assign(snapshot=snap, rank=range(1, min(top_n, len(host)) + 1)))

    return pd.DataFrame(summaries), pd.concat(tops, ignore_index=True)

def _kpi_params(config: dict, key: str) -> dict:
    """Lấy dict tham số của từng KPI từ config."""
    return config.get("kpi", {}).get(key, {}).get("params") or {}


def main(config: dict) -> dict[str, pd.DataFrame]:
    """Tính toàn bộ KPI hiện có và xuất csv vào config['data_processed']."""
    out_dir = Path(config["data_processed"])
    out_dir.mkdir(parents=True, exist_ok=True)

    print("1. Đọc dữ liệu reviews, listings (có nội suy giá) và calendars...")
    reviews = load_all(config, "review")
    listings = load_listings_imputed(config, reviews)
    calendars = load_all(config, "calendar", columns=CALENDAR_COLS)

    print("2. Tính toán KPI 1, KPI 2, KPI 3...")
    kpi_1 = compute_kpi_1(listings, _kpi_params(config, "kpi_1"))
    kpi_2_daily, kpi_2_monthly = compute_kpi_2(calendars, listings, _kpi_params(config, "kpi_2"))
    kpi_3_summary, kpi_3_top_hosts = compute_kpi_3(listings, _kpi_params(config, "kpi_3"))

    outputs = {
        "kpi_1.csv": kpi_1,
        "kpi_2_daily.csv": kpi_2_daily,
        "kpi_2_monthly.csv": kpi_2_monthly,
        "kpi_3_summary.csv": kpi_3_summary,
        "kpi_3_top_hosts.csv": kpi_3_top_hosts,
    }

    print(f"3. Xuất file CSV vào {out_dir}...")
    for filename, df in outputs.items():
        path = out_dir / filename
        df.to_csv(path, index=False, encoding="utf-8-sig")
        print(f"   - Đã lưu {path} ({len(df)} dòng)")

    return outputs


if __name__ == "__main__":
    import yaml

    config_path = Path("configs/city.yaml")
    with config_path.open("r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    main(config)