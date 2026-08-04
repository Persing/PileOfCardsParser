# Co-occurrence saturation point — pre-registration v1 — **VOID**

> **RULING (2026-08-04): VOID, not failed.** The declared scorer cannot express
> the construct this document exists to measure, so the criterion is
> unsatisfiable by construction rather than unmet by the data. Superseded by
> `gate5_saturation_prereg_v2.md`. Nothing below may be cited as evidence about
> where saturation lies. See **Void record** at the foot of this document.
> The rest of the document is preserved unedited, as the void's subject.

---



**Registered 2026-08-04, before `gate5_cooccur_saturation.py` was run.**
Population artifact referenced for *exclusion only*: `gate_population_v1.json`
(sha256 `e05fed2f4b1cf9ef9fafcbd365fd7f52b19e24da25f1a32c913909e971f5968e`,
1,050 pairs).

## What this measures and why it needs registering

`fresh-concentration-criterion-skeleton` **[P-15]** restricts the primary
contrast to held-out items whose certified pair has training co-occurrence
below a threshold. Its permitted source is an **external referent** — named in
the skeleton as *"the training co-occurrence count at which a pure
co-occurrence-statistics baseline saturates on recall@K (the point past which
memorisation demonstrably suffices)"*.

That number is the last freely tunable quantity in the registration, and it
moves two things at once: the meaning of δ (via which items count) and the
§3.2 ceiling. So the experiment producing it is itself a source of a registered
number, and **an experiment whose output is a registered number needs a
registered stopping rule.** Without one, "no clear knee → pick something"
reinstates exactly the free parameter [P-15] exists to close. Everything below
is fixed before the measurement runs.

**This document is not a gate.** It does not amend `gates_registration_v1.md`,
whose thresholds and population are frozen, and it produces no pass/fail about
Layer 4. It fixes the decision rule for one number.

## Frozen protocol context (from the skeleton's §1, already filled)

| placeholder | value |
|---|---|
| **[P-0]** corpus | `archidekt_census_popular.jsonl`, 5,000 decks, card-name keyed, **10 ≤ cards ≤ 150** (see Amendment 1) |
| **[P-1]** split | deck-level random holdout, **seed 42**, no card split across the boundary |
| **[P-2]** ratio | **80 / 20** |
| **[P-4]** metric | **recall@10**, masked-item level, colour-identity-legal candidate pool |

**The holdout 20% is never read by this experiment.** Every number below comes
from the training 80% only.

## Pair population — marginal-matched, certified EXCLUDED

Pairs whose two cards **both** appear in ≥20 training decks — the same
marginal floor that defined the frozen population — with the **certified 1,050
excluded outright**.

*Why exclusion, on record.* Marginal frequencies are already public via the
frozen recipe, but the **joint** distribution over certified pairs is precisely
what determines the §3.2 ceiling. Measuring saturation on the certified
population would make every candidate threshold's ceiling effect unavoidably
visible, which is [P-15]'s named forbidden source. Excluding them buys genuine
blindness cheaply — strictly better than the auditable-substitute machinery the
skeleton's §2 honesty clause falls back on when blindness is unavailable.

> **Transfer assumption, stated rather than engineered away:** saturation
> measured on marginal-matched *general* pairs is taken to govern *combo*
> pairs. This is the experiment's main scientific soft spot. The alternative
> that removes it is the forbidden source, so it is disclosed, not fixed.

## Design

- **5-fold cross-fitting** over the training 80%, seed 42. Each fold supplies
  evaluation items; co-occurrence statistics come from the **other four folds
  only**. Cross-fitting rather than one carved-off calibration fold, because it
  uses all training data and materially improves curve resolution — the direct
  mitigation for this corpus's sparsity.
- **Item:** one (deck, pair) instance in an evaluation fold where both members
  are present. One member is masked; the other stays in context.
- **Scorer (declared):** **PPMI-sum** — score(candidate) = Σ over context cards
  of PPMI(candidate, context card), PPMI built on the scoring folds only.
- **Candidate pool:** colour-identity-legal cards, per the
  `load_identity()` / `ci_mask()` discipline in `gate2_edge_lift.py`.
- **Binning variable:** the pair's co-occurrence count **in the scoring folds** —
  the same counts the scorer sees, so a bin label never encodes its own answer.
- **Sampling:** stratified, **up to 3,000 items per bin**, uniform at random
  within bin, seed 42. Per-bin precision is the quantity of interest, so
  stratified sampling is the right design and no pooled figure is used.
- **Reported at both observation units** — masked-item and pair-collapsed — so
  the result survives either [P-13] choice without a re-run.

## The decision rule — all four parts fixed now

**1. Bin edges** (declared, not data-chosen):

```
c ∈ {0, 1, 2, 3, 4, 5–6, 7–9, 10–14, 15–24, 25–49, 50+}
```

**2. Asymptote estimator:** Â = pooled recall@10 over the top two bins
(25–49 and 50+).

**3. Knee criterion.** A bin *b* **falls significantly below Â** iff the upper
limit of the one-sided 95% Wilson interval for recall(b) is < Â (i.e. we can
reject recall(b) ≥ Â at 5%). Then:

> **c\* = the smallest declared bin lower-edge L such that no bin at or above L
> falls significantly below Â.**

One-sided Wilson, 95%, **no multiplicity correction** — declared as such so the
absence is a choice on record rather than an oversight.

**4. Fallback, and exactly when it fires.** The knee result is **degenerate**
if `c* = 0` (saturation everywhere — the baseline is not tracking co-occurrence
at all, which the §Verification sanity floor should already have caught) or if
`c*` lands in the **top bin (50+)** (saturation not demonstrated anywhere
inside the observable range). In either case:

