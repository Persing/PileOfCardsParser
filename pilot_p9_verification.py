"""[P-9] VERIFICATION -- section 4 item 2, the outstanding independent check.

The registration derives its whole stage-1 decision from

    n_min >= z^2 / delta_min = 6.182557 / 0.05 = 124,  FOR EVERY p0

citing "note 2's algebra plus note 5's validity floor". This script checks that
claim three ways and archives the enumeration, because section 4 item 2 records
the check as outstanding and the section 3 verdict rests on it.

WHAT IT FINDS, stated so the reader does not have to run it:

1. THE DERIVATION DOES NOT YIELD ITS OWN CONCLUSION. Note 2 writes
   pi = 1/2 + delta/(2 p_disc) and m ~ z^2 pi(1-pi)/(pi-1/2)^2. Substituting its
   own expressions -- pi(1-pi) = (p^2-d^2)/(4p^2), (pi-1/2)^2 = d^2/(4p^2) --
   gives m = z^2 (p^2-d^2)/d^2 and therefore

       n = m/p = z^2 (p_disc - d^2/p_disc) / d^2

   NOT z^2 p_disc/d^2. The dropped term -d^2/p_disc is exactly what vanishes the
   bound: at the validity floor p_disc = d this form returns n = 0, and its
   infimum over p_disc in [d,1] is 0. The stated derivation yields no bound.

2. WHERE THE FLOOR ACTUALLY LANDS IS MODEL-DEPENDENT. Connor (1987), the
   standard analytic McNemar sizing, bottoms at 121.5 -- BELOW 124, so under the
   standard formula the registered floor is not a valid lower bound. The exact
   conditional test (sign test on the discordant pairs) bottoms at 134, ABOVE
   124. Only the exact test rescues the registered floor. Both normal
   approximations break down at pi -> 1, which is precisely where the floor is
   evaluated.

3. THE VERDICT IS UNAFFECTED. Stage 1 establishes a NEGATIVE only when
   max-achievable < floor. Max-achievable was 149-346; 149 exceeds all three
   candidate floors (0 / 121.5 / 134). INCONCLUSIVE stands under every model.
   The error could only ever suppress a negative, never manufacture one.

4. THE REGISTERED FORMULA IS A LOWER ENVELOPE of the exact requirement --
   verified pointwise over the grid, 8-9% below in the region that matters. That
   is what makes it the "smallest defensible bar" [P-5] asks for on the NEGATIVE
   exit, and what makes it the WRONG bar on the LIVE exit ([P-20]).

Run:  python pilot_p9_verification.py
"""
import json
import math

import numpy as np
from scipy import stats

# section 2 as registered
Z_A = 1.6448536269514722          # z_.95, one-sided per [P-7]/[P-5]
Z_B = 0.8416212335729143          # z_.80 per [P-8]
Z2 = (Z_A + Z_B) ** 2             # 6.182557
DELTA = 0.05                      # [P-6]
ALPHA, POWER = 0.05, 0.80

# section 3 as computed (gate6_eligibility_v1.json)
CEIL_CLUSTER, CEIL_ITEM = 149, 346


def n_registered(p, d=DELTA):
    """The registered form: n ~ z^2 * p_disc / delta^2."""
    return Z2 * p / (d * d)


def n_note2_carried(p, d=DELTA):
    """Note 2's OWN expressions, carried through instead of truncated."""
    return Z2 * (p * p - d * d) / (d * d * p)


def n_connor(p, d=DELTA):
    """Connor (1987), one-sided -- the standard analytic McNemar sizing."""
    if p < d:
        return math.inf
    return (Z_A * math.sqrt(p) + Z_B * math.sqrt(p - d * d)) ** 2 / (d * d)


def exact_power(n, p, d=DELTA, alpha=ALPHA):
    """Exact one-sided McNemar: condition on the discordant count, sign-test it."""
    pi = min(0.5 + d / (2 * p), 1.0)
    hi = int(stats.binom.ppf(1 - 1e-13, n, p)) + 2
    m = np.arange(1, hi + 1)
    pm = stats.binom.pmf(m, n, p)
    keep = pm > 1e-16
    m, pm = m[keep], pm[keep]
    crit = stats.binom.isf(alpha, m, 0.5) + 1      # smallest rejectable count
    ok = crit <= m
    return float(np.sum(pm[ok] * stats.binom.sf(crit[ok] - 1, m[ok], pi)))


def n_exact(p, d=DELTA):
    lo, hi = 1, 40000
    if exact_power(hi, p, d) < POWER:
        return math.inf
    while lo < hi:
        mid = (lo + hi) // 2
        if exact_power(mid, p, d) >= POWER:
            hi = mid
        else:
            lo = mid + 1
    return lo


