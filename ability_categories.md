# MTG Oracle Text Ability Categories
 
## A Corpus of Rules-Defined Characteristics for CDL Classification
 
Source: MTG Comprehensive Rules (effective April 17, 2026), rules 113, 602–606, 614–615, 701–702.
This document is the authoritative basis for the CDL parser’s ability classifier.
 
-----
 
## 1. The Rules Hierarchy
 
The CR defines ability types at rule 113.3. The full taxonomy (in classification priority order):
 
```
oracle text line
│
├── KEYWORD ABILITY         rule 702 — named ability with defined rules expansion
├── SPELL ABILITY           rule 113.3a — instant/sorcery resolution instructions
├── ACTIVATED ABILITY       rule 113.3b — [Cost]: [Effect]
│   ├── MANA ABILITY        rule 605.1a — activated, no target, could add mana, not loyalty
│   └── LOYALTY ABILITY     rule 606 — planeswalker +N/0/−N cost
├── TRIGGERED ABILITY       rule 113.3c — When/Whenever/At [condition], [effect]
│   └── MANA ABILITY        rule 605.1b — triggered from mana ability, no target, adds mana
└── STATIC ABILITY          rule 113.3d — written as a statement; continuously true
    ├── CONTINUOUS EFFECT   rule 611 — grants, restricts, modifies while source is in play
    └── REPLACEMENT EFFECT  rule 614 — watches for event, replaces with different event
```
 
**Critical rule (113.2c):** Each paragraph break in a card’s text marks a separate ability, except
keyword abilities which may be strung together on a single line (rule 702).
 
-----
 
## 2. KEYWORD ABILITY  (rule 702)
 
### Rules Definition
 
A keyword ability is a shorthand word or phrase that represents a longer rules text expansion.
Rule 702 lists all official keyword abilities. Each has a defined expansion.
 
### Identifying Characteristics
 
- **The keyword word/phrase stands alone or with a parameter** — it IS the entire ability text
  for that segment (after stripping reminder text in parentheses)
- Reminder text follows in parentheses: `Flying (This creature can't be blocked...)`
- May be comma-separated on one line: `Flying, vigilance, haste`
- Parameterized forms take a cost or number: `Ward {2}`, `Equip {1}`, `Crew 3`, `Toxic 2`
- Block-form keywords expand into an ability block: `@EQUIP`, `@LANDFALL`, `@CYCLING`
### Positive Signals
 
- Line consists ONLY of keyword word(s) + optional parameter + optional reminder text
- Keywords from the official CR 702 list (see Appendix A below)
- After stripping reminder text `(...)`, nothing substantive remains
### Negative Signals (NOT a keyword ability)
 
- Line contains narrative effect text beyond reminder text
- Line is a triggered ability named with a keyword prefix:
  `Landfall — Whenever a land enters...` → this IS a triggered ability, not a keyword
  `Eminence — Whenever...` → triggered ability with named category
- Line is an aura target declaration:
  `Enchant creature` → this IS a keyword (Enchant, rule 702.5)
  `Enchant artifact you control` → still a keyword (Enchant with restriction)
### Ambiguous Cases
 
- `Affinity for artifacts` — keyword (702.7), even though it reads like a static effect
- `Bestow {3}{U}{U}` — keyword (702.103), followed by reminder text
- `Disguise {cost}` — keyword (702.145), even when cost has rider text
- `Equip {cost}. This ability costs {N} less...` — keyword PLUS a static modifier on the
  same line; split into KEYWORD + STATIC
### CDL Mapping
 
Single-line comma-separated keywords → multiple `@KEYWORD` macros at card level
Parameterized → `@KEYWORD("{cost}")` or `@KEYWORD(N)`
 
-----
 
## 3. SPELL ABILITY  (rule 113.3a)
 
### Rules Definition
 
> “Spell abilities are abilities that are followed as instructions while an instant or sorcery
> spell is resolving. Any text on an instant or sorcery spell is a spell ability unless it’s an
> activated ability, a triggered ability, or a static ability that fits the criteria described
> in rule 113.6.”
 
Rule 113.6: Static abilities of instants/sorceries that function before the spell resolves
(e.g., “This spell can’t be countered”, alternative costs, additional costs) are NOT spell
abilities — they function from other zones or modify casting.
 
