"""The number this whole slice exists to produce.

Two measurements, and the SECOND is the go/no-go:

  RECALL  of slice-eligible Commander Spellbook variants, what fraction does
          the detector recover? The easy half.

  FALSE-POSITIVE RATE on RANDOM same-size card tuples drawn from the same
          corpus. A detector that finds every real chain plus a thousand
          spurious ones is not an explanation engine.

Kill criteria, stated BEFORE running per the brief's section 8, because this
project's documented failure mode is that "every round produced an
over-optimistic verdict that the next round corrected":

  * FP within a small factor of the true-positive rate  -> the detector is
    not discriminating; the representation needs rework before any further
    vocabulary investment.
  * recall high AND FP low                             -> extend the
    vocabulary to the deferred events and re-measure.
  * recall low AND FP low                              -> the lattice is too
    narrow rather than wrong; check T1 first.

Both criteria from chain_detector are reported separately (LINKED = one
edge, CYCLE = the loop closes) because collapsing them would let a big
LINKED recall stand in for combo detection while the FP came from single
edges.

Run:  python eval_chain_detector.py [--sample N] [--seed N]
"""
import json
import random
import sys
from collections import Counter

import corpus_harness as H
from chain_detector import build_profiles, detect

EVAL_PATH = 'spellbook_eval_set.json'

#: A variant is SLICE-ELIGIBLE when everything it claims to produce is
#: expressible in this slice's event vocabulary. Anything mentioning mana,
#: untap, storm, counters, draw-engines etc. is out of scope by section 6 and
#: counting it would understate recall for work deliberately not done.
SLICE_NOUNS = ('sacrifice', 'death', 'dies', 'ltb', 'leaves the battlefield',
               'lifegain', 'life gain', 'lifeloss', 'life loss', 'drain',
               'token', 'etb', 'enters')


def slice_eligible(produces):
    if not produces:
        return False
    return all(any(n in p.lower() for n in SLICE_NOUNS) for p in produces)


def main(argv):
    sample_n = 4000
    seed = 20260801
    for i, a in enumerate(argv):
        if a == '--sample':
            sample_n = int(argv[i + 1])
        if a == '--seed':
            seed = int(argv[i + 1])

    with open(EVAL_PATH, encoding='utf-8') as f:
        variants = json.load(f)
    eligible = [v for v in variants if slice_eligible(v.get('produces'))]

    print(f"eval set: {len(variants):,} variants; slice-eligible: {len(eligible):,} "
          f"({100*len(eligible)/len(variants):.1f}%)")

    rng = random.Random(seed)
    if sample_n and len(eligible) > sample_n:
        eligible = rng.sample(eligible, sample_n)
        print(f"sampled {sample_n:,} of them (seed {seed})")

    print("profiling corpus (once) ...")
    corpus = list(H.cards_with_oracle())
    profiles = build_profiles(corpus)
    print(f"profiled {len(profiles):,} cards")

    # ── recall ───────────────────────────────────────────────────────────
    linked = cycle = 0
    missing = 0
    size_hist = Counter()
    pumped_hist = Counter()
    for v in eligible:
        names = v['cards']
        try:
            ps = [profiles[n] for n in names]
        except KeyError:
            missing += 1
            continue
        r = detect(ps)
        size_hist[len(names)] += 1
        if r['linked']:
            linked += 1
        if r['cycle']:
            cycle += 1
            for e in r['pumped']:
                pumped_hist[e] += 1
    n = sum(size_hist.values())
    print(f"\n--- RECALL over {n:,} slice-eligible variants "
          f"({missing} skipped: card absent from local corpus) ---")
    print(f"  LINKED (>=1 producer->consumer edge): {linked:6,}  {100*linked/max(n,1):5.1f}%")
    print(f"  CYCLE  (the loop closes):             {cycle:6,}  {100*cycle/max(n,1):5.1f}%")
    if pumped_hist:
        print("  pumped events on detected cycles:")
        for e, c in pumped_hist.most_common(8):
            print(f"     {c:6,}  {e}")

    # ── false positives on random tuples ─────────────────────────────────
    # Matched to the eval's own size distribution, so the comparison is
    # like-for-like rather than a 2-card control against 3-card positives.
    print(f"\n--- FALSE POSITIVES on random tuples (same size distribution) ---")
    pool = list(profiles.values())
    fp_linked = fp_cycle = 0
    trials = 0
    for size, count in sorted(size_hist.items()):
        for _ in range(count):
            r = detect(rng.sample(pool, size))
            trials += 1
            if r['linked']:
                fp_linked += 1
            if r['cycle']:
                fp_cycle += 1
    print(f"  trials: {trials:,} (sizes {dict(sorted(size_hist.items()))})")
    print(f"  LINKED: {fp_linked:6,}  {100*fp_linked/max(trials,1):5.1f}%")
    print(f"  CYCLE:  {fp_cycle:6,}  {100*fp_cycle/max(trials,1):5.1f}%")

    # ── verdict against the pre-registered rule ──────────────────────────
    tp_l, fp_l = linked/max(n,1), fp_linked/max(trials,1)
    tp_c, fp_c = cycle/max(n,1), fp_cycle/max(trials,1)
    print("\n--- SCORED AGAINST THE PRE-REGISTERED RULE ---")
    for label, tp, fp in (('LINKED', tp_l, fp_l), ('CYCLE', tp_c, fp_c)):
        ratio = (fp / tp) if tp else float('inf')
        print(f"  {label:6s} TP={100*tp:5.1f}%  FP={100*fp:5.1f}%  FP/TP={ratio:6.2f}")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
