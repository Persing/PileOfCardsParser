# Level 2 Step 1 — ICC_pair (RESULT)

Run on 2026-08-05 after [Q-7] and its Amendment 1 froze (`368ba2e` → `3c3d7e7`), both commits preceding this one. Script `level2_step1_icc_pair.py`; artifacts `level2_icc_pair_v1.json`, `level2_pair_hits_v1.jsonl`. Evaluation only, on the existing `pilot_arm2_model.pt` checkpoint — **no retraining**, as [Q-7].3 registered.

## Result

> ## **ICC_pair = 0.197, DEFF_pair = 1.273, and the effective-n band collapses to 187–257 — entirely below the registered band's item end.**
>
> The 2.3× denomination band (149 cluster end … 346 item end) that Step 1 exists to collapse is now a **1.37× band, and it collapsed downward.** The optimistic end of the registered band was never reachable: a measured ICC above zero puts DEFF above 1, and [Q-7].6's eligibility exclusions cut the evaluable set from 346 items / 149 clusters to **324 / 136** before the design effect is applied at all.

## The six registered readouts

Three masking rules ([Q-7].4, [Q-7].5) × two A2 eligibility readings, **neither chosen**:

| readout | ICC_pair | m̄ | DEFF_pair | items | clusters | n_eff | excluded |
|---|---|---|---|---|---|---|---|
| rankable / primary | 0.1974 | 2.38 | 1.2729 | 324 | 136 | **254.5** | 22 |
| rankable / icc_upper | 0.2366 | 2.38 | 1.3271 | 324 | 136 | 244.1 | 22 |
| rankable / icc_lower | 0.1883 | 2.38 | 1.2603 | 324 | 136 | 257.1 | 22 |
| strict / primary | 0.1960 | 2.41 | 1.2761 | 289 | 120 | 226.5 | 57 |
| strict / icc_upper | 0.2158 | 2.80 | 1.3875 | 260 | 93 | 187.4 | 86 |
| strict / icc_lower | 0.1034 | 2.43 | 1.1477 | 289 | 119 | 251.8 | 57 |

**[Q-7].2's by-construction claim held and was asserted, not hoped:** the incidence set is 346 items over 149 clusters, matching the ceiling exactly, and the script refuses to score if it does not.

## A2 BIT — and the reason is structural, not numerical

The two eligibility readings disagree (ICC 0.1034 vs 0.1883 on the ICC-lower rule), so the ambiguity Amendment 1 declined to resolve was load-bearing. **The reason is statable without reference to any measured number, which is what lets it be said here at all:**

> Under the **strict** reading an incidence is retained only if the *selected* member is rankable — so **the retained population varies with the masking rule** (289 / 260 / 289 items; 120 / 93 / 119 clusters). Under the **rankable** reading the population is fixed at 324 / 136 regardless of rule.

So the strict reading is **not a second reading of the same measurement**. Its ICC-upper-to-ICC-lower spread confounds the masking contrast with a population contrast, and its narrowest row (`strict/icc_upper`, 260 items / 93 clusters) is measured on the both-rankable subset only. That is derivable from the rule text alone — no hit, rank or ICC value is required to state it — and it is **a third instance of the same specification class inside [Q-7]**, after A1's context gap and A2's ordering gap. The placeholder written to close this class has now carried three of them.

**No selection is made on the strength of this.** A2 registered both readings with neither chosen, and seeing that one is confounded does not license picking the other after the fact. What it licenses is describing the interval correctly:

- **The masking bracket, population held fixed** (rankable reading): n_eff **244.1 – 257.1** — narrow, a 5% spread.
- **The union across all six readouts**: n_eff **187.4 – 257.1**, whose lower end is driven by the strict reading's population variation rather than by masking uncertainty.

**[Q-4] takes the union**, per B§2's permitted source ("the Step-1 computation … with its interval") and B§2's standing sensitivity requirement. The wider interval is the conservative carry, and the disclosure above is what stops its lower end from being read as masking uncertainty.

## Verdict-protection, discharged by arithmetic rather than by fiat

B§1 Step 1 registered this computation as verdict-protected because the Level-1 negative held at **both** ends of 149–346. It is worth recording that the protection did not have to be relied on: **the measured bracket [187.4, 257.1] lies entirely inside the registered band [149, 346]**, so every value Step 1 produced is one over which the negative already held. Nothing here re-scores Level 1, and nothing here could have.

## What it means for the frontier — direction only, because Step 2 has not run

The ceiling is **materially smaller than the registered band's optimistic end**: ~254 effective units at today's 357 qualifying pairs, against an item end of 346 that the band permitted. Both mechanisms push the same way — the design effect (÷1.273) and the eligibility exclusions (346 → 324 items, 149 → 136 clusters, an F1-class shrinkage of the *evaluable* ceiling against the registered one).

Against a bar of 497.6 (registered) / 530 (exact), a smaller ceiling moves the crossing **further away**, which is **EMPTY-FRONTIER-ward**. No frontier is computed here and none may be inferred: [Q-1], [Q-2], [Q-3], [Q-5] and [Q-6] are unfilled, the bar itself moves with p₀ under [Q-3], and B§1 Step 2 requires the empty-frontier condition be checked under the joint [Q-3] × [Q-6] worst case before any crossing is reported.

## Two sub-results worth keeping

**Pairs cluster about twice as hard as decks, but their design effect is smaller.** ICC_pair 0.197 against [P-21]'s ICC_deck 0.0987 — a certified pair is a tighter unit than a deck, as expected. Yet DEFF_pair 1.273 is well below DEFF_deck 1.888, because m̄_pair is 2.38 against the deck grouping's fixed 10. **The design effect is driven by cluster size at least as much as by correlation**, which is why [Q-7].7 registered m̄ from the estimator rather than reusing [P-21]'s constant.

**Recall on this item set is descriptive only and is not p₀.** It runs 0.118–0.169 across readouts against the bulk p₀ of 0.0693, and the two are not comparable by construction — A1 gives these items the whole deck as context where [P-18] gives a curriculum-sampled subset, and the partner is always present here by design. **The gap is not evidence that certified pairs are easier to recover**; it is the context regime. Quoting these numbers beside p₀ is forbidden by A1's own disclosure.
