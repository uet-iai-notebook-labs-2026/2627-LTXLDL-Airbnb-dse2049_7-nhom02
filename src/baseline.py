"""
baseline.py — Phương pháp đối chứng phân loại cảm xúc review KHÔNG dùng LLM.

Cách hoạt động:
  - Dùng từ khóa (keyword matching) để gắn nhãn sentiment và các khía cạnh
    cho mỗi review trong llm_label.csv.
  - Kết quả xuất ra: data/processed/baseline_labels.csv
  - File này được dùng bởi evaluate.py để so sánh với nhãn LLM và nhãn tay.

Phân cấp nhãn theo configs/city.yaml → llm.labels:
  sentiment          : good | bad | neutral          (bắt buộc)
  assets_state
    equipment        : equipped | inadequate          (tùy chọn)
    cleanliness      : clean | dirty                  (tùy chọn)
    other (multi)    : spacious, comfy, stylish, modern, in_construction
  accuracy
    description      : as_described | not_as_described (tùy chọn)
    availability     : unavailable                    (tùy chọn)
  checkin (multi)    : quick, simple, last_min_changes
  communication
    welcome          : welcomed                       (tùy chọn)
    responsiveness   : helpful | unresponsive         (tùy chọn)
  location
    transport        : convenient | need_vehicle      (tùy chọn)
    scenery          : beautiful                      (tùy chọn)
    noise_safety     : quiet_&_safe | loud            (tùy chọn)
"""

import re
from pathlib import Path

import pandas as pd


