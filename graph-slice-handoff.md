# Producer/Consumer Graph Slice — Handoff

**Written 2026-08-01.** Supersedes `graph-slice-session-brief.md` for current
state; that file is still worth reading for the T1–T6 design rationale, but
several of its numbers are corrected below and in-file.

---

## 0. READ THIS FIRST — where the work actually is

**All of it is on branch `worktree-producer-consumer-slice`, in the worktree at
`.claude/worktrees/producer-consumer-slice`. It is NOT on `master`.**

`master` carries only the first commit (`eb797d3`, the TOKEN_CREATED vocab fix).
The other 16 are worktree-only and unmerged.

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
| **+ counter lock / FODDER** | **67.5%** | **20.6%** | **17.5%** | **1.0%** | **0.06** |

**Cycle recall 3.1% → 17.5% (5.6×) with FP/TP flat at 0.06–0.08 throughout.**

The counter-lock step bought 1.4 points at *literally* zero FP cost — CYCLE FP
stayed on the same 29 trials out of 3,000. LINKED is unchanged by construction:
the FODDER edge only fires in tuples that already had a DIES edge.

**Verdict, unchanged: the third pre-registered branch** — recall low, FP low, so
the lattice is *too narrow rather than wrong*. 16.1% on variants that are by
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
python validate_chain_detector.py        # 20 roster entries + gate tuples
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

## 5. THE recurring bug class — nine occurrences, read this before adding vocabulary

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

A third, smaller trap in the same work: the splitter puts a trigger's EFFECT on
a separate ACTION clause, so a filter requiring effect text *on the TRIGGER
clause* silently matched nothing — it returned 9 cards and none of the four
known-good locks, which looked like a vocabulary miss rather than a bug.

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
- **Route B of the counter lock (+1/+1 annihilation, CR 704.5q) is EXCLUDED on
  measurement**, by the same empirical rule that excluded CAST/ATTACKS/BLOCKS.
  Three tightening rounds: 1,282 cards unusable → 265 at ~8% precision → 10 at
  60%. 40% FP is worse than BLOCKS at 25%. See section 7 — this is the largest
  known deferred item, not a rounding error.
- **CDL baseline restated 36.2% → 35.8%** on Nick's explicit ruling. Those 117
  cards were clean only under a misclassification; `check_confirmed_encodings`
  stayed 42/42. **Do not "fix" this back.**

## 7. Known residue, logged not fixed

- 64 quoted-*continuation* clauses attribute a grantee's event to the outer
  clause (down to ~9 after the colon fix). Undetectable locally.
- CDL has no encoding for ability-granting STATIC lines (`X has "…"`), ~319
  cards. **CDL work, out of slice scope.**
- Passive consumer forms miss: "is sacrificed or destroyed" (Jaws) emits nothing
  for either — occurrence #7 of the §5 bug class, consumer-side.
- `Abandoned Sarcophagus` is a recorded borderline in the interceptor
  classifier (SCOPED by conservative default; arguably GLOBAL).
- **Counter lock route B — the biggest single deferred item.** A +1/+1 counter
  annihilates the persist counter as a state-based action, so Good-Fortune
  Unicorn, Cathars' Crusade, Juniper Order Ranger, Ivy Lane Denizen, Thran
  Vigil, Hardened Academic and Stalwart Successor are all real locks by a
  mechanism route A cannot see. It reaches **971 buildable eval variants against
  route A's 652**, so it is the majority route. It is excluded only because it
  does not yet measure clean. The two failure modes are both specific and both
  fixable with a shape pass: the counter lands on the card ITSELF (Yorvo,
  Gimli, Marvel Boy — needs name-vs-self resolution, which the pipeline already
  does via `_NAME_SENTINEL`), or it sits behind a cost or condition a loop
  cannot pay indefinitely (Durable Handicraft's `pay {1}`, Hulkling's power
  comparison). Excluding hedged effects is what took precision 8% → 60%; going
  further needs the self-reference work, not more regex.

## 8. Where to go next

**That design call has been made (Nick, 2026-08-01): counter-based state locks
are IN scope, trigger-meta effects are OUT.** A lock removes a loop's
terminating condition, which is the same shape as the existing `enable` edge;
trigger-meta (Panharmonicon) rewrites the trigger graph itself, a different
order of object and genuinely outside a producer/consumer model.

Route A of that ruling is built (§2, §6). **The live item is route B** — §7
documents the mechanism, the numbers, and the two specific failure modes. It is
the majority route by eval reach (971 variants vs 652), so it is the highest-
value work left in the slice, and the next step is the self-reference shape pass
rather than another regex round; three have already run.

Trigger-meta stays out per the ruling, alongside the 415 static locks §6
excluded.

Do NOT reach for TAP/UNTAP/MANA_ADDED as "the biggest deferred chunk" — that
ranking is by *corpus event volume*, which is not leverage here. It was
investigated and rejected: only 6.7% of misses have the untap+mana shape, and
mana loops close through cost satisfaction (now built as `resource`/`enable`
edges), not through triggers.

**Do not** aggregate any of this into a deck-level vector and measure strategy
distance. That is the falsified graph probe
(`project_to_use_for_cached_data/MagicSpike/Producer_Consumer_Graph_GoNoGo_v1.md`,
NO-GO 2026-06-06). Flag drift toward it rather than quietly attempting it.
