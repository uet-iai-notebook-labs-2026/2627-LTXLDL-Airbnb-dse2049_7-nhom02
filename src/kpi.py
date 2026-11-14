from typing import Optional
import numpy as np
import pandas as pd


def impute_missing_prices(df_listings: pd.DataFrame, df_reviews: Optional[pd.DataFrame] = None) -> pd.DataFrame:
    """
    Fill giá thiếu qua chuỗi snapshot thời gian.
    
    Quy tắc:
    1. Không xóa listing mới gia nhập (chỉ xuất hiện ở 1 snapshot).
    2. Nội suy tuyến tính (Linear Interpolation) cho các mốc nằm giữa 2 snapshot có giá.
    3. Lấp rìa khi có bằng chứng căn nhà thực tế đang mở cửa:
       - snapshot_date nằm trong khoảng [first_review, last_review]
       - has_availability is True
       - number_of_reviews_l30d > 0 hoặc number_of_reviews_ltm > 0
    
    Parameters:
    ----------
    df_listings : pd.DataFrame
        Bảng listings chứa dữ liệu nhiều snapshot (chứa 'id', 'snapshot_date', 'price',...).
    df_reviews : Optional[pd.DataFrame], optional
        Bảng reviews để đối soát first/last review nếu listings bị thiếu, mặc định None.
        
    Returns:
    -------
    pd.DataFrame
        DataFrame với cột 'price' đã được nội suy hợp lý.
    """
    df = df_listings.copy()

    # 1. chuyển kiểu dữ liệu thời gian
    df["snapshot_date"] = pd.to_datetime(df["snapshot_date"], errors="coerce")
    df["first_review"] = pd.to_datetime(df["first_review"], errors="coerce")
    df["last_review"] = pd.to_datetime(df["last_review"], errors="coerce")
    df["price"] = pd.to_numeric(df["price"], errors="coerce")

    # first/last review từ bảng reviews
    if df_reviews is not None and not df_reviews.empty:
        df_rev = df_reviews.copy()
        df_rev["date"] = pd.to_datetime(df_rev["date"], errors="coerce")
        rev_bounds = (df_rev.groupby("listing_id")["date"]
            .agg(rev_min="min", rev_max="max")
            .reset_index()
        )
        df = df.merge(rev_bounds, left_on="id", right_on="listing_id", how="left")
        df["first_review"] = df["first_review"].fillna(df["rev_min"])
        df["last_review"] = df["last_review"].fillna(df["rev_max"])
        df = df.drop(columns=["rev_min", "rev_max", "listing_id"], errors="ignore")

    # 2. Sắp xếp chuỗi thời gian tăng dần
    df = df.sort_values(by=["id", "snapshot_date"]).reset_index(drop=True)

    # 3. kiểm tra is_active
    # đkien 1: nằm trong khoảng [first_review, last_review]
    cond_in_review_range = (
        df["first_review"].notna() 
        & df["last_review"].notna() 
        & (df["snapshot_date"] >= df["first_review"]) 
        & (df["snapshot_date"] <= df["last_review"])
    )

    # đkien 2: has_availability == True
    has_avail_str = df["has_availability"].astype(str).str.lower().str.strip()
    cond_available = has_avail_str.isin(["true", "t", "1"])

    # đkien 3: number_of_reviews_l30d > 0 hoặc number_of_reviews_ltm > 0 
    n_l30d = pd.to_numeric(df["number_of_reviews_l30d"], errors="coerce").fillna(0)
    n_ltm = pd.to_numeric(df["number_of_reviews_ltm"], errors="coerce").fillna(0)
    cond_recent_traffic = (n_l30d > 0) | (n_ltm > 0)

    # Căn nhà đang hoạt động nếu tm ít nhất 1 bằng chứng
    is_active = cond_in_review_range | cond_available | cond_recent_traffic

    # 4. Nội suy tuyến tính chỉ mốc ở giữa(limit_area='inside')
    # limit_area='inside' giữ nguyên NaN ở rìa ngoài cùng
    price_inside_interp = (df.groupby("id")["price"]
        .transform(lambda s: s.interpolate(method="linear", limit_area="inside"))
    )

    # 5. ffill, bfill nếu đủ đk
    price_ffill = df.groupby("id")["price"].transform(lambda s: s.ffill())
    price_bfill = df.groupby("id")["price"].transform(lambda s: s.bfill())

    # Xác định vị trí rìa:
    # Rìa sau (trailing edge): Đã từng có giá trong quá khứ nhưng hiện tại và tương lai không còn
    is_trailing_edge = price_inside_interp.isna() & price_ffill.notna()
    # Rìa trước (leading edge): Chưa từng có giá trong quá khứ nhưng tương lai có
    is_leading_edge = price_inside_interp.isna() & price_ffill.isna() & price_bfill.notna()

    # 6. Hợp nhất giá trị hoàn chỉnh bằng np.select
    conditions = [
        price_inside_interp.notna(),  # Có giá gốc hoặc nội suy bên trong hợp lệ
        is_trailing_edge & is_active, # Rìa sau + hoạt động -> Ffill
        is_leading_edge & is_active   # Rìa trước + hoạt động -> Bfill
    ]
    choices = [price_inside_interp, price_ffill, price_bfill]

    # Các trường hợp không thỏa mãn (ví dụ căn nhà chưa mở cửa hoặc đã đóng cửa) sẽ giữ nguyên NaN
    df["price"] = np.select(conditions, choices, default=np.nan)

    return df