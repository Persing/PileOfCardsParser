# Producer/Consumer Graph Slice — Handoff

**Written 2026-08-01.** Supersedes `graph-slice-session-brief.md` for current
state; that file is still worth reading for the T1–T6 design rationale, but
several of its numbers are corrected below and in-file.

---

## 0. READ THIS FIRST — where the work actually is

**All of it is on branch `worktree-producer-consumer-slice`, in the worktree at
`.claude/worktrees/producer-consumer-slice`. It is NOT on `master`.**

`master` carries only the first commit (`eb797d3`, the TOKEN_CREATED vocab fix).
Every other commit is worktree-only and unmerged; count them with `git log --oneline master..HEAD`.

Confirm where you are before doing anything:

```bash
pwd && git branch --show-current && git log --oneline -3
```

You want `worktree-producer-consumer-slice`. If you are on `master`, the work is
not there — `cd` to the worktree path above.

The remote-control session (`claude rc`) was observed serving the **worktree**,
so a session opened from the phone should already land in the right place. An
earlier version of this file claimed it served the main checkout on `master`;
that was wrong and is corrected here. Verify with the command above rather than
trusting either statement.

The worktree has its own copies of two gitignored inputs
(`scryfall_corpus_full.json`, `spellbook_eval_set.json`) — already present, do
not re-copy.

---

## 1. What this is

Detect producer→consumer chains across small card sets and report a
**false-positive rate**, per `graph-slice-session-brief.md` §7. Belongs to the
**clause pipeline**, not CDL.

## 2. Current numbers (reproduce with the command below)

```bash
python eval_chain_detector.py --sample 3000     # seed 20260801, ~4 min
```

| step | LINKED TP | LINKED FP | CYCLE TP | CYCLE FP | FP/TP |
|---|---|---|---|---|---|
| detector as first built | 43.6% | 12.4% | 3.1% | 0.2% | 0.08 |
| + PUT_ONTO_BATTLEFIELD | 48.1% | 15.9% | 8.1% | 0.5% | 0.06 |
| + window widened | 48.3% | 16.2% | 8.5% | 0.6% | 0.07 |
| + granted abilities | 57.7% | 17.1% | 9.3% | 0.7% | 0.07 |
| + keyword engines | 62.6% | 17.5% | 10.5% | 0.7% | 0.06 |
| + RESOURCE/ENABLE edges | 67.5% | 20.6% | 16.1% | 1.0% | 0.06 |
| + counter lock A / FODDER | 67.5% | 20.6% | 17.5% | 1.0% | 0.06 |
| + counter lock B (repeatable gate) | 67.5% | 20.6% | 20.0% | 1.0% | 0.05 |
| + restriction-matched body edge | 69.5% | 20.6% | 29.3% | 1.0% | 0.03 |
| + untap target scoping | 69.4% | 20.4% | 28.7% | 1.0% | 0.03 |
| + cost payability on event edges | 67.8% | 19.1% | 26.3% | 0.9% | 0.04 |
| + self-scoped ETB consumers | 65.9% | 11.8% | 21.2% | 0.3% | 0.01 |
| + pooled type rewriter (step 2) | 65.9% | 11.8% | 22.0% | 0.3% | 0.01 |
| + costs of GRANTED abilities | 68.8% | 12.1% | 22.3% | 0.3% | 0.01 |
| + BRANCH MERGE (scope classifier + COPY route) | 68.9% | 11.1% | 24.5% | 0.3% | 0.01 |
| + COPY-route fix (coverage step 1) | 69.3% | 11.7% | 25.1% | 0.3% | 0.01 |
| + combat vocabulary (step 3a) | 69.3% | 11.9% | 25.1% | 0.3% | 0.01 |
| + clone route (step 3c i) | 72.1% | 12.0% | 25.1% | 0.3% | 0.01 |
| **+ DAMAGE_TAKEN entailment (step 3c ii)** | **72.8%** | **12.1%** | **25.8%** | **0.3%** | **0.01** |

**Cycle recall 3.1% → 25.8% (8.3×); CYCLE FP 29 → 8 trials of 3,000, and 8 is
where it has stayed through every coverage step.**

**Reading the last four rows — step 3a moved LINKED TP by 0.0 and that is not a
null result.** `SLICE_NOUNS` scopes slice-eligibility to the
sacrifice/death/token/lifegain family and admits **no combat variant**, so this
table is blind to out-of-family vocabulary by construction. Its FP arm, drawn
from random tuples, is not blind and is what moved (+4 trials). The clone route
and the DAMAGE_TAKEN entailment are in-scope and do show up. **Do not read a
flat TP in this table as "the change did nothing"** — check whether the family
is in `SLICE_NOUNS` first. Deliberately not widened: that changes a headline
number mid-flight, which is what the re-measure-every-baseline rule prevents.

**The last row is a MERGE of two branches that forked at `bd3fdb1` and ran in
parallel all day**, both attacking the self-referential-trigger problem
independently. The rows above are the `claude/fp-autopsy-trigger-analysis`
line; a second line (`worktree-producer-consumer-slice`) reached 66.2% / 15.9%
/ 19.1% / 0.4% by a different route and also built the Gate 1 / Gate 2
machinery now in §9.

The merged detector beats **both** parents on **every** axis, which is the
evidence the two contributions were complementary rather than redundant:

| | LINKED TP | LINKED FP | CYCLE TP | CYCLE FP |
|---|---|---|---|---|
| fp-autopsy alone | 68.8% | 12.1% | 22.3% | 9 / 3,000 |
| producer-consumer alone | 66.2% | 15.9% | 19.1% | 13 / 3,000 |
| **merged** | **68.9%** | **11.1%** | **24.5%** | **8 / 3,000** |

One thing was taken from each side, both settled by measurement rather than by
whose branch it was:

- **`trigger_scope.py` replaces `_is_self_only_trigger`.** Diffed over all
  11,443 event-bearing TRIGGER clauses: 87% agreement, and both directions of
  the disagreements hand-graded. The original lost 1,468 —
  `span.replace(name, ...)` tests the FULL card name while oracle text uses the
  short form, so `When Renet enters` and `When Urza enters` escaped, and its
  `' or '` head test rejected `When this creature enters or dies`. It won 20,
  all battalion (`this creature AND at least two other creatures attack` is a
  conjunction and still self-gated) — folded into `trigger_scope` first.
- **A COPY route was added to `_reenters`.** `_TOKEN_PHRASE` stops at the noun,
  so Kiki-Jiki's `Create a token that's a copy of target nonlegendary creature
  you control` yielded `"token"`, which carries no `creature` and was dropped by
  the body filter — **Kiki supplied nothing at all**, and every one of the eval
  set's **99 certified two-card Kiki variants** failed to close. A copy token
  has the original's characteristics, so it fires the original's own ETB. A
  generic 1/1 Goblin still does not: `Krenko → Massacre Wurm` stays correctly
  refused. +2.2 cycle recall at **negative** FP cost (9 → 8).

The last three steps are a DELIBERATE RECALL LOSS and the first FP reduction
the slice has ever achieved. Read them together with the body-edge step, not
against it:

- the body edge bought +9.3 recall (the largest single gain in the slice)
  at literally zero FP cost — the same 29 trials as every prior step;
- hand-grading its residue (§7) showed 28 of 30 sampled cycles were REAL
  errors, and 76.8% of them pre-dated the step;
- fixing three of those classes gave back 8.1 recall points and removed
  **69% of CYCLE false positives (29 → 9)** and 43% of LINKED FP.

Net against the previous commit: recall +1.2, CYCLE FP −69%, FP/TP 0.05 →
0.01. **The recall that went away was never real** — it is the same
population the grading found to be wrong. Do not "recover" it by loosening
these three gates.

Both lock steps bought recall at *literally* zero FP cost — CYCLE FP sat on the
same 29 trials of 3,000 before and after each. LINKED is unchanged by
construction: the FODDER edge only fires in tuples that already had a DIES edge.
Route A bought 1.4 points and route B 2.5, tracking their 652 / 971 estimated
eval reach closely enough to trust that estimator next time.

**VERDICT: THE SLICE PASSES. Ratified by Nick, 2026-08-03.**

The pre-registered question was never recall. The brief's §7 names it exactly:
the false-positive rate on random same-size tuples "**is the go/no-go**… it is
the entire point of the session," and recall is "the easy half." At **9 FP in
3,000 trials, FP/TP 0.01**, that question is answered and the answer is yes.

An earlier version of this file said 20.0% "is **not a pass**, and should not be
reported as one." **That was wrong** — it applied a recall standard the brief
never set, and it is corrected here rather than quietly dropped. The
over-optimism guard this project runs on cuts both ways: a criterion invented
after the fact is unsound even when it is the pessimistic one.

Why §8's criteria left this ambiguous is recorded honestly: they specified
FP-vs-TP *relationships* and no recall floor, so no recall number had a verdict
attached. Nick's ruling names that as an omission in the brief, not a failure of
the work. The completed criteria are in §8.

Caveat: CYCLE FP is 29 hits in 3,000 trials. Low, but don't defend the second
decimal. Slice-eligible is only 4,352 of 44,135 variants (9.9%).

## 3. Architecture, and the one rule that holds it together

```
clause pipeline (5 stages)  ->  tag_extractor emits FLAT event names
                                    |  surface-faithful: tags what the card SAYS
event_lattice.py            ->  subsumption + entailment; the ONLY module
                                allowed to reason about relations
interceptor_scope.py        ->  GLOBAL vs SCOPED replacement classification
chain_detector.py           ->  Profiles + 3 edge kinds + cycle detection
eval_chain_detector.py      ->  recall + FP
```

**ATTRIBUTION vs CAPABILITY is the load-bearing distinction.** The emitter
answers attribution (whose event is it) and must stay surface-faithful — that is
what makes it auditable clause-by-clause against oracle text. Capability (what
can this card do) lives in `chain_detector`'s Profile. Granted abilities and
keyword engines are both handled there for exactly this reason. **Do not push
either back into `tag_extractor`.**

Three edge kinds, reported separately and never collapsed:
- `event` — producer event satisfies a consumer trigger, via the lattice
- `resource` — A's mana output covers B's mana cost
- `enable` — A refreshes a consumable B's COST needs. Two forms, distinguished
  by the edge's `event` field, not by a fourth kind: `UNTAP` (A untaps, B has a
  `{T}` cost) and `FODDER` (A returns itself, B has a sacrifice-a-creature
  cost). The kind space describes RELATIONS, not mechanisms.

## 4. Verification (all must stay green)

```bash
# new this slice
python validate_event_lattice.py         # 58 assertions, T1-T5 + real-card T3
python validate_interceptor_scope.py     # 23 hand-graded cards
python validate_chain_detector.py        # 44 roster entries + gate tuples
# existing suite
python validate_clause_splitter.py       # macro F1 1.000, 36/36
python validate_numeral_extractor.py     # 62/62
python validate_type_classifier.py       # 158/159
python validate_tag_extractor.py         # 145/159
python validate_structural_linker.py     # 29/30
python validate_gold_schema.py           # 0 problems
python validate_corpus_invariants.py --gold    # 6x PASS  <- POSITIVE CONTROL
python validate_corpus_metamorphic.py --gold   # 3x PASS  <- POSITIVE CONTROL
python crash_sweep_structural_linker.py  # 0 crashes / 101,422 clauses
python check_corpus_snapshot.py          # PASS
python validate_corpus_invariants.py     # A1/A2 PASS, A3 28, A4 24, A5 32,
                                         # A6 351, A7 887 (see below)
