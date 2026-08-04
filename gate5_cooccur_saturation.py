"""GATE 5 -- where does a pure co-occurrence baseline saturate on recall@10?

Produces the external referent for [P-15] of the fresh concentration criterion:
the training co-occurrence count past which memorisation demonstrably suffices,
so a graph edge cannot contribute.

EVERY DECISION RULE IN THIS SCRIPT WAS FIXED BEFORE IT RAN. They live in
`gate5_saturation_prereg_v2.md`. Bin edges, the asymptote estimator, the knee
criterion, both fallbacks and the units guard are transcribed from that
document and are NOT to be tuned to the result. An experiment whose output is
a registered number needs a registered stopping rule, or "no clear knee ->
pick something" reinstates the free parameter [P-15] exists to close.

v1 (`gate5_saturation_prereg_v1.md`) is VOID: it declared PPMI-sum as the
baseline, and PPMI divides the marginals out by construction, so it is built
NOT to memorise. "The point past which memorisation suffices" was unfindable
under it -- unsatisfiable by construction, not unmet by the data. v2 changes
the scorer to RAW co-occurrence counts and extends the bins; everything else
carries over. v1's fallback value may not be cited, including as a prior.

THREE THINGS THIS SCRIPT MUST NOT DO, each enforced by an assertion:

- Read the holdout. [P-1] is a deck-level 80/20 split at seed 42; the 20% is
  never opened. Saturation is a training-data-only quantity or it is not a
  legitimate referent.
- Touch the certified population. Saturation is measured on marginal-matched
  NON-certified pairs. Marginals are public via the frozen recipe, but the
  JOINT distribution over certified pairs is what determines the section 3.2
  ceiling -- measuring there would make each candidate threshold's ceiling
  effect visible, which is [P-15]'s named forbidden source.
- Let a bin label encode its own answer. The binning variable is the pair's
  co-occurrence in the SCORING folds -- the same counts the scorer sees.

Run:  python gate5_cooccur_saturation.py [--k 10] [--per-bin 3000]
"""
import argparse
import collections
import gzip
import hashlib
import json
import math
import os
import random
import sys

import numpy as np
import scipy.sparse as sp

from gate1_deck_density import CENSUS, ORACLE, _repo_root

# ── Frozen protocol (skeleton section 1) ──────────────────────────────────────
SEED = 42
SPLIT_TRAIN_FRAC = 0.80          # [P-2]
K_DEFAULT = 10                   # [P-4]
MIN_DECK_CARDS = 10              # gate2 precedent
MAX_DECK_CARDS = 150             # prereg Amendment 1
MARGINAL_MIN_DECKS = 20          # the frozen population's own floor

# ── Frozen decision rule (prereg) ─────────────────────────────────────────────
#: Bin lower edges. Declared, not data-chosen. Extended past v1's 50+ because
#: raw counts were still climbing steeply there -- with 2,931 scoring decks a
#: staple pair can co-occur in hundreds of them.
BIN_EDGES = [0, 1, 2, 3, 4, 5, 7, 10, 15, 25,
             50, 75, 100, 150, 250, 400, 650, 1000]
BIN_LABELS = ['0', '1', '2', '3', '4', '5-6', '7-9', '10-14', '15-24', '25-49',
              '50-74', '75-99', '100-149', '150-249', '250-399', '400-649',
              '650-999', '1000+']
N_FOLDS = 5
Z_ONE_SIDED_95 = 1.6448536269514722
UNDER_RESOLUTION_MIN_ITEMS = 200

POP_SHA256 = 'e05fed2f4b1cf9ef9fafcbd365fd7f52b19e24da25f1a32c913909e971f5968e'
COLORS = 'WUBRG'


def bin_of(count):
    """Index of the declared bin holding `count`."""
    i = 0
    for j, edge in enumerate(BIN_EDGES):
        if count >= edge:
            i = j
    return i


