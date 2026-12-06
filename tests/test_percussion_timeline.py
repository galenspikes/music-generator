"""Drum timelines (percussion_timeline): choosing main vs fill patterns,
unrolling them over time (flat, with fills, in stages), the timeline
transforms (pocket, ghost notes, kick onsets), and the PercPlan built from
CLI arguments."""

import random

import pytest

from params import build_parser
from percussion_map import get_drum_map
from percussion_timeline import (PercStage, add_ghost_notes, apply_pocket,
                                 build_drum_segment, build_drum_timeline_from_main,
                                 build_drum_timeline_stages, build_drum_timeline_with_fills,
                                 build_perc_from_args, choose_perc_pattern, kick_onsets)
from percussion_tokens import PercHit, parse_pattern, quantize_to_grid

KICK = PercHit(note=36)
SNARE = PercHit(note=38)
HAT = PercHit(note=42)

MAIN = [(1.0, [KICK]), (1.0, [SNARE])]  # 2 beats, alternating kick/snare
FILL = [(1.0, [SNARE]), (1.0, [SNARE])]


class StubRng:
    """random() always returns `roll`; choice() takes the first item."""

    def __init__(self, roll):
        self.roll = roll

    def random(self):
        return self.roll

    def choice(self, seq):
        return seq[0]


def hits_of(timeline):
    return [hits for _, _, hits in timeline]


# --- choosing a pattern ---------------------------------------------------------

class TestChoosePattern:
    def test_main_without_fills_or_fill_rate(self):
        assert choose_perc_pattern(MAIN, None, fill_rate=1.0) is MAIN
        assert choose_perc_pattern(MAIN, [FILL], fill_rate=0.0, rng=StubRng(0.0)) is MAIN

    def test_a_fill_when_the_roll_is_under_the_fill_rate(self):
        assert choose_perc_pattern(MAIN, [FILL], 0.5, rng=StubRng(0.4)) is FILL
        assert choose_perc_pattern(MAIN, [FILL], 0.5, rng=StubRng(0.6)) is MAIN

    def test_fill_rate_is_roughly_the_share_of_fills(self):
        rng = random.Random(42)
        fills = sum(choose_perc_pattern(MAIN, [FILL], 0.5, rng=rng) is FILL for _ in range(200))
        assert 70 < fills < 130


# --- unrolling ------------------------------------------------------------------

class TestUnroll:
    def test_main_repeats_verbatim_and_is_cut_at_the_end(self):
        tl = build_drum_timeline_from_main(MAIN, beats_total=3.0)
        assert tl == [(0.0, 1.0, [KICK]), (1.0, 1.0, [SNARE]), (2.0, 1.0, [KICK])]

    def test_a_partial_last_slot_is_shortened(self):
        tl = build_drum_timeline_from_main([(1.0, [KICK])], beats_total=2.5)
        assert [dur for _, dur, _ in tl] == [1.0, 1.0, 0.5]

    def test_no_pattern_or_no_time_is_silence(self):
        assert build_drum_timeline_from_main([], beats_total=4.0) == []
        assert build_drum_segment(0.0, 0.0, MAIN, None, 0.0) == []

    def test_fills_fall_back_to_main_without_fills_or_fill_rate(self):
        for intr, rate in ((None, 0.5), ([FILL], 0.0)):
            tl = build_drum_timeline_with_fills(MAIN, intr, beats_total=2.0, fill_rate=rate)
            assert hits_of(tl) == [[KICK], [SNARE]]

    def test_a_fill_replaces_a_pass_of_the_main_pattern(self):
        tl = build_drum_timeline_with_fills(MAIN, [FILL], beats_total=2.0, fill_rate=1.0,
                                            rng=StubRng(0.0))
        assert hits_of(tl) == [[SNARE], [SNARE]]

    def test_a_segment_starts_at_its_offset(self):
        assert [w for w, _, _ in build_drum_segment(10.0, 2.0, MAIN, None, 0.0)] == [10.0, 11.0]


