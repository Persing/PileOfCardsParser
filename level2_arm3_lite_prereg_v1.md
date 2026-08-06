# Level 2 — Amendment 12: arm-3-lite's measurement design ([Q-6])

**Status:** REGISTERED. Frozen before the adjacency artifact exists, before any λ has been fitted, and before any discordance value has been computed. Its commit precedes the commit carrying any arm-3-lite output.

**Parent chain:** `level2_inventory_and_frontier_v1.md` rev. 3 (Part A final, B§0/B§1 frozen) → `level2_prereg_addendum_v1.md` ([Q-7]/[Q-8], Amendments 1–11 = A1–A32). This document continues that numbering as **Amendment 12 (A33–A38)**.

**It changes no B§0 constraint, no B§1 step, no B§2 permitted/forbidden row and no B§3 terminal state, and it fills no Q-row.** The parent's frozen B§0–B§1 span is pinned by sha256 `f2c86b63…` and asserted on every run of `level2_verify_inventory.py`; if this amendment had altered it, that check would fail.

---

## Why this document exists

A32 recorded the operational consequence of the FRAGILE-FRONTIER terminal state: per B§3 a fragile frontier may not anchor a collection budget, so **collecting decks is not by itself a route to reopening**, and **[Q-6]'s arm-3-lite — measuring discordance directly rather than bounding it — is the only path that tightens the bar.** B§2's [Q-6] row permits exactly two things: the Level-1 worst-case bound carried forward, or *"a registered arm-3-lite staging plan that measures discordance directly on a cheap variant."* It forbids *"a tighter bound asserted without the measurement that justifies it."*

This is the registration that row requires. **Every decision below is made before the measurement exists**, which is the only condition under which the resulting `p_disc` can be quoted at all.

**What is at stake.** The bound now in force is `p_disc ≤ 2·p₀ᵁᶜᴸ + δ = 2(0.09108) + 0.05 = 0.2322`, built from A4's measured whole-deck p₀ᵁᶜᴸ. The window a direct measurement must beat, computed at k = 1 from `level2_step2_frontier.py` with the A24 exclusion haircut applied, is `ceiling_n_eff / (z²/δ²)` with `z²/δ² = 2473.0229`:

| ICC assumption | ceiling n_eff at k=1 | crosses if measured p_disc ≤ |
|---|---|---|
| low (0.103418) | 265.9 | 0.1075 |
| **primary (0.197406)** | **238.8** | **0.0965** |
| high (0.236627) | 229.0 | **0.0926** |

**The window sits 2.3–2.6× below the bound, and that gap is exactly the headroom a measurement can recover.** If measured discordance lands below it, **today's 4,580-deck corpus is already sufficient and no collection is needed at all.** That is the whole reason to build this.

---

## A33 — the injection point, and why it is a wrapper rather than an edit

`Recommender` is a two-tower model: the deck collapses to a single vector `z` **before any candidate is seen**, and `scores = pool_tab @ z` carries no term depending jointly on (individual context card, candidate). Arm 3's pairwise signal cannot be expressed inside that form. Arm 2 was only a wider `d_struct`, which `CardTower` reads generically; **this is the difference memory records as "arm 3 needs architecture."**

*Registered — the lite resolution injects at SCORING time:*

```
s(c) = z·e_c  +  Σ_k λ_k · mean_{x ∈ context} A_k[x, c]
```

1. `A_k` is the frozen detector adjacency over the [P-16] pool, one relation per edge kind (`EDGE_EVENT`, `EDGE_RESOURCE`, `EDGE_ENABLE`), loaded through `gate_artifacts.load_derived` and never re-derived from its recipe (`gates_registration_v1.md` §1).
2. `λ` is a vector of **three** parameters and is the only new degree of freedom in the model.
3. **`model.py`, `data.py` and `loss.py` are imported BYTE-IDENTICAL.** The CPU baseline's bit-for-bit reproduction was established against those bytes and is a registered asset. All new behaviour lives in a driver, exactly as `level2_device_arm.py` established for CUDA.
4. The term is a **residual added to the logits**, so **arm 2 is exactly arm 3 with λ = 0.** The arms are therefore paired *by construction*, and §7's lesson — pairing is this system's single highest-leverage design move, now four wins deep — applies without having to be arranged.

