"""
Tier C: the stratified review queue -- where the scarce judgment budget goes.

Tiers A and B are deterministic and cover 100% of the corpus, but they can
only check STRUCTURE. Whether "Whenever you cast a spell" really means
event=CAST is a semantic question, and there is no affordable way to ask it
101,696 times. This picks which clauses are worth asking about.

THE COST ARGUMENT, AND THE TRAP IN IT
--------------------------------------
Clause signatures are head-heavy: the top 50 cover ~68% of clause
INSTANCES. It is tempting to conclude "review 50 exemplars, validate 68% of
the corpus". That is wrong by roughly two orders of magnitude, and acting
on it is how a reviewer declares victory while shipping a bug that deletes
whole modes.

The signature groups the OUTPUT SHAPE, not the input. Two clauses share a
signature whenever the pipeline extracted the same shape -- including when
it extracted nothing. The top 50 signatures contain over 12,000 DISTINCT
normalized clause texts. So this tool budgets in REVIEW UNITS (distinct
texts), never instances, and prints both numbers side by side so the
difference stays visible.

STRATA, in priority order
-------------------------
1. UNCLASSIFIED -- the pipeline learned nothing about these. Densest in
   defects by far; this is where the CAST gap and the name-splitting bug
   both surfaced. Reviewing an eventless TRIGGER needs no ground truth: a
   trigger the classifier committed to and then had nothing to say about
   is prima facie wrong.
2. LOW-DIVERSITY signatures (<=3 distinct texts) -- one exemplar genuinely
   does validate the cell, because there is almost nothing else in it.
3. HIGH-DIVERSITY signatures -- sample k by DISTINCT TEXT, not by instance,
   or you draw the same clause five times.

Output is JSONL, one record per review unit, so the judgment layer is
pluggable: read it yourself, feed it to a cheap model, or hand a small
slice to a stronger one. Nothing here calls an LLM.

Run:
  python corpus_review_queue.py                     # report strata + coverage curve
  python corpus_review_queue.py --emit review.jsonl # write the queue
  python corpus_review_queue.py --emit q.jsonl --stratum unclassified --limit 300
"""
import json
import re
import sys
from collections import Counter, defaultdict

import corpus_harness as H

_NUM = re.compile(r'\b\d+\b')
_MANA = re.compile(r'\{[^}]*\}')


def normalize_text(span):
    """Collapse a clause to its TEMPLATE, so 'deals 3 damage' and 'deals 5
    damage' count as one review unit rather than two. Same spirit as
    analyze_full_pool.normalize_signature, but keeps the whole clause
    instead of the first 7 tokens -- truncating would merge genuinely
    different clauses that happen to share an opening."""
    t = _MANA.sub('{M}', span)
    t = _NUM.sub('N', t)
    return ' '.join(t.lower().split())


def collect(corpus=None):
    """One pass over the corpus -> everything the strata need."""
    units = defaultdict(lambda: {'count': 0, 'cards': set(), 'example': None})
    sig_texts = defaultdict(set)
    stats = Counter()

    for card, clauses in H.iter_pipeline_output(corpus):
        for cl in clauses:
            sig = H.clause_signature(cl)
            norm = normalize_text(cl['text_span'])
            key = (sig, norm)
            u = units[key]
            u['count'] += 1
            u['cards'].add(card['name'])
            if u['example'] is None:
                u['example'] = (card['name'], cl)
            sig_texts[sig].add(norm)
            stats['clauses'] += 1
            if cl.get('confidence') == 'UNCLASSIFIED':
                stats['unclassified'] += 1
    return units, sig_texts, stats


def stratify(units, sig_texts):
    """Assign each review unit to exactly one stratum, highest priority
    first, so no unit is reviewed twice."""
    out = defaultdict(list)
    for (sig, norm), u in units.items():
        _, cl = u['example']
        if cl.get('confidence') == 'UNCLASSIFIED':
            s = 'unclassified'
        elif len(sig_texts[sig]) <= 3:
            s = 'low_diversity'
        else:
            s = 'high_diversity'
        out[s].append(((sig, norm), u))
    # Most-frequent first within a stratum: a unit standing for 900 clauses
    # is worth more review than one standing for 1.
    for s in out:
        out[s].sort(key=lambda kv: -kv[1]['count'])
    return out


