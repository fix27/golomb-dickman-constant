# -*- coding: utf-8 -*-
"""
Golomb–Dickman constant: rigorous interval-arithmetic certificate
=================================================================

λ = ∫₀^∞ F(u) du,  F(u) = e^{−u − E₁(u)},  E₁(u) = ∫_u^∞ e^{−s}/s ds

λ ≈ 0.62432998854355087099293638310083724417964262018052928697355190249…

The certificate gives integer bounds [Λ₋, Λ₊] ∋ λ with
    ⌊10^D Λ₋⌋ = ⌊10^D Λ₊⌋,
so the first D decimal digits are proven by truncation (not rounding).

This file is self-contained: it contains the complete mathematical proof
(§1), the implementation (§2–§8), and the CLI entry point (§9).  The
external trust base is limited to

  (i)   correctness of python-flint / Arb,
  (ii)  the trapezoidal theorem of Trefethen–Weideman,
  (iii) the classical Stieltjes theorem on positive S-fractions
        (convergence and alternation),
  (iv)  the classical Stieltjes expansion of a determinate moment
        problem into a J-fraction (Jacobi-matrix resolvent),
  (v)   exact integer arithmetic of CPython.

The S→J contraction used in Lemma 7, step 3 is NOT part of the trust
base: it is proved from first principles in Lemma 7, step 3 below.

Independent cross-checks.  In addition to the primary Arb computation,
the program provides several INDEPENDENT checks that STRENGTHEN
confidence without replacing the trust in Arb.  Every cross-check raises
ArithmeticError on mismatch; the CLI aggregates statuses and exits
non-zero on any failure.

  * exact rational tests of Lemma 7 (Fraction arithmetic): the
    recurrence, the determinant identity, alternation of consecutive
    convergents, the S→J contraction at sampled x, and the S→J
    contraction as polynomial identities.  Run automatically at startup.
  * mpmath (non-interval) recomputation of selected nodes.
  * a second interval-style check: native mpmath.iv if available.  When
    the mpmath.iv context is broken (a known bug in mpmath ≥ 1.4.1) the
    check degrades to a two-precision consistency comparison
    (_mpmath_two_precision_consistency).  That fallback is NOT an interval
    enclosure: it only shows that mpmath agrees with Arb to ~dps-10
    digits.  crosscheck_report prints a caveat when it is used.
  * direct numerical check of cf_f_hull against mpmath.e1 on a grid of u.
  * forced-branch exercise (series / cf / asym) on appropriate nodes.
    The asym branch is forced through the production entry point
    node_ball(k, pl, force="asym"), so asym_K(), the parity adjustment and
    _eval_asym() run on real plan nodes; the synthetic large-u formula
    test is kept as an additional check of the expansion.
  * critical-path audit of to_fixed, series_S, cf_f_hull and the asym
    branch against exact dyadic arithmetic and high-precision mpmath,
    reporting the effective number of verified digits.
  * full-quadrature alt-h comparison — computes the FULL λ interval twice
    (once with step h, once with 0.9·h) and checks overlap.
  * precision ladder — runs the same node at two precisions and compares
    Arb intervals directly (no float conversion).
  * boundary tests for Lemma 7 at extreme z.

The final certificate is issued only if the primary Arb run succeeds
with rad < eps in every node AND the certified digits agree with the
known prefix of OEIS A084945 (up to min(D, len(KNOWN)) digits).

Parity conventions (defensive).  The tail bounds of Lemma 1(c,d) have a
sign that depends on the truncation index.  The code uses a symmetric
ball [−rem, +rem] for the remainder (arb(0, rem) = {x : |x| ≤ rem}), so
the sign is irrelevant for inclusion.  In addition, and as a defensive
measure against any future change of convention, the code forces the
truncation index into the "safe" parity:

  * in the power-series branch the naive sum exits only on odd k, and
    the rectangular splitting uses an even block size (asserted);
  * in the asymptotic branch the index K is forced to be even.

Under either convention (symmetric [−rem, +rem] or one-sided [0, rem])
the returned ball contains the true value.

Version note (v34).  Performance hardening on top of v33, ported from the
Glaisher–Kinkelin producer v6.  The only change is an exact radius test:
_rad_at_most_pow2() checks rad(x) <= 2^-bits by bit_length on the small
Arb radius mantissa, without a Fraction/gcd.  _e1_ball() and _e1_bb() use it
instead of the (possibly one bit loose) upper bound _rad_log2_upper(), so a
radius already at a power-of-two threshold is not sent through an extra
precision retry or bit-burst fallback.  Formulae, plan, certificate format and
checkpoint schema are otherwise identical to v33; v34 has its own fingerprint
(VERSION = "34", source hash, tuning_v34.json) and must start from a fresh
--ckpt.  Real Arb validation of v34 has not been run; overall status remains
INCOMPLETE.

Version note (v33).  Performance and audit hardening on top of v32; the
formulae, the proof structure, the plan's h and the target radii are
unchanged, but cache eviction and a few arithmetic associations differ, so
v33 has its own fingerprint (VERSION = "33", source hash, tuning_v33.json)
and must start from a fresh --ckpt.  v32's source, certificates and
checksums are left untouched.  Changes:

  1. Bounded LRU caches with hit/miss/eviction counters: _POW2_CACHE and
     _BB_P2_CACHE (256 entries each) and _ANCHORS (64 entries).  In v32
     _POW2_CACHE grew without bound because cf_f_hull() calls
     pow2_ball(-gap_bits) with a node-dependent exponent, _bb_p2() was not
     cached at all, and _ANCHORS.clear() discarded every anchor as soon as
     the 65th appeared.  cache_stats() returns the counters and current
     occupancies.
  2. _mk_u() multiplies hA * k once (the v32 code did it twice, once at
     em_bits for exp(-hk) and again at the caller's precision); the same
     high-precision product is used in both places.  This changes rounding
     of em slightly when the caller precision exceeds em_bits.
  3. cf_f_hull() takes a block parameter (default CF_BLOCK = 32, the v32
     value) so bench --cf-blocks can measure 16/32/64/128 without changing
     the canonical default.
  4. _eval_asym() computes 1/u once and uses multiplication by that ball
     in both recurrences instead of 2K+1 separate divisions.  This is an
     algebraically identical regrouping in Arb.
  5. Bit-burst audit: _bb_tail_radius() now refuses bound (ii) unless the
     Arb lower endpoint of a proves N < a; _bb_choose_and_bound() accepts
     a stage only after the Arb-computed bound is <= 2^target_bits (floats
     only propose N, never certify it).  If the float choice is unusable
     the code falls back to bound (i) and/or increases N, or raises so
     _e1_bb falls back to arb.ei.  e1_bitburst() also checks the input
     ball radius against the midpoint before dividing by um - ru.

What was and was not measured in v33.  python-flint still fails to load on
the authoring machine (Application Control blocks pyflint.pyd), so no real
Arb run of v33 at 10,000 or 100,000 digits was possible here.  The tests in
tests/test_v33_changes.py use an mpmath-based Arb stand-in (not a proof) to
exercise the LRU bounds, _mk_u, cf block sizes, _eval_asym, and the
bit-burst bound/radius checks at small precision.  Run `python
golomb_dickman_33.py test`, then the node-level v32/v33 comparison
(audit/compare_v32_v33.py), then full 10,000- and 100,000-digit
certificates on a machine with working python-flint before attempting
1,000,000 digits.  Overall audit status of v33 remains INCOMPLETE until
those runs exist.

Version note (v32).  Runtime optimisation again; the value, the plan's
mathematics and the proof of every branch are unchanged.  Three changes, in
decreasing order of expected gain, all of them *numerical* (they change node
balls and the plan's h, so start from a fresh --ckpt):

  1. Bit-burst engine for E1(u) (see the block before _eval_e1 for the full
     derivation).  Arb's own series (the e1 engine of v31) costs about
     e*u + O(L/log L) terms, so a node at u = 60000 takes ~20 s against ~1 s
     at u ~ 1 (D = 105000, v31 measurements above).  Bit-burst writes
     x = s_0 + d_1 + d_2 + ...  with s_i the leading 8*2^i bits of x, takes
     E1(s_0) from arb.ei (one value shared by all nodes of a chunk, cached),
     and adds the corrections  -e^-s_{i-1} J(s_{i-1}, d_i)  with
     J(a, d) = int_0^d e^-r/(a+r) dr.  Each J is an exact integer
     binary-splitting sum over fmpz (about 15 stages, total size O(L log L)),
     the only Arb operations being a few divisions and exponentials per
     stage.  Cost is almost independent of u and the needed relative accuracy
     L - 1.44 u even shrinks with u.  Every truncation, the dropped low bits
     of x and the radius of the input ball are added to the result radius
     with explicit Arb bounds; floats only choose N.
     Safety nets: radius check with fallback to arb.ei, exception fallback,
     --bb-sentinel (every 997th bit-burst node is also computed by arb.ei and
     the balls must overlap or the run aborts), `test` (bit-burst against
     arb.ei, and mpmath if installed, on a grid), `bench --bb`.
     Use: automatic for --digits >= 3000 (a one-off calibration against arb.ei
     on this machine, stored in <ckpt>/tuning_v32.json and in
     <cert>.tuning.json so that resume and replay reuse the same thresholds);
     --bb-min-u U forces it for u >= U; --no-bb restores v31 behaviour.
     When it is on, the default cf_min_u becomes max(0.27, 0.40) * L because
     bit-burst moves the cf crossing up (cf_min_u is still tunable with
     --autotune / --cf-min-u).
  2. E1 route of v31, leaner.  G = u (1+e^-t) exp(-u - E1(u)) directly: no
     Euler constant, no logarithm, and the three exponentials run at the
     plan precision P instead of P + u/ln2 + 16.  E1 is requested only at the
     relative precision it needs, about need - (u + ln u)/ln 2 + 48 bits
     (E1 ~ e^-u/u is tiny); the returned radius is checked and, if short, the
     precision is raised by exactly the missing bits and the shortfall is
     remembered, instead of v31's blanket +25 % retry.
  3. h = 0.995 * (largest admissible step) instead of 0.97 (-2.5 % nodes).
     make_plan() still refuses the plan unless Bdisc*10^(N+6) < 1 in Arb.

What was and was not measured.  python-flint was not available where v32 was
written, so every statement about speed is an operation-count estimate built
on the v31 timings above; no v32 wall time has been measured.  What *was*
run (with an mpmath-based stand-in for Arb, whose balls track rounding
errors but are not proved): `test`, `smoke`, certify at D = 250 and 400 with
and without bit-burst (digits identical to an independent mpmath integral to
the last digit), 139 plan nodes at D = 250 against mpmath, the bit-burst
evaluator alone against mpmath on 120 random (u, precision) pairs and at
20000-40000 bits, replay with sidecar, 2-process runs, calibration and tuning
storage.  Run `python golomb_dickman_32.py test` and
`python golomb_dickman_32.py bench --bb --digits 105000` first: the second
prints, per u, arb.ei against bit-burst on your machine and enables the
engine only where it wins by 15 %.

Version note (v31).  Runtime optimisation of the series route; the value, the
proof structure and every mathematical input are unchanged.

  1. The series
         S = sum_{k>=2} (-u)^k/(k k!)
     is evaluated in closed form,
         S = u - gamma - ln u - E1(u),   E1(u) = -Ei(-u),
     using Arb's real exponential integral (arb.ei) and Arb's log.  The
     identity is exact: Ei(z) = gamma + ln|z| + sum_{k>=1} z^k/(k k!) for
     real z != 0 (Cauchy principal value at z < 0), hence with z = -u
         sum_{k>=1} (-u)^k/(k k!) = -E1(u) - gamma - ln u.
     arb.ei returns a rigorous enclosure, so the only design choice is the
     working precision Q: E1(u) ~ e^-u/u needs a relative accuracy of about
     thr_bits - u/ln2 and ln u an absolute accuracy of 2^-thr_bits, so
     Q = thr_bits + 96 covers both with a wide margin.  There is no
     truncation, hence no tail bound: the returned radius is the whole
     error.  gamma comes from arb.const_euler(), whose ball is tight at
     every precision (measured 2^-399999 at prec 400000).  The classical
     series_S remains in the file as the reference used by the audit
     (crosscheck check 2b compares the two routes node by node).
  2. Measured: 2.0-2.7x per series node at D=105000 (u = 1 .. 20000),
     1.9x at 45000, every radius below 2^-Ebits and every interval
     overlapping the series ball (including the left tail, u down to
     0.024).  End to end, certify --digits 10000 drops from 634 s (v30)
     to 380 s (v31) on the same 8-core machine, and the certificate is
     identical to the last digit.  Because interval rounding changes,
     every checkpoint and certificate must be computed from scratch;
     program_version = 31 is part of the checkpoint identity, so v30
     checkpoints are refused rather than mixed.
  3. The common-denominator regrouping of the block sum tried earlier is
     NOT kept: at production precision u is a full-precision ball, and
     scaling a P-bit mantissa by the ~2000-bit lcm-cleared integers costs
     more than the divisions it replaces (22.3 s vs 19.4 s at u=20000).
     It is only faster for short exact x, which never occurs in a run.
  4. cf_min_u follows the new break-even: max(3000, 0.27*L) instead of
     v30's 0.20*L.  With the e1 engine, at D=105000 the series needs
     20.9 s against cf 37.5 s at u=60000, the two tie at 65000
     (21.8 / 22.3), cf leads at 70000 (17.4 / 22.4) and by 24x at
     100000; D=75000 gives the same factor.  Routing only — both branches
     are rigorous — but the fingerprint changes, so a fresh --ckpt is
     required.  autotune_cf_min_u now scans candidates upwards, because
     the old descending scan returns None as soon as the series is faster
     at the first candidate.

Version note (v30).  Runtime optimisation only; no change to the proof.

  1. RS_M defaults to 64.  The v29 profiler notes measured a 15-20% speedup
     over 32 on sampled series nodes at D=75000.  This uses a longer powers
     table per active node (more memory) and changes interval rounding; use
     --rs-m 32 to reproduce the v29 block-size choice.  Always use a fresh
     checkpoint directory when changing the source or RS_M.
  2. node_ball reuses the already-computed floating estimate and asymptotic
     truncation index instead of recomputing _est() and asym_K() through
     method_of().  The precision-ladder case retains the original target-
     precision asymptotic index.
  3. cf_f_hull reuses the per-process exact power-of-two ball cache for its
     stopping threshold.
  4. The process pool keeps up to 4*jobs chunk futures in flight (instead of
     2*jobs), reducing the chance that workers run dry while the parent
     accepts results and queues checkpoints.  This only changes scheduling.
  5. asym_K() binary-searches a precomputed log-factorial table instead of
     rescanning up to ASYM_KMAX logarithms at every node.  The table holds
     exactly the same float sums, so the returned K (or None) is unchanged.
  6. _heuristic_cf_min_u() follows the measured CF/series crossover,
     max(3000, 0.20*L) with L = log(2M) + (D+G+6)*log(10), instead of the
     fixed 3000 / 8000 / 13000 from the older CF code.  This is a routing
     heuristic only: both branches return rigorous enclosures, so the
     certificate stays valid.  It changes which branch each node takes, so
     existing checkpoints are incompatible (cf_min_u is in the fingerprint);
     start from a fresh --ckpt.  Pass --cf-min-u 13000 to reproduce the
     previous routing exactly.

Version note (v29).  Infrastructure only; no mathematical change.

  1. The Level-A certificate checks now live in verification/certificate.py.
     Both this program and verification/verify_certificate.py import that one
     module, so there is a single implementation rather than two copies.
  2. parse_certificate() is now strict (lean/OPEN_ITEMS.md item 7): it
     recomputes a = floor(10^D*lam_lo/2^S) and b = floor(10^D*lam_hi/2^S),
     requires a == b and digits == str(a).zfill(D), and checks
     0 < lam_lo < lam_hi plus the width bound.  It delegates to
     verification/certificate.py, so `replay` and `verify-certificate` share
     one parser and a mathematically inconsistent certificate is rejected.
  3. New subcommand `verify-certificate` runs the shared core against a
     published certificate without recomputing the integral.  It checks the
     interval, an optional b-file and the OEIS prefix.
  4. --sha256 NAME=HEX and --sha256-manifest FILE are real comparisons: every
     input actually read is hashed and compared; a mismatch fails with a
     non-zero exit.  Without a trusted reference the hash is reported as
     UNVERIFIED, never as matched.
  5. `verify-certificate` skips _env_check and the rational tests, so it does
     not touch Arb or the plan.  The shared core is standard-library only; the
     main program still imports python-flint at start-up as before, so where
     flint is unavailable use verification/verify_certificate.py directly.
     The certificate format and all existing artefacts are unchanged.
     golomb_dickman_27.py stays byte-identical: its SHA-256 is the
     source_sha256 recorded in the 75k and 100k checkpoints.  v28 is kept as a
     historical fork; v29 is the hardened current tool.

Version note (v28).  Minimal patch over v27:

  1. scan_checkpoint_schema no longer classifies known legacy metadata as
     "unknown other"; migrate-checkpoints works on a directory containing
     only meta_v12.json.
  2. compute_chunks fingerprints the worker parameter dict pw, so
     --precision-ladder / --ladder-max-relax-bits are recorded in the
     checkpoint identity.
  3. Checkpoint pickles are loaded with a no-globals unpickler and a 4 MiB
     size cap: no code execution from a crafted file, no unbounded payload.
  4. certify() requires FreshChunks by default; only an auditor may pass
     require_fresh=False.  The marker is a guard against accident, not a
     proof that the integers were really computed in Arb.
  5. replay_certificate() reports containment in both directions; only
     --require-containment makes published⊇replay fatal, because a replay
     with a different ladder/G may legitimately be wider.
  6. cf_f_hull respects nmax exactly (no overshoot of up to 31 steps).
  7. Arb precision is restored on exit from node_ball, the three _eval_*
     helpers and strip_constants; cross-checks no longer inherit it.
  8. RS_M (series block size) is a run parameter (--rs-m) recorded in the
     checkpoint identity; the canonical value stays 32, so no published
     artefact changes.  A different value changes interval rounding and
     requires a fresh from-scratch computation.
  9. bench_nodes.py is folded in as the `bench` subcommand (profile / micro /
     rsm); no external script is needed to tune this file.

Measured here at D=75000 with the folded-in benchmark: exp ~57 ms, a full
Arb multiplication ~1.5 ms, division by a 500-bit integer ~0.09 ms; RS_M=48
or 64 was ~15-20% faster than 32 on sampled series nodes, while values
above ~96 got slower again.  Keep 32 when reproducing the original canonical
certificate; v30 uses 64 for fresh runs (see its version note).

External audit disposition.  The 16-point checklist from the v28 audit review
was checked against the function bodies in this file, not only its header:
parity/tail safeguards, exact nmax, the skip postcondition, precision
restoration, the plan's right-tail precondition, exact-integer assembly,
cross-check modes/caveats, checkpoint safety, replay containment direction,
and identical v27 chunk tuples at RS_M=32 (checked at D=100/200/400) all hold.
No mathematical change was needed.  The only hardening is a bounded read in
_safe_load: the 4 MiB cap now applies to bytes actually consumed, so a file
that grows after stat is still refused.  This is NOT a full Arb replay: the
remaining 476 648-node audit is still NOT_RUN.

arb_ceil_int stays deliberately conservative (floor+1 even at an integer
upper bound): tightening it would change Lint -> h -> make_plan() and
invalidate every existing checkpoint and the published certificate.  For a
run whose Stieltjes recursion converges before nmax, node balls and the
certified interval are unchanged.

Inherited note (v27).  This is the 40000-v2 production source.  No change to
the mathematics or to the certificate: for the same D, G and cf_min_u the
plan and every node ball are the same objects as in v26.  The changes are
infrastructure, and they close the four audit gaps found in the review.

  1. Line endings.  Every text artefact (certificate, meta_v13.json,
     reports) is written with newline="\n" through _open_text_lf(); on
     any platform the bytes are canonical LF.  verification/verify_40000.py
     normalises CRLF to LF before hashing, so a Windows checkout with
     core.autocrlf=true can no longer invalidate a pinned SHA-256.
  2. Resume policy.  `certify` has --certify-mode {strict,audit}; strict
     is the default and `certify --resume` is a hard SystemExit in that
     mode.  The audit path is a separate `audit-resume` command that
     prints CERTIFICATE: NONE (AUDIT ONLY) and never writes a certificate.
     A strict run always recomputes every chunk in Arb; saved chunks are
     never proof-bearing input.
  3. Checkpoint schema.  CHECKPOINT_SCHEMA_VERSION / CHECKPOINT_FORMAT /
     CHECKPOINT_META_NAME are constants (v13, meta_v13.json).  A directory
     holding legacy meta.pkl (40000/golomb_dickman.py) or meta_v12.json
     (v26) is detected and either migrated explicitly with
     `migrate-checkpoints` or refused with an instruction; mixed schemas
     in one directory are always refused.
  4. Replay.  replay_certificate() and verification/full_arb_replay_40000.py
     recompute all 1209 chunks (chunk=200) from the plan alone, ignoring
     every saved checkpoint, and compare the assembled interval with the
     published certificate (Level B).

  Performance (Sprint 2) is confined to the evaluator: the big-integer
  eps/threshold balls are cached per process instead of rebuilt at every
  node, ProcessPoolExecutor gets a real initializer, checkpoints are
  serialised on a writer thread, and far-tail chunks get a rigorous
  precision ladder (declared per chunk, never below 64 guard bits).  The
  final interval is always checked by certify(), so a ladder that is too
  aggressive can only fail to prove digits, never certify a wrong one.

Version note (v26).  No change to the mathematics, the plan, or the
certificate: the same chunks and the same interval [Λ₋, Λ₊] are computed,
so whenever the digits are proven the output is identical to v25.

  1. run_certificate(): the "requested digits were not proven" test now
     runs BEFORE the OEIS A084945 cross-check.  digits_lo is a
     floor-based lower bound, so while the interval straddles a decimal
     boundary it may differ from KNOWN by one in the last digit; the old
     order then blamed a perfectly valid run ("the computation is
     INVALID") instead of asking for a larger GUARD.  The failure message
     now also states how many leading digits the interval pins down.
  2. cf_f_hull() loses its unused uf argument (the point u is already the
     first argument, and _eval_cf no longer forwards it).  Cosmetic only:
     no numerical change.

Version note (v25).  No change to the mathematics, the plan, or the
certificate: the cross-check layer is tightened and one gap in test
coverage is closed.

  1. _mpmath_iv_check_synthetic is renamed
     _mpmath_two_precision_consistency, and its mode label is now
     "mpmath@2dps(consistency)".  The docstring states plainly that it is
     a consistency check on mpmath, not an interval enclosure: delta is
     not proved to contain the true value.  crosscheck_report prints a
     caveat whenever the fallback is used.
  2. forced_branch_crosscheck now forces the real asymptotic branch
     through node_ball(k, pl, force="asym") on plan nodes where asym_K()
     is not None and need_ln >= 0, including a node with odd K so that
     the parity adjustment is exercised.  The previous synthetic test
     computed the expansion by hand and never entered _eval_asym().
  3. _relative_contains takes the reference precision (dps) and derives
     its tolerance from it: slack = |v|*10^-(dps-10) instead of the fixed
     1e-40, which used to be the only limit whenever the Arb ball was
     tighter.  The ball radius is no longer added to the slack: endpoints
     are converted exactly, so a point outside the ball is a mismatch.
     _digits_verified reports how many decimal digits a comparison
     actually covers (limited by the reference precision and by the ball
     width); crosscheck_report prints it per node and in the summary.
  4. critical_path_audit(D=200) adds the adversarial audit suggested by
     the review: exact dyadic verification of to_fixed (man_exp and
     shifts), series_S against series_S_naive at +150 bits and against
     mpmath, cf_f_hull against mpmath at 120 dps, and the production asym
     branch against mpmath.
  5. certify() documents its trust boundary: chunk structure and coverage
     are validated, but not the mathematical origin of the integers in
     them; only chunks from compute_chunks(trust_checkpoint=False) are
     proof-bearing.

Version note (v24).  No change to the mathematics, the plan, or the
certificate: for D = 2000 the certified output is bit-identical to v23.
Only speed changed.

  1. cf_f_hull advances a_n = ceil(n/2) with a counter (one integer
     division per 32 steps instead of one per step; an assert keeps the
     counter in step).  The convergence test remains every 32 steps:
     inside the loop it costs two Arb divisions per step (~3x slower).
  2. series_S hoists the common factor k_b out of the inner block sum
     (exact regrouping: one Arb multiplication per block instead of one
     per term; ~13% of series_S at large u).
  3. run_certificate caps the automatic chunk at 100 nodes instead of
     200 (the serial tail of the schedule drops from ~1.6% to ~0.1% of
     the makespan).

Benchmarked and rejected, for provenance: folding the block loop of
series_S into "one block per pass" (~1.2x slower, and it loses the
explicit Kend + 1 >= 2u safeguard), the reviewer's recursive term
recurrence (no large integers are involved in the first place; ~1.1x
slower), and moving the cf convergence test inside the inner loop.

Version note (v22).  Relative to v21, only the cross-check layer changed.
The certified computation (make_plan, the four node branches, chunk
assembly, certificate issuance) is unchanged.

  1. mpmath.iv in mpmath ≥ 1.4.1 raises
     "'MPIntervalContext' object has no attribute 'nint_distance'" on
     basic iv.exp / iv.e1 calls.  This is a bug in mpmath, not in our
     code: the iv context in those versions does not inherit
     nint_distance from MPContext the way earlier versions did.

     Rather than fail the entire cross-check report, we now attempt the
     native iv check and, if it raises the known AttributeError, fall
     back to a two-precision mpmath check
     (_mpmath_two_precision_consistency; renamed in v25):
     compute G(t) at dps=100 and dps=150, build a synthetic interval
     [v_150 - δ, v_150 + δ] with δ = |v_150| · 10^{-(dps-10)}, and
     verify it overlaps the Arb ball.  The mode used is printed
     explicitly ("mpmath.iv" or "mpmath@2dps").

  2. mpmath_iv_crosscheck_node now returns a 4-tuple
         (ball, endpoints, overlaps, mode)
     where mode is "mpmath.iv" or "mpmath@2dps".  crosscheck_report
     prints the mode so the reader knows which backend was actually
     exercised.

  3. All else (mpmath bridge via man_exp, cf numerical, forced-branch,
     alt-h, precision ladder) unchanged from v21.

----------------------------------------------------------------------------
§1. MATHEMATICS
----------------------------------------------------------------------------

Notation. E₁(u) = ∫_u^∞ e^{−s} s^{−1} ds (exponential integral), γ the
Euler–Mascheroni constant,

    u(w) = exp(w − e^{−w}),   G(w) = F(u(w)) · u(w) · (1 + e^{−w}) = F(u(w)) · u′(w).

Lemma 1 (formulas for F).
(a) F(u) = e^{γ} · u · exp(−2u + Σ_{k≥2} (−u)^k / (k·k!)) — an entire function.
(b) For u > 0:  0 < F(u) < min(e^γ u, e^{−u}).
(c) For u > 0, K ≥ 0:
        e^u E₁(u) = Σ_{j<K} (−1)^j j! / u^{j+1} + R_K,   |R_K| ≤ K! / u^{K+1}.
(d) If K+1 ≥ 2u, then |Σ_{k>K} (−u)^k/(k·k!)| ≤ 2 · u^{K+1}/((K+1)(K+1)!).

Proof.
(a) E₁(u) = −γ − ln u − Σ_{k≥1} (−u)^k/(k·k!) (A&S 5.1.11); substitute into
    e^{−u − E₁} and isolate the k=1 term (it produces −u).
(b) E₁ > 0 gives F < e^{−u}. From (a): −u − E₁(u) = γ + ln u − u − Ein(u),
    where Ein(u) = ∫₀^u (1 − e^{−s})/s ds > 0, hence F < e^γ u.
(c) e^u E₁(u) = ∫₀^∞ e^{−s}/(u+s) ds; expand 1/(u+s) = Σ_{j<K} (−s)^j/u^{j+1}
    + (−s)^K / (u^K (u+s)) and bound the remainder using 1/(u+s) ≤ 1/u.
(d) For r_j = u^j/(j·j!) we have r_{j+1}/r_j = u·j/(j+1)² ≤ u/(j+1) ≤ 1/2
    when j ≥ K+1 — geometric decay.  ∎

Lemma 2 (substitution and tail identities). The map u(t), t ∈ ℝ, is an
increasing bijection ℝ → (0,∞) with du = u(1 + e^{−t}) dt, hence
λ = ∫_ℝ G(t) dt. For any t₀,

    ∫_{t₀}^∞ u e^{−u}(1+e^{−t}) dt = e^{−u(t₀)},
    ∫_{−∞}^{t₀} e^γ u² (1+e^{−t}) dt = ½ e^γ u(t₀)².

Proof. Direct change of variable u = u(t).  ∎

Lemma 3 (truncation of the sum). For h > 0 and u(K_R h) ≥ 1,

    0 ≤ Σ_{k>K_R} h G(kh) ≤ e^{−u(K_R h)},
    0 ≤ Σ_{k<−K_L} h G(kh) ≤ ½ e^γ u(−K_L h)².

Proof. By Lemma 1(b): 0 < G ≤ g_R := u e^{−u}(1+e^{−t}) and
0 < G ≤ g_L := e^γ u² (1+e^{−t}). The function g_R decreases for u ≥ 1
(product of two decreasing positive functions), hence h g_R(kh) ≤
∫_{(k−1)h}^{kh} g_R and the sum over k > K_R is at most
∫_{K_R h}^∞ g_R = e^{−u(K_R h)} (Lemma 2). For g_L we have
(d/dt) ln g_L = 2(1+e^{−t}) − e^{−t}/(1+e^{−t}) > 0, so it increases;
h g_L(kh) ≤ ∫_{kh}^{(k+1)h} g_L and the sum over k ≤ −K_L−1 is at most
∫_{−∞}^{−K_L h} g_L = ½ e^γ u(−K_L h)².  ∎

Lemma 4 (strip bound). Let d = 7/5, c = cos d > 0. For all w = t + iy
with |y| ≤ d, G is entire and

    ∫_{−∞}^{∞} |G(x+iy)| dx ≤ M := M₁ + M₂ + M₃,

    M₁ = C₁ e^{−2c}(1/c + 1/(4c²)),   C₁ = e^{γ + 2 + (e−2)/2};
    M₂ = 4 e^{γ} e^{4} exp(2e² + ½ e^{e²});
    M₃ = e^{e^{e^{−2}−2}} · (1 + e^{−2}) · e^{−κ′ e²} / κ′,
        κ′ = cos(θ_max) · e^{−e^{−2}},   θ_max = d + e^{−2} sin d < π/2.

Proof. G is entire because F and w ↦ u(w) are entire. For u = u(w):
|u| = ρ := exp(t − e^{−t} cos y), arg u = θ := y + e^{−t} sin y (the
imaginary part of w − e^{−w}), |1 + e^{−w}| ≤ 1 + e^{−t}.

Region t ≤ 0: ρ ≤ e^{−c} < 1. By Lemma 1(a),
|F(u)| ≤ e^γ |u| exp(2|u| + Σ_{k≥2} |u|^k/(k·k!)) ≤ C₁ |u|
since Σ_{k≥2} 1/(k·k!) ≤ (e−2)/2.  Therefore
|G| ≤ C₁ ρ² (1 + e^{−t}) ≤ C₁ e^{2t − 2c e^{−t}} (1 + e^{−t}).
Substituting s = e^{−t} and using s^{−3} ≤ 1 for s ≥ 1 gives
∫_{−∞}^0 |G| ≤ C₁ ∫₁^∞ (1+s) e^{−2cs} ds = M₁.

Region 0 ≤ t ≤ 2: ρ ≤ e^t ≤ e² and |F| ≤ e^γ ρ exp(2ρ + ½ e^{ρ}),
1 + e^{−t} ≤ 2, hence |G| ≤ B₂ := 2 e^γ e^4 exp(2e² + ½ e^{e²}); the
integral is ≤ 2B₂ = M₂.

Region t ≥ 2: |θ| ≤ d + e^{−2} sin d = θ_max < π/2, so Re u ≥ κρ with
κ = cos θ_max > 0.  In the right half-plane E₁(u) = ∫₀^∞ e^{−(u+r)}/(u+r) dr
and |u+r| ≥ |u|, hence |E₁(u)| ≤ 1/ρ ≤ e^{e^{−2}−2} (since
ρ ≥ e^{2 − e^{−2}}) and
|F| = e^{−Re u − Re E₁} ≤ exp(e^{e^{−2}−2}) e^{−κρ}.
Together with e^{t − e^{−2}} ≤ ρ ≤ e^t, this yields
|G| ≤ e^{e^{e^{−2}−2}} (1 + e^{−2}) e^t e^{−κ′ e^t} and
∫₂^∞ e^t e^{−κ′ e^t} dt = e^{−κ′ e²}/κ′.  ∎

Lemma 5 (trapezoidal theorem; Trefethen–Weideman 2014, Thm 5.1).
If w is analytic in the strip |Im z| < a, w(z) → 0 uniformly as
|Re z| → ∞, and ∫ |w(x + iy)| dx ≤ M for |y| < a, then

    |∫_ℝ w − h Σ_{k∈ℤ} w(kh)| ≤ 2M / (e^{2πa/h} − 1).

For G the hypotheses hold with a = d, hence the discretisation error
is bounded by B_disc = 2M/(e^{2πd/h} − 1).

Lemma 6 (strict interval balls for nodes).
Let t = kh, q = e^{−t}, u = e^{t−q} > 0 and

    G(t) = F(u) · u · (1+q),    F(u) = e^γ u exp(−2u + S(u)),
    S(u) = Σ_{j=2}^∞ (−u)^j / (j·j!).

The function node_ball must return an interval I_k satisfying
simultaneously G(kh) ∈ I_k and rad(I_k) < 2^{−E_bits}.

Proof of correctness of the three branches.

1. Power series.  With a_j = (−u)^j / (j·j!):
       |a_{j+1}/a_j| = u·j/(j+1)² ≤ u/(j+1).
   If K + 1 ≥ 2u, the ratio is at most 1/2 for all j ≥ K + 1, hence
       |Σ_{j>K} a_j| ≤ |a_{K+1}| Σ_{r≥0} 2^{−r} = 2|a_{K+1}|.
   The finite sum up to K is computed in interval arithmetic; the tail
   is enclosed in the symmetric interval [−R_K, R_K] with R_K ≥ 2|a_{K+1}|.
   The code additionally forces the exit index to be odd so that even
   under the one-sided convention [0, R_K] the interval still contains
   the true value.  Rectangular splitting merely groups the finite
   terms; the block size is asserted to be even, which keeps
   Kend = 1 + nblocks·m odd (safe parity).

2. Continued fraction.  Lemma 7 shows that e^u E₁(u) lies between the
   consecutive convergents f_{n−1}, f_n.  If D is an interval upper
   bound for |f_n − f_{n−1}|, then the ball f_n + [−D, D] contains both
   endpoints, hence e^u E₁(u).

3. Asymptotics.  From the exact integral representation
       e^u E₁(u) = Σ_{j<K} (−1)^j j! / u^{j+1} + R_K,   |R_K| ≤ K!/u^{K+1},
   where R_K = (−1)^K ∫₀^∞ e^{−s} s^K / (u^K (u+s)) ds has sign (−1)^K.
   The code encloses the remainder in the symmetric interval [−rem, rem]
   with rem = K!/u^{K+1}; in addition, K is forced to be even so that
   under the one-sided convention [0, rem] the interval also contains
   R_K (positive).

4. Negligible node.  From 0 < F(u) < min(e^γ u, e^{−u}):
       0 < G(t) < e^γ u²(1+q)    if t < 0,
       0 < G(t) < u e^{−u}(1+q)  if t ≥ 0.
   Therefore the ball [0, U] is correct provided Arb has confirmed
   U < ε.  This branch (skip) must verify BOTH the inclusion and the
   postcondition rad < ε before returning.

Postcondition check.  In every computational branch the returned ball
is validated by is_finite() and rad() < eps.  Float values in _est,
method_of, asym_K and the level count only influence the route choice;
all operations that establish inclusion and tolerance are performed in
Arb.  If the heuristic picks an insufficient number of terms/levels,
the algorithm must escalate or raise an error — never return an
unverified ball.  ∎

Lemma 7 (Stieltjes continued fraction and alternation).
For z > 0 let
    A_{−1} = 1, A₀ = z, B_{−1} = 0, B₀ = 1,
    A_n = b_n A_{n−1} + a_n A_{n−2},
    B_n = b_n B_{n−1} + a_n B_{n−2},
where a_n = ⌈n/2⌉, b_n = 1 for odd n, b_n = z for even n, and
f_n = B_n/A_n.  Then for each n ≥ 1,
    e^z E₁(z) ∈ [min(f_{n−1}, f_n), max(f_{n−1}, f_n)].

Proof.

Step 1. Stieltjes representation.  Substituting s ↦ s in the integral:
    e^z E₁(z) = ∫₀^∞ e^{−s}/(z+s) ds = (1/z) g(1/z),
    g(x) = ∫₀^∞ e^{−s}/(1 + s x) ds,   x > 0.
This is the Stieltjes transform of the positive measure dμ(s) = e^{−s} ds.
Its moments are m_j = ∫₀^∞ s^j e^{−s} ds = j!.
The Carleman condition for determinacy holds, since by Stirling's formula
    (m_{2j})^{−1/(2j)} = ((2j)!)^{−1/(2j)} ~ e/(2j),
and Σ_j (m_{2j})^{−1/(2j)} diverges.

Step 2. J-fraction from the Laguerre Jacobi matrix.  For the measure
e^{−s} ds on [0, ∞), the monic Laguerre polynomials p_n(s) = (−1)^n n! L_n(s)
satisfy
    p_{n+1}(s) = (s − (2n+1)) p_n(s) − n² p_{n−1}(s),
with p₀ = 1, p₁ = s − 1 and norms ∫₀^∞ p_n(s)² e^{−s} ds = (n!)².
The Jacobi matrix has diagonal b_n = 2n+1 = 1, 3, 5, … and off-diagonal
squares a_n = n² (n ≥ 1).  The Stieltjes transform therefore has the
formal J-fraction expansion:
    g(x) = 1/(1+x − 1²x²/(1+3x − 2²x²/(1+5x − 3²x²/(1+7x − …)))).

Step 3. S-fraction expansion and S→J contraction.  Every positive-
definite determinate Stieltjes transform has an S-fraction expansion
    g(x) = 1/(1 + α_1 x/(1 + α_2 x/(1 + α_3 x/(…)))),
with α_n > 0.  We identify the coefficients via the following
self-contained lemma.

Lemma (S→J contraction).  Let α_n > 0 for n ≥ 1, and define
    b_0 = α_1,   b_n = α_{2n} + α_{2n+1},   a_n = α_{2n-1} α_{2n}   (n ≥ 1).
Let C_n = P_n/Q_n be the n-th convergent of the S-fraction, defined by
    P_{−1} = 0, P_0 = 1;   Q_{−1} = 1, Q_0 = 1;
    P_n = P_{n−1} + α_n x P_{n−2},   Q_n = Q_{n−1} + α_n x Q_{n−2}   (n ≥ 1).
Let J^{(m)} = R_m/S_m be the m-th approximant of the J-fraction, defined by
    R_{−1} = 0, R_0 = 1;   S_{−1} = 1, S_0 = 1 + b_0 x;
    R_m = (1 + b_m x) R_{m−1} − a_m x² R_{m−2}   (m ≥ 1);
    S_m = (1 + b_m x) S_{m−1} − a_m x² S_{m−2}   (m ≥ 1).
Then for every m ≥ 0, P_{2m+1} = R_m and Q_{2m+1} = S_m as polynomials
in x.

Proof of the lemma.

Base cases.
  m = 0:  P_1 = P_0 + α_1 x P_{−1} = 1 − 0 = 1 = R_0,
          Q_1 = Q_0 + α_1 x Q_{−1} = 1 + α_1 x = 1 + b_0 x = S_0.  ✓
  m = 1:  Compute P_2 = P_1 + α_2 x P_0 = 1 + α_2 x, hence
          P_3 = P_2 + α_3 x P_1 = 1 + (α_2 + α_3) x = 1 + b_1 x,
          and R_1 = (1 + b_1 x) R_0 − a_1 x² R_{−1} = 1 + b_1 x.  So P_3 = R_1.  ✓
          Compute Q_2 = Q_1 + α_2 x Q_0 = 1 + (α_1 + α_2) x, hence
          Q_3 = Q_2 + α_3 x Q_1 = 1 + (α_1 + α_2 + α_3) x + α_1 α_3 x².
          S_1 = (1 + b_1 x) S_0 − a_1 x² S_{−1}
              = (1 + b_1 x)(1 + b_0 x) − a_1 x²
              = 1 + (b_0 + b_1) x + (b_0 b_1 − a_1) x².
          With b_0 = α_1, b_1 = α_2 + α_3, a_1 = α_1 α_2:
              b_0 + b_1 = α_1 + α_2 + α_3,
              b_0 b_1 − a_1 = α_1(α_2 + α_3) − α_1 α_2 = α_1 α_3.
          Hence S_1 = Q_3.  ✓

Induction step for P.  Assume P_{2m−1} = R_{m−1} and P_{2m−3} = R_{m−2},
with the convention P_{−1} = R_{−1} = 0 for m = 1.  From the S-recurrence:
    P_{2m+1} = P_{2m} + α_{2m+1} x P_{2m−1}            (a)
    P_{2m}   = P_{2m−1} + α_{2m} x P_{2m−2}            (b)
    P_{2m−1} = P_{2m−2} + α_{2m−1} x P_{2m−3}          (c)
From (c):  P_{2m−2} = P_{2m−1} − α_{2m−1} x P_{2m−3}.
Substituting into (b):
    P_{2m} = P_{2m−1} + α_{2m} x [P_{2m−1} − α_{2m−1} x P_{2m−3}]
          = (1 + α_{2m} x) P_{2m−1} − α_{2m−1} α_{2m} x² P_{2m−3}.
Substituting this into (a):
    P_{2m+1} = (1 + α_{2m} x) P_{2m−1} − α_{2m−1} α_{2m} x² P_{2m−3}
             + α_{2m+1} x P_{2m−1}
            = (1 + (α_{2m} + α_{2m+1}) x) P_{2m−1} − (α_{2m−1} α_{2m}) x² P_{2m−3}
            = (1 + b_m x) P_{2m−1} − a_m x² P_{2m−3}.
By induction, P_{2m−1} = R_{m−1} and P_{2m−3} = R_{m−2}, hence
    P_{2m+1} = (1 + b_m x) R_{m−1} − a_m x² R_{m−2} = R_m.  ✓
Identical algebra gives Q_{2m+1} = S_m.  ∎

Application to α_n = ⌈n/2⌉.  The contraction formulas give
    b_0 = ⌈1/2⌉ = 1,
    b_n = ⌈2n/2⌉ + ⌈(2n+1)/2⌉ = n + (n+1) = 2n+1,
    a_n = ⌈(2n−1)/2⌉ · ⌈2n/2⌉ = n · n = n².
These are precisely the coefficients of the Laguerre J-fraction from
Step 2.  Hence P_{2m+1}/Q_{2m+1} = J^{(m)} for every m.

Passage to the limit.  Since α_n > 0, the S-fraction converges
(Stieltjes; Wall 1948, Theorem 51.1), and its even and odd subsequences
converge to the same limit.  The J-fraction converges to the Stieltjes
transform g(x) (standard theory of the Jacobi-matrix resolvent).  Since
C_{2m+1} = J^{(m)}, the S-fraction converges to g(x).  Thus
    g(x) = 1/(1 + x/(1 + x/(1 + 2x/(1 + 2x/(1 + 3x/(1 + 3x/(…))))))),
with α_n = ⌈n/2⌉.

Step 4. Alternation of convergents.  For a positive S-fraction of
Stieltjes type with α_j > 0, the Stieltjes convergence-and-alternation
theorem states: for x > 0, the consecutive convergents C_{n−1}(x), C_n(x)
bracket the value of the Stieltjes transform.  Therefore
    g(x) ∈ [min(C_{n−1}(x), C_n(x)), max(C_{n−1}(x), C_n(x))].

Step 5. Correspondence between the S-fraction convergents and the
code's recurrence.  Let C_n(x) = P_n(x)/Q_n(x) be the classical
convergents of the S-fraction with α_n = ⌈n/2⌉, satisfying
    P_{−1} = 0, P_0 = 1;   Q_{−1} = 1, Q_0 = 1;
    P_n = P_{n−1} + α_n x P_{n−2},   Q_n = Q_{n−1} + α_n x Q_{n−2}.

Claim.  For every n ≥ −1:
    A_n(z) = z^{⌈(n+1)/2⌉} Q_n(1/z),      B_n(z) = z^{⌈(n−1)/2⌉} P_n(1/z),
with the convention z^{−1} · 0 = 0 for n = −1.

Proof by induction on n.  Write x = 1/z throughout.

Base cases.
  n = −1:  ⌈(n+1)/2⌉ = ⌈0/2⌉ = 0, ⌈(n−1)/2⌉ = ⌈−1⌉ = −1.  Thus
      A_{−1} = z⁰ Q_{−1}(x) = 1,
      B_{−1} = z^{−1} P_{−1}(x) = z^{−1} · 0 = 0,
  matching the code's A_{−1} = 1, B_{−1} = 0.  ✓
  n = 0:  ⌈(n+1)/2⌉ = ⌈1/2⌉ = 1, ⌈(n−1)/2⌉ = ⌈−1/2⌉ = 0.  Thus
      A_0 = z¹ Q_0(x) = z,
      B_0 = z⁰ P_0(x) = 1,
  matching the code's A_0 = z, B_0 = 1.  ✓

Induction step for A_n.  Two parities.

Case n = 2m even.  Then ⌈(n+1)/2⌉ = m+1, ⌈n/2⌉ = m, ⌈(n−1)/2⌉ = m.
The code's recurrence is A_n = z A_{n−1} + a_n A_{n−2} with a_n = ⌈n/2⌉ = m.
By induction hypothesis A_{n−1} = z^m Q_{n−1}(x), A_{n−2} = z^m Q_{n−2}(x).
Hence
    A_n = z · z^m Q_{n−1}(x) + m · z^m Q_{n−2}(x)
        = z^m [z Q_{n−1}(x) + m Q_{n−2}(x)]
        = z^m (1/x) [Q_{n−1}(x) + m x Q_{n−2}(x)]        (since z = 1/x)
        = z^m (1/x) Q_n(x)                                (by S-recurrence)
        = z^{m+1} Q_n(x)
        = z^{⌈(n+1)/2⌉} Q_n(1/z).  ✓

Case n = 2m+1 odd.  Then ⌈(n+1)/2⌉ = m+1, ⌈n/2⌉ = m+1, ⌈(n−1)/2⌉ = m.
The code's recurrence is A_n = 1 · A_{n−1} + a_n A_{n−2} with a_n = m+1.
By induction A_{n−1} = z^{m+1} Q_{n−1}(x), A_{n−2} = z^m Q_{n−2}(x).  Hence
    A_n = z^{m+1} Q_{n−1}(x) + (m+1) z^m Q_{n−2}(x)
        = z^m [z Q_{n−1}(x) + (m+1) Q_{n−2}(x)]
        = z^m (1/x) [Q_{n−1}(x) + (m+1) x Q_{n−2}(x)]
        = z^m (1/x) Q_n(x)
        = z^{m+1} Q_n(x) = z^{⌈(n+1)/2⌉} Q_n(1/z).  ✓

Induction step for B_n.  Two parities.

Case n = 2m even.  Then ⌈(n−1)/2⌉ = m.  By induction hypothesis,
    B_{n−1} = z^{⌈(n−2)/2⌉} P_{n−1}(x) = z^{m−1} P_{n−1}(x),
    B_{n−2} = z^{⌈(n−3)/2⌉} P_{n−2}(x) = z^{m−1} P_{n−2}(x).
The code's recurrence is B_n = z B_{n−1} + a_n B_{n−2} with a_n = m.  Hence
    B_n = z · z^{m−1} P_{n−1}(x) + m · z^{m−1} P_{n−2}(x)
        = z^{m−1} [z P_{n−1}(x) + m P_{n−2}(x)]
        = z^{m−1} (1/x) [P_{n−1}(x) + m x P_{n−2}(x)]
        = z^{m−1} (1/x) P_n(x)
        = z^m P_n(x)
        = z^{⌈(n−1)/2⌉} P_n(1/z).  ✓

Case n = 2m+1 odd.  Then ⌈(n−1)/2⌉ = m.  By induction hypothesis,
    B_{n−1} = z^{⌈(n−2)/2⌉} P_{n−1}(x) = z^m P_{n−1}(x),
    B_{n−2} = z^{⌈(n−3)/2⌉} P_{n−2}(x) = z^{m−1} P_{n−2}(x).
The code's recurrence is B_n = 1 · B_{n−1} + a_n B_{n−2} with a_n = m+1.
Hence
    B_n = z^m P_{n−1}(x) + (m+1) z^{m−1} P_{n−2}(x)
        = z^{m−1} [z P_{n−1}(x) + (m+1) P_{n−2}(x)]
        = z^{m−1} (1/x) [P_{n−1}(x) + (m+1) x P_{n−2}(x)]
        = z^{m−1} (1/x) P_n(x)
        = z^m P_n(x)
        = z^{⌈(n−1)/2⌉} P_n(1/z).  ✓

Therefore A_n = z^{⌈(n+1)/2⌉} Q_n(1/z) and B_n = z^{⌈(n−1)/2⌉} P_n(1/z) for
every n ≥ −1.  ∎

Step 6. Back to f_n.  Since ⌈(n−1)/2⌉ − ⌈(n+1)/2⌉ = −1 for every integer n,
    f_n(z) = B_n(z)/A_n(z) = z^{−1} P_n(1/z) / Q_n(1/z) = z^{−1} C_n(1/z).
Since z^{−1} > 0 for z > 0, multiplication preserves order and
    e^z E₁(z) = z^{−1} g(1/z) ∈ [min(f_{n−1}, f_n), max(f_{n−1}, f_n)].
∎

Algebraic check of consecutive convergents.  From the recurrence,
    A_n B_{n−1} − A_{n−1} B_n = (−1)^{n+1} Π_{j=1}^n a_j.
In particular, the sign of the difference of consecutive convergents
alternates at each step; the bracketing of the limit function is provided
by the Stieltjes theorem in step 4, not by the determinant alone.

Theorem (assembly).  Let S_fin = h Σ_{k=−K_L}^{K_R} G(kh).  Then
    λ ∈ S_fin + [0, τ_R + τ_L] + [−B_disc, B_disc],
    τ_R = e^{−u(K_R h)},   τ_L = ½ e^γ u(−K_L h)².
Proof. Lemma 2 gives λ = ∫ G; Lemma 5: λ = h Σ_{k∈ℤ} G(kh) + δ with
|δ| ≤ B_disc; Lemma 3: discarded tails lie in [0, τ_R] and [0, τ_L].  ∎

----------------------------------------------------------------------------
§2. TRUST BASE AND ADDITIONAL CROSS-CHECKS
----------------------------------------------------------------------------

The certificate is conditional on:

1. correctness of the interval arithmetic library Arb (via python-flint);
2. the trapezoidal theorem (Trefethen & Weideman, SIAM Review 56 (2014),
   Theorem 5.1);
3. the classical Stieltjes theorem on positive S-fractions, for
   convergence and alternation of the S-fraction;
4. the classical Stieltjes expansion of a determinate moment problem
   into a J-fraction (Jacobi-matrix resolvent);
5. the lemmas in §1;
6. exact integer arithmetic of CPython.

NOTE: the S→J contraction used in Lemma 7, step 3 is NOT part of the
trust base.  It is proved from first principles (Lemma 7, step 3).

The cross-checks (§9) are safety nets, not part of the trust base.  Each
either returns True or raises ArithmeticError on mismatch; the CLI
aggregates the statuses and exits non-zero on any failure.

----------------------------------------------------------------------------
§3. USAGE
----------------------------------------------------------------------------

    python golomb_dickman_cert.py test
        Environment self-test and exact rational Lemma-7 checks.

    python golomb_dickman_cert.py smoke
        60-digit end-to-end smoke test.

    python golomb_dickman_cert.py certify --digits D [--guard G]
        Full certificate.  Writes golomb_dickman_<D>_certified.txt.
        Raises ArithmeticError on (a) requested digits not proven, or
        (b) known-digit mismatch (checked only once the digits are
        proven, so a wide interval can never be mistaken for a wrong
        constant).

    python golomb_dickman_cert.py certify --digits D --resume
        AUDIT-ONLY: accept checkpoint pickles without recomputing them.

    python golomb_dickman_cert.py certify --digits D --no-resume
        Safe mode (the default): recompute every chunk in Arb.

    python golomb_dickman_cert.py crosscheck --digits D
        Independent mpmath / mpmath.iv (with two-precision fallback) /
        cf / forced-branch / alt-h / precision-ladder cross-checks.
        Requires mpmath.  Exits non-zero if any check fails.

    python golomb_dickman_cert.py boundary-test
        Lemma-7 boundary tests (exact rational).

Requirements: python-flint and (for cross-checks) mpmath.  No pip
install is attempted by this module.  See requirements.txt.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import os
import pickle
import platform
import queue
import subprocess
import sys
import threading
import time
from collections import OrderedDict
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from contextlib import contextmanager
from fractions import Fraction

if hasattr(sys, "set_int_max_str_digits"):
    sys.set_int_max_str_digits(500_000)

try:
    import flint
except ImportError:
    print("ERROR: python-flint is required.", file=sys.stderr)
    print("Install it with: pip install python-flint", file=sys.stderr)
    print("(see requirements.txt for the pinned version)", file=sys.stderr)
    raise
from flint import arb, ctx

try:
    import mpmath
except ImportError:
    mpmath = None

import multiprocessing as _mp
def _get_mp_context():
    methods = _mp.get_all_start_methods()
    return _mp.get_context("fork" if "fork" in methods else "spawn")


# ============================================================================
# Constants
# ============================================================================

LN2 = math.log(2.0)
LN10 = math.log(10.0)
LOG2_10 = LN10 / LN2
EULER_F = 0.5772156649015329

KNOWN = (
    "6243299885435508709929363831008372441796426201805292869735519024"
    "956380888551132544624602761955398688"
)  # OEIS A084945, first 100 digits after the decimal point

ASYM_KMAX = 3000
# Log-factorial table for asym_K, precomputed once per process.
# The v28 asymptotics loop accumulated log(k) sequentially up to
# ASYM_KMAX=3000 times per node.  The tuple below reproduces exactly
# the same float sums, so asym_K can binary-search a strictly monotone
# predicate and return the same K (or None) in O(log ASYM_KMAX) time.
_ASYM_LOGFACT = [0.0]
for _asym_j in range(1, ASYM_KMAX + 1):
    _ASYM_LOGFACT.append(_ASYM_LOGFACT[-1] + math.log(_asym_j))
_ASYM_LOGFACT = tuple(_ASYM_LOGFACT)

# Rectangular-splitting block size for series_S.  m must stay even
# (Kend = 1 + nblocks*m is odd).  v30 defaults to 64: the v29 benchmark
# notes measured 48/64 about 15-20% faster than 32 on sampled series nodes
# at D=75000.  This is a fresh-run tuning choice, not a mathematical change.
# Use --rs-m 32 for the previous v29 block-size choice.
RS_M = 64
# v33: continued-fraction convergence-check block (v32 used 32).  The
# canonical default is still 32; other values are for profiling only and
# change the rounding of the convergents, so certificate runs must be fresh.
CF_BLOCK = 32
# v33: bounded LRU capacities and counters.  Exact powers of two are
# precision-independent; anchors carry their own working precision.
POW2_CACHE_MAX = 256
BB_P2_CACHE_MAX = 256
ANCHOR_CACHE_MAX = 64
# Bits used for the rigorous Arb evaluation of a bit-burst tail bound.
BB_BOUND_BITS = 64
_CACHE_STATS = {
    "pow2_hits": 0, "pow2_misses": 0, "pow2_evictions": 0,
    "bb_p2_hits": 0, "bb_p2_misses": 0, "bb_p2_evictions": 0,
    "anchor_hits": 0, "anchor_misses": 0, "anchor_evictions": 0,
}
_EGC = {"bits": 0, "val": None}

# Which engine evaluates the series sum S (v31).  "e1" uses the closed form
# S = u - gamma - ln u - E1(u); "series" is the v30 rectangular splitting,
# kept as the audit reference (crosscheck check 2b, and every node comparison
# run against a v30 certificate).  A per-plan override is possible through
# pl["series_engine"], which bench_rsm uses to time the classical engine.
# This is a numerical/runtime choice: both routes enclose the same exact value.
SERIES_ENGINE = "e1"
# For very small u the power series S(u)=sum (-u)^k/(k*k!) converges in a few
# terms and is cheaper than arb.ei + log + Euler-gamma.  The whole left side
# of the plan (t < 0) has u < 1/e ~ 0.368, so this threshold covers it.
SMALL_U_SERIES = 1.0
# Recompute em = exp(-h*k) exactly every RECOMP_EM sequential nodes; between
# refreshes use the rigorous Arb recurrence em_k = em_{k-1} * exp(-h).
RECOMP_EM = 64
_EULER_C = {"bits": 0, "val": None}
_EM_CACHE = {"k": None, "em": None, "h": None, "R": None, "Rbits": 0}

# Fraction of the largest admissible trapezoid step that make_plan() uses
# (v32).  v31 and earlier used 0.97, i.e. 3 % more nodes than necessary.  The
# discretisation bound is re-verified in Arb inside make_plan() for every plan
# (Bdisc * 10^(N+6) < 1 or the plan is refused), so this is a runtime choice,
# not a change of the proof.  0.995 still leaves e^(-0.005 L) of slack, i.e.
# a factor of 10^(-5.4) already at D = 50 and far more for production sizes.
H_SAFETY = 0.995

# Extra working bits per unit u that the E1 evaluator has learned it needs
# (see _e1_ball).  Starts at 0; only ever grows, only inside one process.
_E1_GUARD = 48
_E1_LEARN = {"slope": 0.0, "retries": 0}

# ---------------------------------------------------------------------------
# Release / checkpoint schema
# ---------------------------------------------------------------------------
VERSION = "34"
CERTIFY_MODES = ("strict", "audit")

# Single source of truth for the checkpoint format.  The meta file name is
# derived from the version, so a v26 directory (meta_v12.json) or the old
# 40000/golomb_dickman.py directory (meta.pkl) can never be mistaken for a
# v27 directory.  Bump both the number and CHECKPOINT_FORMAT together.
CHECKPOINT_SCHEMA_VERSION = 13
CHECKPOINT_FORMAT = "gd-checkpoint-v%d" % CHECKPOINT_SCHEMA_VERSION
CHECKPOINT_META_NAME = "meta_v%d.json" % CHECKPOINT_SCHEMA_VERSION
LEGACY_META_NAMES = ("meta.pkl", "meta_v12.json")

# Far-tail precision ladder.  A node's target radius is never looser than
# 2^-Ebits for the core of the sum; outside a magnitude threshold it may be
# relaxed by at most LADDER_MAX_RELAX_BITS bits, but always with at least
# LADDER_MIN_GUARD_BITS of guard beyond the requested decimal precision.
# certify() checks the assembled interval, so this can only cost digits.
LADDER_MAX_RELAX_BITS = 48
LADDER_MIN_GUARD_BITS = 64


class CheckpointSchemaError(RuntimeError):
    """A checkpoint directory cannot be used with this schema."""


class _SafeUnpickler(pickle.Unpickler):
    """Chunk/identity payloads are builtins only; any global is an attack."""

    def find_class(self, module, name):
        raise pickle.UnpicklingError(
            "refusing to import %s.%s while loading checkpoint data"
            % (module, name))


def _safe_load(path, max_bytes=4 << 20):
    """Load a checkpoint pickle without resolving any global.

    Blocks code execution, and bounds the payload by the number of bytes
    actually read (not just by stat): a file that grows between stat and
    read is still refused.  All payloads written by this program are
    builtins (int/str/float/tuple/list/dict), so no find_class is needed.
    """
    with open(path, "rb") as f:
        data = f.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise CheckpointSchemaError("%s: oversized pickle" % path)
    return _SafeUnpickler(io.BytesIO(data)).load()


def _open_text_lf(path, mode="w"):
    """Open a text file with canonical LF newlines on every platform."""
    return open(path, mode, encoding="utf-8", newline="\n")


def _write_text_lf(path, text):
    """Write text with canonical LF newlines; return the path."""
    with _open_text_lf(path) as f:
        f.write(text)
    return path


# ============================================================================
# §4. Environment and API self-test
# ============================================================================

def api_selftest():
    """Verify the python-flint semantics on which the proof relies."""
    ctx.prec = 256
    bad = []

    def chk(name, f):
        try:
            ok = bool(f())
        except Exception as ex:
            ok, name = False, "%s  [%s: %s]" % (name, type(ex).__name__, ex)
        if not ok:
            bad.append(name)

    third = arb(1) / 3
    chk("ball 1/3 has non-zero radius", lambda: third.rad() > 0)
    chk("lower()/upper() exact (radius 0) and lower < upper",
        lambda: third.lower().rad() == 0 and third.upper().rad() == 0
        and third.lower() < third.upper())

    def _bounds_ok():
        lo, up = third.lower(), third.upper()
        ctx.prec = 1024
        try:
            return 3 * lo <= 1 and 3 * up >= 1
        finally:
            ctx.prec = 256

    chk("lower ≤ 1/3 ≤ upper (via 3*x at prec 1024)", _bounds_ok)
    chk("floor().unique_fmpz()", lambda: int((arb(7) / 2).floor().unique_fmpz()) == 3)
    chk("floor of a two-valued ball → None",
        lambda: arb(3, 1).floor().unique_fmpz() is None)
    chk("arb(mid, rad) is symmetric",
        lambda: arb(0, 1).upper() >= 1 and arb(0, 1).lower() <= -1)
    chk("power", lambda: arb(3) ** 5 == 243)
    chk("comparison with int",
        lambda: arb(5) > 4 and arb(5) < 6 and arb(5) >= 5 and arb(5) <= 5)
    chk("exp(1)", lambda: abs(arb(1).exp()
        - arb(2718281828459045235360287471352662497757) / arb(10) ** 39) < 1 / arb(10) ** 30)
    chk("pi", lambda: abs(arb.pi()
        - arb(3141592653589793238462643383279502884197) / arb(10) ** 39) < 1 / arb(10) ** 30)
    chk("gamma (const_euler)", lambda: abs(arb.const_euler()
        - arb(5772156649015328606065120900824024310421) / arb(10) ** 40) < 1 / arb(10) ** 38)
    chk("cos, sin", lambda: arb(0).cos() == 1 and arb(0).sin() == 0)
    ctx.prec = 600
    chk("floor ladder for 2^S scaling",
        lambda: int(((arb(1) / 3).lower() * arb(1 << 500)).floor().lower().unique_fmpz()) > 0)
    return bad


def _env_check():
    print("python-flint", getattr(flint, "__version__", "?"),
          "| Python", sys.version.split()[0],
          "| platform", platform.platform())
    if mpmath is not None:
        print("mpmath", mpmath.__version__, "(available for cross-checks)")
    else:
        print("mpmath not installed (cross-checks disabled; install with "
              "'pip install mpmath')")
    bad = api_selftest()
    if bad:
        raise RuntimeError("python-flint API does not match expectations:\n  - "
                           + "\n  - ".join(bad))
    print("API-selftest: OK")


# ============================================================================
# §5. Constants, step h, tails, error bounds
# ============================================================================

def arb_ceil_int(x):
    """Integer ≥ x (for a ball x), deliberately conservative.

    Always floor+1, even when the upper bound is already an integer.  A
    tighter version would change Lint -> h -> make_plan() and therefore
    invalidate existing checkpoints and the published certificate; keep it
    only for a full recomputation from scratch, never as a "small fix".
    """
    v = x.upper().floor().upper().unique_fmpz()
    if v is None:
        raise ArithmeticError("arb_ceil_int: floor is not unique")
    return int(v) + 1


@contextmanager
def _prec(bits):
    """Temporarily set the global Arb precision, always restoring it."""
    old = ctx.prec
    try:
        ctx.prec = int(bits)
        yield
    finally:
        ctx.prec = old


def to_fixed(x, S):
    """Ball x → integers (L, H) with x ⊂ [L·2^{−S}, H·2^{−S}].  Strict."""
    old = ctx.prec
    try:
        ctx.prec = max(old, S + 128)
        sc = pow2_ball(S)
        Lv = (x.lower() * sc).floor().lower().unique_fmpz()
        Hv = (x.upper() * sc).floor().upper().unique_fmpz()
        if Lv is None or Hv is None:
            raise ArithmeticError("to_fixed: floor is not unique at prec %d" % ctx.prec)
        return int(Lv), int(Hv) + 1
    finally:
        ctx.prec = old


def strip_constants(prec=384):
    """Lemma 4: M ≥ sup_{|y|≤d} ∫ |G(x+iy)| dx with d = 7/5."""
    with _prec(prec):
        one = arb(1); pi = arb.pi(); gam = arb.const_euler(); e = one.exp()
        d = arb(7) / 5
        c = d.cos()
        if not (c > 0):
            raise ArithmeticError("strip_constants: cos d must be positive")
        a = 2 * c
        C1 = (gam + 2 + (e - 2) / 2).exp()
        M1 = C1 * (-a).exp() * (2 / a + 1 / (a * a))
        e2 = arb(2).exp(); em2 = (-arb(2)).exp()
        B2 = 2 * gam.exp() * (e2 * e2) * (2 * e2 + e2.exp() / 2).exp()
        M2 = 2 * B2
        th = d + em2 * d.sin()
        if not (th < pi / 2):
            raise ArithmeticError("strip_constants: theta_max must be < pi/2")
        kap = th.cos()
        if not (kap > 0):
            raise ArithmeticError("strip_constants: kappa must be positive")
        kp = kap * (-em2).exp()
        facE = ((em2 - 2).exp()).exp()
        M3 = facE * (1 + em2) * (-kp * e2).exp() / kp
        return dict(d=d, M=M1 + M2 + M3, M1=M1, M2=M2, M3=M3, pi=pi, gam=gam)


def solve_t(target_lnu, lo, hi):
    """Double: root of t − e^{−t} = target_lnu (monotone)."""
    for _ in range(200):
        m = 0.5 * (lo + hi)
        if m - math.exp(-m) < target_lnu:
            lo = m
        else:
            hi = m
    return 0.5 * (lo + hi)


def make_plan(D, G=30):
    N = D + G
    K = strip_constants()
    ctx.prec = 384
    M, d, pi, gam = K["M"], K["d"], K["pi"], K["gam"]
    ten = arb(10)
    L = (2 * M).log() + (N + 6) * ten.log()
    Lint = arb_ceil_int(L)
    h = math.floor(H_SAFETY * 2 * math.pi * 1.4 / Lint * 2 ** 40) / 2 ** 40
    hA = arb(h)
    Bdisc = 2 * M / ((2 * pi * d / hA).exp() - 1)
    if not (Bdisc * ten ** (N + 6) < 1):
        raise ArithmeticError("discretisation bound not reached")

    UR = int(math.ceil((N + 8) * LN10)) + 2
    tR = solve_t(math.log(UR), 0.0, 40.0)
    K_R = int(math.ceil(tR / h)) + 1
    t = arb(K_R) * hA
    uR = (t - (-t).exp()).exp()
    if not (uR >= UR and uR >= 1):
        raise ArithmeticError("right tail bound violated")
    tailR = (-uR).exp()

    lnuL = 0.5 * (-(N + 8) * LN10 + LN2 - EULER_F) - 1.0
    tL = solve_t(lnuL, -600.0, 0.0)
    K_L = int(math.ceil(-tL / h)) + 1
    t = -(arb(K_L) * hA)
    uL = (t - (-t).exp()).exp()
    tailL = gam.exp() * uL * uL / 2
    if not (tailL * ten ** (N + 8) < 1):
        raise ArithmeticError("left tail bound violated")

    Ebits = int(math.ceil((N + 8) * LOG2_10)) + 6
    S = Ebits + 64
    return dict(
        D=D, G=G, N=N, h=h, K_L=K_L, K_R=K_R, Ebits=Ebits, S=S,
        EGbits=int(Ebits * 1.45) + 700,
        M=M, Bdisc=Bdisc, tailR=tailR, tailL=tailL,
        consts=K, nodes=K_L + K_R + 1,
    )


def log10_arb(x):
    """Integer part of log10(x), for diagnostics."""
    ctx.prec = 384
    v = (x.upper().log() / arb(10).log()).floor().lower().unique_fmpz()
    if v is None:
        raise ArithmeticError("log10_arb: log did not collapse")
    return int(v)


# log(2M) is a strip constant (Lemma 4): it depends only on d = 7/5
# and the Euler-Mascheroni terms, not on D.  strip_constants() computes
# it in Arb at 384 bits; the approximate value below is its rounded
# logarithm, used only to pick a threshold, never in a proof step.
_LOG_2M_APPROX = 832.0


def _heuristic_cf_min_u(D, G=30):
    """Pre-measured heuristic threshold for cf_min_u.

    The crossover where CF becomes cheaper than the series is at about
    K * L in the cost model, where
        L = log(2M) + (D + G + 6) * log(10) ~= 832 + (D + 36) * 2.3026
    (cost model calibrated against the v28-header timings exp~57 ms,
    mult~1.5 ms, div_500bit~0.09 ms, cross-checked with the mpmath
    S-fraction step counts).

    K depends on the per-node cost of the series engine.  v30 measured
    K ~= 0.22 for the rectangular-splitting series and shipped 0.20, just
    below the crossing, so that the narrow band [0.20*L, 0.22*L] still
    takes CF although the series is marginally cheaper there.  The
    previous fixed values 3000 / 8000 / 13000 came from the older v22 CF
    code, whose per-step cost was dominated by other terms.

    v31 replaces the series by the closed form S = u - gamma - ln u - E1(u)
    (2.0-2.7x faster per node), which moves the crossing up.  Measured with
    the e1 engine, D=105000, one node per value (all radii below 2^-Ebits):

        u        series   cf        winner
        60000    20.9 s   37.5 s    series 1.8x
        65000    21.8 s   22.3 s    tie
        70000    22.4 s   17.4 s    cf 1.3x
        80000    25.2 s    8.4 s    cf 3.0x
        100000   29.4 s    1.2 s    cf 24x

    i.e. K ~= 0.27-0.29 at D=105000.  The second plan, D=75000, gives
    series 10.6 s vs cf 11.2 s at u=45000 and cf 2.6x faster at u=55000,
    so its crossing is just above 45000 — the same K (0.26-0.27).  One
    factor therefore serves both plans.

    The shipped factor is 0.27: at D=105000 that is 65525, right at the
    measured tie, i.e. CF starts where it is already competitive and wins
    by a wide margin above ~0.30*L.  As in v30 it is placed just below
    the centre of the measured band, so the routing stays slightly
    CF-favouring; below 0.27*L the series remains the default.  The 3000
    floor preserves the smallest-D behaviour.

    This change is NUMERICAL, not mathematical.  Both branches return
    rigorous interval enclosures; the certificate remains valid whatever
    the threshold.  But it does change which branch every node uses, so
    any existing checkpoint directory becomes incompatible: cf_min_u is
    part of the checkpoint fingerprint, and mixing is refused with
    CheckpointSchemaError.  Run from a fresh --ckpt.
    """
    L = _LOG_2M_APPROX + (D + G + 6) * LN10
    return max(3000.0, 0.27 * L)


# ============================================================================
# §6. Strict interval balls for G(kh) (Lemmas 6 and 7)
# ============================================================================

# v33: all three per-process caches are bounded LRUs.  They live here so
# that cache_stats()/clear_caches() can see them; _BB_P2_CACHE and _ANCHORS
# are filled by the bit-burst code below.
_POW2_CACHE = OrderedDict()
_BB_P2_CACHE = OrderedDict()
_ANCHORS = OrderedDict()


def _lru_get(cache, key, prefix):
    """Move key to the MRU end on a hit; update hit/miss counters."""
    try:
        value = cache.pop(key)
    except KeyError:
        _CACHE_STATS[prefix + "_misses"] += 1
        return None
    _CACHE_STATS[prefix + "_hits"] += 1
    cache[key] = value
    return value


def _lru_put(cache, key, value, prefix, maxsize):
    """Insert/replace key at the MRU end and evict only the oldest entries."""
    if key in cache:
        del cache[key]
    cache[key] = value
    while len(cache) > maxsize:
        cache.popitem(last=False)
        _CACHE_STATS[prefix + "_evictions"] += 1


def cache_stats():
    """Snapshot of bounded-LRU counters and current occupancies (v33)."""
    s = dict(_CACHE_STATS)
    s.update(
        pow2_entries=len(_POW2_CACHE), pow2_capacity=POW2_CACHE_MAX,
        bb_p2_entries=len(_BB_P2_CACHE), bb_p2_capacity=BB_P2_CACHE_MAX,
        anchor_entries=len(_ANCHORS), anchor_capacity=ANCHOR_CACHE_MAX,
    )
    return s


def clear_caches(reset_stats=False):
    """Clear the three bounded caches; optionally zero the counters.

    Unless reset_stats is true, the removed entries are counted as
    evictions so that cache_stats() always accounts for every removal.
    """
    if not reset_stats:
        _CACHE_STATS["pow2_evictions"] += len(_POW2_CACHE)
        _CACHE_STATS["bb_p2_evictions"] += len(_BB_P2_CACHE)
        _CACHE_STATS["anchor_evictions"] += len(_ANCHORS)
    _POW2_CACHE.clear()
    _BB_P2_CACHE.clear()
    _ANCHORS.clear()
    if reset_stats:
        for k in _CACHE_STATS:
            _CACHE_STATS[k] = 0


def pow2_ball(bits):
    """Exact ball 2^bits (bits may be negative), cached in a bounded LRU.

    Building 2^-Ebits as arb(1) / arb(1 << Ebits) used to allocate a fresh
    2^Ebits integer at every node (Ebits ~ 133010 at D = 40000).  That was
    pure overhead: the value is exact, independent of ctx.prec, and the same
    few exponents recur across the whole run.  v33 bounds the cache because
    cf_f_hull() asks for -gap_bits, which varies from node to node.
    """
    bits = int(bits)
    v = _lru_get(_POW2_CACHE, bits, "pow2")
    if v is not None:
        return v
    if bits >= 0:
        v = arb(1 << bits)
    else:
        v = arb(1) / arb(1 << (-bits))
    _lru_put(_POW2_CACHE, bits, v, "pow2", POW2_CACHE_MAX)
    return v


def get_EG(bits):
    """e^γ at ≥ bits precision, cached per process."""
    if _EGC["val"] is None or _EGC["bits"] < bits:
        old = ctx.prec
        b = int(bits * 1.2) + 256
        ctx.prec = b
        _EGC["val"], _EGC["bits"] = arb.const_euler().exp(), b
        ctx.prec = old
    return _EGC["val"]


def series_S_naive(u, uf, thr):
    """S = Σ_{k=2}^K (−u)^k/(k·k!) and a tail bound rem < thr (strict)."""
    ub = u.upper()
    kmin = max(3, int(2 * uf * 1.01) + 6)
    while not (arb(kmin) >= 2 * ub):
        kmin += 8
    mu = -u
    p = mu
    S = arb(0)
    k = 1
    while True:
        k += 1
        p = p * mu / k
        S = S + p / k
        if k >= kmin and (k < 64 or k % 16 == 1):
            rem = 2 * abs(p).upper() * ub / ((k + 1) * (k + 1))
            if rem < thr:
                if k % 2 == 1:
                    return S, rem
                else:
                    continue


def _ln_a(k, xf):
    return k * xf - math.lgamma(k + 1.0) - math.log(k)


def _K_target(uf, xf, thr_bits):
    lim = -(thr_bits + 3) * LN2
    lo = max(3, int(2 * uf * 1.02) + 8)
    hi = lo
    while _ln_a(hi + 1, xf) > lim:
        hi = hi * 2
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if _ln_a(mid + 1, xf) > lim:
            lo = mid
        else:
            hi = mid
    return hi


def series_S(u, uf, xf, thr_bits, m=None):
    """S and tail bound by rectangular splitting (exact regrouping)."""
    m = m or RS_M
    if m % 2 != 0:
        raise ArithmeticError("series_S: block size m must be even, got %d" % m)
    thr = pow2_ball(-thr_bits)
    ub = u.upper()
    K = _K_target(uf, xf, thr_bits)
    if K < 4 * m:
        return series_S_naive(u, uf, thr)
    while True:
        nblocks = (K - 1 + m - 1) // m
        Kend = 1 + nblocks * m
        # Invariant: the last summed index is Kend, and Kend + 1 >= 2u is
        # what makes |a_{j+1}/a_j| <= 1/2 -- hence the tail bound
        # 2*|a_{Kend+1}| -- valid.  Kend is odd because m is even.
        if not (arb(Kend + 1) >= 2 * ub):
            K = int(K * 1.1) + 16
            continue
        x = -u
        xp = [arb(1), x]
        for j in range(2, m + 1):
            xp.append(xp[-1] * x)
        xm = xp[m]
        kb = 2
        pref = xp[2] / 4
        S = arb(0)
        for _ in range(nblocks):
            # Sum of the block relative to its first term a_kb:
            #   1 + kb * sum_{j=1}^{m-1} x^j / ((kb+j) * prod_{i<=j}(kb+i)).
            # The common factor kb is hoisted out of the sum (one Arb
            # multiplication per block instead of one per term).  The
            # regrouping is exact, so the result is the same ball up to
            # interval rounding.  Do not replace this block loop with a
            # "one block per pass" loop: that drops the invariants above
            # (and is slower).
            acc = arb(0)
            Dprod = 1
            for j in range(1, m):
                Dprod *= (kb + j)
                acc += xp[j] / ((kb + j) * Dprod)
            S += pref * (1 + kb * acc)
            Dprod *= (kb + m)
            pref = (pref * xm) * kb / ((kb + m) * Dprod)
            kb += m
        rem = 2 * abs(pref).upper()
        if rem < thr:
            return S, rem
        K = int(K * 1.1) + 16


class _Escalate(Exception):
    pass


def cf_f_hull(u, gap_bits, nmax, block=CF_BLOCK):
    """Ball for f = e^u E₁(u), u > 0, from the Stieltjes S-fraction.

    u is the only point-dependent datum; gap_bits fixes the truncation
    tolerance 2^-gap_bits and nmax the step budget (raises _Escalate when
    it is exhausted).  block is the convergence-check stride (v32: 32);
    it changes only rounding, not the enclosure, and is exposed for the
    bench --cf-blocks sweep.
    """
    block = int(block)
    if block < 1:
        raise ValueError("cf_f_hull: block must be >= 1")
    thr = pow2_ball(-gap_bits)
    A2, A1 = arb(1), u
    B2, B1 = arb(0), arb(1)
    n = 0
    a = 1                      # a_n = ceil(n/2): 1, 1, 2, 2, 3, 3, ...
    while n < nmax:
        for _ in range(min(block, nmax - n)):
            n += 1
            if n & 1:
                A2, A1 = A1, A1 + a * A2
                B2, B1 = B1, B1 + a * B2
            else:
                A2, A1 = A1, u * A1 + a * A2
                B2, B1 = B1, u * B1 + a * B2
                a += 1
        # a now belongs to step n+1; keep the counter honest (one integer
        # division per block, not per step).
        assert a == (n + 2) // 2, "cf_f_hull: coefficient counter desynchronised"
        # The convergence test stays OUTSIDE the inner loop: it costs two
        # Arb divisions, which dwarf the recurrence steps (moving it into
        # the loop is ~3x slower for the same n).
        fn = B1 / A1
        D = abs(fn - B2 / A2).upper()
        if D < thr:
            return fn + arb(0, D)
    raise _Escalate("continued fraction: nmax exceeded")


def asym_K(xf, uf, lng, L_eps):
    """First admissible asymptotic truncation index (monotone binary search).

    For 0 <= K <= top = min(ASYM_KMAX, int(uf) - 1) the tested expression
    log(K!) - (K+1)*xf is strictly decreasing, because its K -> K+1
    difference is log(K+1) - xf < 0 (top < u keeps the inequality strict).
    The precomputed _ASYM_LOGFACT reproduces the former sequential float
    additions exactly, so binary search returns the same K (or None)
    without rescanning up to 3000 logarithms at every node.
    """
    top = min(ASYM_KMAX, int(uf) - 1)
    target = -L_eps - 3.0

    def passes(K):
        return lng + _ASYM_LOGFACT[K] - (K + 1) * xf - uf <= target

    if top < 0:                       # uf < 1: no admissible K, as in v28
        return None
    if passes(0):
        return 0
    if top == 0 or not passes(top):
        return None

    lo, hi = 1, top
    while lo < hi:
        mid = (lo + hi) // 2
        if passes(mid):
            hi = mid
        else:
            lo = mid + 1
    return lo


def _mk_u(k, pl):
    hA = pl.get("_hA")
    if hA is None:
        hA = arb(pl["h"])
        pl["_hA"] = hA
    em_bits = int(pl.get("Eb_target", pl["Ebits"])) + 256
    c = _EM_CACHE
    h = pl["h"]
    if c["h"] != h or c["Rbits"] < em_bits or c["R"] is None:
        with _prec(ctx.prec):
            ctx.prec = em_bits
            c["R"] = (-hA).exp()
            c["h"] = h
            c["Rbits"] = em_bits
            c["k"] = None
            c["em"] = None
            c["steps"] = 0
    # v33: compute hA*k once at the working precision requested by the
    # caller (at least em_bits).  The same ball t is used for exp(-t) in
    # the recomputation branch and for (t - em).exp() in the return.  If
    # ctx.prec > em_bits this makes the stored em slightly tighter than
    # v32's em_bits-rounded t; it never widens the returned ball.
    work_prec = max(int(ctx.prec), em_bits)
    with _prec(ctx.prec):
        ctx.prec = work_prec
        t = hA * k
    steps = c.get("steps", 0)
    if c["k"] is not None and k == c["k"]:
        em = c["em"]
    elif (c["k"] is not None and k == c["k"] + 1 and steps < RECOMP_EM):
        with _prec(ctx.prec):
            ctx.prec = em_bits
            em = c["em"] * c["R"]
            c["k"] = k
            c["em"] = em
            c["steps"] = steps + 1
    else:
        with _prec(ctx.prec):
            ctx.prec = em_bits
            em = (-t).exp()
            c["k"] = k
            c["em"] = em
            c["steps"] = 0
    with _prec(ctx.prec):
        ctx.prec = work_prec
        return em, (t - em).exp()


def _euler_ball(bits):
    """Euler's gamma enclosed to at least `bits` bits, cached per process.

    arb.const_euler() is rigorous at every precision: measured on this
    build, its radius is 2^-399999 at prec 400000 (2.1 s) and 2^-33999 at
    prec 34000 (0.03 s), i.e. one bit better than 2^-prec.  (An earlier
    note in this file claimed a 10000-bit ceiling; that is false for both
    const_euler and -digamma(1) here, and the measurement above is the
    check.)  The plan top precision therefore costs ~2 s once per worker
    process, which is negligible against a production run.

    The cache is monotone: a wider-than-needed ball is never returned, and
    a call with a smaller `bits` reuses the tighter cached value.
    """
    if _EULER_C["val"] is None or _EULER_C["bits"] < bits:
        prec_used = max(int(bits), 64)
        with _prec(ctx.prec):
            ctx.prec = prec_used
            val = arb.const_euler()
        _EULER_C["val"] = val
        _EULER_C["bits"] = prec_used
    return _EULER_C["val"]


def _sum_via_e1(u, thr_bits):
    """S = sum_{k>=2} (-u)^k/(k k!) as an Arb ball, radius < 2^-thr_bits.

    Ei(z) = gamma + ln|z| + sum_{k>=1} z^k/(k k!) for real z != 0 (Cauchy
    principal value for z < 0).  With z = -u and E1(u) = -Ei(-u):

        sum_{k>=1} (-u)^k/(k k!) = -E1(u) - gamma - ln u,
        S = sum_{k>=2} (-u)^k/(k k!) = u - gamma - ln u - E1(u).

    Every step is an Arb operation with an automatic error bound, so the
    result is a rigorous enclosure; there is no truncation and hence no
    tail term.  Precision: E1(u) ~ e^-u/u so its relative accuracy only
    needs thr_bits - u/ln2 bits, while ln u needs an absolute accuracy of
    2^-thr_bits (i.e. thr_bits + log2 ln u bits).  Q = thr_bits + 96 covers
    both with a wide margin.
    """
    Q = max(128, thr_bits + 96)
    with _prec(ctx.prec):
        ctx.prec = Q
        e1 = -arb.ei(-u)
        return u - _euler_ball(Q) - u.log() - e1


def _rad_log2_upper(x):
    """Integer L with rad(x) < 2^L for an exact radius ball, or None if 0."""
    man, ex = x.man_exp()
    man = int(man)
    if man == 0:
        return None
    return int(ex) + man.bit_length()


def _rad_at_most_pow2(x, bits):
    """Exact test rad(x) <= 2^-bits for an exact radius ball (v34).

    Ported from radius_at_most_pow2() of Glaisher–Kinkelin v6.  For an Arb
    magnitude man * 2^exp, rad <= 2^-bits iff man <= 2^(-bits-exp), which is
    equivalent to bit_length(man - 1) <= -bits - exp.  The mantissa is small
    (Arb magnitude precision), so this is an O(1) integer operation with no
    Fraction and no gcd.  Returns True for a zero radius.
    """
    man, ex = x.man_exp()
    man = int(man)
    if man == 0:
        return True
    return (man - 1).bit_length() <= -int(bits) - int(ex)


def _e1_ball(u, rel_bits, need_bits):
    """E1(u) = -Ei(-u) as an Arb ball with absolute radius < 2^-need_bits.

    The caller passes the *relative* working precision rel_bits it believes
    sufficient (E1 ~ e^-u/u is tiny for large u, so rel_bits is smaller than
    need_bits by about (u + ln u)/ln 2).  The result radius is checked, never
    assumed: if it is too wide the precision is raised by exactly the missing
    number of bits (+32) and the call repeated.  The shortfall is remembered
    per process (as extra bits per unit u) so later nodes start higher and the
    retry is not paid again.  The returned ball is a rigorous enclosure in
    every case because arb.ei itself is.
    """
    Q = max(64, int(rel_bits))
    for _ in range(8):
        with _prec(ctx.prec):
            ctx.prec = Q
            e1 = -arb.ei(-u)
        if e1.is_finite():
            if _rad_at_most_pow2(e1.rad(), need_bits):
                return e1
            lg = _rad_log2_upper(e1.rad())
            deficit = (lg + need_bits) if lg is not None else 32
            deficit = max(1, deficit)
        else:
            deficit = max(64, Q // 8)
        _E1_LEARN["retries"] += 1
        uf = float(u.upper()) if u.is_finite() else 0.0
        if uf > 1.0 and deficit > 32:
            _E1_LEARN["slope"] = max(_E1_LEARN["slope"], deficit / uf)
        Q += deficit + 32
    raise ArithmeticError("E1 radius not achieved")


# ---------------------------------------------------------------------------
# v32: bit-burst evaluation of E1(u)  (opt-in per plan through bb_min_u)
# ---------------------------------------------------------------------------
#
# Why.  The e1 engine above hands E1(u) = -Ei(-u) to Arb, whose hypergeometric
# series needs about e*u + O(L/log L) terms: the cost of a node grows roughly
# linearly with u (D = 105000: ~1 s at u ~ 1, ~21 s at u = 60000).  The
# bit-burst method below costs about the same for every u of a plan, because
# it needs relative accuracy L - 1.44 u only and replaces the long series by a
# handful of exact integer binary-splitting sums of total size O(L log L).
#
# Mathematics (all of it exact except the final divisions, which are Arb
# balls).  Write x = mid(u) = s_0 + d_1 + ... + d_J with s_i the leading n_i
# bits of x, n_i = B0 * 2^i, d_i = s_i - s_{i-1} >= 0, d_i/s_{i-1} < 2^(1-n_{i-1}).
#
#   E1(a + d) = E1(a) - e^-a J(a, d),     J(a, d) = int_0^d e^-r / (a + r) dr
#   =>  E1(x) = E1(s_0) - sum_i W_{i-1} J(s_{i-1}, d_i),   W_i = e^-s_i
#       W_i = W_{i-1} e^-d_i.
#
# E1(s_0) (s_0 has B0 bits only) comes from arb.ei and is cached: all nodes of
# a chunk share it.  For one stage put  a = p 2^ea, d = m 2^ed  and expand the
# integrand: e^-r/(a+r) = sum (-r)^n c_n with c_n = c_{n-1}/a + 1/(a n!), so
#
#   J = (1/a) sum_{n>=0} E_n,   H_n = -d/(n+1) H_{n-1},   D_n = (n/a) D_{n-1} + 1,
#   E_n = H_n D_n,  H_0 = E_0 = d,  D_0 = 1.
#
# (E_n, H_n, s_n = E_0+...+E_n) obeys a linear recurrence with rational
# coefficients; its N-step product is evaluated by binary splitting with
# integer matrices of the shape [[x,y,0],[0,z,0],[w,v,c]].
#
# Truncation.  f(r) = e^-r/(a+r) = int_0^inf e^-as e^-r(1+s) ds, hence
# |f^(N)| <= Phi_N = int (1+s)^N e^-as ds, and the Taylor remainder of J after
# N terms is at most Phi_N d^(N+1)/(N+1)!.  Two bounds on e^-a * remainder are
# used, whichever is smaller:
#   (i)  Phi_N <= e^a N!/a^(N+1)      =>  (d/a)^(N+1)/(N+1)
#   (ii) N < a: Phi_N <= 1/(a-N)      =>  e^-a d^(N+1)/((a-N)(N+1)!)
#        with (N+1)! >= ((N+1)/e)^(N+1)
# Both are evaluated in Arb (64 bit) for the chosen N and added to the radius,
# together with e^-s_J (x - s_J)/s_J for the bits of x below n_J and
# r_u e^-(x-r_u)/(x-r_u) for the radius r_u of the ball u itself.
# Float arithmetic only chooses N; it never enters a bound.
#
# Safety nets (none of them is needed for the enclosure itself):
#   * the result radius is checked against 2^-need; otherwise arb.ei is used;
#   * any exception inside the method falls back to arb.ei (counted);
#   * every bb_sentinel-th node is also computed with arb.ei and the two balls
#     must overlap, otherwise the run stops with ArithmeticError;
#   * `python golomb_dickman_33.py test` compares the method with arb.ei (and
#     with mpmath when installed) on a grid of u and precisions;
#   * `bench --bb` prints per-u timings and the overlap check on this machine.

try:                                   # python-flint integers: FFT multiplication
    from flint import fmpz as _BIG
except Exception:                      # pragma: no cover - only without fmpz
    _BIG = int

BB_B0 = 8                  # bits of the shared anchor s_0
BB_LEAF = 48               # terms handled by plain Python ints before fmpz
BB_SENTINEL_DEFAULT = 997  # every 997th node is double-checked against arb.ei
BB_AUTO_MIN_D = 3000       # below this D the default is "bit-burst off"
# _ANCHORS is the bounded OrderedDict created with the other caches above.
_BB_STATS = {"nodes": 0, "terms": 0, "stages": 0, "fallbacks": 0,
             "sentinels": 0, "warned": False,
             "bound_i": 0, "bound_ii": 0, "bound_retries": 0,
             "bound_fallbacks": 0}


def _bb_p2(e):
    """Exact arb 2**e, cached in a bounded LRU (v33).

    v32 deliberately did not cache this.  The value is exact and
    precision-independent, and many stages reuse the same exponents; the
    256-entry bound keeps memory finite while avoiding repeated allocations
    of 2^|e| integers.
    """
    e = int(e)
    v = _lru_get(_BB_P2_CACHE, e, "bb_p2")
    if v is not None:
        return v
    if e >= 0:
        v = arb(1 << e)
    else:
        v = arb(1) / arb(1 << (-e))
    _lru_put(_BB_P2_CACHE, e, v, "bb_p2", BB_P2_CACHE_MAX)
    return v


def _arb_int(n):
    try:
        return arb(n)
    except Exception:
        return arb(int(n))


def _ilog2(x):
    """log2 of a positive int/fmpz as a float, without overflow."""
    x = int(x)
    bl = x.bit_length()
    if bl <= 900:
        return math.log2(x)
    return math.log2(x >> (bl - 60)) + (bl - 60)


def _balls_overlap(a, b):
    """True iff the two balls have a common point (exact bound comparison)."""
    return not (a.upper() < b.lower() or b.upper() < a.lower())


def _bb_mm(A, B):
    xA, yA, zA, wA, vA, cA = A
    xB, yB, zB, wB, vB, cB = B
    return (xA * xB,
            xA * yB + yA * zB,
            zA * zB,
            wA * xB + cA * wB,
            wA * yB + vA * zB + cA * vB,
            cA * cB)


def _bb_leaf(lo, hi, m, p, g, sg, ed):
    """M~_{hi-1} ... M~_lo with plain Python ints (small, fast)."""
    sx, sy = g + sg, ed + sg
    mx, my = -m, -(m * p)
    x, y, z, w, v, c = 1, 0, 1, 0, 0, 1
    for n in range(lo, hi):
        xn = (mx * n) << sx
        yn = my << sy
        cn = ((n + 1) * p) << sg
        nx = xn * x
        ny = xn * y + yn * z
        x, y, z, w, v, c = nx, ny, yn * z, nx + cn * w, ny + cn * v, cn * c
    return (x, y, z, w, v, c)


def _bb_range(lo, hi, m, p, g, sg, ed, leaf):
    if hi - lo <= leaf:
        return tuple(_BIG(t) for t in _bb_leaf(lo, hi, m, p, g, sg, ed))
    mid = (lo + hi) // 2
    return _bb_mm(_bb_range(mid, hi, m, p, g, sg, ed, leaf),
                  _bb_range(lo, mid, m, p, g, sg, ed, leaf))


def _bb_J(p, ea, m, ed, N):
    """Terms n = 0..N-1 of J(a, d), a = p 2^ea, d = m 2^ed:  J ~ num/den * 2^g."""
    g = ed - ea
    sg = max(0, -g, -ed)
    # plain Python ints only while the products stay small (~6000 bits per
    # leaf); later stages have huge entries and go straight to fmpz.
    ebits = int(m).bit_length() + int(p).bit_length() + sg + 20
    leaf = max(1, min(BB_LEAF, 6000 // ebits))
    x, y, z, w, v, c = _bb_range(1, N, m, p, g, sg, ed, leaf)
    return m * (c + w + v), p * c, g


def _bb_log2_tail_i(N, la, ld):
    return (N + 1) * (ld - la) - math.log2(N + 1)


def _bb_log2_tail_ii(N, af, ld):
    if N >= af - 1:
        return math.inf
    return (-af / LN2 + (N + 1) * (ld + 1.0 / LN2 - math.log2(N + 1))
            - math.log2(af - N))


def _bb_choose_N_i(af, la, ld, target_log2):
    """Float proposal using bound (i) only (never a proof)."""
    if not (la > ld):
        raise ValueError("_bb_choose_N_i: need la > ld, got %r <= %r"
                         % (la, ld))
    need = -target_log2
    Ni = max(1, int(need / (la - ld)))
    while _bb_log2_tail_i(Ni, la, ld) > target_log2:
        Ni += max(1, Ni // 50)
    while Ni > 1 and _bb_log2_tail_i(Ni - 1, la, ld) <= target_log2:
        Ni -= 1
    return Ni


def _bb_choose_N(af, la, ld, target_log2):
    """Smallest N found with min(bound i, bound ii) <= 2^target_log2.

    Float heuristic only: the chosen (N, which) is passed through
    _bb_choose_and_bound(), which checks the Arb-computed bound before it
    is used in e1_bitburst().
    """
    Ni = _bb_choose_N_i(af, la, ld, target_log2)
    best = (Ni, "i")
    if af > 64:
        lo = int(math.e * 2.0 ** ld) + 2 if ld < 1000 else 10 ** 9
        n = max(lo, 2)
        ok = False
        for _ in range(200):
            if _bb_log2_tail_ii(n, af, ld) <= target_log2:
                ok = True
                break
            n += max(1, n // 40)
            if n >= af - 1 or n >= best[0]:
                break
        if ok:
            step = max(1, n // 64)
            while n - step > lo and _bb_log2_tail_ii(n - step, af, ld) <= target_log2:
                n -= step
            if n < best[0]:
                best = (n, "ii")
    return best


def _bb_tail_radius(N, which, a_arb, d_arb):
    """Rigorous Arb upper bound for the E1 error of truncating J after N terms.

    Returns an Arb ball with radius 0 (an outward-rounded upper endpoint),
    or None when the requested bound cannot be certified for this input:

      * both bounds require a > 0 and d > 0 (checked on the lower
        endpoints of a_arb and d_arb);
      * bound (ii) additionally requires N < a for every point of a_arb,
        i.e. a_arb.lower() > N.  v32 evaluated the denominator without this
        check, so a float choice at the boundary could produce a non-upper
        bound.  The float chooser is advisory only.

    The expression itself is evaluated at BB_BOUND_BITS = 64 bits; Arb's
    operations enclose all rounding errors at that precision, so .upper()
    is a valid bound for the exact expression in a_arb and d_arb.
    """
    if type(N) is not int or N < 1:
        raise ValueError("_bb_tail_radius: N must be a positive int")
    with _prec(BB_BOUND_BITS):
        if not (a_arb.lower() > 0) or not (d_arb.lower() > 0):
            return None
        if which == "i":
            t = (d_arb / a_arb) ** (N + 1) / (N + 1)
            return t.upper()
        if which == "ii":
            if not (a_arb.lower() > N):
                return None
            t = ((-a_arb).exp() * (arb(1).exp() * d_arb / (N + 1)) ** (N + 1)
                 / (a_arb - N))
            return t.upper()
        raise ValueError("_bb_tail_radius: unknown bound %r" % (which,))


def _bb_choose_and_bound(af, la, ld, target_bits, a_arb, d_arb):
    """Choose N by floats, then verify the bound with Arb before accepting.

    Returns (N, which, tau) with tau <= 2^target_bits proved by comparing
    exact Arb endpoints.  If the float-proposed bound (ii) is not valid in
    Arb, fall back to bound (i); if the bound misses its target, increase N
    until the Arb bound meets it or raise (so _e1_bb falls back to arb.ei).
    """
    target_bits = int(target_bits)
    limit = pow2_ball(target_bits)
    N, which = _bb_choose_N(af, la, ld, float(target_bits))
    for _ in range(128):
        tau = _bb_tail_radius(N, which, a_arb, d_arb)
        if tau is not None and tau.upper() <= limit.lower():
            if which == "i":
                _BB_STATS["bound_i"] += 1
            else:
                _BB_STATS["bound_ii"] += 1
            return N, which, tau
        if which == "ii" and tau is None:
            N = _bb_choose_N_i(af, la, ld, float(target_bits))
            which = "i"
            _BB_STATS["bound_fallbacks"] += 1
            continue
        N += max(1, N // 128)
        _BB_STATS["bound_retries"] += 1
    raise ArithmeticError(
        "bit-burst: could not certify truncation bound <= 2^%d in Arb"
        % target_bits)


def _bb_anchor(top0, e0, wp):
    """(E1(s_0), e^-s_0) at >= wp bits, cached in a bounded LRU (v33).

    v32 cleared the whole table on the 65th entry.  v33 evicts one oldest
    entry at a time and counts hits/misses/evictions.
    """
    key = (top0, e0)
    hit = _ANCHORS.get(key)
    if hit is not None and hit[2] >= wp:
        _ANCHORS.move_to_end(key)
        _CACHE_STATS["anchor_hits"] += 1
        return hit[0], hit[1]
    _CACHE_STATS["anchor_misses"] += 1
    wq = ((wp + 64 + 255) // 256) * 256
    with _prec(wq):
        s0 = arb(top0) * _bb_p2(e0)
        e1 = -arb.ei(-s0)
        w0 = (-s0).exp()
    if key in _ANCHORS:
        del _ANCHORS[key]
    _ANCHORS[key] = (e1, w0, wq)
    while len(_ANCHORS) > ANCHOR_CACHE_MAX:
        _ANCHORS.popitem(last=False)
        _CACHE_STATS["anchor_evictions"] += 1
    return e1, w0


def e1_bitburst(u, rel_bits, need_bits):
    """Ball for E1(u); None if the bit structure of u does not allow the method.

    rel_bits: relative working precision; need_bits: wanted absolute radius
    exponent (the caller checks the radius, see _e1_bb).
    """
    if not u.is_finite():
        return None
    um = u.mid()
    man, ex = um.man_exp()
    man, ex = int(man), int(ex)
    if man <= 0:
        return None
    nb = man.bit_length()
    if nb <= BB_B0 + 2:
        return None
    ru = u.rad()
    if not (um > ru):
        return None
    xl = _ilog2(man) + ex                          # log2 x
    # bits of x that matter: dropping bits below n changes E1 by e^-x * x 2^-n
    nlim = int(rel_bits) + 8 + max(0, int(xl) + 1)
    ns = [BB_B0]
    while ns[-1] < min(nb, nlim):
        ns.append(ns[-1] * 2)
    J = len(ns) - 1
    ns = [min(n, nb) for n in ns]
    tops = [man >> (nb - n) for n in ns]
    exps = [ex + nb - n for n in ns]
    # The anchor E1(s_0) and the first stage terms are larger than E1(x) by
    # e^(x - s_0) <= e^(x 2^(1-B0)); the working precision must cover that.
    lift = int(min(2.0 ** min(xl, 60.0), 1e15) * 2.0 ** (1 - BB_B0) / LN2) + 2
    wp = int(rel_bits) + 24 + max(0, int(xl) + 1) + lift
    target = -(int(need_bits) + 6 + J.bit_length())
    with _prec(wp):
        E1, W = _bb_anchor(tops[0], exps[0], wp)
        err = arb(0)
        for i in range(1, J + 1):
            d_int = tops[i] - (tops[i - 1] << (ns[i] - ns[i - 1]))
            if d_int == 0:
                continue
            p_, ea = tops[i - 1], exps[i - 1]
            m_, ed = d_int, exps[i]
            a_arb = arb(p_) * _bb_p2(ea)
            d_arb = arb(m_) * _bb_p2(ed)
            la = _ilog2(p_) + ea
            ld = _ilog2(m_) + ed
            af = 2.0 ** la if la < 1000 else 1e300
            N, which, tau = _bb_choose_and_bound(
                af, la, ld, target, a_arb, d_arb)
            num, den, g = _bb_J(p_, ea, m_, ed, N)
            Jb = _arb_int(num) / _arb_int(den) * _bb_p2(g)
            E1 = E1 - W * Jb
            err = err + tau
            _BB_STATS["terms"] += N
            _BB_STATS["stages"] += 1
            if i < J:
                W = W * (-d_arb).exp()
        s_J = arb(tops[J]) * _bb_p2(exps[J])
        if not (s_J > 0):
            return None
        # |um - s_J| is non-negative by construction (s_J is the truncation
        # of um to n_J leading bits); abs() keeps the bound valid even if a
        # future rounding change made the difference tiny and negative.
        low = (-s_J).exp() * abs(um - s_J) / s_J        # dropped low bits of x
        xm = um - ru
        if not (xm > 0):
            return None
        ball = ru * (-xm).exp() / xm                     # radius of u itself
        _BB_STATS["nodes"] += 1
        return E1 + arb(0, err.upper() + low.upper() + ball.upper())


def _e1_bb(u, rel, need):
    """e1_bitburst with a verified radius; None means: use arb.ei instead."""
    try:
        E = e1_bitburst(u, rel, need)
    except Exception as exc:                            # never fatal: fall back
        _BB_STATS["fallbacks"] += 1
        if not _BB_STATS["warned"]:
            _BB_STATS["warned"] = True
            print("  WARNING: bit-burst failed (%s: %s); using arb.ei for "
                  "this and possibly later nodes" % (type(exc).__name__, exc))
        return None
    if E is None or not E.is_finite():
        _BB_STATS["fallbacks"] += 1
        return None
    if not _rad_at_most_pow2(E.rad(), need):
        _BB_STATS["fallbacks"] += 1
        return None
    return E



def _eval_e1(k, pl, P, thr_bits, uf, xf):
    """G(kh) = u (1+e^-t) exp(-u - E1(u)).

    This is the same value as the v31 route e^gamma u^2 (1+e^-t) exp(-2u+S)
    with S = u - gamma - ln u - E1(u): gamma and ln u cancel exactly, so the
    direct form needs neither Euler's constant, nor a logarithm, nor the
    cancellation-guard bits of the old power series.  The three exponentials
    run at the plan precision P instead of P + u/ln 2 + 16, and E1 is asked
    only for the relative accuracy that it needs.
    """
    with _prec(ctx.prec):
        ctx.prec = P
        em, u = _mk_u(k, pl)
        need = thr_bits + 3
        if uf > 1.0:
            rel = (need - int((uf + xf) / LN2) + _E1_GUARD
                   + int(_E1_LEARN["slope"] * uf))
        else:
            rel = need + _E1_GUARD + int(math.log2(abs(xf) + 2.0))
        E1 = None
        if uf >= pl.get("bb_min_u", math.inf):
            E1 = _e1_bb(u, rel, need)
            sent = pl.get("bb_sentinel", 0)
            if E1 is not None and sent and k % sent == 0:
                ref = _e1_ball(u, rel, need)
                _BB_STATS["sentinels"] += 1
                if not _balls_overlap(E1, ref):
                    raise ArithmeticError(
                        "bit-burst sentinel mismatch at node k=%d (u~%.6g): "
                        "E1 balls from bit-burst and arb.ei are disjoint; the "
                        "run is INVALID, rerun with --no-bb" % (k, uf))
        if E1 is None:
            E1 = _e1_ball(u, rel, need)
        ctx.prec = P
        return (-u - E1).exp() * u * (1 + em)


def _eval_series(k, pl, P, thr_bits, uf, xf):
    # For very small u the power series S(u)=sum (-u)^k/(k*k!) converges in a few
    # terms and is cheaper than arb.ei + log + Euler-gamma.  The whole left side
    # (t < 0) has u < 1/e ~ 0.368, so this covers it and avoids the ei/log path.
    use_small_u_series = (uf <= SMALL_U_SERIES and uf >= 0)
    if pl.get("series_engine", SERIES_ENGINE) == "e1" and uf > 0 and not use_small_u_series:
        return _eval_e1(k, pl, P, thr_bits, uf, xf)
    with _prec(ctx.prec):
        Pv = P + (int(uf / LN2) + 16 if uf > 1 else 0)
        ctx.prec = Pv
        em, u = _mk_u(k, pl)
        S, rem = series_S(u, uf, xf, thr_bits, m=pl.get("rs_m"))
        expo = -2 * u + S + arb(0, rem)
        return get_EG(Pv) * u * u * (1 + em) * expo.exp()


def _eval_cf(k, pl, P, gap_bits, nmax):
    with _prec(ctx.prec):
        ctx.prec = P
        em, u = _mk_u(k, pl)
        ctx.prec = gap_bits + 96 + int(math.log2(nmax + 2))
        f = cf_f_hull(u, gap_bits, nmax, pl.get("cf_block", CF_BLOCK))
        ctx.prec = P
        E1 = (-u).exp() * f
        return (-u - E1).exp() * u * (1 + em)


def _eval_asym(k, pl, P, K):
    with _prec(ctx.prec):
        ctx.prec = P
        em, u = _mk_u(k, pl)
        w = (-u).exp()
        # v33: one reciprocal ball replaces 2K+1 interval divisions.  The
        # recurrence is algebraically identical to v32; interval rounding
        # differs slightly, and the postcondition rad < 2^-Eb is still
        # checked by node_ball() as before.
        inv_u = arb(1) / u
        if K == 0:
            Ssum = arb(0)
        else:
            Ssum = arb(1)
            for j in range(K - 1, 0, -1):
                Ssum = 1 - (Ssum * j) * inv_u
        f = arb(1)
        for j in range(1, K + 1):
            f = (f * j) * inv_u
        rem = f * inv_u
        E1 = w * (Ssum * inv_u + arb(0, rem))
        return (-u - E1).exp() * u * (1 + em)


def _est(k, pl):
    h = pl["h"]
    tf = k * h
    emf = math.exp(-tf)
    xf = tf - emf
    uf = math.exp(xf) if xf < 700.0 else math.inf
    l1p = math.log1p(emf)
    lng = (EULER_F + 2 * xf + l1p) if xf < 0 else (xf - uf + l1p)
    return xf, uf, lng


def _method_of_estimate(xf, uf, lng, pl):
    """Choose a route from an already-computed estimate.

    Returns (method, asymptotic_K).  Keeping K alongside the method avoids
    running asym_K() twice for every automatically selected asymptotic node.
    The route heuristic deliberately uses the plan's base Ebits, matching
    method_of() in v29 even when a far-tail precision ladder is enabled.
    """
    L_eps = pl["Ebits"] * LN2
    if L_eps + lng + 2.0 < 0:
        return "skip", None
    if xf >= 0:
        Ka = asym_K(xf, uf, lng, L_eps)
        if Ka is not None:
            return "asym", Ka
        if uf >= pl.get("cf_min_u", 1e18):
            return "cf", None
    return "series", None


def method_of(k, pl):
    """Route selection (heuristic only); kept for callers and diagnostics."""
    xf, uf, lng = _est(k, pl)
    return _method_of_estimate(xf, uf, lng, pl)[0]


def node_ball(k, pl, force=None):
    """Strict ball for G(kh) with rad < 2^{-Eb}.

    Eb is pl["Ebits"] for the core of the sum.  compute_chunks() may lower it
    for a far-tail chunk (pl["Eb_target"]); the returned ball is still a
    strict enclosure, only its declared radius is larger, and the final
    interval check in certify() remains the arbiter of the digit proof.
    The Arb precision is restored on exit, including on the fast path.
    """
    with _prec(ctx.prec):
        Eb = int(pl.get("Eb_target", pl["Ebits"]))
        xf, uf, lng = _est(k, pl)
        L_eps = Eb * LN2
        eps = pow2_ball(-Eb)
        need_ln = L_eps + lng + 2.0

        if need_ln < 0:
            ctx.prec = 128
            em, u = _mk_u(k, pl)
            g = (get_EG(128) * u * u * (1 + em)) if xf < 0 \
                else (u * (-u).exp() * (1 + em))
            if g.is_finite():
                ub = g.upper()
                if ub < eps:
                    ball = ub / 2 + arb(0, ub / 2)
                    if ball.is_finite() and ball.rad() < eps:
                        return ball
            ctx.prec = max(ctx.prec, 128)

        P = max(64, int(need_ln / LN2) + int(math.log2(uf + 2.0)) + 64)
        thr_bits = int(need_ln / LN2) + 4
        gap_bits = max(32, int((L_eps + lng - uf + 4.0) / LN2) + 2) if xf >= 0 else 0
        if force:
            meth = force
            Ka = asym_K(xf, uf, lng, L_eps) if (xf >= 0 and meth == "asym") else None
        else:
            meth, Ka_base = _method_of_estimate(xf, uf, lng, pl)
            if meth == "asym":
                # Without a precision ladder the routing and node target
                # precisions coincide, so reuse Ka.  With a relaxed far-tail
                # target, preserve v29's second calculation at Eb_target.
                Ka = (Ka_base if Eb == pl["Ebits"]
                      else asym_K(xf, uf, lng, L_eps))
            else:
                Ka = None
        if Ka is not None and (Ka % 2):
            Ka += 1
        X = max(L_eps + lng - uf + xf, 1.0) if xf >= 0 else 1.0
        nmax = int(3.0 * X * (0.22 + 0.14 * X / max(uf, 1.0))) + 4000

        for _ in range(8):
            try:
                if meth == "asym" and Ka is not None:
                    g = _eval_asym(k, pl, P, Ka)
                elif meth == "cf":
                    g = _eval_cf(k, pl, P, gap_bits, nmax)
                else:
                    g = _eval_series(k, pl, P, thr_bits, uf, xf)
                if g.is_finite() and g.rad() < eps:
                    return g
            except _Escalate:
                nmax *= 2
            P += max(64, P // 4)
            thr_bits += max(64, thr_bits // 4)
            gap_bits += max(32, gap_bits // 4)
        raise ArithmeticError("node k=%d: radius not achieved" % k)


def autotune_cf_min_u(pl, log=print):
    """Benchmark cf_min_u on this machine.  Slow; only for tuning.

    Returns the measured threshold u above which cf beats series by at
    least 10%, or None when no such threshold was found.  The caller is
    expected to fall back to _heuristic_cf_min_u(D, G) in the None case.

    Candidate filtering
    -------------------
    * A candidate u is dropped if it exceeds half the largest u that can
      occur in the plan, because such nodes never get used.  For a plan
      with N = D + G, the largest u is roughly (N+8)*10 (since
      u(K_R h) ~ e^{(N+8)*ln(10)}); with G=30 this is (D+38)*10.

    * A candidate u is dropped if it exceeds 0.30·L_eps, since nodes
      there are handled by the asymptotic branch, not cf or series.  The
      0.30 factor is empirical; it is a speed heuristic, not a
      correctness constraint.

    The candidates are scanned in increasing u and the scan stops at the
    first u where cf wins.  Order matters: the CF step count is not
    monotone in u (the S-fraction can be much cheaper at 10^5 than at
    5*10^4), but the break-even itself only moves upwards when the series
    engine becomes faster, so an ascending scan finds it.  A descending
    scan, as used through v30, returns None immediately once the series is
    faster at the first candidate — which is what the v31 engine does.
    """
    L_eps = pl["Ebits"] * LN2

    # Largest u reachable in this plan; above it, cf/series are unused.
    u_max_plan = (pl["N"] + 8) * 10.0
    hard_ceiling = min(u_max_plan / 2.0, 0.30 * L_eps)

    # 65000/70000 bracket the measured e1 series/cf break-even (~65500 at
    # D=105000, ~46000 at D=75000); without them the 0.30*L_eps ceiling
    # below can cut the ascending scan short of the crossing.
    all_candidates = (20000, 30000, 40000, 50000, 60000, 65000, 70000,
                      80000, 100000, 120000, 150000, 200000)
    if pl.get("bb_min_u", math.inf) < math.inf:
        # bit-burst is the series-side engine now: the crossing moves to
        # about 0.4 L, and cf is hopeless far below it (minutes per node).
        all_candidates = tuple(int(f * L_eps) for f in
                               (0.30, 0.34, 0.38, 0.42, 0.46, 0.50))
        hard_ceiling = min(u_max_plan / 2.0, 0.55 * L_eps)
    candidates = [uu for uu in all_candidates if uu <= hard_ceiling]

    if not candidates:
        log("  autotune: no candidate u ≤ min(u_max_plan/2=%.0f, 0.30·L_eps=%.0f); "
            "plan is too small for cf to matter (D=%d)"
            % (u_max_plan / 2.0, 0.30 * L_eps, pl["D"]))
        return None

    log("  autotune: candidates (u) = %s" % (candidates,))
    cand = None
    for uu in candidates:
        t = solve_t(math.log(uu), 0.0, 40.0)
        k = int(round(t / pl["h"]))
        if k >= pl["K_R"]:
            log("  autotune u~%6d: node k=%d is outside the plan; skipping"
                % (uu, k))
            continue
        res = {}
        for name in ("cf", "series"):
            t0 = time.time()
            node_ball(k, pl, force=name)
            res[name] = time.time() - t0
        log("  autotune u~%6d: series %.2fs | cf %.2fs"
            % (uu, res["series"], res["cf"]))
        if res["cf"] < 0.9 * res["series"]:
            cand = uu
            break

    if cand is None:
        log("  autotune: no measurable speedup found in the tested range; "
            "caller will use the heuristic fallback")
        return None
    log("  autotune: cf becomes faster at u ≈ %d" % cand)
    return float(cand)


# ============================================================================
# §7. Parallel computation with checkpoints
# ============================================================================

def run_chunk(lo, hi, pl, ebits=None):
    """One chunk: strict integer enclosure of the even and odd node sums.

    ``ebits`` is the declared per-node radius exponent for this chunk.  It is
    either pl["Ebits"] (the global plan value) or a slightly relaxed value
    from the far-tail precision ladder.  Relaxation never weakens the
    inclusion property of a node ball; it only enlarges its declared radius,
    and certify() re-checks the assembled interval.
    """
    S = pl["S"]
    get_EG(pl["EGbits"])
    ctx.prec = pl["Ebits"] + 256
    if ebits is not None and int(ebits) != int(pl["Ebits"]):
        pl = dict(pl)
        pl["Eb_target"] = int(ebits)
    # Reset per-chunk em cache so chunks are order-independent and each starts
    # from an exact exp(-h*lo) rather than a long product chain.
    _EM_CACHE["k"] = None
    _EM_CACHE["em"] = None
    _EM_CACHE["steps"] = 0
    se, so = arb(0), arb(0)
    for k in range(lo, hi):
        g = node_ball(k, pl)
        ctx.prec = pl["Ebits"] + 256
        if k & 1:
            so = so + g
        else:
            se = se + g
    return lo, hi, to_fixed(se, S), to_fixed(so, S)


# --- worker process state (initializer instead of per-task setup) -----------

_WORKER = {}


def _worker_init(pw):
    """Initialise Arb context and e^gamma once per worker process."""
    _WORKER["pl"] = pw
    get_EG(pw["EGbits"])
    ctx.prec = pw["Ebits"] + 256


def _run_chunk_worker(lo, hi, ebits):
    return run_chunk(lo, hi, _WORKER["pl"], ebits)


# --- checkpoint format, identity, schema migration --------------------------

def _chunk_is_well_formed(c, lo, hi):
    """Format/consistency check only; does NOT prove mathematical origin."""
    if not (isinstance(c, tuple) and len(c) == 4):
        return False
    if lo >= hi:
        return False
    if type(c[0]) is not int or type(c[1]) is not int:
        return False
    if c[0] != lo or c[1] != hi:
        return False
    for pair in c[2:]:
        if not (isinstance(pair, tuple) and len(pair) == 2):
            return False
        if not all(type(v) is int for v in pair):
            return False
        if pair[0] > pair[1]:
            return False
    return True


def _source_sha256():
    try:
        with open(__file__, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except Exception:
        return "unavailable"


def _checkpoint_identity(pl, chunk):
    """Fingerprint to detect accidental mixing of different runs."""
    return {
        "schema": CHECKPOINT_SCHEMA_VERSION,
        "format": CHECKPOINT_FORMAT,
        "program_version": VERSION,
        "source_sha256": _source_sha256(),
        "python": sys.version,
        "platform": platform.platform(),
        "python_flint": getattr(flint, "__version__", "unknown"),
        "parameters": dict(
            {k: str(pl[k]) for k in
             ("D", "G", "h", "Ebits", "S", "EGbits",
              "K_L", "K_R", "cf_min_u")},
            bb_min_u=str(float(pl.get("bb_min_u", math.inf)))),
        "precision_ladder": bool(pl.get("precision_ladder", False)),
        "ladder_max_relax_bits": int(pl.get("ladder_max_relax_bits",
                                           LADDER_MAX_RELAX_BITS)),
        "rs_m": int(pl.get("rs_m", RS_M)),
        "cf_block": int(pl.get("cf_block", CF_BLOCK)),
        "chunk": int(chunk),
    }


def _meta_path(ckpt):
    return os.path.join(ckpt, CHECKPOINT_META_NAME)


def chunk_from_meta(ckpt):
    """Return the chunk size recorded in the current meta file, or None."""
    mp = _meta_path(ckpt)
    if not os.path.exists(mp):
        return None
    try:
        with open(mp, encoding="utf-8") as f:
            obj = json.load(f)
        return int(obj["chunk"])
    except Exception:
        return None


def _legacy_meta_files(ckpt):
    return [n for n in LEGACY_META_NAMES
            if os.path.exists(os.path.join(ckpt, n))]


def scan_checkpoint_schema(ckpt):
    """Classify a checkpoint directory: empty / current / legacy / unknown.

    Raises CheckpointSchemaError when two formats coexist.  The caller must
    never silently mix them: chunk pickles carry no schema tag of their own.
    """
    if not ckpt or not os.path.isdir(ckpt):
        return "empty", []
    current = os.path.exists(_meta_path(ckpt))
    legacy = _legacy_meta_files(ckpt)
    other = sorted(n for n in os.listdir(ckpt)
                   if n.startswith("meta_") and n.endswith(".json")
                   and n != CHECKPOINT_META_NAME
                   and n not in LEGACY_META_NAMES)
    if current and (legacy or other):
        raise CheckpointSchemaError(
            "%s: mixed checkpoint formats (%s and %s).  Keep one schema per "
            "directory: move the old files out, or run migrate-checkpoints."
            % (ckpt, CHECKPOINT_META_NAME, ", ".join(legacy + other)))
    if legacy and other:
        raise CheckpointSchemaError(
            "%s: several legacy checkpoint formats coexist (%s); refused."
            % (ckpt, ", ".join(legacy + other)))
    if current:
        return "current", []
    if legacy:
        return "legacy", legacy
    if other:
        return "unknown", other
    return "empty", []


def _read_legacy_identity(path):
    """Return a normalised identity dict for meta.pkl / meta_v12.json."""
    name = os.path.basename(path)
    try:
        if name.endswith(".pkl"):
            obj = _safe_load(path)
            # 40000/golomb_dickman.py wrote
            #   (D, G, h, Ebits, K_L, K_R, chunk, "v2")
            if not (isinstance(obj, tuple) and len(obj) >= 7):
                raise ValueError("unexpected meta.pkl payload")
            D, G, h, Ebits, K_L, K_R, chunk = obj[:7]
            return {"D": int(D), "G": int(G), "h": repr(float(h)),
                    "Ebits": int(Ebits), "K_L": int(K_L), "K_R": int(K_R),
                    "chunk": int(chunk), "format": "meta.pkl"}
        with open(path, encoding="utf-8") as f:
            obj = json.load(f)
        if not isinstance(obj, dict):
            raise ValueError("meta json is not an object")
        params = obj.get("parameters")
        if not isinstance(params, dict):
            raise ValueError("meta json has no parameters object")
        return {"D": int(params["D"]), "G": int(params["G"]),
                "h": repr(float(params["h"])),
                "Ebits": int(params["Ebits"]), "K_L": int(params["K_L"]),
                "K_R": int(params["K_R"]), "chunk": int(obj["chunk"]),
                "format": obj.get("format", name)}
    except CheckpointSchemaError:
        raise
    except Exception as exc:
        raise CheckpointSchemaError(
            "%s: cannot read legacy checkpoint metadata (%s: %s)"
            % (path, type(exc).__name__, exc))


def _identity_matches_plan(ident, pl, chunk):
    want = {"D": pl["D"], "G": pl["G"], "h": repr(float(pl["h"])),
            "Ebits": pl["Ebits"], "K_L": pl["K_L"], "K_R": pl["K_R"],
            "chunk": int(chunk)}
    bad = [k for k, v in want.items() if ident.get(k) != v]
    return bad


def migrate_checkpoints(ckpt, pl, chunk, log=print):
    """Explicitly convert meta.pkl / meta_v12.json to the current schema.

    The conversion only renames metadata; the chunk pickles keep their
    v12 layout, which this build reads unchanged.  Every chunk file is checked for
    presence and well-formed bounds before anything is renamed.  Migrated
    directories are AUDIT-ONLY: the chunks were produced by an older program
    and have not been recomputed, so `audit-resume` may use them but
    `certify --certify-mode strict` never does.
    """
    if not os.path.isdir(ckpt):
        raise CheckpointSchemaError("%s: no such checkpoint directory" % ckpt)
    schema, legacy = scan_checkpoint_schema(ckpt)
    if schema == "current":
        log("%s: already %s; nothing to do" % (ckpt, CHECKPOINT_META_NAME))
        return 0
    if schema == "empty":
        raise CheckpointSchemaError("%s: no checkpoint metadata found" % ckpt)
    if schema == "unknown":
        raise CheckpointSchemaError(
            "%s: unknown checkpoint schema %s; current schema is %s"
            % (ckpt, ", ".join(legacy), CHECKPOINT_META_NAME))
    if len(legacy) != 1:
        raise CheckpointSchemaError(
            "%s: exactly one legacy metadata file is required, found %s"
            % (ckpt, ", ".join(legacy)))

    old_name = legacy[0]
    old_path = os.path.join(ckpt, old_name)
    ident = _read_legacy_identity(old_path)
    bad = _identity_matches_plan(ident, pl, chunk)
    if bad:
        raise CheckpointSchemaError(
            "%s: legacy metadata does not match this plan (%s).  Use the same "
            "--digits/--guard/--chunk, or start a fresh directory."
            % (old_path, ", ".join(bad)))

    n0, n1 = -pl["K_L"], pl["K_R"] + 1
    bounds = [(lo, min(lo + chunk, n1)) for lo in range(n0, n1, chunk)]
    missing, broken = [], []
    for lo, hi in bounds:
        path = os.path.join(ckpt, "c_%d.pkl" % lo)
        if not os.path.exists(path):
            missing.append(os.path.basename(path))
            continue
        try:
            c = _safe_load(path)
            if not _chunk_is_well_formed(c, lo, hi):
                broken.append(os.path.basename(path))
        except Exception:
            broken.append(os.path.basename(path))
    if missing or broken:
        raise CheckpointSchemaError(
            "%s: cannot migrate: %d missing and %d malformed chunk file(s) "
            "(first: %s).  A partial legacy directory is not migrated; "
            "delete it and recompute, or restore the missing files."
            % (ckpt, len(missing), len(broken),
               (missing + broken)[:3]))

    identity = _checkpoint_identity(pl, chunk)
    _write_text_lf(_meta_path(ckpt),
                   json.dumps(identity, sort_keys=True, indent=2) + "\n")
    os.replace(old_path, old_path + ".migrated")
    provenance = {
        "migrated_from": old_name,
        "migrated_to": CHECKPOINT_META_NAME,
        "schema": CHECKPOINT_SCHEMA_VERSION,
        "chunks": len(bounds),
        "certificate": "NONE - AUDIT ONLY",
        "note": "chunks were produced by an older program and were not recomputed",
    }
    _write_text_lf(os.path.join(ckpt, "MIGRATION.json"),
                   json.dumps(provenance, sort_keys=True, indent=2) + "\n")
    log("%s: migrated %s -> %s (%d chunks, AUDIT ONLY)"
        % (ckpt, old_name, CHECKPOINT_META_NAME, len(bounds)))
    return len(bounds)


def _identity_key(identity):
    """Fields that define the plan; provenance fields are not compared.

    source_sha256, python and platform are provenance.  A checkpoint
    directory remains readable after a code edit or on another machine (in
    audit mode), but a change of D/G/h/Ebits/K_L/K_R/chunk/ladder or of
    the rounding path (program_version, rs_m, cf_block) is refused: those
    change which intervals the pickles mean.  v33 includes program_version
    so that checkpoints produced by v32 (or any other version) are refused
    instead of silently mixed; cf_block is included because a different
    convergence-check stride changes node rounding.
    """
    return {
        "schema": identity.get("schema"),
        "format": identity.get("format"),
        "program_version": identity.get("program_version"),
        "parameters": identity.get("parameters"),
        "precision_ladder": identity.get("precision_ladder"),
        "ladder_max_relax_bits": identity.get("ladder_max_relax_bits"),
        # Older meta files have no rs_m: the canonical value was RS_M=32.
        "rs_m": identity.get("rs_m", RS_M),
        "cf_block": identity.get("cf_block", CF_BLOCK),
        "chunk": identity.get("chunk"),
    }


def _load_checkpoint_meta(ckpt, identity, log=print):
    """Validate/initialise the current meta file.  Returns nothing."""
    mp = _meta_path(ckpt)
    if os.path.exists(mp):
        with open(mp, encoding="utf-8") as f:
            old = json.load(f)
        if _identity_key(old) != _identity_key(identity):
            raise CheckpointSchemaError(
                "%s: checkpoint fingerprint mismatch.  This directory holds a "
                "different plan or ladder setting.  Use a fresh "
                "--ckpt directory (or --digits/--guard/--chunk as before)."
                % ckpt)
        if old.get("source_sha256") != identity.get("source_sha256"):
            log("  NOTE: checkpoint source hash differs from this build; "
                "the plan matches, provenance is recorded but not trusted.")
    else:
        _write_text_lf(mp, json.dumps(identity, sort_keys=True, indent=2) + "\n")


def _target_error_bits(D):
    """Absolute error budget for one chunk, in bits.

    The proof needs the total error below 10^-D.  We reserve 4 decimal
    digits for the sum over chunks and split the rest evenly.  Keeping the
    budget explicit is what makes the precision ladder auditable rather than
    a guess.
    """
    return D * LOG2_10 + 4.0


def _ladder_ebits_map(pl, bounds, enabled=True, max_relax=None):
    """Per-chunk declared radius exponent for the far-tail precision ladder.

    For each chunk we may lower the per-node target exponent from Ebits to
    Ebits - r as long as the chunk's worst-case absolute error
        (hi - lo) * 2^-(Ebits - r)
    stays below a fixed share of the global 10^-D budget.  r is capped and
    never eats into the last LADDER_MIN_GUARD_BITS bits above D.  Nothing
    here affects inclusion: it only chooses how tightly each ball is asked
    to be computed.
    """
    Eb = int(pl["Ebits"])
    if not enabled:
        return {lo: Eb for lo, hi in bounds}, 0
    cap = LADDER_MAX_RELAX_BITS if max_relax is None else int(max_relax)
    cap = max(0, min(int(cap), Eb))
    budget = _target_error_bits(pl["D"]) + math.log2(max(1, len(bounds)))
    floor_eb = int(pl["D"] * LOG2_10) + LADDER_MIN_GUARD_BITS + 8
    out = {}
    relaxed = 0
    for lo, hi in bounds:
        r = int(math.floor(Eb - budget - math.ceil(math.log2(max(1, hi - lo)))))
        r = max(0, min(cap, r, Eb - floor_eb))
        out[lo] = Eb - r
        relaxed += 1 if r else 0
    return out, relaxed


class _AsyncCheckpointWriter:
    """Serialise chunk pickles on a writer thread.

    The compute workers never block on fsync.  Every write goes to a .tmp
    file and is then atomically renamed, so a crash leaves either the old
    chunk or the new one, never a half-written pickle.
    """

    def __init__(self, ckpt):
        self.ckpt = ckpt
        self.queue = queue.Queue()
        self.error = None
        self.written = 0
        self.thread = threading.Thread(target=self._run, name="ckpt-writer",
                                       daemon=True)
        self.thread.start()

    def _run(self):
        while True:
            c = self.queue.get()
            try:
                if c is None:
                    return
                path = os.path.join(self.ckpt, "c_%d.pkl" % c[0])
                tmp = path + ".tmp"
                with open(tmp, "wb") as f:
                    pickle.dump(c, f, protocol=pickle.HIGHEST_PROTOCOL)
                    f.flush()
                    os.fsync(f.fileno())
                os.replace(tmp, path)
                self.written += 1
            except BaseException as exc:  # noqa: BLE001 - propagated to main
                if self.error is None:
                    self.error = exc
            finally:
                self.queue.task_done()

    def submit(self, c):
        if self.error is not None:
            raise self.error
        self.queue.put(c)

    def close(self):
        if self.thread.is_alive():
            self.queue.put(None)
            self.thread.join()
        self.queue.join()
        if self.error is not None:
            raise self.error


class FreshChunks(list):
    """Only compute_chunks(trust_checkpoint=False) returns this type."""


def compute_chunks(pl, jobs, chunk, ckpt, deadline=None, log=print,
                   trust_checkpoint=False, precision_ladder=False,
                   ladder_max_relax_bits=LADDER_MAX_RELAX_BITS, rs_m=RS_M):
    """Compute chunks.  Bounded memory: at most 2?jobs in flight.

    Jobs are submitted to processes initialised once (Arb context + e^gamma),
    not re-initialised per task.  Checkpoints are written asynchronously.
    """
    pw = {k: pl[k] for k in ("D", "G", "h", "Ebits", "S", "EGbits",
                             "K_L", "K_R", "cf_min_u")}
    pw["precision_ladder"] = bool(precision_ladder)
    pw["ladder_max_relax_bits"] = int(ladder_max_relax_bits)
    pw["rs_m"] = int(rs_m)
    pw["cf_block"] = int(pl.get("cf_block", CF_BLOCK))
    pw["bb_min_u"] = float(pl.get("bb_min_u", math.inf))
    pw["bb_sentinel"] = int(pl.get("bb_sentinel", 0))
    if pw["rs_m"] % 2 != 0:
        raise ValueError("rs_m must be even (rectangular splitting block size)")
    n0, n1 = -pl["K_L"], pl["K_R"] + 1
    bounds = [(lo, min(lo + chunk, n1)) for lo in range(n0, n1, chunk)]
    identity = _checkpoint_identity(pw, chunk)
    done = {}

    pl_for_ladder = pw
    ebits_map, n_relaxed = _ladder_ebits_map(
        pl_for_ladder, bounds, precision_ladder, ladder_max_relax_bits)
    if precision_ladder:
        log("  precision ladder: %d/%d chunks relaxed (max %d bits, "
            "floor D+%d bits)"
            % (n_relaxed, len(bounds), ladder_max_relax_bits,
               LADDER_MIN_GUARD_BITS))

    if ckpt:
        os.makedirs(ckpt, exist_ok=True)
        schema, legacy = scan_checkpoint_schema(ckpt)
        if schema == "legacy":
            raise CheckpointSchemaError(
                "%s: legacy checkpoint metadata (%s).  This build writes %s.  "
                "Nothing was read or overwritten.  Either run\n"
                "  python golomb_dickman_" + VERSION + ".py migrate-checkpoints --ckpt %s "
                "--digits %d --chunk %d\n"
                "to convert it for audit use, or choose a fresh --ckpt."
                % (ckpt, ", ".join(legacy), CHECKPOINT_META_NAME,
                   ckpt, pl["D"], chunk))
        if schema == "unknown":
            raise CheckpointSchemaError(
                "%s: unknown metadata %s (current is %s); refusing to mix "
                "formats" % (ckpt, ", ".join(legacy), CHECKPOINT_META_NAME))
        _load_checkpoint_meta(ckpt, identity, log)
        if trust_checkpoint:
            for lo, hi in bounds:
                path = os.path.join(ckpt, "c_%d.pkl" % lo)
                if not os.path.exists(path):
                    continue
                try:
                    c = _safe_load(path)
                    if _chunk_is_well_formed(c, lo, hi):
                        done[lo] = c
                except Exception:
                    pass
            if os.path.exists(os.path.join(ckpt, "MIGRATION.json")):
                log("  NOTE: migrated legacy checkpoints; audit-only")

    todo = sorted([b for b in bounds if b[0] not in done], key=lambda b: -b[0])
    if done:
        log("WARNING: accepted %d/%d checkpoint chunks without recomputation; "
            "this is NOT a proof-bearing mode" % (len(done), len(bounds)))

    writer = _AsyncCheckpointWriter(ckpt) if ckpt else None
    t0 = time.time()
    fin = 0

    def accept(c):
        nonlocal fin
        lo, hi = c[0], c[1]
        if not _chunk_is_well_formed(c, lo, hi):
            raise ArithmeticError("corrupted chunk result %r" % (lo,))
        done[lo] = c
        if writer is not None:
            writer.submit(c)
        fin += 1
        elapsed = time.time() - t0
        print("\r  chunks %d/%d  elapsed %6.0fs  remaining ~%6.0fs   "
              % (len(done), len(bounds), elapsed,
                 elapsed / max(fin, 1) * max(0, len(todo) - fin)),
              end="", flush=True)

    stopped = False
    try:
        if jobs <= 1 or len(todo) <= 1:
            for lo, hi in todo:
                if deadline and time.time() > deadline:
                    stopped = True
                    break
                accept(run_chunk(lo, hi, pw, ebits_map[lo]))
        else:
            # More queued chunks use a little more parent memory, but keep
            # workers supplied while results/checkpoints are accepted.
            max_in_flight = max(4, jobs * 4)
            todo_iter = iter(todo)
            pending = set()

            def submit_next():
                try:
                    lo, hi = next(todo_iter)
                except StopIteration:
                    return False
                pending.add(ex.submit(_run_chunk_worker, lo, hi, ebits_map[lo]))
                return True

            with ProcessPoolExecutor(
                    max_workers=jobs, mp_context=_get_mp_context(),
                    initializer=_worker_init, initargs=(pw,)) as ex:
                while len(pending) < max_in_flight and submit_next():
                    pass
                while pending:
                    tmo = None if not deadline else max(
                        1.0, min(30.0, deadline - time.time()))
                    fin_set, pending = wait(pending, timeout=tmo,
                                            return_when=FIRST_COMPLETED)
                    for f in fin_set:
                        accept(f.result())
                    while len(pending) < max_in_flight:
                        if not submit_next():
                            break
                    if deadline and time.time() > deadline and pending:
                        stopped = True
                        for f in pending:
                            f.cancel()
                        for f in [f for f in pending if not f.cancelled()]:
                            accept(f.result())
                        pending = set()
    finally:
        if writer is not None:
            writer.close()

    if todo:
        print()
    if stopped:
        return None

    result = [done[k] for k in sorted(done)]
    cursor = n0
    for c in result:
        if c[0] != cursor or c[1] <= c[0]:
            raise ArithmeticError("gap/overlap near index %d" % cursor)
        cursor = c[1]
    if cursor != n1 or len(result) != len(bounds):
        raise ArithmeticError("incomplete node coverage: %d != %d" % (cursor, n1))
    if trust_checkpoint:
        return result
    return FreshChunks(result)


# ============================================================================
# §8. Final certificate (all arithmetic in exact Python integers)
# ============================================================================

def certify(pl, chunks, verbose=True, require_fresh=True):
    """Strict integer interval for λ (unit 2^{-S}) and certified digits.

    Trust boundary.  This function only *assembles* the interval: it
    checks that every chunk is a well-formed 4-tuple, that the chunk
    bounds tile [-K_L, K_R] without gaps, and that the assembly covers
    every node.  It cannot verify that the integers inside the chunks were
    produced by an actual enclosure computation, so its conclusion is only
    as trustworthy as its input.  A certificate is proof-bearing only if
    the chunks come from compute_chunks(trust_checkpoint=False), which
    recomputes every node in Arb.  Chunks loaded under
    trust_checkpoint=True are unverified input by definition;
    run_certificate refuses to write a certificate in that mode.

    FreshChunks is a cheap marker, not a proof: it is forgeable in one line.
    It only closes the accidental scenario of assembling a certificate from
    hand-made or checkpoint-loaded chunks; audit callers must pass
    require_fresh=False explicitly.
    """
    if require_fresh and not isinstance(chunks, FreshChunks):
        raise ArithmeticError(
            "certify: chunks did not come from compute_chunks in this "
            "process; pass require_fresh=False only for audit use")
    S, D = pl["S"], pl["D"]

    cursor = -pl["K_L"]
    for c in chunks:
        if not (isinstance(c, tuple) and len(c) == 4
                and _chunk_is_well_formed(c, cursor, c[1])):
            raise ArithmeticError("invalid chunk format or bounds during assembly")
        cursor = c[1]
    if cursor != pl["K_R"] + 1:
        raise ArithmeticError("certificate assembled without covering all nodes")

    hn, hd = pl["h"].as_integer_ratio()
    Lsum = sum(c[2][0] + c[3][0] for c in chunks)
    Hsum = sum(c[2][1] + c[3][1] for c in chunks)
    lo_fin = (hn * Lsum) // hd
    hi_fin = -((-hn * Hsum) // hd)
    B = to_fixed(pl["Bdisc"], S)[1]
    TR = to_fixed(pl["tailR"], S)[1]
    TL = to_fixed(pl["tailL"], S)[1]
    lam_lo = lo_fin - B
    lam_hi = hi_fin + TR + TL + B
    if not (lam_lo > 0 and lam_hi > lam_lo):
        raise ArithmeticError("invalid interval: lo=%d hi=%d" % (lam_lo, lam_hi))

    scale = 10 ** D
    a = (lam_lo * scale) >> S
    b = (lam_hi * scale) >> S
    res = dict(
        lam_lo=lam_lo, lam_hi=lam_hi, S=S, proven=(a == b),
        digits=(str(a).zfill(D) if a == b else None),
        digits_lo=str(a).zfill(D), digits_hi=str(b).zfill(D),
        audit_only=False,
    )
    if verbose:
        w = lam_hi - lam_lo
        print("strict interval width ~ 2^-%d ≈ 10^-%.1f"
              % (S - w.bit_length(), (S - w.bit_length()) * math.log10(2)))
        print("discretisation bound B ≈ 10^%d, tails ≈ 10^%d / 10^%d"
              % (log10_arb(pl["Bdisc"]), log10_arb(pl["tailR"]),
                 log10_arb(pl["tailL"])))
        if res["proven"]:
            print("ALL %d DIGITS PROVEN (floor(lo·10^D) == floor(hi·10^D))" % D)
        else:
            print("DIGITS NOT PROVEN: lower and upper bounds differ — increase GUARD")
    return res


def _common_prefix_len(a, b):
    """Length of the common prefix of two equal-length digit strings.

    If digits_lo and digits_hi share L leading characters, then the first L
    digits of λ are proved, because floor(10^L lam_lo) == floor(10^L lam_hi).
    """
    i, n = 0, min(len(a), len(b))
    while i < n and a[i] == b[i]:
        i += 1
    return i



# ---------------------------------------------------------------------------
# v32: bit-burst calibration and stored tuning
# ---------------------------------------------------------------------------

def _tuning_path(ckpt):
    return os.path.join(ckpt, "tuning_v%s.json" % VERSION)


def _tune_num(x):
    return "inf" if x is None or x >= 1e300 else float(x)


def _tune_val(x):
    return math.inf if x == "inf" else float(x)


def _load_tuning(ckpt, pl):
    """Stored engine thresholds for exactly this plan and source, or None."""
    if not ckpt:
        return None
    path = _tuning_path(ckpt)
    try:
        with open(path, encoding="utf-8") as f:
            t = json.load(f)
    except (OSError, ValueError):
        return None
    if (t.get("D") != pl["D"] or t.get("G") != pl["G"]
            or t.get("h") != repr(pl["h"])
            or int(t.get("cf_block", CF_BLOCK)) != int(pl.get("cf_block", CF_BLOCK))
            or t.get("source_sha256") != _source_sha256()):
        print("  ignoring stored tuning %s (different plan or source)" % path)
        return None
    return t


def _save_tuning(ckpt, pl, bb_min_u, cf_min_u):
    if not ckpt:
        return
    os.makedirs(ckpt, exist_ok=True)
    t = {"D": pl["D"], "G": pl["G"], "h": repr(pl["h"]),
         "program_version": VERSION,
         "cf_block": int(pl.get("cf_block", CF_BLOCK)),
         "source_sha256": _source_sha256(),
         "bb_min_u": _tune_num(bb_min_u), "cf_min_u": _tune_num(cf_min_u)}
    _write_text_lf(_tuning_path(ckpt), json.dumps(t, sort_keys=True, indent=2) + "\n")


def autotune_bb(pl, log=print, amortise=100):
    """Smallest u above which bit-burst beats arb.ei on this machine.

    One node per candidate u is computed three ways: with arb.ei, with
    bit-burst (cold: pays for the shared anchor E1(s_0)), and with bit-burst
    for the neighbouring node (warm: anchor cached).  The cold surcharge is
    divided by `amortise` (= nodes per chunk sharing an anchor).  The two
    balls must overlap; a disjoint pair disables the method.  Returns
    math.inf when it never wins by at least 15 %.
    """
    L_eps = pl["Ebits"] * LN2
    ceiling = min((pl["N"] + 8) * 10.0 / 2.0, 0.30 * L_eps)
    # Include small-u probes: bit-burst can beat arb.ei earlier than 300 on
    # some machines, while u <= SMALL_U_SERIES uses the plain series anyway.
    cands = [uu for uu in (10, 30, 50, 100, 200, 300, 1000, 3000, 10000, 30000, 60000)
             if uu <= ceiling]
    if not cands:
        log("  bit-burst: plan too small (no candidate u <= %.0f); off" % ceiling)
        return math.inf
    plain = dict(pl, cf_min_u=math.inf, bb_min_u=math.inf, bb_sentinel=0)
    burst = dict(pl, cf_min_u=math.inf, bb_min_u=0.0, bb_sentinel=0)
    rows = []
    for uu in cands:
        k = int(round(solve_t(math.log(uu), 0.0, 40.0) / pl["h"]))
        if k + 1 >= pl["K_R"]:
            continue
        if _ANCHORS:
            _CACHE_STATS["anchor_evictions"] += len(_ANCHORS)
            _ANCHORS.clear()
        t0 = time.time()
        g_ei = node_ball(k, plain, force="series")
        t_ei = time.time() - t0
        t0 = time.time()
        g_cold = node_ball(k, burst, force="series")
        t_cold = time.time() - t0
        t0 = time.time()
        g_warm = node_ball(k + 1, burst, force="series")
        t_warm = time.time() - t0
        if not _balls_overlap(g_ei, g_cold):
            log("  bit-burst: node k=%d (u~%d) DISAGREES with arb.ei; method "
                "disabled" % (k, uu))
            return math.inf
        eff = t_warm + max(0.0, t_cold - t_warm) / float(amortise)
        rows.append((uu, t_ei, eff))
        log("  bit-burst probe u~%6d: arb.ei %.2fs | bit-burst %.2fs "
            "(cold %.2fs, warm %.2fs)" % (uu, t_ei, eff, t_cold, t_warm))
    thr = math.inf
    for i in range(len(rows)):
        if all(r[2] <= 0.85 * r[1] for r in rows[i:]):
            thr = float(rows[i][0])
            break
    if thr == math.inf:
        log("  bit-burst: no clear win in the tested range; off")
    else:
        log("  bit-burst: faster from u >= %.0f" % thr)
    return thr


def run_certificate(D, G=30, jobs=0, chunk=0, ckpt=None, out=None,
                    max_hours=0.0, cf_min_u=None, trust_checkpoint=False,
                    autotune=False, certify_mode="strict",
                    precision_ladder=False,
                    ladder_max_relax_bits=LADDER_MAX_RELAX_BITS,
                    rs_m=RS_M, cf_block=CF_BLOCK, bb_min_u=None,
                    bb_sentinel=BB_SENTINEL_DEFAULT):
    """Run the certificate pipeline.

    bb_min_u: None = automatic (calibrate on this machine when D >=
    BB_AUTO_MIN_D, reuse the stored tuning of the checkpoint directory when
    there is one); math.inf = bit-burst off; a number = use bit-burst for the
    series-route nodes with u >= that value.

    certify_mode:
      "strict" (default) - every chunk is recomputed in Arb; a certificate
          may be issued.  trust_checkpoint=True is refused.
      "audit" - checkpoint chunks are accepted without recomputation; the
          result is informational and CERTIFICATE: NONE is reported.
    """
    if certify_mode not in CERTIFY_MODES:
        raise ValueError("certify_mode must be one of %s" % (CERTIFY_MODES,))
    audit = certify_mode == "audit"
    if audit and not trust_checkpoint:
        raise ValueError("certify_mode='audit' requires trust_checkpoint=True")
    t0 = time.time()
    try:
        ncpu = len(os.sched_getaffinity(0))
    except AttributeError:
        ncpu = os.cpu_count() or 1
    jobs = jobs if jobs > 0 else (min(ncpu, 4)
                                  if os.path.isdir("/kaggle/working") else ncpu)
    base = "/kaggle/working" if os.path.isdir("/kaggle/working") else "."
    if ckpt is None:
        ckpt = os.path.join(base, "gd_rigorous_ckpt_%d" % D)

    if audit:
        print("=" * 70)
        print("CERTIFY MODE: AUDIT (trust_checkpoint=True)")
        print("Checkpoints are NOT recomputed; the result will NOT be")
        print("treated as a proof, and no certificate file will be written.")
        print("Pass --no-resume (the default) for a rigorous run.")
        print("=" * 70)

    pl = make_plan(D, G)
    if int(cf_block) < 1:
        raise ValueError("cf_block must be >= 1")
    pl["cf_block"] = int(cf_block)
    print("D=%d  GUARD=%d  nodes=%d  h=%.6e  K_L=%d K_R=%d  processes=%d"
          % (D, G, pl["nodes"], pl["h"], pl["K_L"], pl["K_R"], jobs))
    print("  M ≈ 10^%d,  B_disc ≈ 10^%d"
          % (log10_arb(pl["M"]), log10_arb(pl["Bdisc"])))

    tune = _load_tuning(ckpt, pl)
    if bb_min_u is None:
        if tune is not None and "bb_min_u" in tune:
            bb_min_u = _tune_val(tune["bb_min_u"])
            print("  bit-burst threshold from stored tuning: %s"
                  % ("off" if bb_min_u == math.inf else "u >= %.0f" % bb_min_u))
        elif D >= BB_AUTO_MIN_D:
            print("  bit-burst: calibrating against arb.ei on this machine ...")
            pl["cf_min_u"] = math.inf
            bb_min_u = autotune_bb(pl)
        else:
            bb_min_u = math.inf
    pl["bb_min_u"] = float(bb_min_u)
    bb_on = bb_min_u < math.inf
    pl["bb_sentinel"] = int(bb_sentinel) if bb_on else 0
    if bb_on:
        print("  bit-burst engine: u >= %.6g (sentinel every %s nodes)"
              % (bb_min_u, pl["bb_sentinel"] or "-"))
    else:
        print("  bit-burst engine: off")

    if cf_min_u is None and tune is not None and "cf_min_u" in tune \
            and tune.get("bb_min_u") == _tune_num(bb_min_u):
        cf_min_u = _tune_val(tune["cf_min_u"])
        print("  cf_min_u from stored tuning: %.0f" % cf_min_u)
    if cf_min_u is None:
        if autotune:
            print("  autotune: benchmarking cf_min_u (this may take minutes)...")
            measured = autotune_cf_min_u(pl)
            if measured is not None:
                cf_min_u = measured
                print("  autotune measured cf_min_u = %.0f" % cf_min_u)
            else:
                cf_min_u = _heuristic_cf_min_u(D, G)
                print("  autotune found no speedup; using heuristic "
                      "cf_min_u = %.0f" % cf_min_u)
        else:
            cf_min_u = _heuristic_cf_min_u(D, G)
            if bb_on:
                # bit-burst costs about the same for every u, so CF only wins
                # once its own cost has dropped below that: measured at
                # D = 105000, cf 1.2 s at u = 100000 = 0.41 L, 8.4 s at 0.33 L.
                cf_min_u = max(cf_min_u, 0.45 * pl["Ebits"] * LN2)
            print("  using heuristic cf_min_u = %.0f "
                  "(pass --cf-min-u for a measured value, or --autotune to benchmark)"
                  % cf_min_u)
    pl["cf_min_u"] = float(cf_min_u)
    _save_tuning(ckpt, pl, bb_min_u, cf_min_u)
    print("  continued-fraction threshold: u >= %s, cf_block=%d"
          % ("∞ (series only)" if cf_min_u > 1e17 else "%.0f" % cf_min_u,
             int(pl.get("cf_block", CF_BLOCK))))

    if chunk <= 0:
        # Cap the automatic chunk at 100 nodes: the last chunk of a run is
        # a serial tail.  Measured at D = 2000: ~1.6% idle time at 200
        # nodes, ~0.1% at 100; checkpoint writes are ~40 kB per chunk, so
        # the extra files cost nothing.
        chunk = max(25, min(100, pl["nodes"] // (max(1, jobs) * 24)))
    deadline = time.time() + max_hours * 3600.0 if max_hours > 0 else None
    if deadline:
        print("  soft deadline: %.1f hours (running tasks may exceed it; "
              "use `timeout` for a hard stop)" % max_hours)
    chunks = compute_chunks(pl, jobs, chunk, ckpt, deadline,
                            trust_checkpoint=trust_checkpoint,
                            precision_ladder=precision_ladder,
                            ladder_max_relax_bits=ladder_max_relax_bits,
                            rs_m=rs_m)
    if chunks is None:
        print("STOPPED by max_hours: checkpoints in", ckpt,
              "- re-run the cell to continue")
        return None

    res = certify(pl, chunks, require_fresh=not audit)
    k = min(D, len(KNOWN))

    if audit:
        # Informational only: the chunks were not recomputed, so neither the
        # digits nor their comparison with OEIS carries any weight here.
        ok_known = res["digits_lo"][:k] == KNOWN[:k]
        print("OEIS A084945 cross-check (first %d digits, informational "
              "only - input NOT verified): %s"
              % (k, "OK" if ok_known else "MISMATCH"))
        res["proven"] = False
        res["audit_only"] = True
        res["certificate"] = "NONE"
        print("CERTIFICATE: NONE (AUDIT ONLY)")
        print("AUDIT ONLY: results were not verified; no certificate issued.")
        return res

    # Order matters: prove the digits BEFORE comparing them with OEIS.  While
    # floor(10^D lam_lo) != floor(10^D lam_hi), digits_lo is only a lower
    # bound on the true digit string, so it may legitimately differ from
    # KNOWN whenever the interval straddles a decimal boundary.  Calling that
    # "INVALID" would be a false alarm about a sound run that merely proves
    # fewer than D digits.
    if not res["proven"]:
        fixed = _common_prefix_len(res["digits_lo"], res["digits_hi"])
        raise ArithmeticError(
            "requested %d digits were not proven: the interval pins down "
            "only %d leading digit(s) - increase GUARD (or lower --digits)"
            % (D, fixed))

    ok_known = res["digits_lo"][:k] == KNOWN[:k]
    print("independent cross-check with OEIS A084945 (first %d digits): %s"
          % (k, "OK" if ok_known else "MISMATCH"))
    if not ok_known:
        raise ArithmeticError(
            "known-digit cross-check with OEIS A084945 failed; "
            "the computation is INVALID — do not use this result")

    path = out if out is not None else \
        os.path.join(base, "golomb_dickman_%d_certified.txt" % D)
    with _open_text_lf(path) as f:
        f.write("# Golomb-Dickman constant, %d decimals, CERTIFIED by "
                "interval arithmetic (trapezoid rule + Arb balls)\n" % D)
        f.write("# S=%d lam_lo=%d\n# lam_hi=%d\n"
                % (res["S"], res["lam_lo"], res["lam_hi"]))
        f.write("0." + res["digits"] + "\n")
    res["certificate"] = path
    _write_text_lf(path + ".tuning.json", json.dumps(
        {"bb_min_u": _tune_num(bb_min_u), "cf_min_u": _tune_num(cf_min_u),
         "rs_m": int(rs_m), "cf_block": int(cf_block),
         "D": D, "G": G, "program_version": VERSION},
        sort_keys=True, indent=2) + "\n")
    print("wrote", path, "| wall %.0f s" % (time.time() - t0))
    return res


# ---------------------------------------------------------------------------
# Level B: replay the published certificate from the plan alone
# ---------------------------------------------------------------------------

def parse_certificate(path):
    """Read and strictly validate a certificate (lean/OPEN_ITEMS.md item 7).

    Delegates to ``verification/certificate.py`` so the main program and
    ``verification/verify_certificate.py`` share one parser.  Beyond the
    structural format, it requires

      0 < lam_lo < lam_hi,
      a = floor(10^D * lam_lo / 2^S) == b = floor(10^D * lam_hi / 2^S),
      digits == str(a).zfill(D),
      (lam_hi - lam_lo) * 10^D < 2^S.

    A structurally valid but mathematically inconsistent certificate raises
    ArithmeticError instead of being accepted.
    """
    module = _load_certificate_module()
    try:
        return module.strict_parse_certificate(path)
    except module.CheckError as exc:
        raise ArithmeticError(str(exc))


def replay_certificate(cert_path, jobs=0, chunk=200, G=30,
                       precision_ladder=False, require_containment=False,
                       rs_m=RS_M, cf_block=None, log=print, bb_min_u=None,
                       cf_min_u=None):
    """Recompute every chunk from the plan and compare with a certificate.

    No checkpoint directory is read: the comparison is between the published
    interval and an interval assembled from a fresh Arb run.  This is the
    Level B test; it establishes that the published numbers are reproducible
    from the source and the plan without trusting saved metadata.

    Containment is computed in both directions and always reported.  A replay
    with a different ladder/G may legitimately produce a wider interval, so
    published⊇replay is informational unless require_containment=True.
    """
    cert = parse_certificate(cert_path)
    D, S = cert["D"], cert["S"]
    pl = make_plan(D, G)
    if pl["S"] != S:
        raise ArithmeticError(
            "certificate S=%d but make_plan(D=%d, G=%d) gives S=%d; "
            "use the --guard value that produced the certificate"
            % (S, D, G, pl["S"]))
    side = {}
    try:                                     # thresholds recorded by certify
        with open(cert_path + ".tuning.json", encoding="utf-8") as f:
            side = json.load(f)
    except (OSError, ValueError):
        pass
    if bb_min_u is None:
        bb_min_u = _tune_val(side.get("bb_min_u", "inf"))
    if cf_min_u is None and "cf_min_u" in side:
        cf_min_u = _tune_val(side["cf_min_u"])
    if cf_block is None:
        cf_block = int(side.get("cf_block", CF_BLOCK))
    pl["cf_block"] = int(cf_block)
    pl["bb_min_u"] = float(bb_min_u)
    pl["bb_sentinel"] = BB_SENTINEL_DEFAULT if bb_min_u < math.inf else 0
    if cf_min_u is None:
        cf_min_u = _heuristic_cf_min_u(D, G)
        if bb_min_u < math.inf:
            cf_min_u = max(cf_min_u, 0.45 * pl["Ebits"] * LN2)
    pl["cf_min_u"] = float(cf_min_u)
    log("  replay engines: bb_min_u=%s cf_min_u=%s cf_block=%d"
        % ("off" if bb_min_u == math.inf else "%.0f" % bb_min_u,
           "%.0f" % cf_min_u, int(pl.get("cf_block", CF_BLOCK))))
    log("Level B replay: D=%d S=%d nodes=%d chunk=%d jobs=%s"
        % (D, S, pl["nodes"], chunk, jobs or "auto"))
    chunks = compute_chunks(pl, jobs, chunk, None,
                            precision_ladder=precision_ladder, rs_m=rs_m)
    if chunks is None:
        raise ArithmeticError("replay interrupted")
    res = certify(pl, chunks, verbose=False)

    scale = 10 ** D
    two_s = 1 << S

    def agree_to_D(a, b):
        return abs(a - b) * scale < two_s

    checks = {
        "digits_equal": res["digits"] == cert["digits"],
        "lo_agrees_to_D": agree_to_D(res["lam_lo"], cert["lam_lo"]),
        "hi_agrees_to_D": agree_to_D(res["lam_hi"], cert["lam_hi"]),
        "intervals_overlap": (res["lam_lo"] < cert["lam_hi"]
                              and cert["lam_lo"] < res["lam_hi"]),
        "replay_proves_digits": bool(res["proven"]),
        "published_contains_replay": (
            cert["lam_lo"] <= res["lam_lo"]
            and res["lam_hi"] <= cert["lam_hi"]),
        "replay_contains_published": (
            res["lam_lo"] <= cert["lam_lo"]
            and cert["lam_hi"] <= res["lam_hi"]),
    }
    required = [k for k in checks if k != "published_contains_replay"]
    if require_containment:
        required.append("published_contains_replay")
    failed = [k for k in required if not checks[k]]
    w_new = res["lam_hi"] - res["lam_lo"]
    w_pub = cert["lam_hi"] - cert["lam_lo"]
    report = {
        "digits": D, "S": S, "chunk": chunk, "nodes": pl["nodes"],
        "chunks": len(chunks), "checks": checks, "required": required,
        "containment_required": bool(require_containment),
        "width_new_bits": w_new.bit_length(),
        "width_published_bits": w_pub.bit_length(),
        "lam_lo_new": res["lam_lo"], "lam_hi_new": res["lam_hi"],
        "lam_lo_published": cert["lam_lo"],
        "lam_hi_published": cert["lam_hi"],
        "verdict": "PASS" if not failed else "FAIL",
        "failed": failed,
    }
    if not checks["published_contains_replay"] and not require_containment:
        report["note"] = (
            "published_contains_replay did not hold; informational only "
            "(different ladder/G may give a wider replay interval)")
    log("  replay width ~2^-%d, published width ~2^-%d"
        % (S - w_new.bit_length(), S - w_pub.bit_length()))
    log("  comparisons: %s"
        % ", ".join("%s=%s" % (k, "OK" if v else "FAIL")
                    for k, v in checks.items()))
    if "note" in report:
        log("  note: %s" % report["note"])
    log("Level B verdict: %s" % report["verdict"])
    if failed:
        raise ArithmeticError("Level B replay failed: %s" % ", ".join(failed))
    return report


# ============================================================================
# §9. Independent cross-checks
# ============================================================================

def _arb_endpoint_to_mpf(x):
    """Convert a zero-radius Arb endpoint to mpmath.mpf exactly.

    Uses man_exp() to get (mantissa: int, exponent: int) with
    x = mantissa · 2^exponent.  The mantissa is converted to mpf via its
    decimal string form so that mpmath never touches its iv fallback.
    """
    if not x.is_finite():
        raise ArithmeticError("_arb_endpoint_to_mpf: non-finite arb")
    man, exp = x.man_exp()
    man_str = str(int(man))
    mp_man = mpmath.mpf(man_str)
    return mp_man * mpmath.power(mpmath.mpf(2), int(exp))


def _mpmath_G(t):
    """Recompute G(t) with mpmath at high precision (non-interval)."""
    u = mpmath.e ** (t - mpmath.e ** (-t))
    E1 = mpmath.e1(u)
    return mpmath.e ** (-u - E1) * u * (1 + mpmath.e ** (-t))


def _exact_t(k, pl):
    """Return t = k·h as an exact Fraction."""
    return Fraction(*pl["h"].as_integer_ratio()) * k


def _mpf_of_fraction(frac):
    """Convert a Fraction to mpmath.mpf without triggering iv fallback."""
    return (mpmath.mpf(str(int(frac.numerator)))
            / mpmath.mpf(str(int(frac.denominator))))


def _ball_contains_mp(ball, mp_val, tol):
    """Core of _relative_contains; runs at the caller's mpmath precision."""
    if ball is None or mp_val is None:
        return False
    if not ball.is_finite():
        return False
    try:
        lo = _arb_endpoint_to_mpf(ball.lower())
        hi = _arb_endpoint_to_mpf(ball.upper())
    except Exception:
        return False
    if mp_val == 0:
        return lo <= tol and hi >= -tol
    scale = abs(mp_val)
    return lo - tol * scale <= mp_val <= hi + tol * scale


