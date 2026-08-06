"""A12's device-equivalence verdict, computed rather than read off.

Amendment 5 A12 registered two conditions and three outcomes. This applies
them mechanically to the two published artifacts, so the verdict is a
computation over registered criteria and not a reading of a table.

  EQUIVALENT       both conditions hold
  NON-EQUIVALENT   either fails -- GPU is not adopted, the CPU chain stands
  CONTROL-FAILURE  the device-invariant quantities differ; VOIDS the
                   comparison rather than deciding it

A15's disclosure travels with the verdict: the CPU range at 1.00x is wide
(0.0519-0.0693), so an EQUIVALENT result means "no device effect large enough
to matter against training noise", NOT "the arms agree". The criterion is
applied exactly as registered at 91ea5ef -- neither loosened nor tightened.

Run:  python level2_device_verdict.py
"""
import json

import gate_artifacts as GA

#: A12 condition 1, the device-invariant quantities, as registered.
CONTROLS = ('pool', 'index', 'items', 'q1_curve', 'vocab_curve',
            'incidence_items', 'incidence_clusters')
ENDPOINTS = ('0.75', '1.00')
OUT = 'level2_device_verdict_v1.json'


def main():
    cpu_sub = GA.load_derived('level2_subsample_v1.json')
    cpu_rep = GA.load_derived('level2_replicates_v1.json')
    cpu_icc = GA.load_derived('level2_icc_pair_v1.json')
    gpu = GA.load_derived('level2_device_arm_v1.json')

    print(f"device : {gpu['device']}")
    print(f"torch  : {gpu['torch_version']} (cuda {gpu['cuda_version']}) "
          f"vs CPU arm's 2.6.0+cpu -- same version, backend only\n")

    # ---- condition 1 -----------------------------------------------------
    expect = {'pool': 3356, 'index': 4461, 'items': 9045,
              'q1_curve': [1, 53, 114, 191],
              'vocab_curve': [667, 1623, 2526, 3356],
              'incidence_items': 346, 'incidence_clusters': 149}
    ctl = gpu['controls']
    c1_bad = {k: (expect[k], ctl.get(k)) for k in CONTROLS
              if ctl.get(k) != expect[k]}
    print('A12 condition 1 -- positive controls reproduce exactly:')
    for k in CONTROLS:
        print(f"  {'FAIL' if k in c1_bad else '  ok'}  {k:<20} {ctl.get(k)}")
    c1 = not c1_bad

    # ---- ICC_pair: inference-only, identical weights ---------------------
    print('\nStep 1 ICC_pair -- inference-only on the REGISTERED CPU weights:')
    icc_rows = []
    for key in cpu_icc['readouts']:
        a = cpu_icc['readouts'][key]['icc_pair']
        b = gpu['icc_pair_rows'][key]['icc_pair']
        icc_rows.append({'readout': key, 'cpu': a, 'gpu': b, 'delta': b - a})
        print(f"  {key:<22} cpu {a:.6f}  gpu {b:.6f}  delta {b-a:+.2e}")
    icc_max = max(abs(r['delta']) for r in icc_rows)
    print(f"  max |delta| across readouts: {icc_max:.2e}")

    # ---- condition 2 -----------------------------------------------------
    print('\nA12 condition 2 -- per-endpoint p0 against the CPU noise band:')
    c2_rows, c2 = [], True
    for f in ENDPOINTS:
        cpu_s = cpu_rep['stats'][f]
        gps = [r['p0'] for r in gpu['runs'] if f'{r["fraction"]:.2f}' == f]
        gmean = sum(gps) / len(gps)
        gmin, gmax = min(gps), max(gps)
        in_range = cpu_s['p0_min'] <= gmean <= cpu_s['p0_max']
        overlap = not (gmax < cpu_s['p0_min'] or gmin > cpu_s['p0_max'])
        ok = in_range and overlap
        c2 &= ok
        c2_rows.append({'fraction': f, 'gpu_mean': gmean, 'gpu_min': gmin,
                        'gpu_max': gmax, 'cpu_min': cpu_s['p0_min'],
                        'cpu_max': cpu_s['p0_max'], 'cpu_mean': cpu_s['p0_mean'],
                        'mean_in_cpu_range': in_range, 'spreads_overlap': overlap,
                        'pass': ok})
        print(f"  {f}x  gpu mean {gmean:.5f} [{gmin:.4f}-{gmax:.4f}]  "
              f"cpu range [{cpu_s['p0_min']:.4f}-{cpu_s['p0_max']:.4f}]")
        print(f"        mean in cpu range: {in_range}   spreads overlap: "
              f"{overlap}   -> {'PASS' if ok else 'FAIL'}")

    verdict = ('CONTROL-FAILURE' if not c1 else
               'EQUIVALENT' if c2 else 'NON-EQUIVALENT')
    print('\n' + '=' * 70)
    print(f'A12 VERDICT: {verdict}')
    if verdict == 'CONTROL-FAILURE':
        print('  Not a device effect. Broken environment or changed input.')
        print('  VOIDS the comparison rather than deciding it.')
    elif verdict == 'EQUIVALENT':
        print('  Read per A15 as: no device effect large enough to matter')
        print('  against training noise. NOT "the arms agree" -- the CPU band')
        print(f"  at 1.00x spans {cpu_rep['stats']['1.00']['p0_min']:.4f}-"
              f"{cpu_rep['stats']['1.00']['p0_max']:.4f}, so this test cannot")
        print('  detect a subtle device effect.')
    else:
        print('  GPU is NOT adopted. The CPU chain stands unchanged, and')
        print('  device joins regime as a context parameter all future work')
        print('  must carry.')
    print('=' * 70)

    GA.publish_derived(
        OUT, [[r['readout'], r['cpu'], r['gpu']] for r in icc_rows],
        'A12 device-equivalence verdict, computed from the registered criteria '
        'over the published CPU and GPU artifacts. A15: the CPU band is wide, '
        'so EQUIVALENT means "no device effect large enough to matter against '
        'training noise", not "the arms agree".',
        payload_key='claims',
        verdict=verdict, condition_1_controls_pass=c1,
        condition_2_p0_pass=c2, control_mismatches=c1_bad,
        icc_pair_comparison=icc_rows, icc_max_abs_delta=icc_max,
        icc_comparison_is='inference-only, identical registered weights',
        p0_comparison_is='training+inference',
        endpoint_rows=c2_rows,
        device=gpu['device'], torch_gpu=gpu['torch_version'],
        a15_power_note='CPU 1.00x band 0.0519-0.0693; gross effects only')
    print(f'\nwrote {OUT}')
    return 0 if verdict != 'CONTROL-FAILURE' else 1


if __name__ == '__main__':
    raise SystemExit(main())
