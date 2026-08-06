# Level 2 — Registration Addendum v1 ([Q-7]–[Q-8])

**Status:** REGISTERED. Frozen before the certified-pair item set exists, before any ICC_pair value has been computed, and before any sub-corpus has been trained. Its commit precedes the commit carrying any Step-1 or Step-1b output.

**Parent:** `level2_inventory_and_frontier_v1.md` rev. 3 (Part A final, B§0/B§1 frozen, no Q-row carrying a value). This addendum adds **[Q-7]** and **[Q-8]**. It **changes no B§0 constraint, no B§1 step, no B§2 permitted/forbidden row, and no B§3 terminal state**, and it fills no Q-row. The parent's frozen B§0–B§1 span is pinned by digest in `level2_verify_inventory.py` and asserted on every run; if this addendum had altered it, that check would fail.

---

## Why this document exists

Two gaps, both found by review of the parent *before* any measurement ran, and both of the same shape the parent's own Part A convicts.

**The first is [P-15]'s situation for a third time.** B§1's Step 1 says to build a certified-pair item set and hand it to `icc_one_way()`. [P-19] freezes the *estimator*; nothing freezes the *items it is fed*. Which pair member is masked, how many items a (deck, pair) contributes, how ties and ineligible members are handled, what seed — each moves m̄ and therefore ICC, and ICC is the single number Step 1 exists to produce. A free parameter that determines an outcome, sitting outside the registration. It is closed the same way: permitted and forbidden sources, frozen before anything is scored.

**The second is F3's rule firing on Part B's own machinery.** B§1 registers [Q-3] as a *fixed-pool* elasticity, which is correct for the measurement — it isolates the training effect from the vocabulary artifact. But the forward model cannot stay fixed-pool, because in the actual future the pool grows with the corpus and pool growth pushes p₀ **down**. So fixed-pool drift is an **upper bound on the headwind**, which raises the bar, which biases the frontier toward **EMPTY-FRONTIER** — the outcome present pressure already points at (p₀ᵁᶜᴸ 0.07560 against a 530-cap boundary of 0.08216 is 0.0066 of slack, inside one plausible increment of drift, and cap-conditional on an unfilled [Q-2]).

F3's transferable rule: *every one-sided estimate in an eligibility computation carries a registered requirement to bound the other side whenever the verdict is the side the estimate is biased toward.* That is exactly this situation, and the other side is nearly free.

**Direction-of-conservatism, inherited from the parent's W2 and extended.** The expected outcome is EMPTY-FRONTIER, and a *lower* bar makes it harder to reach. Both placeholders below are therefore set to make EMPTY harder wherever the choice is free — the same stance the Level-1 registrant took in choosing the paired design and the widest [P-10]. Each carries an explicit **direction** so a reader can audit the set for a pattern rather than take each on trust.

---

## [Q-7] Certified-pair item generation rule — the [P-18] analogue

**Value:**

1. **Population.** The 357 qualifying pairs, loaded through `gate_artifacts.load_derived('gate6_eligibility_v1.json')`. Never re-derived from the recipe (`gates_registration_v1.md` §1).
2. **Incidence.** One incidence per **(holdout deck, qualifying pair)** in which both members are present after the [P-0]/[P-1] name resolution and dedup. This reproduces the ceiling's **346 items in 149 clusters by construction** — the ICC must be denominated in the same unit as the band it corrects, or it corrects nothing.
3. **Scoring.** **Both** members of each incidence are masked and scored, in **one** evaluation run over the existing `pilot_arm2_model.pt` checkpoint (692 scored items). No retraining.
4. **Primary readout.** One item per incidence, the masked member selected by `random.Random(42)` keyed on the sorted `(deck_id, pair)` tuple — reproducible, and independent of any card property.
5. **Mandatory bracketing readouts, from the same scored set, no extra compute.**
   - **ICC-upper row:** always mask the member with the *lower* training-deck frequency. Maximal within-pair homogeneity across decks → largest ICC.
   - **ICC-lower row:** deterministic alternation on a stable key. Minimal induced homogeneity → smallest ICC.

   The primary lies between them by construction, and the two rows bracket n_eff and therefore the ceiling.
6. **Eligibility.** The masked member must lie in the [P-16] pool, or the item cannot be ranked. Incidences whose masked member is outside the pool are **excluded, counted, and disclosed** — they shrink the *evaluable* ceiling exactly as F1's 208 absent pairs shrink the registered one, and F1's rule requires them to be reported rather than absorbed.
7. **Estimator.** `icc_one_way()` from `pilot_eval_arm2.py`, unmodified, clustered on the **pair**. Design effect `deff_pair = 1 + (m̄_pair − 1)·icc_pair`, taking the estimator's returned mean cluster size — **not** the constant 10 that [P-21] uses for decks, since pair cluster sizes are unequal.

*Permitted basis:* the frozen pair artifact; the frozen 80/20 split; the [P-16] pool; the existing trained checkpoint. All four predate this addendum and none is a free choice.

*Forbidden basis:* any generation choice made, revised, or re-selected after observing its effect on ICC, m̄, n_eff, or the ceiling. Re-deriving the pair list from its recipe. Scoring an item whose masked member is outside the pool. Reporting the primary row without the two bracketing rows.

*Direction:* **the bracket exists because the choice has one.** Consistently masking the same member raises ICC → lowers n_eff → shrinks the ceiling → makes EMPTY-FRONTIER **easier**, which is anti-conservative for the outcome present pressure already favours. Alternation runs the other way. Registering both, with the primary between, means no single generation choice can carry the verdict — and the ICC-lower row is the one that bounds the side we are biased toward.

*Verdict-protection, restated:* the Level-1 negative held at **both** ends of the 149–346 band, so no value this rule can produce touches it. Nothing here re-scores Level 1.

### AMENDMENT 1 to [Q-7] — made at generation time, before any item was scored

Building the item set surfaced two things [Q-7] does not say. **Both are statable without reference to any hit, rank or ICC value** — using only the rule's own text and arithmetic about what it could ever return — so under the parent's void criterion they are specification repairs, not responses to a result. That [Q-7], the placeholder written to close exactly this class, itself carried two instances of it is recorded rather than smoothed over.

**A1 — the context regime, which [Q-7] never states.** [P-18] builds context as a random *subset* of the deck (a `few_frac`/`few_max` curriculum mirroring `MaskingDeckDataset`), so under a naive reuse the partner would sometimes be absent — **and an incidence whose partner is absent is not a pair-incidence at all.** It would measure whether the model recovers a card from an arbitrary deck fragment, which is what [P-18] already measures and what Step 1 exists not to measure.

*Registered:* context is **all deck cards holding an index row, minus the masked member** — deterministic, no curriculum sampling, no seed. The partner is therefore always present by construction. This *removes* a free parameter rather than fixing one.

*Consequence, disclosed:* recall on this item set is **not comparable to the bulk p₀ = 0.0693** and may not be quoted beside it. The regimes differ by construction. Step 1's output is ICC_pair; any recall figure it incidentally produces is descriptive only.