def _relative_contains(ball, mp_val, rel_tol=None, dps=None):
    """Check that mp_val lies in the Arb ball up to the reference precision.

    The tolerance is derived from the precision of the reference value:
    rel_tol = 10^-(dps-10) (ten guard digits).  The old fixed 1e-40 floor
    is gone: it let a comparison "pass" after checking about 40 digits
    even when the certificate claims thousands, and whenever the Arb ball
    was tighter than 1e-40 it was the only bound on the check.

    The ball's own radius is deliberately NOT added to the slack: the
    endpoints are converted exactly (man_exp), so a reference point that
    lies outside the ball by more than the reference error is a genuine
    mismatch, not something to be absorbed by the radius.

    rel_tol may be passed explicitly.  dps=None without rel_tol keeps the
    legacy 1e-40 (no caller in this file relies on it).

    Converting the endpoints needs dps digits of mpmath precision, so
    when dps is given the conversion and the comparison run inside
    _mpmath_prec(dps); the caller does not have to hold the context.
    """
    if rel_tol is None:
        digits = 40 if dps is None else max(0, int(dps) - 10)
        tol = mpmath.mpf(10) ** (-digits)
    else:
        tol = mpmath.mpf(rel_tol)
        if not (tol >= 0):
            raise ArithmeticError("_relative_contains: negative rel_tol")
    if dps is None:
        return _ball_contains_mp(ball, mp_val, tol)
    with _mpmath_prec(max(int(dps), 15)):
        return _ball_contains_mp(ball, mp_val, tol)


