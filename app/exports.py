"""In-memory export. All numerical inputs come from views.view."""

import csv
import threading
from datetime import date
from io import BytesIO, StringIO

import matplotlib
from docx import Document
from docx.oxml.ns import qn
from docx.shared import Inches, Pt
from matplotlib.figure import Figure
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

matplotlib.rcParams["font.sans-serif"] = [
    "Microsoft YaHei",
    "SimHei",
    "Noto Sans CJK SC",
    "DejaVu Sans",
]
matplotlib.rcParams["axes.unicode_minus"] = False

PLOT_LOCK = threading.Lock()
COLORS = ["#1260C3", "#02957C", "#E78022", "#895ACD"]

RECORD_COLS = [
    "code",
    "name",
    "kind",
    "price",
    "adj",
    "volume",
    "ret",
    "vol7",
    "vol30",
    "flag",
    "source",
    "fetched",
]
RECORD_HEADERS = [
    "日期",
    "代码",
    "名称",
    "类型",
    "收盘价",
    "后复权收盘价",
    "成交量（股或份）",
    "日收益率",
    "7日年化波动率",
    "30日年化波动率",
    "标记",
    "来源",
    "采集时间",
]


def file_bytes(doc):
    buffer = BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


def csv_bytes(v):
    buf = StringIO()
    writer = csv.writer(buf, lineterminator="\r\n")
    writer.writerow(RECORD_HEADERS)
    for r in v["records"]:
        writer.writerow([r["day"]] + [r[k] for k in RECORD_COLS])
    return buf.getvalue().encode("utf-8-sig")


def workbook(v):
    book = Workbook()
    try:
        book.remove(book.active)

        def sheet(title, head, rows):
            ws = book.create_sheet(title)
            ws.append(head)
            for row in rows:
                ws.append(row)
            for c in ws[1]:
                c.fill = PatternFill("solid", fgColor="163455")
                c.font = Font(bold=True, color="FFFFFF")
            ws.freeze_panes = "B2"
            ws.auto_filter.ref = ws.dimensions
            for i in range(1, len(head) + 1):
                ws.column_dimensions[get_column_letter(i)].width = 21
            return ws

        daily = sheet(
            "行情明细",
            RECORD_HEADERS,
            [
                [date.fromisoformat(r["day"])] + [r[k] for k in RECORD_COLS]
                for r in v.get("records") or []
            ],
        )
        for row in daily.iter_rows(min_row=2, min_col=8, max_col=10):
            for c in row:
                c.number_format = "0.0000%"
        comp = v.get("comparison") or {}
        days = comp.get("days") or []
        sheet(
            "行业比较",
            [
                "代码",
                "标的",
                "区间收益 %",
                "年化波动 %",
                "最大回撤 %",
                "相对 ETF 百分点",
                "月环比 %",
                "年同比 %",
                "缺口",
            ],
            [
                [
                    r.get(k)
                    for k in [
                        "code",
                        "name",
                        "gain",
                        "vol",
                        "draw",
                        "spread",
                        "mom",
                        "yoy",
                        "missing",
                    ]
                ]
                for r in comp.get("metrics") or []
            ],
        )
        sheet(
            "波动率预测",
            ["日期", "代码", "模型", "预测 %", "实际 %", "目标结束日"],
            [
                [
                    r[k]
                    for k in [
                        "day",
                        "code",
                        "model",
                        "prediction",
                        "actual",
                        "target_end",
                    ]
                ]
                for r in v.get("predictions") or []
            ],
        )
        sheet(
            "全样本评估",
            ["模型", "测试 MAE", "测试 RMSE", "有效样本"],
            [
                [r["model"], *[r["scores"]["test"][k] for k in ("mae", "rmse", "n")]]
                for r in v.get("models") or []
            ],
        )
        x = v.get("cross")
        if x:
            sheet(
                "跨行业同窗",
                [
                    "行业",
                    "个股中位数 %",
                    "ETF %",
                    "差额百分点",
                    "个股波动中位数 %",
                    "ETF波动 %",
                    "共同起点",
                    "共同终点",
                ],
                [
                    [
                        r[k]
                        for k in (
                            "sector",
                            "stock",
                            "etf",
                            "delta",
                            "stock_vol",
                            "etf_vol",
                        )
                    ]
                    + [x["first"], x["last"]]
                    for r in x["rows"]
                ],
            )
        sheet(
            "ETF月度季节性",
            ["行业", "月份", "全快照平均月收益 %", "样本数"],
            [
                [r["sector"], i + 1, val, r["counts"][i]]
                for r in v.get("seasons") or []
                for i, val in enumerate(r["means"])
            ],
        )
        info = v["info"]
        period_text = f"{days[0]} 至 {days[-1]}" if days else "—"
        meta = sheet(
            "筛选与来源",
            ["项目", "内容"],
            [
                ["快照", info["id"]],
                ["类型", info["mode"]],
                ["创建", info["created"]],
                ["行业", v["sector"]],
                ["请求区间", " 至 ".join(v.get("requested") or [])],
                ["比较区间", period_text],
                ["明细筛选", v.get("filter_code") or v.get("filter_kind") or "全部"],
                ["复权", "股票与ETF采用后复权，指数仅供参照"],
                ["原始行数", info["quality"]["input"]],
                ["清洗后", info["quality"]["clean"]],
                ["数据指纹", info["fingerprint"]],
                ["说明", "行业比较及预测使用全组，明细筛选只适用于行情明细"],
            ],
        )
        meta.column_dimensions["B"].width = 80
        return file_bytes(book)
    finally:
        book.close()


