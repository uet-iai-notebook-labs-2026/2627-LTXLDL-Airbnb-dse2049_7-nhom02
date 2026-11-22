"""
Tao notebook notebooks/demo_kpi1_visualizations.ipynb
Trinh bay chi tiet 2 phuong an thiet ke bieu do KPI 1 khi bo IQR
"""

import json
import base64
import io
from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

def fig_to_base64(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format='png', dpi=150, bbox_inches='tight')
    buf.seek(0)
    data = base64.b64encode(buf.read()).decode('utf-8')
    plt.close(fig)
    return data

# Du lieu chuan khong dung IQR
snapshots = ['2025-09-28', '2025-12-29', '2026-03-30', '2026-06-29']
labels_snap = [
    '2025-09-28\n(Mùa Xuân)',
    '2025-12-29\n(Mùa Hè - Đỉnh)',
    '2026-03-30\n(Mùa Thu)',
    '2026-06-29\n(Mùa Đông - Đáy)'
]
n_listings = [964, 1000, 966, 960]
n_active = [961, 1000, 965, 956]
n_new = [0, 36, 0, 3]
n_dropped = [0, 0, 34, 9]
growth_pct = [None, 4.06, -3.50, -0.93]

C_NAVY = "#1B365D"
C_ORANGE = "#E65100"
C_GREEN = "#2E7D32"
C_RED = "#C62828"
C_GREY = "#616161"
C_LIGHT_BLUE = "#E3F2FD"

# 1. Ve Phuong an 1: Line / Area Chart with Zoom Y
fig1, axes1 = plt.subplots(1, 2, figsize=(13.5, 4.8), gridspec_kw={'width_ratios': [1.15, 1]})

# Subplot 1: Line / Area
ax1 = axes1[0]
x_idx = np.arange(len(snapshots))
ax1.plot(x_idx, n_active, marker='o', markersize=8, color=C_NAVY, linewidth=2.5, label='Căn hộ đang hoạt động (Active)')
ax1.fill_between(x_idx, n_active, 920, color=C_LIGHT_BLUE, alpha=0.5)

# Duong net dut tong listing de tham chieu
ax1.plot(x_idx, n_listings, linestyle='--', color=C_GREY, alpha=0.5, label='Tổng số căn hộ (Total)')

# Annotations
for i, (x_pos, val, tot) in enumerate(zip(x_idx, n_active, n_listings)):
    pct = (val / tot) * 100
    if i == 1: # Đỉnh hè
        text = f"{val:,}\n({pct:.1f}%)\n▲ +4.1% Đỉnh Hè"
        ax1.annotate(text, (x_pos, val), xytext=(0, 10), textcoords="offset points",
                     ha='center', va='bottom', fontsize=9, fontweight='bold', color=C_ORANGE)
    elif i == 2: # Thu
        text = f"{val:,} ({pct:.1f}%)\n▼ -3.5%"
        ax1.annotate(text, (x_pos, val), xytext=(0, -22), textcoords="offset points",
                     ha='center', va='top', fontsize=8.5, color=C_RED)
    elif i == 3: # Đông
        text = f"{val:,} ({pct:.1f}%)\n▼ -0.9% Đáy Đông"
        ax1.annotate(text, (x_pos, val), xytext=(0, -22), textcoords="offset points",
                     ha='center', va='top', fontsize=8.5, color=C_RED)
    else:
        text = f"{val:,}\n({pct:.1f}%)"
        ax1.annotate(text, (x_pos, val), xytext=(0, 10), textcoords="offset points",
                     ha='center', va='bottom', fontsize=8.5, color=C_NAVY)

ax1.set_xticks(x_idx)
ax1.set_xticklabels(labels_snap, fontsize=9)
ax1.set_ylim(920, 1045)
ax1.set_ylabel("Số lượng căn hộ", fontsize=10, fontweight='bold', color=C_NAVY)
ax1.set_title("Phương án 1: Xu hướng nguồn cung theo chu kỳ mùa vụ\n(Zoom trục Y từ 920 đến 1.045)", fontsize=11, fontweight='bold')
ax1.grid(True, linestyle=':', alpha=0.6)
ax1.legend(loc='upper left', framealpha=0.9, fontsize=8.5)

