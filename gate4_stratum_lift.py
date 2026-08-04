"""TASK 4 — per-stratum lift on our own edges. Placement, not classification.

Our arm scores 1.167 stratified over 898,566 pairs. Task 4 asks what that
number is made of. Three constraints are registered and in force:

  §A.4  No certified-combo-shaped strong stratum. Excluded by arithmetic:
        certified pairs are 0.036% of the arm, and backing them out moves it
        1.5216 -> 1.5200. If a strong stratum exists it is on another axis.
  §A.7  DISPERSION, over strata holding >=5% of the arm:
          dilution model -> at least one stratum >= 1.5 AND at least one <= 1.3
          uniform model  -> all such strata inside [1.4, 1.6]
        Mutually exclusive; neither rescuable by relabelling. Evaluated
        automatically at the bottom of this output.
  §A.9  Reference points, NOT a scale to invert: certified 2-card 3.993,
        constituent 2.481, our arm 1.167, baseline 1.000. A stratum at 2.5 is
        "as strong as the constituent arm", NOT "encodes a relation as tight
        as constituent pairs" -- three points on populations differing in more
        than tightness cannot support that inference.

Strata are those named in `gates_registration_v1.md` §2, fixed before this ran.
Every one is reported, flattering or not.

THE OVERLAP PROBLEM, and why two views are reported. A pair can carry several
edges of different kinds -- an ETB event edge AND a mana resource edge -- so
"pairs with >=1 edge in S" double-counts across strata and confounds
per-stratum lift. Both views:

  INCLUSIVE  pair has >=1 edge in S. Overlapping; what a model would see if
             the stratum were used as a feature.
  EXCLUSIVE  ALL of the pair's edges fall in S. Disjoint; the clean test of
             whether S carries signal on its own.

EXCLUSIVE is the honest one where they disagree, and it is what the automatic
dispersion verdict uses.

Also folded in: the constituent-multiplicity split, testing §A.9's caveat that
2.481 understates "pairwise interaction without closure" because a constituent
pair may only work through the third card. Multiplicity -- how many distinct
3-card combos a pair appears in -- proxies "this pair is the engine". If lift
rises with it, the caveat is confirmed and we get a value rather than a floor.

Run:  python gate4_stratum_lift.py [--min-decks 20]
"""
import collections
import json
import sys

import corpus_harness as H
import chain_detector as CD
from eval_chain_detector import EVAL_PATH
from gate1_deck_density import CENSUS
from gate2_edge_lift import load_identity

STRATUM_GATE_LIFT = 1.5
STRATUM_GATE_COVER = 0.15          # of the 1,050 certified pairs

#: THE NAMED STRATA, transcribed verbatim from `gates_registration_v1.md` §2.
#:
#: ADDED 2026-08-04, BEFORE the post-coverage evaluation run, and the reason is
#: an integrity hole rather than a tidy-up. `strata_of` enumerates labels from
#: the DATA, so coverage work that introduces a new event silently introduces a
#: new stratum -- and the gate loop below would happily award it a PASS. Steps
#: 3a and 3c(ii) added exactly three such events (ATTACKS, COMBAT_DAMAGE_DEALT,
#: DAMAGE_TAKEN), none of them named when the gate was frozen.
#:
#: Registration §2: "Named strata -- fixed NOW, before task 4, so the claim
#: cannot be retrofitted." A stratum invented by the coverage work it is meant
#: to judge is the definition of a retrofitted claim. Unnamed strata are still
#: REPORTED -- every number stays visible, as §2 requires -- but they are
#: labelled ineligible and cannot produce a PASS.
#:
#: Note `event/TOKEN_CREATED` is absent from the registration's list and is
#: therefore ineligible too, which matches how §A.10 already handled it: quoted
#: as an exploratory finding, explicitly outside the registered models.
#:
#: THE PRINCIPLE THAT LICENSES ADDING THIS MID-RUN, stated correctly because a
#: first attempt stated it too narrowly and the narrow version paralyses.
#:
#:   A guard that IMPLEMENTS FROZEN REGISTERED TEXT is always legitimate, with
#:   disclosure, EVEN WHEN IT CHANGES THE OUTCOME. Otherwise a gate-
#:   implementation bug discovered mid-run could never be fixed, and the
#:   registration would be enforced only when enforcement happened not to
#:   matter.
#:
#:   A guard that ADDS NEW POLICY requires fresh registration regardless of
#:   whether it bites.
#:
#: This one implements §2's named list verbatim, so it is the first kind. That
#: it also happened to be outcome-invariant here made it UNCONTROVERSIAL, not
#: uniquely clean -- and "only clean if nothing changed" must not be carried
#: forward as the rule.
NAMED_STRATA = frozenset({
    # by kind
    'event', 'resource', 'enable',
    # by (kind, event)
    'event/ETB', 'event/DIES', 'event/PUT_INTO_GRAVEYARD',
    'event/LEAVES_BATTLEFIELD', 'event/DAMAGE_DEALT', 'event/DRAW',
    'event/SACRIFICE', 'event/LIFE_GAINED', 'event/DISCARD', 'event/LIFE_LOST',
    'event/PUT_ONTO_BATTLEFIELD', 'resource/MANA', 'enable/UNTAP',
    'enable/FODDER',
    # by entailment
    'event:direct', 'event:entailed',
})
DISPERSION_MIN_SHARE = 0.05        # of our arm
REFERENCE = (('certified 2-card', 3.993), ('constituent', 2.481),
             ('our arm', 1.167), ('baseline', 1.000))


