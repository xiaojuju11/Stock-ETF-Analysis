import csv
import socket
from io import BytesIO, StringIO

from docx import Document
from fastapi.testclient import TestClient
from openpyxl import load_workbook

import launch
from app import backup, db, exports, pipeline
from app.main import app
from app.replay import replay


def test_dashboard_exports_and_apis(tmp_path, monkeypatch):
    monkeypatch.setenv("ETF_DB", str(tmp_path / "snapshot.db"))
    monkeypatch.setenv("ETF_MODE", "manual")
    monkeypatch.setattr(pipeline, "replay", lambda: replay(150))
    with TestClient(app,base_url="https://127.0.0.1") as c:
        assert c.post("/api/setup",json={"username":"owner","password":"test-only-012"}).is_success
        pipeline.launch("demo", False, 4)
        assert c.get("/api/state").json()["current"]["id"] == 1
        params = {"run": 1, "sector": "白酒", "code": "000858", "start": "2022-02-08"}
        data = c.get("/api/view", params=params).json()
        assert len(data["records"]) == 125
        assert c.get("/api/view?start=2025-01-01&end=2024-01-01").status_code == 422

        # Excel export
        book = load_workbook(
            BytesIO(c.get("/api/view", params={**params, "export": "xlsx"}).content)
        )
        assert book.worksheets[0].max_row == 126
        assert book.worksheets[0]["B2"].value == "000858"

        # CSV export (UTF-8 BOM, leading-zero preserved, filtered rows)
        csv_res = c.get("/api/view", params={**params, "export": "csv"})
        assert csv_res.status_code == 200
        raw_bytes = csv_res.content
        assert raw_bytes.startswith(b"\xef\xbb\xbf")
        rows = list(csv.reader(StringIO(raw_bytes.decode("utf-8-sig"))))
        assert len(rows) == 126
        assert rows[1][1] == "000858"

        # DOCX report with Chinese charts and summary tables
        report = Document(
            BytesIO(c.get("/api/view", params={**params, "export": "docx"}).content)
        )
        assert len(report.inline_shapes) == 2 and len(report.tables) == 3

        # 4-model toggle rules (3 regression models, must keep at least 1 enabled)
        assert c.put("/api/models/1/岭回归", json={"enabled": False}).is_success
        assert c.put("/api/models/1/随机森林", json={"enabled": False}).is_success
        assert (
            c.put("/api/models/1/梯度提升", json={"enabled": False}).status_code == 409
        )

        # Settings persistence
        s0 = c.get("/api/settings").json()
        assert s0 == {"watch": [], "threshold": 30}
        s1 = c.put(
            "/api/settings", json={"watch": ["512690", "000858"], "threshold": 22}
        )
        assert s1.status_code == 200
        assert c.get("/api/settings").json() == {
            "watch": ["512690", "000858"],
            "threshold": 22,
        }
        assert (
            c.put("/api/settings", json={"watch": [], "threshold": 0}).status_code
            == 422
        )

        # Backups & restore
        b_list = c.get("/api/backups").json()
        assert len(b_list) >= 1
        created = c.post("/api/backups").json()
        assert created["integrity"] == "ok" and created["reason"] == "manual"
        db.set_setting("threshold", 99)
        assert c.get("/api/settings").json()["threshold"] == 99
        restored = c.post(f"/api/backups/{created['name']}/restore")
        assert restored.status_code == 200
        assert restored.json()["integrity"] == "ok"
        assert c.get("/api/settings").json()["threshold"] == 22
        assert c.post("/api/backups/invalid.txt/restore").status_code == 400

        # Data dictionary
        dic = c.get("/api/dictionary").json()
        assert len(dic["tables"]) == 10 and len(dic["indicators"]) >= 5

        # Empty start/end strings accepted (historical snapshot open regression)
        res_empty_dates = c.get(
            "/api/view", params={"run": 1, "sector": "白酒", "start": "", "end": ""}
        )
        assert res_empty_dates.status_code == 200
        assert (
            c.get("/api/view", params={"run": 1, "sector": "白酒", "start": "bad-date"})
            .status_code
            == 422
        )

        # Corrupted backup returns HTTP 400
        corrupt_path = backup.backup_dir() / "corrupt.db"
        corrupt_path.write_bytes(b"corrupted-content")
        assert c.post("/api/backups/corrupt.db/restore").status_code == 400
        assert c.post("/api/backups/.hidden.db/restore").status_code == 400

        # Lock contention returns HTTP 409 on mutating endpoints
        assert pipeline.lock.acquire(blocking=False)
        try:
            assert c.post("/api/backups").status_code == 409
            assert c.post(f"/api/backups/{created['name']}/restore").status_code == 409
            assert (
                c.put("/api/settings", json={"watch": [], "threshold": 20}).status_code
                == 409
            )
            assert (
                c.put("/api/models/1/岭回归", json={"enabled": True}).status_code == 409
            )
        finally:
            pipeline.lock.release()


