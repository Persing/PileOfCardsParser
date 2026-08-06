"""AMENDMENT 17 -- the registered ESTIMATION of arm-3-lite's effect magnitude.

Run under the ISOLATED `.venv-gpu` interpreter, never the CPU one:

    .venv-gpu/Scripts/python.exe level2_arm3_estimation.py

WHAT THIS IS AND IS NOT. [Q-6] measured p_disc and returned INSUFFICIENT: the
corpus cannot certify an effect as small as delta_min = 0.05. This is the OTHER
question the same records support -- not "is the corpus big enough for a 0.05
test" but "how big is the effect, with an interval." A47 audited the gate and
found it open: lambda-hat carries neither item leakage nor model-selection
optimism. Nothing here re-scores [Q-6]'s verdict.

THIS IS AN ESTIMATION, NOT A TEST OF SIGN. The direction is already observed
(A44: c >> b on certified pairs at every seed) and is DISCLOSED AS KNOWN. A
significance test of direction on these records would be post-hoc, and A54.1
forbids it.

WHAT IS REGISTERED AND WHERE (nothing below is chosen in this file):

  A50   the claim, with its partner-present conditional INSIDE the sentence
  A51   EXACT item SE; SE_item does NOT shrink with S; primary estimator is
        the component-wise t, picked by A18's exit-asymmetry
  A52   SIXTEEN FRESH SEEDS 46-61; seeds 42-45 EXCLUDED from the estimate and
        reported as the motivating observation; S fixed, no stopping rule
  A53   the combination formula, written out
  A54   permitted and forbidden sources
  A56   POSITIVE iff primary LB > delta_min; NEGATIVE is not "no effect"

WHY SEEDS 42-45 DO NOT ENTER. They are the draws that prompted this
registration. Their mean carries SE 0.00947, so it may sit ~+-0.019 off at two
SE; at 25% weight in a 16-seed pool that is up to ~0.005 of upward bias against
a registered margin of 0.0054. The bias and the margin are the same size. They
are loaded from the published [Q-6] artifact and printed for comparison ONLY.

A12's POSITIVE CONTROLS run first and never touch a model, so a difference in
them is CONTROL-FAILURE and VOIDS the estimate rather than deciding it.

Run:  .venv-gpu/Scripts/python.exe level2_arm3_estimation.py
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
from level2_arm3_lite_run import (train_arm3, certified_clusters, bulk_clusters)
from level2_device_arm import train_on
from pilot_harness import load_split_full, build_pool, build_index, ITEMS_PATH
from pilot_train_arm2 import BATCH, TEMP, D_MODEL

MS = os.path.abspath(os.path.join(os.path.dirname(ORACLE), '..'))
if MS not in sys.path:
    sys.path.insert(0, MS)

#: A52.1 -- sixteen FRESH seeds. Fixed here; A54.4 forbids extending them.
SEEDS = tuple(range(46, 62))
#: A52.2 -- the motivating observation. Loaded for comparison, NEVER pooled.
MOTIVATING = 'level2_arm3_lite_v1.json'
#: [P-6]. The threshold the lower bound must clear for A56's POSITIVE.
DELTA_MIN = 0.05
OUT = 'level2_arm3_estimation_v1.json'


def net_effect(d):
    """A50's estimand on one seed: (c - b)/n, under A44's denomination.

    c = arm-2 miss & arm-3 hit -- items arm 3 GAINS.
    b = arm-2 hit & arm-3 miss -- items arm 3 LOSES.
    So a POSITIVE value means arm 3 helps, and that is the direction A44
    already observed and this registration discloses as known.
    """
    return (d['c'] - d['b']) / d['n_items']


def se_item_exact(b, c, n):
    """A51 -- the EXACT SE of the difference of correlated proportions.

    NOT sqrt(b+c)/n. The dropped term (c-b)^2/n is 3.26 of 55.5 at the
    motivating counts -- a 5.9% variance overstatement -- and the two forms
    gave lower bounds 0.0013 apart against a margin of 0.0028. An
    approximation adopted silently is a free parameter.
    """
    v = b + c - (c - b) ** 2 / n
    return math.sqrt(max(v, 0.0)) / n


def intervals(nets, b_bar, c_bar, n, stats):
    """A53, all three, computed together. The primary is the component-wise t.

    SE_item does NOT shrink with S: every seed scores the SAME n items, so
    adding seeds re-draws the training lottery and not the item sample. Any
    construction in which it falls as S rises is wrong and voids the estimate.
    """
    S = len(nets)
    d_hat = sum(nets) / S
    s_seed = math.sqrt(sum((x - d_hat) ** 2 for x in nets) / (S - 1))
    se_i = se_item_exact(b_bar, c_bar, n)
    se_r = s_seed / math.sqrt(S)
    v_i, v_r = se_i ** 2, se_r ** 2
    se_t = math.sqrt(v_i + v_r)

    # scipy's ppf returns numpy scalars. numpy.float64 subclasses Python float
    # and slips through json silently; numpy.bool_ does NOT subclass bool and
    # raises on serialisation. Cast at the boundary rather than downstream --
    # the first run of this script computed the whole 16-seed estimate and then
    # died in publish_derived, so the artifact is the only thing that could
    # have been lost. publish_derived was fail-closed and wrote nothing valid,
    # which is the behaviour it is for.
    z = float(stats.norm.ppf(0.975))
    t_seed = float(stats.t.ppf(0.975, S - 1))
    nu = (v_i + v_r) ** 2 / (v_i ** 2 / (n - 1) + v_r ** 2 / (S - 1))
    t_satt = float(stats.t.ppf(0.975, nu))

    hw = {
        'component_t': math.sqrt((z * se_i) ** 2 + (t_seed * se_r) ** 2),
        'satterthwaite': t_satt * se_t,
        'plug_in_z': z * se_t,
    }
    out = {'S': S, 'delta_hat': d_hat, 's_seed': s_seed, 'se_item': se_i,
           'se_run': se_r, 'se_total': se_t, 'satterthwaite_nu': float(nu),
           't_seed': t_seed, 't_satt': t_satt,
           'b_bar': b_bar, 'c_bar': c_bar, 'n_items': n,
           'run_share_of_variance': float(v_r / (v_i + v_r)), 'intervals': {}}
    for k, h in hw.items():
        h = float(h)
        out['intervals'][k] = {'half_width': h, 'lo': float(d_hat - h),
                               'hi': float(d_hat + h),
                               'clears': bool((d_hat - h) > DELTA_MIN)}
    return out


def main(argv):
    import torch
    from scipy import stats
    if not torch.cuda.is_available():
        raise SystemExit('CUDA unavailable -- run this under .venv-gpu, not '
                         'the CPU interpreter.')
    dev = torch.device('cuda')
    print(f'torch {torch.__version__}  cuda {torch.version.cuda}  '
          f'device {torch.cuda.get_device_name(0)}')
    print(f'A52: S = {len(SEEDS)} FRESH seeds {SEEDS[0]}-{SEEDS[-1]}; '
          f'seeds 42-45 EXCLUDED from the estimate\n')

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

    # ---- A12 condition 1: positive controls --------------------------------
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
        raise SystemExit(f'CONTROL-FAILURE per A12: {bad}. VOID, not decided.')
    print('  all controls reproduce exactly\n')

    # ---- the adjacency, through the loader that verifies it ----------------
    A, adj_meta = A3.load_adjacency(torch, row, n_pool, n_index, dev)
    print(f'adjacency: {adj_meta["triples"]:,} directed triples  '
          f'sha256 {adj_meta["sha256"][:16]}...')

    # ---- A33's runtime control, TWO-SIDED (A24) ----------------------------
    torch.manual_seed(0)
    zc = torch.nn.functional.normalize(torch.randn(BATCH, D_MODEL, device=dev), dim=-1)
    pc = torch.nn.functional.normalize(torch.randn(BATCH, D_MODEL, device=dev), dim=-1)
    pos_c = torch.randint(0, n_pool, (BATCH,), device=dev)
    ctx_c = torch.randint(0, n_pool, (BATCH, 40), device=dev)
    pad_c = torch.zeros(BATCH, 40, dtype=torch.bool, device=dev)
    ident_chk = A3.assert_lambda0_identity(torch, A, zc, pc, pos_c, ctx_c,
                                           pad_c, TEMP)
    print(f'A33 lambda=0 identity control: PASS both sides  '
          f'(side 1 {ident_chk["delta_loss"]:.1e}, side 2 '
          f'{ident_chk["delta_loss_at_probe"]:.2e} over '
          f'{ident_chk["nonzero_residual_cells"]}/'
          f'{ident_chk["residual_cells"]} cells)\n')

    # ---- the registered readout --------------------------------------------
    train_freq = collections.Counter()
    for d in train:
        train_freq.update(set(d['cards']))
    sel, n_excluded = S1.select(inc, 'primary', 'rankable', train_freq)
    n_cert = len(sel)
    print(f'A35 primary readout: {n_cert} certified items over '
          f'{len({p for _, p, _ in sel})} pair clusters '
          f'({n_excluded} [Q-7].6 exclusions)')
    print(f'A56 rule: POSITIVE iff the component-t lower bound > '
          f'{DELTA_MIN}\n')

    by_deck_ids = collections.defaultdict(list)
    for it in items:
        by_deck_ids[it['deck_id']].append(it['item_id'])

    rows, t_start = [], time.time()
    for i, seed in enumerate(SEEDS, 1):
        print(f'=== seed {seed}  [{i}/{len(SEEDS)}] ===', flush=True)
        m2, tr2 = train_on(dev, train, text, struct, row, ident, torch, seed)
        m3, head, tr3 = train_arm3(dev, train, text, struct, row, ident,
                                   torch, seed, A)
        c2 = A3.score_certified(dev, m2, torch, inc, row, n_pool, card_ci, A, None)
        c3 = A3.score_certified(dev, m3, torch, inc, row, n_pool, card_ci,
                                A, head.lam.detach())
        cert = A3.discordance(certified_clusters(c2, c3, sel))
        b2, d2 = A3.score_bulk(dev, m2, torch, items, deck_cards, row, n_pool,
                               card_ci, A, None)
        b3, d3 = A3.score_bulk(dev, m3, torch, items, deck_cards, row, n_pool,
                               card_ci, A, head.lam.detach())
        bulk = A3.discordance(bulk_clusters(b2, b3, by_deck_ids))
        net = net_effect(cert)
        el = time.time() - t_start
        print(f'  lambda {["%.4f" % x for x in tr3["lambda"]]}  '
              f'b {cert["b"]:>3} (loses) c {cert["c"]:>3} (gains) of '
              f'{cert["n_items"]}  ->  net {net:+.5f}')
        print(f'  bulk net {net_effect(bulk):+.5f}   '
              f'[{el/60:.1f} min elapsed, ~{el/i*(len(SEEDS)-i)/60:.0f} min left]',
              flush=True)
        rows.append({'seed': seed, 'lambda': tr3['lambda'],
                     'loss_arm2': tr2['loss_final'],
                     'loss_arm3': tr3['loss_final'],
                     'certified': cert, 'bulk': bulk,
                     'net_certified': net, 'net_bulk': net_effect(bulk),
                     'p0_arm2_bulk': A3.p0_readout(d2),
                     'p0_arm3_bulk': A3.p0_readout(d3)})

    # ---- A53's three intervals ---------------------------------------------
    nets = [r['net_certified'] for r in rows]
    b_bar = sum(r['certified']['b'] for r in rows) / len(rows)
    c_bar = sum(r['certified']['c'] for r in rows) / len(rows)
    est = intervals(nets, b_bar, c_bar, n_cert, stats)

    mot = GA.load_derived(MOTIVATING, 'claims')
    mot_nets = [net_effect(r['certified']) for r in mot['rows']]
    mot_mean = sum(mot_nets) / len(mot_nets)

    prim = est['intervals']['component_t']
    v = 'POSITIVE' if prim['clears'] else 'NEGATIVE'

    print('\n' + '=' * 76)
    print('AMENDMENT 17 -- REGISTERED ESTIMATION OF ARM-3-LITE\'S EFFECT')
    print('=' * 76)
    print(f'  claim: recall@10 gain on certified-pair items WITH THE SYNERGY')
    print(f'         PARTNER PRESENT IN CONTEXT   (A50; the conditional is')
    print(f'         part of the claim, not a caveat)')
    print(f'\n  delta_hat        {est["delta_hat"]:+.5f}   over S = {est["S"]} '
          f'fresh seeds {SEEDS[0]}-{SEEDS[-1]}')
    print(f'  per-seed range   {min(nets):+.5f} .. {max(nets):+.5f}')
    print(f'  s_seed           {est["s_seed"]:.5f}  on {est["S"]-1} df')
    print(f'  SE_item (exact)  {est["se_item"]:.5f}   b_bar {b_bar:.2f} '
          f'c_bar {c_bar:.2f} n {n_cert}')
    print(f'  SE_run           {est["se_run"]:.5f}   '
          f'({est["run_share_of_variance"]:.1%} of total variance)')
    print(f'\n  {"estimator":<28}{"95% interval":>26}{"LB vs 0.05":>14}')
    for k, lab in (('component_t', f'component-wise t_{est["S"]-1}  PRIMARY'),
                   ('satterthwaite', f'Satterthwaite (nu={est["satterthwaite_nu"]:.0f})'),
                   ('plug_in_z', 'plug-in z')):
        r = est['intervals'][k]
        print(f'  {lab:<28}[{r["lo"]:+.5f}, {r["hi"]:+.5f}]'.ljust(56)
              + f'{"CLEARS" if r["clears"] else "FAILS":>14}')
    print(f'\n  A52.2 motivating observation (seeds 42-45, EXCLUDED): '
          f'{mot_mean:+.5f}')
    print(f'         drift from motivating: {est["delta_hat"]-mot_mean:+.5f}')
    print(f'  A56 registered expectation delta_hat in [0.080, 0.120]: '
          f'{"HIT" if 0.080 <= est["delta_hat"] <= 0.120 else "MISSED"}')
    print(f'\n  A56 VERDICT: {v}')
    if v == 'NEGATIVE':
        print('    NEGATIVE does NOT mean no effect. It means the interval')
        print('    includes values below the worth-building threshold, on this')
        print('    population, at this seed count.')
    print('=' * 76)

    GA.publish_derived(
        OUT, [[r['seed'], r['net_certified'], r['certified']['b'],
               r['certified']['c']] for r in rows],
        'Amendment 17 (A50-A57): the REGISTERED ESTIMATION of arm-3-lite\'s '
        'effect magnitude on certified-pair items WITH THE SYNERGY PARTNER '
        'PRESENT IN CONTEXT (A50 -- the conditional is part of the claim). '
        'S = 16 FRESH seeds 46-61; seeds 42-45 are the motivating observation '
        'and are EXCLUDED from the estimate per A52.2, because including the '
        'draws that prompted the registration would put study-level selection '
        'inside it at ~0.005 against a margin of 0.0054. Item SE is the EXACT '
        'difference-of-correlated-proportions form and does NOT shrink with S. '
        'Primary estimator is the component-wise t, fixed by A18\'s '
        'exit-asymmetry before the run; Satterthwaite and plug-in z are '
        'published as the audit that it was not chosen for where it lands. '
        'This is an ESTIMATION with the observed direction disclosed as known '
        '(A44/A54.1), NOT a test of sign, and it does not re-score [Q-6].',
        payload_key='claims',
        verdict=v, delta_min=DELTA_MIN,
        claim=('recall@10 gain on certified-pair items with the synergy '
               'partner present in context'),
        scope_limits=['lite-to-trained-arm: scalar residual on frozen towers, '
                      'not edge-gated attention',
                      'lambda-hat allocation is confounded with the evaluation '
                      'population: EDGE_EVENT is the relation the certified '
                      'pairs were built from'],
        regime='whole_deck', device=torch.cuda.get_device_name(0),
        seed_policy=f'{len(SEEDS)}-seed ({SEEDS[0]}-{SEEDS[-1]}), fresh',
        seeds=list(SEEDS), rows=rows, estimate=est,
        primary_estimator='component_t',
        motivating_observation={'artifact': MOTIVATING, 'seeds': [42, 43, 44, 45],
                                'nets': mot_nets, 'mean': mot_mean,
                                'status': 'EXCLUDED from the estimate per A52.2'},
        registered_expectation='delta_hat in [0.080, 0.120], POSITIVE by a '
                               'margin under 0.01, NEGATIVE entirely live',
        expectation_hit=bool(0.080 <= est['delta_hat'] <= 0.120),
        adjacency=adj_meta, lambda0_identity=ident_chk, controls=controls,
        certified_items=n_cert, certified_exclusions=n_excluded,
        elapsed_min=(time.time() - t_start) / 60)
    print(f'\nwrote {OUT}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
