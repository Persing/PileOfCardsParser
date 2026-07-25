"""
Re-render every card in confirmed_encodings.json and diff against its
stored, hand-verified output. Catches silent-wrong-output regressions
that a gap-count diff can't see (an already-matching line stays matching
but starts rendering something different/wrong) — the class of bug that
slipped through this session as a plain gap-list diff (the
_PROTECTION_COLORS "white": "U" typo, the malformed-GRANT brace bug).

Run this alongside the existing gap-list-diff + crash-sweep regression
workflow (see Handoff.md), not instead of it — this only covers cards
someone has actually confirmed correct, not the full corpus.
"""

import json
import os
import sys

import parser as P

PARSER_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIRMED_PATH = os.path.join(PARSER_DIR, "confirmed_encodings.json")


def main():
    if not os.path.exists(CONFIRMED_PATH):
        print("No confirmed_encodings.json yet — nothing to check.")
        return 0

    with open(CONFIRMED_PATH, encoding="utf-8") as f:
        entries = json.load(f)

    store = P.KeywordStore(P.KEYWORD_STORE_PATH)
    failures = []

    for entry in entries:
        card = entry["card"]
        expected = entry["output"]
        name = card.get("name", "<unnamed>")
        try:
            actual = P.encode_card(card, store, False)
        except Exception as e:
            failures.append((name, f"CRASHED: {e!r}", expected))
            continue
        if actual != expected:
            failures.append((name, actual, expected))

    print(f"Checked {len(entries)} confirmed encodings.")
    if not failures:
        print("All match.")
        return 0

    print(f"\n{len(failures)} MISMATCH(ES):\n")
    for name, actual, expected in failures:
        print(f"=== {name} ===")
        print("--- expected (confirmed) ---")
        print(expected)
        print("--- actual (current) ---")
        print(actual)
        print()
    return 1


if __name__ == "__main__":
    sys.exit(main())
