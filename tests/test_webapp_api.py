"""The web instrument's calls to the engine (webapp/backend/app.py), made as the
browser build's worker makes them: through inproc.handle, by method and address.
"""

import base64
import io
import json
import pathlib
import re
import sys

import mido
import pytest

BACKEND = pathlib.Path(__file__).resolve().parents[1] / "webapp" / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))
import inproc  # noqa: E402

from musicgen import arrangement as A  # noqa: E402
from musicgen import ground  # noqa: E402


class Reply:
    def __init__(self, status, body):
        self.status_code, self.text = status, body.decode()

    def json(self):
        return json.loads(self.text)


class Client:
    """What the page's fetch("/api/...") reaches, called directly."""

    def request(self, method, path, json_body=None):
        body = json.dumps(json_body).encode() if json_body is not None else b""
        status, _headers, out = inproc.handle(method, path, body)
        return Reply(status, out)

    def get(self, path):
        return self.request("GET", path)

    def post(self, path, json=None):
        return self.request("POST", path, json)

    def delete(self, path):
        return self.request("DELETE", path)


client = Client()


def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json() == {"ok": True}


def test_schema_endpoint():
    r = client.get("/api/schema")
    assert r.status_code == 200
    params = r.json()["params"]
    assert len(params) > 30
    assert all({"name", "kind", "control", "group"} <= set(p) for p in params)


def test_the_schema_says_where_new_things_start():
    starts = client.get("/api/schema").json()["starts"]
    assert starts == {"groove": ground.new_groove(), "song": ground.blank_song()}


def test_vocab_endpoint():
    r = client.get("/api/vocab")
    body = r.json()
    assert r.status_code == 200
    assert len(body["recipes"]) > 0
    assert len(body["drums"]) > 0
    assert len(body["instruments"]) > 0


def test_vocab_sends_what_the_drum_editor_would_otherwise_copy():
    # The step grid's lengths and the drum field's suggestions come from the
    # engine, not from copies in the page.
    from musicgen.notes import DUR_MAP
    from musicgen.percussion.drum_map import DEFAULT_PERC_LIB, read_library
    body = client.get("/api/vocab").json()
    assert body["lengths"] == DUR_MAP
    groups = read_library(DEFAULT_PERC_LIB)["groups"]
    assert {g["name"]: (g["main"], g["interrupters"]) for g in body["grooves"]} == {
        name: (g["main"], g["interrupters"]) for name, g in groups.items()}



def test_vocab_sends_the_feels_as_the_rack_sets_them():
    # The Song tab offers these, and the rack's feel buttons set what they set:
    # every control any feel names, so one feel undoes another.
    feels = client.get("/api/vocab").json()["feels"]
    assert list(feels) == ["tight", "laidback", "swing", "funk"]  # in the order they're written
    assert feels["tight"] == {"swing": 0, "perc_ghost_rate": 0, "perc_pocket": None,
                              "bass_lock_kick": False}
    assert feels["funk"] == {"swing": 0.225, "perc_ghost_rate": 0.22,
                             "perc_pocket": "c:0.015,d:0.015", "bass_lock_kick": True}


def test_vocab_sends_where_each_part_starts_in_the_mix():
    # The mixer's grey numbers are where a take puts each part, from the engine.
    from musicgen.midiout import VOICE_PAN_POS, starting_mix
    mix = client.get("/api/vocab").json()["mix"]
    assert mix["parts"] == ["soprano", "alto", "tenor", "bass", "lead", "drums"]
    assert mix["sends"] == ["vol", "pan", "reverb", "chorus"]
    assert mix["start"] == starting_mix(0.0)
    assert mix["start"]["drums"] == {"vol": 118, "pan": 64, "reverb": 0, "chorus": 0}
    assert mix["pan_positions"] == VOICE_PAN_POS


def test_vocab_endpoint_instrument_catalog():
    # Thread D: the full, family-grouped GM catalog for the instrument picker,
    # alongside (not replacing) the short curated alias list.
    r = client.get("/api/vocab")
    body = r.json()
    catalog = body["instrument_catalog"]
    assert len(catalog) == 128
    assert all({"program", "name", "family"} <= set(e) for e in catalog)
    families = {e["family"] for e in catalog}
    assert "Piano" in families and "Bass" in families and "Strings" in families


