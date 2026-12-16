#!/usr/bin/env python3
"""Identical-parameter comparison of golomb_dickman_32.py and _33.py.

v33 changes only the runtime / rounding path (bounded LRU caches, a single
h*k product in _mk_u, a configurable CF block defaulting to 32, one reciprocal
in _eval_asym, and Arb-verified bit-burst bounds).  It must therefore be
compared with v32 on identical hardware, identical plan parameters and fresh
checkpoint directories before any 1,000,000-digit run is attempted.

This script refuses to substitute a stand-in for python-flint: every result
reported as proof-bearing is produced by real Arb.  If python-flint cannot be
imported it records status ``NOT_RUN`` / ``BLOCKED`` and exits with code 2.

Modes
-----
nodes : compare sampled nodes at plan precision for each requested D
        (overlap of the v32 and v33 Arb balls, method, radius exponent and
        advisory in-process timings).
full  : run the v32 and v33 CLIs in separate processes with identical
        parameters and fresh checkpoint directories, verify both certificates
        with the standard-library certificate parser, require identical
        digits/same S/overlapping intervals, and record wall time.
both  : nodes then full (default).

Every generated text file must be canonical LF with no BOM.  Hashes are
reported as computed/UNVERIFIED unless a trusted manifest is supplied with
``--trusted-manifest``; this script never reads checkpoint pickles.

Usage (real python-flint required)::

    python audit/compare_v32_v33.py --nodes 12 --json audit/reports/v33_compare.json
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
V32_PATH = ROOT / "golomb_dickman_32.py"
V33_PATH = ROOT / "golomb_dickman_33.py"
CF_BLOCK_CANONICAL = 32  # v32 hard-codes 32; identical comparison requires 32


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _is_canonical_lf_no_bom(path: Path) -> bool:
    """True iff the file has no BOM, no CR byte and no NUL byte."""
    raw = path.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        return False
    if b"\r" in raw or b"\x00" in raw:
        return False
    return True


def _hash_entry(path: Path, manifest: dict[str, str] | None = None) -> dict:
    """Compute SHA-256 and say plainly whether a trusted reference matched."""
    digest = _sha256_file(path)
    manifest = manifest or {}
    trusted = manifest.get(path.name)
    if trusted is None:
        return {
            "file": str(path),
            "sha256": digest,
            "status": "computed, UNVERIFIED (no trusted reference)",
            "trusted": None,
        }
    if digest != trusted:
        return {
            "file": str(path),
            "sha256": digest,
            "status": "MISMATCH",
            "trusted": trusted,
        }
    return {
        "file": str(path),
        "sha256": digest,
        "status": "MATCH",
        "trusted": trusted,
    }


def _load_by_path(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load %s" % path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _load_certificate_module():
    return _load_by_path("gd_compare_certificate", ROOT / "verification" / "certificate.py")


def _write_json_lf(path: Path, obj: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n")


def _num_json(x):
    if isinstance(x, float):
        if math.isnan(x):
            return "nan"
        if math.isinf(x):
            return "inf" if x > 0 else "-inf"
        return x
    return x


def parse_bb_min_u(text: str) -> float:
    s = str(text).strip().lower()
    if s in ("inf", "infinity", "none", "off"):
        return math.inf
    value = float(s)
    if value < 0:
        raise ValueError("--bb-min-u must be non-negative or 'inf'")
    return value


def detect_real_flint() -> tuple[bool, str | None, str | None]:
    """Return (usable, error, version).  A stand-in is never accepted."""
    existing = sys.modules.get("flint")
    if existing is not None:
        if getattr(existing, "IS_STANDIN", False):
            return False, "a stand-in flint module is already loaded (not Arb)", None
        version = str(getattr(existing, "__version__", ""))
        if "standin" in version.lower():
            return False, "flint module has a stand-in version marker", None
    try:
        import flint as fl  # type: ignore
    except Exception as exc:  # ImportError / OSError from blocked DLL
        return False, "%s: %s" % (type(exc).__name__, exc), None
    if getattr(fl, "IS_STANDIN", False) or "standin" in str(
        getattr(fl, "__version__", "")
    ).lower():
        return False, "stand-in flint module is loaded (not Arb)", None
    if not hasattr(fl, "arb") or not hasattr(fl, "ctx"):
        return False, "flint lacks arb/ctx (unexpected build)", None
    return True, None, str(getattr(fl, "__version__", "unknown"))


def _plan_signature(pl: dict, cf_min_u: float, rs_m: int, bb_min_u: float,
                    cf_block: int) -> dict:
    return {
        "D": int(pl["D"]),
        "G": int(pl["G"]),
        "N": int(pl["N"]),
        "h": repr(float(pl["h"])),
        "Ebits": int(pl["Ebits"]),
        "S": int(pl["S"]),
        "EGbits": int(pl["EGbits"]),
        "K_L": int(pl["K_L"]),
        "K_R": int(pl["K_R"]),
        "nodes": int(pl["nodes"]),
        "cf_min_u": _num_json(float(cf_min_u)),
        "rs_m": int(rs_m),
        "bb_min_u": _num_json(float(bb_min_u)),
        "bb_sentinel": int(pl.get("bb_sentinel", 0)),
        "cf_block": int(cf_block),
    }


def _effective_jobs(jobs: int) -> int:
    if jobs > 0:
        return jobs
    try:
        ncpu = len(os.sched_getaffinity(0))
    except AttributeError:
        ncpu = os.cpu_count() or 1
    return min(ncpu, 4) if os.path.isdir("/kaggle/working") else ncpu


def _effective_chunk(chunk: int, nodes: int, jobs: int) -> int:
    if chunk > 0:
        return chunk
    return max(25, min(100, nodes // (max(1, _effective_jobs(jobs)) * 24)))


def _layout_plans(m32, m33, D: int, guard: int, args) -> tuple[dict, dict, list]:
    """Build identical parameter dictionaries for both modules.

    Returns (pl32, pl33, notes).  Raises RuntimeError if any plan field or
    heuristic differs between v32 and v33.
    """
    notes = []
    p32 = m32.make_plan(D, guard)
    p33 = m33.make_plan(D, guard)
    for key in ("D", "G", "N", "K_L", "K_R", "Ebits", "S", "EGbits", "nodes"):
        if p32[key] != p33[key]:
            raise RuntimeError(
                "D=%d: make_plan differs in %s: v32=%r v33=%r"
                % (D, key, p32[key], p33[key])
            )
    if float(p32["h"]) != float(p33["h"]):
        raise RuntimeError(
            "D=%d: make_plan h differs: v32=%r v33=%r"
            % (D, p32["h"], p33["h"])
        )
    heur32 = float(m32._heuristic_cf_min_u(D, guard))
    heur33 = float(m33._heuristic_cf_min_u(D, guard))
    if heur32 != heur33:
        raise RuntimeError(
            "D=%d: _heuristic_cf_min_u differs: v32=%r v33=%r"
            % (D, heur32, heur33)
        )
    if args.cf_min_u is None:
        cf_min_u = heur32
        notes.append("cf_min_u taken from the identical heuristic")
    else:
        cf_min_u = float(args.cf_min_u)
        notes.append("cf_min_u overridden explicitly on the command line")
    bb_min_u = parse_bb_min_u(args.bb_min_u)
    if args.rs_m is None:
        if int(m32.RS_M) != int(m33.RS_M):
            raise RuntimeError(
                "RS_M default differs: v32=%r v33=%r" % (m32.RS_M, m33.RS_M)
            )
        rs_m = int(m32.RS_M)
    else:
        rs_m = int(args.rs_m)
        if rs_m % 2:
            raise RuntimeError("--rs-m must be even")
    cf_block = int(args.cf_block)
    if cf_block != CF_BLOCK_CANONICAL:
        raise RuntimeError(
            "v32 has no cf_block parameter (its block is hard-coded 32); "
            "identical-parameter comparison requires --cf-block 32"
        )
    if int(m32.BB_SENTINEL_DEFAULT) != int(m33.BB_SENTINEL_DEFAULT):
        raise RuntimeError(
            "BB_SENTINEL_DEFAULT differs: v32=%r v33=%r"
            % (m32.BB_SENTINEL_DEFAULT, m33.BB_SENTINEL_DEFAULT)
        )
    sentinel = int(m32.BB_SENTINEL_DEFAULT) if bb_min_u < math.inf else 0
    chunk = _effective_chunk(args.chunk, int(p32["nodes"]), args.jobs)
    for pl in (p32, p33):
        pl["cf_min_u"] = cf_min_u
        pl["bb_min_u"] = bb_min_u
        pl["bb_sentinel"] = sentinel
        pl["rs_m"] = rs_m
        pl["cf_block"] = cf_block
    pl32 = dict(p32)
    pl33 = dict(p33)
    sig32 = _plan_signature(pl32, cf_min_u, rs_m, bb_min_u, cf_block)
    sig33 = _plan_signature(pl33, cf_min_u, rs_m, bb_min_u, cf_block)
    if sig32 != sig33:
        raise RuntimeError("internal: parameter dictionaries differ")
    return pl32, pl33, {
        "signature": sig32, "chunk": chunk, "notes": notes,
        "heuristic_cf_min_u": heur32,
    }


def _pick_nodes(m33, pl33: dict, n_nodes: int) -> list[int]:
    """Pick up to n_nodes distinct k values covering every routed branch."""
    n0, n1 = -int(pl33["K_L"]), int(pl33["K_R"]) + 1
    span = max(1, n1 - 1 - n0)
    grid = sorted(set(n0 + (span * i) // 399 for i in range(400)))
    by_method: dict[str, list[int]] = {}
    for k in grid:
        xf, uf, lng = m33._est(k, pl33)
        meth = m33._method_of_estimate(xf, uf, lng, pl33)[0]
        by_method.setdefault(meth, []).append(k)
    order = [m for m in ("skip", "series", "cf", "asym") if m in by_method]
    for m in sorted(by_method):
        if m not in order:
            order.append(m)
    chosen: list[int] = []
    quotas = {m: max(1, n_nodes // max(1, len(order))) for m in order}
    # Put any remainder on the branches that actually exercise changed code.
    for m in ("cf", "asym", "series", "skip"):
        if m in quotas and sum(quotas.values()) < n_nodes:
            quotas[m] += 1
    for m in order:
        if len(chosen) >= n_nodes:
            break
        lst = by_method[m]
        q = min(quotas[m], len(lst), n_nodes - len(chosen))
        for j in range(q):
            idx = 0 if q == 1 else round(j * (len(lst) - 1) / (q - 1))
            k = lst[idx]
            if k not in chosen:
                chosen.append(k)
    # Fill any still-unused slots with evenly spaced grid points.
    for k in grid:
        if len(chosen) >= n_nodes:
            break
        if k not in chosen:
            chosen.append(k)
    return sorted(chosen[:n_nodes])


def compare_nodes(m32, m33, D: int, guard: int, args, layout: dict) -> dict:
    pl32, pl33, _ = _layout_plans(m32, m33, D, guard, args)
    ks = _pick_nodes(m33, pl33, args.nodes)
    rows = []
    all_overlap = True
    for idx, k in enumerate(ks):
        xf, uf, lng = m33._est(k, pl33)
        method = m33._method_of_estimate(xf, uf, lng, pl33)[0]
        xf2, uf2, lng2 = m32._est(k, pl32)
        method32 = m32._method_of_estimate(xf2, uf2, lng2, pl32)[0]
        if idx % 2 == 0:
            t0 = time.perf_counter()
            b32 = m32.node_ball(k, pl32)
            dt32 = time.perf_counter() - t0
            t0 = time.perf_counter()
            b33 = m33.node_ball(k, pl33)
            dt33 = time.perf_counter() - t0
        else:
            t0 = time.perf_counter()
            b33 = m33.node_ball(k, pl33)
            dt33 = time.perf_counter() - t0
            t0 = time.perf_counter()
            b32 = m32.node_ball(k, pl32)
            dt32 = time.perf_counter() - t0
        overlap = bool(m33._balls_overlap(b32, b33))
        all_overlap = all_overlap and overlap and (method == method32)
        rad32 = m33._rad_log2_upper(b32.rad())
        rad33 = m33._rad_log2_upper(b33.rad())
        row = {
            "k": int(k),
            "u_estimate": _num_json(float(uf)),
            "method_v32": method32,
            "method_v33": method,
            "methods_equal": method == method32,
            "finite_v32": bool(b32.is_finite()),
            "finite_v33": bool(b33.is_finite()),
            "rad_log2_upper_v32": rad32,
            "rad_log2_upper_v33": rad33,
            "overlap": overlap,
            "seconds_v32_advisory": round(dt32, 6),
            "seconds_v33_advisory": round(dt33, 6),
        }
        rows.append(row)
        print(
            "  node k=%d method=%s overlap=%s rad32=%s rad33=%s "
            "t32=%.3fs t33=%.3fs"
            % (k, method, overlap, rad32, rad33, dt32, dt33),
            flush=True,
        )
    return {
        "D": D,
        "sampled": len(rows),
        "all_overlap_and_same_method": bool(all_overlap and rows),
        "nodes": rows,
        "timing_note": (
            "in-process node timings are advisory only; full-mode "
            "separate-process wall time is the performance comparison"
        ),
    }


def _cert_cli_command(module: str, D: int, guard: int, jobs: int, chunk: int,
                      ckpt: Path, cert: Path, layout: dict) -> list[str]:
    sig = layout["signature"]
    # Use the exact numeric value in the signature when finite.
    cf_val = sig["cf_min_u"]
    script = V32_PATH if module == "v32" else V33_PATH
    cmd = [
        sys.executable, str(script), "certify",
        "--digits", str(D),
        "--guard", str(guard),
        "--jobs", str(jobs),
        "--chunk", str(chunk),
        "--ckpt", str(ckpt),
        "--out", str(cert),
        "--rs-m", str(sig["rs_m"]),
    ]
    if isinstance(cf_val, str) and cf_val == "inf":
        # cf_min_u is never inf in these plans; be explicit if it ever is.
        pass
    else:
        cmd += ["--cf-min-u", repr(float(cf_val))]
    bb = sig["bb_min_u"]
    if isinstance(bb, str) and bb == "inf":
        cmd.append("--no-bb")
    else:
        cmd += ["--bb-min-u", repr(float(bb))]
    if module == "v33":
        cmd += ["--cf-block", str(sig["cf_block"])]
    return cmd


def _run_certify(module: str, D: int, guard: int, jobs: int, chunk: int,
                 ckpt: Path, cert: Path, log_path: Path, layout: dict) -> dict:
    if ckpt.exists():
        raise RuntimeError("checkpoint directory is not fresh: %s" % ckpt)
    ckpt.mkdir(parents=True, exist_ok=False)
    cert.parent.mkdir(parents=True, exist_ok=True)
    cmd = _cert_cli_command(module, D, guard, jobs, chunk, ckpt, cert, layout)
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    t0 = time.perf_counter()
    proc = subprocess.run(
        cmd, cwd=str(ROOT), env=env, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
    )
    wall = time.perf_counter() - t0
    with open(log_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("$ %s\n" % " ".join(cmd))
        fh.write("returncode=%d wall_seconds=%.6f\n" % (proc.returncode, wall))
        fh.write(proc.stdout)
    return {
        "module": module,
        "command": cmd,
        "returncode": proc.returncode,
        "wall_seconds": round(wall, 6),
        "checkpoint_dir": str(ckpt),
        "certificate": str(cert),
        "log": str(log_path),
        "log_canonical_lf_no_bom": _is_canonical_lf_no_bom(log_path),
    }


def compare_full(m32, m33, D: int, guard: int, args, layout: dict,
                 cert_mod, manifest: dict[str, str], run_root: Path) -> dict:
    chunk = int(layout["chunk"])
    results = {}
    for module in ("v32", "v33"):
        ckpt = run_root / ("D%d" % D) / ("%s_ckpt" % module)
        cert = run_root / ("D%d" % D) / ("%s_golomb_dickman_%d_certified.txt" % (module, D))
        log_path = run_root / ("D%d" % D) / ("%s_certify.log" % module)
        print("  full %s D=%d: starting (fresh ckpt %s)" % (module, D, ckpt), flush=True)
        results[module] = _run_certify(
            module, D, guard, args.jobs, chunk, ckpt, cert, log_path, layout
        )
        print(
            "  full %s D=%d: returncode=%d wall=%.3fs"
            % (module, D, results[module]["returncode"],
               results[module]["wall_seconds"]),
            flush=True,
        )
    report: dict = {"D": D, "runs": results, "checks": {}, "passed": False}
    if any(r["returncode"] != 0 for r in results.values()):
        report["error"] = "at least one certify process failed"
        return report
    parsed = {}
    for module in ("v32", "v33"):
        cert_path = Path(results[module]["certificate"])
        if not cert_path.is_file():
            report["error"] = "%s certificate missing: %s" % (module, cert_path)
            return report
        try:
            parsed[module] = cert_mod.strict_parse_certificate(cert_path)
        except Exception as exc:
            report["error"] = "%s certificate parse failed: %s: %s" % (
                module, type(exc).__name__, exc)
            return report
    p32, p33 = parsed["v32"], parsed["v33"]
    overlap = bool(
        max(p32["lam_lo"], p33["lam_lo"]) < min(p32["lam_hi"], p33["lam_hi"])
    )
    checks = {
        "v32_certificate_strict_parse": True,
        "v33_certificate_strict_parse": True,
        "digits_identical": p32["digits"] == p33["digits"],
        "S_identical": p32["S"] == p33["S"],
        "intervals_overlap": overlap,
        "both_canonical_lf_no_bom": all(
            _is_canonical_lf_no_bom(Path(results[m]["certificate"]))
            for m in ("v32", "v33")
        ),
    }
    hashes = {}
    for module in ("v32", "v33"):
        entry = _hash_entry(Path(results[module]["certificate"]), manifest)
        hashes[module] = entry
        if entry["status"] == "MISMATCH":
            checks["sha256_%s_trusted_match" % module] = False
    widths = {
        m: int(parsed[m]["lam_hi"]) - int(parsed[m]["lam_lo"])
        for m in ("v32", "v33")
    }
    report.update({
        "checks": checks,
        "passed": all(checks.values()),
        "v32": {k: parsed["v32"][k] for k in ("S", "lam_lo", "lam_hi")},
        "v33": {k: parsed["v33"][k] for k in ("S", "lam_lo", "lam_hi")},
        "digits_sha256": hashlib.sha256(
            parsed["v32"]["digits"].encode("ascii")
        ).hexdigest(),
        "digits_sha256_note": (
            "computed from the identical digit strings; not compared with a "
            "trusted reference unless certificate hashes matched a manifest"
        ),
        "width_bits": widths,
        "width_ratio_v33_over_v32": _num_json(
            widths["v33"] / widths["v32"] if widths["v32"] else math.inf
        ),
        "sha256": hashes,
        "sha256_note": (
            "MATCH means the computed hash matched --trusted-manifest; "
            "otherwise the hash was computed but is UNVERIFIED"
        ),
    })
    if p32["digits"] != p33["digits"]:
        report["error"] = "v32 and v33 digit strings differ"
    elif not overlap:
        report["error"] = "v32 and v33 intervals do not overlap"
    return report


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Compare golomb_dickman_32.py and _33.py on identical "
                    "parameters (real python-flint required)."
    )
    parser.add_argument("--digits", type=int, nargs="+", default=[10000, 100000],
                        help="digit levels to compare (default: 10000 100000)")
    parser.add_argument("--guard", type=int, default=30)
    parser.add_argument("--mode", choices=("nodes", "full", "both"), default="both")
    parser.add_argument("--nodes", type=int, default=12,
                        help="sampled nodes per digit level in nodes mode")
    parser.add_argument("--jobs", type=int, default=0)
    parser.add_argument("--chunk", type=int, default=0)
    parser.add_argument("--cf-min-u", type=float, default=None,
                        help="explicit identical cf_min_u (default: shared heuristic)")
    parser.add_argument("--bb-min-u", type=str, default="inf",
                        help="identical bit-burst threshold for both runs "
                             "(default 'inf' = disabled; pass a number to test BB)")
    parser.add_argument("--rs-m", type=int, default=None)
    parser.add_argument("--cf-block", type=int, default=CF_BLOCK_CANONICAL,
                        help="must be 32: v32 hard-codes the v32 CF block")
    parser.add_argument("--workdir", type=str, default=None,
                        help="directory for fresh checkpoints/certificates "
                             "(default: a new directory under the temp dir)")
    parser.add_argument("--trusted-manifest", type=str, default=None,
                        help="sha256sum-style manifest to check generated files")
    parser.add_argument("--json", type=str, default=None,
                        help="write the JSON report (canonical LF, no BOM)")
    args = parser.parse_args(argv)
    if args.digits and any(d <= 0 for d in args.digits):
        parser.error("--digits must be positive")
    if args.nodes < 1:
        parser.error("--nodes must be >= 1")

    created = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    report: dict = {
        "schema": 1,
        "tool": "audit/compare_v32_v33.py",
        "created_utc": created,
        "status": "NOT_RUN",
        "proof_bearing": False,
        "modes": {"nodes": args.mode in ("nodes", "both"),
                  "full": args.mode in ("full", "both")},
        "hardware": {
            "platform": platform.platform(),
            "processor": platform.processor(),
            "machine": platform.machine(),
            "python": sys.version.split()[0],
            "cpu_count": os.cpu_count(),
        },
        "sources": {
            "v32": _hash_entry(V32_PATH),
            "v33": _hash_entry(V33_PATH),
        },
        "pickle_loading": (
            "compare_v32_v33.py never reads checkpoint pickles; strict certify "
            "runs start from fresh directories and any checkpoint reader in "
            "the programs uses a restricted unpickler"
        ),
        "levels": {},
    }

    usable, flint_error, flint_version = detect_real_flint()
    report["flint"] = {
        "available": bool(usable),
        "version": flint_version,
        "error": flint_error,
    }
    if not usable:
        report["status"] = "NOT_RUN"
        report["blocker"] = "real python-flint/Arb unavailable: %s" % flint_error
        report["proof_bearing"] = False
        print("BLOCKED: real python-flint/Arb is unavailable: %s" % flint_error)
        print("status: NOT_RUN (no v32/v33 Arb comparison was performed)")
        if args.json:
            _write_json_lf(Path(args.json), report)
            print("wrote", args.json)
        return 2

    # Load the two programs only after real flint is present.
    m32 = _load_by_path("gd_compare_v32", V32_PATH)
    m33 = _load_by_path("gd_compare_v33", V33_PATH)
    cert_mod = _load_certificate_module()
    manifest: dict[str, str] = {}
    if args.trusted_manifest:
        manifest = cert_mod.read_sha256_manifest(Path(args.trusted_manifest))

    # Recompute source hashes with the real environment recorded.
    report["sources"] = {
        "v32": _hash_entry(V32_PATH, manifest),
        "v33": _hash_entry(V33_PATH, manifest),
    }
    report["program_versions"] = {"v32": m32.VERSION, "v33": m33.VERSION}
    if m32.VERSION != "32" or m33.VERSION != "33":
        report["status"] = "FAILED"
        report["error"] = "unexpected module VERSION values"
        if args.json:
            _write_json_lf(Path(args.json), report)
        return 1

    stamp = time.strftime("%Y%m%d_%H%M%S")
    base = Path(args.workdir) if args.workdir else Path(tempfile.gettempdir())
    run_root = base / ("gd_v32_v33_compare_%s_%d" % (stamp, os.getpid()))
    report["run_root"] = str(run_root)
    report["levels"] = {}
    overall_ok = True
    for D in args.digits:
        level: dict = {"D": int(D)}
        try:
            pl32, pl33, layout = _layout_plans(m32, m33, D, args.guard, args)
            level["parameters"] = layout
            level["plan_fields_equal"] = True
            print("D=%d: plans identical; cf_min_u=%.6f bb_min_u=%s rs_m=%d "
                  "cf_block=%d chunk=%d"
                  % (D, layout["signature"]["cf_min_u"],
                     layout["signature"]["bb_min_u"],
                     layout["signature"]["rs_m"],
                     layout["signature"]["cf_block"], layout["chunk"]),
                  flush=True)
        except Exception as exc:
            level["plan_fields_equal"] = False
            level["error"] = "%s: %s" % (type(exc).__name__, exc)
            overall_ok = False
            report["levels"][str(D)] = level
            continue
        if args.mode in ("nodes", "both"):
            try:
                level["nodes"] = compare_nodes(m32, m33, D, args.guard, args, layout)
                if not level["nodes"]["all_overlap_and_same_method"]:
                    overall_ok = False
            except Exception as exc:
                level["nodes"] = {"error": "%s: %s" % (type(exc).__name__, exc)}
                overall_ok = False
        if args.mode in ("full", "both"):
            try:
                level["full"] = compare_full(
                    m32, m33, D, args.guard, args, layout, cert_mod, manifest,
                    run_root,
                )
                if not level["full"].get("passed"):
                    overall_ok = False
            except Exception as exc:
                level["full"] = {"passed": False,
                                 "error": "%s: %s" % (type(exc).__name__, exc)}
                overall_ok = False
        report["levels"][str(D)] = level

    report["status"] = "PASS" if overall_ok else "FAILED"
    report["proof_bearing"] = bool(overall_ok)
    print("overall status:", report["status"])
    if args.json:
        _write_json_lf(Path(args.json), report)
        print("wrote", args.json)
    return 0 if overall_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
