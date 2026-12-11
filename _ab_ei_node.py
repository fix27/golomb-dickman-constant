"""Node-level A/B: series_S vs S = u - gamma - ln u - E1(u) via arb.ei."""
import time, math
import golomb_dickman_30 as m
from flint import arb, ctx

D = 105000
pl = m.make_plan(D, 30)
Eb = pl["Ebits"]
LN2 = math.log(2)
_gamma = None


def log2a(x):
    """floor(log2(|x|)) by bisection on powers of two (exact comparisons)."""
    x = abs(x)
    if float(x) == 0.0 and x.rad() == 0:
        return None
    lo, hi = -420000, 420000
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if x >= arb(2) ** mid:
            lo = mid
        else:
            hi = mid
    return lo


def s_via_ei(u, thr_bits):
    global _gamma
    Q = thr_bits + 96
    with m._prec(ctx.prec):
        ctx.prec = Q
        e1 = -arb.ei(-u)
        if _gamma is None:
            _gamma = -arb.digamma(arb(1))
        return u - _gamma - u.log() - e1


print("   u      P      Pv  | series  ei     ratio | rad_ser rad_ei (need <= -%d) | overlap" % Eb)
for uu in (1.0, 3.0, 10.0, 30.0, 100.0, 300.0, 1000.0, 2000.0, 5000.0, 10000.0, 20000.0, 30000.0, 45000.0):
    k = int(round(m.solve_t(math.log(uu), 0.0, 40.0) / pl["h"]))
    xf, uf, lng = m._est(k, pl)
    if not (math.isfinite(uf) and math.isfinite(xf)):
        print("u=%g skipped" % uu)
        continue
    need = Eb * LN2 + lng + 2.0
    P = max(64, int(need / LN2) + int(math.log2(uf + 2.0)) + 64)
    thr = int(need / LN2) + 4
    Pv = P + (int(uf / LN2) + 16 if uf > 1 else 0)
    m.ctx.prec = P
    em, u = m._mk_u(k, pl)

    t0 = time.perf_counter()
    g1 = m.node_ball(k, pl, force="series")
    t1 = time.perf_counter() - t0

    t0 = time.perf_counter()
    S = s_via_ei(u, thr)
    ctx.prec = Pv
    expo = -2 * u + S
    g2 = m.get_EG(Pv) * u * u * (1 + em) * expo.exp()
    t2 = time.perf_counter() - t0

    ov = not (g1.upper() < g2.lower() or g2.upper() < g1.lower())
    ok1 = g1.rad() < m.pow2_ball(-Eb)
    ok2 = g2.rad() < m.pow2_ball(-Eb)
    print("%7.0f %7d %7d | %6.2f %6.2f %5.2fx | %6s %6s ok=%s/%s | %s"
          % (uu, P, Pv, t1, t2, t1 / t2, log2a(g1.rad()), log2a(g2.rad()), ok1, ok2, ov), flush=True)
