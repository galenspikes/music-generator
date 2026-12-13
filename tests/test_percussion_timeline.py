"""Drum timelines (musicgen.percussion.timeline): choosing main vs fill patterns,
unrolling them over time (flat, with fills, in stages), the timeline
transforms (pocket, ghost notes, kick onsets), and the PercPlan parsed from a
section's settings."""

import random

import pytest

from musicgen.errors import SpecError
from musicgen.percussion.drum_map import get_drum_map
from musicgen.percussion.timeline import (
    PercPlan, PercStage, add_ghost_notes, apply_pocket, build_drum_segment,
    build_drum_timeline_stages, build_drum_timeline_with_fills, choose_perc_pattern,
    kick_onsets, plan_percussion)
from musicgen.percussion.tokens import PercHit, parse_pattern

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


def main_only(pattern, beats_total):
    return build_drum_timeline_with_fills(pattern, None, beats_total, 0.0)


# --- unrolling ------------------------------------------------------------------

class TestUnroll:
    def test_main_repeats_verbatim_and_is_cut_at_the_end(self):
        tl = main_only(MAIN, beats_total=3.0)
        assert tl == [(0.0, 1.0, [KICK]), (1.0, 1.0, [SNARE]), (2.0, 1.0, [KICK])]

    def test_a_partial_last_slot_is_shortened(self):
        tl = main_only([(1.0, [KICK])], beats_total=2.5)
        assert [dur for _, dur, _ in tl] == [1.0, 1.0, 0.5]

    def test_no_pattern_or_no_time_is_silence(self):
        assert main_only([], beats_total=4.0) == []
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
        assert kick_onsets(main_only(MAIN, beats_total=4.0)) == [0.0, 2.0]
        assert kick_onsets(main_only([(1.0, [SNARE])], 2.0)) == []

    def test_ghost_notes_take_every_16th_no_hit_starts_in(self):
        tl = main_only([(1.0, [KICK]), (0.5, []), (0.125, []), (0.375, [HAT])],
                                           beats_total=2.0)
        out = add_ghost_notes(tl, rate=1.0, note=38, vel_offset=-40, rng=StubRng(0.0))
        ghost = [PercHit(note=38, vel_offset=-40)]
        # the hat starts inside the 16th at 1.5, so that one isn't empty
        assert [(when, hits) for when, _dur, hits in out if hits] == [
            (0.0, [KICK]), (0.25, ghost), (0.5, ghost), (0.75, ghost), (1.0, ghost),
            (1.25, ghost), (1.625, [HAT]), (1.75, ghost)]

    @pytest.mark.parametrize("rate", [0.2, 0.5, 1.0])
    def test_ghost_notes_keep_the_steps_end_to_end(self, rate):
        tl = main_only(
            [(1.0, [KICK]), (0.125, []), (0.125, [HAT]), (0.5, []), (0.25, [SNARE])], 7.9)
        out = add_ghost_notes(tl, rate=rate, rng=random.Random(4))
        cursor = 0.0
        for when, dur, _hits in out:
            assert when == pytest.approx(cursor) and dur > 0
            cursor = when + dur
        assert cursor == pytest.approx(7.9)
        assert [(when, hits) for when, _d, hits in out if hits and hits[0].vel_offset == 0] == \
            [(when, hits) for when, _d, hits in tl if hits]

    def test_ghost_notes_respect_their_rate(self):
        tl = main_only([(1.0, [])], beats_total=1.0)
        assert hits_of(add_ghost_notes(tl, rate=0.5, rng=StubRng(0.99))) == [[]]
        assert add_ghost_notes(tl, rate=0.0) is tl
        assert add_ghost_notes([], rate=1.0) == []      # no groove, no ghosts

    def test_pocket_delays_only_the_named_drums(self):
        out = apply_pocket(main_only(MAIN, beats_total=2.0), {38: 0.03})
        assert [(h.note, h.timing_offset) for hits in hits_of(out) for h in hits] == \
            [(36, 0.0), (38, 0.03)]

    def test_pocket_keeps_an_authored_offset(self):
        out = apply_pocket([(0.0, 1.0, [PercHit(note=38, timing_offset=0.1)])], {38: 0.03})
        assert out[0][2][0].timing_offset == 0.1

    def test_an_empty_pocket_changes_nothing(self):
        tl = main_only(MAIN, beats_total=2.0)
        assert apply_pocket(tl, {}) is tl


