import tarfile
import pandas as pd
import numpy as np
import yaml
from pathlib import Path
import os

def extract_data(file_path):
    """
    extract data from a CSV file and return a pandas DataFrame.
    
    Parameters:
    file_path (str): The path to the CSV file.
    
    Returns:
    pd.DataFrame: The loaded data as a DataFrame.
    """
    try:
        data = pd.read_csv(file_path)
        print(f"Data loaded successfully from {file_path}")
        return data
    except Exception as e:
        print(f"Error loading data from {file_path}: {e}")
        return pd.DataFrame() 

# Cho lớp silver
def extract_guide_file(guide_file_path, dataset_code, output_path):
    out_path = Path(output_path)
    out_path.mkdir(parents = True, exist_ok = True)

    listing_path = out_path / "listing.csv"
    review_path = out_path / "review.csv"
    golden_label_df_path = out_path / "golden_label_df.csv"

    if os.path.exists(listing_path) & os.path.exists(review_path):
        listing_df = pd.read_csv(listing_path)
        review_df = pd.read_csv(review_path)
        return listing_df, review_df
 
    with pd.ExcelFile(guide_file_path) as xlsx:
        raw_listing_df = xlsx.parse('Listing')
        raw_review_df = xlsx.parse('Review')
    
    #lọc dữ liệu theo mã dữ liệu, lớp, nhóm
    target_listing_df = raw_listing_df.loc[(raw_listing_df["Mã dữ liệu"] == dataset_code), ['listing_id', 'analysis_area']]
    target_review_df = raw_review_df.loc[(raw_review_df["Mã dữ liệu"] == dataset_code), ["review_id", "listing_id", "Mẫu LLM", "Nhãn tay"]]
    golden_label_df = target_review_df.loc[target_review_df['Nhãn tay'] == 'x', ['review_id', 'listing_id', 'Nhãn tay']]
    llm_label_df = target_review_df.loc[target_review_df['Mẫu LLM'] != 'x', ['review_id', 'listing_id', 'Mẫu LLM']]
    
    golden_label_df = golden_label_df.rename({'Nhãn tay' : 'label'})
    llm_label_df = llm_label_df.rename({'Mẫu LLM' : 'prompt'})
    
    return target_listing_df, target_review_df, golden_label_df, llm_label_df

def filter_snapshot_data(raw_data_dir, target_listing_df, target_review_df, golden_label_df, llm_label_df):
    valid_listing_id = set(target_listing_df['listing_id'])
    valid_review_id = set(target_review_df['review_id'])
    valid_label_id = set(golden_label_df['review_id'])
    valid_llm_id = set(llm_label_df['review_id'])
    
    # Đọc file listing và lọc dữ liệu
    listing_path = Path(raw_data_dir) / "listings.csv"
    if os.path.exists(listing_path):
        df_listing = pd.read_csv(listing_path)
        df_listing = df_listing.loc[df_listing['id'].isin(valid_listing_id)]
        df_listing = df_listing.merge(target_listing_df[['listing_id', 'analysis_area']], 
                                      left_on = 'id', 
                                      right_on = 'listing_id',
                                      how = 'left').drop(columns = 'listing_id')
    else:
        df_listing = pd.DataFrame()
    
    # Đọc file calender và lọc dữ liệu
    calendar_path = Path(raw_data_dir) / 'calendar.csv'
    if os.path.exists(calendar_path):
        df_calendar = pd.read_csv(calendar_path)
        df_calendar = df_calendar.loc[df_calendar['listing_id'].isin(valid_listing_id)]
    else:
        df_calendar = pd.DataFrame()

    # Đọc file review và lọc dữ liệu
    review_path = Path(raw_data_dir) / 'reviews.csv'
    if os.path.exists(review_path):
        df_review = pd.read_csv(review_path)
        df_review = df_review.loc[df_review['id'].isin(valid_review_id)]
    else:
        df_review = pd.DataFrame()

    # Đọc file review và lọc label handle
    handle_label_path = Path(raw_data_dir) / 'reviews.csv'
    if os.path.exists(handle_label_path):
        df_handle_label = pd.read_csv(handle_label_path)
        df_handle_label = df_handle_label.loc[df_handle_label['id'].isin(valid_label_id)]
    else:
        df_handle_label = pd.DataFrame()

    # Đọc file review và lọc llm
    llm_path = Path(raw_data_dir) / 'reviews.csv'
    if os.path.exists(llm_path):
        df_llm = pd.read_csv(llm_path)
        df_llm = df_llm.loc[df_llm['id'].isin(valid_llm_id)]
    else:
        df_llm = pd.DataFrame()

    return df_listing, df_calendar, df_review, df_handle_label, df_llm

def main():

    config_path = "configs/cape-town.yaml"
    with open(config_path, 'r', encoding = 'utf-8') as f:
        config = yaml.safe_load(f)
    dataset_code = config['dataset_code']
    guide_file_path = config['guide_file']
    data_root = config['data_root']
    data_processed = config['data_processed']
    snapshots = config['snapshots']

    # Bước 1: chuẩn bị dữ liệu guide
    # Trả về:
    # - target_listing_df: chứa listing_id, analysis_area
    # - target_review_df: chứa review_id, listing_id, Mẫu LLM, Nhãn tay
    output_path = Path(data_processed) / 'silver'
    for snapshot in snapshots:
        snapshot_file_path = Path(output_path) / snapshot
        raw_data_dir = Path(data_root) / snapshot
        print(snapshot_file_path)
        print(raw_data_dir)
        target_listing_df, target_review_df, golden_label_df, llm_label_df = extract_guide_file(guide_file_path, dataset_code, snapshot_file_path)
        df_listing, df_calendar, df_review, df_handle_label, df_llm = filter_snapshot_data(raw_data_dir, target_listing_df, target_review_df, golden_label_df, llm_label_df)

        df_listing.to_csv(snapshot_file_path / 'listing.csv', index = False)
        print(f"Đã lưu df_listing ({len(df_listing)} dòng) vào {snapshot_file_path / 'listing.csv'}")
        df_calendar.to_csv(snapshot_file_path / 'calendar.csv', index = False)
        print(f"Đã lưu df_calendar ({len(df_calendar)} dòng) vào {snapshot_file_path / 'calendar.csv'}")
        df_review.to_csv(snapshot_file_path / 'review.csv', index = False)
        print(f"Đã lưu df_review ({len(df_review)} dòng) vào {snapshot_file_path / 'review.csv'}")
        df_handle_label.to_csv(snapshot_file_path / 'handle_label.csv', index = False)
        print(f"Đã lưu df_handle_label ({len(df_handle_label)} dòng) vào {snapshot_file_path / 'df_handle_label.csv'}")
        df_llm.to_csv(snapshot_file_path / 'llm_label.csv', index = False)
        print(f"Đã lưu df_llm ({len(df_llm)} dòng) vào {snapshot_file_path / 'df_llm.csv'}")
        

if __name__ == "__main__":
    main()
