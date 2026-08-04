"""The zone-event lattice: how a PRODUCED event matches a CONSUMED one.

The clause pipeline emits flat event names (SACRIFICE, DIES, ...) and knows
nothing about how they relate -- deliberately, so `tag_extractor` stays
surface-faithful and auditable clause-by-clause against oracle text. This
module is where the relations live, and it is the ONLY place that reasons
about subsumption.

WHY IT EXISTS, measured rather than assumed. Three of the slice's events --
DIES, LEAVES_BATTLEFIELD, ETB -- have **zero genuine producers** in the whole
corpus. 157 candidate clauses were read end to end: every one is a false
positive (a duration, a trigger fragment, a count reference). MTG never
states dying or entering as an action a card PERFORMS; they are consequences
of sacrifice, destruction or damage. So a DIES/LTB/ETB consumer can never
acquire an inbound edge by matching surface text. The lattice is not a recall
optimisation -- it is the only path such an edge can take. Independently,
Commander Spellbook labels 62,434 variants `Infinite LTB` and only 3.2% of
their prose says "leaves the battlefield".

TWO RELATIONS, KEPT SEPARATE. Conflating them is the easy mistake.

  SUBSUMPTION (<=)  MATCHING. Within one family, by parameter unification
                    over a tuple. Producer P matches consumer C iff P <= C.
                    Reflexive, transitive, antisymmetric.

  ENTAILMENT (=>)   PRODUCTION. Cross-family, ONE-DIRECTIONAL. Emitting X
                    also causes Y. Not a matching rule -- a closure applied
                    to a producer's event set before matching.

Built as parameter unification over a tuple, NOT a type hierarchy, following
the two real engines: Forge has 147 flat trigger types and XMage ~300 flat
event types, and **neither has any hierarchy construct at all**. Both refine
a general event by predicate. Neither has a `Dies` event; both express it as
a zone change with a predicate on the origin zone.

DEVIATION FROM THE SESSION BRIEF, deliberate. The brief lists
`sacrifice => dies` as an ENTAILMENT edge citing CR 701.21a. Under the tuple
model that edge is redundant: SACRIFICE is
zone_change(BATTLEFIELD, GRAVEYARD, SACRIFICE) and DIES is
zone_change(BATTLEFIELD, GRAVEYARD, *), so sacrifice <= dies falls out of
unification for free. Encoding it a second time as an entailment would let
the same relation arrive through two mechanisms and blur what each means.
CR 701.21a is also not the authority for sacrifice=>dies -- it says
sacrificing does NOT destroy, which is the authority for their DISJOINTNESS
(T2). It is cited there instead.

Verbatim CR, for the tests:
  700.4   "The term *dies* means 'is put into a graveyard from the
           battlefield.'"
  603.6c  "Leaves-the-battlefield abilities trigger when a permanent moves
           from the battlefield to another zone [...]"
  400.7   "An object that moves from one zone to another becomes a new object
           with no memory of, or relation to, its previous existence."
  701.21a "To sacrifice a permanent, its controller moves it from the
           battlefield directly to its owner's graveyard. [...] Sacrificing a
           permanent doesn't destroy it, so regeneration or other effects
           that replace destruction can't affect this action."
  701.8a  "To destroy a permanent, move it from the battlefield to its
           owner's graveyard."
  603.10a "Some zone-change triggers look back in time. These are
           leaves-the-battlefield abilities, abilities that trigger when a
           player sacrifices a permanent, abilities that trigger when a card
           leaves a graveyard [...]"
  120.3a  "Damage dealt to a player by a source without infect causes that
           player to lose that much life."

CR 603.10a is WotC classifying sacrifice as a zone-change trigger in their
own words; that is the external authority for modelling it this way rather
than as its own primitive.
"""
from collections import namedtuple

# ─────────────────────────────────────────────────────────────── the tuple

ANY = '*'

#: A zone-change event. `origin`/`destination` are zones, `cause` is HOW the
#: move happened. ANY is the unification wildcard -- a general event leaves a
#: parameter open and a specific one binds it.
#:
#: `object` and `agent` from the brief's five-tuple are deliberately NOT
#: modelled yet. Nothing in the current clause vocabulary populates them
#: (there is no owner sub-field on `zone`, per clause_gold_v1.json's own
#: note), so including them would be three empty columns pretending to be
#: structure. Add them when a consumer needs them.
ZoneChange = namedtuple('ZoneChange', 'origin destination cause')

