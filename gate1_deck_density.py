"""GATE 1 -- is there enough interaction structure INSIDE a real deck?

From `subgoal-interaction-signal.md` section 6. The question is whether the
detector finds enough edges *within* one decklist for the adjacency to be
structure rather than decoration. Two criteria, frozen before measurement:

    1. degree coverage >= 40%   (nonland cards with degree >= 1)
    2. median intra-deck edges >= 15

Criterion 1 matters more: a graph where 90% of nodes are isolated is a set
with a few decorations, and a GNN cannot beat a set transformer on it.

DENOMINATOR DISCIPLINE, which section 6 says has already cost three passes.
The detector covers the sacrifice/death/LTB family only, so the gate is scored
on decks in that family and every other archetype is reported as descriptive.
Family membership is taken from USER TAGS first -- those are written by deck
authors and are independent of the detector, so they cannot be circular. A
mechanical definition (the deck holds a sacrifice outlet and a death payoff)
is reported beside it as the larger sample, and it IS partly circular: a deck
qualifies because the detector already sees the pieces.

WHERE THE DECKS CAME FROM. The doc names `killtest/decks/` (snek, staxtron,
suffering); that path does not exist in this repo, in any worktree, or in
MagicSpike. The real corpus is MagicSpike's Archidekt census -- 4,982 decks
with plain-name card lists, of which 1,208 carry user tags.

UNRESOLVED CARDS ARE DROPPED FROM THE DENOMINATOR, never counted as degree-0.
Name resolution against the CDL corpus is ~95%, and the misses are mostly MDFC
lands and reserved-list duals. Scoring them as isolated nodes would deflate
coverage for a bookkeeping reason -- which is the exact denominator error the
doc warns about.

Run:  python gate1_deck_density.py [--min-resolution 0.85] [--census]
"""
import collections
import gzip
import json
import os
import statistics
import sys

import corpus_harness as H
import chain_detector as CD
from clause_pipeline import process_card
from trigger_scope import subject_scope, SELF

#: Frozen before any measurement -- section 8's threshold honesty. Do not
#: tune these to the result.
MIN_DEGREE_COVERAGE = 0.40
MIN_MEDIAN_EDGES = 15

FAMILY_TAGS = {'aristocrats', 'sacrifice'}


def _repo_root():
    d = os.path.dirname(os.path.abspath(__file__))
    while d != os.path.dirname(d):
        if os.path.isdir(os.path.join(d, 'project_to_use_for_cached_data')):
            return d
        d = os.path.dirname(d)
    raise SystemExit("could not locate project_to_use_for_cached_data/ above "
                     f"{os.path.dirname(os.path.abspath(__file__))}")


ROOT = _repo_root()
CENSUS = os.path.join(ROOT, 'project_to_use_for_cached_data', 'MagicSpike',
                      'archidekt_census_popular.jsonl')
ORACLE = os.path.join(ROOT, 'project_to_use_for_cached_data', 'MagicSpike',
                      'artifacts', 'scryfall_oracle_cards.jsonl.gz')


def load_type_lines():
    """name -> type_line, from Scryfall's own dump.

    Preferred over the CDL corpus's `types` because it covers cards the corpus
    lacks and because MDFC names arrive in `A // B` form here too.
    """
    out = {}
    with gzip.open(ORACLE, 'rt', encoding='utf-8') as f:
        for line in f:
            c = json.loads(line)
            n, t = c.get('name'), c.get('type_line', '')
            if not n:
                continue
            out.setdefault(n, t)
            if '//' in n:
                out.setdefault(n.split('//')[0].strip(), t)
    return out


def opponent_scoped_events(corpus):
    """(card, event) pairs whose ONLY trigger is opponent-controller scoped.

    Diagnostic only -- not wired into the detector. Massacre Wurm reads
    `Whenever a creature an opponent controls dies`, so an edge from YOUR
    sacrifice outlet is wrong for a second reason the subject-scope fix does
    not address. This reports how much that axis is worth before anyone builds
    it.
    """
    out = collections.defaultdict(set)
    yours = collections.defaultdict(set)
    for card in corpus:
        name = card['name']
        for cl in process_card(card['oracle_text'], is_spell=H.is_spell(card),
                               card_name=name):
            if cl.get('type') != 'TRIGGER':
                continue
            evs = CD._events(cl.get('tags', {}).get('event'))
            if not evs:
                continue
            span = cl.get('text_span', '')
            low = span.lower()
            opp = ('an opponent controls' in low or 'opponents control' in low
                   or 'each opponent' in low)
            (out if opp else yours)[name].update(evs)
    return {n: evs - yours.get(n, set()) for n, evs in out.items()}