### Identifying Characteristics
 
- **Card type is Instant or Sorcery** — this is the primary signal
- Effect text describes what happens when the spell resolves
- Text is NOT: activated ability (has `:`), triggered (`When/Whenever/At`), or
  a casting modifier (`This spell can't be countered`, `As an additional cost`, alt costs)
### Positive Signals
 
- Card is Instant or Sorcery
- Line describes a game action (draw, destroy, exile, counter, deal damage, search, etc.)
- May include conditional clauses: `If you control a commander, you may cast this spell...`
- May include modal `Choose one —` / `• option` structure
### Negative Signals
 
- `This spell can't be countered.` → STATIC (functions on stack, rule 113.6)
- `As an additional cost to cast this spell...` → ADDL_COST (header-level)
- `You may [pay X] rather than pay this spell's mana cost.` → ALT_COST (header-level)
- `This spell costs {1} less to cast for each...` → COST_REDUCTION (header-level)
- `Flashback {2}{R}` → KEYWORD (even on a spell card)
- `Overload {4}{R}` → KEYWORD
### Sub-categories for CDL purposes
 
- **SPELL_EFFECT** — the main resolution effect
- **CHOICE_OPTION** (bullet `•`) — one branch of a modal choice
- **CANT_BE_COUNTERED** — `This spell can't be countered` (maps to STATIC on the card)
- **ADDL_COST** — `As an additional cost...` (maps to ADDL_COST field)
- **ALT_COST** — `You may pay X rather than pay this spell's mana cost` (maps to ALT_COST)
- **COST_REDUCTION** — `This spell costs {N} less for each...` (maps to COST_REDUCTION)
### CDL Mapping
 
```
SPELL {
  EFFECT: [
    <effect lines>
  ]
}
```
 
-----
 
## 4. ACTIVATED ABILITY  (rule 113.3b / rule 602)
 
### Rules Definition
 
> “Activated abilities have a cost and an effect. They are written as ‘[Cost]: [Effect.]
> [Activation instructions (if any).]’ A player may activate such an ability whenever they
> have priority.”
 
Rule 602.1: To activate an ability, a player announces it and pays its cost.
 
### Identifying Characteristics
 
- **Contains a colon (`:`)** separating cost from effect — this is the canonical signal
- Cost appears BEFORE the colon; effect appears AFTER
- Cost may be: mana `{X}`, tap `{T}`, untap `{Q}`, sacrifice, discard, pay life, remove counter,
  tap creatures, or any combination with commas
- May include activation instructions AFTER the effect:
  `Activate only as a sorcery.` / `Activate only during your turn.` / `Activate only once each turn.`
### Positive Signals
 
- Line contains `:` with a recognizable cost before it
- Cost tokens: `{T}`, `{Q}`, mana symbols, `Sacrifice [something]`, `Discard [something]`,
  `Pay [N] life`, `Remove [counter]`, `Tap [N] [creatures]`
- Named ability prefixes followed by cost: `Channel — {1}{G}, Discard this card:`
  `Commander ninjutsu {U}{B} (...)` → activated ability (keyword that IS an activated ability)
### Negative Signals
 
- Colon in reminder text `(...)` — doesn’t count
- `Enchant creature:` — this is NOT an activated ability; `Enchant` is a keyword
- `Landfall —` — triggered ability category label, not cost
### Distinguishing MANA vs. NON-MANA ACTIVATED
 
Per rule 605.1a, an activated ability IS a mana ability if ALL of:
 
1. It doesn’t require a target
1. It could add mana to a player’s mana pool when it resolves
1. It is not a loyalty ability
**Key edge cases:**
 
- `{T}: Add one mana of any color. Spend this mana only to cast a creature spell.` →
  MANA ABILITY (restriction on spending doesn’t disqualify it; it still adds mana, no target)
- `{T}: Add {U} or {R}. This artifact deals 1 damage to you.` →
  MANA ABILITY (the damage is a side effect; the ability still meets all three criteria)
- `{T}: Add one mana of any color in your commander's color identity.` →
  MANA ABILITY (condition on which colors, but still adds mana, no target)
- `{T}: Add {G} for each creature you control.` →
  MANA ABILITY (amount varies, but meets all criteria)
