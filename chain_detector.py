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
from trigger_scope import subject_scope, SELF

#: What one card contributes to a chain.
#:  produces  -- events its COST/ACTION clauses emit
#:  consumes  -- events its TRIGGER clauses listen for
#:  consumes_self -- the subset of `consumes` heard ONLY by a self-scoped
#:               trigger ("When this creature enters"), with no other-scoped
#:               trigger on the same card also listening for it. Such a
#:               trigger fires on THIS card's event, so a producer can only
#:               satisfy it by acting on this card -- see `_NEW_OBJECT`.
#:  batch     -- consumers written "one or more X", which fire ONCE for a
#:               simultaneous set rather than per object (T4). Carried as a
#:               separate axis, never as an event subtype.
#:  persists      -- carries persist/undying, so it returns ITSELF to the
#:                   battlefield, but bounded: the counter it comes back with
#:                   is what stops the second return.
#:  needs_fodder  -- has a `Sacrifice a creature` COST, so it consumes a body
#:                   per activation the way a `{T}` cost consumes untapped-ness.
#:  counter_lock  -- removes the bound on `persists` (see below).
Profile = namedtuple('Profile',
                     'name produces consumes batch interceptors '
                     'mana_out mana_in untaps needs_untap '
                     'persists needs_fodder counter_lock consumes_self '
                     'copies_permanents')
Profile.__new__.__defaults__ = (frozenset(), False)

#: Producer events that bring a NEW object into existence rather than moving
#: an existing one. These are the only ones a self-scoped consumer must
#: refuse, and the distinction is the whole content of the scope fix:
#:
#:   Animate Dead -> Massacre Wurm (ETB)   REAL. `PUT_ONTO_BATTLEFIELD` moves
#:       an existing chosen card, and that card can be the Wurm, so the Wurm's
#:       own "When this creature enters" genuinely fires.
#:   Krenko, Mob Boss -> Massacre Wurm     SPURIOUS. `TOKEN_CREATED` entails
#:       ETB (event_lattice), but the object entering is a brand-new goblin.
#:       It is not the Wurm and cannot trigger the Wurm's self-scoped ETB.
#:
#: So this is deliberately NOT "drop self-scoped consumers". That would delete
#: the reanimation edge, which is exactly the interaction an aristocrats deck
#: is built on. A sacrifice outlet likewise still reaches a self-scoped DIES,
#: because sacrificing moves an existing permanent -- which is what makes the
#: persist loop close at all.
_NEW_OBJECT = frozenset({'TOKEN_CREATED'})

#: ... but a token that is a COPY of something is not an unrelated new object.
#: `Kiki-Jiki, Mirror Breaker` creates "a token that's a copy of target
#: nonlegendary creature you control", and that token IS a copy of the target,
#: so the target's own "When this creature enters" genuinely fires. Kiki-Jiki
#: plus a self-ETB creature is the archetypal infinite combo, and treating all
#: TOKEN_CREATED alike broke 109 of the eval's cycles -- Kiki-Jiki, Dino DNA,
#: Astral Dragon, The Jolly Balloon Man, Flameshadow Conjuring, Preston.
#:
#: Measured before the pattern was written: 277 clauses pair `token` with a
#: `copy of`, and the gap between them is exactly 10 characters at the median,
#: p90 AND min -- "that's a" (248) and "that are" (19). A precise form beats a
#: window, so this matches the templating rather than a character budget.
_COPY_TOKEN = re.compile(
    r"\btokens?\s+that(?:'s|\s+is|\s+are)\s+(?:a\s+)?(?:copy|copies)\s+of\b",
    re.I)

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

