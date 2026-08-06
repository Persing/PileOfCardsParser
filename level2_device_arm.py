"""LEVEL 2 DEVICE ARM -- Amendment 5 A12's CUDA comparison.

Run under the ISOLATED `.venv-gpu` interpreter, never the CPU one:

    .venv-gpu/Scripts/python.exe level2_device_arm.py

WHY THIS IS A SEPARATE DRIVER AND NOT A FLAG. `pilot_train_arm2.py`,
`pilot_eval_arm2.py`, `level2_step1b_subsample.py` and MagicSpike's `model.py`
carry NO device handling -- no `.to()`, no `cuda` anywhere. Adding it would
edit code the CPU baseline's bit-for-bit reproduction was established against,
and that baseline is a registered asset. So the shared modules are imported
BYTE-IDENTICAL and this driver moves tensors at the boundary instead.

What is and is not identical across the arms, stated precisely rather than
claimed loosely:

  byte-identical   model.py, data.py, loss.py, pilot_harness.py,
                   gate_artifacts.py, the split, the pool, the index, the
                   [P-18] items, the certified-pair incidence construction,
                   every hyperparameter and every seed
  differs          this driver's train/eval loops, ONLY by device placement

A12's POSITIVE CONTROLS run through byte-identical code on both arms and never
touch a model, so a difference in them is CONTROL-FAILURE -- a broken
environment or a changed input -- and VOIDS the comparison rather than
deciding it.

THE ICC_pair COMPARISON IS DELIBERATELY INFERENCE-ONLY. It loads the
REGISTERED CPU checkpoint and scores it on GPU, so the weights are bit-identical
and any difference is pure inference arithmetic, with zero training variance
folded in. The p0 comparisons are training+inference. Reporting both decomposes
the device effect instead of conflating it.

Run:  .venv-gpu/Scripts/python.exe level2_device_arm.py
"""
import collections
import json
import math
import os
import sys
import time

import numpy as np

import gate_artifacts as GA
from gate1_deck_density import ORACLE
from gate2_edge_lift import load_identity
from gate5_cooccur_saturation import wilson_upper
from pilot_harness import (load_split_full, build_pool, build_index,
                           ITEMS_PATH, K, ITEMS_PER_DECK, MARGINAL_MIN_DECKS,
                           SEED)
from pilot_eval_arm2 import icc_one_way
from pilot_train_arm2 import (build_training_decks, EPOCHS, BATCH, LR, WD,
                              TEMP, D_MODEL, N_LAYERS, N_HEADS, DROPOUT)
import level2_step1b_subsample as S
import level2_step1_icc_pair as S1

MS = os.path.abspath(os.path.join(os.path.dirname(ORACLE), '..'))
if MS not in sys.path:
    sys.path.insert(0, MS)

FRACTIONS = (0.25, 0.50, 0.75, 1.00)
ENDPOINTS = (0.75, 1.00)
EXTRA_SEEDS = (43, 44, 45)
OUT_JSON = 'level2_device_arm_v1.json'


def train_on(dev, sub, text, struct, row, ident, torch, seed, epochs=EPOCHS):
    """S.train_one / replicate train, differing ONLY by device placement."""
    from torch.utils.data import DataLoader
    from model import Recommender
    from data import MaskingDeckDataset, collate_masked_batch
    from loss import info_nce_in_batch

    decks, _ = build_training_decks(sub, row, ident)
    torch.manual_seed(seed)
    m = Recommender(text, struct, d_model=D_MODEL, n_layers=N_LAYERS,
                    n_heads=N_HEADS, p_drop=DROPOUT).to(dev)
    opt = torch.optim.AdamW(m.parameters(), lr=LR, weight_decay=WD)
    ds = MaskingDeckDataset(decks, few_frac=0.5, few_max=12, seed=seed)
    loader = DataLoader(ds, batch_size=BATCH, shuffle=True,
                        collate_fn=collate_masked_batch, drop_last=True)
    t0, first, avg = time.time(), None, None
    m.train()
    for _ in range(epochs):
        tot = 0.0
        for ctx, pad, cmask, pos in loader:
            ctx, pad = ctx.to(dev), pad.to(dev)
            cmask, pos = cmask.to(dev), pos.to(dev)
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


