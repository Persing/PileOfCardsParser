# Level 2 — Amendment 17: the registered estimation of arm-3-lite's effect magnitude

**Status:** REGISTERED. Frozen before any seed above 45 has been trained, before any 16-seed statistic exists, and before the estimator has been run on anything. Its commit precedes the commit carrying any output.

**Parent chain:** `level2_inventory_and_frontier_v1.md` rev. 3 → `level2_prereg_addendum_v1.md` (A1–A32) → `level2_arm3_lite_prereg_v1.md` (Amendments 12–16, A33–A49). This document continues that numbering as **Amendment 17 (A50–A57)**.

**It changes no B§0 constraint, no B§1 step, no B§2 permitted/forbidden row and no B§3 terminal state, and it fills no Q-row.** It does not re-open [Q-6]'s INSUFFICIENT verdict, which stands (A38, A49).

---

## Why this document exists

[Q-6] closed both doors it was built to test, and opened a third that needs no new corpus: **at the measured discordance, the existing paired records may already support a magnitude claim about arm 3's effect.** A47 audited the gate and found it open — λ̂ carries neither item leakage nor model-selection optimism, on seven checked channels.

**A48 then flagged that the estimator choice, not the data, would decide the verdict. Probing that flag made it worse.** Three defensible treatments of the seed variance component split at the seed count already run:

| S | plug-in z | Satterthwaite | t₍S₋₁₎ on the seed component |
|---|---|---|---|
| **4 (already run)** | 0.0528 clears | 0.0522 clears (ν ≈ 100) | **0.0472 FAILS** |
| 8 | 0.0547 clears | 0.0545 clears | 0.0538 clears |
| **16** | 0.0556 clears | 0.0555 clears | **0.0554 clears** |

*(lower bounds of the 95% interval on δ̂ = +0.10031, against δ_min = 0.05)*

**At S = 4 the registration would not be choosing how to report the answer. It would be choosing the answer.** Satterthwaite barely penalises because the seed component is only **15.3% of total variance**, so the badly-estimated part contributes little; the component-wise t penalises it fully. Both are honest and they disagree.

**The escape is the one this programme keeps rediscovering: do not adjudicate estimator ambiguity on a knife-edge — buy the data that makes it moot.** A12's ~12× speedup made that nearly free. **S = 8 is where all three treatments agree; S = 16 is registered, buying margin on top of moot.**

---

## A50 — the claim, stated with its conditional inside the sentence

*Registered as the object of estimation, in the exact words any positive result may be quoted in:*

> **Arm-3-lite's edge residual improves recall@10 by δ̂ on certified-pair items with the synergy partner present in context, under the (whole_deck, CUDA, S-seed) triple.**

**The conditional is in the claim, not in a caveat paragraph.** A1's certified-pair regime puts the whole deck minus the masked member in context, so the partner is present **by construction at every certified item**. That is the correct conditional for *"is the edge worth modelling"* — which is the question — and it is **not a deployment recall gain.** Deployment value flows through §4's gated architecture, not through this number travelling.

*Two further scope limits travel with the claim and may not be dropped:*

1. **Lite-to-trained-arm.** arm-3-lite is a scalar residual on frozen towers, not edge-gated attention. The magnitude is the lite variant's.
2. **λ̂'s allocation is confounded with the evaluation population.** λ̂ concentrates on `EDGE_EVENT`, which is the relation the certified pairs were built from, so *"chose the strongest relation"* and *"chose the eval's relation"* are **not separated by this design.** The result licenses the gating argument; it does **not** license the allocation.

---

## A51 — the estimator, and A18 picks the primary

**Item-level component — the EXACT standard error of the difference of correlated proportions:**

```
SE_item = sqrt( b + c − (c−b)²/n ) / n
```

**Not `sqrt(b+c)/n`.** The dropped term is 3.26 of 55.5 at the observed counts — a **5.9% variance overstatement** — and the two forms gave lower bounds 0.0013 apart, which is half the margin they were being compared against. **Registered explicitly because an approximation adopted silently is a free parameter.**

