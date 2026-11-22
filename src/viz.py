"""
Đầu vào : <data_processed>/kpi_*.csv 
Đầu ra  : <figures_dir>/*.png        

Mỗi hàm plot_* độc lập; thiếu file CSV nào thì bỏ qua biểu đồ đó và báo. 
Khi thêm KPI: thêm hàm plot_kpi_x -> đăng ký vào PLOTTERS
"""
import calendar
import re
import geopandas as gpd
from pathlib import Path
from typing import Optional
import matplotlib
matplotlib.use("Agg") 
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.colors import LogNorm
from matplotlib.ticker import FuncFormatter, NullFormatter
import numpy as np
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
    fig.text(0.5, -0.03, "Lưu ý: HHI và top host chỉ tính trong mẫu listing của nhóm nên thấp hơn mức tập trung thật; tỷ lệ đa sở hữu dùng số phòng toàn thành phố nên đáng tin hơn.",
             ha="center", fontsize=8, color=C_GREY)
    fig.tight_layout()
    return [_save(fig, out_dir, "kpi3_host_concentration.png")]

#############
AREA_ORDER = ["A01", "A02", "A03", "A04", "A05", "A06", "A07", "A08"]


def _sort_areas(areas) -> list:
    """Xếp vùng theo thứ tự A01 -> A08"""
    present = list(dict.fromkeys(str(x) for x in areas))
    ordered = [a for a in AREA_ORDER if a in present]
    extras = sorted(a for a in present if a not in AREA_ORDER)
    return ordered + extras


def _load_basemap(config: dict, snapshot: str):
    """Tìm và đọc neighbourhoods.geojson (ưu tiên snapshot hiện tại)."""
    raw_root = Path(config.get("data_root", "data/raw"))
    candidates = [raw_root / snapshot / "visualisations" / "neighbourhoods.geojson"]
    for snap in reversed(config.get("snapshots", [])):
        p = raw_root / str(snap) / "visualisations" / "neighbourhoods.geojson"
        if p not in candidates:
            candidates.append(p)
    for path in candidates:
        if path.is_file():
            return gpd.read_file(path)
    logger.warning("Không tìm thấy neighbourhoods.geojson trong %s", raw_root)
    return None


def _apply_basemap(ax, gdf, lon, lat) -> None:
    """Vẽ nền biển/đất liền từ GeoJSON và khóa khung tọa độ gọn theo dữ liệu."""
    if gdf is not None:
        ax.set_facecolor("#e8eff5")
        gdf.plot(
            ax=ax,
            facecolor="#ffffff",
            edgecolor="#cbd5e1",
            linewidth=0.4,
            zorder=1,
        )
    # Khóa khung theo điểm dữ liệu (+ lề 5%) để tự khớp mọi thành phố
    lon_min, lon_max = float(np.nanmin(lon)), float(np.nanmax(lon))
    lat_min, lat_max = float(np.nanmin(lat)), float(np.nanmax(lat))
    pad_x = max((lon_max - lon_min) * 0.05, 0.01)
    pad_y = max((lat_max - lat_min) * 0.05, 0.01)
    ax.set_xlim(lon_min - pad_x, lon_max + pad_x)
    ax.set_ylim(lat_min - pad_y, lat_max + pad_y)

############    
def _latest(df: pd.DataFrame, col: str = "snapshot") -> str:
    """Snapshot mới nhất (chuỗi YYYY-MM-DD so sánh được theo thứ tự chữ)."""
    return str(df[col].astype(str).max())