def test_generate_endpoint_returns_midi():
    r = client.post("/api/generate", json={"spec": {
        "keys": "C::maj7, A::min9, G::13", "seconds": 8}})
    assert r.status_code == 200
    body = r.json()
    data = base64.b64decode(body["midi"])
    assert data[:4] == b"MThd"
    assert body["mode"] == "progression"
    assert body["tracks"]
    parsed = mido.MidiFile(file=io.BytesIO(data))
    notes = [m for tr in parsed.tracks for m in tr
             if m.type == "note_on" and m.velocity > 0]
    assert notes


def test_generate_endpoint_bad_input_is_422():
    r = client.post("/api/generate", json={"spec": {
        "keys": "C::not_a_recipe"}})
    assert r.status_code == 422


def test_generate_endpoint_error_is_structured():
    r = client.post("/api/generate", json={"spec": {
        "keys": "ZZ::maj7"}})
    assert r.status_code == 422
    detail = r.json()["detail"]
    # structured object, not a bare string, so the UI can show an actionable hint
    assert isinstance(detail, dict)
    assert detail["error_type"] == "invalid_chord"
    assert detail["code"] == "ERR_CHORD_001"
    assert detail["message"]
    assert detail["suggestion"]


def test_parse_keys_endpoint():
    r = client.post("/api/parse-keys",
                    json={"keys": "[A, G]*16, C::maj7", "mode": "ostinato"})
    body = r.json()
    assert body["ok"] is True
    assert body["total"] == 33
    assert any(s["type"] == "group" for s in body["segments"])


def test_parse_perc_endpoint():
    drums = client.post("/api/parse-perc",
                        json={"pattern": "qb, eg", "kind": "drums"})
    assert drums.json()["ok"] is True
    chord = client.post("/api/parse-perc",
                        json={"pattern": "ec, er", "kind": "chord"})
    assert chord.json()["tokens"][0]["hits"] == ["chord"]


def test_the_docs_tab_lists_the_instruments_pages_starting_with_the_tutorial():
    sections = client.get("/api/docs").json()["sections"]
    assert [s["section"] for s in sections] == ["Start", "How to", "Look it up", "Why"]
    slugs = [d["slug"] for s in sections for d in s["docs"]]
    assert slugs[0] == "tutorials/instrument-1-leave-home"
    assert len(slugs) == len(set(slugs)) <= 16
    docs = BACKEND.parents[1] / "docs"
    assert [slug for slug in slugs if not (docs / f"{slug}.md").is_file()] == []
    # What's for the command line or for developers is on the docs site instead.
    assert [slug for slug in slugs if re.search(r"command-line|architecture|decisions|set-up|cli-|index", slug)] == []
    assert "reference/chord-recipes" in slugs  # shown as the recipe browser


def _nav_pages(entry):
    if isinstance(entry, str):
        yield entry
    for child in entry.values() if isinstance(entry, dict) else entry if isinstance(entry, list) else ():
        yield from _nav_pages(child)


def test_the_docs_site_has_every_page_and_the_docs_tab_opens_any():
    """Every page under docs/ is on the docs site, and nothing else is: plans and working
    notes aren't in the repository. The Docs tab lists some, and opens any a link leads to."""
    import subprocess

    import yaml

    repo = BACKEND.parents[1]
    nav = yaml.safe_load((repo / "mkdocs.yml").read_text(encoding="utf-8"))["nav"]
    on_site = {page.removesuffix(".md") for page in _nav_pages(nav)}
    tracked = subprocess.run(["git", "ls-files", "docs/*.md"], cwd=repo, check=True,
                             capture_output=True, text=True).stdout.split()
    assert on_site == {path.removeprefix("docs/").removesuffix(".md") for path in tracked}
    sections = {page.split("/")[0] for page in on_site if "/" in page}
    assert sections == {"tutorials", "how-to", "reference", "explanation", "about"}
    opens = {page for page in on_site - {"reference/chord-recipes"}  # that one is the recipe browser
             if client.get(f"/api/docs/{page}").status_code == 200}
    assert opens == on_site - {"reference/chord-recipes"}


