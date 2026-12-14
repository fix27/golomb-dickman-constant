# MathWorld digit-count table vs the certified expansion

Checked 2026-12-14 against
<https://mathworld.wolfram.com/Golomb-DickmanConstantDigits.html>
(page footer still says `Last Updated: Mon Nov 23 2026`; the table and the
normality sentence are unchanged since the 2026-11-23 snapshot in
`../evidence/mathworld_mention_2026-11-23/`).

## The claim being checked

The page says:

> It is not known if $\lambda$ is normal in base 10. The following table gives
> reported counts of each decimal digit $d$ in the first $10^n$ decimal digits
> after the decimal point.

| $d$ | $10^1$ | $10^2$ | $10^3$ | $10^4$ |
|---:|---:|---:|---:|---:|
| 0 | 0 | 9 | 89 | 987 |
| 1 | 0 | 7 | 108 | 999 |
| 2 | 2 | 12 | 93 | 996 |
| 3 | 1 | 10 | 94 | 989 |
| 4 | 1 | 9 | 100 | 1021 |
| 5 | 1 | 12 | 98 | 983 |
| 6 | 1 | 10 | 104 | 1042 |
| 7 | 0 | 5 | 96 | 995 |
| 8 | 2 | 14 | 109 | 993 |
| 9 | 2 | 12 | 109 | 995 |

## Result: all four columns match, digit for digit

Counts were computed from the certified 100,000-digit expansion
`golomb_dickman_100000_digits.txt` (prefixes only; no rounding, no
normalisation of the digit string).

| prefix | page | certified expansion | verdict |
|---|---|---|---|
| $10^1$ | `0 0 2 1 1 1 1 0 2 2` | `0 0 2 1 1 1 1 0 2 2` | MATCH |
| $10^2$ | `9 7 12 10 9 12 10 5 14 12` | `9 7 12 10 9 12 10 5 14 12` | MATCH |
| $10^3$ | `89 108 93 94 100 98 104 96 109 109` | `89 108 93 94 100 98 104 96 109 109` | MATCH |
| $10^4$ | `987 999 996 989 1021 983 1042 995 993 995` | same | MATCH |

The repository already encodes this as `EXPECTED_COUNTS` in
`verification/mathworld_checks.py`; the result there is PASS as well.

## Extension: the $10^5$ column the page does not print

The certified file now reaches 100,000 digits, so the next column can be
supplied:

| $d$ | $10^5$ |
|---:|---:|
| 0 | 9972 |
| 1 | 9942 |
| 2 | 9976 |
| 3 | 10029 |
| 4 | 9994 |
| 5 | 10006 |
| 6 | 9911 |
| 7 | 10133 |
| 8 | 10008 |
| 9 | 10029 |

Sum: 100,000. These counts are a description of the certified string, not a
new certification: the digits are proved by the 100,000-digit interval
certificate, and counting them is exact integer work.

## Consistency with a uniform distribution (descriptive only)

| prefix | $\chi^2$ (9 df) | $p$ (upper tail) | largest deviation |
|---|---:|---:|---:|
| $10^3$ | 4.6800 | 0.861 | 11 |
| $10^4$ | 2.9000 | 0.968 | 42 |
| $10^5$ | 3.2152 | 0.955 | 133 |

Nothing here is surprising for iid uniform digits. The counts neither prove
nor disprove normality: they are a finite-prefix statistic, the chi-square
test is a description with an assumed null, and normality of $\lambda$ in
base 10 remains open. The page's sentence "It is not known if $\lambda$ is
normal in base 10" is correct and should stay.

## Provenance of the source digits

```text
command:
  python verification/verify_certificate.py \
      --cert 100000/golomb_dickman_100000_certified.txt \
      --digits-file golomb_dickman_100000_digits.txt

verdict : OK: 100000 digits certified (interval arithmetic), exit 0
scale   : S = 332390
width   : 9.533 x 10^-100044  (43 guard digits)

sha256 (computed, no trusted manifest for the 100000 bundle):
  210dd362d0460548f61294c38c8fa9df47ed453f5bd62275eafac35c4ef1fc7c  golomb_dickman_100000_certified.txt
  3b208a1177a78cb5838842992ae5d760d6e8c0d22580bec0335aaa196ac45952  golomb_dickman_100000_digits.txt
```

The two hashes are `computed, UNVERIFIED` in the sense of
`verify_certificate.py`: no manifest records them, so they are a fingerprint,
not a match against a trusted reference. The certificate check itself passed.

## What could be sent to MathWorld

A short note with the $10^5$ column, the certificate parameters above, and a
repository link; no request for recognition, and no claim that 100,000 digits
settle normality. Send only after the 100,000-digit release has a DOI, so the
link in the note is archival.

## Reproduce

```bash
python - <<'PY'
text = open("golomb_dickman_100000_digits.txt", encoding="ascii").read().strip()
for n in (10, 100, 1000, 10000, 100000):
    print(n, [text[:n].count(str(d)) for d in range(10)])
PY
```
