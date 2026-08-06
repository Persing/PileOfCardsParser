"""ARM-3-LITE -- the scoring-time residual, as a WRAPPER around MagicSpike.

Not a runnable driver; `level2_arm3_lite_run.py` is. This module holds the
residual, the loss that carries it, the lambda=0 identity control, and the two
scorers.

WHY A WRAPPER AND NOT AN EDIT (A33). `Recommender` is two-tower: the deck
collapses to a single vector z BEFORE any candidate is seen, and
`scores = pool_tab @ z` carries no term depending jointly on (individual
context card, candidate). Arm 3's pairwise signal cannot be expressed inside
that form. So it is injected at SCORING time instead:

    s(c) = z . e_c  +  sum_k lambda_k * mean_{x in context} A_k[x, c]

`model.py`, `data.py` and `loss.py` are imported BYTE-IDENTICAL, exactly as
`level2_device_arm.py` established for CUDA. The CPU baseline's bit-for-bit
reproduction was established against those bytes and is a registered asset.

THE TERM IS A RESIDUAL, SO ARM 2 IS EXACTLY ARM 3 AT lambda = 0. That is what
pairs the arms by construction rather than by arrangement, and §7 records
pairing as this system's single highest-leverage design move -- four wins deep
before this one. The identity is ASSERTED at runtime by `assert_lambda0_
identity`, not assumed: per A12 a control failure VOIDS the comparison rather
than deciding it, and per A24 a control that can pass for the wrong reason has
verified nothing.

WHAT IS REGISTERED AND WHERE (nothing below is chosen in this file):

  A33    the residual's form; three lambdas, one per edge kind; byte-identical
         MagicSpike; cards outside the adjacency contribute exactly 0
  A33.1  A_k is the SYMMETRIC CLOSURE of the artifact's directed triples, and
         BINARY -- presence, not multiplicity
  A34    lambda is a learned parameter from a ZERO init, fitted by the same
         AdamW on the same training decks; aggregation over context is the
         MEAN, never the sum
  A35    whole_deck context throughout; certified-pair primary, bulk bridge
  A36    p_disc = (b + c)/n, b and c reported separately

"CONTEXT" MEANS THE SAME THING IN BOTH TERMS. The residual averages over the
same index rows the DeckTower is given -- commander included when it has a row.
Letting the two terms disagree about what the context is would make the
residual a function of a set nothing else in the model sees.
"""
import collections

import numpy as np

import gate_artifacts as GA
from chain_detector import EDGE_EVENT, EDGE_RESOURCE, EDGE_ENABLE
from gate5_cooccur_saturation import wilson_upper
from pilot_eval_arm2 import icc_one_way
from pilot_harness import K, ITEMS_PER_DECK

ADJACENCY = 'level2_arm3_adjacency_v1.json'
KINDS = (EDGE_EVENT, EDGE_RESOURCE, EDGE_ENABLE)
N_KINDS = len(KINDS)


# ── A33.1: the artifact's directed triples, read as a symmetric binary closure ─

def load_adjacency(torch, row, n_pool, n_index, dev):
    """-> (A, meta). A is (N_KINDS, n_index, n_index) float32 on `dev`.

    The artifact stores DIRECTED (src, dst, kind) triples; A33.1 registers the
    wrapper's reading of it as the SYMMETRIC closure, because a qualifying pair
    is unordered and [Q-7].3 masks both members -- a directed-only
    A_k[context -> candidate] would score half of every certified pair at
    exactly zero BY CONSTRUCTION.

    SQUARE OVER THE INDEX, not the pool, and the reason is a real trap. At
    EVAL the candidate is always a pool row, but at TRAINING the in-batch
    positive comes from `build_training_decks`, which admits any indexed card
    -- including a card that is some other deck's commander and sits below the
    [P-16] floor, i.e. row >= n_pool. A pool-width candidate axis would index
    out of bounds on exactly those positives. Their adjacency is all-zero by
    construction (the artifact covers pool cards only), which is A33's
    registered "cards outside the adjacency contribute exactly 0" -- so the
    wider axis changes no value, only the shape that can hold them.

    Loaded through `gate_artifacts.load_derived`. THE LOADER IS THE VERIFIER;
    there is no other access path and the recipe is not one.
    """
    doc = GA.load_derived(ADJACENCY, 'edges')
    kind_ix = {k: i for i, k in enumerate(KINDS)}
    ks, rs_, rd_ = [], [], []
    for src, dst, kind in doc['edges']:
        a, b = row.get(src), row.get(dst)
        if a is None or b is None:
            continue
        ks.append(kind_ix[kind])
        rs_.append(a)
        rd_.append(b)
    placed = len(ks)
    Anp = np.zeros((N_KINDS, n_index, n_index), dtype=np.float32)
    ks = np.asarray(ks)
    rs_, rd_ = np.asarray(rs_), np.asarray(rd_)
    Anp[ks, rs_, rd_] = 1.0          # A33.1 symmetric closure
    Anp[ks, rd_, rs_] = 1.0
    A = torch.from_numpy(Anp)
    meta = {'triples': doc['n'], 'triples_placed': placed,
            'nnz_per_kind': [int(A[i].sum().item()) for i in range(N_KINDS)],
            'n_unprofiled_pool_cards': doc['n_unprofiled'],
            'unprofiled_pool_cards': doc['unprofiled_pool_cards'],
            'sha256': doc['sha256'], 'kinds': list(KINDS),
            'reading': 'A33.1 symmetric closure, binary'}
    return A.to(dev), meta