def eval_bulk_on(dev, m, items, torch, row, n_pool, card_ci):
    """S.evaluate, differing ONLY by device placement."""
    with torch.no_grad():
        pool_tab = m.card_table()[:n_pool]
    hits, by_deck = [], collections.defaultdict(list)
    with torch.no_grad():
        for it in items:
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
    n_items, k_hits = len(hits), sum(hits)
    p0 = k_hits / n_items
    icc, mbar, m0, n_clusters, _ = icc_one_way(list(by_deck.values()))
    deff = 1.0 + (ITEMS_PER_DECK - 1) * icc
    n_eff = n_items / deff
    return {'n_items': n_items, 'k_hits': k_hits, 'p0': p0, 'icc_deck': icc,
            'deff_pilot': deff, 'n_eff': n_eff,
            'p0_ucl': wilson_upper(p0 * n_eff, n_eff), 'n_decks': n_clusters}


def icc_pair_on(dev, torch, pairs, ident, train, hold, row, n_pool, card_ci,
                text, struct):
    """Step 1, inference-only: the REGISTERED CPU weights, scored on GPU."""
    from model import Recommender
    inc = S1.build_incidences(hold, pairs, row, n_pool, ident)
    ck = torch.load(S1.CKPT, map_location='cpu', weights_only=False)
    m = Recommender(text, struct, d_model=ck['d_model'], n_layers=ck['n_layers'],
                    n_heads=ck['n_heads'], p_drop=ck['dropout'])
    m.load_state_dict(ck['model_state'])
    m = m.to(dev)
    m.eval()
    with torch.no_grad():
        pool_tab = m.card_table()[:n_pool]
    hits = {}
    with torch.no_grad():
        for i in inc:
            for masked in i['rankable']:
                ctx_names = [c for c in i['rows_present'] if c != masked]
                cmd = i['commander']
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
                elig = (card_ci & ~i['ci']) == 0
                for c in ctx_names:
                    r = row.get(c)
                    if r is not None and r < n_pool:
                        elig[r] = False
                t = row[masked]
                elig[t] = True
                s = np.where(elig, scores, -np.inf)
                hits[(i['deck_id'], i['pair'], masked)] = {
                    'hit': int(int((s > s[t]).sum()) + 1 <= K)}
    train_freq = collections.Counter()
    for d in train:
        train_freq.update(set(d['cards']))
    out = {}
    for reading in ('rankable', 'strict'):
        for rule in ('primary', 'icc_upper', 'icc_lower'):
            sel, exc = S1.select(inc, rule, reading, train_freq)
            r = S1.readout(sel, hits, icc_one_way)
            r['excluded'] = exc
            out[f'{reading}/{rule}'] = r
    return out, len(inc), len({i['pair'] for i in inc})


