# arXiv preprint

Three self-contained LaTeX articles are provided:

- `main.tex` describes the earlier 50,000-digit certificate;
- `main-75000.tex` describes the 75,000-digit certificate (superseded);
- `main-100000.tex` is the current article: the 100,000-digit
  certificate, its error budget, the audit limits, and the digit
  statistics. Its exact-integer checks pass; the full independent Arb
  re-audit of all 650,273 nodes is `NOT_RUN`, and the run used a wrapper
  that changed three resource-selection functions in memory.

Compile the manuscript you need (replace `main-100000.tex` with `main.tex`
or `main-75000.tex` for the earlier results); a second pass resolves the
table of contents:

```bash
pdflatex main-100000.tex
pdflatex main-100000.tex
# or: tectonic main-100000.tex
```

No PDF is committed and no TeX engine was available on the packaging machine;
compilation is `NOT_RUN` there.

## What the paper claims

- the interval $[\Lambda_-,\Lambda_+]$ is a certificate for the first
  50,000 decimal digits, with width $10^{-50042.3574}$ (historical result);
  the 75,000-digit result belongs to [`main-75000.tex`](main-75000.tex)
  and [`../75000/README.md`](../75000/README.md);
- the current 100,000-digit claim, with width $9.533\times10^{-100044}$,
  belongs to [`main-100000.tex`](main-100000.tex) and
  [`../audit/08-100000.md`](../audit/08-100000.md); its digit-count table
  reproduces MathWorld's four published columns exactly and adds the
  $10^5$ column that the page does not print;
- every number in the error budget is either an exact integer or an
  outward-rounded bound;
- the verifier needs only exact integer arithmetic;
- the digit measurements and the A225242 extension are consequences of
  the certified string, not of a floating-point computation.

## What it does not claim

- it is not a formal proof in Coq/Lean; the trust base is Arb plus the
  cited theorems;
- the independent Arb re-audit of all nodes was not executed on the
  packaging machine; for 75k only 2,000 of 476,648 nodes were rechecked;
- no claim about the normality of $\lambda$ or about priority/record.

Full protocol semantics and the complete list of caveats are in
[`../verification/README.md`](../verification/README.md) and
[`../75000/README.md`](../75000/README.md), not duplicated here.

## Files

| File | Purpose |
|---|---|
| `main.tex` | the article for the 50,000-digit result (bibliography inline) |
| `main-75000.tex` | the article for the 75,000-digit result (bibliography inline) |
| `main-100000.tex` | the current article: 100,000-digit certificate and digit statistics |
| `ARXIV_SUBMISSION.md` | historical 50,000-digit arXiv form; not the 75k metadata |
| `README.md` | this file |

A PDF is not checked into the repository; build it from
`main-100000.tex`.

## Suggested arXiv metadata

- **Primary category:** math.NA
- **Cross-list:** cs.MS (and optionally math.NT)
- **License:** CC BY 4.0
- **Comments:** 8 pages, 2 tables. Code, certificate and OEIS b-file:
  https://github.com/fix27/golomb-dickman-constant

The abstract for the submission form is in `ARXIV_SUBMISSION.md`.
