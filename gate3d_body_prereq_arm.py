"""STEP 3b -- the SECOND unlisted-prerequisite class, and the ceiling it moves.

A.13 found 185 of the frozen 1,050 need an unlisted third permanent, detected by
a persist/undying prose regex that `gate2b_prereq_arm` labelled "near-certainly a
LOWER bound". §A.15 walked into the rest of it: of the COMBAT family's 92
unrecovered misses, 59 have no side that can cause an attack, and reading their
descriptions turned up two Auras needing a body (`Corrupted Conscience + Super
State`), an equipment needing an attacker (`Astarion + Quietus Spike`), and
"Declare any creature as an attacker" (`Boros Reckoner + Dawnsire`).

THE PREDICATE IS STRUCTURAL, NOT PROSE. A.13's regex reads Spellbook's
description text; this one reads the type line and the oracle text of the cards
themselves:

    An Aura or Equipment must ATTACH to a permanent of some type. If the other
    listed card is neither a permanent of that type nor able to put one onto the
    battlefield, the combo needs an unlisted body.

That is checkable, auditable card-by-card, and does not depend on how a
Spellbook editor phrased a sentence. `Bear Umbra + Najeela` is REACHABLE --
Najeela is a creature, so the Aura has its body and two cards suffice. `Bear
Umbra + Aggravated Assault` is NOT -- neither is a creature and neither makes
one.

DELIBERATELY GENEROUS ON "CAN BE A BODY". A creature, a Vehicle, anything whose
text creates a creature token or returns a creature to the battlefield, and
anything the profiler already credits with a `supplies` route, all count. Being
generous here means the flagged set is a LOWER bound on unreachability and the
resulting ceiling is an UPPER bound -- the same direction of conservatism A.13
took, so the two numbers compose.

REGISTERED EXPECTATION, written before this ran. The check is A.14's: if these
pairs are the same "no pairwise loop" class as the 185, players do not assemble
them as a unit and they must lift like the 185 (1.703), not like clean certified
pairs (4.338).

  ~1.4-2.5  SAME CLASS CONFIRMED. The predicate is finding real unlisted-body
            pairs, the ceiling genuinely drops, and the r-gate's economics
            tighten by exactly the flagged-and-missed count.

  ~3.5-4.5  NOT THE SAME CLASS, and the predicate must NOT be used to shrink the
            ceiling. Pairs lifting like certified combos are pairs players
            assemble as a unit, whatever the type line says -- which would mean
            an Aura's body is so routinely available that needing one costs
            nothing. Structural unreachability would then be the wrong model and
            §A.15 finding 4 would need withdrawing.

  ~2.5-3.5  MIXTURE. Neither reading is licensed; decompose (Aura vs Equipment,
            or by whether the partner is a token-maker) before any ceiling use.

Any outcome outside all three bands is recorded as a miss, as A.13's was.

ONE BASELINE, ONE TABLE. Every arm is swept here together -- A.14's caveat (ii)
is that its baseline included our-edge pairs where A.9's excluded them, so the
two tables must never be mixed. All rows below share this run's baseline and are
comparable to each other and to nothing else.

Run:  python gate3d_body_prereq_arm.py [--min-decks 20] [--audit N]
"""
import collections
import hashlib
import json
import re
import sys

import corpus_harness as H
import chain_detector as CD
from eval_chain_detector import EVAL_PATH
from gate1_deck_density import CENSUS
from gate2_edge_lift import load_identity
from gate2b_prereq_arm import is_unlisted_prereq

import gate_artifacts as GA

#: Loaded ONLY via GA.load_population(); the loader is the verifier.
POP = 'gate_population_v1.json'
OUT = 'unreachable_body_v1.json'

