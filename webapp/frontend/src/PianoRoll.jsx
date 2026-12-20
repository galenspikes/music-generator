// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
import React, { useEffect, useRef } from "react";

const WINDOW = 16; // seconds in view
const COLORS = ["--accent", "--accent-ok", "--accent-alt", "--accent-warn"]; // soprano, alto, tenor, bass

/** The notes around where the player is, a page at a time. */
export default function PianoRoll({ playerRef }) {
  const canvasRef = useRef(null);

  useEffect(() => {
    const player = playerRef.current, canvas = canvasRef.current;
    const css = getComputedStyle(document.documentElement);
    const colors = COLORS.map((name) => css.getPropertyValue(name));
    const [lead, drums] = ["--ink", "--engrave-dim"].map((name) => css.getPropertyValue(name));
    let frame = 0;

    const draw = () => {
      const { clientWidth: width, clientHeight: height } = canvas;
      const scale = window.devicePixelRatio || 1;
      canvas.width = width * scale;
      canvas.height = height * scale;
      const g = canvas.getContext("2d");
      g.scale(scale, scale);
      const now = player.currentTime;
      const from = Math.floor(now / WINDOW) * WINDOW;
      const x = (t) => (t - from) / WINDOW * width;
      const pitches = player.notes.map((n) => n.pitch);
      const low = pitches.reduce((a, b) => Math.min(a, b), 127) - 1;
      const high = pitches.reduce((a, b) => Math.max(a, b), 0) + 1;
      const row = height / (high - low + 1);
      for (const { pitch, channel, drum, start, end } of player.notes) {
        if (end < from || start > from + WINDOW) continue;
        g.fillStyle = drum ? drums : colors[channel] || lead;
        g.globalAlpha = player.playing && start <= now && now < end ? 1 : 0.55;
        g.fillRect(x(start), (high - pitch) * row, Math.max(2, x(end) - x(start) - 1), Math.max(2, row - 0.5));
      }
      g.globalAlpha = 1;
      g.fillStyle = lead;
      g.fillRect(x(now), 0, 1, height);
      if (player.playing) frame = requestAnimationFrame(draw);
    };
    const redraw = () => { cancelAnimationFrame(frame); frame = requestAnimationFrame(draw); };

    const size = new ResizeObserver(redraw);
    size.observe(canvas);
    const events = ["load", "start", "stop", "input"];
    events.forEach((name) => player.addEventListener(name, redraw));
    return () => {
      size.disconnect();
      cancelAnimationFrame(frame);
      events.forEach((name) => player.removeEventListener(name, redraw));
    };
  }, [playerRef]);

  return <canvas ref={canvasRef} className="piano-roll" role="img" aria-label="piano roll" />;
}
