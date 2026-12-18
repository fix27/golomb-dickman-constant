#!/usr/bin/env python3
"""Descriptive statistics of the certified 150,000-digit expansion of lambda.

The script reads the digit string from line 4 of the four-line certificate
(no external data files), recomputes every number quoted in
paper/main-150000.tex, and writes a JSON report.  All tests are descriptive
consistency checks under explicit reference models; none of them proves
normality or randomness of the Golomb--Dickman constant.

Usage:
    python audit/150000_statistics.py \
        --cert 150000/golomb_dickman_150000_certified.txt \
        --json audit/150000_statistics.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import mpmath as mp

D = 150_000


def read_digits(cert: Path) -> tuple[str, dict[str, object]]:
    raw = cert.read_bytes()
    lines = raw.split(b"\n")
    header = lines[0].decode("ascii")
    line4 = lines[3].decode("ascii")
    if not line4.startswith("0."):
        raise SystemExit("line 4 does not start with 0.")
    digits = line4[2:]
    if len(digits) != D or not digits.isdigit():
        raise SystemExit(f"expected {D} digits, got {len(digits)}")
    sums = {
        "certificate_sha256": hashlib.sha256(raw).hexdigest(),
        "digits_sha256_with_lf": hashlib.sha256((digits + "\n").encode("ascii")).hexdigest(),
        "header": header,
    }
    return digits, sums


def chi2_sf(stat: float, df: int) -> float:
    """Upper tail P(Chi^2_df >= stat), regularised incomplete gamma."""
    return float(mp.gammainc(mp.mpf(df) / 2, mp.mpf(stat) / 2, mp.inf, regularized=True))


def chi2_uniform(counts: dict[str, int], categories: int, total: int) -> dict[str, float]:
    expected = total / categories
    stat = sum((counts.get(str(i), 0) - expected) ** 2 for i in range(categories)) / expected
    # Build keys as zero-padded words for k=2,3.
    if categories in (100, 1000):
        width = 2 if categories == 100 else 3
        vals = [counts.get(f"{i:0{width}d}", 0) for i in range(categories)]
        stat = sum((c - expected) ** 2 for c in vals) / expected
    else:
        vals = [counts.get(str(i), 0) for i in range(10)]
        stat = sum((c - expected) ** 2 for c in vals) / expected
    return {"statistic": stat, "df": categories - 1, "p_value": chi2_sf(stat, categories - 1)}


def single_digit_stats(s: str) -> dict[str, object]:
    n = len(s)
    counts = {str(d): s.count(str(d)) for d in range(10)}
    exp = n / 10
    test = chi2_uniform(counts, 10, n)
    entropy = -sum((c / n) * math.log2(c / n) for c in counts.values() if c)
    return {
        "counts": counts,
        "expected": exp,
        "differences": {k: v - int(exp) for k, v in counts.items()},
        "chi2": test,
        "entropy_bits": entropy,
        "max_entropy_bits": math.log2(10),
    }


def ngram_disjoint(s: str) -> list[dict[str, object]]:
    n = len(s)
    rows = []
    for k in (1, 2, 3):
        blocks = n // k
        counts: dict[str, int] = {}
        for j in range(blocks):
            w = s[j * k:(j + 1) * k]
            counts[w] = counts.get(w, 0) + 1
        cats = 10 ** k
        exp = blocks / cats
        if k == 1:
            vals = [counts.get(str(i), 0) for i in range(10)]
        else:
            vals = [counts.get(f"{i:0{k}d}", 0) for i in range(cats)]
        stat = sum((c - exp) ** 2 for c in vals) / exp
        rows.append({
            "k": k, "blocks": blocks, "categories": cats,
            "chi2": stat, "df": cats - 1, "p_value": chi2_sf(stat, cats - 1),
        })
    return rows


def coverage(s: str) -> list[dict[str, object]]:
    n = len(s)
    rows = []
    for k in range(1, 7):
        seen: set[str] = set()
        last_new = None
        last_count = 0
        for i in range(n - k + 1):
            w = s[i:i + k]
            if w not in seen:
                seen.add(w)
                last_new = (w, i + 1, i + k)
                last_count = len(seen)
        rows.append({
            "k": k, "windows": n - k + 1, "unique": len(seen),
            "possible": 10 ** k, "coverage_pct": 100.0 * len(seen) / 10 ** k,
            "last_new_word": last_new[0], "last_new_start": last_new[1],
            "last_new_end": last_new[2],
        })
    return rows


def five_gram_accumulation(s: str) -> list[dict[str, object]]:
    k = 5
    total_windows = len(s) - k + 1
    stops = list(range(10_000, total_windows, 10_000)) + [total_windows]
    stop_set = set(stops)
    seen: set[str] = set()
    rows = []
    for m in range(1, total_windows + 1):
        w = s[m - 1:m - 1 + k]
        seen.add(w)
        if m in stop_set:
            bench = 100_000 * (1 - (1 - mp.mpf(1) / 100_000) ** m)
            rows.append({"m": m, "observed": len(seen), "benchmark": float(bench)})
    return rows


def runs(s: str) -> dict[str, object]:
    n = len(s)
    all_runs = []
    starts5 = []
    i = 0
    longest = 0
    while i < n:
        j = i + 1
        while j < n and s[j] == s[i]:
            j += 1
        length = j - i
        longest = max(longest, length)
        if length >= 5:
            all_runs.append({"start": i + 1, "end": j, "length": length, "digit": s[i]})
        i = j
    expected_max6 = (n - 7) * 10 ** -5 * (mp.mpf(9) / 10) ** 2 + 2 * 10 ** -5 * (mp.mpf(9) / 10)
    return {
        "longest_run": longest,
        "runs_at_least_5": all_runs,
        "runs_of_length_5": sum(1 for r in all_runs if r["length"] == 5),
        "runs_of_length_6": sum(1 for r in all_runs if r["length"] == 6),
        "expected_maximal_runs_of_exactly_6": float(expected_max6),
    }


def earls(s: str) -> dict[str, object]:
    out = {}
    for n in range(1, 10):
        pos = s.find(str(n) * n)
        out[str(n)] = None if pos < 0 else pos + 1
    return out


def pandigital(s: str) -> dict[str, object]:
    n = len(s)
    target = set("0123456789")
    cnt = 0
    for i in range(n - 9):
        if set(s[i:i + 10]) == target:
            cnt += 1
    expected = (n - 9) * math.factorial(10) / 10 ** 10
    return {
        "pan_digital_windows": cnt,
        "expected": expected,
        "count_0123456789": s.count("0123456789"),
        "count_9876543210": s.count("9876543210"),
        "expected_each_specified": (n - 9) / 10 ** 10,
    }


def block_homogeneity(s: str) -> dict[str, object]:
    n = len(s)
    blocks = 10
    size = n // blocks
    if size * blocks != n:
        raise SystemExit("length is not divisible into ten equal blocks")
    table = [[0] * 10 for _ in range(blocks)]
    for b in range(blocks):
        seg = s[b * size:(b + 1) * size]
        for d in range(10):
            table[b][d] = seg.count(str(d))
    col = [sum(table[b][d] for b in range(blocks)) for d in range(10)]
    row = [sum(table[b]) for b in range(blocks)]
    total = sum(row)
    stat = 0.0
    for b in range(blocks):
        for d in range(10):
            e = row[b] * col[d] / total
            stat += (table[b][d] - e) ** 2 / e
    return {
        "block_size": size, "chi2": stat, "df": (blocks - 1) * 9,
        "p_value": chi2_sf(stat, (blocks - 1) * 9),
    }


def binomial_two_sided(n: int, k: int, p: float) -> dict[str, object]:
    """Exact two-sided binomial p-value: sum of P(i) with P(i) <= P(k)."""
    mp.mp.dps = 60
    logp = mp.log(p)
    logq = mp.log(1 - p)

    def logpmf(i: int):
        return (mp.loggamma(n + 1) - mp.loggamma(i + 1) - mp.loggamma(n - i + 1)
                + i * logp + (n - i) * logq)

    lpk = logpmf(k)
    p_k = mp.exp(lpk)
    total = mp.mpf(0)
    # Walk outward from k while pmf is <= p_k; the pmf is unimodal.
    # Left side.
    i = k
    while i >= 0:
        lp = logpmf(i)
        if lp > lpk + mp.mpf("1e-50"):
            break
        total += mp.exp(lp)
        i -= 1
    # Right side, skipping k itself.
    i = k + 1
    while i <= n:
        lp = logpmf(i)
        if lp > lpk + mp.mpf("1e-50"):
            break
        total += mp.exp(lp)
        i += 1
    return {"n": n, "k": k, "p": p, "p_value": float(min(total, mp.mpf(1))),
            "p_value_high_precision": mp.nstr(total, 20), "pmf_at_k": float(p_k)}


def adjacent_and_autocorrelation(s: str) -> dict[str, object]:
    import numpy as np
    n = len(s)
    eq = sum(1 for i in range(n - 1) if s[i] == s[i + 1])
    binom = binomial_two_sided(n - 1, eq, 0.1)
    a = np.frombuffer(s.encode("ascii"), dtype=np.uint8).astype(np.float64) - ord("0")
    best = (0.0, 0)
    for lag in range(1, 101):
        x = a[:-lag]
        y = a[lag:]
        c = float(np.corrcoef(x, y)[0, 1])
        if abs(c) > abs(best[0]):
            best = (c, lag)
    return {
        "adjacent_equal_pairs": eq, "neighbour_pairs": n - 1,
        "expected_adjacent": (n - 1) / 10,
        "binomial_test": binom,
        "autocorr_max_abs": abs(best[0]), "autocorr_max_value": best[0],
        "autocorr_lag": best[1],
    }


def suffix_array(s: str) -> list[int]:
    """Prefix-doubling suffix array for a decimal string."""
    n = len(s)
    sa = list(range(n))
    rank = [ord(c) for c in s]
    k = 1
    tmp = [0] * n
    while True:
        sa.sort(key=lambda i: (rank[i], rank[i + k] if i + k < n else -1))
        tmp[sa[0]] = 0
        for j in range(1, n):
            a, b = sa[j - 1], sa[j]
            prev = (rank[a], rank[a + k] if a + k < n else -1)
            cur = (rank[b], rank[b + k] if b + k < n else -1)
            tmp[b] = tmp[a] + (1 if cur != prev else 0)
        rank, tmp = tmp, rank
        if rank[sa[-1]] == n - 1:
            break
        k *= 2
    return sa


def repeated_substrings(s: str) -> dict[str, object]:
    n = len(s)
    sa = suffix_array(s)
    rank = [0] * n
    for idx, pos in enumerate(sa):
        rank[pos] = idx
    lcp = [0] * n  # lcp[i] = LCP(sa[i-1], sa[i]), lcp[0]=0
    h = 0
    for i in range(n):
        r = rank[i]
        if r == 0:
            continue
        j = sa[r - 1]
        while i + h < n and j + h < n and s[i + h] == s[j + h]:
            h += 1
        lcp[r] = h
        if h:
            h -= 1
    maxlen = max(lcp)
    # Groups of adjacent suffixes connected by lcp >= maxlen.
    groups = []
    i = 1
    while i < n:
        if lcp[i] >= maxlen:
            j = i
            while j + 1 < n and lcp[j + 1] >= maxlen:
                j += 1
            positions = sorted(sa[t] + 1 for t in range(i - 1, j + 1))
            groups.append({"text": s[sa[i - 1]:sa[i - 1] + maxlen], "positions": positions})
            i = j + 1
        else:
            i += 1
    return {"longest_repeat_length": maxlen, "distinct_repeats": groups,
            "max_lcp_next": max(lcp) if lcp else 0}


def longest_palindrome(s: str) -> dict[str, object]:
    # Manacher odd/even.
    n = len(s)
    d1 = [0] * n
    l, r = 0, -1
    for i in range(n):
        k = 1 if i > r else min(d1[l + r - i], r - i + 1)
        while i - k >= 0 and i + k < n and s[i - k] == s[i + k]:
            k += 1
        d1[i] = k
        if i + k - 1 > r:
            l, r = i - k + 1, i + k - 1
    d2 = [0] * n
    l, r = 0, -1
    for i in range(n):
        k = 0 if i > r else min(d2[l + r - i + 1], r - i + 1)
        while i - k - 1 >= 0 and i + k < n and s[i - k - 1] == s[i + k]:
            k += 1
        d2[i] = k
        if i + k - 1 > r:
            l, r = i - k, i + k - 1
    best = max(2 * max(d1) - 1, 2 * max(d2))
    found = []
    for i, k in enumerate(d1):
        if 2 * k - 1 == best:
            found.append({"start": i - k + 2, "length": 2 * k - 1,
                          "text": s[i - k + 1:i + k]})
    for i, k in enumerate(d2):
        if 2 * k == best:
            found.append({"start": i - k + 1, "length": 2 * k,
                          "text": s[i - k:i + k]})
    found.sort(key=lambda x: x["start"])
    return {"longest_palindrome_length": best, "occurrences": found}


def prefix_counts(s: str) -> dict[str, object]:
    out = {}
    for n in (10, 100, 1000, 10000, 100000, 150000):
        seg = s[:n]
        out[str(n)] = {str(d): seg.count(str(d)) for d in range(10)}
    # chi-square for 10^4 prefix for the comparison paragraph
    return out


def first_positions(s: str) -> list[int]:
    return [s.find(str(d)) + 1 for d in range(10)]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cert", type=Path, required=True)
    ap.add_argument("--json", type=Path, default=None)
    args = ap.parse_args()
    s, sums = read_digits(args.cert)
    report = {
        "digits": D,
        "sums": sums,
        "first_60": s[:60],
        "last_60": s[-60:],
        "single_digit": single_digit_stats(s),
        "ngram_disjoint": ngram_disjoint(s),
        "coverage": coverage(s),
        "five_gram_accumulation": five_gram_accumulation(s),
        "runs": runs(s),
        "earls": earls(s),
        "pandigital": pandigital(s),
        "homogeneity": block_homogeneity(s),
        "adjacent_and_autocorrelation": adjacent_and_autocorrelation(s),
        "repeated": repeated_substrings(s),
        "palindrome": longest_palindrome(s),
        "prefix_counts": prefix_counts(s),
        "first_positions": first_positions(s),
    }
    text = json.dumps(report, indent=2, ensure_ascii=False)
    if args.json:
        args.json.write_text(text + "\n", encoding="utf-8", newline="\n")
    print(text)


if __name__ == "__main__":
    main()