- `{T}: Add one mana of any color. Spend this mana only to cast a legendary spell, and that spell can't be countered.` → MANA ABILITY (restriction + rider, still a mana ability)
- `{T}: Exile target land card from a graveyard. Add one mana of any color.` →
  ACTIVATED ABILITY (requires a target — disqualifies mana ability status per 605.1a.i)
- `{B}, {T}: Exile target instant or sorcery card from a graveyard. Each opponent loses 2 life.` →
  ACTIVATED ABILITY (has a target)
### Activation Instructions (DURING/LIMIT fields in CDL)
 
After the effect, these phrases modify when/how the ability can be used:
 
- `Activate only as a sorcery.` → `DURING: SORCERY_SPEED`
- `Activate only during your turn.` → `DURING: YOUR_TURN`
- `Activate only if you control two or more black permanents.` → `CONDITION:`
- `Activate only once each turn.` → `LIMIT: 1 per turn`
### CDL Mapping
 
```
ACTIVATED {
  COST: ...
  DURING?: ...
  EFFECT: [ ... ]
}
```
 
or for mana abilities:
 
```
MANA_ABILITY {
  COST: ...
  ADD_MANA: { ... }
}
```
 
-----
 
## 5. LOYALTY ABILITY  (rule 606)
 
### Rules Definition
 
Rule 606.1: Loyalty abilities have loyalty costs (a loyalty symbol in the activation cost).
Rule 606.3: A player may activate a loyalty ability any time they have priority, the stack is
empty, it’s a main phase of their turn, and no other loyalty ability of that permanent has been
activated this turn.
 
### Identifying Characteristics
 
- **Cost is a loyalty symbol**: `+N:`, `0:`, `−N:` (or `[+N]`, `[0]`, `[-N]`)
- Always on a Planeswalker card
- Unicode minus `−` (U+2212) or ASCII `-` may both appear
### Positive Signals
 
- Line begins with `+N:`, `0:`, `−N:` where N is a number
- Card type is Planeswalker
### CDL Mapping
 
```
LOYALTY_ABILITY {
  COST: +N | 0 | -N
  EFFECT: [ ... ]
}
```
 
-----
 
## 6. TRIGGERED ABILITY  (rule 113.3c / rule 603)
 
### Rules Definition
 
> “Triggered abilities have a trigger condition and an effect. They are written as ‘[Trigger
> condition], [effect],’ and include (and usually begin with) the word ‘when,’ ‘whenever,’ or
> ‘at.’ Whenever the trigger event occurs, the ability is put on the stack the next time a
> player would receive priority.”
 
### Identifying Characteristics
 
- **Begins with `When`, `Whenever`, or `At`** — the canonical three trigger words
- Trigger condition is a game event or state
- Comma separates condition from effect
- May have a trigger-checking condition after the comma: `if you control a commander,`
### Trigger Word Forms
 
```
When [event] [,] [effect]       — fires once when the specific event occurs
Whenever [event] [,] [effect]   — fires each time the event occurs
At [phase/step] [,] [effect]    — fires at a specific point in the turn structure
```
 
### Named/Category Triggers (important for classification)
 
Many triggers are preceded by a named category label followed by em dash `—`:
 
```
Landfall — Whenever a land you control enters, [effect]
Eminence — Whenever you cast another [type] spell, if [source] is in command zone..., [effect]
Alliance — Whenever another creature you control enters, [effect]
Station — Whenever [vehicle] attacks, [effect]
```
 
These are still TRIGGERED ABILITIES. The prefix before `—` is a flavor/category label, NOT
a separate ability. The trigger word (`When/Whenever/At`) appears after `—`.
 
**Classification rule:** If the text after the `—` begins with `When/Whenever/At`, it is a
triggered ability regardless of any prefix.
 
### Conditional Effects
 
Triggers may include `if` conditions that gate the effect:
 
- `At the beginning of your upkeep, if Oloro is in the command zone, you gain 2 life.`
  → Trigger: `WHEN_UPKEEP_BEGIN`, Condition: `SELF IN COMMAND_ZONE`
- `At the beginning of each end step, if a player lost 4 or more life this turn, draw a card.`
  → Trigger: `WHEN_END_STEP_BEGIN`, Condition: on effect
