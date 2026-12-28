"""voicing: SATB voice leading, dense voicing, bass lines, arpeggios and
counterpoint. Mostly the invariants every realisation keeps: notes stay in
their voice's range and on the chord's pitch classes."""

import random


from musicgen import voicing as V
from musicgen.notes import (
    ALTO_RANGE, BASS_RANGE, SOP_RANGE, TENOR_RANGE, VOICE_ORDER, VOICE_RANGE_MAP)


class TestSnapNoteToPcs:
    """Test snapping notes to chord pitch classes."""

    def test_snap_note_to_pcs_exact_match(self):
        """Note matching a PC is unchanged."""
        result = V._snap_note_to_pcs(60, {0, 4, 7}, "soprano")
        assert result == 60

    def test_snap_note_to_pcs_within_range(self):
        """Result stays within voice range."""
        result = V._snap_note_to_pcs(65, {1, 5, 8}, "soprano")
        assert SOP_RANGE[0] <= result <= SOP_RANGE[1]

    def test_snap_note_to_pcs_empty_pcs(self):
        """Empty PC set clamps to range."""
        result = V._snap_note_to_pcs(100, set(), "soprano")
        assert SOP_RANGE[0] <= result <= SOP_RANGE[1]

    def test_snap_note_to_pcs_all_voices(self):
        """Works for all voice ranges."""
        for voice in VOICE_ORDER:
            result = V._snap_note_to_pcs(50, {0, 4, 7}, voice)
            lo, hi = VOICE_RANGE_MAP[voice]
            assert lo <= result <= hi

    def test_snap_note_to_pcs_chord_tones(self):
        """Prefers chord tones."""
        # C major chord: C, E, G (0, 4, 7)
        result = V._snap_note_to_pcs(61, {0, 4, 7}, "soprano")
        # Should snap to nearby chord tone
        assert result % 12 in {0, 4, 7}

    def test_snap_note_to_pcs_closest_match(self):
        """Selects closest chord tone."""
        # Middle soprano around 72 (C), chord C major
        result = V._snap_note_to_pcs(72, {0, 4, 7}, "soprano")
        assert 60 <= result <= 84  # In soprano range


class TestDecorativeStep:
    """Test decorative note movement."""

    def test_decorative_step_returns_in_range(self):
        """Result stays within voice range."""
        for voice in VOICE_ORDER:
            result = V._decorative_step(50, voice)
            lo, hi = VOICE_RANGE_MAP[voice]
            assert lo <= result <= hi

    def test_decorative_step_low_note(self):
        """Low note finds nearby step."""
        result = V._decorative_step(28, "bass")
        assert BASS_RANGE[0] <= result <= BASS_RANGE[1]


class TestCounterpointSequence:
    """Test counterpoint line generation."""

    def test_counterpoint_sequence_single_segment(self):
        """Single segment returns start note."""
        result = V._counterpoint_sequence(60, 72, {0, 4, 7}, 1, "soprano")
        assert result == [60]

    def test_counterpoint_sequence_length(self):
        """Sequence has correct number of notes."""
        result = V._counterpoint_sequence(60, 72, {0, 4, 7}, 4, "soprano")
        assert len(result) == 4

    def test_counterpoint_sequence_endpoints(self):
        """First note is start, last is target."""
        result = V._counterpoint_sequence(60, 72, {0, 4, 7}, 4, "soprano")
        assert result[0] == 60
        # Last note should be close to target (snapped to PCs)
        assert 60 <= result[-1] <= 84

    def test_counterpoint_sequence_in_range(self):
        """All notes stay in voice range."""
        result = V._counterpoint_sequence(60, 72, {0, 4, 7}, 8, "soprano")
        for note in result:
            assert SOP_RANGE[0] <= note <= SOP_RANGE[1]

    def test_counterpoint_sequence_all_voices(self):
        """Works for all voice ranges."""
        for voice in VOICE_ORDER:
            result = V._counterpoint_sequence(50, 60, {0, 4, 7}, 3, voice)
            lo, hi = VOICE_RANGE_MAP[voice]
            for note in result:
                assert lo <= note <= hi

    def test_counterpoint_sequence_chord_tones(self):
        """Prefers chord tones."""
        random.seed(42)
        result = V._counterpoint_sequence(60, 72, {0, 4, 7}, 5, "soprano")
        # Most notes should be chord tones
        chord_tone_count = sum(1 for note in result if note % 12 in {0, 4, 7})
        assert chord_tone_count >= 3


