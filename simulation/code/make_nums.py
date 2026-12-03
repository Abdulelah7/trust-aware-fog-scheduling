"""Compute every number quoted in the manuscript from the
final result files, and merge them into nums.json (keys are used as @@key@@)."""
import json, sys, numpy as np, pandas as pd
import os
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
from scipy import stats
R = os.path.join(ROOT, 'simulation', 'results') + os.sep
NUMS = os.path.join(HERE, 'nums.json')
PRE = 'v3'
N = json.load(open(NUMS)) if os.path.exists(NUMS) else {}
M = {'Proposed-v2': 'prop', 'Proposed-v2-noFH': 'nofh', 'Proposed-v2-noTrust': 'notrust', 'Proposed-v2-noPenalty': 'nopen',
     'Proposed': 'spec', 'TDO-only-v2': 'tdo', 'POA-only-v2': 'poa', 'PSO-v2': 'pso', 'TrustFog-style': 'trustfog',
     'PreLoFT-style': 'preloft', 'HETS-style': 'hets'}
MET = {'success_rate': ('succ', 1), 'latency_ms': ('lat', 0), 'dyn_energy_per_task_J': ('dyn', 2), 'energy_per_task_J': ('tot', 2),
       'trust_accuracy': ('tacc', 1), 'precision': ('prec', 1), 'recall': ('rec', 1), 'throughput_tps': ('tps', 1),
       'migration_success': ('migr', 1), 'recovery_time_s': ('rect', 1), 'detect_delay_s': ('det', 1), 'decision_ms': ('dec', 1),
       'reassigned': ('reas', 0), 'sent_dead': ('dead', 0), 'abandoned': ('aban', 0), 'corrupted_rate': ('corr', 1)}


def ci(v):
    v = np.asarray(v, float); v = v[~np.isnan(v)]
    if len(v) == 0:
        return np.nan, np.nan
    return v.mean(), (stats.t.ppf(0.975, len(v) - 1) * v.std(ddof=1) / np.sqrt(len(v)) if len(v) > 1 else 0.0)


def fmt(x, nd):
    if x != x:
        return '--'
    s = f'{x:,.{nd}f}'
    return s


def pfmt(p):
    if p != p:
        return 'n/a'
    if p < 0.001:
        return '<0.001'
    if p < 0.01:
        return f'={p:.3f}'
    return f'={p:.2f}'


def put(prefix, d):
    for (tag, me), g in d.groupby(['tag', 'method'], sort=False):
        for col, (k, nd) in MET.items():
            if col in g:
                mu, h = ci(g[col])
                N[f'{prefix}_{tag}_{M[me]}_{k}'] = fmt(mu, nd)
                N[f'{prefix}_{tag}_{M[me]}_{k}_ci'] = fmt(h, nd)
                N[f'{prefix}_{tag}_{M[me]}_{k}_raw'] = None if mu != mu else float(mu)


def pair(d, tag, a, b, col):
    x = d[(d.tag == tag) & (d.method == a)].set_index('seed')[col]; y = d[(d.tag == tag) & (d.method == b)].set_index('seed')[col]
    s = x.index.intersection(y.index); x, y = x[s].values, y[s].values
    ok = ~(np.isnan(x) | np.isnan(y)); x, y = x[ok], y[ok]
    p = stats.wilcoxon(x, y).pvalue if len(x) >= 5 and not np.allclose(x, y) else np.nan
    return x.mean(), y.mean(), 100 * (x.mean() - y.mean()) / y.mean(), p


def tagname(t):
    return (t.replace('mtbf=', 'f').replace('.0', '').replace('mal=0.', 'mal').replace('tmin=0.', 'tmin').replace('dev=', 'dev')
             .replace(';nodes=', 'n').replace('fabric_', '').replace('pow_', 'pow').replace('.', 'p'))


