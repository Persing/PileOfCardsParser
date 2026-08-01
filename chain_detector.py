"""Producer -> consumer chain detection over a set of cards.

Consumes clause-pipeline output and `event_lattice`; contains no vocabulary
of its own. A card's PROFILE is what it produces, what it consumes, and any
global replacement it puts on the board.

TWO CRITERIA, REPORTED SEPARATELY, because they are not the same claim and
they have very different false-positive profiles:

  LINKED  some card's producer satisfies another card's consumer. A single
          edge. Necessary for a combo and nowhere near sufficient -- any
          sac outlet plus any death trigger is "linked", and there are
          thousands of each.

  CYCLE   the edges close a loop, so the chain feeds itself. This is what
          Commander Spellbook's "Infinite <X>" labels actually assert, and
          it is the criterion the go/no-go should be read against.

Collapsing the two would let a large LINKED recall stand in for combo
detection while the FP rate quietly came from single edges. Both numbers are
emitted so the difference stays visible.

GUARDRAILS, per T5 and Spellbook's own prior art (DEFAULT_CARD_LIMIT=5,
DEFAULT_VARIANT_LIMIT=10000): the cycle walk is iterative with a hard step
cap. A cycle is the FINDING, not an error -- detect it, name the pumped
event, stop. An unbounded loop inside the cycle DETECTOR is the one failure
this design exists to prevent.
"""
import re
from collections import namedtuple

import corpus_harness as H
from clause_pipeline import process_card, _NAME_SENTINEL
from event_lattice import matches, explain
from interceptor_scope import interceptors_for

#: What one card contributes to a chain.
#:  produces  -- events its COST/ACTION clauses emit
#:  consumes  -- events its TRIGGER clauses listen for
#:  batch     -- consumers written "one or more X", which fire ONCE for a
#:               simultaneous set rather than per object (T4). Carried as a
#:               separate axis, never as an event subtype.
Profile = namedtuple('Profile',
                     'name produces consumes batch interceptors '
                     'mana_out mana_in untaps needs_untap')

Edge = namedtuple('Edge', 'src dst event via entailed defeasible kind')

# ─────────────────────────────────────────── the SECOND edge type: resources
#
# Every edge so far has been EVENT -> TRIGGER: something happens, something
# else listens. Mana loops do not close that way and the corpus says so
# loudly -- 4,552 `{T}` costs against 150 tap-family TRIGGER consumers. The
# canonical infinite-mana engine is
#
#     Basalt Monolith        {T}: Add {C}{C}{C}          (3 out, needs untap)
#     Rings of Brighthearth  {3}: untap target artifact  (3 in, untaps)
#
# and NOTHING in it is a triggered ability. The loop closes because the mana
# one card PRODUCES PAYS the other's activation COST, and because the untap
# RE-ENABLES a tapped source. Those are two relations the event graph cannot
# express at all, so they are added as distinct edge KINDS rather than
# smuggled in as pseudo-events.
#
#   RESOURCE  A's mana output covers B's mana cost
#   ENABLE    A untaps, and B has a {T} cost that untapping refreshes
#
# Every Edge now carries `kind`, so a cycle can be attributed to the relation
# that actually carried it instead of all three being reported as one number.
EDGE_EVENT, EDGE_RESOURCE, EDGE_ENABLE = 'event', 'resource', 'enable'

_MANA_SYMBOL = re.compile(r'\{([WUBRGCS]|[0-9]+|X)\}')
_ADD_MANA = re.compile(r'\badds?\b', re.I)
_UNTAP_VERB = re.compile(r'\buntaps?\b', re.I)


def _mana_value(text):
    """Total mana denoted by the symbols in a span. {2} counts 2, {G} counts
    1, {X} counts 0 -- X is unknowable from card text and counting it as
    anything else would invent resources."""
    total = 0
    for sym in _MANA_SYMBOL.findall(text):
        if sym.isdigit():
            total += int(sym)
        elif sym != 'X':
            total += 1
    return total

PRODUCER_TYPES = ('COST', 'ACTION')
CONSUMER_TYPES = ('TRIGGER',)

#: Matches T5's discipline: bound the walk, do not trust the graph to be small.
DEFAULT_STEP_LIMIT = 4096


def _events(tag_value):
    if not tag_value:
        return []
    return tag_value if isinstance(tag_value, list) else [tag_value]


#: Text a card GRANTS to another object: `... has "{1}{U}: do a thing"`.
_GRANTED = re.compile(r'["“]([^"“”]{8,})["”]')


