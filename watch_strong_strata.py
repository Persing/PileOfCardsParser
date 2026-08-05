"""THE REGISTERED FALSIFIER for the stratum-gate's presumptive void (§A.15).

The void rests on a projection: no named strong stratum can reach 158 certified
pairs, because the strong strata cap at ~45. That projection uses LANDING
ESTIMATES, which are not bounds -- a recovered pair can carry an edge in a
stratum its Spellbook `produces` never names. So the void is PRESUMPTIVE.

A presumption that is never tested is a hedge. This makes it a test.

  REGISTERED FALSIFIER. Each remaining recovery batch reports actual
  strong-stratum certified accrual. The presumption is OVERTURNED if the
  observed cross-stratum accrual rate, extrapolated over the remaining
  reachable misses, could bring any named strong stratum within reach of 158.

"Could" is read with an upper confidence bound rather than a point estimate,
because the interesting case is precisely d = 0, where a point estimate would
declare the presumption unfalsifiable by construction. With zero events in n
trials the rule of three gives a 95% upper bound of 3/n; that bound is what is
extrapolated. So a run of zeros does not prove safety -- it *narrows* the band,
and the script prints the band rather than a verdict dressed as certainty.

WHY THIS ALSO PROTECTS THE RULING FROM ITS AUTHOR. The void was declared by the
party holding every result, and it benefits that party (a fail would have fed
the retirement table). A registered, mechanical falsifier that runs on every
subsequent batch is what separates "ruled void on the evidence" from "ruled
void because it was convenient." It cuts the other way too, and that must stay
explicit: **a void gate supplies neither the fail nor a pass.** If the
presumption is overturned, the gate does not thereby PASS -- it returns to
being live and unsatisfied. Nothing here can ever be read as "would have passed
under a fairer bar."

PRIOR ALREADY IN HAND, cited not assumed. Between task 4's frozen baseline
(325 caught) and this evaluation (437 caught), 112 pairs were recovered across
four coverage steps. `event/LIFE_GAINED` went 14 -> 14: zero accrual over 112
recoveries. The monitoring has effectively already run once, and it is
consistent with the COPY fix's identity-level calibration -- recoveries land
where `produces` says they land.

Run:  python watch_strong_strata.py        (writes the baseline on first run)
"""
import json
import math
import os
import sys

import corpus_harness as H
import chain_detector as CD
from gate4_stratum_lift import NAMED_STRATA, strata_of

import gate_artifacts as GA

#: Loaded ONLY via GA.load_population(); the loader is the verifier.
POP = 'gate_population_v1.json'
WATCH = 'strong_stratum_watch_v1.json'
COVER_NEEDED = 158                  # registration §2, 15% of 1,050

#: Named strata whose stratified lift cleared 1.5 at the §A.15 evaluation.
#: Frozen here: the falsifier asks whether a STRONG stratum can reach coverage,
#: so the strong set is fixed at ruling time and not re-derived per run.
STRONG = {
    'event/LIFE_GAINED': 2.932,
    'event/DISCARD': 2.414,
    'event/LIFE_LOST': 1.857,
    'event/SACRIFICE': 1.510,
}

#: The already-observed batch, from §A.10's frozen baseline to §A.15's ruling.
PRIOR = {'recovered': 112, 'accrual': {'event/LIFE_GAINED': 0},
         'source': 'task 4 (325 caught, LIFE_GAINED 14 certified) -> A.15 '
                   'evaluation (437 caught, LIFE_GAINED 14 certified)'}


def upper_rate(d, n):
    """95% upper bound on accrual per recovered pair, or None if untested.

    THREE OUTCOMES, NOT TWO -- and the first run is why. With n = 0 the rule of
    three gives an infinite bound, so a two-state falsifier reports OVERTURNED
    on a stratum about which nothing has been observed. That is not evidence
    against the presumption; it is the absence of evidence either way, and
    printing it as a refutation would manufacture a result out of an empty
    sample. `None` means UNTESTED and resolves on the first real batch.

    (Noted because the misfire ran ADVERSE to the ruling this script exists to
    monitor -- it would have overturned the author's own convenient finding on
    no data. Errors in that direction are the cheap ones; the fix is still to
    say untested rather than to let a helpful-looking false alarm stand.)
    """
    if n <= 0:
        return None
    if d == 0:
        return 3.0 / n
    return (d + 1.96 * math.sqrt(d)) / n


