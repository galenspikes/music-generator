# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
# https://github.com/galenspikes/music-generator
"""Every generation setting, stated once: :data:`SETTINGS`.

A :class:`Setting` says what a setting is called, what values it takes, its
default, what it does, where it sits on the web rack and where it lives in a
song file. The CLI's flags (:func:`params.build_parser`), the web app's controls
(:func:`musicgen.web.param_schema.parameter_schema`) and the song format's
shared settings (:mod:`musicgen.song_schema`) are all generated from the table,
so adding a setting means adding an entry here and the engine code that reads it.

Out-of-range numbers are not errors: :func:`clamp_settings` moves them to the
nearest limit and says so. Names that don't exist and text where a number
belongs have no nearest value, so those are.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Callable, Union

from musicgen.chord_tokens import key_roots
from musicgen.composition import CHORD_FAMILIES, CHORD_ORDERS
from musicgen.errors import SpecError
from musicgen.feel import FEEL_PRESETS
from musicgen.ground import HOME
from musicgen.lead import LEAD_DEFAULTS, LEAD_REGISTERS
from musicgen.notes import DRUM_VOLUME, DUR_MAP, MIX_CONTROLS, MIX_PARTS, PEDALS, VOICE_ORDER, VOICE_VOLUME
from musicgen.ramp import ends, highest, is_path
from musicgen.suggest import not_one_of
from musicgen.voicing import BASS_STYLES, SATB_STYLES

__all__ = ["Text", "Flag", "Number", "NumberOrPath", "Choice", "ListOf", "Kind", "Rack", "Setting",
           "SETTINGS", "read_value", "clamp", "clamp_text", "out_of_range",
           "clamp_settings", "Needs", "split_stems_on", "idle_reasons", "idle_settings",
           "feel_settings", "mix_of", "mix_entries", "PROGRAM"]


# --- the kinds of value --------------------------------------------------------------

@dataclass(frozen=True)
class Text:
    """Free text: a pattern, a name, a path. ``numbers`` limits the numbers
    written in it, for the few settings that are numbers in a text form."""
    numbers: Number | None = None


@dataclass(frozen=True)
class Flag:
    """On or off."""


@dataclass(frozen=True)
class Number:
    """A number within hard limits (``None``: no limit on that side)."""
    low: float | None = None
    high: float | None = None
    whole: bool = False


@dataclass(frozen=True)
class NumberOrPath:
    """A number within ``number``'s limits, or a path of two, ``"start:end"``, that
    moves from one to the other across a section (:mod:`musicgen.ramp`)."""
    number: Number


@dataclass(frozen=True)
class Choice:
    """One of ``names``."""
    names: tuple[str, ...]


@dataclass(frozen=True)
class ListOf:
    """Several values: any text, or each one of ``names``. On the command line
    they follow one flag, or each takes its own when ``repeats``. ``numbers``
    limits the numbers written in each, as :class:`Text`'s does."""
    names: tuple[str, ...] = ()
    repeats: bool = False
    numbers: Number | None = None


Kind = Union[Text, Flag, Number, NumberOrPath, Choice, ListOf]


# --- a setting -----------------------------------------------------------------------

@dataclass(frozen=True)
class Rack:
    """Where a setting sits on the web rack: its module (``panel``), and its control if
    not the usual one for its kind. ``low``/``high``/``step`` are a dial's travel,
    which can be narrower than the setting's hard limits; ``log`` turns a dial by ratio,
    for a range hundreds of times its start. ``label`` is its name there,
    in musical words: the command line and song files keep theirs. ``empty`` is what the
    setting plays when it's left empty, shown greyed in its field."""
    panel: str
    control: str | None = None
    low: float | None = None
    high: float | None = None
    step: float | None = None
    log: bool = False
    multiline: bool = False
    label: str = ""
    empty: str = ""


@dataclass(frozen=True)
class Setting:
    """One generation setting. ``name`` is its key in a spec and, dashed, its
    flag; ``flag`` is for the few that are spelled differently. ``rack=None``
    keeps it off the web rack. ``song`` is where it lives in a song file
    (``bass.style``: ``style`` under ``bass``); ``None`` if songs don't have it.
    ``with_song`` marks the few that still work on a song without being in its
    file; see :attr:`applies_to_songs`."""
    name: str
    kind: Kind
    default: object
    help: str
    rack: Rack | None = None
    song: str | None = None
    flag: str | None = None
    metavar: str | None = None
    with_song: bool = False
    needs: tuple[Needs, ...] = ()

    @property
    def applies_to_songs(self) -> bool:
        """Whether changing it changes a loaded song."""
        return self.song is not None or self.with_song

    @property
    def option(self) -> str:
        return self.flag or "--" + self.name.replace("_", "-")