# ────────────────────────────────────────────── the COUNTER LOCK, and its gate
#
# A sac outlet consumes no EVENT -- Viscera Seer profiles C=[], because
# `Sacrifice a creature:` is a COST. So the aristocrats loop cannot close
# through the event graph at all, and the missing return edge is not an event:
#
#     Viscera Seer   Sacrifice a creature: Scry 1.     (needs a body)
#     Kitchen Finks  persist                            (returns itself)
#
# `PUT_ONTO_BATTLEFIELD` REFRESHES the outlet's cost the same way an untap
# refreshes a `{T}` cost. That is the existing ENABLE relation over different
# fodder, so it is emitted as EDGE_ENABLE carrying event='FODDER' rather than
# as a fourth edge kind -- the kind space describes RELATIONS (event, resource,
# cost-refresh), not mechanisms.
#
# But persist is self-limiting: the creature returns with a -1/-1 counter, and
# `if it had no -1/-1 counters on it` stops the second return. One iteration is
# not a loop. The eval set is unambiguous about this -- `Kitchen Finks +
# Viscera Seer` as a 2-card variant does not exist; all 12 variants over that
# pair carry a THIRD card that removes the counter. So the FODDER edge is
# gated on a counter lock being present somewhere in the tuple, pooled exactly
# as interceptors are: a static that says "counters can't be put on creatures"
# is on the battlefield for every card in the tuple, not just its own.
#
# ROUTE A -- the counter is prevented or reduced. Four cards corpus-wide
# (Solemnity, Melira, Darksteel Angel, Vizier of Remedies); all four were
# hand-graded, all four are genuine.
#
# Scoping is load-bearing and cost two wrong passes. `This creature can't have
# counters put on it` (Melira's Keepers, Tatterkite) is SELF-only and locks
# nothing else; `Creatures your opponents control ...` (Blightbeetle) is the
# wrong side; `That player can't get counters` (Suncleanser) is an opponent
# rider that a `players can't get counters` alternative written for Solemnity
# swept in. The unscoped pattern ran 8 cards at 37.5% precision.
#
# ROUTE B, DELIBERATELY NOT BUILT -- a +1/+1 counter annihilates the -1/-1 as
# a state-based action (CR 704.5q), so Good-Fortune Unicorn and Cathars'
# Crusade are real locks by a completely different mechanism. It is the MAJORITY
# route in the eval set and it was measured three times, tightening each round:
#
#     any `+1/+1 counter` text            1,282 cards   unusable
#     + trigger fires inside the loop       265 cards   ~8% precision
#     + effect not self, not hedged          10 cards   60% precision
#
# 40% FP is worse than BLOCKS, which section 6 excluded at 25%, so route B fails
# the same empirical gate on the same rule. The failures are not noise: the
# counter lands on the card ITSELF (Yorvo, Gimli, Marvel Boy) or sits behind a
# cost or condition that a loop cannot pay indefinitely (Durable Handicraft's
# `pay {1}`, Hulkling's power comparison). Both need a shape pass of their own.
# Route B reaches 971 buildable eval variants against route A's 652 -- this is
# the largest known deferred item in the slice, not a rounding error.
_COUNTER_LOCK = re.compile(
    r"creatures\s+you\s+control\s+can't\s+have\s+(?:-1/-1\s+)?counters?\s+put\s+on\s+them"
    r"|counters?\s+can't\s+be\s+put\s+on\s+(?:artifacts|creatures|permanents)"
    r"|-1/-1\s+counters?\s+would\s+be\s+put\s+on[^.]{0,80}?minus\s+one", re.I)

#: A COST that eats a body. `another` matters only for self-targeting, which
#: the loop does not depend on, so both forms count.
_FODDER_COST = re.compile(r"sacrifice\s+(?:a|another)\s+(?:creature|permanent)\b", re.I)

#: The two keywords whose return is bounded by a counter, and therefore the
#: two the lock unlocks. Kept separate from KEYWORD_ENGINES, which answers a
#: different question (what events the keyword contributes).
_BOUNDED_RETURN = ('persist', 'undying')