### Delayed Triggered Abilities (rule 603.7)
 
Created by resolving spells/abilities. `At the beginning of the next turn's upkeep, [effect]`
CDL handles these as TRIGGERED with a ONCE: TRUE flag.
 
### Mana Triggered Abilities (rule 605.1b)
 
A triggered ability IS a mana ability if ALL of:
 
1. It doesn’t require a target
1. It triggers from the activation or resolution of an activated mana ability OR from mana
   being added to a player’s mana pool
1. It could add mana to a player’s mana pool when it resolves
Practically rare in oracle text; typically these appear as `Whenever you tap a land for mana, add one mana of any color.` CDL: still emit as MANA_ABILITY with event.
 
### CDL Mapping
 
```
TRIGGERED {
  WHEN_[EVENT] { ... }
  CONDITION?: ...
  EFFECT: [ ... ]
}
```
 
-----
 
## 7. STATIC ABILITY  (rule 113.3d / rule 604)
 
### Rules Definition
 
> “Static abilities do something all the time rather than being activated or triggered. They
> are written as statements, and they’re simply true. Static abilities create continuous effects
> which are active while the permanent with the ability is on the battlefield and has the
> ability, or while the object with the ability is in the appropriate zone.”
 
### Identifying Characteristics
 
- Written as a **declarative statement** — it is simply true
- No colon, no trigger word
- Creates a continuous effect that applies at all times (not once, not conditionally triggered)
- May use `As long as...` to scope the condition under which it applies
### Sub-categories
 
#### 7a. CONTINUOUS EFFECT (rule 611)
 
Modifies characteristics of objects or players as long as the source is in play.
 
```
Creatures you control have haste.
Other creatures you control with flying get +1/+0.
Creature spells you cast cost {1} less to cast.
Each creature you control assigns combat damage equal to its toughness rather than its power.
```
 
Signals: present-tense declarative, affects a class of objects/players continuously
 
#### 7b. GRANT — Equipped/Enchanted creature
 
Static abilities of Equipment/Auras that grant properties to the attached permanent:
 
```
Equipped creature gets +2/+2.
Equipped creature has hexproof and haste.
Enchanted creature gets +4/+4 and has [ability].
```
 
Signal: begins with `Equipped creature` or `Enchanted creature`
CDL: mapped via `$equipped` or `$enchanted` variable binding
 
#### 7c. CHARACTERISTIC-DEFINING ABILITY (CDA, rule 604.3)
 
Defines a characteristic of the object itself (color, type, power/toughness):
 
```
Changeling (This card is every creature type.)
This card is every basic land type.
X is the number of +1/+1 counters on this creature. (in P/T context)
```
 
#### 7d. RESTRICTION / PERMISSION
 
```
[Cardname] can't be blocked by creatures with power 2 or less.
Combat damage that would be dealt by creatures you control can't be prevented.
Creatures can't attack you unless their controller pays {2}.
Your opponents can't cast spells during your turn.
You may play lands from your graveyard.
You may play an additional land on each of your turns.
```
 
Signals: `can't`, `may`, present-tense permission/restriction
 
#### 7e. CONDITIONAL STATIC (“As long as…”)
 
```
As long as there are seven or more cards in your graveyard, this creature gets +1/+1 and is [color].
As long as there are four or more lore counters among Sagas you control, [cardname] has hexproof.
```
 
Signal: `As long as [condition], [effect]`
 
#### 7f. EMINENCE / ZONE-INDEPENDENT STATIC
 
Some static abilities function from the command zone (Eminence):
 
```
Eminence — As long as [cardname] is in the command zone or on the battlefield, [effect].
```
 
CDL: `ZONE: [BATTLEFIELD, COMMAND_ZONE]` on the STATIC block
 
### CDL Mapping
 
```
STATIC {
  ZONE?: ...
  CONDITION?: ...
  EFFECT: [ ... ]
}
```
 
-----
 
## 8. REPLACEMENT EFFECT  (rule 614)
 
### Rules Definition
 
> “Some continuous effects are replacement effects. Like prevention effects, replacement effects
> apply continuously as events happen—they aren’t locked in ahead of time. Such effects watch for
> a particular event that would happen and completely or partially replace that event with a
> different event.”
 
