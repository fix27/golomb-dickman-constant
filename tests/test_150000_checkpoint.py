"""Integrity and structure tests for the unpacked 150,000-digit checkpoint.

The checkpoint directory is not stored in Git (it is ~2.1 GB and is archived
on Zenodo).  When it is absent the checkpoint-specific tests are skipped with
an explicit message; download it with ``python scripts/download_ckpt_150000.py``
or point ``GD_150000_CKPT`` at an unpacked copy.

The full structural and exact-sum audit is delegated to the repository's
``verification/audit_chunks.py``, which reads pickles through the restricted
loader, checks the 9,818 chunks tile the node range without gaps, and
recomputes B and C from the stored integer interval sums.

Run with the standard library:

    python -m unittest tests.test_150000_checkpoint -v
    set GD_150000_CKPT=C:\\path\\to\\gd_rigorous_ckpt_150000   (Windows)
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CERT = ROOT / "150000" / "golomb_dickman_150000_certified.txt"
PRODUCER = ROOT / "150000" / "golomb_dickman_32.py"
MANIFEST = ROOT / "150000" / "checkpoint_manifest.json"
DIGITS_100K = ROOT / "golomb_dickman_100000_digits.txt"

sys.path.insert(0, str(ROOT / "verification"))
import audit_chunks  # noqa: E402

EXPECTED = {
    "D": 150000,
    "G": 30,
    "S": 498486,
    "Ebits": 498422,
    "EGbits": 723411,
    "K_L": 477148,
    "K_R": 504576,
    "h": "2.527411652408773e-05",
    "chunks": 9818,
    "nodes": 981725,
    "chunk_size": 100,
    "B": 1,
    "C": 26015314799552944,
    "archive_bytes": 2231567879,
    "archive_sha256": "6455e6b9bef0aa5880e8f4ee0141305f8f8dc4ee3cc00206eafb994c70ae2948",
    "cert_sha256": "e33af2903fbf84933cd8362745f724a71e11536c1161c7853526e1095d13cbe9",
    "producer_sha256": "1bad8d4870bffd6caf29df62b20bdeb571aedc8646cd8ed51f1b80b5214865b3",
    "digits_sha256_with_lf": "58d31c421debba20cc95b1984ff7bf6e9ba94f9ad7a1e7e4537bbf241b10b2da",
    "prefix_100000_sha256_with_lf": "3b208a1177a78cb5838842992ae5d760d6e8c0d22580bec0335aaa196ac45952",
    "prefix_75000_sha256_with_lf": "0c5f2b212eb5fd25b1def672226f65f46b97d44c5e371c5db10ab1cef9b468aa",
}


def find_checkpoint() -> Path | None:
    candidates: list[Path] = []
    env = os.environ.get("GD_150000_CKPT")
    if env:
        candidates.append(Path(env))
    candidates.append(ROOT / "150000" / "gd_rigorous_ckpt_150000")
    for candidate in candidates:
        if (candidate / "meta_v13.json").is_file():
            return candidate
    return None


def read_certificate() -> dict[str, object]:
    raw = CERT.read_bytes()
    lines = raw.split(b"\n")
    m = re.fullmatch(rb"# S=(\d+) lam_lo=(\d+)", lines[1])
    if m is None:
        raise AssertionError("line 2 does not match '# S=... lam_lo=...'")
    m2 = re.fullmatch(rb"# lam_hi=(\d+)", lines[2])
    if m2 is None:
        raise AssertionError("line 3 does not match '# lam_hi=...'")
    line4 = lines[3].decode("ascii")
    if not line4.startswith("0."):
        raise AssertionError("line 4 does not start with '0.'")
    digits = line4[2:]
    return {
        "raw": raw,
        "S": int(m.group(1)),
        "lam_lo": int(m.group(2)),
        "lam_hi": int(m2.group(1)),
        "digits": digits,
    }


class CertificateAndManifestTests(unittest.TestCase):
    """Checks that do not require the unpacked checkpoint directory."""

    @classmethod
    def setUpClass(cls) -> None:
        sys.set_int_max_str_digits(1_000_000)
        cls.cert = read_certificate()
        cls.manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))

    def test_certificate_endpoint_arithmetic(self) -> None:
        c = self.cert
        self.assertEqual(c["S"], EXPECTED["S"])
        self.assertEqual(len(c["digits"]), EXPECTED["D"])
        self.assertTrue(c["digits"].isdigit())
        self.assertLess(0, c["lam_lo"])
        self.assertLess(c["lam_lo"], c["lam_hi"])
        scale = 10 ** EXPECTED["D"]
        lo = (c["lam_lo"] * scale) >> EXPECTED["S"]
        hi = (c["lam_hi"] * scale) >> EXPECTED["S"]
        self.assertEqual(lo, hi)
        self.assertEqual(str(lo).zfill(EXPECTED["D"]), c["digits"])
        self.assertEqual(
            hashlib.sha256(c["raw"]).hexdigest(), EXPECTED["cert_sha256"]
        )

    def test_prefixes_and_digit_hashes(self) -> None:
        digits = self.cert["digits"]
        self.assertEqual(
            hashlib.sha256((digits + "\n").encode("ascii")).hexdigest(),
            EXPECTED["digits_sha256_with_lf"],
        )
        self.assertEqual(
            hashlib.sha256((digits[:100000] + "\n").encode("ascii")).hexdigest(),
            EXPECTED["prefix_100000_sha256_with_lf"],
        )
        self.assertEqual(
            hashlib.sha256((digits[:75000] + "\n").encode("ascii")).hexdigest(),
            EXPECTED["prefix_75000_sha256_with_lf"],
        )
        trusted_100k = DIGITS_100K.read_text(encoding="ascii").strip()
        self.assertEqual(digits[:100000], trusted_100k)

    def test_producer_hash_matches_manifest(self) -> None:
        digest = hashlib.sha256(PRODUCER.read_bytes()).hexdigest()
        self.assertEqual(digest, EXPECTED["producer_sha256"])

    def test_archive_manifest_is_pinned(self) -> None:
        archive = self.manifest["archive"]
        self.assertEqual(archive["bytes"], EXPECTED["archive_bytes"])
        self.assertEqual(archive["sha256"], EXPECTED["archive_sha256"])
        self.assertEqual(archive["files"], 9820)
        self.assertEqual(archive["chunks"], EXPECTED["chunks"])
        self.assertEqual(archive["nodes"], EXPECTED["nodes"])
        self.assertEqual(archive["index_range"], [-477148, 504576])
        self.assertEqual(archive["chunk_size"], EXPECTED["chunk_size"])
        self.assertEqual(self.manifest["digits"], EXPECTED["D"])
        files = self.manifest["files"]
        self.assertEqual(files["meta_v13.json"]["bytes"], 672)
        self.assertEqual(files["tuning_v32.json"]["bytes"], 193)


class CheckpointStructureTests(unittest.TestCase):
    """Checks on an unpacked gd_rigorous_ckpt_150000 directory."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.ckpt = find_checkpoint()
        if cls.ckpt is None:
            raise unittest.SkipTest(
                "gd_rigorous_ckpt_150000 not found; run "
                "python scripts/download_ckpt_150000.py or set GD_150000_CKPT"
            )
        cls.meta = json.loads((cls.ckpt / "meta_v13.json").read_text(encoding="utf-8"))
        cls.tuning = json.loads(
            (cls.ckpt / "tuning_v32.json").read_text(encoding="utf-8")
        )

    def test_metadata_matches_plan_and_producer(self) -> None:
        meta = self.meta
        self.assertEqual(meta["schema"], 13)
        self.assertEqual(meta["format"], "gd-checkpoint-v13")
        self.assertEqual(meta["program_version"], "32")
        self.assertEqual(meta["chunk"], EXPECTED["chunk_size"])
        self.assertEqual(meta["rs_m"], 64)
        self.assertIs(meta["precision_ladder"], True)
        self.assertEqual(meta["ladder_max_relax_bits"], 48)
        params = meta["parameters"]
        for key in ("D", "G", "S", "Ebits", "EGbits", "K_L", "K_R", "h"):
            self.assertEqual(str(params[key]), str(EXPECTED[key]), key)
        self.assertEqual(meta["source_sha256"], EXPECTED["producer_sha256"])
        self.assertEqual(meta["python_flint"], "0.9.0")
        self.assertIn("3.14.6", meta["python"])
        self.assertEqual(self.tuning["D"], EXPECTED["D"])
        self.assertEqual(self.tuning["G"], EXPECTED["G"])
        self.assertEqual(self.tuning["bb_min_u"], 300.0)
        self.assertEqual(self.tuning["cf_min_u"], 138500.0)
        self.assertEqual(self.tuning["h"], EXPECTED["h"])
        self.assertEqual(self.tuning["source_sha256"], EXPECTED["producer_sha256"])

    def test_file_set_matches_archive_manifest(self) -> None:
        files = sorted(p for p in self.ckpt.iterdir() if p.is_file())
        dirs = [p for p in self.ckpt.iterdir() if p.is_dir()]
        self.assertEqual(dirs, [])
        self.assertEqual(len(files), 9820)
        names = [p.name for p in files]
        chunks = sorted(n for n in names if n.startswith("c_") and n.endswith(".pkl"))
        others = sorted(set(names) - set(chunks))
        self.assertEqual(others, ["meta_v13.json", "tuning_v32.json"])
        self.assertEqual(len(chunks), EXPECTED["chunks"])
        indices = sorted(int(n[2:-4]) for n in chunks)
        self.assertEqual(indices, list(range(-477148, 504577, 100)))
        total = sum(p.stat().st_size for p in files)
        self.assertEqual(total, 2250533944)
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
        for name, info in manifest["files"].items():
            raw = (self.ckpt / name).read_bytes()
            self.assertEqual(len(raw), info["bytes"])
            self.assertEqual(hashlib.sha256(raw).hexdigest(), info["sha256"])

    def test_exact_chunk_audit_passes(self) -> None:
        report = audit_chunks.audit(self.ckpt, CERT, 40)
        self.assertEqual(report["verdict"], "PASS")
        self.assertEqual(report["digits"], EXPECTED["D"])
        self.assertEqual(report["scale_bits"], EXPECTED["S"])
        self.assertEqual(report["chunks"], EXPECTED["chunks"])
        self.assertEqual(report["nodes"], EXPECTED["nodes"])
        self.assertEqual(report["index_range"], [-477148, 504576])
        self.assertEqual(report["index_range_half_open"], [-477148, 504577])
        self.assertEqual(report["gaps"], 0)
        self.assertEqual(report["step"]["numerator"], 27789185)
        self.assertEqual(report["step"]["denominator"], 2 ** 40)
        self.assertEqual(report["B"], EXPECTED["B"])
        self.assertEqual(report["C"], EXPECTED["C"])
        self.assertEqual(report["chunk_width"], report["certificate_width"])
        plan = report["plan"]
        self.assertTrue(plan["meta_v13"])
        self.assertTrue(plan["h_checked"])
        self.assertEqual(plan["K_L"], EXPECTED["K_L"])
        self.assertEqual(plan["K_R"], EXPECTED["K_R"])
        self.assertEqual(plan["h"], EXPECTED["h"])


if __name__ == "__main__":
    unittest.main()
