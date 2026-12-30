"""Batch-stepped discrete-event simulation of the IoT-fog framework.

One run = one seed. Workload, node classes, malicious-node placement, failure
and outage schedules and all per-task random draws are generated from the
seed only, so every method sees identical conditions (common random numbers).
"""
import json
import time
import numpy as np
import sched as K
FB=[]; DISP=[]; BN=[]

NODE_CLASSES = {  # MIPS, P_idle W, P_max W, memory MB
    'small':  (2000.0, 5.0, 15.0, 2048.0),
    'medium': (4000.0, 25.0, 85.0, 4096.0),
    'large':  (8000.0, 60.0, 240.0, 8192.0),
}

DEFAULT = dict(
    n_nodes=10, n_devices=100, rate=0.5, horizon=300.0, dt=0.5,
    hetero=True, class_mix=(0.4, 0.4, 0.2),
    cyc=(100.0, 1000.0),          # MI per task
    data_kb=(10.0, 500.0),        # KB per task
    mem_mb=(64.0, 512.0),
    deadline=(0.5, 2.0),          # s after arrival
    lat_ms=(2.0, 20.0), bw_mbps=(10.0, 100.0),
    e_bit=50e-9,                  # J per transmitted bit
    mal_frac=0.2, p_bad=0.6, onoff_period=20.0, p_detect=0.9, p_forge=0.3,
    mtbf=300.0, mttr=30.0, outage_every=120.0, outage_len=5.0,
    hb=0.5, hb_miss=3, epoch=5.0,
    commit_delay=None,            # array of samples (s); None -> instant
    alpha=0.7, betas=(0.4, 0.3, 0.3), tmin=0.45, t0=0.6,
    weights=(0.25, 0.20, 0.20, 0.20, 0.15),
    N=20, K=100, rho=0.2, nbounds=50,
    fb_noise=0.1,
)

METHODS = {
    # name: (scheduler, uses_trust, fault_handling, trust_kind)
    'Proposed':        ('hybrid', True, True, 'fabric'),
    'TDO-only':        ('tdo', True, True, 'fabric'),
    'POA-only':        ('poa', True, True, 'fabric'),
    'PSO':             ('pso', True, True, 'fabric'),
    'No-trust':        ('hybrid', False, True, None),
    'No-FH':           ('hybrid', True, False, 'fabric'),
    'Instant-trust':   ('hybrid', True, True, 'instant'),
    'HETS-style':      ('ga', False, False, None),
    'PreLoFT-style':   ('greedy', False, True, None),
    'TrustFog-style':  ('greedy', True, False, 'beta'),
    'Proposed(as-specified)': ('hybrid', True, True, 'fabric'),
    'Proposed-v2': ('hybrid', True, True, 'fabric'),
    'Proposed-v2-noFH': ('hybrid', True, False, 'fabric'),
    'Proposed-v2-noTrust': ('hybrid', False, True, None),
    'TDO-only-v2': ('tdo', True, True, 'fabric'),
    'POA-only-v2': ('poa', True, True, 'fabric'),
    'PSO-v2': ('pso', True, True, 'fabric'),
    'Proposed-v2-noPenalty': ('hybrid', True, True, 'fabric'),
}
MODE = {'hybrid': 0, 'tdo': 1, 'poa': 2, 'pso': 3, 'ga': 4}


