"""LEVEL 2 STEP 1 -- ICC_pair on the purpose-built certified-pair item set.

B1's Step 1, under [Q-7] and its Amendment 1. The parent's F7 recorded that
this could NOT come off the existing per-item records: the certified-pair item
set was deliberately never built, and the bulk records reach 25 of 357 pairs
across 33 items with 6 clusters carrying >=2. So the set is built here.

WHAT IS REGISTERED, and where (nothing below is a choice made in this file):

  [Q-7].1  population   the 357 qualifying pairs, loaded via gate_artifacts
  [Q-7].2  incidence    one per (holdout deck, qualifying pair), both present
  [Q-7].3  scoring      both members masked, ONE eval run, existing checkpoint
  [Q-7].4  primary      seeded selection, random.Random(42) on (deck_id, pair)
  [Q-7].5  brackets     ICC-upper = consistent masking, ICC-lower = alternation
  [Q-7].6  eligibility  masked member must be rankable; exclusions disclosed
  [Q-7].7  estimator    icc_one_way() per [P-19], clustered on the PAIR
  A1       context      whole deck minus the masked member -- NOT [P-18]'s
                        curriculum, which would sometimes drop the partner
  A2       ordering     BOTH eligibility readings reported, neither chosen

VERDICT-PROTECTION. The Level-1 negative held at BOTH ends of the 149-346
band, so no value this script can produce touches it. Nothing here re-scores
Level 1, and Step 1 cannot: it reports a design effect, not a ceiling.

THE BY-CONSTRUCTION CHECK IS AN ASSERTION, NOT A HOPE. [Q-7].2 claims the
incidence set reproduces the ceiling's 346 items over 149 clusters. That claim
is asserted at build time and the script refuses to score if it fails -- F2's
rule, which this program earned by having a wrong bound survive until an
impossible ordering happened to expose it.

Run:  python level2_step1_icc_pair.py
"""
import collections
import json
import os
import random
import sys

import numpy as np

import gate_artifacts as GA
from gate1_deck_density import ORACLE
from gate2_edge_lift import load_identity
from pilot_harness import (load_split_full, build_pool, build_index,
                           commander_ci, resolve_commander, K, SEED)

MS = os.path.abspath(os.path.join(os.path.dirname(ORACLE), '..'))
if MS not in sys.path:
    sys.path.insert(0, MS)

CKPT = 'pilot_arm2_model.pt'
OUT_JSON = 'level2_icc_pair_v1.json'
OUT_HITS = 'level2_pair_hits_v1.jsonl'

#: [Q-7].2's by-construction claim, from gate6_eligibility_v1.json.
EXPECT_ITEMS, EXPECT_CLUSTERS = 346, 149


def build_incidences(hold, pairs, row, n_pool, ident):
    """[Q-7].2 -- one incidence per (holdout deck, qualifying pair).

    Returns a list of dicts, each carrying BOTH members and which of them are
    rankable. A2 needs both facts kept, because the two eligibility readings
    disagree only about incidences where exactly one member is rankable.
    """
    qualifying = {tuple(sorted(p)) for p in pairs}
    out = []
    for d in hold:
        cards = set(d['cards'])
        rows_present = [c for c in d['cards'] if c in row]
        cid, resolved = commander_ci(d, ident)
        cmd = resolve_commander(d, ident)
        for a, b in qualifying:
            if a in cards and b in cards:
                out.append({
                    'deck_id': d['deck_id'], 'pair': (a, b),
                    'members': (a, b),
                    'rankable': tuple(m for m in (a, b)
                                      if row.get(m, n_pool) < n_pool),
                    'ci': cid, 'ci_resolved': resolved, 'commander': cmd,
                    'rows_present': rows_present,
                })
    return out


def score_items(inc, m, torch, pool_tab, row, n_pool, card_ci):
    """One eval run over every rankable (incidence, member) item.

    The scoring block is the one in `pilot_eval_arm2.py`, reused rather than
    re-derived: same candidate rule ([P-4] CI-legal, context excluded, target
    re-admitted), same rank convention, same K. Only the CONTEXT differs, and
    that difference is A1.
    """
    hits = {}
    total = sum(len(i['rankable']) for i in inc)
    n = 0
    with torch.no_grad():
        for i in inc:
            for masked in i['rankable']:
                # A1: whole deck minus the masked member. The partner is
                # therefore always present -- that is the entire point.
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
                z = m.encode_deck(cidx, pad, cmask)
                scores = (pool_tab @ z[0]).numpy()
                elig = (card_ci & ~i['ci']) == 0
                for c in ctx_names:
                    r = row.get(c)
                    if r is not None and r < n_pool:
                        elig[r] = False
                t = row[masked]
                elig[t] = True
                s = np.where(elig, scores, -np.inf)
                rank = int((s > s[t]).sum()) + 1
                hits[(i['deck_id'], i['pair'], masked)] = {
                    'rank': rank, 'hit': int(rank <= K),
                    'n_eligible': int(elig.sum())}
                n += 1
                if n % 100 == 0:
                    print(f'  {n}/{total}', flush=True)
    return hits


