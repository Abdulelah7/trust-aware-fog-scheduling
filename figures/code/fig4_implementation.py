"""Fig. 4: layered implementation used in the evaluation (redrawn; same style as Figs. 1-3)."""
from figlib import *

W, H = 143.2, 66.0
fig, ax = canvas(7.16, 3.3, W, H)
cw, gap = 41.8, 8.2
xs = [0.7 + i * (cw + gap) for i in range(3)]
PT, PH = 65.0, 64.0
TMIN = r'$T_{\min}$'


def column(x, title, sub, col, rows):
    panel(ax, x, PT - PH, cw, PH, title, col, sub=sub, fs=7.6)
    y = PT - 7.6
    pos = []
    for t, ls in rows:
        h = 4.6 + 2.75 * len(ls)
        y -= h
        box(ax, x + 1.5, y, cw - 3.0, h, t, ls, fs=6.4)
        pos.append((y, h))
        y -= 1.6
    return pos


pa = column(xs[0], 'IoT layer', 'Simulated devices, implemented TLS service', COLS['iot'], [
    ('Sensing and task generation', ['Poisson task arrivals', 'Size, data, memory, deadline']),
    ('Authenticated communication', ['Mutual TLS 1.3 (ECDSA P-256)', 'AES-128-GCM, 0-RTT disabled', 'Freshness and replay checks']),
    ('Record preparation', ['SHA-512 digest per packet', 'Device signature on the digest', 'Payloads kept off-chain']),
    ('Security tests', ['Untrusted certificate, tampering,', 'forged signature, replay, stale', 'and malformed packets']),
])
pf = column(xs[1], 'Fog layer', 'Discrete-event simulation', COLS['fog'], [
    ('Heterogeneous fog nodes', ['Small, medium, large classes', 'Linear power model (estimated)']),
    ('Trust-aware scheduler', ['Five objectives, deadline penalty', 'Eligible: committed trust ' + r'$\geq$ ' + TMIN, 'Hybrid ITDO–POA operators']),
    ('Fault handling', ['Heartbeat 0.5 s, 3 misses = failure', 'Overdue results', 'Reassignment of unfinished tasks']),
    ('Monitoring service', ['Evidence from committed records', 'Separate trust-update transactions', 'Probes for excluded nodes']),
])
pc = column(xs[2], 'Blockchain layer', 'Hyperledger Fabric v2.5.12', COLS['chain'], [
    ('Network', ['Org1 and Org2 peers', 'Three Raft orderers (crash-tolerant)']),
    ('Policies and identities', ['MAJORITY Endorsement', 'Per-organization CA and MSP', 'TLS on peer, orderer, client links']),
    ('Trust chaincode (Go)', ['RecordTask: digest, outcome', 'UpdateTrust: authorized, replay-safe', 'GetTrust: trust, exclusion flag']),
    ('Ledger', ['Task records, trust history', 'Evidence digests', 'Failed updates change nothing']),
])


def mid(p, i):
    return p[i][0] + p[i][1] / 2


def flow(x1, x2, y, label):
    arrow(ax, x1, y, x2, y)
    ax.text((x1 + x2) / 2, y + 1.5, label, ha='center', va='bottom', fontsize=6.0, color=FLOW, linespacing=1.1)


flow(xs[0] + cw + 0.4, xs[1] - 0.4, mid(pa, 1), 'Protected\ntask data')
flow(xs[2] - 0.4, xs[1] + cw + 0.4, mid(pf, 1), 'Committed\ntrust')
flow(xs[1] + cw + 0.4, xs[2] - 0.4, mid(pf, 2), 'Task\nrecords')
flow(xs[1] + cw + 0.4, xs[2] - 0.4, mid(pf, 3), 'Trust\nupdates')
save(fig, 'Fig-3.png')
print('ok')