# --- what a setting needs before it changes anything ---------------------------------

@dataclass(frozen=True)
class Needs:
    """Something a setting needs before it can change the music: ``met(args)``
    says whether it's there, ``unless`` says what's missing, as the end of a
    warning (``{name}`` is filled in from the settings).
    See :func:`idle_settings`."""
    met: Callable[[object], bool]
    unless: str


def split_stems_on(args) -> bool:
    """Whether each voice gets its own channel. Dense voicing puts them all on
    one; counterpoint and arpeggio need them apart."""
    if args.voicing == "dense":
        return False
    return bool(args.split_stems) or args.satb_style in ("counterpoint", "arpeggio")


def _drums(args) -> bool:
    return bool(args.perc_main or args.perc_main_key or args.perc_stages) and not args.no_perc


def _bare_root(args) -> bool:
    chart = (args.keys or "").strip(" ,") or HOME.keys
    return bool(args.random_roots) or any(":" not in token for token in key_roots(chart))


_SPLIT = Needs(split_stems_on, "while separate tracks is off")
_BASS_LINE = Needs(lambda a: a.bass_style not in ("follow", "none"),
                   "while the bass style is {bass_style}")
_UNLOCKED = Needs(lambda a: not a.bass_lock_kick, "while the bass locks to the kick")
_SATB = Needs(lambda a: a.voicing == "satb", "while the voicing is {voicing}")
_LINES = Needs(lambda a: a.satb_style in ("counterpoint", "arpeggio"),
               "while the motion is {satb_style}")
_COUNTERPOINT = Needs(lambda a: a.satb_style == "counterpoint",
                      "while the motion is {satb_style}")
_DRUMS = Needs(_drums, "without drums")
_FILLS = Needs(lambda a: bool(a.perc_interrupters or a.perc_intr_keys),
               "without drum fills to play")
_FILL_RATE = Needs(lambda a: highest(a.perc_fill_rate) > 0, "while the fill rate is 0")
_GHOSTS = Needs(lambda a: a.perc_ghost_rate > 0, "while ghosts are at 0")
_CHORD_FILLS = Needs(lambda a: bool(a.chord_interrupters), "without chord rhythms")
_CHORD_FILL_RATE = Needs(lambda a: a.chord_fill_rate > 0, "while the rhythm rate is 0")
_BARE_ROOT = Needs(_bare_root, "when every chord is spelled out: it picks chords "
                   "for bare roots like C")
_FAMILIES = Needs(lambda a: len(set(a.chords or ())) > 1, "with only one chord family")
_LEAD = Needs(lambda a: bool(a.lead), "while the lead is off")
_MADE_MOTIF = Needs(lambda a: not (a.lead_motif or "").strip(), "while the motif is written out")
# What each part of the mix needs to sound: the voices their own channels, the lead to play.
_MIX_NEEDS = {**{voice: (_SPLIT,) for voice in VOICE_ORDER}, "lead": (_LEAD, _SPLIT), "drums": ()}


_SHARE = Number(0.0, 1.0)
_VELOCITY_MODES = Choice(("uniform", "random", "human"))


# A General MIDI program number, where an instrument is given as one.
PROGRAM = Number(0, 127, whole=True)


def _share_knob(panel: str, label: str) -> Rack:
    return Rack(panel, low=0, high=1, step=0.01, label=label)


# The longest take, an hour and a half: a groove's `seconds`, a song's `length`, or a song
# as its sections add up. Longer is cut here, with a warning. Measured December 28, 2026:
# a 90-minute take in the browser build grows the tab by about 1.5 GB, and about 0.8 GB
# more while its 954 MB WAV downloads.
MAX_SECONDS = 5400.0