# ── A33/A34: the residual ─────────────────────────────────────────────────────

def eval_residual(A, lam, ctx_rows, n_pool):
    """The scoring-time residual for ONE item -> (n_pool,) tensor, or None.

    `ctx_rows` is the SAME index-row list handed to `encode_deck`, commander
    included. A34's registered aggregation is the MEAN over context, never the
    sum: a sum scales with deck size, which under A1's whole-deck regime would
    let context length proxy for adjacency density.
    """
    if lam is None or not len(ctx_rows):
        return None
    g = A[:, ctx_rows, :n_pool].mean(dim=1)    # (N_KINDS, n_pool)
    return (lam[:, None] * g).sum(dim=0)       # (n_pool,)


def batch_residual(A, lam, ctx_idx, pad_mask, positives):
    """Training-time residual as the (B, B) matrix added to the InfoNCE logits.

    Cell (i, j) is deck i's context scored against deck j's positive card --
    which is exactly what the in-batch negatives compare. Computed as a
    row-normalised context indicator times A's columns at `positives`, so the
    cost is a (B, n_index) @ (n_index, B) matmul per kind rather than a gather
    of the full candidate axis.
    """
    B, L = ctx_idx.shape
    n_index = A.shape[1]
    keep = (~pad_mask).to(A.dtype)                              # (B, L)
    cnt = keep.sum(dim=1).clamp(min=1.0)                        # (B,)
    M = A.new_zeros(B, n_index)
    M.scatter_add_(1, ctx_idx, keep)          # pad rows gather 0 but carry 0
    M = M / cnt[:, None]                      # A34: MEAN, never sum
    cols = A[:, :, positives]                                   # (KIND, n_index, B)
    out = None
    for k in range(A.shape[0]):
        term = lam[k] * (M @ cols[k])                           # (B, B)
        out = term if out is None else out + term
    return out


def info_nce_with_residual(z, pos_repr, positives, residual, temperature=0.07,
                           mask_dup_positives=True):
    """`loss.info_nce_in_batch` with the A33 residual added to the logits.

    Deliberately a LINE-FOR-LINE mirror of the frozen function, with exactly
    one added term. It is not a re-implementation to be trusted on inspection:
    `assert_lambda0_identity` proves the two agree at lambda = 0 on every run,
    and a mismatch VOIDS the comparison per A12.
    """
    import torch
    import torch.nn.functional as F
    B = z.shape[0]
    logits = (z @ pos_repr.t()) / temperature
    if residual is not None:
        logits = logits + residual                              # <- the ONLY change
    if mask_dup_positives:
        same = positives.unsqueeze(0) == positives.unsqueeze(1)
        off_diag_dups = same & ~torch.eye(B, dtype=torch.bool, device=z.device)
        logits = logits.masked_fill(off_diag_dups, float('-inf'))
    target = torch.arange(B, device=z.device)
    return F.cross_entropy(logits, target)


class LambdaHead:
    """Holds lambda. A34: shape (3,), initialised at EXACTLY zero.

    `torch.zeros` draws no random numbers, so a model built before this head is
    bit-identical to the arm-2 model built at the same seed -- which is what
    makes the two arms share a data order and therefore pair cleanly.
    """

    def __init__(self, torch, dev):
        self.lam = torch.zeros(N_KINDS, dtype=torch.float32,
                               device=dev, requires_grad=True)

    def parameters(self):
        return [self.lam]

    def value(self):
        return [float(x) for x in self.lam.detach().cpu()]