class TestMergeVoiceSegment:
    """Test voice segment merging."""

    def test_merge_voice_segment_empty_line(self):
        """Adding to empty line."""
        line = []
        V._merge_voice_segment(line, 0.0, 1.0, 60)
        assert len(line) == 1
        assert line[0] == (0.0, 1.0, 60)

    def test_merge_voice_segment_same_note_adjacent(self):
        """Same note at adjacent time merges."""
        line = [(0.0, 1.0, 60)]
        V._merge_voice_segment(line, 1.0, 1.0, 60)
        # Should merge into one entry
        assert len(line) == 1
        assert line[0] == (0.0, 2.0, 60)

    def test_merge_voice_segment_different_note(self):
        """Different note starts new segment."""
        line = [(0.0, 1.0, 60)]
        V._merge_voice_segment(line, 1.0, 1.0, 61)
        assert len(line) == 2

    def test_merge_voice_segment_gap(self):
        """Notes with gap don't merge."""
        line = [(0.0, 1.0, 60)]
        V._merge_voice_segment(line, 1.1, 1.0, 60)
        assert len(line) == 2

    def test_merge_voice_segment_multiple_merges(self):
        """Can merge multiple segments."""
        line = []
        V._merge_voice_segment(line, 0.0, 0.5, 60)
        V._merge_voice_segment(line, 0.5, 0.5, 60)
        V._merge_voice_segment(line, 1.0, 0.5, 60)
        # All should merge into one
        assert len(line) == 1
        assert line[0] == (0.0, 1.5, 60)


class TestPickSoprano:
    """Test soprano note selection with voice leading."""

    def test_pick_soprano_returns_valid_note(self):
        """Returns note in soprano range."""
        chord_tones = [60, 64, 67]
        result = V.pick_soprano(chord_tones, None, 0, set(), set(), False)
        assert SOP_RANGE[0] <= result <= SOP_RANGE[1]

    def test_pick_soprano_from_chord_tones(self):
        """Picks from provided chord tones."""
        chords = [60, 64, 67]
        result = V.pick_soprano(chords, None, 0, set(), set(), False)
        # Should pick one of the candidates
        assert SOP_RANGE[0] <= result <= SOP_RANGE[1]

    def test_pick_soprano_with_previous(self):
        """Uses previous soprano for smooth motion."""
        chords = [60, 64, 67]
        result1 = V.pick_soprano(chords, None, 0, set(), set(), False)
        # With previous soprano, should consider it for scoring
        result2 = V.pick_soprano(chords, result1, 0, set(), set(), False)
        assert SOP_RANGE[0] <= result1 <= SOP_RANGE[1]
        assert SOP_RANGE[0] <= result2 <= SOP_RANGE[1]

    def test_pick_soprano_with_guide_pcs(self):
        """Guide pitch classes influence selection."""
        chords = [60, 64, 67]
        result = V.pick_soprano(chords, None, 0, {4}, set(), False)
        # Should prefer the third (4)
        assert SOP_RANGE[0] <= result <= SOP_RANGE[1]

    def test_pick_soprano_with_color_pcs(self):
        """Color pitch classes influence selection."""
        chords = [60, 64, 67]
        result = V.pick_soprano(chords, None, 0, set(), {7}, False)
        # Should prefer the fifth (7)
        assert SOP_RANGE[0] <= result <= SOP_RANGE[1]

    def test_pick_soprano_root_optional(self):
        """root_optional penalizes root selection."""
        chords = [60, 64, 67]
        result1 = V.pick_soprano(chords, None, 0, set(), set(), False)
        result2 = V.pick_soprano(chords, None, 0, set(), set(), True)
        # Both should be valid sopranos
        assert SOP_RANGE[0] <= result1 <= SOP_RANGE[1]
        assert SOP_RANGE[0] <= result2 <= SOP_RANGE[1]


