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
#:  batch     -- consumers written "one or more X", which fire ONCE for a
#:               simultaneous set rather than per object (T4). Carried as a
#:               separate axis, never as an event subtype.
#:  persists      -- carries persist/undying, so it returns ITSELF to the
#:                   battlefield, but bounded: the counter it comes back with
#:                   is what stops the second return.
#:  needs_fodder  -- has a `Sacrifice a creature` COST, so it consumes a body
#:                   per activation the way a `{T}` cost consumes untapped-ness.
#:  counter_lock  -- removes the bound on `persists` (see below).
#:  supplies      -- Supply records: every way this card can put a BODY onto
#:                   the battlefield. Generalises `persists`, which is now one
#:                   route among three.
#:  demands       -- Demand records: every COST that eats a body, with what
#:                   that cost NAMES. Generalises `needs_fodder`.
#: `persists` and `needs_fodder` are kept alongside: they are what the
#: validator's census counts, and the lock gate still reads `persists`.
Profile = namedtuple('Profile',
                     'name produces consumes batch interceptors '
                     'mana_out mana_in untaps needs_untap '
                     'persists needs_fodder counter_lock '
                     'supplies demands trigger_req costed_events self_only '
                     'type_rewriter')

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
#: An untap only ENABLES A PARTNER if it can target one. Famished Paladin
#: untaps ITSELF on lifegain, so Soulmender taps for life and then stays
#: tapped -- there is no loop, and a bare `\buntaps?\b` called it one. Blasting
#: Station's `you may untap this artifact` fails the same way. Graded 4 of 30
#: in the residue sample, all self-targeting.
_UNTAP_VERB = re.compile(r'\buntaps?\s+(?!this\b|itself\b)', re.I)

# ─────────────────────────────────────────────── the combat family's producer
#
# ATTACKS has ZERO surface producers in 29,601 cards -- the same situation
# event_lattice's docstring records for DIES/ETB/LTB. MTG does not phrase
# attacking as an action a card performs, so an `whenever ... attacks` consumer
# can never acquire an inbound edge by matching text.
#
# But unlike dying, a card CAN cause one: an additional combat phase creates a
# second declare-attackers step, and the cards granting one nearly always untap
# the attackers to make it usable. That capability is what this matches.
#
# Read off the card's text rather than a clause tag, for the reason
# KEYWORD_ENGINES and `counter_lock` are: the emitter stays surface-faithful
# clause-by-clause, and CAPABILITY is a property of the card, which is what a
# Profile models.
#
# 64 cards of 29,601 match. That rarity is the point -- the producer side is
# scarce while `whenever ~ attacks` consumers are common, which is the shape of
# a real combo relation rather than the near-universal currency section 8 rules
# out (an edge carried by almost every pair carries ~0 information).
_EXTRA_COMBAT = re.compile(r'additional combat phase|extra combat phase'
                           r'|untap all creatures you control'
                           r'|untap all attacking creatures', re.I)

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

