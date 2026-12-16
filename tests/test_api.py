import csv
from io import BytesIO, StringIO

from docx import Document
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from app import db, pipeline
from app.main import app
from app.replay import replay


def test_dashboard_exports_and_apis(tmp_path, monkeypatch):
    monkeypatch.setenv("ETF_DB", str(tmp_path / "snapshot.db"))
    monkeypatch.setenv("ETF_MODE", "manual")
    monkeypatch.setattr(pipeline, "replay", lambda: replay(150))
    with TestClient(app) as c:
        pipeline.launch("demo", False, 4)
        assert c.get("/api/state").json()["current"]["id"] == 1
        params = dict(run=1, sector="白酒", code="000858", start="2022-02-08")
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
