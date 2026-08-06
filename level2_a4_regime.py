"""A4 -- the regime-consistent p0, measured PAIRED within model (A28).

Run under the isolated .venv-gpu interpreter:

    .venv-gpu/Scripts/python.exe level2_a4_regime.py

THE MEASUREMENT A20's GATE ITEM 2 ASKS FOR. The 530 bar descends from a p0
measured under [P-18]'s CURRICULUM on bulk items; the certified-pair items use
A1's WHOLE-DECK context. A bar and a ceiling denominated in different context
regimes cannot be compared, and A4 registered that the discordance bound must
be built from p0 measured in the regime the experiment will actually use.

WHY PAIRED (A28.3). Each trained model is scored under BOTH regimes on the SAME
9,045 [P-18] items, so the regime multiplier m is a within-model ratio and the
seed lottery -- +-12% per A14 -- cancels out of the ratio instead of being
propagated into it. An unpaired comparison against the registered p0_UCL would
confound the two effects, and the seed effect is large enough to swamp the
regime effect it is meant to isolate.

REGISTERED PREDICTION, on record before this ran: m in [1.4, 2.0], expected
outcome FRAGILE-FRONTIER, since the post-haircut survivable value at four seeds
is m <= 1.143 (A25). The prediction is A25's, registered before this design
existed, and is not revised here.

Run:  .venv-gpu/Scripts/python.exe level2_a4_regime.py
"""
import collections
import json
import os
import sys

import numpy as np

import gate_artifacts as GA
from gate1_deck_density import ORACLE
from gate2_edge_lift import load_identity
from gate5_cooccur_saturation import wilson_upper
from pilot_harness import (load_split_full, build_pool, build_index,
                           ITEMS_PATH, K, ITEMS_PER_DECK)
from pilot_eval_arm2 import icc_one_way
import level2_step1b_subsample as S
from level2_device_arm import train_on   # device-aware; the
# replicates' train_seeded is the CPU trainer and leaves the model's
# text_emb/struct buffers on CPU, which cannot take CUDA indices.

MS = os.path.abspath(os.path.join(os.path.dirname(ORACLE), '..'))
if MS not in sys.path:
    sys.path.insert(0, MS)

SEEDS = (42, 43, 44, 45)          # A17 default, A28.4
OUT = 'level2_a4_regime_v1.json'


def score(dev, m, torch, items, deck_cards, row, n_pool, card_ci, regime):
    """One arm. `regime` selects the CONTEXT only -- everything else identical."""
    with torch.no_grad():
        pool_tab = m.card_table()[:n_pool]
    hits, by_deck = [], collections.defaultdict(list)
    with torch.no_grad():
        for it in items:
            if regime == 'whole_deck':
                # A1: all deck cards holding an index row, minus the target
                ctx_names = [c for c in deck_cards[it['deck_id']]
                             if c != it['target'] and c in row]
            else:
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
            z = m.encode_deck(cidx.to(dev), pad.to(dev), cmask.to(dev))
            scores = (pool_tab @ z[0]).cpu().numpy()
            elig = (card_ci & ~it['ci']) == 0
            for c in ctx_names:
                r = row.get(c)
                if r is not None and r < n_pool:
                    elig[r] = False
            t = row[it['target']]
            elig[t] = True
            s = np.where(elig, scores, -np.inf)
            hit = int(int((s > s[t]).sum()) + 1 <= K)
            hits.append(hit)
            by_deck[it['deck_id']].append(hit)
    n, k = len(hits), sum(hits)
    p0 = k / n
    icc, *_ = icc_one_way(list(by_deck.values()))
    deff = 1.0 + (ITEMS_PER_DECK - 1) * icc
    neff = n / deff
    return {'p0': p0, 'k_hits': k, 'n_items': n, 'icc_deck': icc,
            'deff': deff, 'n_eff': neff,
            'p0_ucl': wilson_upper(p0 * neff, neff)}


