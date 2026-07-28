# Clause-splitting system — design outline

*Purpose: intermediate representation between raw oracle text and an encoder — grammatical/structural tagging instead of full CDL semantics. Feeds Arm B+ in the T4 ablation ladder (A: whole text → B: segments → B+: tagged clauses → C: CDL).*

---

## 1. Scope decision up front

**Fail-soft, not fail-hard.** This is CDL's most important design lesson, inverted. If a clause can't be classified, it still passes through with its content embedding intact and a tag of `UNCLASSIFIED` — it never blocks the pipeline. Coverage failures degrade tag quality on that one clause, not the whole card. This is what gives the system its near-total-coverage property; guard it — don't let the classifier grow hard failure modes.

**Reuse, don't rebuild.** The CDL parser's tokenizer layer (mana symbols, reminder-text stripping, keyword normalization) and its segment-boundary logic (splitting oracle text into abilities — activated on `:`, triggered on keyword cues) already solve two of the five stages below. This system only needs new work below the segment level.

---

## 2. Pipeline stages

```
oracle text
  → [1] tokenize / normalize          (reuse CDL layer 1)
  → [2] segment split (abilities)     (reuse CDL segment logic)
  → [3] clause split (within segment)  ← new
  → [4] clause type classify           ← new
  → [5] tag extraction                 ← new
  → [6] numeral parameterization       ← new
  → clause records
```

### [3] Clause splitting
Split each segment into clauses on: sentence boundaries (`.`), semicolons, the cost/effect colon, and `, then`. The genuinely ambiguous case — conjunctions joining two independent clauses ("sacrifice a creature, then draw a card") vs. one clause with a compound action — needs a small ruled decision, not a universal answer. Default: split on `, then` and on `and` only when both sides contain their own verb (crude POS heuristic is enough). Treat this as CDL's "is effect-list scope strictly sequential" question, transplanted — expect to revisit it once real cards start breaking the initial rule, not before.

### [4] Clause type classification
Closed vocabulary, keyword/decision-list driven, no ML:

| Type | Cue examples |
|---|---|
| `TRIGGER` | whenever, when, at the beginning of |
| `COST` | text before an activated-ability colon; sacrifice/pay/discard/tap as a cost |
| `CONDITION` | if, unless, as long as, for each |
| `ACTION` | default — the actual game-state change |
| `STATIC` | continuous, no trigger/condition, present tense ("creatures you control get...") |
| `REPLACEMENT` | would...instead |
| `CHOICE` | choose one/two, may (as a structural modifier, see below) |

### [5] Tag extraction
Per-clause metadata, not mutually exclusive:

| Tag | Values | Notes |
|---|---|---|
| `modality` | MAY \| MUST (default) | "you may" |
| `target_scope` | SELF \| TARGET \| ALL \| EACH_OPPONENT \| EACH_PLAYER \| CONTROLLER_ONLY \| OPPONENTS_ONLY | the you-control vs opponents-control vs all distinction that matters most |
| `target_type` | CREATURE \| PLAYER \| PERMANENT \| CARD \| ... | |
| `zone` | BATTLEFIELD \| GRAVEYARD \| HAND \| LIBRARY \| EXILE | |
| `duration` | UNTIL_EOT \| PERMANENT \| ... | |

Keep this list short at v0. Every added tag is a new thing the classifier must get right on 30,000 cards — grow it from observed gaps, same bottom-up discipline that's driven CDL, not speculative completeness.

### [6] Numeral parameterization
Pull literal numbers (digits and number-words) out into an explicit `value` field rather than leaving them in the embedded text span. This is the one piece of canonicalization this system keeps from CDL, and it's cheap: "loses 2 life" and "loses 3 life" become the same tagged clause with different `value`, instead of two points that drift apart in embedding space over a number the encoder shouldn't have to infer from digits.

---

## 3. Output record (per clause)

```json
{
  "clause_id": "c_0042_1",
  "segment_id": "s_0042",
  "text_span": "you may destroy target creature",
  "type": "ACTION",
  "tags": {
    "modality": "MAY",
    "target_scope": "TARGET",
    "target_type": "CREATURE"
  },
  "values": [],
  "classifier_confidence": "RULE" 
}
```

`classifier_confidence: RULE | BOOTSTRAP | UNCLASSIFIED` — worth keeping from day one. It's what makes coverage measurable and what tells you where the LLM-bootstrap queue should look next.

---

## 4. Encoder-facing structure

Per the earlier design: tags carried as **explicit categorical features**, not injected as text tokens — inline tags risk being under-weighted the same way "may" already is in raw text. Route by `type` into fixed pooling slots (trigger slot, action slot, cost slot) rather than flat-averaging, so a trigger can never wash out into an action. Numeral `value` fields go in as numeric features, not tokenized digits.

---

## 5. Where LLM assistance fits

Same discipline as CDL's keyword bootstrap: **offline only, never in the running pipeline.** When a clause hits `UNCLASSIFIED` or a novel cue pattern, batch these, propose type/tags via LLM, human-review, freeze into the rule table. The running annotator stays 100% deterministic and rule-based — same input always produces same output, no exceptions.

---

## 6. Validation (before this feeds T4)

- **Coverage:** fraction of clauses with `RULE` confidence vs `UNCLASSIFIED`, corpus-wide and appearance-weighted (same T0 logic). Expect this to be far higher than CDL's — that's the entire premise being tested.
- **Divergence:** run T1's approach on clause tags instead of full CDL — do reprints and paraphrase pairs get the same `type`/`tags`? Numeral parameterization should already fix the "twice that much life" case; this checks whether it does.
- **Boundary sanity:** spot-check clause splits on a sample against a hand-annotated set. This is the step most likely to need a second pass once real ambiguity turns up.

---

## 7. Build order

1. Clause splitter — sentence/colon/semicolon boundaries only, no `and`/`then` heuristics yet. Validate on a sample.
2. Add `and`/`then` splitting once the simple version's failure cases are visible.
3. Type classifier — the six types, keyword-driven.
4. Tag extractors — modality first (cheapest, highest-value given the leakage finding), then target_scope, then the rest.
5. Numeral parameterization.
6. Run coverage + divergence validation.
7. Wire into encoder as Arm B+ for T4.

Layered validation, same as the CDL parser build: each stage complete and checked before the next depends on it.
