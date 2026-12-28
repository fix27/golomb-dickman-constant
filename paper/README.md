# arXiv preprints

Four self-contained LaTeX articles are provided:

- `main-150000.tex` is the current article: the 150,000-digit certificate,
  its error budget, the audit limits, digit statistics, the MathWorld
  comparison, and the status of the prime-prefix search. Its exact-integer
  checks pass; the full independent Arb re-audit of all 981,725 nodes is
  `NOT_RUN`. The run used the v32 producer directly, and the producer hash is
  recorded in `meta_v13.json`.
- `main-100000.tex` describes the 100,000-digit certificate (superseded);
  its run used `gd_27_turbo.py`, a wrapper that changed three
  resource-selection functions in memory.
- `main-75000.tex` describes the 75,000-digit certificate (superseded).
- `main.tex` describes the earlier 50,000-digit certificate.

Compile the manuscript you need (replace `main-150000.tex` with
`main-100000.tex`, `main-75000.tex` or `main.tex` for the earlier results);
a second pass resolves the table of contents:

```bash
pdflatex main-150000.tex
pdflatex main-150000.tex
# or: tectonic -X compile main-150000.tex
```

The compiled current PDF is committed at
[`../result_gd_150000.pdf`](../result_gd_150000.pdf); it was built with
Tectonic 0.17.0. Earlier releases did not commit PDFs.

## What the paper claims

- the interval $[\Lambda_-,\Lambda_+]$ is a certificate for the first
  150,000 decimal digits, with width
  $1.441755061\ldots\times10^{-150029}$ (log10
  $-150028.8411085153\ldots$, about 28.84 guard digits);
- the certificate parameters and error budget are recomputed from
  `150000/golomb_dickman_150000_certified.txt` and `meta_v13.json`;
- the digit-count table reproduces MathWorld's four published columns
  exactly and adds the $10^5$ and $150{,}000$ columns that the page does not
  print;
- every number in the error budget is either an exact integer or an
  outward-rounded bound;
- the verifier needs only exact integer arithmetic;
- the digit measurements, the A225242 extension, and the repeated-pattern
  statistics are consequences of the certified string, not of a
  floating-point computation;
- the first 100,000 digits carry the earlier exhaustive prime-prefix scan;
  a separate exhaustive probable-prime scan of
  $100{,}001\le n\le150{,}000$ found the additional probable-prime length
  $n=114{,}087$ (BPSW/Miller--Rabin; no ECPP/APR-CL proof).

## What it does not claim

- it is not a formal proof in Coq/Lean; the trust base is Arb plus the
  cited theorems;
- the independent Arb re-audit of all 981,725 nodes was not executed; the
  overall status is `INCOMPLETE`, not `PASS`;
- no claim about the normality of $\lambda$ or about priority/record;
- no proved-prime claim for the probable-prime prefix lengths
  $91{,}528$ and $114{,}087$; both rest on BPSW/Miller--Rabin evidence,
  and the $100{,}001\le n\le150{,}000$ scan was not part of the original
  150,000-digit release audit.

Full protocol semantics and the complete list of caveats are in
[`../verification/README.md`](../verification/README.md),
[`../audit/11-150000.md`](../audit/11-150000.md), and
[`../RELEASE_v150000.md`](../RELEASE_v150000.md), not duplicated here.

## Files

| File | Purpose |
|---|---|
| `main-150000.tex` | the current article: 150,000-digit certificate, digit statistics and audit limits |
| `main-100000.tex` | the article for the 100,000-digit result (superseded) |
| `main-75000.tex` | the article for the 75,000-digit result (superseded) |
| `main.tex` | the article for the 50,000-digit result (bibliography inline) |
| `ARXIV_SUBMISSION.md` | historical 50,000-digit arXiv form; not current metadata |
| `README.md` | this file |

A PDF is not checked into `paper/`; the current compiled PDF is
`../result_gd_150000.pdf`. Build the source with `main-150000.tex`.

## Suggested arXiv metadata

- **Primary category:** math.NA
- **Cross-list:** cs.MS (and optionally math.NT)
- **License:** CC BY 4.0
- **Comments:** about 10 pages, 7 tables. Code, certificate, checkpoint
  archive and Zenodo DOI:
  https://github.com/fix27/golomb-dickman-constant

The abstract for the older submission form is in `ARXIV_SUBMISSION.md`.
