# Changelog

All notable changes to the certified Golomb–Dickman results are recorded in
this file. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
the project uses numeric release versions matching the certified digit count
(tags `v50000`, `v75000`, `v100000`, `v150000`).

## [150000] - 2026-12-19

### Added

- Certified 150,000-digit artefacts in [`150000/`](150000/):
  `golomb_dickman_150000_certified.txt` (SHA-256 `e33af290…`),
  `golomb_dickman_32.py` (producer v32), `run_gd.bat`,
  `golomb_dickman_150000_certified.txt.tuning.json`,
  `checkpoint_manifest.json`, and `SHA256SUMS.txt`.
- [`scripts/download_ckpt_150000.py`](scripts/download_ckpt_150000.py):
  standard-library downloader for the Zenodo checkpoint archive. It checks
  the pinned byte size and SHA-256 (`6455e6b9…`) before safe extraction to
  `150000/gd_rigorous_ckpt_150000/`.
- [`tests/test_150000_checkpoint.py`](tests/test_150000_checkpoint.py):
  certificate arithmetic, prefix/hash checks, manifest pins, metadata-vs-plan
  checks, complete file-set check, and the full exact chunk/sum audit.
- [`paper/main-150000.tex`](paper/main-150000.tex) and the compiled
  [`result_gd_150000.pdf`](result_gd_150000.pdf) (Tectonic 0.17.0):
  certificate parameters, error budget, audit limits, digit statistics,
  MathWorld comparison, prime-prefix status, Zenodo DOI, and checksums.
- [`audit/150000_statistics.py`](audit/150000_statistics.py) and
  [`audit/150000_statistics.json`](audit/150000_statistics.json):
  reproducible recomputation of every digit statistic quoted in the paper.
- [`audit/11-150000.md`](audit/11-150000.md): audit record for the
  150,000-digit certificate and checkpoint.
- [`RELEASE_v150000.md`](RELEASE_v150000.md): release notes, verification
  table and Zenodo/SHA-256 details.
- `.zenodo.json` metadata and Zenodo DOI badge in `README.md`.

### Changed

- `README.md` now describes the 150,000-digit result, the Zenodo archive,
  the download script, SHA-256 values, the `INCOMPLETE` verification status,
  and the digit statistics; 100,000 digits moved to the previous-results
  section.
- `paper/README.md`, `.zenodo.json`, and `CITATION.cff` updated to the
  150,000-digit release and its DOI.
- `.gitignore` now excludes `gd_rigorous_ckpt_150000/` and local archives
  (`*.tar.gz`, `*.zip`). The 150,000-digit checkpoint is about 2.1 GB and is
  archived on Zenodo instead of Git; earlier checkpoint directories remain
  tracked.

### Fixed

- `verification/audit_chunks.py` now reads `meta_v13.json` (and still reads
  `meta_v12.json`), resolving finding F-02 of the 100,000-digit audit
  (`audit/08-100000.md`). The v13-aware stock auditor passes on all 9,818
  chunks / 981,725 nodes, with `B = 1` and `C = 26015314799552944`.
- Producer provenance is clean for this run: `meta_v13.json` records
  `source_sha256` equal to SHA-256 of `150000/golomb_dickman_32.py`, and
  `run_gd.bat` invokes that script directly with no wrapper.

### Data

- Checkpoint archive `gd_rigorous_ckpt_150000.tar.gz` (2,231,567,879 bytes;
  SHA-256 `6455e6b9bef0aa5880e8f4ee0141305f8f8dc4ee3cc00206eafb994c70ae2948`)
  published on Zenodo under DOI `10.5281/zenodo.25365305`, license MIT.
- 9,820 archive members: 9,818 `c_*.pkl` chunks, `meta_v13.json`,
  `tuning_v32.json`; nodes `-477148 … 504576` (981,725 nodes).

### Verification

- Level A exact-integer certificate check: **PASS**; interval width
  `1.441 x 10^-150029` (log10 `-150028.8411085153…`, 28.84 guard digits).
- First 100,000 digits match the trusted 100,000-digit file byte-for-byte;
  first 75,000 digits match the trusted 75,000-digit hash.
- Checkpoint structure and exact-sum audit: **PASS**.
- Full independent Arb re-audit of all 981,725 nodes: **NOT_RUN**.
- Independent mpmath quadrature for the 150,000-digit range: **NOT_RUN**
  (earlier 320-digit agreement covers only the identical 100,000-digit
  prefix reported previously).
- Exhaustive prime-prefix scan for `100001 <= n <= 150000`: **completed as a separate local probable-prime scan** (artifacts in `Default Project\improved\golomb_dickman\golomb_150000_prime_scan_handoff`). Sieve to 10^6 left 2,031 candidates; all 2,031 tested (MR base 2, then BPSW for survivors; gmpy2 2.3.2). Result: COMPLETE, one probable-prime prefix at `n=114087`. This is BPSW/MR evidence, not an ECPP/APR-CL primality proof.
- Overall release status remains **INCOMPLETE** for the original 150000-digit release record (other NOT_RUN checks remain: full Arb replay / 150k-range mpmath quadrature). This extends a published computation; no record or priority is claimed.

## [100000] - 2026-11-29

### Added

- Certified 100,000-digit certificate, one-line digit file, OEIS b-file
  candidate, `paper/main-100000.tex`, and audit `audit/08-100000.md`.
- Exhaustive prime-prefix scan through `n = 100000`, finding the six
  published lengths and probable prime `n = 91528`.
- Zenodo DOI `10.5281/zenodo.24658344`.

### Notes

- Full Arb re-audit of 650,273 nodes **NOT_RUN** (sample 1,573 nodes
  contained); `gd_27_turbo.py` wrapper provenance gap recorded as F-01.
- 6,503 chunks / 650,273 nodes, `B = 1`, `C = 2761084895641957`.

## [75000] - 2026-11-26

### Added

- Certified 75,000-digit certificate, digit file, producer v27, 4,767
  checkpoint chunks (476,648 nodes), `paper/main-75000.tex` and
  `RELEASE_v75000.md`.
- Zenodo DOI `10.5281/zenodo.24567561` (concept DOI
  `10.5281/zenodo.24567560`).

### Notes

- Full Arb re-audit **NOT_RUN** (2,000 nodes sampled); overall `INCOMPLETE`.

## [50000] - 2026-11-16

### Added

- Certified 50,000-digit certificate (`S = 166293`), checkpoint and
  `paper/main.tex`.

## Earlier

- `[40000]` and `[40000-v2]` — 40,000-digit certificates (with a full
  Arb-replay record in `40000-v2/`, not run over the whole certificate).
- `old_version/30000/` — first 30,000-digit version.
