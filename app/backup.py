"""Atomic SQLite online backup, verified restore, and live data dictionary."""

import json
import re
import sqlite3
import uuid

from . import db, source

SAFE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*\.db$")


def _connect_readonly(path):
    return sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=30)


def _copy_sqlite(src_path, dst_path):
    src = _connect_readonly(src_path)
    dst = sqlite3.connect(dst_path, timeout=30)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()


def _read_reason(path):
    sidecar = path.with_suffix(".json")
    if sidecar.exists():
        try:
            meta = json.loads(sidecar.read_text(encoding="utf-8"))
            if isinstance(meta.get("reason"), str):
                return meta["reason"]
        except (OSError, ValueError):
            pass
    for tag in ("pre-restore", "manual", "auto", "scheduled"):
        if f"-{tag}-" in path.name:
            return tag
    return "unknown"


def backup_dir():
    folder = db.db_path().parent / "backups"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def _inspect(path):
    try:
        con = _connect_readonly(path)
    except sqlite3.Error as exc:
        return f"error: {exc}", {"runs": 0, "raw_quotes": 0, "clean_quotes": 0}
    try:
        integrity = con.execute("PRAGMA integrity_check").fetchone()[0]
        tables = {
            r[0]
            for r in con.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        counts = {}
        for table in ("runs", "raw_quotes", "clean_quotes"):
            counts[table] = (
                con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                if table in tables
                else 0
            )
        return integrity, counts
    except sqlite3.Error as exc:
        return f"error: {exc}", {"runs": 0, "raw_quotes": 0, "clean_quotes": 0}
    finally:
        con.close()


def _own_files(folder):
    prefix = re.escape(db.db_path().stem)
    return [p for p in folder.glob("*.db")
            if re.fullmatch(prefix + r"-\d{8}-\d{6}-(auto|manual|scheduled|pre-restore)-[a-f0-9]+\.db",p.name)]


def _prune(folder, keep, protect=None, keep_newest=None):
    if not keep or keep < 1:
        return
    files = sorted(
        _own_files(folder),
        key=lambda p: (p.stat().st_mtime_ns, p.name),
        reverse=True,
    )
    if len(files) <= keep:
        return
    pinned = {name for name in (protect, keep_newest) if name}
    kept = [p for p in files if p.name in pinned]
    rest = [p for p in files if p.name not in pinned]
    # Keep user manual backups ahead of auto / pre-restore backups when pruning.
    rest_ranked = sorted(
        rest,
        key=lambda p: (_read_reason(p) == "manual", p.stat().st_mtime_ns, p.name),
        reverse=True,
    )
    slots = max(keep - len(kept), 0)
    for old in rest_ranked[slots:]:
        old.unlink(missing_ok=True)
        old.with_suffix(".json").unlink(missing_ok=True)


def create_backup(reason="manual", keep=10, protect=None):
    folder = backup_dir()
    src_path = db.db_path()
    if not src_path.exists():
        db.init()
    stamp = source.now().strftime("%Y%m%d-%H%M%S")
    uid = uuid.uuid4().hex[:6]
    name = f"{src_path.stem}-{stamp}-{reason}-{uid}.db"
    target = folder / name
    part = folder / (name + ".part")
    src = sqlite3.connect(src_path, timeout=30)
    dst = sqlite3.connect(part, timeout=30)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    integrity, counts = _inspect(part)
    if integrity != "ok":
        part.unlink(missing_ok=True)
        raise RuntimeError(f"备份完整性校验失败: {integrity}")
    part.replace(target)
    meta = {
        "name": name,
        "created": db.stamp(),
        "reason": reason,
        "size": target.stat().st_size,
        "integrity": integrity,
        **counts,
    }
    target.with_suffix(".json").write_text(
        json.dumps(meta, ensure_ascii=False), encoding="utf-8"
    )
    _prune(folder, keep, protect=protect, keep_newest=name)
    return meta


def list_backups():
    folder = backup_dir()
    items = []
    files = sorted(
        _own_files(folder),
        key=lambda p: (p.stat().st_mtime_ns, p.name),
        reverse=True,
    )
    for path in files:
        sidecar = path.with_suffix(".json")
        if sidecar.exists():
            try:
                meta = json.loads(sidecar.read_text(encoding="utf-8"))
                meta["name"] = path.name
                meta["size"] = path.stat().st_size
                items.append(meta)
                continue
            except (OSError, ValueError):
                pass
        integrity, counts = _inspect(path)
        items.append(
            {
                "name": path.name,
                "created": "",
                "reason": "unknown",
                "size": path.stat().st_size,
                "integrity": integrity,
                **counts,
            }
        )
    return items


def _validate_schema(path):
    # Compare against the application's DDL before touching the live database.
    # Older snapshots may lack fields which db.init() explicitly migrates.
    from contextlib import closing

    with closing(_connect_readonly(path)) as src, closing(sqlite3.connect(":memory:")) as ref:
        ref.executescript(db.DDL)
        if src.execute("PRAGMA user_version").fetchone()[0] > ref.execute(
            "PRAGMA user_version"
        ).fetchone()[0]:
            raise ValueError("备份数据库版本过新")
        tables = {r[0] for r in src.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )}
        for (table,) in ref.execute("SELECT name FROM sqlite_master WHERE type='table'"):
            if table not in tables:
                # Settings were added after the initial schema.
                if table == "settings":
                    continue
                raise ValueError(f"备份缺少数据表：{table}")
            query = f"PRAGMA table_info({table})"
            columns = {r[1]: (r[2].upper(), r[5]) for r in src.execute(query)}
            optional = {name for name, _ in db.MIGRATIONS.get(table, [])}
            for _, name, kind, _, _, pk in ref.execute(query):
                if name in optional and name not in columns:
                    continue
                if columns.get(name) != (kind.upper(), pk):
                    raise ValueError(f"备份字段不兼容：{table}.{name}")


