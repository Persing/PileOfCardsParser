"""Score the clone-route change against its registered prediction.

Loads `clone_route_prediction_v1.json` and verifies its hash. Never re-derives
the set from the prose in `clone_route_prediction_v1.md` -- A.5 #7.

Run:  python score_clone_route.py
"""
import hashlib
import json
import sys

import corpus_harness as H
import chain_detector as CD

PRED = 'clone_route_prediction_v1.json'
import gate_artifacts as GA

#: Loaded ONLY via GA.load_population(); the loader is the verifier.
POP = 'gate_population_v1.json'


def main(argv):
    pred = json.load(open(PRED, encoding='utf-8'))
    got = hashlib.sha256(
        json.dumps(pred['predicted'], sort_keys=True).encode()).hexdigest()
    print(f"prediction artifact : {PRED}")
    print(f"  sha256 {got}  {'OK' if got == pred['sha256'] else '!! MISMATCH'}")
    if got != pred['sha256']:
        return 1
    # `population_sha256` sat in three prediction artifacts unread by anything.
    GA.assert_population_matches(pred, PRED)
    want = {tuple(p) for p in pred['predicted']}
    print(f"  predicted {len(want)}  (production-only "
          f"{pred['decomposition']['production_only']}, route-only "
          f"{pred['decomposition']['supply_route_only']})")

    pop = GA.load_population()
    pairs = [tuple(p) for p in pop['pairs']]
    print("profiling corpus (patched detector) ...")
    profiles = CD.build_profiles(list(H.cards_with_oracle()))

    caught = {p for p in pairs
              if CD.detect([profiles[p[0]], profiles[p[1]]])['edges']}
    base = pred['baseline_caught']
    new = len(caught) - base
    print(f"\n  caught {len(caught):,}  (baseline {base:,}, +{new})   "
          f"r = {100*len(caught)/len(pairs):.1f}%")

    missing = want - caught
    surplus = new - len(want)
    print(f"\n{'='*74}\nSCORED AGAINST THE REGISTERED PREDICTION\n{'='*74}")
    print(f"  predicted pairs now caught : {len(want & caught)} of {len(want)}")
    print(f"  predicted but NOT caught   : {len(missing)}")
    for p in sorted(missing):
        print(f"      {p[0]} + {p[1]}")
    print(f"  unpredicted surplus        : {surplus}")
    verdict = ('PASS -- recovered set equals predicted set, by identity'
               if not missing and surplus == 0 else
               'PARTIAL -- right count, membership differs' if new == len(want)
               else 'FAIL')
    print(f"\n  VERDICT: {verdict}")
    print(f"\n  r-gate: needs {int(0.5*len(pairs)):,}; holding {len(caught):,}, "
          f"{int(0.5*len(pairs))-len(caught):,} more.")
    print(f"  NOW RUN:  python eval_chain_detector.py --sample 3000")
    print(f"    limits: CYCLE FP <= {pred['fp_limits']['cycle_fp_max']}/3,000, "
          f"LINKED FP/TP <= {pred['fp_limits']['linked_ratio_max']}")
    print(f"    NO FALLBACK VARIANT -- neither half stands alone, so a CYCLE FP "
          f"rise means this ships nothing.")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