BATTLEFIELD, GRAVEYARD, HAND, LIBRARY, EXILE, STACK, NOWHERE = (
    'BATTLEFIELD', 'GRAVEYARD', 'HAND', 'LIBRARY', 'EXILE', 'STACK', 'NOWHERE')

SACRIFICED, DESTROYED, DISCARDED, MILLED, CREATED = (
    'SACRIFICED', 'DESTROYED', 'DISCARDED', 'MILLED', 'CREATED')

#: Flat pipeline event name -> lattice term. Only ZONE events appear here;
#: everything else is an atom and relates only by entailment.
#:
#: Note DISCARD lands in this table on purpose. It is
#: zone_change(HAND, GRAVEYARD), so DISCARD <= PUT_INTO_GRAVEYARD falls out
#: -- a discard outlet feeds a "whenever a card is put into a graveyard"
#: payoff. The flat vocabulary could not express that at all.
ZONE_TERMS = {
    'SACRIFICE':          ZoneChange(BATTLEFIELD, GRAVEYARD, SACRIFICED),
    # DESTROY is deliberately ABSENT from this table -- see _DESTROY_IS_NOT_A_ZONE_TERM.
    'DIES':               ZoneChange(BATTLEFIELD, GRAVEYARD, ANY),
    'LEAVES_BATTLEFIELD': ZoneChange(BATTLEFIELD, ANY,       ANY),
    'PUT_INTO_GRAVEYARD': ZoneChange(ANY,         GRAVEYARD, ANY),
    'LEAVES_GRAVEYARD':   ZoneChange(GRAVEYARD,   ANY,       ANY),
    'DISCARD':            ZoneChange(HAND,        GRAVEYARD, DISCARDED),
    'MILL':               ZoneChange(LIBRARY,     GRAVEYARD, MILLED),
    'ETB':                ZoneChange(ANY,         BATTLEFIELD, ANY),
    # The PRODUCER form of the same event. Deliberately an identical term:
    # "return it to the battlefield" and "whenever a creature enters" are the
    # same zone change seen from the two ends, so they must unify exactly.
    # Keeping them as separate NAMES lets tag_extractor stay surface-faithful
    # (it tags the words the card used) while this table does the equating.
    'PUT_ONTO_BATTLEFIELD': ZoneChange(ANY,       BATTLEFIELD, ANY),
    'EXILE':              ZoneChange(ANY,         EXILE,     ANY),
    'ZONE_CHANGE':        ZoneChange(ANY,         ANY,       ANY),   # CR 400.7 top
}


_DESTROY_IS_NOT_A_ZONE_TERM = """
DESTROY is an ATOM, not a zone term, and T3 forced the correction.

The first version of this table had DESTROY = zone_change(BATTLEFIELD,
GRAVEYARD, DESTROYED), which reads naturally from CR 701.8a ("to destroy a
permanent, move it from the battlefield to its owner's graveyard") and is
WRONG. A ZoneChange term ASSERTS THAT THE MOVE HAPPENED. Destroy is an
ATTEMPT: indestructible, regeneration, or a replacement to exile all stop
the move.

The symptom was exact and is why T3 exists. With DESTROY as a zone term,
`subsumes('DESTROY', 'DIES')` unified to True all by itself, so the
Rest-in-Peace interceptor could not prevent the match -- subsumption reached
the death without ever consulting the defeasible edge. That is Forge's bug
(it fires `Destroyed` BEFORE the move) reproduced exactly. XMage is right:
`DESTROYED_PERMANENT` fires only inside a successful moveToZone(GRAVEYARD).

Modelling it as an atom with a DEFEASIBLE entailment to DIES says the true
thing: a destroy is an event in its own right, it usually causes a death,
and whether it does is game state that card text cannot settle.

This also refines the brief's T2 wording. Sacrifice and destroy are indeed
DISJOINT -- but they are not siblings in the zone tree, because destroy is
not in that tree at all. Sacrifice is a completed move; destroy is an
attempt at one. Disjointness still holds in both directions, which is what
T2 actually tests.
"""


