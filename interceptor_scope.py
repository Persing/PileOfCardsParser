"""GLOBAL vs SCOPED classification for graveyard-redirecting replacements.

This is the one place where a wrong call breaks T3 silently on real data
while the unit test stays green, so it is separated out and validated
against every instance in the corpus rather than being inlined.

THE DISTINCTION. A replacement that redirects a zone change only defeats
`destroy => dies` (and `sacrifice <= dies`) if it applies to an ARBITRARY
object in the chain:

  GLOBAL  Rest in Peace -- "If a card or token would be put into a graveyard
          from anywhere, exile it instead." Any creature dying anywhere is
          exiled instead, so no death trigger in the chain fires.

  SCOPED  Toshiro Umezawa -- "If that spell would be put into a graveyard,
          exile it instead." Applies only to the one spell this card just
          referred to. It cannot intercept some other creature's death, and
          treating it as global would wrongly kill real chains.

Measured: 159 such clauses corpus-wide, all typed REPLACEMENT. The subject
of the `if ... would` is what separates them, and the scoped markers are
strikingly regular:

  anaphoric      that spell (35), that creature (25), those spells, it
  "this way"     a creature dealt damage this way (13), a spell cast this
                 way (7) -- scoped to an action THIS card just took
  self           the card's own name (6), this creature (6)
  attachment     enchanted land/creature
  definite       "the creature an opponent controls" -- a prior target

versus global ones, which use a BARE INDEFINITE with no scoping phrase:
a card (8), a creature an opponent controls (10), a card or token (3),
a permanent, another creature, an instant or sorcery card.

Being wrong in the two directions costs different things, and that
asymmetry sets the default. Calling a SCOPED clause global suppresses real
chains -- silent false negatives, invisible in an FP measurement. Calling a
GLOBAL clause scoped produces a chain that does not work in play -- a false
positive, which the eval's FP rate DOES catch. So when the subject is
unrecognised this returns SCOPED (the conservative, measurable-error side)
and the validator reports the residue rather than hiding it.
"""
import re

GLOBAL, SCOPED = 'GLOBAL', 'SCOPED'

#: The subject noun phrase of an `if ... would` replacement.
_SUBJECT = re.compile(r'\b(?:if|whenever|when)\s+(.{0,60}?)\s+would\b', re.I)

#: Any of these in the subject means the clause is talking about a SPECIFIC
#: object it has already identified, not about objects in general.
_SCOPED_MARKERS = (
    re.compile(r'\bthat\b', re.I),            # that spell / that creature
    re.compile(r'\bthose\b', re.I),           # those spells
    re.compile(r'\bthis\b', re.I),            # this creature / this way
    re.compile(r'\bit\b', re.I),              # bare anaphor
    re.compile(r'\bthem\b', re.I),
    re.compile(r'\bthe\b', re.I),             # definite -> a prior referent
    re.compile(r'\benchanted\b', re.I),       # scoped to the aura's target
    re.compile(r'\bequipped\b', re.I),
    re.compile(r'\bSelfcardname\b', re.I),    # the card's own masked name
    re.compile(r'\bcast this way\b', re.I),
    re.compile(r'\bdealt damage by\b', re.I),
)

#: A redirect only matters to this slice if it moves things AWAY from the
#: graveyard (or stops a death outright).
_REDIRECTS_GRAVEYARD = re.compile(
    r'\bwould (?:be put into|die|be destroyed)\b', re.I)
_HAS_REPLACEMENT = re.compile(r'\binstead\b', re.I)


def is_graveyard_redirect(text):
    """Does this clause replace a graveyard-bound move at all?"""
    return bool(_REDIRECTS_GRAVEYARD.search(text) and _HAS_REPLACEMENT.search(text))


def _self_reference(subject, card_name):
    """Does the subject name the card itself, including by SHORT FORM?

    clause_pipeline masks only the FULL card name, so a legendary card whose
    oracle text uses the customary short form slips through unmasked:
    Darigaaz Reincarnated says "If Darigaaz would die", Kumano, Master
    Yamabushi says "dealt damage by Kumano". The surviving bare proper noun
    carries none of the anaphoric markers, so it reads as a generic
    indefinite and the clause is misclassified GLOBAL.

    That is the DANGEROUS direction. A self-referential replacement wrongly
    treated as global suppresses real chains -- silent false NEGATIVES,
    which an FP rate cannot see. Caught by validate_interceptor_scope.py on
    its first run.

    The short form is the name up to the first comma, and its leading token
    (Scryfall's own convention for legendary names: "Kumano, Master
    Yamabushi" -> "Kumano").
    """
    if not card_name:
        return False
    head = card_name.split(',')[0].strip()
    candidates = {head, head.split()[0]} if head else set()
    return any(re.search(r'\b%s\b' % re.escape(c), subject, re.I)
               for c in candidates if len(c) > 2)


def classify(text, card_name=None):
    """GLOBAL, SCOPED, or None when the clause is not a graveyard redirect.

    `text` should be the clause span with the card's own name already masked
    (which is how clause_pipeline emits it internally) -- otherwise a card
    named e.g. "That Which Was Taken" would read as anaphoric. Pass
    `card_name` too so short-form self-reference is caught; see
    `_self_reference`.
    """
    if not is_graveyard_redirect(text):
        return None
    m = _SUBJECT.search(text)
    if not m:
        # No `if X would` frame at all. Conservative side: SCOPED.
        return SCOPED
    subject = m.group(1)
    if _self_reference(subject, card_name):
        return SCOPED
    for marker in _SCOPED_MARKERS:
        if marker.search(subject):
            return SCOPED
    return GLOBAL


def interceptors_for(clauses, card_name=None):
    """The GLOBAL interceptors implied by a card's clauses.

    Returns a list of event_lattice.Interceptor. Only REPLACEMENT clauses
    are considered -- an ACTION that happens to contain "instead" is not a
    continuous replacement effect.
    """
    from event_lattice import Interceptor, GRAVEYARD, EXILE
    out = []
    for cl in clauses:
        if cl.get('type') != 'REPLACEMENT':
            continue
        if classify(cl.get('text_span', ''), card_name) == GLOBAL:
            out.append(Interceptor(GRAVEYARD, EXILE))
    return out