*Registered control, not a hope:* the claim in (4) is **asserted at runtime**. On a fixed batch, `info_nce_with_residual(…, λ=0)` must equal the unmodified `info_nce_in_batch(…)` to float tolerance. A mismatch is **CONTROL-FAILURE in A12's sense — it VOIDS the comparison rather than deciding it**, and the driver exits without producing a number. A24's lesson is the reason this is an assertion: *a control that passes by cancellation has verified nothing*, and the only defence is a control that cannot pass for the wrong reason.

*Cards outside the adjacency contribute exactly 0.* Of the 3,356 [P-16] pool cards, those without a detector profile, plus every commander below the [P-16] floor holding an index row, have no adjacency row. **Their count is recorded in the artifact and disclosed in the result** — that is a scoreability gap of exactly F1's class, and F1's rule requires it reported rather than absorbed.

### A33.1 — `A_k`'s two remaining free parameters, closed before the artifact exists

A33 fixed the *form* of the residual and the *number* of λ's. It left two properties of `A_k` open, and both determine the outcome. **[P-15]'s situation for a fifth time** — closed the same way, before anything is built.

1. **Directionality: the artifact stores the DIRECTED relation; the wrapper reads its SYMMETRIC CLOSURE.** `A_k[x, c] = 1` iff an edge of kind k exists between x and c **in either direction**.

   *Why symmetric, and it is not a preference.* A qualifying pair is unordered — `gate6_eligibility_v1.json` stores `tuple(sorted(p))`, and [Q-7].3 masks **both** members. At scoring time the masked card is as often the producer as the consumer, so a directed-only `A_k[context → candidate]` would score **half of every certified pair at exactly zero by construction**. That is a defect, not a design choice, and it would have depressed `p_disc` toward SUFFICIENT-TODAY — the REOPENING-ward direction — for a reason having nothing to do with the question.

   *Why the artifact keeps the directed form anyway.* Symmetrization is lossy, and a future design taking six relations (producer-side and consumer-side separately) must not have to rebuild the artifact. **The artifact is the measurement; the symmetrization is the wrapper's registered reading of it**, and the two are kept separable so the second is auditable against the first.

2. **Multiplicity: `A_k` is BINARY — presence, not edge count.** `detect` returns one `Edge` per satisfied (event, kind) route, so a pair sharing several event routes carries several edges. Summing them would let a card with many parallel routes dominate the residual on multiplicity alone, which is a property of the detector's event vocabulary rather than of how strongly two cards interact. **Presence is what "these two cards interact" means**, and it is the reading the certified-pair population itself was built under.

*Direction of both choices:* symmetrization **raises** the residual's coverage and therefore, if anything, raises `p_disc` — INSUFFICIENT-ward. Binarization **lowers** the residual's dynamic range — SUFFICIENT-ward. They oppose, neither was selected for its effect, and both are recorded here so the pair can be audited rather than taken on trust.

*Registered as a reported quantity, not an input:* the artifact's edge-kind counts, its edge-bearing pair count, and its on-disk size.

---

## A34 — λ's fitting procedure: permitted and forbidden sources

**A λ tuned on the discordance it feeds would be the tightest possible instance of the class this programme keeps catching.** §6.1 requires the procedure be registered before it runs.

*Value.* λ is an `nn.Parameter` of shape (3,), **initialized at exactly 0**, added to the in-batch InfoNCE logits, and fitted by the **same AdamW, the same 60 epochs, the same batch size, the same temperature and the same 3,664 training decks** as arm 2. It is a trained weight, not a configured constant.

*Permitted basis:* gradient descent on the frozen training split, from a zero init, under hyperparameters carried over unchanged from `pilot_train_arm2.py`. Nothing else.

*Forbidden basis:* any λ fixed, tuned, grid-searched, early-stopped or filtered after seeing holdout hits or any discordance quantity; any seed subset chosen after seeing its λ̂; any selection on training loss (A14: 0.5% loss difference for a 33% p₀ difference — **runs may not be screened on convergence quality, and this rule has already been needed once**).

