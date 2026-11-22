from __future__ import annotations

from pathlib import Path
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score

PROJECT_ROOT = Path(__file__).resolve().parent.parent

GOLD_LABELS_PATH = PROJECT_ROOT / "data" / "samples" / "gold_labels.csv"
BASELINE_PATH    = PROJECT_ROOT / "data" / "processed" / "baseline_labels.csv"
GOLD_DIR         = PROJECT_ROOT / "data" / "processed" / "gold"
REPORT_PATH      = PROJECT_ROOT / "reports" / "evaluate_report.csv"
ERRORS_PATH      = PROJECT_ROOT / "reports" / "evaluate_errors.csv"

VALID_SENTIMENTS = {"good", "bad", "neutral"}

# Tham số ước tính chi phí Gemini
TOTAL_CITY_REVIEWS       = 664_377
GEMINI_INPUT_PRICE_1M    = 0.075  # USD / 1M token input
GEMINI_OUTPUT_PRICE_1M   = 0.300  # USD / 1M token output
PROMPT_OVERHEAD_TOKENS   = 400    # Token cho prompt + taxonomy
OUTPUT_TOKENS_PER_REVIEW = 60     # Token kết quả JSON
WORDS_TO_TOKENS          = 1.3    # 1 từ tiếng Anh ≈ 1.3 token
VND_PER_USD              = 25_000

#Tải nhãn tay
def load_gold_labels(path: Path = GOLD_LABELS_PATH) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Không tìm thấy file nhãn tay: {path}")

    df = pd.read_csv(path, encoding="utf-8-sig", dtype={"review_id": str})
    df["true_sentiment"] = df["true_sentiment"].str.strip().str.lower()
    df = df[df["true_sentiment"].isin(VALID_SENTIMENTS)].copy()
    return df

#Tải kết quả Baseline
def load_baseline_predictions(gold_df: pd.DataFrame, path: Path = BASELINE_PATH) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Không tìm thấy file baseline: {path}")

    df = pd.read_csv(path, dtype={"id": str, "review_id": str})
    df["_key"] = df["review_id"].astype(str).str.strip() if "review_id" in df.columns else df["id"].astype(str).str.strip()

    gold_ids = set(gold_df["review_id"].astype(str).str.strip())
    matched = df[df["_key"].isin(gold_ids)].copy()
    return matched

#Tải kết quả LLM từ thư mục Gold chính thức
def load_llm_predictions(gold_df: pd.DataFrame, gold_dir: Path = GOLD_DIR) -> pd.DataFrame | None:
    if not gold_dir.exists():
        return None

    frames = []
    llm_col = None

    for snap_dir in sorted(gold_dir.iterdir()):
        if not snap_dir.is_dir():
            continue
        p = snap_dir / "llm_label.csv"
        if not p.exists():
            continue

        df = pd.read_csv(p, dtype={"id": str, "review_id": str})
        sent_cols = [c for c in df.columns if "sentiment" in c.lower() and c != "comments"]
        if sent_cols:
            llm_col = sent_cols[0]
            frames.append(df)

    if not frames or llm_col is None:
        return None

    df_llm = pd.concat(frames, ignore_index=True)
    df_llm["_key"] = df_llm["review_id"].astype(str).str.strip() if "review_id" in df_llm.columns else df_llm["id"].astype(str).str.strip()

    gold_ids = set(gold_df["review_id"].astype(str).str.strip())
    matched = df_llm[df_llm["_key"].isin(gold_ids)].drop_duplicates("_key").copy()
    matched["llm_sentiment"] = matched[llm_col].str.strip().str.lower()
    return matched

#Tính Accuracy và F1
def compute_metrics(y_true: pd.Series, y_pred: pd.Series, method_name: str) -> dict:
    labels = sorted(VALID_SENTIMENTS)
    acc = accuracy_score(y_true, y_pred)
    f1 = f1_score(y_true, y_pred, labels=labels, average="macro", zero_division=0)

    return {
        "method": method_name,
        "accuracy": round(acc, 4),
        "f1_score": round(f1, 4),
        "n_samples": len(y_true),
    }

#Phân tích lỗi
def error_analysis(merged: pd.DataFrame, true_col: str, pred_col: str, method_name: str) -> pd.DataFrame:
    errors = merged[merged[true_col] != merged[pred_col]].copy()
    errors = errors[["review_id", "comments", true_col, pred_col]].rename(
        columns={true_col: "true_sentiment", pred_col: "pred_sentiment"}
    )
    errors["method"] = method_name
    return errors

#Ước tính chi phí API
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
    gold_df = load_gold_labels()
    gold_df["review_id"] = gold_df["review_id"].astype(str).str.strip()

    errors_list = []
    base_metrics = None
    llm_metrics  = None

    #Đánh giá Baseline
    baseline_df = load_baseline_predictions(gold_df)
    merged_base = gold_df.merge(
        baseline_df[["_key", "baseline_sentiment"]],
        left_on="review_id",
        right_on="_key",
        how="inner",
    )
    merged_base["baseline_sentiment"] = merged_base["baseline_sentiment"].str.strip().str.lower()

    base_metrics = compute_metrics(
        merged_base["true_sentiment"],
        merged_base["baseline_sentiment"],
        "Baseline (Keyword Matching)",
    )
    base_errors = error_analysis(
        merged_base,
        true_col="true_sentiment",
        pred_col="baseline_sentiment",
        method_name="Baseline",
    )
    errors_list.append(base_errors)

    #Đánh giá LLM
    llm_df = load_llm_predictions(gold_df)
    llm_errors_count = 0
    if llm_df is not None:
        merged_llm = gold_df.merge(
            llm_df[["_key", "llm_sentiment"]],
            left_on="review_id",
            right_on="_key",
            how="inner",
        )
        merged_llm = merged_llm.dropna(subset=["llm_sentiment"])
        merged_llm = merged_llm[merged_llm["llm_sentiment"].isin(VALID_SENTIMENTS)].copy()
        if not merged_llm.empty:
            llm_metrics = compute_metrics(
                merged_llm["true_sentiment"],
                merged_llm["llm_sentiment"],
                "LLM (Gemini)",
            )
            llm_errors = error_analysis(
                merged_llm,
                true_col="true_sentiment",
                pred_col="llm_sentiment",
                method_name="LLM",
            )
            llm_errors_count = len(llm_errors)
            errors_list.append(llm_errors)

    #Ước tính chi phí
    cost_info = estimate_cost(gold_df["comments"])

    #Tổng hợp evaluate_report
    report_rows = [
        {
            "Phương pháp": "Baseline (Keyword Matching)",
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

    print(f"Đã lưu kết quả đánh giá vào: {REPORT_PATH}")


if __name__ == "__main__":
    evaluateMain()