SETTINGS: tuple[Setting, ...] = (
    Setting("song", Text(), None,
            "Path to a song file (YAML): an arrangement of sections. Flags for "
            "settings a song also has (tempo, instrument, swing...) replace its "
            "defaults; the ones that choose a groove's chords and length don't apply."),

    # --- harmony ---
    Setting("keys", Text(), None,
            "The chord progression, as chord tokens (e.g. 'C::maj7, A::min9, D::min7, "
            "G::13'). It repeats to fill the piece; empty holds the home chord "
            f"({HOME.keys}). Ignored while {{random_roots}} is on.",
            Rack("Chords", multiline=True, label="Chart", empty=HOME.keys)),
    Setting("random_roots", Flag(), False,
            "Ignore {keys} and shuffle a circle of fifths for the chord roots "
            "instead: a new take every run.",
            Rack("Chords", label="Shuffle roots")),
    Setting("full_progression", Flag(), False,
            "Play {keys} through once and stop, however long that takes up to "
            f"{MAX_SECONDS:g} seconds (with {{random_roots}}: one shuffled circle of fifths).",
            Rack("Chords", label="Play once")),
    Setting("vamp", Text(), None,  # off the rack: shorthand for what it already shows
            "Hold a chord (or a short vamp) literally, e.g. --vamp C::maj7: the home "
            "with these chords, the same voicing on every hit and nothing added. "
            "Other flags still apply (e.g. add --perc-main ... for drums). Not "
            "combinable with --song, --keys, --random-roots or --full-progression.",
            metavar="CHORDS"),
    Setting("chords", ListOf(tuple(CHORD_FAMILIES)), ["triads"],
            "The chord families a bare root (C, Gm) draws from. A root with a recipe "
            "(C::maj7) is played as written.",
            Rack("Chords", label="Families"), song="chords",
            needs=(_BARE_ROOT,)),
    Setting("chords_order", Choice(CHORD_ORDERS), "random",
            "With several chord families on, how the next one is chosen: random, or "
            "roundrobin (cycles through them in turn).",
            Rack("Chords", label="Family order"), song="chords_order",
            needs=(_BARE_ROOT, _FAMILIES)),

    # --- voicing and bass ---
    Setting("instrument", Text(PROGRAM), HOME.instrument,
            "The sound for the harmony: a short name like 'epiano' or 'strings', a "
            "General MIDI name, or a program number 0-127.",
            Rack("Voices", label="Sound"), song="instrument"),
    Setting("voice_instrument", ListOf(repeats=True, numbers=PROGRAM), [],
            "A voice's own instrument, e.g. bass=slapbass. Voices: soprano, alto, "
            "tenor, bass; one left out plays {instrument}. Needs {split_stems}.",
            Rack("Voices", label="S · A · T · B"), song="voices", metavar="VOICE=NAME",
            needs=(_SPLIT,)),
    Setting("bass_style", Choice(BASS_STYLES), HOME.bass_style,
            "How the bass line is built: 'follow' is the voicing's own lowest voice, "
            "usually the chord's root; root, octaves, fifths, walking and arp are lines "
            "of their own; 'none' leaves the bass out. Needs {split_stems}.",
            Rack("Bass", label="Style"), song="bass.style",
            needs=(_SPLIT,)),
    Setting("bass_step", Number(0.0625), 0.5,
            "Bass note speed, in beats: 0.5 = eighths, 1 = quarters. Ignored when "
            "{bass_style} is 'follow'.",
            Rack("Bass", low=0.125, high=2, step=0.125, label="Step"), song="bass.step",
            needs=(_SPLIT, _BASS_LINE, _UNLOCKED)),
    Setting("bass_lock_kick", Flag(), False,
            "Time the bass line to the kick drum instead of the even bass step. "
            "Needs a {bass_style} other than 'follow' or 'none'.",
            Rack("Bass", label="Lock to kick"), song="bass.lock_kick",
            needs=(_SPLIT, _BASS_LINE, _DRUMS)),
    Setting("bpm", Number(20, 960, whole=True), HOME.bpm,
            "Tempo, in beats per minute: higher is faster.",
            Rack("Time", low=40, high=300, step=1, label="Tempo"), song="tempo"),
    Setting("chord_len", Choice(tuple(DUR_MAP)), HOME.chord_len,
            "How long each chord rings before the next: w=whole, h=half, q=quarter, "
            "e=eighth, s=sixteenth, t=thirty-second. Shorter = busier.",
            Rack("Chords", "segmented", label="Chord length"), song="chord_length", flag="--chord-length"),
    Setting("chord_interrupters", ListOf(), [],
            "Rhythm motifs like 'ec,er,sc' that break up the chord changes; "
            "{chord_fill_rate} sets how often.",
            Rack("Chords", label="Chord rhythms"), song="chord_interrupters",
            needs=(_CHORD_FILL_RATE,)),
    Setting("pedal", Choice(PEDALS), HOME.pedal,
            "The sustain pedal, on the voices (and a melody on the soprano's channel), not "
            "the lead or the drums. Off: each note stops when it ends. Held: down for the "
            "whole section, and across the next if it's held too. Change: lifted at each "
            "chord and pressed again a 32nd note later, so the chords join without blurring.",
            Rack("Chords", "segmented", label="Pedal"), song="pedal"),
    Setting("satb_style", Choice(SATB_STYLES), HOME.satb_style,
            "How the four voices move. Static = hold one voicing while the chord "
            "stays (no wobble). Block = re-voice every hit. Counterpoint = flowing, "
            "independent melodic lines. Arpeggio = one figure through the voices, bass to soprano.",
            Rack("Voices", label="Motion"), song="satb",
            needs=(_SATB,)),
    Setting("voicing", Choice(("satb", "dense")), HOME.voicing,
            "SATB = clean 4-voice harmony. Dense = sounds every chord tone across "
            "the register (lush 11ths/13ths, clusters) on one timbre: richer and "
            "more complex.",
            Rack("Voices", label="Voicing"), song="voicing"),
    Setting("counterpoint_step", Number(0.1), 0.5,
            "How fast counterpoint and arpeggio lines move, in beats per note: "
            "lower is faster and busier.",
            Rack("Voices", low=0.1, high=2, step=0.05, label="Line speed"), song="counterpoint.step",
            needs=(_SATB, _LINES)),
    Setting("counterpoint_suspension_prob", _SHARE, 0.3,
            "Chance (0-1) that a counterpoint voice holds its note through a chord "
            "change (a suspension) for tension.",
            _share_knob("Voices", label="Suspensions"), song="counterpoint.suspension_prob",
            needs=(_SATB, _COUNTERPOINT)),
    Setting("counterpoint_anticipation_prob", _SHARE, 0.25,
            "Chance (0-1) that a counterpoint voice moves early into the next chord "
            "(an anticipation).",
            _share_knob("Voices", label="Anticipations"), song="counterpoint.anticipation_prob",
            needs=(_SATB, _COUNTERPOINT)),

    # --- the lead: a groove's; a song sets one per section ---
    Setting("lead", Flag(), False,
            "Play a lead: a hook on its own channel over the voices, a short motif "
            "stated, answered, fitted to the chords and varied across the piece. "
            "Needs {split_stems}.",
            Rack("Lead", label="Lead switch"), needs=(_SPLIT,)),
    Setting("lead_instrument", Text(PROGRAM), LEAD_DEFAULTS["instrument"],
            "The lead's sound: a short name like 'sax' or 'flute', a General MIDI "
            "name, or a program number 0-127.",
            Rack("Lead", label="Sound"), needs=(_LEAD, _SPLIT)),
    Setting("lead_motif", Text(), None,
            "The lead's motif, in scale degrees (e.g. 'q1 e2 e3 h5'); it comes round "
            "as often as it is long. Empty, one is made from the seed, so a new take "
            "is a new motif.",
            Rack("Lead", label="Motif", empty="made from the seed"), needs=(_LEAD, _SPLIT)),
    Setting("lead_density", _SHARE, LEAD_DEFAULTS["density"],
            "How busy a motif made from the seed is: 0 sparse, 1 busy. A written "
            "motif keeps its own rhythm.",
            _share_knob("Lead", label="Busy"), needs=(_LEAD, _SPLIT, _MADE_MOTIF)),
    Setting("lead_rests", _SHARE, LEAD_DEFAULTS["rests"],
            "How often an answering phrase stays silent: 0 never, 1 always.",
            _share_knob("Lead", label="Silences"), needs=(_LEAD, _SPLIT)),
    Setting("lead_register", Choice(tuple(LEAD_REGISTERS)), LEAD_DEFAULTS["register"],
            "Where the lead sits: low (C3-C5), mid (G3-G5) or high (D4-D6).",
            Rack("Lead", label="Register"), needs=(_LEAD, _SPLIT)),

    # --- percussion ---
    Setting("perc_main", Text(), None,
            "The main drum loop, as tokens (e.g. 'qb, eg, qc, eg'). Empty for no "
            "drums.",
            Rack("Drums", multiline=True, label="Pattern"), song="perc.main"),
    Setting("no_perc", Flag(), False,
            "Silence the drums, whatever else is set.",
            Rack("Drums", label="Drums switch"), with_song=True),
    Setting("perc_interrupters", ListOf(), None,
            "Fill motifs like 'sg,sg,sbg,sg' that now and then break up the main "
            "pattern; {perc_fill_rate} sets how often.",
            Rack("Drums", label="Fills"), song="perc.interrupters",
            needs=(_DRUMS, _FILL_RATE)),
    Setting("perc_lib", Text(), None,
            "Path to a percussion library (JSON) to use instead of "
            "library/percussion_library.json: the grooves you can name, and any "
            "drum letters it changes.",
            with_song=True),
    Setting("perc_main_key", Text(), None,
            "A named groove from the percussion library, instead of typing a "
            "pattern.",
            Rack("Drums", label="Pattern: library groove"), song="perc.main_key"),
    Setting("perc_intr_keys", ListOf(), None,
            "Percussion-library grooves whose fills join {perc_interrupters} (e.g. "
            "funk:4/4:med).",
            Rack("Drums", label="Fills: from a groove"), song="perc.interrupter_keys",
            flag="--perc-interrupter-keys",
            needs=(_DRUMS, _FILL_RATE)),
    Setting("perc_stages", ListOf(), None,
            "Percussion that changes as the piece goes: stages like "
            "'16:sg,sg,sbg,sg|qb,er,qc,er' (beats:groove|fill) or '16:@funk:4/4:med' (a library groove).",
            Rack("Drums", label="Pattern: stages"), song="perc.stages"),
    Setting("perc_ghost_rate", _SHARE, 0.0,
            "Chance (0-1) that a 16th with no drum hit gets a quiet ghost note.",
            _share_knob("Drums", label="Ghosts"), song="perc.ghost_rate",
            needs=(_DRUMS,)),
    Setting("perc_ghost_note", Text(), "c",
            "The drum letter for ghost notes (c = snare).",
            Rack("Drums", label="Ghost drum"), song="perc.ghost_note",
            needs=(_DRUMS, _GHOSTS)),
    Setting("perc_pocket", Text(Number(0.0)), None,
            "Lay drums back behind the beat: 'letter:beats[,letter:beats...]', e.g. "
            "'c:0.03' for a laid-back snare.",
            Rack("Drums", label="Pocket"), song="perc.pocket",
            needs=(_DRUMS,)),
    Setting("perc_fill_rate", NumberOrPath(_SHARE), HOME.perc_fill_rate,
            "0 = a locked, repeating groove; higher = drums swap in fill motifs more "
            "often. 1 = constantly changing. Written 'start:end' (0-1 each), it ramps "
            "from one to the other.",
            _share_knob("Drums", label="Fill rate"), song="perc.fill_rate",
            needs=(_DRUMS, _FILLS)),

    # --- feel ---
    Setting("velocity_mode_chords", _VELOCITY_MODES, "uniform",
            "How hard chords are struck: uniform (even), random, or human (subtle "
            "natural variation, a little more on each beat and no beat stronger than "
            "another). Reach for human on organic jazz or classical.",
            Rack("Chords", label="Touch"), with_song=True),
    Setting("velocity_mode_drums", _VELOCITY_MODES, "uniform",
            "How hard drums are struck: uniform (even), random, or human (subtle "
            "natural variation, a little more on each beat and no beat stronger than "
            "another: accents are written, [vel+N]). Human keeps a live-drummer feel; "
            "uniform suits electronic grooves.",
            Rack("Drums", label="Touch"), with_song=True,
            needs=(_DRUMS,)),
    Setting("chord_fill_rate", _SHARE, HOME.chord_fill_rate,
            "0 = every chord plays straight; higher = {chord_interrupters} break up "
            "the changes more often.",
            _share_knob("Chords", label="Rhythm rate"), song="chord_fill_rate",
            needs=(_CHORD_FILLS,)),

    # --- the run ---
    Setting("seconds", Number(1.0, MAX_SECONDS), 60.0,
            "How long the piece runs, in seconds. Songs use their own section "
            "lengths instead.",
            Rack("Time", "knob", low=4, high=MAX_SECONDS, step=2, log=True, label="Length")),
    Setting("out", Text(), "out",
            "Name for the output: files go to output/midi/NAME/, one per take, named "
            "with the time it was made."),
    Setting("seed", Number(whole=True), None,
            "The random seed. Same seed + same settings replays the exact same "
            "music; change it for a fresh variation.",
            Rack("Time", "int", low=0, high=999999, label="Seed"), with_song=True),
    Setting("wav", Flag(), False,
            "Also write the take as audio, output/audio/NAME/<take>.wav: the web "
            "instrument's sound, made louder by --normalize unless --no-normalize "
            "(needs FluidSynth)."),
    Setting("normalize", Flag(), True,
            "Write --wav's audio at -14 LUFS, or as near as its peaks allow, with one "
            "volume change for the whole piece so its quiet and loud parts keep their "
            "distance (needs ffmpeg). On by default; --no-normalize writes it as loud "
            "as the web instrument plays it."),
    Setting("play", Flag(), False,
            "Play the take when it's made, the way the web instrument does."),
    Setting("port", Text(), None,
            "Play the take, once it's made, to a MIDI output port: the first whose name "
            "contains NAME, case ignored (iac, loopmidi), on the take's own channels and "
            "at its tempo. Whatever receives it brings its own sounds. Needs python-rtmidi "
            "(requirements-live.txt).", metavar="NAME"),
    Setting("sf2", Text(), None,
            "The SoundFont for --wav and --play: a path, or a name in SoundFonts/. "
            "Default: the song file's own, else MuseScore General, the web "
            "instrument's."),
    Setting("mix", ListOf(repeats=True), [],
            "The mix: a part's volume, pan, reverb or chorus, from 0 to 127, e.g. "
            "drums.vol=66 or soprano.pan=90 (64 is the centre). Parts: "
            + ", ".join(MIX_PARTS) + f". Left alone, a part plays where it starts: volume "
            f"{VOICE_VOLUME} (the drums {DRUM_VOLUME}), the pan {{pan_spread}} gives it, no "
            "reverb or chorus. The voices and the lead need {split_stems}.",
            Rack("Mix", label="Channels"), song="mix", metavar="PART.SEND=VALUE"),
    Setting("split_stems", Flag(), True,
            "On = each voice on its own MIDI track and channel (needed for per-voice "
            "instruments and an independent bass). Off = merge into one track.",
            Rack("Mix", label="Separate tracks")),
    Setting("swing", Number(0.0, 0.75), 0.0,
            "Delays each off-beat for a swung feel. 0 = straight eighths, 0.5 = "
            "triplet swing, 0.75 = a dotted eighth and a sixteenth, the most.",
            Rack("Feel", low=0, high=0.75, step=0.01, label="Swing"), song="swing"),
    Setting("pan_spread", _SHARE, 0.0,
            "Spreads the voices across the stereo field. 0 = centred, 1 = wide. "
            "Needs {split_stems}.",
            _share_knob("Mix", label="Width"), song="pan_spread",
            needs=(_SPLIT,)),
    Setting("stems", Flag(), False,
            "Also write each part that plays (a voice, the drums, the lead) as its own "
            "MIDI file alongside the main output, and with --wav its own WAV, for "
            "mixing externally. Needs {split_stems}."),
)


