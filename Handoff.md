CDL Project Handoff
What we’re building

CDL (Card Description Language) — a structured, machine-readable format for encoding MTG card rules text. The primary consumer is a model that learns card synergies from co-occurrence data in decks. Encodings must be consistent, complete, and rules-accurate.

Core philosophy: Bottom-up spec development driven by encoding real cards, not speculative design. Gaps discovered during encoding trigger spec changes rather than speculative top-down design. New sets should rarely require spec changes — only genuinely novel game mechanics that can’t be expressed in existing primitives should force a revision.

Methodology is intentionally open. The rule-based parser is the current primary tool, but LLM-assisted encoding, hybrid approaches, or other mechanisms are explicitly allowed and encouraged where they make sense. The right test is: does the output consistently match what a rules-accurate hand-encoding would produce?

Current spec version: v0.49

Spec lives in the project file Lang_Spec_V0.49. Each session:

Copy spec to /home/claude/language_spec.md
Copy card list to /home/claude/cards.json (via the parser setup in cdl_parser/)
Verify spec version matches expected
Read this handoff
The automated encoding pipeline

This is the primary tool going forward. It lives at /home/claude/cdl_parser/parser.py.

Architecture
oracle text
    ↓
Layer 1: TOKENIZER        — split oracle text into discrete ability lines
    ↓                        handles: newline separation, reminder text stripping,
                             keyword+modifier splitting (Disguise/Blitz pattern)
Layer 2: CLASSIFIER       — assign ability type to each line
    ↓                        follows CR 113.3 decision tree strictly
Layer 3: SUB-CLASSIFIER   — identify structural shape within type
    ↓                        (cost shape, output shape, side effects, etc.)
Layer 4: EMITTER          — produce CDL from shape
    ↓
CDL output + SPEC_GAP markers for unhandled lines

The key design principle across all layers: use only constructs that are grounded in the MTG Comprehensive Rules. The ability_categories.md corpus is the reference document for what defines each category.

Files
File	Purpose
cdl_parser/parser.py	Main parser — tokenizer, classifier, all emitters
cdl_parser/keyword_store.json	Keyword definition store — patterns and CDL templates
cdl_parser/ability_categories.md	Rules-derived corpus defining each ability category
cards.json	All 294 cards as structured JSON (parsed from mtg_cards)
language_spec.md	Working copy of the spec
Running the parser
bash
# Encode a single card
python3 cdl_parser/parser.py "Sol Ring"

# Encode and show only gaps
python3 cdl_parser/parser.py "Force of Will" --gaps-only

# Encode all cards and produce gap report
python3 cdl_parser/parser.py --all

# Bootstrap unknown keywords via LLM
python3 cdl_parser/parser.py "Card Name" --bootstrap
Gap markers

Two types of gap marker appear in output:

# SPEC_GAP: <description> — the parser classified the line but has no emitter pattern for it. The classification is correct; a new pattern needs to be written.
# UNKNOWN_KEYWORD: <text> — a line classified as KEYWORD but not found in the keyword store. With --bootstrap, the LLM is called once to generate a store entry, which is then persisted and used deterministically from that point on.

True spec gaps (primitives that don’t exist in v0.49) are also marked # SPEC_GAP: with a note. Currently the only confirmed true spec gap is ROLL_DIE (Mr. House).

Layer 1: Classifier
Decision tree (strict priority order)

Grounded in CR 113.3, 602–606, 614. Applied top to bottom; first match wins.

1.  Loyalty cost (+N:, 0:, −N:)           → LOYALTY
2.  "This X enters tapped"                 → ENTERS_TAPPED      (header field)
3.  "This spell can't be countered"        → CANT_BE_COUNTERED  (header field)
4.  "As an additional cost to cast"        → ADDL_COST          (header field)
5.  "rather than pay" / "without paying"   → ALT_COST           (header field)
6.  "This spell costs X less to cast"      → COST_REDUCTION     (header field)
7.  "As this [permanent] enters" / "As it" → REPLACEMENT        (ETB form)
8.  Begins with When/Whenever/At           → TRIGGERED
    Named prefix + "—" + When/Whenever/At → TRIGGERED          (Landfall, Eminence, etc.)
    Named prefix + "—" + "As long as"     → STATIC             (Threshold)
9.  Has cost colon (recognizable cost      → ACTIVATED or MANA_ABILITY
    before ":")                              (MANA if: no target in cost + effect adds mana)
