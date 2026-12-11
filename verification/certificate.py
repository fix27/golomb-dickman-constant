#!/usr/bin/env python3
"""Shared certificate-verification core (single implementation).

This module is the canonical Level-A implementation.  It is imported by both
``verification/verify_certificate.py`` (the standalone CLI) and by
``golomb_dickman_29.py verify-certificate`` (the main program's CLI), so there
is exactly one code path that parses, checks and hashes a certificate.

Moving the logic here does not change it: the arithmetic, the checks and the
hash semantics are the ones already audited in ``verify_certificate.py``.  The
standalone script keeps its command-line interface and output format.

The certificate is a four-line text file:

    # comment
    # S=<bits> lam_lo=<integer>
    # lam_hi=<integer>
    0.<D digits>

The checks below, using only the standard library and exact integers:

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
    # standalone CLI (thin wrapper around this module)
    python verification/verify_certificate.py --cert ../50000/golomb_dickman_50000_certified.txt

    # main program CLI
    python golomb_dickman_29.py verify-certificate --cert ../50000/golomb_dickman_50000_certified.txt

    # from Python
    from certificate import verify_certificate
    report = verify_certificate(".../golomb_dickman_50000_certified.txt",
                                sha256_manifest="../50000/SHA256SUMS.txt")
"""

from __future__ import annotations

import hashlib
import re
import sys
import tempfile
from pathlib import Path

if hasattr(sys, "set_int_max_str_digits"):
    sys.set_int_max_str_digits(1_000_000)

KNOWN_PREFIX = (
    "6243299885435508709929363831008372441796426201805292869735519024"
    "95638088855113254462460276195539868869"
)


def _configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


class CheckError(Exception):
    pass


def fail(message: str) -> None:
    raise CheckError(message)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


HEX64 = re.compile(r"^[0-9a-f]{64}$")


def read_sha256_manifest(path: Path) -> dict[str, str]:
    """Parse a ``sha256sum``-style manifest into {file name: hex digest}.

    Lines are ``<hex>  <name>`` (or ``<hex> *<name>`` for binary mode).
    Blank lines and ``#`` comments are ignored; a malformed line is an error,
    because a silently truncated manifest would make a file look unverified.
    """
    entries: dict[str, str] = {}
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        parts = stripped.split(None, 1)
        if len(parts) != 2:
            fail(f"{path.name} line {number}: expected '<sha256>  <file>'")
        digest, name = parts[0].strip().lower(), parts[1].strip()
        if name.startswith("*"):
            name = name[1:]
        if not HEX64.match(digest):
            fail(f"{path.name} line {number}: {digest!r} is not a SHA-256 digest")
        # Manifests are written relative to their own directory; match on the
        # base name so that --cert with an absolute path still works.
        entries[Path(name).name] = digest
    return entries


def fingerprint(
    path: Path, pinned: dict[str, str], manifest: dict[str, str]
) -> dict[str, object]:
    """Compute a file hash and compare it with a trusted reference, if any."""
    digest = sha256_file(path)
    trusted = None
    source = None
    if path.name in manifest:
        trusted, source = manifest[path.name], "manifest"
    elif path.name in pinned:
        trusted, source = pinned[path.name], "--sha256"
    if trusted is None:
        return {
            "sha256": digest,
            "status": "UNVERIFIED",
            "trusted": None,
            "source": None,
        }
    if digest != trusted:
        fail(
            f"{path.name}: SHA-256 mismatch "
            f"(trusted {trusted} from {source}, got {digest})"
        )
    return {
        "sha256": digest,
        "status": "MATCH",
        "trusted": trusted,
        "source": source,
    }


def read_decimal_reference(path: Path) -> str:
    """Read a reference digit file tolerantly (CRLF is fine for --compare)."""
    try:
        text = path.read_bytes().decode("ascii")
    except OSError as exc:
        fail(f"{path.name}: cannot read ({exc})")
    except UnicodeDecodeError as exc:
        fail(f"{path.name}: not plain ASCII ({exc})")
    normalized = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not normalized.isdigit():
        fail(f"{path.name}: not a decimal digit string")
    return normalized


def write_report(path: Path, text: str) -> Path:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
        return path
    except OSError as exc:
        fallback = Path(tempfile.gettempdir()) / path.name
        fallback.write_text(text, encoding="utf-8", newline="\n")
        print(f"note: cannot write {path} ({exc}); saved {fallback}", file=sys.stderr)
        return fallback


def read_ascii_lf(path: Path) -> str:
    raw = path.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        fail(f"{path.name}: UTF-8 BOM is not allowed")
    if b"\x00" in raw:
        fail(f"{path.name}: NUL byte found")
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError as exc:
        fail(f"{path.name}: not plain ASCII ({exc})")
    if "\r" in text:
        fail(f"{path.name}: contains CR (canonical form is LF only)")
    return text


