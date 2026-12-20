"""Every generator command the docs tell you to type runs, and without a
warning: a flag that is renamed or removed takes its examples with it."""

import re
import shlex
from pathlib import Path

import pytest

import music_generator
import render

ROOT = Path(__file__).resolve().parents[1]
# Plans and sources record what was once true; their commands are not instructions.
PAGES = [ROOT / "README.md", ROOT / "CLAUDE.md", ROOT / "webapp" / "README.md",
         *(p for p in sorted((ROOT / "docs").rglob("*.md"))
           if not {"design-notes", "sources"} & set(p.parts))]
# Song files a page has the reader write; one of ours stands in for each.
READERS_OWN = dict.fromkeys(("songs/my_song.yml", "songs/my_first_song.yml", "songs/track_01.yml"),
                            "tests/songs/tune.yml")

BLOCK = re.compile(r"```(?:bash|sh|shell|console)?\n(.*?)```", re.S)
COMMAND = re.compile(r"^(?:\$ )?(?:\S*python\S* )?(?:\./)?(music_generator\.py|play_music|render\.py)\s+(.+)")


def documented_commands():
    seen = set()
    for page in PAGES:
        for block in BLOCK.findall(page.read_text(encoding="utf-8")):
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
    assert len(COMMANDS) > 15


@pytest.mark.parametrize("program, args", COMMANDS)
def test_a_documented_command_runs(program, args, tmp_path, monkeypatch, caplog):
    if program != "music_generator.py":  # the audio wrapper takes its own flags first
        _, args = render.build_parser("audio").parse_known_args(args)
    args = [READERS_OWN.get(a, a) for a in args]
    if "--song" not in args:
        args += ["--seconds", "8"]  # enough to show it runs; some ask for 20 minutes
    monkeypatch.chdir(ROOT)
    monkeypatch.setattr(music_generator, "MIDI_DIR", tmp_path)
    monkeypatch.setattr(music_generator.sys, "argv", ["music_generator.py", *args, "--no-play"])

    assert not music_generator.main()

    assert list(tmp_path.rglob("*.mid"))
    assert not [r.getMessage() for r in caplog.records if r.levelname == "WARNING"]


# Flags on these pages that aren't the generator's or play_music's, and why that's right.
NOT_OURS = {"--port", "--app-dir"}  # the web server's
GONE = {"--process": "stasis-and-function.md"}  # named as removed, on this page
FLAG = re.compile(r"(?<![\w-])--[a-z][a-z0-9-]*")


def test_every_flag_the_docs_name_exists():
    known = {flag for parser in (music_generator.build_parser(), render.build_parser("audio"))
             for action in parser._actions for flag in action.option_strings}
    # Decision records list the alternatives they turned down; those were never flags.
    pages = [p for p in PAGES if "decisions" not in p.parts]
    unknown = {(page.name, flag) for page in pages
               for flag in FLAG.findall(page.read_text(encoding="utf-8"))
               if flag not in known | NOT_OURS and GONE.get(flag) != page.name}
    assert not unknown