### Identifying Characteristics — FIVE linguistic patterns (rule 614.1a–e):
 
#### 8a. “Instead” (614.1a)
 
The word `instead` is the canonical marker:
 
```
If you would gain life, you gain twice that much life instead.
If one or more +1/+1 counters would be put on a creature you control, twice that many +1/+1
counters are put on that creature instead.
If one or more tokens would be created under your control, twice that many of those tokens
are created instead.
```
 
Pattern: `If [subject] would [event], [modified event] instead.`
 
#### 8b. “Skip” (614.1b)
 
```
Skip your draw step.
Skip your upkeep.
```
 
Pattern: `Skip [step/phase/action].`
 
#### 8c. ETB “enters with” / “As [permanent] enters” (614.1c)
 
```
[This permanent] enters with [counters/state].
As [this permanent] enters, choose [option].
As [this permanent] enters, you may [pay cost]. If you don't, [this permanent] enters tapped.
```
 
Pattern: `As [this/it] enters[, ...]` or `[This permanent] enters [state].`
CDL: maps to `REPLACE { EVENT: AS_ETB ... }`
 
#### 8d. General “enters the battlefield…” continuous effects (614.1d)
 
```
[Objects] enter the battlefield tapped.
Creatures you control enter with an additional +1/+1 counter.
```
 
Pattern: `[Object(s)] enter[s] [condition]` as a continuous static
 
#### 8e. “As [permanent] is turned face up” (614.1e)
 
```
As [this permanent] is turned face up, [effect].
```
 
### Key Distinction: Static vs. Replacement
 
- A static ability creates a **continuous effect** that is always true while the source is in play
- A replacement effect is a **subset of static ability** — it creates a continuous effect that
  specifically watches for an event and intercepts it
- ALL replacement effects are technically static abilities at the rules level, but they are
  structurally distinct in CDL because they map to `REPLACE { }` blocks, not `STATIC { }` blocks
### Prevention Effects (rule 615)
 
A special sub-type of replacement effect that replaces damage:
 
```
Prevent all combat damage that would be dealt to and dealt by [permanent].
Prevent the next N damage that would be dealt to [target].
```
 
Signal: `Prevent [damage clause]`
CDL: `PREVENT { ... }`
 
-----
 
## 9. CASTING MODIFIERS (rule 601, 113.6)
 
These appear on the card but are NOT abilities that use the stack — they modify how the spell
is cast. They map to CDL header-level fields, not ability blocks.
 
### 9a. ADDITIONAL COST (rule 601.2b)
 
```
As an additional cost to cast this spell, [cost].
As an additional cost to cast this spell, sacrifice a creature.
As an additional cost to cast this spell, pay X life.
```
 
Signal: `As an additional cost to cast this spell,`
CDL: `ADDL_COST:` field
 
### 9b. ALTERNATIVE COST (rule 601.2b)
 
```
You may [pay X] rather than pay this spell's mana cost.
You may cast this card without paying its mana cost.
If you control a commander, you may cast this spell without paying its mana cost.
```
 
Signal: `rather than pay this spell's mana cost` / `without paying its mana cost`
CDL: `ALT_COST { }` block
 
### 9c. COST REDUCTION (rule 601.2e)
 
```
This spell costs {1} less to cast for each creature on the battlefield.
This spell costs {2} less to cast if [condition].
```
 
Signal: `This spell costs [X] less to cast`
CDL: `COST_REDUCTION:` field
 
### 9d. CANT BE COUNTERED (rule 113.6)
 
```
This spell can't be countered.
```
 
Functions on the stack but maps to a STATIC { EFFECT: [ CANT { SELF EFFECTS: [COUNTER] } ] }
CDL: static ability block
 
-----
 
## 10. CARD-LEVEL STRUCTURAL FEATURES
 
These are not “abilities” in the rules sense but appear in oracle text and must be handled:
 
### 10a. ENTERS TAPPED
 
```
This land enters tapped.
This permanent enters tapped.
```
 
CDL: `ENTERS: TAPPED` header field
 
### 10b. DECK CONSTRUCTION RULE
 
```
A deck can have any number of cards named [cardname].
```
 
CDL: `CONSTRUCTED_OVERRIDE { COPIES: UNLIMITED }` header field
 
