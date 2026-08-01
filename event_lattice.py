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


def entailed(events, interceptors=()):
    """Close a producer's event set under entailment.

    `interceptors` are replacement effects that break specific edges -- see
    `intercepts`. A broken edge is DROPPED, not marked: if Rest in Peace is
    on the battlefield, a destroy simply does not produce a death, and a
    death-trigger payoff must not fire. That is T3.
    """
    out = set(events)
    changed = True
    while changed:                       # transitive closure; the edge set is
        changed = False                  # tiny, so a fixpoint loop is fine
        for src, dst, _, _ in ENTAILMENTS:
            if src in out and dst not in out and (src, dst) not in interceptors:
                out.add(dst)
                changed = True
    return out


def matches(produced_events, consumed_event, interceptors=()):
    """Does any produced event satisfy this consumer, directly or by
    entailment then subsumption?"""
    for e in entailed(produced_events, interceptors):
        if subsumes(e, consumed_event):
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
