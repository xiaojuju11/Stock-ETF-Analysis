"""Build the comprehensive, group-leader first-person academic report using the official
2026-2027 final exam cover template, all-black typography, blue academic tables,
zero headers/footers, no TOC page, and all 25 verified screenshots + 6 analytical figures."""

import json
from io import BytesIO
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(r"d:\Stock-ETF-Analysis")
COVER_DOCX = Path(
    r"C:\Users\郑小君\.gemini\antigravity\brain\b8446997-210c-4cc8-999c-0e36ab782a8b\.user_uploaded\media_1798901840681_03d407c4.docx"
)
IMG = ROOT / "docs" / "images"
SCRATCH = Path(
    r"C:\Users\郑小君\.gemini\antigravity\brain\b8446997-210c-4cc8-999c-0e36ab782a8b\scratch"
)
OUT = ROOT / "output" / "大作业优化版" / "同行研析-大作业报告-新封面组长详尽终版.docx"

SNAP = json.loads((SCRATCH / "snap2_full.json").read_text(encoding="utf-8"))
DEEP = json.loads((SCRATCH / "snap2_deep.json").read_text(encoding="utf-8"))

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

BLACK_HEX = "000000"
BLACK = RGBColor(0x00, 0x00, 0x00)
BLUE_LINE = "1D4E89"
BLUE_INNER = "C2D5EE"
HDR_FILL = "D6E4F7"
ALT_FILL = "F4F8FE"
BOX_FILL = "F3F7FD"
CONTENT_WIDTH_IN = 6.77  # A4 8.27 - 2 * 0.75 margins

ABSTRACT = (
    "围绕“同行业代表股相对行业 ETF 的风险收益差异”和“未来五日年化波动率能否被机器学习更准预测”两个问题，"
    "我们小组设计并实现了本地 HTTPS 财经数据分析系统“同行研析”。系统打通 18:00 自动与手动直抓当日行情、"
    "SQLite 双库隔离存储、六步清洗与脏数据验证、多级规整聚合、多频时序与组合回测、防泄漏回归预测及三格式导出，"
    "并完整实现权限、备份、加密、模型管理、动态行业池与代码快查。基于快照 #2（25,161 条），半导体与银行个股中位跑赢 ETF；"
    "月度再平衡后四组领先 ETF；随机森林测试 MAE 为 11.17（R²=0.411），较基线 14.18 降 21.2%。"
)


# ---------------------------------------------------------------------------
# Crisp publication-grade diagrams (pure black text, print-safe blue-gray palette)
# ---------------------------------------------------------------------------
def make_arch_diagram():
    fig, ax = plt.subplots(figsize=(9.4, 3.15), dpi=180)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 34)
    ax.axis("off")
    fig.patch.set_facecolor("white")

    layers = [
        (1.5, 17.5, 16.5, 13.5, "#F2F2F2", "1. 数据接入层", "腾讯日线 API\nAKShare 回退\n18:00 自动/手动当日\n--demo 离线回放"),
        (21.5, 17.5, 17.2, 13.5, "#EAEAEA", "2. 双库安全存储", "market.db（10 表）\nSHA-256 快照指纹\naccounts.db（3 表）\nFernet / Argon2id"),
        (42.2, 17.5, 17.0, 13.5, "#F2F2F2", "3. 清洗与分析层", "六步清洗与审计日志\n缺口不填零不插值\n连接 / 透视 / 聚合\n重采样 / 均线 / 回测"),
        (62.7, 17.5, 16.8, 13.5, "#EAEAEA", "4. 建模与预测层", "6 维特征工程\n70/15/15 防泄漏切分\n3 默认模型 + 基线\n动态注册新版本"),
        (83.0, 17.5, 15.5, 13.5, "#F2F2F2", "5. 展示与导出", "6 视图 HTTPS 大屏\n任意代码实时快查\nCSV / 7 表 Excel\nWord 中文报告"),
    ]
    for x, y, w, h, fill, title, body in layers:
        box = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.2,rounding_size=0.8",
                             facecolor=fill, edgecolor="#000000", lw=1.0)
        ax.add_patch(box)
        ax.plot([x + 0.8, x + w - 0.8], [y + h - 3.6, y + h - 3.6], color="#000000", lw=0.6)
        ax.text(x + w / 2, y + h - 1.9, title, ha="center", va="center",
                color="#000000", fontsize=8.4, fontweight="bold")
        ax.text(x + w / 2, y + h / 2 - 1.6, body, ha="center", va="center",
                color="#000000", fontsize=6.9, linespacing=1.48)
    for x1, x2 in [(18.2, 21.3), (38.9, 42.0), (59.4, 62.5), (79.7, 82.8)]:
        arr = FancyArrowPatch((x1, 24.2), (x2, 24.2), arrowstyle="-|>", mutation_scale=11,
                              color="#000000", lw=1.3)
        ax.add_patch(arr)

    bottom_box = FancyBboxPatch((1.5, 2.2), 97.0, 11.4, boxstyle="round,pad=0.2,rounding_size=0.8",
                                facecolor="#FAFAFA", edgecolor="#000000", lw=0.9)
    ax.add_patch(bottom_box)
    ax.text(50, 11.5, "横切安全与扩展模块（全部独立后端路由与 29 项单元测试覆盖）",
            ha="center", va="center", color="#000000", fontsize=8.3, fontweight="bold")
    badges = [
        (3.5, "HTTPS 全站强制\nEC SECP256R1 TLS"),
        (19.6, "RBAC 权限隔离\nadmin/user · 401/403"),
        (35.7, "定时备份与恢复\n每日 20:00 · 校验回滚"),
        (51.8, "操作审计日志\n独立库不随恢复回滚"),
        (67.9, "快照差异对比\n#2→#3 追踪复权修订"),
        (84.0, "动态行业池\nFernet 密文扩展"),
    ]
    for bx, label in badges:
        pill = FancyBboxPatch((bx, 3.8), 14.0, 5.5, boxstyle="round,pad=0.15,rounding_size=0.5",
                              facecolor="white", edgecolor="#555555", lw=0.75)
        ax.add_patch(pill)
        ax.text(bx + 7.0, 6.55, label, ha="center", va="center",
                color="#000000", fontsize=6.4, linespacing=1.42)

    buf = BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight", pad_inches=0.08)
    plt.close(fig)
    buf.seek(0)
    return buf


def make_missing_bar():
    names = ["恒瑞医药 600276", "隆基绿能 601012", "招商银行 600036", "中芯国际 688981", "中微公司 688012"]
    vals = [1, 1, 1, 6, 9]
    colors = ["#B8CBE3", "#B8CBE3", "#B8CBE3", "#4A729F", "#1D4E89"]
    fig, ax = plt.subplots(figsize=(6.9, 2.3), dpi=180)
    bars = ax.barh(names, vals, color=colors, height=0.55, edgecolor="#000000", linewidth=0.5)
    for b, v in zip(bars, vals):
        ax.text(v + 0.18, b.get_y() + b.get_height() / 2,
                f"{v} 天（{'末日复权价缺失剔除' if v == 1 else '源数据缺口'}）",
                va="center", fontsize=7.6, color="#000000")
    ax.set_xlim(0, 14.8)
    ax.set_title("快照 #2 透视矩阵 18 个缺失位置分布（坚持不填零、不插值）", loc="left", fontsize=9.3, fontweight="bold", color="#000000", pad=7)
    ax.set_xlabel("缺失交易日数（天）", fontsize=7.8, color="#000000")
    ax.grid(axis="x", color="#E0E0E0", lw=0.7)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color("#000000")
    ax.tick_params(labelsize=7.8, colors="#000000")
    buf = BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight", pad_inches=0.1)
    plt.close(fig)
    buf.seek(0)
    return buf


def make_yearly_sector_chart():
    years = DEEP["years"]
    sectors = ["银行", "新能源", "半导体", "白酒", "医药"]
    fig, axes = plt.subplots(1, 5, figsize=(9.8, 2.45), dpi=180, sharey=True)
    fig.patch.set_facecolor("white")
    w = 0.36
    x = np.arange(len(years))
    yp = {(r["sector"], r["kind"]): r["years"] for r in DEEP["yearly_pivot"]}
    for idx, sec in enumerate(sectors):
        ax = axes[idx]
        etf_v = [yp[(sec, "行业ETF")][y] for y in years]
        stk_v = [yp[(sec, "个股中位")][y] for y in years]
        ax.bar(x - w / 2, etf_v, w, label="行业 ETF", color="#B8CBE3", edgecolor="#1D4E89", linewidth=0.55)
        ax.bar(x + w / 2, stk_v, w, label="个股中位数", color="#2B2B2B", edgecolor="#000000", linewidth=0.55)
        ax.axhline(0, color="#000000", lw=0.7)
        ax.set_title(sec, fontsize=8.8, fontweight="bold", color="#000000", pad=4)
        ax.set_xticks(x, [y[2:] for y in years], fontsize=7.0, color="#000000")
        ax.grid(axis="y", color="#E5E5E5", lw=0.55)
        ax.set_axisbelow(True)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_color("#000000")
        ax.spines["bottom"].set_color("#000000")
        ax.tick_params(axis="y", labelsize=7.0, colors="#000000")
        if idx == 0:
            ax.set_ylabel("年度收益率（%）", fontsize=7.8, color="#000000")
    axes[0].set_ylim(-48, 72)
    handles, labels = axes[0].get_legend_handles_labels()
    leg = fig.legend(handles, labels, loc="upper right", ncol=2, frameon=False, fontsize=7.8, bbox_to_anchor=(0.99, 1.03))
    for t in leg.get_texts():
        t.set_color("#000000")
    fig.suptitle("2022—2026 五行业 ETF 与三只代表股中位数年度收益对比（快照 #2，横轴为年份后两位）",
                 x=0.02, ha="left", fontsize=9.2, fontweight="bold", color="#000000", y=1.02)
    plt.tight_layout(rect=[0, 0, 1, 0.94])
    buf = BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight", pad_inches=0.08)
    plt.close(fig)
    buf.seek(0)
    return buf


def make_backtest_grid():
    sectors = ["半导体", "医药", "银行", "新能源", "白酒"]
    fig, axes = plt.subplots(2, 3, figsize=(9.4, 4.35), dpi=180)
    fig.patch.set_facecolor("white")
    flat = axes.ravel()
    for i, sec in enumerate(sectors):
        ax = flat[i]
        cur = DEEP["bt_curves"][sec]
        t = np.arange(len(cur["days"]))
        ax.plot(t, cur["port"], color="#000000", lw=1.35, label=f"等权组合 ({cur['port_ret']:+.2f}%)")
        ax.plot(t, cur["etf"], color="#1D4E89", lw=1.15, ls="--", label=f"行业 ETF ({cur['etf_ret']:+.2f}%)")
        ax.axhline(100, color="#999999", lw=0.6, ls=":")
        ax.set_title(f"{sec}（{cur['n_days']} 共同日）", fontsize=8.4, fontweight="bold", color="#000000", pad=4)
        ticks = [0, len(t) // 2, len(t) - 1]
        ax.set_xticks(ticks, [cur["days"][k][2:] for k in ticks], fontsize=6.6, color="#000000")
        ax.tick_params(axis="y", labelsize=6.8, colors="#000000")
        if i % 3 == 0:
            ax.set_ylabel("归一化净值（起点=100）", fontsize=7.0, color="#000000")
        ax.grid(color="#EAEAEA", lw=0.55)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        leg = ax.legend(frameon=False, fontsize=6.5, loc="best")
        for txt in leg.get_texts():
            txt.set_color("#000000")
    ax_note = flat[5]
    ax_note.axis("off")
    ax_note.text(0.04, 0.88, "回测口径与核心观察", fontsize=8.8, fontweight="bold", color="#000000", va="top")
    ax_note.text(
        0.04, 0.72,
        "• 窗口：2025-12-15 至 2026-12-14\n"
        "• 规则：期初各 1/3 建仓，月末收盘恢复等权\n"
        "• 成本：未计佣金、印花税与滑点\n"
        "• 结果：4/5 行业等权组合跑赢对应 ETF\n"
        "  半导体 +10.33 pct | 医药 +9.46 pct\n"
        "  银行 +2.80 pct | 新能源 +1.06 pct\n"
        "  白酒 −1.57 pct\n"
        "• 提示：新能源虽相对领先，绝对仍亏 32.39%",
        fontsize=6.9, color="#000000", va="top", linespacing=1.55,
    )
    fig.suptitle("五行业月度再平衡三股等权组合 vs 行业 ETF 累计净值曲线（快照 #2）",
                 x=0.02, ha="left", fontsize=9.4, fontweight="bold", color="#000000", y=1.01)
    plt.tight_layout(rect=[0, 0, 1, 0.96])
    buf = BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight", pad_inches=0.08)
    plt.close(fig)
    buf.seek(0)
    return buf


def make_model_mae_chart():
    labels = ["历史基线\n(vol5)", "岭回归\n(α=5)", "梯度提升\n(48 棵树)", "随机森林\n(验证优选)"]
    val_mae = [11.85, 10.03, 9.70, 9.54]
    test_mae = [14.18, 11.45, 11.27, 11.17]
    x = [0, 1, 2, 3]
    w = 0.34
    fig, ax = plt.subplots(figsize=(6.9, 2.4), dpi=180)
    b1 = ax.bar([i - w / 2 for i in x], val_mae, w, label="验证集 MAE", color="#B8CBE3", edgecolor="#1D4E89", linewidth=0.55)
    b2 = ax.bar([i + w / 2 for i in x], test_mae, w, label="独立测试集 MAE", color="#2B2B2B", edgecolor="#000000", linewidth=0.55)
    for b in list(b1) + list(b2):
        h = b.get_height()
        ax.text(b.get_x() + b.get_width() / 2, h + 0.25, f"{h:.2f}", ha="center", va="bottom", fontsize=7.4, color="#000000")
    ax.set_xticks(x, labels, fontsize=8.0, color="#000000")
    ax.set_ylim(0, 17.2)
    ax.set_ylabel("MAE（波动率百分点）", fontsize=7.8, color="#000000")
    ax.set_title("快照 #2 四种方法验证集与独立测试集 MAE 对比（越低越优）", loc="left", fontsize=9.3, fontweight="bold", color="#000000", pad=7)
    leg = ax.legend(frameon=False, fontsize=7.8, loc="upper right", ncol=2)
    for t in leg.get_texts():
        t.set_color("#000000")
    ax.grid(axis="y", color="#E0E0E0", lw=0.7)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color("#000000")
    ax.tick_params(labelsize=7.8, colors="#000000")
    buf = BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight", pad_inches=0.1)
    plt.close(fig)
    buf.seek(0)
    return buf


def make_rf_diag_chart():
    act = np.array(DEEP["rf_scatter"]["actual"])
    pred = np.array(DEEP["rf_scatter"]["pred"])
    err = np.array(DEEP["rf_scatter"]["err"])

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(8.8, 3.0), dpi=180)
    fig.patch.set_facecolor("white")

    ax1.scatter(act, pred, s=5, alpha=0.35, color="#1D4E89", edgecolors="none", label="测试样本 (n=3,497)")
    lim = 140
    ax1.plot([0, lim], [0, lim], color="#000000", lw=1.0, ls="--", label="理想对角线 (y=x)")
    ax1.set_xlim(0, 145)
    ax1.set_ylim(0, 115)
    ax1.set_xlabel("实际未来 5 日年化波动率（%）", fontsize=7.8, color="#000000")
    ax1.set_ylabel("随机森林预测波动率（%）", fontsize=7.8, color="#000000")
    ax1.set_title("(a) 预测值 vs 实际值（极端尖峰期存在系统低估）", fontsize=8.6, fontweight="bold", color="#000000", pad=6)
    ax1.grid(color="#EAEAEA", lw=0.6)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    leg1 = ax1.legend(frameon=False, fontsize=7.2, loc="upper left")
    for t in leg1.get_texts():
        t.set_color("#000000")
    ax1.tick_params(labelsize=7.3, colors="#000000")

    clipped = np.clip(err, -60, 40)
    ax2.hist(clipped, bins=36, color="#B8CBE3", edgecolor="#1D4E89", linewidth=0.5, label="残差 (预测−实际)")
    ax2.axvline(0, color="#000000", lw=1.0, ls="--", label="零误差线")
    ax2.axvline(float(np.mean(err)), color="#333333", lw=1.0, ls="-", label=f"均值 {np.mean(err):.2f} pct")
    ax2.set_xlabel("预测残差（波动率百分点，截断至 [-60, 40]）", fontsize=7.8, color="#000000")
    ax2.set_ylabel("样本频数", fontsize=7.8, color="#000000")
    ax2.set_title("(b) 测试集残差分布（左偏尾源自极端尖峰）", fontsize=8.6, fontweight="bold", color="#000000", pad=6)
    ax2.grid(axis="y", color="#EAEAEA", lw=0.6)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    leg2 = ax2.legend(frameon=False, fontsize=7.2, loc="upper left")
    for t in leg2.get_texts():
        t.set_color("#000000")
    ax2.tick_params(labelsize=7.3, colors="#000000")

    plt.tight_layout(w_pad=2.0)
    buf = BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight", pad_inches=0.08)
    plt.close(fig)
    buf.seek(0)
    return buf


