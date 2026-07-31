# Session Brief — Aristocrats Vertical Slice

**For:** a fresh coding session in `PileOfCardsParser`.
**Read first:** this file, then `spellbook_chains.md` and `spellbook_probe.md` — the two measurement reports, both tracked.

> **Correction, 2026-07-31.** This brief originally pointed at `claude/producer-consumer-graph.md` §1.1a–1.1b. **That file does not exist** in this repo and is not a published artifact; every number attributed to it below has been re-derived from `spellbook_chains.json` / `spellbook_probe.json` instead. Do not go looking for it. The only producer-consumer doc on disk is `project_to_use_for_cached_data/MagicSpike/Producer_Consumer_Graph_GoNoGo_v1.md`, which is the **falsified** probe §8 warns against — not this work.
**Do not read:** the whole spec. You need Section 5 (events) and nothing else.

**Goal of this session:** produce a false-positive rate for chain detection on the sacrifice/aristocrats cluster. Not a general graph. Not a full event vocabulary. One number, on the highest-volume slice, in days.

---

## 0. Before anything: repo state

**Two hazards, both live.**

**(a) 718 MB of untracked, unignored Spellbook data.** `git add -A` would attempt a 581 MB blob; GitHub hard-rejects >100 MB. Add to `.gitignore` first:

```
# Commander Spellbook eval data. variants.json is a one-request re-download
# from json.commanderspellbook.com; the other two regenerate from it in minutes.
/spellbook_variants.json
/spellbook_chains.jsonl
/spellbook_eval_set.json
```

Keep `spellbook_probe.json`, `spellbook_chains.json`, and both `.md` reports tracked — small, and they are the measurements.

**(b) ~~The clause-pipeline initiative has never been committed.~~ RESOLVED — verified stale 2026-07-31.** Every pipeline file is tracked (`clause_splitter.py`, `tag_extractor.py`, `clause_gold_v1.json`, all validators), and `parser.py` is clean — the `strip_reminder_text` fix is committed. The shared-consumer warning still stands *if you touch `parser.py`*: re-verify `analyze_full_pool.py` and `check_confirmed_encodings.py` both. Nothing in this slice should need to.

---

## 1. Ground truth about current state (the project docs were stale)

| | project `Handoff.md` said | actual |
|---|---|---|
| CDL spec version | v0.49 | **v0.69** (file is *named* and *headed* `v0.50`; its version-history table runs to v0.69 — cosmetic drift, content is current) |
| CDL parser quality | "302 SPEC_GAPs across 294 cards" | **36.1% fully clean on 29,911 real cards** (10,807) |
| clause pipeline | not mentioned | **separate initiative**, 5 stages, 29,601 cards → 101,709 clauses, **98.4% RULE / 1.6% UNCLASSIFIED**, 0 crashes |

**The clause pipeline and CDL are different initiatives** — `clause_pipeline_handoff.md` opens by saying so explicitly. Different files, different design, different purpose. Do not conflate them. **This slice belongs to the clause pipeline**, not to CDL: it consumes clause tags, not CDL encodings.

---

## 2. What already exists — do not rebuild any of this

**Clause types** (`clause_vocabulary.py`): `TRIGGER · COST · CONDITION · ACTION · STATIC · REPLACEMENT · CHOICE`. This is already *trigger & cost → output*.

**Consumer-side events.** `tag_extractor.py`'s `_EVENT_MAP` is much larger than the 12 values I first reported — that was a small-sample artifact (61 TRIGGER clauses in a 400-clause audit). The A6 sweep (2026-07-27) already added: `DIES`, `SACRIFICE`, `LIFE_GAINED`/`LIFE_LOST`, `LEAVES_BATTLEFIELD`, `PUT_INTO_GRAVEYARD`/`LEAVES_GRAVEYARD`, `DAMAGE_DEALT`/`DAMAGE_TAKEN`, `TAPPED`/`UNTAPPED`/`TAPPED_FOR_MANA`, `DRAW`, `DISCARD`, `BECOMES_TARGET`, `CYCLE`, `SCRY`, `SURVEIL`, `EXPLOIT`, `ETB`, `ATTACKS`, `BLOCKS`, `BECOMES_BLOCKED`, `COMBAT_DAMAGE_DEALT`.

**Verify this yourself before assuming coverage** — read `_EVENT_MAP` directly. ~~The slice needs `SACRIFICE`, `DIES`, `LEAVES_BATTLEFIELD`, `LIFE_GAINED`, `LIFE_LOST`, and all six are already there.~~

