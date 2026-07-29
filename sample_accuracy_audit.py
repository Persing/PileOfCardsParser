"""
Phase 5: the trustworthiness number.

WHAT THIS ANSWERS, AND WHY NOTHING ELSE IN THE HARNESS CAN
------------------------------------------------------------
A1-A6 and B1-B3 check structure and invariance, never correctness.
corpus_review_queue (Tier C) samples by FREQUENCY, so it converges fastest on
the head and is structurally blind to how much of the corpus that head
actually covers. validate_corpus_llmoracle (Tier D) reports a DISAGREEMENT
rate against a second, imperfect encoder -- useful for finding defects, but
disagreement is not error: agreement between two independently-wrong systems
looks identical to agreement between two correct ones.

None of those three can answer "what fraction of the corpus can we actually
trust?" Only a sample drawn WITHOUT reference to frequency, output shape, or
a second model's opinion can do that, because it is the only draw whose
selection probability does not correlate with the thing being measured.

THIS TOOL MUST NOT BE GRADED BY llm_oracle
-------------------------------------------
The whole point is a measurement independent of Tier D's local model. Using
that same model to grade this sample would make the accuracy number a
restatement of the oracle's own agreement rate -- exactly the number Tier D
already produces, dressed up as something new. Grading here is deliberately
a SEPARATE, pluggable step: emit a JSONL queue, grade it by hand, by Claude,
or by any other means that is NOT the local Tier-D oracle, then feed the
graded file back to `estimate()`.

WHY THE OMISSION PROBE, NOT JUST "IS THIS RIGHT"
--------------------------------------------------
`confidence: RULE` on this pipeline means "some tag or value was extracted",
never "everything that should have been extracted, was". A6 exists because
that gap is real and was previously invisible (1,962 eventless TRIGGER
clauses, found only once someone asked "what SHOULD be here that isn't").
Grading "is what's there correct" cannot catch a missing field; only asking
"here are the 21 legal tag keys -- which apply and are missing" can. So every
graded clause carries that probe explicitly, not as an afterthought.

WHY THREE WEIGHTINGS
--------------------
At 3.44 clauses/card, a 97% per-clause rate is roughly a 90% per-card rate
(0.97^3.44), and the corpus review queue's own review-unit framing shows
per-instance and per-unit numbers can differ by 2x. The consumer downstream
is an embedding system that sees whole CARDS, so per-card is the number that
matters most, but reporting only one hides how much the others disagree.

Run:
  python sample_accuracy_audit.py --emit sample.jsonl --n 400
  # ... grade sample.jsonl: fill in each record's "grade" block ...
  python sample_accuracy_audit.py --score sample.jsonl
"""
import argparse
import json
import math
import random
import sys
from collections import Counter, defaultdict

import corpus_harness as H
import clause_vocabulary as V

DEFAULT_N = 400
ALL_TAG_KEYS = sorted(V.KNOWN_TAG_KEYS)


def _safe(s):
    enc = getattr(sys.stdout, 'encoding', None) or 'utf-8'
    return str(s).encode(enc, errors='replace').decode(enc)


# ══════════════════════════════════════════════════════════ 1. sampling

def draw_sample(n=DEFAULT_N, seed=20260728):
    """Uniform over CLAUSE INSTANCES, not review units and not cards. This is
    the one draw in the whole harness that must NOT be stratified by
    anything -- frequency, output shape, or card popularity all correlate
    with what's being measured, and correlating the sample with the
    measurement is exactly what would make the estimate biased.

    A single pass collects every clause with its owning card, then
    random.sample draws n without replacement. Memory cost is one tuple per
    clause (~101.7k), trivial.
    """
    pool = []
    for card, clauses in H.iter_pipeline_output():
        for i, cl in enumerate(clauses):
            pool.append((card['name'], i, cl))
    rng = random.Random(seed)
    return rng.sample(pool, min(n, len(pool))), len(pool)


