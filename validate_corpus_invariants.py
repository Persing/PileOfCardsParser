"""
Tier A: deterministic invariants over 100% of the corpus, zero judgment.

These check STRUCTURAL properties that are true-or-false without anyone
deciding what a clause "should" say. That's the point: gold covers 148 of
101,571 clauses, so semantic correctness at corpus scale is unaffordable --
but structural correctness is exactly checkable and catches a large class of
silent wrongness (fabricated spans, silently dropped text, enum drift).

  A1  schema/enum conformance + emitted-value histograms
  A2  every text_span is a raw substring of the source oracle text
  A3  coverage: source characters no clause accounts for
  A4  no CHOICE mode is emitted empty
  A5  tag co-occurrence rules
  A6  eventless TRIGGER clauses (review queue, not zero-tolerance)

Run:  python validate_corpus_invariants.py [--check A1,A3] [--verbose]
Exit: 0 clean, 1 findings.
"""
import re
import sys
from collections import Counter, defaultdict

import corpus_harness as H
from clause_vocabulary import (
    VALID_TYPES, VALID_CONF, CLOSED_TAG_ENUMS, KNOWN_TAG_KEYS,
    BASE_VALUE_FIELDS, VALID_VALUE_KIND, VALID_BOUND, PIPELINE_ONLY_TAG_KEYS,
    PIPELINE_ONLY_VALUE_FIELDS, GOLD_ONLY_TAG_KEYS, OBSERVED_UNDECLARED,
)
from corpus_review_queue import normalize_text

ALLOWED_TAG_KEYS = KNOWN_TAG_KEYS | PIPELINE_ONLY_TAG_KEYS
ALLOWED_VALUE_FIELDS = BASE_VALUE_FIELDS | {'multiplier'} | PIPELINE_ONLY_VALUE_FIELDS


# ─────────────────────────────────────────────────────────── A1: schema/enums

def check_schema(corpus):
    findings = []
    n = 0
    histograms = defaultdict(Counter)

    for card, clauses in H.iter_pipeline_output(corpus):
        for cl in clauses:
            n += 1
            name = card['name']

            if cl.get('type') not in VALID_TYPES:
                findings.append((name, f"BAD type: {cl.get('type')!r}"))
            if cl.get('confidence') not in VALID_CONF:
                findings.append((name, f"BAD confidence: {cl.get('confidence')!r}"))
            histograms['confidence'][cl.get('confidence')] += 1

            for key, val in cl.get('tags', {}).items():
                if key not in ALLOWED_TAG_KEYS:
                    findings.append((name, f"UNDECLARED tag key: {key!r}"))
                    continue
                # Histogram only scalar string values; list-valued tags
                # (target_type, event, cost_components) are recorded per element.
                for item in (val if isinstance(val, list) else [val]):
                    if isinstance(item, str):
                        histograms[key][item] += 1
                enum = CLOSED_TAG_ENUMS.get(key)
                if enum:
                    for item in (val if isinstance(val, list) else [val]):
                        if isinstance(item, str) and item not in enum:
                            # Known, deliberately-recorded drift is reported
                            # by the histogram section, not as a per-card
                            # finding -- otherwise one vocabulary decision
                            # produces thousands of identical lines.
                            if item in OBSERVED_UNDECLARED.get(key, set()):
                                continue
                            findings.append((name, f"UNDECLARED {key} value: {item!r}"))

            for v in cl.get('values', []):
                extra = set(v.keys()) - ALLOWED_VALUE_FIELDS
                missing = BASE_VALUE_FIELDS - set(v.keys())
                if extra:
                    findings.append((name, f"VALUE extra fields: {sorted(extra)}"))
                if missing:
                    findings.append((name, f"VALUE missing fields: {sorted(missing)}"))
                if v.get('kind') not in VALID_VALUE_KIND:
                    findings.append((name, f"BAD value kind: {v.get('kind')!r}"))
                if v.get('bound') not in VALID_BOUND:
                    findings.append((name, f"BAD bound: {v.get('bound')!r}"))
                # kind-conditional rules, mirroring validate_gold_schema.py
                if v.get('kind') == 'LITERAL' and v.get('value') is None:
                    findings.append((name, "LITERAL value is None"))
                if v.get('kind') != 'LITERAL' and v.get('value') is not None:
                    findings.append((name, f"non-LITERAL {v.get('kind')} carries value {v.get('value')!r}"))
                if v.get('kind') == 'SCALED' and 'multiplier' not in v:
                    findings.append((name, "SCALED without multiplier"))
                if 'multiplier' in v and v.get('kind') not in ('SCALED', 'COUNT'):
                    findings.append((name, f"multiplier on {v.get('kind')}"))

    rc = H.report("A1 schema/enum conformance", findings, n, unit='clauses')
    _print_histograms(histograms)
    return rc