def deck_stats(profiles, names):
    r = CD.detect(profiles)
    edges = r['edges']
    deg = collections.Counter()
    for e in edges:
        deg[e.src] += 1
        deg[e.dst] += 1
    n = len(names)
    degrees = sorted(deg[x] for x in names)
    covered = sum(1 for x in names if deg[x])
    top = {x for x, _ in deg.most_common(10)}
    return {
        'n': n,
        'edges': len(edges),
        'kinds': collections.Counter(e.kind for e in edges),
        'coverage': covered / n if n else 0.0,
        'degrees': degrees,
        'density': len(edges) / (n * (n - 1)) if n > 1 else 0.0,
        'hub_share': (sum(1 for e in edges if e.src in top or e.dst in top)
                      / len(edges)) if edges else 0.0,
        'interceptors': any(p.interceptors for p in profiles),
        'locked': any(p.counter_lock for p in profiles),
        'edge_list': edges,
    }


def summarise(label, rows, gate=False):
    if not rows:
        print(f"  {label:<22s}  (no decks)")
        return None
    cov = statistics.median(r['coverage'] for r in rows)
    med_edges = statistics.median(r['edges'] for r in rows)
    dens = statistics.median(r['density'] for r in rows)
    hub = statistics.median(r['hub_share'] for r in rows)
    med_deg = statistics.median(
        statistics.median(r['degrees']) if r['degrees'] else 0 for r in rows)
    pass_cov = sum(1 for r in rows if r['coverage'] >= MIN_DEGREE_COVERAGE)
    print(f"  {label:<22s} n={len(rows):4d}  cov={100*cov:5.1f}%  "
          f"edges={med_edges:6.0f}  med-deg={med_deg:5.1f}  "
          f"density={dens:5.3f}  hub10={100*hub:4.0f}%  "
          f"decks>=40%cov={100*pass_cov/len(rows):4.0f}%")
    if gate:
        return {'coverage': cov, 'edges': med_edges,
                'pass_coverage': cov >= MIN_DEGREE_COVERAGE,
                'pass_edges': med_edges >= MIN_MEDIAN_EDGES}
    return None


