"""
Đầu vào : <data_processed>/kpi_*.csv 
Đầu ra  : <figures_dir>/*.png        

Mỗi hàm plot_* độc lập; thiếu file CSV nào thì bỏ qua biểu đồ đó và báo. 
Khi thêm KPI: thêm hàm plot_kpi_x -> đăng ký vào PLOTTERS
"""
import calendar
import re
import warnings
from pathlib import Path
from typing import Optional
import matplotlib
matplotlib.use("Agg") 
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.ticker import FuncFormatter
import pandas as pd
import logging

logger = logging.getLogger(__name__)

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


def _read(path: Path) -> pd.DataFrame:
    if not path.is_file():
        raise FileNotFoundError(
            f"Thiếu file CSV đầu vào cho biểu đồ: {path}"
        )
    try:
        df = pd.read_csv(path)
    except pd.errors.EmptyDataError as error:
        raise ValueError(
            f"File CSV không có dữ liệu hoặc tiêu đề cột: {path}"
        ) from error
    if df.empty:
        raise ValueError(
            f"File CSV có tiêu đề cột nhưng không có dòng dữ liệu: {path}"
        )
    return df


def _save(fig, out_dir: Path, name: str) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / name
    fig.savefig(path, dpi=DPI, bbox_inches="tight")
    plt.close(fig)
    logger.debug("[Biểu đồ] Đã lưu %s", path)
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
    return text if len(text) <= n else text[: n - 1] + "…"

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

### KPI 3
def plot_kpi_3(in_dir: Path, out_dir: Path, config: dict) -> list:
    summ = _read(in_dir / "kpi_3_summary.csv")
    top = _read(in_dir / "kpi_3_top_hosts.csv")
    if summ is None:
        return []
    summ = summ.sort_values("snapshot")
    cur = config.get("currency", "ZAR")
    sym = "R" if cur == "ZAR" else cur
    top_col = next((c for c in summ.columns if re.fullmatch(r"top\d+_host_revenue_share", c)), None)

    has_top = top is not None
    fig, axes = plt.subplots(1, 2 if has_top else 1, figsize=(13 if has_top else 7, 5), squeeze=False)
    axes = axes[0]

    # 1. Mức tập trung theo thời gian
    ax = axes[0]
    xs = summ["snapshot"].astype(str)
    series = [("share_listings_multi_host", "Tỷ lệ listing của host đa sở hữu", C_MAIN),
              ("share_revenue_multi_host", "Tỷ lệ doanh thu của host đa sở hữu", C_ACCENT)]
    if top_col:
        n = re.search(r"\d+", top_col).group()
        series.append((top_col, f"Tỷ lệ doanh thu top {n} host", C_GOOD))
    plotted = [(c, l, k) for c, l, k in series if c in summ.columns and summ[c].notna().any()]
    for col, label, color in plotted:
        ax.plot(xs, summ[col], marker="o", lw=2, color=color, label=label)
    # nhãn %: tại mỗi snapshot, đường cao nhất ghi phía trên, thấp nhất ghi phía dưới
    # đường ở giữa ghi lệch sang phải -> kbh dính chữ dù các đường sát nhau
    for i, xi in enumerate(xs):
        vals = [(summ[c].iloc[i], k) for c, _l, k in plotted if pd.notna(summ[c].iloc[i])]
        vals.sort(key=lambda t: t[0])
        for rank, (v, color) in enumerate(vals):
            if len(vals) == 1 or rank == len(vals) - 1:
                kw = dict(va="bottom", ha="center", xytext=(0, 6))
            elif rank == 0:
                kw = dict(va="top", ha="center", xytext=(0, -9))
            else:
                kw = dict(va="bottom", ha="left", xytext=(7, 2))
            ax.annotate(f"{v * 100:.0f}%", (i, v), fontsize=8, color=color, textcoords="offset points", **kw)
    ax.margins(x=0.12)
    ymax = max([summ[c].max() for c, _l, _k in plotted], default=1)
    ax.yaxis.set_major_formatter(_pct_fmt())
    ax.set_ylim(0, min(1.05, max(ymax * 1.7, 0.3)))  # chừa chỗ phía trên cho chú giải
    ax.set_title("Mức tập trung chủ nhà theo snapshot")
    if plotted:
        ax.legend(frameon=False, fontsize=8, loc="upper left")
    else:
        ax.text(0.5, 0.5, "Chưa có dữ liệu doanh thu", transform=ax.transAxes, ha="center", va="center", color=C_GREY)

    if "hhi_revenue" in summ.columns and summ["hhi_revenue"].notna().any():
        ax_h = ax.twinx()
        hb = ax_h.bar(xs, summ["hhi_revenue"], width=0.25, color=C_GREY, alpha=0.25)
        for bar, v in zip(hb, summ["hhi_revenue"]):
            if pd.notna(v):  # snapshot thiếu doanh thu -> không ghi "HHI nan"
                ax_h.annotate(f"HHI {v:,.0f}", (bar.get_x() + bar.get_width() / 2, v),
                              ha="center", va="bottom", fontsize=7, color=C_GREY,
                              xytext=(0, 2), textcoords="offset points")
        ax_h.set_ylabel("HHI doanh thu (0–10.000)", color=C_GREY)
        ax_h.set_ylim(0, max(250, summ["hhi_revenue"].max() * 3))
        ax_h.grid(False)
        ax_h.spines["right"].set_visible(True)

    # 2. Top host của snapshot mới nhất
    if has_top:
        latest = str(top["snapshot"].astype(str).max())
        t = top[top["snapshot"].astype(str) == latest].sort_values("revenue", ascending=True)
        ax = axes[1]
        def _lab(r):
            name = _short(r.host_name) if pd.notna(r.host_name) and str(r.host_name).strip() else f"Host {r.host_id}"
            n = pd.to_numeric(r.n_listings_city, errors="coerce")
            return f"{name} ({int(n)} phòng)" if pd.notna(n) else name
        labels = [_lab(r) for r in t.itertuples()]
        # nhãn trùng (tên, số phòng) -> thêm host_id để phân biệt
        if len(set(labels)) < len(labels):
            labels = [f"{l} #{r.host_id}" if labels.count(l) > 1 else l for l, r in zip(labels, t.itertuples())]
        rev = pd.to_numeric(t["revenue"], errors="coerce").fillna(0)
        ypos = list(range(len(labels)))  # host trùng nhãn vẫn có thanh riêng
        bars = ax.barh(ypos, rev, color=C_MAIN)
        ax.set_yticks(ypos)
        ax.set_yticklabels(labels)
        for b, sh in zip(bars, pd.to_numeric(t["revenue_share"], errors="coerce")):
            if pd.notna(sh):  # thiếu thị phần -> không ghi "nan%"
                ax.annotate(f"{sh * 100:.1f}%", (b.get_width(), b.get_y() + b.get_height() / 2),
                            va="center", fontsize=8, xytext=(3, 0), textcoords="offset points")
        ax.set_xlim(0, max(rev.max(), 1) * 1.15)  # chừa chỗ cho nhãn % ở mép phải
        ax.xaxis.set_major_formatter(_currency_fmt(sym))
        ax.set_xlabel(f"Doanh thu ước tính 365 ngày ({cur})")
        ax.set_title(f"Top host theo doanh thu - snapshot {latest}")
        ax.grid(axis="y", visible=False)

    fig.suptitle(f"KPI 3 - Tập trung chủ nhà đa sở hữu ({config.get('city', '')})",
                 fontweight="bold", y=1.02)
    fig.text(0.5, -0.03, "Lưu ý: HHI và top host chỉ tính trong mẫu listing của nhóm nên thấp hơn mức tập trung thật; " "tỷ lệ đa sở hữu dùng số phòng toàn thành phố nên đáng tin hơn.",
             ha="center", fontsize=8, color=C_GREY)
    fig.tight_layout()
    return [_save(fig, out_dir, "kpi3_host_concentration.png")]

