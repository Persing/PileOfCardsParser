"""ARM-2 PILOT -- train the tags-only control arm on the frozen training split.

Arm 2 = arm 1 + the [P-22] per-card tag block. Per [P-3] there is NO pairwise
term; arm 3's adjacency is outside this build entirely and stays outside until
section 4 signs.

MagicSpike's own train.py cannot be invoked: it is wired to deck_splits.json and
the 164-deck precon deck_artifact, not to the archidekt corpus [P-0] froze. So
its PARTS are imported -- Recommender, MaskingDeckDataset, collate_masked_batch,
info_nce_in_batch -- and driven over the frozen 3,664-deck training split here.
Nothing in MagicSpike is modified.

Hyperparameters are carried over from train.py unchanged rather than tuned. This
is a control arm whose only job is to produce a defensible p0; tuning it would
be tuning the bar, since n_min is monotone in p0.

Run:  python pilot_train_arm2.py [--epochs 60]
"""
import argparse
import json
import os
import sys
import time

import numpy as np

from gate1_deck_density import ORACLE
from gate2_edge_lift import load_identity
from pilot_harness import (load_split_full, build_pool, build_index,
                           resolve_commander)

MS = os.path.abspath(os.path.join(os.path.dirname(ORACLE), '..'))
if MS not in sys.path:
    sys.path.insert(0, MS)

CKPT = 'pilot_arm2_model.pt'

# train.py defaults, carried over verbatim
EPOCHS, BATCH, LR, WD, TEMP = 60, 32, 3e-4, 1e-4, 0.07
D_MODEL, N_LAYERS, N_HEADS, DROPOUT, SEED = 256, 3, 4, 0.1, 42


def build_training_decks(train, row, ident):
    """MagicSpike deck format: {'commander_idx', 'card_idx'} over index rows.

    card_idx EXCLUDES the commander (data.py:9). Cards with no index row -- i.e.
    below the [P-16] floor and not anyone's commander -- are dropped, which is
    gate5's precedent for the same vocabulary.
    """
    decks, skipped = [], 0
    for d in train:
        cmd = resolve_commander(d, ident)
        cidx = row.get(cmd) if cmd else None
        cards = [row[c] for c in d['cards'] if c in row and c != cmd]
        if len(cards) < 2:
            skipped += 1
            continue
        decks.append({'commander_idx': cidx, 'card_idx': cards})
    return decks, skipped


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('--epochs', type=int, default=EPOCHS)
    ap.add_argument('--batch-size', type=int, default=BATCH)
    args = ap.parse_args(argv)

    import torch
    from torch.utils.data import DataLoader
    from model import Recommender
    from data import MaskingDeckDataset, collate_masked_batch
    from loss import info_nce_in_batch

    ident = load_identity()
    train, hold = load_split_full()
    pool = build_pool(train)
    index, row = build_index(pool, train + hold, ident)

    text = torch.from_numpy(np.load('pilot_text_emb.npy'))
    struct = torch.from_numpy(np.load('pilot_struct_arm2.npy'))
    assert text.shape[0] == struct.shape[0] == len(index), 'feature/index mismatch'
    print(f'features: text {tuple(text.shape)}  struct_arm2 {tuple(struct.shape)}')

    decks, skipped = build_training_decks(train, row, ident)
    print(f'training decks: {len(decks):,} (skipped {skipped} with <2 resolved cards)')

    torch.manual_seed(SEED)
    m = Recommender(text, struct, d_model=D_MODEL, n_layers=N_LAYERS,
                    n_heads=N_HEADS, p_drop=DROPOUT)
    n_par = sum(p.numel() for p in m.parameters() if p.requires_grad)
    print(f'Recommender: {n_par:,} trainable params, d_struct={struct.shape[1]}')

    opt = torch.optim.AdamW(m.parameters(), lr=LR, weight_decay=WD)
    ds = MaskingDeckDataset(decks, few_frac=0.5, few_max=12, seed=SEED)
    loader = DataLoader(ds, batch_size=args.batch_size, shuffle=True,
                        collate_fn=collate_masked_batch, drop_last=True)
    print(f'DataLoader: {len(loader)} batches/epoch @ {args.batch_size}')

    t0 = time.time()
    m.train()
    first = None
    for ep in range(1, args.epochs + 1):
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
        if ep % 5 == 0 or ep == 1 or ep == args.epochs:
            print(f'  epoch {ep:3d}/{args.epochs}  loss {avg:.4f}  '
                  f'({time.time()-t0:.0f}s)', flush=True)

    torch.save({'model_state': m.state_dict(), 'arm': 2,
                'd_text': int(text.shape[1]), 'd_struct': int(struct.shape[1]),
                'n_cards': int(text.shape[0]), 'n_pool': len(pool),
                'epochs': args.epochs, 'batch_size': args.batch_size,
                'seed': SEED, 'lr': LR, 'weight_decay': WD, 'temperature': TEMP,
                'd_model': D_MODEL, 'n_layers': N_LAYERS, 'n_heads': N_HEADS,
                'dropout': DROPOUT,
                'train_loss_first': first, 'train_loss_final': avg,
                'elapsed_s': time.time() - t0}, CKPT)
    print(f'wrote {CKPT}  (loss {first:.4f} -> {avg:.4f}, '
          f'{time.time()-t0:.0f}s)')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
