# Commander Spellbook probe

Dump `5.7.5` @ `2026-07-31T13:20:32.289508+00:00`  

**103,536 variants**, 1,284 aliases, 7,362 distinct cards, **1,079 distinct features**

Observed variant keys: `bracketTag`, `description`, `easyPrerequisites`, `id`, `identity`, `includes`, `legalities`, `manaNeeded`, `manaValueNeeded`, `notablePrerequisites`, `notes`, `of`, `popularity`, `prices`, `produces`, `requires`, `spoiler`, `status`, `uses`, `variantCount`


## Is the ground truth usable?

- Features that are **aggregate/unbounded** (a graph cannot emit these as single events -- they are conclusions over a loop): **664**
- Features that are **concrete** game effects: **415**
- Concrete features a lexical probe maps onto our existing 11-event consumer vocabulary: **97**

The gap between the last two numbers is the honest size of the event-vocabulary
work. The aggregate count is the share of their labels that a mechanical graph
can only reach by *detecting a cycle*, not by matching a producer to a consumer.


## Size distribution (cards per variant)

| cards | variants | fully inside our corpus |
|---|---|---|
| 1 | 7 | 6 |
| 2 | 4,744 | 4,083 |
| 3 | 47,731 | 40,046 |
| 4 | 42,669 | 36,089 |
| 5 | 8,338 | 6,730 |
| 6 | 30 | 27 |
| 7 | 7 | 6 |
| 8 | 5 | 1 |
| 9 | 4 | 0 |
| 10 | 1 | 1 |

**Total fully addressable: 86,989** against a local corpus of 29,601 cards.


## Eval set

`spellbook_eval_set.json` -- **44,135 variants** of ≤3 cards, every card present locally. This is the back-test target: a graph should recover these, and the false-positive rate on random same-size card tuples is the number that decides viability.


## Top produced features

| n | feature |
|---|---|
| 66,620 | Infinite ETB |
| 56,639 | Infinite LTB |
| 45,049 | Infinite death triggers |
| 43,230 | Infinite sacrifice triggers |
| 22,304 | Infinite storm count |
| 14,014 | Infinite colored mana |
| 11,516 | Infinite creature tokens |
| 10,618 | Infinite +1/+1 counters on a creature |
| 10,289 | Infinite draw triggers |
| 9,457 | Infinite lifegain triggers |
| 8,935 | Infinite colorless mana |
| 8,340 | Infinite landfall triggers |
| 8,107 | Infinite card draw |
| 7,317 | Infinite lifegain |
| 6,923 | Near-infinite ETB |
| 6,864 | Infinite damage |
| 6,828 | Infinite magecraft triggers |
| 6,739 | Lock |
| 5,744 | Near-infinite LTB |
| 5,481 | Infinite mana creatures you control can produce |
| 5,173 | Infinite turns |
| 4,878 | Near-infinite death triggers |
| 4,859 | Infinite self-mill |
| 4,659 | Infinite tapped creature tokens |
| 4,515 | Near-infinite storm count |
| 4,506 | Infinite untap of creatures you control |
| 4,480 | Near-infinite sacrifice triggers |
| 3,885 | Infinite Treasure tokens |
| 3,708 | Infinite +1/+1 counters on creatures you control |
| 3,616 | Infinite combat phases |

## Top needed features

| n | feature |
|---|---|

## Aggregate features (cycle-detection territory)

