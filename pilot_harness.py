"""ARM-2 PILOT -- the split, pool, index and masked-item substrate. No model.

Everything here is frozen upstream. Nothing in this file is a choice:

  fresh_concentration_criterion_v1.md   [P-0] corpus, [P-1] deck-level split at
                                        seed 42, [P-2] 80/20, [P-4] recall@10 at
                                        the masked-item level with a CI-legal
                                        candidate pool
  pilot_prereg_v1.md                    [P-16] pool = the >=20-training-deck
                                        vocabulary, [P-18] 10 items/deck at seed
                                        42 under the training curriculum

WHY THIS FILE EXISTS AT ALL, rather than reusing gate6.load_split() directly:
that loader returns bare card SETS. The DeckTower needs the commander token and
the candidate mask needs the commander's colour identity, neither of which
survives a set. So load_split_full() reproduces gate6's filter and shuffle
EXACTLY and keeps the deck id and commander alongside. `assert_split_matches()`
is not decoration -- a split that drifts silently would be compared against a
ceiling (149-346) computed on the other one, and the comparison is the verdict.

THE ITEM SET PERSISTED HERE IS THE BULK SET, for p0 only. The certified-pair
item set that Stage 6 would need to pin the ICC is deliberately NOT built: under
the [P-20] exit rule the NEGATIVE exit can fire first, and building it now would
be spending against a branch that may never be taken.

Run:  python pilot_harness.py
"""
import collections
import hashlib
import json
import random
import sys

from gate1_deck_density import CENSUS
from gate2_edge_lift import load_identity

# ── frozen, all of it ─────────────────────────────────────────────────────────
SEED = 42                            # [P-1]
SPLIT_TRAIN_FRAC = 0.80              # [P-2]
MIN_DECK_CARDS, MAX_DECK_CARDS = 10, 150      # [P-0] + prereg v1 Amendment 1
MARGINAL_MIN_DECKS = 20              # [P-16]
ITEMS_PER_DECK = 10                  # [P-18]
FEW_FRAC, FEW_MAX = 0.5, 12          # [P-18], mirroring MaskingDeckDataset
K = 10                               # [P-4]

#: What the frozen protocol must reproduce. Asserted, never inferred.
EXPECT_TRAIN, EXPECT_HOLDOUT = 3664, 916
EXPECT_POOL = 3356

ITEMS_PATH = 'pilot_items_v1.jsonl'


def load_split_full():
    """[P-0]/[P-1]/[P-2], keeping deck_id and commander.

    Byte-for-byte the same filter, dedupe, shuffle and cut as
    gate6_eligibility.load_split(); only the return shape differs.
    """
    ident = load_identity()
    decks = []
    with open(CENSUS, encoding='utf-8') as f:
        for line in f:
            d = json.loads(line)
            listed = d.get('card_names') or []
            if not listed:
                continue
            cards, seen = [], set()
            for x in listed:
                n = x if x in ident else x.split('//')[0].strip()
                if n in ident and n not in seen:
                    seen.add(n)
                    cards.append(n)
            if MIN_DECK_CARDS <= len(cards) <= MAX_DECK_CARDS:
                decks.append({'deck_id': d.get('deck_id'),
                              'commander': d.get('commander'),
                              'cards': cards})
    rng = random.Random(SEED)
    order = list(range(len(decks)))
    rng.shuffle(order)
    ntr = int(round(SPLIT_TRAIN_FRAC * len(decks)))
    return ([decks[i] for i in sorted(order[:ntr])],
            [decks[i] for i in sorted(order[ntr:])])


def assert_split_matches(train, hold):
    """The reproducibility guard. gate6 is the authority; we must equal it."""
    import gate6_eligibility as G6
    g_train, g_hold = G6.load_split()
    assert len(train) == len(g_train) == EXPECT_TRAIN, (
        f'train {len(train)} vs gate6 {len(g_train)} vs expected {EXPECT_TRAIN}')
    assert len(hold) == len(g_hold) == EXPECT_HOLDOUT, (
        f'holdout {len(hold)} vs gate6 {len(g_hold)} vs expected {EXPECT_HOLDOUT}')
    for ours, theirs in ((train, g_train), (hold, g_hold)):
        for i, (a, b) in enumerate(zip(ours, theirs)):
            if set(a['cards']) != b:
                raise AssertionError(f'deck {i} differs from gate6: '
                                     f'{sorted(set(a["cards"]) ^ b)[:5]}')
    return True


def build_pool(train):
    """[P-16]: names in >= MARGINAL_MIN_DECKS training decks. The scored pool."""
    freq = collections.Counter()
    for d in train:
        freq.update(d['cards'])
    return sorted(n for n, c in freq.items() if c >= MARGINAL_MIN_DECKS)


def resolve_commander(deck, ident):
    """Commander name as it appears in `ident`, or None."""
    cmd = deck.get('commander')
    if not cmd:
        return None
    if cmd in ident:
        return cmd
    front = cmd.split('//')[0].strip()
    return front if front in ident else None