**A2 — whether selection precedes or follows eligibility, which [Q-7] leaves ambiguous.** [Q-7] item 6 excludes incidences whose *masked* member is outside the [P-16] pool, but does not say whether the masking choice ranges over both members or only over rankable ones. The two readings retain different item counts, and item count moves m̄.

*Registered:* **both readings are reported, and neither is chosen.** The strict reading (select over both members, exclude if the selected one is unrankable) and the rankable-only reading (select among rankable members, exclude only when neither is rankable) each get a full row in every readout. If they agree, the ambiguity did not bite — which is W1's pattern, and the cleanest available resolution of a question that should never have been left open.

*Disclosure, on F4's precedent rather than a claim of blindness:* the **structural counts** of the item set (346 incidences, 149 clusters, 260 both-rankable, 64 one-rankable, 22 neither) were observed before this amendment was written. No hit, rank, recall or ICC value existed, and none does at this commit. [Q-7]'s forbidden basis names revision after observing an effect on m̄; reporting both readings rather than selecting between them is what removes the choice that prohibition guards, and it is why no selection is made here.

*Direction:* on the 64 one-rankable incidences the masking choice is **forced**, so the ICC-upper and ICC-lower rows coincide there — the bracket bites only on the 260 both-rankable incidences, and is correspondingly narrower than the readout count suggests. Stated so the bracket is not read as wider evidence than it is.

---

## [Q-8] Pool-growth penalty, and the composed forward model

**Value:**

1. **The penalty is measured, not assumed.** p₀ as a function of **pool size at fixed training data**, obtained by re-scoring the existing bulk evaluation items against **nested candidate pools** — the same trained checkpoint, the same items, re-ranking only. No retraining, no new item set.
2. **The nested pools are the ones that actually arise**, not synthetic ones: `build_pool()` evaluated on the same deck subsamples [Q-1] uses, giving the measured vocabularies 667 / 1,619 / 2,508 / 3,356. Sharing subsamples with [Q-1] is what makes this nearly free — [Q-1]'s runs already produce P(k), the pool size as a function of deck count.
3. **Scoreability is reported alongside, never absorbed.** p₀ at pool P is computed only over items whose *target* lies in P; the surviving item count is reported with every point. A p₀ that rose because the hard targets fell out of the pool is not a p₀ that rose.
4. **The composed forward model:** p₀(k) = the [Q-3] fixed-pool training elasticity at deck count k, adjusted by the [Q-8] penalty evaluated at P(k).
5. **Two-sided reporting is mandatory.** The frontier is computed and reported under **both**:
   - the **composed model** (primary — training gain net of pool hardening), and
   - the **fixed-pool model** (bound — training gain alone, an upper bound on the headwind).

   Neither may be reported alone, and B§3's terminal state is assigned from the pair. If the two models disagree on the terminal state, the outcome is **FRAGILE-FRONTIER** by the parent's own definition — a crossing that flips within the joint sensitivity band — and may not be narrated as either neighbour.

*Permitted basis:* the existing checkpoint and bulk item set; `build_pool()` on [Q-1]'s subsamples; the arithmetic composing the two curves. All measured, none declared.

*Forbidden basis:* reporting the frontier under a single drift model; selecting between the composed and fixed-pool models after seeing which lands where; any penalty form fitted, capped or floored to make the frontier cross; treating the fixed-pool curve as the real-world growth path, which the parent's B§1 already forbids.

*Direction:* **this placeholder makes EMPTY-FRONTIER harder to reach, and that is why it is registered rather than left as an observation.** Fixed-pool drift alone overstates the headwind, overstates the bar, and biases toward the outcome that current pressure already favours. Adding the other side is the F3 discharge. Registering it now — before [Q-3] has a single measured point — is what stops it from later looking like a rescue of an unwelcome result.

---

## AMENDMENT 2 — Step-1-derived constraints, registered before Step 1b runs

Step 1's output implies three things about Step 2's model and one about Step 1b's own design. B§0 and B§1 are frozen and none of this edits them; these enter as **Step-1-derived constraints**, which is precisely the dependency B§1's ordering anticipated when it put Step 1 first.

### A3 — the 1/ICC information cap: clusters are the fundamental currency

For one-way clustering, `n_eff = k·m̄ / (1 + (m̄−1)·ICC)`, which as m̄ grows saturates at **k/ICC**. At the measured ICC_pair = 0.1974 that is **≈ 5.07 effective items per cluster, ever** — and at today's m̄ = 2.38 a cluster yields only **1.87**. No amount of holdout depth extracts more than ~5 items' worth of information from a single certified pair.

**This is a third headwind, previously invisible.** Corpus growth raises m̄ per pair, and the design effect eats a growing share of that gain; only *new clusters* — new qualifying pairs — buy effective n without bound.

*Registered consequence:* **Step 2's ceiling model is written cluster-denominated with the 1/ICC cap applied, not item-denominated with DEFF bolted on.** B§0.1's split-insufficiency fact and the ≥20-deck qualification channel become **more** binding, not less — the structural constraint the frontier was already anchored to is confirmed by measurement rather than weakened by it.

### A4 — regime consistency: the bar and the ceiling are not currently denominated alike

The **530 bar** descends from p₀ᵁᶜᴸ = 0.07560, measured under **[P-18]'s curriculum** on bulk masked items. The **ceiling** now counts certified-pair items generated under **A1's whole-deck context**. A bar and a ceiling denominated in different context regimes cannot be compared — **this is the population/scale class in a new suit: a p₀ from one regime priced against items from another.**

*Registered:* [Q-3]'s anchor carries a **regime annotation**, and Step 2 must compute the frontier **regime-consistent**. If the future experiment's certified items use whole-deck context — which A1 established as the natural regime for a pair incidence — then the discordance bound must be built from p₀ measured *in that regime*.

*Registered prohibition, and it matters more than the requirement:* **the descriptive 0.118–0.169 from Step 1 may NOT be used as that p₀.** Those figures are unclustered, computed on the certified-pair set rather than a baseline arm, and were not measured for this purpose. A regime-consistent p₀ must be **measured, not inferred from them**, and any bar quoted before that measurement exists is an estimate carrying no registration.

*Direction:* whole-deck context is richer than the curriculum average, so a regime-consistent p₀ is expected to exceed 0.0693, raising p_disc and the bar — **EMPTY-ward, on top of the downward ceiling collapse and F6's drift.** Three independent pressures now point the same way, which is stated here so that landing on EMPTY-FRONTIER is recognised as predicted rather than discovered.

### A5 — the fixed-vocabulary reading includes the index, and it makes Step 1b cheaper

[Q-3] registers the scored pool as fixed at the 1× vocabulary. The index is pool + commanders needing rows; holding **both** fixed at their 1× values makes the feature matrices (`pilot_struct_arm2.npy`, `pilot_text_emb.npy`) **invariant across fractions**, so `pilot_features.py` does not need re-running per fraction. Only the training deck set varies.