# ---------------------------------------------------------------------------
# Từ điển từ khoá cho từng nhãn
# Mỗi nhãn ánh xạ tới một danh sách regex pattern (không phân biệt hoa thường)
# ---------------------------------------------------------------------------
KEYWORDS: dict[str, list[str]] = {
    # --- Sentiment ---
    "good": [
        r"\bgreat\b", r"\bamazing\b", r"\bexcellent\b", r"\bwonderful\b",
        r"\bfantastic\b", r"\bperfect\b", r"\blove\b", r"\bloved\b",
        r"\bbeautiful\b", r"\blovely\b", r"\bawesome\b", r"\bcomfortabl\b",
        r"\bhighly recommend\b", r"\bwould recommend\b", r"\bdelightful\b",
        r"\bpleasant\b", r"\bcozy\b", r"\bcosy\b", r"\bwarm\b",
        r"\bthankful\b", r"\bgrateful\b", r"\benjoyed\b", r"\bsuperb\b",
    ],
    "bad": [
        r"\bterribl\b", r"\bhorribl\b", r"\bawful\b", r"\bworst\b",
        r"\bdisappoint\b", r"\bdisgusting\b", r"\bfrustrat\b",
        r"\bnever again\b", r"\bnot recommend\b", r"\bdo not recommend\b",
        r"\bwould not recommend\b", r"\bunacceptable\b", r"\babysmal\b",
        r"\bdreadful\b", r"\bnightmar\b", r"\bwaste\b",
    ],

    # --- Trang thiết bị ---
    "equipped": [
        r"\bwell.?equipped\b", r"\bfully equipped\b", r"\bequipped\b",
        r"\beverything (you|we) need\b", r"\ball amenities\b",
        r"\bstocked\b", r"\bwell.?stocked\b",
    ],
    "inadequate": [
        r"\binadequate\b", r"\blacking\b", r"\bno cutlery\b",
        r"\bno kitchen\b", r"\bdid(n.t| not) work\b", r"\bbroken\b",
        r"\bnot working\b", r"\bno wifi\b", r"\bno tv\b",
    ],

    # --- Vệ sinh ---
    "clean": [
        r"\bclean\b", r"\bspotless\b", r"\bimmaculate\b", r"\btidy\b",
        r"\bpristine\b",
    ],
    "dirty": [
        r"\bdirty\b", r"\bfilthy\b", r"\bsmelly\b", r"\bsmell\b",
        r"\bstain\b", r"\bunclean\b", r"\bdusty\b", r"\bmold\b",
    ],

    # --- Khía cạnh tài sản khác (multi_select) ---
    "spacious": [
        r"\bspacious\b", r"\broomy\b", r"\blarge\b", r"\bplenty of space\b",
    ],
    "comfy": [
        r"\bcomfy\b", r"\bcomfortabl\b", r"\bcozy\b", r"\bcosy\b",
        r"\brelaxing\b", r"\brestful\b",
    ],
    "stylish": [
        r"\bstylish\b", r"\bmodern decor\b", r"\bbeautifully decorated\b",
        r"\belegant\b", r"\bchic\b",
    ],
    "modern": [
        r"\bmodern\b", r"\bcontemporary\b", r"\bstate.of.the.art\b",
    ],
    "in_construction": [
        r"\bconstruction\b", r"\brenovation\b", r"\bbuild.*work\b",
        r"\bmaintenance work\b", r"\bpaint smell\b",
    ],

    # --- Độ chính xác mô tả ---
    "as_described": [
        r"\bas described\b", r"\bas advertised\b",
        r"\bjust as (in )?the (picture|photo|listing)\b",
        r"\bexactly (as|what) (described|expected)\b",
    ],
    "not_as_described": [
        r"\bnot as described\b", r"\bmisrepresent\b", r"\bnothing like\b",
        r"\bdeceptive\b", r"\bmisleading\b", r"\bfalse advertis\b",
    ],

    # --- Tình trạng có phòng ---
    "unavailable": [
        r"\bnot available\b", r"\bunavailable\b",
        r"\bcancell\b", r"\blast.minute cancel\b",
    ],

    # --- Check-in (multi_select) ---
    "quick": [
        r"\bquick check.?in\b", r"\bseamless check.?in\b",
        r"\bquick to respond\b", r"\bfast response\b",
    ],
    "simple": [
        r"\bsimple check.?in\b", r"\beasy check.?in\b",
        r"\bstraightforward\b", r"\bno hassle\b",
        r"\bsmooth (check.?in|arrival)\b",
    ],
    "last_min_changes": [
        r"\blast.?minute change\b", r"\blast.?minute notice\b",
        r"\bchanged at the last\b", r"\bshort notice\b",
    ],

    # --- Giao tiếp chủ nhà ---
    "welcomed": [
        r"\bwelcom\b", r"\bgreeted\b", r"\bhospitabl\b",
        r"\bwarm(ly)? (host|welcome|received)\b", r"\bfriendly host\b",
        r"\bmade us feel (at home|welcome)\b",
    ],
    "helpful": [
        r"\bhelpful\b", r"\bresponsive\b", r"\battentive\b",
        r"\balways (available|there|willing)\b",
        r"\bquickly (resolved|respond|helped)\b",
        r"\bgreat host\b", r"\bexcellent host\b", r"\bwonderful host\b",
    ],
    "unresponsive": [
        r"\bunresponsive\b", r"\bno response\b", r"\bdid(n.t| not) respond\b",
        r"\bhard to reach\b", r"\bignored\b", r"\bzero response\b",
    ],

    # --- Vị trí ---
    "convenient": [
        r"\bconvenient\b", r"\bcentral(ly)?\b", r"\bclose to\b",
        r"\bwithin walking\b", r"\bwalkable\b", r"\bgreat location\b",
        r"\beasily accessible\b",
    ],
    "need_vehicle": [
        r"\bneed (a )?(car|vehicle|transport)\b", r"\bneed vehicle\b",
        r"\bfar from\b", r"\bremote\b", r"\bnot walkable\b",
    ],
    "beautiful": [
        r"\bbeautiful (view|scenery|location|area)\b", r"\bstunning view\b",
        r"\bbreathtaking\b", r"\bgorgeou\b", r"\bpicturesque\b",
    ],
    "quiet_safe": [
        r"\bquiet\b", r"\bsafe\b", r"\bpeaceful\b", r"\btranquil\b",
        r"\bsecure\b", r"\bsafe neighbourhood\b",
    ],
    "loud": [
        r"\bnoisy\b", r"\bloud\b", r"\bdisturbing\b",
        r"\bparty\b", r"\balarm\b", r"\bbarking\b",
    ],
}

