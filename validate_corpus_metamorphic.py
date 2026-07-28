"""
Tier B: metamorphic perturbation over 100% of the corpus, zero judgment.

The idea: you cannot afford to know what the RIGHT output is for 101,571
clauses, but you can know when two outputs must be THE SAME. Perturb an
input along a dimension that provably must not change the output's shape,
re-run, and diff. Every divergence is a bug with a built-in minimal pair --
no ground truth required.

This replaces the "divergence" check proposed in
clause-splitting-system-outline.md section 6 (compare reprints / paraphrase
pairs). That was measured against this corpus and finds nothing: 1,149
natural near-duplicate groups covering 13.5% of cards produce ZERO
divergences on the clause-count/type axis and ZERO on the tag-key axis.
The structural reason is that normalization only merges SIMPLE cards -- 78
copies of "Flying", 39 reprint taplands -- while every modal spell, Saga
and legendary is group-size-1, so it is blind to exactly the population
where the pipeline is weak. Manufacturing the pair instead of hoping the
corpus contains one gets the same property on 100% of cards.

  B1  card-name substitution   (name must not change output shape)
  B2  mana-color substitution  (color must not change output shape)
  B3  determinism              (same input, same output, always)

Run:  python validate_corpus_metamorphic.py [--check B1] [--verbose]
Exit: 0 clean, 1 findings.
"""
import re
import sys

import corpus_harness as H

DUMMY_NAME = 'Zzyzx Placeholder'


# ─────────────────────────────────────────────────────────────── shape diff

def shape(clauses, unsub=None):
    """The comparable projection of pipeline output.

    Deliberately keeps tag VALUES, not just keys: the bug class this is
    built to catch (a name splitting mid-clause) changes which tags are
    present AND what they say. `unsub` reverses the perturbation inside
    string values -- without it the check is ~84% noise, because the
    substituted name legitimately reappears inside resolved_reference and
    cost_components and would diff against itself."""
    def clean(v):
        if isinstance(v, str):
            return unsub(v) if unsub else v
        if isinstance(v, list):
            return [clean(x) for x in v]
        return v

    out = []
    for cl in clauses:
        out.append((
            clean(cl.get('text_span', '')),
            cl.get('type'),
            tuple(sorted((k, str(clean(v))) for k, v in cl.get('tags', {}).items())),
            tuple(sorted((v.get('role'), v.get('kind')) for v in cl.get('values', []))),
        ))
    return out


def _first_diff(a, b):
    """Report the first differing clause rather than dumping both lists --
    a 12-clause card produces an unreadable wall otherwise."""
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            return f"clause {i}: {x[0]!r}/{x[1]} -> {y[0]!r}/{y[1]}"
    if len(a) != len(b):
        return f"clause count {len(a)} -> {len(b)}"
    return "identical"


# ────────────────────────────────────────────── B1: card-name substitution

def check_name_substitution(corpus, verbose=False):
    """Replace the card's own name with a fixed dummy everywhere it appears
    in its oracle text, pass the dummy as card_name, and require the output
    shape to be unchanged.

    A card's NAME is not semantic content -- "Gregor, Shrewd Magistrate
    deals combat damage" and "Zzyzx Placeholder deals combat damage" are
    the same ability. Any shape change means the splitter is reacting to
    incidental characters in the name, which is exactly what happens when
    a name containing a comma or " and " gets split mid-name."""
    from clause_pipeline import process_card
    findings = []
    n = 0
    for card in H.cards_with_oracle(corpus):
        name, src = card['name'], card['oracle_text']
        if name not in src:
            continue                      # nothing to perturb
        n += 1
        spell = H.is_spell(card)
        perturbed = src.replace(name, DUMMY_NAME)
        try:
            base = process_card(src, is_spell=spell, card_name=name)
            alt = process_card(perturbed, is_spell=spell, card_name=DUMMY_NAME)
        except Exception as exc:
            findings.append((name, f"crash under perturbation: {exc!r}"))
            continue
        a = shape(base)
        b = shape(alt, unsub=lambda s: s.replace(DUMMY_NAME, name))
        if a != b:
            findings.append((name, _first_diff(a, b)))
    return H.report("B1 card-name substitution", findings, n,
                    unit='cards whose name appears in their own text',
                    examples=20 if verbose else 12,
                    passing_note="output does not depend on incidental characters in the card name")