> *Corrected 2026-07-31.* That sentence listed **five** events and called them six, and §6's in-scope list is **eight**. Verified against the file: `SACRIFICE`, `DIES`, `LEAVES_BATTLEFIELD`, `LIFE_GAINED`, `LIFE_LOST`, `ETB` were present; `TOKEN_CREATED` was **absent** and has been added; `ZONE_TO_GRAVEYARD` was never missing — it is Spellbook's name for what this pipeline emits as `PUT_INTO_GRAVEYARD`, and the alias belongs at the graph layer, not in `_EVENT_MAP`. See the 2026-07-31 entry in `clause_pipeline_known_issues.md`.
>
> **The structural gap is the real one, and it is bigger than the vocabulary gap.** `event` is emitted *only* inside `if clause_type == 'TRIGGER'` (`tag_extractor.py`). COST and ACTION clauses emit no event at all — so `TOKEN_CREATED` currently fires on 4 TRIGGER clauses against **3,223** ACTION clauses that say "create … token" and stay silent. Vocabulary was the cheap half.

**Cost-as-producer is already established policy.** This is the most important thing not to re-derive. `clause_gold_v1.json`'s `_decisions.synergy_vs_rules_accuracy_tiebreak`: when a rules-accurate reading and a synergy-relevant reading conflict, **the synergy-relevant one wins**. It is already implemented for Cabal Therapy — its Flashback sacrifice cost carries full effect-shaped tags precisely because "the sacrifice IS the card's synergy, not incidental to it" (known-issue #3b, RESOLVED).

So the cost-side work is **generalising an existing ruling** from keyword-cost lines to ordinary `COST` clauses — not introducing a new concept. Reuse `extract_tags`'s ACTION branch, exactly as #3b did; do not write parallel logic.

**A6 is the completeness check to imitate.** `validate_corpus_invariants.py`'s A6 finds TRIGGER clauses missing an `event` tag. The producer-side equivalent — ACTION/COST clauses that name an event verb but emit no produced-event field — is the check this slice needs. Build it the same way, with the same `--gold` positive control.

---

## 3. The measured facts this slice is built on

From `claude/producer-consumer-graph.md` §1.1b, over 103,536 Spellbook variants:

- **`SACRIFICE` is the #1 event in the corpus** — 76,997 steps. 63,242 of those come from **cost** steps.
- **84% of chains begin with a cost step** (`COST_ACTIVATE` 61,112 + `COST_CAST` 23,752 + `COST_PLAY` 2,546).
- **84.25% of chain steps parse; 46.52% of chains parse fully** (48,160); **92.5% self-mark their cycle with `Repeat.`**
  > *Corrected 2026-07-31.* This line originally read "97.0% of chain steps parse; 86.3% of chains parse fully". Both figures were wrong and both were wrong in the optimistic direction — `spellbook_chains.json` reports `pct_steps_classified: 84.25` and `pct_chains_fully_classified: 46.52`. (`86.3%` is a real number in this repo, but it is `clause_pipeline_known_issues.md:2507`'s unrelated RULE-accuracy figure; `97.0%` appears nowhere.) Every *other* number in this section was re-checked and is exact. **Fewer than half of Spellbook chains parse end to end**, so §7 recall must be reported against the 46.5% fully-parsed subset, with the residue stated — not against all 103,536 variants.
- **The lattice is load-bearing:** 62,434 variants are labeled `Infinite LTB`; the prose says "leaves the battlefield" in **3.2%** of them. It says *sacrifice* 79.8%, *from graveyard* 58.8%, *dies* 47.5%.

That last number is the whole reason for this design. Surface matching loses ~96.8% of LTB-pumping combos.

---

## 4. The lattice — CR-cited, four levels, do not invent

Build as **parameter unification over a tuple**, not a type hierarchy. Both Forge (147 flat trigger types) and XMage (300 flat event types) have *zero* hierarchy constructs; both refine a general event by predicate. Neither has a `Dies` event at all.

```
zone_change(origin, destination, object, cause, agent)

  zone_change(BATTLEFIELD, GRAVEYARD, cause=SACRIFICE, agent=controller)
    ⊑ zone_change(BATTLEFIELD, GRAVEYARD, cause=*)      "dies"        CR 700.4
    ⊑ zone_change(BATTLEFIELD, *,         cause=*)      "leaves bf"   CR 603.6c
    ⊑ zone_change(*,           *,         cause=*)      any           CR 400.7
```

Verbatim CR, for the test docstrings:

- **700.4** — "The term *dies* means 'is put into a graveyard from the battlefield.'"
- **603.6c** — "Leaves-the-battlefield abilities trigger when a permanent moves from the battlefield to another zone, or when a phased-in permanent leaves the game because its owner leaves the game."
- **400.7** — "An object that moves from one zone to another becomes a new object with no memory of, or relation to, its previous existence."
- **701.21a** — "To sacrifice a permanent, its controller moves it from the battlefield directly to its owner's graveyard. […] **Sacrificing a permanent doesn't destroy it**, so regeneration or other effects that replace destruction can't affect this action."
- **701.8a** — "To destroy a permanent, move it from the battlefield to its owner's graveyard."
- **603.10a** — "Some zone-change triggers look back in time. These are leaves-the-battlefield abilities, **abilities that trigger when a player sacrifices a permanent**, abilities that trigger when a card leaves a graveyard […]"
- **120.3a** — "Damage dealt to a player by a source without infect causes that player to lose that much life."

CR 603.10a is WotC classifying sacrifice as a zone-change trigger in their own words. That is the external authority for the lattice.

**Entailment edges** (a *different* relation — production, not matching; one-directional):

```
damage(player, n)        ⇒ life_loss(player, n)        CR 120.3a
token_created            ⇒ zone_change(*, BATTLEFIELD)
sacrifice                ⇒ dies                        CR 701.21a
```

**Do not learn edges from the Spellbook corpus.** Mining `P(label | prose event)` recovers the real edges — `DIES ⇒ LTB` at conf 0.975, `SACRIFICE ⇒ DIES` at 0.820 — but it also produces `DIES ⇒ SACRIFICE` at the *highest lift in the table* (2.02), which is backwards: dying does not entail sacrificing. In an infinite loop everything co-occurs with everything, so co-occurrence is directionless. **Vocabulary from the corpus; edges and direction from the CR.**

---

## 5. Test cases — write these before the matcher

**T1 — subsumption, the acceptance criterion.** A consumer needing `LEAVES_BATTLEFIELD` must match a producer emitting `sacrifice`. Cards: any sac outlet + a LTB payoff. If this fails, §3's 96.8% figure is the cost.

**T2 — sacrifice and destroy are disjoint siblings, not nested.** CR 701.21a: sacrificing doesn't destroy. Any lattice with `sacrifice ⊑ destroy` is wrong. Test that a `destroy`-consuming trigger does **not** fire on a sacrifice.

**T3 — destroy is an *attempt*, dies is an *outcome*.** `destroy ⇒ dies` only when the move lands; indestructible, regeneration, or a replacement to exile all break it. XMage models this correctly (fires `DESTROYED_PERMANENT` only inside `if (moveToZone(GRAVEYARD, …))`); **Forge appears to get it wrong**, firing `Destroyed` before the move. Do not copy Forge here. Test: Rest in Peace in play + destroy → no dies event.

**T4 — single vs. simultaneous-set is a second axis, not a subtype.** Six Shadowborn Apostles sacrificed at once is one batch, not six independents. "Whenever one or more creatures die" ≠ "whenever a creature dies". Both engines needed this independently (Forge `ChangesZoneAll`/`SacrificedOnce`; XMage `BatchEvent<T>` with an explicit non-nesting guard). Test that a per-object consumer fires six times and a batch consumer once.

**T5 — cycle detection terminates and reports.** Exquisite Blood + Sanguine Bond is an unbounded loop on their own. The cycle is the **finding**, not an error: detect, name the pumped event, stop. Spellbook's guardrails are the prior art — `DEFAULT_CARD_LIMIT = 5`, `DEFAULT_VARIANT_LIMIT = 10000`.

**T6 — the worked chain, end to end.** Oracle text verified against `scryfall_corpus_full.json`:

| Card | Oracle text |
|---|---|
| Shadowborn Apostle | `{B}, Sacrifice six creatures named Shadowborn Apostle: Search your library for a Demon creature card, put it onto the battlefield, then shuffle.` |
| Zulaport Cutthroat | `Whenever this creature or another creature you control dies, each opponent loses 1 life and you gain 1 life.` |
| Exquisite Blood | `Whenever an opponent loses life, you gain that much life.` |
| Sanguine Bond | `Whenever you gain life, target opponent loses that much life.` |

Two traps in this example specifically:

1. **Zulaport causes life *loss*, not damage.** No damage event exists. If your emitter produces `DAMAGE` here, the Exquisite Blood edge will only connect via the `120.3a` entailment and you'll have masked a bug.
2. **The producer is the *cost*.** Apostle's *effect* is a Demon tutor, irrelevant to the chain. The six deaths come from `Sacrifice six creatures named Shadowborn Apostle` — a `COST` clause. If `COST` clauses don't emit, this chain has no first edge.

---

## 6. Scope — what this slice does and does not touch

**In scope:** `SACRIFICE`, `DIES`, `LEAVES_BATTLEFIELD`, `ZONE_TO_GRAVEYARD`, `LIFE_GAINED`, `LIFE_LOST`, `TOKEN_CREATED`, `ETB`. Producer-side emission on `COST` first, then `ACTION`. The four-level zone lattice plus the three entailment edges in §4.

**Out of scope this session** — real gaps, deliberately deferred: `TAP`/`UNTAP`/`MANA_ADDED` (ranked #2/#9/#4 by corpus volume — the single biggest deferred chunk), `EXILE`, `RETURN_TO_HAND`, `DRAW`, `MILL`, `COUNTER_ADDED`, `SEARCH_LIBRARY`. Also out: the 415 *static lock* features (`Creatures can't block`, `Destroy all creatures during each turn`) — continuous effects, not events, and not expressible in a producer/consumer representation at all.

**Log what you dropped.** A silent cap reads as full coverage later.

---

## 7. Eval

`spellbook_eval_set.json` — 44,135 variants of ≤3 cards, every card present in the local corpus. Filter to the slice: variants whose `produces` mentions only sacrifice/death/LTB/lifegain/lifeloss/token/ETB nouns.

**Two numbers. Report both.**

1. **Recall** — what fraction of slice-eligible variants does the graph recover? Easy half.
2. **False-positive rate on random same-size card tuples** — draw random 2- and 3-card tuples from the corpus, run the same detector, count claimed chains. **This is the go/no-go.** A detector that finds every real chain plus a thousand spurious ones is not an explanation engine. Nothing measured so far bears on this number; it is the entire point of the session.

**Known eval defect to fix or exclude:** the 84% addressability figure is depressed by double-faced cards — `Eirdu, Carrier of Dawn // Isilu, Carrier of Twilight` alone is 1,796 variants, plus `Mirror Room // Fractured Realm` (531), `Birgi // Harnfel` (444), `Ojer Taq // Temple of Civilization` (393). `spellbook_probe.py`'s `norm()` splits on `//` and keeps the front face on both sides, so these are either genuinely absent from `corpus_snapshot.json` or stored differently. ~3k variants of recoverable eval data. Either repair it or exclude DFCs explicitly and say so.

---

## 8. Kill criteria — decide these before running, not after

State the threshold first, then measure. This project's documented failure mode is that "every round produced an over-optimistic verdict that the next round corrected," and it recurred once already during the research for this brief.

- If the FP rate on random tuples is **within a small factor of** the true-positive rate on eval variants, the detector is not discriminating and the representation needs rework before any further vocabulary investment.
- If recall on slice-eligible variants is high **and** FP is low, extend the vocabulary to the §6 deferred set and re-measure.
- If recall is low but FP is *also* low, the lattice is too narrow rather than wrong — check T1 first, then coverage of the deferred events.

**Do not** aggregate anything produced here into a deck-level vector and measure strategy distance. That is the falsified graph probe. Per Nick's 2026-07-31 ruling the question may stay open, but it is explicitly not this line of work's goal, and drift toward it should be flagged rather than quietly attempted.

---

## 9. Verification block — run before and after

From `clause_pipeline_handoff.md`. Expected values as of 2026-07-27; **re-run rather than trusting them**.

```bash
# gold, fast
python validate_clause_splitter.py     # macro F1 1.000, 31/31
python validate_numeral_extractor.py   # 52/52
python validate_type_classifier.py     # 147/148  (miss = VOTE_OPTIONS, out of scope)
python validate_tag_extractor.py       # 135/148
python validate_structural_linker.py   # 28/29
python validate_gold_schema.py         # TOTAL PROBLEMS: 0

# corpus
python crash_sweep_structural_linker.py       # 0 crashes / 101,709 clauses / 29,601 cards
python validate_corpus_invariants.py --gold   # 6x PASS  <- POSITIVE CONTROL, must be clean
python validate_corpus_metamorphic.py --gold  # 3x PASS  <- POSITIVE CONTROL, must be clean
python validate_corpus_invariants.py          # A1 PASS, A2 PASS, A3 28, A4 24, A5 44, A6 371 sigs/731 clauses
python check_corpus_snapshot.py               # PASS: identical to snapshot

# CDL side — parser.py is shared
python analyze_full_pool.py            # Fully clean: 10807 (36.1%)
python check_confirmed_encodings.py    # All match. (41/41)
```

Interpretation rules that have already caught real errors: **lower than expected** without touching that module is a regression. **Higher than expected** without a corresponding fix is also wrong — it usually means a validator is silently skipping cards. The two `--gold` positive controls must always be clean; if one fires, the *check* is wrong, not the pipeline.

Run `check_corpus_snapshot.py` before committing. A red result is not a reason to regenerate the baseline — it is a reason to explain the diff.
