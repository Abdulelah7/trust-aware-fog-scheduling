"""Print every number quoted in the manuscript from the final (v3) result files."""
import sys, numpy as np, pandas as pd
import os
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
from scipy import stats
import analyze as A
R = os.path.join(ROOT, 'simulation', 'results') + os.sep
PRE = sys.argv[1] if len(sys.argv) > 1 else 'v3'
pd.set_option('display.width', 260); pd.set_option('display.max_rows', 300); pd.set_option('display.max_columns', 60)


def ci(v):
    v = np.asarray(v, float); v = v[~np.isnan(v)]
    return v.mean(), (stats.t.ppf(0.975, len(v) - 1) * v.std(ddof=1) / np.sqrt(len(v)) if len(v) > 1 else 0.0)


def pair(d, tag, a, b, m):
    x = d[(d.tag == tag) & (d.method == a)].set_index('seed')[m]; y = d[(d.tag == tag) & (d.method == b)].set_index('seed')[m]
    s = x.index.intersection(y.index); x, y = x[s].values, y[s].values
    ok = ~(np.isnan(x) | np.isnan(y)); x, y = x[ok], y[ok]
    p = stats.wilcoxon(x, y).pvalue if len(x) >= 5 and not np.allclose(x, y) else np.nan
    return x.mean(), y.mean(), 100 * (x.mean() - y.mean()) / y.mean(), p


def table(d, cols):
    rows = []
    for (tag, me), g in d.groupby(['tag', 'method'], sort=False):
        r = dict(tag=tag, method=me, n=len(g))
        for c in cols:
            if c in g:
                mu, h = ci(g[c]); r[c] = mu; r[c + '_ci'] = h
        rows.append(r)
    return pd.DataFrame(rows)


print('=' * 30, 'MAIN'); d = pd.read_csv(R + PRE + 'main.csv')
cols = ['success_rate', 'latency_ms', 'dyn_energy_per_task_J', 'energy_per_task_J', 'trust_accuracy', 'precision', 'recall',
        'throughput_tps', 'decision_ms', 'corrupted_rate', 'reassigned', 'migration_success', 'recovery_time_s', 'detect_delay_s', 'sent_dead', 'abandoned', 'n_tasks']
print(table(d, cols).round(2).to_string(index=False))
for b in [m for m in d.method.unique() if m != 'Proposed-v2']:
    for m in ['success_rate', 'latency_ms', 'dyn_energy_per_task_J', 'energy_per_task_J']:
        x, y, rel, p = pair(d, 'main', 'Proposed-v2', b, m)
        print(f'  Proposed-v2 vs {b:24s} {m:24s} {x:8.2f} {y:8.2f} rel {rel:+6.1f}% p={p:.4g}')
for me in ['Proposed-v2', 'TrustFog-style']:
    g = d[d.method == me]
    print(me, 'confusion sums TP FN FP TN', int(g.TP.sum()), int(g.FN.sum()), int(g.FP.sum()), int(g.TN.sum()),
          'first-epoch FP', int(g.FP_first.sum()), 'first-epoch TP', int(g.TP_first.sum()),
          'pooled acc %.1f prec %.1f rec %.1f' % (100 * (g.TP.sum() + g.TN.sum()) / (g.TP.sum() + g.TN.sum() + g.FP.sum() + g.FN.sum()),
                                                 100 * g.TP.sum() / max(g.TP.sum() + g.FP.sum(), 1), 100 * g.TP.sum() / (g.TP.sum() + g.FN.sum())))

print('=' * 30, 'FAIL'); d = pd.read_csv(R + PRE + 'fail.csv')
t = table(d, ['success_rate', 'latency_ms', 'migration_success', 'recovery_time_s', 'detect_delay_s', 'reassigned', 'sent_dead', 'abandoned', 'dyn_energy_per_task_J'])
print(t.round(2).to_string(index=False))
for tag in d.tag.unique():
    for b in ['Proposed-v2-noFH', 'PreLoFT-style', 'TrustFog-style']:
        x, y, rel, p = pair(d, tag, 'Proposed-v2', b, 'success_rate'); print(f'  {tag:12s} Proposed-v2 vs {b:18s} success {x:6.2f} {y:6.2f} p={p:.4g}')

print('=' * 30, 'TRUST'); d = pd.read_csv(R + PRE + 'trust.csv')
t = table(d, ['success_rate', 'trust_accuracy', 'precision', 'recall', 'latency_ms', 'dyn_energy_per_task_J'])
print(t.round(2).to_string(index=False))
for tag in [x for x in d.tag.unique() if x.startswith('mal=')]:
    for b in ['TrustFog-style', 'Proposed-v2-noTrust', 'PreLoFT-style']:
        x, y, rel, p = pair(d, tag, 'Proposed-v2', b, 'success_rate'); print(f'  {tag:10s} Proposed-v2 vs {b:20s} success {x:6.2f} {y:6.2f} p={p:.4g}')
for tag in d.tag.unique():
    g = d[(d.tag == tag) & (d.method == 'Proposed-v2')]
    if len(g):
        print(f'  {tag:10s} pooled TP {int(g.TP.sum())} FN {int(g.FN.sum())} FP {int(g.FP.sum())} TN {int(g.TN.sum())} FP_first {int(g.FP_first.sum())}')

for name, cs in [('homog', ['success_rate', 'latency_ms', 'dyn_energy_per_task_J']), ('delay', ['success_rate', 'trust_accuracy', 'recall', 'precision', 'latency_ms']),
                 ('weights', ['success_rate', 'latency_ms', 'dyn_energy_per_task_J']), ('scale_dev', ['success_rate', 'latency_ms', 'decision_ms', 'throughput_tps']),
                 ('scale_sys', ['success_rate', 'latency_ms', 'decision_ms'])]:
    print('=' * 30, name.upper())
    try:
        d = pd.read_csv(R + PRE + name + '.csv')
    except FileNotFoundError:
        print('missing'); continue
    print(table(d, cs).round(2).to_string(index=False))
    if name == 'homog':
        for b in ['TrustFog-style', 'PreLoFT-style']:
            for m in cs:
                x, y, rel, p = pair(d, 'homog', 'Proposed-v2', b, m); print(f'  Proposed-v2 vs {b:16s} {m:24s} {x:8.2f} {y:8.2f} rel {rel:+6.1f}% p={p:.4g}')
    if name in ('scale_dev', 'scale_sys'):
        for tag in d.tag.unique():
            for b in ['PreLoFT-style', 'TrustFog-style']:
                x, y, rel, p = pair(d, tag, 'Proposed-v2', b, 'success_rate'); print(f'  {tag:20s} Proposed-v2 vs {b:16s} success {x:6.2f} {y:6.2f} p={p:.4g}')
    if name == 'delay':
        x = d[d.tag == 'fabric_bt2s'].set_index('seed').success_rate; y = d[d.tag == 'instant'].set_index('seed').success_rate
        print('  bt2s vs instant success p=%.4g' % stats.wilcoxon(x, y[x.index]).pvalue)
