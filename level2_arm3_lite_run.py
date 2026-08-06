"""ARM-3-LITE -- the measurement. [Q-6]'s discordance, measured not bounded.

Run under the ISOLATED `.venv-gpu` interpreter, never the CPU one:

    .venv-gpu/Scripts/python.exe level2_arm3_lite_run.py

WHAT THIS DECIDES. The bar is `n_min = z^2 * p_disc / delta^2`, and `p_disc` is
currently a WORST-CASE BOUND (2 * p0_UCL + delta = 0.2322) rather than a
measurement. This measures it. The window it must beat is
`ceiling_n_eff(k=1) / (z^2/delta^2)`, and if the measurement lands below it
THE EXISTING 4,580-DECK CORPUS IS ALREADY SUFFICIENT and no collection is
needed at all. That is the whole point: this is the one measurement that could
make today's corpus enough.

THE WINDOW IS COMPUTED, NEVER TRANSCRIBED. It comes from
`level2_step2_frontier.ceiling` at k = 1 with the A24 haircut, divided by
BAR_CONST, in this file at run time. A25 was numerically wrong for a full cycle
by treating a p0_UCL multiplier as a bar multiplier -- delta damps between them
-- and A30 had to correct it. A transcribed constant is how that happens twice.

WHAT IS REGISTERED AND WHERE (nothing below is chosen in this file):

  A33/A33.1  the residual, the lambda = 0 identity control, A_k's reading
  A34        lambda learned from a ZERO init on training decks only
  A35        certified-pair PRIMARY, [P-18] bulk whole_deck as A19's bridge
  A36        p_disc = (b+c)/n; two trainings per seed is PRIMARY, same-weights
             is a DECOMPOSITION only -- the tighter estimator flatters the
             claim, so it may not decide it
  A37        SUFFICIENT-TODAY / INSUFFICIENT / INDETERMINATE, and the rule
  A17        four seeds (42-45)

A12's POSITIVE CONTROLS run first and never touch a model, so a difference in
them is CONTROL-FAILURE -- a broken environment or a changed input -- and VOIDS
the measurement rather than deciding it.

Run:  .venv-gpu/Scripts/python.exe level2_arm3_lite_run.py
"""
import collections
import json
import math
import os
import sys
import time

import numpy as np

import gate_artifacts as GA
import level2_arm3_lite as A3
import level2_step1_icc_pair as S1
from gate1_deck_density import ORACLE
from gate2_edge_lift import load_identity
from level2_device_arm import train_on
from level2_step2_frontier import (ceiling, pair_rates, BAR_CONST,
                                   ICC_LOW, ICC_PRIMARY, ICC_HIGH, H_1X)
from pilot_eval_arm2 import icc_one_way
from pilot_harness import (load_split_full, build_pool, build_index,
                           ITEMS_PATH, SEED)
from pilot_train_arm2 import (build_training_decks, EPOCHS, BATCH, LR, WD,
                              TEMP, D_MODEL, N_LAYERS, N_HEADS, DROPOUT)

MS = os.path.abspath(os.path.join(os.path.dirname(ORACLE), '..'))
if MS not in sys.path:
    sys.path.insert(0, MS)

SEEDS = (42, 43, 44, 45)          # A17 default, A36.5
OUT = 'level2_arm3_lite_v1.json'

#: A16's four-seed run-level bar inflation. DISCLOSED SENSITIVITY, NOT THE RULE
#: -- A20 gate item 4 is bounded, not discharged, and A37 registers the window
#: as written. Reported so a future discharge can re-read this measurement
#: without re-running it.
RUNLEVEL_INFLATION_4SEED = 1.068


