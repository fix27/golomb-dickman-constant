"""Cost of E1(u) via arb.ei(-u) and via hypgeom_u(1,1,u), at production precision."""
import time, math
import golomb_dickman_30 as m
from flint import arb, ctx

D = 105000
pl = m.make_plan(D, 30)
Eb = pl["Ebits"]
gamma_hi = None


def log2_arb(x):
    v = abs(x)
    if float(v) == 0.0 and v.rad() == 0:
        return float("-inf")
    s = 0
    for _ in range(1000):
        f = float(v)
        if f != 0.0 and 1e-200 < f < 1e200:
            return math.log2(f) + s
        if f == 0.0:
            v = v * arb(2) ** 1024
            s -= 1024
        else:
            v = v * arb(2) ** -1024
            s += 1024
    return float("nan")


print(" u       P      thr    | ei(-u)   U(1,1,u) | rad(e1)   rad(e1_U) | overlap")
for uu in (1.0, 3.0, 10.0, 100.0, 1000.0, 2000.0, 5000.0, 10000.0, 20000.0, 45000.0, 100000.0):
    k = int(round(m.solve_t(math.log(uu), 0.0, 40.0) / pl["h"]))
    xf, uf, lng = m._est(k, pl)
    if not (math.isfinite(uf) and math.isfinite(xf)):
        print("u=%g skipped" % uu)
        continue
    need = Eb * math.log(2) + lng + 2.0
    P = max(64, int(need / math.log(2)) + int(math.log2(uf + 2.0)) + 64)
    thr = int(need / math.log(2)) + 4
    Q = thr + 64
    ctx.prec = max(Q, 128)
    t0 = time.perf_counter()
    e1a = -arb.ei(-arb(uf))
    ta = time.perf_counter() - t0
    t0 = time.perf_counter()
    e1b = (-arb(uf)).exp() * arb.hypgeom_u(arb(1), arb(1), arb(uf))
    tb = time.perf_counter() - t0
    ov = not (e1a.upper() < e1b.lower() or e1b.upper() < e1a.lower())
    print("%7.0f %8d %7d | %7.2f  %8.2f | %8.0f  %11.0f | %s"
          % (uu, P, thr, ta, tb, log2_arb(e1a.rad()), log2_arb(e1b.rad()), ov), flush=True)