def main(argv):
    import torch
    if not torch.cuda.is_available():
        raise SystemExit('CUDA unavailable -- run this under .venv-gpu, not '
                         'the CPU interpreter.')
    dev = torch.device('cuda')
    print(f'torch {torch.__version__}  cuda {torch.version.cuda}  '
          f'device {torch.cuda.get_device_name(0)}\n')

    pairs = [tuple(p) for p in
             GA.load_derived('gate6_eligibility_v1.json')['pairs']]
    ident = load_identity()
    train, hold = load_split_full()
    pool = build_pool(train)
    index, row = build_index(pool, train + hold, ident)
    n_pool = len(pool)
    text = torch.from_numpy(np.load('pilot_text_emb.npy'))
    struct = torch.from_numpy(np.load('pilot_struct_arm2.npy'))
    card_ci = np.array([ident.get(n, 0) for n in pool], dtype=np.int64)
    items = [json.loads(l) for l in open(ITEMS_PATH, encoding='utf-8')]
    subs = S.subsamples(train)

    # ---- A12 condition 1: positive controls, no model touches these --------
    controls = {'pool': n_pool, 'index': len(index),
                'q1_curve': [], 'vocab_curve': [], 'items': len(items)}
    for f in FRACTIONS:
        q, v = S.qualifying_at(subs[f], pairs)
        controls['q1_curve'].append(q)
        controls['vocab_curve'].append(v)
    inc_probe = S1.build_incidences(hold, pairs, row, n_pool, ident)
    controls['incidence_items'] = len(inc_probe)
    controls['incidence_clusters'] = len({i['pair'] for i in inc_probe})
    EXPECT = {'pool': 3356, 'index': 4461, 'items': 9045,
              'q1_curve': [1, 53, 114, 191],
              'vocab_curve': [667, 1623, 2526, 3356],
              'incidence_items': 346, 'incidence_clusters': 149}
    bad = {k: (EXPECT[k], controls[k]) for k in EXPECT if EXPECT[k] != controls[k]}
    print('A12 condition 1 -- positive controls (device-invariant):')
    for k, v in controls.items():
        mark = 'FAIL' if k in bad else 'ok'
        print(f'  {mark:>4}  {k:<20} {v}')
    if bad:
        raise SystemExit(f'CONTROL-FAILURE per A12: {bad}. This is not a device '
                         f'effect -- it VOIDS the comparison rather than '
                         f'deciding it.')
    print('  all controls reproduce exactly\n')

    # ---- Step 1 on GPU, inference-only against the REGISTERED weights ------
    print('Step 1 ICC_pair -- registered CPU weights, scored on GPU ...',
          flush=True)
    t0 = time.time()
    icc_rows, n_inc, n_clu = icc_pair_on(dev, torch, pairs, ident, train, hold,
                                         row, n_pool, card_ci, text, struct)
    print(f'  {n_inc} items / {n_clu} clusters, {time.time()-t0:.0f}s')
    for k, v in icc_rows.items():
        print(f'    {k:<22} ICC {v["icc_pair"]:.4f}  n_eff {v["n_eff"]:.1f}')

    # ---- Step 1b on GPU + A8 replicates ------------------------------------
    p0_rows, runs = {}, []
    for f in FRACTIONS:
        print(f'\n=== {f:.2f}x  seed {SEED} ...', flush=True)
        m, tr = train_on(dev, subs[f], text, struct, row, ident, torch, SEED)
        ev = eval_bulk_on(dev, m, items, torch, row, n_pool, card_ci)
        print(f'  p0 {ev["p0"]:.4f}  p0_UCL {ev["p0_ucl"]:.5f}  '
              f'loss {tr["loss_final"]:.4f}  ({tr["train_s"]:.0f}s)')
        p0_rows[f'{f:.2f}'] = {**ev, **tr}
        runs.append({'fraction': f, 'seed': SEED, 'p0': ev['p0']})
    for f in ENDPOINTS:
        for seed in EXTRA_SEEDS:
            print(f'=== {f:.2f}x  seed {seed} ...', flush=True)
            m, tr = train_on(dev, subs[f], text, struct, row, ident, torch, seed)
            ev = eval_bulk_on(dev, m, items, torch, row, n_pool, card_ci)
            print(f'  p0 {ev["p0"]:.4f}  ({tr["train_s"]:.0f}s)')
            runs.append({'fraction': f, 'seed': seed, 'p0': ev['p0']})

    stats = {}
    for f in ENDPOINTS:
        ps = [r['p0'] for r in runs if r['fraction'] == f]
        mean = sum(ps) / len(ps)
        sd = math.sqrt(sum((p - mean) ** 2 for p in ps) / (len(ps) - 1))
        stats[f'{f:.2f}'] = {'n_seeds': len(ps), 'p0_mean': mean, 'p0_sd': sd,
                             'p0_min': min(ps), 'p0_max': max(ps),
                             'p0_values': sorted(ps)}

    GA.publish_derived(
        OUT_JSON, [[r['fraction'], r['seed'], r['p0']] for r in runs],
        'Amendment 5 A12 device arm: Step 1 ICC_pair (inference-only on the '
        'REGISTERED CPU weights) and Step 1b p0 with seed replicates, all on '
        'CUDA. Shared modules imported byte-identical; this driver differs '
        'from the CPU one ONLY by device placement.',
        payload_key='claims',
        device=torch.cuda.get_device_name(0), torch_version=torch.__version__,
        cuda_version=torch.version.cuda,
        controls=controls, controls_pass=True,
        icc_pair_rows=icc_rows, p0_rows=p0_rows, runs=runs, stats=stats,
        icc_comparison_is='inference-only against registered CPU weights',
        p0_comparison_is='training+inference')
    print(f'\nwrote {OUT_JSON}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
