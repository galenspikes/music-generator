# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
# https://github.com/galenspikes/music-generator
"""Songs and presets on disk: what the web app lists, loads and
saves. Every name that reaches the filesystem goes through :func:`slugify`
and :func:`_safe_path_for`, so a name from an HTTP path can't escape its
directory.

The directories are module globals: the in-browser backend points
``PRESETS_DIR`` and ``USER_SONGS_DIR`` at its persistent storage at startup
(``inproc.configure_storage``), and tests point them at temp directories.
"""

from __future__ import annotations

import itertools
import json
import re
import threading
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

import yaml

from musicgen import arrangement, paths
from musicgen.errors import InvalidSongError
from musicgen.web.param_schema import song_values


class StorageError(Exception):
    """A song or preset could not be found, read or written."""


class TitleTakenError(StorageError):
    """Something else is saved under this title. ``name`` is what; saving with
    ``replace=name`` puts the new one in its place."""

    def __init__(self, title: str, name: str):
        super().__init__(f"“{title}” is already saved")
        self.name = name


SONGS_DIR = paths.SONGS_DIR
USER_SONGS_DIR = SONGS_DIR / "user"          # songs saved from the web Song editor
PRESETS_DIR = paths.PRESETS_DIR / "user"
HOME_PRESET = "home"                         # what the web app starts with, if saved
DEMOS_FILE = paths.LIBRARY_DIR / "demos.json"  # the Listen tab's demos, in order

# Held from looking for a free name until it is used.
_SAVE_LOCK = threading.Lock()

_SLUG_UNSAFE_RE = re.compile(r"[^a-z0-9_-]+")
_SLUG_DASH_RUN_RE = re.compile(r"-{2,}")


def slugify(name: str) -> str:
    """Turn arbitrary text into a filesystem-safe identifier: lowercase,
    ``[a-z0-9_-]+``, no leading/trailing hyphens or repeated hyphens.

    Every preset/song name that reaches the filesystem goes through this —
    it's the only thing standing between a name coming from an HTTP path
    parameter and a path-traversal write (``../../etc/passwd``), since a raw
    ``PRESETS_DIR / f"{name}.json"`` does not resolve or reject ``..``
    segments. Underscores are kept literal (not folded to ``-``) so this is
    idempotent for existing ``songs/*.yml`` filenames like
    ``four_organs`` / ``girl_from_ipanema`` — a raw name already in that form
    round-trips unchanged, so it's safe to apply on every read as well as
    every write.
    """
    slug = _SLUG_UNSAFE_RE.sub("-", name.strip().lower())
    slug = _SLUG_DASH_RUN_RE.sub("-", slug).strip("-")
    return slug or "untitled"


def _safe_path_for(directory: Path, name: str, suffix: str) -> Path:
    """Slugify ``name`` and join it to ``directory``, then verify the result
    can't have escaped (defense in depth on top of slugify's character
    restriction)."""
    path = directory / f"{slugify(name)}{suffix}"
    if path.resolve().parent != directory.resolve():
        raise StorageError(f"Invalid name '{name}'")
    return path


def _name_for(title: str, saved: list[dict], replace: str | None,
              is_free: Callable[[str], bool]) -> str:
    """The name to save ``title`` under. ``saved`` is what's there already: titles
    are told apart as they're written, though many make the same slug ("Groove #1"
    and "Groove 1", or any two that aren't in Latin letters)."""
    same_title = [item["name"] for item in saved if item["title"] == title]
    if replace in same_title:
        return replace
    if same_title:
        raise TitleTakenError(title, same_title[0])
    slug = slugify(title)[:80].rstrip("-")  # a file name has a longest length
    return next(name for n in itertools.count(1)
                if is_free(name := slug if n == 1 else f"{slug}-{n}"))


def _song_path(name: str) -> Path | None:
    """Resolve a song name to its .yml, user songs shadowing built-ins.
    Goes through :func:`_safe_path_for`, so a name from an HTTP path can't
    escape the songs directories."""
    for base in (USER_SONGS_DIR, SONGS_DIR):
        p = _safe_path_for(base, name, ".yml")
        if p.exists():
            return p
    return None


def _song_ref(path: Path) -> str:
    """How a spec names the song at ``path``: the same on every machine, so a
    saved preset or an exported settings file works on another one."""
    folder = "songs/user" if path.parent == USER_SONGS_DIR else "songs"
    return f"{folder}/{path.name}"


def song_file(ref: str) -> Path:
    """The file for a spec's ``song``: a path (a relative one is inside the
    repository), or else the library song of that name. The name is what's left
    to go on for a user song in the browser, whose songs live elsewhere, and for
    the full paths that presets saved before December 2026 hold."""
    path = paths.REPO_ROOT / ref
    if path.is_file():
        return path
    found = _song_path(path.stem)
    if found is None:
        raise StorageError(f"Song '{path.stem}' not found")
    return found


