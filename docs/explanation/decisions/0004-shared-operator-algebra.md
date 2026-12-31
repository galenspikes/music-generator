---
description: Why the notations for chords, drums and melody share one set of operators, token*N, [a,b]*N and the fitted group [a,b]=d, read by one expander.
---

# ADR-0004: One shared operator algebra across the sub-languages

- **Status:** Accepted
- **Date:** 2025-10

## Context

Long charts are tedious and error-prone to write out hit-by-hit or chord-by-chord
(a 32-bar pedal section is 32 identical tokens). The three notations — chords,
percussion, melody — each face the same repetition problem.

## Decision

Provide one set of operators, used **identically across all the sub-languages**
(chord charts, drum patterns, chord rhythms, melodies), and read by **one expander**,
`musicgen/operators.py`, which each language hands its own reader:

- `token*N`: repeat one token N times (`C::maj7*4`, `qb*8`).
- `[a,b,c]`: a group; groups nest, and inner tokens may carry their own `*N`.
- `[a,b,c]*N`: repeat a group (`[C,G]*2` → `C,G,C,G`).
- `[a,b,c]=d`: fit a group to the length `d`, keeping its proportions: a tuplet
  (`[e1 e2 e3]=q`, `[eb,eb,eb,eb,eb]=h`). Only a language with durations has it, so a
  chord chart refuses `=`.

So `G:1:sus2add6*32` is a 32-bar pedal section in one token.

## Rationale

The point is *uniformity*: one compression mechanism, orthogonal to the vocabulary,
applied the same way to harmony, rhythm, and melody. That orthogonality — a single
operator algebra layered over three different primitive sets — is what makes the
three parsers feel like **one language** rather than three. It is also the most
"language-design" decision in the project: good DSLs separate combinators from
atoms, and this does.

Alternatives considered:
- **Writing tokens out longhand** — the status quo; verbose and unreadable.
- **Per-language repeat syntaxes** — would have worked but forfeited the
  "one language" coherence that is the system's main aesthetic claim.

## Prior art

Repetition operators are common — TidalCycles uses `*` for repetition/speed
(`"bd*4"`), regex has `{N}`, music has repeat signs. The operators themselves are
**not novel**. The only interesting (and weak) angle is the cross-language
uniformity; even that is a tasteful design choice, not an invention.

## Consequences

- **Enables** compact charts and is the strongest support for the "it's one
  language, not three parsers" framing.
- **Cost:** the operators must be expanded consistently *before* every sub-language
  parses; an inconsistency would fork the grammar. For a while it did: each parser
  had its own expansion, and drum patterns and chord rhythms had none, so `qb*4` was
  an error while this record said it worked. One expander for all of them (December
  2026) made the claim true and is what keeps it true. Pinned by
  `tests/test_operators.py`, which also checks that everything written in the songs,
  demos and percussion library reads as it did before.
- A fitted group's notes are placed from exact fractions of the pattern's start, so
  they land where they belong however long the pattern runs, and are marked so swing
  leaves them alone.

## Status / follow-ups

Accepted. The fitted group (`=d`) was added in December 2026, for tuplets. This is the
cleanest "system-level" claim the project has; lead with it in any write-up about the
notation's design.
