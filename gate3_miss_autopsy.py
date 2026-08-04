"""TASK 3 — autopsy the 725 missed certified pairs.

Two questions, per the brief repriced twice (§A.9 then §A.10):

  WHY was each miss missed?          -> scopes coverage work
  WHERE would it LAND if recovered?  -> prices it, because task 4 found the
      signal concentrated in a 2.4% tail (LIFE_GAINED 2.914, DISCARD 2.422,
      TOKEN_CREATED 1.878, LIFE_LOST 1.855, SACRIFICE 1.507) while 83.6% of
      the arm sits flat at 1.09-1.14. Recovering a miss into the bulk buys
      almost nothing; into the tail buys a lot.

LANDING STRATUM IS ESTIMATED FROM SPELLBOOK'S OWN `produces` FIELD, not from
our detector -- keeping the estimate independent of the thing being audited,
the same property that makes Spellbook a yardstick at all (§A.7). Anything that
does not map to a named stratum goes to an explicit UNKNOWN bucket rather than
being forced into a guess. Per the brief, the size of UNKNOWN is itself the
finding: an out-of-family mechanic has no emitter yet, so it has no predictable
landing stratum, and pretending otherwise would manufacture precision.

MISS REASONS are read off the detector's own guards by replaying the matching
logic with instrumentation, so each bucket names a mechanism:

  no_events / no_producer / no_consumer  emitter silence, one or both sides
  vocab_gap          both sides emit, nothing the lattice can join
  blocked_cost       a match EXISTS but the activated-cost payability gate fired
  blocked_selfscope  a match EXISTS but the consumer's event is self-scoped and
                     _reenters() found no route
  unexplained        a match exists and NO guard fired -- would contradict the
                     pair being missed, so a nonzero count is a bug signal
  near_body / near_resource / near_enable   no event match, but the body, mana
                     or untap relation was one condition short

blocked_* are the actionable ones: a match existed and a guard refused it. They
are also where the "35 merge-removed pairs" live. That 35 is a NET figure
(360 pre-merge caught minus 325 post), not necessarily 35 specific pairs, since
gains and losses could both have occurred; this measures the blocked set
directly instead of reconstructing a difference.

Run:  python gate3_miss_autopsy.py [--min-decks 20] [--examples N]
"""
import collections
import json
import sys

import corpus_harness as H
import chain_detector as CD
from event_lattice import matches, explain
from eval_chain_detector import EVAL_PATH
from gate1_deck_density import CENSUS

#: Task 4's exclusive-view stratified lifts (§A.10). Tail = carries signal.
STRATUM_LIFT = {
    'event/LIFE_GAINED': 2.914, 'event/DISCARD': 2.422,
    'event/TOKEN_CREATED': 1.878, 'event/LIFE_LOST': 1.855,
    'event/SACRIFICE': 1.507, 'event/DRAW': 1.414, 'enable/FODDER': 1.290,
    'event/DAMAGE_DEALT': 1.222, 'event/PUT_INTO_GRAVEYARD': 1.205,
    'resource/MANA': 1.140, 'event/DIES': 1.135, 'event/ETB': 1.119,
    'enable/UNTAP': 1.091, 'event/LEAVES_BATTLEFIELD': 0.991,
}
TAIL = {s for s, v in STRATUM_LIFT.items() if v >= 1.5}

#: Spellbook `produces` phrasing -> our stratum. Order matters: the more
#: specific phrase must be tested first ("creature token" before "token",
#: "death trigger" before "dies").
PRODUCES_MAP = [
    ('lifegain', 'event/LIFE_GAINED'), ('life gain', 'event/LIFE_GAINED'),
    ('lifeloss', 'event/LIFE_LOST'), ('life loss', 'event/LIFE_LOST'),
    ('drain', 'event/LIFE_LOST'),
    ('sacrifice', 'event/SACRIFICE'),
    ('death trigger', 'event/DIES'), ('dies', 'event/DIES'),
    ('discard', 'event/DISCARD'),
    ('creature token', 'event/TOKEN_CREATED'), ('token', 'event/TOKEN_CREATED'),
    ('mill', 'event/PUT_INTO_GRAVEYARD'),
    ('draw', 'event/DRAW'),
    ('damage', 'event/DAMAGE_DEALT'),
    ('ltb', 'event/LEAVES_BATTLEFIELD'),
    ('leaves the battlefield', 'event/LEAVES_BATTLEFIELD'),
    ('etb', 'event/ETB'), ('enters', 'event/ETB'),
    ('untap', 'enable/UNTAP'),
    ('mana', 'resource/MANA'),
]


