"""Does the counter lock gate the FODDER edge the way the eval set says?

The FODDER edge is the only edge in the slice that is CONDITIONAL on a third
card, so it has a failure mode none of the others have: widen the lock
vocabulary by one word and every persist creature plus every sac outlet starts
reporting a cycle. 539 cards carry a fodder cost, so that is a large surface.

Two things are pinned here, and neither is derived from the detector's output:

  ROSTER   the lock vocabulary matches EXACTLY four corpus cards, listed by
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
from chain_detector import build_profiles, detect, _COUNTER_LOCK

# ── the lock roster, hand-graded from oracle text ────────────────────────
# Every corpus card whose text prevents or reduces the -1/-1 counter that
# bounds persist. All four were read; there is no fifth.
LOCKS = {
    'Solemnity':              "Counters can't be put on ... creatures",
    'Melira, Sylvok Outcast':  "Creatures you control can't have -1/-1 counters put on them",
    'Darksteel Angel':        "same clause as Melira",
    'Vizier of Remedies':     "that many -1/-1 counters minus one",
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
    # Route B is deliberately not built (60% precision at best), so its real
    # locks must currently read as non-locks. If route B lands, these move up.
    'Good-Fortune Unicorn': "route B, not built -- see chain_detector",
    "Cathars' Crusade":     "route B, not built",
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

    (('Kitchen Finks', 'Viscera Seer'), False,
     "NO lock: persist returns once, the loop is a straight line. "
     "0 variants in the eval set over this pair alone."),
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
matched = {n for n, c in cards.items() if _COUNTER_LOCK.search(c['oracle_text'])}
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
    if got != expect_cycle:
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
