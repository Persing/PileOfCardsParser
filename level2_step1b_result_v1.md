# Level 2 Step 1b — [Q-1] and [Q-3] by subsampling (RESULT)

Run on 2026-08-05 after Amendments 2 and 3 froze (`f09ae82` → `eec0525`), both preceding it. Script `level2_step1b_subsample.py`; artifact `level2_subsample_v1.json`. Pool **and** index fixed at the 1× vocabulary per [Q-3] and Amendment 2 A5; nested prefix subsamples from one seeded shuffle.

**Regime annotation (Amendment 2 A4):** every p₀ below is measured under **[P-18]'s curriculum on bulk masked items** — the same regime as the 530 bar, and **not** Step 1's whole-deck certified-pair regime. The two may not be mixed.

## Result

| fraction | decks | [Q-1] pairs | vocab@k | p₀ | p₀ᵁᶜᴸ | ICC_deck | final loss |
|---|---|---|---|---|---|---|---|
| 0.25 | 916 | 1 | 667 | 0.0517 | 0.05733 | 0.1037 | 2.9553 |
| 0.50 | 1,832 | 53 | 1,623 | 0.0589 | 0.06473 | 0.0958 | 2.8459 |
| 0.75 | 2,748 | 114 | 2,526 | 0.0601 | 0.06615 | 0.1056 | 2.8140 |
| 1.00 | 3,664 | 191 | 3,356 | 0.0693 | 0.07560 | 0.0987 | 2.7876 |

> ## **[Q-3]'s frozen direction constraint HOLDS: p₀ is monotone non-decreasing in corpus size at a fixed vocabulary. F6's headwind is confirmed by measurement rather than assumed.**

## The fixed-pool repair is what made this measurable

`build_pool()` keeps names in ≥20 training decks, so at 0.25× a floating pool would have scored recall@10 against **667** candidates instead of 3,356 — a fifth of the field, a mechanically easier task. p₀ would very likely have come out *decreasing* in k, and **[Q-3]'s own monotone constraint would have read as falsified by what is purely an artifact of the vocabulary rule.** The repair was registered before any p₀ existed, which is the only point at which registering it is worth anything.

## The 1.00× comparability check — and why it was worth running

The 1.00× point is not retrained by the script: it reuses `pilot_arm2_v1.json`. Its p₀ step (+15.3%) exceeds the 0.50→0.75 step (+2.0%) while its *loss* improvement is smaller — backwards for a saturating curve. **A p₀ produced in one run context, serving as a point on a curve measured in another, is A4's regime mismatch one level down**, and the script asserted only that the checkpoint matched, never that the training path was equivalent.

Retrained under the script's own path, 60 epochs:

```
retrained   p0 0.06932006633499171  p0_ucl 0.07560243368820892  icc 0.0986686729479048  loss 2.787617932286179
registered  p0 0.06932006633499171  p0_ucl 0.07560243368820892  icc 0.0986686729479048  loss 2.787617932286179
```

**Bit-for-bit identical.** Training is fully deterministic under seed 42 — the reproducibility claim in `pilot_findings_v1.md` extended to a second, independently written driver. The point is on the same footing and **no refit is required.**

## What that verdict costs: the non-smoothness is real

Because the anchor checks out, the curve's irregularity cannot be blamed on mixed contexts. **The OLS elasticity p₀ ∝ k^0.190 hides segment slopes spanning an order of magnitude:**

| segment | ×p₀ | slope |
|---|---|---|
| 916 → 1,832 | 1.139 | 0.188 |
| 1,832 → 2,748 | 1.020 | **0.050** |
| 2,748 → 3,664 | 1.153 | **0.495** |

A 10× spread across three segments, **with the steepest segment last — there is no sign of saturation in the observed range.** Two consequences, both against convenience:

1. **[Q-3]'s elasticity is poorly determined by four points.** The single OLS figure should not be carried into Step 2 as though it were precise; the frontier's [Q-3] sensitivity row must sweep at least the observed segment range.
2. **The registered extrapolation caveat is doing more work than anticipated.** [Q-3] was frozen with *"fitted below 1×, extrapolated above; heavy-tail composition may bend the curve upward past 1×."* A curve whose final and steepest segment is its last measured one gives that caveat live support, and a steeper headwind above 1× is **EMPTY-ward**.

**Limitation, stated because nothing in the design bounds it:** one seed per fraction, so there is **no variance estimate on any p₀ point**. The segment-slope spread cannot be decomposed into curve shape versus training noise without replicates, and none were run. Any Step-2 use of this curve inherits that.

## [Q-1] — measured as the channel proxy, and it has a mechanism

Per Amendment 3, [Q-1] is the **shape of the ≥20-deck qualification channel** applied to the 357's members under the [P-16] rule, **anchored at 191, not 357.** The curve is 1 → 53 → 114 → 191.

**The mechanism is exact, and it is better than a fitted exponent: a pair qualifies only if BOTH members clear the threshold, so qualifying pairs go as the square of the vocabulary.**

| k | vocab | (vocab/3356)² × 191 | observed |
|---|---|---|---|
| 916 | 667 | 7.5 | 1 |
| 1,832 | 1,623 | 44.7 | 53 |
| 2,748 | 2,526 | 108.2 | 114 |
| 3,664 | 3,356 | 191.0 | 191 |

The square law fits the three usable points within ~15% and exactly at the anchor. Decomposed: **vocab ∝ k^1.17, pairs ∝ vocab² ∝ k^1.85** over the upper range. The k=916 point is a threshold artifact (a single pair; segment slope 5.73) and must not enter any fit.

**This is the first quantity in the whole exercise pointing away from EMPTY** — qualifying pairs grow substantially faster than deck count, because the squaring amplifies vocabulary growth.

**A structural input for [Q-2], not a filling of it.** [Q-2]'s permitted source is *"structural argument from the frozen taxonomy (the union is finite)"*. The square law supplies the shape of that argument: **the cap on qualifying pairs is inherited from vocabulary saturation, squared** — the card pool is finite, so vocab saturates, so pairs saturate at its square. **[Q-2] is not filled here; B§1 Step 2 owns that act, and this is an input to it.**

## Direction for the frontier — no frontier computed

Both of Step 1b's curves feed Step 2, and they point opposite ways:

- **[Q-3] EMPTY-ward:** the headwind is confirmed, and its last measured segment is its steepest, with the registered upward-bend caveat now supported rather than merely declared.
- **[Q-1] REOPENING-ward:** qualifying pairs grow as vocabulary squared, ~k^1.85, materially faster than linear.

Which dominates is exactly the race B§0.2 describes and B§1 Step 2 is registered to compute, under the joint [Q-3] × [Q-6] worst case with the empty-frontier condition checked **first**. Nothing here computes it, and the level-bridge from the 191-anchored proxy to a 357-denominated count remains deferred per Amendment 3.

## Carried forward unchanged

- ICC_deck is stable across fractions (0.0958–0.1056), so [P-21]'s clustering correction is not itself corpus-sensitive over this range.
- Cost, per Amendment 2 A5: three trainings plus evaluations, no per-fraction feature rebuild. B§1's frozen 2–3 hour estimate describes the floating-pool case that [Q-3] does not use.
- B§2 remains unfilled. [Q-1], [Q-3] and [Q-4] now have measured inputs on record; **converting inputs into filled rows is Step 2's act, not Step 1b's.**
