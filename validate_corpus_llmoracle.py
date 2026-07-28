"""
Tier D: the LLM oracle sweep. Phases 1-3 of the reliability plan.

WHAT THIS IS FOR
----------------
98.4% of the corpus is marked RULE. Nothing measures whether that confidence
is warranted. A1-A6 check STRUCTURE, B1-B3 check INVARIANCE, A' cross-oracle
checks LINE KIND only -- none of them can say "this tag has the wrong value",
and all of them can only find defects someone thought to look for.

This runs a third independent encoder over the same clauses and reports where
it disagrees. Two oracles, in layers:

  Phase 1  SPLITTER   raw oracle text -> proposed clause boundaries.
                      Stage 1's FIRST corpus-scale check ever: macro F1 1.000
                      on 31 gold cards is the whole of the existing evidence.
  Phase 2  CLAUSE     clause + structural context -> type/tags/values.
  Phase 3  CLUSTER    group disagreements, rank, and filter self-inconsistent
                      ones.

FRAMING, INHERITED FROM validate_corpus_crossoracle AND NON-NEGOTIABLE
---------------------------------------------------------------------
Every finding means "one of these two is wrong", never "the pipeline is
wrong". The oracle here is a ~24B local model that scored 96.6% on gold type
and 0.64 tag-key F1 -- it is a peer, not an authority, and on several fields
it is worse than the pipeline. A report phrased as "the pipeline has N bugs"
would be wrong about most of them and would rightly get muted.

WHY DISAGREEMENTS ARE CLUSTERED, NEVER READ ONE AT A TIME
---------------------------------------------------------
Base rates make the raw queue nearly useless. At ~97% pipeline accuracy and
an oracle that agrees ~85% of the time when the pipeline is right, you get
roughly 15 false alarms per 2 real findings -- about 13% precision. Reading
that list top to bottom is how a reviewer burns a day and concludes the
oracle is noise.

The separation comes from STRUCTURE, not from the oracle being smart:
  - pipeline defects are REGEX-driven, so they recur on a shared clause
    template -- dense, template-correlated clusters;
  - oracle noise is idiosyncratic, so it scatters across many distinct
    templates -- diffuse.
So we group by (normalized clause template, disagreement signature) and rank
by cluster size and within-cluster consistency. Precision at the TOP of that
ranking is high even though per-disagreement precision is poor. This is the
same instinct as crossoracle's "the small cells are the bug-dense ones",
applied to a much noisier oracle.

THE GATE LICENSES THIS SWEEP
----------------------------
llm_oracle_scope.json (written by llm_oracle_calibrate.py --emit-scope) says
which fields the oracle is good enough to be believed about. This module
REFUSES TO RUN without it, and honors it per field:
    usable        -> disagreements reported and clustered
    cluster_only  -> clusters reported only above a size floor; never singly
    exclude       -> field skipped entirely
That is what stops the sweep from quietly exceeding what was measured. On the
current gate, `keyword` (recall 0.07) and `refers_to_prior` (0.33) are
excluded -- sweeping them would produce thousands of confident wrong
disagreements.

Run:
  python validate_corpus_llmoracle.py --phase split  --limit 400
  python validate_corpus_llmoracle.py --phase clause --head 4000 --tail 2000
  python validate_corpus_llmoracle.py --phase clause --selfcheck   # 3x filter
"""
import json
import os
import random
import re
import sys
from collections import Counter, defaultdict

import corpus_harness as H
import clause_vocabulary as V
import llm_oracle_prompts as P
from corpus_review_queue import normalize_text
from llm_oracle import Oracle

SCOPE_PATH = os.path.join(H.PARSER_DIR, 'llm_oracle_scope.json')

# Below this measured reliability, a (field, direction) pair is reported as a
# suppressed count rather than as leads. 0.70 is a judgement call, not a
# derived constant -- it is roughly where the queue stops being worth a
# human's time given ~97% pipeline accuracy. Raise it to see less noise,
# lower it to trade precision for recall.
DIRECTION_FLOOR = 0.70

