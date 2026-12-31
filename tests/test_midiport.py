"""--port: a take sent live to a MIDI output port (midiport.py). A stand-in port and a
stand-in clock check what is sent and when, without a port or the time it takes; one
test sends to a real virtual port where python-rtmidi can make one."""

import importlib.util
import sys
import time
from pathlib import Path

import mido
import pytest

import midiport
import music_generator as mg


class Port:
    """Records what it is sent, and when by the stand-in clock."""

    def __init__(self, clock, fail_after=None):
        self.clock, self.sent, self.fail_after = clock, [], fail_after

    def send(self, message):
        if self.fail_after is not None and len(self.sent) >= self.fail_after:
            raise OSError("the port went away")
        self.sent.append((round(self.clock.t, 6), message))


class Clock:
    """``now`` and ``sleep`` without waiting; ``stop_after`` sleeps, Ctrl+C."""

    def __init__(self, stop_after=None):
        self.t, self.sleeps, self.stop_after = 0.0, 0, stop_after

    def now(self):
        return self.t

    def sleep(self, seconds):
        self.sleeps += 1
        if self.stop_after is not None and self.sleeps > self.stop_after:
            raise KeyboardInterrupt
        self.t += seconds


@pytest.fixture
def take(tmp_path):
    """Two tracks: at 120 bpm a chord on channel 0 for a beat, then at 60 bpm a drum
    hit on 9 and a lead note on 4 for a beat. In seconds: 0, 0.5, then 0.5 and 1.5."""
    midi = mido.MidiFile(ticks_per_beat=480)
    meta, notes = mido.MidiTrack(), mido.MidiTrack()
    midi.tracks += [meta, notes]
    meta += [mido.MetaMessage("set_tempo", tempo=500_000, time=0),
             mido.MetaMessage("set_tempo", tempo=1_000_000, time=480)]
    notes += [mido.Message("note_on", channel=0, note=60, velocity=80, time=0),
              mido.Message("note_on", channel=0, note=64, velocity=80, time=0),
              mido.Message("note_off", channel=0, note=60, time=480),
              mido.Message("note_on", channel=0, note=64, velocity=0, time=0),
              mido.Message("note_on", channel=9, note=36, velocity=100, time=0),
              mido.Message("note_on", channel=4, note=72, velocity=90, time=0),
              mido.Message("note_off", channel=9, note=36, time=0),
              mido.Message("note_off", channel=4, note=72, time=480)]
    path = tmp_path / "take.mid"
    midi.save(path)
    return path


def notes(sent):
    return [(t, m.type, m.channel, m.note) for t, m in sent if m.type.startswith("note")]


def all_notes_off(sent):
    return sorted(m.channel for _, m in sent
                  if m.type == "control_change" and m.control == midiport.ALL_NOTES_OFF)


# --- what is sent, and when -----------------------------------------------------------

def test_a_take_goes_out_on_its_channels_at_its_times_and_tempo_changes(take):
    clock = Clock()
    port = Port(clock)
    midiport.play_to(port, take, now=clock.now, sleep=clock.sleep)
    assert notes(port.sent) == [
        (0.0, "note_on", 0, 60), (0.0, "note_on", 0, 64),
        (0.5, "note_off", 0, 60), (0.5, "note_on", 0, 64),
        (0.5, "note_on", 9, 36), (0.5, "note_on", 4, 72), (0.5, "note_off", 9, 36),
        (1.5, "note_off", 4, 72)]  # a beat at 60 bpm after the tempo change
    # Nothing was left down; the channels it used are cleared all the same.
    assert all_notes_off(port.sent) == [0, 4, 9]


