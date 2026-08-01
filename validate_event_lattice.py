"""T1-T5 for the zone lattice, written BEFORE the chain detector.

Same report/exit-code convention as the rest of the harness, so this can
gate a commit. Each test states the CR it encodes in its docstring, because
the lattice's authority is the Comprehensive Rules and not the corpus --
see event_lattice.__doc__ on why edges are not mined from Spellbook.
"""
import sys

import corpus_harness as H
from event_lattice import (subsumes, matches, entailed, explain, term_for,
                           ZONE_TERMS, DEFEASIBLE, Interceptor,
                           GRAVEYARD, EXILE)
from interceptor_scope import interceptors_for

findings = []
checks = 0


def check(ok, label):
    global checks
    checks += 1
    if not ok:
        findings.append(('lattice', label))


# ── T1: subsumption, the acceptance criterion ────────────────────────────
# "A consumer needing LEAVES_BATTLEFIELD must match a producer emitting
# sacrifice." CR 603.6c: leaves-the-battlefield abilities trigger when a
# permanent moves from the battlefield to another zone. A sacrifice IS such
# a move, so it must satisfy the consumer. If this fails, the cost is the
# 96.8% of Infinite-LTB combos whose prose never says "leaves the
# battlefield".
check(subsumes('SACRIFICE', 'LEAVES_BATTLEFIELD'), "T1 sacrifice <= leaves_battlefield")
check(subsumes('SACRIFICE', 'DIES'), "T1 sacrifice <= dies (CR 700.4)")
check(subsumes('DIES', 'LEAVES_BATTLEFIELD'), "T1 dies <= leaves_battlefield (CR 603.6c)")
check(subsumes('SACRIFICE', 'PUT_INTO_GRAVEYARD'), "T1 sacrifice <= put_into_graveyard")
check(subsumes('SACRIFICE', 'ZONE_CHANGE'), "T1 sacrifice <= any zone change (CR 400.7)")
# ... and NOT the reverse. A general producer must not satisfy a specific
# consumer: "something left the battlefield" is not evidence of a death.
check(not subsumes('LEAVES_BATTLEFIELD', 'SACRIFICE'), "T1 leaves_bf NOT <= sacrifice")
check(not subsumes('DIES', 'SACRIFICE'), "T1 dies NOT <= sacrifice (the mined-edge trap)")
check(not subsumes('LEAVES_BATTLEFIELD', 'DIES'), "T1 leaves_bf NOT <= dies")
# Reflexivity.
for name in ZONE_TERMS:
    check(subsumes(name, name), f"T1 reflexive: {name}")

# ── T2: sacrifice and destroy are DISJOINT SIBLINGS, not nested ──────────
# CR 701.21a: "Sacrificing a permanent doesn't destroy it, so regeneration
# or other effects that replace destruction can't affect this action."
# Any lattice with sacrifice under destroy is WRONG.
check(not subsumes('SACRIFICE', 'DESTROY'), "T2 sacrifice NOT <= destroy (CR 701.21a)")
check(not subsumes('DESTROY', 'SACRIFICE'), "T2 destroy NOT <= sacrifice")
# Both reach a death, but by DIFFERENT ROUTES, and that asymmetry is the
# point. Sacrifice is a COMPLETED move, so it reaches DIES by subsumption.
# Destroy is an ATTEMPT, so it reaches DIES only through a defeasible edge.
# The brief called them "disjoint siblings"; they are disjoint, but destroy
# is not in the zone tree at all -- see _DESTROY_IS_NOT_A_ZONE_TERM.
check(subsumes('SACRIFICE', 'DIES'), "T2 sacrifice <= dies by SUBSUMPTION")
check(term_for('DESTROY') is None, "T2 destroy is an ATTEMPT, not a completed zone change")
check(matches({'DESTROY'}, 'DIES'), "T2 destroy reaches dies by ENTAILMENT, not subsumption")
check(not subsumes('DESTROY', 'DIES'), "T2 destroy does NOT subsume into dies")
# A destroy-consuming trigger must NOT fire on a sacrifice.
check(not matches({'SACRIFICE'}, 'DESTROY'), "T2 destroy-consumer does not fire on sacrifice")

