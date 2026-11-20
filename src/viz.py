"""
Đầu vào : <data_processed>/kpi_*.csv 
Đầu ra  : <figures_dir>/*.png        

Mỗi hàm plot_* độc lập; thiếu file CSV nào thì bỏ qua biểu đồ đó và báo. 
Khi thêm KPI: thêm hàm plot_kpi_x -> đăng ký vào PLOTTERS
"""
import calendar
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
        print(f"[bỏ qua] Không thấy {path.name}")
        return None
    df = pd.read_csv(path)
    if df.empty:
        print(f"[bỏ qua] {path.name} rỗng")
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

    fig.suptitle(f"KPI 1 - Tăng trưởng số listing ({config.get('city', '')})", fontweight="bold", y=1.02)
    fig.text(0.5, -0.04, "Ghi chú: mới/biến mất chỉ tính trong tập listing đầu vào; " "nếu đó là mẫu thì không phản ánh toàn thị trường.", 
             ha="center", fontsize=8, color=C_GREY)
    fig.tight_layout()
    return [_save(fig, out_dir, "kpi1_listing_growth.png")]

### KPI 2
def plot_kpi_2(in_dir: Path, out_dir: Path, config: dict) -> list:
    daily = _read(in_dir / "kpi_2_daily.csv")
    monthly = _read(in_dir / "kpi_2_monthly.csv")
    saved = []
    cur = config.get("currency", "ZAR")
    sym = "R" if cur == "ZAR" else cur

    # 1. Doanh thu & tỷ lệ lấp đầy theo ngày
    if daily is not None:
        daily["date"] = pd.to_datetime(daily["date"], errors="coerce")
        daily = daily.dropna(subset=["date"]).sort_values("date")
        daily["rev_ma7"] = daily["est_revenue"].rolling(7, min_periods=1).mean()
        daily["occ_ma7"] = daily["occupancy_rate"].rolling(7, min_periods=1).mean()

        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 7), sharex=True, gridspec_kw={"height_ratios": [3, 2]})
        ax1.plot(daily["date"], daily["est_revenue"], color=C_MAIN, alpha=0.25, lw=0.8, label="Theo ngày")
        ax1.plot(daily["date"], daily["rev_ma7"], color=C_MAIN, lw=2, label="Trung bình 7 ngày")
        ax1.yaxis.set_major_formatter(_currency_fmt(sym))
        ax1.set_ylabel(f"Doanh thu ước tính ({cur})")
        ax1.set_title("Doanh thu ước tính toàn thị trường theo ngày")

        ax2.plot(daily["date"], daily["occ_ma7"], color=C_ACCENT, lw=2)
        ax2.yaxis.set_major_formatter(_pct_fmt())
        ax2.set_ylabel("Tỷ lệ đêm bị đặt")
        ax2.set_title("Tỷ lệ lấp đầy (tb 7 ngày)")
        ax2.set_ylim(0, 1)

        # vạch đánh dấu các mốc snapshot 
        snaps = _read_snapshot_dates(in_dir)
        for i, s in enumerate(snaps):
            ax1.axvline(s, color=C_GREY, ls="--", lw=0.8, alpha=0.7, label="Mốc snapshot" if i == 0 else None)
            ax2.axvline(s, color=C_GREY, ls="--", lw=0.8, alpha=0.7)
        ax1.set_ylim(top=ax1.get_ylim()[1] * 1.12)
        ax1.legend(frameon=False, loc="upper center", ncol=3)
        ax2.xaxis.set_major_formatter(mdates.DateFormatter("%m/%Y"))
        fig.suptitle(f"KPI 2 - Nguồn thu thị trường theo ngày ({config.get('city', '')})", fontweight="bold", y=0.995)
        fig.text(0.5, -0.01, "Lưu ý: calendar không phân biệt đã đặt và chủ chặn lịch -> đây là cận trên của doanh thu thật.",
                 ha="center", fontsize=8, color=C_GREY)
        fig.tight_layout()
        saved.append(_save(fig, out_dir, "kpi2_revenue_daily.png"))

    # 2. Doanh thu theo tháng (đánh dấu tháng chưa đủ ngày)
    if monthly is not None:
        monthly = monthly.sort_values("month").copy()
        monthly["days_in_month"] = monthly["month"].map(lambda m: calendar.monthrange(int(str(m)[:4]), int(str(m)[5:7]))[1])
        monthly["partial"] = monthly["n_days"] < monthly["days_in_month"]

        fig, ax = plt.subplots(figsize=(12, 4.8))
        colors = [C_GREY if p else C_MAIN for p in monthly["partial"]]
        bars = ax.bar(monthly["month"], monthly["est_revenue"], color=colors)
        for b, p in zip(bars, monthly["partial"]):
            if p:
                b.set_hatch("//")
                b.set_edgecolor("white")
        ax.yaxis.set_major_formatter(_currency_fmt(sym))
        ax.set_ylabel(f"Doanh thu ước tính ({cur})")
        ax.tick_params(axis="x", rotation=60)
        ax.set_title(f"KPI 2 - Doanh thu ước tính theo tháng ({config.get('city', '')})")

        ax2 = ax.twinx()
        # tháng thiếu ngày -> NaN để đường bị ngắt (lấp đầy của 2-3 ngày dễ vọt/tụt bất thường)
        occ = monthly["avg_occupancy"].where(~monthly["partial"])
        ax2.plot(monthly["month"], occ, color=C_ACCENT, marker="o", lw=2)
        ax2.yaxis.set_major_formatter(_pct_fmt())
        ax2.set_ylim(0, 1)
        ax2.set_ylabel("Lấp đầy trung bình", color=C_ACCENT)
        ax2.grid(False)
        ax2.spines["right"].set_visible(True)

        if monthly["partial"].any():
            ax.set_ylim(top=ax.get_ylim()[1] * 1.1)  # chừa chỗ cho chú thích
            ax.text(0.99, 0.97, "Cột xám gạch chéo = tháng chưa đủ dữ liệu ngày",
                    transform=ax.transAxes, ha="right", va="top", fontsize=8, color=C_GREY)
        fig.tight_layout()
        saved.append(_save(fig, out_dir, "kpi2_revenue_monthly.png"))
    return saved


def _read_snapshot_dates(in_dir: Path) -> list:
    p = in_dir / "kpi_1.csv"
    if not p.exists():
        return []
    d = pd.read_csv(p)
    col = "snapshot" if "snapshot" in d.columns else "last_scraped"
    return list(pd.to_datetime(d[col], errors="coerce").dropna())

### thêm kpi ds
PLOTTERS = [plot_kpi_1, plot_kpi_2]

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