def _digits_verified_at(ball, mp_val, cap, tol_digits):
    """Core of _digits_verified; runs at the caller's mpmath precision."""
    try:
        lo = _arb_endpoint_to_mpf(ball.lower())
        hi = _arb_endpoint_to_mpf(ball.upper())
        rad = _arb_endpoint_to_mpf(ball.rad().upper())
    except Exception:
        return None
    tol = mpmath.mpf(10) ** (-tol_digits)
    if mp_val == 0:
        if not (lo <= tol and hi >= -tol):
            return None
        res = max(abs(lo), abs(hi))
        return cap if res == 0 else min(cap, float(-mpmath.log10(res)))
    scale = abs(mp_val)
    if not (lo - tol * scale <= mp_val <= hi + tol * scale):
        return None
    gap = max(lo - mp_val, mp_val - hi, mpmath.mpf(0))
    res = max(gap, rad)
    if res == 0:
        return cap
    return min(cap, float(-mpmath.log10(res / scale)))


def _digits_verified(ball, mp_val, dps=None):
    """Decimal digits the comparison actually covers (None on mismatch).

    Effective digits = min(dps - 10, digits pinned by the ball), where the
    second term is -log10(max(distance from mp_val to the ball, ball
    radius) / |mp_val|).  A 2000-digit ball compared against a 100-digit
    mpmath reference therefore reports about 90 digits: the reference
    cannot confirm more, and the report says so instead of implying that
    every requested digit was independently verified.
    """
    if ball is None or mp_val is None or not ball.is_finite():
        return None
    cap = float("inf") if dps is None else float(max(0, int(dps) - 10))
    tol_digits = 40 if dps is None else max(0, int(dps) - 10)
    if dps is None:
        return _digits_verified_at(ball, mp_val, cap, tol_digits)
    with _mpmath_prec(max(int(dps), 15)):
        return _digits_verified_at(ball, mp_val, cap, tol_digits)


