"""STEP 3 SCOPING -- what vocabulary would actually buy the r-gate's 172 pairs.

Two corrections to the plan as written in Addendum B, both forced by what the
earlier scoping already found:

  1. REACHABILITY IS A FILTER, NOT A FOOTNOTE. A.13 found 185 of the frozen
     1,050 have no two-card loop at all. Emitter work aimed at those cannot
     "recover" them except by manufacturing a false edge, which spends Layer 1's
     FP/TP 0.01 -- the project's one closed asset -- to buy an r number. So the
     unreachable set is excluded HERE, once, and every count below is reachable.

  2. LANDING STRATUM IS A PRICE TAG, NOT A WORK ITEM. gate3b said this about
     SACRIFICE and it generalises: "event/TOKEN_CREATED 88" is a destination
     shared by pairs that fail for unrelated mechanical reasons, while one
     mechanism (say, extra combat phases) scatters its misses across several
     landing strata. Ordering the queue by landing stratum therefore orders it
     by neither cost nor coverage. This script groups by MECHANISM -- which
     consumed events are starving, and which cards are silent -- and prices each
     group by the landing strata its pairs would fall into.

THE UNREACHABLE SET IS FROZEN AS ITS OWN ARTIFACT (`unreachable_prereq_v1.json`)
rather than recomputed per script. That is A.5 #7's rule -- a registered set
ships as (data, predicate, hash) and consumers load it. It is NOT a revision of
`gate_population_v1.json`: the frozen 1,050 is untouched and the r-gate
denominator still stands per A.13's ruling. This is a derived annotation on it.

The predicate itself is imported from `gate2b_prereq_arm`, the script that
established the set, so there is exactly one definition of it in the repo.

Run:  python gate3c_step3_scoping.py [--dump rows.json]
"""
import collections
import hashlib
import json
import sys

import corpus_harness as H
import chain_detector as CD
from event_lattice import matches
from gate3_miss_autopsy import diagnose, landing_strata, STRATUM_LIFT, TAIL
from gate2b_prereq_arm import is_unlisted_prereq
from eval_chain_detector import EVAL_PATH

import gate_artifacts as GA

#: Loaded ONLY via GA.load_population(); the loader is the verifier.
POP = 'gate_population_v1.json'
UNREACHABLE = 'unreachable_prereq_v1.json'
#: Step 3b's second structural class (Aura/Equipment with no body available in
#: the pair). Optional so this script still runs before 3b has been built; when
#: present it is UNIONED with A.13's arm, because both name pairs no true
#: pairwise edge can reach.
UNREACHABLE_BODY = 'unreachable_body_v1.json'

#: A.13's predicate is a LOWER bound on unreachability (it detects the
#: persist/undying shape only). Every "reachable" count below is therefore an
#: UPPER bound on what vocabulary work can win, and any registered prediction
#: built on it must name its pairs and have their descriptions read -- the
#: A.5 #8 lesson applied at the point of use rather than trusted globally.
PREDICATE_DOC = (
    "Two-card Spellbook variant whose description names a persist/undying "
    "creature as the engine while neither listed card carries the keyword. "
    "Lower bound: unlisted-token and unlisted-outlet shapes are not detected."
)


def freeze_unreachable(pairs, by, idx):
    """Compute the unreachable set once and write it as a hashed artifact."""
    flagged = sorted(p for p in pairs if is_unlisted_prereq(p, by[p], idx))
    body = json.dumps([list(p) for p in flagged], sort_keys=True)
    doc = {
        'n': len(flagged),
        'sha256': hashlib.sha256(body.encode()).hexdigest(),
        'predicate': PREDICATE_DOC,
        'predicate_source': 'gate2b_prereq_arm.is_unlisted_prereq',
        'derived_from': POP,
        'note': ('A derived annotation on the frozen population, NOT a revision '
                 'of it. The r-gate denominator remains 1,050 per A.13.'),
        'pairs': [list(p) for p in flagged],
    }
    with open(UNREACHABLE, 'w', encoding='utf-8') as f:
        json.dump(doc, f, indent=1)
    return set(flagged), doc['sha256']


def unmet(pa, pb):
    """(wants nothing in the pair feeds, events nothing in the pair consumes).

    Counted once per pair per event, not per direction -- a want unfed in both
    directions is one vocabulary gap, not two.
    """
    pooled = tuple(i for p in (pa, pb) for i in p.interceptors)
    wants, orphans = set(), set()
    for src, dst in ((pa, pb), (pb, pa)):
        for want in dst.consumes:
            if not matches(src.produces, want, interceptors=pooled):
                wants.add(want)
        for ev in src.produces:
            if not any(matches({ev}, w, interceptors=pooled)
                       for w in dst.consumes):
                orphans.add(ev)
    return wants, orphans


