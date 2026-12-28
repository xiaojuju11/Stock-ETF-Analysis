"""Build the comprehensive upgraded Word course report using the official filled-in JXUFE cover."""

from copy import deepcopy
from io import BytesIO
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn, nsdecls
from docx.shared import Cm, Inches, Pt, RGBColor

ROOT = Path(r"d:\Stock-ETF-Analysis")
ORIG = ROOT / "output" / "大作业优化版" / "分工修订版" / "同行研析-大作业报告.docx"
IMG = ROOT / "docs" / "images"
OUT = ROOT / "output" / "大作业优化版" / "同行研析-大作业报告-升级版.docx"

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

NAVY = "0E2340"
NAVY_RGB = RGBColor(0x0E, 0x23, 0x40)
BLUE = "145BD6"
BLUE_RGB = RGBColor(0x14, 0x5B, 0xD6)
TEAL = "007E74"
TEAL_RGB = RGBColor(0x00, 0x7E, 0x74)
ORANGE_RGB = RGBColor(0xD9, 0x72, 0x18)
MUTED_RGB = RGBColor(0x5B, 0x6D, 0x82)
TEXT_RGB = RGBColor(0x1B, 0x2B, 0x3C)

ABSTRACT = (
    "针对“同行业代表股相对行业 ETF 的风险收益差异”与“未来五日波动率能否被机器学习更准预测”两个问题，"
    "本文构建了全链路财经分析系统“同行研析”。系统支持 18:00 自动与手动直抓当日行情、SQLite 双库隔离"
    "（行情库 10 表与独立安全审计库 3 表）、Fernet 加密与 HTTPS、RBAC 权限、定时备份与校验恢复、"
    "动态模型管理、自定义行业池及任意代码快查。基于真实快照 #2（25,161 条），半导体与银行个股中位收益"
    "跑赢 ETF；等权月度再平衡后四组领先 ETF；随机森林测试 MAE 为 11.17 个百分点，较基线 14.18 降 21.2%。"
)


# ---------------------------------------------------------------------------
# High-res diagrams generated from exact verified Snapshot #2 data
# ---------------------------------------------------------------------------
def make_arch_diagram():
    fig, ax = plt.subplots(figsize=(9.2, 3.3), dpi=180)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 36)
    ax.axis("off")
    fig.patch.set_facecolor("white")

    layers = [
        (2, 19, 16, 13, "#0E2340", "1. 数据接入层", "腾讯日线 API\nAKShare 回退\n18:00 自动/手动当日\n--demo 离线回放"),
        (22, 19, 17, 13, "#145BD6", "2. 双库与安全层", "market.db (10表)\nSHA-256 指纹\naccounts.db (3表)\nFernet / Argon2id"),
        (43, 19, 17, 13, "#007E74", "3. 清洗与分析层", "去重/冲突/无效剔除\n缺口不填零\n连接/透视/聚合\n重采样/均线/回测"),
        (64, 19, 16, 13, "#D97218", "4. 建模与预测层", "6维特征工程\n70/15/15 防泄漏\n3默认模型+基线\n动态注册新版本"),
        (84, 19, 14, 13, "#3D5A80", "5. 展示与导出", "6视图 HTTPS 大屏\n任意代码快查\nCSV / 7表Excel\nWord 中文报告"),
    ]
    for x, y, w, h, color, title, body in layers:
        box = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.3,rounding_size=1.2",
                             facecolor=color, edgecolor="none")
        ax.add_patch(box)
        ax.text(x + w / 2, y + h - 2.3, title, ha="center", va="center",
                color="white", fontsize=8.8, fontweight="bold")
        ax.text(x + w / 2, y + h / 2 - 1.5, body, ha="center", va="center",
                color="#EEF3F8", fontsize=6.8, linespacing=1.5)
    for x1, x2 in [(18.4, 21.6), (39.4, 42.6), (60.4, 63.6), (80.4, 83.6)]:
        arr = FancyArrowPatch((x1, 25.5), (x2, 25.5), arrowstyle="-|>", mutation_scale=12,
                              color="#60738C", lw=1.6)
        ax.add_patch(arr)

    bottom_box = FancyBboxPatch((2, 3), 96, 11.5, boxstyle="round,pad=0.3,rounding_size=1.2",
                                facecolor="#F2F6FA", edgecolor="#CBD6E2", lw=1.0)
    ax.add_patch(bottom_box)
    ax.text(50, 12.2, "横切工程保障与 6 类选做支撑（全部真实后端 + 29 项自动化测试）",
            ha="center", va="center", color="#0E2340", fontsize=8.5, fontweight="bold")
    badges = [
        (5, "HTTPS 全站强制\nEC SECP256R1 TLS"),
        (21, "RBAC 权限隔离\nadmin/user · 401/403"),
        (37, "定时备份与恢复\n每日20:00 · 校验回滚"),
        (53, "操作审计日志\n独立库不随恢复回滚"),
        (69, "快照差异对比\n#2→#3 追踪复权修订"),
        (85, "动态行业池\nFernet 密文扩展"),
    ]
    for bx, label in badges:
        pill = FancyBboxPatch((bx, 4.7), 13.5, 5.5, boxstyle="round,pad=0.2,rounding_size=0.8",
                              facecolor="white", edgecolor="#D6DFE9", lw=0.8)
        ax.add_patch(pill)
        ax.text(bx + 6.75, 7.45, label, ha="center", va="center",
                color="#26415E", fontsize=6.4, linespacing=1.4)

    buf = BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight", pad_inches=0.12)
    plt.close(fig)
    buf.seek(0)
    return buf


def make_missing_bar():
    names = ["恒瑞医药\n600276", "隆基绿能\n601012", "招商银行\n600036", "中芯国际\n688981", "中微公司\n688012"]
    vals = [1, 1, 1, 6, 9]
    colors = ["#D97218", "#D97218", "#D97218", "#007E74", "#007E74"]
    fig, ax = plt.subplots(figsize=(6.8, 2.7), dpi=180)
    bars = ax.barh(names, vals, color=colors, height=0.58)
    for b, v in zip(bars, vals):
        ax.text(v + 0.18, b.get_y() + b.get_height() / 2,
                f"{v} 天（{'末日复权价无效剔除' if v == 1 else '源数据缺失'}）",
                va="center", fontsize=7.8, color="#263B52")
    ax.set_xlim(0, 14.5)
    ax.set_title("快照 #2 透视矩阵 18 个缺失位置分布（坚持不填零、不插值）", loc="left", fontsize=9.8, fontweight="bold", color="#0E2340", pad=8)
    ax.set_xlabel("缺失交易日数（天）", fontsize=8, color="#5B6D82")
    ax.grid(axis="x", color="#E5EDF5", lw=0.8)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color("#C5D2E0")
    ax.spines["bottom"].set_color("#C5D2E0")
    ax.tick_params(labelsize=8, colors="#334B63")
    buf = BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight", pad_inches=0.14)
    plt.close(fig)
    buf.seek(0)
    return buf


def make_model_mae_chart():
    labels = ["历史基线\n(vol5)", "岭回归\n(α=5)", "梯度提升\n(48棵树)", "随机森林\n(验证优选)"]
    val_mae = [11.85, 10.03, 9.70, 9.54]
    test_mae = [14.18, 11.45, 11.27, 11.17]
    x = [0, 1, 2, 3]
    w = 0.34
    fig, ax = plt.subplots(figsize=(6.8, 2.8), dpi=180)
    b1 = ax.bar([i - w / 2 for i in x], val_mae, w, label="验证集 MAE", color="#8A9DB5")
    b2 = ax.bar([i + w / 2 for i in x], test_mae, w, label="独立测试集 MAE", color="#145BD6")
    for b in list(b1) + list(b2):
        h = b.get_height()
        ax.text(b.get_x() + b.get_width() / 2, h + 0.25, f"{h:.2f}", ha="center", va="bottom", fontsize=7.5, color="#1B2B3C")
    ax.set_xticks(x, labels, fontsize=8.2)
    ax.set_ylim(0, 17)
    ax.set_ylabel("MAE（波动率百分点）", fontsize=8, color="#5B6D82")
    ax.set_title("快照 #2 四种方法验证集与独立测试集 MAE 对比（越低越优）", loc="left", fontsize=9.8, fontweight="bold", color="#0E2340", pad=8)
    ax.legend(frameon=False, fontsize=8, loc="upper right", ncol=2)
    ax.grid(axis="y", color="#E5EDF5", lw=0.8)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color("#C5D2E0")
    ax.spines["bottom"].set_color("#C5D2E0")
    buf = BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight", pad_inches=0.14)
    plt.close(fig)
    buf.seek(0)
    return buf


# ---------------------------------------------------------------------------
# XML / Styling helpers
# ---------------------------------------------------------------------------
def set_cell_shading(cell, fill_hex):
    tcPr = cell._tc.get_or_add_tcPr()
    for el in list(tcPr.findall(qn("w:shd"))):
        tcPr.remove(el)
    tcPr.append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>'))


def set_cell_margins(cell, top=80, bottom=80, left=110, right=110):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for side, val in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    for old in list(tcPr.findall(qn("w:tcMar"))):
        tcPr.remove(old)
    tcPr.append(tcMar)