def parse_certificate(path: Path) -> tuple[int, int, int, str]:
    lines = read_ascii_lf(path).splitlines()
    if len(lines) < 4:
        fail(f"{path.name}: expected at least 4 lines, found {len(lines)}")

    first = lines[0]
    match_s = re.search(r"\bS=(\d+)\b", lines[1])
    match_lo = re.search(r"\blam_lo=(\d+)\b", lines[1])
    match_hi = re.search(r"\blam_hi=(\d+)\b", lines[2])
    if not (match_s and match_lo and match_hi):
        fail(f"{path.name}: cannot parse S, lam_lo or lam_hi")

    scale_bits = int(match_s.group(1))
    lam_lo = int(match_lo.group(1))
    lam_hi = int(match_hi.group(1))

    if not (0 < lam_lo < lam_hi):
        fail(f"{path.name}: expected 0 < lam_lo < lam_hi")

    digits_line = lines[3].strip()
    if not digits_line.startswith("0."):
        fail(f"{path.name}: fourth line must start with '0.'")
    digits = digits_line[2:]
    if not digits.isdigit():
        fail(f"{path.name}: digit line contains a non-digit character")

    # The filename usually carries the digit count; use it as a cross-check.
    match_name = re.search(r"(\d{4,})", path.name)
    if match_name and int(match_name.group(1)) != len(digits):
        fail(
            f"{path.name}: filename says {match_name.group(1)} digits, "
            f"certificate has {len(digits)}"
        )
    if not (len(digits) * 3 < scale_bits < len(digits) * 4):
        fail(f"{path.name}: S={scale_bits} is implausible for D={len(digits)}")
    if not (lam_lo.bit_length() >= scale_bits - 1):
        fail(f"{path.name}: lam_lo is not on the expected scale")

    return scale_bits, lam_lo, lam_hi, digits


def strict_parse_certificate(path) -> dict[str, object]:
    """Parse and fully validate a certificate; return a dict.

    Applies the structural checks of :func:`parse_certificate` and the
    mathematical consistency required by ``lean/OPEN_ITEMS.md`` item 7:

      * 0 < lam_lo < lam_hi (in :func:`parse_certificate`);
      * a = floor(10^D * lam_lo / 2^S) == b = floor(10^D * lam_hi / 2^S);
      * digits == str(a).zfill(D);
      * (lam_hi - lam_lo) * 10^D < 2^S, so the width is below one unit in the
        D-th decimal place.

    Raises :class:`CheckError` on any violation.  This is the parser used by
    ``golomb_dickman_29.py replay`` and ``verify-certificate``, so a
    structurally valid but mathematically inconsistent certificate is rejected.
    """
    cert_path = Path(path)
    scale_bits, lam_lo, lam_hi, digits = parse_certificate(cert_path)
    D = len(digits)
    scale = 10**D
    lower = (lam_lo * scale) >> scale_bits
    upper = (lam_hi * scale) >> scale_bits
    if lower != upper:
        fail(f"{cert_path.name}: interval crosses a decimal boundary")
    proven = str(lower).zfill(D)
    if proven != digits:
        fail(f"{cert_path.name}: digits are not floor(10^D * lam_lo / 2^S)")
    if (lam_hi - lam_lo) * scale >= (1 << scale_bits):
        fail(
            f"{cert_path.name}: width is not below one unit in the "
            f"D-th decimal place"
        )
    return {
        "path": str(cert_path),
        "D": D,
        "S": scale_bits,
        "lam_lo": lam_lo,
        "lam_hi": lam_hi,
        "digits": digits,
    }


def decimal_position(width: int, scale_bits: int) -> tuple[int, str]:
    """k and mantissa with width >= 10^-k, using exact integer comparisons."""
    two_s = 1 << scale_bits
    low, high = 0, scale_bits
    while low < high:
        mid = (low + high) // 2
        if width * 10**mid >= two_s:
            high = mid
        else:
            low = mid + 1
    k = low
    milli = (width * 10**k * 1000) // two_s
    whole, frac = divmod(milli, 1000)
    if whole < 1 or whole > 9:
        fail("internal: mantissa out of range")
    return k, f"{whole}.{frac:03d}"


def check_bfile(path: Path, digits: str) -> int:
    text = read_ascii_lf(path)
    if "\t" in text:
        fail(f"{path.name}: b-file contains a tab character")
    if not text.endswith("\n\n"):
        fail(f"{path.name}: b-file does not end with a blank line")
    terms = 0
    for line_number, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped:
            continue
        parts = stripped.split()
        if len(parts) != 2:
            fail(f"{path.name} line {line_number}: expected 'n value', got {line!r}")
        try:
            index, value = int(parts[0]), int(parts[1])
        except ValueError:
            fail(f"{path.name} line {line_number}: non-integer term")
        if index != terms:
            fail(f"{path.name}: index {index} at position {terms}")
        if terms >= len(digits):
            fail(f"{path.name}: more than {len(digits)} terms")
        if value != int(digits[terms]):
            fail(f"{path.name}: term a({index}) does not match the digit string")
        terms += 1
    if terms != len(digits):
        fail(f"{path.name}: {terms} terms, expected {len(digits)}")
    return terms


