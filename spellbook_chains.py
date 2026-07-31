"""
spellbook_chains.py -- measure whether Commander Spellbook's per-variant
`description` field is parseable into ground-truth producer/consumer chains.

Run from PileOfCardsParser, after spellbook_probe.py has cached the dump:

    uv run python spellbook_chains.py

Outputs:
    spellbook_chains.json    machine-readable measurements
    spellbook_chains.md      the report to read
    spellbook_chains.jsonl   parsed chains, one variant per line (the dataset)

Stdlib only. Peak memory is dominated by json.load of the ~600MB dump.

WHY THIS EXISTS
---------------
spellbook_probe.py established that the bulk dump carries `produces` but NOT
`needs` or `removes` -- those live on the editorial Combo model, which is not
published. So the dump is not a producer/consumer EDGE list.

But every variant carries `description`: a numbered, formulaic, step-by-step
trace of the actual chain, terminated by "Repeat." when it loops. That is the
edge sequence in prose. If it parses reliably, we get ~100k labeled chains --
a far better artifact than the structured `needs` field would have been, because
it is per-concrete-card-set, ordered, and marks its own cycles.

This script measures regularity. It does not build a graph.
"""

from __future__ import annotations

import collections
import json
import os
import re
import sys

DUMP_PATH = "spellbook_variants.json"
OUT_JSON = "spellbook_chains.json"
OUT_MD = "spellbook_chains.md"
OUT_JSONL = "spellbook_chains.jsonl"

# ---- step classification -------------------------------------------------
# Each pattern maps a step's opening to a structural role. The point is to find
# out how much of the corpus falls into a small closed set of shapes.

STEP_KINDS: list[tuple[str, re.Pattern]] = [
    ("COST_ACTIVATE",  re.compile(r"^activate\b", re.I)),
    ("COST_CAST",      re.compile(r"^cast\b", re.I)),
    ("COST_PLAY",      re.compile(r"^play\b", re.I)),
    ("TRIGGER_WHEN",   re.compile(r"^when(ever)?\b", re.I)),
    ("RESOLVE",        re.compile(r"^resolve\b", re.I)),
    ("PRIORITY",       re.compile(r"^holding priority\b", re.I)),
    ("REPEAT",         re.compile(r"^repeat\b", re.I)),
    ("LET",            re.compile(r"^let\b", re.I)),
    ("SACRIFICE",      re.compile(r"^sacrifice\b", re.I)),
    ("TAP",            re.compile(r"^tap\b", re.I)),
    ("TARGET",         re.compile(r"^target\b", re.I)),
    ("CHOOSE",         re.compile(r"^choose\b", re.I)),
    ("PAY",            re.compile(r"^pay\b", re.I)),
    ("RETURN",         re.compile(r"^return\b", re.I)),
    ("DECLARE",        re.compile(r"^declare\b", re.I)),
    ("BEFORE",         re.compile(r"^before\b", re.I)),
    ("IN_RESPONSE",    re.compile(r"^in response\b", re.I)),
    ("WITH",           re.compile(r"^with\b", re.I)),
    ("IF",             re.compile(r"^if\b", re.I)),
]

# ---- event phrase extraction --------------------------------------------
# These are the phrasings that name a game event inside a step. The controlled
# vocabulary we care about is exactly the set of events that appear here.

