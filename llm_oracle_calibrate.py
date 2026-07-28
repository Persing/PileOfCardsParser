"""
Phase 0: the gold gate. Run BEFORE any corpus sweep, and treat its verdict
as binding.

WHAT THIS ANSWERS
-----------------
"Is a local model good enough to be an oracle here, and which one?" Both
halves matter and neither is guessable. A 14B and a 24B can differ by more
than a tier on a schema this specific, and a model that is strong on `event`
can be at chance on `target_scope` -- which would flood a 6,000-unit sweep
with noise on that one field while contributing real findings on others.

So this measures the oracle PER FIELD against the 148 clauses where truth is
known, and the output is a scope decision: fields where the model is near
chance are EXCLUDED from the sweep rather than tuned into usefulness. Same
discipline as the `--gold` positive controls in validate_corpus_invariants --
check the instrument against hand-verified data before pointing it at 101,709
unverified clauses.

WHAT IS AND IS NOT SCORED, AND WHY
----------------------------------
COST and CHOICE are excluded from type accuracy. Both are decided
STRUCTURALLY by stage 1, not from clause text -- `kind_hint` and
`is_choice_header` -- so the oracle has no standing to dispute them and the
sweep will put them in its EQUIVALENT table anyway. Scoring them would either
punish the oracle for a question it was never asked, or (worse) tempt us to
feed it the answer via context and then score whether it echoes it back,
which measures nothing. What remains -- TRIGGER, CONDITION, REPLACEMENT, and
the STATIC/ACTION split -- is exactly the set the oracle can genuinely
disagree about.

`refers_to` is excluded from tag scoring for a related reason: it is in
clause_vocabulary.GOLD_ONLY_TAG_KEYS, i.e. the PIPELINE never emits it either
(it resolves anaphora to the antecedent's phrase, not a clause_id). Counting
it as an oracle miss measured a difference between the oracle and an artifact
of gold's annotation bookkeeping. It was 29 of 183 false negatives in the
first run.

WHY THE CONFUSION TABLE IS AN OUTPUT
------------------------------------
validate_corpus_crossoracle needed an EQUIVALENT table or its off-diagonal
was "~24,000 lines of pure taxonomy noise". This oracle has that problem
worse, because it invents its own vocabulary. The systematic naming
differences (the model's TARGET_OPPONENT for the schema's OPPONENT, and so
on) show up on 148 clauses just as clearly as on 30,000, and far more
cheaply. So the per-field confusion pairs printed here are the raw material
for the sweep's EQUIVALENT table -- build it from this, not from reading
corpus output.

Run:
  python llm_oracle_calibrate.py                       # default model
  python llm_oracle_calibrate.py --model lfm2:24b
  python llm_oracle_calibrate.py --all                 # every candidate
  python llm_oracle_calibrate.py --verbose             # per-clause misses
"""
import sys
from collections import Counter, defaultdict

import corpus_harness as H
import clause_vocabulary as V
import llm_oracle_prompts as P
from llm_oracle import Oracle

CANDIDATES = ['qwen2.5:14b-instruct', 'mistral-small3.2:24b', 'lfm2:24b']

# Decided by stage 1, not by reading the clause. See module docstring.
STRUCTURAL_TYPES = {'COST', 'CHOICE'}


def _safe(s):
    """Windows consoles here are cp1252 and the corpus carries U+2212 among
    others; a bare print of clause text raises UnicodeEncodeError mid-run.
    Same encoding trap corpus_harness.load_corpus documents, other end of the
    pipe."""
    enc = getattr(sys.stdout, 'encoding', None) or 'utf-8'
    return str(s).encode(enc, errors='replace').decode(enc)


# ────────────────────────────────────────────────────── gold -> flat records

def load_gold_clauses():
    gold = H.load_gold()
    corpus = {c['name']: c for c in H.load_corpus()}
    out = []
    for card in gold['cards']:
        name = card['card']
        cc = corpus.get(name)
        is_spell = H.is_spell(cc) if cc else False
        for seg in card['segments']:
            for cl in seg.get('clauses', []):
                tags = {k: v for k, v in cl.get('tags', {}).items()
                        if not k.startswith('_')
                        and k not in V.GOLD_ONLY_TAG_KEYS}
                out.append({
                    'card': name,
                    'clause_id': cl['clause_id'],
                    'text': cl['text_span'],
                    'segment_kind': seg.get('kind'),
                    'is_spell': is_spell,
                    'in_choice_mode': cl.get('parent_mode_id') is not None,
                    'is_choice_header': 'container' in cl,
                    'gold_type': cl['type'],
                    'gold_tags': tags,
                    'gold_values': cl.get('values', []),
                })
    return out


