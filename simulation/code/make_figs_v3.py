"""Result figures of the final evaluation (v3 files). Same palette, markers and
hatches as before; fonts match the diagrams (TeX Gyre Termes)."""
import glob, sys
from matplotlib import font_manager
for f in glob.glob('/usr/share/texmf/fonts/opentype/public/tex-gyre/texgyretermes-*.otf'):
    font_manager.fontManager.addfont(f)
import make_figs as F
import matplotlib.pyplot as plt, numpy as np, pandas as pd, analyze as A
plt.rcParams.update({'font.family': 'TeX Gyre Termes', 'mathtext.fontset': 'stix', 'font.size': 8.5, 'axes.titlesize': 8.5,
                     'axes.labelsize': 8.5, 'legend.fontsize': 7.5, 'xtick.labelsize': 7.5, 'ytick.labelsize': 7.5})
R, OUT = F.R, F.OUT
F.LBL.update({'Proposed-v2': 'Proposed', 'Proposed-v2-noFH': 'Proposed w/o fault handling', 'Proposed-v2-noTrust': 'Proposed w/o trust'})
F.COL.update({'Proposed': '#84b9f3'})


def save(fig, name):
    fig.savefig(f'{OUT}/{name}')
    plt.close(fig)


def fig_main():
    d = pd.read_csv(f'{R}/v3main.csv'); s = A.summarize(d).set_index('method')
    ms = ['Proposed-v2', 'Proposed', 'TrustFog-style', 'PreLoFT-style']
    xl = ['Proposed', 'As first\nspecified', 'TrustFog-\nstyle', 'PreLoFT-\nstyle']
    col = ['#257de0', '#84b9f3', '#00b894', '#f47230']; hat = ['', '////', 'xxx', '....']
    mets = [('success_rate', 'Task success rate (%)'), ('latency_ms', 'Mean latency (ms)'), ('dyn_energy_per_task_J', 'Dynamic energy per task (J)')]
    fig, ax = plt.subplots(1, 3, figsize=(7.16, 2.05))
    for a, (m, lab) in zip(ax, mets):
        for i, me in enumerate(ms):
            a.bar(i, s.loc[me, m], 0.72, yerr=s.loc[me, m + '_ci95'], color=col[i], hatch=hat[i], edgecolor='white', linewidth=0.8,
                  error_kw=dict(lw=0.8, capsize=2, ecolor='#333'))
            a.text(i, s.loc[me, m] + s.loc[me, m + '_ci95'], f"{s.loc[me, m]:.1f}" if m == 'success_rate' else (f"{s.loc[me, m]:.0f}" if m == 'latency_ms' else f"{s.loc[me, m]:.2f}"),
                   ha='center', va='bottom', fontsize=7)
        a.set_xticks(range(len(ms))); a.set_xticklabels(xl, fontsize=7); a.set_ylabel(lab)
        if m == 'success_rate':
            a.set_ylim(70, 100)
    [a.set_title(f'({chr(97 + i)})', loc='left') for i, a in enumerate(fig.axes)]; fig.tight_layout(); save(fig, 'Fig_main_comparison.png')


def fig_fail():
    d = pd.read_csv(f'{R}/v3fail.csv'); s = A.summarize(d); s['mtbf'] = s.tag.str.replace('mtbf=', '').astype(float)
    fig, ax = plt.subplots(1, 2, figsize=(7.16, 2.05))
    for me in ['Proposed-v2', 'Proposed-v2-noFH', 'TrustFog-style', 'PreLoFT-style']:
        g = s[s.method == me].sort_values('mtbf'); rate = 3600.0 / g.mtbf
        ax[0].errorbar(rate, g.success_rate, yerr=g.success_rate_ci95, marker=F.MRK[me], color=F.COL[me] if me != 'Proposed-v2' else '#257de0', lw=1.8, ms=4, capsize=2, label=F.LBL[me],
                       ls='--' if me == 'Proposed-v2-noFH' else '-')
        if me in ('Proposed-v2', 'PreLoFT-style'):
            ax[1].errorbar(rate, g.migration_success, yerr=g.migration_success_ci95, marker=F.MRK[me], color=F.COL[me] if me != 'Proposed-v2' else '#257de0', lw=1.8, ms=4, capsize=2, label=F.LBL[me])
    for a in ax:
        a.set_xlabel('Failures per node per hour')
    ax[0].set_ylabel('Task success rate (%)'); ax[1].set_ylabel('Requeued tasks recovered (%)')
    ax[0].legend(frameon=False, fontsize=7); ax[1].legend(frameon=False, fontsize=7)
    [a.set_title(f'({chr(97 + i)})', loc='left') for i, a in enumerate(fig.axes)]; fig.tight_layout(); save(fig, 'Fig_failure_injection.png')


