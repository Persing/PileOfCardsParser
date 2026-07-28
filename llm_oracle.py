"""
Tier D: a local-LLM oracle. The transport layer only -- no prompts, no
schema, no judgment. Those live in the callers.

WHY THIS EXISTS
---------------
Tiers A and B (validate_corpus_invariants, validate_corpus_metamorphic) are
deterministic and cover 100% of the corpus, but they only check STRUCTURE.
Tier A' (validate_corpus_crossoracle) gets real semantic signal for free by
disagreeing with parser.py -- but only at line-kind granularity, because
that is the only place the two systems align.

This adds a THIRD independent encoder over the same clauses. It is the only
oracle that can disagree about a tag VALUE, and the only one that can name a
concept the schema has no slot for. It is also the only one that is
stochastic and frequently wrong, which is why the callers cluster its
disagreements rather than reading them one at a time (see
validate_corpus_llmoracle.py's docstring for the base-rate argument).

THE CACHE IS THE POINT, NOT AN OPTIMIZATION
-------------------------------------------
A full corpus sweep is ~31k generations and runs for hours. Re-clustering
those results with a different threshold, a different EQUIVALENT table, or a
different grouping key is the work you actually want to iterate on, and it
must not cost another overnight run. So every response is appended to a
JSONL cache the moment it arrives, keyed by a hash over everything that can
change the output (model, system, prompt, AND the options -- seed included,
because the self-consistency pass deliberately varies it).

Consequences worth knowing:
  - A crashed or Ctrl-C'd run loses at most one in-flight generation.
  - Re-running the same sweep is free and idempotent.
  - Changing a prompt changes the key, so old records are neither reused nor
    destroyed -- both prompt versions stay on disk and stay comparable.

DETERMINISM. Closed-set runs use temperature 0 with a fixed seed so that
"the oracle changed its mind" can never be confused with "the pipeline
changed". Ollama honors both. The 3x self-consistency filter is the one
deliberate exception and varies `seed` explicitly.

A PARSE FAILURE IS DATA, NOT AN ERROR. When the model emits something that
isn't valid JSON, or valid JSON of the wrong shape, that is a finding about
the model (or the prompt) and it gets recorded with its raw text. Callers
report the parse-failure rate; a model with a high one fails the Phase 0
gold gate and is not used. Nothing here raises on bad model output.

Run (smoke test):
  python llm_oracle.py                       # one round-trip, prints timing
  python llm_oracle.py --model lfm2:24b
  python llm_oracle.py --bench 24            # measure real parallel throughput
"""
import hashlib
import json
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import requests

PARSER_DIR = os.path.dirname(os.path.abspath(__file__))
CACHE_PATH = os.path.join(PARSER_DIR, 'llm_oracle_cache.jsonl')

DEFAULT_MODEL = 'qwen2.5:14b-instruct'


def _resolve_host(raw=None):
    """OLLAMA_HOST is conventionally the SERVER's BIND address, not a client
    URL -- on this machine it is literally `0.0.0.0`. Handing that to
    requests raises MissingSchema, and 0.0.0.0 is not a routable destination
    anyway. Normalize: supply the scheme and port if absent, and translate
    the wildcard bind to loopback."""
    h = (raw if raw is not None else os.environ.get('OLLAMA_HOST') or '').strip()
    if not h:
        return 'http://127.0.0.1:11434'
    if '://' not in h:
        h = 'http://' + h
    scheme, rest = h.split('://', 1)
    rest = rest.rstrip('/')
    hostport, _, path = rest.partition('/')
    host, _, port = hostport.partition(':')
    if host in ('0.0.0.0', '::', '[::]', ''):
        host = '127.0.0.1'
    if not port:
        port = '11434'
    return f'{scheme}://{host}:{port}' + (f'/{path}' if path else '')


DEFAULT_HOST = _resolve_host()

# Ollama reloads a model from disk after it idles out -- measured at ~20s for
# a 9 GB model, which would dominate a sweep made of short generations. Hold
# it resident for the length of a run.
KEEP_ALIVE = '30m'

# Deliberately small: clauses are short, and a large num_ctx multiplies KV
# cache across every parallel slot. 4096 leaves room for 6-8 slots alongside
# a 14-15 GB model on a 24 GB card.
DEFAULT_NUM_CTX = 4096


