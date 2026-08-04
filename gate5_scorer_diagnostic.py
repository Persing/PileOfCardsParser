"""DIAGNOSTIC ONLY -- why did the gate 5 saturation curve come out inverted?

Not a gate, not a registered measurement, and it writes nothing that any
registration reads. It exists to decide one question: is the inverted curve a
property of the CONSTRUCT (no saturation exists) or of the declared SCORER
(PPMI cannot express memorisation)?

Three scorers over identical items and identical bins:

  ppmi   -- the pre-registered scorer: sum of PPMI(context, candidate)
  raw    -- sum of raw co-occurrence COUNTS. This is what "memorisation"
            actually means: it rewards a candidate for appearing in many of
            the same decks, with no correction for how common it is.
  pop    -- training deck frequency alone, ignoring context.

PPMI divides the marginals out -- PPMI(a,b) = log(count*total/(marg_a*marg_b))
-- so a pair of popular staples scores LOW however often they co-occur. High
co-occurrence bins are exactly the popular-card bins. If that is the mechanism,
`raw` and `pop` will rise across the bins while `ppmi` falls.

Run:  python gate5_scorer_diagnostic.py [--per-bin 400]
"""
import argparse
import collections
import random
import sys

import numpy as np
import scipy.sparse as sp

from gate5_cooccur_saturation import (
    BIN_EDGES, BIN_LABELS, MARGINAL_MIN_DECKS, N_FOLDS, SEED,
    SPLIT_TRAIN_FRAC, build_ppmi, load_certified, load_decks, load_oracle,
)


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('--per-bin', type=int, default=400)
    ap.add_argument('--k', type=int, default=10)
    args = ap.parse_args(argv)
    K = args.k

    ident = load_oracle()
    certified, _ = load_certified(ident)
    decks, _, _ = load_decks(ident)

    rng = random.Random(SEED)
    order = list(range(len(decks)))
    rng.shuffle(order)
    n_train = int(round(SPLIT_TRAIN_FRAC * len(decks)))
    train = [decks[i] for i in sorted(set(order[:n_train]))]

    freq = collections.Counter()
    for cards, _ in train:
        freq.update(cards)
    vocab = sorted(n for n, c in freq.items() if c >= MARGINAL_MIN_DECKS)
    vid = {n: i for i, n in enumerate(vocab)}
    nv = len(vocab)
    card_ci = np.array([ident.get(n, 0) for n in vocab], dtype=np.int64)

    cert_idx = set()
    for pr in certified:
        a, b = tuple(pr)
        if a in vid and b in vid:
            cert_idx.add((min(vid[a], vid[b]), max(vid[a], vid[b])))
    cert_keys = np.array(sorted(i * nv + j for i, j in cert_idx),
                         dtype=np.int64)
    edges = np.array(BIN_EDGES, dtype=np.int64)

    frng = random.Random(SEED)
    torder = list(range(len(train)))
    frng.shuffle(torder)
    folds = [set(torder[i::N_FOLDS]) for i in range(N_FOLDS)]
    train_idx = [([vid[c] for c in cards if c in vid], cid)
                 for cards, cid in train]

    nb = len(BIN_EDGES)
    reservoir = [[] for _ in range(nb)]
    seen = [0] * nb
    srng = random.Random(SEED)
    models = []

    for fi, fold in enumerate(folds):
        rows = [train_idx[i][0] for i in range(len(train)) if i not in fold]
        C, P, marg = build_ppmi(rows, nv)
        models.append((C, P, marg))
        print(f"fold {fi} built", flush=True)
        for di in sorted(fold):
            idxs, _ = train_idx[di]
            if len(idxs) < 2:
                continue
            a = np.array(sorted(idxs))
            sub = C[a][:, a].toarray()
            iu = np.triu_indices(len(a), 1)
            cnts = sub[iu].astype(np.int64)
            gi, gj = a[iu[0]], a[iu[1]]
            keep = ~np.isin(gi.astype(np.int64) * nv + gj.astype(np.int64),
                            cert_keys)
            if not keep.any():
                continue
            cnts, gi, gj = cnts[keep], gi[keep], gj[keep]
            bins = np.searchsorted(edges, cnts, side='right') - 1
            for b, i, j in zip(bins.tolist(), gi.tolist(), gj.tolist()):
                seen[b] += 1
                if len(reservoir[b]) < args.per_bin:
                    reservoir[b].append((fi, di, i, j))
                else:
                    r = srng.randrange(seen[b])
                    if r < args.per_bin:
                        reservoir[b][r] = (fi, di, i, j)

    by_deck = collections.defaultdict(list)
    for b in range(nb):
        for it in reservoir[b]:
            by_deck[(it[0], it[1])].append((b, it[2], it[3]))

    mrng = random.Random(SEED)
    hit = {s: [0] * nb for s in ('ppmi', 'raw', 'pop')}
    tot = [0] * nb

    for (fi, di), items in by_deck.items():
        C, P, marg = models[fi]
        idxs, cid = train_idx[di]
        ctx = np.array(sorted(set(idxs)))
        legal = (card_ci & ~cid) == 0
        in_deck = np.zeros(nv, dtype=bool)
        in_deck[ctx] = True
        S_ppmi = np.asarray(P[ctx].sum(axis=0)).ravel()
        S_raw = np.asarray(C[ctx].sum(axis=0)).ravel()

        for (b, i, j) in items:
            t = i if mrng.random() < 0.5 else j
            elig = legal & (~in_deck)
            elig[t] = True
            tot[b] += 1
            for name, vec in (
                    ('ppmi', S_ppmi - np.asarray(P[t].todense()).ravel()),
                    ('raw', S_raw - np.asarray(C[t].todense()).ravel()),
                    ('pop', marg.astype(np.float64))):
                s = np.where(elig, vec, -np.inf)
                if int((s > s[t]).sum()) + 1 <= K:
                    hit[name][b] += 1

    print(f"\n{'='*66}\nSCORER DIAGNOSTIC -- recall@{K} by co-occurrence bin\n"
          f"{'='*66}")
    print(f"  {'bin':>6s} {'n':>6s} {'ppmi':>9s} {'raw':>9s} {'pop':>9s}")
    for b in range(nb):
        if not tot[b]:
            continue
        print(f"  {BIN_LABELS[b]:>6s} {tot[b]:>6,} "
              f"{hit['ppmi'][b]/tot[b]:>9.4f} {hit['raw'][b]/tot[b]:>9.4f} "
              f"{hit['pop'][b]/tot[b]:>9.4f}")
    n = sum(tot)
    print(f"  {'ALL':>6s} {n:>6,} "
          f"{sum(hit['ppmi'])/n:>9.4f} {sum(hit['raw'])/n:>9.4f} "
          f"{sum(hit['pop'])/n:>9.4f}")
    print("\nreads: a RISING column saturates and can carry [P-15]; "
          "a FALLING one cannot.")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