def main(argv):
    import torch
    if not torch.cuda.is_available():
        raise SystemExit('run under .venv-gpu')
    dev = torch.device('cuda')

    ident = load_identity()
    train, hold = load_split_full()
    pool = build_pool(train)
    index, row = build_index(pool, train + hold, ident)
    n_pool = len(pool)
    text = torch.from_numpy(np.load('pilot_text_emb.npy'))
    struct = torch.from_numpy(np.load('pilot_struct_arm2.npy'))
    card_ci = np.array([ident.get(n, 0) for n in pool], dtype=np.int64)
    items = [json.loads(l) for l in open(ITEMS_PATH, encoding='utf-8')]
    deck_cards = {d['deck_id']: d['cards'] for d in hold}
    print(f'device {torch.cuda.get_device_name(0)}  |  {len(items):,} [P-18] '
          f'items  |  seeds {SEEDS}\n')

    rows = []
    for seed in SEEDS:
        print(f'=== seed {seed}: training 1.00x ...', flush=True)
        m, tr = train_on(dev, train, text, struct, row, ident, torch, seed)
        cur = score(dev, m, torch, items, deck_cards, row, n_pool, card_ci,
                    'P18_curriculum')
        who = score(dev, m, torch, items, deck_cards, row, n_pool, card_ci,
                    'whole_deck')
        ratio = who['p0_ucl'] / cur['p0_ucl']
        rows.append({'seed': seed, 'curriculum': cur, 'whole_deck': who,
                     'm_paired': ratio, 'loss_final': tr['loss_final']})
        print(f'  curriculum p0 {cur["p0"]:.4f}  p0_UCL {cur["p0_ucl"]:.5f}')
        print(f'  whole-deck p0 {who["p0"]:.4f}  p0_UCL {who["p0_ucl"]:.5f}')
        print(f'  PAIRED m = {ratio:.4f}', flush=True)

    ms = [r['m_paired'] for r in rows]
    m_mean = sum(ms) / len(ms)
    m_sd = (sum((x - m_mean) ** 2 for x in ms) / (len(ms) - 1)) ** 0.5
    wd_ucl = [r['whole_deck']['p0_ucl'] for r in rows]

    print('\n' + '=' * 72)
    print('A4 RESULT -- regime multiplier, paired within model')
    print('=' * 72)
    print(f'  m per seed : {[round(x, 4) for x in ms]}')
    print(f'  m mean     : {m_mean:.4f}   sd {m_sd:.4f}   '
          f'range {min(ms):.4f}-{max(ms):.4f}')
    print(f'  whole-deck p0_UCL mean: {sum(wd_ucl)/len(wd_ucl):.5f}')
    print(f'\n  registered prediction (A25): m in [1.4, 2.0]')
    print(f'  post-haircut survivable at 4 seeds (A25): m <= 1.143')
    hit = 1.4 <= m_mean <= 2.0
    verdict = ('FRAGILE-FRONTIER expected' if m_mean > 1.143
               else 'REOPENING-CONDITION survives')
    print(f'  prediction {"HIT" if hit else "MISSED"};  m = {m_mean:.3f} -> {verdict}')
    print('=' * 72)

    GA.publish_derived(
        OUT, [[r['seed'], r['m_paired'], r['whole_deck']['p0_ucl']] for r in rows],
        'A4 gate item 2: the regime-consistent p0, measured PAIRED within model '
        'per A28 on the frozen [P-18] bulk items. Triple (whole_deck, CUDA, '
        '4-seed). The regime multiplier m is a within-model ratio so the seed '
        'lottery cancels out of it.',
        payload_key='claims',
        regime='whole_deck', device=torch.cuda.get_device_name(0),
        seed_policy='4-seed (42-45)', seeds=list(SEEDS),
        rows=rows, m_per_seed=ms, m_mean=m_mean, m_sd=m_sd,
        m_range=[min(ms), max(ms)],
        whole_deck_p0_ucl_mean=sum(wd_ucl) / len(wd_ucl),
        registered_prediction='m in [1.4, 2.0], FRAGILE-FRONTIER expected (A25)',
        prediction_hit=hit,
        survivable_4seed=1.143, implied_verdict=verdict)
    print(f'\nwrote {OUT}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