# ── A33's runtime control ─────────────────────────────────────────────────────

def assert_lambda0_identity(torch, A, z, pos_repr, positives, ctx_idx,
                            pad_mask, temperature, tol=1e-6, probe=0.5):
    """A33's registered control, TWO-SIDED. Arm 3 at lambda = 0 IS arm 2, and
    arm 3 at lambda != 0 is NOT -- or nothing runs.

    Per A12 a control failure is not a finding: it VOIDS the comparison rather
    than deciding it.

    A24 IS WHY THIS HAS TWO SIDES. `A control that passes by cancellation has
    verified nothing.` A one-sided check -- feed a hand-made zero matrix, see
    the loss match -- is satisfied just as well by a residual wired to a
    disconnected tensor, or to an A_k that is silently all zeros, or to a
    `batch_residual` that returns zeros for the wrong reason. Those are exactly
    the failures that would drive p_disc to 0 and manufacture SUFFICIENT-TODAY.
    So:

      side 1  the residual travels through `batch_residual` at lambda = 0 --
              the LIVE path, not a stub -- and must reproduce the frozen
              `info_nce_in_batch` loss AND its gradient wrt z. The gradient is
              checked because a residual shifting every logit by a constant
              leaves the loss unchanged and would pass a loss-only check.
      side 2  the same path at lambda = `probe` must CHANGE the loss. A control
              that can only ever pass at zero has verified that nothing is
              connected, which is the opposite of what it claims.
    """
    from loss import info_nce_in_batch
    zc = z.detach().clone().requires_grad_(True)
    base = info_nce_in_batch(zc, pos_repr, positives, temperature=temperature)
    base.backward()
    g_base = zc.grad.detach().clone()

    lam0 = torch.zeros(N_KINDS, dtype=A.dtype, device=A.device)
    r0 = batch_residual(A, lam0, ctx_idx, pad_mask, positives)
    zw = z.detach().clone().requires_grad_(True)
    got = info_nce_with_residual(zw, pos_repr, positives, r0,
                                 temperature=temperature)
    got.backward()
    g_got = zw.grad.detach().clone()

    d_loss = abs(float(base) - float(got))
    d_grad = float((g_base - g_got).abs().max())

    lamp = torch.full((N_KINDS,), probe, dtype=A.dtype, device=A.device)
    rp = batch_residual(A, lamp, ctx_idx, pad_mask, positives)
    live = info_nce_with_residual(z.detach(), pos_repr, positives, rp,
                                  temperature=temperature)
    d_live = abs(float(base) - float(live))
    nz = int((rp != 0).sum())

    if d_loss > tol or d_grad > tol:
        raise SystemExit(
            f'CONTROL-FAILURE per A33/A12 (side 1): arm 3 at lambda = 0 is NOT '
            f'arm 2.\n  loss delta {d_loss:.3e}   max grad delta {d_grad:.3e}\n'
            f'This VOIDS the measurement rather than deciding it. The pairing '
            f'that makes p_disc meaningful rests on this identity; establish '
            f'which side is wrong before computing anything.')
    if d_live <= tol or nz == 0:
        raise SystemExit(
            f'CONTROL-FAILURE per A33/A24 (side 2): the residual is INERT.\n'
            f'  loss delta at lambda = {probe}: {d_live:.3e}   '
            f'nonzero residual cells: {nz}\n'
            f'A residual that cannot change the loss would drive p_disc to 0 '
            f'and manufacture SUFFICIENT-TODAY out of a wiring defect. This '
            f'VOIDS the measurement rather than deciding it.')
    return {'loss_base': float(base), 'loss_residual0': float(got),
            'delta_loss': d_loss, 'delta_grad': d_grad, 'tol': tol,
            'probe_lambda': probe, 'loss_at_probe': float(live),
            'delta_loss_at_probe': d_live, 'nonzero_residual_cells': nz,
            'residual_cells': int(rp.numel())}


# ── A35: the two scorers ──────────────────────────────────────────────────────

def _rank_hit(scores, elig, t):
    s = np.where(elig, scores, -np.inf)
    return int(int((s > s[t]).sum()) + 1 <= K)


