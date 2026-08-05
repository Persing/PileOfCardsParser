"""SECTION 3 -- eligibility for the fresh concentration criterion.

Computes max-achievable under PERFECT RECOVERY and compares it to section 2's
registered bar. Every rule this script applies was frozen before it ran:

  section 1 frozen  eb30189   [P-0] [P-1] [P-2] [P-3] [P-4] [P-5] [P-10]
                              [P-13] [P-15]
  section 2 filled  80571c0   [P-6]=0.05  [P-7]=0.05 one-sided  [P-8]=0.80
                              [P-9] two-stage rule, n_min^LB = 124

THE TWO-STAGE [P-9] RULE IS THE WHOLE DECISION PROCEDURE, and it is a
one-directional test:

    n_min ~ z^2 * p_disc / delta^2,  and  p_disc >= |delta|  (validity floor)
    =>  n_min >= z^2 / delta_min = 6.182557 / 0.05 = 124,  FOR EVERY p0

  max-achievable <  124  ->  section 3.3 NEGATIVE established, no pilot ever
  max-achievable >= 124  ->  INCONCLUSIVE. The floor cannot decide it; the
                             arm-2 pilot becomes necessary. An inconclusive
                             stage 1 MAY NOT be narrated into either outcome,
                             least of all into LIVE.

TWO IRREDUCIBLE UNCERTAINTIES, both reported as intervals rather than guessed.
Neither is a defect in this script; both are consequences of computing a
ceiling before the experiment that would resolve them exists.

1. [P-13] UNITS. The registered unit is item-with-clustering-correction,
   n_eff = n_items / DEFF with DEFF = 1 + (mbar-1)*ICC. ICC comes from the
   evaluation run, which does not exist. But n_eff is bounded without it:
   ICC=1 (items within a pair perfectly correlated) collapses each pair to one
   observation; ICC=0 leaves every item independent. So

       n_CLUSTERS  <=  n_eff  <=  n_items

   where a CLUSTER is a pair appearing in at least one HOLDOUT deck. It is not
   n_pairs: a pair absent from the holdout contributes no observation at all,
   and 208 of the 357 qualifying pairs are absent. The first version of this
   script used n_pairs as the lower end and produced n_items < n_pairs, which
   is impossible under the intended bound and is what exposed the error. The
   verdict is decisive only if BOTH ends fall the same side of 124.

2. THE MISSES-SIDE LANDING ESTIMATE IS STRUCTURALLY INCOMPLETE, and it is
   incomplete in the anti-conservative direction. `landing_strata` maps
   Spellbook's `produces` prose through PRODUCES_MAP, which can emit only 13
   stratum names -- and SIX of [P-10]'s fourteen members are not among them:
   event/ATTACKS, event/DAMAGE_TAKEN, event/COMBAT_DAMAGE_DEALT, enable/FODDER,
   event/mixed-events and (mixed kinds). A missed pair can therefore never be
   scored as landing in those six, however it would really land. So the mapped
   count is a LOWER bound on the misses component; the upper bound is every
   reachable miss. Understating the ceiling makes the negative EASIER, so this
   is disclosed and bounded rather than quietly accepted.

Run:  python gate6_eligibility.py
"""
import collections
import json
import math
import os
import random
import sys

import corpus_harness as H
import chain_detector as CD
import gate_artifacts as GA
from gate1_deck_density import CENSUS
from gate2_edge_lift import load_identity
from gate3_miss_autopsy import landing_strata
from gate4_stratum_lift import strata_of
from eval_chain_detector import EVAL_PATH

# ── frozen section 1 ──────────────────────────────────────────────────────────
SEED = 42
SPLIT_TRAIN_FRAC = 0.80
MIN_DECK_CARDS, MAX_DECK_CARDS = 10, 150
P15_PRIMARY = 500                    # c*_applied
P15_FRAGILITY = 813                  # the other end of the fragility band

#: [P-10], transcribed from the frozen registration. Exclusive stratified lift
#: above the bulk band's maximum of 1.141, defined at both ladder rungs.
P10_UNION = {
    'event/LIFE_GAINED', 'event/DISCARD', 'event/TOKEN_CREATED',
    'event/LIFE_LOST', 'event/COMBAT_DAMAGE_DEALT', 'event/DAMAGE_TAKEN',
    'event/SACRIFICE', 'event/ATTACKS', 'event/DRAW', 'event/mixed-events',
    '(mixed kinds)', 'enable/FODDER', 'event/DAMAGE_DEALT',
    'event/PUT_INTO_GRAVEYARD',
}

#: The registration-named subset, for the [P-10] retrofit guard (section 3.3).
#: Excludes the three strata the coverage work introduced, TOKEN_CREATED which
#: was never named, and the two residual categories.
P10_NAMED_ONLY = {
    'event/LIFE_GAINED', 'event/DISCARD', 'event/LIFE_LOST',
    'event/SACRIFICE', 'event/DRAW', 'event/DAMAGE_DEALT',
    'event/PUT_INTO_GRAVEYARD', 'enable/FODDER',
}

