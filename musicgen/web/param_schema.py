# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
# https://github.com/galenspikes/music-generator
"""The web API's view of the CLI parameters, by introspection of
``build_parser()``: coercing a JSON spec into the namespace the engine takes,
and describing every controllable flag for the UI's rack (group, control,
ranges, help). Defaults and types always come from the parser itself, so no
list of flags is ever kept by hand.
"""

from __future__ import annotations

import argparse

from musicgen.arrangement import resolve_defaults
from musicgen.errors import SpecError
from musicgen.params import args_from_song_defaults, build_parser
from musicgen.suggest import not_one_of


class ParameterSchema:
    """The bridge between JSON specs and the CLI parser, by introspection.

    Owns both directions of the seam: **inbound**, coercing a JSON-decoded
    spec dict into an ``argparse.Namespace`` the engine accepts
    (:meth:`namespace_from_spec`); **outbound**, describing every
    controllable flag as a UI-renderable spec (:meth:`specs`). Defaults and
    types always come from ``build_parser()`` itself, so the API never
    hand-maintains a parallel list of flags.

    Presentation metadata (rack group, control kind, ranges) comes from the
    module-level PARAM_ANNOTATIONS, and HIDDEN_PARAMS hides CLI/render
    plumbing from :meth:`specs` — both looked up at call time so tests can
    patch them.
    """

    def actions_by_dest(self) -> dict[str, argparse.Action]:
        return {a.dest: a for a in build_parser()._actions if a.dest != "help"}

    @staticmethod
    def coerce(action: argparse.Action | None, value):
        """Coerce a JSON-decoded value to what the engine expects for this
        flag. Like the CLI, a value outside the flag's choices is an error."""
        if action is None or value is None:
            return value
        is_list = action.nargs in ("*", "+") or isinstance(action, argparse._AppendAction)
        if action.choices:
            for v in value if is_list and isinstance(value, (list, tuple)) else [value]:
                if v not in action.choices and not (is_list and v == ""):
                    raise SpecError(f"{action.dest}: {not_one_of(v, action.choices)}")
        if is_list:
            if isinstance(value, (list, tuple)):
                return [str(v) for v in value]
            if isinstance(value, str) and value.strip() == "":
                return []
            return [str(value)]
        if action.type is int:
            return int(value)
        if action.type is float:
            return float(value)
        if action.nargs == 0:  # store_true / store_false → boolean flag
            return bool(value)
        return value

    def namespace_from_spec(self, spec: dict) -> argparse.Namespace:
        """Start from the parser's full set of defaults, then apply spec
        overrides. Unknown keys are ignored rather than erroring (a 500)."""
        args = build_parser().parse_args([])
        actions = self.actions_by_dest()
        for key, value in (spec or {}).items():
            if not hasattr(args, key):
                continue  # unknown key: ignore rather than 500
            setattr(args, key, self.coerce(actions.get(key), value))
        return args

    def specs(self) -> list[dict]:
        """Every controllable CLI parameter as a UI-renderable spec dict.

        Any flag not annotated in PARAM_ANNOTATIONS still appears (group
        'More', inferred control), so the UI can never silently omit a real
        instrument control; HIDDEN_PARAMS is the one deliberate exception.
        See docs/design-notes/controllability-audit.md.
        """
        defaults = vars(build_parser().parse_args([]))
        out: list[dict] = []
        seen: set[str] = set()
        for action in build_parser()._actions:
            dest = action.dest
            if dest in ("help",) or dest in seen or dest in HIDDEN_PARAMS:
                continue
            seen.add(dest)
            out.append(self._param_spec(action, defaults.get(dest)))
        return out

    def _param_spec(self, action: argparse.Action, default) -> dict:
        dest = action.dest
        ann = PARAM_ANNOTATIONS.get(dest, {})
        choices = list(action.choices) if action.choices else None
        is_list = action.nargs in ("*", "+") or isinstance(action, argparse._AppendAction)
        if action.nargs == 0:
            kind = "bool"
        elif choices and is_list:
            kind = "multichoice"
        elif choices:
            kind = "choice"
        elif action.type is int:
            kind = "int"
        elif action.type is float:
            kind = "float"
        elif is_list:
            kind = "list"
        else:
            kind = "str"
        spec = {
            "name": dest,
            "flag": (action.option_strings or [dest])[-1],
            "kind": kind,
            "choices": choices,
            "default": default,
            # A UI-facing "why you'd use it" tooltip can override the terser CLI
            # help via PARAM_ANNOTATIONS["…"]["help"]; otherwise fall back to the
            # argparse help so every control still gets *some* explanation.
            "help": (ann.get("help") or action.help or "").strip(),
            "group": ann.get("group", "More"),
            "control": ann.get("control", self._default_control(kind, choices)),
        }
        for opt in ("min", "max", "step", "multiline"):
            if opt in ann:
                spec[opt] = ann[opt]
        return spec

    @staticmethod
    def _default_control(kind: str, choices) -> str:
        if kind == "bool":
            return "toggle"
        if kind == "multichoice":
            return "chips"
        if kind == "choice":
            return "segmented" if choices and len(choices) <= 4 else "dropdown"
        if kind == "int":
            return "slider"
        if kind == "float":
            return "knob"
        if kind == "list":
            return "taglist"
        return "text"