#: `Enchant <what>` -- the type an Aura demands. "Enchant player" and the like
#: name no permanent, so they are not a body prerequisite at all.
_ENCHANT = re.compile(r'\benchant\s+([a-z]+(?:\s+or\s+[a-z]+)*)', re.I)
_EQUIP = re.compile(r'\bequip\b', re.I)
#: Anything that can put a creature onto the battlefield for the Aura to take.
_MAKES_BODY = re.compile(
    r'create[s]?\s[^.]*\bcreature token|creature tokens?'
    r'|put[s]?\s[^.]*\bcreature card[^.]*onto the battlefield'
    r'|return[s]?\s[^.]*\bcreature card[^.]*to the battlefield', re.I)

#: `Enchant X` word -> the card type that satisfies it. Anything unlisted is
#: treated as UNSATISFIABLE-BY-THE-PARTNER only if we can name the type; an
#: unrecognised word is treated as "not a body prerequisite" (generous).
_ENCHANT_TYPE = {
    'creature': 'Creature', 'artifact': 'Artifact', 'land': 'Land',
    'enchantment': 'Enchantment', 'permanent': None,      # any permanent
    'planeswalker': 'Planeswalker', 'battle': 'Battle',
}
_NONPERMANENT = ('Instant', 'Sorcery')


def _types(card):
    return (card.get('types') or '') + ' ' + (card.get('subtypes') or '')


def attaches_to(card):
    """The card type this Aura/Equipment must attach to, or None if it needs no
    body. `None` inside a (True, None) result means 'any permanent'."""
    sub = card.get('subtypes') or ''
    txt = card.get('oracle_text') or ''
    if 'Equipment' in sub or (_EQUIP.search(txt) and 'Artifact' in (card.get('types') or '')):
        return True, 'Creature'
    if 'Aura' in sub:
        m = _ENCHANT.search(txt)
        if not m:
            return True, 'Creature'      # an Aura with no readable Enchant line
        head = m.group(1).split()[0].lower()
        if head not in _ENCHANT_TYPE:
            return False, None           # "enchant player" and friends
        return True, _ENCHANT_TYPE[head]
    return False, None


def can_be_body(card, profile, want):
    """Could this card BE, or PRODUCE, the permanent the partner must attach to?

    Generous by design -- every 'yes' here shrinks the flagged set.
    """
    t = _types(card)
    if want is None:                     # "enchant permanent"
        return not any(x in t for x in _NONPERMANENT)
    if want in t:
        return True
    if want == 'Creature':
        if 'Vehicle' in t:               # crews into a creature
            return True
        if _MAKES_BODY.search(card.get('oracle_text') or ''):
            return True
        if profile.supplies:             # the profiler already credits a route
            return True
    return False


def needs_unlisted_body(pair, cards, profiles):
    """True iff one listed card must attach to a permanent the other cannot be
    or make."""
    for i, j in ((0, 1), (1, 0)):
        need, want = attaches_to(cards[pair[i]])
        if not need:
            continue
        if not can_be_body(cards[pair[j]], profiles[pair[j]], want):
            return True
    return False


def newcell():
    return {'n': 0, 'co': 0.0, 'exp': 0.0}


def pooled(c):
    return c['co'] / c['exp'] if c['exp'] else float('nan')