def _draw_map(ax, lon, lat, values=None, cmap="YlOrRd", norm=None, size=22, **kw):
    """Scatter toạ độ với tỷ lệ trục đúng theo vĩ độ."""
    kw.setdefault("zorder", 2)
    if values is None:                       # vẽ một màu cố định (truyền color qua kw)
        sc = ax.scatter(lon, lat, s=size, edgecolor="black", linewidths=0.2, **kw)
    else:
        sc = ax.scatter(lon, lat, c=values, cmap=cmap, norm=norm, s=size, edgecolor="black", linewidths=0.2, **kw)
    ax.set_aspect(1 / np.cos(np.deg2rad(float(np.nanmean(lat)))))
    ax.set_xlabel("Kinh độ")
    ax.set_ylabel("Vĩ độ")
    ax.grid(alpha=0.15)
    return sc

def _place_area_labels(ax, a: pd.DataFrame) -> None:
    """Đặt nhãn vùng không chồng lấn, tránh che tâm vùng khác và chỉ nối dây khi bị đẩy xa."""
    if a.empty:
        return
    xlim, ylim = ax.get_xlim(), ax.get_ylim()
    dx_span = max(xlim[1] - xlim[0], 1e-6)
    dy_span = max(ylim[1] - ylim[0], 1e-6)

    pts = np.column_stack([(a["longitude"].to_numpy(dtype=float) - xlim[0]) / dx_span,
        (a["latitude"].to_numpy(dtype=float) - ylim[0]) / dy_span])
    pos = pts.copy()

    # Kích thước tách giữa 2 hộp nhãn & vùng đệm tránh tâm vùng khác
    min_dx, min_dy = 0.095, 0.075
    anc_dx, anc_dy = 0.065, 0.055

    for _ in range(100):
        moved = False
        # 1. Đẩy nhãn tách khỏi nhãn khác
        for i in range(len(pos)):
            for j in range(i + 1, len(pos)):
                diff = pos[i] - pos[j]
                if abs(diff[0]) < min_dx and abs(diff[1]) < min_dy:
                    if np.hypot(diff[0], diff[1]) < 1e-6:
                        diff = np.array([1e-3, 1e-3])
                    ox = (min_dx - abs(diff[0])) * (1 if diff[0] >= 0 else -1)
                    oy = (min_dy - abs(diff[1])) * (1 if diff[1] >= 0 else -1)
                    if abs(ox) < abs(oy):
                        pos[i, 0] += ox * 0.55
                        pos[j, 0] -= ox * 0.55
                    else:
                        pos[i, 1] += oy * 0.55
                        pos[j, 1] -= oy * 0.55
                    moved = True

        # 2. Đẩy nhãn né khỏi tâm của các vùng khác 
        for i in range(len(pos)):
            for j in range(len(pts)):
                if i == j:
                    continue
                diff = pos[i] - pts[j]
                if abs(diff[0]) < anc_dx and abs(diff[1]) < anc_dy:
                    if np.hypot(diff[0], diff[1]) < 1e-6:
                        diff = np.array([-1e-3, 1e-3])
                    ox = (anc_dx - abs(diff[0])) * (1 if diff[0] >= 0 else -1)
                    oy = (anc_dy - abs(diff[1])) * (1 if diff[1] >= 0 else -1)
                    if abs(ox) < abs(oy):
                        pos[i, 0] += ox * 0.6
                    else:
                        pos[i, 1] += oy * 0.6
                    moved = True

        pos[:, 0] = np.clip(pos[:, 0], 0.06, 0.94)
        pos[:, 1] = np.clip(pos[:, 1], 0.06, 0.94)
        if not moved:
            break

    for (_, row), (px, py), (tx, ty) in zip(a.iterrows(), pts, pos):
        share = row["revenue_share"]
        txt = f"{row['analysis_area']}" + (f"\n{share:.0%}" if pd.notna(share) else "")
        orig_x, orig_y = xlim[0] + px * dx_span, ylim[0] + py * dy_span
        new_x, new_y = xlim[0] + tx * dx_span, ylim[0] + ty * dy_span
        # Chỉ vẽ đường chỉ khi nhãn bị đẩy lệch hẳn ra ngoài hộp (A07 lệch nhẹ sẽ không có đuôi)
        shifted = (abs(tx - px) > 0.055) or (abs(ty - py) > 0.045)
        ax.annotate(txt, xy=(orig_x, orig_y), xytext=(new_x, new_y),
            ha="center", va="center", fontsize=8.5, fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.2", fc="white", ec=C_MAIN, alpha=0.9),
            arrowprops=dict(arrowstyle="-", color=C_MAIN, lw=0.8) if shifted else None, zorder=4)