# ───────────────────────────────────────────────────────────── comparison

def _norm_tagval(v):
    """Compare tag values structurally. target_type is legitimately a list
    (the compound_target_type decision), so a list and its single-element
    form must not read as different."""
    if isinstance(v, list):
        return tuple(sorted(str(x).upper() for x in v))
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return v
    return (str(v).upper(),)


def score_one(rec, parsed):
    out = {'parse_ok': parsed is not None}
    conf = []
    if parsed is None:
        return out, conf

    # --- type (structurally-determined types excluded; see docstring)
    p_type = str(parsed.get('type', '')).upper().strip()
    out['type_scored'] = rec['gold_type'] not in STRUCTURAL_TYPES
    out['type'] = (p_type == rec['gold_type'])
    if out['type_scored'] and not out['type']:
        conf.append(('type', rec['gold_type'], p_type or '<none>'))

    # --- tags
    p_tags = parsed.get('tags') or {}
    if not isinstance(p_tags, dict):
        p_tags = {}
    p_tags = {k: v for k, v in p_tags.items()
              if v is not None and v != [] and k not in V.GOLD_ONLY_TAG_KEYS}
    g_tags = rec['gold_tags']
    gk, pk = set(g_tags), set(p_tags)
    out['tag_keys_tp'] = len(gk & pk)
    out['tag_keys_fp'] = len(pk - gk)
    out['tag_keys_fn'] = len(gk - pk)
    for k in sorted(pk - gk):
        conf.append(('tag_key_extra', '<absent>', k))
    for k in sorted(gk - pk):
        conf.append(('tag_key_missed', k, '<absent>'))

    pairs_ok = 0
    for k in gk & pk:
        if _norm_tagval(g_tags[k]) == _norm_tagval(p_tags[k]):
            pairs_ok += 1
        else:
            conf.append((f'tagval:{k}', str(g_tags[k]), str(p_tags[k])))
    out['tag_pairs_ok'] = pairs_ok
    out['tag_pairs_n'] = len(gk & pk)

    # --- value roles
    g_roles = {str(v.get('role')).lower() for v in rec['gold_values']
               if v.get('role')}
    pv = parsed.get('values') or []
    p_roles = {str(v.get('role')).lower() for v in pv
               if isinstance(v, dict) and v.get('role')}
    out['val_tp'] = len(g_roles & p_roles)
    out['val_fp'] = len(p_roles - g_roles)
    out['val_fn'] = len(g_roles - p_roles)
    for r in sorted(p_roles - g_roles):
        conf.append(('value_role_extra', '<absent>', r))
    for r in sorted(g_roles - p_roles):
        conf.append(('value_role_missed', r, '<absent>'))
    return out, conf


