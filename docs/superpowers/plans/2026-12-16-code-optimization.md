# Code Optimization (Plan B) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Upgrade analytics depth (MA7/MA30, MoM/YoY, risk-adjusted backtest metrics, GradientBoosting + feature importance), engineering reliability (continuous `vol30`, benchmark NaN guard, per-run cache, SQLite indexes, frontend edge-case fixes), exports (Chinese Matplotlib charts + CSV), `settings` persistence, SQLite online backup/restore, and an integrated data dictionary while preserving full backward compatibility with snapshot #1.

**Architecture:** Extend existing focused modules (`db.py`, `analysis.py`, `learning.py`, `pipeline.py`, `views.py`, `exports.py`, `main.py`, `frontend/app.js`) and add one focused module `app/backup.py` for atomic SQLite online backup/restore with integrity and row-count verification. Bump `config["schema"] = 2` so new runs co-exist cleanly with legacy schema-1 snapshots.

**Tech Stack:** Python 3.11, FastAPI, SQLite WAL (`sqlite3.Connection.backup`), pandas, numpy, scikit-learn (`Ridge`, `RandomForestRegressor`, `GradientBoostingRegressor`), openpyxl, python-docx, Matplotlib, Plotly, pytest, Playwright.

**Spec:** `docs/superpowers/specs/2026-12-16-code-optimization-design.md`

## Global Constraints

- Preserve zero-config startup (`start.bat` / `launch.py`), no login/HTTPS complexity.
- Existing `data/market.db` snapshot #1 (`schema=1`, 3 models without `importance`) must remain readable and render cleanly without errors.
- No future data leakage in time-series indicators or ML splits (`target_end < v`, `target_end < t`).
- Keep backup storage strictly relative to the active SQLite database path (`<db.parent>/backups/`) so tests using `ETF_DB` remain isolated.
- Keep existing Playwright smoke selectors and accessible button/nav names compatible.

## Review Focus

- Legacy schema-1 snapshot loaded in `views.view` and rendered on `models` / `overview` / `portfolio` pages without `importance` or 4th model -> renders gracefully without JS/Python errors.
- Benchmark index (`000300`) missing on window start date -> normalizes from `first_valid_index()`, never produces all-NaN curve when valid points exist.
- Short date window with <2 common days for `backtest()` -> frontend displays friendly empty-state notice instead of crashing on `.at(-1)`.
- Malicious backup filename (`../market.db`, `foo/bar.db`) or restore while collection job is active -> rejected with HTTP 400 / 409.
- Restoring a backup after data mutation -> DB integrity check passes, row counts match backup, and `views` cache is invalidated immediately.

---

### Task 1: SQLite Indexes, Settings Repository & Backup/Restore Module

**Files:**
- Modify: `app/db.py`
- Create: `app/backup.py`
- Test: `tests/test_backup.py`

**Interfaces:**
- Produces in `app/db.py`:
  - `db_path() -> Path`
  - `get_setting(key: str, default=None)`
  - `set_setting(key: str, value) -> None`
  - Indexes `clean_day ON clean_quotes(run, day)` and `clean_code ON clean_quotes(run, code)` in `DDL`.
- Produces in `app/backup.py`:
  - `backup_dir() -> Path`
  - `create_backup(reason: str = "manual", keep: int = 10) -> dict`
  - `list_backups() -> list[dict]`
  - `restore_backup(name: str, on_restored=None) -> dict`
  - `dictionary() -> dict`

- [ ] **Step 1: Write failing tests in `tests/test_backup.py`** covering `get_setting`/`set_setting`, `create_backup`, `list_backups`, data mutation + `restore_backup` row-count/integrity verification, retention limit, and path-traversal rejection (`../bad.db` -> `ValueError`).
- [ ] **Step 2: Run `pytest tests/test_backup.py -v`** and confirm failure.
- [ ] **Step 3: Implement `db_path`, `get_setting`, `set_setting`, and indexes in `app/db.py`, plus `app/backup.py`** using `sqlite3.Connection.backup()` and `PRAGMA integrity_check`.
- [ ] **Step 4: Run `pytest tests/test_backup.py -v`** and verify PASS.

