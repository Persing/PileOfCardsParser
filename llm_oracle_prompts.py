"""
Every prompt the LLM oracle uses, defined exactly once.

WHY THIS IS ITS OWN MODULE
--------------------------
Phase 0 (llm_oracle_calibrate) measures the oracle against 148 clauses where
truth is known, and its verdict -- "this model is usable on these fields" --
is what licenses the corpus sweep. **That licence is only valid if the sweep
asks the identical question.** A prompt that drifts even slightly between the
gate and the sweep silently invalidates the gate, and nothing would fail
loudly: you would simply be trusting a number measured on a different
instrument.

So the schema prompt lives here and both consumers import it.

The enforcement is already structural: llm_oracle hashes the prompt TEXT into
the cache key, so an edited prompt cannot collide with generations made under
the old one -- both versions stay on disk, separately addressable, and
nothing silently mixes. PROMPT_VERSION is not part of that mechanism; it is a
human-readable stamp the reports print so a stale gate result cannot be
mistaken for a current one. Bump it when you edit prompt text, and re-run the
gate -- the licence does not carry over.

THREE PROMPTS, THREE JOBS
-------------------------
closed-set  -- the oracle names schema values. Comparable to the pipeline by
               construction, so it drives the disagreement queue.
splitting   -- the oracle proposes clause boundaries from RAW oracle text.
               The only check stage 1 has ever had beyond 31 gold cards.
open-vocab  -- the oracle is shown NO schema and describes what the clause
               does in its own words, citing a literal span. Whatever cannot
               be mapped back onto an existing tag is the vocabulary gap --
               the one question a closed-set prompt can never ask, because it
               can only ever return concepts we already invented.
"""
import clause_vocabulary as V

# v2 -> v3: fixed an output-SHAPE defect (the model nested `values`
# inside `tags`, which is why value-role F1 fell to 0.31) and pushed
# target_type / refers_to_prior recall, both P-high/R-low in v2.
# v1 -> v2: bare enums replaced with operational "when each tag applies"
# guidance lifted from clause_gold_v1's own _tag_vocabulary. v1 scored tag-key
# recall 0.40 largely because target_scope/restriction orthogonality was never
# stated, so the oracle collapsed ownership into the targeting enum.
PROMPT_VERSION = 'v3'


# ══════════════════════════════════════════════ 1. closed-set (Phases 0, 2)