EVENT_PATTERNS: list[tuple[str, re.Pattern]] = [
    ("ETB",                 re.compile(r"enters? (?:the battlefield|play)\b", re.I)),
    ("LTB",                 re.compile(r"leaves? the battlefield\b", re.I)),
    ("DIES",                re.compile(r"\bdies\b|\bdie\b", re.I)),
    ("SACRIFICE",           re.compile(r"sacrific(?:e|ing|es|ed)\b", re.I)),
    ("ZONE_TO_GRAVEYARD",   re.compile(r"put(?:s|ting)? .{0,40}into (?:its owner's |their |a |your )?graveyard", re.I)),
    ("ZONE_FROM_GRAVEYARD", re.compile(r"from (?:its owner's |their |a |your |opponents' )?graveyard", re.I)),
    ("CAST",                re.compile(r"\bcast(?:s|ing)?\b", re.I)),
    ("ATTACKS",             re.compile(r"\battack(?:s|ing)?\b", re.I)),
    ("COMBAT_DAMAGE",       re.compile(r"combat damage\b", re.I)),
    ("DAMAGE",              re.compile(r"deals? .{0,25}damage\b", re.I)),
    ("LIFE_GAINED",         re.compile(r"gain(?:s|ing)? .{0,15}life\b", re.I)),
    ("LIFE_LOST",           re.compile(r"los(?:e|es|ing) .{0,15}life\b", re.I)),
    ("DRAW",                re.compile(r"draw(?:s|ing)? .{0,15}card", re.I)),
    ("DISCARD",             re.compile(r"discard(?:s|ing)?\b", re.I)),
    ("MILL",                re.compile(r"\bmill(?:s|ing)?\b", re.I)),
    ("TAP",                 re.compile(r"\btap(?:s|ping)?\b", re.I)),
    ("UNTAP",               re.compile(r"\buntap(?:s|ping)?\b", re.I)),
    ("TOKEN_CREATED",       re.compile(r"creat(?:e|es|ing) .{0,30}token", re.I)),
    ("COUNTER_ADDED",       re.compile(r"put(?:s|ting)? .{0,30}counter", re.I)),
    ("MANA_ADDED",          re.compile(r"add(?:s|ing)? (?:at least )?\{", re.I)),
    ("SEARCH_LIBRARY",      re.compile(r"search .{0,20}library", re.I)),
    ("COUNTERED",           re.compile(r"\bcounter(?:s|ed)? (?:the |that |a )?spell", re.I)),
    ("EXILE",               re.compile(r"\bexil(?:e|es|ing|ed)\b", re.I)),
    ("RETURN_TO_HAND",      re.compile(r"return(?:s|ing)? .{0,40}to (?:your|their|its owner's) hand", re.I)),
]

INFINITE_RE = re.compile(r"^(?:near-)?infinite\s+(.*)$", re.I)


def split_steps(desc: str) -> list[str]:
    """Descriptions are newline-separated steps. Normalise and drop empties."""
    if not desc:
        return []
    parts = re.split(r"[\r\n]+", desc)
    return [p.strip() for p in parts if p.strip()]


def classify_step(step: str) -> str:
    for name, pat in STEP_KINDS:
        if pat.search(step):
            return name
    return "OTHER"


def events_in(step: str) -> list[str]:
    return [name for name, pat in EVENT_PATTERNS if pat.search(step)]


