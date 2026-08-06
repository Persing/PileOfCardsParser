# [Q-6] arm-3-lite — the discordance, MEASURED (RESULT)

Run 2026-08-06 under Amendment 12 (A33–A38), registered at `2c4ef52`/`0a5452e` before the adjacency artifact existed, before any λ was fitted and before any discordance value was computed. Script `level2_arm3_lite_run.py`; artifacts `level2_arm3_adjacency_v1.json`, `level2_arm3_lite_v1.json`. Triple per A19: **(whole_deck, CUDA, 4-seed)**.

## Result

**Denomination of `b` and `c`, stated before any number that uses them** — the symbols are not self-describing and the sign of the arm-3 effect rides on them:

> **`b` = arm-2 hit ∧ arm-3 miss — items arm 3 LOSES.**
> **`c` = arm-2 miss ∧ arm-3 hit — items arm 3 GAINS.**
> So **`c` > `b` is FAVOURABLE to arm 3**, and net effect = `(c − b)/n`.

*Verified, not asserted.* `(c − b)/n` from `discordance()` equals `p0_arm3 − p0_arm2` from `p0_readout()` — two code paths that never touch each other — to **3e-18 at every seed** on the bulk population, where both are negative.

| seed | λ (event, resource, enable) | certified p_disc | b loses / c gains | net | bulk p_disc | b loses / c gains | net |
|---|---|---|---|---|---|---|---|
| 42 | 0.4044, 0.0639, 0.0547 | 0.1605 | 10 / 42 | **+0.0988** | 0.0531 | 336 / 144 | −0.0212 |
| 43 | 0.4256, 0.0847, 0.0558 | 0.1821 | 11 / 48 | **+0.1142** | 0.0540 | 343 / 145 | −0.0219 |
| 44 | 0.4073, 0.0630, 0.0025 | 0.1420 | 11 / 35 | **+0.0741** | 0.0488 | 311 / 130 | −0.0200 |
| 45 | 0.4142, 0.0930, 0.0270 | 0.2006 | 14 / 51 | **+0.1142** | 0.0561 | 358 / 149 | −0.0231 |

> ## **certified `p_disc` = 0.17130 (sd 0.02551), UCL 0.20833. The registered expectation MISSED. A37 VERDICT: INSUFFICIENT.**

The window required **≤ 0.1075** at its generous end and **≤ 0.0926** at the conservative end A18 makes a sufficiency claim clear. The point estimate is 1.6× the generous end. **Today's corpus is not made sufficient by measuring discordance.**

**The registered expectation was `p_disc` ∈ [0.06, 0.12].** Measured 0.17130 — **43% above the top of the range. Recorded as a miss, not narrated into a hit**, on A29's precedent.

## The measurement did tighten the bar. It did not tighten it enough.

| | p_disc | bar `z²·p_disc/δ²` |
|---|---|---|
| worst-case bound in force | 0.23216 | 574.1 |
| **measured (point)** | **0.17130** | **423.6** — 26% lower |
| measured (UCL, what A37 consumes) | 0.20833 | 515.2 |

The bound was 2.51× the conservative window end; the measurement is 1.85×. **[Q-6] recovered about a quarter of the gap and needed all of it.**

*Indicative only, and heavily caveated:* at a **fixed** measured `p_disc` the ceiling reaches the bar at k = 2.17× (≈9,925 decks) under the primary ICC, 2.42× at the conservative ICC, 2.94× at the UCL. **This is not a reopening N and may not be budgeted against.** It assumes `p_disc` does **not** drift with corpus size, and **no drift model for `p_disc` is registered** — F6's headwind mechanism says p₀ rises with corpus, and p_disc is bounded by 2p₀ᵁᶜᴸ+δ, so the true curve almost certainly runs against this. The figure is recorded so the fresh registration knows roughly where to look, not so anyone can spend against it.

---

## The finding that matters more than the verdict: the item set flipped it

| population | p_disc | UCL | against the 0.0926 conservative end |
|---|---|---|---|
| **certified-pair (PRIMARY, A35.1)** | **0.17130** | **0.20833** | **INSUFFICIENT** |
| bulk [P-18] whole-deck (bridge, A35.3) | 0.05296 | 0.05794 | **would have been SUFFICIENT-TODAY** |

**The two populations disagree by 3.23×, and they disagree across the decision boundary.** Had the bulk population been registered as primary — the live alternative, considered and rejected at registration time — **this measurement would have declared today's 4,580-deck corpus sufficient, and it would have been wrong.**

This is A35.2's reasoning vindicated by the arithmetic: `p_disc` is the discordance of *the test the frontier prices*, that test runs on certified-pair items, and **the 238.8 ceiling counts exactly those units.** Denominating the numerator in one population and the denominator in another is A4's error in a new suit — and it would have produced a false positive rather than a correction this time.

**A31 extends, and it is larger here.** A31 measured that the whole-deck regime boost does not transfer from certified pairs to bulk: expected 1.70–2.44 from certified descriptives, measured 1.2077 on bulk. Discordance shows the same non-transfer in the same direction at **3.23×** — a bigger gap than the regime effect ever showed. **Certified-pair items are not a subpopulation of bulk items that behaves like them, and that is now measured twice on two different quantities.**

---

## The residual helps where the detector says it should, and hurts elsewhere

A36.2 required `b` and `c` reported separately rather than only their sum, and that is where the mechanism shows. **Read under the denomination fixed at the top: `c` = gains, `b` = losses, so `c` > `b` favours arm 3.**