def _key(model, system, prompt, options):
    """Hash over everything that can change the output. `options` is
    canonicalized with sort_keys so dict ordering can never split one logical
    request across two cache entries."""
    blob = json.dumps({
        'model': model,
        'system': system,
        'prompt': prompt,
        'options': options,
    }, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(blob.encode('utf-8')).hexdigest()


class Cache:
    """Append-only JSONL, loaded once into memory.

    Append-only rather than rewrite-on-save so that a killed run keeps
    everything it had already produced. Duplicate keys can legitimately occur
    (two processes, or an append after a partial read); last one wins, which
    matches 'the most recent generation for this exact request'.
    """

    def __init__(self, path=CACHE_PATH):
        self.path = path
        self.records = {}
        self._lock = threading.Lock()
        self._fh = None
        if os.path.exists(path):
            # utf-8 explicitly: this machine defaults to cp1252 and the corpus
            # contains U+2212 among others (see corpus_harness.load_corpus).
            with open(path, encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        rec = json.loads(line)
                    except json.JSONDecodeError:
                        continue  # a torn final line from a killed run
                    self.records[rec['key']] = rec

    def get(self, key):
        return self.records.get(key)

    def put(self, rec):
        with self._lock:
            self.records[rec['key']] = rec
            if self._fh is None:
                self._fh = open(self.path, 'a', encoding='utf-8')
            self._fh.write(json.dumps(rec, ensure_ascii=False) + '\n')
            self._fh.flush()  # survive a kill; these runs are long

    def close(self):
        with self._lock:
            if self._fh is not None:
                self._fh.close()
                self._fh = None

    def __len__(self):
        return len(self.records)


class Oracle:
    """One model + one cache. Callers build prompts; this just runs them."""

    def __init__(self, model=DEFAULT_MODEL, host=DEFAULT_HOST, cache=None,
                 num_ctx=DEFAULT_NUM_CTX, timeout=300):
        self.model = model
        self.host = host.rstrip('/')
        self.cache = cache if cache is not None else Cache()
        self.num_ctx = num_ctx
        self.timeout = timeout
        self.stats = {'hit': 0, 'miss': 0, 'error': 0, 'parse_fail': 0}
        self._stats_lock = threading.Lock()

    # ───────────────────────────────────────────────────────────── one call

    def _options(self, temperature, seed, num_predict):
        return {
            'temperature': temperature,
            'seed': seed,
            'num_predict': num_predict,
            'num_ctx': self.num_ctx,
        }

    def generate(self, prompt, system=None, temperature=0.0, seed=1,
                 num_predict=1024, want_json=True, retries=3):
        """Returns the cache record: a dict with `raw`, `parsed` (None on a
        parse failure), `error`, and timing. Never raises on model output."""
        options = self._options(temperature, seed, num_predict)
        key = _key(self.model, system, prompt, options)

        hit = self.cache.get(key)
        if hit is not None:
            with self._stats_lock:
                self.stats['hit'] += 1
            return hit

        body = {
            'model': self.model,
            'prompt': prompt,
            'stream': False,
            'options': options,
            'keep_alive': KEEP_ALIVE,
        }
        if system:
            body['system'] = system
        if want_json:
            body['format'] = 'json'

        raw, err, elapsed_ms, eval_count = None, None, None, None
        for attempt in range(retries):
            t0 = time.time()
            try:
                resp = requests.post(f'{self.host}/api/generate', json=body,
                                     timeout=self.timeout)
                resp.raise_for_status()
                data = resp.json()
                raw = data.get('response', '')
                eval_count = data.get('eval_count')
                elapsed_ms = int((time.time() - t0) * 1000)
                err = None
                break
            except Exception as exc:                      # transport, not model
                err = f'{type(exc).__name__}: {exc}'
                elapsed_ms = int((time.time() - t0) * 1000)
                if attempt < retries - 1:
                    time.sleep(2 ** attempt)

        parsed = None
        if raw is not None:
            try:
                parsed = json.loads(raw)
            except json.JSONDecodeError:
                parsed = None                              # a finding, not a crash

        rec = {
            'key': key,
            'model': self.model,
            # The system prompt is ~5 KB and IDENTICAL across every record in
            # a sweep; storing it verbatim made the cache ~10x larger than
            # the data in it (155 MB projected at 31k records). The full text
            # is already hashed into `key`, so a digest is enough to tell two
            # prompt versions apart, which is all anything here needs.
            'system_sha': hashlib.sha256(
                (system or '').encode('utf-8')).hexdigest()[:16],
            'prompt': prompt,
            'options': options,
            'raw': raw,
            'parsed': parsed,
            'error': err,
            'elapsed_ms': elapsed_ms,
            'eval_count': eval_count,
        }
        # NEVER cache a transport failure. A cached error is permanently
        # sticky -- a re-run serves it instead of retrying, so one transient
        # ollama hiccup would poison those clauses for the life of the cache
        # and silently shrink the sweep. (Found the hard way: an OLLAMA_HOST
        # misparse got cached and survived the fix.) A PARSE failure is the
        # opposite case and IS cached: it is deterministic model output at
        # temperature 0, i.e. a real finding about the model.
        if err is None:
            self.cache.put(rec)

        with self._stats_lock:
            if err:
                self.stats['error'] += 1
            else:
                self.stats['miss'] += 1
                if parsed is None:
                    self.stats['parse_fail'] += 1
        return rec

    # ──────────────────────────────────────────────────────── many, parallel

    def generate_many(self, requests_, workers=6, label='oracle', progress=True):
        """`requests_` is a list of kwargs dicts for generate(). Returns
        records in the SAME ORDER as the input -- callers zip them back
        against their own items, so order is load-bearing.

        Cached items are served without occupying a worker slot, so a resumed
        run rips through completed work and only pays for what is genuinely
        new.
        """
        n = len(requests_)
        results = [None] * n
        todo = []
        for i, kw in enumerate(requests_):
            options = self._options(kw.get('temperature', 0.0),
                                    kw.get('seed', 1),
                                    kw.get('num_predict', 1024))
            k = _key(self.model, kw.get('system'), kw['prompt'], options)
            hit = self.cache.get(k)
            if hit is not None:
                results[i] = hit
                with self._stats_lock:
                    self.stats['hit'] += 1
            else:
                todo.append((i, kw))

        if progress:
            print(f"[{label}] {n:,} requests: {n - len(todo):,} cached, "
                  f"{len(todo):,} to generate", flush=True)
        if not todo:
            return results

        t0 = time.time()
        done = [0]
        done_lock = threading.Lock()

        def run(item):
            i, kw = item
            rec = self.generate(**kw)
            results[i] = rec
            with done_lock:
                done[0] += 1
                d = done[0]
            if progress and (d % 25 == 0 or d == len(todo)):
                el = time.time() - t0
                rate = d / el if el > 0 else 0
                eta = (len(todo) - d) / rate if rate > 0 else 0
                print(f"  [{label}] {d:,}/{len(todo):,}  "
                      f"{rate:.2f}/s  eta {eta / 60:.1f}m", flush=True)

        with ThreadPoolExecutor(max_workers=workers) as pool:
            list(pool.map(run, todo))

        if progress:
            el = time.time() - t0
            print(f"[{label}] done in {el / 60:.1f}m  "
                  f"parse_fail={self.stats['parse_fail']:,} "
                  f"error={self.stats['error']:,}", flush=True)
        return results


# ───────────────────────────────────────────────────────────── smoke / bench

def _bench(oracle, n, workers, target_tokens=300):
    """Real parallel throughput at a REALISTIC output length.

    A bench made of 7-token replies measures per-request overhead, not
    generation speed, and extrapolating a 300-token workload from it is off
    by an order of magnitude in the pessimistic direction. So force the model
    to emit roughly the length the real sweep will, and report gen/s at that
    length -- which is the only number that extrapolates.

    Prompts vary by index so the cache cannot serve them and inflate the
    result.
    """
    reqs = [{'prompt': f'Emit a JSON object with key "items" whose value is a '
                       f'list of 30 objects, each {{"i": <int>, "tag": '
                       f'"<a short lowercase word>"}}. Start at i={i}. '
                       f'Output only the JSON.',
             'num_predict': target_tokens * 2, 'seed': i}
            for i in range(n)]
    t0 = time.time()
    recs = oracle.generate_many(reqs, workers=workers, label='bench')
    el = time.time() - t0
    toks = sum(r.get('eval_count') or 0 for r in recs)
    ok = sum(1 for r in recs if r['parsed'] is not None)
    gen_s = n / el
    print(f"\n{n} generations, {workers} workers, {el:.1f}s")
    print(f"  {gen_s:.2f} gen/s   {toks / el:.0f} tok/s aggregate   "
          f"mean {toks / max(n, 1):.0f} tok/gen")
    print(f"  parsed ok: {ok}/{n}")
    print(f"  -> 30,984-unit sweep: {30984 / max(gen_s, 1e-9) / 3600:.1f}h")
    print(f"  -> 3,000-unit sample: {3000 / max(gen_s, 1e-9) / 60:.0f}m")


def main(argv):
    model = DEFAULT_MODEL
    bench_n = 0
    workers = 6
    for i, a in enumerate(argv):
        if a == '--model':
            model = argv[i + 1]
        elif a == '--bench':
            bench_n = int(argv[i + 1])
        elif a == '--workers':
            workers = int(argv[i + 1])

    oracle = Oracle(model=model)
    print(f"model={model}  host={oracle.host}  cache={len(oracle.cache):,} records")

    if bench_n:
        _bench(oracle, bench_n, workers)
    else:
        t0 = time.time()
        rec = oracle.generate(
            prompt='Reply with only this JSON object: {"ok": true, "n": 7}',
            num_predict=64)
        print(f"  elapsed {time.time() - t0:.1f}s  "
              f"eval_count={rec['eval_count']}  error={rec['error']}")
        print(f"  raw:    {rec['raw']!r}")
        print(f"  parsed: {rec['parsed']!r}")
    oracle.cache.close()
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
