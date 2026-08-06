# Arm-3-lite — construction handoff

**Written 2026-08-06 at commit `bf62e9c`, branch `claude/level2-inventory-frontier-freeze` (pushed).** Everything needed to build and run [Q-6]'s arm-3-lite without re-deriving this session. Read this first; then `level2_prereg_addendum_v1.md` for the binding rules.

---

## 1. Why it exists, and what it decides

Level 2 ran to a terminal state: **FRAGILE-FRONTIER** (`level2_a4_result_v1.md`). Per B§3 a fragile frontier **may not anchor a collection budget on its own**, so *collecting more decks is not by itself a route to reopening the sub-goal.*

**[Q-6]'s arm-3-lite is now the only path that tightens the bar.** The bar is `n_min = z²·p_disc/δ²`, and `p_disc` is currently a **worst-case bound** (`p_disc ≤ 2·p₀ᵁᶜᴸ + δ`) rather than a measurement. Arm-3-lite **measures** discordance directly. If the measured value lands below the window in §2, **the current 4,580-deck corpus is already sufficient** and no collection is needed at all.

That is the whole point: this is the one measurement that could make the existing corpus enough.

---

## 2. The target window — what arm-3-lite must beat

Computed at `k = 1` (today's corpus) from `level2_step2_frontier.py`, exclusion haircut applied:

| ICC assumption | ceiling n_eff | crosses if measured p_disc ≤ |
|---|---|---|
| low (generous, 0.1034) | 265.9 | **0.1075** |
| **primary (0.1974)** | **238.8** | **0.0965** |
| high (conservative, 0.2366) | 229.0 | **0.0926** |

**The bound now in force is `2 × 0.09108 + 0.05 = 0.2322`** — using A4's measured whole-deck p₀ᵁᶜᴸ, which is the regime that applies. So the window sits **2.3–2.6× below the bound**, and that gap is exactly the headroom a direct measurement can recover.

**Prior on where it lands:** the architectural expectation is that arm 3 touches ~2.4% of pairs, putting measured `p_disc` plausibly in **0.06–0.12** — genuinely straddling the window. This is decisive either way, which is why it is worth building.

Per **A18**, consume this exit-asymmetrically: a claim that *today's corpus suffices* must hold at the **conservative** end (0.0926), not the generous one.

---

## 3. The architecture problem, and the injection point

`Recommender` (`project_to_use_for_cached_data/MagicSpike/model.py`, **never modify it**) is a two-tower model:

```python
z = deck_tower(card_tower(context))     # (B, d_model), L2-normalised
scores = pool_tab @ z                    # (n_pool,) — bilinear, one vector per deck
```

**The deck collapses to a single vector `z` BEFORE any candidate is seen.** There is no term depending jointly on (individual context card, candidate). That is precisely why memory records arm 3 as "needs architecture" while arm 2 was only "a wider struct matrix" — arm 2 widened `d_struct`, which `CardTower` reads generically; arm 3 needs a term the two-tower form cannot express.

**The "lite" resolution: inject at SCORING time, not inside the towers.**

```
s(c) = z·e_c  +  λ · Σ_{x ∈ context} A[x, c]
```

- `A` is the frozen detector adjacency over the [P-16] pool (§5).
- `λ` is the only new parameter (or one per edge kind — `EDGE_EVENT`, `EDGE_RESOURCE`, `EDGE_ENABLE` — giving 3).
- **Both towers stay byte-identical.** The term is a residual added to the logits, so arm 2 is exactly arm 3 with λ = 0 — which makes the two arms *paired by construction*, and A28's pairing lesson (§7) says that is worth a great deal.

Training: add the same term to the logits inside `info_nce_in_batch`'s in-batch negatives. Evaluation: add it to `scores` before the eligibility mask and ranking.

**Do not** implement this by editing `model.py`, `data.py` or `loss.py`. Wrap them, exactly as `level2_device_arm.py` wraps them for CUDA — the CPU baseline's bit-for-bit reproduction was established against the current bytes and is a registered asset.

---

## 4. Cost model — measured 2026-08-06 on the RTX 4090

| component | measured |
|---|---|
| arm-2 training, 60 epochs, 1.00× | **55 s** (0.92 s/epoch × 114 batches) |
| eval pass, 9,045 items | **11 s** (1.17 ms/item; batch-1, launch-overhead bound) |
| `CD.build_profiles()`, 29,601 cards | **16 s**, one-off |
| `CD.detect()` | **0.004 ms/pair** random, **0.008 ms/pair** on edge-bearing certified pairs |
| full pool adjacency, 5,140,821 pairs | **21–41 s** single-core, one-off |

**Estimated total for [Q-6] at A17's 4-seed default: ~10–12 minutes GPU.** If arm-3-lite needs a real cross-attention layer instead of the residual form, 3–5× on training → **~25–40 minutes**. Under an hour either way.

**Runtime is not the constraint — implementation is.** Budget the time for writing the wrapper, registering the design, and verifying; the compute is a coffee break.

---

## 5. The adjacency must be a frozen artifact

`gates_registration_v1.md` §1: *any script computing gate arithmetic MUST load the artifact; re-deriving from the recipe is not permitted.* The adjacency is exactly the kind of expensive-looking input that invites a shortcut, and it is cheap enough (§4) that there is no excuse.

**Build it once, publish through `gate_artifacts.publish_derived`, load through `gate_artifacts.load_derived` thereafter.** The loader is the verifier.

```python
import chain_detector as CD
from chain_detector import H
profiles = CD.build_profiles(list(H.cards_with_oracle()))   # 29,601 cards, 16s
edges = CD.detect([profiles[a], profiles[b]])['edges']       # per pair
```

Restrict to the [P-16] pool: 3,207 of the 3,356 pool cards have profiles — **record the 149 that do not**, they are a scoreability gap of exactly F1's class.

---

## 6. What MUST be registered BEFORE it runs

This programme's entire discipline is that method decisions precede data. Non-negotiable:

1. **λ's fitting procedure needs a permitted/forbidden source.** A λ tuned on the discordance it feeds would be the tightest possible instance of the class this programme keeps catching. Register it as fitted on **training** decks only, or fixed a priori, and forbid any value selected after seeing `p_disc`.
2. **Seed policy: 4 seeds minimum (A17).** A14 measured the raw p₀ seed lottery at ±12%; A16 gives the run-level contrast sd as 0.0105 = 21% of δ_min at one seed, 10.6% at four.
3. **Pair the arms (A28).** Arm 2 is arm 3 with λ = 0, so score both from the *same trained weights where possible*, or at minimum the same seeds and same items. The A4 measurement got a 0.95% ratio spread out of a ±12% nuisance term purely by pairing; discordance is a within-item contrast and should be built the same way.
4. **Triple every p₀-family statistic (A19):** `(regime, device, seed-policy)`. The regime here must be **whole_deck**, matching A4 — not `P18_curriculum`.
5. **Register the expected value and the decision rule before running**, including which end of the window (A18: conservative) a sufficiency claim must clear.
6. **Verdict-protection:** nothing in [Q-6] re-scores Level 1 or the Level-2 terminal state. It supplies a *tighter bar* for a future registration.

---

## 7. Hard-won lessons that will bite

- **Pairing is this system's single highest-leverage design move.** Four wins now: the McNemar test choice, the seed-paired arm proposal, A14's remedy, and A4's regime ratio. **Nuisance variance here is huge and pairable — construct every contrast as a within-something ratio before computing any sample size.**
- **Training loss does not predict p₀** (A14): 0.5% loss difference ↔ 33% p₀ difference. Never screen or select runs on loss.
- **Training is bit-for-bit deterministic under a fixed seed** — replicates require *different seeds*, not reruns.
- **Inference-side quantities are device-exact; training-side quantities inherit a fresh draw** (A12). ICC_pair reproduced across CPU/CUDA at delta exactly 0. The metric binarizes at rank ≤ 10, so float noise only matters at near-ties.
- **A control that passes by cancellation has verified nothing** (A24). Two ~8% errors in opposite directions nearly cancelled at the Step-2 control point and hid a denomination bug for a full cycle.
- **Watch units.** A25 was numerically wrong for a cycle by treating a p₀ᵁᶜᴸ multiplier as a bar multiplier — δ damps between them.

---

## 8. Environment

| | |
|---|---|
| worktree | `.claude/worktrees/subgoal-interaction-signal-a1a65a`, branch `claude/level2-inventory-frontier-freeze` |
| CPU env | system python, `torch 2.6.0+cpu` — **reproduces the registered checkpoint bit-for-bit; a registered asset. Never upgrade in place.** |
| GPU env | `.venv-gpu/Scripts/python.exe`, `torch 2.6.0+cu124`, numpy 2.2.6, scipy 1.15.3. Gitignored; rebuild command is in `.gitignore`. |
| data paths | resolve upward to the main checkout automatically (`_repo_root()` finds `project_to_use_for_cached_data/`) |
| gitignored inputs needed | `pilot_arm2_model.pt`, `pilot_struct_arm2.npy`, `pilot_text_emb.npy`, `pilot_items_v1.jsonl`, `scryfall_corpus_full.json` — copy from the main checkout; they exist in exactly one place and no commit protects them |
| env trap | `torchvision 0.23.0` mismatches `torch 2.6.0`, breaking `sentence-transformers`. Not needed here (embeddings are precomputed), but do not "fix" it. |

**Verify before trusting anything:** `python level2_verify_inventory.py` (must exit 0 — asserts Part A's tags, the frozen B§0–B§1 digest `f2c86b63…`, and that no Q-row carries a value) and `python gate_artifacts.py` (all artifacts OK).

---

## 9. Numbers arm-3-lite's result is measured against

| quantity | value | source |
|---|---|---|
| δ_min | 0.05 | [P-6] |
| z² | 6.182557232019766 | [P-7]/[P-8] |
| bar constant z²/δ² | 2473.0229 (**at δ=0.05 only**) | derived |
| p₀ᵁᶜᴸ, curriculum, seed-42 | 0.07560 | registered, `pilot_verdict_v1.json` |
| **p₀ᵁᶜᴸ, whole-deck, 4-seed** | **0.09108** | **A4, `level2_a4_regime_v1.json`** |
| regime multiplier m | 1.2077 (sd 0.0114) | A4 |
| p_disc bound now in force | **0.2322** | 2×0.09108+0.05 |
| ICC_pair | 0.1974 (interval 0.1034–0.2366) | Step 1 |
| ceiling at k=1, haircut | 238.8 n_eff (primary ICC) | Step 2 |
| qualifying pairs / C_max | 357 / **265** (92 never co-occur) | [Q-2], measured |
| **target: crosses today if p_disc ≤** | **0.0926 (conservative) … 0.1075 (generous)** | §2 |

---

## 10. File map

**Registrations (read in this order):** `level2_inventory_and_frontier_v1.md` (frozen; Part A final, B§0/B§1 frozen, B§2 unfilled) → `level2_prereg_addendum_v1.md` ([Q-7]/[Q-8] + Amendments 1–11, i.e. A1–A32).

**Results:** `level2_step1_result_v1.md` (ICC_pair) · `level2_step1b_result_v1.md` ([Q-1]/[Q-3] curves) · `level2_device_arm_result_v1.md` (A12 EQUIVALENT) · `level2_step2_result_v1.md` (frontier) · `level2_a4_result_v1.md` (**terminal state**).

**Scripts:** `level2_verify_inventory.py` · `level2_step1_icc_pair.py` · `level2_step1b_subsample.py` · `level2_step1b_replicates.py` · `level2_device_arm.py` (**the CUDA wrapper pattern to copy**) · `level2_device_verdict.py` · `level2_step2_frontier.py` · `level2_a4_regime.py`.

**Artifacts (all digest-verified via `gate_artifacts.verify_all`):** `level2_partA_verification_v1.json` · `level2_icc_pair_v1.json` · `level2_subsample_v1.json` · `level2_replicates_v1.json` · `level2_device_arm_v1.json` · `level2_frontier_v1.json` · `level2_a4_regime_v1.json`.

**Outstanding besides [Q-6]:** A20 gate item 4 (A16's mixed power model — bounded at +7% bar with 4 seeds, not discharged) and A27 (the named verifier's re-execution of `level2_step2_frontier.py`, currently discharged by consistency checks only).