# ────────────────────────────────────── RESTRICTION MATCHING on the body edge
#
# The FODDER edge asked two booleans: does A persist, does B sacrifice a
# creature. Measured against the eval set, that is too narrow in one direction
# and too loose in the other.
#
# TOO NARROW: a body reaches a sac outlet three ways, not one -- persist, a
# created TOKEN, and a blink/reanimate RETURN. Restricting to persist left
# 758 one-edge-short variants unreachable, the largest single family.
#
# TOO LOOSE: `Sacrifice a Goblin` is not paid by a Zombie, and a supplier's
# own re-trigger has to admit the body that flows back. Xathrid Necromancer
# fires on a HUMAN dying and makes a ZOMBIE, so the pair does not loop -- and
# every listed variant carries a third card making the token a Human. An
# ungated edge calls that pair a combo.
#
# So both endpoints carry a RECORD instead of a bit, and the edge fires only
# on a match this layer can VERIFY. Unverifiable fails closed. Three axes,
# each of which was a measured over-fire before it was added:
#
#   kinds  creature types the body has / the cost names   (Goblin, Human)
#   props  state predicates                (nontoken, token, modified)
#   count  bodies yielded vs bodies eaten -- Tooth and Claw eats TWO and
#          makes one, which is net-negative and never a loop
#
# NOT here, and deliberately: whether a supply's TRIGGER can re-fire every
# pass. Sun Titan returns on enters-or-attacks and is not repeatable alone,
# but the Aura in each listed variant is exactly what re-triggers it. Gating
# on it as a filter removed the true positives with the false ones (recall
# -5.3 points, and the share of variants whose third card was load-bearing
# fell 29.4% -> 3.6%). Repeatability of a return is a POOLED question the
# tuple answers, not a property of the card, so it belongs with the pooled
# additive channel rather than here.
Supply = namedtuple('Supply', 'route kinds props count bounded')
Demand = namedtuple('Demand', 'kinds props count cost_span')

#: BLINK returns the SAME object that was on the battlefield; RETURN takes a
#: card out of a graveyard, which is a different object in a different zone.
#: The distinction is what makes a self-scoped ETB answerable -- see below.
#:
#: COPY is the fourth, added when the two slice branches were reconciled. A
#: token that is a COPY of a permanent has that permanent's characteristics, so
#: the copy entering fires the ORIGINAL's own `When this creature enters`.
#: Kiki-Jiki plus a self-ETB creature is the archetypal infinite combo and the
#: eval set carries 99 certified two-card Kiki variants; without this route
#: `_reenters` refuses every one of them. It is NOT a plain TOKEN -- a generic
#: 1/1 Goblin is an unrelated new object and must keep being refused, which is
#: what TOKEN still does.
PERSIST, TOKEN, RETURN, BLINK, COPY = ('PERSIST', 'TOKEN', 'RETURN',
                                       'BLINK', 'COPY')

#: `create a token that's a copy of ...`. Measured before the pattern was
#: written: 277 clauses pair `token` with a `copy of`, and the gap between them
#: is exactly 10 characters at min, median AND p90 -- "that's a" (248) and
#: "that are" (19). Matching the templating beats guessing a window.
_COPY_TOKEN = re.compile(
    r"\btokens?\s+that(?:'s|\s+is|\s+are)\s+(?:a\s+)?(?:copy|copies)\s+of\b",
    re.I)

#: The SAME copy route one level up: the card itself enters as a copy, rather
#: than making a token that is one. `_COPY_TOKEN` cannot see it -- a clone is
#: not a token -- so Clone, Phyrexian Metamorph, Stunt Double and their class
#: profiled P={} supplies=() and could not satisfy any ETB consumer at all.
#:
#: This matters because the consumers they exist to serve are SELF-SCOPED.
#: `When Bladewing the Risen enters, return target Dragon...` fires only for
#: Bladewing, so `self_only` holds ETB and only a RE-ENTRY route opens the gate.
#: A clone entering as a copy of Bladewing *is* that route: the trigger really
#: does fire again. Step 1's fix wired the token-copy route into `_reenters`;
#: this is the card-level one, which was never wired.
#:
#: 55 cards of 29,601 match -- narrower than the extra-combat predicate's 64.
_ENTERS_AS_COPY = re.compile(
    r'enter(?:s|\s+the\s+battlefield)?\s+as\s+a\s+copy\s+of', re.I)

