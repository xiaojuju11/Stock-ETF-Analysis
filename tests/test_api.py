from io import BytesIO

from docx import Document
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from app import pipeline
from app.main import app
from app.replay import replay


def test_dashboard_exports(tmp_path, monkeypatch):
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
        book = load_workbook(
            BytesIO(c.get("/api/view", params={**params, "export": "xlsx"}).content)
        )
        assert book.worksheets[0].max_row == 126
        assert book.worksheets[0]["B2"].value == "000858"
        report = Document(
            BytesIO(c.get("/api/view", params={**params, "export": "docx"}).content)
        )
        assert len(report.inline_shapes) == 2 and len(report.tables) == 2
        assert c.put("/api/models/1/岭回归", json={"enabled": False}).is_success
        assert (
            c.put("/api/models/1/随机森林", json={"enabled": False}).status_code == 409
        )