@contextmanager
def _mpmath_prec(dps, iv_dps=None):
    """Temporarily set global mpmath (and optionally mpmath.iv) precision."""
    old_dps = mpmath.mp.dps
    old_iv_dps = None
    if iv_dps is not None:
        try:
            from mpmath import iv
            old_iv_dps = getattr(iv, "dps", None)
            iv.dps = iv_dps
        except Exception:
            old_iv_dps = None
    mpmath.mp.dps = dps
    try:
        yield
    finally:
        mpmath.mp.dps = old_dps
        if old_iv_dps is not None:
            try:
                from mpmath import iv
                iv.dps = old_iv_dps
            except Exception:
                pass


def mpmath_crosscheck_node(k, pl, dps=100):
    """Compare the Arb ball for node k with an mpmath value."""
    if mpmath is None:
        raise ArithmeticError("mpmath is required for mpmath_crosscheck_node")
    with _mpmath_prec(dps):
        ball = node_ball(k, pl)
        t = _mpf_of_fraction(_exact_t(k, pl))
        mp_val = _mpmath_G(t)
        within = _relative_contains(ball, mp_val, dps=dps)
        return ball, mp_val, within


def _mpmath_iv_check_native(k, pl, dps=100):
    """Native mpmath.iv check.  May raise AttributeError on some mpmath
    versions (see _mpmath_two_precision_consistency for the fallback)."""
    with _mpmath_prec(dps, iv_dps=dps):
        from mpmath import iv
        ball = node_ball(k, pl)
        t_exact = _exact_t(k, pl)
        t_iv = iv.mpf(str(int(t_exact.numerator))) / iv.mpf(str(int(t_exact.denominator)))
        u = iv.exp(t_iv - iv.exp(-t_iv))
        E1 = iv.e1(u)
        G = iv.exp(-u - E1) * u * (1 + iv.exp(-t_iv))
        lo_str = str(ball.lower())
        hi_str = str(ball.upper())
        for s in (lo_str, hi_str):
            if "[" in s or "+/-" in s:
                raise AttributeError("unexpected bracketed ball format: %r" % s)
        arb_lo = mpmath.mpf(lo_str)
        arb_hi = mpmath.mpf(hi_str)
        iv_lo = mpmath.mpf(str(G.a))
        iv_hi = mpmath.mpf(str(G.b))
        overlaps = not (arb_hi < iv_lo or iv_hi < arb_lo)
        return ball, (iv_lo, iv_hi), overlaps