def set_table_borders(table, color="D6DEE8"):
    tblPr = table._tbl.tblPr
    for old in list(tblPr.findall(qn("w:tblBorders"))):
        tblPr.remove(old)
    tblPr.append(
        parse_xml(
            f'<w:tblBorders {nsdecls("w")}>'
            f'<w:top w:val="single" w:sz="6" w:space="0" w:color="{NAVY}"/>'
            f'<w:bottom w:val="single" w:sz="8" w:space="0" w:color="{NAVY}"/>'
            f'<w:insideH w:val="single" w:sz="4" w:space="0" w:color="{color}"/>'
            '<w:left w:val="none"/><w:right w:val="none"/><w:insideV w:val="none"/>'
            "</w:tblBorders>"
        )
    )


def set_run_font(run, size=10, bold=False, color=TEXT_RGB, name="Calibri", east="Microsoft YaHei"):
    run.font.size = Pt(size)
    run.bold = bold
    run.font.color.rgb = color
    run.font.name = name
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), east)


def add_p(doc, text="", size=10, bold=False, color=TEXT_RGB, align=WD_ALIGN_PARAGRAPH.LEFT,
          space_before=0, space_after=5, line_spacing=1.42, first_line_indent=0):
    p = doc.add_paragraph()
    p.alignment = align
    pf = p.paragraph_format
    pf.space_before = Pt(space_before)
    pf.space_after = Pt(space_after)
    pf.line_spacing = line_spacing
    if first_line_indent:
        pf.first_line_indent = Pt(first_line_indent)
    if text:
        r = p.add_run(text)
        set_run_font(r, size=size, bold=bold, color=color)
    return p


def add_h1(doc, text, page_break=False):
    if page_break:
        doc.add_page_break()
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(14 if not page_break else 2)
    pf.space_after = Pt(7)
    pf.keep_with_next = True
    # Bottom accent border under H1
    pPr = p._p.get_or_add_pPr()
    pPr.append(
        parse_xml(
            f'<w:pBdr {nsdecls("w")}>'
            f'<w:bottom w:val="single" w:sz="10" w:space="4" w:color="{TEAL}"/>'
            "</w:pBdr>"
        )
    )
    r = p.add_run(text)
    set_run_font(r, size=15.5, bold=True, color=NAVY_RGB)
    return p


def add_h2(doc, text):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(10)
    pf.space_after = Pt(4)
    pf.keep_with_next = True
    r = p.add_run(text)
    set_run_font(r, size=12, bold=True, color=NAVY_RGB)
    return p


def add_h3(doc, text):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(7)
    pf.space_after = Pt(2)
    pf.keep_with_next = True
    r = p.add_run(text)
    set_run_font(r, size=10.5, bold=True, color=TEAL_RGB)
    return p


def add_bullet(doc, lead, body, size=9.8):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.left_indent = Pt(14)
    pf.first_line_indent = Pt(-9)
    pf.space_before = Pt(1)
    pf.space_after = Pt(3.5)
    pf.line_spacing = 1.38
    dot = p.add_run("▪  ")
    set_run_font(dot, size=9, bold=True, color=TEAL_RGB)
    if lead:
        r1 = p.add_run(lead)
        set_run_font(r1, size=size, bold=True, color=NAVY_RGB)
    r2 = p.add_run(body)
    set_run_font(r2, size=size, bold=False, color=TEXT_RGB)
    return p


def add_callout(doc, title, text, border_hex=BLUE, fill_hex="F2F6FC"):
    tb = doc.add_table(rows=1, cols=1)
    tb.alignment = WD_TABLE_ALIGNMENT.CENTER
    tb.autofit = False
    cell = tb.cell(0, 0)
    cell.width = Inches(6.6)
    set_cell_shading(cell, fill_hex)
    set_cell_margins(cell, top=110, bottom=110, left=160, right=140)
    tcPr = cell._tc.get_or_add_tcPr()
    tcPr.append(
        parse_xml(
            f'<w:tcBorders {nsdecls("w")}>'
            f'<w:left w:val="single" w:sz="18" w:space="0" w:color="{border_hex}"/>'
            '<w:top w:val="none"/><w:right w:val="none"/><w:bottom w:val="none"/>'
            "</w:tcBorders>"
        )
    )
    p = cell.paragraphs[0]
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.38
    if title:
        r1 = p.add_run(title + "：")
        set_run_font(r1, size=9.6, bold=True, color=NAVY_RGB)
    r2 = p.add_run(text)
    set_run_font(r2, size=9.5, color=TEXT_RGB)
    add_p(doc, "", space_after=4, line_spacing=1.0)


def add_code_block(doc, code_text, caption=""):
    if caption:
        add_p(doc, caption, size=8.5, bold=True, color=MUTED_RGB, space_before=4, space_after=2)
    tb = doc.add_table(rows=1, cols=1)
    tb.alignment = WD_TABLE_ALIGNMENT.CENTER
    tb.autofit = False
    cell = tb.cell(0, 0)
    cell.width = Inches(6.6)
    set_cell_shading(cell, "F5F7FA")
    set_cell_margins(cell, top=90, bottom=90, left=130, right=130)
    tcPr = cell._tc.get_or_add_tcPr()
    tcPr.append(
        parse_xml(
            f'<w:tcBorders {nsdecls("w")}>'
            '<w:left w:val="single" w:sz="12" w:space="0" w:color="60738C"/>'
            '<w:top w:val="single" w:sz="4" w:space="0" w:color="DCE3EB"/>'
            '<w:right w:val="single" w:sz="4" w:space="0" w:color="DCE3EB"/>'
            '<w:bottom w:val="single" w:sz="4" w:space="0" w:color="DCE3EB"/>'
            "</w:tcBorders>"
        )
    )
    p = cell.paragraphs[0]
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.18
    r = p.add_run(code_text.rstrip())
    set_run_font(r, size=8.2, color=RGBColor(0x1E, 0x2F, 0x45), name="Consolas", east="Microsoft YaHei")
    add_p(doc, "", space_after=4, line_spacing=1.0)


def add_styled_table(doc, headers, rows, caption="", col_widths=None, align_right=()):
    if caption:
        p = add_p(doc, caption, size=9, bold=True, color=NAVY_RGB, space_before=6, space_after=3)
        p.paragraph_format.keep_with_next = True
    tb = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tb.alignment = WD_TABLE_ALIGNMENT.CENTER
    tb.autofit = False
    set_table_borders(tb)
    total_w = 6.6
    widths = col_widths or [total_w / len(headers)] * len(headers)
    # Header row
    hdr_row = tb.rows[0]
    trPr = hdr_row._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:tblHeader"))
    for idx, text in enumerate(headers):
        cell = hdr_row.cells[idx]
        cell.width = Inches(widths[idx])
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_shading(cell, NAVY)
        set_cell_margins(cell, top=80, bottom=80, left=85, right=85)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT if idx in align_right else WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(str(text))
        set_run_font(r, size=8.6, bold=True, color=RGBColor(0xFF, 0xFF, 0xFF))
    # Data rows
    for r_idx, row in enumerate(rows):
        tr = tb.rows[r_idx + 1]
        trPr = tr._tr.get_or_add_trPr()
        trPr.append(OxmlElement("w:cantSplit"))
        bg = "F7F9FC" if r_idx % 2 == 1 else "FFFFFF"
        for c_idx, val in enumerate(row):
            cell = tr.cells[c_idx]
            cell.width = Inches(widths[c_idx])
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            set_cell_shading(cell, bg)
            set_cell_margins(cell, top=65, bottom=65, left=85, right=85)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.RIGHT if c_idx in align_right else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.25
            text = str(val)
            bold = text.startswith("**") and text.endswith("**")
            if bold:
                text = text[2:-2]
            r = p.add_run(text)
            set_run_font(r, size=8.4, bold=bold, color=NAVY_RGB if bold else TEXT_RGB)
    add_p(doc, "", space_after=4, line_spacing=1.0)
    return tb


def add_img(doc, source, caption, width=6.35):
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(4)
    p_img.paragraph_format.space_after = Pt(2)
    p_img.paragraph_format.keep_with_next = True
    run = p_img.add_run()
    if isinstance(source, (str, Path)):
        path = Path(source)
        if not path.exists():
            raise FileNotFoundError(f"Missing screenshot: {path}")
        run.add_picture(str(path), width=Inches(width))
    else:
        run.add_picture(source, width=Inches(width))
    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_before = Pt(0)
    p_cap.paragraph_format.space_after = Pt(6)
    rc = p_cap.add_run(caption)
    set_run_font(rc, size=8.6, color=MUTED_RGB)


def clear_section_1_body(doc):
    """Preserve official Section 0 (JXUFE cover + score table) and clear Section 1 body only."""
    body = doc._body._body
    found_cover_break = False
    to_remove = []
    for child in list(body):
        if found_cover_break:
            if child.tag == qn("w:sectPr"):
                continue
            to_remove.append(child)
        else:
            pPr = child.find(qn("w:pPr"))
            if pPr is not None and pPr.find(qn("w:sectPr")) is not None:
                found_cover_break = True
    assert found_cover_break, "Could not locate Section 0 break in original cover document!"
    for el in to_remove:
        body.remove(el)


