"""Does the SELF/OTHER trigger classifier get real cards right?

Same reasoning as `validate_interceptor_scope.py`: a misclassification here
changes the deck-scale adjacency silently while every unit test stays green.
The expectations below are HAND-WRITTEN per clause from the oracle text and
are deliberately not derived from the classifier's own output.

Keyed by (card name, substring of the span) rather than by card, because
several roster cards carry BOTH scopes -- Massacre Wurm's self ETB alongside
its opponent-scoped DIES is exactly the pair that motivated the module, and a
card-level expectation could not express it. That is also handoff section 5
#10 in validator form: asking one question of a whole CARD silently pairs
different abilities.

Run:  python validate_trigger_scope.py [--census]
Exit: 0 clean, 1 findings.
"""
import collections
import sys

import corpus_harness as H
from clause_pipeline import process_card
from trigger_scope import subject_scope, SELF, OTHER

# ── hand-written expectations ────────────────────────────────────────────
# (card, distinguishing substring of the span) -> expected scope.
# Chosen to cover every subject SHAPE the corpus census turned up, both
# directions, and every failure the module's docstring records.
EXPECTED = [
    # ---- SELF: "this <noun>" ----
    ('Massacre Wurm',        'this creature enters',            SELF),
    ('Kitchen Finks',        'this creature enters',            SELF),
    ("Stitcher's Supplier",  'enters or dies',                  SELF),
    ('Animate Dead',         'this Aura enters',                SELF),
    ('Animate Dead',         'this Aura leaves',                SELF),

    # ---- SELF: unmasked short name, 1,237 clauses ----
    ('Greta, Sweettooth Scourge', 'Greta enters',               SELF),
    ('Xira, the Golden Sting',    'Xira attacks',               SELF),
    # first-word fallback on a multi-word short name
    ('Jareth, Leonine Titan',     'Jareth blocks',              SELF),

    # ---- OTHER: an alternative subject beside "this <noun>" ----
    ('Pawn of Ulamog',       'or another nontoken creature',    OTHER),
    ('Blood Artist',         'or another creature dies',        OTHER),
    ('Zulaport Cutthroat',   'or another creature you control', OTHER),
    # the hand-graded catch: "enchanted creature" is an alternative subject
    ('Spiteful Returned',    'or enchanted creature attacks',   OTHER),

    # ---- OTHER: bare indefinite / definite / anaphoric subjects ----
    ('Grave Pact',           'a creature you control dies',     OTHER),
    ('Dictate of Erebos',    'a creature you control dies',     OTHER),
    ('Massacre Wurm',        'an opponent controls dies',       OTHER),
    ('Felidar Retreat',      'a land you control enters',       OTHER),
    ('Nantuko Shrine',       'a player casts a spell',          OTHER),
    ('Xira, the Golden Sting', 'that creature dies',            OTHER),

    # ---- SELF: battalion is a CONJUNCTION, not an alternative subject ----
    # "this creature AND at least two other creatures attack" still requires
    # this creature, so no other card can drive it. Bare `other` used to make
    # these OTHER; 26 clauses, all battalion.
    ('Boros Elite',          'and at least two other creatures', SELF),
    ('Haazda Marshal',       'and at least two other creatures', SELF),
    ('Paired Tactician',     'and at least one other Warrior',   SELF),

    # ---- OTHER: `other THAN` is the exclusion form and must survive ----
    ('Rhuk, Hexgold Nabber', 'other than',                       OTHER),

    # ---- OTHER: the case-sensitivity regressions, all real cards ----
    # Each was called SELF while the name match was case-INSENSITIVE.
    ('The Ozolith',          'leaves the battlefield',          OTHER),  # "the"
    ('Mana Web',             'tapped for mana',                 OTHER),  # "mana"
    ('Artifact Possession',  'enchanted artifact',              OTHER),  # "artifact"
    ('Don Andres, the Renegade', "you don't own",               OTHER),  # "don"
    ('Turn Inside Out',      'it dies this turn',               OTHER),  # "turn"
]

census = '--census' in sys.argv

findings = []
seen = set()
n_clauses = 0
by_scope = collections.Counter()
rows = []

index = {c['name']: c for c in H.cards_with_oracle()}

for card in index.values():
    name = card['name']
    for cl in process_card(card['oracle_text'], is_spell=H.is_spell(card),
                           card_name=name):
        if cl.get('type') != 'TRIGGER':
            continue
        if not cl.get('tags', {}).get('event'):
            continue
        span = cl.get('text_span', '').strip()
        got = subject_scope(span, name)
        n_clauses += 1
        by_scope[got] += 1
        if census:
            rows.append((got, name, span))
        for exp_name, needle, want in EXPECTED:
            if name == exp_name and needle.lower() in span.lower():
                seen.add((exp_name, needle))
                if got != want:
                    findings.append(
                        (name, f"expected {want}, got {got}: {span[:72]!r}"))

for exp_name, needle, _ in EXPECTED:
    if (exp_name, needle) not in seen:
        findings.append((exp_name,
                         f"expected an event-bearing TRIGGER containing "
                         f"{needle!r}; none found"))

print(f"corpus event-bearing TRIGGER clauses: {n_clauses:,}  "
      f"({by_scope[SELF]:,} SELF / {by_scope[OTHER]:,} OTHER)")
print(f"hand-graded expectations checked: {len(seen)}/{len(EXPECTED)}")

if census:
    print("\n--- full census ---")
    for got, name, span in sorted(rows):
        print(f"  [{got:5s}] {name}: {span[:88]!r}")

sys.exit(H.report("trigger SELF/OTHER subject scope", findings, len(EXPECTED),
                  unit='hand-graded clauses',
                  passing_note="every hand-graded clause classified as written"))