def test_the_docs_tab_gets_a_page_without_its_description():
    """A page's description, at its top for search results, would show in the tab as a heading."""
    slugs = [doc["slug"] for section in client.get("/api/docs").json()["sections"] for doc in section["docs"]]
    found = {slug: client.get(f"/api/docs/{slug}").json()["content"]
             for slug in slugs if slug != "reference/chord-recipes"}  # the recipe browser
    assert [slug for slug, text in found.items() if text.startswith("---") or "\ndescription:" in text] == []


def test_docs_fetch_nested_doc():
    r = client.get("/api/docs/tutorials/command-line-1-first-groove")
    assert r.status_code == 200
    body = r.json()
    assert body["slug"] == "tutorials/command-line-1-first-groove"
    assert body["title"]
    assert "# " in body["content"]


def test_docs_rejects_path_traversal_and_excluded():
    assert client.get("/api/docs/../../CLAUDE").status_code == 404
    assert client.get("/api/docs/reference/chord-recipes").status_code == 404
    assert client.get("/api/docs/does/not/exist").status_code == 404


def test_recipes_endpoint():
    r = client.get("/api/recipes")
    assert r.status_code == 200
    recipes = r.json()["recipes"]
    assert len(recipes) > 0
    maj = next(x for x in recipes if x["name"] == "maj")
    assert maj["intervals"] == [0, 4, 7]
    assert maj["category"]


# --- presets (Thread B) ---------------------------------------------------------

@pytest.fixture
def presets_dir(tmp_path, monkeypatch):
    from musicgen.web import storage
    d = tmp_path / "presets" / "user"
    monkeypatch.setattr(storage, "PRESETS_DIR", d)
    return d


def test_preset_save_load_delete_roundtrip(presets_dir):
    r = client.post("/api/presets/My Groove",
                    json={"spec": {"keys": "C::maj7"}, "title": "My Groove"})
    assert r.status_code == 200

    names = {p["name"] for p in client.get("/api/presets").json()["presets"]}
    assert "my-groove" in names

    r = client.get("/api/presets/My Groove")
    assert r.status_code == 200
    assert r.json()["spec"] == {"keys": "C::maj7"}

    r = client.delete("/api/presets/My Groove")
    assert r.status_code == 200
    assert client.get("/api/presets/My Groove").status_code == 404


def test_saving_under_a_taken_title_says_what_has_it(presets_dir, tmp_path, monkeypatch):
    from musicgen.web import storage
    monkeypatch.setattr(storage, "USER_SONGS_DIR", tmp_path / "songs")
    song = {"title": "Twice", "sections": [{"name": "A", "keys": "C"}]}
    for url, body in (("/api/presets", {"title": "Twice", "spec": {"keys": "C"}}),
                      ("/api/songs", {"song": song})):
        assert client.post(url, json=body).json()["name"] == "twice"
        r = client.post(url, json=body)
        assert r.status_code == 409
        assert (r.json()["detail"]["error_type"], r.json()["detail"]["name"]) == (
            "title_taken", "twice")
        assert client.post(url, json={**body, "replace": "twice"}).json()["name"] == "twice"
    assert client.post("/api/songs", json={"song": {"title": "Empty"}}).status_code == 422


def test_preset_delete_missing_is_idempotent(presets_dir):
    r = client.delete("/api/presets/never-existed")
    assert r.status_code == 200


def test_preset_path_traversal_rejected(presets_dir):
    r = client.get("/api/presets/..%2F..%2F..%2Fetc%2Fpasswd")
    assert r.status_code == 404
    assert not (presets_dir.parent.parent / "etc" / "passwd.json").exists()


# --- Song editor endpoints ---------------------------------------------------

@pytest.fixture
def tune(monkeypatch):
    """The tests' song, in the library as "tune"."""
    from musicgen.web import storage
    monkeypatch.setattr(storage, "SONGS_DIR", pathlib.Path(__file__).parent / "songs")


def test_song_raw_returns_sections(tune):
    r = client.get("/api/songs/tune/raw")
    assert r.status_code == 200
    song = r.json()["song"]
    assert isinstance(song.get("sections"), list) and song["sections"]
    assert "keys" in song["sections"][0]


def test_song_raw_404():
    assert client.get("/api/songs/nope-not-real/raw").status_code == 404


