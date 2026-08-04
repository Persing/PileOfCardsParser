"""TASK 2a — is it INTERACTION that lifts co-occurrence, or CLOSED LOOPS?

§A.6 carries the sharpest caveat on the positive result: Commander Spellbook
catalogues closed infinite loops, which is a much narrower and more
deliberately assembled relation than "these two cards mechanically interact".
So 3.99 may be an upper bound that no broader edge relation could reach even at
full coverage. Untested — until now testable with data already in hand.

The 40,046 THREE-card variants yield **47,780 distinct constituent pairs**, of
which **47,388 are not themselves two-card combos**. Each is certified by
Spellbook to co-participate in a real interaction *without* being a complete
loop on its own — precisely the intermediate population between "certified
combo" and "our edge". Same machinery, same stratification, same baseline.

REGISTERED BEFORE THE RUN, so the result cannot be narrated after the fact:

  constituent lift ~= certified (roughly 3.5-4.0)
      The closed-loop relation is NOT what carries the signal. Interaction
      knowledge is broader than Spellbook's catalogue, §A.6's upper-bound
      caveat weakens sharply, and 3.99 stops looking like a ceiling.

  constituent lift ~= our arm (roughly 1.1-1.5)
      Closed loops ARE special. §A.6 is confirmed, and the realistic ceiling
      for a broad "these cards interact" relation is far below 3.99. This is
      the bearish outcome and it would materially reprice Layer 4.

  in between (roughly 1.5-3.5)
      A gradient: signal degrades as the relation loosens. Implies the useful
      target is not "more edges" but "edges nearer the closed-loop end", which
      is a different coverage brief than task 3 currently assumes.

POPULATION DISCIPLINE (§A.5, and the fixed-population rule in
`gates_registration_v1.md` §1). Every number here is on a NEW population and
is labelled as such. **It does not touch the registered r-gate**, which is
frozen on the 1,050 two-card certified pairs. If this probe motivates a gate on
the constituent population, that is a NEW registration with its own number,
never an amendment to the existing one.

The four labels below are made mutually exclusive so the baseline is clean:
a pair is `sb2` (two-card certified), or `cons` (constituent, not itself a
two-card combo), or neither. `ours` is orthogonal and crossed with all of them.

Run:  python gate2a_constituent_probe.py [--min-decks 20]
"""
import collections
import json
import statistics
import sys

import corpus_harness as H
import chain_detector as CD
from eval_chain_detector import EVAL_PATH
from gate1_deck_density import CENSUS
from gate2_edge_lift import load_identity


def newcell():
    return {'n': 0, 'co': 0.0, 'exp': 0.0}


def pooled(c):
    return c['co'] / c['exp'] if c['exp'] else float('nan')


