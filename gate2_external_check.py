"""Is Gate 2's failure about INTERACTION, or about OUR interaction vocabulary?

Gate 2 measured 1.160 -- a mechanical edge raises deck co-occurrence ~16% over
popularity-matched pairs, against a pre-registered 1.5. The obvious objection,
and it is a good one: our detector covers ONE family (sacrifice/death/LTB) plus
mana/untap. A ratio that low might mean interaction knowledge does not predict
co-occurrence, or it might just mean OUR knowledge is too partial to tell. The
recall-sensitivity model in gate2_edge_lift.py tried to bound that with
assumptions. This measures it instead, against an external authority.

Commander Spellbook is a human-curated combo database built with no reference
to our vocabulary, and it is the same ground truth eval_chain_detector.py
already scores recall against. It contributes 4,083 TWO-CARD variants: pairs
certified by somebody else to interact.

So run the identical lift machinery -- pooled lift, colour-identity-conditioned
denominator, popularity-decile stratification -- with the edge label swapped
for Spellbook membership. One sweep labels every pair BOTH ways, so the two
numbers are exactly comparable rather than approximately.

  If Spellbook pairs also land near 1.16, the negative result is about
  interaction knowledge in general and our coverage is not the culprit.
  If Spellbook pairs land far higher, Gate 2's failure IS a coverage artifact
  and the pre-registered verdict should not stand as written.

Also reported, because both bear on the same question:

  * FULL recall over all 44,135 variants, not just the 9.9% that are
    slice-eligible. The eval's headline 66.2% is recall on the subset our
    vocabulary was designed for, which is the number most likely to be
    over-read as general pairwise recall -- the exact mistake this file exists
    to stop.
  * Spellbook combos present inside real decks, as a vocabulary-independent
    measure of intra-deck interaction density to set beside Gate 1's edges.

Run:  python gate2_external_check.py [--min-decks 20]
"""
import collections
import json
import statistics
import sys

import corpus_harness as H
import chain_detector as CD
from eval_chain_detector import slice_eligible, EVAL_PATH
from gate1_deck_density import CENSUS, load_type_lines
from gate2_edge_lift import load_identity