# --- the plan from a section's settings ------------------------------------------

def pattern(text):
    return parse_pattern(text, get_drum_map())


class TestPlan:
    def test_unset_is_the_home_no_drums_and_no_fills(self):
        assert plan_percussion({}) == PercPlan([], [], None, None)
        assert plan_percussion({"main": None, "interrupters": None, "stages": None}) == \
            PercPlan([], [], None, None)

    def test_the_patterns_are_parsed_at_their_written_lengths(self):
        p = plan_percussion({"main": "qb[vel=10],eg", "interrupters": ["sc,er"]})
        assert [beats for beats, _ in p.main] == [1.0, 0.5]
        assert p.main[0][1][0].vel_offset == 10
        assert p.interrupters == [pattern("sc,er")]

    def test_silence_is_explicit(self):
        assert plan_percussion({"main": ""}).main == []

    def test_a_library_groove_replaces_main_and_adds_its_fills(self):
        p = plan_percussion({"main": "qb", "main_key": "funk:4/4:med", "interrupters": ["qc"]})
        assert p.main == pattern("ekh,er,skh,er,ekh,er,skh,er")
        assert p.interrupters == [pattern("qc"), pattern("sh,er,skh,sh,er,skh"),
                                  pattern("skh,er,sh,er,sh")]

    @pytest.mark.parametrize("perc", [
        {"main_key": "funk:4/4:mde"}, {"interrupter_keys": ["funk:4/4:mde"]},
        {"stages": ["4:@funk:4/4:mde"]}])
    def test_an_unknown_groove_is_an_error(self, perc):
        with pytest.raises(SpecError, match="'funk:4/4:mde' isn't in .* mean 'funk:4/4:med'"):
            plan_percussion({"main": "qb", **perc})

    def test_interrupter_keys_only_add_fills(self):
        p = plan_percussion({"main": "qb", "interrupter_keys": ["funk:4/4:med"]})
        assert p.main == pattern("qb")
        assert len(p.interrupters) == 2

    def test_stages_take_a_main_then_fills(self):
        p = plan_percussion({"stages": ["8:qb,qc|qr,qc", "4:@funk:4/4:med"]})
        first, second = p.stages
        assert (first.beats, first.main, first.fills) == (8.0, pattern("qb,qc"),
                                                          (pattern("qr,qc"),))
        assert (second.beats, second.main) == (4.0, pattern("ekh,er,skh,er,ekh,er,skh,er"))
        assert len(second.fills) == 2

    @pytest.mark.parametrize("stage", ["qb", "x:qb", "0:qb", "nan:qb", "4:", "4:@fills:4/4:tomrim"])
    def test_malformed_stages_raise(self, stage):
        with pytest.raises(SpecError, match=f"ercussion stage.*{stage}"):
            plan_percussion({"stages": [stage]})

    def test_interrupters_can_be_switched_off(self):
        assert plan_percussion({"main": "qb", "interrupters": False}).interrupters == []

    def test_a_fill_curve_is_start_and_end(self):
        assert plan_percussion({"fill_curve": "0.1:0.9"}).fill_curve == (0.1, 0.9)

    @pytest.mark.parametrize("curve", ["0.5", "a:b", "0:2", "0:1:1", "nan:1"])
    def test_malformed_fill_curves_raise(self, curve):
        with pytest.raises(SpecError, match="fill curve should be"):
            plan_percussion({"fill_curve": curve})
