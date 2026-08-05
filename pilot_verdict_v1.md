# Arm-2 Pilot — §3.3 Verdict

**Computed 2026-08-05**, after §1 froze (`eb30189`), §2 filled (`80571c0`), §3
computed (`c655bbc`), and the pilot addendum registered (`be54ed7`).
Scripts `pilot_train_arm2.py` / `pilot_eval_arm2.py` / `pilot_p9_rederive.py`;
artifacts `pilot_arm2_v1.json`, `pilot_verdict_v1.json`, `pilot_hits_v1.jsonl`.

---

## Verdict

> ## **§3.3 NEGATIVE — the frozen population is TOO SMALL to test the sub-goal at stratum granularity**
>
> n_min = **497.6** (registered bar) against a max-achievable ceiling of
> **149–346**. The bar exceeds the ceiling at **both ends**, so the negative is
> established regardless of where the ICC would have pinned n_eff.
>
> **The Stage-6 ICC computation was never needed.** That is the two-stage [P-9]
> rule and the [P-20] exit ordering working as designed: the cheapest
> measurement resolved the question, and no effort was spent on the branch that
> was not taken. **Arm 3 was never built.**

## The chain, end to end

| step | value | source |
|---|---|---|
| arm-2 recall@10, bulk holdout | **p₀ = 0.0693** (627 / 9,045 items, 911 decks) | measured |
| deck-level clustering | ICC_deck = 0.0987, DEFF_pilot = 1.888, n_eff = 4,791 | [P-19]/[P-21] |
| upper confidence limit | **p₀ᵁᶜᴸ = 0.07560** | [P-21], Wilson one-sided 95% at n_eff |
| discordance bound | p_disc ≤ min(2·p₀ᵁᶜᴸ + 0.05, 1) = **0.20120** | [P-9] |
| bar, registered form | **n_min = 497.6** | z²·p_disc/δ² |
| bar, exact one-sided McNemar | n_min = 530 | [P-20] |
| ceiling | 149 (cluster) … 346 (item) | §3.2, `gate6_eligibility_v1.json` |

**[P-20] did not have to arbitrate.** The NEGATIVE exit takes the registered
(smallest defensible) bar, 497.6 > 346. The LIVE exit takes the exact (largest
defensible) bar, 530 ≰ 149. Both bars point the same way by a wide margin, so
the exit-asymmetry rule was registered and then not needed — which is the right
outcome for a rule that exists to remove an ambiguity, not to create one.

**[P-21] moved the number in the predicted direction and did not change the
verdict.** The clustered UCL (0.07560) exceeds the naive item-count UCL
(0.07384), as registered in advance — ICC_deck came back at 0.0987, real but
modest. Under the naive UCL n_min would have been 488.9, still > 346. The
correction was registered because of *where* it could bite, and here it did not
have to.

## Fragility — FRAGILE, and bounded

δ\* (the δ at which n_min = ceiling), at the measured p₀ᵁᶜᴸ:

- **item end (346): δ\* = 0.0617**, signed distance [P-6] − δ\* = **−0.0117**
- cluster end (149): δ\* = 0.1026, signed distance = −0.0526

δ\* lies inside the [P-14] range [0.02, 0.10], which is the registered
definition of **FRAGILE**. The mandatory sensitivity table shows exactly where
it turns:

| δ | p_disc | n_min reg | n_min exact | verdict |
|---|---|---|---|---|
| 0.02 | 0.1712 | 2646.2 | 2735 | NEGATIVE |
| 0.03 | 0.1812 | 1244.8 | 1302 | NEGATIVE |
| 0.04 | 0.1912 | 738.8 | 781 | NEGATIVE |
| **0.05** | 0.2012 | **497.6** | 530 | **NEGATIVE ← [P-6]** |
| 0.06 | 0.2112 | 362.7 | 389 | NEGATIVE |
| 0.0617 | 0.2129 | 345.8 | 372 | STRADDLE |
| 0.08 | 0.2312 | 223.3 | 240 | STRADDLE |
| 0.10 | 0.2512 | 155.3 | 167 | STRADDLE |

**What the fragility can and cannot cost, stated because "fragile" alone is
uninformative.** Across the whole registered range the verdict flips only
**NEGATIVE ↔ STRADDLE**. It is **never LIVE anywhere in [P-14]** — at the most
permissive endpoint (δ = 0.10, the strategic-threshold framing) the bar is still
155.3 against a cluster end of 149. So the worst the fragility can mean is *"the
population might be merely inconclusive rather than demonstrably too small."* It
cannot mean *"the gate should have been live."*

Per §2, a fragile verdict may not support a **go decision** on its own. This is
not a go decision — it is a negative, and it forecloses rather than licenses. The
fragility is reported because the rule requires it, and it is bounded above.

## Scope, per §3.3 — stated to preempt the ambiguous-evaluation-point class

Arm 3 is the **sparse tail-only adjacency** variant, so this negative retires
**that variant's feasibility at stratum granularity — not Layer 4 as such.** This
registration neither retires nor licenses a binary-adjacency Layer 4; that branch
lies outside its scope and requires its own fresh registration before any go
decision.

No bar-lowering, no §2 re-derivation, no substitute criterion without an entirely
fresh registration.

## Carried forward unchanged

- **[P-15] fragility channel: DISCHARGED mechanically** — the two-row report at
  `c*_applied` 500 and 813 dropped 0 pairs at both, rows byte-identical.
- **[P-10] retrofit guard: did not activate** — it is conditional on LIVE. On the
  registration-named strata alone the row was INDETERMINATE (65 clusters, 136
  items), recorded regardless.
- **208 of 357 qualifying pairs (58%) appear in no holdout deck**, the largest gap
  between the registered ceiling and the evaluable one.

## Reproducibility

- The split reproduces gate6's **deck for deck** (3,664 / 916), asserted at run
  time rather than trusted; pool 3,356; index 4,461.
- Training is **deterministic under seed 42**: two independent 60-epoch runs
  agreed on loss at all 11 logged epochs and on the final value (2.7876).
- `gate6_eligibility.py` re-run after every registration edit still returns
  357 / 149 / 346 / 208 and INCONCLUSIVE.
- The re-implemented text encoder reproduces the stored table at **cosine
  1.000000** over 24 known cards; a mismatch aborts rather than approximates.

## What this does NOT do

**It does not sign §4.** Item 2's independent verification is still outstanding,
and its object was retargeted (rev. 10) from the original five-line derivation —
now known defective — to **the repair**. The §3 verdict above rests on
`n_min ≈ z²·p_disc/δ²`, which is precisely the arithmetic under repair. The
checks archived in `pilot_p9_verification_v1.json` are that repair's *input*, not
its signature.

**The verdict is robust to the outstanding item in the direction that matters.**
Under the exact bar the negative holds by a wider margin (530 > 497.6), and under
Connor's analytic form it would hold by slightly less; all three agree at
[P-6] = 0.05. But the signature is a registered requirement and it is not
discharged here.