10. Keyword word(s) + optional param only  → KEYWORD
11. Starts with "•"                        → CHOICE_OPTION
12. "N+ |" format                          → SAGA_CHAPTER
13. Contains "instead" / "skip" /          → REPLACEMENT
    "if X would" / "enters with"
14. "Equipped/Enchanted creature"          → EQUIPPED_GRANT
15. Card is Instant or Sorcery             → SPELL_EFFECT
16. Default                                → STATIC
Key classifier rules from the CR

Mana ability (CR 605.1a): An activated ability is a mana ability if ALL of:

No target in the cost
Could add mana when it resolves
Not a loyalty ability

Side effects (damage to self, conditional sacrifice, spending restrictions) do NOT disqualify. Only having target in the cost disqualifies.

Named-prefix triggers: Landfall — Whenever... is TRIGGERED. Threshold — As long as... is STATIC. The word after — determines the type.

Keyword + cost modifier on one line: Disguise {5}{R}. This cost is reduced by {1} for each... — the tokenizer splits this into two lines before classification: one KEYWORD, one STATIC. Signal is a known keyword word followed by . This [ability/spell/cost]....

Layer 2: Keyword store

keyword_store.json maps keyword names to CDL templates. Each entry:

json
{
  "Flying": {
    "form": "simple",
    "pattern": "^[Ff]lying$",
    "cdl_template": "@FLYING",
    "source": "builtin",
    "reviewed": true
  }
}

Forms:

simple — keyword word alone
parameterized — keyword word + cost/number (Ward {2}, Crew 3)
complex — keyword with non-trivial expansion (Affinity for artifact creatures)

Bootstrap flow: When --bootstrap is passed and an UNKNOWN_KEYWORD is encountered, the parser calls the API once with the spec as context, generates a store entry, validates it, and persists it. All subsequent cards are then deterministic for that keyword. Entries with "reviewed": false should be manually verified before treating as authoritative.

Currently 45 entries. All keywords in the 294-card corpus are covered.

Layer 3: Mana ability shapes

All 56 mana ability lines in the corpus are covered. Shape taxonomy for reference:

Cost shapes: TAP · MANA+TAP · MANA+TAP+SAC · TAP+REMOVE_COUNTER · TAP_CREATURES · ZERO

Output shapes:

SINGLE_SYMBOL — Add {G}.
MULTI_SYMBOL_FIXED — Add {C}{C}. → { "{C}{C}" }
TWO_COLOR_CHOICE — Add {U} or {B}. → { CHOICE ["{U}", "{B}"] }
THREE_COLOR_CHOICE — Add {G}, {W}, or {U}.
ANY_COLOR — Add one mana of any color. → { ANY }
ANY_COLOR+RESTRICTION — restriction folded into ADD_MANA as RESTRICTION: annotation
ANY_COLOR+SCOPE — Add one mana of any color in your commander's color identity.
ANY_ONE_COLOR — Add two mana of any one color. → { ANY_ONE COUNT: 2 }
VARIABLE_X — Add X mana in any combination of... → { X_OF CHOICE [...] }
PER_COUNT — Add {G} for each creature you control. → { "{G}" PER: COUNT(...) }
SYMBOL_OR_CHOSEN — Add {U} or one mana of the chosen color.
EXILED_CARD_COLOR — { ANY_OF $exiled.colors }
OPPONENT_LAND_COLOR — { ANY_OF OPPONENT.lands.producible_colors }

Side effects (damage, conditional sacrifice) go into EFFECT: [...] inside the MANA_ABILITY block.

Layer 4: Activated ability coverage

58/62 lines covered (94%). The 4 remaining gaps:

Card	Gap	Type
Mr. House	ROLL_DIE	True spec gap — no primitive in v0.49
Breya, Etherium Shaper	CHOICE on activated	Complex — CHOICE assembly not yet built
Herd Heirloom	Grant with power filter condition	Pattern gap
Rin and Seri (partial)	Named-card damage + life gain compound	Pattern gap
Current gap summary (as of this handoff)

302 total SPEC_GAP markers across 294 cards