### 10c. COMPANION condition (rule 702.139)
 
```
Companion — Your starting deck contains only cards with [condition].
```
 
CDL: `@COMPANION { CONDITION: ... }` keyword macro
 
### 10d. SAGA CHAPTER (rule 714, 107.15)
 
Chapter symbols like `I`, `II`, `III` represent triggered abilities:
 
```
I, II — [effect]
III — [effect]
```
 
Encoded in our card data as `N+ | [text]` lines (loyalty threshold variant).
CDL: `TRIGGERED { WHEN_LORE_COUNTER_ADDED { COUNT: GTE N } EFFECT: [...] }`
 
-----
 
## 11. CLASSIFICATION DECISION TREE
 
The rules define a strict priority order for identification. Apply these tests in order:
 
```
1. Does the line begin with a loyalty cost (+N:, 0:, −N:)?
   YES → LOYALTY_ABILITY
   
2. Does the line begin with When, Whenever, or At (ignoring named prefix before —)?
   YES → TRIGGERED_ABILITY
   
3. Does the line contain a : with a recognizable cost before it?
   YES → check effect:
     effect adds mana AND no target in cost → MANA_ABILITY
     otherwise → ACTIVATED_ABILITY
   
4. Is the line "This spell can't be countered"?
   YES → CANT_BE_COUNTERED (static)
   
5. Does the line begin with "As an additional cost to cast"?
   YES → ADDL_COST
   
6. Does the line contain "rather than pay this spell's mana cost" / 
   "without paying its mana cost"?
   YES → ALT_COST
   
7. Does the line begin with "This spell costs"?
   YES → COST_REDUCTION
   
8. Is the card type Instant or Sorcery?
   YES → is the line a keyword (702 list)?
     YES → KEYWORD
     NO → SPELL_EFFECT
   
9. Does the line consist only of keyword word(s) + optional parameter + optional reminder text?
   YES → KEYWORD_ABILITY
   
10. Does the line begin with "Equipped creature" or "Enchanted creature"?
    YES → EQUIPPED_GRANT (sub-type of STATIC)
    
11. Does the line contain "instead" / "skip" / "As this [permanent] enters" / 
    "enters with" / "If [subject] would"?
    YES → REPLACEMENT_EFFECT
    
12. Is the line a declarative statement (no trigger word, no colon)?
    YES → STATIC_ABILITY
    
13. → UNKNOWN (emit SPEC_GAP)
```
 
-----
 
## Appendix A: Official CR 702 Keyword Ability List (partial, most relevant)
 
Simple keywords (no parameter):
`Flying, First Strike, Double Strike, Trample, Vigilance, Haste, Lifelink, Deathtouch, Reach, Hexproof, Shroud, Indestructible, Menace, Flash, Defender, Prowess, Horsemanship, Cascade, Exert, Exalted, Convoke, Delve, Emerge, Escape, Riot, Adapt, Changeling, Devoid, Flanking, Banding, Islandwalk, Swampwalk, Forestwalk, Mountainwalk, Plainswalk`
 
Parameterized keywords (take a cost or number):
`Ward {cost}, Equip {cost}, Enchant [type], Crew N, Cycling {cost}, Flashback {cost}, Overload {cost}, Kicker {cost}, Buyback {cost}, Madness {cost}, Morph {cost}, Disguise {cost}, Bestow {cost}, Emerge {cost}, Escape {cost}, Affinity for [type], Protection from [quality], Bushido N, Toxic N, Surveil N, Annihilator N, Echo {cost}, Outlast {cost}, Dash {cost}, Blitz {cost}, Offspring {cost}, Harmonize {cost}, Suspend N—{cost}, Evoke {cost}, Ninjutsu {cost}, Commander ninjutsu {cost}, Freerunning {cost}, Channel {cost}, Landfall (named trigger prefix), Cascade, Rampage N, Flanking, Phasing, Shadow, Fear, Intimidate, Infect, Wither, Persist, Undying, Miracle {cost}, Cipher, Dredge N, Retrace, Replicate {cost}, Transmute {cost}, Bloodthirst N, Graft N, Modular N, Sunburst, Amplify N, Provoke, Threshold (named prefix), Morbid (named prefix), Battalion (named prefix), Metalcraft (named prefix), Heroic (named prefix), Ferocious (named prefix), Formidable (named prefix), Delirium (named prefix), Raid (named prefix), Revolt (named prefix)`
 
