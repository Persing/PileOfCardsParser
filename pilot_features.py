"""ARM-2 PILOT -- the feature bridge. Builds text_emb and struct for the index.

Arm 1 is the 19-D struct block of MagicSpike/features.py:6-22 concatenated to
the 384-D text embedding. Arm 2 is arm 1 PLUS the [P-22] tag block -- 56
indicator dims over the detector's produces/consumes vocabulary. That is the
whole difference, and it is a WIDER STRUCT MATRIX, not an architecture change:
Recommender.__init__ reads d_struct from struct.shape[1] (model.py:80). Section
2 note 6 called arm 2 a multi-week build on the premise that it was structural;
it is not.

MAGICSPIKE IS NEVER MODIFIED. It is a byte-identical copy of a Downloads
project that other work may depend on. This module imports from it and writes
only into the worktree.

THE IDENTITY JOIN, and why it is done twice. This project has committed the
population/identity error class six times, so the join is measured rather than
assumed:

  name -> oracle_id      lossless, 0 of 4,461 index rows unresolved
  oracle_id -> row       3,690 of 4,461
  name -> row            4,006 of 4,461, a STRICT SUPERSET
  the two disagree on    0 rows where both resolve

The 316 name-only rows are cards whose oracle_id in MagicSpike's
card_features.parquet differs from the current Scryfall dump's -- an older dump,
not a mismatch of identity. Because the two joins never contradict each other
where both resolve, oracle_id is used as the primary key and name as a fallback,
and the zero-disagreement invariant is ASSERTED at run time rather than trusted.

Run:  python pilot_features.py
"""
import gzip
import json
import os
import sys

import numpy as np

from gate1_deck_density import ORACLE
from gate2_edge_lift import load_identity
from pilot_harness import load_split_full, build_pool, build_index

MS = os.path.abspath(os.path.join(os.path.dirname(ORACLE), '..'))
ARTIFACTS = os.path.join(MS, 'artifacts')
if MS not in sys.path:
    sys.path.insert(0, MS)

D_TEXT = 384
D_STRUCT_B = 19
MAX_SEQ_LEN = 256                    # artifacts/embedding_model/sentence_bert_config.json

#: [P-3]/features.py:24-26. No popularity proxy may enter ANY arm. These are the
#: columns that carry one; touching them is the contamination the rule forbids.
FORBIDDEN_COLUMNS = ('popularity', 'edhrec_rank', 'salt_score')

OUT_STRUCT = 'pilot_struct_arm2.npy'
OUT_TEXT = 'pilot_text_emb.npy'
OUT_MANIFEST = 'pilot_features_v1.json'


def card_text(type_line, oracle_text):
    """src/analysis/embeddings.py:17 -- type line + oracle text, NO card name."""
    parts = [p for p in [str(type_line or ''), str(oracle_text or '')] if p]
    return ' [SEP] '.join(parts)


def load_oracle_rows():
    """name -> the Scryfall record, front-face aliased, for the backfill."""
    out = {}
    with gzip.open(ORACLE, 'rt', encoding='utf-8') as f:
        for line in f:
            c = json.loads(line)
            n = c.get('name')
            if not n:
                continue
            out.setdefault(n, c)
            if '//' in n:
                out.setdefault(n.split('//')[0].strip(), c)
    return out


def scryfall_to_row(c):
    """A struct_vec-shaped dict from a Scryfall record.

    struct_vec reads only via row.get(), so a plain dict works. For split/MDFC
    records the top-level power/toughness/loyalty/oracle_text are absent and the
    faces carry them; face 0 is used for P/T/loyalty and the faces' oracle_text
    is joined. This reconstruction is DISCLOSED rather than silent -- it is the
    one place the backfill is not literally what features.py would have read.
    """
    faces = c.get('card_faces') or []
    f0 = faces[0] if faces else {}
    otext = c.get('oracle_text')
    if not otext and faces:
        otext = '\n'.join(str(f.get('oracle_text') or '') for f in faces).strip()
    return {
        'cmc': c.get('cmc'),
        'color_identity': c.get('color_identity') or [],
        'type_line': c.get('type_line') or f0.get('type_line') or '',
        'power': c.get('power', f0.get('power')),
        'toughness': c.get('toughness', f0.get('toughness')),
        'loyalty': c.get('loyalty', f0.get('loyalty')),
        'oracle_text': otext or '',
    }


