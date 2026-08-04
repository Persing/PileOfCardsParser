"""What do the triggers in MISSED variants actually listen for?

The consumer-scarcity account was wrong: it compared producers of SACRIFICE to
consumers of SACRIFICE alone, while subsumption means a sacrifice producer
already reaches the DIES (1,225) and LTB (194) listeners. Effective pool ~1,528
against 3,321 producers -- about 2:1, not 30:1. So scarcity inside the
implemented set was never the binding constraint and the misses need a
different account.

Discriminator, per the same re-cut shape as the last two passes:

  misses cluster on TAP / UNTAP / MANA_ADDED / COUNTER_ADDED
      -> they route through events that are not implemented, and the deferred
         vocabulary work should move recall SUBSTANTIALLY

  misses cluster on DIES / ETB, which are already covered
      -> something else is still wrong and the vocabulary work will not fix it

Reported as LIFT against the hit variants, not as a raw share. A raw share
would just re-report which events are common overall; lift isolates what is
distinctive about the misses.
"""
import json
from collections import Counter

import corpus_harness as H
from chain_detector import build_profiles, detect

#: brief section 6. IN = the 8 this slice implements; DEFERRED = named as real
#: gaps and explicitly not built.
IN_SCOPE = {'SACRIFICE', 'DIES', 'LEAVES_BATTLEFIELD', 'PUT_INTO_GRAVEYARD',
            'LIFE_GAINED', 'LIFE_LOST', 'TOKEN_CREATED', 'ETB',
            'PUT_ONTO_BATTLEFIELD'}
DEFERRED = {'TAPPED', 'UNTAPPED', 'MANA_ADDED', 'COUNTER_ADDED', 'EXILE',
            'RETURN_TO_HAND', 'DRAW', 'MILL', 'SEARCH_LIBRARY', 'TAP', 'UNTAP'}
SLICE_NOUNS = ('sacrifice', 'death', 'dies', 'ltb', 'leaves the battlefield',
               'lifegain', 'life gain', 'lifeloss', 'life loss', 'drain',
               'token', 'etb', 'enters')

P = build_profiles(list(H.cards_with_oracle()))
variants = json.load(open('spellbook_eval_set.json', encoding='utf-8'))
el = [v for v in variants
      if v.get('produces')
      and all(any(n in p.lower() for n in SLICE_NOUNS) for p in v['produces'])
      and all(n in P for n in v['cards'])]

miss_c, hit_c = Counter(), Counter()
miss_n = hit_n = 0
no_consumer_at_all = 0
for v in el:
    r = detect([P[n] for n in v['cards']])
    consumed = set()
    for n in v['cards']:
        consumed |= P[n].consumes
    if r['cycle']:
        hit_n += 1
        for e in consumed:
            hit_c[e] += 1
    else:
        miss_n += 1
        if not consumed:
            no_consumer_at_all += 1
        for e in consumed:
            miss_c[e] += 1

print(f"hit {hit_n:,}   miss {miss_n:,}")
print(f"missed variants where NO card consumes anything: {no_consumer_at_all:,} "
      f"({100*no_consumer_at_all/miss_n:.1f}%)")


def bucket(e):
    return 'IN-SCOPE' if e in IN_SCOPE else ('DEFERRED' if e in DEFERRED
                                             else 'other-unimplemented')


print(f"\n{'event':26s} {'miss%':>7s} {'hit%':>7s} {'LIFT':>7s}  bucket")
print('-' * 70)
rows = []
for e in set(miss_c) | set(hit_c):
    m = 100 * miss_c[e] / max(miss_n, 1)
    h = 100 * hit_c[e] / max(hit_n, 1)
    if miss_c[e] < 40:
        continue
    rows.append((m / h if h else float('inf'), e, m, h))
for lift, e, m, h in sorted(rows, reverse=True)[:22]:
    ls = f"{lift:6.2f}" if lift != float('inf') else "   inf"
    print(f"{e:26s} {m:6.1f}% {h:6.1f}% {ls}  {bucket(e)}")

print(f"\nROLLUP -- share of MISSED variants touching at least one event of each kind")
for b in ('IN-SCOPE', 'DEFERRED', 'other-unimplemented'):
    n = sum(1 for v in el
            if not detect([P[x] for x in v['cards']])['cycle']
            and any(bucket(e) == b
                    for x in v['cards'] for e in P[x].consumes))
    print(f"   {b:22s} {n:6,}  {100*n/miss_n:5.1f}%")
