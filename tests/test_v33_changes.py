"""Logic-level regression tests for golomb_dickman_33.py (v33).

These tests exercise the Python-level changes between v32 and v33:
bounded LRU caches and their counters, the v33 fingerprint/tuning files,
the single-product _mk_u() path, the cf_f_hull() block-size parameter,
the _eval_asym() regrouping and the bit-burst bound/radius hardening.

IMPORTANT: when python-flint is unavailable (as on the machine where v33
was prepared), the module-level tests load tests/_flint_standin.py, an
mpmath-based interval stand-in.  That stand-in is NOT Arb and is NOT
proof-bearing; its results are only logic/regression checks.  Real Arb
validation at 10,000 and 100,000 digits is a separate run on a machine
with working python-flint, and v33's overall audit status stays
INCOMPLETE until those runs exist.

Run with the standard library:

    python -m unittest discover -s tests -v
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / "tests"
if str(TESTS) not in sys.path:
    sys.path.insert(0, str(TESTS))

try:
    import flint as _flint  # type: ignore

    REAL_FLINT = True
except ImportError:
    import _flint_standin as _flint  # type: ignore

    _flint.__version__ = "0.0-standin-not-proof"
    sys.modules["flint"] = _flint
    REAL_FLINT = False

import mpmath  # noqa: E402  (available on this machine; needed by helpers)

mpmath.mp.dps = 90


def _load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / filename)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


gd33 = _load("_gd_v33_tests", "golomb_dickman_33.py")
gd32 = _load("_gd_v32_tests", "golomb_dickman_32.py")
compare_mod = _load("_compare_v32_v33_tests", "audit/compare_v32_v33.py")
if not REAL_FLINT:
    # Leave the global module table as it was: the programs under test hold
    # their own reference to the stand-in; detect_real_flint() must keep
    # reporting the real import failure unless a stand-in is explicitly loaded.
    sys.modules.pop("flint", None)
arb = _flint.arb


def _endpoint(ball):
    return gd33._arb_endpoint_to_mpf(ball)


def _lo(ball):
    return _endpoint(ball.lower())


def _hi(ball):
    return _endpoint(ball.upper())


def _contains(ball, value):
    return _lo(ball) <= value <= _hi(ball)


def _width(ball):
    return _hi(ball) - _lo(ball)


def _plan_dict(**overrides):
    pl = {
        "D": 1000,
        "G": 30,
        "h": 0.03125,
        "Ebits": 1000,
        "S": 1064,
        "EGbits": 2200,
        "K_L": 10,
        "K_R": 20,
        "cf_min_u": 3000.0,
        "bb_min_u": math.inf,
        "rs_m": 64,
        "cf_block": 32,
    }
    pl.update(overrides)
    return pl


class V33FingerprintTests(unittest.TestCase):
    def test_version_source_hash_and_canonical_text(self):
        self.assertEqual(gd33.VERSION, "33")
        raw = (ROOT / "golomb_dickman_33.py").read_bytes()
        self.assertNotIn(b"\r\n", raw)
        self.assertFalse(raw.startswith(b"\xef\xbb\xbf"))
        self.assertEqual(
            gd33._source_sha256(), hashlib.sha256(raw).hexdigest()
        )
        self.assertEqual(
            gd33._tuning_path("some_ckpt"), os.path.join("some_ckpt", "tuning_v33.json")
        )

    def test_checkpoint_identity_includes_version_and_cf_block(self):
        pl = _plan_dict(cf_block=64)
        ident = gd33._checkpoint_identity(pl, chunk=50)
        self.assertEqual(ident["program_version"], "33")
        self.assertEqual(ident["source_sha256"], gd33._source_sha256())
        self.assertEqual(ident["cf_block"], 64)
        key = gd33._identity_key(ident)
        self.assertEqual(key["program_version"], "33")
        self.assertEqual(key["cf_block"], 64)
        # v32 checkpoints (program_version 32) must not be mixed with v33.
        old_version = dict(ident, program_version="32")
        self.assertNotEqual(key, gd33._identity_key(old_version))
        # A different convergence-check stride changes node rounding.
        other_block = dict(ident, cf_block=32)
        self.assertNotEqual(key, gd33._identity_key(other_block))
        # Missing cf_block defaults to the canonical 32 (for old metadata),
        # but the version mismatch still refuses a v32 directory.
        old_meta = {k: v for k, v in ident.items() if k != "cf_block"}
        old_meta["program_version"] = "32"
        self.assertNotEqual(key, gd33._identity_key(old_meta))

    def test_load_checkpoint_meta_refuses_v32_directory(self):
        pl = _plan_dict()
        ident = gd33._checkpoint_identity(pl, chunk=50)
        with tempfile.TemporaryDirectory() as td:
            os.makedirs(td, exist_ok=True)
            old = dict(ident, program_version="32", source_sha256="0" * 64)
            Path(td, gd33.CHECKPOINT_META_NAME).write_text(
                json.dumps(old, sort_keys=True, indent=2) + "\n",
                encoding="utf-8",
                newline="\n",
            )
            with self.assertRaises(gd33.CheckpointSchemaError):
                gd33._load_checkpoint_meta(td, ident, log=lambda *a: None)
        with tempfile.TemporaryDirectory() as td:
            gd33._load_checkpoint_meta(td, ident, log=lambda *a: None)
            written = json.loads(
                Path(td, gd33.CHECKPOINT_META_NAME).read_text(encoding="utf-8")
            )
            self.assertEqual(written["program_version"], "33")
            self.assertEqual(written["cf_block"], 32)

    def test_tuning_roundtrip_and_separation(self):
        pl = _plan_dict(D=1000, G=30, h=0.03125, cf_block=64, Ebits=1000)
        with tempfile.TemporaryDirectory() as td:
            # A stale tuning_v32.json must not be read by v33.
            Path(td, "tuning_v32.json").write_text(
                '{"D": 1000, "G": 30, "h": "0.03125", '
                '"bb_min_u": "inf", "cf_min_u": 111.0}\n',
                encoding="utf-8",
                newline="\n",
            )
            self.assertIsNone(gd33._load_tuning(td, pl))
            gd33._save_tuning(td, pl, math.inf, 4242.5)
            path = Path(gd33._tuning_path(td))
            self.assertEqual(path.name, "tuning_v33.json")
            raw = path.read_bytes()
            self.assertNotIn(b"\r\n", raw)
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"))
            t = json.loads(raw.decode("utf-8"))
            self.assertEqual(t["program_version"], "33")
            self.assertEqual(t["cf_block"], 64)
            self.assertEqual(t["source_sha256"], gd33._source_sha256())
            self.assertEqual(t["bb_min_u"], "inf")
            self.assertEqual(t["cf_min_u"], 4242.5)
            loaded = gd33._load_tuning(td, pl)
            self.assertIsNotNone(loaded)
            self.assertEqual(loaded["cf_block"], 64)
            # Changing cf_block invalidates stored tuning.
            self.assertIsNone(gd33._load_tuning(td, dict(pl, cf_block=32)))


class CacheTests(unittest.TestCase):
    def setUp(self):
        gd33.clear_caches(reset_stats=True)

    def tearDown(self):
        gd33.clear_caches(reset_stats=True)

    def test_pow2_lru_capacity_hits_and_evictions(self):
        for i in range(300):
            gd33.pow2_ball(-i)
        s = gd33.cache_stats()
        self.assertEqual(s["pow2_entries"], gd33.POW2_CACHE_MAX)
        self.assertEqual(s["pow2_entries"], 256)
        self.assertEqual(s["pow2_capacity"], 256)
        self.assertEqual(s["pow2_misses"], 300)
        self.assertEqual(s["pow2_evictions"], 44)
        self.assertEqual(s["pow2_hits"], 0)
        self.assertEqual(next(iter(gd33._POW2_CACHE)), -44)
        self.assertEqual(list(gd33._POW2_CACHE)[-1], -299)
        # A hit moves the key to the most-recently-used end.
        v = gd33.pow2_ball(-44)
        self.assertAlmostEqual(float(v), 2.0 ** -44, places=20)
        self.assertEqual(gd33.cache_stats()["pow2_hits"], 1)
        self.assertEqual(next(iter(gd33._POW2_CACHE)), -45)
        self.assertEqual(list(gd33._POW2_CACHE)[-1], -44)
        # Exact values remain exact powers of two.
        self.assertEqual(float(gd33.pow2_ball(0)), 1.0)
        self.assertEqual(float(gd33.pow2_ball(-3)), 0.125)
        self.assertEqual(float(gd33.pow2_ball(4)), 16.0)

    def test_bb_p2_lru_is_bounded(self):
        for e in range(-300, -40):
            gd33._bb_p2(e)
        s = gd33.cache_stats()
        self.assertEqual(len(gd33._BB_P2_CACHE), gd33.BB_P2_CACHE_MAX)
        self.assertEqual(s["bb_p2_entries"], gd33.BB_P2_CACHE_MAX)
        self.assertEqual(s["bb_p2_capacity"], gd33.BB_P2_CACHE_MAX)
        self.assertEqual(s["bb_p2_misses"], 260)
        self.assertEqual(s["bb_p2_evictions"], 260 - gd33.BB_P2_CACHE_MAX)
        self.assertEqual(next(iter(gd33._BB_P2_CACHE)), -296)
        self.assertEqual(list(gd33._BB_P2_CACHE)[-1], -41)
        self.assertAlmostEqual(float(gd33._bb_p2(-41)), 2.0 ** -41, places=30)
        self.assertEqual(gd33.cache_stats()["bb_p2_hits"], 1)
        self.assertEqual(list(gd33._BB_P2_CACHE)[-1], -41)
        # -5 is outside the tested range; fetching it now is a miss + eviction.
        self.assertAlmostEqual(float(gd33._bb_p2(-5)), 2.0 ** -5, places=20)
        self.assertEqual(gd33.cache_stats()["bb_p2_hits"], 1)
        self.assertEqual(gd33.cache_stats()["bb_p2_misses"], 261)
        self.assertEqual(list(gd33._BB_P2_CACHE)[-1], -5)
        # The two caches are independent.
        self.assertEqual(len(gd33._POW2_CACHE), 0)

    def test_anchor_lru_single_eviction_and_precision_refresh(self):
        for i in range(70):
            gd33._bb_anchor(1000 + i, -5, 64)
        s = gd33.cache_stats()
        self.assertEqual(len(gd33._ANCHORS), gd33.ANCHOR_CACHE_MAX)
        self.assertEqual(s["anchor_entries"], 64)
        self.assertEqual(s["anchor_capacity"], 64)
        self.assertEqual(s["anchor_misses"], 70)
        self.assertEqual(s["anchor_evictions"], 6)
        self.assertNotIn((1000, -5), gd33._ANCHORS)
        self.assertIn((1069, -5), gd33._ANCHORS)
        # A hit moves the key to the MRU end and does not recompute.
        gd33._bb_anchor(1006, -5, 64)
        s = gd33.cache_stats()
        self.assertEqual(s["anchor_hits"], 1)
        self.assertEqual(s["anchor_misses"], 70)
        self.assertEqual(list(gd33._ANCHORS)[-1], (1006, -5))
        # A new key evicts exactly the oldest one, not the whole cache.
        gd33._bb_anchor(2000, -5, 64)
        self.assertNotIn((1007, -5), gd33._ANCHORS)
        self.assertIn((1006, -5), gd33._ANCHORS)
        self.assertEqual(len(gd33._ANCHORS), 64)
        self.assertEqual(gd33.cache_stats()["anchor_evictions"], 7)
        # Existing key with insufficient cached precision is recomputed.
        before_hits = gd33.cache_stats()["anchor_hits"]
        before_misses = gd33.cache_stats()["anchor_misses"]
        gd33._bb_anchor(2000, -5, 300)  # wq was 256, need 512
        s = gd33.cache_stats()
        self.assertEqual(s["anchor_hits"], before_hits)
        self.assertEqual(s["anchor_misses"], before_misses + 1)
        self.assertEqual(gd33._ANCHORS[(2000, -5)][2], 512)
        self.assertEqual(len(gd33._ANCHORS), 64)
        gd33._bb_anchor(2000, -5, 300)
        self.assertEqual(gd33.cache_stats()["anchor_hits"], before_hits + 1)

    def test_clear_caches_accounting(self):
        gd33.pow2_ball(-1)
        gd33.pow2_ball(-2)
        gd33._bb_p2(-1)
        gd33._bb_p2(-2)
        gd33._bb_anchor(1001, -5, 64)
        before = gd33.cache_stats()
        gd33.clear_caches(reset_stats=False)
        after = gd33.cache_stats()
        self.assertEqual(after["pow2_entries"], 0)
        self.assertEqual(after["bb_p2_entries"], 0)
        self.assertEqual(after["anchor_entries"], 0)
        self.assertEqual(
            after["pow2_evictions"], before["pow2_evictions"] + before["pow2_entries"]
        )
        self.assertEqual(
            after["bb_p2_evictions"],
            before["bb_p2_evictions"] + before["bb_p2_entries"],
        )
        self.assertEqual(
            after["anchor_evictions"],
            before["anchor_evictions"] + before["anchor_entries"],
        )
        self.assertEqual(after["pow2_misses"], before["pow2_misses"])
        gd33.clear_caches(reset_stats=True)
        zero = gd33.cache_stats()
        for k in (
            "pow2_hits",
            "pow2_misses",
            "pow2_evictions",
            "bb_p2_hits",
            "bb_p2_misses",
            "bb_p2_evictions",
            "anchor_hits",
            "anchor_misses",
            "anchor_evictions",
        ):
            self.assertEqual(zero[k], 0, k)


class ArithmeticEquivalenceTests(unittest.TestCase):
    def setUp(self):
        gd33.clear_caches(reset_stats=True)
        # Start both modules with a fresh em cache for these tests.
        gd32._EM_CACHE.update({"k": None, "em": None, "h": None, "R": None, "Rbits": 0})
        gd33._EM_CACHE.update({"k": None, "em": None, "h": None, "R": None, "Rbits": 0})

    def test_mk_u_matches_v32_and_contains_exact_values(self):
        h = 0.03125  # exact binary; k=64 gives t=2 exactly
        pl32 = {"h": h, "Ebits": 64, "Eb_target": 64}
        pl33 = {"h": h, "Ebits": 64, "Eb_target": 64}
        with gd33._prec(500):
            em32, u32 = gd32._mk_u(64, pl32)
            em33, u33 = gd33._mk_u(64, pl33)
        self.assertTrue(gd33._balls_overlap(em32, em33))
        self.assertTrue(gd33._balls_overlap(u32, u33))
        # v33 evaluates h*k at the caller precision; it must not widen
        # the returned ball relative to v32.
        self.assertLessEqual(_width(em33), _width(em32) * 1.000001)
        self.assertLessEqual(_width(u33), _width(u32) * 1.000001)
        em_exact = mpmath.exp(-mpmath.mpf(2))
        u_exact = mpmath.exp(mpmath.mpf(2) - em_exact)
        self.assertTrue(_contains(em33, em_exact))
        self.assertTrue(_contains(u33, u_exact))
        # Also exercise the recurrence branch (k+1) and the repeated-k cache.
        with gd33._prec(500):
            em32b, u32b = gd32._mk_u(65, pl32)
            em33b, u33b = gd33._mk_u(65, pl33)
            em33c, u33c = gd33._mk_u(65, pl33)
        self.assertTrue(gd33._balls_overlap(em32b, em33b))
        self.assertTrue(gd33._balls_overlap(u32b, u33b))
        self.assertTrue(gd33._balls_overlap(em33b, em33c))
        self.assertTrue(gd33._balls_overlap(u33b, u33c))
        # A lower caller precision (below em_bits) still works.
        with gd33._prec(128):
            em_low, u_low = gd33._mk_u(66, pl33)
        self.assertTrue(em_low.is_finite() and u_low.is_finite())

    def test_eval_asym_matches_v32_and_contains_mpmath(self):
        h = 0.03125
        k = 64  # t = k*h = 2 exactly
        P = 256
        K = 4
        pl32 = {"h": h, "Ebits": 64, "Eb_target": 64}
        pl33 = {"h": h, "Ebits": 64, "Eb_target": 64}
        with gd33._prec(P):
            g32 = gd32._eval_asym(k, pl32, P, K)
            g33 = gd33._eval_asym(k, pl33, P, K)
        self.assertTrue(gd33._balls_overlap(g32, g33))
        mpmath.mp.dps = 120
        exact = gd32._mpmath_G(mpmath.mpf(2))
        self.assertTrue(_contains(g32, exact))
        self.assertTrue(_contains(g33, exact))
        # 1/u is computed once and reused; for a ball u this is an
        # enclosure of the same algebraic expression.  Check the two
        # v33 evaluations with different K values are nested/overlapping
        # enough to catch a broken recurrence.
        with gd33._prec(P):
            g33_k2 = gd33._eval_asym(k, pl33, P, 2)
        self.assertTrue(gd33._balls_overlap(g33, g33_k2))
        self.assertTrue(_contains(g33_k2, exact))

    def test_cf_f_hull_block_sizes_and_validation(self):
        u = arb(2)
        with gd33._prec(200):
            f32 = gd32.cf_f_hull(u, 60, 100000)
        self.assertEqual(gd33.CF_BLOCK, 32)
        for block in (1, 8, 16, 32, 64, 128):
            with gd33._prec(200):
                f = gd33.cf_f_hull(u, 60, 100000, block)
            self.assertTrue(gd33._balls_overlap(f32, f), "block %d" % block)
        with gd33._prec(200):
            f_default = gd33.cf_f_hull(u, 60, 100000)
        self.assertTrue(gd33._balls_overlap(f32, f_default))
        mpmath.mp.dps = 120
        exact = mpmath.exp(2) * mpmath.e1(2)
        self.assertTrue(_contains(f_default, exact))
        with self.assertRaises(ValueError):
            gd33.cf_f_hull(u, 60, 100000, 0)
        with self.assertRaises(ValueError):
            gd33.cf_f_hull(u, 60, 100000, -3)
        with self.assertRaises(gd33._Escalate):
            gd33.cf_f_hull(u, 60, 1, 32)

    def test_eval_cf_reads_cf_block_from_plan(self):
        pl = {"h": 0.03125, "Ebits": 64, "Eb_target": 64, "cf_block": 16}
        with gd33._prec(200):
            g16 = gd33._eval_cf(64, pl, 200, 60, 100000)
            pl["cf_block"] = 64
            g64 = gd33._eval_cf(64, pl, 200, 60, 100000)
        self.assertTrue(gd33._balls_overlap(g16, g64))


class BitBurstHardeningTests(unittest.TestCase):
    def setUp(self):
        for key in ("bound_i", "bound_ii", "bound_retries", "bound_fallbacks"):
            gd33._BB_STATS[key] = 0

    def tearDown(self):
        for key in ("bound_i", "bound_ii", "bound_retries", "bound_fallbacks"):
            gd33._BB_STATS[key] = 0

    def _mp_upper(self, ball):
        return _endpoint(ball.upper())

    def test_tail_radius_conditions_and_formulae(self):
        with gd33._prec(128):
            a = arb(3)
            d = arb(1)
            tau_i = gd33._bb_tail_radius(2, "i", a, d)
            tau_ii = gd33._bb_tail_radius(2, "ii", a, d)
        self.assertIsNotNone(tau_i)
        self.assertIsNotNone(tau_ii)
        ti = self._mp_upper(tau_i)
        tii = self._mp_upper(tau_ii)
        mp = mpmath
        exact_i = (mp.mpf(1) / 3) ** 3 / 3
        exact_ii = (
            mp.exp(-3) * (mp.e * mp.mpf(1) / 3) ** 3 / (3 - 2)
        )
        self.assertGreaterEqual(ti, exact_i)
        self.assertGreaterEqual(tii, exact_ii)
        self.assertLessEqual(ti, exact_i * mp.mpf("1.000000000001"))
        self.assertLessEqual(tii, exact_ii * mp.mpf("1.000000000001"))
        # Bound (ii) requires N < a for the whole a-ball.
        self.assertIsNone(gd33._bb_tail_radius(3, "ii", a, d))
        with gd33._prec(128):
            self.assertIsNone(gd33._bb_tail_radius(2, "ii", arb(3, 1), arb(1)))
            self.assertIsNotNone(
                gd33._bb_tail_radius(2, "ii", arb(3, 0.25), arb(1))
            )
        # Both bounds require positive a and d (checked on lower endpoints).
        with gd33._prec(128):
            self.assertIsNone(gd33._bb_tail_radius(1, "i", arb(0), arb(1)))
            self.assertIsNone(gd33._bb_tail_radius(1, "i", arb(-1), arb(1)))
            self.assertIsNone(gd33._bb_tail_radius(1, "i", arb(3), arb(0)))
            self.assertIsNone(gd33._bb_tail_radius(1, "ii", arb(3), arb(-1)))
        with self.assertRaises(ValueError):
            gd33._bb_tail_radius(0, "i", a, d)
        with self.assertRaises(ValueError):
            gd33._bb_tail_radius(True, "i", a, d)
        with self.assertRaises(ValueError):
            gd33._bb_tail_radius(1, "iii", a, d)

    def test_tail_bounds_cover_true_truncation_error(self):
        # a=3, d=1, N=2; compare with mpmath's true E1 difference.
        N = 2
        num, den, g = gd33._bb_J(3, 0, 1, 0, N)
        mp = mpmath
        JN = mp.mpf(int(num)) / mp.mpf(int(den)) * mp.mpf(2) ** g
        Jt = mp.exp(3) * (mp.e1(3) - mp.e1(4))
        err = mp.exp(-3) * abs(Jt - JN)
        with gd33._prec(128):
            a = arb(3)
            d = arb(1)
            ti = self._mp_upper(gd33._bb_tail_radius(N, "i", a, d))
            tii = self._mp_upper(gd33._bb_tail_radius(N, "ii", a, d))
        self.assertGreaterEqual(ti, err)
        self.assertGreaterEqual(tii, err)

    def test_choose_and_bound_accepts_only_certified_bound(self):
        a_arb = arb(30)
        d_arb = arb(1)
        target = -60
        N, which, tau = gd33._bb_choose_and_bound(
            30.0, gd33._ilog2(30), 0.0, target, a_arb, d_arb
        )
        self.assertIn(which, ("i", "ii"))
        self.assertGreaterEqual(N, 1)
        self.assertTrue(tau.upper() <= gd33.pow2_ball(target).lower())
        self.assertEqual(
            gd33._BB_STATS["bound_i"] + gd33._BB_STATS["bound_ii"], 1
        )

    def test_choose_and_bound_falls_back_from_invalid_bound_ii(self):
        original = gd33._bb_choose_N

        def fake(af, la, ld, target_log2):
            # N == a, so bound (ii) has denominator a - N <= 0: Arb must
            # reject it and _bb_choose_and_bound must fall back to bound (i).
            return 12, "ii"

        gd33._bb_choose_N = fake
        try:
            N, which, tau = gd33._bb_choose_and_bound(
                12.0, gd33._ilog2(12), 0.0, -60, arb(12), arb(1)
            )
        finally:
            gd33._bb_choose_N = original
        self.assertEqual(which, "i")
        self.assertGreaterEqual(N, 1)
        self.assertEqual(gd33._BB_STATS["bound_fallbacks"], 1)
        self.assertEqual(gd33._BB_STATS["bound_i"], 1)
        self.assertTrue(tau.upper() <= gd33.pow2_ball(-60).lower())

    def test_choose_and_bound_raises_when_no_bound_can_be_certified(self):
        original = gd33._bb_choose_N
        gd33._bb_choose_N = lambda af, la, ld, t: (1, "i")
        try:
            with self.assertRaises(ArithmeticError):
                gd33._bb_choose_and_bound(
                    1.0, 0.0, -1.0, -60, arb(0), arb(1)
                )
        finally:
            gd33._bb_choose_N = original
        self.assertEqual(gd33._BB_STATS["bound_retries"], 128)
        self.assertEqual(gd33._BB_STATS["bound_i"], 0)

    def test_e1_bitburst_guards_and_grid(self):
        # Too few mantissa bits and too-wide input ball are refused.
        self.assertIsNone(gd33.e1_bitburst(arb(100), 100, 40))
        self.assertIsNone(gd33.e1_bitburst(arb(1, 2), 100, 40))
        # 3001 is odd, so it has a full-width (> BB_B0+2) mantissa.
        for uval in (3001, 5003):
            u = arb(uval)
            E = gd33.e1_bitburst(u, 160, 50)
            self.assertIsNotNone(E, "u=%d" % uval)
            self.assertTrue(E.is_finite())
            ref = gd33._e1_ball(u, 160, 50)
            self.assertTrue(gd33._balls_overlap(E, ref), "u=%d" % uval)
            mpmath.mp.dps = 80
            exact = mpmath.e1(mpmath.mpf(uval))
            self.assertTrue(_contains(E, exact), "u=%d" % uval)
        self.assertGreaterEqual(gd33._BB_STATS["nodes"], 2)
        self.assertGreaterEqual(
            gd33._BB_STATS["bound_i"] + gd33._BB_STATS["bound_ii"], 2
        )


class CompareScriptTests(unittest.TestCase):
    def _args(self, **overrides):
        d = dict(digits=[10000], guard=30, mode="nodes", nodes=6, jobs=1,
                 chunk=0, cf_min_u=None, bb_min_u="inf", rs_m=None,
                 cf_block=32, workdir=None, trusted_manifest=None, json=None)
        d.update(overrides)
        return types.SimpleNamespace(**d)

    def test_real_flint_guard_refuses_loaded_standin(self):
        if REAL_FLINT:
            self.skipTest("real python-flint present; stand-in refusal not applicable")
        # With the stand-in explicitly registered, the guard notices the marker.
        saved = sys.modules.get("flint")
        sys.modules["flint"] = _flint
        try:
            usable, err, version = compare_mod.detect_real_flint()
        finally:
            if saved is None:
                sys.modules.pop("flint", None)
            else:
                sys.modules["flint"] = saved
        self.assertFalse(usable)
        self.assertIsNone(version)
        self.assertIn("stand-in", err)
        # Without any registered flint, the guard reports the real import error
        # (on this machine the DLL-load blocker) rather than silently passing.
        usable2, err2, version2 = compare_mod.detect_real_flint()
        self.assertFalse(usable2)
        self.assertIsNone(version2)
        self.assertIsInstance(err2, str)
        self.assertNotIn("stand-in", err2)
        with tempfile.TemporaryDirectory() as td:
            out = Path(td, "blocked.json")
            rc = compare_mod.main(["--json", str(out)])
            self.assertEqual(rc, 2)
            raw = out.read_bytes()
            self.assertNotIn(b"\r\n", raw)
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"))
            rep = json.loads(raw.decode("utf-8"))
            self.assertEqual(rep["status"], "NOT_RUN")
            self.assertFalse(rep["proof_bearing"])
            self.assertFalse(rep["flint"]["available"])

    def test_hash_status_computed_vs_trusted_match_or_mismatch(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td, "artifact.txt")
            p.write_bytes(b"abc\n")
            digest = hashlib.sha256(b"abc\n").hexdigest()
            computed = compare_mod._hash_entry(p)
            self.assertEqual(computed["sha256"], digest)
            self.assertEqual(
                computed["status"],
                "computed, UNVERIFIED (no trusted reference)",
            )
            matched = compare_mod._hash_entry(p, {"artifact.txt": digest})
            self.assertEqual(matched["status"], "MATCH")
            mismatch = compare_mod._hash_entry(p, {"artifact.txt": "0" * 64})
            self.assertEqual(mismatch["status"], "MISMATCH")

    def test_canonical_text_check_and_parse_bb(self):
        with tempfile.TemporaryDirectory() as td:
            good = Path(td, "good.txt")
            good.write_bytes(b"a\nb\n")
            self.assertTrue(compare_mod._is_canonical_lf_no_bom(good))
            for name, data in (("crlf.txt", b"a\r\n"), ("bom.txt", b"\xef\xbb\xbfa\n"),
                               ("nul.txt", b"a\x00\n")):
                bad = Path(td, name)
                bad.write_bytes(data)
                self.assertFalse(compare_mod._is_canonical_lf_no_bom(bad), name)
        self.assertEqual(compare_mod.parse_bb_min_u("inf"), math.inf)
        self.assertEqual(compare_mod.parse_bb_min_u("off"), math.inf)
        self.assertEqual(compare_mod.parse_bb_min_u("12.5"), 12.5)
        with self.assertRaises(ValueError):
            compare_mod.parse_bb_min_u("-1")

    def test_layout_plans_identical_and_cf_block_restricted(self):
        layout_args = self._args()
        pl32, pl33, layout = compare_mod._layout_plans(
            gd32, gd33, 10000, 30, layout_args
        )
        self.assertEqual(layout["signature"]["cf_block"], 32)
        self.assertEqual(layout["signature"]["bb_min_u"], "inf")
        self.assertEqual(pl32["cf_min_u"], pl33["cf_min_u"])
        self.assertEqual(pl32["bb_min_u"], math.inf)
        self.assertEqual(pl33["bb_min_u"], math.inf)
        self.assertGreater(layout["chunk"], 0)
        with self.assertRaises(RuntimeError):
            compare_mod._layout_plans(
                gd32, gd33, 10000, 30, self._args(cf_block=64)
            )

    def test_cert_cli_command_flag_wiring(self):
        pl32, pl33, layout = compare_mod._layout_plans(
            gd32, gd33, 10000, 30, self._args(bb_min_u="12.5")
        )
        block = layout["signature"]["cf_block"]
        self.assertEqual(block, 32)
        cmd32 = compare_mod._cert_cli_command(
            "v32", 10000, 30, 2, 100, Path("c32"), Path("o32.txt"), layout
        )
        cmd33 = compare_mod._cert_cli_command(
            "v33", 10000, 30, 2, 100, Path("c33"), Path("o33.txt"), layout
        )
        self.assertIn("golomb_dickman_32.py", " ".join(cmd32))
        self.assertIn("golomb_dickman_33.py", " ".join(cmd33))
        self.assertNotIn("--cf-block", cmd32)
        self.assertEqual(cmd33[cmd33.index("--cf-block") + 1], "32")
        self.assertIn("--bb-min-u", cmd32)
        self.assertIn("--bb-min-u", cmd33)
        self.assertEqual(cmd32[cmd32.index("--bb-min-u") + 1], "12.5")
        self.assertEqual(cmd33[cmd33.index("--bb-min-u") + 1], "12.5")
        self.assertEqual(cmd32[cmd32.index("--cf-min-u") + 1],
                         cmd33[cmd33.index("--cf-min-u") + 1])
        self.assertNotIn("--no-bb", cmd32)
        layout_inf = dict(layout)
        layout_inf["signature"] = dict(layout["signature"], bb_min_u="inf")
        cmd_off = compare_mod._cert_cli_command(
            "v33", 10000, 30, 2, 100, Path("c"), Path("o"), layout_inf
        )
        self.assertIn("--no-bb", cmd_off)
        self.assertNotIn("--bb-min-u", cmd_off)

    def test_pick_nodes_covers_branches_and_respects_count(self):
        pl32, pl33, layout = compare_mod._layout_plans(
            gd32, gd33, 10000, 30, self._args()
        )
        ks = compare_mod._pick_nodes(gd33, pl33, 8)
        self.assertLessEqual(len(ks), 8)
        self.assertEqual(len(ks), len(set(ks)))
        self.assertEqual(ks, sorted(ks))
        self.assertTrue(all(-pl33["K_L"] <= k < pl33["K_R"] + 1 for k in ks))
        methods = set()
        for k in ks:
            xf, uf, lng = gd33._est(k, pl33)
            methods.add(gd33._method_of_estimate(xf, uf, lng, pl33)[0])
        self.assertIn("series", methods)
        self.assertIn("cf", methods)
        self.assertIn("asym", methods)


if __name__ == "__main__":
    unittest.main()
