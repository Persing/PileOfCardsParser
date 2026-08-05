"""A.13's registered ladder check — the 185 unlisted-prerequisite pairs as an arm.

REGISTERED EXPECTATION, written before this ran (§A.13):

  ~2.5, near the CONSTITUENT reference -> the 185 are functionally constituents
        of 3-card combos mislabeled as 2-card. Corroborates the ladder from an
        arm that did not exist when the ladder was built, and that nobody could
        have tuned, because it was constructed by accident.

  ~4.0, near the CERTIFIED reference   -> alarming, and usefully so. It would
        mean pairs that CANNOT close a loop lift like pairs that can, implying
        the certified arm's lift was never about closure mechanics — players
        copying Spellbook's published pages whether or not the listed pair is
        self-sufficient. That is §A.6's first caveat returning with teeth.

Either outcome is decisive about something, which is the mark of a well-posed
check. Both are recorded here before the numbers exist.

Second output: the CLEAN 865-pair certified reference. The 3.993 quoted
throughout as "the certified reference" is 17.6% contaminated by these pairs,
so the yardstick carries an asterisk until this runs. No conclusion in the
document depends on the difference — but the reference number should be pure.

Population loaded from `gate_population_v1.json` per registration §1; the
prerequisite predicate is applied here and reported, NOT written back into the
artifact (that would be a population revision, which §A.13's ruling forbids).

Run:  python gate2b_prereq_arm.py [--min-decks 20]
"""
import collections
import json
import re
import sys

import corpus_harness as H
import chain_detector as CD
from eval_chain_detector import EVAL_PATH
from gate1_deck_density import CENSUS
from gate2_edge_lift import load_identity

import gate_artifacts as GA

#: Loaded ONLY via GA.load_population(); the loader is the verifier.
POP = 'gate_population_v1.json'

#: §A.13's heuristic, restated verbatim so the arm is reproducible. Near-certainly
#: a LOWER bound: other prerequisite shapes (unlisted token, unlisted outlet) are
#: not detected.
_PREREQ = re.compile(r'\bthe (persist|undying) creature\b'
                     r'|\ba creature with (persist|undying)\b', re.I)


