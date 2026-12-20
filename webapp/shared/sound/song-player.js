// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
import { audio, newVoice, onFont, RATE, unlock, useFont } from "./sound.js";
import { readMidi } from "./midi.js";

const clock = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
const LEAD = 0.03; // seconds between scheduling a sound and hearing it

/** <song-player>: plays a MIDI file through the page's synth and SoundFont.
 *
 *  `src` is the file's URL; `notes`, `seconds` and `bpm` are what's in it once it
 *  has loaded ("load"). `start()`, `stop()`, `playing` and `currentTime` (settable)
 *  are the transport; "start" and "stop" say when it changes. The take renders
 *  much faster than it plays, so it can start before it has all been rendered. */
export class SongPlayer extends HTMLElement {
  #src = "";
  #midi = null;
  #take = null;
  #pieces = []; // { at, buffer }: the audio so far, in order, `at` in samples
  #rendered = 0; // samples
  #complete = false; // it is all here ("rendered")
  #startNext = false; // start as soon as there is something to play
  #sources = new Set();
  #origin = null; // the audio clock's time at the song's start, while playing
  #resting = 0; // where it stands while stopped
  #font = { state: "loading" };
  #problem = "";
  #voice = newVoice({
    onAudio: ({ left, right }) => this.#add(left, right),
    onEnd: () => { this.#complete = true; this.dispatchEvent(new Event("rendered")); },
    onError: (error) => { this.#problem = error; this.#show(); },
  });

  connectedCallback() {
    if (!this.firstChild) {
      this.innerHTML = `<button class="play" type="button"></button>
        <span class="time"></span>
        <input class="seek" type="range" min="0" step="0.01" aria-label="position" />
        <span class="say" role="status"></span>`;
      this.querySelector(".play").onclick = () => this.toggle();
      this.querySelector(".seek").oninput = (e) => { this.currentTime = Number(e.target.value); };
    }
    this.unlisten = onFont((font) => {
      const changed = font.state === "ready" && this.#font.state !== "ready";
      this.#font = font;
      if (changed) this.#render(); else this.#show();
    });
  }

  disconnectedCallback() { this.stop(); this.unlisten(); }

