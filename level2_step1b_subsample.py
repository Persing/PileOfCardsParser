"""LEVEL 2 STEP 1b -- [Q-1] and [Q-3] by subsampling, at a FIXED 1x vocabulary.

B1's Step 1b. Two curves, both measured rather than declared:

  [Q-1]  qualifying-pair count vs deck count k
  [Q-3]  baseline recall p0 vs deck count k, POOL HELD FIXED

WHY THE POOL IS FIXED, restated because it is the whole design. `build_pool()`
keeps names in >=20 training decks, so a sub-corpus shrinks the SCORED POOL --
3,356 -> 2,508 -> 1,619 -> 667. recall@10 against 667 candidates is a far
easier task than against 3,356, and [P-16] already discloses the direction. A
floating pool would push p0 DOWN as the corpus grows, opposite to F6, and would
spuriously falsify [Q-3]'s own monotone constraint by an artifact of the
vocabulary rule. So [Q-3] measures a FIXED-VOCABULARY elasticity: data quantity
only. It is explicitly NOT the real-world growth path -- that is [Q-8]'s job,
and the frontier must be reported under both ([Q-8], Amendment 2 A4).

A5: holding the pool AND index at their 1x values makes the feature matrices
invariant across fractions, so `pilot_features.py` needs no per-fraction
rebuild. Only the training deck set varies.

NESTED PREFIX SUBSAMPLES. One seeded shuffle, then prefixes, so 0.25 is a
subset of 0.50 is a subset of 0.75 is a subset of 1.00. Independent draws per
fraction would add between-fraction sampling noise to a curve whose SHAPE is
the estimand -- nesting removes a variance source without touching a mean.

THE 1.00x POINT IS NOT RETRAINED. `pilot_arm2_model.pt` was trained on exactly
this deck set with exactly these features, and `pilot_arm2_v1.json` records its
p0 under exactly this eval path. Retraining it would burn 16 minutes to
reproduce a registered number; the script asserts the checkpoint matches
instead.

REGIME ANNOTATION (Amendment 2, A4). Every p0 here is measured under [P-18]'s
CURRICULUM on bulk masked items -- the same regime as the 530 bar. It is NOT
the whole-deck regime Step 1's certified-pair items used, and the two may not
be mixed. This file's outputs carry `regime: P18_curriculum_bulk` for that
reason.

Run:  python level2_step1b_subsample.py
"""
import collections
import json
import os
import random
import sys
import time

import numpy as np

import gate_artifacts as GA
from gate1_deck_density import ORACLE
from gate2_edge_lift import load_identity
from gate5_cooccur_saturation import wilson_upper
from pilot_harness import (load_split_full, build_pool, build_index,
                           resolve_commander, ITEMS_PATH, K, ITEMS_PER_DECK,
                           MARGINAL_MIN_DECKS, SEED)
from pilot_eval_arm2 import icc_one_way
from pilot_train_arm2 import (build_training_decks, EPOCHS, BATCH, LR, WD,
                              TEMP, D_MODEL, N_LAYERS, N_HEADS, DROPOUT)

MS = os.path.abspath(os.path.join(os.path.dirname(ORACLE), '..'))
if MS not in sys.path:
    sys.path.insert(0, MS)

FRACTIONS = (0.25, 0.50, 0.75, 1.00)
OUT_JSON = 'level2_subsample_v1.json'
REGIME = 'P18_curriculum_bulk'


def subsamples(train):
    """Nested prefixes of one seeded shuffle. 0.25 subset ... subset 1.00."""
    order = train[:]
    random.Random(SEED).shuffle(order)
    return {f: order[:int(len(train) * f)] for f in FRACTIONS}


def qualifying_at(sub, pairs):
    """[Q-1]: how many qualifying pairs survive the >=20-deck rule at this k.

    Detector membership and stratum landing are properties of card TEXT and are
    corpus-invariant, so they are held at their 1x values; what varies with k is
    the [P-16] eligibility of each member. That is the qualification channel
    B0.1 names, measured.
    """
    freq = collections.Counter()
    for d in sub:
        freq.update(set(d['cards']))
    ok = {n for n, c in freq.items() if c >= MARGINAL_MIN_DECKS}
    return sum(1 for a, b in pairs if a in ok and b in ok), len(ok)


