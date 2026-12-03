"""Summaries: mean, SD, 95% CI (t), and paired Wilcoxon signed-rank tests
(common seeds) against a reference method."""
import sys, numpy as np, pandas as pd
from scipy import stats

METRICS = ['success_rate', 'latency_ms', 'latency_p95_ms', 'energy_per_task_J', 'dyn_energy_per_task_J',
           'throughput_tps', 'decision_ms', 'trust_accuracy', 'precision', 'recall',
           'migration_success', 'recovery_time_s', 'detect_delay_s', 'corrupted_rate']


def summarize(df, by=('tag', 'method')):
    rows = []
    for key, g in df.groupby(list(by), sort=False):
        r = dict(zip(by, key if isinstance(key, tuple) else (key,)))
        r['runs'] = len(g)
        for m in METRICS:
            if m not in g:
                continue
            v = g[m].dropna().values
            if len(v) == 0:
                continue
            mu, sd = v.mean(), v.std(ddof=1) if len(v) > 1 else 0.0
            h = stats.t.ppf(0.975, len(v) - 1) * sd / np.sqrt(len(v)) if len(v) > 1 else 0.0
            r[m] = mu; r[m + '_sd'] = sd; r[m + '_ci95'] = h
        rows.append(r)
    return pd.DataFrame(rows)


def paired(df, tag, ref, others, metric):
    out = []
    a = df[(df.tag == tag) & (df.method == ref)].set_index('seed')[metric]
    for o in others:
        b = df[(df.tag == tag) & (df.method == o)].set_index('seed')[metric]
        s = a.index.intersection(b.index)
        x, y = a[s].values, b[s].values
        ok = ~(np.isnan(x) | np.isnan(y))
        x, y = x[ok], y[ok]
        if len(x) < 5 or np.allclose(x, y):
            p = np.nan
        else:
            p = stats.wilcoxon(x, y).pvalue
        rel = 100.0 * (x.mean() - y.mean()) / y.mean() if y.mean() else np.nan
        out.append(dict(tag=tag, metric=metric, ref=ref, other=o, n=len(x), ref_mean=x.mean(), other_mean=y.mean(),
                        rel_change_pct=rel, wilcoxon_p=p))
    return pd.DataFrame(out)


if __name__ == '__main__':
    df = pd.read_csv(sys.argv[1])
    s = summarize(df)
    pd.set_option('display.width', 250, 'display.max_columns', 40)
    cols = ['tag', 'method', 'runs'] + [c for c in ['success_rate', 'success_rate_ci95', 'latency_ms', 'latency_ms_ci95',
            'energy_per_task_J', 'dyn_energy_per_task_J', 'throughput_tps', 'trust_accuracy', 'recall', 'precision',
            'migration_success', 'recovery_time_s', 'decision_ms'] if c in s]
    print(s[cols].round(2).to_string(index=False))
    s.to_csv(sys.argv[1].replace('.csv', '_summary.csv'), index=False)