def add_page_number_field(paragraph):
    run = paragraph.add_run()
    fldChar1 = parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="begin"/>')
    instrText = parse_xml(f'<w:instrText {nsdecls("w")} xml:space="preserve"> PAGE </w:instrText>')
    fldChar2 = parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="separate"/>')
    fldChar3 = parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="end"/>')
    run._r.append(fldChar1)
    run._r.append(instrText)
    run._r.append(fldChar2)
    run._r.append(fldChar3)
    set_run_font(run, size=8.5, color=MUTED_RGB)


def style_section_1(doc):
    sec = doc.sections[1]
    sec.top_margin = Inches(0.72)
    sec.bottom_margin = Inches(0.68)
    sec.left_margin = Inches(0.85)
    sec.right_margin = Inches(0.85)
    sec.different_first_page_header_footer = False
    hdr = sec.header
    hdr.is_linked_to_previous = False
    hp = hdr.paragraphs[0] if hdr.paragraphs else hdr.add_paragraph()
    hp.text = ""
    r1 = hp.add_run("同行研析　｜　股票与行业 ETF 风险收益对比分析及预测系统")
    set_run_font(r1, size=8.2, color=MUTED_RGB)
    pPr = hp._p.get_or_add_pPr()
    pPr.append(
        parse_xml(f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="4" w:space="3" w:color="DCE3EB"/></w:pBdr>')
    )
    ftr = sec.footer
    ftr.is_linked_to_previous = False
    fp = ftr.paragraphs[0] if ftr.paragraphs else ftr.add_paragraph()
    fp.text = ""
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rf = fp.add_run("江西财经大学 软件与物联网工程学院　｜　Python 数据分析课程大作业　｜　第 ")
    set_run_font(rf, size=8.2, color=MUTED_RGB)
    add_page_number_field(fp)
    rf2 = fp.add_run(" 页")
    set_run_font(rf2, size=8.2, color=MUTED_RGB)


def build():
    assert len(ABSTRACT) <= 300, f"Abstract too long: {len(ABSTRACT)}"
    doc = Document(str(ORIG))
    clear_section_1_body(doc)
    style_section_1(doc)

    # =========================================================================
    # Title / Abstract / Keywords page
    # =========================================================================
    add_p(doc, "基于 Python 的股票与行业 ETF", size=19, bold=True, color=NAVY_RGB,
          align=WD_ALIGN_PARAGRAPH.CENTER, space_before=16, space_after=2)
    add_p(doc, "风险收益对比分析及预测系统", size=19, bold=True, color=NAVY_RGB,
          align=WD_ALIGN_PARAGRAPH.CENTER, space_before=0, space_after=8)
    add_p(doc, "同行研析  ·  《Python 数据分析》课程大作业详尽实验报告（升级版）", size=9.8,
          color=TEAL_RGB, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=16)

    add_h2(doc, "摘　要")
    add_p(doc, ABSTRACT, size=10.2, first_line_indent=20, line_spacing=1.55, space_after=8)
    pk = add_p(doc, "", space_before=4, space_after=14)
    rk1 = pk.add_run("关键词：")
    set_run_font(rk1, size=10.2, bold=True, color=NAVY_RGB)
    rk2 = pk.add_run("行业 ETF；风险收益；时间序列；组合回测；波动率预测")
    set_run_font(rk2, size=10.2, color=TEXT_RGB)

    add_styled_table(
        doc,
        ["核心维度", "关键指标 / 规模", "对应实证或工程证据"],
        [
            ["研究样本", "5 个内置行业（可扩展）· 21 只标的 · 1,199 个交易日", "2022-01-04 至 2026-12-15（快照 #2）"],
            ["增量跟踪", "快照 #3 自动延续采集至 2026-12-25（25,332 行）", "快照差异对比查出新增 171 行、修订 3 行"],
            ["数据清洗", "原始 25,164 → 清洗 25,161；缺失 18 不填零", "脏数据打乱验证：25,342 → 25,328 全匹配"],
            ["模型预测", "3 个默认 sklearn 模型 + 1 基线 + 动态注册极端随机树", "随机森林 MAE 11.17 vs 基线 14.18（↓21.2%）"],
            ["系统功能", "5 项必做 + 6 类选做 + 动态行业池 + 代码快查", "29 项 pytest 测试 · 22 张最新高清实测图"],
        ],
        caption="报告核心成果速览",
        col_widths=[1.3, 2.8, 2.5],
    )

    add_callout(
        doc,
        "口径一致性说明",
        "本报告所有实证统计、回归误差与跨行业回测均严格锁定真实快照 #2（data/market.db，截至 2026-12-15，指纹 448918b2…），"
        "以确保正文文字、表格、图表与导出文件完全一致。同时第 2 章与第 3 章补充展示了最新快照 #3 增量对比、"
        "脏数据注入验证实验以及全部 6 类选做和 A+B 动态扩展功能的最新实测截图（2026-12-28 采集截取）。",
        border_hex=TEAL,
        fill_hex="EFF8F6",
    )

    # =========================================================================
    # Structured Contents Overview Page
    # =========================================================================
    add_h1(doc, "目　录", page_break=True)
    toc_rows = [
        ["第 1 章", "绪论", "选题背景、两大业务问题、样本范围与总体规划"],
        ["第 2 章", "数据与系统", "双通道采集、双库物理隔离架构、5 必做 + 6 选做 + A/B 动态扩展"],
        ["", "2.1 行情来源与调度", "腾讯日线 + AKShare 回退、18:00 自动调度 + 手动更新直抓当天"],
        ["", "2.2 核心字段与快照指纹", "price/adj/volume/source/fetched 口径与 SHA-256 不可变快照"],
        ["", "2.3 双库与安全架构", "market.db（10 表）与独立 accounts.db（3 表）物理隔离"],
        ["", "2.4 必做与 6 类选做实现", "权限、定时备份与恢复、Fernet/HTTPS、模型管理、业务、审计对比"],
        ["", "2.5 动态扩展（A + B）", "自定义研究行业池管理与任意 6 位 A 股/ETF 代码快查"],
        ["第 3 章", "数据清洗与准备", "清洗流水线、审计日志、脏数据注入打乱验证与业务理由"],
        ["第 4 章", "数据规整与聚合", "many_to_one 连接、长宽表透视、231 共同日五行业对照"],
        ["第 5 章", "时间序列分析", "重采样、滚动波动、MA7/MA30、同环比、季节性与五行业组合回测"],
        ["第 6 章", "机器学习建模", "回归任务口径、6 维特征、防泄漏切分、5 版本对比与特征解释"],
        ["第 7 章", "可视化与报告导出", "交互大屏、明细筛选详情弹窗与 CSV/Excel/Word 一致性导出"],
        ["第 8 章", "结论与展望", "核心发现、三大项目亮点、客观局限与下一步可检验改进"],
        ["附录 A", "组内分工表", "郑小君 / 何芝宇 / 刘怡璐 / 魏若欣 各 25% 职责与验收清单"],
        ["附录 B", "运行说明与复核表", "HTTPS 部署、环境变量、29 项测试与脏数据脚本复现步骤"],
    ]
    add_styled_table(doc, ["章节", "标题", "核心内容摘要"], toc_rows, col_widths=[1.0, 2.0, 3.6])
    add_p(doc, "注：本报告严格遵循《Python 数据分析》大作业任务书表 3 结构编写，共嵌入 22 张最新系统实测截图与 3 张统计/架构矢量图。",
          size=8.8, color=MUTED_RGB)

    # =========================================================================
    # Chapter 1: 绪论
    # =========================================================================
    add_h1(doc, "1  绪论", page_break=True)
    add_h2(doc, "1.1 选题背景")
    add_p(doc, "在 A 股行业配置与风险管理实践中，普通投资者与课程研究人员最常遇到两类极具现实意义的决策问题："
          "第一，看好某个行业时，应当直接买入跟踪该行业的场内 ETF，还是精选行业内的三只代表性龙头股？"
          "如果只挑出某一只事后涨幅最好的股票与 ETF 对比，结论往往带有强烈的选择偏差；只有把“典型个股中位数”"
          "与“按既定规则持有的等权组合”同时摆在同一时间窗内对比，才能看清收益与回撤的真实代价。"
          "第二，金融市场波动具有显著的聚集性与均值回归特征，在每个交易日收盘后，能否利用当日及此前可得的历史量价特征"
          "训练机器学习回归模型，更准确地预测未来五个交易日的年化波动率？", first_line_indent=20)

    add_h2(doc, "1.2 核心业务问题与研究目标")
    add_bullet(doc, "业务问题一（同类风险收益对比）：",
               "在同一行业、完全一致的交易日区间内，三只代表股的区间收益中位数以及按月恢复等权的三股组合，"
               "相对对应行业 ETF 的超额收益、年化波动率、最大回撤与收益波动比究竟如何？")
    add_bullet(doc, "业务问题二（短期波动率回归预测）：",
               "严格禁止使用未来信息的前提下，基于滞后收益、5/10/20 日滚动波动率、10 日价格动量与相对成交量，"
               "三类 scikit-learn 回归模型能否在独立样本外显著降低未来 5 个交易日年化波动率的预测误差（MAE / RMSE）？")
    add_bullet(doc, "工程闭环目标：",
               "拒绝零散的 Jupyter Notebook 拼接，构建真正可运行的本地 HTTPS Web 分析系统“同行研析”，"
               "完整打通“自动/手动采集 → 双库安全存储 → 清洗审计 → 规整聚合 → 时序回测 → 回归预测 → 可视化与多格式导出”。")

    add_h2(doc, "1.3 数据对象、研究范围与可扩展设计")
    add_p(doc, "默认基准研究池覆盖金融、高景气制造、科技周期、大消费与医疗五大典型行业，每组配置 1 只场内行业 ETF "
          "与 3 只代表性个股，另以沪深 300 指数（000300）作为全市场参照，合计 21 只标的。实证分析窗口为 2022-01-04 至 "
          "2026-12-15（1,199 个交易日，快照 #2）。需要说明的是，研究分组按业务主题固定指定，不隐含“三只股票在全部历史期间"
          "均为对应指数成分股”的假设。在此基础上，系统还实现了动态研究行业池管理与任意 6 位代码快查功能（详见 2.5 节），"
          "使研究者可随时扩展行业范围而不破坏既有快照结论。", first_line_indent=20)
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
        caption="表 1-1  五个内置核心研究行业及标的映射（app/universe.py）",
        col_widths=[0.9, 1.8, 1.3, 2.6],
    )

    add_h2(doc, "1.4 总体规划与本文工作")
    add_p(doc, "项目围绕课程任务书 100 分考核标准进行分层规划：以“核心数据分析 50 分”为主线串联清洗、规整、聚合、"
          "时间序列、机器学习与可视化六大环节；以“系统必做 20 分”确保采集、分表存储、筛选导出、大屏详情与报告导出零短板；"
          "以“选做 10 分”全量落地用户与权限、定时备份恢复、加密与 HTTPS、模型管理、业务功能及审计对比六大模块（拒绝假界面）；"
          "最后通过 29 项自动化单元测试、脏数据注入验证脚本和 22 张最新高清实测截图完成闭环验收。", first_line_indent=20)
    add_styled_table(
        doc,
        ["阶段", "关键里程碑", "核心产出文件 / 模块", "验收方式"],
        [
            ["一、采集入库", "双通道拉取、缓存续采、手动直抓当天", "app/source.py、pipeline.py", "test_schedule / test_source"],
            ["二、安全存储", "双库物理隔离、Fernet 密文、HTTPS TLS", "app/db.py、auth.py、security.py", "401/403、密文前缀与证书校验"],
            ["三、清洗审计", "六步清洗、控制台/界面日志、打乱验证", "app/analysis.py、verify_cleaning.py", "test_analysis / 注入断言全过"],
            ["四、分析建模", "连接透视、同环比、回测、防泄漏回归", "app/context.py、learning.py", "test_context / test_learning"],
            ["五、交互导出", "6 视图大屏、动态池/快查、三格式导出", "frontend/、app/exports.py", "test_api / 22 张浏览器实测图"],
            ["六、交付验收", "备份恢复回滚、报告与 12 页答辩 PPT", "app/backup.py、docs/、output/", "29 项 pytest 全绿"],
        ],
        caption="表 1-2  项目总体实施规划与验收矩阵",
        col_widths=[1.1, 2.0, 2.0, 1.5],
    )

    # =========================================================================
    # Chapter 2: 数据与系统
    # =========================================================================
    add_h1(doc, "2  数据与系统", page_break=True)
    add_h2(doc, "2.1 数据来源、双通道采集与调度策略")
    add_p(doc, "系统采用公开、免登录的真实 A 股日频行情接口，避免账号封禁风险并保留完整溯源字段：", first_line_indent=20)
    add_bullet(doc, "主通道与自动回退：",
               "通过腾讯证券日线接口（web.ifzq.gtimg.cn/appstock/app/fqkline/get）分两年一段拉取股票与 ETF 的未复权和后复权日线"
               "（快照 #2 共 23,965 条），若直接请求失败则自动切换 AKShare 的 stock_zh_a_hist_tx 接口并最多重试 3 轮；"
               "沪深 300 指数由 AKShare 腾讯接口获取（1,199 条）。需如实说明：两条路径共享腾讯上游，不能视作两个独立源相互交叉验证。")
    add_bullet(doc, "节流与断点续采：",
               "分段请求间主动休眠 0.22 秒，重试采用 1s / 2s 退避；逐标的原始 CSV 按请求截止日缓存于 data/tencent/<end>/，同日重启不重复发请求。")
    add_bullet(doc, "18:00 自动调度 + 手动更新直抓当天：",
               "FastAPI 生命周期启动后台调度线程，默认上海时间每日 18:00 后自动采集收盘稳定后的日线（启动时自动补采）；"
               "当管理员在数据中心手动点击“更新真实行情”时，后端 POST /api/collect/market 直接传入当日日期（end=today），"
               "收盘后上游一旦发布即可立即获取。另提供 --demo 独立模拟库（data/demo.db，端口 8766）与 ETF_MODE=manual 纯离线演示模式。")

    add_h2(doc, "2.2 核心字段口径与快照指纹机制")
    add_p(doc, "每条日线行情保留七项核心字段：交易日（day，YYYY-MM-DD）、标的代码（code，6 位字符串保留前导零）、"
          "未复权收盘价（price，供核查原始盘面）、后复权收盘价（adj，供收益率与净值计算，消除分红送转跳空）、"
          "成交量（volume，科创板与非科创板统一换算为股或份）、来源路径（source）与采集时间（fetched，含时区）。"
          "发布快照前，系统对剔除 fetched 后的行情数据、研究名单、运行模式、模型参数及科学计算库版本计算 SHA-256 指纹："
          "指纹相同则直接复用旧快照避免重复训练，任何数据或参数变化均发布独立新快照，保证历史结论 100% 可复现。", first_line_indent=20)

    add_h2(doc, "2.3 系统总体架构与双库物理隔离设计")
    add_img(doc, make_arch_diagram(), "图 2-1  同行研析五层系统架构与六类选做安全保障全景图", width=6.5)
    add_p(doc, "为彻底解决“恢复历史行情备份时会不会把管理员账号和操作审计日志一起回滚覆盖”的工程隐患，"
          "系统采用 SQLite WAL 双库物理隔离设计：行情分析表全部位于 data/market.db（10 张表），"
          "账号、会话与审计日志独立存放于 data/.private/<db>/accounts.db（3 张表 + failures 限流表）。", first_line_indent=20)

    add_styled_table(
        doc,
        ["数据库 / 表名", "用途", "主键 / 索引", "关键字段说明"],
        [
            ["market.db · jobs", "采集与建模任务调度记录", "id (PK), jobs_mode_end", "mode, started, finished, status, message, requested_end, run"],
            ["market.db · events", "逐标的进度与清洗审计日志", "(job, at)", "job, at, message（含 [清洗统计]/[缺失处理]/[异常标记]）"],
            ["market.db · runs", "不可变快照元数据与指纹", "id (PK), fingerprint (UNIQUE)", "created, mode, fingerprint, quality, config, summary"],
            ["market.db · instruments", "快照内标的与行业映射", "(run, code)", "name, sector, kind, track, peer"],
            ["market.db · raw_quotes", "原始日频行情（保留异常）", "INDEX(run, code, day)", "price, volume, adj, source, fetched"],
            ["market.db · clean_quotes", "清洗后行情与滚动指标", "(run, code, day), clean_day", "price, volume, adj, source, fetched, flag, ret, vol7, vol30"],
            ["market.db · metrics", "行业/类型/标的/年份聚合", "(run, code, year)", "sector, kind, n, gain, vol, draw"],
            ["market.db · model_runs", "模型配置、评估误差与启停", "(run, model)", "settings, scores, enabled"],
            ["market.db · forecasts", "测试期逐日预测与实际值", "(run, model, code, day)", "actual, prediction, target_end"],
            ["market.db · settings", "加密的用户偏好与行业池", "key (PK)", "key, value（Fernet AES-128-CBC + HMAC 密文）"],
            ["accounts.db · users", "独立本地账号与角色", "id (PK), username (UNIQUE)", "username, password_hash (Argon2id), role, active"],
            ["accounts.db · sessions", "服务端会话令牌摘要", "digest (PK)", "digest (SHA-256), uid, expires (TTL 8h)"],
            ["accounts.db · audit_logs", "独立安全与管理操作审计", "id (PK)", "at, actor, role, action, target, outcome, detail"],
        ],
        caption="表 2-1  双库物理隔离完整表结构（10 张行情分析表 + 3 张独立安全审计表）",
        col_widths=[1.45, 1.45, 1.5, 2.2],
    )

    add_h2(doc, "2.4 全部必做与六类选做功能实现说明")
    add_p(doc, "系统严格按照任务书表 1 完成全部 5 项必做功能与 6 类选做功能，且每一项选做均具备完整后端接口、"
          "数据落盘与自动化测试，绝非仅做静态界面：", first_line_indent=20)
    add_styled_table(
        doc,
        ["类别", "模块", "核心实现机制与后端接口", "验证结果"],
        [
            ["必做", "数据接入", "腾讯日线 + AKShare 回退、每日 18:00 调度 + 手动直抓当天、--demo 演示", "test_schedule / source"],
            ["必做", "数据库存储", "SQLite WAL 分表，raw_quotes 与分析结果分离，保留来源/时间/指纹", "test_pipeline"],
            ["必做", "数据导出", "CSV（UTF-8 BOM 保留前导零）与 7 工作表 Excel，支持跨页全量筛选", "test_api"],
            ["必做", "前端可视化", "6 视图响应式 Plotly 大屏，支持多维筛选、图例显隐与单条详情弹窗", "22 张最新实测图"],
            ["必做", "报告导出", "Matplotlib 中文图 + python-docx 生成含 3 张汇总表的 Word 分析报告", "test_api"],
            ["选做", "用户与权限", "首次初始化管理员、登录/登出/改密、Argon2id、admin/user 401/403 控制", "test_api 全过"],
            ["选做", "备份与恢复", "采集后自动 + 每日 20:00 定时 + 手动备份；完整性/DDL校验 + 失败回滚", "test_backup 全过"],
            ["选做", "存储与传输加密", "Fernet 键绑定密文存储 + EC SECP256R1 自签名 TLS 全站强制 HTTPS", "HTTP 400 + 密文断言"],
            ["选做", "模型管理", "当前快照动态注册极端随机树/随机森林/梯度提升（8–160棵树）、启停与对比图", "test_api + 图 6-2"],
            ["选做", "业务功能", "跨行业自选总表、波动阈值预警、月度再平衡组合回测、可检索双库字典", "test_api + 图 5-2"],
            ["选做", "其它功能", "独立审计日志（动作筛选）、同源快照差异对比、安全与加密状态总览", "test_api + 图 2-5/2-6"],
        ],
        caption="表 2-2  任务书表 1 系统必做与全部选做功能落地核验总表",
        col_widths=[0.6, 1.05, 3.65, 1.3],
    )

    add_img(doc, IMG / "01_auth_setup.png", "图 2-2  首次启动 HTTPS 初始化管理员页面（隐藏未登录导航与内容占位）", width=5.9)
    add_img(doc, IMG / "02_auth_login.png", "图 2-3  HTTPS 登录页面（TLS 传输、Argon2id 口令哈希与 Fernet 加密标识）", width=5.9)
    add_img(doc, IMG / "19_change_password.png", "图 2-4  修改登录密码弹窗（校验原密码，修改后自动注销其他设备会话）", width=5.9)
    add_img(doc, IMG / "14_jobs_quality.png", "图 2-5  数据中心：采集任务、4 张质量卡片与展开的逐标的质量明细表", width=6.25)
    add_img(doc, IMG / "16_jobs_compare_security.png", "图 2-6  历史快照、真实 #2→#3 差异对比（新增171/修订3/一致25,158）、安全状态与备份恢复", width=6.25)
    add_img(doc, IMG / "17_jobs_users_audit.png", "图 2-7  管理端用户与权限管理（保护当前账号）与独立操作审计日志（支持动作筛选）", width=6.25)
    add_img(doc, IMG / "18_jobs_dictionary.png", "图 2-8  双库可检索数据字典（关键字“Fernet”实时筛选演示）", width=6.25)
    add_img(doc, IMG / "20_mobile_user_rbac.png", "图 2-9  普通用户视角 390px 移动端适配与只读权限控制（隐藏管理面板）", width=2.85)

    add_h2(doc, "2.5 动态扩展能力（方案 A + B）")
    add_p(doc, "在五个内置核心行业之外，系统进一步实现了两项动态扩展，兼顾课程实证的可复现性与实际使用灵活性：", first_line_indent=20)
    add_bullet(doc, "动态研究行业池管理（GET/POST/DELETE /api/groups）：",
               "管理员可在数据中心新增自定义行业组（1 只 ETF + 3 只代表股），后端严格校验 6 位数字代码及组内/跨组唯一性，"
               "以 Fernet 密文存入 settings.custom_groups（不破坏原有 10 表 DDL 兼容性），并记入审计日志；"
               "下次采集后顶部导航栏、跨行业比较、回测、预测与导出全链路自动包含新行业，内置 5 个行业受保护不可删除。")
    add_bullet(doc, "任意 A 股 / ETF 代码快查（GET /api/lookup）：",
               "顶部导航新增“代码快查”标签，所有登录用户可输入任意 6 位主代码与可选对比代码。"
               "查询库内标的时自动以快照最新日期为锚点毫秒级直出（离线演示完全可用）；查询库外代码时实时调用腾讯/AKShare "
               "抓取并带 5 分钟内存 TTL 缓存防限流，不影响既有分析快照与导出报告。")
    add_img(doc, IMG / "21_quick_lookup.png", "图 2-10  任意 A 股 / ETF 代码快查（600519 贵州茅台 vs 000300 沪深300）", width=6.25)
    add_img(doc, IMG / "22_industry_pool.png", "图 2-11  动态研究行业池管理（5 个内置行业与自定义新增表单）", width=6.25)

    # =========================================================================
    # Chapter 3: 数据清洗与准备（核心重点！）
    # =========================================================================
    add_h1(doc, "3  数据清洗与准备", page_break=True)
    add_h2(doc, "3.1 六步清洗流水线与关键代码")
    add_p(doc, "数据质量决定金融分析结论的可信度。app/analysis.py 中的 prepare() 函数按严格顺序执行六步检测与清洗，"
          "并在每次采集或模拟回放后通过 pipeline.cleaning_logs() 将统计明细同步输出至控制台终端与“最近采集日志”表：", first_line_indent=20)
    add_code_block(
        doc,
        """q.day = pd.to_datetime(q.day, errors="coerce").dt.strftime("%Y-%m-%d")
q[ids] = q[ids].apply(pd.to_numeric, errors="coerce")
q = q.drop_duplicates(["code", "day", "price", "volume", "adj"])
stats["duplicates"] = len(raw) - len(q)
conflict = q.duplicated(["code", "day"], keep=False)     # 同日同码不同价：双边隔离
stats["conflict"] = int(conflict.sum())
q = q[~conflict]
valid = (q.day.notna() & (q.price > 0) & (q.adj > 0)
         & (q.volume >= 0) & np.isfinite(q[ids]).all(axis=1))
stats["invalid"] = int((~valid).sum())""",
        caption="代码 3-1  核心清洗与冲突隔离逻辑（节选自 app/analysis.py）",
    )

    add_h2(doc, "3.2 真实快照 #2 与 #3 清洗前后对比")
    add_styled_table(
        doc,
        ["检查项目", "快照 #2（报告锁定）", "快照 #3（系统最新）", "处理规则与差异解释"],
        [
            ["理论矩阵位置", "25,179（1,199×21）", "25,347（1,207×21）", "交易日历 × 全部研究标的"],
            ["原始读入总数", "25,164 条", "25,332 条", "源端缺中微 9 天、中芯 6 天"],
            ["精确重复行", "0 条（删 0）", "0 条（删 0）", "全键去重仅保留一条"],
            ["主键冲突行", "0 条（隔离 0）", "0 条（隔离 0）", "同日同码不同价双边隔离"],
            ["未知标的代码", "0 条（删 0）", "0 条（删 0）", "与研究名单 100% 匹配"],
            ["无效数值行", "**3 条（删 3）**", "0 条（删 0）", "#2 招行/恒瑞/隆基末日复权价无效；#3 上游已补齐"],
            ["清洗后保留", "**25,161 条**", "**25,332 条**", "写入 clean_quotes 表"],
            ["透视矩阵缺口", "**18 个位置**", "**15 个位置**", "不填零、不插值、留空延续滚动窗口"],
            ["大幅波动（>10%）", "51 条（保留标注）", "51 条（保留标注）", "中微 20、中芯 16、宁德 7 等"],
        ],
        caption="表 3-1  两期真实快照清洗前后全量核对表",
        col_widths=[1.35, 1.4, 1.4, 2.45],
    )
    add_img(doc, make_missing_bar(), "图 3-1  快照 #2 透视矩阵 18 个缺失位置分标的分布", width=6.1)
    add_img(doc, IMG / "15_jobs_cleaning_logs.png",
            "图 3-2  界面“最近采集日志”实测截图（完整显示快照 #2 与 #3 的 [清洗统计]/[缺失处理]/[异常标记]）", width=6.25)

    add_h2(doc, "3.3 脏数据注入与随机打乱验证实验")
    add_p(doc, "由于公开行情接口数据本身较为干净（#2 仅 3 条无效，#3 为 0 条），为正面证明清洗流水线并非“空跑”，"
          "本项目编写了独立只读验证脚本 scripts/verify_cleaning.py：基于真实快照 #3（25,332 条）人工构造并注入 6 类脏数据、"
          "将全表行序彻底随机打乱（sample(frac=1, random_state=42)），再交由真实的 prepare() 与 cleaning_logs() 执行断言检验：", first_line_indent=20)
    add_styled_table(
        doc,
        ["脏数据类型", "人工注入构造明细", "prepare() 检出与处理", "匹配"],
        [
            ["精确重复行", "复制 5 条完全相同记录", "去重删除 5 条", "100%"],
            ["主键冲突行", "600036/512800 各造 1 条异价副本（2 对=4 行）", "双边隔离 4 条（新增 2 缺口）", "100%"],
            ["无效数值行", "3 个不同日期注入负价、NaN 复权价、负成交量", "无效删除 3 条", "100%"],
            ["未知标的代码", "注入 999998、999999 非名单代码", "未知代码剔除 2 条", "100%"],
            ["人工交易日缺口", "删去 600519 两个交易日", "缺失由 15 → 19 个（不填零）", "100%"],
            ["极端单日波动", "601398 单日注入 +15%（含次日 −13.04% 共 2 次）", "异常标记由 51 → 53 条（保留）", "100%"],
        ],
        caption="表 3-2  脏数据注入 + 随机打乱行序验证结果（25,342 输入 → 25,328 保留）",
        col_widths=[1.25, 2.55, 2.15, 0.65],
    )
    add_callout(
        doc,
        "实验意外收获（验证顺序细节）",
        "首次运行注入脚本时，若 3 条无效行误共用了同一个 (code, day) 主键，prepare() 会优先触发键冲突双边隔离"
        "（计为 conflict 而不计为 invalid）。这一细节反向印证了我们的脚本确实在检验真实代码逻辑；"
        "把 3 条无效行分散到不同日期后，全部 6 类断言 100% 精确匹配。",
        border_hex="D97218",
        fill_hex="FFF8F0",
    )

    add_h2(doc, "3.4 缺口不填零、异常保留与标准化原则")
    add_p(doc, "若某股票周一收盘 100 元、周二缺价、周三 104 元，若机械将周二补为 100 元，则会凭空制造一次“0% 虚假收益”"
          "并将两天累计涨幅 4% 全部压到周三，直接扭曲年化波动率。因此系统坚持在 pct_change(fill_method=None) 中留空缺口，"
          "且只要比较路径含缺失交易日，即不报告最大回撤。对于单日绝对涨跌幅 > 10% 的 51 条记录（多见于涨跌幅限制 20% 的科创板与创业板），"
          "它们恰恰包含真实风险信息，因此保留并标注。在标准化层面，岭回归仅在训练集上拟合 StandardScaler，防止分布泄漏；"
          "前端净值曲线统一以首个共同收盘日归一化为 100。", first_line_indent=20)

    # =========================================================================
    # Chapter 4: 数据规整与聚合
    # =========================================================================
    add_h1(doc, "4  数据规整与聚合", page_break=True)
    add_h2(doc, "4.1 多表连接与长宽表透视转换")
    add_p(doc, "有效日线先按 code 与研究名单执行左连接并强制校验 validate='many_to_one'，确保主表无重复不会放大样本行；"
          "随后使用 pivot(index='day', columns='code', values='adj') 将长表转换为“交易日 × 标的代码”宽表矩阵，"
          "高效计算跨日收益率与 7/30 日滚动波动率后，通过行列索引映射回填至 clean_quotes 长表，兼具计算效率与关系查询便利性。", first_line_indent=20)
    add_code_block(
        doc,
        """q = q[valid].merge(target_meta, how="left", on="code", validate="many_to_one")
stats["unknown"] = int(q.name.isna().sum())
q = q[q.name.notna()].sort_values(keys)
prices = q.pivot(index="day", columns="code", values="adj")   # 长表 → 宽表透视
returns = prices.pct_change(fill_method=None)                  # 缺口留空不填零""",
        caption="代码 4-1  多对一连接与长宽表透视（节选自 app/analysis.py）",
    )

    add_h2(doc, "4.2 多级分组聚合与五行业同窗对照")
    add_p(doc, "aggregate() 按 [sector, kind, code] 与自然年（含全期“全部”）执行多级 groupby 聚合，统计样本数 n、"
          "区间收益 gain、年化波动 vol 与最大回撤 draw。进一步由 cross_section() 将全部 5 个行业 20 只标的对齐到"
          "完全一致的有效交易日区间（请求 2025-12-15 至 2026-12-15，共同首尾日为 2025-12-15 至 2026-12-14，"
          "共用 231 组共同有效日收益）：", first_line_indent=20)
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
        caption="表 4-1  近一年共同区间五行业风险收益对照（2025-12-15 至 2026-12-14，231 组日收益）",
        col_widths=[0.95, 1.15, 1.15, 1.15, 1.15, 1.05],
        align_right=(1, 2, 3, 4, 5),
    )

    add_h2(doc, "4.3 支撑的业务结论")
    add_bullet(doc, "个股并非普遍跑赢 ETF：",
               "近一年仅半导体（+2.38 pct）和银行（+0.70 pct）的个股收益中位数跑赢对应 ETF；医药、新能源、白酒三组均跑输，"
               "白酒组落后达 8.04 个百分点（部分源于酒 ETF 覆盖范围广于三只头部白酒）。")
    add_bullet(doc, "行业间风险结构分化显著：",
               "半导体波动率断层居首（个股中位数 57.85%、ETF 54.21%）；银行波动最小（12.81%），"
               "且是唯一出现“个股中位波动低于行业 ETF（15.60%）”的板块。")
    add_img(doc, IMG / "05_scatter_annual.png", "图 4-1  银行行业风险收益散点分布与历年年度收益柱状图", width=6.25)
    add_img(doc, IMG / "06_context_season.png", "图 4-2  五行业同窗比较表与行业 ETF 月度季节性热力图", width=6.25)

    # =========================================================================
    # Chapter 5: 时间序列分析
    # =========================================================================
    add_h1(doc, "5  时间序列分析", page_break=True)
    add_h2(doc, "5.1 重采样、滚动波动、均线与同比环比")
    add_p(doc, "系统实现了日、周（W-FRI）、月（ME）多频率重采样（保留周期内最后一个实际交易日观测值）、"
          "基于连续历史后复权价计算的 7/30 日滚动年化波动率与 ETF MA7/MA30 均线，以及月环比（MoM）与年同比（YoY）。"
          "以银行组近一年单行业窗口（242 个共同交易日）为例：", first_line_indent=20)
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
        col_widths=[1.45, 0.9, 0.85, 0.85, 0.85, 0.85, 0.85],
        align_right=(1, 2, 3, 4, 5, 6),
    )
    add_p(doc, "在保留入窗前历史观测的情况下，银行 ETF 的 30 日滚动年化波动率从 2026-05-26 的 8.96% 攀升至 "
          "2026-07-22 的 22.07%，清晰刻画了年内波动脉冲；同一行业内建设银行（+22.28%）与招商银行（+5.51%）差异显著，"
          "印证了只挑单只股票会得出相反结论。", first_line_indent=20)
    add_img(doc, IMG / "03_overview_bank.png", "图 5-1  银行行业对比主屏（累计收益、ETF MA7/MA30 均线、排名条与对照表）", width=6.25)
    add_img(doc, IMG / "04_overview_vol.png", "图 5-2  银行行业 30 日滚动波动率趋势视图", width=6.25)

    add_h2(doc, "5.2 趋势与月度季节性差异")
    add_p(doc, "对 2022—2026 年全快照五只行业 ETF 按月末收盘价计算月度收益（剔除首尾不完整月份），按 1—12 日历月取均值。"
          "结果显示半导体 ETF 在 6 月平均收益达 +9.66%、7 月平均为 −7.23%；银行 ETF 在 7 月（+3.50%）和 11 月（+3.23%）"
          "相对稳健。但必须客观指出：每个日历月仅包含 4 至 5 个年份样本，当前热力图仅反映历史样本差异，不足以断言存在稳定季节规律。", first_line_indent=20)

    add_h2(doc, "5.3 三股等权月度再平衡组合回测与波动预警")
    add_p(doc, "系统按“期初三只个股各 1/3 建仓、每月最后一个共同交易日收盘恢复等权、未计税费与滑点”口径实现组合回测，"
          "近一年同窗（2025-12-15 至 2026-12-14）五行业实测结果如下：", first_line_indent=20)
    add_styled_table(
        doc,
        ["行业", "共同日", "等权组合收益", "ETF 收益", "超额(pct)", "组合波动", "组合回撤", "组合收益波动比", "ETF 收益波动比"],
        [
            ["半导体", "233", "+23.20%", "+12.86%", "**+10.33**", "54.84%", "47.96%", "0.44", "0.25"],
            ["医药", "242", "+10.76%", "+1.30%", "**+9.46**", "24.99%", "21.23%", "0.45", "0.06"],
            ["银行", "242", "+12.74%", "+9.94%", "**+2.80**", "11.47%", "**6.55%**", "**1.16**", "0.68"],
            ["新能源", "242", "−32.39%", "−33.45%", "+1.06", "23.66%", "40.18%", "−1.42", "−1.13"],
            ["白酒", "242", "−9.31%", "−7.74%", "−1.57", "17.99%", "25.66%", "−0.54", "−0.56"],
        ],
        caption="表 5-2  近一年五行业月度再平衡等权组合回测对比（2025-12-15 至 2026-12-14，快照 #2 精确复核）",
        col_widths=[0.7, 0.55, 0.85, 0.72, 0.72, 0.72, 0.72, 0.82, 0.8],
        align_right=(1, 2, 3, 4, 5, 6, 7, 8),
    )
    add_p(doc, "核心洞察：等权组合与中位数是两种不同统计口径——医药组个股收益中位数低于 ETF（−4.75 pct），"
          "但等权组合却高出 +9.46 pct；银行组通过三股分散与月度再平衡将最大回撤从 ETF 的 11.25% 压低至 6.55%，"
          "收益波动比由 0.68 提升至 1.16。在新能源近三个月窗口（2026-09-15 至 2026-12-14）中，等权组合收益 −14.73% "
          "跑赢 ETF 的 −19.97%，且 24% 波动阈值成功捕获 13 次由下向上的首次上穿预警事件（连续超限不重复提示）。", first_line_indent=20)
    add_img(doc, IMG / "12_portfolio_backtest.png", "图 5-3  新能源近三月等权组合回测与风险收益对照表", width=6.25)
    add_img(doc, IMG / "13_portfolio_watch_alert.png", "图 5-4  跨行业自选关注总表与 24% 波动阈值上穿预警明细", width=6.25)

    # =========================================================================
    # Chapter 6: 机器学习建模
    # =========================================================================
    add_h1(doc, "6  机器学习建模", page_break=True)
    add_h2(doc, "6.1 回归任务定义与特征工程")
    add_callout(
        doc,
        "任务类型说明（为何不使用精确率 / 召回率）",
        "本项目预测的不是“明日涨跌”二分类标签，而是连续数值——在每个交易日 t 收盘后预测未来 5 个交易日（t+1 至 t+5）"
        "日收益的年化标准差（单位：波动率百分点）。因此属于回归任务，正确评估指标为 MAE（平均绝对误差）、"
        "RMSE（均方根误差）与各标的宏平均 MAE，而不使用分类任务的精确率（Precision）与召回率（Recall）。",
        border_hex=BLUE,
        fill_hex="EFF5FF",
    )
    add_styled_table(
        doc,
        ["特征名称", "中文标签", "计算口径（仅用 t 日及之前可得信息）", "刻画的风险维度"],
        [
            ["vol5 / vol10 / vol20", "5/10/20 日波动率", "过去 k 日日收益样本标准差 × √252 × 100", "短中期历史波动聚集水平"],
            ["lag", "当日收益率", "adj[t] / adj[t−1] − 1", "最新单日价格冲击"],
            ["momentum", "10 日动量", "adj[t] / adj[t−10] − 1", "近期累计趋势强弱"],
            ["relative_volume", "相对成交量", "volume[t] / mean(volume[t−9:t])", "当日交易拥挤与活跃度"],
        ],
        caption="表 6-1  波动率回归模型 6 维输入特征定义（app/learning.py）",
        col_widths=[1.45, 1.15, 2.35, 1.65],
    )

    add_h2(doc, "6.2 防泄漏时间切分（Purged Split）")
    add_p(doc, "金融时间序列严禁使用随机打乱 train_test_split。系统合并 5 行业 20 只标的（剔除沪深 300 指数）构建池化样本，"
          "按交易日期顺序以 70% / 15% / 15% 切分，确保同一天所有标的落入同一区间，并强制清除未来 5 日标签跨越切分边界的样本：", first_line_indent=20)
    add_code_block(
        doc,
        """v, t = days[int(len(days) * 0.70)], days[int(len(days) * 0.85)]
train = frame[(frame.target_end < v) & frame.actual.notna()]
validation = frame[(frame.day >= v) & (frame.target_end < t) & frame.actual.notna()]
test = frame[frame.day >= t]""",
        caption="代码 6-1  清除跨界标签的防泄漏时序切分（app/learning.py）",
    )
    add_styled_table(
        doc,
        ["阶段", "发起日范围", "有效评估行数", "边界标签处理"],
        [
            ["训练集", "2022-02-08 至 2025-06-17", "16,280", "最晚 target_end ≤ 2025-06-24（严格早于验证期）"],
            ["验证集", "2025-06-25 至 2026-03-16", "3,435", "最晚 target_end ≤ 2026-03-23（严格早于测试期）"],
            ["测试集", "2026-03-24 至 2026-12-15", "3,497", "共保存 3,597 行预测，末 100 行未到期留空不填零"],
        ],
        caption="表 6-2  池化样本时序切分边界（快照 #2）",
        col_widths=[0.9, 1.9, 1.05, 2.75],
    )

    add_h2(doc, "6.3 模型对比、动态版本注册与特征重要性解释")
    add_p(doc, "系统默认训练并对比 1 个历史基线与 3 个 scikit-learn 回归模型（random_state=42，树数量 48），"
          "并支持管理员在当前快照直接新增注册第 4 种扩展模型（极端随机树 ExtraTreesRegressor）及任意树数量（8–160）版本：", first_line_indent=20)
    add_styled_table(
        doc,
        ["方法 / 版本", "核心配置", "验证 MAE", "测试 MAE", "测试 RMSE", "宏平均 MAE"],
        [
            ["历史基线", "沿用过去 5 日波动率 vol5", "11.85", "14.18", "22.17", "14.18"],
            ["岭回归", "StandardScaler + Ridge(alpha=5)", "10.03", "11.45", "**17.66**", "11.44"],
            ["**随机森林（验证优选）**", "48 棵树, depth=8, min_leaf=25", "**9.54**", "**11.17**", "17.69", "**11.17**"],
            ["梯度提升", "48 棵树, depth=3, lr=0.06", "9.70", "11.27", "17.91", "11.27"],
            ["极端随机树 v1（扩展）", "动态注册演示, 48 棵树, depth=8", "9.66", "11.27", "17.86", "11.27"],
        ],
        caption="表 6-3  默认四方法与动态注册扩展模型评估误差（单位：波动率百分点，样本 n=3,497）",
        col_widths=[1.45, 2.0, 0.78, 0.78, 0.8, 0.79],
        align_right=(2, 3, 4, 5),
    )
    p_rf = add_p(doc, "逐标的核对显示，", first_line_indent=20)
    r_rfb = p_rf.add_run("全部 20 只标的（20/20）")
    set_run_font(r_rfb, size=10, bold=True, color=NAVY_RGB)
    r_rf2 = p_rf.add_run(
        "的随机森林测试 MAE 均低于历史基线："
        "改善幅度最大的是高波动科创板标的（中微公司 37.52 → 27.06，降 10.46；中芯国际 29.97 → 22.62，降 7.35；"
        "北方华创 27.34 → 21.49，降 5.85），最低波动标的改善相对温和（酒ETF 5.18 → 5.02，工商银行 4.77 → 4.53）。"
        "特征重要性方面，20 日波动率在随机森林（76.01%）、梯度提升（73.13%）、岭回归（49.56%）及极端随机树 v1（45.9%）中均占主导，"
        "印证中期波动水平是预测短期风险最稳健的基准信号；与此同时，岭回归测试 RMSE（17.66）略优于随机森林（17.69），"
        "提醒实际应用中应同时监测平均误差与极端尖峰误差。"
    )
    set_run_font(r_rf2, size=10, color=TEXT_RGB)
    add_img(doc, make_model_mae_chart(), "图 6-1  默认四种方法验证集与独立测试集 MAE 对比柱状图", width=6.1)
    add_img(doc, IMG / "09_models_forecast.png", "图 6-2  新能源宁德时代未来 5 日波动率预测曲线与历史基线对比", width=6.25)
    add_img(doc, IMG / "10_models_mgmt.png", "图 6-3  模型评估与版本管理（含动态注册极端随机树 v1 版本、树数量与注册时间）", width=6.25)
    add_img(doc, IMG / "11_models_compare_imp.png", "图 6-4  模型误差对比柱状图与特征重要性条形图（全部标签完整无裁切）", width=6.25)

    # =========================================================================
    # Chapter 7: 可视化与报告导出
    # =========================================================================
    add_h1(doc, "7  可视化与报告导出", page_break=True)
    add_h2(doc, "7.1 六视图交互大屏与单条记录详情溯源")
    add_p(doc, "前端采用本地托管的 Plotly.js 构建响应式中文大屏，包含“行业对比、行情明细、波动预测、组合回测、代码快查、数据中心”"
          "六个视图，支持快捷周期（近 3 月 / 半年 / 1 年 / 3 年 / 全部）、自定义起止日期、图例显隐切换与历史快照切换。"
          "在“行情明细”中可按全部标的、所有个股、行业 ETF 或单只代码筛选，点击“详情 →”弹窗即可逐日核对未复权价、后复权价、"
          "成交量、日收益率、7/30 日滚动波动、质量标记、快照编号、原始接口来源与精确采集时间。", first_line_indent=20)
    add_img(doc, IMG / "07_records_filter.png", "图 7-1  行情明细按代码筛选与分页展示（600036 招商银行）", width=6.25)
    add_img(doc, IMG / "08_record_detail.png", "图 7-2  单条行情记录详情弹窗（原价、后复权价、来源、采集时间与标记）", width=5.6)

    add_h2(doc, "7.2 三格式一致性导出体系")
    add_p(doc, "导出接口严格绑定当前页面浏览的快照 run 与筛选条件，且 CSV / Excel 导出全部匹配页（不受界面每页 20 条分页限制）：", first_line_indent=20)
    add_styled_table(
        doc,
        ["导出格式", "生成技术", "包含内容与设计要点", "关键核验项"],
        [
            ["CSV (.csv)", "csv + utf-8-sig", "全匹配逐日明细，UTF-8 BOM 防 Excel 中文乱码", "保留 000858 等前导零与筛选行数一致"],
            ["Excel (.xlsx)", "openpyxl", "7 工作表：行情明细、行业比较、波动率预测、全样本评估、跨行业同窗、季节性、筛选与来源", "核对“筛选与来源”快照号与行数"],
            ["Word (.docx)", "Matplotlib + python-docx", "中文累计净值图与历史回撤图 + 行业比较、模型评估、组合回测 3 张汇总表 + 结论与局限", "检查图片中文无方块、口径一致"],
        ],
        caption="表 7-1  三种导出格式内容设计与核验方式（app/exports.py）",
        col_widths=[1.05, 1.25, 2.75, 1.55],
    )

    # =========================================================================
    # Chapter 8: 结论与展望
    # =========================================================================
    add_h1(doc, "8  结论与展望", page_break=True)
    add_h2(doc, "8.1 核心业务结论")
    add_bullet(doc, "结论一（个股中位数 vs 等权组合 vs ETF）：",
               "五行业近一年共同区间中，半导体（+2.38 pct）和银行（+0.70 pct）的个股收益中位数跑赢 ETF，"
               "其余三组落后；改为按月恢复等权的三股组合后，半导体（+10.33 pct）、医药（+9.46 pct）、"
               "银行（+2.80 pct）、新能源（+1.06 pct）四组领先 ETF，但新能源组合绝对收益仍为 −32.39%，"
               "说明“相对跑赢”与“绝对盈利”是两回事。")
    add_bullet(doc, "结论二（波动率回归预测）：",
               "严格防泄漏时序切分下，全部 3 个默认 scikit-learn 模型均显著优于历史基线（MAE 14.18），"
               "其中随机森林测试 MAE 降至 11.17 个百分点（降 21.2%，20/20 只标的全面改善）；"
               "20 日历史波动率是跨模型最稳健的核心特征。")

    add_h2(doc, "8.2 项目三大核心亮点与特色")
    add_styled_table(
        doc,
        ["核心亮点", "具体做法与可验证证据"],
        [
            ["**一、方法真严谨**", "缺口坚持不填零不插值、含缺口不报最大回撤；机器学习 purged split 防泄漏 + 训练集标准化；控制台与界面输出 [清洗统计]/[缺失处理]/[异常标记]，并用脏数据注入打乱脚本 100% 断言验证。"],
            ["**二、快照真可复现**", "不可变快照 run + SHA-256 指纹绑定图表/表格/导出全程一致；/api/compare 支持逐行追踪 #2→#3 的 171 行新增与 3 行复权修订；默认 5 行业支持动态扩展与任意代码快查而不污染历史结论。"],
            ["**三、工程真安全**", "market.db 与 accounts.db 双库物理隔离（恢复行情不丢账号不抹审计）；Fernet 字段密文 + Argon2id 口令 + SHA-256 会话 + EC TLS 全站强制 HTTPS + RBAC 401/403 + 29 项自动化测试全过。"],
        ],
        caption="表 8-1  项目三大亮点总结",
        col_widths=[1.45, 5.15],
    )

    add_h2(doc, "8.3 客观局限与下一步改进方向")
    add_styled_table(
        doc,
        ["现有局限", "可能造成的影响", "下一步可检验改进方向"],
        [
            ["固定三只现存代表股", "存在幸存者与选股偏差，且部分 ETF 覆盖面更广", "接入历史逐期成分股名单并对比不同抽样方案"],
            ["回测未扣除交易成本", "月度再平衡的毛收益可能略高于实盘净收益", "加入印花税、佣金与滑点参数，增加买入持有对照组"],
            ["5 日标签相邻重叠", "相邻发起日共享 4 个交易日收益，测试行非完全独立", "采用滚动重训（Walk-forward）并单独评估互不重叠窗口"],
            ["极端尖峰偶有低估", "总体 MAE 下降仍可能掩盖突发暴涨暴跌日的偏差", "引入分位数回归输出波动率预测区间与高波动子集误差"],
        ],
        caption="表 8-2  研究局限与后续迭代路线",
        col_widths=[1.55, 2.35, 2.7],
    )

    # =========================================================================
    # Appendix A: 组内分工
    # =========================================================================
    add_h1(doc, "附录 A  组内分工", page_break=True)
    add_p(doc, "小组由 4 名成员组成，职责覆盖系统架构与安全工程、核心数据分析与建模、交互大屏与动态扩展、测试验收与报告交付。"
          "每位成员工作量均占 25%，合计 100%。", first_line_indent=20)
    add_styled_table(
        doc,
        ["成员与学号", "职责角色", "具体工作与交付成果", "占比"],
        [
            ["郑小君\n0242233", "队长\n系统架构、数据与安全工程",
             "牵头选题与总体规划，实现双通道采集调度、18:00 自动 + 手动直抓当天、双库隔离（market.db/accounts.db）、"
             "SHA-256 快照指纹、Fernet/Argon2id/HTTPS 加密体系、RBAC 权限、定时备份恢复回滚、操作审计与快照差异对比，组织联调。", "25%"],
            ["何芝宇\n0242264", "核心数据分析与建模",
             "实现六步清洗与缺口不填零口径、多对一连接与日期透视、231 共同日聚合与同环比/季节性分析、"
             "三股等权月度再平衡回测、3 默认回归模型 + 历史基线 + 动态注册极端随机树与特征重要性评估。", "25%"],
            ["刘怡璐\n0242262", "前端大屏、动态功能与导出",
             "开发六视图响应式 Plotly 大屏（行业对比、明细详情、波动预测、组合回测、代码快查、数据中心），"
             "完成自定义行业池管理、跨行业自选总表、波动预警、可检索双库字典及 CSV/Excel/Word 三格式导出。", "25%"],
            ["魏若欣\n0242254", "测试验收、脏数据验证与报告",
             "编写 29 项 pytest 自动化测试与脏数据注入打乱脚本（verify_cleaning.py），开展桌面与 390px 移动端 Playwright 验收，"
             "采集并核对 22 张最新实测截图，汇总详尽实验报告与 12 页答辩 PPT。", "25%"],
        ],
        caption="表 A-1  小组成员职责与工作量分配表（合计 100%）",
        col_widths=[1.05, 1.35, 3.55, 0.65],
    )
    add_p(doc, "答辩核查要点：每位成员均能独立讲清所负责模块的实现路径与关键判断（例如为何缺口不填零、"
          "为何回归不用精确率/召回率、为何采用防泄漏时序切分、为何双库隔离避免恢复备份丢失审计日志）。",
          size=9.3, color=MUTED_RGB)

    # =========================================================================
    # Appendix B: 运行说明与复核表
    # =========================================================================
    add_h1(doc, "附录 B  运行说明与关键结果复核", page_break=True)
    add_h2(doc, "B.1 运行环境与核心依赖")
    add_p(doc, "操作系统：Windows 10/11（亦支持 macOS/Linux），推荐 Python 3.11（已在 3.11.16 验证）。"
          "核心依赖见 requirements.txt：cryptography>=44、argon2-cffi>=23、akshare==1.20.78、fastapi、uvicorn、"
          "pandas、numpy、scikit-learn、matplotlib、plotly、python-docx、openpyxl、tzdata、httpx、pytest。", first_line_indent=20)

    add_h2(doc, "B.2 启动步骤与环境变量")
    add_code_block(
        doc,
        """# 1. 一键启动（自动建 .venv、装依赖、生成 EC TLS 证书并启动 HTTPS 服务）
.\\start.bat

# 2. 手动启动（PowerShell）
py -3.11 -m venv .venv
.\\.venv\\Scripts\\python.exe -m pip install -r requirements.txt
.\\.venv\\Scripts\\python.exe launch.py

# 3. 离线演示模式（独立库 data/demo.db，HTTPS 端口 8766）
.\\start.bat --demo

# 4. 暂停后台 18:00 自动采集（现场演示推荐，手动点击“更新真实行情”仍直抓当天）
$env:ETF_MODE='manual'
.\\.venv\\Scripts\\python.exe launch.py

# 5. 自动化测试与脏数据注入验证
.\\.venv\\Scripts\\python.exe -m pytest -q
.\\.venv\\Scripts\\python.exe scripts/verify_cleaning.py""",
        caption="代码 B-1  启动、演示、测试与脏数据验证常用命令",
    )
    add_p(doc, "首次访问 https://127.0.0.1:8765 时浏览器会提示本机自签名证书，点击“高级 → 继续前往”即可，"
          "随后按向导创建首个管理员账号。明文 HTTP 请求将被中间件直接拒绝（返回 400）。", size=9.4, first_line_indent=20)

    add_h2(doc, "B.3 关键实证结果复核清单")
    add_styled_table(
        doc,
        ["复核操作", "预期输出 / 数值"],
        [
            ["在数据中心打开真实快照 #2", "原始 25,164 条，清洗 25,161 条，无效剔除 3 条，缺口 18 个"],
            ["在数据中心对比快照 #2 与 #3", "新增 171 行、删除 0 行、复权/成交量修订 3 行、一致 25,158 行"],
            ["选择 2025-12-15 至 2026-12-14", "跨行业中半导体收益差 +2.38 pct，银行 +0.70 pct，白酒 −8.04 pct"],
            ["进入银行组组合回测（同窗）", "等权组合收益 +12.74%、最大回撤 6.55%（ETF 11.25%）"],
            ["查看波动预测全样本评估", "随机森林测试 MAE 11.17，历史基线 14.18（20/20 标的全面降低）"],
            ["运行 scripts/verify_cleaning.py", "输入脏数据 25,342 行 → 保留 25,328 行，6 类断言全部精确匹配"],
            ["运行 pytest -q", "29 项单元测试全部通过（涵盖权限、加密、备份、模型、动态池、快查）"],
        ],
        caption="表 B-1  快照 #2 与系统功能一键复核清单",
        col_widths=[2.65, 3.95],
    )

    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(OUT))
    print(f"Generated {OUT} ({OUT.stat().st_size:,} bytes, abstract={len(ABSTRACT)} chars)")


if __name__ == "__main__":
    build()