def _granted_capabilities(oracle_text, name, is_spell):
    """Events contributed by abilities this card GRANTS to other objects.

    ATTRIBUTION vs CAPABILITY -- these are different questions and the
    pipeline deliberately answers only the first. `strip_granted_ability_text`
    stops the outer clause claiming the grantee's events, which is right: in
    `Creatures you control have "When this creature dies, draw a card"` the
    death belongs to the creature, not to the enchantment.

    But the enchantment is still WHY that ability exists on the board, and a
    chain detector asking "can these cards loop?" must see it. Deadeye
    Navigator is the case that forced this: its entire engine is a blink
    ability it GRANTS (`each of those creatures has "{1}{U}: Exile this
    creature, then return it to the battlefield"`), so it profiled as P=[]
    C=[] -- no producers at all -- while being one of the most common combo
    pieces in the eval set.

    Handled HERE rather than in tag_extractor on purpose. The emitter stays
    surface-faithful and clause-by-clause auditable against oracle text;
    capability is a property of the CARD, which is what a Profile models.

    The quoted text is re-run through the full pipeline as if it were its own
    oracle text, so a granted ability is parsed by exactly the same five
    stages as a printed one -- no second, divergent parser.
    """
    produces, consumes = set(), set()
    for m in _GRANTED.finditer(oracle_text):
        inner = m.group(1).strip()
        try:
            sub = process_card(inner, is_spell=is_spell, card_name=name)
        except Exception:
            continue          # a fragment that will not parse is not a crash
        for cl in sub:
            evs = _events(cl.get('tags', {}).get('event'))
            if not evs:
                continue
            if cl['type'] in PRODUCER_TYPES:
                produces.update(evs)
            elif cl['type'] in CONSUMER_TYPES:
                consumes.update(evs)
    return produces, consumes


#: Keyword abilities that ARE whole engines, expanded to (consumes, produces).
#:
#: The pipeline tags these correctly as `keyword: persist` and emits no
#: events, which is right -- the keyword IS what the card says, and inventing
#: events at tag time would break surface-faithfulness. But each of these
#: keywords is defined by the CR as a fixed trigger-plus-effect pair, so the
#: capability is fully determined and belongs in the profile.
#:
#: Putrid Goblin is the motivating case: it profiled P=[] C=[] and is a
#: standard persist combo piece. Each expansion below is the keyword's CR
#: reminder text, nothing inferred:
#:
#:   persist  702.79a  "When this permanent dies, if it had no -1/-1 counters
#:                      on it, return it to the battlefield under its owner's
#:                      control with a -1/-1 counter on it."
#:   undying  702.92a  same shape with a +1/+1 counter
#:   evoke    702.74a  "...you may cast this card by paying its evoke cost.
#:                      If you do, it's sacrificed when it enters."
#:   exploit  702.110a "When this creature enters, you may sacrifice a
#:                      creature."
#:   modular  702.43a  "When this creature dies, you may put a +1/+1 counter
#:                      on target artifact creature for each +1/+1 counter on
#:                      this creature."
#:
#: DELIBERATELY NOT INCLUDED: keywords whose expansion needs game state the
#: card text cannot settle, or that are pure statics (flying, trample,
#: hexproof). Only self-contained trigger+effect pairs qualify.
KEYWORD_ENGINES = {
    'persist': ({'DIES'}, {'PUT_ONTO_BATTLEFIELD'}),
    'undying': ({'DIES'}, {'PUT_ONTO_BATTLEFIELD'}),
    'evoke':   ({'ETB'},  {'SACRIFICE'}),
    'exploit': ({'ETB'},  {'SACRIFICE'}),
    'modular': ({'DIES'}, set()),
}


def profile_card(card):
    """Build one card's Profile from live pipeline output."""
    name = card['name']
    clauses = process_card(card['oracle_text'], is_spell=H.is_spell(card),
                           card_name=name)
    produces, consumes, batch = set(), set(), set()
    mana_out = mana_in = 0
    untaps = needs_untap = False
    g_prod, g_cons = _granted_capabilities(card['oracle_text'], name,
                                           H.is_spell(card))
    produces |= g_prod
    consumes |= g_cons
    for cl in clauses:
        span = cl.get('text_span', '')
        if cl['type'] == 'ACTION':
            if _ADD_MANA.search(span):
                mana_out = max(mana_out, _mana_value(span))
            if _UNTAP_VERB.search(span):
                untaps = True
        elif cl['type'] == 'COST':
            v = _mana_value(span)
            # cheapest activation is the one a loop has to afford
            mana_in = v if mana_in == 0 else min(mana_in, v)
            if '{T}' in span:
                needs_untap = True
        evs = _events(cl.get('tags', {}).get('event'))
        if not evs:
            continue
        if cl['type'] in PRODUCER_TYPES:
            produces.update(evs)
        elif cl['type'] in CONSUMER_TYPES:
            consumes.update(evs)
            # "Whenever ONE OR MORE creatures die" -- a batch consumer.
            span = cl.get('text_span', '')
            if 'one or more' in span.lower():
                batch.update(evs)
    # Keyword abilities that are whole engines (persist, undying, evoke,
    # exploit, modular). Same layer and same reasoning as granted abilities:
    # the emitter correctly tags `keyword: persist` and invents no events;
    # the CAPABILITY that keyword confers belongs to the card's profile.
    for cl in clauses:
        # `keyword` is list-valued on cards carrying several (Kitchen Finks
        # is persist + a keyword line), so normalise the same way events are.
        for kw in _events(cl.get('tags', {}).get('keyword')):
            if kw in KEYWORD_ENGINES:
                kw_cons, kw_prod = KEYWORD_ENGINES[kw]
                consumes |= kw_cons
                produces |= kw_prod
    return Profile(name, produces, consumes, batch,
                   tuple(interceptors_for(clauses, name)),
                   mana_out, mana_in, untaps, needs_untap)


