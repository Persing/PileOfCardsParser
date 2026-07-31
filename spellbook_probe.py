"""
spellbook_probe.py -- pull Commander Spellbook's bulk variant dump and answer the
viability question for a CDL-derived producer/consumer graph BEFORE building one.

Run from the PileOfCardsParser directory (it reads corpus_snapshot.json from cwd):

    uv run python spellbook_probe.py                 # pull (cached) + full report
    uv run python spellbook_probe.py --refresh       # force re-download
    uv run python spellbook_probe.py --no-net        # use cached dump only

Outputs:
    spellbook_variants.json      raw dump (cached, ~tens of MB)
    spellbook_probe.json         machine-readable findings
    spellbook_probe.md           the report to read

Stdlib only -- no dependencies beyond Python 3.10+.

WHAT THIS ANSWERS
-----------------
1. Corpus size: variants, distinct features, distinct cards, cards-per-variant.
2. The Feature vocabulary, with frequency split by produced-vs-needed.
3. Addressability: what fraction of variants sit entirely inside our 29.6k corpus.
4. The eval set: small fully-addressable variants, written out as a back-test target.
5. Event-shapedness: how much of their vocabulary is expressible as (event, params)
   tuples versus opaque aggregate strings like "Infinite mana".

WHAT IT DELIBERATELY DOES NOT DO
--------------------------------
It does not score a graph. There is no graph yet. This measures whether the
ground truth is usable and how big the addressable slice is -- the cheap check
that precedes building anything.
"""

from __future__ import annotations

import argparse
import collections
import json
import os
import re
import sys
import urllib.request

DUMP_URL = "https://json.commanderspellbook.com/variants.json"
DUMP_PATH = "spellbook_variants.json"
CORPUS_PATH = "corpus_snapshot.json"
OUT_JSON = "spellbook_probe.json"
OUT_MD = "spellbook_probe.md"

# Event vocabulary currently emitted by the clause pipeline's TRIGGER clauses.
# Source: observed values in sample_accuracy_400.jsonl. Kept here so the report
# can measure their Feature vocabulary against what we can already express.
PIPELINE_EVENTS = {
    "ETB", "CAST", "DIES", "COMBAT_DAMAGE_DEALT", "ATTACKS", "LIFE_GAINED",
    "DISCARD", "BECOMES_TARGET", "SACRIFICE", "BECOMES_BLOCKED", "LIFE_LOST",
}

# Rough lexical probe for "is this feature name event-shaped or aggregate-shaped".
# Aggregate features are the ones a mechanical graph cannot emit directly -- they
# are conclusions drawn over an unbounded loop, not single game events.
AGGREGATE_MARKERS = (
    "infinite", "arbitrarily large", "arbitrary", "unbounded", "any number of times",
    "win the game", "lose the game", "wins the game", "loses the game",
    "each opponent loses the game", "draw the game",
)


# ---------------------------------------------------------------- fetch


def fetch_dump(refresh: bool, allow_net: bool) -> dict:
    if os.path.exists(DUMP_PATH) and not refresh:
        size = os.path.getsize(DUMP_PATH)
        print(f"[cache] using {DUMP_PATH} ({size/1e6:.1f} MB)")
        with open(DUMP_PATH, "r", encoding="utf-8") as fh:
            return json.load(fh)

    if not allow_net:
        sys.exit(f"[fatal] --no-net given but {DUMP_PATH} is absent. Run without --no-net once.")

    print(f"[net] downloading {DUMP_URL} ...")
    req = urllib.request.Request(
        DUMP_URL,
        headers={
            # Identify the client. Be a good citizen: this is one request.
            "User-Agent": "cdl-research-probe/1.0 (personal research; single bulk pull)",
            "Accept": "application/json",
        },
    )
    tmp = DUMP_PATH + ".part"
    with urllib.request.urlopen(req, timeout=300) as resp, open(tmp, "wb") as out:
        total = 0
        while True:
            chunk = resp.read(1 << 20)
            if not chunk:
                break
            out.write(chunk)
            total += len(chunk)
            print(f"\r[net] {total/1e6:.1f} MB", end="", flush=True)
    print()
    os.replace(tmp, DUMP_PATH)
    with open(DUMP_PATH, "r", encoding="utf-8") as fh:
        return json.load(fh)