Ability type	Lines	Status
KEYWORD	84	✅ Complete
LOYALTY	3	✅ Complete
MANA_ABILITY	56	✅ Complete
ACTIVATED	62	94% — 4 gaps remain
TRIGGERED	161	Next up — largest category
STATIC	90	Not started
SPELL_EFFECT	72	Partially — shared with activated
CHOICE_OPTION	36	Not started (needs CHOICE assembly)
EQUIPPED_GRANT	7	Partially covered
REPLACEMENT	12	Partially covered
SAGA_CHAPTER	3	Partially covered
ENTERS_TAPPED / CANT_BE_COUNTERED / ADDL_COST / ALT_COST	19	✅ Complete (header fields)

Most remaining gaps are in the effect emitter (match_effect) which is shared across TRIGGERED, ACTIVATED, and SPELL_EFFECT. Fixing a pattern there benefits all three.

Next work: TRIGGERED

TRIGGERED is the largest single category (161 lines, 26% of all oracle text). The classifier is complete and accurate. The work needed is:

Layer 2 — event sub-classification: Map trigger condition text to CDL event descriptors. Current coverage is partial. Known event types in the corpus:

WHEN_ETB — When/Whenever this X enters (macro: @WHEN_ETB)
WHEN_DIES — When/Whenever this creature/a creature dies
WHEN_ATTACKS — Whenever this creature/a creature attacks
WHEN_CAST — Whenever you/an opponent casts a spell
@WHEN_DRAW — Whenever you/a player draws a card
WHEN_DAMAGE_DEALT — Whenever this creature deals combat damage
WHEN_UPKEEP_BEGIN / WHEN_END_STEP_BEGIN / WHEN_DRAW_STEP_BEGIN / WHEN_COMBAT_BEGIN
WHEN_ZONE_CHANGE — zone changes (landfall, graveyard-leave patterns)
WHEN_COUNTER_ADDED — counter placement triggers
WHEN_LORE_COUNTER_ADDED — saga chapter triggers

Unmatched events should emit # SPEC_GAP: event not matched: <trigger text> and are the primary gap source in TRIGGERED.

Layer 3 — effect coverage: Most effect patterns are already in match_effect. The remaining gaps are specific patterns that need to be added.

Spec change protocol

When a gap represents a missing CDL primitive (not just a missing emitter pattern):

Surface the gap with a # SPEC_GAP: marker and describe what’s needed
Check whether an existing primitive can express it via composition
If a new primitive is genuinely needed, propose it with a concrete example card
Get explicit approval before modifying the spec
Bump version: minor (X.Y) for structural changes, patch (X.Y.Z) for clarifications
Apply changes in a single Python pass, verify, present the updated spec file

New sets introducing new keywords should almost always be handled by adding a keyword store entry, not modifying the spec. A new primitive is only needed when the game mechanic itself is novel at the rules level (e.g. dice rolling, dungeon mechanics, day/night).

