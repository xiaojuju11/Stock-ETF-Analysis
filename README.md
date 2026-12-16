# 同行研析 · Stock-ETF-Analysis

**基于 Python 的股票与行业 ETF 风险收益对比分析及预测系统**

同一行业中，三只代表股的收益和波动与行业 ETF 相差多少？未来五个交易日的波动率能否比直接沿用过去五日的波动率预测得更准？本项目用五个行业、20 只研究标的和沪深 300 市场参照回答这两个问题。

![行业对比页面实测](docs/images/overview.png)

[实验分析与证据](docs/experiment.md) · [技术与验收说明](docs/verification.md) · [English requirements](Requirements/Stock-and-Industry-ETF-Analysis-SRS-v1.0.md)

## 在 Windows 上运行

推荐 Python 3.11。已在 Windows、Python 3.11.16 上验证。首次安装需要网络。进入仓库后双击 **start.bat**，有 uv 时自动创建 Python 3.11 环境，否则调用本机 Python。启动后打开 [本机应用](http://127.0.0.1:8765)。保持窗口开启，按 Ctrl+C 停止。

也可从 PowerShell 手动运行。已有环境时跳过创建步骤。

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe launch.py
```

使用 uv 创建的环境若未安装 pip，更新依赖可执行 `uv pip install --python .venv/Scripts/python.exe -r requirements.txt`。macOS 或 Linux 可以用 Python 3.11 创建虚拟环境，将以上解释器路径换成 `.venv/bin/python`，安装依赖后运行 `launch.py`。

### 有网采集与离线演示

- 默认从 2022 年起采集日线。第一次打开需等待网络请求、清洗、模型训练完成。在 **数据中心** 查看进度。每个完成的任务都能追溯到快照。
- 服务运行期间，按上海时间每日 18:00 检查任务，启动时检查最近一期。每日首次拉取会回溯历史，以处理复权价格修订。同一日内成功的标的使用缓存。网络失败后点“更新真实行情”重试未完成部分。
- 数据来自腾讯证券公开日线，直接请求失败时使用 AKShare 的腾讯接口。两种路径依赖相同上游。设置 `$env:MARKET_FEED='akshare'` 可指定优先使用 AKShare。行情源可变化或限流，断网时可浏览此前成功的快照。
- 初次使用无行情网络时，在已安装依赖的机器上执行 `.\start.bat --demo`。独立数据库在 `data/demo.db`，端口为 8766。固定随机种子生成的工作日序列明确标记为模拟，禁止用作真实市场结论。普通服务中的“模拟回放”则保存在当前库的独立快照中，可在数据中心切回历史行情。
- 设置 `$env:ETF_MODE='manual'` 可暂停自动采集。可设置 `ETF_DB` 指向单独的 SQLite 文件。只运行一个写入同一库的服务进程。勿把本地开发服务部署到公网。
- 数据库、下载缓存、虚拟环境和用户导出均留在本机。GitHub 克隆不含行情库，需重新采集或使用演示模式。

## 如何检查一个研究结果

1. 进入“行业对比”，选择行业和时间。收益图以首个共同收盘日为 100，支持叠加 ETF 7/30 日均线。点击图例隐藏曲线，切换周、月、波动率和回撤，查看月环比、年同比、跨行业同窗比较及季节性。
2. 进入“行情明细”，按资产类型或代码筛选，点“详情”查看原价、后复权价、原始来源、采集时间和数据质量。CSV 与 Excel 均导出全部匹配页。行业统计保留整组标的。
3. 进入“波动预测”，选标的与模型（岭回归、随机森林、梯度提升），查看预测、真实值、历史基线与特征重要性。预测曲线受日期筛选影响，模型评估固定使用该快照的完整测试期。可注册另一组树数量的版本并在快照间切换。
4. 在“组合回测”比较按月再平衡的三股等权组合与 ETF 的收益、年化波动率、最大回撤与收益波动比。设置波动阈值查看上穿记录。星标和阈值持久化保存在 SQLite `settings` 表（离线或接口不可用时回退当前浏览器本地存储）。
5. 导出 CSV（UTF-8 BOM，保留代码前导零）、Excel 工作簿与含中文图表的 Word 分析报告。课程实验报告还需要课程封面、真实分工、关键操作截图和规定章节。系统导出用于提供分析结果。
6. 在“数据中心”查看采集任务、逐标的质量统计、历史快照、内置数据字典，并支持 SQLite 在线备份与一致性校验恢复。

## 工程结构

| 路径 | 内容 |
| --- | --- |
| app/source.py、universe.py、replay.py | 公开数据、行业映射及模拟数据 |
| app/db.py、pipeline.py、backup.py | 数据库、自动任务、快照、在线备份恢复与数据字典 |
| app/analysis.py、context.py | 清洗、透视、分组、时间序列（含均线与同环比）和回测 |
| app/learning.py | 监督学习（岭回归、随机森林、梯度提升）、特征重要性与基线评估 |
| app/main.py、views.py、exports.py | FastAPI、查询缓存、CSV/Excel 与 Word 导出 |
| frontend/ | 中文界面和本地 Plotly 图表 |
| tests/、scripts/browser_smoke.py | 单元测试、接口与浏览器验收 |

## 测试

在仓库根目录执行 `.\.venv\Scripts\python.exe -m pytest -q`。测试使用临时 SQLite 文件和固定样本，不访问行情网络。

浏览器验收需本机 Chrome、已运行的服务和一份成功快照。额外安装 playwright 后执行以下命令。结果截图在 `output/playwright/`。

```powershell
uv pip install --python .venv/Scripts/python.exe playwright
.\.venv\Scripts\python.exe scripts/browser_smoke.py http://127.0.0.1:8765
```

系统仅用于课程研究。有限样本、复权修订、交易缺口及忽略成本会影响结论。
