# COPY-fix result — evidence grade (registered forbearance, 2026-08-04)

**This document creates no artifact and revises no result.** It grades the
evidence behind the COPY-fix 28/28 PASS, and records that the missing artifact
is a **decision not to reconstruct**, not an oversight. Silent forbearance
would eventually read as the latter.

## The grade

> **TESTIMONY-STRENGTH.** Contemporaneously recorded in prose and commit
> history, correctly ordered, and never artifact-backed.
>
> **Anything citing the 28/28 result cites it at this grade.**

This is a statement about *re-verifiability*, not about doubt. The result is
almost certainly sound — see What supports it. The point is that a future
reader should be able to tell which links in the chain are artifact-strength
and which are testimony-strength **without excavating a session transcript.**

## Why the grade is load-bearing

The citation chain is real and it runs through everything downstream:

```
28/28 PASS on SET EQUALITY
  → "the autopsy taxonomy predicts recovery by IDENTITY, not just volume"
    → the miss categories can be trusted to scope the vocabulary work
      → the coverage plan (steps 1, 3a, 3b, 3c(i), 3c(ii)) and its sequencing
```

`6baf7ac` states the inference explicitly: *"the calibration result the fix was
sequenced first to obtain."* The COPY fix was deliberately run first **because**
its expected effect was knowable in advance, making it a calibration test of
the taxonomy itself. So this is not a peripheral result — it is the one that
licensed trusting the taxonomy at all.

## What supports it

- **`0265db3`** — *"Freeze the gate population as a hashed artifact; register
  the COPY-fix prediction."* The prediction is committed **before** the patch.
- **`6baf7ac`** — the scoring commit, dated 2026-08-04, recording in its own
  message: `registered predicted set 28 / newly caught 28 /
  recovered == predicted TRUE (0 either side, 0 lost)`, `r 31.0% → 33.6%
  (325 → 353 of 1,050)`, `CYCLE FP 8/3,000 → 8/3,000`.
- **`copy_fix_prediction_v1.md`** — registers the prediction, the three
  outcomes (pass / partial / fail), the FP constraint, and **names the 7
  pairs expected NOT to recover**.

Commit order is correct and the record is contemporaneous. As testimony goes,
this is good testimony.

## What is missing, precisely

No `copy_fix_prediction_v1.json`, and no `score_copy_fix.py`. The three later
repairs each ship `.md` + `.json` + `score_*.py`; this one does not.

The distinction that matters:

- **The count is reconstructible.** The prose gives its own decomposition —
  Rite of Replication, Heat Shimmer and Progenitor Mimic at 2 pairs each, plus
  22 one-shot copy spells at one apiece. 6 + 22 = 28. That arithmetic checks.
- **The membership is not.** The 28 are never enumerated. And membership is
  exactly what the load-bearing claim asserts: `6baf7ac` says *"not just the
  right count, the right pairs."*

**So the strongest form of the claim — set equality, prediction by identity —
is the part that cannot be re-verified today.**

## Why it is not reconstructed

Two independent reasons, either sufficient.

**1. A reconstruction in registration format would be backdating.** An artifact
dated today, presented in the same format as the three that were genuinely
registered before their patches, would misrepresent when the commitment was
made. The format carries the claim "this was fixed in advance"; producing one
after the fact makes that claim falsely.

**2. Reconstruction from prose has already been attempted here, and failed.**
This is not a hypothetical risk. It is **A.5 #7**, and it is *this document*:

> the COPY-fix scoring script rebuilt "the 28 `blocked_selfscope` pairs whose
> blocking producer is copy-gated" from its description, **got 72**, and would
> have reported a weaker result than the truth.
> — `score_combat_vocab.py`

A 2.6× error, from the only tool available for a reconstruction: the prose
predicate. **The artifact discipline for predictions exists because of this
document's lack of one.** Every later prediction ships as (data, predicate,
hash) precisely so that scoring loads a set rather than re-executing a recipe,
and `gate2b_prereq_arm.py` carries the same rule for §A.13's predicate: *"a
predicate that lives in one place cannot drift."*

Retrofitting this artifact would mean re-running the exact operation whose
failure created the rule against it.

## Consequence, registered

1. **Cite at grade.** Any downstream claim resting on 28/28 — the taxonomy's
   identity-level calibration, and the coverage-plan scoping built on it —
   inherits testimony-strength for the set-equality component. The *count* and
   the *r movement* (31.0% → 33.6%) are separately corroborated by the
   population artifact and remain checkable against it.
2. **No reconstruction.** Not now, not later, not "just to have the file."
3. **This gap does not generalise.** It is an artifact of chronology: the
   discipline was invented in response to this repair. The three subsequent
   repairs are artifact-strength, and `python gate_artifacts.py` verifies them.
4. **If the set-equality claim ever becomes load-bearing for a go decision**,
   the honest route is a fresh, forward-registered calibration test — not an
   excavation of this one.
