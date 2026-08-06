"""LEVEL 2 STEP 2 -- the frontier, computed under A23's registered design.

B1's Step 2: fill B2 and compute the frontier, CHECKING THE B0.4
EMPTY-FRONTIER CONDITION FIRST, under the joint worst case, before any
crossing is reported.

WHAT IS REGISTERED AND WHERE (nothing below is chosen in this file):

  A3   ceiling is CLUSTER-DENOMINATED with the 1/ICC cap, not
       item-denominated with DEFF bolted on
  A18  any quantity carried as an interval is consumed EXIT-ASYMMETRICALLY:
       each exit takes the end that DISFAVOURS it
  A21  B0.4 is COMPUTED, never inherited from B0.1, whose inference the
       measured ICC refuted
  A22  the live growth channel is HOLDOUT PRESENCE of the frozen 357, not
       the qualifying-pair count
  A23  C(k), mbar(k) from full-corpus subsampling; bar as a seed-band;
       extrapolation swept, not trusted
  W4   the extrapolation above 1x is swept because the mechanism is
       asymptotically right and locally generous

THE EXTRAPOLATION MODEL, and why it is mechanistic rather than fitted. Each
qualifying pair has a per-deck appearance rate p_i estimated on the full
corpus. Then C(H) = sum_i [1 - (1-p_i)^H] and I(H) = H * sum_i p_i. This
recovers the 208 holdout-absent pairs, which a curve fitted to observed
clusters cannot, and it yields the structural cap directly: pairs with p_i = 0
corpus-wide can NEVER appear, so C_max is the count of pairs that ever
co-occur -- a MEASURED [Q-2], not a declared one.

The model UNDER-predicts at the control point (C 140 vs observed 149), because
independence ignores deck-composition heterogeneity. That is the EMPTY-ward
direction, so every crossing it reports is late rather than early, and the
under-prediction is disclosed rather than corrected.

Run:  python level2_step2_frontier.py
"""
import collections
import json

import gate_artifacts as GA
from pilot_harness import load_split_full

OUT = 'level2_frontier_v1.json'

Z2, DELTA = 6.182557232019766, 0.05
BAR_CONST = Z2 / (DELTA * DELTA)          # 2473.02, valid at DELTA only

#: A14's seed-band on p0_UCL at 1x. A18: EMPTY takes the end that disfavours
#: EMPTY (the LOWEST bar); a named reopening N takes the HIGHEST.
P0UCL_FRIENDLY_TO_REOPENING = 0.05777     # seed 45
P0UCL_REGISTERED = 0.07560                # seed 42, the registered draw

#: [Q-3] elasticity. A13 refuted "steepening"; the replicate-mean top segment
#: is 0.045 and the four-point OLS is 0.190. Swept, per A23.
S_SLOW, S_FAST = 0.045, 0.190

#: Step 1's ICC interval, consumed exit-asymmetrically per A18.
ICC_LOW, ICC_HIGH = 0.103418, 0.236627
ICC_PRIMARY = 0.19740633510207162

H_1X = 916


def pair_rates():
    qual = [tuple(sorted(p)) for p in
            GA.load_derived('gate6_eligibility_v1.json')['pairs']]
    train, hold = load_split_full()
    full = train + hold
    cnt = collections.Counter()
    for d in full:
        cards = set(d['cards'])
        for a, b in qual:
            if a in cards and b in cards:
                cnt[(a, b)] += 1
    return [cnt[q] / len(full) for q in qual], len(full), len(qual)


#: [Q-7].6's eligibility exclusions, measured at 1x: the scored set is
#: 324 items / 136 clusters of 346 / 149. The ceiling must be denominated in
#: the units actually SCORED, not the units the incidence construction
#: produces -- that is F1's rule ("intersect the ceiling with scoreability")
#: applied to the frontier rather than only to the Level-1 ceiling.
#:
#: DIRECTION: the [P-16] pool grows with the corpus, so exclusions SHRINK at
#: scale and a constant haircut over-corrects. That is the EMPTY-ward
#: direction, which is the correct error for a figure a collection budget
#: anchors on. Disclosed rather than modelled away.
EXCL_ITEMS, EXCL_CLUSTERS = 324 / 346, 136 / 149