def landing_strata(produces):
    """Named strata a variant's outputs map to; empty set means UNKNOWN."""
    out = set()
    for p in produces or ():
        low = p.lower()
        for phrase, stratum in PRODUCES_MAP:
            if phrase in low:
                out.add(stratum)
                break
    return out


def diagnose(pa, pb):
    """Why did detect() find nothing? Replays detect()'s own guards."""
    pair = [pa, pb]
    pooled = tuple(i for p in pair for i in p.interceptors)
    emits_both = False
    for src, dst in ((pa, pb), (pb, pa)):
        if not src.produces or not dst.consumes:
            continue
        emits_both = True
        for want in dst.consumes:
            if not matches(src.produces, want, interceptors=pooled):
                continue
            why = explain(src.produces, want, interceptors=pooled) or {}
            tag = f'{src.name} -> {dst.name} ({want})'
            need = src.costed_events.get(why.get('via') or want, 0)
            if need and not any(p.mana_out >= need for p in pair
                                if p.name != src.name):
                return 'blocked_cost', tag
            if want in dst.self_only and not CD._reenters(src, dst, pair):
                return 'blocked_selfscope', tag
            # A match no guard refused should have produced an edge.
            return 'unexplained', tag
    if not pa.produces and not pb.produces:
        return ('no_events' if not pa.consumes and not pb.consumes
                else 'no_producer'), ''
    if not pa.consumes and not pb.consumes:
        return 'no_consumer', ''
    if emits_both:
        return 'vocab_gap', ''
    for src, dst in ((pa, pb), (pb, pa)):
        if src.supplies and dst.demands:
            return 'near_body', f'{len(src.supplies)}s/{len(dst.demands)}d'
        if src.mana_out and dst.mana_in:
            return 'near_resource', f'{src.mana_out} vs {dst.mana_in}'
        if src.untaps or dst.needs_untap:
            return 'near_enable', ''
    return 'one_side_silent', ''