def fig_trust():
    d = pd.read_csv(f'{R}/v3trust.csv'); s = A.summarize(d)
    g = s[s.tag.str.startswith('tmin=')].copy(); g['tmin'] = g.tag.str.replace('tmin=', '').astype(float); g = g.sort_values('tmin')
    fig, ax = plt.subplots(1, 2, figsize=(7.16, 2.05))
    for m, c, mk, lab in [('trust_accuracy', '#257de0', 'o', 'Accuracy'), ('precision', '#f47230', 's', 'Precision'), ('recall', '#00b894', '^', 'Recall')]:
        ax[0].errorbar(g.tmin, g[m], yerr=g[m + '_ci95'], marker=mk, color=c, lw=1.8, ms=4, capsize=2, label=lab)
    ax[0].axvline(0.65, color='#9c9c9c', ls='--', lw=0.8)
    ax[0].set_xlabel('Trust threshold $T_{\\min}$'); ax[0].set_ylabel('Classification metric (%)'); ax[0].legend(frameon=False)
    h = s[s.tag.str.startswith('mal=')].copy(); h['mf'] = h.tag.str.replace('mal=', '').astype(float) * 100
    for me in ['Proposed-v2', 'TrustFog-style', 'Proposed-v2-noTrust', 'PreLoFT-style']:
        q = h[h.method == me].sort_values('mf')
        ax[1].errorbar(q.mf, q.success_rate, yerr=q.success_rate_ci95, marker=F.MRK[me], color=F.COL[me] if me != 'Proposed-v2' else '#257de0', lw=1.8, ms=4, capsize=2, label=F.LBL[me],
                       ls='--' if me == 'Proposed-v2-noTrust' else '-')
    ax[1].set_xlabel('Malicious fog nodes (%)'); ax[1].set_ylabel('Task success rate (%)'); ax[1].legend(frameon=False, fontsize=7)
    ax[1].set_xticks([10, 20, 30])
    [a.set_title(f'({chr(97 + i)})', loc='left') for i, a in enumerate(fig.axes)]; fig.tight_layout(); save(fig, 'Fig_trust_evaluation.png')


def fig_scale():
    """(a) devices grow with 10 fog nodes; (b) fog nodes grow with the devices (one node per 10 devices)."""
    d = pd.read_csv(f'{R}/v3scale_dev.csv'); s = A.summarize(d); s['dev'] = s.tag.str.replace('dev=', '').astype(int)
    e = pd.read_csv(f'{R}/v3scale_sys.csv'); q = A.summarize(e); q['dev'] = q.tag.str.extract(r'dev=(\d+)')[0].astype(int)
    fig, ax = plt.subplots(1, 2, figsize=(7.16, 2.05))
    for k, me in enumerate(['Proposed-v2', 'TrustFog-style', 'PreLoFT-style']):
        c = F.COL[me] if me != 'Proposed-v2' else '#257de0'
        off = (k - 1)  # small horizontal offset so that overlapping error bars stay readable
        g = s[s.method == me].sort_values('dev')
        ax[0].errorbar(g.dev + 3 * off, g.success_rate, yerr=g.success_rate_ci95, marker=F.MRK[me], color=c, lw=1.8, ms=4, capsize=2, label=F.LBL[me])
        h = q[q.method == me].sort_values('dev')
        ax[1].errorbar(h.dev + 9 * off, h.success_rate, yerr=h.success_rate_ci95, marker=F.MRK[me], color=c, lw=1.8, ms=4, capsize=2, label=F.LBL[me])
    ax[0].set_xlabel('IoT devices (10 fog nodes)'); ax[1].set_xlabel('IoT devices (one fog node per 10 devices)')
    ax[0].set_xticks([50, 100, 150, 200, 250, 300]); ax[1].set_xticks([100, 250, 500, 1000]); ax[1].set_xticklabels(['100', '250', '500', '1,000'])
    ax[0].set_ylim(0, 100); ax[1].set_ylim(80, 100)
    for a in ax:
        a.set_ylabel('Task success rate (%)')
    ax[0].legend(frameon=False, fontsize=7, loc='upper right'); ax[1].legend(frameon=False, fontsize=7, loc='lower left')
    [a.set_title(f'({chr(97 + i)})', loc='left') for i, a in enumerate(fig.axes)]; fig.tight_layout(); save(fig, 'Fig_scalability.png')


def fig_fabric():
    t = F.fig_fabric()  # redraws with the current rcParams into OUT


if __name__ == '__main__':
    for f in sys.argv[1:]:
        globals()['fig_' + f](); print('ok', f)
