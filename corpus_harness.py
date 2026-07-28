"""
Shared infrastructure for the corpus-wide validation harness.

Every corpus-scale check imports from here rather than re-deriving the
basics. Three things were previously duplicated across scripts and are now
defined once:

  - corpus loading (ALWAYS encoding='utf-8' -- see clause_gold_v1.json's
    _decisions.encoding_trap: 290 cards contain U+2212, this machine
    defaults to cp1252, and a silent mis-decode once inflated a published
    baseline by ~4%)
  - is_spell derivation (was copy-pasted verbatim in three places)
  - the report/exit-code convention

WHY THIS EXISTS: the pipeline emits ~101,571 clauses over 29,601 cards.
clause_gold_v1.json covers 148 of them (0.15%). The crash sweep proves the
pipeline doesn't throw; it proves nothing about correctness. The gap is
SILENT WRONG OUTPUT, which the gold set names directly in
_decisions.scoring.silent_wrong_guard. These checks exist to make that
class visible at corpus scale without hand-reading 101k clauses.
"""
import json
import os
import sys

PARSER_DIR = os.path.dirname(os.path.abspath(__file__))
CORPUS_PATH = os.path.join(PARSER_DIR, 'scryfall_corpus_full.json')
GOLD_PATH = os.path.join(PARSER_DIR, 'clause_gold_v1.json')


def load_corpus(path=CORPUS_PATH):
    """The corpus is gitignored -- fail loudly with a fix hint rather than
    a bare FileNotFoundError, since regenerating it is a documented step
    (scryfall_import.py), not an error state."""
    if not os.path.exists(path):
        raise SystemExit(
            f"{path} not found.\n"
            "It is gitignored by design -- regenerate with: python scryfall_import.py")
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def load_gold(path=GOLD_PATH):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def is_spell(card):
    """Genuine card-type context oracle text alone cannot supply (see
    clause_pipeline_known_issues.md #3). `types` is a bracketed STRING
    ("[Instant]"), not a list -- substring test is correct here."""
    t = card.get('types', '')
    return 'Instant' in t or 'Sorcery' in t


def cards_with_oracle(corpus=None):
    """The 29,601 of 29,911 corpus records that have oracle text at all."""
    for card in (corpus if corpus is not None else load_corpus()):
        if card.get('oracle_text'):
            yield card


def iter_pipeline_output(corpus=None, on_error=None):
    """Yields (card, clauses) for every card with oracle text, running the
    full five-stage pipeline. ~11s for the whole corpus, so each check can
    afford its own pass rather than sharing a cached one (a shared cache
    would let one check's mutation leak into another's input -- link_card
    mutates its argument in place)."""
    from clause_pipeline import process_card
    for card in cards_with_oracle(corpus):
        try:
            clauses = process_card(card['oracle_text'],
                                   is_spell=is_spell(card),
                                   card_name=card['name'])
        except Exception as exc:  # a crash is a finding, not a reason to stop
            if on_error is not None:
                on_error(card, exc)
            continue
        yield card, clauses


def norm(s):
    """Span normalization, lifted verbatim from validate_clause_splitter.py
    so corpus checks and gold checks agree on what 'the same span' means.
    Case is deliberately preserved."""
    return ' '.join(s.strip().rstrip('.').split())


def clause_signature(clause):
    """(type, tag-key-set, value role+kind set) -- the stratification key.

    Deliberately ignores tag VALUES: it groups clauses by the SHAPE of what
    was extracted, which is what makes it a useful review unit. Note this
    means a signature can be shared by clauses whose text differs wildly --
    see corpus_review_queue.py, which is why sampling has to be done by
    distinct text within a signature, not by instance."""
    tags = clause.get('tags', {})
    values = clause.get('values', [])
    return (
        clause.get('type'),
        tuple(sorted(tags.keys())),
        tuple(sorted({(v.get('role'), v.get('kind')) for v in values})),
    )


# ────────────────────────────────────────────────────────────── reporting

BANNER = '=' * 78


def section(title):
    print(f"\n--- {title} ---")


def report(name, findings, total_checked, unit='items', examples=12,
           passing_note=None):
    """Shared report format + the exit code every other validator in this
    repo forgot. Returns 0 clean / 1 with findings, so `sys.exit(report(...))`
    makes a check able to gate a commit.

    `findings` is a list of (key, detail) -- key is the grouping label
    (usually a card name), detail is the human-readable specifics."""
    print(BANNER)
    print(f"{name} -- {total_checked:,} {unit} checked")
    print(BANNER)
    if not findings:
        print(f"PASS: 0 findings")
        if passing_note:
            print(f"  ({passing_note})")
        return 0

    keys = {k for k, _ in findings}
    print(f"FAIL: {len(findings):,} findings across {len(keys):,} cards")
    for key, detail in findings[:examples]:
        print(f"  [{key}] {detail}")
    if len(findings) > examples:
        print(f"  ... and {len(findings) - examples:,} more")
    return 1