# ------------------------------------------------- schema-tolerant accessors
# Their serializer is camelCased and the shape has changed before (the dump was
# withdrawn from the frontend bundle in early 2024 and reinstated here). Probe
# for keys rather than assuming them, and report what was actually found.


def first_key(d: dict, *candidates, default=None):
    for k in candidates:
        if k in d:
            return d[k]
    return default


def variant_cards(v: dict) -> list[str]:
    """Card names used by a variant, tolerating several plausible shapes."""
    raw = first_key(v, "uses", "cards", "cardsUsed", default=[]) or []
    names: list[str] = []
    for entry in raw:
        if isinstance(entry, str):
            names.append(entry)
        elif isinstance(entry, dict):
            card = first_key(entry, "card", default=None)
            if isinstance(card, dict):
                n = first_key(card, "name", "cardName")
            elif isinstance(card, str):
                n = card
            else:
                n = first_key(entry, "name", "cardName")
            if n:
                names.append(n)
    return names


def feature_names(v: dict, *keys) -> list[str]:
    out: list[str] = []
    for key in keys:
        raw = v.get(key) or []
        for entry in raw:
            if isinstance(entry, str):
                out.append(entry)
            elif isinstance(entry, dict):
                feat = first_key(entry, "feature", default=None)
                if isinstance(feat, dict):
                    n = first_key(feat, "name")
                elif isinstance(feat, str):
                    n = feat
                else:
                    n = first_key(entry, "name")
                if n:
                    out.append(n)
    return out


def norm(s: str) -> str:
    """Normalise a card name for corpus matching: casefold, strip, collapse space."""
    s = s.strip()
    # Split double-faced names on the // separator and keep the front face.
    if "//" in s:
        s = s.split("//")[0].strip()
    return re.sub(r"\s+", " ", s).casefold()