# Systematic NAMING differences, seeded from the gate's confusion pairs on
# 148 known-truth clauses. Anything left after applying this table is a
# genuine disagreement worth reading. crossoracle needed the same table or
# its off-diagonal was "~24,000 lines of pure taxonomy noise"; this oracle
# invents vocabulary freely, so it needs one more.
#
# Format: (field, pipeline_value, oracle_value) -- order-insensitive.
EQUIVALENT = {
    ('restriction', 'YOU', 'YOU_CONTROL'),
    ('restriction', 'OPPONENT', 'TARGET_OPPONENT'),
    ('restriction', 'THAT_PLAYER', 'DEFENDING_PLAYER'),
    ('event', 'BECOMES_BLOCKED', 'BECOMES_BLOCKED_BY'),
    ('event', 'COMBAT_DAMAGE_DEALT', 'DAMAGE_DEALT'),
    ('target_scope', 'NONE', 'ALL'),      # blanket-vs-unselected, gold-ambiguous
    # DELIBERATE, and NOT cosmetic: the pipeline emits THIS_TURN where gold
    # declares UNTIL_EOT. That drift is a KNOWN OPEN RULING (handoff item 7,
    # clause_vocabulary.OBSERVED_UNDECLARED), not a discovery -- and it
    # affects 1,518 clauses, so leaving it in would swamp every other
    # cluster. Suppressed here so the sweep can surface things we do NOT
    # already know. Remove this line once the ruling lands.
    ('duration', 'THIS_TURN', 'UNTIL_EOT'),
}


def _safe(s):
    enc = getattr(sys.stdout, 'encoding', None) or 'utf-8'
    return str(s).encode(enc, errors='replace').decode(enc)


def load_scope():
    if not os.path.exists(SCOPE_PATH):
        raise SystemExit(
            f"{SCOPE_PATH} not found.\n"
            "The sweep is licensed by the gold gate -- run it first:\n"
            "  python llm_oracle_calibrate.py --model <m> --emit-scope")
    with open(SCOPE_PATH, encoding='utf-8') as f:
        return json.load(f)


# ══════════════════════════════════════════ pipeline output WITH context

def process_with_context(card):
    """clause_pipeline.process_card drops the structural context that
    _flatten computed (segment_kind / in_choice_mode / is_choice_header) --
    it only keeps text/type/tags/values. The oracle NEEDS that context or its
    type verdicts are unusable (type_classifier.py:109 decides STATIC vs
    ACTION from exactly those fields).

    Rather than modify the pipeline for a read-only check, re-derive it the
    same way and ASSERT the two walks stayed aligned. If process_card's
    flattening ever changes, this fails loudly instead of silently pairing
    clause i's text with clause j's context.
    """
    from clause_pipeline import process_card, _flatten, _NAME_SENTINEL
    from clause_splitter import split_card

    oracle_text = card['oracle_text']
    name = card['name']
    spell = H.is_spell(card)

    masked = oracle_text
    if name and name in oracle_text:
        masked = oracle_text.replace(name, _NAME_SENTINEL)

    ctx = [(t, kh, sk, ic, ih)
           for t, kh, sk, ic, ih in _flatten(split_card(masked, is_spell=spell))]
    clauses = process_card(oracle_text, is_spell=spell, card_name=name)

    if len(ctx) != len(clauses):
        return None                     # flattening drift; caller counts it
    out = []
    for (text, kind_hint, seg_kind, in_choice, is_header), cl in zip(ctx, clauses):
        out.append((cl, {
            'card': name,
            'text': cl['text_span'],
            'segment_kind': seg_kind,
            'is_spell': spell,
            'in_choice_mode': in_choice,
            'is_choice_header': is_header,
            'kind_hint': kind_hint,
        }))
    return out


# ═══════════════════════════════════════════════════ sampling (head + tail)