def p0_boundary(fn, target):
    """Smallest p0_UCL at which fn(p_disc(p0)) exceeds target."""
    lo, hi = 0.0, 0.5
    for _ in range(200):
        mid = (lo + hi) / 2
        if fn(min(2 * mid + DELTA, 1.0)) > target:
            hi = mid
        else:
            lo = mid
    return hi


def main():
    print(f"z^2 = {Z2:.6f}  (registration states 6.182557)")
    print(f"registered stage-1 floor = ceil(z^2/delta) = {math.ceil(Z2/DELTA)}\n")

    rows = []
    print(f"{'p_disc':>7} | {'registered':>10} | {'Connor':>8} | "
          f"{'note2 carried':>13} | {'EXACT':>7}")
    print("-" * 58)
    for p in (0.050, 0.0555, 0.060, 0.070, 0.080, 0.100, 0.140,
              0.200, 0.300, 0.500, 1.000):
        r = {'p_disc': p, 'registered': n_registered(p), 'connor': n_connor(p),
             'note2_carried': n_note2_carried(p), 'exact': n_exact(p)}
        rows.append(r)
        print(f"{p:7.4f} | {r['registered']:10.1f} | {r['connor']:8.1f} | "
              f"{r['note2_carried']:13.1f} | {r['exact']:7d}")

    grid = np.concatenate([np.linspace(DELTA, 0.09, 81),
                           np.linspace(0.09, 1.0, 92)])
    ex = [(float(p), n_exact(float(p))) for p in grid]
    p_at_min, exact_min = min(ex, key=lambda t: t[1])
    minima = {
        'registered': min(n_registered(float(p)) for p in grid),
        'connor': min(n_connor(float(p)) for p in grid),
        'note2_carried': min(n_note2_carried(float(p)) for p in grid),
        'exact': exact_min,
    }
    print("\nminima over p_disc in [delta, 1]:")
    for k, v in minima.items():
        verdict = 'floor 124 VALID' if v >= 124 else 'floor 124 NOT valid'
        print(f"  {k:15s} {v:9.2f}   {verdict}")

    violations = [(p, n) for p, n in ex if n_registered(p) > n]
    print(f"\nregistered form as a LOWER ENVELOPE of exact: "
          f"{len(violations)} violations over {len(ex)} grid points -> "
          f"{'HOLDS' if not violations else 'FAILS'}")

    neg = p0_boundary(n_registered, CEIL_ITEM)
    live = p0_boundary(n_exact, CEIL_CLUSTER)
    print("\n[P-20] exit boundaries:")
    print(f"  NEGATIVE (registered bar > {CEIL_ITEM}) fires at p0_UCL >  {neg:.5f}")
    print(f"  LIVE     (exact bar     <= {CEIL_CLUSTER}) fires at p0_UCL <= {live:.5f}")
    print(f"  straddle band: {live:.5f} < p0_UCL <= {neg:.5f}")

    doc = {
        'purpose': 'section 4 item 2 -- independent check of the [P-9] paired derivation',
        'z_squared': Z2, 'delta_min': DELTA, 'alpha_one_sided': ALPHA,
        'power': POWER, 'registered_floor': math.ceil(Z2 / DELTA),
        'table': rows,
        'minima': minima,
        'exact_min_at_p_disc': p_at_min,
        'lower_envelope_violations': len(violations),
        'grid_points': len(ex),
        'ceiling_cluster': CEIL_CLUSTER, 'ceiling_item': CEIL_ITEM,
        'negative_boundary_p0_ucl': neg,
        'live_boundary_p0_ucl': live,
        'findings': [
            "note 2's own algebra carried through gives n = z^2(p-d^2/p)/d^2, "
            "which is 0 at the validity floor; the stated derivation yields no bound",
            "Connor (1987) bottoms at 121.5, below the registered floor of 124",
            "the exact conditional test bottoms at 134, above it -- only the exact "
            "test rescues the registered floor",
            "section 3's INCONCLUSIVE stands under all three models, since "
            "max-achievable 149 exceeds every candidate floor",
            "the registered form is a lower envelope of the exact requirement, "
            "which is why [P-20] uses it for the NEGATIVE exit and not the LIVE exit",
        ],
    }
    with open('pilot_p9_verification_v1.json', 'w', encoding='utf-8', newline='\n') as f:
        json.dump(doc, f, indent=1, sort_keys=True)
        f.write('\n')
    print("\nwrote pilot_p9_verification_v1.json")


if __name__ == '__main__':
    main()
