# Co-occurrence saturation point — pre-registration v2 (BEFORE the measurement)

**Registered 2026-08-04, before `gate5_cooccur_saturation.py` was run under
these rules.** Supersedes `gate5_saturation_prereg_v1.md`, which is **VOID**
(scorer unsatisfiable by construction — see its void record).
Population artifact referenced for *exclusion only*: `gate_population_v1.json`
(sha256 `e05fed2f…5968e` over LF-normalised bytes, 1,050 pairs).

## What this measures, and what v1 got wrong

`fresh-concentration-criterion-skeleton` **[P-15]** restricts the primary
contrast to held-out items whose certified pair has training co-occurrence
below a threshold. Its permitted source is an external referent: *"the training
co-occurrence count at which a pure co-occurrence-statistics baseline saturates
on recall@K (the point past which memorisation demonstrably suffices)"*.

v1 declared **PPMI-sum** as that baseline. PPMI divides the marginals out by
construction, so it is built *not* to memorise; no dataset could have produced
a saturation point under it. That is a specification error, not a result, and
it voided v1 rather than failing it.

**Two corrections, and nothing else changes:**

1. **Scorer → raw co-occurrence sum.** The thing that memorises.
2. **Bin edges extended.** Under raw counts the curve was still climbing
   steeply at v1's top bin (0.335 → 0.55), so v1's edges stopped short of where
   saturation actually happens. With 2,931 scoring decks a staple pair can
   co-occur in hundreds of them.

Everything else — pair population, cross-fitting, knee criterion, both
fallbacks, the units guard — is carried over unchanged from v1.

**This document is not a gate.** It does not amend `gates_registration_v1.md`,
whose thresholds and population are frozen. It fixes the decision rule for one
number.

## Frozen protocol context (skeleton §1, already filled)

| placeholder | value |
|---|---|
| **[P-0]** corpus | `archidekt_census_popular.jsonl`, card-name keyed, **10 ≤ cards ≤ 150** |
| **[P-1]** split | deck-level random holdout, **seed 42** |
| **[P-2]** ratio | **80 / 20** → 3,664 training / 916 holdout |
| **[P-4]** metric | **recall@10**, masked-item level, colour-identity-legal candidate pool |

The 150-card cap carries over from v1 Amendment 1: the census holds
binder/collection entries (p99 = 280 names, max 1,958) that inflate low-count
pairs and would generate masked-item tasks out of things that are not decks.
150 = 1.5× a legal Commander deck; 323 of 4,982 excluded.

**The holdout 20% is never read.** Every number below comes from training only.

## Pair population — marginal-matched, certified EXCLUDED

Pairs whose two cards **both** appear in ≥20 training decks — the frozen
population's own marginal floor — with the **certified 1,050 excluded
outright** (601 of them land inside the vocabulary and are removed).

*Why exclusion, on record.* Marginals are already public via the frozen recipe,
but the **joint** distribution over certified pairs is what determines the §3.2
ceiling. Measuring saturation there would make each candidate threshold's
ceiling effect visible — [P-15]'s named forbidden source. Exclusion buys real
blindness cheaply.

> **Transfer assumption, stated rather than engineered away:** saturation
> measured on marginal-matched *general* pairs is taken to govern *combo*
> pairs. This is the experiment's main scientific soft spot. The alternative
> that removes it is the forbidden source, so it is disclosed, not fixed.

## Design

- **5-fold cross-fitting** over the training 80%, seed 42. Each fold supplies
  evaluation items; statistics come from the **other four folds only**.
- **Item:** one (deck, pair) instance in an evaluation fold with both members
  present; one member masked uniformly at random (seed 42), the other left in
  context.
- **Scorer (declared):** **raw co-occurrence sum** —
  score(candidate) = Σ over context cards of the raw count of scoring-fold
  decks containing both. No marginal correction: the absence of one is the
  point.
- **Candidate pool:** colour-identity-legal, per `gate2_edge_lift.py`'s
  `load_identity()` / `ci_mask()` discipline; cards already in the deck are
  excluded except the masked target.
- **Binning variable:** the pair's co-occurrence in the **scoring folds** — the
  same counts the scorer sees, so a bin label never encodes its own answer.
- **Sampling:** stratified, up to **3,000 items per bin**, uniform within bin,
  seed 42.
- **Reported at both observation units** — masked-item and pair-collapsed
  (one uniformly-chosen item per pair, seed 42, so Wilson applies to a proper
  Bernoulli sample) — so the result survives either [P-13] choice.
- **Popularity reported alongside.** A popularity-only column (training deck
  frequency, context ignored) is reported in the same table. It is **not part
  of any decision rule**. It is there because raw counts track popularity
  closely, so "memorisable" substantially means "the target is a staple", and
  that should be visible in the artifact rather than buried in a diagnostic.

## The decision rule — fixed now

**1. Bin edges** (declared, not data-chosen):

```
0, 1, 2, 3, 4, 5–6, 7–9, 10–14, 15–24, 25–49,
50–74, 75–99, 100–149, 150–249, 250–399, 400–649, 650–999, 1000+
```

**2. Asymptote estimator:** Â = pooled recall@10 over the **top two bins**
(650–999 and 1000+).

**3. Knee criterion.** A bin *b* **falls significantly below Â** iff the upper
limit of the one-sided 95% Wilson interval for recall(b) is < Â. Then:

> **c\* = the smallest declared bin lower-edge L such that no bin at or above L
> falls significantly below Â.**

One-sided Wilson, 95%, **no multiplicity correction** — declared, so the
absence is on record rather than an oversight.

**4. Fallback, and when it fires.** Degenerate if `c* = 0` (saturation
everywhere) or if `c*` lands in the **top bin (1000+)** (saturation not
demonstrated inside the observable range). Then:

> **Fallback c\* := the median training co-occurrence over marginal-matched
> non-certified pairs with co-occurrence ≥ 1**, computed from the exact
> pair-weighted histogram in scoring-fold units.

The quantile is **declared now as the median**. Declaring the value in advance
is what keeps the fallback legitimate.

**5. Under-resolution criterion** (fires the **corpus** fallback, not the
quantile): any declared bin **below the top bin** holding **< 200 available
items**. If it fires, the curve is re-run on `decks_combined.parquet`
(edhtop16, 47,022 decks) under this identical rule, and both runs are reported.

## The units guard

`c*` is calibrated on counts from **4/5** of the training split but applied by
[P-15] to counts from the **full** training split — a ~1.25× drift, the A.5
population/scale class that §4a of `gates_registration_v1.md` requires be named:

> **c\*_applied = ceil(c\* × 5/4)**, recorded alongside the raw `c*`.

Per §4a, the registered quantity carries all three labels:

- **statistic** — training co-occurrence count (training decks containing both
  members of a pair)
- **scale** — counts, on the full training 80% of `archidekt_census_popular.jsonl`;
  1.0 = one deck
- **population** — held-out items whose certified pair falls below `c*_applied`

## What would invalidate this pre-registration

- A change to [P-0], [P-1], [P-2] or [P-4] — all four are inputs to `c*`'s units.
- A change to the ≥20-deck marginal floor, which redefines the matched population.
- Nothing else. In particular, **the value of `c*` does not license revising any
  rule above**, and v1's void does not license loosening any of them either.
