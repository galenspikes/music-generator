"""The demos (library/demos.json): what the Listen tab's shelf plays.

Each loads as the instrument loads it, renders without a warning, and moves: the
music as a whole never settles into one bar played over and over, as the old quick
charts did (the home's eighth-note chords cycling a four-chord chart every two beats).
"""

import pathlib
import sys
from io import BytesIO

import mido
import pytest

from musicgen.web import generator_api, storage
from musicgen.web.param_schema import parameter_schema

pytest.importorskip("fastapi")
pytest.importorskip("httpx2")
from fastapi.testclient import TestClient  # noqa: E402

BACKEND = pathlib.Path(__file__).resolve().parents[1] / "webapp" / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))
from app import app  # noqa: E402

client = TestClient(app)
DEMOS = storage.list_demos()
ONE_BAR = 4.0  # beats


def as_the_instrument_loads(demo: dict) -> dict:
    """The engine's defaults, the first seed, then the demo (usePatch.replacePatch)."""
    defaults = {p["name"]: p["default"] for p in parameter_schema()}
    values = (storage.load_demo(demo["name"]) if demo["kind"] == "groove"
              else storage.load_song(demo["name"]))
    return {**defaults, "seed": 42, **values}


def loops_every(midi: bytes) -> float | None:
    """The shortest number of beats after which every part's notes repeat, over the
    last three quarters of the piece (the voices take a few chords to settle);
    None if they never do."""
    mid = mido.MidiFile(file=BytesIO(midi))
    onsets: dict[int, set] = {}
    for track in mid.tracks:
        now = 0
        for msg in track:
            now += msg.time
            if msg.type == "note_on" and msg.velocity:
                onsets.setdefault(now, set()).add((msg.channel, msg.note))
    start = len(onsets) // 4
    times = sorted(onsets)[start:]
    hits = [frozenset(onsets[t]) for t in times]
    for period in range(1, len(hits)):
        if all(hits[k] == hits[k % period] for k in range(len(hits))):
            return (times[period] - times[0]) / mid.ticks_per_beat
    return None


@pytest.fixture(scope="module")
def takes():
    return {d["name"]: generator_api.generate(as_the_instrument_loads(d)) for d in DEMOS}


def test_the_demos_are_named_once_each_and_the_songs_exist():
    names = [d["name"] for d in DEMOS]
    assert len(names) == len(set(names)) == 8
    for demo in DEMOS:
        assert demo["title"] and demo["description"]
        if demo["kind"] == "song":
            assert storage.load_song(demo["name"])


@pytest.mark.parametrize("demo", DEMOS, ids=lambda d: d["name"])
def test_a_demo_plays_without_a_warning_for_as_long_as_it_says(demo, takes):
    take = takes[demo["name"]]
    assert take.warnings == []
    assert take.duration_seconds == pytest.approx(demo["seconds"], abs=1.5)


@pytest.mark.parametrize("demo", DEMOS, ids=lambda d: d["name"])
def test_a_demo_moves(demo, takes):
    period = loops_every(takes[demo["name"]].midi)
    assert period is None or period > ONE_BAR, f"{demo['title']} repeats every {period} beats"


def test_the_check_catches_a_chart_that_loops_one_bar():
    # The old ii–V–I quick chart on the home's eighth notes.
    looping = generator_api.generate({"keys": "C::maj7, A::min9, D::min7, G::13",
                                      "seconds": 16, "seed": 42})
    assert loops_every(looping.midi) <= ONE_BAR


def test_an_unknown_demo_or_a_song_is_not_a_groove_demo():
    with pytest.raises(storage.StorageError):
        storage.load_demo("nope")
    with pytest.raises(storage.StorageError):
        storage.load_demo("leaving-home")  # a song opens as a song


def test_the_api_lists_the_demos_in_order_and_opens_a_groove():
    listed = client.get("/api/demos").json()["demos"]
    assert [d["name"] for d in listed] == [d["name"] for d in DEMOS]
    assert listed[-1]["name"] == "leaving-home"
    assert client.get("/api/demos/colours").json()["spec"]["instrument"] == "strings"
    assert client.get("/api/demos/nope").status_code == 404
