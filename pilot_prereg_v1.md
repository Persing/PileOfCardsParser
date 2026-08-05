# Arm-2 Pilot — Registration Addendum v1

**Status:** REGISTERED. Frozen before any scoring code ran, and before any hit
vector, recall number or p₀ estimate existed. Its commit precedes the commit
carrying `pilot_harness.py`, `pilot_features.py` or any evaluation output.

**Parent:** `fresh_concentration_criterion_v1.md` rev. 9 (§1–§3 complete, §4
unsigned). This addendum adds [P-16]–[P-22]. It **changes no §1 protocol, no §2
threshold and no §3 decision rule.** Its entire content is parameters the parent
left free while making the verdict depend on them.

---

## Why this document exists

§3 returned **stage-1 INCONCLUSIVE**, which under the two-stage [P-9] rule makes
the arm-2 pilot necessary. Building that pilot surfaced seven quantities that are
load-bearing on the verdict and **unregistered** — each one moves p₀, the bar, or
the ceiling. That is exactly the [P-15] situation: a free number that determines
an outcome, sitting outside the registration. It is closed the same way — a
permitted/forbidden source for each, frozen before the measurement.

The parent's own honesty clause applies unchanged: the ceilings are public, so
source-prohibition cannot create blindness nobody has. What it *can* do is make a
back-solve self-evident. Every parameter below therefore carries an explicit
**direction** — which verdict it favours — so a reader can audit the set for a
pattern rather than take each on trust.

**Direction-of-conservatism, inherited from [P-5] and now split by exit.** The
expected verdict is a negative, and a larger n_min makes "too small" easier. So
the conservative choice is the *smallest defensible bar* — but only for the
NEGATIVE exit. [P-20] below records why the LIVE exit needs the opposite bar, and
why one bar cannot serve both.

---

## [P-16] Candidate-pool universe

**Value: the ≥20-training-deck vocabulary — 3,356 cards.**