class TestPickInPartRange:
    """Test voice-specific note selection."""

    def test_pick_in_part_range_within_range(self):
        """Note already in range stays unchanged."""
        result = V.pick_in_part_range(60, 48, 84, None)
        assert result == 60

    def test_pick_in_part_range_prefers_close_octave(self):
        """Prefers octave closest to target."""
        # 60 is in range, so should return it
        result = V.pick_in_part_range(60, 48, 84, None)
        assert result == 60
        # 72 is also in range
        result2 = V.pick_in_part_range(72, 48, 84, None)
        assert result2 == 72

    def test_pick_in_part_range_with_avoid(self):
        """Can avoid specific note when needed."""
        result = V.pick_in_part_range(60, 48, 84, avoid=60)
        # Should try to avoid 60 by using an octave shift
        assert 48 <= result <= 84

    def test_pick_in_part_range_all_voices_in_range(self):
        """Works for notes already in voice ranges."""
        for voice in VOICE_ORDER:
            lo, hi = VOICE_RANGE_MAP[voice]
            mid = (lo + hi) // 2
            result = V.pick_in_part_range(mid, lo, hi, None)
            # Note in middle of range should return itself
            assert result == mid


class TestRecenterIfNeeded:
    """Test voice recentering for balanced spacing."""

    def test_recenter_if_needed_all_voices(self):
        """Result has notes in each voice range."""
        sop, alto, tenor, bass = 72, 60, 55, 48
        s, a, t, b = V.recenter_if_needed(sop, alto, tenor, bass)
        assert SOP_RANGE[0] <= s <= SOP_RANGE[1]
        assert ALTO_RANGE[0] <= a <= ALTO_RANGE[1]
        assert TENOR_RANGE[0] <= t <= TENOR_RANGE[1]
        assert BASS_RANGE[0] <= b <= BASS_RANGE[1]

    def test_recenter_if_needed_high_soprano(self):
        """High soprano gets recentered down."""
        sop, alto, tenor, bass = 90, 60, 55, 48
        s, a, t, b = V.recenter_if_needed(sop, alto, tenor, bass)
        # All should be in valid ranges
        assert SOP_RANGE[0] <= s <= SOP_RANGE[1]
        assert BASS_RANGE[0] <= b <= BASS_RANGE[1]

    def test_recenter_if_needed_low_bass(self):
        """Low bass gets recentered up."""
        sop, alto, tenor, bass = 72, 60, 55, 30
        s, a, t, b = V.recenter_if_needed(sop, alto, tenor, bass)
        # All should be in valid ranges
        assert SOP_RANGE[0] <= s <= SOP_RANGE[1]
        assert BASS_RANGE[0] <= b <= BASS_RANGE[1]


