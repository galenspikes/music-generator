# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
# https://github.com/galenspikes/music-generator
"""The calls the Capricorn web instrument makes to the engine, by address. It runs in
the page, in the browser build's Web Worker (``inproc.py`` answers each call); there is
no server.

Each call is a plain function over ``musicgen.web`` (``generator_api`` is the
in-process seam), listed in ``ROUTES`` by method and path. ``inproc.handle`` finds
the function, gives it the path's names and the JSON body's fields, and sends back
what it returns as JSON, or an ``ApiError``'s status and ``{"detail": ...}``. Among them:

    GET  /api/vocab     chord recipes, drum letters, step lengths, grooves (editor hints)
    GET  /api/schema    every control on the rack, from the settings table
    POST /api/generate  spec -> { midi (base64), tracks, duration, warnings, idle }
    POST /api/song/open  spec of a song -> its document, for the Song editor
    POST /api/song/emit  an edited document -> the song_yaml of a spec
    POST /api/song/export  spec of a song -> a song file that plays as it does
    GET  /api/docs      the docs/ tree (Diátaxis sections) for the Docs tab
    GET  /api/docs/{slug}  one doc's raw markdown (slug = path under docs/)
    GET  /api/recipes   chord-recipe catalog (category, intervals, notes) for
                         the interactive recipe browser
"""

from __future__ import annotations

import base64
import json
import pathlib
import sys
from collections.abc import Callable

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from library.chord_recipes import CHORD_RECIPES, recipe_catalog  # noqa: E402
from musicgen import arrangement, ground  # noqa: E402
from musicgen.errors import SpecError  # noqa: E402
from musicgen.instruments import GM_ALIASES, GM_CATALOG  # noqa: E402
from musicgen.midiout import VOICE_PAN_POS, starting_mix  # noqa: E402
from musicgen.notes import DUR_MAP, MIX_CONTROLS, MIX_PARTS  # noqa: E402
from musicgen.song_schema import check_song  # noqa: E402
from musicgen.web import generator_api, param_schema, storage, token_inspect  # noqa: E402
from musicgen.web.generation_errors import GenerationError, classified_exc  # noqa: E402

# Every call, as (method, path, function), in the order they're matched. A path's
# {name} takes one part of the path, {name:path} the rest of it. The function gets
# those by name, and the request's JSON body's fields as its other arguments.
ROUTES: list[tuple[str, str, Callable[..., dict]]] = []


def route(method: str, path: str):
    """List the function below as the answer to ``method path``."""
    def add(fn):
        ROUTES.append((method, path, fn))
        return fn
    return add


class ApiError(Exception):
    """A call that can't be answered: its status, and the ``detail`` the page reads."""

    def __init__(self, status: int, detail):
        super().__init__(detail)
        self.status, self.detail = status, detail


@route("GET", "/api/health")
def health() -> dict:
    return {"ok": True}


@route("GET", "/api/vocab")
def vocab() -> dict:
    recipes = sorted(CHORD_RECIPES)
    drums, grooves = {}, []
    try:
        lib_path = REPO_ROOT / "library" / "percussion_library.json"
        lib = json.loads(lib_path.read_text())
        drums = lib.get("drum_map", {})
        for name, g in (lib.get("groups") or {}).items():
            grooves.append({"name": name, "bpm": g.get("bpm_hint"),
                            "main": g.get("main", []), "interrupters": g.get("interrupters", [])})
    except Exception:
        pass
    return {"recipes": recipes, "drums": drums,
            "grooves": grooves,
            "lengths": DUR_MAP,  # a step's letter -> its length in beats
            "instruments": sorted(GM_ALIASES),
            "feels": param_schema.feel_controls(),  # a feel -> the controls it sets
            # The mix's parts and sends, where each part starts with Width at 0, and
            # where Width puts each voice (-1 left, 1 right).
            "mix": {"parts": list(MIX_PARTS), "sends": list(MIX_CONTROLS),
                    "start": starting_mix(0.0), "pan_positions": VOICE_PAN_POS},
            "instrument_catalog": list(GM_CATALOG)}


@route("GET", "/api/schema")
def schema() -> dict:
    """The controls, and where "+ New" and a new song start (musicgen/ground.py)."""
    return {"params": param_schema.parameter_schema(),
            "starts": {"groove": ground.new_groove(), "song": ground.blank_song()}}


@route("POST", "/api/parse-keys")
def parse_keys(keys: str = "") -> dict:
    return token_inspect.parse_keys(keys)


@route("POST", "/api/parse-perc")
def parse_perc(pattern: str = "", kind: str = "drums") -> dict:  # kind: "drums" | "chord"
    return token_inspect.parse_perc(pattern, kind)


