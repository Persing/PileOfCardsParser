"""ARM-2 PILOT -- score the [P-18] items and produce p0 and p0_UCL.

This is the measurement the whole gate now waits on. It produces exactly one
number that matters, p0_UCL, and [P-9] turns that into n_min.

WHAT IS AND IS NOT REGISTERED HERE. Every rule below was frozen before any hit
existed (fresh_concentration_criterion_v1.md section 1, pilot_prereg_v1.md):

  [P-4]   recall@10, masked-item level, CI-legal candidate pool
  [P-16]  the pool is the 3,356 >=20-training-deck vocabulary; commanders have
          index rows so the DeckTower can see them but are NEVER candidates
  [P-18]  the items, already generated and persisted
  [P-19]  ICC(1,1), one-way random effects, unequal-cluster corrected
  [P-21]  p0_UCL is the Wilson one-sided 95% upper limit at n_eff =
          n_items / DEFF_pilot, NEVER at the raw item count

[P-21] IS THE POINT OF THIS FILE'S ARITHMETIC. The 9,045 items cluster by deck;
items from one deck share a commander, a colour identity and a candidate pool,
so they are not independent. A naive item-count Wilson UCL is too tight, which
biases p0_UCL low, n_min low, and the verdict LIVE-ward. That is the same
asymmetric direction as [P-20], and it is the [P-13] pseudo-replication lesson
applied one level down.

Run:  python pilot_eval_arm2.py
"""
import collections
import json
import math
import os
import sys

import numpy as np

import gate_artifacts as GA
from gate1_deck_density import ORACLE
from gate2_edge_lift import load_identity
from gate5_cooccur_saturation import wilson_upper
from pilot_harness import (load_split_full, build_pool, build_index,
                           ITEMS_PATH, K, ITEMS_PER_DECK)

MS = os.path.abspath(os.path.join(os.path.dirname(ORACLE), '..'))
if MS not in sys.path:
    sys.path.insert(0, MS)

CKPT = 'pilot_arm2_model.pt'
OUT_HITS = 'pilot_hits_v1.jsonl'
OUT_JSON = 'pilot_arm2_v1.json'


def icc_one_way(groups):
    """[P-19]: ICC(1,1), one-way random effects, unequal cluster sizes.

    groups: list of lists of 0/1 hits. Returns (icc, mbar, m0, k, N).
    Truncated at 0, which is the conservative truncation in both of [P-19]'s
    uses -- it cannot manufacture a design effect that shrinks n_eff.
    """
    groups = [g for g in groups if len(g) > 0]
    k = len(groups)
    N = sum(len(g) for g in groups)
    if k < 2 or N <= k:
        return 0.0, (N / k if k else 0.0), 0.0, k, N
    grand = sum(sum(g) for g in groups) / N
    msb = sum(len(g) * (np.mean(g) - grand) ** 2 for g in groups) / (k - 1)
    msw = sum(sum((x - np.mean(g)) ** 2 for x in g) for g in groups) / (N - k)
    m0 = (N - sum(len(g) ** 2 for g in groups) / N) / (k - 1)
    if m0 <= 0 or (msb + (m0 - 1) * msw) == 0:
        return 0.0, N / k, m0, k, N
    icc = (msb - msw) / (msb + (m0 - 1) * msw)
    return max(0.0, float(icc)), N / k, float(m0), k, N