Key design decisions — do not re-open unless a card forces it
Variable / binding
AS $name is the binding suffix: TARGET { } AS $target, EXILE { } AS $exiled
!var = immutable snapshot (cast/trigger time). $var = mutable reference (resolution time)
DECLARE: at card level for explicit forward declarations
$X/$Y/$Z auto-bound from mana cost when {X}/{Y}/{Z} present
Events
WHEN_ = triggered (stack): WHEN_ATTACKS, WHEN_DIES, WHEN_ZONE_CHANGE, etc.
AS_ = simultaneous (no stack, rule 614.12a): AS_ETB, AS_DAMAGE, AS_GAIN_LIFE, etc.
@WHEN_ETB and @WHEN_DRAW are macros for WHEN_ZONE_CHANGE { TO: BATTLEFIELD } and WHEN_ZONE_CHANGE { FROM: library TO: hand }
WHEN_DIES is NOT a zone change macro — it’s a distinct game event
WHEN_CAST is NOT a zone change macro — involves stack, timing rules
Phase/step events: FILTER optional — omit for any player’s occurrence, FILTER { YOU } for yours
REPLACE / WHEN_ZONE_CHANGE
REPLACE { EVENT: AS_<event> { FILTER } AS $event WITH: [ ... FROM $event { } ] } — true substitution
WHEN_ZONE_CHANGE { FROM? TO? FILTER } — fires when objects move between zones
GRANT
ZONE? field — grants to objects in specified zone (default BATTLEFIELD)
WHEN_<action> blocks in body — attaches ADDL_COST to specific actions
mana_cost bare property in grant body refers to implicit subject
@WARD expands to GRANT { SELF WHEN_TARGET { } ADDL_COST: MANA: "<cost>" }
FILTER / SELECTION / TARGET
SELECTION replaces AT_LEAST/LIMIT in all FILTER and TARGET blocks
SELECTION: RANGE 0..N = “up to N”; SELECTION: ALL = all matching
COUNT on effect primitives = quantity of effect (not object selection)
TARGET_CLASSES inside CHOOSE FILTER — engine resolves zones automatically
Property accessor valid on RHS of filter comparisons: POWER: GT SELF.base_power
Power/Toughness model (Section 13.1)
power/toughness = effective (oracle text default)
base_power/base_toughness = layer 7b only
mod_power/mod_toughness = layer 7c+ net modifications
MODIFY/GRANT { POWER: +N } writes mod_power
Mana / ADD_MANA
Block form: { COLORS: [...] COUNT?: <N | scalar> MODE?: <ALL | UNIFORM> }
MODE: UNIFORM = choose one color, produce COUNT of it
MODE: ALL = one of each color in list
Mana arithmetic: $card.mana_cost - "{4}" — engine floors at "{0}"
MV = mana value property accessor (replaces CMC)
CHANGE_CONTROL / SACRIFICE (effect)
CHANGE_CONTROL { <subject> NEW_CONTROLLER DURATION? } — exchange via two sequential with ! snapshots
SACRIFICE { <subject> | PLAYER FILTER { ... SELECTION: N } } — forced sacrifice
CONSTRUCTED_OVERRIDE
COPY_LIMIT: ANY_NUMBER for unlimited copies
COMPANION { CONDITION } for companion restriction
OUTSIDE_GAME zone — distinct from ANY
Player collections
PLAYERS = all players; OPPONENTS = all opponents
$player.is_monarch, $player.life_lost_this_turn, $player.life_gained_this_turn
Retired / renamed
AT_LEAST/LIMIT in FILTER/TARGET → SELECTION
ALL_OPPONENTS → OPPONENTS
CMC → MV
VILLAINOUS_CHOICE removed — use CHOICE { PLAYER: OPPONENT }
OBJECT: field — permanently retired from all effect blocks
Open questions
ID	Question	Status
Q2	DFC / Adventure cards — card structure extension	Partially closed — FACE blocks for DFC, ADVENTURE for adventures
Q6	Saga, Class — phased/conditional ability enabling	Open
Q10	COPY constructs — COPY_SPELL, COPY_PERMANENT, COPY_OF — provisional	Open
Q11	Event property appendix — full enumeration of $event fields per event type	Flagged
Q12	DECK_RULE / CONSTRUCTED_OVERRIDE for format-level rules	Partially closed — CONSTRUCTED_OVERRIDE added v0.48
Q13	ROLL_DIE primitive — needed for Mr. House and dice-rolling cards	Open — no mechanism defined in v0.49
Q14	CHOICE assembly on activated abilities (Breya)	Open
Q15	Named-prefix trigger coverage — Dog/Cat spell triggers, Myr triggers, etc.	Open — TRIGGERED layer not yet fully implemented
Known complex cards — handle carefully

These require attention beyond standard patterns:

Card	Complexity
Mr. House, President and CEO	ROLL_DIE — true spec gap
Breya, Etherium Shaper	CHOICE on activated ability
Slime Against Humanity	Variable X with graveyard count condition
Psychic Paper	Copy-name mechanic — no primitive
Urza, Chief/Lord High Artificer	Token with static ability in reminder text
Shorikai, Genesis Engine	Token with crew ability in reminder text
Urza’s Avenger	“Your choice of” keyword grant
Fugitive Codebreaker	Disguise — keyword+modifier split now handled, but face-down mechanics still open (Q2)
Cards with Saga	Chapter triggers — SAGA_CHAPTER classification works, but Q6 (phased enabling) still open
Spec structure overview (v0.49)
Section 1: Syntax conventions
Section 2: Card structure (2.1 COST_REDUCTION, 2.2 ALT_COST, 2.3 ADDL_COST, 2.4 KEYWORD blocks, 2.5 CONSTRUCTED_OVERRIDE)
Section 3: Ability block types
Sections 4–7.6: ACTIVATED, TRIGGERED, STATIC, SPELL, MANA_ABILITY, LOYALTY
Section 8: TARGET
Section 9: CHOOSE
Section 10: CHOICE
Section 11: Variable binding
Section 12: Collections
Section 13: Scalar functions + property accessors (13.1 power/toughness model)
Section 14: FILTER
Section 15: Effect vocabulary (15.6 MOVE, 15.26 GRANT, 15.27a CHANGE_CONTROL, 15.28a REGENERATE, 15.30a SACRIFICE, 15.30b ATTACH, 15.31 COPY_SPELL, 15.32 COPY_PERMANENT, 15.33 COPY_OF, 15.34 CAST, 15.34a PLAY, 15.41 STATS, 15.42 DELAYED_TRIGGER)
Section 16: Conditional expressions — CASE
Section 17: REPLACE
Section 18: CANT
Section 19: Temporal expressions
Sections 20–22: Player descriptors, Object descriptors, MAY
Section 23: Keywords
Section 24: Open questions
Section 25: Version history
Appendix A: Keyword & macro definitions
Appendix B: Common token definitions
Appendix C: Counter definitions
Cards already encoded — skip these

