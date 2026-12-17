"""Logic-level tests for the v34 exact radius check ported from Glaisher v6.

The production module is loaded with the mpmath-based Arb stand-in when
python-flint is unavailable.  The stand-in is NOT Arb and NOT proof-bearing;
these tests only check the integer radius predicate and its wiring in
``_e1_bb``.  A real Arb run of v34 remains NOT_RUN.
"""

from __future__ import annotations

import hashlib
import importlib.util
import sys
import unittest
from fractions import Fraction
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


def _load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / filename)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


GD34 = _load("_gd_v34_radius_tests", "golomb_dickman_34.py")
if not REAL_FLINT:
    sys.modules.pop("flint", None)


class _DyadicMan:
    def __init__(self, man: int, exp: int) -> None:
        self._man = man
        self._exp = exp

    def man_exp(self):
        return self._man, self._exp


class _FakeBall:
    def __init__(self, man: int, exp: int) -> None:
        self._rad = _DyadicMan(man, exp)

    def is_finite(self) -> bool:
        return True

    def rad(self) -> _DyadicMan:
        return self._rad


def _exact(man: int, exp: int, bits: int) -> bool:
    return Fraction(man) * Fraction(2) ** exp <= Fraction(1, 2**bits)


class V34RadiusTests(unittest.TestCase):
    def test_version_and_source(self) -> None:
        self.assertEqual(GD34.VERSION, "34")
        raw = (ROOT / "golomb_dickman_34.py").read_bytes()
        self.assertNotIn(b"\r\n", raw)
        self.assertFalse(raw.startswith(b"\xef\xbb\xbf"))
        self.assertEqual(GD34._source_sha256(), hashlib.sha256(raw).hexdigest())

    def test_exact_radius_predicate_boundaries(self) -> None:
        for bits in (1, 5, 10, 64, 200):
            for exp in (-bits - 2, -bits - 1, -bits, -bits + 1, 0):
                for man in (0, 1, 2, 3, 4, 5, 7, 8, 9, 15, 16, 17, 255, 256, 257):
                    ball = _DyadicMan(man, exp)
                    got = GD34._rad_at_most_pow2(ball, bits)
                    want = _exact(man, exp, bits)
                    self.assertEqual(
                        got,
                        want,
                        f"man={man} exp={exp} bits={bits}",
                    )

    def test_boundary_man_one_is_not_misclassified(self) -> None:
        # The old upper bound gives L = exp + 1 here and may reject a radius
        # exactly equal to 2^-bits; the exact test accepts it.
        bits = 100
        ball = _DyadicMan(1, -bits)
        self.assertFalse(GD34._rad_log2_upper(ball) <= -bits)
        self.assertTrue(GD34._rad_at_most_pow2(ball, bits))
        self.assertFalse(GD34._rad_at_most_pow2(_DyadicMan(3, -bits - 1), bits))

    def test_e1_bb_accepts_exact_power_of_two_radius(self) -> None:
        need = 80
        accepted = _FakeBall(1, -need)       # rad == 2^-need exactly
        rejected = _FakeBall(1, -need + 1)   # rad == 2^-(need-1)
        original = GD34.e1_bitburst
        try:
            GD34.e1_bitburst = lambda u, rel, need_arg: accepted
            self.assertIs(GD34._e1_bb(1.0, 100, need), accepted)
            GD34.e1_bitburst = lambda u, rel, need_arg: rejected
            self.assertIsNone(GD34._e1_bb(1.0, 100, need))
        finally:
            GD34.e1_bitburst = original


if __name__ == "__main__":
    unittest.main(verbosity=2)
