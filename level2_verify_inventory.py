"""LEVEL 2 PART A -- the [verify] sweep that makes the failure inventory final.

`level2_inventory_and_frontier_v1.md` opens as a DRAFT whose Part A "becomes
final when every [verify] tag is checked against the canonical run record".
This is that check, run as code rather than by eye, because the inventory's own
F2 says a registered bound ships with a machine-checked consistency assertion
and it would be a poor inventory that exempted itself.

Every claim carries BOTH the value the draft asserted and an accessor for the
canonical value, so a disagreement is recorded as a CORRECTION with its source
rather than silently overwritten. Statuses:

    PASS       draft value matches the canonical record
    CORRECTED  draft value was wrong; the canonical value is recorded
    SKIPPED    the input is gitignored and absent from this checkout

SKIPPED IS NOT PASS. The one claim that needs `pilot_items_v1.jsonl` reports
SKIPPED wherever that file is absent, and the artifact records it as such.

WHAT IT FINDS, stated so the reader does not have to run it:

1. THE FRAGILE MARGIN WAS THE SUPERSEDED ONE, AND ITS SIGN IS WRONG. The draft
   carried delta* = 0.0415 and a signed distance of +0.0085. That is stage 1's
   floor determination (`gate6_eligibility_v1.json.delta_star_floor.pair_end`),
   superseded by the pilot. The final verdict's delta* is 0.0617 at the item end
   and 0.1026 at the cluster end, so [P-6] - delta* is -0.0117 and -0.0526.
   The draft's +0.0085 reads as "the verdict nearly flipped"; both real distances
   are NEGATIVE, meaning delta* EXCEEDED [P-6]. Carried into Part B as "a
   standing reminder of how close the last verdict ran", it would have pointed
   the frontier's fragility the wrong way.

2. W2's COMPARATOR IS FORBIDDEN BY THE PARENT REGISTRATION. `fresh_concentration
   _criterion_v1.md` states that 158 and 45 "do not appear as inputs anywhere in
   this document, and nothing here may be read as retroactively passing or
   failing the void". They belong to the VOIDED stratum-gate. 181 is real and
   canonical; the ~45 it was contrasted against is not an alternative
   computation of the same quantity.

3. THE BAR FORMULA IS DERIVED, NOT QUOTED, AND ITS CONSTANT HIDES A DELTA. The
   draft's `bar ~= 2473*(2*p0 + delta)` is only valid at delta = 0.05, because
   2473 IS z^2/delta^2 at that delta -- so sweeping delta through the
   parenthesis while holding 2473 fixed is inconsistent. It also takes p0 where
   p_disc takes p0_UCL. Written correctly: n_min ~ z^2 * p_disc / delta^2 with
   p_disc = min(2*p0_UCL + delta, 1).

4. THE A.5 COUNT IS UNSUPPORTED. The draft's warning requires "named members or
   no count". The highest instance number anywhere in this checkout is #8, the
   numbering is inconsistent across files, and the register that would settle it
   (`subgoal-interaction-signal.md`) is not in the repository at all. The
   registered escape applies: omit the count.

Run:  python level2_verify_inventory.py
"""
import hashlib
import json
import os

import gate_artifacts as GA

ARTIFACT = 'level2_partA_verification_v1.json'

# section 2 as registered, restated here only to RECOMPUTE what the draft
# asserted -- never transcribed from it.
Z2 = 6.182557232019766
DELTA = 0.05
P6 = 0.05

_HERE = os.path.dirname(os.path.abspath(__file__))


def n_min_registered(p0_ucl, delta=DELTA):
    """The registered bar, written with delta free in BOTH places.

    The draft's `2473*(2*p0 + delta)` folds delta = 0.05 into the constant and
    then varies it in the parenthesis. 2473.02 is z^2/delta^2 at delta = 0.05
    and at no other delta.
    """
    p_disc = min(2.0 * p0_ucl + delta, 1.0)
    return Z2 * p_disc / (delta * delta)