def to_record(card_name, idx, cl):
    """One self-contained grading unit. A grader should not need the corpus
    open to answer -- same discipline as corpus_review_queue.record."""
    tags = {k: v for k, v in cl.get('tags', {}).items() if not k.startswith('_')}
    return {
        'card': card_name,
        'clause_index': idx,
        'clause_text': cl['text_span'],
        'clause_type': cl.get('type'),
        'confidence': cl.get('confidence'),
        'pipeline_tags': tags,
        'pipeline_values': [{k: v for k, v in val.items() if v is not None}
                            for val in cl.get('values', [])],
        'omission_probe': {
            'all_legal_tag_keys': ALL_TAG_KEYS,
            'instruction': "Which of these 21 keys SHOULD apply to this "
                           "clause but are missing from pipeline_tags above? "
                           "List only the ones that genuinely apply.",
        },
        # The grader fills this in. Left as an explicit schema (not just an
        # empty dict) so a partially-graded file is self-documenting about
        # what's still missing.
        'grade': {
            'type_correct': None,          # true | false | null (ungraded)
            'tags_correct': None,          # true | false -- ALL present tags right
            'wrong_tags': [],              # keys present but wrong, if not all correct
            'omitted_tags': [],            # keys that SHOULD be present, per the probe
            'values_correct': None,        # true | false
            'overall_correct': None,       # true | false -- type AND tags AND values,
                                            # with no omission
            'notes': '',
        },
    }


def emit(path, n, seed):
    sample, pool_size = draw_sample(n, seed)
    with open(path, 'w', encoding='utf-8') as f:
        for card_name, idx, cl in sample:
            f.write(json.dumps(to_record(card_name, idx, cl),
                               ensure_ascii=False) + '\n')
    print(f"drew {len(sample)} clauses uniformly at random from "
          f"{pool_size:,} total")
    print(f"wrote {path}")
    print(f"\nGrade each record's 'grade' block, then run:")
    print(f"  python sample_accuracy_audit.py --score {path}")
    print(f"\nDo NOT grade with the Tier-D local oracle (llm_oracle.py) -- "
          f"see module docstring: that would make this number a restatement "
          f"of the oracle's own agreement rate, not an independent measurement.")


# ══════════════════════════════════════════════════════════ 2. estimation