**Run-level component:** `SE_run = s_seed / sqrt(S)`, with `s_seed` the across-seed sample sd of the per-seed net effect, **recomputed on the registered seed set and never carried forward from the 4-seed run.**

**The item component does NOT shrink with S.** Every seed scores the **same 324 certified items**; adding seeds re-draws the training lottery, not the item sample. Any construction in which `SE_item` falls as S rises is wrong and voids the estimate.

**Primary estimator — the component-wise t, by A18 and not by statistical taste.** A18: *any quantity carried as an interval is consumed exit-asymmetrically; each exit takes the end that disfavours it.* A positive magnitude claim therefore takes the **most conservative** of the three treatments, which is the t on the seed component. **Satterthwaite and plug-in z are reported alongside, and the primary is not selected after seeing which clears** — it is fixed here, at S = 16, where all three agree to 0.0002.

---

## A52 — the seed design: SIXTEEN FRESH seeds, and the original four are excluded

*Registered:*

1. **S = 16, seeds 46–61**, all fresh. Both arms trained at each seed, paired as A33.1 and A35 already fix.
2. **Seeds 42–45 are EXCLUDED from the estimate** and reported separately as the **motivating observation**.
3. **S is fixed here and there is no stopping rule.** All 16 seeds are run and all 16 enter. No peeking, no early stop, no extension if the interval lands short.

**Why the original four are excluded, which is the whole point of this row.** They are the draws whose result prompted this registration, so including them puts **study-level selection inside the estimate**. The size is not decorative: `s_seed = 0.0189` gives the 4-seed mean an SE of 0.00947, so it may sit **~±0.019 off at two SE**; at 25% weight in a 16-seed pool that is **up to ~0.005 of upward bias — against a registered margin of 0.0054.** The bias and the margin are the same size. **A design in which the number could be an artifact of why we looked is not one this programme may run**, and 8 extra trainings is not a reason to run it.

*Cost:* 16 seeds × 2 arms = **32 trainings**, ≈ 30 minutes on the RTX 4090, plus the two scoring passes per seed.

---

## A53 — the combination formula, written out because it was ambiguous once already

```
V_item = SE_item²                     ν_item = n − 1 = 323
V_run  = s_seed² / S                  ν_run  = S − 1 = 15
SE_tot = sqrt(V_item + V_run)

PRIMARY   (component-wise t, A18):
  half-width = sqrt( (z₀.₉₇₅·SE_item)² + (t₍₀.₉₇₅, S−1₎·SE_run)² )

REPORTED ALONGSIDE:
  Satterthwaite:  ν = (V_item+V_run)² / (V_item²/ν_item + V_run²/ν_run)
                  half-width = t₍₀.₉₇₅, ν₎ · SE_tot
  plug-in:        half-width = z₀.₉₇₅ · SE_tot

interval = δ̂ ± half-width,  two-sided 95%
```

**All three are computed and all three are published.** The primary is the one quoted; the other two are the audit that the primary was not chosen for where it lands.

---

## A54 — permitted and forbidden sources

*Permitted:* the existing frozen adjacency artifact; the existing [P-16] pool, index, split and certified-pair incidence construction; λ fitted exactly as A34 registers it, freshly at each new seed; the same 324 certified items.

*Forbidden, each closing a channel this programme has seen open:*

1. **A fresh TEST of the sign.** The direction is observed (A44) and is **disclosed as known**. Only estimation is admissible; a significance test of direction on these records would be post-hoc.
2. **Any seed subset chosen after seeing its net effect**, and any seed dropped for any reason other than a declared control failure.
3. **Re-fitting, re-scaling or re-selecting λ.** A34's procedure runs unchanged at every new seed.
4. **Stopping early, or extending S, on the basis of where the interval sits.**
5. **Quoting the magnitude without A50's partner-present conditional**, or without the two scope limits.
6. **Substituting `sqrt(b+c)/n` for the exact item SE**, or any construction in which `SE_item` shrinks with S.

---

## A55 — the two ceilings answer two questions, and neither may answer the other's

A49 left this open deliberately. **Resolved by matching the number to the question, which is denomination discipline in a new spot:**

