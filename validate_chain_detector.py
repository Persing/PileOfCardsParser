"""Does the counter lock gate the FODDER edge the way the eval set says?

The FODDER edge is the only edge in the slice that is CONDITIONAL on a third
card, so it has a failure mode none of the others have: widen the lock
vocabulary by one word and every persist creature plus every sac outlet starts
reporting a cycle. 539 cards carry a fodder cost, so that is a large surface.

Two things are pinned here, and neither is derived from the detector's output:

  ROSTER   the lock roster matches EXACTLY the 14 corpus cards listed by
           name. A too-WIDE pattern is caught by a name appearing that was not
           hand-graded; a too-NARROW one by a name going missing. Section 5's
           whole point is that neither direction is visible to a count.

  GATE     locked tuples close, unlocked ones do not. The unlocked case is the
           real assertion: `Kitchen Finks + Viscera Seer` is NOT a combo, and
           the eval set agrees -- 0 variants over that pair alone, against 12
           that add a third card removing the counter.

Run:  python validate_chain_detector.py [--census]
Exit: 0 clean, 1 findings.
"""
import sys

import corpus_harness as H
from chain_detector import build_profiles, detect

# ── the lock roster, hand-graded from oracle text ────────────────────────
# Every corpus card whose text prevents or reduces the -1/-1 counter that
# bounds persist. All four were read; there is no fifth.
LOCKS = {
    # route A -- the counter is prevented or reduced
    'Solemnity':              "Counters can't be put on ... creatures",
    'Melira, Sylvok Outcast':  "Creatures you control can't have -1/-1 counters put on them",
    'Darksteel Angel':        "same clause as Melira",
    'Vizier of Remedies':     "that many -1/-1 counters minus one",

    # route B -- a +1/+1 counter annihilates it (CR 704.5q). Every one of
    # these has an in-loop trigger and an ungated effect on the RETURNING
    # creature; see the repeatable-gate note in chain_detector.
    'Good-Fortune Unicorn':   "another creature enters -> +1/+1 on that creature",
    "Cathars' Crusade":       "-> +1/+1 on each creature you control",
    'Juniper Order Ranger':   "-> that creature and this creature",
    'Rocksteady, Mutant Marauder': "another nontoken creature enters -> target creature",
    'Mighty Mutanimals':      "alliance trigger, ungated",
    'Ivy Lane Denizen':       "trigger restricted to GREEN, satisfiable by the partner",
    'Kellan Joins Up':        "trigger restricted to LEGENDARY; its `you may exile` "
                              "sits in a DIFFERENT ability, which is why segmentation matters",
    'Thran Vigil':            "cards leave your graveyard -- persist returns from there",
    'Hardened Academic':      "same graveyard trigger",
    'Stalwart Successor':     "gated on `first time ... this turn`, which RESETS "
                              "because persist returns a new object each pass",
}

# Cards a looser pattern swept in, each rejected for a stated reason. These
# are the actual near-misses from the three measurement rounds, not invented
# controls -- see the ROUTE A note in chain_detector.
NOT_LOCKS = {
    "Melira's Keepers": "'This creature' -- self-only, locks nothing else",
    'Tatterkite':       "self-only",
    'Blightbeetle':     "opponents' creatures, and +1/+1 not -1/-1",
    'Suncleanser':      "'That player can't get counters' -- opponent rider",
    'Carrion Feeder':   "+1/+1 on ITSELF; it is the outlet, not the lock",
    'Scarland Thrinax': "+1/+1 on itself",

    # Route B near-misses. Each is a DISTINCT failure mode, and each one got
    # through some earlier version of the predicate -- they are the reason it
    # has the shape it does.
    'Shelinda, Yevon Acolyte': "inline `if its power is less than` ON the effect "
                               "span; checking only prior clauses let it through",
    'Yorvo, Lord of Garenbrig': "counter lands on Yorvo itself (name, not 'this creature')",
    'Hulkling, Burgeoning Bruiser': "self-target, and a power condition",
    'Durable Handicraft': "`you may pay {1}` -- a loop cannot pay it forever",
    'Olivia, Mobilized for War': "`you may discard a card` -- finite hand",
    'Hollowmurk Siege': "in-loop trigger and +1/+1 effect are in DIFFERENT "
                        "abilities (counters -> draw; attack -> +1/+1)",
    'Political Triumph': "cross-ability pairing, same as Hollowmurk",
    'Ezuri, Claw of Progress': "cross-ability pairing",
    'Shang-Chi and the Ten Rings': "cross-ability pairing",
    'Lita, Little Orphan Amphibian': "CHOICE mode, and self-target",
    'Simic Ascendancy': "the +1/+1 is an ACTIVATED ability, not triggered",
}