def _print_histograms(histograms):
    """Both directions of drift in one view: values emitted but never
    declared, and values declared but never emitted. The second kind is not
    a failure -- it's either dead code or a real coverage gap, and only a
    human can say which."""
    H.section("COVERAGE (the outline's headline metric)")
    conf = histograms.get('confidence', Counter())
    tot = sum(conf.values()) or 1
    for k in ('RULE', 'BOOTSTRAP', 'UNCLASSIFIED'):
        print(f"  {k:16s} {conf.get(k, 0):>7,}  {100 * conf.get(k, 0) / tot:5.1f}%")

    H.section("EMITTED VALUES vs DECLARED ENUMS")
    for key in sorted(CLOSED_TAG_ENUMS):
        declared = CLOSED_TAG_ENUMS[key]
        seen = histograms.get(key, Counter())
        undeclared = {v: c for v, c in seen.items() if v not in declared}
        unemitted = sorted(declared - set(seen))
        line = f"  {key:16s} {len(seen)} distinct emitted"
        if undeclared:
            line += f" | UNDECLARED: {undeclared}"
        if unemitted:
            line += f" | declared-but-never-emitted: {unemitted}"
        print(line)
    if GOLD_ONLY_TAG_KEYS:
        print(f"  (gold-only keys the pipeline never emits, by design: {sorted(GOLD_ONLY_TAG_KEYS)})")


# ────────────────────────────────────────────────────── A2: span is substring

def check_spans(corpus):
    """Every emitted text_span must appear verbatim in the source oracle
    text. EXACT match, deliberately: measured across the corpus, every
    failure is a real defect and there are no false positives, so any
    normalization here would suppress 100% of the signal rather than
    reduce noise. Catches fabrication -- rejoin artifacts, sentinel
    leakage, anything that invents characters the card never had."""
    findings = []
    n = 0
    for card, clauses in H.iter_pipeline_output(corpus):
        src = card['oracle_text']
        for cl in clauses:
            n += 1
            span = cl['text_span']
            if span and span not in src:
                findings.append((card['name'], f"span not in source: {span!r}"))
    return H.report("A2 span-is-substring", findings, n, unit='clauses',
                    passing_note="no fabricated spans")


# ───────────────────────────────────────────────────────── A3/A4: coverage

# A PARAMETER_VALUES mode is a bare stat descriptor ("1/3 Turtle with
# hexproof"), not an effect -- clause_splitter deliberately emits it with
# zero clauses, and gold agrees (Wild Shape, Genku). Discriminating on the
# P/T stat-line shape is deliberate: the OTHER available discriminator is
# _looks_like_parameter_value's verb lexicon, which is the very function
# under test here (it wrongly deletes real modes whose verb it doesn't
# know), so using it would make the check circular and blind to its own
# target bug. WATCH: two gold examples, both P/T-shaped.
_PARAM_DESCRIPTOR = re.compile(r'^\d+/\d+\b')


def _is_parameter_descriptor(text):
    return bool(_PARAM_DESCRIPTOR.match(text.strip().lstrip('•').strip()))