def _mpmath_two_precision_consistency(k, pl, dps=100):
    """Fallback when mpmath.iv is broken (mpmath >= 1.4.1 bug).

    THIS IS A CONSISTENCY CHECK, NOT AN INTERVAL ENCLOSURE.

    Compute G(t) at dps and dps+50, build the synthetic interval
    [v_hi - delta, v_hi + delta] with delta = |v_hi|*10^-(dps-10), and
    check that it overlaps the Arb ball and that the two mpmath values
    agree to delta.

    delta is NOT proved to contain the true value: two floating-point
    evaluations can share an error, and nothing in this function bounds
    the truncation/rounding error of mpmath's e1.  A pass therefore shows
    only that mpmath and Arb agree to roughly dps-10 digits.  That is
    enough to catch gross disagreements and mpmath regressions; it does
    not independently verify the Arb ball.  The enclosure remains the
    primary Arb computation.
    """
    with _mpmath_prec(dps):
        v_lo = _mpmath_G(_mpf_of_fraction(_exact_t(k, pl)))
    with _mpmath_prec(dps + 50):
        v_hi = _mpmath_G(_mpf_of_fraction(_exact_t(k, pl)))
        rel_err = mpmath.mpf(10) ** (-(dps - 10))
        if v_hi == 0:
            delta = mpmath.mpf(10) ** (-(dps + 40))
            consistent = (v_lo == 0)
        else:
            delta = abs(v_hi) * rel_err
            consistent = abs(v_lo - v_hi) <= delta
        synth_lo = v_hi - delta
        synth_hi = v_hi + delta
    ball = node_ball(k, pl)
    try:
        with _mpmath_prec(dps):
            arb_lo = _arb_endpoint_to_mpf(ball.lower())
            arb_hi = _arb_endpoint_to_mpf(ball.upper())
            overlaps = not (arb_hi < synth_lo or synth_hi < arb_lo)
    except Exception as e:
        raise ArithmeticError(
            "_mpmath_two_precision_consistency: failed to extract arb "
            "endpoints: %s" % e)
    return ball, (synth_lo, synth_hi), overlaps and consistent