def ceiling(H, rates, icc, haircut=True):
    C = sum(1.0 - (1.0 - x) ** H for x in rates)
    I = H * sum(rates)
    if haircut:
        C, I = C * EXCL_CLUSTERS, I * EXCL_ITEMS
    if C <= 0:
        return 0.0, 0.0, 0.0, 0.0
    mbar = I / C
    return C, I, mbar, C * mbar / (1.0 + (mbar - 1.0) * icc)


def bar(k, p0ucl_1x, s):
    p0ucl = p0ucl_1x * (k ** s)
    return BAR_CONST * min(2.0 * p0ucl + DELTA, 1.0)


def crossing(rates, icc, p0ucl_1x, s, kmax=4096):
    """Smallest corpus multiplier k at which ceiling >= bar, or None."""
    k = 1.0
    while k <= kmax:
        _, _, _, ne = ceiling(int(H_1X * k), rates, icc)
        if ne >= bar(k, p0ucl_1x, s):
            lo, hi = k / 2.0, k
            for _ in range(60):
                mid = (lo + hi) / 2.0
                _, _, _, n = ceiling(int(H_1X * mid), rates, icc)
                if n >= bar(mid, p0ucl_1x, s):
                    hi = mid
                else:
                    lo = mid
            return hi
        k *= 1.05
    return None


