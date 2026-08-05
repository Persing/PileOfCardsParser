"""STEP 2 SCOPING — cross miss-reason against landing stratum.

The autopsy (§A.11) answered two questions separately: *why* each certified miss
failed, and *where* it would land if recovered. It never crossed them. "SACRIFICE
182" is a destination, not a work item — turning it into emitter engineering
needs to know which miss-reasons those 182 carry, and which cards recur.

Loads `gate_population_v1.json` rather than re-deriving the population, per
`gates_registration_v1.md` §1 (A.5 #6). Reports on the CURRENT detector, which
includes the COPY fix — so the miss set is smaller than the autopsy's and the
per-stratum counts will not match §A.11's. That is expected, and both numbers
are printed so the delta is visible rather than confusing.

Output is a work list: for the target stratum, the cards that appear most often
in its misses together with what they currently emit. A card appearing in many
misses while emitting nothing is a named emitter gap, and closing it carries a
falsifiable prediction of exactly which pairs recover — the same footing step 1
was held to.

Run:  python gate3b_stratum_crosstab.py [--stratum event/SACRIFICE] [--top N]
"""
import collections
import json
import sys

import corpus_harness as H
import chain_detector as CD
from gate3_miss_autopsy import diagnose, landing_strata, STRATUM_LIFT, TAIL
from eval_chain_detector import EVAL_PATH

import gate_artifacts as GA

#: Loaded ONLY via GA.load_population(); the loader is the verifier.
POP = 'gate_population_v1.json'


def main(argv):
    target, top = 'event/SACRIFICE', 25
    for i, a in enumerate(argv):
        if a == '--stratum':
            target = argv[i + 1]
        if a == '--top':
            top = int(argv[i + 1])

    pop = GA.load_population()
    pairs = [tuple(p) for p in pop['pairs']]
    print(f"loaded frozen population: {pop['n']:,} pairs (artifact, not recipe)")

    print("profiling corpus once ...")
    profiles = CD.build_profiles(list(H.cards_with_oracle()))
    idx = {c['name']: c for c in H.cards_with_oracle()}
    variants = json.load(open(EVAL_PATH, encoding='utf-8'))
    by = {tuple(sorted(set(v['cards']))): v for v in variants
          if len(v['cards']) == 2 and len(set(v['cards'])) == 2}

    missed = []
    for p in pairs:
        if CD.detect([profiles[p[0]], profiles[p[1]]])['edges']:
            continue
        missed.append(p)
    print(f"caught {len(pairs)-len(missed):,}  missed {len(missed):,}  "
          f"r = {100*(len(pairs)-len(missed))/len(pairs):.1f}%   "
          f"(post COPY fix; §A.11's autopsy ran pre-fix on a 1,060 universe)")

    rows = []
    for p in missed:
        why, tag = diagnose(profiles[p[0]], profiles[p[1]])
        s = landing_strata(by[p].get('produces'))
        best = max(s, key=lambda x: STRATUM_LIFT.get(x, 0)) if s else 'UNKNOWN'
        rows.append((p, why, best))

    # ── cross-tab ────────────────────────────────────────────────────────
    strata = [s for s, _ in collections.Counter(r[2] for r in rows).most_common()]
    reasons = [w for w, _ in collections.Counter(r[1] for r in rows).most_common()]
    print(f"\n{'='*100}\nMISS-REASON x LANDING STRATUM\n{'='*100}")
    hdr = f"  {'reason':<20}" + ''.join(f"{s.replace('event/','').replace('resource/','').replace('enable/','')[:9]:>10}" for s in strata) + f"{'TOTAL':>8}"
    print(hdr)
    for w in reasons:
        cells = [sum(1 for r in rows if r[1] == w and r[2] == s) for s in strata]
        print(f"  {w:<20}" + ''.join(f"{c or '':>10}" for c in cells)
              + f"{sum(cells):>8}")
    print(f"  {'TOTAL':<20}"
          + ''.join(f"{sum(1 for r in rows if r[2]==s):>10}" for s in strata)
          + f"{len(rows):>8}")
    print(f"\n  TAIL strata: {', '.join(sorted(TAIL))}")

    # ── the work list for one stratum ────────────────────────────────────
    tgt = [r for r in rows if r[2] == target]
    print(f"\n{'='*100}\nWORK LIST — {target} ({len(tgt)} misses, lift "
          f"{STRATUM_LIFT.get(target, float('nan')):.3f})\n{'='*100}")
    print(f"  by reason: " + ', '.join(
        f'{w} {n}' for w, n in collections.Counter(r[1] for r in tgt).most_common()))

    # cards that recur, and what they currently emit
    freq = collections.Counter()
    for p, w, s in tgt:
        freq[p[0]] += 1
        freq[p[1]] += 1
    print(f"\n  {'card':<34} {'misses':>6}  {'produces':<30} {'consumes':<24}")
    silent = []
    for name, n in freq.most_common(top):
        pr = profiles[name]
        prod = ','.join(sorted(pr.produces))[:29] or '--'
        cons = ','.join(sorted(pr.consumes))[:23] or '--'
        print(f"  {name[:34]:<34} {n:>6}  {prod:<30} {cons:<24}")
        if not pr.produces and not pr.consumes:
            silent.append((name, n))
    tot_sil = sum(n for _, n in silent)
    print(f"\n  Fully silent among the top {top}: {len(silent)} cards, "
          f"appearing in {tot_sil} of this stratum's misses.")
    print(f"  Those are the named emitter gaps — each closes a predictable set.")
    if silent:
        print(f"\n  Oracle text of the top silent cards (the vocabulary to add):")
        for name, n in silent[:6]:
            txt = idx[name]['oracle_text'].replace('\n', ' / ')
            print(f"    [{n:>3} misses] {name}")
            print(f"                {txt[:150]}")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