| question | ceiling | window |
|---|---|---|
| **frontier** — a forward projection | **model-projected 303.60**, with the model's own m̄ behaviour | 0.1228 |
| **estimation** — a current-corpus act | **measured-at-1× 323.6** | 0.1308 |

**Two questions, two numbers, no conflict.** The error available here is letting either number answer the other's question, and it is registered as forbidden.

---

## A56 — the registered prediction, the decision rule, and the named outcomes

**Decision rule, fixed before any new seed runs:** the claim stands iff the **primary (component-wise t) lower bound exceeds δ_min = 0.05.**

**Named outcomes, all three before any number exists:**

- **POSITIVE** — primary LB > 0.05. Arm-3-lite's effect on certified-pair items is certified above the worth-building threshold. **This would be the programme's first registrable positive result.**
- **NEGATIVE** — primary LB ≤ 0.05. **This does NOT mean no effect.** It means the interval includes values below the threshold at which the effect would be worth building on, on this population, at this seed count. The distinction is registered now so it cannot be narrated either way later.
- **VOID** — any control failure (A12 positive controls, the two-sided λ=0 identity), which voids rather than decides.

**Registered prediction, and it is genuinely uncertain.** The 4-seed motivating observation is δ̂ = 0.10031. At S = 16 the primary half-width is ≈ 0.0449, so **the claim clears only if the 16-seed δ̂ lands at or above ≈ 0.0949.** The motivating point sits **0.0054 above that line**, which is *within* the 4-seed mean's own standard error.

> **Expectation on record: δ̂ ∈ [0.080, 0.120], outcome POSITIVE but by a margin under 0.01, and a NEGATIVE is entirely live.** A downward move of 0.005 in the point estimate flips it. This is stated so that a NEGATIVE is recognised as predicted rather than discovered — and so that a POSITIVE is not narrated as comfortable.

*Direction of the design:* **NEGATIVE-ward at every free choice.** The conservative estimator, the exact item SE, the exclusion of the four favourable motivating seeds, and the refusal to extend S all move the lower bound down. **Nothing in this registration was set to make POSITIVE easier.**

---

## A57 — the named verifier, assigned at registration time per F5

**The Level-1 reviewer**, whose obligation **attaches to the computed interval when it lands** — assignment accepted on record in the exchange that produced this registration. Scope: the combination formula's execution, the df treatment, the exclusion of seeds 42–45 from the estimate, and the arithmetic of the three published intervals.

**F5's rule is that a verifier is named at registration time, not at discharge time.** This programme has twice found load-bearing arithmetic wrong after the fact (A24's cancellation, A30's multiplier), and both were found by a reader rather than by re-execution.

---

## Direction audit — the set does not point one way

| decision | choice | direction |
|---|---|---|
| estimator | component-wise t, the most conservative of three | **favours NEGATIVE** |
| item SE | exact rather than the larger approximation | favours POSITIVE |
| seed set | 16 fresh, motivating four excluded | **favours NEGATIVE** |
| S | 16, where all three treatments agree | **neutral — removes the choice** |
| stopping | fixed, no extension | **neutral — removes the choice** |
| ceiling | measured-at-1×, the larger | favours POSITIVE |
| claim text | partner-present conditional inside the sentence | narrows the claim |

Two rows favour NEGATIVE, two favour POSITIVE, two remove the choice entirely and one narrows what may be said. **The two rows that remove the choice are the ones the probe showed were verdict-deciding** — which is what a registration assembled to reach an answer would not contain.

---

## Attestation

1. **A50–A57 frozen on 2026-08-06**, in the commit carrying this file — before any seed above 45 was trained and before any 16-seed statistic existed.
2. **[Q-6]'s INSUFFICIENT verdict is untouched.** This estimates a magnitude on the existing population; it does not re-run the sufficiency test, and A38's verdict protection stands.
3. **No B§2 row is filled.** The frontier remains the fresh registration's act, and A46's missing `p_disc` drift model still gates it.
4. **The observed direction is disclosed as known** (A44) and no test of sign is performed.
5. The parent's B§4 remains **UNSIGNED**, and `fresh_concentration_criterion_v1.md` §4 remains unsigned. **This document signs neither.**
