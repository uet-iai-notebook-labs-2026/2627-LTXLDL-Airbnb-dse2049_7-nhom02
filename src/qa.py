import pandas as pd
import numpy as np
import yaml
from pathlib import Path
import os

def get_raw_file_path(directory, filename_prefix):
    """Tìm file .csv.gz hoặc .csv trong thư mục"""
    gz_path = Path(directory) / f"{filename_prefix}.csv.gz"
    csv_path = Path(directory) / f"{filename_prefix}.csv"
    if gz_path.exists():
        return gz_path
    elif csv_path.exists():
        return csv_path
    return None

# Cho lớp silver
def extract_guide_file(guide_file_path, dataset_code, cache_dir=None):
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
            return target_listing_df, target_review_df, golden_label_df, llm_label_df

    print(f"Đang đọc file hướng dẫn từ {guide_file_path}...")
    with pd.ExcelFile(guide_file_path) as xlsx:
        raw_listing_df = xlsx.parse('Listing')
        raw_review_df = xlsx.parse('Review')
    
    # Lọc dữ liệu theo mã dữ liệu, lớp, nhóm
    target_listing_df = raw_listing_df.loc[(raw_listing_df["Mã dữ liệu"] == dataset_code), ['listing_id', 'analysis_area']]
    target_review_df = raw_review_df.loc[(raw_review_df["Mã dữ liệu"] == dataset_code), ["review_id", "listing_id", "Mẫu LLM", "Nhãn tay"]]
    golden_label_df = target_review_df.loc[target_review_df['Nhãn tay'] == 'x', ['review_id', 'listing_id', 'Nhãn tay']].copy()
    llm_label_df = target_review_df.loc[target_review_df['Mẫu LLM'] == 'x', ['review_id', 'listing_id', 'Mẫu LLM']].copy()
    
    golden_label_df = golden_label_df.rename(columns={'Nhãn tay': 'label'})
    llm_label_df = llm_label_df.rename(columns={'Mẫu LLM': 'prompt'})
    
    if cache_dir:
        target_listing_df.to_csv(t_listing_path, index=False)
        target_review_df.to_csv(t_review_path, index=False)
        golden_label_df.to_csv(g_label_path, index=False)
        llm_label_df.to_csv(l_label_path, index=False)
        print("Đã lưu dữ liệu guide vào cache.")

    return target_listing_df, target_review_df, golden_label_df, llm_label_df

def filter_snapshot_data(raw_data_dir, target_listing_df, target_review_df, golden_label_df, llm_label_df):
    valid_listing_id = set(target_listing_df['listing_id'])
    valid_review_id = set(target_review_df['review_id'])
    valid_label_id = set(golden_label_df['review_id'])
    valid_llm_id = set(llm_label_df['review_id'])
    
    # Đọc file listings.csv.gz và lọc dữ liệu
    listing_path = Path(raw_data_dir) / "listings.csv.gz"
    if listing_path.exists():
        df_listing = pd.read_csv(listing_path)
        df_listing = df_listing.loc[df_listing['id'].isin(valid_listing_id)]
        df_listing = df_listing.merge(target_listing_df[['listing_id', 'analysis_area']], 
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

    return df_listing, df_calendar, df_review, df_handle_label, df_llm

def main():
    config_path = "configs/cape-town.yaml"
    with open(config_path, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)
    dataset_code = config['dataset_code']
    guide_file_path = config['guide_file']
    data_root = config['data_root']
    data_processed = config['data_processed']
    snapshots = config['snapshots']

    output_path = Path(data_processed) / 'silver'
    output_path.mkdir(parents=True, exist_ok=True)

    # chuẩn bị dữ liệu guide
    cache_dir = output_path / "guide"
    target_listing_df, target_review_df, golden_label_df, llm_label_df = extract_guide_file(
        guide_file_path, dataset_code, cache_dir=cache_dir
    )

    # lọc dữ liệu cho từng snapshot
    for snapshot in snapshots:
        snapshot_file_path = Path(output_path) / snapshot
        snapshot_file_path.mkdir(parents=True, exist_ok=True)
        raw_data_dir = Path(data_root) / snapshot
        print(f"\n==============================")
        print(f"Xử lý snapshot: {snapshot}")
        print(f"Thư mục raw: {raw_data_dir}")
        print(f"Thư mục xuất silver: {snapshot_file_path}")

        df_listing, df_calendar, df_review, df_handle_label, df_llm = filter_snapshot_data(
            raw_data_dir, target_listing_df, target_review_df, golden_label_df, llm_label_df
        )

        df_listing.to_csv(snapshot_file_path / 'listing.csv', index=False)
        print(f"Đã lưu df_listing ({len(df_listing)} dòng) vào {snapshot_file_path / 'listing.csv'}")
        df_calendar.to_csv(snapshot_file_path / 'calendar.csv', index=False)
        print(f"Đã lưu df_calendar ({len(df_calendar)} dòng) vào {snapshot_file_path / 'calendar.csv'}")
        df_review.to_csv(snapshot_file_path / 'review.csv', index=False)
        print(f"Đã lưu df_review ({len(df_review)} dòng) vào {snapshot_file_path / 'review.csv'}")
        df_handle_label.to_csv(snapshot_file_path / 'handle_label.csv', index=False)
        print(f"Đã lưu df_handle_label ({len(df_handle_label)} dòng) vào {snapshot_file_path / 'handle_label.csv'}")
        df_llm.to_csv(snapshot_file_path / 'llm_label.csv', index=False)
        print(f"Đã lưu df_llm ({len(df_llm)} dòng) vào {snapshot_file_path / 'llm_label.csv'}")

if __name__ == "__main__":
    main()
