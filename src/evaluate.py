from __future__ import annotations

from pathlib import Path
import pandas as pd
import logging
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score, precision_score, recall_score

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent

# 3 bảng dữ liệu đầu vào đều nằm trong data/processed
PROCESSED_DIR     = PROJECT_ROOT / "data" / "processed"
HANDLE_LABEL_PATH = PROCESSED_DIR / "handle_label.csv"
BASELINE_PATH     = PROCESSED_DIR / "baseline_labels.csv"
LLM_LABEL_PATH    = PROCESSED_DIR / "llm_labels.csv"

# Báo cáo đầu ra
REPORT_PATH = PROJECT_ROOT / "reports" / "evaluate_report.csv"
ERRORS_PATH = PROJECT_ROOT / "reports" / "evaluate_errors.csv"

VALID_SENTIMENTS = {"good", "bad", "neutral"}

# Tham số ước tính chi phí Gemini
TOTAL_CITY_REVIEWS       = 664_377
GEMINI_INPUT_PRICE_1M    = 0.075  # USD / 1M token input
GEMINI_OUTPUT_PRICE_1M   = 0.300  # USD / 1M token output
PROMPT_OVERHEAD_TOKENS   = 400    # Token cho prompt + taxonomy
OUTPUT_TOKENS_PER_REVIEW = 60     # Token kết quả JSON
WORDS_TO_TOKENS          = 1.3    # 1 từ tiếng Anh ≈ 1.3 token
VND_PER_USD              = 25_000


# Hàm xử lý lấy sentiment từ cột flags của handle_label
def extract_handle_sentiment(flags: str) -> str | None:
    if not isinstance(flags, str):
        return None
    for part in flags.split(","):
        clean = part.strip().lower()
        if clean in VALID_SENTIMENTS:
            return clean
    return None


# 1. Tải nhãn tay từ data/processed/handle_label.csv -> trả về cột sentiment
def load_handle_labels(path: Path = HANDLE_LABEL_PATH) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Không tìm thấy file nhãn tay: {path}")

    df = pd.read_csv(path, encoding="utf-8-sig")
    raw_id = df["review_id"] if "review_id" in df.columns else df["id"]
    df["review_id"] = pd.to_numeric(raw_id, errors="coerce").astype("Int64")
    df["sentiment"] = df["flags"].apply(extract_handle_sentiment)

    df = df[df["sentiment"].isin(VALID_SENTIMENTS)].dropna(subset=["review_id"]).drop_duplicates("review_id").copy()
    return df


# 2. Tải kết quả Baseline từ data/processed/baseline_labels.csv -> trả về cột sentiment
def load_baseline_predictions(path: Path = BASELINE_PATH) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Không tìm thấy file baseline: {path}")

    df = pd.read_csv(path)
    raw_id = df["review_id"] if "review_id" in df.columns else df["id"]
    df["review_id"] = pd.to_numeric(raw_id, errors="coerce").astype("Int64")
    col = "baseline_sentiment" if "baseline_sentiment" in df.columns else "sentiment"
    df["sentiment"] = df[col].astype(str).str.strip().str.lower()
    return df[["review_id", "sentiment"]].dropna(subset=["review_id"]).drop_duplicates("review_id").copy()


# 3. Tải kết quả LLM từ data/processed/llm_labels.csv -> trả về cột sentiment
def load_llm_predictions(path: Path = LLM_LABEL_PATH) -> pd.DataFrame | None:
    if not path.exists():
        logger.warning("[Evaluate] Thiếu tệp dự đoán LLM %s", path)
        return None

    df_llm = pd.read_csv(path)
    if "sentiment" not in df_llm.columns:
        logger.warning("[Evaluate] Thiếu cột sentiment trong %s", path)
        return None

    raw_id = df_llm["review_id"] if "review_id" in df_llm.columns else df_llm["id"]
    df_llm["review_id"] = pd.to_numeric(raw_id, errors="coerce").astype("Int64")
    df_llm["sentiment"] = df_llm["sentiment"].astype(str).str.strip().str.lower()
    return df_llm[["review_id", "sentiment"]].dropna(subset=["review_id"]).drop_duplicates("review_id").copy()


# Tính Accuracy và F1
def compute_metrics(y_true: pd.Series, y_pred: pd.Series, method_name: str) -> dict:
    labels = sorted(VALID_SENTIMENTS)
    prec = precision_score(y_true, y_pred, labels=labels, average="macro", zero_division=0)
    rec = recall_score(y_true, y_pred, labels=labels, average="macro", zero_division=0)
    acc = accuracy_score(y_true, y_pred)
    f1 = f1_score(y_true, y_pred, labels=labels, average="macro", zero_division=0)

    return {
        "method": method_name,
        "precision": round(prec, 4),
        "recall": round(rec, 4),
        "accuracy": round(acc, 4),
        "f1_score": round(f1, 4),
        "n_samples": len(y_true),
    }


# Phân tích lỗi
def error_analysis(merged: pd.DataFrame, handle_col: str, pred_col: str, method_name: str) -> pd.DataFrame:
    errors = merged[merged[handle_col] != merged[pred_col]].copy()
    comment_col = "comments" if "comments" in errors.columns else "comments_x"
    errors = errors[["review_id", comment_col, handle_col, pred_col]].rename(
        columns={comment_col: "comments", handle_col: "handle_sentiment", pred_col: "pred_sentiment"}
    )
    errors["method"] = method_name
    return errors