def mpmath_iv_crosscheck_node(k, pl, dps=100):
    """Second cross-check.

    Tries native mpmath.iv; when the iv context is broken (mpmath >= 1.4.1
    has a known bug) it degrades to the two-precision consistency check.
    The return value is (ball, endpoints, overlaps, mode) where mode is
    "mpmath.iv" or "mpmath@2dps(consistency)".

    Only "mpmath.iv" is an interval computation.  The fallback mode is a
    consistency check (see _mpmath_two_precision_consistency) and
    crosscheck_report prints a caveat whenever it is used.
    """
    if mpmath is None:
        raise ArithmeticError("mpmath is required for mpmath_iv_crosscheck_node")
    try:
        ball, endpoints, overlaps = _mpmath_iv_check_native(k, pl, dps)
        return ball, endpoints, overlaps, "mpmath.iv"
    except (AttributeError, TypeError) as e:
        if "nint_distance" in str(e) or "MPIntervalContext" in str(e):
            ball, endpoints, overlaps = _mpmath_two_precision_consistency(
                k, pl, dps)
            return ball, endpoints, overlaps, "mpmath@2dps(consistency)"
        raise


def cf_numerical_crosscheck():
    """Verify cf_f_hull against mpmath.e1 on a grid of 5 u values."""
    if mpmath is None:
        raise ArithmeticError("mpmath is required for cf_numerical_crosscheck")
    old_dps = mpmath.mp.dps
    old_prec = ctx.prec
    try:
        mpmath.mp.dps = 80
        print("CF numerical cross-check vs mpmath.e1...")
        print("-" * 70)
        ok = 0
        total = 0
        failures = []
        for uf in (10.0, 100.0, 1000.0, 10000.0, 100000.0):
            u = arb(uf)
            ctx.prec = 500
            try:
                ball = cf_f_hull(u, gap_bits=100, nmax=200000)
            except _Escalate:
                failures.append("u=%g: cf did not converge" % uf)
                continue
            total += 1
            mp_val = mpmath.e ** mpmath.mpf(str(uf)) * mpmath.e1(mpmath.mpf(str(uf)))
            if not (mp_val > 0):
                failures.append("u=%g: mpmath gave non-positive value" % uf)
                print("  u=%8g  mpmath=%.15g (NON-POSITIVE)  SKIP"
                      % (uf, float(mp_val)))
                continue
            within = _relative_contains(ball, mp_val, dps=80)
            dig = _digits_verified(ball, mp_val, dps=80)
            if within:
                ok += 1
            else:
                failures.append("u=%g mismatch" % uf)
            print("  u=%8g  mpmath=%.15g  arb_lo=%.15g  arb_hi=%.15g  "
                  "rad=%.3g  digits~%s  %s"
                  % (uf, float(mp_val), float(ball.lower()), float(ball.upper()),
                     float(ball.rad()), "-" if dig is None else "%d" % int(dig),
                     "OK" if within else "MISMATCH"))
        print("-" * 70)
        print("CF numerical crosscheck: %d/%d OK" % (ok, total))
        if total != 5:
            raise ArithmeticError(
                "CF numerical crosscheck: only %d/5 u values tested" % total)
        if failures:
            raise ArithmeticError("CF numerical crosscheck failed: "
                                  + "; ".join(failures))
        return True
    finally:
        mpmath.mp.dps = old_dps
        ctx.prec = old_prec