@route("POST", "/api/generate")
def generate(spec: dict) -> dict:
    try:
        result = generator_api.generate(spec)
    except GenerationError as exc:
        # Structured detail ({error_type, message, suggestion, code}) so the UI
        # can show an actionable hint, not just a bare string.
        raise ApiError(422, exc.as_dict()) from exc
    return {
        "midi": base64.b64encode(result.midi).decode("ascii"),
        **result.as_dict(),
    }


@route("GET", "/api/songs")
def list_songs() -> dict:
    """List all available songs."""
    return {"songs": storage.list_songs()}


@route("GET", "/api/songs/{name}")
def load_song(name: str) -> dict:
    """Load a song and return the (flattened) play spec for it."""
    try:
        spec = storage.load_song(name)
    except storage.StorageError as exc:
        raise ApiError(404, str(exc)) from exc
    return {"spec": spec, "name": name}


@route("GET", "/api/songs/{name}/raw")
def load_song_raw(name: str) -> dict:
    """Load a song's full arrangement document (defaults + sections) for the
    Song editor."""
    try:
        return {"name": name, "song": storage.load_song_raw(name)}
    except storage.StorageError as exc:
        raise ApiError(404, str(exc)) from exc


def _title_taken(exc: storage.TitleTakenError) -> ApiError:
    return ApiError(409, {
        "error_type": "title_taken", "message": str(exc), "name": exc.name})


@route("POST", "/api/songs")
def save_song_as_titled(song: dict, replace: str | None = None) -> dict:
    """Save a song under its title; 409 if another one has it, unless ``replace``
    names the saved song that has it."""
    try:
        return storage.save_song_as_titled(song, replace)
    except storage.TitleTakenError as exc:
        raise _title_taken(exc) from exc
    except storage.StorageError as exc:
        raise ApiError(422, str(exc)) from exc


@route("POST", "/api/songs/{name}")
def save_song(name: str, song: dict) -> dict:
    """Save a song document as a user song (songs/user/<slug>.yml)."""
    try:
        return storage.save_user_song(name, song)
    except storage.StorageError as exc:
        raise ApiError(422, str(exc)) from exc


@route("POST", "/api/song/open")
def open_song(spec: dict) -> dict:
    """The document of the song a spec plays, for the Song editor, and what it
    gives the rack's controls."""
    try:
        song = storage.song_document(spec)
    except storage.StorageError as exc:
        raise ApiError(404, str(exc)) from exc
    except SpecError as exc:  # it can't be read, as the command line says it
        raise ApiError(422, classified_exc(exc).as_dict()) from exc
    # A song written with blocks and form opens as the sections it plays, and says so;
    # one whose form is set going by a rule opens as it is, each take drawing it.
    try:
        written = arrangement.form_as_sections(song)
    except SpecError as exc:
        raise ApiError(422, classified_exc(exc).as_dict()) from exc
    written_out = (("form_over_sections" if song.get("sections") else "form")
                   if written is not song else None)
    song = written
    return {"song": song, "song_spec": _song_spec(song), "written_out": written_out}


@route("POST", "/api/song/emit")
def emit_song(song: dict) -> dict:
    """An edited song document as the ``song_yaml`` of a spec that plays it."""
    return {"song_yaml": storage.song_text(song), "song_spec": _song_spec(song)}


@route("POST", "/api/song/export")
def export_song(spec: dict, title: str | None = None, soundfont: str | None = None) -> dict:
    """The song a spec plays, as a song file that plays the same on the command
    line, the rack's changes written in. ``title`` names a song that has none;
    ``soundfont`` is the one it was heard with, if not the default."""
    try:
        file_name, text = generator_api.song_as_it_plays(spec, title, soundfont)
    except GenerationError as exc:
        raise ApiError(422, exc.as_dict()) from exc
    except (SpecError, ValueError) as exc:
        raise ApiError(422, classified_exc(exc).as_dict()) from exc
    return {"file_name": file_name, "text": text}


def _song_spec(song: dict) -> dict:
    try:
        check_song(song)  # says what's wrong in words
        return storage.song_spec(song)
    except SpecError as exc:
        raise ApiError(422, classified_exc(exc).as_dict()) from exc
    except (AttributeError, TypeError, ValueError) as exc:
        raise ApiError(422, f"Couldn't read that song: {exc}") from exc


@route("GET", "/api/demos")
def list_demos() -> dict:
    """The Listen tab's demos, in order."""
    try:
        return {"demos": storage.list_demos()}
    except storage.StorageError as exc:
        raise ApiError(500, str(exc)) from exc


