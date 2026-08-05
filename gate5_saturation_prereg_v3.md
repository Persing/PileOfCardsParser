# Co-occurrence saturation — readout registration v3

**Registered 2026-08-04.** Scope: **the readout rule only.** The v2
*measurement* stands unmodified and is not recomputed.

## What is void, and what is not

`gate5_saturation_prereg_v2.md` produced a sound measurement and a defective
rule for reading it.

**Not void — the measurement.** Scorer (raw co-occurrence sum), bin edges, pair
population (marginal-matched, certified excluded), 5-fold cross-fitting,
CI-legal candidate pool, stratified sampling, and the units guard all stand. The
curve is monotone from 0.0057 to 1.0000 across 18 bins at 3,000 items each, and
the sanity floor passed (raw 0.3714 vs popularity 0.3163). No defect has been
identified in any of it. It is frozen in `gate5_saturation_v2.json`.

**Void — the knee criterion.** v2 asked for the smallest bin past which no bin
falls *significantly below* the asymptote Â. The top two bins came in at recall
exactly 1.0, so Â = 1.0. For any finite *n* the one-sided Wilson **upper** limit
of a perfect proportion is strictly below 1.0 — so every bin, **including the
perfect ones**, counted as significantly below Â, no bin could qualify, and the
degenerate fallback fired.

> The rule is unsatisfiable precisely when saturation is *perfect* — which is
> the case it exists to detect.

This is statable without reference to any measured value, which is what makes
it a specification defect rather than a disappointing result. Same class as
v1's void, and the same class as the stratum-gate in §A.19: unsatisfiable by
construction.

**Corroborating symptom.** v2's two observation units disagreed (`None` vs
`650`). That was not clustering doing real work — it was the boundary
resolving differently by luck of sample size: the pair-collapsed top bin has
n = 14, wide enough for the interval to hit the 1.0 clamp. The v2 verification
note that read arm disagreement as evidence about [P-13] would have been
misread; the disagreement diagnosed the criterion.

**Void scope.** v2's fallback output (`c* = 2`, `c*_applied = 3`) is void and
may not be cited. It is contradicted by its own curve: recall at co-occurrence
2 is 0.0230. A number that survives a correct procedure over a broken readout
is exactly the kind that survives by looking earned.

## The v3 readout rule

> **c\* = the smallest declared bin lower-edge L such that every bin at or
> above L has a one-sided 95% Wilson LOWER bound ≥ 0.95.**

"Memorisation demonstrably suffices" becomes a claim about **how often the
baseline actually recovers the partner** — an absolute standard — rather than
about indistinguishability from an asymptote. Being absolute, it cannot
reproduce the Â = 1.0 boundary at any sample size.

**Units guard, carried over unchanged:** `c*_applied = ceil(c* × 5/4)`.

Per §4a of `gates_registration_v1.md`, the registered quantity carries all
three labels:

- **statistic** — training co-occurrence count (training decks containing both
  members of a pair)
- **scale** — counts on the full training 80% of
  `archidekt_census_popular.jsonl`; 1.0 = one deck
- **population** — held-out items whose certified pair falls below `c*_applied`

## Honesty clause — why there is a sensitivity table

**This readout was chosen with the curve already visible.** Blindness is not
available here and claiming it would be theatre. This is the same position
§2 of the skeleton is in, and it takes the same way out: convert an
unauditable purity claim into an **auditable robustness claim**.

**Mandatory sensitivity table.** `gate5_readout_v3.py` reports `c*` and
`c*_applied` at thresholds **0.80, 0.85, 0.90, 0.95, 0.975, 0.99**, for both
observation units, every run. The primary threshold is marked but not
privileged in the output. A reader who suspects the threshold was picked to
land on a particular `c*` can see the whole family and judge — which makes a
back-solve self-evident rather than merely prohibited.

**Fragility, keyed to the table.** If `c*_applied` is not stable across the
0.90–0.99 span, the [P-15] value is declared **fragile** and that determination
is carried into the skeleton's §4 attestation alongside the [P-14] fragility
report, per [P-15]'s existing fragility-channel requirement.

## What would invalidate this registration

- Any change to the v2 measurement — it would have to be re-run and this
  readout re-applied.
- A change to [P-0], [P-1], [P-2] or [P-4], all of which are inputs to `c*`'s
  units.
- Nothing else. **The value of `c*` does not license revising the rule above**,
  and neither void licenses loosening anything.