def _deliberate_removals(oracle_text):
    """Everything the splitter INTENTIONALLY strips, computed by actually
    running its own strip functions and diffing -- not by guessing at
    shapes.

    This distinction matters. A shape-only whitelist ("allow anything that
    looks like <word> em-dash") would also swallow a genuine double-label
    bug, because a real bug and a legitimate label are structurally
    identical. Reconciling against what the code actually removed means the
    check can only be fooled if the splitter itself is self-consistently
    wrong."""
    import clause_splitter as CS
    from parser import tokenize_oracle

    removals = set()
    for line in tokenize_oracle(oracle_text):
        # ability-word flavor prefix ("Landfall — ", "Enrage — ")
        stripped = CS._strip_flavor_prefix(line)
        if stripped != line:
            removals.add(line[:len(line) - len(stripped)].strip())

        # chapter/tier label ("I, II — ", "9+ | ", "2—9 | ") -- the regex is
        # an alternation, so the body group differs per form; find whichever
        # body group actually matched rather than assuming group 2.
        m = CS._SAGA_CHAPTER.match(line)
        if m:
            body_start = next((m.start(g) for g in range(1, (m.re.groups or 0) + 1)
                               if m.group(g) is not None and g % 2 == 0), None)
            if body_start is not None:
                removals.add(line[:body_start].strip())

        # bullet marker + any mode label the bullet body carries
        if CS._mode_line_kind(line) == 'BULLET':
            body = line[1:].strip()
            removals.add(line[:len(line) - len(body)].strip())
            label, rest = CS._strip_mode_label(body)
            if label:
                removals.add(body[:len(body) - len(rest)].strip())
            # A parameter descriptor is captured as mode data, not as
            # clause text, so its absence from the clause list is correct.
            if _is_parameter_descriptor(body):
                removals.add(body.rstrip('.'))

        # per-mode cost markers ("+ {2}{B} — ", "{P}{P} — ")
        for pat in (CS._PLUS_MODE, CS._PIP_MODE):
            m = pat.match(line)
            if m:
                removals.add(line[:m.start(2)].strip())

    removals.discard('')
    return removals


_SEPARATORS = re.compile(r'[\s.,;:•()—\-]+')


def _legit_gap(gap, removals):
    """A gap is legitimate iff, after deleting every deliberate removal it
    contains, nothing but separator punctuation is left.

    Subtraction rather than equality because one gap routinely spans
    SEVERAL removals at once -- a bullet marker plus that bullet's own mode
    label ('• Cure Wounds —'), or a sentence-ending period plus the next
    line's ability word ('.\\nLandfall —'). Longest-first so a short removal
    can't eat a prefix of a longer one."""
    g = _SEPARATORS.sub('', gap)
    if not g:
        return True
    for r in sorted(removals, key=len, reverse=True):
        rn = _SEPARATORS.sub('', r)
        if rn:
            g = g.replace(rn, '')
    return not g


def check_coverage(corpus, verbose=False):
    """Which source characters does no clause account for? This is the check
    that finds SILENTLY DROPPED content -- text the pipeline neither
    represented nor complained about. Nothing else in the harness sees it:
    the crash sweep is happy, the spans that do exist are all valid, and
    coverage/confidence metrics report success."""
    from clause_splitter import split_card
    from parser import tokenize_oracle

    findings = []
    n = 0
    for card in H.cards_with_oracle(corpus):
        n += 1
        try:
            segs = split_card(card['oracle_text'], is_spell=H.is_spell(card))
        except Exception:
            continue

        spans = []
        for seg in segs:
            for c in seg.clauses:
                spans.append(c.text_span)
            if seg.choice:
                if seg.choice.header_span:
                    spans.append(seg.choice.header_span)
                for m in seg.choice.modes:
                    for c in m.clauses:
                        spans.append(c.text_span)
        removals = _deliberate_removals(card['oracle_text'])

        src = '\n'.join(tokenize_oracle(card['oracle_text']))
        # Coverage MASK, not an in-order walk. The splitter legitimately
        # emits clauses out of document order -- _TRAILING_TRIGGER_INLINE
        # hoists a delayed trigger ahead of the action it governs (Vizier
        # of Deferment, Hate Mirage), so a positional walk would report the
        # hoisted-over text as dropped when it is perfectly well
        # represented. Mark each span's characters covered wherever they
        # actually sit; whatever stays uncovered is genuinely unaccounted.
        covered = bytearray(len(src))
        for span in spans:
            if not span:
                continue
            start = 0
            while True:
                i = src.find(span, start)
                if i < 0:
                    break                       # unfindable spans are A2's job
                if not all(covered[i:i + len(span)]):
                    covered[i:i + len(span)] = b'\x01' * len(span)
                    break
                start = i + 1                   # already-claimed copy; try the next

        gaps, run = [], []
        for idx, ch in enumerate(src):
            if not covered[idx]:
                run.append(ch)
            elif run:
                gaps.append(''.join(run))
                run = []
        if run:
            gaps.append(''.join(run))

        for gap in gaps:
            if not _legit_gap(gap, removals):
                findings.append((card['name'], f"unaccounted text: {gap.strip()[:70]!r}"))

    return H.report("A3 source-coverage (dropped text)", findings, n, unit='cards',
                    examples=20 if verbose else 12)


