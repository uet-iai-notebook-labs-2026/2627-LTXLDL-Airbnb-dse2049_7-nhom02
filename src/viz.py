"""
Đầu vào : <data_processed>/kpi_*.csv 
Đầu ra  : <figures_dir>/*.png        

Mỗi hàm plot_* độc lập; thiếu file CSV nào thì bỏ qua biểu đồ đó và báo. 
Khi thêm KPI: thêm hàm plot_kpi_x -> đăng ký vào PLOTTERS
"""
#
import warnings
from pathlib import Path
from typing import Optional

import matplotlib

matplotlib.use("Agg") 
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.ticker import FuncFormatter
import pandas as pd

# Giao diện chung 
C_MAIN = "#1f5f8b"
C_ACCENT = "#e07b39"
C_GOOD = "#2e8b57"
C_BAD = "#c0392b"
C_GREY = "#8a8f98"
DPI = 150

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.alpha": 0.25,
    "axes.titleweight": "bold",
    "axes.titlesize": 12,
    "figure.facecolor": "white",
})


# Hàm tiện ích 
def _currency_fmt(symbol: str = "R"):
    """Định dạng trục tiền: 1.2M, 350K"""
    def f(x, _pos):
        ax = abs(x)
        if ax >= 1e9:
            return f"{symbol} {x / 1e9:.1f}B"
        if ax >= 1e6:
            return f"{symbol} {x / 1e6:.1f}M"
        if ax >= 1e3:
            return f"{symbol} {x / 1e3:.0f}K"
        return f"{symbol} {x:.0f}"
    return FuncFormatter(f)


def _pct_fmt(already_percent: bool = False):
    return FuncFormatter(lambda x, _p: f"{x:.0f}%" if already_percent else f"{x * 100:.0f}%")


def _read(path: Path) -> Optional[pd.DataFrame]:
    if not path.exists():
        print(f"   [bỏ qua] Không thấy {path.name}")
        return None
    df = pd.read_csv(path)
    if df.empty:
        print(f"   [bỏ qua] {path.name} rỗng")
        return None
    return df


def _save(fig, out_dir: Path, name: str) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / name
    fig.savefig(path, dpi=DPI, bbox_inches="tight")
    plt.close(fig)
    print(f"- Đã lưu {path}")
    return path


def _label_bars(ax, bars, fmt="{:,.0f}", fontsize=8):
    for b in bars:
        h = b.get_height()
        if pd.notna(h):
            ax.annotate(fmt.format(h), (b.get_x() + b.get_width() / 2, h),
                        ha="center", va="bottom", fontsize=fontsize,
                        xytext=(0, 2), textcoords="offset points")


def _short(text, n=22) -> str:
    text = "" if pd.isna(text) else str(text)
    return text if len(text) <= n else text[: n - 1]