### KPI 4
def plot_kpi_4(in_dir: Path, out_dir: Path, config: dict) -> list:
    nb = _read(in_dir / "kpi_4_by_neighbourhood.csv")
    area = _read(in_dir / "kpi_4_by_area.csv")
    pts = _read(in_dir / "kpi_4_points.csv")
    cur = config.get("currency", "ZAR")
    sym = "R" if cur == "ZAR" else cur
    latest = _latest(pts)
    saved = []

    # 1. Bản đồ doanh thu từng listing (snapshot mới nhất) + bản đồ nền GeoJSON + nhãn vùng
    p = pts[pts["snapshot"].astype(str) == latest].dropna(subset=["latitude", "longitude"])
    rev = pd.to_numeric(p["estimated_revenue_l365d"], errors="coerce")
    has = rev.notna() & (rev > 0)
    gdf = _load_basemap(config, latest)

    fig, ax = plt.subplots(figsize=(9, 7.5), facecolor="white")
    _apply_basemap(ax, gdf, p["longitude"], p["latitude"])

    if (~has).any():
        _draw_map(ax, p.loc[~has, "longitude"], p.loc[~has, "latitude"], color=C_GREY, size=14, alpha=0.5, label="Thiếu / bằng 0", zorder=2)
    if has.any():
        r = p[has].assign(rev=rev[has]).sort_values("rev")
        vmin = max(r["rev"].quantile(0.05), 1.0)
        vmax = max(r["rev"].quantile(0.99), vmin * 1.01)
        sc = _draw_map(ax, r["longitude"], r["latitude"], r["rev"].clip(vmin, vmax),
            norm=LogNorm(vmin=vmin, vmax=vmax), size=18, alpha=0.75, zorder=2)
        cb = fig.colorbar(sc, ax=ax, shrink=0.75, pad=0.02)
        ticks = [m * 10 ** k for k in range(0, 10) for m in (1, 2, 5) if vmin <= m * 10 ** k <= vmax]
        if ticks:
            cb.set_ticks(ticks)
        cb.ax.yaxis.set_major_formatter(_currency_fmt(sym))
        cb.ax.yaxis.set_minor_formatter(NullFormatter())
        cb.set_label(f"Doanh thu ước tính 365 ngày ({cur}, thang log)")

    a = area[area["snapshot"].astype(str) == latest].dropna(subset=["latitude", "longitude"])
    _place_area_labels(ax, a)
    ax.set_title(f"KPI 4 - Doanh thu ước tính theo vị trí ({config.get('city', '')}, snapshot {latest})")
    if (~has).any():
        ax.legend(frameon=False, loc="lower left")
    fig.text(0.5, -0.02,"Ô nhãn: vùng phân tích và thị phần doanh thu của vùng. Vị trí nhãn = tâm các listing trong vùng.",
        ha="center", fontsize=8, color=C_GREY)
    fig.tight_layout()
    saved.append(_save(fig, out_dir, "kpi4_revenue_map.png"))

    # 2. Top khu vực + doanh thu theo vùng qua các snapshot (xếp trục x: A01 -> A08)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.5, 5.5), gridspec_kw={"width_ratios": [1.0, 1.15]})
    top_n = 10
    t = nb[nb["snapshot"].astype(str) == latest].dropna(subset=["revenue_total"]).nlargest(top_n, "revenue_total")
    t = t.sort_values("revenue_total")
    ypos = list(range(len(t)))
    ax1.barh(ypos, t["revenue_total"], color=C_MAIN)
    ax1.set_yticks(ypos)
    ax1.set_yticklabels([_short(x, 26) for x in t["neighbourhood"]])
    for y, (_, r) in zip(ypos, t.iterrows()):
        ax1.annotate(
            f"{r['revenue_share']:.1%} doanh thu · {r['listing_share']:.1%} listing · n={int(r['n_listings'])}",
            (r["revenue_total"], y), va="center", fontsize=8, xytext=(4, 0), textcoords="offset points",
        )
    ax1.set_xlim(0, max(t["revenue_total"].max(), 1) * 1.55)
    ax1.xaxis.set_major_formatter(_currency_fmt(sym))
    ax1.set_xlabel(f"Doanh thu ước tính 365 ngày ({cur})")
    ax1.set_title(f"Top {len(t)} khu vực theo doanh thu - snapshot {latest}")
    ax1.grid(axis="y", visible=False)

    pv = area.pivot_table( index="analysis_area", columns=area["snapshot"].astype(str), values="revenue_total", aggfunc="sum")
    snaps = sorted(pv.columns)
    pv = pv.reindex(index=_sort_areas(pv.index), columns=snaps)
    xs = np.arange(len(snaps))

    # Tô đậm Top 4 vùng có doanh thu cao nhất tại snapshot mới nhất (tự động theo dữ liệu, không hardcode tên vùng)
    ref_snap = latest if latest in pv.columns else snaps[-1]
    top4 = list(pv[ref_snap].dropna().nlargest(4).index)
    top_palette = [C_MAIN, C_BAD, C_GOOD, C_ACCENT]
    top_colors = {a_name: top_palette[i] for i, a_name in enumerate(top4)}

    fmt_money = _currency_fmt(sym)
    end_points = []
    for a_name in pv.index:
        y = pv.loc[a_name].to_numpy(dtype=float)
        if np.isnan(y).all():
            continue
        is_top = a_name in top_colors
        color = top_colors[a_name] if is_top else "#94a3b8"
        ax2.plot( xs, y, color=color, lw=2.4 if is_top else 1.3, alpha=0.95 if is_top else 0.7, marker="o" if is_top else "s", ms=5.5 if is_top else 3.5, zorder=3 if is_top else 2)
        # Lấy điểm hợp lệ cuối cùng để gắn nhãn trực tiếp
        valid_idx = np.where(np.isfinite(y))[0]
        last_i = int(valid_idx[-1])
        end_points.append((float(y[last_i]), last_i, a_name, color, is_top))

    ymax = float(np.nanmax(pv.values)) if np.isfinite(pv.values).any() else 1.0
    min_gap = max(ymax * 0.058, 1.0)

    # Giãn nhãn ở đầu mút bên phải để không đè nhau
    end_points.sort(key=lambda item: item[0])
    placed_y = []
    for y_val, last_i, a_name, color, is_top in end_points:
        y_pos = max(y_val, placed_y[-1] + min_gap) if placed_y else y_val
        placed_y.append(y_pos)
        label_txt = f"{_short(a_name, 10)} ({fmt_money(y_val, None)})"
        ax2.annotate(label_txt, xy=(xs[last_i], y_val), xytext=(xs[-1] + 0.12, y_pos), 
                     va="center", ha="left", fontsize=8.5, fontweight="bold" if is_top else "normal", color=color if is_top else "#64748b",
                     arrowprops=dict(arrowstyle="-", color="#cbd5e1", lw=0.6)
                     if abs(y_pos - y_val) > min_gap * 0.2 or last_i != len(snaps) - 1
                     else None)

    ax2.set_xticks(xs)
    ax2.set_xticklabels(snaps, rotation=20, ha="right")
    ax2.set_xlim(-0.15, max(len(snaps) - 1, 0) + 1.15)
    top_ylim = max(ymax, placed_y[-1] if placed_y else ymax) * 1.12
    ax2.set_ylim(0, top_ylim)
    ax2.yaxis.set_major_formatter(fmt_money)
    ax2.set_ylabel(f"Doanh thu ước tính 365 ngày ({cur})")
    ax2.set_title("Doanh thu theo vùng phân tích qua các snapshot")

    fig.suptitle(f"KPI 4 - Doanh thu ước tính theo khu vực ({config.get('city', '')})", fontweight="bold", y=1.02)
    fig.text(
        0.5, -0.03,
        "Lưu ý: mỗi snapshot là doanh thu 365 ngày gần nhất tại thời điểm đó (không cộng dồn giữa các snapshot); "
        "listing thiếu doanh thu bị bỏ qua. Doanh thu > listing share = khu vực hiệu quả hơn mức trung bình.",
        ha="center", fontsize=8, color=C_GREY,
    )
    fig.tight_layout()
    saved.append(_save(fig, out_dir, "kpi4_revenue_by_region.png"))
    return saved


