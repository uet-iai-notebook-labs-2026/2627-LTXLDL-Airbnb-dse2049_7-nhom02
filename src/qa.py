import pandas as pd
import numpy as np
import json
import yaml
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

def load_silver_file(config: dict, force_reload: bool = False) -> None:
    """
    Đọc file guide_file.xlsx để lấy danh sách ID phân công của nhóm, sau đó
    lọc các file listings, calendar, reviews thành các file dữ liệu sạch
    sơ bộ.

    Tham số:
        config (dict): Từ điển chứa toàn bộ cấu hình từ file YAML.
        force_reload (bool, optional): Nếu True, bắt buộc lọc lại dù file đã tồn tại. Mặc định là False.

    Kết quả được lưu trực tiếp thành các file .parquet và .csv trong thư mục Silver.
    """

    def extract_guide_file(guide_file_path: Path, dataset_code: str, cache_dir: Path = None) -> dict:
        """
        Lọc sheet 'Listing' và 'Review' theo dataset_code để lấy:
        listing_id, analysis_area, review_id, nhãn tay và mẫu LLM.
        Hỗ trợ lưu và đọc từ cache CSV để tăng tốc độ xử lý khi chạy lại.

        Tham số:
            guide_file_path (Path): Đường dẫn tới file guide_file.xlsx.
            dataset_code (str): Mã phân công của nhóm (ví dụ: 'DSE2049-C07-G02-cape-town').
            cache_dir (Path, optional): Thư mục lưu cache trung gian. Mặc định là None.

        Trả về:
            dict: Từ điển chứa các tập ID và thông tin phân vùng:
                - 'listing_df' (pd.DataFrame): Bảng chứa listing_id và analysis_area.
                - 'listing' (set): Tập hợp 1.000 listing_id hợp lệ.
                - 'review' (set): Tập hợp 5.000 review_id hợp lệ.
                - 'label' (set): Tập hợp 100 review_id mẫu gán nhãn tay.
                - 'llm' (set): Tập hợp 1.000 review_id mẫu LLM.
        """
        if cache_dir:
            cache_path = Path(cache_dir)
            cache_path.mkdir(parents=True, exist_ok=True)
            t_listing_path = cache_path / "guide_target_listing.csv"
            t_review_path = cache_path / "guide_target_review.csv"
            g_label_path = cache_path / "guide_golden_label.csv"
            l_label_path = cache_path / "guide_llm_label.csv"

            if (t_listing_path.exists() and t_review_path.exists() and 
                g_label_path.exists() and l_label_path.exists()):
                logger.debug("[QA][Silver] Dùng lại dữ liệu hướng dẫn từ %s", cache_path)
                target_listing_df = pd.read_csv(t_listing_path)
                target_review_df = pd.read_csv(t_review_path)
                golden_label_df = pd.read_csv(g_label_path)
                llm_label_df = pd.read_csv(l_label_path)
                return {
                        'listing_df': target_listing_df,
                        'listing':    set(target_listing_df['listing_id']),
                        'review':     set(target_review_df['review_id']),
                        'label':      set(golden_label_df['review_id']),
                        'llm':        set(llm_label_df['review_id'])
                    }

        logger.debug("[QA][Silver] Đọc tệp hướng dẫn %s", guide_file_path)
        with pd.ExcelFile(guide_file_path, engine = 'openpyxl') as xlsx:
            logger.debug("[QA][Silver] Các sheet trong tệp hướng dẫn: %s", xlsx.sheet_names)
            raw_listing_df = xlsx.parse('Listing')
            raw_review_df = xlsx.parse('Review')
        
        # Lọc dữ liệu theo mã dữ liệu
        target_listing_df = raw_listing_df.loc[(raw_listing_df["Mã dữ liệu"] == dataset_code), ['listing_id', 'analysis_area']]
        target_review_df = raw_review_df.loc[(raw_review_df["Mã dữ liệu"] == dataset_code), ["review_id", "listing_id", "Mẫu LLM", "Nhãn tay"]]
        golden_label_df = target_review_df.loc[target_review_df['Nhãn tay'] == 'x', ['review_id', 'listing_id', 'Nhãn tay']].copy()
        llm_label_df = target_review_df.loc[target_review_df['Mẫu LLM'] == 'x', ['review_id', 'listing_id', 'Mẫu LLM']].copy()
        
        golden_label_df = golden_label_df.rename(columns={'Nhãn tay': 'label'})
        llm_label_df = llm_label_df.rename(columns={'Mẫu LLM': 'prompt'})
        
        if cache_dir:
            target_listing_df.to_csv(t_listing_path, encoding = 'utf-8', index=False)
            target_review_df.to_csv(t_review_path, encoding = 'utf-8', index=False)
            golden_label_df.to_csv(g_label_path, encoding = 'utf-8', index=False)
            llm_label_df.to_csv(l_label_path, encoding = 'utf-8', index=False)
            logger.debug("[QA][Silver] Đã lưu dữ liệu hướng dẫn vào %s", cache_path)

        return {
            'listing_df': target_listing_df,
            'listing' : set(target_listing_df['listing_id']),
            'review':  set(target_review_df['review_id']),
            'label':   set(golden_label_df['review_id']),
            'llm':     set(llm_label_df['review_id'])
        }
    
    def filter_snapshot_data(raw_data_dir: Path, valid_ids: dict) -> dict:
        """
        Đọc các file dữ liệu thô (.csv.gz) của 1 snapshot và lọc theo tập ID hợp lệ:
            - Lọc listings.csv.gz theo listing_id và merge cột analysis_area.
            - Lọc calendar.csv.gz theo listing_id.
            - Lọc reviews.csv.gz theo review_id.
            - Tách riêng mẫu gán nhãn tay và mẫu LLM.

        Tham số:
            raw_data_dir (Path): Thư mục chứa dữ liệu thô của snapshot.
            valid_ids (dict): Từ điển chứa các tập ID hợp lệ từ hàm extract_guide_file.

        Trả về:
            dict[str, pd.DataFrame]:
                {'listing', 'calendar', 'review', 'handle_label', 'llm_label'}.
        """
        valid_listing_id = valid_ids['listing']
        valid_review_id  = valid_ids['review']
        valid_label_id   = valid_ids['label']
        valid_llm_id     = valid_ids['llm']
            
        # Đọc file listings.csv.gz và lọc dữ liệu
        listing_path = Path(raw_data_dir) / "listings.csv.gz"
        if listing_path.exists():
            df_listing = pd.read_csv(listing_path)
            df_listing = df_listing.loc[df_listing['id'].isin(valid_listing_id)]
            df_listing = df_listing.merge(valid_ids['listing_df'][['listing_id', 'analysis_area']], 
                                        left_on='id', 
                                        right_on='listing_id',
                                        how='left').drop(columns='listing_id')
        else:
            df_listing = pd.DataFrame()
        
        # Đọc file calendar.csv.gz và lọc dữ liệu
        calendar_path = Path(raw_data_dir) / 'calendar.csv.gz'
        if calendar_path.exists():
            df_calendar = pd.read_csv(calendar_path)
            df_calendar = df_calendar.loc[df_calendar['listing_id'].isin(valid_listing_id)]
        else:
            df_calendar = pd.DataFrame()

        # Đọc file reviews.csv.gz và lọc dữ liệu
        review_path = Path(raw_data_dir) / 'reviews.csv.gz'
        if review_path.exists():
            df_review = pd.read_csv(review_path)
            df_review = df_review.loc[df_review['id'].isin(valid_review_id)]
            # Lọc mẫu nhãn tay và mẫu LLM trực tiếp từ df_review
            df_handle_label = df_review.loc[df_review['id'].isin(valid_label_id)].copy()
            df_llm = df_review.loc[df_review['id'].isin(valid_llm_id)].copy()
        else:
            df_review = pd.DataFrame()
            df_handle_label = pd.DataFrame()
            df_llm = pd.DataFrame()

        return {
                'listing': df_listing,
                'calendar': df_calendar,
                'review': df_review,
                'handle_label': df_handle_label,
                'llm_label': df_llm
            } 

    # Lấy dữ liệu từ config
    data_processed_path = config['data_processed']
    snapshots = config['snapshots']
    required_files = [f for f in config['required_files'] if f != 'neighbourhoods.parquet']
    dataset_code = config['dataset_code']
    guide_file_path = config['guide_file_path']
    data_root = config['data_root']

    # Lọc theo yêu cầu guide file
    logger.info("[QA][Silver] Chuẩn bị dữ liệu cho %d snapshot", len(snapshots))

    output_path = Path(data_processed_path) / 'silver'
    output_path.mkdir(parents=True, exist_ok=True)

    # chuẩn bị dữ liệu guide
    cache_dir = output_path / "guide"
    valid_ids = extract_guide_file(
        guide_file_path, dataset_code, cache_dir=cache_dir
    )

    # lọc dữ liệu cho từng snapshot
    for snapshot in snapshots:
        snapshot_file_path = Path(output_path) / snapshot

        # Skip nếu file đã tồn tại
        if all((snapshot_file_path / file).exists() for file in required_files) and not force_reload:
            logger.debug("[QA][Silver] Dùng lại dữ liệu của snapshot %s", snapshot)
            continue

        snapshot_file_path.mkdir(parents=True, exist_ok=True)
        raw_data_dir = Path(data_root) / snapshot

        logger.debug(
            "[QA][Silver] Snapshot %s · đọc từ %s · ghi vào %s",
            snapshot, raw_data_dir, snapshot_file_path,
        )
        
        snapshot_dfs = filter_snapshot_data(
            raw_data_dir, valid_ids
        )

        for name, df in snapshot_dfs.items():
            # File mẫu nhãn tay & LLM lưu CSV
            if name in ['handle_label', 'llm_label']:
                file_name = f"{name}.csv"
                df.to_csv(snapshot_file_path / file_name, index=False, encoding='utf-8-sig')
            else:
                # Các bảng lớn (listing, calendar, review) lưu parquet 
                file_name = f"{name}.parquet"
                df.to_parquet(snapshot_file_path / file_name, index=False)

            logger.debug(
                "[QA][Silver] Đã lưu %s · %d dòng",
                snapshot_file_path / file_name, len(df),
            )