# ── frozen section 2 ──────────────────────────────────────────────────────────
DELTA_MIN = 0.05
Z2 = 6.182557                        # (z_.95 + z_.80)^2, one-sided
N_MIN_LB = math.ceil(Z2 / DELTA_MIN)         # 124
P14_RANGE = (0.02, 0.10)


def load_split():
    """[P-0]/[P-1]/[P-2]: archidekt, 10..150 cards, deck-level 80/20 at seed 42."""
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
                decks.append(set(cards))
    rng = random.Random(SEED)
    order = list(range(len(decks)))
    rng.shuffle(order)
    ntr = int(round(SPLIT_TRAIN_FRAC * len(decks)))
    train = [decks[i] for i in sorted(order[:ntr])]
    hold = [decks[i] for i in sorted(order[ntr:])]
    return train, hold


def pair_counts(pairs, decks):
    """pair -> number of decks containing BOTH members."""
    want = collections.defaultdict(int)
    idx = collections.defaultdict(list)
    for k, (a, b) in enumerate(pairs):
        idx[a].append(k)
    for d in decks:
        hit = collections.Counter()
        for c in d:
            for k in idx.get(c, ()):
                hit[k] += 1
        for k in hit:
            if pairs[k][1] in d:
                want[k] += 1
    return want


