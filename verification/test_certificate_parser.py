#!/usr/bin/env python3
"""Negative/positive tests for the hardened certificate parser.

Covers ``lean/OPEN_ITEMS.md`` item 7: a structurally valid certificate whose
digits do not match ``floor(10^D * lam_lo / 2^S)``, that crosses a decimal
cell, or that violates ``0 < lam_lo < lam_hi`` must be rejected.

Requires only the standard library.  Run from the repository root with

    python -m unittest verification/test_certificate_parser.py
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from certificate import CheckError, strict_parse_certificate  # noqa: E402

LAMBDA = Fraction(62432998854355087099, 10**20)


def build_interval(D: int = 10, S: int = 35) -> tuple[int, int, int, str]:
    """Return (lam_lo, lam_hi, a, digits) for a mathematically valid cell."""
    scale = 10**D
    two_s = 1 << S
    lam = int(LAMBDA * two_s)
    a = (lam * scale) // two_s
    lo = -(-a * two_s // scale)              # ceil(a * 2^S / 10^D)
    hi = -(-(a + 1) * two_s // scale) - 1    # last integer in the next cell
    return lo, hi, a, str(a).zfill(D)


def write_cert(path: Path, lo: int, hi: int, digits: str, S: int = 35) -> None:
    path.write_text(
        "# test certificate\n"
        f"# S={S} lam_lo={lo}\n"
        f"# lam_hi={hi}\n"
        f"0.{digits}\n",
        encoding="utf-8",
        newline="\n",
    )


class StrictParserTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.cert = self.dir / "certificate.txt"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_valid_certificate_accepted(self) -> None:
        lo, hi, a, digits = build_interval()
        write_cert(self.cert, lo, hi, digits)
        parsed = strict_parse_certificate(self.cert)
        self.assertEqual(parsed["D"], 10)
        self.assertEqual(parsed["S"], 35)
        self.assertEqual(parsed["digits"], digits)
        self.assertEqual(parsed["lam_lo"], lo)
        self.assertEqual(parsed["lam_hi"], hi)

    def test_wrong_digits_rejected(self) -> None:
        lo, hi, a, digits = build_interval()
        wrong = str(a + 1).zfill(10)
        write_cert(self.cert, lo, hi, wrong)
        with self.assertRaises(CheckError):
            strict_parse_certificate(self.cert)

    def test_decimal_boundary_rejected(self) -> None:
        lo, hi, a, digits = build_interval()
        scale, two_s = 10**10, 1 << 35
        # Move lam_hi into the next decimal cell while keeping lo < hi.
        hi_next = -(-(a + 1) * two_s // scale)
        write_cert(self.cert, lo, hi_next, digits)
        with self.assertRaises(CheckError):
            strict_parse_certificate(self.cert)

    def test_nonpositive_lam_lo_rejected(self) -> None:
        lo, hi, a, digits = build_interval()
        write_cert(self.cert, 0, hi, digits)
        with self.assertRaises(CheckError):
            strict_parse_certificate(self.cert)

    def test_lam_hi_not_greater_rejected(self) -> None:
        lo, hi, a, digits = build_interval()
        write_cert(self.cert, lo, lo, digits)
        with self.assertRaises(CheckError):
            strict_parse_certificate(self.cert)

    def test_truncated_rejected(self) -> None:
        self.cert.write_text("# only one line\n", encoding="utf-8", newline="\n")
        with self.assertRaises(CheckError):
            strict_parse_certificate(self.cert)

    def test_missing_scale_rejected(self) -> None:
        lo, hi, a, digits = build_interval()
        self.cert.write_text(
            "# test\n# lam_lo=1\n# lam_hi=2\n0." + digits + "\n",
            encoding="utf-8",
            newline="\n",
        )
        with self.assertRaises(CheckError):
            strict_parse_certificate(self.cert)

    def test_missing_decimal_point_rejected(self) -> None:
        lo, hi, a, digits = build_interval()
        self.cert.write_text(
            f"# test\n# S=35 lam_lo={lo}\n# lam_hi={hi}\n{digits}\n",
            encoding="utf-8",
            newline="\n",
        )
        with self.assertRaises(CheckError):
            strict_parse_certificate(self.cert)

    def test_non_digit_rejected(self) -> None:
        lo, hi, a, digits = build_interval()
        write_cert(self.cert, lo, hi, digits[:-1] + "x")
        with self.assertRaises(CheckError):
            strict_parse_certificate(self.cert)

    def test_filename_digit_count_mismatch_rejected(self) -> None:
        lo, hi, a, digits = build_interval()
        mismatched = self.dir / "certificate_1234.txt"
        write_cert(mismatched, lo, hi, digits)
        with self.assertRaises(CheckError):
            strict_parse_certificate(mismatched)

    def test_crlf_rejected(self) -> None:
        lo, hi, a, digits = build_interval()
        text = (
            f"# test\r\n# S=35 lam_lo={lo}\r\n# lam_hi={hi}\r\n0.{digits}\r\n"
        )
        self.cert.write_bytes(text.encode("ascii"))
        with self.assertRaises(CheckError):
            strict_parse_certificate(self.cert)


if __name__ == "__main__":
    unittest.main()