def clean_listing_df(df: pd.DataFrame, snapshot_date: str, name: str = 'listing') -> pd.DataFrame:
    """
    Chuẩn hóa kiểu dữ liệu, làm sạch văn bản và khởi tạo cờ QA cho bảng Listings.

    Tham số:
        df (pd.DataFrame): Dữ liệu bảng listings thô từ tầng Silver.
        snapshot_date (str): Mốc ngày snapshot đang xử lý (định dạng YYYY-MM-DD).

    Trả về:
        pd.DataFrame: Bảng listings đã làm sạch hoàn chỉnh, sẵn sàng cho tầng Gold.
    """
    df = df.copy()

    df['listing_id'] = pd.to_numeric(df['id'], errors='coerce').astype('Int64')
    df['id'] = df['listing_id']
    df['snapshot_date'] = pd.to_datetime(snapshot_date)

    df['price'] = pd.to_numeric(
        df['price'].astype(str).str.replace(r'[^0-9.]', '', regex=True).str.strip(),
        errors='coerce'
    )

    df['host_response_rate'] = pd.to_numeric(
        df['host_response_rate'].astype(str).str.replace('%', '', regex=False).str.strip(),
        errors='coerce'
    )

    df['amenities'] = df['amenities'].map(json.loads)
    
    html_cols = [
        'description', 'neighborhood_overview', 'host_about'
        ]
    for col in html_cols:
        df[col] = df[col].astype(str).str.replace(r'<[^>]+>', ' ', regex=True) \
                        .str.replace(r'&amp;', '&', regex=True) \
                        .str.replace(r'\s+', ' ', regex=True) \
                        .str.strip() \
                        .replace('', None, regex=False)

    int_cols = [
        'estimated_occupancy_l365d', 'number_of_reviews', 'number_of_reviews_ltm', 
        'number_of_reviews_l30d', 'minimum_nights', 'maximum_nights',
        'accommodates', 'bedrooms', 'beds', 'calculated_host_listings_count'
    ]
    for col in int_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce').astype('Int64')

    float_cols = [
        'latitude', 'longitude', 'estimated_revenue_l365d', 'minimum_nights_avg_ntm'
    ] + [c for c in df.columns if c.startswith('review_scores_')]
    for col in float_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce')

    bool_cols = [
        'has_availability', 'instant_bookable', 'host_is_superhost', 'host_identity_verified'
    ]
    bool_map = {
        't': True, 'true': True, 'True': True, 1: True,
        'f': False, 'false': False, 'False': False, 0: False
    }
    for col in bool_cols:
        if col in df.columns:
            df[col] = (df[col].map(bool_map) == True)

    str_cols = [
        'room_type', 'analysis_area', 'property_type', 
        'neighbourhood_cleansed', 'neighbourhood_group_cleansed', 
        'host_name', 'host_response_time'
    ]
    for col in str_cols:
        df[col] = df[col].astype(str).str.strip()
        df[col] = df[col].replace(['nan', 'None', ''], None)

    date_cols = ['last_scraped', 'first_review', 'last_review']
    for col in date_cols:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors='coerce')

    df['qa_valid'] = True
    df['qa_flags'] = ""

    logger.debug(
        "[QA][Gold] Snapshot %s · đã chuẩn hóa bảng %s · %d dòng",
        snapshot_date, name, len(df),
    )
    return df