def list_songs() -> list[dict]:
    """List all available songs — built-ins plus user songs (which shadow a
    built-in of the same name and are flagged ``user: True``).

    Title/description come from a real YAML parse, so block scalars
    (``description: >`` spanning several lines) and quoted values read
    correctly. An unparseable file still lists, under its filename."""
    by_name: dict[str, dict] = {}
    for base, is_user in ((SONGS_DIR, False), (USER_SONGS_DIR, True)):
        if not base.exists():
            continue
        for yml in sorted(base.glob("*.yml")):
            title, description = yml.stem, ""
            try:
                data = arrangement.parse_song(yml.read_text(encoding="utf-8"))
            except (OSError, InvalidSongError):
                data = None
            if isinstance(data, dict):
                title = str(data.get("title") or title).strip()
                description = " ".join(str(data.get("description") or "").split())
            by_name[yml.stem] = {
                "name": yml.stem, "title": title,
                "description": description, "user": is_user,
            }
    return sorted(by_name.values(), key=lambda s: (not s["user"], s["title"].lower()))


def _read_song(name: str) -> tuple[Path, dict]:
    """A song's path and its parsed document (``{}`` if it isn't a mapping)."""
    path = _song_path(name)
    if path is None:
        raise StorageError(f"Song '{name}' not found")
    try:
        data = arrangement.parse_song(path.read_text(encoding="utf-8"))
    except (OSError, InvalidSongError) as e:
        raise StorageError(f"Failed to parse song '{name}': {e}") from e
    return path, data if isinstance(data, dict) else {}


def load_song(name: str) -> dict:
    """Load a song YAML as a play spec: where it is, the value it gives every
    parameter that can override it, and its chords."""
    song_path, song_data = _read_song(name)

    try:
        return {"song": _song_ref(song_path), **song_spec(song_data)}
    except (AttributeError, TypeError, ValueError) as e:
        raise StorageError(f"Failed to read song '{name}': {e}") from e


def song_spec(song: dict) -> dict:
    """What the rack shows for a song document: the value it gives every
    parameter that can override it, its soundfont and its chords."""
    spec = song_values(song)
    if "soundfont" in song:
        spec["sf2"] = song["soundfont"]
    keys = [section["keys"] for section in song.get("sections") or [] if section.get("keys")
            for _ in range(max(1, int(section.get("repeat") or 1)))]
    if keys:
        spec["keys"] = ", ".join(keys)
    return spec


def song_document(spec: dict) -> dict:
    """The document of the song that ``spec`` plays: the one written out in its
    ``song_yaml``, or the file its ``song`` names. Read as the command line reads
    a song file (:func:`arrangement.parse_song`): one that can't be is an
    :class:`errors.InvalidSongError` saying where, and one that isn't there a
    :class:`StorageError`."""
    try:
        text = spec.get("song_yaml") or song_file(str(spec.get("song"))).read_text(encoding="utf-8")
    except OSError as e:
        raise StorageError(f"Failed to read the song: {e}") from e
    song = arrangement.parse_song(text)
    if not isinstance(song, dict):
        raise InvalidSongError("Song file must be a mapping at the top level.")
    return song


def song_text(song: dict) -> str:
    """A song document as the YAML of a song file."""
    return yaml.safe_dump(song, sort_keys=False, allow_unicode=True)


def load_song_raw(name: str) -> dict:
    """Return the raw song document (title, tempo, defaults, sections) for the
    Song editor — the full arrangement, not the flattened play spec."""
    return _read_song(name)[1]


def save_user_song(name: str, data: dict) -> dict:
    """Write a song document to songs/user/<slug>.yml. User songs shadow a
    built-in of the same name; built-ins are never overwritten."""
    if not isinstance(data, dict) or not (data.get("sections") or data.get("form")
                                          or data.get("layers")):
        raise StorageError("A song needs at least one section, a form, or a layer.")
    USER_SONGS_DIR.mkdir(parents=True, exist_ok=True)
    path = _safe_path_for(USER_SONGS_DIR, str(name), ".yml")
    slug = path.stem
    try:
        path.write_text(song_text(data), encoding="utf-8")
    except (OSError, yaml.YAMLError) as e:
        raise StorageError(f"Failed to save song '{name}': {e}") from e
    return {"name": slug, "path": str(path), "user": True}


def save_song_as_titled(song: dict, replace: str | None = None) -> dict:
    """Save a song document as a user song named after its title. It never takes
    the place of another song, built-in ones included, except the user song
    named ``replace`` if that has the same title; a title that's taken is a
    :class:`TitleTakenError`."""
    title = str(song.get("title") or "").strip() or "Untitled song"
    with _SAVE_LOCK:
        mine = [s for s in list_songs() if s["user"]]
        name = _name_for(title, mine, replace, lambda n: _song_path(n) is None)
        return {**save_user_song(name, {**song, "title": title}), "title": title}


