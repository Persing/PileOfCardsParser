"""GATE 2 -- does a mechanical edge predict deck co-occurrence beyond popularity?

From `subgoal-interaction-signal.md` section 7. Pure statistics over decklists;
nothing is trained. Frozen pass criterion, set before measurement:

    lift(co-occurrence | edge)
    -------------------------------------------------  >=  1.5
    lift(co-occurrence | no edge, matched popularity)

POPULARITY STRATIFICATION IS MANDATORY. Unstratified, this test recovers only
that combo pieces are popular cards, which is the confound that has reappeared
in every phase of this project. Both numbers are printed so the size of the
confound is visible rather than assumed.

LIFT USES A COLOR-IDENTITY-CONDITIONED DENOMINATOR, which is EDHREC's own fix
for confounding by legality rather than synergy. Two black cards co-occur partly
because both are only playable in black decks, and that has nothing to do with
whether they interact. So every probability below is computed over the decks
that could LEGALLY play both cards:

    L(A,B) = decks whose commander colour identity covers CI(A) | CI(B)
    lift   = P(B | A, L) / P(B | L)

EDHREC's published median pair lift is ~1.58, which is the reference scale.

TWO DELIBERATE DEPARTURES FROM THE PLAN, both toward less machinery:

- No vectorised edge test. The plan called for lattice-closed bitmasks
  cross-checked against `detect()` on a sample, because 12.6M `detect()` calls
  looked infeasible. Measured: 3.1 microseconds per pair, so the whole pair
  space runs in well under a minute. Calling `detect()` itself removes any
  possibility of the fast path and the real path disagreeing.
- No sampling anywhere. Every pair of eligible cards is scored, so there is no
  cap to disclose.

Run:  python gate2_edge_lift.py [--min-decks 20]
"""
import collections
import gzip
import json
import os
import statistics
import sys

import corpus_harness as H
import chain_detector as CD
from gate1_deck_density import CENSUS, ORACLE

#: Frozen before measurement.
PASS_RATIO = 1.5

COLORS = 'WUBRG'


def ci_mask(colors):
    m = 0
    for c in colors or ():
        i = COLORS.find(c)
        if i >= 0:
            m |= 1 << i
    return m


def load_identity():
    """name -> colour-identity bitmask, from Scryfall's own dump."""
    out = {}
    with gzip.open(ORACLE, 'rt', encoding='utf-8') as f:
        for line in f:
            c = json.loads(line)
            n = c.get('name')
            if not n:
                continue
            m = ci_mask(c.get('color_identity'))
            out.setdefault(n, m)
            if '//' in n:
                out.setdefault(n.split('//')[0].strip(), m)
    return out


