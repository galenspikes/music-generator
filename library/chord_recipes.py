# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
# https://github.com/galenspikes/music-generator
"""Chord recipe catalogue for the FluidSynth music generator.

Each entry maps a short recipe name to semitone offsets relative to the chord
root. The lists stay minimal so voicing logic can choose inversions, drop
notes, or extend as needed. ``FAMILIES`` groups them for showing, and the comment
beside each entry describes it.
"""

import re
from pathlib import Path

CHORD_RECIPES: dict[str, list[int]] = {
    "maj": [0, 4, 7],  # Major triad
    "min": [0, 3, 7],  # Minor triad
    "dim": [0, 3, 6],  # Diminished triad
    "aug": [0, 4, 8],  # Augmented triad

    "7": [0, 4, 7, 10],  # Dominant 7
    "maj7": [0, 4, 7, 11],  # Major 7
    "min7": [0, 3, 7, 10],  # Minor 7
    "mmaj7": [0, 3, 7, 11],  # Minor-major 7
    "hdim7": [0, 3, 6, 10],  # Half-diminished 7 (ø7)
    "m7b5": [0, 3, 6, 10],  # Alias: half-diminished 7
    "wdim7": [0, 3, 6, 9],  # Fully diminished 7 (°7)
    "dim7": [0, 3, 6, 9],  # Alias: fully diminished 7

    "sus2": [0, 2, 7],  # sus2 triad
    "sus4": [0, 5, 7],  # sus4 triad
    "sus2add7": [0, 2, 7, 10],  # sus2 with b7
    "sus4add7": [0, 5, 7, 10],  # sus4 with b7

    "majadd6": [0, 4, 7, 9],  # add6 / add13
    "majadd9": [0, 4, 7, 14],  # add9
    "majaddb9": [0, 4, 7, 13],  # add♭9
    "majadd#9": [0, 4, 7, 15],  # add♯9
    "majadd11": [0, 4, 7, 17],  # add11
    "majadd#11": [0, 4, 7, 18],  # add♯11
    "majaddb13": [0, 4, 7, 20],  # add♭13
    "majadd13": [0, 4, 7, 21],  # add13
    "maj7add9": [0, 4, 7, 11, 14],  # maj7 with added 9 (alias of maj9)

    "minadd6": [0, 3, 7, 9],  # m(add6)
    "minadd9": [0, 3, 7, 14],  # m(add9)
    "minadd11": [0, 3, 7, 17],  # m(add11)

    "9": [0, 4, 7, 10, 14],  # Dominant 9
    "maj9": [0, 4, 7, 11, 14],  # Major 9
    "min9": [0, 3, 7, 10, 14],  # Minor 9
    "11": [0, 4, 7, 10, 14, 17],  # Dominant 11
    "13": [0, 4, 7, 10, 14, 21],  # Dominant 13
    "min11": [0, 3, 7, 10, 14, 17],  # Minor 11
    "min13": [0, 3, 7, 10, 14, 21],  # Minor 13

    "7b5": [0, 4, 6, 10],  # 7♭5
    "7#5": [0, 4, 8, 10],  # 7♯5
    "7b9": [0, 4, 7, 10, 13],  # 7♭9
    "7#9": [0, 4, 7, 10, 15],  # 7♯9
    "7b11": [0, 4, 7, 10, 16],  # 7♭11 (a.k.a. 7♯4)
    "7#11": [0, 4, 7, 10, 18],  # 7♯11
    "7b13": [0, 4, 7, 10, 20],  # 7♭13
    "7#13": [0, 4, 7, 10, 22],  # 7♯13
    "7alt": [0, 4, 6, 8, 10, 13, 15],  # Altered collection (♭5,♯5,♭9,♯9)

    "split3": [0, 3, 4, 7],  # Major/minor blend
    "maj7split3": [0, 3, 4, 7, 11],  # Maj7 with split 3rd
    "7split3": [0, 3, 4, 7, 10],  # Dom7 with split 3rd

    "5": [0, 7],  # Power chord (root + fifth)
    "5add8": [0, 7, 12],  # Power chord with octave
    "5add9": [0, 7, 14],  # Power chord with added 9

    "it6": [0, 4, 10],  # Italian augmented sixth
    "fr6": [0, 4, 6, 10],  # French augmented sixth
    "ger6": [0, 4, 7, 10],  # German augmented sixth (Ab C Eb F#: a dom7 by sound)
    "n6": [0, 4, 7],  # Neapolitan: major triad on ♭II (first inversion: Db:1:n6)

    "quartal": [0, 5, 10],  # Stacked fourths
    "quartal7": [0, 5, 10, 15],  # Four stacked fourths
    "quintal": [0, 7, 14],  # Stacked fifths
    "so_what": [0, 5, 10, 15, 19],  # "So What": three fourths capped by a major third
    "lydian_stack": [0, 4, 6, 11],  # Lydian-flavoured maj7(#11)

    "tristan": [0, 6, 10, 15],  # Wagner Tristan chord (enharmonic set)
    "mystic": [0, 2, 4, 6, 9, 10],  # Scriabin mystical hexachord
    "whole_tone": [0, 2, 4, 6, 8, 10],  # Whole-tone scale segment
    "petrushka": [0, 4, 7, 18, 22, 25],  # Stravinsky: C major under F# major
    "augurs": [0, 4, 7, 11, 15, 18, 21],  # Stravinsky "Augurs of Spring": Eb7 over Fb (E) major

    "messiaen_resonance": [0, 4, 7, 10, 14, 18,
                           21],  # Resonance chord (prior to mod-12)
    "messiaen_resonance_pc": [0, 4, 7, 10, 2, 6, 9],  # Resonance reduced mod 12
    "messiaen_dom": [0, 2, 4, 6, 9, 10],  # Symmetric dominant colour

    "tone_cluster_3": [0, 1, 2],  # Three-note chromatic cluster
    "tone_cluster_4": [0, 1, 2, 3],  # Four-note chromatic cluster
    "tone_cluster_5": [0, 1, 2, 3, 4],  # Five-note chromatic cluster
    "chromatic_cluster": [0, 1, 2, 3, 4],  # Alias: five-note cluster
    "diatonic_cluster": [0, 2, 4, 5, 7],  # Pentachord inside diatonic set
    "bartok": [0, 3, 6, 9],  # Symmetric diminished tetrachord
    "octatonic_tet": [0, 3, 6, 9],  # Alias for diminished tetrachord
    "wholetone_tet": [0, 2, 4, 6],  # Four-note whole-tone subset

    "add4": [0, 4, 5, 7],  # Maj triad with added 4th (pop colour)
    "sus2add6": [0, 2, 7, 9],  # Airy guitar voicing
    "maj7#11": [0, 4, 7, 11, 18],  # Fusion/film maj7(♯11)
    "min7#11": [0, 3, 7, 10, 18],  # Modal minor (Dorian) colour
    "min7add9": [0, 3, 7, 10, 14],  # Minor7(add9)

    "lyd-dom": [0, 4, 6, 10],  # Compact lydian dominant flavour
}