# ───────────────────────────────────────── ROUTE B, and the repeatable-gate test
#
# A +1/+1 counter annihilates the -1/-1 as a state-based action (CR 704.5q), so
# Good-Fortune Unicorn locks persist by a mechanism route A cannot see. Route B
# is the MAJORITY route by eval reach and three regex rounds failed to isolate
# it (1,282 cards -> 265 at ~8% precision -> 10 at 60%). It needed two ideas
# that are not vocabulary:
#
# 1. ABILITY SEGMENTATION. Asking "has an in-loop trigger" and "has a +1/+1
#    effect" of the same CARD pairs a trigger from one ability with an effect
#    from another. That was most of the false positives -- Hollowmurk Siege
#    triggers on counters and pumps on attack; Ezuri, Political Triumph and
#    Shang-Chi all fail the same way. The pipeline emits clauses in source
#    order and does not group them, so a TRIGGER owns the clauses after it.
#
# 2. THE REPEATABLE-GATE TEST, which is the real content. A gate between the
#    trigger and the effect only matters if the loop cannot pay it EVERY pass:
#
#      pay {1} / discard a card       finite -- the loop stops when they run out
#      if it has greater power        board state this layer cannot settle
#      if it's the FIRST TIME this    repeatable: persist returns the creature
#        turn                         as a NEW OBJECT, so it is true again each
#                                     pass. This is why a blanket CONDITION
#                                     filter is wrong -- it kills Stalwart
#                                     Successor, which genuinely works.
#
#    No regex separates those, because the distinction is not syntactic. It is
#    the same question the RESOURCE edge already asks about mana, generalised.
#
# The gate must also be read INSIDE the effect clause: Shelinda's condition is
# a trailing `if its power is less than ...` on the effect span itself, and
# checking only prior clauses let it through. It was the last false positive.
#
# 10 cards, every one hand-graded, no known false positive. Restriction-bearing
# triggers are kept (Ivy Lane Denizen wants green, Kellan a legendary): the
# restriction is satisfiable by choosing the partner, though the tuple-level
# model cannot check that the persist creature actually satisfies it -- see the
# handoff's residue.
_B_EFFECT = re.compile(r'put\s+(?:a|one or more|that many|X)\s+\+1/\+1\s+counters?\s+on\s+', re.I)
#: the counter must land on the RETURNING creature, or on everything.
_B_TARGET = re.compile(r'^(?:that\s+creature|each\s+(?:other\s+)?creature\s+you\s+control'
                       r'|(?:another\s+)?target\s+creature(?:\s+you\s+control)?)\b', re.I)
#: fired by something that happens inside the loop. `(?!this\b)` is load-bearing
#: twice: `When this creature enters` is the card's OWN etb and fires once, and
#: `counter is put on this permanent` is a self-counter, not the returning body.
_B_INLOOP = re.compile(
    r'whenever\s+(?!this\b)(?:a|an|another|one or more)[^,]{0,60}?creature[^,]{0,40}?\benters\b'
    r'|counters?\s+(?:are|is)\s+put\s+on\s+(?!this\b)'
    r'|(?:leaves?|leave)\s+your\s+graveyard', re.I)
#: gates that consume something finite. `you may` alone is NOT here -- free
#: optionality is repeatable; it is the cost attached to it that is not.
_B_GATE_COST = re.compile(r'\bpay\s+\{|\bdiscard\b|\bsacrifice\b|\bexile\b'
                          r'|\bremove\s+\w+(?:\s+\w+)?\s+counter|\btap\s+', re.I)
#: the one condition shape that resets, because the object does.
_B_GATE_RESETS = re.compile(r"first\s+time\b[^.]{0,60}\bthis\s+turn\b", re.I)
#: an inline condition on the effect clause itself.
_B_INLINE_COND = re.compile(r'\b(?:if|unless)\b', re.I)


def _abilities(clauses):
    """Flat clause list -> abilities, by source order.

    The pipeline does not group clauses, so a TRIGGER (or COST) owns every
    clause until the next one. Anything before the first head -- keyword
    STATICs, mostly -- belongs to no ability and is dropped.
    """
    out, cur = [], None
    for cl in clauses:
        if cl['type'] in ('TRIGGER', 'COST'):
            cur = {'head': cl, 'body': []}
            out.append(cur)
        elif cur is not None:
            cur['body'].append(cl)
    return out


def _is_route_b_lock(clauses, name):
    """Does some ONE ability of this card annihilate the persist counter on
    every pass of a loop?"""
    def mask(s):
        return s.replace(name, _NAME_SENTINEL) if name in s else s
    for ab in _abilities(clauses):
        if ab['head']['type'] != 'TRIGGER':
            continue
        if not _B_INLOOP.search(mask(ab['head'].get('text_span', ''))):
            continue
        for i, cl in enumerate(ab['body']):
            span = mask(cl.get('text_span', ''))
            m = _B_EFFECT.search(span)
            if not (cl['type'] == 'ACTION' and m):
                continue
            rest = span[m.end():]
            if not _B_TARGET.match(rest) or _B_INLINE_COND.search(rest):
                continue
            if all(_gate_is_repeatable(mask(p.get('text_span', '')), p['type'])
                   for p in ab['body'][:i]):
                return True
    return False


