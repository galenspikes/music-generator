"""Every generator command the docs tell you to type runs, and without a
warning: a flag that is renamed or removed takes its examples with it. Audio and
MIDI ports are stood in for, so the commands run without FluidSynth or a port."""

import re
import sys
import shlex
from pathlib import Path

import pytest
import yaml

import midiport
import music_generator
import sound

ROOT = Path(__file__).resolve().parents[1]
# Notes (docs/sources/, kept out of git) record what was once true; their commands are not instructions.
PAGES = [ROOT / "README.md", ROOT / "webapp" / "README.md",
         *(p for p in sorted((ROOT / "docs").rglob("*.md")) if "sources" not in p.parts)]
# Song files a page has the reader write: the page's own, found by its title, plays for each.
READERS_OWN = {"songs/my_song.yml": ("docs/how-to/create-an-arrangement.md", "My Song"),
               "songs/my_first_song.yml": ("docs/tutorials/command-line-2-first-song.md",
                                           "My First Song")}


def readers_own(path, folder):
    """The song file a page has the reader write at ``path``, written into ``folder``."""
    page, title = READERS_OWN[path]
    songs = [text for language, text in BLOCK.findall((ROOT / page).read_text(encoding="utf-8"))
             if language == "yaml" and (yaml.safe_load(text) or {}).get("title") == title]
    assert len(songs) == 1, f"{page} should show one song titled {title}"
    song = folder / Path(path).name
    song.write_text(songs[0], encoding="utf-8")
    return str(song)

# A fenced block, opening and closing fences paired; only the shell's are commands.
BLOCK = re.compile(r"^```(\w*)\n(.*?)^```", re.S | re.M)
SHELL = {"", "bash", "sh", "shell", "console"}
COMMAND = re.compile(r"^(?:\$ )?(?:\S*python\S* )?(?:\./)?(music_generator\.py)\s+(.+)")


def documented_commands():
    seen = set()
    for page in PAGES:
        for language, block in BLOCK.findall(page.read_text(encoding="utf-8")):
            if language not in SHELL:
                continue
            for line in block.replace("\\\n", " ").splitlines():
                command = COMMAND.match(line.strip())
                if not command or "..." in line or "…" in line:
                    continue  # not a command, or one with a part to fill in
                program, args = command[1], tuple(shlex.split(command[2], comments=True))
                if (program, args) not in seen:
                    seen.add((program, args))
                    yield pytest.param(program, args, id=f"{page.name}-{len(seen)}")


COMMANDS = list(documented_commands())


def test_the_docs_have_commands_to_check():
    # Guards the parsing: the guides that teach with commands still yield them.
    pages = {command.id.rsplit("-", 1)[0] for command in COMMANDS}
    assert {"command-line-1-first-groove.md", "write-chord-progressions.md", "save-and-export.md"} <= pages


@pytest.mark.parametrize("program, args", COMMANDS)
def test_a_documented_command_runs(program, args, tmp_path, monkeypatch, caplog):
    args = [readers_own(a, tmp_path) if a in READERS_OWN else a for a in args]
    if "--song" not in args:
        args += ["--seconds", "8"]  # enough to show it runs; some ask for 20 minutes
    monkeypatch.chdir(ROOT)
    monkeypatch.setattr(music_generator, "MIDI_DIR", tmp_path)
    monkeypatch.setattr(music_generator, "AUDIO_DIR", tmp_path / "audio")
    for tool in ("find_fluidsynth", "find_ffmpeg", "play", "change_volume"):
        monkeypatch.setattr(sound, tool, lambda *_: None)
    monkeypatch.setattr(sound, "choose_font", lambda *_: (Path("font.sf3"), None))
    monkeypatch.setattr(sound, "render_wav", lambda midi, wav, font: Path(wav).touch())
    monkeypatch.setattr(sound, "loudness", lambda wav: (-20.0, -6.0))
    monkeypatch.setattr(midiport, "output_names", lambda: ["IAC Driver Bus 1", "loopMIDI Port"])
    monkeypatch.setattr(midiport, "play", lambda midi, port: None)
    monkeypatch.setattr(sys, "argv", ["music_generator.py", *args])

    assert not music_generator.main()

    assert list(tmp_path.rglob("*.mid"))
    assert not [r.getMessage() for r in caplog.records if r.levelname == "WARNING"]


# Flags on these pages that aren't the generator's, and why that's right.
NOT_OURS = {"--port", "--app-dir"}  # the web server's
# ./start-webapp's own options, read from its `case` (--watch, --help).
START_WEBAPP = set(re.findall(r"^\s+(?:-\w\|)?(--[a-z][a-z-]*)\)", (ROOT / "start-webapp").read_text(), re.M))
GONE = {"--process": "stasis-and-function.md"}  # named as removed, on this page
FLAG = re.compile(r"(?<![\w-])--[a-z][a-z0-9-]*")


def test_every_flag_the_docs_name_exists():
    known = {flag for action in music_generator.build_parser()._actions
             for flag in action.option_strings}
    # Decision records list the alternatives they turned down; those were never flags.
    pages = [p for p in PAGES if "decisions" not in p.parts]
    unknown = {(page.name, flag) for page in pages
               for flag in FLAG.findall(page.read_text(encoding="utf-8"))
               if flag not in known | NOT_OURS | START_WEBAPP and GONE.get(flag) != page.name}
    assert not unknown