# ───────────────────────────────────────────────── SELF-SCOPED ETB CONSUMERS
#
# `When this creature enters` fires when THIS creature enters, and nothing
# else. Treating it as satisfied by any ETB anywhere made every pair of
# blink/return creatures a cycle: Felidar Guardian + Rescue Skiff, Fiend
# Hunter + Sister Hospitaller, Faceless Butcher + Sister Hospitaller, Karmic
# Guide + Metamorphosis Fanatic. That was 10 of 30 in the graded residue and
# 69% of the measured CYCLE false positives -- the largest error in the slice,
# found twice by two independent measurements.
#
# It is NOT true that a self ETB is unsatisfiable by another card. Blinking it
# re-enters it, which is exactly how Deadeye Navigator loops. So the rule is
# about the ROUTE, not the trigger:
#
#   BLINK        re-enters the same object          -> satisfies
#   RETURN (gy)  needs the card in a graveyard      -> satisfies only if the
#                                                     tuple can put it there
#   TOKEN        a new object, never the consumer   -> never satisfies
#   anything else                                   -> never satisfies
#
# `_B_INLOOP`'s `(?!this\b)` is the same distinction on the producer side.
# This is that idea reaching the consumer side of the lattice.
#
# Restricted to ETB deliberately. A self `dies` trigger IS satisfiable by
# another card -- a sac outlet kills it -- so the same reasoning does not
# transfer, and applying it there would delete the aristocrats loops.
# (The head regex that used to live here moved into trigger_scope.py when the
# branches were reconciled; see _is_self_only_trigger.)
_BLINK_PHRASE = re.compile(
    r'exiles?\s+[^.;]{0,70}?\bthen\s+returns?\s+(?:it|that\s+card|them)'
    r'|exiles?\s+[^.;]{0,70}?\breturns?\s+(?:it|that\s+card|them)\s+to\s+the\s+battlefield',
    re.I)
_FROM_GRAVEYARD = re.compile(r'\bfrom\s+(?:your|a|their)\s+graveyard', re.I)


# ─────────────────────────────────────── THE POOLED ADDITIVE CHANNEL (step 2)
#
# Interceptors are SUBTRACTIVE: Rest in Peace breaks an edge that would
# otherwise hold. This is their counterpart -- a static that makes a match
# SUCCEED which would otherwise fail, pooled across the tuple for exactly the
# interceptors' reason (it is on the battlefield for every card, not just its
# own).
#
# The case it exists for: Xathrid Necromancer fires on a HUMAN dying and
# creates a ZOMBIE token, so restriction matching correctly refuses the edge --
# and every listed variant carries Arcane Adaptation, Maskwood Nexus or
# Xenograft, which makes the token a Human. Without this channel those are
# unreachable by construction; with it they are ordinary matches.
#
# ONLY the `kinds` axis is relaxed. `props` are NOT -- a type rewriter does not
# make a token nontoken, and does not make anything `modified`.
#
# Roster hand-graded from the 8 cards the pattern finds. Three are excluded and
# the reasons are the same scoping lesson route A cost two passes to learn:
#   Rukarumel, Biologist  grants only to SLIVERS and NONTOKEN creatures, and a
#                         created token is exactly the body this would enable
#   Mirror Entity         costed `{X}`, and it overwrites base power/toughness
#   Volatile Claws        an instant, `until end of turn` -- not a static on
#                         the battlefield, which is what "pooled" means here
_TYPE_REWRITER = re.compile(
    r'creatures\s+you\s+control\s+are\s+(?:the\s+chosen\s+type|every\s+creature\s+type)'
    r'|each\s+creature\s+you\s+control\s+is\s+the\s+chosen\s+type', re.I)
#: excluded by name, because the pattern alone cannot see the scoping
_TYPE_REWRITER_EXCLUDED = ('Rukarumel, Biologist',)


def _is_type_rewriter(card):
    return (bool(_TYPE_REWRITER.search(card['oracle_text']))
            and card['name'] not in _TYPE_REWRITER_EXCLUDED)