def clean_calendar_df(df: pd.DataFrame, snapshot_date: str, name: str = 'calendar') -> pd.DataFrame:
    """
    Chuẩn hóa kiểu dữ liệu, khử trùng lặp và khởi tạo cờ QA cho bảng Calendar.

    Tham số:
        df (pd.DataFrame): Dữ liệu calendar thô từ tầng Silver.
        snapshot_date (str): Mốc ngày snapshot đang xử lý (định dạng YYYY-MM-DD).

    Trả về:
        pd.DataFrame: Bảng calendar đã làm sạch và khử trùng, sẵn sàng cho tầng Gold.
    """

    df = df.copy()
    df['listing_id'] = pd.to_numeric(df['listing_id'], errors = 'coerce').astype('Int64')
    df['date'] = pd.to_datetime(df['date'], errors = 'coerce')
    df['snapshot_date'] = pd.to_datetime(snapshot_date)

    df['available'] = (df['available'] == 't')

    df['minimum_nights'] = pd.to_numeric(df['minimum_nights'], errors='coerce').astype('Int64')
    df['maximum_nights'] = pd.to_numeric(df['maximum_nights'], errors='coerce').astype('Int64')
            
    df['qa_valid'] = True
    df['qa_flags'] = ""

    logger.debug(
        "[QA][Gold] Snapshot %s · đã chuẩn hóa bảng %s · %d dòng",
        snapshot_date, name, len(df),
    )
    return df