def main() -> None:
    if not os.path.exists(DUMP_PATH):
        sys.exit(f"[fatal] {DUMP_PATH} not found. Run spellbook_probe.py first.")

    print(f"[load] {DUMP_PATH} ({os.path.getsize(DUMP_PATH)/1e6:.0f} MB) -- this takes a minute")
    with open(DUMP_PATH, "r", encoding="utf-8") as fh:
        doc = json.load(fh)
    variants = doc.get("variants") or []
    print(f"[ok] {len(variants):,} variants")

    n_desc = 0
    n_empty = 0
    step_counts = collections.Counter()
    kind_counts = collections.Counter()
    unmatched_openers = collections.Counter()
    event_counts = collections.Counter()
    events_per_chain = collections.Counter()
    ends_repeat = 0
    all_kinds_closed = 0          # chains where every step matched a known kind
    infinite_nouns = collections.Counter()

    # consistency: does an "Infinite <E>" label co-occur with event E in the prose?
    label_event_hits = collections.Counter()
    label_event_total = collections.Counter()

    # does the chain's FIRST step carry a cost-side event? (the Apostle question)
    first_step_kind = collections.Counter()
    cost_step_produces_event = collections.Counter()

    out = open(OUT_JSONL, "w", encoding="utf-8")

    for v in variants:
        desc = v.get("description") or ""
        steps = split_steps(desc)
        if not steps:
            n_empty += 1
            continue
        n_desc += 1
        step_counts[min(len(steps), 30)] += 1

        kinds = [classify_step(s) for s in steps]
        for k in kinds:
            kind_counts[k] += 1
        for s, k in zip(steps, kinds):
            if k == "OTHER":
                # record the first three words so the residue is characterisable
                unmatched_openers[" ".join(s.split()[:3]).lower()] += 1
        if "OTHER" not in kinds:
            all_kinds_closed += 1

        first_step_kind[kinds[0]] += 1
        if kinds[-1] == "REPEAT":
            ends_repeat += 1

        chain_events: list[list[str]] = []
        for s in steps:
            evs = events_in(s)
            chain_events.append(evs)
            for e in evs:
                event_counts[e] += 1
        flat = {e for evs in chain_events for e in evs}
        events_per_chain[len(flat)] += 1

        # cost-side production check
        for s, k, evs in zip(steps, kinds, chain_events):
            if k in ("COST_ACTIVATE", "COST_CAST", "COST_PLAY", "SACRIFICE", "PAY", "TAP"):
                for e in evs:
                    cost_step_produces_event[e] += 1

        # label/prose consistency
        for feat in (v.get("produces") or []):
            name = feat.get("feature", {}).get("name") if isinstance(feat, dict) else feat
            if not isinstance(name, str):
                continue
            m = INFINITE_RE.match(name)
            if not m:
                continue
            noun = m.group(1).strip().lower()
            infinite_nouns[noun] += 1
            guess = None
            for key, pats in (("ETB", ("etb", "enters")), ("LTB", ("ltb", "leaves")),
                              ("DIES", ("death", "dies")), ("SACRIFICE", ("sacrifice",)),
                              ("LIFE_GAINED", ("lifegain", "life gain")),
                              ("DRAW", ("draw",)), ("TOKEN_CREATED", ("token",)),
                              ("MANA_ADDED", ("mana",)), ("DAMAGE", ("damage",)),
                              ("MILL", ("mill",)), ("UNTAP", ("untap",)),
                              ("COUNTER_ADDED", ("counter",))):
                if any(p in noun for p in pats):
                    guess = key
                    break
            if guess:
                label_event_total[guess] += 1
                if guess in flat:
                    label_event_hits[guess] += 1

        out.write(json.dumps({
            "id": v.get("id"),
            "cards": [c.get("card", {}).get("name") if isinstance(c, dict) else c
                      for c in (v.get("uses") or [])],
            "produces": [f.get("feature", {}).get("name") if isinstance(f, dict) else f
                         for f in (v.get("produces") or [])],
            "steps": [{"text": s, "kind": k, "events": e}
                      for s, k, e in zip(steps, kinds, chain_events)],
            "loops": kinds[-1] == "REPEAT",
        }, ensure_ascii=False) + "\n")

    out.close()

    total_steps = sum(kind_counts.values())
    findings = {
        "n_variants": len(variants),
        "n_with_description": n_desc,
        "n_without_description": n_empty,
        "step_count_hist": dict(sorted(step_counts.items())),
        "total_steps": total_steps,
        "step_kinds": kind_counts.most_common(),
        "pct_steps_classified": round(100 * (total_steps - kind_counts["OTHER"]) / max(total_steps, 1), 2),
        "n_chains_fully_classified": all_kinds_closed,
        "pct_chains_fully_classified": round(100 * all_kinds_closed / max(n_desc, 1), 2),
        "unmatched_openers_top": unmatched_openers.most_common(50),
        "first_step_kind": first_step_kind.most_common(),
        "ends_with_repeat": ends_repeat,
        "pct_ends_with_repeat": round(100 * ends_repeat / max(n_desc, 1), 2),
        "event_counts": event_counts.most_common(),
        "distinct_events_per_chain_hist": dict(sorted(events_per_chain.items())),
        "cost_step_produces_event": cost_step_produces_event.most_common(),
        "label_prose_consistency": {
            k: {"label_n": label_event_total[k], "prose_hit": label_event_hits[k],
                "pct": round(100 * label_event_hits[k] / max(label_event_total[k], 1), 1)}
            for k in sorted(label_event_total, key=lambda x: -label_event_total[x])
        },
        "infinite_nouns_top": infinite_nouns.most_common(60),
    }

    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(findings, fh, indent=1, ensure_ascii=False)
    write_report(findings)
    print(f"[ok] wrote {OUT_JSON}, {OUT_MD}, {OUT_JSONL}")