# The families the recipes are shown in, in order: by the instrument's chord picker, its
# Docs tab and the chord reference (tools/chord_reference.py). Every recipe is in exactly
# one; recipe_catalog() fails otherwise.
FAMILIES: list[tuple[str, list[str]]] = [
    ("Triads", ["maj", "min", "dim", "aug"]),
    ("Seventh chords",
     ["7", "maj7", "min7", "mmaj7", "hdim7", "m7b5", "wdim7", "dim7"]),
    ("Suspended", ["sus2", "sus4", "sus2add7", "sus4add7"]),
    ("Added-tone (major)",
     ["majadd6", "majadd9", "majaddb9", "majadd#9", "majadd11", "majadd#11",
      "majaddb13", "majadd13", "maj7add9"]),
    ("Added-tone (minor)", ["minadd6", "minadd9", "minadd11"]),
    ("Extended", ["9", "maj9", "min9", "11", "13", "min11", "min13"]),
    ("Altered dominants",
     ["7b5", "7#5", "7b9", "7#9", "7b11", "7#11", "7b13", "7#13", "7alt"]),
    ("Split third", ["split3", "maj7split3", "7split3"]),
    ("Power chords", ["5", "5add8", "5add9"]),
    ("Augmented sixths & Neapolitan", ["it6", "fr6", "ger6", "n6"]),
    ("Quartal & modern",
     ["quartal", "quartal7", "quintal", "so_what", "lydian_stack"]),
    ("Famous & iconic", ["tristan", "mystic", "whole_tone", "petrushka", "augurs"]),
    ("Messiaen-inspired",
     ["messiaen_resonance", "messiaen_resonance_pc", "messiaen_dom"]),
    ("Clusters & symmetry",
     ["tone_cluster_3", "tone_cluster_4", "tone_cluster_5", "chromatic_cluster",
      "diatonic_cluster", "bartok", "octatonic_tet", "wholetone_tet"]),
    ("Colours & utilities",
     ["add4", "sus2add6", "maj7#11", "min7#11", "min7add9", "lyd-dom"]),
]

_NOTE_NAMES = ["C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B"]

_ENTRY_RE = re.compile(
    r'"(?P<name>[^"]+)"\s*:\s*\[(?P<ints>[^\]]*)\]\s*,?[ \t]*(?:#[ \t]*(?P<desc>[^\n]*))?'
)


def recipe_catalog() -> list[dict]:
    """Every recipe, family by family: its family, the description beside it in this
    file, its intervals and its notes from C. The instrument's chord picker and Docs tab
    show it (``/api/recipes``); the chord reference uses the same families."""
    listed = [name for _, names in FAMILIES for name in names]
    missing = sorted(set(CHORD_RECIPES) - set(listed))
    unknown = [name for name in listed if name not in CHORD_RECIPES]
    twice = sorted({name for name in listed if listed.count(name) > 1})
    if missing or unknown or twice:
        raise ValueError(f"FAMILIES is out of step with CHORD_RECIPES: missing={missing} "
                         f"unknown={unknown} twice={twice}")
    source = Path(__file__).read_text(encoding="utf-8")
    described = {m.group("name"): (m.group("desc") or "").strip()
                 for m in _ENTRY_RE.finditer(source) if m.group("name") in CHORD_RECIPES}
    return [{
        "name": name,
        "category": family,
        "description": described.get(name, ""),
        "intervals": CHORD_RECIPES[name],
        "notes": [_NOTE_NAMES[i % 12] for i in CHORD_RECIPES[name]],
    } for family, names in FAMILIES for name in names]