def p0_ucl_ceiling(cap, delta=DELTA):
    """Largest p0_UCL whose bar still clears a cap. Closed form, not bisection."""
    room = cap * delta * delta / Z2 - delta
    return room / 2.0 if room > 0 else float('nan')


def _icc_pair_feasibility():
    """F7's premise: can ICC_pair come off the EXISTING per-item records?

    Returns None when `pilot_items_v1.jsonl` is absent -- it is gitignored, so
    this is expected in a fresh worktree and must not be scored as agreement.
    """
    items_path = os.path.join(_HERE, 'pilot_items_v1.jsonl')
    hits_path = os.path.join(_HERE, 'pilot_hits_v1.jsonl')
    if not (os.path.exists(items_path) and os.path.exists(hits_path)):
        return None
    qualifying = {tuple(sorted(p))
                  for p in GA.load_derived('gate6_eligibility_v1.json')['pairs']}
    hits = {}
    with open(hits_path, encoding='utf-8') as f:
        for line in f:
            r = json.loads(line)
            hits[r['item_id']] = r['hit']
    by_pair = {}
    with open(items_path, encoding='utf-8') as f:
        for line in f:
            it = json.loads(line)
            target = it['target']
            for other in set(it['context']):
                key = tuple(sorted((target, other)))
                if key in qualifying:
                    by_pair.setdefault(key, []).append(hits.get(it['item_id']))
    sizes = [len(v) for v in by_pair.values()]
    return {'items_carrying_a_qualifying_pair': sum(sizes),
            'distinct_pairs_reached': len(by_pair),
            'clusters_with_at_least_two_items': sum(1 for s in sizes if s >= 2)}


