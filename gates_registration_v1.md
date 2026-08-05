# Post-Coverage Gates — Registration v1 (FROZEN)

**Registered 2026-08-03, before task 2a, task 4 and task 3 were run.**
Ratified by Nick. Baselines measured at `f8e5ca4` (merged detector).
Supersedes Gate 2's retirement function, per `subgoal-interaction-signal.md`
§7 and Addendum B.

These gates exist because pooled Gate 2 is **structurally unre-passable by
coverage work** — settled by exact arithmetic in §A.8, not argued. Recovering
every missed certified pair moves pooled lift 1.5216 → 1.5233. A replacement
gate has to judge something undiluted.

**Nothing below may be revised after seeing task 2a, 4 or 3.** The whole point
of registering now is that all three inform how achievable these numbers are.
A change to the *detector* requires re-measuring the baselines (the Task −1
rule) but does **not** license changing the thresholds.

---

## 1. r-gate

**Population — FROZEN AS AN ARTIFACT, not a recipe (amended 2026-08-04).**

> `gate_population_v1.json` — 1,050 pairs
> sha256 `e05fed2f4b1cf9ef9fafcbd365fd7f52b19e24da25f1a32c913909e971f5968e`
> **canonical form: sha256 over LF-normalised UTF-8 bytes**
>
> **Any script computing gate arithmetic MUST load this file. Re-deriving the
> population from its recipe is not permitted.** Load it **only** through
> `gate_artifacts.load_population()`, which verifies before returning.

**Canonical form added 2026-08-04. This IMPLEMENTS the digest above; it adds no
policy and changes no number** (per the ratified guard principle: a guard that
implements frozen registered text is legitimate with disclosure; one that adds
new policy needs fresh registration). The digest was always over LF bytes —
only LF reproduces `e05fed2f…`, so the canonical form was never a choice, just
unstated. Leaving it unstated is what made the guard unverifiable in practice:
this repo runs `core.autocrlf=true`, so working copies are CRLF and a
raw-bytes verifier reports a mismatch on an intact artifact. That is worse than
a false alarm, because the indicated repair is to "fix" a file that was never
broken.

**A digest without its canonical form is under-specified, and an unverified
digest is documentation rather than a guard.** For the whole life of this
guard, nine scripts opened the population directly and none checked it — so the
decorative period carried both failure modes at once: a real corruption would
have passed silently, and the first verifier written would have raised on a
healthy file. Verification now lives **inside the access path**, because a
guard available at every call site and mandatory at none is not a guard.
`python gate_artifacts.py` sweeps every registered artifact.

The recipe that produced it, for provenance only: two-card Commander Spellbook
variants with both cards appearing in ≥20 decks of
`archidekt_census_popular.jsonl`, minus the pairs whose colour-identity-legal
universe leaves `nA`, `nB` or `nm` at zero. That last clause is why the recipe
is no longer authoritative: **A.5 instance #6** re-executed
"certified, both ≥20 decks" in a context that skipped it and scored 1,060
pairs against this gate's 1,050 — r printed 30.9% instead of 31.0%, gate
arithmetic 530/328/202 instead of 525/325/200.

That error was caught by §4a's checklist and *not prevented* by it, because a
checklist runs at review time while this class is committed at construction
time. Freezing the artifact makes the wrong population unrepresentable rather
than merely detectable. **A recipe re-derives; an artifact just is.**

Instance #5's lesson was *register the statistic and its scale*. Instance #6's
is **registered populations are files, not descriptions.**

If the constituent-pair probe (task 2a) motivates a gate on a broader
population, that is a **new registration with its own artifact and its own
number**, never an amendment to this one.

**Metric.** Fraction of that population for which `detect()` returns ≥1 edge.

**Baseline.** r = **31.0%** (325 / 1,050) at `f8e5ca4`.
(Pre-merge it was 34.3%; the merge traded pairwise breadth for precision.)

**PASS: r ≥ 50%.**

Rationale, recorded so a later reader can judge the choice rather than inherit
it: 50% is a ~60% relative gain on the baseline and means the majority of
certified pairs are found. It is deliberately **below** what §3's
statistical-power argument would want for an interpretable null — this gate
decides whether Layer 4 is worth *running*, not whether it will have full
power. A higher bar (65%) risks retiring Layer 4 for scope reasons rather than
signal reasons, which is §6's denominator error in gate form.

## 2. Stratum-gate

**PASS: at least one NAMED stratum with stratified lift ≥ 1.5 covering ≥ 15%
of the 1,050 certified pairs (≥ 158 pairs).**

**Ceiling, noted at registration:** Y is hard-bounded above by r — a stratum
cannot cover more certified pairs than the detector catches at all. At
r = 31.0% the ceiling is 31%, so Y = 15% asks the strong stratum to be roughly
half of what we currently catch. A stratum narrower than that is a curiosity,
not a basis for the weighted adjacency §4 contemplates.

**Named strata — fixed NOW, before task 4, so the claim cannot be
retrofitted.** Task 4 reports **every** one of these, flattering or not:

- **By kind:** `event`, `resource`, `enable`
- **By (kind, event)**, the taxonomy the merged detector actually emits:
  `event/ETB`, `event/DIES`, `event/PUT_INTO_GRAVEYARD`,
  `event/LEAVES_BATTLEFIELD`, `event/DAMAGE_DEALT`, `event/DRAW`,
  `event/SACRIFICE`, `event/LIFE_GAINED`, `event/DISCARD`, `event/LIFE_LOST`,
  `event/PUT_ONTO_BATTLEFIELD`, `resource/MANA`, `enable/UNTAP`,
  `enable/FODDER`
- **By entailment:** `event`-direct vs `event`-lattice-entailed
  (~6,987 / 4,875 on a 400k-pair sample)

**Method.** Stratified lift against the `neither` baseline, merged-cell keying
(arm merged before thresholding — the §A.3 bug), reported across the
`min_cell` ladder with coverage at each rung, exactly as §A.3 does.

## 3. Registered prediction for task 4 — dispersion, not labels

The earlier form ("non-quality strata near ~1.3") is **superseded**: it named
no strata in advance, so after the sweep any low result could be relabelled
"non-quality" and scored a hit. Registered instead:

> Over named strata holding **≥5% of our arm**:
> - **Dilution model:** at least one such stratum lifts **≥ 1.5** AND at least
>   one lifts **≤ 1.3**.
> - **Uniform-weak model:** all such strata fall within **[1.4, 1.6]**.

These are mutually exclusive and jointly cover the outcomes that matter. The
uniform result is a **clean miss for the dilution model** and removes the basis
for weighted adjacency in §4. Neither can be rescued by relabelling.

**Already excluded before the sweep, by §A.8's arithmetic:** a
*certified-combo-shaped* strong stratum. The ~898k non-certified edges pool at
1.520 against a 1.303 baseline, and backing the 325 certified pairs out of the
arm moves it only 1.5216 → 1.5200. So if a strong stratum exists it is on some
**other** axis. Task 4 is therefore not only "does a strong stratum exist" but
the first direct look at what our edge relation actually captures.

## 4. Retirement clause

The gates replace Gate 2's retirement function, not only its pass function.
Evaluated after coverage work:

| r-gate | stratum-gate | outcome |
|---|---|---|
| fail | fail | **Layer 4 RETIRED.** Neither enough coverage to make a null interpretable, nor a stratum worth handing a model. |
| pass | fail | **Layer 4 runs, binary adjacency only.** Weighted adjacency (§4) is off the table — no stratum earned the weight. |
| fail | pass | **Layer 4 DEFERRED, not retired.** The representation has something; the experiment lacks power. Returns to coverage work with the stratum as the target. |
| pass | pass | **Layer 4 runs, weighted adjacency permitted.** |

**Unconditional, per §4:** any Layer 4 run carries three arms — baseline /
tags-only control / tags+edges. A positive result without the tags-only arm
cannot be attributed to the graph and does not count.

**Unconditional, per §5:** recall only. Nothing here may be aggregated into a
deck-level vector and used as a strategy-distance metric. That is the falsified
probe (`Producer_Consumer_Graph_GoNoGo_v1.md`, NO-GO 2026-06-06).

## 4a. MANDATORY CHECK for any future registration (added 2026-08-03)

Added after the fifth instance of the population/scale error class — the fifth
being **inside this document**: §3's uniform band was written `[1.4, 1.6]`,
anchored to the arm's *pooled* 1.522, while the metric under test is
*stratified*, where the arm is 1.167. The band could not have been satisfied by
the world it was written to describe.

The class has now been committed by the modelling (A.5 #1, #2), the tooling
(#3), the interpretation (#4), and the registration itself (#5) — every layer
of the process. Norms have not been sufficient. **This is a written step.**

> **For every number in a registration, name three things:
> the STATISTIC, its SCALE, and its POPULATION.**
>
> - *statistic* — pooled lift? stratified lift? a count? a share?
> - *scale* — what does 1.0 mean, and what is the reference this number sits
>   against? (`stratified lift, baseline = unlabelled pairs = 1.000`)
> - *population* — which pairs, under which eligibility filter, by name.
>
> A threshold that does not carry all three is not registered. It is a number.

Worked example, §1's r-gate, which passes the check:
`r ≥ 50%` · statistic: fraction with ≥1 edge · scale: proportion of the named
set, 1.0 = all · population: the 1,050 two-card certified pairs with both cards
in ≥20 decks.

Worked example, §3's uniform band, which fails it: `all within [1.4, 1.6]` ·
statistic: **unstated** (read as pooled, tested as stratified) · scale:
unstated · population: strata ≥5% of the arm. Two of three missing.

**Also register floors in the right units.** §2's ≥5% share floor was meant to
guard the thin-cell failure mode, which lives in *counts per cell*, not shares.
`event/LIFE_GAINED` at 0.5% share is ~4,500 pairs — four times the certified
arm this project quotes confidently — so the floor excluded measurable strata
by conflating "measurable" with "material". **Statistical floors in count
space, materiality floors in share space, and name both if both are wanted.**

## 5. What would invalidate this registration

- **A detector change.** Re-measure r and the stratum lifts (Task −1's rule:
  re-measure every baseline a gate references after any change to the system
  the gate measures). Thresholds stay.
- **A change to the deck corpus or the ≥20-deck eligibility rule.** That
  redefines the fixed population; a new registration is required.
- Nothing else. In particular, task 2a's result does not license touching §1.