def forced_branch_crosscheck(D=2000):
    """Exercise the series, cf and asym branches, including the real one.

    The asym part is forced through the production entry point
    node_ball(k, pl, force="asym"), so asym_K(), the parity adjustment and
    _eval_asym() all run on genuine plan nodes.  Nodes are required to be
    reachable (asym_K() is not None, need_ln >= 0, method_of() == "asym");
    otherwise the test would be vacuous.  The synthetic u = 1e6 formula
    test is kept as a separate check of the expansion itself.
    """
    if mpmath is None:
        raise ArithmeticError("mpmath is required for forced_branch_crosscheck")
    old_dps = mpmath.mp.dps
    try:
        mpmath.mp.dps = 100
        pl = make_plan(D, G=30)
        print("Forced-branch cross-check (D=%d, series, cf, asym)..." % D)
        print("-" * 70)
        failures = []

        candidates = {"series": [], "cf": []}
        n1 = pl["K_R"] + 1
        for k in range(0, n1):
            xf, uf, lng = _est(k, pl)
            if not math.isfinite(uf):
                continue
            if 1.0 < uf < 100.0 and len(candidates["series"]) < 3:
                candidates["series"].append(k)
            elif 1000.0 < uf < 1e6 and len(candidates["cf"]) < 3:
                candidates["cf"].append(k)
            if all(len(v) >= 3 for v in candidates.values()):
                break

        for method, ks in candidates.items():
            if len(ks) < 3:
                raise ArithmeticError(
                    "forced-branch: only %d nodes found for %s (need 3); "
                    "D=%d may be too small — try D >= 500" % (len(ks), method, D))

        for method, ks in candidates.items():
            for k in ks:
                try:
                    ball = node_ball(k, pl, force=method)
                except Exception as e:
                    failures.append("%s k=%d: %s" % (method, k, e))
                    print("  k=%6d method=%-6s  ERROR: %s" % (k, method, e))
                    continue
                t = _mpf_of_fraction(_exact_t(k, pl))
                mp_val = _mpmath_G(t)
                within = _relative_contains(ball, mp_val, dps=100)
                dig = _digits_verified(ball, mp_val, dps=100)
                if not within:
                    failures.append("%s k=%d mismatch" % (method, k))
                print("  k=%6d method=%-6s  arb_lo=%.10g  arb_hi=%.10g  "
                      "rad=%.3g  digits~%s  %s"
                      % (k, method, float(ball.lower()), float(ball.upper()),
                         float(ball.rad()),
                         "-" if dig is None else "%d" % int(dig),
                         "OK" if within else "MISMATCH"))

        # ------------------------------------------------------------------
        # Real asymptotic branch: force the production sequence.
        # ------------------------------------------------------------------
        L_eps = pl["Ebits"] * LN2
        pool = []
        for k in range(0, n1):
            xf, uf, lng = _est(k, pl)
            if not math.isfinite(uf) or xf < 0:
                continue
            if L_eps + lng + 2.0 < 0:
                continue
            Ka = asym_K(xf, uf, lng, L_eps)
            if Ka is None:
                continue
            pool.append((Ka, k, uf))

        if not pool:
            failures.append("asym: no node with asym_K() != None and need_ln >= 0")
            print("  asym: NO SUCH NODE in the D=%d plan -- branch not covered" % D)
        else:
            pool.sort()                       # smallest K / smallest u first
            picks = [pool[0]]
            for item in pool:                 # first odd K: parity adjustment
                if item[0] % 2:
                    picks.append(item)
                    break
            dps = max(120, int(pl["Ebits"] * 0.30103) + 40)
            for Ka, k, uf in picks:
                xf, uf2, lng = _est(k, pl)
                if (asym_K(xf, uf2, lng, L_eps) is None
                        or method_of(k, pl) != "asym"):
                    failures.append("asym k=%d: route unreachable" % k)
                    print("  k=%6d method=asym    VACUOUS (route unreachable)"
                          % k)
                    continue
                try:
                    ball = node_ball(k, pl, force="asym")
                except Exception as e:
                    failures.append("asym k=%d: %s" % (k, e))
                    print("  k=%6d method=asym    ERROR: %s" % (k, e))
                    continue
                with _mpmath_prec(dps):
                    mp_val = _mpmath_G(_mpf_of_fraction(_exact_t(k, pl)))
                    within = _relative_contains(ball, mp_val, dps=dps)
                    dig = _digits_verified(ball, mp_val, dps=dps)
                if not within:
                    failures.append("asym k=%d mismatch" % k)
                print("  k=%6d method=asym    K=%-4d u=%-8.3g rad=%.3g  "
                      "digits~%s  %s"
                      % (k, Ka, uf, float(ball.rad()),
                         "-" if dig is None else "%d" % int(dig),
                         "OK" if within else "MISMATCH"))

        # Synthetic u = 1e6 test of the expansion formula itself.
        uf_large = 1e6
        u_arb = arb(uf_large)
        ctx.prec = 500
        K_a = 80
        if K_a % 2:
            K_a += 1
        ctx.prec = 300
        Ssum = arb(1)
        for j in range(K_a - 1, 0, -1):
            Ssum = 1 - Ssum * j / u_arb
        f_ = arb(1)
        for j in range(1, K_a + 1):
            f_ = f_ * j / u_arb
        rem = f_ / u_arb
        asym_val = Ssum / u_arb + arb(0, rem)
        mp_val = mpmath.e ** mpmath.mpf(str(uf_large)) \
            * mpmath.e1(mpmath.mpf(str(uf_large)))
        within = _relative_contains(asym_val, mp_val, dps=100)
        if not within:
            failures.append("asym synthetic mismatch")
            print("  u=%.0e  synthetic   arb_lo=%s  arb_hi=%s  MISMATCH"
                  % (uf_large, str(asym_val.lower()), str(asym_val.upper())))
            print("  mpmath ref = %s" % mpmath.nstr(mp_val, 25))
        else:
            print("  u=%.0e  synthetic   arb_lo=%.10g  arb_hi=%.10g  rad=%.3g  OK"
                  % (uf_large, float(asym_val.lower()), float(asym_val.upper()),
                     float(asym_val.rad())))

        print("-" * 70)
        if failures:
            raise ArithmeticError("forced-branch crosscheck failed: "
                                  + "; ".join(failures))
        return True
    finally:
        mpmath.mp.dps = old_dps


def _make_alt_plan(pl, step_factor=0.9):
    """Return a copy of pl with h scaled by step_factor."""
    pl2 = dict(pl)
    K = strip_constants()
    M, d, pi, gam = K["M"], K["d"], K["pi"], K["gam"]
    ten = arb(10)
    N = pl["N"]
    L = (2 * M).log() + (N + 6) * ten.log()
    Lint = arb_ceil_int(L)
    h2 = math.floor(step_factor * 0.97 * 2 * math.pi * 1.4 / Lint * 2 ** 40) / 2 ** 40
    pl2["h"] = h2
    hA = arb(h2)
    pl2["Bdisc"] = 2 * M / ((2 * pi * d / hA).exp() - 1)
    if not (pl2["Bdisc"] * ten ** (N + 6) < 1):
        raise ArithmeticError("alt-h plan: discretisation bound not reached")
    UR = int(math.ceil((N + 8) * LN10)) + 2
    tR = solve_t(math.log(UR), 0.0, 40.0)
    K_R = int(math.ceil(tR / h2)) + 1
    t = arb(K_R) * hA
    uR = (t - (-t).exp()).exp()
    if not (uR >= UR and uR >= 1):
        raise ArithmeticError("alt-h plan: right tail bound violated")
    pl2["K_R"] = K_R
    pl2["tailR"] = (-uR).exp()
    lnuL = 0.5 * (-(N + 8) * LN10 + LN2 - EULER_F) - 1.0
    tL = solve_t(lnuL, -600.0, 0.0)
    K_L = int(math.ceil(-tL / h2)) + 1
    t = -(arb(K_L) * hA)
    uL = (t - (-t).exp()).exp()
    pl2["K_L"] = K_L
    pl2["tailL"] = gam.exp() * uL * uL / 2
    pl2["nodes"] = K_L + K_R + 1
    return pl2


def _compute_full_lambda_interval(pl):
    """Compute a rigorous λ interval [λ_lo, λ_hi] in Arb for the given plan."""
    old_prec = ctx.prec
    try:
        get_EG(pl["EGbits"])
        ctx.prec = pl["Ebits"] + 256
        total = arb(0)
        for k in range(-pl["K_L"], pl["K_R"] + 1):
            total = total + node_ball(k, pl)
            ctx.prec = pl["Ebits"] + 256
        hn, hd = pl["h"].as_integer_ratio()
        hA = arb(hn) / arb(hd)
        lam_raw = total * hA
        lam_lo = lam_raw.lower() - pl["Bdisc"].upper()
        lam_hi = (lam_raw.upper() + pl["tailR"].upper()
                  + pl["tailL"].upper() + pl["Bdisc"].upper())
        return lam_lo, lam_hi
    finally:
        ctx.prec = old_prec


def alt_h_crosscheck(D=100):
    """Recompute the FULL λ integral with h and 0.9·h; must overlap."""
    print("Alt-h full-quadrature crosscheck (D=%d)..." % D)
    print("-" * 70)
    pl1 = make_plan(D, G=30)
    pl1["cf_min_u"] = 1e18
    pl2 = _make_alt_plan(pl1, step_factor=0.9)
    pl2["cf_min_u"] = 1e18
    print("  plan A: h=%.6e  nodes=%d  K_L=%d  K_R=%d"
          % (pl1["h"], pl1["nodes"], pl1["K_L"], pl1["K_R"]))
    print("  plan B: h=%.6e  nodes=%d  K_L=%d  K_R=%d"
          % (pl2["h"], pl2["nodes"], pl2["K_L"], pl2["K_R"]))

    lam_lo_a, lam_hi_a = _compute_full_lambda_interval(pl1)
    lam_lo_b, lam_hi_b = _compute_full_lambda_interval(pl2)

    print("  plan A λ interval: [%s, %s]" % (lam_lo_a, lam_hi_a))
    print("  plan B λ interval: [%s, %s]" % (lam_lo_b, lam_hi_b))
    overlaps = not (lam_hi_a < lam_lo_b or lam_hi_b < lam_lo_a)
    print("  overlap: %s" % overlaps)
    print("-" * 70)
    if not overlaps:
        raise ArithmeticError(
            "alt-h crosscheck: full-quadrature intervals do not overlap")
    return True


def precision_ladder_crosscheck(D=200):
    """Run the same node at two precisions and compare Arb intervals."""
    import random
    random.seed(24680)
    pl = make_plan(D, G=30)
    pl["cf_min_u"] = 1e18
    n0, n1 = -pl["K_L"], pl["K_R"] + 1
    ks = random.sample(range(n0, n1), min(5, n1 - n0))
    print("Precision-ladder crosscheck (Ebits vs Ebits+100)...")
    print("-" * 70)
    failures = []
    for k in ks:
        b1 = node_ball(k, pl)
        pl_hi = dict(pl)
        pl_hi["Ebits"] = pl["Ebits"] + 100
        b2 = node_ball(k, pl_hi)
        overlaps = not (b1.upper() < b2.lower() or b2.upper() < b1.lower())
        if not overlaps:
            failures.append("k=%d" % k)
        print("  k=%6d  low-prec=[%s, %s]" % (k, b1.lower(), b1.upper()))
        print("  k=%6d  high-prec=[%s, %s]  %s"
              % (k, b2.lower(), b2.upper(),
                 "OK" if overlaps else "MISMATCH"))
    print("-" * 70)
    if failures:
        raise ArithmeticError("precision-ladder crosscheck failed at "
                              + ", ".join(failures))
    print("Precision-ladder crosscheck: %d nodes overlap" % len(ks))
    return True


def crosscheck_report(D=200, num_nodes=10, seed=12345):
    """Node-level cross-checks.  Raises on any mismatch or if mpmath is
    unavailable.

    Every mpmath comparison reports the number of decimal digits it
    actually covers (see _digits_verified).  A 100-digit reference has
    dps-10 usable digits, so it validates about 90 digits per node no
    matter how tight the Arb ball is; the certificate is not independently
    confirmed beyond that, and the report says so.
    """
    if mpmath is None:
        raise ArithmeticError("mpmath is required for crosscheck_report")
    import random
    random.seed(seed)
    pl = make_plan(D, G=30)
    n0, n1 = -pl["K_L"], pl["K_R"] + 1
    ks = random.sample(range(n0, n1), min(num_nodes, n1 - n0))
    print("Running node-level cross-checks on %d nodes (D=%d)..." % (len(ks), D))
    print("-" * 70)

    ok_mp = 0
    ok_iv = 0
    total_mp = 0
    total_iv = 0
    iv_modes = {}
    digits_mp = []
    failures = []
    for k in ks:
        ball, mp_val, within = mpmath_crosscheck_node(k, pl)
        total_mp += 1
        dig = _digits_verified(ball, mp_val, dps=100)
        if dig is not None:
            digits_mp.append(dig)
        if within:
            ok_mp += 1
        else:
            failures.append("mpmath k=%d" % k)
        print("  node k=%6d  mpmath: %-8s rad=%.3g  digits~%s"
              % (k, "OK" if within else "MISMATCH", float(ball.rad()),
                 "-" if dig is None else "%d" % int(dig)))

        try:
            ball2, (iv_lo, iv_hi), overlaps, mode = mpmath_iv_crosscheck_node(k, pl)
        except Exception as e:
            print("  node k=%6d  interval-check: ERROR (%s)" % (k, e))
            failures.append("iv k=%d: %s" % (k, e))
            continue

        iv_modes[mode] = iv_modes.get(mode, 0) + 1
        total_iv += 1
        if overlaps:
            ok_iv += 1
        else:
            failures.append("%s k=%d" % (mode, k))
        print("  node k=%6d  %s: %s"
              % (k, mode, "OK" if overlaps else "MISMATCH"))

    print("-" * 70)
    print("mpmath (non-interval):  %d/%d OK" % (ok_mp, total_mp))
    if digits_mp:
        print("  effective digits compared per node: min %d, max %d"
              % (int(min(digits_mp)), int(max(digits_mp))))
    if total_iv:
        modes_str = ", ".join("%s: %d" % (m, n) for m, n in iv_modes.items())
        print("interval-style check:   %d/%d OK (%s)"
              % (ok_iv, total_iv, modes_str))
        fallback = sum(n for m, n in iv_modes.items() if "consistency" in m)
        if fallback:
            print("  NOTE: %d/%d interval-style checks used the two-precision"
                  % (fallback, total_iv))
            print("        mpmath consistency fallback.  That fallback is NOT an"
                  " interval")
            print("        enclosure and does not by itself prove containment;"
                  " see its")
            print("        docstring.  Only the primary Arb run is rigorous.")
    if failures:
        raise ArithmeticError("crosscheck_report failed: "
                              + "; ".join(failures))
    return True