def figure(v, kind):
    c = v.get("comparison") or {}
    fig = Figure(figsize=(8, 3.15), layout="constrained")
    ax = fig.subplots()
    metrics = c.get("metrics") or []
    series_map = c.get(kind) or {}
    for m, color in zip(metrics, COLORS):
        ax.plot(
            series_map.get(m["code"], []),
            label=f"{m['name']} ({m['code']})",
            color=color,
            lw=1.5,
        )
    days = c.get("days") or []
    if days:
        ticks = sorted({int(i * (len(days) - 1) / 4) for i in range(5)})
        ax.set_xticks(ticks, [days[i] for i in ticks])
    ax.set_title(
        "累计净值走势（起点 = 100）" if kind == "nav" else "历史回撤走势（%）",
        loc="left",
    )
    if metrics:
        ax.legend(ncol=4, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.14))
    ax.grid(axis="y", alpha=0.25)
    out = BytesIO()
    fig.savefig(out, format="png", dpi=155)
    out.seek(0)
    return out


def fmt(x):
    return "—" if x is None else f"{x:.2f}"


def report(v):
    doc = Document()
    section = doc.sections[0]
    section.top_margin = section.bottom_margin = Inches(0.72)
    for style in ["Normal", "Title", "Heading 1"]:
        s = doc.styles[style]
        s.font.name = "Calibri"
        s.element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
    doc.styles["Normal"].font.size = Pt(10)
    info = v["info"]
    c = v.get("comparison") or {}
    days = c.get("days") or []
    findings = v.get("findings") or []
    meta0 = (v.get("meta") or [{}])[0]
    qs = info["quality"]

    def table(head, rows):
        tb = doc.add_table(rows=0, cols=len(head))
        try:
            tb.style = "Light Shading Accent 1"
        except KeyError:
            try:
                tb.style = "Table Grid"
            except KeyError:
                pass
        for r in [head, *rows]:
            for cell, value in zip(tb.add_row().cells, r):
                cell.text = str(value)

    doc.add_heading(v["sector"] + "个股与行业 ETF 的风险收益", 0)
    mode = "公开行情" if info["mode"] == "market" else "模拟数据，仅供流程演示"
    period_text = f"{days[0]} 至 {days[-1]}" if days else "—"
    doc.add_paragraph(
        f"{mode}　快照 #{info['id']}　{period_text}　共同交易日 {c.get('common', 0)} 天"
    )
    doc.add_paragraph(
        "同一行业中，三只个股能否取得比行业 ETF 更高的区间收益？为此承担了多大回撤？"
    )
    table(
        ["代码", "标的", "收益 %", "波动 %", "回撤 %", "超额百分点"],
        [
            [
                m["code"],
                m["name"],
                *[fmt(m.get(k)) for k in ("gain", "vol", "draw", "spread")],
            ]
            for m in c.get("metrics") or []
        ],
    )
    lead_findings = " ".join(findings[:-1]) if len(findings) > 1 else ""
    if lead_findings:
        doc.add_paragraph(lead_findings)
    with PLOT_LOCK:
        doc.add_picture(figure(v, "nav"), width=Inches(6.35))
    doc.add_paragraph(
        f"比较口径　以首个共同收盘日为 100，使用后复权价格。波动率按 {c.get('pairs', 0)} 个共同有效日收益的样本标准差乘以 √252，回撤以正数表示损失。空值代表数据不足。"
    )
    doc.add_paragraph(
        "全库质量　"
        + f"原始 {qs['input']:,} 条，清洗后 {qs['clean']:,} 条，重复 {qs['duplicates']} 条，无效 {qs['invalid']} 条，冲突 {qs['conflict']} 条。超过 10% 的单日变动保留并标记。"
    )
    doc.add_page_break()
    doc.add_heading("回撤与未来五日波动率", 1)
    with PLOT_LOCK:
        doc.add_picture(figure(v, "draw"), width=Inches(6.35))
    s = info["summary"]
    doc.add_paragraph(
        f"全样本模型评估　{s['test_start']} 至 {s['test_end']}。按日期先后训练、验证、测试，剔除跨界标签。输入为历史波动、收益、动量与相对成交量。目标是未来 5 个交易日日收益的年化标准差。"
    )
    table(
        ["模型", "验证 MAE", "测试 MAE", "测试 RMSE", "测试样本"],
        [
            [
                m["model"],
                fmt(m["scores"]["validation"]["mae"]),
                fmt(m["scores"]["test"]["mae"]),
                fmt(m["scores"]["test"]["rmse"]),
                m["scores"]["test"]["n"],
            ]
            for m in v.get("models") or []
        ],
    )
    model_finding = findings[-1] if findings else "暂无模型评估结论。"
    doc.add_paragraph(
        model_finding + " 误差单位为波动率百分点。评估覆盖五个行业，独立于行情筛选。"
    )
    bs = (v.get("basket") or {}).get("summary")
    if bs:
        doc.add_heading("三股等权组合回测摘要", 1)
        table(
            ["策略", "区间收益 %", "年化波动 %", "最大回撤 %", "收益波动比"],
            [
                [
                    "三股等权（按月再平衡）",
                    fmt(bs["basket_gain"]),
                    fmt(bs["basket_vol"]),
                    fmt(bs["basket_draw"]),
                    fmt(bs["basket_ratio"]),
                ],
                [
                    meta0.get("name", "行业 ETF"),
                    fmt(bs["etf_gain"]),
                    fmt(bs["etf_vol"]),
                    fmt(bs["etf_draw"]),
                    fmt(bs["etf_ratio"]),
                ],
            ],
        )
    doc.add_paragraph(
        "数据来源　"
        + (
            "腾讯证券日线或 AKShare 腾讯接口，详见配套工作簿。"
            if info["mode"] == "market"
            else "固定种子模拟序列。"
        )
        + " 快照时间 "
        + info["created"]
    )
    doc.add_paragraph(
        "局限　固定样本存在选择偏差。ETF 跟踪"
        + meta0.get("track", "对应行业指数")
        + "，行业覆盖可能不同。历史比较不构成投资建议。"
    )
    return file_bytes(doc)