# ── the gate ─────────────────────────────────────────────────────────────
# (tuple, expect_cycle, why)
TUPLES = [
    (('Solemnity', 'Kitchen Finks', 'Viscera Seer'), True,
     "persist + outlet + lock: the canonical aristocrats loop"),
    (('Vizier of Remedies', 'Kitchen Finks', 'Viscera Seer'), True,
     "eval set carries 15 variants over Vizier+Finks"),
    (('Melira, Sylvok Outcast', 'Kitchen Finks', 'Viscera Seer'), True,
     "listed verbatim in the eval set"),
    (('Solemnity', 'Putrid Goblin', 'Viscera Seer'), True,
     "persist creature with no ETB payload of its own"),

    # route B closes the same loop by the other mechanism
    (('Good-Fortune Unicorn', 'Kitchen Finks', 'Viscera Seer'), True,
     "+1/+1 annihilates the persist counter (CR 704.5q)"),
    (('Cathars\' Crusade', 'Kitchen Finks', 'Viscera Seer'), True,
     "same, via 'each creature you control'"),
    (('Stalwart Successor', 'Kitchen Finks', 'Viscera Seer'), True,
     "the `first time ... this turn` gate resets; a blanket CONDITION "
     "filter would wrongly drop this one"),

    (('Kitchen Finks', 'Viscera Seer'), False,
     "NO lock: persist returns once, the loop is a straight line. "
     "0 variants in the eval set over this pair alone."),
    # expect_cycle=None means "assert only that no FODDER edge fires". These
    # two carry an UNRELATED pre-existing event cycle, so asserting on the
    # cycle would test the wrong thing: Durable Handicraft's `{5}{G}, Sacrifice
    # this enchantment` produces SACRIFICE -> DIES, Finks returns and entails
    # ETB, which it consumes. (That loop is itself dubious -- the cost
    # sacrifices the card ITSELF, so it cannot repeat -- but it predates this
    # work and is logged in the handoff, not fixed here.)
    (('Shelinda, Yevon Acolyte', 'Kitchen Finks', 'Viscera Seer'), None,
     "route-B near-miss: the effect is conditional on power"),
    (('Durable Handicraft', 'Kitchen Finks', 'Viscera Seer'), None,
     "route-B near-miss: `pay {1}` is not payable every pass"),
    (('Putrid Goblin', 'Viscera Seer', 'Blood Artist'), False,
     "still no lock; a payoff card is not a lock"),
    (('Solemnity', 'Kitchen Finks'), False,
     "lock + persist but NO outlet -- nothing sacrifices the body"),
    (('Solemnity', 'Viscera Seer'), False,
     "lock + outlet but nothing that returns itself"),
]

census = '--census' in sys.argv
findings = []

cards = {c['name']: c for c in H.cards_with_oracle()}
profiles = build_profiles(cards.values())

# ── ROSTER ───────────────────────────────────────────────────────────────
# Both routes at once: the profile is what the detector actually acts on, and
# a route-B regression would be invisible if this only checked route A's text.
matched = {n for n, p in profiles.items() if p.counter_lock}
for name in LOCKS:
    if name not in cards:
        findings.append((name, "expected lock card absent from corpus"))
    elif name not in matched:
        findings.append((name, "hand-graded as a lock; vocabulary no longer matches it"))
for name in sorted(matched - set(LOCKS)):
    findings.append((name, "matches the lock vocabulary but was never hand-graded "
                           "-- widen deliberately or tighten the pattern"))
for name, why in NOT_LOCKS.items():
    if name in cards and profiles[name].counter_lock:
        findings.append((name, f"classified as a lock, but: {why}"))

# ── GATE ─────────────────────────────────────────────────────────────────
checked = 0
for names, expect_cycle, why in TUPLES:
    missing = [n for n in names if n not in profiles]
    if missing:
        findings.append((' + '.join(names), f"card absent from corpus: {missing}"))
        continue
    r = detect([profiles[n] for n in names])
    checked += 1
    got = bool(r['cycle'])
    if expect_cycle is not None and got != expect_cycle:
        findings.append((' + '.join(names),
                         f"expected cycle={expect_cycle}, got {got} ({why})"))
    fodder = [e for e in r['edges'] if e.event == 'FODDER']
    if expect_cycle and not fodder:
        findings.append((' + '.join(names), "cycle closed without a FODDER edge "
                                            "-- it is closing for some other reason"))
    if not expect_cycle and fodder:
        findings.append((' + '.join(names), "FODDER edge emitted with no lock present"))
    if census:
        print(f"  {'CYCLE ' if got else 'none  '} {' + '.join(names)}")
        for e in r['edges']:
            print(f"      {e.kind:8s} {e.src} -> {e.dst} [{e.event}]")

n_fodder = sum(1 for p in profiles.values() if p.needs_fodder)
n_persist = sum(1 for p in profiles.values() if p.persists)
print(f"corpus: {len(matched)} lock cards, {n_persist} persist/undying, "
      f"{n_fodder} fodder costs")
print(f"gate tuples checked: {checked}/{len(TUPLES)}")

sys.exit(H.report("counter lock + FODDER edge gating", findings,
                  len(LOCKS) + len(NOT_LOCKS) + len(TUPLES),
                  unit='hand-graded roster entries and tuples',
                  passing_note="lock roster exact; every tuple gated as written"))