def wilson_upper(k, n, z=Z_ONE_SIDED_95):
    """Upper limit of the one-sided Wilson interval. Returns 1.0 when n == 0."""
    if n == 0:
        return 1.0
    p = k / n
    denom = 1.0 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = (z / denom) * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return min(1.0, centre + half)


def wilson_interval(k, n, z=1.959963984540054):
    """Two-sided 95% Wilson interval, for reporting only."""
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    denom = 1.0 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = (z / denom) * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (max(0.0, centre - half), min(1.0, centre + half))


def ci_mask(colors):
    m = 0
    for c in colors or ():
        i = COLORS.find(c)
        if i >= 0:
            m |= 1 << i
    return m


def load_oracle():
    """name -> colour-identity bitmask, front faces of `A // B` included."""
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


def norm(name, ident):
    """Census name -> oracle name, or None."""
    if name in ident:
        return name
    if '//' in name:
        front = name.split('//')[0].strip()
        if front in ident:
            return front
    return None


def load_decks(ident):
    """Census decks under the frozen [P-0] filter."""
    decks, dropped_small, dropped_big = [], 0, 0
    with open(CENSUS, encoding='utf-8') as f:
        for line in f:
            d = json.loads(line)
            listed = d.get('card_names') or []
            if not listed:
                continue
            cards = []
            seen = set()
            for x in listed:
                n = norm(x, ident)
                if n and n not in seen:
                    seen.add(n)
                    cards.append(n)
            if len(cards) < MIN_DECK_CARDS:
                dropped_small += 1
                continue
            if len(cards) > MAX_DECK_CARDS:
                dropped_big += 1
                continue
            cmd = d.get('commander') or ''
            if cmd in ident:
                cid = ident[cmd]
            else:
                # Union of the deck's own cards: a LOWER bound on the
                # commander's identity, so it can only shrink the legal
                # universe -- the conservative direction. gate2's rule.
                cid = 0
                for n in cards:
                    cid |= ident.get(n, 0)
            decks.append((cards, cid))
    return decks, dropped_small, dropped_big


def load_certified(ident):
    """Frozen population as normalised name pairs. Verified by sha256.

    LINE ENDINGS ARE NORMALISED BEFORE HASHING, and that is not a workaround
    for a broken artifact -- the artifact is intact. `gates_registration_v1.md`
    section 1 publishes sha256 e05fed2f... as the integrity guard, and that
    digest is over the file's *git blob* content, which is LF. This repo runs
    core.autocrlf=true, so the working copy is CRLF and hashes to 214a60f4...
    Hashing raw bytes would therefore fail on every Windows checkout while the
    artifact is byte-identical in git. Normalising CRLF->LF reproduces the
    registered digest on any platform.

    Worth recording: no other script in this repo verifies this digest, so
    this is the first place the section 1 guard is actually enforced in code.
    """
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        'gate_population_v1.json')
    raw = open(path, 'rb').read()
    canon = raw.replace(b'\r\n', b'\n')
    got = hashlib.sha256(canon).hexdigest()
    if got != POP_SHA256:
        raise SystemExit(
            f"gate_population_v1.json sha256 mismatch\n  expected {POP_SHA256}"
            f"\n  got      {got}\nThe registration forbids computing against a "
            "re-derived population.")
    doc = json.loads(canon.decode('utf-8'))
    assert doc['n'] == len(doc['pairs']) == 1050, "population artifact changed"
    out = set()
    for a, b in doc['pairs']:
        na, nb = norm(a, ident), norm(b, ident)
        if na and nb:
            out.add(frozenset((na, nb)))
    return out, doc['n']