def list_presets() -> list[dict]:
    """List user presets with metadata."""
    presets = []
    PRESETS_DIR.mkdir(parents=True, exist_ok=True)
    for preset_file in sorted(PRESETS_DIR.glob("*.json")):
        try:
            data = json.loads(preset_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue  # an unreadable preset is skipped, not fatal to the list
        if not isinstance(data, dict):
            continue
        presets.append({
            "name": preset_file.stem,
            "title": data.get("title", preset_file.stem),
            "description": data.get("description", ""),
            "saved": data.get("saved", ""),
        })
    return presets


def load_preset(name: str) -> dict:
    """Load a user preset and return the spec."""
    preset_path = _safe_path_for(PRESETS_DIR, name, ".json")
    if not preset_path.exists():
        raise StorageError(f"Preset '{name}' not found")

    try:
        data = json.loads(preset_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise StorageError(f"Failed to load preset '{name}': {e}") from e
    if not isinstance(data, dict):
        raise StorageError(f"Failed to load preset '{name}': not a preset file")
    spec = data.get("spec") or {}
    if spec.get("perc_lib") and not Path(spec["perc_lib"]).is_file():
        spec = {k: v for k, v in spec.items() if k != "perc_lib"}  # from another machine
    return _complete_preset(spec, data.get("version", 1))


# The controls that began to change a song with each version of the preset file
# (both December 2026). Before, they did nothing to one, so an older preset of a
# song holds whatever the rack had at the time.
_CONNECTED_IN = {
    2: ("chords", "chords_order", "counterpoint_step", "counterpoint_suspension_prob",
        "counterpoint_anticipation_prob", "perc_interrupters"),
    3: ("voicing", "chord_interrupters", "chord_fill_rate", "perc_main_key", "perc_intr_keys",
        "perc_stages"),
}
_PRESET_VERSION = max(_CONNECTED_IN)


def _complete_preset(spec: dict, version: int) -> dict:
    """The spec of a preset saved as ``version``. One of a song gets the song's
    own values for the controls it doesn't state, and for those that had no
    effect on a song then, so it sounds as it did."""
    had_no_effect = [name for since, names in _CONNECTED_IN.items() if since > version
                     for name in names]
    if not (spec.get("song") or spec.get("song_yaml")):
        return spec  # a groove
    try:
        own = song_values(song_document(spec))
    except (AttributeError, StorageError, TypeError, ValueError):
        return spec  # no song to read: generating says what is wrong with it
    return {**own, **spec, **{name: own[name] for name in had_no_effect}}


def save_preset(name: str, spec: dict, title: str = "", description: str = "") -> dict:
    """Save a user preset with metadata."""
    PRESETS_DIR.mkdir(parents=True, exist_ok=True)
    preset_path = _safe_path_for(PRESETS_DIR, name, ".json")

    data = {
        "title": title or name,
        "description": description,
        "spec": spec,
        "version": _PRESET_VERSION,
        "saved": datetime.now().isoformat(),
    }

    try:
        preset_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    except (OSError, TypeError, ValueError) as e:
        raise StorageError(f"Failed to save preset '{name}': {e}") from e
    return data


def save_preset_as_titled(title: str, spec: dict, description: str = "",
                          replace: str | None = None) -> dict:
    """Save a preset named after its title, by the rules of
    :func:`save_song_as_titled`. The home preset is a copy with the title of
    another, so it doesn't count as one that has it."""
    title = title.strip()
    if not title:
        raise StorageError("A preset needs a name.")
    with _SAVE_LOCK:
        others = [p for p in list_presets() if p["name"] != HOME_PRESET]
        name = _name_for(title, others, replace, lambda n: (
            n != HOME_PRESET and not _safe_path_for(PRESETS_DIR, n, ".json").exists()))
        return {"name": name, **save_preset(name, spec, title, description)}


def delete_preset(name: str) -> None:
    """Delete a user preset. No-op (not an error) if it doesn't exist."""
    preset_path = _safe_path_for(PRESETS_DIR, name, ".json")
    preset_path.unlink(missing_ok=True)


# --- the demos -----------------------------------------------------------------------
# Read-only, shipped with the engine: grooves written out in library/demos.json, and songs
# in songs/ that it names. Changing one and saving it makes the user's own copy.

def _demo_entries() -> list[dict]:
    try:
        return json.loads(DEMOS_FILE.read_text(encoding="utf-8"))["demos"]
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise StorageError(f"Failed to read the demos: {e}") from e


def list_demos() -> list[dict]:
    """The demos, in the order the Listen tab shows them: name, title, description,
    ``kind`` (``groove``, opened on the rack, or ``song``, opened in the Song tab) and
    how many seconds it plays."""
    demos = []
    for entry in _demo_entries():
        if "song" in entry:
            path, song = _read_song(entry["song"])
            seconds = arrangement.song_seconds(arrangement.load_spec(str(path)))
            demos.append({"name": entry["song"], "kind": "song",
                          "title": str(song.get("title") or entry["song"]).strip(),
                          "description": " ".join(str(song.get("description") or "").split()),
                          "seconds": round(seconds)})
        else:
            demos.append({"name": entry["name"], "kind": "groove", "title": entry["title"],
                          "description": entry["description"],
                          "seconds": round(float(entry["groove"]["seconds"]))})
    return demos


def load_demo(name: str) -> dict:
    """A groove demo's spec. A song demo opens as the song it names (:func:`load_song`)."""
    for entry in _demo_entries():
        if entry.get("name") == name and "groove" in entry:
            return dict(entry["groove"])
    raise StorageError(f"Demo '{name}' not found")
