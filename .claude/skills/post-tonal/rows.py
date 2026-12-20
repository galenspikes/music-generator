# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
"""The four forms of a twelve-tone row, as notes and as ``melody`` tokens.

    venv/bin/python .claude/skills/post-tonal/rows.py "Bb E Gb Eb F A D Db G Ab B C"

The tokens are eighth notes in scale degrees of C major. Every form starts on the
row's first note (P, I) or ends on it (R, RI). Give the durations and octaves
yourself. Also named: the chords its neighboring notes make, if the engine has them.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from library.chord_recipes import CHORD_RECIPES  # noqa: E402
from musicgen.notes import parse_key_name  # noqa: E402

NOTES = "C Db D Eb E F Gb G Ab A Bb B".split()
IN_C = "1 b2 2 b3 3 4 #4 5 b6 6 b7 7".split()


def forms(row: list[int]) -> dict[str, list[int]]:
    inverted = [(2 * row[0] - pc) % 12 for pc in row]
    return {"P": row, "I": inverted, "R": row[::-1], "RI": inverted[::-1]}


def tokens(row: list[int]) -> str:
    return " ".join(f"e{IN_C[pc]}" for pc in row)


def chords(row: list[int], size: int) -> list[str]:
    """Each group of ``size`` neighbors that is a chord here, as a token."""
    found = []
    for at in range(len(row) - size + 1):
        group = set(row[at:at + size])
        found += [f"notes {at + 1}-{at + size}: {NOTES[root]}::{name}"
                  for name, offsets in CHORD_RECIPES.items() for root in group
                  if {(root + offset) % 12 for offset in offsets} == group]
    return found


def main(text: str) -> None:
    row = [parse_key_name(name)[0] for name in text.replace(",", " ").split()]
    if sorted(row) != list(range(12)):
        sys.exit("A row has each of the twelve notes once. Missing: "
                 + (", ".join(NOTES[pc] for pc in range(12) if pc not in row) or "none")
                 + f"; {len(row)} given.")
    for name, form in forms(row).items():
        print(f"{name:3}{' '.join(f'{NOTES[pc]:2}' for pc in form)}\n   {tokens(form)}")
    for size in (3, 4):
        print(f"\nChords of {size}:", *(chords(row, size) or ["none that the engine has"]), sep="\n   ")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
