// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
import { audio, loadingText, newVoice, onFont, RATE, unlock, useFont } from "./sound.js";
import { readMidi } from "./midi.js";

const clock = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
const LEAD = 0.03; // seconds between scheduling a sound and hearing it
const FADE = 0.05; // seconds, so that stopping doesn't click
const AHEAD = 4; // seconds of audio ready to play: the rest stays 16-bit, at half the size

/** <song-player>: plays a MIDI file through the page's synth and SoundFont.
 *
 *  `src` is the file's URL, or `load(midi)` takes its bytes; `notes`, `seconds` and `bpm` are what's in it once it
 *  has loaded ("load"). `start()`, `stop()`, `playing` and `currentTime` (settable)
 *  are the transport, and `start(at)` starts it at a time on the page's audio clock, so
 *  that one take can follow another without a gap; "start" and "stop" say when it changes, and "error" that it
 *  can't play. With `loop` it starts over every so many seconds. The take renders
 *  much faster than it plays, so it can start before it has all been rendered; played
 *  from past what's made, it waits there until it is, and says so, and started before
 *  any of it is made, it starts once some is (a second start, or stop, calls that off). It keeps the take as
 *  16-bit samples, as its WAV holds them, and turns them into sound a few seconds ahead
 *  of where it plays. The audio clock says when to make more, not a timer, which a
 *  page in the background may hold back for up to a minute. */