def test_empty_export_guards_and_launcher_port_probe(tmp_path, monkeypatch):
    monkeypatch.setenv("ETF_DB", str(tmp_path / "empty_export.db"))
    monkeypatch.setenv("ETF_MODE", "manual")
    empty_view = {
        "info": {
            "id": 1,
            "mode": "demo",
            "created": "2026-01-01",
            "fingerprint": "fp",
            "quality": {
                "input": 0,
                "clean": 0,
                "duplicates": 0,
                "invalid": 0,
                "conflict": 0,
            },
            "summary": {"test_start": "2026-01-01", "test_end": "2026-01-02"},
        },
        "sector": "银行",
        "meta": [],
        "requested": ["2026-01-01", "2026-01-02"],
        "filter_code": "",
        "filter_kind": "",
        "comparison": {"days": [], "metrics": [], "nav": {}, "draw": {}},
        "findings": [],
        "cross": None,
        "seasons": [],
        "models": [],
        "predictions": [],
        "basket": {},
        "records": [],
    }
    # Direct export helpers must not crash with IndexError on empty days/findings
    assert len(exports.workbook(empty_view)) > 0
    assert len(exports.report(empty_view)) > 0

    # API rejects empty csv/xlsx/docx exports with 422
    monkeypatch.setattr("app.main.view", lambda *args, **kwargs: empty_view)
    with TestClient(app,base_url="https://127.0.0.1") as c:
        assert c.post("/api/setup",json={"username":"owner","password":"test-only-012"}).is_success
        for fmt in ("csv", "xlsx", "docx"):
            assert c.get("/api/view", params={"export": fmt}).status_code == 422

    # Launcher port probe detects occupied port
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as srv:
        srv.bind(("127.0.0.1", 0))
        srv.listen(1)
        port = srv.getsockname()[1]
        assert launch.port_in_use(port) is True
        assert launch.ready(f"http://127.0.0.1:{port}") is False