def _is_self_only_trigger(span, name):
    """Does this trigger listen ONLY for its own card's event?

    DELEGATES to `trigger_scope.subject_scope`, which is the reconciled
    classifier. The two slice branches built this independently and were diffed
    over all 11,443 event-bearing TRIGGER clauses: they agree on 87%, and both
    directions of the 1,488 disagreements were hand-graded.

      this file's original / 1,468 losses -- `span.replace(name, ...)` tests the
          FULL card name, but oracle text uses the short form, so "When Renet
          enters", "When Urza enters" and "Whenever Donatello deals combat
          damage" all escaped. The `' or '` head test also rejected "When this
          creature enters or dies", where both events are still this card's.
      trigger_scope / 20 losses -- battalion, "this creature AND at least two
          other creatures attack", a conjunction that is still self-gated.
          Adopted into trigger_scope (commit 5533080) before this merge.

    Kept as a named wrapper rather than inlining the call, because the local
    name is what the surrounding code reads and it documents the delegation.
    """
    return subject_scope(span, name) == SELF


#: State predicates a body can be REQUIRED to have. Anything here the supply
#: cannot verifiably provide blocks the edge -- `modified` is the one that
#: matters most (One with the Kami needs it; counters are modifications).
_STATE_PREDS = ('modified', 'nontoken', 'token', 'tapped', 'attacking',
                'legendary', 'enchanted', 'equipped')
_NUMS = {'a': 1, 'an': 1, 'another': 1, 'one': 1, 'two': 2, 'three': 3,
         'four': 4, 'x': 1}

_TOKEN_PHRASE = re.compile(
    r'create[s]?\s+(?:(\d+|a|an|one|two|three|four|X)\s+)?'
    r'([^.;]{0,110}?\btokens?)\b', re.I)
_RETURN_PHRASE = re.compile(
    r'return[s]?\s+([^.;]{0,80}?)\bto\s+the\s+battlefield', re.I)
_SAC_COST_ANY = re.compile(
    r'sacrific\w+\s+(a|an|another|one|two|three|four|X|\d+)\s+'
    r'([^:.\n]{0,40}?):', re.I)
_OWN_TRIGGER = re.compile(
    r'\bwhen(?:ever)?\s+([^,.]{0,90}?)\b(?:dies|die|enters|is\s+put\s+into)', re.I)
#: `(?!this\b)` all over again: "When this creature enters" fires ONCE when the
#: card arrives, so a token made there is not a loop supply. Bastion of
#: Remembrance makes exactly one token, ever, and was the largest over-fire.
_SELF_ETB = re.compile(r'^when\s+(?:this|[A-Z][^,]{0,30})\s+'
                       r'(?:creature|enchantment|artifact|permanent)?\s*enters', re.I)
_ATTACK_TRG = re.compile(r'^(?:whenever\s+this\s+\w+\s+attacks|mobilize)', re.I)
_INLOOP_TRG = re.compile(
    r'^whenever\s+(?:a|an|another|one or more)\b[^,]{0,70}?\b(?:dies|die|enters)'
    r'|^whenever\s+(?:this\s+\w+\s+or\s+)?another\b[^,]{0,70}?\b(?:dies|die|enters)',
    re.I)
_ACTIVATED_LINE = re.compile(r'^[^"\n]{1,60}:\s')


def _subtypes(card):
    s = card.get('subtypes') or ''
    return frozenset(x.strip().lower() for x in s.strip('[]').split(',') if x.strip())


def _creature_types(corpus):
    """Every creature subtype the corpus knows. STRUCTURED DATA, not a word
    list -- which is what keeps this side of the match auditable."""
    out = set()
    for c in corpus:
        if 'Creature' in (c.get('types') or ''):
            out |= _subtypes(c)
    return out - {''}


#: filled by build_profiles; empty means "no type is verifiable", which fails
#: closed rather than matching everything.
CREATURE_TYPES = set()


def _kinds_in(span):
    words = set(re.findall(r"[A-Za-z][A-Za-z'-]+", span.lower()))
    return frozenset(words & CREATURE_TYPES)


def _props_in(span):
    s = span.lower()
    out = {p for p in _STATE_PREDS
           if p not in ('token',) and re.search(r'\b' + p + r'\b', s)}
    if re.search(r'\bnontoken\b', s):
        out.discard('token')
        out.add('nontoken')
    elif re.search(r'\btokens?\b', s):
        out.add('token')
    return frozenset(out)