def train_arm3(dev, sub, text, struct, row, ident, torch, seed, A,
               epochs=EPOCHS):
    """`level2_device_arm.train_on` with A33's residual and A34's lambda.

    Differs from the arm-2 trainer ONLY by the residual term and the extra
    parameter. Same Recommender construction at the same seed, same dataset
    seed, same optimizer, same hyperparameters -- and `torch.zeros` draws no
    random numbers, so the model is bit-identical to arm 2's at step 0 and the
    two arms see the SAME BATCHES IN THE SAME ORDER. That is what makes the
    contrast paired rather than merely simultaneous.
    """
    from torch.utils.data import DataLoader
    from model import Recommender
    from data import MaskingDeckDataset, collate_masked_batch

    decks, _ = build_training_decks(sub, row, ident)
    torch.manual_seed(seed)
    m = Recommender(text, struct, d_model=D_MODEL, n_layers=N_LAYERS,
                    n_heads=N_HEADS, p_drop=DROPOUT).to(dev)
    head = A3.LambdaHead(torch, dev)                     # A34: zeros, no RNG
    opt = torch.optim.AdamW(list(m.parameters()) + head.parameters(),
                            lr=LR, weight_decay=WD)
    ds = MaskingDeckDataset(decks, few_frac=0.5, few_max=12, seed=seed)
    loader = DataLoader(ds, batch_size=BATCH, shuffle=True,
                        collate_fn=collate_masked_batch, drop_last=True)
    t0, first, avg = time.time(), None, None
    lam_trace = []
    m.train()
    for ep in range(epochs):
        tot = 0.0
        for ctx, pad, cmask, pos in loader:
            ctx, pad = ctx.to(dev), pad.to(dev)
            cmask, pos = cmask.to(dev), pos.to(dev)
            z = m.encode_deck(ctx, pad, cmask)
            pr = m.encode_cards(pos)
            res = A3.batch_residual(A, head.lam, ctx, pad, pos)
            loss = A3.info_nce_with_residual(z, pr, pos, res, temperature=TEMP)
            opt.zero_grad()
            loss.backward()
            opt.step()
            tot += loss.item()
        avg = tot / len(loader)
        if first is None:
            first = avg
        if (ep + 1) % 20 == 0:
            lam_trace.append([ep + 1] + head.value())
    m.eval()
    return m, head, {'loss_first': first, 'loss_final': avg,
                     'train_s': time.time() - t0, 'lambda': head.value(),
                     'lambda_trace': lam_trace}


def certified_clusters(hits2, hits3, sel):
    """-> {pair: [(hit2, hit3), ...]} over [Q-7].4 primary x A2 rankable."""
    out = collections.defaultdict(list)
    for deck_id, pair, masked in sel:
        key = (deck_id, pair, masked)
        out[pair].append((hits2[key], hits3[key]))
    return out


def bulk_clusters(h2, h3, by_deck_ids):
    out = collections.defaultdict(list)
    for deck_id, item_ids in by_deck_ids.items():
        for iid in item_ids:
            out[deck_id].append((h2[iid], h3[iid]))
    return out