### KPI 1 
def plot_kpi_1(in_dir: Path, out_dir: Path, config: dict) -> list:
    df = _read(in_dir / "kpi_1.csv")
    if df is None:
        return []
    df = df.sort_values("snapshot")
    x = df["snapshot"].astype(str)

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))

    # 1. Quy mô: tổng listing vs listing đang hoạt động
    ax = axes[0]
    w = 0.38
    idx = range(len(df))
    b1 = ax.bar([i - w / 2 for i in idx], df["n_listings"], w, color=C_MAIN, label="Tổng listing")
    b2 = ax.bar([i + w / 2 for i in idx], df["n_active"], w, color=C_ACCENT, label="Đang hoạt động")
    _label_bars(ax, b1)
    _label_bars(ax, b2)
    ax.set_xticks(list(idx))
    ax.set_xticklabels(x)
    ax.set_title("Quy mô listing theo snapshot")
    ax.set_ylabel("Số listing")
    ax.set_ylim(0, max(df["n_listings"].max(), 1) * 1.2)  # chừa chỗ cho chú giải
    ax.legend(frameon=False, loc="upper left", ncol=2)

    # 2. Biến động so với snapshot trước
    ax = axes[1]
    sub = df.dropna(subset=["n_new"])
    if sub.empty:
        ax.text(0.5, 0.5, "Cần ≥ 2 snapshot", ha="center", va="center", transform=ax.transAxes)
        ax.set_axis_off()
    else:
        xs = list(range(len(sub)))
        ba = ax.bar([i - w / 2 for i in xs], sub["n_new"].fillna(0), w, color=C_GOOD, label="Listing mới")
        bb = ax.bar([i + w / 2 for i in xs], -sub["n_dropped"].fillna(0), w, color=C_BAD, label="Listing biến mất")
        no_change = not (sub[["n_new", "n_dropped"]].fillna(0) > 0).any().any()
        if not no_change:  # toàn số 0 thì chỉ hiện thông báo, không ghi nhãn "0" / "-0"
            _label_bars(ax, ba)
        for b in ([] if no_change else bb):  # nhãn cho cột âm (hiện cả 0)
            if pd.notna(b.get_height()):
                ax.annotate(f"{abs(b.get_height()):,.0f}", (b.get_x() + b.get_width() / 2, b.get_height()),
                            ha="center", va="top", fontsize=8, xytext=(0, -2), textcoords="offset points")
        ax.axhline(0, color="black", lw=0.8)
        # % tăng trưởng active ghi ngay dưới nhãn trục x (tránh đè lên cột)
        ticks = [f"{r['snapshot']}\nactive {r['active_growth_pct']:+.1f}%" if pd.notna(r.get("active_growth_pct"))
                 else str(r["snapshot"]) for _, r in sub.iterrows()]
        ax.set_xticks(xs)
        ax.set_xticklabels(ticks)
        # tối thiểu ±1 để trục không suy biến khi mẫu cố định không có biến động (n_new = n_dropped = 0)
        top = max(sub["n_new"].max(skipna=True) if sub["n_new"].notna().any() else 0, 1)
        bot = max(sub["n_dropped"].max(skipna=True) if sub["n_dropped"].notna().any() else 0, 1)
        ax.set_ylim(-bot * 1.3, top * 1.3)
        if no_change:
            ax.set_yticks([0])
            ax.text(0.5, 0.5, "Không có listing mới / biến mất\n(mẫu cố định)", transform=ax.transAxes,
                    ha="center", va="center", fontsize=10, color=C_GREY)
        ax.set_title("Listing mới / biến mất so với snapshot trước")
        ax.set_ylabel("Số listing")
        ax.legend(frameon=False, loc="upper right")

    fig.suptitle(f"KPI 1 - Tăng trưởng số listing ({config.get('city', '')})",
                 fontweight="bold", y=1.02)
    fig.text(0.5, -0.04, "Ghi chú: mới/biến mất chỉ tính trong tập listing đầu vào; " "nếu đó là mẫu thì không phản ánh toàn thị trường.", ha="center", fontsize=8, color=C_GREY)
    fig.tight_layout()
    return [_save(fig, out_dir, "kpi1_listing_growth.png")]

### thêm kpi ds
PLOTTERS = [plot_kpi_1]

def main(config: dict) -> list:
    in_dir = Path(config["data_processed"])
    out_dir = Path(config.get("figures_dir", "figures"))
    print(f"Vẽ biểu đồ từ {in_dir} -> {out_dir}")
    saved = []
    for fn in PLOTTERS:
        try:
            saved += fn(in_dir, out_dir, config)
        except Exception as err:  # một hình lỗi không làm chết cả pipeline
            warnings.warn(f"{fn.__name__} thất bại: {type(err).__name__}: {err}")
    print(f"Đã tạo {len(saved)} hình.")
    return saved


if __name__ == "__main__":
    import yaml

    with Path("configs/city.yaml").open("r", encoding="utf-8") as f:
        main(yaml.safe_load(f))