def score_certified(dev, m, torch, inc, row, n_pool, card_ci, A, lam):
    """PRIMARY population (A35.1): the certified-pair incidences.

    Context is A1's whole deck minus the masked member -- the partner is
    therefore always present, which is the entire point. The scoring block is
    `level2_step1_icc_pair.score_items` / `level2_device_arm.icc_pair_on`,
    reused rather than re-derived: same candidate rule ([P-4] CI-legal, context
    excluded, target re-admitted), same rank convention, same K. The ONE
    difference is the A33 residual, added to `scores` BEFORE the eligibility
    mask and the ranking.
    """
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
                sc = pool_tab @ z[0]
                r = eval_residual(A, lam, ctx, n_pool)
                if r is not None:
                    sc = sc + r
                scores = sc.cpu().numpy()
                elig = (card_ci & ~i['ci']) == 0
                for c in ctx_names:
                    rr = row.get(c)
                    if rr is not None and rr < n_pool:
                        elig[rr] = False
                t = row[masked]
                elig[t] = True
                hits[(i['deck_id'], i['pair'], masked)] = _rank_hit(scores, elig, t)
    return hits


def score_bulk(dev, m, torch, items, deck_cards, row, n_pool, card_ci, A, lam):
    """BRIDGE population (A35.3): the frozen [P-18] bulk items, whole_deck.

    `level2_a4_regime.score` with regime='whole_deck', plus the A33 residual.
    A19 requires an explicit bridge for any cross-context comparison; this is
    it, and it is NOT the decision input.
    """
    with torch.no_grad():
        pool_tab = m.card_table()[:n_pool]
    hits, by_deck = {}, collections.defaultdict(list)
    with torch.no_grad():
        for it in items:
            ctx_names = [c for c in deck_cards[it['deck_id']]
                         if c != it['target'] and c in row]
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
            sc = pool_tab @ z[0]
            r = eval_residual(A, lam, ctx, n_pool)
            if r is not None:
                sc = sc + r
            scores = sc.cpu().numpy()
            elig = (card_ci & ~it['ci']) == 0
            for c in ctx_names:
                rr = row.get(c)
                if rr is not None and rr < n_pool:
                    elig[rr] = False
            t = row[it['target']]
            elig[t] = True
            h = _rank_hit(scores, elig, t)
            hits[it['item_id']] = h
            by_deck[it['deck_id']].append(h)
    return hits, by_deck


def p0_readout(hits_by_deck):
    """[P-21], unchanged: ICC_deck on this arm's own hits, DEFF = 1 + 9*ICC,
    Wilson one-sided 95% upper at n_eff = n_items / DEFF."""
    groups = list(hits_by_deck.values())
    n = sum(len(g) for g in groups)
    k = sum(sum(g) for g in groups)
    p0 = k / n
    icc, *_ = icc_one_way(groups)
    deff = 1.0 + (ITEMS_PER_DECK - 1) * icc
    neff = n / deff
    return {'p0': p0, 'k_hits': k, 'n_items': n, 'icc_deck': icc,
            'deff': deff, 'n_eff': neff,
            'p0_ucl': wilson_upper(p0 * neff, neff)}


# ── A36: the estimator ────────────────────────────────────────────────────────

def discordance(clusters):
    """A36. `clusters` maps cluster key -> list of (hit_arm2, hit_arm3).

    p_disc = (b + c)/n, b = arm-2 hit & arm-3 miss, c = arm-2 miss & arm-3 hit,
    REPORTED SEPARATELY -- their imbalance is the direction of the arm-3 effect
    and is free information that the sum discards.

    The interval is [P-21]'s machinery applied to the DISCORDANCE INDICATOR
    rather than the hit indicator: `icc_one_way` on the per-item 0/1
    discordance, clustered as the population is clustered, deff taking the
    estimator's own mbar, and Wilson one-sided 95% upper at n/deff.
    """
    b = c = n = 0
    groups = []
    for key in sorted(clusters):
        g = []
        for h2, h3 in clusters[key]:
            d = int(h2 != h3)
            b += int(h2 == 1 and h3 == 0)
            c += int(h2 == 0 and h3 == 1)
            g.append(d)
            n += 1
        groups.append(g)
    p = (b + c) / n if n else 0.0
    icc, mbar, m0, k, N = icc_one_way(groups)
    deff = 1.0 + (mbar - 1.0) * icc
    neff = (N / deff) if deff else float(N)
    return {'b': b, 'c': c, 'n_discordant': b + c, 'n_items': n,
            'p_disc': p, 'icc_disc': icc, 'mbar': mbar, 'clusters': k,
            'deff': deff, 'n_eff': neff,
            'p_disc_ucl': wilson_upper(p * neff, neff)}
