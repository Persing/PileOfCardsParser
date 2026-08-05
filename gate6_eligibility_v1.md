# §3 Eligibility — result

**Computed 2026-08-05**, after §1 froze (`eb30189`) and §2 filled (`80571c0`).
Script `gate6_eligibility.py`; artifact `gate6_eligibility_v1.json`.

## Verdict

> ## STAGE 1 — **INCONCLUSIVE**, and **FRAGILE**
>
> Max-achievable is **149–346** in [P-13] effective units against
> **n_min^LB = 124**. Both ends sit above the bar, so the validity floor
> **cannot establish the §3.3 negative**, and per the two-stage rule registered
> before this ran, **the arm-2 pilot becomes necessary.**
>
> **This is not a LIVE verdict and may not be narrated into one.** The floor is
> a one-directional test: it can prove a population too small, never that it is
> large enough.

## The numbers

Bar: `n_min^LB = ceil(z²/δ_min) = ceil(6.182557/0.05) = 124`, valid for **every** p₀.

**[P-15] `c*_applied` = 500 (primary):**

| row | pairs | clusters | items | absent from holdout | verdict |
|---|---|---|---|---|---|
| union, landing **lower** | 357 | **149** | **346** | 208 | INCONCLUSIVE |
| union, landing **upper** | 600 | 236 | 520 | 364 | INCONCLUSIVE |
| named-only (retrofit guard) | 166 | 65 | 136 | 101 | INDETERMINATE |

Detector state: 437 of 1,050 caught, **181 landing in the [P-10] union**; 613
missed, 419 reachable, **176 mapping into the union**. Split: 3,664 training /
916 holdout decks.

## Three findings that outlive the verdict

**1. The [P-15] fragility channel is discharged — mechanically, exactly as designed.**
The two-row report at 500 and 813 was registered *before* the certified
co-occurrence distribution was ever inspected. Result: **0 pairs dropped at
either threshold**, so the two rows are byte-identical. The fragility that
justified the whole two-row apparatus **does not bite at all** — no certified
pair in the union co-occurs in even 500 of 3,664 training decks. Recording the
rule in advance cost nothing and settled it without an interpretive step.

**2. 208 of 357 qualifying pairs (58%) never appear in the holdout at all**, so
they contribute *zero* evaluable observations. This is why the effective-*n*
lower end is 149 clusters rather than 357 pairs, and it is the single largest
gap between the ceiling as registered ("certified pairs landing in the union")
and the ceiling as *evaluable*. A perfect-recovery ceiling counts pairs the
experiment could never score.

**3. The verdict is FRAGILE on the δ channel.** δ\*_floor is **0.0415** at the
cluster end and **0.0179** at the item end. [P-6] = 0.05 sits only **+0.0085**
above the cluster-end δ\*, and the [P-14] range [0.02, 0.10] **contains** it —
which is the registered definition of fragile. Concretely: at δ_min = 0.04 the
bar rises to 155 and the cluster end (149) falls below it; the outcome would
straddle. **The inconclusiveness is itself near a boundary.**

## What this does and does not license

- **Does not license a go decision.** Nothing here is a LIVE verdict, and §2's
  rule that *a fragile verdict may not support a go decision on its own* applies
  on top.
- **Does not retire anything.** The §3.3 negative was not established, so the
  sparse tail-only adjacency variant's feasibility remains open.
- **Does require the arm-2 pilot** to go further — and §2 note 6 corrected the
  cost of that: the detector tags exist, but the harness does not. No arm
  registry, no adjacency ever materialised, no name→oracle_id join, and the
  existing recall harness runs on the wrong corpus. That is a multi-week build.
- **The [P-10] retrofit guard did not activate**, since it is conditional on a
  LIVE verdict. Recorded anyway: on the registration-named strata alone the row
  is INDETERMINATE (65 clusters, 136 items), so a LIVE verdict on the wide list
  would *not* have survived the guard cleanly.

## Caveats, both disclosed rather than absorbed

**The misses-side landing estimate is structurally incomplete.** `PRODUCES_MAP`
can emit only 13 stratum names, and **six of [P-10]'s fourteen members are not
among them** — `ATTACKS`, `DAMAGE_TAKEN`, `COMBAT_DAMAGE_DEALT`, `FODDER`,
`mixed-events`, `(mixed kinds)`. A missed pair can never be scored as landing
there however it would really land, so the mapped count is a **lower bound**,
and understating the ceiling makes the negative *easier*. The upper row (every
reachable miss) bounds it from the other side and returns the same verdict, so
this does not change the outcome here.

**A bug found and fixed mid-computation, recorded because the fix changed the
verdict's basis.** The first run bounded effective *n* by `n_pairs ≤ n_eff ≤
n_items` and printed `items 346 < pairs 357` — impossible under that bound, and
the tell. The lower end is the **cluster** count (pairs present in ≥1 holdout
deck), not the pair count. With the correct bound the primary row's lower end
is 149, not 357. The verdict label did not change, but δ\* moved from 0.0173 to
0.0415 and the fragility determination flipped from *not fragile* to **FRAGILE**
— so the error was load-bearing.