# CDL side, parser.py is shared
python analyze_full_pool.py              # 35.8% (10,708) -- see §6
python check_confirmed_encodings.py      # 42/42
```

A7's 887 residue is **deliberately left flagged** — unlike the COST residue it
is genuinely unfinished work (CAST/ATTACKS/BLOCKS), not impossible output.

**A7 was recorded as ~1,650 in the first version of this file and measures 887.**
That is a large unexplained-looking improvement, so it was checked rather than
accepted: nothing in the repo imports `chain_detector` except the eval and its
validator, so the counter-lock work cannot reach A7, and the working tree
differed from HEAD in that file alone — 887 is HEAD's value, not a new one. The
drop direction is what section 5's own vocabulary fixes predict, since each made
previously-eventless producers emit (life-gain numerals 2,400 clauses, damage
numerals 2,370, return-to-battlefield 1,557). The stale figure was never
updated after those landed. The *exact* commit was not bisected — doing so needs
the gitignored corpus inputs in a second worktree.

## 5. THE recurring bug class — eleven occurrences, read this before adding vocabulary

Every one was a regex matching the wrong or too-narrow sense of a word, and
**not one was caught by an automated check**. A6 only sees TRIGGER; A7 only
flags text matching a pattern that *already exists*, so a too-narrow pattern is
invisible to it by construction.

1. `\bdies?\b` matched the **noun** ("roll a six-sided die") — 5 cards
2. `\bgains?/loses? life\b` missed the numeral form — **2,400 clauses**, and it
   broke T6's own worked chain (Zulaport emitted nothing)
3. `\bdeals? damage\b` missed the numeral form — 2,370 clauses
4. `_find_cost_colon` ignored quotes — 319 cards mis-split
5. ETB "has no producers" was true of `\benters?\b` and false of the concept —
   the real form is `return/put … to the battlefield`, 1,557 clauses
6. That pattern's window was `{0,60}`, too tight — 198 more clauses

(#7 is the passive-consumer miss logged in §7.) Both of the following were hit
while building the counter lock, by someone who had just read this section:

8. **"Counter lock" was true of Melira and false of the concept.** The scoped
   sense matters: `This creature can't have counters put on it` (Melira's
   Keepers, Tatterkite) is SELF-only and locks nothing else, and
   `That player can't get counters` (Suncleanser) is an opponent rider that a
   `players can't get counters` alternative written for Solemnity swept in. The
   unscoped pattern ran 8 cards at **37.5% precision**; scoping it to *creatures
   you control* left 4 at 100%.
9. **`\benters?\b` matched `When this creature enters` — the card's OWN etb**,
   which fires once, not once per loop iteration. This is #5 recurring in a new
   context and it cost a whole measurement round at ~8% precision. The
   discriminator is MTG's own templating: `When this creature enters` (self,
   once) versus `Whenever a/another creature enters` (repeatable).

Two more from the same work, both about clause STRUCTURE rather than wording,
and both worth reading before writing any card-level predicate:

10. **Asking two questions of a CARD silently pairs different abilities.** "Has
    an in-loop trigger" AND "has a +1/+1 effect" is true of Hollowmurk Siege,
    which triggers on counters and pumps on attack — two unrelated abilities.
    Ezuri, Political Triumph and Shang-Chi all pass the same way. Clauses come
    back FLAT and in source order with no grouping key, so a card-level `any()`
    over clause types is almost always the wrong shape; segment on TRIGGER/COST
    heads first. This alone was most of route B's false positives.
11. The splitter puts a trigger's EFFECT on a separate ACTION clause, so a
    filter requiring effect text *on the TRIGGER clause* silently matched
    nothing — 9 cards, none of the four known-good locks, which reads as a
    vocabulary miss rather than a bug.

And a rider on #10: a gate can live INSIDE the effect clause. Shelinda's `if
its power is less than ...` trails the effect span, so inspecting only the
clauses BEFORE it let it through.

**Two rules that follow:**
- **Hand-grade a random sample after any vocabulary change.** Every one of the
  six was found by reading cards, or by a smoke test on a card whose answer was
  already known. Corpus-scale checks found none of them.
- **Verify a regex fix by diffing old-vs-new matches across the corpus, never by
  the emission count.** `(?<!a )` to block "a die" also blocked every subject
  whose *name* ends in "a" (Cormela, Keiga, Elenda, Oketra). The count showed
  −6, a plausible-looking over-count; the diff showed 13 affected clauses.

Sizing a match window by eye is **0 for 2** — both times the corpus max sat just
past the boundary. Measure the distribution.

## 6. Deliberate decisions not to re-litigate

- **`event` is reused for producers; direction derives from `clause_type`.** No
  second key. A5 permits it (it type-restricts phase/whose_turn/cost_components/
  is_mana_ability and deliberately not `event`).
- **REPLACEMENT never emits.** Genuinely bidirectional; one key plus
  type-derived polarity cannot hold both. STATIC never emits either.
- **`_COST_PRODUCIBLE = {SACRIFICE, DISCARD}`** — a cost can only produce what a
  cost can *pay*. All 46 excluded clauses were read; every one is a mis-typed
  ACTION from a splitter cut inside a quoted ability.
- **`_ACTION_PRODUCIBLE` is an EMPIRICAL gate** — an event joins only if a
  hand-graded random sample is clean. CAST (~70% FP), ATTACKS (~33%), BLOCKS
  (~25%) are excluded on measurement and each needs its own shape pass.
- **DIES / LEAVES_BATTLEFIELD / ETB never emit from surface text.** 157 clauses
  read, zero genuine producers. They are reachable *only* through the lattice.
- **DESTROY is an ATOM, not a zone term.** A ZoneChange term asserts the move
  *happened*; destroy is an *attempt*. Modelling it as a zone term reproduced
  Forge's bug exactly and T3 caught it.
- **A sac outlet consumes no EVENT.** `Sacrifice a creature:` is a COST, so
  Viscera Seer profiles `C=[]` and the aristocrats loop cannot close through
  the event graph at all. The return edge is a cost refresh (`FODDER`), not an
  event. This is why adding death-adjacent vocabulary never closed these loops.
- **The FODDER edge is GATED on a counter lock pooled across the tuple**, and
  the gate is the finding, not a safety margin. Persist returns a body *once*;
  without a lock the loop is a straight line. The eval set agrees exactly —
  `Kitchen Finks + Viscera Seer` has **0** variants as a pair, against 12 that
  add a third card removing the counter. An ungated FODDER edge would call
  every persist-plus-outlet pair a combo.
- **Route B of the counter lock (+1/+1 annihilation, CR 704.5q) is BUILT, and
  it needed two ideas that are not vocabulary.** Three regex rounds had
  plateaued at 60% precision (1,282 cards → 265 at ~8% → 10 at 60%), which is
  the signature of a missing distinction rather than a loose pattern:
  - **Ability segmentation.** Asking "has an in-loop trigger" and "has a +1/+1
    effect" of the same CARD pairs a trigger from one ability with an effect
    from another. That was most of the FPs — Hollowmurk Siege triggers on
    counters and pumps on attack; Ezuri, Political Triumph and Shang-Chi fail
    identically. Clauses arrive flat and in source order, so a TRIGGER owns
    everything after it until the next head.
  - **The repeatable-gate test**, which is the real content. A gate only
    matters if the loop cannot pay it EVERY pass: `pay {1}` and `discard a
    card` are finite, a power comparison is board state, but `if it's the first
    time ... this turn` **resets**, because persist returns the creature as a
    NEW OBJECT. That is why a blanket CONDITION filter is wrong — it kills
    Stalwart Successor, which genuinely works. This is the RESOURCE edge's
    question ("can B afford it?") generalised past mana.

  Result: 10 cards, hand-graded, no known FP. Note the gate must be read inside
  the effect clause too — Shelinda's `if its power is less than` is a trailing
  rider on the effect span and was the last FP standing.
- **CDL baseline restated 36.2% → 35.8%** on Nick's explicit ruling. Those 117
  cards were clean only under a misclassification; `check_confirmed_encodings`
  stayed 42/42. **Do not "fix" this back.**

- **Restriction matching generalised the FODDER edge, and needed NO new
  primitive.** `persists`/`needs_fodder` became `Supply`/`Demand` records; the
  rule became a verified match over three axes plus a payability check. Both
  booleans are kept — the validator's census reads them and the lock gate
  still reads `persists`. Each axis was added because it was a MEASURED
  over-fire, never on principle:
  - `kinds` — `Sacrifice a Goblin` is not paid by a Zombie. Xathrid
    Necromancer fires on a HUMAN dying and makes a ZOMBIE, so the pair does
    not loop; every listed variant carries a type-changer.
  - `props` — One with the Kami needs a *modified* creature, and counters are
    modifications. State predicates, not types, and unverifiable fails closed.
  - `count` — Tooth and Claw eats TWO bodies and makes one. Net-negative is
    never a loop.
  - full-cost payability — Cauldron of Essence is `{1}{B}{G}, {T}, Sacrifice
    a creature:`, and a body neither untaps it nor pays its mana.
- **A supply's TRIGGER repeatability is a POOLED question and is deliberately
  NOT a filter.** Sun Titan returns on enters-or-attacks and is not repeatable
  alone — but the Aura in each listed variant is exactly what re-triggers it.
  Gating on it removed the true positives with the false ones: recall −5.3
  points and the share of variants whose third card was load-bearing fell
  29.4% → 3.6%. This refutes the plan's assumption that the filter half was
  separable from the pooled half on every axis. It is separable for kinds,
  props and count; it is not for repeatability.

- **The POOLED ADDITIVE CHANNEL is built, and it is the slice's one new
  primitive.** Interceptors are subtractive — Rest in Peace breaks an edge.
  This is their counterpart: a static that makes a match SUCCEED which would
  otherwise fail, pooled across the tuple for the interceptors' own reason.
  It relaxes the `kinds` axis and NOTHING else — a type rewriter does not make
  a token nontoken and does not make anything `modified`.

  Roster is 5, hand-graded from the 8 the pattern finds, and pinned by name in
  `validate_chain_detector` alongside the lock roster. The three exclusions are
  the same scoping lesson route A cost two passes to learn:
  - **Rukarumel, Biologist** grants only to Slivers and NONTOKEN creatures, and
    a created token is exactly the body this channel exists to enable
  - **Mirror Entity** is costed `{X}` and overwrites base power/toughness
  - **Volatile Claws** is an instant, `until end of turn` — not a battlefield
    static, which is what "pooled" means here

  The validator also pins the GATE, not just the roster: Xathrid Necromancer +
  Shilgengar must stay OPEN, and each of the 5 must open it. That is the
  counter lock's gate test one axis over, and it is the assertion that would
  catch the channel silently becoming a wildcard.

- **The channel does NOT extend to return-repeatability, and that was decided
  by reading the cards rather than by the shape.** The plan expected two
  payoffs; the second one dissolved on inspection. `False Demise`, `Changing
  Loyalty`, `Unholy Indenture` and `Minion's Return` are Auras, and an Aura on
  a creature that dies goes to the graveyard WITH it — so each returns the
  creature exactly ONCE. They are not pooled enablers at all. The Sun Titan
  loop works because **Sun Titan returns the Aura** (mana value ≤ 3), which is
  a mutual two-card return, not a static property of the tuple. Only `Gift of
  Immortality` self-returns. Do not model these as rewriters; the honest
  version is an ordinary edge over non-creature permanent returns.