def is_unlisted_prereq(pair, variant, idx):
    """§A.13's predicate: this 2-card variant needs an UNLISTED third permanent.

    THE SINGLE DEFINITION. Every downstream consumer imports this rather than
    re-implementing the prose, per A.5 #7 -- the COPY-fix scoring script
    re-derived a registered set from its description and got 72 where the
    registration said 28. A predicate that lives in one place cannot drift.

    `pair` is a (name, name) tuple, `variant` its Spellbook record, `idx` a
    name -> card map. True iff the description names a persist/undying creature
    as the engine while NEITHER listed card carries the keyword itself.
    """
    if not _PREREQ.search(variant.get('description') or ''):
        return False
    return not any(kw in (idx.get(n, {}).get('oracle_text') or '').lower()
                   for n in pair for kw in ('persist', 'undying'))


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
    idx = {c['name']: c for c in H.cards_with_oracle()}
    ident = load_identity()
    variants = json.load(open(EVAL_PATH, encoding='utf-8'))
    by = {tuple(sorted(set(v['cards']))): v for v in variants
          if len(v['cards']) == 2 and len(set(v['cards'])) == 2}

    pop = GA.load_population()
    frozen = [tuple(p) for p in pop['pairs']]
    print(f"frozen population: {pop['n']:,} pairs (artifact)")

    prereq, clean = set(), set()
    for p in frozen:
        (prereq if is_unlisted_prereq(p, by[p], idx) else clean).add(p)
    print(f"  unlisted-prerequisite arm : {len(prereq):,}")
    print(f"  clean certified arm       : {len(clean):,}")

    cons = set()
    for v in variants:
        c = sorted(set(v['cards']))
        if len(c) != 3:
            continue
        for i in range(3):
            for j in range(i + 1, 3):
                cons.add((c[i], c[j]))
    cons -= set(by)

    # ── decks / bitsets / deciles ────────────────────────────────────────
    decks, dci = [], []
    for line in open(CENSUS, encoding='utf-8'):
        d = json.loads(line)
        listed = d.get('card_names') or []
        if not listed:
            continue
        cs = {(x if x in profiles else x.split('//')[0].strip()) for x in listed}
        cs = {c for c in cs if c in profiles}
        if len(cs) < 10:
            continue
        cmd = d.get('commander') or ''
        ci = ident[cmd] if cmd in ident else 0
        if cmd not in ident:
            for n in cs:
                ci |= ident.get(n, 0)
        decks.append(cs)
        dci.append(ci)
    freq = collections.Counter()
    for cs in decks:
        freq.update(cs)
    elig = sorted(n for n, c in freq.items() if c >= min_decks)
    es = set(elig)
    bits = {n: 0 for n in elig}
    for i, cs in enumerate(decks):
        b = 1 << i
        for n in cs & es:
            bits[n] |= b
    legal = [0] * 32
    for i, ci in enumerate(dci):
        b = 1 << i
        for m in range(32):
            if ci & m == m:
                legal[m] |= b
    ln = [x.bit_count() for x in legal]
    ordered = sorted(elig, key=lambda n: freq[n])
    dec = {n: min(9, r * 10 // len(ordered)) for r, n in enumerate(ordered)}

    print("\nsweeping every pair ...")
    tot = collections.defaultdict(newcell)
    cell = collections.defaultdict(newcell)
    for i, a in enumerate(elig):
        ba, ma, da = bits[a], ident.get(a, 0), dec[a]
        for b in elig[i + 1:]:
            m = ma | ident.get(b, 0)
            lg = legal[m]
            nA = (ba & lg).bit_count()
            nB = (bits[b] & lg).bit_count()
            nm = ln[m]
            if not nA or not nB or not nm:
                continue
            co = (ba & bits[b] & lg).bit_count()
            exp = nA * nB / nm
            pr = (a, b)
            tag = ('prereq' if pr in prereq else 'clean' if pr in clean
                   else 'cons' if pr in cons else '-')
            for c in (tot[tag], cell[(min(da, dec[b]), max(da, dec[b])), tag]):
                c['n'] += 1
                c['co'] += co
                c['exp'] += exp

    base = tot['-']
    b0 = pooled(base)

    def strat(tag, min_cell=30):
        rs, ws, used, kept = [], [], 0, 0
        for (key, t), c in cell.items():
            if t != tag:
                continue
            used += c['n']
            d = cell.get((key, '-'))
            if c['n'] < min_cell or not d or d['n'] < 30 or not d['co']:
                continue
            rs.append(pooled(c) / pooled(d))
            ws.append(c['n'])
            kept += c['n']
        v = (sum(r * w for r, w in zip(rs, ws)) / sum(ws)) if ws else float('nan')
        return v, kept, used

    print(f"\n{'='*86}\nA.13 LADDER CHECK — the 185 as their own arm\n{'='*86}")
    print(f"  baseline (unlabelled): {base['n']:,} pairs, pooled {b0:.3f}\n")
    print(f"  {'arm':<34} {'pairs':>8} {'pooled':>8} {'vs base':>9}")
    for label, tag in (('unlisted-prerequisite (185)', 'prereq'),
                       ('CLEAN certified (865)', 'clean'),
                       ('constituent of 3-card', 'cons')):
        c = tot[tag]
        print(f"  {label:<34} {c['n']:>8,} {pooled(c):>8.3f} "
              f"{pooled(c)/b0:>9.3f}")
    full = newcell()
    for t in ('prereq', 'clean'):
        for k in ('n', 'co', 'exp'):
            full[k] += tot[t][k]
    print(f"  {'(full certified 1,050, for continuity)':<34} {full['n']:>8,} "
          f"{pooled(full):>8.3f} {pooled(full)/b0:>9.3f}")

    print(f"\n  STRATIFIED, multi-threshold with coverage:")
    print(f"  {'arm':<26}" + ''.join(f'{f"@{m}":>16}' for m in (30, 15, 10, 5)))
    for label, tag in (('unlisted-prereq', 'prereq'), ('CLEAN certified', 'clean'),
                       ('constituent', 'cons')):
        cells = []
        for m in (30, 15, 10, 5):
            v, k, u = strat(tag, m)
            cells.append(f'{v:.3f} ({100*k/max(u,1):.0f}%)')
        print(f"  {label:<26}" + ''.join(f'{c:>16}' for c in cells))

    print(f"\n  Registered bands (§A.13): ~2.5 = constituent-shaped, mislabeled")
    print(f"                            ~4.0 = closure-independent lift, A.6 with teeth")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