def clean_reviews_df(df: pd.DataFrame, snapshot_date: str, name: str) -> pd.DataFrame:
    """
    Làm sạch văn bản nhận xét và chuẩn hóa kiểu dữ liệu cho các bảng Reviews.

    Tham số:
        df (pd.DataFrame): Bảng review thô từ tầng Silver.
        snapshot_date (str): Mốc ngày snapshot đang xử lý (định dạng YYYY-MM-DD).
        name (str): Tên bảng để hiển thị log.

    Trả về:
        pd.DataFrame: Bảng review đã làm sạch văn bản, sẵn sàng cho phân loại và tầng Gold.
    """

    df = df.copy()
    df['id'] = pd.to_numeric(df['id'], errors='coerce').astype('Int64')
    df['listing_id'] = pd.to_numeric(df['listing_id'], errors='coerce').astype('Int64')
    df['review_id'] = df['id']
    df['snapshot_date'] = pd.to_datetime(snapshot_date)
    df['date'] = pd.to_datetime(df['date'], errors='coerce')
    df['comments'] = df['comments'].astype(str).str.replace(r'<[^>]+>', ' ', regex=True) \
                                                .str.replace('&amp;', '&', regex=False) \
                                                .str.replace(r'\s+', ' ', regex=True) \
                                                .str.strip() \
                                                .replace(['nan', 'None', ''], None)

    df['qa_valid'] = True
    df['qa_flags'] = ""

    logger.debug(
        "[QA][Gold] Snapshot %s · đã chuẩn hóa bảng %s · %d dòng",
        snapshot_date, name, len(df),
    )
    return df


