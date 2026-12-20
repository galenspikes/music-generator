// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// What's in a MIDI file, for drawing and for its length. Playing it is FluidSynth's job.

/** { notes: [{ pitch, start, end, channel, drum }], seconds, bpm }, times in seconds. */
export function readMidi(buffer) {
  const bytes = new DataView(buffer);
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
        if (began !== undefined) spans.push({ pitch: a, channel, from: began, to: tick });
        if (kind === 9 && b) open.set(key, tick); else open.delete(key);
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
  const notes = spans.map(({ pitch, channel, from, to }) =>
    ({ pitch, channel, drum: channel === 9, start: seconds(from), end: seconds(to) }))
    .sort((a, b) => a.start - b.start);
  return { notes, seconds: notes.reduce((last, n) => Math.max(last, n.end), 0),
           bpm: 60 / (tempos[0]?.beat || 0.5) };
}
