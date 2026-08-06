# Level 2 Device Arm — A12 verdict (RESULT)

Run 2026-08-06 under the isolated `.venv-gpu` (torch **2.6.0+cu124**, CUDA 12.4, RTX 4090) against the CPU arm's **2.6.0+cpu** — same torch version, backend only. Criterion registered at `91ea5ef` blind to both inputs; power disclosed at `343020a` (A15) before any GPU number existed. Artifacts: `level2_device_arm_v1.json`, `level2_device_verdict_v1.json`.

## Verdict

> ## **EQUIVALENT.** Per A15, read as *no device effect large enough to matter against training noise* — **not** "the arms agree."

**Condition 1 — positive controls reproduce exactly.** pool 3,356 · index 4,461 · items 9,045 · [Q-1] curve 1/53/114/191 · vocab curve 667/1,623/2,526/3,356 · incidence 346/149. All computed through byte-identical code that never touches a model, so CONTROL-FAILURE is ruled out and the comparison decides rather than voids.

**Condition 2 — per-endpoint p₀ against the CPU noise band.**

| endpoint | GPU mean [range] | CPU range | mean in range | spreads overlap | |
|---|---|---|---|---|---|
| 0.75× | 0.06396 [0.0591–0.0683] | [0.0600–0.0650] | ✓ | ✓ | PASS |
| 1.00× | 0.06620 [0.0629–0.0699] | [0.0519–0.0693] | ✓ | ✓ | PASS |

## The ICC_pair result is exact, and there is a mechanism

| readout | CPU | GPU | delta |
|---|---|---|---|
| rankable/primary | 0.197406 | 0.197406 | **0** |
| rankable/icc_upper | 0.236627 | 0.236627 | **0** |
| rankable/icc_lower | 0.188313 | 0.188313 | **0** |
| strict/primary | 0.196033 | 0.196033 | **0** |
| strict/icc_upper | 0.215787 | 0.215787 | **0** |
| strict/icc_lower | 0.103418 | 0.103418 | **0** |

**Not "close" — identically zero on all six**, on an inference-only comparison against bit-identical registered weights.

**The mechanism is the binarization, and it generalises.** A hit is `rank ≤ 10`. Device-level float differences in the score vector only change a hit if they flip a card across the rank-10 boundary, which requires a near-tie at exactly that position. **The discretisation absorbs the arithmetic difference.** So:

> **Inference-side quantities carry across devices essentially exactly; training-side quantities inherit a fresh draw.**

That is the operationally useful form of this result, and it is the same shape as A14's seed finding one level over — what varies is *which model you trained*, not *how you scored it*.

## What the test could not resolve, exactly as A15 said

**Both GPU means sit above their CPU counterparts:**

| endpoint | CPU mean | GPU mean | delta | in CPU sd units |
|---|---|---|---|---|
| 0.75× | 0.06139 | 0.06396 | +0.00257 | +1.06 |
| 1.00× | 0.06219 | 0.06620 | +0.00401 | +0.54 |

Two endpoints, both positive. That is 1-in-4 under a random sign and **nowhere near significance at n=4 per cell** — but it is a *hint* of a small systematic upward shift on GPU, and it is precisely the kind of subtle effect **A15 registered this test as unable to detect**. The registered limitation is doing real work rather than decorating the result: EQUIVALENT here means the effect is smaller than seed noise, not that it is zero.

**Recorded as a watch item, not a finding.** If future work depends on comparing a GPU-trained p₀ to a CPU-trained one at fine resolution, this needs more seeds; for the frontier's purposes it does not, because A14 already requires the bar to be carried as a seed-band far wider than 0.004.

## A13's JITTER verdict replicates independently on GPU

| | segment slope 0.75× → 1.00× |
|---|---|
| seed-42 point estimate (what A10 rested on) | **0.495** |
| CPU replicate means | 0.045 |
| GPU replicate means | 0.120 |

**Two independent devices, eight independent training runs, and neither reproduces 0.495.** A13's withdrawal of "steepening" was made on the CPU replicates alone; the GPU arm confirms it without having been designed to. Both device-level slopes sit in the flat regime alongside the 0.050 middle segment.

**Seed noise is comparable in magnitude but differently distributed** — CPU sd 0.00242 / 0.00746 at the two endpoints against GPU 0.00390 / 0.00288. Same seeds do not produce the same trajectories across devices, so replicate *spreads* are themselves noisy at n=4; neither device's spread should be quoted as *the* noise floor.

## Cost, and what it licenses

| | CPU | GPU | speedup |
|---|---|---|---|
| 0.25× training | ~140 s | 11 s | ~13× |
| 0.75× training | ~435 s | 34 s | ~13× |
| 1.00× training | ~580 s | 46–52 s | ~12× |

Ten training runs completed in roughly the wall-clock of one CPU run. **What that licenses is arm-3-lite under [Q-6]** — the architecture change with no injection point for pairwise structure, previously priced out — plus denser seed and fraction grids for [Q-3], and [Q-8]'s nested-pool sweep.

**What it does not license:** re-deriving anything already registered. The registered checkpoint, p₀ᵁᶜᴸ = 0.07560, the 530 bar, ICC_pair 0.197 and both Step 1b curves remain CPU-produced, and the CPU environment is preserved intact (`.venv-gpu` is a separate venv, gitignored, with its rebuild command recorded). **A12 licenses a faster instrument for future measurements; it does not re-open past ones.**

## Carried forward

- **Device is now a registered measurement context** alongside A4's regime. Any future p₀ compared against a CPU-produced one must carry its device, and the +0.004 watch item above is why.
- **B§2 remains unfilled.** Nothing in this result touches a Q-row; it decides what future measurements may cost, not what any measurement says — which is what made registering a mid-programme device change safe at all (A12's direction clause).
- The two named blockers stand unchanged: **Amendment 3's level-bridge** from the 191-anchored [Q-1] proxy to a 357-denominated count, and **A4's regime-consistent p₀**, which must be measured rather than inferred from Step 1's descriptive figures.