- Cast all colorless artifacts from your graveyard any number of times
- Cast all instants and sorceries from opponents' graveyards infinite times
- Cast any instant cards from your graveyard, your library, exile, and opponents' graveyards infinite times
- Draw the game
- Each opponent loses the game
- Each opponent loses the game at the beginning of their next upkeep
- Each opponent sacrifices nearly infinite creatures
- Each opponent with 20 or more life loses the game
- Each opponent with an even life total loses the game
- Infinite +1/+1 counters on Clerics you control
- Infinite +1/+1 counters on Dreadmobile
- Infinite +1/+1 counters on Goblins you control
- Infinite +1/+1 counters on Golems you control
- Infinite +1/+1 counters on Merfolk you control
- Infinite +1/+1 counters on Soldiers you control
- Infinite +1/+1 counters on Squirrels you control
- Infinite +1/+1 counters on a creature
- Infinite +1/+1 counters on a creature token
- Infinite +1/+1 counters on a creature token with haste
- Infinite +1/+1 counters on all Vehicles you control
- Infinite +1/+1 counters on an infinite number of creature tokens
- Infinite +1/+1 counters on artifact creatures you cast
- Infinite +1/+1 counters on certain creatures
- Infinite +1/+1 counters on creatures you control
- Infinite +1/+1 counters on legendary creatures you control

## Concrete features with no obvious event mapping

These are the vocabulary-design work. Each needs a ruling: expressible as an
`(event, params)` tuple, or genuinely outside the event model?

- Activated abilities can't be activated
- Activated abilities of permanents your opponents control can't be activated
- An opponent returns all cards from their graveyard to their hand
- Archon creatures with power 3 or greater do not untap
- Arrange your library in any order
- Counter all nonlegendary creature spells
- Counter all spells
- Create a copy of each artifact an opponent controls
- Creatures can't block
- Creatures do not untap
- Creatures opponents control do not untap
- Creatures you control can't be dealt damage
- Deal lethal damage to all creatures opponents control with power 1 or greater
- Destroy all artifacts and enchantments opponents control
- Destroy all artifacts and enchantments that enter the battlefield under an opponent's control
- Destroy all artifacts opponents control
- Destroy all artifacts opponents control during each of your turns
- Destroy all artifacts that enter the battlefield under an opponent's control
- Destroy all creatures during each of your turns
- Destroy all creatures during each turn
- Destroy all creatures except Myojin of Cleansing Fire during each turn
- Destroy all creatures opponents control
- Destroy all creatures opponents control during each turn
- Destroy all creatures opponents control with toughness equal to 1
- Destroy all creatures target opponent controls
- Destroy all creatures that enter the battlefield
- Destroy all creatures that enter the battlefield under an opponent's control with toughness equal to 1
- Destroy all creatures, artifacts, and enchantments on each of your turns
- Destroy all creatures, artifacts, and enchantments on each player's turn
- Destroy all creatures, artifacts, and enchantments opponents control on each of your turns
- Destroy all enchantments during each of your turns
- Destroy all lands
- Destroy all lands opponents control
- Destroy all lands that enter the battlefield
- Destroy all lands that enter the battlefield under an opponent's control
- Destroy all lands, creatures, and artifacts your opponents control
- Destroy all nonartifact lands
- Destroy all nonartifact lands that enter the battlefield
- Destroy all nonbasic lands opponents control
- Destroy all nonblack creatures opponents control

## Most frequent cards missing from our corpus

- Eirdu, Carrier of Dawn // Isilu, Carrier of Twilight (1796 variants)
- Spawning Pit (794 variants)
- Mirror Room // Fractured Realm (531 variants)
- Birgi, God of Storytelling // Harnfel, Horn of Bounty (444 variants)
- Ojer Taq, Deepest Foundation // Temple of Civilization (393 variants)
- Memnite (337 variants)
- Phyrexian Walker (289 variants)
- Shield Sphere (285 variants)
- Time Walk (283 variants)
- The Legend of Kuruk // Avatar Kuruk (272 variants)
- Heliod, the Radiant Dawn // Heliod, the Warped Eclipse (266 variants)
- Palinchron (253 variants)
- Atog (250 variants)
- Lotus Petal (213 variants)
- Saw in Half (210 variants)
- Crimson Kobolds (195 variants)
- Kobolds of Kher Keep (195 variants)
- Crookshank Kobolds (194 variants)
- Stone Calendar (189 variants)
- Candelabra of Tawnos (184 variants)
