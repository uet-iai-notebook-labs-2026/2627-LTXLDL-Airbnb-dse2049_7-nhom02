import pandas as pd
import numpy as np
import yaml
import os
import argparse
import logging
from pathlib import Path
from dotenv import load_dotenv
from src.llm import llmMain as llm_data
from src.download import main as download_data
from src.qa import main as qa_data
from src.kpi import main as kpi_data
from src.viz import main as viz_data
from src.baseline import baselineMain as baseline_data
from src.evaluate import evaluateMain as evaluate_data

logger = logging.getLogger(__name__)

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
    parser.add_argument(
        "--skip-llm",
        action="store_true",
        help="Dùng nhãn từ cache, không gọi API Gemini",
    )

    # 2. Đọc tham số người dùng đã nhập, args.config chứa đường dẫn file
    args = parser.parse_args()
    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)-7s %(message)s",
    )
    logging.getLogger("matplotlib.category").setLevel(logging.WARNING)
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


    logger.info("[1/5 Tải dữ liệu] Bắt đầu kiểm tra dữ liệu thô")
    download_data(config)
    logger.info("[1/5 Tải dữ liệu] Đã kiểm tra dữ liệu thô")

    logger.info("[2/5 QA] Bắt đầu lọc và làm sạch dữ liệu")
    qa_data(config)
    logger.info("[2/5 QA] Đã xuất báo cáo kiểm tra chất lượng dữ liệu")

    load_dotenv()
    logger.info(
        "[3/5 LLM] %s",
        "Xuất nhãn từ cache" if args.skip_llm else "Bắt đầu gán nhãn đánh giá",
    )
    llm_paths = llm_data(config, cacheOnly=args.skip_llm)
    logger.debug(
        "[3/5 LLM] Các tệp đã ghi: %s",
        ", ".join(str(path) for path in llm_paths),
    )

    baseline_data()
    evaluate_data()

    logger.info("[4/5 KPI] Bắt đầu tính chỉ số")
    kpi_outputs = kpi_data(config)
    logger.info("[4/5 KPI] Đã xuất %d tệp CSV", len(kpi_outputs))

    logger.info("[5/5 Biểu đồ] Bắt đầu vẽ biểu đồ")
    saved_figures = viz_data(config)
    logger.info("[5/5 Biểu đồ] Đã lưu %d biểu đồ", len(saved_figures))

if __name__ == "__main__":
    main()