def measure():
    profiles = CD.build_profiles(list(H.cards_with_oracle()))
    pairs = GA.population_pairs()
    bad = set()
    for f in ('unreachable_prereq_v1.json', 'unreachable_body_v1.json'):
        try:
            bad |= {tuple(p) for p in json.load(open(f, encoding='utf-8'))['pairs']}
        except FileNotFoundError:
            pass
    counts = {s: 0 for s in STRONG}
    caught = set()
    for p in pairs:
        edges = CD.detect([profiles[p[0]], profiles[p[1]]])['edges']
        if not edges:
            continue
        caught.add(p)
        for s in strata_of(edges)[0]:
            if s in counts:
                counts[s] += 1
    reachable = len(pairs) - len(caught) - len(bad - caught)
    return len(caught), counts, reachable


def main(argv):
    assert set(STRONG) <= NAMED_STRATA, 'a strong stratum must be NAMED'
    print("profiling corpus once ...")
    caught, counts, reachable = measure()
    print(f"caught {caught:,}   reachable misses remaining {reachable:,}")

    if not os.path.exists(WATCH):
        json.dump({'note': 'Baseline for the §A.15 registered falsifier. '
                           'Do not edit; later runs diff against it.',
                   'cover_needed': COVER_NEEDED, 'strong': STRONG,
                   'prior': PRIOR, 'caught': caught, 'counts': counts,
                   'reachable': reachable},
                  open(WATCH, 'w', encoding='utf-8'), indent=1)
        print(f"\nbaseline written -> {WATCH}")
        base = {'caught': caught, 'counts': counts}
    else:
        base = json.load(open(WATCH, encoding='utf-8'))
        print(f"baseline {WATCH}: caught {base['caught']:,}")

    n = caught - base['caught']
    print(f"\n{'='*82}\nREGISTERED FALSIFIER -- strong-stratum accrual\n{'='*82}")
    print(f"  recoveries since baseline: {n:,}")
    print(f"\n  {'strong stratum':<24}{'lift':>7}{'was':>6}{'now':>6}{'+':>4}"
          f"{'rate95':>9}{'projected':>11}")
    overturned, untested = [], []
    for s, lift in sorted(STRONG.items(), key=lambda kv: -kv[1]):
        was, now = base['counts'].get(s, 0), counts[s]
        d = now - was
        # Fold in the already-observed prior batch where one exists. Only
        # LIFE_GAINED has one: §A.10 records its certified count at task 4, and
        # the other three strata's task-4 counts were never published, so they
        # genuinely carry no history. Inventing one would be worse than UNTESTED.
        pn = n + (PRIOR['recovered'] if s in PRIOR['accrual'] else 0)
        pd = d + PRIOR['accrual'].get(s, 0)
        r = upper_rate(pd, pn)
        if r is None:
            untested.append(s)
            print(f"  {s:<24}{lift:>7.3f}{was:>6}{now:>6}{d:>+4}"
                  f"{'--':>9}{'UNTESTED':>11}")
            continue
        proj = now + r * reachable
        flag = ''
        if proj >= COVER_NEEDED:
            overturned.append(s)
            flag = '  <-- OVERTURNS'
        print(f"  {s:<24}{lift:>7.3f}{was:>6}{now:>6}{d:>+4}"
              f"{r:>9.4f}{proj:>11.1f}{flag}")
    print(f"\n  projected = now + (95% upper accrual rate) x "
          f"{reachable:,} remaining reachable misses")
    print(f"  needed for the stratum-gate's coverage arm: {COVER_NEEDED}")
    if overturned:
        print(f"\n  PRESUMPTION OVERTURNED for: {', '.join(overturned)}")
        print(f"  The stratum-gate returns to LIVE AND UNSATISFIED. It does NOT")
        print(f"  thereby pass -- a void gate supplies neither the fail nor a")
        print(f"  pass, and neither does a revived one until it is met.")
    elif untested and not any(s not in untested for s in STRONG):
        print(f"\n  UNTESTED across every strong stratum -- no recoveries since")
        print(f"  baseline. The falsifier is armed, not answered.")
    else:
        tested = [s for s in STRONG if s not in untested]
        print(f"\n  PRESUMPTION HOLDS where tested ({', '.join(tested)}).")
        print(f"  No tested stratum is within reach of {COVER_NEEDED} even at "
              f"the upper bound\n  of observed accrual.")
        if untested:
            print(f"  UNTESTED, resolving on the next batch: "
                  f"{', '.join(untested)}.")
        print(f"  Recorded, not concluded: this narrows the band, it does not")
        print(f"  prove the projection. Re-run after every recovery batch.")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
