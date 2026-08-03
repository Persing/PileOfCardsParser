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
| **+ consumer subject scope** | **66.2%** | **15.9%** | **19.1%** | **0.4%** | **0.02** |

**Cycle recall 3.1% → 19.1% with FP/TP falling 0.08 → 0.02.**

The last row is the first step that ever moved CYCLE FP, which had sat at 1.0%
through every prior addition — 29 trials of 3,000 down to 13. It cost 0.9 points
of cycle recall, and those 26 tuples were checked rather than accepted: they are
right-answer-wrong-reason. Samwise Gamgee + Cauldron Familiar closed on
`Samwise → Cauldron Familiar (ETB, entailed)`, i.e. a FOOD token satisfying
`When this creature enters`. The combo is real, but its mechanism is Cauldron
Familiar returning ITSELF, and `detect()` excludes self-edges by design.

Both lock steps bought recall at *literally* zero FP cost — CYCLE FP sat on the
same 29 trials of 3,000 before and after each. LINKED is unchanged by
construction: the FODDER edge only fires in tuples that already had a DIES edge.
Route A bought 1.4 points and route B 2.5, tracking their 652 / 971 estimated
eval reach closely enough to trust that estimator next time.

**Verdict, unchanged: the third pre-registered branch** — recall low, FP low, so
the lattice is *too narrow rather than wrong*. 20.0% on variants that are by
construction infinite loops is **not a pass**, and should not be reported as
one. Every addition so far bought recall without costing discrimination, which
is the signature of a representation that needs more coverage, not rework.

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
python validate_trigger_scope.py         # 23 hand-graded CLAUSES (see below)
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

Three more from the consumer-scope work, and #12 is #10 for the THIRD time:

12. **`copies_permanents` was read off the whole card.** It over-flagged 12
    Populate cards, whose tagged producer is "Create a 3/3 green Centaur
    creature token" while the copy lives in separate reminder text — and
    populate copies a creature TOKEN, which can never be a copy of another
    card in the tuple. Read it off the clause that actually emits the event.
13. **The card's own SHORT name is not masked in practice.** 1,237 trigger
    spans carry it — `When Greta enters`, `When Toluz dies`. `clause_pipeline`
    masks only the FULL name and oracle text uses the short form, so nothing
    is masked at all. Same trap as `interceptor_scope._self_reference`.
14. **That name match must be CASE-SENSITIVE.** Case-insensitively, `Don
    Andres` hit "you don't own", `The Ozolith` hit "leaves the battlefield",
    `Mana Web` hit "tapped for mana", `Artifact Possession` hit "enchanted
    artifact", `Turn Inside Out` hit "this turn". 12 clauses, every one a
    genuine OTHER wrongly called SELF. Card names are capitalised in oracle
    text and these common nouns are not. `interceptor_scope` shares the bug
    and is unaffected in practice (measured: 0 clauses) because its subject is
    the ≤60-char frame of an `if ... would`, not a whole span — so it was left
    alone rather than changed blind.

And one about statistics rather than regex, from Gate 2: **the doc's own
"median pair lift" is degenerate on this data.** Most of the 11.4M card pairs
never share a deck, so the median lift is exactly 0.000 on BOTH sides and the
ratio is 0/0. EDHREC's ~1.58 median is over pairs it already reports, i.e.
co-occurring ones — a different population. Pooled lift (Σ observed / Σ
expected) is what the gate now scores, with mean and conditional-median beside
it as robustness checks.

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

## 7. Known residue, logged not fixed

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

## 8. Where to go next

**Read section 9 first — it changes what "next" means.** Gate 2 measured 1.160
against a bar of 1.5, but the external cross-check shows that is a verdict on
OUR COVERAGE: Spellbook-certified pairs score 4.006 on the identical machinery.
Layer 4 is NOT retired. The highest-value work is now **coverage**, and it has
a concrete target — the 690 certified pairs we miss carry more co-occurrence
signal (3.233) than the ones we find (1.500). The FP-reduction items below are
still right for the *verified explanation* consumer, but they are no longer the
top priority for the recommender question.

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

- **One-shot costs**, per the Durable Handicraft finding in §7. A cost that
  sacrifices or exiles its own source cannot repeat, and the detector currently
  lets such costs carry cycle edges. This is a FALSE-POSITIVE reduction, not a
  recall gain — the first such opportunity the slice has had, and CYCLE FP has
  sat at 1.0% untouched through every step, so it is also the only lever on the
  one number that has never moved.
- **Restriction matching**, per the Ivy Lane residue: check a lock's trigger
  restriction against the actual persist creature in the tuple.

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

## 9. The interaction-signal sub-goal: Gate 1 PASS, Gate 2 FAIL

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

Three honest limits on the positive:

- **Spellbook is a database players read.** Some of that co-occurrence is
  players copying a published list, not mechanics predicting assembly. For a
  recommender predicting what people build that is arguably the target rather
  than a confound, but the mechanism is not purely mechanical and should not be
  described as if it were.
- **Spellbook catalogues CLOSED infinite loops**, a much narrower and more
  deliberately assembled relation than "these two cards interact". It is
  plausibly an UPPER bound on what broader interaction knowledge buys.
- Only **26%** of Spellbook pairs have both cards in ≥20 decks, so the scored
  subset is the popular one — likely the most deliberately assembled.

Co-occurrence also remains a proxy for what a recommender wants (recall of a
held-out card), chosen because it is cheap rather than because it is
equivalent. That caveat survives the reversal unchanged.
