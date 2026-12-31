---
description: Every error Capricorn can report, by type and code, with what it means and the fix it suggests.
---

# Error codes

Every error the API surfaces carries a machine-readable classification:
an `error_type` (a coarse category the UI can switch on), a `code` (a
stable identifier for the exact failure family), and a human `suggestion`
with a concrete fix. The web API returns these in the error payload
(`GenerationError.as_dict()`); editors use them for inline feedback.

Classification is by exception type: parsers raise the typed exceptions in
`musicgen/errors.py`, and `generation_errors.classify_exception()` reads the class's
`error_type`/`code` and looks up the suggestion. Errors that arrive as bare
message strings (deep engine raises, `argparse` exits) fall back to
message-pattern matching in `generation_errors.classify_error()`. A song with a
single problem that is a typo in its tokens gets that token's type and suggestion;
with more than one, it is `invalid_song`.

## Registry

| Code | error_type | Exception (`errors.py`) | Meaning | Suggested fix shown |
|---|---|---|---|---|
| `ERR_CHORD_001` | `invalid_chord` | `InvalidKeyError` | A chord root / key name isn't a note name (`Bad key 'ZZ'`). A chord symbol such as `Dm7` says how it's written (`D::min7`). | Lists valid roots (C, Db, D, …) and the `C::maj7` form. |
| `ERR_CHORD_002` | `invalid_recipe` | `InvalidRecipeError` | Unknown chord recipe name, or a recipe with no tones. | Points at Docs → Chord Recipes for valid names. |
| `ERR_CHORD_003` | `invalid_chord` | `InvalidBassError` | Slash chord with a missing or unparseable bass note. | Shows the `C::maj7/G` form. |
| `ERR_PERC_001` | `invalid_drum` | `InvalidDrumLetterError` | A percussion letter not in the active drum map. | Lists the valid drum letters from the active map. |
| `ERR_DUR_001` | `invalid_duration` | `InvalidDurationError` | A rhythm token with a missing/unknown duration letter, or nothing after it. | Explains the `<duration><letters>` token shape. |
| `ERR_SYNTAX_001` | `invalid_syntax` | `InvalidRepetitionError` | Malformed `*N` repetition or `[...]*N` chain. | Shows the `C*4` / `[C, G]*2` forms. |
| `ERR_SYNTAX_002` | `invalid_syntax` | `EmptyTokenError` | A token came out empty (stray comma, dangling `:`). | Look for the stray separator. |
| `ERR_SYNTAX_000` | `invalid_syntax` | `TokenSyntaxError` (base) | Any other DSL parse error (bad inversion, too many `:` sections, an unknown drum modifier, a bad melody or chord-interrupter token, …). | Points at the token grammar doc. |
| `ERR_ARG_001` | `invalid_argument` | — | *Retired.* Was: `seconds` out of range. Now a warning, and the nearest limit is used. | — |
| `ERR_ARG_002` | `invalid_argument` | — | *Retired.* Was: `bpm` out of range. Now a warning, and the nearest limit is used. | — |
| `ERR_ARG_003` | `invalid_argument` | `SpecError` | The spec as a whole is invalid: malformed `--voice-instrument`, an unknown instrument or choice, something that isn't a number where one belongs, a percussion stage, fill curve or pocket that can't be read, a groove that isn't in the percussion library, a library file that can't be read, `--vamp` with a contradicting flag. | The message names the setting. |
| `ERR_SONG_001` | `invalid_song` | — | *Retired.* Was: a song document sent to the engine with no sections. Now `ERR_SONG_002`, as for a song file. | — |
| `ERR_SONG_002` | `invalid_song` | `InvalidSongError` | A song file that can't be read or isn't valid YAML, or one with an unknown setting, a value the setting can't take, a typo in its chords, melody or drums, or a missing part. One problem per line. | Points at the song format doc. |
| `ERR_SONG_003` | `invalid_song` | — (raised structured at the API boundary) | The patch plays a song that isn't on this device: it was deleted, or the preset came from another one. | Load a song from the Library, or start a groove. |
| `ERR_GEN_000` | `generation_error` | — (unclassified fallback) | Anything the registry doesn't recognise. | Points at the token grammar doc. |

## Conventions

- **Codes are stable**: a code never changes meaning; new failure families
  get new codes (`ERR_PERC_002`, …) rather than reusing old ones.
- **`error_type` is for UI routing** (which editor to highlight);
  **`code` is for programmatic handling and support** ("what exactly
  failed").
- **Adding a new error**: subclass `TokenSyntaxError` in `musicgen/errors.py` with
  fresh `error_type`/`code`, add its suggestion to
  the `ErrorClassifier` registry in `musicgen/web/generation_errors.py`, document it here, and pin it in
  `tests/test_errors.py`.