# Nhóm nhãn nhiều lựa chọn (multi_select) — cùng nhóm không loại trừ nhau
MULTI_SELECT_LABELS = {
    "assets_state_other": ["spacious", "comfy", "stylish", "modern", "in_construction"],
    "checkin": ["quick", "simple", "last_min_changes"],
}


# ---------------------------------------------------------------------------
# Hàm hỗ trợ
# ---------------------------------------------------------------------------

def _match(text: str, label: str) -> bool:
    """Trả về True nếu text chứa ít nhất 1 từ khoá của nhãn label."""
    return any(re.search(pat, text, flags=re.IGNORECASE) for pat in KEYWORDS.get(label, []))


def _pick(text: str, pos: str, neg: str | None, pos_out: str, neg_out: str | None) -> str | None:
    """
    Chọn 1 trong cặp nhãn loại trừ nhau.
    Ưu tiên nhãn tích cực nếu tìm thấy cả 2 cùng lúc.
    """
    if _match(text, pos):
        return pos_out
    if neg and _match(text, neg):
        return neg_out
    return None


def classify_sentiment(text: str) -> str:
    """
    Phân loại cảm xúc: good / bad / neutral.
      score = (số từ khoá tích cực) - (số từ khoá tiêu cực)
      score > 0  → good
      score < 0  → bad
      score = 0 và có từ khoá tích cực → good
      còn lại    → neutral
    """
    if len(text.strip()) < 10:
        return "neutral"

    pos = sum(1 for pat in KEYWORDS["good"] if re.search(pat, text, re.IGNORECASE))
    neg = sum(1 for pat in KEYWORDS["bad"]  if re.search(pat, text, re.IGNORECASE))

    if pos > neg:
        return "good"
    if neg > pos:
        return "bad"
    return "good" if pos > 0 else "neutral"


def classify_aspects(text: str) -> dict:
    """
    Phân loại tất cả khía cạnh cho một review.
    Trả về dict nhãn theo đúng cấu trúc llm.labels trong city.yaml.
    """
    return {
        "assets_state": {
            "equipment":   _pick(text, "equipped",      "inadequate",        "equipped",   "inadequate"),
            "cleanliness": _pick(text, "clean",          "dirty",             "clean",      "dirty"),
            "other":       [lb for lb in MULTI_SELECT_LABELS["assets_state_other"] if _match(text, lb)],
        },
        "accuracy": {
            "description":  _pick(text, "as_described", "not_as_described", "as described", "not as described"),
            "availability": "unavailable" if _match(text, "unavailable") else None,
        },
        # checkin là multi_select: trả về list
        "checkin": [lb.replace("_", " ") for lb in MULTI_SELECT_LABELS["checkin"] if _match(text, lb)],
        "communication": {
            "welcome":        "welcomed" if _match(text, "welcomed") else None,
            "responsiveness": _pick(text, "helpful", "unresponsive", "helpful", "unresponsive"),
        },
        "location": {
            # need_vehicle được kiểm tra trước vì "convenient" có thể xuất hiện cùng
            "transport":    _pick(text, "need_vehicle", "convenient", "need vehicle", "convenient"),
            "scenery":      "beautiful" if _match(text, "beautiful") else None,
            "noise_safety": _pick(text, "quiet_safe", "loud", "quiet & safe", "loud"),
        },
    }


def classify_review(text: str) -> dict:
    """
    Phân loại hoàn chỉnh một review: sentiment + toàn bộ khía cạnh.
    Đây là hàm chính được gọi cho mỗi dòng dữ liệu.
    """
    # Review rỗng / quá ngắn → trả nhãn mặc định
    if not isinstance(text, str) or len(text.strip()) < 3:
        return {
            "sentiment": "neutral",
            "assets_state": {"equipment": None, "cleanliness": None, "other": []},
            "accuracy":     {"description": None, "availability": None},
            "checkin": [],
            "communication": {"welcome": None, "responsiveness": None},
            "location": {"transport": None, "scenery": None, "noise_safety": None},
        }

    result = {"sentiment": classify_sentiment(text)}
    result.update(classify_aspects(text))
    return result


