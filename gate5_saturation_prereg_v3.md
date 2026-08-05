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
exactly 1.0, so **Â = 1.0**. At that boundary a bin clears "not significantly
below Â" **only by being exactly perfect**: a single miss in 3,000 puts the
bin's upper limit strictly below 1.0.

> The rule stops being a significance test and becomes an **exactness test**.
> Its output is fixed by the single worst item in the tail bins rather than by
> any rate, so one missed item anywhere above the candidate `c*` moves `c*` a
> whole bin. Unbounded single-item sensitivity, in a rule whose own text
> claims to be a 95% interval test.

This is statable without reference to any measured value, which is what makes
it a specification defect rather than a disappointing result — the same test
§A.19 applied to the stratum-gate.

### Correction to this section (2026-08-04, after the rule was fixed)

The rule above is unchanged. Its **justification as first written was partly
false**, and the record is corrected rather than quietly edited.

**What was wrong.** The first draft claimed *"for any finite n the one-sided
Wilson upper limit of a perfect proportion is strictly below 1.0"*. **That is
false.** The Wilson endpoints are the roots of
`p²(1+u) − p(2p̂+u) + p̂² = 0` with `u = z²/n`; at `p̂ = 1` the discriminant
collapses to `u²` and the roots are exactly `n/(n+z²)` and **exactly 1**. The
upper limit is 1.0 at every finite *n*. (The claim would hold for Jeffreys or
Agresti–Coull intervals, but not for Wilson, and not for Clopper–Pearson.)

**What actually happened in the run was floating point.** Evaluated in floats
the expression lands within an ulp of 1.0 and **the direction of the error
varies with n** — `1 − 1ulp` at n = 3000, but at or above 1.0 at n = 12 and
n = 14. Under a `wilson_upper < Â` test with Â = 1.0, that ulp decided the
comparison.

**Three consequences, all against the original write-up.**

1. **v2 is satisfiable, not unsatisfiable.** Re-run with analytically correct
   Wilson, v2 returns **c\* = 650, c\*_applied = 813** — and **both observation
   units agree**. The "no bin could ever qualify" claim is withdrawn.
2. **The arm disagreement was not a small-sample effect.** `None` vs `650` was
   rounding direction, not interval width; analytically the arms are identical
   at `p̂ = 1`. The earlier "n = 14 widens the interval onto the clamp" reading
   is withdrawn.
3. **The fallback's absurdity is withdrawn as supporting evidence.** `c* = 2`
   fired *only* because of the rounding bug; with correct arithmetic the
   fallback never fires at all. That argument cannot be used for the void.

**The void still holds**, on the zero-tolerance ground stated above, which
survives all three corrections and contains no measured number. `wilson_upper`
now special-cases `k >= n`, so sub-ulp noise cannot reach a decision rule again.

**Coherence check worth keeping.** v2-done-right (813) is exactly v3's answer at
thresholds 0.975 and 0.99. An exactness test is the θ → 1 limit of v3's
threshold family, so the two specifications are not rival readings of the curve
— they sit at opposite ends of one sensitivity table. That is a better
characterisation of the void than "v2 was broken", and it means **the fragility
band (500 vs 813) is bracketed by two independently motivated criteria** rather
than by an arbitrary threshold sweep.

**Void scope.** v2's fallback output (`c* = 2`, `c*_applied = 3`) is void and
may not be cited — it is contradicted by its own curve (recall at co-occurrence
2 is 0.0230) *and* it is now known to be an artifact of arithmetic rather than
of the rule.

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