def encode_texts(texts, batch=64):
    """Re-implementation of the saved SentenceTransformer: mean-pool + L2 norm.

    modules.json declares Transformer -> Pooling(mean) -> Normalize, so this is
    the whole model. It is re-implemented rather than imported because the
    installed sentence-transformers is incompatible with transformers 5.2.0, and
    downgrading a shared interpreter to serve one backfill step would reach
    outside this project.

    It is VERIFIED, not assumed: verify_encoder() below re-encodes cards that
    already have rows and requires agreement with the stored table.

    The torchvision stub is a workaround for a PRE-EXISTING environment fault,
    not something this build introduced: the interpreter carries torchvision
    0.23.0 against torch 2.6.0, so `import torchvision` raises
    "operator torchvision::nms does not exist". transformers imports it lazily
    for vision models it does not need here. Stubbing the module makes that
    import fail cleanly as an ImportError, which transformers already handles.
    Repairing the shared interpreter would reach outside this project.
    """
    import torch
    os.environ.setdefault('HF_HUB_DISABLE_PROGRESS_BARS', '1')
    os.environ.setdefault('TRANSFORMERS_VERBOSITY', 'error')
    sys.modules.setdefault('torchvision', None)
    from transformers import AutoTokenizer, AutoModel

    path = os.path.join(ARTIFACTS, 'embedding_model')
    tok = AutoTokenizer.from_pretrained(path)
    mdl = AutoModel.from_pretrained(path)
    mdl.eval()
    out = []
    with torch.no_grad():
        for i in range(0, len(texts), batch):
            enc = tok(texts[i:i + batch], padding=True, truncation=True,
                      max_length=MAX_SEQ_LEN, return_tensors='pt')
            hidden = mdl(**enc).last_hidden_state          # (B, L, 384)
            mask = enc['attention_mask'].unsqueeze(-1).float()
            summed = (hidden * mask).sum(1)
            counts = mask.sum(1).clamp(min=1e-9)
            emb = torch.nn.functional.normalize(summed / counts, dim=-1)
            out.append(emb.cpu().numpy().astype(np.float32))
    return np.concatenate(out, axis=0) if out else np.zeros((0, D_TEXT), np.float32)


def verify_encoder(cf, text_emb_table, oracle_rows, n=24, tol=2e-4):
    """Re-encode cards that ALREADY have rows; require the stored vector back."""
    probes = []
    for name, idx in zip(cf['name'], cf['card_index'].astype(int)):
        c = oracle_rows.get(name)
        if c is None:
            continue
        r = scryfall_to_row(c)
        if not r['type_line'] and not r['oracle_text']:
            continue
        probes.append((name, int(idx), card_text(r['type_line'], r['oracle_text'])))
        if len(probes) >= n:
            break
    got = encode_texts([t for _n, _i, t in probes])
    want = np.stack([text_emb_table[i] for _n, i, _t in probes])
    cos = np.sum(got * want, axis=1) / (np.linalg.norm(got, axis=1) *
                                        np.linalg.norm(want, axis=1) + 1e-12)
    worst = float(np.min(cos))
    print(f'  encoder check: {len(probes)} known cards, '
          f'min cosine {worst:.6f}, mean {float(np.mean(cos)):.6f}')
    return worst, 1.0 - worst <= tol, [p[0] for p, c in zip(probes, cos) if c < 1 - tol]


def build_tag_block(index):
    """[P-22]: produces (28) + consumes (28) indicators over sorted(V)."""
    import corpus_harness as H
    import chain_detector as CD
    meta = json.load(open('pilot_tagvocab.json', encoding='utf-8'))
    V = list(meta['v_corpus'])
    assert len(V) == 28 and meta['tag_dims'] == 2 * len(V), 'tag vocab drifted'
    vpos = {e: i for i, e in enumerate(V)}
    profiles = CD.build_profiles(list(H.cards_with_oracle()))
    block = np.zeros((len(index), 2 * len(V)), dtype=np.float32)
    n_profiled = 0
    for r, name in enumerate(index):
        p = profiles.get(name)
        if p is None:
            continue                                  # disclosed all-zero block
        n_profiled += 1
        for e in (p.produces or ()):
            if e in vpos:
                block[r, vpos[e]] = 1.0
        for e in (p.consumes or ()):
            if e in vpos:
                block[r, len(V) + vpos[e]] = 1.0
    return block, V, n_profiled


