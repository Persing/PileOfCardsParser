"""LEVEL 2 STEP 1b REPLICATES -- Amendment 4 A8's noise floor on the 0.495 segment.

A8 registers this as a PRECONDITION of filling [Q-3]. The load-bearing claim is
"steepest segment last, no saturation in sight", which is what turns "headwind
confirmed" into "headwind STEEPENING" -- a term in A10's synthesis. It rests on
one seed per fraction, and training is bit-for-bit deterministic, so replication
requires DIFFERENT SEEDS rather than reruns.

WHAT VARIES AND WHAT DOES NOT, per A8:

  varies      the training seed -- torch init, MaskingDeckDataset masking,
              and DataLoader shuffle order
  FIXED       the deck subsample, held at its seed-42 nested prefix
  FIXED       pool and index at the 1x vocabulary ([Q-3], A5)
  FIXED       the [P-18] holdout item set and the candidate rule

So the spread this produces bounds TRAINING noise and NOT sampling noise at
fixed k. Bounding the latter needs re-drawn subsamples, which destroys the
nested design that removes between-fraction variance. The interval is therefore
a LOWER bound on total uncertainty -- anti-conservative in the usual direction,
and named as such in A8 rather than discovered later.

Run:  python level2_step1b_replicates.py
"""
import json
import os
import sys
import time

import numpy as np

import gate_artifacts as GA
from gate1_deck_density import ORACLE
from gate2_edge_lift import load_identity
from pilot_harness import (load_split_full, build_pool, build_index,
                           ITEMS_PATH, SEED)
from pilot_train_arm2 import (build_training_decks, EPOCHS, BATCH, LR, WD,
                              TEMP, D_MODEL, N_LAYERS, N_HEADS, DROPOUT)
import level2_step1b_subsample as S

MS = os.path.abspath(os.path.join(os.path.dirname(ORACLE), '..'))
if MS not in sys.path:
    sys.path.insert(0, MS)

#: A8: the endpoints of the load-bearing segment, three extra seeds each.
ENDPOINTS = (0.75, 1.00)
EXTRA_SEEDS = (43, 44, 45)
OUT_JSON = 'level2_replicates_v1.json'


def train_seeded(sub, text, struct, row, ident, torch, seed, epochs=EPOCHS):
    """S.train_one with the training seed lifted out. Subsample unchanged."""
    from torch.utils.data import DataLoader
    from model import Recommender
    from data import MaskingDeckDataset, collate_masked_batch
    from loss import info_nce_in_batch

    decks, _ = build_training_decks(sub, row, ident)
    torch.manual_seed(seed)
    m = Recommender(text, struct, d_model=D_MODEL, n_layers=N_LAYERS,
                    n_heads=N_HEADS, p_drop=DROPOUT)
    opt = torch.optim.AdamW(m.parameters(), lr=LR, weight_decay=WD)
    ds = MaskingDeckDataset(decks, few_frac=0.5, few_max=12, seed=seed)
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
    m.eval()
    return m, {'loss_first': first, 'loss_final': avg, 'train_s': time.time() - t0}