def gen_world(seed, p):
    rng = np.random.default_rng(seed)
    m = p['n_nodes']
    if p['hetero']:
        cls = rng.choice(list(NODE_CLASSES), size=m, p=p['class_mix'])
        lat = rng.uniform(*p['lat_ms'], m) / 1000.0
        bw = rng.uniform(*p['bw_mbps'], m) * 1e6
    else:
        cls = np.array(['medium'] * m)
        lat = np.full(m, np.mean(p['lat_ms']) / 1000.0)
        bw = np.full(m, np.mean(p['bw_mbps']) * 1e6)
    mips = np.array([NODE_CLASSES[c][0] for c in cls])
    pidle = np.array([NODE_CLASSES[c][1] for c in cls])
    pmax = np.array([NODE_CLASSES[c][2] for c in cls])
    mem = np.array([NODE_CLASSES[c][3] for c in cls])
    edyn = (pmax - pidle) / mips      # J per MI
    nmal = int(round(p['mal_frac'] * m))
    mal = np.zeros(m, bool)
    mal[rng.choice(m, nmal, replace=False)] = True
    behav = rng.choice(['bad', 'drop', 'onoff'], size=m)
    phase = rng.uniform(0, p['onoff_period'] * 2, m)
    # tasks
    lam = p['n_devices'] * p['rate']
    nt = rng.poisson(lam * p['horizon'])
    arr = np.sort(rng.uniform(0, p['horizon'], nt))
    tasks = dict(
        arr=arr,
        cyc=rng.uniform(*p['cyc'], nt),
        dbits=rng.uniform(*p['data_kb'], nt) * 8e3,
        mem=rng.uniform(*p['mem_mb'], nt),
        dl=arr + rng.uniform(*p['deadline'], nt),
        u_bad=rng.random(nt), u_det=rng.random(nt), u_forge=rng.random(nt),
    )
    # failures and outages per node
    fails = []
    for j in range(m):
        t = rng.exponential(p['mtbf']) if p['mtbf'] else np.inf
        while t < p['horizon']:
            d = rng.exponential(p['mttr'])
            fails.append((t, t + d, j, 'crash'))
            t = t + d + rng.exponential(p['mtbf'])
        if p['outage_every']:
            t = rng.exponential(p['outage_every'])
            while t < p['horizon']:
                fails.append((t, t + p['outage_len'], j, 'outage'))
                t += p['outage_len'] + rng.exponential(p['outage_every'])
    fails.sort()
    fbn = rng.normal(0, p['fb_noise'], (int(p['horizon'] / p['epoch']) + 2, m))
    cd = rng.integers(0, 1 << 30, 100000)
    probe = rng.random((int(p['horizon'] / p['epoch']) + 2, m))
    return dict(m=m, cls=cls, lat=lat, bw=bw, mips=mips, pidle=pidle, pmax=pmax, mem=mem,
                edyn=edyn, mal=mal, behav=behav, phase=phase, tasks=tasks, fails=fails,
                fbn=fbn, cdraw=cd, probe=probe, hb_phase=rng.uniform(0, p['hb'], m))