[P-4] registers the colour-identity *filter* ("candidate pool is colour-identity-
legal cards only, per the `load_identity()`/`ci_mask()` discipline") but never the
universe that filter applies to. Three universes are each consistent with [P-4]'s
words and differ in recall@10 by multiples: `gate2_edge_lift.py`'s detector-profile
set, this vocabulary, and MagicSpike's 13,340 `recommender_eligible` rows. Pool
size sets p₀ directly, and p₀ sets n_min. The universe was therefore the single
largest unregistered lever on the verdict.

*Permitted basis:* the frozen population's own marginal floor — `MARGINAL_MIN_DECKS
= 20`, the same rule that defines the certified population's eligibility, and the
same vocabulary the [P-15] saturation referent scored against. Choosing it keeps p₀
commensurate with the derivation that defined the [P-15] subset.
*Forbidden basis:* any universe chosen after observing its effect on p₀, on n_min,
or on the verdict.

*Direction:* a smaller pool raises recall, raises p₀ᵁᶜᴸ, raises n_min, and eases the
negative. This pool is the **smallest** of the three candidates, so the choice is
**negative-ward** and is disclosed as such. It is chosen on commensurability
grounds with [P-15], not on that direction.

**Card-index rows: 4,461** — the 3,356 scored pool plus **1,105 commanders** that
appear in a training or holdout deck but not in the pool. Commanders need an index
row for the DeckTower's commander token; they are **never candidates**. The
candidate mask is restricted to the first 3,356 rows. This mirrors MagicSpike's own
`extend_card_index_for_commanders`.

## [P-17] Feature-gap rule

**Value: backfill. The pool is never shrunk to what happens to join.**

The name→oracle_id join against Scryfall's oracle dump is lossless — **0 of 4,461**
index rows unresolved. The join into MagicSpike's feature tables is not, and it is
done **twice** because this project has committed the population/identity error
class six times:

| join | resolves | note |
|---|---|---|
| oracle_id → `card_index` | 3,690 / 4,461 | primary key |
| name → `card_index` | 4,006 / 4,461 | a **strict superset** |
| the two disagree | **0** | asserted at run time, not trusted |

The 316 name-only rows are cards whose oracle_id in `card_features.parquet` differs
from the current Scryfall dump's — an older dump, not a mismatch of identity. Since
the joins never contradict each other where both resolve, oracle_id is primary and
name is the fallback, and the zero-disagreement invariant is **asserted** rather than
assumed. **455 rows are backfilled, 65 of them inside the 3,356 scored pool (1.9%)**;
0 lacked a Scryfall record.

*Recorded correction:* an earlier probe of this gap read 301-of-3,356 against
`card_index.json` (13,262 rows, oracle_id-keyed). That file omits the ~78 commanders
and forces the oracle_id path. Against `card_features.parquet` with the name
fallback the real in-pool gap is **65**. The rule is unchanged; only the count was
wrong, and it is corrected here rather than left to disagree with the code.

Backfill builds struct via `features.struct_vec(row, None, model="B")` and text via
the saved `artifacts/embedding_model/`, so rows are built exactly as the existing
ones were. **The encoder is verified, not asserted:** it is re-implemented (the
installed `sentence-transformers` is incompatible with the interpreter's
`transformers`, and downgrading a shared interpreter to serve one backfill step
would reach outside this project), then checked by re-encoding 24 cards that already
have stored rows. **Minimum cosine against the stored table: 1.000000.** A mismatch
aborts the backfill rather than writing approximate features.

*Disclosed reconstruction:* for split/MDFC records the Scryfall top-level
power/toughness/loyalty/oracle_text are absent and the faces carry them; face 0 is
used for P/T/loyalty and the faces' oracle_text is joined. This is the one place the
backfill is not literally what `features.py` would have read.

*Permitted basis:* the pool is fixed by [P-16]; missing features are a property of
a *different* project's artifact and may not redefine it.
*Forbidden basis:* restricting the pool to the 3,055 that happen to join.

*Direction:* dropping them would shrink the pool, raise recall, raise p₀ᵁᶜᴸ and ease
the negative — a channel pointing straight at the expected verdict. Backfilling
removes the channel rather than accepting it in a favourable direction.

## [P-18] Item-generation rule

**Value: 10 masked items per holdout deck — seed 42** (realised **9,045**; see the
amendment below), generated under
the same curriculum arm 2 is trained for (`few_frac = 0.5`, `few_max = 12`, matching
`MaskingDeckDataset`). One item = one masked card occurrence in one holdout deck,
per [P-4]. Item ids are `(deck_id, target_name, context_hash)` and are stable across
runs.

*Permitted basis:* a mechanical per-deck constant under the frozen seed, and the
training curriculum's own regime so p₀ measures arm 2 at its intended operating
point. *Forbidden basis:* any count chosen after seeing recall, or tuned per deck.

*Direction:* more items only tightens the confidence interval, which **lowers** p₀ᵁᶜᴸ
and lowers n_min — i.e. makes the negative **harder**. A generous count is therefore
conservative in the direction [P-5] requires, and 10/deck is generous relative to
`eval.py`'s default of ~12 items/deck over 24 decks.

**AMENDMENT, made at generation time and before any model existed (2026-08-05).**
The stated total of 9,160 = 10 × 916 was arithmetic, not a measurement, and the
generator realises **9,045 items over 911 decks** for two mechanical reasons. Both
are statable without reference to any hit, recall figure or p₀ — no scoring code had
been written when this was recorded — so fixing them here is a specification repair,
not a response to a result.

1. **Five holdout decks produce no items.** They carry fewer than two [P-16]-pool
   cards, so no (target, context) pair can be formed. 911 of 916 decks contribute.
2. **Duplicate draws are dropped (65 of 9,110).** Ten draws per deck sample *with
   replacement* from a small space, so short decks repeat a (target, context) pair.
   A repeat is the same masked task scored twice — correlated 1.0 by construction —
   and would inflate [P-21]'s `ICC_deck` with an artifact carrying no information.
   Dedupe is mechanical: keep the first occurrence by `item_id`.

*Direction of the amendment:* dropping duplicates **lowers** ICC_deck, which lowers
DEFF_pilot, which lowers p₀ᵁᶜᴸ and n_min — i.e. it makes the negative **harder**, the
same direction [P-18] was already conservative in. It removes an artifact rather than
buying a verdict.

## [P-19] ICC estimator

**Value: one-way random-effects ANOVA ICC(1,1)** on per-item binary hits, with the
standard unequal-cluster-size correction

> `m₀ = (N − Σmᵢ²/N) / (k − 1)`,  `ICC = (MSB − MSW) / (MSB + (m₀ − 1)·MSW)`,
> truncated at 0.

Grouped **by certified pair** for the §3.2 ceiling ([P-13]'s DEFF), and **by deck**
for [P-21]. Negative estimates are truncated to 0, which is the conservative
truncation in both uses.

*Why it must be registered:* [P-13] registers `DEFF = 1 + (m̄−1)·ICC` but not which
ICC. With m̄ ≈ 2.3 on the ceiling, the estimator choice moves n_eff across the
**entire** 149–346 band — it is, after [P-16], the largest free lever in the
document. *Forbidden basis:* an estimator chosen after seeing where n_eff lands
relative to n_min.

## [P-20] Test form, and the exit-asymmetry rule

**The NEGATIVE exit is taken on the registered bar `z² · p_disc / δ²`. The LIVE exit
is taken on the exact-binomial bar. Both are always reported; neither is ever
substituted for the other. Disagreement falls into the straddle band.**

*Basis — verified, archived in `pilot_p9_verification_v1.json`.* The registered form
is a **lower envelope** of the exact requirement: 0 violations over 173 grid points,
running 8–9% below in the region that matters. A bar that understates is
direction-relative:

- On the **NEGATIVE** exit (n_min > ceiling) a smaller bar is harder to exceed, so
  it makes the negative **harder**. Correct as specified — the smallest defensible
  bar, exactly what [P-5] asks for.
- On the **LIVE** exit (n_min ≤ ceiling) a smaller bar is easier to fall below, so
  it makes LIVE **easier**. There is a band where the approximation says ≤ 149 and
  the exact test says > 149, and declaring LIVE there certifies as adequately
  powered an experiment the defensible test would run underpowered.

This is the rev. 4 lesson resurfacing at a new level: conservatism is
direction-relative, and here the direction differs **per exit**. Each exit is
therefore judged by the bar that disfavours it. The straddle band already exists to
absorb ambiguity, so the disagreement has somewhere to go without an interpretive
step.

**Boundaries, computed before the pilot ran:**

| exit | bar | fires at |
|---|---|---|
| NEGATIVE (> 346, item end) | registered | p₀ᵁᶜᴸ > **0.04495** |
| LIVE (≤ 149, cluster end) | exact | p₀ᵁᶜᴸ ≤ **0.00287** |
| straddle → [P-19] pins n_eff | both | 0.00287 < p₀ᵁᶜᴸ ≤ 0.04495 |

## [P-21] Pilot-UCL clustering correction

**Value: `DEFF_pilot = 1 + (10 − 1)·ICC_deck` via [P-19] grouped by deck; the Wilson
one-sided 95% upper limit is taken at `n_eff = 9160 / DEFF_pilot`, never at the raw
item count.**

This is the [P-13] lesson applied one level down. The 9,160 items cluster
10-per-deck across 916 decks; items from one deck share a commander, a colour
identity and a candidate pool, so they are not independent. A naive item-count
Wilson UCL is too tight — p₀ᵁᶜᴸ biased low, n_min biased low, **LIVE-ward, the same
asymmetric direction as [P-20]**. It would be incoherent for the pilot to ignore the
pseudo-replication the parent spends two placeholders ([P-13], [P-19]) guarding
against in the main evaluation.

*Magnitude, recorded in advance:* at plausible p̂ ≈ 0.15–0.30 the correction moves
p₀ᵁᶜᴸ by less than 0.008 even at ICC_deck = 0.40. It is small where p̂ is large — but
it grows in relative terms as p̂ falls, and small p̂ is precisely the regime where the
LIVE exit is live. The correction is registered because of where it bites, not
because of its typical size.

## [P-22] Arm-2 tag block

**Value: 56 dimensions — `produces` (28) ⊕ `consumes` (28) indicator dims over the
realised event vocabulary V. Arm-2 struct width = 19 + 56 = 75.**

V, enumerated from `chain_detector.build_profiles` over the full detector corpus
(29,601 profiled cards) and identical to the vocabulary realised over the pilot's
own 4,461 index rows — so there are no dead columns under either definition:

> `ATTACKS` · `BECOMES_BLOCKED` · `BECOMES_TARGET` · `BLOCKS` · `CAST` ·
> `COMBAT_DAMAGE_DEALT` · `CYCLE` · `DAMAGE_DEALT` · `DAMAGE_TAKEN` · `DESTROY` ·
> `DIES` · `DISCARD` · `DRAW` · `ETB` · `EXPLOIT` · `LEAVES_BATTLEFIELD` ·
> `LEAVES_GRAVEYARD` · `LIFE_GAINED` · `LIFE_LOST` · `PUT_INTO_GRAVEYARD` ·
> `PUT_ONTO_BATTLEFIELD` · `SACRIFICE` · `SCRY` · `SURVEIL` · `TAPPED` ·
> `TAPPED_FOR_MANA` · `TOKEN_CREATED` · `UNTAPPED`

Ordering is `sorted(V)`, produces block first. Archived in `pilot_tagvocab.json`.

**The Profile's boolean and scalar fields are EXCLUDED** — `mana_out`, `mana_in`,
`untaps`, `needs_untap`, `persists`, `needs_fodder`, `counter_lock`,
`type_rewriter`, `batch`, `supplies`, `demands`. [P-3] registers arm 2 as "the
`chain_detector` Profile's emitted/consumed **event vocabulary** as indicator
dimensions", and that is read literally. Including them would widen the control arm
beyond what §1 froze.

**The question this raises is deferred, explicitly and in advance.** A reader may
fairly ask whether the control arm ought to carry *everything* the graph arm carries
except the pairing — otherwise part of any arm-3 advantage could be per-card
information arm 2 was denied rather than structure. That is a real design question,
it is **not answerable inside a registration whose scope is the feasibility
verdict**, and it belongs to **arm 3's own fresh registration**. It is written down
here, before any result exists, so that raising it later cannot be a response to an
outcome and settling it later cannot look results-driven.

**Detector coverage limit, disclosed with its direction.** The detector corpus
carries no MDFC/split names, no vanilla cards with empty oracle text, and no token
names. Of the 4,461 index rows, **231 have no profile** and take an all-zero tag
block; a front-face fallback was **measured** to recover **0** of them, so no
normalisation rule can close this and the next reader need not retry it. Within the
3,356 scored pool the split is:

| | count | is an empty block correct? |
|---|---|---|
| MDFC / split names | **102** (3.0% of pool) | **no — genuine feature loss** |
| vanilla lands, tokens | 47 | yes — they emit and consume nothing |

*Direction:* an empty tag block weakens arm 2, lowering p₀, lowering n_min, pointing
**LIVE-ward**. It is disclosed rather than absorbed. It is not repaired here because
repairing it means extending the detector corpus, which changes the artifact four
other gates were computed against.

---

## Attestation

1. Every value above was fixed **before** any scoring code ran and before any hit
   vector, recall figure or p₀ estimate existed. The only measurements consulted
   were structural: split sizes (3,664/916), pool size (3,356), join coverage
   (0 unresolved names, 301 missing feature rows), index size (4,461), tag
   vocabulary (28 events), and detector coverage (231/102/47). **None of these is a
   §2 prohibited input** — no lift value, no pooled lift, no caught/missed ratio, no
   certified-pair accrual count, and nothing derived from them.
2. [P-20]'s boundaries were computed from the *already-published* §3 ceiling
   (149/346) and the *already-registered* §2 constants. They are arithmetic on
   frozen numbers, not new measurements.
3. Directions are stated for all seven, taking "direction" as *which verdict the
   choice favours*:

   | | favours NEGATIVE | favours LIVE | removes the direction |
   |---|---|---|---|
   | [P-16] smallest of three pools | ● | | |
   | [P-17] backfill rather than drop | | | ● |
   | [P-18] generous item count | | ● | |
   | [P-19] estimator fixed in advance | | | ● |
   | [P-20] each exit judged by the bar disfavouring it | | | ● |
   | [P-21] clustering correction | ● | | |
   | [P-22] detector coverage limit (disclosed, not chosen) | | ● | |

   **The set does not point one way** — two each way, three neutralised. That is
   the property a reader should check for a pattern rather than take on trust, and
   it is why every entry carries its direction rather than only its rationale.
4. The parent's §4 remains **UNSIGNED**. This addendum does not sign it and does not
   discharge item 2; see the §2 repair for what item 2's object now is.
