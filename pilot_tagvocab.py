"""[P-22] -- enumerate the arm-2 tag-block vocabulary, and size the card index.

Read-only. Touches no hit vector, no recall number and no lift table: it reports
which events the detector can emit/consume and how many cards the pilot must
carry features for. Run BEFORE the Stage-0 freeze, because the addendum has to
state the tag block as a NUMBER rather than as prose.

Run:  python pilot_tagvocab.py
"""
import collections
import json
import random
import sys

import corpus_harness as H
import chain_detector as CD
from gate1_deck_density import CENSUS
from gate2_edge_lift import load_identity

SEED = 42
SPLIT_TRAIN_FRAC = 0.80
MIN_DECK_CARDS, MAX_DECK_CARDS = 10, 150
MARGINAL_MIN_DECKS = 20


def load_split_raw():
    """gate6_eligibility.load_split(), but keeping the commander name."""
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
                decks.append((d.get('deck_id'), d.get('commander'), cards))
    rng = random.Random(SEED)
    order = list(range(len(decks)))
    rng.shuffle(order)
    ntr = int(round(SPLIT_TRAIN_FRAC * len(decks)))
    return ([decks[i] for i in sorted(order[:ntr])],
            [decks[i] for i in sorted(order[ntr:])])


def main():
    train, hold = load_split_raw()
    print(f"split: {len(train):,} training / {len(hold):,} holdout")

    freq = collections.Counter()
    for _id, _cmd, cards in train:
        freq.update(cards)
    vocab = sorted(n for n, c in freq.items() if c >= MARGINAL_MIN_DECKS)
    vset = set(vocab)
    print(f"[P-16] pool: {len(vocab):,} cards in >= {MARGINAL_MIN_DECKS} training decks")

    ident = load_identity()
    extra = set()
    for _id, cmd, _cards in train + hold:
        if cmd and cmd in ident and cmd not in vset:
            extra.add(cmd)
        elif cmd and cmd not in ident:
            front = cmd.split('//')[0].strip()
            if front in ident and front not in vset:
                extra.add(front)
    print(f"commanders outside the pool needing an index row: {len(extra):,}")
    print(f"total card-index rows for the pilot: {len(vocab) + len(extra):,}")

    print("\nprofiling the corpus once (build_profiles) ...", flush=True)
    profiles = CD.build_profiles(list(H.cards_with_oracle()))
    print(f"profiles: {len(profiles):,} cards")

    prod = collections.Counter()
    cons = collections.Counter()
    for p in profiles.values():
        prod.update(p.produces or ())
        cons.update(p.consumes or ())

    v_corpus = sorted(set(prod) | set(cons))
    print(f"\nV, realised over the whole detector corpus: {len(v_corpus)} events")
    for e in v_corpus:
        print(f"  {e:26s} produces {prod.get(e,0):6,}  consumes {cons.get(e,0):6,}")

    idx_names = set(vocab) | extra
    prod_i = collections.Counter()
    cons_i = collections.Counter()
    for n in idx_names:
        p = profiles.get(n)
        if p is None:
            continue
        prod_i.update(p.produces or ())
        cons_i.update(p.consumes or ())
    v_pool = sorted(set(prod_i) | set(cons_i))
    print(f"\nV, realised over the pilot's index rows only: {len(v_pool)} events")
    missing = sorted(set(v_corpus) - set(v_pool))
    print(f"  events in the corpus but not in the index: {missing or 'none'}")

    # ── tag-block coverage audit ─────────────────────────────────────────────
    # The detector corpus (scryfall_corpus_full.json) is a SUBSET of Scryfall's
    # oracle dump: it carries no MDFC/split names at all, no vanilla cards with
    # empty oracle text, and no token names. Those rows get an all-zero tag
    # block. For a vanilla dual land or a token that is CORRECT -- it emits and
    # consumes nothing. For an MDFC with real rules text it is a genuine
    # feature loss, and it is disclosed rather than absorbed because the
    # direction is unfavourable: an empty tag block weakens arm 2, which lowers
    # p0, lowers n_min, and points LIVE-ward.
    #
    # Front-face fallback was measured and yields ZERO additional profiles --
    # the corpus does not carry the front face either -- so no normalisation
    # rule can recover these. Recorded so the next reader does not re-try it.
    no_profile = sorted(n for n in idx_names if n not in profiles)
    front_recovers = sum(1 for n in no_profile
                         if '//' in n and n.split('//')[0].strip() in profiles)
    pool_missing = sorted(n for n in vocab if n not in profiles)
    mdfc_missing = [n for n in pool_missing if '//' in n]
    plain_missing = [n for n in pool_missing if '//' not in n]
    print(f"\ntag-block coverage:")
    print(f"  index rows                        : {len(idx_names):,}")
    print(f"  with a detector profile           : {len(idx_names)-len(no_profile):,}")
    print(f"  WITHOUT a profile (all-zero tags) : {len(no_profile):,}")
    print(f"    recoverable by front face       : {front_recovers}  (measured, not assumed)")
    print(f"  of the [P-16] scored pool ({len(vocab):,})   : {len(pool_missing):,} without a profile")
    print(f"    MDFC/split (real feature loss)  : {len(mdfc_missing):,}")
    print(f"    plain names (vanilla/tokens)    : {len(plain_missing):,}")
    print(f"    e.g. {plain_missing[:6]}")

    print(f"\n[P-22] tag block = 2 * |V| = {2*len(v_corpus)} dims "
          f"(produces {len(v_corpus)} + consumes {len(v_corpus)})")
    print(f"arm-2 struct width = 19 + {2*len(v_corpus)} = {19 + 2*len(v_corpus)}")

    json.dump({'v_corpus': v_corpus, 'v_pool': v_pool,
               'n_vocab': len(vocab), 'n_extra_commanders': len(extra),
               'n_index_rows': len(vocab) + len(extra),
               'n_rows_without_profile': len(no_profile),
               'front_face_recovers': front_recovers,
               'pool_rows_without_profile': len(pool_missing),
               'pool_missing_mdfc': len(mdfc_missing),
               'pool_missing_plain': len(plain_missing),
               'tag_dims': 2 * len(v_corpus),
               'arm2_struct_width': 19 + 2 * len(v_corpus)},
              open('pilot_tagvocab.json', 'w', encoding='utf-8'),
              indent=1, sort_keys=True)
    print("\nwrote pilot_tagvocab.json")


if __name__ == '__main__':
    main()
