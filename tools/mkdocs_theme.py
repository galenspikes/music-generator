# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
"""A MkDocs hook: the docs site gets the one palette, the fonts and the icon.

``webapp/shared/theme.css``, its fonts and ``icon.svg`` are added to the docs build as
``assets/capricorn/``, so the docs read the same theme as every other page, and a
local build looks like the public one (as ``make chords`` writes the theme into the
chord reference). ``docs/stylesheets/capricorn.css`` gives Material's settings its
colors and fonts.
"""

from pathlib import Path

from mkdocs.structure.files import File

SHARED = Path(__file__).resolve().parents[1] / "webapp" / "shared"
INTO = "assets/capricorn"


def on_files(files, config):
    """Add the theme, every font file beside it as theme.css expects them, and the icon."""
    theme = [SHARED / "theme.css", SHARED / "icon.svg", *sorted((SHARED / "fonts").iterdir())]
    for path in theme:
        uri = f"{INTO}/{path.relative_to(SHARED).as_posix()}"
        files.append(File.generated(config, uri, abs_src_path=str(path)))
    return files
