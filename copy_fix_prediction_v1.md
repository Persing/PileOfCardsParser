# COPY-route fix — registered prediction (BEFORE the patch)

> **Evidence grade: TESTIMONY-STRENGTH.** This prediction ships no `.json` and
> has no `score_*.py`; the three later repairs have both. The *count* is
> reconstructible from the decomposition below (6 + 22 = 28), but the
> *membership* is never enumerated — and set equality is what the PASS claims.
> Deliberately **not** reconstructed: see `copy_fix_evidence_grade_v1.md`.
> Nothing below is revised.

**Registered 2026-08-04, before any code change.** Baseline detector at
`0050be8`. Population: `gate_population_v1.json`
(sha256 `e05fed2f4b1cf9ef9fafcbd365fd7f52b19e24da25f1a32c913909e971f5968e`,
1,050 pairs).

## The bug

The COPY route added in the branch merge (`7575658`) sits behind
`_token_line_repeatable`. That predicate is **False** for one-shot spells, so
`Twinflame`, `Molten Duplication`, `Helm of the Host` and their class supply
nothing at all; only Kiki-Jiki's `{T}:` line passes.

**In a two-card combo the repeatability comes from the PARTNER.** Dualcaster
Mage copies Twinflame, which re-creates the token. Asking whether the token
line is self-repeatable tests whether ONE card is an engine, not whether TWO
cards close a loop — the wrong question for a pairwise population, and §6's
repeatable-gate lesson inverted.

## Why this fix goes first

It is the only piece of coverage work whose expected effect is **knowable
before doing it**. That makes it a calibration test of the autopsy taxonomy
itself: if the miss categories predict recovery here, they can be trusted to
scope the expensive vocabulary work; if they don't, the taxonomy is descriptive
only and step 2 of the coverage plan needs rethinking before it starts.

## The prediction

Measured on the frozen population at `0050be8`, before the patch:

| quantity | value |
|---|---|
| `blocked_selfscope` misses | 35 |
| **of those, explained by the COPY gate** | **28** |
| not explained by the COPY gate | 7 |

"Explained" = the blocking producer has an oracle line matching `_COPY_TOKEN`
that fails `_token_line_repeatable`. The 28 are driven by Rite of Replication,
Heat Shimmer, Progenitor Mimic (2 pairs each) and 22 further one-shot copy
spells at one pair apiece.

> **PREDICTION.** Patching `_token_line_repeatable` so a COPY supply does not
> require self-repeatability recovers **28 pairs, and specifically those 28**.
> r moves **31.0% → 33.6%** (325 → 353 of 1,050).

**Pass** = the recovered set equals the predicted set. **Partial** = recovered
count is right but membership differs — the taxonomy predicts volume, not
identity. **Fail** = neither.

Also registered, so a partial result cannot be narrated as a pass:

- The 7 unexplained pairs (`Dualcaster Mage + Ghostly Flicker`,
  `+ Starfall Invocation`, `+ Necromantic Selection`, `Displace + Dualcaster
  Mage`, `Starfield of Nyx + Touch the Spirit Realm`, `Abdel Adrian +
  Necromancy`, `Derevi + Najeela`) are **not** expected to recover. If they do,
  the fix is doing something broader than described and needs re-diagnosis.
- **`blocked_cost` (9 pairs) is NOT part of this prediction.** Those are
  activated-cost payability blocks (`Purphoros + The World Tree`,
  `Eldrazi Displacer + Intruder Alarm`) and are unrelated to COPY. An earlier
  framing folded them in with the selfscope pairs as "the actionable 44"; the
  COPY fix addresses 28 of that 44, not all of it. The cost gate needs its own
  ruling.
- **FP must not rise.** Re-run `eval_chain_detector.py --sample 3000`; CYCLE FP
  is 8/3,000 at baseline. A recall gain bought with FP is not a recovery.

## After the fix

r = 33.6% would leave **172 more pairs** needed for the r-gate's 50%
(525 of 1,050). 354 misses are tail-shaped, so the gate stays arithmetically
reachable through tail-landing recoveries alone.

**This document is not a gate.** It does not amend `gates_registration_v1.md`,
whose thresholds and population are frozen. It is a prediction about a repair,
registered in advance so the repair can be scored rather than described.