def cleaning_data(config: dict, force_reload: bool = True) -> None:
    """
    Hàm điều phối toàn bộ quy trình làm sạch từ tầng Silver sang Gold cho tất cả snapshot.

    Tham số:
        config (dict): Từ điển cấu hình dự án đọc từ file YAML.
        force_reload (bool, optional): Nếu True, bắt buộc làm sạch lại dù file đã tồn tại. Mặc định là True.

    Trả về:
        None (Toàn bộ dữ liệu Gold được ghi trực tiếp xuống đĩa).
    """
    snapshots = config['snapshots']
    required_files = config['required_files']
    data_root = config['data_root']
    data_processed_path = config['data_processed']
    qa_rules = config.get('qa', {}).get('rules', {})

    seen_keys = set()
    city_name = config.get('city', 'Unknown')

    logger.info("[QA][Gold] Làm sạch dữ liệu cho %d snapshot", len(snapshots))
    for snapshot in reversed(snapshots):
        logger.debug("[QA][Gold] Xử lý snapshot %s", snapshot)

        raw_data_dir = Path(data_root) / snapshot
        snapshot_silver_path = Path(data_processed_path) / 'silver' / snapshot
        snapshot_gold_path = Path(data_processed_path) / 'gold' / snapshot
        snapshot_gold_path.mkdir(parents=True, exist_ok=True)

        # Kiểm tra file đã tồn tại chưa
        if all((snapshot_gold_path / file).exists() for file in required_files) and not force_reload:
            logger.debug("[QA][Gold] Dùng lại dữ liệu của snapshot %s", snapshot)
            continue

        # Tải file neighbourhoods.geojson
        geojson_path = raw_data_dir / 'visualisations' / 'neighbourhoods.geojson'
        out_path_geojson = snapshot_gold_path / 'neighbourhoods.parquet'

        if not geojson_path.exists():
            logger.warning("[QA][Gold] Bỏ qua snapshot %s vì thiếu %s", snapshot, geojson_path)
            continue

        with open(geojson_path, 'r', encoding='utf-8') as f:
            geo_data = json.load(f)

        # Lọc theo khu vực, lấy tên phường
        wards = [feat['properties']['neighbourhood'].strip() for feat in geo_data['features']]
        # Lọc khu vực, nếu None thì đặt theo tên thành phố Metro
        groups = [feat['properties'].get('neighbourhood_group') or f"{city_name} Metro" for feat in geo_data['features']]
        df_nh = pd.DataFrame({
            'neighbourhood': wards,
            'neighbourhood_group': groups
        }).drop_duplicates()

        df_nh.to_parquet(out_path_geojson, index=False)

        logger.debug("[QA][Gold] Đã lưu %d phường vào %s", len(df_nh), out_path_geojson)

        # Lọc các bảng listing, review, calendar, handle_label
        listing_path = snapshot_silver_path / 'listing.parquet'
        listing = pd.read_parquet(listing_path)
        raw_listing = listing.copy()
        df_listing = clean_listing_df(listing, snapshot, 'listing')
        df_listing = flag_listing(df_listing, raw_listing, qa_rules, wards=set(wards))
        df_listing.to_parquet(snapshot_gold_path / 'listing.parquet', index = False)

        review_path = snapshot_silver_path / 'review.parquet'
        review = pd.read_parquet(review_path)
        df_review = clean_reviews_df(review, snapshot, 'reviews')
        df_review = flag_review(df_review, qa_rules)
        df_review.to_parquet(snapshot_gold_path / 'review.parquet', index = False)

        calendar_path = snapshot_silver_path / 'calendar.parquet'
        calendar = pd.read_parquet(calendar_path)
        df_calendar = clean_calendar_df(calendar, snapshot, 'calendar')
        df_calendar = flag_calendar(df_calendar, qa_rules, seen_keys=seen_keys)
        df_calendar.to_parquet(snapshot_gold_path / 'calendar.parquet', index = False)

        llm_label_path = snapshot_silver_path / 'llm_label.csv'
        llm_label = pd.read_csv(llm_label_path)
        df_llm_label = clean_reviews_df(llm_label, snapshot, 'llm_label')
        df_llm_label.to_csv(snapshot_gold_path / 'llm_label.csv', encoding='utf-8-sig', index=False)
        
        handle_label_path = snapshot_silver_path / 'handle_label.csv'
        handle_label = pd.read_csv(handle_label_path)
        df_handle_label = clean_reviews_df(handle_label, snapshot, 'handle_label')
        df_handle_label.to_csv(snapshot_gold_path / 'handle_label.csv', encoding = 'utf-8-sig', index = False)

