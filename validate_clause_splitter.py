"""
Runs clause_splitter.split_card() against every card in clause_gold_v1.json
and reports boundary F1 -- exact text_span match, per _decisions.scoring in
the gold set. Does NOT score type/tag/structure accuracy (that's stage 4+,
out of scope for the splitter alone).
"""
import json
import sys

from clause_splitter import split_card, Clause


def flatten_produced(segments) -> list:
    spans = []
    for seg in segments:
        spans.extend(c.text_span for c in seg.clauses)
        if seg.choice:
            spans.append(seg.choice.header_span)
            for mode in seg.choice.modes:
                spans.extend(c.text_span for c in mode.clauses)
    return spans


def flatten_gold(card: dict) -> list:
    spans = []
    for seg in card['segments']:
        spans.extend(c['text_span'] for c in seg['clauses'])
    return spans


def norm(s: str) -> str:
    return ' '.join(s.strip().rstrip('.').split())


def score_card(card: dict):
    produced = [norm(s) for s in flatten_produced(split_card(card['oracle_text']))]
    gold = [norm(s) for s in flatten_gold(card)]

    produced_multi = list(produced)
    gold_multi = list(gold)
    matched = []
    missed = list(gold_multi)
    extra = []
    for p in produced_multi:
        if p in missed:
            missed.remove(p)
            matched.append(p)
        else:
            extra.append(p)

    tp, fp, fn = len(matched), len(extra), len(missed)
    if tp == 0 and fp == 0 and fn == 0:
        return 1.0, 1.0, 1.0, extra, missed  # vacuous: nothing gold, nothing produced
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    return f1, precision, recall, extra, missed


def main():
    with open('clause_gold_v1.json', encoding='utf-8') as f:
        d = json.load(f)

    total_tp = total_fp = total_fn = 0
    results = []
    for card in d['cards']:
        f1, p, r, extra, missed = score_card(card)
        results.append((card['card'], f1, p, r, extra, missed))

    results.sort(key=lambda x: x[1])

    print(f"{'card':<28} {'F1':>6} {'P':>6} {'R':>6}")
    for name, f1, p, r, extra, missed in results:
        print(f"{name:<28} {f1:6.2f} {p:6.2f} {r:6.2f}")

    macro_f1 = sum(r[1] for r in results) / len(results)
    perfect = sum(1 for r in results if r[1] == 1.0)
    print(f"\nmacro F1: {macro_f1:.3f}   perfect cards: {perfect}/{len(results)}")

    print("\n" + "=" * 70)
    print("MISMATCHES (extra = produced but not in gold, missed = gold but not produced)")
    print("=" * 70)
    for name, f1, p, r, extra, missed in results:
        if f1 == 1.0:
            continue
        print(f"\n-- {name} (F1={f1:.2f}) --")
        for m in missed:
            print(f"   MISSED: {m!r}")
        for e in extra:
            print(f"   EXTRA : {e!r}")


if __name__ == '__main__':
    main()
