# CDL Project Handoff

## What we're building

CDL (Card Description Language) — a structured, machine-readable format for encoding MTG card rules text. The primary consumer is a model that learns card synergies from co-occurrence data in decks. Encodings must be consistent, complete, and rules-accurate.

Core philosophy: bottom-up spec development driven by encoding real cards, not speculative design. Gaps discovered during encoding trigger spec changes rather than speculative top-down design. New primitives should be rare — only genuinely novel game mechanics that can't be expressed via composition of existing constructs should force a spec revision (see "Spec change protocol" below).

## READ THIS FIRST — this repo is now the single source of truth

Earlier revisions of this document described a workflow of copying the spec and card list into a session sandbox (`/home/claude/...`) each time. **That workflow is why an entire prior session's work (302→297 gap fixes, a diagnosed correctness bug, a spec discussion) never made it back here** — it ran in a sandbox, and this repo had zero git commits, no `cards.json`, and no way to detect the drift. That's fixed now:

- Everything lives directly in this project directory. `parser.py` reads `cards.json` and `keyword_store.json` from its own directory by default (no `../` path assumptions).
- **The repo has real git history now** (14 commits as of this writing). Commit after every fix, verified. If you're starting a new session, `git log` and `git status` first — don't assume a clean slate, and don't assume this file's numbers are current either.
- **Do not trust any gap count or "cards already encoded" list in a doc — including this one, one session from now.** Run the parser and treat its output as ground truth:
  ```bash
  python parser.py --all
  ```
  A prior version of this file's own claimed baseline (302 gaps) turned out to depend on `encoding="utf-8"` being set on every file open — this machine's platform default is `cp1252`, and without the explicit encoding, non-ASCII oracle text (em-dashes, curly quotes, bullets) gets silently mis-decoded and the gap count inflates by ~4%. This is already fixed in `parser.py`, but it's a sharp edge worth remembering: **verify by running, not by reading a stale number.**
- `cards.json` is derived from `mtg_card.txt` (a plain-text block dump, not JSON) via `convert_cards.py`. If `cards.json` is ever missing or looks stale, regenerate it: `python convert_cards.py`.

## Current state (verify — don't trust this number as-is)

Spec at **v0.66**. Two measurements now exist, and they mean different things:

- **294-card hand corpus** (`cards.json`, verify with `python parser.py --all`): **105 SPEC_GAP + 5 UNKNOWN_KEYWORD markers, 74.1% fully clean (218/294)** — unchanged since the eighth pass. Every fix since then happened to target shapes this specific 294-card sample doesn't contain, which is itself informative: this sample is narrow and Commander-staple-skewed, not representative of the real card pool. Keep using it as the fast day-to-day regression check (see "Regression-checking a change" below), but stop treating its % as "how good is the parser" — see the next point.
- **Full Scryfall oracle-cards pool** (`scryfall_corpus_full.json`, gitignored — regenerate with `python scryfall_import.py` after `scryfall_cache/` has a fresh bulk download; verify with `python analyze_full_pool.py`): **~29,911 real single-faced cards, 32.5% fully clean (9,711)**, up from a 28.0% baseline measured at the start of the ninth pass. This is the number that actually reflects parser quality against real MTG — see the ninth pass below for why this exists and how to use it. `analyze_full_pool.py`'s report also ranks gap categories and clusters by frequency across the full pool, which is what "next highest-leverage thing" should be answered from now, not eyeballing the 294-sample's gap list.

**New this pass**: `confirmed_encodings.json` + `check_confirmed_encodings.py`/`confirm_encoding.py` — a byte-for-byte snapshot check for hand-verified card outputs, run alongside (not instead of) the gap-list diff. See "Regression-checking a change" below; it exists because the gap-list diff *cannot* catch a line that keeps matching but silently starts rendering something wrong (this bit us for real this session — see the ninth pass).