clean_data = cleaning_data

def add_flag(df:pd.DataFrame, mask:pd.Series, flag:str):
    df.loc[mask,"qa_valid"] = False
    df.loc[mask, "qa_flags"] = df.loc[mask, "qa_flags"].apply(lambda f: f"{f}; {flag}".strip(";") if f else flag)

def flag_listing(df:pd.DataFrame, raw_df: pd.DataFrame, qa_rules:dict, wards: set = None) -> pd.DataFrame:
    df = df.copy()
    if "qa_valid" not in df.columns:
        df["qa_valid"] = True
        df["qa_flags"] = ""
    #trùng trong cùng mốc
    r_dup01 = qa_rules.get("R_DUP_01", {})
    dup_cols = r_dup01.get("tables", {}).get("listings", {}).get("subset", ["id"])
    add_flag(df, df.duplicated(subset = dup_cols), r_dup01.get("flag", "DUP_IN_SNAPSHOT"))
    
    #kiểu giá chuyển sai
    r_typ01 = qa_rules.get("R_TYP_01", {})
    invalid_price = raw_df["price"].notna() & df["price"].isna()
    add_flag(df, invalid_price, r_typ01.get("flag", "INVALID_PRICE_FORMAT"))
    
    #kiểu ngày sai 
    r_typ02 = qa_rules.get("R_TYP_02", {})
    date_cols = r_typ02.get("tables", {}).get("listings", {}).get("subset", ["last_scraped", "first_review", "last_review"])
    invalid_date = (raw_df[date_cols].notna() & df[date_cols].isna()).any(axis=1)
    add_flag(df, invalid_date, r_typ02.get("flag", "INVALID_DATE_FORMAT"))
    
    #thiếu giá hoặc thiếu doanh thu từ gốc
    r_mis01 = qa_rules.get("R_MIS_01", {})
    missing_val = raw_df["price"].isna() | raw_df["estimated_revenue_l365d"].isna()
    add_flag(df, missing_val, r_mis01.get("flag", "MISSING_PRICE"))
    
    #ngoại lai giá trên mỗi đầu khách
    r_out01 = qa_rules.get("R_OUT_01", {})
    price_per_guest = df["price"] / df["accommodates"]
    q1 = price_per_guest.quantile(0.25)
    q3 = price_per_guest.quantile(0.75)
    iqr = q3 - q1
    outlier = ((df["price"] <= 0) | (price_per_guest > q3 + 3 * iqr)).fillna(False)
    add_flag(df, outlier, r_out01.get("flag", "PRICE_OUTLIER"))

    #không khớp neighbourhood
    r_cat01 = qa_rules.get("R_CAT_01", {})
    add_flag(df, ~df["neighbourhood_cleansed"].isin(wards), r_cat01.get("flag", "UNMATCHED_NEIGHBOURHOOD"))
    
    #room type không hợp lệ
    r_cat02 = qa_rules.get("R_CAT_02", {})
    valid_rooms = set(r_cat02.get("valid_values", ["Entire home/apt", "Private room"]))
    add_flag(df, ~df["room_type"].isin(valid_rooms), r_cat02.get("flag", "INVALID_ROOM_TYPE"))
    
    return df