# ───────────────────────────────────────────── B2: mana-color substitution

_COLOR_SWAP = {'{W}': '{B}', '{U}': '{R}', '{B}': '{W}', '{R}': '{U}', '{G}': '{W}'}
_COLOR_RE = re.compile('|'.join(re.escape(k) for k in _COLOR_SWAP))


def check_color_substitution(corpus, verbose=False):
    """Swapping one colored mana symbol for another must not change output
    SHAPE -- only the literal cost strings. Catches any rule that keyed on
    a specific color where it meant "a color"."""
    from clause_pipeline import process_card
    findings = []
    n = 0
    for card in H.cards_with_oracle(corpus):
        src = card['oracle_text']
        if not _COLOR_RE.search(src):
            continue
        n += 1
        spell, name = H.is_spell(card), card['name']
        perturbed = _COLOR_RE.sub(lambda m: _COLOR_SWAP[m.group(0)], src)
        try:
            base = process_card(src, is_spell=spell, card_name=name)
            alt = process_card(perturbed, is_spell=spell, card_name=name)
        except Exception as exc:
            findings.append((name, f"crash under perturbation: {exc!r}"))
            continue
        # Compare structure only -- the mana strings themselves SHOULD differ.
        a = [(t, ty, tuple(k for k, _ in tg), vs) for t, ty, tg, vs in shape(base)]
        b = [(t, ty, tuple(k for k, _ in tg), vs) for t, ty, tg, vs in shape(alt)]
        a = [(ty, tg, vs) for _, ty, tg, vs in a]
        b = [(ty, tg, vs) for _, ty, tg, vs in b]
        if a != b:
            findings.append((name, f"shape changed under color swap ({len(a)} vs {len(b)} clauses)"))
    return H.report("B2 mana-color substitution", findings, n, unit='cards with colored mana',
                    examples=20 if verbose else 12)


# ──────────────────────────────────────────────────────── B3: determinism

def check_determinism(corpus, verbose=False):
    """clause-splitting-system-outline.md section 5 requires the annotator be
    "100% deterministic -- same input always produces same output, no
    exceptions". That has never actually been verified. Cheap to check,
    and a violation would silently invalidate every other check here
    (including the snapshot harness, which assumes reproducibility)."""
    from clause_pipeline import process_card
    findings = []
    n = 0
    for card in H.cards_with_oracle(corpus):
        n += 1
        spell, name, src = H.is_spell(card), card['name'], card['oracle_text']
        try:
            a = shape(process_card(src, is_spell=spell, card_name=name))
            b = shape(process_card(src, is_spell=spell, card_name=name))
        except Exception as exc:
            findings.append((name, f"crash: {exc!r}"))
            continue
        if a != b:
            findings.append((name, _first_diff(a, b)))
    return H.report("B3 determinism", findings, n, unit='cards',
                    passing_note="identical input reproduces identical output")


CHECKS = {
    'B1': ('card-name substitution', check_name_substitution),
    'B2': ('mana-color substitution', check_color_substitution),
    'B3': ('determinism', check_determinism),
}


def main(argv):
    selected = list(CHECKS)
    verbose = '--verbose' in argv
    gold_only = '--gold' in argv
    for arg in argv:
        if arg.startswith('--check='):
            selected = arg.split('=', 1)[1].split(',')
    corpus = H.load_corpus()
    if gold_only:
        names = {c['card'] for c in H.load_gold()['cards']}
        corpus = [c for c in corpus if c['name'] in names]
        print(f"[positive control] restricted to {len(corpus)} gold cards\n")
    rc = 0
    for key in selected:
        if key not in CHECKS:
            raise SystemExit(f"unknown check {key!r}; known: {sorted(CHECKS)}")
        rc |= CHECKS[key][1](corpus, verbose)
    return rc


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
