# Clause-Splitting Pipeline — Handoff

**Read this first if you're picking up the clause-splitting work. This is a
separate initiative from CDL (see `Handoff.md`) — different files, different
design, different purpose. Don't conflate the two.**

## ⚠ Repo state — read before touching anything

**Nothing in this initiative has ever been committed.** Every file listed
below is untracked (`git status` shows `??`), including the gold set. There
is no git history to diff against and no way to recover a bad edit. Treat
that as the top risk on takeover; ask the user before assuming they want it
committed, but do not assume a mistake is undoable.

`parser.py` also carries an **uncommitted modification** — a
`strip_reminder_text` fix that is *shared with CDL*. It was verified on
both sides when made (CDL pool 36.1% → 36.2%, `check_confirmed_encodings`
41/41). Any further change to `parser.py` must re-verify both consumers,
not just this pipeline.

### File inventory

*Pipeline (the five stages, in execution order):*
`clause_splitter.py` → `type_classifier.py` → `tag_extractor.py` →
`numeral_extractor.py` → `structural_linker.py`, orchestrated by
**`clause_pipeline.py`** (`process_card` — the canonical entry point; also
a CLI: `python clause_pipeline.py "<card name>"`).

*Ground truth & vocabulary:* `clause_gold_v1.json` (31 cards / 148
clauses), `clause_vocabulary.py` (the 12 schema enums — single source of
truth, imported by both the gold checker and the corpus checker).

*Per-stage validators (run against gold):* `validate_clause_splitter.py`,
`validate_type_classifier.py`, `validate_tag_extractor.py`,
`validate_numeral_extractor.py`, `validate_structural_linker.py`,
`validate_gold_schema.py`.

*Corpus harness (added 2026-07-27):* `corpus_harness.py` (shared loading,
`is_spell`, signatures, report+exit-code), `validate_corpus_invariants.py`
(A1–A5), `validate_corpus_metamorphic.py` (B1–B3),
`validate_corpus_crossoracle.py`, `corpus_review_queue.py`,
`corpus_snapshot.py` + `check_corpus_snapshot.py`,
`crash_sweep_structural_linker.py`.

*Data:* `corpus_snapshot.json` (2 MB regression baseline, untracked —
**decide deliberately whether to commit it**; without it a future context
cannot diff against today's output). `scryfall_corpus_full.json` is
gitignored by design; regenerate with `python scryfall_import.py`.

*Design docs:* `clause-splitting-system-outline.md` (original design),
`clause_pipeline_known_issues.md` (**every open gap and why**).

## What this is

An intermediate representation between raw oracle text and an encoder —
grammatical/structural tagging instead of full CDL semantics. Feeds Arm B+
in a T4 ablation ladder (A: whole text → B: segments → B+: tagged clauses →
C: CDL). Full rationale, the original pipeline design, and the build order
are in `clause-splitting-system-outline.md` (copied into this repo from
`~/Downloads` this session — it used to only exist there, which meant no
other context could ever see it; if you're reading this, that's fixed).

The core premise: CDL's full-semantics parsing plateaus around 32-36% clean
on the real card pool (see `Handoff.md`) because it demands an exact,
executable answer for every clause. This system deliberately asks a weaker
question — WHERE are the clause boundaries, WHAT TYPE is each clause, WHAT
NUMERALS does it contain, WHAT TAGS describe it — and is fail-soft:
anything it can't classify still passes through with its embedding intact,
tagged `UNCLASSIFIED`, never blocking the pipeline.

## Current state: all 5 planned stages built and validated

All corpus figures below are from the same run: **29,601 cards → 101,709
clauses, 0 crashes** (`crash_sweep_structural_linker.py`). The clause total
moves whenever a splitter fix lands — it is not a constant, so re-measure
rather than trusting this number.

| Stage | Module | Validator | Gold accuracy |
|---|---|---|---|
| 1-3: tokenize→segment→split | `clause_splitter.py` | `validate_clause_splitter.py` | 31/31 cards, F1=1.000 |
| 6: numeral parameterization | `numeral_extractor.py` | `validate_numeral_extractor.py` | 52/52 clauses, 100% |
| 4: type classification | `type_classifier.py` | `validate_type_classifier.py` | 147/148 clauses, 99.3%* |
| 5: tag extraction | `tag_extractor.py` | `validate_tag_extractor.py` | 135/148 clauses, 91.2%** |
| 7: structural linking | `structural_linker.py` (driven end-to-end by `clause_pipeline.py`) | `validate_structural_linker.py` | 28/29 refers_to_prior clauses, 96.6%*** |

\* The one miss is VOTE_OPTIONS (Orchard Elemental), explicitly out of
scope, not a bug.
\*\* Of the 13 misses, 11 are the pre-existing cross-clause architectural
boundary (issue #8, fixed once structural_linker.py runs, confirmed by
re-running the same clauses through the full chain) and 2 are small new
residual gaps found finalizing the new gold cards (known-issues #13, #14
— Cabal Therapy's "that name" cue, Combo Attack's subject-position "each"
distributive cue) — neither was one of the three bugs this pass targeted,
left open rather than folded in.
\*\*\* The one miss is #13 above.

**2026-07-26/27, three-part pass on the same day: fix known issues → gold
expansion + schema design → fix the three bugs the new gold cards were
built to test.** #3b/#11/#12 (Cabal Therapy/Combo Attack/Unfortunate
Accident) are now RESOLVED:
- **#3b** (Flashback/Buyback/Awaken/Bestow keyword-cost lines):
  `_KEYWORD_COST_LINE` extended in `clause_splitter.py`; `tag_extractor.py`
  now gives the COST clause full effect-shaped tags when the alternative
  cost is itself a synergy-trigger verb (sacrifice/discard/pay), reusing
  `extract_tags`'s own ACTION branch rather than duplicating logic.
