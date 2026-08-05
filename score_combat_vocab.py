"""Score the combat-vocabulary change against its registered prediction.

The predicted sets are LOADED from `combat_vocab_prediction_v1.json` and their
hash verified. They are never re-derived from the prose in
`combat_vocab_prediction_v1.md`.

That is not ceremony. A.5 #7 is an instance of exactly this: the COPY-fix
scoring script rebuilt "the 28 blocked_selfscope pairs whose blocking producer
is copy-gated" from its description, got 72, and would have reported a weaker
result than the truth. A registered set ships as (data, predicate, hash) and
scoring loads it -- at most VERIFYING data against predicate, never
re-executing the recipe.

Run:  python score_combat_vocab.py
"""
import hashlib
import json
import sys

import corpus_harness as H
import chain_detector as CD

PRED = 'combat_vocab_prediction_v1.json'
import gate_artifacts as GA

#: Loaded ONLY via GA.load_population(); the loader is the verifier.
POP = 'gate_population_v1.json'
UNREACH = 'unreachable_prereq_v1.json'


def main(argv):
    pred = json.load(open(PRED, encoding='utf-8'))
    body = json.dumps({'A': pred['predicted_A'], 'B': pred['predicted_B']},
                      sort_keys=True)
    got = hashlib.sha256(body.encode()).hexdigest()
    ok = got == pred['sha256']
    print(f"prediction artifact : {PRED}")
    print(f"  sha256 {got}  {'OK' if ok else '!! MISMATCH -- STOP'}")
    if not ok:
        return 1
    # `population_sha256` sat in three prediction artifacts unread by anything.
    GA.assert_population_matches(pred, PRED)
    want = {tuple(p) for p in pred['predicted_B']}
    wantA = {tuple(p) for p in pred['predicted_A']}
    print(f"  predicted A {len(wantA)}   predicted B {len(want)}")

    pop = GA.load_population()
    pairs = [tuple(p) for p in pop['pairs']]
    bad = {tuple(p) for p in json.load(open(UNREACH, encoding='utf-8'))['pairs']}
    print(f"population          : {pop['n']:,} pairs")

    print("profiling corpus (patched detector) ...")
    profiles = CD.build_profiles(list(H.cards_with_oracle()))
    n_prod = sum(1 for p in profiles.values() if 'ATTACKS' in p.produces)
    print(f"  cards now producing ATTACKS: {n_prod:,}")

    caught = {p for p in pairs
              if CD.detect([profiles[p[0]], profiles[p[1]]])['edges']}
    base = pred['baseline_caught']
    new = len(caught) - base
    r = 100 * len(caught) / len(pairs)
    print(f"\n  caught {len(caught):,}  (baseline {base:,}, +{new})   "
          f"r = {r:.1f}%  (baseline {100*pred['baseline_r']:.1f}%)")

    # The recovered set can only be compared to the prediction on pairs that
    # were MISSED at baseline. Baseline membership is not stored per-pair, so
    # the comparison is made on the predicted set's own terms: every predicted
    # pair must now be caught, and the caught set must exceed the baseline by
    # exactly the predicted count.
    hit = want & caught
    missing = want - caught
    surplus = new - len(want)
    print(f"\n{'='*76}\nSCORED AGAINST THE REGISTERED PREDICTION\n{'='*76}")
    print(f"  predicted pairs now caught : {len(hit)} of {len(want)}")
    print(f"  predicted but NOT caught   : {len(missing)}")
    for p in sorted(missing):
        print(f"      {p[0]} + {p[1]}")
    print(f"  net new catches            : {new}")
    print(f"  unpredicted surplus        : {surplus}")
    print(f"  recovered in the unreachable-flagged set: {len(caught & bad)} "
          f"(baseline had 8; a rise means edges on pairs with no 2-card loop)")

    if not missing and surplus == 0:
        verdict = 'PASS -- recovered set equals predicted set, by identity'
    elif new == len(want):
        verdict = 'PARTIAL -- right count, membership differs'
    else:
        verdict = 'FAIL'
    print(f"\n  VERDICT: {verdict}")

    print(f"\n  r-gate: needs {int(0.5*len(pairs)):,} of {len(pairs):,}; "
          f"holding {len(caught):,}, {int(0.5*len(pairs))-len(caught):,} more.")
    print(f"  NOW RUN:  python eval_chain_detector.py --sample 3000")
    print(f"    registered limits: CYCLE FP <= "
          f"{pred['fp_limits']['cycle_fp_max']}/3,000, "
          f"LINKED FP/TP <= {pred['fp_limits']['linked_ratio_max']}")
    print(f"    breach on either -> fall back to variant A and re-score "
          f"against the {len(wantA)}")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
