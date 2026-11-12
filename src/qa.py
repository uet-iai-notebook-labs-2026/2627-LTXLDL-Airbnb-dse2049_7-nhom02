import pandas as pd
import numpy as np
import json
import yaml
from pathlib import Path


#Chỉ tải khi không có folder silver trong processed
def load_silver_file(config : dict, force_reload = False) -> dict:
    """ Tải các file guide từ xlxs hướng dẫn, lọc các cột 
    listing_id, analysis_area, review_id, listing_id, Mẫu LLM, Nhãn tay và lưu về folder process/silver"""
    def extract_guide_file(guide_file_path : Path, dataset_code : str, cache_dir=None):
        if cache_dir:
            cache_path = Path(cache_dir)
            cache_path.mkdir(parents=True, exist_ok=True)
            t_listing_path = cache_path / "guide_target_listing.csv"
            t_review_path = cache_path / "guide_target_review.csv"
            g_label_path = cache_path / "guide_golden_label.csv"
            l_label_path = cache_path / "guide_llm_label.csv"

            if (t_listing_path.exists() and t_review_path.exists() and 
                g_label_path.exists() and l_label_path.exists()):
                print("Tải dữ liệu guide từ cache...")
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

        print(f"Đang đọc file hướng dẫn từ {guide_file_path}...")
        with pd.ExcelFile(guide_file_path, engine = 'openpyxl') as xlsx:
            print(f"Đang đọc các sheet trong file excel: {xlsx.sheet_names}")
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
            print("Đã lưu dữ liệu guide vào cache.")

        return {
            'listing_df': target_listing_df,
            'listing' : set(target_listing_df['listing_id']),
            'review':  set(target_review_df['review_id']),
            'label':   set(golden_label_df['review_id']),
            'llm':     set(llm_label_df['review_id'])
            }
    
    def filter_snapshot_data(raw_data_dir : Path, valid_ids : dict) -> dict:
        """ Tải dữ liệu snapshot từ golden, sau đó lọc theo yêu cầu guide file """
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
            # Lọc mẫu nhãn tay (100 dòng) và mẫu LLM (1.000 dòng) trực tiếp từ df_review để tránh đọc lại file gz nặng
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

    #Lấy dữ liệu từ config
    data_processed_path = config['data_processed']
    snapshots = config['snapshots']
    required_files = [f for f in config['required_files'] if f != 'neighbourhoods.parquet']
    dataset_code = config['dataset_code']
    guide_file_path = config['guide_file_path']
    data_root = config['data_root']

    # Lọc theo yêu cầu guide file
    print("Đang lọc dữ liệu theo yêu cầu guide file...")

    output_path = Path(data_processed_path) / 'silver'
    output_path.mkdir(parents=True, exist_ok=True)

    # chuẩn bị dữ liệu guide
    cache_dir = output_path / "guide"
    valid_ids = extract_guide_file(
        guide_file_path, dataset_code, cache_dir=cache_dir
    )

    # lọc dữ liệu cho từng snapshot
    for snapshot in snapshots:
        print("==================================================")
        print(f"Xử lý snapshot (lọc dữ liệu theo mẫu): {snapshot}")
        snapshot_file_path = Path(output_path) / snapshot

        #Skip nếu file đã tồn tại
        if all((snapshot_file_path / file).exists() for file in required_files) and not force_reload:
            print(f"Skip {snapshot_file_path} (đã tồn tại).")
            continue

        snapshot_file_path.mkdir(parents=True, exist_ok=True)
        raw_data_dir = Path(data_root) / snapshot

        print(f"Thư mục raw: {raw_data_dir}")
        print(f"Thư mục xuất: {snapshot_file_path}")
        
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
            
            print(f"Đã lưu {file_name} ({len(df)} dòng) vào {snapshot_file_path / file_name}")