def _wilson_interval(k, n, z=1.96):
    """Wilson score interval -- better-behaved than the normal approximation
    at the sample sizes and proportions this tool actually sees (n~400,
    proportions that can sit near 0 or 1 for some sub-slices)."""
    if n == 0:
        return (0.0, 0.0, 1.0)
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = (z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / denom
    return (p, max(0.0, centre - half), min(1.0, centre + half))


def _record_ok(rec):
    """A record counts as correct only if it was actually graded AND every
    sub-judgment passed. A None (ungraded) field must never silently count
    as pass -- that would inflate the estimate by however much grading is
    incomplete."""
    g = rec['grade']
    if g.get('overall_correct') is not None:
        return bool(g['overall_correct'])
    fields = (g.get('type_correct'), g.get('tags_correct'), g.get('values_correct'))
    if any(v is None for v in fields):
        return None                       # ungraded -- excluded, not failed
    ok = all(fields) and not g.get('omitted_tags')
    return ok


def estimate(path):
    recs = [json.loads(l) for l in open(path, encoding='utf-8') if l.strip()]
    graded = [(r, _record_ok(r)) for r in recs]
    ungraded_n = sum(1 for _, ok in graded if ok is None)
    scored = [(r, ok) for r, ok in graded if ok is not None]

    H.section(f"PHASE 5 -- random-sample accuracy ({len(recs)} drawn, "
              f"{len(scored)} graded, {ungraded_n} pending)")
    if not scored:
        print("  nothing graded yet -- fill in 'grade' blocks and re-run.")
        return 1

    # --- per-clause (headline)
    k = sum(1 for _, ok in scored if ok)
    n = len(scored)
    p, lo, hi = _wilson_interval(k, n)
    print(f"\n  PER-CLAUSE   : {k}/{n} correct  =  {100 * p:.1f}%  "
          f"(95% CI [{100 * lo:.1f}%, {100 * hi:.1f}%])")

    # --- per-review-unit (tail-weighted): normalize clause text so repeats
    # of the same template count once, matching corpus_review_queue's own
    # "review units, not instances" framing.
    from corpus_review_queue import normalize_text
    by_unit = defaultdict(list)
    for r, ok in scored:
        by_unit[normalize_text(r['clause_text'])].append(ok)
    unit_k = sum(1 for oks in by_unit.values() if all(oks))
    unit_n = len(by_unit)
    up, ulo, uhi = _wilson_interval(unit_k, unit_n)
    print(f"  PER-UNIT     : {unit_k}/{unit_n} correct  =  {100 * up:.1f}%  "
          f"(95% CI [{100 * ulo:.1f}%, {100 * uhi:.1f}%])")

    # --- per-card: the number the embedding consumer actually sees. A card
    # counts as correct only if EVERY graded clause sampled from it did --
    # one wrong clause taints the card, which is the honest standard since a
    # downstream consumer reads the whole card, not one clause in isolation.
    by_card = defaultdict(list)
    for r, ok in scored:
        by_card[r['card']].append(ok)
    card_k = sum(1 for oks in by_card.values() if all(oks))
    card_n = len(by_card)
    cp, clo, chi = _wilson_interval(card_k, card_n)
    print(f"  PER-CARD     : {card_k}/{card_n} correct  =  {100 * cp:.1f}%  "
          f"(95% CI [{100 * clo:.1f}%, {100 * chi:.1f}%])")
    multi = sum(1 for oks in by_card.values() if len(oks) > 1)
    print(f"    ({multi} of {card_n} cards had >1 clause sampled -- this is "
          f"the number consumers actually experience)")

    # --- confidence reliability: does `confidence: RULE` (this pipeline's
    # OWN "some tag or value was extracted" signal, per this file's module
    # docstring) actually track ground-truth correctness, or does it just
    # mean "something -- possibly wrong -- was extracted"? UNCLASSIFIED is
    # the pipeline saying "nothing learned", so a well-calibrated signal
    # should show UNCLASSIFIED accuracy near 100% (an empty/no-op clause is
    # trivially "correct" at emitting nothing) and RULE accuracy close to
    # the headline number; a RULE accuracy far below headline, or close to
    # UNCLASSIFIED's, would mean the badge doesn't discriminate.
    by_conf = defaultdict(list)
    for r, ok in scored:
        by_conf[r.get('confidence')].append(ok)
    if len(by_conf) > 1:
        H.section("CONFIDENCE RELIABILITY (does RULE vs UNCLASSIFIED track correctness?)")
        for conf_val, oks in sorted(by_conf.items(), key=lambda kv: -len(kv[1])):
            ck = sum(1 for ok in oks if ok)
            cn = len(oks)
            ccp, cclo, cchi = _wilson_interval(ck, cn)
            print(f"  {conf_val or '(none)':<14} {ck}/{cn} correct  =  {100 * ccp:.1f}%  "
                  f"(95% CI [{100 * cclo:.1f}%, {100 * cchi:.1f}%])")

    # --- failure breakdown, so a low number is actionable
    fail_kinds = Counter()
    for r, ok in scored:
        if ok:
            continue
        g = r['grade']
        if g.get('type_correct') is False:
            fail_kinds['type'] += 1
        if g.get('tags_correct') is False:
            fail_kinds['tag_value'] += 1
        if g.get('omitted_tags'):
            fail_kinds['omission'] += 1
        if g.get('values_correct') is False:
            fail_kinds['values'] += 1
        if not any([g.get('type_correct') is False, g.get('tags_correct') is False,
                   g.get('omitted_tags'), g.get('values_correct') is False]):
            fail_kinds['unspecified'] += 1
    if fail_kinds:
        H.section("FAILURE BREAKDOWN (a clause can fail more than one way)")
        for k_, v in fail_kinds.most_common():
            print(f"  {k_:<14} {v}")

    if ungraded_n:
        print(f"\n  {ungraded_n} records still ungraded -- excluded from "
              f"the estimate above, not counted as correct.")
    return 0


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('--emit')
    ap.add_argument('--score')
    ap.add_argument('--n', type=int, default=DEFAULT_N)
    ap.add_argument('--seed', type=int, default=20260728)
    args = ap.parse_args(argv)

    if args.emit:
        emit(args.emit, args.n, args.seed)
        return 0
    if args.score:
        return estimate(args.score)
    ap.error("pass --emit <path> to draw a sample, or --score <path> to "
             "estimate from a graded one")


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
