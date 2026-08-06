"""ARM-3-LITE -- the frozen detector adjacency over the [P-16] pool.

Run under the CPU interpreter, ONCE:

    python level2_arm3_adjacency.py

WHY THIS IS AN ARTIFACT AND NOT A HELPER FUNCTION. `gates_registration_v1.md`
§1: any script computing gate arithmetic MUST load the artifact; re-deriving
from the recipe is not permitted. The adjacency is exactly the kind of
expensive-LOOKING input that invites a shortcut -- 5.1 million pairs sounds
like something you would rather recompute inline than store. It is not
expensive: 16s of profiling plus ~30s of detection, measured. There is no
excuse, and the cheapness is the point -- an input this cheap to rebuild is
the one most likely to be rebuilt slightly differently the second time.

Published through `gate_artifacts.publish_derived`, loaded thereafter through
`gate_artifacts.load_derived`. THE LOADER IS THE VERIFIER.

WHAT IS REGISTERED AND WHERE (nothing below is chosen in this file):

  A33    the residual's form, and the three edge kinds it takes
  A33.1  the artifact stores the DIRECTED relation -- symmetrization is the
         WRAPPER's registered reading, kept separable so it stays auditable
  A33.1  A_k is BINARY: (src, dst, kind) triples are DEDUPED, because detect()
         emits one Edge per satisfied route and multiplicity is a property of
         the detector's event vocabulary, not of interaction strength
  A33    pool cards without a detector profile contribute exactly 0, and their
         count is DISCLOSED -- a scoreability gap of F1's class

NAMES, NOT ROW INDICES. Row indices come from `build_index`, which is derived
from the split and the pool; names are self-describing and immune to index
drift. An artifact keyed on a derived quantity is an artifact that silently
means something else the day its derivation changes.

Run:  python level2_arm3_adjacency.py
"""
import itertools
import os
import sys
import time

import gate_artifacts as GA
import chain_detector as CD
from chain_detector import H, EDGE_EVENT, EDGE_RESOURCE, EDGE_ENABLE
from pilot_harness import load_split_full, build_pool, EXPECT_POOL

OUT = 'level2_arm3_adjacency_v1.json'

#: Asserted, never inferred. The handoff measured these before this script
#: existed; a run that disagrees has changed an input and must stop.
EXPECT_CARDS = 29601
EXPECT_PROFILED = 3207
EXPECT_UNPROFILED = 149
EXPECT_PAIRS = 5140821

KINDS = (EDGE_EVENT, EDGE_RESOURCE, EDGE_ENABLE)


def main(argv):
    t_all = time.time()

    cards = list(H.cards_with_oracle())
    print(f'corpus: {len(cards):,} cards with oracle text')
    if len(cards) != EXPECT_CARDS:
        raise GA.ArtifactMismatch(
            f'corpus is {len(cards):,} cards, not {EXPECT_CARDS:,}. The '
            f'adjacency would be built over a different world than the one '
            f'the registration was written against. Establish which side is '
            f'wrong before computing anything.')

    t0 = time.time()
    profiles = CD.build_profiles(cards)
    print(f'build_profiles: {len(profiles):,} profiles ({time.time()-t0:.1f}s)')

    train, _hold = load_split_full()
    pool = build_pool(train)
    if len(pool) != EXPECT_POOL:
        raise GA.ArtifactMismatch(f'pool {len(pool)} != {EXPECT_POOL}')

    have = [n for n in pool if n in profiles]
    missing = [n for n in pool if n not in profiles]
    print(f'[P-16] pool: {len(pool):,}  profiled {len(have):,}  '
          f'unprofiled {len(missing):,}')
    if (len(have), len(missing)) != (EXPECT_PROFILED, EXPECT_UNPROFILED):
        raise GA.ArtifactMismatch(
            f'profile coverage is {len(have)}/{len(missing)}, not '
            f'{EXPECT_PROFILED}/{EXPECT_UNPROFILED}')

    n_pairs = len(have) * (len(have) - 1) // 2
    if n_pairs != EXPECT_PAIRS:
        raise GA.ArtifactMismatch(f'{n_pairs:,} pairs != {EXPECT_PAIRS:,}')
    print(f'examining {n_pairs:,} unordered profiled-pool pairs ...', flush=True)

    # A33.1: DEDUPED (src, dst, kind) triples. detect() returns edges in BOTH
    # directions from one call on an unordered pair, so one call per unordered
    # pair yields the full directed relation.
    triples = set()
    edge_bearing = 0
    raw_edges = 0
    t0 = time.time()
    for i, (a, b) in enumerate(itertools.combinations(have, 2), 1):
        es = CD.detect([profiles[a], profiles[b]])['edges']
        if es:
            edge_bearing += 1
            raw_edges += len(es)
            for e in es:
                triples.add((e.src, e.dst, e.kind))
        if i % 500_000 == 0:
            print(f'  {i:,}/{n_pairs:,}  ({time.time()-t0:.0f}s)', flush=True)
    dt = time.time() - t0
    print(f'  done in {dt:.0f}s ({dt/n_pairs*1e3:.4f} ms/pair)')

    payload = sorted(triples)
    kind_counts = {k: sum(1 for t in payload if t[2] == k) for k in KINDS}
    undirected = {(min(s, d), max(s, d), k) for s, d, k in payload}
    print(f'\nraw edges          {raw_edges:,}')
    print(f'deduped triples    {len(payload):,}  (A33.1: binary, not counted)')
    print(f'edge-bearing pairs {edge_bearing:,} of {n_pairs:,} '
          f'({edge_bearing/n_pairs*100:.2f}%)')
    print(f'per kind           {kind_counts}')
    print(f'after A33.1 symmetric closure: {len(undirected):,} '
          f'(card, card, kind) relations')

    sha = GA.publish_derived(
        OUT, payload,
        'Arm-3-lite\'s frozen detector adjacency (Amendment 12, A33/A33.1). '
        'DIRECTED (src, dst, kind) triples over every unordered pair of the '
        '3,207 [P-16] pool cards carrying a chain_detector profile. DEDUPED '
        'per A33.1 -- A_k is binary presence, not edge multiplicity. The '
        'SYMMETRIC CLOSURE is the wrapper\'s registered reading of this '
        'artifact, applied at load time and kept separable from it so a '
        'future six-relation design need not rebuild. The 149 pool cards '
        'without a profile contribute exactly 0 and are listed here: that is '
        'a scoreability gap of F1\'s class, disclosed rather than absorbed.',
        payload_key='edges',
        n_corpus_cards=len(cards),
        n_pool=len(pool), n_profiled=len(have), n_unprofiled=len(missing),
        unprofiled_pool_cards=missing,
        n_pairs_examined=n_pairs,
        n_edge_bearing_pairs=edge_bearing,
        raw_edges_before_dedup=raw_edges,
        edge_kind_counts=kind_counts,
        n_undirected_relations=len(undirected),
        edge_kinds=list(KINDS),
        detect_ms_per_pair=dt / n_pairs * 1e3)

    size = os.path.getsize(OUT)
    print(f'\nwrote {OUT}  sha256 {sha[:16]}...  {size/1e6:.1f} MB')
    print(f'total {time.time()-t_all:.0f}s')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