def main(argv):
    print("loading frozen population via the verifying loader ...")
    pairs = [tuple(p) for p in GA.load_population()['pairs']]
    assert len(pairs) == 1050

    unreach = set()
    for name in ('unreachable_prereq_v1.json', 'unreachable_body_v1.json'):
        doc = GA.load_derived(name)
        for p in doc['pairs']:
            unreach.add(tuple(p))
    print(f"  unreachable by construction: {len(unreach):,} pairs")

    print("profiling corpus (this is the slow part) ...")
    profiles = CD.build_profiles(list(H.cards_with_oracle()))

    variants = json.load(open(EVAL_PATH, encoding='utf-8'))
    by_pair = {}
    for v in variants:
        c = v.get('cards') or []
        if len(c) == 2:
            by_pair[(c[0], c[1])] = v
            by_pair[(c[1], c[0])] = v

    print("detecting on all 1,050 ...")
    caught_in, caught_named, missed = [], [], []
    caught_total = 0
    for a, b in pairs:
        if a not in profiles or b not in profiles:
            missed.append((a, b))
            continue
        edges = CD.detect([profiles[a], profiles[b]])['edges']
        if edges:
            caught_total += 1
            _, excl = strata_of(edges)
            if excl in P10_UNION:
                caught_in.append((a, b))
            if excl in P10_NAMED_ONLY:
                caught_named.append((a, b))
        else:
            missed.append((a, b))

    reach = [p for p in missed if p not in unreach]
    mapped, mapped_named = [], []
    for p in reach:
        v = by_pair.get(p) or by_pair.get((p[1], p[0]))
        land = landing_strata(v.get('produces') if v else None)
        if land & P10_UNION:
            mapped.append(p)
        if land & P10_NAMED_ONLY:
            mapped_named.append(p)

    print(f"  caught {caught_total:,} of 1,050; "
          f"{len(caught_in):,} land in the [P-10] union")
    print(f"  missed {len(missed):,}; {len(reach):,} reachable; "
          f"{len(mapped):,} MAP into the union (lower bound -- see docstring)")

    print("building the [P-1]/[P-2] split and pair co-occurrence ...")
    train, hold = load_split()
    print(f"  {len(train):,} training / {len(hold):,} holdout decks")

    lo_pairs = sorted(set(caught_in) | set(mapped))
    hi_pairs = sorted(set(caught_in) | set(reach))
    named_lo = sorted(set(caught_named) | set(mapped_named))
    universe = sorted(set(lo_pairs) | set(hi_pairs) | set(named_lo))
    tr = pair_counts(universe, train)
    ho = pair_counts(universe, hold)
    pos = {p: i for i, p in enumerate(universe)}

    def tally(sel, thresh):
        keep = [p for p in sel if tr[pos[p]] < thresh]
        items = sum(ho[pos[p]] for p in keep)
        # CLUSTERS, not pairs. A pair contributes no observation at all unless
        # it appears in at least one HOLDOUT deck, and many certified pairs are
        # rare enough that they appear in none. n_items came out BELOW n_pairs
        # on the first run, which is only possible because of this -- the
        # original n_pairs <= n_eff <= n_items bound was simply wrong.
        clusters = sum(1 for p in keep if ho[pos[p]] > 0)
        return {'pairs': len(keep), 'clusters': clusters, 'items': items,
                'pairs_absent_from_holdout': len(keep) - clusters,
                'dropped_by_P15': len(sel) - len(keep)}

    rows = {}
    for thresh in (P15_PRIMARY, P15_FRAGILITY):
        rows[thresh] = {
            'landing_lower': tally(lo_pairs, thresh),
            'landing_upper': tally(hi_pairs, thresh),
            'named_only_lower': tally(named_lo, thresh),
        }

    def verdict(r):
        """n_eff = n_items/DEFF is bounded by clusters (ICC=1) and items (ICC=0)."""
        if r['items'] < N_MIN_LB:
            return 'NEGATIVE'
        if r['clusters'] >= N_MIN_LB:
            return 'INCONCLUSIVE'
        return 'INDETERMINATE -- straddles the bar, needs the ICC'

    print(f"\n{'='*78}\nGATE 6 -- SECTION 3 ELIGIBILITY\n{'='*78}")
    print(f"\nbar: n_min^LB = ceil(z^2/delta_min) = ceil({Z2:.6f}/{DELTA_MIN}) "
          f"= {N_MIN_LB}   (valid for EVERY p0)")
    print("stage 1 decides NEGATIVE only; >= the bar is INCONCLUSIVE, not LIVE.\n")
    for thresh in (P15_PRIMARY, P15_FRAGILITY):
        print(f"  --- [P-15] c*_applied = {thresh} "
              f"{'(PRIMARY)' if thresh == P15_PRIMARY else '(fragility row)'}")
        for key, lab in (('landing_lower', 'union, landing LOWER'),
                         ('landing_upper', 'union, landing UPPER'),
                         ('named_only_lower', 'named-only (retrofit guard)')):
            r = rows[thresh][key]
            print(f"    {lab:<30s} pairs {r['pairs']:>5,}  clusters "
                  f"{r['clusters']:>5,}  items {r['items']:>6,}  "
                  f"absent {r['pairs_absent_from_holdout']:>4,}  -> "
                  f"{verdict(r)}")
        print()

    prim = rows[P15_PRIMARY]['landing_lower']
    M_lo, M_hi = prim['clusters'], prim['items']
    dstar_lo = Z2 / M_hi if M_hi else float('inf')
    dstar_hi = Z2 / M_lo if M_lo else float('inf')
    print(f"  delta*_floor = z^2 / max-achievable, the delta at which the floor "
          f"equals the ceiling:")
    print(f"    at the ITEM end  (M={M_hi:,}): delta* = {dstar_lo:.4f}")
    print(f"    at the CLUSTER end  (M={M_lo:,}): delta* = {dstar_hi:.4f}")
    print(f"    [P-6] delta_min = {DELTA_MIN}   signed distance to the pair-end "
          f"delta*: {DELTA_MIN - dstar_hi:+.4f}")
    print(f"    [P-14] range {P14_RANGE} "
          f"{'CONTAINS' if P14_RANGE[0] <= dstar_hi <= P14_RANGE[1] else 'excludes'}"
          f" the cluster-end delta* -> "
          f"{'FRAGILE' if P14_RANGE[0] <= dstar_hi <= P14_RANGE[1] else 'not fragile on this channel'}")

    out = {
        'frozen_inputs': {'section1_commit': 'eb30189',
                          'section2_commit': '80571c0',
                          'delta_min': DELTA_MIN, 'z2': Z2,
                          'n_min_lower_bound': N_MIN_LB,
                          'P14_range': list(P14_RANGE)},
        'detector': {'caught_of_1050': caught_total,
                     'caught_in_P10_union': len(caught_in),
                     'missed': len(missed), 'reachable_misses': len(reach),
                     'reachable_mapped_into_union': len(mapped)},
        'corpus': {'train_decks': len(train), 'holdout_decks': len(hold)},
        'rows': {str(k): v for k, v in rows.items()},
        'delta_star_floor': {'item_end': dstar_lo, 'pair_end': dstar_hi},
        'stage1_verdict': verdict(prim),
        'caveats': [
            'n_eff is bounded by n_pairs (ICC=1) and n_items (ICC=0); the '
            'evaluation run that would give the ICC does not exist.',
            'PRODUCES_MAP cannot emit 6 of [P-10]\'s 14 members, so the '
            'misses component is a LOWER bound -- the anti-conservative '
            'direction for a negative.',
        ],
    }
    GA.publish_derived('gate6_eligibility_v1.json',
                       [list(p) for p in lo_pairs],
                       'Certified pairs whose caught edges land in the [P-10] '
                       'union, or whose reachable-miss produces-landing maps '
                       'into it; [P-15] filter applied at report time.',
                       payload_key='pairs', **out)
    print("\nwrote gate6_eligibility_v1.json (via the verifying publisher)")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