def main():
    rates, n_full, n_qual = pair_rates()
    ever = sum(1 for x in rates if x > 0)
    print(f'frozen qualifying pairs {n_qual}; rates estimated on {n_full:,} decks')
    print(f'[Q-2] MEASURED: {n_qual - ever} pairs never co-occur corpus-wide, '
          f'so C_max = {ever}')
    print(f'  asymptotic ceiling = C_max/ICC = {ever}/{ICC_PRIMARY:.4f} = '
          f'{ever/ICC_PRIMARY:.0f}\n')

    C, I, mb, ne = ceiling(H_1X, rates, ICC_PRIMARY)
    print(f'control at H={H_1X}: predicted C {C:.0f} I {I:.0f} n_eff {ne:.0f}'
          f'  vs observed 149 / 346 / 274 -- UNDER-predicts, the EMPTY-ward '
          f'direction\n')

    # ---- B0.4 FIRST, per frozen B1 ---------------------------------------
    # EMPTY must hold under conditions most favourable to a crossing:
    # lowest bar, slowest p0 growth, most generous ceiling (lowest ICC).
    k_easy = crossing(rates, ICC_LOW, P0UCL_FRIENDLY_TO_REOPENING, S_SLOW)
    print('=' * 74)
    print('B0.4 EMPTY-FRONTIER CHECK -- computed, not inherited (A21)')
    print('=' * 74)
    print('  Conditions most favourable to a crossing (A18: EMPTY takes the')
    print('  end that disfavours EMPTY):')
    print(f'    bar at 1x   {bar(1, P0UCL_FRIENDLY_TO_REOPENING, S_SLOW):.1f} '
          f'(seed-45 p0_UCL {P0UCL_FRIENDLY_TO_REOPENING})')
    print(f'    p0 growth   k^{S_SLOW} (A13 replicate-mean segment)')
    print(f'    ICC         {ICC_LOW} (most generous ceiling)')
    if k_easy is None:
        print('\n  RESULT: no crossing at any corpus size -> EMPTY-FRONTIER')
    else:
        print(f'\n  RESULT: crossing at k = {k_easy:.2f}x '
              f'({int(4580*k_easy):,} decks) -> **EMPTY-FRONTIER IS REFUTED**')

    # ---- the reopening condition, least favourable end --------------------
    k_hard = crossing(rates, ICC_HIGH, P0UCL_REGISTERED, S_FAST)
    print('\n' + '=' * 74)
    print('REOPENING CONDITION -- must clear the end that DISFAVOURS it (A18)')
    print('=' * 74)
    print(f'    bar at 1x   {bar(1, P0UCL_REGISTERED, S_FAST):.1f} '
          f'(registered seed-42 p0_UCL {P0UCL_REGISTERED})')
    print(f'    p0 growth   k^{S_FAST} (the four-point OLS, faster)')
    print(f'    ICC         {ICC_HIGH} (least generous ceiling)')
    if k_hard is None:
        print('\n  RESULT: no crossing -> the conservative end gives NO reopening N')
    else:
        print(f'\n  RESULT: crossing at k = {k_hard:.2f}x '
              f'({int(4580*k_hard):,} decks)')

    # ---- the full sweep ---------------------------------------------------
    print('\n' + '=' * 74)
    print('SWEEP -- corpus multiplier at crossing (W4: extrapolation swept)')
    print('=' * 74)
    print(f'{"ICC":>9} {"p0_UCL@1x":>10} {"s":>6} {"k*":>8} {"decks":>10}')
    sweep = []
    for icc, ilab in ((ICC_LOW, 'low'), (ICC_PRIMARY, 'primary'), (ICC_HIGH, 'high')):
        for p0u in (P0UCL_FRIENDLY_TO_REOPENING, P0UCL_REGISTERED):
            for s in (S_SLOW, S_FAST):
                k = crossing(rates, icc, p0u, s)
                sweep.append({'icc': icc, 'icc_label': ilab, 'p0_ucl_1x': p0u,
                              's': s, 'k_star': k,
                              'decks': int(4580 * k) if k else None})
                print(f'{icc:9.4f} {p0u:10.5f} {s:6.3f} '
                      f'{(f"{k:.2f}x" if k else "none"):>8} '
                      f'{(f"{int(4580*k):,}" if k else "-"):>10}')
    ks = [r['k_star'] for r in sweep if r['k_star']]
    verdict = ('EMPTY-FRONTIER' if k_easy is None else
               'REOPENING-CONDITION' if len(ks) == len(sweep) else
               'FRAGILE-FRONTIER')
    print('\n' + '=' * 74)
    print(f'B3 TERMINAL STATE: {verdict}')
    if verdict == 'REOPENING-CONDITION':
        print(f'  The question becomes testable at approximately '
              f'{min(ks):.1f}x-{max(ks):.1f}x the current corpus')
        print(f'  ({int(4580*min(ks)):,}-{int(4580*max(ks)):,} decks), every '
              f'sweep cell crossing.')
    elif verdict == 'FRAGILE-FRONTIER':
        print('  A crossing exists but not in every sweep cell -- per B3 a '
              'fragile\n  frontier may not anchor a collection budget on its own.')
    print('=' * 74)

    GA.publish_derived(
        OUT, [[r['icc_label'], r['p0_ucl_1x'], r['s'], r['k_star']] for r in sweep],
        'Level 2 Step 2 frontier under A23. B0.4 checked first and COMPUTED '
        'per A21, never inherited from B0.1. Intervals consumed '
        'exit-asymmetrically per A18. Ceiling extrapolated mechanistically '
        'from measured per-pair appearance rates; the model under-predicts at '
        'the control point, which is the EMPTY-ward direction.',
        payload_key='claims',
        verdict=verdict,
        q2_measured_cap=ever, q2_never_cooccur=n_qual - ever,
        asymptotic_ceiling=ever / ICC_PRIMARY,
        control_predicted={'C': C, 'I': I, 'n_eff': ne},
        control_observed={'C': 149, 'I': 346, 'n_eff': 274},
        empty_frontier_refuted=k_easy is not None,
        k_easy=k_easy, k_hard=k_hard, sweep=sweep,
        k_range=[min(ks), max(ks)] if ks else None,
        decks_range=[int(4580 * min(ks)), int(4580 * max(ks))] if ks else None,
        icc_extrapolation_caveat='ICC measured at mbar 2.38; behaviour at the '
                                 'far larger mbar a grown corpus implies is '
                                 'UNMEASURED (A21 caveat)')
    print(f'\nwrote {OUT}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