Named-prefix triggers (category labels — these ARE triggered abilities):
`Landfall —, Eminence —, Alliance —, Metalcraft —, Threshold —, Morbid —, Heroic —, Raid —, Revolt —, Ferocious —, Formidable —, Delirium —, Battalion —, Tempting offer —, Station —, Cheer —`
 
-----
 
## Appendix B: Key Ambiguities and Edge Cases
 
### B1. Mana ability with side effects
 
`{T}: Add {U} or {B}. This artifact deals 1 damage to you.`
→ MANA ABILITY. Per CR 605.1a, side effects don’t disqualify. The ability COULD add mana,
has no target, is not a loyalty ability. The damage is part of the mana ability resolution.
 
`{T}, Remove a depletion counter: Add {B}{B}. If there are no depletion counters, sacrifice.`
→ MANA ABILITY (the remove-counter cost doesn’t add a target). The conditional sacrifice is
a side effect of the mana ability, not a disqualifier.
 
### B2. Restricted mana that looks like an activated ability
 
`{T}: Add one mana of any color. Spend this mana only to cast a creature spell.`
→ MANA ABILITY. The spending restriction doesn’t affect classification.
 
`{T}: Add {G} for each creature you control.`
→ MANA ABILITY. Variable amount, no target.
 
### B3. Named prefix triggers vs. keywords
 
`Landfall — Whenever a land you control enters, [effect]`
→ TRIGGERED ABILITY. “Landfall” is the category name; the trigger word is “Whenever”.
 
`Threshold — As long as there are seven or more cards in your graveyard, [effect]`
→ STATIC ABILITY (conditional continuous effect). “Threshold” is the category name.
Note: Threshold abilities are always static “as long as” conditions, not triggers.
 
### B4. “As this enters” — replacement vs. ETB trigger
 
`As this enchantment enters, choose Sultai or Abzan.` → REPLACEMENT (614.1c)
`When this creature enters, draw a card.` → TRIGGERED (ETB trigger)
Distinction: `As` vs `When/Whenever` is definitive.
 
### B5. Equip with modifier
 
`Equip {4}. This ability costs {3} less to activate if you're the monarch.`
→ First clause: KEYWORD (Equip)
→ Second clause: STATIC (modifies the activation cost of the Equip ability)
These are two separate ability statements on the same line; CDL splits them.
 
### B6. Eminence
 
`Eminence — Whenever you cast another Vampire spell, if Edgar is in the command zone or on the battlefield, create a 1/1 black Vampire token.`
→ TRIGGERED ABILITY with ZONE: [BATTLEFIELD, COMMAND_ZONE]
The Eminence prefix signals the ability functions from the command zone.
 
### B7. Saga chapters
 
`I, II — [effect]`
→ TRIGGERED ABILITY (rule 107.15, 714). Chapter symbols represent triggered abilities that
fire when the corresponding lore counter is added.
In our card data encoded as `N+ | [text]`.
 
### B8. Station abilities (rule 721)
 
`Station (Tap another creature you control with station: [effect].)`
→ ACTIVATED ABILITY (the reminder text reveals the cost: tap structure)
The word “Station” is a keyword that expands into an activated ability.
 
-----
 
## Appendix C: What the Rules Say About Paragraph Breaks
 
Rule 113.2c: “An object may have multiple abilities. If the object is represented by a card,
then aside from certain defined abilities that may be strung together on a single line (see
rule 702, ‘Keyword Abilities’), each paragraph break in a card’s text marks a separate ability.”
 
**Implication for the parser:**
 
- Each newline-separated block = one ability (or one sub-part)
- Comma-separated keywords on one line = multiple keyword abilities encoded together
- A bullet `•` introduces a sub-option within a CHOICE structure — it is NOT a separate ability
  at the card level; it belongs to the enclosing modal ability
- The `Choose one —` / `Choose one or more —` line is a single spell/triggered ability that
  contains multiple options
-----
 
*Document compiled for CDL Parser v0.1. Update when MTG introduces new ability types or
the CDL spec adds new primitives that affect classification.*