*Why a learned parameter rather than a registered constant.* **No human ever selects a value, so the forbidden source is unreachable by construction rather than by promise** — the same move `gate_artifacts.py` made when it put verification inside the access path. A fitted-then-declared constant would be defensible only on trust; this is defensible on mechanism.

*Aggregation over context registered a priori:* the **mean over context cards, not the sum.** A sum makes the residual scale with deck size, which under A1's whole-deck regime would confound context length with adjacency density and make the term a proxy for deck size. The choice is registered here because it is free, it is consequential, and it would otherwise be made silently at implementation time — [P-15]'s situation for a fourth time.

*Reported, never consumed as an input:* λ̂ per seed, with its across-seed spread.

---

## A35 — the item set, and the bridge

*Registered:*

1. **PRIMARY population: the certified-pair incidences.** Built by `level2_step1_icc_pair.build_incidences` under [Q-7].2 — 346 incidences over 149 pair clusters, of which [Q-7].6's eligibility exclusions leave **324 items over 136 clusters** at 1×. One item per incidence under **[Q-7].4 `primary` × A2 `rankable`**; the remaining five readouts are reported free, as sensitivity, and none is chosen after the fact.
2. **Why this population and not the bulk one.** `p_disc` is the discordance rate of *the test the frontier prices*, and that test runs on certified-pair items. **The 238.8 ceiling counts exactly these units.** Denominating the numerator in one population and the denominator in another is A4's error in a new suit, and A4 cost an amendment.
3. **BRIDGE: the frozen [P-18] bulk items** (9,045) scored under `whole_deck` context — A4's exact population and regime. **Reported alongside, and explicitly NOT the decision input.** A19 requires an explicit bridge for any cross-context comparison rather than an assumption of comparability; this is that bridge, and it costs one extra scoring pass.
4. **Context regime: `whole_deck` throughout**, per §6.4 — A1's regime, which the certified-pair items carry by construction and which A4 measured the bulk items under. **Not `P18_curriculum`.**
5. **Triple per A19, attached to every quoted figure:** `(whole_deck, CUDA, 4-seed)`.

*Standing prohibition carried forward:* A4's rule that Step 1's descriptive 0.118–0.169 may **not** be used as a p₀ — unclustered, computed on the certified-pair set, and not measured for this purpose — applies here unchanged.

*A live question this design answers as a by-product:* A31 measured that the whole-deck regime boost **does not transfer from certified pairs to bulk**. Whether discordance behaves the same way is unmeasured, and the bridge measures it. That is a result about the mechanism, not merely a check.

---

## A36 — the estimator

*Registered:*

1. **`p_disc = (b + c) / n`**, over the paired per-item hit indicators, where `b` = arm-2 hit ∧ arm-3 miss and `c` = arm-2 miss ∧ arm-3 hit. This is the McNemar discordant count, which is what `n_min = z²·p_disc/δ²` is denominated in.
2. **`b` and `c` are reported separately, never only their sum.** Their imbalance is the direction of the arm-3 effect and is free information; collapsing it discards the one quantity that says whether the adjacency helps or hurts.
3. **Interval:** [P-21]'s machinery applied to the **discordance indicator** rather than the hit indicator — `icc_one_way` from `pilot_eval_arm2.py`, unmodified, clustered on the **pair** for the primary population (on the **deck** for the bridge), `deff = 1 + (m̄ − 1)·icc` taking the estimator's own m̄, and `wilson_upper` at `n_eff = N/deff`.
4. **Across seeds:** the reported statistic is the **mean of per-seed `p_disc`** with its across-seed sd — A16's run-level variance component, made visible rather than folded away.
5. **Seed policy: four seeds (42–45) at 1.00×**, per A17's default.
6. **Pairing (A28.3, §6.3):** the primary contrast is **two trainings per seed** — arm 2 at λ ≡ 0 and arm 3 at λ learned, same seed, same items. **This is the discordance the future experiment actually faces, training variance included.**

*Registered decomposition, reported alongside:* the **same-weights** variant — one arm-3 model per seed, scored at λ = λ̂ and at λ = 0 — isolating the λ-only discordance from the training-variance discordance, exactly as A12 decomposed the device effect into inference-only and training+inference halves.

