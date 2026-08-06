# Amendment 17 — the registered estimation (RESULT), and a determinism finding

Run 2026-08-06 under the A50–A57 design, registered at `9215cdf` **before seed 46 existed**. Script `level2_arm3_estimation.py`; artifact `level2_arm3_estimation_v1.json` (`5acc0101919002b6…`). Triple per A19: **(whole_deck, CUDA, 16-seed)**.

## Result

| quantity | value |
|---|---|
| **δ̂** | **+0.11651** over S = 16 fresh seeds 46–61 |
| per-seed range | +0.05556 … +0.15123 |
| s_run | 0.02432 on 15 df |
| SE_item (exact) | 0.02319 — b̄ 11.56, c̄ 49.31, n 324 |
| SE_run | 0.00608 — **6.4% of total variance** |

| estimator | 95% interval | LB vs δ_min |
|---|---|---|
| **component-wise t₁₅ — PRIMARY** | **[+0.06924, +0.16378]** | **CLEARS** |
| Satterthwaite (ν = 335) | [+0.06935, +0.16368] | CLEARS |
| plug-in z | [+0.06952, +0.16351] | CLEARS |

> ## **A56 VERDICT: POSITIVE.** Arm-3-lite improves recall@10 by **+0.117 [0.069, 0.164]** on certified-pair items **with the synergy partner present in context**, under `(whole_deck, CUDA, 16-seed)`.

**This is the programme's first registrable positive result.**

## The prediction: expectation HIT, margin MISSED

A56 registered **δ̂ ∈ [0.080, 0.120]** — **HIT** at 0.11651.

A56 also registered **"POSITIVE but by a margin under 0.01."** The margin is **0.01924** — nearly double. **Recorded as a miss, not narrated into a hit.** The registration expected the claim to scrape through; it cleared comfortably.

**What A52's exclusion bought, and it was not nothing.** δ̂ drifted **+0.01620 above** the motivating four seeds (0.10031). Because the motivating seeds sat *below* the fresh estimate, excluding them cost the claim nothing — but that could not have been known in advance, and the exclusion is what makes the number readable as an estimate rather than as the draws that prompted it.

**All three estimators agree to 0.0003.** At S = 16 the run component fell to 6.4% of total variance, so the df dispute that would have decided the verdict at S = 4 — where the three split 2–1 — evaporated exactly as fixing S = 16 was meant to make it. **The registration's central design choice did the job it was chosen for.**

## Replication of the mechanism

- **λ̂ concentrates on `EDGE_EVENT` at every one of 16 fresh seeds** (0.3929–0.4454), with `resource` and `enable` near zero throughout. A50's confound caveat stands: `EDGE_EVENT` is the relation certified pairs were built from, so this licenses the gating argument and **not** the allocation.
- **Bulk net is negative at all 16 seeds** (−0.02764 … −0.01802). **The dilution structure is not a four-seed artifact** — arm 3 buys concentrated recall on certified pairs and pays a diffuse cost on the average masked card, at every seed tested.

---

## A58 — CUDA training is NOT bit-for-bit reproducible across reruns

**Found by accident and reported because it contradicts a stated property of this programme.** The first execution computed the full 16-seed estimate and then died in `publish_derived` on a `numpy.bool_` serialisation error — `numpy.float64` subclasses Python `float` and passes silently, `numpy.bool_` does not subclass `bool`. **No artifact was written; `publish_derived` was fail-closed and that is the behaviour it exists for.** The script was fixed and re-run identically.

**It did not reproduce.**

| | |
|---|---|
| seeds reproducing exactly | **3 of 16** |
| paired rerun sd | **0.00926** |
| between-seed sd | 0.02431 |
| ratio | **0.38** |
| δ̂, run 1 → run 2 | +0.11883 → +0.11651 (−0.00231) |

**The handoff's §7 claim — *"training is bit-for-bit deterministic under a fixed seed; replicates require different seeds, not reruns"* — is CPU-only. It does not hold on CUDA.** A12 recorded the adjacent fact that training-side quantities inherit a fresh draw, but scoped it to *cross-device* comparison; **the same-device rerun case was never tested**, and `torch.manual_seed` fixes the RNG stream without fixing kernel reduction order.

**Four consequences, and the first is why the estimate survives:**

1. **`s_run` already absorbs it.** Each seed was trained *once*, so its net carries one draw of kernel noise as well as one draw of the seed lottery. The across-seed sd is therefore **total run-level variance**, not seed-only variance. **The published interval is not wrong and does not need widening.**
2. **But the quantity was misnamed.** What A51 calls `s_seed` is `s_run`. Renamed in the artifact and here; the estimator is unchanged.
3. **A57's verification obligation cannot be discharged by bit-exact re-execution.** *Registered:* the verifier re-executes and checks the interval's **stability, not its identity**. A re-execution landing within **±0.0046** of δ̂ (two rerun-SEs of the 16-seed mean) is consistent; outside that is a finding. **Run 1 versus run 2 differ by 0.00231 and are consistent by this rule** — which is the first application of it, on the only two executions that exist.
4. **Determinism is recoverable and is deliberately NOT applied retroactively.** `torch.use_deterministic_algorithms(True)` would fix kernel order, but enabling it now would make a third run differ from both existing ones in a new way. **Registered as a choice for future work, not a repair to this one.**

**Which run is the record, and it was not chosen.** Run 2 is published because it is the run that completed publication. It is also the **lower** of the two draws — the conservative one — and that is a coincidence, stated so it is not mistaken for a selection. Run 1's log is retained as `level2_estimation_run1.log.bak`. **Neither run was inspected before deciding which would be published; the first had no artifact to publish.**

## A59 — what this result does and does not license

**Licensed:**

- The magnitude claim in A50's exact words, with the partner-present conditional **inside the sentence**.
- The mechanism claim: edge structure carries recall value that a tags-only arm does not capture, on the population where the edges apply.
- The gating argument for §4's architecture — a scalar boost that helps concentratedly and hurts diffusely is the behavioural case for a term that learns *when* to apply.

**Not licensed:**

- **Any deployment recall number.** The partner is present by construction here and only sometimes in deployment.
- **λ̂'s allocation across edge kinds** (A50's confound).
- **Any transfer to a trained arm 3.** This is a scalar residual on frozen towers.
- **Any change to [Q-6]'s INSUFFICIENT verdict**, which stands. A δ = 0.05 test remains out of reach on this corpus; **this estimated a magnitude, it did not certify a 0.05 effect**, and A38's verdict protection is untouched.
- **Any B§2 row.** The frontier is still the fresh registration's act and A46's missing `p_disc` drift model still gates it.