class TestStages:
    def test_no_stages_or_no_time_is_silence(self):
        stage = PercStage(beats=4.0, main=MAIN)
        assert build_drum_timeline_stages([], 4.0, MAIN, None, 0.2, None) == []
        for total in (0.0, -1.0):
            assert build_drum_timeline_stages([stage], total, MAIN, None, 0.2, None) == []

    def test_stages_play_in_order_then_the_main_fills_the_rest(self):
        stages = [PercStage(beats=1.0, main=[(1.0, [HAT])]),
                  PercStage(beats=1.0, main=[(1.0, [SNARE])])]
        tl = build_drum_timeline_stages(stages, 4.0, MAIN, None, 0.0, None)
        assert tl == [(0.0, 1.0, [HAT]), (1.0, 1.0, [SNARE]),
                      (2.0, 1.0, [KICK]), (3.0, 1.0, [SNARE])]

    def test_stages_past_the_end_are_dropped(self):
        stages = [PercStage(beats=1.0, main=[(1.0, [HAT])]),
                  PercStage(beats=1.0, main=[(1.0, [SNARE])])]
        assert hits_of(build_drum_timeline_stages(stages, 1.0, MAIN, None, 0.0, None)) == [[HAT]]

    def test_a_stage_past_the_end_is_cut(self):
        stages = [PercStage(beats=4.0, main=[(1.0, [HAT])])]
        tl = build_drum_timeline_stages(stages, 2.5, MAIN, None, 0.0, None)
        assert [(w, d) for w, d, _ in tl] == [(0.0, 1.0), (1.0, 1.0), (2.0, 0.5)]

    def test_a_stage_uses_its_own_fills_else_the_fallback_ones(self):
        own = PercStage(beats=2.0, main=MAIN, fills=([(2.0, [HAT])],))
        bare = PercStage(beats=2.0, main=MAIN)
        tl = build_drum_timeline_stages([own, bare], 4.0, MAIN, [FILL], 1.0, None,
                                        rng=StubRng(0.0))
        assert hits_of(tl) == [[HAT], [SNARE], [SNARE]]

    def test_fill_curve_ramps_the_fill_rate_across_the_stages(self):
        # Rates 0.0, 0.5 at the two stage starts; a roll of 0.4 fills only the second.
        stages = [PercStage(beats=2.0, main=MAIN), PercStage(beats=2.0, main=MAIN)]
        tl = build_drum_timeline_stages(stages, 4.0, MAIN, [FILL], 0.0, (0.0, 1.0),
                                        rng=StubRng(0.4))
        assert hits_of(tl) == [[KICK], [SNARE], [SNARE], [SNARE]]


# --- transforms -----------------------------------------------------------------

class TestTransforms:
    def test_kick_onsets_are_the_times_of_kick_hits(self):
        assert kick_onsets(build_drum_timeline_from_main(MAIN, beats_total=4.0)) == [0.0, 2.0]
        assert kick_onsets(build_drum_timeline_from_main([(1.0, [SNARE])], 2.0)) == []

    def test_ghost_notes_fill_rests_only(self):
        tl = build_drum_timeline_from_main([(1.0, [KICK]), (1.0, [])], beats_total=2.0)
        out = add_ghost_notes(tl, rate=1.0, note=38, vel_offset=-40, rng=StubRng(0.0))
        assert hits_of(out) == [[KICK], [PercHit(note=38, vel_offset=-40)]]

    def test_ghost_notes_respect_their_rate(self):
        tl = build_drum_timeline_from_main([(1.0, [])], beats_total=1.0)
        assert hits_of(add_ghost_notes(tl, rate=0.5, rng=StubRng(0.99))) == [[]]
        assert add_ghost_notes(tl, rate=0.0) is tl

    def test_pocket_delays_only_the_named_drums(self):
        out = apply_pocket(build_drum_timeline_from_main(MAIN, beats_total=2.0), {38: 0.03})
        assert [(h.note, h.timing_offset) for hits in hits_of(out) for h in hits] == \
            [(36, 0.0), (38, 0.03)]

    def test_pocket_keeps_an_authored_offset(self):
        out = apply_pocket([(0.0, 1.0, [PercHit(note=38, timing_offset=0.1)])], {38: 0.03})
        assert out[0][2][0].timing_offset == 0.1

    def test_an_empty_pocket_changes_nothing(self):
        tl = build_drum_timeline_from_main(MAIN, beats_total=2.0)
        assert apply_pocket(tl, {}) is tl


