# 代码层面全面优化设计方案（方案 B：分析深度 + 工程双优）

## 1. 目标与边界

**目标**：在不破坏现有零配置一键启动（`start.bat` / `launch.py`）和本地快照 #1 兼容性的前提下，把 `Stock-ETF-Analysis` 的代码质量、统计分析深度、机器学习可解释性、工程健壮性与任务书选做覆盖度提升至最优水平。

**非目标**：
- 本次不修改或制作课程实验报告 PDF 与答辩 PPT。
- 不引入用户账号登录、角色权限体系或自签 HTTPS 证书（避免增加本地部署和演示复杂度）。
- 不改变 5 行业 20 标的 + 沪深 300 的研究样本定义与后复权口径。

**反目标（必须避免）**：
- 破坏既有 `data/market.db` 快照 #1 的可读性或强行要求删库重建。
- 引入仅停留在 UI 展示、没有真实后端计算或存储支撑的“空壳功能”。
- 在时间序列或机器学习中引入未来数据泄漏（look-ahead bias）。

## 2. 方案对比与选择

- **方案 A（精修加固）**：仅修复隐藏 Bug、补齐中文图表和 CSV 导出、启用 `settings` 表。风险最低，但分析深度和选做覆盖没有实质提升。
- **方案 B（分析深度 + 工程双优，已选定）**：在方案 A 基础上，新增梯度提升树模型与特征重要性、时间序列 MA7/MA30 与同环比、组合回测完整风险指标、SQLite 在线备份与一致性恢复及数据中心内置数据字典。直接拉满任务书表 1（必做 + 选做）和表 2（核心分析）代码上限，同时保持零配置体验。
- **方案 C（全量选做拉满）**：在方案 B 上增加登录权限与本地 HTTPS，复杂度收益比偏低，未采纳。

## 3. 详细设计

### 3.1 缺陷修复与性能加固
1. **30 日滚动波动率口径统一（`app/analysis.py`）**：
   - `compare(q, codes)` 优先使用 `clean_quotes` 中已基于连续历史算好的 `vol30 * 100` 映射到比较日期 `days`，避免在“近 3 月”等短窗口内前 29 个交易日全部空白；当传入数据不含 `vol30` 列时回退到窗口内计算。
2. **沪深 300 基准首日缺失保护（`app/views.py`）**：
   - 归一化 `benchmark` 时先取 `idx.first_valid_index()` 作为基期，避免首日缺失导致整条基准线全为 `NaN`；若区间内无有效基准值则返回全 `None` 列表。
3. **按快照缓存全库静态聚合（`app/views.py`）**：
   - 新增 SQLite 索引 `CREATE INDEX IF NOT EXISTS clean_day ON clean_quotes(run, day)` 与 `CREATE INDEX IF NOT EXISTS clean_code ON clean_quotes(run, code)`。
   - 使用按 `(db_path, run)` 键控的内存缓存保存 `seasonal(market)` 与跨行业所需的精简 `market` 表，避免每次切换行业或日期重复全表扫描 `clean_quotes`；在恢复备份或切换库后自动失效。
4. **前端边界与重复请求修复（`frontend/app.js`）**：
   - `portfolio()` 兼容 `v.basket` 为空或不足 2 日的提示态，杜绝 `b.basket.at(-1)` 崩溃。
   - 数据中心点击“打开历史快照”不再在 `hashchange` 前重复请求 `/api/view`；对模型名称 URL 参数做 `encodeURIComponent`；模型页标签统一使用 `v.info.id`；逐标的质量统计补充显示标的名称。

### 3.2 核心数据分析深度升级（对照表 2）
1. **时间序列 MA7 / MA30 与同环比指标（`app/analysis.py`、`app/context.py`、`app/views.py`、`frontend/app.js`）**：
   - 在 `compare()` 中基于归一化净值或连续后复权价计算 ETF 的 `ma7`、`ma30` 走势（基于入窗前连续历史避免截断），在“行业对比”页提供“叠加 ETF 7/30 日均线”开关。
   - 在 `compare()` 或 `views.py` 中补充组内各标的的**最近完整月环比收益（MoM）**与**年度同比收益（YoY，相对 1 年前最近交易日或完整年度对比）**，在风险收益对照区和年度对比区清晰呈现。
2. **组合回测完整风险指标（`app/analysis.py`、`frontend/app.js`）**：
   - `backtest()` 除返回 `day`、`basket`、`etf` 净值曲线外，补充 `summary` 字段：分别给出“三股等权组合”与“行业 ETF”的区间收益（%）、年化波动率（%）、最大回撤（%）以及收益波动比（Return / Vol，作为无风险利率取 0 的风险调整收益度量），并展示超额收益与回撤差。