def test_an_edited_song_becomes_a_spec_that_plays_it(tune):
    loaded = client.get("/api/songs/tune").json()["spec"]
    opened = client.post("/api/song/open", json={"spec": loaded}).json()
    assert opened["song"] == client.get("/api/songs/tune/raw").json()["song"]
    # what it gives the controls is what loading it from the library does
    assert {"song": loaded["song"], **opened["song_spec"]} == loaded

    song = {**opened["song"], "title": "Möte", "tempo": 151}
    emitted = client.post("/api/song/emit", json={"song": song}).json()
    assert emitted["song_spec"] == {**opened["song_spec"], "bpm": 151}
    spec = {**emitted["song_spec"], "song_yaml": emitted["song_yaml"], "seed": 3}
    r = client.post("/api/generate", json={"spec": spec})
    assert r.status_code == 200, r.text
    # and it opens again as it was
    assert client.post("/api/song/open", json={"spec": spec}).json()["song"] == song


def test_opening_a_song_that_is_gone_or_broken_says_so():
    def opening(**spec):
        return client.post("/api/song/open", json={"spec": spec})
    assert opening(song="songs/user/gone.yml").status_code == 404
    assert opening().status_code == 404
    # a broken song file is read as the command line reads it: where, and what
    broken = opening(song_yaml="title: x\nsections: [")
    assert broken.status_code == 422
    assert "isn't valid YAML: line 2, column" in broken.json()["detail"]["message"]
    a_list = opening(song_yaml="- a list")
    assert a_list.status_code == 422
    assert a_list.json()["detail"]["message"] == "Song file must be a mapping at the top level."
    typo = opening(song_yaml="sections: [{name: A, keys: 'A::mni9'}]")
    assert typo.status_code == 422
    assert "Section 'A': keys: Unknown chord recipe 'mni9'" in typo.json()["detail"]["message"]


def test_a_song_file_opened_in_the_instrument_plays_as_on_the_command_line(tmp_path, monkeypatch):
    import music_generator as mg
    file = tmp_path / "form.yml"
    file.write_text(FORM_SONG)
    monkeypatch.setattr(mg, "MIDI_DIR", tmp_path / "midi")
    monkeypatch.setattr(sys, "argv", ["music_generator.py", "--song", str(file), "--seed", "3"])
    mg.main()
    cli, = (tmp_path / "midi").rglob("*.mid")

    # as Import opens it: the song's values over the rack's defaults, and the file's text
    opened = client.post("/api/song/open", json={"spec": {"song_yaml": FORM_SONG}}).json()
    defaults = {p["name"]: p["default"] for p in client.get("/api/schema").json()["params"]}
    spec = {**defaults, "seed": 3, **opened["song_spec"], "song_yaml": FORM_SONG}
    r = client.post("/api/generate", json={"spec": spec})
    assert r.status_code == 200, r.text

    def events(data):
        return [msg for track in mido.MidiFile(file=io.BytesIO(data)).tracks for msg in track
                if not msg.is_meta]
    assert events(base64.b64decode(r.json()["midi"])) == events(cli.read_bytes())


FORM_SONG = """title: Form
tempo: 100
length: {seconds: 30}
blocks:
  verse: {keys: "A::min7, D::7", beats: 8}
  chorus: {keys: "F::maj7, G::7", beats: 8}
form: [verse, chorus, {verse: {tempo: 130}}]
"""
# layers beside a form song's sections, and a song of only layers
LAYERS = """layers:
  - {name: bells, instrument: vibraphone, mix: {pan: 30}, steps: [{beats: 5}, {beats: 40, melody: "q1 e3 e5 h2"}]}
  - {name: hand drum, steps: [{beats: 50, perc: {main: "eb,er,ew,ew,er", interrupters: ["ew,ew,ew"], fill_rate: 0.3}}]}
"""
FORM_WITH_LAYERS = FORM_SONG + LAYERS
ONLY_LAYERS = "title: Only layers\ntempo: 90\n" + LAYERS


def test_a_song_written_with_a_form_opens_as_its_sections_and_plays_the_same():
    opened = client.post("/api/song/open", json={"spec": {"song_yaml": FORM_SONG}}).json()
    song = opened["song"]
    assert opened["written_out"] == "form"
    assert "form" not in song and "blocks" not in song and song["length"] == {"seconds": 30}
    assert [(s["name"], s.get("tempo")) for s in song["sections"]] == [
        ("verse", None), ("chorus", None), ("verse-2", 130)]
    assert opened["song_spec"]["keys"] == "A::min7, D::7, F::maj7, G::7, A::min7, D::7"

    emitted = client.post("/api/song/emit", json={"song": song}).json()
    def midi(yaml_text):
        r = client.post("/api/generate", json={"spec": {"song_yaml": yaml_text, "seed": 3}})
        assert r.status_code == 200, r.text
        return r.json()["midi"]
    assert midi(emitted["song_yaml"]) == midi(FORM_SONG)