# Kiểm tra dữ liệu theo yêu cầu đề bài
def kiem_tra_guide(config):
    data_processed_path = config['data_processed']
    snapshots = config['snapshots']
    filted_files = config['required_files']
    dataset_code = config['dataset_code']
    guide_file_path = config['guide_file_path']
    data_root = config['data_root']
    for i in range(len(snapshots)):
        for file in filted_files:
            file_path = Path(data_processed_path) / "silver" / snapshots[i] / file
            if file_path.exists():
                print(f"Đang xử lý file: {file_path}")
                df = pd.read_parquet(file_path) if str(file).endswith('.parquet') else pd.read_csv(file_path)
                print(f"Số dòng: {len(df)}")
                if file in ['listing.parquet', 'listing.csv']:

                    print(f"Số Entire home/apt: {len(df.loc[df['room_type'] == 'Entire home/apt'])} \n")
                    print(f"Số Private room: {len(df.loc[df['room_type'] == 'Private room'])} \n")
                    print(f"Số listing có number_of_reviews = 0: {len(df.loc[df['number_of_reviews'] == 0])} \n")
                    listing_group_area = df.groupby('analysis_area')['id'].count()
                    print(f"Số listing theo vùng: {listing_group_area}")
                    print(f"Số listing thiếu price: {len(df.loc[df['price'].isna()])}")
                    print("==================================================")
            else:
                print(f"File {file_path} không tồn tại")





#xử lý quanlity data
def clean_listing_df(df: pd.DataFrame, snapshot_date: str) -> pd.DataFrame:
    print("Đang xử lý bảng listing...")
    df = df.copy()

    df['listing_id'] = pd.to_numeric(df['id'], errors='coerce').astype('Int64')
    df['id'] = df['listing_id']
    df['snapshot_date'] = snapshot_date


    df['price'] = pd.to_numeric(
        df['price'].astype(str).str.replace(r'[$,R\s]+', '', regex=True).str.strip(),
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
        df[col] = df[col].astype(str).str.replace(r'<[^>]+>', ' ', regex = True) \
                        .str.replace(r'&amp;', '&', regex = True) \
                        .str.replace(r'\s+', ' ', regex = True) \
                        .str.strip() \
                        .replace('', None, regex = False)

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
        'room_type', 'analysis_area', 'property_type', 'neighbourhood_cleansed', 'neighbourhood_group_cleansed', 'host_name', 'host_response_time'
        ]
    for col in str_cols:
        df[col] = df[col].astype(str).str.strip()
        df[col] = df[col].replace(['nan', 'None', ''], None)

    date_cols = ['last_scraped', 'first_review']
    for col in date_cols:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors='coerce')

    df['qa_valid'] = True
    df['qa_flags'] = ""

    print(f"Bảng listing {snapshot_date} đã sẵn sàng cho phân tích")
    return df

def clean_calendar_df(df : pd.DataFrame, snapshot_date : str) -> pd.DataFrame:
    print('Đang xử lý bảng calendar...')

    df = df.copy()
    df['listing_id'] = pd.to_numeric(df['listing_id'], errors = 'coerce').astype('Int64')
    df['date'] = pd.to_datetime(df['date'], errors = 'coerce')
    df = df.drop_duplicates(subset=['listing_id', 'date'], keep = 'first')
    df['snapshot_date'] = snapshot_date

    df['available'] = (df['available'] == 't')

    df['minimum_nights'] = pd.to_numeric(df['minimum_nights'], errors = 'coerce').astype('Int64')
    df['maximum_nights'] = pd.to_numeric(df['maximum_nights'], errors = 'coerce').astype('Int64')

    df['qa_valid'] = True
    df['qa_flags'] = ""

    print(f"Bảng calendar {snapshot_date} đã sẵn sàng cho phân tích")
    return df

def clean_reviews_df(df : pd.DataFrame, snapshot_date : str, name : str) -> pd.DataFrame:
    print(f"Đang xử lý bảng {name}")

    df = df.copy()
    df['id'] = pd.to_numeric(df['id'], errors = 'coerce').astype('Int64')
    df['listing_id'] = pd.to_numeric(df['listing_id'], errors = 'coerce').astype('Int64')
    df['review_id'] = df['id']
    df['snapshot_date'] = snapshot_date
    df['date'] = pd.to_datetime(df['date'], errors = 'coerce')
    df['comments'] = df['comments'].astype(str).str.replace(r'<[^>]+>', ' ', regex = True) \
                                                .str.replace('&amp;', '&', regex = False) \
                                                .str.replace(r'\s+', ' ', regex = True) \
                                                .str.strip() \
                                                .replace(['nan', 'None', ''], None)

    df['qa_valid'] = True
    df['qa_flags'] = ""

    print(f"Bảng {name} {snapshot_date} đã sẵn sàng cho phân tích")
    return df