  get src() { return this.#src; }
  set src(url) {
    this.stop();
    this.#src = url;
    this.#resting = 0;
    this.#clear();
    this.#midi = this.#take = null;
    fetch(url).then((r) => r.arrayBuffer()).then((midi) => {
      if (url !== this.#src) return;
      this.#midi = midi;
      this.#take = readMidi(midi);
      if (this.#font.state === "ready") this.#render();
      this.#show();
      this.dispatchEvent(new Event("load"));
    });
  }

  get notes() { return this.#take?.notes ?? []; }
  get seconds() { return this.#take?.seconds ?? 0; }
  get bpm() { return this.#take?.bpm ?? 0; }
  get playing() { return this.#origin !== null; }
  get canPlay() { return this.#pieces.length > 0; }

  get currentTime() {
    if (!this.playing) return this.#resting;
    return Math.min(Math.max(0, audio().currentTime - this.#origin), this.#length());
  }
  set currentTime(seconds) {
    const playing = this.playing;
    this.#silence();
    this.#resting = Math.min(Math.max(0, seconds), this.#length());
    if (playing) this.#play();
    this.#show();
  }

  start() {
    unlock();
    if (this.#font.state === "failed") { useFont(this.#font.font); return; } // try again
    if (this.playing || !this.canPlay) return;
    this.#play();
    this.dispatchEvent(new Event("start"));
    this.#show();
  }

  /** Start, or else once the take that's loading is far enough. */
  startWhenReady() { this.#startNext = true; }

  stop() {
    this.#startNext = false;
    if (!this.playing) return;
    this.#resting = this.currentTime >= this.#length() ? 0 : this.currentTime;
    this.#silence();
    this.dispatchEvent(new Event("stop"));
    this.#show();
  }

  toggle() { if (this.playing) this.stop(); else this.start(); }

  /** What it plays, as a 16-bit WAV file. */
  async wav() {
    while (!this.#complete) await new Promise((done) => this.addEventListener("rendered", done, { once: true }));
    const frames = this.#rendered;
    const out = new DataView(new ArrayBuffer(44 + frames * 4));
    const text = (at, s) => [...s].forEach((c, i) => out.setUint8(at + i, c.charCodeAt(0)));
    text(0, "RIFF"); out.setUint32(4, 36 + frames * 4, true); text(8, "WAVEfmt ");
    out.setUint32(16, 16, true); out.setUint16(20, 1, true); out.setUint16(22, 2, true);
    out.setUint32(24, RATE, true); out.setUint32(28, RATE * 4, true);
    out.setUint16(32, 4, true); out.setUint16(34, 16, true);
    text(36, "data"); out.setUint32(40, frames * 4, true);
    for (const { at, buffer } of this.#pieces) {
      [0, 1].forEach((side) => buffer.getChannelData(side).forEach((x, i) =>
        out.setInt16(44 + (at + i) * 4 + side * 2, Math.max(-1, Math.min(1, x)) * 32767, true)));
    }
    return new Blob([out], { type: "audio/wav" });
  }

  // With the room that's left after the last note.
  #length() { return Math.max(this.seconds, this.#rendered / RATE); }

  #clear() {
    this.#voice.drop();
    this.#pieces = [];
    this.#rendered = 0;
    this.#complete = false;
    this.#problem = "";
  }

  #render() {
    if (!this.#midi) return;
    // With another SoundFont, it carries on from where it was.
    this.#startNext ||= this.playing;
    this.#resting = this.currentTime;
    this.#silence();
    this.#clear();
    this.#voice.render(this.#midi.slice(0));
    this.#show();
  }

  #add(left, right) {
    const buffer = audio().createBuffer(2, left.length, RATE);
    buffer.copyToChannel(left, 0);
    buffer.copyToChannel(right, 1);
    const piece = { at: this.#rendered, buffer };
    this.#pieces.push(piece);
    this.#rendered += left.length;
    if (this.playing) this.#schedule(piece);
    else if (this.#startNext && this.#rendered / RATE > this.#resting) { this.#startNext = false; this.start(); }
    if (this.#pieces.length === 1) this.#show();
  }

  #play() {
    // On a sample, so that one piece follows the other without a seam.
    const from = Math.round(this.#resting * RATE);
    this.#origin = (Math.ceil((audio().currentTime + LEAD) * RATE) - from) / RATE;
    this.#pieces.forEach((piece) => this.#schedule(piece));
    this.#tick();
  }

  #schedule({ at, buffer }) {
    const late = audio().currentTime + LEAD / 2 - (this.#origin + at / RATE);
    const skip = Math.max(0, late);
    if (skip >= buffer.duration) return;
    const source = new AudioBufferSourceNode(audio(), { buffer });
    source.connect(audio().destination);
    source.start(this.#origin + at / RATE + skip, skip);
    source.onended = () => this.#sources.delete(source);
    this.#sources.add(source);
  }

  #silence() {
    this.#sources.forEach((source) => source.stop());
    this.#sources.clear();
    this.#origin = null;
  }

  #tick = () => {
    if (!this.playing) return;
    if (audio().currentTime - this.#origin >= this.#length()) this.stop();
    else { this.#show(); requestAnimationFrame(this.#tick); }
  };

  #show() {
    if (!this.firstChild) return;
    const { state, size, total } = this.#font;
    const play = this.querySelector(".play"), seek = this.querySelector(".seek");
    play.disabled = state !== "failed" && !this.canPlay;
    play.textContent = this.playing ? "■" : "▶";
    play.setAttribute("aria-label", this.playing ? "stop" : "play");
    seek.max = this.#length();
    seek.value = this.currentTime;
    this.querySelector(".time").textContent = `${clock(this.currentTime)} / ${clock(this.seconds)}`;
    this.querySelector(".say").textContent =
      state === "failed" ? "The sounds didn't load. Press play to try again."
      : state === "loading" ? (size && total ? `loading sounds ${Math.round(100 * size / total)}%` : "loading sounds…")
      : this.#problem ? `This didn't play: ${this.#problem}`
      : "";
  }
}

customElements.define("song-player", SongPlayer);