def test_a_song_with_both_plays_its_form_and_says_its_sections_are_left_out():
    both = FORM_SONG + "sections:\n- {name: unheard, keys: 'D::min'}\n"
    opened = client.post("/api/song/open", json={"spec": {"song_yaml": both}}).json()
    assert opened["written_out"] == "form_over_sections"
    assert "unheard" not in [s["name"] for s in opened["song"]["sections"]]
    plain = client.post("/api/song/open", json={"spec": {"song_yaml": "sections: [{keys: C}]"}}).json()
    assert plain["written_out"] is None


def test_a_song_written_with_a_form_can_be_saved(tmp_path, monkeypatch):
    from musicgen.web import storage
    monkeypatch.setattr(storage, "USER_SONGS_DIR", tmp_path / "songs")
    song = client.post("/api/song/open", json={"spec": {"song_yaml": FORM_SONG}}).json()["song"]
    r = client.post("/api/songs", json={"song": song})
    assert r.status_code == 200, r.text
    saved = client.get(f"/api/songs/{r.json()['name']}/raw").json()["song"]
    assert saved["sections"] == song["sections"] and "form" not in saved


RULE_SONG = """title: Rule
tempo: 120
blocks:
  a: {keys: "A::min7", beats: 4}
  b: {keys: "D::min7", beats: 4}
  c: {keys: "E::min7", beats: 4}
  d: {keys: "C::maj7", melody: "e1 e2 e3", process: {on: melody, kind: add, back: true}}
form: [{shuffle: [a, b, c]}, {d: {times: "1:3"}}]
"""


def test_a_song_set_going_by_a_rule_opens_saves_and_exports_as_a_rule(tmp_path, monkeypatch):
    import yaml
    from musicgen.web import storage
    monkeypatch.setattr(storage, "USER_SONGS_DIR", tmp_path / "songs")
    opened = client.post("/api/song/open", json={"spec": {"song_yaml": RULE_SONG}}).json()
    assert opened["written_out"] is None
    assert opened["song"] == yaml.safe_load(RULE_SONG.replace("{on:", "{'on':"))
    r = client.post("/api/songs", json={"song": opened["song"]})
    assert r.status_code == 200, r.text
    assert client.get(f"/api/songs/{r.json()['name']}/raw").json()["song"] == opened["song"]

    spec = _as_the_instrument_plays(RULE_SONG, {})
    played = client.post("/api/generate", json={"spec": spec}).json()
    names = [s["name"].split("-")[0] for s in played["sections"]]
    assert sorted(names[:3]) == ["a", "b", "c"] and set(names[3:]) == {"d"}
    assert played["sections"][-1]["beats"] == 0.5 * (1 + 2 + 3 + 2 + 1)
    exported, midi = _exported_take(spec, tmp_path, monkeypatch)
    assert yaml.safe_load(exported)["form"] == opened["song"]["form"]
    assert _events(midi) == _events(base64.b64decode(played["midi"]))  # the same take


@pytest.mark.parametrize("text", [FORM_WITH_LAYERS, ONLY_LAYERS])
def test_a_song_with_layers_keeps_them_when_opened_saved_and_exported(text, tmp_path, monkeypatch):
    import yaml
    from musicgen.web import storage
    monkeypatch.setattr(storage, "USER_SONGS_DIR", tmp_path / "songs")
    written = yaml.safe_load(text)["layers"]
    song = client.post("/api/song/open", json={"spec": {"song_yaml": text}}).json()["song"]
    assert song["layers"] == written
    emitted = client.post("/api/song/emit", json={"song": song}).json()["song_yaml"]
    assert yaml.safe_load(emitted)["layers"] == written
    r = client.post("/api/songs", json={"song": song})
    assert r.status_code == 200, r.text
    assert client.get(f"/api/songs/{r.json()['name']}/raw").json()["song"]["layers"] == written
    exported, _midi = _exported_take(_as_the_instrument_plays(text, {}), tmp_path, monkeypatch)
    assert yaml.safe_load(exported)["layers"] == written
    assert list(yaml.safe_load(exported))[-1] == "layers"