---

### Task 2: Analytics & Time-Series Upgrades (`vol30`, `ma7`/`ma30`, MoM/YoY, Backtest Risk Metrics)

**Files:**
- Modify: `app/analysis.py`
- Modify: `app/views.py`
- Test: `tests/test_analysis.py`

**Interfaces:**
- Produces in `app/analysis.py`:
  - `compare(q, codes, history=None)` -> adds `ma` (`{"ma7": [...], "ma30": [...]}` normalized to ETF start=100 using continuous history when provided), populates `vol` from precomputed `clean_quotes.vol30 * 100` when available (fallback to in-window rolling), and adds `mom` (latest month return %) & `yoy` (1-year return % relative to trading day ~1 year earlier) on each item in `metrics`.
  - `backtest(q, stocks, etf)` -> returns `day`, `basket`, `etf`, plus `summary` (`basket_gain`, `etf_gain`, `excess`, `basket_vol`, `etf_vol`, `basket_draw`, `etf_draw`, `basket_ratio`, `etf_ratio`, `days`).
- Produces in `app/views.py`:
  - Per-`(db_path, run)` cache for full `market` frame and `seasonal(market)` + `clear_cache()`.
  - `first_valid_index()` guard for `comparison["benchmark"]`.
  - Passes full-run sector history into `compare(..., history=sector_history)` so MA7/MA30 and MoM/YoY work seamlessly even in short windows like 3M.

- [ ] **Step 1: Add failing tests in `tests/test_analysis.py`** for continuous `vol30` in short windows, ETF `ma7`/`ma30`, `mom`/`yoy`, `backtest()["summary"]` risk metrics, and benchmark missing first-day guard.
- [ ] **Step 2: Run `pytest tests/test_analysis.py -v`** and verify failure.
- [ ] **Step 3: Implement updates in `app/analysis.py` and `app/views.py`**.
- [ ] **Step 4: Run `pytest tests/test_analysis.py tests/test_context.py -v`** and verify PASS.

---

### Task 3: ML Upgrade (`GradientBoostingRegressor` + Feature Importance + Schema v2 + Auto Backup Hook)

**Files:**
- Modify: `app/learning.py`
- Modify: `app/pipeline.py`
- Test: `tests/test_learning.py`, `tests/test_pipeline.py`

**Interfaces:**
- Produces in `app/learning.py`:
  - `METHODS = ["历史基线", "岭回归", "随机森林", "梯度提升"]`
  - `FEATURE_LABELS = {"vol5": "5日波动率", "vol10": "10日波动率", "vol20": "20日波动率", "lag": "当日收益率", "momentum": "10日动量", "relative_volume": "相对成交量"}`
  - Each regression model entry in `scores[name]` includes `"importance": [{"feature": f, "label": ..., "weight": pct_float}, ...]` sorted descending, summing to ~100.
- Produces in `app/pipeline.py`:
  - `config["schema"] = 2`, calls `views.clear_cache()` after publishing new run, and runs `backup.create_backup(reason="auto")` after successful `run_job` (catching backup exceptions as event log warnings so collection never fails due to backup I/O).

- [ ] **Step 1: Update & add failing tests in `tests/test_learning.py` and `tests/test_pipeline.py`** checking 4 models, purged splits, identical test sample count across all 4 models, feature importance keys & ~100% sum, `schema == 2`, and automatic backup creation on publish.
- [ ] **Step 2: Run `pytest tests/test_learning.py tests/test_pipeline.py -v`** and verify failure.
- [ ] **Step 3: Implement changes in `app/learning.py` and `app/pipeline.py`**.
- [ ] **Step 4: Run `pytest tests/test_learning.py tests/test_pipeline.py -v`** and verify PASS.

---

### Task 4: Chinese Matplotlib Charts, CSV Export, Settings/Backup/Dictionary APIs

