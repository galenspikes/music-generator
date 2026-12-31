// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// What's in a MIDI file, for drawing and for its length. Playing it is FluidSynth's job.

/** { notes: [{ pitch, velocity, start, end, channel, drum }], seconds, bpm }, times in seconds. */
export function readMidi(buffer) {
  const bytes = new DataView(buffer);
  // Anything else reads as no notes, and FluidSynth plays it as silence.
  if (bytes.byteLength < 14 || bytes.getUint32(0) !== 0x4d546864) throw new Error("this isn't a MIDI file"); // "MThd"
  let at = 0;
  const u8 = () => bytes.getUint8(at++);
  const u32 = () => { at += 4; return bytes.getUint32(at - 4); };
  const varlen = () => {
    let value = 0, byte;
    do { byte = u8(); value = (value << 7) | (byte & 127); } while (byte & 128);
    return value;
  };
  const ticksPerBeat = bytes.getUint16(12);
  const tempos = [], spans = [];
  at = 8 + bytes.getUint32(4);
  while (at < bytes.byteLength) {
    at += 4; // "MTrk"
    const end = u32() + at; // u32() moves `at` first
    const open = new Map();
    let tick = 0, status = 0;
    while (at < end) {
      tick += varlen();
      if (bytes.getUint8(at) & 128) status = u8(); // else: the same kind as the last one
      if (status === 0xff) {
        const type = u8(), size = varlen();
        if (type === 0x51) tempos.push({ tick, beat: ((u8() << 16) | (u8() << 8) | u8()) / 1e6 });
        else at += size;
      } else if (status >= 0xf0) at += varlen();
      else {
        const kind = status >> 4, channel = status & 15, a = u8();
        const b = kind === 12 || kind === 13 ? 0 : u8();
        if (kind !== 8 && kind !== 9) continue;
        const key = channel * 128 + a, began = open.get(key);
        if (began !== undefined) spans.push({ pitch: a, velocity: began.velocity, channel, from: began.tick, to: tick });
        if (kind === 9 && b) open.set(key, { tick, velocity: b }); else open.delete(key);
      }
    }
    at = end;
  }

  tempos.sort((a, b) => a.tick - b.tick);
  // Where each tempo starts, in seconds.
  let now = { tick: 0, time: 0, beat: 0.5 };
  const map = [now, ...tempos.map(({ tick, beat }) => {
    now = { tick, beat, time: now.time + (tick - now.tick) / ticksPerBeat * now.beat };
    return now;
  })];
  const seconds = (tick) => {
    let low = 0, high = map.length - 1;
    while (low < high) { // the last tempo that has started
      const mid = (low + high + 1) >> 1;
      if (map[mid].tick <= tick) low = mid; else high = mid - 1;
    }
    return map[low].time + (tick - map[low].tick) / ticksPerBeat * map[low].beat;
  };
  const notes = spans.map(({ pitch, velocity, channel, from, to }) =>
    ({ pitch, velocity, channel, drum: channel === 9, start: seconds(from), end: seconds(to) }))
    .sort((a, b) => a.start - b.start);
  // The tempo it starts at: the last at its first tick, as FluidSynth plays it.
  const first = map.findLast((m) => m.tick === 0);
  return { notes, seconds: notes.reduce((last, n) => Math.max(last, n.end), 0),
           bpm: 60 / first.beat };
}

/** A MIDI file (an ArrayBuffer) of notes: [{ pitch, start, end }], times in seconds. */
export function writeMidi(notes, { program, velocity }) {
  const TICKS = 1000; // a beat, which lasts one second: ticks are milliseconds
  const varlen = (n) => (n < 128 ? [n] : [...varlen(n >> 7).map((b) => b | 128), n & 127]);
  const size = (n) => [n >> 24, n >> 16, n >> 8, n].map((b) => b & 255);
  const text = (s) => [...s].map((c) => c.charCodeAt(0));
  const events = notes.flatMap(({ pitch, start, end }) => [
    { at: Math.round(start * TICKS), data: [0x90, pitch, velocity] },
    { at: Math.round(end * TICKS), data: [0x80, pitch, 0] },
  ]).sort((a, b) => a.at - b.at || a.data[0] - b.data[0]); // a note ends before it starts again
  let now = 0;
  const track = [0, 0xff, 0x51, 3, 0x0f, 0x42, 0x40, 0, 0xc0, program];
  for (const { at, data } of events) {
    track.push(...varlen(at - now), ...data);
    now = at;
  }
  track.push(0, 0xff, 0x2f, 0);
  return new Uint8Array([...text("MThd"), ...size(6), 0, 0, 0, 1, TICKS >> 8, TICKS & 255,
                         ...text("MTrk"), ...size(track.length), ...track]).buffer;
}
