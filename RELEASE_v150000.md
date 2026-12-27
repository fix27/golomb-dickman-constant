# Release v150000 — 150,000 certified decimal digits of the Golomb–Dickman constant

Status: **release candidate / INCOMPLETE**. The exact-integer certificate
check and the full checkpoint structure and exact-sum audit pass; the full
independent Arb re-audit of all 981,725 nodes has **not** run. This is an
extension of a published computation, **not a world-record or priority
claim**.

- Repository: <https://github.com/fix27/golomb-dickman-constant>
- Version / tag: `150000` / `v150000`
- DOI (version record): [10.5281/zenodo.25365305](https://doi.org/10.5281/zenodo.25365305)
- License: MIT (code and data), see `LICENSE`
- Canonical manuscript: `paper/main-150000.tex`; compiled PDF
  `result_gd_150000.pdf`
- Checkpoint archive: `gd_rigorous_ckpt_150000.tar.gz` (Zenodo, not in Git)

## What is certified

$$\lambda=\int_0^\infty e^{-u-E_1(u)}\,du
 =0.624329988543550870992936383100837244\ldots$$

The certificate `150000/golomb_dickman_150000_certified.txt` contains integers
$\Lambda_-<\Lambda_+$ and scale $S=498486$ such that

$$\lambda\in\left[\frac{\Lambda_-}{2^S},\frac{\Lambda_+}{2^S}\right],
\qquad
\left\lfloor\frac{10^{150000}\Lambda_-}{2^S}\right\rfloor
=\left\lfloor\frac{10^{150000}\Lambda_+}{2^S}\right\rfloor .$$

The equal floors prove the first 150,000 decimal places **by truncation**, not
by floating-point rounding. Interval width:
$1.441755061\ldots\times10^{-150029}$, i.e. $\log_{10}=-150028.8411085153\ldots$
— about 28.84 guard digits beyond the 150,000th place. Integer width:
$2496376237965757326731439512127$.

## Method

- split $\lambda=\int_{\mathbb R}G(t)\,dt$ at $t=0$ and $t=2$;
- trapezoidal rule after the Takahashi–Mori substitution (double-exponential
  decay at both ends);
- $E_1$ by power series / Stieltjes continued fraction / asymptotic expansion,
  selected per node, with precision-ladder mode;
- each node enclosed in an Arb ball with directed rounding; the radius is
  checked inside the node routine, not assumed;
- explicit discretisation and tail bounds (Trefethen–Weideman) produce the
  integer corrections $B$, $T_R$, $T_L$ stored with the certificate.

Trust base: Arb correctness, the cited theorems, the elementary lemmas in the
source, and exact Python integer arithmetic. This is **not** a formalisation
in a proof assistant.

## Parameters

Key figures: $D=150\,000$, $G=30$, $E_{\mathrm{bits}}=498\,422$,
$S=498\,486$, $E_G=723\,411$, $h=27\,789\,185/2^{40}$
$\approx2.527411652408773\times10^{-5}$, $K_L=477\,148$, $K_R=504\,576$,
981,725 nodes in 9,818 chunks of 100 nodes, $B=1$,
$T_R=16\,837\,665\,893\,250\,413$, $T_L=9\,177\,648\,906\,302\,530$,
$C=B+T_R+T_L=26\,015\,314\,799\,552\,944$. The run plan is
`gd-checkpoint-v13` in `meta_v13.json`; `make_plan(150000)` matches all
recorded parameters. Full table: `paper/main-150000.tex` and
`audit/11-150000.md`.

## Platform, provenance and runtime

Recorded in `meta_v13.json`: `Windows-11-10.0.26300-SP0`, Python 3.14.6,
`python-flint` 0.9.0, producer v32, schema 13 (`gd-checkpoint-v13`),
`source_sha256 = 1bad8d48…` equal to SHA-256 of
`150000/golomb_dickman_32.py`. The run command in `150000/run_gd.bat` invokes
that script directly — no in-memory wrapper (unlike the 100,000-digit run):

```
python golomb_dickman_32.py certify --digits 150000 --guard 30 --bb-min-u 300 --cf-min-u 138500 --precision-ladder --rs-m 64 --chunk 100
```

No timing file or console log from the production run was preserved; the
CPU model, core count, wall-clock duration and CPU time are unknown. No
runtime is claimed.

## Files and SHA-256 (canonical LF, no BOM)

```text
e33af2903fbf84933cd8362745f724a71e11536c1161c7853526e1095d13cbe9  golomb_dickman_150000_certified.txt
58d31c421debba20cc95b1984ff7bf6e9ba94f9ad7a1e7e4537bbf241b10b2da  150000 digits, followed by LF
1bad8d4870bffd6caf29df62b20bdeb571aedc8646cd8ed51f1b80b5214865b3  golomb_dickman_32.py
57dc329bc54b22a9597933c65d8bb12fd499126f6d36e889d53de873285b0279  golomb_dickman_150000_certified.txt.tuning.json
0898b1790456a0a7fa9aec2d6140c5f323e247e1405c30558ef57864e65c6128  gd_rigorous_ckpt_150000/meta_v13.json
a2c750936926a3f1871872b2696e55291ccae04614ce576bb12f2e5cb1f7cfcb  gd_rigorous_ckpt_150000/tuning_v32.json
6455e6b9bef0aa5880e8f4ee0141305f8f8dc4ee3cc00206eafb994c70ae2948  gd_rigorous_ckpt_150000.tar.gz
```

Full manifest: `150000/SHA256SUMS.txt`. A hash binds a name to bytes only;
`verify_certificate.py --sha256-manifest` prints `MATCH (manifest)` rather
than an unconditional `OK`.

## Verification status

| Check | Status |
|---|---|
| exact integer check of all 150,000 digits (`verify_certificate.py`) | PASS |
| OEIS A084945 prefix (102 digits) | PASS |
| first 100,000 / 75,000 digits match trusted earlier hashes | PASS |
| `make_plan(150000)` vs `meta_v13.json`; producer SHA-256 match | PASS |
| 9,818 chunks, 981,725 nodes, no gaps/duplicates; `B`, `C`, width | PASS |
| metadata/tuning/file-set/manifest tests | PASS |
| independent Arb replay of all 981,725 nodes | **NOT_RUN** (no sample for 150k in this release) |
| independent mpmath quadrature for the 150,000-digit range | **NOT_RUN** (earlier 320-digit agreement covers the identical 100,000-digit prefix) |
| exhaustive prime-prefix scan for `100001 <= n <= 150000` | **PASS (probable-prime scan, local artifacts)** - sieve to 10^6 left 2,031 candidates; all 2,031 tested (MR base 2 then BPSW for survivors, gmpy2 2.3.2). Result: COMPLETE, one probable-prime prefix found at `n=114087`. Not a primality proof (no ECPP/APR-CL). Artifacts/log: `Default Project\improved\golomb_dickman\golomb_150000_prime_scan_handoff` (`prefix150_prime_scan.json`, `logs/scan150_20261221_160212.log`). |
| MathWorld digit-count table first four columns | PASS (reproduced from the certified string) |
| PDF compilation of `paper/main-150000.tex` | PASS (Tectonic 0.17.0) |

Normality of $\lambda$ remains open; digit statistics are descriptive
consistency checks only. Details: `audit/11-150000.md`, `README.md`, and
`paper/main-150000.tex`.

## Reproduce

```bash
python verification/verify_certificate.py \
    --cert 150000/golomb_dickman_150000_certified.txt
python scripts/download_ckpt_150000.py
python verification/audit_chunks.py \
    --ckpt 150000/gd_rigorous_ckpt_150000 \
    --cert 150000/golomb_dickman_150000_certified.txt
python -m unittest tests.test_150000_checkpoint -v
```

Both the certificate check and the chunk audit use only the Python standard
library and exact integer arithmetic. For the digit statistics:

```bash
python audit/150000_statistics.py \
    --cert 150000/golomb_dickman_150000_certified.txt \
    --json audit/150000_statistics.json
```

Full production: `cd 150000` and run `run_gd.bat` / the command above (hours,
checkpointed; use an empty checkpoint directory). It requires
`python-flint==0.9.0` (recorded) and Python 3.11+.

## Zenodo

Checkpoint archive published on Zenodo as record `25365305`, version DOI
`10.5281/zenodo.25365305`: <https://zenodo.org/records/25365305>. The archive
`gd_rigorous_ckpt_150000.tar.gz` is 2,231,567,879 bytes with SHA-256
`6455e6b9bef0aa5880e8f4ee0141305f8f8dc4ee3cc00206eafb994c70ae2948`; it
contains 9,820 files (9,818 chunks, `meta_v13.json`, `tuning_v32.json`)
under the root directory `gd_rigorous_ckpt_150000/`. License: MIT. It is
downloaded and verified by `scripts/download_ckpt_150000.py`; the URL is
recorded in `150000/checkpoint_manifest.json`.