*Consequence for B§1's cost note, recorded without editing the frozen text:* B§1 budgets 2–3 hours because "each fraction changes the pool, hence the index, hence the feature matrices". **That sentence describes the floating-pool case, which [Q-3] does not use.** Under the registered fixed pool the work is three trainings (the 1× point already exists as `pilot_arm2_model.pt`) plus evaluations. The frozen estimate stands as written; this records why the actual cost is lower.

*Direction:* neutral. This is a consequence of the already-registered fixed-pool decision, not a new choice, and it changes no measured quantity.

### A6 — validity versus license, stated once so it can be cited thereafter

> **A specification argument discovered post-result retains its validity but loses its license.** It may be registered for every future use; it may **not** re-select among already-scored alternatives. *"I could have derived this blind" is not the same act as having derived it blind.*

This is the rule Step 1's A2 handling instantiated: the strict reading's population confound is derivable from rule text alone, so had it been derived **before** scoring, dropping strict would have been a legitimate A-series repair exactly like A1. It became visible only once the population counts existed (289/260/289), so the clean move was to refuse re-selection, take the union interval, and disclose the lower end's provenance.

The rule has two siblings already in this program — the **void-versus-fail** ruling (a void supplies neither outcome, and may never later be read as "would have passed under a fairer bar") and the **[P-12]-overturn** rule. All three draw the same line between *an argument being sound* and *an argument being usable to change an outcome it postdates*. Registered here in general form so future instances cite it rather than re-deriving it.

---

## AMENDMENT 3 — [Q-1]'s direct measurement is unavailable; what Step 1b measures is a channel proxy

Building Step 1b surfaced that **[Q-1] as B§2 words it cannot be measured by subsampling against the frozen population.** The finding is structural and is stated before the curve it governs is read.

**The 357 has no live corpus-dependent channel.** It is constructed from four inputs (`gate6_eligibility.py`): the frozen 1,050-pair population; detector catch; [P-10] stratum landing; and the [P-15] co-occurrence filter. Detector catch and stratum landing are properties of card **text** and are corpus-invariant. [P-15] dropped **zero** pairs at both thresholds — that is W1, already on record. And the population's own eligibility is **frozen and may not be re-derived** (`gates_registration_v1.md` §1: load it, never re-derive it from its recipe). Nothing that varies with deck count k remains. **Subsampling cannot move the 357, so an elasticity read directly off it would be measuring nothing.**

*Registered:* [Q-1] is measured as the **shape of the ≥20-deck qualification channel** — the channel B§0.1 names as the only route by which the qualifying count can genuinely grow — applied to the 357's members under the [P-16] training rule. **Its anchor is 191, not 357.** The proxy's *shape* is the estimand; its *level* is not the registered qualifying count and **the two may not be multiplied together without a bridge.**

**Three populations, enumerated rather than reconciled, because substituting any one for another is exactly the class this program keeps committing:**

| population | count | rule |
|---|---|---|
| registered qualifying pairs | **357** | gate6's construction — **no member-eligibility rule applied at all** |
| both members ≥20 decks corpus-wide | 273 | train + holdout |
| both members ≥20 training decks | **191** | the [P-16] pool rule — the proxy's anchor |

That the registered 357 applies no member-eligibility rule, while B§0.1 describes growth as flowing "through the ≥20-deck qualification channel", is the gap. The two statements are about different populations and were written as though about one.

*Registered disposition:* bridging the proxy's shape to a 357-denominated count is **deferred to Step 2 under [Q-2]/[Q-5], or to a new registration.** B§2's own fallback for [Q-1] — *"a declared functional form with its unvalidated status stamped on it is the fallback only if the measurement is impracticable"* — is available and is the correct destination if no bridge proves registrable. **The fallback firing is a registered outcome, not an improvisation.**

*Disclosure, per A6:* the 191-vs-357 gap was observed in the smoke test that preceded the measurement run, before this amendment was written. **No selection among alternatives is made** — both member-eligibility rules are reported with their anchors, neither chosen, exactly as A2 did. What is exercised here is the *labelling* of a computed quantity, not a choice among outcomes.

*Direction:* **EMPTY-ward.** 191 is materially less headroom than 357 would suggest, so the correction runs against the convenient reading — which is the check worth applying to any relabelling discovered after its numbers exist.

**A count worth keeping honestly.** This document's own machinery has now produced **four** instances of the population/scale class: A1 (context regime unstated), A2 (selection-versus-eligibility ordering), the confound A2 exposed (retained population varying with the masking rule), and A7's three-populations gap. Part A convicted the Level-1 registration of the same class and the parent's B§0 warning declined to put a number on the program's total. **Four is the count for this document, it is stated because it is checkable here, and it is not to be added to any external tally** — that is precisely the arithmetic the warning's *named members or no count* rule exists to prevent.

---

## AMENDMENT 4 — a withdrawn bridge, an observed saturation onset, and a precondition on the [Q-3] fill

Review of Step 1b's result document found one incoherent inference and one finding sitting unread in its own output. A8 is registered **before** the replicates it governs are run.

### A8 — seed replication is a registered precondition of filling [Q-3]

The **0.495 segment** (2,748 → 3,664 decks) is load-bearing: it carries *"steepest segment last, no saturation in sight"*, which is what converts "headwind confirmed" into "headwind **steepening**" — and A10 below makes that a term in the race's synthesis. It rests on **one seed per fraction**. Training is bit-for-bit deterministic under a fixed seed, so replication requires *different* seeds, not reruns.

*Registered:* before [Q-3] is filled in B§2, run **three additional training seeds at each endpoint of the load-bearing segment (0.75× and 1.00×)** — six runs — and report p₀ mean and spread at each. **[Q-3]'s sensitivity row is then swept over the segment-slope range implied by the replicate spread, not over the point estimate.**

*Scope, disclosed so the spread is not over-read:* the deck subsample is held **fixed** at its seed-42 nested prefix; only the training seed varies. This bounds **training noise** and does **not** bound **sampling noise** at fixed k. Bounding that would require re-drawing subsamples, which destroys the nested design that removes between-fraction variance in the first place. The resulting interval is therefore a *lower* bound on total uncertainty — anti-conservative in the usual direction, and named as such.

*Direction:* **neutral by construction.** The replicate spread can widen or narrow the segment slope, and the rule is registered before any replicate exists.

### A9 — the elasticity bridge is WITHDRAWN; vocab² is a mechanism, not a derivation

Step 1b's result document chained *"vocab ∝ k^1.17, pairs ∝ vocab² ∝ k^1.85"*. **That does not cohere: 1.17² = 2.34, not 1.85.** The 1.17 is a four-point OLS dominated by the steep bottom segment; the 1.85 is directly observed over 0.5→1.0. **Welding numbers from different ranges into one causal sentence is mixed provenance — the house error class in miniature, committed in the write-up of a document about that class.**