def test_a_take_made_by_the_command_line_goes_out_as_its_file_holds_it(tmp_path, monkeypatch):
    monkeypatch.setattr(mg, "MIDI_DIR", tmp_path)
    monkeypatch.setattr(sys, "argv", ["music_generator.py", "--keys", "C::maj7, F::maj7",
                                      "--seconds", "8", "--lead", "--perc-main", "qb, eg, qc, eg",
                                      "--seed", "3", "--out", "live"])
    mg.main()
    [made] = (tmp_path / "live").glob("*.mid")
    in_file = [m for m in mido.MidiFile(made) if not m.is_meta]
    clock = Clock()
    port = Port(clock)
    midiport.play_to(port, made, now=clock.now, sleep=clock.sleep)
    assert [m for _, m in port.sent][:len(in_file)] == in_file
    assert {m.channel for m in in_file if m.type == "note_on"} >= {0, 1, 2, 3, 4, 9}
    assert clock.t == pytest.approx(mido.MidiFile(made).length)


# --- nothing hangs --------------------------------------------------------------------

def test_ctrl_c_partway_lets_every_sounding_note_go(take):
    clock = Clock(stop_after=1)  # stopped while the lead note sounds
    port = Port(clock)
    with pytest.raises(KeyboardInterrupt):
        midiport.play_to(port, take, now=clock.now, sleep=clock.sleep)
    down = set()
    for _, m in port.sent:
        if m.type == "note_on" and m.velocity:
            down.add((m.channel, m.note))
        elif m.type in ("note_on", "note_off"):
            down.discard((m.channel, m.note))
    assert down == set()
    assert notes(port.sent)[-1] == (0.5, "note_off", 4, 72)
    assert all_notes_off(port.sent) == [0, 4, 9]


def test_ctrl_c_under_the_sustain_pedal_lifts_it_before_letting_the_notes_go(tmp_path):
    midi = mido.MidiFile(ticks_per_beat=480)
    midi.tracks.append(mido.MidiTrack([
        mido.Message("control_change", channel=0, control=64, value=127, time=0),
        mido.Message("control_change", channel=1, control=64, value=127, time=0),
        mido.Message("note_on", channel=0, note=60, velocity=80, time=0),
        mido.Message("control_change", channel=1, control=64, value=0, time=240),
        mido.Message("note_off", channel=0, note=60, time=240),
        mido.Message("control_change", channel=0, control=64, value=0, time=480)]))
    midi.save(tmp_path / "held.mid")
    clock = Clock(stop_after=2)  # stopped after the note ends, the pedal holding it
    port = Port(clock)
    with pytest.raises(KeyboardInterrupt):
        midiport.play_to(port, tmp_path / "held.mid", now=clock.now, sleep=clock.sleep)
    # Channel 1's pedal came up in the take; channel 0's is lifted, then both are cleared.
    assert [(m.channel, m.control, m.value) for _, m in port.sent[-3:]] == [
        (0, 64, 0), (0, 123, 0), (1, 123, 0)]


def test_a_port_that_fails_partway_still_gets_what_it_takes_and_the_error_goes_on(take):
    clock = Clock()
    port = Port(clock, fail_after=1)
    with pytest.raises(OSError, match="went away"):
        midiport.play_to(port, take, now=clock.now, sleep=clock.sleep)
    assert notes(port.sent) == [(0.0, "note_on", 0, 60)]


# --- finding the port -----------------------------------------------------------------

def test_a_port_is_found_by_part_of_its_name_case_ignored():
    names = ["Network Session 1", "IAC Driver Bus 1", "IAC Driver Bus 2"]
    assert midiport.find_port("iac", names) == "IAC Driver Bus 1"
    assert midiport.find_port("bus 2", names) == "IAC Driver Bus 2"
    assert midiport.find_port("LOOPMIDI", ["loopMIDI Port"]) == "loopMIDI Port"


def test_no_matching_port_lists_the_ports_there_are():
    with pytest.raises(SystemExit) as stop:
        midiport.find_port("touch", ["IAC Driver Bus 1", "loopMIDI Port"])
    assert str(stop.value) == ("❌ No MIDI output port has 'touch' in its name. "
                               "The ports: IAC Driver Bus 1, loopMIDI Port.")