_BY_NAME = {setting.name: setting for setting in SETTINGS}
_NAMED = re.compile(r"\{(\w+)\}")


def help_text(setting: Setting, where: str) -> str:
    """A setting's help where it's read: ``"cli"`` (``--help``) or ``"rack"`` (the web
    instrument). ``{name}`` in it is another setting, named as that place shows it: by its
    flag on the command line, by its label on the rack."""
    def named(match: re.Match) -> str:
        other = _BY_NAME[match.group(1)]
        return other.rack.label if where == "rack" and other.rack else other.option
    return _NAMED.sub(named, setting.help)


# --- reading values ------------------------------------------------------------------

def _number(name: str, kind: Number, value) -> float | int:
    try:
        number = float(value)
        if math.isfinite(number):
            return int(number) if kind.whole else number
        if not math.isnan(number) and clamp(kind, number) != number:
            return number  # infinity, on a side that has a limit to move it to
    except (TypeError, ValueError):
        pass
    raise SpecError(f"{name} should be a number, not {value!r}.")


def read_value(setting: Setting, value):
    """``value`` as it arrives in a JSON spec, as the type the engine expects
    for ``setting``. ``None`` stays ``None`` (not set). A name that isn't one
    of the choices, or a number that isn't one, is a :class:`errors.SpecError`.
    """
    if value is None:
        return None
    match setting.kind:
        case Flag():
            return bool(value)
        case Number() as limits:
            return _number(setting.name, limits, value)
        case NumberOrPath(limits):
            if not is_path(value):
                return _number(setting.name, limits, value)
            try:
                return ":".join(f"{_number(setting.name, limits, end):g}" for end in ends(value))
            except SpecError:
                raise SpecError(f"{setting.name}: a path is two numbers, 'start:end', "
                                f"not {value!r}.") from None
        case Choice(names):
            if value not in names:
                raise SpecError(f"{setting.name}: {not_one_of(value, names)}")
            return value
        case ListOf(names):
            if isinstance(value, str) and not value.strip():
                return []
            items = [str(v) for v in value] if isinstance(value, (list, tuple)) else [str(value)]
            for item in items:
                if names and item not in names:
                    raise SpecError(f"{setting.name}: {not_one_of(item, names)}")
            return items
    return value