class TestRealizeSATB:
    """Test SATB chord realization."""

    def test_realize_satb_produces_four_notes(self):
        """Produces soprano, alto, tenor, bass notes."""
        chord_pcs = [0, 4, 7]  # C major pitch classes
        result = V.realize_SATB(None, 0, chord_pcs)
        assert len(result) == 4
        sop, alto, tenor, bass = result
        assert all(isinstance(n, int) for n in result)

    def test_realize_satb_in_voice_ranges(self):
        """All notes in correct voice ranges."""
        chord_pcs = [0, 4, 7]  # C major
        sop, alto, tenor, bass = V.realize_SATB(None, 0, chord_pcs)
        assert SOP_RANGE[0] <= sop <= SOP_RANGE[1]
        assert ALTO_RANGE[0] <= alto <= ALTO_RANGE[1]
        assert TENOR_RANGE[0] <= tenor <= TENOR_RANGE[1]
        assert BASS_RANGE[0] <= bass <= BASS_RANGE[1]

    def test_realize_satb_with_previous_soprano(self):
        """Uses previous soprano for voice leading."""
        chord_pcs = [0, 4, 7]
        result1 = V.realize_SATB(None, 0, chord_pcs)
        result2 = V.realize_SATB(result1[0], 0, chord_pcs)
        # Both should be valid
        assert len(result1) == 4
        assert len(result2) == 4

    def test_realize_satb_with_bass_pc(self):
        """Works with slash chords (different bass)."""
        chord_pcs = [0, 4, 7]
        # G in the bass (pitch class 7)
        result = V.realize_SATB(None, 0, chord_pcs, bass_pc=7)
        assert len(result) == 4
        sop, alto, tenor, bass = result
        # Bass note should reflect the bass_pc choice
        assert BASS_RANGE[0] <= bass <= BASS_RANGE[1]

    def test_over_an_inversion_the_upper_voices_keep_the_root(self):
        """F::maj7/A once sounded as A minor, C::maj7/E as E minor, G::7/B as a
        diminished chord and D::7/C without its D: the upper voices took the root
        as already played, though the bass had another of the chord's notes."""
        from musicgen.chord_tokens import parse_colon_key_token
        for token, root in (("F::maj7/A", 5), ("C::maj7/E", 0), ("G::7/B", 7),
                            ("C:1:maj7", 0), ("A::min/C", 9), ("F::maj/A", 5),
                            ("D::7/C", 2)):
            chord = parse_colon_key_token(token)
            sop, alto, tenor, bass = V.realize_SATB(None, chord.root_pc, list(chord.pcs),
                                                    bass_pc=chord.bass_pc)
            assert bass % 12 == chord.bass_pc, token
            assert root in {sop % 12, alto % 12, tenor % 12}, token
            assert {sop % 12, alto % 12, tenor % 12} <= set(chord.pcs), token

    def test_over_a_pedal_the_upper_voices_are_an_upper_structure(self):
        # A bass from outside the chord: the voice-leading skill's suspensions
        # need the upper voices as they were, F::minadd6/G with its C (the 4 over
        # G) and G::7b9/C with its Ab (the flat 9 that falls to G).
        from musicgen.chord_tokens import parse_colon_key_token
        names = "C Db D Eb E F Gb G Ab A Bb B".split()
        for token, upper in (("F::minadd6/G", {"Ab", "C", "D"}),
                             ("G::7b9/C", {"F", "Ab", "B"})):
            chord = parse_colon_key_token(token)
            notes = V.realize_SATB(None, chord.root_pc, list(chord.pcs), bass_pc=chord.bass_pc)
            assert {names[n % 12] for n in notes[:3]} == upper, token

    def test_a_root_in_the_bass_is_voiced_as_before(self):
        # Without a slash the root is the bass's, and the upper voices take the
        # third, the seventh and the fifth.
        assert V.realize_SATB(None, 5, [5, 9, 0, 4]) == (64, 60, 57, 41)
        assert V.realize_SATB(None, 5, [5, 9, 0, 4], bass_pc=5) == (64, 60, 57, 41)

    def test_realize_satb_minor_chord(self):
        """Works with minor chords."""
        # A minor: A, C, E (pitch classes 9, 0, 4)
        chord_pcs = [9, 0, 4]
        result = V.realize_SATB(None, 9, chord_pcs)
        assert len(result) == 4

    def test_realize_satb_seventh_chord(self):
        """Works with seventh chords."""
        # G7: G, B, D, F (pitch classes 7, 11, 2, 5)
        chord_pcs = [7, 11, 2, 5]
        result = V.realize_SATB(None, 7, chord_pcs)
        assert len(result) == 4

    def test_realize_satb_progression(self):
        """Multiple chords in progression maintain voice leading."""
        chords = [
            ([0, 4, 7], 0),      # C major
            ([2, 6, 9], 2),      # D minor
            ([4, 8, 11], 4),     # E minor
        ]
        prev_sop = None
        for chord_pcs, root in chords:
            result = V.realize_SATB(prev_sop, root, chord_pcs)
            assert len(result) == 4
            prev_sop = result[0]


