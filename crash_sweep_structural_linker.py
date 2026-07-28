"""
Full-corpus crash sweep for the five-stage pipeline (clause_pipeline.py),
over every card in scryfall_corpus_full.json. Not an accuracy check (no
ground truth at this scale) -- just confirms process_card() never throws
on real, unseen cards. Same role as the crash-sweeps run for the four
earlier stages.
"""
import json
import traceback
from clause_pipeline import process_card


def main():
    corpus = json.load(open('scryfall_corpus_full.json', encoding='utf-8'))
    crashes = []
    total_cards = 0
    total_clauses = 0

    for card in corpus:
        oracle_text = card.get('oracle_text') or ''
        if not oracle_text:
            continue
        total_cards += 1
        is_spell = 'Instant' in card.get('types', '') or 'Sorcery' in card.get('types', '')
        try:
            clauses = process_card(oracle_text, is_spell=is_spell, card_name=card['name'])
            total_clauses += len(clauses)
        except Exception:
            crashes.append((card['name'], traceback.format_exc()))

    print(f"{len(crashes)} crashes / {total_clauses} clauses across {total_cards} cards")
    for name, tb in crashes[:20]:
        print(f"\n-- {name} --")
        print(tb)


if __name__ == '__main__':
    main()