def build_claims(g6, vd, p9, a2):
    """Each row: the draft's assertion beside the canonical record's answer."""
    lo = g6['rows']['500']['landing_lower']
    return [
        # ---- F1: the ceiling counts unscoreable pairs -------------------
        dict(id='F1.1', entry='F1', draft=208, found=lo['pairs_absent_from_holdout'],
             source='gate6_eligibility_v1.json rows.500.landing_lower',
             text='qualifying pairs appearing in no holdout deck'),
        dict(id='F1.2', entry='F1', draft=357, found=lo['pairs'],
             source='gate6_eligibility_v1.json rows.500.landing_lower',
             text='qualifying pairs total'),

        # ---- F2: the load-bearing bound, wrong ---------------------------
        dict(id='F2.1', entry='F2', draft=346, found=lo['items'],
             source='gate6_eligibility_v1.json rows.500.landing_lower',
             text='item end of the effective-n band'),
        dict(id='F2.2', entry='F2', draft=149, found=lo['clusters'],
             source='gate6_eligibility_v1.json rows.500.landing_lower',
             text='cluster end -- pairs present in >=1 holdout deck'),
        dict(id='F2.3', entry='F2', draft=0.0415,
             found=round(g6['delta_star_floor']['pair_end'], 4),
             source='gate6_eligibility_v1.json delta_star_floor.pair_end',
             text='stage-1 delta* after the cluster-bound repair'),

        # ---- F3: reach gap in the misses component -----------------------
        dict(id='F3.1', entry='F3', draft=181, found=g6['detector']['caught_in_P10_union'],
             source='gate6_eligibility_v1.json detector',
             text='caught certified pairs landing in the [P-10] union'),

        # ---- F4: blindness lost, machinery held --------------------------
        dict(id='F4.1', entry='F4', draft=0.0415,
             found=round(vd['delta_star_item'], 4),
             source='pilot_verdict_v1.json delta_star_item',
             text='FINAL delta* at the item end (draft cited the stage-1 floor)'),
        dict(id='F4.2', entry='F4', draft=0.0085,
             found=round(vd['p6_minus_delta_star_item'], 4),
             source='pilot_verdict_v1.json p6_minus_delta_star_item',
             text='signed distance [P-6] - delta*, item end'),
        dict(id='F4.3', entry='F4', draft=None,
             found=round(vd['p6_minus_delta_star_cluster'], 4),
             source='pilot_verdict_v1.json p6_minus_delta_star_cluster',
             text='signed distance [P-6] - delta*, cluster end (draft gave none)'),
        dict(id='F4.4', entry='F4', draft=True, found=vd['fragile'],
             source='pilot_verdict_v1.json fragile',
             text='FRAGILE determination stands'),

        # ---- F6: p0 is a headwind ----------------------------------------
        dict(id='F6.1', entry='F6', draft=0.069, found=round(vd['p0'], 4),
             source='pilot_verdict_v1.json p0',
             text='baseline recall p0 (draft truncated 0.0693)'),
        dict(id='F6.2', entry='F6', draft=None, found=round(vd['p0_ucl'], 5),
             source='pilot_verdict_v1.json p0_ucl',
             text='p0_UCL -- what p_disc actually takes, not p0'),

        # ---- F7: the ICC nobody computed ---------------------------------
        dict(id='F7.1', entry='F7', draft=346, found=lo['items'],
             source='gate6_eligibility_v1.json rows.500.landing_lower',
             text='items the draft says Step 1 would run on'),

        # ---- W1: [P-15] discharged mechanically --------------------------
        dict(id='W1.1', entry='W1', draft=0,
             found=g6['rows']['500']['landing_lower']['dropped_by_P15'],
             source='gate6_eligibility_v1.json rows.500',
             text='pairs dropped at the [P-15] primary threshold'),
        dict(id='W1.2', entry='W1', draft=0,
             found=g6['rows']['813']['landing_lower']['dropped_by_P15'],
             source='gate6_eligibility_v1.json rows.813',
             text='pairs dropped at the [P-15] fragility threshold'),
        dict(id='W1.3', entry='W1', draft=True,
             found=g6['rows']['500'] == g6['rows']['813'],
             source='gate6_eligibility_v1.json rows',
             text='the two [P-15] rows are identical'),

        # ---- the pilot chain the frontier inherits ------------------------
        dict(id='B0.1', entry='B0', draft=0.20120, found=round(vd['p_disc_bound'], 5),
             source='pilot_verdict_v1.json p_disc_bound',
             text='worst-case discordance bound'),
        dict(id='B0.2', entry='B0', draft=497.6,
             found=round(vd['n_min_registered'], 1),
             source='pilot_verdict_v1.json n_min_registered',
             text='n_min on the registered bar'),
        dict(id='B0.3', entry='B0', draft=530, found=vd['n_min_exact'],
             source='pilot_verdict_v1.json n_min_exact',
             text='n_min on the exact bar'),
        dict(id='B0.4', entry='B0', draft=124,
             found=g6['frozen_inputs']['n_min_lower_bound'],
             source='gate6_eligibility_v1.json frozen_inputs',
             text='n_min^LB, the stage-1 validity floor'),
        dict(id='B0.5', entry='B0', draft=121.5,
             found=round(p9['minima']['connor'], 1),
             source='pilot_p9_verification_v1.json minima.connor',
             text='Connor (1987) corner value'),
        dict(id='B0.6', entry='B0', draft=134, found=p9['minima']['exact'],
             source='pilot_p9_verification_v1.json minima.exact',
             text='exact conditional-test floor'),
        dict(id='B0.7', entry='B0', draft=6.182557, found=round(p9['z_squared'], 6),
             source='pilot_p9_verification_v1.json z_squared',
             text='z^2 at alpha=0.05 one-sided, power=0.80'),

        # ---- Step 1 / Step 1b inputs --------------------------------------
        dict(id='S1.1', entry='F7', draft=0.0987, found=round(a2['icc_deck'], 4),
             source='pilot_arm2_v1.json icc_deck',
             text='ICC_deck, the estimator Step 1 reuses by pair'),
        dict(id='S1.2', entry='F7', draft=1.888, found=round(a2['deff_pilot'], 3),
             source='pilot_arm2_v1.json deff_pilot',
             text='DEFF_pilot at the deck grouping'),
        dict(id='S1.3', entry='F7', draft=9045, found=a2['n_items'],
             source='pilot_arm2_v1.json n_items',
             text='bulk masked items -- the population F7 mistook for the pair one'),
    ]