> **Fallback c\* := the median training co-occurrence count over
> marginal-matched non-certified pairs with co-occurrence ≥ 1.**

This is the skeleton's other permitted source (a structural quantile). The
quantile is **declared now as the median** — declaring the value in advance is
what keeps the fallback legitimate; choosing a quantile after seeing the curve
would not be. The `≥ 1` restriction is stated because the unrestricted median
over marginal-matched pairs is 0 by a wide margin and would be vacuous.

**5. Under-resolution criterion** (fires the **[P-0] corpus fallback**, not the
quantile fallback): any declared bin **below the top bin** holding **< 200
available items**. If it fires, the curve is re-run on `decks_combined.parquet`
(edhtop16, 47,022 decks) under this identical decision rule, and both runs are
reported.

## The units guard

`c*` is calibrated on counts from **4/5** of the training split (the scoring
folds), but [P-15] applies it to counts from the **full** training split. Left
alone that is a ~1.25× units drift — the A.5 population/scale class again,
which §4a of `gates_registration_v1.md` requires be named explicitly. Declared
correction, deterministic, no free parameter:

> **c\*_applied = ceil(c\* × 5/4)**, recorded alongside the raw `c*`.

Both numbers go into the registration. Per §4a, the registered quantity carries
all three required labels:

- **statistic** — training co-occurrence count (number of training decks
  containing both members of a pair)
- **scale** — counts, on the full training 80% of `archidekt_census_popular.jsonl`;
  1.0 = one deck
- **population** — held-out items whose certified pair falls below `c*_applied`

## Amendment 1 — upper deck-size cap (2026-08-04, BEFORE the run)

Recorded as an amendment rather than a silent edit, because this document was
already committed (`0c758e6`) when the issue was found.

**What changed.** The corpus filter was `≥10 cards` (matching
`gate2_edge_lift.py`). It is now **10 ≤ cards ≤ 150**.

**Why.** The census contains binder/collection entries, not decks: p99 = 280
card names, max = 1,958. Neither `gate1_deck_density.py` nor
`gate2_edge_lift.py` caps deck size, so there was no precedent to inherit.
Incidence here is **binary**, so a binder adds at most 1 to any pair's count —
the distortion is not proportional to its size. But binders still (a)
systematically inflate the counts of *low-count* pairs, which is exactly the
regime in which the knee is determined, and (b) would generate masked-card
evaluation items out of 1,958-card collections, which is not the task [P-4]
describes.

**Basis for the value, structural not tuned.** A legal Commander deck is 100
cards; 150 is 1.5× that, allowing slack for maybeboard and double-faced noise.
Excludes 330 of 4,982 decks (6.6%). The tighter of the two candidates was
chosen deliberately, accepting the sample loss on an already-sparse corpus in
exchange for a cleaner one.

**Legitimacy.** Declared before `gate5_cooccur_saturation.py` was run and
before any curve, bin count or `c*` existed. No decision rule above is touched:
bin edges, Â, the knee criterion, both fallbacks and the units guard are
unchanged.

## What would invalidate this pre-registration

- A change to [P-0], [P-1], [P-2] or [P-4]. All four are inputs to `c*`'s units;
  changing any of them requires re-running and re-registering.
- A change to the marginal floor (≥20 decks), which redefines the matched
  population.
- Nothing else. In particular, **the value of `c*` itself does not license
  revising any rule above.**

---

## Void record (2026-08-04)

**Ruling: VOID under the rule registered in §A.13** — *"a post-registration
discovery about a frozen population never amends it; the gate is void only if
the discovery makes the criterion unsatisfiable"*. Same shape as the
stratum-gate's fate in §A.19, and reached the same way: by arithmetic about
what the criterion could ever return, not by dislike of what it did return.

**The defect.** The scorer declared above is **PPMI-sum**. PPMI is
`log(count·total / (marg_a·marg_b))` — it divides the marginals out *by
construction*. Two popular staples therefore score LOW however often they
co-occur, and the high-co-occurrence bins are precisely the popular-card bins.
This document asks for *"the point past which memorisation demonstrably
suffices"*. **PPMI is built not to memorise.** No dataset could have produced
a saturation point under it: the criterion is unsatisfiable on its own terms.

**The evidence** (`gate5_scorer_diagnostic.py`, 400 items/bin, identical items
and bins across three scorers):

| bin | n | ppmi | raw | pop |
|---|---|---|---|---|
| 0 | 400 | 0.1675 | 0.0050 | 0.0000 |
| 4 | 400 | 0.3325 | 0.0700 | 0.0375 |
| 10–14 | 400 | 0.2350 | 0.1550 | 0.1050 |
| 25–49 | 400 | 0.1225 | 0.3350 | 0.2500 |
| 50+ | 400 | **0.0575** | **0.5500** | 0.4400 |

PPMI is an inverted U, worst exactly where memorisation should be easiest. Raw
counts rise monotonically and do express the construct.

**What worked, and is worth keeping.** The degenerate-detection rule fired
correctly. Faced with an inverted curve it refused to read a knee off it and
went to the declared fallback, rather than permitting a post-hoc pick. The
pre-registration did its job; the specification it protected was wrong.

**Scope of this void.** It retires *this document's measurement*, not the
[P-15] placeholder and not the saturation approach. `gate5_saturation_prereg_v2.md`
re-registers the same question with a scorer that can answer it.

**Both-directions protection.** The v1 fallback value (`c* = 2`,
`c*_applied = 3`) is **void along with the rest** and may not be cited — not as
a prior, not as a sanity check, not as "roughly where v1 landed". It was
produced by a legitimate procedure over a mis-specified measurement, which is
exactly the kind of number that survives by looking earned.