def clamp(kind: Number, value: float) -> float:
    """``value``, moved to the nearest limit if it is past one."""
    if kind.low is not None and value < kind.low:
        return kind.low
    if kind.high is not None and value > kind.high:
        return kind.high
    return value


def out_of_range(name: str, value: float, used: float) -> str:
    """The warning for a number that had to be moved to a limit."""
    side = "below the minimum" if value < used else "above the maximum"
    return f"{name}: {value:g} is {side}, using {used:g}."


_NUMBER_IN_TEXT = re.compile(
    r"(?<![\w.])[-+]?(?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?(?![\w.])", re.IGNORECASE)


def clamp_text(limits: Number, text: str, name: str) -> tuple[str, list[str]]:
    """``text`` with each number in it moved inside ``limits``, and a warning
    naming ``name`` for each one moved.

    >>> clamp_text(Number(0.0), "c:0.03,d:-0.1", "perc_pocket")
    ('c:0.03,d:0', ['perc_pocket: -0.1 is below the minimum, using 0.'])
    """
    warnings = []

    def move(match: re.Match) -> str:
        value = float(match[0])
        used = clamp(limits, value)
        if used == value:
            return match[0]
        warnings.append(out_of_range(name, value, used))
        return f"{used:g}"
    return _NUMBER_IN_TEXT.sub(move, text), warnings


