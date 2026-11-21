import tempfile
import time

import requests
import yaml
from pathlib import Path


def download_file(url: str, file_path: Path) -> None:
    """
    Tải một file qua HTTP và lưu vào đường dẫn chỉ định.

    Dữ liệu được ghi từng phần vào file tạm để tiết kiệm bộ nhớ.
    Khi tải hoàn tất và file tạm đã đóng, đổi tên file tạm thành
    file đích. Nếu lượt tải thất bại, file tạm được xóa.

    Hàm bỏ qua file đích đã tồn tại. Hàm chưa kiểm tra tính toàn vẹn
    của những file được tải từ các lần chạy trước.

    Khi gặp lỗi mạng hoặc một số lỗi HTTP tạm thời, thử lại tối đa
    3 lần tính cả lần tải đầu tiên. Thời gian chờ giữa các lần thử
    lần lượt là 1 giây và 2 giây.

    Tham số
    -------
    url : str
        URL trực tiếp của file cần tải.
    file_path : Path
        Đường dẫn lưu file đích. Tự tạo thư mục cha nếu chưa có.

    Kết quả
    -------
    None
        File được lưu trực tiếp xuống ổ đĩa.

    Ngoại lệ
    --------
    requests.RequestException
        Lỗi HTTP không thuộc nhóm được thử lại, hoặc lỗi tải vẫn
        tiếp diễn sau khi đã hết số lần thử.
    OSError
        Lỗi thao tác với hệ thống file, chẳng hạn thiếu quyền ghi,
        hết dung lượng hoặc không thể đổi tên file.
    """
    file_path = Path(file_path)
    file_path.parent.mkdir(parents=True, exist_ok=True)

    # Bỏ qua file đích đã có để tránh tải lại ở mỗi lần chạy pipeline.
    if file_path.is_file():
        print(f"{file_path} đã tồn tại")
        return

    max_attempts = 3

    # Các mã HTTP có thể xuất hiện do quá tải, giới hạn yêu cầu
    # hoặc sự cố tạm thời từ máy chủ.
    retry_statuses = {408, 429, 500, 502, 503, 504}

    for attempt in range(1, max_attempts + 1):
        # Chưa có file tạm nếu lỗi xảy ra ngay khi kết nối HTTP.
        temp_path = None

        try:
            # Tự đóng response khi kết thúc hoặc khi phát sinh lỗi.
            # Chờ kết nối tối đa 10 giây.
            # Chờ dữ liệu từ máy chủ tối đa 60 giây giữa các lần đọc.
            with requests.get(
                url,
                stream=True,
                timeout=(10, 60),
            ) as response:
                # Phát sinh HTTPError nếu máy chủ trả về mã lỗi.
                response.raise_for_status()

                # Tạo file tạm có tên riêng trong cùng thư mục đích.
                # delete=False cho phép đóng file rồi mới đổi tên,
                # phù hợp với cách Windows quản lý file đang mở.
                with tempfile.NamedTemporaryFile(
                    mode="wb",
                    dir=file_path.parent,
                    prefix=f"{file_path.name}.",
                    suffix=".part",
                    delete=False,
                ) as output:
                    temp_path = Path(output.name)

                    # Đọc và ghi từng khối dữ liệu, tránh đưa toàn bộ
                    # file calendar hoặc reviews vào bộ nhớ.
                    for chunk in response.iter_content(chunk_size=8192):
                        output.write(chunk)

            # Chỉ tạo file đích sau khi tải xong và đóng file tạm.
            temp_path.replace(file_path)
            print(f"Tải thành công {file_path}")
            return

        except requests.RequestException as error:
            # Lỗi kết nối có thể chưa nhận được response từ máy chủ.
            status = (
                error.response.status_code
                if error.response is not None
                else None
            )

            # Dừng ngay với lỗi HTTP ngoài nhóm được thử lại,
            # chẳng hạn 404 khi URL không tồn tại.
            if status is not None and status not in retry_statuses:
                raise

            # Truyền lỗi ra ngoài để pipeline dừng khi đã hết lượt thử.
            if attempt == max_attempts:
                raise
            print(
                f"Tải {file_path} thất bại ở lần {attempt}: {error}. "
                "Sẽ thử lại."
            )

            # Chờ 1 giây sau lần đầu và 2 giây sau lần thứ hai.
            time.sleep(2 ** (attempt - 1))

        finally:
            # Luôn dọn file tạm khi kết thúc lượt thử.
            # Nếu đã đổi tên thành công, đường dẫn tạm không còn tồn tại.
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)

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