*Registered:* [Q-1]'s elasticity is **1.85 as directly measured**, carrying its own segment spread (**1.889 / 1.794**). **vocab² is retained as the MECHANISM explaining why pairs outpace vocabulary, and is not the derivation of any exponent.** The quantitative form of that distinction: segment-wise the quadratic **over**-predicts the local pairs slope by 9–13% (2.182 predicted vs 1.889 observed; 1.975 vs 1.794). A mechanism that is right about direction and approximate about magnitude is exactly what may not be chained into an exponent.

### A10 — vocabulary saturation has an OBSERVED ONSET, and it sharpens the race

The vocabulary column, unread until now:

| segment | ×vocab | elasticity |
|---|---|---|
| 916 → 1,832 | 2.433 | 1.283 |
| 1,832 → 2,748 | 1.556 | 1.091 |
| 2,748 → 3,664 | 1.329 | **0.988 — sublinear** |

**Monotone declining, and sublinear in the top segment.** Mechanically expected: marginal cards clearing the ≥20-deck floor come from ever deeper in a heavy-tailed play distribution. **Since pairs ride on vocabulary squared, k^1.85 is a LOCAL elasticity that should decline above 1×.**

*Registered synthesis, and it is the most decision-relevant sentence Step 1b produced:*

> **The first derivatives oppose, but both second derivatives point EMPTY-ward.** [Q-3]'s headwind is steepening (0.188 → 0.050 → **0.495**, steepest last, no saturation in sight); [Q-1]'s tailwind is riding a driver that is **saturating** (1.283 → 1.091 → **0.988**). **The reopening channel is weakening exactly as the headwind strengthens.**

*Registered consequence for [Q-2]:* its cap argument now has an **observed onset** rather than a shape alone — vocabulary saturation is not a limiting hypothetical, it has **begun inside the measured range**. [Q-2] remains unfilled; Step 2 owns that act.

*Precondition, binding:* the [Q-3] half of the second-derivative claim is exactly what **A8's replicates test**. If the 0.495 segment proves to be jitter, "steepening" weakens to "confirmed but flat", and only the [Q-1] half of the synthesis survives. **A8 and A10 are registered together so that this synthesis may not be quoted while its precondition is outstanding.**

### A11 — two smaller entries for the record

**(a) ICC_deck is scale-stable — a W-entry.** Across a 4× corpus range it runs **0.1037 / 0.0958 / 0.1056 / 0.0987**, a spread of 0.010 with no trend. **The clustering structure is not itself corpus-sensitive over this range**, which licenses carrying the measured ICC_pair into Step 2's projections rather than treating it as a 1×-only artifact. Recorded as a component that held, alongside W1.

**(b) The proxy is flattered from below.** Observed over quadratic prediction: **+18.6% at 0.5×, +5.4% at 0.75×, 0.0% at the anchor** — a monotone convergence consistent with the quadratic being asymptotically right but locally generous. It is one more reason **extrapolation above 1× must be swept rather than trusted**, and it is the same caution [Q-1]'s frozen caveat already carries.

---

## AMENDMENT 5 — the device arm, registered while BOTH of its inputs are unmeasured

`torch` is a `2.6.0+cpu` build; an RTX 4090 is present and unused. Every number in this chain — p₀ = 0.0693, p₀ᵁᶜᴸ, the 530 bar, ICC_pair = 0.197, both Step 1b curves — was produced on CPU. GPU adoption would cut ~10 minutes per training run to well under a minute, which changes what is affordable downstream: **arm-3-lite under [Q-6]**, denser seed and fraction grids for [Q-3], and [Q-8]'s nested-pool sweep. Before any measurement moves, the device must become an explicit **measurement context**, exactly as A4 made the context regime explicit.

**A8's CPU replicates have not finished and no GPU run exists.** This criterion is therefore registered blind to both of its inputs — the rarest available position, and the reason to write it now rather than after either lands.

### A12 — the device-equivalence criterion

**Equivalence may not be tested as reproduction.** GPU will not match CPU bit-for-bit at any seed — different kernels, reduction orders and float accumulation. A criterion demanding bit-equality would fail meaninglessly, and a criterion written after the numbers exist would be unfalsifiable. So:

*The arms are declared **EQUIVALENT** iff both hold:*

1. **Positive controls reproduce exactly.** The device-invariant quantities are computed without a model and must be identical: the incidence construction (**346 items / 149 clusters**), the [Q-1] curve (**1 / 53 / 114 / 191**), the vocabulary curve (**667 / 1,623 / 2,526 / 3,356**), and every artifact digest.
2. **Per-endpoint p₀ agreement within the noise band.** At each endpoint of the load-bearing segment, the GPU replicate **mean lies within the CPU replicate range** measured by A8, **and** the GPU replicate spread **overlaps** the CPU spread.

*Declared **NON-EQUIVALENT** if either fails.* On non-equivalence **GPU is not adopted, the CPU chain stands unchanged**, and the device becomes a registered measurement-context parameter that all future work must carry — the same treatment A4 gives the curriculum-versus-whole-deck regime.

*Third outcome, named in advance so it cannot be narrated into one of the other two:* **CONTROL-FAILURE** — the device-invariant quantities differ. That is not a device effect. It indicates a broken environment or a changed input, and it **voids the comparison rather than deciding it.**

*Scope:* the GPU arm re-runs Step 1's ICC_pair, Step 1b's four p₀ points, and **three seed replicates at each endpoint** — so the comparison is band-against-band rather than points-against-a-band.

*Isolation, registered as a binding condition:* the CUDA install goes in a **separate virtual environment and the CPU environment is not modified.** The CPU env reproduced the registered checkpoint bit-for-bit from an independently written driver; that property underwrites every cross-script comparison in this program. **It is a registered asset, and losing it to an in-place upgrade would be unrecoverable** — the registered checkpoint could never be re-derived.

*Direction:* **neutral on the frontier, by construction.** Equivalence licenses a faster instrument; non-equivalence licenses nothing and costs nothing already measured. **No frontier quantity depends on the outcome** — this decides what future measurements may cost, not what any measurement says. That is what makes it safe to register a device change mid-programme at all.

---

## AMENDMENT 6 — A8 returned JITTER; the precondition did its job

### A13 — "steepest segment last" is WITHDRAWN, and half of A10's synthesis dies

| fraction | seed 42 | 43 | 44 | 45 | mean | sd |
|---|---|---|---|---|---|---|
| 0.75× | 0.0601 *(rank 2 of 4)* | 0.0604 | 0.0650 | 0.0600 | 0.06139 | 0.00242 |
| 1.00× | **0.0693 — MAXIMUM of 4** | 0.0624 | 0.0652 | 0.0519 | 0.06219 | 0.00746 |

**Seed 42 landed at the top of the 1.00× distribution and mid-pack at 0.75×. That alone manufactured the 0.495 slope.** On replicate means the segment is **0.045** — flat, and indistinguishable from the 0.050 middle segment. The worst-case span is **−0.786 … 0.500**, which includes negative values: under an adverse pairing p₀ would *fall* across that segment.

*Registered:* **A10's [Q-3] half is WITHDRAWN.** The surviving synthesis is:

> The headwind is **confirmed but FLAT**, not steepening. Only the **[Q-1] side of the second-derivative claim stands** — the tailwind's driver is saturating (vocabulary elasticity 1.283 → 1.091 → 0.988), while the headwind shows no curvature that four seeds can distinguish from noise.

**The A8/A10 binding worked exactly as written.** A10 was registered unquotable pending A8, and A8 refuted it. **This is the first time in this program a registered precondition has blocked a claim that would otherwise have been published** — the synthesis was drafted, marked pending, and is now withdrawn rather than corrected after circulation.

*Refinement to the monotonicity verdict, which was reported as holding:* it holds on the seed-42 curve, but **the top segment's rise is not established** — 0.06139 versus 0.06219 with sds of 0.0024 and 0.0075 is indistinguishable. The constraint is **not falsified** (means still rise) and **not confirmed at the top**. The 0.25× and 0.50× points carry no replicates at all, so the lower curve's shape is unbounded by this exercise.

### A14 — p₀ is seed-sensitive, and the registered p₀ᵁᶜᴸ is the most NEGATIVE-ward of four draws

p₀ at 1.00× spans **0.0519–0.0693** across four seeds — a ±12% band — and the registered **p₀ᵁᶜᴸ = 0.07560 descends from seed 42, the maximum.** Propagated through the registered chain (`p_disc = 2·p₀ᵁᶜᴸ + δ`, `n_min = z²·p_disc/δ²`):

| seed | p₀ | p₀ᵁᶜᴸ | p_disc | n_min | vs ceiling 346 |
|---|---|---|---|---|---|
| 45 | 0.0519 | 0.05777 | 0.1655 | **409.4** | NEGATIVE holds |
| 43 | 0.0624 | 0.06854 | 0.1871 | 462.6 | NEGATIVE holds |
| 44 | 0.0652 | 0.07155 | 0.1931 | 477.5 | NEGATIVE holds |
| 42 | 0.0693 | 0.07560 | 0.2012 | **497.6** | NEGATIVE holds — *registered* |

**The Level-1 NEGATIVE survives every seed drawn.** Reported as a robustness check and **not as a re-litigation**: the verdict is unchanged, and Level 2's both-directions protection forbids reading it otherwise. Had it *not* survived, that would have required its own registration rather than a paragraph here.

**But the margin is not what the registered number implies.** At seed 45 the bar clears the item-end ceiling by **63**, against the registered figure's **152**. The bar itself carries a **22% spread** across seeds.

*Direction:* **REOPENING-ward, and it is the first correction in this batch that runs against the EMPTY reading.** A lower bar sits closer to the ceiling. Recorded because a correction record that only ever moves one way is measuring the corrector.

*Registered consequence:* **Step 2 carries the bar as a seed-band, not a point.** Any frontier quoting 530 or 497.6 as *the* bar inherits a draw rather than a measurement, and the [Q-3] sensitivity row must sweep the propagated n_min band alongside δ.

*Sub-finding worth keeping:* **training loss does not predict p₀ here.** Seed 45 reached loss 2.8007 with p₀ 0.0519; seed 42 reached 2.7876 with p₀ 0.0693 — a 0.5% loss difference for a **33%** p₀ difference. Convergence quality is not a usable proxy for the evaluation metric, so runs may not be screened or selected on loss.

### A15 — the device comparison's power, stated before the GPU arm runs

A12 condition 2 asks whether the GPU replicate mean falls within the CPU replicate range. **That range at 1.00× is 0.0519–0.0693 — wide.** The test can therefore detect a gross device effect and **cannot detect a subtle one**.

**The criterion is NOT loosened and NOT tightened** — it stands exactly as registered at `91ea5ef`. What is recorded here is its *power*, disclosed before the GPU numbers exist rather than discovered when they arrive. An EQUIVALENT verdict from A12 should be read as *"no device effect large enough to matter against training noise"* — which is the operationally relevant question — and **not** as *"the arms agree."*

---

## AMENDMENT 7 — the run-level variance component, and three class-retiring registrations

Arising from the consolidated review of the seed and device batches (2026-08-06). Every figure below was reproduced from the published artifacts before registration.

### A16 — the seed lottery is a RUN-LEVEL variance component that no item count reduces

Single-arm run-level **sd = 0.00746** (CPU, n=4, 1.00×). Two independently seeded arms therefore contrast with **sd = √2 × 0.00746 = 0.0105 — 21% of δ_min = 0.05.**

**This is invisible to every item-denominated power calculation in this program.** The frontier could name an N, the experiment could run with ample item-level power, and one unlucky seed pair could still swing the contrast by a fifth of the effect being tested. **And no screen exists:** A14 established that training loss does not predict p₀ (0.5% loss difference for a 33% p₀ difference), so runs cannot be filtered on convergence quality. The only remedy is more tickets.

*Refinement, disclosed so nobody later "discovers" a smaller number and reads it as a correction:* **the sd estimate is itself unstable at n=4.** CPU gives 0.00746, GPU gives 0.00288 at the same fraction — a **2.59× disagreement** — pooling to 0.00565 (**16%** of δ_min). **Design uses the CPU-only figure because it is the conservative of the two**; the pooled figure is on record as the optimistic end, and neither is a settled noise floor at this replicate count.

*Registered requirement:* **any fresh registration's power model is MIXED** — it carries a run-level variance component alongside the item-level one. An item-denominated n_min alone is under-specified, and this program has been computing one.

*Why this is NOT added to Part A, stated rather than quietly decided:* Part A is **FINAL** and inventories what the **Level-1 run** exposed. The seed lottery was exposed by **Level 2's own Step 1b replicates**. It is inventory-shaped and belongs in the **fresh registration's** inventory — adding it retroactively to Part A would break an attested finality for a finding Part A's subject never produced.

### A17 — multi-seed arms become the DEFAULT design

At A12's ~12–13× speedup a full 1.00× run is ~50 seconds, so multi-seed arms now cost minutes:

| seeds/arm | contrast sd as % of δ_min (conservative) | (pooled) |
|---|---|---|
| 1 | **21.1%** | 16.0% |
| 2 | 14.9% | 11.3% |
| 4 | **10.6%** | 8.0% |
| 8 | **7.5%** | 5.7% |
| 16 | 5.3% | 4.0% |

*Registered:* any fresh registration **states a seed policy and defaults to multi-seed arms**; a single-seed arm requires an explicit justification recorded at registration time rather than adopted by default. **The economics that made single-seed tempting no longer exist**, and that is the whole content of the change.

*Direction:* **neutral** — reducing contrast noise tightens both exits equally.

### A18 — exit-asymmetric interval consumption, registered in GENERAL form

> **Any quantity carried as an interval is consumed exit-asymmetrically: each exit takes the end of the interval that disfavours it.**

Concretely for the bar-band (A14): **EMPTY-FRONTIER must hold under n_min = 409.4** — the friendliest draw, the end that disfavours EMPTY — and **a named reopening N must clear ~498**, the end that disfavours reopening. A band consumed favourably at both ends would prove whatever was wanted.

