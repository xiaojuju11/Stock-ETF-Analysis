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
    with TestClient(app) as c:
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
    with TestClient(app) as c:
        for fmt in ("csv", "xlsx", "docx"):
            assert c.get("/api/view", params={"export": fmt}).status_code == 422

    # Launcher port probe detects occupied port
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as srv:
        srv.bind(("127.0.0.1", 0))
        srv.listen(1)
        port = srv.getsockname()[1]
        assert launch.port_in_use(port) is True
        assert launch.ready(f"http://127.0.0.1:{port}") is False
