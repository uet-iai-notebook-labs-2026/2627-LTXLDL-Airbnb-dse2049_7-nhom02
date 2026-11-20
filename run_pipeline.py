import pandas as pd
import numpy as np
import yaml
import os
import argparse
from pathlib import Path

from src.download import main as download_data
from src.qa import main as qa_data
from src.kpi import main as kpi_data
from src.viz import main as viz_data

def main():
    # 1. Khai báo tham số được nhận từ terminal
    parser = argparse.ArgumentParser(
        description="Chạy pipeline phân tích dữ liệu Airbnb"
    )
    parser.add_argument(
        "--config",
        required=True,
        help="Đường dẫn đến file cấu hình YAML",
    )

    # 2. Đọc tham số người dùng đã nhập, args.config chứa đường dẫn file
    args = parser.parse_args()
    config_path = Path(args.config)

    # 3. Kiểm tra đường dẫn trước khi mở file
    if not config_path.is_file():
        parser.error(f"Không tìm thấy file cấu hình: {config_path}")

    # 4. Đọc YAML và báo lỗi nếu không đọc được
    try:
        with config_path.open("r", encoding="utf-8") as file:
            config = yaml.safe_load(file)
    except (OSError, UnicodeError, yaml.YAMLError) as error:
        parser.error(f"Không thể đọc file cấu hình: {error}")

    # 5. Kiểm tra cấu trúc và các thông tin cần in
    if not isinstance(config, dict):
        parser.error("Nội dung cấu hình phải là các cặp khóa và giá trị.")


    # Download và làm sạch data (download.py)
    print("Kiểm tra và tải dữ liệu thô...")
    download_data(config)
    
    # Lọc và làm sạch (qa.py)
    qa_data(config)

    # Tính và xuất KPI (kpi.py)
    print("Tính toán các chỉ số KPI")
    kpi_data(config)

    # viz
    print("Vẽ biểu đồ tự động")
    viz_data(config)

    print("ĐÃ CHẠY XONG BƯỚC DOWNLOAD VÀ LÀM SẠCH.")


if __name__ == "__main__":
    main()