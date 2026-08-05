# Gate 5 — where a co-occurrence baseline saturates (result)

**Measurement:** `gate5_saturation_v2.json`, under `gate5_saturation_prereg_v2.md`.
**Readout:** `gate5_readout_v3.json`, under `gate5_saturation_prereg_v3.md`.
Two prior readouts are void; see §Void history.

## Answer

> **[P-15] c\* = 400, c\*_applied = 500** — *training co-occurrence count*
> (statistic) in *deck counts on the full training 80% of
> `archidekt_census_popular.jsonl`, 1.0 = one deck* (scale), applied to
> *held-out items whose certified pair falls below it* (population).
>
> **Declared FRAGILE.** See §Fragility — this must be carried into the
> skeleton's §4 attestation, not just recorded here.

## The curve

Raw co-occurrence sum, recall@10, masked-item level, 3,000 items per bin,
54,000 items over 3,475 decks. Corpus: 4,580 decks kept (79 under 10 cards,
323 over 150), 3,664 training / 916 holdout, 3,356-card vocabulary, 601
certified pairs excluded from the matched population.

| bin | recall | Wilson lo | ≥0.95 | (popularity) |
|---|---|---|---|---|
| 0 | 0.0057 | 0.0038 | | 0.0023 |
| 1 | 0.0103 | 0.0077 | | 0.0033 |
| 2 | 0.0230 | 0.0189 | | 0.0113 |
| 4 | 0.0510 | 0.0448 | | 0.0237 |
| 7–9 | 0.0973 | 0.0888 | | 0.0620 |
| 15–24 | 0.2130 | 0.2010 | | 0.1580 |
| 25–49 | 0.2917 | 0.2782 | | 0.2183 |
| 50–74 | 0.3953 | 0.3808 | | 0.2827 |
| 100–149 | 0.5153 | 0.5003 | | 0.3770 |
| 150–249 | 0.6050 | 0.5902 | | 0.4983 |
| 250–399 | 0.8027 | 0.7904 | | 0.6427 |
| **400–649** | **0.9767** | **0.9717** | **yes** | 0.9273 |
| 650–999 | 1.0000 | 0.9991 | yes | 1.0000 |
| 1000+ | 1.0000 | 0.9991 | yes | 1.0000 |

Sanity floor: raw 0.3714 vs popularity 0.3163 — **PASS** (the scorer uses
context, not just popularity).

**But the popularity column is the caveat.** It tracks raw closely and reaches
1.0000 in the top bins too. At the saturation point, "memorisable" substantially
means "the target is a staple". That is disclosed, not corrected — a staple
genuinely *is* memorisable, which is what [P-15] wants to exclude.

## Mandatory sensitivity table

| threshold | item-level | pair-collapsed |
|---|---|---|
| 0.800 | 400 → 500 | 400 → 500 |
| 0.850 | 400 → 500 | None |
| 0.900 | 400 → 500 | None |
| **0.950** | **400 → 500** | None |
| 0.975 | 650 → 813 | None |
| 0.990 | 650 → 813 | None |

Cells are `c* → c*_applied = ceil(c* × 5/4)`. Published every run so a reader
who suspects the threshold was chosen to land on a particular `c*` can see the
whole family and judge.

## Fragility

**FRAGILE**, per prereg v3's own rule: `c*_applied` is not stable across the
0.90–0.99 span (500 at 0.90–0.95, 813 at 0.975–0.99). Reported rather than
smoothed.

**Whether that instability matters cannot be assessed here.** The practical
question is how many certified pairs sit between 500 and 813 — and inspecting
the certified co-occurrence distribution is [P-15]'s **named forbidden source**,
the exact channel the matched-population exclusion exists to close. It is
answerable only in §3, after §1 is frozen, under the attestation. Recording the
fragility and *declining to resolve it now* is the discipline working, not a
gap.

## The observation units do not really disagree

The primary threshold shows item-level 400 and pair-collapsed `None`, but that
is **power loss, not signal**. Pair-collapsing takes one observation per
distinct pair, and the high-co-occurrence bins hold very few distinct pairs
appearing in very many decks — the top bins fall from 3,000 items to 14 and 12
pairs. Their Wilson lower bounds (0.8380, 0.8160) therefore fail a 0.95
standard despite point estimates of exactly 1.0000.

The point estimates agree closely throughout (0.9767 vs 0.9385 at 400–649;
1.0000 vs 1.0000 above). **Item-level is the correct arm** for this readout
regardless, since [P-4] evaluates at the masked-item level.

This also corrects a note carried in the v2 verification plan: arm disagreement
was to be read as evidence that clustering does real work and that [P-13] must
be frozen first. Here it is a small-sample artifact in the collapsed arm. The
curves agree; only their confidence widths differ.

## Void history

Two readouts were voided before this one. Both defects are statable without
reference to any measured number, which is what separates them from
disappointing results.

**v1 — VOID (scorer).** Declared PPMI-sum as "a pure co-occurrence-statistics
baseline". PPMI is `log(count·total/(marg_a·marg_b))`; it divides the marginals
out by construction, so popular staples score low however often they co-occur,
and the high-co-occurrence bins are the popular-card bins. The document asks for
the point past which **memorisation** suffices. PPMI is built not to memorise —
unsatisfiable on its own terms, at any dataset. Diagnosed by
`gate5_scorer_diagnostic.py`: PPMI is an inverted U peaking at 0.33 and falling
to 0.0575 in the top bin, while raw counts rise 0.005 → 0.55.

**v2 — VOID (readout only; measurement stands).** Asked for the smallest bin
past which no bin falls *significantly below* the asymptote Â. The top bins came
in at recall exactly 1.0, so Â = 1.0, and for any finite *n* the one-sided
Wilson **upper** limit of a perfect proportion is strictly below 1.0 — so every
bin, including the perfect ones, counted as significantly below Â. The rule is
unsatisfiable precisely when saturation is perfect, the case it exists to
detect. Its fallback output (`c* = 2`, `c*_applied = 3`) is void and may not be
cited; the same run measured recall at co-occurrence 2 as 0.0230.

**What worked.** In both cases the pre-registered degeneracy handling refused to
let a knee be read off a curve that could not support one, and fired a declared
fallback rather than permitting a post-hoc pick. The pre-registrations did their
job; twice, the specification they protected was wrong. That is the argument for
pre-registering the referent experiment at all — the failures were loud instead
of silent.

**Honesty clause.** The v3 readout was chosen with the curve visible. Blindness
was not available and claiming it would be theatre. The substitute is the one
the skeleton's own §2 uses: the sensitivity table above converts an unauditable
purity claim into an auditable robustness claim.