def _num(word, default=1):
    if not word:
        return default
    w = word.lower()
    return _NUMS.get(w, int(w) if w.isdigit() else default)


def _token_line_repeatable(line):
    """Can the ability on this line fire on EVERY pass of a loop?"""
    s = line.strip()
    if _ACTIVATED_LINE.match(s):
        return True                    # a cost is payable each pass
    if _SELF_ETB.match(s) or _ATTACK_TRG.match(s):
        return False
    return bool(_INLOOP_TRG.match(s))


def _supplies_of(card, persists):
    out = []
    if persists:
        # persist/undying returns THIS card, so its kinds are its own type line
        out.append(Supply(PERSIST, _subtypes(card), frozenset({'nontoken'}),
                          1, True))
    for line in card['oracle_text'].split('\n'):
        # A COPY token is read off the LINE, not the token phrase, because
        # `_TOKEN_PHRASE` stops at the noun: Kiki-Jiki's "Create a token that's
        # a copy of target nonlegendary creature you control" yields
        # group(2) == "token", which carries no 'creature' and is dropped by
        # the filter below -- so Kiki supplied nothing at all.
        #
        # DELIBERATELY OUTSIDE the repeatability guard. `_token_line_repeatable`
        # asks whether ONE card can fire this every pass; in a two-card combo
        # the repeatability comes from the PARTNER. Dualcaster Mage copies
        # Twinflame, which re-creates the token, so Twinflame's one-shot line is
        # repeatable *in that loop* while being unrepeatable alone. Gating COPY
        # on it asked "is this card an engine" when the question is "do these
        # two close a loop" -- the repeatable-gate lesson (§6) inverted, and it
        # cost every Dualcaster/Twinflame-class combo in the eval set.
        #
        # The one-shot-ness is not discarded, it is moved to where it belongs:
        # `bounded`, which is exactly the "returns a body ONCE" axis persist
        # already uses. So `_reenters` sees the COPY route (the token really
        # does re-enter dst, firing its ETB) while `_body_edge` still refuses a
        # one-shot body unless something in the tuple locks it.
        if _COPY_TOKEN.search(line):
            out.append(Supply(COPY, frozenset(), frozenset({'token'}), 1,
                              not _token_line_repeatable(line)))
        # The card itself entering as a copy. Same COPY route, `nontoken`
        # because the thing arriving is the card, and BOUNDED because it
        # enters exactly once -- which `_body_edge` still respects while
        # `_reenters` accepts the route, the split step 1 established.
        if _ENTERS_AS_COPY.search(line):
            out.append(Supply(COPY, frozenset(), frozenset({'nontoken'}), 1,
                              True))
        if _token_line_repeatable(line):
            for m in _TOKEN_PHRASE.finditer(line):
                span = m.group(2)
                if 'creature' not in span.lower():
                    continue           # Treasure / Clue / Blood are not bodies
                out.append(Supply(TOKEN, _kinds_in(span), frozenset({'token'}),
                                  _num(m.group(1)), False))
        for m in _RETURN_PHRASE.finditer(line):
            # A return that ATTACHES A COUNTER is bounded for exactly persist's
            # reason: Luminous Broodmoth brings a creature back with a flying
            # counter and will not do it twice, which is why Solemnity is
            # load-bearing in every listed Broodmoth variant.
            tail = line[m.end():m.end() + 90]
            bounded = bool(re.search(r'\bwith\s+[^.]{0,40}\bcounter', tail, re.I))
            route = BLINK if (_BLINK_PHRASE.search(line)
                              and not _FROM_GRAVEYARD.search(line)) else RETURN
            out.append(Supply(route, _kinds_in(m.group(1)),
                              frozenset({'nontoken'}), 1, bounded))
    return tuple(out)