def main(argv):
    dump = None
    for i, a in enumerate(argv):
        if a == '--dump':
            dump = argv[i + 1]

    pop = GA.load_population()
    pairs = [tuple(p) for p in pop['pairs']]
    print(f"frozen population : {pop['n']:,} pairs (artifact, not recipe)")

    variants = json.load(open(EVAL_PATH, encoding='utf-8'))
    by = {tuple(sorted(set(v['cards']))): v for v in variants
          if len(v['cards']) == 2 and len(set(v['cards'])) == 2}
    print("profiling corpus once ...")
    profiles = CD.build_profiles(list(H.cards_with_oracle()))
    idx = {c['name']: c for c in H.cards_with_oracle()}

    bad, sha = freeze_unreachable(pairs, by, idx)
    print(f"unreachable arm   : {len(bad):,} pairs -> {UNREACHABLE}")
    print(f"                    sha256 {sha}")
    try:
        b2 = json.load(open(UNREACHABLE_BODY, encoding='utf-8'))
        extra = {tuple(p) for p in b2['pairs']} - bad
        bad |= extra
        print(f"     + body arm   : {b2['n']:,} pairs ({len(extra):,} new) "
              f"-> {UNREACHABLE_BODY}")
    except FileNotFoundError:
        print(f"     (no {UNREACHABLE_BODY} yet -- A.13's arm only)")

    caught = [p for p in pairs
              if CD.detect([profiles[p[0]], profiles[p[1]]])['edges']]
    missed = [p for p in pairs if p not in set(caught)]
    reach = [p for p in missed if p not in bad]
    need = int(0.5 * len(pairs)) - len(caught)
    print(f"\ncaught {len(caught):,}   missed {len(missed):,}   "
          f"r = {100*len(caught)/len(pairs):.1f}%")
    print(f"  of the misses: {len(reach):,} reachable, "
          f"{len(missed)-len(reach):,} unreachable by construction")
    print(f"  r-gate needs {need:,} more, from {len(reach):,} reachable "
          f"({100*need/max(len(reach),1):.0f}% of everything left)")
    print(f"  ceiling on r if EVERY reachable miss were recovered: "
          f"{100*(len(caught)+len(reach))/len(pairs):.1f}%")

    rows = []
    for p in reach:
        pa, pb = profiles[p[0]], profiles[p[1]]
        why, _ = diagnose(pa, pb)
        s = landing_strata(by[p].get('produces'))
        land = max(s, key=lambda x: STRATUM_LIFT.get(x, 0)) if s else 'UNKNOWN'
        wants, orphans = unmet(pa, pb)
        rows.append({'pair': list(p), 'why': why, 'land': land,
                     'wants': sorted(wants), 'orphans': sorted(orphans)})

    # ---- what the pairs are ASKING FOR that nothing supplies ----------------
    print(f"\n{'='*94}\nSTARVING CONSUMERS -- reachable misses whose partner "
          f"wants this event and gets nothing\n{'='*94}")
    w = collections.Counter(x for r in rows for x in r['wants'])
    print(f"  {'consumed event':<28} {'pairs':>6}  {'landing strata of those pairs'}")
    for ev, n in w.most_common(18):
        where = collections.Counter(r['land'] for r in rows if ev in r['wants'])
        top = ', '.join(f"{k.split('/')[-1]} {v}" for k, v in where.most_common(3))
        print(f"  {ev:<28} {n:>6}  {top}")

    print(f"\n{'='*94}\nORPHAN PRODUCERS -- events a reachable miss emits that "
          f"its partner cannot use\n{'='*94}")
    o = collections.Counter(x for r in rows for x in r['orphans'])
    for ev, n in o.most_common(12):
        print(f"  {ev:<28} {n:>6}")

    # ---- fully silent cards, weighted by reachable misses ------------------
    print(f"\n{'='*94}\nSILENT CARDS -- appear in reachable misses, profile "
          f"nothing at all\n{'='*94}")
    freq = collections.Counter()
    for r in rows:
        freq.update(r['pair'])
    silent = [(n, c) for n, c in freq.most_common()
              if not profiles[n].produces and not profiles[n].consumes]
    print(f"  {len(silent)} distinct cards, in "
          f"{len({tuple(r['pair']) for r in rows for n in r['pair'] if not profiles[n].produces and not profiles[n].consumes}):,} "
          f"of the {len(rows):,} reachable misses")
    for n, c in silent[:20]:
        txt = (idx[n]['oracle_text'] or '').replace('\n', ' / ')
        print(f"  [{c:>3}] {n}")
        print(f"        {txt[:132]}")

    # ---- reason x landing, reachable only ---------------------------------
    print(f"\n{'='*94}\nREASON x LANDING -- reachable misses only\n{'='*94}")
    strata = [s for s, _ in collections.Counter(r['land'] for r in rows).most_common()]
    reasons = [x for x, _ in collections.Counter(r['why'] for r in rows).most_common()]
    print(f"  {'reason':<20}" + ''.join(
        f"{s.split('/')[-1][:9]:>10}" for s in strata) + f"{'TOTAL':>8}")
    for why in reasons:
        cells = [sum(1 for r in rows if r['why'] == why and r['land'] == s)
                 for s in strata]
        print(f"  {why:<20}" + ''.join(f"{c or '':>10}" for c in cells)
              + f"{sum(cells):>8}")
    print(f"  {'TOTAL':<20}" + ''.join(
        f"{sum(1 for r in rows if r['land']==s):>10}" for s in strata)
        + f"{len(rows):>8}")
    tail = sum(1 for r in rows if r['land'] in TAIL)
    print(f"\n  reachable & tail-landing: {tail:,}   "
          f"reachable & bulk-landing: {sum(1 for r in rows if r['land'] not in TAIL and r['land']!='UNKNOWN'):,}   "
          f"reachable & UNKNOWN: {sum(1 for r in rows if r['land']=='UNKNOWN'):,}")

    if dump:
        with open(dump, 'w', encoding='utf-8') as f:
            json.dump(rows, f, indent=1)
        print(f"\n  rows -> {dump}")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
