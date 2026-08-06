# Level 2 — Failure Inventory & Reopening Frontier (rev. 3, PART A FINAL, PART B §0 FROZEN, Q-ROWS BLANK)

> **This file is CANONICAL.** It was moved into the repository at the B§0 freeze because B§4 item 1 attests to an *order* — B§0 and the anti-tuning warning frozen before any Q-row was filled — and git history is that attestation's only evidence. A registration whose ordering cannot be checked is not attested. The former copy at `~/Downloads/level2-failure-inventory-and-reopening-frontier.md` is **superseded**; do not edit it.

**Status:** **Part A is FINAL.** Every `[verify]` tag has been checked against the canonical run record by `level2_verify_inventory.py`, whose enumeration is archived in `level2_partA_verification_v1.json` (21 PASS, 3 CORRECTED, 2 RECORDED over the claim rows, plus F7's ICC-feasibility premise CORRECTED separately). No `[verify]` tag survives in this document; every number below carries its source instead. **Part B binds nothing yet.** B§0, B§1 and the anti-tuning warning are FROZEN as of this commit; **no Q-row in B§2 carries a value** — five are literally blank and [Q-4]'s cell names its source (Step 1, which has not run) rather than a number — and B§4 items 2–5 are undischarged.

**Addendum:** `level2_prereg_addendum_v1.md` registers **[Q-7]** (the certified-pair item generation rule — the [P-18] analogue that B§1's Step 1 left free) and **[Q-8]** (the pool-growth penalty and the mandatory two-sided forward model). It adds placeholders; it changes no B§0 constraint, no B§1 step and no B§2 row, and fills no Q-row. **The frozen B§0–B§1 span is pinned by sha256 `f2c86b63…` in `level2_verify_inventory.py` and asserted on every run** — an attestation to an *order* is worth exactly as much as the guarantee that the ordered text has not since been edited.

**Parent:** `fresh_concentration_criterion_v1.md` rev. 11 (§1–§3 complete, verdict NEGATIVE, §4 unsigned) and its addendum `pilot_prereg_v1.md` ([P-16]–[P-22]). This document **changes no §1 protocol, no §2 threshold and no §3 decision rule, and does not sign the parent's §4.** Part A is retrospective; Part B registers a new question ([Q-1]–[Q-6]) that the parent left entirely unasked.

**Relation to Level 1.** The fresh concentration criterion ran to completion and returned its registered negative: *the frozen population is too small to test the sub-goal at stratum granularity.* This document inventories what the run revealed about the criterion's own design (Part A) and registers the conditions under which the question reopens (Part B). **Nothing here reopens, re-litigates or re-scores the Level-1 verdict.** The both-directions protection carries forward: no content of this document may be read as evidence about what the Level-1 gate "would have" returned under different design choices.

**The recording of the negative, with its three qualifiers — each doing real work:**

> The sub-goal is untestable at stratum granularity at **this corpus size**, under **this split design**, under **the registered worst-case discordance bound**.

The three bind differently: corpus size is the *resource*; split design is a *free choice within it* (though see B§0.1 — no split redesign suffices alone); the discordance bound is a *design decision a future registration can improve on* — a tighter bound was unobtainable this time only because measuring discordance required building the arm the gate guarded, and B§2's [Q-6] names the escape. The corpus was a convenience sample never chosen for power, which is exactly why the negative is population-relative rather than a verdict on the sub-goal.

---

## Revision note

**rev. 4 (2026-08-05) — two gaps closed by addendum, and the correction record's second axis.** Neither gap is a correction to Part A or to any frozen constraint; both are free parameters the frozen text left open, closed the way [P-15] and [P-16]–[P-22] were closed — a registered paragraph with permitted and forbidden sources, before anything is scored. See `level2_prereg_addendum_v1.md`.

- **[Q-7]** closes B§1 Step 1's generation rule. [P-19] freezes the estimator; nothing froze the *items it is fed*, and masking choice, incidences per (deck, pair), eligibility and seed each move m̄ and therefore ICC — the one number Step 1 exists to produce. **That is [P-15]'s situation for a third time.**
- **[Q-8]** closes an F3 violation in Part B's own machinery. Fixed-pool drift is an **upper bound on the headwind**, which raises the bar and biases the frontier toward EMPTY-FRONTIER — the outcome present pressure already favours. F3's rule requires the other side bounded whenever a one-sided estimate is biased toward the verdict it favours. The other side is nearly free: [Q-1]'s subsample runs already produce the pool-size curve, and the penalty is measured by re-ranking existing items against nested pools with the existing checkpoint.

**The correction record is now neutral on *source* as well as direction, and this is worth stating precisely.** rev. 3's four corrections did not run against the author. **F4's stale margin passed review by the party that had personally computed the numbers superseding it** — the executable check that produced δ\* = 0.0617 and −0.0117 was in hand two turns before a draft quoting +0.0085 was reviewed without a flag. That is the purpose-boundary class in its purest form: a number valid in stage-1 context carried into final-verdict context, committed not by the author but by the verifier holding the correction. F7's false premise and the 2473 inconsistency (which survived only because δ never left 0.05) originated the same way; "eleven instances" was prose correctly executed by its own rule into no count. **A correction record that only ever runs one way is measuring the reviewer, not the work.**

**rev. 3 (2026-08-05) — the `[verify]` sweep, and what it convicted.** Four corrections, each with its canonical source, logged here rather than applied silently, on rev. 5's precedent (the parent's §A.15→§A.19 citation repair was recorded as a repair, not folded in).

1. **F4's fragility margin was the superseded one, and its sign was wrong.** rev. 2 carried δ\* = 0.0415 and a signed distance of **+0.0085**. That is stage 1's floor determination (`gate6_eligibility_v1.json` `delta_star_floor.pair_end`), superseded by the pilot. The final verdict's δ\* is **0.0617** at the item end and **0.1026** at the cluster end, so [P-6] − δ\* is **−0.0117** and **−0.0526** (`pilot_verdict_v1.json`). The draft's +0.0085 reads as *the verdict nearly flipped*; both real distances are negative, meaning **δ\* exceeded [P-6]**. rev. 2 carried it into B§2 as "a standing reminder of how close the last verdict ran" — where it would have pointed the frontier's fragility the wrong way. Corrected in F4 and in B§2's sensitivity requirement.

2. **W2's comparator is forbidden by the parent.** rev. 2 contrasted 181 caught certified pairs against "~45 under the four-strata-above-1.5 alternative". The parent states that 158 and 45 *"do not appear as inputs anywhere in this document, and nothing here may be read as retroactively passing or failing the void"* — they belong to the **VOIDED** stratum-gate, and a void supplies neither a pass nor a fail. 181 is canonical (`gate6_eligibility_v1.json` `detector.caught_in_P10_union`) and stands on its own. The comparator is **removed**, and W2 is re-grounded below.

3. **F7's premise is false, and it is the error class F1 convicts.** rev. 2 said the ICC was "nearly free" because "the per-item records exist". They exist — for the *bulk* masked-item set. `pilot_harness.py` states the certified-pair item set was **deliberately not built**. Joining the bulk records against the 357 qualifying pairs reaches **25 pairs across 33 items, of which 6 clusters carry ≥2** — against the ceiling's 149 clusters / 346 items. An ICC needs within-cluster variance and this cannot supply it. **That is a count on one population (9,045 bulk items) used as if it described another (346 pair-incidences) — F1's class exactly, committed by the inventory that names it.** F7 is rewritten and B§1's Step 1 redesigned.

4. **The A.5 instance count is unsupported; the count is omitted.** rev. 2's warning asserted eleven instances and required enumeration at freeze. The highest instance number anywhere in this checkout is **#8**; the numbering is inconsistent across files (`gates_registration_v1.md` and `graph-slice-handoff.md` each carry a different #6); and the register that would settle it does not exist here — see the citation caveat below. rev. 2's own rule fires: *named members or no count.* **No count is stated.**

Three smaller repairs, same sweep: F3 now quotes the canonical "cannot **emit**" rather than paraphrasing it as "cannot reach"; F6 states p₀ = **0.0693**, not the truncated 0.069, and distinguishes it from p₀ᵁᶜᴸ = **0.07560**, which is what p_disc actually takes; and B§0.4's bar formula is written as `z²·p_disc/δ²` rather than `2473·(2p₀ + δ)` — **2473.02 *is* z²/δ² at δ = 0.05 and at no other δ**, so holding it fixed while sweeping δ through the parenthesis is inconsistent. Both of rev. 2's illustrative thresholds survive recomputation (cap 600 → p₀ᵁᶜᴸ ≤ 0.09631; cap 1,360 → p₀ᵁᶜᴸ ≤ 0.24997, which is rev. 2's "~0.25" and whose cap it never stated).

**Citation caveat, recorded because this program has already burned a freeze on a stale section number.** The §A.5 / §A.10 / §A.13 / §A.19 chain that the parent cites throughout resolves to `subgoal-interaction-signal.md`, which **is not in this repository** — no git history, no untracked copy. In-repo instances of the population/scale class are therefore cited by `file:line` below, and the root document is marked **external and unverifiable from here**. No claim in this document depends on a section number in it.

---

## Part A — Failure inventory

Each entry: what happened, the error class, what caught it, and the transferable rule. **F1–F5** are defects the run exposed in the criterion or its execution; **F6–F8** are structural limits it made visible; **W1–W2** are components that held and are recorded so the next registration keeps them.

**Governing principle for the inventory, stated because F1 and F3 share it:** discretionary corrections made mid-run in the conservative direction are legitimate — but each one is a registration gap, and Part A entries are the closing. When the executor supplies what the registration lacked (F1's scoreable ceiling, F3's other-side bound), the run's integrity is preserved *and* the registration is convicted; the transferable rules below are the sentences.

### F1. The perfect-recovery ceiling counts pairs the experiment could never score

**208 of 357 qualifying pairs appear in no holdout deck** (`gate6_eligibility_v1.json` `rows.500.landing_lower`). Level 1 rev. 3 defined max-achievable as the limit under perfect recovery, to kill the [P-12] delay incentive. The run showed the trade: a detector-independent ceiling is also a *holdout-independent* one, and it counts pairs with zero holdout presence — the gap between the ceiling **as registered** and the ceiling **as evaluable**. Class: a quantity denominated in a currency the experiment cannot spend — a count on one population used as if it described another.

**Transferable rule:** any ceiling used for an eligibility verdict must be intersected with *scoreability under the frozen split* — perfect recovery over pairs the holdout contains, not over pairs the population contains. The delay-incentive guard survives: scoreability under a frozen split is still detector-independent. **Acknowledged:** this rule codifies what the run already did off-registration — the verdict was computed on the 149–346 scoreable band, not on 357 — which is the preamble's principle in action: the correction was right, and it was a gap.

### F2. A load-bearing bound, wrong, caught by its own impossibility

Effective *n* was first bounded below by `n_pairs`; the run returned **items 346 < pairs 357**, impossible under that bound. The correct lower end is the **cluster** count — pairs present in ≥1 holdout deck, **149**. The fix moved δ\* from 0.0173 to **0.0415** and flipped the stage-1 determination to **FRAGILE** (`gate6_eligibility_v1.md`; ends archived in `gate6_eligibility_v1.json` `delta_star_floor`). The bug was found because its output violated its own claimed invariant — the cheapest possible detector, and the only one that fired. Had the impossible ordering not happened to occur, a wrong δ\* would have stood.

**Transferable rule:** every registered bound ships with a machine-checked consistency assertion — here `clusters ≤ items`, `clusters ≤ pairs`, `absent = pairs − clusters`, `lower ≤ upper` — run automatically at computation time. Impossibility as designed alarm, not lucky accident. **Discharged for this document:** `level2_verify_inventory.py` asserts 21 such invariants over the artifacts Part A cites, including that `n_min` recomputes from the stored p₀ᵁᶜᴸ, and raises rather than warns. **Lineage note:** this is the `gate_artifacts` loader's fail-closed philosophy (read, hash, compare, refuse on mismatch) extended from artifacts to bounds — one principle, two applications, and future registrations should cite it as one.

### F3. Reach gap in the misses component, anti-conservative for a negative

**`PRODUCES_MAP` cannot emit 6 of [P-10]'s 14 members**, so the reachable-misses component is a lower bound (`gate6_eligibility_v1.json`; the six are ATTACKS, DAMAGE_TAKEN, COMBAT_DAMAGE_DEALT, FODDER, mixed-events, mixed kinds). A lower-bounded ceiling is conservative for LIVE and **anti**-conservative for the negative — the direction that mattered. The run handled it correctly (an upper-bounding row returned the same verdict), but the registration hadn't required that row; the executor supplied it.

**Transferable rule:** every one-sided estimate in an eligibility computation carries a registered requirement to bound the other side whenever the verdict is the side the estimate is biased toward.

### F4. Blindness was lost mid-run — and the compensating machinery worked as designed

Fixing [P-10] required re-running the lift table, whose `cert` column carries per-stratum certified counts — a prohibited §2 input, seen, **disclosed in §2 at the time, not discovered afterwards**. Level 1's honesty clause predicted exactly this: source-prohibition cannot create blindness that no longer exists. The design response — make back-solving *self-evident rather than merely prohibited* — is what the archived δ\* distance now provides to every future reader: no claim of blindness is made, and none is needed, because the distance is public and anyone can judge it.

**The distance, at the FINAL verdict** (`pilot_verdict_v1.json`), not at the superseded stage-1 floor:

| end | δ\* | [P-6] − δ\* |
|---|---|---|
| item | 0.0617 | **−0.0117** |
| cluster | 0.1026 | **−0.0526** |

**Both distances are negative — δ\* exceeded [P-6] = 0.05 at both ends.** rev. 2 carried stage 1's +0.0085 here, which said the opposite. **Recorded as:** the designed failure mode, failing as designed. Not a defect in the machinery; a confirmation that the machinery, not the purity claim, is what carries the audit weight. **The FRAGILE flag is doing real work and transfers to Part B's frontier as an input, not a nuisance** — across the registered [P-14] range the verdict flips only NEGATIVE↔STRADDLE, never LIVE.

### F5. The verification gap: load-bearing arithmetic, no independent verifier

§4 item 2 — independent verification of the [P-9] paired derivation — was written as a general precaution and became load-bearing: the verdict rests on `n_min ≥ z²/δ_min`. The author cannot verify arithmetic the author supplied.

**Status at close, from the verifier's own record:** *verification complete in method and cross-party structure, post-verdict and pre-finalization; the human signature remains the outstanding act.* Sequence on record: verdict computed on the registered form → repair drafted → cross-party verification with each party non-author for the other's contribution — the algebra defect was found by the executor in the reviewer's derivation; the exact floor **134**, the verdict-point **530**, the corner value **121.5** (recorded as *Connor (1987), one-sided — the standard analytic McNemar sizing*; **no fuller bibliographic referent exists anywhere in the repository, and this is the whole citation on record**), and the envelope property were confirmed by the reviewer's executable checks on independent grids (`pilot_p9_verification_v1.json`) → signable statement supplied.

**Transferable rule:** any attestation item that can become load-bearing must name its verifier *at registration time*, not at discharge time — validated by exactly this awkward sequencing, and applied in B§4 item 4 below, which is assigned and accepted rather than blank.

### F6. p₀ is a headwind, not a constant

More training data raises baseline recall, which raises the worst-case discordance bound (`p_disc ≤ 2·p₀ᵁᶜᴸ + δ_min`), which raises `n_min` linearly. The data requirement is a moving target that moves *away* as the corpus grows. Any forward-looking minimum-N that treats **p₀ = 0.0693** (and **p₀ᵁᶜᴸ = 0.07560**, which is what p_disc actually takes) as fixed understates. Consumed as a mandatory drift model in B§2 [Q-3].

**Recorded limit on this entry, because [Q-3] is registered against it:** F6 asserts a mechanism, not a measurement. Nothing in the Level-1 run measured p₀ at more than one corpus size. **A competing mechanism runs the other way** — see B§1 Step 1b — and the two have never been separated. [Q-3]'s direction constraint is registered accordingly, and narrowly.

### F7. The ICC nobody computed is the dominant unknown — and it is cheap, but not free

The **149-vs-346** effective-n band is a 2.3× swing in required corpus depending on where n_eff lands between the cluster end and the item end. Stage 6 was skipped because the verdict held at both ends; skipping it was correct for the verdict and costless then, and it is the single largest planning uncertainty now.

**rev. 2 said the records for it already exist. They do not.** `pilot_harness.py` records that the certified-pair item set was *deliberately* not built — under the [P-20] exit rule the NEGATIVE exit could fire first, and building it would have spent against a branch that might never be taken. What exists is the **bulk** masked-item set: 9,045 items, ten per holdout deck, grouped by deck, built for p₀. Joining it against the 357 qualifying pairs reaches **25 pairs across 33 items, of which 6 clusters carry ≥2** (`level2_partA_verification_v1.json`). An ICC needs within-cluster variance; 6 usable clusters cannot supply an estimate that collapses a 2.3× band.

**So Step 1 is an eval, not a join** — see B§1. It remains cheap: the trained checkpoint exists, so no retraining is required. It is not free, and B§1's ordering claim is corrected to say so. **Verdict-protection is unchanged and does not depend on how the item set is built:** the negative held at *both* ends of the band, so no ICC value can touch it.

### F8. The population was a convenience sample

Never chosen for power; assembled for availability. This is not a defect in the run — it is the reason the negative's scope is population-relative, and the reason Part B's frontier is the honest export rather than a lament.

### W1. The [P-15] fragility channel discharged mechanically

The two-row report at thresholds **500** and **813**, registered while the certified co-occurrence distribution was still uninspected, **dropped zero pairs at either threshold — the rows are identical** (`gate6_eligibility_v1.json` `rows`). No certified pair in the union co-occurs in even 500 of 3,664 training decks. The apparatus cost nothing and settled its own question with no interpretive step. **Keep the pattern: register the sensitivity rows before looking.**

### W2. The Level-1 overrides made the negative *harder* to reach, and it survived anyway

Two discretionary choices, both leaning against the eventual verdict. **The paired design was selected as the smallest bar** — the choice that makes a negative hardest to reach, taken deliberately because a negative was foreseeable. **The widest [P-10] list was chosen**, giving the largest ceiling: **181 caught certified pairs land in the union** (`gate6_eligibility_v1.json` `detector.caught_in_P10_union`). And **the registrant's predicted negative was initially wrong** — stage 1 returned INCONCLUSIVE, becoming the negative only after the pilot raised the bar to 530.

Record this: it is the strongest available evidence that the negative was not engineered, and it belongs beside the F4 disclosure whenever the run's integrity is judged.

**Removed at rev. 3, and the removal is the point.** rev. 2 sharpened the [P-10] claim by contrasting 181 against ~45 under a four-strata-above-1.5 alternative. Those numbers belong to the **VOIDED** stratum-gate, which the parent forbids reading as evidence in either direction. A void supplies neither a pass nor a fail — including for the *procedural* claim that a choice was generous. **W2 does not need it:** the paired-design choice and the initially-wrong prediction carry the claim on their own, and both are inside this registration's own lineage.

---

## Part B — Reopening frontier (mini-registration)

**The warning, registered first.** The minimum-N question is a power analysis run in reverse, and reversing it inverts the tuning temptation this program's recorded instances have guarded against. Before, the risk was tuning bars to reachable data; now it is **tuning the data requirement to reachable corpus sizes**. Every assumption below — split fraction, qualification-threshold policy, ICC, p₀ drift — has a direction that makes the answer land at a corpus someone could plausibly collect. Same class, mirror image.

**No count of prior instances is stated.** rev. 2 asserted eleven and required enumeration at freeze; the sweep found the highest number anywhere in this checkout is #8, the numbering inconsistent across files, and no register present (see the citation caveat). *Named members or no count* — and a number about to become load-bearing in a registered warning gets the same treatment as any other statistic. Named members that **are** verifiable from this repository: `gates_registration_v1.md:160` (#1–#5, the class named and the registration itself convicted), `gates_registration_v1.md:56` (artifact-vs-recipe), `graph-slice-handoff.md:1029` (1,060 vs 1,050 scored pairs), `graph-slice-handoff.md:1015,1017` (#7, #8). Within-registration chains: the [P-9] defect chain (`pilot_p9_verification_v1.json`), and **F7 in this very document**.

Consequently: **the output of this registration is a frontier with sensitivities attached, never a single number**, and every assumption gets a permitted-source row exactly as Level 1's §2 inputs did.

### B§0 — Structural facts (assumption-free, derivable now, FROZEN as constraints)

1. **Split redesign alone can never suffice.** 357 qualifying pairs total; perfect holdout presence caps the cluster end at 357, below the ~530 bar. The qualifying-pair count itself must grow — genuine corpus growth through the ≥20-deck qualification channel, not a larger holdout fraction. **Drift-robust:** F6 only raises the bar, so this inequality survives every drift model — the one frontier constraint that needs no sensitivity row.

2. **The bar rises as the corpus grows** (F6). The frontier's two sides are coupled: corpus growth raises both the ceiling and the requirement, and the frontier is where they cross under the drift model — not where today's bar meets tomorrow's corpus.

3. **The frontier has a second axis: detector coverage.** Qualifying pairs are pairs the detector *catches* landing in the union, so every point on the corpus axis moves with r. Vocabulary work and corpus growth are complements, and the r-gate's economic clause should be evaluated against **this frontier**, not against the dead Layer-4 plan. The gate that looked purposeless is one of the two axes of the reopening condition.

4. **The race can fail to cross — EMPTY-FRONTIER, registered as a named outcome now, before Step 2 runs.** B§0.2's coupling means a crossing is *possible*, not guaranteed.

   The bar, written with δ free in **both** places — `2473.02` is `z²/δ²` at δ = 0.05 and at no other δ, so it may not be held fixed while δ varies:

   ```
   n_min ≈ z²·p_disc / δ² ,   p_disc = min(2·p₀ᵁᶜᴸ + δ, 1)
   ```

   Recomputed at δ = 0.05 (`level2_verify_inventory.py`), the largest p₀ᵁᶜᴸ whose bar still clears a cap on qualifying pairs:

   | cap on qualifying pairs | p₀ᵁᶜᴸ must be ≤ |
   |---|---|
   | 357 (today) | 0.04718 |
   | 530 | 0.08216 |
   | 600 | 0.09631 |
   | 1,360 | 0.24997 |

   **p₀ᵁᶜᴸ is 0.07560 today** and monotone non-decreasing under [Q-3]'s frozen constraint — so a cluster-end cap near [Q-2] ≈ 600 is cleared only while p₀ᵁᶜᴸ ≤ ~0.096, and the item end has more headroom but is not safe under strong drift either. **The bound is on p₀ᵁᶜᴸ, not p₀**; rev. 2 wrote it against p₀.

   **Registered conclusion if the frontier is empty under the joint [Q-3] × [Q-6] worst case:** *reopening requires the [Q-6] measurement regime — arm-3-lite discordance measured directly rather than bounded — not more data.* That is itself a clean result, and it re-ranks [Q-6] from optional design improvement to **the binding decision**, worth knowing before anyone budgets for deck collection. **Non-narration rule:** EMPTY-FRONTIER is a statement about the *bound regime*, not about the sub-goal; it may not be narrated into "the sub-goal is dead", nor into a LIVE verdict if a later regime crosses.

### B§1 — Sequence (in order of information per unit cost) — FROZEN

1. **[Step 1 — cheap, not free; first]** Compute **ICC_pair**. **rev. 2 called this free and it is not** (F7). The certified-pair item set does not exist and must be built: mask one member of each qualifying pair in each holdout deck where both co-occur — that construction *is* the 346 pair-incidences the ceiling counts. Score it with the existing `pilot_arm2_model.pt` checkpoint — **evaluation only, no retraining** — then group by pair and call `icc_one_way()` from `pilot_eval_arm2.py` unmodified. [P-19] already names the by-pair grouping as a pre-registered use of the identical estimator, so this is implementation of frozen registered text, not new policy. Cluster size is **not** fixed at 10 as it is for decks, so the design effect takes the estimator's returned mean cluster size: `deff_pair = 1 + (m̄_pair − 1)·icc_pair`.

   *Verdict-protected by construction:* the negative held at both ends of the band, so no ICC value can touch it, and the protection does not depend on how the item set is built. **Output:** collapses the 2.3× denomination band to a point estimate with an interval, before any other quantity is estimated.

2. **[Step 1b — before any Q-row is filled by judgment]** Convert the frontier's two most speculative inputs from declared forms into **measurements by subsampling**. Arm-2 training is ~16 minutes on CPU.

   - **[Q-3] measured:** train arm 2 on 25/50/75% sub-corpora and measure p₀(N) at four points.
   - **[Q-1] measured:** count qualifying pairs on deck subsamples — no historical snapshots needed; the subsample *is* the smaller corpus.

   **THE POOL IS HELD FIXED AT THE 1× VOCABULARY, AND THIS IS REGISTERED BEFORE THE MEASUREMENT BECAUSE IT DECIDES WHAT THE MEASUREMENT MEANS.** `build_pool()` keeps names appearing in ≥20 training decks, so a sub-corpus shrinks the *scored pool* — measured, not supposed:

   | corpus fraction | scored pool |
   |---|---|
   | 1.00× (3,664 decks) | 3,356 cards |
   | 0.75× | 2,508 (74.7%) |
   | 0.50× | 1,619 (48.2%) |
   | 0.25× | 667 (**19.9%**) |

   recall@10 against 667 candidates is a far easier task than against 3,356, and [P-16] already discloses the direction (*a smaller pool raises recall, raises p₀ᵁᶜᴸ*). A floating pool would therefore push p₀ **down** as the corpus grows — **the opposite of F6's headwind, and it would spuriously falsify [Q-3]'s own direction constraint by an artifact of the vocabulary rule.** The defect is statable without reference to any measured p₀, using only the pool rule and [P-16]'s disclosed direction, so under the parent's **void criterion** it is a specification defect repaired at registration time, not a result to be explained away later.

   *Consequence, registered:* [Q-3] measures a **fixed-vocabulary elasticity** — data quantity only. It is explicitly **not** the real-world growth path, in which the pool grows too and the pool-hardening effect runs *against* F6. **[Q-3]'s monotone-non-decreasing constraint is registered as applying to the fixed-pool construct alone**, and may not be read as a claim about joint growth. Measuring the joint curve is a legitimate future extension and is *not* registered here.

   Both curves carry the same declared caveat, frozen with them: *fitted below 1×, extrapolated above; heavy-tail composition may bend the curve upward past 1×.* A measured curve with a stated extrapolation risk beats an unvalidated form with a stamp on it — and a measured elasticity **cannot** be chosen for where it lands the frontier, which tightens the anti-tuning posture by construction.

   *Cost, corrected:* rev. 2 said "under an hour". Each fraction changes the pool, hence the index, hence the feature matrices, so `pilot_features.py` must be re-run alongside training and evaluation at every point. **Budget 2–3 hours, not one.**

3. **[Step 2]** Fill this registration's B§2 and compute the frontier — **checking the B§0.4 empty-frontier condition first**, under the joint [Q-3] × [Q-6] worst case, before any crossing is reported.

4. **[Step 3]** Hand the frontier (or the EMPTY-FRONTIER conclusion) to the r-gate's economic clause as its new evaluation object; record that vocabulary work now buys frontier position, not Layer-4 admission.

### B§2 — Frontier inputs (each with permitted and forbidden sources) — **NO ROW CARRIES A VALUE**

| ID | Input | Value | Permitted source | Forbidden source |
|---|---|---|---|---|
| **[Q-1]** | Qualification elasticity — how qualifying-pair count scales with deck count k | ______ | **Measured by subsampling (Step 1b)** — qualifying-pair counts on deck subsamples, with the frozen extrapolation caveat; a declared functional form with its *unvalidated* status stamped on it is the fallback only if the measurement is impracticable | Any form chosen because its output lands at a collectable corpus size |
| **[Q-2]** | Saturation cap on qualifying pairs | ______ | Structural argument from the frozen taxonomy (the union is finite) | Back-solved from a target N |
| **[Q-3]** | p₀ drift model (baseline recall vs corpus size) | ______ | **Measured by subsampling at a POOL FIXED to the 1× vocabulary (Step 1b)** — p₀ at 25/50/75/100% sub-corpora, anchored at p₀ = 0.0693 / p₀ᵁᶜᴸ = 0.07560 at 1×, with the frozen extrapolation caveat; direction constraint frozen as monotone non-decreasing **for the fixed-pool construct only** | Any model that flattens the headwind without an argument; **any curve measured with a floating pool**, which confounds data quantity with vocabulary size |
| **[Q-4]** | ICC_pair / design effect | Step-1 output | The Step-1 computation on the purpose-built certified-pair item set, with its interval | Assumed values once Step 1 has run; the 6-cluster bulk-record join (F7), which cannot estimate it |
| **[Q-5]** | Split fraction policy | ______ | Stated policy with the F1 scoreability rule applied (ceiling = scoreable pairs under the frozen split) | Fraction chosen to move the frontier |
| **[Q-6]** | Discordance bound regime | ______ | Either the Level-1 worst-case bound carried forward, or a registered **arm-3-lite staging plan** that measures discordance directly on a cheap variant | A tighter bound asserted without the measurement that justifies it |

**Sensitivity requirement:** every Q-row gets a sensitivity row *except where B§0.1's drift-robustness applies*; the frontier is reported as a band over the joint plausible ranges. **The FRAGILE margin carried as a standing reminder is [P-6] − δ\* = −0.0117 (item) and −0.0526 (cluster)** — δ\* *exceeded* [P-6] at both ends. rev. 2 carried +0.0085 here, which is stage 1's superseded floor and points the wrong way.

**Illustrative shape — explicitly non-quotable, calibrated only to known numbers, reproduced solely so the frontier's expected order of magnitude is on record before [Q-1]–[Q-6] are filled:** with no qualification growth, corpus scaling saturates near today's cluster count and never clears the cluster-end bar (confirming B§0.1 from a second direction); under a declared unvalidated √k elasticity capped at ~600, the cluster-end answer lands around k ≈ 4, ~18,000 decks, while a low ICC with item-end denomination clears at k ≈ 2, ~9,000 decks. The 2×-vs-4× spread is the ICC's doing — which is B§1's ordering argument in numerical form. **None of these numbers may be cited as the frontier.**

### B§3 — Terminal states this registration aims at

Three, all named before the computation runs. Each carries a non-narration rule, per house convention.

- **REOPENING-CONDITION:** *the question becomes testable at approximately N decks and coverage r, under the assumptions listed, sensitivities attached.* May not be narrated as a prediction that the sub-goal will pass — only that it becomes testable.
- **EMPTY-FRONTIER** (B§0.4): no corpus size reopens the question under the worst-case bound regime; reopening requires the [Q-6] measurement regime, and [Q-6] becomes the binding decision. May not be narrated as a verdict on the sub-goal, nor as permanent — it is relative to the bound regime, which [Q-6] can change.
- **FRAGILE-FRONTIER:** a crossing exists but flips within the joint sensitivity band; reported as such. **A fragile frontier may not anchor a collection budget on its own** — the Level-1 fragility teeth, carried forward.

Whichever obtains, the honest export of everything this population had to give stands: the signal is proven, the capture works, and the exact reopening condition — corpus multiplier, coverage level, or measurement-regime change — is pinned by one ICC evaluation, a few hours of subsampling, and the arithmetic this registration constrains.

### B§4 — Order attestation

To be completed in sequence, with dates:

1. **B§0 constraints (including the EMPTY-FRONTIER named outcome), B§1's sequence, and the anti-tuning warning frozen on 2026-08-05, in the commit carrying this file — before any Q-row was filled.** All six B§2 rows are blank at this commit; git history is the evidence. The tuning-class enumeration is attached with named members and **no count**, per the warning's own rule. **Part A is final as of this commit:** every `[verify]` tag discharged by `level2_verify_inventory.py`, enumeration archived in `level2_partA_verification_v1.json`, four corrections logged in the revision note above.
2. **Step 1 (ICC_pair, on the purpose-built certified-pair item set) run on 2026-08-05**, after [Q-7] and its Amendment 1 froze (`368ba2e` → `3c3d7e7`), both preceding the run. Result archived in `level2_icc_pair_v1.json` and `level2_step1_result_v1.md`: **ICC_pair 0.197, DEFF_pair 1.273, n_eff interval 187.4–257.1**, six readouts with neither A2 reading chosen. [Q-7].2's by-construction claim asserted and held (346 items / 149 clusters). **Verdict-protection discharged by arithmetic, not fiat: the measured bracket lies entirely inside the registered 149–346 band**, so every value is one over which the Level-1 negative already held; no re-litigation occurred or is licensed. **B§2 remains unfilled — B§1 Step 2 owns that act, and [Q-4] stays a pointer until then.** Step 1b (subsampling measurements for [Q-1] and [Q-3], **pool fixed at the 1× vocabulary**) run on ______ ; Step 1b (subsampling measurements for [Q-1] and [Q-3], **pool fixed at the 1× vocabulary**) run on ______ ; outputs and intervals archived; verdict-protection noted (no re-litigation of Level 1 occurred or is licensed).
3. Q-rows filled on ______ with written derivations; the B§0.4 empty-frontier condition checked **first** under the joint [Q-3] × [Q-6] worst case; sensitivity band computed on ______ ; outcome archived as **REOPENING-CONDITION, EMPTY-FRONTIER, or FRAGILE-FRONTIER** per B§3.
4. **Named verifier for the frontier arithmetic, assigned now (F5's rule): the Level-1 reviewer — assignment accepted on record (2026-08-05)**, with standing scope: cross-party verification with each party non-author for the other's contribution, plus method-independent executable checks on independent grids; no party is presumed blind; corner cases get exact special-case treatment (a constraint the verifier's own checking code violated once, now part of the verification standard).
5. Attestation: no Q-row value was selected for where it lands the frontier. **Signed: ______ (UNSIGNED — items 2 and 3 are undischarged and no Q-row has been filled).**

---

## B§5 — Interaction with the live program

- **This document does not sign the parent's §4.** `fresh_concentration_criterion_v1.md` §4 item 2 remains outstanding on its retargeted object (the [P-9] repair), and nothing here discharges it.
- **The Level-1 verdict is untouched.** Part A inventories the criterion's design; it re-scores nothing. The both-directions protection means no entry above may be read as evidence about what the gate would have returned under different choices.
- **The r-gate's economic clause acquires a new evaluation object** (B§0.3), but not until Step 3. Until then it is evaluated as before.
- **What would invalidate this registration:** a change to the deck corpus or the ≥20-deck eligibility rule (that redefines the population the frontier is denominated in, and a new registration is required); or a detector change, which moves the coverage axis and requires re-measuring r before any frontier point is quoted. Nothing else — in particular, a Step-1 or Step-1b result does not license touching B§0.