def build_sample(head_n, tail_n, seed=20260728):
    """Review UNITS, not clause instances -- the head is heavily weighted
    (top 50 units stand for 29.5% of clauses) so a head-only sweep would
    re-work exactly the population corpus_review_queue already covered. The
    random tail is where undiscovered error classes are most likely to sit,
    and sampling it keeps the tail MEASURABLE rather than merely unvisited.
    """
    units = {}
    misaligned = 0
    for card in H.cards_with_oracle():
        got = process_with_context(card)
        if got is None:
            misaligned += 1
            continue
        for cl, ctx in got:
            norm = normalize_text(cl['text_span'])
            u = units.get(norm)
            if u is None:
                units[norm] = {'n': 1, 'clause': cl, 'ctx': ctx}
            else:
                u['n'] += 1

    ranked = sorted(units.items(), key=lambda kv: -kv[1]['n'])
    head = ranked[:head_n]
    rest = ranked[head_n:]
    rng = random.Random(seed)
    tail = rng.sample(rest, min(tail_n, len(rest)))
    return head, tail, len(units), misaligned


# ═══════════════════════════════════════════════════ Phase 1: split oracle

def _norm_span(s):
    return ' '.join(s.strip().rstrip('.').split()).lower()


def _classify_split_diff(mine, theirs):
    """Name the SHAPE of a boundary disagreement mechanically.

    A bare agreement rate is not actionable -- 42% could mean the splitter is
    broken or the oracle is. But most disagreement shapes identify their own
    culprit without any human reading:

      oracle_kept_reminder  the oracle emitted a span containing parenthesised
                            reminder text. The prompt tells it to drop
                            reminder text and the splitter is right to. ORACLE.
      oracle_merged         some oracle span contains two or more whole
                            pipeline spans -- it failed to split (typically
                            trigger from effect). ORACLE.
      oracle_split_finer    some pipeline span contains two or more whole
                            oracle spans. Could be either: genuine
                            over-splitting by the oracle, or the splitter
                            swallowing a compound. WORTH READING.
      boundary_shift        neither contains the other; the cut moved.
                            WORTH READING -- this is where a real splitter
                            defect would show up.
    """
    if any('(' in t for t in theirs) and not any('(' in m for m in mine):
        return 'oracle_kept_reminder'
    for t in theirs:
        if sum(1 for m in mine if m and m in t) >= 2:
            return 'oracle_merged'
    for m in mine:
        if sum(1 for t in theirs if t and t in m) >= 2:
            return 'oracle_split_finer'
    return 'boundary_shift'


def run_split(model, limit, workers, seed=20260728):
    from clause_pipeline import _NAME_SENTINEL

    cards = [c for c in H.cards_with_oracle()]
    rng = random.Random(seed)
    sample = rng.sample(cards, min(limit, len(cards)))

    oracle = Oracle(model=model)
    sysmsg = P.split_system()
    prompts, metas = [], []
    for card in sample:
        name = card['name']
        masked = card['oracle_text']
        if name and name in masked:
            masked = masked.replace(name, _NAME_SENTINEL)
        prompts.append({'prompt': P.split_user(masked), 'system': sysmsg,
                        'num_predict': 700, 'temperature': 0.0, 'seed': 1})
        metas.append((card, masked))

    got = oracle.generate_many(prompts, workers=workers, label='split')

    stats = Counter()
    findings = []
    for (card, masked), g in zip(metas, got):
        parsed = g['parsed'] if g else None
        if parsed is None:
            stats['parse_fail'] += 1
            continue
        prop = parsed.get('clauses')
        if not isinstance(prop, list):
            stats['bad_shape'] += 1
            continue
        prop = [str(x) for x in prop if isinstance(x, str) and x.strip()]

        # The oracle is required to emit verbatim substrings. Anything else
        # is the oracle's failure, not a splitter finding -- count it and
        # move on, exactly as A2 refuses to normalize.
        non_verbatim = [s for s in prop if s.strip() not in masked]
        if non_verbatim:
            stats['non_verbatim'] += 1

        got_c = process_with_context(card)
        if got_c is None:
            stats['misaligned'] += 1
            continue
        # The oracle saw MASKED text; process_card un-masks its spans on the
        # way out. Comparing the two directly makes every card that names
        # itself look like a boundary disagreement ("exile turtles in time"
        # vs "exile selfcardname"). Mask the pipeline side too, so both are
        # in the same alphabet.
        name = card['name']
        def _m(s):
            return s.replace(name, _NAME_SENTINEL) if name and name in s else s
        mine = [_norm_span(_m(cl['text_span'])) for cl, _ in got_c]
        theirs = [_norm_span(s) for s in prop]
        stats['cards'] += 1
        if mine == theirs:
            stats['exact'] += 1
            continue
        ms, ts = set(mine), set(theirs)
        if ms == ts:
            stats['same_set_diff_order'] += 1
            continue
        stats['differ'] += 1
        findings.append({
            'card': card['name'],
            'shape': _classify_split_diff(mine, theirs),
            'only_pipeline': sorted(ms - ts),
            'only_oracle': sorted(ts - ms),
            'n_pipeline': len(mine), 'n_oracle': len(theirs),
        })
        stats['shape:' + findings[-1]['shape']] += 1
    oracle.cache.close()
    return stats, findings


