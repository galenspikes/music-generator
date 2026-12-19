"""The importer's endpoints (api.py), on an app of their own."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from beta.leadsheet.api import router
from musicgen.web import generator_api

app = FastAPI()
app.include_router(router)
client = TestClient(app)


def _write_chart_pdf(path):
    reportlab = pytest.importorskip("reportlab")  # noqa: F841 -- dev-only
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfgen import canvas

    c = canvas.Canvas(str(path), pagesize=letter)
    c.setFont("Helvetica-Bold", 18)
    c.drawString(72, 720, "Test Tune")
    c.setFont("Helvetica", 10)
    c.drawString(72, 700, "Tempo: 130")
    c.setFont("Helvetica-Bold", 12)
    c.drawString(72, 660, "A")
    c.setFont("Courier", 11)
    c.drawString(72, 640, "Cm7  F7  |  Bbmaj7  Ebmaj7")
    c.save()


def test_leadsheet_extract_endpoint(tmp_path):
    pdf_path = tmp_path / "chart.pdf"
    _write_chart_pdf(pdf_path)
    with open(pdf_path, "rb") as f:
        r = client.post("/api/leadsheet/extract",
                        files={"file": ("chart.pdf", f, "application/pdf")})
    assert r.status_code == 200
    body = r.json()
    assert body["chart"]["title"] == "Test Tune"
    assert body["chart"]["sections"][0]["name"] == "A"
    assert "C::min7" in body["song_yaml"]
    assert body["song_spec"]["perc_main"] == ""  # the chart's own settings, for the rack
    assert body["warnings"] == []


def test_leadsheet_extract_rejects_non_pdf():
    r = client.post("/api/leadsheet/extract",
                    files={"file": ("not-a-pdf.txt", b"hello world", "text/plain")})
    assert r.status_code == 422


def test_leadsheet_emit_endpoint():
    chart = {"title": "t", "tempo": 88,
            "sections": [{"name": "A", "measures": [["Cmaj7"]]}]}
    r = client.post("/api/leadsheet/emit", json={"chart": chart})
    assert r.status_code == 200
    assert "C::maj7" in r.json()["song_yaml"]
    assert r.json()["song_spec"]["bpm"] == 88


def test_leadsheet_emit_applies_transpose():
    chart = {"title": "t", "tempo": 120,
            "sections": [{"name": "A", "measures": [["Cmaj7"]]}]}
    r = client.post("/api/leadsheet/emit", json={"chart": chart, "transpose": 2})
    assert r.status_code == 200
    assert "D::maj7" in r.json()["song_yaml"]


def test_leadsheet_emit_rejects_unknown_chord():
    chart = {"title": "t", "sections": [{"name": "A", "measures": [["Xwibble9"]]}]}
    r = client.post("/api/leadsheet/emit", json={"chart": chart})
    assert r.status_code == 422


def test_generate_accepts_extracted_song_yaml(tmp_path):
    # The full loop: extract -> song_yaml -> the engine plays it, with
    # nothing ever written to disk.
    pdf_path = tmp_path / "chart.pdf"
    _write_chart_pdf(pdf_path)
    with open(pdf_path, "rb") as f:
        extracted = client.post(
            "/api/leadsheet/extract",
            files={"file": ("chart.pdf", f, "application/pdf")}).json()

    assert generator_api.generate({"song_yaml": extracted["song_yaml"]}).midi[:4] == b"MThd"
