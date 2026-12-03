"""Figures for the revised manuscript (IEEE column widths, print-safe:
validated categorical palette + distinct markers/hatches)."""
import os, json, numpy as np, pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import analyze as A

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
R = os.path.join(ROOT, 'simulation', 'results'); OUT = os.path.join(ROOT, 'figures'); FB = os.path.join(ROOT, 'fabric', 'results')
os.makedirs(OUT, exist_ok=True)
plt.rcParams.update({'font.family': 'serif', 'font.size': 8, 'axes.titlesize': 8, 'axes.labelsize': 8,
                     'legend.fontsize': 7, 'xtick.labelsize': 7, 'ytick.labelsize': 7,
                     'axes.spines.top': False, 'axes.spines.right': False, 'axes.grid': True,
                     'grid.color': '#e6e6e6', 'grid.linewidth': 0.6, 'axes.axisbelow': True,
                     'savefig.dpi': 600, 'savefig.bbox': 'tight'})
COL = {'Proposed-v2': '#257de0', 'Proposed-v2-noFH': '#6a4ce2', 'Proposed-v2-noTrust': '#6a4ce2', 'Proposed': '#257de0', 'PreLoFT-style': '#f47230', 'TrustFog-style': '#00b894', 'HETS-style': '#f2a600',
       'No-FH': '#6a4ce2', 'Proposed(as-specified)': '#84b9f3', 'No-trust': '#6a4ce2'}
MRK = {'Proposed-v2': 'o', 'Proposed-v2-noFH': 'v', 'Proposed-v2-noTrust': 'v', 'Proposed': 'o', 'PreLoFT-style': 's', 'TrustFog-style': '^', 'HETS-style': 'D', 'No-FH': 'v', 'No-trust': 'v'}
HAT = {'Proposed-v2': '', 'Proposed': '', 'Proposed(as-specified)': '////', 'PreLoFT-style': '....', 'TrustFog-style': 'xxx', 'HETS-style': '\\\\\\'}
LBL = {'Proposed-v2': 'Proposed', 'Proposed-v2-noFH': 'Proposed w/o fault handling', 'Proposed-v2-noTrust': 'Proposed w/o trust', 'Proposed': 'Proposed', 'Proposed(as-specified)': 'Proposed ($T_{min}$=0.45)', 'PreLoFT-style': 'PreLoFT-style',
       'TrustFog-style': 'TrustFog-style', 'HETS-style': 'HETS-style', 'No-FH': 'Proposed w/o fault handling',
       'No-trust': 'Proposed w/o trust'}


def fig_main(fn='main.csv', ms=('Proposed', 'Proposed(as-specified)', 'PreLoFT-style', 'TrustFog-style'), xl=('Proposed', 'Proposed\n($T_{min}$=0.45)', 'PreLoFT-\nstyle', 'TrustFog-\nstyle')):
    d = pd.read_csv(f'{R}/{fn}'); s = A.summarize(d).set_index('method')
    mets = [('success_rate', 'Task success rate (%)'), ('latency_ms', 'Mean latency (ms)'),
            ('dyn_energy_per_task_J', 'Dynamic energy per task (J)')]
    fig, ax = plt.subplots(1, 3, figsize=(7.16, 2.0))
    for a, (m, lab) in zip(ax, mets):
        x = np.arange(len(ms))
        for i, me in enumerate(ms):
            a.bar(i, s.loc[me, m], 0.72, yerr=s.loc[me, m + '_ci95'], color=(COL.get(me, '#84b9f3') if i != 1 else '#84b9f3'), hatch=(HAT.get(me, '////') if i != 1 else '////'),
                  edgecolor='white', linewidth=0.8, error_kw=dict(lw=0.8, capsize=2, ecolor='#333'))
            a.text(i, s.loc[me, m] + s.loc[me, m + '_ci95'], f"{s.loc[me, m]:.1f}" if m != 'latency_ms' else f"{s.loc[me, m]:.0f}",
                   ha='center', va='bottom', fontsize=6.5)
        a.set_xticks(x); a.set_xticklabels(list(xl), fontsize=6)
        a.set_ylabel(lab)
        if m == 'success_rate':
            a.set_ylim(70, 100)
    [a.set_title(f'({chr(97 + i)})', fontsize=8, loc='left') for i, a in enumerate(fig.axes)]; fig.tight_layout()
    fig.savefig(f'{OUT}/Fig_main_comparison.png'); plt.close(fig)