# Subplot 2: Bien dong moi / bien mat
ax2 = axes1[1]
sub_x = [1, 2, 3]
sub_labels = [
    '2025-12-29\nactive +4.1%',
    '2026-03-30\nactive -3.5%',
    '2026-06-29\nactive -0.9%'
]
w = 0.35
b_new = ax2.bar([i - w/2 for i in range(len(sub_x))], [n_new[i] for i in sub_x], w, color=C_GREEN, label='Listing mới gia nhập')
b_drop = ax2.bar([i + w/2 for i in range(len(sub_x))], [-n_dropped[i] for i in sub_x], w, color=C_RED, label='Listing rời thị trường')

# Nhãn số
for b in b_new:
    h = b.get_height()
    if h > 0:
        ax2.annotate(f"+{h:.0f}", (b.get_x() + b.get_width()/2, h), xytext=(0, 3), textcoords="offset points",
                     ha='center', va='bottom', fontsize=9, fontweight='bold', color=C_GREEN)
for b in b_drop:
    h = b.get_height()
    if abs(h) > 0:
        ax2.annotate(f"-{abs(h):.0f}", (b.get_x() + b.get_width()/2, h), xytext=(0, -4), textcoords="offset points",
                     ha='center', va='top', fontsize=9, fontweight='bold', color=C_RED)

ax2.axhline(0, color='black', linewidth=0.8)
ax2.set_xticks(range(len(sub_x)))
ax2.set_xticklabels(sub_labels, fontsize=9)
ax2.set_ylim(-45, 48)
ax2.set_ylabel("Số căn biến động ròng", fontsize=10, fontweight='bold', color=C_NAVY)
ax2.set_title("Biến động nguồn cung so với mốc trước", fontsize=11, fontweight='bold')
ax2.grid(True, linestyle=':', alpha=0.5, axis='y')
ax2.legend(loc='upper right', framealpha=0.9, fontsize=8.5)

fig1.tight_layout()
b64_img1 = fig_to_base64(fig1)

# 2. Ve Phuong an 2: Cot don toi gian + Badge % Active
fig2, axes2 = plt.subplots(1, 2, figsize=(13.5, 4.8), gridspec_kw={'width_ratios': [1.15, 1]})

ax1 = axes2[0]
colors_season = [C_NAVY, C_ORANGE, "#455A64", "#37474F"] # Màu nhấn mạnh mùa hè
bars = ax1.bar(x_idx, n_active, width=0.45, color=colors_season, edgecolor='none', alpha=0.9, label='Căn hộ đang hoạt động')

for i, (b, val, tot) in enumerate(zip(bars, n_active, n_listings)):
    pct = (val / tot) * 100
    # Số lượng
    ax1.annotate(f"{val:,}", (b.get_x() + b.get_width()/2, val), xytext=(0, 6), textcoords="offset points",
                 ha='center', va='bottom', fontsize=9.5, fontweight='bold', color=C_NAVY)
    # Badge % Active
    ax1.annotate(f"{pct:.1f}% Active", (b.get_x() + b.get_width()/2, val/2),
                 ha='center', va='center', fontsize=8.5, color='white', fontweight='bold',
                 bbox=dict(boxstyle='round,pad=0.2', facecolor='black', alpha=0.4, edgecolor='none'))

ax1.set_xticks(x_idx)
ax1.set_xticklabels(labels_snap, fontsize=9)
ax1.set_ylim(0, 1180)
ax1.set_ylabel("Số lượng căn hộ", fontsize=10, fontweight='bold', color=C_NAVY)
ax1.set_title("Phương án 2: Cột đơn tối giản kèm huy hiệu tỷ lệ hoạt động\n(Loại bỏ cột trùng lặp thị giác)", fontsize=11, fontweight='bold')
ax1.grid(True, linestyle=':', alpha=0.5, axis='y')

# Subplot 2 giong phuong an 1
ax2 = axes2[1]
b_new = ax2.bar([i - w/2 for i in range(len(sub_x))], [n_new[i] for i in sub_x], w, color=C_GREEN, label='Listing mới gia nhập')
b_drop = ax2.bar([i + w/2 for i in range(len(sub_x))], [-n_dropped[i] for i in sub_x], w, color=C_RED, label='Listing rời thị trường')
for b in b_new:
    h = b.get_height()
    if h > 0:
        ax2.annotate(f"+{h:.0f}", (b.get_x() + b.get_width()/2, h), xytext=(0, 3), textcoords="offset points",
                     ha='center', va='bottom', fontsize=9, fontweight='bold', color=C_GREEN)