def restore_backup(name, on_restored=None):
    if not name or ".." in name or not SAFE_NAME.match(name):
        raise ValueError("无效的备份文件名")
    folder = backup_dir()
    source_file = (folder / name).resolve()
    if source_file.parent != folder.resolve():
        raise ValueError("无效的备份路径")
    if not source_file.exists():
        raise FileNotFoundError(f"找不到备份文件：{name}")
    integrity, expected = _inspect(source_file)
    if integrity != "ok":
        raise ValueError(f"备份文件已损坏：{integrity}")
    _validate_schema(source_file)
    if not name.startswith(db.db_path().stem + "-"):
        raise ValueError("不能恢复其它行情库的备份")
    target_path = db.db_path()
    pre_meta = None
    if target_path.exists():
        pre_meta = create_backup(
            reason="pre-restore", keep=20, protect=source_file.name
        )
    try:
        _copy_sqlite(source_file, target_path)
        post_integrity, actual = _inspect(target_path)
        if post_integrity != "ok" or actual != expected:
            raise RuntimeError("恢复后一致性校验失败")
        db.init()
    except Exception as exc:
        if pre_meta is not None:
            rollback_path = folder / pre_meta["name"]
            if rollback_path.exists():
                try:
                    _copy_sqlite(rollback_path, target_path)
                except Exception as rb_exc:  # noqa: BLE001 - preserve primary restore failure context
                    raise RuntimeError(
                        f"恢复失败且自动回滚失败：{exc}（回滚异常：{rb_exc}）"
                    ) from exc
        raise RuntimeError(f"恢复失败，已回滚到恢复前快照：{exc}") from exc
    if on_restored:
        on_restored()
    return {
        "name": name,
        "restored_at": db.stamp(),
        "integrity": post_integrity,
        **actual,
    }


