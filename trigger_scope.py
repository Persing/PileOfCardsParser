"""SELF vs OTHER subject scope for event-bearing TRIGGER clauses.

WHY THIS EXISTS. `chain_detector` unions every trigger's event into
`Profile.consumes` with no notion of *whose* event it is. At tuple scale that
is mostly harmless. At deck scale it is not: 49% of the corpus's 11,443
event-bearing TRIGGER clauses are self-referential, and for ETB the split is
3,765 self against 354 other-referential. Every ETB producer in a deck
therefore draws an edge into every self-ETB card, which is a large spurious
bipartite block that dominates the adjacency.

THE DISTINCTION is the one section 5 #9 of the handoff already named -- MTG's
own templating:

  SELF   `When this creature enters` -- the subject is this card. Fires once,
         on its own entry.
  OTHER  `Whenever a/another creature you control dies` -- the subject is some
         other object, so another card in the deck can cause it.

WHAT THIS IS NOT. "Self-referential" does not mean "unreachable". A self-ETB
creature is genuinely triggered by a reanimator, because reanimation MOVES
that very card onto the battlefield:

    Animate Dead -> Massacre Wurm (ETB)   real -- the Wurm itself is returned
    Krenko, Mob Boss -> Massacre Wurm     spurious -- a goblin TOKEN entering
                                          is a new object, not the Wurm

So the scope lives here and the consequence lives in `chain_detector.detect`,
which refuses only NEW-OBJECT producers against a SELF consumer. Deleting
self-scoped consumers outright would remove the reanimation edge, which is
the interaction an aristocrats deck is built on.

DEFAULT DIRECTION. Unrecognised subjects return OTHER, which keeps the edge.
The asymmetry is the same one `interceptor_scope` reasons about, pointing the
other way: a SELF clause wrongly called OTHER leaves a spurious edge, which
the eval's FP rate DOES measure; an OTHER clause wrongly called SELF deletes a
real edge, a silent false negative an FP rate cannot see. 27% of these clauses
are player- or game-referential (`Whenever you gain life`) with no object
subject at all, and defaulting those to SELF would delete them wholesale.
"""
import re

SELF, OTHER = 'SELF', 'OTHER'

#: Nouns that can follow "this" as the trigger's own subject. Deliberately
#: excludes `turn`, `way`, `combat` and `mana`: "this turn" is a time rider and
#: "dealt damage this way" an anaphor, neither is a subject. Measured against
#: the corpus census of `this <noun>` in trigger spans -- creature 4,959,
#: enchantment 291, aura 239, artifact 169, land 150, equipment 102,
#: vehicle 97, spell 95, card 74.
_SELF_NOUNS = (r'creature|enchantment|aura|artifact|land|equipment|vehicle|'
               r'spell|card|permanent|token|planeswalker|battle|saga|class|'
               r'case|spacecraft')

_THIS_SELF = re.compile(r'\bthis\s+(?:%s)\b' % _SELF_NOUNS, re.I)

#: An alternative subject that is NOT this card, even when "this <noun>" also
#: appears. `Whenever this creature or another Ally you control enters` and
#: `Whenever this creature or equipped creature attacks` both watch other
#: objects, so both are OTHER.
#:
#: `one or more` earns its place: dropping it flipped 10 clauses to SELF and
#: four of those were wrong, in the direction that silently deletes edges.
#:
#: `other` is matched only as `other THAN`, which is the exclusion form -- it is
#: what stops `Whenever an equipped creature you control other than <self>
#: attacks` reading as self-referential. Bare `other` was too broad: battalion
#: reads `Whenever this creature AND at least two other creatures attack`, a
#: CONJUNCTION in which this creature is still required, so the trigger is
#: self-gated and no other card can drive it. That distinction came from the
#: parallel fp-autopsy branch, whose classifier got these 26 clauses right and
#: this one did not; measured by corpus-wide classification diff, all 26 flips
#: were battalion and nothing else moved.
_OTHER_SUBJECT = re.compile(
    r'\banother\b|\bone or more\b|\bother\s+than\b|'
    r'\b(?:enchanted|equipped)\s+(?:creature|land|permanent|player|artifact)\b',
    re.I)


def _self_name(span, card_name):
    """Does the span name the card itself, by SHORT form, unmasked?

    1,237 trigger spans (11%) do -- `When Greta enters`, `When Toluz dies`,
    `Whenever Wasp attacks`. `clause_pipeline` masks only the FULL name, and
    oracle text uses the customary short form, so nothing is masked at all in
    practice. Without this they read as generic proper nouns and classify
    OTHER, which is the direction that keeps spurious edges.

    Same trap and same short-form derivation as
    `interceptor_scope._self_reference`, with one difference: the match here is
    CASE-SENSITIVE. That module compares against the ≤60-character subject of
    an `if ... would` frame and is unaffected (measured: 0 clauses); a whole
    trigger span is not so lucky. Case-insensitive matching had `Don Andres`
    hit "you don't own", `The Ozolith` hit "leaves the battlefield",
    `Mana Web` hit "tapped for mana", `Artifact Possession` hit "enchanted
    artifact" and `Turn Inside Out` hit "this turn" -- 12 clauses, all of them
    genuine OTHER wrongly called SELF. Card names are capitalised in oracle
    text and these common nouns are not, so case alone separates them.
    """
    if not card_name:
        return False
    head = card_name.split(',')[0].strip()
    if not head:
        return False
    candidates = {head, head.split()[0]}
    return any(re.search(r'\b%s\b' % re.escape(c), span)
               for c in candidates if len(c) > 2)


def subject_scope(span, card_name=None):
    """SELF or OTHER for one TRIGGER clause's span.

    Order matters: an alternative subject wins over `this <noun>`, because
    `this creature or another creature` watches both.
    """
    if _OTHER_SUBJECT.search(span):
        return OTHER
    if _THIS_SELF.search(span):
        return SELF
    if _self_name(span, card_name):
        return SELF
    return OTHER