def main(argv):
    min_decks, n_ex = 20, 4
    for i, a in enumerate(argv):
        if a == '--min-decks':
            min_decks = int(argv[i + 1])
        if a == '--examples':
            n_ex = int(argv[i + 1])

    print("profiling corpus once ...")
    profiles = CD.build_profiles(list(H.cards_with_oracle()))
    variants = json.load(open(EVAL_PATH, encoding='utf-8'))

    by_pair = {}
    for v in variants:
        c = sorted(set(v['cards']))
        if len(c) == 2:
            by_pair[(c[0], c[1])] = v

    decks = []
    for line in open(CENSUS, encoding='utf-8'):
        d = json.loads(line)
        listed = d.get('card_names') or []
        if not listed:
            continue
        cards = {(x if x in profiles else x.split('//')[0].strip())
                 for x in listed}
        cards = {c for c in cards if c in profiles}
        if len(cards) >= 10:
            decks.append(cards)
    freq = collections.Counter()
    for cards in decks:
        freq.update(cards)
    elig = {n for n, c in freq.items() if c >= min_decks}

    scored = [(p, v) for p, v in by_pair.items()
              if p[0] in elig and p[1] in elig]
    print(f"certified pairs in the frozen population: {len(scored):,}")

    missed, caught = [], []
    for pair, v in scored:
        pa, pb = profiles[pair[0]], profiles[pair[1]]
        (caught if CD.detect([pa, pb])['edges'] else missed).append((pair, v))
    r_now = 100 * len(caught) / max(len(scored), 1)
    print(f"  caught {len(caught):,}   missed {len(missed):,}   r = {r_now:.1f}%")

    print(f"\n'card invisible' misses: 0 — EMPTY BY CONSTRUCTION. The frozen")
    print(f"  population is built from cards that resolve to profiles, so the")
    print(f"  268 invisible cards were filtered out upstream and cannot appear")
    print(f"  here. That category belongs to a different population than the")
    print(f"  one the r-gate is frozen on, and must not be counted against it.")

    reasons = collections.Counter()
    examples = collections.defaultdict(list)
    per_pair = {}
    for pair, v in missed:
        why, detail = diagnose(profiles[pair[0]], profiles[pair[1]])
        reasons[why] += 1
        per_pair[pair] = why
        if len(examples[why]) < n_ex:
            examples[why].append(f'{pair[0]} + {pair[1]}'
                                 + (f'   [{detail}]' if detail else ''))

    print(f"\n{'='*84}\nWHY THE {len(missed)} MISSES WERE MISSED\n{'='*84}")
    for why, n in reasons.most_common():
        print(f"  {why:<20} {n:5,}  {100*n/len(missed):5.1f}%")
        for e in examples[why]:
            print(f"       {e}")

    blocked = sum(n for w, n in reasons.items() if w.startswith('blocked_'))
    print(f"\n  ACTIONABLE (a match existed, a guard refused it): {blocked:,} "
          f"({100*blocked/len(missed):.1f}%)")
    if reasons.get('unexplained'):
        print(f"  !! {reasons['unexplained']} 'unexplained' — a match with no "
              f"guard firing contradicts\n     the pair being missed. Treat as "
              f"a bug signal, not a category.")

    print(f"\n{'='*84}\nWHERE THEY WOULD LAND IF RECOVERED\n{'='*84}")
    print(f"  From Spellbook's `produces`, independent of our detector.")
    land = collections.Counter()
    zone_of = {}
    for pair, v in missed:
        s = landing_strata(v.get('produces'))
        if not s:
            land['UNKNOWN'] += 1
            zone_of[pair] = 'UNKNOWN'
            continue
        best = max(s, key=lambda x: STRATUM_LIFT.get(x, 0))
        land[best] += 1
        zone_of[pair] = 'TAIL' if best in TAIL else 'BULK'
    print(f"  {'landing stratum':<28} {'misses':>7} {'lift':>7}")
    for s, n in land.most_common():
        lv = STRATUM_LIFT.get(s)
        print(f"  {s:<28} {n:>7,} {(f'{lv:.3f}' if lv else '—'):>7}"
              f"{'   <- TAIL' if s in TAIL else ''}")
    for z in ('TAIL', 'BULK', 'UNKNOWN'):
        n = sum(1 for p in zone_of if zone_of[p] == z)
        print(f"  {z:<12} {n:5,}  ({100*n/len(missed):.1f}%)")

    print(f"\n{'='*84}\nTHE NUMBER THE POST-COVERAGE GATE NEEDS\n{'='*84}")
    cross = collections.Counter()
    for pair, v in missed:
        cross[(per_pair[pair].startswith('blocked_'), zone_of[pair])] += 1
    print(f"  {'':<14} {'TAIL':>8} {'BULK':>8} {'UNKNOWN':>9}")
    for act in (True, False):
        row = [cross[(act, z)] for z in ('TAIL', 'BULK', 'UNKNOWN')]
        print(f"  {'actionable' if act else 'needs vocab':<14} "
              f"{row[0]:>8,} {row[1]:>8,} {row[2]:>9,}")
    tail_total = cross[(True, 'TAIL')] + cross[(False, 'TAIL')]
    need = int(0.5 * len(scored)) - len(caught)
    print(f"\n  Ceiling on tail-shaped recovery: {tail_total:,} of "
          f"{len(missed):,} misses ({100*tail_total/len(missed):.1f}%).")
    print(f"  r-gate needs 50% of {len(scored):,} = {int(0.5*len(scored)):,} "
          f"caught; we have {len(caught):,}, so {need:,} more pairs "
          f"({100*need/len(missed):.1f}% of the misses).")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