# ══════════════════════════════════════════════════ Phase 2: clause oracle

def _norm_val(v):
    if isinstance(v, list):
        return tuple(sorted(str(x).upper() for x in v))
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return v
    return (str(v).upper(),)


def _equiv(field, a, b):
    return (field, a, b) in EQUIVALENT or (field, b, a) in EQUIVALENT


def run_clause(model, sample, workers, scope, selfcheck=False):
    oracle = Oracle(model=model)
    sysmsg = P.closed_system()
    reqs = [{'prompt': P.closed_user(u['ctx']), 'system': sysmsg,
             'num_predict': 500, 'temperature': 0.0, 'seed': 1}
            for _, u in sample]
    got = oracle.generate_many(reqs, workers=workers, label='clause')

    fields = scope['fields']
    disagreements = []
    stats = Counter()

    for (norm, u), g in zip(sample, got):
        parsed = g['parsed'] if g else None
        stats['n'] += 1
        if parsed is None:
            stats['parse_fail'] += 1
            continue
        cl = u['clause']
        p_tags = {k: v for k, v in (cl['tags'] or {}).items()
                  if not k.startswith('_')
                  and k not in V.PIPELINE_ONLY_TAG_KEYS}
        o_tags = parsed.get('tags') or {}
        if not isinstance(o_tags, dict):
            o_tags = {}
        o_tags = {k: v for k, v in o_tags.items() if v is not None and v != []}

        # --- type
        o_type = str(parsed.get('type', '')).upper().strip()
        if cl['type'] not in ('COST', 'CHOICE') and o_type and o_type != cl['type']:
            disagreements.append({
                'norm': norm, 'field': 'type', 'n': u['n'],
                'pipeline': cl['type'], 'oracle': o_type,
                'text': cl['text_span'], 'card': u['ctx']['card'],
            })

        # --- tags, honoring the gate's per-field licence
        for k in set(p_tags) | set(o_tags):
            verdict = fields.get(k, {}).get('verdict', 'exclude')
            if verdict == 'exclude':
                stats[f'skipped:{k}'] += 1
                continue
            pv, ov = p_tags.get(k), o_tags.get(k)
            if pv is not None and ov is not None:
                if _norm_val(pv) == _norm_val(ov):
                    continue
                if _equiv(k, str(pv), str(ov)):
                    stats['equiv_suppressed'] += 1
                    continue
                kind = 'value'
            elif pv is None:
                kind = 'pipeline_missing'
            else:
                kind = 'oracle_missing'
            disagreements.append({
                'norm': norm, 'field': k, 'kind': kind, 'n': u['n'],
                'pipeline': pv, 'oracle': ov, 'verdict': verdict,
                'text': cl['text_span'], 'card': u['ctx']['card'],
            })

    # --- Phase 3 self-consistency: only on the DISAGREEMENT set, so it costs
    # a fraction of a full re-sweep. An oracle that contradicts itself across
    # seeds was never evidence of anything.
    if selfcheck and disagreements:
        by_norm = {}
        for d in disagreements:
            by_norm.setdefault(d['norm'], d)
        items = list(by_norm.items())
        print(f"\n[selfcheck] re-running {len(items)} disagreeing units x2")
        votes = defaultdict(list)
        for extra_seed in (2, 3):
            reqs2 = []
            for norm, d in items:
                u = next(uu for nn, uu in sample if nn == norm)
                reqs2.append({'prompt': P.closed_user(u['ctx']), 'system': sysmsg,
                              'num_predict': 500, 'temperature': 0.7,
                              'seed': extra_seed})
            got2 = oracle.generate_many(reqs2, workers=workers,
                                        label=f'selfcheck{extra_seed}')
            for (norm, _), g2 in zip(items, got2):
                pp = g2['parsed'] if g2 else None
                votes[norm].append(pp)
        stable = set()
        for norm, d in items:
            vs = votes.get(norm, [])
            f = d['field']
            def val_of(pp):
                if pp is None:
                    return '<none>'
                if f == 'type':
                    return str(pp.get('type', '')).upper()
                return str((pp.get('tags') or {}).get(f))
            seen = {val_of(pp) for pp in vs}
            if len(seen) == 1 and str(d['oracle']).upper() in {
                    s.upper() for s in seen}:
                stable.add(norm)
        before = len(disagreements)
        disagreements = [d for d in disagreements if d['norm'] in stable]
        stats['selfcheck_dropped'] = before - len(disagreements)

    oracle.cache.close()
    return stats, disagreements