def fig_fabric():
    rows = []
    for bt in ['2s', '0.5s', '0.2s']:
        for r in [10, 25, 50, 100, 200, 300]:
            f = f'{FB}/rec_bt{bt}_r{r}.csv'
            if not os.path.exists(f):
                continue
            d = pd.read_csv(f); ok = d[d.ok == True]
            rows.append(dict(bt=bt, offered=len(d) / 30, tps=len(ok) / 30, commit=ok.commit_ms.mean(),
                             p95=ok.commit_ms.quantile(.95)))
    t = pd.DataFrame(rows)
    fig, ax = plt.subplots(1, 2, figsize=(7.16, 2.0))
    cols = {'2s': '#257de0', '0.5s': '#f47230', '0.2s': '#00b894'}; mk = {'2s': 'o', '0.5s': 's', '0.2s': '^'}
    for bt, g in t.groupby('bt', sort=False):
        ax[0].plot(g.offered, g.commit, marker=mk[bt], color=cols[bt], lw=2, ms=4, label=f'Batch timeout {bt[:-1]} s')
        ax[1].plot(g.offered, g.tps, marker=mk[bt], color=cols[bt], lw=2, ms=4, label=f'Batch timeout {bt[:-1]} s')
    ax[1].plot([0, 300], [0, 300], ls='--', color='#9c9c9c', lw=0.8, label='Offered = committed')
    ax[0].set_xlabel('Offered load (tx/s)'); ax[0].set_ylabel('Mean commit latency (ms)')
    ax[1].set_xlabel('Offered load (tx/s)'); ax[1].set_ylabel('Committed throughput (tx/s)')
    ax[0].legend(frameon=False); ax[1].legend(frameon=False)
    [a.set_title(f'({chr(97 + i)})', fontsize=8, loc='left') for i, a in enumerate(fig.axes)]; fig.tight_layout(); fig.savefig(f'{OUT}/Fig_fabric_performance.png'); plt.close(fig)
    t.round(1).to_csv(os.path.join(FB, 'fabric_summary.csv'), index=False)
    return t


def fig_fail(fn='fail.csv', ms=('Proposed', 'No-FH', 'PreLoFT-style', 'TrustFog-style', 'HETS-style')):
    d = pd.read_csv(f'{R}/{fn}'); s = A.summarize(d)
    s['mtbf'] = s.tag.str.replace('mtbf=', '').astype(float)
    fig, ax = plt.subplots(1, 2, figsize=(7.16, 2.0))
    for me in ms:
        g = s[s.method == me].sort_values('mtbf')
        rate = 3600.0 / g.mtbf  # failures per node per hour
        ax[0].errorbar(rate, g.success_rate, yerr=g.success_rate_ci95, marker=MRK[me], color=COL[me], lw=2, ms=4,
                       capsize=2, label=LBL[me])
        if me in ('Proposed', 'Proposed-v2', 'PreLoFT-style'):
            ax[1].errorbar(rate, g.migration_success, yerr=g.migration_success_ci95, marker=MRK[me], color=COL[me],
                           lw=2, ms=4, capsize=2, label=LBL[me])
    ax[0].set_xlabel('Node failures per hour'); ax[0].set_ylabel('Task success rate (%)')
    ax[1].set_xlabel('Node failures per hour'); ax[1].set_ylabel('Migration success (%)')
    ax[0].legend(frameon=False, fontsize=6); ax[1].legend(frameon=False, fontsize=6)
    [a.set_title(f'({chr(97 + i)})', fontsize=8, loc='left') for i, a in enumerate(fig.axes)]; fig.tight_layout(); fig.savefig(f'{OUT}/Fig_failure_injection.png'); plt.close(fig)


