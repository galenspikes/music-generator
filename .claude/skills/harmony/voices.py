# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
"""Show what the four voices play for a progression, and how each one moves.

    venv/bin/python .claude/skills/harmony/voices.py "G::sus4add7, G::7, C::maj7" ["..."]

Every note has its degree above the chord's root. "=" is a note held from the
chord before. "left out" is what the chord has and four voices don't play;
``voicing: dense`` plays it all.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from musicgen.chord_tokens import key_roots, parse_colon_key_token  # noqa: E402
from musicgen.composition import build_chord_timeline  # noqa: E402

NOTES = "C Db D Eb E F Gb G Ab A Bb B".split()
DEGREES = "R b9 9 b3 3 4 #11 5 b13 13 b7 7".split()
VOICES = ("bass", "tenor", "alto", "soprano")


def degree(pc: int, chord) -> str:
    above = (pc - chord.root_pc) % 12
    if above == 3 and (chord.root_pc + 4) % 12 in chord.pcs:
        return "#9"  # beside a major third
    return DEGREES[above]


def voiced(keys: str) -> list[tuple[str, object, dict[str, int]]]:
    """(token, chord, MIDI note by voice) for each chord of ``keys``."""
    tokens = key_roots(keys)
    chords = [parse_colon_key_token(token) for token in tokens]
    if None in chords:
        sys.exit(f"{tokens[chords.index(None)]}: write the quality too, like C::maj7")
    timeline = build_chord_timeline(chords, float(len(chords)), 1.0, static=True)
    return [(token, chord, dict(zip(reversed(VOICES), notes)))
            for token, chord, (_when, _dur, notes) in zip(tokens, chords, timeline)]


def main(keys: str) -> None:
    print(f"{'':18}" + "".join(f"{voice:12}" for voice in VOICES) + "left out")
    before: dict[str, int] = {}
    for token, chord, notes in voiced(keys):
        cells = [f"{'=' if before.get(voice) == note else ''}{NOTES[note % 12]}{note // 12 - 1}"
                 f" ({degree(note, chord)})" for voice, note in ((v, notes[v]) for v in VOICES)]
        missing = [f"{NOTES[pc]} ({degree(pc, chord)})" for pc in chord.pcs
                   if pc not in {note % 12 for note in notes.values()}]
        print(f"{token:18}" + "".join(f"{cell:12}" for cell in cells) + ", ".join(missing))
        before = notes


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    for progression in sys.argv[1:]:
        main(progression)
        print()