# ═══════════════════════════════════════════════════ Phase 3: clustering

def cluster(disagreements, scope):
    """Group by (field, kind, pipeline->oracle). A pipeline defect is a
    regex, so it recurs across many DISTINCT templates with the SAME
    signature; oracle noise does not. Rank by clause weight, then by how
    many distinct templates share the signature."""
    groups = defaultdict(lambda: {'units': 0, 'clauses': 0, 'norms': set(),
                                  'examples': []})
    for d in disagreements:
        sig = (d['field'], d.get('kind', 'type'),
               str(d['pipeline']), str(d['oracle']))
        g = groups[sig]
        g['units'] += 1
        g['clauses'] += d['n']
        g['norms'].add(d['norm'])
        if len(g['examples']) < 3:
            g['examples'].append((d['card'], d['text']))
    # Rank by EXPECTED YIELD, not raw weight. Raw weight puts the highest-
    # frequency templates on top, which is also exactly where the oracle's
    # systematic over-emission concentrates -- the first run's top cluster
    # was "oracle tags Storm Crow's 'Flying' with target_type=CREATURE",
    # 10,403 clauses of pure oracle noise.
    #
    # The gate already measured, per field, how much to believe each
    # DIRECTION of disagreement:
    #   pipeline_missing (oracle emitted, pipeline did not) is only as
    #       trustworthy as the oracle's PRECISION on that field;
    #   oracle_missing (pipeline emitted, oracle did not) is only as
    #       trustworthy as the oracle's RECALL.
    # A field where the oracle fires constantly and is right 60% of the time
    # produces mountains of pipeline_missing noise; the same field's
    # oracle_missing findings can still be worth reading. Using the gate's
    # own numbers to interpret the sweep is what closes the loop between
    # Phase 0 and Phase 3.
    #
    # Template spread is the second factor: a regex defect recurs across many
    # DISTINCT templates, oracle noise does not.
    # DIRECTIONAL gating. Weighting by trust was not enough on its own: the
    # first ranked run still opened with 10,403 clauses of "oracle tags Storm
    # Crow's 'Flying' with target_type=CREATURE", because 0.61 precision
    # times an enormous population still outranks everything. 40% of a huge
    # number is a huge number of false leads.
    #
    # The gate's verdict is really per (field, DIRECTION), not per field. A
    # field can be trustworthy one way and useless the other: target_scope
    # has recall 0.85 (so the oracle FAILING to emit what the pipeline
    # emitted is informative) but precision 0.60 (so the oracle emitting what
    # the pipeline lacks is mostly its own over-firing). Below the floor, a
    # direction is suppressed and COUNTED -- never silently dropped, because
    # a suppressed population is exactly the kind of thing that later reads
    # as "we checked that".
    rows, suppressed = [], Counter()
    for sig, g in groups.items():
        field, kind, _, _ = sig
        f = scope['fields'].get(field, {})
        if kind == 'pipeline_missing':
            trust = f.get('precision', 0.5)
        elif kind == 'oracle_missing':
            trust = f.get('recall', 0.5)
        else:
            trust = f.get('value_acc', 0.5)
        if trust < DIRECTION_FLOOR:
            suppressed[f'{field}/{kind}'] += g['clauses']
            continue
        ntmpl = len(g['norms'])
        # sqrt-damp raw weight so one enormous template cannot outrank a
        # defect spread across 40 of them.
        score = (g['clauses'] ** 0.5) * ntmpl * trust
        rows.append((score, g['clauses'], ntmpl, trust, sig, g))
    rows.sort(key=lambda r: -r[0])
    return rows, suppressed