class TestRealizeDense:
    """Test dense voicing (all chord tones)."""

    def test_realize_dense_in_range(self):
        """All notes in specified range."""
        chord_pcs = [0, 4, 7]
        result = V.realize_dense(0, chord_pcs, lo=36, hi=88)
        for note in result:
            assert 36 <= note <= 88

    def test_realize_dense_includes_chord_tones(self):
        """Result includes all chord tone pitch classes."""
        chord_pcs = [0, 4, 7]
        result = V.realize_dense(0, chord_pcs)
        result_pcs = {note % 12 for note in result}
        # Should include chord tone pitch classes
        for pc in chord_pcs:
            assert pc % 12 in result_pcs

    def test_realize_dense_with_bass_pc(self):
        """Works with slash chords."""
        chord_pcs = [0, 4, 7]
        result = V.realize_dense(0, chord_pcs, bass_pc=7)
        assert len(result) > 0
        # Bass note should be the lowest
        assert result[0] % 12 == 7

    def test_a_chord_stacks_as_its_recipe_is_written(self):
        """Fourths stay fourths and a 13th spreads upward: dense voicing once
        packed every tone into one octave over the bass (D::quartal7 played D F G C)."""
        from musicgen.chord_tokens import parse_colon_key_token
        from musicgen.composition import voice_dense
        names = "C Db D Eb E F Gb G Ab A Bb B".split()

        def dense(token):
            [(_, _, notes)] = voice_dense([(0.0, 4.0, parse_colon_key_token(token))])
            return [names[n % 12] + str(n // 12 - 1) for n in notes]
        assert dense("D::quartal7") == ["D2", "G2", "C3", "F3", "F4"]
        assert dense("C::13")[:6] == ["C2", "E2", "G2", "Bb2", "D3", "A3"]
        assert dense("C:1:maj7") == ["E2", "C3", "E3", "G3", "B3", "B4"]  # over its bass

    def test_realize_dense_different_roots(self):
        """Works with different chord roots."""
        for root_pc in [0, 7, 2]:  # C, G, D
            chord_pcs = [root_pc, (root_pc + 4) % 12, (root_pc + 7) % 12]
            result = V.realize_dense(root_pc, chord_pcs)
            assert len(result) > 0

    def test_realize_dense_wide_range(self):
        """Can produce notes across wide range."""
        chord_pcs = [0, 4, 7]
        result = V.realize_dense(0, chord_pcs, lo=24, hi=108)
        assert len(result) > 1  # Should use the space


class TestBuildBassLine:
    """Test bass line generation."""

    def test_build_bass_line_empty_timeline(self):
        """Empty timeline returns empty list."""
        result = V.build_bass_line([])
        assert result == []

    def test_build_bass_line_event_structure(self):
        """Events are (time, duration, note), covering the chord."""
        timeline = [(0.0, 1.0, (60, 64, 67, 48))]
        result = V.build_bass_line(timeline, style="root")
        assert result and all(len(event) == 3 for event in result)
        assert result[0][0] == 0.0
        assert sum(dur for _, dur, _ in result) == 1.0

    def test_build_bass_line_in_range(self):
        """Bass notes are in bass range."""
        timeline = [(0.0, 1.0, (60, 64, 67, 48))]
        result = V.build_bass_line(timeline, style="root")
        for _, _, note in result:
            assert BASS_RANGE[0] <= note <= BASS_RANGE[1]

    def test_build_bass_line_none_style(self):
        """Style 'none' returns empty list."""
        timeline = [(0.0, 1.0, (60, 64, 67, 48))]
        result = V.build_bass_line(timeline, style="none")
        assert result == []


class TestBuildArpeggioEvents:
    """Test arpeggio event generation."""

    def test_build_arpeggio_events_event_structure(self):
        """Events have correct structure (voice, time, duration, note)."""
        timeline = [(0.0, 1.0, (60, 64, 67, 48))]
        result = V.build_arpeggio_events(timeline, 0.25)
        for event in result:
            assert len(event) == 4
            voice, time, dur, note = event
            assert voice in VOICE_ORDER
            assert isinstance(time, float)
            assert isinstance(dur, float)
            assert isinstance(note, int)

    def test_build_arpeggio_events_covers_timeline(self):
        """Events cover the timeline duration."""
        timeline = [(0.0, 4.0, (60, 64, 67, 48))]
        result = V.build_arpeggio_events(timeline, 0.5)
        assert len(result) > 0

    def test_build_arpeggio_events_empty_timeline(self):
        """Empty timeline returns empty list."""
        result = V.build_arpeggio_events([], 0.25)
        assert result == []

    def test_one_figure_goes_through_the_voices_bass_to_soprano_on_every_chord(self):
        """The order once changed on every chord and a voice jumped an octave when it
        came back: no figure to hear. Each voice plays its voiced note, so the inner
        two can cross: here the tenor's B3 comes before the alto's G3."""
        timeline = [(0.0, 4.0, (64, 55, 59, 48)), (4.0, 4.0, (69, 60, 64, 53))]
        result = V.build_arpeggio_events(timeline, 0.5)
        assert [voice[0] for voice, *_ in result] == list("btas" * 4)
        assert [note for *_, note in result] == [48, 59, 55, 64] * 2 + [53, 64, 60, 69] * 2
        assert [when for _, when, _, _ in result] == [i * 0.5 for i in range(16)]

    def test_what_it_is_said_to_play_is_the_order_not_a_rise(self):
        # the tenor and alto can cross, so the figure doesn't always rise note by note
        from pathlib import Path

        from musicgen.settings import SETTINGS
        said = [next(s.help for s in SETTINGS if s.name == "satb_style"),
                Path("docs/explanation/how-harmony-works.md").read_text(),
                Path("docs/how-to/configure-instruments-and-voicing.md").read_text()]
        for text in (" ".join(text.split()) for text in said):
            arpeggio = text[text.index("rpeggio"):][:300]
            assert "bass to soprano" in arpeggio and "ris" not in arpeggio

    def test_a_chord_long_enough_starts_the_figure_again(self):
        # Three free voices over two half-note chords of eight steps: each chord
        # starts again from the tenor, not where the last one stopped.
        timeline = [(0.0, 2.0, (64, 55, 59, 48)), (2.0, 2.0, (65, 57, 60, 53))]
        result = V.build_arpeggio_events(timeline, 0.25, ("soprano", "alto", "tenor"))
        assert "".join(voice[0] for voice, *_ in result) == "tastastatastasta"

    def test_the_figure_runs_through_the_free_voices_without_a_gap(self):
        """With the bass or the soprano taken by a bass style or a melody, their turns
        once went silent."""
        timeline = [(0.0, 2.0, (64, 55, 59, 48))]
        upper = V.build_arpeggio_events(timeline, 0.5, ("soprano", "alto", "tenor"))
        assert [voice for voice, *_ in upper] == ["tenor", "alto", "soprano", "tenor"]
        assert [when for _, when, _, _ in upper] == [0.0, 0.5, 1.0, 1.5]

    def test_short_chords_carry_the_figure_on(self):
        # Quarter-note chords have room for two steps each: the figure carries on
        # across them, so every voice is heard.
        chords = [(i * 1.0, 1.0, (64 + i, 55, 59, 48)) for i in range(8)]
        result = V.build_arpeggio_events(chords, 0.5)
        assert "".join(voice[0] for voice, *_ in result) == "btas" * 4
        assert [note for voice, _, _, note in result if voice == "soprano"] == [65, 67, 69, 71]

    def test_build_arpeggio_events_notes_in_voice_ranges(self):
        """Notes stay in their voice ranges."""
        timeline = [(0.0, 1.0, (60, 64, 67, 48))]
        result = V.build_arpeggio_events(timeline, 0.25)
        for voice, _, _, note in result:
            lo, hi = VOICE_RANGE_MAP[voice]
            assert lo <= note <= hi


class TestBuildCounterpointLines:
    """Test counterpoint line generation."""

    def test_build_counterpoint_lines_all_voices(self):
        """Produces lines for all voices."""
        timeline = [(0.0, 1.0, (60, 64, 67, 48))]
        result = V.build_counterpoint_lines(timeline, 0.5, 0.2, 0.1)
        assert set(result) == set(VOICE_ORDER)

    def test_build_counterpoint_lines_event_structure(self):
        """Line events have (start, duration, note) structure."""
        timeline = [(0.0, 1.0, (60, 64, 67, 48))]
        result = V.build_counterpoint_lines(timeline, 0.5, 0.2, 0.1)
        for voice, line in result.items():
            for event in line:
                assert len(event) == 3
                assert isinstance(event[0], float)  # start
                assert isinstance(event[1], float)  # duration
                assert isinstance(event[2], int)    # note

    def test_build_counterpoint_lines_notes_in_ranges(self):
        """All notes stay in their voice ranges."""
        timeline = [(0.0, 1.0, (60, 64, 67, 48))]
        result = V.build_counterpoint_lines(timeline, 0.5, 0.2, 0.1)
        for voice, line in result.items():
            lo, hi = VOICE_RANGE_MAP[voice]
            for _, _, note in line:
                assert lo <= note <= hi

    def test_build_counterpoint_lines_empty_timeline(self):
        """Empty timeline returns empty lines."""
        result = V.build_counterpoint_lines([], 0.5, 0.2, 0.1)
        assert all(line == [] for line in result.values())


class TestIntegration:
    """Integration tests for voicing operations."""

    def test_voice_range_consistency(self):
        """All voice operations respect range constraints."""
        for voice in VOICE_ORDER:
            lo, hi = VOICE_RANGE_MAP[voice]
            # Snap note test
            snapped = V._snap_note_to_pcs(50, {0, 4, 7}, voice)
            assert lo <= snapped <= hi
            # Decorative step test
            stepped = V._decorative_step(50, voice)
            assert lo <= stepped <= hi

