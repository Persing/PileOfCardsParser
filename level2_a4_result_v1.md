# A4 — the regime-consistent p₀ (RESULT), and B§3's terminal state

Run 2026-08-06 under Amendment 10's A28 design, registered at `51bf700` before any number existed. Script `level2_a4_regime.py`; artifact `level2_a4_regime_v1.json`. Triple per A19: **(whole_deck, CUDA, 4-seed)**.

## Result

| seed | curriculum p₀ᵁᶜᴸ | whole-deck p₀ᵁᶜᴸ | paired m |
|---|---|---|---|
| 42 | 0.08028 | 0.09730 | 1.2120 |
| 43 | — | 0.09010 | 1.2069 |
| 44 | 0.07155 | 0.08726 | 1.2196 |
| 45 | 0.07517 | 0.08964 | 1.1925 |

> ## **m = 1.2077 (sd 0.0114, range 1.1925–1.2196). The registered prediction MISSED. B§3 TERMINAL STATE: FRAGILE-FRONTIER.**

**The pairing worked exactly as A28.3 registered it to.** The raw p₀ seed lottery is ±12% (A14); the paired ratio's spread is **0.95%**. Had this been measured unpaired against the registered p₀ᵁᶜᴸ, a ±12% nuisance term would have sat on top of a decision boundary with ~2% of margin — the measurement would have been worthless.

## The prediction missed, and the reason is the caveat that travelled with it

A25 registered **m ∈ [1.4, 2.0]**, based on the certified-item descriptive figures (0.118–0.169 against 0.0693, ratios 1.70–2.44). **Measured: 1.2077 — well below.**

**The caveat attached to that prediction was right while its point estimate was wrong.** A25 stated that A4 measures *bulk* items, not certified ones, and that *"the regime boost's transfer from certified to bulk is precisely the unmeasured quantity."* It is now measured: **the boost does not transfer at full strength.** Whole-deck context helps most where the partner is a genuine combo piece, and much less on an average masked card — a real result about the mechanism, not merely an input to the frontier.

## Terminal state, and A25's table was numerically wrong

**Corrected survivable m by seed policy** (computed numerically through the crossing function, not through a threshold algebra):

| seeds/arm | run-level bar × | survivable m | vs measured 1.2077 |
|---|---|---|---|
| 1 | 1.2730 | 0.8583 | FRAGILE |
| 4 | 1.0680 | 1.0865 | FRAGILE |
| 8 | 1.0340 | 1.1331 | FRAGILE |
| 16 | 1.0171 | 1.1574 | FRAGILE |
| **∞** | 1.0000 | **1.1828** | **FRAGILE** |

**A25 reported 0.906 / 1.143 / 1.192 for one / four / eight seeds. Those are wrong** — they were computed by treating a bisection output as a *bar* multiplier when it is a *p₀ᵁᶜᴸ* multiplier, and δ damps between the two. The corrected values are above.

**And one of A25's conclusions does not survive its own correction.** A25 claimed the multi-seed default was *"load-bearing for the terminal state."* At the measured m it is not: **no seed policy rescues REOPENING-CONDITION**, because m = 1.2077 exceeds even the infinite-seed ceiling of 1.1828. Multi-seed remains valuable — it tightens every other quantity and it is what made this measurement precise — but it is not decisive for *this* verdict. **The claim was true of the arithmetic A25 had and false of the arithmetic A25 should have had.**

**The margin is 2.1%.** m = 1.2077 against a hard ceiling of 1.1828. FRAGILE-FRONTIER is reached, but barely — and by a quantity measured to 0.95% precision, which is the only reason the verdict can be stated at all.

## What this means operationally

Per B§3, **a fragile frontier may not anchor a collection budget on its own.** So:

- **Collecting decks is not, by itself, a route to reopening.** The crossing exists at the friendly end but not at the end A18 requires a named N to clear.
- **[Q-6]'s arm-3-lite route — measuring discordance directly rather than bounding it — is now the only path that tightens the bar back down.** That was registered in B§0.4 as the consequence of an empty frontier; it arrives instead as the consequence of a fragile one, and the re-ranking of [Q-6] from optional design improvement to binding decision stands.
- The measured whole-deck p₀ᵁᶜᴸ is **0.09108**, and any future bar built in that regime should use it with its triple attached.

## Gate status

A20's five items: **1 discharged** (A22), **2 DISCHARGED HERE**, **3 discharged** (A18 applied throughout), **4 bounded not discharged** (A16's mixed model), **5 discharged** (B§0.4 computed first).

**B§2 remains unfilled.** Item 4 is still outstanding, and the terminal state now depends on it in the opposite direction from before — a mixed power model raises the bar further, which deepens FRAGILE rather than threatening REOPENING. Filling B§2 is the fresh registration's act, not this one's.