for b in b_drop:
    h = b.get_height()
    if abs(h) > 0:
        ax2.annotate(f"-{abs(h):.0f}", (b.get_x() + b.get_width()/2, h), xytext=(0, -4), textcoords="offset points",
                     ha='center', va='top', fontsize=9, fontweight='bold', color=C_RED)

ax2.axhline(0, color='black', linewidth=0.8)
ax2.set_xticks(range(len(sub_x)))
ax2.set_xticklabels(sub_labels, fontsize=9)
ax2.set_ylim(-45, 48)
ax2.set_ylabel("Số căn biến động ròng", fontsize=10, fontweight='bold', color=C_NAVY)
ax2.set_title("Biến động nguồn cung so với mốc trước", fontsize=11, fontweight='bold')
ax2.grid(True, linestyle=':', alpha=0.5, axis='y')
ax2.legend(loc='upper right', framealpha=0.9, fontsize=8.5)

fig2.tight_layout()
b64_img2 = fig_to_base64(fig2)

# Tao Notebook Structure
nb = {
    "cells": [
        {
            "cell_type": "markdown",
            "metadata": {},
            "source": [
                "# ĐỀ XUẤT 2 PHƯƠNG ÁN THIẾT KẾ LẠI BIỂU ĐỒ KPI 1\n",
                "## (Khi loại bỏ lọc ngoại lai IQR ở tầng tính toán chỉ số)\n",
                "\n",
                "### 1. Vấn đề của biểu đồ cũ khi bỏ IQR:\n",
                "- Khi bỏ lọc IQR giá ở KPI, tỷ lệ căn hộ đang hoạt động (`is_active`) đạt **99.6% – 100%** tổng nguồn cung.\n",
                "- Nếu tiếp tục vẽ 2 cột *Tổng listing* và *Đang hoạt động* cạnh nhau từ trục 0:\n",
                "  - Hai cột **bằng khít nhau** (964 vs 961, 1000 vs 1000, 966 vs 965, 960 vs 956) gây **trùng lặp thị giác nghiêm trọng**.\n",
                "  - Trục Y kéo từ 0 đến 1.200 làm độ biến thiên 36 căn mùa hè bị nén bẹp dí, nhìn 4 mốc phẳng lì như nhau.\n",
                "\n",
                "Dưới đây là mã nguồn Python và kết quả hiển thị của **2 Phương án thiết kế lại** để nhóm lựa chọn:"
            ]
        },
        {
            "cell_type": "code",
            "execution_count": 1,
            "metadata": {},
            "outputs": [],
            "source": [
                "import matplotlib.pyplot as plt\n",
                "import numpy as np\n",
                "import pandas as pd\n",
                "\n",
                "# Thiết lập dữ liệu chuẩn KPI 1 (Khi bỏ lọc IQR giá)\n",
                "snapshots = ['2025-09-28', '2025-12-29', '2026-03-30', '2026-06-29']\n",
                "labels_snap = [\n",
                "    '2025-09-28\\n(Mùa Xuân)',\n",
                "    '2025-12-29\\n(Mùa Hè - Đỉnh)',\n",
                "    '2026-03-30\\n(Mùa Thu)',\n",
                "    '2026-06-29\\n(Mùa Đông - Đáy)'\n",
                "]\n",
                "n_listings = [964, 1000, 966, 960]\n",
                "n_active = [961, 1000, 965, 956]\n",
                "n_new = [0, 36, 0, 3]\n",
                "n_dropped = [0, 0, 34, 9]\n",
                "\n",
                "C_NAVY = '#1B365D'\n",
                "C_ORANGE = '#E65100'\n",
                "C_GREEN = '#2E7D32'\n",
                "C_RED = '#C62828'\n",
                "C_GREY = '#616161'\n",
                "C_LIGHT_BLUE = '#E3F2FD'\n",
                "print('Dữ liệu sẵn sàng!')"
            ]
        },
        {
            "cell_type": "markdown",
            "metadata": {},
            "source": [
                "---\n",
                "## PHƯƠNG ÁN 1: Biểu đồ đường kết hợp diện tích (Area / Line Chart with Zoom Y-Axis)\n",
                "> ⭐ **Khuyên dùng nhất cho Báo cáo chính thức**:\n",
                "> - Chuyển sang biểu đồ đường có điểm chấm nổi bật và gradient màu xanh dịu mắt bên dưới.\n",
                "> - **Trục Y zoom từ 920 đến 1.045**: Thể hiện cực kỳ rõ rệt **ngọn sóng mùa hè** đạt đỉnh 1.000 căn (+4.1%) và dốc trượt mùa thu/mùa đông.\n",
                "> - Loại bỏ hoàn toàn sự thô kệch của việc đặt 2 cột giống hệt nhau."
            ]
        },
        {
            "cell_type": "code",
            "execution_count": 2,
            "metadata": {},
            "outputs": [
                {
                    "data": {
                        "image/png": b64_img1,
                        "text/plain": ["<Figure size 1350x480 with 2 Axes>"]
                    },
                    "metadata": {},
                    "output_type": "display_data"
                }
            ],
            "source": [
                "# Mã vẽ Phương án 1\n",
                "fig1, axes1 = plt.subplots(1, 2, figsize=(13.5, 4.8), gridspec_kw={'width_ratios': [1.15, 1]})\n",
                "\n",
                "# Subplot 1: Xu hướng đường có vùng đổ bóng\n",
                "ax1 = axes1[0]\n",
                "x_idx = np.arange(len(snapshots))\n",
                "ax1.plot(x_idx, n_active, marker='o', markersize=8, color=C_NAVY, linewidth=2.5, label='Căn hộ đang hoạt động (Active)')\n",
                "ax1.fill_between(x_idx, n_active, 920, color=C_LIGHT_BLUE, alpha=0.5)\n",
                "ax1.plot(x_idx, n_listings, linestyle='--', color=C_GREY, alpha=0.5, label='Tổng số căn hộ (Total)')\n",
                "\n",
                "for i, (x_pos, val, tot) in enumerate(zip(x_idx, n_active, n_listings)):\n",
                "    pct = (val / tot) * 100\n",
                "    if i == 1:\n",
                "        text = f\"{val:,}\\n({pct:.1f}%)\\n▲ +4.1% Đỉnh Hè\"\n",
                "        ax1.annotate(text, (x_pos, val), xytext=(0, 10), textcoords='offset points',\n",
                "                     ha='center', va='bottom', fontsize=9, fontweight='bold', color=C_ORANGE)\n",
                "    elif i == 2:\n",
                "        text = f\"{val:,} ({pct:.1f}%)\\n▼ -3.5%\"\n",
                "        ax1.annotate(text, (x_pos, val), xytext=(0, -22), textcoords='offset points',\n",
                "                     ha='center', va='top', fontsize=8.5, color=C_RED)\n",
                "    elif i == 3:\n",
                "        text = f\"{val:,} ({pct:.1f}%)\\n▼ -0.9% Đáy Đông\"\n",
                "        ax1.annotate(text, (x_pos, val), xytext=(0, -22), textcoords='offset points',\n",
                "                     ha='center', va='top', fontsize=8.5, color=C_RED)\n",
                "    else:\n",
                "        text = f\"{val:,}\\n({pct:.1f}%)\"\n",
                "        ax1.annotate(text, (x_pos, val), xytext=(0, 10), textcoords='offset points',\n",
                "                     ha='center', va='bottom', fontsize=8.5, color=C_NAVY)\n",
                "\n",
                "ax1.set_xticks(x_idx)\n",
                "ax1.set_xticklabels(labels_snap, fontsize=9)\n",
                "ax1.set_ylim(920, 1045)\n",
                "ax1.set_ylabel('Số lượng căn hộ', fontsize=10, fontweight='bold', color=C_NAVY)\n",
                "ax1.set_title('Phương án 1: Xu hướng nguồn cung theo chu kỳ mùa vụ\\n(Zoom trục Y từ 920 đến 1.045)', fontsize=11, fontweight='bold')\n",
                "ax1.grid(True, linestyle=':', alpha=0.6)\n",
                "ax1.legend(loc='upper left', framealpha=0.9, fontsize=8.5)\n",
                "\n",
                "# Subplot 2: Biến động ròng\n",
                "ax2 = axes1[1]\n",
                "sub_x = [1, 2, 3]\n",
                "sub_labels = ['2025-12-29\\nactive +4.1%', '2026-03-30\\nactive -3.5%', '2026-06-29\\nactive -0.9%']\n",
                "w = 0.35\n",
                "b_new = ax2.bar([i - w/2 for i in range(len(sub_x))], [n_new[i] for i in sub_x], w, color=C_GREEN, label='Listing mới gia nhập')\n",
                "b_drop = ax2.bar([i + w/2 for i in range(len(sub_x))], [-n_dropped[i] for i in sub_x], w, color=C_RED, label='Listing rời thị trường')\n",
                "\n",
                "for b in b_new:\n",
                "    h = b.get_height()\n",
                "    if h > 0:\n",
                "        ax2.annotate(f'+{h:.0f}', (b.get_x() + b.get_width()/2, h), xytext=(0, 3), textcoords='offset points',\n",
                "                     ha='center', va='bottom', fontsize=9, fontweight='bold', color=C_GREEN)\n",
                "for b in b_drop:\n",
                "    h = b.get_height()\n",
                "    if abs(h) > 0:\n",
                "        ax2.annotate(f'-{abs(h):.0f}', (b.get_x() + b.get_width()/2, h), xytext=(0, -4), textcoords='offset points',\n",
                "                     ha='center', va='top', fontsize=9, fontweight='bold', color=C_RED)\n",
                "\n",
                "ax2.axhline(0, color='black', linewidth=0.8)\n",
                "ax2.set_xticks(range(len(sub_x)))\n",
                "ax2.set_xticklabels(sub_labels, fontsize=9)\n",
                "ax2.set_ylim(-45, 48)\n",
                "ax2.set_ylabel('Số căn biến động ròng', fontsize=10, fontweight='bold', color=C_NAVY)\n",
                "ax2.set_title('Biến động nguồn cung so với mốc trước', fontsize=11, fontweight='bold')\n",
                "ax2.grid(True, linestyle=':', alpha=0.5, axis='y')\n",
                "ax2.legend(loc='upper right', framealpha=0.9, fontsize=8.5)\n",
                "\n",
                "fig1.tight_layout()\n",
                "plt.show()"
            ]
        },
        {
            "cell_type": "markdown",
            "metadata": {},
            "source": [
                "---\n",
                "## PHƯƠNG ÁN 2: Biểu đồ cột đơn tối giản kèm huy hiệu tỷ lệ hoạt động (% Active Badge)\n",
                "> - Vẫn giữ dạng cột truyền thống nhưng **chỉ vẽ 1 cột duy nhất** cho nguồn cung hoạt động.\n",
                "> - Nhấn mạnh màu sắc theo mùa vụ (Mùa hè màu cam ấm, mùa đông màu xanh mát).\n",
                "> - Trên đầu mỗi cột đính kèm huy hiệu đen mờ ghi rõ `% Active` (99.7% – 100.0%)."
            ]
        },
        {
            "cell_type": "code",
            "execution_count": 3,
            "metadata": {},
            "outputs": [
                {
                    "data": {
                        "image/png": b64_img2,
                        "text/plain": ["<Figure size 1350x480 with 2 Axes>"]
                    },
                    "metadata": {},
                    "output_type": "display_data"
                }
            ],
            "source": [
                "# Mã vẽ Phương án 2\n",
                "fig2, axes2 = plt.subplots(1, 2, figsize=(13.5, 4.8), gridspec_kw={'width_ratios': [1.15, 1]})\n",
                "\n",
                "ax1 = axes2[0]\n",
                "colors_season = [C_NAVY, C_ORANGE, '#455A64', '#37474F']\n",
                "bars = ax1.bar(x_idx, n_active, width=0.45, color=colors_season, edgecolor='none', alpha=0.9, label='Căn hộ đang hoạt động')\n",
                "\n",
                "for i, (b, val, tot) in enumerate(zip(bars, n_active, n_listings)):\n",
                "    pct = (val / tot) * 100\n",
                "    ax1.annotate(f\"{val:,}\", (b.get_x() + b.get_width()/2, val), xytext=(0, 6), textcoords='offset points',\n",
                "                 ha='center', va='bottom', fontsize=9.5, fontweight='bold', color=C_NAVY)\n",
                "    ax1.annotate(f\"{pct:.1f}% Active\", (b.get_x() + b.get_width()/2, val/2),\n",
                "                 ha='center', va='center', fontsize=8.5, color='white', fontweight='bold',\n",
                "                 bbox=dict(boxstyle='round,pad=0.2', facecolor='black', alpha=0.4, edgecolor='none'))\n",
                "\n",
                "ax1.set_xticks(x_idx)\n",
                "ax1.set_xticklabels(labels_snap, fontsize=9)\n",
                "ax1.set_ylim(0, 1180)\n",
                "ax1.set_ylabel('Số lượng căn hộ', fontsize=10, fontweight='bold', color=C_NAVY)\n",
                "ax1.set_title('Phương án 2: Cột đơn tối giản kèm huy hiệu tỷ lệ hoạt động\\n(Loại bỏ cột trùng lặp thị giác)', fontsize=11, fontweight='bold')\n",
                "ax1.grid(True, linestyle=':', alpha=0.5, axis='y')\n",
                "\n",
                "# Subplot 2\n",
                "ax2 = axes2[1]\n",
                "b_new = ax2.bar([i - w/2 for i in range(len(sub_x))], [n_new[i] for i in sub_x], w, color=C_GREEN, label='Listing mới gia nhập')\n",
                "b_drop = ax2.bar([i + w/2 for i in range(len(sub_x))], [-n_dropped[i] for i in sub_x], w, color=C_RED, label='Listing rời thị trường')\n",
                "for b in b_new:\n",
                "    h = b.get_height()\n",
                "    if h > 0:\n",
                "        ax2.annotate(f'+{h:.0f}', (b.get_x() + b.get_width()/2, h), xytext=(0, 3), textcoords='offset points',\n",
                "                     ha='center', va='bottom', fontsize=9, fontweight='bold', color=C_GREEN)\n",
                "for b in b_drop:\n",
                "    h = b.get_height()\n",
                "    if abs(h) > 0:\n",
                "        ax2.annotate(f'-{abs(h):.0f}', (b.get_x() + b.get_width()/2, h), xytext=(0, -4), textcoords='offset points',\n",
                "                     ha='center', va='top', fontsize=9, fontweight='bold', color=C_RED)\n",
                "\n",
                "ax2.axhline(0, color='black', linewidth=0.8)\n",
                "ax2.set_xticks(range(len(sub_x)))\n",
                "ax2.set_xticklabels(sub_labels, fontsize=9)\n",
                "ax2.set_ylim(-45, 48)\n",
                "ax2.set_ylabel('Số căn biến động ròng', fontsize=10, fontweight='bold', color=C_NAVY)\n",
                "ax2.set_title('Biến động nguồn cung so với mốc trước', fontsize=11, fontweight='bold')\n",
                "ax2.grid(True, linestyle=':', alpha=0.5, axis='y')\n",
                "ax2.legend(loc='upper right', framealpha=0.9, fontsize=8.5)\n",
                "\n",
                "fig2.tight_layout()\n",
                "plt.show()"
            ]
        },
        {
            "cell_type": "markdown",
            "metadata": {},
            "source": [
                "---\n",
                "## 3. Tổng kết & So sánh lựa chọn\n",
                "\n",
                "| Tiêu chí | Phương án 1 (Area / Line Chart) | Phương án 2 (Single Bar + Badge) |\n",
                "| :--- | :--- | :--- |\n",
                "| **Khả năng làm nổi bật tính mùa vụ** | ⭐⭐⭐⭐⭐ **Cực kỳ xuất sắc** (thấy rõ ngọn sóng mùa hè) | ⭐⭐⭐ (Thấy qua màu sắc cột hè) |\n",
                "| **Loại bỏ trùng lặp cột** | ⭐⭐⭐⭐⭐ Hoàn toàn giải quyết | ⭐⭐⭐⭐⭐ Hoàn toàn giải quyết |\n",
                "| **Tính chuyên nghiệp trong Báo cáo** | ⭐⭐⭐⭐⭐ Chuẩn đồ thị chuỗi thời gian kinh tế | ⭐⭐⭐⭐ Dạng cột trực quan dễ hiểu |\n",
                "\n",
                "> 💡 **Khuyến nghị:** Nhóm nên chọn **Phương án 1** đưa vào tệp `src/viz.py` và báo cáo Word chính thức!"
            ]
        }
    ],
    "metadata": {
        "kernelspec": {
            "display_name": "Python 3",
            "language": "python",
            "name": "python3"
        },
        "language_info": {
            "codemirror_mode": {"name": "ipython", "version": 3},
            "file_extension": ".py",
            "mimetype": "text/x-python",
            "name": "python",
            "nbconvert_exporter": "python",
            "pygments_lexer": "ipython3",
            "version": "3.12.2"
        }
    },
    "nbformat": 4,
    "nbformat_minor": 4
}

out_path = Path("notebooks/demo_kpi1_visualizations.ipynb")
out_path.parent.mkdir(parents=True, exist_ok=True)
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(nb, f, ensure_ascii=False, indent=2)

print(f"[OK] Da tao thanh cong notebook tai: {out_path.resolve()}")
