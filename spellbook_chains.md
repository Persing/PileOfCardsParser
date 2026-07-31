# Are Spellbook descriptions parseable into chains?

**103,536 of 103,536 variants carry a description** (0 without).
**602,434 total steps.**

## Headline

- Steps matching a known structural shape: **84.25%**
- Chains where *every* step matched: **46.52%** (48,160 chains)
- Chains ending in an explicit `Repeat.`: **92.48%** (95,745) -- self-declared cycles

If the first two numbers are high, the description corpus is a usable
ground-truth chain dataset and the `needs` gap does not matter. If the
residue is large, read the unmatched openers below before trusting it.

## Step kinds

| kind | n | % |
|---|---|---|
| COST_ACTIVATE | 145,375 | 24.1 |
| REPEAT | 104,610 | 17.4 |
| RESOLVE | 96,417 | 16.0 |
| OTHER | 94,874 | 15.7 |
| TRIGGER_WHEN | 86,710 | 14.4 |
| COST_CAST | 46,407 | 7.7 |
| PRIORITY | 12,514 | 2.1 |
| IF | 4,595 | 0.8 |
| DECLARE | 3,984 | 0.7 |
| COST_PLAY | 3,549 | 0.6 |
| CHOOSE | 1,073 | 0.2 |
| TAP | 744 | 0.1 |
| PAY | 567 | 0.1 |
| SACRIFICE | 456 | 0.1 |
| IN_RESPONSE | 357 | 0.1 |
| WITH | 77 | 0.0 |
| LET | 47 | 0.0 |
| RETURN | 44 | 0.0 |
| BEFORE | 24 | 0.0 |
| TARGET | 10 | 0.0 |

## Events named in steps

This is the controlled vocabulary the corpus actually uses -- the closed
`event` enum should be derived from this, not invented.

| event | n steps |
|---|---|
| SACRIFICE | 76,997 |
| TAP | 67,454 |
| CAST | 58,349 |
| MANA_ADDED | 54,857 |
| ZONE_FROM_GRAVEYARD | 53,761 |
| TOKEN_CREATED | 53,241 |
| ETB | 37,190 |
| DIES | 35,570 |
| UNTAP | 32,079 |
| COUNTER_ADDED | 26,328 |
| RETURN_TO_HAND | 19,494 |
| EXILE | 18,111 |
| LIFE_GAINED | 15,150 |
| DRAW | 10,337 |
| LIFE_LOST | 6,541 |
| DISCARD | 5,479 |
| DAMAGE | 5,022 |
| MILL | 3,967 |
| COMBAT_DAMAGE | 3,922 |
| LTB | 3,870 |
| ZONE_TO_GRAVEYARD | 2,895 |
| ATTACKS | 2,664 |
| SEARCH_LIBRARY | 982 |
| COUNTERED | 4 |

## Do cost-side steps produce events?

The Shadowborn Apostle question: a cost (`Sacrifice six creatures...`) is a
producer, not just a price. If SACRIFICE/DIES/TAP rank high here, cost
clauses must emit produced events or these edges are invisible.

| event emitted from a cost step | n |
|---|---|
| SACRIFICE | 63,242 |
| TAP | 60,619 |
| CAST | 49,638 |
| MANA_ADDED | 43,145 |
| UNTAP | 13,178 |
| ZONE_FROM_GRAVEYARD | 13,137 |
| TOKEN_CREATED | 11,632 |
| COUNTER_ADDED | 5,973 |
| EXILE | 5,465 |
| RETURN_TO_HAND | 4,736 |
| DRAW | 4,010 |
| DISCARD | 3,575 |
| LIFE_GAINED | 1,182 |
| ETB | 1,097 |
| MILL | 927 |
| ATTACKS | 534 |
| SEARCH_LIBRARY | 334 |
| DAMAGE | 324 |
| ZONE_TO_GRAVEYARD | 272 |
| LIFE_LOST | 218 |

## Label/prose consistency

For variants labeled `Infinite <E>`, does the prose actually mention event E?
Low percentages mean the label is an *inference* over the loop rather than a
restatement of a step -- which tells us how much work cycle-detection has to do.

| event | labeled | prose mentions it | % |
|---|---|---|---|
| ETB | 73,647 | 23,014 | 31.2 |
| LTB | 62,434 | 1,999 | 3.2 |
| DIES | 49,978 | 29,459 | 58.9 |
| SACRIFICE | 47,718 | 46,482 | 97.4 |
| MANA_ADDED | 44,841 | 29,554 | 65.9 |
| TOKEN_CREATED | 34,714 | 27,255 | 78.5 |
| DRAW | 21,795 | 15,174 | 69.6 |
| LIFE_GAINED | 20,229 | 17,256 | 85.3 |
| COUNTER_ADDED | 18,358 | 11,985 | 65.3 |
| DAMAGE | 11,424 | 3,618 | 31.7 |
| UNTAP | 10,190 | 10,111 | 99.2 |
| MILL | 7,757 | 4,173 | 53.8 |

