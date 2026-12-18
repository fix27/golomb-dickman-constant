#!/usr/bin/env python3
"""Download, verify and unpack the 150,000-digit checkpoint archive.

The 9,820 checkpoint files (9,818 chunks + meta_v13.json + tuning_v32.json,
about 2.1 GB unpacked) are archived on Zenodo and are not stored in Git.
This script downloads the tar.gz from the Zenodo direct file URL recorded in
``150000/checkpoint_manifest.json``, checks its pinned SHA-256 and byte size,
and only then extracts it to ``150000/gd_rigorous_ckpt_150000/`` (or the
directory given by ``--dest``).

The archive digest is pinned in the manifest; a DOI redirect or web page is
never trusted as a substitute for the hash.

Usage:
    python scripts/download_ckpt_150000.py
    python scripts/download_ckpt_150000.py --archive /path/to/gd_rigorous_ckpt_150000.tar.gz
    python scripts/download_ckpt_150000.py --dest /path/to/150000 --force

Only the Python standard library is required (Python 3.11+).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import tarfile
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = ROOT / "150000" / "checkpoint_manifest.json"
PLACEHOLDER = "00000000"
PLACEHOLDER_ID = "10.5281/zenodo." + PLACEHOLDER


def load_manifest(path: Path = MANIFEST_PATH) -> dict:
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def sha256_file(path: Path, chunk: int = 1 << 20) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(chunk), b""):
            digest.update(block)
    return digest.hexdigest()


def human(n: float) -> str:
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if abs(n) < 1024.0 or unit == "TiB":
            return f"{n:.1f} {unit}"
        n /= 1024.0
    return f"{n:.1f} TiB"


def download_to(url: str, target: Path, expected_bytes: int, timeout: float) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name(target.name + ".part")
    if part.exists():
        part.unlink()
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "golomb-dickman-150000-downloader/1.0"},
    )
    started = time.time()
    print(f"downloading {url}")
    with urllib.request.urlopen(req, timeout=timeout) as resp, open(part, "wb") as out:
        total = int(resp.headers.get("Content-Length") or 0)
        if total and expected_bytes and total != expected_bytes:
            print(
                f"warning: server Content-Length {total} differs from pinned "
                f"size {expected_bytes}; the SHA-256 check decides",
                file=sys.stderr,
            )
        done = 0
        next_report = 64 * 1024 * 1024
        while True:
            block = resp.read(1 << 20)
            if not block:
                break
            out.write(block)
            done += len(block)
            if done >= next_report:
                rate = done / max(time.time() - started, 1e-9)
                print(f"  {human(done)}  ({rate / 1e6:.1f} MB/s)", flush=True)
                next_report += 64 * 1024 * 1024
    if expected_bytes and part.stat().st_size != expected_bytes:
        bad = part.stat().st_size
        part.unlink()
        raise RuntimeError(
            f"downloaded {bad} bytes, expected {expected_bytes}; partial file removed"
        )
    part.replace(target)


def verify_archive(path: Path, archive_meta: dict) -> str:
    if not path.is_file():
        raise RuntimeError(f"archive not found: {path}")
    size = path.stat().st_size
    expected_size = int(archive_meta["bytes"])
    if size != expected_size:
        raise RuntimeError(f"archive size is {size} bytes, expected {expected_size}")
    print(f"hashing {path} ({human(size)}) ...", flush=True)
    digest = sha256_file(path)
    expected = archive_meta["sha256"].lower()
    if digest != expected:
        raise RuntimeError(
            f"SHA-256 mismatch for {path.name}:\n  got      {digest}\n  expected {expected}"
        )
    print(f"SHA-256 OK: {digest}")
    return digest


def validate_members(tar: tarfile.TarFile, root_name: str) -> list[tarfile.TarInfo]:
    members = tar.getmembers()
    bad = []
    for m in members:
        name = m.name
        parts = Path(name).parts
        if (
            not m.isfile()
            or not parts
            or parts[0] != root_name
            or len(parts) != 2
            or ".." in parts
            or name.startswith("/")
            or "\\" in name
        ):
            bad.append(name)
    if bad:
        preview = ", ".join(bad[:5])
        raise RuntimeError(f"archive contains {len(bad)} unexpected member(s): {preview}")
    return members


def extract_archive(archive: Path, dest: Path, archive_meta: dict, manifest: dict) -> Path:
    root_name = archive_meta["root_directory"]
    target = dest / root_name
    if target.exists():
        raise RuntimeError(
            f"destination already exists: {target} (use --force to replace it)"
        )
    dest.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=".gd150000_extract_", dir=dest))
    try:
        print(f"extracting {archive.name} into {dest} ...", flush=True)
        with tarfile.open(archive, "r:gz") as tar:
            members = validate_members(tar, root_name)
            expected_files = int(archive_meta["files"])
            if len(members) != expected_files:
                raise RuntimeError(
                    f"archive has {len(members)} files, expected {expected_files}"
                )
            # Python 3.12+ supports the data filter; use it when available.
            try:
                tar.extractall(staging, members=members, filter="data")
            except TypeError:
                tar.extractall(staging, members=members)
        extracted = staging / root_name
        if not extracted.is_dir():
            raise RuntimeError("archive root directory missing after extraction")
        actual = sorted(p.name for p in extracted.iterdir())
        if len(actual) != int(archive_meta["files"]):
            raise RuntimeError(
                f"extracted {len(actual)} files, expected {archive_meta['files']}"
            )
        chunks = [n for n in actual if n.startswith("c_") and n.endswith(".pkl")]
        if len(chunks) != int(archive_meta["chunks"]):
            raise RuntimeError(
                f"extracted {len(chunks)} chunk files, expected {archive_meta['chunks']}"
            )
        for name, info in manifest.get("files", {}).items():
            fp = extracted / name
            if not fp.is_file():
                raise RuntimeError(f"missing expected file after extraction: {name}")
            got = sha256_file(fp)
            if got != info["sha256"].lower():
                raise RuntimeError(f"SHA-256 mismatch for extracted {name}: {got}")
            if fp.stat().st_size != int(info["bytes"]):
                raise RuntimeError(f"size mismatch for extracted {name}")
        os.replace(extracted, target)
        return target
    finally:
        shutil.rmtree(staging, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Download, verify and unpack the 150,000-digit checkpoint archive."
    )
    parser.add_argument(
        "--archive",
        type=Path,
        default=None,
        help="use an already downloaded archive instead of downloading it",
    )
    parser.add_argument(
        "--url",
        default=None,
        help="override the download URL from the manifest",
    )
    parser.add_argument(
        "--dest",
        type=Path,
        default=ROOT / "150000",
        help="directory where gd_rigorous_ckpt_150000/ is created (default: <repo>/150000)",
    )
    parser.add_argument(
        "--keep-archive",
        action="store_true",
        help="keep a freshly downloaded archive in --dest instead of deleting it",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="replace an existing gd_rigorous_ckpt_150000/ directory",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=120.0,
        help="network read timeout in seconds (default: 120)",
    )
    args = parser.parse_args(argv)

    manifest = load_manifest()
    archive_meta = manifest["archive"]
    dest = args.dest.resolve()
    target = dest / archive_meta["root_directory"]
    if target.exists():
        if not args.force:
            print(f"checkpoint already exists: {target}", file=sys.stderr)
            print("use --force to replace it, or run the tests against it.", file=sys.stderr)
            return 1
        if target.is_dir():
            shutil.rmtree(target)
        else:
            target.unlink()

    temp_archive: Path | None = None
    try:
        if args.archive is not None:
            archive = args.archive.resolve()
            if not archive.is_file():
                raise RuntimeError(f"archive not found: {archive}")
        else:
            url = args.url or archive_meta["url"]
            if PLACEHOLDER in url or PLACEHOLDER in str(archive_meta.get("doi", "")):
                raise RuntimeError(
                    "the Zenodo DOI/URL is still a placeholder in "
                    "150000/checkpoint_manifest.json; download the archive "
                    "manually and pass --archive, or pass --url with the direct URL"
                )
            dest.mkdir(parents=True, exist_ok=True)
            archive = dest / archive_meta["filename"]
            if args.keep_archive:
                download_to(url, archive, int(archive_meta["bytes"]), args.timeout)
            else:
                fd, tmp_name = tempfile.mkstemp(
                    prefix="gd150000_", suffix=".tar.gz", dir=str(dest)
                )
                os.close(fd)
                temp_archive = Path(tmp_name)
                temp_archive.unlink()
                download_to(url, temp_archive, int(archive_meta["bytes"]), args.timeout)
                archive = temp_archive

        verify_archive(archive, archive_meta)
        target = extract_archive(archive, dest, archive_meta, manifest)
        print(f"OK: checkpoint unpacked to {target}")
        print(f"  files: {archive_meta['files']} ({archive_meta['chunks']} chunks, {archive_meta['nodes']} nodes)")
        cert = ROOT / "150000" / "golomb_dickman_150000_certified.txt"
        print(f"  next: python verification/audit_chunks.py --ckpt {target} --cert {cert}")
        return 0
    except (RuntimeError, OSError, urllib.error.URLError, tarfile.TarError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    finally:
        if temp_archive is not None and temp_archive.exists() and not args.keep_archive:
            try:
                temp_archive.unlink()
            except OSError:
                pass


if __name__ == "__main__":
    raise SystemExit(main())