def coverage_curve(units):
    """What fraction of clause INSTANCES do the top-N review UNITS cover?
    Printed so the budget is an explicit choice rather than an implied one."""
    counts = sorted((u['count'] for u in units.values()), reverse=True)
    total = sum(counts)
    rows = []
    cum = 0
    targets = [50, 200, 500, 1000, 2000, 5000]
    for i, c in enumerate(counts, 1):
        cum += c
        if i in targets:
            rows.append((i, cum, 100 * cum / total))
    return rows, len(counts), total


def record(sig, norm, u, stratum):
    """One review unit, self-contained -- a reviewer (or model) should not
    need the corpus open to answer."""
    card_name, cl = u['example']
    ctype, tag_keys, value_shape = sig
    return {
        'stratum': stratum,
        'question': _question(cl, ctype),
        'clause_text': cl['text_span'],
        'clause_type': ctype,
        'confidence': cl.get('confidence'),
        'tags': {k: v for k, v in cl['tags'].items() if not k.startswith('_')},
        'values': [{k: v for k, v in val.items() if v is not None} for val in cl['values']],
        'example_card': card_name,
        'represents_clauses': u['count'],
        'represents_cards': len(u['cards']),
        'normalized': norm,
        'signature': f"{ctype}|{','.join(tag_keys)}|{','.join(f'{r}:{k}' for r, k in value_shape)}",
    }


def _question(cl, ctype):
    """Point the reviewer at the specific suspicion, not a generic 'is this
    right?'. A targeted question is far cheaper to answer and much less
    likely to be rubber-stamped."""
    if cl.get('confidence') == 'UNCLASSIFIED':
        if ctype == 'TRIGGER':
            return ("This is typed TRIGGER but no `event` was extracted. What event "
                    "should it be, or is TRIGGER the wrong type?")
        if not cl.get('_type_matched', True):
            return (f"No rule matched; type defaulted to {ctype} and nothing was "
                    "extracted. Is the type right, and what tags/values are missing?")
        return (f"Typed {ctype} by a rule, but no tag or value was extracted. "
                "What should this clause carry?")
    return f"Are the type ({ctype}), tags and values correct for this clause?"


def main(argv):
    emit = None
    stratum_filter = None
    limit = None
    for i, a in enumerate(argv):
        if a == '--emit':
            emit = argv[i + 1]
        elif a == '--stratum':
            stratum_filter = argv[i + 1]
        elif a == '--limit':
            limit = int(argv[i + 1])

    units, sig_texts, stats = collect()
    strata = stratify(units, sig_texts)
    rows, n_units, total = coverage_curve(units)

    print(H.BANNER)
    print(f"review queue -- {stats['clauses']:,} clauses -> {n_units:,} review units")
    print(H.BANNER)
    print(f"  distinct signatures : {len(sig_texts):,}")
    print(f"  UNCLASSIFIED clauses: {stats['unclassified']:,} "
          f"({100 * stats['unclassified'] / max(stats['clauses'], 1):.1f}%)")

    H.section("STRATA (review units, and the clauses they stand for)")
    for s in ('unclassified', 'low_diversity', 'high_diversity'):
        items = strata.get(s, [])
        covered = sum(u['count'] for _, u in items)
        print(f"  {s:16s} {len(items):>6,} units  ->  {covered:>7,} clauses "
              f"({100 * covered / max(total, 1):4.1f}%)")

    H.section("COVERAGE CURVE (top-N review UNITS vs clause INSTANCES)")
    print("  Budget in units, not instances -- see this module's docstring.")
    for n, cum, pct in rows:
        print(f"  top {n:>5,} units  ->  {cum:>7,} clauses  ({pct:5.1f}%)")

    if emit:
        written = 0
        with open(emit, 'w', encoding='utf-8') as f:
            for s in ('unclassified', 'low_diversity', 'high_diversity'):
                if stratum_filter and s != stratum_filter:
                    continue
                for (sig, norm), u in strata.get(s, []):
                    if limit is not None and written >= limit:
                        break
                    f.write(json.dumps(record(sig, norm, u, s), ensure_ascii=False) + '\n')
                    written += 1
        print(f"\nwrote {written:,} review units -> {emit}")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