# ---------------------------------------------------------------------------
# Cover filling, header/footer removal & strict XML formatting helpers
# ---------------------------------------------------------------------------
def clear_header_footer_completely(section):
    """Strip all text, fields, borders and lines from both header and footer."""
    section.different_first_page_header_footer = False
    for part in (section.header, section.footer, section.first_page_header, section.first_page_footer):
        if part is None:
            continue
        part.is_linked_to_previous = False
        el = part._element
        for child in list(el):
            el.remove(child)
        # Keep a single minimal empty paragraph (valid OOXML requires >=1 block child)
        p = OxmlElement("w:p")
        el.append(p)


def populate_exam_cover(doc):
    """Fill the uploaded official 2026-2027 final exam cover cleanly without altering its layout."""
    # 1. Fill Paragraph 8 (题目) cleanly aligned with 课程代码 (left=1260 dxa)
    p_title = doc.paragraphs[8]
    for child in list(p_title._p):
        if child.tag != qn("w:pPr"):
            p_title._p.remove(child)
    pPr = p_title._p.get_or_add_pPr()
    for tag in ("w:ind", "w:jc", "w:spacing"):
        for old in list(pPr.findall(qn(tag))):
            pPr.remove(old)
    pPr.append(parse_xml(f'<w:ind {nsdecls("w")} w:left="1260" w:right="540" w:firstLine="0" w:hanging="0"/>'))
    pPr.append(parse_xml(f'<w:jc {nsdecls("w")} w:val="left"/>'))
    pPr.append(parse_xml(f'<w:spacing {nsdecls("w")} w:line="360" w:lineRule="auto"/>'))

    r_lbl = p_title.add_run("题目：")
    r_lbl.font.name = "黑体"
    r_lbl.font.size = Pt(14.5)
    r_lbl.font.color.rgb = BLACK
    r_lbl._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "黑体")

    r_val = p_title.add_run(" 基于 Python 的股票与行业 ETF 风险收益对比分析及预测系统 ")
    r_val.font.name = "黑体"
    r_val.font.size = Pt(14.0)
    r_val.underline = True
    r_val.font.color.rgb = BLACK
    r_val._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "黑体")

    # 2. Fill the 4 member rows in Cover Table 0
    tb = doc.tables[0]
    members = [
        ("0242233", "郑小君（组长）", "软件与物联网工程学院", "软件工程", "37%"),
        ("0242264", "何芝宇", "软件与物联网工程学院", "软件工程", "21%"),
        ("0242262", "刘怡璐", "软件与物联网工程学院", "软件工程", "21%"),
        ("0242254", "魏若欣", "软件与物联网工程学院", "软件工程", "21%"),
    ]
    for idx, row_vals in enumerate(members, start=1):
        row = tb.rows[idx]
        for c_idx, text in enumerate(row_vals):
            cell = row.cells[c_idx]
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = cell.paragraphs[0]
            for child in list(p._p):
                if child.tag != qn("w:pPr"):
                    p._p.remove(child)
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            set_zero_indent(p)
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.15
            sz = 10.5 if c_idx in (1, 2) and len(text) >= 6 else 12.0
            r = p.add_run(text)
            r.font.name = "Times New Roman"
            r.font.size = Pt(sz)
            r.font.color.rgb = BLACK
            r._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "宋体")

    # 3. Tighten trailing blank paragraph after Cover Table 0 so Page 1 never spills a blank page
    if len(doc.paragraphs) > 15:
        p_tail = doc.paragraphs[-1]
        p_tail.paragraph_format.space_before = Pt(0)
        p_tail.paragraph_format.space_after = Pt(0)
        p_tail.paragraph_format.line_spacing = Pt(2)

    # 4. Clear Section 0 header & footer completely (remove stray "1" on cover)
    clear_header_footer_completely(doc.sections[0])


def _find_style_by_name(doc, target_lower):
    for st in doc.styles:
        if (st.name or "").strip().lower() == target_lower:
            return st
    return None


def configure_styles_all_black(doc):
    # Keep Normal clean and black without shrinking cover spacer lines awkwardly
    for target_lower, fallback_name, sz, bold in [
        ("heading 1", "Heading 1", 13.5, True),
        ("heading 2", "Heading 2", 10.8, True),
    ]:
        st = _find_style_by_name(doc, target_lower)
        if st is None:
            st = doc.styles.add_style(fallback_name, WD_STYLE_TYPE.PARAGRAPH)
        st.font.name = "Calibri"
        st.font.size = Pt(sz)
        st.font.bold = bold
        st.font.color.rgb = BLACK
        st.element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
        pPr = st.element.get_or_add_pPr()
        for old in list(pPr.findall(qn("w:ind"))):
            pPr.remove(old)
        pPr.append(parse_xml(f'<w:ind {nsdecls("w")} w:left="0" w:right="0" w:firstLine="0" w:hanging="0"/>'))
    settings = doc.settings.element
    for old in list(settings.findall(qn("w:updateFields"))):
        settings.remove(old)


def set_run_font(run, size=9.5, bold=False, name="Calibri", east="Microsoft YaHei"):
    run.font.size = Pt(size)
    run.bold = bold
    run.font.color.rgb = BLACK
    run.font.name = name
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), east)


def set_zero_indent(p):
    pf = p.paragraph_format
    pf.first_line_indent = Pt(0)
    pf.left_indent = Pt(0)
    pf.right_indent = Pt(0)
    pPr = p._p.get_or_add_pPr()
    for old in list(pPr.findall(qn("w:ind"))):
        pPr.remove(old)
    pPr.append(parse_xml(f'<w:ind {nsdecls("w")} w:left="0" w:right="0" w:firstLine="0" w:hanging="0"/>'))


def add_p(doc, text="", size=9.5, bold=False, align=WD_ALIGN_PARAGRAPH.JUSTIFY,
          space_before=0, space_after=3.5, line_spacing=1.34, first_line_indent_chars=0):
    p = doc.add_paragraph()
    p.alignment = align
    pf = p.paragraph_format
    pf.space_before = Pt(space_before)
    pf.space_after = Pt(space_after)
    pf.line_spacing = line_spacing
    set_zero_indent(p)
    if first_line_indent_chars:
        pPr = p._p.get_or_add_pPr()
        for old in list(pPr.findall(qn("w:ind"))):
            pPr.remove(old)
        dxa = int(first_line_indent_chars * size * 20)
        pPr.append(parse_xml(f'<w:ind {nsdecls("w")} w:left="0" w:right="0" w:firstLine="{dxa}"/>'))
    if text:
        parts = text.split("**")
        for idx, seg in enumerate(parts):
            if not seg:
                continue
            r = p.add_run(seg)
            set_run_font(r, size=size, bold=(bold or idx % 2 == 1))
    return p


def add_mixed_p(doc, segments, space_before=0, space_after=3.5, line_spacing=1.34, first_line_indent_chars=2):
    p = add_p(doc, "", space_before=space_before, space_after=space_after,
              line_spacing=line_spacing, first_line_indent_chars=first_line_indent_chars)
    for text, bold in segments:
        r = p.add_run(text)
        set_run_font(r, size=9.5, bold=bold)
    return p