def clean_data(config, force_reload = True):
    snapshots = config['snapshots']
    required_files = config['required_files']
    data_root = config['data_root']
    data_processed_path = config['data_processed']

    for snapshot in snapshots:
        print('='*50)
        print(f"Đang làm sạch dữ liệu snapshot: {snapshot}")

        raw_data_dir = Path(data_root) / snapshot
        snapshot_silver_path = Path(data_processed_path) / 'silver' / snapshot
        snapshot_gold_path = Path(data_processed_path) /'gold' / snapshot
        snapshot_gold_path.mkdir(parents = True, exist_ok = True)

        #Kiểm tra file đã tồn tại chưa
        if all((snapshot_gold_path / file).exists() for file in required_files) and not force_reload:
            print(f"Skip {snapshot} (đã tồn tại)")
            continue

        #Tải file neighbourhoods.geojson
        geojson_path = raw_data_dir / 'visualisations' / 'neighbourhoods.geojson'
        out_path_geojson = snapshot_gold_path / 'neighbourhoods.parquet'

        if not geojson_path.exists():
            print(f"Không tìm thấy file geojson: {geojson_path}")
            continue

        with open(geojson_path, 'r', encoding = 'utf-8') as f:
            geo_data = json.load(f)

        #Lọc theo khu vực, lấy tên phường
        wards = [feat['properties']['neighbourhood'].strip() for feat in geo_data['features']]
        #Lọc khu vực, nếu None thì đặt 'Cape Town Metro'
        groups = [feat['properties'].get('neighbourhood_group') or 'Cape Town Metro' for feat in geo_data['features']]
        df_nh = pd.DataFrame({
            'neighbourhood': wards,
            'neighbourhood_group': groups
        }).drop_duplicates()

        df_nh.to_parquet(out_path_geojson, index = False)

        print(f"-> Đã trích xuất {len(df_nh)} phường vào: {out_path_geojson}")

        #Lọc các bảng listing, review, calendar, handle_label, llm_label
        listing_path = snapshot_silver_path / 'listing.parquet'
        listing = pd.read_parquet(listing_path)
        df_listing = clean_listing_df(listing,snapshot)
        df_listing.to_parquet(snapshot_gold_path / 'listing.parquet', index = False)

        review_path = snapshot_silver_path / 'review.parquet'
        review = pd.read_parquet(review_path)
        df_review = clean_reviews_df(review,snapshot, 'reviews')
        df_review.to_parquet(snapshot_gold_path / 'review.parquet', index = False)

        calendar_path = snapshot_silver_path / 'calendar.parquet'
        calendar = pd.read_parquet(calendar_path)
        df_calendar = clean_calendar_df(calendar, snapshot)
        df_calendar.to_parquet(snapshot_gold_path / 'calendar.parquet', index = False)

        llm_label_path = snapshot_silver_path / 'llm_label.csv'
        llm_label = pd.read_csv(llm_label_path)
        df_llm_label = clean_reviews_df(llm_label, snapshot, 'llm_label')
        df_llm_label.to_csv(snapshot_gold_path / 'llm_label.csv', encoding = 'utf-8-sig', index = False)

        handle_label_path = snapshot_silver_path / 'handle_label.csv'
        handle_label = pd.read_csv(handle_label_path)
        df_handle_label = clean_reviews_df(handle_label, snapshot, 'handle_label')
        df_handle_label.to_csv(snapshot_gold_path / 'handle_label.csv', encoding = 'utf-8-sig', index = False)

def main(config):
    
    print("Lọc dữ liệu theo Excel hướng dẫn...")
    load_silver_file(config)

    print("Làm sạch dữ liệu...")
    clean_data(config)
    
if __name__ == '__main__':

    config_path = "configs/city.yaml"
    with open(config_path, 'r', encoding='utf-8') as file:
        config = yaml.safe_load(file)
    main(config)