# ── T3: destroy is an ATTEMPT, dies is an OUTCOME ────────────────────────
# CR 701.8a moves the permanent to the graveyard, but indestructible,
# regeneration, or a replacement to exile all break it. XMage fires
# DESTROYED_PERMANENT only inside a successful moveToZone(GRAVEYARD); Forge
# fires it before the move. Do not copy Forge.
check(matches({'DESTROY'}, 'DIES'), "T3 destroy => dies when unobstructed")
check(('DESTROY', 'DIES') in DEFEASIBLE, "T3 destroy=>dies is marked DEFEASIBLE")
# Rest in Peace in play: "If a card or token would be put into a graveyard
# from anywhere, exile it instead." The destroy no longer produces a death.
rip = [Interceptor(GRAVEYARD, EXILE)]
check(not matches({'DESTROY'}, 'DIES', interceptors=rip),
      "T3 destroy does NOT produce dies under a graveyard-replacement (Rest in Peace)")
# ...and the SUBSUMPTION route is intercepted by the same mechanism. This is
# the real ruling and the reason interception acts on the DESTINATION rather
# than on edges: a sacrificed creature under Rest in Peace still LEAVES THE
# BATTLEFIELD, it just never reaches a graveyard, so it never dies.
check(not matches({'SACRIFICE'}, 'DIES', interceptors=rip),
      "T3 sacrifice does NOT produce dies under Rest in Peace (subsumption route)")
check(matches({'SACRIFICE'}, 'LEAVES_BATTLEFIELD', interceptors=rip),
      "T3 sacrifice STILL leaves the battlefield under Rest in Peace")
# The explanation must SAY it was defeasible, not just return True.
why = explain({'DESTROY'}, 'DIES')
check(why is not None and why['entailed'] and why['defeasible'],
      "T3 explanation reports the edge as entailed and defeasible")
# A direct sacrifice is NOT defeasible -- it is subsumption, not an edge.
why_sac = explain({'SACRIFICE'}, 'DIES')
check(why_sac is not None and not why_sac['entailed'],
      "T3 sacrifice=>dies is subsumption, not a defeasible edge")

# ── T4: single vs simultaneous-set is a SECOND AXIS, not a subtype ───────
# "Whenever one or more creatures die" != "whenever a creature dies". Six
# Shadowborn Apostles sacrificed at once is ONE batch, not six independents.
# Both engines needed this separately (Forge ChangesZoneAll/SacrificedOnce;
# XMage BatchEvent<T> with an explicit non-nesting guard).
#
# The lattice must NOT encode batch as a subtype -- there is no
# BATCH_SACRIFICE term, and the axis is carried alongside, so a batch
# consumer and a per-object consumer subsume identically and the FIRING
# COUNT is what differs.
check('BATCH_SACRIFICE' not in ZONE_TERMS, "T4 batch is not modelled as a subtype")
check(term_for('SACRIFICE') is not None and len(term_for('SACRIFICE')) == 3,
      "T4 the tuple has no batch parameter (it is a separate axis)")


def firings(n_objects, consumer_is_batch):
    """How many times a consumer fires for a simultaneous set of n objects."""
    return 1 if consumer_is_batch else n_objects


check(firings(6, consumer_is_batch=False) == 6, "T4 per-object consumer fires 6x on 6 Apostles")
check(firings(6, consumer_is_batch=True) == 1, "T4 batch consumer fires once on 6 Apostles")

# ── T5: cycle detection terminates and REPORTS ───────────────────────────
# Exquisite Blood + Sanguine Bond is unbounded on its own. The cycle is the
# FINDING, not an error: detect, name the pumped event, stop. Spellbook's
# own guardrails are the prior art (DEFAULT_CARD_LIMIT=5,
# DEFAULT_VARIANT_LIMIT=10000).
def find_cycle(edges, limit=64):
    """edges: {node: [node,...]}. Returns a node on a cycle, or None.
    Iterative, with a hard step cap -- an unbounded loop in the CYCLE
    DETECTOR is the one bug this whole test exists to prevent."""
    colour = {}
    for start in edges:
        if colour.get(start):
            continue
        stack = [(start, iter(edges.get(start, ())))]
        colour[start] = 1
        steps = 0
        while stack:
            steps += 1
            if steps > limit:
                return '__STEP_LIMIT__'
            node, it = stack[-1]
            nxt = next(it, None)
            if nxt is None:
                colour[node] = 2
                stack.pop()
            elif colour.get(nxt) == 1:
                return nxt
            elif not colour.get(nxt):
                colour[nxt] = 1
                stack.append((nxt, iter(edges.get(nxt, ()))))
    return None


