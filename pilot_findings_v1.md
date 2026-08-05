# Arm-2 Pilot — Findings

**2026-08-05.** Branch `claude/pilot-harness-build-sequence-28bbf7`, commits
`be54ed7` → `68cdef4`, forked from `worktree-producer-consumer-slice` at `3f93c86`.

This is the consolidated record. The formal verdict is `pilot_verdict_v1.md`; the
registered parameters are `pilot_prereg_v1.md`; the [P-9] enumeration is
`pilot_p9_verification_v1.json`. This document is what you would hand someone who
was not in the session.

---

## 0. The result, in one block

```
arm-2 recall@10   p₀      = 0.0693        627 / 9,045 items, 911 holdout decks
[P-19]/[P-21]     ICC_deck = 0.0987       DEFF 1.888 → n_eff 4,791
                  p₀ᵁᶜᴸ   = 0.07560       (naive item-count UCL 0.07384)
[P-9]             p_disc <= 0.20120       min(2·p₀ᵁᶜᴸ + 0.05, 1)
                  n_min   = 497.6 reg     530 exact
§3.2 ceiling              = 149 .. 346
```

**§3.3 NEGATIVE — the frozen population is too small to test the sub-goal at
stratum granularity.** The bar clears the ceiling at *both* ends, so the negative
holds regardless of where the ICC would have pinned n_eff. **The Stage-6 ICC
computation was never needed and arm 3 was never built.**

Scope, per §3.3: this retires the **sparse tail-only adjacency variant's**
feasibility — **not Layer 4 as such**.

---

## 1. The [P-9] derivation is defective. Its conclusion survives.

The most transferable finding. §4 item 2 had flagged this arithmetic for
independent verification and recorded the §3 verdict as resting on it. It was
checked, and it does not hold as stated.

Note 2 writes π = ½ + δ/(2·p_disc) and m ≈ z²·π(1−π)/(π−½)². Substituting its
**own** expressions — π(1−π) = (p²−δ²)/4p², (π−½)² = δ²/4p² — gives m =
z²(p²−δ²)/δ² and therefore

```
n = z²·(p_disc − δ²/p_disc) / δ²          not   n = z²·p_disc / δ²
```

The dropped term `−δ²/p_disc` is exactly what vanishes the bound: at the validity
floor p_disc = δ that form returns **n = 0**, infimum 0 over p_disc ∈ [δ,1]. So
`n_min ≥ z²/δ_min` **does not follow from note 2 plus note 5.**

Where the floor actually lands is **model-dependent**, because both normal
approximations break down at π→1 — precisely where the floor is evaluated:

| form | min over p_disc ∈ [δ,1] | vs the registered 124 |
|---|---|---|
| note 2's algebra, carried through | **0.0** | yields no bound at all |
| Connor (1987), one-sided | **121.5** | floor **not** valid |
| exact one-sided McNemar (conditional sign test) | **134** | floor **valid**, ~8% slack |

**Only the exact test rescues 124.** §3's INCONCLUSIVE stood under all three,
because max-achievable's tighter end (149) exceeds every candidate floor — and
the error ran in the non-laundering direction: it could only ever *suppress* a
negative, never manufacture one.

**Ruled a repair, not a void.** The defect is statable without reference to any
measured number — which is the registered void test — but the criterion still
answers its question, so per §A.13's form it is a repair. The corrected analytic
form is **stated and unused**; nothing downstream consumes it.

**§4 item 2 remains outstanding with its object retargeted** from the original
five lines to the repair. The checks archived here are that repair's *input*, not
its signature.

---

## 2. Conservatism is direction-relative **per exit** — [P-20]

The registered form `z²·p_disc/δ²` sits at or below the exact requirement at
**all 173 grid points tested** (8–9% below where it matters). It is an
empirically validated **lower envelope**. That understatement is not uniformly
safe:

- **NEGATIVE** needs n_min > ceiling. A smaller bar is *harder* to exceed → makes
  the negative **harder**. Correct as specified; the smallest defensible bar is
  what [P-5] asks for.
- **LIVE** needs n_min ≤ ceiling. A smaller bar is *easier* to fall below → makes
  LIVE **easier**. There is a band where the approximation says ≤ 149 and the
  exact test says > 149, and declaring LIVE there certifies as adequately powered
  an experiment the defensible test would run underpowered.

**Rule: each exit is judged by the bar that disfavours it**, each against the
ceiling end that disfavours it too. Disagreements fall into the straddle band,
which already exists to absorb ambiguity — so no interpretive step is added.