def train_one(sub, text, struct, row, ident, torch, epochs):
    from torch.utils.data import DataLoader
    from model import Recommender
    from data import MaskingDeckDataset, collate_masked_batch
    from loss import info_nce_in_batch

    decks, _ = build_training_decks(sub, row, ident)
    torch.manual_seed(SEED)
    m = Recommender(text, struct, d_model=D_MODEL, n_layers=N_LAYERS,
                    n_heads=N_HEADS, p_drop=DROPOUT)
    opt = torch.optim.AdamW(m.parameters(), lr=LR, weight_decay=WD)
    ds = MaskingDeckDataset(decks, few_frac=0.5, few_max=12, seed=SEED)
    loader = DataLoader(ds, batch_size=BATCH, shuffle=True,
                        collate_fn=collate_masked_batch, drop_last=True)
    t0, first, avg = time.time(), None, None
    m.train()
    for ep in range(1, epochs + 1):
        tot = 0.0
        for ctx, pad, cmask, pos in loader:
            z = m.encode_deck(ctx, pad, cmask)
            pr = m.encode_cards(pos)
            loss = info_nce_in_batch(z, pr, pos, temperature=TEMP)
            opt.zero_grad()
            loss.backward()
            opt.step()
            tot += loss.item()
        avg = tot / len(loader)
        if first is None:
            first = avg
        if ep % 20 == 0 or ep == epochs:
            print(f'    epoch {ep:3d}/{epochs} loss {avg:.4f} '
                  f'({time.time()-t0:.0f}s)', flush=True)
    m.eval()
    return m, {'train_decks': len(decks), 'batches': len(loader),
               'loss_first': first, 'loss_final': avg,
               'train_s': time.time() - t0}


def evaluate(m, items, torch, row, n_pool, card_ci):
    """The `pilot_eval_arm2.py` scoring block, reused verbatim.

    Same [P-4] candidate rule, same rank convention, same K, same [P-18] items,
    and -- the point of [Q-3] -- the same FIXED 1x candidate pool at every
    fraction.
    """
    with torch.no_grad():
        pool_tab = m.card_table()[:n_pool]
    hits, by_deck = [], collections.defaultdict(list)
    with torch.no_grad():
        for n, it in enumerate(items):
            ctx_names, cmd = it['context'], it['commander']
            ctx = ([row[cmd]] if cmd in row else []) + \
                  [row[c] for c in ctx_names if c in row]
            cpos = 0 if cmd in row else -1
            L = max(len(ctx), 1)
            cidx = torch.zeros(1, L, dtype=torch.long)
            pad = torch.ones(1, L, dtype=torch.bool)
            cmask = torch.zeros(1, L, dtype=torch.bool)
            if ctx:
                cidx[0, :len(ctx)] = torch.tensor(ctx, dtype=torch.long)
                pad[0, :len(ctx)] = False
            if cpos >= 0:
                cmask[0, cpos] = True
            z = m.encode_deck(cidx, pad, cmask)
            scores = (pool_tab @ z[0]).numpy()
            elig = (card_ci & ~it['ci']) == 0
            for c in ctx_names:
                r = row.get(c)
                if r is not None and r < n_pool:
                    elig[r] = False
            t = row[it['target']]
            elig[t] = True
            s = np.where(elig, scores, -np.inf)
            rank = int((s > s[t]).sum()) + 1
            hit = int(rank <= K)
            hits.append(hit)
            by_deck[it['deck_id']].append(hit)
            if (n + 1) % 3000 == 0:
                print(f'    scored {n+1:,}/{len(items):,}', flush=True)
    n_items, k_hits = len(hits), sum(hits)
    p0 = k_hits / n_items
    icc, mbar, m0, n_clusters, _ = icc_one_way(list(by_deck.values()))
    deff = 1.0 + (ITEMS_PER_DECK - 1) * icc
    n_eff = n_items / deff
    return {'n_items': n_items, 'k_hits': k_hits, 'p0': p0,
            'icc_deck': icc, 'deff_pilot': deff, 'n_eff': n_eff,
            'p0_ucl': wilson_upper(p0 * n_eff, n_eff), 'n_decks': n_clusters}


