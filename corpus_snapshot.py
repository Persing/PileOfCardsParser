"""
Tier D: corpus output snapshot -- makes every future change's blast radius
exactly visible.

Tiers A-C bound how wrong the output is TODAY. This bounds how wrong the
next change can make it without anyone noticing. It is the clause-pipeline
analogue of the CDL gap-diff ritual in Handoff.md, and it enforces the same
rule: a good change is a STRICT SUBSET -- cards move, and every card that
moved is explained.

Why a fingerprint rather than full stored output: 29,601 cards of clause
lists is ~40 MB of JSON that no one will ever read, and storing it invites
"just regenerate the baseline" whenever it goes red -- which silently
destroys the signal. A hash per card is small enough to commit, and the
only way to make it green is to actually explain the diff.

  python corpus_snapshot.py            write corpus_snapshot.json
  python check_corpus_snapshot.py      diff current output against it

The generator is deliberately separate from the checker (same split as
confirm_encoding.py / check_confirmed_encodings.py) so that regenerating
the baseline is always an explicit, visible act.
"""
import hashlib
import json
import os

import corpus_harness as H

SNAPSHOT_PATH = os.path.join(H.PARSER_DIR, 'corpus_snapshot.json')


def fingerprint(clauses):
    """Stable hash of a card's full pipeline output.

    sort_keys so dict ordering can never produce a phantom diff; the full
    clause list (spans, types, tags, values) is included so ANY semantic
    change registers, not just a change in clause count."""
    payload = json.dumps(clauses, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(payload.encode('utf-8')).hexdigest()[:16]


def build(corpus=None):
    out = {}
    for card, clauses in H.iter_pipeline_output(corpus):
        out[card['name']] = {
            'fp': fingerprint(clauses),
            'clauses': len(clauses),
        }
    return out


def main():
    snap = build()
    with open(SNAPSHOT_PATH, 'w', encoding='utf-8') as f:
        json.dump(snap, f, indent=0, sort_keys=True, ensure_ascii=False)
    total_clauses = sum(v['clauses'] for v in snap.values())
    print(f"wrote {SNAPSHOT_PATH}")
    print(f"  {len(snap):,} cards, {total_clauses:,} clauses")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