_MIX_LEVEL = Number(0, 127, whole=True)


def mix_of(entries) -> tuple[dict, list[str]]:
    """``--mix`` entries (``drums.vol=66``) as a song's mix, ``{part: {send: value}}``,
    and a warning for each value moved inside 0-127. A later entry for the same send
    wins. Raises :class:`SpecError` for an entry it can't read.

    >>> mix_of(["drums.vol=66", "soprano.pan=200"])
    ({'drums': {'vol': 66}, 'soprano': {'pan': 127}}, ['mix soprano.pan: 200 is above the maximum, using 127.'])
    """
    mix: dict = {}
    warnings = []
    for entry in entries or []:
        text = str(entry).strip()
        place, equals, number = text.partition("=")
        part, dot, send = place.strip().lower().partition(".")
        if not (equals and dot and number.strip()):
            raise SpecError(f"--mix expects PART.SEND=VALUE, like drums.vol=66, not '{text}'.")
        if part not in MIX_PARTS:
            raise SpecError(f"--mix part {not_one_of(part, MIX_PARTS)}")
        if send not in MIX_CONTROLS:
            raise SpecError(f"--mix send {not_one_of(send, MIX_CONTROLS)}")
        try:
            value = float(number)
        except ValueError:
            raise SpecError(f"--mix {part}.{send} should be a number from 0 to 127, "
                            f"not '{number.strip()}'.") from None
        used = clamp(_MIX_LEVEL, value)
        if used != value:
            warnings.append(out_of_range(f"mix {part}.{send}", value, used))
        mix.setdefault(part, {})[send] = int(round(used))
    return mix, warnings


