"""GATE 5 readout v3 -- read c* off the ARCHIVED v2 curve.

The v2 measurement stands: monotone 0.0057 -> 1.0000, sanity floor passed, no
identified defect in the scorer, bins, pair population, sampling or units
guard. Only v2's READOUT rule was void, and the defect is statable without
reference to any number:

    v2 asked for the smallest bin past which no bin falls significantly below
    the asymptote A. The top bins came in at recall exactly 1.0, so A = 1.0.
    For any finite n the one-sided Wilson UPPER limit of a perfect proportion
    is strictly below 1.0 -- so every bin, including the perfect ones, counted
    as "significantly below A" and no bin could ever qualify. The rule is
    unsatisfiable precisely when saturation is perfect, which is the case it
    exists to detect. (v2's pair-collapsed arm returned 650 only because
    n = 14 in its top bin widens the interval onto the 1.0 clamp -- sample-size
    luck, not signal, and the reason the two arms disagreed.)

v3 replaces it with an ABSOLUTE standard, per gate5_saturation_prereg_v3.md:

    c* = the smallest declared bin lower-edge L such that every bin at or
         above L has a one-sided 95% Wilson LOWER bound >= 0.95.

"Memorisation demonstrably suffices" becomes a claim about how often the
baseline actually recovers the partner, not about indistinguishability from an
asymptote -- so the A = 1.0 boundary cannot recur.

THIS READOUT WAS CHOSEN WITH THE CURVE VISIBLE. Blindness is not available and
pretending otherwise would be theatre. The substitute is the one the skeleton's
own honesty clause uses: an auditable robustness claim. The mandatory
sensitivity table below reports c* across the whole threshold family, so any
back-solve is self-evident rather than merely prohibited.

Reads  gate5_saturation_v2.json (frozen).  Writes gate5_readout_v3.json.
Run:   python gate5_readout_v3.py
"""
import json
import math
import os
import sys

Z_ONE_SIDED_95 = 1.6448536269514722

#: Declared primary standard. The table reports the whole family.
PRIMARY_THRESHOLD = 0.95
SENSITIVITY = [0.80, 0.85, 0.90, 0.95, 0.975, 0.99]
N_FOLDS = 5


def wilson_lower(k, n, z=Z_ONE_SIDED_95):
    """Lower limit of the one-sided Wilson interval. 0.0 when n == 0."""
    if n == 0:
        return 0.0
    p = k / n
    denom = 1.0 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = (z / denom) * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return max(0.0, centre - half)


def c_star(curve, thr):
    """Smallest edge L past which every bin's Wilson lower bound >= thr."""
    ok = [wilson_lower(r['hits'], r['n']) >= thr if r['n'] else False
          for r in curve]
    for i in range(len(curve)):
        if all(ok[j] for j in range(i, len(curve)) if curve[j]['n']):
            return curve[i]['lower_edge']
    return None


def applied(c):
    """The v2 units guard, carried over unchanged."""
    return math.ceil(c * N_FOLDS / (N_FOLDS - 1)) if c is not None else None


def main():
    root = os.path.dirname(os.path.abspath(__file__))
    src = os.path.join(root, 'gate5_saturation_v2.json')
    d = json.load(open(src, encoding='utf-8'))

    arms = {'item_level': d['item_level']['curve'],
            'pair_collapsed': d['pair_collapsed']['curve']}

    print(f"{'='*74}\nGATE 5 READOUT v3 -- absolute standard on the archived "
          f"v2 curve\n{'='*74}")
    print(f"\nmeasurement: {os.path.basename(src)} (frozen, not recomputed)")
    print(f"scorer     : {d['scorer']}")
    print(f"sanity     : raw {d['sanity_floor']['raw_pooled_recall']:.4f} vs "
          f"popularity {d['sanity_floor']['popularity_pooled_recall']:.4f} -> "
          f"{'PASS' if d['sanity_floor']['passes'] else 'FAIL'}")

    for arm, curve in arms.items():
        print(f"\n{arm.upper().replace('_', '-')}")
        print(f"  {'bin':>8s} {'n':>6s} {'recall':>8s} {'wilson-lo':>10s} "
              f"{'>=0.95':>7s}")
        for r in curve:
            if not r['n']:
                continue
            lo = wilson_lower(r['hits'], r['n'])
            print(f"  {r['bin']:>8s} {r['n']:>6,} {r['recall']:>8.4f} "
                  f"{lo:>10.4f} {'yes' if lo >= PRIMARY_THRESHOLD else '':>7s}")

    print(f"\n{'-'*74}\nMANDATORY SENSITIVITY TABLE -- c* across the threshold "
          f"family\n{'-'*74}")
    print(f"  {'threshold':>10s} " +
          ' '.join(f"{a.replace('_','-'):>18s}" for a in arms))
    table = {}
    for thr in SENSITIVITY:
        row = {}
        cells = []
        for arm, curve in arms.items():
            c = c_star(curve, thr)
            row[arm] = {'c_star': c, 'c_star_applied': applied(c)}
            cells.append(f"{str(c):>7s} -> {str(applied(c)):>7s}")
        table[f"{thr:.3f}"] = row
        mark = '  <== primary' if abs(thr - PRIMARY_THRESHOLD) < 1e-9 else ''
        print(f"  {thr:>10.3f} " + ' '.join(f"{c:>18s}" for c in cells) + mark)
    print("\n  cells are  c*  ->  c*_applied = ceil(c* x 5/4)")

    prim = table[f"{PRIMARY_THRESHOLD:.3f}"]
    c_item = prim['item_level']['c_star']
    c_app = prim['item_level']['c_star_applied']
    agree = (prim['item_level']['c_star'] ==
             prim['pair_collapsed']['c_star'])

    out = {
        'prereg': 'gate5_saturation_prereg_v3.md (readout only)',
        'measurement': 'gate5_saturation_v2.json (frozen, unmodified)',
        'voided_readout': 'prereg v2 knee criterion -- unsatisfiable at '
                          'A_hat = 1.0 for any finite n',
        'criterion': f'smallest bin edge past which every bin has one-sided '
                     f'95% Wilson lower bound >= {PRIMARY_THRESHOLD}',
        'primary_threshold': PRIMARY_THRESHOLD,
        'sensitivity': table,
        'observation_units_agree': agree,
        'c_star': c_item,
        'c_star_applied': c_app,
        'registered_quantity': {
            'statistic': 'training co-occurrence count (training decks '
                         'containing both members of a pair)',
            'scale': 'counts on the full training 80% of '
                     'archidekt_census_popular.jsonl; 1.0 = one deck',
            'population': 'held-out items whose certified pair falls below '
                          'c_star_applied',
        },
    }
    with open(os.path.join(root, 'gate5_readout_v3.json'), 'w',
              encoding='utf-8') as f:
        json.dump(out, f, indent=2)

    print(f"\n{'='*74}")
    print(f"observation units agree at the primary threshold: "
          f"{'YES' if agree else 'NO'}")
    print(f"\n[P-15]  c*         = {c_item}")
    print(f"[P-15]  c*_applied = {c_app}   (ceil(c* x 5/4), the units guard)")
    print("\nwrote gate5_readout_v3.json")
    return 0


if __name__ == '__main__':
    sys.exit(main())
