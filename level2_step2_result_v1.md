# Level 2 Step 2 — the frontier (RESULT, PROVISIONAL: two gate items outstanding)

Run 2026-08-06 under Amendment 8's A23 design, registered before C(k) or m̄(k) was measured. Script `level2_step2_frontier.py`; artifact `level2_frontier_v1.json`. **B§0.4's empty-frontier condition was checked first, per frozen B§1, and computed rather than inherited per A21.**

## Result

> ## **B§3 TERMINAL STATE: REOPENING-CONDITION — the question becomes testable at roughly 1.7×–5.4× the current corpus (7,720–24,590 decks), with every one of twelve sweep cells crossing.**
>
> **EMPTY-FRONTIER is REFUTED.** Under the conditions *most favourable to a crossing* — which is the end A18 requires EMPTY to hold at — the ceiling meets the bar at **1.69× (7,720 decks)**.

**Provisional, and the qualifier is load-bearing:** two of A20's five gate items are undischarged, and **both push the bar up**. See "What would overturn this" below — at a regime multiplier of 1.5× the verdict degrades to **FRAGILE-FRONTIER**.

## B§0.4, computed

| | condition | value |
|---|---|---|
| bar at 1× | seed-45 p₀ᵁᶜᴸ = 0.05777 (the draw that disfavours EMPTY) | 409.4 |
| p₀ growth | k^0.045 (A13's replicate-mean segment) | slowest |
| ICC | 0.1034 (most generous ceiling) | Step 1's low end |
| **crossing** | | **1.69× — EMPTY REFUTED** |

At the opposite end — registered p₀ᵁᶜᴸ, faster p₀ growth, least generous ICC — the crossing is **5.37× (24,590 decks)** — the figure a collection budget anchors on. Both ends cross, so the outcome is REOPENING-CONDITION rather than FRAGILE-FRONTIER *as computed*.

## [Q-2] is now MEASURED, not declared

**92 of the 357 qualifying pairs never co-occur in any deck, corpus-wide.** So the cluster cap is **C_max = 265**, not 357, and the asymptotic ceiling is **265 / 0.1974 = 1,342**.

That is exactly the structural argument [Q-2]'s permitted source asks for — *"structural argument from the frozen taxonomy (the union is finite)"* — obtained by measurement rather than assertion. It also sharpens F1: of the 208 pairs absent from the holdout at 1×, **92 are absent by construction and can never be recovered by any corpus growth**; only 116 are recoverable.

## Why the model is mechanistic, and which way it errs

Each qualifying pair carries a per-deck appearance rate estimated on the full corpus; then `C(H) = Σ[1−(1−p_i)^H]` and `I(H) = H·Σp_i`. This recovers holdout-absent pairs that a curve fitted to observed clusters cannot, and it yields C_max directly.

**It under-predicts at the control point**, because independence ignores deck-composition heterogeneity — the EMPTY-ward direction.

**But the control point initially passed by CANCELLATION, and that is the correction of record (Amendment 9 A24).** The ceiling was denominated *pre*-[Q-7].6-exclusion (346/149 → n_eff 274) while the *scored* set is 324/136 → 254.5. The model's ~7% under-prediction and the denomination's ~9% over-count nearly cancelled at 1×, so a control designed to catch this passed for the wrong reason. **A control that passes by cancellation has verified nothing.** The ceiling is now denominated in units actually scored — F1's own rule applied to the frontier — and the effect is far larger than a linear reading suggests: **the hard end moved +32% (4.08× → 5.37×), because near the crossing the ceiling is flat relative to the bar.**

## What would overturn this — the two outstanding gate items, priced

**Gate item 2 — A4's regime-consistent p₀, unmeasured.** The bar descends from a p₀ measured under [P-18]'s curriculum; the certified items use whole-deck context. Sweeping a bar multiplier:

| bar × | bar@1× | crossing, easy end | crossing, hard end | verdict |
|---|---|---|---|---|
| 1.00 | 498 | 1.69× | 5.37× | REOPENING-CONDITION |
| 1.25 | 591 | 2.07× | NONE | FRAGILE-FRONTIER |
| **1.50** | 685 | 2.50× | **NONE** | **FRAGILE-FRONTIER** |
| 1.70 | 759 | 2.87× | NONE | FRAGILE-FRONTIER |
| 2.00 | 871 | 3.47× | NONE | FRAGILE-FRONTIER |

**At a multiplier of 1.5 the hard end stops crossing and the verdict degrades to FRAGILE-FRONTIER** — which per B§3 *may not anchor a collection budget on its own*. The consolidated review's estimate of ~1.7× sits inside that region. **A4's measurement is therefore not housekeeping; it is the single measurement that decides which terminal state this registration lands in**, and it is now priced rather than merely named.

**Gate item 4 — A16's run-level variance component, not folded in.** The registered n_min is item-denominated. Adding the run-level contrast noise:

| seeds/arm | bar × | bar@1× |
|---|---|---|
| 1 | 1.273 | 633 |
| 2 | 1.136 | 565 |
| **4** | **1.068** | **532** |
| 8 | 1.034 | 515 |

**A17's multi-seed default is what makes item 4 cheap** — 27% bar inflation at one seed, **7% at four**. The 4-seed row stays well inside the region where both ends cross. So item 4 is bounded rather than discharged, and under A17's own default it does not threaten the verdict.

**The two interact multiplicatively.** A regime multiplier of 1.25 with single-seed arms is 1.25 × 1.273 = 1.59 — already past the FRAGILE threshold. **With 4-seed arms the same regime multiplier gives 1.33, which still crosses at both ends.** That is the concrete argument for A17's default, and it was not visible before the two were priced together.

## Caveats carried

- **ICC was measured at m̄ = 2.38**; the extrapolation runs to m̄ of 10–80. Its behaviour there is **unmeasured** (A21's registered caveat), and the 1,342 asymptote inherits that risk entirely.
- The ceiling saturates while the bar grows without bound, so the crossing is a **window, not a ray**. At the measured elasticities the window closes only at astronomically large k (≥500× even at s = 0.19), so it is not a practical constraint — but "more data always helps" is false here, and that is structural.
- Extrapolation above 1× is swept per W4 and none of the twelve cells is quotable alone.

## B§2 is NOT filled

**A20's gate is not discharged**, so filling B§2 would convert a provisional computation into a registered value under conditions the registration itself forbids. Items 1, 3 and 5 are discharged (A22's bridge; A18's exit-asymmetric consumption applied throughout; B§0.4 checked first and computed). **Items 2 and 4 are not**, and item 2 decides the terminal state.

The honest position: **the frontier is computed and points to REOPENING-CONDITION at 7,720–24,590 decks, conditional on the regime-consistent bar landing within ~1.5× of the curriculum one.** Measuring that is now the whole remaining question, and it is cheap — inference-only re-scoring of the existing bulk items under whole-deck context, on hardware A12 just licensed.