def build_profiles(cards):
    """Profiles for many cards, keyed by name.

    Deliberately separate from `detect` so the eval can compute this ONCE
    over the corpus and then run tens of thousands of tuples against it --
    re-running the pipeline per tuple would be the difference between
    minutes and days.
    """
    return {c['name']: profile_card(c) for c in cards}


def detect(profiles, step_limit=DEFAULT_STEP_LIMIT):
    """Find producer->consumer edges and any cycle among these cards.

    `profiles` is a list of Profile. Returns a dict with `linked`, `cycle`,
    `pumped`, `edges` and `explanations`.

    Interceptors are pooled across the WHOLE tuple: a global replacement on
    any card is on the battlefield for all of them, so Rest in Peace breaks
    death edges between two other cards. Scoping this per-card would miss
    exactly the interaction T3 is about.
    """
    pooled = tuple(i for p in profiles for i in p.interceptors)

    edges = []
    for src in profiles:
        if not src.produces:
            continue
        for dst in profiles:
            if src.name == dst.name:
                continue          # self-edges are not a multi-card chain
            for want in dst.consumes:
                if not matches(src.produces, want, interceptors=pooled):
                    continue
                why = explain(src.produces, want, interceptors=pooled) or {}
                edges.append(Edge(src.name, dst.name, want,
                                  why.get('via'), why.get('entailed', False),
                                  why.get('defeasible', False), EDGE_EVENT))

    # RESOURCE and ENABLE edges -- the second relation. Both are strictly
    # about capability, so neither consults the lattice or the interceptors:
    # a graveyard replacement does not stop mana being produced.
    for src in profiles:
        for dst in profiles:
            if src.name == dst.name:
                continue
            if src.mana_out and dst.mana_in and src.mana_out >= dst.mana_in:
                edges.append(Edge(src.name, dst.name, 'MANA', None, False,
                                  False, EDGE_RESOURCE))
            if src.untaps and dst.needs_untap:
                edges.append(Edge(src.name, dst.name, 'UNTAP', None, False,
                                  False, EDGE_ENABLE))

    adj = {}
    for e in edges:
        adj.setdefault(e.src, []).append(e.dst)
    cycle = _find_cycle(adj, step_limit)

    # The pumped event is what the cycle actually generates without bound --
    # the events carried on edges BETWEEN cycle members, not every event in
    # the tuple.
    pumped = set()
    if cycle:
        members = set(cycle)
        pumped = {e.event for e in edges if e.src in members and e.dst in members}

    kinds = {k: sum(1 for e in edges if e.kind == k)
             for k in (EDGE_EVENT, EDGE_RESOURCE, EDGE_ENABLE)}
    cycle_kinds = sorted({e.kind for e in edges
                          if cycle and e.src in set(cycle) and e.dst in set(cycle)})
    return {
        'edge_kinds': kinds,
        'cycle_kinds': cycle_kinds,
        'linked': bool(edges),
        'cycle': cycle,
        'pumped': sorted(pumped),
        'edges': edges,
        'defeasible': any(e.defeasible for e in edges),
    }


def _find_cycle(adj, step_limit):
    """A node list forming a cycle, or None. Iterative with a hard step cap.

    Returns None on hitting the cap rather than raising: a tuple too tangled
    to resolve is 'no cycle found', never a crash in the middle of a 44,000
    variant eval.
    """
    colour = {}
    parent = {}
    steps = 0
    for start in adj:
        if colour.get(start):
            continue
        stack = [(start, iter(adj.get(start, ())))]
        colour[start] = 1
        while stack:
            steps += 1
            if steps > step_limit:
                return None
            node, it = stack[-1]
            nxt = next(it, None)
            if nxt is None:
                colour[node] = 2
                stack.pop()
            elif colour.get(nxt) == 1:
                path, cur = [nxt], node
                while cur != nxt and cur in parent:
                    path.append(cur)
                    cur = parent[cur]
                if cur == nxt and len(path) > 1:
                    path.append(nxt)
                return list(reversed(path))
            elif not colour.get(nxt):
                colour[nxt] = 1
                parent[nxt] = node
                stack.append((nxt, iter(adj.get(nxt, ()))))
    return None
