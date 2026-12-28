"""Build formatted Word course report (docs/course_report.docx) from Snapshot #2."""

from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
IMG = ROOT / "docs" / "images"
OUT = ROOT / "docs" / "course_report.docx"

ABSTRACT = (
    "针对“同行业个股相对行业 ETF 的风险收益差异”与“短期波动率能否被机器学习更准预测”两个问题，"
    "本文构建了基于 Python 的财经分析与预测系统。系统采集 2022—2026 年五行业 15 只股票、"
    "5 只 ETF 及沪深 300 日线，清洗后得 25,161 条记录，串联自动采集、SQLite 分表存储、"
    "连接透视聚合、时间序列（均线、滚动波动、同环比与季节性）、机器学习（岭回归、随机森林、"
    "梯度提升对比基线）与多格式导出完整链路。实证显示：近一年半导体与银行组个股中位收益跑赢 ETF；"
    "随机森林测试 MAE 为 11.17 个百分点，低于基线的 14.18 个百分点。"
)


def set_font(doc):
    for style_name in ["Normal", "Title", "Heading 1", "Heading 2", "Heading 3"]:
        if style_name in doc.styles:
            s = doc.styles[style_name]
            s.font.name = "Calibri"
            s.element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
    doc.styles["Normal"].font.size = Pt(10.5)
    doc.styles["Normal"].paragraph_format.line_spacing = 1.35
    doc.styles["Normal"].paragraph_format.space_after = Pt(5)


def add_table(doc, headers, rows):
    tb = doc.add_table(rows=0, cols=len(headers))
    for style in ("Light Shading Accent 1", "Table Grid"):
        try:
            tb.style = style
            break
        except KeyError:
            continue
    for row_idx, row in enumerate([headers, *rows]):
        cells = tb.add_row().cells
        for cell, val in zip(cells, row):
            cell.text = str(val)
            for p in cell.paragraphs:
                p.paragraph_format.space_after = Pt(2)
                for run in p.runs:
                    run.font.size = Pt(9)
                    run.font.name = "Calibri"
                    run._element.get_or_add_rPr().rFonts.set(
                        qn("w:eastAsia"), "Microsoft YaHei"
                    )
                    if row_idx == 0:
                        run.bold = True
    doc.add_paragraph()


def add_figure(doc, filename, caption, width=6.2):
    path = IMG / filename
    if not path.exists():
        raise FileNotFoundError(f"Missing screenshot: {path}")
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.add_run().add_picture(str(path), width=Inches(width))
    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p_cap.add_run(caption)
    r.font.size = Pt(9)
    r.font.color.rgb = RGBColor(0x55, 0x66, 0x77)


def add_bullets(doc, items):
    for title, body in items:
        p = doc.add_paragraph(style="List Bullet")
        r1 = p.add_run(title)
        r1.bold = True
        p.add_run(body)


