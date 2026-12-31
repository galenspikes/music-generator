# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
"""The symbols IBM Plex doesn't have, shipped beside it, so they look the same everywhere.

The copy of Plex in ``webapp/shared/fonts/`` is its Latin part: no ▸ ♫ ⚙ ⤓ ♭ and the
like. Left to each system's own fonts, they look different on a Mac and on Linux, and
the buttons they're on differ in height. This finds every character the instrument,
the site, the docs and the engine's messages use that Plex lacks, takes each from a
Noto font (SIL Open Font License, at the commit below), and writes one small subset of
each font it takes from into ``webapp/shared/fonts/``, with their ``@font-face`` lines
in ``webapp/shared/theme.css``. Their line height is Plex's, so a symbol never makes a
line taller. Run it after adding a symbol (``tests/test_theme.py`` says when):

    venv/bin/python tools/symbol_font.py
"""

import copy
import html
import io
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
FONTS = REPO / "webapp" / "shared" / "fonts"
THEME = REPO / "webapp" / "shared" / "theme.css"
# github.com/google/fonts, where Noto's fonts are published, at the commit these come from.
COMMIT = "d50d12f162efc7bde4ce60f64b03949c56c9f317"
SOURCES = {
    "sansmono": ("ofl/notosansmono/NotoSansMono[wdth,wght].ttf", {"wdth": 100, "wght": 400}),
    "music": ("ofl/notomusic/NotoMusic-Regular.ttf", {}),
    "symbols2": ("ofl/notosanssymbols2/NotoSansSymbols2-Regular.ttf", {}),
    "math": ("ofl/notosansmath/NotoSansMath-Regular.ttf", {}),
    "symbols": ("ofl/notosanssymbols/NotoSansSymbols[wght].ttf", {"wght": 400}),
    "emoji": ("ofl/notoemoji/NotoEmoji[wght].ttf", {"wght": 400}),
}
# Two families, one beside Plex Sans and Serif and one beside Plex Mono: the first source
# that has a character gives it, except that emoji (past U+1F000) come from Noto Emoji, so
# they're drawn alike. Beside Mono, monospaced first, so arrows, box drawing and triangles
# keep a code block's columns; beside the others, drawn to sit in running text.
FAMILIES = {
    "Capricorn Symbols": ("capricorn-symbols", ["music", "symbols2", "math", "symbols", "sansmono", "emoji"]),
    "Capricorn Symbols Mono": ("capricorn-symbols-mono", ["sansmono", "music", "symbols2", "math", "symbols", "emoji"]),
}
# What people read: the instrument, the site, the docs (its Docs tab shows them) and the
# engine, whose messages and chord names the instrument shows.
SHOWN = ["webapp/frontend/src", "webapp/frontend/index.html", "webapp/shared", "site", "docs",
         "musicgen", "library", "webapp/backend"]
TEXT = (".js", ".jsx", ".mjs", ".css", ".html", ".md", ".py", ".json", ".yml")
START = "/* Symbols Plex hasn't, from Noto: tools/symbol_font.py writes these. */"
END = "/* End of the symbols. */"
# Escapes in code and pages: \\uXXXX (a pair of them past U+FFFF), \\u{X}, &#N; &#xX; &name;
ESCAPE = re.compile(r"\\u(d[89ab][0-9a-f]{2})\\u(d[c-f][0-9a-f]{2})|\\u([0-9a-f]{4})|\\u\{([0-9a-f]+)\}"
                    r"|&#(\d+);|&#x([0-9a-f]+);|&[a-z]+[0-9]*;", re.IGNORECASE)


def _decoded(match: re.Match) -> str:
    high, low, four, braced, decimal, hexa = match.groups()
    if high:
        return chr(0x10000 + ((int(high, 16) - 0xD800) << 10) + int(low, 16) - 0xDC00)
    if four or braced:
        return chr(int(four or braced, 16))
    if decimal or hexa:
        return chr(int(decimal) if decimal else int(hexa, 16))
    return html.unescape(match[0])


