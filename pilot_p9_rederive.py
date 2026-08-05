"""ARM-2 PILOT -- THE EXIT RAMP. Re-derive [P-9] with the measured p0 and rule.

Stage 1 returned INCONCLUSIVE, so under the two-stage [P-9] rule registered
before section 3 ran, section 2 is re-derived with a MEASURED p0 -- never an
assumed one -- and the verdict is taken here.

    p_disc <= min(2 * p0_UCL + delta_min, 1)          [P-9] table
    n_min   = z^2 * p_disc / delta_min^2              registered form
    n_min   = exact one-sided McNemar                 exact form

THE [P-20] EXIT-ASYMMETRY RULE IS THE WHOLE POINT OF THIS FILE. The registered
form understates the exact requirement by 8-9% (verified, 0 violations over 173
grid points -- pilot_p9_verification_v1.json). That understatement is
direction-relative, so ONE BAR CANNOT SERVE BOTH EXITS:

  NEGATIVE  needs n_min > max-achievable. A SMALLER bar is harder to exceed, so
            the registered form makes the negative HARDER. Correct as specified
            -- the smallest defensible bar, which is what [P-5] asks for.
  LIVE      needs n_min <= max-achievable. A SMALLER bar is easier to fall
            below, so the registered form would make LIVE EASIER. That would
            certify as adequately powered an experiment the defensible test
            would run underpowered. LIVE therefore takes the EXACT bar.

Each exit is judged by the bar that disfavours it, and each against the ceiling
end that disfavours it too -- NEGATIVE against 346 (item end), LIVE against 149
(cluster end). Disagreements fall into the straddle band, which already exists
to absorb ambiguity, so no interpretive step is needed.

Run:  python pilot_p9_rederive.py
"""
import json
import math
import sys

import gate_artifacts as GA
from pilot_p9_verification import (Z2, DELTA, n_registered, n_exact,
                                   CEIL_CLUSTER, CEIL_ITEM)

P14_RANGE = (0.02, 0.10)
P6 = DELTA                            # 0.05
OUT = 'pilot_verdict_v1.json'


def p_disc_of(p0_ucl, d=DELTA):
    return min(2.0 * p0_ucl + d, 1.0)


