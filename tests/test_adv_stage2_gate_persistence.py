"""Adversarial regression tests: artifact evidence commitment must persist past stage 2.

Charter category: SQLite state-gate / promotion invariant (store-tx shard).

Bug under attack (``src/srsmem/store.py``, ``Store.validate()``): the
artifact-existence and ``artifact_sha256``-match checks sat behind
``if need == stage2 and f["status"] != stage2:``, so they fired only when the
promotion TARGET was stage 2 itself.  Every later forward promotion — security
``disclosed``/``fixed``, engineering ``approved``/``shipped`` — silently
skipped them, letting a finding whose artifact was replaced (or deleted)
after certification climb all the way to a terminal status while its declared
``artifact_sha256`` no longer commits to the bytes on disk.

The blocking tests below FAIL against unmodified worktree HEAD and pass once
the checks run for every target with ``need in need_s2``.  The last two tests
are scope guards proving the fix does not over-block: an intact artifact must
still reach the terminal status, and a byte change must stay promotion-safe
when no ``artifact_sha256`` commitment was ever declared.
"""

import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from srsmem.store import GateError, Store


def _sec_setup(tmp: Path):
    eng_dir = tmp / "sec-ladder"
    eng_dir.mkdir(parents=True)
    ev = eng_dir / "trial.log"
    ev.write_text("MARKER=TERM_GATE_OK status=200\n", encoding="utf-8")
    poc = eng_dir / "poc.py"
    poc.write_text("print('repro')\n", encoding="utf-8")
    art = eng_dir / "artifact.txt"
    art.write_text("MARKER=TERM_GATE_OK\n", encoding="utf-8")
    store = Store(eng_dir / "store.sqlite")
    store.init_engagement("sec-ladder", domain="security", target="Ladder App", min_trials=2)
    fid = store.add_finding(
        "sec-ladder",
        title="Export endpoint leaks records",
        component="api",
        category="CAT-AUTH",
        severity="high",
        classification="dynamic",
        source_ref="api/export.py:42",
        context_model="unauthenticated caller",
        preconditions="default config",
        description="Calling export returns `MARKER=TERM_GATE_OK` without a session.",
        impact="Exposes records.",
        poc_path=str(poc),
        artifact_path=str(art),
        artifact_sha256=hashlib.sha256(art.read_bytes()).hexdigest(),
    )
    for t in (1, 2):
        store.add_trial("sec-ladder", fid, group_name="g1", trial=t,
                        result="verified_dynamic", evidence_path=str(ev))
    return store, eng_dir, art, fid


def _eng_setup(tmp: Path, *, declare_hash: bool = True):
    eng_dir = tmp / "eng-ladder"
    eng_dir.mkdir(parents=True)
    ev = eng_dir / "run.log"
    ev.write_text("ENG_QUOTE_OK elapsed_ms=12\n", encoding="utf-8")
    poc = eng_dir / "bench.py"
    poc.write_text("print('bench')\n", encoding="utf-8")
    art = eng_dir / "artifact.bin"
    art.write_text("ENG_QUOTE_OK\n", encoding="utf-8")
    store = Store(eng_dir / "store.sqlite")
    store.init_engagement("eng-ladder", domain="engineering", target="Parser", min_trials=2)
    fields = dict(
        title="Zero-copy decoder holds p99",
        component="decoder",
        category="PERF",
        severity="high",
        classification="benchmark",
        source_ref="decoder.py:88",
        context_model="batch ingestion",
        preconditions="10MB payloads",
        description="Run log shows `ENG_QUOTE_OK` in every sample.",
        impact="Latency win.",
        poc_path=str(poc),
        artifact_path=str(art),
    )
    if declare_hash:
        fields["artifact_sha256"] = hashlib.sha256(art.read_bytes()).hexdigest()
    fid = store.add_finding("eng-ladder", **fields)
    for t in (1, 2):
        store.add_trial("eng-ladder", fid, group_name="nvme", trial=t,
                        result="pass", evidence_path=str(ev))
    return store, eng_dir, art, fid