def main(argv):
    min_res = 0.85
    for i, a in enumerate(argv):
        if a == '--min-resolution':
            min_res = float(argv[i + 1])
    census = '--census' in argv

    print("loading corpus and profiling once ...")
    corpus = list(H.cards_with_oracle())
    profiles = CD.build_profiles(corpus)
    types = load_type_lines()
    opp = opponent_scoped_events(corpus)
    print(f"profiled {len(profiles):,} cards; "
          f"{len(types):,} Scryfall type lines; "
          f"{len(opp):,} cards with an opponent-only trigger")

    def resolve(name):
        if name in profiles:
            return name
        front = name.split('//')[0].strip()
        return front if front in profiles else None

    def is_land(name):
        return 'Land' in types.get(name, types.get(
            name.split('//')[0].strip(), ''))

    # ── decks ────────────────────────────────────────────────────────────
    buckets = collections.defaultdict(list)
    tag_family, mech_family, all_rows = [], [], []
    n_decks = n_excluded = 0
    res_rates = []

    with open(CENSUS, encoding='utf-8') as f:
        for line in f:
            d = json.loads(line)
            listed = d.get('card_names') or []
            if not listed:
                continue
            n_decks += 1
            resolved = [resolve(x) for x in listed]
            hit = [x for x in resolved if x]
            rate = len(hit) / len(listed)
            res_rates.append(rate)
            if rate < min_res:
                n_excluded += 1
                continue
            nonland = [x for x in dict.fromkeys(hit) if not is_land(x)]
            if len(nonland) < 10:
                n_excluded += 1
                continue
            row = deck_stats([profiles[x] for x in nonland], nonland)
            row['tags'] = {t.lower() for t in (d.get('tags') or [])}
            row['deck_id'] = d.get('deck_id')
            all_rows.append(row)

            if row['tags'] & FAMILY_TAGS:
                tag_family.append(row)
            outlet = any(profiles[x].needs_fodder or 'SACRIFICE' in profiles[x].produces
                         for x in nonland)
            payoff = any('DIES' in profiles[x].consumes
                         and 'DIES' not in profiles[x].consumes_self
                         for x in nonland)
            if outlet and payoff:
                mech_family.append(row)
            for t in row['tags']:
                buckets[t].append(row)

    res_rates.sort()
    print(f"\ndecks with card lists: {n_decks:,}   scored: {len(all_rows):,}   "
          f"excluded: {n_excluded:,} (resolution < {min_res:.0%} or <10 nonland)")
    print(f"name resolution: median {100*res_rates[len(res_rates)//2]:.1f}%  "
          f"p10 {100*res_rates[len(res_rates)//10]:.1f}%")

    # ── the gate ─────────────────────────────────────────────────────────
    print(f"\n{'='*78}\nGATE 1 -- scored on the in-family denominator\n{'='*78}")
    print(f"criteria (frozen before measurement): "
          f"degree coverage >= {MIN_DEGREE_COVERAGE:.0%}, "
          f"median intra-deck edges >= {MIN_MEDIAN_EDGES}")
    print()
    headline = summarise('TAG family (headline)', tag_family, gate=True)
    mech = summarise('mechanical family', mech_family, gate=True)

    print(f"\n--- descriptive: other archetypes (NOT scored) ---")
    for tag, rows in sorted(buckets.items(),
                            key=lambda kv: -len(kv[1]))[:12]:
        if tag in FAMILY_TAGS:
            continue
        summarise(tag, rows)
    summarise('ALL scored decks', all_rows)

    # ── caveats that must travel with the number ─────────────────────────
    print(f"\n--- pooling caveat (detect() was validated on 2-4 card tuples) ---")
    nlock = sum(1 for r in all_rows if r['locked'])
    nint = sum(1 for r in all_rows if r['interceptors'])
    print(f"  decks where counter_lock pools to True: {nlock:,}/{len(all_rows):,} "
          f"({100*nlock/max(len(all_rows),1):.0f}%)")
    print(f"  decks with a GLOBAL interceptor pooled:  {nint:,}/{len(all_rows):,} "
          f"({100*nint/max(len(all_rows),1):.0f}%)")
    print("  Both are pooled across the whole argument list. At 90 cards that is"
          "\n  arguably correct board state but is untested at this scale.")

    print(f"\n--- diagnostic: controller-scope axis, NOT implemented ---")
    bad = tot = 0
    for r in (tag_family or all_rows):
        for e in r['edge_list']:
            if e.kind != CD.EDGE_EVENT:
                continue
            tot += 1
            if e.event in opp.get(e.dst, ()):
                bad += 1
    print(f"  event edges into an opponent-ONLY consumer: {bad:,}/{tot:,} "
          f"({100*bad/max(tot,1):.1f}%) in the tag family")
    print("  e.g. Massacre Wurm hears `a creature an opponent controls dies`,"
          "\n  so an edge from YOUR sacrifice outlet is wrong. Measured, not fixed.")

    if census:
        print(f"\n--- per-deck census (tag family) ---")
        for r in sorted(tag_family, key=lambda r: -r['edges']):
            print(f"  deck {r['deck_id']:>9} n={r['n']:3d} edges={r['edges']:5d} "
                  f"cov={100*r['coverage']:5.1f}% kinds={dict(r['kinds'])}")

    # ── verdict ──────────────────────────────────────────────────────────
    print(f"\n{'='*78}\nVERDICT\n{'='*78}")
    for label, res in (('TAG family (headline)', headline),
                       ('mechanical family', mech)):
        if not res:
            continue
        ok = res['pass_coverage'] and res['pass_edges']
        print(f"  {label:<22s} coverage {100*res['coverage']:5.1f}% "
              f"(>= {MIN_DEGREE_COVERAGE:.0%}? {'YES' if res['pass_coverage'] else 'NO'})   "
              f"median edges {res['edges']:.0f} "
              f"(>= {MIN_MEDIAN_EDGES}? {'YES' if res['pass_edges'] else 'NO'})   "
              f"=> {'PASS' if ok else 'FAIL'}")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
