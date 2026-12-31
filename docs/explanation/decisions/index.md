---
description: The record of Capricorn's main design decisions, one short dated page each, with its context, the choice made and what follows from it.
---

# Architecture Decision Records (ADRs)

*One short, dated record per significant design decision. Format:
**Context → Decision → Rationale → Consequences → Status.** ADRs are immutable once
accepted — to change a decision, write a new ADR that supersedes the old one.*

## Index

| # | Decision | Status |
|---|---|---|
| [0001](0001-colon-chord-tokens.md) | Colon-delimited chord tokens (`root:inv:recipe/bass`) | Accepted |
| [0002](0002-named-chord-recipes.md) | Named chord recipes (vs. fixed quality families) | Accepted |
| [0003](0003-probability-in-the-token.md) | Probability inside the percussion token (`[prob]`) | Accepted |
| [0004](0004-shared-operator-algebra.md) | One shared operator algebra (`*N`, `[...]*N`, `[...]=d`) across sub-languages | Accepted |
| [0005](0005-scale-degree-melody.md) | Scale degrees (not absolute pitches) for melody | Accepted |
| [0006](0006-interrupters.md) | Interrupters as probabilistic pattern substitution | Accepted |
| [0007](0007-no-progression-generation.md) | No progression generation — voice leading is the engine's intelligence | Accepted |
| [0008](0008-sets-as-substrate-names-as-surface.md) | Pitch-class sets as substrate, named recipes as surface | Accepted |

## How to read them

Each record gives the context, the decision, the alternatives that were set aside, what
the decision costs, and the prior art: Harte notation for 0001, the live-coding lineage
for 0003 and 0006, and so on. None of the individual ideas is new; the combination is
the point, as [The token system](../token-system-report.md) explains.
