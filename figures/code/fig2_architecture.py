"""Fig. 2: operational architecture of the framework (redrawn 3 December 2026)."""
from figlib import *

W, H = 143.2, 67.0
fig, ax = canvas(7.16, 3.35, W, H)
cw, gap = 41.8, 8.2
xa, xb, xc = 0.7, 0.7 + cw + gap, 0.7 + 2 * (cw + gap)
TMIN = r'$T_{\min}$'
PT, PH = 66.0, 65.0   # panel top and height for the two tall panels


def column(x, title, col, rows):
    panel(ax, x, PT - PH, cw, PH, title, col, fs=7.6)
    y = PT - 5.4
    pos = []
    for (t, ls), h in rows:
        y -= h
        box(ax, x + 1.5, y, cw - 3.0, h, t, ls, fs=6.4)
        pos.append((y, h))
        y -= 1.75
    for (y1, h1), (y2, h2) in zip(pos[:-1], pos[1:]):
        arrow(ax, x + cw / 2, y1 - 0.15, x + cw / 2, y2 + h2 + 0.15, lw=0.7)
    return pos


column(xa, '(a) IoT data acquisition', COLS['iot'], [
    (('IoT devices', ['Sensors, monitors, controllers']), 8.6),
    (('Packet', ['Payload, metadata, timestamp,', 'packet identifier']), 10.6),
    (('Record preparation', ['SHA-512 digest and device signature', 'Payload stays off-chain']), 10.6),
    (('Mutual TLS 1.3', ['Certificates on both sides', 'AES-128-GCM records, 0-RTT disabled']), 10.6),
    (('Checks at the fog node', ['Identity, signature, digest,', 'freshness, replay']), 10.6),
])
pb = column(xb, '(b) Fog scheduling and fault handling', COLS['fog'], [
    (('Eligible nodes', ['Available, committed trust ' + r'$\geq$ ' + TMIN]), 8.6),
    (('Hybrid ITDO–POA search', ['Continuous vectors, feasibility-aware', 'decoder, TDO step and two POA steps']), 10.6),
    (('Objective', ['Latency, energy, makespan, imbalance,', 'trust, and a deadline-miss penalty']), 10.6),
    (('Dispatch and monitoring', ['Heartbeats every 0.5 s, overdue results']), 8.6),
    (('Reassignment', ['Unfinished tasks of a failed node go to', 'the earliest-completion eligible node', 'if the deadline can still be met']), 13.2),
])

# (c) permissioned transaction processing
ct, ch = PT, 30.6
panel(ax, xc, ct - ch, cw, ch, '(c) Transaction processing', COLS['chain'], sub='Hyperledger Fabric v2.5', fs=7.6)
steps = ['Endorse', 'Order', 'Validate', 'Commit']
subs = ['Execute\nchaincode', 'Raft\nservice', 'Policy,\nconflicts', 'Ledger\nstate']
sw = (cw - 3.0 - 3 * 1.5) / 4
sy = ct - 20.6
for i, (s, u) in enumerate(zip(steps, subs)):
    x = xc + 1.5 + i * (sw + 1.5)
    ax.add_patch(FancyBboxPatch((x, sy), sw, 12.0, boxstyle='round,pad=0.15,rounding_size=0.8', fc=BOX, ec=EDGE, lw=0.6))
    ax.text(x + sw / 2, sy + 9.3, s, ha='center', va='center', fontsize=6.5, weight='bold', color=INK)
    ax.text(x + sw / 2, sy + 4.2, u, ha='center', va='center', fontsize=6.0, color=SUB, linespacing=1.15)
    if i < 3:
        arrow(ax, x + sw + 0.15, sy + 6.0, x + sw + 1.35, sy + 6.0, lw=0.7)
ax.text(xc + cw / 2, ct - ch + 5.0, 'Only valid transactions change the ledger.\nA task record holds a digest and an outcome.',
        ha='center', va='center', fontsize=6.3, color=SUB, linespacing=1.2)

# (d) trust evaluation
dh = 30.6
dt = PT - PH + dh
panel(ax, xc, PT - PH, cw, dh, '(d) Trust evaluation', COLS['trust'], fs=7.6)
box(ax, xc + 1.5, dt - 14.0, cw - 3.0, 8.4, 'Monitoring service', ['Evidence from committed records only'], fs=6.4)
box(ax, xc + 1.5, dt - 29.0, cw - 3.0, 13.2, 'Separate trust-update transaction',
    ['Authorized caller, newer epoch', 'Exclusion flag below ' + TMIN + ', cleared by', 'a later update when trust recovers'], fs=6.4)
arrow(ax, xc + cw / 2, dt - 14.15, xc + cw / 2, dt - 15.65, lw=0.7)

# flows between panels
ym = pb[2][0] + pb[2][1] / 2
arrow(ax, xa + cw + 0.4, ym, xb - 0.4, ym)
ax.text(xa + cw + gap / 2, ym + 1.6, 'Task\ndata', ha='center', va='bottom', fontsize=6.0, color=FLOW, linespacing=1.1)
yr = sy + 6.0
arrow(ax, xb + cw + 0.4, yr, xc - 0.4, yr)
ax.text(xb + cw + gap / 2, yr + 1.6, 'Task\nrecords', ha='center', va='bottom', fontsize=6.0, color=FLOW, linespacing=1.1)
arrow(ax, xc + cw / 2, ct - ch - 0.3, xc + cw / 2, dt + 0.3)
ax.text(xc + cw / 2 + 1.2, (ct - ch + dt) / 2, 'Committed outcomes', ha='left', va='center', fontsize=6.3, color=FLOW)
yt = dt - 22.4
arrow(ax, xc - 0.4, yt, xb + cw + 0.4, yt)
ax.text(xb + cw + gap / 2, yt + 1.6, 'Committed\ntrust', ha='center', va='bottom', fontsize=6.0, color=FLOW, linespacing=1.1)
save(fig, 'Fig-2.png')
print('ok')
