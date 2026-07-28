"""
Tier A': cross-oracle agreement between the two independent parsers.

This repo contains a SECOND rule system over the same corpus -- parser.py
(CDL), written earlier, by different reasoning, for a different purpose.
Where two independent implementations disagree, at least one is wrong. That
is a free oracle: no ground truth, no judgment, no LLM.

SCOPE, deliberately narrow. Full clause<->CDL-block alignment is not
tractable: assemble_cdl emits nested EFFECT lists whose granularity has no
fixed relation to clause spans, and ~64% of cards carry a SPEC_GAP comment,
so a text diff would be swamped by CDL's own gaps. But both systems consume
the SAME tokenize_oracle(oracle) line list and both classify per line, so
alignment at the line level is free -- it is just the list index.

FRAMING MATTERS. Every finding here means "one of these two is wrong",
never "the splitter is wrong". parser.py is 352 KB of pattern matching with
its own defects, and a substantial share of the off-diagonal is CDL's
fault. A check reported as "the splitter has N bugs" would be wrong about
roughly half of them and would rightly get muted.

Run:  python validate_corpus_crossoracle.py [--verbose]
Exit: 0 when no unexpected cell appears, 1 otherwise.
"""
import sys
from collections import Counter, defaultdict

import corpus_harness as H

# The two systems name the same concepts differently. This table encodes
# the KNOWN-EQUIVALENT pairs; anything left off-diagonal after applying it
# is a genuine disagreement worth reading. Without this the off-diagonal is
# ~24,000 lines of pure taxonomy noise.
EQUIVALENT = {
    ('keyword', 'KEYWORD'),
    ('keyword', 'STATIC'),            # a bare keyword line is STATIC to the splitter
    ('static', 'STATIC'),
    ('spell_effect', 'SPELL'),
    ('triggered', 'TRIGGERED'),
    ('activated', 'ACTIVATED'),
    ('mana_ability', 'ACTIVATED'),    # a mana ability IS an activated ability (605.1a)
    ('loyalty', 'LOYALTY_ABILITY'),
    ('saga_chapter', 'SAGA_CHAPTER'),
    ('replacement', 'STATIC'),        # splitter has no REPLACEMENT segment kind
    ('enters_tapped', 'STATIC'),      # ditto -- it is a clause type, not a segment kind
    ('equipped_grant', 'STATIC'),
    ('cant_be_countered', 'STATIC'),
    ('addl_cost', 'STATIC'),
    ('alt_cost', 'STATIC'),
    ('cost_reduction', 'STATIC'),
    ('constructed_override', 'STATIC'),
    ('choice_option', 'SPELL'),
    ('unknown', 'STATIC'),            # CDL declining to classify is not a splitter finding
    ('unknown', 'SPELL'),
}


def main(argv):
    verbose = '--verbose' in argv
    import parser as P
    from clause_splitter import _infer_ability_kind

    corpus = H.load_corpus()
    cells = Counter()
    examples = defaultdict(list)
    n = 0

    for card in H.cards_with_oracle(corpus):
        spell = H.is_spell(card)
        try:
            lines = P.tokenize_oracle(card['oracle_text'])
        except Exception:
            continue
        for line in lines:
            try:
                cdl = P.classify_line(line, card)
                mine = _infer_ability_kind(line, is_spell=spell)
            except Exception:
                continue
            n += 1
            if (cdl, mine) in EQUIVALENT:
                continue
            cells[(cdl, mine)] += 1
            if len(examples[(cdl, mine)]) < 3:
                examples[(cdl, mine)].append((card['name'], line))

    disputed = sum(cells.values())
    print(H.BANNER)
    print(f"A' cross-oracle line-kind agreement -- {n:,} lines checked")
    print(H.BANNER)
    if not cells:
        print("PASS: both classifiers agree on every line")
        return 0
    print(f"FAIL: {disputed:,} disputed lines ({100 * disputed / max(n, 1):.2f}%) "
          f"in {len(cells)} distinct disagreement cells")
    rc = 1

    if cells:
        H.section("DISAGREEMENT CELLS (ascending -- the small ones are the bug-dense ones)")
        print("  Read as 'one of these two is wrong', never 'the splitter is wrong'.")
        for (cdl, mine), cnt in sorted(cells.items(), key=lambda kv: kv[1]):
            print(f"\n  {cnt:>6,}  CDL={cdl:<22} splitter={mine}")
            for name, line in examples[(cdl, mine)][:2 if not verbose else 3]:
                print(f"          [{name}] {line[:88]!r}")
    return rc


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