files = {}
for name in ['main', 'fail', 'trust', 'homog', 'delay', 'weights', 'wnopen', 'scale_dev', 'scale_sys']:
    try:
        d = pd.read_csv(R + PRE + name + '.csv')
    except FileNotFoundError:
        continue
    if name in ('weights', 'wnopen'):
        ws = list(d.tag.unique()); d['tag'] = d.tag.map({w: f'w{i}' for i, w in enumerate(ws)})
    d['tag'] = d.tag.map(tagname)
    files[name] = d
    put(name, d)
    for tag in d.tag.unique():
        ms = d[d.tag == tag].method.unique()
        if 'Proposed-v2' not in ms:
            continue
        for b in ms:
            if b == 'Proposed-v2':
                continue
            for col in ['success_rate', 'latency_ms', 'dyn_energy_per_task_J', 'energy_per_task_J']:
                x, y, rel, p = pair(d, tag, 'Proposed-v2', b, col)
                k = MET[col][0]
                N[f'{name}_{tag}_{k}_vs_{M[b]}_rel'] = fmt(abs(rel), 1)
                N[f'{name}_{tag}_{k}_vs_{M[b]}_relsigned'] = float(rel)
                N[f'{name}_{tag}_{k}_vs_{M[b]}_p'] = pfmt(p)
                N[f'{name}_{tag}_{k}_vs_{M[b]}_praw'] = None if p != p else float(p)

if 'main' in files:
    d = files['main']
    N['NTASKS'] = fmt(round(d.n_tasks.mean(), -2), 0)
    N['ntasks_raw'] = float(d.n_tasks.mean())
    for me in ['Proposed-v2', 'TrustFog-style']:
        g = d[d.method == me]; k = M[me]
        tp, fn, fp, tn = int(g.TP.sum()), int(g.FN.sum()), int(g.FP.sum()), int(g.TN.sum())
        N.update({f'cm_{k}_tp': f'{tp:,}', f'cm_{k}_fn': f'{fn:,}', f'cm_{k}_fp': f'{fp:,}', f'cm_{k}_tn': f'{tn:,}',
                  f'cm_{k}_n': f'{tp + fn + fp + tn:,}', f'cm_{k}_fp_first': f'{int(g.FP_first.sum()):,}',
                  f'cm_{k}_acc': fmt(100 * (tp + tn) / (tp + tn + fp + fn), 1), f'cm_{k}_prec': fmt(100 * tp / max(tp + fp, 1), 1),
                  f'cm_{k}_rec': fmt(100 * tp / (tp + fn), 1)})
if 'trust' in files:
    d = files['trust']
    for tag in d.tag.unique():
        g = d[(d.tag == tag) & (d.method == 'Proposed-v2')]
        if len(g):
            tp, fn, fp, tn = int(g.TP.sum()), int(g.FN.sum()), int(g.FP.sum()), int(g.TN.sum())
            N.update({f'trust_{tag}_pool_acc': fmt(100 * (tp + tn) / (tp + tn + fp + fn), 1), f'trust_{tag}_pool_prec': fmt(100 * tp / max(tp + fp, 1), 1) if tp + fp else '--',
                      f'trust_{tag}_pool_rec': fmt(100 * tp / max(tp + fn, 1), 1), f'trust_{tag}_fp': f'{fp:,}', f'trust_{tag}_fp_first': f'{int(g.FP_first.sum()):,}'})
