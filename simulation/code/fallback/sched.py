"""Numba kernels: feasibility-aware decoder, objective evaluation and the
schedulers (hybrid ITDO-POA, TDO-only, POA-only, PSO, GA).

All formulas follow the revised manuscript (Section IV, Algorithm 3):
  - continuous search vector z in [1, m]^n, decoded task by task (deadline
    order) to the nearest eligible node index that still has memory for the
    task (ties -> lowest index); eligibility and memory are the only hard
    constraints;
  - TDO-inspired peer exploration, POA-inspired prey exploration and
    POA-inspired local exploitation, applied in sequence with strict-improvement
    acceptance (4*N*K fitness evaluations per decision);
  - J = w1*L^ + w2*E^ + w3*M^ + w4*(1-T) + w5*B^ + gamma*D, where L is the mean
    latency, E the dynamic energy of the decision (computation + transmission),
    M the makespan measured from the decision time, T the mean committed trust
    of the assigned nodes, B the standard deviation of the predicted node load
    over the horizon H, and D the fraction of tasks estimated to miss their
    deadline. L, E, M and B are min-max normalised with bounds taken from random
    feasible allocations drawn once per scheduling decision; gamma*D is added
    outside the normalisation (gamma = 0 reproduces the scheduler as first
    specified).
"""
import numpy as np
from numba import njit

INF = 1e18


@njit(cache=True)
def decode(z, elig, mem_avail, tmem, x):
    n = z.shape[0]
    m = elig.shape[0]
    left = mem_avail.copy()
    for i in range(n):
        best = -1
        bd = 1e18
        for j in range(m):
            if elig[j] and left[j] >= tmem[i]:
                d = abs(z[i] - (j + 1))
                if d < bd:
                    bd = d
                    best = j
        if best < 0:
            return False
        x[i] = best
        left[best] -= tmem[i]
    return True


@njit(cache=True)
def evaluate(x, t, arr, cyc, dbits, lat, bw, mips, free, edyn, ebit, trust, H, out, dl, gamma):
    """out = [L, E, M, T, B] for allocation x (tasks processed in index order)."""
    n = x.shape[0]
    m = free.shape[0]
    f = free.copy()
    for j in range(m):
        if f[j] < t:
            f[j] = t
    Ls = 0.0
    miss = 0.0
    E = 0.0
    M = 0.0
    T = 0.0
    for i in range(n):
        j = x[i]
        ready = t + lat[j] + dbits[i] / bw[j]
        st = f[j] if f[j] > ready else ready
        fin = st + cyc[i] / mips[j]
        f[j] = fin
        Ls += fin - arr[i]
        if fin > dl[i]:
            miss += 1.0
        E += cyc[i] * edyn[j] + dbits[i] * ebit
        if fin - t > M:
            M = fin - t
        T += trust[j]
    # capacity-normalised predicted utilisation over horizon H
    mu = 0.0
    for j in range(m):
        mu += (f[j] - t) / H
    mu /= m
    v = 0.0
    for j in range(m):
        d = (f[j] - t) / H - mu
        v += d * d
    out[0] = Ls / n
    out[1] = E
    out[2] = M
    out[3] = T / n
    out[4] = np.sqrt(v / m)
    out[5] = miss / n


@njit(cache=True)
def norm_fit(o, lo, hi, w, pen):
    F = 0.0
    for k in (0, 1, 2, 4):
        r = hi[k] - lo[k]
        v = (o[k] - lo[k]) / r if r > 0 else 0.0
        wk = w[k] if k < 3 else w[4]
        F += wk * v
    F += w[3] * (1.0 - o[3])
    F += pen * o[5]  # deadline-miss penalty, outside min-max normalisation
    return F


@njit(cache=True)
def phi(z, ctx_elig, mem_avail, tmem, t, arr, cyc, dbits, lat, bw, mips, free,
        edyn, ebit, trust, H, lo, hi, w, x, o, dl, gamma):
    if not decode(z, ctx_elig, mem_avail, tmem, x):
        return INF
    evaluate(x, t, arr, cyc, dbits, lat, bw, mips, free, edyn, ebit, trust, H, o, dl, gamma)
    return norm_fit(o, lo, hi, w, gamma)


