# DAMAGE_TAKEN entailment — registered prediction (BEFORE the patch)

**Registered 2026-08-04, before any code change.** Baseline detector at
`78a74cf`. Population `gate_population_v1.json` (sha256 `e05fed2f…`, 1,050).
Set frozen as `damage_taken_prediction_v1.json`, sha256
`744f04c302761720…` — **scoring loads that file** (A.5 #7).

## Why this and not CAST

CAST is the larger family (60 reachable misses vs 25) and is **deliberately not
taken.** Two independent reasons, both of which would have cost precision:

1. Its biggest cluster is *"copy target instant or sorcery spell"* (19 of 60).
   **A copy is not cast** — CR 707.10 — so `Whenever you cast a spell` does not
   trigger off it. Emitting `CAST` there manufactures false edges on a rules
   error.
2. The remainder is Aetherflux-Reservoir-shaped: the combo is "cast lots of
   spells", where the producer would be *every spell in the corpus*. That is
   §8's universal currency, and `_ACTION_PRODUCIBLE` already excluded `CAST` at
   ~70% FP on measurement. **That exclusion stands.**

## The gap

`DAMAGE_TAKEN` is consumed by 25 reachable misses and has **no producer**, while
`DAMAGE_DEALT` is the third most orphaned produced event in the arm (78
occurrences where nothing consumes it). The two are **the same event seen from
its two ends** — the shape the lattice already models deliberately for
`PUT_ONTO_BATTLEFIELD` / `ETB`, which are an identical `ZoneChange` term for
exactly this reason.

Damage is not a zone change, so it cannot be unified in the tuple. The
composition-first route is therefore an entailment, and the precedent is
directly adjacent: `DAMAGE_DEALT ⇒ LIFE_LOST` (CR 120.3a) is already in the
list, defeasible.

## The change

```python
('DAMAGE_DEALT', 'DAMAGE_TAKEN',
 'CR 120.1 - damage is dealt TO an object; whether that object is the '
 'consumer is game state, not card text', True)   # DEFEASIBLE
```

**Defeasible for a targeting reason, not a rules one.** That a source dealing
damage means *something* is dealt damage is definitional. That it is dealt to
*this partner* is a choice made in play — `Fire Covenant` can aim anywhere. So
the edge is real and conditional, which is what `defeasible` means here and is
reported as CONDITIONAL rather than established.

## The prediction

> **PREDICTION.** Adding this entailment recovers **19 pairs, and specifically
> those 19.** r **39.8% → 41.6%** (418 → 437 of 1,050).

The set is the damage-punisher archetype, which is a good sign that the relation
is real rather than incidental: `Boros Reckoner`, `Stuffy Doll`, `Brash
Taunter`, `Wrathful Red Dragon`, `Screaming Nemesis`, `Polyraptor` paired with
`Fire Covenant`, `Blasphemous Act`, `Star of Extinction`, `Goblin Bombardment`,
`Dawnsire`.

**Pass** = recovered set equals predicted set. **Partial** = right count, wrong
membership. **Fail** = neither.

**One of the 19 (`Dawnsire + Pain for All`) sits in the unreachable-flagged
set, and that is expected rather than a defect.** Per §A.15 finding 3 the test
is *"is there a true edge between these two cards"*, not *"does the pair close a
loop"*: Dawnsire genuinely deals damage and Pain for All genuinely triggers on
damage to the enchanted creature, so the edge is sound even though the combo
needs a body to enchant. Flagged pairs are excluded from the *planning*
denominator, never from the r numerator.

## Constraints registered with it

- **FP must not rise.** Pre-patch (post-3c(i)): LINKED TP 72.1% / FP 12.0% /
  **ratio 0.17**; CYCLE TP 25.1% / FP **8 of 3,000**. Limits: **CYCLE FP ≤
  8/3,000**, **LINKED FP/TP ≤ 0.20**.
- **Watch LINKED FP specifically.** `deals damage` is a common phrase and this
  entailment is unconditional on the producer side, so it is more likely than
  the previous two items to widen the arm broadly. If LINKED FP/TP breaches
  0.20, the entailment comes out — there is no narrower variant of it.
- **Not predicted to recover:** the other 6 DAMAGE_TAKEN-starving misses and the
  DIES family. If they move, re-diagnose before quoting.

**This document is not a gate.** It does not amend `gates_registration_v1.md`.