# ---------------------------------------------------------------- analysis


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true", help="force re-download")
    ap.add_argument("--no-net", action="store_true", help="cached dump only")
    ap.add_argument("--eval-max-cards", type=int, default=3,
                    help="max cards per variant for the eval set (default 3)")
    args = ap.parse_args()

    doc = fetch_dump(args.refresh, allow_net=not args.no_net)

    variants = first_key(doc, "variants", default=None)
    if variants is None:
        sys.exit(f"[fatal] no 'variants' key. Top-level keys: {sorted(doc)[:20]}")

    meta = {
        "dump_timestamp": first_key(doc, "timestamp"),
        "dump_version": first_key(doc, "version"),
        "top_level_keys": sorted(doc.keys()),
        "n_variants": len(variants),
        "n_aliases": len(first_key(doc, "aliases", default=[]) or []),
        "variant_keys_observed": sorted({k for v in variants[:500] for k in v}),
    }
    print(f"[ok] {meta['n_variants']:,} variants, dump {meta['dump_version']} @ {meta['dump_timestamp']}")

    # ---- corpus
    corpus: set[str] = set()
    if os.path.exists(CORPUS_PATH):
        with open(CORPUS_PATH, "r", encoding="utf-8") as fh:
            corpus = {norm(k) for k in json.load(fh)}
        print(f"[ok] local corpus: {len(corpus):,} cards")
    else:
        print(f"[warn] {CORPUS_PATH} not found -- addressability section will be skipped")

    produced = collections.Counter()
    needed = collections.Counter()
    removed = collections.Counter()
    card_freq = collections.Counter()
    size_hist = collections.Counter()

    addressable_by_size = collections.Counter()
    total_by_size = collections.Counter()
    eval_set: list[dict] = []
    missing_cards = collections.Counter()

    for v in variants:
        cards = variant_cards(v)
        n = len(cards)
        size_hist[n] += 1
        total_by_size[n] += 1
        for c in cards:
            card_freq[c] += 1

        for f in feature_names(v, "produces", "features", "producedFeatures"):
            produced[f] += 1
        for f in feature_names(v, "needs", "neededFeatures"):
            needed[f] += 1
        for f in feature_names(v, "removes", "removedFeatures"):
            removed[f] += 1

        if corpus and cards:
            miss = [c for c in cards if norm(c) not in corpus]
            if not miss:
                addressable_by_size[n] += 1
                if n <= args.eval_max_cards:
                    eval_set.append({
                        "id": first_key(v, "id"),
                        "cards": cards,
                        "produces": feature_names(v, "produces", "features", "producedFeatures"),
                        "needs": feature_names(v, "needs", "neededFeatures"),
                        "identity": first_key(v, "identity", "colorIdentity"),
                        "description": first_key(v, "description"),
                    })
            else:
                for c in miss:
                    missing_cards[c] += 1

    all_features = set(produced) | set(needed) | set(removed)

    # ---- event-shapedness
    aggregate = sorted(f for f in all_features
                       if any(m in f.casefold() for m in AGGREGATE_MARKERS))
    concrete = sorted(all_features - set(aggregate))

    # crude alignment probe against the pipeline's existing consumer vocabulary
    def guess_event(f: str) -> str | None:
        fl = f.casefold()
        table = [
            ("LIFE_GAINED", ("gain life", "lifegain", "life gain")),
            ("LIFE_LOST", ("lose life", "loses life", "life loss")),
            ("DIES", ("dies", "die", "creature death", "sacrifice")),
            ("SACRIFICE", ("sacrifice",)),
            ("ETB", ("enters the battlefield", "etb", "enters")),
            ("CAST", ("cast", "cast for free")),
            ("COMBAT_DAMAGE_DEALT", ("combat damage",)),
            ("ATTACKS", ("attack",)),
            ("DISCARD", ("discard",)),
        ]
        for ev, pats in table:
            if any(p in fl for p in pats):
                return ev
        return None

    mapped = {f: guess_event(f) for f in concrete}
    mapped_hit = {f: e for f, e in mapped.items() if e}

    findings = {
        "meta": meta,
        "features": {
            "n_distinct": len(all_features),
            "n_produced_distinct": len(produced),
            "n_needed_distinct": len(needed),
            "n_removed_distinct": len(removed),
            "top_produced": produced.most_common(60),
            "top_needed": needed.most_common(60),
            "top_removed": removed.most_common(20),
        },
        "event_shapedness": {
            "n_aggregate": len(aggregate),
            "n_concrete": len(concrete),
            "aggregate_examples": aggregate[:40],
            "n_concrete_mapped_to_pipeline_event": len(mapped_hit),
            "mapped_examples": dict(list(mapped_hit.items())[:40]),
            "unmapped_concrete_examples": [f for f in concrete if f not in mapped_hit][:60],
            "pipeline_events_reference": sorted(PIPELINE_EVENTS),
        },
        "size_distribution": dict(sorted(size_hist.items())),
        "addressability": {
            "local_corpus_size": len(corpus),
            "by_size": {str(k): {"total": total_by_size[k],
                                 "fully_in_corpus": addressable_by_size[k]}
                        for k in sorted(total_by_size)},
            "total_fully_in_corpus": sum(addressable_by_size.values()),
            "top_missing_cards": missing_cards.most_common(40),
        },
        "eval_set": {
            "max_cards": args.eval_max_cards,
            "n": len(eval_set),
            "sample": eval_set[:25],
        },
        "cards": {
            "n_distinct": len(card_freq),
            "top_by_variant_count": card_freq.most_common(40),
        },
    }

    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(findings, fh, indent=1, ensure_ascii=False)

    # full eval set separately -- this is the back-test target
    with open("spellbook_eval_set.json", "w", encoding="utf-8") as fh:
        json.dump(eval_set, fh, indent=1, ensure_ascii=False)

    write_report(findings, eval_set)
    print(f"[ok] wrote {OUT_JSON}, {OUT_MD}, spellbook_eval_set.json")