def critical_path_audit(D=200):
    """Adversarial audit of the critical path from proof to certificate.

    Four checks, none of which trusts the code under test:

      1. to_fixed is verified against exact dyadic arithmetic (man_exp
         plus integer shifts), including negative values and balls with a
         non-zero radius.
      2. series_S is compared with series_S_naive at 150 extra bits and
         with the closed form S(u) = u - gamma - ln u - E1(u) evaluated by
         mpmath at a precision matched to the ball.  When the v31 engine
         "e1" is active, that closed form is also the production route, so
         it is checked directly against series_S and mpmath (check 2b).
      3. cf_f_hull is compared with mpmath.e1 at 120 dps (the ball radius
         here is about 1e-60, so the reference has ~60 digits of margin).
      4. the asymptotic branch is run through node_ball(force="asym") on
         reachable plan nodes, including one with odd K so that the parity
         adjustment is exercised, and compared with mpmath.

    Returns True; raises ArithmeticError on any mismatch.
    """
    if mpmath is None:
        raise ArithmeticError("mpmath is required for critical_path_audit")
    old_prec = ctx.prec
    failures = []
    print("Critical-path audit (D=%d): to_fixed, series_S, cf_f_hull, asym..."
          % D)
    print("-" * 70)
    try:
        pl = make_plan(D, G=30)
        S = pl["S"]

        # ------------------------------------------------------------------
        # 1. to_fixed: exact dyadic floor by shifts
        # ------------------------------------------------------------------
        def dyadic_floor(y, S):
            """floor(y * 2^S) for an exact dyadic y, by integer shifts."""
            man, exp = y.man_exp()
            e = int(exp) + S
            man = int(man)
            return man << e if e >= 0 else man >> (-e)

        ctx.prec = 300
        samples = [arb(0), arb(1), arb(-1), arb(7) / arb(3),
                   -arb(10) ** 20 / arb(3), arb(123456789) / arb(1000003),
                   arb("3.14159265358979323846264338327950288"),
                   arb(5) + arb(0, arb(2) ** -150),
                   -arb(2) ** -100 + arb(0, arb(2) ** -200)]
        # .lower() / .upper() depend on the working precision: they must be
        # read at the precision to_fixed itself uses, otherwise the test
        # compares against endpoints of a looser ball.
        ctx.prec = max(ctx.prec, S + 128)
        bad = 0
        for n, x in enumerate(samples):
            Lv, Hv = to_fixed(x, S)
            ok = (Lv == dyadic_floor(x.lower(), S)
                  and Hv == dyadic_floor(x.upper(), S) + 1)
            if not ok:
                bad += 1
                failures.append("to_fixed sample %d" % n)
        print("  to_fixed:  %d/%d samples match exact dyadic floor"
              % (len(samples) - bad, len(samples)))

        # ------------------------------------------------------------------
        # 2. series_S
        # ------------------------------------------------------------------
        for uf, thr_bits in ((0.4, 300), (1.2, 400), (30.0, 700),
                             (100.0, 700)):
            ctx.prec = thr_bits + 700
            u = arb(uf)
            xf = math.log(uf) + 1.0 / uf
            S1, r1 = series_S(u, uf, xf, thr_bits)
            ctx.prec = thr_bits + 700
            u = arb(uf)
            S2, r2 = series_S_naive(u, uf,
                                    arb(1) / arb(1 << (thr_bits + 150)))
            dps = int((thr_bits + 150) * 0.30103) + 60
            # series_S returns the sum without its tail bound; the node
            # enclosures are S + [0, rem], so the audit must add it too.
            b1 = S1 + arb(0, r1)
            b2 = S2 + arb(0, r2)
            with _mpmath_prec(dps):
                uu = mpmath.mpf(uf)      # exact binary value, as arb(uf)
                ref = uu - mpmath.euler - mpmath.log(uu) - mpmath.e1(uu)
                ok1 = _relative_contains(b1, ref, dps=dps)
                ok2 = _relative_contains(b2, ref, dps=dps)
                dig1 = _digits_verified(b1, ref, dps=dps)
                lo1 = _arb_endpoint_to_mpf(b1.lower())
                hi1 = _arb_endpoint_to_mpf(b1.upper())
                lo2 = _arb_endpoint_to_mpf(b2.lower())
                hi2 = _arb_endpoint_to_mpf(b2.upper())
                overlap = not (hi1 < lo2 or hi2 < lo1)
            if not (ok1 and ok2 and overlap):
                failures.append("series_S u=%g thr=%d" % (uf, thr_bits))
            print("  series_S:  u=%-6g thr=%-4d mpmath=%-5s naive@+150=%-5s "
                  "overlap=%-5s digits~%s"
                  % (uf, thr_bits, ok1, ok2, overlap,
                     "-" if dig1 is None else "%d" % int(dig1)))

        # ------------------------------------------------------------------
        # 2b. v31 series engine: S = u - gamma - ln u - E1(u)
        # ------------------------------------------------------------------
        if SERIES_ENGINE == "e1":
            for uf, thr_bits in ((0.4, 300), (1.2, 400), (30.0, 700),
                                 (100.0, 700), (2000.0, 900)):
                ctx.prec = thr_bits + 700
                u = arb(uf)
                b0 = _sum_via_e1(u, thr_bits)
                S1, r1 = series_S(u, uf, math.log(uf) + 1.0 / uf, thr_bits)
                b1 = S1 + arb(0, r1)
                dps = int((thr_bits + 150) * 0.30103) + 60
                with _mpmath_prec(dps):
                    uu = mpmath.mpf(uf)
                    ref = uu - mpmath.euler - mpmath.log(uu) - mpmath.e1(uu)
                    ok = _relative_contains(b0, ref, dps=dps)
                    ok1 = _relative_contains(b1, ref, dps=dps)
                    lo0 = _arb_endpoint_to_mpf(b0.lower())
                    hi0 = _arb_endpoint_to_mpf(b0.upper())
                    lo1 = _arb_endpoint_to_mpf(b1.lower())
                    hi1 = _arb_endpoint_to_mpf(b1.upper())
                    overlap = not (hi0 < lo1 or hi1 < lo0)
                if not (ok and ok1 and overlap):
                    failures.append("e1 u=%g thr=%d" % (uf, thr_bits))
                print("  e1 engine: u=%-6g thr=%-4d mpmath=%-5s "
                      "vs series=%-5s overlap=%-5s"
                      % (uf, thr_bits, ok, ok1, overlap))

        # ------------------------------------------------------------------
        # 3. cf_f_hull vs mpmath at 120 dps
        # ------------------------------------------------------------------
        for uf in (1.0, 10.0, 100.0, 1000.0):
            ctx.prec = 600
            ball = cf_f_hull(arb(uf), gap_bits=200, nmax=400000)
            with _mpmath_prec(120):
                mv = mpmath.e ** mpmath.mpf(uf) * mpmath.e1(mpmath.mpf(uf))
                ok = _relative_contains(ball, mv, dps=120)
                dig = _digits_verified(ball, mv, dps=120)
            if not ok:
                failures.append("cf_f_hull u=%g" % uf)
            print("  cf_f_hull: u=%-6g mpmath@120=%-5s rad=%.3g digits~%s"
                  % (uf, ok, float(ball.rad()),
                     "-" if dig is None else "%d" % int(dig)))

        # ------------------------------------------------------------------
        # 4. real asymptotic branch
        # ------------------------------------------------------------------
        L_eps = pl["Ebits"] * LN2
        pool = []
        for k in range(-pl["K_L"], pl["K_R"] + 1):
            xf, uf, lng = _est(k, pl)
            if not math.isfinite(uf) or xf < 0:
                continue
            if L_eps + lng + 2.0 < 0:
                continue
            Ka = asym_K(xf, uf, lng, L_eps)
            if Ka is None:
                continue
            pool.append((k, uf, Ka))
        if not pool:
            failures.append("asym branch unreachable at D=%d" % D)
            print("  asym:      NO REACHABLE NODE -- branch not covered")
        else:
            picks = [pool[len(pool) // 2]]
            odd = [t for t in pool if t[2] % 2]
            if odd and odd[0][0] != picks[0][0]:
                picks.append(odd[0])
            dps = max(120, int(pl["Ebits"] * 0.30103) + 40)
            for k, uf, Ka in picks:
                xf, uf2, lng = _est(k, pl)
                if (asym_K(xf, uf2, lng, L_eps) is None
                        or method_of(k, pl) != "asym"):
                    failures.append("asym k=%d: route unreachable" % k)
                    print("  asym:      k=%6d VACUOUS (route unreachable)" % k)
                    continue
                ball = node_ball(k, pl, force="asym")
                with _mpmath_prec(dps):
                    mv = _mpmath_G(_mpf_of_fraction(_exact_t(k, pl)))
                    ok = _relative_contains(ball, mv, dps=dps)
                    dig = _digits_verified(ball, mv, dps=dps)
                if not ok:
                    failures.append("asym k=%d" % k)
                print("  asym:      k=%6d K=%-4d u=%-8.3g mpmath=%-5s "
                      "rad=%.3g digits~%s"
                      % (k, Ka, uf, ok, float(ball.rad()),
                         "-" if dig is None else "%d" % int(dig)))

        print("-" * 70)
        if failures:
            raise ArithmeticError("critical-path audit failed: "
                                  + "; ".join(failures))
        print("Critical-path audit: all checks passed")
        return True
    finally:
        ctx.prec = old_prec


# ============================================================================
# §10. Exact rational tests (run at startup)
# ============================================================================

def lemma7_exact_recurrence_test():
    """Exact rational check of the S-fraction recurrence (Fraction only)."""
    for z in (Fraction(1, 3), Fraction(2, 1), Fraction(17, 5)):
        A2, A1 = Fraction(1), z
        B2, B1 = Fraction(0), Fraction(1)
        product_a = 1
        previous_delta = None
        x = 1 / z
        for n in range(1, 17):
            a = (n + 1) // 2
            b = Fraction(1) if n % 2 else z
            A2, A1 = A1, b * A1 + a * A2
            B2, B1 = B1, b * B1 + a * B2
            product_a *= a

            determinant = A1 * B2 - A2 * B1
            if determinant != ((-1) ** (n + 1)) * product_a:
                raise AssertionError("determinant identity failed for z=%s n=%d"
                                     % (z, n))

            tail = Fraction(1)
            for j in range(n, 0, -1):
                alpha = (j + 1) // 2
                tail = 1 + alpha * x / tail
            Cn = 1 / tail
            if B1 / A1 != Cn / z:
                raise AssertionError("S-fraction/β-fraction mismatch for z=%s n=%d"
                                     % (z, n))

            delta = B1 / A1 - B2 / A2
            if previous_delta is not None and not (delta * previous_delta < 0):
                raise AssertionError("alternation failed for z=%s n=%d" % (z, n))
            previous_delta = delta
    return "OK: 3 rational z values × 16 levels; exact identities hold"


def contraction_identity_test():
    """Exact rational check of the S→J contraction at sampled x values."""
    def alpha(n):
        return (n + 1) // 2

    def S_conv(n_levels, x):
        P_prev, P_cur = Fraction(0), Fraction(1)
        Q_prev, Q_cur = Fraction(1), Fraction(1)
        for m in range(1, n_levels + 1):
            a = alpha(m)
            P_prev, P_cur = P_cur, P_cur + a * x * P_prev
            Q_prev, Q_cur = Q_cur, Q_cur + a * x * Q_prev
        return P_cur / Q_cur

    def J_conv(n_levels, x):
        b = lambda k: 2 * k + 1
        a_ = lambda k: k * k
        val = Fraction(1) / (1 + b(n_levels) * x)
        for k in range(n_levels - 1, -1, -1):
            val = Fraction(1) / (1 + b(k) * x - a_(k + 1) * x * x * val)
        return val

    for x in (Fraction(1, 7), Fraction(1, 3), Fraction(2, 1), Fraction(17, 5)):
        for n in range(4):
            c_val = S_conv(2 * n + 1, x)
            j_val = J_conv(n, x)
            if c_val != j_val:
                raise AssertionError(
                    "contraction mismatch: x=%s, n=%d, C_%d=%s, J_%d=%s"
                    % (x, n, 2 * n + 1, c_val, n, j_val))
    return "OK: S→J contraction verified for x ∈ {1/7, 1/3, 2, 17/5}, n=0..3"


def contraction_symbolic_test():
    """Verify the S→J contraction as polynomial identities in x."""
    def alpha(n):
        return (n + 1) // 2

    def poly_trim(p):
        p = list(p)
        while len(p) > 1 and p[-1] == 0:
            p = p[:-1]
        return p

    def poly_add(a, b):
        n = max(len(a), len(b))
        r = [(a[i] if i < len(a) else Fraction(0)) +
             (b[i] if i < len(b) else Fraction(0))
             for i in range(n)]
        return poly_trim(r)

    def poly_mul_x_scalar(a, k):
        return poly_trim([Fraction(0)] + [c * k for c in a])

    def poly_mul_x2_scalar(a, k):
        return poly_trim([Fraction(0), Fraction(0)] + [c * k for c in a])

    def poly_eq(a, b):
        return poly_trim(a) == poly_trim(b)

    M = 6
    n_max = 2 * M + 1

    P = {-1: [Fraction(0)], 0: [Fraction(1)]}
    Q = {-1: [Fraction(1)], 0: [Fraction(1)]}
    for n in range(1, n_max + 1):
        a = alpha(n)
        P[n] = poly_add(P[n-1], poly_mul_x_scalar(P[n-2], a))
        Q[n] = poly_add(Q[n-1], poly_mul_x_scalar(Q[n-2], a))

    b = lambda k: alpha(2*k) + alpha(2*k+1) if k >= 1 else alpha(1)
    a_ = lambda k: alpha(2*k-1) * alpha(2*k) if k >= 1 else Fraction(1)
    R = {-1: [Fraction(0)], 0: [Fraction(1)]}
    Sj = {-1: [Fraction(1)],
          0: poly_add([Fraction(1)], poly_mul_x_scalar([Fraction(1)], b(0)))}
    for m in range(1, M + 1):
        bm, am = b(m), a_(m)
        R[m] = poly_add(poly_add(R[m-1], poly_mul_x_scalar(R[m-1], bm)),
                        poly_mul_x2_scalar(R[m-2], -am))
        Sj[m] = poly_add(poly_add(Sj[m-1], poly_mul_x_scalar(Sj[m-1], bm)),
                         poly_mul_x2_scalar(Sj[m-2], -am))

    for m in range(M + 1):
        if not poly_eq(P[2*m+1], R[m]):
            raise AssertionError("P_{2m+1} != R_m for m=%d" % m)
        if not poly_eq(Q[2*m+1], Sj[m]):
            raise AssertionError("Q_{2m+1} != S_m for m=%d" % m)

    return ("OK: P_{2m+1} = R_m and Q_{2m+1} = S_m as polynomial identities "
            "for m = 0..%d" % M)


def lemma7_boundary_test():
    """Exact rational test of Lemma-7 recurrence at extreme z."""
    print("Lemma-7 boundary test (exact rational)...")
    for z in (Fraction(1, 10**6), Fraction(1, 1000), Fraction(1, 3),
              Fraction(2, 1), Fraction(10**6), Fraction(10**12, 7)):
        A2, A1 = Fraction(1), z
        B2, B1 = Fraction(0), Fraction(1)
        product_a = 1
        x = 1 / z
        for n in range(1, 33):
            a = (n + 1) // 2
            b = Fraction(1) if n % 2 else z
            A2, A1 = A1, b * A1 + a * A2
            B2, B1 = B1, b * B1 + a * B2
            product_a *= a

            det = A1 * B2 - A2 * B1
            if det != ((-1) ** (n + 1)) * product_a:
                raise AssertionError("boundary determinant failed at z=%s n=%d"
                                     % (z, n))

            tail = Fraction(1)
            for j in range(n, 0, -1):
                alpha = (j + 1) // 2
                tail = 1 + alpha * x / tail
            Cn = 1 / tail
            if B1 / A1 != Cn / z:
                raise AssertionError("boundary S-fraction mismatch at z=%s n=%d"
                                     % (z, n))
        print("  z=%-22s OK" % str(z))
    print("Lemma-7 boundary test: all OK")


# ============================================================================
# §11. CLI
# ============================================================================

def _run_all_rational_tests():
    print("lemma7_exact_recurrence_test():")
    print("  " + lemma7_exact_recurrence_test())
    print("contraction_identity_test():")
    print("  " + contraction_identity_test())
    print("contraction_symbolic_test():")
    print("  " + contraction_symbolic_test())



def bb_selftest(log=print):
    """Bit-burst against arb.ei (and mpmath when installed) on a grid.

    Returns a list of problems (empty = all good).  Needs only Arb; the grid
    is small (precisions 1500 and 6000 bits) so it runs in seconds.
    """
    problems = []
    try:
        import mpmath as _mpm
    except Exception:
        _mpm = None
    for need in (1500, 6000):
        for uval in (0.37, 5.1, 70.3, 900.2, 9000.7):
            with _prec(need + 600):
                u = arb(int(round(uval * 1000))) / arb(1000)
                u = u.exp().log()                    # full-width mantissa
            if uval > 1.0:
                rel = need - int((uval + math.log(uval)) / LN2) + _E1_GUARD
            else:
                rel = need + _E1_GUARD + int(math.log2(abs(math.log(uval)) + 2.0))
            rel = max(rel, 64)
            tag = "need=%d u=%g" % (need, uval)
            E = _e1_bb(u, rel, need)
            if E is None:
                problems.append(tag + ": bit-burst fell back / refused")
                continue
            ref = _e1_ball(u, rel, need)
            if not _balls_overlap(E, ref):
                problems.append(tag + ": DISJOINT from arb.ei")
            if _mpm is not None:
                _mpm.mp.dps = int((need + 600) * 0.30103) + 20
                x = _arb_endpoint_to_mpf(u.mid())
                r = _mpm.e1(x)
                lo, hi = _arb_endpoint_to_mpf(E.lower()), _arb_endpoint_to_mpf(E.upper())
                if not (lo <= r <= hi):
                    problems.append(tag + ": does not contain mpmath E1")
    if _mpm is not None:
        problems.extend(_bb_bound_selftest(_mpm))
    return problems


def _bb_bound_selftest(mpm, cases=60, seed=5):
    """Truncation bounds (i)/(ii) against the true truncation error.

    Random stages (a = p 2^ea, d = m 2^ed with d ~ a 2^-bits(m)); for the N that
    _bb_choose_N picks, e^-a |J - J_N| must not exceed the Arb bound that
    e1_bitburst adds to the radius, and the bound must meet the target.
    """
    import random
    rng = random.Random(seed)
    mp_ = mpm.mp
    mp_.dps = 700
    bad = []
    for _ in range(cases):
        nbits = rng.choice([8, 16, 32, 64, 128])
        p = rng.getrandbits(nbits) | (1 << (nbits - 1))
        m = rng.getrandbits(nbits) | (1 << (nbits - 1))
        ea = rng.choice([-3, 0, 2, 6, 10, 14, 17]) - nbits + 1
        ed = ea - nbits
        a = mpm.mpf(p) * mpm.mpf(2) ** ea
        d = mpm.mpf(m) * mpm.mpf(2) ** ed
        la, ld = _ilog2(p) + ea, _ilog2(m) + ed
        target = -rng.choice([60, 200, 600])
        with _prec(256):
            a_arb = arb(p) * _bb_p2(ea)
            d_arb = arb(m) * _bb_p2(ed)
        N, which, tau = _bb_choose_and_bound(
            2.0 ** la, la, ld, target, a_arb, d_arb)
        num, den, g = _bb_J(p, ea, m, ed, N)
        JN = mpm.mpf(int(num)) / mpm.mpf(int(den)) * mpm.mpf(2) ** g
        Jt = mpm.exp(a) * (mpm.e1(a) - mpm.e1(a + d))
        err = mpm.exp(-a) * abs(Jt - JN)
        tau_m = _arb_endpoint_to_mpf(tau.upper())
        if err > tau_m:
            bad.append("tail bound (%s) too small: N=%d a=%s" % (which, N, mpm.nstr(a, 4)))
        if mpm.log(tau_m, 2) > target + 1e-6:
            bad.append("tail bound (%s) misses its target at N=%d" % (which, N))
    return bad

def _cmd_test():
    _run_all_rational_tests()
    print("bb_selftest(): bit-burst E1 vs arb.ei on a grid of u and precisions:")
    bad = bb_selftest()
    if bad:
        for b in bad:
            print("  FAIL:", b)
        return 1
    print("  OK: 10 (u, precision) pairs enclosed and consistent")
    print("All tests passed.")
    return 0


def _run_profile(fn, path):
    """Run fn under cProfile; write .prof and a text report (LF)."""
    import cProfile
    import pstats
    pr = cProfile.Profile()
    pr.enable()
    try:
        return fn()
    finally:
        pr.disable()
        pr.dump_stats(path)
        with _open_text_lf(path + ".txt") as f:
            pstats.Stats(pr, stream=f).sort_stats("cumulative").print_stats(40)
        print("profile: wrote %s and %s.txt" % (path, path))


def _cmd_smoke():
    try:
        # ckpt="" disables checkpoint files: the smoke test must not leave a
        # directory that a later 60-digit run could mistake for its own.
        res = run_certificate(60, G=30, jobs=1, ckpt="",
                              out="smoke_60.txt", cf_min_u=20.0)
    except ArithmeticError as e:
        print("SMOKE TEST FAILED:", e, file=sys.stderr)
        return 1
    if not (res and res.get("proven")):
        print("SMOKE TEST FAILED (not proven)")
        return 1
    print("SMOKE TEST OK")
    return 0


# ---------------------------------------------------------------------------
# Node benchmark.  Folded in from bench_nodes.py so that this file is the
# single source: profiling and RS_M tuning need no external script.
# It never writes certificates or changes the canonical RS_M default.
# ---------------------------------------------------------------------------

def _bench_plan(D, cf_min_u=None):
    pl = make_plan(D, 30)
    pl["cf_min_u"] = float(cf_min_u if cf_min_u is not None
                           else _heuristic_cf_min_u(D))
    return pl


def _bench_timed(fn, *a, **kw):
    t0 = time.perf_counter()
    r = fn(*a, **kw)
    return time.perf_counter() - t0, r


def bench_profile(D=40000, samples=60, cf_min_u=None):
    """Uniform-in-k sample of node cost, extrapolated to one CPU core."""
    pl = _bench_plan(D, cf_min_u)
    n0, n1 = -pl["K_L"], pl["K_R"] + 1
    stride = max(1, (n1 - n0) // samples)
    agg = {}
    t_all = 0.0
    print("D=%d nodes=%d h=%.4e Ebits=%d cf_min_u=%.0f"
          % (D, pl["nodes"], pl["h"], pl["Ebits"], pl["cf_min_u"]))
    for k in range(n0, n1, stride):
        meth = method_of(k, pl)
        xf, uf, _lng = _est(k, pl)
        key = meth if meth in ("skip", "cf", "asym") else "series_L" if xf < 0 else "series_R"
        dt, _ball = _bench_timed(node_ball, k, pl)
        s = agg.setdefault(key, [0.0, 0])
        s[0] += dt * stride
        s[1] += stride
        t_all += dt * stride
        print("  k=%8d  u=%10.3g  %-9s %8.3f s"
              % (k, uf if uf < 1e300 else float("inf"), key, dt), flush=True)
    print("\nОценка полного прогона, CPU-секунды на одном ядре (jobs=1):")
    print("%-10s %10s %12s %7s" % ("ветка", "узлов", "CPU-часы", "доля"))
    for key, (tt, nn) in sorted(agg.items(), key=lambda x: -x[1][0]):
        print("%-10s %10d %12.2f %6.1f%%"
              % (key, nn, tt / 3600.0, 100 * tt / t_all if t_all else 0.0))
    print("итого: %.2f CPU-часа  (≈ %.2f ч на 4 ядрах)"
          % (t_all / 3600.0, t_all / 3600.0 / 4 if t_all else 0.0))
    print("cache stats: %s" % (cache_stats(),))


def bench_cf_block(D=40000, values=None, cf_min_u=None):
    """Time forced-CF nodes at several convergence-check block sizes (v33)."""
    pl = _bench_plan(D, cf_min_u)
    L_eps = pl["Ebits"] * LN2
    base = pl["cf_min_u"]
    if not (base < math.inf):
        base = 0.30 * L_eps
    umax = (pl["N"] + 8) * 10.0
    targets = [uu for uu in (base, 1.15 * base, 1.35 * base, 1.6 * base)
               if uu < umax * 0.5 and uu > 1.0]
    if not targets:
        print("D=%d: no CF benchmark targets (base=%.3g, umax=%.3g)"
              % (D, base, umax))
        return
    ks = [int(round(solve_t(math.log(uu), 0.0, 40.0) / pl["h"]))
          for uu in targets]
    print("D=%d CF-block sweep; узлы k: %s" % (D, ks))
    for v in (values if values is not None else (16, 32, 64, 128)):
        v = int(v)
        if v < 1:
            print("  CF_BLOCK=%3d : пропущен (должно быть >= 1)" % v)
            continue
        pl["cf_block"] = v
        row = []
        for k in ks:
            dt, _ball = _bench_timed(node_ball, k, pl, force="cf")
            row.append(dt)
        print("  CF_BLOCK=%3d : %s   сумма %.2f s"
              % (v, "  ".join("%7.2f" % r for r in row), sum(row)))
    print("cache stats: %s" % (cache_stats(),))


def bench_micro(D=40000):
    """Cost of the Arb primitives at the precision actually used."""
    pl = _bench_plan(D)
    prec = pl["Ebits"] + 256
    with _prec(prec):
        x = arb(2).sqrt()
        y = arb(3).sqrt()
        big1 = 1
        for i in range(1, 6):
            big1 *= (30000 + i)              # ~75 bits
        big2 = 1
        for i in range(1, 33):
            big2 *= (30000 + i)              # ~500 bits, Dprod at m=32
        print("точность %d бит (%d лимбов)" % (prec, prec // 64))

        def bench(label, f, reps=200):
            f()
            t0 = time.perf_counter()
            for _ in range(reps):
                f()
            dt = (time.perf_counter() - t0) / reps
            print("  %-38s %9.1f us" % (label, dt * 1e6))
            return dt

        bench("x + y", lambda: x + y)
        bench("x * 12345 (малое целое)", lambda: x * 12345)
        bench("x / 12345 (1 лимб)", lambda: x / 12345)
        bench("x / int(~75 бит)", lambda: x / big1)
        bench("x / int(~500 бит, как Dprod при m=32)", lambda: x / big2)
        bench("x * y (полное умножение)", lambda: x * y, 100)
        bench("x / y (полное деление)", lambda: x / y, 50)
        bench("exp(x)", lambda: x.exp(), 10)


def bench_rsm(D=40000, values=None, cf_min_u=None):
    """Series-node time at several RS_M values (even integers only)."""
    pl = _bench_plan(D, cf_min_u)
    # RS_M only exists in the classical rectangular-splitting engine; the
    # v31 closed-form engine ignores it, so force the classical route here.
    pl["series_engine"] = "series"
    # Sample the expensive range as well: at D >= 50000 the series nodes with
    # u in the 10^4..5*10^4 band carry most of the block work, while the old
    # targets (30, 300, 3000) only measured the cheap head.
    targets = (3000.0, 10000.0, 30000.0, 45000.0)
    ks = [int(round(solve_t(math.log(uu), 0.0, 40.0) / pl["h"]))
          for uu in targets]
    ks.append(-int(round(1.0 / pl["h"])))
    print("D=%d RS_M sweep; узлы k: %s" % (D, ks))
    print("Внимание: RS_M меняет округление блоков series_S, поэтому "
          "сертификат нужно пересчитывать с нуля; канонический RS_M=%d." % RS_M)
    for v in (values if values is not None else (16, 24, 32, 48, 64)):
        v = int(v)
        if v % 2:
            print("  RS_M=%3d : пропущен (должно быть чётным)" % v)
            continue
        pl["rs_m"] = v
        row = []
        for k in ks:
            dt, _ball = _bench_timed(node_ball, k, pl, force="series")
            row.append(dt)
        print("  RS_M=%3d : %s   сумма %.2f s"
              % (v, "  ".join("%7.2f" % r for r in row), sum(row)))


def _cmd_bench(args):
    if args.bb:
        pl = make_plan(args.digits, 30)
        thr = autotune_bb(pl)
        print("bit-burst verdict for D=%d: %s"
              % (args.digits, "off" if thr == math.inf else "use for u >= %.0f" % thr))
        return 0
    if args.micro:
        bench_micro(args.digits)
    elif args.cf_blocks:
        bench_cf_block(args.digits, [int(v) for v in args.cf_blocks.split(",")],
                       cf_min_u=args.cf_min_u)
    elif args.rsm:
        bench_rsm(args.digits, [int(v) for v in args.rsm.split(",")],
                  cf_min_u=args.cf_min_u)
    else:
        bench_profile(args.digits, args.samples, cf_min_u=args.cf_min_u)
    return 0


def _certify_kwargs(args):
    return dict(
        D=args.digits, G=args.guard, jobs=args.jobs, chunk=args.chunk,
        ckpt=args.ckpt, out=args.out, max_hours=args.max_hours,
        cf_min_u=args.cf_min_u, autotune=args.autotune,
        precision_ladder=args.precision_ladder,
        ladder_max_relax_bits=args.ladder_max_relax_bits,
        rs_m=args.rs_m, cf_block=args.cf_block,
        bb_min_u=(math.inf if args.no_bb else args.bb_min_u),
        bb_sentinel=args.bb_sentinel,
    )


def _cmd_certify(args):
    if not args.chunk and args.ckpt:
        args.chunk = chunk_from_meta(args.ckpt) or 0
    mode = args.certify_mode
    if mode == "strict" and args.resume:
        print("ERROR: --resume is disabled in strict certificate mode.", file=sys.stderr)
        print("A strict run recomputes every chunk in Arb; accepting saved "
              "pickles cannot be proof-bearing.", file=sys.stderr)
        print("Use the separate command:", file=sys.stderr)
        print("  python golomb_dickman_31.py audit-resume --digits %d --ckpt %s"
              % (args.digits, args.ckpt or "<dir>"), file=sys.stderr)
        print("or pass --certify-mode audit explicitly (AUDIT ONLY, no certificate).",
              file=sys.stderr)
        raise SystemExit(2)
    if mode == "audit" and not args.resume:
        print("NOTE: --certify-mode audit implies --resume (saved chunks are "
              "accepted without recomputation).")
    try:
        kwargs = _certify_kwargs(args)
        kwargs["trust_checkpoint"] = (mode == "audit")
        kwargs["certify_mode"] = mode
        if args.profile:
            res = _run_profile(lambda: run_certificate(**kwargs), args.profile)
        else:
            res = run_certificate(**kwargs)
    except CheckpointSchemaError as e:
        print("CHECKPOINT ERROR:", e, file=sys.stderr)
        return 3
    except ArithmeticError as e:
        print("CERTIFICATE FAILED:", e, file=sys.stderr)
        return 1
    if res is None:
        return 2
    if mode == "audit":
        print("CERTIFICATE: NONE (AUDIT ONLY)")
        return 0
    return 0 if res.get("proven") else 1


def _cmd_audit_resume(args):
    """Dedicated audit-only mode; never writes a certificate."""
    if not args.chunk and args.ckpt:
        args.chunk = chunk_from_meta(args.ckpt) or 0
    kwargs = _certify_kwargs(args)
    kwargs["trust_checkpoint"] = True
    kwargs["certify_mode"] = "audit"
    try:
        if args.profile:
            res = _run_profile(lambda: run_certificate(**kwargs), args.profile)
        else:
            res = run_certificate(**kwargs)
    except CheckpointSchemaError as e:
        print("CHECKPOINT ERROR:", e, file=sys.stderr)
        return 3
    except ArithmeticError as e:
        print("AUDIT FAILED:", e, file=sys.stderr)
        return 1
    return 0 if res is not None else 2


def _cmd_migrate(args):
    try:
        pl = make_plan(args.digits, args.guard)
        pl["cf_min_u"] = _heuristic_cf_min_u(args.digits, args.guard)
        chunk = args.chunk
        if not chunk:
            schema, legacy = scan_checkpoint_schema(args.ckpt)
            if schema == "legacy":
                chunk = _read_legacy_identity(
                    os.path.join(args.ckpt, legacy[0]))["chunk"]
            else:
                chunk = 200
        n = migrate_checkpoints(args.ckpt, pl, chunk)
        print("migrated %d chunks; run audit-resume to inspect them" % n)
        return 0
    except CheckpointSchemaError as e:
        print("MIGRATION FAILED:", e, file=sys.stderr)
        return 3


def _cmd_replay(args):
    try:
        report = replay_certificate(
            args.cert, jobs=args.jobs, chunk=args.chunk, G=args.guard,
            precision_ladder=args.ladder,
            require_containment=args.require_containment,
            rs_m=args.rs_m, cf_block=args.cf_block,
            bb_min_u=(math.inf if args.no_bb else args.bb_min_u),
            cf_min_u=args.cf_min_u)
    except ArithmeticError as e:
        print("LEVEL B FAILED:", e, file=sys.stderr)
        return 1
    if args.json:
        _write_text_lf(args.json, json.dumps(report, indent=2, sort_keys=True) + "\n")
        print("wrote", args.json)
    print("LEVEL B: PASS (%d chunks, %d digits)" % (report["chunks"],
                                                    report["digits"]))
    return 0


def _cmd_crosscheck(args):
    """Run all cross-checks.  Requires mpmath.  Returns 0 iff all pass."""
    if mpmath is None:
        print("ERROR: crosscheck requires mpmath.", file=sys.stderr)
        print("Install with: pip install mpmath", file=sys.stderr)
        return 1

    failures = []

    def run(name, fn):
        try:
            ok = fn()
            if ok is not True:
                failures.append(name + ": returned non-True")
                print("[FAIL] %s: returned non-True" % name)
        except Exception as e:
            print("[FAIL] %s: %s" % (name, e))
            failures.append(name + ": " + str(e))

    run("crosscheck_report",
        lambda: crosscheck_report(D=args.digits, num_nodes=args.num_nodes))
    run("cf_numerical_crosscheck", cf_numerical_crosscheck)
    run("forced_branch_crosscheck",
        lambda: forced_branch_crosscheck(D=max(args.digits, 2000)))
    run("critical_path_audit", lambda: critical_path_audit(D=200))
    run("alt_h_crosscheck", lambda: alt_h_crosscheck(D=min(args.digits, 100)))
    run("precision_ladder_crosscheck",
        lambda: precision_ladder_crosscheck(D=args.digits))

    print()
    if failures:
        print("CROSSCHECK FAILURES:")
        for f in failures:
            print("  - " + f)
        return 1
    print("ALL CROSSCHECKS PASSED")
    return 0


def _cmd_boundary_test():
    lemma7_boundary_test()
    return 0


def _add_cert_args(p):
    p.add_argument("--digits", type=int, default=40000)
    p.add_argument("--guard", type=int, default=30)
    p.add_argument("--jobs", type=int, default=0)
    p.add_argument("--chunk", type=int, default=0)
    p.add_argument("--ckpt", type=str, default=None)
    p.add_argument("--out", type=str, default=None)
    p.add_argument("--max-hours", type=float, default=0.0,
                   help="SOFT time limit (running tasks may exceed it)")
    p.add_argument("--cf-min-u", type=float, default=None,
                   help="pre-measured cf_min_u threshold")
    p.add_argument("--autotune", action="store_true",
                   help="run cf_min_u benchmark before the run (slow)")
    p.add_argument("--precision-ladder", action="store_true",
                   help="opt-in far-tail precision ladder (widens the "
                        "certificate by up to the relaxation; off by default "
                        "to preserve the published interval width)")
    p.add_argument("--ladder-max-relax-bits", type=int,
                   default=LADDER_MAX_RELAX_BITS,
                   help="maximum radius relaxation for tail chunks")
    p.add_argument("--rs-m", type=int, default=RS_M,
                   help="series rectangular-splitting block size (even; v30 "
                        "default 64; use 32 to reproduce v29 tuning). "
                        "Other values change node balls: recompute from scratch")
    p.add_argument("--cf-block", type=int, default=CF_BLOCK,
                   help="continued-fraction convergence-check block size "
                        "(default %d, the v32 value; other values change "
                        "node rounding and require a fresh --ckpt)" % CF_BLOCK)
    p.add_argument("--bb-min-u", type=float, default=None,
                   help="use the bit-burst E1 engine for series-route nodes "
                        "with u >= this value (default: calibrate on this "
                        "machine when --digits >= %d, reusing the stored "
                        "tuning of --ckpt)" % BB_AUTO_MIN_D)
    p.add_argument("--no-bb", action="store_true",
                   help="never use the bit-burst engine (v31 behaviour)")
    p.add_argument("--bb-sentinel", type=int, default=BB_SENTINEL_DEFAULT,
                   help="every N-th bit-burst node is also computed with "
                        "arb.ei and the two balls must overlap (0 = off)")
    p.add_argument("--profile", type=str, default=None, metavar="FILE",
                   help="write a cProfile dump and FILE.txt report")
    return p


# ---------------------------------------------------------------------------
# verify-certificate: Level A on a published certificate (no recomputation)
# ---------------------------------------------------------------------------

def _load_certificate_module():
    """Import verification/certificate.py by path (standard-library core)."""
    import importlib.util
    here = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(here, "verification", "certificate.py")
    spec = importlib.util.spec_from_file_location("gd_certificate", path)
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load %s" % path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _cmd_verify_certificate(args):
    cert = _load_certificate_module()
    try:
        report = cert.verify_certificate(
            args.cert,
            digits_file=args.digits_file,
            bfile=args.bfile,
            compare=args.compare,
            sha256=args.sha256,
            sha256_manifest=args.sha256_manifest,
        )
    except (cert.CheckError, OSError) as exc:
        print("FAIL: %s" % exc, file=sys.stderr)
        return 1

    print("OK: %d digits certified (interval arithmetic)" % report["digits"])
    print("  certificate: %s" % args.cert)
    print("  scale: lam_lo/2^%d .. lam_hi/2^%d"
          % (report["scale_bits"], report["scale_bits"]))
    print("  width: %s x 10^%d  (%d guard digits)"
          % (report["width_mantissa"], report["width_exponent"],
             report["guard_digits"]))
    if report["b_file_terms"] is not None:
        print("  b-file: %d terms" % report["b_file_terms"])
    else:
        print("  b-file: not provided (skipped)")
    print("  OEIS prefix: %s"
          % ("checked" if report["oeis_prefix_checked"] else "skipped"))
    if report["comparison"] is not None:
        comp = report["comparison"]
        print("  compared with %s: %d leading digits agree"
              % (comp["file"], comp["common_prefix"]))
    print("  SHA-256:")
    names = {"certificate": args.cert, "digits": args.digits_file,
             "bfile": args.bfile}
    for role, entry in report["sha256"].items():
        label = os.path.basename(names.get(role) or role)
        if entry["status"] == "MATCH":
            note = "MATCH (%s)" % entry["source"]
        else:
            note = "computed, UNVERIFIED (no trusted reference)"
        print("    %s  %s  %s" % (entry["sha256"], label, note))
    if not report["sha256_verified"]:
        print("  note: the hashes above were computed but not compared with a")
        print("        trusted reference; pass --sha256-manifest or --sha256")
    if args.json is not None:
        import json as _json
        from pathlib import Path as _Path
        _Path(args.json).write_text(
            _json.dumps(report, indent=2) + "\n",
            encoding="utf-8", newline="\n")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="golomb_dickman_%s" % VERSION,
        description="Rigorous interval-arithmetic certificate for the "
                    "Golomb\u2013Dickman constant (v%s, checkpoint schema v%d)."
                    % (VERSION, CHECKPOINT_SCHEMA_VERSION),
    )
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("test", help="environment + rational Lemma-7 tests")
    sub.add_parser("smoke", help="60-digit end-to-end smoke test")
    sub.add_parser("boundary-test", help="Lemma-7 boundary tests")

    p_cert = sub.add_parser("certify", help="strict full certificate")
    _add_cert_args(p_cert)
    p_cert.add_argument("--certify-mode", choices=CERTIFY_MODES,
                        default="strict",
                        help="strict (default, proof-bearing) or audit")
    p_cert.add_argument("--resume", dest="resume", action="store_true",
                        default=False,
                        help="AUDIT-ONLY; refused in strict mode")
    p_cert.add_argument("--no-resume", dest="resume", action="store_false",
                        help="safe mode (default): recompute every chunk")

    p_audit = sub.add_parser(
        "audit-resume",
        help="AUDIT ONLY: inspect saved checkpoints; never issues a certificate")
    _add_cert_args(p_audit)

    p_mig = sub.add_parser(
        "migrate-checkpoints",
        help="convert meta.pkl / meta_v12.json to the current schema")
    p_mig.add_argument("--ckpt", type=str, required=True)
    p_mig.add_argument("--digits", type=int, default=40000)
    p_mig.add_argument("--guard", type=int, default=30)
    p_mig.add_argument("--chunk", type=int, default=0,
                       help="0 = take the chunk size from the legacy metadata")

    p_rep = sub.add_parser(
        "replay",
        help="Level B: recompute every chunk and compare with a certificate")
    p_rep.add_argument("--cert", type=str, required=True)
    p_rep.add_argument("--jobs", type=int, default=0)
    p_rep.add_argument("--chunk", type=int, default=200)
    p_rep.add_argument("--guard", type=int, default=30)
    p_rep.add_argument("--ladder", action="store_true",
                       help="enable the precision ladder during replay")
    p_rep.add_argument("--require-containment", action="store_true",
                       help="fail unless the published interval contains the replay interval")
    p_rep.add_argument("--rs-m", type=int, default=RS_M,
                       help="must match the block size used for the certificate")
    p_rep.add_argument("--cf-block", type=int, default=None,
                       help="continued-fraction block size (default: from "
                            "<cert>.tuning.json, else %d)" % CF_BLOCK)
    p_rep.add_argument("--bb-min-u", type=float, default=None,
                       help="override the bit-burst threshold recorded in "
                            "<cert>.tuning.json")
    p_rep.add_argument("--no-bb", action="store_true")
    p_rep.add_argument("--cf-min-u", type=float, default=None)
    p_rep.add_argument("--json", type=str, default=None)

    p_cross = sub.add_parser("crosscheck", help="independent cross-checks")
    p_cross.add_argument("--digits", type=int, default=200)
    p_cross.add_argument("--num-nodes", type=int, default=10)

    p_bench = sub.add_parser(
        "bench", help="node profiler / Arb micro-benchmark / RS_M sweep")
    p_bench.add_argument("--digits", type=int, default=40000)
    p_bench.add_argument("--samples", type=int, default=60)
    p_bench.add_argument("--cf-min-u", type=float, default=None)
    p_bench.add_argument("--micro", action="store_true",
                         help="benchmark Arb primitives at working precision")
    p_bench.add_argument("--rsm", type=str, default=None, metavar="LIST",
                         help="comma-separated even block sizes, e.g. 32,48,64")
    p_bench.add_argument("--cf-blocks", type=str, default=None, metavar="LIST",
                         help="comma-separated CF convergence-check block "
                              "sizes, e.g. 16,32,64,128 (v33)")
    p_bench.add_argument("--bb", action="store_true",
                         help="time the bit-burst engine against arb.ei on "
                              "this machine (the same probe that --digits >= %d "
                              "runs automatically) and print the verdict"
                              % BB_AUTO_MIN_D)

    p_verify = sub.add_parser(
        "verify-certificate",
        help="Level A: check a published certificate without recomputation")
    p_verify.add_argument("--cert", type=str, required=True)
    p_verify.add_argument("--digits-file", type=str, default=None)
    p_verify.add_argument("--bfile", type=str, default=None)
    p_verify.add_argument("--compare", type=str, default=None)
    p_verify.add_argument("--sha256", action="append", default=[],
                          metavar="NAME=HEX",
                          help="pinned SHA-256 for an input file (repeatable)")
    p_verify.add_argument("--sha256-manifest", type=str, default=None,
                          help="sha256sum-style manifest as trusted reference")
    p_verify.add_argument("--json", type=str, default=None,
                          help="write a JSON report")

    args = parser.parse_args(argv)
    if args.command is None:
        args.command = "test"

    if args.command == "verify-certificate":
        return _cmd_verify_certificate(args)

    _env_check()
    print()
    if args.command not in ("migrate-checkpoints",):
        _run_all_rational_tests()
        print()

    if args.command == "test":
        print("bb_selftest(): bit-burst E1 vs arb.ei on a grid of u and precisions:")
        bad = bb_selftest()
        if bad:
            for b in bad:
                print("  FAIL:", b)
            return 1
        print("  OK: 10 (u, precision) pairs enclosed and consistent")
        print("All tests passed.")
        return 0
    if args.command == "smoke":
        return _cmd_smoke()
    if args.command == "certify":
        return _cmd_certify(args)
    if args.command == "audit-resume":
        return _cmd_audit_resume(args)
    if args.command == "migrate-checkpoints":
        return _cmd_migrate(args)
    if args.command == "replay":
        return _cmd_replay(args)
    if args.command == "crosscheck":
        return _cmd_crosscheck(args)
    if args.command == "boundary-test":
        return _cmd_boundary_test()
    if args.command == "bench":
        return _cmd_bench(args)
    parser.error("unknown command: %s" % args.command)
    return 1


if __name__ == "__main__":
    sys.exit(main())
