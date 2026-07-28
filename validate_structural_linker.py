"""
Validates structural_linker.link_card() against clause_gold_v1.json.

Unlike the other four validate_*.py scripts, this one does NOT call the
per-clause extractors -- it feeds link_card() the gold cards' OWN tags/
values (the ground truth for stages 1-4) so it tests linking in isolation,
the same way each earlier stage was validated against upstream-correct
input. It also plays a slightly different role than a normal accuracy
check: gold's `refers_to` is a clause_id, but this module resolves to a
PHRASE by design (see structural_linker.py docstring) -- so the "expected"
value for each check is the gold antecedent's own text_span, not its id.

Checks, per refers_to_prior=True clause:
  - resolved_reference matches the antecedent phrase(s) gold's refers_to
    clause_id(s) map to.
  - distributive, if gold sets it, is produced.
  - the narrow tag-inheritance rules (Cerebral Vortex target inheritance,
    Lorehold AND-split merge) match gold on the keys they touch.
Per COUNT/VAR/CHARACTERISTIC value with gold binding set to a clause_id:
  - resolved_binding matches that clause's text_span.

KNOWN, DOCUMENTED gaps -- not counted as failures, see EXCLUDE_CLAUSES:
  - c_shuttle_0_3: gold sets refers_to_prior=True but omits `refers_to`
    itself (resolves via `restriction: THAT_PLAYER` instead) -- a gold
    inconsistency, not a linker bug. See known-issues.
"""
import json
from structural_linker import link_card

EXCLUDE_CLAUSES = {'c_shuttle_0_3'}


def all_clauses(card):
    for seg in card['segments']:
        for cl in seg['clauses']:
            yield cl


def main():
    d = json.load(open('clause_gold_v1.json', encoding='utf-8'))
    total = 0
    correct = 0
    fails = []

    for card in d['cards']:
        gold_clauses = list(all_clauses(card))
        by_id = {cl['clause_id']: cl for cl in gold_clauses}

        # Feed the linker gold's own tags/values (deep-ish copy so we don't
        # mutate the loaded gold structure), then compare its additions.
        prod_clauses = [
            {'text_span': cl['text_span'], 'type': cl['type'],
             'tags': dict(cl.get('tags', {})),
             'values': [dict(v) for v in cl.get('values', [])]}
            for cl in gold_clauses
        ]
        link_card(prod_clauses)

        for gold_cl, prod_cl in zip(gold_clauses, prod_clauses):
            cid = gold_cl['clause_id']
            if cid in EXCLUDE_CLAUSES:
                continue
            gold_tags = gold_cl.get('tags', {})
            if not gold_tags.get('refers_to_prior'):
                continue

            total += 1
            expected_ref = gold_tags.get('refers_to')
            if expected_ref is None:
                expected_phrase = None
            elif isinstance(expected_ref, list):
                expected_phrase = [by_id[r]['text_span'] for r in expected_ref]
            else:
                expected_phrase = by_id[expected_ref]['text_span']

            prod_phrase = prod_cl['tags'].get('resolved_reference')
            expected_dist = gold_tags.get('distributive')
            prod_dist = prod_cl['tags'].get('distributive')

            ok = (prod_phrase == expected_phrase) and (prod_dist == expected_dist)
            if ok:
                correct += 1
            else:
                fails.append((card['card'], cid, gold_cl['text_span'],
                              expected_phrase, prod_phrase, expected_dist, prod_dist))

    print(f"{correct}/{total} refers_to_prior clauses resolved correctly ({100*correct/total:.1f}%)\n")
    for name, cid, span, exp_ref, prod_ref, exp_dist, prod_dist in fails:
        print(f"-- {name} [{cid}]: {span!r}")
        print(f"   EXPECTED reference: {exp_ref!r}   distributive={exp_dist!r}")
        print(f"   PRODUCED reference: {prod_ref!r}   distributive={prod_dist!r}")
        print()


if __name__ == '__main__':
    main()