@njit(cache=True)
def schedule(mode, seed, N, K, rho, w, elig, mem_avail, tmem, t, arr, cyc, dbits,
             lat, bw, mips, free, edyn, ebit, trust, H, nbounds, best_x, seed_x, dl, gamma):
    """mode: 0 hybrid ITDO-POA, 1 TDO-only, 2 POA-only, 3 PSO, 4 GA.
    Every mode receives the same budget of 4*N*K fitness evaluations.
    Returns (feasible, n_evals)."""
    np.random.seed(seed)
    n = arr.shape[0]
    m = elig.shape[0]
    x = np.empty(n, np.int64)
    o = np.empty(6)
    # ---- normalisation bounds from random feasible allocations
    lo = np.full(5, 1e18)
    hi = np.full(5, -1e18)
    zt = np.empty(n)
    got = 0
    for s in range(nbounds * 4):
        for i in range(n):
            zt[i] = 1.0 + np.random.random() * (m - 1)
        if decode(zt, elig, mem_avail, tmem, x):
            evaluate(x, t, arr, cyc, dbits, lat, bw, mips, free, edyn, ebit, trust, H, o, dl, gamma)
            for k in range(5):
                lo[k] = min(lo[k], o[k])
                hi[k] = max(hi[k], o[k])
            got += 1
            if got >= nbounds:
                break
    if got == 0:
        return False, 0
    # ---- population
    Z = np.empty((N, n))
    Fz = np.empty(N)
    for h in range(N):
        for i in range(n):
            Z[h, i] = 1.0 + np.random.random() * (m - 1)
        Fz[h] = phi(Z[h], elig, mem_avail, tmem, t, arr, cyc, dbits, lat, bw, mips, free, edyn, ebit, trust, H, lo, hi, w, x, o, dl, gamma)
    if seed_x[0] >= 0:  # optional heuristic seed: member 0 encodes the greedy allocation
        for i in range(n):
            Z[0, i] = seed_x[i] + 1.0
        Fz[0] = phi(Z[0], elig, mem_avail, tmem, t, arr, cyc, dbits, lat, bw, mips, free, edyn, ebit, trust, H, lo, hi, w, x, o, dl, gamma)
    bi = np.argmin(Fz)
    bz = Z[bi].copy()
    bF = Fz[bi]
    evals = N
    prop = np.empty(n)
    budget = 4 * N * K  # hybrid: T(1)+P1(2, prey incl.)+P2(1) per member -> exactly K iterations

    if mode <= 2:
        k = 0
        while evals < budget:
            for h in range(N):
                for stage in range(3):
                    # operator choice per mode
                    if mode == 0:
                        op = stage            # T, P1, P2
                    elif mode == 1:
                        op = 0                # TDO only
                    else:
                        op = 1 if stage < 2 else 2  # POA: P1, P1, P2
                        if stage == 1:
                            op = 2
                    if op == 0:
                        c = np.random.randint(0, N - 1)
                        if c >= h:
                            c += 1
                        I = 1 + np.random.randint(0, 2)
                        better = Fz[c] < Fz[h]
                        for i in range(n):
                            r = np.random.random()
                            if better:
                                prop[i] = Z[h, i] + r * (Z[c, i] - I * Z[h, i])
                            else:
                                prop[i] = Z[h, i] + r * (Z[h, i] - Z[c, i])
                    elif op == 1:
                        for i in range(n):
                            zt[i] = 1.0 + np.random.random() * (m - 1)
                        Fp = phi(zt, elig, mem_avail, tmem, t, arr, cyc, dbits, lat, bw, mips, free, edyn, ebit, trust, H, lo, hi, w, x, o, dl, gamma)
                        evals += 1
                        J = 1 + np.random.randint(0, 2)
                        for i in range(n):
                            v = np.random.random()
                            if Fp < Fz[h]:
                                prop[i] = Z[h, i] + v * (zt[i] - J * Z[h, i])
                            else:
                                prop[i] = Z[h, i] + v * (Z[h, i] - zt[i])
                    else:
                        fac = rho * (1.0 - min(k, K) / K)
                        for i in range(n):
                            s_ = np.random.random()
                            prop[i] = Z[h, i] + fac * (2 * s_ - 1) * Z[h, i]
                    for i in range(n):
                        prop[i] = min(float(m), max(1.0, prop[i]))
                    Fp2 = phi(prop, elig, mem_avail, tmem, t, arr, cyc, dbits, lat, bw, mips, free, edyn, ebit, trust, H, lo, hi, w, x, o, dl, gamma)
                    evals += 1
                    if Fp2 < Fz[h]:
                        Z[h] = prop
                        Fz[h] = Fp2
                        if Fp2 < bF:
                            bF = Fp2
                            bz = prop.copy()
            k += 1
    elif mode == 3:  # PSO
        V = np.zeros((N, n))
        P = Z.copy()
        PF = Fz.copy()
        while evals < budget:
            for h in range(N):
                for i in range(n):
                    V[h, i] = 0.7 * V[h, i] + 1.5 * np.random.random() * (P[h, i] - Z[h, i]) \
                        + 1.5 * np.random.random() * (bz[i] - Z[h, i])
                    Z[h, i] = min(float(m), max(1.0, Z[h, i] + V[h, i]))
                Fh = phi(Z[h], elig, mem_avail, tmem, t, arr, cyc, dbits, lat, bw, mips, free, edyn, ebit, trust, H, lo, hi, w, x, o, dl, gamma)
                evals += 1
                if Fh < PF[h]:
                    PF[h] = Fh
                    P[h] = Z[h].copy()
                    if Fh < bF:
                        bF = Fh
                        bz = Z[h].copy()
    else:  # GA (tournament, uniform crossover, Gaussian mutation, elitism 2)
        Zn = np.empty((N, n))
        while evals < budget:
            order = np.argsort(Fz)
            Zn[0] = Z[order[0]]
            Zn[1] = Z[order[1]]
            for h in range(2, N):
                a = np.random.randint(0, N); b = np.random.randint(0, N)
                pa = a if Fz[a] < Fz[b] else b
                a = np.random.randint(0, N); b = np.random.randint(0, N)
                pb = a if Fz[a] < Fz[b] else b
                for i in range(n):
                    g = Z[pa, i] if np.random.random() < 0.5 else Z[pb, i]
                    if np.random.random() < 0.1:
                        g += np.random.normal() * 0.1 * m
                    Zn[h, i] = min(float(m), max(1.0, g))
            Z[:] = Zn
            for h in range(N):
                Fz[h] = phi(Z[h], elig, mem_avail, tmem, t, arr, cyc, dbits, lat, bw, mips, free, edyn, ebit, trust, H, lo, hi, w, x, o, dl, gamma)
                evals += 1
                if Fz[h] < bF:
                    bF = Fz[h]
                    bz = Z[h].copy()
    if bF >= INF:
        return False, evals
    decode(bz, elig, mem_avail, tmem, best_x)
    return True, evals


@njit(cache=True)
def greedy(elig, mem_avail, tmem, t, cyc, dbits, lat, bw, mips, free, x):
    """Earliest-estimated-completion greedy (used by the PreLoFT-style and
    TrustFog-style baselines)."""
    n = cyc.shape[0]
    m = elig.shape[0]
    f = free.copy()
    left = mem_avail.copy()
    for j in range(m):
        if f[j] < t:
            f[j] = t
    for i in range(n):
        best = -1
        bt = 1e18
        for j in range(m):
            if elig[j] and left[j] >= tmem[i]:
                ready = t + lat[j] + dbits[i] / bw[j]
                st = f[j] if f[j] > ready else ready
                fin = st + cyc[i] / mips[j]
                if fin < bt:
                    bt = fin
                    best = j
        if best < 0:
            return False
        x[i] = best
        left[best] -= tmem[i]
        ready = t + lat[best] + dbits[i] / bw[best]
        st = f[best] if f[best] > ready else ready
        f[best] = st + cyc[i] / mips[best]
    return True
