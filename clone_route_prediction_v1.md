# Clone route — registered prediction (BEFORE the patch)

**Registered 2026-08-04, before any code change.** Baseline detector at
`5703204`. Population: `gate_population_v1.json` (sha256 `e05fed2f…`, 1,050
pairs). Unreachable annotations: `unreachable_prereq_v1.json` (185),
`unreachable_body_v1.json` (26).

Step 3c, first item. The ETB family, scoped the way §A.15 scoped combat.

## Why this slice of ETB, and what the rest of it looks like

ETB is the largest starving-consumer family — **98 of the 464 reachable
misses**. But unlike combat, it has **no short head**: 77 distinct cards carry
those 98 misses, the most frequent appearing 4 times. A long tail means no
single vocabulary addition clears a meaningful block, and scoping it card by
card would be uneconomic.

It does contain one crisp **class**, which is different from a head:

| cluster (silent side's text) | misses |
|---|---|
| **enters as a copy of** — the clone family | **27** |
| creates a token (emitter did not pick the phrase up) | 8 |
| exile-then-return (blink) | 1 |
| unmatched long tail | 62 |

This document covers the 27. The 8 token-phrase misses look like emitter gaps
rather than vocabulary gaps and are logged for separate diagnosis; the 62 are
recorded as unscoped, and their size is the reason step 3c cannot be assumed to
deliver the whole family.

## The gap

`Bladewing the Risen + Clone` is a listed 2-card combo. Bladewing's trigger is
`When Bladewing the Risen enters, return target Dragon…` — **self-scoped**, so
`self_only` holds ETB and only a re-entry route can satisfy it. Clone enters
**as a copy of Bladewing**, which fires that trigger. The detector sees nothing:
Clone profiles `produces = {}` and `supplies = ()`, because `_supplies_of` looks
for a *token* that is a copy (`_COPY_TOKEN`), and a clone is not a token — it is
the card itself entering as a copy.

**This is step 1's COPY fix one level up.** That fix moved a *token* copy from
blocked to bounded so `_reenters` could see it. The same route exists at card
level and was never wired.

## The change

```python
_ENTERS_AS_COPY = re.compile(
    r'enter(?:s|\s+the\s+battlefield)?\s+as\s+a\s+copy\s+of', re.I)
```

**55 cards of 29,601 match** — narrower than §A.15's combat predicate (64).
Two things follow, and the simulation says **both are required**:

1. `produces |= {'PUT_ONTO_BATTLEFIELD'}` — a copy of a permanent really does
   arrive on the battlefield, and the lattice already equates that term with
   `ETB` (deliberately identical `ZoneChange(ANY, BATTLEFIELD, ANY)`).
2. a `Supply(COPY, …, bounded=True)` route — so `_reenters` opens the
   self-scoped ETB gate, exactly as it does for a token copy. `bounded=True` is
   the honest value: a clone enters once.

## The prediction

Computed **before the patch** by replaying `detect()`'s own matching.
Registered set frozen as `clone_route_prediction_v1.json`, sha256
`f919c10f84b999c77c8c9902a0094376cfa586116e3c91d3e3eb7f2fa80d0d4a`. **Scoring
loads that file**; the lists here are a human-readable copy (A.5 #7).

| variant | new pairs |
|---|---|
| production only (`PUT_ONTO_BATTLEFIELD`, no route) | **0** |
| COPY supply route only (no production) | **0** |
| **both** | **27** |

**The decomposition is the interesting part and differs from §A.15's.** There
the two halves nested (A ⊂ B) and one could be shipped alone. Here **neither
half does anything by itself** — production without a route is refused by the
self-scope gate, and a route with nothing produced has no event to carry. They
are jointly necessary, so they ship as one unit and cannot be scored separately.

> **PREDICTION.** Implementing both recovers **27 pairs, and specifically those
> 27.** r **37.2% → 39.8%** (391 → 418 of 1,050).

Dominated by `Bladewing the Risen` (10 clone partners) and `Felidar Guardian`
(several), which is expected: a self-scoped ETB with a strong effect is exactly
what a clone is worth copying.

**Pass** = recovered set equals predicted set. **Partial** = right count, wrong
membership. **Fail** = neither.

## Constraints registered with it

- **FP must not rise.** Pre-patch (`eval_chain_detector.py --sample 3000`, post-3a):
  LINKED TP 69.3% / FP 11.9% / **ratio 0.17**; CYCLE TP 25.1% / FP **8 of
  3,000** / ratio 0.01. Registered limits: **CYCLE FP ≤ 8/3,000** and **LINKED
  FP/TP ≤ 0.20**, same as §A.15.
- **The self-scope gate is the thing at risk.** Opening a re-entry route is what
  the CYCLE FP metric was most sensitive to historically — the self-ETB fix was
  "the largest error in the slice, found twice by two independent
  measurements." A clone genuinely re-enters as a copy, so the route is sound,
  but **if CYCLE FP moves at all, this ships nothing** — there is no fallback
  variant here, because neither half stands alone.
- **Not predicted to recover:** the 8 token-phrase misses, the 1 blink, and the
  62 unmatched. If any move, the change is broader than described.

## What this does to step 3c's arithmetic

r would reach 39.8%, leaving **107 more needed**. The remaining ETB tail is 71
(98 − 27), CAST is 60, COMBAT residue 79, DAMAGE_TAKEN 25, DIES 19. §A.16's
projection stands: the named families are not currently on track to reach 50%,
and this item improves the numerator without changing that conclusion.

**This document is not a gate.** It does not amend `gates_registration_v1.md`.
