"""params: overriding a song's drums. The parser, argument normalization and the other song overrides are
covered by test_seam.py and test_vamp.py."""



from musicgen.arrangement import build_events, build_spec
from musicgen.events import DrumHits
from musicgen.params import (
    build_parser, song_overrides_from_args)


# --- overriding a song ------------------------------------------------------------

def test_clearing_a_songs_library_groove_plays_its_pattern():
    args = build_parser().parse_args([])      # perc_main_key None, as the rack posts "none"
    overrides = song_overrides_from_args(args, lambda dest: dest == "perc_main_key")
    spec = build_spec({"defaults": {"perc": {"main": "wb", "main_key": "funk:4/4:med"}},
                       "sections": [{"name": "a", "keys": "C", "beats": 4}]}, overrides=overrides)
    assert len([e for e in build_events(spec)[0] if isinstance(e, DrumHits)]) == 1