Aminatou Veil Piercer, Ancestral Blade, An Offer You Can’t Refuse, Ancient Den, Ancient Tomb, Anguished Unmaking, Arcane Denial, Arcane Signet, Assassin’s Trophy, Atraxa Praetors Voice, Austere Command, Avacyn’s Pilgrim, Baleful Strix, Beast Within, Birds of Paradise, Birthing Ritual, Blasphemous Act, Boros Charm, Boseiju Who Endures, Brainstorm, Captivating Crew, Cerebral Vortex, Chaos Warp, Chrome Mox, Counterspell, Crackling Doom, Crown of Gondor, Cultivate, Cyclonic Rift, Damn, Dark Ritual, Deadly Dispute, Deadly Rollick, Deathrite Shaman, Demonic Tutor, Dovin’s Veto, Elspeth Storm Slayer, Elvish Mystic, Enlightened Tutor, Esper Sentinel, Eternal Witness, Faithless Looting, Farewell, Farseek, Feed the Swarm, Festercreep, Fierce Guardianship, Fires of Yavimaya, Force of Will, Frantic Search, Fraying Line, Frostboil Snarl, Gaea’s Cradle, Gamble, Garruk’s Uprising, Geistwave, Generous Gift, Growth Spiral, Heroic Intervention, Hollowmurk Siege, Icetill Explorer, Ignoble Hierarch, Imperial Seal, Jeska’s Will, Kaalia of the Vast, Kodama’s Reach, Kotis the Fangkeeper, Krenko Mob Boss, Kutzil Malamet Exemplar, Lightning Greaves, Lord Xander the Collector, Lu Xun Scholar General, Mana Drain, Mana Vault, Mind Stone, Mirrormade, Monument to Endurance, Myriad Landscape, Mystical Tutor, Nature’s Lore, Nature’s Rhythm, Negate, Nekusar the Mindrazer, Niv-Mizzet Parun, Parapet Watchers, Path to Exile, Peat Bog, Phyrexian Arena, Propaganda, Psychic Paper, Putrefy, Queen Marchesa, Questing Beast, Rakdos Charm, Rampant Growth, Rat Colony, Reanimate, Rhox Faithmender, Rhystic Study, Rhythm of the Wild, Ruinous Ultimatum, Sakura-Tribe Elder, Satoshi Aetherflux Genius, Satyr Wayfinder, Smothering Tithe, Snap, Sol Ring, Solemn Simulacrum, Stadium Headliner, Stella Lee Wild Card, Supreme Verdict, Swan Song, Swiftfoot Boots, Swords to Plowshares, Talisman of Creativity, Talisman of Dominance, Talisman of Hierarchy, Talisman of Indulgence, Talisman of Progress, Tatyova Benthic Druid, Temur Ascendancy, Terminate, Teval the Balanced Scale, The Earth Crystal, The Fire Crystal, The Wind Crystal, Thriving Isle, Toxic Deluge, Transmogrant Altar, Tura Kennerüd Skyknight, Untethered Express, Urtet Remnant of Memnarch, Vampiric Tutor, Vandalblast, Vault of the Archangel, Vibrant Cityscape, Vivi Ornitier, Voice of Victory, Void Rend, Windborn Muse, Y’shtola Night’s Blessed, Zinnia Valley’s Voice, Zur the Enchanter, Zurgo Stormrender

Note: “already encoded” now means the parser produces output for these cards with zero or minimal SPEC_GAP markers. The parser is the source of truth for encoded output — individual hand-encoding files from prior sessions are superseded.