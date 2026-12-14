"""Guard the prefix digit-count table in paper/main-100000.tex.

The paper claims that the columns n = 1..4 of its table reproduce the
MathWorld table exactly and that the added n = 5 column is the count in
the certified 100,000-digit string.  This test recomputes everything from
the digit file and re-parses the LaTeX table, so an edit to either side
cannot silently break the claim.

Run with the standard library:

    python -m unittest tests.test_100000_paper_counts -v
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAPER = ROOT / "paper" / "main-100000.tex"
DIGITS = ROOT / "golomb_dickman_100000_digits.txt"

# MathWorld, "Golomb-Dickman Constant Digits", table displayed 2026-11-23:
# counts of each digit in the first 10, 100, 1000 and 10000 places.
MATHWORLD = {
    10: [0, 0, 2, 1, 1, 1, 1, 0, 2, 2],
    100: [9, 7, 12, 10, 9, 12, 10, 5, 14, 12],
    1000: [89, 108, 93, 94, 100, 98, 104, 96, 109, 109],
    10000: [987, 999, 996, 989, 1021, 983, 1042, 995, 993, 995],
}


def load_digits() -> str:
    text = DIGITS.read_text(encoding="ascii").strip()
    if not text.isdigit() or len(text) != 100000:
        raise AssertionError("digit file is not a 100000-digit ASCII string")
    return text


def parse_table() -> tuple[dict[int, list[int]], list[int]]:
    """Return ({digit: [c1..c5]}, sum_row) from the tab:freq-prefixes block."""
    text = PAPER.read_text(encoding="utf-8")
    marker = text.index(r"\label{tab:freq-prefixes}")
    begin = text.rindex(r"\begin{table}", 0, marker)
    end = text.index(r"\end{table}", marker)
    block = text[begin:end]

    rows: dict[int, list[int]] = {}
    total: list[int] | None = None
    for line in block.splitlines():
        line = line.strip()
        if "&" not in line or line.startswith(r"\toprule"):
            continue
        line = line.rstrip("\\").strip()
        cells = [c.strip() for c in line.split("&")]
        if len(cells) != 6:
            continue
        label = cells[0]
        try:
            values = [int(re.sub(r"\\,|[\s$]", "", c)) for c in cells[1:]]
        except ValueError:
            continue
        if label.isdigit():
            rows[int(label)] = values
        elif label == "sum":
            total = values
    return rows, total if total is not None else []


class PrefixCountTableTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.digits = load_digits()
        cls.rows, cls.total = parse_table()

    def test_all_ten_rows_parsed(self) -> None:
        self.assertEqual(sorted(self.rows), list(range(10)))

    def test_table_matches_digit_file_column_by_column(self) -> None:
        for power in (1, 2, 3, 4, 5):
            n = 10 ** power
            prefix = self.digits[:n]
            expected = [prefix.count(str(d)) for d in range(10)]
            for d in range(10):
                self.assertEqual(
                    self.rows[d][power - 1], expected[d],
                    f"digit {d}, prefix 10^{power}",
                )

    def test_first_four_columns_reproduce_mathworld(self) -> None:
        for power in (1, 2, 3, 4):
            n = 10 ** power
            col = [self.rows[d][power - 1] for d in range(10)]
            self.assertEqual(col, MATHWORLD[n], f"prefix 10^{power}")

    def test_sum_row(self) -> None:
        self.assertEqual(self.total, [10, 100, 1000, 10000, 100000])

    def test_chi_square_claims(self) -> None:
        text = PAPER.read_text(encoding="utf-8")
        for n, s in ((10000, "2.9000"), (100000, "3.2152")):
            prefix = self.digits[:n]
            obs = [prefix.count(str(d)) for d in range(10)]
            mean = n / 10
            chi2 = sum((o - mean) ** 2 / mean for o in obs)
            self.assertEqual(f"{chi2:.4f}", s)
            self.assertIn(r"\chi^2=" + s, text)

    def test_labels_are_unique(self) -> None:
        labels = re.findall(r"\\label\{([^}]+)\}", PAPER.read_text(encoding="utf-8"))
        self.assertEqual(len(labels), len(set(labels)), "duplicate \\label")

    def test_environments_balanced(self) -> None:
        text = PAPER.read_text(encoding="utf-8")
        self.assertEqual(text.count(r"\begin{table}"), text.count(r"\end{table}"))
        self.assertEqual(text.count(r"\begin{tabular}"), text.count(r"\end{tabular}"))


if __name__ == "__main__":
    unittest.main()