def closed_system():
    """Derived from clause_vocabulary so oracle and pipeline cannot drift
    apart on what 'declared' means.

    The oracle is told the schema CONVENTIONS and, per-clause, the STRUCTURAL
    CONTEXT -- never the pipeline's answer for the clause in front of it.
    That line matters: type_classifier.py:109 decides STATIC vs ACTION from
    segment_kind and in_choice_mode, not from text (Boros Charm's "Permanents
    you control gain indestructible" is ACTION; Glorious Anthem's "Creatures
    you control get +1/+1" is STATIC, on near-identical wording). Withholding
    that convention would not make the oracle more independent, only
    uniformly wrong on the two largest type populations.
    """
    closed = '\n'.join(
        f"  {k}: {' | '.join(sorted(vs))}"
        for k, vs in sorted(V.CLOSED_TAG_ENUMS.items()))
    open_keys = sorted(V.KNOWN_TAG_KEYS - set(V.CLOSED_TAG_ENUMS))
    return f"""You annotate Magic: The Gathering oracle-text CLAUSES for a \
structural tagging schema. You are given ONE clause and its structural \
context. Return JSON only.

CLAUSE TYPES (choose exactly one):
  {' | '.join(sorted(V.VALID_TYPES))}

Rules for type:
- CHOICE: the clause IS a mode header ("Choose one --"); is_choice_header \
tells you.
- COST: a cost paid to activate or cast, e.g. the part left of a colon, or \
an alternative-cost line.
- TRIGGER: begins with a trigger cue (When/Whenever/At).
- CONDITION: begins with if / unless / as long as.
- REPLACEMENT: rules-correct, not grammar-correct. "would ... instead", and \
also templated forms with no "would" at all: "enters tapped", "enters with \
N counters".
- STATIC vs ACTION is STRUCTURAL, not grammatical. Identical wording can be \
either. STATIC only when the clause is the whole content of a top-level \
STATIC-kind segment (segment_kind=STATIC and in_choice_mode=false). \
Otherwise, inside a spell, a mode, or a triggered effect, the same wording \
is ACTION.
- "can't"/"cannot", or "only X can Y", is STATIC regardless of segment.

TAG KEYS with CLOSED value sets (use these exact values):
{closed}

WHEN EACH TAG APPLIES -- read carefully, most errors are here:

- target_scope: the TARGETING MECHANISM, and nothing else. Emit it on \
almost every clause that affects an object or player.
    SELF          = the source object itself ("this creature")
    TARGET        = the clause uses the word "target"
    ALL           = blanket/mass, nothing is chosen ("all creatures", \
"creatures you control")
    NONE          = one object selected WITHOUT targeting ("sacrifice a \
creature", "discard a card")
    EACH_OPPONENT / EACH_PLAYER = distributed over each such player
  target_scope NEVER encodes ownership. "Creatures you control get +1/+1" \
is target_scope=ALL, restriction=YOU -- not TARGET_PLAYER, not YOU_CONTROL.

- restriction: OWNERSHIP only, ORTHOGONAL to target_scope. Who controls or \
owns the affected object, or which player is acted on.
    YOU | OPPONENT | OPPONENTS | NOT_YOU | ALL_PLAYERS | DEFENDING_PLAYER \
| THAT_PLAYER | TARGET_PLAYER | TARGET_OPPONENT
  NOT_YOU ("another player") is broader than OPPONENT and they are not \
interchangeable.

- target_type: ALWAYS emit this when the clause affects any game object or \
player -- it is the single most commonly required tag. The type(s) affected, \
uppercase (CREATURE, PLAYER, PERMANENT, CARD, PLANESWALKER, ARTIFACT, LAND, \
TOKEN, ...). Use a LIST when ONE object genuinely has several simultaneous \
types ("artifact creature token" -> ["ARTIFACT","CREATURE","TOKEN"]). \
"target creature" -> CREATURE. "each opponent" -> PLAYER. "a card" -> CARD.

- zone: BATTLEFIELD | GRAVEYARD | HAND | LIBRARY | EXILE | COMMAND, when \
the clause names a zone.

- duration: UNTIL_EOT ("until end of turn") | UNTIL_YOUR_NEXT_TURN | \
PERMANENT.

- refers_to_prior: true whenever the clause contains ANY anaphoric cue \
pointing at something named earlier -- "it", "its", "them", "they", "those", \
"that card", "that player", "that creature", "the chosen ...". Do not skip \
this; a bare "it" is enough. Omit only when nothing in the clause refers \
back.

- distributive: true when the clause acts once per member of a referenced \
plural collection ("for each of those creatures").

- excludes: "SELF" when the clause says "another"; otherwise omit.

- event: TRIGGER clauses only. The triggering event, uppercase (ETB, DIES, \
ATTACKS, BLOCKS, DRAW, DISCARD, SACRIFICE, DAMAGE_DEALT, \
COMBAT_DAMAGE_DEALT, CAST, TAPPED, LIFE_GAINED, ...). Use a LIST for \
"Whenever X or Y".
- phase: TRIGGER clauses only, e.g. COMBAT, UPKEEP, END_STEP.
- whose_turn: TRIGGER clauses only. YOURS | EACH_OPPONENT | ANY.

- condition_kind: CONDITION clauses only. GAME_STATE (default) | \
PRIOR_ACTION_SUCCEEDED ("if you do").

- cost_components: COST clauses only. List of VERBATIM cost spans, copied \
exactly as written ("{{2}}", "{{T}}", "Sacrifice a creature").

- is_mana_ability: true only on an ACTION clause that adds mana.
- modality: MAY when the clause says "may"; MUST when it compels.
- chooser: who picks, when the clause says so ("of their choice").
- keyword: a named MTG keyword ability or keyword action, lowercase \
("flying", "crew", "investigate", "scry").
- restriction_kind: CANT | ONLY, on action-restriction clauses.
- during: activation timing restriction ("Activate only as a sorcery" -> \
SORCERY_SPEED).

Emit a tag when the clause supports it; omit it otherwise. Do not invent \
values outside the closed sets above.

VALUES are a SEPARATE TOP-LEVEL KEY, never a tag. Never put "values" or any \
number inside "tags". Each entry is \
{{"role": <lowercase role>, "kind": <{' | '.join(sorted(V.VALID_VALUE_KIND))}>, \
"value": <number or null>}}. Roles are text-derived: damage, count, \
power_delta, toughness_delta, life, counters, ... LITERAL for a written \
number, VAR for X, COUNT for "equal to the number of ...".

Use ONLY the tag keys named above. Do not invent new keys.

OUTPUT exactly this JSON shape and nothing else -- three top-level keys, \
"tags" holding only tag keys, "values" holding only value records:
{{"type": "ACTION", "tags": {{"target_scope": "TARGET", "target_type": \
"CREATURE", "duration": "UNTIL_EOT"}}, "values": [{{"role": "power_delta", \
"kind": "LITERAL", "value": 2}}]}}"""