def test_a_song_with_paths_keeps_them_when_opened_saved_and_exported(tmp_path, monkeypatch):
    import yaml
    from musicgen.web import storage
    monkeypatch.setattr(storage, "USER_SONGS_DIR", tmp_path / "songs")
    song = client.post("/api/song/open", json={"spec": {"song_yaml": PATHS}}).json()["song"]
    rise, _hold, again = song["sections"]
    assert (rise["tempo"], rise["chord_length"], rise["mix"]["soprano"]["vol"]) == ("80:110", "e:h", "50:110")
    assert (again["tempo"], again["lead"]["density"]) == ("110:80", "0.2:0.9")
    emitted = yaml.safe_load(client.post("/api/song/emit", json={"song": song}).json()["song_yaml"])
    assert emitted["sections"] == song["sections"]
    r = client.post("/api/songs", json={"song": song})
    assert r.status_code == 200, r.text
    assert client.get(f"/api/songs/{r.json()['name']}/raw").json()["song"]["sections"] == song["sections"]
    exported, _midi = _exported_take(_as_the_instrument_plays(PATHS, {}), tmp_path, monkeypatch)
    assert yaml.safe_load(exported)["sections"] == song["sections"]


def test_the_racks_fill_ramp_moves_across_each_section_of_a_song():
    """A path can't go in ``defaults``: the rack's ramp goes into each section, and a
    section's own fill rate still wins."""
    song = {"sections": [{"name": "A", "keys": "C", "beats": 8},
                         {"name": "B", "keys": "F", "beats": 8, "perc": {"fill_rate": 0.1}}]}
    played = A.with_overrides(song, {"perc": {"fill_rate": "0.1:0.6", "main": "qb"}})
    assert "fill_rate" not in played["defaults"]["perc"]
    assert [sec.get("perc") for sec in played["sections"]] == [{"fill_rate": "0.1:0.6"}, {"fill_rate": 0.1}]


def test_emitting_a_song_with_a_typo_says_what_is_wrong():
    song = {"sections": [{"name": "A", "keys": "C", "bass": {"style": "wlaking"}}]}
    r = client.post("/api/song/emit", json={"song": song})
    assert r.status_code == 422
    assert "Did you mean 'walking'" in r.json()["detail"]["message"]


@pytest.mark.parametrize("repeat", [None, 0, 1.5, 2])
def test_a_song_opens_whatever_its_repeats(repeat):
    song = {"sections": [{"name": "A", "keys": "C", "repeat": repeat}]}
    r = client.post("/api/song/emit", json={"song": song})
    assert r.status_code == 200, r.text
    assert r.json()["song_spec"]["keys"] == ("C, C" if repeat == 2 else "C")


def test_save_and_reload_user_song(tmp_path, monkeypatch):
    from musicgen.web import storage
    monkeypatch.setattr(storage, "USER_SONGS_DIR", tmp_path)
    doc = {"title": "My Song", "tempo": 110,
           "defaults": {"key": "C", "mode": "major"},
           "sections": [{"name": "A", "repeat": 1, "keys": "C::maj7, G::7"}]}
    r = client.post("/api/songs/My%20Song!", json={"song": doc})
    assert r.status_code == 200, r.text
    slug = r.json()["name"]
    assert slug == "my-song"
    # round-trips via the raw loader (user songs shadow built-ins)
    got = client.get(f"/api/songs/{slug}/raw")
    assert got.status_code == 200
    assert got.json()["song"]["sections"][0]["keys"] == "C::maj7, G::7"


def test_user_song_path_traversal_rejected(tmp_path, monkeypatch):
    from musicgen.web import storage
    user_dir = tmp_path / "songs" / "user"
    monkeypatch.setattr(storage, "USER_SONGS_DIR", user_dir)
    doc = {"title": "x", "sections": [{"name": "A", "keys": "C::maj7"}]}
    # Call storage directly: a browser takes "../" out of a URL before the page's
    # fetch reaches the engine, so this is the case the guard is for.
    saved = storage.save_user_song("../../evil", doc)
    assert saved["name"] == "evil"  # slugified, stays inside USER_SONGS_DIR
    assert (user_dir / "evil.yml").exists()
    assert not (tmp_path / "evil.yml").exists()
    assert client.get("/api/songs/..%2F..%2Fetc%2Fpasswd/raw").status_code == 404


