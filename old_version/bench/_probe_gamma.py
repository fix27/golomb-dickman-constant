"""Is arb.ei tight at production precision, and can gamma be extracted from the
identity gamma = u0 - ln u0 + ei(-u0) - S_series(u0)?  Read-only probe."""
import time, math
import golomb_dickman_31 as m
from flint import arb, ctx


def l2rad(x):
    """log2 of the radius by exact bisection; None when the radius is 0."""
    r = x.rad()
    if r == 0:
        return None
    lo, hi = -1 << 20, 1 << 20
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if r <= arb(2) ** mid:
            hi = mid
        else:
            lo = mid
    return hi


Q = 360000
ctx.prec = Q
print("Q=%d" % Q)
for uu in (1.0, 10.0, 2000.0, 20000.0):
    t0 = time.perf_counter()
    e = -arb.ei(-arb(uu))
    dt = time.perf_counter() - t0
    print("  ei(-%6.0f): %6.2f s  log2 rad = %s" % (uu, dt, l2rad(e)), flush=True)

t0 = time.perf_counter()
dg = -arb.digamma(arb(1))
print("  -digamma(1): %6.2f s  log2 rad = %s" % (time.perf_counter() - t0, l2rad(dg)),
      flush=True)

# gamma extracted with one rigorous series_S evaluation
u0 = 10.0
thr = Q
ctx.prec = Q
u = arb(u0)
t0 = time.perf_counter()
S0, rem0 = m.series_S(u, u0, math.log(u0) + 1.0 / u0, thr)
dt = time.perf_counter() - t0
print("  series_S(u=10, thr=%d): %.2f s  log2 rem = %s  log2 rad = %s"
      % (thr, dt, l2rad(arb(0, rem0)), l2rad(S0)), flush=True)
g_ext = u - u.log() + (-arb.ei(-u)) - S0
print("  gamma extracted: log2 rad = %s" % (l2rad(g_ext),))
print("  contains the 10k-bit digamma ball?      %s"
      % (not (g_ext.upper() < dg.lower() or dg.upper() < g_ext.lower())))
print("  gamma_lo..hi mid = %s" % (g_ext.mid(),))

# end-to-end: node value with the extracted gamma vs the series route
D = 105000
pl = m.make_plan(D, 30)
Eb = pl["Ebits"]
LN2 = math.log(2.0)
for uu in (1.0, 10.0, 2000.0, 20000.0, 45000.0):
    k = int(round(m.solve_t(math.log(uu), 0.0, 40.0) / pl["h"]))
    xf, uf, lng = m._est(k, pl)
    need = Eb * LN2 + lng + 2.0
    P = max(64, int(need / LN2) + int(math.log2(uf + 2.0)) + 64)
    thr_bits = int(need / LN2) + 4
    m.ctx.prec = P
    em, ub = m._mk_u(k, pl)
    t0 = time.perf_counter()
    with m._prec(ctx.prec):
        ctx.prec = thr_bits + 96
        e1 = -arb.ei(-ub)
        S = ub - g_ext - ub.log() - e1
        Pv = P + (int(uf / LN2) + 16 if uf > 1 else 0)
        ctx.prec = Pv
        g = m.get_EG(Pv) * ub * ub * (1 + em) * (-2 * ub + S).exp()
    dt = time.perf_counter() - t0
    ref = m.node_ball(k, pl, force="series")
    ov = not (g.upper() < ref.lower() or ref.upper() < g.lower())
    print("  u=%6.0f thr=%6d ei-node %6.2f s  rad_ok=%s  overlap=%s"
          % (uu, thr_bits, dt, g.rad() < m.pow2_ball(-Eb), ov), flush=True)