def main(argv):
    import torch
    from model import Recommender

    ident = load_identity()
    train, hold = load_split_full()
    pool = build_pool(train)
    index, row = build_index(pool, train + hold, ident)
    n_pool = len(pool)

    text = torch.from_numpy(np.load('pilot_text_emb.npy'))
    struct = torch.from_numpy(np.load('pilot_struct_arm2.npy'))
    ck = torch.load(CKPT, map_location='cpu', weights_only=False)
    assert ck['d_struct'] == struct.shape[1], 'checkpoint/struct mismatch'
    assert ck['n_pool'] == n_pool, 'checkpoint/pool mismatch'
    m = Recommender(text, struct, d_model=ck['d_model'], n_layers=ck['n_layers'],
                    n_heads=ck['n_heads'], p_drop=ck['dropout'])
    m.load_state_dict(ck['model_state'])
    m.eval()
    print(f'arm 2 loaded: d_struct {ck["d_struct"]}, '
          f'loss {ck["train_loss_first"]:.4f} -> {ck["train_loss_final"]:.4f}')

    with torch.no_grad():
        table = m.card_table()                       # (n_index, d_model)
    pool_tab = table[:n_pool]                        # candidates only, [P-16]

    #: candidate colour identity, pool rows only
    card_ci = np.array([ident.get(n, 0) for n in pool], dtype=np.int64)

    items = [json.loads(l) for l in open(ITEMS_PATH, encoding='utf-8')]
    print(f'scoring {len(items):,} [P-18] items ...', flush=True)

    hits, by_deck = [], collections.defaultdict(list)
    with torch.no_grad():
        for n, it in enumerate(items):
            ctx_names = it['context']
            cmd = it['commander']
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
            z = m.encode_deck(cidx, pad, cmask)          # (1, d)
            scores = (pool_tab @ z[0]).numpy()

            # [P-4] candidate pool: CI-legal, not already in context, target
            # re-admitted -- gate5_cooccur_saturation.py:385-397
            elig = (card_ci & ~it['ci']) == 0
            for c in ctx_names:
                r = row.get(c)
                if r is not None and r < n_pool:
                    elig[r] = False
            t = row[it['target']]
            assert t < n_pool, 'target outside the candidate pool'
            elig[t] = True
            s = np.where(elig, scores, -np.inf)
            rank = int((s > s[t]).sum()) + 1
            hit = int(rank <= K)
            hits.append({'item_id': it['item_id'], 'deck_id': it['deck_id'],
                         'target': it['target'], 'rank': rank, 'hit': hit,
                         'n_eligible': int(elig.sum())})
            by_deck[it['deck_id']].append(hit)
            if (n + 1) % 2000 == 0:
                print(f'  {n+1:,}/{len(items):,}', flush=True)

    k_hits = sum(h['hit'] for h in hits)
    n_items = len(hits)
    p0 = k_hits / n_items
    naive_ucl = wilson_upper(k_hits, n_items)

    # ── [P-21] clustering correction ─────────────────────────────────────────
    icc, mbar, m0, n_clusters, _N = icc_one_way(list(by_deck.values()))
    deff = 1.0 + (ITEMS_PER_DECK - 1) * icc
    n_eff = n_items / deff
    p0_ucl = wilson_upper(p0 * n_eff, n_eff)

    print()
    print('=' * 70)
    print('ARM-2 PILOT -- p0 ON BULK HOLDOUT')
    print('=' * 70)
    print(f'  items                 {n_items:,} over {n_clusters:,} decks')
    print(f'  recall@{K}             {p0:.4f}  ({k_hits:,} hits)')
    print(f'  median eligible pool  {int(np.median([h["n_eligible"] for h in hits])):,}')
    print(f'  [P-19] ICC_deck       {icc:.4f}   (m0 {m0:.2f}, mbar {mbar:.2f})')
    print(f'  [P-21] DEFF_pilot     {deff:.4f}  -> n_eff {n_eff:,.0f}')
    print(f'  p0_UCL (clustered)    {p0_ucl:.5f}')
    print(f'  p0_UCL (naive, NOT used) {naive_ucl:.5f}')
    print('=' * 70)

    with open(OUT_HITS, 'w', encoding='utf-8', newline='\n') as f:
        for h in hits:
            f.write(json.dumps(h, sort_keys=True) + '\n')

    GA.publish_derived(
        OUT_JSON, [],
        'Arm-2 pilot on bulk holdout under the frozen section 1 protocol: '
        'recall@10 at the masked-item level over the [P-16] candidate pool, '
        'with the [P-21] deck-clustering correction applied to the Wilson '
        'one-sided 95% upper limit. Supplies p0_UCL to [P-9].',
        payload_key='pairs',
        n_items=n_items, n_decks=n_clusters, k_hits=k_hits, p0=p0,
        icc_deck=icc, m0=m0, mbar=mbar, deff_pilot=deff, n_eff=n_eff,
        p0_ucl=p0_ucl, p0_ucl_naive_not_used=naive_ucl,
        k=K, items_per_deck=ITEMS_PER_DECK,
        train_loss_first=ck['train_loss_first'],
        train_loss_final=ck['train_loss_final'])
    print(f'wrote {OUT_HITS} and {OUT_JSON}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