def main(argv):
    import torch

    ident = load_identity()
    train, hold = load_split_full()
    pool = build_pool(train)
    index, row = build_index(pool, train + hold, ident)
    n_pool = len(pool)
    text = torch.from_numpy(np.load('pilot_text_emb.npy'))
    struct = torch.from_numpy(np.load('pilot_struct_arm2.npy'))
    card_ci = np.array([ident.get(n, 0) for n in pool], dtype=np.int64)
    items = [json.loads(l) for l in open(ITEMS_PATH, encoding='utf-8')]
    subs = S.subsamples(train)                       # seed-42 nested prefixes

    # the seed-42 points already measured, carried in as the fourth replicate
    base = GA.load_derived('level2_subsample_v1.json')['rows']
    runs = []
    for f in ENDPOINTS:
        runs.append({'fraction': f, 'seed': SEED,
                     'p0': base[f'{f:.2f}']['p0'],
                     'p0_ucl': base[f'{f:.2f}']['p0_ucl'],
                     'icc_deck': base[f'{f:.2f}']['icc_deck'],
                     'loss_final': base[f'{f:.2f}']['loss_final'],
                     'source': 'level2_subsample_v1.json'})

    for f in ENDPOINTS:
        for seed in EXTRA_SEEDS:
            print(f'\n=== fraction {f:.2f}  seed {seed} '
                  f'({len(subs[f]):,} decks, subsample FIXED) ...', flush=True)
            m, tr = train_seeded(subs[f], text, struct, row, ident, torch, seed)
            ev = S.evaluate(m, items, torch, row, n_pool, card_ci)
            print(f'  p0 {ev["p0"]:.4f}  p0_UCL {ev["p0_ucl"]:.5f}  '
                  f'loss {tr["loss_final"]:.4f}  ({tr["train_s"]:.0f}s)',
                  flush=True)
            runs.append({'fraction': f, 'seed': seed, 'p0': ev['p0'],
                         'p0_ucl': ev['p0_ucl'], 'icc_deck': ev['icc_deck'],
                         'loss_final': tr['loss_final'], 'source': 'replicate'})

    import math
    stats = {}
    for f in ENDPOINTS:
        ps = [r['p0'] for r in runs if r['fraction'] == f]
        mean = sum(ps) / len(ps)
        sd = math.sqrt(sum((p - mean) ** 2 for p in ps) / (len(ps) - 1))
        stats[f'{f:.2f}'] = {'n_seeds': len(ps), 'p0_mean': mean, 'p0_sd': sd,
                             'p0_min': min(ps), 'p0_max': max(ps),
                             'p0_values': sorted(ps)}

    lo, hi = f'{ENDPOINTS[0]:.2f}', f'{ENDPOINTS[1]:.2f}'
    k_lo, k_hi = len(subs[ENDPOINTS[0]]), len(subs[ENDPOINTS[1]])
    lr_ = math.log(k_hi / k_lo)
    seg_point = math.log(stats[hi]['p0_mean'] / stats[lo]['p0_mean']) / lr_
    seg_min = math.log(stats[hi]['p0_min'] / stats[lo]['p0_max']) / lr_
    seg_max = math.log(stats[hi]['p0_max'] / stats[lo]['p0_min']) / lr_

    print('\n' + '=' * 74)
    print('A8 REPLICATES -- noise floor on the load-bearing 0.495 segment')
    print('=' * 74)
    for f in ENDPOINTS:
        s = stats[f'{f:.2f}']
        print(f'  {f:.2f}x  n={s["n_seeds"]}  p0 mean {s["p0_mean"]:.5f}  '
              f'sd {s["p0_sd"]:.5f}  range {s["p0_min"]:.4f}-{s["p0_max"]:.4f}')
    print(f'\n  segment slope, seed-42 point estimate : 0.495')
    print(f'  segment slope on replicate MEANS       : {seg_point:.3f}')
    print(f'  segment slope worst-case span          : {seg_min:.3f} .. {seg_max:.3f}')
    prior = [0.188, 0.050]
    verdict = ('CURVATURE -- the span clears the earlier segments'
               if seg_min > max(prior) else
               'JITTER -- the span reaches the earlier segments, "steepening" '
               'weakens to "confirmed but flat" per A10')
    print(f'  earlier segments were {prior}')
    print(f'  A10 verdict: {verdict}')
    print('=' * 74)

    GA.publish_derived(
        OUT_JSON, [[r['fraction'], r['seed'], r['p0']] for r in runs],
        'Amendment 4 A8: training-seed replicates at the endpoints of the '
        'load-bearing [Q-3] segment. Deck subsample held FIXED at its seed-42 '
        'nested prefix, so this bounds TRAINING noise only and is a LOWER '
        'bound on total uncertainty.',
        payload_key='claims',
        runs=runs, stats=stats, endpoints=list(ENDPOINTS),
        extra_seeds=list(EXTRA_SEEDS),
        segment_slope_seed42=0.495, segment_slope_means=seg_point,
        segment_slope_span=[seg_min, seg_max],
        earlier_segments=prior, a10_verdict=verdict,
        bounds='training noise only; sampling noise at fixed k NOT bounded')
    print(f'\nwrote {OUT_JSON}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