def test_list_songs_reads_block_scalar_description(tmp_path, monkeypatch):
    # A folded (``description: >``) description used to list as just ">".
    from musicgen.web import storage
    songs = tmp_path / "songs"
    songs.mkdir()
    (songs / "folded.yml").write_text(
        'title: "Folded: A Song"\n'
        "description: >\n"
        "  First line of the description,\n"
        "  continued on a second line.\n"
        "sections:\n  - {name: A, keys: 'C::maj7'}\n")
    (songs / "broken.yml").write_text("title: [unclosed\n")
    monkeypatch.setattr(storage, "SONGS_DIR", songs)
    monkeypatch.setattr(storage, "USER_SONGS_DIR", songs / "user")
    by_name = {s["name"]: s for s in storage.list_songs()}
    assert by_name["folded"]["title"] == "Folded: A Song"
    assert by_name["folded"]["description"] == (
        "First line of the description, continued on a second line.")
    assert by_name["broken"]["title"] == "broken"  # still listed, by filename



# --- a song out of the instrument as a song file -------------------------------------

def _schema_defaults():
    return {p["name"]: p["default"] for p in client.get("/api/schema").json()["params"]}


def _as_the_instrument_plays(text, changes):
    """The spec the instrument plays a song file with, after ``changes`` on the rack."""
    opened = client.post("/api/song/open", json={"spec": {"song_yaml": text}}).json()
    return {**_schema_defaults(), "seed": 3, **opened["song_spec"], "song_yaml": text, **changes}


def _events(data):
    return [msg for track in mido.MidiFile(file=io.BytesIO(data)).tracks for msg in track
            if not msg.is_meta]


def _exported_take(spec, tmp_path, monkeypatch, **extra):
    """The song exported from ``spec``, written where its comment says, and played by
    the command that comment gives: (its text, the take's MIDI)."""
    import shlex

    import music_generator as mg
    r = client.post("/api/song/export", json={"spec": spec, **extra})
    assert r.status_code == 200, r.text
    file_name, text = r.json()["file_name"], r.json()["text"]
    (tmp_path / file_name).write_text(text)
    command = next(line.removeprefix("# This take: ") for line in text.splitlines()
                   if line.startswith("# This take: "))
    argv = shlex.split(command)
    assert argv[:4] == ["venv/bin/python", "music_generator.py", "--song", file_name]
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(mg, "MIDI_DIR", tmp_path / "midi")
    monkeypatch.setattr(sys, "argv", argv[1:])
    mg.main()
    take, = (tmp_path / "midi").rglob("*.mid")
    midi = take.read_bytes()
    import shutil
    shutil.rmtree(tmp_path / "midi")
    return text, midi


def _rack_feel(name):
    from musicgen.web.param_schema import feel_controls
    return feel_controls()[name]


RACK_CHANGES = [
    {},
    {"bpm": 90},
    {"swing": 0.3},
    _rack_feel("funk"),
    {"bass_style": "walking"},
    {"voice_instrument": ["bass=slapbass"]},
    {"mix": ["drums.vol=90", "bass.pan=20"]},
    {"no_perc": True},
    {"velocity_mode_chords": "random", "velocity_mode_drums": "human"},
    {"seed": 99},
    {"perc_main": "qb,eg,qc,eg", "perc_fill_rate": 0.3, "perc_interrupters": ["sc,sc,sc,sc"]},
    {"perc_main": "qb,eg,qc,eg", "perc_fill_rate": "0.1:0.6", "perc_interrupters": ["sc,sc,sc,sc"]},
]
ALL_AT_ONCE = {"bpm": 90, "swing": 0.3, "voice_instrument": ["alto=sax"],
               "mix": ["drums.vol=90"], "velocity_mode_chords": "random", "seed": 11}


def _songs_to_export():
    import re as re_
    repo = BACKEND.parents[1]
    songs = [(p.name, p.read_text()) for p in sorted((repo / "songs").glob("*.yml"))]
    how_to = (repo / "docs/how-to/create-an-arrangement.md").read_text()
    grooves = next(b for b in re_.findall(r"```yaml\n(.*?)```", how_to, re_.S) if "main_key" in b)
    return songs + [("how-to library grooves", "title: Grooves\n" + grooves)]


