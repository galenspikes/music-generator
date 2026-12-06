# How to explore the demo library

*Goal: play the curated demos and browse what's rendered.*

## Demo library

Two kinds of demo live in the repo:

- **Songs** — full multi-section arrangements in `songs/*.yml` (the "press
  demo" tunes). The flagship is **Kiss On My List**.
- **Presets** — capability showcases in `tools/song_cookbook.py` that demo
  the things a song file can't: dense/exotic voicing, counterpoint, and
  evolving percussion.

```bash
make demo                          # play the flagship (Kiss On My List)
make gallery                       # render the highlight set to site/assets/midi

venv/bin/python music_generator.py --song songs/kiss.yml --out kiss --no-play
./play_music --sf2 SoundFonts/arachno.sf2 --song songs/isnt_she_lovely.yml
```

A preset's args live in `tools/song_cookbook.py`; run one directly:

```bash
venv/bin/python -c "
from tools.song_cookbook import resolve_recipe, format_command
_, payload = resolve_recipe('dense_colors')
print(format_command(payload['args']))
"
# then paste the printed args after music_generator.py or play_music
```

Songs: `kiss`, `autumn_leaves`, `girl_from_ipanema`, `isnt_she_lovely`,
`riders_on_the_storm`, `whiter_shade_of_pale`, `yesterday`. Several carry a
real melody line (scale-degree grammar) on top of the arrangement.

Presets: `dense_colors`, `counterpoint`, `bach_prelude`, `bach_counterpoint`,
`perc_evolution`, `salsa`, `rock`, `rnb`.

## Theory demos

A third kind: **33 short theory demos** in `library/theory_demos.json`, one
harmonic idea each — the Tristan, Mystic and Hendrix chords, the augmented
sixths and the Neapolitan, tritone substitution, Coltrane changes, the lament
bass, planing, pedal point, the modes, and more. In the web instrument they're
the **Theory ·** folders in the Library (collapsed; typing in the filter opens
them). Drums are off in all of them — they illustrate harmony. On the CLI, each entry's `args` are plain `music_generator.py` flags:

```bash
venv/bin/python -c "
import json; d = {x['slug']: x for x in json.load(open('library/theory_demos.json'))['demos']}
print(' '.join(repr(a) if ' ' in a else a for a in d['tritone-substitution']['args']))
"
# -> --instrument jazzguitar --bpm 100 --seconds 24 --keys 'D::min7, Db::7, C::maj7' --no-perc
```

`tests/test_theory_demos.py` renders every one and pins the musical claim of
several (the lament's A–G–F–E bass, D♭7 as the tritone sub of G7, …).

A browser-playable gallery (rendered MIDI, no SoundFont needed) is the
[showcase site](https://galenspikes.github.io/music-generator/), built from
`site/` in the repo — regenerate it with `make gallery`
(runs `python -m tools.render_gallery`).

Add your own preset to `tools/song_cookbook.py`:

```python
"my_style": {
    "title": "My Custom Style",
    "description": "A unique musical approach",
    "args": ["--chords", "extended-chords", "--satb-style", "counterpoint"],
}
```

## See also

- [Create an arrangement](create-an-arrangement.md)
- [Render audio](render-audio.md)