def characters_shown() -> dict[str, list[str]]:
    """Every character past ASCII in what people read, with the files it's in."""
    listed = subprocess.run(["git", "ls-files", *SHOWN], cwd=REPO, capture_output=True,
                            text=True, check=True).stdout.split()
    found: dict[str, list[str]] = {}
    for name in listed:
        if not name.endswith(TEXT) or name.startswith("webapp/shared/fonts/"):
            continue
        text = (REPO / name).read_text(encoding="utf-8")
        for ch in set(text) | set("".join(_decoded(m) for m in ESCAPE.finditer(text))):
            if ord(ch) > 127 and not ch.isspace() and ch.isprintable():
                found.setdefault(ch, []).append(name)
    return found


def cmap(path: Path) -> set[int]:
    from fontTools.ttLib import TTFont  # requirements-dev.txt
    return set(TTFont(path).getBestCmap())


def plex() -> set[int]:
    return set().union(*(cmap(p) for p in FONTS.glob("ibm-plex-*.woff2")))


def symbol_files() -> list[Path]:
    return sorted(FONTS.glob("capricorn-symbols-*.woff2"))


def missing() -> dict[str, list[str]]:
    """What people read that neither Plex nor the symbol files have."""
    have = plex().union(*(cmap(p) for p in symbol_files() if p.is_file()))
    return {ch: files for ch, files in characters_shown().items() if ord(ch) not in have}


def _ranges(codes: list[int]) -> str:
    runs: list[list[int]] = []
    for code in sorted(codes):
        if runs and code == runs[-1][1] + 1:
            runs[-1][1] = code
        else:
            runs.append([code, code])
    return ", ".join(f"U+{a:X}" if a == b else f"U+{a:X}-{b:X}" for a, b in runs)


def build() -> None:
    from fontTools import subset
    from fontTools.ttLib import TTFont
    from fontTools.varLib import instancer

    have = plex()
    wanted = sorted(ord(ch) for ch in characters_shown() if ord(ch) not in have)
    fonts = {}
    for name, (path, axes) in SOURCES.items():
        url = f"https://github.com/google/fonts/raw/{COMMIT}/{path.replace('[', '%5B').replace(']', '%5D')}"
        with urllib.request.urlopen(url) as answer:
            font = TTFont(io.BytesIO(answer.read()), recalcTimestamp=False)
        fonts[name] = instancer.instantiateVariableFont(font, axes) if axes else font
    def has(name, code):
        # Noto Sans Mono draws some shapes two columns wide (▶ ◇): not those, from it.
        glyph = fonts[name].getBestCmap().get(code)
        return glyph is not None and (name != "sansmono" or fonts[name]["hmtx"][glyph][0] <= 600)

    for old in symbol_files():
        old.unlink()
    faces = []
    for family, (prefix, order) in FAMILIES.items():
        def source(code, order=order):
            first = ["emoji"] if code >= 0x1F000 else []
            return next((n for n in first + order if has(n, code)), None)
        given = {code: source(code) for code in wanted}
        if None in given.values():
            sys.exit("No Noto font here has " + " ".join(f"U+{c:04X} {chr(c)}" for c, n in given.items() if n is None))
        for name in order:
            mine = [code for code, giver in given.items() if giver == name]
            if not mine:
                continue
            font = copy.deepcopy(fonts[name])
            options = subset.Options()
            options.flavor = "woff2"
            options.layout_features = []
            options.name_IDs = ["*"]  # its copyright and licence stay with it
            cut = subset.Subsetter(options)
            cut.populate(unicodes=mine)
            cut.subset(font)
            out = FONTS / f"{prefix}-{name}.woff2"
            font.flavor = "woff2"
            font.save(out)
            faces.append(f'@font-face {{ font-family: "{family}"; font-style: normal; font-weight: 400; '
                         f'font-display: swap; src: url("fonts/{out.name}") format("woff2"); '
                         f"unicode-range: {_ranges(mine)}; "
                         "ascent-override: 102.5%; descent-override: 27.5%; line-gap-override: 0%; }")
            print(f"{out.name}: {len(mine)} characters, {out.stat().st_size} bytes")
    theme = THEME.read_text(encoding="utf-8")
    block = "\n".join([START, *faces, END])
    THEME.write_text(re.sub(re.escape(START) + r".*?" + re.escape(END), lambda _: block, theme,
                            flags=re.DOTALL), encoding="utf-8")


if __name__ == "__main__":
    build()
