"""
Runs the full pipeline (clause_splitter -> type_classifier) against every
card in clause_gold_v1.json and checks each produced clause's TYPE against
gold, matched by normalized text_span. This is the first validator that
chains two stages together rather than testing one stage against gold's
pre-split clauses directly -- catches drift between what the splitter
actually produces and what the classifier assumes about it.
"""
import json
from clause_splitter import split_card
from type_classifier import classify


def norm(s):
    return ' '.join(s.strip().rstrip('.').split())


def gold_type_by_span(card):
    m = {}
    for seg in card['segments']:
        for cl in seg['clauses']:
            m[norm(cl['text_span'])] = cl['type']
    for mo in card.get('modes', []):
        for cl in mo.get('clauses', []):
            m[norm(cl['text_span'])] = cl['type']
    return m


def classify_produced(segs):
    """Yields (text_span, produced_type) for every clause split_card() emits."""
    for seg in segs:
        for cl in seg.clauses:
            yield cl.text_span, classify(cl.text_span, kind_hint=cl.kind_hint,
                                          segment_kind=seg.kind, in_choice_mode=False)
        if seg.choice:
            yield seg.choice.header_span, classify(seg.choice.header_span, is_choice_header=True)
            for mode in seg.choice.modes:
                for cl in mode.clauses:
                    yield cl.text_span, classify(cl.text_span, kind_hint=cl.kind_hint,
                                                  segment_kind=seg.kind, in_choice_mode=True)


def load_is_spell_by_name():
    """is_spell is genuine card-type context split_card() cannot derive from
    oracle text alone (clause_pipeline_known_issues.md #3) -- a real
    pipeline has this from the card record; this validator pulls it from
    the corpus by name rather than pretending oracle_text alone suffices."""
    corpus = json.load(open('scryfall_corpus_full.json', encoding='utf-8'))
    return {c['name']: 'Instant' in c.get('types', '') or 'Sorcery' in c.get('types', '')
            for c in corpus}


def main():
    d = json.load(open('clause_gold_v1.json', encoding='utf-8'))
    is_spell_by_name = load_is_spell_by_name()
    total = 0
    correct = 0
    fails = []
    unmatched_spans = []

    for card in d['cards']:
        gt = gold_type_by_span(card)
        is_spell = is_spell_by_name.get(card['card'], False)
        segs = split_card(card['oracle_text'], is_spell=is_spell)
        for span, ptype in classify_produced(segs):
            key = norm(span)
            gtype = gt.get(key)
            if gtype is None:
                unmatched_spans.append((card['card'], span))
                continue
            total += 1
            if ptype == gtype:
                correct += 1
            else:
                fails.append((card['card'], span, gtype, ptype))

    print(f"{correct}/{total} clauses classified correctly ({100*correct/total:.1f}%)")
    if unmatched_spans:
        print(f"\n{len(unmatched_spans)} produced spans had no matching gold clause (splitter drift, not a classifier issue):")
        for name, span in unmatched_spans:
            print(f"  [{name}] {span!r}")
    print()
    for name, span, gold, prod in fails:
        print(f"-- {name}: {span!r}  GOLD={gold}  PROD={prod}")


if __name__ == '__main__':
    main()