def _prf(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return p, r, f


def per_key_recall(recs, got):
    """Which tag keys is the oracle usable on? This is the scope decision the
    gate exists to make, so it has to be per key, not an aggregate."""
    stat = defaultdict(lambda: Counter())
    for rec, g in zip(recs, got):
        parsed = g['parsed'] if g else None
        if parsed is None:
            continue
        p_tags = parsed.get('tags') or {}
        if not isinstance(p_tags, dict):
            p_tags = {}
        p_tags = {k: v for k, v in p_tags.items()
                  if v is not None and v != [] and k not in V.GOLD_ONLY_TAG_KEYS}
        g_tags = rec['gold_tags']
        for k in set(g_tags) | set(p_tags):
            if k in g_tags and k in p_tags:
                stat[k]['tp'] += 1
                if _norm_tagval(g_tags[k]) == _norm_tagval(p_tags[k]):
                    stat[k]['val_ok'] += 1
            elif k in p_tags:
                stat[k]['fp'] += 1
            else:
                stat[k]['fn'] += 1
    return stat


# ──────────────────────────────────────────────────────────────── driver

def run_model(model, recs, workers, verbose=False):
    oracle = Oracle(model=model)
    system = P.closed_system()
    reqs = [{'prompt': P.closed_user(r), 'system': system,
             'num_predict': 500, 'temperature': 0.0, 'seed': 1}
            for r in recs]
    got = oracle.generate_many(reqs, workers=workers, label=model)

    agg = Counter()
    conf_all = defaultdict(Counter)
    misses = []
    for rec, g in zip(recs, got):
        parsed = g['parsed'] if g else None
        if g and g.get('error'):
            agg['transport_error'] += 1
        s, conf = score_one(rec, parsed)
        agg['n'] += 1
        agg['parse_ok'] += 1 if s['parse_ok'] else 0
        if not s['parse_ok']:
            continue
        if s['type_scored']:
            agg['type_n'] += 1
            agg['type_ok'] += 1 if s['type'] else 0
        else:
            agg['type_structural'] += 1
        for k in ('tag_keys_tp', 'tag_keys_fp', 'tag_keys_fn',
                  'tag_pairs_ok', 'tag_pairs_n', 'val_tp', 'val_fp', 'val_fn'):
            agg[k] += s[k]
        for field, gold_v, pred_v in conf:
            conf_all[field][(gold_v, pred_v)] += 1
        if verbose and s['type_scored'] and not s['type']:
            misses.append((rec, parsed))

    keystat = per_key_recall(recs, got)
    oracle.cache.close()
    return agg, conf_all, misses, keystat


def report(model, agg, conf_all, misses, keystat, verbose):
    n = agg['n']
    print(H.BANNER)
    print(f"GOLD GATE -- {model} -- {n} clauses -- prompts {P.PROMPT_VERSION}")
    print(H.BANNER)
    pok = agg['parse_ok']
    print(f"  parse ok        : {pok}/{n} ({100 * pok / max(n, 1):.1f}%)"
          + (f"   transport errors: {agg['transport_error']}"
             if agg['transport_error'] else ""))
    if pok == 0:
        print("  FAIL: nothing parsed; model unusable with this prompt.")
        return

    tn = agg['type_n']
    print(f"  type accuracy   : {agg['type_ok']}/{tn} "
          f"({100 * agg['type_ok'] / max(tn, 1):.1f}%)   "
          f"[{agg['type_structural']} COST/CHOICE excluded as structural]")
    p, r, f = _prf(agg['tag_keys_tp'], agg['tag_keys_fp'], agg['tag_keys_fn'])
    print(f"  tag KEYS        : P={p:.2f} R={r:.2f} F1={f:.2f}  "
          f"(tp={agg['tag_keys_tp']} fp={agg['tag_keys_fp']} fn={agg['tag_keys_fn']})")
    tpn = agg['tag_pairs_n']
    print(f"  tag VALUES      : {agg['tag_pairs_ok']}/{tpn} "
          f"({100 * agg['tag_pairs_ok'] / max(tpn, 1):.1f}% of co-present keys)")
    p, r, f = _prf(agg['val_tp'], agg['val_fp'], agg['val_fn'])
    print(f"  value ROLES     : P={p:.2f} R={r:.2f} F1={f:.2f}  "
          f"(tp={agg['val_tp']} fp={agg['val_fp']} fn={agg['val_fn']})")

    H.section("PER-KEY -- this is the scope decision, not the aggregate above")
    print(f"  {'key':<20} {'gold':>5} {'P':>5} {'R':>5} {'val%':>6}   verdict")
    rows = []
    for k, c in keystat.items():
        gold_n = c['tp'] + c['fn']
        p_ = c['tp'] / max(c['tp'] + c['fp'], 1)
        r_ = c['tp'] / max(gold_n, 1)
        v_ = c['val_ok'] / max(c['tp'], 1)
        rows.append((gold_n, k, p_, r_, v_, c))
    for gold_n, k, p_, r_, v_, c in sorted(rows, key=lambda x: -x[0]):
        if gold_n == 0:
            verdict = 'ORACLE-ONLY (never in gold)'
        elif r_ >= 0.6 and v_ >= 0.7:
            verdict = 'usable'
        elif r_ >= 0.4:
            verdict = 'weak -- cluster only'
        else:
            verdict = 'EXCLUDE'
        print(f"  {k:<20} {gold_n:>5} {p_:>5.2f} {r_:>5.2f} {100 * v_:>5.0f}%   {verdict}")

    H.section("CONFUSION PAIRS -- raw material for the sweep's EQUIVALENT table")
    print("  A pair recurring here is a NAMING difference, not a defect.")
    for field in sorted(conf_all):
        items = conf_all[field].most_common(6)
        if not items:
            continue
        print(f"\n  {field}:")
        for (gold_v, pred_v), c in items:
            print(f"    {c:>4}x  gold={_safe(gold_v)[:34]:<34} "
                  f"oracle={_safe(pred_v)[:34]}")

    if verbose and misses:
        H.section("TYPE MISSES (verbose)")
        for rec, parsed in misses[:20]:
            print(f"  [{_safe(rec['card'])}] seg={rec['segment_kind']} "
                  f"mode={rec['in_choice_mode']}")
            print(f"    {_safe(rec['text'])[:96]}")
            print(f"    gold={rec['gold_type']}  oracle={parsed.get('type')}")


def emit_scope(model, agg, keystat, path='llm_oracle_scope.json'):
    """Write the gate's verdict where the SWEEP can read it.

    The plan says "the gate licenses the sweep". If that licence lives only
    in a docstring, the sweep will drift from it the first time anyone edits
    either file, and nothing will complain. Writing it as data makes the
    dependency real: validate_corpus_llmoracle refuses to run without this
    file, and reports which prompt version and model produced it -- so a
    sweep can never quietly inherit a verdict measured on a different
    instrument.
    """
    import json
    fields = {}
    for k, c in keystat.items():
        gold_n = c['tp'] + c['fn']
        if gold_n == 0:
            continue                       # oracle-only key; nothing to license
        r = c['tp'] / gold_n
        v = c['val_ok'] / max(c['tp'], 1)
        if r >= 0.6 and v >= 0.7:
            verdict = 'usable'
        elif r >= 0.4:
            verdict = 'cluster_only'
        else:
            verdict = 'exclude'
        fields[k] = {'verdict': verdict, 'gold_n': gold_n,
                     'recall': round(r, 3), 'value_acc': round(v, 3),
                     'precision': round(c['tp'] / max(c['tp'] + c['fp'], 1), 3)}
    doc = {
        'model': model,
        'prompt_version': P.PROMPT_VERSION,
        'gold_clauses': agg['n'],
        'type_accuracy': round(agg['type_ok'] / max(agg['type_n'], 1), 3),
        'type_scored_n': agg['type_n'],
        'type_structural_excluded': agg['type_structural'],
        'parse_ok': agg['parse_ok'],
        'fields': fields,
        'note': 'Generated by llm_oracle_calibrate.py. The sweep reads this. '
                'Re-run the gate after any prompt or model change.',
    }
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(doc, f, indent=2, ensure_ascii=False, sort_keys=True)
    usable = sorted(k for k, v in fields.items() if v['verdict'] == 'usable')
    cluster = sorted(k for k, v in fields.items() if v['verdict'] == 'cluster_only')
    excl = sorted(k for k, v in fields.items() if v['verdict'] == 'exclude')
    print(f"\nwrote {path}")
    print(f"  usable      ({len(usable):>2}): {', '.join(usable)}")
    print(f"  cluster only({len(cluster):>2}): {', '.join(cluster)}")
    print(f"  EXCLUDED    ({len(excl):>2}): {', '.join(excl)}")


def main(argv):
    models = [a for i, a in enumerate(argv)
              if i > 0 and argv[i - 1] == '--model']
    if '--all' in argv:
        models = CANDIDATES
    if not models:
        models = [CANDIDATES[0]]
    workers = 6
    if '--workers' in argv:
        workers = int(argv[argv.index('--workers') + 1])
    verbose = '--verbose' in argv

    recs = load_gold_clauses()
    print(f"loaded {len(recs)} gold clauses "
          f"({len({r['card'] for r in recs})} cards)\n")

    for m in models:
        agg, conf, misses, keystat = run_model(m, recs, workers, verbose)
        report(m, agg, conf, misses, keystat, verbose)
        if '--emit-scope' in argv:
            if len(models) > 1:
                print("\nrefusing --emit-scope with multiple models: the "
                      "sweep must be licensed by ONE model's verdict.")
            else:
                emit_scope(m, agg, keystat)
        print()
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