_SCHEMA = ParameterSchema()


def namespace_from_spec(spec: dict) -> argparse.Namespace:
    """The engine's namespace for a JSON spec. See
    :meth:`ParameterSchema.namespace_from_spec`."""
    return _SCHEMA.namespace_from_spec(spec)


def song_values(song: dict) -> dict:
    """What a song document itself sets each parameter to: the values the rack
    shows for it, and the ones :func:`generator_api.generate` compares a spec
    against to find what the user changed."""
    return args_from_song_defaults(resolve_defaults(song))


def parameter_schema() -> list[dict]:
    """Every controllable CLI parameter as a UI-renderable spec, derived from
    build_parser. See :class:`ParameterSchema`."""
    return _SCHEMA.specs()


# Baggage cut from the webapp control surface (controllability-audit.md):
# CLI/render plumbing that isn't an instrument control. The underlying flags
# still work on the CLI and in song YAML — see parameter_schema()'s docstring.
HIDDEN_PARAMS: set[str] = {
    "out", "no_play", "song", "sf2", "perc_lib", "overwrite",
    # --vamp is a shorthand over controls the rack already shows (keys,
    # SATB style, percussion); the UI sets those directly.
    "vamp",
}

# Presentation metadata: which rack panel a flag lives in, its control, ranges.
# Completeness is guaranteed by parameter_schema's catch-all, so this only needs
# to grow when we want nicer placement — never to keep the UI in sync.
PARAM_ANNOTATIONS: dict[str, dict] = {
    # Engine
    "seconds": {"group": "Engine", "control": "slider", "min": 4, "max": 600, "step": 2,
                "help": "How long the piece runs, in seconds. (Songs use their "
                        "own per-section lengths, so this is ignored for them.)"},
    "bpm": {"group": "Engine", "control": "slider", "min": 40, "max": 300, "step": 1,
            "help": "Tempo, in beats per minute — higher is faster."},
    "seed": {"group": "Engine", "control": "int", "min": 0, "max": 999999,
             "help": "The random seed. Same seed + same settings replays the "
                     "exact same music; change it (or hit ⚄ new take) for a "
                     "fresh variation."},
    "chord_len": {"group": "Engine", "control": "segmented",
                  "help": "How long each chord rings before the next: q=quarter, "
                          "e=eighth, s=sixteenth, h=half. Shorter = busier."},
    # Harmony
    "keys": {"group": "Harmony", "control": "text", "multiline": True,
             "help": "The chord progression, in the token grammar (e.g. "
                     "'C::maj7, A::min9, D::min7, G::13'). The heart of the patch. "
                     "Cycled to fill the piece; empty holds the home chord (Cmaj7). "
                     "Ignored if Random Roots is on."},
    "keys_preset": {"group": "Harmony", "control": "text"},
    "random_roots": {"group": "Harmony", "control": "bool",
                     "help": "Ignore Keys and shuffle a circle-of-fifths for the "
                             "chord roots instead — a new take every run."},
    "full_progression": {"group": "Harmony", "control": "bool",
                         "help": "Play the roots through once with no looping — "
                                 "your Keys chart, or the full circle-of-fifths "
                                 "if Keys is empty — instead of cycling."},
    "chords": {"group": "Harmony", "control": "chips",
               "help": "When no explicit keys are given, the chord families the "
                       "generator draws from (triads, sevenths, quartal, …)."},
    "chords_order": {"group": "Harmony", "control": "segmented",
                     "help": "With several chord families on, how the next chord "
                             "is chosen: random, or round-robin (cycles through "
                             "them in turn)."},
    "chord_interrupters": {"group": "Harmony", "control": "taglist"},
    "chord_fill_rate": {"group": "Harmony", "control": "knob", "min": 0, "max": 1, "step": 0.01,
                        "help": "0 = every chord plays straight; higher = chord "
                                "'interrupter' motifs break up the changes more often."},
    # Voicing
    "voicing": {"group": "Voicing", "control": "segmented",
                "help": "SATB = clean 4-voice harmony. Dense = sounds every chord "
                        "tone across the register (lush 11ths/13ths, clusters) on "
                        "one timbre — richer and more complex."},
    "satb_style": {"group": "Voicing", "control": "segmented",
                   "help": "Block = re-voice a fresh chord each hit. Static = "
                           "hold one voicing (no wobble). Counterpoint / arpeggio "
                           "= flowing, independent melodic lines."},
    "instrument": {"group": "Voicing", "control": "text",
                   "help": "The sound for the harmony — a name alias like 'epiano' "
                           "or 'strings', or a raw GM program number 0–127."},
    "voice_instrument": {"group": "Voicing", "control": "taglist"},
    "counterpoint_step": {"group": "Voicing", "control": "knob", "min": 0.1, "max": 2, "step": 0.05,
                          "help": "How fast counterpoint lines move, in beats per "
                                  "note — lower is faster and busier. "
                                  "(Counterpoint style only.)"},
    "counterpoint_suspension_prob": {"group": "Voicing", "control": "knob", "min": 0, "max": 1, "step": 0.01,
                                     "help": "Chance a voice holds its note through "
                                             "a chord change (a suspension) for "
                                             "tension. 0 = never, 1 = always."},
    "counterpoint_anticipation_prob": {"group": "Voicing", "control": "knob", "min": 0, "max": 1, "step": 0.01,
                                       "help": "Chance a voice moves early into the "
                                               "next chord (an anticipation). "
                                               "0 = never, 1 = always."},
    # Bass
    "bass_style": {"group": "Bass", "control": "dropdown",
                   "help": "How the bass line is built: 'follow' tracks the "
                           "harmony, or pick an independent line (root, octaves, "
                           "fifths, walking, arp). 'none' drops the bass entirely."},
    "bass_step": {"group": "Bass", "control": "knob", "min": 0.125, "max": 2, "step": 0.125,
                  "help": "Bass note speed, in beats: 0.5 = eighths, 1 = quarters. "
                          "(Ignored when bass style is 'follow'.)"},
    # Melody
    "melody": {"group": "Melody", "control": "text", "multiline": True,
               "help": "A hand-written top line in scale degrees (e.g. "
                       "'q1 q3 q5 h1'); loops to fill the piece, key inferred "
                       "from the chords. Leave empty for no lead."},
    "melody_relative": {"group": "Melody", "control": "segmented",
                        "help": "Degrees resolve against the section key, or "
                                "anchor to each chord's root so the motif refits "
                                "every chord."},
    "melody_octave": {"group": "Melody", "control": "slider", "min": 2, "max": 8, "step": 1,
                      "help": "Which octave the melody sits in — higher is brighter."},
    "melody_transform": {"group": "Melody", "control": "segmented",
                         "help": "Apply a classic transform to the line: invert "
                                 "(flip up/down), retrograde (reverse), or augment "
                                 "(stretch)."},
    "melody_key": {"group": "Melody", "control": "text"},
    "melody_mode": {"group": "Melody", "control": "text"},
    # Percussion
    "perc_main": {"group": "Percussion", "control": "text", "multiline": True,
                  "help": "The main drum loop, as tokens (e.g. 'qk, eh, qc, eh'). "
                          "Leave empty for no drums."},
    "perc_interrupters": {"group": "Percussion", "control": "taglist",
                          "help": "Fill motifs that occasionally break up the main "
                                  "loop; how often is set by perc fill rate."},
    "perc_stages": {"group": "Percussion", "control": "taglist"},
    "perc_fill_rate": {"group": "Percussion", "control": "knob", "min": 0, "max": 1, "step": 0.01,
                       "help": "0 = a locked, repeating groove; higher = drums swap "
                               "in fill motifs more often. 1 = constantly changing."},
    "perc_fill_curve": {"group": "Percussion", "control": "text"},
    "perc_main_key": {"group": "Percussion", "control": "text",
                      "help": "Pick a named groove from the percussion library "
                              "instead of typing a pattern."},
    "perc_intr_keys": {"group": "Percussion", "control": "taglist"},
    # Dynamics
    "velocity_mode_chords": {"group": "Dynamics", "control": "segmented",
                             "help": "How hard chords are struck: uniform (even), "
                                     "random, or human (subtle natural variation). "
                                     "Reach for human on organic jazz or classical."},
    "velocity_mode_drums": {"group": "Dynamics", "control": "segmented",
                            "help": "How hard drums are struck: uniform (even), "
                                    "random, or human (subtle natural variation). "
                                    "human keeps a live-drummer feel; uniform suits "
                                    "electronic grooves."},
    "swing": {"group": "Dynamics", "control": "knob", "min": 0, "max": 0.75, "step": 0.01,
              "help": "Delays each off-beat for a swung feel. 0 = straight "
                      "eighths, 0.5 = triplet swing."},
    "pan_spread": {"group": "Dynamics", "control": "knob", "min": 0, "max": 1, "step": 0.01,
                   "help": "Spreads the voices across the stereo field. "
                           "0 = centered, 1 = wide."},
    # Render
    "split_stems": {"group": "Render", "control": "toggle",
                    "help": "On = each voice on its own MIDI track/channel (needed "
                            "for per-voice instruments & independent bass). "
                            "Off = merge into one track."},
}