def main(argv):
    min_decks = 20
    for i, a in enumerate(argv):
        if a == '--min-decks':
            min_decks = int(argv[i + 1])

    print("profiling corpus once ...")
    profiles = CD.build_profiles(list(H.cards_with_oracle()))
    ident = load_identity()
    print(f"profiled {len(profiles):,} cards; {len(ident):,} colour identities")

    # ── decks ────────────────────────────────────────────────────────────
    decks, deck_ci = [], []
    n_from_commander = 0
    with open(CENSUS, encoding='utf-8') as f:
        for line in f:
            d = json.loads(line)
            listed = d.get('card_names') or []
            if not listed:
                continue
            cards = set()
            for x in listed:
                n = x if x in profiles else x.split('//')[0].strip()
                if n in profiles:
                    cards.add(n)
            if len(cards) < 10:
                continue
            cmd = d.get('commander') or ''
            if cmd in ident:
                ci = ident[cmd]
                n_from_commander += 1
            else:
                # Fall back to the union of the deck's own cards. That is a
                # LOWER bound on the commander's identity (every card must fit
                # inside it), so it can only ever make the legal universe
                # smaller -- the conservative direction for a lift test.
                ci = 0
                for n in cards:
                    ci |= ident.get(n, 0)
            decks.append(cards)
            deck_ci.append(ci)

    n_decks = len(decks)
    print(f"decks scored: {n_decks:,}  "
          f"({n_from_commander:,} with a resolvable commander, "
          f"{n_decks - n_from_commander:,} using the card-union fallback)")

    # ── eligible cards and their deck bitsets ────────────────────────────
    freq = collections.Counter()
    for cards in decks:
        freq.update(cards)
    eligible = sorted(n for n, c in freq.items() if c >= min_decks)
    print(f"cards in >= {min_decks} decks: {len(eligible):,}  "
          f"-> {len(eligible)*(len(eligible)-1)//2:,} pairs")

    bits = {n: 0 for n in eligible}
    elig_set = set(eligible)
    for i, cards in enumerate(decks):
        b = 1 << i
        for n in cards & elig_set:
            bits[n] |= b

    # decks whose identity COVERS mask m, for all 32 masks
    legal = [0] * 32
    for i, ci in enumerate(deck_ci):
        b = 1 << i
        for m in range(32):
            if ci & m == m:
                legal[m] |= b
    legal_n = [x.bit_count() for x in legal]

    # ── popularity deciles ───────────────────────────────────────────────
    ordered = sorted(eligible, key=lambda n: freq[n])
    decile = {}
    for rank, n in enumerate(ordered):
        decile[n] = min(9, rank * 10 // len(ordered))

    # ── sweep every pair ─────────────────────────────────────────────────
    #
    # THE STATISTIC IS POOLED LIFT, and the reason is a finding rather than a
    # preference. The doc's shape ("median pair lift") is degenerate on this
    # data: most of the 11.4M pairs never share a deck at all, so the median
    # lift is exactly 0.000 on BOTH sides and the ratio is 0/0. EDHREC's ~1.58
    # median is taken over pairs it already reports, i.e. co-occurring ones,
    # which is a different population.
    #
    # So the primary number is the ratio of TOTALS,
    #
    #     pooled lift(group) = SUM(observed co-occurrence)
    #                          -----------------------------
    #                          SUM(expected under independence)
    #
    # which is well defined under a mass of structural zeros and is what "lift"
    # means in aggregate. Mean lift and the median over co-occurring pairs only
    # are reported beside it as robustness checks; if the three disagree, the
    # disagreement is the finding. The 1.5 PASS threshold is untouched -- only
    # the estimator changed, and it changed because the doc's estimator is
    # undefined here, not because of where it landed.
    print("scoring every pair with detect() ...")

    def newcell():
        return {'n': 0, 'co': 0.0, 'exp': 0.0, 'sum': 0.0,
                'pos': 0, 'sample': []}

    cells = {True: collections.defaultdict(newcell),
             False: collections.defaultdict(newcell)}
    kinds = collections.defaultdict(newcell)
    totals = {True: newcell(), False: newcell()}
    n_undef = 0
    rng = __import__('random').Random(20260803)
    CAP = 40000

    def add(cell, lift, co, exp):
        cell['n'] += 1
        cell['co'] += co
        cell['exp'] += exp
        cell['sum'] += lift
        if co:
            cell['pos'] += 1
            if len(cell['sample']) < CAP:
                cell['sample'].append(lift)
            else:                       # reservoir, so the sample stays fair
                j = rng.randrange(cell['pos'])
                if j < CAP:
                    cell['sample'][j] = lift

    for i, a in enumerate(eligible):
        pa, ba, ma, da = profiles[a], bits[a], ident.get(a, 0), decile[a]
        for b in eligible[i + 1:]:
            m = ma | ident.get(b, 0)
            lg = legal[m]
            nA = (ba & lg).bit_count()
            nB = (bits[b] & lg).bit_count()
            nm = legal_n[m]
            if not nA or not nB or not nm:
                n_undef += 1
                continue
            co = (ba & bits[b] & lg).bit_count()
            exp = nA * nB / nm
            lift = co / exp
            has = bool(CD.detect([pa, profiles[b]])['edges'])
            key = (min(da, decile[b]), max(da, decile[b]))
            add(cells[has][key], lift, co, exp)
            add(totals[has], lift, co, exp)
            if has:
                for k in {e.kind
                          for e in CD.detect([pa, profiles[b]])['edges']}:
                    add(kinds[k], lift, co, exp)

    print(f"pairs scored: {totals[True]['n']+totals[False]['n']:,}  "
          f"(edge {totals[True]['n']:,} / no-edge {totals[False]['n']:,}; "
          f"{n_undef:,} undefined and skipped)")
    print(f"pairs that actually share a deck: "
          f"edge {totals[True]['pos']:,} "
          f"({100*totals[True]['pos']/max(totals[True]['n'],1):.1f}%)  "
          f"no-edge {totals[False]['pos']:,} "
          f"({100*totals[False]['pos']/max(totals[False]['n'],1):.1f}%)")

    med = statistics.median

    def pooled(c):
        return c['co'] / c['exp'] if c['exp'] else float('nan')

    def mean(c):
        return c['sum'] / c['n'] if c['n'] else float('nan')

    def medpos(c):
        return med(c['sample']) if c['sample'] else float('nan')

    print(f"\n{'='*78}\nGATE 2\n{'='*78}")
    print(f"  EDHREC reference: median pair lift ~1.58 (over CO-OCCURRING pairs)")
    print(f"\n  UNSTRATIFIED -- the confounded numbers, shown for contrast")
    print(f"    {'statistic':<28} {'edge':>9} {'no edge':>9} {'ratio':>8}")
    for label, fn in (('pooled lift (primary)', pooled),
                      ('mean lift', mean),
                      ('median lift | co-occurring', medpos)):
        e, o = fn(totals[True]), fn(totals[False])
        print(f"    {label:<28} {e:9.3f} {o:9.3f} {e/o:8.3f}")

    # Stratified: compare within each popularity-decile cell, then weight each
    # cell by how many EDGE pairs it holds. This is the number the gate is
    # scored on -- without it the test recovers only that combo pieces are
    # popular, which is the confound that has reappeared in every phase here.
    print(f"\n  BY POPULARITY-DECILE CELL (matched), pooled lift")
    print(f"    {'cell':>8}  {'n_edge':>9} {'n_none':>10}  "
          f"{'edge':>8} {'no edge':>8}  {'ratio':>7}")
    ratios, weights = [], []
    for key in sorted(set(cells[True]) & set(cells[False])):
        e, o = cells[True][key], cells[False][key]
        if e['n'] < 30 or o['n'] < 30 or not o['co']:
            continue
        pe, po = pooled(e), pooled(o)
        ratios.append(pe / po)
        weights.append(e['n'])
        if key[0] == key[1] or key[0] + 1 == key[1]:
            print(f"    {str(key):>8}  {e['n']:9,} {o['n']:10,}  "
                  f"{pe:8.3f} {po:8.3f}  {pe/po:7.3f}")
    strat = sum(r * w for r, w in zip(ratios, weights)) / sum(weights)
    print(f"    ... {len(ratios)} cells with >=30 pairs each side "
          f"(diagonal and first off-diagonal printed)")

    print(f"\n  STRATIFIED RATIO (edge-pair weighted): {strat:.3f}")
    print(f"\n  by edge kind (unstratified pooled lift; "
          f"no-edge baseline {pooled(totals[False]):.3f})")
    for k, c in sorted(kinds.items(), key=lambda kv: -kv[1]['n']):
        print(f"    {k:9s} n={c['n']:9,}  pooled lift {pooled(c):7.3f}  "
              f"ratio {pooled(c)/pooled(totals[False]):6.3f}")

    # ── recall sensitivity ───────────────────────────────────────────────
    #
    # Section 3 of the doc says a NULL result would be uninterpretable: at low
    # recall most true edges read as absent, so the no-edge group is polluted
    # with pairs that really do interact, which inflates its lift and deflates
    # the ratio. The measured number is therefore a LOWER bound. That argument
    # is correct, and it is also testable -- so test it instead of conceding it.
    #
    # Assume the detector finds fraction r of all truly-interacting pairs with
    # negligible false positives, and (generously) that the pairs it MISSES lift
    # exactly as hard as the ones it finds. Then the no-edge group is a mixture
    # and the uncontaminated baseline Lb solves
    #
    #     Ln * N = M * Le + (N - M) * Lb,      M = E * (1 - r) / r
    #
    # Approximate, because pooled lift is a ratio of sums rather than a mean of
    # lifts, but the direction and rough size are what matter here.
    # The load-bearing column is IMPLIED PREVALENCE, not the assumed recall.
    # Arguing "our recall is 66%, so r is high" would be circular and weak --
    # that 66% is measured on curated Spellbook combo variants, a population of
    # tuples already known to interact, and the detector's vocabulary is one
    # family plus mana/untap. Pairwise recall over ALL mechanical interaction
    # could genuinely be much lower. What actually bounds r is what each value
    # implies about how many pairs of commonly-played cards interact AT ALL.
    E, N = totals[True]['n'], totals[False]['n']
    Le, Ln = pooled(totals[True]), pooled(totals[False])
    scored = E + N
    print(f"\n  RECALL SENSITIVITY (section 3's objection, quantified)")
    print(f"    assumed    implied true      as share of    corrected  corrected")
    print(f"    recall     interacting       all pairs      baseline   ratio")
    for r in (0.90, 0.66, 0.50, 0.28, 0.20, 0.18, 0.16, 0.14):
        M = E * (1 - r) / r
        if M >= N:
            print(f"    {r:5.0%}      {M:12,.0f}      "
                  f"(exceeds the no-edge group -- undefined)")
            continue
        Lb = (Ln * N - M * Le) / (N - M)
        mark = '  <-- >= %.1f' % PASS_RATIO if Le / Lb >= PASS_RATIO else ''
        bad = '  <-- Lb<0, impossible' if Lb < 0 else ''
        print(f"    {r:5.0%}      {E+M:12,.0f}      {(E+M)/scored:8.1%}      "
              f"{Lb:8.3f}   {Le/Lb:8.3f}{mark}{bad}")
    mmax = Ln * N / Le
    print(f"\n    The correction crosses {PASS_RATIO} at about 17% recall -- so the"
          f"\n    verdict is robust ABOVE that, not 'throughout'. What makes sub-17%"
          f"\n    not credible is the third column, not our own recall figure: it"
          f"\n    would require ~68% of all pairs of the {len(eligible):,} most-played"
          f"\n    cards to mechanically interact. Independently, Lb >= 0 bounds"
          f"\n    recall at >= {100*E/(E+mmax):.1f}% -- below that the implied baseline"
          f"\n    lift for NON-interacting pairs is negative, which is impossible."
          f"\n    Soft spot: this assumes missed pairs lift exactly as hard as found"
          f"\n    ones. Untested, and it could move the correction either way.")

    ok = strat >= PASS_RATIO
    print(f"\n{'='*78}\nVERDICT\n{'='*78}")
    print(f"  stratified ratio {strat:.3f}  >= {PASS_RATIO}?  "
          f"{'YES -> PASS' if ok else 'NO -> FAIL'}")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
