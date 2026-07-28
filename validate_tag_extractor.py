"""
Runs tag_extractor.extract_tags() against every clause in clause_gold_v1.json
and reports exact-match accuracy on the `tags` dict. `refers_to` is excluded
from comparison -- deliberately out of scope, see tag_extractor.py's module
docstring (same boundary as numeral_extractor.py's `binding`).
"""
import json
from tag_extractor import extract_tags

EXCLUDE = {'refers_to'}


def strip(tags):
    return {k: v for k, v in tags.items() if k not in EXCLUDE}


def all_clauses(card):
    for seg in card['segments']:
        for cl in seg['clauses']:
            yield seg['kind'], cl
    for m in card.get('modes', []):
        for cl in m.get('clauses', []):
            yield 'MODE', cl


def main():
    d = json.load(open('clause_gold_v1.json', encoding='utf-8'))
    total = 0
    correct = 0
    fails = []

    for card in d['cards']:
        for segkind, cl in all_clauses(card):
            total += 1
            gold = strip(cl.get('tags', {}))
            prod = strip(extract_tags(cl['text_span'], cl['type'], kind_hint=cl.get('kind_hint'),
                                       segment_kind=segkind, card_name=card['card']))
            if gold == prod:
                correct += 1
            else:
                fails.append((card['card'], cl['text_span'], cl['type'], gold, prod))

    print(f"{correct}/{total} clauses match exactly ({100*correct/total:.1f}%)\n")
    for name, span, ctype, gold, prod in fails:
        print(f"-- [{ctype}] {name}: {span!r}")
        print(f"   GOLD: {gold}")
        print(f"   PROD: {prod}")
        print()


if __name__ == '__main__':
    main()