if 'scale_dev' in files:
    # Saturation analysis: success rate against the offered load relative to the capacity of the honest nodes.
    sys.path.insert(0, HERE)
    import sim
    d = files['scale_dev']
    for tag in d.tag.unique():
        for me in d.method.unique():
            v = d[(d.tag == tag) & (d.method == me)].success_rate
            N[f'scale_dev_{tag}_{M[me]}_succ_med'] = fmt(v.median(), 1)
            N[f'scale_dev_{tag}_{M[me]}_lt60'] = str(int((v < 60).sum()))
    base = dict(sim.DEFAULT, rate=0.35, mtbf=1800.0, outage_every=600.0, n_devices=150)
    mean_mi = sum(base['cyc']) / 2
    rows = []
    for seed in sorted(d.seed.unique()):
        W = sim.gen_world(int(seed), base)
        rows.append(dict(seed=seed, total_mips=int(W['mips'].sum()), honest_mips=int(W['mips'][~W['mal']].sum())))
    cap = pd.DataFrame(rows).set_index('seed')
    load = 150 * base['rate'] * mean_mi  # MI/s offered on average
    cap['util_honest'] = load / cap.honest_mips; cap['util_all'] = load / cap.total_mips
    pv = d[d.tag == 'dev150'].pivot(index='seed', columns='method', values='success_rate')
    cap = cap.join(pv)
    cap.to_csv(R + PRE + 'scale_dev_capacity_dev150.csv')
    ok = cap[cap.util_honest < 0.95]; rest = cap[cap.util_honest >= 0.95]
    low = cap[cap['Proposed-v2'] < 60]
    assert set(low.index) <= set(rest.index), 'a collapsed run lies in the low-load group'
    N.update({'scale_dev_dev150_cap_ok_n': str(len(ok)), 'scale_dev_dev150_cap_ok_minsucc': fmt(ok['Proposed-v2'].min(), 1),
              'scale_dev_dev150_cap_rest_n': str(len(rest)), 'scale_dev_dev150_cap_rest_minutil': fmt(100 * rest.util_honest.min(), 0),
              'scale_dev_dev150_cap_ok_maxutil': fmt(100 * ok.util_honest.max(), 0),
              'scale_dev_dev150_load_mi': fmt(load, 0)})
json.dump(N, open(NUMS, 'w'), indent=1)
print(len(N), 'keys')

# ---- LaTeX rows of the main results table
if 'main' in files:
    rows = [('Proposed', 'prop'), ('Proposed without deadline penalty', 'nopen'), ('Proposed without fault handling', 'nofh'),
            ('Proposed without trust', 'notrust'), ('As first specified ($\\gamma=0$, reassignment by the optimizer)', 'spec'),
            ('TDO-only optimizer', 'tdo'), ('POA-only optimizer', 'poa'), ('PSO optimizer', 'pso'), None,
            ('TrustFog-style', 'trustfog'), ('PreLoFT-style', 'preloft'), ('HETS-style', 'hets')]
    out = []
    for r in rows:
        if r is None:
            out.append('\\midrule'); continue
        lab, k = r
        cells = []
        for m in ['succ', 'lat', 'dyn', 'tot', 'tacc']:
            v, h = N.get(f'main_main_{k}_{m}', '--'), N.get(f'main_main_{k}_{m}_ci', '--')
            cells.append('--' if v == '--' else f'{v} $\\pm$ {h}')
        out.append(f'{lab} & ' + ' & '.join(cells) + ' \\\\')
    N['TAB_MAIN_ROWS'] = '\n'.join(out)
    json.dump(N, open(NUMS, 'w'), indent=1)

# ---- derived keys
for k in list(N):
    if k.endswith('_p') and isinstance(N[k], str):
        v = N[k]
        N[k + '_sp'] = (v[0] + ' ' + v[1:]) if v[:1] in '<=' else v
if 'main' in files:
    ps = [N[f'main_main_succ_vs_{m}_praw'] for m in ('tdo', 'poa', 'pso')]
    N['MIN_OPT_P'] = f'{np.floor(min(ps) * 100) / 100:.2f}'
    N['TAB1_METRICS'] = (f"Simulation with 30 runs: {N['main_main_prop_succ']}\\% task success ({N['main_main_trustfog_succ']}\\% for TrustFog-style); "
                         f"{N['main_main_dyn_vs_trustfog_rel']}\\% lower dynamic energy; {N['main_main_lat_vs_trustfog_rel']}\\% higher mean latency")
if 'weights' in files:
    v = [N[f'weights_w{i}_prop_succ_raw'] for i in range(5)]
    N['W_SUCC_MIN'] = f'{min(v):.1f}'; N['W_SUCC_MAX'] = f'{max(v):.1f}'
json.dump(N, open(NUMS, 'w'), indent=1)
print(len(N), 'keys (with derived)')
