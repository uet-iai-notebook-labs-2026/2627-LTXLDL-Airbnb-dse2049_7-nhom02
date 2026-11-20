import os
import requests
import yaml
import pandas as pd
from pathlib import Path


def download_file(url: str, file_path: Path) -> None:
    """
    Tải file từ URL về đường dẫn chỉ định dưới dạng stream để tiết kiệm bộ nhớ.

    Chức năng:
        - Kiểm tra nếu file đã tồn tại trên đĩa thì bỏ qua, tránh tải trùng.
        - Gửi HTTP GET request với cơ chế stream (chunk_size = 8192 bytes).

    Tham số:
        url (str): Đường dẫn URL nguồn cần tải.
        file_path (Path): Đường dẫn file đích trên máy cục bộ để ghi dữ liệu.

    Trả về:
        None (File được ghi trực tiếp xuống đĩa cứng).
    """
    if os.path.exists(file_path):
        print(f"{file_path} đã tồn tại")    
        return
    
    try:
        #Gửi yêu cầu lấy dữ liệu tới http
        response = requests.get(url, stream = True)
        response.raise_for_status()
        
        with open(file_path, 'wb') as f:
            for chunk in response.iter_content(chunk_size = 8194):
                f.write(chunk)
        print(f"Tải thành công {file_path}")

    except Exception as e:
        print(f"Lỗi tải {file_path}: {e}")
        raise


def main(config):
    #Load file config
    print("==================================================")

    base_url = config['base_url']
    snapshots = config['snapshots']
    file_names = config['download_files']
    data_root = config['data_root']

    for snapshot in snapshots:
        # Tạo địa chỉ folder snapshot và các thư mục con cần thiết
        snapshot_dir = Path(data_root, snapshot)
        snapshot_dir.mkdir(parents=True, exist_ok=True)
        (snapshot_dir / 'visualisations').mkdir(parents=True, exist_ok=True)

        for name in file_names:
            file_path = snapshot_dir / name
            if 'visualisations' in name:
                sub_path = name
            else:
                sub_path = f"data/{name}"       
            file_url = f"{base_url}{snapshot}/{sub_path}"
            download_file(file_url, file_path)
        
    print("==================================================")

    # Tải guide file
    print("Đang tải guide_file...")
    guide_file_path = Path(config['guide_file_path'])
    guide_file_url = config['guide_file_url']
    download_file(guide_file_url, guide_file_path)
    print("File hướng dẫn đã sẵn sàng.")
    print("==================================================")

if __name__ == "__main__":
    config_path = "configs/city.yaml"
    with open(config_path, 'r', encoding='utf-8') as file:
        config = yaml.safe_load(file)
    main(config)