def mix_entries(mix: dict | None) -> list[str]:
    """The reverse of :func:`mix_of`: a song's mix as ``--mix`` entries."""
    return [f"{part}.{send}={value:g}" for part, sends in (mix or {}).items()
            for send, value in (sends or {}).items()]


def clamp_settings(args) -> list[str]:
    """Move every out-of-range number in ``args`` to its nearest limit, in
    place, and return a warning for each. Shared by the CLI and the web API.

    >>> import argparse
    >>> args = argparse.Namespace(swing=5.0, bpm=120)
    >>> clamp_settings(args), args.swing
    (['swing: 5 is above the maximum, using 0.75.'], 0.75)
    """
    warnings = []
    for setting in SETTINGS:
        value = getattr(args, setting.name, None)
        if value is None:
            continue
        if setting.name == "mix":  # each entry read, its value moved inside 0-127
            mix, moved = mix_of(value)
            setattr(args, "mix", mix_entries(mix))
            warnings += moved
            continue
        match setting.kind:
            case Number() as limits:
                used = clamp(limits, value)
                if used != value:
                    setattr(args, setting.name, used)
                    warnings.append(out_of_range(setting.name, value, used))
            case NumberOrPath(limits) if not is_path(value):
                used = clamp(limits, value)
                if used != value:
                    setattr(args, setting.name, used)
                    warnings.append(out_of_range(setting.name, value, used))
            case Text(Number() as limits) | NumberOrPath(limits):
                used, moved = clamp_text(limits, str(value), setting.name)
                setattr(args, setting.name, used)
                warnings += moved
            case ListOf(numbers=Number() as limits):
                each = [clamp_text(limits, str(entry), setting.name) for entry in value]
                setattr(args, setting.name, [used for used, _ in each])
                warnings += [warning for _, moved in each for warning in moved]
    return warnings