## Step-count distribution

| steps | chains |
|---|---|
| 1 | 167 |
| 2 | 885 |
| 3 | 10,216 |
| 4 | 20,398 |
| 5 | 22,894 |
| 6 | 16,474 |
| 7 | 13,395 |
| 8 | 8,385 |
| 9 | 4,676 |
| 10 | 2,439 |
| 11 | 1,153 |
| 12 | 811 |
| 13 | 682 |
| 14 | 485 |
| 15 | 54 |
| 16 | 109 |
| 17 | 54 |
| 18 | 21 |
| 19 | 33 |
| 20 | 28 |
| 21 | 20 |
| 22 | 40 |
| 23 | 19 |
| 24 | 1 |
| 25 | 17 |
| 26 | 1 |
| 27 | 33 |
| 30 | 46 |

## First-step kind

| kind | n |
|---|---|
| COST_ACTIVATE | 61,112 |
| COST_CAST | 23,752 |
| OTHER | 11,420 |
| DECLARE | 3,193 |
| COST_PLAY | 2,546 |
| IF | 497 |
| TAP | 377 |
| TRIGGER_WHEN | 242 |
| PAY | 202 |
| SACRIFICE | 172 |
| WITH | 20 |
| BEFORE | 2 |
| TARGET | 1 |

## Unmatched step openers (the residue)

- `at the beginning` (4,498)
- `deal combat damage` (3,595)
- `move to your` (2,727)
- `gain life.` (1,911)
- `animation module triggers,` (1,892)
- `displacer kitten triggers,` (1,632)
- `once you have` (1,533)
- `breath of fury` (1,374)
- `magda triggers, as` (1,056)
- `sefris' second ability` (901)
- `scurry oak triggers,` (704)
- `herd baloth triggers,` (665)
- `abdel adrian leaves` (656)
- `the locust god` (632)
- `teshar triggers, returning` (607)
- `basking broodscale triggers,` (517)
- `draw a card.` (486)
- `defiler of faith` (475)
- `during an opponent's` (474)
- `the creature with` (471)
- `archangel of thune` (458)
- `abdel adrian and` (456)
- `put any nontoken` (435)
- `the destined white` (430)
- `storm-kiln artist triggers,` (386)
- `at the end` (381)
- `mirror room triggers` (373)
- `leyline of abundance` (371)
- `appa's second ability` (363)
- `heliod triggers, putting` (353)
- `put a +1/+1` (353)
- `the opponent loses` (351)
- `monk gyatso triggers,` (348)
- `malcolm triggers, creating` (344)
- `cauldron familiar and` (342)
- `animate spawning pit` (332)
- `each opponent loses` (324)
- `glen elendra pranksters` (316)
- `spider-man triggers, putting` (315)
- `cleric class triggers,` (313)

## `Infinite <noun>` vocabulary

| n | noun |
|---|---|
| 73,543 | etb |
| 62,383 | ltb |
| 49,927 | death triggers |
| 47,710 | sacrifice triggers |
| 26,819 | storm count |
| 14,879 | colored mana |
| 12,753 | creature tokens |
| 11,646 | +1/+1 counters on a creature |
| 11,261 | lifegain triggers |
| 10,718 | draw triggers |
| 9,592 | landfall triggers |
| 9,483 | colorless mana |
| 8,900 | lifegain |
| 8,692 | card draw |
| 8,126 | damage |
| 7,858 | magecraft triggers |
| 5,754 | mana creatures you control can produce |
| 5,352 | turns |
| 5,081 | tapped creature tokens |
| 4,981 | self-mill |
| 4,770 | untap of creatures you control |
| 4,360 | treasure tokens |
| 4,314 | lifeloss |
| 4,123 | self-discard triggers |
| 3,876 | combat phases |
| 3,773 | creature tokens with haste |
| 3,715 | +1/+1 counters on creatures you control |
| 3,384 | scry 1 |
| 3,015 | red mana |
| 2,794 | mana lands you control can produce |
| 2,725 | mill |
| 2,545 | green mana |
| 2,510 | combat damage |
| 2,108 | blinking |
| 1,792 | untap of lands you control |
| 1,646 | surveil |
| 1,608 | blood tokens |
| 1,324 | looting |
| 1,094 | black mana |
| 1,083 | rummaging |