def delta_star(p0_ucl, ceiling, lo=1e-4, hi=0.99):
    """The delta at which n_min(delta) == ceiling, with p0_UCL held fixed.

    n_min(d) = z^2 * min(2 p0 + d, 1) / d^2 is strictly decreasing in d over the
    region of interest, so a bisection is well posed. Returns None if the
    ceiling is unreachable across the bracket.
    """
    def f(d):
        return Z2 * min(2.0 * p0_ucl + d, 1.0) / (d * d) - ceiling
    if f(lo) < 0 or f(hi) > 0:
        return None
    for _ in range(200):
        mid = (lo + hi) / 2
        if f(mid) > 0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def main(argv):
    arm2 = json.load(open('pilot_arm2_v1.json', encoding='utf-8'))
    p0 = arm2['p0']
    p0_ucl = arm2['p0_ucl']
    pd = p_disc_of(p0_ucl)

    n_reg = n_registered(pd)
    n_ex = n_exact(pd)

    print('=' * 74)
    print('[P-9] RE-DERIVATION WITH THE MEASURED p0 -- THE EXIT RAMP')
    print('=' * 74)
    print(f'  arm-2 recall@10        p0      = {p0:.4f}')
    print(f'  [P-21] clustered UCL   p0_UCL  = {p0_ucl:.5f}')
    print(f'  [P-9] bound            p_disc <= min(2*p0_UCL + {DELTA}, 1) '
          f'= {pd:.5f}')
    print()
    print(f'  n_min, registered z^2*p_disc/delta^2 = {n_reg:,.1f}   '
          f'(smallest defensible -> NEGATIVE exit)')
    print(f'  n_min, exact one-sided McNemar       = {n_ex:,}   '
          f'(largest defensible -> LIVE exit)')
    print()
    print(f'  section 3.2 max-achievable: {CEIL_CLUSTER} (cluster end) '
          f'.. {CEIL_ITEM} (item end)')
    print()

    negative = n_reg > CEIL_ITEM
    live = n_ex <= CEIL_CLUSTER
    if negative:
        verdict = 'NEGATIVE'
    elif live:
        verdict = 'LIVE'
    else:
        verdict = 'STRADDLE'

    print(f'  [P-20] NEGATIVE test: registered {n_reg:,.1f} > {CEIL_ITEM}? '
          f'{"YES" if negative else "no"}')
    print(f'  [P-20] LIVE test:     exact      {n_ex:,} <= {CEIL_CLUSTER}? '
          f'{"YES" if live else "no"}')
    print()
    print(f'  >>> VERDICT: {verdict}')
    print('=' * 74)

    # ── mandatory break-even report (section 2) ──────────────────────────────
    ds_item = delta_star(p0_ucl, CEIL_ITEM)
    ds_cluster = delta_star(p0_ucl, CEIL_CLUSTER)
    print('\n  break-even delta* (n_min(delta) == max-achievable), '
          'at the measured p0_UCL:')
    for label, ds in (('item end   (346)', ds_item),
                      ('cluster end (149)', ds_cluster)):
        if ds is None:
            print(f'    {label}: unreachable across (0, 0.99] -- the ceiling '
                  f'cannot be met at any delta in range')
        else:
            print(f'    {label}: delta* = {ds:.4f}   '
                  f'signed distance [P-6] - delta* = {P6 - ds:+.4f}')
    in_range = [ds for ds in (ds_item, ds_cluster)
                if ds is not None and P14_RANGE[0] <= ds <= P14_RANGE[1]]
    fragile = bool(in_range)
    print(f'    [P-14] range {P14_RANGE} contains a delta*? '
          f'{"YES -> FRAGILE" if fragile else "no -> not fragile on this channel"}')

    # ── mandatory [P-14] sensitivity table (section 2) ───────────────────────
    # Section 2 requires n_min reported across the declared delta range. With a
    # MEASURED p0 this is the real table; section 2's earlier one was the
    # p0-free stage-1 floor. It is the table that shows WHERE the verdict flips,
    # which is what "fragile" means operationally.
    table = []
    print(f'\n  [P-14] sensitivity, at the measured p0_UCL = {p0_ucl:.5f}:')
    print(f'    {"delta":>6} | {"p_disc":>7} | {"n_min reg":>9} | '
          f'{"n_min exact":>11} | verdict')
    print('    ' + '-' * 56)
    for d in (0.02, 0.03, 0.04, DELTA, 0.06, 0.0617, 0.08, 0.10):
        pdd = p_disc_of(p0_ucl, d)
        nr = Z2 * pdd / (d * d)
        ne = n_exact(pdd, d)
        v = ('NEGATIVE' if nr > CEIL_ITEM
             else 'LIVE' if ne <= CEIL_CLUSTER else 'STRADDLE')
        table.append({'delta': d, 'p_disc': pdd, 'n_min_registered': nr,
                      'n_min_exact': ne, 'verdict': v})
        mark = '  <- [P-6]' if abs(d - DELTA) < 1e-9 else ''
        print(f'    {d:6.4f} | {pdd:7.4f} | {nr:9.1f} | {ne:11d} | {v}{mark}')
    flips = sorted({r['verdict'] for r in table})
    print(f'    verdicts across [P-14]: {flips} -> '
          f'{"FLIPS (fragile)" if len(flips) > 1 else "stable"}')

    doc = {
        'p14_sensitivity': table,
        'verdict': verdict,
        'p0': p0, 'p0_ucl': p0_ucl, 'p_disc_bound': pd,
        'n_min_registered': n_reg, 'n_min_exact': n_ex,
        'ceiling_cluster': CEIL_CLUSTER, 'ceiling_item': CEIL_ITEM,
        'negative_test': negative, 'live_test': live,
        'delta_star_item': ds_item, 'delta_star_cluster': ds_cluster,
        'p6_minus_delta_star_item': (None if ds_item is None else P6 - ds_item),
        'p6_minus_delta_star_cluster': (None if ds_cluster is None
                                        else P6 - ds_cluster),
        'fragile': fragile, 'p14_range': list(P14_RANGE),
        'z_squared': Z2, 'delta_min': DELTA,
        'rule': 'pilot_prereg_v1.md [P-20]: NEGATIVE on the registered bar vs '
                'the item end, LIVE on the exact bar vs the cluster end, '
                'disagreement -> STRADDLE',
    }
    GA.publish_derived(
        OUT, [],
        'Arm-2 pilot re-derivation of [P-9] with the measured p0_UCL, and the '
        'section 3.3 verdict under the [P-20] exit-asymmetry rule.',
        payload_key='pairs', **doc)
    print(f'\nwrote {OUT}')

    if verdict == 'NEGATIVE':
        print('\n  Section 3.3: the frozen population is TOO SMALL to test the '
              'sub-goal at\n  stratum granularity. No bar-lowering, no section 2 '
              're-derivation, no\n  substitute criterion without an entirely fresh '
              'registration. Scope: this\n  retires the SPARSE TAIL-ONLY ADJACENCY '
              "variant's feasibility, NOT Layer 4\n  as such. Arm 3 is not built.")
    elif verdict == 'LIVE':
        print('\n  The gate is LIVE. Before ANY go decision the [P-10] retrofit '
              'guard must\n  run: max-achievable recomputed on the '
              'registration-named strata alone,\n  and the LIVE verdict shown to '
              'survive. Stage 6 (ICC on certified-pair\n  items) is also required '
              'to pin n_eff.')
    else:
        print('\n  STRADDLE: the two bars disagree, or n_min lands inside '
              '[149, 346].\n  Stage 6 is required to pin n_eff via [P-19] before '
              'any verdict is\n  recorded. This may NOT be narrated into either '
              'outcome.')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