# Ước tính chi phí API
def estimate_cost(comments: pd.Series, total_reviews: int = TOTAL_CITY_REVIEWS) -> dict:
    avg_words = comments.dropna().apply(lambda x: len(str(x).split())).mean()

    input_tokens_per_review = (avg_words * WORDS_TO_TOKENS) + PROMPT_OVERHEAD_TOKENS
    total_input_tokens = total_reviews * input_tokens_per_review
    total_output_tokens = total_reviews * OUTPUT_TOKENS_PER_REVIEW

    cost_input = (total_input_tokens / 1_000_000) * GEMINI_INPUT_PRICE_1M
    cost_output = (total_output_tokens / 1_000_000) * GEMINI_OUTPUT_PRICE_1M
    cost_total = cost_input + cost_output

    return {
        "avg_words_per_review": round(avg_words, 2),
        "total_city_reviews": total_reviews,
        "cost_1_snapshot_usd": round(cost_total, 2),
        "cost_1_snapshot_vnd": round(cost_total * VND_PER_USD, 0),
        "cost_4_snapshots_usd": round(cost_total * 4, 2),
        "cost_4_snapshots_vnd": round(cost_total * 4 * VND_PER_USD, 0),
    }


def evaluateMain() -> None:
    handle_df = load_handle_labels()
    errors_list = []
    base_metrics = None
    llm_metrics  = None

    # Đánh giá Baseline
    baseline_df = load_baseline_predictions()
    merged_base = handle_df.merge(
        baseline_df,
        on="review_id",
        suffixes=("_handle", "_pred"),
        how="inner",
    )
    base_metrics = compute_metrics(
        merged_base["sentiment_handle"],
        merged_base["sentiment_pred"],
        "Baseline (Keyword Matching)",
    )
    base_errors = error_analysis(
        merged_base,
        handle_col="sentiment_handle",
        pred_col="sentiment_pred",
        method_name="Baseline",
    )
    errors_list.append(base_errors)

    # Đánh giá LLM
    llm_df = load_llm_predictions()
    llm_errors_count = 0
    if llm_df is not None:
        merged_llm = handle_df.merge(
            llm_df,
            on="review_id",
            suffixes=("_handle", "_pred"),
            how="inner",
        )
        merged_llm = merged_llm.dropna(subset=["sentiment_pred"])
        merged_llm = merged_llm[merged_llm["sentiment_pred"].isin(VALID_SENTIMENTS)].copy()
        if not merged_llm.empty:
            llm_metrics = compute_metrics(
                merged_llm["sentiment_handle"],
                merged_llm["sentiment_pred"],
                "LLM (Gemini)",
            )
            llm_errors = error_analysis(
                merged_llm,
                handle_col="sentiment_handle",
                pred_col="sentiment_pred",
                method_name="LLM",
            )
            llm_errors_count = len(llm_errors)
            errors_list.append(llm_errors)

    if llm_metrics is None:
        logger.warning("[Evaluate] Không có mẫu LLM hợp lệ để chấm")
    # Ước tính chi phí
    comments_series = handle_df["comments"] if "comments" in handle_df.columns else pd.Series(dtype=str)
    cost_info = estimate_cost(comments_series)

    # Tổng hợp evaluate_report
    report_rows = [
        {
            "Phương pháp": "Baseline (Keyword Matching)",
            "Precision": base_metrics["precision"] if base_metrics else None,
            "Recall": base_metrics["recall"] if base_metrics else None,
            "Accuracy": base_metrics["accuracy"] if base_metrics else None,
            "F1-score": base_metrics["f1_score"] if base_metrics else None,
            "Số mẫu": base_metrics["n_samples"] if base_metrics else 0,
            "Số lỗi": len(base_errors),
            "Số từ TB/review": cost_info["avg_words_per_review"],
            "Chi phí 1 mốc (USD)": 0.0,
            "Chi phí 4 mốc (USD)": 0.0,
            "Chi phí 4 mốc (VND)": 0,
        },
        {
            "Phương pháp": "LLM (Gemini)",
            "Precision": llm_metrics["precision"] if llm_metrics else None,
            "Recall": llm_metrics["recall"] if llm_metrics else None,
            "Accuracy": llm_metrics["accuracy"] if llm_metrics else None,
            "F1-score": llm_metrics["f1_score"] if llm_metrics else None,
            "Số mẫu": llm_metrics["n_samples"] if llm_metrics else 0,
            "Số lỗi": llm_errors_count,
            "Số từ TB/review": cost_info["avg_words_per_review"],
            "Chi phí 1 mốc (USD)": cost_info["cost_1_snapshot_usd"],
            "Chi phí 4 mốc (USD)": cost_info["cost_4_snapshots_usd"],
            "Chi phí 4 mốc (VND)": cost_info["cost_4_snapshots_vnd"],
        },
    ]

    report_df = pd.DataFrame(report_rows)
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    report_df.to_csv(REPORT_PATH, index=False, encoding="utf-8-sig")

    if errors_list:
      
        pd.concat(errors_list, ignore_index=True).to_csv(ERRORS_PATH, index=False, encoding="utf-8-sig")
    logger.info(
        "[Evaluate] Baseline %d/%d mẫu · LLM %d/%d mẫu · Báo cáo %s",
        base_metrics["n_samples"] if base_metrics else 0,
        len(handle_df),
        llm_metrics["n_samples"] if llm_metrics else 0,
        len(handle_df),
        REPORT_PATH,
    )

if __name__ == "__main__":
    evaluateMain()