def main(argv):
    import pandas as pd

    ident = load_identity()
    train, hold = load_split_full()
    pool = build_pool(train)
    index, _row = build_index(pool, train + hold, ident)
    n_pool, n_index = len(pool), len(index)
    print(f'index: {n_index:,} rows ({n_pool:,} candidates + '
          f'{n_index-n_pool:,} commanders)')

    cf = pd.read_parquet(os.path.join(ARTIFACTS, 'card_features.parquet'))
    text_tab = np.load(os.path.join(ARTIFACTS, 'card_features_text_emb.npy'))
    struct_tab = np.load(os.path.join(ARTIFACTS, 'card_features_struct_b.npy'))
    assert text_tab.shape == (len(cf), D_TEXT), text_tab.shape
    assert struct_tab.shape == (len(cf), D_STRUCT_B), struct_tab.shape

    oracle_rows = load_oracle_rows()
    n2o = {}
    for name, c in oracle_rows.items():
        n2o[name] = c.get('oracle_id')
    oid2idx = dict(zip(cf['oracle_id'], cf['card_index'].astype(int)))
    name2idx = dict(zip(cf['name'], cf['card_index'].astype(int)))

    # ── the join, with the zero-disagreement invariant asserted ──────────────
    src = {}
    by_oid = by_name = 0
    for name in index:
        a = oid2idx.get(n2o.get(name))
        b = name2idx.get(name)
        if a is not None and b is not None:
            assert a == b, f'identity join disagrees on {name!r}: {a} vs {b}'
        if a is not None:
            src[name] = a
            by_oid += 1
        elif b is not None:
            src[name] = b
            by_name += 1
    missing = [n for n in index if n not in src]
    pool_missing = [n for n in pool if n not in src]
    print(f'join: {by_oid:,} by oracle_id + {by_name:,} by name fallback '
          f'= {len(src):,}; {len(missing):,} need backfill '
          f'({len(pool_missing):,} of them in the scored pool)')

    # ── [P-17] backfill ──────────────────────────────────────────────────────
    print('verifying the re-implemented encoder against stored rows ...', flush=True)
    worst, ok, bad = verify_encoder(cf, text_tab, oracle_rows)
    if not ok:
        print(f'  ENCODER MISMATCH on {bad[:5]} -- refusing to backfill')
        return 2
    print('  encoder reproduces the stored table')

    text = np.zeros((n_index, D_TEXT), dtype=np.float32)
    struct19 = np.zeros((n_index, D_STRUCT_B), dtype=np.float32)
    for r, name in enumerate(index):
        i = src.get(name)
        if i is not None:
            text[r] = text_tab[i]
            struct19[r] = struct_tab[i]

    pos = {n: i for i, n in enumerate(index)}
    if missing:
        from features import struct_vec
        texts, rows_idx, no_oracle_record = [], [], []
        for name in missing:
            c = oracle_rows.get(name)
            if c is None:
                no_oracle_record.append(name)
                continue
            row = scryfall_to_row(c)
            struct19[pos[name]] = struct_vec(row, None, model='B')
            texts.append(card_text(row['type_line'], row['oracle_text']))
            rows_idx.append(pos[name])
        print(f'backfilling {len(rows_idx):,} rows '
              f'({len(no_oracle_record):,} had no Scryfall record)', flush=True)
        if rows_idx:
            emb = encode_texts(texts)
            for r, v in zip(rows_idx, emb):
                text[r] = v

    # ── [P-22] tag block ─────────────────────────────────────────────────────
    print('building the [P-22] tag block ...', flush=True)
    tags, V, n_profiled = build_tag_block(index)
    print(f'  {n_profiled:,} of {n_index:,} rows profiled; '
          f'{n_index-n_profiled:,} take an all-zero block (disclosed)')

    struct_arm2 = np.concatenate([struct19, tags], axis=1)
    assert struct_arm2.shape == (n_index, D_STRUCT_B + 2 * len(V)), struct_arm2.shape

    # ── contamination assertion, [P-3] / features.py:24-26 ───────────────────
    # Structural, not a name check: the arm-2 struct is built from exactly two
    # sources -- card_features_struct_b.npy (the registered 19-D block) and the
    # tag block. Neither reads any FORBIDDEN_COLUMNS. Assert the popularity
    # columns were never even loaded into a matrix of this shape.
    worst_r = {}
    for col in FORBIDDEN_COLUMNS:
        assert col in cf.columns, f'expected {col} to exist so we can prove it is unused'
        v = cf[col].to_numpy()
        sample = np.array([v[src[n]] if n in src else np.nan for n in index],
                          dtype=np.float64)
        m = ~np.isnan(sample)
        if m.sum() <= 10 or np.std(sample[m]) == 0:
            worst_r[col] = None
            continue
        s = sample[m]
        hi = 0.0
        for j in range(struct_arm2.shape[1]):
            cv = struct_arm2[m, j]
            if cv.std() == 0:
                continue
            hi = max(hi, abs(float(np.corrcoef(cv, s)[0, 1])))
        assert hi < 0.999, (f'contamination: a struct column reproduces {col} '
                            f'(|r| = {hi:.4f})')
        worst_r[col] = hi
    print('contamination check: max |r| against a popularity proxy -- ' +
          ', '.join(f'{k} {("n/a" if r is None else f"{r:.3f}")}'
                    for k, r in worst_r.items()))

    np.save(OUT_STRUCT, struct_arm2)
    np.save(OUT_TEXT, text)
    manifest = {
        'n_index': n_index, 'n_pool': n_pool,
        'd_text': D_TEXT, 'd_struct_arm1': D_STRUCT_B,
        'd_tags': 2 * len(V), 'd_struct_arm2': int(struct_arm2.shape[1]),
        'join_by_oracle_id': by_oid, 'join_by_name_fallback': by_name,
        'join_disagreements': 0,
        'backfilled': len(missing), 'backfilled_in_pool': len(pool_missing),
        'rows_profiled': n_profiled,
        'rows_all_zero_tags': n_index - n_profiled,
        'encoder_min_cosine_vs_stored': worst,
        'event_vocabulary': V,
    }
    with open(OUT_MANIFEST, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(manifest, f, indent=1, sort_keys=True)
        f.write('\n')
    print(f'wrote {OUT_STRUCT} {struct_arm2.shape}, {OUT_TEXT} {text.shape}, '
          f'{OUT_MANIFEST}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