def assert_invariants(g6, vd):
    """F2's transferable rule, applied to F2's own numbers.

    Impossibility as designed alarm, not lucky accident: the bug F2 records was
    caught only because `items 346 < pairs 357` happened to violate a bound
    nobody had asserted. These are that assertion.
    """
    checks = []
    for thresh, row_set in g6['rows'].items():
        for row_name, row in row_set.items():
            c, i, p = row['clusters'], row['items'], row['pairs']
            checks.append((f'{thresh}/{row_name}: clusters <= items', c <= i))
            checks.append((f'{thresh}/{row_name}: clusters <= pairs', c <= p))
            checks.append((f'{thresh}/{row_name}: absent = pairs - clusters',
                           row['pairs_absent_from_holdout'] == p - c))
    checks.append(('ceiling band is ordered: cluster <= item',
                   vd['ceiling_cluster'] <= vd['ceiling_item']))
    checks.append(('n_min_registered <= n_min_exact (lower envelope)',
                   vd['n_min_registered'] <= vd['n_min_exact']))
    recomputed = n_min_registered(vd['p0_ucl'], vd['delta_min'])
    checks.append(('n_min recomputes from p0_UCL to within 1e-6',
                   abs(recomputed - vd['n_min_registered']) < 1e-6))
    failed = [name for name, ok in checks if not ok]
    if failed:
        raise GA.ArtifactMismatch(
            'Part A consistency assertions failed -- establish which side is '
            'wrong before recording anything:\n  ' + '\n  '.join(failed))
    return len(checks)


DOCUMENT = 'level2_inventory_and_frontier_v1.md'
ADDENDUM = 'level2_prereg_addendum_v1.md'

#: The anti-tuning warning + B0 + B1, as frozen at the freeze commit. B4 item 1
#: attests that this text preceded any filled Q-row; an attestation to an
#: ORDER is worth exactly as much as the guarantee that the ordered thing has
#: not since been edited. Transcribed on one line, per the POPULATION_SHA256
#: lesson. Span: '## Part B ...' up to (not including) '### B2 --'.
FROZEN_SPAN_SHA256 = 'f2c86b63b8273d47d294f68debd6b0b6ffc7deb4c28c33dac70bc29048a192de'
FROZEN_SPAN_START = '## Part B — Reopening frontier'
FROZEN_SPAN_END = '### B§2 —'


def _read_canonical(name):
    path = os.path.join(_HERE, name)
    if not os.path.exists(path):
        return None
    with open(path, 'rb') as f:
        return GA.canonical_bytes(f.read()).decode('utf-8')


def frozen_span(text):
    """The exact bytes B4 item 1 attests to, or a refusal."""
    try:
        start = text.index(FROZEN_SPAN_START)
        end = text.index(FROZEN_SPAN_END)
    except ValueError:
        raise GA.ArtifactMismatch(
            f'{DOCUMENT}: cannot locate the frozen B0-B1 span. Its delimiters '
            f'are part of what was frozen; if they moved, establish which side '
            f'is wrong before computing anything.')
    return text[start:end]