def build():
    assert len(ABSTRACT) <= 300, f"Abstract too long: {len(ABSTRACT)}"
    doc = Document()
    sec = doc.sections[0]
    sec.top_margin = sec.bottom_margin = Inches(0.8)
    sec.left_margin = sec.right_margin = Inches(0.85)
    set_font(doc)

    title = doc.add_heading("基于 Python 的股票与行业 ETF 风险收益对比分析及预测系统", 0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    note = doc.add_paragraph()
    note.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_note = note.add_run(
        "《Python 数据分析》设计性实验报告正文（基于真实快照 #2，行情截至 2026-12-15；提交前请前置课程封面）"
    )
    r_note.font.size = Pt(9.5)
    r_note.font.color.rgb = RGBColor(0x55, 0x66, 0x77)

    p_abs = doc.add_paragraph()
    p_abs.add_run("摘要：").bold = True
    p_abs.add_run(ABSTRACT)

    p_kw = doc.add_paragraph()
    p_kw.add_run("关键词：").bold = True
    p_kw.add_run("行业 ETF；风险收益；时间序列；波动率预测；机器学习")

    # 1 绪论
    doc.add_heading("1 绪论", 1)
    doc.add_heading("1.1 选题背景与业务问题", 2)
    doc.add_paragraph(
        "在 A 股行业配置研究中，投资者常面临两类基础决策：第一，买入跟踪行业的 ETF 与直接持有该行业内的龙头代表股，"
        "在区间收益、年化波动与最大回撤上存在多大差异；第二，金融资产波动具有聚集特征，"
        "利用历史量价特征训练机器学习回归模型预测未来五个交易日波动率，能否显著优于简单沿用过去五日的历史基线。"
    )
    doc.add_heading("1.2 数据对象与研究范围", 2)
    doc.add_paragraph(
        "研究选取五个典型行业（银行、新能源、半导体、白酒、医药），每组包含 1 只场内行业 ETF 与 3 只代表性个股，"
        "并以沪深 300 指数（000300）作为市场参照，合计 21 只标的。数据时间跨度为 2022-01-04 至 2026-12-15，"
        "覆盖 1,199 个交易日。研究分组按业务主题指定，不隐含“个股在全部历史期间均为对应指数成分股”的假设。"
    )
    add_table(
        doc,
        ["行业分组", "跟踪指数", "行业 ETF", "三只代表性个股"],
        [
            ["银行", "中证银行", "512800 银行ETF", "600036 招商银行、601398 工商银行、601939 建设银行"],
            ["新能源", "中证新能源", "516160 新能源ETF", "002594 比亚迪、300750 宁德时代、601012 隆基绿能"],
            ["半导体", "中证全指半导体产品与设备", "512480 半导体ETF", "688981 中芯国际、002371 北方华创、688012 中微公司"],
            ["白酒", "中证酒", "512690 酒ETF", "600519 贵州茅台、000858 五粮液、000568 泸州老窖"],
            ["医药", "沪深300医药卫生", "512010 医药ETF", "600276 恒瑞医药、603259 药明康德、300760 迈瑞医疗"],
        ],
    )
    doc.add_heading("1.3 本文工作", 2)
    doc.add_paragraph(
        "本项目实现了“自动数据接入 → SQLite 分表存储 → 清洗规整聚合 → 时间序列与组合回测 → 机器学习建模 → 交互大屏与多格式导出”"
        "的完整系统链路，并将课程要求的六大核心数据分析方法串联成可复现的实证分析流水线。"
    )

    # 2 数据与系统
    doc.add_heading("2 数据与系统", 1)
    doc.add_heading("2.1 数据来源、规模与采集方式", 2)
    add_bullets(
        doc,
        [
            ("数据源与回退机制：", "通过腾讯证券日线接口直接采集 23,965 条股票与 ETF 记录，通过 AKShare stock_zh_a_hist_tx 获取 1,199 条沪深 300 指数并作为自动回退路径，单标的最多重试 3 次，按日缓存 CSV 断点续采。"),
            ("自动调度与隔离演示：", "服务运行期间按上海时间每日 18:00 检查并自动采集当日收盘行情，启动时自动补采；另提供固定种子模拟回放及 --demo 独立库，不与真实行情混用。"),
            ("规模与价格口径：", "快照 #2 原始读入 25,164 行，清洗后 25,161 行（1,199 个交易日 × 21 标的）。收益与波动均使用后复权收盘价（adj），同时保留原始收盘价（price）、来源（source）与采集时间（fetched）供明细溯源。"),
        ],
    )
    doc.add_heading("2.2 系统架构与数据库设计", 2)
    doc.add_paragraph(
        "系统基于 FastAPI + SQLite (WAL) + Plotly.js + Matplotlib + python-docx / openpyxl 构建，"
        "严格区分原始行情与分析结果表，并以 SHA-256 指纹保证快照不可变性与可复现性。全库共 10 张表："
    )
    add_table(
        doc,
        ["表名", "用途", "主键 / 索引", "关键字段"],
        [
            ["jobs", "采集与建模任务调度记录", "id (PK), jobs_mode_end", "mode, started, finished, status, message, requested_end, run"],
            ["events", "逐标的采集进度与异常日志", "(job, at)", "job, at, message"],
            ["runs", "不可变快照元数据与去重指纹", "id (PK), fingerprint (UNIQUE)", "created, mode, fingerprint, quality, config, summary"],
            ["instruments", "快照内 21 只标的映射", "(run, code)", "name, sector, kind, track, peer"],
            ["raw_quotes", "原始日频行情投影（保留异常）", "INDEX(run, code, day)", "price, volume, adj, source, fetched"],
            ["clean_quotes", "清洗后行情与收益/滚动波动", "(run, code, day), clean_day", "price, volume, adj, source, fetched, flag, ret, vol7, vol30"],
            ["metrics", "行业/类型/标的/年份聚合指标", "(run, code, year)", "sector, kind, n, gain, vol, draw"],
            ["model_runs", "模型参数、评估得分与启用状态", "(run, model)", "settings, scores, enabled"],
            ["forecasts", "测试期逐日预测与实际观测值", "(run, model, code, day)", "actual, prediction, target_end"],
            ["settings", "用户偏好持久化（按用户隔离）", "key (PK)", "key, value (Fernet 密文)"],
        ],
    )
    doc.add_paragraph(
        "安全认证与操作审计独立存储于 .private/<db>/accounts.db（不随行情快照回滚）："
    )
    add_table(
        doc,
        ["表名", "用途", "主键 / 索引", "关键字段"],
        [
            ["users", "本地账号与管理员/普通用户角色", "id (PK), username (UNIQUE)", "username, password_hash (Argon2id), role, active"],
            ["sessions", "服务端会话令牌摘要与过期时间", "digest (PK)", "digest (SHA-256), uid, expires"],
            ["audit_logs", "安全登录与管理操作审计日志", "id (PK)", "at, actor, role, action, target, outcome, detail"],
        ],
    )
    doc.add_heading("2.3 核心功能与选做亮点", 2)
    doc.add_paragraph(
        "系统完整实现任务书表 1 全部五项必做功能（自动采集、分表存储、CSV/Excel 筛选导出、五视图数据大屏与详情弹窗、"
        "含中文图表的 Word 报告导出），并全部落地六类选做功能：① 用户与权限管理（首次初始化管理员、登录/改密/登出、Argon2id、admin/user 角色控制与 401/403）；"
        "② 数据备份与恢复（采集后自动备份、每日 20:00 后定时备份、手动恢复与一致性校验自动回滚）；"
        "③ 存储与传输加密（Fernet 字段密文、SHA-256 会话摘要、EC 自签名 TLS 证书与全站强制 HTTPS）；"
        "④ 模型管理（在当前快照动态注册极端随机树/随机森林/梯度提升版本、记录树数量/时间/评估指标、启停与误差对比图）；"
        "⑤ 业务功能（跨行业自选总表、组合月度再平衡回测、波动阈值预警、可检索双库数据字典）；"
        "⑥ 其它功能（独立操作审计日志、同源快照逐行差异对比、安全与加密状态总览）。"
    )
    add_figure(doc, "01_auth_setup.png", "图 2-1 首次启动 HTTPS 初始化管理员页面")
    add_figure(doc, "02_auth_login.png", "图 2-2 HTTPS 登录页面（TLS、Argon2id 与 Fernet 安全标识）")
    add_figure(doc, "19_change_password.png", "图 2-3 修改登录密码弹窗（改密后注销其他会话）")
    add_figure(doc, "14_jobs_quality.png", "图 2-4 数据中心采集任务、质量卡片与逐标的缺失明细表")
    add_figure(doc, "16_jobs_compare_security.png", "图 2-5 历史快照、#2→#3 真实差异对比、安全加密状态与备份恢复")
    add_figure(doc, "17_jobs_users_audit.png", "图 2-6 管理端用户权限管理与独立操作审计日志")
    add_figure(doc, "18_jobs_dictionary.png", "图 2-7 双库可检索数据字典（关键字筛选 Fernet）")
    add_figure(doc, "20_mobile_user_rbac.png", "图 2-8 普通用户视角 390px 窄屏适配与只读权限控制", width=3.0)
    add_figure(doc, "21_quick_lookup.png", "图 2-9 任意 A 股 / ETF 代码快查页（600519 贵州茅台 vs 000300 沪深300）")
    add_figure(doc, "22_industry_pool.png", "图 2-10 动态研究行业池管理（默认 5 个内置行业与自定义新增表单）")

    # 3 数据清洗与准备
    doc.add_heading("3 数据清洗与准备", 1)
    doc.add_paragraph(
        "在 app/analysis.py 中对原始 25,164 条数据进行类型转换、精确去重（0 条）、同键冲突检查（0 条）、"
        "正价格/有限值检验（剔除招商银行、隆基绿能、恒瑞医药末日复权价缺失共 3 条无效行），得到 25,161 条清洗记录。"
        "在 1,199 × 21 = 25,179 个透视矩阵位置中，源数据缺中芯国际 6 天、中微公司 9 天，连同剔除的 3 条共缺 18 个位置。"
        "系统坚持缺口处不填零、不插值，单日涨跌幅超过 10% 的 51 条记录保留并标记为“大幅波动”。"
        "岭回归使用仅在训练集上拟合的 StandardScaler 标准化，前端对比图以首个共同收盘日归一化为 100。"
        "每次采集或模拟回放后，app/pipeline.py 会同步向控制台和“最近采集日志”输出 [清洗统计]、[缺失处理]、[异常标记] 三条明细日志。"
    )
    add_table(
        doc,
        ["质量检查项目", "原始数据", "清洗后结果", "处理原则与说明"],
        [
            ["总记录数", "25,164", "25,161", "剔除 3 条末日复权价缺失无效行"],
            ["精确重复 / 冲突键 / 未知代码", "0 / 0 / 0", "0 / 0 / 0", "键完整性与代码映射 100% 一致"],
            ["透视矩阵缺失位置", "15", "18", "中微公司缺 9 天、中芯国际缺 6 天、末日剔除 3 条；不填零"],
            ["单日涨跌幅 > 10% 异常值", "51", "51（保留并标注）", "中微公司 20 次、中芯国际 16 次、宁德时代 7 次等"],
        ],
    )
    add_figure(doc, "15_jobs_cleaning_logs.png", "图 3-1 清洗审计日志（快照 #2 与 #3 的检测总数、去重、无效删除、缺失位置及处理原则）")
    doc.add_heading("3.1 脏数据注入与随机打乱验证实验", 2)
    doc.add_paragraph(
        "由于真实行情数据较为干净，为证明清洗规则真正生效，项目编写了独立只读验证脚本 scripts/verify_cleaning.py："
        "基于真实快照 #3（25,332 行）人工挖除 2 个交易日缺口、注入 5 条精确重复、2 对主键冲突副本（双边 4 行）、"
        "3 条非法值（负价/NaN 复权价/负成交量）、2 条未知代码与 1 次 +15% 跳升（触发次日 −13.04% 反向波动），"
        "并将全表行序随机打乱后交由 app.analysis.prepare() 清洗。"
    )
    add_table(
        doc,
        ["脏数据类型", "注入构造", "prepare() 检出与处理结果"],
        [
            ["精确重复行", "复制 5 条相同记录", "去重删除 5 条"],
            ["主键冲突行", "600036/512800 各 1 条异价副本（2 对 = 4 行）", "双边隔离 4 条（新增 2 个缺口）"],
            ["无效数值行", "负收盘价、NaN 复权价、负成交量（各 1 条）", "无效删除 3 条"],
            ["未知标的代码", "999998、999999（2 条）", "未知代码剔除 2 条"],
            ["人工交易日缺口", "删除 600519 两个交易日", "缺失由 15 → 19 个（不填零留空）"],
            ["极端单日波动", "601398 注入 +15% 跳升（共增 2 次 >10% 波动）", "异常标记由 51 → 53 条（保留不删）"],
        ],
    )
    doc.add_paragraph(
        "实测输入脏数据 25,342 行，输出保留 25,328 行，全部断言 100% 精确匹配，证实清洗流水线与行序无关、统计准确且缺失不填零。"
    )

    # 4 数据规整与聚合
    doc.add_heading("4 数据规整与聚合", 1)
    doc.add_paragraph(
        "行情记录按 code 与研究名单执行多对一连接（validate='many_to_one'），随后透视为“日期 × 标的”宽矩阵计算日收益与滚动指标。"
        "按行业、类型、代码与年份多级分组聚合，并进一步将 5 个行业 20 只标的对齐到近一年完全相同的有效交易日"
        "（2025-12-15 至 2026-12-14，共 231 组共同有效日收益）："
    )
    add_table(
        doc,
        ["行业", "个股收益中位数", "行业 ETF 收益", "收益差（百分点）", "个股波动中位数", "ETF 年化波动"],
        [
            ["半导体", "+15.24%", "+12.86%", "+2.38", "57.85%", "54.21%"],
            ["银行", "+10.64%", "+9.94%", "+0.70", "12.81%", "15.60%"],
            ["医药", "−3.45%", "+1.30%", "−4.75", "31.91%", "23.81%"],
            ["新能源", "−38.40%", "−33.45%", "−4.95", "32.95%", "30.87%"],
            ["白酒", "−15.78%", "−7.74%", "−8.04", "19.71%", "14.67%"],
        ],
    )
    doc.add_paragraph(
        "业务结论：近一年仅半导体和银行组的个股收益中位数跑赢对应 ETF，医药、新能源与白酒组均跑输 ETF"
        "（白酒组落后 8.04 个百分点）。半导体行业波动率居首（个股中位 57.85%），而银行组不仅波动最小（12.81%），"
        "且是唯一出现个股中位波动低于行业 ETF（15.60%）的板块。"
    )
    add_figure(doc, "03_overview_bank.png", "图 4-1 银行行业对比主屏（累计收益、ETF MA7/MA30 均线、排名条与对照表）")
    add_figure(doc, "04_overview_vol.png", "图 4-2 银行行业 30 日滚动波动率视图")
    add_figure(doc, "05_scatter_annual.png", "图 4-3 银行行业风险收益散点分布与历年年度收益对比")
    add_figure(doc, "06_context_season.png", "图 4-4 五行业同区间跨组对比与行业 ETF 月度季节性热力图")

    # 5 时间序列分析
    doc.add_heading("5 时间序列分析", 1)
    doc.add_paragraph(
        "时间序列分析涵盖周线（W-FRI）与月线（ME）重采样、基于连续历史计算的 7 日/30 日滚动年化波动率、"
        "ETF 7 日/30 日均线（MA7/MA30）、月环比（MoM）与年同比（YoY），以及全快照 2022—2026 年月度季节性均值。"
        "以银行组近一年窗口（242 个共同交易日）为例，建设银行收益 +22.28%（年同比 +22.28%、月环比 −3.12%），"
        "最大回撤 7.68%；银行 ETF 收益 +9.94%（年同比 +10.21%、月环比 −0.67%），最大回撤 11.25%，"
        "其 30 日滚动波动率在窗口内介于 8.96%（2026-05-26）与 22.07%（2026-07-22）之间。季节性方面，"
        "半导体 ETF 6 月平均收益 +9.66%、7 月 −7.23%，但单月仅 4—5 年样本，不足以断言稳定季节规律。"
    )
    doc.add_paragraph(
        "在等权月度再平衡组合回测（未计税费滑点）中，近一年同窗（2025-12-15 起）五行业表现如下："
    )
    add_table(
        doc,
        ["行业", "等权组合收益", "ETF 收益", "超额百分点", "组合波动率", "组合最大回撤", "组合收益波动比", "ETF 收益波动比"],
        [
            ["半导体", "+28.10%", "+14.85%", "+13.25", "56.16%", "47.96%", "0.55", "0.29"],
            ["医药", "+10.76%", "+1.30%", "+9.46", "24.99%", "21.23%", "0.45", "0.06"],
            ["银行", "+12.74%", "+9.94%", "+2.80", "11.47%", "6.55%", "1.16", "0.68"],
            ["新能源", "−32.39%", "−33.45%", "+1.06", "23.66%", "40.18%", "−1.42", "−1.13"],
            ["白酒", "−10.17%", "−8.63%", "−1.55", "17.98%", "25.66%", "−0.59", "−0.62"],
        ],
    )
    add_figure(doc, "12_portfolio_backtest.png", "图 5-1 组合月度再平衡回测与风险收益对照（新能源近三月）")
    add_figure(doc, "13_portfolio_watch_alert.png", "图 5-2 跨行业自选关注总表与 24% 波动阈值上穿预警明细")

    # 6 机器学习建模
    doc.add_heading("6 机器学习建模", 1)
    doc.add_paragraph(
        "建模任务为在交易日 t 收盘后预测未来 5 个交易日（t+1 至 t+5）日收益的年化标准差（波动率百分点）。"
        "输入特征为过去 5/10/20 日波动率、当日收益率、10 日动量与相对成交量共 6 维特征。"
        "20 只标的按日期顺序 70%/15%/15% 划分为训练集（16,280 行，截至 2025-06-17）、验证集（3,435 行，2025-06-25 至 2026-03-16）"
        "与测试集（3,497 行评估，2026-03-24 至 2026-12-15），并剔除预测窗口跨越边界的样本，严防数据泄漏。"
    )
    add_table(
        doc,
        ["模型方法", "核心参数", "验证 MAE", "测试 MAE", "测试 RMSE", "宏平均 MAE"],
        [
            ["历史基线", "沿用过去 5 日波动率 (vol5)", "11.85", "14.18", "22.17", "14.18"],
            ["岭回归", "StandardScaler + Ridge(alpha=5)", "10.03", "11.45", "17.66", "11.44"],
            ["随机森林（验证优选）", "48 棵树, max_depth=8, min_samples_leaf=25", "9.54", "11.17", "17.69", "11.17"],
            ["梯度提升", "48 棵树, max_depth=3, lr=0.06", "9.70", "11.27", "17.91", "11.27"],
        ],
    )
    doc.add_paragraph(
        "模型结论：按验证 MAE 自动选出的随机森林在独立测试集上取得 MAE = 11.17 个百分点，比历史基线（14.18）"
        "低 3.01 个百分点（误差下降 21.2%）；梯度提升与岭回归同样显著优于基线。特征重要性方面，"
        "“20 日波动率”在随机森林（76.01%）、梯度提升（73.13%）与岭回归（49.56%）中均居绝对主导，"
        "结合“10 日动量”（约 9%–10%），印证了中期波动聚集特征对短期风险预测的稳定支撑作用。"
    )
    add_figure(doc, "09_models_forecast.png", "图 6-1 新能源宁德时代未来 5 日波动率预测曲线与历史基线对比")
    add_figure(doc, "10_models_mgmt.png", "图 6-2 模型评估与版本管理（动态注册极端随机树 v1 版本）")
    add_figure(doc, "11_models_compare_imp.png", "图 6-3 模型误差对比柱状图与特征重要性条形图")

    # 7 可视化与报告导出
    doc.add_heading("7 可视化与报告导出", 1)
    doc.add_paragraph(
        "交互大屏采用 Plotly.js 构建，支持图例显隐切换、悬停统一提示、单条行情记录详情弹窗与桌面/移动端响应式排版。"
        "导出体系绑定当前浏览快照 ID：CSV（UTF-8 BOM，保留代码前导零）与 7 工作表 Excel 导出全部匹配页记录（不受分页限制）；"
        "Word 报告自动嵌入 Matplotlib 中文净值/回撤图以及行业比较、模型评估和组合回测三张汇总表。"
    )
    add_figure(doc, "07_records_filter.png", "图 7-1 行情明细按代码筛选与分页展示（600036 招商银行）")
    add_figure(doc, "08_record_detail.png", "图 7-2 单条行情记录弹窗（含未复权/后复权价、来源、采集时间与质量标记）")

    # 8 结论与展望
    doc.add_heading("8 结论与展望", 1)
    add_bullets(
        doc,
        [
            ("已完成成果：", "建成端到端财经数据分析与预测系统，完整覆盖任务书表 1 全部 5 项必做与 6 类选做功能，通过 28 项 pytest 单元测试与 HTTPS 桌面/移动端 Playwright 端到端浏览器验收，实证回答了同业比较与短期波动预测两项业务问题。系统已持续增量采集至快照 #3（截至 2026-12-25），本文实证分析统一锁定快照 #2 确保图表与数据一致。"),
            ("不足与局限：", "固定代表股存在幸存者偏差；组合回测未计税费与滑点；5 日滚动预测目标存在样本重叠，高波动突发尖峰仍有低估。"),
            ("改进方向：", "后续可引入历史动态成分股、带交易成本的滚动回测，以及滚动重训与分位数区间预测。"),
        ],
    )

    # 附录 A
    doc.add_heading("附录 A：组内分工表（提交前请据实填写）", 1)
    add_table(
        doc,
        ["成员姓名", "学号", "角色", "负责模块与具体工作内容", "工作量占比"],
        [
            ["组长（待填）", "—", "统筹 / 数据与存储", "选题论证、腾讯/AKShare 采集调度、SQLite 分表与备份恢复", "30%"],
            ["组员 B（待填）", "—", "核心分析与建模", "清洗规整、多级聚合、时序计算、回测与四模型评估", "35%"],
            ["组员 C（待填）", "—", "前端大屏与导出", "五视图 Plotly 大屏、CSV/Excel/Word 导出与交互优化", "20%"],
            ["组员 D（待填）", "—", "测试验收与报告", "单元测试与浏览器验收、实验报告撰写与答辩 PPT", "15%"],
            ["合计", "—", "—", "全链路系统实现、实证分析、验收与汇报", "100%"],
        ],
    )

    # 附录 B
    doc.add_heading("附录 B：运行说明", 1)
    add_bullets(
        doc,
        [
            ("环境与依赖：", "推荐 Python 3.11（已在 3.11.16 验证），核心依赖见 requirements.txt（cryptography, argon2-cffi, fastapi, uvicorn, pandas, numpy, scikit-learn, matplotlib, plotly, python-docx, openpyxl, akshare, pytest）。"),
            ("一键启动与初始化：", "仓库根目录双击或运行 .\\start.bat 自动创建 .venv、生成本机 EC TLS 证书并启动 https://127.0.0.1:8765（首次访问信任证书后初始化管理员账号）；无网环境执行 .\\start.bat --demo 在独立库 data/demo.db（端口 8766，HTTPS）运行模拟演示。"),
            ("测试与验收命令：", "运行 .\\.venv\\Scripts\\python.exe -m pytest -q 与 scripts/browser_smoke.py https://127.0.0.1:8765 复核全链路。"),
        ],
    )

    doc.save(OUT)
    print(f"Generated {OUT} (abstract chars={len(ABSTRACT)})")


if __name__ == "__main__":
    build()