### KPI 5
ASPECT_LABELS = {
    "equipment": "Thiếu trang thiết bị", "cleanliness": "Bẩn", "description": "Sai mô tả",
    "responsiveness": "Host không phản hồi", "transport": "Cần phương tiện", "noise_safety": "Ồn / mất an ninh",
}


def plot_kpi_5(in_dir: Path, out_dir: Path, config: dict) -> list:
    area = _read(in_dir / "kpi_5_by_area.csv")
    asp = _read(in_dir / "kpi_5_aspects.csv")
    saved = []

    # Snapshot có nhãn LLM mới nhất (nhãn LLM chỉ có cho mẫu review của nhóm)
    has_llm = area[area["n_llm_reviews"] > 0]
    if has_llm.empty:
        raise ValueError("kpi_5_by_area.csv không có dòng nào có nhãn LLM (n_llm_reviews > 0)")
    snap = _latest(has_llm)
    a = area[area["snapshot"].astype(str) == snap].sort_values("llm_positive_rate")
    ypos = list(range(len(a)))
    labels = [f"{r.analysis_area} (n={int(r.n_llm_reviews)})" for r in a.itertuples()]
    total_n = a["n_llm_reviews"].sum()
    city_rate = a["n_good"].sum() / total_n if total_n else np.nan

    # 1. Tỷ lệ review tích cực: LLM (kèm khoảng tin cậy) đặt cạnh điểm số listing
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5), sharey=True)
    for y, r in zip(ypos, a.itertuples()):
        color = C_GREY if r.llm_low_sample else C_MAIN       # mẫu nhỏ -> xám
        ax1.plot([r.llm_positive_ci_low, r.llm_positive_ci_high], [y, y], color=color, lw=2, alpha=0.6)
        ax1.plot(r.llm_positive_rate, y, "o", color=color, ms=8)
        ax1.annotate(f"{r.llm_positive_rate:.1%}", (r.llm_positive_ci_high, y), va="center", fontsize=8, xytext=(5, 0), textcoords="offset points")
    if pd.notna(city_rate):
        ax1.axvline(city_rate, color=C_ACCENT, ls="--", lw=1)
        ax1.text(city_rate, -0.75, f" TB chung {city_rate:.1%}", color=C_ACCENT, fontsize=8, va="bottom")
    ax1.set_ylim(-0.8, len(a) - 0.4)
    ax1.set_yticks(ypos)
    ax1.set_yticklabels(labels)
    ax1.xaxis.set_major_formatter(_pct_fmt())
    lo = a["llm_positive_ci_low"].min()
    ax1.set_xlim(max(0, (lo if pd.notna(lo) else 0.8) - 0.03), 1.04)
    ax1.set_xticks([t for t in ax1.get_xticks() if t <= 1.0001])      # tỷ lệ không vượt 100%
    ax1.set_title("Review tích cực (LLM sentiment = good)")
    ax1.set_xlabel("Tỷ lệ và khoảng tin cậy 95% (Wilson)")
    ax1.grid(axis="y", visible=False)

    thr = a["rating_threshold"].iloc[0] if "rating_threshold" in a.columns else None
    thr_txt = f"≥ {thr:g}" if thr is not None and pd.notna(thr) else "≥ ngưỡng"
    for y, r in zip(ypos, a.itertuples()):
        ax2.plot(r.rating_wavg, y, "s", color=C_GOOD, ms=8)
        ax2.annotate(f"{r.rating_wavg:.2f}  ({r.score_positive_rate:.0%} listing {thr_txt})", (r.rating_wavg, y), va="center", fontsize=8, xytext=(7, 0), textcoords="offset points")
    lo2, hi2 = a["rating_wavg"].min(), a["rating_wavg"].max()
    pad = max((hi2 - lo2) * 0.6, 0.05)
    ax2.set_xlim(lo2 - pad, hi2 + pad * 3.2)
    ax2.set_xticks([t for t in ax2.get_xticks() if t <= 5.0001])
    ax2.set_title("Điểm đánh giá listing (TB theo số review)")
    ax2.set_xlabel("review_scores_rating (thang 5)")
    ax2.grid(axis="y", visible=False)

    fig.suptitle(f"KPI 5 - Mức hài lòng theo vùng ({config.get('city', '')}, snapshot {snap})", fontweight="bold", y=1.02)
    fig.text(0.5, -0.04, "Điểm màu xám = mẫu LLM nhỏ (< ngưỡng min_llm_reviews). Trục x không bắt đầu từ 0 để thấy chênh lệch; sentiment lệch mạnh về 'good' nên khác biệt giữa vùng thường nhỏ - xem thêm hình khía cạnh.",
             ha="center", fontsize=8, color=C_GREY)
    fig.tight_layout()
    saved.append(_save(fig, out_dir, "kpi5_positive_rate_by_area.png"))

    # 2. Heatmap: số review chê / 100 review theo vùng và khía cạnh
    g = asp[asp["snapshot"].astype(str) == snap]
    if not g.empty:
        pv = g.pivot_table(index="analysis_area", columns="aspect", values="negative_per_100", aggfunc="first")
        pv = pv[[c for c in ASPECT_LABELS if c in pv.columns]]
        n_rev = g.groupby("analysis_area")["n_llm_reviews"].first()
        order = [x for x in pv.index if x != "Toàn thành phố"] + (["Toàn thành phố"] if "Toàn thành phố" in pv.index else [])
        pv = pv.loc[order]
        fig, ax = plt.subplots(figsize=(10, 5.5))
        im = ax.imshow(pv.values, cmap="OrRd", aspect="auto", vmin=0)
        ax.set_xticks(range(pv.shape[1]))
        ax.set_xticklabels([ASPECT_LABELS[c] for c in pv.columns], rotation=25, ha="right")
        ax.set_yticks(range(pv.shape[0]))
        ax.set_yticklabels([f"{i} (n={int(n_rev[i])})" for i in pv.index])
        vmax = np.nanmax(pv.values) if np.isfinite(pv.values).any() else 1
        for i in range(pv.shape[0]):
            for j in range(pv.shape[1]):
                v = pv.values[i, j]
                if pd.notna(v):
                    ax.text(j, i, f"{v:.1f}", ha="center", va="center", fontsize=9, color="white" if v > vmax * 0.6 else "black")
        ax.grid(False)
        ax.spines[["left", "bottom"]].set_visible(False)
        fig.colorbar(im, ax=ax, shrink=0.8, label="Số review chê / 100 review")
        ax.set_title(f"KPI 5 - Phàn nàn theo khía cạnh và vùng ({config.get('city', '')}, snapshot {snap})")
        fig.text(0.5, -0.02, "Chỉ đếm review nhắc rõ khía cạnh đó với nhãn tiêu cực (LLM). Ô có ít review nên dao động mạnh.", ha="center", fontsize=8, color=C_GREY)
        fig.tight_layout()
        saved.append(_save(fig, out_dir, "kpi5_aspect_heatmap.png"))
    return saved


