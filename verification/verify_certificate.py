#!/usr/bin/env python3
"""Level A for any digit count: verify a Golomb-Dickman interval certificate.

The certificate is a four-line text file:

    # comment
    # S=<bits> lam_lo=<integer>
    # lam_hi=<integer>
    0.<D digits>

This script checks, using only the standard library and exact integers:

 1. the certificate is plain ASCII with LF endings and no BOM;
 2. 0 < lam_lo < lam_hi and S is on the scale implied by D;
 3. floor(10^D lam_lo / 2^S) == floor(10^D lam_hi / 2^S), i.e. the
    interval does not cross a decimal cell;
 4. the fourth line equals that common value, and the standalone digits
    file equals it as well;
 5. (lam_hi - lam_lo) * 10^D < 2^S, i.e. the width is below one unit in
    the D-th decimal place; the guaranteed guard digits are reported;
 6. an optional b-file has exactly D terms, n = 0..D-1, each equal to the
    corresponding digit, LF only, trailing blank line;
 7. the first 102 digits equal the published prefix of OEIS A084945;
 8. optionally, the digits agree with a reference file (prefix comparison);
 9. the SHA-256 of each input reached by the check is *computed*, and, when a
    trusted reference is supplied (``--sha256 NAME=HEX`` or
    ``--sha256-manifest FILE``), the computed value is reported as ``MATCH``
    or a mismatch.  Without a reference the hash is reported as
    ``computed`` / ``UNVERIFIED``; this script never prints ``OK`` for a
    hash it cannot compare.  Because checks fail fast, a later input may not
    be hashed if an earlier check already failed.

It does not prove that lambda lies in the interval; that is the content of
the producing computation and of the mathematical audit.

Usage
-----
    python verify_certificate.py --cert ../50000/golomb_dickman_50000_certified.txt
    python verify_certificate.py --cert ... --bfile ... --compare ../40000/golomb_dickman_40000_digits.txt
    python verify_certificate.py --cert ... --sha256-manifest ../50000/SHA256SUMS.txt
    python verify_certificate.py --cert ... --sha256 golomb_dickman_50000_certified.txt=76f4... --json report.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from certificate import (
    KNOWN_PREFIX,
    CheckError,
    fail,
    sha256_file,
    read_sha256_manifest,
    fingerprint,
    read_decimal_reference,
    write_report,
    read_ascii_lf,
    parse_certificate,
    decimal_position,
    check_bfile,
    common_prefix,
    verify,
    _configure_stdio,
)


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    parser = argparse.ArgumentParser(
        description="Verify a Golomb-Dickman interval certificate (any digit count)."
    )
    parser.add_argument("--cert", type=Path, required=True, help="certificate file")
    parser.add_argument("--digits-file", type=Path, default=None, help="standalone digits file")
    parser.add_argument("--bfile", type=Path, default=None, help="OEIS b-file to check")
    parser.add_argument("--compare", type=Path, default=None, help="reference digits file")
    parser.add_argument(
        "--sha256",
        action="append",
        default=[],
        metavar="NAME=HEX",
        help="pinned SHA-256 for an input file name (repeatable)",
    )
    parser.add_argument(
        "--sha256-manifest",
        type=Path,
        default=None,
        help="sha256sum-style manifest used as the trusted reference "
             "(e.g. ../50000/SHA256SUMS.txt)",
    )
    parser.add_argument("--json", type=Path, default=None, help="write a JSON report")
    parser.add_argument("--quiet", action="store_true", help="print only the verdict")
    args = parser.parse_args(argv)

    pinned: dict[str, str] = {}
    for item in args.sha256:
        if "=" not in item:
            print(f"FAIL: --sha256 expects NAME=HEX, got {item!r}", file=sys.stderr)
            return 2
        name, value = item.split("=", 1)
        pinned[name] = value.strip().lower()

    manifest: dict[str, str] = {}
    if args.sha256_manifest is not None:
        try:
            manifest = read_sha256_manifest(args.sha256_manifest)
        except (OSError, CheckError) as exc:
            print(f"FAIL: {exc}", file=sys.stderr)
            return 2
        if not manifest:
            print(
                f"FAIL: {args.sha256_manifest}: manifest has no entries",
                file=sys.stderr,
            )
            return 2

    cert_path = args.cert
    digits_path = args.digits_file
    bfile_path = args.bfile
    if digits_path is None:
        candidate = cert_path.with_name(cert_path.name.replace("_certified", "_digits"))
        digits_path = candidate if candidate.is_file() else None
    if bfile_path is None:
        candidate = cert_path.with_name("b084945.txt")
        bfile_path = candidate if candidate.is_file() else None

    try:
        report = verify(
            cert_path, digits_path, bfile_path, args.compare, pinned, manifest
        )
    except CheckError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1

    if not args.quiet:
        print(f"OK: {report['digits']} digits certified (interval arithmetic)")
        print(f"  certificate: {cert_path}")
        print(f"  scale: lam_lo/2^{report['scale_bits']} .. lam_hi/2^{report['scale_bits']}")
        print(
            f"  width: {report['width_mantissa']} x 10^{report['width_exponent']}"
            f"  ({report['guard_digits']} guard digits)"
        )
        if report["b_file_terms"] is not None:
            print(f"  b-file: {report['b_file_terms']} terms")
        else:
            print("  b-file: not provided (skipped)")
        print(f"  OEIS prefix: {'checked' if report['oeis_prefix_checked'] else 'skipped'}")
        if report["comparison"] is not None:
            comp = report["comparison"]
            print(
                f"  compared with {comp['file']}: "
                f"{comp['common_prefix']} leading digits agree"
            )
        print("  SHA-256:")
        names = {
            "certificate": cert_path,
            "digits": digits_path,
            "bfile": bfile_path,
        }
        for role, entry in report["sha256"].items():
            path = names.get(role)
            label = path.name if path is not None else role
            if entry["status"] == "MATCH":
                note = f"MATCH ({entry['source']})"
            else:
                note = "computed, UNVERIFIED (no trusted reference)"
            print(f"    {entry['sha256']}  {label}  {note}")
        if not report["sha256_verified"]:
            print(
                "  note: the hashes above were computed but not compared with a"
            )
            print(
                "        trusted reference; pass --sha256-manifest or --sha256"
            )

    if args.json is not None:
        write_report(args.json, json.dumps(report, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
