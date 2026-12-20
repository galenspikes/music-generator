// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// The home page's play buttons: each plays its MIDI through the instrument's own
// player (webapp/shared/sound/), one at a time. The sounds (40 MB) load at the first
// press, not with the page, and the instrument finds them already here.
const loading = import("./app/sound/player.js").then((sound) => {
  sound.soundsAt("app/sound/");
  const player = document.createElement("song-player");
  player.hidden = true;
  player.addEventListener("start", () => show("playing"));
  player.addEventListener("stop", () => { if (pressed?.dataset.state === "playing") silence(); });
  player.addEventListener("error", soundsNeverCame);
  document.body.append(player);
  sound.onFont((status) => {
    font = status;
    progress.textContent = sound.loadingText(status);
    if (status.state === "failed") soundsNeverCame();
    else if (status.state === "loading" && pressed) {
      progress.style.left = pressed.style.left;
      pressed.after(progress);
    } else progress.remove();
  });
  return { sound, player };
});
loading.catch(() => {}); // it's said when someone presses play

const progress = Object.assign(document.createElement("span"), { className: "loading-text" });
progress.setAttribute("role", "status");
let pressed = null; // the button that plays, or will once the sounds are here
let font = {}; // the SoundFont, and how much of it is here

function show(state) { // "", "loading" or "playing"
  if (!pressed) return;
  pressed.dataset.state = state;
  pressed.setAttribute("aria-pressed", String(state !== ""));
  if (state !== "loading") progress.remove();
}

function silence() {
  show("");
  pressed = null;
}

function soundsNeverCame() {
  if (!pressed) return;
  silence();
  const note = document.getElementById("sound-problem");
  note.hidden = false;
  note.scrollIntoView({ block: "center" });
}

async function press(button) {
  const again = button === pressed;
  silence();
  document.getElementById("sound-problem").hidden = true;
  if (!again) {
    pressed = button;
    show("loading");
  }
  try {
    const { sound, player } = await loading;
    player.stop();
    if (pressed !== button) return;
    player.src = button.dataset.midi;
    player.startWhenReady();
    if (!font.font || font.state === "failed") sound.useFont(sound.DEFAULT_FONT);
  } catch {
    soundsNeverCame();
  }
}

for (const button of document.querySelectorAll(".play"))
  button.addEventListener("click", () => press(button));