def check_empty_modes(corpus):
    """A CHOICE container that emitted a mode with zero clauses has thrown
    that mode's entire text away. Three lines, and it catches whole-card
    data loss that every other metric reports as success."""
    from clause_splitter import split_card, _mode_line_kind as mode_line_kind
    from parser import tokenize_oracle
    findings = []
    n = 0
    for card in H.cards_with_oracle(corpus):
        try:
            segs = split_card(card['oracle_text'], is_spell=H.is_spell(card))
        except Exception:
            continue
        descriptors = sum(
            1 for line in tokenize_oracle(card['oracle_text'])
            if mode_line_kind(line) == 'BULLET'
            and _is_parameter_descriptor(line[1:].strip()))

        for seg in segs:
            if not seg.choice:
                continue
            total = len(seg.choice.modes)
            empty = [m.index for m in seg.choice.modes if not m.clauses]
            n += total
            # A container whose empty-mode count is fully explained by
            # parameter descriptors is correct by design (Wild Shape,
            # Genku), not a data loss.
            if empty and len(empty) > descriptors:
                tag = "ALL MODES EMPTY" if len(empty) == total else f"empty modes {empty}"
                findings.append((card['name'], f"{tag} (of {total})"))
    return H.report("A4 empty-mode", findings, n, unit='modes')


# ──────────────────────────────────────────────────────── A5: co-occurrence

def check_cooccurrence(corpus):
    findings = []
    n = 0
    for card, clauses in H.iter_pipeline_output(corpus):
        for cl in clauses:
            n += 1
            t, tags = cl.get('type'), cl.get('tags', {})
            name = card['name']

            if 'restriction_kind' in tags and 'restricted_action' not in tags:
                findings.append((name, "restriction_kind without restricted_action"))
            if isinstance(tags.get('event'), list) and not tags['event']:
                findings.append((name, "empty event list"))
            for key in ('phase', 'whose_turn'):
                if key in tags and t != 'TRIGGER':
                    findings.append((name, f"{key} on {t} (TRIGGER-only)"))
            if 'cost_components' in tags and t != 'COST':
                findings.append((name, f"cost_components on {t} (COST-only)"))
            if 'is_mana_ability' in tags and t != 'ACTION':
                findings.append((name, f"is_mana_ability on {t} (ACTION-only)"))
            # Documented rule: SELF's type is the source card's own type,
            # implicit, never restated.
            if tags.get('target_scope') == 'SELF' and 'target_type' in tags:
                findings.append((name, f"target_type with target_scope=SELF: {tags['target_type']!r}"))
    return H.report("A5 tag co-occurrence", findings, n, unit='clauses')


# ─────────────────────────────────────────────── A6: eventless TRIGGER

# The anaphoric TRIGGER idiom (tag_extractor.py's TRIGGER branch) that
# legitimately carries no event/target of its own -- mirrors CONDITION's
# "if you do". Excluded here for the same reason it's excluded from the
# pipeline's own event-matching: it isn't a missing event, it's a
# different kind of clause.
_ANAPHORIC_TRIGGER_NORM = {'when you do', 'when they do'}