def _demands_of(card):
    """Body demands, each carrying the REST of the cost it sits in.

    A body edge claims dst's cost becomes payable, and that is false when the
    cost has other components the loop must pay every pass. Cauldron of
    Essence is `{1}{B}{G}, {T}, Sacrifice a creature:` -- a body neither
    untaps it nor pays its mana.
    """
    out = []
    text = card['oracle_text']
    for m in _SAC_COST_ANY.finditer(text):
        span = m.group(2).lower()
        k = _kinds_in(span)
        if 'creature' in span or 'permanent' in span:
            k = frozenset()            # generic: any body pays it
        elif not k:
            continue                   # sacrifices something that is not a body
        line_start = text.rfind('\n', 0, m.start()) + 1
        colon = text.find(':', m.end() - 1)
        out.append(Demand(k, _props_in(span), _num(m.group(1)),
                          text[line_start:colon]))
    return tuple(out)


def _trigger_req(card):
    """What the card's OWN re-trigger requires of the body, or None.

    This is the Xathrid check: the loop only re-arms if the body flowing
    through it satisfies the restriction the supplier listens for.
    """
    ks, ps = set(), set()
    for m in _OWN_TRIGGER.finditer(card['oracle_text']):
        ks |= _kinds_in(m.group(1))
        ps |= _props_in(m.group(1))
    if not ks and not ps:
        return None
    return Demand(frozenset(ks), frozenset(ps), 1, '')


def _costed_events(clauses):
    """event -> cheapest mana cost of an ability that PRODUCES it.

    An event edge asserts the producer can fire every pass. When the producing
    ability is activated, that is false unless the loop pays its cost --
    Emiel the Blessed blinks for `{3}` and Redcap Thief's one Treasure does
    not cover it, which is why every listed variant adds a cost reducer.

    `mana_in` cannot answer this: it is the CHEAPEST activation on the card,
    and the loop has to pay the ability that actually carries the edge. Dino
    DNA has a `{1}` imprint and a `{6}` token copy, and it is the `{6}` the
    loop runs through -- reading `{1}` let three Priest-of-Gix pairs close on
    3 mana against a 6 mana cost.
    """
    out = {}
    for ab in _abilities(clauses):
        if ab['head']['type'] != 'COST':
            continue
        cost = _mana_value(ab['head'].get('text_span', ''))
        if not cost:
            continue
        for cl in [ab['head']] + ab['body']:
            for e in _events(cl.get('tags', {}).get('event')):
                out[e] = min(out.get(e, cost), cost)
    return out