This is **[P-20]'s third substrate.** The same rule has now been needed for the approximation choice (registered versus exact bar), the ceiling denomination (cluster versus item end), and now the seed draw. **Registered once here in general form and cited thereafter** — the same retirement move A6 made for validity-versus-license, and for the same reason: three instances is enough to stop re-deriving it.

### A19 — every p₀-family statistic carries the triple (regime, device, seed-policy)

The program now holds three measurement-context lessons of one shape: **regime (A4), device (A12), seed (A14).** Each was learned separately and each cost a correction.

*Registered:* **every quoted p₀-family statistic carries the triple (regime, device, seed-policy), and any cross-context comparison requires an explicit bridge rather than an assumption of comparability.**

*Worked example, which is why the rule is worth its cost:* the registered p₀ᵁᶜᴸ = 0.07560 is **(P18_curriculum_bulk, CPU, single-seed-42)**. Written that way, A4's regime gap and A14's seed gap are both visible in the same line — where under the bare number neither was, and both had to be found separately at the cost of an amendment each. **This retires the class instead of its instances.**

### A20 — the Step-2 gate, restated

1. **Amendment 3's level bridge** — the 191-anchored [Q-1] proxy to a 357-denominated count.
2. **A4's regime-consistent p₀** — *measured*, never inferred from Step 1's descriptive figures, under a stated seed policy (A17) and a recorded device (A19).
3. **The bar travels as a seed-band** (A14), consumed under A18's exit-asymmetry rule.
4. **The run-level variance component enters the power model** (A16).
5. **Then** the empty-frontier check first, under the joint [Q-3] × [Q-6] worst case, per the frozen B§1.

*Ledger note carried from the review:* the withdrawn "steepening headwind" synthesis was authored by the reviewer and killed by the replicates the reviewer required as its own precondition. **The correction record's source-neutrality (rev. 4) now extends to the reviewer convicting their own claim through machinery they specified** — which is the strongest available evidence that the precondition mechanism is not decorative.

---

## AMENDMENT 8 — Step 2's gate, and B§0.1's inference does not survive the measured ICC

Registered while working A20's gate, **before C(k) or m̄(k) is measured and before any frontier is computed.**

### A21 — B§0.1's premise stands; its INFERENCE does not

B§0.1 (FROZEN) reads: *"perfect holdout presence caps the cluster end at 357, below the ~530 bar"* — therefore **split redesign alone can never suffice**, and it is the one frontier constraint declared **drift-robust**, needing no sensitivity row.

**The premise is true and remains true.** The cluster end — the ICC = 1 assumption — does cap at 357, and 357 < 530.

**The inference does not survive Step 1.** A3 registered the ceiling as *cluster-denominated with the 1/ICC cap applied*, not as the cluster count. At the measured ICC_pair = 0.1974:

| clusters present | n_eff cap = C/ICC |
|---|---|
| 149 (today) | 755 |
| 250 | 1,266 |
| **357 (all qualifying pairs present)** | **1,808** |

**1,808 is above every bar in the 409.4–530 band.** So at perfect holdout presence the ceiling clears the bar, and "split redesign alone can never suffice" no longer follows from its own premise.

**Why the error was invisible at freeze:** B§0.1 was written when ICC was unmeasured and the ceiling was a *band* [C, I] whose pessimistic end was the cluster count. Using that end as *the* ceiling was correct under ICC = 1 and is wrong at ICC = 0.1974. **This is the ceiling-denomination substrate of A18's exit-asymmetry rule, committed before A18 existed to name it.**

**And the drift-robustness claim was about the wrong axis.** B§0.1 justified needing no sensitivity row with *"F6 only raises the bar"* — an argument about the **bar** axis. ICC moved the **ceiling** axis, on which that justification is silent. A constraint declared robust on one axis was refuted on the other.

*Registered consequence, binding on Step 2:* **the empty-frontier check may NOT take B§0.1 as a premise.** B§0.4 must be computed from measured C(k) and m̄(k) against the bar band, not inherited from a frozen inequality whose inference is void.

*B§0.1 is NOT edited.* It is frozen, the digest is asserted on every verifier run, and this enters as a Step-1-derived constraint exactly as A3 did. **A frozen text whose inference is later refuted stays frozen and acquires a recorded refutation — it does not get rewritten.**

*Direction:* **REOPENING-ward, and the largest such correction in the programme.** It is the second consecutive batch whose principal correction runs against the EMPTY reading, after A14's bar-band.

*Caveat, registered with it:* ICC was measured at m̄ = 2.38. Whether it holds at the much larger m̄ that a grown corpus implies is **unmeasured**, and the 1,808 cap inherits that extrapolation risk — the same caution W4 attaches to the [Q-1] square law.

### A22 — Amendment 3's level bridge is DISCHARGED, and it resolves differently than expected

Amendment 3 deferred bridging the 191-anchored [Q-1] proxy to a 357-denominated count. **The bridge is not needed, because the two govern different channels:**

- **Population re-derivation** — more certified pairs *qualify* as the corpus grows. This is the ≥20-deck channel the [Q-1] proxy measures. **It is out of scope while the population artifact is frozen**, since re-deriving it is forbidden (`gates_registration_v1.md` §1) and would require a new registration.
- **Holdout presence** — how many of the frozen 357 actually *appear* in the holdout. **This is the live channel, and it is where the ceiling grows.** At 1×, 208 of 357 (**58%**) never appear at all — F1's finding, now reread as the growth channel rather than only as a defect.

*Registered:* within this registration the qualifying count is fixed at 357 and **the ceiling grows through holdout presence**, which is directly measurable. The [Q-1] proxy's shape governs the *other* channel and is carried forward for a future registration that re-derives the population; it does not enter this frontier.

### A23 — Step 2's measurement design

*Registered before measuring:*

1. **C(k) and m̄(k) by subsampling the FULL corpus** (train + holdout) at nested prefix fractions from one seed-42 shuffle, re-splitting 80/20 under the frozen [P-1]/[P-2] rule, and counting holdout presence of the frozen 357. Pure counting — no model, hence device- and seed-invariant by A12's binarization result and A19's triple.
2. **Ceiling:** `n_eff(k) = C(k)·m̄(k) / (1 + (m̄(k)−1)·ICC)` per A3, with ICC taken from Step 1's interval and consumed **exit-asymmetrically** per A18.
3. **Bar:** `n_min(k) = z²·(2·p₀ᵁᶜᴸ(k) + δ)/δ²`, with p₀ᵁᶜᴸ(k) from [Q-3]'s fixed-pool elasticity, carried as a **seed-band** (A14) and consumed under A18 — **EMPTY must hold at 409.4, a named reopening N must clear ~498.**
4. **Extrapolation above 1× is swept, not trusted** (W4), and every reported crossing carries the sweep.
5. **B§0.4's empty-frontier condition is checked FIRST**, per frozen B§1, and now computed rather than inherited (A21).

---

## AMENDMENT 9 — the exclusion denomination, and A4's decision thresholds