def build_index(pool, decks_all, ident):
    """Pool rows first, then commanders that need a row but are not candidates.

    Candidacy is `row < len(pool)`. Commanders below the [P-16] floor still need
    features so the DeckTower can see them, but they are never scoreable -- the
    same separation MagicSpike makes with extend_card_index_for_commanders.
    """
    pset = set(pool)
    extra = set()
    for d in decks_all:
        c = resolve_commander(d, ident)
        if c and c not in pset:
            extra.add(c)
    index = list(pool) + sorted(extra)
    return index, {n: i for i, n in enumerate(index)}


def commander_ci(deck, ident):
    """[P-4] candidate legality. Falls back to the OR of the deck's own cards.

    DIRECTION, per pilot_prereg_v1.md: the fallback is a LOWER bound on true
    identity, so it shrinks the legal pool, eases recall@10, raises p0_UCL and
    points NEGATIVE-ward. It fires on 44 of 916 holdout decks. Stated rather
    than left implicit -- gate2 documents the bound but not its direction.
    """
    c = resolve_commander(deck, ident)
    if c is not None:
        return ident[c], True
    m = 0
    for n in deck['cards']:
        m |= ident.get(n, 0)
    return m, False


def item_id(deck_id, target, context):
    h = hashlib.sha1('|'.join(sorted(context)).encode('utf-8')).hexdigest()[:12]
    return f'{deck_id}:{target}:{h}'


def generate_items(hold, pool, ident, per_deck=ITEMS_PER_DECK, seed=SEED):
    """[P-18]. One item = one masked card occurrence in one holdout deck.

    Curriculum mirrors MaskingDeckDataset (few_frac, few_max) so p0 measures arm
    2 at the operating point it was trained for. Context is restricted to cards
    that HAVE an index row; the target is additionally restricted to the [P-16]
    pool, because a target outside the pool cannot be ranked within it.

    DUPLICATE DRAWS ARE DROPPED, per the prereg v1 [P-18] amendment. Sampling
    10 targets-with-context per deck draws with replacement from a small space,
    so short decks repeat items. A repeated item is the SAME masked task scored
    twice -- correlated 1.0 by construction -- which would inflate [P-21]'s
    ICC_deck with an artifact carrying no information. Dedupe is mechanical
    (keep first by item_id) and was fixed before any model existed.
    """
    pset = set(pool)
    rng = random.Random(seed)
    items, seen_ids = [], set()
    for d in hold:
        cid, resolved = commander_ci(d, ident)
        cmd = resolve_commander(d, ident)
        # context candidates: anything with a row (pool ∪ commanders)
        # target candidates: pool only, and never the commander
        ctx_pool = [c for c in d['cards'] if c in pset]
        tgt_pool = [c for c in ctx_pool if c != cmd]
        if len(tgt_pool) < 1 or len(ctx_pool) < 2:
            continue
        for _ in range(per_deck):
            target = rng.choice(tgt_pool)
            rest = [c for c in ctx_pool if c != target]
            max_show = len(rest)
            if max_show <= 0:
                continue
            if rng.random() < FEW_FRAC:
                k_show = rng.randint(0, min(FEW_MAX, max_show))
            else:
                k_show = rng.randint(min(FEW_MAX + 1, max_show), max_show)
            perm = rest[:]
            rng.shuffle(perm)
            context = perm[:k_show]
            assert target not in context, 'LEAK: target present in context'
            iid = item_id(d['deck_id'], target, context)
            if iid in seen_ids:
                continue
            seen_ids.add(iid)
            items.append({
                'item_id': iid,
                'deck_id': d['deck_id'],
                'commander': cmd,
                'commander_resolved': resolved,
                'ci': cid,
                'context': context,
                'target': target,
            })
    return items


def main(argv):
    ident = load_identity()
    train, hold = load_split_full()
    print(f'split: {len(train):,} training / {len(hold):,} holdout')

    print('checking against gate6_eligibility.load_split() ...', flush=True)
    assert_split_matches(train, hold)
    print('  identical, deck for deck')

    pool = build_pool(train)
    assert len(pool) == EXPECT_POOL, f'pool {len(pool)} != {EXPECT_POOL}'
    print(f'[P-16] pool: {len(pool):,} cards')

    index, _row = build_index(pool, train + hold, ident)
    print(f'index rows: {len(index):,} '
          f'({len(pool):,} candidates + {len(index)-len(pool):,} commanders)')

    items = generate_items(hold, pool, ident)
    decks_used = len({i['deck_id'] for i in items})
    unresolved = sum(1 for d in hold if not commander_ci(d, ident)[1])
    print(f'[P-18] items: {len(items):,} over {decks_used:,} holdout decks')
    print(f'  distinct item_ids: {len({i["item_id"] for i in items}):,}')
    print(f'  holdout decks on the CI fallback: {unresolved} '
          f'(negative-ward, disclosed)')
    ctx_len = [len(i['context']) for i in items]
    print(f'  context length: min {min(ctx_len)} median '
          f'{sorted(ctx_len)[len(ctx_len)//2]} max {max(ctx_len)}')

    with open(ITEMS_PATH, 'w', encoding='utf-8', newline='\n') as f:
        for it in items:
            f.write(json.dumps(it, sort_keys=True) + '\n')
    print(f'wrote {ITEMS_PATH}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