@route("GET", "/api/demos/{name}")
def load_demo(name: str) -> dict:
    """A groove demo's spec. A song demo opens through /api/songs/{name}."""
    try:
        spec = storage.load_demo(name)
    except storage.StorageError as exc:
        raise ApiError(404, str(exc)) from exc
    return {"spec": spec, "name": name}


@route("GET", "/api/presets")
def list_presets() -> dict:
    """List user presets."""
    return {"presets": storage.list_presets()}


@route("GET", "/api/presets/{name}")
def load_preset(name: str) -> dict:
    """Load a user preset."""
    try:
        spec = storage.load_preset(name)
    except storage.StorageError as exc:
        raise ApiError(404, str(exc)) from exc
    return {"spec": spec, "name": name}


@route("POST", "/api/presets")
def save_preset_as_titled(spec: dict, title: str = "", description: str = "",
                          replace: str | None = None) -> dict:
    """Save a preset under its title; 409 if another one has it, unless ``replace``
    names the saved preset that has it."""
    try:
        return storage.save_preset_as_titled(title, spec, description, replace)
    except storage.TitleTakenError as exc:
        raise _title_taken(exc) from exc
    except storage.StorageError as exc:
        raise ApiError(422, str(exc)) from exc


@route("POST", "/api/presets/{name}")
def save_preset(name: str, spec: dict, title: str = "", description: str = "") -> dict:
    """Save a user preset."""
    try:
        data = storage.save_preset(name, spec, title, description)
    except storage.StorageError as exc:
        raise ApiError(422, str(exc)) from exc
    return data


@route("DELETE", "/api/presets/{name}")
def delete_preset(name: str) -> dict:
    """Delete a user preset (idempotent: deleting a missing preset is not an error)."""
    storage.delete_preset(name)
    return {"ok": True}


# The docs for the Docs tab. It lists the pages someone in the instrument wants, in
# this order; the rest (the command line, the architecture, the design decisions) is on
# the docs site, and a link to one still opens in the tab. Slugs are the doc's path
# under docs/ without the .md suffix (e.g. "tutorials/instrument-1-leave-home"); every
# request re-resolves the path and checks it stays inside DOCS_DIR, so the slug can't
# be used to escape the tree. reference/chord-recipes is listed but not served: the
# instrument shows it as the recipe browser (/api/recipes).
DOCS_DIR = REPO_ROOT / "docs"
RECIPES_DOC = "reference/chord-recipes"
# Each page with its name in the tab's list.
DOCS_TAB = [
    ("Start", [("tutorials/instrument-1-leave-home", "Leave home")]),
    ("How to", [("how-to/use-the-web-instrument", "Use the instrument"),
                ("how-to/write-chord-progressions", "Write chord progressions"),
                ("how-to/build-percussion-patterns", "Build drum patterns"),
                ("how-to/configure-instruments-and-voicing", "Shape the voices and bass"),
                ("how-to/create-an-arrangement", "Make a song"),
                ("how-to/save-and-export", "Save and export")]),
    ("Look it up", [("reference/instrument-controls", "The controls"),
                    ("reference/everything-it-does", "Everything it does"),
                    (RECIPES_DOC, "Chord recipes"),
                    ("reference/percussion-letters", "Drum letters"),
                    ("reference/token-grammar", "Token grammar"),
                    ("reference/song-format", "Song files")]),
    ("Why", [("explanation/stasis-and-function", "Home, and leaving it"),
             ("explanation/how-harmony-works", "How harmony works"),
             ("explanation/how-percussion-works", "How the drums work")]),
]


def _doc_title(text: str, fallback: str) -> str:
    for line in text.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return fallback


def _resolve_doc(slug: str) -> pathlib.Path | None:
    """Map a slug to its .md path, or None if it escapes DOCS_DIR / is hidden."""
    if slug == RECIPES_DOC:
        return None
    path = (DOCS_DIR / f"{slug}.md").resolve()
    try:
        path.relative_to(DOCS_DIR.resolve())
    except ValueError:
        return None
    return path if path.is_file() else None


@route("GET", "/api/docs")
def list_docs() -> dict:
    return {"sections": [{"section": label, "docs": [{"slug": slug, "title": name} for slug, name in pages]}
                         for label, pages in DOCS_TAB]}


@route("GET", "/api/docs/{slug:path}")
def get_doc(slug: str) -> dict:
    path = _resolve_doc(slug)
    if path is None:
        raise ApiError(404, "Doc not found")
    text = path.read_text()
    if text.startswith("---\n"):  # its description, for the docs site's search results and links
        text = text.split("\n---\n", 1)[1].lstrip("\n")
    return {"slug": slug, "title": _doc_title(text, slug), "content": text}


@route("GET", "/api/recipes")
def recipes() -> dict:
    return {"recipes": recipe_catalog()}

