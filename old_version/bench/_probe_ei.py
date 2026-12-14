"""Validate S = u - gamma - ln u - E1(u), E1(u) = -ei(-u), against series_S."""
import time, math
import mpmath as mp
import golomb_dickman_30 as m
from flint import arb, ctx

# --- 1. small-u identity check against the direct sum (mpmath) -------------
mp.mp.dps = 80
for uu in (3.7, 20.0, 137.0, 900.0):
    u = mp.mpf(uu)
    ref = mp.nsum(lambda k: (-u) ** k / (k * mp.factorial(k)), [2, mp.inf])
    mine = u - mp.euler - mp.log(u) - mp.e1(u)
    print("u=%7.1f  |series-ei|/|series| = %.2e" % (uu, abs(ref - mine) / abs(ref)))

# --- 2. production precision: compare with series_S ------------------------
D = 105000
pl = m.make_plan(D, 30)
gamma_hi = None


def s_via_ei(u_ball, thr_bits):
    """S = u - gamma - ln u - E1(u); returns (S, rem) with rem a strict bound."""
    global gamma_hi
    Q = thr_bits + 64 + int(math.log2(float(u_ball.upper()) + 2.0))
    with m._prec(ctx.prec):
        ctx.prec = Q
        e1 = -(-u_ball).exp() if False else None
        e1 = -arb.ei(-u_ball)
        if gamma_hi is None:
            gamma_hi = -arb.digamma(arb(1))
        g = gamma_hi
        S = u_ball - g - u_ball.log() - e1
        return S, S.rad()


for uu in (2000.0, 20000.0):
    k = int(round(m.solve_t(math.log(uu), 0.0, 40.0) / pl["h"]))
    xf, uf, lng = m._est(k, pl)
    Eb = pl["Ebits"]
    need = Eb * math.log(2) + lng + 2.0
    P = max(64, int(need / math.log(2)) + int(math.log2(uf + 2.0)) + 64)
    thr_bits = int(need / math.log(2)) + 4
    m.ctx.prec = P
    em, u = m._mk_u(k, pl)
    t0 = time.perf_counter()
    S, rem = s_via_ei(u, thr_bits)
    dt = time.perf_counter() - t0
    m.ctx.prec = P
    t0 = time.perf_counter()
    Sref, remref = m.series_S(u, uf, xf, thr_bits)
    dtref = time.perf_counter() - t0
    ov = not (S.upper() < Sref.lower() or Sref.upper() < S.lower())
    sc = arb(2) ** P
    lr = lambda r: math.log2(float(r * sc)) - P if float(r) > 0 else None
    print("u=%6.0f P=%d thr=%d | ei %.2fs | series %.2fs | overlap=%s | log2 rem ei=%s series=%s"
          % (uu, P, thr_bits, dt, dtref, ov, lr(rem), lr(remref)))
    # full node with the Ei-based S
    m.ctx.prec = P + (int(uf / math.log(2)) + 16 if uf > 1 else 0)
    expo = -2 * u + S + arb(0, rem)
    g = m.get_EG(m.ctx.prec) * u * u * (1 + em) * expo.exp()
    eps = m.pow2_ball(-Eb)
    print("       node rad < 2^-Eb ? %s   (rad=2^%.0f)" % (g.rad() < eps, lr(g.rad())))