- **certified pairs: c ≫ b** (42 vs 10, 48 vs 11, 35 vs 11, 51 vs 14) — **arm 3 GAINS, net +0.1003** averaged over seeds.
- **bulk items: b ≫ c** (336 vs 144, and alike at every seed) — **arm 3 LOSES, net −0.0216.**
- **arm 3's bulk p₀ᵁᶜᴸ is *lower* than arm 2's at every seed** (0.0753 / 0.0674 / 0.0669 / 0.0647 against 0.0973 / 0.0903 / 0.0880 / 0.0891).

The adjacency term buys recall precisely on the pairs the detector certifies and pays for it on the average masked card. **λ̂ is stable across seeds and concentrated on `EDGE_EVENT`** (0.404–0.426, against 0.063–0.093 for resource and 0.003–0.056 for enable), which is the relation the certified pairs were built from.

**This may not be quoted as arm 3's effect size.** A36 registered `b` and `c` as *reported* quantities of a nuisance parameter. **No effect-size test was registered here** — no eligibility rule for it, no direction, no multiple-comparison stance — and reading one out of these numbers is exactly what A4's standing prohibition forbids for p₀. That measurement belongs to the future experiment, and pre-empting it here would be this programme's most-caught error class committed on its own result.

## The structural point, which was not visible before the measurement

**A more effective arm 3 needs a *larger* corpus, not a smaller one.** `n_min = z²·p_disc/δ²` is increasing in discordance, and discordance is what an arm that changes many rankings produces. An arm 3 that did nothing would give `p_disc → 0` and a bar of zero.

So **[Q-6]'s route to sufficiency was only ever open if arm 3 turned out to be *subtle*.** The measurement found the opposite, and the reason the corpus is insufficient is not that the signal is weak — it is that the signal is strong enough to move a lot of items. **That is a genuinely counterintuitive property of the McNemar denomination and it was not visible from the bound**, which is a function of p₀ alone and carries no information about how much arm 3 changes.

---

## Controls and cross-checks

| check | result |
|---|---|
| A12 positive controls (pool / index / items / incidences) | 3356 / 4461 / 9045 / 346-149 — reproduce exactly |
| A33 λ=0 identity, **side 1** — live `batch_residual` path, loss and ∂/∂z | delta **0.0 / 0.0 exactly** |
| A33 λ=0 identity, **side 2** — λ=0.5 must change the loss | delta 4.589e-03 over 779/1024 nonzero cells — **not inert** |
| arm-2 whole-deck p₀ᵁᶜᴸ vs A4's registered 0.091077 | **0.091160 — 0.09% apart.** The wrapper did not perturb the baseline |
| adjacency digest through `load_derived` | `a1d4d418…` OK |
| `level2_verify_inventory.py` | exit 0, before and after |
| target window | **computed** from `level2_step2_frontier` at run time, not transcribed: 0.107530 / 0.096550 / 0.092604 |

**A24's two-sided control earned its cost.** A one-sided λ=0 check would have been passed just as well by a residual wired to nothing — and every such wiring defect drives `p_disc` toward 0, which is the direction that manufactures SUFFICIENT-TODAY. The failure the control exists to catch is the failure that would have produced the answer the measurement was hoping for.

**Disclosed:** 149 of the 3,356 [P-16] pool cards carry no detector profile and contribute exactly 0 to the residual. That is a scoreability gap of F1's class, listed in the artifact rather than absorbed, and it runs SUFFICIENT-ward — a fuller adjacency could only raise discordance.

**Disclosed sensitivity, not the rule (A37):** under A16's ×1.068 four-seed run-level inflation the window would be 0.0867 / 0.0904 / 0.1007. The verdict is unchanged at either bar; A20 gate item 4's discharge cannot flip it.

## What this means operationally

- **[Q-6] is discharged and it is negative.** B§2's [Q-6] row permitted "a registered arm-3-lite staging plan that measures discordance directly"; that plan ran, and the answer is that the direct measurement does not bring the bar under today's ceiling.
- **The bound is nonetheless replaced.** Any future bar in this regime should use **0.17130 (whole_deck, CUDA, 4-seed) with its triple attached**, not 0.23216 — the measured value is the better input even though it did not clear the window, and it is 26% tighter.
- **A32's position stands and is now sharper.** A fragile frontier could not anchor a collection budget; [Q-6] was the only path that tightened the bar; it tightened it and the frontier did not cross. **Neither axis alone reopens the question at this corpus size.**
- **Per A38 nothing here re-scores Level 1, re-opens B§3's terminal state, or signs the parent's §4. B§2 remains unfilled** — filling it is the fresh registration's act (A32), and that holds under INSUFFICIENT exactly as it would have under SUFFICIENT-TODAY.

## Transferable rules this run earned

1. **When a rate and a count are compared, measure the rate on the population the count denominates.** The 3.23× certified/bulk gap crossed the decision boundary; the convenient population would have given the wrong answer with a tighter confidence interval attached to it.
2. **A control must be able to fail in the direction that would flatter you.** Side 2 of the λ=0 check exists because every wiring defect in a residual pushes discordance to zero.
3. **Check whether your nuisance parameter is increasing in the effect you hope to find.** `n_min ∝ p_disc` means a stronger arm 3 raises its own bar — so this route was conditional on the treatment being weak, which nobody stated until the number arrived.