def malicious_active(W, j, t, p):
    if not W['mal'][j]:
        return False
    if W['behav'][j] != 'onoff':
        return True
    return ((t + W['phase'][j]) // p['onoff_period']) % 2 == 0


def run(method, seed, p, return_trace=False):
    sch, use_trust, fh, tkind = METHODS[method]
    if '-v2' not in method:
        # deadline penalty and fast reassignment belong to the revised (v2) design only
        p = dict(p, gamma=0.0, fh_greedy=False)
    elif method.endswith('-noPenalty'):
        p = dict(p, gamma=0.0)  # ablation: revised design without the deadline penalty
    W = gen_world(seed, p)
    m = W['m']; T = W['tasks']; nt = len(T['arr'])
    dt = p['dt']; H = p['horizon']
    w = np.array(p['weights'], float)
    if not use_trust:
        w = w.copy(); w[3] = 0.0; w /= w.sum()
    if sch == 'ga':  # HETS-style objective: makespan and energy only
        w = np.array([0.0, 0.5, 0.5, 0.0, 0.0])
    free = np.zeros(m)
    # node status over time
    down_until = np.full(m, -1.0)       # crash/outage end
    down_kind = [''] * m
    down_since = np.full(m, -1.0)
    detected = np.zeros(m, bool)
    committed = np.full(m, p['t0'])    # authoritative trust used by scheduler
    pending = []                        # (commit_time, node, value)
    beta_s = np.ones(m); beta_f = np.ones(m)
    ev_ok = np.zeros(m); ev_n = np.zeros(m); ev_forge_ok = np.zeros(m); ev_forge_n = np.zeros(m)
    fi = 0; fails = W['fails']
    # task state
    status = np.zeros(nt, np.int8)      # 0 waiting,1 assigned,2 done-ok,3 done-bad,4 lost
    fin = np.full(nt, np.inf)           # completion time of the copy that counts
    node_of = np.full(nt, -1)
    exp_fin = np.full(nt, np.inf)
    migrated = np.zeros(nt, bool)
    mig_t0 = np.full(nt, np.nan)
    neg_seen = np.zeros(nt, bool)
    recov = []                          # (fail_time, completion of reassigned task)
    reassign_n = 0; reassign_ok = 0
    inflight = [[] for _ in range(m)]   # task ids per node
    busy = np.zeros(m)
    queue = []
    next_task = 0
    epoch_next = p['epoch']; ep_idx = 0
    cmat = np.zeros((2, 2), np.int64)   # [truth mal?][classified untrusted?]
    cmat_first = np.zeros((2, 2), np.int64)  # the same, first epoch only (all nodes still hold the initial trust)
    crash_reset = np.zeros(m, bool)     # node restarts with an empty queue when it returns
    sent_dead = 0                       # tasks dispatched to a crashed node before the crash was detected
    abandoned = 0                       # requeued tasks dropped because they could no longer meet their deadline
    detect_delays = []
    sched_time = 0.0; n_dec = 0; n_infeasible = 0
    cd = p['commit_delay']; cdi = 0
    seed_alg = seed * 7919
    t = 0.0
    while t < H + 3.0:
        t = round(t + dt, 6)
        # ---- failure / outage events starting before t
        while fi < len(fails) and fails[fi][0] <= t:
            s, e, j, kind = fails[fi]; fi += 1
            if e <= down_until[j]:
                continue
            down_until[j] = e; down_kind[j] = kind; down_since[j] = s
            if kind == 'crash':
                keep = []
                for k in inflight[j]:
                    if status[k] == 1 and fin[k] > s:
                        status[k] = 4  # lost with the node
                    else:
                        keep.append(k)  # finished before the crash
                inflight[j] = keep
                # The scheduler's view of the node (free[j]) is left unchanged:
                # it learns of the crash only through missed heartbeats or
                # overdue results. The queue is reset when the node returns.
                crash_reset[j] = True
            else:  # outage: results held until link returns
                for k in inflight[j]:
                    if status[k] == 1 and fin[k] > s:
                        fin[k] = max(fin[k], e)
        # ---- heartbeat detection / recovery
        for j in range(m):
            if crash_reset[j] and down_until[j] <= t:
                free[j] = down_until[j]; crash_reset[j] = False
            is_down = down_until[j] > t and down_since[j] <= t
            if is_down and not detected[j]:
                det_t = down_since[j] + p['hb'] * p['hb_miss'] + W['hb_phase'][j]
                if det_t <= t:
                    detected[j] = True
                    detect_delays.append(det_t - down_since[j])
            if not is_down and detected[j]:
                detected[j] = False
        # fault handling: an unfinished task is requeued when its node has been
        # declared failed (missed heartbeats) or when its result is overdue by
        # 0.5 s, whichever comes first. A task is requeued at most once.
        if fh:
            unfinished = ((status == 4) | ((status == 1) & (fin > t))) & (node_of >= 0)
            cand = np.nonzero(unfinished & ((exp_fin + 0.5 < t) | detected[np.maximum(node_of, 0)]))[0]
            for k in cand:
                if T['dl'][k] > t and not migrated[k]:
                    j = node_of[k]
                    if status[k] == 1 and fin[k] == np.inf and not neg_seen[k]:
                        # the result never came back (dropped task): this is negative
                        # evidence against the node whether or not the task is requeued
                        neg_seen[k] = True; ev_n[j] += 1
                        if tkind == 'beta':
                            beta_f[j] += 1
                    migrated[k] = True; reassign_n += 1
                    if k in inflight[j]:
                        inflight[j].remove(k)  # the original copy is abandoned
                    mig_t0[k] = down_since[j] if status[k] == 4 else exp_fin[k]
                    status[k] = 0; fin[k] = np.inf
                    queue.append(k)
        # ---- complete tasks
        for j in range(m):
            keep = []
            for k in inflight[j]:
                if fin[k] <= t:
                    bad = malicious_active(W, j, fin[k], p) and W['behav'][j] in ('bad', 'onoff') and T['u_bad'][k] < p['p_bad']
                    drop = W['mal'][j] and W['behav'][j] == 'drop' and T['u_bad'][k] < p['p_bad']
                    if drop:
                        fin[k] = np.inf  # never returns
                        continue
                    status[k] = 3 if bad else 2
                    detected_bad = bad and T['u_det'][k] < p['p_detect']
                    ev_n[j] += 1
                    ev_ok[j] += 0 if detected_bad else 1
                    if tkind == 'beta':
                        if detected_bad: beta_f[j] += 1
                        else: beta_s[j] += 1
                    ev_forge_n[j] += 1
                    forged = W['mal'][j] and T['u_forge'][k] < p['p_forge']
                    ev_forge_ok[j] += 0 if forged else 1
                else:
                    keep.append(k)
            inflight[j] = keep
        # overdue results (dropped tasks) count once as negative evidence
        od = np.nonzero((status == 1) & (fin == np.inf) & (exp_fin + 0.5 < t) & ~neg_seen)[0]
        for k in od:
            neg_seen[k] = True
            j = node_of[k]
            ev_n[j] += 1
            if tkind == 'beta':
                beta_f[j] += 1
        # ---- trust epoch: build evidence, submit update transactions
        if t >= epoch_next:
            thr_p = p['tmin'] if tkind != 'beta' else 0.5
            for j in range(m):
                if ev_n[j] == 0 and use_trust and committed[j] < thr_p and not detected[j]:
                    # monitoring probe sent to an excluded node
                    u = W['probe'][ep_idx % len(W['probe']), j]
                    bad = malicious_active(W, j, t, p) and u < p['p_bad'] * p['p_detect']
                    ev_n[j] = 1; ev_ok[j] = 0 if bad else 1
                    ev_forge_n[j] = 1; ev_forge_ok[j] = 0 if (W['mal'][j] and u < p['p_forge']) else 1
                    if tkind == 'beta':
                        if bad: beta_f[j] += 1
                        else: beta_s[j] += 1
                if ev_n[j] == 0:
                    continue
                R = ev_ok[j] / ev_n[j]
                V = ev_forge_ok[j] / max(ev_forge_n[j], 1)
                truth = 1.0 - (p['p_bad'] if malicious_active(W, j, t, p) else 0.0)
                F = float(np.clip(truth + W['fbn'][ep_idx % len(W['fbn']), j], 0, 1))
                if tkind in ('fabric', 'instant'):
                    newv = p['alpha'] * committed[j] + (1 - p['alpha']) * (p['betas'][0] * R + p['betas'][1] * V + p['betas'][2] * F)
                    if tkind == 'fabric' and cd is not None:
                        delay = cd[W['cdraw'][cdi % len(W['cdraw'])] % len(cd)]; cdi += 1
                    else:
                        delay = 0.0
                    pending.append((t + delay, j, newv))
                elif tkind == 'beta':
                    beta_s[j] *= 0.9; beta_f[j] *= 0.9  # forgetting for on-off
                    pending.append((t + (cd[W['cdraw'][cdi % len(W['cdraw'])] % len(cd)] if cd is not None else 0.0), j, beta_s[j] / (beta_s[j] + beta_f[j])))
                    cdi += 1
                ev_ok[j] = ev_n[j] = ev_forge_ok[j] = ev_forge_n[j] = 0
            # classification snapshot (only methods with trust)
            if use_trust:
                thr = p['tmin'] if tkind != 'beta' else 0.5
                for j in range(m):
                    cmat[int(W['mal'][j]), int(committed[j] < thr)] += 1
                    if ep_idx == 0:
                        cmat_first[int(W['mal'][j]), int(committed[j] < thr)] += 1
            epoch_next += p['epoch']; ep_idx += 1
        # commit pending trust updates
        if pending:
            keep = []
            for (ct, j, v) in pending:
                if ct <= t:
                    committed[j] = v
                else:
                    keep.append((ct, j, v))
            pending = keep
        # ---- new arrivals
        while next_task < nt and T['arr'][next_task] <= t and T['arr'][next_task] < H:
            queue.append(next_task); next_task += 1
        queue = [k for k in queue if T['dl'][k] > t]
        if not queue:
            continue
        # ---- eligibility
        avail = ~detected
        if use_trust:
            thr = p['tmin'] if tkind != 'beta' else 0.5
            elig = avail & (committed >= thr)
            # probe excluded honest-or-not nodes: they still receive monitoring probes
            # (modelled by keeping their evidence path open through probe tasks)
            FB_now = False
            if not elig.any():
                elig = avail.copy(); FB_now = True
            FB.append((t, FB_now, len(queue)))
        else:
            elig = avail.copy()
        if not elig.any():
            continue
        if p.get('fh_greedy') and fh:
            # Immediate reassignment: requeued tasks go, in deadline order, to the
            # eligible node with the earliest estimated completion time. With
            # fh_admit, a task whose earliest completion would miss its deadline
            # is abandoned instead of consuming capacity.
            mig = np.array([k for k in queue if migrated[k] and status[k] == 0], np.int64)
            if len(mig):
                mig = mig[np.argsort(T['dl'][mig])]
                left = W['mem'].copy()
                handled = set()
                for k in mig:
                    j = -1; f = np.inf
                    for jj in range(m):
                        if elig[jj] and left[jj] >= T['mem'][k]:
                            ready = t + W['lat'][jj] + T['dbits'][k] / W['bw'][jj]
                            ff = max(free[jj], ready) + T['cyc'][k] / W['mips'][jj]
                            if ff < f:
                                f = ff; j = jj
                    if j < 0:
                        continue  # no node can take it now: it stays in the queue
                    handled.add(int(k))
                    if p.get('fh_admit') and f > T['dl'][k]:
                        abandoned += 1
                        continue  # cannot meet its deadline any more
                    left[j] -= T['mem'][k]
                    free[j] = f
                    node_of[k] = j; status[k] = 1; exp_fin[k] = f; fin[k] = f
                    if use_trust: DISP.append((t, FB_now, bool(W['mal'][j])))
                    if down_until[j] > t and down_since[j] <= t and down_kind[j] == 'crash':
                        status[k] = 4; fin[k] = np.inf; sent_dead += 1  # node is down, not yet detected
                        continue
                    if down_until[j] > t and down_since[j] <= t and down_kind[j] == 'outage':
                        fin[k] = max(f, down_until[j])
                    busy[j] += T['cyc'][k] / W['mips'][j]
                    inflight[j].append(k); recov.append(k)
                queue = [k for k in queue if k not in handled]
            if not queue:
                continue
        idx = np.array(queue, np.int64)
        idx = idx[np.argsort(T['dl'][idx])]  # earliest deadline first
        mem_avail = W['mem'].copy()
        # batch admission: admit tasks (EDF order) while they fit the memory of
        # the eligible nodes; the rest wait for the next decision
        cap = 0.9 * mem_avail[elig].sum()
        cm = np.cumsum(T['mem'][idx])
        idx = idx[cm <= cap]
        if len(idx) == 0:
            continue
        x = np.empty(len(idx), np.int64)
        trust_vec = committed if use_trust else np.ones(m)
        t0 = time.perf_counter(); BN.append(len(idx))
        if sch == 'greedy':
            ok = K.greedy(elig, mem_avail, T['mem'][idx], t, T['cyc'][idx], T['dbits'][idx], W['lat'], W['bw'], W['mips'], free, x)
        else:
            sx = np.full(len(idx), -1, np.int64)
            if p.get('seeded'):
                if not K.greedy(elig, mem_avail, T['mem'][idx], t, T['cyc'][idx], T['dbits'][idx], W['lat'], W['bw'], W['mips'], free, sx):
                    sx[:] = -1
            ok, _ = K.schedule(MODE[sch], (seed_alg + n_dec) % (2**31), p['N'], p['K'], p['rho'], w, elig, mem_avail,
                               T['mem'][idx], t, T['arr'][idx], T['cyc'][idx], T['dbits'][idx], W['lat'], W['bw'],
                               W['mips'], free, W['edyn'], p['e_bit'], trust_vec, dt, p['nbounds'], x, sx, T['dl'][idx], float(p.get('gamma', 0.0)))
        sched_time += time.perf_counter() - t0; n_dec += 1
        if not ok and len(idx) > 1:
            # packing failed: retry once with the first half of the batch
            idx = idx[:len(idx) // 2]; x = x[:len(idx)]
            if sch == 'greedy':
                ok = K.greedy(elig, mem_avail, T['mem'][idx], t, T['cyc'][idx], T['dbits'][idx], W['lat'], W['bw'], W['mips'], free, x)
            else:
                ok, _ = K.schedule(MODE[sch], (seed_alg + n_dec) % (2**31), p['N'], p['K'], p['rho'], w, elig, mem_avail,
                                   T['mem'][idx], t, T['arr'][idx], T['cyc'][idx], T['dbits'][idx], W['lat'], W['bw'],
                                   W['mips'], free, W['edyn'], p['e_bit'], trust_vec, dt, p['nbounds'], x, np.full(len(idx), -1, np.int64), T['dl'][idx], float(p.get('gamma', 0.0)))
        if not ok:
            n_infeasible += 1
            continue
        admitted = set(idx.tolist())
        queue = [k for k in queue if k not in admitted]
        for i, k in enumerate(idx):
            j = x[i]
            ready = t + W['lat'][j] + T['dbits'][k] / W['bw'][j]
            st = max(free[j], ready)
            f = st + T['cyc'][k] / W['mips'][j]
            free[j] = f
            node_of[k] = j; status[k] = 1; exp_fin[k] = f; fin[k] = f
            if use_trust: DISP.append((t, FB_now, bool(W['mal'][j])))
            # if the node is in an undetected outage, the result is held
            if down_until[j] > t and down_since[j] <= t and down_kind[j] == 'outage':
                fin[k] = max(f, down_until[j])
            elif down_until[j] > t and down_since[j] <= t and down_kind[j] == 'crash':
                status[k] = 4; fin[k] = np.inf; sent_dead += 1; continue  # node is down, not yet detected
            busy[j] += T['cyc'][k] / W['mips'][j]
            inflight[j].append(k)
            if migrated[k]:
                recov.append(k)
    # ---- metrics
    arrived = T['arr'] < H
    ok = (status == 2) & (fin <= T['dl']) & arrived
    done = ((status == 2) | (status == 3)) & arrived
    n_arr = int(arrived.sum())
    lat_done = (fin - T['arr'])[ok]
    uptime = np.full(m, H)
    for s, e, j, kind in fails:
        if kind == 'crash':
            uptime[j] -= max(0.0, min(e, H) - s)
    E_idle = float((W['pidle'] * uptime).sum())
    E_dyn = float(((W['pmax'] - W['pidle']) * np.minimum(busy, uptime)).sum())
    E_com = float((T['dbits'][done]).sum() * p['e_bit'])
    rec_times = [fin[k] - mig_t0[k] for k in recov if status[k] == 2 and fin[k] <= T['dl'][k] and np.isfinite(mig_t0[k])]
    res = dict(
        method=method, seed=seed,
        n_tasks=n_arr, n_success=int(ok.sum()),
        success_rate=100.0 * ok.sum() / max(n_arr, 1),
        corrupted_rate=100.0 * ((status == 3) & arrived).sum() / max(n_arr, 1),
        latency_ms=1000.0 * float(lat_done.mean()) if len(lat_done) else np.nan,
        latency_p95_ms=1000.0 * float(np.percentile(lat_done, 95)) if len(lat_done) else np.nan,
        energy_per_task_J=(E_idle + E_dyn + E_com) / max(ok.sum(), 1),
        dyn_energy_per_task_J=(E_dyn + E_com) / max(ok.sum(), 1),
        throughput_tps=ok.sum() / H,
        decision_ms=1000.0 * sched_time / max(n_dec, 1), infeasible_decisions=n_infeasible,
        reassigned=int((migrated & arrived).sum()), migration_success=100.0 * (migrated & ok).sum() / (migrated & arrived).sum() if (migrated & arrived).sum() else np.nan,
        recovery_time_s=float(np.mean(rec_times)) if rec_times else np.nan,
        detect_delay_s=float(np.mean(detect_delays)) if detect_delays else np.nan,
        TP=int(cmat[1, 1]), FN=int(cmat[1, 0]), FP=int(cmat[0, 1]), TN=int(cmat[0, 0]),
        TP_first=int(cmat_first[1, 1]), FP_first=int(cmat_first[0, 1]), sent_dead=int(sent_dead), abandoned=int(abandoned),
    )
    if use_trust and cmat.sum():
        tp, fn_, fp, tn = cmat[1, 1], cmat[1, 0], cmat[0, 1], cmat[0, 0]
        res['trust_accuracy'] = 100.0 * (tp + tn) / cmat.sum()
        res['precision'] = 100.0 * tp / (tp + fp) if tp + fp else np.nan
        res['recall'] = 100.0 * tp / (tp + fn_) if tp + fn_ else np.nan
    return res