**Files:**
- Modify: `app/exports.py`
- Modify: `app/main.py`
- Test: `tests/test_api.py`

**Interfaces:**
- Produces in `app/exports.py`:
  - `csv_bytes(v) -> bytes` (UTF-8 with BOM, filtered records with leading-zero codes preserved).
  - `figure(v, kind)` configured with Chinese fonts (`Microsoft YaHei`, `SimHei`, `Noto Sans CJK SC`, `DejaVu Sans`), `unicode_minus=False`, Chinese titles & real Chinese instrument names.
  - `report(v)` includes Chinese charts + backtest & cross-sector summary paragraph/table.
- Produces in `app/main.py`:
  - `GET /api/view?export=csv|xlsx|docx`
  - `GET /api/settings`, `PUT /api/settings`
  - `GET /api/backups`, `POST /api/backups`, `POST /api/backups/{name}/restore` (acquires `pipeline.lock` non-blocking -> 409 if busy; 400 on invalid name)
  - `GET /api/dictionary`

- [ ] **Step 1: Update & extend `tests/test_api.py`** for CSV export (BOM + filtered 125 rows + leading zero `000858`), 4-model toggle rules (disabling 2 regression models succeeds, disabling last returns 409), `GET/PUT /api/settings`, `GET/POST /api/backups` & restore + invalid filename 400, and `GET /api/dictionary`.
- [ ] **Step 2: Run `pytest tests/test_api.py -v`** and verify failure.
- [ ] **Step 3: Implement `app/exports.py` and `app/main.py`**.
- [ ] **Step 4: Run `pytest -q`** and verify all tests PASS.

---

### Task 5: Frontend Upgrades & Edge-Case Fixes (`frontend/app.js`, `frontend/style.css`)

**Files:**
- Modify: `frontend/app.js`
- Modify: `frontend/style.css`
- Modify: `scripts/browser_smoke.py`

**Changes:**
- Toolbar adds `导出 CSV` alongside `导出 Excel` and `导出分析报告`.
- `行业对比`: add ETF `MA7/MA30` overlay toggle button in chart footer; add `月环比` & `年同比` columns to 风险收益对照 table.
- `波动预测`: add horizontal Plotly bar chart for feature importance of selected regression model (with graceful notice for legacy schema-1 snapshots); fix `v.info.id` badge and `encodeURIComponent(m.model)`.
- `组合回测`: guard empty `v.basket` gracefully; show full risk-adjusted comparison tiles/table (`区间收益`, `年化波动`, `最大回撤`, `收益波动比`) for 三股等权 vs 行业 ETF.
- `数据中心`: show instrument Chinese names in per-code quality table; add `数据库备份与恢复` panel (manual backup button + backup table with restore button & confirm); add collapsible `数据字典` panel fed by `/api/dictionary`; eliminate double `/api/view` fetch when opening historical snapshots.
- Sync `watch` and `threshold` with `/api/settings` on boot and on update.

- [ ] **Step 1: Update `frontend/app.js` and `frontend/style.css`**.
- [ ] **Step 2: Update `scripts/browser_smoke.py`** to cover CSV export, MA overlay toggle, feature importance check, and backup creation, without breaking any existing checks.
- [ ] **Step 3: Re-publish snapshot #2 from cached real data** (preserving snapshot #1) and verify both snapshot #1 (legacy compatibility) and snapshot #2 (4 models + feature importance + auto backup) in live Chrome via `scripts/browser_smoke.py`.

---

### Task 6: Full Verification, Cleanup & Commit/Push

- [ ] **Step 1: Run full `pytest -q`** and verify 0 failures.
- [ ] **Step 2: Run live server + `scripts/browser_smoke.py`** on both desktop (1440×1000) and mobile (390×844) and verify 0 page errors and 0 horizontal overflow.
- [ ] **Step 3: Review `git status` and `git diff --stat`** (ensure no untracked temp files or DBs committed), commit cleanly, and push to GitHub.
