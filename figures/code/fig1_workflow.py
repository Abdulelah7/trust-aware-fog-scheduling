"""Fig. 1: five-phase workflow of the framework (redrawn 3 December 2026)."""
from figlib import *

W, H = 143.2, 39.0
fig, ax = canvas(7.16, 1.95, W, H)
bw, gap, x0 = 25.4, 3.4, 0.9
xs = [x0 + i * (bw + gap) for i in range(5)]
py, ph = 9.0, 29.4             # layer panels
by, bh = 11.2, 20.6            # phase boxes

panel(ax, xs[0] - 0.6, py, bw + 1.2, ph, 'IoT layer', COLS['iot'], fs=7.6)
panel(ax, xs[1] - 0.6, py, bw + 1.2, ph, 'Fog layer', COLS['fog'], fs=7.6)
panel(ax, xs[2] - 0.6, py, 2 * bw + gap + 1.2, ph, 'Blockchain layer', COLS['chain'], fs=7.6)
panel(ax, xs[4] - 0.6, py, bw + 1.2, ph, 'Evaluation', COLS['eval'], fs=7.6)

phases = [
    ('Phase 1', 'Data acquisition', ['Mutual TLS 1.3', 'Digest and signature', 'Freshness and replay', 'checks']),
    ('Phase 2', 'Scheduling and fault handling', ['Eligible nodes only', 'Five objectives and a', 'deadline penalty', 'Reassignment after failures']),
    ('Phase 3', 'Transaction processing', ['Execute and endorse', 'Order (Raft)', 'Validate and commit', 'Task records']),
    ('Phase 4', 'Trust evaluation', ['Committed evidence', 'Separate trust-update', 'transaction', r'Threshold $T_{\min}$']),
    ('Phase 5', 'Performance evaluation', ['Fabric measurements', 'Security tests', 'Simulation with failures', 'and malicious nodes']),
]
for x, (pn, name, lines) in zip(xs, phases):
    ax.add_patch(FancyBboxPatch((x, by), bw, bh, boxstyle='round,pad=0.15,rounding_size=0.8', fc=BOX, ec=EDGE, lw=0.6))
    ax.text(x + 0.9, by + bh - 1.1, pn, ha='left', va='top', fontsize=6.9, weight='bold', color=INK)
    ax.text(x + 0.9, by + bh - 3.7, name, ha='left', va='top', fontsize=6.5, weight='bold', color=INK)
    ax.text(x + 0.9, by + bh - 6.9, '\n'.join(lines), ha='left', va='top', fontsize=6.5, color=SUB, linespacing=1.22)

ym = by + bh / 2
arrow(ax, xs[0] + bw + 0.3, ym, xs[1] - 0.3, ym)
arrow(ax, xs[1] + bw + 0.3, ym, xs[2] - 0.3, ym)
arrow(ax, xs[2] + bw + 0.3, ym, xs[3] - 0.3, ym)

# feedback: committed trust values from Phase 4 back to Phase 2
xa, xb, yf = xs[3] + bw / 2, xs[1] + bw / 2, 4.6
ax.plot([xa, xa, xb], [by - 0.3, yf, yf], color=FLOW, lw=0.9, solid_capstyle='round')
arrow(ax, xb, yf, xb, by - 0.3)
ax.text((xa + xb) / 2, yf - 0.8, 'Committed trust values decide which nodes are eligible', ha='center', va='top',
        fontsize=6.5, color=FLOW)
save(fig, 'Fig-1.png')
print('ok')