PASS_RATIO = 1.5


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

    # ── 1. full recall vs slice-eligible recall ──────────────────────────
    print(f"\n{'='*78}\n1. RECALL: the whole eval set, not just the slice\n{'='*78}")
    groups = {'ALL variants': variants,
              'slice-eligible only': [v for v in variants
                                      if slice_eligible(v.get('produces'))],
              '2-card variants (ALL)': [v for v in variants
                                        if len(v['cards']) == 2]}
    for label, vs in groups.items():
        linked = cycle = miss = 0
        for v in vs:
            try:
                ps = [profiles[n] for n in v['cards']]
            except KeyError:
                miss += 1
                continue
            r = CD.detect(ps)
            linked += bool(r['edges'])
            cycle += bool(r['cycle'])
        n = len(vs) - miss
        print(f"  {label:<24} n={n:6,}  LINKED {100*linked/max(n,1):5.1f}%  "
              f"CYCLE {100*cycle/max(n,1):5.1f}%   ({miss:,} card absent)")
    print("  The gap between rows 1 and 2 is the honest size of the vocabulary")
    print("  restriction. Row 2 is what the eval reports as the headline.")

    # ── 2. the swap: Spellbook membership as the edge label ──────────────
    # Sorted tuples, not frozensets: `eligible` is sorted and the sweep below
    # always has a < b, so lookup is a plain tuple hash. Building 11.4M
    # frozensets in the hot loop is not free.
    sb_pairs = {tuple(sorted(v['cards'])) for v in variants
                if len(v['cards']) == 2 and len(set(v['cards'])) == 2}
    print(f"\n{'='*78}\n2. LIFT with Spellbook membership as the edge label\n{'='*78}")
    print(f"  Spellbook 2-card variants: {len(sb_pairs):,}")

    # decks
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

    sb_scorable = sum(1 for p in sb_pairs if all(c in elig_set for c in p))
    print(f"  ... of which both cards appear in >= {min_decks} decks: "
          f"{sb_scorable:,} ({100*sb_scorable/len(sb_pairs):.0f}%)")
    print(f"  decks {len(decks):,}; eligible cards {len(eligible):,}\n")

    # one sweep, every pair labelled BOTH ways
    cells = collections.defaultdict(newcell)   # (decile-key, ours, spellbook)
    tot = collections.defaultdict(newcell)     # (ours, spellbook)
    agree = collections.Counter()
    print("  sweeping every pair, labelling by ours AND by Spellbook ...")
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
            ours = bool(CD.detect([pa, profiles[b]])['edges'])
            sb = (a, b) in sb_pairs
            agree[(ours, sb)] += 1
            key = (min(da, decile[b]), max(da, decile[b]))
            for cell in (cells[(key, ours, sb)], tot[(ours, sb)]):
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

    ours_only = group(lambda o, s: o)
    sb_only = group(lambda o, s: s)
    neither = group(lambda o, s: not o and not s)
    both = group(lambda o, s: o and s)
    sb_not_ours = group(lambda o, s: s and not o)

    # Sum(observed) and Sum(expected) are printed rather than only their ratio,
    # because every downstream claim about "recovering the missed pairs" is a
    # statement about how those sums COMBINE. A.4 answered that with
    # count-proportional weights; with the sums in hand it is exact arithmetic,
    # and the exact version is computed below.
    print(f"\n  {'group':<34} {'pairs':>10} {'sum(co)':>12} {'sum(exp)':>12} "
          f"{'pooled lift':>12} {'vs neither':>11}")
    base = pooled(neither)
    for label, c in (('our detector says edge', ours_only),
                     ('SPELLBOOK says combo', sb_only),
                     ('  both agree', both),
                     ('  Spellbook yes, we MISS it', sb_not_ours),
                     ('neither (baseline)', neither)):
        if not c['n']:
            print(f"  {label:<34} {0:>10}          (none)")
            continue
        print(f"  {label:<34} {c['n']:>10,} {c['co']:>12,.0f} {c['exp']:>12,.1f} "
              f"{pooled(c):>12.3f} {pooled(c)/base:>11.3f}")

    # A.4's load-bearing claim, exactly rather than by proportional weights:
    # if coverage work recovered EVERY missed certified pair into our arm,
    # where would pooled lift land?
    rec_co = ours_only['co'] + sb_not_ours['co']
    rec_exp = ours_only['exp'] + sb_not_ours['exp']
    rec = rec_co / rec_exp if rec_exp else float('nan')
    print(f"\n  A.4 CHECK -- recover ALL {sb_not_ours['n']:,} missed certified "
          f"pairs into our arm:")
    print(f"    pooled lift {pooled(ours_only):.4f} -> {rec:.4f}   "
          f"(ratio vs baseline {pooled(ours_only)/base:.4f} -> {rec/base:.4f})")
    print(f"    exp-weight share of the recovered pairs: "
          f"{100*sb_not_ours['exp']/rec_exp:.4f}%  "
          f"(count share {100*sb_not_ours['n']/(ours_only['n']+sb_not_ours['n']):.4f}%)")
    print(f"    A.4 said 'nothing at the third decimal'. That is now exact,"
          f"\n    and the exp-weight share is the honest version of the count"
          f"\n    ratio it used -- they differ when certified pairs skew popular.")

    # stratified, same construction as Gate 2
    def stratified(pred, label=None, min_cell=30):
        """Weighted mean of per-decile-cell lift ratios.

        MERGE ACROSS THE OTHER LABEL FIRST. `cells` is keyed by
        (decile-key, ours, spellbook), so selecting "Spellbook says combo"
        without merging leaves each decile split between ours=True and
        ours=False -- two half-size cells, both likely under the threshold.
        That is what reduced the Spellbook arm to 2 cells and 7% of its pairs
        on the first run, and it is section 5 #10's shape once more: a filter
        applied at the wrong granularity.
        """
        merged = collections.defaultdict(newcell)
        for (key, o, s), c in cells.items():
            if not pred(o, s):
                continue
            m = merged[key]
            m['n'] += c['n']
            m['co'] += c['co']
            m['exp'] += c['exp']
        base = collections.defaultdict(newcell)
        for (key, o, s), c in cells.items():
            if o or s:
                continue
            b = base[key]
            b['n'] += c['n']
            b['co'] += c['co']
            b['exp'] += c['exp']
        ratios, weights = [], []
        used = sum(m['n'] for m in merged.values())
        kept = 0
        for key, c in merged.items():
            b = base.get(key)
            if c['n'] < min_cell or not b or b['n'] < 30 or not b['co']:
                continue
            ratios.append(pooled(c) / pooled(b))
            weights.append(c['n'])
            kept += c['n']
        val = (sum(r * w for r, w in zip(ratios, weights)) / sum(weights)
               if weights else float('nan'))
        if label:
            print(f"    {label:<13}: {val:6.3f}   "
                  f"({len(ratios)} cells, {kept:,}/{used:,} pairs = "
                  f"{100*kept/max(used,1):.0f}% of the arm, min_cell={min_cell})")
        return val

    print(f"\n  STRATIFIED by popularity decile (the number Gate 2 is scored on):")
    s_ours = stratified(lambda o, s: o, 'our detector')
    s_sb = stratified(lambda o, s: s, 'Spellbook')
    print(f"\n  Same, with a threshold the ~1k Spellbook arm can actually fill."
          f"\n  Our arm is ~900k pairs and is unaffected by the choice; reported"
          f"\n  at both so the sensitivity to it is visible rather than picked:")
    for mc in (15, 10, 5):
        stratified(lambda o, s: s, f'Spellbook@{mc}', min_cell=mc)
    stratified(lambda o, s: o, 'our detector', min_cell=5)

    # ── TASK 0: the split, stratified ────────────────────────────────────
    #
    # "Conditional on being a certified combo, the ones we CATCH lift harder
    # than the ones we MISS" has been carried as pooled-only since A.4, with an
    # explicit note not to lean on it until stratified. This is that check.
    #
    # Both arms are small (325 and 725), so the threshold matters far more here
    # than it does for our 900k arm. Reported across the full ladder with
    # coverage, exactly as A.3 does -- if the two arms cross over as coverage
    # rises, or if either only holds at a threshold that keeps a quarter of its
    # pairs, the claim does not survive and should be struck rather than
    # hedged.
    print(f"\n  TASK 0 -- the caught/missed split, STRATIFIED")
    print(f"  Pooled says caught {pooled(both):.3f} vs missed "
          f"{pooled(sb_not_ours):.3f}. Does it hold per-decile?")
    for mc in (30, 15, 10, 5, 3):
        c = stratified(lambda o, s: o and s, f'caught@{mc}', min_cell=mc)
        m = stratified(lambda o, s: s and not o, f'missed@{mc}', min_cell=mc)
        if c == c and m == m and m:
            print(f"                      -> caught/missed ratio {c/m:.3f}")

    # ── 3. agreement, i.e. r measured on certified pairs ─────────────────
    tp = agree[(True, True)]
    fn = agree[(False, True)]
    print(f"\n{'='*78}\n3. OUR RECALL ON CERTIFIED PAIRS (r, measured not assumed)"
          f"\n{'='*78}")
    print(f"  Spellbook pairs scored: {tp+fn:,}")
    print(f"  we find an edge for   : {tp:,} ({100*tp/max(tp+fn,1):.1f}%)")
    print(f"  we miss               : {fn:,} ({100*fn/max(tp+fn,1):.1f}%)")
    print(f"  This is r for the combo-shaped subset of interaction, on pairs of")
    print(f"  commonly-played cards -- the population Gate 2 actually sweeps.")

    # ── 4. Spellbook combos inside real decks (Gate 1's companion) ───────
    print(f"\n{'='*78}\n4. SPELLBOOK COMBOS PRESENT INSIDE REAL DECKS\n{'='*78}")
    # Index each variant under ONE of its cards. A deck containing the whole
    # variant necessarily contains that card, so nothing is missed.
    idx = collections.defaultdict(list)
    for v in variants:
        s = frozenset(v['cards'])
        idx[min(s)].append(s)
    counts = []
    for cards in decks:
        c = 0
        for n in cards:
            for s in idx.get(n, ()):
                if s <= cards:
                    c += 1
        counts.append(c)
    counts.sort()
    print(f"  decks: {len(counts):,}")
    print(f"  Spellbook variants fully present per deck: "
          f"median {counts[len(counts)//2]}, "
          f"p75 {counts[3*len(counts)//4]}, "
          f"p90 {counts[9*len(counts)//10]}, max {counts[-1]}")
    print(f"  decks with at least one: "
          f"{sum(1 for c in counts if c):,} "
          f"({100*sum(1 for c in counts if c)/len(counts):.0f}%)")
    print(f"  Set against Gate 1's 574 median edges in family decks. These count")
    print(f"  different things -- Spellbook lists CLOSED infinite loops, our")
    print(f"  edges are single producer->consumer links -- so the gap is an")
    print(f"  upper bound on how much of our density is real interaction.")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
