"""The single access path for registered artifacts. THE LOADER IS THE VERIFIER.

`gates_registration_v1.md` §1 requires every script computing gate arithmetic
to LOAD the frozen population rather than re-derive it, and publishes a sha256
as the guard. For the whole life of that guard, **nothing checked it**: nine
scripts opened `gate_population_v1.json` directly and one -- written
2026-08-04, months later -- verified the digest. A published digest that
nothing checks is documentation, not a guard.

Verification as a separate virtue fails the way every separate virtue fails:
it is available at every call site and mandatory at none. So verification
moves INTO the access. There is one function per artifact, it refuses to
return data on mismatch, and gate-arithmetic scripts get the artifact only
through it. A caller cannot skip the check without conspicuously not using the
loader.

CANONICALIZATION, PUBLISHED WITH THE DIGEST BECAUSE A DIGEST WITHOUT ITS
CANONICAL FORM IS UNDER-SPECIFIED:

    sha256 over LF-normalised UTF-8 bytes.

The guard protects CONTENT, not bytes-on-disk. Line endings are semantically
null in these artifacts, and this repo runs `core.autocrlf=true`, so the
working copy is CRLF while every published digest is over the git blob (LF).
A naive raw-bytes verifier reports a mismatch on an intact artifact -- which
is not a harmless false alarm, because the indicated repair is to "fix" a file
that was never broken. The decorative period produced both failure modes at
once: a real corruption would have passed unnoticed, and the first verifier
written would have raised on a healthy file. Leaving the canonical form
unstated is what made the digest unverifiable in practice for its whole life.

TWO DIGEST FLAVOURS, deliberately distinguished:

- **file digests** -- over the artifact's canonical bytes. The population's
  `e05fed2f...` in the registration is one of these.
- **content digests** -- over a re-serialised payload
  (`json.dumps(..., sort_keys=True)`), as the prediction and unreachable
  artifacts embed. These are line-ending-immune already and say nothing about
  the surrounding file.

A file digest proves the artifact is the registered one. A content digest
proves an internal payload is self-consistent. They are not substitutes.

READ/WRITE SYMMETRY -- why this module also EMITS artifacts:

Making the loader the verifier closes the read side, but the sweep that
motivated it found decorative metadata created on the WRITE side: three
prediction artifacts published `population_sha256` that nothing read, and two
unreachable sets published self-digests that nothing checked. Fixing readers
one at a time cannot prevent the next writer from minting another.

So publication goes through here too. `publish_*` computes the digest with the
SAME function the loader verifies with, stamps the canonical form beside it,
and READS THE ARTIFACT BACK THROUGH THE LOADER before returning. A digest the
loader did not produce, or would not accept, cannot be written. Decorative
metadata stops being a thing a careful author avoids and becomes a thing the
module cannot emit.

The guard's own first catch is the fail-closed property demonstrating itself:
the first artifact it verified was its own constant, and a digest transcribed
one character short can never match anything -- so a defect that would have sat
decorative forever became a loud error on the first run instead.
"""
import hashlib
import json
import os

#: Published in `gates_registration_v1.md` §1.
POPULATION = 'gate_population_v1.json'
#: Transcribed on one line ON PURPOSE. Splitting it across two string literals
#: dropped a character on the first attempt, and the loader caught it on its
#: first run -- a 63-char digest that silently fails every artifact forever.
POPULATION_SHA256 = 'e05fed2f4b1cf9ef9fafcbd365fd7f52b19e24da25f1a32c913909e971f5968e'
POPULATION_N = 1050

CANONICALIZATION = 'sha256 over LF-normalised UTF-8 bytes'

_HERE = os.path.dirname(os.path.abspath(__file__))


class ArtifactMismatch(RuntimeError):
    """Raised instead of returning data. Never caught to 'carry on anyway'."""


def canonical_bytes(raw):
    """CRLF -> LF. The one normalisation every published digest assumes."""
    return raw.replace(b'\r\n', b'\n')


def file_digest(path):
    """sha256 over the artifact's canonical bytes."""
    with open(path, 'rb') as f:
        return hashlib.sha256(canonical_bytes(f.read())).hexdigest()