- **#11** (`_infer_role` whole-clause misattribution): the bare-number
  fallback in `numeral_extractor.py` now scopes role inference to a
  ±40-char window around each number's own match, not the whole clause.
- **#12** (Spree + nested quotes, two bugs): `_PLUS_MODE`'s regex now
  captures one-or-more mana-symbol groups (was capped at one, silently
  failing on `{2}{B}`-style costs and breaking Spree detection entirely);
  `clause_splitter.split_effect_text` now masks `.`/`,`/`;` inside
  double-quoted substrings before splitting and restores them after,
  mirroring the fix already applied to `numeral_extractor`/`tag_extractor`
  under issue #5.

Before that: a "fix the known issues" pass found one significant,
previously-invisible bug — `clause_pipeline.py`'s clause-ordering for
choice-header segments was wrong, silently breaking reference resolution
on every choice-header card (Wild Shape, Genku, Midnight Crusader
Shuttle, ...) run through the real driver — plus several smaller local
gaps (quoted nested-ability text leaking into the outer clause, the
number-word lexicon stopping at ten, a same-clause hypernym self-
reference false positive, Day of the Doctor's `excludes` field). That
investigation then surfaced a bigger cross-cutting fix: **`target_type`
is now compound** (`_decisions.compound_target_type` in the gold file) --
a single object with several simultaneous real types (an "artifact
creature token") gets a LIST of all of them, not one winner, because each
type carries independent synergy signal for the embedding consumer this
pipeline feeds. Retroactively applied to four existing gold cards. Also
added: `LAND` to the target_type vocabulary (was entirely missing), and a
general `_decisions.synergy_vs_rules_accuracy_tiebreak` policy — when a
rules-accurate reading and a synergy-relevant reading of the same clause
conflict, the synergy-relevant one wins (this is WHY Cabal Therapy's
Flashback-sacrifice cost carries full effect tags: the sacrifice IS the
card's synergy, not incidental to it). See known-issues for the full
account of everything above.

**Stage 7 (structural linking)** resolves what a single clause can't see:
`refers_to_prior: true` clauses' antecedents, cross-clause numeral
`binding`, distributive-chain propagation, and AND-split sibling tag
sharing. **Deliberate design choice, confirmed with the user 2026-07-26:**
it resolves to the antecedent's own **phrase** (`text_span`), not a
clause_id — the real pipeline has no clause ids at all (only the gold file
does, for annotation bookkeeping), and the consumer is an embedding
system where the referent's meaning is the useful signal, not a graph
pointer. See `structural_linker.py`'s module docstring for the full
resolution algorithm (an entity-registry walk, not a nearest-neighbor
heuristic — verified necessary because several gold cases skip past
closer candidates to the clause that actually introduced the entity).

## Corpus validation harness (2026-07-27)

Gold covers 148 of ~101,700 clauses. Everything else was previously
unmeasured — the crash sweep only proves nothing throws. These checks close
that gap deterministically, so no LLM is needed to gain corpus-scale
confidence:

```bash
python validate_corpus_invariants.py          # A1-A6, exit code, ~3 min
python validate_corpus_invariants.py --gold   # positive control: must be all PASS
python validate_corpus_metamorphic.py         # B1-B3 perturbation
python validate_corpus_crossoracle.py         # line-kind agreement vs parser.py
python corpus_review_queue.py                 # strata + coverage curve
python check_corpus_snapshot.py               # blast radius of your change
```

Coverage (the outline's headline metric, measurable since `confidence` is
now emitted): **98.4% RULE / 1.6% UNCLASSIFIED** (was 95.1%/4.9% before the
2026-07-27 sweeps below). Note this metric UNDERSTATES the fifth fix below
-- most of it landed on clauses that were already RULE, just missing one
specific field. `UNCLASSIFIED` means no tag and no
value was extracted — it is the review queue's top stratum and the densest
source of real bugs found so far.

**2026-07-27, review-queue sweep — keyword actions.** Extended the
`keyword` tag (previously STATIC/COST-only) to ACTION-typed clauses for
MTG's own keyword actions (Investigate, Proliferate, Mill, Shuffle, Storm,
Learn, Flip a coin, Roll a die, Venture into the dungeon, Manifest dread,
the monarch, the initiative, the Ring tempts you) plus two keyword-ABILITY
gaps (Living weapon, Cumulative upkeep). Policy confirmed with the user
first. UNCLASSIFIED dropped 5.0%→3.0% (5,074→3,091 clauses), 2,334 cards
gained tags, 0 crashes, all gold validators + both `--gold` controls held
at baseline. Full account, including two regressions found and fixed
before landing, in `clause_pipeline_known_issues.md`'s newest entry.

**Same day, immediate follow-up — missing keyword-ABILITY names.** Added
the second-largest review-queue cluster: keyword names genuinely absent
from `keyword_store.json` (Rebound, Retrace, Populate, Split second,
Cipher, Bargain, Job select, Umbra armor, Hidden agenda, Battle cry, For
Mirrodin!, Jump-start, Entwine, Foretell, Protection, Splice, Level up),
same local-supplement pattern, no new tag concept needed. UNCLASSIFIED
dropped 3.0%→2.6% (3,091→2,620 clauses), 499 cards gained tags, all
validators/controls held. Full detail in `clause_pipeline_known_issues.md`.

**Same day, third follow-up — `during` (ACTIVATED-ability timing restriction).**
Added a new tag reusing CDL's own already-designed vocabulary
(`parser.py`'s `DURING: SORCERY_SPEED | YOUR_TURN | OPPONENTS_TURN`, see
`_infer_during`), plus `BEFORE_ATTACKERS` as a clause-pipeline-only 4th
value. Covers "Activate only as a sorcery"/"...during your/an opponent's
turn"/"...before attackers are declared" — deliberately NOT "Activate only
IF ..." (a real condition, already handled) or repeat-limits ("only once
each turn", different concept, left open). Bonus: fixed a spurious
target_type/restriction mistagging on "during an opponent's turn" clauses
along the way. UNCLASSIFIED dropped 2.6%→2.1% (2,620→2,171 clauses), 446
cards changed. Full detail in `clause_pipeline_known_issues.md`.

**Same day, fourth follow-up — "When you do" + systematic `_EVENT_MAP`
plural gap.** User asked whether the "When you do" fix covered "when you
lose life" — it didn't, prompting a look at the whole `_EVENT_MAP`. Two
separate fixes: (1) `When you do`/`When they do` gets `refers_to_prior`
only, TRIGGER-side mirror of CONDITION's `if you do`; (2) every
`_EVENT_MAP` entry (ATTACKS, ETB, BLOCKS, BECOMES_BLOCKED,
LEAVES_BATTLEFIELD, COMBAT_DAMAGE_DEALT) only matched the singular-subject
verb form ("attacks") and silently missed MTG's own plural-subject form
("one or more creatures attack") — widened all six, plus added two
entirely new events (DIES, LIFE_GAINED/LIFE_LOST) that had no entry at
all. Most of the plural-verb fix landed on clauses that already had OTHER
tags (target_type, restriction, ...) and were only missing `event` — a
correctness fix invisible to the UNCLASSIFIED count alone. UNCLASSIFIED
still dropped 2.1%→1.7% (2,171→1,689), 1,718 cards changed. Full detail
in `clause_pipeline_known_issues.md`.

**Same day, fifth follow-up — new standing check: A6 (eventless TRIGGER).**
User asked, correctly, how a gap as basic as "attacks" vs "attack" survived
this long, and what would catch the next one without hand-enumerating
edge cases. Diagnosis: `corpus_review_queue.py`'s UNCLASSIFIED stratum
only sees clauses with ZERO tags, but the plural-verb bug's clauses
already had OTHER tags (target_type, restriction) from unrelated
extraction, so they read as RULE and were invisible to the one tool built
to find gaps. Built `validate_corpus_invariants.py`'s new **A6**: every
TRIGGER clause without an `event` tag (excluding phase-triggers and the
`when you do` anaphora), regardless of what else it has. Same `--gold`
positive-control discipline as A1-A5, but deliberately NOT zero-tolerance
-- it's a review queue, expect a persistent baseline. First run: 1,962
eventless clauses, 835 signatures -- almost none from the UNCLASSIFIED
metric. Fixed the highest-deck-frequency clusters (user's prioritization,
not raw count): 15 new `_EVENT_MAP` entries (DAMAGE_DEALT/DAMAGE_TAKEN,
PUT_INTO_GRAVEYARD/LEAVES_GRAVEYARD, DRAW, DISCARD, SACRIFICE,
TAPPED/UNTAPPED/TAPPED_FOR_MANA, BECOMES_TARGET, CYCLE, SCRY, SURVEIL,
EXPLOIT). A6 dropped 835→371 signatures / 1,962→731 clauses; 1,237 cards
changed. Full detail, including the remaining documented baseline (morph
reveals, monstrosity, crime, expend -- not chased this pass), in
`clause_pipeline_known_issues.md`.

**Budget review in UNITS, not clause instances.** `corpus_review_queue.py`
prints both because they differ by ~2x: top 50 units covers 29.5% of
clauses, not the ~68% the instance count implies.

**Run `check_corpus_snapshot.py` before committing any pipeline change.**
It reports exactly which of the 29,601 cards moved. A red result is not a
reason to regenerate the baseline — it's a reason to explain the diff. Only
`corpus_snapshot.py` regenerates, and that should be a deliberate act.

Design notes worth not re-deriving:
- **Both controls matter.** The positive control (`--gold`) caught two of
  my own checks being wrong before they ever reported on the corpus.
- **A2 uses exact substring matching, never tolerant.** Every failure it
  found was real; any normalization suppresses 100% of the signal.
- **A3 reconciles against what the splitter actually stripped**, not
  against a regex shape — a shape-only whitelist would swallow genuine
  double-label bugs, which look structurally identical to legitimate ones.
- **A3 uses a coverage mask, not an in-order walk**, because
  `_TRAILING_TRIGGER_INLINE` legitimately emits clauses out of document
  order.
- The near-duplicate "divergence" check proposed in
  `clause-splitting-system-outline.md` §6 was measured and **rejected** —
  zero findings, and structurally blind to the complex cards. B1 replaces
  it. See `clause_pipeline_known_issues.md`.

## Ground truth: `clause_gold_v1.json`

31 hand-annotated cards, 148 clauses, 43 modes. The original 28 are marked
`gold-1.0`/`FINALIZED` in `_schema.status`; 3 more (Cabal Therapy, Combo
Attack, Unfortunate Accident) were added as regression tests for
known-issues #3b/#11/#12 and initially failed against then-current code
by design — all three are now RESOLVED and these cards pass cleanly too.
This is the single most important artifact in this initiative — every
module above was built by iterating against it, not by writing rules
first and hoping.

**Do not trust the file's own internal `_decisions`/`_containment`/etc.
blocks as a substitute for reading the actual `cards` array** — those
blocks are a running design log (schema decisions, corpus census findings,
rejected alternatives, closed questions) written *during* development, not
a spec of the current data. They're valuable context but the `cards` array
plus the four `validate_*.py` scripts are the actual ground truth.

Run this before touching any module, to confirm you're starting from a
known-good state. **These are the full expected values as of 2026-07-27
(end of the review-queue-sweep session) — every one was verified in the
same session that wrote this block. The PREVIOUS version of this block
(A3=27, no A6, tag_extractor same 91.2%) is stale; don't mix the two.**

```bash
# --- per-stage, against gold (fast) ---
python validate_clause_splitter.py     # macro F1 1.000, 31/31 perfect
python validate_numeral_extractor.py   # 52/52 (100.0%)
python validate_type_classifier.py     # 147/148 (99.3%)  <- miss is VOTE_OPTIONS, out of scope
python validate_tag_extractor.py       # 135/148 (91.2%)  <- see table notes
python validate_structural_linker.py   # 28/29 (96.6%)
python validate_gold_schema.py         # TOTAL PROBLEMS: 0

# --- corpus-wide (each ~2-5 min) ---
python crash_sweep_structural_linker.py        # 0 crashes / 101,709 clauses / 29,601 cards
python validate_corpus_invariants.py --gold    # 6x PASS (A1-A6)  <- POSITIVE CONTROL, must be clean
python validate_corpus_metamorphic.py --gold   # 3x PASS   <- POSITIVE CONTROL, must be clean
python validate_corpus_invariants.py           # A1 PASS, A2 PASS, A3 28 cards, A4 24, A5 44, A6 371 sigs/731 clauses
python validate_corpus_metamorphic.py          # B1 PASS, B2 PASS, B3 PASS (all three clean)
python check_corpus_snapshot.py                # PASS: identical to snapshot
python corpus_review_queue.py                  # 98.4% RULE / 1.6% UNCLASSIFIED

# --- CDL side, because parser.py is shared ---
python analyze_full_pool.py            # Fully clean: 10708 (35.8%)
python check_confirmed_encodings.py    # All match. (42/42)
# NOTE 2026-07-31: the pool figure DROPPED 36.2% -> 35.8% deliberately, on a
# ruling. _find_cost_colon now ignores colons inside quoted granted abilities,
# which reclassifies 319 ability-granting lines correctly. The 117 cards lost
# were clean only under the WRONG reading; confirmed encodings stayed 42/42.
# See clause_pipeline_known_issues.md, 2026-07-31 _find_cost_colon entry.
```

Interpreting a deviation:
- **LOWER than expected** without you having touched that module → a real
  regression. Investigate before continuing.
- **HIGHER than expected** without a corresponding fix → also wrong. It
  usually means a validator is silently skipping cards, not that things
  improved. This has happened.
- **A3/A4/A5/A6 counts are open findings, not failures to fix blindly** —
  read `clause_pipeline_known_issues.md` first. A5's 44 is mostly a known,
  deliberate limitation awaiting a ruling, not a bug. **A6 is explicitly
  NOT zero-tolerance** (see its own docstring) — 371/731 is the expected
  standing baseline, not a regression; the signal to investigate is a NEW
  high-count signature or the total growing past this, not the nonzero
  count itself.
- **The two `--gold` positive controls must always be fully clean.** They
  are the harness checking itself against hand-verified data; if one fires,
  the *check* is wrong, not the pipeline. Both caught real mistakes of mine
  this way.

There is also a stricter **schema-consistency validator**,
`validate_gold_schema.py` — checks the gold file itself for dangling
clause-id references, undeclared enum values, duplicate ids, malformed
value records, etc., independent of any pipeline module. Run it after any
manual edit to gold, before trusting it as ground truth again:
```bash
python validate_gold_schema.py   # expect: TOTAL PROBLEMS: 0
```
This file's own history includes multiple silent inconsistencies (three
separate "that player controls" clauses resolving three different ways; a
value's literal multiplier silently dropped) that were only caught by a
systematic pass like this one, not by eyeballing the diff.

## The methodology that got all four stages built (repeat it for stage 5+)

This is the one thing worth internalizing before writing more code:

1. **Extract the full ground truth for the tag/field you're building**,
   grouped by pattern, before writing any rules. Don't guess at rules and
   then check — pull every gold example first.
2. **Write the module, run it against gold, read every mismatch.** Most
   early failures are real bugs (rule ordering, a lexicon gap, a regex
   that's too broad or too narrow), not tuning. Fix the actual cause, not
   the symptom — several sessions' worth of "one fix causes three new
   failures" happened when a targeted patch was applied without checking
   whether the SAME underlying issue explained other passing cases too.
3. **When a gold annotation looks inconsistent with a nearby one, check
   ALL instances of the pattern before deciding which way to fix it**,
   not just the two you happen to be looking at. This bit us at least
   three times this session (the "your `<zone>`" restriction call was
   flipped once wrongly, based on 2 of 5 instances, then flipped back
   correctly once all 5 were counted).
4. **Spot-check against unseen corpus cards** (not in gold) before calling
   a stage done. Gold-only validation risks overfitting to the exact 28
   cards tuned against; every stage this session found real bugs this way
   that gold never would have (card-name-as-subject edge cases, keyword
   lines on spell-type cards, etc.).
5. **Full-corpus crash-sweep** (all ~30k cards, every clause) as the final
   gate — cheap, and catches unhandled edge cases (regex that throws,
   index errors) that neither gold nor a 10-card spot-check will surface.
6. **When a fix doesn't generalize, revert it and say so.** The tag
   extractor's "last resort" fallback (re-deriving `target_type` from a
   bare anaphoric "that X") fixed one case and broke three others with
   the same surface shape — reverted, and documented as a dead end in
   `clause_pipeline_known_issues.md` rather than left as silent debt or
   quietly retried later.
7. **Update `clause_pipeline_known_issues.md` as you go**, not at the end.
   Every deliberate scope boundary (cross-clause resolution), every
   narrow single-example rule (WATCH status), and every open gap (OPEN
   status) belongs there so the next session doesn't have to rediscover
   it by re-reading every module's comments.

## Key design decisions that will save you from re-deriving them

- **REPLACEMENT is rules-correct, not grammar-correct.** "This land enters
  tapped" is `REPLACEMENT` (614.1c) even though it reads as present-tense
  STATIC. Consequence: the type classifier can't be purely lexical for
  REPLACEMENT — `would...instead` is sufficient but not necessary; a
  closed list of templated forms (enters tapped, enters with N counters)
  also counts, with no `would` at all.
- **STATIC vs ACTION is structural, not grammatical.** Identical phrasing
  ("Creatures you control get +1/+1") is STATIC on a permanent's own
  top-level ability line, ACTION inside a spell/CHOICE mode. Boros Charm
  vs. Glorious Anthem is the canonical minimal pair, both in gold.
- **`binding` and `refers_to` are never resolved to a specific clause_id**
  by any of the four stages — deliberately. A per-clause function cannot
  know which sibling clause it depends on. `refers_to_prior` (the bool)
  and `binding`-as-a-fact-that-dynamic-dependency-exists ARE extracted
  locally (an anaphora cue is present); the specific target is not. This
  is the same boundary in every stage and is where stage 5 (structural
  linking) picks up.
- **VOTE_OPTIONS (will-of-the-council/council's-dilemma cards) has zero
  detection anywhere in the pipeline.** ~35 corpus cards. Explicitly out
  of scope — see `clause_splitter.py`'s module docstring. Don't be
  surprised when Orchard Elemental (the one VOTE card in gold) fails.
- **`is_spell` and `card_name` are required external context**, not
  guessable from oracle text alone — `split_card(oracle_text, is_spell=...)`
  and `tag_extractor.extract_tags(..., card_name=...)` both need them from
  the caller (trivially available from any real card record). Every
  validator pulls them from `scryfall_corpus_full.json` by card name.

## The driver: `clause_pipeline.py`

`process_card(oracle_text, is_spell=False, card_name=None)` chains all
five stages (`split_card` → `classify` → `extract_tags` → `extract_values`
→ `link_card`) and returns the linked clause list — the reusable entry
point for any real (non-gold) card. Run it directly for a quick look at
one card: `python clause_pipeline.py "<card name>"` (looks it up by name
in `scryfall_corpus_full.json`).

Building this and spot-checking it against unseen corpus cards (not just
the 28-card gold set) — per this pipeline's own established methodology —
surfaced two real bugs invisible to the gold-only validators, both now
fixed (see known-issues, "Fixed via corpus spot-check" section):
1. `tag_extractor.py` recognized "them" but not bare "they" as an
   anaphora cue, so `refers_to_prior` silently never got set on some
   subject-pronoun continuations outside the isolated gold-tags test.
2. `structural_linker.py`'s AND-split merge was naively bidirectional and
   could copy a freshly-introduced entity's tag backward onto an
   unrelated anaphoric sibling (Exsanguinator Cavalry). Now direction-
   and freshness-gated. Also added bare "it"/"it's" self-reference
   resolution, a gap the gold set's phrasing never exercised.

Left deliberately unresolved (documented, not bugs — issues #2, #9, #10):
- **VOTE_OPTIONS** (Orchard Elemental's binding to a specific vote option)
  — same pipeline-wide scope exclusion as issue #2.
- **The Day of the Doctor's `excludes` field** and its plain local
  `target_type: CARD` miss — neither is anaphoric, so neither is this
  stage's boundary; see known-issues for the detail.
- **Creature-subtype antecedents** (issue #9) and **untracked "that
  NOUN" cues** (issue #10) — both fail soft (unresolved, not wrong),
  found via corpus spot-checking, deferred pending either a subtype
  lexicon or more concrete cards forcing the next cue.

*(A previous version of this section listed Cerebral Vortex's spurious
`duration: THIS_TURN` as unfixed. It was fixed later the same day —
`_duration` now strips a trailing `equal to ...` quantifier. Verified.)*

---

## If you're taking over: start here

1. **Run the full verification block above.** Do not trust any number in
   this file without re-running it — that rule has caught stale docs twice,
   including in this very section.
2. **Read `clause_pipeline_known_issues.md`.** It is the authoritative list
   of what is open and, more importantly, *why* — including techniques that
   were measured and deliberately rejected, so they don't get re-proposed.
3. **Decide the git question** (see the repo-state warning at the top).
   Nothing here is committed.

### The highest-value open work, roughly in order

**As of 2026-07-27, end of the review-queue-sweep session** (verified
clean: all 6 gold validators at baseline, 0 crashes, both `--gold`
controls including A6, A1-A5 at documented baseline, snapshot clean).
Coverage moved 95.1%→98.4% RULE / 4.9%→1.6% UNCLASSIFIED this session. Do
not trust any of the OLD numbers this replaced (~1,354 unclassified
units, 4.9% unclassified) — they're pre-session and stale.

1. **A new completeness check, same shape as A6, for a DIFFERENT tag
   field.** A6 (eventless TRIGGER) found ~2,000 previously-invisible
   findings on its first run purely because nothing had checked for "has
   other tags but is missing THIS specific one" before. There is no
   structural reason `target_scope`/`target_type`/`zone`/`restriction`
   are immune to the same blind spot. Pick one, build the equivalent
   check, run it, see what's there. This is the single highest-leverage
   next move — see the "how confident are we" discussion below.
2. **A genuinely random-sample accuracy estimate**, independent of the
   review queue's frequency-based stratification. Pull ~300-500 clauses
   uniformly at random (not popularity-ranked, not queue-driven), hand/LLM
   verify full correctness, report an actual accuracy rate with a
   confidence interval. The review queue converges fastest on the head and
   slowest on the tail by construction — it cannot by itself answer "what
   fraction of the corpus can we trust," only a random sample can.
   Discussed with the user 2026-07-28, not yet built.
3. **New-set intake tooling** — a filter on Scryfall's release-date field
   so a future set drop can be checked as a SCOPED diff (just the new
   cards) rather than a full corpus re-review. User raised the
   maintenance-cost question directly: does every new MTG set require
   redoing this whole effort? Answer discussed and recorded in
   [[clause-splitting-pipeline-project]] memory — short version: new
   KEYWORD vocabulary is cheap/bounded/additive (one line per keyword,
   same mechanism as this session's `_LOCAL_KEYWORD_NAMES`/`_EVENT_MAP`
   additions), new TEMPLATING SHAPES (Saga-chapter-bar-style structural
   surprises) are rarer but genuinely need new code, and
   `check_corpus_snapshot.py` is specifically the tool that turns "did the
   new set silently break something old" into a fast diff instead of a
   re-audit. The one missing piece is the per-set scoping filter itself —
   not yet built. Proposed to the user, explicitly deferred ("finish what
   we have to do now first").
4. **Rule on the 22 attachment cards** (A5 residue, 44 findings as of this
   session). Dragon Fangs-shaped: genuinely two objects in one clause,
   same limitation already logged for Combo Attack. Needs a decision, not
   a fix.
5. **A3/A4 tail** (28/24 findings as of this session) — the verb-lexicon
   deletions that extending `_IMPERATIVE_VERBS` didn't cover. Each needs
   individual examination.
6. **A6's remaining baseline** (371 signatures / 731 clauses as of this
   session) — `becomes monstrous`/`becomes level N`, `turned face up`
   (morph/manifest reveal), `commit a crime`, `expend N`, plus a long tail
   of 1-3-count patterns. No forcing case yet to generalize a design from
   any of these individually.
7. **`duration` vocabulary drift** — pipeline emits `THIS_TURN` (1,518) and
   `WHILE_SOURCE_ON_BATTLEFIELD` (22), neither declared in gold; gold
   declares `PERMANENT`, never emitted. Recorded in
   `clause_vocabulary.OBSERVED_UNDECLARED` so it stays visible. Needs a
   vocabulary ruling, then remove the exemption.
8. **Spree `Mode.cost`** — a data-model change (`Mode` has nowhere to put
   the `+ {2}{B}` cost), so it wants sign-off before implementing.
9. **Repeat-limit restrictions** ("Activate only once", "...once each
   turn") and **phase-granularity ACTIVATED-ability timing** ("Activate
   only during combat", "...during the declare blockers step") — both
   surfaced investigating `during` this session, deliberately NOT folded
   into it (different concept from timing-restriction `during`; the
   phase-granularity one may belong on the existing `phase` enum instead
   of a new `during` value — undecided).
*(B2, mana-color substitution, was the last item here until it was run:
6,026 cards with colored mana, **0 findings**. Output shape does not depend
on which color a mana symbol names. Baseline recorded below.)*

### The one thing not to skip

The two `--gold` positive controls. Everything else in the harness reports
on 29,601 cards nobody has verified; those two are the only checks that
confirm the *harness itself* still agrees with hand-verified ground truth.
Both caught genuine errors in my own checks during this build.
