"""Re-cut recall per (variant, in-scope-feature) pair.

Whole-variant recall answers "did we find every cycle in variants that produce
ONLY our 8 events". That conflates scope with capability: a variant producing
`Infinite ETB` alongside `Infinite landfall triggers` is dropped entirely, and
the slice is penalised for a feature it was never scoped to reach.

Per-pair holds scope constant. Denominator: every (variant, feature) pair whose
feature is one of the 8 in-scope events. Numerator: pairs whose variant the
detector solved.

TWO CUTS, because "solved" has a weak and a strong reading and they answer
different questions:

  LOOSE   the detector found A cycle in that variant
  STRICT  the cycle it found actually PUMPS this feature

and one bias check, which is the reason to be careful with this metric at all:
a variant can produce an in-scope FEATURE from an out-of-scope ENGINE. Infinite
mana that activates an ETB ability produces `Infinite ETB` through a mana loop
the slice cannot see by construction. Splitting pure-scope from mixed-scope
variants shows how much of the denominator is unreachable for that reason
rather than because the model is weak.
"""
import json
from collections import Counter, defaultdict

import corpus_harness as H
from chain_detector import build_profiles, detect
from event_lattice import matches

#: the brief's section 6 in-scope set, as feature-string probes
FEATURE_EVENT = [
    ('SACRIFICE',          ('sacrifice',)),
    ('DIES',               ('death', 'dies', 'die ')),
    ('LEAVES_BATTLEFIELD', ('ltb', 'leaves the battlefield')),
    ('LIFE_GAINED',        ('lifegain', 'life gain', 'drain')),
    ('LIFE_LOST',          ('lifeloss', 'life loss', 'drain')),
    ('TOKEN_CREATED',      ('token',)),
    ('ETB',                ('etb', 'enters')),
]
#: the family the bar is being set on
BAR_FAMILY = {'SACRIFICE', 'DIES', 'LEAVES_BATTLEFIELD'}


def classify(feature):
    """Which in-scope events does this produced-feature string name?"""
    f = feature.lower()
    return {ev for ev, probes in FEATURE_EVENT if any(p in f for p in probes)}


corpus = list(H.cards_with_oracle())
P = build_profiles(corpus)
variants = json.load(open('spellbook_eval_set.json', encoding='utf-8'))

resolvable = [v for v in variants
              if v.get('produces') and all(n in P for n in v['cards'])]
print(f"eval variants: {len(variants):,}   "
      f"resolvable locally with produces: {len(resolvable):,}")

pairs_tot = Counter()
pairs_loose = Counter()
pairs_strict = Counter()
purity = defaultdict(lambda: [0, 0])       # bucket -> [hit, total]
fam_tot = fam_loose = fam_strict = 0
cache = {}

for v in resolvable:
    key = tuple(v['cards'])
    if key not in cache:
        cache[key] = detect([P[n] for n in v['cards']])
    r = cache[key]
    got = bool(r['cycle'])
    # `r['pumped']` is edge events, which are CONSUMER-side wants -- SACRIFICE
    # is a COST and consumes nothing (section 6), and almost nothing triggers
    # on a token being created, so reading it here scored those events at ~0
    # for a reason that has nothing to do with capability. What the cycle
    # PRODUCES is the union of its members' produces.
    pumped = set()
    if got:
        for m in set(r['cycle']):
            pumped |= P[m].produces
    feats = v['produces']
    in_scope = [(f, classify(f)) for f in feats]
    in_scope = [(f, e) for f, e in in_scope if e]
    if not in_scope:
        continue
    # is EVERY produced feature in scope, or is this a mixed variant?
    mixed = any(not classify(f) for f in feats)
    bucket = 'mixed (some feature out of scope)' if mixed else 'pure (all features in scope)'
    for f, evs in in_scope:
        for ev in evs:
            pairs_tot[ev] += 1
            if got:
                pairs_loose[ev] += 1
            # Through the LATTICE, not by set intersection: section 6 records
            # that DIES / LEAVES_BATTLEFIELD / ETB never emit from surface
            # text and are reachable only by entailment, so a raw `produces`
            # test scores them 0 for a reason that is not capability.
            if got and matches(pumped, ev):
                pairs_strict[ev] += 1
        purity[bucket][1] += 1
        if got:
            purity[bucket][0] += 1
        if evs & BAR_FAMILY:
            fam_tot += 1
            fam_loose += 1 if got else 0
            fam_strict += 1 if (got and any(matches(pumped, e)
                                            for e in evs & BAR_FAMILY)) else 0

T = sum(pairs_tot.values())
L = sum(pairs_loose.values())
S = sum(pairs_strict.values())
print(f"\n(variant, in-scope-feature) pairs: {T:,}")
print(f"   LOOSE  (variant solved):            {L:6,}   {100*L/T:5.1f}%")
print(f"   STRICT (cycle pumps that feature):  {S:6,}   {100*S/T:5.1f}%")

print(f"\nper in-scope event:")
print(f"   {'event':20s} {'pairs':>8s} {'loose':>8s} {'strict':>8s}")
for ev, _ in sorted(pairs_tot.items(), key=lambda x: -x[1]):
    t = pairs_tot[ev]
    print(f"   {ev:20s} {t:8,} {100*pairs_loose[ev]/t:7.1f}% "
          f"{100*pairs_strict[ev]/t:7.1f}%")

print(f"\nTHE BAR FAMILY -- sacrifice / death / leaves-battlefield")
print(f"   pairs {fam_tot:,}   LOOSE {100*fam_loose/max(fam_tot,1):.1f}%   "
      f"STRICT {100*fam_strict/max(fam_tot,1):.1f}%")

print(f"\nBIAS CHECK -- in-scope feature, possibly out-of-scope ENGINE:")
for b, (h, t) in sorted(purity.items()):
    print(f"   {b:36s} {t:7,} pairs   solved {100*h/max(t,1):5.1f}%")