def main(argv):
    min_decks = 20
    for i, a in enumerate(argv):
        if a == '--min-decks':
            min_decks = int(argv[i + 1])

    print("profiling corpus once ...")
    profiles = CD.build_profiles(list(H.cards_with_oracle()))
    ident = load_identity()
    variants = json.load(open(EVAL_PATH, encoding='utf-8'))

    # ── the two certified populations ────────────────────────────────────
    sb2 = {tuple(sorted(set(v['cards']))) for v in variants
           if len(v['cards']) == 2 and len(set(v['cards'])) == 2}
    cons = set()
    for v in variants:
        c = sorted(set(v['cards']))
        if len(c) != 3:
            continue
        for i in range(len(c)):
            for j in range(i + 1, len(c)):
                cons.add((c[i], c[j]))
    overlap = cons & sb2
    cons -= sb2                      # keep the populations disjoint
    print(f"two-card certified pairs      : {len(sb2):,}")
    print(f"constituent pairs (3-card)    : {len(cons) + len(overlap):,}  "
          f"-> {len(cons):,} after removing {len(overlap):,} that are "
          f"themselves two-card combos")

    # ── decks, bitsets, deciles (same construction as gate2_edge_lift) ───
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

    scorable_sb2 = sum(1 for p in sb2 if all(c in elig_set for c in p))
    scorable_cons = sum(1 for p in cons if all(c in elig_set for c in p))
    print(f"\ndecks {len(decks):,}; eligible cards {len(eligible):,}")
    print(f"both cards in >= {min_decks} decks: "
          f"two-card {scorable_sb2:,} ({100*scorable_sb2/len(sb2):.0f}%)  "
          f"constituent {scorable_cons:,} ({100*scorable_cons/len(cons):.0f}%)")
    print("  Note the constituent arm is ~10x the certified arm, so its"
          "\n  stratification is far better powered -- the opposite of the"
          "\n  thin-cell problem that produced the retracted 2.120 (§A.3).")

    # ── one sweep, three labels ──────────────────────────────────────────
    print("\nsweeping every pair ...")
    cells = collections.defaultdict(newcell)     # (deckey, ours, tag)
    tot = collections.defaultdict(newcell)       # (ours, tag)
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
            tag = 'sb2' if pair in sb2 else ('cons' if pair in cons else '-')
            ours = bool(CD.detect([pa, profiles[b]])['edges'])
            key = (min(da, decile[b]), max(da, decile[b]))
            for cell in (cells[(key, ours, tag)], tot[(ours, tag)]):
                cell['n'] += 1
                cell['co'] += co
                cell['exp'] += exp

    def group(pred):
        c = newcell()
        for k, v in tot.items():
            if pred(*k):
                c['n'] += v['n']
                c['co'] += v['co']
                c['exp'] += v['exp']
        return c

    base = group(lambda o, t: t == '-' and not o)   # none of the three labels
    b = pooled(base)
    print(f"\n{'='*78}\nTASK 2a — constituent pairs vs certified pairs\n{'='*78}")
    print(f"  baseline = pairs with NO label at all (not ours, not certified,"
          f"\n  not constituent): {base['n']:,} pairs, pooled lift {b:.3f}\n")
    print(f"  {'group':<38} {'pairs':>10} {'pooled':>8} {'vs base':>9}")
    for label, pred in (
            ('SPELLBOOK two-card certified', lambda o, t: t == 'sb2'),
            ('CONSTITUENT of a 3-card combo', lambda o, t: t == 'cons'),
            ('  constituent, we find an edge', lambda o, t: t == 'cons' and o),
            ('  constituent, we MISS it', lambda o, t: t == 'cons' and not o),
            ('our detector (any label)', lambda o, t: o),
            ('our detector, unlabelled pairs', lambda o, t: o and t == '-')):
        c = group(pred)
        if not c['n']:
            print(f"  {label:<38} {0:>10}      (none)")
            continue
        print(f"  {label:<38} {c['n']:>10,} {pooled(c):>8.3f} "
              f"{pooled(c)/b:>9.3f}")

    # ── stratified, merged across `ours`, multi-threshold ────────────────
    def stratified(pred, label, min_cell=30):
        merged, basec = collections.defaultdict(newcell), collections.defaultdict(newcell)
        for (key, o, t), c in cells.items():
            tgt = merged if pred(o, t) else (basec if (t == '-' and not o) else None)
            if tgt is None:
                continue
            m = tgt[key]
            m['n'] += c['n']
            m['co'] += c['co']
            m['exp'] += c['exp']
        ratios, weights, used, kept = [], [], 0, 0
        for key, c in merged.items():
            used += c['n']
            bc = basec.get(key)
            if c['n'] < min_cell or not bc or bc['n'] < 30 or not bc['co']:
                continue
            ratios.append(pooled(c) / pooled(bc))
            weights.append(c['n'])
            kept += c['n']
        val = (sum(r * w for r, w in zip(ratios, weights)) / sum(weights)
               if weights else float('nan'))
        print(f"    {label:<32}: {val:6.3f}   ({len(ratios)} cells, "
              f"{kept:,}/{used:,} = {100*kept/max(used,1):.0f}% of the arm, "
              f"min_cell={min_cell})")
        return val

    print(f"\n  STRATIFIED by popularity decile (the gate's unit)")
    for mc in (30, 15, 10, 5):
        stratified(lambda o, t: t == 'sb2', f'two-card certified@{mc}', mc)
        stratified(lambda o, t: t == 'cons', f'constituent@{mc}', mc)
        stratified(lambda o, t: o, f'our detector@{mc}', mc)
        print()

    print("  Read against the registered bands in this file's docstring:")
    print("    ~3.5-4.0 -> closed loops are NOT what carries the signal")
    print("    ~1.1-1.5 -> closed loops ARE special; A.6's ceiling confirmed")
    print("    ~1.5-3.5 -> a gradient; target edges nearer the closed-loop end")
    print("\n  This is a NEW population. It does NOT touch the registered")
    print("  r-gate, which stays frozen on the 1,050 two-card certified pairs.")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