def common_prefix(a: str, b: str) -> int:
    limit = min(len(a), len(b))
    index = 0
    while index < limit and a[index] == b[index]:
        index += 1
    return index


def verify(
    cert_path: Path,
    digits_path: Path | None,
    bfile_path: Path | None,
    compare_path: Path | None,
    pinned: dict[str, str],
    manifest: dict[str, str] | None = None,
) -> dict[str, object]:
    manifest = manifest or {}
    scale_bits, lam_lo, lam_hi, cert_digits = parse_certificate(cert_path)
    D = len(cert_digits)

    scale = 10**D
    lower = (lam_lo * scale) >> scale_bits
    upper = (lam_hi * scale) >> scale_bits
    if lower != upper:
        fail("the certified interval crosses a decimal boundary")

    proven = str(lower).zfill(D)
    if proven != cert_digits:
        fail("certificate digits are not floor(10^D * lam_lo / 2^S)")

    hashes: dict[str, dict[str, object]] = {
        "certificate": fingerprint(cert_path, pinned, manifest)
    }

    standalone = None
    if digits_path is not None:
        standalone = read_ascii_lf(digits_path).strip()
        if standalone != cert_digits:
            fail(f"{digits_path.name}: digits do not match the certificate")
        hashes["digits"] = fingerprint(digits_path, pinned, manifest)

    width = lam_hi - lam_lo
    if width * scale >= (1 << scale_bits):
        fail("interval width is not smaller than one unit in the D-th decimal place")
    k, mantissa = decimal_position(width, scale_bits)
    guard_digits = k - 1 - D

    terms = None
    if bfile_path is not None:
        terms = check_bfile(bfile_path, cert_digits)
        hashes["bfile"] = fingerprint(bfile_path, pinned, manifest)

    prefix_oeis = cert_digits[: len(KNOWN_PREFIX)] if D >= len(KNOWN_PREFIX) else None
    if prefix_oeis is not None and prefix_oeis != KNOWN_PREFIX:
        fail("first 102 digits do not match OEIS A084945")

    comparison = None
    if compare_path is not None:
        reference = read_decimal_reference(compare_path)
        matched = common_prefix(cert_digits, reference)
        comparison = {
            "file": str(compare_path),
            "reference_digits": len(reference),
            "common_prefix": matched,
        }
        if matched < min(len(reference), D):
            fail(
                f"digits disagree with {compare_path.name} after {matched} digits"
            )

    return {
        "digits": D,
        "scale_bits": scale_bits,
        "width_mantissa": mantissa,
        "width_exponent": -k,
        "guard_digits": guard_digits,
        "b_file_terms": terms,
        "oeis_prefix_checked": prefix_oeis is not None,
        "comparison": comparison,
        "sha256": hashes,
        "sha256_verified": all(
            entry["status"] == "MATCH" for entry in hashes.values()
        ),
        "verdict": "PASS",
    }


def verify_certificate(
    cert,
    digits_file=None,
    bfile=None,
    compare=None,
    sha256=None,
    sha256_manifest=None,
    autodetect=True,
) -> dict[str, object]:
    """High-level entry point shared by both CLIs.

    ``sha256`` is a list of ``NAME=HEX`` strings; ``sha256_manifest`` is a
    sha256sum-style manifest.  When ``digits_file`` / ``bfile`` are omitted and
    ``autodetect`` is true, a sibling ``*_digits.txt`` / ``b084945.txt`` is used
    if it exists.  Raises :class:`CheckError` on any failure.
    """
    cert_path = Path(cert)
    pinned: dict[str, str] = {}
    for item in sha256 or []:
        if "=" not in item:
            fail(f"--sha256 expects NAME=HEX, got {item!r}")
        name, value = item.split("=", 1)
        pinned[name] = value.strip().lower()

    manifest: dict[str, str] = {}
    if sha256_manifest is not None:
        manifest = read_sha256_manifest(Path(sha256_manifest))
        if not manifest:
            fail(f"{sha256_manifest}: manifest has no entries")

    digits_path = Path(digits_file) if digits_file is not None else None
    bfile_path = Path(bfile) if bfile is not None else None
    if autodetect and digits_path is None:
        candidate = cert_path.with_name(
            cert_path.name.replace("_certified", "_digits")
        )
        digits_path = candidate if candidate.is_file() else None
    if autodetect and bfile_path is None:
        candidate = cert_path.with_name("b084945.txt")
        bfile_path = candidate if candidate.is_file() else None

    return verify(
        cert_path,
        digits_path,
        bfile_path,
        Path(compare) if compare is not None else None,
        pinned,
        manifest,
    )


__all__ = [
    "CheckError",
    "KNOWN_PREFIX",
    "fail",
    "sha256_file",
    "read_sha256_manifest",
    "fingerprint",
    "read_decimal_reference",
    "read_ascii_lf",
    "parse_certificate",
    "strict_parse_certificate",
    "decimal_position",
    "check_bfile",
    "common_prefix",
    "verify",
    "verify_certificate",
    "write_report",
    "_configure_stdio",
]
