"""
Runs the existing parser against the full Scryfall analysis pool
(scryfall_corpus_full.json) and reports:
  - overall % clean across the real card pool
  - gap counts by category (parsed from the existing "# SPEC_GAP: <category>: ..."
    convention), both by line count and by distinct cards affected
  - within the largest categories, the most frequent recurring gap phrasings
    ("high-leverage misses" — one fix closing the most cards)
  - UNKNOWN_KEYWORD frequency by keyword name
  - any card that crashes the parser outright

No changes to parser.py or the hand-curated corpus — read-only analysis.
"""

import json
import os
import re
import traceback
from collections import Counter, defaultdict

import parser as P

PARSER_DIR = os.path.dirname(os.path.abspath(__file__))
POOL_PATH = os.path.join(PARSER_DIR, "scryfall_corpus_full.json")

TOP_CATEGORIES_SHOWN = 8
TOP_CLUSTERS_PER_CATEGORY = 8
TOP_KEYWORDS_SHOWN = 20
CRASH_EXAMPLES_SHOWN = 20

_QUOTED = re.compile(r'"[^"]*"')
_NUMWORD = re.compile(r'\b\d+\b')


def normalize_signature(text: str, words: int = 7) -> str:
    """Collapse a gap's raw detail text down to a rough recurring-pattern signature."""
    t = _QUOTED.sub('"X"', text)
    t = _NUMWORD.sub("N", t)
    t = t.lower().strip()
    return " ".join(t.split()[:words])


def split_gap_message(line: str) -> tuple[str, str]:
    """'# SPEC_GAP: <category>: <detail>' -> (category, detail). Falls back gracefully
    if a message doesn't have a second colon."""
    body = line.split("SPEC_GAP:", 1)[1].strip()
    if ": " in body:
        category, _, detail = body.partition(": ")
        return category.strip(), detail.strip()
    return "(uncategorized)", body


def main():
    with open(POOL_PATH, encoding="utf-8") as f:
        cards = json.load(f)

    store = P.KeywordStore(P.KEYWORD_STORE_PATH)

    total = len(cards)
    clean_count = 0
    crashes = []

    # category -> Counter(signature -> line count)
    category_signature_lines = defaultdict(Counter)
    # category -> Counter(signature -> set of card names) via a dict of sets
    category_signature_cards = defaultdict(lambda: defaultdict(set))
    category_line_count = Counter()
    category_card_set = defaultdict(set)

    keyword_line_count = Counter()
    keyword_card_set = defaultdict(set)

    for card in cards:
        name = card.get("name", "<unnamed>")
        try:
            output = P.encode_card(card, store, False)
        except Exception:
            crashes.append((name, traceback.format_exc(limit=3)))
            continue

        has_gap = False
        for line in output.split("\n"):
            if "# SPEC_GAP:" in line:
                has_gap = True
                category, detail = split_gap_message(line)
                category_line_count[category] += 1
                category_card_set[category].add(name)
                sig = normalize_signature(detail)
                category_signature_lines[category][sig] += 1
                category_signature_cards[category][sig].add(name)
            elif "# UNKNOWN_KEYWORD:" in line:
                has_gap = True
                kw_text = line.split("UNKNOWN_KEYWORD:", 1)[1].strip()
                kw_name = kw_text.split()[0].title() if kw_text.split() else "(blank)"
                keyword_line_count[kw_name] += 1
                keyword_card_set[kw_name].add(name)

        if not has_gap:
            clean_count += 1

    analyzed = total - len(crashes)
    pct_clean = (clean_count / analyzed * 100) if analyzed else 0.0

    print("=" * 78)
    print(f"FULL POOL BASELINE — {total} cards in scryfall_corpus_full.json")
    print("=" * 78)
    print(f"Crashed during encode: {len(crashes)}")
    print(f"Successfully analyzed: {analyzed}")
    print(f"Fully clean: {clean_count} ({pct_clean:.1f}%)")
    print(f"Cards with >=1 gap: {analyzed - clean_count}")

    if crashes:
        print(f"\n--- CRASHES (showing up to {CRASH_EXAMPLES_SHOWN}) ---")
        for name, tb in crashes[:CRASH_EXAMPLES_SHOWN]:
            last_line = tb.strip().split("\n")[-1]
            print(f"  [{name}] {last_line}")

    print(f"\n--- GAP CATEGORIES (top {TOP_CATEGORIES_SHOWN} by cards affected) ---")
    ranked_categories = sorted(category_card_set.items(), key=lambda kv: -len(kv[1]))
    for category, card_set in ranked_categories[:TOP_CATEGORIES_SHOWN]:
        print(f"\n  [{category}] {len(card_set)} cards affected, {category_line_count[category]} lines")
        sig_cards = category_signature_cards[category]
        ranked_sigs = sorted(sig_cards.items(), key=lambda kv: -len(kv[1]))
        for sig, cset in ranked_sigs[:TOP_CLUSTERS_PER_CATEGORY]:
            print(f"    {len(cset):5d} cards  |  {sig!r}")

    print(f"\n--- UNKNOWN_KEYWORD (top {TOP_KEYWORDS_SHOWN} by cards affected) ---")
    ranked_kw = sorted(keyword_card_set.items(), key=lambda kv: -len(kv[1]))
    for kw_name, cset in ranked_kw[:TOP_KEYWORDS_SHOWN]:
        print(f"  {len(cset):5d} cards  |  {kw_name}  ({keyword_line_count[kw_name]} lines)")

    print(f"\n--- ALL GAP CATEGORIES BY CARDS AFFECTED (full list) ---")
    for category, card_set in ranked_categories:
        print(f"  {len(card_set):5d}  {category}")


if __name__ == "__main__":
    main()