*Direction, stated because it is the reason the same-weights variant is NOT primary:* same-weights pairing strips training variance out of the discordance and therefore **understates `p_disc`**, which is the REOPENING-ward direction — it would bias the measurement toward "today's corpus suffices." **The tighter estimator is the one that flatters the claim, so it is the one that may not decide it.**

---

## A37 — the decision rule and the three named outcomes

**All three are named before any number exists.** Each carries a non-narration rule, per house convention.

- **SUFFICIENT-TODAY** — the mean `p_disc`'s clustered upper confidence limit is **≤ 0.0926**. Per A18, **both** intervals in play are consumed against the claim: the ICC band takes its conservative end (0.236627, the smallest ceiling), and `p_disc` takes the upper end of its own sampling error. A sufficiency claim that consumed either favourably would prove whatever was wanted. *May not be narrated as a verdict on the sub-goal, nor as a reopening — it states that the corpus axis is no longer the binding constraint, and nothing more.*
- **INSUFFICIENT** — the point estimate exceeds **0.1075**, the generous end. The bound stands, [Q-6] supplies no tightening, and A32's operational consequence is unchanged. *May not be narrated as evidence that arm 3 does not work; discordance is a nuisance parameter, not an effect size.*
- **INDETERMINATE** — the point estimate falls inside the window but its UCL does not clear 0.0926.

**INDETERMINATE is named now precisely because it is likely.** The primary population carries n_eff ≈ 254 on the hit indicator, so at a point estimate near 0.09 the UCL will sit near 0.12 and will not clear. **This is the honest small-population outcome and it is registered in advance so that it cannot later be narrated as a near-win** — which is exactly what a result reported only as a point estimate against a threshold would permit. It is a limit of the population, not a failure of the design, and it is the same shape as F1's finding about the ceiling.

*Registered expectation, on record before the run:* **`p_disc` ∈ [0.06, 0.12]**, from the architectural expectation that arm 3 touches ~2.4% of pairs. **The window sits inside that range**, which is why the measurement is worth building and why it is decisive in the point-estimate sense either way. *The expectation is not revised once the number exists* — A6's validity-versus-license rule.

