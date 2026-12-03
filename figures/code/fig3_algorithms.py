"""Fig. 3: workflow of Algorithms 1-3 and the implementation used to evaluate them
(redrawn 3 December 2026; this is Figure 3 of the original submission)."""
from figlib import *

W, H = 143.2, 68.0
fig, ax = canvas(7.16, 3.4, W, H)
aw, gap, rw = 30.6, 3.3, 40.4
xs = [0.7 + i * (aw + gap) for i in range(3)]
xr = xs[2] + aw + gap
TMIN = r'$T_{\min}$'
PT, PH = 67.0, 66.0


def algo(x, title, sub, col, steps):
    panel(ax, x, PT - PH, aw, PH, title, col, sub=sub, fs=7.6)
    n = len(steps)
    top, bot, g = PT - 8.2, PT - PH + 1.6, 1.9
    h = (top - bot - (n - 1) * g) / n
    y = top
    for i, s in enumerate(steps):
        y -= h
        box(ax, x + 1.4, y, aw - 2.8, h, None, s.split('\n'), fs=6.4, center=True, ls=1.18)
        if i < n - 1:
            arrow(ax, x + aw / 2, y - 0.15, x + aw / 2, y - g + 0.15, lw=0.7)
        y -= g


algo(xs[0], 'Algorithm 1', 'Data acquisition', COLS['iot'], [
    'Read and buffer\nsensor data',
    'Encode payload, metadata,\ntimestamp, identifier',
    'Compute SHA-512 digest\nand sign it',
    'Send over mutual TLS 1.3\n(0-RTT disabled)',
    'Fog node checks identity,\nsignature, freshness, replay',
    'Record the digest\non the ledger',
])
algo(xs[1], 'Algorithm 2', 'Trust evaluation', COLS['trust'], [
    'Collect evidence from\ncommitted records',
    'Submit a separate\ntrust-update transaction',
    'Endorse: check caller and\nepoch, compute new trust',
    'Order the transaction\n(Raft)',
    'Validate and commit, or\nleave trust unchanged',
    'Apply threshold ' + TMIN + ':\nexclude or reinstate',
])
algo(xs[2], 'Algorithm 3', 'Scheduling', COLS['fog'], [
    'Select eligible nodes\n(available, trust ' + r'$\geq$ ' + TMIN + ')',
    'Draw population and decode\nto feasible allocations',
    'TDO-inspired\npeer exploration',
    'POA-inspired prey exploration\nand local exploitation',
    'Dispatch the best\nfeasible allocation',
    'Monitor nodes and reassign\ntasks after failures',
])

panel(ax, xr, PT - PH, rw, PH, 'Implementation and evaluation', COLS['eval'], fs=7.6)
items = [
    ('Blockchain layer', ['Hyperledger Fabric v2.5.12', 'Go chaincode, Fabric Gateway SDK'], 11.0),
    ('Communication security', ['TLS 1.3 service in Python', 'OpenSSL 3.5'], 11.0),
    ('Fog layer', ['Discrete-event simulator', 'Python with Numba'], 11.0),
    ('Metrics', ['Task success rate, latency, energy', 'Trust accuracy, precision, recall',
                 'Recovery time, migration success', 'Throughput, commit latency,', 'ledger growth'], 19.6),
]
y = PT - 6.2
for t, ls, h in items:
    y -= h
    box(ax, xr + 1.5, y, rw - 3.0, h, t, ls, fs=6.4)
    y -= 1.7
save(fig, 'Fig_Algorithmic_Workflow.png')
print('ok')
