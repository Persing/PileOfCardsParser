"""
Diff current pipeline output against corpus_snapshot.json.

Run this before committing any change to the clause pipeline. It answers
the one question the gold set cannot at corpus scale: WHICH cards did this
change actually move, and is that the set I intended?

Reading the result, per the discipline in Handoff.md:
  - cards CHANGED that you expected to change  -> fine
  - cards CHANGED that you did not expect      -> investigate before committing
  - a large ADDED/REMOVED count                -> the corpus itself changed,
                                                  not the pipeline; regenerate
                                                  deliberately, don't paper over

Exit 0 when identical, 1 on any difference. A red result is NOT a reason to
regenerate the baseline -- it is a reason to explain the diff first.
"""
import json
import os
import sys
from collections import Counter

import corpus_harness as H
from corpus_snapshot import SNAPSHOT_PATH, fingerprint

EXAMPLES = 25


def main():
    if not os.path.exists(SNAPSHOT_PATH):
        print(f"No {os.path.basename(SNAPSHOT_PATH)} yet -- create it with: python corpus_snapshot.py")
        return 0
    with open(SNAPSHOT_PATH, encoding='utf-8') as f:
        base = json.load(f)

    changed, added = [], []
    seen = set()
    delta = Counter()
    for card, clauses in H.iter_pipeline_output():
        name = card['name']
        seen.add(name)
        fp = fingerprint(clauses)
        prior = base.get(name)
        if prior is None:
            added.append(name)
        elif prior['fp'] != fp:
            changed.append((name, prior['clauses'], len(clauses)))
            delta[len(clauses) - prior['clauses']] += 1
    removed = sorted(set(base) - seen)

    print(H.BANNER)
    print(f"corpus snapshot diff -- {len(seen):,} cards")
    print(H.BANNER)
    if not (changed or added or removed):
        print(f"PASS: identical to snapshot ({len(base):,} cards)")
        return 0

    print(f"FAIL: {len(changed):,} changed, {len(added):,} added, {len(removed):,} removed")
    if changed:
        H.section("CHANGED (clause count before -> after)")
        for name, before, after in changed[:EXAMPLES]:
            mark = '' if before == after else f"   [{before} -> {after} clauses]"
            print(f"  {name}{mark}")
        if len(changed) > EXAMPLES:
            print(f"  ... and {len(changed) - EXAMPLES:,} more")
        H.section("CLAUSE-COUNT DELTA HISTOGRAM")
        for d, n in sorted(delta.items()):
            print(f"  {d:+3d} clauses: {n:,} cards")
    for label, items in (("ADDED", added), ("REMOVED", removed)):
        if items:
            H.section(label)
            for name in items[:EXAMPLES]:
                print(f"  {name}")
            if len(items) > EXAMPLES:
                print(f"  ... and {len(items) - EXAMPLES:,} more")
    return 1


if __name__ == '__main__':
    sys.exit(main())