# --- settings that change nothing ----------------------------------------------------

def _changed(setting: Setting, args) -> bool:
    value = getattr(args, setting.name, None)
    return value not in (None, "", [], ()) and value != setting.default


def idle_reasons(args) -> dict[str, str]:
    """Why each setting of a groove can't change the music, whatever its value:
    the first thing it :class:`Needs` that's missing, as "does nothing ...".
    The web instrument greys these out. Read before
    :func:`params.apply_arg_normalization` settles them.

    >>> from musicgen.params import build_parser
    >>> idle_reasons(build_parser().parse_args([]))["bass_step"]
    'does nothing while the bass style is follow'
    """
    reasons = {}
    for setting in SETTINGS:
        missing = next((need for need in setting.needs if not need.met(args)), None)
        if missing:
            reasons[setting.name] = "does nothing " + missing.unless.format(**vars(args))
    for part, needs in _MIX_NEEDS.items():  # a part of the mix, as "mix.<part>"
        missing = next((need for need in needs if not need.met(args)), None)
        if missing:
            reasons[f"mix.{part}"] = "does nothing " + missing.unless.format(**vars(args))
    return reasons


def idle_settings(args, song: bool = False) -> list[str]:
    """A warning for each setting moved from its default that can't change the
    music, so it isn't silently ignored: on a song, the ones a song file decides
    for itself; on a groove, the ones missing what they need (:func:`idle_reasons`).
    Read before :func:`params.apply_arg_normalization` settles them. The command
    line prints them, naming each by its flag; the web instrument greys the
    controls out instead.

    >>> from musicgen.params import build_parser
    >>> idle_settings(build_parser().parse_args(["--bass-step", "0.25"]))
    ['--bass-step does nothing while the bass style is follow.']
    """
    changed = [setting for setting in SETTINGS if _changed(setting, args)]
    if song:
        return [f"{setting.option} does nothing with a song: the song file says what to play."
                for setting in changed if setting.rack and not setting.applies_to_songs]
    reasons = idle_reasons(args)
    mixed = {str(entry).split(".", 1)[0].strip().lower() for entry in getattr(args, "mix", None) or []}
    return [f"{setting.option} {reasons[setting.name]}."
            for setting in changed if setting.name in reasons] + [
        f"{_BY_NAME['mix'].option} {part} {reasons[f'mix.{part}']}." for part in MIX_PARTS
        if part in mixed and f"mix.{part}" in reasons]


# --- feels ---------------------------------------------------------------------------

def feel_settings() -> list[Setting]:
    """The settings the feels (:mod:`musicgen.feel`) set, in the order they name them:
    every one any feel names, so pressing one feel on the rack undoes another.

    >>> [setting.name for setting in feel_settings()]
    ['swing', 'perc_ghost_rate', 'perc_pocket', 'bass_lock_kick']
    """
    at = {setting.song: setting for setting in SETTINGS if setting.song}

    def named(fragment: dict, prefix: str = ""):
        for key, value in fragment.items():
            path = prefix + key
            if path in at:
                yield at[path]
            elif isinstance(value, dict):
                yield from named(value, path + ".")

    found = [setting for fragment in FEEL_PRESETS.values() for setting in named(fragment)]
    return list(dict.fromkeys(found))