# --- the plan from CLI arguments ------------------------------------------------

def plan(*argv):
    return build_perc_from_args(build_parser().parse_args(["--keys", "C::maj7", *argv]))


def main_of(text):
    return quantize_to_grid(parse_pattern(text, get_drum_map()))


class TestPlanFromArgs:
    def test_defaults_are_a_hat_groove_with_a_fill(self):
        p = plan()
        assert p.main == main_of("sh,sh,sh,sh")
        assert p.interrupters == [main_of("qk,er,qs,er")]
        assert (p.stages, p.fill_curve) == (None, None)

    def test_perc_main_is_parsed_and_quantized(self):
        p = plan("--perc-main", "qb[vel=10],eg")
        assert p.main == main_of("qb[vel=10],eg")
        assert p.main[0][1][0].vel_offset == 10

    @pytest.mark.parametrize("argv", [["--perc-main", ""], ["--no-perc"]])
    def test_silence_is_explicit(self, argv):
        assert plan(*argv).main == []

    def test_an_explicitly_empty_interrupter_list_is_honoured(self):
        assert plan("--perc-interrupters").interrupters == []

    def test_a_library_groove_works_without_naming_the_library(self):
        p = plan("--perc-main-key", "funk:4/4:med")
        assert p.main == main_of("ekh,er,skh,er,ekh,er,skh,er")
        # the groove's own fills join the default-less interrupter list
        assert p.interrupters == [main_of("sh,er,skh,sh,er,skh"), main_of("skh,er,sh,er,sh")]

    def test_an_unknown_groove_keeps_the_default(self):
        assert plan("--perc-main-key", "no-such-groove").main == main_of("sh,sh,sh,sh")

    def test_interrupter_keys_add_their_grooves_fills(self):
        p = plan("--perc-interrupters", "qb", "--perc-interrupter-keys", "funk:4/4:med")
        assert len(p.interrupters) == 3

    def test_stages_take_a_main_then_fills(self):
        p = plan("--perc-stages", "8:qb,qc|qr,qc", "4:@funk:4/4:med")
        first, second = p.stages
        assert (first.beats, first.main, first.fills) == (8.0, main_of("qb,qc"),
                                                          (main_of("qr,qc"),))
        assert (second.beats, second.main) == (4.0, main_of("ekh,er,skh,er,ekh,er,skh,er"))
        assert len(second.fills) == 2

    @pytest.mark.parametrize("stage", ["qb", "x:qb", "0:qb", "4:", "4:@no-such-groove"])
    def test_malformed_stages_raise(self, stage):
        with pytest.raises(ValueError):
            plan("--perc-stages", stage)

    def test_a_groove_stage_needs_a_library_with_grooves(self, tmp_path):
        lib = tmp_path / "lib.json"
        lib.write_text('{"drum_map": {}}')
        with pytest.raises(ValueError, match="without --perc-lib"):
            plan("--perc-lib", str(lib), "--perc-stages", "4:@funk:4/4:med")

    def test_a_fill_curve_is_start_and_end(self):
        assert plan("--perc-fill-curve", "0.1:0.9").fill_curve == (0.1, 0.9)

    @pytest.mark.parametrize("curve", ["0.5", "a:b", "0:2"])
    def test_malformed_fill_curves_raise(self, curve):
        with pytest.raises(ValueError):
            plan("--perc-fill-curve", curve)
