# -*- coding: utf-8 -*-
"""
Schema-consistency validator for clause_gold_v1.json itself -- independent
of any pipeline module. Checks for dangling clause-id references, undeclared
enum values, malformed value records, duplicate ids, etc. Run this after any
manual edit to the gold file, before trusting it as ground truth again --
several silent inconsistencies this session (the same anaphoric pattern
resolving to three different restriction values across three clauses; a
value's literal multiplier silently dropped) were only caught by a
systematic pass like this one, not by eyeballing the diff.
"""
import json

p = 'clause_gold_v1.json'
d = json.load(open(p, encoding='utf-8'))

problems = []

# Vocabulary moved to clause_vocabulary.py so this gold-file checker and the
# corpus-output checker (validate_corpus_invariants.py) share one definition
# of "declared" -- that comparison is the entire point of the corpus check.
from clause_vocabulary import (
    VALID_TYPES, VALID_CONF, VALID_TARGET_SCOPE, VALID_RESTRICTION,
    VALID_CHOOSER, VALID_MODE_KIND, VALID_MODE_RECORD_KIND, VALID_VALUE_KIND,
    VALID_SEGMENT_KIND, BASE_VALUE_FIELDS, KNOWN_TAG_KEYS, VALID_RESTRICTION_KIND,
)

clause_ids = set()
for card in d['cards']:
    for seg in card['segments']:
        for cl in seg['clauses']:
            clause_ids.add(cl['clause_id'])

mode_ids = set()
for card in d['cards']:
    for m in card.get('modes', []):
        mode_ids.add(m['mode_id'])


def check_refers_to(cid, refto):
    if refto is None:
        return
    refs = refto if isinstance(refto, list) else [refto]
    for r in refs:
        if r not in clause_ids:
            problems.append(f"DANGLING refers_to: {cid} -> {r!r}")


for card in d['cards']:
    for seg in card['segments']:
        if seg.get('kind') not in VALID_SEGMENT_KIND:
            problems.append(f"BAD segment kind: {card['card']}/{seg['segment_id']} = {seg.get('kind')!r}")
        for cl in seg['clauses']:
            cid = cl['clause_id']
            if cl.get('type') not in VALID_TYPES:
                problems.append(f"BAD TYPE: {cid} = {cl.get('type')!r}")
            if cl.get('confidence') not in VALID_CONF:
                problems.append(f"BAD CONFIDENCE: {cid} = {cl.get('confidence')!r}")
            tags = cl.get('tags', {})
            for k in tags:
                if k not in KNOWN_TAG_KEYS:
                    problems.append(f"UNDECLARED TAG: {cid} tag={k!r}")
            ts = tags.get('target_scope')
            if ts and ts not in VALID_TARGET_SCOPE:
                problems.append(f"BAD target_scope: {cid} = {ts!r}")
            rs = tags.get('restriction')
            if rs and rs not in VALID_RESTRICTION:
                problems.append(f"BAD restriction: {cid} = {rs!r}")
            ch = tags.get('chooser')
            if ch and ch not in VALID_CHOOSER:
                problems.append(f"BAD chooser: {cid} = {ch!r}")
            rk = tags.get('restriction_kind')
            if rk and rk not in VALID_RESTRICTION_KIND:
                problems.append(f"BAD restriction_kind: {cid} = {rk!r}")
            if rk and 'restricted_action' not in tags:
                problems.append(f"restriction_kind without restricted_action: {cid}")
            ev = tags.get('event')
            if isinstance(ev, list) and not ev:
                problems.append(f"EMPTY event list: {cid}")
            check_refers_to(cid, tags.get('refers_to'))
            excl = tags.get('excludes')
            if excl is not None and excl != 'SELF' and excl not in clause_ids:
                problems.append(f"BAD excludes: {cid} -> {excl!r}")
            pmid = cl.get('parent_mode_id')
            if pmid and pmid not in mode_ids:
                problems.append(f"CLAUSE {cid}: parent_mode_id {pmid!r} does not exist")
            pcid = cl.get('parent_clause_id')
            if pcid is not None and pcid not in clause_ids:
                problems.append(f"CLAUSE {cid}: dangling parent_clause_id {pcid!r}")
            if 'container' in cl:
                mck = cl['container'].get('mode_container_kind')
                if 'kind' in cl['container']:
                    problems.append(f"CONTAINER stray 'kind' field: {cid}")
                if mck not in VALID_MODE_KIND:
                    problems.append(f"BAD mode_container_kind: {cid} = {mck!r}")
            for v in cl.get('values', []):
                allowed = BASE_VALUE_FIELDS | {"multiplier"}
                extra = set(v.keys()) - allowed
                missing = BASE_VALUE_FIELDS - set(v.keys())
                if extra:
                    problems.append(f"VALUE {cid} role={v.get('role')}: extra fields {extra}")
                if missing:
                    problems.append(f"VALUE {cid} role={v.get('role')}: missing fields {missing}")
                k = v.get('kind')
                if k not in VALID_VALUE_KIND:
                    problems.append(f"VALUE {cid} role={v.get('role')}: bad kind {k!r}")
                if k == 'LITERAL' and v.get('value') is None:
                    problems.append(f"VALUE {cid} role={v.get('role')}: LITERAL with null value")
                if k != 'LITERAL' and v.get('value') is not None:
                    problems.append(f"VALUE {cid} role={v.get('role')}: kind={k} but value non-null")
                if k == 'SCALED' and 'multiplier' not in v:
                    problems.append(f"VALUE {cid} role={v.get('role')}: SCALED missing multiplier")
                # multiplier also valid on COUNT (per-unit literal alongside a
                # dynamic repeat count, e.g. "two +1/+1 counters ... for each
                # sprout vote") -- see _decisions.value_model.record in the
                # gold file itself for the worked example (Orchard Elemental).
                if k not in ('SCALED', 'COUNT') and 'multiplier' in v:
                    problems.append(f"VALUE {cid} role={v.get('role')}: multiplier present on kind={k}")

for card in d['cards']:
    for m in card.get('modes', []):
        if m['choice_clause_id'] not in clause_ids:
            problems.append(f"MODE {m['mode_id']}: choice_clause_id missing")
        if m['kind'] not in VALID_MODE_RECORD_KIND:
            problems.append(f"MODE {m['mode_id']}: bad kind {m['kind']!r}")
        if m['kind'] != 'PARAMETER' and m.get('value') is not None:
            problems.append(f"MODE {m['mode_id']}: kind={m['kind']} but value non-null")

for pr in problems:
    print(" -", pr)
print(f"\nTOTAL PROBLEMS: {len(problems)}")
print(f"\ncards: {len(d['cards'])}  clauses: {sum(len(s['clauses']) for c in d['cards'] for s in c['segments'])}  modes: {sum(len(c.get('modes', [])) for c in d['cards'])}")