def write_report(f: dict, eval_set: list[dict]) -> None:
    m, feat, es, addr = f["meta"], f["features"], f["event_shapedness"], f["addressability"]
    L: list[str] = []
    A = L.append

    A("# Commander Spellbook probe\n")
    A(f"Dump `{m['dump_version']}` @ `{m['dump_timestamp']}`  \n")
    A(f"**{m['n_variants']:,} variants**, {m['n_aliases']:,} aliases, "
      f"{f['cards']['n_distinct']:,} distinct cards, "
      f"**{feat['n_distinct']:,} distinct features**\n")
    A(f"Observed variant keys: `{'`, `'.join(m['variant_keys_observed'])}`\n")

    A("\n## Is the ground truth usable?\n")
    A(f"- Features that are **aggregate/unbounded** (a graph cannot emit these as single "
      f"events -- they are conclusions over a loop): **{es['n_aggregate']}**")
    A(f"- Features that are **concrete** game effects: **{es['n_concrete']}**")
    A(f"- Concrete features a lexical probe maps onto our existing 11-event consumer "
      f"vocabulary: **{es['n_concrete_mapped_to_pipeline_event']}**\n")
    A("The gap between the last two numbers is the honest size of the event-vocabulary")
    A("work. The aggregate count is the share of their labels that a mechanical graph")
    A("can only reach by *detecting a cycle*, not by matching a producer to a consumer.\n")

    A("\n## Size distribution (cards per variant)\n")
    A("| cards | variants | fully inside our corpus |")
    A("|---|---|---|")
    for k, v in sorted(f["size_distribution"].items(), key=lambda kv: int(kv[0])):
        got = addr["by_size"].get(str(k), {}).get("fully_in_corpus", 0)
        A(f"| {k} | {v:,} | {got:,} |")
    A(f"\n**Total fully addressable: {addr['total_fully_in_corpus']:,}** "
      f"against a local corpus of {addr['local_corpus_size']:,} cards.\n")

    A(f"\n## Eval set\n")
    A(f"`spellbook_eval_set.json` -- **{f['eval_set']['n']:,} variants** of "
      f"≤{f['eval_set']['max_cards']} cards, every card present locally. "
      f"This is the back-test target: a graph should recover these, and the "
      f"false-positive rate on random same-size card tuples is the number that "
      f"decides viability.\n")

    A("\n## Top produced features\n")
    A("| n | feature |")
    A("|---|---|")
    for name, n in feat["top_produced"][:30]:
        A(f"| {n:,} | {name} |")

    A("\n## Top needed features\n")
    A("| n | feature |")
    A("|---|---|")
    for name, n in feat["top_needed"][:30]:
        A(f"| {n:,} | {name} |")

    if es["aggregate_examples"]:
        A("\n## Aggregate features (cycle-detection territory)\n")
        for x in es["aggregate_examples"][:25]:
            A(f"- {x}")

    if es["unmapped_concrete_examples"]:
        A("\n## Concrete features with no obvious event mapping\n")
        A("These are the vocabulary-design work. Each needs a ruling: expressible as an")
        A("`(event, params)` tuple, or genuinely outside the event model?\n")
        for x in es["unmapped_concrete_examples"][:40]:
            A(f"- {x}")

    if addr["top_missing_cards"]:
        A("\n## Most frequent cards missing from our corpus\n")
        for name, n in addr["top_missing_cards"][:20]:
            A(f"- {name} ({n} variants)")

    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
