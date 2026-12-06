"""The bundled theory demos (library/theory_demos.json).

Each is a didactic illustration, so beyond "it renders" a few pin the
musical claim their description makes.
"""

import io
import json

import mido
import pytest

from musicgen.web import generator_api as api
from musicgen.web import storage
from musicgen.params import build_parser

DEMOS = storage.list_demos()
BY_NAME = {d["name"]: d for d in DEMOS}
NAMES = ["C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B"]


def _midi(name: str) -> mido.MidiFile:
    return mido.MidiFile(file=io.BytesIO(
        api.generate(dict(BY_NAME[name]["spec"], seed=1)).midi))


def _bass_line(mid: mido.MidiFile, n: int) -> list[str]:
    """First n distinct lowest-pitch-at-onset notes (non-drum)."""
    onsets: dict[int, list[int]] = {}
    for track in mid.tracks:
        t = 0
        for msg in track:
            t += msg.time
            if msg.type == "note_on" and msg.velocity > 0 and msg.channel != 9:
                onsets.setdefault(t, []).append(msg.note)
    line: list[str] = []
    for t in sorted(onsets):
        name = NAMES[min(onsets[t]) % 12]
        if not line or line[-1] != name:
            line.append(name)
    return line[:n]


def test_demo_file_is_well_formed():
    raw = json.loads(storage.THEORY_DEMOS_PATH.read_text(encoding="utf-8"))["demos"]
    slugs = [d["slug"] for d in raw]
    assert len(slugs) == len(set(slugs)) == len(DEMOS) > 0
    for d in raw:
        assert d["title"] and d["description"] and d["category"]
        assert "--mode" not in d["args"]          # removed in #30


@pytest.mark.parametrize("name", sorted(BY_NAME))
def test_every_demo_renders(name):
    demo = BY_NAME[name]
    build_parser().parse_args(demo["args"])  # CLI-runnable as written
    mid = _midi(name)
    notes = [m for t in mid.tracks for m in t if m.type == "note_on" and m.velocity > 0]
    assert notes and mid.length > 0
    assert all(m.channel != 9 for m in notes)   # harmony illustrations: no drums


def test_lament_bass_walks_the_descending_tetrachord():
    assert _bass_line(_midi("lament-bass"), 4) == ["A", "G", "F", "E"]


def test_tritone_sub_is_db7_for_g7():
    assert _bass_line(_midi("tritone-substitution"), 3) == ["D", "Db", "C"]


def test_neapolitan_is_in_first_inversion():
    assert _bass_line(_midi("neapolitan-sixth"), 3) == ["F", "G", "C"]


def test_circle_of_fifths_walks_fifths():
    assert _bass_line(_midi("circle-of-fifths"), 5) == ["C", "G", "D", "A", "E"]


def test_demos_endpoint():
    from fastapi.testclient import TestClient
    from webapp.backend.app import app
    body = TestClient(app).get("/api/demos").json()
    assert len(body["demos"]) == len(DEMOS)
    assert {"name", "title", "category", "description", "args", "spec"} <= set(body["demos"][0])