def check_eventless_triggers(corpus):
    """A6: TRIGGER clauses with no `event` tag and no `phase` tag (i.e. not
    a phase trigger, not the anaphoric "when you do" idiom) -- a trigger
    that fired on SOMETHING but the pipeline never said what.

    UNLIKE A1-A5, this is NOT a zero-tolerance invariant and a nonzero
    count is not itself a bug report -- it's a REVIEW QUEUE, same spirit as
    corpus_review_queue.py's UNCLASSIFIED stratum but for a narrower, more
    dangerous blind spot that stratum cannot see.

    WHY THIS EXISTS: "Whenever one or more creatures you control attack"
    went unnoticed for the whole session before this one, not because
    nothing was extracted -- it had target_type/restriction from unrelated
    extraction logic, so `confidence` was RULE and the UNCLASSIFIED
    stratum never surfaced it. Only `event` itself was silently missing.
    corpus_review_queue's completeness signal (tags or values non-empty)
    cannot distinguish "fully correct" from "correct except for one
    specific expected field" -- this check targets exactly that gap for
    the one field where "trigger clause with nothing describing WHAT
    triggered it" is close to definitionally suspicious on its face,
    independent of what else the clause got right.

    Findings are grouped by normalized clause text (same template
    normalization as the review queue: numbers -> N, mana symbols -> {M})
    and sorted by instance count, not one finding per clause -- the point
    is to make new VERB/PATTERN gaps visible at a glance, not to enumerate
    every affected card. Expect a persistent nonzero baseline: several
    known, deliberately out-of-scope patterns live here on purpose (a
    keyword-action trigger tail -- "Whenever you scry"/"surveil"/"cycle"/...
    -- and "becomes tapped"/"becomes untapped", see
    clause_pipeline_known_issues.md). A count that GROWS beyond the
    documented baseline, or a new HIGH-COUNT signature appearing, is the
    signal to investigate -- not the raw nonzero total."""
    n = 0
    counts = Counter()
    examples = {}
    for card, clauses in H.iter_pipeline_output(corpus):
        for cl in clauses:
            if cl.get('type') != 'TRIGGER':
                continue
            n += 1
            tags = cl.get('tags', {})
            if 'event' in tags or 'phase' in tags:
                continue
            norm = normalize_text(cl.get('text_span', ''))
            if norm in _ANAPHORIC_TRIGGER_NORM:
                continue
            counts[norm] += 1
            examples.setdefault(norm, card['name'])

    findings = [(examples[norm], f"eventless TRIGGER x{count}: {norm!r}")
                for norm, count in counts.most_common()]
    return H.report("A6 eventless TRIGGER (review queue, not zero-tolerance)",
                     findings, n, unit='TRIGGER clauses', examples=30)


CHECKS = {
    'A1': ('schema/enum conformance', check_schema),
    'A2': ('span-is-substring', check_spans),
    'A3': ('source coverage', lambda c: check_coverage(c)),
    'A4': ('empty modes', check_empty_modes),
    'A5': ('tag co-occurrence', check_cooccurrence),
    'A6': ('eventless TRIGGER', check_eventless_triggers),
}


def main(argv):
    selected = list(CHECKS)
    gold_only = '--gold' in argv
    for arg in argv:
        if arg.startswith('--check'):
            selected = arg.split('=', 1)[1].split(',') if '=' in arg else selected
    corpus = H.load_corpus()
    if gold_only:
        # POSITIVE CONTROL: restrict to the 31 hand-verified gold cards.
        # Gold is ground truth, so any invariant that fires here is the
        # CHECK being wrong, not the pipeline. A harness that can't pass
        # its own known-good input has no business reporting on 29,601
        # cards it can't verify.
        names = {c['card'] for c in H.load_gold()['cards']}
        corpus = [c for c in corpus if c['name'] in names]
        print(f"[positive control] restricted to {len(corpus)} gold cards\n")
    rc = 0
    for key in selected:
        if key not in CHECKS:
            raise SystemExit(f"unknown check {key!r}; known: {sorted(CHECKS)}")
        rc |= CHECKS[key][1](corpus)
    return rc


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