| exit | bar | ceiling end | fires at |
|---|---|---|---|
| NEGATIVE | registered | 346 (item) | p₀ᵁᶜᴸ > **0.04495** |
| LIVE | exact | 149 (cluster) | p₀ᵁᶜᴸ ≤ **0.00287** |

This is the rev. 4 lesson resurfacing one level up. **It was registered and then
did not have to arbitrate** — both bars cleared 346 by a wide margin — which is
the right outcome for a rule that exists to remove an ambiguity rather than
create one.

---

## 3. Pseudo-replication, one level down — [P-21]

The parent spends two placeholders ([P-13], [P-19]) guarding the *main* eval
against clustered binary outcomes, and the pilot's own UCL initially ignored the
same effect. The 9,045 items cluster 10-per-deck across 911 decks; items from one
deck share a commander, a colour identity and a candidate pool.

A naive item-count Wilson UCL is too tight → p₀ᵁᶜᴸ biased low → n_min biased low
→ **LIVE-ward, the same asymmetric direction as [P-20]**.

Registered fix: `DEFF_pilot = 1 + 9·ICC_deck`, UCL taken at `n_eff = 9045/DEFF`.

**Measured: ICC_deck = 0.0987** — real, not zero. DEFF 1.888, n_eff 4,791,
clustered UCL **0.07560** against naive 0.07384. Under the naive UCL n_min would
have been 488.9 — still > 346, so **the correction did not change this verdict**.
It was registered because of *where* it could bite (small p̂, the regime where the
LIVE exit is live), not because of its typical size.

---

## 4. Fragility — FRAGILE, and bounded above

δ\* at the measured p₀ᵁᶜᴸ: **0.0617** (item end), 0.1026 (cluster end). Signed
distance **[P-6] − δ\* = −0.0117**. δ\* lies inside [P-14], which is the
registered definition of fragile.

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

**"Fragile" alone is uninformative; the bound is the finding.** Across the whole
registered range the verdict flips only **NEGATIVE ↔ STRADDLE — never LIVE**. At
the most permissive endpoint (δ = 0.10, the strategic-threshold framing) the bar
is still 155.3 against a cluster end of 149. So the worst the fragility can mean
is *"the population might be merely inconclusive rather than demonstrably too
small"* — never *"the gate should have been live."*

A fragile verdict may not support a **go decision**. This is a negative; it
forecloses rather than licenses.

---

## 5. The cost estimate was wrong in both directions

§2 note 3 said arm 2 "requires only detector tags, which exist." Note 6 corrected
that as false and called the pilot a multi-week build. **Note 6 overcorrected.**

- `Recommender.__init__` reads `d_struct` from `struct.shape[1]`
  (`model.py:80`), so **arm 2 is a wider struct matrix, not an architecture
  change.** 19-D registered block ⊕ 56 tag dims = width 75.
- Training: 114 batches/epoch, 60 epochs, CPU, **~16 minutes**.
- The name→oracle_id join is **lossless** (0 of 4,461 unresolved).
- **Only arm 3 needs architecture** — `Recommender` genuinely has no injection
  point for pairwise structure, and no adjacency is materialised anywhere in the
  program. That part of note 6 stands.

**[P-6] was deliberately NOT revised downward** on the strength of this. A
measured build cost is an external referent and therefore a permitted source in
principle — but revising δ_min *after* §3, in the direction that eases LIVE, is
the forbidden post-hoc move. The real cost is on record; the threshold is not
touched.

---

## 6. Findings that outlive the verdict

**The identity join is asymmetric, and the weaker key is the registered one.**

| join | resolves (of 4,461) |
|---|---|
| oracle_id → `card_index` | 3,690 |
| name → `card_index` | **4,006** (strict superset) |
| disagreements where both resolve | **0** |

The 316 name-only rows are cards whose oracle_id in `card_features.parquet`
differs from the current Scryfall dump's — an older dump, not an identity
mismatch. oracle_id stays primary, name is the fallback, and the
zero-disagreement invariant is **asserted at run time** rather than trusted.
Backfill: 455 rows, 65 of them in the scored pool.

*Correction on record:* an earlier probe read the in-pool gap as 301, measured
against `card_index.json` — which omits the ~78 commanders and forces the
oracle_id path. The real figure is 65. The rule never changed; only the count was
wrong.

**The detector corpus has a coverage hole that no normalisation closes.**
`scryfall_corpus_full.json` (29,911 entries) carries **no MDFC/split names, no
vanilla cards with empty oracle text, and no token names**. Of 4,461 index rows,
231 take an all-zero tag block. A front-face fallback was **measured** to recover
**0** — the next reader need not retry it. Within the 3,356 scored pool: 102
MDFC/split (genuine feature loss, 3.0%) and 47 plain names (vanilla lands,
tokens — an empty block is *correct* there). Direction: an empty block weakens
arm 2 → lowers p₀ → **LIVE-ward**. Disclosed, not repaired, because repairing it
means extending an artifact four other gates were computed against.

