---
description: What Capricorn's notation for chords, drums and melody is as a whole, and where it came from.
---

# The token system — what it is, and where it came from

*Explanation. This doc covers two things you won't find elsewhere: the **synthesis
claim** (what the notation is, as a whole) and where it came from. For other angles,
go to the right place:*

- *Syntax* → [reference/token-grammar.md](../reference/token-grammar.md)
- *Why each choice was made* → [design decisions (ADRs)](decisions/index.md)
- *How it sits in the field + reading* → [music-theory-companion.md](music-theory-companion.md)

---

## The claim, in one sentence

The project defines a small family of **text notations for music** — chords,
percussion, and melody — that share one **operator algebra** (`*N` repetition and
`[...]*N` grouping), and whose primitives encode not just *notes* but *generative
intent* (voicing recipes, hit probability, flams, transforms). The same written
artifact is both a **score** (readable, editable, diffable) and a set of
**instructions to a generator** that produces a family of renderings.

That dual character — score *and* generative instruction, in one hand-writable
language — is the system-level idea. Every individual primitive is conventional
(the [ADRs](decisions/index.md) give the prior art for each); the **synthesis** is the
contribution.

## What it is, at a glance

Three sub-languages over one shared spine:

- **Chords** — `root[:inversion][:recipe][/bass]`, recipe-driven voicing.
  ([ADR-0001](decisions/0001-colon-chord-tokens.md), [ADR-0002](decisions/0002-named-chord-recipes.md))
- **Percussion** — `<duration><letters>[modifiers]`, with `prob`/`flam`/`vel` riding
  on the individual hit. ([ADR-0003](decisions/0003-probability-in-the-token.md))
- **Melody** — scale degrees, read in the section's key or from each chord's root.
  ([ADR-0005](decisions/0005-scale-degree-melody.md))
- **Shared spine** — the `*N` / `[...]*N` operator algebra, applied identically
  across all three. This is what makes it *one language* rather than three parsers.
  ([ADR-0004](decisions/0004-shared-operator-algebra.md))

For the full syntax see the [grammar reference](../reference/token-grammar.md); for
how it's realized into sound see [data-flow.md](data-flow.md).

## Where it came from

The notation grew out of a set of scripts for remaking songs as long generative pieces,
written in September and October 2025. Drums came first: percussion could be written as
letters while chords were still bare roots. The colon chord token followed within a week,
and by October the recipe library, the per-hit `prob`, `flam` and `vel`, and both
repetition operators were in place. The library has had the same 81 recipes since.

In June 2026 the project moved to this repository, and three things arrived with it: slash
and pedal basses, the melody language, and the tests and grammar reference that pin the
notation down.

## See also
[Architecture](architecture.md) · [Music-theory companion](music-theory-companion.md) ·
[Design decisions](decisions/index.md)
