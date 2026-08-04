# Combat vocabulary — registered prediction (BEFORE the patch)

**Registered 2026-08-04, before any code change.** Baseline detector at
`4f4341e`. Population: `gate_population_v1.json`
(sha256 `e05fed2f4b1cf9ef9fafcbd365fd7f52b19e24da25f1a32c913909e971f5968e`,
1,050 pairs). Reachability annotation: `unreachable_prereq_v1.json`
(sha256 `356e047a175076fd11206a4778251598f1b19c5908a41cc457726e714b2f2f3f`).

Step 3's first work item. Signed off by Nick as variant B below, with variant A
named as the fallback if the false-positive constraint fails.

## Why combat, and why this unit

Addendum B ordered the coverage queue by **landing stratum** (TOKEN_CREATED 88 →
MANA 83 → LIFE_GAINED 35 → SACRIFICE 13). That is the wrong key. A landing
stratum is a *price tag* — it says what a recovery is worth, not what the work
is. One mechanism scatters across several strata and one stratum collects pairs
that fail for unrelated reasons, so ordering by stratum orders by neither cost
nor coverage. `gate3b` already said this about SACRIFICE ("a destination, not a
work item"); it generalises.

Regrouped by **which consumed event is starving** (`gate3c_step3_scoping.py`),
the 520 reachable misses sort as:

| family | reachable misses | tail-landing |
|---|---|---|
| **COMBAT** `{ATTACKS, COMBAT_DAMAGE_DEALT}` | **130** | 77 |
| ETB | 99 | 25 |
| CAST (spell-copy / storm) | 60 | 19 |
| DAMAGE_TAKEN | 26 | 7 |

COMBAT and CAST are disjoint. 85 of COMBAT's 130 are `vocab_gap` — both sides
already emit, and nothing in the lattice joins them.

## The gap

**Nothing in the corpus produces `ATTACKS`.** Measured: 0 of 29,601 cards. Yet
`ATTACKS` is consumed by 63 reachable misses and `COMBAT_DAMAGE_DEALT` by 90.

This is the same shape `event_lattice`'s docstring records for DIES/ETB/LTB — an
event with many consumers and no surface producer, because MTG does not state it
as an action a card performs. The difference is that a card *can* cause an
attack: an **additional combat phase** creates a second declare-attackers step,
and the cards that grant one almost always untap the attackers to enable it.

## The change

**Variant A — production.** A card whose oracle text grants an additional combat
phase, or untaps all creatures/attackers, produces `ATTACKS`:

```python
_EXTRA_COMBAT = re.compile(r'additional combat phase|extra combat phase'
                           r'|untap all creatures you control'
                           r'|untap all attacking creatures', re.I)
```

Read off the card rather than off a clause tag, for the reason `KEYWORD_ENGINES`
and `counter_lock` are: the emitter stays surface-faithful, and *capability* is
a property of the card, which is what a Profile models. **64 cards of 29,601
match** — the producer side is rare while the consumer side is common, which is
the shape of a real combo relation rather than a near-universal currency (§8).

**Variant B — A plus one entailment**, appended to `ENTAILMENTS`:

```python
('ATTACKS', 'COMBAT_DAMAGE_DEALT',
 'CR 506.5 / 509.1h - a declared attacker deals combat damage unless it is '
 'blocked, removed, or has no power', True)   # DEFEASIBLE
```

Precedent is exact: `DAMAGE_DEALT => LIFE_LOST` (CR 120.3a) already sits in that
list as defeasible, with the same "usually happens, game state decides" shape.
Direction is one-way and taken from the rules, not mined from co-occurrence —
the standing policy in that module's docstring.

## The prediction

Computed **before the patch** by replaying `detect()`'s own matching over
profiles with `ATTACKS` injected — the detector's logic, not a re-implementation
of it.

| variant | new pairs | r |
|---|---|---|
| A (production only) | **10** | 33.6% → 34.6% |
| B (A + entailment) | **38** | 33.6% → **37.2%** (353 → 391 of 1,050) |

A ⊂ B. The entailment carries **28 of the 38**; production alone carries 10.
24 of B's 38 land in task 4's tail. **Zero** fall in the unreachable-flagged
set.

> **PREDICTION.** Implementing variant B recovers **38 pairs, and specifically
> these 38.**

**The registered sets ship as data, not as this prose.**
`combat_vocab_prediction_v1.json`, sha256
`ebcce2741a66acbca8b8c40c15db5d428ac773aaa8ccfa5ee0f0dde8713be63c`, written
pre-patch from the simulation. **The scoring script MUST load it** — A.5 #7 was
committed by a scoring script that rebuilt a registered set from its prose
description and got 72 where the registration said 28. The lists below are a
human-readable copy of that file and are not authoritative.

**The 10 (production alone):** Aggravated Assault + Bear Umbra · Aurelia, the
Warleader + Shaun, Father of Synths · Bear Umbra + Hellkite Charger · Bear Umbra
+ Najeela · Breath of Fury + Caesar, Legion's Emperor · Breath of Fury + Gimli's
Reckless Might · Breath of Fury + Goblin Rabblemaster · Breath of Fury + Olivia,
Crimson Bride · Breath of Fury + Roar of Resistance · Delina, Wild Mage + Port
Razer

**The 28 (entailment marginal):** Aggravated Assault + {Ancient Copper Dragon,
Cavern-Hoard Dragon, Nature's Will, Neheb Dreadhorde Champion, Old Gnawbone,
Sword of Feast and Famine, The Reaver Cleaver} · Akki Battle Squad + {Brago,
Sword of Hearth and Home} · Angel of Destiny + Seize the Day · Aurelia + {Brago,
Impostor Syndrome, Sword of Hearth and Home} · Brago + Port Razer · Breath of
Fury + {Frostcliff Siege, Impostor Syndrome} · Derevi + Najeela · Grim Hireling +
Najeela · Hellkite Charger + {Nature's Will, Old Gnawbone, Sword of Feast and
Famine, The Reaver Cleaver} · Najeela + {Nature's Will, Old Gnawbone,
Professional Face-Breaker, Sword of Feast and Famine, The Reaver Cleaver} ·
Savage Beating + Surge to Victory

**Pass** = recovered set equals predicted set. **Partial** = right count, wrong
membership — the mechanism predicts volume but not identity. **Fail** = neither.

## Constraints registered with it

- **FP must not rise.** Pre-patch, `eval_chain_detector.py --sample 3000`:
  LINKED TP 69.3% / FP 11.7% / **ratio 0.17**; CYCLE TP 25.1% / FP 8 of 3,000 /
  **ratio 0.01**. Registered limits: **CYCLE FP ≤ 8/3,000** and **LINKED FP/TP ≤
  0.20**. Variant B is the FP-bearing half — it makes 64 cards into
  `COMBAT_DAMAGE_DEALT` producers against a common trigger. **If either limit is
  breached, fall back to variant A and re-score against the 10.** Layer 1's
  FP/TP 0.01 is the asset; an r bought with FP is not a recovery.
- **Not predicted to recover:** the 59 COMBAT-family misses where *no side can
  cause an attack* (below), and the 33 where a side can but the pair still
  misses for another reason. If those move, the change is broader than described
  and needs re-diagnosis before the result is quoted.

## RESULT (2026-08-04, scored by `score_combat_vocab.py`)

**PASS on the strictest reading: recovered set == predicted set, by identity.**
38 of 38 caught, **0** predicted-and-missing, **0** unpredicted surplus.
r **33.6% → 37.2%** (353 → 391 of 1,050). 64 cards produce `ATTACKS`, as
predicted. The unreachable-flagged overlap held at 8, unchanged from baseline —
no edge appeared on a pair the persist/undying predicate says has no loop.

**Precision held, on both registered limits:**

| | pre-patch | post-patch | limit |
|---|---|---|---|
| CYCLE FP | 8 / 3,000 | **8 / 3,000** | ≤ 8 |
| CYCLE FP/TP | 0.01 | **0.01** | — |
| LINKED FP | 352 (11.7%) | **356 (11.9%)** | — |
| LINKED FP/TP | 0.17 | **0.17** | ≤ 0.20 |

Four extra LINKED false positives in 3,000 random tuples, buying 38 certified
pairs. `validate_event_lattice` (58 assertions) and `validate_chain_detector`
(52 graded entries) both PASS unchanged.

**Second calibration of the taxonomy, and a stronger one than step 1's.** The
COPY fix predicted recovery by identity from a *guard-replay* diagnosis — the
detector already knew a match existed and named the guard refusing it. This
prediction came from a starving-consumer analysis with **no match present at
all**, and still landed 38/38. The miss taxonomy predicts recovery for
vocabulary work, not only for repairs.

**Caveat that must travel with the FP table.** `eval_chain_detector`'s recall
figures are **unchanged** (LINKED 69.3%, CYCLE 25.1%) — not because the patch
did nothing, but because `SLICE_NOUNS` scopes slice-eligibility to the
sacrifice/death/token/lifegain family and **admits no combat variant**. That
metric is blind to out-of-family vocabulary by construction. Its FP arm, drawn
from random tuples, is not blind and is what moved. As step 3 continues
out-of-family, expect r to rise while that TP stays flat; reading the flat TP as
"no progress" would be a population-boundary error of the A.5 family. Deliberately
**not** fixed here: widening `SLICE_NOUNS` changes a headline number mid-flight,
which is what Task −1's rule exists to prevent. Flagged for a separate,
re-measured change.

## A correction to A.13's reasoning, forced by this set

A.13 ruled that recovering a pair with no two-card loop is possible "only by
manufacturing a false edge." **That reason generalises further than it should.**

`Aggravated Assault + Bear Umbra` has no two-card loop — Bear Umbra is an Aura
and the loop needs a creature to enchant. But the edge is **true**: Aggravated
Assault genuinely creates an additional combat phase, and Bear Umbra genuinely
grants the enchanted creature "whenever this creature attacks, untap all lands."
The r-gate's metric is `detect()` returning **≥ 1 edge**, not the loop closing.
So a sound pairwise edge on a pair whose *loop* needs a third permanent is
legitimate r progress and spends no precision.

A.13's **conclusion** stands for its 167 SACRIFICE-landing pairs: there the
counter-placer and the sacrifice outlet exchange nothing at all without the
persist creature between them, so there is no true pairwise edge to find. What
needs narrowing is the stated reason. The correct test is **"is there a true
edge between these two cards"**, not "does the pair close a loop" — and for the
167 those coincide, while for Bear Umbra they do not.

## A second unreachable class, found while scoping this

Of COMBAT's 130, variant B recovers 38. Of the 92 residue, **59 have no side
that can cause an attack**: the cause is the ordinary combat step. Their
descriptions open "Declare any creature as an attacker" (`Boros Reckoner +
Dawnsire`) or need an unlisted body for two Auras (`Corrupted Conscience + Super
State`) or an equipped attacker (`Astarion + Quietus Spike`).

That is A.13's unlisted-prerequisite shape in a form the persist/undying regex
cannot see — the "near-certainly a LOWER bound" caveat `gate2b_prereq_arm`
wrote about itself, coming due. **The 83.1% ceiling on the frozen population is
an upper bound and is now known to be loose.** No number is claimed here: a
count needs its own predicate, its own audit against descriptions, and its own
freeze, exactly as the 185 got. Registered as the next scoping item, because
A.13's ruling makes the ceiling the quantity that decides whether the r-gate is
merely expensive or eventually void.

**This document is not a gate.** It does not amend `gates_registration_v1.md`,
whose thresholds and population are frozen.