def dictionary():
    return {
        "tables": [
            {
                "table": "jobs",
                "desc": "采集与建模任务调度记录",
                "keys": "id (PK)",
                "fields": "mode, started, finished, status, message, requested_end, run",
            },
            {
                "table": "events",
                "desc": "逐标的采集进度与异常日志",
                "keys": "job, at",
                "fields": "job, at, message",
            },
            {
                "table": "runs",
                "desc": "不可变分析快照元数据与去重指纹",
                "keys": "id (PK), fingerprint (UNIQUE)",
                "fields": "created, mode, fingerprint, quality, config, summary",
            },
            {
                "table": "instruments",
                "desc": "快照内 20 只标的 + 沪深 300 行业与跟踪映射",
                "keys": "(run, code)",
                "fields": "name, sector, kind, track, peer",
            },
            {
                "table": "raw_quotes",
                "desc": "原始日频行情投影，保留原价、复权价、来源与采集时间",
                "keys": "INDEX(run, code, day)",
                "fields": "price, volume, adj, source, fetched",
            },
            {
                "table": "clean_quotes",
                "desc": "清洗后日频行情与预计算收益率、7/30 日滚动波动率",
                "keys": "(run, code, day)",
                "fields": "price, volume, adj, source, fetched, flag, ret, vol7, vol30",
            },
            {
                "table": "metrics",
                "desc": "按行业/类型/标的/年份聚合的区间收益、波动与回撤",
                "keys": "(run, code, year)",
                "fields": "sector, kind, n, gain, vol, draw",
            },
            {
                "table": "model_runs",
                "desc": "各波动率预测模型的配置、评估误差、特征权重与启用状态",
                "keys": "(run, model)",
                "fields": "settings, scores, enabled",
            },
            {
                "table": "forecasts",
                "desc": "独立测试期逐标的、逐发起日的预测值与实际观测值",
                "keys": "(run, model, code, day)",
                "fields": "actual, prediction, target_end",
            },
            {
                "table": "settings",
                "desc": "持久化用户偏好（按用户隔离的自选标的列表与波动预警阈值）",
                "keys": "key (PK)",
                "fields": "key, value (Fernet AES-128-CBC + HMAC 密文)",
            },
        ],
        "security_tables": [
            {
                "table": "users",
                "desc": "独立账号库：本地用户与管理员/普通用户角色",
                "keys": "id (PK), username (UNIQUE)",
                "fields": "username, password_hash (Argon2id), role, active",
            },
            {
                "table": "sessions",
                "desc": "独立账号库：服务端会话令牌摘要与过期时间",
                "keys": "digest (PK)",
                "fields": "digest (SHA-256), uid, expires",
            },
            {
                "table": "audit_logs",
                "desc": "独立账号库：安全登录与管理操作审计日志（不随行情快照回滚）",
                "keys": "id (PK)",
                "fields": "at, actor, role, action, target, outcome, detail",
            },
        ],
        "indicators": [
            {
                "name": "日收益率 (ret)",
                "formula": "adj[t] / adj[t-1] - 1（后复权收盘价，缺口处不填零）",
                "unit": "库内小数 / 界面百分数 (%)",
            },
            {
                "name": "滚动年化波动率 (vol7 / vol30)",
                "formula": "连续 7 或 30 个交易日日收益样本标准差 × √252",
                "unit": "库内小数 / 界面百分数 (%)",
            },
            {
                "name": "最大回撤 (draw)",
                "formula": "max(1 - nav[t] / cummax(nav)[t])，存在交易缺口时留空",
                "unit": "正百分数 (%)",
            },
            {
                "name": "ETF 均线 (MA7 / MA30)",
                "formula": "基于完整历史后复权价计算 7/30 日均值并按窗口起点归一化至 100",
                "unit": "净值点位（起点=100）",
            },
            {
                "name": "月环比 (MoM) / 年同比 (YoY)",
                "formula": "期末价相对上一自然月末价变动（MoM）及相对一年前最近交易日变动（YoY）",
                "unit": "百分数 (%)",
            },
            {
                "name": "组合收益波动比",
                "formula": "区间年化收益与年化波动率之比（无风险利率取 0，仅作同区间横向风险调整比较）",
                "unit": "无量纲比率",
            },
            {
                "name": "未来 5 日波动率标签",
                "formula": "t+1 至 t+5 连续 5 个交易日日收益样本标准差 × √252 × 100，跨界样本剔除防泄漏",
                "unit": "波动率百分点",
            },
        ],
    }
