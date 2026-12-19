# Public API

What you can build against without it moving under you — and what is
internal plumbing that may change without notice. "Stable" here means: we
keep the signature and semantics working, and breaking changes get called
out loudly in the changelog/commit history. Anything not listed is internal.

Rule of thumb: **underscore-prefixed names are always internal**, in every
module, even when importable.

Every module below lives in the `musicgen` package: `generator_api` means
`musicgen.web.generator_api`, `voicing` means `musicgen.voicing`, and so on.

## The programmatic seam — the web layer, `musicgen.web` (stable)

The contract the web UI (and any other embedder) builds on. In-memory: no
files under `output/` are touched. Import each name from its module.

| Module | Name | Contract |
|---|---|---|
| `generator_api` | `generate(spec) -> GenerationResult` | spec dict (CLI flag names as keys) → MIDI bytes + track info + warnings + envelope. Raises `GenerationError`. |
| `generator_api` | `validate(spec) -> ValidationResult` | Can this spec generate? Failure message/suggestion, never raises. |
| `generator_api` | `generate_song(doc) -> GenerationResult` | Render an in-memory song document (defaults + sections). Raises `GenerationError`. |
| `param_schema` | `parameter_schema() -> list[dict]` | Every setting on the web rack, from the `settings` table. |
| `param_schema` | `namespace_from_spec(spec)` | A JSON spec → the `argparse.Namespace` the engine takes. |
| `token_inspect` | `parse_keys(keys) -> dict` | Chord chart → structured chips/segments for editors. Never raises. |
| `token_inspect` | `parse_perc(pattern, kind) -> dict` | Percussion / interrupter motif → per-token structured info. Never raises. |
| `generation_errors` | `GenerationError` | Structured failure: `.error_type`, `.suggestion`, `.code`, `.as_dict()`. |
| `generation_errors` | `classify_exception(exc)` / `classify_error(msg)` | Error → `(error_type, suggestion, code)`. See [docs/reference/error-codes.md](docs/reference/error-codes.md). |
| `results` | `GenerationResult`, `ValidationResult`, `TrackInfo` | Result value objects (`.as_dict()` shapes are the web API's JSON). |
| `results` | `envelope_from_bytes(data, duration, buckets)` | MIDI bytes → note-density envelope for waveform visuals. |
| `storage` | `list_songs()` / `load_song(name)` / `load_song_raw(name)` / `save_user_song(name, doc)` | Song catalog (`songs/*.yml`, user songs shadowing built-ins). Raises `StorageError`. |
| `storage` | `song_document(spec)` / `song_spec(doc)` / `song_text(doc)` | The document of the song a spec plays; what a document gives the rack's controls; a document as YAML. |
| `storage` | `list_presets()` / `load_preset()` / `save_preset()` / `delete_preset()` | User preset store. Raises `StorageError`. |
| `storage` | `save_song_as_titled(doc, replace)` / `save_preset_as_titled(title, spec, description, replace)` | Save under a free name made from the title. Raises `TitleTakenError` (with `.name`) if something else has the title. |
| `storage` | `list_demos()` | The bundled theory demos, each with its CLI args and web spec. |
| `storage` | `slugify(name)` | Filesystem-safe identifier (the path-traversal guard). |
| `synth` | `render_wav(midi_bytes, sample_rate)` | In-process MIDI→WAV preview synthesis (no FluidSynth/SoundFont); deterministic. |

## Typed errors — `errors` (stable)

The exception hierarchy parsers raise; all subclass `ValueError`.
`TokenSyntaxError` plus `InvalidKeyError`, `InvalidRecipeError`,
`InvalidBassError`, `InvalidDrumLetterError`, `InvalidDurationError`,
`InvalidPresetError`, `InvalidRepetitionError`, `EmptyTokenError` — each
carries a stable `error_type` and `code` class attribute.

## The DSL parsers (stable)

The token grammars are the project's core asset
([docs/reference/token-grammar.md](docs/reference/token-grammar.md)), and these are their reference
implementations:

- `chord_tokens.key_roots(keys_csv)`, `chord_tokens.parse_colon_key_token(token)`,
  `chord_tokens.parse_repetition_token(token)`, `chord_tokens.parse_chain_repetition(token)`
- `percussion.tokens.parse_single_token(tok, drum_map=None)`,
  `percussion.tokens.parse_pattern(...)`, `percussion.tokens.parse_many_patterns(...)`
- `notes.parse_key_name(kname)`, `instruments.resolve_instrument(arg)`

## Engine builders (stable-ish)

Useful for driving the engine directly (the CLI and `generator_api` share
them). Signatures are kept compatible, but they assume engine conventions
(beats, SATB tuples, the active drum map) that are still evolving toward
explicit context passing — expect keyword-only *additions*:

- `composition.build_progression`, `place_chords`, `voice_chords`, `voice_dense`,
  `build_chord_timeline`, `build_harmony_events`
- `voicing.realize_SATB`, `realize_dense`, `build_bass_line`,
  `build_arpeggio_events`, `build_counterpoint_lines`
- `midiout.MidiOut` (constructor + `chord_block`, `dense_block`,
  `drums_block`, `play_voice_note`, `save`, `write_stems`)
- `percussion.timeline.plan_percussion(perc)` and the `build_drum_timeline_*` family
- `groove.groove_spec(args)`
- `settings.SETTINGS`, `clamp_settings(args)`
- `params.build_parser()`, `apply_vamp(args, is_set)`,
  `apply_arg_normalization(args)`, `resolve_keys_preset(args)`,
  `song_overrides_from_args(args, include)`, `args_from_song_defaults(defaults)`
- `arrangement.resolve_defaults(raw)`, `arrangement.load_spec(path, ...)`,
  `arrangement.build_midi(spec)`, `arrangement.render(spec, out)`
- `errors.SpecError`

Import each name from the module that defines it. `music_generator` is the
CLI only and re-exports nothing.

## Internal — do not build on

- Underscore-prefixed functions anywhere (`_describe_token`,
  `_counterpoint_sequence`, `_run`, …).
- `music_generator.main` / `_run` and the CLI output layout
  (`output/{midi,audio,metadata}/…`) — a rendering convention, not an API.
- `webapp/backend/app.py` HTTP routes — versioned by the frontend they
  serve, not by this contract (the JSON *shapes* come from the
  `results` value objects above, which are stable).
- `render.py` and `tools/` internals — command-line tools; drive them via
  their command lines.
- Module-global state (the active-drum-map cache, the recipe cache): use
  `set_active_drum_map` / `get_drum_map` rather than the cache variables —
  or better, inject context explicitly: the builders accept `drum_map=` and
  `rng=` parameters for hermetic, concurrency-safe generation (see
  `docs/design-notes/refactor-plan.md` Tier 5).