def report_clusters(rows, suppressed, scope, top=25):
    H.section("DISAGREEMENT CLUSTERS (ranked by clause weight)")
    print("  'one of these two is wrong' -- never read as 'the pipeline is wrong'.")
    print("  A signature spanning MANY distinct templates is regex-shaped and")
    print("  is the bug-dense end; a one-template signature is usually noise.\n")
    print("  'trust' is the gate's measured reliability for THIS field in THIS")
    print("  direction -- oracle precision for pipeline_missing, recall for")
    print("  oracle_missing. Low trust = the oracle is the likely culprit.\n")
    print(f"  {'score':>7} {'clauses':>8} {'tmpl':>5} {'trust':>6}  "
          f"{'field':<15} {'kind':<16} pipeline -> oracle")
    for score, clauses, ntmpl, trust, sig, g in rows[:top]:
        field, kind, pv, ov = sig
        v = scope['fields'].get(field, {}).get('verdict', '?')
        flag = '  [cluster-only]' if v == 'cluster_only' else ''
        print(f"  {score:>7.0f} {clauses:>8,} {ntmpl:>5} {trust:>6.2f}  "
              f"{field:<15} {kind:<16} "
              f"{_safe(pv)[:18]} -> {_safe(ov)[:18]}{flag}")
        for card, text in g['examples'][:1]:
            print(f"            e.g. [{_safe(card)}] {_safe(text)[:74]}")
    if suppressed:
        H.section(f"SUPPRESSED -- below the {DIRECTION_FLOOR} reliability floor")
        print("  Counted, not dropped. The oracle is not good enough in these")
        print("  directions for the leads to be worth reading; that is a fact")
        print("  about the ORACLE, not evidence the pipeline is correct here.")
        for k, v in suppressed.most_common(12):
            print(f"  {v:>9,} clauses  {k}")


# ═════════════════════════════════════════════════════════════════ driver

