#!/usr/bin/env python3
# Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
"""A local page for comparing takes by ear. Nothing is published.

    venv/bin/python .claude/skills/hear-change/listen.py takes.json --before main

renders every take with the engine as it is at ``--before`` and as it is now,
side by side, and says which notes changed. Without ``--before`` each take is
rendered once, to choose between sketches. takes.json:

    {"title": "Ghost notes on empty 16ths",
     "takes": [{"name": "A song", "listen_for": "the hi-hat between the snares",
                "spec": {"song": "tests/songs/tune.yml"}}]}

A ``spec`` is what the web app posts to /api/generate: CLI flag names with
underscores, or a ``song`` file. The page goes to output/listen/.
"""

from __future__ import annotations

import argparse
import base64
import html
import json
import re
import subprocess
import sys
import tempfile
import webbrowser
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from io import BytesIO
from pathlib import Path

import mido

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))
from musicgen import synth  # noqa: E402
from musicgen.notes import DRUM_CH, LEAD_CH, VOICE_ORDER  # noqa: E402
from musicgen.settings import SETTINGS  # noqa: E402
from musicgen.suggest import not_one_of  # noqa: E402
from render import find_tool, resolve_sf2  # noqa: E402

SEED = 42  # both sides get the same one, or every note would differ

# Runs inside the checkout being rendered, so it uses that version's engine.
RENDER = """
import base64, json, sys
from musicgen.web import generator_api
out = []
for spec in json.load(sys.stdin):
    try:
        r = generator_api.generate(spec)
        out.append({"midi": base64.b64encode(r.midi).decode(), "warnings": r.warnings})
    except generator_api.GenerationError as exc:
        out.append({"error": str(exc)})
print(json.dumps(out))
"""


@contextmanager
def checkout(ref: str):
    """The repository as it is at ``ref``, in a temporary folder."""
    with tempfile.TemporaryDirectory() as tmp:
        tree = Path(tmp) / "before"
        subprocess.run(["git", "worktree", "add", "--quiet", "--detach", str(tree), ref],
                       cwd=REPO, check=True)
        try:
            yield tree
        finally:
            subprocess.run(["git", "worktree", "remove", "--force", str(tree)],
                           cwd=REPO, check=True)


def check_names(takes: list[dict]) -> None:
    """The engine's API ignores a setting it doesn't know, and a misspelled one
    would then compare as "identical"."""
    known = {setting.name for setting in SETTINGS}
    for take in takes:
        for name in take["spec"].keys() - known:
            sys.exit(f"{take['name']}: setting {not_one_of(name, sorted(known))}")


def render(tree: Path, specs: list[dict]) -> list[dict]:
    done = subprocess.run([sys.executable, "-c", RENDER], cwd=tree, input=json.dumps(specs),
                          capture_output=True, text=True)
    if done.returncode:
        sys.exit(f"The engine in {tree} failed:\n{done.stderr}")
    return [{**r, "midi": base64.b64decode(r["midi"])} if "midi" in r else r
            for r in json.loads(done.stdout)]


def events(midi: bytes) -> tuple[dict[str, Counter], Counter]:
    """(part -> its notes as (beat, pitch, length, velocity), everything else)."""
    mid = mido.MidiFile(file=BytesIO(midi))
    channels = {msg.channel for track in mid.tracks for msg in track if msg.type == "note_on"}
    # With split stems each voice has a channel; otherwise they share the first.
    parts = dict(enumerate(VOICE_ORDER)) if channels & {1, 2, 3} else {0: "chords"}
    parts |= {DRUM_CH: "drums", LEAD_CH: "lead"}
    notes: dict[str, Counter] = defaultdict(Counter)
    other: Counter = Counter()
    for track in mid.tracks:
        now, sounding = 0, defaultdict(list)
        for msg in track:
            now += msg.time
            beat = round(now / mid.ticks_per_beat, 3)
            if msg.type == "note_on" and msg.velocity:
                sounding[msg.channel, msg.note].append((beat, msg.velocity))
            elif msg.type in ("note_on", "note_off"):
                if sounding[msg.channel, msg.note]:
                    start, velocity = sounding[msg.channel, msg.note].pop(0)
                    part = parts.get(msg.channel, f"channel {msg.channel + 1}")
                    notes[part][start, msg.note, round(beat - start, 3), velocity] += 1
            elif msg.type in ("set_tempo", "program_change", "control_change"):
                other[beat, str(msg.copy(time=0))] += 1
    return notes, other


def describe_change(before: bytes, after: bytes) -> list[str]:
    if before == after:
        return ["Identical: not one note or setting differs."]
    (old, old_other), (new, new_other) = events(before), events(after)
    lines = []
    for part in sorted(old.keys() | new.keys()):
        gone, came = old[part] - new[part], new[part] - old[part]
        if not gone and not came:
            continue
        def onsets(c: Counter) -> Counter:
            return Counter((beat, pitch) for beat, pitch, _, _ in c.elements())
        kept = (onsets(gone) & onsets(came)).total()  # same note, other length or loudness
        counts = [f"{n} {what}" for n, what in (
            (gone.total() - kept, "gone"), (came.total() - kept, "new"),
            (kept, "with another length or loudness")) if n]
        first = min(beat for beat, *_ in [*gone, *came])
        lines.append(f"{part}: {', '.join(counts)}, of {old[part].total()} notes;"
                     f" first at beat {first:g}")
    if old_other != new_other:
        lines.append("Tempo, instrument or mix settings differ.")
    return lines or ["The notes are the same; the files differ in other ways."]


