"""
One-off converter: mtg_card.txt (block key:value text dump) -> cards.json
(the JSON list-of-dicts format parser.py expects).

Card blocks are separated by a single blank line. Within a block, each
recognized "key: value" line starts a new field; any following line that
doesn't start a new recognized field is a continuation of oracle_text
(oracle text is the only multi-line field in this corpus).
"""

import json
import os

PARSER_DIR = os.path.dirname(os.path.abspath(__file__))
SRC_PATH = os.path.join(PARSER_DIR, "mtg_card.txt")
OUT_PATH = os.path.join(PARSER_DIR, "cards.json")

KNOWN_KEYS = {
    "name", "color", "color_identity", "layout", "cost",
    "supertypes", "types", "subtypes", "oracle_text",
    "power", "toughness", "loyalty", "defense",
}


def parse_block(block: str) -> dict:
    card = {}
    current_key = None
    for raw_line in block.split("\n"):
        if ":" in raw_line:
            key, _, rest = raw_line.partition(":")
            key = key.strip()
            if key in KNOWN_KEYS:
                current_key = key
                card[current_key] = rest.strip()
                continue
        if current_key == "oracle_text":
            card[current_key] += "\n" + raw_line
        # else: stray line outside oracle_text — ignore
    return card


def main():
    with open(SRC_PATH, encoding="utf-8") as f:
        content = f.read()

    blocks = [b for b in content.split("\n\n") if b.strip()]
    cards = [parse_block(b) for b in blocks]

    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(cards, f, indent=2, ensure_ascii=False)

    print(f"Converted {len(cards)} cards -> {OUT_PATH}")


if __name__ == "__main__":
    main()
