# Design notes

*Forward-looking **plans**, kept deliberately separate from the truth docs. These
describe what is **intended or proposed**, which may differ from what exists today.
When a plan ships, fold the durable parts into Reference/Explanation and leave the
plan here as a record.*

## Contents

- **[foundations-survey.md](foundations-survey.md)** — which parts stand on settled
  foundations, which don't, and the order of the rebuilds (December 2026). **The plan
  of work; start here.**
- **[one-way-to-run-plan.md](one-way-to-run-plan.md)**: rebuild B, `./start-webapp` serving
  the browser build and the server mode gone. Done; kept as the record.
- **[chordbuilder-in-the-instrument-plan.md](chordbuilder-in-the-instrument-plan.md)**: rebuild C,
  ChordBuilder's tap cards becoming the instrument's chord editor. Done; kept as the record.
- **[instrument-june-parts-plan.md](instrument-june-parts-plan.md)**: rebuild D, where the
  instrument starts and what it knows defined once in the engine, and controls that do
  nothing greyed out. Done; kept as the record.
- **[one-look-plan.md](one-look-plan.md)**: rebuild E, every page reading one palette
  and one set of fonts, the docs included. Waiting for answers.
- **[ui-ux-roadmap.md](ui-ux-roadmap.md)** — the active UI/UX roadmap for the
  webapp instrument (presets, control-surface presentation, sound/instrument
  switching). **Start here for anything UI-facing.**
- **[roadmap-phase2.md](roadmap-phase2.md)** — feature roadmap (arrangement,
  melody/lead, mix). Fugue (Thread 5) is parked; see the instrument-first
  decision in [gap-analysis.md](gap-analysis.md).
- **[arrangement-plan.md](arrangement-plan.md)** — the arrangement-layer design.
- **[melody-primitive-plan.md](melody-primitive-plan.md)** — the scale-degree
  melody language design (includes the rationale for choosing degrees).
- **[Lead-sheet import](https://github.com/galenspikes/music-generator/blob/main/beta/leadsheet/README.md)** — shelved in
  `beta/leadsheet/`, with its first plan, until it has a new one.
- **[refactor-plan.md](refactor-plan.md)** — the code-health plan
  (monolith breakup + hardening), complete; kept as the record.
- **[code-review-2026-07.md](code-review-2026-07.md)** — the July 2026 code
  review's 27 action items, all done; kept as the record behind Tier 5 of the
  refactor plan.
- **[webapp-ui-design.md](webapp-ui-design.md)** — the instrument UI/UX direction.
- **[perc-grammar-extension-plan.md](perc-grammar-extension-plan.md)** — proposed
  percussion-grammar additions: Euclidean rhythm macro `(K,N[,R])` and
  deterministic cycle alternation `<a|b>`.
- **[webui-perc-editor-recommendations.md](webui-perc-editor-recommendations.md)** —
  external review recommendations for the webapp and the percussion editor
  (lossless grid edits, per-pad accents, motif audition, undo/redo).
- **[ecosystem-navigation-plan.md](ecosystem-navigation-plan.md)** — unifying
  navigation across the showcase, web instrument, Space, and docs (records two
  broken-link bugs and a plan to fix them at the root).
