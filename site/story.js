// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// The home page's play buttons: each plays the MIDI next to it, one at a time.
// The sounds load with the page; a button pressed before its own are in waits.
const PATIENCE_MS = 20000;
const stops = [...document.querySelectorAll(".play")].map((button) => ({
  button, player: button.nextElementSibling, loaded: false,
}));
let wanted = null; // the stop that plays, or will once it has loaded
let givingUp = 0;

const show = ({ button }, state) => {
  button.dataset.state = state; // "", "loading" or "playing"
  button.setAttribute("aria-pressed", String(state !== ""));
};

function silence() {
  clearTimeout(givingUp);
  wanted = null;
  for (const stop of stops) {
    if (stop.player.playing) stop.player.stop();
    show(stop, "");
  }
}

function play(stop) {
  silence();
  document.getElementById("sound-problem").hidden = true;
  wanted = stop;
  show(stop, "loading");
  if (stop.loaded) stop.player.start();
  else givingUp = setTimeout(soundsNeverCame, PATIENCE_MS);
}

function soundsNeverCame() {
  silence();
  const note = document.getElementById("sound-problem");
  note.hidden = false;
  note.scrollIntoView({ block: "center" });
}

for (const stop of stops) {
  stop.player.addEventListener("load", () => {
    stop.loaded = true;
    if (wanted === stop) play(stop);
  });
  stop.player.addEventListener("start", () => show(stop, "playing"));
  stop.player.addEventListener("stop", () => show(stop, ""));
  stop.button.addEventListener("click", () => (stop.button.dataset.state ? silence() : play(stop)));
}