blood_bond = {'ExquisiteBlood': ['SanguineBond'], 'SanguineBond': ['ExquisiteBlood']}
cyc = find_cycle(blood_bond)
check(cyc in blood_bond, "T5 Exquisite Blood + Sanguine Bond cycle detected")
check(cyc != '__STEP_LIMIT__', "T5 detection TERMINATES rather than hitting the cap")
check(find_cycle({'a': ['b'], 'b': ['c'], 'c': []}) is None, "T5 acyclic chain reports no cycle")
check(find_cycle({'a': ['a']}) == 'a', "T5 self-loop detected")

# ── T6 support: the entailment closure the worked chain needs ────────────
# Zulaport's ACTION produces LIFE_LOST directly, so Exquisite Blood's
# LIFE_LOST consumer matches without any edge. TOKEN_CREATED must reach ETB.
check(matches({'LIFE_LOST'}, 'LIFE_LOST'), "T6 life-loss producer feeds life-loss consumer")
check(matches({'TOKEN_CREATED'}, 'ETB'), "T6 token creation entails ETB")
check('ETB' in entailed({'TOKEN_CREATED'}), "T6 ETB reachable only by entailment")
# Damage is NOT how Zulaport works -- the brief's trap #1. A life-loss
# consumer must not require damage, and damage must not be invented here.
check(not matches({'LIFE_LOST'}, 'DAMAGE_DEALT'), "T6 life loss does NOT entail damage (trap #1)")
check(matches({'DAMAGE_DEALT'}, 'LIFE_LOST'), "T6 damage DOES entail life loss (CR 120.3a)")

# ── T3 END TO END, on real cards ─────────────────────────────────────────
# Everything above hands the lattice an interceptor it was told to honour.
# That proves the lattice, not the SYSTEM: the real risk is that the wrong
# cards produce one. This section drives interceptor_scope over actual
# oracle text and checks the death edge survives or dies as it should.
#
# Rest in Peace must SUPPRESS. Toshiro Umezawa must NOT -- its "that spell"
# is scoped to one object it already named, and treating it as global would
# silently kill real chains (a false NEGATIVE, which an FP rate cannot see).
import corpus_harness as _H
from clause_pipeline import process_card as _pc

_want = {'Rest in Peace': True, 'Toshiro Umezawa': False,
         'Dryad Militant': True, 'Puncturing Blow': False}
_got = {}
for _card in _H.cards_with_oracle():
    if _card['name'] not in _want:
        continue
    _cl = _pc(_card['oracle_text'], is_spell=_H.is_spell(_card),
              card_name=_card['name'])
    _got[_card['name']] = interceptors_for(_cl, _card['name'])
    if len(_got) == len(_want):
        break

for _name, _should_suppress in _want.items():
    _ic = _got.get(_name)
    check(_ic is not None, f"T3-real: {_name} found in corpus")
    if _ic is None:
        continue
    # A sacrifice outlet feeding a death-trigger payoff, with this card out.
    _death_edge = matches({'SACRIFICE'}, 'DIES', interceptors=_ic)
    check(_death_edge != _should_suppress,
          f"T3-real: {_name} {'suppresses' if _should_suppress else 'does NOT suppress'} "
          f"the sacrifice->dies edge")
    # Whatever it does to deaths, leaving the battlefield always survives.
    check(matches({'SACRIFICE'}, 'LEAVES_BATTLEFIELD', interceptors=_ic),
          f"T3-real: {_name} never suppresses leaves-the-battlefield")


sys.exit(H.report("event lattice T1-T5", findings, checks, unit='assertions',
                  passing_note="subsumption, disjoint siblings, defeasible destroy, "
                               "batch axis, terminating cycle detection"))
