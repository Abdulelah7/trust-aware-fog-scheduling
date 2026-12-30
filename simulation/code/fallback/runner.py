"""Experiment runner. Usage: python runner.py <experiment> <out.csv>
Seeds 61..90 are the final evaluation seeds (v3 experiments); seeds 1001..1010 are calibration seeds."""
import sys, json, itertools, warnings
import os
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
import numpy as np, pandas as pd
from multiprocessing import Pool
import sim
warnings.filterwarnings('ignore')

CD = None  # commit-delay samples (s) from the Fabric benchmark, loaded below
def load_cd(bt='2s'):
    df = pd.read_csv(os.path.join(ROOT, 'fabric', 'results', f'trust_bt{bt}.csv'))
    v = df[df.ok == True].commit_ms.values / 1000.0
    return v

BASE = dict(sim.DEFAULT, rate=0.35, mtbf=1800.0, outage_every=600.0)
EVAL = list(range(1, 31))
EVAL2 = list(range(31, 61))  # fresh seeds for the revised (v2) design
EVAL3 = list(range(61, 91))  # fresh seeds for the final evaluation with the corrected simulator (v3)
CAL = list(range(1001, 1011))
ALL_M = ['Proposed', 'TDO-only', 'POA-only', 'PSO', 'No-trust', 'No-FH', 'Instant-trust',
         'HETS-style', 'PreLoFT-style', 'TrustFog-style']
CORE = ['Proposed', 'HETS-style', 'PreLoFT-style', 'TrustFog-style']


def job(a):
    tag, meth, seed, p = a
    r = sim.run(meth, seed, p)
    r.update(tag=tag)
    return r