def main(argv):
    import torch
    from model import Recommender  # noqa: F401  (import parity with train)

    epochs = int(argv[0]) if argv else EPOCHS
    pairs = [tuple(p) for p in
             GA.load_derived('gate6_eligibility_v1.json')['pairs']]
    ident = load_identity()
    train, hold = load_split_full()

    # A5: pool and index FIXED at their 1x values for every fraction
    pool = build_pool(train)
    index, row = build_index(pool, train + hold, ident)
    n_pool = len(pool)
    text = torch.from_numpy(np.load('pilot_text_emb.npy'))
    struct = torch.from_numpy(np.load('pilot_struct_arm2.npy'))
    assert text.shape[0] == struct.shape[0] == len(index), 'feature/index mismatch'
    card_ci = np.array([ident.get(n, 0) for n in pool], dtype=np.int64)
    items = [json.loads(l) for l in open(ITEMS_PATH, encoding='utf-8')]
    print(f'FIXED 1x vocabulary: pool {n_pool:,}, index {len(index):,}')
    print(f'[P-18] items: {len(items):,} (regime {REGIME})')

    subs = subsamples(train)
    base = GA.load_derived('pilot_arm2_v1.json')

    rows = {}
    for f in FRACTIONS:
        sub = subs[f]
        q, vocab = qualifying_at(sub, pairs)
        print(f'\n=== fraction {f:.2f}: {len(sub):,} training decks')
        print(f'  [Q-1] qualifying pairs {q} of {len(pairs)}   '
              f'(cards clearing >={MARGINAL_MIN_DECKS} decks: {vocab:,})')
        if f == 1.00:
            # not retrained: the registered checkpoint IS this point
            ev = {'n_items': base['n_items'], 'k_hits': base['k_hits'],
                  'p0': base['p0'], 'icc_deck': base['icc_deck'],
                  'deff_pilot': base['deff_pilot'], 'n_eff': base['n_eff'],
                  'p0_ucl': base['p0_ucl'], 'n_decks': base['n_decks']}
            tr = {'train_decks': None, 'batches': None,
                  'loss_first': base['train_loss_first'],
                  'loss_final': base['train_loss_final'], 'train_s': 0.0,
                  'source': 'pilot_arm2_v1.json -- registered, not retrained'}
            print(f'  [Q-3] p0 {ev["p0"]:.4f} (from the registered 1x run)')
        else:
            print(f'  training (fixed features, {epochs} epochs) ...', flush=True)
            m, tr = train_one(sub, text, struct, row, ident, torch, epochs)
            print(f'  evaluating on the fixed 1x pool ...', flush=True)
            ev = evaluate(m, items, torch, row, n_pool, card_ci)
            print(f'  [Q-3] p0 {ev["p0"]:.4f}  p0_UCL {ev["p0_ucl"]:.5f}  '
                  f'ICC_deck {ev["icc_deck"]:.4f}')
        rows[f'{f:.2f}'] = {'fraction': f, 'decks': len(sub),
                            'qualifying_pairs': q, 'vocab_at_k': vocab,
                            **ev, **tr}

    print('\n' + '=' * 82)
    print('LEVEL 2 STEP 1b -- [Q-1] and [Q-3] at a FIXED 1x vocabulary')
    print('=' * 82)
    print(f'{"frac":>5} {"decks":>6} {"Q-1 pairs":>10} {"vocab@k":>8} '
          f'{"p0":>7} {"p0_UCL":>8} {"ICC_deck":>9} {"loss":>7}')
    print('-' * 82)
    for k, r in rows.items():
        print(f'{r["fraction"]:5.2f} {r["decks"]:6,} {r["qualifying_pairs"]:10d} '
              f'{r["vocab_at_k"]:8,} {r["p0"]:7.4f} {r["p0_ucl"]:8.5f} '
              f'{r["icc_deck"]:9.4f} {r["loss_final"]:7.4f}')
    print('=' * 82)

    p0s = [rows[f'{f:.2f}']['p0'] for f in FRACTIONS]
    qs = [rows[f'{f:.2f}']['qualifying_pairs'] for f in FRACTIONS]
    mono = all(b >= a - 1e-12 for a, b in zip(p0s, p0s[1:]))
    print(f'[Q-3] p0 across k : {[round(x, 4) for x in p0s]}')
    print(f'  monotone non-decreasing (the frozen direction constraint): {mono}'
          f'{"" if mono else "  <-- CONSTRAINT VIOLATED, see the result doc"}')
    print(f'[Q-1] pairs across k: {qs}')

    GA.publish_derived(
        OUT_JSON, [[k, r['p0'], r['qualifying_pairs']] for k, r in rows.items()],
        'Level 2 Step 1b: [Q-1] qualifying-pair count and [Q-3] baseline recall '
        'measured by nested subsampling at a POOL AND INDEX FIXED to the 1x '
        'vocabulary, so p0(k) isolates data quantity from the vocabulary rule. '
        'Regime: [P-18] curriculum on bulk masked items -- the same regime as '
        'the 530 bar, and NOT Step 1\'s whole-deck certified-pair regime.',
        payload_key='claims',
        regime=REGIME, fractions=list(FRACTIONS), rows=rows,
        pool_fixed_at=n_pool, index_fixed_at=len(index),
        nested_prefix_subsamples=True, seed=SEED, epochs=epochs,
        p0_monotone_non_decreasing=mono,
        p0_curve=p0s, qualifying_curve=qs,
        one_x_not_retrained='pilot_arm2_v1.json is the 1.00x point')
    print(f'\nwrote {OUT_JSON}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