def term_for(event_name):
    """The lattice term for a flat event name, or None if it is an atom."""
    return ZONE_TERMS.get(event_name)


# ──────────────────────────────────────────────────────────── subsumption

def _param_subsumes(specific, general):
    """One parameter. ANY on the GENERAL side accepts anything; ANY on the
    SPECIFIC side does not, because an unbound producer is not evidence for
    a bound consumer -- "something moved somewhere" must NOT satisfy a
    consumer that asked specifically for a death."""
    return general == ANY or specific == general


def subsumes(producer, consumer):
    """True iff PRODUCER's event satisfies CONSUMER's requirement.

    Direction is the thing to get right: the SPECIFIC event subsumes into
    the GENERAL requirement, so a sacrifice (very specific) satisfies a
    leaves-the-battlefield consumer (very general), never the reverse.

    Both arguments are flat event NAMES.
    """
    p, c = term_for(producer), term_for(consumer)
    if p is None or c is None:
        # Atoms match only themselves. Entailment is applied separately, by
        # closure over the producer's set, not smuggled in here.
        return producer == consumer
    return all(_param_subsumes(a, b) for a, b in zip(p, c))


# ───────────────────────────────────────────────────────────── entailment

#: (produced, also_produced, cr, defeasible). ONE-DIRECTIONAL.
#:
#: Deliberately NOT learned from the Spellbook corpus. Mining
#: P(label | prose event) does recover the real edges (DIES=>LTB at 0.975,
#: SACRIFICE=>DIES at 0.820) but it ALSO yields DIES=>SACRIFICE at the
#: highest lift in the table (2.02), which is backwards -- dying does not
#: entail sacrificing. Inside an infinite loop everything co-occurs with
#: everything, so co-occurrence is directionless. Vocabulary from the corpus;
#: edges and DIRECTION from the Comprehensive Rules.
ENTAILMENTS = [
    # A token being created is the only way a card genuinely CAUSES an ETB.
    # This edge is why ETB needs no surface producer: measured, 0 of 23
    # apparent ETB producers are real.
    ('TOKEN_CREATED', 'ETB', 'token creation puts a new object onto the battlefield', False),

    # CR 120.3a. Damage to a PLAYER causes life loss. Defeasible only in the
    # infect/wither case, which is not modelled yet -- flagged, not silently
    # asserted.
    ('DAMAGE_DEALT', 'LIFE_LOST', 'CR 120.3a', True),

    # The same event seen from its two ends. `PUT_ONTO_BATTLEFIELD` and `ETB`
    # get to be an IDENTICAL ZoneChange term for exactly this reason; damage is
    # not a zone change, so it cannot unify in the tuple and needs an edge.
    #
    # DEFEASIBLE for a TARGETING reason, not a rules one. That a source dealing
    # damage means something is dealt damage is definitional. That it is dealt
    # to THIS partner is a choice made in play -- Fire Covenant can aim
    # anywhere -- so the chain is reported CONDITIONAL, never established.
    ('DAMAGE_DEALT', 'DAMAGE_TAKEN',
     'CR 120.1, but whether the consumer is the object dealt damage is game '
     'state rather than card text',
     True),

    # CR 506.5 / 509.1h. A creature declared as an attacker deals its combat
    # damage in the combat damage step -- unless it is blocked, removed first,
    # or has no power. Same shape as DAMAGE_DEALT => LIFE_LOST above: the usual
    # consequence, with game state holding the exceptions, so DEFEASIBLE.
    #
    # This is the edge that makes the combat family reachable at all. ATTACKS
    # has 0 surface producers in 29,601 cards (the DIES/ETB situation from the
    # module docstring) and acquires them only from the extra-combat capability
    # in chain_detector; COMBAT_DAMAGE_DEALT has none either, and is the more
    # commonly consumed of the two. Without this edge an extra-combat card
    # reaches attack triggers but not combat-damage triggers, which is 10 of
    # the 38 certified pairs it should reach rather than all 38
    # (`combat_vocab_prediction_v1.md`).
    ('ATTACKS', 'COMBAT_DAMAGE_DEALT',
     'CR 506.5 / 509.1h, but only if unblocked and still on the battlefield',
     True),

    # CR 701.8a says destroy MOVES the permanent to the graveyard, but the
    # move can fail: indestructible, regeneration, or a replacement to exile.
    # XMage fires DESTROYED_PERMANENT only inside a successful
    # moveToZone(GRAVEYARD); Forge fires it before the move and is wrong.
    # DEFEASIBLE, and T3 is the test that it stays that way.
    ('DESTROY', 'DIES', 'CR 701.8a, but only if the move lands', True),
]