def flag_calendar(df:pd.DataFrame, qa_rules:dict, seen_keys: set = None):
    df = df.copy()
    if "qa_valid" not in df.columns:
        df["qa_valid"] = True
        df["qa_flags"] = ""
    #trùng (listing_id, date) trong cùng mốc
    r_dup01 = qa_rules.get("R_DUP_01", {})
    dup_cols = r_dup01.get("tables", {}).get("calendar", {}).get("subset", ["listing_id", "date"])
    add_flag(df, df.duplicated(subset = dup_cols, keep = "first"), r_dup01.get("flag", "DUP_IN_SNAPSHOT"))
   
   #trùng lặp lại trong các snapshot
    if seen_keys is not None:
        r_dup02 = qa_rules.get("R_DUP_02", {})
        pairs = list(zip(df["listing_id"], df["date"]))
        cross_dup = pd.Series(pairs, index = df.index).isin(seen_keys)
        add_flag(df, cross_dup, r_dup02.get("flag", "DUP_CROSS_SNAPSHOT"))
        seen_keys.update(pairs)

    #ngoại lai số đêm tối thiểu
    r_out02 = qa_rules.get("R_OUT_02", {})
    add_flag(df, df["minimum_nights"] > 365, r_out02.get("flag", "BLOCKED_UNREALISTIC")) 

    return df

def flag_review(df: pd.DataFrame, qa_rules: dict):
    df = df.copy()
    if "qa_valid" not in df.columns:
        df["qa_valid"] = True
        df["qa_flags"] = ""
    #trùng lặp id 
    r_dup01 = qa_rules.get("R_DUP_01", {})
    dup_cols = r_dup01.get("tables", {}).get("reviews", {}).get("subset", ["id"])
    add_flag(df, df.duplicated(subset=dup_cols, keep="first"), r_dup01.get("flag", "DUP_IN_SNAPSHOT"))
    
    #comment rỗng hoặc độ dài < 3
    r_mis02 = qa_rules.get("R_MIS_02", {})
    empty_comment = df["comments"].isna() | (df["comments"].astype(str).str.len() < 3)
    add_flag(df, empty_comment, r_mis02.get("flag", "EMPTY_REVIEW"))

    return df

def count_flagged_rows(df: pd.DataFrame, flag_code: str) -> int:
    if 'qa_flags' not in df.columns:
        return 0
    return df['qa_flags'].str.contains(flag_code, na=False).sum()