def check_document(rows):
    """The freeze conditions, asserted rather than eyeballed.

    The document's own status line makes claims about itself. A status line
    nothing checks is documentation, not a guard -- the same lesson
    `gate_artifacts` was written for, one level up from artifacts to prose.
    """
    text = _read_canonical(DOCUMENT)
    if text is None:
        return None
    # An UNRESOLVED tag is `[verify: ...]`; prose that merely names the sweep
    # is not one. Likewise the voided comparator may be DISCUSSED as removed --
    # what it may not do is stand as a live contrast. Both checks test the
    # condition, not the substring, because the first pass of this function
    # failed on the document's own account of what it deleted.
    live_45 = [ln for ln in text.splitlines() if '~45' in ln
               and not any(w in ln for w in ('Removed', 'VOID', 'forbid'))]
    checks = [
        ('no unresolved [verify: tag survives', '[verify:' not in text),
        ('no Q-row carries a value', text.count('| ______ |') == 5
         and '[Q-4]** | ICC_pair / design effect | Step-1 output |' in text),
        ('B4 item 5 still UNSIGNED', 'Signed: ______ (UNSIGNED' in text),
        ('the superseded +0.0085 is not carried as the live margin',
         '−0.0117' in text and '−0.0526' in text),
        ("W2's forbidden comparator appears only as removed", not live_45),
        ('frozen B0-B1 span matches its registered digest',
         hashlib.sha256(frozen_span(text).encode('utf-8')).hexdigest()
         == FROZEN_SPAN_SHA256),
    ]

    # The addendum may ADD placeholders the parent left free; it may not fill a
    # Q-row and it may not edit the frozen span. The span digest above already
    # proves the second, which is why it is registered rather than promised.
    add = _read_canonical(ADDENDUM)
    if add is not None:
        checks += [
            ('addendum fills no Q-row', '| ______ |' not in add),
            ('addendum declares it changes no frozen constraint',
             'changes no B§0 constraint' in add),
            ('addendum leaves the parent B§4 unsigned',
             'UNSIGNED' in add and 'does not sign it' in add),
            ('addendum carries a direction audit', 'Direction audit' in add),
            ('[Q-7] and [Q-8] are registered',
             '[Q-7]' in add and '[Q-8]' in add),
            ('parent points at the addendum', ADDENDUM in text),
        ]
    # every CORRECTED canonical value must actually appear in the prose
    for r in rows:
        if r['status'] == 'CORRECTED':
            checks.append((f"{r['id']} canonical value present",
                           str(r['found']).lstrip('-') in text))
    failed = [name for name, ok in checks if not ok]
    if failed:
        raise GA.ArtifactMismatch(
            f'{DOCUMENT} does not satisfy the freeze conditions it claims:\n  '
            + '\n  '.join(failed))
    return len(checks)


