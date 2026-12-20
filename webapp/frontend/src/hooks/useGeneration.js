// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
import { useEffect, useRef, useState } from "react";
import { count } from "@shared/visits.js";
import { postJson } from "../backend.js";
import { downloadAs, friendlyError, midiObjectUrl } from "../util.js";

/** Rendering takes and loading them into the player.
 *
 *  `render(url, payload)` posts a generate-style request, loads the MIDI into
 *  the (always mounted) player and visualizer, and resolves to the response,
 *  to null when it failed, or to undefined when a newer request overtook it.
 *  Failures are reported through `pushToast`. `status` is idle | generating | ready |
 *  error, and `elapsed` counts the seconds of the request in flight. */
export function useGeneration(pushToast) {
  const [status, setStatus] = useState("idle");
  const [elapsed, setElapsed] = useState(0);
  const [tracks, setTracks] = useState([]);
  const [envelope, setEnvelope] = useState([]);
  const [downloadUrl, setDownloadUrl] = useState("");
  const playerRef = useRef(null);
  const vizRef = useRef(null);
  const startedRef = useRef(0);
  const requestRef = useRef(0);
  const warnedRef = useRef("");

  const stop = () => {
    try { playerRef.current && playerRef.current.stop(); } catch (_) { /* not ready yet */ }
  };

  const load = (data) => {
    const url = midiObjectUrl(data.midi);
    if (playerRef.current) { stop(); playerRef.current.src = url; }
    if (vizRef.current) vizRef.current.src = url;
    setDownloadUrl((old) => { if (old) URL.revokeObjectURL(old); return url; });
    setTracks(data.tracks || []);
    setEnvelope(data.envelope || []);
  };

  // What the engine had to change to play the take (an out-of-range value).
  // The patch renders on every edit, so say it once, not on every take.
  const warn = (warnings) => {
    const text = warnings.join("\n");
    if (text && text !== warnedRef.current) {
      pushToast({ type: "warning", message: warnings.join(" "), ttl: 8000 });
    }
    warnedRef.current = text;
  };

  // Structured errors get a friendly headline and a 💡 suggestion, with the
  // stable error code tucked into the collapsible Details.
  const report = (err) => {
    setStatus("error");
    const s = err.structured;
    if (s) {
      const { message } = friendlyError(s.message);
      pushToast({
        type: "error",
        message: `Couldn't generate — ${message}`,
        hint: s.suggestion || "",
        details: s.code ? `${s.code}\n${s.message}` : s.message,
      });
    } else {
      const { message, details } = friendlyError(err.message || err);
      pushToast({ type: "error", message: `Couldn't generate — ${message}`, details });
    }
  };

  async function render(url, payload) {
    const id = ++requestRef.current;
    startedRef.current = Date.now();
    setElapsed(0);
    setStatus("generating");
    try {
      const data = await postJson(url, payload);
      if (id !== requestRef.current) return undefined;
      load(data);
      warn(data.warnings || []);
      setStatus("ready");
      return data;
    } catch (err) {
      if (id !== requestRef.current) return undefined;
      report(err);
      return null;
    }
  }

  // Tick the elapsed-time readout while a request is in flight; stop ticking
  // (but keep the final value) the moment status leaves "generating".
  useEffect(() => {
    if (status !== "generating") return;
    setElapsed((Date.now() - startedRef.current) / 1000);
    const id = setInterval(() => setElapsed((Date.now() - startedRef.current) / 1000), 100);
    return () => clearInterval(id);
  }, [status]);

  const togglePlay = () => {
    const p = playerRef.current;
    if (!p) return;
    try { if (p.playing) p.stop(); else p.start(); } catch (_) { /* not ready */ }
  };

  const downloadMidi = () => {
    if (!downloadUrl) return;
    downloadAs(downloadUrl, "capricorn.mid");
    count("downloaded");
  };

  return { status, elapsed, tracks, envelope, downloadUrl, playerRef, vizRef,
           render, stop, togglePlay, downloadMidi };
}