def calc_kpi_impact(rule_id: str, df: pd.DataFrame, valid_df: pd.DataFrame, table_name: str):
    if table_name == 'listings':
        if rule_id in ['R_OUT_01', 'R_TYP_01']:
            val_b = df['price'].mean()
            val_a = valid_df['price'].mean()
            return 'KPI 2', 'Mean Price (ZAR)', round(val_b, 2) if pd.notna(val_b) else 0.0, round(val_a, 2) if pd.notna(val_a) else 0.0
        elif rule_id in ['R_MIS_01', 'R_CAT_01']:
            val_b = df['estimated_revenue_l365d'].sum()
            val_a = valid_df['estimated_revenue_l365d'].sum()
            return 'KPI 4', 'Total Revenue (ZAR)', round(val_b, 2) if pd.notna(val_b) else 0.0, round(val_a, 2) if pd.notna(val_a) else 0.0
        elif rule_id in ['R_CAT_02', 'R_DUP_01', 'R_TYP_02']:
            act_b = ((df['has_availability'] == True) & ((df['availability_365'] > 0) | (df['number_of_reviews_ltm'] > 0))).sum()
            act_a = ((valid_df['has_availability'] == True) & ((valid_df['availability_365'] > 0) | (valid_df['number_of_reviews_ltm'] > 0))).sum()
            return 'KPI 1', 'Active Listings Count', int(act_b), int(act_a)
    elif table_name == 'calendar':
        if rule_id in ['R_DUP_01', 'R_DUP_02', 'R_OUT_02']:
            booked_b = (df['available'] == False).sum()
            booked_a = (valid_df['available'] == False).sum()
            return 'KPI 2', 'Booked Nights Count', int(booked_b), int(booked_a)
    elif table_name == 'reviews':
        if rule_id in ['R_DUP_01', 'R_MIS_02']:
            rev_b = len(df[df['comments'].notna() & (df['comments'].astype(str).str.len() >= 3)])
            rev_a = len(valid_df[valid_df['comments'].notna() & (valid_df['comments'].astype(str).str.len() >= 3)])
            return 'KPI 5', 'Valid Reviews Count', int(rev_b), int(rev_a)

    return 'KPI 1', 'Total Rows Count', len(df), len(valid_df)

def export_qa_report(config: dict, qa_rules: dict):
    snapshots = config['snapshots']
    gold_path = Path(config['data_processed']) / 'gold'
    report_rows = []

    for snapshot in snapshots:
        snap_path = gold_path / snapshot
        
        tables = {
            'listings': pd.read_parquet(snap_path / 'listing.parquet'),
            'calendar': pd.read_parquet(snap_path / 'calendar.parquet'),
            'reviews': pd.read_parquet(snap_path / 'review.parquet')
        }

        for rule_id, rule_info in qa_rules.items():
            flag_code = rule_info.get('flag', rule_id)
            target_tables = list(rule_info.get('tables', {}).keys())
            
            for tbl_name in target_tables:
                if tbl_name in tables:
                    df = tables[tbl_name]
                    is_flagged = df['qa_flags'].str.contains(flag_code, na=False)
                    flagged_rows = int(is_flagged.sum())
                    valid_df = df[~is_flagged] if flagged_rows > 0 else df
                    total_rows = len(df)
                    clean_rows = total_rows - flagged_rows
                    clean_rate = round((clean_rows / total_rows) * 100, 2) if total_rows > 0 else 100.0

                    kpi_id, metric_name, kpi_before, kpi_after = calc_kpi_impact(rule_id, df, valid_df, tbl_name)
                    delta = round(kpi_after - kpi_before, 2)

                    report_rows.append({
                        'snapshot': snapshot,
                        'rule_id': rule_id,
                        'flag_code': flag_code,
                        'table': tbl_name,
                        'Số bản ghi (Trước)': total_rows,
                        'Số bản ghi (Sau)': clean_rows,
                        'Tỷ lệ sạch': f"{clean_rate}%",
                        'impact_kpi': kpi_id,
                        'metric_name': metric_name,
                        'kpi_val_before': kpi_before,
                        'kpi_val_after': kpi_after,
                        'delta': delta
                    })

    report_df = pd.DataFrame(report_rows)
    report_path = Path("reports") / "qa_report.csv"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_df.to_csv(report_path, index=False, encoding='utf-8-sig')
    logger.debug("[QA] Đã ghi %d dòng báo cáo vào %s", len(report_df), report_path)
    return report_df

def main(config):
    qa_rules = config.get("qa", {}).get("rules", {})
    load_silver_file(config)
    cleaning_data(config)
    export_qa_report(config, qa_rules)

if __name__ == '__main__':
    config_path = "configs/city.yaml"
    with open(config_path, 'r', encoding='utf-8') as file:
        config = yaml.safe_load(file)
    main(config)