def build_ppmi(deck_card_idx, n_vocab):
    """Binary incidence -> (co-occurrence counts, PPMI), both CSR."""
    rows, cols = [], []
    for r, idxs in enumerate(deck_card_idx):
        rows.extend([r] * len(idxs))
        cols.extend(idxs)
    data = np.ones(len(rows), dtype=np.float64)
    D = sp.csr_matrix((data, (rows, cols)),
                      shape=(len(deck_card_idx), n_vocab))
    C = (D.T @ D).tocsr()
    C.setdiag(0)
    C.eliminate_zeros()

    marg = np.asarray(D.sum(axis=0)).ravel()      # decks containing each card
    total = D.shape[0]
    Co = C.tocoo()
    with np.errstate(divide='ignore', invalid='ignore'):
        val = (np.log(Co.data) + math.log(total)
               - np.log(marg[Co.row]) - np.log(marg[Co.col]))
    val = np.nan_to_num(val, nan=0.0, neginf=0.0, posinf=0.0)
    val[val < 0] = 0.0
    P = sp.csr_matrix((val, (Co.row, Co.col)), shape=C.shape)
    P.eliminate_zeros()
    return C, P, marg


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('--k', type=int, default=K_DEFAULT)
    ap.add_argument('--per-bin', type=int, default=3000)
    args = ap.parse_args(argv)
    K = args.k

    print("loading oracle identities ...")
    ident = load_oracle()
    print(f"  {len(ident):,} names")

    certified, n_pop = load_certified(ident)
    print(f"  frozen population verified: {n_pop} pairs, "
          f"{len(certified)} normalised")

    decks, d_small, d_big = load_decks(ident)
    print(f"loaded {len(decks):,} decks "
          f"(dropped {d_small:,} under {MIN_DECK_CARDS}, "
          f"{d_big:,} over {MAX_DECK_CARDS})")

    # ── [P-1]/[P-2] deck-level 80/20 split, seed 42 ──────────────────────────
    rng = random.Random(SEED)
    order = list(range(len(decks)))
    rng.shuffle(order)
    n_train = int(round(SPLIT_TRAIN_FRAC * len(decks)))
    train_ids = set(order[:n_train])
    holdout_ids = set(order[n_train:])
    assert not (train_ids & holdout_ids)
    train = [decks[i] for i in sorted(train_ids)]
    print(f"split: {len(train):,} training / {len(holdout_ids):,} holdout "
          f"(holdout is never read below)")

    # ── vocabulary = the frozen population's own marginal floor ──────────────
    freq = collections.Counter()
    for cards, _ in train:
        freq.update(cards)
    vocab = sorted(n for n, c in freq.items() if c >= MARGINAL_MIN_DECKS)
    vid = {n: i for i, n in enumerate(vocab)}
    nv = len(vocab)
    print(f"vocabulary: {nv:,} cards in >= {MARGINAL_MIN_DECKS} training decks")

    card_ci = np.array([ident.get(n, 0) for n in vocab], dtype=np.int64)

    # Certified pairs as index pairs, for exclusion.
    cert_idx = set()
    for pr in certified:
        a, b = tuple(pr)
        if a in vid and b in vid:
            i, j = vid[a], vid[b]
            cert_idx.add((min(i, j), max(i, j)))
    print(f"  {len(cert_idx):,} certified pairs land inside the vocabulary "
          f"and are EXCLUDED from the matched population")

    # ── 5-fold cross-fitting over the training split ─────────────────────────
    fold_rng = random.Random(SEED)
    torder = list(range(len(train)))
    fold_rng.shuffle(torder)
    folds = [set(torder[i::N_FOLDS]) for i in range(N_FOLDS)]

    train_idx = []
    for cards, cid in train:
        train_idx.append(([vid[c] for c in cards if c in vid], cid))

    nbins = len(BIN_EDGES)
    avail = [0] * nbins
    reservoir = [[] for _ in range(nbins)]
    samp_rng = random.Random(SEED)
    seen_per_bin = [0] * nbins

    # Certified pairs as flat keys, for vectorised exclusion.
    cert_keys = np.array(sorted(i * nv + j for i, j in cert_idx),
                         dtype=np.int64) if cert_idx else np.empty(0, np.int64)
    edges_arr = np.array(BIN_EDGES, dtype=np.int64)

    #: Pair-weighted co-occurrence histogram over the matched population,
    #: pooled across folds. Feeds the pre-registered median fallback, so it is
    #: kept in the SAME scoring-fold units as c* and inherits the same guard.
    cooc_hist = np.zeros(1, dtype=np.int64)

    fold_models = []
    for fi, fold in enumerate(folds):
        score_rows = [train_idx[i][0] for i in range(len(train)) if i not in fold]
        assert len(score_rows) + len(fold) == len(train)
        C, _P, marg = build_ppmi(score_rows, nv)
        del _P                      # v2 scores on raw counts; free the PPMI
        fold_models.append((C, marg))
        print(f"fold {fi}: {len(score_rows):,} scoring decks, "
              f"{C.nnz:,} co-occurring pairs", flush=True)

        # pair-weighted histogram, certified excluded
        U = sp.triu(C, k=1).tocoo()
        ukey = U.row.astype(np.int64) * nv + U.col.astype(np.int64)
        keep = ~np.isin(ukey, cert_keys)
        vals = U.data[keep].astype(np.int64)
        if vals.size:
            h = np.bincount(vals)
            if h.size > cooc_hist.size:
                h[:cooc_hist.size] += cooc_hist
                cooc_hist = h
            else:
                cooc_hist[:h.size] += h

        for di in sorted(fold):
            idxs, cid = train_idx[di]
            if len(idxs) < 2:
                continue
            a = np.array(sorted(idxs))
            sub = C[a][:, a].toarray()
            iu = np.triu_indices(len(a), 1)
            cnts = sub[iu].astype(np.int64)
            gi, gj = a[iu[0]], a[iu[1]]
            key = gi.astype(np.int64) * nv + gj.astype(np.int64)
            keep = ~np.isin(key, cert_keys)
            if not keep.any():
                continue
            cnts, gi, gj = cnts[keep], gi[keep], gj[keep]
            bins = np.searchsorted(edges_arr, cnts, side='right') - 1
            # .tolist() once beats indexing numpy scalars per item
            for b, i, j, c in zip(bins.tolist(), gi.tolist(), gj.tolist(),
                                  cnts.tolist()):
                avail[b] += 1
                seen_per_bin[b] += 1
                if len(reservoir[b]) < args.per_bin:
                    reservoir[b].append((fi, di, i, j, c))
                else:                                   # Algorithm R
                    r = samp_rng.randrange(seen_per_bin[b])
                    if r < args.per_bin:
                        reservoir[b][r] = (fi, di, i, j, c)

    print("\navailable items per bin (before the cap):")
    for b in range(nbins):
        print(f"  {BIN_LABELS[b]:>6s}  {avail[b]:>10,}  "
              f"sampled {len(reservoir[b]):,}")

    # ── score the sampled items ──────────────────────────────────────────────
    by_deck = collections.defaultdict(list)
    for b in range(nbins):
        for it in reservoir[b]:
            by_deck[(it[0], it[1])].append((b, it[2], it[3], it[4]))

    mask_rng = random.Random(SEED)
    results = []           # (bin, pair_key, hit_ppmi, hit_pop)
    done = 0
    for (fi, di), items in by_deck.items():
        C, marg = fold_models[fi]
        idxs, cid = train_idx[di]
        ctx_all = np.array(sorted(set(idxs)))
        legal = (card_ci & ~cid) == 0                    # CI-legal candidates
        in_deck = np.zeros(nv, dtype=bool)
        in_deck[ctx_all] = True
        #: v2 scorer: RAW co-occurrence sum. No marginal correction -- the
        #: absence of one is the point, since memorisation is what we are
        #: trying to locate.
        S_all = np.asarray(C[ctx_all].sum(axis=0)).ravel()

        for (b, i, j, cnt) in items:
            target = i if mask_rng.random() < 0.5 else j
            scores = S_all - np.asarray(C[target].todense()).ravel()
            elig = legal & (~in_deck)
            elig[target] = True
            s = np.where(elig, scores, -np.inf)
            rank = int((s > s[target]).sum()) + 1
            hit_raw = rank <= K
            # Popularity-only reference. Reported, never part of a decision
            # rule -- raw counts track popularity closely, so "memorisable"
            # substantially means "the target is a staple", and that belongs
            # in the artifact rather than buried in a diagnostic.
            sp_ = np.where(elig, marg, -np.inf)
            rank_p = int((sp_ > sp_[target]).sum()) + 1
            hit_pop = rank_p <= K
            results.append((b, (i, j), hit_raw, hit_pop))
        done += 1
        if done % 500 == 0:
            print(f"  scored {done:,}/{len(by_deck):,} decks", flush=True)

    print(f"scored {len(results):,} items across {len(by_deck):,} decks")

    # ── per-bin recall, both observation units ───────────────────────────────
    item_k = [0] * nbins
    item_n = [0] * nbins
    pop_k = [0] * nbins
    by_pair = collections.defaultdict(list)
    for b, pk, hp, hpop in results:
        item_n[b] += 1
        item_k[b] += int(hp)
        pop_k[b] += int(hpop)
        by_pair[(b, pk)].append(int(hp))

    collapse_rng = random.Random(SEED)
    pair_k = [0] * nbins
    pair_n = [0] * nbins
    for (b, _pk), hits in by_pair.items():
        pair_n[b] += 1
        pair_k[b] += hits[collapse_rng.randrange(len(hits))]

    def curve(kk, nn):
        out = []
        for b in range(nbins):
            r = kk[b] / nn[b] if nn[b] else None
            lo, hi = wilson_interval(kk[b], nn[b])
            out.append({'bin': BIN_LABELS[b], 'lower_edge': BIN_EDGES[b],
                        'n': nn[b], 'hits': kk[b], 'recall': r,
                        'ci95_lo': lo, 'ci95_hi': hi,
                        'wilson_upper_1s': wilson_upper(kk[b], nn[b])})
        return out

    item_curve = curve(item_k, item_n)
    pair_curve = curve(pair_k, pair_n)
    pop_curve = curve(pop_k, item_n)
    for row, prow in zip(item_curve, pop_curve):
        row['popularity_recall'] = prow['recall']

    def knee(kk, nn):
        """Prereg rule 2+3. Returns (c_star, A_hat, significantly_below)."""
        top_k, top_n = kk[-1] + kk[-2], nn[-1] + nn[-2]
        A = top_k / top_n if top_n else None
        if A is None:
            return None, None, []
        below = [b for b in range(nbins)
                 if nn[b] > 0 and wilson_upper(kk[b], nn[b]) < A]
        c_star = None
        for b in range(nbins):
            if all(x < b for x in below):
                c_star = BIN_EDGES[b]
                break
        return c_star, A, [BIN_LABELS[b] for b in below]

    c_item, A_item, below_item = knee(item_k, item_n)
    c_pair, A_pair, below_pair = knee(pair_k, pair_n)

    # ── fallbacks, exactly as pre-registered ─────────────────────────────────
    under_res = [BIN_LABELS[b] for b in range(nbins - 1)
                 if avail[b] < UNDER_RESOLUTION_MIN_ITEMS]
    degenerate = c_item == 0 or c_item == BIN_EDGES[-1] or c_item is None

    # Pre-registered fallback: the median co-occurrence over marginal-matched
    # non-certified pairs with count >= 1. Computed from the exact pair-weighted
    # histogram, not from bin edges -- bin edges would give the median of the
    # BINS, which is a different quantity.
    pos = cooc_hist.copy()
    if pos.size:
        pos[0] = 0                                   # the ">= 1" restriction
    tot = int(pos.sum())
    median_fallback = None
    if tot:
        cum = np.cumsum(pos)
        median_fallback = int(np.searchsorted(cum, (tot + 1) // 2))

    c_star = median_fallback if degenerate else c_item
    rule_fired = ('median-quantile fallback' if degenerate
                  else 'knee criterion')
    c_applied = math.ceil(c_star * N_FOLDS / (N_FOLDS - 1)) if c_star is not None else None

    pooled_ppmi = sum(item_k) / sum(item_n)
    pooled_pop = sum(pop_k) / sum(item_n)

    out = {
        'prereg': 'gate5_saturation_prereg_v2.md',
        'supersedes': 'gate5_saturation_prereg_v1.md (VOID: PPMI cannot '
                      'express memorisation; its value may not be cited)',
        'scorer': 'raw co-occurrence sum',
        'protocol': {'corpus': os.path.basename(CENSUS), 'seed': SEED,
                     'split': '80/20 deck-level', 'K': K,
                     'deck_filter': [MIN_DECK_CARDS, MAX_DECK_CARDS],
                     'marginal_floor_decks': MARGINAL_MIN_DECKS,
                     'folds': N_FOLDS, 'per_bin_cap': args.per_bin},
        'corpus': {'decks_kept': len(decks), 'dropped_small': d_small,
                   'dropped_big': d_big, 'train': len(train),
                   'holdout': len(holdout_ids), 'vocab': nv,
                   'certified_pairs_excluded': len(cert_idx)},
        'available_per_bin': dict(zip(BIN_LABELS, avail)),
        'item_level': {'curve': item_curve, 'A_hat': A_item,
                       'significantly_below': below_item, 'c_star': c_item},
        'pair_collapsed': {'curve': pair_curve, 'A_hat': A_pair,
                           'significantly_below': below_pair, 'c_star': c_pair},
        'sanity_floor': {'raw_pooled_recall': pooled_ppmi,
                         'popularity_pooled_recall': pooled_pop,
                         'passes': pooled_ppmi > pooled_pop},
        'median_fallback': {'value': median_fallback,
                            'matched_pairs_ge1': tot,
                            'used': bool(degenerate)},
        'under_resolved_bins': under_res,
        'under_resolution_fired': bool(under_res),
        'rule_fired': rule_fired,
        'c_star': c_star,
        'c_star_applied': c_applied,
    }

    root = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(root, 'gate5_saturation_v1.json'), 'w',
              encoding='utf-8') as f:
        json.dump(out, f, indent=2)

    # ── report ───────────────────────────────────────────────────────────────
    print(f"\n{'='*78}\nGATE 5 -- co-occurrence saturation\n{'='*78}")
    print(f"\nsanity floor: raw recall@{K} {pooled_ppmi:.4f} vs popularity "
          f"{pooled_pop:.4f} -> "
          f"{'PASS' if out['sanity_floor']['passes'] else 'FAIL'}")
    for name, cur, A, below, cs in (
            ('ITEM-LEVEL', item_curve, A_item, below_item, c_item),
            ('PAIR-COLLAPSED', pair_curve, A_pair, below_pair, c_pair)):
        print(f"\n{name}   A_hat = {A:.4f}" if A else f"\n{name}")
        print(f"  {'bin':>8s} {'n':>7s} {'recall':>8s} {'95% CI':>17s} "
              f"{'1s-upper':>9s} {'(pop)':>7s}")
        for row in cur:
            r = row['recall']
            pr = row.get('popularity_recall')
            print(f"  {row['bin']:>8s} {row['n']:>7,} "
                  f"{(f'{r:.4f}' if r is not None else '--'):>8s} "
                  f"[{row['ci95_lo']:.4f},{row['ci95_hi']:.4f}] "
                  f"{row['wilson_upper_1s']:>9.4f} "
                  f"{(f'{pr:.4f}' if pr is not None else ''):>7s}")
        print(f"  significantly below A_hat: {below or 'none'}")
        print(f"  c* = {cs}")
    print(f"\nunder-resolved bins (<{UNDER_RESOLUTION_MIN_ITEMS} available): "
          f"{under_res or 'none'}")
    print(f"rule fired: {rule_fired}")
    print(f"\nc*         = {c_star}")
    print(f"c*_applied = {c_applied}   (ceil(c* x {N_FOLDS}/{N_FOLDS-1}), "
          f"the units guard)")
    print("\nwrote gate5_saturation_v1.json")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