def closed_user(rec):
    """`rec` needs: card, segment_kind, is_spell, in_choice_mode,
    is_choice_header, text."""
    ctx = [
        f"card_name: {rec['card']}",
        f"segment_kind: {rec['segment_kind']}",
        f"is_spell: {str(rec['is_spell']).lower()}",
        f"in_choice_mode: {str(rec['in_choice_mode']).lower()}",
        f"is_choice_header: {str(rec['is_choice_header']).lower()}",
    ]
    return "STRUCTURAL CONTEXT:\n" + '\n'.join(ctx) + \
           f"\n\nCLAUSE:\n{rec['text']}\n\nJSON:"


# ══════════════════════════════════════════════════ 2. splitting (Phase 1)

def split_system():
    """Stage 1 has never been checked at corpus scale -- macro F1 1.000 on 31
    gold cards is the entire existing evidence. This oracle is the first.

    It gets RAW oracle text and no structural context at all, because
    boundaries ARE the structural question. The card's own name must be
    masked by the caller before it arrives (clause_pipeline.process_card does
    the same, for the same reason: a card name parsed as game content is a
    documented bug class here).
    """
    return """You segment Magic: The Gathering oracle text into CLAUSES.

A clause is the smallest span carrying one complete game action, condition, \
cost, trigger, or static effect. Split on:
- sentence boundaries
- a trigger cue and the effect it introduces ("When X enters, do Y" -> \
"When X enters" + "do Y")
- sequential connectives that separate distinct actions (", then", "and" \
joining two full actions)
- an activation cost and its effect, either side of the colon
- a choice header and each of its modes

Do NOT split:
- a single action from its own qualifiers, durations, or target descriptions
- lists that are one action ("draw a card and gain 1 life" IS two actions; \
"target creature or planeswalker" is ONE target description)
- reminder text in parentheses (drop it entirely)

Each clause you emit must be a VERBATIM CONTIGUOUS SUBSTRING of the input, \
copied exactly, with no added or altered characters. Do not paraphrase, \
normalize punctuation, or expand abbreviations. Omit trailing periods.

OUTPUT exactly this JSON shape and nothing else:
{"clauses": ["<verbatim substring>", "<verbatim substring>"]}"""


def split_user(oracle_text):
    return f"ORACLE TEXT:\n{oracle_text}\n\nJSON:"


# ═══════════════════════════════════════════════ 3. open vocabulary (Ph. 4)

def open_system():
    """No schema. Deliberately.

    A closed-set prompt can only ever return concepts the schema already
    has, so it structurally cannot answer "what are we failing to represent?"
    This one asks the model to describe the clause in its own words and cite
    the literal span each observation comes from.

    The span requirement is what makes the output mechanically alignable
    later: A2 already guarantees pipeline spans are exact substrings of
    clause text, so overlap between an oracle span and a pipeline-tagged span
    is computable without any semantic matching. Concepts whose spans overlap
    nothing the pipeline tagged are the residue -- the candidate vocabulary
    gap.
    """
    return """You read ONE clause of Magic: The Gathering oracle text and \
list what it expresses, in your own words. There is no fixed vocabulary -- \
name whatever is actually there.

For each distinct thing the clause expresses, emit:
  "concept" : a SHORT lowercase label, 1-3 words, for the kind of thing it \
is (examples of the STYLE, not a list to choose from: "damage amount", \
"targets a creature", "until end of turn", "sacrifice cost", "counts \
graveyard cards", "player choice", "repeats each turn").
  "span"    : the EXACT contiguous substring of the clause that this concept \
comes from, copied verbatim.

Rules:
- The span must appear in the clause character-for-character. Do not \
paraphrase it.
- Prefer several small precise observations over one broad one.
- Include structural and timing aspects, not just effects.
- If something about the clause seems mechanically important but hard to \
name, still emit it with your best short label.

OUTPUT exactly this JSON shape and nothing else:
{"observations": [{"concept": "...", "span": "..."}]}"""


def open_user(text):
    return f"CLAUSE:\n{text}\n\nJSON:"
