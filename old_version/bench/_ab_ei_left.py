"""Small-u / left-tail A/B: e1 engine vs classical series_S on real plan nodes.

Uses pl["series_engine"] to select the engine, so this exercises the
production code paths (node_ball -> _eval_series) rather than a private copy.
Read-only, no artifacts.
"""
import time, math
import golomb_dickman_31 as m

D = 105000
pl = m.make_plan(D, 30)
Eb = pl["Ebits"]
pl_e1 = dict(pl, series_engine="e1")
pl_s = dict(pl, series_engine="series")

print("D=%d Ebits=%d K_L=%d K_R=%d" % (D, Eb, pl["K_L"], pl["K_R"]))
ks = [-pl["K_L"], -pl["K_L"] // 2, -60000, -28442, -10000, -1000, -1, 0, 1,
      10, 100, 1000]
print("%-10s %10s %8s | %8s %8s | %-8s %-8s | %s"
      % ("k", "u_est", "meth", "series", "e1", "rad_ser", "rad_e1", "overlap"))
for k in ks:
    xf, uf, lng = m._est(k, pl)
    meth = m.method_of(k, pl)
    t0 = time.perf_counter()
    gs = m.node_ball(k, pl_s, force="series")
    ts = time.perf_counter() - t0
    t0 = time.perf_counter()
    ge = m.node_ball(k, pl_e1, force="series")
    te = time.perf_counter() - t0
    ov = not (gs.upper() < ge.lower() or ge.upper() < gs.lower())
    oks = gs.rad() < m.pow2_ball(-Eb)
    oke = ge.rad() < m.pow2_ball(-Eb)
    print("%-10d %10.4f %8s | %8.2f %8.2f | %-8s %-8s | %s"
          % (k, uf, meth, ts, te, oks, oke, ov), flush=True)