def fig_trust(fn='trust.csv', ms=('Proposed', 'TrustFog-style', 'No-trust', 'PreLoFT-style'), tsel=0.65):
    d = pd.read_csv(f'{R}/{fn}'); s = A.summarize(d)
    g = s[s.tag.str.startswith('tmin=')].copy(); g['tmin'] = g.tag.str.replace('tmin=', '').astype(float)
    g = g.sort_values('tmin')
    fig, ax = plt.subplots(1, 2, figsize=(7.16, 2.0))
    for m, c, mk, lab in [('trust_accuracy', '#257de0', 'o', 'Accuracy'), ('precision', '#f47230', 's', 'Precision'),
                          ('recall', '#00b894', '^', 'Recall')]:
        ax[0].errorbar(g.tmin, g[m], yerr=g[m + '_ci95'], marker=mk, color=c, lw=2, ms=4, capsize=2, label=lab)
    ax[0].axvline(0.65, color='#9c9c9c', ls='--', lw=0.8)
    ax[0].set_xlabel('Trust threshold $T_{min}$'); ax[0].set_ylabel('Classification metric (%)')
    ax[0].legend(frameon=False)
    h = s[s.tag.str.startswith('mal=')].copy(); h['mf'] = h.tag.str.replace('mal=', '').astype(float) * 100
    for me in ms:
        q = h[h.method == me].sort_values('mf')
        ax[1].errorbar(q.mf, q.success_rate, yerr=q.success_rate_ci95, marker=MRK[me], color=COL[me], lw=2, ms=4,
                       capsize=2, label=LBL[me])
    ax[1].set_xlabel('Malicious fog nodes (%)'); ax[1].set_ylabel('Task success rate (%)')
    ax[1].legend(frameon=False, fontsize=6)
    [a.set_title(f'({chr(97 + i)})', fontsize=8, loc='left') for i, a in enumerate(fig.axes)]; fig.tight_layout(); fig.savefig(f'{OUT}/Fig_trust_evaluation.png'); plt.close(fig)


def fig_scale(fn='scale_dev.csv', ms=('Proposed', 'PreLoFT-style', 'TrustFog-style', 'HETS-style')):
    d = pd.read_csv(f'{R}/{fn}'); s = A.summarize(d)
    s['dev'] = s.tag.str.replace('dev=', '').astype(int)
    fig, ax = plt.subplots(1, 2, figsize=(7.16, 2.0))
    for me in ms:
        g = s[s.method == me].sort_values('dev')
        ax[0].errorbar(g.dev, g.latency_ms, yerr=g.latency_ms_ci95, marker=MRK[me], color=COL[me], lw=2, ms=4, capsize=2, label=LBL[me])
        ax[1].errorbar(g.dev, g.success_rate, yerr=g.success_rate_ci95, marker=MRK[me], color=COL[me], lw=2, ms=4, capsize=2, label=LBL[me])
    ax[0].set_xlabel('IoT devices (10 fog nodes)'); ax[0].set_ylabel('Mean latency (ms)')
    ax[1].set_xlabel('IoT devices (10 fog nodes)'); ax[1].set_ylabel('Task success rate (%)')
    ax[1].legend(frameon=False, fontsize=6)
    [a.set_title(f'({chr(97 + i)})', fontsize=8, loc='left') for i, a in enumerate(fig.axes)]; fig.tight_layout(); fig.savefig(f'{OUT}/Fig_scalability.png'); plt.close(fig)


if __name__ == '__main__':
    import sys
    for f in sys.argv[1:]:
        globals()['fig_' + f]()
        print('ok', f)