def test_optional_features_rbac_crypto_models_audit_compare(tmp_path, monkeypatch):
    from datetime import datetime
    from zoneinfo import ZoneInfo

    from app import auth, security

    monkeypatch.setenv("ETF_DB", str(tmp_path / "opt.db"))
    monkeypatch.setenv("ETF_MODE", "manual")
    monkeypatch.setattr(pipeline, "replay", lambda: replay(150))

    # Plain HTTP is rejected
    with TestClient(app, base_url="http://127.0.0.1") as plain:
        assert plain.get("/api/session").status_code == 400

    with TestClient(app, base_url="https://127.0.0.1") as c:
        # Unauthenticated access blocked
        assert c.get("/api/session").json()["setup"] is True
        assert c.get("/api/state").status_code == 401
        assert c.get("/api/users").status_code == 401
        assert c.get("/api/audit").status_code == 401

        # Setup initial admin account & verify security headers
        res_setup = c.post(
            "/api/setup", json={"username": "admin1", "password": "strong-password-1"}
        )
        assert res_setup.status_code == 200
        assert res_setup.json()["role"] == "admin"
        assert res_setup.headers["x-frame-options"] == "DENY"
        assert res_setup.headers["x-content-type-options"] == "nosniff"
        assert res_setup.headers["cache-control"] == "no-store"

        # Publish two snapshots (different trees) for compare & model registration
        pipeline.launch("demo", False, 12)
        pipeline.launch("demo", False, 16)
        runs = c.get("/api/state").json()["runs"]
        assert len(runs) == 2
        cmp_res = c.get(f"/api/compare?before={runs[1]['id']}&after={runs[0]['id']}")
        assert cmp_res.status_code == 200
        assert cmp_res.json()["same"] > 0 and cmp_res.json()["added"] == 0

        # Register a new ExtraTrees model version on snapshot #1
        reg = c.post("/api/models/1", json={"algorithm": "极端随机树", "trees": 16})
        assert reg.status_code == 200
        assert reg.json()["model"] == "极端随机树 v1"
        view_models = c.get("/api/view?run=1&sector=银行").json()["models"]
        registered = next(m for m in view_models if m["model"] == "极端随机树 v1")
        assert registered["trees"] == 16 and registered["scores"]["test"]["n"] > 0

        # Scheduled backup runs after 20:00 and deduplicates same day
        monkeypatch.setattr(
            pipeline.source,
            "now",
            lambda: datetime(2026, 12, 28, 21, 5, tzinfo=ZoneInfo("Asia/Shanghai")),
        )
        sb = pipeline.scheduled_backup()
        assert sb is not None and sb["reason"] == "scheduled"
        assert pipeline.scheduled_backup() is None

        # Create a regular user & verify RBAC separation
        created_u = c.post(
            "/api/users",
            json={"username": "analyst", "password": "user-password-1", "role": "user"},
        )
        assert created_u.status_code == 200
        uid = created_u.json()["id"]

        # Admin saves encrypted settings & verifies ciphertext on disk
        assert c.put(
            "/api/settings", json={"watch": ["512800", "600036"], "threshold": 25}
        ).status_code == 200
        raw_settings = db.query("SELECT key,value FROM settings")
        assert raw_settings and all(r["value"].startswith("enc:") for r in raw_settings)

        # Dictionary includes security_tables while keeping 10 market tables
        dic = c.get("/api/dictionary").json()
        assert len(dic["tables"]) == 10
        assert len(dic["security_tables"]) == 3

        # Security status exposes metadata without leaking keys
        sec = c.get("/api/security-status").json()
        assert sec["settings_encryption"]["encrypted"] == len(raw_settings)
        assert sec["auth"]["password_hash"] == "Argon2id"
        assert "private_key" not in str(sec)

        # TLS cert generation & non-secret metadata
        cert, key = security.tls_files(db.db_path())
        assert cert.exists() and key.exists()
        assert security.tls_info(db.db_path())["exists"] is True

        # Switch to regular user
        assert c.post("/api/logout").status_code == 200
        assert (
            c.post(
                "/api/login",
                json={"username": "analyst", "password": "user-password-1"},
            ).status_code
            == 200
        )
        # User preferences are isolated from admin
        assert c.get("/api/settings").json() == {"watch": [], "threshold": 30}
        assert c.put(
            "/api/settings", json={"watch": ["512690"], "threshold": 28}
        ).status_code == 200
        wl = c.get("/api/watchlist?run=1").json()
        assert len(wl["items"]) == 1 and wl["items"][0]["code"] == "512690"
        assert wl["items"][0]["name"] == "酒ETF"

        # Regular user forbidden from admin endpoints
        assert c.post("/api/collect/demo").status_code == 403
        assert (
            c.post("/api/models/1", json={"algorithm": "随机森林", "trees": 16}).status_code
            == 403
        )
        assert c.put("/api/models/1/岭回归", json={"enabled": False}).status_code == 403
        assert c.get("/api/backups").status_code == 403
        assert c.post("/api/backups").status_code == 403
        assert c.get("/api/users").status_code == 403
        assert c.get("/api/audit").status_code == 403

        # Regular user can change own password
        assert (
            c.post(
                "/api/password",
                json={
                    "current_password": "wrong-password",
                    "new_password": "new-user-pass-2",
                },
            ).status_code
            == 401
        )
        assert (
            c.post(
                "/api/password",
                json={
                    "current_password": "user-password-1",
                    "new_password": "new-user-pass-2",
                },
            ).status_code
            == 200
        )
        assert c.post("/api/logout").status_code == 200
        assert (
            c.post(
                "/api/login",
                json={"username": "analyst", "password": "user-password-1"},
            ).status_code
            == 401
        )
        assert (
            c.post(
                "/api/login",
                json={"username": "analyst", "password": "new-user-pass-2"},
            ).status_code
            == 200
        )

        # Back to admin: disable user, check audit log & restore doesn't erase accounts/audit
        assert c.post("/api/logout").status_code == 200
        assert (
            c.post(
                "/api/login",
                json={"username": "admin1", "password": "strong-password-1"},
            ).status_code
            == 200
        )
        assert (
            c.put(f"/api/users/{uid}", json={"role": "user", "active": False}).status_code
            == 200
        )
        audit_rows = c.get("/api/audit?limit=100").json()
        actions = {r["action"] for r in audit_rows}
        assert {
            "初始化管理员",
            "创建用户",
            "注册模型",
            "定时备份",
            "更新偏好",
            "修改密码",
            "变更权限",
        }.issubset(actions)
        assert "strong-password-1" not in str(audit_rows)
        assert "new-user-pass-2" not in str(audit_rows)
        assert len(c.get("/api/audit?action=注册模型").json()) == 1
        # Independent accounts.db remains intact after restoring market backup
        restored = c.post(f"/api/backups/{sb['name']}/restore")
        assert restored.status_code == 200
        assert len(c.get("/api/users").json()) == 2
        assert any(r["action"] == "恢复备份" for r in c.get("/api/audit?limit=100").json())
        # Verify admin session itself stayed valid
        assert auth.list_audit(limit=5)