def _load_verified(name, expected):
    path = os.path.join(_HERE, name)
    with open(path, 'rb') as f:
        canon = canonical_bytes(f.read())
    got = hashlib.sha256(canon).hexdigest()
    if got != expected:
        raise ArtifactMismatch(
            f"{name} failed its registered digest.\n"
            f"  expected  {expected}\n"
            f"  got       {got}\n"
            f"  canonical form: {CANONICALIZATION}\n"
            f"This artifact is registered. Do not 'fix' the file and do not "
            f"re-derive the population from its recipe -- an artifact just is. "
            f"Establish which side is wrong before computing anything.")
    return json.loads(canon.decode('utf-8'))


def load_population():
    """The frozen 1,050-pair r-gate population. Verified, or nothing."""
    doc = _load_verified(POPULATION, POPULATION_SHA256)
    if doc.get('n') != POPULATION_N or len(doc.get('pairs', ())) != POPULATION_N:
        raise ArtifactMismatch(
            f"{POPULATION} passed its digest but carries "
            f"n={doc.get('n')} / {len(doc.get('pairs', ()))} pairs, "
            f"not {POPULATION_N}. Digest and schema disagree.")
    return doc


def population_pairs():
    """Convenience: the population as a list of (a, b) tuples."""
    return [tuple(p) for p in load_population()['pairs']]


def content_digest(payload):
    """The re-serialised-payload digest the derived artifacts embed."""
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True).encode()).hexdigest()


def load_derived(name, payload_key='pairs'):
    """A derived annotation (the unreachable sets) with its embedded digest.

    These publish a content digest over their own pair list. Nothing verified
    them either; `gate3c_step3_scoping.py`, `score_combat_vocab.py` and
    `watch_strong_strata.py` all consume them on trust.
    """
    path = os.path.join(_HERE, name)
    with open(path, 'rb') as f:
        doc = json.loads(canonical_bytes(f.read()).decode('utf-8'))
    if 'sha256' in doc and payload_key in doc:
        got = content_digest([list(p) for p in doc[payload_key]])
        if got != doc['sha256']:
            raise ArtifactMismatch(
                f"{name} failed its embedded content digest.\n"
                f"  embedded  {doc['sha256']}\n  recomputed {got}")
    return doc


def assert_population_matches(pred, name='prediction'):
    """Check a prediction artifact was registered against THIS population.

    Three prediction artifacts publish `population_sha256` and **no script has
    ever read it** -- a digest with zero readers anywhere in the program. This
    is the reader.
    """
    want = pred.get('population_sha256')
    if want and want != POPULATION_SHA256:
        raise ArtifactMismatch(
            f"{name} was registered against population {want[:16]}... but the "
            f"population on disk is {POPULATION_SHA256[:16]}.... Scoring it "
            f"would compare a prediction to a different world.")
    return True


def _write_lf(path, doc):
    """Write JSON with LF endings, matching the canonical form."""
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(doc, f, indent=2)
        f.write('\n')


def publish_derived(name, payload, predicate, payload_key='pairs', **extra):
    """Emit a derived artifact as (data, predicate, hash), then verify it.

    The digest is computed by `content_digest` -- the same function
    `load_derived` verifies with -- and the artifact is read back through the
    loader before this returns. A digest this module did not produce, or would
    not accept, cannot be written.
    """
    payload = [list(p) for p in payload]
    doc = dict(extra)
    doc.update({
        'n': len(payload),
        payload_key: payload,
        'sha256': content_digest(payload),
        'canonicalization': CANONICALIZATION,
        'predicate': predicate,
        'population_sha256': POPULATION_SHA256,
    })
    path = os.path.join(_HERE, name)
    _write_lf(path, doc)
    check = load_derived(name, payload_key)          # round-trip or raise
    if check['sha256'] != doc['sha256']:
        raise ArtifactMismatch(f"{name} did not survive its own round-trip")
    return doc['sha256']