def add_h1(doc, text, page_break=False):
    if page_break:
        doc.add_page_break()
    p = doc.add_paragraph(style="Heading 1")
    set_zero_indent(p)
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    pf = p.paragraph_format
    pf.space_before = Pt(10 if not page_break else 0)
    pf.space_after = Pt(5)
    pf.line_spacing = 1.2
    pf.keep_with_next = True
    pPr = p._p.get_or_add_pPr()
    for old in list(pPr.findall(qn("w:pBdr"))):
        pPr.remove(old)
    pPr.append(
        parse_xml(f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="12" w:space="3" w:color="{BLACK_HEX}"/></w:pBdr>')
    )
    r = p.add_run(text)
    set_run_font(r, size=13.5, bold=True)
    return p


def add_h2(doc, text, space_before=7, toc_include=True):
    p = doc.add_paragraph(style="Heading 2" if toc_include else "Normal")
    set_zero_indent(p)
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    pf = p.paragraph_format
    pf.space_before = Pt(space_before)
    pf.space_after = Pt(3)
    pf.line_spacing = 1.2
    pf.keep_with_next = True
    r = p.add_run(text)
    set_run_font(r, size=10.8, bold=True)
    return p


def add_bullet(doc, lead, body, size=9.2):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pf = p.paragraph_format
    pf.space_before = Pt(0.5)
    pf.space_after = Pt(2.6)
    pf.line_spacing = 1.30
    pPr = p._p.get_or_add_pPr()
    for old in list(pPr.findall(qn("w:ind"))):
        pPr.remove(old)
    pPr.append(parse_xml(f'<w:ind {nsdecls("w")} w:left="260" w:hanging="160"/>'))
    dot = p.add_run("• ")
    set_run_font(dot, size=size, bold=True)
    if lead:
        r1 = p.add_run(lead)
        set_run_font(r1, size=size, bold=True)
    r2 = p.add_run(body)
    set_run_font(r2, size=size, bold=False)
    return p


def apply_fixed_table_xml(table, widths_in):
    tbl = table._tbl
    tblPr = tbl.tblPr
    total_dxa = sum(int(round(w * 1440)) for w in widths_in)
    for tag in ("w:tblW", "w:tblLayout", "w:tblInd"):
        for el in list(tblPr.findall(qn(tag))):
            tblPr.remove(el)
    tblPr.append(parse_xml(f'<w:tblW {nsdecls("w")} w:w="{total_dxa}" w:type="dxa"/>'))
    tblPr.append(parse_xml(f'<w:tblLayout {nsdecls("w")} w:type="fixed"/>'))
    tblPr.append(parse_xml(f'<w:tblInd {nsdecls("w")} w:w="0" w:type="dxa"/>'))
    for old in list(tbl.findall(qn("w:tblGrid"))):
        tbl.remove(old)
    grid = OxmlElement("w:tblGrid")
    for w in widths_in:
        gc = OxmlElement("w:gridCol")
        gc.set(qn("w:w"), str(int(round(w * 1440))))
        grid.append(gc)
    tblPr.addnext(grid)


def set_cell_shading(cell, fill_hex):
    tcPr = cell._tc.get_or_add_tcPr()
    for el in list(tcPr.findall(qn("w:shd"))):
        tcPr.remove(el)
    tcPr.append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>'))


def set_cell_width_dxa(cell, width_in):
    tcPr = cell._tc.get_or_add_tcPr()
    for el in list(tcPr.findall(qn("w:tcW"))):
        tcPr.remove(el)
    tcPr.append(parse_xml(f'<w:tcW {nsdecls("w")} w:w="{int(round(width_in * 1440))}" w:type="dxa"/>'))


def set_cell_margins(cell, top=42, bottom=42, left=60, right=60):
    tcPr = cell._tc.get_or_add_tcPr()
    for old in list(tcPr.findall(qn("w:tcMar"))):
        tcPr.remove(old)
    tcMar = OxmlElement("w:tcMar")
    for side, val in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def set_three_line_borders(table):
    tblPr = table._tbl.tblPr
    for old in list(tblPr.findall(qn("w:tblBorders"))):
        tblPr.remove(old)
    tblPr.append(
        parse_xml(
            f'<w:tblBorders {nsdecls("w")}>'
            f'<w:top w:val="single" w:sz="12" w:space="0" w:color="{BLUE_LINE}"/>'
            f'<w:bottom w:val="single" w:sz="12" w:space="0" w:color="{BLUE_LINE}"/>'
            f'<w:insideH w:val="single" w:sz="4" w:space="0" w:color="{BLUE_INNER}"/>'
            '<w:left w:val="none"/><w:right w:val="none"/><w:insideV w:val="none"/>'
            "</w:tblBorders>"
        )
    )


def add_styled_table(doc, headers, rows, caption="", col_widths=None, align_right=(), align_center=(), font_size=7.9, pad=(38, 38, 56, 56)):
    if caption:
        pc = add_p(doc, caption, size=8.6, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=5, space_after=2, line_spacing=1.15)
        pc.paragraph_format.keep_with_next = True
    widths = col_widths or [CONTENT_WIDTH_IN / len(headers)] * len(headers)
    tb = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tb.alignment = WD_TABLE_ALIGNMENT.CENTER
    tb.autofit = False
    apply_fixed_table_xml(tb, widths)
    set_three_line_borders(tb)

    hdr_row = tb.rows[0]
    trPr = hdr_row._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:tblHeader"))
    trPr.append(OxmlElement("w:cantSplit"))
    for idx, text in enumerate(headers):
        cell = hdr_row.cells[idx]
        set_cell_width_dxa(cell, widths[idx])
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_shading(cell, HDR_FILL)
        set_cell_margins(cell, *pad)
        p = cell.paragraphs[0]
        set_zero_indent(p)
        p.alignment = (
            WD_ALIGN_PARAGRAPH.RIGHT if idx in align_right
            else WD_ALIGN_PARAGRAPH.CENTER if idx in align_center
            else WD_ALIGN_PARAGRAPH.LEFT
        )
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.15
        r = p.add_run(str(text))
        set_run_font(r, size=font_size, bold=True)

    for cell in hdr_row.cells:
        tcPr = cell._tc.get_or_add_tcPr()
        tcPr.append(
            parse_xml(
                f'<w:tcBorders {nsdecls("w")}>'
                f'<w:bottom w:val="single" w:sz="8" w:space="0" w:color="{BLUE_LINE}"/>'
                "</w:tcBorders>"
            )
        )

    for r_idx, row in enumerate(rows):
        tr = tb.rows[1 + r_idx]
        trPr = tr._tr.get_or_add_trPr()
        trPr.append(OxmlElement("w:cantSplit"))
        bg = ALT_FILL if r_idx % 2 == 1 else "FFFFFF"
        for c_idx, val in enumerate(row):
            cell = tr.cells[c_idx]
            set_cell_width_dxa(cell, widths[c_idx])
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            set_cell_shading(cell, bg)
            set_cell_margins(cell, *pad)
            p = cell.paragraphs[0]
            set_zero_indent(p)
            p.alignment = (
                WD_ALIGN_PARAGRAPH.RIGHT if c_idx in align_right
                else WD_ALIGN_PARAGRAPH.CENTER if c_idx in align_center
                else WD_ALIGN_PARAGRAPH.LEFT
            )
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.16
            text = str(val)
            is_bold = text.startswith("**") and text.endswith("**")
            if is_bold:
                text = text[2:-2]
            r = p.add_run(text)
            set_run_font(r, size=font_size, bold=is_bold)
    add_p(doc, "", space_after=1.8, line_spacing=0.75)
    return tb


def add_callout(doc, title, text):
    tb = doc.add_table(rows=1, cols=1)
    tb.alignment = WD_TABLE_ALIGNMENT.CENTER
    tb.autofit = False
    apply_fixed_table_xml(tb, [CONTENT_WIDTH_IN])
    cell = tb.cell(0, 0)
    set_cell_width_dxa(cell, CONTENT_WIDTH_IN)
    set_cell_shading(cell, BOX_FILL)
    set_cell_margins(cell, top=72, bottom=72, left=120, right=110)
    cell._tc.get_or_add_tcPr().append(
        parse_xml(
            f'<w:tcBorders {nsdecls("w")}>'
            f'<w:left w:val="single" w:sz="16" w:space="0" w:color="{BLUE_LINE}"/>'
            '<w:top w:val="none"/><w:right w:val="none"/><w:bottom w:val="none"/>'
            "</w:tcBorders>"
        )
    )
    p = cell.paragraphs[0]
    set_zero_indent(p)
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.28
    if title:
        r1 = p.add_run(title + "：")
        set_run_font(r1, size=8.8, bold=True)
    r2 = p.add_run(text)
    set_run_font(r2, size=8.8, bold=False)
    add_p(doc, "", space_after=2.0, line_spacing=0.75)


def add_code_block(doc, code_text, caption=""):
    if caption:
        pc = add_p(doc, caption, size=8.2, bold=True, align=WD_ALIGN_PARAGRAPH.LEFT, space_before=3, space_after=1.4, line_spacing=1.14)
        pc.paragraph_format.keep_with_next = True
    tb = doc.add_table(rows=1, cols=1)
    tb.alignment = WD_TABLE_ALIGNMENT.CENTER
    tb.autofit = False
    apply_fixed_table_xml(tb, [CONTENT_WIDTH_IN])
    cell = tb.cell(0, 0)
    set_cell_width_dxa(cell, CONTENT_WIDTH_IN)
    set_cell_shading(cell, BOX_FILL)
    set_cell_margins(cell, top=60, bottom=60, left=95, right=95)
    cell._tc.get_or_add_tcPr().append(
        parse_xml(
            f'<w:tcBorders {nsdecls("w")}>'
            f'<w:left w:val="single" w:sz="10" w:space="0" w:color="{BLUE_LINE}"/>'
            f'<w:top w:val="single" w:sz="4" w:space="0" w:color="{BLUE_INNER}"/>'
            f'<w:right w:val="single" w:sz="4" w:space="0" w:color="{BLUE_INNER}"/>'
            f'<w:bottom w:val="single" w:sz="4" w:space="0" w:color="{BLUE_INNER}"/>'
            "</w:tcBorders>"
        )
    )
    lines = code_text.rstrip().splitlines()
    for i, ln in enumerate(lines):
        p = cell.paragraphs[0] if i == 0 else cell.add_paragraph()
        set_zero_indent(p)
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.12
        r = p.add_run(ln if ln else " ")
        set_run_font(r, size=7.6, name="Consolas", east="Microsoft YaHei")
    add_p(doc, "", space_after=2.0, line_spacing=0.75)


def add_img(doc, source, caption, width=5.9):
    p_img = doc.add_paragraph()
    set_zero_indent(p_img)
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(3)
    p_img.paragraph_format.space_after = Pt(1.4)
    p_img.paragraph_format.keep_with_next = True
    run = p_img.add_run()
    if isinstance(source, (str, Path)):
        path = Path(source)
        if not path.exists():
            raise FileNotFoundError(f"Missing screenshot: {path}")
        run.add_picture(str(path), width=Inches(width))
    else:
        run.add_picture(source, width=Inches(width))
    pc = add_p(doc, caption, size=8.2, bold=False, align=WD_ALIGN_PARAGRAPH.CENTER,
               space_before=0, space_after=4.5, line_spacing=1.15)
    return pc


def force_all_text_black_in_section1(doc):
    body = doc._body._body
    in_sec1 = False
    for child in body:
        if not in_sec1:
            pPr = child.find(qn("w:pPr"))
            if pPr is not None and pPr.find(qn("w:sectPr")) is not None:
                in_sec1 = True
            continue
        for c in child.iter(qn("w:color")):
            val = c.get(qn("w:val"), "")
            if val and val.upper() != "000000":
                c.set(qn("w:val"), "000000")


def build():
    assert len(ABSTRACT) <= 300, f"Abstract too long: {len(ABSTRACT)}"
    doc = Document(str(COVER_DOCX))
    populate_exam_cover(doc)
    configure_styles_all_black(doc)

    # Start Section 1 (main body) on a clean new page with ZERO header and ZERO footer
    sec1 = doc.add_section(WD_SECTION.NEW_PAGE)
    sec1.page_width = Inches(8.27)
    sec1.page_height = Inches(11.69)
    sec1.top_margin = Inches(0.75)
    sec1.bottom_margin = Inches(0.72)
    sec1.left_margin = Inches(0.75)
    sec1.right_margin = Inches(0.75)
    clear_header_footer_completely(sec1)

    # =========================================================================
    # Page 2: Title, Abstract, Keywords & Work Overview (No TOC page)
    # =========================================================================
    add_p(doc, "基于 Python 的股票与行业 ETF", size=17.0, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=6, space_after=1, line_spacing=1.2)
    add_p(doc, "风险收益对比分析及预测系统", size=17.0, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=0, space_after=4, line_spacing=1.2)
    add_p(doc, "“同行研析”课程设计报告  ·  软件工程 002 班  ·  郑小君（组长）、何芝宇、刘怡璐、魏若欣", size=9.2, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=10)

    add_h2(doc, "摘  要", space_before=2, toc_include=False)
    add_p(doc, ABSTRACT, size=9.5, first_line_indent_chars=2, line_spacing=1.42, space_after=5)
    add_mixed_p(doc, [("关键词：", True), ("行业 ETF；风险收益；时间序列；组合回测；波动率预测", False)],
                first_line_indent_chars=0, space_after=8)

    add_styled_table(
        doc,
        ["核心维度", "实证规模与关键结果", "验证与溯源依据"],
        [
            ["研究样本", "5 个内置行业（支持扩展）· 21 只标的 · 1,199 交易日", "2022-01-04 至 2026-12-15（快照 #2）"],
            ["增量更新", "快照 #3 自动续采至 2026-12-25（25,332 条）", "快照差异对比：新增 171 行、修订 3 行"],
            ["清洗审计", "原始 25,164 → 清洗 25,161；18 个缺口不填零", "脏数据打乱脚本：25,342 → 25,328 六类全匹配"],
            ["规整聚合", "5 年 × 5 行业 × 2 类资产透视 + 21 标的全局汇总", "近一年 231 共同日半导体 +2.38 pct、白酒 −8.04 pct"],
            ["时序回测", "日/周/月重采样 + 12 月季节性 + 5 行业等权回测", "4/5 行业组合跑赢 ETF；银行回撤由 11.25% 降至 6.55%"],
            ["波动预测", "岭回归 / 随机森林 / 梯度提升 + 基线 + 动态极端随机树", "随机森林测试 MAE 11.17 (R²=0.411) vs 基线 14.18 (0.076)"],
            ["工程落地", "双库物理隔离、HTTPS/加密、RBAC、备份、动态行业池与快查", "29 项 pytest 单元测试全过 · 25 张本地实测截图"],
        ],
        caption="表 0-1  “同行研析”研究规模、实证结果与工程实现概览",
        col_widths=[0.96, 3.00, 2.81],
        font_size=7.9,
        pad=(34, 34, 52, 52),
    )

    add_callout(
        doc,
        "数据口径与可复核说明",
        "为保证全文文字、汇总表、自绘图表和系统导出文件口径完全一致，本文全部实证分析均锁定在本地真实快照 #2"
        "（data/market.db，区间 2022-01-04 至 2026-12-15，SHA-256 指纹 448918b2cae066a4573a9427fcb375d934d7a919ab96003c4f6fbfcab658952c）。"
        "在系统功能验证与清洗测试部分，我们同时展示了后来续采生成的快照 #3 差异对比、脏数据注入打乱实跑终端图以及三格式导出实物核验。",
    )

    # =========================================================================
    # Chapter 1: 绪论
    # =========================================================================
    add_h1(doc, "1  绪论", page_break=True)
    add_h2(doc, "1.1 选题缘起与背景")
    add_p(doc, "课程布置期末大作业时，我们四个人先开了个短会，讨论到底选什么财经题目。最开始有人提议下载一份消费账单 CSV 或做个简单的单只股票涨跌预测，但作为组长，我觉得如果只拿静态文件画几张折线图、套个分类器看明天涨不涨，既离真实金融分析场景太远，也很难把清洗、规整、分组聚合、时间序列、机器学习和可视化真正串成一条主线。",
          first_line_indent_chars=2)
    add_p(doc, "平时关注 A 股时，我们自己其实常碰到一个很实际的问题：看好某个行业时，到底是直接买跟踪这个行业的场内 ETF 省心，还是自己挑两三只行业龙头股拿在手里收益更高？现实里很多人喜欢事后拎出一只涨得最猛的龙头股去和 ETF 比，这种做法显然带有严重的选择偏差。如果把“三只代表股的收益中位数”（看典型个股表现）和“按固定规则每个月末恢复等权的三股组合”（看分散持仓表现）放到完全相同的交易日窗口里和行业 ETF 对照，就能看清多赚的收益到底有没有多扛了回撤。另一方面，股票日收益方向本身噪音极大，但收益波动率具有很强的聚集性——行情一旦剧烈震荡，未来几天往往不会立刻归于平静。因此我们决定顺着同一份日频行情，把第二个研究问题定在“用历史量价特征做未来五个交易日年化波动率的回归预测”。",
          first_line_indent_chars=2)

    add_h2(doc, "1.2 核心业务问题与设计目标")
    add_p(doc, "在正式写第一行代码之前，我们把整个大作业收敛成两个前后呼应的业务问题和一条完整的工程目标：", first_line_indent_chars=2)
    add_bullet(doc, "问题一：同行业代表股与行业 ETF 的风险收益到底怎么权衡？",
               "在同一行业、完全一致的共同交易日区间里，三只代表股的收益中位数以及按月再平衡的三股等权组合，相对对应行业 ETF 的超额收益、年化波动率、最大回撤和收益波动比分别处于什么水平？把时间拉长到 2022—2026 五个自然年来看，各行业是否呈现一致规律？")
    add_bullet(doc, "问题二：仅凭收盘前可得的历史量价信息，机器学习能否更准地预测未来五日波动率？",
               "在严格杜绝未来数据泄漏的前提下，以过去 5/10/20 日波动率、当日收益率、10 日动量和相对成交量作为输入，岭回归、随机森林和梯度提升能否在独立测试集上稳定压低平均绝对误差（MAE）与均方根误差（RMSE）？在不同波动档位（比如平稳期和极端尖峰期）下模型表现有何差异？")
    add_bullet(doc, "工程目标：做一个真正能每天跑起来的本地 HTTPS 财经分析系统。",
               "我们不打算交几个零散的 Notebook，而是由我牵头搭建一套从自动/手动抓数、SQLite 双库持久化、可审计清洗、时序回测、模型管理到六视图可视化大屏和多格式导出的完整 Web 系统“同行研析”，并且把权限、备份、加密、审计日志和动态扩展都落到真实后端代码里。")

    add_h2(doc, "1.3 研究对象、样本范围与我们提前划定的口径边界")
    add_p(doc, "在筛选默认研究池时，我们特意避开了清一色的单一风格，而是挑了金融、高景气制造、科技周期、大消费和医药医疗五个波动特征截然不同的行业：银行代表低波高股息防守板块，半导体代表高弹性高波动的硬科技周期，新能源与医药经历了明显的景气切换，白酒则是典型的大消费权重。每个行业配 1 只场内行业 ETF 和 3 只市场关注度高、上市时间覆盖完整窗口的代表性个股，再加上沪深 300 指数（000300）作为全市场参照，共 21 只标的。",
          first_line_indent_chars=2)
    add_p(doc, "这里需要把边界说在前面：第一，这五组标的是按业务主题人工指定的对照样本，并不隐含“三只股票在全部历史期间都属于该指数成分股”的假设；比如酒 ETF（512690）跟踪中证酒指数，覆盖了啤酒、黄酒和更多酒企，范围明显宽于我们选的茅台、五粮液、泸州老窖三只白酒龙头。第二，固定三只现存龙头天然带有一定的幸存者与选择偏差，我们在系统前端和报告里都显式写明了这一点。第三，后期我们发现如果系统只能看死这五个行业未免太死板，于是在保证旧快照和报告结论纹丝不动的前提下，又额外开发了管理员自定义研究行业池和任意 6 位代码快查功能（见 2.5 节）。",
          first_line_indent_chars=2)
    add_styled_table(
        doc,
        ["内置行业", "跟踪指数", "行业 ETF", "三只代表性个股（代码与名称）"],
        [
            ["银行", "中证银行", "512800 银行ETF", "600036 招商银行、601398 工商银行、601939 建设银行"],
            ["新能源", "中证新能源", "516160 新能源ETF", "002594 比亚迪、300750 宁德时代、601012 隆基绿能"],
            ["半导体", "中证全指半导体产品与设备", "512480 半导体ETF", "688981 中芯国际、002371 北方华创、688012 中微公司"],
            ["白酒", "中证酒", "512690 酒ETF", "600519 贵州茅台、000858 五粮液、000568 泸州老窖"],
            ["医药", "沪深300医药卫生", "512010 医药ETF", "600276 恒瑞医药、603259 药明康德、300760 迈瑞医疗"],
        ],
        caption="表 1-1  内置五个核心研究行业与 20 只对照标的映射（另配 000300 沪深 300 参照，见 app/universe.py）",
        col_widths=[0.82, 1.85, 1.32, 2.78],
        font_size=7.9,
    )

    add_h2(doc, "1.4 团队推进节奏与质量把关")
    add_p(doc, "为了让四个人的代码能顺畅合到一起、不在最后一周互相“扯皮”，我把整个开发拆成六个前后衔接的阶段：先由我把数据采集、SQLite 双库和 HTTPS 鉴权骨架搭好；再由何芝宇基于同一份 clean_quotes 和 instruments 表把清洗、规整、时序回测和回归模型串起来；刘怡璐同步依据约定的 /api/view 响应结构开发前端大屏、代码快查和三格式导出；魏若欣全程写 pytest 单元测试、构造脏数据注入脚本并在桌面与手机端做验收截图。具体推进路线见表 1-2。",
          first_line_indent_chars=2)
    add_styled_table(
        doc,
        ["开发阶段", "核心工作内容", "涉及代码模块", "自检与验收方式"],
        [
            ["一、采集调度", "腾讯日线 + AKShare 回退、18:00 调度 + 手动当日", "app/source.py、pipeline.py", "test_schedule / test_source"],
            ["二、双库安全", "market.db(10表) + accounts.db(3表)、加密与 HTTPS", "app/db.py、auth.py、security.py", "HTTP 400、401/403、enc: 密文"],
            ["三、清洗审计", "六步清洗、控制台与界面双端日志、脏数据打乱验证", "app/analysis.py、verify_cleaning.py", "test_analysis + 6 类断言全过"],
            ["四、分析建模", "连接透视、五年聚合、重采样回测、防泄漏回归诊断", "app/context.py、learning.py", "test_context / test_learning"],
            ["五、交互导出", "6 视图大屏、动态行业池、代码快查、三格式导出", "frontend/、app/exports.py", "test_api + 25 张本地实测图"],
            ["六、备份交付", "定时备份校验回滚、报告核对与答辩材料整理", "app/backup.py、scripts/", "29 项 pytest 全部通过"],
        ],
        caption="表 1-2  小组六阶段开发推进与验收对照",
        col_widths=[1.0, 2.38, 1.82, 1.57],
        font_size=7.8,
    )

    # =========================================================================
    # Chapter 2: 数据与系统
    # =========================================================================
    add_h1(doc, "2  数据与系统", page_break=True)
    add_h2(doc, "2.1 数据来源选择与采集调度策略")
    add_p(doc, "选数据源时我们先后试过几种常见方案：需要注册 token 的接口对组员复现和老师运行不友好，而东方财富部分高频接口在连续抓取多只标的时偶发连接重置。最终我们采用免登录的腾讯证券公开日线接口（web.ifzq.gtimg.cn/appstock/app/fqkline/get）作为主通道，按两年分段同时拉取未复权和后复权日线（快照 #2 中股票与 ETF 共 23,965 条），并把 AKShare 的 stock_zh_a_hist_tx 作为自动回退通道，单只标的最多重试 3 轮；沪深 300 指数（1,199 条）直接通过 AKShare 腾讯指数接口获取。这里要实事求是地说明：两条采集路径底层同属腾讯行情源，回退机制解决的是接口偶发抖动，而不是两个独立数据源之间的交叉复核。",
          first_line_indent_chars=2)
    add_p(doc, "为了避免抓取过快触发限流，我们在分段请求之间加入了 0.22 秒主动间隔、失败退避 1 秒/2 秒，并把每只标的的原始 CSV 按截止日期缓存在 data/tencent/<end>/ 目录下——同一天多次重启服务或重跑流水线会直接命中本地缓存，不会反复向外发请求。调度上我们做了两层兼顾：后台线程按上海时间每日 18:00 自动检查收盘数据（等当日复权因子稳定后再落库，启动服务若错过也会自动补采）；而当管理员在数据中心手动点击“更新真实行情”时，POST /api/collect/market 会直接传 end=today 尝试抓到当天，只要上游已更新就能立刻看到最新行情。此外，我还特意预留了 --demo 离线演示模式（独立库 data/demo.db、端口 8766）和 ETF_MODE=manual 现场演示开关，防止断网或外网波动影响演示。",
          first_line_indent_chars=2)

    add_h2(doc, "2.2 核心字段口径与快照 SHA-256 指纹")
    add_p(doc, "金融分析里最怕“复权口径混用”和“前后图表数字对不上”。我们在 raw_quotes 原始表中同时保留了未复权收盘价 price（用来对照真实盘面价格）和后复权收盘价 adj（用于计算收益率、累计净值和波动率，消除分红送转造成的假性跳空），并把实际采集通道 source 与上海时区时间戳 fetched 一并落库备查。",
          first_line_indent_chars=2)
    add_styled_table(
        doc,
        ["字段名", "类型", "口径与单位说明", "保留目的"],
        [
            ["day", "TEXT", "交易日期，统一格式化为 YYYY-MM-DD", "时间对齐、重采样与防泄漏切分"],
            ["code", "TEXT", "6 位证券代码字符串（保留前导零如 000858）", "连接主表与跨表索引"],
            ["price", "REAL", "当日未复权收盘价（元/股或元/份）", "核查真实盘面成交价"],
            ["adj", "REAL", "当日后复权收盘价（指数与 price 相同）", "消除分红送转跳空，算收益与净值"],
            ["volume", "REAL", "成交量（科创板与普通股统一换算为股或份）", "构造相对成交量特征"],
            ["source", "TEXT", "实际采集路径（腾讯 fqkline / AKShare）", "数据来源追溯与异常排查"],
            ["fetched", "TEXT", "精确采集时间戳（Asia/Shanghai 时区）", "审计追踪（不参与指纹计算）"],
        ],
        caption="表 2-1  原始日频行情核心字段说明（raw_quotes）",
        col_widths=[0.85, 0.65, 2.85, 2.42],
        font_size=7.8,
    )
    add_p(doc, "在设计数据库版本机制时，我引入了不可变快照（run）和 SHA-256 指纹：每次准备发布新快照前，系统剔除 fetched 时间列，把整份原始行情、标的名录、运行模式、模型参数和 pandas/numpy/scikit-learn 版本号拼成确定性摘要写入 runs.fingerprint（UNIQUE）。只要数据和配置完全一致，就复用既有快照避免重复训练；一旦上游补齐了某天的复权价（例如快照 #2 到 #3 修订了 3 行）或者管理员扩展了行业池，就会生成独立新快照，旧报告引用的旧快照永远不会被悄悄覆盖。",
          first_line_indent_chars=2)

    add_h2(doc, "2.3 五层系统架构与双库物理隔离设计")
    add_img(doc, make_arch_diagram(), "图 2-1  同行研析五层系统架构与横切安全保障设计", width=6.45)
    add_p(doc, "刚开始设计数据库时，我们本打算把所有表都塞进一个 market.db 里。但在做“数据库备份与恢复”联调时，我突然意识到一个很严重的隐患：如果用户表、会话表和审计日志都跟行情快照放在同一个 SQLite 文件里，那么管理员一旦把数据库恢复到昨天的行情备份，今天新开的账号、刚改过的密码，甚至“刚刚执行了谁的恢复操作”这条审计记录都会一起被抹掉。因此我们果断改成了 SQLite WAL **双库物理隔离**：data/market.db 专管行情与分析（10 张表），data/.private/<db>/accounts.db 独立存放本地用户、会话令牌摘要、登录失败限流计数与操作审计日志（3 张核心表 + failures 限流表）。恢复历史行情备份时，只校验并替换 market.db，安全身份与审计链路完全不受影响。",
          first_line_indent_chars=2)
    add_styled_table(
        doc,
        ["数据库 · 表名", "用途", "主键 / 索引", "关键字段"],
        [
            ["market · jobs", "采集与建模任务调度记录", "id (PK), jobs_mode_end", "mode, started, finished, status, message, requested_end, run"],
            ["market · events", "逐标的进度与清洗审计日志", "(job, at)", "job, at, message（含 [清洗统计]/[缺失处理]/[异常标记]）"],
            ["market · runs", "不可变快照元数据与指纹", "id (PK), fingerprint(UQ)", "created, mode, fingerprint, quality, config, summary"],
            ["market · instruments", "快照内标的与行业映射", "(run, code)", "name, sector, kind, track, peer"],
            ["market · raw_quotes", "原始日频行情（保留异常）", "IDX(run, code, day)", "price, volume, adj, source, fetched"],
            ["market · clean_quotes", "清洗行情与滚动指标", "(run, code, day), clean_day", "price, volume, adj, source, fetched, flag, ret, vol7, vol30"],
            ["market · metrics", "行业/类型/标的/年份聚合", "(run, code, year)", "sector, kind, n, gain, vol, draw"],
            ["market · model_runs", "模型配置、误差与启停状态", "(run, model)", "settings, scores, enabled"],
            ["market · forecasts", "测试期逐日预测与实际值", "(run, model, code, day)", "actual, prediction, target_end"],
            ["market · settings", "加密的用户偏好与行业池", "key (PK)", "key, value（Fernet AES-128-CBC + HMAC 密文）"],
            ["accounts · users", "独立本地账号与角色", "id (PK), username(UQ)", "username, password_hash (Argon2id), role, active"],
            ["accounts · sessions", "服务端会话令牌摘要", "digest (PK)", "digest (SHA-256), uid, expires（TTL 8 小时）"],
            ["accounts · audit_logs", "独立安全与管理审计日志", "id (PK)", "at, actor, role, action, target, outcome, detail"],
        ],
        caption="表 2-2  双库物理隔离完整表结构（10 张行情分析表 + 3 张独立安全审计表）",
        col_widths=[1.42, 1.38, 1.48, 2.49],
        font_size=7.5,
        pad=(34, 34, 52, 52),
    )

    add_h2(doc, "2.4 后端 RESTful API 接口与权限控制")
    add_p(doc, "后端采用 FastAPI 编写，所有写操作和敏感管理接口均在服务端做强制 RBAC 鉴权，不依赖前端隐藏按钮：未登录访问业务接口一律返回 401，普通用户调用采集、模型注册、备份恢复、账号管理和行业池增删接口一律返回 403，明文 HTTP 请求在中间件层直接拒绝返回 400。完整路由权限矩阵见表 2-3。",
          first_line_indent_chars=2)
    add_styled_table(
        doc,
        ["方法与路径", "权限级别", "功能说明与关键响应状态"],
        [
            ["GET /api/session", "公开", "探测登录状态与是否需要首次初始化管理员"],
            ["POST /api/setup、/login、/logout", "公开/会话", "初始化管理员、登录（8次/60s限流）、退出并销毁 __Host- Cookie"],
            ["POST /api/password", "登录用户", "校验原密码后更新 Argon2id 哈希并注销其他设备会话"],
            ["GET / PUT /api/settings", "登录用户", "按用户隔离读写 Fernet 加密的自选列表与波动阈值（占锁返回 409）"],
            ["GET /api/watchlist", "登录用户", "汇总全部行业已关注标的的最新收盘价、日涨跌与 30 日波动"],
            ["GET /api/view", "登录用户", "统一查询与 export=csv / xlsx / docx 导出（绑定指定快照 run）"],
            ["GET /api/compare", "登录用户", "同源两期快照逐行差异对比（added / removed / revised / same）"],
            ["GET /api/dictionary", "登录用户", "返回 10 张行情表 + 3 张安全审计表 + 7 项指标计算口径"],
            ["GET /api/security-status", "登录用户", "返回 TLS 证书有效期与指纹、Fernet 密文比例及备份策略"],
            ["GET /api/lookup", "登录用户", "任意 6 位 A 股/ETF 代码快查与对比（快照优先 + 5 分钟在线缓存）"],
            ["GET /api/groups", "登录用户", "查看默认 5 个内置行业与已配置的自定义行业研究池"],
            ["POST /api/collect/{mode}", "管理员", "发起采集或模拟回放（market 模式直抓当天，并发返回 409）"],
            ["POST / PUT /api/models/{run}", "管理员", "在当前快照新增极端随机树/随机森林/梯度提升版本并启停"],
            ["GET/POST /api/backups、restore", "管理员", "在线热备份与校验回滚恢复（恢复前自动 pre-restore 保护）"],
            ["GET/POST/PUT /api/users", "管理员", "创建/停用用户与变更角色（即时注销目标会话，禁改自身）"],
            ["GET /api/audit", "管理员", "检索独立审计日志（支持 action 筛选，绝不输出口令）"],
            ["POST / DELETE /api/groups", "管理员", "增删自定义行业组（Fernet 密文保存，内置 5 行业不可删）"],
        ],
        caption="表 2-3  后端核心 API 路由与权限边界（未登录 401，普通用户越权 403，明文 HTTP 400）",
        col_widths=[2.22, 0.85, 3.70],
        font_size=7.5,
        pad=(30, 30, 52, 52),
    )

    add_h2(doc, "2.5 系统功能落地核验与本地实测截图")
    add_p(doc, "我们在完成数据接入、分表存储、条件导出、大屏可视化和 Word 报告导出五项基础功能之后，又把权限管理、定时备份恢复、加密与 HTTPS、动态模型管理、自选预警回测字典以及审计日志/快照对比六类扩展模块全部做了真实后端落地，并针对固定五行业的局限补充了动态行业池与任意代码快查（总计由 29 项单元测试覆盖）。表 2-4 汇总了各模块的实现要点。",
          first_line_indent_chars=2)
    add_styled_table(
        doc,
        ["模块类别", "功能名称", "核心后端实现方式", "验证入口"],
        [
            ["核心必做", "数据接入", "腾讯日线 + AKShare 回退、18:00 调度 + 手动当日、--demo", "test_schedule / source"],
            ["核心必做", "数据库存储", "SQLite WAL 分表，保留来源/时间/指纹，双库物理隔离", "test_pipeline"],
            ["核心必做", "数据导出", "全匹配页 CSV（UTF-8 BOM 留前导零）与 7 工作表 Excel", "图 7-3 · test_api"],
            ["核心必做", "前端可视化", "6 视图响应式 Plotly 大屏、筛选与单条详情弹窗", "全套 25 张实测截图"],
            ["核心必做", "报告导出", "Matplotlib 中文图 + python-docx（3 张汇总表）", "图 7-4 · test_api"],
            ["扩展功能", "用户与权限", "初始化/登录/登出/改密、Argon2id、admin/user 401/403", "图 2-2～2-4/2-7/2-9"],
            ["扩展功能", "备份与恢复", "采集自动 + 20:00 定时 + 手动；完整性/DDL 校验回滚", "图 2-6 · test_backup"],
            ["扩展功能", "存储与传输加密", "Fernet 键绑定密文 + EC 自签名 TLS 全站强制 HTTPS", "图 2-3/2-6 · HTTP 400"],
            ["扩展功能", "模型管理", "动态注册极端随机树/随机森林/梯度提升（8–160 棵树）", "图 6-4/6-5 · test_api"],
            ["扩展功能", "业务功能", "跨行业自选总表、波动预警、组合回测、可检索双库字典", "图 2-8/5-4/5-5"],
            ["扩展功能", "其它系统功能", "独立操作审计日志、快照差异对比、安全加密状态面板", "图 2-6/2-7 · test_api"],
            ["动态扩展", "行业池与快查", "自定义行业池密文管理 + 任意 6 位代码快查（含在线缓存）", "图 2-10/2-11 · test_api"],
        ],
        caption="表 2-4  系统基础功能与扩展模块实现核验汇总",
        col_widths=[0.78, 1.05, 3.44, 1.50],
        font_size=7.5,
        pad=(30, 30, 50, 50),
    )

    add_p(doc, "① 认证门禁、HTTPS 传输加密与改密联调：我从零启动一个空库实测了首次初始化管理员流程，确认未登录时不会泄漏导航栏和任何行情数据；密码使用 Argon2id 哈希存储，会话令牌经 SHA-256 摘要落盘并通过 __Host- Secure/HttpOnly/SameSite=Strict Cookie 下发；修改密码时会校验原密码并主动注销其他设备的旧会话（图 2-2 至图 2-4）。",
          space_before=3, space_after=2, first_line_indent_chars=2, size=9.1)
    add_img(doc, IMG / "01_auth_setup.png", "图 2-2  首次启动 HTTPS 初始化管理员页面", width=5.2)
    add_img(doc, IMG / "02_auth_login.png", "图 2-3  HTTPS 登录页面（显示 TLS、Argon2id 与 Fernet 安全机制）", width=5.2)
    add_img(doc, IMG / "19_change_password.png", "图 2-4  修改登录密码弹窗（校验原密码并注销其他设备会话）", width=5.2)

    add_p(doc, "② 数据中心、快照差异对比、安全状态与备份审计实测：管理员进入数据中心后，可以一眼看到采集任务记录、质量统计卡片与可展开的逐标的质量表（图 2-5）。我们实际把快照 #2 与后来续采的快照 #3 做了逐行对比，页面精确输出“新增 171 行、删除 0 行、复权/成交量修订 3 行、完全一致 25,158 行”，下方同时展示 TLS 证书指纹、Fernet 密文统计和在线备份恢复列表（图 2-6）。图 2-7 则展示了管理员新增普通用户 analyst1 并在独立审计日志中落盘的完整记录。",
          space_before=3, space_after=2, first_line_indent_chars=2, size=9.1)
    add_img(doc, IMG / "14_jobs_quality.png", "图 2-5  数据中心：采集任务、质量卡片与展开的逐标的质量明细表", width=5.85)
    add_img(doc, IMG / "16_jobs_compare_security.png", "图 2-6  历史快照、真实 #2→#3 差异对比、安全加密状态与备份恢复面板", width=5.85)
    add_img(doc, IMG / "17_jobs_users_audit.png", "图 2-7  管理端用户与权限管理及独立操作审计日志（支持按动作筛选）", width=5.85)

    add_p(doc, "③ 双库数据字典与移动端普通用户权限验证：在数据字典搜索框输入“Fernet”可即时定位到加密存储字段与计算口径（图 2-8）；切到普通用户 analyst1 并在 390px 移动端视口下检查，界面自动折叠并隐藏全部管理操作，同时后端管理路由返回 403（图 2-9）。",
          space_before=3, space_after=2, first_line_indent_chars=2, size=9.1)
    add_img(doc, IMG / "18_jobs_dictionary.png", "图 2-8  双库可检索数据字典（输入关键字“Fernet”实时过滤效果）", width=5.8)
    add_img(doc, IMG / "20_mobile_user_rbac.png", "图 2-9  普通用户视角 390px 移动端适配与只读权限控制", width=2.45)

    add_p(doc, "④ 动态扩展能力实测（任意代码快查与自定义研究行业池）：为了回应“只能看固定五个行业不够灵活”的问题，我们在顶栏增加了“代码快查”视图（输入任意 6 位主代码与可选对比代码，库内标的毫秒级直出、库外标的实时拉取并带 5 分钟缓存，图 2-10 演示了 600519 贵州茅台与 000300 沪深 300 的走势对比），并在数据中心新增了“研究行业池管理”面板（内置 5 行业受保护不可删，自定义行业经校验后以 Fernet 密文存入 settings.custom_groups 并写入审计日志，图 2-11）。",
          space_before=3, space_after=2, first_line_indent_chars=2, size=9.1)
    add_img(doc, IMG / "21_quick_lookup.png", "图 2-10  任意 A 股/ETF 代码快查（600519 贵州茅台 vs 000300 沪深 300）", width=5.85)
    add_img(doc, IMG / "22_industry_pool.png", "图 2-11  动态研究行业池管理（内置 5 个核心行业与自定义新增表单）", width=5.85)

    add_p(doc, "底层双库存储与不可变快照机制跑通之后，每一批原始行情都被原封不动地留在了 raw_quotes 表里。接下来第 3 章，我们围绕这套原始数据展开可追溯、可验证的六步清洗流程。",
          first_line_indent_chars=2, space_before=2, space_after=4)

    # =========================================================================
    # Chapter 3: 数据清洗与准备
    # =========================================================================
    add_h1(doc, "3  数据清洗与准备", page_break=True)
    add_h2(doc, "3.1 六步清洗流水线的设计与代码实现")
    add_p(doc, "我和何芝宇在敲定 app/analysis.py 的 prepare() 清洗函数时，最在意的一点是“不能黑箱洗完就算数”，每一步删了多少、隔离了多少、保留了多少必须记成结构化指标。因此我们把清洗严格固定为六个顺序步骤：先统一日期字符串和数值类型，第一步做全键精确去重，第二步把同代码同交易日却价格/成交量不一致的冲突记录双边隔离，第三步过滤价格/后复权价非正、成交量为负或含 NaN/Inf 的无效行，第四步左连接研究名单剔除未知代码，第五步透视为日期 × 标的宽表矩阵暴露自然缺口，第六步按 pct_change(fill_method=None) 计算收益率并把单日绝对变动超过 10% 的记录打上“大幅波动”标签。每次发布或复用快照时，pipeline.cleaning_logs() 还会把 [清洗统计]、[缺失处理]、[异常标记] 三行摘要同时打印到控制台终端和写入界面“最近采集日志”。",
          first_line_indent_chars=2)
    add_code_block(
        doc,
        """q.day = pd.to_datetime(q.day, errors="coerce").dt.strftime("%Y-%m-%d")
q[ids] = q[ids].apply(pd.to_numeric, errors="coerce")
q = q.drop_duplicates(["code", "day", "price", "volume", "adj"])    # 1. 精确去重
stats["duplicates"] = len(raw) - len(q)
conflict = q.duplicated(["code", "day"], keep=False)                # 2. 同键冲突双边隔离
stats["conflict"] = int(conflict.sum())
q = q[~conflict]
valid = (q.day.notna() & (q.price > 0) & (q.adj > 0)                 # 3. 有效性检验
         & (q.volume >= 0) & np.isfinite(q[ids]).all(axis=1))
stats["invalid"] = int((~valid).sum())
q = q[valid].merge(target_meta, how="left", on="code", validate="many_to_one")  # 4. 未知代码剔除
prices = q.pivot(index="day", columns="code", values="adj")         # 5. 宽表透视保留缺口
returns = prices.pct_change(fill_method=None)                       # 6. 缺口留空不填零""",
        caption="代码 3-1  六步数据清洗核心实现（节选自 app/analysis.py）",
    )

    add_h2(doc, "3.2 真实快照 #2/#3 清洗统计、无效行溯源与前后对比")
    add_p(doc, "拉回真实快照 #2（2022-01-04 至 2026-12-15）跑完 prepare() 后，我们逐项核对了清洗账本：1,199 个交易日 × 21 只标的理论上有 25,179 个矩阵位置，原始接口共读入 25,164 条（比理论少 15 条，对应科创板中微公司缺 9 天、中芯国际缺 6 天）；精确重复 0 条、主键冲突 0 条、未知代码 0 条，但第 3 步实打实地抓出了 **3 条无效数值行**并剔除，最终 25,161 条有效行情进入 clean_quotes，透视矩阵中总计存在 **18 个缺口位置**，另有 **51 条**单日涨跌幅绝对值超过 10% 的行情被保留并标注。后来在 12 月 28 日续采生成快照 #3（至 2026-12-25）时，原始读入 25,332 条、无效行降为 0 条——表 3-2 还原了快照 #2 那 3 条被删掉的原始行，可以清楚看到招商银行、恒瑞医药和隆基绿能在 2026-12-15 收盘后虽然未复权价正常，但后复权价字段当时尚未更新返回了 NaN，这也恰好解释了前面图 2-6 快照差异对比中“#2→#3 修订 3 行”的由来。",
          first_line_indent_chars=2)
    add_styled_table(
        doc,
        ["检查项目", "快照 #2（报告锁定）", "快照 #3（后续续采）", "处理规则与差异说明"],
        [
            ["理论矩阵位置", "25,179（1,199×21）", "25,347（1,207×21）", "交易日历 × 全部 21 只标的"],
            ["原始读入总数", "25,164 条", "25,332 条", "源端缺中微 9 天、中芯 6 天"],
            ["精确重复行", "0 条（去除 0）", "0 条（去除 0）", "全键去重仅保留一条"],
            ["主键冲突行", "0 条（隔离 0）", "0 条（隔离 0）", "同日同码不同价双边隔离"],
            ["未知标的代码", "0 条（剔除 0）", "0 条（剔除 0）", "与研究名单 100% 匹配"],
            ["无效数值行", "**3 条（删 3）**", "0 条（删 0）", "#2 三只末日复权价 NaN；#3 已补齐"],
            ["清洗后保留", "**25,161 条**", "**25,332 条**", "写入 clean_quotes 表"],
            ["透视矩阵缺口", "**18 个位置**", "**15 个位置**", "不填零、不插值、留空延续滚动窗口"],
            ["大幅波动（>10%）", "51 条（保留标注）", "51 条（保留标注）", "保留真实风险并打标“大幅波动”"],
        ],
        caption="表 3-1  两期真实快照清洗前后全量核对表",
        col_widths=[1.22, 1.48, 1.48, 2.59],
        font_size=7.8,
    )

    inv_rows = [
        [r["code"], r["name"], r["day"], f"{r['price']:.2f}", str(r["adj"]), f"{float(r['volume'])/1e6:.2f}M", "末日复权未更新，已剔除"]
        for r in DEEP["invalid_rows"]
    ]
    add_styled_table(
        doc,
        ["代码", "名称", "日期", "收盘价", "后复权价", "成交量", "清洗处置"],
        inv_rows,
        caption="表 3-2  快照 #2 被第 3 步严格剔除的 3 条真实无效行明细（raw_quotes 仍原样保留）",
        col_widths=[0.74, 0.90, 0.96, 0.72, 0.78, 0.80, 1.87],
        align_right=(3, 5),
        font_size=7.7,
    )

    rc = DEEP["raw_clean_cmp"]
    add_styled_table(
        doc,
        ["统计指标", "清洗前 (raw_quotes)", "清洗后 (clean_quotes)", "变化解读"],
        [
            ["总记录数", f"{rc['raw_count']:,} 条", f"{rc['clean_count']:,} 条", "剔除 3 条后复权 NaN 行"],
            ["未复权收盘均值 / 标准差", f"{rc['raw_price_mean']:.2f} / {rc['raw_price_std']:.2f} 元",
             f"{rc['clean_price_mean']:.2f} / {rc['clean_price_std']:.2f} 元", "分布稳定，无系统性畸变"],
            ["后复权均值（有效行）", f"{rc['raw_adj_mean']:.2f} 元（缺 {rc['raw_adj_nan']}）",
             f"{rc['clean_adj_mean']:.2f} 元（缺 0）", "确保收益率计算分母有效"],
            ["成交量中位数", f"{rc['raw_vol_median_m']:.2f} 百万股", f"{rc['clean_vol_median_m']:.2f} 百万股", "几乎不变"],
            ["日收益率均值 / 标准差", "—（未计算）", f"{rc['clean_ret_mean_pct']:+.4f}% / {rc['clean_ret_std_pct']:.4f}%",
             f"极值 [{rc['clean_ret_min_pct']:+.2f}%, {rc['clean_ret_max_pct']:+.2f}%]"],
            ["质量标记分布", "—", f"正常 {rc['clean_flag_counts'].get('正常',0):,} · 大幅波动 {rc['clean_flag_counts'].get('大幅波动',0)} · 前序缺口 {rc['clean_flag_counts'].get('前序缺口',0)}",
             "异常不删只标，缺口显式留痕"],
        ],
        caption="表 3-3  快照 #2 清洗前后关键描述性统计对比",
        col_widths=[1.62, 1.48, 1.82, 1.85],
        font_size=7.6,
        pad=(32, 32, 48, 48),
    )

    q_rows = []
    for code in sorted(SNAP["by_code_q2"]):
        info = SNAP["by_code_q2"][code]
        note = "源数据缺口" if info["missing"] >= 6 else ("末日无效剔除" if info["missing"] == 1 else "完整")
        q_rows.append([code, SNAP["names"].get(code, code), SNAP["sectors"].get(code, "—"),
                       info["missing"], info["large"], note])
    add_styled_table(
        doc,
        ["代码", "名称", "所属行业", "缺失日", ">10% 波动", "质量说明"],
        q_rows,
        caption="表 3-4  快照 #2 全部 21 只标的逐只质量统计明细",
        col_widths=[0.85, 1.15, 0.95, 0.72, 0.85, 2.25],
        align_right=(3, 4),
        font_size=7.3,
        pad=(24, 24, 52, 52),
    )

    add_img(doc, make_missing_bar(), "图 3-1  快照 #2 透视矩阵 18 个缺失位置分布图", width=5.85)
    add_img(doc, IMG / "15_jobs_cleaning_logs.png",
            "图 3-2  系统界面“最近采集日志”实测截图（完整输出 [清洗统计]/[缺失处理]/[异常标记]）", width=5.95)

    add_h2(doc, "3.3 脏数据注入与随机打乱验证实验")
    add_p(doc, "因为腾讯公开行情接口返回的数据整体质量很高，正常跑下来重复和冲突记录都是 0 条。为了确认我们的清洗流水线不是只在干净数据上“走个过场”，魏若欣和我专门写了一个只读验证脚本 scripts/verify_cleaning.py：从正式数据库只读取出快照 #3（25,332 行）作为基准，人为构造了全套脏数据——挖掉贵州茅台 2 个交易日制造缺口、复制 5 条完全相同的精确重复行、给招商银行和银行 ETF 各造 1 条同日异价的冲突副本（双边共 4 行）、在三个不同日期塞入负价格/复权 NaN/负成交量 3 条无效行、混入 999998 与 999999 两条名单外未知代码、再给工商银行某日注入 +15% 跳升（同时会引发次日 −13.04% 反向大幅波动，新增 2 条极值），最后用 sample(frac=1, random_state=42) 把全部 25,342 行的顺序彻底打乱，直接交给生产环境同一个 prepare() 函数检验。",
          first_line_indent_chars=2)
    add_p(doc, "这个实验还帮我们实测验证了一个很有意思的细节：第一版脚本里我们不小心把 3 条非法值都放在了同一个日期 2026-12-26，结果运行后它们没有计入 invalid，而是先触发了第 2 步同日同码的 conflict 双边隔离——这恰好印证了代码里“先隔离冲突、再校验数值有效性”的执行顺序是严格生效的。把三条非法行分散到不同日期后，全部 6 类统计与断言 100% 精确吻合，最终输出行 25,332 − 2（挖缺）− 2（冲突原行）= 25,328 行严丝合缝。实跑控制台输出见代码 3-2 与图 3-3。",
          first_line_indent_chars=2)
    add_code_block(
        doc,
        """=== 原始真实快照 #3 清洗日志（对照组） ===
[清洗统计] 检测总数 25332 条 | 去重删除 0 条 | 冲突隔离 0 条 | 无效删除 0 条 | 未知代码 0 条 | 保留 25332 条
[缺失处理] 透视矩阵缺失 15 个（688012 缺 9 天，688981 缺 6 天），按“不填零、不插值、留空并延续滚动窗口、含缺口区间不报最大回撤”处理
[异常标记] 单日涨跌幅绝对值大于 10% 共 51 条，保留真实行情并标注为“大幅波动”

=== 注入脏数据 + 随机打乱行序后清单（实验组） ===
基准行数 25332 - 人工挖缺 2 + 精确重复 5 + 冲突副本 2 + 无效值 3 + 未知代码 2 = 输入脏数据 25342 行（另注入 1 条 +15% 单日大幅波动，全表随机打乱）

=== prepare() 实际清洗输出日志（实验组） ===
[清洗统计] 检测总数 25342 条 | 去重删除 5 条 | 冲突隔离 4 条 | 无效删除 3 条 | 未知代码 2 条 | 保留 25328 条
[缺失处理] 透视矩阵缺失 19 个（512800 缺 1 天，600036 缺 1 天，600519 缺 2 天，688012 缺 9 天，688981 缺 6 天），按“不填零、不插值、留空并延续滚动窗口、含缺口区间不报最大回撤”处理
[异常标记] 单日涨跌幅绝对值大于 10% 共 53 条，保留真实行情并标注为“大幅波动”

[断言通过] 全部 6 类脏数据检测、删除、隔离、缺口留空与异常保留 100% 精确匹配！""",
        caption="代码 3-2  scripts/verify_cleaning.py 实跑输出（对照真实快照 #3，6 类断言全部通过）",
    )
    add_img(doc, IMG / "23_verify_cleaning_terminal.png",
            "图 3-3  脏数据注入与随机打乱验证终端实跑截图（scripts/verify_cleaning.py）", width=6.15)

    add_h2(doc, "3.4 为什么坚持缺口不填零、异常只标不删")
    add_p(doc, "在做清洗决策时，最容易随手写出的一行代码就是 ffill() 前向填充或者把缺口填 0。我们专门拿一个简单算例算过账：假设某股票周一收盘 100 元、周二数据缺失、周三收盘 104 元。如果用前向填充把周二补成 100 元，序列里就会凭空多出一个周二 0% 的假收益，并且把跨两天的 +4% 变动生硬地全压到周三，直接拉低波动率的标准差估计；如果直接填 0 就更离谱了。所以我们坚持把缺失原样留空（pct_change(fill_method=None)），相邻缺口后的首条记录明确标为“前序缺口”，且只要某标的在统计窗口内存在缺口，就不强行汇报最大回撤。同样，对于 51 条单日波动超 10% 的记录（科创板和创业板实行 20% 涨跌幅制度，这是完全合法的真实行情），删除它们会直接抹掉尾部风险，因此只打标签不删除。至于标准化和归一化，我们严格区分使用场景：机器学习岭回归的 StandardScaler 只在训练集上拟合后转换验证集和测试集；前端净值对比图则统一把首个共同收盘日归一化为 100，二者互不混用。",
          first_line_indent_chars=2)
    add_p(doc, "经过这一套把关，干净、无假收益污染的 25,161 条后复权日线落进了 clean_quotes 表，为第 4 章开展多表连接、长宽透视和跨行业聚合统计打好了基础。",
          first_line_indent_chars=2, space_after=4)

    # =========================================================================
    # Chapter 4: 数据规整与聚合
    # =========================================================================
    add_h1(doc, "4  数据规整与聚合", page_break=True)
    add_h2(doc, "4.1 多表连接与长宽表透视")
    add_p(doc, "原始行情表只记录了 6 位代码和价量数字，不包含标的所属行业、资产类别（ETF/股票/指数）和跟踪指数。因此在规整阶段，我们先将清洗后的日线长表与 instruments 元数据表按 code 做左连接，并显式传入 validate='many_to_one'——这个参数是我们特意加上的安全阀，万一哪天元数据表不小心写进了重复代码，merge() 会直接报错中止，而不是悄悄把行情行数翻倍。随后通过 pivot(index='day', columns='code', values='adj') 把长表透视为“交易日 × 标的代码”宽表矩阵，在宽表上一次性向量化算出全部标的的日收益率和滚动波动率，再映射回填到长表 clean_quotes 中，兼顾了数值计算效率和关系型数据库查询。",
          first_line_indent_chars=2)
    add_code_block(
        doc,
        """q = q[valid].merge(target_meta, how="left", on="code", validate="many_to_one")
stats["unknown"] = int(q.name.isna().sum())
q = q[q.name.notna()].sort_values(keys)
prices = q.pivot(index="day", columns="code", values="adj")   # 长表 → 宽表透视
returns = prices.pct_change(fill_method=None)                  # 缺口留空不填零""",
        caption="代码 4-1  多对一连接与长宽表透视（节选自 app/analysis.py）",
    )
    add_p(doc, "为了直观呈现长宽表转换前后的形态变化，表 4-1(a) 与表 4-1(b) 分别抽取了快照 #2 连接后的 5 行长表样例和透视后的最近 4 个交易日宽表矩阵片段：",
          first_line_indent_chars=2)

    long_rows = [
        [r["day"], r["code"], r["name"], r["sector"], f"{r['price']:.3f}", f"{r['adj']:.3f}", r["ret_pct"]]
        for r in DEEP["long_sample"]
    ]
    add_styled_table(
        doc,
        ["日期 (day)", "代码", "名称", "行业", "未复权", "后复权", "日收益"],
        long_rows,
        caption="表 4-1(a)  规整前：连接后的长表样例（2026-12-14 节选 5 行）",
        col_widths=[1.02, 0.80, 1.00, 0.80, 1.02, 1.15, 0.98],
        align_right=(4, 5, 6),
        font_size=7.7,
        pad=(28, 28, 48, 48),
    )
    add_styled_table(
        doc,
        ["交易日"] + [f"{c}" for c in DEEP["wide_cols"]],
        DEEP["wide_sample"],
        caption="表 4-1(b)  透视后：日 × 标的代码后复权宽表矩阵样例（最近 4 日 × 5 只 ETF 及沪深 300）",
        col_widths=[1.05] + [0.953] * 6,
        align_right=(1, 2, 3, 4, 5, 6),
        font_size=7.7,
        pad=(28, 28, 44, 44),
    )

    add_h2(doc, "4.2 五年多级透视与 21 只标的全局聚合统计")
    add_p(doc, "在 aggregate() 中，我们按 [sector, kind, code] 以及自然年份（外加“全部”全样本期）做多级 groupby 聚合，一次性统计样本数 n、区间收益率 gain、年化波动率 vol 和最大回撤 draw 并落入 metrics 表。把 2022 至 2026 五年的结果按“行业 × 资产类型 × 年份”透视展开后（表 4-2、图 4-1），不同板块长达五年的周期性格立刻浮现出来：",
          first_line_indent_chars=2)

    yp_rows = []
    for r in DEEP["yearly_pivot"]:
        yp_rows.append([r["sector"], r["kind"]] + [f"{r['years'][y]:+.2f}%" for y in DEEP["years"]])
    add_styled_table(
        doc,
        ["行业", "资产类型"] + [f"{y} 年" for y in DEEP["years"]],
        yp_rows,
        caption="表 4-2  2022—2026 五年逐年 × 五行业 × 资产类型收益率透视表（groupby + pivot_table）",
        col_widths=[0.90, 1.07] + [0.96] * 5,
        align_right=(2, 3, 4, 5, 6),
        font_size=7.8,
        pad=(30, 30, 46, 46),
    )
    add_img(doc, make_yearly_sector_chart(), "图 4-1  2022—2026 五行业 ETF 与个股中位数年度收益对比柱状图", width=6.45)

    fm_rows = [
        [
            r["code"], r["name"], r["sector"], r["kind"], str(r["n"]),
            f"{r['gain_pct']:+.2f}%" if r["gain_pct"] is not None else "—",
            f"{r['vol_pct']:.2f}%" if r["vol_pct"] is not None else "—",
            f"{r['draw_pct']:.2f}%" if r["draw_pct"] is not None else "缺口不报",
        ]
        for r in DEEP["full_metrics"]
    ]
    add_styled_table(
        doc,
        ["代码", "标的", "行业", "类型", "样本 n", "全期收益", "年化波动", "最大回撤"],
        fm_rows,
        caption="表 4-3  全部 21 只研究标的 2022—2026 全样本期多级分组聚合汇总表（含缺口标的回撤规则）",
        col_widths=[0.74, 0.98, 0.72, 0.62, 0.68, 0.98, 0.98, 1.07],
        align_right=(4, 5, 6, 7),
        font_size=7.3,
        pad=(23, 23, 42, 42),
    )

    add_h2(doc, "4.3 近一年同窗对照与我们得出的业务结论")
    add_p(doc, "考虑到全样本期里中微公司和中芯国际存在少量缺失交易日，如果直接跨行业比全期数字并不公平。因此在 cross_section() 里，我们把全部 5 个行业 20 只标的严格对齐到近一年完全共同的交易日区间（2025-12-15 至 2026-12-14，共用 231 组共同有效日收益），结果见表 4-4：",
          first_line_indent_chars=2)
    add_styled_table(
        doc,
        ["行业", "个股收益中位数", "行业 ETF 收益", "收益差（百分点）", "个股波动中位数", "ETF 年化波动"],
        [
            ["半导体", "+15.24%", "+12.86%", "**+2.38**", "57.85%", "54.21%"],
            ["银行", "+10.64%", "+9.94%", "**+0.70**", "12.81%", "15.60%"],
            ["医药", "−3.45%", "+1.30%", "−4.75", "31.91%", "23.81%"],
            ["新能源", "−38.40%", "−33.45%", "−4.95", "32.95%", "30.87%"],
            ["白酒", "−15.78%", "−7.74%", "−8.04", "19.71%", "14.67%"],
        ],
        caption="表 4-4  近一年共同区间五行业风险收益对照（2025-12-15 至 2026-12-14，231 组共同日收益）",
        col_widths=[0.92, 1.18, 1.15, 1.22, 1.18, 1.12],
        align_right=(1, 2, 3, 4, 5),
        font_size=8.0,
    )
    add_p(doc, "把五年透视表和近一年同窗表合起来看，我们可以非常笃定地回答第一部分业务问题：", first_line_indent_chars=2)
    add_bullet(doc, "并不存在“买个股一定跑赢 ETF”或“买 ETF 一定更稳”的万能规律：",
               "近一年共同窗口中，只有半导体（+2.38 个百分点）和银行（+0.70 个百分点）的三只代表股收益中位数跑赢对应 ETF；医药、新能源、白酒三组全部跑输，其中白酒组个股中位数落后酒 ETF 高达 8.04 个百分点。")
    add_bullet(doc, "跨年度周期分化和结构背离极其明显：",
               "白酒 ETF 和三只白酒股中位数在 2022—2026 连续五个自然年全部录得负收益；半导体则是典型的暴涨暴跌周期，2022 年 ETF 大跌 35.42%，但 2024 年个股中位数飙升 62.74%、2025 年 ETF 上涨 51.87%。更值得玩味的是 2024 年的新能源组：新能源 ETF 全年微跌 3.17%，但三只龙头代表股中位数却大涨 47.77%，这生动说明了在行业洗牌期，头部龙头和全行业指数之间可能出现巨大撕裂。")
    add_bullet(doc, "银行是五个板块中唯一的低波防守例外：",
               "半导体波动率断层居首（近一年个股中位波动 57.85%、ETF 54.21%），而银行不仅波动最低，还是五个行业中唯一出现“三只大行/股份行代表股中位波动（12.81%）反而低于行业 ETF（15.60%）”的板块。")
    add_img(doc, IMG / "05_scatter_annual.png", "图 4-2  银行行业风险收益散点分布与历年年度收益柱状图", width=5.9)
    add_img(doc, IMG / "06_context_season.png", "图 4-3  五行业同窗比较表与行业 ETF 月度季节性热力图", width=5.9)
    add_p(doc, "截面聚合帮我们看清了不同行业和资产类型之间的静态差距，但静态收益数字抹平了过程里的震荡起伏。第 5 章我们将视角切入时间轴，从多频率重采样、滚动波动极值、月度季节性和动态调仓回测四个角度还原风险收益的演化路径。",
          first_line_indent_chars=2, space_after=4)

    # =========================================================================
    # Chapter 5: 时间序列分析
    # =========================================================================
    add_h1(doc, "5  时间序列分析", page_break=True)
    add_h2(doc, "5.1 日/周/月三级重采样、滚动波动与同环比")
    add_p(doc, "在时间序列模块中，我们实现了日频（D）、周频（W-FRI，取每周最后一个实际交易日）和月频（ME，取每月最后一个实际交易日）三级重采样，并基于连续后复权价格计算 7 日和 30 日滚动年化波动率、行业 ETF 的 MA7/MA30 均线，以及月环比（MoM）和年同比（YoY）。先看银行组近一年窗口（2025-12-15 至 2026-12-14，242 个共同交易日）的逐只指标（表 5-1）：同一银行板块内，建设银行区间收益高达 +22.28%、最大回撤仅 7.68%，而招商银行仅 +5.51%、回撤 10.99%，个股间的分化再次验证了“拿单只股票代表整个行业很容易失真”。",
          first_line_indent_chars=2)
    add_styled_table(
        doc,
        ["代码 / 标的", "末日收盘（元）", "区间收益", "月环比 MoM", "年同比 YoY", "年化波动", "最大回撤"],
        [
            ["512800 银行ETF", "0.896", "+9.94%", "−0.67%", "+10.21%", "15.34%", "11.25%"],
            ["600036 招商银行", "42.850", "+5.51%", "+1.49%", "+5.62%", "12.21%", "10.99%"],
            ["601398 工商银行", "8.780", "+10.64%", "−1.61%", "+10.47%", "12.66%", "8.69%"],
            ["601939 建设银行", "11.580", "+22.28%", "−3.12%", "+22.28%", "14.20%", "7.68%"],
        ],
        caption="表 5-1  银行组近一年风险收益与同环比明细（2025-12-15 至 2026-12-14）",
        col_widths=[1.48, 0.96, 0.86, 0.90, 0.90, 0.84, 0.83],
        align_right=(1, 2, 3, 4, 5, 6),
        font_size=7.9,
    )

    add_p(doc, "为了检验不同观测频率对风险度量的影响，我们选取银行 ETF（低波）、半导体 ETF（高波）和沪深 300（大盘）做了全样本日/周/月三级重采样对照（表 5-2）。对照结果非常有启发：银行 ETF 在日频、周频和月频下的年化波动率几乎纹丝不动（16.81% → 16.30% → 16.33%），表现高度接近经典随机游走；而半导体 ETF 的年化波动率从日频 39.13% 跃升到月频 **45.13%**，单月最差跌去 33.98%、单月最好暴涨 39.12%——月度年化波动明显高于日度年化波动（方差比大于 1），说明半导体板块在中短期存在较强的趋势延续和肥尾风险。从银行组的 30 日滚动波动曲线（图 5-2）也能看出，即便在低波板块里，波动率也绝非恒定常数，例如银行 ETF 的 30 日滚动波动在 2026-05-26 曾低至 8.96%，短短两个月后到 2026-07-22 就拉升至 22.07%。",
          first_line_indent_chars=2)
    rs_rows = [
        [r["code"], r["name"], r["freq"], str(r["n_obs"]), f"{r['mean_ret_pct']:+.3f}%",
         f"{r['ann_vol_pct']:.2f}%", f"{r['min_ret_pct']:+.2f}%", f"{r['max_ret_pct']:+.2f}%"]
        for r in DEEP["resamp"]
    ]
    add_styled_table(
        doc,
        ["代码", "标的", "重采样频率", "点数", "期均收益", "年化波动", "最差单期", "最佳单期"],
        rs_rows,
        caption="表 5-2  日（D）/ 周（W-FRI）/ 月（ME）三级重采样统计特征对照（2022—2026 全样本）",
        col_widths=[0.72, 0.90, 1.05, 0.58, 0.88, 0.88, 0.88, 0.88],
        align_right=(3, 4, 5, 6, 7),
        font_size=7.7,
        pad=(28, 28, 44, 44),
    )
    add_img(doc, IMG / "03_overview_bank.png", "图 5-1  银行行业对比主屏（累计收益、ETF MA7/MA30 均线与排名条）", width=5.9)
    add_img(doc, IMG / "04_overview_vol.png", "图 5-2  银行行业 30 日滚动波动率趋势视图", width=5.9)

    add_h2(doc, "5.2 滚动波动极值周期与 12 个月度季节性矩阵")
    add_p(doc, "进一步扫描 2022—2026 全样本内五只行业 ETF 的 30 日滚动年化波动率极值（表 5-3），我们发现一个高度一致的宏观共振现象：银行（39.92%）、新能源（62.49%）、白酒（46.24%）和医药（62.64%）四只 ETF 的五年波动最高峰不约而同集中在 **2024 年 10 月中旬至 11 月上旬**（对应当时全市场急涨急震阶段）；唯独半导体 ETF 的历史最高 30 日滚动波动 **83.16%** 出现在 **2026-08-05**，说明科技成长板块除受大盘共振影响外，还伴随独立的景气与情绪脉冲。",
          first_line_indent_chars=2)
    ve_rows = [
        [r["sector"], f"{r['code']} {r['name']}", f"{r['mean_vol30']:.2f}%",
         f"{r['max_day']}（{r['max_vol30']:.2f}%）", f"{r['min_day']}（{r['min_vol30']:.2f}%）"]
        for r in DEEP["vol_extremes"]
    ]
    add_styled_table(
        doc,
        ["行业", "行业 ETF", "均值 vol30", "历史峰值日期（vol30）", "历史低谷日期（vol30）"],
        ve_rows,
        caption="表 5-3  2022—2026 五只行业 ETF 30 日滚动年化波动率极值与均值",
        col_widths=[0.74, 1.35, 0.90, 1.89, 1.89],
        align_right=(2,),
        font_size=7.7,
    )

    add_p(doc, "在季节性探索部分，我们对五只行业 ETF 计算月度收益并按 1—12 日历月取均值（表 5-4）。从历史样本看，半导体 ETF 在 6 月平均收益较高（+9.66%）、7 月明显回吐（−7.23%）；银行 ETF 在 7 月与 11 月偏强。但我们在报告和前端均明确提醒：五年数据下每个日历月其实只有 4 到 5 个独立观测样本，单个极端年份就足以左右月均值，因此季节性矩阵只适合作为探索性观察，不能当成稳定的择时依据。",
          first_line_indent_chars=2)
    sm_rows = []
    for sec in ["银行", "新能源", "半导体", "白酒", "医药"]:
        bm = DEEP["season_matrix"][sec]
        sm_rows.append([sec] + [f"{bm[str(m)]:+.1f}" if bm[str(m)] is not None else "—" for m in range(1, 13)])
    add_styled_table(
        doc,
        ["行业 ETF"] + [f"{m}月" for m in range(1, 13)],
        sm_rows,
        caption="表 5-4  五只行业 ETF 1—12 月度季节性平均收益率矩阵（单位：%，仅作探索参考）",
        col_widths=[0.83] + [0.495] * 12,
        align_right=tuple(range(1, 13)),
        font_size=7.2,
        pad=(26, 26, 26, 26),
    )

    add_h2(doc, "5.3 五行业月度再平衡组合回测与波动阈值预警")
    add_p(doc, "第 4 章我们看到的是三只个股各自的“中位数收益”，但在真实操作里，投资者往往会把资金平均分散到三只股票上定期调仓。因此我们编写了按月再平衡的三股等权组合回测：期初各投 1/3 资金，每个月末最后一个共同交易日收盘恢复等权（当前版本未扣佣金、印花税与滑点）。把五个行业放在 2025-12-15 至 2026-12-14 同一窗口下跑完（表 5-5、图 5-3），出现了三个很值得深挖的现象：",
          first_line_indent_chars=2)
    add_styled_table(
        doc,
        ["行业", "交易日", "组合收益", "ETF收益", "超额(pct)", "组合波动", "组合回撤", "组合比值", "ETF比值"],
        [
            ["半导体", "233", "+23.20%", "+12.86%", "**+10.33**", "54.84%", "47.96%", "0.44", "0.25"],
            ["医药", "242", "+10.76%", "+1.30%", "**+9.46**", "24.99%", "21.23%", "0.45", "0.06"],
            ["银行", "242", "+12.74%", "+9.94%", "**+2.80**", "11.47%", "**6.55%**", "**1.16**", "0.68"],
            ["新能源", "242", "−32.39%", "−33.45%", "+1.06", "23.66%", "40.18%", "−1.42", "−1.13"],
            ["白酒", "242", "−9.31%", "−7.74%", "−1.57", "17.99%", "25.66%", "−0.54", "−0.56"],
        ],
        caption="表 5-5  近一年五行业月度再平衡等权组合回测对比（2025-12-15 至 2026-12-14，快照 #2）",
        col_widths=[0.74, 0.58, 0.80, 0.78, 0.82, 0.78, 0.78, 0.76, 0.73],
        align_right=(1, 2, 3, 4, 5, 6, 7, 8),
        font_size=7.7,
        pad=(34, 34, 38, 38),
    )
    add_img(doc, make_backtest_grid(), "图 5-3  五行业等权月度再平衡组合 vs 行业 ETF 累计净值对比（快照 #2）", width=6.45)
    add_bullet(doc, "口径一变，医药组结论直接反转：",
               "前面表 4-4 里医药组三只个股的收益中位数跑输医药 ETF 4.75 个百分点，但做成等权月度再平衡组合后却反超 ETF +9.46 个百分点，原因在于等权组合完整享受了强势个股的均值贡献与再平衡红利，而中位数只取中间那一只。")
    add_bullet(doc, "银行等权组合交出最优风险收益比：",
               "银行组合在收益领先 ETF 2.80 个百分点的同时，把最大回撤从银行 ETF 的 11.25% 压低到 6.55%，收益波动比达到 1.16（明显高于 ETF 的 0.68），体现了优质龙头低相关性带来的分散降险效应。")
    add_bullet(doc, "必须把“相对跑赢”和“绝对盈利”分开看：",
               "新能源组无论看近一年（组合 −32.39% vs ETF −33.45%）还是看近三月（组合 −14.73% vs ETF −19.97%，图 5-4），等权组合都跑赢了对应 ETF，但绝对亏损依然超过三成；同时在 24% 波动阈值下，近三月共触发 13 次首次上穿预警（图 5-5）。")
    add_img(doc, IMG / "12_portfolio_backtest.png", "图 5-4  新能源近三月等权组合回测与风险收益对照（系统截图）", width=5.9)
    add_img(doc, IMG / "13_portfolio_watch_alert.png", "图 5-5  跨行业自选关注总表与 24% 波动阈值上穿预警明细", width=5.9)
    add_p(doc, "无论是滚动波动率还是阈值上穿预警，本质上都是在行情已经开始剧烈震荡之后才响起的“事后警报”。如果我们希望在收盘时就提前对未来五个交易日的波动水平做出量化预判，就需要引入第 6 章的机器学习回归建模。",
          first_line_indent_chars=2, space_after=4)

    # =========================================================================
    # Chapter 6: 机器学习建模
    # =========================================================================
    add_h1(doc, "6  机器学习建模", page_break=True)
    add_h2(doc, "6.1 回归任务定义、特征构造与模型选型")
    add_p(doc, "在确定建模方向时，我们刻意避开了“预测明天涨还是跌”的二分类任务——因为短期价格方向信噪比极低，分类准确率往往在 50% 上下晃动，很难做出真正有参考价值的结论。相比之下，收益波动率的聚集性在金融市场中非常稳健。因此我们把建模任务严格定义为**监督回归问题**：在每个交易日 t 收盘后，仅利用截至 t 日可得的历史量价信息，预测未来 5 个交易日（t+1 至 t+5）日收益的年化标准差（单位：波动率百分点）。既然预测的是连续数值，评价指标就必须是回归体系下的 MAE（平均绝对误差）、RMSE（均方根误差）、MedAE（中位绝对误差）与 R²，而不是分类问题使用的精确率（Precision）与召回率（Recall）。",
          first_line_indent_chars=2)
    add_styled_table(
        doc,
        ["特征名称", "中文标签", "计算口径（仅使用 t 日及之前可得信息）", "风险维度含义"],
        [
            ["vol5 / vol10 / vol20", "5/10/20 日波动率", "过去 k 日日收益样本标准差 × √252 × 100", "短中期波动聚集水平"],
            ["lag", "当日收益率", "adj[t] / adj[t−1] − 1", "最新单日价格冲击"],
            ["momentum", "10 日动量", "adj[t] / adj[t−10] − 1", "近期累计趋势强度"],
            ["relative_volume", "相对成交量", "volume[t] / mean(volume[t−9:t])", "当日交易拥挤与活跃度"],
        ],
        caption="表 6-1  波动率预测模型 6 维输入特征定义（app/learning.py）",
        col_widths=[1.48, 1.25, 2.54, 1.50],
        font_size=7.8,
    )

    add_p(doc, "模型选型上我们没有随便堆砌黑盒算法，而是按“朴素基线 → 正则线性模型 → Bagging 树集成 → Boosting 树集成”的递进结构组织了四组对照，外加前端支持动态注册的极端随机树（表 6-2）：先用“直接拿过去 5 日波动率当未来 5 日预测”作为零参数历史基线，用来检验机器学习到底有没有真正产生增量价值；再用岭回归（Ridge(alpha=5)）处理 vol5/vol10/vol20 之间的多重共线性；接着用随机森林捕捉波动率与动量、成交量之间的非线性交互并压低方差；最后用梯度提升测试迭代拟合残差能否更进一步。",
          first_line_indent_chars=2)
    add_styled_table(
        doc,
        ["模型名称", "算法结构与核心超参数", "设计定位与选用意图"],
        [
            ["历史基线", "朴素规则：直接取当日 vol5", "零参数基准，检验机器学习是否真比“延续近期波动”更准"],
            ["岭回归", "StandardScaler + Ridge(alpha=5)", "处理多周期波动率共线性，提供稳健的线性参照"],
            ["随机森林", "48 棵树, max_depth=8, min_samples_leaf=25", "捕捉非线性交互与波动均值回归，控制过拟合"],
            ["梯度提升", "48 棵树, max_depth=3, learning_rate=0.06", "浅树顺序拟合残差，对比 Bagging 与 Boosting 差异"],
            ["极端随机树 v1", "前端动态注册扩展 (48 棵树, depth=8)", "验证模型管理版本新增、启停与误差对比闭环"],
        ],
        caption="表 6-2  对比模型定位与核心超参数配置",
        col_widths=[1.15, 2.68, 2.94],
        font_size=7.6,
        pad=(30, 30, 48, 48),
    )

    add_h2(doc, "6.2 防泄漏时间切分（Purged Split）")
    add_p(doc, "金融时间序列建模最隐蔽的坑就是数据泄漏：一是绝对不能用 train_test_split(..., shuffle=True) 随机打乱日期；二是即便按 70% / 15% / 15% 顺序切分，靠近切分点前 4 天的训练样本，它的未来 5 日标签（target_end）依然会跨进验证期！为此我们在 app/learning.py 中参考金融机器学习的 Purged Split 思路，强制要求训练集每一行都满足 target_end < v，验证集每一行都满足 target_end < t，彻底切除跨界标签；同时把测试集最后 5 天尚未到期的 100 行预测保留显示但留空 actual、不参与误差打分。",
          first_line_indent_chars=2)
    add_code_block(
        doc,
        """v, t = days[int(len(days) * 0.70)], days[int(len(days) * 0.85)]
train = frame[(frame.target_end < v) & frame.actual.notna()]
validation = frame[(frame.day >= v) & (frame.target_end < t) & frame.actual.notna()]
test = frame[frame.day >= t]""",
        caption="代码 6-1  清除跨界未来 5 日标签的防泄漏时序切分（app/learning.py）",
    )
    add_styled_table(
        doc,
        ["切分阶段", "预测发起日范围", "有效评估行数", "边界标签隔离说明"],
        [
            ["训练集", "2022-02-08 至 2025-06-17", "16,280", "最晚 target_end ≤ 2025-06-24（严格早于验证期）"],
            ["验证集", "2025-06-25 至 2026-03-16", "3,435", "最晚 target_end ≤ 2026-03-23（严格早于测试期）"],
            ["测试集", "2026-03-24 至 2026-12-15", "3,497", "保存 3,597 行预测，末 100 行未到期留空不填零"],
        ],
        caption="表 6-3  池化样本时序切分边界（快照 #2）",
        col_widths=[0.85, 1.95, 1.05, 2.92],
        align_right=(2,),
        font_size=7.8,
    )

    add_h2(doc, "6.3 全局评估、分行业改善与特征重要性")
    add_p(doc, "在 3,497 行独立样本外测试集上，全部三类 scikit-learn 模型都大幅甩开了历史基线（表 6-4）：历史基线的测试 MAE 为 14.18 个百分点、决定系数 R² 仅有 0.076；而按验证集选出的最优模型**随机森林**把测试 MAE 降到 **11.17**（相对降幅 **21.2%**），中位绝对误差 MedAE 从 8.88 降到 7.47，R² 跃升至 **0.411**（岭回归在 RMSE 17.66 与 R² 0.414 上略微占优，说明线性平滑对极端大误差略稳）。同时，我们通过前端模型管理面板在当前快照动态注册了 极端随机树 v1（48 棵树），测得验证 MAE 9.66、测试 MAE 11.27，验证了模型扩展闭环。",
          first_line_indent_chars=2)
    ov = DEEP["ml_overall"]
    add_styled_table(
        doc,
        ["方法 / 版本", "验证 MAE", "测试 MAE", "测试 RMSE", "MedAE", "测试 R²", "平均偏差"],
        [
            ["历史基线 (vol5)", "11.85", f"{ov['历史基线']['mae']:.2f}", f"{ov['历史基线']['rmse']:.2f}", f"{ov['历史基线']['medae']:.2f}", f"{ov['历史基线']['r2']:.3f}", f"{ov['历史基线']['bias']:+.2f}"],
            ["岭回归 (α=5)", "10.03", f"{ov['岭回归']['mae']:.2f}", f"**{ov['岭回归']['rmse']:.2f}**", f"{ov['岭回归']['medae']:.2f}", f"**{ov['岭回归']['r2']:.3f}**", f"{ov['岭回归']['bias']:+.2f}"],
            ["**随机森林（优选）**", "**9.54**", f"**{ov['随机森林']['mae']:.2f}**", f"{ov['随机森林']['rmse']:.2f}", f"**{ov['随机森林']['medae']:.2f}**", f"{ov['随机森林']['r2']:.3f}", f"{ov['随机森林']['bias']:+.2f}"],
            ["梯度提升 (lr=0.06)", "9.70", f"{ov['梯度提升']['mae']:.2f}", f"{ov['梯度提升']['rmse']:.2f}", f"{ov['梯度提升']['medae']:.2f}", f"{ov['梯度提升']['r2']:.3f}", f"{ov['梯度提升']['bias']:+.2f}"],
            ["极端随机树 v1*", "9.66", "11.27", "17.86", "—", "—", "—"],
        ],
        caption="表 6-4  独立测试期多指标评估汇总（n=3,497；*为界面动态注册版本）",
        col_widths=[1.48, 0.85, 0.85, 0.90, 0.82, 0.90, 0.97],
        align_right=(1, 2, 3, 4, 5, 6),
        font_size=7.7,
    )

    add_p(doc, "把测试误差按行业和逐只标的拆开来看（表 6-5、表 6-7），结果非常扎实：随机森林在 **20/20 只全部研究标的**上都低于历史基线，没有任何一只拖后腿；而且呈现清晰的“高波板块绝对与相对改善都更明显”规律——半导体测试 MAE 从 29.15 降至 22.36（降幅 23.3%，中微公司单只从 37.52 降到 27.06），医药降 23.1%，新能源降 22.5%，低波的银行和白酒也分别降低 15.3% 和 11.4%。从特征重要性看（表 6-6），三个算法高度一致地把 **20 日波动率** 排在绝对第一位（随机森林 76.01%、梯度提升 73.13%、岭回归 49.56%），这与金融直觉高度契合：仅用 5 日窗口容易被一两天的偶发异动带偏，而 20 日（约一个交易月）波动率才真正锚定了标的所处的中期波动中枢。",
          first_line_indent_chars=2)
    sec_rows = [
        [r["sector"], str(r["n"]), f"{r['actual_mean']:.2f}%", f"{r['历史基线']:.2f}", f"{r['岭回归']:.2f}",
         f"{r['随机森林']:.2f}", f"{r['梯度提升']:.2f}", f"**−{r['rf_imp_pct']:.1f}%**"]
        for r in DEEP["ml_by_sector"]
    ]
    add_styled_table(
        doc,
        ["行业", "测试样本", "实际均值", "基线 MAE", "岭回归", "随机森林", "梯度提升", "RF 降幅"],
        sec_rows,
        caption="表 6-5  分行业独立测试集 MAE 对比与相对基线改善幅度",
        col_widths=[0.80, 0.78, 0.88, 0.88, 0.82, 0.88, 0.88, 0.85],
        align_right=(1, 2, 3, 4, 5, 6, 7),
        font_size=7.7,
    )

    feat_order = ["20日波动率", "10日波动率", "5日波动率", "10日动量", "相对成交量", "当日收益率"]
    imp_rows = [
        [f, f"{SNAP['importance']['随机森林'].get(f, 0):.2f}%",
         f"{SNAP['importance']['梯度提升'].get(f, 0):.2f}%",
         f"{SNAP['importance']['岭回归'].get(f, 0):.2f}%"]
        for f in feat_order
    ]
    add_styled_table(
        doc,
        ["输入特征", "随机森林权重", "梯度提升权重", "岭回归系数占比"],
        imp_rows,
        caption="表 6-6  三种默认机器学习模型归一化特征重要性对比（快照 #2）",
        col_widths=[1.97, 1.60, 1.60, 1.60],
        align_right=(1, 2, 3),
        font_size=7.8,
    )

    ml_rows = [
        [r["code"], r["name"], r["sector"], r["n"], f"{r['base']:.2f}", f"{r['ridge']:.2f}",
         f"{r['rf']:.2f}", f"{r['gb']:.2f}", f"−{r['gain']:.2f}"]
        for r in SNAP["by_code"]
    ]
    add_styled_table(
        doc,
        ["代码", "标的", "行业", "样本", "基线 MAE", "岭回归", "随机森林", "梯度提升", "较基线降幅"],
        ml_rows,
        caption="表 6-7  全部 20 只研究标的独立测试期 MAE 明细（20/20 全部低于历史基线，按降幅排序）",
        col_widths=[0.74, 0.96, 0.72, 0.56, 0.76, 0.72, 0.76, 0.76, 0.79],
        align_right=(3, 4, 5, 6, 7, 8),
        font_size=7.2,
        pad=(22, 22, 40, 40),
    )

    add_h2(doc, "6.4 按波动率分档的误差拆解与残差诊断")
    add_p(doc, "跑完总体 MAE 之后，我和何芝宇专门问了自己一个问题：模型平均误差确实降了 21.2%，那它到底是在什么时候表现好，又在什么时候会失效？于是我们把 3,497 条测试样本按实际未来 5 日波动率切分成五个档位，并画出了预测值 vs 实际值散点与残差直方图（表 6-8、图 6-2）。拆开之后，模型的真实脾气一览无余：",
          first_line_indent_chars=2)
    reg_rows = [
        [r["regime"], r["range"], str(r["n"]), f"{r['历史基线_mae']:.2f}", f"{r['岭回归_mae']:.2f}",
         f"{r['随机森林_mae']:.2f}", f"{r['梯度提升_mae']:.2f}", f"{r['rf_bias']:+.2f}"]
        for r in DEEP["regime_rows"]
    ]
    add_styled_table(
        doc,
        ["波动档位", "实际区间", "样本 n", "基线 MAE", "岭回归", "随机森林", "梯度提升", "RF 平均偏差"],
        reg_rows,
        caption="表 6-8  按实际 5 日波动率分档的测试集误差与偏差拆解",
        col_widths=[1.22, 0.92, 0.62, 0.78, 0.74, 0.78, 0.78, 0.93],
        align_right=(2, 3, 4, 5, 6, 7),
        font_size=7.5,
        pad=(28, 28, 40, 40),
    )
    add_p(doc, "在中高波动（22.2–37.3%）和高波动（37.3–56.3%）两个最常见的主力区间，随机森林把基线误差几乎腰斩（13.75→7.17、19.26→10.96），中高波区均值偏差几乎为零（−0.02）；但在两个极端尾巴上，问题非常明显：在低波 Q1（1.2–14.0%）区间，随机森林存在 **+7.61 pct** 的系统高估（MAE 7.98 反而略差于基线 7.46）；而在极端尖峰前 10%（56.3–182.9%）区间，随机森林出现高达 **−38.89 pct** 的严重低估（MAE 39.01 甚至高于基线 35.95），图 6-2(a) 右侧大片散点明显贴在 40%–60% 水平带下方，残差分布因此呈现明显的左偏长尾。从原理上这完全说得通——回归树叶节点输出的是训练集局部均值、L2 正则会把预测往均值拉回，面对突发暴涨暴跌引起的短期尖峰天然会“猜得太保守”。正是这个拆解，让我们没有停留在“MAE 降了所以模型很完美”的表面结论上，也为第 8 章提出分位数回归和非对称损失改进指明了具体方向。",
          first_line_indent_chars=2)

    add_img(doc, make_model_mae_chart(), "图 6-1  默认四种方法验证集与独立测试集 MAE 对比柱状图", width=5.85)
    add_img(doc, make_rf_diag_chart(), "图 6-2  随机森林预测值 vs 实际值散点与残差分布诊断图（n=3,497）", width=6.35)
    add_img(doc, IMG / "09_models_forecast.png", "图 6-3  新能源宁德时代未来 5 日波动率预测曲线与历史基线对比", width=5.85)
    add_img(doc, IMG / "10_models_mgmt.png", "图 6-4  模型评估与版本管理（含动态注册极端随机树 v1 版本）", width=5.85)
    add_img(doc, IMG / "11_models_compare_imp.png", "图 6-5  模型误差对比柱状图与特征重要性条形图", width=5.85)

    # =========================================================================
    # Chapter 7: 可视化与报告导出
    # =========================================================================
    add_h1(doc, "7  可视化与报告导出", page_break=True)
    add_h2(doc, "7.1 六视图交互大屏设计与单条详情溯源")
    add_p(doc, "为了让前面几章的分析结果能真正被用户翻看、筛选和核查，刘怡璐和我把前端做成了本地托管 Plotly.js 的六视图响应式中文大屏（完全不依赖外部 CDN，离线演示也能秒开）。每个图表都按规范配置了中文标题、坐标轴单位、图例和交互悬浮框，并坚持“一套筛选器同时驱动图表与明细”的原则：顶部切换行业、快捷周期、自定义起止日期或历史快照，整页数据联动刷新。在“行情明细”视图里，用户可以按全部标的、仅个股、仅 ETF 或单只代码做精准过滤（图 7-1），点任意一行右侧的“详情 →”就能弹出单条溯源窗口，直接看到这一天的未复权收盘价、后复权价、成交量、日收益率、7/30 日波动、质量标记、所属快照号、具体采集来源以及精确采集时间（图 7-2），真正做到从宏观曲线一路下钻到单条原始记录。",
          first_line_indent_chars=2)
    add_styled_table(
        doc,
        ["导航视图", "主要图表与组件", "关键联动筛选控件", "回答的核心业务问题"],
        [
            ["行业对比", "折线/面积/散点/柱状/热力图", "行业、周期、频率、图例", "同业个股 vs ETF 谁赚得多、波动多大"],
            ["行情明细", "分页表格 + 详情溯源弹窗", "资产类别、代码、起止日期", "逐日回溯未/后复权价、来源与异常标记"],
            ["波动预测", "预测曲线 + 误差柱状 + 重要性条", "标的、快照、模型启停/新增", "哪个模型更准、什么特征贡献最大"],
            ["组合回测", "双净值曲线 + 预警表 + 自选表", "行业、周期、波动预警阈值", "等权调仓效果如何、何时触发高波告警"],
            ["代码快查", "归一化对比折线 + 10 日明细", "任意 6 位主/对比代码、时间窗", "临时查看研究池外任意 A 股/ETF 表现"],
            ["数据中心", "任务表 + 质量卡 + 对比/审计表", "快照选择、字典搜索、权限控制", "数据是否干净、安全与备份是否到位"],
        ],
        caption="表 7-1  前端六视图可视化布局、联动控件与业务定位",
        col_widths=[0.90, 1.85, 1.82, 2.20],
        font_size=7.6,
        pad=(30, 30, 48, 48),
    )
    add_img(doc, IMG / "07_records_filter.png", "图 7-1  行情明细按代码筛选与分页展示（600036 招商银行）", width=5.9)
    add_img(doc, IMG / "08_record_detail.png", "图 7-2  单条行情记录详情弹窗（未复权/后复权价、来源、采集时间与标记）", width=5.25)

    add_h2(doc, "7.2 三格式一致性导出体系与实物核验")
    add_p(doc, "做数据导出时最怕“界面显示一个数、导出的 Excel 又是另一个数”，或者 CSV 用 Excel 双击打开中文全乱码、股票代码 000858 变成 858。在架构设计上，我们让页面展示和 CSV、Excel、Word 三种导出全部共用同一个 views.view() 计算入口，严格绑定当前快照号与筛选条件；CSV 显式写入 utf-8-sig（BOM 头 EF BB BF）并将代码保持为文本字符串，Excel 通过 openpyxl 一次性生成 7 张冻结首行并带自动筛选的工作表，Word 报告则用 Matplotlib 生成 155 dpi 中文字体折线图并嵌入 3 张汇总表（表 7-2）。为了实际检验导出文件的可用性，我们在白酒组（含 000568 泸州老窖和 000858 五粮液两只带前导零代码）执行了真实导出并逐项检查了生成字节与原图，实物核验见图 7-3 和图 7-4。",
          first_line_indent_chars=2)
    add_styled_table(
        doc,
        ["导出格式", "实现技术栈", "输出内容与关键细节", "核验重点"],
        [
            ["CSV (.csv)", "csv + utf-8-sig", "全匹配逐日明细，UTF-8 BOM 防 Excel 中文乱码", "验证首 3 字节 EF BB BF 及 000858 前导零"],
            ["Excel (.xlsx)", "openpyxl", "7 工作表：行情明细/行业比较/波动率预测/全样本评估/跨行业同窗/ETF月度季节性/筛选与来源", "验证 7 表完整、首行冻结、筛选口径一致"],
            ["Word (.docx)", "Matplotlib + docx", "2 张中文走势图（净值与回撤）+ 3 张汇总表 + 结论与局限", "验证中文字体无方块、表格与页面数值一致"],
        ],
        caption="表 7-2  三种导出格式设计与核验要点（app/exports.py）",
        col_widths=[1.05, 1.25, 2.82, 1.65],
        font_size=7.7,
    )
    add_img(doc, IMG / "24_export_csv_xlsx_preview.png",
            "图 7-3  系统真实导出 CSV（UTF-8 BOM 保留 000568/000858 前导零）与 7 工作表 Excel 实物核验", width=6.15)
    add_img(doc, IMG / "25_export_docx_preview.png",
            "图 7-4  系统真实导出 Word 分析报告结构、内嵌表 1 与两张中文 Matplotlib 原图核验", width=6.15)

    # =========================================================================
    # Chapter 8: 结论与展望
    # =========================================================================
    add_h1(doc, "8  结论与展望", page_break=True)
    add_h2(doc, "8.1 主要研究结论")
    add_p(doc, "回过头来对照我们在第 1 章提出的两个业务问题，经过整套真实数据采集、清洗、聚合、回测与建模验证，我们得到了以下清晰且可复核的结论：",
          first_line_indent_chars=2)
    add_bullet(doc, "关于同行业代表股与 ETF 的风险收益比较：",
               "在 2022—2026 五年跨度中，行业周期差异远大于单一资产标签——白酒连续五年收负，半导体弹性极致，2024 年新能源指数与三只龙头甚至走出 −3.17% 与 +47.77% 的剧烈背离。在近一年共同 231 个有效交易日里，仅半导体（+2.38 pct）和银行（+0.70 pct）的个股中位数跑赢对应 ETF；若改为月度再平衡的三股等权组合，半导体（+10.33 pct）、医药（+9.46 pct）、银行（+2.80 pct）和新能源（+1.06 pct）四组领先 ETF，其中银行等权组合把最大回撤压低至 6.55%、收益波动比达 1.16。但新能源组合虽相对领先，绝对仍亏损 32.39%，说明任何相对收益评价都必须结合绝对收益和回撤一起看。")
    add_bullet(doc, "关于未来五日波动率的机器学习预测：",
               "在严格清除跨界未来标签的 Purged Split 口径下，岭回归、随机森林和梯度提升三类模型在 3,497 条独立测试样本上均大幅跑赢历史基线（随机森林 MAE 由 14.18 降至 11.17，相对降幅 21.2%，R² 由 0.076 升至 0.411，且 20/20 只研究标的全面下降）。三个算法一致把 20 日波动率识别为第一主导特征。同时，按波动率分档的残差诊断表明，模型在中高波与高波区效果最好，但在前 10% 极端尖峰期存在 −38.89 pct 的系统低估。")
    add_bullet(doc, "关于数据清洗与系统工程落地：",
               "快照 #2 实证剔除 3 条末日后复权 NaN 行并保留 18 个缺口与 51 条大幅波动；只读脏数据打乱实验 6 类断言 100% 匹配；整套系统在本地 HTTPS 下稳定跑通 5 项必做、6 类选做以及自定义行业池和任意代码快查，29 项单元测试全部通过。")

    add_h2(doc, "8.2 我们在分析与工程上最坚持的三项取舍")
    add_p(doc, "整个项目做下来，我觉得比堆功能更重要的，是我们团队在几个关键细节上没有图省事、而是坚持按合理逻辑落地：", first_line_indent_chars=2)
    add_styled_table(
        doc,
        ["关键取舍", "我们放弃的省事做法 vs 最终坚持的方案与验证证据"],
        [
            ["**统计口径不糊弄**", "放弃缺失前向填充/填零和随机切分数据集；坚持缺口留空不填零、含缺口禁用最大回撤、Purged Split 清除跨界标签，并主动做脏数据打乱验证与波动分档残差诊断暴露模型短板。"],
            ["**数据快照可复核**", "放弃直接覆盖单张行情表；坚持不可变快照 run + SHA-256 指纹绑定页面与三格式导出，通过 /api/compare 追踪 #2→#3 的 171 行新增与 3 行修订，新加的行业池与代码快查不污染旧快照。"],
            ["**安全与恢复解耦**", "放弃把账号审计和行情塞进单库；坚持 market.db 与 accounts.db 双库物理隔离（恢复历史行情绝不丢账号也不抹审计），叠加 Fernet 密文、Argon2id、EC TLS 强制 HTTPS 和 RBAC 401/403。"],
        ],
        caption="表 8-1  项目在统计口径与系统工程上的三项核心取舍",
        col_widths=[1.35, 5.42],
        font_size=7.8,
    )

    add_h2(doc, "8.3 客观局限与下一步改进设想")
    add_p(doc, "受课程周期和公开免费数据源限制，当前版本仍存在四处明显的不足，我们同样坦诚记录在案作为后续迭代方向（表 8-2）：", first_line_indent_chars=2)
    add_styled_table(
        doc,
        ["现有局限", "对结果可能产生的影响", "下一步可落地的改进方向"],
        [
            ["固定三只现存龙头股", "存在选择与幸存者偏差，ETF 行业覆盖更广", "接入历史逐期指数成分股名单并做多组抽样对比"],
            ["回测未扣交易成本", "月度再平衡毛收益略高于真实实盘净收益", "引入佣金、印花税、冲击滑点与买入持有策略对照"],
            ["5 日标签相邻重叠", "相邻预测日共享 4 个未来交易日，测试行非完全独立", "采用时间滚动重训（Walk-forward）并单独评估不重叠窗口"],
            ["极端尖峰明显低估", "前 10% 极端波动区随机森林平均低估 −38.89 pct", "尝试分位数回归（Quantile Regression）或非对称损失输出置信区间"],
        ],
        caption="表 8-2  当前版本的客观局限与下一步改进路线",
        col_widths=[1.52, 2.55, 2.70],
        font_size=7.8,
    )

    add_h2(doc, "8.4 参考文献与数据来源说明")
    refs = [
        "[1] 腾讯证券公开日线接口 (web.ifzq.gtimg.cn/appstock/app/fqkline/get). A 股与 ETF 未复权/后复权日线行情 [DB/OL]. 采集时间 2026-12.",
        "[2] AKShare 开源财经数据接口库 (akshare==1.20.78). stock_zh_a_hist_tx 与沪深 300 指数日线回退通道 [CP/OL]. https://akshare.akfamily.xyz.",
        "[3] McKinney W. Python for Data Analysis (3rd ed.) [M]. O'Reilly Media, 2022.（pandas 清洗、连接透视与多频重采样参考）",
        "[4] Pedregosa F, et al. Scikit-learn: Machine Learning in Python [J]. Journal of Machine Learning Research, 2011, 12: 2825-2830.",
        "[5] López de Prado M. Advances in Financial Machine Learning [M]. Wiley, 2018.（金融时间序列 Purged Split 防泄漏切分方法参考）",
        "[6] Plotly Technologies Inc. Plotly JavaScript Open Source Graphing Library [CP/OL]. https://plotly.com/javascript/.",
    ]
    for r in refs:
        add_p(doc, r, size=8.4, space_before=0, space_after=1.8, line_spacing=1.24, first_line_indent_chars=0)

    # =========================================================================
    # Appendix A: 组内分工与开发协作复盘
    # =========================================================================
    add_h1(doc, "附录 A  组内分工与开发协作复盘", page_break=True)
    add_h2(doc, "A.1 组内职责与贡献率分配表")
    add_p(doc, "我们小组共 4 位同学，从选题讨论、编码联调到测试写作均深度参与；结合统筹架构、双库安全工程与全链路联调的实际投入，组长郑小君贡献率为 37%，何芝宇、刘怡璐、魏若欣三位同学各占 21%（合计 100%），且每位同学都能完整阐述自己负责模块的设计取舍与运行细节：",
          first_line_indent_chars=2)
    add_styled_table(
        doc,
        ["学号与姓名", "角色定位", "具体负责模块与主要产出", "贡献率"],
        [
            ["0242233\n郑小君（组长）", "组长\n架构与安全工程",
             "牵头确定双研究问题与系统架构；负责双通道日线采集与 18:00/手动当日调度、market.db 与 accounts.db 双库物理隔离、"
             "SHA-256 快照指纹、Fernet 密文/Argon2id/EC TLS 强制 HTTPS、RBAC 鉴权、定时备份校验回滚、审计日志与快照差异对比，并统筹集成联调与终稿把关。", "37%"],
            ["0242264\n何芝宇", "数据分析与建模",
             "负责六步清洗流水线与缺口不填零口径落地、many_to_one 连接与长宽表透视、五年多级聚合与近一年 231 共同日对齐、"
             "日/周/月重采样与 12 月季节性分析、月度再平衡三股等权组合回测，以及 6 维特征工程、Purged Split、三类回归模型、动态极端随机树与分档误差诊断。", "21%"],
            ["0242262\n刘怡璐", "前端大屏与导出",
             "负责六视图响应式 Plotly 中文大屏（行业对比、行情明细、波动预测、组合回测、代码快查、数据中心）、单条记录详情弹窗、"
             "自定义研究行业池管理界面、跨行业自选总表、波动阈值预警、双库可检索数据字典，以及 CSV/7 表 Excel/Word 三格式一致性导出。", "21%"],
            ["0242254\n魏若欣", "测试验证与报告",
             "负责编写 29 项 pytest 自动化单元测试与只读脏数据打乱验证脚本（scripts/verify_cleaning.py），组织桌面端与 390px 移动端权限验收、"
             "采集并复核全部 25 张最新实测图，协助整理实证数据口径、撰写实验报告与制作答辩展示文稿。", "21%"],
        ],
        caption="表 A-1  小组成员分工与贡献率表（合计 100%）",
        col_widths=[1.08, 1.18, 3.93, 0.58],
        align_center=(3,),
        font_size=7.9,
        pad=(46, 46, 60, 60),
    )

    add_h2(doc, "A.2 开发联调中的真实踩坑与人工把关复盘")
    add_p(doc, "在整个系统从零跑到稳定的过程中，我们用到了现代开发辅助工具提效，但所有核心口径判断、线上联调排错和边界校验都是团队成员自己一行行试出来、拍板修掉的。这里记录五个印象最深的真实排错经历：",
          first_line_indent_chars=2)
    add_bullet(doc, "1. 跨行业自选接口返回行号而非股票名称的 pandas 陷阱：",
               "联调 /api/watchlist 时，我们发现自选表里标的“名称”列居然显示成了整数 1、2。顺着排查 app/main.py 才发现，从 DataFrame 切出来的单行 Series 上写 m.name 访问的是 pandas 的行索引名而不是“name”列；改成显式字典下标 m['name'] 并在 tests/test_api.py 里补上断言后彻底解决。")
    add_bullet(doc, "2. 登录门禁页仍能看到主导航栏的 CSS 优先级冲突：",
               "首次测试空库初始化页面时，虽然 HTML 标签上已经加了 hidden 属性，但顶部导航栏和主内容区还是露了出来。检查浏览器样式后发现 style.css 里的 nav { display: flex; } 与 #content { display: grid; } 覆盖了浏览器默认的 [hidden] 隐藏规则，补上全局 [hidden] { display: none !important; } 后登录隔离彻底干净。")
    add_bullet(doc, "3. 离线演示模式下“代码快查”误触发外网请求：",
               "新增 GET /api/lookup 后跑测试时，replay(150) 模拟行情的日期在 2022 年，接口按当前系统时间倒推 365 天在本地快照里没查到记录，于是意外走到了在线 AKShare 实时抓取。我们把本地快照回看锚点改成该标的在当前快照内的最大交易日 MAX(day)，彻底保证了离线 --demo 模式下零外网依赖。")
    add_bullet(doc, "4. 脏数据注入脚本验证出冲突拦截优先级：",
               "第一次写 scripts/verify_cleaning.py 时把 3 条非法数值放在同一个日期，触发了 conflict 而非 invalid，让我们反向核实了 prepare() 里冲突检测确实跑在有效性校验前面；拆到 3 个不同日期后 6 类断言全部一次通过。")
    add_bullet(doc, "5. 浏览器新增路由报 404 的旧进程残留排查：",
               "在加上 /api/security-status 和 /api/audit 路由后刷新页面却遇到红色 404 报错，排查发现是 8765 端口上还驻留着此前启动的旧 Python 进程（静态 JS 读到了新代码，后端进程还在跑旧路由），停止旧 PID 重启服务并用 Ctrl+F5 强刷后全部接口恢复正常的 200/401 状态。")

    # =========================================================================
    # Appendix B: 运行说明与关键结果复核
    # =========================================================================
    add_h1(doc, "附录 B  运行说明与关键结果复核", page_break=True)
    add_h2(doc, "B.1 运行环境与核心依赖")
    add_p(doc, "开发与验收环境为 Windows 10/11（同时兼容 macOS/Linux），推荐 Python 3.11（已在 3.11.16 实测通过）。核心依赖写在根目录 requirements.txt：cryptography>=44、argon2-cffi>=23、akshare==1.20.78、fastapi、uvicorn、pandas、numpy、scikit-learn、matplotlib、plotly、python-docx、openpyxl、tzdata、httpx、pytest。",
          first_line_indent_chars=2)

    add_h2(doc, "B.2 启动、演示与验证命令")
    add_code_block(
        doc,
        """# 1. 一键启动（自动创建 .venv、安装依赖、生成 EC 自签名 TLS 证书并启动 HTTPS 服务）
.\\start.bat

# 2. 手动启动（PowerShell）
py -3.11 -m venv .venv
.\\.venv\\Scripts\\python.exe -m pip install -r requirements.txt
.\\.venv\\Scripts\\python.exe launch.py

# 3. 离线演示模式（独立数据库 data/demo.db，HTTPS 端口 8766，断网可用）
.\\start.bat --demo

# 4. 课堂演示推荐模式（暂停后台 18:00 自动采集；手动点击“更新真实行情”仍直抓当天）
$env:ETF_MODE='manual'
.\\.venv\\Scripts\\python.exe launch.py

# 5. 全量自动化测试与只读脏数据打乱验证
.\\.venv\\Scripts\\python.exe -m pytest -q
.\\.venv\\Scripts\\python.exe scripts/verify_cleaning.py""",
        caption="代码 B-1  常用启动、演示、测试与数据验证命令",
    )
    add_p(doc, "首次在浏览器打开 https://127.0.0.1:8765 时，信任本机自签名证书后即可按页面引导创建首个管理员账号；若尝试通过明文 HTTP 访问，中间件会直接返回 400 拒绝连接。",
          size=8.7, first_line_indent_chars=2)

    add_h2(doc, "B.3 关键实证与工程结果一键复核清单")
    add_styled_table(
        doc,
        ["复核操作", "预期输出 / 核对结果"],
        [
            ["在数据中心打开快照 #2", "原始 25,164 条，清洗 25,161 条，无效剔除 3 条，缺口 18 个"],
            ["在数据中心对比 #2 → #3", "新增 171 行、删除 0 行、复权/成交量修订 3 行、一致 25,158 行"],
            ["查看 2025-12-15~2026-12-14", "半导体收益差 +2.38 pct，银行 +0.70 pct，白酒 −8.04 pct"],
            ["进入银行组组合回测（同窗）", "等权组合收益 +12.74%、最大回撤 6.55%（ETF 11.25%）"],
            ["查看波动预测全样本评估", "随机森林 MAE 11.17 (R²=0.411) vs 基线 14.18 (0.076)，20/20 全降"],
            ["运行 scripts/verify_cleaning.py", "输入脏数据 25,342 行 → 保留 25,328 行，6 类断言全部通过"],
            ["运行 pytest -q", "29 项单元测试全部通过（覆盖权限/加密/备份/模型/动态池/快查）"],
        ],
        caption="表 B-1  快照 #2 实证指标与系统工程复核表",
        col_widths=[2.55, 4.22],
        font_size=7.8,
    )

    add_styled_table(
        doc,
        ["测试文件", "用例覆盖范围"],
        [
            ["test_analysis.py", "清洗去重/冲突/无效、收益/波动/回撤口径、基准缺失与 LRU 缓存"],
            ["test_api.py", "筛选导出 CSV/Excel/Word、HTTPS/RBAC/密文、动态模型、审计、行业池与快查"],
            ["test_backup.py", "配置加密往返、旧库迁移、备份恢复一致性、自动回滚与不兼容结构拒载"],
            ["test_context.py", "跨行业共同交易日对齐与 ETF 月度季节性边界"],
            ["test_learning.py", "未来 5 日标签防泄漏切分、样本一致性与特征重要性"],
            ["test_pipeline.py", "指纹去重发布、自动备份、失败保旧快照与清洗明细审计日志"],
            ["test_schedule.py", "18:00 调度边界、防重复触发、AKShare 回退与手动更新直抓当天"],
            ["test_source.py", "按日缓存复用与离线快照读取"],
        ],
        caption="表 B-2  29 项 pytest 自动化测试模块分布",
        col_widths=[1.55, 5.22],
        font_size=7.6,
        pad=(28, 28, 52, 52),
    )

    force_all_text_black_in_section1(doc)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(OUT))
    print(f"Generated {OUT} ({OUT.stat().st_size:,} bytes, abstract={len(ABSTRACT)} chars)")


if __name__ == "__main__":
    build()