def main(argv):
    min_decks, n_audit = 20, 12
    for i, a in enumerate(argv):
        if a == '--min-decks':
            min_decks = int(argv[i + 1])
        if a == '--audit':
            n_audit = int(argv[i + 1])

    print("profiling corpus once ...")
    profiles = CD.build_profiles(list(H.cards_with_oracle()))
    cards = {c['name']: c for c in H.cards_with_oracle()}
    ident = load_identity()
    variants = json.load(open(EVAL_PATH, encoding='utf-8'))
    by = {tuple(sorted(set(v['cards']))): v for v in variants
          if len(v['cards']) == 2 and len(set(v['cards'])) == 2}

    pop = GA.load_population()
    frozen = [tuple(p) for p in pop['pairs']]
    print(f"frozen population: {pop['n']:,} pairs (artifact)")

    persist = {p for p in frozen if is_unlisted_prereq(p, by[p], cards)}
    body = {p for p in frozen if needs_unlisted_body(p, cards, profiles)}
    clean = set(frozen) - persist - body
    print(f"  A.13 persist/undying arm      : {len(persist):,}")
    print(f"  NEW attachment-body arm       : {len(body):,} "
          f"({len(body & persist):,} overlap with A.13's)")
    print(f"  clean certified remainder     : {len(clean):,}")

    caught = {p for p in frozen
              if CD.detect([profiles[p[0]], profiles[p[1]]])['edges']}
    bad = persist | body
    ceil = (len(frozen) - len(bad - caught)) / len(frozen)
    old = (len(frozen) - len(persist - caught)) / len(frozen)
    print(f"\n  caught {len(caught):,}  r = {100*len(caught)/len(frozen):.1f}%")
    print(f"  CEILING on the frozen population: {100*ceil:.1f}%   "
          f"(was {100*old:.1f}% counting A.13's arm alone)")
    print(f"  r-gate threshold is 50% -> gate is "
          f"{'STILL SATISFIABLE' if ceil >= 0.5 else 'VOID per A.13 ruling'}")
    reach = len(frozen) - len(caught) - len(bad - caught)
    need = int(0.5 * len(frozen)) - len(caught)
    print(f"  reachable misses remaining: {reach:,}; need {need:,} of them "
          f"({100*need/max(reach,1):.0f}%)")

    print(f"\n  AUDIT -- {n_audit} sampled from the new arm, read against "
          f"Spellbook's own description:")
    for p in sorted(body - persist)[::max(1, len(body - persist)//n_audit)][:n_audit]:
        d = (by[p].get('description') or '').replace('\n', ' ')
        need_a = attaches_to(cards[p[0]])[0]
        who = p[0] if need_a else p[1]
        print(f"\n   {p[0]} + {p[1]}")
        print(f"     attacher: {who}  [{cards[who].get('subtypes')}]")
        print(f"     {d[:200]}")

    # ── sweep, one baseline for every arm ────────────────────────────────
    cons = set()
    for v in variants:
        c = sorted(set(v['cards']))
        if len(c) != 3:
            continue
        for i in range(3):
            for j in range(i + 1, 3):
                cons.add((c[i], c[j]))
    cons -= set(by)

    decks, dci = [], []
    for line in open(CENSUS, encoding='utf-8'):
        d = json.loads(line)
        listed = d.get('card_names') or []
        if not listed:
            continue
        cs = {(x if x in profiles else x.split('//')[0].strip()) for x in listed}
        cs = {c for c in cs if c in profiles}
        if len(cs) < 10:
            continue
        cmd = d.get('commander') or ''
        ci = ident[cmd] if cmd in ident else 0
        if cmd not in ident:
            for n in cs:
                ci |= ident.get(n, 0)
        decks.append(cs)
        dci.append(ci)
    freq = collections.Counter()
    for cs in decks:
        freq.update(cs)
    elig = sorted(n for n, c in freq.items() if c >= min_decks)
    es = set(elig)
    bits = {n: 0 for n in elig}
    for i, cs in enumerate(decks):
        b = 1 << i
        for n in cs & es:
            bits[n] |= b
    legal = [0] * 32
    for i, ci in enumerate(dci):
        b = 1 << i
        for m in range(32):
            if ci & m == m:
                legal[m] |= b
    ln = [x.bit_count() for x in legal]
    ordered = sorted(elig, key=lambda n: freq[n])
    dec = {n: min(9, r * 10 // len(ordered)) for r, n in enumerate(ordered)}

    print("\nsweeping every pair ...")
    tot = collections.defaultdict(newcell)
    cell = collections.defaultdict(newcell)
    for i, a in enumerate(elig):
        ba, ma, da = bits[a], ident.get(a, 0), dec[a]
        for b in elig[i + 1:]:
            m = ma | ident.get(b, 0)
            lg = legal[m]
            nA = (ba & lg).bit_count()
            nB = (bits[b] & lg).bit_count()
            nm = ln[m]
            if not nA or not nB or not nm:
                continue
            co = (ba & bits[b] & lg).bit_count()
            exp = nA * nB / nm
            pr = (a, b)
            tag = ('body' if pr in body and pr not in persist
                   else 'persist' if pr in persist
                   else 'clean' if pr in clean
                   else 'cons' if pr in cons else '-')
            for c in (tot[tag], cell[(min(da, dec[b]), max(da, dec[b])), tag]):
                c['n'] += 1
                c['co'] += co
                c['exp'] += exp

    base = tot['-']
    b0 = pooled(base)

    def strat(tag, min_cell=30):
        rs, ws, used, kept = [], [], 0, 0
        for (key, t), c in cell.items():
            if t != tag:
                continue
            used += c['n']
            d = cell.get((key, '-'))
            if c['n'] < min_cell or not d or d['n'] < 30 or not d['co']:
                continue
            rs.append(pooled(c) / pooled(d))
            ws.append(c['n'])
            kept += c['n']
        v = (sum(r * w for r, w in zip(rs, ws)) / sum(ws)) if ws else float('nan')
        return v, kept, used

    print(f"\n{'='*88}\nSTEP 3b -- the new arm on the ladder (ONE baseline, this "
          f"table only)\n{'='*88}")
    print(f"  baseline (unlabelled): {base['n']:,} pairs, pooled {b0:.3f}\n")
    print(f"  {'arm':<36} {'pairs':>8} {'pooled':>8} {'vs base':>9}")
    for label, tag in (('NEW attachment-body', 'body'),
                       ('A.13 persist/undying (185)', 'persist'),
                       ('clean certified remainder', 'clean'),
                       ('constituent of 3-card', 'cons')):
        c = tot[tag]
        print(f"  {label:<36} {c['n']:>8,} {pooled(c):>8.3f} "
              f"{pooled(c)/b0:>9.3f}")

    print(f"\n  STRATIFIED, multi-threshold with coverage:")
    print(f"  {'arm':<28}" + ''.join(f'{f"@{m}":>16}' for m in (30, 15, 10, 5)))
    for label, tag in (('NEW attachment-body', 'body'),
                       ('persist/undying (185)', 'persist'),
                       ('clean certified', 'clean'),
                       ('constituent', 'cons')):
        cells = []
        for m in (30, 15, 10, 5):
            v, k, u = strat(tag, m)
            cells.append(f'{v:.3f} ({100*k/max(u,1):.0f}%)')
        print(f"  {label:<28}" + ''.join(f'{c:>16}' for c in cells))

    print(f"\n  REGISTERED BANDS: ~1.4-2.5 same class, ceiling drops | "
          f"~3.5-4.5 NOT the class, do not shrink the ceiling | "
          f"~2.5-3.5 mixture, decompose first")

    pairs_out = sorted(body)
    doc = {
        'n': len(pairs_out),
        'sha256': hashlib.sha256(
            json.dumps([list(p) for p in pairs_out], sort_keys=True).encode()
        ).hexdigest(),
        'predicate': ('An Aura or Equipment must attach to a permanent of some '
                      'type; the other listed card is neither such a permanent '
                      'nor able to put one onto the battlefield.'),
        'predicate_source': 'gate3d_body_prereq_arm.needs_unlisted_body',
        'derived_from': POP,
        'note': ('A derived annotation on the frozen population, NOT a revision '
                 'of it. The r-gate denominator remains 1,050 per A.13. '
                 'Generous on "can be a body", so this is a LOWER bound on '
                 'unreachability and the ceiling it implies is an UPPER bound.'),
        'overlaps_persist_arm': sorted(list(p) for p in (body & persist)),
        'pairs': [list(p) for p in pairs_out],
    }
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(doc, f, indent=1)
    print(f"\n  -> {OUT}  ({doc['n']} pairs, sha256 {doc['sha256'][:16]}...)")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
