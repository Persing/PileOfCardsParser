"""Does the GLOBAL/SCOPED classifier get real cards right?

This exists because T3 passing in `validate_event_lattice.py` proves only
that the LATTICE honours an interceptor it is handed. It says nothing about
whether the right cards produce one. A misclassification here breaks T3 on
real data while every unit test stays green -- so the expectations below are
HAND-WRITTEN per card, from the oracle text, and are deliberately not
derived from the classifier's own output.

Run:  python validate_interceptor_scope.py [--census]
Exit: 0 clean, 1 findings.
"""
import sys

import corpus_harness as H
from clause_pipeline import process_card, _NAME_SENTINEL
from interceptor_scope import classify, is_graveyard_redirect, GLOBAL, SCOPED

# ── hand-written expectations ────────────────────────────────────────────
# Chosen to cover every subject SHAPE the corpus census turned up, both
# directions, including the ones most likely to be got wrong.
EXPECTED = {
    # GLOBAL -- bare indefinite subject, applies to arbitrary objects.
    'Rest in Peace':              GLOBAL,   # "a card or token ... from anywhere"
    'Samurai of the Pale Curtain': GLOBAL,  # "a permanent would be put into a graveyard"
    'Dryad Militant':             GLOBAL,   # "an instant or sorcery card"
    'Void Maw':                   GLOBAL,   # "another creature would die"
    'Vren, the Relentless':       GLOBAL,   # "a creature an opponent controls would die"
    'Cry of the Carnarium':       GLOBAL,   # "a creature would die this turn"
    "Yawgmoth's Day Planner":    GLOBAL,   # "a card would be put into your graveyard"
    'Lorcan, Warlock Collector':  GLOBAL,   # "a Warlock you control would die"
    'The Darkness Crystal':       GLOBAL,   # "a nontoken creature an opponent controls"

    # SCOPED -- anaphoric, self-referential, or "this way".
    'Toshiro Umezawa':            SCOPED,   # "that spell"
    'Impulsivity':                SCOPED,   # "that spell"
    'Puncturing Blow':            SCOPED,   # "that creature"
    "Yamabushi's Flame":         SCOPED,   # "a creature dealt damage this way"
    'Torch the Tower':            SCOPED,   # "a permanent dealt damage by <self>"
    'Kumano, Master Yamabushi':   SCOPED,   # "dealt damage by Kumano"
    'Darksteel Colossus':         SCOPED,   # the card's own name
    'Darigaaz Reincarnated':      SCOPED,   # own name
    'Harmonious Emergence':       SCOPED,   # "enchanted land"
    'Invoke Calamity':            SCOPED,   # "those spells"
    'Scholar of the Lost Trove':  SCOPED,   # "an instant or sorcery spell cast this way"
    'Unnatural Aggression':       SCOPED,   # "the creature an opponent controls" (definite)
    'Chandra, Awakened Inferno':  SCOPED,   # "a permanent dealt damage this way"
    'Abandoned Sarcophagus':      SCOPED,   # "a card that has a cycling ability" -- see note
}

# Abandoned Sarcophagus is the deliberate hard case and is expected SCOPED
# only because its subject carries no scoping marker AND the classifier
# defaults conservatively; it is arguably GLOBAL. Recorded as a known
# borderline rather than quietly assumed -- if the eval's FP rate later
# implicates it, this is the line to revisit.
BORDERLINE = {'Abandoned Sarcophagus'}

census = '--census' in sys.argv
findings = []
seen = {}
n_redirect = 0
by_class = {GLOBAL: 0, SCOPED: 0}
unrecognised = []

for card in H.cards_with_oracle():
    name = card['name']
    clauses = process_card(card['oracle_text'], is_spell=H.is_spell(card),
                           card_name=name)
    for cl in clauses:
        span = cl.get('text_span', '')
        masked = span.replace(name, _NAME_SENTINEL) if name in span else span
        if not is_graveyard_redirect(masked):
            continue
        n_redirect += 1
        got = classify(masked, card_name=name)
        by_class[got] = by_class.get(got, 0) + 1
        if cl.get('type') != 'REPLACEMENT':
            findings.append((name, f"graveyard redirect typed {cl['type']}, not REPLACEMENT: {span[:60]!r}"))
        if name in EXPECTED and name not in seen:
            seen[name] = got
            if got != EXPECTED[name]:
                findings.append((name, f"expected {EXPECTED[name]}, got {got}: {masked[:72]!r}"))
        if census:
            unrecognised.append((name, got, masked[:96]))

for name in EXPECTED:
    if name not in seen:
        findings.append((name, "expected a graveyard-redirect clause; none found"))

print(f"corpus graveyard-redirect clauses: {n_redirect}  "
      f"({by_class.get(GLOBAL, 0)} GLOBAL / {by_class.get(SCOPED, 0)} SCOPED)")
print(f"hand-graded expectations checked: {len(seen)}/{len(EXPECTED)}  "
      f"({len(BORDERLINE)} recorded as borderline)")

if census:
    print("\n--- full census ---")
    for name, got, txt in sorted(unrecognised, key=lambda r: r[1]):
        print(f"  [{got:6s}] {name}: {txt!r}")

sys.exit(H.report("interceptor GLOBAL/SCOPED classification", findings,
                  len(EXPECTED), unit='hand-graded cards',
                  passing_note="every hand-graded card classified as written"))