def test_no_port_at_all_says_how_to_make_one():
    with pytest.raises(SystemExit, match="turn on the IAC Driver in Audio MIDI Setup"):
        midiport.find_port("iac", [])


# --- the command line -----------------------------------------------------------------

def run_cli(monkeypatch, tmp_path, *flags):
    monkeypatch.setattr(mg, "MIDI_DIR", tmp_path / "midi")
    monkeypatch.setattr(sys, "argv", ["music_generator.py", "--keys", "C", "--seconds", "1",
                                      "--out", "live", *flags])
    mg.main()


def test_without_python_rtmidi_it_says_what_to_install_before_any_take_is_made(
        monkeypatch, tmp_path):
    find_spec = importlib.util.find_spec
    monkeypatch.setattr(importlib.util, "find_spec",
                        lambda name, *a: None if name == "rtmidi" else find_spec(name, *a))
    with pytest.raises(SystemExit) as stop:
        run_cli(monkeypatch, tmp_path, "--port", "iac")
    assert str(stop.value) == "❌ --port needs python-rtmidi: pip install -r requirements-live.txt"
    assert not (tmp_path / "midi").exists()


def test_port_and_play_together_is_refused(monkeypatch, tmp_path, capsys):
    with pytest.raises(SystemExit) as stop:
        run_cli(monkeypatch, tmp_path, "--port", "iac", "--play")
    assert stop.value.code == 2
    assert "--port and --play can't play together yet" in capsys.readouterr().err
    assert not (tmp_path / "midi").exists()


def test_the_command_line_sends_the_take_to_the_port_it_names(monkeypatch, tmp_path, capsys):
    sent = []
    monkeypatch.setattr(midiport, "output_names", lambda: ["IAC Driver Bus 1"])
    monkeypatch.setattr(midiport, "play", lambda midi, port: sent.append((Path(midi), port)))
    run_cli(monkeypatch, tmp_path, "--port", "iac")
    [(midi, port)] = sent
    assert port == "IAC Driver Bus 1" and midi.parent == tmp_path / "midi" / "live"
    assert f"Playing {midi.name} to IAC Driver Bus 1 (Ctrl+C stops it)" in capsys.readouterr().out


def test_ctrl_c_on_the_command_line_stops_quietly(monkeypatch, tmp_path, capsys):
    def stopped(midi, port):
        raise KeyboardInterrupt
    monkeypatch.setattr(midiport, "output_names", lambda: ["IAC Driver Bus 1"])
    monkeypatch.setattr(midiport, "play", stopped)
    with pytest.raises(SystemExit) as stop:
        run_cli(monkeypatch, tmp_path, "--port", "iac")
    assert stop.value.code == 130
    assert capsys.readouterr().out.rstrip().endswith("Stopped.")


# --- a real port ----------------------------------------------------------------------

@pytest.mark.skipif(importlib.util.find_spec("rtmidi") is None or sys.platform == "win32",
                    reason="needs python-rtmidi, and a system that makes virtual ports")
def test_a_virtual_port_receives_the_take(take):
    name = f"Capricorn test {time.monotonic_ns()}"
    try:
        listener = mido.open_input(name, virtual=True)
    except OSError as exc:  # no MIDI system here (a container without ALSA's sequencer)
        pytest.skip(f"can't open a virtual port: {exc}")
    with listener:
        time.sleep(0.2)  # the system lists a new port a moment later
        midiport.play(take, midiport.find_port(name, midiport.output_names()))
        time.sleep(0.2)
        heard = [m for m in listener.iter_pending()]
    assert [(m.type, m.channel, m.note) for m in heard if m.type.startswith("note")][:3] == [
        ("note_on", 0, 60), ("note_on", 0, 64), ("note_off", 0, 60)]
    assert sorted(m.channel for m in heard if m.type == "control_change") == [0, 4, 9]