def select(inc, rule, reading, train_freq):
    """Which member each incidence contributes, under one of the six readouts.

    rule:    'primary' | 'icc_upper' | 'icc_lower'   ([Q-7].4, [Q-7].5)
    reading: 'rankable' | 'strict'                   (A2 -- both reported)
    Returns (selections, n_excluded).
    """
    rng = random.Random(SEED)
    by_pair = collections.defaultdict(list)
    for i in inc:
        by_pair[i['pair']].append(i)
    sel, excluded = [], 0
    for pair in sorted(by_pair):
        for ordinal, i in enumerate(sorted(by_pair[pair],
                                           key=lambda x: x['deck_id'])):
            a, b = i['members']
            # A2: the candidate set the rule chooses from
            cand = i['rankable'] if reading == 'rankable' else (a, b)
            if not cand:
                excluded += 1
                continue
            if rule == 'primary':
                pick = rng.choice(sorted(cand))
            elif rule == 'icc_upper':
                # consistently the lower-training-frequency member: maximal
                # within-pair homogeneity across decks -> largest ICC
                pick = min(sorted(cand), key=lambda c: (train_freq.get(c, 0), c))
            else:
                # deterministic alternation on a stable key -> smallest ICC
                pick = sorted(cand)[ordinal % len(cand)]
            if pick not in i['rankable']:
                excluded += 1          # strict reading: unrankable pick drops
                continue
            sel.append((i['deck_id'], i['pair'], pick))
    return sel, excluded


def readout(sel, hits, icc_one_way):
    """[Q-7].7 -- ICC clustered on the PAIR, with the unequal-size design effect."""
    by_pair = collections.defaultdict(list)
    for deck_id, pair, masked in sel:
        by_pair[pair].append(hits[(deck_id, pair, masked)]['hit'])
    icc, mbar, m0, k, N = icc_one_way(list(by_pair.values()))
    # cluster sizes are UNEQUAL here, unlike [P-21]'s fixed 10 per deck, so the
    # design effect takes the estimator's own mbar
    deff = 1.0 + (mbar - 1.0) * icc
    return {'icc_pair': icc, 'mbar': mbar, 'm0': m0, 'clusters': k, 'items': N,
            'deff_pair': deff, 'n_eff': (N / deff) if deff else float(N),
            'recall_descriptive_not_p0': (sum(sum(g) for g in by_pair.values())
                                          / N) if N else 0.0}