def test_dynamic_industry_pool_and_symbol_lookup(tmp_path, monkeypatch):
    import pandas as pd

    from app import source

    monkeypatch.setenv("ETF_DB", str(tmp_path / "dyn.db"))
    monkeypatch.setenv("ETF_MODE", "manual")
    monkeypatch.setattr(pipeline, "replay", lambda: replay(150))

    with TestClient(app, base_url="https://127.0.0.1") as c:
        assert c.post(
            "/api/setup", json={"username": "admin1", "password": "strong-password-1"}
        ).is_success
        assert pipeline.launch("demo", False, 8) is not None
        assert c.post(
            "/api/users",
            json={"username": "viewer", "password": "user-password-1", "role": "user"},
        ).is_success

        # Default 5 built-in groups
        g0 = c.get("/api/groups").json()["groups"]
        assert len(g0) == 5 and all(g["builtin"] for g in g0)

        payload = {
            "sector": "券商",
            "track": "中证全指证券公司",
            "etf": {"code": "512880", "name": "证券ETF"},
            "stocks": [
                {"code": "600030", "name": "中信证券"},
                {"code": "300059", "name": "东方财富"},
                {"code": "601688", "name": "华泰证券"},
            ],
        }
        # Validation guards
        assert c.post("/api/groups", json={**payload, "sector": "银行"}).status_code == 422
        assert (
            c.post(
                "/api/groups",
                json={**payload, "etf": {"code": "bad", "name": "证券ETF"}},
            ).status_code
            == 422
        )
        # Create custom group (stored encrypted in settings!)
        res_add = c.post("/api/groups", json=payload)
        assert res_add.status_code == 200
        assert len(res_add.json()["groups"]) == 6
        raw_cg = db.query("SELECT value FROM settings WHERE key='custom_groups'")[0]["value"]
        assert raw_cg.startswith("enc:")

        # Cannot delete built-in sector
        assert c.delete("/api/groups/银行").status_code == 400

        # Active meta includes the new custom sector (25 total: 6*4 + 000300)
        am = pipeline.active_meta()
        assert len(am) == 25 and "券商" in set(am.sector)

        # Watchlist & settings accept custom sector codes
        assert (
            c.put("/api/settings", json={"watch": ["512880", "600036"], "threshold": 25}).status_code
            == 200
        )

        # Local snapshot quick lookup works offline with zero network calls
        lk_local = c.get("/api/lookup?code=600036&compare=512800&days=365")
        assert lk_local.status_code == 200
        body = lk_local.json()
        assert body["primary"]["origin"].startswith("本地快照")
        assert body["compare"]["code"] == "512800"
        assert len(body["days"]) > 10 and body["spread"] is not None

        # Invalid lookup code rejected
        assert c.get("/api/lookup?code=abc").status_code == 422

        # External lookup mocks source.fetch cleanly
        dates = pd.bdate_range("2025-11-01", periods=30).strftime("%Y-%m-%d")
        fake_df = pd.DataFrame(
            {
                "day": dates,
                "price": [4.0 + i * 0.02 for i in range(30)],
                "adj": [4.0 + i * 0.02 for i in range(30)],
                "volume": [100000.0] * 30,
                "code": ["510300"] * 30,
                "source": ["模拟外部接口"] * 30,
                "fetched": ["2026-12-28T15:00:00+08:00"] * 30,
            }
        )
        monkeypatch.setattr(source, "fetch", lambda *_: fake_df)
        lk_ext = c.get("/api/lookup?code=510300&days=730")
        assert lk_ext.status_code == 200
        assert "在线快查" in lk_ext.json()["primary"]["origin"]
        assert lk_ext.json()["primary"]["metrics"]["count"] == 30

        # Regular user can view groups & use lookup, but gets 403 on mutations
        assert c.post("/api/logout").status_code == 200
        assert (
            c.post(
                "/api/login", json={"username": "viewer", "password": "user-password-1"}
            ).status_code
            == 200
        )
        assert c.get("/api/groups").status_code == 200
        assert c.get("/api/lookup?code=600036&days=365").status_code == 200
        assert c.post("/api/groups", json={**payload, "sector": "军工"}).status_code == 403
        assert c.delete("/api/groups/券商").status_code == 403

        # Admin deletes custom group and verifies audit entries
        assert c.post("/api/logout").status_code == 200
        assert (
            c.post(
                "/api/login", json={"username": "admin1", "password": "strong-password-1"}
            ).status_code
            == 200
        )
        res_del = c.delete("/api/groups/券商")
        assert res_del.status_code == 200 and len(res_del.json()["groups"]) == 5
        actions = {r["action"] for r in c.get("/api/audit?limit=100").json()}
        assert {"新增研究行业", "删除研究行业"}.issubset(actions)