def satisfies(supply, demand, rewrites_types=False):
    """Does `supply` VERIFIABLY meet `demand`? Unverifiable -> False.

    `rewrites_types` is the pooled additive channel: with Arcane Adaptation or
    Maskwood Nexus in the tuple you CHOOSE the type, so the kinds axis is
    satisfiable by construction. Only that axis -- see the note above.
    """
    if demand.count > supply.count:
        return False                   # eats more bodies than it yields
    if demand.kinds and not rewrites_types and not (supply.kinds & demand.kinds):
        return False                   # names a type this body lacks
    for p in demand.props:
        if p == 'nontoken' and 'token' in supply.props:
            return False
        if p == 'token' and 'nontoken' in supply.props:
            return False
        if p not in ('token', 'nontoken') and p not in supply.props:
            return False               # `modified` etc -- cannot be verified
    return True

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

    ASYMMETRY THIS ONCE HAD, and why it mattered: it read what a granted
    ability PRODUCES and ignored what it COSTS. Deadeye Navigator profiled
    `mana_in=0, needs_untap=False, demands=0` while granting a `{1}{U}` blink,
    and Presence of Gond, Splinter Twin and Elemental Mastery all grant a
    `{T}` ability and recorded no untap requirement. The miss census found
    those four at the top of its largest bucket -- 570 of the candidate edges
    in "target consumes nothing" -- because the RESOURCE and ENABLE edges that
    would close their loops had nothing to attach to. The cost side is read
    here now, from the same sub-parse.

    Attributing the grantee's `{T}` to the GRANTOR is the same abstraction
    already made for the produces side: the enchanted creature taps, not
    Presence of Gond. That is deliberate and tuple-level -- the Profile models
    what a CARD brings to a chain, not who holds the permission.
    """
    produces, consumes = set(), set()
    g_mana_in, g_untap, g_demands = 0, False, []
    for m in _GRANTED.finditer(oracle_text):
        inner = m.group(1).strip()
        try:
            sub = process_card(inner, is_spell=is_spell, card_name=name)
        except Exception:
            continue          # a fragment that will not parse is not a crash
        for cl in sub:
            if cl['type'] == 'COST':
                span = cl.get('text_span', '')
                v = _mana_value(span)
                # cheapest activation, exactly as the printed-cost path does
                g_mana_in = v if g_mana_in == 0 else min(g_mana_in, v)
                if '{T}' in span:
                    g_untap = True
            evs = _events(cl.get('tags', {}).get('event'))
            if not evs:
                continue
            if cl['type'] in PRODUCER_TYPES:
                produces.update(evs)
            elif cl['type'] in CONSUMER_TYPES:
                consumes.update(evs)
        g_demands.extend(_demands_of({'oracle_text': inner}))
    return produces, consumes, g_mana_in, g_untap, tuple(g_demands)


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
    cons_self, cons_other = set(), set()
    mana_out = mana_in = 0
    untaps = needs_untap = False
    persists = needs_fodder = False
    # Route A is a STATIC or a REPLACEMENT, and section 6 settled that neither
    # emits -- so it is read off the card's text, not off a clause tag. That is
    # capability, which is this layer's job. Route B needs the clause structure
    # and is computed below, once the pipeline has run.
    counter_lock = bool(_COUNTER_LOCK.search(card['oracle_text']))
    # Same layer and same reasoning: a capability the surface emitter cannot
    # see, because no clause says "attack". See _EXTRA_COMBAT.
    if _EXTRA_COMBAT.search(card['oracle_text']):
        produces.add('ATTACKS')
    # A copy of a permanent really does arrive on the battlefield. Useless on
    # its own -- the consumers are self-scoped, so this only bites together
    # with the COPY supply route added in `_supplies_of`. Measured: production
    # alone recovers 0, route alone recovers 0, both recover 27.
    if _ENTERS_AS_COPY.search(card['oracle_text']):
        produces.add('PUT_ONTO_BATTLEFIELD')
    (g_prod, g_cons, g_mana_in, g_untap,
     g_demands) = _granted_capabilities(card['oracle_text'], name,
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
        elif cl['type'] in CONSUMER_TYPES:
            consumes.update(evs)
            # "Whenever ONE OR MORE creatures die" -- a batch consumer.
            span = cl.get('text_span', '')
            if 'one or more' in span.lower():
                batch.update(evs)
            # Track BOTH sides so an event is only called self-scoped when
            # EVERY trigger consuming it is self-scoped. A card with both
            # "When this enters" and "Whenever another creature enters" is
            # still generally consumable.
            (cons_self if _is_self_only_trigger(span, name)
             else cons_other).update(evs)
    # Costs a GRANTED ability brings. Merged with the same rules the printed
    # path uses -- cheapest activation for mana, OR for the untap requirement.
    if g_mana_in:
        mana_in = g_mana_in if mana_in == 0 else min(mana_in, g_mana_in)
    needs_untap = needs_untap or g_untap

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
                   _supplies_of(card, persists), _demands_of(card) + g_demands,
                   _trigger_req(card), _costed_events(clauses),
                   # ETB only -- a self `dies` IS satisfiable by a sac outlet
                   frozenset((cons_self - cons_other) & {'ETB'}),
                   _is_type_rewriter(card))


def build_profiles(cards):
    """Profiles for many cards, keyed by name.

    Deliberately separate from `detect` so the eval can compute this ONCE
    over the corpus and then run tens of thousands of tuples against it --
    re-running the pipeline per tuple would be the difference between
    minutes and days.
    """
    # The creature-type vocabulary is derived from the corpus ONCE, before any
    # card is profiled -- restriction matching reads it, and an empty set fails
    # every type test closed rather than matching everything.
    global CREATURE_TYPES
    cards = list(cards)
    CREATURE_TYPES = _creature_types(cards)
    return {c['name']: profile_card(c) for c in cards}


def _rest_of_cost_payable(cost_span, dst, profiles):
    """Everything in a body-eating cost that is NOT the body: can the tuple
    pay it EVERY pass? Same question `resource` and `enable` already ask, so
    it has to be answered from the same place -- another card in the tuple."""
    if '{T}' in cost_span:
        if not any(p.untaps for p in profiles if p.name != dst.name):
            return False
    need = _mana_value(cost_span)
    if need:
        if not any(p.mana_out >= need for p in profiles if p.name != dst.name):
            return False
    return True


def _reenters(src, dst, profiles):
    """Can `src` put `dst` back onto the battlefield, re-firing its own ETB?

    A BLINK re-enters the same object outright. A graveyard RETURN needs the
    card to BE in a graveyard, so it only counts when something in the tuple
    can put it there -- which is exactly why the listed Felidar Guardian and
    Fiend Hunter variants all carry a sac outlet as the third card.
    """
    routes = {s.route for s in src.supplies}
    # NOT persist: persist re-enters SRC, not dst. Putrid Goblin returning
    # itself does not re-fire Sling-Gang Lieutenant's own enters trigger, and
    # accepting it here kept that pair closing after the self-ETB fix.
    if BLINK in routes or COPY in routes:
        return True
    if RETURN in routes:
        return any(p.demands or 'SACRIFICE' in p.produces or 'DIES' in p.produces
                   for p in profiles if p.name != dst.name)
    return False


def _body_edge(src, dst, locked, profiles, rewrites=False):
    """Does `src` refresh a body `dst`'s COST can eat -- verifiably, and every
    pass? The generalised FODDER edge; see the restriction-matching note."""
    for s in src.supplies:
        # A bounded route returns a body ONCE. Unchanged rule, unchanged
        # reason: without a lock the loop is a straight line.
        if s.bounded and not locked:
            continue
        for d in dst.demands:
            # `rewrites` belongs on BOTH sides. A type rewriter makes a Zombie
            # token count as a Goblin for `Sacrifice a Goblin:` exactly as it
            # makes it count for a Human death trigger; wiring it only to
            # trigger_req left the cost restriction unrelaxed.
            if not satisfies(s, d, rewrites):
                continue
            if not _rest_of_cost_payable(d.cost_span, dst, profiles):
                continue
            # the loop must RE-ARM src: its own trigger restriction has to
            # admit the body that flows back round
            if (src.trigger_req is not None
                    and not satisfies(s, src.trigger_req, rewrites)):
                continue
            return True
    return False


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
    # The additive channel, pooled for the interceptors' reason: a static that
    # rewrites your creatures' types is on the battlefield for every card.
    rewrites = any(p.type_rewriter for p in profiles)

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
                # If the producing ability is ACTIVATED, the loop has to pay
                # its cost every pass -- the same question RESOURCE already
                # asks, applied to the edge that actually carries the cycle.
                need = src.costed_events.get(why.get('via') or want, 0)
                if need and not any(p.mana_out >= need for p in profiles
                                    if p.name != src.name):
                    continue
                # A self-scoped ETB is only satisfied by a route that re-enters
                # THAT permanent. See the note above the BLINK constant.
                if want in dst.self_only and not _reenters(src, dst, profiles):
                    continue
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
            if _body_edge(src, dst, locked, profiles, rewrites):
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