def publish_frozen(name, doc):
    """Emit a file-digest artifact and return the digest to publish with it.

    For anything registered by FILE digest, as the population is. Returns the
    digest AND the canonical form together, because publishing one without the
    other is what left the population's guard unverifiable for its whole life.
    """
    path = os.path.join(_HERE, name)
    _write_lf(path, doc)
    digest = file_digest(path)
    got = _load_verified(name, digest)               # round-trip or raise
    if got != doc:
        raise ArtifactMismatch(f"{name} did not survive its own round-trip")
    return {'sha256': digest, 'canonicalization': CANONICALIZATION,
            'publish_as': f'sha256 `{digest}`\ncanonical form: '
                          f'{CANONICALIZATION}'}


def verify_all():
    """Sweep every registered artifact. Returns rows, raises on nothing."""
    rows = []
    try:
        load_population()
        rows.append((POPULATION, 'file', 'OK'))
    except (ArtifactMismatch, OSError) as e:
        rows.append((POPULATION, 'file', f'FAIL {e}'))
    for n, key in (('unreachable_prereq_v1.json', 'pairs'),
                   ('unreachable_body_v1.json', 'pairs'),
                   ('gate6_eligibility_v1.json', 'pairs'),
                   # Level 2 Part A. Its payload is claim rows rather than
                   # pairs, which is why the key travels with the name here.
                   ('level2_partA_verification_v1.json', 'claims'),
                   ('level2_icc_pair_v1.json', 'claims'),
                   ('level2_subsample_v1.json', 'claims'),
                   ('level2_replicates_v1.json', 'claims'),
                   ('level2_device_arm_v1.json', 'claims'),
                   ('level2_frontier_v1.json', 'claims'),
                   ('level2_a4_regime_v1.json', 'claims'),
                   # Amendment 12. Its payload is (src, dst, kind) triples --
                   # the one artifact here that is large enough to tempt a
                   # rebuild-instead-of-store, which is exactly why §1 forbids
                   # re-deriving from the recipe.
                   ('level2_arm3_adjacency_v1.json', 'edges'),
                   ('level2_arm3_lite_v1.json', 'claims'),
                   ('level2_arm3_estimation_v1.json', 'claims')):
        try:
            load_derived(n, key)
            rows.append((n, 'content', 'OK'))
        except (ArtifactMismatch, OSError) as e:
            rows.append((n, 'content', f'FAIL {e}'))
    for n, key in (('copy_fix_prediction_v1.json', 'predicted'),
                   ('clone_route_prediction_v1.json', 'predicted'),
                   ('damage_taken_prediction_v1.json', 'predicted'),
                   ('combat_vocab_prediction_v1.json', None)):
        path = os.path.join(_HERE, n)
        if not os.path.exists(path):
            # Not an oversight for the COPY fix: the artifact discipline was
            # invented in response to it, and reconstructing from its prose is
            # the operation that failed as A.5 #7 (got 72, registration said
            # 28). Graded and closed, not pending.
            note = ('ABSENT -- registered gap, see copy_fix_evidence_grade_v1.md'
                    if n.startswith('copy_fix') else 'ABSENT')
            rows.append((n, 'content', note))
            continue
        with open(path, 'rb') as f:
            doc = json.loads(canonical_bytes(f.read()).decode('utf-8'))
        if key and 'sha256' in doc and key in doc:
            got = content_digest(doc[key])
            rows.append((n, 'content', 'OK' if got == doc['sha256'] else 'FAIL'))
        elif 'predicted_A' in doc:
            got = content_digest({'A': doc['predicted_A'],
                                  'B': doc['predicted_B']})
            rows.append((n, 'content', 'OK' if got == doc['sha256'] else 'FAIL'))
        else:
            rows.append((n, 'content', 'NO DIGEST'))
        try:
            assert_population_matches(doc, n)
            if doc.get('population_sha256'):
                rows.append((n, 'population_ref', 'OK'))
        except ArtifactMismatch:
            rows.append((n, 'population_ref', 'FAIL'))
    return rows


if __name__ == '__main__':
    print(f"canonicalization: {CANONICALIZATION}\n")
    width = max(len(r[0]) for r in verify_all())
    for name, kind, status in verify_all():
        print(f"  {name:<{width}s}  {kind:<14s}  {status}")