**Training is deterministic under seed 42.** Two independent 60-epoch runs agreed
on loss at all 11 logged epochs and on the final value (2.7876). Worth knowing
before anyone attributes a future difference to a code change.

**Sampling 10 items/deck draws with replacement.** 65 of 9,110 draws were exact
duplicates — the same masked task scored twice, correlated 1.0 by construction,
which would have inflated exactly the `ICC_deck` that [P-21] depends on. Dropped
mechanically. Five holdout decks carry fewer than two pool cards and produce no
items. Realised total: **9,045 over 911 decks**, not the arithmetic 9,160.

**208 of 357 qualifying pairs (58%) appear in no holdout deck at all** — carried
forward from §3, still the largest gap between the ceiling as registered and the
ceiling as evaluable.

---

## 7. Environment traps (both pre-existing)

**`sentence-transformers` cannot load.** torchvision 0.23.0 is mismatched against
torch 2.6.0 (`RuntimeError: operator torchvision::nms does not exist`), and
transformers imports it lazily for vision models. Workaround touching nothing
shared: `sys.modules.setdefault('torchvision', None)` before importing
transformers. The shared interpreter was **not** repaired — that would reach
outside this project.

The saved encoder is only Transformer → mean-pool → L2-norm per its own
`modules.json`, so re-implementing it is safe **when verified**: it reproduced
stored rows at **cosine 1.000000** over 24 known cards, and a mismatch aborts the
backfill rather than writing approximate features.

**A NUL byte can land inside a written string literal.** `Read` renders it
invisibly and Python reports a bogus unterminated-string error two lines away.
When a syntax error makes no sense, check
`open(p,'rb').read().count(b'\x00')`. Every file written this session was
scanned; one occurrence, caught and patched.

**Two gitignored inputs must be copied into a fresh worktree** before the gates
run: `scryfall_corpus_full.json` and `spellbook_eval_set.json`.
`gate6_eligibility.py` dies on the second with a bare `FileNotFoundError`. Both
were hash-verified as byte-identical to the slice worktree's copies.

---

## 8. Verification performed

1. Artifact sweep (`gate_artifacts.py`) clean before and after every registration
   edit.
2. Split asserted **identical to `gate6_eligibility.load_split()` deck for
   deck** — 3,664 / 916, pool 3,356, index 4,461. Not decoration: a drifted split
   would be compared against a ceiling computed on the other one.
3. `gate6_eligibility.py` re-run after every edit still returns
   **357 / 149 / 346 / 208, INCONCLUSIVE**, δ\*_floor 0.0415, FRAGILE.
4. Join audit: 0 unresolved names, 0 join disagreements, 455 backfilled, 0
   lacking a Scryfall record.
5. Encoder verified against stored rows (cosine 1.000000).
6. Contamination check ([P-3] / `features.py:24-26`): max |r| between any struct
   column and a popularity proxy — popularity 0.187, edhrec_rank 0.498,
   salt_score 0.351. The real guarantee is structural (the matrix is built from
   two sources, neither of which reads those columns); the correlation test is
   the backstop against a literal monotone image.
7. NUL scan across every file written.

---

## 9. What remains open

**§4 is UNSIGNED.** Item 2's object is now the rev. 10 repair — the corrected
analytic form stated-and-unused, the registered formula re-justified as an
empirically validated lower envelope with the enumeration archived, the
model-dependence of the 124 floor (0 / 121.5 / 134) recorded, and the [P-20]
exit-asymmetry rule. The §3.3 verdict rests on precisely that arithmetic. The
checks here are its input, not its signature.

**The verdict is robust to that item in the direction that matters** — under the
exact bar the negative holds by a wider margin (530 > 497.6), and all three forms
agree at [P-6] = 0.05. But the signature is a registered requirement and is not
discharged.

**The two branches are unmerged.** The gate work is on
`worktree-producer-consumer-slice`; the pilot is on
`claude/pilot-harness-build-sequence-28bbf7`, which carries the rev. 10/11
registration, `pilot_prereg_v1.md` and the verdict.

**[P-22] defers a real question to arm 3's registration:** whether the control arm
should carry everything the graph arm carries *except* the pairing. Arm 2 was
built to [P-3] literally — produces/consumes indicators only, Profile booleans
excluded. If arm 3 is ever registered, part of any advantage it shows could be
per-card information arm 2 was denied rather than structure. Written down before
any result existed so that raising it later cannot be a response to an outcome.