def newcell():
    return {'n': 0, 'co': 0.0, 'exp': 0.0, 'cert': 0}


def add(c, co, exp, cert):
    c['n'] += 1
    c['co'] += co
    c['exp'] += exp
    c['cert'] += cert


def pooled(c):
    return c['co'] / c['exp'] if c['exp'] else float('nan')


def strata_of(edges):
    """(inclusive labels, exclusive label) for one pair's edge list."""
    incl = set()
    for e in edges:
        incl.add(e.kind)
        incl.add(f'{e.kind}/{e.event}')
        if e.kind == CD.EDGE_EVENT:
            incl.add('event:entailed' if e.entailed else 'event:direct')
    fine = {f'{e.kind}/{e.event}' for e in edges}
    kinds = {e.kind for e in edges}
    if len(fine) == 1:
        return incl, next(iter(fine))
    if len(kinds) == 1:
        return incl, next(iter(kinds)) + '/mixed-events'
    return incl, '(mixed kinds)'


def stratified(cells, name, basecells, min_cell=30):
    rs, ws, used, kept = [], [], 0, 0
    for (key, s), c in cells.items():
        if s != name:
            continue
        used += c['n']
        d = basecells.get(key)
        if c['n'] < min_cell or not d or d['n'] < 30 or not d['co']:
            continue
        rs.append(pooled(c) / pooled(d))
        ws.append(c['n'])
        kept += c['n']
    val = (sum(r * w for r, w in zip(rs, ws)) / sum(ws)) if ws else float('nan')
    return val, kept, used