def main(argv):
    import torch
    from model import Recommender
    from pilot_eval_arm2 import icc_one_way

    pairs = [tuple(p) for p in
             GA.load_derived('gate6_eligibility_v1.json')['pairs']]
    ident = load_identity()
    train, hold = load_split_full()
    pool = build_pool(train)
    index, row = build_index(pool, train + hold, ident)
    n_pool = len(pool)

    inc = build_incidences(hold, pairs, row, n_pool, ident)
    n_items = len(inc)
    n_clusters = len({i['pair'] for i in inc})
    print(f'[Q-7].2 incidences: {n_items} items over {n_clusters} pair clusters')
    if (n_items, n_clusters) != (EXPECT_ITEMS, EXPECT_CLUSTERS):
        raise GA.ArtifactMismatch(
            f'[Q-7].2 claims the incidence set reproduces the ceiling BY '
            f'CONSTRUCTION, and it does not: got {n_items}/{n_clusters}, '
            f'ceiling says {EXPECT_ITEMS}/{EXPECT_CLUSTERS}. Establish which '
            f'side is wrong before scoring anything.')
    print(f'  matches the ceiling exactly -- [Q-7].2 holds')

    both = sum(1 for i in inc if len(i['rankable']) == 2)
    one = sum(1 for i in inc if len(i['rankable']) == 1)
    neither = sum(1 for i in inc if not i['rankable'])
    print(f'  rankable members: {both} both, {one} exactly one, '
          f'{neither} neither ([Q-7].6 exclusions)')
    ci_fallback = sum(1 for i in inc if not i['ci_resolved'])
    print(f'  incidences on the [P-18] CI fallback: {ci_fallback} '
          f'(negative-ward, disclosed)')

    text = torch.from_numpy(np.load('pilot_text_emb.npy'))
    struct = torch.from_numpy(np.load('pilot_struct_arm2.npy'))
    ck = torch.load(CKPT, map_location='cpu', weights_only=False)
    assert ck['d_struct'] == struct.shape[1], 'checkpoint/struct mismatch'
    assert ck['n_pool'] == n_pool, 'checkpoint/pool mismatch'
    m = Recommender(text, struct, d_model=ck['d_model'],
                    n_layers=ck['n_layers'], n_heads=ck['n_heads'],
                    p_drop=ck['dropout'])
    m.load_state_dict(ck['model_state'])
    m.eval()
    print(f'arm 2 loaded (eval only, no retraining): d_struct {ck["d_struct"]}')

    with torch.no_grad():
        pool_tab = m.card_table()[:n_pool]
    card_ci = np.array([ident.get(n, 0) for n in pool], dtype=np.int64)

    n_score = sum(len(i['rankable']) for i in inc)
    print(f'scoring {n_score} (incidence, member) items ...', flush=True)
    hits = score_items(inc, m, torch, pool_tab, row, n_pool, card_ci)

    train_freq = collections.Counter()
    for d in train:
        train_freq.update(set(d['cards']))

    rows = {}
    for reading in ('rankable', 'strict'):
        for rule in ('primary', 'icc_upper', 'icc_lower'):
            sel, exc = select(inc, rule, reading, train_freq)
            r = readout(sel, hits, icc_one_way)
            r['excluded'] = exc
            rows[f'{reading}/{rule}'] = r

    print()
    print('=' * 78)
    print('LEVEL 2 STEP 1 -- ICC_pair')
    print('=' * 78)
    print(f'{"readout":<22} {"ICC":>7} {"mbar":>6} {"DEFF":>7} '
          f'{"items":>6} {"clus":>5} {"n_eff":>7} {"excl":>5}')
    print('-' * 78)
    for name, r in rows.items():
        print(f'{name:<22} {r["icc_pair"]:7.4f} {r["mbar"]:6.2f} '
              f'{r["deff_pair"]:7.4f} {r["items"]:6d} {r["clusters"]:5d} '
              f'{r["n_eff"]:7.1f} {r["excluded"]:5d}')
    print('=' * 78)

    iccs = [r['icc_pair'] for r in rows.values()]
    n_effs = [r['n_eff'] for r in rows.values()]
    print(f'ICC_pair bracket : {min(iccs):.4f} .. {max(iccs):.4f}')
    print(f'n_eff bracket    : {min(n_effs):.1f} .. {max(n_effs):.1f}')
    print(f'the band Step 1 exists to collapse: 149 (cluster end) .. 346 (item end)')

    strict = {k: v for k, v in rows.items() if k.startswith('strict/')}
    rank_ = {k: v for k, v in rows.items() if k.startswith('rankable/')}
    agree = all(abs(strict[f'strict/{r}']['icc_pair']
                    - rank_[f'rankable/{r}']['icc_pair']) < 0.01
                for r in ('primary', 'icc_upper', 'icc_lower'))
    print(f"A2 readings agree within 0.01 ICC: {agree}"
          f"{' -- the ambiguity did not bite' if agree else ' -- IT BIT'}")

    with open(OUT_HITS, 'w', encoding='utf-8', newline='\n') as f:
        for (deck_id, pair, masked), h in sorted(hits.items()):
            f.write(json.dumps({'deck_id': deck_id, 'pair': list(pair),
                                'masked': masked, **h}, sort_keys=True) + '\n')

    GA.publish_derived(
        OUT_JSON, [[k, v['icc_pair'], v['n_eff']] for k, v in rows.items()],
        'Level 2 Step 1: ICC_pair on the purpose-built certified-pair item set '
        'under [Q-7] and Amendment 1. Six readouts -- three masking rules x '
        'two A2 eligibility readings, neither chosen. Evaluation only, on the '
        'existing arm-2 checkpoint; no retraining. Verdict-protected: the '
        'Level-1 negative held at both ends of the 149-346 band.',
        payload_key='claims',
        readouts=rows,
        incidences=n_items, clusters=n_clusters,
        rankable_both=both, rankable_one=one, rankable_neither=neither,
        ci_fallback_incidences=ci_fallback,
        items_scored=n_score,
        icc_bracket=[min(iccs), max(iccs)],
        n_eff_bracket=[min(n_effs), max(n_effs)],
        a2_readings_agree=agree,
        band_being_collapsed=[EXPECT_CLUSTERS, EXPECT_ITEMS],
        context_regime='A1: whole deck minus the masked member; recall here is '
                       'NOT comparable to the bulk p0 = 0.0693',
        k=K)
    print(f'\nwrote {OUT_JSON} and {OUT_HITS}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