class Stage2GatePersistenceTest(unittest.TestCase):
    def test_tampered_artifact_blocks_terminal_promotion(self):
        # Security terminal hop: disclosed -> fixed after the bytes change.
        with tempfile.TemporaryDirectory() as tmp:
            store, eng_dir, art, fid = _sec_setup(Path(tmp))
            try:
                store.promote("sec-ladder", fid, "dynamic_verified", base_dir=eng_dir)
                store.add_check("sec-ladder", fid, checker="reviewer-a", verdict="pass")
                store.update_finding("sec-ladder", fid, disclosure_ref="ADV-001")
                store.promote("sec-ladder", fid, "disclosed", base_dir=eng_dir)

                art.write_text("TAMPERED AFTER DISCLOSURE\n", encoding="utf-8")
                store.update_finding(
                    "sec-ladder", fid, advisory_url="https://example.invalid/ADV-001"
                )
                with self.assertRaisesRegex(GateError, "artifact_sha256 does not match"):
                    store.promote("sec-ladder", fid, "fixed", base_dir=eng_dir)
                self.assertEqual(store.finding("sec-ladder", fid)["status"], "disclosed")
            finally:
                store.close()

    def test_intact_artifact_still_reaches_terminal(self):
        # Control: the fixed gate must not over-block an honest ladder.
        with tempfile.TemporaryDirectory() as tmp:
            store, eng_dir, art, fid = _sec_setup(Path(tmp))
            try:
                store.promote("sec-ladder", fid, "dynamic_verified", base_dir=eng_dir)
                store.add_check("sec-ladder", fid, checker="reviewer-a", verdict="pass")
                store.update_finding("sec-ladder", fid, disclosure_ref="ADV-001")
                store.promote("sec-ladder", fid, "disclosed", base_dir=eng_dir)
                store.update_finding("sec-ladder", fid, advisory_url="https://example.invalid/A")
                res = store.promote("sec-ladder", fid, "fixed", base_dir=eng_dir)
                self.assertTrue(res["promoted"])
                self.assertTrue(res["metrics"]["artifact_ok"])
                self.assertEqual(store.finding("sec-ladder", fid)["status"], "fixed")
            finally:
                store.close()

    def test_engineering_approved_and_shipped_revalidate_commitment(self):
        # Engineering post-stage-2 hops (approved, then shipped) both
        # re-enforce the declared hash after the artifact is replaced.
        with tempfile.TemporaryDirectory() as tmp:
            store, eng_dir, art, fid = _eng_setup(Path(tmp))
            try:
                store.promote("eng-ladder", fid, "analyzed", base_dir=eng_dir)
                store.promote("eng-ladder", fid, "verified", base_dir=eng_dir)
                store.add_check("eng-ladder", fid, checker="reviewer-b", verdict="pass")
                store.update_finding("eng-ladder", fid, disclosure_ref="REL-7")

                art.write_text("REPLACED PAYLOAD\n", encoding="utf-8")
                with self.assertRaisesRegex(GateError, "artifact_sha256 does not match"):
                    store.promote("eng-ladder", fid, "approved", base_dir=eng_dir)
                self.assertEqual(store.finding("eng-ladder", fid)["status"], "verified")

                store.update_finding(
                    "eng-ladder", fid,
                    artifact_sha256=hashlib.sha256(art.read_bytes()).hexdigest(),
                    fix_version="v2.0.1",
                )
                store.promote("eng-ladder", fid, "approved", base_dir=eng_dir)

                art.write_text("SWAPPED AT TERMINAL GATE\n", encoding="utf-8")
                with self.assertRaisesRegex(GateError, "artifact_sha256 does not match"):
                    store.promote("eng-ladder", fid, "shipped", base_dir=eng_dir)
                self.assertEqual(store.finding("eng-ladder", fid)["status"], "approved")
            finally:
                store.close()

    def test_undeclared_hash_allows_byte_change_past_stage2(self):
        # Scope guard: with no artifact_sha256 declared, the hash-match arm
        # must stay inert; only existence/non-emptiness is committed to.
        with tempfile.TemporaryDirectory() as tmp:
            store, eng_dir, art, fid = _eng_setup(Path(tmp), declare_hash=False)
            try:
                store.promote("eng-ladder", fid, "analyzed", base_dir=eng_dir)
                store.promote("eng-ladder", fid, "verified", base_dir=eng_dir)
                store.add_check("eng-ladder", fid, checker="reviewer-c", verdict="pass")
                store.update_finding("eng-ladder", fid, disclosure_ref="REL-8")
                art.write_text("SILENTLY DIFFERENT BYTES\n", encoding="utf-8")
                res = store.promote("eng-ladder", fid, "approved", base_dir=eng_dir)
                self.assertTrue(res["promoted"])
                self.assertEqual(store.finding("eng-ladder", fid)["status"], "approved")
            finally:
                store.close()


if __name__ == "__main__":
    unittest.main()