def plan(exp, P):
    J = []
    EV = EVAL2
    if exp.startswith('v3'):  # final evaluation: same experiments as v2, fresh seeds 61-90
        EV = EVAL3; exp = 'v2' + exp[2:]
    if exp == 'calib':  # trust parameters on calibration seeds only
        for tmin, al in itertools.product([0.45, 0.55, 0.60, 0.65, 0.70, 0.75], [0.5, 0.7, 0.9]):
            p = dict(P, tmin=tmin, alpha=al)
            J += [(f'tmin={tmin};alpha={al}', 'Proposed', s, p) for s in CAL]
    elif exp == 'calib2':  # revised design options, calibration seeds only
        for mt in [1800.0, 300.0]:
            for pen in [0.5, 1.0, 2.0, 5.0]:
                for sd in [False, True]:
                    for fg in [False, True]:
                        q = dict(P, mtbf=mt, outage_every=mt / 3, gamma=pen, seeded=sd, fh_greedy=fg)
                        J += [(f'mtbf={mt};pen={pen};seeded={sd};fhg={fg}', 'Proposed-v2', s, q) for s in CAL]
            J += [(f'mtbf={mt};baseline', m, s, dict(P, mtbf=mt, outage_every=mt / 3)) for m in ['PreLoFT-style', 'TrustFog-style'] for s in CAL]
    elif exp == 'calib3':  # design options under the corrected failure model, calibration seeds only
        for mt in [1800.0, 300.0]:
            for pen in [0.5, 1.0, 2.0, 5.0]:
                for sd in [False, True]:
                    for fm in ['opt', 'greedy', 'admit']:
                        q = dict(P, mtbf=mt, outage_every=mt / 3, gamma=pen, seeded=sd,
                                 fh_greedy=(fm != 'opt'), fh_admit=(fm == 'admit'))
                        J += [(f'mtbf={mt};pen={pen};seeded={sd};fh={fm}', 'Proposed-v2', s, q) for s in CAL]
            J += [(f'mtbf={mt};baseline', m, s, dict(P, mtbf=mt, outage_every=mt / 3)) for m in ['PreLoFT-style', 'TrustFog-style'] for s in CAL]
    elif exp == 'v2main':
        ms = ['Proposed-v2', 'Proposed-v2-noFH', 'Proposed-v2-noTrust', 'Proposed-v2-noPenalty', 'TDO-only-v2', 'POA-only-v2', 'PSO-v2',
              'Proposed', 'HETS-style', 'PreLoFT-style', 'TrustFog-style']
        J += [('main', m, s, P) for m in ms for s in EV]
    elif exp == 'v2fail':
        for mt in [3600.0, 900.0, 300.0, 120.0]:
            J += [(f'mtbf={mt}', m, s, dict(P, mtbf=mt, outage_every=mt / 3)) for m in ['Proposed-v2', 'Proposed-v2-noFH', 'PreLoFT-style', 'TrustFog-style'] for s in EV]
    elif exp == 'v2trust':
        for mf in [0.1, 0.2, 0.3]:
            J += [(f'mal={mf}', m, s, dict(P, mal_frac=mf)) for m in ['Proposed-v2', 'TrustFog-style', 'Proposed-v2-noTrust', 'PreLoFT-style'] for s in EV]
        for tmin in [0.35, 0.45, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80]:
            J += [(f'tmin={tmin}', 'Proposed-v2', s, dict(P, tmin=tmin)) for s in EV]
    elif exp == 'v2homog':
        J += [('homog', m, s, dict(P, hetero=False)) for m in ['Proposed-v2', 'PreLoFT-style', 'TrustFog-style', 'HETS-style'] for s in EV]
    elif exp == 'v2delay':
        for name, bt in [('fabric_bt2s', '2s'), ('fabric_bt0.5s', '0.5s'), ('fabric_bt0.2s', '0.2s')]:
            J += [(name, 'Proposed-v2', s, dict(P, commit_delay=load_cd(bt))) for s in EV]
        J += [('pow_30s', 'Proposed-v2', s, dict(P, commit_delay=np.array([30.0]))) for s in EV]
        J += [('pow_60s', 'Proposed-v2', s, dict(P, commit_delay=np.array([60.0]))) for s in EV]
        J += [('instant', 'Proposed-v2', s, dict(P, commit_delay=np.array([0.0]))) for s in EV]
    elif exp == 'v2weights':
        for wv in [(0.25, 0.20, 0.20, 0.20, 0.15), (0.40, 0.15, 0.15, 0.20, 0.10), (0.15, 0.40, 0.15, 0.20, 0.10),
                   (0.20, 0.20, 0.20, 0.40, 0.00), (0.20, 0.20, 0.20, 0.0, 0.40)]:
            J += [(f'w={wv}', 'Proposed-v2', s, dict(P, weights=wv)) for s in EV]
    elif exp == 'v2wnopen':  # energy-heavy weights without the deadline penalty
        for wv in [(0.15, 0.40, 0.15, 0.20, 0.10)]:
            J += [(f'w={wv}', 'Proposed-v2-noPenalty', s, dict(P, weights=wv)) for s in EV]
    elif exp == 'v2scale_dev':
        for d in [50, 100, 150, 200, 250, 300]:
            J += [(f'dev={d}', m, s, dict(P, n_devices=d)) for m in ['Proposed-v2', 'PreLoFT-style', 'TrustFog-style'] for s in EV]
    elif exp == 'v2scale_sys':
        for d in [100, 250, 500, 1000]:
            seeds = EV if d <= 250 else EV[:10]
            J += [(f'dev={d};nodes={d // 10}', m, s, dict(P, n_devices=d, n_nodes=d // 10, horizon=120.0))
                  for m in ['Proposed-v2', 'PreLoFT-style', 'TrustFog-style'] for s in seeds]
    elif exp == 'main':
        J += [('main', m, s, P) for m in ALL_M for s in EVAL]
        Pspec = dict(P, tmin=0.45, alpha=0.7)  # parameters as written before calibration
        J += [('main', 'Proposed(as-specified)', s, Pspec) for s in EVAL]
    elif exp == 'homog':
        J += [('homog', m, s, dict(P, hetero=False)) for m in CORE + ['No-trust'] for s in EVAL]
    elif exp == 'fail':
        for mt in [3600.0, 900.0, 300.0, 120.0]:
            J += [(f'mtbf={mt}', m, s, dict(P, mtbf=mt, outage_every=mt / 3)) for m in CORE + ['No-FH'] for s in EVAL]
    elif exp == 'trust':
        for mf in [0.1, 0.2, 0.3]:
            J += [(f'mal={mf}', m, s, dict(P, mal_frac=mf)) for m in ['Proposed', 'TrustFog-style', 'No-trust', 'PreLoFT-style'] for s in EVAL]
        for tmin in [0.35, 0.45, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80]:
            J += [(f'tmin={tmin}', 'Proposed', s, dict(P, tmin=tmin)) for s in EVAL]
    elif exp == 'delay':
        for name, bt in [('fabric_bt2s', '2s'), ('fabric_bt0.5s', '0.5s'), ('fabric_bt0.2s', '0.2s')]:
            J += [(name, 'Proposed', s, dict(P, commit_delay=load_cd(bt))) for s in EVAL]
        J += [('pow_30s', 'Proposed', s, dict(P, commit_delay=np.array([30.0]))) for s in EVAL]
        J += [('pow_60s', 'Proposed', s, dict(P, commit_delay=np.array([60.0]))) for s in EVAL]
        J += [('instant', 'Instant-trust', s, P) for s in EVAL]
    elif exp == 'weights':
        for wv in [(0.25, 0.20, 0.20, 0.20, 0.15), (0.40, 0.15, 0.15, 0.20, 0.10), (0.15, 0.40, 0.15, 0.20, 0.10),
                   (0.20, 0.20, 0.20, 0.40, 0.00), (0.20, 0.20, 0.20, 0.0, 0.40)]:
            J += [(f'w={wv}', 'Proposed', s, dict(P, weights=wv)) for s in EVAL]
    elif exp == 'scale_dev':  # fixed 10 fog nodes, growing load
        for d in [50, 100, 150, 200, 250, 300]:
            J += [(f'dev={d}', m, s, dict(P, n_devices=d)) for m in CORE for s in EVAL]
    elif exp == 'scale_sys':  # nodes grow with devices (1 node per 10 devices)
        for d in [100, 250, 500, 1000]:
            seeds = EVAL if d <= 250 else EVAL[:10]
            J += [(f'dev={d};nodes={d // 10}', m, s, dict(P, n_devices=d, n_nodes=d // 10, horizon=120.0))
                  for m in ['Proposed', 'PreLoFT-style', 'TrustFog-style'] for s in seeds]
    return J


if __name__ == '__main__':
    exp, out = sys.argv[1], sys.argv[2]
    P = dict(BASE)
    if len(sys.argv) > 3:
        P.update(json.loads(sys.argv[3]))
    if P.get('commit_delay') is None:
        P['commit_delay'] = load_cd('2s')
    J = plan(exp, P)
    with Pool(2) as pool:
        rows = pool.map(job, J, chunksize=1)
    df = pd.DataFrame(rows)
    df.to_csv(out, index=False)
    print(exp, len(df), 'runs')