### thêm kpi ds
PLOTTERS = [plot_kpi_1, plot_kpi_2, plot_kpi_3]

# Cập nhật danh sách này khi thêm hoặc đổi tên biểu đồ.
EXPECTED_FIGURES = {
    "kpi1_listing_growth.png",
    "kpi2_revenue_daily.png",
    "kpi2_revenue_monthly.png",
    "kpi3_host_concentration.png",
}

def main(config: dict) -> list:
    in_dir = Path(config["data_processed"])
    out_dir = Path(config.get("figures_dir", "figures"))
    logger.debug("[Biểu đồ] Đọc CSV từ %s và lưu hình vào %s", in_dir, out_dir)

    saved = []

    for plotter in PLOTTERS:
        try:
            saved.extend(plotter(in_dir, out_dir, config))
        except Exception as error:
            # Dừng bước viz và báo rõ hàm thất bại.
            raise RuntimeError(
                f"Vẽ biểu đồ thất bại tại {plotter.__name__}, "
                f"thư mục dữ liệu đầu vào là {in_dir}"
            ) from error

    # So sánh tên hình vừa tạo với bộ đầu ra bắt buộc.
    # PNG cũ có sẵn trong thư mục sẽ không được tự thêm vào saved.
    generated_names = {path.name for path in saved}
    missing_names = EXPECTED_FIGURES - generated_names

    if missing_names:
        raise RuntimeError(
            "Bước vẽ chưa tạo đủ hình bắt buộc trong lần chạy này. "
            f"Các hình còn thiếu: {', '.join(sorted(missing_names))}"
        )

    # Kiểm tra các đường dẫn trả về thực sự có file và kích thước > 0.
    invalid_files = [
        str(path)
        for path in saved
        if not path.is_file() or path.stat().st_size == 0
    ]

    if invalid_files:
        raise RuntimeError(
            "Các file hình sau bị thiếu hoặc có kích thước bằng 0: "
            + ", ".join(invalid_files)
        )

    return saved

if __name__ == "__main__":
    import yaml

    with Path("configs/city.yaml").open("r", encoding="utf-8") as f:
        main(yaml.safe_load(f))