### KPI 6
PILLAR_LABELS = {"complaint": "Phàn nàn trong review", "capacity": "Quy mô nhóm khách", "turnover": "Quay vòng khách",
                 "host": "Chủ nhà / xác minh", "service": "Phản hồi & giao tiếp"}
PILLAR_COLORS = {"complaint": C_BAD, "capacity": C_ACCENT, "turnover": "#d4a72c", "host": C_MAIN, "service": C_GREY}
THEME_LABELS = {"noise": "Ồn ào", "party": "Tiệc tùng", "theft": "Trộm cắp", "unsafe": "Mất an toàn", "police": "Công an"}
THEME_COLORS = {"noise": "#16a085", "party": "#8e44ad", "theft": "#2c3e50", "unsafe": "#6d4c41", "police": "#e84393"}


def plot_kpi_6(in_dir: Path, out_dir: Path, config: dict) -> list:
    area = _read(in_dir / "kpi_6_by_area.csv")
    lst = _read(in_dir / "kpi_6_listings.csv")
    year = _read(in_dir / "kpi_6_complaints_by_year.csv")
    saved = []
    latest = _latest(area)
    city = config.get("city", "")

    # 1. Rủi ro theo vùng (xếp trục y: A01 -> A08 từ trên xuống dưới)
    a = area[area["snapshot"].astype(str) == latest].sort_values("risk_mean")
    area_order = _sort_areas(a["analysis_area"])
    a["analysis_area"] = pd.Categorical(a["analysis_area"].astype(str), categories=area_order, ordered=True)
    a = a.sort_values("analysis_area")

    ypos = list(range(len(a)))
    labels = [f"{r.analysis_area} (n={int(r.n_listings)})" for r in a.itertuples()]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5.5), sharey=True)
    left = np.zeros(len(a))
    for p, lab in PILLAR_LABELS.items():
        col = f"contrib_{p}"
        if col not in a.columns:
            continue
        vals = a[col].fillna(0).to_numpy()
        ax1.barh(ypos, vals, left=left, color=PILLAR_COLORS[p], label=lab)
        left += vals
    for y, tot, hr in zip(ypos, left, a["high_risk_share"]):
        ax1.annotate(f"{tot:.2f} · {hr:.0%} listing rủi ro cao", (tot, y), va="center", fontsize=8, xytext=(4, 0), textcoords="offset points")
    ax1.set_xlim(0, max(left.max(), 0.1) * 1.45)
    ax1.set_yticks(ypos)
    ax1.set_yticklabels(labels)
    ax1.invert_yaxis()  # A01 ở trên cùng, A08 ở dưới cùng
    ax1.set_xlabel("Điểm rủi ro trung bình (0-1)")
    ax1.set_title("Điểm rủi ro theo vùng và cơ cấu")
    ax1.legend(frameon=False, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=3)
    ax1.grid(axis="y", visible=False)

    left = np.zeros(len(a))
    for t, lab in THEME_LABELS.items():
        col = f"rate_{t}"
        if col not in a.columns:
            continue
        vals = (a[col].fillna(0) * 100).to_numpy()
        ax2.barh(ypos, vals, left=left, color=THEME_COLORS[t], label=lab)
        left += vals
    ax2.set_xlim(0, max(left.max(), 1) * 1.25)
    ax2.set_xlabel("Số lượt nhắc phàn nàn / 100 review")
    ax2.set_title("Từ khóa phàn nàn trong review")
    ax2.legend(frameon=False, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=5)
    ax2.grid(axis="y", visible=False)

    fig.suptitle(f"KPI 6 - Rủi ro xung đột dân cư và an ninh ({city}, snapshot {latest})", fontweight="bold", y=1.02)
    fig.text(0.5, -0.1, "Điểm rủi ro mang tính tương đối theo snapshot, không phải xác suất; tổng các thanh bên phải có thể vượt tỷ lệ chung do 1 review có nhiều chủ đề.",
             ha="center", fontsize=8, color=C_GREY)
    fig.tight_layout()
    saved.append(_save(fig, out_dir, "kpi6_risk_by_area.png"))

    # 2. Bản đồ listing rủi ro + xu hướng phàn nàn theo năm
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6), gridspec_kw={"width_ratios": [1.15, 1]})
    p = lst[lst["snapshot"].astype(str) == latest].dropna(subset=["latitude", "longitude", "risk_score"])
    p = p.sort_values("risk_score")
    gdf = _load_basemap(config, latest)
    _apply_basemap(ax1, gdf, p["longitude"], p["latitude"])

    sc = _draw_map(ax1, p["longitude"], p["latitude"], p["risk_score"], cmap="YlOrRd",size=18, alpha=0.75, zorder=2)
    
    fig.colorbar(sc, ax=ax1, shrink=0.75, pad=0.02, label="Điểm rủi ro (0-1)")
    ax1.set_title("Bản đồ điểm rủi ro từng listing")

    y = year[year["n_reviews"] >= 30].sort_values("year")       # năm quá ít review thì tỷ lệ không đáng tin
    for t, lab in THEME_LABELS.items():
        col = f"rate_{t}"
        if col in y.columns and y[col].fillna(0).sum() > 0:
            ax2.plot(y["year"], y[col] * 100, marker="o", lw=2, color=THEME_COLORS[t], label=lab)
    if "rate_any" in y.columns:
        ax2.plot(y["year"], y["rate_any"] * 100, color="black", lw=1.5, ls="--", label="Có ít nhất một phàn nàn")
    top = max([(y[f"rate_{t}"] * 100).max() for t in list(THEME_LABELS) + ["any"] if f"rate_{t}" in y.columns] + [1])
    ax2.set_ylim(0, top * 1.35)
    ax2.xaxis.set_major_locator(plt.MaxNLocator(integer=True))
    ax2.set_ylabel("% review có từ khóa phàn nàn")
    ax2.set_title("Xu hướng phàn nàn theo năm review")
    ax2.legend(frameon=False, fontsize=8)
    ax3 = ax2.twinx()
    ax3.bar(y["year"], y["n_reviews"], color=C_GREY, alpha=0.15, width=0.6)
    ax3.set_ylabel("Số review (cột mờ)", color=C_GREY)
    ax3.grid(False)
    ax3.spines["right"].set_visible(True)

    fig.suptitle(f"KPI 6 - Vị trí rủi ro và xu hướng phàn nàn ({city})", fontweight="bold", y=1.02)
    fig.text(0.5, -0.03, "Chỉ vẽ năm có ≥ 30 review. Từ khóa TA có xử lý phủ định (vd 'no noise'); độ chính xác với nhãn LLM xem kpi_6_keyword_check.csv.", 
             ha="center", fontsize=8, color=C_GREY)
    fig.tight_layout()
    saved.append(_save(fig, out_dir, "kpi6_risk_map_trend.png"))
    return saved

### thêm kpi ds
PLOTTERS = [plot_kpi_1, plot_kpi_2, plot_kpi_3, plot_kpi_4, plot_kpi_5, plot_kpi_6]

# Cập nhật danh sách này khi thêm hoặc đổi tên biểu đồ.
EXPECTED_FIGURES = {
    "kpi1_listing_growth.png",
    "kpi2_revenue_daily.png",
    "kpi2_revenue_monthly.png",
    "kpi3_host_concentration.png",
    "kpi4_revenue_map.png",
    "kpi4_revenue_by_region.png",
    "kpi5_positive_rate_by_area.png",
    "kpi5_aspect_heatmap.png",
    "kpi6_risk_by_area.png",
    "kpi6_risk_map_trend.png",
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