*Disclosed sensitivity, explicitly NOT the rule:* A20 gate item 4 (A16's mixed power model) remains **bounded, not discharged**, and it inflates the bar by ×1.068 at four seeds. Under that inflation the window would tighten to **0.0867 / 0.0904 / 0.1007**. **The decision rule uses the window as written above**, because item 4 is undischarged and the frontier arithmetic this must match is item-denominated. The inflated figures are reported so the outstanding gate item is visible *in* the verdict rather than behind it, and so that a future discharge of item 4 can re-read this measurement without re-running it.

*Watch the units (A25/A30's lesson, which cost a cycle):* the quantities above are **`p_disc` values, not bar multipliers and not p₀ᵁᶜᴸ multipliers.** δ damps between them. A25 was numerically wrong for a full cycle by conflating exactly these, and the conversion is written out in the table above so no reader has to re-derive it.

---

## A38 — verdict protection

**Nothing in this amendment re-scores Level 1, re-opens B§3's terminal state, or signs the parent's §4.**

- The Level-1 negative held at both ends of the 149–346 band; no value produced here can touch it.
- B§3's FRAGILE-FRONTIER stands as recorded in `level2_a4_result_v1.md`. [Q-6] supplies a **tighter bar for a future registration** — it does not re-run the frontier and does not restate the terminal state.
- **B§2 remains unfilled.** Filling it is the fresh registration's act (A32), not this one's, and that holds whichever of A37's three outcomes obtains.
- `fresh_concentration_criterion_v1.md` §4 remains unsigned and undischarged on its retargeted object.

---

## Direction audit — the set does not point one way

| decision | choice | direction |
|---|---|---|
| A33.1 symmetric closure of `A_k` | a directed reading would zero half of every certified pair | favours INSUFFICIENT |
| A33.1 binary `A_k` | multiplicity is detector vocabulary, not interaction strength | favours SUFFICIENT-TODAY |
| A34 λ learned from zero init | no human selects a value | **removes the direction** |
| A34 mean-over-context aggregation | prevents deck size proxying for adjacency | **neutral** |
| A35 primary = certified-pair items | matches the ceiling's denomination | **neutral**; the bulk alternative would have been REOPENING-ward |
| A35 bridge reported, not consumed | discloses the certified/bulk gap | **neutral** |
| A36 two-trainings pairing primary | includes training variance | favours INSUFFICIENT — **the required other side** |
| A36 same-weights as decomposition only | the flattering estimator does not decide | favours INSUFFICIENT |
| A37 UCL, not the point estimate | both intervals consumed against the claim | favours INSUFFICIENT |
| A37 window as written, ×1.068 disclosed | the easier bar is the one in force | favours SUFFICIENT-TODAY |
| A37 INDETERMINATE named in advance | a near-miss cannot be narrated as a win | **removes the direction** |

Five rows favour INSUFFICIENT, two favour SUFFICIENT-TODAY, two are neutral and two remove the choice entirely. **Both rows favouring the outcome this measurement exists to reach are disclosed with their arithmetic and each is opposed by a row that was fixed the other way** — A33.1's two choices oppose each other by construction, and A37's easier bar is the one A20 gate item 4 leaves in force rather than one selected here. A set assembled to reach a preferred answer would not look like this.

---

## AMENDMENT 13 — the result, and three consequences that outlive it

**Written after the measurement, and labelled as such.** A33–A38 and A33.1 above were frozen before it; nothing in this section revises them. Full record: `level2_arm3_lite_result_v1.md`, artifact `level2_arm3_lite_v1.json`.

### A39 — [Q-6] measured: p_disc = 0.17130, expectation MISSED, verdict INSUFFICIENT

Certified-pair `p_disc` = **0.17130** (sd 0.02551), UCL **0.20833**, against a window of 0.1075 (generous) / 0.0926 (A18-conservative). **The point estimate is 1.6× the generous end.**

**The registered expectation `p_disc` ∈ [0.06, 0.12] MISSED** — 43% above the top of the range. Recorded as a miss, on A29's precedent.

*Registered consequence, and it is a value future work must use:* **the worst-case bound 0.23216 is REPLACED by the measured 0.17130**, carrying its triple `(whole_deck, CUDA, 4-seed)`. The bar falls from 574.1 to 423.6 — **26% tighter, and it needed all of it.** A bar built in this regime that still quotes `2·p₀ᵁᶜᴸ + δ` is now quoting a superseded bound.

*Standing prohibition, new:* **the indicative crossings computed at a fixed measured `p_disc` (2.17× primary, 2.94× at the UCL) may NOT anchor a collection budget.** No drift model for `p_disc` is registered, and F6's headwind mechanism runs against them. They are a direction to look, not a number to spend against.

### A40 — the item-set choice flipped the verdict, and the convenient population was the wrong one

| population | p_disc | UCL | verdict it would have produced |
|---|---|---|---|
| **certified-pair (A35.1 primary)** | 0.17130 | 0.20833 | **INSUFFICIENT** |
| bulk [P-18] whole-deck (A35.3 bridge) | 0.05296 | 0.05794 | SUFFICIENT-TODAY |

**They disagree by 3.23× and they disagree across the decision boundary.** The bulk population was a live alternative at registration and was rejected on A35.2's reasoning — that `p_disc` is the discordance of the test the frontier prices, and the ceiling counts certified-pair units. **Had it been chosen, this measurement would have declared today's corpus sufficient with a tighter confidence interval attached to the wrong number.**

*Registered, general:* **when a rate and a count are compared, the rate is measured on the population the count denominates.** This is A4's regime lesson at the level of the *population* rather than the *context regime*, and it is the second time the same shape has cost a decision. **Cited hereafter rather than re-derived**, on A18's precedent for retiring a class once three instances exist.

*And A31 extends:* the regime boost's certified-to-bulk non-transfer measured 1.21 against 1.70–2.44 expected; discordance shows the same non-transfer at **3.23×**. **Certified-pair items are not a subpopulation of bulk items that behaves like them — now measured twice, on two different quantities.** Any future quantity measured on bulk and applied to certified pairs needs its own bridge, not an appeal to these two.

### A41 — n_min is INCREASING in the effect, so the measurement route was conditional on the treatment being weak

`n_min = z²·p_disc/δ²`, and `p_disc` is what an arm that changes many rankings produces. An arm 3 that did nothing would give `p_disc → 0` and a bar of zero.

**So [Q-6]'s route to sufficiency was only ever open if arm 3 turned out to be subtle**, and nobody stated that until the number arrived. The corpus is insufficient **not because the signal is weak but because it is strong enough to move a lot of items** — visible in A36.2's separately-reported `b`/`c` (on certified pairs c ≫ b at every seed; on bulk b ≫ c), and invisible from the bound, which is a function of p₀ alone and carries no information about how much arm 3 changes.

*Registered requirement:* **any future proposal to reopen a question by measuring a nuisance parameter must first state whether that parameter is increasing in the effect being sought.** Where it is, the measurement is a bet against the treatment working, and that has to be on record before it runs rather than discovered in the result.

*Not quotable:* the `b`/`c` imbalance is descriptive. **No effect-size test was registered here** — no eligibility rule, no direction, no multiple-comparison stance — and reading one out is exactly what A4's standing prohibition forbids for p₀. That measurement belongs to the future experiment.

### A42 — the two-sided control caught nothing, and is the reason that is worth stating

A33's λ=0 identity passed at **0.0 / 0.0 exactly** on side 1, and side 2 confirmed the residual was live (4.589e-03 over 779/1024 cells). **A24's rule is why side 2 exists:** a one-sided check is satisfied just as well by a residual wired to a disconnected tensor or an all-zero `A_k`, and **every such defect drives `p_disc` toward 0 — the direction that manufactures SUFFICIENT-TODAY.** The failure the control exists to catch is the failure that would have produced the answer the measurement was hoping for.

*Recorded because a control that passes is normally invisible:* it was cheap, it was written before the run, and it is the only reason the 0.0/0.0 identity is evidence rather than an assumption.

---

## AMENDMENT 14 — the missed prediction has a mechanism, and it is the house error class

**Post-measurement, labelled as such.** Diagnosis contributed by the Level-1 reviewer, who authored the prediction it convicts.

### A43 — the 0.06–0.12 window was priced on one population and consumed on another

A37's registered expectation was derived from **arm-wide edge sparsity** — "arm 3 touches ~2.4% of pairs." That reasoning describes the **bulk** population. It was then applied to a measurement whose primary population is **certified-pair items — precisely the contexts where edges fire by construction** (r ≈ 42% caught; boosted candidates are dense exactly there).

**The bulk measurement confirms the diagnosis rather than merely permitting it.** Bulk `p_disc` = **0.05296**, and the registered window was [0.06, 0.12]. The prediction lands essentially *at* the bottom of its own range on the population its reasoning actually described, and misses by 43% on the population it was consumed against.

**So the prediction was not wrong about the mechanism. It was wrong about which population the mechanism was being measured on** — a rate from one population applied to another, which is A40's rule, and A4's before it, in the *prediction* rather than in the computation.

*Registered consequence:* **A40's rule extends from measurements to predictions.** Any registered expectation states the population its reasoning was priced on, and that population must be the one the decision rule consumes it against — or the bridge between them is registered alongside. **A37 stated the expectation and its basis but never stated its population**, which is the gap this closes. The instance is recorded against its author, per the correction record's source-neutrality (rev. 4).

*And it strengthens A40 rather than sitting beside it.* The certified/bulk gap is now visible in three places on this one run — the regime multiplier (A31, 1.21 vs 1.70–2.44), the discordance itself (A40, 3.23×), and the prediction that straddled them (A43). **The tail-concentration structure is not a property of any one quantity; it is a property of the population split**, and anything measured across that split needs its bridge stated in advance.

---

## AMENDMENT 15 — the denomination, the estimation inputs, and the drift gap

**Post-measurement, labelled as such.**

### A44 — `b` and `c` carry their denomination, and the sign is FAVOURABLE

The A36.2 counts shipped as a bare `b / c` column. **The symbols are not self-describing and the sign of the arm-3 effect rides on them**, which is the (value, denomination) failure this programme registered against. Fixed in the result document, and fixed here:

> **`b` = arm-2 hit ∧ arm-3 miss — items arm 3 LOSES. `c` = arm-2 miss ∧ arm-3 hit — items arm 3 GAINS. `c` > `b` favours arm 3.**

*Verified rather than asserted,* because a convention read off its own docstring is not evidence: `(c − b)/n` from `discordance()` equals `p0_arm3 − p0_arm2` from `p0_readout()` — code paths with no shared state — **to 3e-18 at every seed**, on the bulk population where both are negative.

**Measured net effect, descriptive:** certified **+0.1003** (arm 3 gains), bulk **−0.0216** (arm 3 loses). *This remains non-quotable as an effect size* (A41's closing clause): the direction is now observed, so a fresh *test* of sign is post-hoc and forbidden.

### A45 — the discordance indicator is UNCLUSTERED, and that is a different n_eff

`icc_one_way` on the **discordance** indicator returns **0.0034, 0.0000, 0.0000, 0.0000** across the four seeds, giving **n_eff = 323.6 of 324 items** — against **254.5** for the *hit* indicator at the same readout (Step 1, `rankable/primary`).

**Whether arm 3 flips an item is essentially not a property of which pair it is**, where whether arm 2 hits it strongly is (ICC_pair 0.1974). Two indicators on the same items, two different clusterings.

*Registered:* **the frontier comparison is unaffected** — the ceiling is denominated on the hit-indicator clustering by construction, and A37's rule consumed it correctly. But **any future estimation on these paired records takes the discordance-indicator n_eff, not Step 1's**, and quoting 254.5 there would understate precision. Recorded now because it is the kind of cross-indicator substitution that reads as harmless and is not.

### A46 — the replacement bar travels as a BAND, and it has NO drift model

*Two constraints on A39's replacement value, both registered before any fresh registration consumes it:*

1. **The bar is a band, consumed exit-asymmetrically per A18** — **423.6 (point) / 515.2 (UCL)**, carrying its triple `(whole_deck, CUDA, 4-seed)`. A39 quoted the point estimate; a named N must clear the UCL end. **The band travels with the value or the value does not travel.**
2. **`p_disc` has no drift model, and F6's does not transfer.** F6 is a mechanism for **p₀** rising with corpus size; `p_disc` is bounded by `2·p₀ᵁᶜᴸ + δ` but is no longer *equal* to that bound, so nothing measured about p₀'s drift constrains discordance's. **Whether discordance grows or shrinks with corpus is UNMEASURED and is the binding unknown on any forward projection.**

*It is also measurable by machinery that already exists* — the sub-corpus pairing of `level2_step1b_subsample.py` that produced [Q-1] and [Q-3], applied to `p_disc` at the registered fractions. **Named here as the obvious next measurement, and NOT registered:** it needs its own permitted/forbidden sources, and this document does not supply them.

*Direction:* unknown, and that is the point. The measured bar sits below the registered one, which points REOPENING-ward; a drift model could move it either way, and **no forward projection may be quoted until one exists.**

---

## AMENDMENT 16 — λ̂'s provenance, audited, and what it does and does not license

**Post-measurement, labelled as such.** Written because the estimation path is gated on this fact and the document that takes that path will cite it.

### A47 — the fit/eval separation holds on every channel, audited rather than asserted

**λ̂ is fitted disjointly from every item it is evaluated on.** Six channels, each checked in code rather than argued from design intent:

| channel | finding |
|---|---|
| deck split | train 3,664 / holdout 916, **deck_id overlap = 0**, `assert_split_matches` against gate6 |
| λ's fit set | `build_training_decks(train)` → **3,658 decks, all training-side** |
| bulk eval items | span **911 decks, none in training** |
| certified eval incidences | span **154 decks, none in training** |
| [P-16] pool | names in ≥20 **training** decks — training-derived |
| qualifying pairs | gate6 selects on detector catches + the [P-15] rarity filter over **training** counts; holdout counts only *count* items and clusters, they never select |
| adjacency `A_k` | card oracle text over the training-derived pool; **no deck membership enters it** |

**And there is no selection step at all.** A34 fixed 60 epochs with no early stopping, no grid and no filtering; λ̂ is the endpoint of gradient descent, taken as it lands. So the estimate carries neither item leakage nor model-selection optimism.

*Registered consequence:* **the +0.1003 certified net is not in-sample, and a registered estimation on the existing paired records is admissible without a fresh fit/eval split.** That was the gating question and it is answered.

### A48 — three constraints the estimation registration must carry

1. **The margin is thin, and the estimator choice decides it — not the data.** Item-level McNemar gives 95% CI **[0.0566, 0.1440]**, clearing δ_min by **+0.0066** — 13% of δ_min. Adding A16's run-level component conservatively (across-seed sd 0.01894, SE of the 4-seed mean 0.00947) gives **[0.0528, 0.1478]**, clearing by **+0.0028** — 5.6%. **A16 requires a MIXED power model**, so which interval is quoted is a registration decision that must be made before it is computed. This programme has sat on a 2.1% margin before (A30) and the arithmetic was wrong the first time.
2. **+0.1003 is conditional on the partner being present.** A1's certified-pair regime puts the whole deck minus the masked member in context, so **the synergy partner is in context by construction at every certified item.** That is the correct conditional for "is the edge worth modelling" and it is *not* a deployment recall gain — in deployment the partner is present only sometimes. **The registration states the conditional or the magnitude does not travel.**
3. **Lite-to-trained-arm, standing.** arm-3-lite is a scalar residual on frozen towers, not §4's edge-gated attention. The measured magnitude is the lite variant's and may not transfer.

*Forbidden, restated:* a fresh **test of sign**. The direction is observed (A44), so only **estimation with the observed direction disclosed** is admissible.

### A49 — finding A45 re-denominates the ceiling, REOPENING-ward by 27.2%

The windows [Q-6] was judged against are denominated in **hit-indicator** effective units, but the paired test consumes **discordant events**, which A45 measures as effectively unclustered. Re-running the frontier ceiling at k=1 with the measured discordance ICC (0.000861):

| denominated on | ceiling n_eff at k=1 | window |
|---|---|---|
| hit indicator, ICC_pair primary | 238.77 | 0.0965 |
| hit indicator, ICC_pair high | 229.01 | 0.0926 |
| **discordance indicator (measured)** | **303.60** | **0.1228** |

**+27.2% on the old base.** The verdict is robust to the re-denomination — UCL 0.20833 still exceeds 0.1228 — so **nothing re-scores**, and A38's protection is not touched.

*Registered as a fresh-registration input:* **every future crossing computation is denominated on the statistic it actually consumes.** Combined with A39's 26% bar reduction, two measured improvements now point the same way, and any forward projection carries both. **This does not fill B§2** — computing the new frontier is the fresh registration's act (A32), and A46's missing drift model still gates it.

*Note on which n_eff:* 303.60 comes from the frontier's own ceiling model re-denominated; the **observed** discordance n_eff of 323.6 gives 0.1308 instead. Both are defensible and they answer different questions — model-projected versus measured-at-1×. **The fresh registration picks one and says which**, per the rule this run has now needed three times.

---

## Attestation

1. A33–A38 frozen on **2026-08-06**, in the commit carrying this file — **before the adjacency artifact exists, before any λ is fitted, and before any discordance value is computed.** A33.1 frozen in the next commit, still before the artifact existed. **A39–A49 are post-measurement consequence records and are labelled as such**; they revise nothing above them. A43's diagnosis was contributed by the Level-1 reviewer against a prediction the reviewer authored.
2. The parent's frozen B§0–B§1 span is unaltered, pinned by sha256 `f2c86b63…` and asserted on every run of `level2_verify_inventory.py`. **This amendment could not have edited the frozen text without failing that check.**
3. No Q-row in the parent's B§2 carries a value at this commit. [Q-6] is a *measurement design* here, not a frontier input; it supplies no number to B§2.
4. The named verifier for the frontier arithmetic (parent B§4 item 4, and A27's partial-discharge record) **covers A37's conversion from ceiling n_eff to a `p_disc` window**, since it is the same `z²/δ²` arithmetic A24 and A30 both found errors in. A27's outstanding obligation — re-execution of `level2_step2_frontier.py` against its archived inputs — is **not** discharged by this document.
5. The parent's B§4 remains **UNSIGNED**. This amendment does not sign it.
6. No value in A37 was selected for where it lands the verdict; the window is arithmetic on quantities registered and measured before this design existed.