#: Entailments whose truth depends on game state the card text alone cannot
#: settle. A chain that relies on one of these is reported as CONDITIONAL,
#: never as established.
DEFEASIBLE = {(a, b) for a, b, _, d in ENTAILMENTS if d}


# ───────────────────────────────────────────────── replacement interceptors

#: A replacement effect that REDIRECTS a zone change. Rest in Peace is
#: Interceptor(GRAVEYARD, EXILE): anything heading for a graveyard goes to
#: exile instead.
Interceptor = namedtuple('Interceptor', 'destination replacement')

#: Redirect to a destination no consumer can name -- used when a replacement
#: stops the move without naming a new zone.
VOID = 'VOID'


def redirect(event_name, interceptors):
    """Apply zone redirects to one produced event, returning a term.

    Interception operates on the DESTINATION, not on named edges, and that
    is the whole point. Under Rest in Peace a sacrificed creature still
    LEAVES THE BATTLEFIELD but never reaches a graveyard, so:
        sacrifice still satisfies a leaves-the-battlefield consumer
        sacrifice NO LONGER satisfies a dies consumer
    An edge-suppression model cannot express that split, because `dies` is
    reached from `sacrifice` by SUBSUMPTION rather than by an edge. This is
    the real ruling, not a simplification -- CR 700.4 defines dying as being
    put into a GRAVEYARD from the battlefield, and if the card is exiled
    instead it never happened.
    """
    term = term_for(event_name)
    if term is None:
        return None
    for icept in interceptors:
        if _param_subsumes(term.destination, icept.destination):
            term = term._replace(destination=icept.replacement)
    return term


def entailed(events, interceptors=()):
    """Close a producer's event set under entailment.

    Interception is NOT applied here, deliberately. It acts on the
    DESTINATION of a zone term (see `redirect`), not on edges, so that a
    single mechanism covers both the entailment route (destroy => dies) and
    the subsumption route (sacrifice <= dies). An edge-suppression model
    handled only the first, and under Rest in Peace a SACRIFICED creature
    must also stop satisfying a dies consumer while still satisfying a
    leaves-the-battlefield one. `interceptors` is accepted and ignored so
    callers need not special-case it.
    """
    out = set(events)
    changed = True
    while changed:                       # transitive closure; the edge set is
        changed = False                  # tiny, so a fixpoint loop is fine
        for src, dst, _, _ in ENTAILMENTS:
            if src in out and dst not in out:
                out.add(dst)
                changed = True
    return out


def _term_subsumes(p, c):
    return p is not None and c is not None and all(
        _param_subsumes(a, b) for a, b in zip(p, c))


def matches(produced_events, consumed_event, interceptors=()):
    """Does any produced event satisfy this consumer, after entailment
    closure and zone redirection?"""
    c = term_for(consumed_event)
    for e in entailed(produced_events, interceptors):
        if c is None:
            if e == consumed_event:
                return True
            continue
        if _term_subsumes(redirect(e, interceptors), c):
            return True
    return False


def explain(produced_events, consumed_event, interceptors=()):
    """Why a match held -- the producing event and whether entailment was
    needed. Returns None when nothing matches.

    A detector that cannot say WHY it fired is not an explanation engine,
    which is the stated bar for this whole line of work.
    """
    direct = {e for e in produced_events if subsumes(e, consumed_event)}
    if direct:
        return {'via': sorted(direct)[0], 'entailed': False, 'defeasible': False}
    for e in entailed(produced_events, interceptors) - set(produced_events):
        if subsumes(e, consumed_event):
            src = next((a for a, b, _, _ in ENTAILMENTS
                        if b == e and a in produced_events), None)
            return {'via': e, 'entailed': True, 'from': src,
                    'defeasible': (src, e) in DEFEASIBLE}
    return None