def to_wav(midi: bytes, path: Path, sf2: str | None) -> None:
    fluidsynth = find_tool("fluidsynth")
    path.with_suffix(".mid").write_bytes(midi)
    if fluidsynth and sf2:
        subprocess.run([fluidsynth, "-q", "-ni", "-g", "0.5", "-F", str(path), sf2,
                        str(path.with_suffix(".mid"))], check=True, stdout=subprocess.DEVNULL)
    else:
        path.write_bytes(synth.render_wav(midi))


PAGE = """<!doctype html><meta charset="utf-8"><title>{title}</title>
<meta name="viewport" content="width=device-width"><style>
:root {{ color-scheme: dark light }}
body {{ font: 16px/1.5 system-ui; max-width: 60rem; margin: 2rem auto; padding: 0 1rem }}
section {{ border-top: 1px solid #8886; padding: 1rem 0 }}
.sides {{ display: flex; flex-wrap: wrap; gap: 1rem }} .sides > div {{ flex: 1 1 20rem }}
audio {{ width: 100% }} small, li {{ opacity: .8 }} .error {{ color: #e55 }}
</style><h1>{title}</h1><p>{intro}</p>{takes}<script>
// Starting one player stops the rest; the other side of a pair picks up where it was.
document.querySelectorAll("audio").forEach((a) => a.addEventListener("play", () => {{
  document.querySelectorAll("audio").forEach((b) => {{
    if (b === a || b.paused) return;
    if (a.closest("section") === b.closest("section")) a.currentTime = b.currentTime;
    b.pause();
  }});
}}));
</script>"""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("takes", type=Path)
    ap.add_argument("--before", metavar="REF", help="also render with the engine at this commit")
    ap.add_argument("--sf2", default="arachno", help="SoundFont, as for render.py")
    ap.add_argument("--no-open", action="store_true", help="don't open the page")
    args = ap.parse_args()

    doc = json.loads(args.takes.read_text(encoding="utf-8"))
    check_names(doc["takes"])
    specs = [{"seed": SEED, **take["spec"]} for take in doc["takes"]]
    sides = {"after" if args.before else "take": render(REPO, specs)}
    if args.before:
        with checkout(args.before) as tree:
            sides = {"before": render(tree, specs), **sides}

    sf2 = resolve_sf2(args.sf2)
    sf2 = sf2 if sf2 and Path(sf2).is_file() else None
    slug = re.sub(r"[^a-z0-9]+", "-", doc["title"].lower()).strip("-") or "takes"
    out = REPO / "output" / "listen" / slug
    out.mkdir(parents=True, exist_ok=True)
    jobs = [(r["midi"], out / f"{i + 1}-{side}.wav", sf2) for side, results in sides.items()
            for i, r in enumerate(results) if "midi" in r]
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda job: to_wav(*job), jobs))

    blocks, failed = [], False
    for i, take in enumerate(doc["takes"]):
        print(f"\n{take['name']}")
        players = []
        for side, results in sides.items():
            r = results[i]
            label = "" if side == "take" else f"<b>{side}</b><br>"
            if "error" in r:
                failed = True
                print(f"  {side}: ERROR {r['error']}")
                players.append(f'<div>{label}<span class="error">{html.escape(r["error"])}</span></div>')
                continue
            for warning in r["warnings"]:
                print(f"  {side}: warning: {warning}")
            players.append(f'<div>{label}<audio controls preload="metadata" '
                           f'src="{i + 1}-{side}.wav"></audio></div>')
        changes = []
        if args.before and all("midi" in results[i] for results in sides.values()):
            changes = describe_change(sides["before"][i]["midi"], sides["after"][i]["midi"])
            print("\n".join(f"  {line}" for line in changes))
        blocks.append(
            f"<section><h2>{html.escape(take['name'])}</h2>"
            f"<p>{html.escape(take.get('listen_for', ''))}</p>"
            f'<div class="sides">{"".join(players)}</div>'
            f"<ul>{''.join(f'<li>{html.escape(c)}</li>' for c in changes)}</ul></section>")
    sound = f"SoundFont: {Path(sf2).name}." if sf2 else (
        "Played with the engine's simple built-in synth: FluidSynth or the SoundFont isn't here.")
    page = out / "index.html"
    page.write_text(PAGE.format(title=html.escape(doc["title"]), takes="".join(blocks),
                                intro=html.escape(f"{doc.get('intro', '')} {sound}".strip())),
                    encoding="utf-8")
    print(f"\n{sound}\nPage: {page}")
    if not args.no_open:
        webbrowser.open(page.as_uri())
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