def _gate_is_repeatable(span, clause_type):
    """Can a loop satisfy this gate on every pass?"""
    if clause_type == 'CHOICE':
        return False            # a mode chosen once is not chosen again
    if clause_type == 'CONDITION':
        return bool(_B_GATE_RESETS.search(span))
    return not _B_GATE_COST.search(span)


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
    # Tracked as two sets and differenced at the end, never decided per
    # clause: a card can carry BOTH scopes for the same event (Massacre Wurm
    # hears its own ETB and an opponent's creature dying), and any event some
    # trigger hears in OTHER scope is reachable normally. Section 5 #10 --
    # asking one question of a whole CARD pairs unrelated abilities.
    heard_self, heard_other = set(), set()
    copies_permanents = False
    mana_out = mana_in = 0
    untaps = needs_untap = False
    persists = needs_fodder = False
    # Route A is a STATIC or a REPLACEMENT, and section 6 settled that neither
    # emits -- so it is read off the card's text, not off a clause tag. That is
    # capability, which is this layer's job. Route B needs the clause structure
    # and is computed below, once the pipeline has run.
    counter_lock = bool(_COUNTER_LOCK.search(card['oracle_text']))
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
            if _FODDER_COST.search(span):
                needs_fodder = True
        evs = _events(cl.get('tags', {}).get('event'))
        if not evs:
            continue
        if cl['type'] in PRODUCER_TYPES:
            produces.update(evs)
            # Read off the clause that actually emits TOKEN_CREATED, never off
            # the whole card (section 5 #10). Card-level over-flagged 12
            # Populate cards -- Coursers' Accord's tagged producer is "Create a
            # 3/3 green Centaur creature token" and the copy lives in separate
            # reminder text, which copies a creature TOKEN you control and so
            # can never be a copy of some other card in the tuple anyway.
            if 'TOKEN_CREATED' in evs and _COPY_TOKEN.search(span):
                copies_permanents = True
        elif cl['type'] in CONSUMER_TYPES:
            consumes.update(evs)
            # "Whenever ONE OR MORE creatures die" -- a batch consumer.
            span = cl.get('text_span', '')
            if 'one or more' in span.lower():
                batch.update(evs)
            if subject_scope(span, name) == SELF:
                heard_self.update(evs)
            else:
                heard_other.update(evs)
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
                # Every one of these listens for its OWN event: persist and
                # undying on this creature dying, evoke and exploit on this
                # creature entering. Costs nothing today (no NEW-OBJECT
                # producer entails DIES) but it is what the keyword means, and
                # it keeps exploit from reading a token as its own ETB.
                heard_self |= kw_cons
            if kw in _BOUNDED_RETURN:
                persists = True
    # Route B. Guarded on the cheap text test first -- this runs over the whole
    # corpus in build_profiles, and segmenting abilities for 29,601 cards to
    # find 10 is not worth it.
    if not counter_lock and '+1/+1 counter' in card['oracle_text']:
        counter_lock = _is_route_b_lock(clauses, name)
    return Profile(name, produces, consumes, batch,
                   tuple(interceptors_for(clauses, name)),
                   mana_out, mana_in, untaps, needs_untap,
                   persists, needs_fodder, counter_lock,
                   frozenset(heard_self - heard_other),
                   copies_permanents)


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
    # Pooled for the same reason interceptors are: a lock is on the battlefield
    # for the whole tuple, not only for the card that brought it.
    locked = any(p.counter_lock for p in profiles)

    edges = []
    for src in profiles:
        if not src.produces:
            continue
        for dst in profiles:
            if src.name == dst.name:
                continue          # self-edges are not a multi-card chain
            for want in dst.consumes:
                # A self-scoped trigger fires on THIS card's event, so the
                # producer has to act on this card. Producers that mint a new
                # object cannot, however the lattice entails them -- unless
                # the new object is a COPY, which can be a copy of this card.
                offered = (src.produces - _NEW_OBJECT
                           if want in dst.consumes_self
                           and not src.copies_permanents
                           else src.produces)
                if not matches(offered, want, interceptors=pooled):
                    continue
                why = explain(offered, want, interceptors=pooled) or {}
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
            # A persist body refreshes a sacrifice cost, but ONLY while
            # something in the tuple is holding the counter off -- otherwise
            # it comes back once and the loop is a straight line. Marked
            # defeasible for the same reason a lattice edge is: it is real
            # under a condition another card supplies, and removing that card
            # removes the edge.
            if locked and src.persists and dst.needs_fodder:
                edges.append(Edge(src.name, dst.name, 'FODDER', None, False,
                                  True, EDGE_ENABLE))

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
