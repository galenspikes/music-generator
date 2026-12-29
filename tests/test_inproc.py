"""webapp/backend/inproc.py: the browser build's transport. It finds the call in
app.ROUTES by method and address, checks the body's fields and answers in JSON, with
user data on a per-device directory. Runs natively here; the same module runs in the
Pyodide worker."""

import base64
import io
import json
import pathlib
import sys

import mido
import pytest

BACKEND = pathlib.Path(__file__).resolve().parents[1] / "webapp" / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

import inproc  # noqa: E402
from musicgen.web import storage  # noqa: E402


@pytest.fixture
def browser(monkeypatch, tmp_path):
    """inproc as the worker sets it up: user data in a directory of its own.
    monkeypatch restores the storage paths afterwards."""
    for name in ("PRESETS_DIR", "USER_SONGS_DIR"):
        monkeypatch.setattr(storage, name, getattr(storage, name))
    inproc.configure_storage(tmp_path / "data")
    return tmp_path / "data"


def call(method, path, payload=None, body=b""):
    if payload is not None:
        body = json.dumps(payload).encode()
    status, hdrs, out = inproc.handle(method, path, body)
    return status, dict(hdrs), out


def detail(reply):
    return json.loads(reply[2])["detail"]


def test_get_and_post_round_trip(browser):
    status, hdrs, body = call("GET", "/api/health")
    assert status == 200 and hdrs["content-type"] == "application/json"
    assert json.loads(body) == {"ok": True}
    status, _, body = call("POST", "/api/generate",
                           {"spec": {"vamp": "C::maj7", "seconds": 2}})
    assert status == 200
    mid = mido.MidiFile(file=io.BytesIO(base64.b64decode(json.loads(body)["midi"])))
    assert mid.length == pytest.approx(2.0)


def test_errors_keep_the_structured_envelope(browser):
    reply = call("POST", "/api/generate", {"spec": {"keys": "Q::zz"}})
    assert reply[0] == 422
    assert detail(reply)["error_type"] == "invalid_chord"
    assert call("GET", "/api/songs/no-such-song")[0] == 404


def test_an_unknown_address_or_method_says_so(browser):
    assert (call("GET", "/api/nothing")[0], detail(call("GET", "/api/nothing"))) == (404, "Not Found")
    assert call("GET", "/api/songs/a/b/c")[0] == 404  # {name} is one part of the path
    reply = call("DELETE", "/api/songs")
    assert (reply[0], detail(reply)) == (405, "Method Not Allowed")


def test_a_body_that_does_not_fit_names_what_is_wrong(browser):
    def answer(**kwargs):
        reply = call("POST", "/api/generate", **kwargs)
        return reply[0], detail(reply)
    assert answer(payload={}) == (422, "spec is missing")
    assert answer(payload={"spec": "C::maj7"}) == (422, "spec must be an object")
    assert answer(body=b"{spec") == (422, "The request's body must be a JSON object")
    assert answer(payload=["spec"]) == (422, "The request's body must be a JSON object")
    reply = call("POST", "/api/songs", {"song": {"title": "T", "sections": [{"keys": "C"}]},
                                        "replace": 3})
    assert (reply[0], detail(reply)) == (422, "replace must be text or null")


def test_fields_with_defaults_can_be_left_out_and_others_are_ignored(browser):
    assert json.loads(call("POST", "/api/parse-keys", {})[2])["ok"] is True
    assert json.loads(call("POST", "/api/parse-keys", {"keys": "C", "mode": "x"})[2])["total"] == 1


def test_a_name_in_the_url_is_decoded(browser):
    # as a web server does before the app sees it
    url = "/api/presets/My%20Groove"
    assert call("POST", url, {"spec": {"keys": "C::maj7"}})[0] == 200
    saved = json.loads((browser / "presets" / "my-groove.json").read_text())
    assert saved["title"] == "My Groove"
    assert call("GET", url)[0] == 200


def test_a_path_name_takes_the_rest_of_the_path(browser):
    status, _, body = call("GET", "/api/docs/tutorials/command-line-1-first-groove")
    assert status == 200
    assert json.loads(body)["slug"] == "tutorials/command-line-1-first-groove"


def test_user_data_lives_in_the_storage_dir(browser):
    assert json.loads(call("GET", "/api/presets")[2])["presets"] == []
    call("POST", "/api/presets/my-groove", {"spec": {"keys": "C::maj7"}})
    assert (browser / "presets" / "my-groove.json").exists()
    call("POST", "/api/songs/my-song", {"song": {"title": "Mine", "bpm": 100,
         "sections": [{"name": "A", "beats": 8, "keys": "C::maj7"}]}})
    assert (browser / "songs" / "my-song.yml").exists()
    names = [s["name"] for s in json.loads(call("GET", "/api/songs")[2])["songs"]]
    assert "my-song" in names


def test_requests_that_save_are_known():
    # A new call has to go in one of these lists. If it saves and
    # saves_user_data misses it, the browser build loses what it saved.
    saving = {("POST", "/api/presets/{name}"), ("DELETE", "/api/presets/{name}"),
              ("POST", "/api/songs/{name}"), ("POST", "/api/songs"), ("POST", "/api/presets")}
    not_saving = {("POST", p) for p in (
        "/api/parse-keys", "/api/parse-perc", "/api/generate", "/api/song/open",
        "/api/song/emit", "/api/song/export")}
    routes = {(method, path) for method, path, _fn in inproc.backend.ROUTES}
    assert {r for r in routes if r[0] != "GET"} == saving | not_saving
    assert {r for r in routes if inproc.saves_user_data(*r)} == saving
