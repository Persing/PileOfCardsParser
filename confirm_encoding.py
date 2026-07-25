"""
Add (or update) a "confirmed correct" snapshot: a card's raw data plus its
current rendered CDL output, hand-verified against the real oracle text.

confirmed_encodings.json is self-contained (stores the card data itself,
not just a name) so it doesn't depend on cards.json or the gitignored
scryfall_corpus_full.json surviving between sessions.

Usage:
    python confirm_encoding.py "Card Name" [--source cards.json|scryfall_corpus_full.json] [--note "..."]

Only ever run this on output you've actually read and checked against
the card's real oracle text — this file is what future regression checks
trust as ground truth. Adding an unverified entry defeats the point.
"""

import argparse
import json
import os

import parser as P

PARSER_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIRMED_PATH = os.path.join(PARSER_DIR, "confirmed_encodings.json")


def load_confirmed() -> list[dict]:
    if not os.path.exists(CONFIRMED_PATH):
        return []
    with open(CONFIRMED_PATH, encoding="utf-8") as f:
        return json.load(f)


def save_confirmed(entries: list[dict]):
    with open(CONFIRMED_PATH, "w", encoding="utf-8") as f:
        json.dump(entries, f, indent=2, ensure_ascii=False)


def find_card(name: str, source: str) -> dict:
    path = os.path.join(PARSER_DIR, source)
    with open(path, encoding="utf-8") as f:
        cards = json.load(f)
    for c in cards:
        if c.get("name", "").lower() == name.lower():
            return c
    raise SystemExit(f"'{name}' not found in {source}")


def main():
    ap = argparse.ArgumentParser(description="Snapshot a hand-verified card encoding")
    ap.add_argument("name", help="Card name (exact or case-insensitive match)")
    ap.add_argument("--source", default="scryfall_corpus_full.json",
                     choices=["cards.json", "scryfall_corpus_full.json"])
    ap.add_argument("--note", default="", help="Why this entry matters / what it verifies")
    args = ap.parse_args()

    card = find_card(args.name, args.source)
    store = P.KeywordStore(P.KEYWORD_STORE_PATH)
    output = P.encode_card(card, store, False)

    entries = load_confirmed()
    entries = [e for e in entries if e["card"].get("name", "").lower() != card["name"].lower()]
    entries.append({"card": card, "output": output, "note": args.note})
    entries.sort(key=lambda e: e["card"].get("name", ""))
    save_confirmed(entries)

    print(f"Confirmed: {card['name']} ({len(entries)} total entries)")
    print(output)


if __name__ == "__main__":
    main()
