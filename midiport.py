# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
# https://github.com/galenspikes/music-generator
"""A take played live to a MIDI output port (``--port``), for TouchDesigner, a
hardware synth or a DAW listening through a virtual cable: IAC on a Mac, loopMIDI on
Windows. The take goes out as its MIDI file holds it, on its own channels and at its
own tempo; whatever receives it brings its own sounds.

Ports need ``python-rtmidi`` (``requirements-live.txt``), which only this module asks
for: the engine stays pure Python, because it also runs in the browser.
"""
import importlib.util
import sys
import time
from pathlib import Path

import mido

ALL_NOTES_OFF = 123
SUSTAIN = 64


def output_names() -> list[str]:
    """The MIDI output ports open now. Exits with one line if python-rtmidi, which
    mido needs to reach them, isn't installed."""
    if importlib.util.find_spec("rtmidi") is None:
        sys.exit("❌ --port needs python-rtmidi: pip install -r requirements-live.txt")
    return mido.get_output_names()


def find_port(name: str, names: list[str]) -> str:
    """The first of ``names`` that contains ``name``, case ignored. Exits with one line
    that lists the ports there are, or says there are none."""
    for port in names:
        if name.casefold() in port.casefold():
            return port
    if not names:
        sys.exit("❌ No MIDI output port is open. On a Mac, turn on the IAC Driver in "
                 "Audio MIDI Setup; on Windows, start loopMIDI.")
    sys.exit(f"❌ No MIDI output port has {name!r} in its name. The ports: "
             + ", ".join(names) + ".")


def play_to(port, midi: str | Path, *, now=time.monotonic, sleep=time.sleep,
            speed: float = 1.0) -> None:
    """Send the take in ``midi`` to ``port`` (anything with ``send``) in real time.
    However it ends (at the end of the take, on Ctrl+C or when sending fails), each
    note still down gets its note-off and each channel it used All Notes Off, so none
    hangs, and a sustain pedal still down comes up first; the exception, if any, goes on
    up. ``speed`` is for tests."""
    down: set[tuple[int, int]] = set()  # (channel, note) sounding now
    channels: set[int] = set()
    pedalled: set[int] = set()  # channels whose sustain pedal is down
    try:
        start, at = now(), 0.0
        for message in mido.MidiFile(midi):  # times in seconds, its tempo changes followed
            at += message.time / speed
            wait = start + at - now()
            if wait > 0:
                sleep(wait)
            if message.is_meta:
                continue
            port.send(message)
            if hasattr(message, "channel"):
                channels.add(message.channel)
            if message.type == "note_on" and message.velocity:
                down.add((message.channel, message.note))
            elif message.type in ("note_on", "note_off"):
                down.discard((message.channel, message.note))
            elif message.type == "control_change" and message.control == SUSTAIN:
                (pedalled.add if message.value >= 64 else pedalled.discard)(message.channel)
    finally:
        silence(port, down, channels, pedalled)


def silence(port, down: set[tuple[int, int]], channels: set[int],
            pedalled: set[int] = frozenset()) -> None:
    """The sustain pedal up on each channel in ``pedalled`` (All Notes Off leaves what it
    holds sounding), a note-off for each note in ``down``, then All Notes Off on each
    channel. Sends what it can: a port that has failed may refuse the rest."""
    messages = [mido.Message("control_change", channel=channel, control=SUSTAIN, value=0)
                for channel in sorted(pedalled)]
    messages += [mido.Message("note_off", channel=channel, note=note)
                 for channel, note in sorted(down)]
    messages += [mido.Message("control_change", channel=channel, control=ALL_NOTES_OFF)
                 for channel in sorted(channels)]
    for message in messages:
        try:
            port.send(message)
        except Exception:  # a broken port; the rest may still go
            pass


def play(midi: str | Path, port_name: str) -> None:
    """Open the port by its full name and send the take to it, then close it."""
    with mido.open_output(port_name) as port:
        play_to(port, midi)
