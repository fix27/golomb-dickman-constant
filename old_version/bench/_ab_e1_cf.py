"""A/B under the v31 engine: e1-series vs cf at large u (D=105000 plan).

Read-only, no artifacts.  `force="series"` runs the production engine, which
for v31 is the closed form S = u - gamma - ln u - E1(u).
"""
import sys, os, time, math
import golomb_dickman_31 as m

D = int(os.environ.get("D_PLAN", "105000"))
pl = m.make_plan(D, 30)
print("D=%d Ebits=%d cf_min_u=%.0f engine=%s"
      % (D, pl["Ebits"], m._heuristic_cf_min_u(D, 30), m.SERIES_ENGINE))
us = [float(x) for x in sys.argv[1:]] or [70000.0, 80000.0, 90000.0, 100000.0]
for uu in us:
    k = int(round(m.solve_t(math.log(uu), 0.0, 40.0) / pl["h"]))
    xf, uf, lng = m._est(k, pl)
    print("u_target=%9.0f k=%d u_est=%.3f" % (uu, k, uf), flush=True)
    res = {}
    for meth in ("series", "cf"):
        t0 = time.perf_counter()
        try:
            g = m.node_ball(k, pl, force=meth)
            res[meth] = time.perf_counter() - t0
            print("   %-6s %8.2f s  rad_ok=%s"
                  % (meth, res[meth], g.rad() < m.pow2_ball(-pl["Ebits"])), flush=True)
        except Exception as e:
            res[meth] = None
            print("   %-6s FAILED after %.1fs: %s"
                  % (meth, time.perf_counter() - t0, e), flush=True)
    if res.get("series") and res.get("cf"):
        print("   ratio series/cf = %.2f" % (res["series"] / res["cf"]), flush=True)