def main(argv):
    min_decks = 20
    for i, a in enumerate(argv):
        if a == '--min-decks':
            min_decks = int(argv[i + 1])

    print("profiling corpus once ...")
    profiles = CD.build_profiles(list(H.cards_with_oracle()))
    ident = load_identity()
    variants = json.load(open(EVAL_PATH, encoding='utf-8'))

    sb2 = {tuple(sorted(set(v['cards']))) for v in variants
           if len(v['cards']) == 2 and len(set(v['cards'])) == 2}
    mult = collections.Counter()
    for v in variants:
        c = sorted(set(v['cards']))
        if len(c) != 3:
            continue
        for i in range(3):
            for j in range(i + 1, 3):
                mult[(c[i], c[j])] += 1
    for p in list(mult):
        if p in sb2:
            del mult[p]

    decks, deck_ci = [], []
    for line in open(CENSUS, encoding='utf-8'):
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
        else:
            ci = 0
            for n in cards:
                ci |= ident.get(n, 0)
        decks.append(cards)
        deck_ci.append(ci)

    freq = collections.Counter()
    for cards in decks:
        freq.update(cards)
    eligible = sorted(n for n, c in freq.items() if c >= min_decks)
    elig_set = set(eligible)
    bits = {n: 0 for n in eligible}
    for i, cards in enumerate(decks):
        b = 1 << i
        for n in cards & elig_set:
            bits[n] |= b
    legal = [0] * 32
    for i, ci in enumerate(deck_ci):
        b = 1 << i
        for m in range(32):
            if ci & m == m:
                legal[m] |= b
    legal_n = [x.bit_count() for x in legal]
    ordered = sorted(eligible, key=lambda n: freq[n])
    decile = {n: min(9, r * 10 // len(ordered)) for r, n in enumerate(ordered)}
    print(f"decks {len(decks):,}; eligible cards {len(eligible):,}")

    # ── one sweep ────────────────────────────────────────────────────────
    print("sweeping every pair, keying by stratum ...")
    inc_tot, exc_tot, mul_tot = (collections.defaultdict(newcell) for _ in range(3))
    inc_cell, exc_cell, mul_cell = (collections.defaultdict(newcell) for _ in range(3))
    base_cell = {}
    base, arm = newcell(), newcell()

    for i, a in enumerate(eligible):
        pa, ba, ma, da = profiles[a], bits[a], ident.get(a, 0), decile[a]
        for b in eligible[i + 1:]:
            m = ma | ident.get(b, 0)
            lg = legal[m]
            nA = (ba & lg).bit_count()
            nB = (bits[b] & lg).bit_count()
            nm = legal_n[m]
            if not nA or not nB or not nm:
                continue
            co = (ba & bits[b] & lg).bit_count()
            exp = nA * nB / nm
            pair = (a, b)
            cert = 1 if pair in sb2 else 0
            edges = CD.detect([pa, profiles[b]])['edges']
            key = (min(da, decile[b]), max(da, decile[b]))

            if edges:
                add(arm, co, exp, cert)
                incl, excl = strata_of(edges)
                for s in incl:
                    add(inc_tot[s], co, exp, cert)
                    add(inc_cell[(key, s)], co, exp, cert)
                add(exc_tot[excl], co, exp, cert)
                add(exc_cell[(key, excl)], co, exp, cert)
            elif not cert and pair not in mult:
                add(base, co, exp, 0)
                if key not in base_cell:
                    base_cell[key] = newcell()
                add(base_cell[key], co, exp, 0)

            if pair in mult:
                k = mult[pair]
                band = ('N=1' if k == 1 else 'N=2-4' if k < 5
                        else 'N=5-9' if k < 10 else 'N>=10')
                add(mul_tot[band], co, exp, 0)
                add(mul_cell[(key, band)], co, exp, 0)

    b0 = pooled(base)
    print(f"\nbaseline (no edge, no certified/constituent label): "
          f"{base['n']:,} pairs, pooled {b0:.3f}")
    print(f"our arm: {arm['n']:,} pairs, pooled {pooled(arm):.3f}, "
          f"certified within it {arm['cert']:,}")

    def table(title, tot, cells, note=''):
        print(f"\n{'='*90}\n{title}\n{'='*90}")
        if note:
            print(f"  {note}")
        print(f"  {'stratum':<26} {'pairs':>10} {'% arm':>7} {'cert':>6} "
              f"{'pooled':>8} {'strat@30':>9} {'cov':>5} {'strat@5':>8}")
        rows = []
        for s, c in sorted(tot.items(), key=lambda kv: -kv[1]['n']):
            v30, k30, u30 = stratified(cells, s, base_cell, 30)
            v5, k5, _ = stratified(cells, s, base_cell, 5)
            share = c['n'] / max(arm['n'], 1)
            rows.append((s, c, share, v30, k30, u30, v5))
            print(f"  {s:<26} {c['n']:>10,} {100*share:>6.1f}% {c['cert']:>6,} "
                  f"{pooled(c):>8.3f} {v30:>9.3f} "
                  f"{100*k30/max(u30,1):>4.0f}% {v5:>8.3f}")
        return rows

    inc_rows = table(
        "TASK 4 -- INCLUSIVE view (pair has >=1 edge in the stratum; OVERLAPPING)",
        inc_tot, inc_cell,
        "Shares sum past 100% by construction -- a pair with an ETB edge and a "
        "mana edge\n  is counted in both. Use for 'what a model would see'.")
    exc_rows = table(
        "TASK 4 -- EXCLUSIVE view (ALL of the pair's edges in one stratum; DISJOINT)",
        exc_tot, exc_cell,
        "Disjoint, so shares sum to 100%. This is the clean test and the one "
        "the\n  dispersion verdict below uses.")

    # ── reference ladder ─────────────────────────────────────────────────
    print(f"\n  Reference points (§A.9 -- comparison, NOT a scale to invert):")
    for n, v in REFERENCE:
        print(f"    {n:<20} {v:.3f}")

    # ── registered dispersion verdict ────────────────────────────────────
    print(f"\n{'='*90}\nREGISTERED DISPERSION TEST (§A.7 / gates_registration_v1.md §3)"
          f"\n{'='*90}")
    big = [(s, v5) for s, c, share, v30, k30, u30, v5 in exc_rows
           if share >= DISPERSION_MIN_SHARE and v5 == v5]
    print(f"  Exclusive strata holding >= {DISPERSION_MIN_SHARE:.0%} of the arm:")
    for s, v in big:
        print(f"    {s:<26} {v:.3f}")
    if not big:
        print("    NONE -- the dispersion test cannot be evaluated. Report as"
              "\n    inconclusive rather than picking a smaller share threshold.")
    else:
        lo, hi = min(v for _, v in big), max(v for _, v in big)
        dilution = hi >= 1.5 and lo <= 1.3
        uniform = all(1.4 <= v <= 1.6 for _, v in big)
        print(f"\n  min {lo:.3f}   max {hi:.3f}")
        print(f"  dilution model (>=1 stratum >=1.5 AND >=1 stratum <=1.3): "
              f"{'MET' if dilution else 'NOT met'}")
        print(f"  uniform model  (all inside [1.4, 1.6]):                   "
              f"{'MET' if uniform else 'NOT met'}")
        if not dilution and not uniform:
            print("  NEITHER registered model matches. That is a real outcome,"
                  "\n  not a measurement failure -- record it as such.")

    # ── stratum-gate ─────────────────────────────────────────────────────
    print(f"\n{'='*90}\nSTRATUM-GATE (gates_registration_v1.md §2)\n{'='*90}")
    need = STRATUM_GATE_COVER * 1050
    print(f"  PASS = >=1 named stratum with stratified lift >= "
          f"{STRATUM_GATE_LIFT} covering >= {need:.0f} certified pairs")
    print(f"  Eligible = NAMED in registration §2. Strata introduced by the "
          f"coverage work\n  this gate judges are reported but cannot pass "
          f"(see NAMED_STRATA).")
    eligible = [r for r in inc_rows if r[0] in NAMED_STRATA]
    unnamed = [r for r in inc_rows if r[0] not in NAMED_STRATA]
    passed = [(s, v5, c['cert']) for s, c, share, v30, k30, u30, v5 in eligible
              if v5 >= STRATUM_GATE_LIFT and c['cert'] >= need]
    if passed:
        for s, v, n in passed:
            print(f"    PASS  {s:<26} lift {v:.3f}, {n} certified pairs")
    else:
        print(f"    NO NAMED STRATUM PASSES.")
        if eligible:
            best_l = max(eligible, key=lambda r: (r[6] if r[6] == r[6] else -1))
            best_c = max(eligible, key=lambda r: r[1]['cert'])
            print(f"    closest on lift    : {best_l[0]} at {best_l[6]:.3f} "
                  f"({best_l[1]['cert']} certified)")
            print(f"    closest on coverage: {best_c[0]} with "
                  f"{best_c[1]['cert']} certified (lift {best_c[6]:.3f})")
    would = [(s, v5, c['cert']) for s, c, share, v30, k30, u30, v5 in unnamed
             if v5 >= STRATUM_GATE_LIFT and c['cert'] >= need]
    if would:
        print(f"\n    !! {len(would)} UNNAMED stratum/strata meet the numbers "
              f"but are INELIGIBLE:")
        for s, v, n in would:
            print(f"       {s:<26} lift {v:.3f}, {n} certified pairs")
        print(f"    Reported, not scored. Passing on a stratum the coverage "
              f"work invented is\n    the retrofit §2 was written to forbid. "
              f"A fresh registration could name it,\n    with all present "
              f"results disclosed as known (§A.10's general rule).")

    # ── constituent multiplicity (§A.9's caveat, measured) ───────────────
    print(f"\n{'='*90}\nCONSTITUENT MULTIPLICITY (§A.9 caveat, now measured)"
          f"\n{'='*90}")
    print(f"  Does lift rise with how many distinct 3-card combos a pair joins?"
          f"\n  If yes, 2.481 understates 'pairwise interaction without closure'.")
    print(f"  {'band':<10} {'pairs':>9} {'pooled':>8} {'strat@30':>9} {'cov':>5}")
    for band in ('N=1', 'N=2-4', 'N=5-9', 'N>=10'):
        c = mul_tot.get(band)
        if not c or not c['n']:
            print(f"  {band:<10} {0:>9}   (none)")
            continue
        v, k, u = stratified(mul_cell, band, base_cell, 30)
        print(f"  {band:<10} {c['n']:>9,} {pooled(c):>8.3f} {v:>9.3f} "
              f"{100*k/max(u,1):>4.0f}%")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