def write_report(f: dict) -> None:
    L: list[str] = []
    A = L.append
    A("# Are Spellbook descriptions parseable into chains?\n")
    A(f"**{f['n_with_description']:,} of {f['n_variants']:,} variants carry a description** "
      f"({f['n_without_description']:,} without).")
    A(f"**{f['total_steps']:,} total steps.**\n")

    A("## Headline\n")
    A(f"- Steps matching a known structural shape: **{f['pct_steps_classified']}%**")
    A(f"- Chains where *every* step matched: **{f['pct_chains_fully_classified']}%** "
      f"({f['n_chains_fully_classified']:,} chains)")
    A(f"- Chains ending in an explicit `Repeat.`: **{f['pct_ends_with_repeat']}%** "
      f"({f['ends_with_repeat']:,}) -- self-declared cycles\n")
    A("If the first two numbers are high, the description corpus is a usable")
    A("ground-truth chain dataset and the `needs` gap does not matter. If the")
    A("residue is large, read the unmatched openers below before trusting it.\n")

    A("## Step kinds\n")
    A("| kind | n | % |")
    A("|---|---|---|")
    for k, n in f["step_kinds"]:
        A(f"| {k} | {n:,} | {100*n/max(f['total_steps'],1):.1f} |")

    A("\n## Events named in steps\n")
    A("This is the controlled vocabulary the corpus actually uses -- the closed")
    A("`event` enum should be derived from this, not invented.\n")
    A("| event | n steps |")
    A("|---|---|")
    for k, n in f["event_counts"]:
        A(f"| {k} | {n:,} |")

    A("\n## Do cost-side steps produce events?\n")
    A("The Shadowborn Apostle question: a cost (`Sacrifice six creatures...`) is a")
    A("producer, not just a price. If SACRIFICE/DIES/TAP rank high here, cost")
    A("clauses must emit produced events or these edges are invisible.\n")
    A("| event emitted from a cost step | n |")
    A("|---|---|")
    for k, n in f["cost_step_produces_event"][:20]:
        A(f"| {k} | {n:,} |")

    A("\n## Label/prose consistency\n")
    A("For variants labeled `Infinite <E>`, does the prose actually mention event E?")
    A("Low percentages mean the label is an *inference* over the loop rather than a")
    A("restatement of a step -- which tells us how much work cycle-detection has to do.\n")
    A("| event | labeled | prose mentions it | % |")
    A("|---|---|---|---|")
    for k, v in f["label_prose_consistency"].items():
        A(f"| {k} | {v['label_n']:,} | {v['prose_hit']:,} | {v['pct']} |")

    A("\n## Step-count distribution\n")
    A("| steps | chains |")
    A("|---|---|")
    for k, v in f["step_count_hist"].items():
        A(f"| {k} | {v:,} |")

    A("\n## First-step kind\n")
    A("| kind | n |")
    A("|---|---|")
    for k, n in f["first_step_kind"]:
        A(f"| {k} | {n:,} |")

    if f["unmatched_openers_top"]:
        A("\n## Unmatched step openers (the residue)\n")
        for s, n in f["unmatched_openers_top"][:40]:
            A(f"- `{s}` ({n:,})")

    A("\n## `Infinite <noun>` vocabulary\n")
    A("| n | noun |")
    A("|---|---|")
    for s, n in f["infinite_nouns_top"][:40]:
        A(f"| {n:,} | {s} |")

    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