- **THE MISS POPULATION HAS NO LARGE COHERENT CLASS LEFT. Measured
  2026-08-03; read this before planning another recall push.** A census over
  the current detector (3,413 misses; 56.6% one edge short, 43.4% no edges at
  all) plus a gate-attribution pass produced these sizes, and every one of
  them is smaller than the argument for it predicted:

  | candidate | variants it actually reaches |
  |---|---|
  | costs of granted abilities | **+13** (built; LINKED +2.9 though) |
  | tokens-as-mana-sources | **+23** |
  | token doublers (×2 on quantity) | **21** |
  | pooled cost reducers | **4** |

  The doubler/cost-reducer extension of the additive channel was proposed off
  the invisible-card census (six doublers, ~320 slots) and is worth **25
  variants**. 92% of mana shortfalls are `0 produced vs N needed` — a zero,
  which no multiplier fixes. **Do not build it.**

  GATE ATTRIBUTION, i.e. how much recall each new gate holds shut: self-ETB
  204, counter lock 110, cost payability 99, trigger restriction 85, typed
  sacrifice 4, supply count 1. Total ~503 of 3,413 — **the gates hold 15% of
  the misses and the other 85% has nothing to do with them.** Recall is not
  low because the FP work over-gated, and the two biggest holders are the two
  that SHOULD hold a lot (self-ETB blocks hand-graded errors; the counter lock
  is the Kitchen Finks discipline). Do not loosen either to buy recall.

  Method note worth keeping: the attribution script calls the detector's OWN
  predicates (`matches`, `satisfies`, `_rest_of_cost_payable`, `_reenters`)
  rather than re-deriving them with regexes. The three previous regex-based
  attribution passes all drifted from the code, and this one found a live bug
  (`rewrites` not threaded to the demand-side `satisfies`) the eval could not.

## 7. Known residue, logged not fixed

