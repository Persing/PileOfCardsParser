# Clause-splitting pipeline — known issues

Running list of everything found and deliberately left open across
`clause_splitter.py`, `numeral_extractor.py`, `type_classifier.py`, and
`tag_extractor.py`. Each entry traces to a
specific finding, not a speculative worry — see the linked note for the
worked example. Update this file, don't let gaps re-scatter into code
comments only, whenever a new stage is built or a new corpus card surfaces
something.

Status legend: **OPEN** (not fixed, no plan) · **SCOPE** (deliberately out
of bounds for this stage, belongs to a later one) · **WATCH** (fixed once,
only one worked example, revisit if a second case disagrees).

## Corpus validation harness — built, and what it found

The gap this closes: the pipeline emits ~101,700 clauses; gold covers 148
(0.15%); the crash sweep proves only that nothing throws. Everything in
between was unmeasured. See `.claude/plans/` for the full design rationale,
including the techniques that were measured and REJECTED (notably the
outline's own "divergence"/near-duplicate check, which finds literally zero
divergences on this corpus and is structurally blind to modal spells,
Sagas and legendaries — every one is group-size-1).

**New files.** `corpus_harness.py` (shared corpus loading, `is_spell`
de-triplicated, signature computation, report+exit-code convention),
`clause_vocabulary.py` (the 12 schema enums, extracted from
`validate_gold_schema.py` so the gold checker and the corpus checker share
one definition of "declared"), `validate_corpus_invariants.py` (A1–A5),
`validate_corpus_metamorphic.py` (B1–B3), `corpus_snapshot.py` +
`check_corpus_snapshot.py`.

**Both controls are wired, and both earned their keep:**
- *Positive control* (`--gold`): all 31 gold cards must pass every
  invariant. It immediately caught TWO of my own checks being wrong — A3
  and A4 were flagging Wild Shape and Genku, whose empty PARAMETER_VALUES
  modes are deliberate and gold-endorsed. A harness that can't pass its own
  known-good input has no business reporting on 29,601 cards it can't
  verify.
- *Negative control*: each check was confirmed to fire at the exact
  predicted count BEFORE any fix (A2=8, A4=62 cards, A1=the `duration`
  drift), so a green result means the bug is gone rather than the check
  being miswired.

### Bugs found and fixed

| Bug | Exposure | Status |
|---|---|---|
| Card name split mid-name by its own comma / " and " — trigger loses `event` + `target_scope`, name fragment becomes a bogus ACTION | ~100 cards | **FIXED** |
| Digits/number-words *inside a card's name* extracted as game values — `Wrenn and Six` reported `damage: 6`; `Pyromancy 101` reported `damage: 101` | 24 cards | **FIXED** |
| Generic mana cost yields a spurious `count` LITERAL (`{2}` → `count:2`) | 4,708 → 458 COST clauses | **FIXED (90%)** |
| `', '.join` injects a space into numbers and quoted text (`1,000` → `1, 000`), producing spans that aren't substrings of the source | 8 cards | **FIXED** |
| `_looks_like_parameter_value` silently deletes verb-less real modes | 62 → 24 cards | **PARTIAL** |
| `_EVENT_MAP` had no CAST event | ~898 eventless TRIGGERs | **FIXED** |

The name-related bugs shared one root cause — *the card's own name was
being parsed as game content* — and one fix: mask the name to an inert
alphabetic sentinel in `clause_pipeline.process_card` before any stage sees
it, unmask on the way out. All five stages are untouched. The sentinel is
deliberately alphabetic and comma/digit/space-free so every existing
word-boundary regex keeps working, and it is threaded through as
`card_name` so `tag_extractor`'s self-reference detection still matches.

**B1 (card-name substitution) is the check that found the numeral bug, and
nothing else would have.** It manufactures a minimal pair for every card
rather than hoping the corpus contains one: substitute the name, re-run,
require the output shape to be unchanged. The un-substitution step is not
optional — without it the check is ~84% noise.

### Second pass — confidence, review queue, cross-oracle

**`confidence` now emitted** (`clause_pipeline.process_card`), so the
outline's headline coverage metric finally exists: **95.1% RULE / 4.9%
UNCLASSIFIED**. `UNCLASSIFIED` means *nothing was learned* — no tag and no
value — deliberately NOT keyed on the type alone, because "Draw a card"
reaches the ACTION fall-through yet carries a real value and is perfectly
good output, while a TRIGGER whose cue matched but produced no `event`
learned nothing despite a positive type rule. `type_classifier.classify`
gained `return_matched=True` (default off, all existing callers unchanged)
so the fall-through is distinguishable from a decision.

**`corpus_review_queue.py`** — the stratified queue. Strata in priority
order: UNCLASSIFIED (1,354 units), low-diversity signatures (≤3 distinct
texts, one exemplar validates the cell), high-diversity (sample by distinct
text). Emits JSONL with a *targeted* question per unit, so the judgment
layer is pluggable — read it, feed a cheap model, or hand a slice to a
stronger one. Nothing in it calls an LLM.

> **Budget in review units, never clause instances.** The queue prints both.
> Top 50 units covers 29.5% of clauses — not the ~68% a naive
> instances-based reading suggests. That gap is why a reviewer could
> "validate 68%" and still ship a bug that deletes whole modes.

The queue paid for itself on its first run: the top UNCLASSIFIED units were
`Equip {3}` (510 cards), `First strike` (223), `Cycling {3}` (127) — all
typed STATIC and emitting **no tags at all**, because the bare-keyword rule
was a single-word `fullmatch`. Every multi-word and every parameterized
keyword was silently dropped. Fixed via `_bare_keyword`, which checks
multi-word names against `keyword_store.json` (the repo's existing keyword
authority) rather than accepting on shape — "Target creature" is also two
alphabetic words and must not become a keyword. Coverage 93.1% → 95.1%.

**`validate_corpus_crossoracle.py`** — line-level agreement against
parser.py. Full clause↔CDL-block alignment isn't tractable, but both
systems consume the same `tokenize_oracle` line list, so alignment is free
by index. A ~20-entry equivalence table absorbs the taxonomy noise; what
survives is ~0.2% of lines in a handful of cells. **Every finding is framed
"one of these two is wrong", never "the splitter is wrong"** — parser.py
has its own defects and roughly half the off-diagonal is its fault.

It independently confirmed two logged bugs and one was fixed as a result:
`N |` / `N+ |` / `2—9 |` chapter-tier lines (Level Up, Class, dice tables)
had no handler at all — 73 lines fell through to generic splitting and
produced junk like `keyword: 'otherwise'` on Treasure Chest. `_SAGA_CHAPTER`
now covers both surface forms of the same structure.

### A5 investigated: it was three bugs, not one

The 69 clauses carrying both `target_scope: SELF` and `target_type` split
into distinct causes, so a single blanket ruling would have been wrong:

- **40 cards — duration idiom (FIXED).** `_target_scope`'s existing
  exclusion covered exactly one phrase, `"this X remains on the
  battlefield"`. Turncoat Kunoichi's *"Exile **that creature** until **this
  creature** leaves the battlefield"* has the identical shape with a
  different verb: "this X" is the duration's reference point, not the
  affected object. Generalized the exclusion to the temporal connective
  itself (`until` / `for as long as` / `as long as`), allowing intervening
  words — Icefall Regent says "for as long as **you control** this
  creature".
- **~6 cards — AND-split inheritance (FIXED).** `_apply_and_split_merge`
  copied `target_type` onto a clause whose own scope is SELF. Construct a
  Cosmic Cube's *"and put a plan counter on **this enchantment**"* inherited
  `['CREATURE','TOKEN']` from a sibling about creating tokens — a different
  object entirely. The merge now honors the same SELF gate tag_extractor
  enforces.
- **22 cards — attachment, GENUINELY TWO OBJECTS, still open.** Dragon
  Fangs: *"you may return **this card** from your graveyard to the
  battlefield attached to **that creature**"*. SELF (the aura returns
  itself) and CREATURE (what it attaches to) are both correct and describe
  different objects. This is the same one-target-pair-per-clause limitation
  already logged for Combo Attack, not a new bug — needs the same ruling.

A5 now reports 44 (from 69).

### Still open

- **A5 (69 cards):** `structural_linker`'s `_apply_bare_that_creature_type`
  / `_apply_battlefield_land_type` set `target_type` without honoring the
  `target_scope == 'SELF'` gate that `tag_extractor` carefully enforces
  (Dragon Fangs, Deathrender). Two stages disagree about a documented rule.
  Needs a ruling: suppress, or accept that these two-object clauses are the
  same limitation already logged for Combo Attack.
- **A3/A4 (24–27 cards):** the verb-lexicon tail. Extending
  `_IMPERATIVE_VERBS` fixed most; the rest need individual examination.
- **`duration` vocabulary drift**, now formally recorded in
  `clause_vocabulary.OBSERVED_UNDECLARED`: the pipeline emits `THIS_TURN`
  (1,518) and `WHILE_SOURCE_ON_BATTLEFIELD` (22), neither declared in gold;
  gold declares `PERMANENT`, never emitted. A1 reports it as a histogram
  rather than 1,540 identical per-card findings.
- **Dead enum inventory** (A1 reports both directions): `zone: EXILE`,
  `restriction: OPPONENTS/ALL_PLAYERS/TARGET_OPPONENT`, `modality: MUST`,
  `whose_turn: ANY`, and 6 of 9 `chooser` values are declared but never
  emitted — either dead code or a real coverage gap, and only a human can
  say which.
- Bugs #5 (Spree mode cost needs a `Mode.cost` field — data-model change,
  wants sign-off), #6 (`N |` dice-table line handler), #7 (false cost-colon
  in shared `parser.py`).

## Fixed via a random 10-card corpus sample (not popularity-ranked)

- **tag_extractor.py**: `_target_type`'s compound-collection scan didn't
  exclude a clause's own "this X" self-reference (the AGENT), so it could
  outrank the actual affected object when both words appeared in the same
  text. Spawnwrithe: "Whenever THIS CREATURE deals combat damage to a
  PLAYER" resolved to `target_type: CREATURE` (the source) instead of
  `PLAYER` (the actual recipient) -- PLAYER lost the compound tie-break
  meant for a *different* false-positive shape (Ruinous Wrecking Crew's
  "each player sacrifices..."). By the time `_target_type` runs, the
  caller has already confirmed `target_scope != 'SELF'` (both call sites
  gate on it), so any remaining "this X" in the text is, by construction,
  the agent causing an effect on something else, never the affected
  object -- same distinction `_target_scope`'s own "this X deals ... to Y"
  exclusion already encodes, just not previously applied to type
  extraction too. Fixed by stripping "this \\w+" before the compound scan.
- **tag_extractor.py**: the `is_mana_ability` regex (`^Add \{`) was
  case-sensitive, so a mana-adding effect that isn't sentence-initial
  (Mardu Warshrieker's Raid trigger: "if you attacked this turn, add
  {R}{W}{B}" arrives lowercase after the comma-split from its CONDITION)
  never got the tag at all -- not wrong, just silently missing. Made
  case-insensitive; the boolean logic itself (True only for
  `segment_kind == 'ACTIVATED'`) was already correct and unchanged.
- **tag_extractor.py**: extended the "it"/"it's" same-clause self-reference
  exclusion (card name -> "target X", added last session for Chaos Warp)
  to also cover "this X" as the established antecedent. Obstinate
  Gargoyle: "This creature has flying as long as IT's modified" was
  getting a spurious `refers_to_prior: True` for the same reason Chaos
  Warp did.
- **structural_linker.py**: a clause could resolve to ITSELF as its own
  antecedent. The `registry['SELF']`/`TRIGGER`/`CHOICE`/`PROCEDURAL`
  entries are set for the CURRENT clause before its own cues are
  resolved, so a clause whose own `target_scope` is SELF and which ALSO
  has a bare "it" cue with nothing else to fall back to would resolve to
  itself. Obstinate Gargoyle's first clause (no prior clause exists at
  all) hit this exactly. Fixed with a blanket `hits = [h for h in hits if
  h != i]` guard in the driver -- cheaper and safer than auditing every
  registry category individually for the same risk.

All four re-verified: no regressions across all 5 validators + gold
schema + full-corpus crash sweep.

Two smaller things NOT fixed, logged only (neither has a forcing second
example):
- Savior of the Sleeping: "an enchantment you control IS PUT INTO A
  GRAVEYARD FROM THE BATTLEFIELD" gets no `event` tag at all --
  `_EVENT_MAP` has `LEAVES_BATTLEFIELD` for the more general "leaves the
  battlefield" phrasing, but this is a different, DIES-shaped wording with
  no established gold precedent either way (map it to `LEAVES_BATTLEFIELD`
  too, or add a new `DIES` event value?). Ambiguous without a forcing
  example.
- Galadhrim Brigade: `Squad {1}{G}` (an additional-cost keyword, same
  shape as Crew/Kicker/Flashback/etc.) isn't in `_KEYWORD_COST_LINE` --
  falls through to default STATIC classification, fail-soft, not wrong.
  Much less common than the four keywords already added; not extended
  speculatively.

## Fixed via testing ranks 11-20 of top Commander cards (EDHREC)

- **tag_extractor.py**: bare "it"/"it's" self-reference exclusion only
  checked the card's own NAME appearing earlier in the same clause
  (Ruinous Wrecking Crew's shape). Chaos Warp: "The owner of TARGET
  PERMANENT shuffles IT into their library" got a spurious
  `refers_to_prior: True` on its FIRST clause (no possible antecedent at
  all) because "it" refers to "target permanent" named a few words
  earlier in the SAME clause, not the card's own name. Extended the
  exclusion: bare "it"/"it's" is also self-contained when a "target X"
  phrase appears anywhere earlier in the same text. Re-verified: no
  regressions across all 5 validators.
- **parser.py** (SHARED with CDL -- fixed and verified on both sides):
  `strip_reminder_text`'s trailing-paren regex required the parenthetical
  to start with a capital letter, specifically to avoid stripping
  "cost-modifier parens." But a trailing paren in real oracle text is
  ALWAYS reminder text by MTG's own rules (207.2/708.5), never
  functionally load-bearing, regardless of what character starts it --
  the capital-letter gate was blocking exactly the common shape it wasn't
  meant to touch: Swiftfoot Boots' "Equip {1} `({1}: Attach to target
  creature you control. Equip only as a sorcery.)`" never got its
  reminder stripped at all (starts with `{`, not a capital letter),
  leaking duplicate/wrong tags into the clause. Checked corpus-wide before
  touching a shared file: 1,120 cards have this shape. Fixed by dropping
  the capital-letter requirement (kept the 10+-character length gate).
  Verified on BOTH consumers before considering this done: CDL's
  `analyze_full_pool.py` (36.1% -> 36.2% clean, 0 crashes, net
  improvement not a regression) and `check_confirmed_encodings.py` (all
  41 still match, no silent-wrong-output regression), plus this
  pipeline's full validator suite and crash sweep (all unchanged/clean).

## 13. `structural_linker`'s cue list doesn't cover "that <chosen value>" — OPEN

Found finalizing Cabal Therapy's gold entry: "Target player reveals their
hand and discards all cards with THAT NAME" refers back to "Choose a
nonland card name," but `structural_linker.py`'s cue list only has
categories for entities (PLAYER/CREATURE/CARD/TOKEN/COMBAT_PHASE/CHOICE),
not for a chosen NON-OBJECT VALUE like a name. Fails soft -- no crash,
`refers_to_prior: True` with no `resolved_reference`. `validate_structural_linker.py`
fails exactly this one case (28/29) as the signal. Not fixed -- one
example only, and the right generalization (a VALUE category resolving to
the nearest preceding "Choose a ..." clause with no object noun at all)
isn't obvious from a single card; extend when a second one forces it.

## 14. `tag_extractor`'s `distributive` cue misses subject-position "each" — OPEN

Found finalizing Combo Attack's gold entry: "Two target creatureS ... EACH
deal damage..." should set `distributive: True` locally (two objects,
each independently dealing its own damage), but the existing cue
(`^for each\b|,\s*for each\b`) only catches the "for each X" quantifier
shape, not "each" appearing as a bare adverb after a plural subject.
`validate_tag_extractor.py` fails exactly this one case as the signal
(target_scope/type/restriction all otherwise correct). Not fixed -- one
example only; a bare "each" cue risks false-firing on unrelated "each
opponent"/"each player" restriction phrasing the same way the compound-
target_type work just had to guard against (see PLAYER exclusion in
`_collect_types`), so this needs the same care, not a quick regex add.

## `target_type` is now compound — RESOLVED, cross-cutting

`target_type` always picked ONE bucket per clause, even on objects with
several simultaneous real-world types each carrying independent synergy
signal (a created "artifact creature token" is artifact-matters,
creature-count, AND go-wide/sac-fodder relevant at once, not one of the
three). Fixed in `tag_extractor.py` (`_target_type`'s two match sites now
collect ALL `_TARGET_TYPE_MAP` hits via `_collect_types`, returning a list
when more than one applies) plus a new cross-clause rule in
`structural_linker.py` for land-fetch effects ("put it onto the
battlefield" after a land search gets `target_type: LAND`, not inherited
CARD). `PLAYER` is deliberately excluded from compounding -- it's always
a separate entity (the actor of "each player...", the controller in
"target player controls...") when it co-occurs with another type-noun,
never a second type of the SAME object; still used alone when it's the
only match (Season of Loss). Full decision record, including the OR-vs-AND
disambiguation rule (literal "or" between type-nouns = disjunctive list,
already existed for Unleash Shell; adjacent type-nouns on one object, no
"or" = compound list, new) is `_decisions.compound_target_type` in
`clause_gold_v1.json`. Retroactively applied to four existing gold clauses
(Lorehold Command, Genku, Elspeth, Discerning Financier) plus the new
Unfortunate Accident card. `LAND` was also simply missing from
`_TARGET_TYPE_MAP` entirely (not collapsed, just absent) -- added.
Confirmed against real corpus cards, not just gold: Nimble Thopterist's
"Thopter artifact creature token" now correctly returns
`['ARTIFACT','CREATURE','TOKEN']`; Farseek and Rampant Growth's land-fetch
battlefield clauses now get `LAND`. Cultivate's matching clause doesn't
("put one...and the other...") -- a different anaphor shape the cue list
doesn't cover yet, left as a small separate open gap rather than chased
down in the same pass.

---

## 11. `_infer_role`'s whole-clause scope misattributes unrelated numbers — RESOLVED

`_infer_role(text)` was called with the WHOLE clause text at the
bare-number fallback site (`numeral_extractor.py`, the final generic
LITERAL loop), so ANY number elsewhere in the clause could pick up a role
keyword that had nothing to do with it. Combo Attack: "**Two** target
creatures your team controls each deal damage equal to their power to
target creature" -- the leading "Two" (a creature COUNT) was getting
tagged `role: damage` purely because the word "damage" appeared later in
the same clause. Same class of bug already fixed once for `token_count`
specifically, never generalized to this fallback path.

**Fixed**: that one call site now scopes `_infer_role` to a ±40-character
window around each specific number's own match position, not the whole
clause. The OTHER `_infer_role` call sites (CHARACTERISTIC, COUNT, VAR,
SCALED) were deliberately left on whole-clause scope -- each has at least
one gold case that legitimately relies on it (e.g. CHARACTERISTIC needs
to see a governing verb like "deals DAMAGE equal to its power" that sits
*before* the matched "equal to..." span, outside any small window
centered on the match), and none has a forcing counter-example yet.
`validate_numeral_extractor.py`: 52/52 (100%), Combo Attack included.

## 12. Spree PLUS_COST regex + nested-quoted-ability splitting — RESOLVED, two bugs

Unfortunate Accident exposed two independent bugs, not the one originally
written up here (that note was corrected once encoding the gold card
proved it wrong -- kept below for the record of how the finding evolved):

1. **Root cause, broke Spree detection entirely**: `clause_splitter.py`'s
   `_PLUS_MODE` regex (`^\+\s*(\{[^}]+\})\s*—\s*(.*)$`) only captured ONE
   `{..}` mana-symbol group before the em dash, so a two-symbol Spree cost
   like `{2}{B}` never matched at all. **Fixed**: capture group changed to
   `(?:\{[^}]+\})+` (one or more groups). Confirmed both the two-symbol
   and single-symbol lines now match.
2. **Was only reachable once (1) was fixed**: a mode's embedded quoted
   activated ability ("Create a ... token with "{T}: ... Activate only as
   a sorcery."") had its internal punctuation treated as real sentence
   boundaries by `split_effect_text`, producing three malformed clauses
   instead of staying one. **Fixed**: `split_effect_text` now masks
   `.`/`,`/`;` inside double-quoted substrings with sentinel placeholders
   before any splitting runs (`_mask_quoted_punctuation`), and restores
   them on each final split-off piece (`_unmask_quoted_punctuation`) --
   same shape of fix already applied to `numeral_extractor`/`tag_extractor`
   under issue #5, now extended to `clause_splitter` itself. (First
   attempt at the unmask had the replace direction backwards --
   `text.replace(v, k)` instead of `text.replace(k, v)` -- caught
   immediately by the placeholder bytes showing up literally in the
   output; worth remembering as the failure mode to watch for with any
   mask/unmask pair.)

`validate_clause_splitter.py`: 31/31 perfect, macro F1 1.000.

## 1. `zone` has no owner sub-field — OPEN

`restriction` carries ownership for the clause's primary subject, but a
clause referencing two zones with *different* owners in the same span (e.g.
something hypothetical like "search your library and target opponent's
graveyard") would have nowhere to put the second owner. No observed gold or
corpus card forces this yet. Source: gold set
`_decisions.target_scope_vs_restriction.known_remaining_gaps_not_fixed_this_pass`.

## 2. VOTE_OPTIONS has zero splitter support — SCOPE

Will-of-the-council / council's-dilemma cards (~35 in the full corpus,
Orchard Elemental in gold) never say "choose" and need their own header
grammar (`_vote_census` in the gold set: `VOTE { OPTION { NAME, WIN_EFFECT }
CUMULATIVE }`, plus the WINNER_TAKE_ALL vs PER_OPTION_SCALED resolution-mode
gap already flagged against `cdl_spec.md`). `clause_splitter.py`'s module
docstring documents this explicitly. Orchard Elemental only passes the
splitter's gold check by incidental overlap with generic trigger-splitting,
not real VOTE detection.

## 3. `segment.kind` can't distinguish STATIC vs SPELL/KEYWORD — RESOLVED

Was flagged as cosmetic ("doesn't affect boundaries") but turned out to
actively break type classification: 11 of the classifier's first 23
failures were spell-body clauses (Cerebral Vortex, Victimize, Wild Shape,
Hate Mirage, Last Night Together) mistyped STATIC instead of ACTION,
because `_infer_ability_kind`'s STATIC-by-default fallback fires identically
for a permanent's static ability and an instant/sorcery's one-shot effect.
Fixed: `split_card()` now takes an `is_spell: bool` parameter (default
False), threaded to `_infer_ability_kind`, defaulting the fallback to
`SPELL` instead of `STATIC` when the caller says so. This is real card-type
context oracle text alone cannot supply — a real pipeline has it from the
card record; `validate_type_classifier.py` and the crash-sweep script both
pull it from the corpus by name. Callers that don't pass `is_spell` keep
the old permanent-biased default, so this is backward compatible.

## 3b. Keyword-cost line detection (Kicker, Crew) — RESOLVED

`_KEYWORD_COST_LINE` recognized exactly two keyword names (`Crew`,
`Kicker`). Checked corpus frequency for the obvious candidates: Flashback
228, Bestow 43, Buyback 29, Awaken 16 -- all common, not rare.

**Fixed, gold-backed**: `_KEYWORD_COST_LINE` (clause_splitter.py) now also
matches Flashback/Buyback/Awaken/Bestow, extended together since Cabal
Therapy's forcing example validates the shared mechanism (a keyword line
naming its own cost, which may be non-mana), not just Flashback. The
KEYWORD-COST-LINE branch also now strips a trailing period -- Crew/Kicker
lines never carry one, but Flashback/Buyback/etc. lines are full
sentences and do ("Flashback—Sacrifice a creature."). Separately, in
`tag_extractor.py`: per `_decisions.synergy_vs_rules_accuracy_tiebreak`,
when the text after the keyword starts with a synergy-trigger verb
(sacrifice/discard/pay), the COST clause now gets `keyword` +
`cost_components` (the Crew/Kicker shape) **plus** full effect-shaped
tags (`target_scope`/`target_type`/`restriction`), reusing `extract_tags`'
own ACTION branch on that cost text rather than duplicating logic --
confirmed to match Victimize's standalone "Sacrifice a creature" clause
exactly. A plain mana cost (Kicker `{2}{U}{U}`) has no such verb and stays
keyword-only, unaffected -- confirmed no regression on either existing
gold Crew/Kicker card. `validate_tag_extractor.py`/`validate_clause_splitter.py`
both now pass Cabal Therapy's COST clause cleanly.

Two residual, narrower gaps NOT fixed (real cards found via corpus
re-check, not gold-forced, left open per the "don't chase what nothing
forces yet" discipline):
- A cost with BOTH a mana component and a synergy-verb component on the
  same line (Conflagrate: `Flashback—{R}{R}, Discard X cards.`) doesn't
  get the effect-tag treatment, since the verb doesn't start immediately
  after the keyword -- falls back to keyword-only, not wrong, just
  incomplete.
- A synergy-verb cost naming specific basic land types rather than the
  word "land" (Walk the Aeons: `Buyback—Sacrifice three Islands.`) gets
  effect tags but no `target_type` (`LAND`/basic-name detection wasn't
  threaded through this path) -- same class of gap as `_TARGET_TYPE_MAP`
  not recognizing bare basic-land names, not a new one.

## 4. Cross-clause `binding` resolution — SCOPE

`numeral_extractor.py` always emits `binding: None` for COUNT/VAR/
CHARACTERISTIC values that reference another clause (Questing Beast's "that
much damage" → its own TRIGGER; Engulfing Slagwurm's CHARACTERISTIC →
the clause that introduces "that creature"; Orchard Elemental's → a
mode-relative option index). A per-clause extractor cannot resolve these —
it requires seeing sibling/prior clauses. Deferred to a later structural-
linking pass, the same way `refers_to` resolution is a separate concern
from clause typing. The one exception is `binding: 'COST'` (the CDL
auto-bind-from-mana-cost sentinel), which IS locally decidable from a fixed
template ("enters with X ...", no where-clause) — see `numeral_extractor.py`
module docstring for why that one case isn't cross-clause.

## 5. Numerals/tags inside quoted nested-ability substrings — RESOLVED

Found via the unseen-corpus spot check (U.S.Agent, John Walker: the "{2}"
equip cost nested inside a quoted granted-ability string got extracted as a
generic `count` value; the same quoted text's "creature" also leaked
`target_type: CREATURE` onto the outer token-creation clause). No gold
clause contains a literal quote character at all (confirmed by checking),
so a double-quoted substring is always a NESTED granted/printed ability's
own text -- never part of the outer clause's own effect. **Fixed**: both
`numeral_extractor.extract_values` and `tag_extractor.extract_tags` now
blank (not delete, to keep any position-based logic aligned) double-quoted
substrings before any extraction runs. Re-verified against gold (0
regressions, still 50/50 and same 12 tag_extractor fails) and the full
corpus crash-sweep. One residual nuance NOT covered: U.S.Agent's "equip
{2}" is actually OUTSIDE the closing quote in this card's specific oracle
rendering (only the granted ability's first line is quoted), so it still
gets extracted as a bare `count` -- a narrower, different problem than the
one this fix targets; left as a minor residual gap, not reopened as #5.

## 6. Number-word lexicon stops at ten — RESOLVED

`_NUMBER_WORDS` covered one-ten. Checked against the full corpus: eleven
through twenty (in words, not digits) all appear in real, non-reminder
game text -- Persistent Petitioners ("mills TWELVE cards"), Polukranos,
Unchained ("escapes with TWELVE +1/+1 counters"), Conqueror's Pledge
("create TWELVE of those tokens instead"). Extended the lexicon through
twenty (eleven/twelve/thirteen/fourteen/fifteen/twenty -- the words
actually observed, not a speculative full spellout to ninety-nine).
Re-verified: still 50/50 on gold, 0 corpus crashes.

## 7a. Bare keyword lines on SPELL-kind segments — WATCH

"Cipher" (Undercity Plague, a Sorcery) classifies ACTION by default (no
would/instead, no can't/only, no leading condition-cue, segment_kind=SPELL
so the STATIC structural rule doesn't fire). Defensible but untested at
scale — a bare keyword on a spell body is a genuinely fuzzy category
(it's a keyword grant, not really a discrete "do something" action either).
Not changing without a second example to triangulate against.

## 8. Cross-clause TAG inheritance — RESOLVED (structural_linker.py)

`tag_extractor.py` landed at 128/140 (91.4%) on gold; the remaining 12
failures are not scattered bugs -- they're all one architectural boundary,
now confirmed across *multiple* tag types rather than just `refers_to`/
`binding`:

- **Anaphoric target inheritance.** Cerebral Vortex's "then Cerebral Vortex
  deals damage to **that player**..." should carry `target_scope: TARGET`
  because "that player" was TARGETed by an earlier sibling clause -- but
  a per-clause extractor has no visibility into that sibling.
- **AND-split tag sharing.** Lorehold Command's "Creatures you control get
  +1/+0" and its AND-split sibling "and gain indestructible and haste
  until end of turn" should BOTH carry the same `target_scope`/
  `target_type`/`restriction`/`duration` -- the splitter produces two
  clauses from one sentence, but only one of them contains the literal
  words each tag is grounded in.
- **Distributive-chain inheritance.** Hate Mirage's "Those tokens gain
  haste" and "Exile them" should both carry `distributive: True`,
  inherited from the chain's opening "For each of those creatures, create
  a token..." -- same shape as Last Night Together's "Untap them"/"Put two
  +1/+1 counters on each of them"/"They gain vigilance...".

A "last resort" attempt at handling one shape of this locally (re-deriving
`target_type` from a bare anaphoric "that X" when nothing else matched)
was tried and reverted: it fixed Engulfing Slagwurm's "destroy that
creature" but broke three other clauses with the identical surface shape
that want no type at all (Wild Shape's "becomes that creature type" --
"creature type" is a compound noun, not "a creature"). That result is
itself evidence this needs real sibling-clause context, not a sharper
regex -- consistent with numeral_extractor's `binding` and this file's
existing cross-clause boundary.

**RESOLVED**: `structural_linker.py` (stage 7, built 2026-07-26) takes the
whole card's clause list and fixes all 12 -- 28/28 (100%) on
`validate_structural_linker.py`. It resolves `refers_to_prior` to the
antecedent's own **phrase**, not a clause_id (confirmed design choice --
the real pipeline has no clause ids at all; the consumer is an embedding
system where the referent's meaning matters, not a pointer). Mechanism:
an entity-registry walk (categories PLAYER/CREATURE/CARD/TOKEN/
COMBAT_PHASE/CHOICE/TRIGGER/PROCEDURAL), not nearest-preceding-clause --
proven necessary because several gold cases skip past a closer candidate
to whichever clause actually *introduced* the entity (Victimize's "the
chosen cards" skips the intervening "Sacrifice a creature" to reach the
original "Choose two target creature cards"; Hate Mirage's "Exile them"
skips "Those tokens gain haste" for the same reason). Distributive-chain
propagation needed its own narrow, verified-against-negatives rule: it
fires ONLY when >=2 sibling ACTION clauses chain off the same plural
antecedent (Hate Mirage, Last Night Together) -- a single one-off
back-reference to an equally-plural antecedent does NOT get the tag
(Myriad Landscape, Cerebral Vortex, Jeska's Will, Victimize all confirm
this as a negative case). The Cerebral-Vortex-shaped target_scope/
target_type inheritance and the Lorehold-shaped AND-split sibling merge
are each WATCH-tagged (one worked example apiece) -- see
`structural_linker.py`'s own comments for the exact trigger conditions,
deliberately narrow so they don't fire on Elspeth's "Those creatures gain
flying" (proven NOT to want any inherited tags, despite looking
superficially identical to the Cerebral Vortex shape).

**New bug surfaced building this stage, NOT fixed here** (local
tag_extractor bug, not a cross-clause one): Cerebral Vortex's "then
Cerebral Vortex deals damage to that player equal to the number of cards
they've drawn THIS TURN" gets a spurious `duration: THIS_TURN` -- "this
turn" modifies "cards ... drawn", not the damage effect itself. Same class
of leak bug as the "for each"/"this turn" leaks already fixed in
tag_extractor's history; left as an open item since fixing it belongs to
tag_extractor.py, not this stage.

## 7. CHARACTERISTIC role inference — CONFIRMED (2nd example checked)

Was WATCH on one worked example (Engulfing Slagwurm: "equal to that
creature's toughness" → role `life`). Checked against a second, different
real card as predicted: Ravenous Gigantotherium's "Each of those creatures
deals damage equal to its power to this creature" correctly extracts
`role: damage, kind: CHARACTERISTIC` -- the same `_infer_role` cascade
generalizes correctly (`damage` is checked before `life`, exactly as the
single gold example implied). No code change needed. (Checking this DID
surface a different, unrelated bug -- see issue #11.)

## 9. Creature-subtype antecedents not recognized — OPEN

The entity-registry's CREATURE fresh-mention detector only fires on the
literal word "creature(s)" — a TRIGGER like "Whenever a Knight you
control deals combat damage..." never registers CREATURE, so a later
"put a +1/+1 counter on that creature" (Exsanguinator Cavalry, found via
corpus spot-check) gets `refers_to_prior: True` but no `resolved_reference`
at all (fails soft, not wrong — just incomplete). A real fix needs a
creature-subtypes lexicon (Knight, Dragon, Elf, ...) that oracle text
alone can't supply without a types-line lookup, similar in kind to
`is_spell`/`card_name` — deferred rather than hand-rolling a partial
subtype list that would itself need constant upkeep.

## 10. `that permanent`/other untracked "that NOUN" cues — OPEN

`structural_linker.py`'s cue list covers player/creature/card/token/
combat-phase/characteristic anaphora, found by exhausting gold's 24
refers_to relations. Corpus spot-checking surfaced nouns gold never
exercised (Unleash Shell's "that permanent's controller") that fall
through unresolved. Same fail-soft posture as every other stage: no
crash, just an unresolved `refers_to_prior` with no `resolved_reference`.
Extend the cue list opportunistically as concrete cards force it, per
this pipeline's established bottom-up discipline — not by guessing at
every noun MTG templating might use.

---

## Fixed in the "clean up known issues" pass

- **CRITICAL — `clause_pipeline.py`'s `_flatten` choice-header ordering was
  wrong.** It emitted `seg.clauses` (all of them) BEFORE `seg.choice`'s
  header and modes, always -- copied from `validate_type_classifier.py`'s
  `classify_produced`, which doesn't care about order (it just checks
  each clause's type independently). But `seg.clauses` actually holds
  clauses from BOTH SIDES of the choice header concatenated together (an
  optional leading TRIGGER clause split off before the header check, plus
  trailing sentences after the mode lines) -- the header sits BETWEEN
  them in the real card text. For Wild Shape (no leading clause, 3
  trailing action clauses) this put the CHOICE header LAST, after
  everything that needed to reference it -- so structural_linker's
  entity-registry never saw `registry['CHOICE']` populated in time, and
  EVERY "that base power and toughness"/"that creature type"/"that
  ability" resolution silently failed (no crash, just no
  `resolved_reference` at all, invisible unless you inspect output).
  Every choice-header card run through the real five-stage driver was
  affected, not just Wild Shape. Fixed by checking whether `seg.clauses`'s
  first entry has `kind_hint == 'TRIGGER'` (the only way `split_card`
  ever adds a leading clause before a choice header, confirmed by reading
  the exact code path) to split leading from trailing and interleave the
  header correctly. Re-verified Wild Shape, Midnight Crusader Shuttle, and
  Genku all now resolve exactly as gold intends; 0 corpus crashes.
  `crash_sweep_structural_linker.py` was also rewritten to call
  `clause_pipeline.process_card` directly instead of duplicating the
  (buggy) flatten logic, so this class of drift can't recur between the
  two files.
- **tag_extractor.py**: Cerebral Vortex's spurious `duration: THIS_TURN`
  (documented under issue #8) -- "deals damage to that player EQUAL TO
  THE NUMBER OF CARDS they've drawn THIS TURN" was leaking the quantifier
  expression's own temporal word onto the outer clause's duration, same
  class of leak as the existing `for each ...$` strip. Fixed by stripping
  `equal to ...$` before duration-scanning too. Cerebral Vortex now
  resolves fully correctly end-to-end (matches gold).
- **tag_extractor.py**: The Day of the Doctor's plain local
  `target_type: CARD` miss -- "Exile cards ... until you exile a
  LEGENDARY CARD" has a supertype adjective (legendary) immediately
  before "card" that wasn't in the "X card(s)" adjective list. Added
  `legendary` alongside the existing generic-supertype and basic-land-name
  entries. `validate_tag_extractor.py`: 128/140 -> 129/140.
- **tag_extractor.py + structural_linker.py**: The Day of the Doctor's
  `excludes` field -- "You may exile ALL OTHER creatures" excludes
  whatever "Choose up to three Doctors" selected, a genuinely cross-clause
  fact but NOT anaphoric (no `refers_to_prior` cue at all). Added the
  same locally-decidable/not-locally-resolvable split as `refers_to_prior`
  vs `refers_to`: `tag_extractor._needs_excludes_resolution` sets
  `excludes_prior: True` when it sees "all other X"; `structural_linker`
  resolves it to the nearest preceding CHOOSE-shaped clause's phrase via a
  new `resolved_excludes` field and a `CHOOSE_ACTION` registry category.
  WATCH -- one example. Day of the Doctor now fully matches gold
  end-to-end.
- **structural_linker.py**: Engulfing Slagwurm's "destroy that creature"
  was missing `target_type: CREATURE` -- the SAME gap a "last resort"
  fix in `tag_extractor.py` tried and reverted (issue #8), because a
  naive version broke on "that creature's" (possessive, a value
  expression's own modifier, not the clause's target) and "that creature
  type" (compound noun, Wild Shape). Re-attempted here, now that
  structural_linker already knows EXACTLY which cue fired: added
  `_apply_bare_that_creature_type`, gated on a bare, non-possessive
  "that creature" match specifically (`(?!'s)(?!\s+type)`), applied only
  after a reference already resolved. Verified it does NOT fire on
  Slagwurm's own possessive sibling clause or on Wild Shape. `validate_tag_extractor.py`
  still shows this clause as a "fail" in isolation (by design -- that
  validator doesn't run structural_linker), but the full pipeline now
  produces the gold-correct tag.
- **tag_extractor.py**: Unleash Shell's "...deals 5 damage to target
  creature or planeswalker and 2 damage to THAT PERMANENT's controller"
  got a spurious `refers_to_prior: True` -- "permanent" is a HYPERNYM of
  "creature"/"planeswalker" already named earlier in the SAME clause, but
  the existing same-clause self-reference exclusion only matched the
  IDENTICAL word, not a hypernym. Extended the exclusion: when the
  anaphor's noun is "permanent", also check for creature/artifact/
  enchantment/land/planeswalker (the permanent supertypes) earlier in the
  same text. WATCH -- one example.

## Fixed via testing the top 10 most-played Commander cards (EDHREC)

- **tag_extractor.py**: `_target_type`'s "X card(s)" pattern (the rule that
  Victimize established -- "target creature cardS" is CARD, not
  CREATURE) only recognized generic supertype adjectives (creature/
  artifact/land/instant/sorcery/planeswalker/enchantment) before "card(s)".
  Farseek's "Search your library for a Plains, Island, Swamp, or Mountain
  card" has a specific BASIC LAND NAME immediately before "card", which
  didn't match -- so it got no `target_type` at all, unlike Cultivate's
  "basic land cardS" right next to it in the same top-10 list. Fixed by
  adding the five basic land names to the same adjective alternation.
  Re-ran `validate_tag_extractor.py`, same 12 pre-existing fails, no new
  ones. Same fix generalizes to Nature's Lore/Three Visits/Skyshroud
  Claim-shaped cards (specific dual-adjacent basic names), not just
  Farseek.
- **Sol Ring's "Add {C}{C}" producing no `mana_amount` value is NOT a
  bug** -- checked against gold before touching anything: Myriad
  Landscape's "Add {C}" (a plain fixed-amount mana ability) also gets an
  empty `values` list in gold. The established, deliberate rule is: a
  LITERAL fixed mana-symbol count is never extracted as a value; only a
  DYNAMIC/scaled mana amount is (Jeska's Will's "Add {R} for each card in
  target opponent's hand" -- extracted via the "for each" COUNT path, not
  by counting `{R}` symbols). Sol Ring is consistent with this, not a gap.

## Fixed via corpus spot-check, after structural_linker.py's gold-only build

Per this pipeline's own methodology (spot-check unseen cards before
calling a stage done) -- these two were invisible against the 28-card
gold set and only surfaced once `clause_pipeline.py` (the real five-stage
driver) ran against unseen corpus cards:

- **tag_extractor.py**: `_ANAPHORA_CUE` recognized "them" but not bare
  "they" as a subject pronoun, so `refers_to_prior` never got set locally
  for clauses like Last Night Together's "They gain vigilance..." outside
  the isolated gold-tags test (which fed gold's own tags directly,
  masking the gap). Fixed by adding `they` to the cue alternation --
  re-ran `validate_tag_extractor.py`, same 12 pre-existing fails, no new
  ones.
- **structural_linker.py**'s AND-split merge (issue #8's Lorehold fix) was
  naively bidirectional per key. Exsanguinator Cavalry ("put a +1/+1
  counter on THAT CREATURE and CREATE A BLOOD TOKEN") showed this was
  wrong: the AND-clause's own freshly-introduced `target_type: TOKEN` got
  copied BACKWARD onto the anaphoric first clause, overwriting its real
  (unresolved-but-absent) referent with a wrong one. Fixed by making
  target_scope/target_type/restriction flow forward-only (prev -> cur),
  and only when the AND-clause introduces no fresh entity of its own
  (checked via the same `_fresh_mentions` used for entity registration);
  duration keeps flowing backward-only (cur -> prev), the direction
  Lorehold actually needed. Also added: bare "it"/"it's" self-reference
  resolution via a dedicated SELF registry slot (Skanos Dragonheart's
  "Whenever X attacks, IT gets +X/+X" had `refers_to_prior: True` from
  tag_extractor but no cue in structural_linker's list covered bare "it"
  at all) -- this is the cross-clause half of the same boundary
  tag_extractor's own same-clause self-reference exclusion already
  documents (it can only see the card name within one clause's own text,
  not an earlier sibling's).

---

## Fixed this session (kept for context, not action items)

- Rule-ordering bug: counter-phrase extraction had to move before the
  `+N/+M` delta pattern, or "a +1/+1 counter" always lost to the delta rule
  first and produced a spurious redundant `power_delta`/`toughness_delta`.
- Gold-set inconsistency: Citadel Siege and Orchard Elemental's "+1/+1
  counter" clauses carried redundant delta values 5 sibling clauses didn't;
  fixed to the majority precedent (`counter_count` only).
- Gold-set gap: Orchard Elemental's "two +1/+1 counters ... for each sprout
  vote" and "3 life ... for each harvest vote" both silently dropped their
  literal per-unit multiplier. Extended `multiplier` to apply to `COUNT`
  values, not just `SCALED`.
- "that many" (Aveline de Grandpré) wasn't recognized as a dynamic-count
  cue alongside "that much" — was falling through to a false delta-pattern
  match on the adjacent "+1/+1".
- `token_count` role inference was checking the whole clause text instead
  of the matched span, mislabeling an unrelated mana-cost number.
- "this one"/"that one" (pronoun usage) was matching the number-word "one".

### type_classifier.py (this session)
- STATIC-vs-SPELL default (see #3 above) — the single highest-impact fix,
  11 of 23 initial classifier failures traced to it.
- TRIGGER classification relied solely on `kind_hint`, which the splitter
  never sets for a trigger clause nested inside an ABILITY_SELECTION mode
  (Citadel Siege's "Khans"/"Dragons" bullets, each hiding a full TRIGGERED
  segment) — `kind_hint` is only assigned by the top-level `split_card`
  driver, not by `_attach_choice`'s bullet-body path. Classifier now also
  text-matches the TRIGGER cue directly as a fallback, not just the hint.
  Same "hint is a shortcut, not the sole source of truth" principle now
  applies consistently to both TRIGGER and (already) CONDITION.
- CONDITION cue detection required the clause to start at position 0 with
  if/unless/as long as — missed "Then if X, Y" (Darigaaz Reincarnated),
  produced by a ", then" sequential split leaving a dangling "Then "
  prefix before a second condition. Boundary was already correct; only the
  classification fell through to ACTION. Fixed with an optional leading
  "then " in the cue pattern.

### tag_extractor.py (this session) — landed at 128/140 (91.4%) on gold
- Rule-ordering bug (again): the counter-phrase extraction had to run
  before generic role inference, or "a +1/+1 counter" always fell through
  to the wrong branch -- same class of bug as the splitter's delta-vs-
  counter ordering issue.
- `target_type` was scanning the WHOLE clause text for any matching noun,
  so an unrelated later mention could outrank the actual target (Jeska's
  Will: "Add {R} for each card in target opponent's HAND" -- "hand" isn't
  a type, but a bare `\bcards?\b` entry in the map matched "card" instead
  of the real answer, PLAYER, from "target opponent"). Fixed by
  prioritizing the noun immediately after "target", and by removing the
  bare "cards?" map entry entirely (a bare "cards" mention with no type-
  adjective gets no target_type in gold at all -- Jeska's Will's "the top
  three cards", not "the top three CREATURE cards").
- Several "leak" bugs: text belonging to a nested VAR value's own "where X
  is ..." expression, or a distributive "for each X ...$" quantifier's own
  relative clause, was bleeding into the OUTER clause's target_type/zone/
  restriction/duration (Inscription of Insight's "in their hand" wrongly
  producing zone=HAND on the outer token-creation clause; Season of Loss's
  "...under your control THIS TURN" wrongly producing both restriction=YOU
  and duration=THIS_TURN on the outer draw). Fixed by stripping both
  patterns before each of those four checks -- though target_type needed a
  NARROWER "for each" strip (only the immediate noun) than duration/
  restriction (the whole trailing clause), since Jeska's Will needed
  "target opponent's hand" to survive the strip for its own target_type
  while Season of Loss needed the whole tail gone.
- `_target_scope`'s "this X" self-reference check had no verb-argument
  awareness: "this Saga DEALS 13 damage TO YOU" and "for as long as this
  Saga REMAINS ON THE BATTLEFIELD" both false-fired SELF just because
  "this X" appeared, when in both cases the card is the AGENT of an effect
  on something else (or part of an unrelated duration idiom), not the
  affected object. Same root cause hit the card-name-based SELF check
  earlier in the splitter/classifier work; fixed with the same narrow
  verb-pattern exclusions rather than a general parser.
- Multiple single-word false positives from words that are ALSO ordinary
  English function words: "this TURN"/"this WAY" matching the SELF-
  detection "this X" pattern; "one OR MORE" (existential idiom) matching
  the ALL-detection "each"/"all" scan; "that MANY"/"that MUCH" (numeral-
  extractor's domain) matching the anaphora cue meant for object references;
  "that SHARE"/"that WOULD"/"that DIED" (relative-clause verbs) matching
  the same anaphora cue meant for "that NOUN". Each fixed with a narrow,
  named exclusion rather than a general grammar model -- consistent with
  every prior stage in this pipeline.
- Found and fixed 6 gold-set inconsistencies while building against it
  (same discipline as prior stages): a `+1/+1 counter` clause with
  redundant power/toughness deltas alongside `counter_count` (majority
  precedent won); "that player controls" resolving to three different
  restriction values (OPPONENT/THAT_PLAYER/DEFENDING_PLAYER) across three
  structurally-identical clauses, standardized to THAT_PLAYER; a spurious
  `target_scope: SELF` on a plain "you gain life" clause; "Discard a
  card" missing the `target_scope: NONE` its sibling "Sacrifice a
  creature" correctly had; a "your `<zone>`" possessive restriction call
  that was flip-flopped twice before checking ALL five instances in gold
  (4 of 5 wanted `restriction: YOU`; the one that didn't was the true
  outlier, not the other four).
- Tried and reverted one fix (see issue #8 above) after it broke more
  cases than it repaired -- kept in the file as a documented dead end so
  the same approach isn't retried without new evidence.

## 2026-07-27, later same day — review-queue sweep: keyword actions (RESOLVED)

**Policy decision, confirmed with the user before implementing:** the
`keyword` tag, previously only ever seen on STATIC/COST clauses (Flying,
Vigilance, Crew, Kicker), now also applies to ACTION-typed clauses for
MTG's own rule-701 **keyword actions** (Investigate, Proliferate, Mill,
Shuffle, Storm, Learn, Flip a coin, Roll a die, Venture into the dungeon,
Manifest dread, the monarch, the initiative, the Ring tempts you) and two
keyword-ABILITY gaps missing from `keyword_store.json` (Living weapon,
Doctor's companion, Cumulative upkeep). This was the single largest
UNCLASSIFIED cluster in the corpus review queue (`then shuffle` alone was
743 clauses, the #1 unit by instance count).

**Deliberately did NOT touch `keyword_store.json`** (parser.py's own CDL
authority, shared with the CDL initiative) -- these entries have no CDL
expansion template, and adding them there would silently claim CDL support
that doesn't exist. Instead added a small local supplement in
`tag_extractor.py` (`_LOCAL_KEYWORD_NAMES`, `_KEYWORD_ACTION_CUES`).

**Two real regressions found and fixed before this landed, both instructive:**
1. A naive "match the keyword verb anywhere, ignore the rest" approach
   would have destroyed real target/zone extraction on richer clauses that
   happen to start the same way -- "Shuffle your library" (zone=LIBRARY),
   "Target player mills three cards" (target_scope=TARGET), "Storm deals
   damage..." (a card literally named Storm). Fixed by requiring the text
   AFTER the keyword cue to be nothing but a narrow, explicit whitelist of
   count/repeat modifiers (`_is_bare_trailer` / `_COUNT_TRAILER`: "twice",
   "N cards", "that many times", "until you lose a flip", etc.) -- anything
   else falls through to normal extraction untouched, unchanged from before
   this session.
2. Extending the STATIC-only shape-based fallbacks (bare single word; any
   "Word N"/"Word {N}" line, accepted unconditionally) to ACTION type
   caused an immediate gold regression: "Scry 2" started getting
   `keyword: scry` even though gold deliberately leaves it untagged (`scry`
   isn't in `keyword_store.json`, unlike `cycling`, which correctly IS and
   needed to keep working). Fixed by gating the shape-only fallbacks to
   STATIC only; on ACTION, a "Word N" line only resolves if the word is a
   KNOWN keyword name -- this is what lets "Cycling {2}" resolve while
   "Scry 2" correctly stays untagged.

Also fixed: comma-separated multi-keyword STATIC lines ("Flying, first
strike", "Flying, ward {4}") now return a LIST rather than failing to match
at all (no gold precedent existed for this shape before now -- these lines
come from tier-bar/level-up bodies like Flailing Manticore, not the
one-keyword-per-clause shape Serra Angel uses). And the SAGA_CHAPTER
tier-bar bug this surfaced: a tier body like "10+ | Flying" gets typed
ACTION by default (segment_kind is SAGA_CHAPTER, not STATIC), so a bare
keyword grant sitting on a tier line got no tag at all until this session
-- not a new bug, but only fixable once the STATIC/ACTION gate was unified.

One gold clause updated retroactively to match the new policy (Myriad
Landscape's `c_myriad_2_3`, "then shuffle": `{}` → `{'keyword': 'shuffle'}`)
-- same "policy change supersedes prior precedent" handling as
`compound_target_type`'s retroactive gold updates.

**Verified:** all 6 gold validators unchanged from documented baseline
(F1 1.000, 100%, 99.3%, 91.2%, 96.6%, 0 problems), 0 crashes on the full
corpus, both `--gold` positive controls clean, A1/A2/A5 unchanged, A3=27/
A4=24 unchanged (pre-existing, unrelated). Corpus-wide: UNCLASSIFIED
dropped **5.0% → 3.0%** of clauses (5,074 → 3,091), 2,334 cards gained
tags with 0 added/removed clauses. Snapshot regenerated and re-verified
clean after this fix (deliberate act, not a routine one).

**Still open in this same population** (deliberately not chased further
this pass, diminishing returns on single-occurrence trailing shapes):
`investigate twice instead`, `X times, where X is ...` variants, a handful
of other one-off trailing phrasings that don't match `_COUNT_TRAILER`.
None of these regress anything -- they just stay UNCLASSIFIED as before.

## 2026-07-27, same day, third pass — missing keyword-ABILITY names (RESOLVED)

Second-largest cluster in the same review queue, picked as "highest
leverage" over "Activate only as a sorcery" (~446 clauses, comparable size)
specifically because it needed NO new tag/vocabulary decision -- purely
extends the already-approved `keyword` mechanism to names genuinely
missing from `keyword_store.json`: Rebound, Retrace, Populate, Split
second, Cipher, Bargain, Job select, Umbra armor, Hidden agenda, Battle
cry, For Mirrodin!, Jump-start, Entwine, Foretell, Protection (from any
color/type/everything), Splice (onto Arcane / onto instant or sorcery),
Level up. All added to `tag_extractor.py`'s local supplement
(`_LOCAL_KEYWORD_NAMES`), not `keyword_store.json`, same cross-initiative
boundary as the prior pass.

Two of these needed a THIRD matching mechanism beyond the two already
built (exact bare match; leading-cue + count-trailer whitelist):
**`_KEYWORD_PREFIX_SWALLOW`** -- for keywords whose entire trailing text is
inherently that keyword's own parameter/description and can never carry
independent target/zone semantics in the same clause ("Protection from
black and from red", "Splice onto Arcane {1}{U}", "Level up {4}"), the
whole remainder is swallowed unconditionally once the prefix matches, no
trailer whitelist needed -- unlike `_KEYWORD_ACTION_CUES`, where the same
leading verb (shuffle, mill) DOES legitimately compose with independent
target/zone content elsewhere in the corpus.

`protection` intentionally drops the specific color/type it's from (`keyword:
'protection'`, not `'protection from black'`) -- consistent with existing
precedent (`kicker`, not `kicker {2}{U}{U}`; `crew`, not `crew 2`): the
`keyword` tag names the ABILITY, parameters live elsewhere if ever needed.

**Verified:** all 6 gold validators unchanged from baseline, 0 crashes,
both `--gold` positive controls clean, A1/A2/A5 unchanged, A3=27/A4=24
unchanged. UNCLASSIFIED dropped **3.0% → 2.6%** (3,091 → 2,620 clauses),
499 cards changed with 0 added/removed clauses. Snapshot regenerated and
re-verified clean.

## 2026-07-27, same day, fourth pass — ACTIVATED-ability timing restriction, `during` (RESOLVED)

The remaining largest cluster: "Activate only as a sorcery"/"...during
your turn"/"...during an opponent's turn"/"...before attackers are
declared" (rule 602.5a timing restrictions on activated abilities).
Confirmed with the user this had ALREADY been designed once, on the CDL
side: `parser.py`'s `_infer_during` emits a `DURING: SORCERY_SPEED |
YOUR_TURN | OPPONENTS_TURN` field (`parser.py:5781-5788`,
`parser.py:891-893`) precisely for this idiom. **Reused that exact
vocabulary and naming** (`during` tag, same three values) rather than
inventing a parallel one — added `BEFORE_ATTACKERS` as a 4th,
clause-pipeline-only value CDL doesn't model either, confirmed with the
user before implementing.

Investigating the full "Activate only ..." population in the corpus (not
just the top signature) surfaced that it's really TWO unrelated idioms
sharing a prefix, and only one of them belongs in `during`:
- **Timing-only** ("...as a sorcery", "...during your/an opponent's
  turn", "...before attackers are declared") — the actual UNCLASSIFIED
  population this pass targets, ~450 clauses.
- **`Activate only IF <condition>`** — a real CONDITION, not a timing
  restriction at all, and was ALREADY getting reasonable tags via normal
  ACTION extraction (e.g. `Activate only if there are seven or more cards
  in your graveyard` → `zone: GRAVEYARD, restriction: YOU`). Left
  completely untouched — folding it into `during` would have been wrong
  on the merits, not just out of scope.
- Also explicitly OUT of scope this pass, logged as follow-on candidates:
  repeat-limit restrictions ("Activate only once", "...only once each
  turn" — a different rule-606.5 concept, not a WHEN) and finer
  phase-granularity timing ("during combat", "during the declare
  blockers step" — arguably belongs on the existing `phase` enum
  (COMBAT/UPKEEP/END_STEP) rather than `during`, not decided this pass).
  Compound clauses ("Activate only as a sorcery and only if you have one
  or fewer cards in hand") are also left alone — the `and only if...` tail
  carries real content (`zone: HAND` in that example) that must not be
  swallowed, and confirmed it wasn't (see below).

**Bonus correctness fix, not just new coverage:** "Activate only during an
opponent's turn" was previously reaching the generic ACTION extraction
path and picking up a spurious `target_type: PLAYER, restriction: OPPONENT`
from the word "opponent" appearing in the text — wrong, since there's no
target here at all, just a timing restriction (Lavinia, Foil to
Conspiracy). The `during` check runs before generic extraction and returns
early, which incidentally fixes this mistagging too.

Implementation: leading-anchored cues (`_DURING_CUES`), matched only when
nothing but a stray trailing quote/period follows (`_DURING_TRAILER`) —
same trailer-guard discipline as the keyword-action pass, verified against
`Dread Wanderer`'s compound clause to confirm the `zone: HAND` tag survives
untouched. Added `during` to `clause_vocabulary.py`'s `KNOWN_TAG_KEYS` +
`CLOSED_TAG_ENUMS`, and to `clause_gold_v1.json`'s `_schema._tag_vocabulary`
(no existing gold clause uses this shape at the top level — Unfortunate
Accident's only occurrence is nested inside a granted token's quoted
ability text, which the leading-anchor correctly does not match).

**Verified:** all 6 gold validators unchanged from baseline, 0 crashes,
both `--gold` positive controls clean, A1/A2/A5 unchanged, A3=27/A4=24
unchanged. UNCLASSIFIED dropped **2.6% → 2.1%** (2,620 → 2,171 clauses),
446 cards changed with 0 added/removed clauses. Snapshot regenerated and
re-verified clean.

## 2026-07-27, same day, fifth pass — "When you do" + systematic `_EVENT_MAP` plural gap (RESOLVED)

User asked specifically whether "when you lose life"/"when an opponent
loses life" were covered by the "When you do" fix -- they are not; "When
you do" is the TRIGGER-side anaphoric idiom (points at a preceding "you
may ..." action, same shape as CONDITION's existing "if you do"), while
life-gain/loss are ordinary game EVENTS that were simply never added to
`_EVENT_MAP`. Two separate, unrelated fixes landed together:

1. **`When you do`/`When they do`** (228 clauses): `refers_to_prior: True`
   only, early return, no event/target of its own -- exact mirror of
   CONDITION's `if you do` → `PRIOR_ACTION_SUCCEEDED` handling, just on
   the TRIGGER side. No new tag/vocabulary needed.

2. **Systematic `_EVENT_MAP` plural-verb gap.** Investigating "Whenever
   you attack" (the specific case asked about) surfaced something bigger:
   MTG's own templating drops the trailing 's' for plural/multi-subject
   triggers ("Whenever **one or more creatures** attack" vs "Whenever
   **this creature** attacks"), and EVERY existing `_EVENT_MAP` entry only
   matched the singular form. This wasn't just an ATTACKS gap -- checked
   each sibling verb before fixing only one (per this pipeline's own
   established discipline: don't fix the two cases in front of you, check
   all instances of the pattern first) and found the SAME gap on ETB
   (`enter`/`enters`), BLOCKS, BECOMES_BLOCKED, LEAVES_BATTLEFIELD, and
   COMBAT_DAMAGE_DEALT (`deal`/`deals`, 70 clauses alone) -- all six
   widened from singular-only to `verb(s)?` in one pass. Most of these
   clauses were NOT in the UNCLASSIFIED stratum (they already had
   target_type/restriction/etc. from other extraction logic) -- only the
   `event` field itself was silently missing, so this fix is invisible to
   a pure UNCLASSIFIED-count metric but is a real correctness fix on
   thousands of already-"classified" clauses.
3. **Two genuinely new events added, not just gap-filled**: `DIES` (rule
   700.4, ~79 clauses combined singular+plural "dies"/"die") and
   `LIFE_GAINED`/`LIFE_LOST` (~84 clauses) -- these had NO entry in
   `_EVENT_MAP` at all before, unlike the six above which existed but were
   singular-only. `COMBAT_DAMAGE_DEALT`'s target-phrase list also gained
   `you` (was `a player`/`an opponent` only; "deals combat damage to you"
   is 7 clauses).

**Deliberately NOT chased this pass** (each is its own separate design
question or long tail, not a quick regex widening): `COMBAT_DAMAGE_DEALT`'s
remaining target-phrase tail (`a creature`, `a player or planeswalker`, `a
player or battle` -- ~70 more clauses, each implying a different
target_type than the current PLAYER-only assumption); the "gain or lose
life" combined idiom (3 clauses, doesn't cleanly map to either LIFE_GAINED
or LIFE_LOST alone); a long tail of specific keyword-action triggers
("Whenever you scry"/"surveil"/"cycle"/"proliferate"/"clash"/"forage"/...,
each 1-15 clauses) that would need their own event values or a
`keyword`-on-TRIGGER extension, analogous to but distinct from the
ACTION-side keyword-action work earlier this session; `becomes
tapped`/`becomes untapped` (~15 clauses) which may be better modeled as a
different tag entirely (a state-change event on SELF, not really
comparable to ATTACKS/BLOCKS).

**Verified:** all 6 gold validators unchanged from baseline, 0 crashes,
both `--gold` positive controls clean, A1/A2/A5 unchanged, A3=27/A4=24
unchanged. UNCLASSIFIED dropped **2.1% → 1.7%** (2,171 → 1,689 clauses),
1,718 cards changed (far more than the UNCLASSIFIED delta alone, because
most of the plural-verb fix landed on clauses that already had OTHER tags
and were simply missing `event`) with 0 added/removed clauses. Snapshot
regenerated and re-verified clean.

## 2026-07-27, same day, sixth pass — A6 corpus check (new tooling) + its top findings (RESOLVED)

User pushed back, correctly: missing something as basic as "attacks" vs
"attack" for this long raises the question of whether the verification
methodology itself has a blind spot, not just whether this one bug is
fixed. It does, and it's structural, not incidental:

**The blind spot.** `corpus_review_queue.py`'s UNCLASSIFIED stratum is the
tool built specifically to surface gaps, and its signal is `tags or values`
non-empty. "Whenever one or more creatures you control attack" already had
`target_type`/`restriction` from UNRELATED extraction logic, so it read as
RULE and was invisible to the one tool built to find exactly this class of
problem. A clause can be mostly right and completely invisible to gap
detection. Gold (31 hand-picked cards) never had a chance either -- it
wasn't sampled for surface-form variety, it was sampled for hard cases the
annotator noticed.

**The fix: `validate_corpus_invariants.py`'s new A6 check.** Not a
per-verb regex review (which just re-derives "did I think of every
edge case," the exact failure mode being fixed) but a structural
completeness check: every TRIGGER clause that isn't a phase-trigger and
isn't the `when you do` anaphora, but carries no `event` tag AT ALL,
regardless of what else it has. This is deliberately NOT a zero-tolerance
gate like A1/A2 -- it's a review queue (grouped by normalized text,
sorted by count), same spirit as the UNCLASSIFIED stratum but scoped to
the one field where "nothing describing what triggered this" is
suspicious on its own. Verified with the same `--gold` positive-control
discipline as A1-A5 (0 findings on the 31 gold cards).

**First run: 1,962 eventless TRIGGER clauses across 835 distinct
patterns** -- almost none of which the UNCLASSIFIED metric, or anything
else run this session, had surfaced. Rolled up into named buckets and
prioritized by the user on DECK-FREQUENCY, not raw count (generic damage,
draw, discard, tapped/untapped, sacrifice, graveyard placement, then
becomes-the-target/cycle/scry/surveil/exploit as commonly-played
mechanics even at lower raw counts): added 15 new `_EVENT_MAP` entries --
`DAMAGE_DEALT`/`DAMAGE_TAKEN` (generalizing the existing
`COMBAT_DAMAGE_DEALT`, which stays exactly as gold validated it, to
non-combat damage and combat damage to non-player targets, via a negative
lookahead that verified against real corpus examples doesn't double-count
what `COMBAT_DAMAGE_DEALT` already claims), `PUT_INTO_GRAVEYARD` /
`LEAVES_GRAVEYARD` (the non-creature-permanent counterpart to `DIES`,
which is creature-only by rule 700.4), `DRAW`, `DISCARD`, `SACRIFICE`,
`TAPPED` / `UNTAPPED` / `TAPPED_FOR_MANA` (a land tapped specifically as a
mana-ability cost is a materially different triggering condition from any
other tap source -- Verdant Haven cares about the former specifically),
`BECOMES_TARGET`, `CYCLE`, `SCRY`, `SURVEIL`, `EXPLOIT`.

**Verified:** all 6 gold validators unchanged from baseline, 0 crashes,
both `--gold` positive controls clean (including the new A6 check itself),
A1/A2/A5 unchanged, A3=27/A4=24 unchanged. A6's own count dropped
**835 → 371 signatures / 1,962 → 731 clauses**. 1,237 cards changed with 0
added/removed clauses (again mostly invisible to the plain UNCLASSIFIED
metric, which only moved 1.7%→1.6%, since most of these clauses already
had other tags). Snapshot regenerated and re-verified clean.

**Deliberately left in A6's remaining baseline** (371 signatures, 731
clauses) -- not chased this pass, no forcing case yet to generalize a
design from: `becomes monstrous`/`becomes level N` (a Class/monstrosity
state-change, arguably belongs with `TAPPED`'s state-change family but
needs its own name), `turned face up` (morph/manifest reveal), `commit a
crime`, `expend N`, and a long tail of 1-3-count patterns. A6 is now a
standing check (`python validate_corpus_invariants.py --check=A6`) --
future sessions should expect a nonzero baseline here permanently; the
signal to act on is a NEW high-count signature appearing or the total
growing past this baseline, not the raw count itself.

## Tier D/Phase 5 — LLM oracle + random-sample audit, first findings

**What built this round.** `llm_oracle.py`/`llm_oracle_prompts.py`/
`llm_oracle_calibrate.py` (a local-model third encoder, gated by a
148-clause gold calibration whose verdict is written to
`llm_oracle_scope.json` and licenses which fields the corpus sweep may
trust in which direction), `validate_corpus_llmoracle.py` (splitter-oracle
+ clause-oracle + trust-weighted, directionally-gated disagreement
clustering), and `sample_accuracy_audit.py` (a genuinely random,
non-frequency-weighted sample -- the one instrument in the whole harness
that answers "what fraction can we actually trust," which nothing else
here can, since disagreement with a second imperfect oracle is not the
same thing as error). Full design rationale in the module docstrings and
`~/.claude/plans/what-about-having-the-merry-truffle.md`.

**First graded batch, sample_accuracy_400.jsonl records 0-49 (hand-graded
against full card context, gold precedent, and the actual extraction
source -- not guessed):** 39/50 correct (78.0%, 95% CI [64.8%, 87.2%] --
wide at this n, narrowing as grading continues). Every failure found was a
tag/value or omission defect; type accuracy held 49/50 (the one type
"miss" was actually a splitting defect, see #15 below, not a
misclassification).

**#15 OPEN -- same-clause pronoun misdetected as cross-clause anaphora
(refers_to_prior false positive).** THREE independent instances, same
root cause: a pronoun ("they"/"it") that is grammatically bound to an
entity introduced EARLIER IN THE SAME CLAUSE gets tagged
`refers_to_prior: True` as if it pointed at an earlier clause.
  - Call to the Void, `'Each player secretly chooses a creature they
    control and a creature they don't control'` -- "they" binds to "each
    player" in the same clause; this is clause 0 of its segment, so there
    is no possible prior antecedent at all.
  - Early Winter, `'Target opponent exiles an enchantment they control'`
    -- "they" binds to "target opponent" in the same clause; worse, this
    one also emits a spurious `resolved_reference` pointing at an
    unrelated SIBLING CHOICE MODE (`'Exile target creature'`), the other
    branch of the same `Choose one --`.
  - The Blue Spirit, `'You may cast the first creature spell you cast
    each turn as though it had flash'` -- "it" binds to "the first
    creature spell you cast" in the same clause. Also carries a second,
    separate defect: `target_scope: ALL` is wrong for "the first X" (a
    single non-blanket selection, closer to NONE).
  This is the single largest cluster in the first 50 graded clauses and
  looks systematic rather than incidental -- worth a real fix (likely:
  tighten whatever anaphora-cue detection currently fires on bare
  "it"/"they" to check the SAME clause for a preceding NP it agrees with
  before treating it as cross-clause) rather than three one-off patches.

**#16 OPEN -- reference resolution silently fails or resolves to the
wrong antecedent (separate from #15's same-clause misfire).**
  - Feather, the Redeemed, `'return it to your hand'` -- `refers_to_prior:
    True` with NO `resolved_reference` emitted at all. The antecedent
    ("that card", from `'exile that card instead of putting it into your
    graveyard'`) exists and should have resolved.
  - Leonin Relic-Warder, `'return the exiled card to the battlefield
    under its owner's control'` -- `resolved_reference` points at `'When
    this creature leaves the battlefield'` (the local TRIGGER cue, which
    introduces no entity at all) instead of the actual card-exiling
    clause from the SAME CARD's first ability (`'you may exile target
    artifact or enchantment'`). A cross-ABILITY resolution miss, not just
    cross-clause -- the antecedent is two abilities back, and
    structural_linker's registry walk apparently doesn't reach that far
    or picks the nearer TRIGGER cue by mistake.

**#17 OPEN -- 'another'/'other than' excludes:SELF idiom not applied to
'other than this X' phrasing.** Sorceress Queen, `'Target creature other
than this creature has base power and toughness 0/2 until end of turn'`
-- no `excludes` tag. `clause_vocabulary`'s own definition says
'another' -> `excludes:'SELF'`; "other than this creature" is the same
idiom, just phrased differently, and doesn't trigger it.

**#18 WATCH -- distributive missing on a 'They gain KEYWORD' clause
gold already has covered.** Rhino, Terrible Trampler, `'They gain trample
until end of turn'` refers to a plural antecedent ("three other target
creatures") and should carry `distributive: True` -- gold's own Last
Night Together entry (`'They gain vigilance, indestructible, and haste
until end of turn'`, near-identical shape) IS tagged that way. One worked
counter-example so far; marking WATCH rather than OPEN since it's a
single instance against an established gold precedent, not yet confirmed
as a population.

**#19 WATCH -- non-targeted count-limited object selection sometimes
missing target_scope: NONE.** Khalni Gem, `'return two lands you control
to their owner's hand'` -- no `target_scope`, when "two lands you
control" (a count-limited, non-targeted selection) matches the existing
NONE convention ("sacrifice a creature"-style). One example so far;
Encroaching Mycosynth's `'permanent spells you control and ... cards you
own'` is a related, lower-confidence candidate for the ALL side of the
same gap (blanket phrasing, no target_scope emitted).

**Malformed clause span (found, not yet triaged).** Meandered Towershell
produced a clause consisting of a truncated mid-sentence fragment ending
in a stray trailing `"` -- looks like a nested-quoted-ability-text
splitting defect distinct from issue #12's (already-resolved) quote
masking. Needs its own repro before filing as a numbered issue.

**Confirmed NOT bugs, worth recording so they aren't re-flagged:**
Bladed Bracers/Silver-Inlaid Dagger-style "equipped creature"/"enchanted
creature" clauses correctly get no `target_scope` -- the closed enum
(SELF/TARGET/ALL/NONE/EACH_*) has no value for "the object this
Aura/Equipment happens to be attached to," which is a real vocabulary gap
(Phase-4 discovery territory) rather than a Phase-5 defect. Similarly,
Quest for the Goblin Lord's missing `target_type: CREATURE` for "a
Goblin" is exactly known-issues #9 (creature-subtype antecedents),
already open, not a fresh find. Mangara's Tome's `'Then shuffle your
library'` correctly omits `keyword: shuffle` per `tag_extractor.py`'s own
documented design (bare "shuffle" gets the keyword tag; "shuffle
<object>" falls through to normal zone/restriction extraction on
purpose). Skaab Goliath's additional-cost clause correctly types
`STATIC`, matching `validate_corpus_crossoracle.py`'s own `EQUIVALENT`
table (`addl_cost` -> `STATIC` is the documented convention, not a
misclassification).

### Second batch (records 50-149), several now CONFIRMED against source

**Running total: 150/400 graded, 110/150 correct (73.3%, 95% CI
[65.7%, 79.8%]) -- moving down slightly from the first-50 read (78.0%) as
n grows, not swinging wildly, which is itself a useful sanity check on
grading consistency.** Four items below were traced to the actual
regex/control-flow, not inferred from behavior -- these are as confirmed
as a finding gets without a test case.

**#20 CONFIRMED -- "if ... can't" is misclassified STATIC instead of
CONDITION.** `type_classifier._classify`'s `_CANT_PATTERN` check uses
unanchored `.search()` and runs BEFORE `_CONDITION_CUE`'s `.match()` (the
latter requires the "if" at position 0). So an "if the X can't ..."
clause matches `_CANT_PATTERN` on the word "can't" anywhere in the text
and returns STATIC immediately -- the CONDITION check is never reached.
Concrete case: Urgoros, the Empty One, `"If the player can't"` -> typed
STATIC, tags `{'target_type': 'PLAYER'}`, when it should be CONDITION
with `condition_kind: GAME_STATE`. This is a genuine type
misclassification (the only one found in 150 clauses besides the
malformed-span case below), not a tag/value dispute -- worth an actual
fix: gate `_CANT_PATTERN` on `bare.startswith` position, or check
`_CONDITION_CUE` first when the clause opens with `if`/`unless`/`as long
as`.

**#21 CONFIRMED -- `_zone()` cannot represent two zones in one clause.**
`_zone(text)` iterates `_ZONE_MAP` and returns the FIRST matching zone
name, full stop -- it is a single-value function, not list-returning like
`target_type` already is. Two independent corpus cards hit this exact
shape: Raven Clan War-Axe's `'you may search your library and/or
graveyard for a card named ...'` and Delivery Moogle's `'search your
library and/or graveyard for an artifact card ...'` -- both get
`zone: LIBRARY` only, GRAVEYARD silently dropped. "library and/or
graveyard" is common enough MTG templating (any card-search effect that
covers both zones) that this is worth generalizing `_zone` to return a
list the same way `target_type` does, not patching per-instance.

**#22 CONFIRMED -- "Equip &lt;Subtype&gt; {cost}" gets no keyword tag.**
`_PARAM_KEYWORD_LINE = re.compile(r"^([A-Za-z][\w'-]*)\s+(?:\{|\d)")`
requires the cost token immediately after the first word. Steelclaw
Lance's `'Equip Knight {1}'` (a real, printed MTG cost-reduction-by-
subtype variant of Equip) fails this regex because "Knight" sits between
"Equip" and the cost -- so `keyword: 'equip'` is never emitted, unlike
plain `'Equip {3}'` (record confirms this works, e.g. No-Dachi) which
matches fine. Needs the regex to optionally skip one capitalized subtype
word between "Equip" and the mana cost.

**#23 CONFIRMED (design, not a bug) -- card-name-as-subject SELF
detection is deliberately narrow, and one suspected miss reversed.**
`_target_scope`'s card-name check (`tag_extractor.py:680-695`) only maps
a card naming itself to `target_scope: SELF` for a TRIGGER clause, a
self-referential "X enters", or a CANT-shaped restriction -- explicitly
NOT for a plain STATIC/ACTION line where the card is just the agent
(documented against the Cerebral Vortex counter-example, "Cerebral
Vortex deals damage to that player" must NOT get SELF). Kiyomaro, First
to Stand's `'Kiyomaro has vigilance'` initially looked like a missing-
SELF omission but is actually this design working as intended --
reversed after reading the code, logged here so it isn't re-flagged.

**#24 OPEN -- card-name-as-OBJECT self-reference has NO detection at
all** (distinct from #23, which is about a documented subject-position
exclusion). `_target_scope`'s check is `bare.startswith(cn)` -- subject
position only. When a card names ITSELF as the grammatical OBJECT
instead ("Exile Rite of Renewal", "put a +1/+1 counter on Hawkeye"),
there is no mechanism that would ever fire, regardless of clause shape.
Two clean instances: Rite of Renewal's `'Exile Rite of Renewal'` and
Hawkeye, Bowslinger's `'put a +1/+1 counter on Hawkeye'` -- both get no
`target_scope` at all, when SELF is exactly right (the card is
unambiguously the affected object in both). A real gap, not a documented
exclusion like #23.

**#25 OPEN -- `restriction: YOU` fires without textual support, and is
sometimes missing where it IS supported (both directions, same field).**
Three instances of over-application with NO "you"/"your" anywhere
relevant in the clause's own text: Squall's `'creatures attack one of
your opponents'` (restriction=YOU tagged, but the clause never says the
ATTACKING creatures are yours -- only that the opponent being attacked
is "yours"),
Yawgmoth's Vile Offering (restriction=YOU bleeding in from a LATER
"under your control" destination clause, not the targeted object),
Bortuk Bonerattle (`'Return that card to the battlefield if its...'` --
zero "you"/"your" in this clause at all), and Mind Peel's `'Target
player discards a card'`. One instance of the opposite, textually-
supported-but-missing: Overwhelming Instinct's `'Whenever you attack
with three or more creatures'` has no restriction=YOU despite "your"
creatures being explicit. Contrast with clean positive controls at the
same shape (Symmetry Matrix, No One Left Behind, Ixalan's Binding) where
restriction correctly tracks an explicit "you control"/"your `<zone>`"
phrase. The pattern looks like whatever detects "restriction" is
triggering on a "you"/"your" token ANYWHERE in the clause rather than
checking what it actually modifies -- worth a real audit of
`_restriction`, not a per-card patch.

**#26 WATCH -- self-referential pronoun ("it") to the source's own self
routed through cross-clause resolution instead of recognized as SELF.**
Brackwater Elemental's `'sacrifice it'` (it = "this creature", the
ability's own source) and Dark Depths' `'sacrifice it'` (it = "Dark
Depths" itself) both get `target_scope: NONE` + `refers_to_prior` +
`resolved_reference` pointing at the TRIGGER CUE clause (which names no
entity of its own) rather than `target_scope: SELF` the way a direct
"this creature" mention gets everywhere else in the corpus. Two
instances, same shape -- WATCH rather than OPEN pending a third.

**#27 OPEN -- "the rest" (a plural anaphoric remainder, not "it"/"that
card") gets no refers_to_prior/resolved_reference at all.** THREE
instances, all the identical "look at/reveal N cards ... put the rest
[somewhere]" shape: Durnan of the Yawning Portal, Goblin Ringleader, and
Nine-Fingers Keene. Distinct from `_add_anaphora`'s existing "it"/"they"
detection (`tag_extractor.py:1024`) -- "the rest" is a different lexical
cue that isn't in its cue list at all. Straightforward to add given how
consistently it recurs.

**#18 upgraded WATCH -> confirmed pattern (2 instances).** Rionya, Fire
Dancer's `'They gain haste'` (referring to "X tokens", a plural
antecedent) is missing `distributive: True`, same shape as record 22
(Rhino) from the first batch and gold's own Last Night Together
precedent.

### Three confirmed findings fixed and verified this session

**#20 RESOLVED.** `type_classifier._classify` now checks `_CONDITION_CUE`
before `_CANT_PATTERN`/`_ONLY_PATTERN`. All 25 corpus clauses matching
"if/unless/as long as ... can't" now correctly type CONDITION with
`condition_kind: GAME_STATE`, verified individually
(Urgoros/Lich's Duel Mastery/Wasitora/etc.); the 4 pre-existing
"would...instead...can't" REPLACEMENT clauses (Melira, Disintegrate,
Carbonize, Scorching Lava) are unaffected, since REPLACEMENT is checked
earlier and wins regardless.

**#22 RESOLVED.** Added `_EQUIP_SUBTYPE_LINE`, a narrow regex anchored to
the literal word "equip" (not a broadening of the shared
`_PARAM_KEYWORD_LINE`, which would also have matched unrelated
"Word CapitalizedWord {N}" ACTION text like "create X 1/1 black Rat
creature tokens" -- checked and confirmed as a real false-positive risk
before implementing). All 13 corpus instances of "Equip &lt;Subtype&gt;
{cost}" (including lowercase qualifier variants -- "Equip commander",
"Equip planeswalker", Mjölnir's own "Equip worthy") now correctly get
`keyword: 'equip'`; the 0 false positives on the token-creation
population were explicitly checked, not assumed.

**#24 RESOLVED.** `_target_scope` now also detects card-name-as-OBJECT
self-reference, not just subject-position. Narrowed to two verified-safe
shapes only, after finding TWO real false-positive risks in the naive
"clause ends with own name" version: "search your library for a card
named &lt;X&gt;" (43 corpus instances -- a DIFFERENT card copy being
searched for, not the source itself) and "where X is the number of
counters on &lt;X&gt;" (4 instances -- the self-reference is inside a
VALUE's count-characteristic, not the clause's own primary target: The
Eternity Elevator, Wilfred Mott, Vulshok Factory, Instrument of the
Bards). Both are excluded by construction (a `named <cn>` guard and a
`where`/`equal to` guard respectively), leaving 142 genuine instances
fixed (87 "Exile &lt;CardName&gt;", 55 "put ... counter(s) on
&lt;CardName&gt;").

**Verification for all three, run together:** all 6 gold validators
unchanged at documented baseline, 0 crashes / 101,709 clauses, both
`--gold` positive controls clean (A1-A6, B1-B3), A1/A2/B1-B3 unchanged,
A3=28/A4=24/A5=44/A6=371 unchanged (none of the three fixes touch those
populations). 175 cards changed in the snapshot diff (more than the 142
directly-fixed clauses -- traced to multiple fixed clauses per card plus
a few cards where `structural_linker`'s registry now resolves an
anaphoric reference to a newly-recognized SELF entity it couldn't before;
every sampled instance checked by hand was a genuine improvement, not a
side-effect regression). UNCLASSIFIED dropped 1.6%->1.5% (1,689->1,493
clauses). Snapshot regenerated and re-verified clean.

### Third batch (records 150-209), Phase 5 hand-grading -- several new confirmed patterns

**Running total: 210/400 graded, 155/210 correct (73.8%, 95% CI
[67.5%, 79.3%]) -- consistent with the first-50 (78.0%) and first-150
(73.3%) reads, not swinging.** Ten new failures, several root-caused
against actual source, not just inferred from behavior.

**#28 CONFIRMED -- zone regex fails on plural zone nouns.**
`_ZONE_MAP`'s patterns (`\bgraveyard\b`, `\blibrary\b`, `\bhand\b`) require
a word boundary immediately after the singular noun -- "graveyards"
(Crook of Condemnation's `'Exile all graveyards'`) fails to match at all,
since `s` is a word character and blocks the boundary. Verified `\blibrary\b`
doesn't match "libraries" and `\bhand\b` doesn't match "hands" either, so
this isn't graveyard-specific. Distinct from #21 (the "library and/or
graveyard" single-value bug) -- this is a total match failure on plurals,
not a first-match-wins ordering issue.

**#29 CONFIRMED, and RECURRING (4 instances) -- the "this X" SELF check
fires on incidental mentions, not just the clause's real subject.**
`_target_scope`'s bare `\bthis ([a-z]+)\b` match doesn't verify the
matched phrase is actually describing the clause's primary object, only
that it appears somewhere in the text. Four distinct sub-shapes hit
this, all through different mechanisms:
  - Eternal Scourge: `'... becomes the target of a spell ... an opponent
    controls'` -- the word "target" already inside the BECOMES_TARGET
    idiom fires a fresh (wrong) TARGET/PLAYER read on top of the correct
    `event: BECOMES_TARGET`.
  - Caretaker's Talent: `'This ability triggers only once each turn'` --
    "this ability" isn't a game object at all, but still matches the
    generic `this X` shape and returns SELF. (Also ties to the existing
    documented repeat-limit-restriction vocabulary gap -- the schema may
    have no correct tag at all here, same as a plain "Draw a card".)
  - Sphinx's Insight: `'If you cast this spell during your main phase,
    you gain 2 life'` -- "this spell" is inside the CONDITION clause,
    not the effect clause ("you gain 2 life", which per established
    precedent -- Black Market Connections' "You lose 2 life" -- should
    carry no target_scope at all).
  - Ethereal Forager: `'return an instant or sorcery card exiled with
    this creature to its owner's hand'` -- "this creature" is a
    LOCATIONAL modifier ("exiled with X"), not the object being
    returned. Worse here: the false SELF match also SUPPRESSES
    `target_type` extraction entirely (target_type is deliberately never
    computed when scope==SELF), so the correct `target_type: CARD` is
    lost as a side effect, not just a wrong scope value.
  All four share one fix shape: the "this X" check needs to confirm the
  matched phrase is the clause's actual grammatical subject/object, not
  merely present somewhere in the text.

**#30 CONFIRMED, and RECURRING (2 instances) -- VALUE-computation tail
phrases leak into restriction/target_scope the same way "where X is" was
already special-cased to NOT leak.** `_restriction`'s "your" possessive
fallback and `_target_scope`'s "creatures/permanents you control" -> ALL
rule are both already excluded from "where X is..." tails (built earlier
this session for a different case), but not from other value-expression
shapes:
  - Evangel of Heliod: `'equal to your devotion to white'` --
    `restriction: YOU` fires on the VALUE-tail's own possessive, not a
    restriction on the actual created tokens' controller. Harmless here
    (the tokens ARE under your control anyway) but the tag's stated
    reason is wrong, and won't always be harmless.
  - Robobrain War Mind: `'equal to the number of artifact creatures you
    control'` -- same VALUE-tail leak, this time into BOTH
    `target_scope: ALL` and `restriction: YOU` simultaneously (the
    latter happens to be the right answer here too, for the wrong
    reason).
  Same fix shape as the existing "where X is" exclusion, generalized to
  "equal to"/"number of" value-expression tails.

**Three separate `numeral_extractor` gaps, each narrow and specific:**
  - **"that many &lt;noun&gt;" only handles the "+1/+1 counters" idiom.**
    Rapacious One's `'create that many 0/1 Eldrazi Spawn tokens'` gets no
    count value at all -- the anaphoric-quantity regex was never
    generalized past counters to plain token counts.
  - **Leading "at least N" isn't recognized, only trailing "N or more."**
    Locthwain Paladin's `'at least three black mana'` gets
    `bound: EXACT` instead of `AT_LEAST` -- `_local_bound` checks a
    trailing window ("or more"/"or greater") but has no matching check
    for the equivalent leading phrase, an asymmetric gap for a common
    Adamant/Ferocious/threshold idiom.
  - **"a number of X counters equal to Y" loses the count.** Reverent
    Hunter's `'put a number of +1/+1 counters on it equal to your
    devotion to green'` gets `power_delta`/`toughness_delta` (the shape
    of exactly one counter) but no `counter_count` VAR value -- the
    quantifier-adjacency regex requires "a|an|X|that many|NUM" to sit
    immediately before "+1/+1 counters"; the extra words ("a NUMBER OF")
    break that adjacency and the whole quantity is silently dropped.
    Contrast with Locthwain Paladin's plain `'a +1/+1 counter'`, which
    correctly gets `counter_count: 1`.

**#31 CONFIRMED -- zone extraction can pick the semantically WRONG zone,
not just miss a second one.** Zero Point Ballad: `'return a creature
card put into a graveyard this way to the battlefield under your
control'` -- a reanimation effect whose real destination is
BATTLEFIELD, but `zone: GRAVEYARD` wins because `_ZONE_MAP` is a FIXED
list checked in order (library, graveyard, hand, battlefield, command)
and returns the first match anywhere in the text, with no attempt to
identify which zone word is grammatically the clause's actual
destination versus an incidental qualifier ("a graveyard" here just
identifies WHICH card, via a restrictive clause). Likely affects any
clause mentioning two zones where the LATER one is the real target --
common in reanimation-effect templating. Sharpens #21 (which found the
missing-second-zone symptom) with the actual failure mode: it's not
just "can't hold two values," it can affirmatively pick the wrong one.

**Smaller, single-instance items:** `distributive: True` firing on
"Choose ONE of them" (Strongbox Raider) despite the clause's own text
explicitly asserting a singular selection -- `structural_linker`'s
plural-antecedent propagation checks the ANTECEDENT's plurality but not
whether the CURRENT clause's own verb contradicts it; "Champion an
Elemental" (Nova Chaser) is a real MTG keyword ability missing from
`_LOCAL_KEYWORD_NAMES`, same class as the Rebound/Retrace/Populate batch
added earlier this session, just missed at the time; `target_type: CARD`
possibly missing on bare "cards" with no type-adjective (Witch-king, Sky
Scourge) -- lower confidence, no gold precedent either way, may be
deliberate scope rather than an omission.

**Also reconfirmed, not new:** "if they don't" (Covenant of Minds) falls
through to `GAME_STATE` the same way "if you don't" does (Vaan, Street
Thief, from the first batch) -- same root cause
(`tag_extractor.py:523`'s exact-phrase-only special case), now confirmed
with a second pronoun, not just "you".

### Tier-D corpus sweep completed (6,000 units, mistral-small3.2:24b, prompts v3)

**Headline numbers:** 6,000 units swept, 0 parse failures, 112
equiv-suppressed, 10,694 raw disagreements before clustering. 24 clusters
survived the 0.70 directional-reliability floor (see
`validate_corpus_llmoracle.py`'s own docstring for what that floor means);
everything below it is counted in a "SUPPRESSED" table rather than
silently dropped (the biggest suppressed populations: 24,735
`target_type`/pipeline_missing, 19,661 `target_scope`/pipeline_missing,
6,629 `type`/`type` mismatches, 6,394 `restriction`/oracle_missing).

**Critical methodological finding, more important than any single
cluster: passing the directional trust-gate is NOT enough to trust a
cluster's rank -- every cluster still needs a raw-example read before
acting on it.** Checked the top three ranked clusters by pulling actual
cached oracle responses (not just the aggregated stat), and none of them
turned out to be a straightforward "the pipeline is wrong" case:

1. **#1 ranked cluster (score 26001, 7,763 clauses, 348 templates,
   `target_scope: SELF -> None`, "oracle_missing")** -- confirmed via
   direct inspection to be an ORACLE limitation, not a pipeline defect.
   On plain `'When this creature enters'`, the oracle consistently
   returns `{'type': 'TRIGGER', 'tags': {'event': 'ETB'}}` -- it correctly
   identifies the trigger and event, then simply never emits
   `target_scope` alongside `event` on TRIGGER clauses, even though it
   unambiguously recognizes "this creature" as the subject. This is a
   systematic prompt-following gap in the oracle (the closed-set prompt
   emphasizes target_scope mainly through ACTION/STATIC examples), not
   evidence the pipeline's SELF tag is wrong. The pipeline is correct
   here.

2. **#2 ranked cluster (score 5595, 1,109 clauses, `restriction: None ->
   YOU`, "pipeline_missing", cluster-only)** -- checked 40 raw responses
   on "Equipped creature gets +N/+N"/"Enchanted creature gets +N/+N"
   clauses. The oracle's own output is internally inconsistent and
   partly WRONG on its own terms: it tags `target_scope: ALL` on these
   (rules-nonsensical -- "equipped creature" is one fixed, specific
   object, never a mass/blanket effect) alongside the disputed
   `restriction: YOU` (also unverifiable from the text: an equipped
   creature is not necessarily "yours" just because the equipment is,
   since equipment attachment survives a control change). **This is
   actually a valuable CONVERGENT finding, not a wash**: it independently
   confirms, via a completely different method, the exact same
   conclusion Phase 5's hand-grading reached earlier this session on
   records 2/28/101 (Silver-Inlaid Dagger, Mask of Griselbrand, See
   Red) -- the schema genuinely has no clean `target_scope` value for
   "the object an Aura/Equipment happens to be attached to" (not SELF,
   not TARGET, not ALL, not NONE, not EACH_*). Both a human reading gold
   precedent and an LLM guessing from the closed set independently hit
   the identical wall. This is strong evidence it's a real vocabulary
   gap worth a deliberate schema decision (Phase 4/discovery territory,
   needs sign-off same as `compound_target_type` did), not a defect in
   either system.

3. **#3 ranked cluster (score 2810, 943 clauses, 122 templates,
   `condition_kind: GAME_STATE -> PRIOR_ACTION_SUCCEEDED`)** -- checked 9
   raw responses, all on "if this spell/creature was kicked" phrasing.
   **A genuine, unresolved judgment call, not a bug either way.** The
   oracle confidently and consistently says PRIOR_ACTION_SUCCEEDED, but
   `condition_kind`'s own definition ties PRIOR_ACTION_SUCCEEDED
   specifically to an ANAPHORIC reference back to an immediately
   preceding "you may ..." clause (`tag_extractor.py:523-527`'s own
   comment: "'if you DO' always references back to the immediately
   preceding action -- that's what makes it PRIOR_ACTION_SUCCEEDED
   rather than GAME_STATE"). "Was kicked" checks an intrinsic property
   of the spell/permanent's own casting, not a reference to a preceding
   clause's optional action -- structurally closer to "if your life
   total is less than starting life total" (GAME_STATE, confirmed
   correct in this session's Phase 5 grading, Shadow of Mortality) than
   to "if you do". This reasoning matches this session's OWN Phase 5
   grade on the identical shape (Urborg Emissary, Crossover
   Collaboration, both graded GAME_STATE and correct on this reasoning).
   Leaving this OPEN rather than either fixing or dismissing -- worth a
   deliberate ruling, not a unilateral call either direction.

**The practical upshot:** the sweep's clustering and directional gating
work as designed (they successfully surfaced high-signal candidates
instead of 10,694 unreadable individual disagreements), but the
FINAL judgment on any cluster still requires reading actual raw
responses, exactly the same discipline this project has needed
everywhere else. Not yet checked: clusters #4 through #24 (`target_type
oracle_missing`, `restriction_kind pipeline_missing None->ONLY`, `zone
pipeline_missing None->BATTLEFIELD`, `excludes oracle_missing`, and
several `target_scope`/`target_type` value-mismatch clusters) -- next
session should read raw examples from those before treating any of them
as findings, same as the top three.

**Smaller, single-instance findings, not yet elevated:** a spurious
duplicate `counter_count` value with a nonsensical `binding: 'COST'` on a
card with no cost-X variable at all (Custodi Soulbinders); a compound
two-effect ACTION ("draw a card AND lose 1 life") that only produced ONE
value record, silently dropping the second effect (Shanid, Sleepers'
Scourge); a `resolved_reference` pointing at the wrong antecedent -- the
EFFECT clause instead of the COST clause it actually describes (Shilgengar,
Sire of Famine); a keyword-cost clause typed COST (matching the
KEYWORD-segment convention correctly) but missing `cost_components`,
unlike Flashback's identical treatment (Urborg Emissary's Kicker line);
`target_type: CARD` under-specified instead of compounding with the
stated creature/planeswalker type across THREE instances (Yawgmoth's
Vile Offering, Sarkhan Unbroken, No One Left Behind) -- likely the same
`compound_target_type` policy not being applied to graveyard/library
search results specifically; and Herald of Secret Streams double-failing
both the same-clause-pronoun bug (#15, a 4th instance: "them" bound to
"creatures you control" in the same clause) AND emitting spurious
`power_delta`/`toughness_delta` values lifted from the DESCRIPTIVE
qualifier "with +1/+1 counters on them" (identifying which creatures the
restriction applies to) as if the clause were granting a stat buff, which
it isn't.

### Group A fixes landed -- #28, #31, and a previously-unreachable EXILE zone value

**#28 RESOLVED.** `_ZONE_MAP`'s regexes now tolerate plurals
(`graveyards?`, `hands?`, `librar(?:y|ies)`, `battlefields?`, `command
zones?`) instead of matching only the exact singular noun.

**#31 RESOLVED.** Added `_ZONE_DESTINATION`, checked before the old
fixed-order fallback scan: it looks for a zone word introduced by a
`to`/`onto`/`into` preposition and, when more than one such match exists
in the same clause, takes the LAST one -- an earlier "into X" is often
part of a restrictive relative clause describing the object's own
history ("a creature card put INTO A GRAVEYARD this way"), while the
clause's own destination ("to the BATTLEFIELD") sits at the main verb,
later in the sentence. Falls back to the original first-match-anywhere
scan when no destination preposition is present (plain "in your
graveyard" zone-membership clauses are unaffected).

**New, unrelated to Phase 5 grading: `zone: EXILE` was declared
vocabulary (`clause_vocabulary.py`) but had NO entry in `_ZONE_MAP` at
all -- completely unreachable.** Found while touching this code, not
from a graded record. Added a narrow pattern restricted to `from
exile`/`in exile`/`to exile`/`into exile`/`onto exile` (confirmed via
corpus grep these are the ONLY real-text shapes the zone-noun "exile"
appears in, 187+89 instances) rather than a bare `\bexile\b`, which
would have catastrophically false-positived on the vastly more common
ACTION verb ("Exile target creature").

**One gold entry updated as part of this fix, not a new annotation
decision:** Inscription of Insight's "Return up to two target creatures
to their owners' hands" had no `zone` tag in gold, with no annotator
note explaining why -- almost certainly an accidental artifact of the
old singular-only regex (gold was authored by matching whatever the code
produced) rather than a deliberate call. `zone` has no owner sub-field
by design already (documented gap), so "hands" being plural because of
multiple possible owners doesn't change that the zone TYPE is HAND.
Updated gold to `zone: HAND`, re-verified 135/148 (91.2%) unchanged.

**Verified:** all 6 gold validators at documented baseline
(clause_splitter F1 1.000, numeral_extractor 100%, type_classifier
99.3%, tag_extractor 91.2%, structural_linker 96.6%, gold schema 0
problems), 0 crashes / 101,709 clauses, A1 PASS, A2 PASS, A3=28, A4=24,
A5=44, A6=371 sigs/731 clauses (all unchanged), B1/B2/B3 PASS. Corpus-wide
zone distribution shifted as expected on an 8,000-card sample: GRAVEYARD
752->450 (mis-attributed reanimation/return effects corrected away),
BATTLEFIELD 334->550 and HAND 663->849 (recovered destinations),
LIBRARY 877->834, EXILE 0->15 (newly reachable). 1,755 cards changed in
the snapshot diff; spot-checked several (Greasefang Okiba Boss, Puppeteer
Clique, Dragon Fangs, Road of Return) and all matched the intended fix
classes exactly. Snapshot regenerated and re-verified clean.

### Group B fixes landed -- numeral_extractor bound/count gaps

**Leading "at least N" RESOLVED.** `_local_bound` now checks a 15-char
window before the number for "at least", symmetric with the existing
trailing "N or more/greater" check. Widened the existing "up to" window
from 10 to 15 chars at the same time (headroom for "at least", no
observed effect on "up to" itself).

**"that many &lt;noun&gt;" generalized past the counters-only idiom
RESOLVED.** Added a standalone rule (after the counter-specific loop, so
it only catches what that loop's own "that many ... counters" case
doesn't) emitting a plain `COUNT` value with `expr_span: 'that many'`
for any leftover bare "that many" -- Rapacious One's "create THAT MANY
0/1 Eldrazi Spawn tokens" now gets a count value instead of none at all.

**"a number of X counters equal to Y" RESOLVED.** Added `'a number of'`
as an explicit quantifier alternative in the counter regex (checked
before the bare `'a'` alternative it previously fell through past,
since "a" alone left "number of" unconsumed and broke the required
adjacency to the P/T pattern). When matched, captures the trailing
"equal to"/"for each" expression as the count's `expr_span` instead of
assuming a literal 1 -- Reverent Hunter's "put a NUMBER OF +1/+1
counters on it EQUAL TO your devotion to green" now gets
`counter_count: COUNT(equal to your devotion to green)` instead of a
misleading `power_delta/toughness_delta: 1`.

**Noted, not fixed:** Benevolent Hydra's "that many PLUS ONE +1/+1
counters" is a pre-existing, unrelated defect this pass's spot-check
surfaced -- "one" immediately before "+1/+1 counters" matches the
counter-loop as a literal-1 quantity, and the clause's FIRST "+1/+1
counters" occurrence (in the condition, "one or more...") never matches
the counter loop at all (no adjacent quantifier) so its own "+1/+1"
falls through to the generic bare-delta rule, producing a spurious
`power_delta`/`toughness_delta: 1` pair alongside the real
`counter_count` values. Confirmed via git-stash this exact
power_delta/toughness_delta noise predates this session's changes; this
pass's "that many" fix only ADDED the correct `counter_count: COUNT('that
many')` value on top of it, a net improvement, not a regression. The
"X plus one" arithmetic-modifier idiom itself is untouched -- no fix
attempted here.

**Verified:** all 6 gold validators at documented baseline (same numbers
as Group A), 0 crashes / 101,709 clauses, A1-A6/B1-B3 unchanged. 8,000-card
value-count sample: total values 11,391->11,437 (+46), with the expected
signature -- `power_delta`/`toughness_delta` LITERAL pairs 1,253->1,241
each (-12, reclassified away from the "a number of counters" fix),
`COUNT/counter_count` 109->127 (+18, same fix), `COUNT/count` 318->370
(+52, the "that many" generalization). 396 cards changed in the snapshot
diff; spot-checked several (Lattice Library, Heartwarming Redemption,
Benevolent Hydra) against the intended fix classes. Snapshot regenerated
and re-verified clean.

### Group C fixes landed -- #29 and #30, the "this X"/VALUE-tail false-positive family

**#29 RESOLVED (all 4 originally-graded sub-shapes, plus 3 more found by
re-checking the fix's own blast radius before committing):**
- Bare `target` word inside the `becomes the target of` idiom (Eternal
  Scourge) -- excluded; falls through correctly to the real SELF match
  on "this creature" instead.
- `this ability` (Caretaker's Talent) -- added `'ability'` to the
  excluded-noun tuple. Uncovered a SECOND bug removing the false SELF:
  the clause also contains "each turn", which then wrongly fired the
  mass-effect ALL rule (a temporal-frequency idiom, not a target scope)
  -- added `\beach turn\b` to the existing "for each"/"each of them"
  exclusion in the same rule.
- `cast this X` inside an embedded condition (Sphinx's Insight, gold-
  confirmed via Jeska's Will's identical "cast this spell" idiom) --
  excluded from the SELF match. The clause's `restriction: YOU` leak
  (from "during YOUR main phase", a different rule) needed a separate
  fix: extended the existing "your (next) turn" strip in `_restriction`
  to also strip "your ... phase".
- `with this X` as a locational modifier (Ethereal Forager: "exiled WITH
  THIS CREATURE") -- excluded; recovers the correct `target_type: CARD`
  that the false SELF match had been suppressing as a side effect.

  **Two more instances of the same family, found by grepping the corpus
  for the same trigger phrases before considering the fix done** (not
  from Phase 5 grading -- a deliberate check of the fix's own blast
  radius): `this spell's <cost noun> was paid` (Cinder Strike) and `this
  spell was cast/kicked` (Beast Mode, gold-confirmed empty via
  Inscription of Insight's "if this spell was kicked") are the same
  casting-condition idiom in passive/possessive word order, not covered
  by the `cast this X` exclusion. Deliberately narrower than excluding
  the word "spell" outright -- 67 corpus instances use "this spell" as
  the genuine direct object of an action verb ("copy this spell", "exile
  this spell") and must keep resolving to SELF; only excluded the two
  passive/possessive shapes. Also added `'combat'` to the excluded-noun
  tuple (False Orders, Winter's Chill: "...this combat" is a temporal
  reference like "this turn", not an object).

**#30 RESOLVED (2 instances).** VALUE-computation tails ("equal to the
number of artifact creatures you control", Robobrain War Mind; "equal to
your devotion to white", Evangel of Heliod) were leaking into
`target_scope`/`restriction` the same way "where X is" was already
excluded for a different case. Fixed narrowly: `target_scope`'s
"creatures/permanents you control" -> ALL rule and `_restriction`'s
"you control" rule are now excluded when immediately preceded by "number
of" within 20 chars; `_restriction`'s broad "your" fallback is excluded
when preceded by "equal to" within 20 chars. Deliberately NOT a blanket
"strip everything after equal to" rule -- that would have also eaten
Combo Attack's gold-confirmed `target_scope: TARGET` from "equal to
their power **to target creature**", where "target" is a second, genuine
reference sitting after the value expression, not part of it.

**New residual found while verifying, NOT fixed (logged, not chased):**
Winter's Chill's "prevent all combat damage...dealt by THAT CREATURE
this combat" previously resolved to the (wrong) `target_scope: SELF`
that this pass fixed, but now falls through to ALSO-wrong
`target_scope: ALL` -- "all" modifies "combat damage" here ("prevent ALL
[the] damage"), not a mass-effect creature scope; the real subject is
the anaphoric "that creature" (singular). This was already broken before
this session (previously masked by the higher-precedence SELF false
positive winning first) -- this pass's fix unmasked it rather than
introduced it. Confirmed via corpus scan this affects a small number of
"prevent all ... damage that would be dealt ... by that creature" shaped
clauses; not fixed here since it's a distinct false-positive class (bare
"all" matching a damage-quantity phrase, not a creature-scope phrase)
from what #29/#30 were about.

**Verified:** all 6 gold validators at documented baseline (same numbers
as Groups A/B), 0 crashes / 101,709 clauses, A1 PASS, A2 PASS, A3=28,
A4=24, A6=371 sigs/731 clauses (all unchanged), B1/B2/B3 PASS. **A5
improved 44->32** (12 fewer `target_type`-with-`target_scope=SELF`
findings, a direct consequence of removing the false SELF matches;
verified via git-stash diff that Steer Clear and 11 others dropped out
for exactly the "cast this spell"/"this spell's"/"this spell was"
reasons this pass fixed, not a masking side effect). 8,000-card tag
sample: `restriction: YOU` 4,311->4,224 (-87), `target_scope: SELF`
3,918->3,631 (-287), `target_scope: TARGET` 3,425->3,401 (-24, the
`becomes the target of` fix), `restriction: OPPONENT` 542->547 (+5,
recovered now that the false TARGET/PLAYER read no longer wins first on
Eternal Scourge's shape). 1,743 cards changed in the snapshot diff;
spot-checked several (Pteramander, Marang River Prowler, Thunderherd
Migration, Mind Extraction) against the intended fix classes. Snapshot
regenerated and re-verified clean.

### Group D fixes landed -- distributive guard, missing "Champion" keyword

**Distributive-on-singular-selection RESOLVED.** `structural_linker`'s
plural-antecedent propagation now skips any clause whose own text
contains "choose one" (`_SINGULAR_SELECTION`), regardless of how plural
or how long the reference chain off its antecedent is -- Strongbox
Raider's "Choose one of them" no longer gets `distributive: True` just
because its antecedent ("the top two cards") is plural.

**New residual found while verifying, NOT fixed (logged, not chased):**
the THIRD clause in the same chain -- "you may play that card" -- still
gets `distributive: True`, and this was ALREADY true before this fix
(confirmed via git-stash), not introduced by it. "That card" is
anaphoric to the single card "Choose one of them" already resolved to,
so distributive is wrong there too, but fixing it needs the chain to
propagate a "this antecedent was singularized by an intervening choose-
one clause" fact forward to later chain members -- a bigger structural
change than the narrow per-clause text check this pass made. Confirmed
via corpus spot-check (Party Thrasher, Tectonic Giant) this is the same
shape, not a one-off.

**Missing keyword ability "Champion" RESOLVED.** Added to
`_KEYWORD_PREFIX_SWALLOW` (not `_LOCAL_KEYWORD_NAMES`, since "Champion
an Elemental"/"Champion a Vampire"/... takes an open-ended creature-type
parameter, the same shape as `protection from <color>` already handles)
-- Nova Chaser's "Champion an Elemental" now gets `keyword: 'champion'`
instead of self-flagged UNCLASSIFIED.

**Verified:** all 6 gold validators at documented baseline (same numbers
as Groups A/B/C), 0 crashes / 101,709 clauses, A1-A6/B1-B3 unchanged from
Group C's post-fix numbers (A3=28, A4=24, A5=32, A6=371). 25 cards
changed in the snapshot diff; spot-checked several (Party Thrasher,
Tectonic Giant, Nova Chaser) against the intended fix classes. Snapshot
regenerated and re-verified clean.

### Session summary -- four fix groups landed, ~15 confirmed findings resolved

Phase 5 hand-grading (records 0-209, 210/400 graded, last read 73.8%
correct) surfaced a cluster of generalizable bugs, all now fixed and
verified: #28 (plural zone regex), #29 (4+3 "this X"/word-shape false
positives), #30 (2 VALUE-tail leaks), #31 (zone destination priority),
a previously-unreachable `zone: EXILE` value, three `numeral_extractor`
gaps (leading "at least N", generalized "that many", "a number of X
counters equal to Y"), a spurious `distributive` propagation, and a
missing keyword ("Champion"). Each group was fixed, verified against all
6 gold validators + 0-crash corpus sweep + A1-A6/B1-B3 + a corpus-wide
before/after distribution sanity check + spot-checked snapshot diff
examples, then committed separately (4 commits). The Tier-D LLM-oracle
sweep (6,000 units) also completed this session and had its top 3
clusters read against raw responses -- see the "Tier-D corpus sweep
completed" section above; clusters #4-24 remain unchecked.

**Not yet re-run since these fixes landed:** Phase 5 hand-grading's
accuracy estimate (73.8% as of record 209) predates all four fix groups
-- the true current accuracy is very likely higher now that #28-#31 are
fixed, but this hasn't been re-measured. Re-running
`sample_accuracy_audit.py --score` won't reflect it either, since the
already-graded records' `grade` fields are frozen at grading time, not
re-evaluated against the fixed pipeline. A fresh random sample (or
re-running the pipeline over the already-graded 210 clauses and checking
how many of the specific documented failures are now fixed) would be
needed to get an updated number.

### Post-fix re-verification: accuracy 73.8% -> 81.0%

Re-ran the pipeline over all 210 already-graded Phase 5 records
(`sample_accuracy_context.json` supplies the full oracle_text per
record, matched to `sample_accuracy_400.jsonl` by index). Comparing new
vs. old `pipeline_tags`/`pipeline_values` (normalized to strip
None-valued keys first -- numeral_extractor's value dicts always include
every key, but the recorded old values had absent keys instead of
explicit nulls, which produced dozens of false "changed" hits before
normalizing) found **22 records whose pipeline output genuinely
changed**, out of 210.

Each of the 22 was individually re-assessed against its ORIGINAL grade's
documented defect (not re-graded from scratch -- the question was
specifically "is the defect this grade already found now fixed"):
- **15 flipped from incorrect to correct**: 50 (Equip Knight {1}), 130
  (Urgoros type misclassification), 135 (Rite of Renewal self-reference),
  151/155/156/167/168/171/187/191/195/203/208/209 (this session's own
  Phase 5 findings -- every single one of the 13 records this session's
  own grading confirmed as a bug is now fixed, cross-checked here as a
  build-vs-grade consistency check, not just asserted).
- **5 partially improved, still incorrect** (46, 64, 79, 141, 169): each
  had MULTIPLE documented defects; this session's fixes resolved SOME
  but not all. E.g. idx169 (Robobrain War Mind) had target_scope/
  restriction/target_type all wrong -- target_scope and restriction are
  now fixed, but target_type=['CREATURE','ARTIFACT'] is still wrong
  because `_target_type` was never given the same "number of X you
  control" VALUE-tail exclusion `_target_scope`/`_restriction` got in
  the #30 fix. Each record's `grade` fields were updated to reflect only
  the REMAINING issue, not marked correct.
- **2 already correct, incidentally more complete** (20, 132) -- no
  verdict change, `pipeline_tags`/`values` refreshed to current output.

`sample_accuracy_400.jsonl`'s `grade` fields for all 22 were updated in
place (not just this file) so `sample_accuracy_audit.py --score` reflects
current reality going forward -- each note has the original finding
preserved plus a "RE-VERIFIED 2026-07-28" appendix, not overwritten.

**Result: 170/210 = 81.0% (95% CI [75.1%, 85.7%])**, up from 155/210 =
73.8% (95% CI [67.5%, 79.3%]) before this session's fix groups. The CIs
still overlap somewhat (not yet a fully separated result at this sample
size), but the point estimate moved a full 7 points. Of the 15 findings
from this session's OWN grading batch (records 150-209), 12 verified as
fully fixed when re-run through the real pipeline (151, 155, 156, 167,
168, 171, 187, 191, 195, 203, 208, 209), 1 partially fixed (169 --
target_scope/restriction fixed, target_type residual as documented
above), and 2 were never in scope for these fix groups (159 -- the "if
X don't" condition_kind idiom; 173 -- bare-"cards" target_type, moderate
confidence). The remaining 3 flips (50, 130, 135) were pre-existing
findings from an earlier part of this multi-session effort (the
type_classifier/`_EQUIP_SUBTYPE_LINE`/card-name-as-object fixes),
confirmed here as a side effect of the same re-run, not new work.

### Phase 5 COMPLETE: all 400 records graded, final 73.8% -> 83.0%

Finished hand-grading records 210-399 (190 records, three batches),
completing the full 400-record random sample. Final result:
**332/400 = 83.0% (95% CI [79.0%, 86.4%])**, up from the pre-fix-group
73.8%. All records were re-graded against CURRENT (post-fix-group)
pipeline output -- `pipeline_tags`/`pipeline_values` for 210-399 were
refreshed via a fresh `process_card` pass before grading (9 of 190
changed vs. the original sweep-time capture; none of them were graded
before, so no re-verification bookkeeping was needed there, unlike
0-209).

**This final push surfaced several NEW high-value findings beyond the
four fix groups already landed, none yet fixed:**

**Comma-name self-reference bug (CONFIRMED, 2 corpus instances found:
Kumena Tyrant of Orazca, Marath Will of the Wild).** Any card whose
LEGAL NAME contains a comma ("Name, Title") but whose oracle text
self-references by the shortened form (MTG's own mandatory templating
convention) fails every self-reference check in `tag_extractor.py` --
the card-name-as-subject/object SELF detection requires an exact prefix
match against the FULL `card_name` string, and `clause_pipeline.py`'s
own name-masking only fires when the full name appears verbatim in the
oracle text, which it never does for these cards. Verified directly:
passing the short name manually produces the correct SELF tag; the
full legal name does not. **~2,632 of 29,601 corpus cards (~9%) have a
comma in their name** -- this plausibly affects every one of them
whenever their oracle text self-references by the short form, which is
a load-bearing MTG rule, not an edge case. Likely the single highest-
value unfixed finding from this whole session.

**The "this X" SELF-check and bare-"each" ALL-check blacklist approach
is structurally the wrong shape, not missing one more exclusion.**
Across this session's grading, SIX distinct non-object nouns needed
adding to the "this X" exclusion tuple one at a time (turn, way, phase,
ability, combat, and now **game**, found at idx376 -- "this game" in
Genesis Storm), and FIVE distinct shapes of bare "each" needed excluding
from the ALL-rule (each turn, each of their turns, "X are each Y",
"hexproof from each color", plus the ones already fixed). Every new
grading batch found at least one more. Recommend restructuring both as
ALLOWlists (only fire when the matched noun is a genuine game-object
class -- creature/artifact/permanent/card/spell/player/enchantment/
etc.) instead of continuing to patch a growing blacklist of temporal/
abstract/meta nouns that will never be exhaustively enumerated this way.

**VALUE-computation-tail leaks (#30's bug class) confirmed spreading
to `_zone`, not just `_target_scope`/`_restriction`.** Two fresh
instances found this batch: Doubtless One's "equal to the number of
Clerics ON THE BATTLEFIELD" (zone=BATTLEFIELD spuriously derived from
the VALUE tail) and Genesis Storm's "cast your commander FROM THE
COMMAND ZONE this game" (zone=COMMAND, same class). Also one instance
hitting the PRIMARY "this X" SELF check itself: Banner of Kinship's
"Creatures you control...get +1/+1 for each fellowship counter ON THIS
ARTIFACT" produces the badly wrong target_scope=SELF (should be ALL)
because "this artifact" in the VALUE tail matches the this-X rule
BEFORE the ALL-rule ever gets a chance to fire on "creatures you
control". #30's original fix only covered `_target_scope`'s ALL-rule
and two `_restriction` rules -- this gap spans at least 4 call sites now
(`_target_scope`'s SELF path, `_target_scope`'s ALL path, `_restriction`
x2, `_zone`), all with the same untreated root cause.

**`_infer_role` is scoped to the whole clause, not to each individual
number -- confirmed as a real, not just theoretical, source of wrong
values, twice.** Ranger of Eos's "up to TWO creature cards with mana
value 1 OR LESS" tags the count '2' as `mv_threshold` (should be
`count`) purely because "mana value" appears anywhere in the clause.
Worse, Gastal Thrillseeker's "deals 1 DAMAGE to target opponent and you
gain 1 LIFE" tags BOTH numbers `role=damage`, actively mislabeling the
life-gain value. `_infer_role`'s keyword-priority lookup runs once per
clause and is applied uniformly to every LITERAL match found, rather
than being scoped to each number's own local text window (the way the
already-existing #11 fix scoped `_infer_role` for the bare-number
fallback specifically, but the module's docstring already flagged "4
other call sites, each has a gold case relying on whole-clause scope" --
this generalizes that warning from theoretical to two confirmed corpus
bugs).

**`modality: MUST` is declared vocabulary with ZERO emissions across
the entire 101,709-clause corpus -- completely unreachable, same class
as the EXILE zone gap fixed earlier this session.** Jurin's "must be
blocked if able" is the concrete example; `_restriction_kind` only
recognizes "can't"/"cannot" and "only...can", nothing for "must".

**Smaller, single/double-instance findings, not chased further:**
"Enchanted X...it/its" same-clause self-reference (3 confirmed
instances: Encrust, Mesmerizing Dose, Clutch of Undeath -- same bug
class as the already-fixed card-name/target-X/this-X shapes, just for
the very common Aura "Enchanted creature" idiom, never covered); the
card-name-as-subject SELF check has no "X deals...to Y" agent-vs-patient
exclusion (Nine-Fingers Keene, parallel gap to the already-fixed generic
"this X" version); bare "other X" (plural) not recognized by `_excludes`
alongside "another X" (singular) (Kylox); compound "X and Y you control"
not matching the ALL-scope regex (Sorin, Vengeful Bloodlord) though a
DIFFERENT rule (`_BARE_PLURAL_MASS`) does handle some compound subjects
(Caterwauling Boggart); "more than N" not recognized by `_local_bound`
(Outland Colossus); "double the number of X counters" falling through
to a badly-wrong generic bare-P/T-delta match instead of any
SCALED/COUNT representation (Voracious Hydra); compound multi-target
clauses where a single `restriction` field can't represent two
differently-restricted targets (Skulduggery/Gurmag Rakshasa/Monoist
Circuit-Feeder's dual-verb shape RESOLVED 2026-07-29 by splitter fix,
see below; Fire and Brimstone/Chandra Pyromaster's elliptical
reused-verb shape still OPEN, needs cross-stage work, tracked
separately); "another" in `_excludes` likely misattributed on a
multi-target SPELL where it means inter-target distinctness rather than
self-exclusion (Incremental Growth); a 3rd confirmed instance of the
nested-quoted-granted-ability clause-splitting defect (Compulsory Rest,
already tracked); bare plural subject with no "all"/"each"/"you
control" qualifier not triggering ALL (The Second Doctor's "Players
have no maximum hand size"); a Class-card level-tier header ("Level 2")
getting a spurious `count` value from its own tier number.

**How to apply:** none of this session's newly-surfaced findings (as
opposed to the four already-fixed groups) have been fixed yet. Given
the volume, recommend prioritizing by scale when picking this back up:
the comma-name bug (~9% of the corpus) and the this-X/each blacklist
restructure (6+5 confirmed shapes and still growing) look like the
highest-leverage next targets, followed by the `_infer_role` per-number
scoping fix (confirmed wrong on two different role pairs already) and
extending #30's VALUE-tail exclusion to `_zone` and the this-X SELF
path. `sample_accuracy_400.jsonl` is now fully graded (400/400) with a
`grade.notes` rationale on every record -- read it directly for the
complete list of individually-flagged findings, this summary only
covers the ones judged generalizable enough to name here.

### Group E fix landed -- the comma-name self-reference bug

**RESOLVED (with a documented caveat).** Both of `tag_extractor.py`'s
card-name self-reference checks (`_target_scope`'s subject/object-
position checks, and `_add_anaphora`'s same-clause "it" exclusion) now
try the SHORT form (text before the first comma) as a fallback when the
full legal name doesn't match. Full name is tried FIRST and still wins
when it matches -- confirmed via corpus check that 66 cards genuinely
DO use their full comma name in oracle text (Gregor, Shrewd
Magistrate's "Whenever GREGOR, SHREWD MAGISTRATE deals combat damage"),
so this is a fallback, not a replacement. Cards with no comma in their
name are completely unaffected (same single-candidate path as before).

**Verified:** all 6 gold validators at documented baseline, 0 crashes /
101,709 clauses, A1/A2/A3/A4/A6/B1-B3 unchanged (A3=28, A4=24, A6=371).
**A5 ticked up 32->33** (Arwen, Mortal Queen) -- investigated, not a
regression: the new SELF match is CORRECT (a compound clause's second
half genuinely puts a counter on Arwen, referenced by short name), it
just collides with an unrelated target_type=CREATURE from the clause's
FIRST half (a different object, "that creature") -- the same
compound-multi-target-clause schema limitation already logged
repeatedly during Phase 5 grading (Fire and Brimstone, Chandra
Pyromaster, Skulduggery), not a new defect. 1,032 cards changed in the
snapshot diff, all comma-named; spot-checked several (Yorvo, Harald)
against the intended fix. One unrelated pre-existing bug noticed in
passing and confirmed via git-stash to predate this fix, NOT chased:
Yorvo's "put ANOTHER +1/+1 counter on Yorvo" gets `excludes: SELF` from
`_excludes`'s bare "another" match, but this "another" means "one more
of the same kind" (an adjective), not "a different X" (the exclusion
idiom) -- a real ambiguity in that rule, separate from anything this
group touched. Snapshot regenerated and re-verified clean.

### Group F fixes landed -- Enchanted-X, bare-each shapes, card-name+damage, one deliberately reverted

**RESOLVED:**
- **Enchanted-X same-clause self-reference** (Encrust, Mesmerizing Dose,
  Clutch of Undeath): `_add_anaphora` now recognizes "Enchanted X"
  (established at the start of the SAME clause) as a same-clause
  antecedent for a bare "it"/"its", parallel to the existing card-name/
  "target X"/"this X" exclusions.
- **Two more bare-"each" false-positive shapes**: "X's power and
  toughness ARE EACH equal to..." (140 corpus instances, all the
  identical characteristic-defining-ability shape -- Doubtless One,
  Eluge) and "each of (their/his/her/its) turns" (Valgavoth), both
  excluded from the ALL-rule alongside the already-fixed "each turn".
- **"Hexproof from X"** added to `_KEYWORD_PREFIX_SWALLOW`, same shape
  as "protection from X" immediately above it, just never given the
  same treatment (Breaker of Creation) -- was hitting the bare-"each"
  false positive on "each color" instead of being recognized as a
  keyword at all.
- **"this game"** added to the this-X SELF exclusion tuple (Genesis
  Storm's "copy it for each time...this GAME").
- **VALUE-tail leak into the PRIMARY this-X SELF check** (Banner of
  Kinship: "creatures you control...get +1/+1 for each fellowship
  counter ON THIS ARTIFACT" was resolving to the badly wrong SELF
  because this check runs before the ALL-rule) -- added a `for each/
  equal to/number of ... this X` exclusion, order-sensitive so a
  genuine subject stated first (Uthros Research Craft's "This Spacecraft
  gets +1/+0 for each artifact you control") is unaffected.
- **Card-name-as-subject "deals...to Y" agent-vs-patient gap -- RESOLVED
  BY RULING, not a bug.** Confirmed the parallel gap exists (Nine-Fingers
  Keene) but discovered mid-fix that gold ALREADY has a deliberate,
  differently-reasoned precedent for the TRIGGER case: Questing Beast's
  "Whenever Questing Beast deals combat damage to an opponent" is
  gold-confirmed `target_scope: SELF, restriction: OPPONENT`, apparently
  contradicting the "this creature deals...to Y" precedent this exclusion
  was modeled on. Tried adding the same exclusion to the TRIGGER branch;
  it flipped Questing Beast's gold match from correct to wrong, so
  reverted and left as an open question for a session-end ruling.
  **User ruled 2026-07-29: not a bug.** ACTION's `target_scope` names the
  AFFECTED OBJECT of an effect; TRIGGER's `target_scope` answers a
  different question -- the SOURCE OF THE TRIGGERING EVENT ("whose combat
  damage are we watching for"). The card is correctly SELF for the latter
  even though it's the agent, not the patient, of "deals damage". Fixed
  the ACTION path only (implicitly, by construction -- ACTION never had
  this problem) and **deliberately left the TRIGGER branch untouched** --
  Nine-Fingers Keene's `target_scope: SELF` is consistent with Questing
  Beast, not an inconsistency. See the updated comment at
  `tag_extractor.py`'s `_target_scope`, card-name-as-subject block.

**A comma-name matching subtlety found and fixed while implementing the
above** (not itself one of the newly-surfaced findings, but load-
bearing for Group E's own correctness): the short-name fallback must be
resolved ONCE as a true fallback (only tried when the full name doesn't
match at all), not looped independently alongside the full name --
looping both independently let the short-name candidate silently "win"
on text that actually used the FULL name, since a short name is always
trivially a prefix of the full name too. This broke the `<name>
deals...to` adjacency check specifically: matched against "gregor"
alone on Gregor, Shrewd Magistrate's full-name text, ", shrewd
magistrate" sits between the short name and "deals", so the exclusion
silently failed to fire. Caught by testing Gregor itself (a card
confirmed in Group E to genuinely use its full name), not assumed safe
from the passing test cases alone -- restructured to resolve the
subject-position candidate once via `next()`, keeping the object-
position checks (fullmatch/end-anchored, already immune to this
specific bug) as an independent loop.

**REVERTED, not landed -- extending #30's VALUE-tail exclusion to
`_zone`.** Doubtless One (zone=BATTLEFIELD from "equal to the number of
Clerics ON THE BATTLEFIELD") and Genesis Storm (zone=COMMAND from "for
each time you've cast...FROM THE COMMAND ZONE this game") both looked
like the same VALUE-tail leak already fixed for `_target_scope`/
`_restriction`. Implemented the same "strip equal to/for each/number
of...$ before the fallback scan" fix -- it broke Jeska's Will's gold-
confirmed, genuinely-wanted `zone: HAND` ("Add {R} FOR EACH card IN
TARGET OPPONENT'S HAND"), because Jeska's Will and Genesis Storm BOTH
use "for each", so the phrase alone doesn't distinguish "incidental
VALUE-tail zone" from "the zone this clause actually cares about".
Reverted rather than trade a confirmed regression for a partial fix --
Doubtless One and Genesis Storm's zone leaks remain open, needing a
sharper distinguishing rule from more examples before another attempt.

**Verified:** all 6 gold validators at documented baseline (135/148 tag_extractor,
same as before Group F -- confirmed the Questing Beast revert restored
the exact baseline via diff, not just the aggregate count), 0 crashes /
101,709 clauses, A1-A4/A6/B1-B3 unchanged. **A5 improved 33->26**
(Enchanted-X and VALUE-tail-into-SELF fixes removing more false
target_type-with-SELF co-occurrences). 507 cards changed in the
snapshot diff; spot-checked several (Waterknot, Lattice Library,
Ravenous Gigantotherium, Eluge) against the intended fix classes.
8,000-card sample: `refers_to_prior` 3,987->3,942 (-45), `target_scope:
SELF` 3,961->3,907 (-54), `target_scope: ALL` 1,141->1,112 (-29),
`keyword: hexproof` 29->30 (+1) -- all directionally consistent with
the fixes made. Snapshot regenerated and re-verified clean.

### Group G fixes landed -- modality:MUST reachable, bare "other X" excludes

**`modality: MUST` RESOLVED.** Was declared vocabulary with zero
emissions across the entire 101,709-clause corpus. Added detection for
"X must be blocked (this turn) (by Y) if able" -- checked all 38 corpus
instances of "must be &lt;verb&gt;ed", every single one is this exact
"must be blocked" shape, so scoped to that literal phrase rather than a
general "must be &lt;verb&gt;ed" pattern, which would also fire on "the
new target must be A PLAYER" (Reflecting Mirror) -- a targeting-
restriction description, not a MUST-attack/block effect. No companion
tag invented alongside modality=MUST (e.g. a restricted-action-style
field) since there's no established precedent for what should
accompany it and restriction_kind's own vocabulary is CANT|ONLY only,
not MUST -- deliberately left as just the one tag rather than guessing
a new combination.

**Bare "other X" (plural) excludes RESOLVED.** `_excludes` only
recognized singular "another X"; added plural "other creature(s)/
permanent(s)" (Kylox: "sacrifice any number of OTHER creatures").
Deliberately NOT a bare `\bother\b` match -- checked all 2,202 corpus
occurrences of the word "other" first: the overwhelming majority are
unrelated senses ("other creature TYPES", "other THAN", "other COSTS/
EFFECTS/ABILITIES", "other LANDS/COLORS") that a blanket match would
have false-positived on. Scoped narrowly to "other creature(s)/
permanent(s)", the exact noun classes this exclusion is already
documented as being for; checked all 317 corpus instances of that
narrower shape and confirmed every one is genuine self-exclusion, no
counterexample.

**Verified:** all 6 gold validators at documented baseline, 0 crashes /
101,709 clauses, A1-A4/A6/B1-B3 unchanged from Group F's post-fix
numbers (A3=28, A4=24, A5=26, A6=371). 300 cards changed in the
snapshot diff; spot-checked (The Foretold Soldier for MUST, several
"other creatures" cards for excludes) against the intended fix classes.
Snapshot regenerated and re-verified clean.

### Session status: fixing paused here, remaining findings handed off

This session's fix-groups (A through G, 7 commits) resolved every
finding judged low-risk enough to land without further design input:
all four originally-documented groups (#28-#31, numeral bound/count
gaps, distributive/Champion), the comma-name bug, Enchanted-X self-
reference, several bare-each/keyword-prefix gaps, and modality:MUST/
bare-other-X excludes. Two fixes were attempted and deliberately
REVERTED after concrete evidence of regression risk (the TRIGGER-side
card-name+"deals...to" exclusion, which conflicts with Questing Beast's
curated gold precedent with no annotator note to resolve which should
win; extending #30's VALUE-tail exclusion to `_zone`, which broke
Jeska's Will's gold-confirmed zone=HAND). Everything NOT landed --
`_infer_role`'s per-clause (not per-number) scoping, "double the number
of X counters", "more than N" bound, multi-target restriction
conflation (3+ instances), the "another"/excludes misattribution on
multi-target spells, the Level 2 header spurious count, bare plural
subject without an "all"/"each" qualifier, and the two reverted items
above -- needs either more examples to find a sharper rule, or a
deliberate ruling on a genuine precedent conflict, before it's safe to
land. Read this file's "Phase 5 COMPLETE" section for the original
catalogue and this file's Group E/F/G sections for what's since been
resolved vs. still open.

### Post-fix re-verification #2, and a regression caught before it shipped

Re-ran the same re-verification technique used after Groups A-D (refresh
`pipeline_tags`/`pipeline_values` via `process_card`, diff against
stored values, re-assess only genuinely-changed records) against Groups
E/F/G. 16 of 400 records changed. **This step caught a real regression
before it was committed**: Group F's Banner-of-Kinship fix (excluding
"this X" from the SELF check when preceded by a "for each/equal to/
number of" VALUE-tail) had regressed idx366 (Voracious Hydra, "Double
the number of +1/+1 counters on THIS CREATURE") from correct
(`target_scope: SELF`, its only flaw was an unrelated values bug) to
empty tags -- "this creature" there IS the genuine, sole subject (no
other subject exists in the clause), unlike Banner of Kinship where a
separate "creatures you control" subject was being shadowed. Narrowed
the exclusion to additionally require a genuine "creatures/permanents
you control" phrase to ALSO be present in the same clause -- re-tested
against Orchard Elemental (a DIFFERENT pre-existing, gold-tested
precedent for "this X"+"for each" co-occurring the OTHER order, already
correctly unaffected) and Voracious Hydra, both now correct, before
re-running the full validation suite and confirming 135/148 baseline
held. This is exactly the discipline this project has needed
everywhere else -- caught by testing the specific case, not assumed
safe from the cases already in front of me.

A5 moved 26->33 after the narrowing (re-verified: matches the
long-documented "equipped/enchanted creature attach-to-that-creature"
compound-clause class, e.g. "you may attach this Equipment to THAT
CREATURE" -- SELF is genuinely correct there and was being wrongly
suppressed by the too-broad version of the fix, not a new defect).

**Result: 343/400 = 85.8% (95% CI [82.0%, 88.8%])**, up from 332/400 =
83.0% after Groups A-D. 11 of the 16 changed records flipped fully
correct; 3 remain partially fixed (idx55's unrelated values bug, and
idx262/idx376's zone leaks -- both `_zone` VALUE-tail fix reverted per
above); idx65 was already correct and stayed correct with a refreshed
(still reasonable) `resolved_reference`.

`sample_accuracy_400.jsonl` and `corpus_snapshot.json` reflect this
narrowing fix; commit lands both together with the fix itself (the
Voracious Hydra narrowing was caught and corrected before the Group G
commit closed, so it ships as a follow-up to that commit rather than
amending it).

## Group H fix landed -- `_infer_role`'s per-number scoping, picked up after the session handoff

Resumed from the paused-session handoff (`llm-oracle-gate` memory,
"Session status: fixing paused here") by picking the highest-leverage
item off the remaining-findings list: `_infer_role`'s whole-clause (not
per-number) scoping in the bare-number LITERAL fallback -- confirmed
wrong twice in Phase 5 grading (idx304 Ranger of Eos, idx363 Gastal
Thrillseeker), and flagged as a systemic risk in the module's own
docstring.

**RESOLVED, three-iteration fix (each iteration caught by the standard
verification discipline before shipping, not assumed safe from the
`sample_accuracy_400.jsonl` cases alone):**

1. **First attempt**: narrowed the fallback's existing ±40-char
   `_infer_role` window (already windowed once, for issue #11) to ±20.
   Fixed both confirmed cases (Ranger of Eos's "up to TWO creature cards
   with mana value 1 or less" no longer tags the card-count 'two'
   mv_threshold; Gastal Thrillseeker's "deals 1 damage ... and you gain 1
   life" no longer tags both numbers 'damage'). Gold/corpus/crash-sweep
   all held at baseline -- but a full corpus-wide diff-and-classify sweep
   (not just spot-checking the two known cases) surfaced a 266-instance
   regression: "N or more &lt;adjective&gt; counters" (Vivisection
   Evangelist's poison-counter threshold, Voice of the Blessed's +1/+1-
   counter threshold) lost their `counter_count` role, because the gap
   from the number to the word "counters" is commonly ~17-25 chars --
   longer than the ±20 that safely excludes "mana value"/"damage" bleed,
   but the ORIGINAL ±40 always had room for it. A single window size
   cannot satisfy both constraints at once.
2. **Second attempt**: gave the `'counter'`/`'add'` checks the full,
   unwindowed clause text instead. Fixed the regression, but a repeat of
   the same corpus-wide sweep caught a NEW one at wider radius: an
   unrelated `'counter'` (or the substring `'counter'` inside
   `'countered'`) anywhere else in a longer clause now bled onto a bare
   number that has nothing to do with it -- Metamorphosis Fanatic's "up
   to ONE target creature card ... with a lifelink COUNTER on it" tagged
   the creature count `counter_count`; Psychic Rebuttal's "two or more
   instant and/or sorcery cards ... the spell COUNTERED this way"
   false-matched `'counter'` inside `'countered'` from clear across the
   clause -- the exact bug class this whole fix targets, reintroduced at
   an even wider (unbounded) radius.
3. **Landed**: gave `'counter'`/`'add'` their own window at exactly the
   ORIGINAL ±40 (the width already proven safe in production since issue
   #11), rather than either the new ±20 or the unbounded whole clause.
   `_infer_role` now takes an optional second `counter_window` param used
   only for those two checks; every other call site (CHARACTERISTIC,
   COUNT, VAR, SCALED) is unchanged, still whole-clause-scoped, per the
   module's existing documented reasoning for those sites.

**Verification**: all 6 gold validators at documented baseline (52/52
numeral_extractor, 135/148 tag_extractor unaffected, 147/148
type_classifier, 31/31 clause_splitter, 28/29 structural_linker, 0
gold-schema problems), 0 crashes / 101,709 clauses, A3=28/A4=24/A5=33/
A6=371 unchanged, B1-B3 clean. 418 cards changed in the snapshot diff --
**every single one individually confirmed via a full before/after
role-transition audit** (captured pre-fix output via `git stash`, diffed
every changed clause's `values` list field-by-field, not just spot-
checked): all 418 changes are values-only (no tags/spans/types moved),
and every role transition present (`life_loss`->`life` 198x,
`damage`->`count` 89x, `damage`->`life` 56x, `life_loss`->`count` 42x,
`mv_threshold`->`count` 27x, `life`->`count` 21x, `power_threshold`-
>`count` 4x, `damage`->`power_threshold` 3x, `life_loss`-
>`counter_count` 2x, `damage`->`life_loss` 1x, `mv_threshold`-
>`counter_count` 1x) is a genuine correction of the same bug class,
spot-checked against real clause text for every category. Snapshot
regenerated and re-verified clean.

**Methodology note worth keeping**: this is the first time in this
project's numeral_extractor history that a fix required a full
corpus-wide before/after role-transition census (not just gold +
crash-sweep + a handful of spot-checks) to be caught safe -- gold has
zero coverage of the counter-threshold idiom, and the crash sweep/
invariants only check schema conformance and tag co-occurrence, neither
of which would ever flag a `values` role silently changing from one
valid enum member to another wrong one. Whenever a change touches shared
inference logic used across many bare-number cases (as opposed to one
narrowly-triggered regex), diff the FULL set of corpus-wide value changes
by transition type before trusting a "gold passed, crash sweep clean"
result -- gold's 52 clauses and a handful of manually-checked examples
would have missed both the 266-instance and the ~40-instance regressions
here.

## Group I fix landed -- "Level N" tier-header spurious `count` value

Picked the next item off the same remaining-findings list by corpus
leverage: cross-checked the candidates (`_infer_role`'s `"more than N"`
bound gap, `"double the number of X counters"`, the bare-plural-subject
ALL gap, the Class-card `"Level N"` header, the sequential-multi-target
`"another"` misattribution) against both the full 29,601-card corpus
and the actual 6,000-unit sample used in the Tier-D LLM-oracle sweep
(`validate_corpus_llmoracle.build_sample(4000, 2000)`, deterministic via
its seeded RNG). The `"Level N"` header was the clear leader on both
measures -- 60 full-corpus cards, and the single most-repeated unit in
the entire 6k sample (`'Level 2'`, n=68) -- with a root cause fully
understood before touching any code.

**Root cause, confirmed by direct inspection.** Class-enchantment
ability lines like `"{3}{U}: Level 2"` split correctly into a COST
clause (`{3}{U}`) plus a leftover ACTION clause whose entire text is
just `"Level 2"` -- a level-TIER IDENTIFIER, not an effect. The generic
bare-number LITERAL fallback (the same code path Group H just touched)
had no way to know that, so it tagged the leftover `"2"` a plain
`count` value. The identical root cause also hit `"When this Class
becomes level 2"` TRIGGER clauses (the `2` there is which level was
reached, not a quantity), and Level-Up creatures' `"LEVEL N-M"`/`"LEVEL
N+"` tier headers (Zulaport Enforcer's `"LEVEL 1-2"` got BOTH `count=1`
AND `count=2`).

**RESOLVED.** Checked every one of the 131 corpus occurrences of
`"level <digit>"` before touching anything (per this project's
standing corpus-check-before-fixing discipline) -- all 131 are one of
these same two mechanics, none is a real quantity anywhere in the
corpus. Added a mask for `\blevel\s+\d+(?:\s*[-–—]\s*\d+)?\+?` in
`numeral_extractor.extract_values`, alongside the existing
quote-substring and mana-brace masks, so the generic fallback never
sees these digits as extractable content. Deliberately did NOT touch
`clause_splitter.py`'s clause-shape (leaving `"Level 2"` as its own
ACTION clause with empty tags) -- the documented finding was specifically
about the spurious VALUE, and the empty-tags-and-values clause is
already handled correctly downstream (confidence honestly reports
UNCLASSIFIED for it, same as any other no-signal clause).

**Verified:** all 6 gold validators at documented baseline (52/52
numeral_extractor unaffected, 135/148 tag_extractor, 147/148
type_classifier, 31/31 clause_splitter, 28/29 structural_linker, 0
gold-schema problems), 0 crashes / 101,709 clauses, A3=28/A4=24/A5=33/
A6=371 unchanged, B1-B3 clean. 60 cards changed in the snapshot diff --
**every single one individually confirmed**: 52 clause-level `values`
diffs, every one a level-tier value correctly emptied to `[]`, plus 68
`confidence` fields flipping `RULE` -> `UNCLASSIFIED` as the honest,
expected downstream consequence (a clause with no surviving tags AND no
surviving values correctly reports nothing-learned, per this pipeline's
own existing confidence rule) -- no OTHER field moved on any of the 60
cards. `sample_accuracy_400.jsonl`'s originating record (Fortune
Teller's Talent, idx361, the exact card that first surfaced this
finding) re-verified in place: 345/400 -> 346/400.

**Side note, not caused by this fix, worth not conflating:** measuring
the corpus-wide RULE/UNCLASSIFIED split while verifying this landed at
98.05%/1.95%, well above this doc's much older "95.1%/4.9%" note from
early in the project (`## Second pass -- confidence, review queue,
cross-oracle` above) -- that gap is the CUMULATIVE effect of every
fix landed since that note was written, not this session's doing. This
fix alone moves the split the other way by a hair (RULE -68 clauses,
~0.07%), trading a fractionally lower coverage number for 68 clauses
that now honestly report nothing-learned instead of silently reporting
a wrong value under a passing `RULE` badge -- the right trade per this
project's stated priority (rigor over raw gap-count/coverage progress).

## Group I cleanup -- the leftover "Level N" clause itself, not just its value

Group I deliberately left the Class-card's bare `"Level N"` clause as
its own empty-tag ACTION clause (confidence: UNCLASSIFIED) once its
spurious value was removed -- explicitly logged as a choice, not an
oversight. Asked to clean that up specifically (as opposed to the
Level-Up creature's STATIC `"LEVEL N-M"`/`"LEVEL N+"` tags, or anything
else in Group I).

**RESOLVED.** The Level-Up creature's tier header ALREADY resolves to
`keyword: 'level'` -- not by deliberate design, but because
`tag_extractor._single_bare_keyword`'s STATIC-only shape fallback
accepts any bare "Word N" line unconditionally. The Class-card's
leftover `"Level N"` clause is typed ACTION, not STATIC (it's the
effect half of an activated-ability cost:effect colon split), and
`_single_bare_keyword`'s ACTION branch only accepts a "Word N" shape
when the word is a KNOWN keyword name -- 'level' wasn't one. Added
`'level'` to `_LOCAL_KEYWORD_NAMES` in `tag_extractor.py`, so the
ACTION-typed Class-card shape now resolves to the SAME `keyword:
'level'` tag the STATIC-typed Level-Up shape already carries -- one
consistent representation for the same underlying MTG concept instead
of two different ones. Safe by the same corpus-wide check Group I
already did: all 131 occurrences of `"level <digit>"` in the entire
corpus are one of these two mechanics, so this can't collide with an
unrelated ACTION clause that happens to start with the word "level".

**Verified:** all 6 gold validators at documented baseline (135/148
tag_extractor unaffected -- the 13 pre-existing fails are unchanged and
distinct from anything this touches -- 147/148 type_classifier, 52/52
numeral_extractor, 31/31 clause_splitter, 28/29 structural_linker, 0
gold-schema problems), 0 crashes / 101,709 clauses, A3=28/A4=24/A5=33/
A6=371 unchanged, B1-B3 clean. 34 cards changed in the snapshot diff
(the Class-card subset of Group I's 60 -- Level-Up creatures already had
the tag, so they're untouched by this pass) -- **every single one
individually confirmed**: exactly a `tags: {} -> {'keyword': 'level'}`
change plus its `confidence: UNCLASSIFIED -> RULE` consequence, nothing
else moved. `sample_accuracy_400.jsonl`'s Fortune Teller's Talent
record (idx361) updated again in place to reflect the now-tagged
output; Phase 5's overall number is unchanged (this was already scored
`overall_correct: true` after Group I's values fix -- this pass makes
the tags/confidence honest too, without changing the verdict).

## Confidence-reliability checkpoint -- `confidence: RULE` does not track correctness

Asked to checkpoint how reliable the pipeline's own `confidence` field
is, after three fix commits (Groups H/I + cleanup) landed. Before
computing anything, re-verified `sample_accuracy_400.jsonl` was still
in sync with current pipeline output -- a naive diff of stored vs fresh
`pipeline_values` initially flagged ~74 of 400 records as changed, but
every one was a false positive from the SAME trap this project has hit
before: older stored records keep explicit `None`-valued keys while
fresh extraction omits them entirely. Normalizing both sides (strip
`None` values first) before comparing dropped that to 0 real value/tag
diffs, plus 6 records with a stale top-level `confidence` field left
over from an earlier session's re-verification pass (which only
refreshed `pipeline_tags`/`pipeline_values`, not `confidence`) -- fixed
those 6 in place, all already correctly graded, no verdict changes.

**Added a permanent "CONFIDENCE RELIABILITY" section to
`sample_accuracy_audit.py`** (stratifies the same 400-sample by
`confidence`, Wilson interval per stratum) rather than a one-off query,
since this is a reusable checkpoint, not a single measurement.

**Result: `RULE` 339/393 = 86.3% (95% CI [82.5%, 89.3%])** --
statistically indistinguishable from the 86.5% headline. **`UNCLASSIFIED`
7/7 = 100%** (95% CI [64.6%, 100%], small n, but each of the 7 has an
individually-documented rationale for why empty output is genuinely
correct there -- not shallow grading; e.g. "This ability triggers only
once each turn" (no schema slot exists for a repeat-limit restriction),
"you win the game" (Thassa's Oracle, genuinely tagless), an
additional-cost header clause with no content of its own).

**Reading: `confidence` was never designed as a correctness signal, and
this confirms it in practice.** The module's own docstring already
said `RULE` means only "some tag or value was extracted," never
"extraction was right" -- knowing a clause is `RULE`-tagged gives
essentially no information about whether it's actually correct beyond
the base rate, since RULE's accuracy matches the unconditional
population accuracy almost exactly. A high RULE% (currently 98.12%,
see the coverage note above) measures EXTRACTION ATTEMPTED, not
extraction correctness, and must never substitute for the Phase 5
accuracy number when reporting pipeline health. Only Phase 5 hand-
grading (or a second independent encoder, i.e. Tier D) can catch
wrong-but-present output; `confidence` structurally cannot.

## Group J fix landed -- "another"'s sequential-multi-target misattribution

Continued cleaning up the paused session's remaining-findings list
(Incremental Growth's `excludes` misattribution) rather than mining the
Tier-D sweep's unchecked clusters #4-25 for new findings.

**Root cause.** `_excludes`'s bare-"another" rule fires on ANY "another"
in the text (except "another player"), designed for the self-exclusion
idiom ("another creature YOU CONTROL" -- excluding the source
permanent from its own trigger/target filter, Genku). But "another"
also appears as an ORDINAL in multi-target spells/effects enumerating
distinct objects that have nothing to do with self-exclusion:
"target creature, ANOTHER target creature, a third target creature"
(Incremental Growth); "Target creature fights ANOTHER target creature"
(Domri Rade, Pit Fight, and 9 more "fights" cards); "Move a +1/+1
counter from target creature onto ANOTHER target creature" (Bioshift,
Fate Transfer); "replacing all instances of one color word with
ANOTHER" (8 text-changing cards). None of these have a "self" concept
to exclude in the first place -- they're a SPELL's own multi-target
relationship, the same class of gap already logged as the multi-target
restriction-conflation limitation (Fire and Brimstone, Chandra
Pyromaster, Skulduggery).

**RESOLVED.** Checked at clause granularity before fixing (not just
raw corpus text): 37 clauses have an earlier same-clause `"target
<noun>"` before the "another" match -- every one confirmed a genuine
second/third-target relationship, no counterexample where an earlier
same-clause target still meant real self-exclusion. Added that check
to `_excludes`: when "another" follows an earlier `"target <noun>"` in
the same clause, return `None` instead of `'SELF'`. Deliberately did
NOT invent a replacement tag for the "distinct from an already-named
target" relationship -- no established schema field represents it (same
class of gap as the restriction-conflation limitation), so this emits
nothing rather than something new and unreviewed. As a side effect,
also fixes "another player" phrased as `"another target player"`
(Cruel Entertainment) -- the original guard's adjacency check
(`\banother player\b`) never matched when "target" sits between the two
words, an unnoticed blind spot in the same rule.

**Verified:** all 6 gold validators at documented baseline (135/148
tag_extractor unchanged, 147/148 type_classifier, 52/52
numeral_extractor, 31/31 clause_splitter, 28/29 structural_linker, 0
gold-schema problems), 0 crashes / 101,709 clauses, A3=28/A4=24/A5=33/
A6=371 unchanged, B1-B3 clean. 63 cards changed in the snapshot diff
(65 clause-level tag diffs, more than the 37 originally found -- the
same-clause-earlier-target check generalizes correctly to "fights",
counter-moving, damage-redirect, and text-replacement templates the
narrower `"another target \w+"` search hadn't specifically counted) --
**every single diff individually reviewed**: always exactly `excludes:
SELF` removed, nothing else moved, and every underlying card confirmed
a genuine two-different-object relationship. `sample_accuracy_400.jsonl`'s
originating record (Incremental Growth, idx392) re-verified in place:
346/400 -> 347/400 = 86.8%.

## Group K fix landed -- bare-plural-subject ALL-detection gap

Continued cleaning the remaining-findings list (The Second Doctor's
missing `target_scope`), the largest remaining item by corpus scale.

**Root cause.** `_BARE_PLURAL_MASS` only recognized a bare plural noun
IMMEDIATELY followed by "you control"/"target player controls"
("Creatures you control get..."). A bare plural noun with NO qualifier
at all -- "Players have no maximum hand size" (The Second Doctor),
"Creatures can't attack you" (Blazing Archon), "Players can't gain
life" (11 separate cards) -- fell through with no `target_scope` at
all, despite being an even MORE implicit form of the identical
mass/blanket idiom (basic English grammar: an article-less plural
subject at clause-start means "every one of them").

**RESOLVED.** Added `_BARE_PLURAL_UNQUALIFIED`, scoped to a verb
whitelist matching only the shapes actually checked in the corpus
(have/has/can't/cannot/don't/doesn't/are/is/play/gain/lose after
Players/Creatures/Permanents/Artifacts/Enchantments/Lands/Spells/
Opponents), not a blanket "anything follows" match -- a qualifying
phrase right after the noun ("Creatures WITH power less than...",
"Creatures OF the chosen color...") changes the semantics and needs
separate handling, left untouched. Chose `target_scope: ALL` over
`EACH_PLAYER` for the Players-subject cases -- no gold precedent uses
`EACH_PLAYER` for a non-distributive blanket statement; the schema's
only two established `EACH_PLAYER` examples (`_decisions` /
`clause_gold_v1.json`) are both genuinely distributive, per-player-
independent-choice effects ("Each player sacrifices a creature of
their choice"), which "Players have no maximum hand size" is not.

**One real conflict caught before shipping, not assumed safe from the
34-card sample alone**: the new rule's own match condition ALSO fired
on "Players can't pay life or sacrifice creatures to cast spells..."
(Angel of Jubilation, Yasharn), which the function's own LATER
`_NONE_SELECTION_VERB` check already correctly resolves to
`target_scope: NONE` (a player-chosen single-object selection --
sacrifice/discard/choose -- not a mass effect over every creature).
Since Python's early-return control flow means whichever check runs
FIRST wins, my new ALL-check (checked earlier in the function) was
silently shadowing that pre-existing NONE result. Caught by testing
these two specific cards directly, not assumed correct from the
corpus-wide diff summary alone -- guarded the new rule with `and not
_NONE_SELECTION_VERB.search(tl)` so it defers to the existing NONE
logic exactly where that logic already fires.

**Verified:** all 6 gold validators at documented baseline (135/148
tag_extractor unchanged, 147/148 type_classifier, 52/52
numeral_extractor, 31/31 clause_splitter, 28/29 structural_linker, 0
gold-schema problems), 0 crashes / 101,709 clauses, A3=28/A4=24/A5=33/
A6=371 unchanged, B1-B3 clean. 76 cards changed in the snapshot diff
(79 clause-level diffs -- two cards, Cornered Market and Worms of the
Earth and Everybody Lives!, each had 2 affected clauses) --
**every single diff individually reviewed**: always exactly
`target_scope: ALL` added, nothing else moved, no pre-existing
target_scope ever overwritten. `sample_accuracy_400.jsonl`'s
originating record (The Second Doctor, idx350) re-verified in place:
347/400 -> 348/400 = 87.0%.

## Group L fix landed -- "more than N" bound gap

Continued the remaining-findings list (Outland Colossus's `bound`).

**Root cause + decision.** `_local_bound` recognized leading "at least
N" and trailing "N or more/greater" (both AT_LEAST) and "up to N"
(UP_TO), but never "more than N" -- it silently defaulted to EXACT.
The schema has no dedicated "more than" bound value (only EXACT/UP_TO/
AT_LEAST), and the earlier Phase 5 grading note guessed AT_LEAST as
"the closest approximation" -- checking the actual shape shows that's
backwards. "Can't be blocked by MORE THAN one creature" restricts an
action-count to an upper bound (block count <= 1) -- mathematically
IDENTICAL to "up to one", not an approximation of AT_LEAST at all.

**RESOLVED, narrowly scoped.** Checked all 73 corpus instances of
"more than N" before writing anything: 70 share the exact same
action-count CAP shape ("can't be blocked/cast/untap/attack more than
N ...", "No [card] has more than N ...", "No more than N ... can
attack") and confirmed UP_TO(N) is exactly correct for every one, not
an approximation. The other 3 ("if you've drawn more than one card
this turn", "if its controller has more than four cards in hand") are
a genuinely DIFFERENT comparative-condition shape -- the opposite
direction (closer to an AT_LEAST(N+1) semantic), left untouched.
Distinguished the two shapes by requiring a "can't"/"no" restriction
cue earlier in the same clause (not just "more than" anywhere) -- none
of the 3 condition-shaped outliers have that cue, so the two shapes
can't collide.

**Verified:** all 6 gold validators at documented baseline (52/52
numeral_extractor unaffected, 135/148 tag_extractor, 147/148
type_classifier, 31/31 clause_splitter, 28/29 structural_linker, 0
gold-schema problems), 0 crashes / 101,709 clauses, A3=28/A4=24/A5=33/
A6=371 unchanged, B1-B3 clean. 61 cards changed in the snapshot diff
(67 value-level diffs) -- **every single diff individually reviewed**:
always exactly `bound: EXACT` -> `UP_TO` on the matched number, nothing
else moved. `sample_accuracy_400.jsonl`'s originating record (Outland
Colossus, idx366) re-verified in place: 348/400 -> 349/400 = 87.2%.

## Group M fix landed -- "double the number of X counters" losing its real semantics

Continued the remaining-findings list (Voracious Hydra's `values`).

**Root cause.** "Double the number of +1/+1 counters on this creature"
has no leading quantifier word (a/an/X/that many/a number of/NUM)
before "+1/+1 counters" -- "double the number of" is a MULTIPLIER
phrase, not a quantity phrase -- so it matched none of the
counter-specific rules and fell through to the generic bare +N/+M delta
rule, producing `power_delta=1, toughness_delta=1`. Actively wrong: that
represents a one-time +1/+1 stat grant, a completely different effect
from doubling an existing, variable counter count.

**RESOLVED.** Checked all 53 corpus instances of "double the
number/amount of ... counter(s)" before writing anything -- every one
is this exact counter-doubling idiom (mostly +1/+1 counters, plus
"time counters", "growth counters", and "each kind of counter" -- a
multi-type variant with no single counter-type name to extract, given
the same `counter_count` role since no established vocabulary
distinguishes "a specific counter type" from "every counter type
collectively"). Only "double" is ever used in the corpus (no "triple"/
"quadruple"), so the multiplier isn't speculatively generalized past
what's actually observed. Added a new SCALED-value rule (role=
`counter_count`, multiplier=2) that runs before the counter-quantifier
loop and the +N/+M delta rule, so it claims the `+1/+1` literal first
and neither of those rules gets a chance to mis-extract it.

**Verified:** all 6 gold validators at documented baseline (52/52
numeral_extractor unaffected, 135/148 tag_extractor, 147/148
type_classifier, 31/31 clause_splitter, 28/29 structural_linker, 0
gold-schema problems), 0 crashes / 101,709 clauses, A3=28/A4=24/A5=33/
A6=371 unchanged, B1-B3 clean. 49 cards changed in the snapshot diff
(50 value-level diffs) -- **every single diff individually reviewed**:
always the wrong power_delta/toughness_delta pair replaced by the
correct SCALED counter_count value, with any OTHER unrelated value in
the same clause (Zimone's "up to two target creatures" count, Fangs of
Kalonia's separate counter_count literal, Omnivorous Flytrap's
graveyard-count threshold, Lily Bowen's power threshold) correctly
preserved untouched alongside it. `sample_accuracy_400.jsonl`'s
originating record (Voracious Hydra, idx367) re-verified in place:
349/400 -> 350/400 = 87.5%.

### 2026-07-29 -- multi-target restriction conflation, shape 2 RESOLVED (splitter fix)

User ruling on the pending decision (see the top of this file, "compound
multi-target clauses where a single `restriction` field can't represent
two differently-restricted targets"): split these into two clauses at
the splitter stage rather than add a new per-target-restriction schema
construct or leave as documented status quo.

Scoping found this was actually two distinct sub-shapes, not one:
**shape 1** (elliptical reused-verb, e.g. Fire and Brimstone: "deals 4
damage to target player... and 4 damage to you" -- one verb, second
recipient has no verb of its own, 27+ corpus instances just for
"deals N damage") is the corpus-representative case but needs new
cross-stage "elliptical continuation" handling in `type_classifier.py`/
`tag_extractor.py` (the second clause's `text_span` must stay a literal
substring per A2, so the verb can't be synthesized back in) --
deliberately deferred, tracked separately.

**shape 2** (explicit dual-verb, e.g. Skulduggery: "target creature you
control gets +1/+1 and target creature an opponent controls gets
-1/-1") landed this pass -- narrow, low-risk, splitter-only. Exactly 3
corpus instances, all using "gets" (Skulduggery, Gurmag Rakshasa,
Monoist Circuit-Feeder), confirmed by direct corpus regex search before
implementing (not guessed). `clause_splitter.py`'s
`_split_and_if_both_sides_verbed` previously only split ' and ' when
the RHS's very first token was a literal imperative verb -- missed this
shape because "target" (deliberately excluded from the imperative
lexicon) is always the first word, with the real verb ("gets") a few
words in. Added `_TARGET_VERBED_RHS`, a narrow regex matching `^target
\b.{0,80}?\bgets\b`, as an additional RHS-is-a-new-clause condition.
Doesn't false-positive on a genuinely shared trailing predicate over
both targets (e.g. "...fight each other") because that shape takes
PLURAL verb agreement ("get"/"fight", not "gets"/"fights") -- the
singular "gets" is only grammatical when each target has its own
independent singular-subject clause.

Chandra Pyromaster, the third card originally named in the pending
decision, turned out NOT to be this shape in the current corpus text --
its second target is a relative back-reference ("that player or that
planeswalker's controller controls"), not an independent restriction,
so it's shape 1 (elliptical), not shape 2. The pending-decision writeup
had mis-described it; corrected here.

Added 2 new gold cards (Skulduggery, Gurmag Rakshasa -- opposite target
order, TRIGGERED vs SPELL segment kind, confirms the fix isn't
order/segment-dependent). Monoist Circuit-Feeder deliberately NOT added
as gold: its "+X/+0"/"-0/-X" variable P/T deltas expose a separate,
pre-existing bug (`_type_matched: false`, values fall back to a generic
`count` role instead of `power_delta`/`toughness_delta` VAR X) that
predates this fix and shouldn't be gold-locked as correct.

**Verified:** all 6 gold validators at documented baseline plus the 2
new perfect-scoring cards (31/31->33/33 clause_splitter F1 1.000,
135/148->140/153 tag_extractor 91.2%->91.5%, other 4 unaffected), both
`--gold` positive controls clean (A1-A6, B1-B3), 0 crashes / 101,712
clauses (+3 from the 3 corpus cards each gaining one clause), full
corpus A1=PASS/A2=PASS/A3=28/A4=24/A6=371 unchanged, A5=33 unchanged
(confirmed via git-stash A/B compare that 33, not the session-end-2026-
07-28 memory's stale "26", was already the pre-fix baseline -- drifted
between sessions for unrelated reasons, not caused by this change).
Snapshot diff showed exactly the 3 intended cards, each +1 clause, 0
added/removed cards. Spot-checked all 3 cards' actual tag output
directly: each now gets its own `restriction` (YOU/OPPONENT) and its
own power_delta/toughness_delta, no longer conflated onto one clause.

### 2026-07-29, same session -- multi-target restriction conflation, shape 1 RESOLVED (elliptical reused-verb)

Fire and Brimstone (the card that originally motivated this whole
pending decision), plus the rest of the corpus's "deals N damage to
target X and N damage to Y" elliptical idiom (one verb, "deals", reused
for a second un-verbed recipient). Scoped down from the full 57-line
corpus population (found via exhaustive search before implementing) to
two confirmed-safe recipient shapes: a literal "target" noun phrase
(optionally "up to N [other] target...") and the bare pronouns "you"/
"them" -- 11 + 2 corpus lines respectively. Deliberately does NOT cover
"any target" (different wording), "another target"/"a third target"
(N-way chains -- Cone of Flame, Serpentine Spike), "that creature's
controller"/"its controller" (relative back-reference), "itself", or
"each creature ..." (mass/ALL scope) -- all confirmed present under the
same surface shape but scoped out pending their own downstream-tag
review (each has different tag implications: no TARGET scope at all,
ALL scope instead of TARGET, etc.).

Confirmed BEFORE writing any splitter code that type_classifier.py and
tag_extractor.py already handle a bare "N damage to X" fragment
correctly with NO verb present at all (both are pattern-matched against
the fragment's own text, not verb-dependent) -- so only the SPLIT
BOUNDARY itself was missing, not new cross-stage "elliptical
continuation" machinery as originally suspected when this was scoped.
Added `_ELLIPTICAL_DAMAGE_RHS` to `clause_splitter.py`'s
`_split_and_if_both_sides_verbed`, matching `^\d+\s+damage\s+to\s+
(?:up to \w+ (?:other )?)?target\b` or `^\d+\s+damage\s+to\s+
(?:you|them)\b` as an additional RHS-is-a-new-clause condition.

**Bonus, kept deliberately (user call):** because the regex only checks
the RHS prefix, it also splits Chandra Pyromaster/Searing Blaze/Soul of
Shandalar, whose 2nd target has a back-reference restriction ("target
creature that player or that planeswalker's controller controls" --
sub-shape 4, originally meant to stay deferred). Verified this is
actually MORE correct than leaving it merged: the existing
structural_linker cross-clause anaphora machinery (refers_to_prior +
refers_to, same mechanism as Cerebral Vortex/Engulfing Slagwurm) already
resolves the back-reference correctly once it's a separate clause, and
this is a better representation than Dawnglare Invoker's same-clause
`restriction: TARGET_PLAYER` pattern would be here, since these are
genuinely two separate effects on two separate objects, not one
compound-target action.

**New, separate bug found while gold-encoding Fire and Brimstone (not
part of this fix, not chased further this pass):** "target player WHO
ATTACKED THIS TURN" leaks into `duration: THIS_TURN` on the clause --
"this turn" there qualifies the targeting-eligibility restriction
(which players can be targeted), not the damage effect's own duration.
Confirmed via direct `tag_extractor.extract_tags` test that the bare
phrase "who attacked this turn" alone triggers it. Gold deliberately
encodes the CORRECT tags (no duration) rather than lock in the bug, so
this now shows as a documented tag_extractor mismatch rather than a
silently-accepted wrong tag.

Added 6 new gold cards: Fire and Brimstone, Punish the Enemy (clean
target+target case), Searing Blaze (the sub-shape-4 bonus case).
[Skulduggery/Gurmag Rakshasa were shape 2, added in the prior entry.]

**Verified:** all 6 gold validators at documented baseline plus new
correct cases (36/36 clause_splitter F1 1.000, 158/159->still 1 known
type_classifier miss unrelated (Orchard Elemental), 145/159 tag_extractor
91.2% with exactly one NEW documented mismatch (Fire and Brimstone's
duration leak, described above) and no other regressions, 29/30
structural_linker up from 28/29 -- Searing Blaze's refers_to now
resolves correctly, same 1 pre-existing Cabal Therapy miss, 62/62
numeral_extractor up from 56/56, 0 gold-schema problems), both `--gold`
positive controls clean (A1-A6, B1-B3), 0 crashes / 101,741 clauses (+29
from the 28 corpus cards affected -- 27 gained 1 clause, Soul of
Shandalar gained 2), full corpus A1=PASS/A2=PASS/A3=28/A4=24/A5=33/
A6=371 all unchanged from the shape-2 baseline. Snapshot diff showed
exactly the 28 intended cards (14 bare-pronoun, 11 clean target/target,
3 sub-shape-4 bonus), 0 added/removed cards, then regenerated and
re-verified clean.

Both decisions from the original pending-design-decisions.md multi-
target-restriction question are now closed: shape 2 (dual-verb) and
shape 1 (elliptical reused-verb, scoped sub-cases) are fixed and
gold-protected. Still open, explicitly deferred, not yet implemented
(no new user decision needed, just more engineering): "any target"
wording, N-way chains, relative-reference-only recipients ("that
creature's controller"/"itself"), and mass/ALL recipients ("each
creature ...") under the same "and N damage to ..." surface shape --
see this entry's scoping paragraph above for the exact excluded regex
shapes if picking this up later.

### 2026-07-29, later same session -- Tier-D oracle clusters #4-25 spot-checked, RESOLVED (methodology), 5 new findings

Continued the Tier-D corpus sweep's disagreement-cluster read where it was
left off (clusters #1-3 were checked in an earlier session; #4-25 were
flagged "not yet spot-checked, next session should read raw examples
before treating any of them as findings"). Re-ran
`validate_corpus_llmoracle.py --phase clause --head 4000 --tail 2000`
(6,000 units; this session's clause-splitter changes shifted the review-
unit ranking slightly, so cluster counts/order drifted a little from the
prior session's numbers -- 25 clusters survived the floor this time, not
24, same clusters, same conclusions). Read every surviving cluster (#4
through #25) via up to 15 raw (card, clause, pipeline tags, oracle
parsed response) triples per cluster, same discipline as #1-3.

**Headline result: the overwhelming majority (17 of 22) are pure oracle
limitations, not pipeline defects** -- confirms and generalizes clusters
#1-3's finding rather than contradicting it. Specific oracle failure
modes, each confirmed across multiple independent clusters:
- **Systematic field non-emission** on TRIGGER clauses: `excludes` (#4),
  `target_type` (#5, #8, #13), `target_scope` (#7), `duration` THIS_TURN
  (#9) are never co-emitted alongside fields the oracle DOES reliably
  produce (`event`, `whose_turn`, `phase`, `chooser`) -- the same root
  cause as cluster #1's `target_scope` gap, just recurring per-field.
- **"another X you control" -> oracle says `restriction: NOT_YOU`**,
  confirmed independently in #4, #6, #10, #12 (4 separate clusters) --
  the oracle consistently conflates "another" (excludes:SELF, an
  identity exclusion) with "not you" (an ownership exclusion). Textually
  backwards every time: "another creature YOU control" unambiguously
  means the creature IS yours.
- **"non-X" type-exclusion confused with ownership exclusion**: "target
  nonblack creature" / "nonland permanent" / "noncreature spell" all get
  a hallucinated `restriction: NOT_YOU`/`NOT_BLACK` from the oracle (#6,
  #10) despite zero ownership language in the text.
- **SELF over-applied** to any implicit/pronoun self-reference (#19,
  #22) -- confirmed AGAINST the pipeline's own already-established
  NONE-vs-SELF distinction (directly re-verified in this same session:
  "This creature deals 1 damage to you" -> `target_scope: NONE`) and
  against the pipeline's cross-clause AND-split tag inheritance (#19:
  "...and gain trample until end of turn" tail fragments correctly
  inherit `ALL` scope from an earlier sibling clause; the oracle,
  judging each fragment in isolation, guesses SELF every time).
- **EACH_OPPONENT/EACH_PLAYER collapsed to generic ALL** (#15, #16),
  and a **restriction value (`TARGET_OPPONENT`) placed in the wrong
  field** (`target_scope` instead of `restriction`) (#17).
- **Rules-derived defaults the oracle has no equivalent for** (#23): a
  bare "+1/+1" pump with no explicit duration is UNTIL_EOT by MTG rule
  (611.2c-style default) -- the pipeline correctly infers this, the
  oracle correctly abstains rather than guess wrong (consistent with
  the earlier confidence-reliability finding that abstention tends to
  be honest, not lazy).
- **Spurious TOKEN compounding with no textual basis** (#24) -- the
  oracle adds `TOKEN` to `target_type` on plain "creature you control"
  references where nothing token-related is in the text at all,
  contrasted with #5's legitimate token-creation clauses.

**Five real findings, none acted on yet -- logged for a future pass:**

1. **HIGH VALUE, HIGH CONFIDENCE -- the `compound_target_type` policy
   (already established for "artifact creature token") was never
   extended to the "target `<TYPE>` card" idiom.** "Return target
   CREATURE CARD from your graveyard to your hand" currently gets
   EITHER `target_type: CARD` (losing the creature-specificity) OR the
   bare subtype alone (losing the card-vs-permanent distinction) --
   never both. Confirmed across FIVE separate clusters (#14, #18, #20,
   #21 partial, #25) and every distinct subtype pairing seen in the
   corpus (creature, artifact, enchantment, instant/sorcery, permanent,
   land cards) -- not a one-off, a systemic gap in how the existing
   policy was applied. Just the 5 clusters' own sample coverage sums to
   ~1,000+ clause instances (328+234+202+98, plus a partial share of
   106); real corpus-wide count is almost certainly larger. This is the
   single most actionable finding from this pass -- same policy, same
   mechanism, already implemented and proven for `_collect_types` in
   `tag_extractor.py`, just needs to fire on the "X card" idiom too.
2. **"Deals damage to each creature and each player" -- compound
   recipient TYPE, not just compound restriction.** Pestilence
   Demon/Festering Evil (cluster #21): text explicitly names TWO
   recipient classes in one clause ("each creature AND each player");
   pipeline currently picks `target_type: CREATURE` alone. Smaller
   scope (2 corpus cards found so far) but the same underlying
   `compound_target_type` mechanism would fix it.
3. **Negated-type qualifiers on `target_type` are silently dropped
   entirely** -- "target NONBLACK creature" (Dakmor Lancer), "exile
   target NONLAND permanent" (Eldrazi Confluence), "destroy target
   NONBASIC land" (Dwarven Miner) all lose the "non-" qualifier
   completely; the schema has no vocabulary for a negated/excluded type
   at all (distinct from `restriction`, which is about ownership, not
   card type). 3 confirmed instances across clusters #6 and #10 -- a
   real vocabulary gap, not a bug in an existing field.
4. **WATCH->OPEN: `target_type` on an EACH_OPPONENT/EACH_PLAYER clause
   defaults to PLAYER (the scope's own group) even when the clause's
   real object is something the group POSSESSES**, not the players
   themselves -- "exile the top card of each opponent's library"
   (Brainstealer Dragon, cluster #15), "each player's library"
   (Mezzio Mugger, Game Preserve, cluster #16). 3 confirmed instances
   now (was a single-instance WATCH after #15 alone; crossed to OPEN
   after #16 reconfirmed it twice more) -- the object should probably
   be CARD, not PLAYER, when EACH_X modifies a possessive noun phrase.
5. **Single-instance WATCH, not elevated:** Welkin Tern's "This
   creature can block only creatures with flying" gets no
   `restriction_kind`/`restricted_action` at all -- the existing
   CANT/ONLY restriction-kind machinery doesn't cover "SOURCE can
   [verb] only OBJECTS-with-property" phrasing (different from "only X
   can Y", which the vocab already models). One instance only, no
   forcing case yet to generalize a fix from.

**One genuinely undecided design question, not a bug either way:**
cluster #11 -- "This creature enters with N counters on it" REPLACEMENT
clauses get no `zone` tag at all; the oracle consistently suggests
`zone: BATTLEFIELD` (7/8 raw examples, all the same "enters with
counters" shape). Plausible (the object does end up on the battlefield)
but not clearly required by existing convention, and the oracle's
reliability on this exact field/direction is undercut by its 8th example
(hallucinating the same tag onto "Tribute 2", a bare keyword line with
no zone concept at all). Needs a ruling, not a guess.

**Nothing here was fixed this pass -- this was a read-only spot-check
per the original session's own instruction ("next session should read
raw examples... before treating any of them as findings").** All five
findings and the one open question are new to this document; none
overlap with the pending-design-decisions questions already resolved
earlier this session. Methodology note for later: the cluster's
directional TRUST score (measured from Phase 0's 148-clause gold set)
did not reliably predict whether a cluster would turn out to be real --
several high-trust clusters (#4, #6 at 1.00) were still pure oracle
noise, and #6 specifically mixed real findings in among mostly-noise
examples. There is no shortcut around reading raw examples cluster by
cluster.

### 2026-07-29, immediate follow-up -- finding #1 ("X card" compound-type gap) RESOLVED, precedent reversed

User picked finding #1 (the highest-value one) to act on immediately.
Before touching code, re-read the actual `_target_type` implementation
and discovered the "X card(s)" -> bare CARD behavior was NOT an
oversight -- it was a **deliberate, gold-confirmed policy from an
earlier session**, with its own reasoning comment and a real gold test
case (Victimize: "target creature cards" -> `target_type: "CARD"`,
explicitly NOT CREATURE, reasoning: "the object IS a card (in a zone),
'creature'/'artifact'/etc. only restricts which cards, doesn't change
the object's own type"). Surfaced this precedent conflict to the user
explicitly rather than silently overriding gold (per
[[spec-change-approach]]) -- **user confirmed reversing it**: treat
"target creature card" the same as an on-battlefield "artifact creature
token", compounding rather than picking one.

**Implementation** (`tag_extractor.py`'s `_target_type`): the "X
card(s)" rule now captures which type-adjective matched and compounds
it with CARD via the existing `_TARGET_TYPE_MAP` (or a new
`_BASIC_LAND_TYPE` dict for Plains/Island/Swamp/Mountain/Forest, which
aren't in the main map since they're proper names, not the generic noun
"land"). `legendary` (a supertype, not a target_type value) stays bare
CARD unchanged -- there's nothing to compound it with.

**Two gaps found and fixed as part of implementing this, not
scope-creep -- both still using EXISTING target_type values, no new
vocabulary:**
- `permanent` was missing from the regex alternation entirely (not
  merely uncompounded) -- "target permanent card" (Karn's Temporal
  Sundering, Sevinne's Reclamation) fell through to a LATER, unrelated
  check and lost CARD completely, returning bare `PERMANENT`. Added to
  the alternation so it goes through the same compounding path as every
  other type-adjective.
- `instant`/`sorcery` were ALREADY matched by the regex (just produced
  bare CARD, same as everything else pre-fix) but have no companion
  value to compound with -- **checked before implementing: INSTANT and
  SORCERY have never existed as `target_type` values anywhere in this
  codebase.** Adding them would be new VOCABULARY growth (an unbounded
  category per [[user-schema-design-engagement]]), a different kind of
  decision than this pass's combination-only compounding fix. Left as
  bare CARD, logged here as a separate open question rather than
  silently expanded into this fix. "target instant or sorcery card"
  (Stormchaser's Talent) is the concrete example if this gets picked up
  later.

**Two gold entries needed updating, both found via the validator diff,
not assumed safe:**
- Victimize (the precedent case itself): `target_type: "CARD"` ->
  `["CARD", "CREATURE"]`.
- Myriad Landscape (found only because the validator flagged it as a
  NEW, unexpected mismatch after the code change -- "basic land cards"
  hits the same `land` alternative in the regex): `target_type: "CARD"`
  -> `["CARD", "LAND"]`. Same policy, not a separate decision -- the
  word "land" appearing as the type-adjective before "cards" is
  identical in kind to "creature"/"artifact", just not part of the
  evidence originally presented to the user (the search that surfaced
  finding #1 didn't happen to include this exact card).

**Verified:** all 6 gold validators back to the exact pre-fix baseline
after both gold updates (36/36 clause_splitter F1 1.000, 158/159
type_classifier, 145/159 tag_extractor 91.2%, 29/30 structural_linker,
62/62 numeral_extractor, 0 gold-schema problems -- both Victimize and
Myriad Landscape's mismatches resolved, nothing else changed), both
`--gold` positive controls clean (A1-A6, B1-B3), 0 crashes / 101,741
clauses, full corpus A1=PASS/A2=PASS/A3=28/A4=24/A5=33/A6=371 all
unchanged. **Snapshot diff: 2,246 cards changed, 0 added/removed, every
single one a `+0` clause-count delta (values-only change, as
expected for a target_type-only fix)** -- confirms the earlier
Tier-D-sample estimate ("~1,000+ clause instances... likely more
corpus-wide") was directionally right, actual corpus impact is larger.
A 15-card RANDOM (not cherry-picked) spot-check of the diff, sampled
via `random.seed(42)` over the full corpus rather than the clusters that
motivated the fix, confirmed every single change was the intended "X
card" compounding (artifact/creature/permanent card, both
target-selection and non-targeted "you may put/exile/return" shapes) --
no unexpected side effects. Snapshot regenerated and re-verified clean.

Still open, not touched this pass: INSTANT/SORCERY as target_type
values (a vocabulary-growth decision, deliberately deferred above);
findings #2-5 and the zone-on-"enters with counters" open question from
the prior entry, all untouched.

---

## 2026-07-31 — `_EVENT_MAP` vocabulary: TOKEN_CREATED added, ZONE_TO_GRAVEYARD ruled an alias (RESOLVED)

Prep work for the producer/consumer graph slice. The slice's declared
event scope is `SACRIFICE`, `DIES`, `LEAVES_BATTLEFIELD`,
`ZONE_TO_GRAVEYARD`, `LIFE_GAINED`, `LIFE_LOST`, `TOKEN_CREATED`, `ETB`.
Six of the eight were already in `_EVENT_MAP` from the A6 sweep. The two
that were not turned out to be **different kinds of gap**, and only one
of them was a gap at all.

### TOKEN_CREATED — a real absence, added

Pattern: `\bcreates?\b.{0,100}?\btokens?\b`, windowed rather than a bare
`\bcreates?\b`, and both the window and the decision to use one come from
the corpus rather than from taste:

- 3,380 clauses contain "create"; **3,375** have a "token" after it.
- The **5** that do not are precisely what a bare pattern would get wrong:
  `create a copy of the card with the chosen name` (Garth One-Eye, Jund
  'Em Out, The Heron Moon — a *non-token* copy) and `as you create your
  deck` (Cryptic Spires, Convention Maro — deckbuilding, not a game event).
- create→token gap: min 3, median 29, p95 45, **max 82**. `{0,100}` covers
  100% with margin.

**Predicted diff, confirmed before the edit rather than discovered after:**
3 eventless TRIGGER clauses gain the event (Staff of the Storyteller,
Rosie Cotton of South Lane, Akim, the Soaring Wind) and exactly one clause
gains a compound list — Mirkwood Bats, `Whenever you create or sacrifice a
token`, `SACRIFICE` → `[TOKEN_CREATED, SACRIFICE]`. That last one is a
**fix, not a regression**: it is the EVENTS-list compound-trigger idiom the
gold schema already declares ("Whenever X or Y", CDL Section 5, Engulfing
Slagwurm precedent), and the clause was previously reporting only half of
what it triggers on. Michelangelo, the Heart also matches the pattern but
is a phase trigger, so the event branch is never reached — unaffected.

Zero gold clauses change: all 7 gold clauses containing "create" are
ACTION, and `_EVENT_MAP` is consulted only in the TRIGGER branch.

**The asymmetry is the finding, and it is logged rather than fixed.**
TOKEN_CREATED fires on 4 TRIGGER clauses corpus-wide against **3,223
ACTION clauses** that say "create ... token" and emit nothing, because
token creation is overwhelmingly something a card DOES, not something it
watches for. The event's real mass is producer-side and stays unreachable
until ACTION/COST clauses emit events at all. That is the graph slice's
job, deliberately not this entry's.

### ZONE_TO_GRAVEYARD — not a missing event; an external alias

**Ruling: no new `_EVENT_MAP` entry.** `ZONE_TO_GRAVEYARD` is Commander
Spellbook's name (2,895 steps in `spellbook_chains.md`) for what this
pipeline already emits as `PUT_INTO_GRAVEYARD`. Adding it would create two
names for one event inside our own vocabulary in order to match a foreign
corpus's spelling.

The evidence says coverage is already complete, so there is nothing to
add: **216 TRIGGER clauses** match the passive `put into ... graveyard`
shape and **all 216 already carry the event** — zero eventless. The
alias belongs at the graph layer, where external vocabulary is mapped in,
and `PUT_INTO_GRAVEYARD` stays the emitted name. It has a documented
rationale that `ZONE_TO_GRAVEYARD` lacks: it is the templated phrase for
*non-creature* permanents, `DIES` being creature-only per CR 700.4.

Two genuine **shape** misses did surface next door and are fixed, since
they are the same family and observed on real cards (bottom-up, not
speculative):

- `'s` — `when it's put into a graveyard this turn` (Melira, the Living
  Cure). The contraction is not `is`/`are`.
- `be` — `...causes a land to be put into your graveyard` (Sacred Ground),
  the causative shape, where the grammatical subject is the *cause*.

The `{0,20}` window is deliberately **not** widened: the longest filler
actually observed between "put into" and "graveyard" is 19 chars ("your
hand from your"), so it is already snug.

### Deliberately dropped, per the slice brief's "log what you dropped"

`MILL` is in the same neighbourhood and is **not** added: 3 eventless
TRIGGERs (Infesting Radroach, Zellix, Glowing One) and 498 ACTION clauses,
but it is out of the slice's declared scope. Same for `TAP`/`UNTAP`/
`MANA_ADDED`, `EXILE`, `RETURN_TO_HAND`, `DRAW`, `COUNTER_ADDED`,
`SEARCH_LIBRARY`. Noted here so the omission stays visible rather than
reading as coverage later.

---

## 2026-07-31, same session — A7, the producer-side twin of A6 (NEW TOOLING + a finding that changes the slice)

A6 asks "this TRIGGER fired on something — did we say what?" **A7 asks the
same question one direction over: this ACTION/COST clause names an event
verb — did we say it produces anything?** Built before any emitter, on the
same reasoning that justified A6: the UNCLASSIFIED stratum cannot see a
clause that has `target_type` and `restriction` and is missing exactly one
field, because `confidence: RULE` only means "something was extracted."
A6 found ~2,000 invisible findings on first run for that reason.

**Design: `event` is reused, direction derived from `type`.** No second tag
key. A TRIGGER's `event` is what it listens FOR; an ACTION's or COST's is
what it CAUSES, and `type` already separates them. This composes rather
than adding a primitive, and `validate_corpus_invariants.py` already
permits it — A5 type-restricts `phase`/`whose_turn` (TRIGGER),
`cost_components` (COST) and `is_mana_ability` (ACTION), and `event` is
deliberately absent from that list. The `keyword` widening in the
2026-07-27 sweep is the direct precedent: same key, wider clause-type
domain, no parallel key. Polarity is also derived from the pipeline's
strongest field — type_classifier is 158/159 on gold.

**REPLACEMENT is scoped out entirely**, not half-modelled. It is genuinely
bidirectional ("If a creature would die, exile it instead" CONSUMES
zone_change(BF,GY) and PRODUCES zone_change(BF,EXILE)), so one key plus
type-derived polarity cannot hold both. It is the one clause type where a
second key would earn its keep, scoped to one type rather than becoming the
global design.

### A7 is not a positive control yet, and must not become one by accident

Running it under `--gold` reports 25 findings across 17 cards. **That is not
the check being wrong**, which is what a red positive control is supposed to
mean. Gold annotates `event` on TRIGGER clauses only — 7 of them — and on
**zero** ACTION/COST clauses, so there is no ground truth for A7 to be
checked against. A7 is therefore excluded from a bare `--gold` run via
`_NOT_YET_GOLD_CONTROLS` (still runnable as `--gold --check=A7`), because
letting it fire would destroy the signal for every other check in the suite.
Its current gold output IS the gold-annotation worklist for when the
emitter lands — including Cabal Therapy's flashback sacrifice and
Victimize's standalone one.

### Sizing: 13,607 producer clauses, 11,578 ACTION / 2,029 COST

Slice-scoped events only: TOKEN_CREATED **3,240**, SACRIFICE **2,857**,
LIFE_GAINED 170, LEAVES_BATTLEFIELD 120, LIFE_LOST 85, ETB 31, DIES 14,
PUT_INTO_GRAVEYARD 1 — **6,518** clauses. Out-of-slice but flagged: DRAW
3,216, DISCARD 1,462, CAST 1,237, DAMAGE_DEALT 564, SCRY 410, SURVEIL 201.

The COST/ACTION split matters for build order and confirms the brief's §3:
SACRIFICE is **1,704 COST vs 1,200 ACTION** — the only event that is
majority-cost — against Spellbook's 63,242 of 76,997 SACRIFICE steps coming
from cost steps. TOKEN_CREATED inverts it completely (35 COST / 3,205
ACTION).

**A7's total is a LOWER BOUND, never a coverage claim.** It can only flag
text matching a pattern `_EVENT_MAP` already has, so `destroy` is invisible
to it — there is no DESTROY pattern, only DIES via `\bdies?\b` — as are the
deliberately-deferred events (TAP/UNTAP/MANA_ADDED, EXILE, RETURN_TO_HAND,
MILL, COUNTER_ADDED, SEARCH_LIBRARY).

### The finding: DIES and LEAVES_BATTLEFIELD have ZERO genuine producers

Both populations are small enough to read end to end, and doing so is the
substantive result of this pass. **Not one of the 14 DIES and not one of the
120 LEAVES_BATTLEFIELD producer clauses is a real producer.**

DIES (14), every one a false positive in one of four ways:
- **`die` the OBJECT, not the verb** — `roll a six-sided die` (Velukan
  Dragon, Arden Angel), `Roll the planar die` (Fractured Powerstone), Mr.
  House. `\bdies?\b` matches "die".
- **an ability NAME containing "Die"** — The Golden Throne's `A Thousand
  Souls Die Every Day`.
- **delayed/granted TRIGGER text typed ACTION** — `Until end of turn,
  whenever a creature you control dies` (Waltz of Rage, Infested Thrinax,
  Shriveling Rot, Electric Seaweed). Real event, but CONSUMER polarity;
  type-derived polarity is wrong here.
- **splitter fragments of trigger text** — Valkyrie's Call, The Great Goblin.

LEAVES_BATTLEFIELD (120): **115 are `until X leaves the battlefield`** — a
DURATION on an exile effect (`exile target creature until this creature
leaves the battlefield`, Trapjaw Tyrant), not a produced event. The
remaining 5 are delayed/granted trigger text.

**Why this matters more than the counts.** MTG oracle text never says a
permanent "dies" or "leaves the battlefield" as an action a card performs —
those are always *consequences* of sacrifice, destruction, or damage. So the
zone lattice is not an optimization that improves recall; it is the **only**
path by which any DIES or LEAVES_BATTLEFIELD consumer ever acquires an
inbound edge. This was reached independently of the brief's §3 argument
(3.2% LTB prose mention over 62,434 variants) and agrees with it.

Three emitter rules follow, all confirmed against real cards:
1. `\bdies?\b` must not match the noun — exclude `(sided|planar|the) die`
   and `roll ... die`. **This is a live bug in shipped code, not only a
   producer-side concern**: one TRIGGER clause already mis-emits DIES today
   (Netherese Puzzle-Ward, `Whenever you roll a die's highest natural
   result`) out of 1,089 DIES emissions. Small, but real, and it grows to
   5+ the moment producers emit.
2. `until ... leaves the battlefield` is a duration; exclude `until`-scoped
   matches from production.
3. A clause whose text contains `when`/`whenever` is quoting or delaying a
   TRIGGER even when typed ACTION — do not treat it as a producer.

### Defect found and fixed in A7 itself before commit

The first `_strip_quoted` removed only BALANCED quote pairs, which is the
wrong model: clause spans routinely END mid-quote because the splitter cuts
inside a granted ability (`It gains "When this creature dies, draw a card`,
Clavileno). **146 producer clauses leaked a grantee's event into the outer
clause** that way. Now truncates at the first orphan quote too — the
conservative direction, since it can only discard text inside a quotation.
Effect: DIES 18 -> 14, SACRIFICE 2,904 -> 2,857, total 13,654 -> 13,607,
deliberate quoted-only exclusions 175 -> 222.

**Verified:** all 6 gold validators at exact baseline (36/36 F1 1.000,
62/62, 158/159, 145/159, 29/30, 0 problems); both `--gold` positive controls
clean (6x PASS, 3x PASS); corpus A1 PASS, A2 PASS, A3 28, A4 24, A5 33, A6
366 all unchanged; 0 crashes / 101,741 clauses / 29,601 cards; snapshot
identical. A7 adds a check and changes no pipeline output.

---

## 2026-07-31, same session — `\bdies?\b` matched the NOUN (RESOLVED, own commit)

Pulled forward ahead of the producer emitter deliberately, for snapshot
attribution: the emitter's diff will be thousands of clauses, and a 5-card
correction buried inside it is unattributable afterwards. `check_corpus_
snapshot.py`'s own rule is that a red result must be *explained*, and two
changes in one commit means two explanations tangled together.

**The defect.** `die` is a noun in MTG (the polyhedron) and `\bdies?\b`
matched it. Five live cards after reminder stripping — Velukan Dragon,
Arden Angel, Fractured Powerstone, Mr. House (`roll a six-sided die`),
Netherese Puzzle-Ward (`roll a die's highest natural result`; `\bdie\b`
matches inside `die's` because the apostrophe is a word boundary). Seven
raw, but Pokey and Critical Hit are parenthetical-only and the splitter
already eats them.

**One is shipped, four are latent.** Netherese Puzzle-Ward is a TRIGGER and
mis-emitted DIES today, 1 of 1,089 emissions. The other four are ACTION
clauses that emit nothing yet and would have become false *producers* the
moment producer emission landed.

**Fixed by lookbehind, NOT by dropping `s?`.** The optional `s` is
load-bearing — it is the A6 plural-verb widening ("Whenever one or more
creatures you control die") and dropping it would silently undo that fix.
The noun always sits behind a determiner or size adjective and the verb
never does, so `(?<!\ba )(?<!\bthe )(?<!-sided )(?<!planar )` separates
them.

### The `\b` is not decoration — the unguarded version regressed 8 cards

`(?<!a )` tests two CHARACTERS, so it also blocked every subject whose name
merely ENDS in "a": Cormela, Keiga, Kura, Elenda, Orca, Child of Alara,
God-Eternal Oketra, The Balrog of Moria. All eight silently lost their
death trigger.

**How it was caught matters.** The emission count alone showed 1,089 ->
1,083, a net -6 that looks like a plausible over-count of five known dice
cards — it would have passed a casual read. It was caught by diffing
OLD-matched vs NEW-matched spans across the whole corpus, which showed 13
affected clauses, not 5. Anchoring to `\b` keeps the article sense (a space
precedes the "a" in `roll a die's`) and releases the name sense (no
boundary inside `Cormela`). Final: exactly the 5 intended cards, DIES
emissions 1,089 -> 1,088.

### No would/did discriminator, and that was checked rather than assumed

`would ... die` is the semantically heavier population — 86 cards, 17x the
dice sense, near-uniformly "If that creature would die this turn, exile it
instead" (Anger of the Gods, Bleed Dry, Torch the Tower, Vren, Anafenza,
Agate Assault). Tagging the would-form indistinguishably from the did-form
would let the graph match Rest in Peace to a sac outlet as a death PAYOFF
rather than a death INTERCEPTOR — a structurally false edge that produces a
wrong explanation which *looks right*, so no false-positive rate would
catch it. That is precisely what T3 exists to test.

**Query run before writing the fix: all 86 type REPLACEMENT, one clause per
card, zero TRIGGER and zero CONDITION.** So `clause_type` ALREADY encodes
the distinction the CDL spec draws as `AS_DIES` vs `WHEN_DIES` and XMage as
`DESTROY_PERMANENT` vs `DESTROYED_PERMANENT` — derived from a field we
already have, exactly as producer/consumer direction is. No new tag key, no
new event value, no discriminator. Had any clause typed TRIGGER or
CONDITION, that residue would have been a real conflation and would have
had to land in this same commit.

**Verified:** 6 gold validators at exact baseline; both `--gold` controls
clean (6x/3x PASS); A1 PASS, A2 PASS, A3 28, A4 24, A5 33 unchanged; 0
crashes / 101,741 clauses; snapshot diff was exactly 1 card (Netherese
Puzzle-Ward) at +0 clause delta, then regenerated clean.

**A6 moved 366 -> 367, and the +1 is the correct outcome, not drift.**
Netherese Puzzle-Ward's TRIGGER previously carried a WRONG event; it now
carries none, because no `DIE_ROLLED` event exists in the vocabulary. A6 is
the "a trigger fired and we never said on what" queue, so removing a wrong
answer must raise it by exactly one. The four ACTION cards do not appear in
the snapshot diff at all — they emitted nothing before and emit nothing
now; the fix is latent for them until producers emit.

---

## 2026-07-31, same session — E2's blind half: spans that BEGIN inside a quote (A7 guard + a measurement method correction)

The earlier `_strip_quoted` fix handled spans that END mid-quote, where an
orphan opening quote survives in the span and is locally detectable. **The
symmetric case is not detectable locally at all**: when the splitter cuts
*after* an opening quote, the continuation fragment carries no quote
character, so nothing in the clause says it is inside a granted ability.

Real examples, all ACTION, all currently invisible:
- `Hold for Ransom's controller sacrifices it and draws a card` -> SACRIFICE, DRAW
- `Create a token that's a copy of this creature, except it has haste` (Splinter Twin) -> TOKEN_CREATED
- `It deals damage to any target equal to 1 plus ...` (Food Fight) -> DAMAGE_DEALT
- `Scry 1` (Oracle's Insight) -> SCRY

**Measured: 390 producer spans open inside a granted ability, 64 of which
would emit an event.** 0.47% of the flagged population, but it includes 3
SACRIFICE and 1 DIES -- slice-critical, and each would be a false producer
EDGE rather than merely a bad tag.

### The first measurement method was wrong, and the error is worth recording

The obvious implementation -- count quote characters in
`card['oracle_text']` before the span's offset -- is unreliable: **724 of
the 1,773 quote-bearing cards (41%) carry a quote inside PARENTHETICAL
REMINDER TEXT**, which the splitter never emits as a clause. Greta,
Sweettooth Scourge is typical: `(It's an artifact with "{2}, {T}, Sacrifice
this token: You gain 3 life.")`. Raw-text parity therefore counts quotes
the pipeline never saw.

Corrected by counting parity over the CONCATENATED CLAUSE SPANS in document
order -- exactly the text the pipeline produced, with reminder text absent
by construction. Both methods were then run and agree (394/64 raw vs 390/64
spans), which is the actual reason to trust the number; the agreement is
what shows the reminder-text contamination did not happen to matter here,
rather than an assumption that it wouldn't.

### Guard added to A7; the durable fix belongs in the splitter, NOT here

A7 now tracks quote parity per card and skips continuation spans. Sizing
drops 13,607 -> **13,539** (11,510 ACTION / 2,029 COST), with 221
quoted-only and 65 continuations excluded.

**The emitter cannot reuse this.** `extract_tags(text, clause_type, ...)`
receives a clause in isolation -- verified, a clause record carries only
`text_span`/`type`/`tags`/`values`/`confidence`/`_type_matched`, no offset
and no quote context. A7 can do this only because `H.iter_pipeline_output`
hands it the whole card.

**PROPOSAL, not implemented -- needs a ruling before anyone writes it.**
The structural fix is for `clause_splitter` to mark clauses originating
inside a quoted granted ability, so every downstream consumer reads one
flag instead of re-deriving position. Squirrel Nest shows why the splitter
is the right layer: it currently cuts `Enchanted creature has "{T}` as a
COST clause -- splitting on the colon INSIDE the quote -- and orphans
`Create a 1/1 green Squirrel creature token."` as a bare ACTION. The
splitter is the only stage that knows it made that cut. This is a schema
addition (a clause field, or a `segment_kind` value) and per standing
practice it is proposed here rather than invented; it also touches the one
stage sitting at macro F1 1.000, so it wants a deliberate decision, not a
drive-by.

### Two A7 additions from the same review

**Graduation criterion now sits next to `_NOT_YET_GOLD_CONTROLS`**: remove
A7 the day gold annotates producer-side `event`. A parking lot with no
stated exit becomes permanent by default, and this suite's whole value is
that a red control means something.

**The 25 gold findings are CANDIDATES TO ADJUDICATE, not known-missing
annotations**, and two are settled as the template. Cabal Therapy: already
ruled by #3b, its flashback sacrifice carries effect-shaped tags and the
event is that same ruling one field over. Victimize: the arguable kind, and
`_decisions.synergy_vs_rules_accuracy_tiebreak` settles it -- the
rules-accurate reading calls the standalone `Sacrifice a creature` an
incidental cost, the synergy-relevant reading calls it the card's whole
point, policy says synergy wins, so it should be annotated. Adjudications
get recorded as they are made, not afterwards.

**Verified:** 6 gold validators at exact baseline; both `--gold` controls
clean (6x/3x PASS) and A7 confirmed absent from a bare `--gold` run; A1
PASS, A2 PASS, A3 28, A4 24, A5 33, A6 367 all unchanged; snapshot
identical. A7 is a check -- no pipeline output changed.

---

## 2026-07-31, same session — COST-side producer emission LANDED (1,903 cards)

First stage of the producer/consumer slice. COST clauses now emit `event`,
reusing the same key with direction derived from `clause_type`. Build order
was decided by measurement, not assumption: SACRIFICE is the only
majority-COST event (1,704 COST vs 1,200 ACTION at A7 time), matching
Spellbook's 63,242 of 76,997 SACRIFICE steps being cost steps.

**Policy basis, not a new decision.** `_decisions.synergy_vs_rules_accuracy_tiebreak`
already ruled for Cabal Therapy (#3b) that a sacrifice cost IS the card's
synergy rather than a payment, and gave it effect-shaped tags on that basis.
This extends that ruling from the keyword-cost line to ordinary COST
clauses; the produced event is the same ruling one field further.

### `_COST_PRODUCIBLE` — a cost can only produce what a cost can PAY

`{SACRIFICE, DISCARD}`. A semantic constraint, not a convenience filter, and
validated against the corpus before being written — every event it excludes
was read and is a false positive with a traced cause:

| excluded | n | why |
|---|---|---|
| TOKEN_CREATED | 34 | **all 34 read**; every one a mis-typed ACTION (`create a 1/1 red Mercenary creature token with "{T}` — Prosperity Tycoon, Ertha Jo, Prickly Pair, We Ride at Dawn). Not one is a real cost. |
| ETB | 7 | mis-typed effect text — `You may have this creature enter as a copy ... except it has "{T}` (Mercurial Pretender, Gigantoplasm, Sakashima, Evil Twin), `it enters with a +1/+1 counter` (Anavolver, Degavolver) |
| ATTACKS/BLOCKS | 2 | `Enchanted creature can't attack or block and has "{7}` — a PROHIBITION, mis-cut besides (Hold for Ransom, Heliod's Punishment) |
| DIES | 1 | the ability NAME `A Thousand Souls Die Every Day` (The Golden Throne). Its SACRIFICE is correct and still emits; only the spurious DIES drops. |
| DRAW | 1 | the ability NAME `Draw Arcanum` (Urianger Augurelt) |
| CAST | 1 | Light Up the Night's flashback line |

All 46 trace to the same root cause: **the splitter cutting on a colon
INSIDE a quoted granted ability**, which types effect text as COST. They are
real findings of a different kind and stay visible in A7 as `excluded,
unpayable COST` rather than being silently dropped — but they are not event
gaps and never will be, so counting them as such would give A7 a permanent
un-closeable floor.

**An em-dash "ability name" guard was considered and REJECTED.** Only 2 of 7
dash-prefixed matches are genuine ability names; the other 5 are hyphens
inside card names (`{2}, Sacrifice ED` from ED-E, `Sacrifice Spectacular
Spider` from Spider-Man, `Sacrifice a non`). A general guard would have
destroyed real costs to fix 2 clauses. Those 2 are instead handled by
`_COST_PRODUCIBLE` as a side effect, and documented.

**DISCARD is included on evidence, not symmetry** — sampled and all genuine
costs (`{2}{R}, {T}, Discard a card`). It sits OUTSIDE the graph slice's
declared event scope, so the slice will not consume it yet; suppressing a
correct tag to match a consumer's current appetite would be the wrong kind
of scoping.

**Multi-event holds on the producer side**: 17 COST clauses emit two events,
nearly all `Discard a card, Sacrifice this creature` (Insolent Neonate,
Bomat Courier, Diamond Lion, Masked Meower), ordered by position exactly as
the TRIGGER branch orders compound triggers.

**Guards that do NOT fire on COST**, measured: `until ... leaves the
battlefield` (0 — an ACTION-side shape only) and continuation spans (0).
`when/whenever` fires once (Skeletonize, itself a mis-typed clause) and
quoted-only 38. The until-guard is therefore deliberately NOT implemented in
the COST path; it belongs to the ACTION stage.

### Gold: two adjudications recorded, not assumed

`strip_granted_ability_text` moved from `validate_corpus_invariants.py` into
`tag_extractor.py` (the emitter needs it and the validator now imports it) so
there is exactly one definition — same discipline as sharing `_EVENT_MAP`.

Two gold COST clauses gained `event`, dropping tag_extractor 145 → 143 until
gold was annotated — i.e. the pipeline was briefly AHEAD of gold, the
expected shape for a deliberate capability addition:

- **Cabal Therapy** `Flashback—Sacrifice a creature` → SACRIFICE. **SETTLED,
  not arguable** — #3b already ruled this sacrifice is the card's synergy.
- **Myriad Landscape** `{2}, {T}, Sacrifice this land` → SACRIFICE. **The
  arguable kind**, resolved by the tiebreak: the rules-accurate reading calls
  it an incidental price for the ramp, the synergy-relevant reading calls it
  a real sacrifice a death/LTB payoff can consume, and policy says synergy
  wins. Same shape as Victimize's standalone `Sacrifice a creature`. Note the
  event is a property of the WHOLE cost clause — `{2}` and `{T}` produce
  nothing and are not separately tagged.

Both adjudications are written into the gold clauses' own `note` fields, as
they were made rather than afterwards.

**Verified:** all 6 gold validators back to exact baseline after annotation
(36/36 F1 1.000, 62/62, 158/159, **145/159**, 29/30, 0 gold-schema problems);
both `--gold` positive controls clean (6× PASS, 3× PASS); 0 crashes /
101,741 clauses / 29,601 cards; corpus A1 PASS, A2 PASS, A3 28, A4 24, A5 33,
A6 367 **all unchanged** — note A5 in particular, which confirms `event` on a
COST clause violates no co-occurrence rule. A7 COST population **2,029 → 0**
(46 reclassified as unpayable), ACTION untouched at 11,510.

**Snapshot: 1,903 cards changed, 0 added/removed, every one a `+0` clause
delta** — tags-only, exactly right for a tag-emission change. A 15-card
RANDOM spot-check (`random.seed(42)` over the changed set, not cherry-picked)
was correct in all 15: Boros Locket, Slobad, Aetherjacket, Liliana's Steward,
Heart of Ramos, Rakdos Riteknife, Fungus Elemental, Thelonite Monk, Felidar
Cub, Eerie Gravestone, Nemata (both cost lines), Engineered Explosives and
Reckless Reveler all SACRIFICE; Pardic Lancer and Skirge Familiar DISCARD.
Snapshot regenerated and re-verified clean.

### Reconciliation, so two true numbers do not look contradictory later

**1,704** (A7) counts DISTINCT COST CLAUSES across 29,601 cards. **63,242**
(`spellbook_chains.md`) counts sacrifice-from-cost STEP OCCURRENCES across
103,536 Spellbook variants. Different denominators entirely — the eval should
exercise the same ~1,700 clauses many times over. The final emitting figure
is 1,660 SACRIFICE + 337 DISCARD (17 clauses carry both), lower than 1,704
because A7's original count predated the continuation and unpayable-COST
guards.

### Still open

ACTION-side emission (11,510 clauses) is next and is the larger half. The
splitter-flag proposal for quoted continuations remains unruled; until it
lands, 64 producer clauses corpus-wide will attribute a grantee's event to
the outer clause, and 46 mis-typed COST clauses will keep their wrong type.

---

## 2026-07-31, same session — LIFE_GAINED/LIFE_LOST matched only the BARE form (RESOLVED, own commit)

**The largest single coverage gap found this session, and it broke the graph
slice's own worked example.**

`\bgains? life\b` and `\bloses? life\b` match only the bare form. MTG's
DOMINANT templating puts the amount in between, and every one of these was
invisible:

```
you gain 1 life                          each opponent loses 3 life
target player loses X life               gain that much life
loses 3 or more life                     lose all life
```

**Measured gap: 1,431 LIFE_GAINED + 928 LIFE_LOST clauses**, overwhelmingly
ACTION (1,408 and 908) — i.e. almost entirely PRODUCER-side, which is
exactly why the trigger-only era never surfaced it.

### The one clause that matters most

**Zulaport Cutthroat** — `each opponent loses 1 life and you gain 1 life` —
emitted **NEITHER** event. That is the producer at the centre of the slice
brief's own worked chain (Shadowborn Apostle → Zulaport → Exquisite Blood →
Sanguine Bond, §5 T6). The chain had no life-loss edge to match on at all.

The brief's §5 flagged a *different* trap on this same card ("Zulaport
causes life LOSS, not damage — if your emitter produces DAMAGE here you'll
have masked a bug"). The real defect was worse and adjacent: the emitter
produced *nothing*.

### Why no existing check could have found it

- **A6 cannot see it** — these are ACTION clauses, and A6 only inspects
  TRIGGER.
- **A7 cannot see it either**, and this is A7's documented blind spot biting
  for real: A7 only flags text matching a pattern that ALREADY EXISTS, so a
  pattern too NARROW to match is invisible to it by construction. This is
  precisely the "A7's total is a LOWER BOUND, never a coverage claim"
  caveat, and it is worth noting that the caveat earned its keep within a
  day of being written.
- It was found by **hand-grading a random sample of 22 producer emissions**
  — the same Phase-5 method that has repeatedly outperformed automated
  strata on this project. Grading also turned up 2 genuine false positives
  in that sample (Seasoned Tactician's `The next time a source ... would
  deal damage`, a replacement CONDITION; Pyrrhic Blast's `As an additional
  cost to cast this spell`), both recorded for the ACTION emitter.

### The fix

```python
(re.compile(r"\bgains?\b(?:\s+[\w'/+-]+){0,3}?\s+life\b", re.I), 'LIFE_GAINED'),
(re.compile(r"\blos(?:e|es)\b(?:\s+[\w'/+-]+){0,3}?\s+life\b", re.I), 'LIFE_LOST'),
```

The `{0,3}` token window is sized from the observed forms, non-greedy, and
restricted to word-ish tokens so it cannot run across a sentence. Verified
NOT to match `loses the game` or `gain control of target creature`.

**Own commit, per the snapshot-attribution rule** that governed the `dies?`
fix: a 2,400-clause pattern correction buried inside the forthcoming
11,349-clause ACTION emission diff would be unattributable afterwards.

**Verified: 0 REGRESSIONS** — every clause the old patterns matched, the new
ones still match (checked by explicit old-vs-new diff across all 101,741
clauses, the same method that caught the `(?<!a )` name-ending-in-a
regression earlier today). 2,400 new matches: 1,416 LIFE_GAINED ACTION, 935
LIFE_LOST ACTION, 32 STATIC, 8 REPLACEMENT, 5 CONDITION, 3 TRIGGER, 1
CHOICE.

All 6 gold validators at exact baseline (36/36 F1 1.000, 62/62, 158/159,
145/159, 29/30, 0 problems); both `--gold` controls clean (6× PASS, 3× PASS);
0 crashes / 101,741 clauses; A1 PASS, A2 PASS, A3 28, A4 24, A5 33 unchanged;
**A6 367 → 366** (one eventless TRIGGER resolved; the other two TRIGGER gains
already carried a compound event so were never in the queue).

**Snapshot: 3 cards** — Wax-Wane Witness, Ob Nixilis Captive Kingpin,
Moonstone Harbinger — all `+0` clause delta. Only 3 because the other 2,397
matches are on ACTION/STATIC clauses whose branches do not emit `event` yet.
That is the whole argument for the separate commit: the diff is 3 cards and
fully explainable, instead of vanishing into thousands.

---

## 2026-07-31, same session — `_find_cost_colon` ignored quotes (RESOLVED; shared `parser.py`, CDL baseline restated)

**Root cause of three separately-measured symptoms, fixed in one place.**

`_find_cost_colon` tracked PARENTHESIS depth but not QUOTE state, so the
colon inside a GRANTED ability was taken as the outer line's cost/effect
colon:

```
Cryptolith Rite:  Creatures you control have "{T}: Add one mana of any color."
                  -> cost = 'Creatures you control have "{T}'     (!)
```

`Creatures you control have "{T}` ends in a mana symbol, so it satisfies
`_looks_like_cost` and the line was classified ACTIVATED. It is a STATIC
ability-GRANTING effect; the colon is the grantee's.

**This supersedes the splitter-flag proposal from earlier today.** No schema
field is needed — the flag would have marked clauses as "inside a quoted
ability" so consumers could skip them, but the clauses should never have
been cut that way in the first place. Fixing the cut is strictly better than
labelling the damage, and it composes rather than adding a primitive.

### What it fixed, measured

| symptom | before | after |
|---|---|---|
| quoted-continuation E2 leaks | 65 | **9** |
| mis-typed COST clauses (`unpayable COST`) | 46 | **2** |
| A5 co-occurrence findings | 33 | **32** |
| quoted-only exclusions | 221 | 198 |
| total clauses | 101,741 | 101,422 |

322 oracle lines across 319 cards changed classification, every one an
ability-granting line: `All Slivers have "{B}: Regenerate this permanent."`
(Sedge Sliver), `Enchanted creature has "{2}, Sacrifice this creature: You
gain 2 life."` (Compulsory Rest), Magma Sliver, Phenax, Food Fight, Divergent
Growth, Jiang Yanggu.

**Snapshot: 319 cards, net −319 clauses** (221 cards −1, 46 cards −2, plus a
tail) as bogus COST/effect splits collapse back into one clause. **12 cards
GAINED clauses and all 12 were hand-read — every one an improvement**, because
the spurious inner-colon cut had been mangling the surrounding split:
Glimpse the Impossible **2 → 7** (the colon in `"Sacrifice this token: Add
{C}."` had collapsed the whole card), Skeletonize 2 → 3 (now correctly
damage / death-trigger / token-creation), Adverse Conditions 3 → 5, Princess
Yue 5 → 7, Defiling Tears, Brenard, Replicating Ring.

### CDL baseline RESTATED: 36.2% → 35.8%, and why that is not a regression

`parser.py` is shared with CDL, and the CDL full-pool clean count fell
**10,825 (36.2%) → 10,708 (35.8%), −117 cards**. Ruled by Nick, 2026-07-31,
with the trade stated first: **keep the fix, correctness over the metric.**

The reasoning matters more than the number. Those 117 cards were "fully
clean" *because CDL had an encoding for the WRONG reading* — it could encode
Cryptolith Rite as an activated ability with cost `Creatures you control have
"{T}`, and could not encode it as the ability-granting STATIC line it
actually is. The 36.2% baseline was therefore partly built on a
misclassification. The drop **exposes a pre-existing CDL gap rather than
creating one**, and that gap is now visible instead of hidden inside a
headline number.

`check_confirmed_encodings.py` stays **42/42** — the hand-verified ground
truth is entirely unaffected, which is the strongest evidence that this
moved a coverage statistic and not correctness.

**NEW CDL KNOWN GAP, not fixed here:** CDL has no encoding for
ability-granting STATIC lines (`<subject> ha(s|ve) "<ability>"`). ~319 cards
present it; 117 of them previously passed only via the misclassification.
This is CDL work, out of the graph slice's scope, and is logged rather than
attempted.

**Doc baselines updated** in `clause_pipeline_handoff.md`'s verification
block and flagged in `Handoff.md`. Anything still quoting 36.1%/36.2% for the
CDL pool predates this commit.

**Verified:** all 6 gold validators at exact baseline (36/36 F1 1.000, 62/62,
158/159, 145/159, 29/30, 0 problems) — note clause_splitter holds F1 1.000,
which was the specific risk of touching this path; both `--gold` controls
clean (6× PASS, 3× PASS); 0 crashes / 101,422 clauses / 29,601 cards; A1
PASS, A2 PASS, A3 28, A4 24, A6 366 unchanged, A5 33 → 32. Snapshot
regenerated and re-verified clean.

---

## 2026-08-01 — DAMAGE_DEALT had the SAME numeral gap as the life events (RESOLVED, own commit)

Fifth instance of one recurring bug shape: **a regex matching the wrong
sense, or too narrow a sense, of a word**. `deals? damage` required the
verb and noun to be adjacent, so every amount-carrying form was invisible:

```
deals 1 damage to each of up to two target creatures   (Cast into the Fire)
deals 3 damage to target creature                      (Goblin Barrage)
deals X damage to target creature                      (End-Blaze Epiphany)
```

**2,370 clauses**: 2,271 ACTION, 69 STATIC, 13 REPLACEMENT, **13 TRIGGER**,
4 CONDITION. The 13 TRIGGER are shipped-wrong today; the ACTION mass is
latent until producer emission covers ACTION.

Found by hand-grading a random 60 of would-be ACTION emissions — Cast into
the Fire surfaced as a *card-name* false positive for CAST, and reading it
showed its damage clause emitted nothing at all.

### A number I published and then had to correct

An initial probe reported **3,127 clauses / 696 TRIGGER**. That was wrong, and
wrong for an instructive reason: the probe's filler token allowed `combat`,
so it counted `deals combat damage to a player` clauses as misses when
COMBAT_DAMAGE_DEALT already handles them correctly. **The probe contained the
exact bug the real fix has to guard against.** True figures are 2,370 and 13.

### The guard that makes it safe

```python
(?:\s+(?!combat)[\w{}/+-]+){0,3}?
```

Without `(?!combat)` the `{0,3}` window swallows "combat" as an ordinary
token and then matches the bare `damage` branch, **bypassing the negative
lookahead that keeps "deals combat damage to a player" exclusively
COMBAT_DAMAGE_DEALT** — i.e. the widening would silently undo the very
distinction the original pattern existed to protect.

COMBAT_DAMAGE_DEALT is deliberately NOT widened: measured, a numeral never
precedes "combat damage" anywhere in the corpus (0 clauses), so it has no gap.

**Verified: 0 regressions** by explicit old-vs-new diff across all 101,422
clauses, and the combat/non-combat split checked case by case ("deals combat
damage to a player" -> CDD only; "...to a creature" -> DD only). 6 gold
validators at exact baseline; both `--gold` controls clean; 0 crashes; A5 32
unchanged; **A6 366 -> 358** (13 TRIGGER gained the event; 8 had been
eventless, 5 already carried another). **Snapshot exactly 13 cards, all +0
clause delta.**

---

## 2026-08-01 - ACTION-side producer emission LANDED; T6 closes

Second and larger half of the producer/consumer slice. 13,899 ACTION clauses
now emit `event`, same key, direction from clause_type.

THE WORKED CHAIN CLOSES. Every edge in the brief's T6 example now exists:
  Shadowborn Apostle  COST    -> SACRIFICE            (the producer IS the cost)
  Zulaport Cutthroat  TRIGGER -> DIES                 (matches via sacrifice subsumes dies)
                      ACTION  -> [LIFE_LOST, LIFE_GAINED]
  Exquisite Blood     TRIGGER -> LIFE_LOST  -> ACTION LIFE_GAINED
  Sanguine Bond       TRIGGER -> LIFE_GAINED -> ACTION LIFE_LOST
Both traps the brief flagged are handled: the producer is a COST clause, and
Zulaport emits life LOSS rather than DAMAGE.

_ACTION_PRODUCIBLE is an EMPIRICAL gate, not a semantic one -- an action can
cause almost anything, so an event joins the set only if a hand-graded random
sample found it clean. Everything excluded was measured:

LATTICE-ONLY CONSEQUENCES, graded exhaustively rather than sampled -- DIES
0/14, LEAVES_BATTLEFIELD 0/120 (115 are "until X leaves the battlefield", a
DURATION), ETB 0/23, BECOMES_TARGET 0/1, COMBAT_DAMAGE_DEALT 0/3. 157 clauses
read, ZERO genuine producers. These are consequences, not actions: no card
"dies" or "enters" as something it does. This is the finding that makes the
zone lattice load-bearing rather than an optimisation -- a DIES/LTB/ETB
consumer can never get an inbound edge from surface text, only from
subsumption and the token_created => zone_change(*, BATTLEFIELD) entailment.
ETB is the neatest case: where a card really does cause something to enter,
it is creating a token, and TOKEN_CREATED already covers it.

MEASURED DIRTY, all outside the slice's declared scope so excluding them
costs nothing: CAST ~70% FP over 1,209 (mana restrictions "Spend this mana
only to cast", cost definitions "As an additional cost to cast this spell",
timing rules, count references -- only "you may cast X", 373, is real);
ATTACKS ~33% over 91 ("can attack as though it didn't have defender" is a
PERMISSION); BLOCKS ~25% over 63; BECOMES_BLOCKED 3/9. Each needs its own
shape pass.

Guards: quoted granted-ability text (E2), when/whenever (a delayed or quoted
TRIGGER even when typed ACTION), and until-X-leaves-the-battlefield
(duration). The until guard lives only on the ACTION path -- measured to fire
0 times on COST. STATIC and REPLACEMENT share this code tail and neither
emits: a continuous effect is not an occurrence, and REPLACEMENT is
bidirectional.

Gold: 36 ACTION clauses annotated, each READ and confirmed correct by
inspection rather than copied from pipeline output -- gold rubber-stamping
the pipeline would destroy its value as independent ground truth. Policy
recorded as _decisions.producer_side_event_emission. Validators returned to
exact baseline (145/159) after annotation.

A grading-script defect corrected along the way: it matched _EVENT_MAP
against `text_span`, which is UN-masked on the way out, so card names leaked
in. Cast into the Fire / Growth Cycle / Enter the God-Eternals were reported
as card-name false positives and are not -- clause_pipeline already masks
names before any stage runs. Real random-60 FP is 3/60 = 5.0% (Wilson 95% CI
[1.7%, 13.7%]), not 4/60, and no card-name guard is needed.

Verified: 6 gold validators at exact baseline, both --gold controls clean, 0
crashes / 101,422 clauses, A1 PASS/A2 PASS/A3 28/A4 24/A5 32/A6 358 all
unchanged. A7 ACTION 11,510 -> 1,650; that residue is deliberately left
flagged, since unlike the COST case it is genuinely unfinished work
(CAST/ATTACKS/BLOCKS) rather than semantically impossible output. Snapshot
10,959 cards, 0 added/removed, every one +0 clause delta; 18-card random
spot-check (seed 99) correct in all 18.

Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>

---

## 2026-08-01 - DESTROY added as a first-class CAUSE (not a synonym for DIES)

Required by the zone lattice. `destroy` and `sacrifice` are DISJOINT SIBLINGS
under `zone_change(BATTLEFIELD, GRAVEYARD, cause=?)`, per CR 701.21a --
"sacrificing a permanent doesn't destroy it, so regeneration or other effects
that replace destruction can't affect this action." A lattice placing
sacrifice under destroy is wrong, and emitting DIES here would erase the
distinction before the lattice ever sees it. That is T2.

Destroy is also an ATTEMPT, not an outcome: `destroy => dies` holds only when
the move lands (indestructible, regeneration, replacement-to-exile all break
it). That conditionality belongs on the lattice EDGE, which is exactly why
the emitter stays surface-faithful and tags what the card SAYS. XMage models
this correctly (fires DESTROYED_PERMANENT only inside `if
(moveToZone(GRAVEYARD, ...))`); Forge fires `Destroyed` before the move and
gets it wrong. That is T3.

ACTIVE VERB ONLY, on measurement. `destroys?` = 1,647 ACTION clauses,
1,639 after guards, no collision with "indestructible" in any clause.
`destroyed` deliberately NOT matched: its 30 ACTION instances are COUNT
REFERENCES ("You gain 2 life for each permanent destroyed this way" --
Fracturing Gust, Culling Ritual, Stench of Evil), not productions.

Passed the same empirical gate as the rest of `_ACTION_PRODUCIBLE`: a random
16 graded **16/16 clean** (Rip Apart, Wispmare, In Garruk's Wake, Harsh
Mercy, Spider Food, ...).

**LOGGED, not fixed -- the PASSIVE consumer form is a separate gap.**
"Whenever a noncreature artifact is sacrificed or destroyed" (Jaws,
Relentless Predator) emits nothing for EITHER event, because
`sacrifices?` does not match "sacrificed" and `destroys?` does not
match "destroyed". This is the same wrong-word-sense family that has now
appeared five times; it is consumer-side and wants its own pass.

**Verified:** 6 gold validators at exact baseline after annotating 10 gold
clauses (each read: Austere Command x4, Requisition Raid x2, Elspeth,
Ruinous Wrecking Crew, Engulfing Slagwurm, Unfortunate Accident); both
`--gold` controls clean; 0 crashes / 101,422 clauses; A5 32 unchanged, A6 358
-> 357. Snapshot 1,558 cards, all +0 clause delta.

---

## 2026-08-01 - PUT_ONTO_BATTLEFIELD, the missing ETB producer; cycle recall 3.1% -> 8.1%

The single largest cause of the chain detector's low cycle recall, found by
reading missed eval variants rather than by any check.

**This corrects an earlier finding of my own.** "ETB has zero genuine
producers, 0/23 read exhaustively" was TRUE OF THE `enters?` PATTERN and
FALSE about the game concept. A card almost never causes an ETB using the
word "enter" -- it says "return it to the battlefield" or "put it onto the
battlefield". The exhaustive read that justified excluding ETB from
`_ACTION_PRODUCIBLE` was measuring the wrong text. Measured: **1,557 ACTION
clauses use this shape and only 3 of 1,606 carried ANY event.**

The diagnosis came from profiling 8 missed variants: Emiel the Blessed,
Deadeye Navigator, Luminous Broodmoth and Verdant Succession all showed
`P=[]` -- no producers at all -- because blink and recursion are written in
exactly these words.

Emitted under its OWN name rather than as ETB, which keeps the emitter
surface-faithful: the card says "put onto the battlefield", so that is what
is tagged, and `event_lattice` maps it to the SAME term as ETB --
`zone_change(*, BATTLEFIELD)` -- so the equating happens in the one module
allowed to reason about subsumption. That is what preserves clause-by-clause
auditability against oracle text.

Empirical gate as usual: random 18 graded **17/18**. The miss is a NEGATED
relative clause (Knickknack Ouphe, "put all cards revealed this way THAT
WEREN'T PUT ONTO THE BATTLEFIELD on the bottom of your library"); one
instance is too thin for a general negation guard, so it is recorded as
known residue rather than fixed speculatively.

### Eval, same seed (20260801), 3,000 slice-eligible vs 3,000 random tuples

| criterion | TP before | TP after | FP before | FP after | FP/TP before | FP/TP after |
|---|---|---|---|---|---|---|
| LINKED | 43.6% | 48.1% | 12.4% | 15.9% | 0.28 | 0.33 |
| CYCLE  | 3.1%  | **8.1%** | 0.2% | 0.5% | 0.08 | **0.06** |

The prediction made BEFORE the change was that cycle recall would rise
substantially, FP would rise too, and FP/TP was the thing to watch. All
three held: recall 2.6x, FP up but recall grew faster, so the ratio
IMPROVED. ETB is now the dominant pumped event on detected cycles (210 of
them), which confirms the diagnosis was the right one.

**Still the third pre-registered branch: recall low, FP low -> the lattice is
too narrow rather than wrong.** 8.1% on variants that are BY CONSTRUCTION
infinite loops is better, not a pass. But the direction of travel is itself
the finding: ONE missing producer nearly tripled cycle recall while the
false-positive ratio improved, which says the bottleneck is vocabulary
COVERAGE and not the representation. Both branch 2 and branch 3 therefore
point at the same next action -- extend to the section 6 deferred set, where
TAP/UNTAP/MANA_ADDED is explicitly "the single biggest deferred chunk"
(ranked #2/#9/#4 by corpus volume) and is the mechanism most combos actually
run on.

**Verified:** 6 gold validators at exact baseline after annotating 2 gold
clauses (Myriad Landscape "put them onto the battlefield tapped"; Victimize
"return the chosen cards to the battlefield tapped" -- the aristocrats
reanimation itself); both `--gold` controls clean; 0 crashes / 101,422
clauses; A5 32 unchanged, A6 357 -> 351; lattice 57 assertions and 23
hand-graded interceptor cards still passing. Snapshot 1,510 cards, all +0
clause delta.

---

## 2026-08-01 - TAP/UNTAP/MANA investigated and NOT built; the misses are structural, not vocabulary

Ran the section 6 "biggest deferred chunk" recommendation to ground before
building it, and the measurement killed it.

**The recommendation was wrong, and section 6's ranking is why.** It ranks
TAP/UNTAP/MANA_ADDED #2/#9/#4 by CORPUS EVENT VOLUME. Volume is not leverage
on this slice's recall, for two reasons measured here:

1. Mana combos are largely EXCLUDED from slice-eligibility in the first
   place -- "Infinite colorless mana" is not a slice noun -- so the events
   cannot help the metric directly.
2. Of 556 missed slice-eligible variants, only **6.7%** have the untap+mana
   loop shape at all. **46.8% contain no tap, untap or mana text whatsoever.**

There is also a structural reason the vocabulary alone would not have
worked: the corpus has **4,552 `{T}` costs against 150 tap-family TRIGGER
consumers** (TAPPED 98, UNTAPPED 31, TAPPED_FOR_MANA 21). Mana loops do not
close through triggers -- they close through COST SATISFACTION, mana
produced paying an activation cost. That is a different EDGE TYPE, not a
missing event, and the detector has no such edge.

### What the 46.8% actually need, from reading them

- **Granted abilities are engines.** Deadeye Navigator's blink lives inside a
  quoted ability it grants (`each of those creatures has "{1}{U}: Exile this
  creature, then return it..."`). E2 correctly refuses to attribute the event
  to the outer clause, but the capability is then lost entirely. Attribution
  and capability are different questions and the model currently answers only
  the first.
- **Keyword abilities encode whole engines.** Putrid Goblin profiles P=[]
  C=[] because `persist` is tagged `keyword: persist` and expands to no
  events. Same for undying, evoke, exploit, modular.
- **Trigger-meta effects are outside the model.** Panharmonicon ("that
  ability triggers an additional time") is not a producer or a consumer of
  anything; it modifies the trigger graph itself. Same category as the 415
  static locks section 6 already excluded.
- **Counter-based state locks.** Solemnity and Vizier of Remedies enable
  persist loops by preventing counters -- a static interaction, not an event.

### A window-sizing bug caught by the miss analysis

Sun Titan profiled `P=[]` while obviously being a recursion engine. The
PUT_ONTO_BATTLEFIELD window was `{0,120}` too tight at `{0,60}`: MTG
routinely puts a long qualifier between verb and destination ("return target
permanent card WITH MANA VALUE 3 OR LESS FROM YOUR GRAVEYARD to the
battlefield" is 64 chars). **198 clauses**, every one a recursion engine
(Sun Titan, Bishop of Rebirth, Muxus, Dewdrop Cure, General Leo Cristophe).
Found by the detector's own miss analysis, not by any validator -- sizing a
window by eye is now 0 for 2 this session.

### Eval after the window fix (same seed 20260801)

| criterion | before ETB | after ETB | after window |
|---|---|---|---|
| LINKED TP | 43.6% | 48.1% | **48.3%** |
| LINKED FP | 12.4% | 15.9% | 16.2% |
| CYCLE TP  | 3.1%  | 8.1%  | **8.5%** |
| CYCLE FP  | 0.2%  | 0.5%  | 0.6% |
| CYCLE FP/TP | 0.08 | 0.06 | **0.07** |

**Verified:** 6 gold validators at exact baseline (gold needed no new
annotations -- the widened window changed no gold clause), both `--gold`
controls clean, 0 crashes / 101,422 clauses, lattice 57 assertions and 23
hand-graded interceptor cards passing.

---

## 2026-08-01 - Two representation changes: granted-ability capability, keyword engines

Both live in `chain_detector`, NOT `tag_extractor`, and that placement is the
design point. ATTRIBUTION and CAPABILITY are different questions. The emitter
answers attribution and must stay surface-faithful -- it tags what the card
SAYS, which is what makes it auditable clause-by-clause against oracle text.
Capability is a property of the CARD, and a Profile is what models that.

**Granted abilities.** `strip_granted_ability_text` correctly stops an outer
clause claiming the grantee's events, but the granting card is still WHY that
ability is on the board. Deadeye Navigator forced it: its whole engine is a
blink it GRANTS, so it profiled P=[] C=[] while being one of the most common
combo pieces in the eval. Quoted text is now re-run through the full
five-stage pipeline as its own oracle text -- same stages as a printed
ability, no second divergent parser.

**Keyword engines.** persist/undying/evoke/exploit/modular are defined by the
CR as fixed trigger+effect pairs, so the capability is fully determined.
Expansions are the keywords' own reminder text (702.79a, 702.92a, 702.74a,
702.110a, 702.43a), nothing inferred. Putrid Goblin was the motivating case
-- P=[] C=[] on a standard persist combo piece. Deliberately excluded:
keywords needing game state, and pure statics.

One bug caught in the corpus run rather than the smoke test: `keyword` is
LIST-valued on cards carrying several, so the dict lookup raised
`TypeError: unhashable type: 'list'`. Normalised through the same `_events`
helper the event tags use.

### Eval, same seed 20260801, cumulative

| step | LINKED TP | LINKED FP | CYCLE TP | CYCLE FP | CYCLE FP/TP |
|---|---|---|---|---|---|
| detector as first built | 43.6% | 12.4% | 3.1% | 0.2% | 0.08 |
| + PUT_ONTO_BATTLEFIELD  | 48.1% | 15.9% | 8.1% | 0.5% | 0.06 |
| + window {0,60}->{0,120}| 48.3% | 16.2% | 8.5% | 0.6% | 0.07 |
| + granted abilities     | 57.7% | 17.1% | 9.3% | 0.7% | 0.07 |
| + keyword engines       | **62.6%** | 17.5% | **10.5%** | 0.7% | **0.06** |

**Cycle recall 3.1% -> 10.5%, a 3.4x improvement, with the false-positive
ratio unchanged at 0.06-0.08 throughout.** Every step so far has bought
recall without costing discrimination, which keeps saying the same thing:
the bottleneck is coverage, not the representation.

Still the third pre-registered branch -- 10.5% on variants that are by
construction infinite loops is not a pass. But five consecutive coverage
additions have moved it 3.4x on a flat ratio, and the remaining misses are
now dominated by things that are genuinely outside a producer/consumer model
(trigger-meta effects like Panharmonicon, counter-based state locks like
Solemnity) or need a NEW EDGE TYPE (cost satisfaction for mana loops), not
more events.

**Verified:** both `--gold` controls clean, lattice 57 assertions and 23
hand-graded interceptor cards passing, snapshot identical. Detector-only --
no pipeline output changed by either addition.