# a form song, with an occurrence at its own tempo, and with drums and fills
FORM_WITH_DRUMS = FORM_SONG + (
    'defaults: {perc: {main: "qb,eg,qc,eg", interrupters: ["sc,sc,sc,sc"], fill_rate: 0.3}}\n')


# settings that move across a section: in a block, in a form entry, and in a section's mix
PATHS = """title: Paths
tempo: 100
blocks:
  rise: {keys: "A::min7, D::7", beats: 16, tempo: "80:110", chord_length: "e:h",
         dynamics: {intensity: "0.6:1.2"}, mix: {soprano: {vol: "50:110", reverb: "0:80"}},
         perc: {main: "qb,eg,qc,eg", interrupters: ["sc,sc,sc,sc"], fill_rate: "0:0.8",
                ghost_rate: "0.6:0"}}
  hold: {keys: "F::maj7", beats: 8}
form: [rise, hold, {rise: {tempo: "110:80", lead: {density: "0.2:0.9", rests: "0.5:0"}}}]
"""


@pytest.mark.parametrize("song", [FORM_SONG, FORM_WITH_DRUMS, FORM_WITH_LAYERS, ONLY_LAYERS, PATHS])
@pytest.mark.parametrize("changes", RACK_CHANGES)
def test_an_exported_song_plays_on_the_command_line_as_it_played_here(song, changes, tmp_path, monkeypatch):
    spec = _as_the_instrument_plays(song, changes)
    played = client.post("/api/generate", json={"spec": spec})
    assert played.status_code == 200, played.text
    _text, midi = _exported_take(spec, tmp_path, monkeypatch)
    heard = _events(base64.b64decode(played.json()["midi"]))
    assert heard and _events(midi) == heard


@pytest.mark.parametrize("name, text", _songs_to_export())
@pytest.mark.parametrize("changes", [{}, ALL_AT_ONCE])
def test_every_song_exports_as_it_plays(name, text, changes, tmp_path, monkeypatch):
    spec = _as_the_instrument_plays(text, changes)
    played = client.post("/api/generate", json={"spec": spec})
    assert played.status_code == 200, played.text
    _text, midi = _exported_take(spec, tmp_path, monkeypatch)
    heard = _events(base64.b64decode(played.json()["midi"]))
    assert heard and _events(midi) == heard


def test_an_exported_song_writes_only_what_changed_and_says_how_to_play_it(tmp_path, monkeypatch):
    import yaml
    from musicgen import arrangement
    text, _midi = _exported_take(_as_the_instrument_plays(FORM_SONG, {}), tmp_path, monkeypatch)
    assert yaml.safe_load(text) == arrangement.form_as_sections(yaml.safe_load(FORM_SONG))
    first, command = text.splitlines()[:2]
    assert first.startswith("# Written by Capricorn's web instrument, ")
    assert command == ("# This take: venv/bin/python music_generator.py --song form.yml --seed 3 "
                       "--velocity-mode-chords uniform --velocity-mode-drums uniform")

    changed, _midi = _exported_take(_as_the_instrument_plays(FORM_SONG, {"bpm": 150, "swing": 0.2}),
                                    tmp_path, monkeypatch)
    song = yaml.safe_load(changed)
    assert song["tempo"] == 150 and song["defaults"] == {"swing": 0.2}
    tempo_only, _midi = _exported_take(_as_the_instrument_plays(FORM_SONG, {"bpm": 150}), tmp_path, monkeypatch)
    assert "defaults" not in yaml.safe_load(tempo_only)
    assert [s.get("tempo") for s in song["sections"]] == [None, None, 195]


def test_an_exported_song_names_its_title_and_the_soundfont_it_was_heard_with(tmp_path, monkeypatch):
    untitled = "sections:\n  - {name: A, keys: 'C::maj7', beats: 4}\n"
    text, _midi = _exported_take(_as_the_instrument_plays(untitled, {}), tmp_path, monkeypatch,
                                 title="Night Drive", soundfont="Their Font.sf2")
    assert "--song night-drive.yml" in text and "\ntitle: Night Drive\n" in text
    assert ("# Heard with the SoundFont Their Font.sf2; the command line plays MuseScore "
            "General unless given --sf2.") in text