Gap breakdown by message type (regenerate via the inline snippet below — don't trust this table verbatim either; stale after the fifth-pass fixes below):

| Type | Count |
|---|---|
| `effect not matched` | ~62 |
| `event not matched` | ~33 |
| `static pattern unmatched` | ~20 |
| `orphan choice option` | 9 |
| `create token pattern unmatched` | 6 |
| `ETB replacement` | 4 |
| `damage pattern unmatched` | 2 |
| `CHOICE block needed` | 1 |
| `replacement` | 1 |
| `replacement (instead)` | 1 |
| `ROLL_DIE — no primitive` | 1 |
| `token ability not matched` | 1 |
| `zone-entry replacement` | 1 |

Plus 5 `UNKNOWN_KEYWORD` markers — unchanged this pass. Remaining: Psychic Paper (4 fragments — a genuinely mixed keyword+static sentence, not really "a keyword," known hard case) and Yuriko's `Commander ninjutsu {cost}` (explicitly left as a gap — no plain "Ninjutsu" keyword exists yet to specialize from; would mean inventing the whole special-action mechanic from scratch).

**Ninth pass (2026-07-24, corpus-expansion pass — spec v0.61→v0.66) — the eighth pass's own recommendation acted on.** The 294-card sample had plateaued; this pass built the tooling to measure and fix against the real card pool instead.

*Tooling built first* (`scryfall_import.py`, `analyze_full_pool.py`, `confirm_encoding.py`/`check_confirmed_encodings.py`): downloads Scryfall's oracle-cards bulk file, filters to ~29,911 single-faced non-digital real cards (excludes ~850 real multi-faced cards — transform/adventure/split/modal-DFC/flip — no `card_faces` schema support exists yet; also excludes ~3,200 more that are decorative art cards/tokens, correctly), converts to the existing corpus schema, and reports % clean plus gap-cluster frequency across the whole pool. This is now the real quality metric — see "Current state" above. Also built `confirmed_encodings.json`, a hand-verified snapshot check that catches a class of bug the gap-list diff structurally cannot: a line that keeps matching but starts silently rendering something *different and wrong*. Not hypothetical — a copy-paste typo in `_PROTECTION_COLORS` (`"white": "U"` instead of `"W"`) produced zero new gaps during this exact pass and was only caught by eye. Verified the check actually works by deliberately reintroducing that typo and confirming it fails loudly, then reverting. Run `python check_confirmed_encodings.py` alongside the gap-list diff from now on (see "Regression-checking a change" below) — 41 entries so far, add one every time you hand-verify a new card.

*Baseline*: full pool started at 28.0% clean (8,372/29,911). Every fix below was verified via full-pool crash sweep (0 crashes throughout, at every single commit) + the 294-corpus gap-list diff (strict subset or byte-identical throughout — every fix this pass happened to target shapes absent from the hand corpus, so it stayed at 74.1%/110 gap lines the entire pass) + `check_confirmed_encodings.py` once it existed.

*Fixes, roughly in the order found, each its own commit*:
- **`Enchant` classifier bug** (1,087 cards → 0, the single biggest win of the pass): `"enchant"` was listed in `_PARAMETERIZED_KEYWORD_STARTS`, so plain `"Enchant creature"` (no trailing qualifier) misclassified as `KEYWORD` and hit a nonexistent `keyword_store.json` entry — the qualified form `"Enchant artifact you control"` already worked via a dedicated `STATIC`-branch handler that plain `"Enchant X"` never reached. Removed from the keyword-start set; both forms now hit the one existing handler.
- **`Protection` generalized** (195 → ~40): `keyword_store.json` had exactly one hardcoded entry for one card's exact phrase. Replaced with `_match_protection_keyword`/`_protection_source_to_criterion`, reusing Section 14.1's `@PROTECTION(FILTER {...})` worked example. Found and fixed two related bugs along the way: `_is_keyword_line`/`_parse_keyword_grants` both shattered `"protection from X, from Y, and from Z"` on every comma (fixed via a shared `_fold_protection_parts` helper); a bare-word fallback would have silently emitted `TYPE: "Multicolored"` (not a real type-line word) for `"protection from multicolored"` — caught before commit, now an honest gap like `"protection from permanents with X counters"`.
- **`@MORPH`/`@MEGAMORPH`** (v0.62, 141 → 0) and a **second keyword-store regex bug**: `Kicker`'s pattern only captured a single mana symbol, same class of bug Disguise had before this session. Widening it surfaced a much bigger structural bug: instant/sorcery cards never went through per-line `KEYWORD` classification at all — `match_spell_body` fed the whole oracle text through `match_effect` line by line with no route back to `match_keyword_line`. `Overload`/`Flashback`/`Harmonize` were silently *dropped from the output entirely* (a bare `continue`, comment: "handled as KEYWORD on card" — never true) despite already having correct `keyword_store` entries. Fixed by pre-scanning a spell's tokenized lines for keyword shapes in `assemble_cdl` before `match_spell_body` sees the remainder, mirroring how `@EQUIP`/`@DISGUISE` already render for permanents.
- **Two keyword batches** (v0.63, v0.65, v0.66 — ~35 keywords total): most were the exact same diagnosis as Morph — already correctly classified, just missing (or too-narrow) `keyword_store.json` entries. `@ECHO`/`@MIRACLE`/the four typed-cycling variants had been spec-documented for a while with zero wiring, same pattern as Overload/Flashback. `@SUSPEND(<N>, "<mana>")` needed a genuinely new two-capture-group pattern (`KeywordStore._render`'s `{cost2}` slot already existed, just unused).
- **`Affinity` wired to `COST_REDUCTION` directly** (v0.64, 73 → 0), not a symbolic keyword tag — `"Affinity for X"` (rule 702.41) always means the same concrete thing, so it's computed at header level like `ENTERS_TAPPED`, reusing `COST_REDUCTION`'s already-documented `COUNT`-scaled form (previously only driven by one hardcoded, incorrectly `TYPE: "Creature"`-only, literal-sentence case — untouched, pre-existing, out of scope).
- **`PREVENT` wired to a pattern for the first time** (Section 15.0 — fully specified, zero parser uses before this pass, ~89 cards). Handles both `TRIGGERED`/`ACTIVATED`/`SPELL`-context and lone-`STATIC`-line context (found by testing real cards — the first version only wired `match_effect` and left `Dawn Elemental`/`Defang`/`Guard Gomazoa` still gapping). Two bugs caught pre-commit: a dead capture group that computed `SOURCE` but never appended it; a backreference pattern for `"to X and dealt by X"` that doesn't match real phrasing at all (the subject is elided — `"to and dealt by enchanted creature"`, never literally repeated).
- **`Investigate`** (keyword action = "create a Clue token," reusing the existing `@Clue` Appendix B definition) **+ self-graveyard-return `MOVE` composition** (`"Return this card from your graveyard to your hand/battlefield[ tapped][ with a counter][ attached to X]"`, ~180 lines). Left as honest gaps: `"tapped and attacking"` (no single `STATE` expresses both), delayed `"...at the beginning of the next end step"` variants, and anything with a trailing `"Activate only if <condition>"` — dropping a real activation condition to make the rest match would be silently wrong, not just incomplete.
- **"Look at the top N" generalized**: a free N-card pick with no type filter (distinct from the already-handled single type-filtered pick), and `"you may reveal a `<type>` card ... and put it"` phrasing (same effect as `"may put a `<type>` card"`, different verb). Also fixed a real, pre-existing silent-drop found by spot-checking Ignis Scientia: `"...onto the battlefield tapped"` was losing `STATE: TAPPED` entirely.
- **`"You may cast/play this card from <zone>"` generalized** across graveyard/exile/command zone (`GRANT { SELF CAST { SELF FROM: <zone> } }`) — **a genuine syntax judgment call, not fully precedented**. The spec's `KEYWORD("Flashback")`/`KEYWORD("Harmonize")` macro definitions use a dedicated `ALT_CAST { CAST_FROM: <zone> ... }` block for this same concept, but only ever inside named `KEYWORD(...)` wrappers, never as a standalone per-card ability — using it bare would have been just as much an extrapolation as the `GRANT`+`CAST` composition actually used. Worth a second look before more cards lean on this shape. Condition-gated (`"...as long as you control a Zombie"`) and extra-cost (`"...by discarding a card"`) variants intentionally not attempted.
- **Token-ability trailing-clause bug**: `CREATE_TOKEN`'s `"with <abilities>"` capture was swallowing a trailing entry-state clause (`"that's tapped and attacking `<ref>`"`/`"that's blocking `<ref>`"`) and a token `NAME` clause (`"named Butterfly"`) whole into the keyword text, producing bogus compound `UNKNOWN_KEYWORD` fragments. Both now strip into `CREATE_TOKEN`'s own `STATE`/`NAME` fields. `"for each `<counter>`"` (dynamic count) and `"at the beginning of the next end step"` (delayed creation) trailing clauses are a different, bigger shape (`DELAYED_TRIGGER` wrapping, dynamic `COUNT`) and still gap.
- **Per-item conditional grant bug caught before shipping**: added `CONDITION` support to `match_equipped_grant`'s `"has `<keyword>`"` branch for `"as long as/if you control a `<Type>`"` — but Multiclass Baldric has a *per-item* conditional list (`"lifelink if cleric, deathtouch if rogue, haste if warrior, flying if wizard"`), and a naive trailing-clause strip would have silently applied only the last item's condition to the entire grant. Fixed by bailing to the prior honest per-fragment gap whenever more than one `"if"`/`"as long as"` clause is present in the sentence.

**Explicitly deferred, not attempted this pass**: `Partner`/`Companion` (deck-construction flags, no CDL field decided — same open question flagged two sessions ago); `Ninjutsu` (Q19, needs a new special-action primitive); Firebending's granted-to-a-token form (needs a `TRIGGERED` sub-block scoped to `$token`, not a simple macro); the residual edge cases of every keyword above that got generalized (double-kicker `"and/or"`, type-qualified Equip, `"protection from multicolored"`) — small tails, correctly still gapping rather than guessed at.

**Fixed, tenth pass (2026-07-24) — the malformed-`GRANT` bug.** When `_parse_keyword_grants` can't resolve a granted keyword, it returns a `"# UNKNOWN_KEYWORD: ..."` placeholder string; 8 call sites (of 16 total `_parse_keyword_grants` call sites — the other 8 already rendered one-grant-per-line safely) string-joined that placeholder directly into a *single physical line* (e.g. `f"GRANT {{ SELF {' '.join(grants)} DURATION: END_OF_TURN }}"`). When the placeholder landed mid-line, everything after its `#` — including real trailing fields like `DURATION: END_OF_TURN` and the block's own closing `}` — got swallowed into the comment, producing syntactically broken CDL, not just an honest gap. Fixed via a new shared helper, `_render_grant(subj, grants, duration, indent)`: keeps the compact one-line form when every grant resolved cleanly (byte-identical output for already-correct cards), falls back to a multi-line block (one grant per line) when any grant is a placeholder. All 8 unsafe call sites now use it. Also fixed a bare `$target` found in the same code path while there (the "target creature/permanent gains X until end of turn" branch resolved its subject to `$target` but never emitted the `TARGET {}` declaration for it, unlike its sibling branches).

Verified precisely via `git stash` diff (not just spot-checked): **63 cards had the malformed same-line signature across the full pool before the fix, 0 after.** Standard regression workflow otherwise unaffected as expected — 0 crashes across all 29,911 cards, byte-identical 294-card gap list (this fix repairs broken *syntax* around already-gapped lines, it doesn't close gaps, so % clean is unchanged at 32.5%), all 41 `confirmed_encodings.json` snapshots still match.

**The "260 cards of fragment noise" estimate from the ninth pass did not pan out as one root cause.** The `UNKNOWN_KEYWORD` single-word fragment counts (`"Whenever`, `And`, `Have`, `Base`, `Where`, `Put`, `Toughness`, `+1/+1`, ...) are essentially unchanged before/after this fix (a couple even went up, e.g. `Where` 23→29, `Toughness` 16→23 — likely `analyze_full_pool.py`'s fragment scan was already counting some of these regardless of the line-join bug). These fragments are a **separate, not-yet-diagnosed issue** — next investigation target, not solved by this pass. `analyze_full_pool.py`'s `UNKNOWN_KEYWORD` breakdown is still the fastest way to see the current fragment list.

Result this pass: full pool **28.0% → 32.5% clean** (8,372 → 9,711 of 29,911), **17 commits**, 0 crashes at every single checkpoint. 294-card hand corpus unchanged (74.1%, byte-identical gap list start to finish) — expected, not a regression: every fix targeted shapes the narrow hand sample doesn't contain, which is exactly the corpus-representativeness gap this pass set out to measure and start closing.

**Eighth pass (116→105, same 2026-07-24 session) — "Bucket 1" wrap-up before corpus expansion:** the user reframed the goal explicitly: get this 294-card sample to ~80% fully clean, then decide whether the remainder is worth continued generalization or genuinely one-off (in which case, stop and expand the corpus instead of grinding). Assessed the full remaining gap list and split it into two buckets — **Bucket 1** (still-generalizable clusters, worth one more pass) and **Bucket 2** (concentrated single-card/single-family mechanics: Ring tempts you, `ROLL_DIE`, Companion, Opposition Agent's bespoke opponent-search-control, Teferi's Protection's phase-out, K'rrik's card-wide Phyrexian-style substitution, Bello's continuous animation, Q16's persistent-mode choice, Hashaton's `WHEN_DISCARD` ambiguity — none of these get cheaper with more generalization on *this* sample). Worked all of Bucket 1:

- Resolved **Q17** ("`<Name>` or another `<Type>` you control enters," open since the fourth pass): no `OR{SELF, ...}` filter composition was ever needed — `SELF` already satisfies its own type filter (Maralen IS an Elf/Faerie), so the whole phrase is exactly equivalent to a bare type-filtered `WHEN_ETB` with no `EXCEPT: SELF`. The "`<Name>` or" prefix is oracle-text clarity convention, not a distinct rules requirement. Closes Go-Shintai; reduces Maralen/Pantlaza/High Perfect Morcant to their separate effect-side gaps.
- Added `WHEN_LEAVES_BATTLEFIELD` trigger-text wiring (documented since before this session, never wired to a pattern) and fixed a silent bug where Zurgo's "draw a card if it was attacking, otherwise X" conditional was being dropped entirely (only the unconditional `DRAW` half survived). Closes Zurgo.
- Added "if a player lost N or more life this turn" to `_extract_condition` (reuses the already-documented `$player.life_lost_this_turn` accessor) and the drain compound "deals N damage to each opponent and you gain N life" (plus its `X`/COUNT-bound variant) checked ahead of the narrower single-`DAMAGE` patterns so the "and you gain life" tail isn't silently dropped. Closes Y'shtola, Arabella.
- Generalized `WHEN_DAMAGE_DEALT`'s trigger text to the unqualified "deals damage to an opponent" (COMBAT is optional and simply omitted for the non-combat form). Closes Lu Xun.
- **v0.61** (user-approved, each proposed with a concrete card example): `MAX_HAND_SIZE { PLAYER: <player descriptor> VALUE: N | NONE }` (Section 15.10a) — no primitive existed for a player-level hand-size override at all; closes Thought Vessel. `@AMASS(<N>, "<subtype>")` (Appendix A.2) — **the user pushed back on an initial proposal for a new core `AMASS` primitive**, correctly identifying that rule 701.42's create-token-if-none/else-add-counters logic decomposes entirely into `CASE` + `CREATE_TOKEN` + `ADD_COUNTER` + `CHOOSE`, all already existing — defined as a keyword-macro entry instead, mirroring `@MOBILIZE`/`@OFFSPRING`'s own "expands to existing primitives, no new core primitive" precedent. Closes Sauron's amass gap (its other two gaps are the unrelated, LOTR-specific "Ring tempts you" mechanic — Bucket 2, left alone).

**Explicitly deferred as Bucket 2** (bigger scope than a wrap-up pass, would need a dedicated design session): Discover (Aloy, Pantlaza) — needs `EXILE` extended with the same `COUNT: UNTIL` capability `REVEAL`/`LOOK` already has, plus a cast-or-hand choice; Henzie's dynamic Blitz-granting — needs a dynamic-cost keyword grant to spells being cast plus a `$player.commander_casts_this_game`-style accessor that doesn't exist yet.

Result: **116→105 gaps, 72.4%→74.1% clean.** Verified every fix the same way as the rest of this session (full gap-list diff, strict subset; clean per-card `try/except` sweep). Six commits. **This is the natural stopping point for generalization work on this specific corpus** — the remaining ~76 gapped cards are dominated by Bucket 2's genuine one-offs; the next session should expand the corpus rather than continue grinding this sample; a bigger/more diverse sample will both mechanically raise the clean percentage (more cards hitting already-solved patterns) and reveal which of today's "one-offs" (Discover, Blitz, dredge, Amass-adjacent mechanics) are actually common enough elsewhere to justify the investment.

**Seventh pass (117→116, same 2026-07-24 session, continuing the corpus-representativeness push):** asked "what's the next highest-leverage improvement," which turned into two more small clusters before wrapping the session:

- `MILL` only accepted digit counts ("mill 3 cards"), not word forms ("mill two cards") — same class of generalization bug fixed repeatedly this session. Also stopped silently dropping trailing clauses ("`<Name>` gains `<keyword>` until end of turn"; "then you may return a land card from your graveyard to the battlefield [tapped]", composed as a `MAY: TRUE` `MOVE` per the Section 15 preamble rule "any effect block may include `MAY: TRUE`"). Closes Terra, Herald of Hope; partially closes Teval (its second ability's unrelated `WHEN_DISCARD`-adjacent event gap remains).
- Added three "draw that many cards" shapes, each resolving "that many" from whatever the triggering event already exposes: Terrasymbiosis reuses `$event.counters."+1/+1"` (already present in its own `CONDITION`); The Ur-Dragon computes the attacking-Dragon count directly via `COUNT(...)` since `WHEN_ATTACKS` doesn't document an `$event` property for "how many matched"; Xyris reuses `$event.amount`/`$event.recipient` from the bound damage event, for both players. Closes Terrasymbiosis, The Ur-Dragon, Xyris.
- **v0.60** (user-approved): `COPY_SPELL` gained a bare-subject form (`COPY_SPELL { $event RETARGET: OPTIONAL }`) alongside the existing `TARGET { }` form, mirroring `MOVE`/`DESTROY`/`EXILE`'s established convention — needed because "whenever you cast a spell, copy *that* spell" has no new targeting decision, unlike "copy target spell." Also fixed a real spec/parser mismatch found along the way: the spec documented `NEW_TARGETS?: <BOOLEAN>` but the parser has shipped `RETARGET: OPTIONAL` since before this session (Stella Lee's activated ability) — spec renamed to match already-encoded output. Closes Fire Lord Azula. Ulalek's "copy all spells... then copy all... activated and triggered abilities you control" needs a mass-copy (`FILTER`-based) form beyond what was approved here — left as a gap rather than extending scope unilaterally.

Verified the same way as every other pass this session: full gap-list diff (strict subset) and a clean per-card `try/except` sweep. Three commits.

**Sixth pass (143→122, corpus-representativeness pass, same 2026-07-24 session):** the user asked which of the remaining gaps were most likely to recur across the *full* MTG card pool, not just this 294-card sample — a different question than raw in-sample frequency, since this corpus skews heavily toward Commander staples. Answered from MTG domain knowledge (not derivable from the sample alone), then worked the resulting "Tier 1" list (spellslinger triggers, lifegain-matters, token-copy/Clone effects, graveyard reanimation, generic damage, defender/toughness-assignment) top to bottom. Highlights:

- Wired `WHEN_GAIN_LIFE` trigger text — the event has existed in the spec since before this session but no parser pattern ever recognized "whenever you gain life." Closes Oloro.
- Generalized `WHEN_CAST` for the plain form (no qualifier), plus `match_triggered` now strips `during each opponent's/your turn` into a `DURING` field and `while <name> is attacking` into `CONDITION: SELF.attacking` from the trigger sentence itself, rather than needing per-pattern special-casing. Closes Ms. Bumbleflower, Alela, Fire Lord Azula's event halves.
- Wired the token-copy family via `CREATE_TOKEN`'s existing `COPY_OF` field (Section 15.33, v0.43 — explicitly flagged Q10 "pending stress testing against copy cards," which is exactly what this was). Added `@ENCHANT`'s `AS $enchanted` binding (mirroring `@EQUIP`'s own convention, previously undocumented) and found/fixed a real bug along the way: `WHEN_SACRIFICE`'s "sacrifice a nontoken Elemental" was capturing "nontoken" itself as the type word, silently losing "Elemental" entirely. Closes Miirym, Ashling, most of Mechanized Production and Satya (their trailing "win the game"/"sacrifice unless pay energy" clauses have no primitive and are honest gaps now instead of silently dropped).
- Generalized graveyard reanimation (creature-type-qualified targets), added "attack with one or more `<Type>`" as an event alias, and fixed two more silently-dropped trailing clauses in the DRAW pattern (`and each opponent loses N life`; `then discard a card` — the classic loot idiom). Composed Meren's conditional-destination MOVE via `CASE`'s `THEN`/`ELSE` branches. Closes Sidar Jabari, Meren.
- **The generic DAMAGE matcher had four real bugs**, not missing coverage: self-reference regexes required a card's *full* name or used a bare `\w+` that can't hold a hyphen, so no hyphenated legendary ("Niv-Mizzet") could ever self-reference; the outer dispatch regex required a literal digit right after "deals," so "deals damage equal to..." (amount computed, not literal) and "...any target" (missing from the target-phrase alternation) never even reached the damage matcher. Fixed all four, plus added a new `WHEN_DAMAGE_DEALT`-with-`CONDITION:$event.amount` shape and a `that permanent or player` → `$event.recipient` damage-target phrase. Closes Niv-Mizzet, Nekusar, Stadium Headliner, Ghyrson Starn.
- Composed Herd Heirloom's temporary `GRANT` carrying a full nested `TRIGGERED` sub-block ("whenever this creature deals combat damage to a player, draw a card") — pure composition per Section 15.26's own documented capability, never wired to a pattern before.
- Found and fixed a second silent cost bug while in the area: `_parse_cost`'s sacrifice fallback stripped "a"/"an" but not "another," so "Sacrifice another creature" became a literal nonexistent "Another Creature" type instead of `TYPE: "Creature" ... EXCEPT: SELF` (Felothar).
- **v0.59** (user-approved, each proposed with a concrete card example): `NULLIFY { }` (Section 18a) — the structural inverse of `CANT`, same schema shape, suppresses a restriction's *effect* without touching its *source* (the subject still `HAS_KEYWORD: @DEFENDER` for anything checking; only the attack restriction stops applying) — the user specifically redirected away from a blanket "override" toward this keep-the-source/suppress-the-effect model. `DAMAGE_ASSIGNMENT: POWER | TOUGHNESS` added to `GRANT` (Section 15.26) — "assigns combat damage equal to toughness rather than power" (Assault Formation idiom, recurred twice in-sample already). `FILTER?`/`SELECTION` added to `MOVE` (Section 15.6), mirroring `DESTROY`/`EXILE`'s existing mass-effect support (previously `MOVE` required a pre-bound collection variable for any multi-object move — no way to say "all cards in a zone matching a filter" directly). Closes Arcades, Felothar, Zombie Apocalypse.

**Explicitly declined/deferred this pass** — Zaxara ("cast a spell with `{X}` in its mana cost" — needs a mana-cost-contains-X filter criterion) and Flubs ("play a land or cast a spell" — needs either an OR-of-events mechanism or a new `WHEN_PLAY_LAND` event) were both flagged as needing design decisions and explicitly deferred by the user rather than guessed at. Also still open: Hashaton's `WHEN_DISCARD` subject ambiguity (does `FILTER` match the discarding player or the discarded card? the already-shipped "you discard a card" → `FILTER { YOU }` treats it as the player, but Section 5's own comment says "a card is discarded" — never resolved, so "discard a *creature* card" type-filtering wasn't attempted rather than guess at new accessor syntax on an already-ambiguous primitive) and Bello's continuous "becomes a 4/4 creature" animation (flagged as no-precedent in an earlier pass too — `STATS` is documented as `AS_`-event-scoped only, not for a continuous "is a creature while a condition holds" STATIC).

Every fix in this pass was verified via the standard regression workflow: full gap-list diff before/after (strict subset for gap-closing fixes, byte-identical for pure bug fixes) and a clean per-card `try/except` sweep. Nine commits.

**Fifth pass (151→143, "highest leverage" gap-closing + known-bug cleanup, same 2026-07-24 session as the fourth pass):** rather than working the gap list top-to-bottom, first identified which fixes would close the *most fully-translated cards* for the least/safest effort — specifically, cards with exactly one remaining gap (72 of the 108 gapped cards had just one), where a single root-cause fix fully completes the card. Found 5 such root causes closing 8 cards:

- `_match_search`'s dispatch regex used `[\w\s]+?` which silently rejects any comma, so Farseek's "Plains, Island, Swamp, or Mountain" never reached `_match_search` despite that exact branch already existing there. One-character-class fix.
- The spec's own Section 15.34a `PLAY` worked example ("exile top card, until end of your next turn you may play it" via `EXILE` + `GRANT { PLAY { } }` + `DURATION`) had never been wired to a parser pattern — pure composition, no spec change. Closes Jeska's Will and Stella Lee.
- Generalized the ETB event matcher to "one or more `<Type>` you control enter" (mirroring the existing attack-trigger generalization from an earlier pass), special-casing "tokens" to `CATEGORY: TOKEN`. Closes Marneus Calgar.
- **v0.58** (user-approved, proposed with concrete card examples before touching the spec): `WHEN_TAPPED { FILTER { } }` event (Section 5) — a permanent becomes tapped regardless of cause. Closes Kilo, Apogee Mind and Magda, Brazen Outlaw.
- **v0.58**: `REDUCTION` field added to activation-cost-bearing parameterized keyword macros (Section 23) — e.g. `@EQUIP("{4}" REDUCTION: <expr>) AS $equipped` — because the existing `_splice_activation_reduction` helper only finds a plain `ACTIVATED { COST { } }` block, and Disguise/Equip render as `KEYWORD` macro lines instead, so it always bailed for these two cards. Added a parallel `_splice_keyword_reduction` helper plus two new STATIC-branch patterns (graveyard-count reduction; monarch-conditional reduction via `CASE`). Also documented `@DISGUISE`, previously builtin-only. Closes Fugitive Codebreaker and Crown of Gondor.

Then cleaned up known bugs — the three flagged as background tasks at the end of the fourth pass, plus one found in passing this pass, none of which carried a `SPEC_GAP` marker (found by reading rendered output against oracle text, not by the gap count):

- Magda, Brazen Outlaw's third ability ("artifact or Dragon card... put that card onto the battlefield") — `_match_search`'s filter chain matched bare "artifact" before any "artifact or `<Type>`" compound branch existed (only the hardcoded "artifact or enchantment" pair was handled), silently dropping "or Dragon"; and the destination check only recognized "put it/them onto the battlefield", not "put **that card** onto the battlefield", so it silently defaulted to `YOU.hand`. Both fixed.
- Four `match_effect` sites referenced a bare `$target` (`DRAW`, `DISCARD`, `ADD_COUNTER` ×2 via `_infer_counter_subject`) with no `TARGET { }` block declaring it anywhere in the ability's output — an undeclared variable reference with zero gap marker. Fixed all four (Cerebral Vortex, Merciless Javelineer, Cinderhaze Wretch, The Wise Mothman). While in there, also recovered two entirely-dropped trailing clauses that the same unanchored regexes were silently discarding: Cerebral Vortex's "then `<this>` deals damage to that player equal to the number of cards they've drawn this turn" (uses the existing `$player.cards_drawn_this_turn` accessor), and Merciless Javelineer's "That creature can't block this turn" (`CANT { $target EFFECTS: [BLOCK] }`).
- Boseiju's `DESTROY` filter for "artifact, enchantment, or nonbasic land" collapsed to just `TYPE: "Artifact"` (flagged in the fourth pass) — fixed via filter-level `OR { }` with a nested `AND`/`NOT` for the "Land but not Basic" member, precedented by Section 14.1's `@PROTECTION` worked example. While fixing it, also found the *entire second sentence* of the same ability ("That player may search their library for a land card with a basic land type...") was silently dropped with no gap marker — the DESTROY regex matched only the first clause and returned. Added the `SEARCH`/`MOVE` composition, scoped to `$target.controller` (mirrors the spec's own Path to Exile opponent-search worked example).
- Ruthless Technomancer's "Sacrifice X artifacts" cost (flagged in the fourth pass) — `_parse_cost`'s sacrifice-count regex only recognized literal number words/digits, so "X" fell through to a fallback that took the whole remaining text as a literal type name (`"X Artifacts"`). Added a dedicated branch recognizing literal "X", binding the sacrificed collection as `$sacrificed` (`COUNT: RANGE 1..ALL` doubles as "X can't be 0"). Also widened the graveyard-reanimation effect's power-constraint regex to accept "with power X or less" → `POWER: LTE COUNT($sacrificed)`, which had previously been silently omitted entirely.

Every fix in this pass was verified via the standard regression workflow: full gap-list diff before/after (strict subset for the gap-closing fixes; byte-identical for the bug fixes, since those were wrong-output bugs rather than gaps) and a clean per-card `try/except` sweep. Six commits, no destructive changes.

**2026-07-23 gap-filling session (237 → 167 across ~35 commits, spec v0.53 → v0.55):** worked through generalizable patterns rather than single-card fixes — see `git log` for the full list. First pass (237→198) generalized "cast a `<color/type>` spell" and "Nth spell each turn" triggers; added the `ADD_MANA` effect-list form (Section 15.24); generalized mass `DESTROY`/`EXILE ALL`; added the "pay `{cost}`. If you do, effect" optional-cost idiom; generalized the `LOOK`/`REVEAL`-at-library pattern; added `REVEAL`/`LOOK` `COUNT: UNTIL { }` (**v0.54**, user-approved) for "reveal until you find X"; fixed free-cast `ALT_COST` detection on spells; added `BECOME_MONARCH`, the no-monarch condition, and the Propaganda attack-tax pattern (an existing spec worked example that had never been wired up).

Second pass (198→170) focused specifically on `static pattern unmatched` (53→~30): continuous dynamic P/T grants (`GRANT` with a direct `COUNT(...)` delta — no `WHERE`/`$X` indirection needed per the v0.44 "delta slots accept scalar expressions" rule); additive `TYPES`/`SUBTYPES`/`COLOR` grants ("X in addition to their other types"/"is all colors"); a conditional self-grant using `STATIC`'s own `CONDITION` field with `SUM(<collection>.<property>)`; and **v0.55**, three more user-approved additions — `ENCHANTED_BY: <FILTER { }>` filter field, `*` operator widened to `COST`/`REDUCTION` contexts, and `ADD_COUNTER` added to the `COST` schema (mirroring `REMOVE_COUNTER`) — which together closed Eriette of the Charmed Apple, Mystic Remora's Cumulative upkeep, and Auntie Ool's Ward—Blight cost. Also implemented "Firebending N" as a pure composition (a real `TRIGGERED` ability despite `classify_line` bucketing the bare keyword line as `STATIC` — the emitted block doesn't have to match the classifier's bucket, callers just append whatever `match_static` returns) and the spec's own pre-existing "Aminatou pattern"/"Propaganda pattern"/`ALTER`-retarget worked examples, which had never actually been wired to a parser pattern despite being fully specified.

Third pass (170→167, `static pattern unmatched` ~30→25) went looking for more classifier-level bugs rather than new primitives — found several places where a *correctly-specified* line was silently misrouted to the wrong matcher, not a missing pattern:
- `_strip_reminder` required reminder parentheticals to start with a capital letter, so `"({U}{B}, Return an unblocked attacker ...)"` (Commander ninjutsu) and `"({2}, Discard this card: ...)"` (Swampcycling) never got stripped — fixed to also accept a leading mana symbol. Twisted Abomination's Swampcycling now fully resolves; Yuriko's Commander ninjutsu now correctly reaches `KEYWORD` classification (an honest `UNKNOWN_KEYWORD` gap remains — no ninjutsu template exists yet, a separate undertaking).
- `classify_line`'s ETB-replacement and named-prefix-ability-word checks both required "this"/"it" or a comma-free prefix — Morophon's "As Morophon enters" (self-reference by proper name) and Aloy's "In You, All Things Are Possible — Whenever..." (comma in the ability-word label) both fell through to `STATIC`'s default. Fixed both; Morophon's whole 3-line ETB-choose-and-remember pattern is now implemented (`DECLARE`/`REPLACE`/`CHOOSE OPTIONS: CREATURE_TYPE`, the "Thriving Isle" idiom generalized from a fixed color list to an open type choice).
- `match_activated` never stripped a named-category prefix ("Channel —", "Chapter Master —") before parsing the cost, so `_parse_cost` saw the whole label+cost as one opaque token and silently emitted `# COST_UNKNOWN:` instead of a real `MANA:` field (Boseiju, Marneus Calgar) — pre-existing, not introduced this session, found while fixing Boseiju's cost-reduction splice.
- `CONSTRUCTED_OVERRIDE { COPY_LIMIT: ANY_NUMBER }` has been fully specified since v0.48 (Rat Colony *is* its own worked example) but was never wired into the parser at all — now handled as a header-level pre-scan, closing all four "a deck can have any number of cards named X" cards in one pass.
- Added `_splice_activation_reduction`: a from-scratch mechanism for a class of gap none of the earlier passes touched — a modifier sentence the tokenizer splits onto its *own line*, separate from the `ACTIVATED` ability it modifies ("This ability costs {1} less to activate for each legendary creature you control."). Finds the most recent `ACTIVATED` block's `COST { }` sub-block by brace depth (same technique as `_inject_may_true`) and splices in `REDUCTION:`, falling back to an honest gap when the ability it would modify is a `KEYWORD`-templated cost (Disguise, Equip) rather than a plain `COST { }` block — Fugitive Codebreaker and Crown of Gondor's Equip line still gap for exactly this reason, flagged but not solved.
- Extended the `DESTROY`-target regex to accept a color-word qualifier ("destroy target blue creature"), and added a conditional grant-of-a-whole-`ACTIVATED`-ability composition for Possessed Aven's Threshold ability (`GRANT` bodies may contain complete `TRIGGERED`/`ACTIVATED`/`STATIC` blocks per Section 15.26).
- Generalized the attack-trigger event to "Whenever one or more `<Type>` [creatures] you control attack" (Choco, Ur-Dragon, Aloy) — closes the event side for all three; the effect lines (discover, library-dig variants) are separate, harder gaps left alone.

A residual bug was found and flagged as a follow-up rather than fixed: Boseiju's `DESTROY` target ("artifact, enchantment, or nonbasic land an opponent controls") is a 3-way compound the filter builder doesn't handle, silently collapsing to just "Artifact" — pre-existing, unrelated to the cost-splice fix that surfaced it.

**Remaining `static pattern unmatched` gaps were deliberately left alone** rather than guessed at — each needs either a new primitive/macro (Blitz, dredge, Miracle-style per-zone grants don't apply here since the zone qualifier itself — "from your hand" on a *spells you cast* filter, not a card-in-hand filter — has no accessor; mana-cost-symbol substitution for K'rrik; a continuous "becomes a 4/4 creature" animation composition with no precedent in this corpus; a "count of distinct colors among a collection" aggregate for Sisay) or a design decision on genuinely ambiguous syntax (Yorion's Companion deck-size CONDITION has no worked example or "minimum deck size" accessor to build from — the Eminence "command zone or battlefield" idiom *was* closed this session, see below).

**Fourth pass (167→151) covered the `effect not matched` cluster, then the remaining `UNKNOWN_KEYWORD`s**, per explicit user direction to do those two in sequence. `effect not matched` dropped from a peak of ~78 (it's the category everything else funnels into by default) down to 66; `UNKNOWN_KEYWORD` from 14 to 5. Highlights:

- **Pure composition, no new primitives needed** — several already-fully-specified primitives had simply never been wired to a parser pattern: bare `SACRIFICE` as an *effect* (Section 15.30a — previously only existed as a cost field), `ATTACH` (Section 15.30b), `ADD_COUNTER` on a player subject (already documented: "applies to either a permanent or a player"), and Lord Xander's three "half X, rounded down" triggers (the spec's own `FLOOR(COUNT(...) / 2)` worked example, literally labeled "Lord Xander pattern").
- **v0.56** (user-approved): `GOAD` effect primitive (Section 15.35a); `WHEN_SACRIFICE` event (Section 5, distinct from `WHEN_DIES` — sacrifice is a specific action, not any battlefield-to-graveyard move); `.zone` property accessor + `OR()`/`AND()` boolean combinators for `CONDITION` expressions (Section 13/16) — used together to finally close the recurring Eminence "in the command zone or on the battlefield" idiom (Ur-Dragon, Edgar Markov, Sidar Jabari, Oloro) that three earlier passes had flagged but not solved. **Explicitly declined**: reusing `WHEN_TARGET` (currently only a `GRANT`-body cost modifier, Section 15.26) as a standalone `TRIGGERED` event — user pushed back that "target" carries precise MTG rules meaning and the existing `GRANT` usage may need revisiting alongside any standalone form, not just a quick reuse. Crystalline Nautilus's "becomes the target of a spell or ability" trigger remains a gap pending that design conversation.
- **v0.57** (user-approved): `$player.damage_dealt_this_turn` accessor + `COMBAT:`/`SOURCE: <FILTER {}>` filter fields (Appendix D.1, Section 14.1) + `@FREERUNNING("<cost>")` macro — closes Ezio's freerunning grant.
- **A CHOICE-of-keyword-grant pattern** for "gains your choice of A, B, C, or D" (Urza's Avenger) — distinct from a plain comma-list grant, which would otherwise treat every option as granted simultaneously rather than as alternatives.
- **Several more real, pre-existing bugs found and fixed, not just gaps closed:**
  - `_singularize`'s blanket `"ies" → "y"` rule mishandled real creature types that already end in "ie" and pluralize with a bare "s" (`"Zombies" → "Zomby"`, `"Faeries" → "Faery"` instead of `"Zombie"`/`"Faerie"`) — silent, affected any card using those types in plural form.
  - The bare "put a `<counter>` counter on `<subject>`" pattern only ever handled one specific compound tail ("those creatures gain X until EOT"); any other trailing clause was silently dropped. Korvold's "put a +1/+1 counter on Korvold **and draw a card**" was emitting only the `ADD_COUNTER`, silently missing the draw, with zero gap marker — this had been true since the very start of the session, just never surfaced because the *event* for that trigger didn't match until this pass's `WHEN_SACRIFICE` addition finally let the ability reach effect-matching at all.
  - **The big one**: `KeywordStore._render` stripped the outer braces off a captured mana expression before substituting into a keyword template's `{cost}` slot — so `@WARD("{2}")` rendered as `@WARD("2")`, `@EQUIP("{1}")` as `@EQUIP("1")`, `@SWAMPCYCLING("{2}")` as `@SWAMPCYCLING("2")`, etc., silently contradicting the spec's own canonical example (`@WARD("{2}")`, Section 1) for **every parameterized mana-cost keyword in the corpus**, the whole time, with no gap marker at all (this is orthogonal to the gap count — it affected already-"passing" cards). Also broke multi-symbol costs outright (Freerunning's "{B}{B}" would have rendered as `@FREERUNNING("B}{B"` — genuinely malformed, not just missing braces). Fixed to substitute the capture as-is.
  - The `CREATE_TOKEN` "with `<abilities>`" capture was unbounded (greedy `.+` to end of string), so any trailing sentence after a token-creation clause got fed to the keyword parser as if it were more keywords — e.g. Slime Against Humanity's "...with trample. Put X +1/+1 counters on it, where X is..." produced three bogus `UNKNOWN_KEYWORD` fragments instead of one real `@TRAMPLE` plus an honest gap. Also silently required the *singular* "creature token" — "creature token**s**" (plural) never matched at all, so Breya's "two 1/1 blue Thopter artifact creature token**s** with flying" silently lost the `@FLYING` grant entirely with the stray "s" as an orphaned fragment. Both fixed; also added quoted-token-ability parsing (`CREATE_TOKEN ... AS $token` + a separate `GRANT { $token ... }`, since a token's dynamic P/T-scaling text isn't part of its own fixed base-stat fields) which closes both "Urza" legends, and `AS $token` + `ATTACH` wiring for Ancestral Blade's "then attach this Equipment to it."

Given how many of these were "a correctly-specified thing silently misrouted or truncated, not a missing pattern," **the standing lesson from this whole session is: when generalizing or newly reaching a code path, always diff the full gap list AND spot-check a few outputs by eye, not just the count** — several of the worst bugs here (the keyword-brace stripping, the counter+draw drop, the plural-token miss) produced *zero* gap marker and were only found by actually reading rendered CDL output side-by-side with the oracle text while working on something adjacent.

**Several real correctness bugs were found and fixed along the way, not just gaps closed** — worth knowing about since they affected output that wasn't flagged as a gap:
- `_bind_event_block` was corrupting unmatched-event gap messages by appending `AS $event` to them.
- The "return target creature ... to hand" bounce pattern matched on prefix alone with no destination check, so a graveyard-reanimation clause ("return target creature card ... from your graveyard to the battlefield tapped") could silently mismatch as a bounce-to-hand.
- The graveyard-reanimation `MOVE` pattern silently dropped "with power N or greater/less" and tapped-state qualifiers.
- Austere Command's two mana-value-qualified creature-destruction modes ("mana value 3 or less" / "4 or greater") both silently collapsed to the same unqualified `DESTROY`, losing the MV split with no gap marker.
- The `LOOK`-at-library pattern emitted `ZONE:` instead of the spec's `FROM:` field (dead code — unreachable in this corpus until generalized), and unconditionally emitted a `MOVE` referencing an unbound `$chosen` when the destination clause didn't match (Birthing Ritual was hitting this silently, no gap marker, before the fix).
- `_word_to_num` had no entries past "eight", silently defaulting to 1 for "nine"/"ten" — now fixed for both.

A follow-up task was flagged (not yet done): several other bare `$target` references in `match_effect` (e.g. "target player draws N cards", "target opponent gains life") have no `TARGET {}` block declaring them anywhere in their ability's output — same class of bug as the ones above, found but out of scope for this session. Confirmed affected: Cerebral Vortex, Merciless Javelineer, Cinderhaze Wretch, The Wise Mothman.

### Outstanding background tasks

**All three resolved in the fifth pass** (see above) — bare `$target` declarations, Boseiju's compound `DESTROY` filter, and Ruthless Technomancer's "Sacrifice X" cost are fixed and committed. None currently outstanding.

`--bootstrap` (LLM-assisted keyword expansion) is still non-functional — `bootstrap_keyword()`'s HTTP request never sets `x-api-key`/`anthropic-version` headers and nothing reads an API key from the environment. Every call fails and is silently swallowed by a broad `except`. Fix it or add missing keywords to `keyword_store.json` by hand (that's what happened for `Riot`/`Flanking` this session).

## The automated encoding pipeline

`parser.py`, run directly from this directory:

```
oracle text
    ↓
Layer 1: TOKENIZER        — split oracle text into discrete ability lines
    ↓                        handles: newline separation, reminder text stripping,
                             keyword+modifier splitting (Disguise/Blitz pattern)
Layer 2: CLASSIFIER       — assign ability type to each line (CR 113.3 decision tree)
    ↓
Layer 3: SUB-CLASSIFIER   — identify structural shape within type
    ↓                        (event type, cost shape, effect shape, ...)
Layer 4: EMITTER          — produce CDL from shape
    ↓
CDL output + SPEC_GAP markers for unhandled lines
```

`ability_categories.md` is the rules-derived reference for what defines each ability category — consult it before writing a new classifier branch.

### Files

| File | Purpose |
|---|---|
| `parser.py` | Main parser — tokenizer, classifier, all emitters |
| `keyword_store.json` | Keyword definition store — patterns and CDL templates |
| `ability_categories.md` | Rules-derived corpus defining each ability category |
| `lang_spec_v0.50.md` | The spec — filename is stale (kept for continuity), content is current as of v0.66, see its own closing line |
| `mtg_card.txt` | Raw 294-card corpus, plain-text block format |
| `cards.json` | Same 294 cards, converted to the JSON list `parser.py` reads — regenerate via `convert_cards.py` if missing |
| `convert_cards.py` | One-off `mtg_card.txt` → `cards.json` converter |
| `scryfall_import.py` | Converts the cached Scryfall oracle-cards bulk file into `scryfall_corpus_full.json`, a measurement-only pool separate from the hand corpus |
| `analyze_full_pool.py` | Runs the parser over `scryfall_corpus_full.json`, reports % clean and gap-cluster frequency across the full real card pool |
| `confirmed_encodings.json` | Hand-verified `(card data, expected CDL output)` snapshots — see "Regression-checking a change" below |
| `confirm_encoding.py` | Snapshots a card's current output into `confirmed_encodings.json` — only run on output you've actually verified |
| `check_confirmed_encodings.py` | Re-renders every confirmed card and diffs against its snapshot — run before every commit alongside the gap-list diff |

### Running the parser

```bash
python parser.py "Sol Ring"                  # encode a single card
python parser.py "Force of Will" --gaps-only # encode, show only gap lines
python parser.py --all                       # encode all cards, print gap report (capped at first 50 gap lines — see below for getting the full list)
python parser.py "Card Name" --bootstrap      # LLM keyword resolution (currently broken, see above)
```

`--all`'s printed gap list is truncated to the first 50 lines even though the header count is accurate. To get the complete list for analysis, run inline instead:

```python
import json, parser as P
cards = json.load(open('cards.json', encoding='utf-8'))
store = P.KeywordStore('keyword_store.json')
gaps = [f"[{c['name']}] {l.strip()}" for c in cards
        for l in P.encode_card(c, store, False).split('\n') if '# SPEC_GAP:' in l]
```

Always pass `encoding='utf-8'` explicitly on any file you open when writing throwaway scripts against this data — see the cp1252 note above.

### Regression-checking a change

There's no test suite in the traditional sense, but there is now a real one for the specific thing a gap-count diff can't see. The established workflow:
1. Save the current full gap list (see snippet above) to a scratch file before changing anything.
2. Make the change.
3. Regenerate the gap list, `diff` old vs. new. A good change is a **strict subset** (lines removed, nothing new added) unless you can explain every new line.
4. Also run a full per-card `try/except` sweep before committing anything that touches shared regex/parsing helpers — a change to a shared helper (cost parsing, filter building) can crash on a card you didn't test individually. This bit us once this session (a `_parse_cost` regex anchored to end-of-string crashed on "Sacrifice six creatures **named Shadowborn Apostle**" — trailing text after the pattern you're targeting is common, don't assume your target card is the only shape).
5. **Run `python check_confirmed_encodings.py`.** A gap-list diff only proves the *set of unmatched lines* didn't grow — it says nothing about a line that keeps matching but starts rendering something different (and wrong). This is not hypothetical: a copy-paste typo this session (`_PROTECTION_COLORS`'s `"white": "U"` instead of `"W"`) produced zero new gaps and would have shipped silently broken if not caught by eye. `confirmed_encodings.json` holds hand-verified `(card data, expected CDL output)` pairs — self-contained, doesn't depend on `cards.json` or the gitignored Scryfall cache surviving — and the check re-renders every one and diffs byte-for-byte.
   - Whenever you hand-verify a new card's output against its real oracle text (which you should already be doing before trusting a fix — see the full-pool spot-check habit throughout this session's history below), snapshot it: `python confirm_encoding.py "Card Name" --source cards.json|scryfall_corpus_full.json --note "what this verifies"`. Only ever confirm output you've actually read and checked — this file is what future sessions trust as ground truth, and an unverified entry defeats the point.
   - A legitimate improvement will change a confirmed card's output on purpose (e.g. a gap closes). When that happens, re-run `confirm_encoding.py` on it to update the snapshot — don't just let the check fail silently or delete the entry.
6. Commit only after all three checks pass.

## Gap markers

- `# SPEC_GAP: <description>` — the parser classified the line but has no emitter pattern for it, or a supported pattern hit unrecognized structure it didn't want to guess at (see `_match_pay_or_effect`'s fallback behavior for an example of "gap honestly rather than emit something subtly wrong").
- `# UNKNOWN_KEYWORD: <text>` — classified as KEYWORD, not found in `keyword_store.json`.
- True spec gaps (primitives that genuinely don't exist yet, vs. missing emitter patterns) are also `# SPEC_GAP:` but named as such in the message, e.g. `ROLL_DIE — no primitive in spec v0.53`. The only confirmed true spec gap right now is `ROLL_DIE` (Mr. House) — dice rolling has no primitive and needs its own proposal (see Q13 below).

## Layer 2: Classifier decision tree (unchanged this session, still accurate)

Grounded in CR 113.3, 602–606, 614. Applied top to bottom; first match wins.

1. Loyalty cost (`+N:`, `0:`, `−N:`) → LOYALTY
2. "This X enters tapped" → ENTERS_TAPPED (header field)
3. "This spell can't be countered" → CANT_BE_COUNTERED (header field)
4. "As an additional cost to cast" → ADDL_COST (header field)
5. "rather than pay" / "without paying" → ALT_COST (header field)
6. "This spell costs X less to cast" → COST_REDUCTION (header field)
7. "As this [permanent] enters" / "As it" → REPLACEMENT (ETB form)
8. Begins with When/Whenever/At → TRIGGERED
   - Named prefix + "—" + When/Whenever/At → TRIGGERED (Landfall, Eminence, Alliance, Cheer, Trance, ...) — **the prefix is now stripped in `match_triggered` before any other processing**, so the underlying event pattern actually gets a chance to run. Previously the un-stripped prefix silently blocked every single one of these regardless of how well-supported the event was — see the "Strip named-category prefixes" commit.
   - Named prefix + "—" + "As long as" → STATIC (Threshold) — not yet stripped/handled the same way; still gaps.
9. Has cost colon (recognizable cost before ":") → ACTIVATED or MANA_ABILITY (MANA if: no target in cost + effect adds mana)
10. Keyword word(s) + optional param only → KEYWORD
11. Starts with "•" → CHOICE_OPTION
12. "N+ |" format → SAGA_CHAPTER
13. Contains "instead" / "skip" / "if X would" / "enters with" → REPLACEMENT
14. "Equipped/Enchanted creature" → EQUIPPED_GRANT
15. Card is Instant or Sorcery → SPELL_EFFECT
16. Default → STATIC

### Modal choices (CHOICE) — two independent assemblers, don't confuse them

- **SPELL body**: `_build_choice_block(oracle, card, matcher)` — scans the *whole* oracle text for a "Choose one —" header + `•` bullets, always wraps in a bare `SPELL { }` block, hardcodes `PLAYER: YOU`. This existed before this session and works.
- **ACTIVATED/TRIGGERED**: added this session. `_match_choice` is (still) a hard stub (`return "# SPEC_GAP: CHOICE block needed"`) when reached directly — but the *real* mechanism is now in the main per-line assembly loop in `assemble_cdl`: `_ends_with_choose_marker` detects a line ending in "choose one/two/... [that hasn't been chosen this turn] —", looks ahead and consumes the `•` bullet lines that follow, and `_splice_choice_block` substitutes the assembled `CHOICE` block for `_match_choice`'s gap placeholder wherever it shows up inside `match_activated`/`match_triggered`'s normal output. If an unrecognized interstitial clause keeps the placeholder from ever appearing (e.g. "sacrifice another creature. **When you do**, choose two —"), the consumed bullets are re-emitted as their original `orphan choice option` gaps rather than silently dropped — verified this reproduces the exact prior gap set for the cards where it applies (Caesar, Legion's Emperor; Jin Sakai, Ghost of Tsushima).

## Known, fixed-this-session bugs worth remembering (don't reintroduce)

- **`TYPE: [list]` is OR/IN semantics only.** `TYPE: ["Basic", "Land"]` matches *any* Land or *anything* "Basic" — wrong for "a basic land card," which needs **both**. Use `AND { TYPE: "Basic" TYPE: "Land" }` instead whenever oracle text describes one object satisfying multiple type-line words at once ("basic land", "artifact creature", "legendary creature"). Only use the list form when the oracle text itself says "or" between distinct alternatives. This bug recurred **three times** independently (including once by me, mid-session) before being fixed — Section 14.1 of the spec now has a worked example specifically to stop a fourth occurrence.
- **`MAY: TRUE` is a field inside the effect block's own braces**, not a bare trailing line after it (`DRAW { PLAYER: YOU COUNT: 1 MAY: TRUE }`, not `DRAW {...} \n MAY: TRUE`). The old may-wrapping code got this wrong for every optional effect, invisibly for single-line blocks and visibly-broken for multi-line ones. Fixed via `_inject_may_true`, which finds the block's own closing brace by tracking depth.
- **`SELF.controller` is retired.** Events have sources, not controllers — use `SELF.source.controller` (or bind it: `SELF.source.controller AS $caster`). This was an open design question the prior sandbox session left unresolved; now settled (v0.51).
- File opens need explicit `encoding="utf-8"` on this machine — see the cp1252 note above.
- Cost-parsing regexes for "sacrifice N `<type>`" must not anchor to end-of-string (`$`) — MTG text routinely has trailing qualifiers ("...named Shadowborn Apostle"). Use `\b` instead.

## Gap summary by ability category (verify — this drifts fast)

| Ability type | Status as of last commit |
|---|---|
| KEYWORD | Complete |
| LOYALTY | Complete |
| MANA_ABILITY | Complete |
| ACTIVATED | ~complete — CHOICE-on-activated now works (Breya); ROLL_DIE (Mr. House) remains a true spec gap |
| TRIGGERED | Substantially improved this session — short-name self-reference, named-prefix stripping, generalized ETB/DIES beyond "creature", the "may X unless Y pays" idiom, TRIGGER_COUNT for "triggers an additional time" all added. 53 event gaps and a share of the 103 effect gaps remain, mostly single-card bespoke phrasing at this point. |
| STATIC | Was "not started" per the prior handoff; now has generalized `[Other/Nontoken] <Type> you control have/get <grant>`, `<Type> tokens you control`, `all <Type> creatures`, `<Type> spells you cast`, Ward non-mana costs, and TRIGGER_COUNT. 54 gaps remain, increasingly single-card. |
| CHOICE_OPTION | Mostly resolved via the new ACTIVATED/TRIGGERED assembler above — 9 `orphan choice option` gaps remain, all cases where an interstitial clause the parser doesn't yet recognize prevents the choice header from being detected. |
| SPELL_EFFECT | Shares `match_effect` with TRIGGERED/ACTIVATED — most remaining gaps here are bespoke single-card effect text. |
| Header fields (ENTERS_TAPPED/CANT_BE_COUNTERED/ADDL_COST/ALT_COST) | Complete |

Most remaining gaps are in `match_effect`, shared across TRIGGERED, ACTIVATED, and SPELL_EFFECT — a new pattern there benefits all three.

## Deferred this session — worth a look before assuming they're hard

- **`_match_damage`'s `TARGET_CLASSES` for "target creature you control" wasn't audited as thoroughly as the plain "target player or planeswalker" bug** (which *was* fixed — see `_target_class_for`). Spot-check a few DAMAGE outputs before trusting them blanket.
- **"X or another `<Type>` you control enters"** (Maralen, Fae Ascendant; Pantlaza, Sun-Favored; High Perfect Morcant; Go-Shintai of Life's Origin) — needs `FILTER { OR { SELF, TYPE: [...] CONTROLLER: YOU } }` or similar. Not implemented: the spec documents `OR { }` as a filter criterion but has zero worked examples, and combining it with a bare `SELF` alternative isn't directly precedented anywhere in the corpus's existing "successful" output. Low risk to try, but flagged rather than guessed at.
- **Hollowmurk Siege / Outpost Siege's "As this enchantment enters, choose Sultai or Abzan" pattern** — a *persistent, named-mode* choice where each mode is a full alternate ability description ("• Sultai — Whenever a counter is put on a creature you control, draw a card"), not a one-shot modal effect. Structurally different from the CHOICE assembler built this session (which handles one-shot "Choose one — do X / do Y" effects). No primitive or established pattern for "pick a mode once, that mode's ability is active for the rest of the game" exists yet.
- **Ward non-mana costs**: "Ward—Pay 2 life" and "Ward—Sacrifice a Food" work (single-type sacrifice). "Ward—Sacrifice a legendary artifact or legendary creature" (compound "X or Y" cost) and "Ward—Blight 2" (an unrecognized cost mechanic) correctly fall through to a gap rather than guess.
- Deck-construction-rule lines ("A deck can have any number of cards named X", "Companion — ...") are header/format-level flags, not real abilities — no CDL field exists for them and it's unclear the synergy-model consumer needs one. Left alone; worth a design question if they start mattering.

## Spec change protocol (unchanged, followed this session for `TRIGGER_COUNT`)

1. Surface the gap with a `# SPEC_GAP:` marker and describe what's needed.
2. Check whether an existing primitive can express it via composition — most gaps this session turned out to be missing *parser* patterns, not missing *spec* constructs. Reused `AND { }` (already documented, never used — that's *why* the OR/AND bug existed) rather than inventing a new field, for example.
3. If a new primitive is genuinely needed, propose it with a concrete example against a real card, and get explicit approval before touching the spec. `TRIGGER_COUNT` (Section 15.44, v0.53 — "triggered ability triggers an additional time," no prior construct could express duplicate ability triggers) went through this process this session.
4. Bump version: minor (X.Y) for structural changes/new primitives, patch (X.Y.Z) for clarifications only.
5. Apply spec + parser changes together, verify via the regression workflow above, commit both in one pass with the reasoning in the commit message (future sessions read `git log`, not just this file).

## Key design decisions — do not re-open unless a card forces it

**Updated this session:**
- `SELF.controller` is retired — use `SELF.source.controller`. Events have sources; sources have controllers.
- `TYPE: [list]` is OR only. Use `AND { TYPE: "X" TYPE: "Y" }` when one object needs multiple type-line words.
- `MAY: TRUE` is a field inside the effect block's braces, not a trailing sibling line.
- `TRIGGER_COUNT { FILTER { } CAUSE? COUNT }` — new STATIC primitive for "triggers an additional time" effects (Section 15.44).

**Carried over from before, still current:**
- Variable binding: `AS $name` binding suffix (`TARGET { } AS $target`). `!var` = immutable snapshot (cast/trigger time); `$var` = mutable reference (resolution time). `DECLARE:` at card level for explicit forward declarations. `$X`/`$Y`/`$Z` auto-bound from mana cost when `{X}`/`{Y}`/`{Z}` present.
- Events: `WHEN_` = triggered (stack) — `WHEN_ATTACKS`, `WHEN_DIES`, `WHEN_ZONE_CHANGE`, etc. `AS_` = simultaneous/replacement-eligible (no stack, rule 614.12a) — `AS_ETB`, `AS_DAMAGE`, `AS_GAIN_LIFE`, etc. `@WHEN_ETB`/`@WHEN_DRAW` are macros. `WHEN_DIES`/`WHEN_CAST` are NOT zone-change macros — distinct game events with their own stack/timing semantics. Phase/step events: `FILTER` optional, omit for "any player."
- `REPLACE { EVENT: AS_<event> { FILTER } AS $event WITH: [ ... FROM $event { } ] }` for true substitution; `WHEN_ZONE_CHANGE { FROM? TO? FILTER }` for zone-change triggers.
- `GRANT`: `ZONE?` field scopes to a zone (default `BATTLEFIELD`). `WHEN_<action>` blocks in body attach `ADDL_COST` to specific actions. Bare `mana_cost` in grant body = implicit subject. `@WARD` expands to `GRANT { SELF WHEN_TARGET { } ADDL_COST: MANA: "<cost>" }` for the mana-cost form — non-mana Ward costs substitute a different `ADDL_COST` value (see `match_static`'s Ward handling).
- `SELECTION` replaced `AT_LEAST`/`LIMIT` everywhere. `SELECTION: RANGE 0..N` = "up to N"; `SELECTION: ALL` = all matching. `COUNT` on effect primitives = quantity of *effect*, not object selection. Property accessor valid on RHS of filter comparisons (`POWER: GT SELF.base_power`).
- Power/toughness (§13.1): `power`/`toughness` = effective; `base_power`/`base_toughness` = layer 7b; `mod_power`/`mod_toughness` = layer 7c+ net modifications. `GRANT { POWER: +N }` writes `mod_power`.
- `MV` = mana value (replaces `CMC`). Mana arithmetic via `+`/`-` on mana expression strings; engine floors at `"{0}"`.
- `CHANGE_CONTROL`/`SACRIFICE` (effect primitive) exist; `VILLAINOUS_CHOICE` retired in favor of `CHOICE { PLAYER: OPPONENT }`; `OBJECT:` field retired everywhere.
- Player collections: `PLAYERS`/`OPPONENTS`; `$player.is_monarch`, `$player.spells_this_turn`, etc.

## Open questions

| ID | Question | Status |
|---|---|---|
| Q6 | Saga, Class — phased/conditional ability enabling | Open |
| Q10 | COPY constructs (`COPY_SPELL`, `COPY_PERMANENT`, `COPY_OF`) — provisional | Open |
| Q11 | Event property appendix — full enumeration of `$event` fields per event type | Flagged |
| Q13 | `ROLL_DIE` primitive — needed for Mr. House and dice-rolling cards | Open — no mechanism defined |
| Q14 | CHOICE assembly on activated abilities (Breya) | Closed |
| Q15 | Named-prefix trigger coverage (Eminence, Landfall, Alliance, Cheer, Trance, ...) | **Closed** — prefix stripping implemented; the Eminence "command zone or battlefield" condition itself (Ur-Dragon, Edgar Markov, Sidar Jabari, Oloro) closed in the 2026-07-23/24 session via `.zone` + `CONDITION` `OR()` (v0.56) |
| Q16 | "Choose X or Y" persistent named-mode STATIC pattern (Hollowmurk Siege, Outpost Siege) | Open — distinct from the one-shot modal CHOICE assembler |
| Q17 | `SELF` as an `OR {}` filter alternative ("X or another Type you control enters") | Open — composition looks plausible but no worked example anywhere to confirm the syntax |
| Q18 (new) | `WHEN_TARGET` as a standalone `TRIGGERED` event, not just a `GRANT`-body cost modifier (Crystalline Nautilus: "When this permanent becomes the target of a spell or ability, sacrifice it.") | **Explicitly deferred by user** — "target" carries precise MTG rules meaning; a quick reuse was proposed and declined pending more careful thought, possibly revisiting the existing `GRANT` usage too, not just adding a standalone form |
| Q19 (new) | `Commander ninjutsu`/plain `Ninjutsu` keyword — a distinct special-action mechanic (swap in from hand/command zone by returning an unblocked attacker), no macro defined | Open — user said to specialize from a plain `Ninjutsu` macro if one already existed; none does, so left as a gap rather than inventing the mechanic from scratch (Yuriko, the Tiger's Shadow) |

## Known complex cards — handle carefully

| Card | Complexity |
|---|---|
| Mr. House, President and CEO | `ROLL_DIE` — true spec gap |
| Slime Against Humanity | Variable X with graveyard-count condition |
| Psychic Paper | Copy-name mechanic — no primitive |
| Urza, Chief/Lord High Artificer | Token with static ability in reminder text |
| Shorikai, Genesis Engine | Token with crew ability in reminder text |
| Urza's Avenger | "Your choice of" keyword grant |
| Hollowmurk Siege, Outpost Siege | Persistent named-mode choice (Q16) |
| Sauron, the Dark Lord | Ward with a compound "legendary artifact or legendary creature" sacrifice cost |
| Auntie Ool, Cursewretch | "Ward—Blight 2" — unrecognized cost mechanic |
| Cards with Saga | Chapter triggers work; Q6 (phased enabling) still open |

## Spec structure overview (v0.66)

Section 1: Syntax conventions · Section 2: Card structure (2.1 `COST_REDUCTION`, 2.2 `ALT_COST`, 2.3 `ADDL_COST`, 2.4 `KEYWORD` blocks, 2.5 `CONSTRUCTED_OVERRIDE`) · Section 3: Ability block types · Sections 4–7.6: ACTIVATED (COST schema has `ADD_COUNTER?:` (v0.55), mirroring `REMOVE_COUNTER`), TRIGGERED, STATIC, SPELL, MANA_ABILITY, LOYALTY · Section 8: TARGET · Section 9: CHOOSE · Section 10: CHOICE · Section 11: Variable binding · Section 12: Collections · Section 13: Scalar functions + property accessors (13.1 power/toughness model; `*` scaling operator widened to `COST`/`REDUCTION` contexts (v0.55); `.zone` accessor (v0.56)) · Section 14: FILTER (14.1 has an `AND {}` vs. `TYPE: [list]` worked example; `ENCHANTED_BY: <FILTER { }>` (v0.55); `COMBAT:`/`SOURCE: <FILTER { }>` (v0.57)) · Section 15: Effect vocabulary (... 15.6 `MOVE` — `FILTER?`/`SELECTION` for mass moves (v0.59), mirroring `DESTROY`/`EXILE` ... 15.10a `MAX_HAND_SIZE` (v0.61) ... 15.18a `REVEAL`/`LOOK` — `COUNT: UNTIL { FILTER { } AS $match? }` (v0.54), for "reveal from the top until you find X" ... 15.26 `GRANT` — `DAMAGE_ASSIGNMENT: POWER \| TOUGHNESS` (v0.59) ... 15.30a `SACRIFICE` (effect form) · 15.30b `ATTACH` · 15.31 `COPY_SPELL` — bare-subject form added (v0.60), `NEW_TARGETS` renamed `RETARGET` to match already-shipped parser output · 15.33 `COPY_OF` (in `CREATE_TOKEN` — finally stress-tested against real copy cards in the sixth pass, Q10 progress) · 15.34a `PLAY` (finally wired to a parser pattern in the fifth pass — impulse draw) · 15.35a `GOAD` (v0.56) ... 15.42 `DELAYED_TRIGGER`, 15.43 `ALTER`, 15.44 `TRIGGER_COUNT`) · Section 16: Conditional expressions (`CASE`; `OR()`/`AND()` boolean combinators (v0.56)) · Section 17: `REPLACE` · Section 18: `CANT` · Section 18a: `NULLIFY` (v0.59) — structural inverse of `CANT`, suppresses a restriction's effect without removing its source · Section 19: Temporal expressions · Sections 20–22: Player descriptors, Object descriptors, `MAY` · Section 23: Keywords (parameterized activation-cost macros — `@EQUIP`, `@DISGUISE`, `@CYCLING` variants, etc. — accept an optional `REDUCTION` field (v0.58); `@DISGUISE`/`@ENCHANT` documented, previously builtin-only/undocumented) · Section 24: Open questions · Section 25: Version history (now through v0.61) · Appendix A: Keyword & macro definitions (now includes `@FREERUNNING`, `@BANDING`, `@AMASS` (v0.61) — built from existing primitives, not a new core one) · Appendix B: Common token definitions · Appendix C: Counter definitions · Appendix D: Engine-required property accessors (now includes `$player.damage_dealt_this_turn`).

New events since v0.56: `WHEN_SACRIFICE { FILTER { } }` (Section 5) — distinct from `WHEN_DIES`; `WHEN_TAPPED { FILTER { } }` (Section 5, v0.58) — a permanent becomes tapped regardless of cause.

## On the "cards already encoded" list from prior handoffs

The previous version of this file had a ~150-card hardcoded list of "already encoded, skip these." **That list is deleted here on purpose** — it's exactly the kind of stale artifact that caused confusion this session (documented gap counts that turned out not to reflect this checkout at all). If you need to know what's encoded cleanly, run `python parser.py --all` and read the gap report; anything not listed there is clean. Don't hand-maintain a parallel list that can drift from the actual parser output.