def main(argv):
    def opt(name, default=None, cast=str):
        if name in argv:
            return cast(argv[argv.index(name) + 1])
        return default

    phase = opt('--phase', 'clause')
    workers = opt('--workers', 8, int)
    scope = load_scope()
    model = opt('--model', scope['model'])

    print(H.BANNER)
    print(f"LLM ORACLE SWEEP -- phase={phase}  model={model}")
    print(H.BANNER)
    print(f"  licensed by {os.path.basename(SCOPE_PATH)}: "
          f"gate model={scope['model']}  prompts={scope['prompt_version']}  "
          f"type_acc={scope['type_accuracy']}")
    if model != scope['model'] or P.PROMPT_VERSION != scope['prompt_version']:
        print(f"  !! MISMATCH: running model={model} prompts={P.PROMPT_VERSION} "
              f"but the gate licensed model={scope['model']} "
              f"prompts={scope['prompt_version']}.")
        print("     Re-run llm_oracle_calibrate.py --emit-scope before trusting output.")

    if phase == 'split':
        limit = opt('--limit', 400, int)
        stats, findings = run_split(model, limit, workers)
        H.section("PHASE 1 -- splitter oracle (stage 1's first corpus-scale check)")
        for k in ('cards', 'exact', 'same_set_diff_order', 'differ',
                  'parse_fail', 'bad_shape', 'non_verbatim', 'misaligned'):
            if stats[k]:
                print(f"  {k:<22} {stats[k]:>6,}")
        n = stats['cards']
        if n:
            print(f"\n  exact boundary agreement: {stats['exact']}/{n} "
                  f"({100 * stats['exact'] / n:.1f}%)")
        shapes = {k.split(':', 1)[1]: v for k, v in stats.items()
                  if k.startswith('shape:')}
        if shapes:
            H.section("DISAGREEMENT SHAPE -- who is wrong, decided mechanically")
            tot = sum(shapes.values())
            blame = {'oracle_kept_reminder': 'ORACLE (prompt says drop it)',
                     'oracle_merged': 'ORACLE (failed to split)',
                     'oracle_split_finer': 'either -- read these',
                     'boundary_shift': 'either -- read these FIRST'}
            for k, v in sorted(shapes.items(), key=lambda x: -x[1]):
                print(f"  {k:<22} {v:>5,}  ({100 * v / tot:>4.1f}%)  "
                      f"{blame.get(k, '')}")
            oracle_side = shapes.get('oracle_kept_reminder', 0) + \
                shapes.get('oracle_merged', 0)
            print(f"\n  attributable to the ORACLE: {oracle_side:,}/{tot:,} "
                  f"({100 * oracle_side / max(tot, 1):.1f}%)")
            print(f"  needs a human: {tot - oracle_side:,}")
        H.section("BOUNDARY DISAGREEMENTS (worth-reading shapes first)")
        findings = sorted(findings, key=lambda f: f['shape'] not in
                          ('boundary_shift', 'oracle_split_finer'))
        for f in findings[:15]:
            print(f"  shape={f['shape']}")
            print(f"\n  [{_safe(f['card'])}] pipeline={f['n_pipeline']} "
                  f"oracle={f['n_oracle']}")
            for s in f['only_pipeline'][:3]:
                print(f"    pipeline only: {_safe(s)[:76]}")
            for s in f['only_oracle'][:3]:
                print(f"    oracle only  : {_safe(s)[:76]}")
        return 0 if not findings else 1

    head_n = opt('--head', 4000, int)
    tail_n = opt('--tail', 2000, int)
    print(f"\nbuilding sample (head={head_n:,} tail={tail_n:,}) ...", flush=True)
    head, tail, n_units, misaligned = build_sample(head_n, tail_n)
    sample = head + tail
    print(f"  {n_units:,} distinct review units in corpus; "
          f"sweeping {len(sample):,} "
          f"({len(head):,} head + {len(tail):,} random tail)")
    print(f"  head covers {sum(u['n'] for _, u in head):,} clause instances; "
          f"tail sample covers {sum(u['n'] for _, u in tail):,}")
    if misaligned:
        print(f"  !! {misaligned} cards dropped: context/clause walk misaligned")

    stats, dis = run_clause(model, sample, workers, scope,
                            selfcheck='--selfcheck' in argv)
    H.section("PHASE 2 -- clause oracle")
    print(f"  units swept       {stats['n']:>7,}")
    print(f"  parse failures    {stats['parse_fail']:>7,}")
    print(f"  equiv-suppressed  {stats['equiv_suppressed']:>7,}")
    if stats['selfcheck_dropped']:
        print(f"  selfcheck dropped {stats['selfcheck_dropped']:>7,} "
              f"(oracle contradicted itself)")
    skipped = {k.split(':', 1)[1]: v for k, v in stats.items()
               if k.startswith('skipped:')}
    if skipped:
        print(f"  fields skipped by gate licence: "
              f"{', '.join(f'{k}({v:,})' for k, v in sorted(skipped.items(), key=lambda x: -x[1]))}")
    print(f"  raw disagreements {len(dis):>7,}")

    rows, suppressed = cluster(dis, scope)
    report_clusters(rows, suppressed, scope)
    return 0 if not rows else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