3. **机器学习升级：梯度提升树 + 特征重要性（`app/learning.py`、`app/pipeline.py`、`frontend/app.js`）**：
   - `METHODS` 扩展为 `["历史基线", "岭回归", "随机森林", "梯度提升"]`，新增 `GradientBoostingRegressor(n_estimators=trees, max_depth=3, min_samples_leaf=25, learning_rate=0.06, random_state=42)`，与其他模型共享完全相同的防泄漏时间切分（`target_end < v` / `target_end < t`）和验证集优选机制。
   - 每个回归模型计算并持久化 `importance`（6 个特征的归一化权重，和为 100%）：`岭回归`取标准化系数绝对值占比，`随机森林`和`梯度提升`取 `feature_importances_` 占比。
   - `pipeline.publish()` 将 `config["schema"]` 升级为 `2`：已有快照 #1（schema=1，3 模型无 importance）保持完全兼容，重新发布时自然生成带 4 模型与特征重要性的新快照。
   - 前端“波动预测”页展示当前所选回归模型的特征重要性横向柱状图（若浏览旧快照无 `importance` 字段则提示“该历史快照未记录特征权重”）。

### 3.3 导出与持久化升级（对照表 1 必做 + 选做）
1. **中文字体图表 + CSV 导出 + 丰富报告内容（`app/exports.py`、`app/main.py`）**：
   - `exports.py` 配置 Matplotlib 中文字体列表（`Microsoft YaHei`, `SimHei`, `Noto Sans CJK SC`, `DejaVu Sans`）及 `axes.unicode_minus = False`，Word 报告图表标题与图例全面改为规范中文（“累计净值走势（起点=100）”、“历史回撤走势（%）”及真实标的中文名），并新增“组合回测与跨行业摘要”段落/表。
   - `/api/view` 的 `export` 参数支持 `csv`（UTF-8 BOM 编码，Excel 直接打开不乱码，严格遵循当前筛选条件与前导零保留），前端工具栏提供 `CSV`、`Excel`、`分析报告` 导出入口。
2. **启用 SQLite `settings` 表持久化偏好（`app/db.py`、`app/main.py`、`frontend/app.js`）**：
   - 新增 `GET /api/settings` 与 `PUT /api/settings`（读写 `watch` 自选列表与 `threshold` 预警阈值），前端启动时优先从后端同步，操作时双写后端与 `localStorage` 作为回退。
3. **SQLite 在线备份与一致性恢复（`app/backup.py`、`app/pipeline.py`、`app/main.py`、`frontend/app.js`）**：
   - 新建 `app/backup.py`，备份目录位于 `<当前 DB 所在目录>/backups/`（保证测试用 `ETF_DB` 完全隔离）。
   - `create_backup(reason="manual")`：使用 `sqlite3.Connection.backup()` 原子在线拷贝，执行 `PRAGMA integrity_check`，写入同名 `.json` 元数据（创建时间、触发方式、大小、快照数、清洗行数、校验状态），自动保留最近 10 份防止无限膨胀。
   - `pipeline.run_job()` 在成功发布新快照后自动执行一次 `create_backup(reason="auto")`，满足“定时/自动备份”。
   - `restore_backup(name)`：校验文件名安全（禁止路径穿越）、验证备份文件完整性，获取 `pipeline.lock` 防止与采集任务并发冲突，先对当前库做一份 `pre-restore` 保护备份，再通过 `sqlite3.Connection.backup()` 原子恢复至活动库，最后校验恢复后 `integrity_check == "ok"` 且 `runs`/`clean_quotes` 行数与备份一致，并清理视图缓存。
   - API：`GET /api/backups`、`POST /api/backups`、`POST /api/backups/{name}/restore`；在“数据中心”提供备份列表、一键备份与带确认的一键恢复。
4. **内置数据字典（`app/main.py`、`frontend/app.js`）**：
   - 新增 `GET /api/dictionary` 返回数据库 10 张表的核心字段定义、单位口径与关键分析指标公式（与 `db.py` / `analysis.py` 保持单一事实来源），在“数据中心”以折叠面板展示。

## 4. 验收与测试计划
- 更新并扩充 `tests/`：覆盖 4 模型防泄漏切分与特征重要性、MA7/MA30 与同环比、组合回测完整风险指标、CSV 导出（BOM + 前导零 + 条件筛选）、Word 报告中文图表、`settings` 读写持久化、SQLite 备份/恢复一致性（修改或删数据后恢复，验证行数和指纹完全一致）及路径穿越防护。
- 运行全量 `pytest -q` 与 `scripts/browser_smoke.py`（桌面 + 手机尺寸，0 console/pageerror，0 水平溢出）。
- 使用本地缓存重新发布一份真实行情快照 #2（含梯度提升与特征重要性），保留快照 #1 验证向前/向后兼容。
