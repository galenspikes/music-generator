"""webapp/backend/inproc.py — the browser build's transport: the FastAPI app
driven in-process, sync endpoints inline (no threads, as under Pyodide), user
data on a per-device directory. Runs natively here; the same module runs in
the Pyodide worker."""

import asyncio
import base64
import io
import json
import pathlib
import sys

import mido
import pytest

pytest.importorskip("fastapi")

BACKEND = pathlib.Path(__file__).resolve().parents[1] / "webapp" / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

import fastapi.dependencies.utils  # noqa: E402
import fastapi.routing  # noqa: E402
import starlette.concurrency  # noqa: E402

import inproc  # noqa: E402
from musicgen.web import storage  # noqa: E402


@pytest.fixture
def browser(monkeypatch, tmp_path):
    """inproc as the worker sets it up: inline threadpool + tmp storage.
    monkeypatch restores the patched globals afterwards."""
    for module in (starlette.concurrency, fastapi.routing, fastapi.dependencies.utils):
        if hasattr(module, "run_in_threadpool"):
            monkeypatch.setattr(module, "run_in_threadpool", module.run_in_threadpool)
    for name in ("PRESETS_DIR", "USER_SONGS_DIR"):
        monkeypatch.setattr(storage, name, getattr(storage, name))
    inproc.use_inline_threadpool()
    inproc.configure_storage(tmp_path / "data")
    return tmp_path / "data"


def call(method, path, payload=None, query="", headers=None, body=None):
    if payload is not None:
        body = json.dumps(payload).encode()
        headers = [("Content-Type", "application/json")]
    status, hdrs, out = asyncio.run(
        inproc.handle(method, path, query, headers or [], body or b""))
    return status, dict(hdrs), out


def test_get_and_post_round_trip(browser):
    status, hdrs, body = call("GET", "/api/health")
    assert status == 200 and hdrs["content-type"] == "application/json"
    status, _, body = call("POST", "/api/generate",
                           {"spec": {"vamp": "C::maj7", "seconds": 2}})
    assert status == 200
    mid = mido.MidiFile(file=io.BytesIO(base64.b64decode(json.loads(body)["midi"])))
    assert mid.length == pytest.approx(2.0)


def test_errors_keep_the_structured_envelope(browser):
    status, _, body = call("POST", "/api/generate", {"spec": {"keys": "Q::zz"}})
    assert status == 422
    assert json.loads(body)["detail"]["error_type"] == "invalid_chord"
    assert call("GET", "/api/songs/no-such-song")[0] == 404


def test_binary_response(browser):
    status, hdrs, body = call("POST", "/api/audio",
                              {"spec": {"vamp": "C::maj7", "seconds": 1}})
    assert status == 200 and hdrs["content-type"] == "audio/wav"
    assert body[:4] == b"RIFF"


def test_query_string_reaches_the_endpoint(browser, monkeypatch):
    # No app.py endpoint takes query parameters today; drive a stand-in app
    # so the transport's query-string handling stays covered.
    from types import SimpleNamespace

    from fastapi import FastAPI
    mini = FastAPI()

    @mini.get("/api/echo")
    def echo(q: str = "", n: int = 0) -> dict:
        return {"q": q, "n": n}

    monkeypatch.setattr(inproc, "backend", SimpleNamespace(app=mini))
    _, _, body = call("GET", "/api/echo", query="q=a%20b&n=3")
    assert json.loads(body) == {"q": "a b", "n": 3}


def test_a_name_in_the_url_is_decoded(browser):
    # as a web server does before the app sees it
    url = "/api/presets/My%20Groove"
    assert call("POST", url, {"spec": {"keys": "C::maj7"}})[0] == 200
    saved = json.loads((browser / "presets" / "my-groove.json").read_text())
    assert saved["title"] == "My Groove"
    assert call("GET", url)[0] == 200


def test_user_data_lives_in_the_storage_dir(browser):
    seeds = {p.name for p in (BACKEND.parents[1] / "presets" / "user").glob("*.json")}
    assert {p.name for p in (browser / "presets").glob("*.json")} == seeds
    call("POST", "/api/presets/my-groove", {"spec": {"keys": "C::maj7"}})
    assert (browser / "presets" / "my-groove.json").exists()
    call("POST", "/api/songs/my-song", {"song": {"title": "Mine", "bpm": 100,
         "sections": [{"name": "A", "bars": 2, "keys": "C::maj7"}]}})
    assert (browser / "songs" / "my-song.yml").exists()
    names = [s["name"] for s in json.loads(call("GET", "/api/songs")[2])["songs"]]
    assert "my-song" in names and "kiss" in names


def test_requests_that_save_are_known():
    # A new endpoint has to go in one of these lists. If it saves and
    # saves_user_data misses it, the browser build loses what it saved.
    saving = {("POST", "/api/presets/{name}"), ("DELETE", "/api/presets/{name}"),
              ("POST", "/api/songs/{name}"), ("POST", "/api/songs"), ("POST", "/api/presets")}
    not_saving = {("POST", p) for p in (
        "/api/validate", "/api/parse-keys", "/api/parse-perc", "/api/audio",
        "/api/generate", "/api/generate-song", "/api/leadsheet/extract",
        "/api/leadsheet/emit", "/api/song/open", "/api/song/emit")}
    reading = {"GET", "HEAD"}
    routes = {(method, path) for path, methods in inproc.backend.app.openapi()["paths"].items()
              for method in map(str.upper, methods)}
    assert {r for r in routes if r[0] not in reading} == saving | not_saving
    assert {r for r in routes if inproc.saves_user_data(*r)} == saving


def test_seeding_happens_once(browser):
    seeded = sorted((browser / "presets").glob("*.json"))
    if not seeded:
        pytest.skip("no bundled presets to seed")
    seeded[0].unlink()                       # the user deletes a seed preset
    inproc.configure_storage(browser)        # next boot
    assert not seeded[0].exists()            # ...and it stays deleted


def test_multipart_upload(browser):
    pytest.importorskip("reportlab")
    from test_leadsheet_extract import _write_chart_pdf
    pdf = browser.parent / "chart.pdf"
    _write_chart_pdf(pdf)
    boundary = "----inproc"
    body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; "
            f"filename=\"chart.pdf\"\r\nContent-Type: application/pdf\r\n\r\n").encode() \
        + pdf.read_bytes() + f"\r\n--{boundary}--\r\n".encode()
    status, _, out = call("POST", "/api/leadsheet/extract", headers=[
        ("Content-Type", f"multipart/form-data; boundary={boundary}")], body=body)
    assert status == 200, out
    assert json.loads(out)["chart"]["sections"]