def verdict(p_ucl, p_hat, window):
    """A37, applied. Both intervals consumed against the claim, per A18."""
    if p_ucl <= window['high']:
        return 'SUFFICIENT-TODAY'
    if p_hat > window['low']:
        return 'INSUFFICIENT'
    return 'INDETERMINATE'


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
    n_pool, n_index = len(pool), len(index)
    text = torch.from_numpy(np.load('pilot_text_emb.npy'))
    struct = torch.from_numpy(np.load('pilot_struct_arm2.npy'))
    card_ci = np.array([ident.get(n, 0) for n in pool], dtype=np.int64)
    items = [json.loads(l) for l in open(ITEMS_PATH, encoding='utf-8')]
    deck_cards = {d['deck_id']: d['cards'] for d in hold}
    inc = S1.build_incidences(hold, pairs, row, n_pool, ident)

    # ---- A12 condition 1: positive controls, no model touches these --------
    controls = {'pool': n_pool, 'index': n_index, 'items': len(items),
                'incidence_items': len(inc),
                'incidence_clusters': len({i['pair'] for i in inc})}
    EXPECT = {'pool': 3356, 'index': 4461, 'items': 9045,
              'incidence_items': 346, 'incidence_clusters': 149}
    bad = {k: (EXPECT[k], controls[k]) for k in EXPECT if EXPECT[k] != controls[k]}
    print('A12 condition 1 -- positive controls (model-independent):')
    for k, v in controls.items():
        print(f'  {"FAIL" if k in bad else "ok":>4}  {k:<20} {v}')
    if bad:
        raise SystemExit(f'CONTROL-FAILURE per A12: {bad}. This VOIDS the '
                         f'measurement rather than deciding it.')
    print('  all controls reproduce exactly\n')

    # ---- the window, COMPUTED (A37) ----------------------------------------
    rates, _, _ = pair_rates()
    window, ceil_neff = {}, {}
    for lab, icc in (('low', ICC_LOW), ('primary', ICC_PRIMARY),
                     ('high', ICC_HIGH)):
        ne = ceiling(H_1X, rates, icc)[3]
        ceil_neff[lab], window[lab] = ne, ne / BAR_CONST
    print('A37 target window -- computed from level2_step2_frontier, k=1, '
          'A24 haircut:')
    for lab in ('low', 'primary', 'high'):
        print(f'  {lab:<8} ceiling n_eff {ceil_neff[lab]:7.2f}   '
              f'crosses if p_disc <= {window[lab]:.6f}')
    print(f'  bound now in force: 2*0.09108 + 0.05 = 0.23216 '
          f'({0.23216/window["high"]:.2f}x the conservative end)')
    print(f'  DISCLOSED SENSITIVITY, not the rule -- A16 x'
          f'{RUNLEVEL_INFLATION_4SEED} would give '
          f'{window["high"]/RUNLEVEL_INFLATION_4SEED:.6f} / '
          f'{window["primary"]/RUNLEVEL_INFLATION_4SEED:.6f} / '
          f'{window["low"]/RUNLEVEL_INFLATION_4SEED:.6f}\n')

    # ---- A33.1: the adjacency, through the loader that verifies it ---------
    t0 = time.time()
    A, adj_meta = A3.load_adjacency(torch, row, n_pool, n_index, dev)
    print(f'adjacency: {adj_meta["triples"]:,} directed triples -> nnz per '
          f'kind {adj_meta["nnz_per_kind"]} ({time.time()-t0:.0f}s)')
    print(f'  sha256 {adj_meta["sha256"][:16]}...  '
          f'{adj_meta["n_unprofiled_pool_cards"]} unprofiled pool cards '
          f'contribute exactly 0 (F1-class gap, disclosed)\n')

    # ---- A33's runtime control, TWO-SIDED (A24) ----------------------------
    torch.manual_seed(0)
    zc = torch.nn.functional.normalize(torch.randn(BATCH, D_MODEL, device=dev), dim=-1)
    pc = torch.nn.functional.normalize(torch.randn(BATCH, D_MODEL, device=dev), dim=-1)
    pos_c = torch.randint(0, n_pool, (BATCH,), device=dev)
    ctx_c = torch.randint(0, n_pool, (BATCH, 40), device=dev)
    pad_c = torch.zeros(BATCH, 40, dtype=torch.bool, device=dev)
    ident_chk = A3.assert_lambda0_identity(torch, A, zc, pc, pos_c, ctx_c,
                                           pad_c, TEMP)
    print('A33 lambda=0 identity control: PASS (both sides)')
    print(f'  side 1  lambda=0 through the LIVE batch_residual path: '
          f'loss delta {ident_chk["delta_loss"]:.2e}, '
          f'grad delta {ident_chk["delta_grad"]:.2e}')
    print(f'  side 2  lambda={ident_chk["probe_lambda"]} CHANGES the loss by '
          f'{ident_chk["delta_loss_at_probe"]:.3e} over '
          f'{ident_chk["nonzero_residual_cells"]}/'
          f'{ident_chk["residual_cells"]} nonzero cells '
          f'-- the residual is not inert\n')

    # ---- the arms ----------------------------------------------------------
    train_freq = collections.Counter()
    for d in train:
        train_freq.update(set(d['cards']))
    sel, n_excluded = S1.select(inc, 'primary', 'rankable', train_freq)
    print(f'A35 primary readout: {len(sel)} certified items over '
          f'{len({p for _, p, _ in sel})} pair clusters '
          f'({n_excluded} [Q-7].6 exclusions)\n')

    by_deck_ids = collections.defaultdict(list)
    for it in items:
        by_deck_ids[it['deck_id']].append(it['item_id'])

    rows = []
    for seed in SEEDS:
        print(f'=== seed {seed} ===', flush=True)
        m2, tr2 = train_on(dev, train, text, struct, row, ident, torch, seed)
        print(f'  arm 2 trained  loss {tr2["loss_final"]:.4f} '
              f'({tr2["train_s"]:.0f}s)', flush=True)
        m3, head, tr3 = train_arm3(dev, train, text, struct, row, ident,
                                   torch, seed, A)
        print(f'  arm 3 trained  loss {tr3["loss_final"]:.4f} '
              f'({tr3["train_s"]:.0f}s)  lambda {["%.4f" % x for x in tr3["lambda"]]}',
              flush=True)

        c2 = A3.score_certified(dev, m2, torch, inc, row, n_pool, card_ci, A, None)
        c3 = A3.score_certified(dev, m3, torch, inc, row, n_pool, card_ci,
                                A, head.lam.detach())
        cert = A3.discordance(certified_clusters(c2, c3, sel))

        b2, d2 = A3.score_bulk(dev, m2, torch, items, deck_cards, row, n_pool,
                               card_ci, A, None)
        b3, d3 = A3.score_bulk(dev, m3, torch, items, deck_cards, row, n_pool,
                               card_ci, A, head.lam.detach())
        bulk = A3.discordance(bulk_clusters(b2, b3, by_deck_ids))

        # A36's decomposition: the SAME weights scored twice. Reported, never
        # decisive -- it strips training variance and so understates p_disc.
        c3z = A3.score_certified(dev, m3, torch, inc, row, n_pool, card_ci, A, None)
        same_w = A3.discordance(certified_clusters(c3z, c3, sel))

        p02, p03 = A3.p0_readout(d2), A3.p0_readout(d3)
        print(f'  certified p_disc {cert["p_disc"]:.4f} '
              f'(b {cert["b"]} c {cert["c"]} of {cert["n_items"]}) '
              f'UCL {cert["p_disc_ucl"]:.4f}')
        print(f'  bulk      p_disc {bulk["p_disc"]:.4f} '
              f'(b {bulk["b"]} c {bulk["c"]} of {bulk["n_items"]}) '
              f'UCL {bulk["p_disc_ucl"]:.4f}')
        print(f'  same-weights p_disc {same_w["p_disc"]:.4f} (decomposition)')
        print(f'  bulk p0_UCL  arm2 {p02["p0_ucl"]:.5f}  arm3 {p03["p0_ucl"]:.5f}',
              flush=True)

        rows.append({'seed': seed, 'lambda': tr3['lambda'],
                     'lambda_trace': tr3['lambda_trace'],
                     'loss_arm2': tr2['loss_final'], 'loss_arm3': tr3['loss_final'],
                     'certified': cert, 'bulk': bulk, 'same_weights': same_w,
                     'p0_arm2_bulk': p02, 'p0_arm3_bulk': p03})

    # ---- aggregate ---------------------------------------------------------
    def agg(key, field='p_disc'):
        xs = [r[key][field] for r in rows]
        mean = sum(xs) / len(xs)
        sd = math.sqrt(sum((x - mean) ** 2 for x in xs) / (len(xs) - 1))
        return {'values': xs, 'mean': mean, 'sd': sd,
                'min': min(xs), 'max': max(xs)}

    cert_p = agg('certified')
    cert_u = agg('certified', 'p_disc_ucl')
    bulk_p = agg('bulk')
    same_p = agg('same_weights')
    v = verdict(cert_u['mean'], cert_p['mean'], window)

    print('\n' + '=' * 74)
    print('[Q-6] ARM-3-LITE RESULT -- discordance MEASURED, not bounded')
    print('=' * 74)
    print(f'  certified p_disc : {cert_p["mean"]:.5f}  sd {cert_p["sd"]:.5f}  '
          f'range {cert_p["min"]:.4f}-{cert_p["max"]:.4f}')
    print(f'  certified UCL    : {cert_u["mean"]:.5f}   <- A37 consumes THIS')
    print(f'  bulk p_disc      : {bulk_p["mean"]:.5f}  sd {bulk_p["sd"]:.5f}  '
          f'(A19 bridge, NOT the decision input)')
    print(f'  same-weights     : {same_p["mean"]:.5f}  '
          f'(A36 decomposition, understates by construction)')
    print(f'  bound replaced   : 0.23216 -> {cert_p["mean"]:.5f} '
          f'({0.23216/cert_p["mean"]:.2f}x tighter)' if cert_p['mean'] else '')
    print(f'  registered expectation p_disc in [0.06, 0.12]: '
          f'{"HIT" if 0.06 <= cert_p["mean"] <= 0.12 else "MISSED"}')
    print(f'\n  window  SUFFICIENT-TODAY needs UCL <= {window["high"]:.6f}')
    print(f'          INSUFFICIENT if point estimate > {window["low"]:.6f}')
    print(f'\n  A37 VERDICT: {v}')
    print('=' * 74)

    GA.publish_derived(
        OUT, [[r['seed'], r['certified']['p_disc'],
               r['certified']['p_disc_ucl'], r['bulk']['p_disc']] for r in rows],
        '[Q-6] arm-3-lite: the discordance rate p_disc MEASURED directly under '
        'Amendment 12 (A33-A38), replacing the worst-case bound 2*p0_UCL+delta. '
        'PRIMARY population is the certified-pair incidences under [Q-7].4 '
        'primary x A2 rankable; the [P-18] bulk items under whole_deck are '
        'A19\'s explicit bridge and NOT the decision input. Paired as two '
        'trainings per seed (A36.6); the same-weights variant is a '
        'decomposition only, because it strips training variance and so '
        'understates p_disc -- the direction that flatters the claim. Triple '
        'per A19: (whole_deck, CUDA, 4-seed). The target window is COMPUTED '
        'from level2_step2_frontier at run time, never transcribed.',
        payload_key='claims',
        verdict=v, regime='whole_deck',
        device=torch.cuda.get_device_name(0), seed_policy='4-seed (42-45)',
        seeds=list(SEEDS), rows=rows,
        window=window, ceiling_n_eff=ceil_neff, bar_const=BAR_CONST,
        bound_in_force=0.23216,
        certified_p_disc=cert_p, certified_p_disc_ucl=cert_u,
        bulk_p_disc=bulk_p, same_weights_p_disc=same_p,
        registered_expectation='p_disc in [0.06, 0.12]',
        expectation_hit=bool(0.06 <= cert_p['mean'] <= 0.12),
        runlevel_sensitivity={
            'inflation': RUNLEVEL_INFLATION_4SEED,
            'note': 'A20 gate item 4 bounded not discharged; DISCLOSED '
                    'SENSITIVITY, not the rule (A37)',
            'window': {k: window[k] / RUNLEVEL_INFLATION_4SEED for k in window}},
        adjacency=adj_meta, lambda0_identity=ident_chk, controls=controls,
        certified_items=len(sel), certified_exclusions=n_excluded)
    print(f'\nwrote {OUT}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