# ---------------------------------------------------------------------------
# Pipeline chính
# ---------------------------------------------------------------------------

def _project_root() -> Path:
    return Path(__file__).resolve().parent.parent


def load_llm_labels() -> pd.DataFrame:
    """
    Đọc và gộp 4 file llm_label.csv từ gold/<snapshot>/.
    Khử trùng theo review_id — giữ bản ghi đầu tiên.
    """
    gold_dir = _project_root() / "data" / "processed" / "gold"
    frames = []
    for snap_dir in sorted(gold_dir.iterdir()):
        path = snap_dir / "llm_label.csv"
        if path.exists():
            df = pd.read_csv(path)
            df["snapshot"] = snap_dir.name
            frames.append(df)

    if not frames:
        raise FileNotFoundError(f"Không tìm thấy llm_label.csv trong {gold_dir}")

    merged = pd.concat(frames, ignore_index=True)
    merged = merged.drop_duplicates(subset=["review_id"]).reset_index(drop=True)
    print(f"-> Đã gộp {len(merged)} reviews duy nhất từ {len(frames)} snapshot")
    return merged


def run_baseline(df: pd.DataFrame) -> pd.DataFrame:
    """
    Chạy phân loại baseline trên toàn bộ cột comments.
    Thêm các cột baseline_* vào DataFrame gốc.
    """
    results = df["comments"].apply(classify_review)
    df = df.copy()

    # Sentiment
    df["baseline_sentiment"] = results.apply(lambda r: r["sentiment"])

    # Khía cạnh đơn (zero_or_one)
    df["baseline_equipment"]    = results.apply(lambda r: r["assets_state"]["equipment"])
    df["baseline_cleanliness"]  = results.apply(lambda r: r["assets_state"]["cleanliness"])
    df["baseline_description"]  = results.apply(lambda r: r["accuracy"]["description"])
    df["baseline_availability"] = results.apply(lambda r: r["accuracy"]["availability"])
    df["baseline_welcome"]      = results.apply(lambda r: r["communication"]["welcome"])
    df["baseline_responsive"]   = results.apply(lambda r: r["communication"]["responsiveness"])
    df["baseline_transport"]    = results.apply(lambda r: r["location"]["transport"])
    df["baseline_scenery"]      = results.apply(lambda r: r["location"]["scenery"])
    df["baseline_noise_safety"] = results.apply(lambda r: r["location"]["noise_safety"])

    # Khía cạnh nhiều lựa chọn (multi_select) → flatten thành cột boolean
    for label in MULTI_SELECT_LABELS["assets_state_other"]:
        df[f"baseline_{label}"] = results.apply(lambda r, lb=label: lb in r["assets_state"]["other"])

    for label in MULTI_SELECT_LABELS["checkin"]:
        col = label.replace("_", " ")
        df[f"baseline_{label}"] = results.apply(lambda r, lb=col: lb in r["checkin"])

    return df


def print_summary(df: pd.DataFrame) -> None:
    """In tóm tắt phân phối nhãn baseline để kiểm tra nhanh."""
    print("\n=== Phân phối Sentiment (Baseline) ===")
    print(df["baseline_sentiment"].value_counts().to_string())

    print("\n=== Phân phối Responsiveness (Baseline) ===")
    print(df["baseline_responsive"].value_counts(dropna=False).to_string())

    print("\n=== Phân phối Transport (Baseline) ===")
    print(df["baseline_transport"].value_counts(dropna=False).to_string())


def save_results(df: pd.DataFrame) -> Path:
    """Xuất kết quả baseline ra CSV."""
    out_path = _project_root() / "data" / "processed" / "baseline_labels.csv"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_path, index=False, encoding="utf-8-sig")
    print(f"-> Đã lưu {len(df)} dòng vào: {out_path}")
    return out_path


def baselineMain() -> Path:
    """Entry point: chạy toàn bộ pipeline baseline."""
    print("Đang chạy phân loại Baseline (không dùng LLM)...")
    df = load_llm_labels()
    df = run_baseline(df)
    print_summary(df)
    return save_results(df)


if __name__ == "__main__":
    baselineMain()