- **THE OVER-FIRE RESIDUE, HAND-GRADED 2026-08-02. Read this before trusting
  the recall number.** 380 distinct 2-card cores close a loop inside a listed
  3-card variant without using the third card, and are not themselves listed.
  30 were sampled (8 heaviest by variant weight + 22 random, seed 20260802)
  and graded card-by-card.

  **28 of 30 are genuine detector errors. Only 2 are listing artifacts** —
  Avid Reclaimer + Freed from the Real and Forensic Researcher + Kelpie Guide
  both cycle forever at net-zero mana and produce nothing, so Spellbook lists
  them only with a payoff. So the over-fire is REAL and is not explained away
  by Spellbook's coverage. That was the open question and the answer is the
  unfavourable one.

  **76.8% of the 380 cores (292) already over-fired at HEAD**, measured by
  running the pre-change `chain_detector` over the same cores. 88 are new with
  this change. So the residue is mostly a pre-existing debt this step made
  visible, not damage it caused — but 88 new ones is not zero.

  Failure classes, in descending count over the 30:
  - **Self-ETB consumer (10).** `When this creature enters` is consumed as if
    ANY ETB satisfies it, so two blink/return creatures form a bogus ETB↔ETB
    pair. Pre-existing, and it is the same class as the FP autopsy's finding
    that 69% of CYCLE false positives were pure-event ETB↔ETB. This is the
    single biggest error class in the slice and it is now measured twice.
  - **Cost payability on EVENT and RESOURCE edges (8).** The new check gates
    only body edges. Emiel the Blessed's `{3}` blink and Redcap Thief's one
    Treasure is net-negative; the listed variants all add a cost reducer.
    Also `mana_in` takes the CHEAPEST activation, which is wrong when the
    loop must pay a specific dearer one (Dino DNA's `{6}`, not its `{1}`),
    and mana is a scalar with no COLOUR (Ashnod's `{C}{C}` does not pay
    Bloodsoaked Champion's `{1}{B}`).
  - **Unmodelled trigger restrictions on EVENT edges (5).** Same gap, other
    half: restriction matching gates body edges only. Missy returns a
    creature as an ARTIFACT and then wants a *nonartifact* death; Soul
    Collector wants a creature *it damaged*; Jackdaw Savior wants *flying*
    and *lesser mana value* — the latter strictly decreasing, so that loop
    provably terminates.
  - **Untap target scoping (4).** `untaps` is a boolean with no target.
    Famished Paladin untaps ITSELF, so Soulmender stays tapped and there is
    no loop. Blasting Station likewise.
  - **New with this change (4).** A returned AURA counted as a body (Cass,
    Hand of Vengeance); `Pay 1 life` is a finite gate the payability check
    does not read; a token supply with an unmodelled precondition (Words of
    Wilding needs a draw); and the deferred RETURN-repeatability case above.

  Three of those five classes are ONE idea: restriction matching and cost
  payability are gated on body edges but not on event or resource edges. That
  is the obvious next move and it is a FP reduction, not a recall gain.

  **UPDATE, same day — three classes fixed, and the sample was re-run against
  the fix rather than assumed.** Untap target scoping, cost payability on
  event edges, and self-scoped ETB consumers are all built (§2). Result:
  over-firing cores **380 → 203**, and of the 30 graded cores **18 no longer
  close** — 18 of the 28 errors, with the 2 correct ones still closing as they
  should. CYCLE FP 29 → 9.

  One logic error of mine was caught by re-running the sample and would not
  have been caught by the eval: `_reenters` initially accepted a PERSIST route
  as satisfying another card's self-ETB. Persist re-enters SRC, not DST, so
  Putrid Goblin returning itself does not re-fire Sling-Gang Lieutenant's own
  enters trigger. It cost 0.6 recall and no FP — invisible in the aggregate,
  visible immediately in the graded list. **Re-run the graded sample after any
  change to these gates; the eval alone will not tell you.**

  The 10 errors still standing, all classes deliberately not addressed:
  restriction matching still does not reach EVENT edges (Missy wants a
  *nonartifact* death and returns an artifact; Jackdaw Savior wants *flying*
  and *lesser mana value*; Soul Collector wants a creature *it damaged*);
  mana has no COLOUR (Ashnod's `{C}{C}` does not pay `{1}{B}`); a tapped mana
  source is not checked for untapping (Chromatic Orrery); Goblin Welder needs
  a third artifact object; and two are mine — a returned AURA counted as a
  body (Cass, Hand of Vengeance) and a token supply with an unmodelled
  precondition (Words of Wilding needs a draw).

- 64 quoted-*continuation* clauses attribute a grantee's event to the outer
  clause (down to ~9 after the colon fix). Undetectable locally.
- CDL has no encoding for ability-granting STATIC lines (`X has "…"`), ~319
  cards. **CDL work, out of slice scope.**
- Passive consumer forms: **measured, and much smaller than this file used to
  claim.** 199 clauses carry `is sacrificed/destroyed`, and **182 already emit
  correctly**. Of the 17 that do not, most are anaphoric CONDITION riders (`If
  a creature is destroyed *this way*`) which are correctly eventless — they are
  not consumers. The genuine misses are Jaws and Tide of War's two ACTION
  clauses. **~4 cards, not a class**, so calling it occurrence #7 of §5
  overstated it.
- `Abandoned Sarcophagus` is a recorded borderline in the interceptor
  classifier (SCOPED by conservative default; arguably GLOBAL).
- **A route-B lock's trigger restriction is not checked against the persist
  creature.** Ivy Lane Denizen wants a GREEN creature and Kellan Joins Up a
  LEGENDARY one. Both are kept because the restriction is satisfiable by
  choosing the partner, but the tuple-level model cannot verify that the
  persist creature in *this* tuple satisfies it — so Ivy Lane + a non-green
  persist creature + an outlet is a false cycle. Narrow (it needs all three in
  one tuple) and it did not move the measured FP, but it is the known soft spot
  in route B.
- **A self-sacrificing COST can close an event cycle it cannot actually
  repeat.** Found while testing route B, and it PREDATES this work: Durable
  Handicraft's `{5}{G}, Sacrifice this enchantment:` produces SACRIFICE → DIES,
  a persist creature returns and entails ETB, which the same card consumes — a
  two-card cycle from a cost that can only ever be paid once. The detector has
  no notion of a cost that destroys its own source. Not fixed; logged because
  it is a *class* (one-shot costs generally), not one card.

## 8a. RATIFIED CRITERIA (Nick, 2026-08-03) — the complete rule

The brief's §8 specified FP-vs-TP relationships and **no recall floor**, which
is why 22.3% sat without a verdict for a whole session. These complete it.

**1. The go/no-go — PASSED.** FP on random same-size tuples. 9/3,000, FP/TP
0.01. Recall is not and never was the gate.

**2. Recall is measured PER (variant, in-scope-feature) PAIR, not per variant.**
Whole-variant recall conflates scope with capability. The slice implements 8 of
~20 events and deferred MANA_ADDED / UNTAP / TAP (#4 / #9 / #2 by corpus
volume), so every mana, untap and storm loop is unreachable *by construction* —
and a variant producing several features was being scored on all of them. The
per-pair cut holds scope constant. Measured 2026-08-03:

| cut | pairs | recall |
|---|---|---|
| whole-variant (the old number) | 4,352 | 22.3% |
| per-pair, all in-scope features | 112,479 | 28.8% loose / **25.7% strict** |
| bar family (sac/death/LTB) | 63,813 | 31.9% loose / **28.4% strict** |
| bar family, engine plausibly in scope | 18,266 | **36.8% strict** |

STRICT = the cycle's production, closed under the lattice, covers that feature.
Use STRICT. LOOSE only asks whether some cycle was found in the variant.

**3. THE BAR: ≥60% strict per-pair recall on the sacrifice/death/LTB family.**
A judgment call and a *diagnostic* threshold, not a quality target — below
roughly half, more than half the family's own known cycles are missing, which
means the event model is wrong rather than incomplete. It exists to detect
breakage. **STATUS: FAILING at 28.4%–36.8%.** See §8b.

**4. Whole-eval recall: TRACK, DO NOT GATE.** No bar until the event vocabulary
is complete. A bar against a knowingly-incomplete event set measures the
scoping decision, not the code.

**5. DO NOT GRIND THE TAIL.** The 2026-08-03 census found no concentrated
narrowness left (§6). Long-tail widening is exactly where precision gets traded
for a few points, and **FP/TP 0.01 is the asset** — it is what makes this an
explanation engine rather than a suggestion engine. Narrow rules to catch tail
cases are how that erodes.

**6. Pre-registered bar for the NEXT change (TAP/UNTAP/MANA_ADDED): FP/TP ≤0.05,
STRATIFIED — applied separately to pure-event edges and to resource/enable
edges.** That is the value this pass was entered at, so the rule is "do not
regress past where you already were."

**The stratification is load-bearing, not bookkeeping.** §8c measured that 6 of
the 9 existing FP cycles already run through a resource or enable edge (4
resource, 5 enable, 3 pure event). TAP/UNTAP/MANA_ADDED widen exactly those
relations. An AGGREGATE gate is therefore the wrong instrument: it can stay
green while the resource/enable stratum degrades badly, masked by clean
pure-event edges — or breach while the new events are fine and something else
moved. Either result is unattributable, which is the exact failure A6 exists to
catch. A stratified breach names its own location.

**6a. PRE-COMMITTED NARROWING — decided 2026-08-03, before the number exists.**
Choosing how to narrow after seeing a red number is the same post-hoc problem as
the recall bar, only faster-moving. So the response is fixed now, in order, and
applied until the breaching stratum is back under 0.05:

1. **The explicit-naming rule.** A resource or enable edge counts only when
   producer and consumer both NAME the resource — the untap must name a
   permanent kind the consumer's `{T}` cost actually sits on, and mana must
   match in COLOUR and not merely in quantity. Never on the two cards merely
   co-occurring in a cycle. (Colour is a known live defect: Ashnod's Altar's
   `{C}{C}` currently pays Bloodsoaked Champion's `{1}{B}` — graded in §7.)
2. **Extend `_rest_of_cost_payable` to the resource/enable stratum.** It already
   gates body edges and does not reach these; a mana source that needs untapping
   every pass is not a repeatable resource (Chromatic Orrery, graded in §7).
3. **If still >0.05, the three events fail the §6 empirical gate** exactly as
   CAST (~70% FP), ATTACKS (~33%) and BLOCKS (~25%) did, and are excluded
   pending their own shape pass. This is the pre-registered kill for the
   vocabulary work itself, and it uses the rule §6 already established rather
   than inventing a new one.

**Which consumer sets the bar, and it matters more than the number:** for
*verified synergy explanation* recall is nearly free — show a verified chain
when you have one, fall back to the LLM's stated reason otherwise, so low recall
means fewer verified badges, not wrong output. For *combo discovery* recall is
the product. If explanation is the near-term consumer, 22.3%/28.4% at FP/TP 0.01
is already shippable and the recall question closes as a side effect of the
vocabulary work.

## 8b. THE BAR FIRED, THE STRUCTURAL CHECK RAN, AND IT CAME BACK CLEAN

**RESOLVED 2026-08-03. The bar was mis-set at 60%; the event model is not
broken.** Per the ratification's own terms — "if it comes back clean, the bar
was mis-set and the vocabulary work proceeds under criterion 6" — that is the
outcome. §8's ordering ("check T1 first, then coverage of the deferred events")
was followed and has now discharged its first half.

The check was run because it is **binary, cheap and denominator-independent**,
not because the rate failed. That justification matters: 36.8% is a LOWER BOUND
on recall, not an estimate, so the bar's failure was as uncertain as its passing
would have been. T1 either fires or it does not, and no proxy filter enters that
question.

**Transitivity — FALSIFIED, by two independent measurements.**
- Direct: `SACRIFICE → LEAVES_BATTLEFIELD` **fires**, and by direct subsumption
  in the zone lattice rather than a chain of one-hop entailments — so there is
  no one-level ceiling to hit. `DIES → LEAVES_BATTLEFIELD`, `DIES →
  PUT_INTO_GRAVEYARD` and `SACRIFICE → PUT_INTO_GRAVEYARD` all fire too.
- Distributional: the predicted signature was sacrifice high → dies medium →
  LTB near-zero. Measured, it is SACRIFICE 31.5%, DIES 30.2%, LTB 24.6% —
  uniform, which is the "not transitivity" branch.

(A `SACRIFICE → ZONE_TO_GRAVEYARD` miss in the first probe was **my typo**, not
a lattice defect: the event is `PUT_INTO_GRAVEYARD`. `ZONE_TO_GRAVEYARD` is the
brief §6's name for it and does not exist in the vocabulary.)

**RETRACTED: the consumer-scarcity explanation.** An earlier version of this
section said 109 consumers of SACRIFICE against 3,321 producers was a 30:1
ceiling. **That was wrong, and internally inconsistent with the paragraph above
it.** Subsumption means a SACRIFICE producer already reaches the DIES listeners
(1,225), the LTB listeners (194) and the PUT_INTO_GRAVEYARD ones — an effective
pool of ~1,528, so roughly 2:1, not 30:1. Comparing same-event counts while
having just proven cross-level matching works was the error. It matches Forge's
own distribution from the research pass (1,351 dies-triggers against 114 `Mode$
Sacrificed`, 12:1): sac payoffs listen at the GENERAL level by design, and the
lattice is what makes that reachable.

**What actually explains it: NOT scope, and NOT vocabulary.** Two measurements,
2026-08-03:

*Discriminator — what do triggers in MISSED variants listen for?* Reported as
lift against hit variants, so it isolates what is distinctive about misses
rather than what is merely common.

| | share of missed variants |
|---|---|
| touches an IN-SCOPE consumed event | **67.7%** |
| touches a DEFERRED one (TAPPED, MANA, …) | **6.6%** |
| other unimplemented | 18.4% |

Every high-lift event is tiny — BECOMES_TARGET 1.6%, DAMAGE_TAKEN 2.4%, CAST
2.1%, TAPPED 5.6%. **ETB is 49.0% of misses at lift 0.92**, the same rate as
hits, and DIES is *depleted* in misses (23.9% vs 60.5%, lift 0.39). The detector
is good at death loops; the misses sit in ETB-consuming variants, where the
vocabulary is already complete.

*Confirmation on the cleanest possible denominator.* Restricting to variants
where every consumed event is implemented, every produced feature is in scope,
and no produced feature hints at an out-of-scope engine — the population that
**should be fully reachable** — recall is **27.6% (2,614 variants)**.
Statistically identical to the 28.8% aggregate.

**So the ~28% is a real capability ceiling, not a scope artifact.** Controlling
for scope completely does not move it. Combined with §6's census (no
concentrated class) and §8b (no structural fault), the account left standing is
that recall is bounded by **EMITTER COVERAGE** — what `tag_extractor` sees on a
card — rather than by lattice vocabulary, lattice correctness, or scope. 19.7%
of missed variants have NO card consuming anything at all, and the invisible-card
list is 268 distinct cards. **That is the clause pipeline's coverage, a
different project from this slice.**

**CONSEQUENCE FOR THE PLAN: the vocabulary work is worth less than expected.**
The discriminator's own pre-agreed reading — "clustering on DIES/ETB, which are
already covered → something else is still wrong and the vocabulary work won't
fix it" — is the branch that fired. TAP/UNTAP/MANA_ADDED addresses at most 6.6%
of missed variants. Do it for COVERAGE COMPLETENESS if that is the goal, but do
not expect it to move recall materially, and do not let it be justified on a
recall argument that this measurement has already falsified.

**The would-form was correctly triaged OUT.** 86 cards against 63,813 pairs
cannot produce a 30% ceiling. It is a correctness defect to fix on its own
merits, and it was not spent on here.

## 8c. FP DISTRIBUTION — the number the explanation consumer actually needs

For an explanation feature, 9 FPs in 3,000 is not the risk; **which** 9 is. Nine
false chains on obscure cards is invisible; nine on staples teaches users the
verified badge is unreliable, which costs more than showing no badge at all.

Measured on the same seed (20260801) that produces the headline FP number.
Prominence proxy: how many Spellbook variants each card appears in.

**None of the 9 FP cycles pairs two well-known cards.** The most prominent card
in any of them is Prosperous Innkeeper (65 variants), then Oboro Breezecaller
(47); everything else is ≤19 and most is 0. No card at staple tier (≥200).

Proxy caveat, stated because it is a real limit: this measures COMBO
prominence, not play rate. Darksteel Citadel and Vivid Creek are genuinely
played lands sitting at 0–1 variants. As lands they would rarely be the subject
of a synergy badge, so the conclusion holds, but the proxy would miss a
played-but-not-comboed staple.

**A finding that feeds criterion 6 directly: 6 of the 9 FP cycles run through a
`resource` or `enable` edge** (4 resource, 5 enable, only 3 pure event). The
existing false positives are already concentrated in the mana/untap relations —
which is *exactly* the family TAP/UNTAP/MANA_ADDED would widen. Criterion 6's
FP/TP ≤0.05 gate is therefore not a formality; the change is being made in the
one place FP already lives. Expect pressure on it and be ready to narrow.

## 8d. Superseded: the original bar-fired note

The ≥60% bar was set on a cut that had **not been measured** when it was set,
which is the only way to set one honestly here. It came back **28.4% strict**
(36.8% excluding variants whose engine is plausibly out of scope). Both are
below the ~50% line the bar's own reasoning calls structural.

By that reasoning this points at the event model being *wrong* rather than
*incomplete* — candidates named at ratification: T1 subsumption not firing, the
would-form conflation, a lattice edge not traversing.

**This re-orders the plan.** Extending to TAP/UNTAP/MANA_ADDED on top of a
family that recovers a third of its own known cycles would build on a broken
floor. Do the bounded structural check FIRST. If it comes back clean, the bar
was mis-set at 60% and the vocabulary work proceeds under criterion 6.

Two honest caveats on the 36.8%, both of which argue for checking rather than
assuming: the "engine in scope" filter is a proxy over produced FEATURES, since
the eval set records outputs and not mechanisms, so the true in-scope
denominator is unknown and could be higher. And the per-pair metric itself took
three passes to get right — `pumped` is consumer-side (so SACRIFICE, a COST,
scored 0.5%), raw `produces` is emitter-side (so DIES/LTB/ETB scored 0.0%, since
§6 records they never emit from surface text), and only the lattice-closed test
is correct. Any future recut must go through `matches`.

## 8. Where to go next

**That design call has been made (Nick, 2026-08-01): counter-based state locks
are IN scope, trigger-meta effects are OUT.** A lock removes a loop's
terminating condition, which is the same shape as the existing `enable` edge;
trigger-meta (Panharmonicon) rewrites the trigger graph itself, a different
order of object and genuinely outside a producer/consumer model.

**Both routes are now built** (§2, §6). Trigger-meta stays out per the ruling,
alongside the 415 static locks §6 excluded.

What route B actually established is worth more than its 2.5 points: **the
repeatable-gate question generalises.** "Can the loop pay this gate on every
pass?" is what the RESOURCE edge already asks about mana, and route B answered
it for costs and conditions. Two places it plausibly pays off next, both
measurable before committing:

**BOTH ITEMS THIS SECTION USED TO NAME ARE NOW RESOLVED OR DEAD.** Restriction
matching is BUILT (§2, §6) and turned out to be far larger than the Ivy Lane
residue that suggested it. One-shot costs are DEAD as a priority: the FP
autopsy (2026-08-02) found 69% of the 29 CYCLE false positives are pure-event
ETB↔ETB pairs, not cost-repeatability, and at FP/TP 0.03 the pre-registered
rule points at narrowness anyway. Do not re-open it on the strength of the
Durable Handicraft anecdote — one example is not a distribution, which is how
it got named here in the first place.

The real next step is named by §7's graded residue, and it is a
FALSE-POSITIVE reduction:

- **Gate EVENT and RESOURCE edges the way body edges are now gated.** Three of
  the five graded failure classes are one idea — restriction matching and cost
  payability exist but apply only to the body edge. Emiel + Redcap Thief is
  net-negative mana; Missy wants a *nonartifact* death and returns an artifact.
  Both checks are already written and just do not reach these edge kinds.
- **Self-ETB consumers**, the largest single class (10 of 30 graded, and 69% of
  the measured CYCLE FP). `When this creature enters` must not be satisfiable
  by another card's ETB. `_B_INLOOP`'s `(?!this\b)` already encodes exactly
  this distinction for route B — it needs to reach the consumer side of the
  lattice. **Expect this to REDUCE recall**, and take that trade: the recall it
  removes was never real.
- **Untap target scoping** — `untaps` is a boolean with no target, so a card
  that untaps ITSELF counts as untapping a partner (Famished Paladin).

Neither is a vocabulary round. If the next context finds itself writing a
fourth regex pass at anything, §5 #10 is the reason it will not work.

Do NOT reach for TAP/UNTAP/MANA_ADDED as "the biggest deferred chunk" — that
ranking is by *corpus event volume*, which is not leverage here. It was
investigated and rejected: only 6.7% of misses have the untap+mana shape, and
mana loops close through cost satisfaction (now built as `resource`/`enable`
edges), not through triggers.

**Do not** aggregate any of this into a deck-level vector and measure strategy
distance. That is the falsified graph probe
(`project_to_use_for_cached_data/MagicSpike/Producer_Consumer_Graph_GoNoGo_v1.md`,
NO-GO 2026-06-06). Flag drift toward it rather than quietly attempting it.


---

## 9. The interaction-signal sub-goal: Gate 1 PASS; Gate 2's 1.160 is a COVERAGE verdict

**Numbers in the body of this section were measured on the
`producer-consumer-slice` line BEFORE the branch merge in §2. Re-measured on
the merged detector, they are:**

| quantity | pre-merge | merged |
|---|---|---|
| our arm | 1,205,242 pairs | **898,566** (−25%) |
| our pooled lift | 1.500 (1.154×) | **1.522 (1.167×)** |
| our stratified | 1.160 | **1.165** |
| **r on certified pairs** | 34.3% (360/1,050) | **31.0% (325/1,050)** |
| pairs we miss | 690 @ 3.233 | **725 @ 3.272** |
| both agree | 360 @ 5.650 | **325 @ 5.780** |
| Spellbook arm | 3.977 / 3.163→4.006 | **3.977 / 3.148→3.988** |
| 2-card LINKED recall | 30.4% | **28.7%** |

**The conclusion is unchanged and stable**: interaction knowledge 3.99, our
edge set 1.165. The Spellbook arm is an external label and does not move with
our detector at all.

**But `r` went DOWN, 34.3% → 31.0%, while cycle recall went UP 19.1% → 24.5%.**
The merge made the detector more selective — it removed ~306k edges, and 35 of
those sat on certified pairs. 2-card LINKED recall fell with it. Registering an
r-gate as "improve on the measured 34.3%" would have used a baseline that no
longer exists, in the wrong direction. Use **31.0%**.

**A first, provisional reading on the noise hypothesis, flagged as arithmetic
rather than measurement.** The merge culled 25% of the arm and pooled lift rose
only 1.500 → 1.522. Back-solving with exp weights assumed proportional to
counts puts the removed edges at ~1.44 against the ~1.52 that stayed — i.e.
the cull did **not** separate signal from noise; it removed edges of roughly
average strength. If our edge population really is one strong stratum plus
noise, these particular gates are not the axis that splits it. That is exactly
what the per-stratum task measures properly, and this back-of-envelope should
not be quoted as its answer. It is blind in two ways, not one: to the removed
edges' popularity composition (a pooled lens), **and** to whether they were
concentrated in particular strata — if the gates culled disproportionately from
one stratum, an average of ~1.44 conceals the very structure task 4 looks for.

### Task 0 — the split, stratified, and the exact recovery arithmetic

Run `python gate2_external_check.py`. Two things that had been carried
provisionally since §A.4 are now settled.

**1. Recovering every missed certified pair does nothing to pooled Gate 2 —
exactly, not approximately.**

```
Σco / Σexp, our arm      1,105,988 / 726,846.2  = 1.5216
+ all 725 missed pairs   1,108,307 / 727,555.0  = 1.5233
ratio vs baseline                  1.1674 -> 1.1688
exp-weight share of the recovered pairs 0.0974%  (count share 0.0806%)
```

Fourth decimal, not third. Certified pairs do carry ~1.2× their count in
expectation weight — they skew popular, per §A.6 — but the effect is
negligible, so §A.4's count-proportional shortcut was sound. **Pooled Gate 2
over all our edges is unre-passable by coverage work. Settled.**

**2. "The detector preferentially catches the strongest combos" SURVIVES, at
roughly two thirds of the magnitude it was carried at.**

| min_cell | caught | missed | ratio | coverage caught / missed |
|---|---|---|---|---|
| 30 | — | 2.344 | — | 0% / 14% |
| 15 | 4.424 | 2.889 | 1.531 | 16% / 52% |
| 10 | 3.851 | 3.401 | 1.132 | 48% / 85% |
| 5 | 4.376 | 3.580 | **1.222** | 88% / 99% |
| 3 | 4.463 | 3.657 | **1.220** | 94% / 100% |

The test was registered before the run: survives only if caught/missed stays
above 1 at thresholds retaining most of both arms. It does — positive at every
computable threshold, never inverting, stable at ~1.22 where both arms are
nearly whole. **But pooled said 5.780 / 3.272 = 1.77.** Stratification pulls
caught down and missed up, so most of the pooled gap was popularity
composition, which is what a pooled figure cannot see. **Quote 1.22, not 1.77.**

### A.13 ladder check — the 185 land at 1.70: neither registered band, and it kills the page-copying confound

`python gate2b_prereq_arm.py`. Registered before the run: **~2.5** would mean
the 185 are 3-card constituents mislabeled as 2-card; **~4.0** would mean
closure-independent lift, i.e. players copying Spellbook pages regardless of
self-sufficiency — §A.6's first caveat with teeth.

| arm | pairs | pooled | stratified (best coverage) |
|---|---|---|---|
| **CLEAN certified (865)** | 865 | **4.552** | **4.338** (99%) |
| constituent of 3-card | 12,649 | 2.820 | 2.450 (100%) |
| **unlisted-prerequisite (185)** | 185 | **1.674** | **1.703** (84%) |
| our detector | 898,566 | 1.522 | 1.167 |
| baseline (unlabelled) | 11,024,418 | 1.317 | 1.000 |

**Registered expectation MISSED — the answer is a third thing.** 1.70 is
nowhere near 2.5 and nowhere near 4.0. The 185 sit just above our own arm and
far below constituents. Recorded as a miss for the prediction, not narrated
into one of the bands.

**But the outcome is more useful than either band, and it decides §A.6's
sharpest caveat.** These 185 pairs **are** published on Spellbook as two-card
variants. If listing drove co-occurrence — if the certified arm's 4.0 were
players copying pages — they would lift like certified pairs. They lift
**1.70**, barely above baseline (1.271× pooled). So **being listed confers
almost no co-occurrence lift; mechanical self-sufficiency does.** The
page-copying confound is substantially ruled out, by data rather than by
argument, and §A.6's first caveat should be downgraded accordingly.

It also independently corroborates the reachability classification: pairs the
detector calls uncatchable are pairs players do not in fact assemble as a unit.
Two different methods — a description-text heuristic and a co-occurrence
measurement — agree on the same 185.

**The yardstick was contaminated and is now clean.** The certified reference
quoted throughout as **3.993** was 17.6% diluted by these pairs. The clean
865-pair figure is **4.338 stratified / 4.552 pooled**. Every future quote of
"the certified reference" should use the clean number; the ladder becomes
**4.34 → 2.45 → 1.70 → 1.17 → 1.00**, with the new rung sitting between our arm
and the constituents and much nearer our arm.

**Comparability note, stated because the discipline demands it.** This run's
baseline is *unlabelled pairs* including those our detector edges (1.317 over
11.02M), whereas §A.9's baseline excluded them (1.302 over 10.13M). That is why
the constituent arm reads 2.450 here against 2.481 there — a ~1% difference
fully explained by the known baseline difference, not drift. Ratios in this
table are internally consistent and should not be mixed with §A.9's.

**Thin-cell caveat on the 185.** Its threshold ladder wobbles
(1.291@30 / 2.124@15 / 1.815@10 / 1.703@5) as coverage climbs 16% → 84% —
the same small-arm artifact §A.9 identified. Pooled 1.674 and the 84%-coverage
1.703 agree closely, so the figure is stable where it is measurable; the @30
and @15 rungs are not quotable.

### Step 2 scoping — 17.6% of the frozen population is UNREACHABLE BY CONSTRUCTION

`python gate3b_stratum_crosstab.py`. Crossing miss-reason against landing
stratum, to turn "SACRIFICE 182" into an emitter work list, surfaced something
that invalidates the work list instead.

**The finding.** 185 of the 1,050 frozen pairs (17.6%) are Spellbook
*two-card* variants whose combo requires an **unlisted third permanent**. Their
descriptions say so outright — "Activate Altar of Dementia by sacrificing **the
persist creature**" — while the eval set's `needs` field is empty across all
44,135 variants and never carried the prerequisite. `Grumgully, the Generous +
Altar of Dementia` is a counter-placer plus a sacrifice outlet: infinite only
with a persist creature that is in neither slot.

Our detector reasons over the tuple it is handed, so it **correctly** finds no
edge. Counting those as misses is a denominator error, not a coverage gap.

| | frozen population |
|---|---|
| pairs | 1,050 |
| require an unlisted persist/undying creature | **185 (17.6%)** |
| of those, caught | 8 |
| of those, missed | **177** |
| r as registered | 33.6% (353/1,050) |
| r over reachable pairs only | **39.9% (345/865)** |

**IT LANDS ALMOST ENTIRELY ON THE HEADLINE STRATUM:**

| landing stratum | misses | unlisted-prereq | reachable |
|---|---|---|---|
| **event/SACRIFICE** | **180** | **167** | **13** |
| UNKNOWN | 136 | 0 | 136 |
| event/TOKEN_CREATED | 88 | 0 | 88 |
| resource/MANA | 85 | 2 | 83 |
| event/LIFE_GAINED | 35 | 0 | 35 |

**event/SACRIFICE is 93% unreachable.** The stratum named as the top coverage
priority — "the family the detector was built around" — has **13** genuinely
reachable misses, not 182. Emitter work aimed at that list would have been
aimed at pairs that cannot be caught.

**The strategic claim from §A.11 does not survive.** It read: 200 needed, 354
tail-shaped available, reachable through tail-landing recoveries alone. Corrected:

> **172 needed. 162 genuinely reachable tail-landing misses.** The r-gate is
> **no longer reachable through the tail alone** — and that is before assuming
> anything less than 100% recovery of every one of them.

Max achievable r on the frozen population is (353 + 520)/1050 = **83.1%**, so
50% remains reachable in principle; it just cannot come from the tail.

**What does NOT change.** The frozen population and the 50% threshold stay
exactly as registered. This was discovered *with results in hand*, and
`gates_registration_v1.md` §5 is explicit that redefining the population
requires a new registration. Re-cutting the denominator now — to the 865 where
r is 39.9% rather than 33.6% — is precisely the laundering the rules exist to
forbid. What changes is the threshold's **meaning**: 50% of 1,050 is 60.7% of
the 865 reachable pairs, and that is the number step 2 is actually working
against.

**Caveats on the 185.** It is a text heuristic over descriptions
(`the persist|undying creature`, `a creature with persist|undying`, excluding
pairs where either named card has the keyword itself), so it is approximate in
both directions and near-certainly a *lower* bound — other prerequisite shapes
(an unlisted token, an unlisted sacrifice outlet) are not detected by it. A
future registration should exclude unlisted-prerequisite pairs on a
purpose-built predicate shipped **inside** the artifact, per A.5 #7.

**Recorded as A.5 #8**, and the most material instance yet: it did not move a
statistic, it inverted a strategic conclusion. Same class — a population whose
members do not all have the property the gate measures — and mine, since I
built the artifact from "2-card Spellbook variants" on the assumption that a
2-card variant is a 2-card interaction.

### Task 3 — miss autopsy: 56% is emitter silence, 6% is actionable, half lands in the tail

`python gate3_miss_autopsy.py`. Why each certified miss was missed (by replaying
`detect()`'s own guards) and where it would land if recovered (from Spellbook's
`produces`, independent of our detector).

**A POPULATION SLIP OF MINE, CAUGHT BEFORE REPORTING — instance #6.** The script
scored **1,060** pairs; the registration freezes the r-gate on **1,050**. The
difference is the 10 pairs `gate2_external_check` drops as undefined (nA or nB
zero inside the colour-identity-legal universe), which this script does not
apply. So its r = 30.9% (328/1,060) is *not* the frozen r = 31.0% (325/1,050).
Immaterial to every conclusion below, but the corrected gate arithmetic is
**525 needed, 325 held, 200 more pairs** — not the 530/328/202 the script
printed. Exactly the class §4a's checklist exists to catch, in the first script
written after the checklist landed.

**Why the 732 misses were missed:**

| reason | n | share |
|---|---|---|
| vocab_gap (both emit, nothing joins) | 223 | 30.5% |
| no_consumer | 188 | 25.7% |
| no_events | 82 | 11.2% |
| one_side_silent | 76 | 10.4% |
| no_producer | 65 | 8.9% |
| near_enable | 52 | 7.1% |
| **blocked_selfscope** | **35** | 4.8% |
| **blocked_cost** | **9** | 1.2% |
| near_resource | 2 | 0.3% |
| **unexplained** | **0** | — |

`unexplained` is zero, so the guard replay is consistent with `detect()` — no
match exists that no guard refused. **Emitter silence dominates: 411 of 732
(56.1%)** are cards where one or both sides emit nothing our vocabulary sees.
`card invisible` is **0, by construction** — the frozen population is built from
cards that resolve to profiles, so the 268 invisible cards were filtered out
upstream. That category belongs to a different population and must not be
counted against the r-gate.

**Actionable — a match existed and a guard refused it — is 44 (6.0%).**
`blocked_selfscope` is **exactly 35**, matching the net 360→325 merge loss.
Suggestive, not proof: 35 was a net figure and gains could have offset losses.

**THE HIGHEST-VALUE FINDING, and it is a bug I introduced.** The blocked
examples are `Dualcaster Mage + Twinflame`, `+ Molten Duplication`,
`+ Three Steps Ahead`, `Fear of Missing Out + Helm of the Host` — archetypal
real combos. `_COPY_TOKEN` matches all of them, but the COPY route added in the
branch merge sits behind `_token_line_repeatable`, which is **False** for
Twinflame, Molten Duplication and Helm of the Host; only Kiki-Jiki's `{T}:`
line passes.

> **In a two-card combo the repeatability comes from the PARTNER.** Dualcaster
> Mage copies Twinflame, which re-creates the token. Requiring the token line to
> be self-repeatable asks whether ONE card is an engine, not whether TWO cards
> close a loop — the wrong question for a pairwise population.

This is the handoff's own repeatable-gate lesson (§6) inverted: that rule asks
whether a loop can pay a gate every pass, and the answer can come from the other
card. **Not fixed here.** Task 3 is an autopsy; fixing mid-audit would blur the
frozen pre-coverage baseline the post-coverage gate is measured against.

**Where the misses would land if recovered:**

| landing stratum | misses | lift | |
|---|---|---|---|
| event/SACRIFICE | 182 | 1.507 | TAIL |
| **UNKNOWN** | **139** | — | |
| event/TOKEN_CREATED | 108 | 1.878 | TAIL |
| resource/MANA | 85 | 1.140 | |
| event/DAMAGE_DEALT | 44 | 1.222 | |
| event/ETB | 41 | 1.119 | |
| event/LIFE_GAINED | 36 | 2.914 | TAIL |
| event/DIES | 29 | 1.135 | |
| event/DRAW | 23 | 1.414 | |
| event/LIFE_LOST | 22 | 1.855 | TAIL |
| event/PUT_INTO_GRAVEYARD | 14 | 1.205 | |
| event/DISCARD | 6 | 2.422 | TAIL |
| enable/UNTAP | 3 | 1.091 | |

**TAIL 354 (48.4%) · BULK 239 (32.7%) · UNKNOWN 139 (19.0%).**

**The number the post-coverage gate needs.** The r-gate wants 200 more pairs
(frozen population). **354 misses are tail-shaped** — so the gate is
arithmetically reachable *entirely* through recoveries that land where the
signal is, without touching the flat bulk. That is the first time coverage work
and signal concentration have pointed the same direction.

The cost split is the caveat: only 44 misses are actionable today; the other 688
need new vocabulary, and 139 (19%) have no predictable landing stratum at all
because their mechanic has no emitter yet. UNKNOWN being a fifth of the misses
is the honest size of "out-of-family", and it is the part no amount of
in-family emitter work reaches.

### Task 4 — per-stratum lift: 84% of the arm is flat, 2.4% carries the signal

`python gate4_stratum_lift.py`. Strata as named in `gates_registration_v1.md`
§2, fixed before the run. Two views because strata overlap: INCLUSIVE (≥1 edge
in the stratum) and EXCLUSIVE (all of a pair's edges in one stratum, disjoint).
The exclusive view is the honest one and is what the verdict uses.

**A REGISTRATION ERROR OF MINE, LED WITH RATHER THAN BURIED.** §A.7's uniform
band was written as `[1.4, 1.6]`, anchored to our arm's **pooled** 1.522 — but
the metric under test is **stratified**, where the arm is **1.167**. A genuine
uniform-weak world clusters near 1.167, so the registered band could not have
been satisfied by the world it was written to describe. This is the A.5 error
class (a number from one scale used on another) committed *inside the
registration built to prevent it*. Fifth instance.

**What survives the error.** The dilution model fails robustly however the
bands were drawn:

| exclusive stratum ≥5% of arm | % arm | stratified |
|---|---|---|
| event/ETB | 32.1% | 1.119 |
| resource/MANA | 22.0% | 1.140 |
| enable/UNTAP | 14.9% | 1.091 |
| event/DIES | 14.6% | 1.135 |

**83.6% of the arm, spanning a range of 0.049**, all sitting at the arm's own
1.167 on a scale that runs to 3.99. There is no dispersion to find. **Weighted
adjacency loses its basis** (§4), and that does not depend on the mis-set band.

**A finding neither registered model covers: strong strata exist, and they are
all tiny.**

| exclusive stratum | % arm | stratified |
|---|---|---|
| event/LIFE_GAINED | 0.5% | **2.914** |
| event/DISCARD | 0.3% | 2.422 |
| event/TOKEN_CREATED | 0.2% | 1.878 |
| event/LIFE_LOST | 0.4% | 1.855 |
| event/SACRIFICE | 1.0% | 1.507 |

`event/LIFE_GAINED` at 2.914 sits **above the constituent reference (2.481)**.
Everything at or above 1.5 is **2.4% of the arm combined**. The registered ≥5%
share floor — set to avoid thin-cell noise — excluded the entire signal-bearing
region. Recorded as an *additional* finding, not a rescue: the dilution model
failed on its own terms, and this is a third structure neither model described.

**Stratum-gate: FAIL.** No stratum reaches lift ≥1.5 with ≥158 certified pairs.
Closest on lift `event/LIFE_GAINED` (3.048, **14** certified); closest on
coverage `event` (218 certified, lift 1.191).

**REGISTRATION GAP, flagged not resolved.** §4's retirement table says the
gates are evaluated *after coverage work*; Addendum B says task 4 *is* the
stratum-gate's measurement — and task 4 ran *pre*-coverage. The registration
does not say which. Deciding it now, with the result in hand, is exactly what
the blindness discipline forbids, so it is left open for explicit ruling.

**Multiplicity — §A.9's caveat confirmed, magnitude modest.**

| band | pairs | pooled | stratified | coverage |
|---|---|---|---|---|
| N=1 | 8,585 | 2.655 | 2.284 | 100% |
| N=2–4 | 2,664 | 2.998 | **2.626** | 89% |
| N=5–9 | 764 | 3.002 | 2.188 | 32% |
| N≥10 | 636 | 3.723 | 2.389 | 8% |

Pooled rises monotonically, confirming the direction. **Only the first two rows
are readable** — coverage collapses to 32% and 8%, the same thin-cell artifact
§A.9 identified in the certified arm, so the N≥10 pooled 3.723 must not be
quoted. On the reliable comparison the effect is **2.284 → 2.626, ~+15%**. So
2.481 understates "pairwise interaction without closure", but modestly: the
floor sits close to the value.

### Task 2a — the constituent-pair probe: a GRADIENT, not a cliff

`python gate2a_constituent_probe.py`. The 40,046 three-card variants yield
47,780 distinct constituent pairs, 47,388 after removing those that are
themselves two-card combos — pairs certified to co-participate in a real
interaction **without being a closed loop**. 12,649 have both cards in ≥20
decks, so this arm is ~12× the certified arm.

| population | pairs | pooled | stratified (100% coverage) |
|---|---|---|---|
| two-card certified | 1,050 | 3.977 | **3.993** |
| **constituent of a 3-card combo** | 12,649 | 2.820 | **2.481** |
| our detector | 898,566 | 1.522 | **1.167** |
| baseline (no label at all) | 10,130,011 | 1.302 | 1.000 |

**The registered middle band.** The bands were fixed in the script docstring
before the run: ~3.5–4.0 meant closed loops carry nothing special, ~1.1–1.5
meant they carry everything, ~1.5–3.5 meant a gradient. **2.481 is decisively
the gradient** — nowhere near either edge.

Consequences:

1. **§A.6's upper-bound caveat is half right.** Closed loops *are* special —
   a looser relation loses ~38% of the lift. But a broad "these cards
   co-participate in an interaction" relation still scores **2.481, well clear
   of the 1.5 bar**. So the achievable ceiling for broader interaction
   knowledge is not 3.99, and it is not 1.5 either; ~2.5 is a defensible target
   for a relation that does not require closure.
2. **The coverage brief changes.** Task 3 assumed the target was "recover the
   725 missed certified pairs". The gradient says closure itself carries
   signal, so the target is edges *nearer the closed-loop end* — a different
   brief than "more edges", and it should reprice the autopsy's categories.
3. **A methodological correction, retroactive.** The constituent arm is flat
   across every threshold (2.479 / 2.481 / 2.481 / 2.481, 100% coverage at all
   four rungs) because it is well powered. The certified arm's climb from
   3.153@30 to 3.993@5 was therefore **thin-cell noise, not a real property**.
   Quote 3.993, the 100%-coverage rung. §A.3's "the ratio rises with coverage"
   reads as a finding; it was an artifact of a 1,050-pair arm.
4. **The detector again catches the stronger ones, mildly.** Among constituent
   pairs: caught 3.198 vs missed 2.615 pooled, ratio **1.223** — the same ~1.22
   as the certified split. Consistent across two independent populations.

**And the diagnostic that matters most for task 4.** Only **0.46%** of our arm
(4,159 of 898,566 pairs) carries any Spellbook label at all. The other
**894,407 edges pool at 1.507 against a 1.302 baseline — 1.157×.** Real, broad,
weak, and almost entirely uncertified. That is the population task 4 has to
characterise, and it is now bracketed from both sides: not noise (it beats
baseline), not certified interaction (0.46%), not closure-shaped (constituents
are only 1.4% of it).

**3. The finding underneath both, and the sharpest statement of dilution yet.**
Certified pairs lift 3.7–4.5 whether we catch them or not, against our own
arm's 1.165 stratified / 1.522 pooled. Back the 325 certified pairs out of our
arm and the remaining **898,241 edges pool to 1.5200**, against 1.5216 with
them in. Certified pairs are **0.036% of our arm by count and 0.038% by
weight** — a rounding error inside our own adjacency. Whatever our 1.52 is made
of, it is not certified interaction.

`subgoal-interaction-signal.md` asked whether real interaction knowledge makes
a stronger learning signal for a recommender, and pre-registered two cheap
gates that could retire the question before any model was built. Both have now
been run. Reproduce with:

```bash
python gate1_deck_density.py      # ~1 min
python gate2_edge_lift.py         # ~10 min, 11.4M pairs
python gate2_external_check.py    # ~12 min -- READ THIS BEFORE BELIEVING GATE 2
```

**Deck source.** The doc names `killtest/decks/` (snek, staxtron, suffering).
That path does not exist in this repo, in any worktree, or in MagicSpike. The
real corpus is MagicSpike's Archidekt census — 4,982 decks with plain-name card
lists, 1,208 of them user-tagged. Name resolution against the CDL corpus is
96.7% median.

### Gate 1 — PASS, and the thresholds do not discriminate

| denominator | decks | degree coverage | median edges | verdict |
|---|---|---|---|---|
| tag family (headline) | 102 | 76.8% | 574 | PASS |
| mechanical family | 2,799 | 68.2% | 271 | PASS |

Criteria were ≥40% coverage and ≥15 median edges, and they clear by ~2× and
~38×. **Coverage clears 40% for 93% of ALL scored decks including every
out-of-family archetype**, so criterion 1 separates nothing. Gate 1 tests only
the floor; it has no ceiling, and a near-complete graph is as uninformative as
an empty one.

Magnitude does discriminate (descriptive, not pre-registered): median degree
runs 12.5 for the tag family, 7.0 reanimator, 2.0 control, 1.0 spellslinger,
while coverage only moves 77% → 52%. The caveat on all of it is hub
concentration — the top TEN nodes touch 61% of edges in-family and 78% overall.

### Gate 2 — FAIL, 1.160 against a frozen 1.5

Pooled lift over all 11.4M pairs of cards appearing in ≥20 decks, with EDHREC's
colour-identity-conditioned denominator, matched on popularity decile.

| statistic | edge | no edge | ratio |
|---|---|---|---|
| pooled lift (primary) | 1.500 | 1.300 | 1.154 |
| mean lift | 1.713 | 1.466 | 1.168 |
| median lift, co-occurring only | 2.681 | 2.429 | 1.104 |
| **stratified by popularity decile** | | | **1.160** |

The result is stable in every direction it was pushed: three estimators agree,
all 55 decile cells land in 1.08–1.32 with none approaching 1.5, and all three
edge kinds agree (event 1.173, resource 1.173, enable 1.065).

### Gate 2's failure is a verdict on OUR COVERAGE, not on the sub-goal

**`gate2_external_check.py` — run this before drawing any conclusion from the
1.160.** Section 3 argues a null would be uninterpretable at low recall. An
earlier version of this file tried to bound that with a mixture model and
concluded the failure was robust. **That conclusion was wrong**, and it was
wrong because two of its inputs were guesses that turned out to be measurable.

Commander Spellbook is human-curated, built with no reference to our
vocabulary, and contributes 4,083 two-card variants: pairs certified by someone
else to interact. Running the identical machinery with the edge label swapped
for Spellbook membership — one sweep labelling every pair both ways, so the
comparison is exact:

| edge label | pairs | pooled lift | vs baseline |
|---|---|---|---|
| our detector | 1,205,242 | 1.500 | 1.154 |
| **Spellbook says combo** | 1,050 | **3.977** | **3.059** |
| — both agree | 360 | 5.650 | 4.346 |
| — **Spellbook yes, we MISS it** | 690 | **3.233** | **2.487** |
| neither (baseline) | 9,832,185 | 1.300 | 1.000 |

Stratified by popularity decile, which is what the gate scores:

| arm | stratified ratio | coverage |
|---|---|---|
| our detector | 1.160 | 100% at every threshold |
| Spellbook, min_cell=30 | 3.163 | 26% |
| Spellbook, min_cell=15 | 3.588 | 81% |
| Spellbook, min_cell=10 | 3.876 | 97% |
| **Spellbook, min_cell=5** | **4.006** | **100%** |

The ratio RISES as cell coverage rises, so the thin-cell reading is the
conservative one. **Interaction knowledge clears 1.5 by 2-2.7×. Ours does not.**

**Three measurement errors this exposed, all in the earlier write-up:**

1. **r is 34.3%, not 66%.** Of 1,050 certified pairs where both cards are
   commonly played, we find an edge for 360. And LINKED recall on 2-card
   variants is **30.4%**, against 66.9% on all variants — three-card variants
   get more chances to throw any edge, so the headline overstated the pairwise
   unit Gate 2 actually sweeps. 30.4% sits right at the ~28% the doc cited.
2. **"Missed pairs lift as hard as found ones" is false.** Measured: the pairs
   we miss lift **3.233** against our found pairs' 1.500 — more than double.
   That assumption was load-bearing for the whole sensitivity argument and it
   was flagged as "could move either way". It moved decisively one way.
3. **The first cross-check run mis-stratified its own Spellbook arm.** `cells`
   is keyed by (decile, ours, spellbook), so selecting "Spellbook" without
   merging across `ours` left two half-size cells per decile, both under the
   threshold — 2 cells and 7% of the arm, reported as 2.120. Section 5 #10's
   shape a fourth time: a filter applied at the wrong granularity. Merged
   first, it is 4.006 at full coverage.

### What this does and does not say

It does **not** retire Layer 4. The earlier version of this section said it
did; that was wrong. The sub-goal asks whether real interaction knowledge makes
a stronger signal, and the Spellbook arm answers **yes** — 4.006 against a bar
of 1.5. What Gate 2 measured is that OUR edges carry about 16% of that, which
is a coverage result.

**So the coverage work section 3 called a precondition is now indicated rather
than optional, and it has a target:** the 690 certified pairs we miss, which
carry more signal (3.233) than the ones we find (1.500).

Three honest limits on the positive — **two of the three have since been
settled by measurement; left in place with their resolutions attached rather
than deleted, because the correction chain is the record**:

- ~~**Spellbook is a database players read.**~~ **RETIRED BY DATA, 2026-08-04.**
  The 185 unlisted-prerequisite pairs are published on Spellbook as two-card
  variants yet lift only **1.703** stratified against **4.338** for
  mechanically self-sufficient certified pairs. Being listed confers almost no
  lift; mechanical self-sufficiency confers nearly all of it. The closure is as
  strong as it gets, because that arm was constructed by accident and is
  therefore untunable.
- **Spellbook catalogues CLOSED infinite loops.** **Resolved half-right.**
  Closure *is* special — dropping it costs ~38% of the lift (3.99 → 2.48) — but
  co-participation without pairwise closure still scores **2.481**, well clear
  of the 1.5 bar. So the ceiling for a broad interaction relation is neither
  3.99 nor 1.5; **~2.5 is the defensible target** for the relation this
  detector actually computes.
- Only **26%** of Spellbook pairs have both cards in ≥20 decks, so the scored
  subset is the popular one — likely the most deliberately assembled.
  **Still live, unmeasured.**

**The certified reference itself was contaminated:** the 3.993 quoted
throughout this section is the *full* 1,050, of which 185 have no two-card
loop. The clean 865-pair figure is **4.338 stratified / 4.552 pooled**. Quote
the clean one.

Co-occurrence also remains a proxy for what a recommender wants (recall of a
held-out card), chosen because it is cheap rather than because it is
equivalent. That caveat survives the reversal unchanged.

---

## 9a. Coverage work and the post-coverage gate ruling (2026-08-04/05)

`subgoal-interaction-signal.md` §A.15 points here for the coverage steps. This
is that record. **r on the frozen 1,050-pair population: 31.0% → 41.6%.**

**Every step was registered before the patch and scored by identity.** The
pattern is fixed and should be kept: simulate the change by replaying
`detect()`'s own matching over doctored profiles, freeze the predicted pair set
as a hashed JSON artifact, write the prose registration, patch, then score with
a script that **loads the artifact and verifies its hash** rather than
re-deriving the set from the prose. That last clause exists because a scoring
script once rebuilt a registered set from its description and got 72 where the
registration said 28.

| step | change | predicted | recovered | r |
|---|---|---|---|---|
| 1 | COPY-route fix (token copy → `_reenters`) | 28 | **28/28** | 31.0 → 33.6% |
| 3a | `_EXTRA_COMBAT` produces `ATTACKS` **+** defeasible `ATTACKS ⇒ COMBAT_DAMAGE_DEALT` | 38 | **38/38** | 33.6 → 37.2% |
| 3c(i) | `_ENTERS_AS_COPY` produces `PUT_ONTO_BATTLEFIELD` **+** card-level COPY supply route | 27 | **27/27** | 37.2 → 39.8% |
| 3c(ii) | defeasible `DAMAGE_DEALT ⇒ DAMAGE_TAKEN` | 19 | **19/19** | 39.8 → **41.6%** |

Zero missing and zero surplus in all four. Artifacts:
`copy_fix_prediction_v1.md`, `combat_vocab_prediction_v1.{md,json}`,
`clone_route_prediction_v1.{md,json}`, `damage_taken_prediction_v1.{md,json}`,
with `score_*.py` beside each.

**Two decomposition results worth keeping.** 3a's halves nested (production
alone 10 ⊂ both 38), so the weaker could have shipped alone. 3c(i)'s did not:
production alone **0**, supply route alone **0**, both **27** — the consumers
are self-scoped, so production without a re-entry route is refused and a route
with nothing produced has no event to carry. It therefore shipped as one unit
with no fallback variant. **Check the decomposition before assuming a
composition-first subset is shippable.**

**Refusals are results.** `CAST` was the second-largest starving family (60
misses) and was **not taken**, on two independent grounds: its biggest cluster
is "copy target instant or sorcery spell", and **a copy is not cast**
(CR 707.10), so emitting `CAST` there manufactures false edges on a rules
error; the remainder would need *every spell in the corpus* as a producer,
which is §8's universal currency and why `_ACTION_PRODUCIBLE` already excluded
`CAST` at ~70% FP. **That exclusion stands.**

**The repair well is dry — do not plan on finding more bugs.** Step 1's fix
recovered at 80% against vocabulary's ~29%, which made bug-hunting look like
the better buy. A systematic sweep of all 437 reachable misses (every card
whose text names an in-vocabulary event its profile does not emit, filtered to
cases where emitting it *would* have satisfied the partner) returned **8
candidates, of which 0 are real** — all replacement or static effects, which
§6's settled policy correctly refuses to let emit. One bug from one audit is
not a reserve.

### Two unreachable classes, frozen as artifacts

Neither is a coverage gap, and emitter work aimed at either buys r only by
manufacturing false edges — which spends the FP/TP 0.01 that is this slice's
one closed asset.

- `unreachable_prereq_v1.json` — **185 pairs**, needing an unlisted third
  permanent (persist/undying prose predicate, imported from
  `gate2b_prereq_arm.is_unlisted_prereq` so the repo holds one definition).
- `unreachable_body_v1.json` — **26 pairs**, an Aura/Equipment whose body the
  partner can neither be nor make. **Structural, not prose**, and **disjoint
  from the 185** (overlap 0).

**Ceiling on the frozen population: 81.4%** (83.1% counting the persist arm
alone). Disclose it alongside every r quote.

**The test is "is there a true edge between these two cards", NOT "does the
pair close a loop."** `Aggravated Assault + Bear Umbra` has no two-card loop —
Bear Umbra is an Aura needing a creature — yet the edge is true and the r-gate
measures ≥1 edge. Flagged pairs are excluded from the *planning* denominator,
never from the r *numerator*.

### The binding constraint is the relation, not the vocabulary

Three independent classes, each needing a **new edge kind** rather than a new
word, together ~110–140 of the 437 reachable misses:

1. **Replacement/static modifiers — 90 of 437 (21%).** `Doubling Season`,
   `Mana Reflection`, `Nyxbloom Ancient`, `Bloodletter of Aclazotz`. They
   modify *another card's* output; they cannot be producers or consumers and
   the policy saying so is right.
2. **Shared-cause co-payoffs — 17 to 52 depending on operationalisation.** Two
   cards triggering off one game action, neither feeding the other.
   **Deliberately not frozen**: a class whose size swings 3× with its
   definition is not ready to be an artifact.
3. The refused `CAST` family, for the same structural reason.

Corroborating evidence from the gate run: the three events added by coverage
work land in the **tail** — `COMBAT_DAMAGE_DEALT` 1.672, `DAMAGE_TAKEN` 1.531,
`ATTACKS` 1.455, all above the arm's 1.167. **New relations come in strong and
small, because rarity is what tail-ness is.**

### The stratum-gate is VOID (commit `7f54cf3`)

Evaluated post-coverage per the registration's ruling. **No named stratum
passes**, and the shape of the failure is the finding: closest on lift
`event/LIFE_GAINED` **3.050 @ 14 certified** against 158 required — *identical
to the frozen pre-coverage baseline of 3.048 @ 14, so four coverage steps moved
it not at all*; closest on coverage `event` went 218 → 331 certified while its
lift went 1.191 → 1.187. **Coverage lands in the bulk, never the tail.**

Projecting maximum achievable coverage: the three strata that can carry 158
pairs are the flat bulk (1.09–1.19); the four clearing 1.5 cap at ≤45. **No
stratum can ever satisfy both criteria**, so the criterion is unsatisfiable on
the frozen population and the gate is **VOID, not FAILED**.

**A void gate supplies neither the fail in the retirement table's fail/fail
cell nor any pass.** It must never later be read as "would have passed under a
fairer bar." Layer 4 is **neither retired nor cleared**.

**`NAMED_STRATA` guard, added before the run.** `gate4_stratum_lift.py`
enumerates strata from the data while the registration fixes a named list;
coverage work introduced three events that did not exist at freeze, so the loop
would have awarded a PASS to a stratum invented by the work it judges. **The
principle, stated correctly because a first attempt stated it too narrowly: a
guard that IMPLEMENTS FROZEN REGISTERED TEXT is always legitimate with
disclosure, even when outcome-changing** — otherwise an implementation bug
found mid-run could never be fixed. A guard that ADDS NEW POLICY needs fresh
registration regardless. Outcome-invariance made this one uncontroversial, not
uniquely clean.

**The void is presumptive and monitored.** `watch_strong_strata.py` is the
registered falsifier: run it after **every** recovery batch. It reports actual
strong-stratum certified accrual and overturns the presumption if the observed
rate, extrapolated over remaining reachable misses at a 95% upper bound, could
bring any named strong stratum within reach of 158. At the ruling:
`event/LIFE_GAINED` projects to **25.2 against 158** at the upper bound over
112 observed recoveries; the other three read UNTESTED and resolve on the next
batch. **Overturning revives the gate as live-and-unsatisfied — it never
converts to a pass.**

### What is exhausted, and what comes next

The **joint retirement table** is exhausted, not the suite. The r-gate is live
at 41.6% with coverage unexhausted and keeps its retirement function through
the economic clause. The stratum-gate's *instrument* died; its *purpose* —
don't build Layer 4 unless signal concentration justifies the architecture —
survives and needs a fresh instrument before any go decision.

**Frame for that fresh registration, fixed before it is written.** Every party
who could write it holds every result, so blindness is unavailable; its
substitute is a threshold that is **the output of a calculation whose inputs
are not the lift tables**. Results may legitimately choose *what to measure*.
Results may never choose *what counts as passing*. Derivation order, itself
registered: **protocol → power → eligibility** — fix the Layer 4 eval protocol
(held-out design, arms, metric), specify the minimum recall delta worth
detecting, derive the minimum certified-pair count per cell from a power
target, and only then check eligibility. **If the derived bar exceeds what the
tail can ever hold, the conclusion is that the frozen population is too small
to test the sub-goal at stratum granularity** — a legitimate negative result
about experiment design, not a bar to lower.

Unconditional throughout: three arms (baseline / tags-only control /
tags+edges) per §4, sparse tail-only adjacency as the live architectural
variant, and recall only — nothing here may be aggregated into a deck-level
vector for strategy distance.