export class SongPlayer extends HTMLElement {
  /** Seconds from one start to the next, without a gap; 0 plays it once. */
  loop = 0;
  #src = "";
  #midi = null;
  #take = null;
  #pieces = []; // { at, samples }: the audio so far, in order, `at` in frames, left and right in turn
  #rendered = 0; // samples
  #complete = false; // it is all here ("rendered")
  #startNext = false; // start as soon as there is something to play, where it stands
  #forWav = 0; // how many wav() calls are waiting for the rest of the take
  #sources = new Set();
  #out = null; // what they play into, while playing
  #passes = 0; // how many times through it have begun
  #feeding = []; // { pass, next }: the times through still to schedule, and their next piece
  #wake = null; // a silent sound whose end says to schedule more
  #origin = null; // the audio clock's time at the song's start, while playing
  #resting = 0; // where it stands while stopped
  #font = { state: "loading" };
  #problem = "";
  #voice = newVoice({
    onAudio: ({ samples }) => this.#add(samples),
    onEnd: () => { this.#complete = true; this.#show(); this.dispatchEvent(new Event("rendered")); },
    onError: (error) => this.#fail(error),
  });

  connectedCallback() {
    if (!this.firstChild) {
      this.innerHTML = `<button class="play" type="button"></button>
        <span class="time"></span>
        <span class="track"><input class="seek" type="range" min="0" step="0.01" aria-label="position" /></span>
        <span class="say" role="status"></span>`;
      this.querySelector(".play").onclick = () => this.toggle();
      this.querySelector(".seek").oninput = (e) => { this.currentTime = Number(e.target.value); };
    }
    this.unlisten = onFont((font) => {
      const changed = font.state === "ready" && this.#font.state !== "ready";
      this.#font = font;
      if (changed) this.#render();
      this.#show();
    });
  }

  disconnectedCallback() { this.stop(); this.unlisten(); }

  get src() { return this.#src; }
  set src(url) {
    this.#unload();
    this.#src = url;
    fetch(url).then((r) => (r.ok ? r.arrayBuffer() : Promise.reject(new Error(`HTTP ${r.status}`))))
      .then((midi) => { if (url === this.#src) this.#open(midi); })
      .catch((e) => { if (url === this.#src) this.#fail(e.message); });
  }

  /** Play this MIDI file: an ArrayBuffer. */
  load(midi) {
    this.#unload();
    this.#src = "";
    this.#open(midi);
  }

  get notes() { return this.#take?.notes ?? []; }
  get seconds() { return this.#take?.seconds ?? 0; }
  get bpm() { return this.#take?.bpm ?? 0; }
  get playing() { return this.#origin !== null; }
  get canPlay() { return this.#pieces.length > 0; }

  get currentTime() {
    if (!this.playing) return this.#resting;
    const played = Math.max(0, audio().currentTime - this.#origin);
    return this.loop ? played % this.loop : Math.min(played, this.#length());
  }
  set currentTime(seconds) {
    const playing = this.playing;
    this.#silence();
    this.#resting = Math.min(Math.max(0, seconds), this.#length());
    if (playing && this.#ahead()) {
      this.#startNext = true; // it carries on from here once it's made
      this.dispatchEvent(new Event("stop"));
    } else if (playing) this.#play();
    this.#show();
  }

  start(at) {
    unlock();
    if (this.#font.state === "failed") { useFont(this.#font.font); return; } // try again
    if (this.playing) return;
    // None of it made yet, or not as far as where it stands: it starts once it is.
    if (!this.canPlay || this.#ahead()) {
      if (this.#src || this.#midi) this.#startNext = true;
      this.#show();
      return;
    }
    this.#play(at);
    this.dispatchEvent(new Event("start"));
    this.#show();
  }

  /** Start, or else once the take that's loading is far enough. */
  startWhenReady() {
    unlock(); // now, while it's still the click or key that asked for it
    this.#startNext = true;
  }

  stop() {
    const waiting = this.#startNext;
    this.#startNext = false;
    if (!this.playing) { if (waiting) this.#show(); return; }
    this.#resting = this.currentTime >= this.#length() ? 0 : this.currentTime;
    this.#silence();
    this.dispatchEvent(new Event("stop"));
    this.#show();
  }

  toggle() { if (this.playing || this.#startNext) this.stop(); else this.start(); }

  /** What it plays, as a 16-bit WAV file. */
  async wav() {
    if (!this.#complete) {
      this.#forWav++;
      this.#show();
      try {
        while (!this.#complete) await new Promise((done) => this.addEventListener("rendered", done, { once: true }));
      } finally {
        this.#forWav--;
        this.#show();
      }
    }
    const frames = this.#rendered;
    const head = new DataView(new ArrayBuffer(44));
    const text = (at, s) => [...s].forEach((c, i) => head.setUint8(at + i, c.charCodeAt(0)));
    text(0, "RIFF"); head.setUint32(4, 36 + frames * 4, true); text(8, "WAVEfmt ");
    head.setUint32(16, 16, true); head.setUint16(20, 1, true); head.setUint16(22, 2, true);
    head.setUint32(24, RATE, true); head.setUint32(28, RATE * 4, true);
    head.setUint16(32, 4, true); head.setUint16(34, 16, true);
    text(36, "data"); head.setUint32(40, frames * 4, true);
    // The samples as they are kept, which is a WAV's order (every browser's machine is
    // little-endian, as a WAV is).
    return new Blob([head, ...this.#pieces.map(({ samples }) => samples)], { type: "audio/wav" });
  }

  // With the room that's left after the last note.
  #length() { return Math.max(this.seconds, this.#rendered / RATE); }

  // Whether where it stands is past the audio made so far.
  #ahead() { return !this.#complete && this.#resting >= this.#rendered / RATE; }

  #unload() {
    this.stop();
    this.#resting = 0;
    this.#clear();
    this.#midi = this.#take = null;
  }

  #open(midi) {
    try {
      this.#take = readMidi(midi);
    } catch (e) {
      this.#fail(e.message);
      return;
    }
    this.#midi = midi;
    if (this.#font.state === "ready") this.#render();
    this.#show();
    this.dispatchEvent(new Event("load"));
  }

  #fail(problem) {
    this.#problem = problem;
    this.#show();
    this.dispatchEvent(new Event("error"));
  }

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

  #add(samples) {
    this.#pieces.push({ at: this.#rendered, samples });
    this.#rendered += samples.length / 2;
    if (this.playing) this.#keepAhead();
    else if (this.#startNext && this.#rendered / RATE > this.#resting) { this.#startNext = false; this.start(); }
    this.#show(); // how far it's made
  }

  #play(at = audio().currentTime + LEAD) {
    // On a sample, so that one piece follows the other without a seam.
    const from = Math.round(this.#resting * RATE);
    this.#origin = (Math.ceil(at * RATE) - from) / RATE;
    this.#out = new GainNode(audio());
    this.#out.connect(audio().destination);
    this.#passes = 0;
    this.#feeding = [];
    this.#keepAhead();
    this.#tick();
  }

  // Where a piece starts on the audio clock, the times through it counted from 0.
  #when(pass, at) { return this.#origin + (Math.round(pass * this.loop * RATE) + at) / RATE; }

  // Schedules what starts in the next AHEAD seconds, then waits on the audio clock until
  // the next piece is that close. With `loop`, each time through rings on over the next.
  #keepAhead = () => {
    if (!this.playing) return;
    const now = audio().currentTime, until = now + AHEAD;
    while ((this.loop || !this.#passes) && this.#when(this.#passes, 0) < until) {
      this.#feeding.push({ pass: this.#passes++, next: 0 });
    }
    // The next time through that hasn't begun: with `loop` there is always one, and once
    // otherwise, if it starts later than that (`start(at)`).
    let soonest = this.loop || !this.#passes ? this.#when(this.#passes, 0) : Infinity;
    for (const pass of this.#feeding) {
      for (; pass.next < this.#pieces.length; pass.next++) {
        const start = this.#when(pass.pass, this.#pieces[pass.next].at);
        if (start >= until) { soonest = Math.min(soonest, start); break; }
        this.#schedule(this.#pieces[pass.next], start);
      }
    }
    // A time through is done once it has every piece. Until then, a new one wakes it.
    this.#feeding = this.#feeding.filter(({ next }) => !this.#complete || next < this.#pieces.length);
    this.#unwake();
    if (soonest === Infinity) return;
    const wake = new AudioBufferSourceNode(audio(), { buffer: audio().createBuffer(1, 1, RATE) });
    wake.connect(this.#out);
    wake.onended = () => { if (this.#wake === wake) this.#keepAhead(); };
    wake.start(Math.max(now, soonest - AHEAD));
    this.#wake = wake;
  };

  #unwake() {
    if (this.#wake) { this.#wake.onended = null; this.#wake.stop(); }
    this.#wake = null;
  }

  #schedule({ samples }, start) {
    const frames = samples.length / 2;
    const skip = Math.max(0, audio().currentTime + LEAD / 2 - start);
    if (skip >= frames / RATE) return;
    const buffer = audio().createBuffer(2, frames, RATE);
    const [left, right] = [buffer.getChannelData(0), buffer.getChannelData(1)];
    for (let i = 0; i < frames; i++) {
      left[i] = samples[2 * i] / 32767;
      right[i] = samples[2 * i + 1] / 32767;
    }
    const source = new AudioBufferSourceNode(audio(), { buffer });
    source.connect(this.#out);
    source.start(start + skip, skip);
    source.onended = () => this.#sources.delete(source);
    this.#sources.add(source);
  }

  #silence() {
    if (!this.playing) return;
    this.#unwake();
    const now = audio().currentTime;
    this.#out.gain.setValueAtTime(1, now);
    this.#out.gain.linearRampToValueAtTime(0, now + FADE);
    this.#sources.forEach((source) => source.stop(now + FADE));
    this.#sources.clear();
    this.#origin = null;
  }

  #tick = () => {
    if (!this.playing) return;
    if (!this.loop && this.currentTime >= this.#length()) this.stop();
    else { this.#show(); requestAnimationFrame(this.#tick); }
  };

  #show() {
    if (!this.firstChild) return;
    const { state } = this.#font;
    const play = this.querySelector(".play"), seek = this.querySelector(".seek");
    play.disabled = state !== "failed" && !this.canPlay;
    // Written only when it changes: this runs every frame, and Safari drops the click if
    // the text under a finger is replaced between press and release.
    const glyph = this.playing ? "■" : "▶";
    if (play.textContent !== glyph) play.textContent = glyph;
    play.setAttribute("aria-label", this.playing ? "stop" : "play");
    seek.max = this.#length();
    seek.value = this.currentTime;
    const made = this.#rendered / RATE;
    const track = seek.parentElement; // a line under the bar says how far it's made
    track.classList.toggle("making", this.canPlay && !this.#complete);
    track.style.setProperty("--made", `${(100 * made) / (this.#length() || 1)}%`);
    this.querySelector(".time").textContent = `${clock(this.currentTime)} / ${clock(this.seconds)}`;
    const say = this.querySelector(".say");
    say.textContent =
      state === "failed" ? "The sounds didn't load. Press play to try again."
      : state === "loading" ? loadingText(this.#font)
      // Whatever went wrong, the synth may be left unable to play: a new page has a new one.
      : this.#problem ? "This take didn't play. Reload the page, then play it again."
      : this.#startNext && this.canPlay && this.#ahead()
        ? `Made up to ${clock(made)} so far: it plays from ${clock(this.#resting)} when it gets there.`
      : this.#forWav ? `Making the rest of the take for the WAV: ${clock(made)} of ${clock(this.seconds)}.`
      : "";
    say.title = this.#problem; // what went wrong, for a bug report
  }
}

customElements.define("song-player", SongPlayer);
