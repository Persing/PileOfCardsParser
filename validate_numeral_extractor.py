"""
Runs numeral_extractor.extract_values() against every clause in
clause_gold_v1.json that has a non-empty `values` list, and reports exact-
match accuracy. `binding` is excluded from comparison -- it is explicitly
out of scope for this stage (see numeral_extractor.py's module docstring).
"""
import json
from numeral_extractor import extract_values

COMPARE_FIELDS = ['role', 'kind', 'value', 'var_name', 'expr_span', 'bound', 'multiplier']


def norm(v):
    return tuple((k, v.get(k)) for k in COMPARE_FIELDS)


def all_clauses(card):
    for seg in card['segments']:
        for cl in seg['clauses']:
            yield cl
    for m in card.get('modes', []):
        for cl in m.get('clauses', []):
            yield cl


def main():
    d = json.load(open('clause_gold_v1.json', encoding='utf-8'))
    total = 0
    passed = 0
    fails = []
    for card in d['cards']:
        for cl in all_clauses(card):
            gold_values = cl.get('values')
            if not gold_values:
                continue
            total += 1
            kind_hint = cl.get('type') if cl.get('type') == 'COST' else None
            produced = extract_values(cl['text_span'], kind_hint=kind_hint)
            gold_norm = sorted(norm(v) for v in gold_values)
            prod_norm = sorted(norm(v) for v in produced)
            if gold_norm == prod_norm:
                passed += 1
            else:
                fails.append((card['card'], cl['text_span'], gold_values, produced))

    print(f"{passed}/{total} clauses match exactly ({100*passed/total:.1f}%)\n")
    for name, span, gold, prod in fails:
        print(f"-- {name}: {span!r}")
        print(f"   GOLD: {gold}")
        print(f"   PROD: {prod}")
        print()


if __name__ == '__main__':
    main()