### A24 — the ceiling was denominated PRE-exclusion, and the error was masked by cancellation

Step 2's control point compared a predicted n_eff against **274**, which is 346/149 through the design effect — the **pre-[Q-7].6** incidence set. The **scored** set is 324/136 → **254.5**. Two errors of similar size ran in opposite directions:

| error | size | direction |
|---|---|---|
| mechanistic model under-predicts (independence ignores deck heterogeneity) | ~7% | conservative |
| pre-exclusion denomination over-counts | ~9% | optimistic |

**At the control point they nearly cancelled**, which is exactly why the defect survived a control check designed to catch it. **A control that passes by cancellation has not verified anything**, and this is the second time in the programme a check passed for the wrong reason (after F2's impossible ordering, which by contrast fired *because* the errors did not cancel).

*Registered and applied:* the ceiling is denominated in **units actually scored**, `EXCL_ITEMS = 324/346`, `EXCL_CLUSTERS = 136/149`. This is **F1's own rule — "intersect the ceiling with scoreability" — applied to the frontier rather than only to the Level-1 ceiling.**

**The correction is much larger than the ~8% the flag anticipated:**

| | as first reported | with haircut | change |
|---|---|---|---|
| easy end (EMPTY test) | 1.54× / 7,055 | **1.69× / 7,720** | +10% |
| hard end (budget anchor) | 4.08× / 18,670 | **5.37× / 24,590** | **+32%** |

**Near the crossing the ceiling is flat relative to the bar, so a ~9% ceiling cut needs a large k to recover** — the amplification is non-linear and the linear intuition understated it four-fold. **Terminal state unchanged: REOPENING-CONDITION, all twelve cells crossing, EMPTY refuted.** The revised range is **1.69×–5.37×, 7,720–24,590 decks**, and **24,590 is the figure a collection budget anchors on.**

*Direction of the residual:* the [P-16] pool grows with the corpus, so exclusions **shrink** at scale and a constant haircut **over-corrects**. That is EMPTY-ward — the correct error for a budget anchor — and is disclosed rather than modelled away.

### A25 — A4's decision thresholds, converted, and it is a knife-edge

**δ damps the regime effect.** A multiplier *m* on p₀ᵁᶜᴸ gives a bar multiplier of `(2·m·0.0756 + 0.05)/0.2012`, not *m* itself:

| p₀ᵁᶜᴸ × | bar × |
|---|---|
| 1.240 | 1.180 |
| **1.538** | **1.406** |
| **1.665** | **1.500 — the FRAGILE threshold** |
| 2.000 | 1.751 |

**THE ABOVE IS THE PRE-HAIRCUT CONVERSION AND IT IS SUPERSEDED BY A24.** Applying the exclusion denomination moves the FRAGILE threshold from **bar ×1.50 to bar ×1.183**, and the survivable regime multiplier from **1.665 to 1.243**. The knife-edge is far sharper than the pre-haircut arithmetic showed, and the correction runs EMPTY-ward.

**Survivable regime multiplier, by seed policy, POST-haircut:**

| seed policy | run-level bar × | survivable m | |
|---|---|---|---|
| **single-seed** | 1.273 | **0.906** | **below 1.0 — fails even at NO regime effect** |
| two-seed | 1.136 | 1.055 | |
| **four-seed** | 1.068 | **1.143** | |
| eight-seed | 1.034 | 1.192 | |

**Two conclusions invert.**

1. **A17's multi-seed default is no longer headroom — it is load-bearing for the terminal state itself.** Post-haircut, **single-seed arms cannot produce REOPENING-CONDITION at all**, even with the regime effect exactly absent: the run-level inflation alone (×1.273) already exceeds the ×1.183 threshold. A rule registered as good practice before any of this was visible turns out to be the difference between a budgetable window and FRAGILE-FRONTIER.
2. **The registered expectation now sits entirely outside the survivable band.** A25's pre-registered m ∈ [1.4, 2.0] lies **above even the eight-seed threshold of 1.192**. *If that expectation holds, the outcome is FRAGILE-FRONTIER regardless of seed policy.*

**The expectation is NOT revised on the strength of this** — it was registered before the measurement and A6's validity-versus-license rule forbids re-selecting it now that its consequence is visible. What is registered is the **consequence**: the expectation and the survivable band no longer overlap, so **A4's measurement is now expected to produce FRAGILE-FRONTIER**, and that expectation is on record *before* the measurement rather than after.

*Expectation registered before the measurement, per house style:* **A4 lands in m ∈ [1.4, 2.0]** — FRAGILE-FRONTIER slightly more likely than not under single-seed accounting, **genuinely uncertain under four-seed**. Basis: the certified-item descriptive figures (0.118–0.169 against 0.0693) give ratios of 1.70–2.44, which **straddle the 1.665 threshold exactly**. *Caveat travelling with the expectation:* A4 measures **bulk** items, not certified ones, and **the regime boost's transfer from certified to bulk is precisely the unmeasured quantity** — so the descriptive ratios bound the expectation, they do not predict it.

### A26 — the 92-pair finding is structural, and it has two consequences worth the record

**A quarter of qualifying certified pairs — 92 of 357 — are combos nobody has ever assembled in 4,580 decks.**

1. **C_max = 265 is a corpus-INDEPENDENT property of this pair set.** Corpus growth adds *new* qualifying pairs (the [Q-1] channel, out of scope while the population is frozen) but **never recovers these 92**. F1's 208 holdout-absent pairs resolve into **92 unreachable by construction + 116 recoverable**.
2. **The evaluable population therefore skews toward combos players actually assemble** — which is the *right* skew for a recommender test's external validity, and belongs in any fresh registration's population rationale as a strength rather than being discovered later as a bias.

Pairing with the window-not-ray result: **collection has both a floor (~7,700 decks) and, in principle, an expiry.** "More data always helps" is *measured false* for this question — a thing almost no project learns about itself.

### A27 — B§4 item 4's discharge status, recorded

The named verifier's obligation on the frontier arithmetic is **PARTIALLY discharged: consistency checks only.** Full discharge requires **re-execution against `level2_step2_frontier.py` and its archived inputs**, and **the denomination question A24 raises is the first thing that re-execution should settle** — it was found by inspection, not by re-execution, and a check that passes by cancellation is exactly what re-execution exists to catch.

---

## AMENDMENT 10 — A4's measurement design, registered before it runs

### A28 — the regime multiplier is measured PAIRED, within model

*Registered:*

1. **Item set:** the frozen [P-18] bulk items — **the same 9,045 items** the curriculum p₀ was measured on. Only the *context regime* differs, which is what isolates the regime effect from every other difference.
2. **Regimes:** `P18_curriculum` (context = the curriculum-sampled subset, as [P-18] built it) and `whole_deck` (context = all deck cards holding an index row, minus the target — **A1's regime**, the one the certified-pair items use).
3. **PAIRED, within model.** Each trained model is scored under **both** regimes on the same items. **The regime multiplier m is the within-model ratio**, so seed variance cancels out of the ratio itself rather than being propagated into it. An unpaired comparison against the registered curriculum p₀ would confound the regime effect with the seed lottery A14 measured at ±12%.
4. **Seed policy: four seeds (42–45) at 1.00×**, per A17's default — which A25 established is load-bearing for the terminal state, not merely for headroom.
5. **Device: CUDA**, recorded per A19. Licensed by A12, and inference-side quantities were shown device-exact.
6. **p₀ᵁᶜᴸ** under [P-21] applied identically in both arms: ICC_deck on that arm's own hits, `DEFF = 1 + 9·ICC`, Wilson one-sided 95% upper at `n_eff = n_items/DEFF`.
7. **Reported statistic:** m as the **mean of within-seed ratios**, with its across-seed spread. The triple (A19) is `(whole_deck, CUDA, 4-seed)`.

*Forbidden basis:* Step 1's descriptive 0.118–0.169 (A4's standing prohibition — unclustered, computed on the certified-pair set, not a baseline arm). Any unpaired ratio against the registered p₀ᵁᶜᴸ. Any seed subset chosen after seeing its ratio.

*Prediction, on record before the run:* per A25, **m ∈ [1.4, 2.0] and the expected outcome is FRAGILE-FRONTIER**, since even the eight-seed survivable threshold is 1.192. **A25's expectation was registered before this design existed and is not revised here.** The post-haircut survivable value at four seeds is **m ≤ 1.143**.

*Direction:* the measurement is **EMPTY-ward if the prediction holds** and REOPENING-ward only if m lands below 1.143 — well under the registered expectation. **The design cannot be tuned toward either**: the item set, the seed set, the regimes and the estimator are all fixed above, and the pairing removes the one nuisance term that could have been exploited.

---

## AMENDMENT 11 — A4's result, B§3's terminal state, and a correction to A25

### A29 — A4 measured: m = 1.2077, prediction MISSED, TERMINAL STATE **FRAGILE-FRONTIER**

Paired within model over four seeds on the frozen [P-18] items. **m = 1.2077, sd 0.0114, range 1.1925–1.2196.** Whole-deck p₀ᵁᶜᴸ mean **0.09108**. Triple: `(whole_deck, CUDA, 4-seed)`.

**A28.3's pairing earned the measurement.** The raw p₀ seed lottery is ±12%; the paired ratio's spread is **0.95%**. Unpaired, a ±12% nuisance term would have sat on a decision boundary with ~2% of margin.

**The registered prediction m ∈ [1.4, 2.0] MISSED.** Recorded as a miss, not narrated into a hit.

### A30 — A25's survivable-m table was NUMERICALLY WRONG, and one of its conclusions dies

A25 reported survivable m of 0.906 / 1.143 / 1.192 at one / four / eight seeds. **Those were computed by treating a bisection output as a BAR multiplier when it is a p₀ᵁᶜᴸ multiplier**, and δ damps between the two. Corrected, numerically through the crossing function:

| seeds/arm | survivable m |
|---|---|
| 1 | 0.8583 |
| 4 | 1.0865 |
| 8 | 1.1331 |
| 16 | 1.1574 |
| **∞** | **1.1828** |

**A25's claim that A17's multi-seed default is "load-bearing for the terminal state" does not survive.** At the measured m **no seed policy rescues REOPENING-CONDITION**, because 1.2077 exceeds even the infinite-seed ceiling of 1.1828. Multi-seed remains valuable — it tightens everything else and it is what made this measurement precise to 0.95% — but it is **not decisive for this verdict**. The claim was true of the arithmetic A25 had and false of the arithmetic A25 should have had.

*Margin:* **2.1%** — 1.2077 against 1.1828. FRAGILE is reached, but barely, and only a 0.95%-precision measurement can state it.

### A31 — the regime boost does NOT transfer from certified pairs to bulk

A25's basis was the certified-item descriptives (ratios 1.70–2.44). Measured on bulk: **1.2077**. **The caveat A25 attached — that transfer to bulk was the unmeasured quantity — was right, while its point estimate was wrong.** Whole-deck context helps most where the partner is a genuine combo piece and much less on an average masked card. That is a result about the mechanism, not only an input to the frontier, and it is why A4 had to be *measured* rather than inferred — a prohibition A4 registered and which the outcome now vindicates.

### A32 — operational consequence

Per B§3 a fragile frontier **may not anchor a collection budget on its own.** Collecting decks is not by itself a route to reopening: the crossing exists at the friendly end but not at the end A18 requires a named N to clear. **[Q-6]'s arm-3-lite route — measuring discordance directly rather than bounding it — is now the only path that tightens the bar**, arriving as the consequence of a *fragile* frontier rather than an empty one. B§0.4's re-ranking of [Q-6] from optional improvement to binding decision stands.

**Gate status:** items 1, 2, 3, 5 discharged; **item 4 bounded, not discharged** — and it now cuts the other way, since a mixed power model raises the bar further and deepens FRAGILE rather than threatening REOPENING. **B§2 remains unfilled; filling it is the fresh registration's act.**

---

## Attestation

1. [Q-7] and [Q-8] frozen on **2026-08-05**, in the commit carrying this file — before the certified-pair item set existed, before any ICC_pair value, and before any sub-corpus was trained.
2. The parent's frozen B§0–B§1 span is unaltered by this addendum, pinned by sha256 `f2c86b63…` and asserted on every run of `level2_verify_inventory.py`. **This addendum could not have edited the frozen text without failing that check** — which is the point of registering the digest rather than promising restraint.
3. No Q-row in the parent's B§2 carries a value at this commit. [Q-7] and [Q-8] are protocol and forward-model specifications, not frontier inputs; neither supplies a number to B§2.
4. The named verifier for the frontier arithmetic (parent B§4 item 4) covers [Q-8]'s composition arithmetic. **[Q-7]'s generation rule is added to that scope**, since m̄ and the eligibility exclusions feed the same computation.
5. The parent's B§4 remains **UNSIGNED**, and its items 2, 3 and 5 are undischarged. **This addendum does not sign it.**

**Direction audit — the set does not point one way.**

| placeholder | choice | direction |
|---|---|---|
| [Q-7] primary (seeded selection) | between the brackets by construction | **neutral** |
| [Q-7] ICC-upper row | consistent masking, largest ICC | favours EMPTY |
| [Q-7] ICC-lower row | alternation, smallest ICC | favours REOPENING — **the required other side** |
| [Q-7] eligibility exclusions | disclosed, shrink the evaluable ceiling | favours EMPTY, and is reported not absorbed |
| [Q-8] composed model | training gain net of pool hardening | favours REOPENING |
| [Q-8] fixed-pool bound | training gain alone | favours EMPTY |
| [Q-8] disagreement rule | FRAGILE-FRONTIER, not a pick | **removes the direction** |

Three rows favour EMPTY, two favour REOPENING, one is neutral and one removes the choice entirely — and in both placeholders the *bounding* row is the one that opposes the expected outcome, which is what F3's rule asks for and what a set assembled to reach a preferred answer would not contain.