def main():
    g6 = GA.load_derived('gate6_eligibility_v1.json')
    vd = GA.load_derived('pilot_verdict_v1.json')
    with open(os.path.join(_HERE, 'pilot_p9_verification_v1.json'),
              'rb') as f:
        p9 = json.loads(GA.canonical_bytes(f.read()).decode('utf-8'))
    a2 = GA.load_derived('pilot_arm2_v1.json')

    n_checks = assert_invariants(g6, vd)
    print(f"F2 consistency assertions: {n_checks} checked, all hold\n")

    claims = build_claims(g6, vd, p9, a2)
    rows, payload = [], []
    for c in claims:
        if c['draft'] is None:
            status = 'RECORDED'
        elif isinstance(c['draft'], float) or isinstance(c['found'], float):
            status = 'PASS' if abs(float(c['draft']) - float(c['found'])) < 5e-5 \
                else 'CORRECTED'
        else:
            status = 'PASS' if c['draft'] == c['found'] else 'CORRECTED'
        rows.append(dict(c, status=status))
        payload.append([c['id'], status, repr(c['draft']), repr(c['found'])])

    width = max(len(r['id']) for r in rows)
    for r in rows:
        mark = {'PASS': ' ', 'CORRECTED': '!', 'RECORDED': '+'}[r['status']]
        print(f" {mark} {r['id']:<{width}s}  {r['status']:<9s} "
              f"draft={r['draft']!r:<10s} canonical={r['found']!r:<10s} {r['text']}")

    icc = _icc_pair_feasibility()
    if icc is None:
        icc_status = 'SKIPPED'
        print("\n F7 ICC-feasibility: SKIPPED -- pilot_items_v1.jsonl is "
              "gitignored and absent here. SKIPPED is not PASS.")
    else:
        icc_status = 'CORRECTED'
        print(f"\n ! F7 ICC-feasibility: CORRECTED -- the existing per-item "
              f"records reach {icc['distinct_pairs_reached']} of {357} "
              f"qualifying pairs across "
              f"{icc['items_carrying_a_qualifying_pair']} items, of which "
              f"{icc['clusters_with_at_least_two_items']} clusters carry >=2. "
              f"An ICC needs within-cluster variance; this cannot supply it.")
        payload.append(['F7.2', icc_status, "'the per-item records exist'",
                        repr(icc)])

    # B section 0.4's illustrative arithmetic, RECOMPUTED rather than
    # transcribed, because it is what registers the EMPTY-FRONTIER outcome.
    caps = {}
    for cap in (357, 530, 600, 900, 1360):
        caps[cap] = round(p0_ucl_ceiling(cap), 5)
    print("\n B0.4 recomputed -- largest p0_UCL whose bar still clears a cap:")
    for cap, bound in caps.items():
        print(f"    cap {cap:>5d} pairs -> p0_UCL <= {bound:.5f}"
              + ("   <- the draft's ~0.096" if cap == 600 else ""))
    print(f"    p0_UCL today = {vd['p0_ucl']:.5f}; the draft wrote this bound "
          f"against p0, but p_disc takes p0_UCL.")

    n_doc = check_document(rows)
    if n_doc is None:
        print(f"\n {DOCUMENT}: ABSENT -- freeze conditions unchecked")
    else:
        print(f"\n {DOCUMENT}: {n_doc} freeze conditions checked, all hold")

    findings = [
        "F4's +0.0085 is stage 1's superseded floor determination; the final "
        "signed distances are -0.0117 (item) and -0.0526 (cluster), so delta* "
        "EXCEEDED [P-6] and the draft's margin pointed the wrong way",
        "W2's ~45 comparator belongs to the VOIDED stratum-gate, which the "
        "parent registration forbids reading as evidence about this gate; 181 "
        "is canonical and stands on its own",
        "F7's premise is false: the certified-pair item set was deliberately "
        "never built (pilot_harness.py), and the bulk records cannot substitute "
        "-- Step 1 is cheap but not free",
        "the bar formula 2473*(2*p0+delta) is valid only at delta=0.05, since "
        "2473 IS z^2/delta^2 there, and it takes p0 where p_disc takes p0_UCL",
        "the A.5 instance count is unsupported in this checkout (highest found "
        "is #8, numbering inconsistent, no register present) -- the draft's own "
        "rule says omit the count",
    ]

    GA.publish_derived(
        ARTIFACT, payload,
        'Level 2 Part A: every [verify] tag checked against the canonical run '
        'record. PASS = draft matched; CORRECTED = draft wrong, canonical value '
        'recorded; RECORDED = value the draft left unstated; SKIPPED = input '
        'absent, never scored as agreement.',
        payload_key='claims',
        consistency_assertions=n_checks,
        document=DOCUMENT, document_freeze_checks=n_doc,
        icc_pair_feasibility=icc, icc_pair_status=icc_status,
        b0_4_p0_ucl_ceilings=caps,
        p0_ucl_today=vd['p0_ucl'],
        n_pass=sum(1 for r in rows if r['status'] == 'PASS'),
        n_corrected=sum(1 for r in rows if r['status'] == 'CORRECTED'),
        n_recorded=sum(1 for r in rows if r['status'] == 'RECORDED'),
        findings=findings)

    n_bad = sum(1 for r in rows if r['status'] == 'CORRECTED')
    print(f"\nwrote {ARTIFACT}: "
          f"{sum(1 for r in rows if r['status'] == 'PASS')} PASS, "
          f"{n_bad} CORRECTED, "
          f"{sum(1 for r in rows if r['status'] == 'RECORDED')} RECORDED, "
          f"ICC-feasibility {icc_status}")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
