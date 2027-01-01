"""Adversarial regression tests: stage-2 artifact gate is skipped on every later transition.

Invariant under attack (charter category: SQLite state-gate / promotion
invariant, store-tx shard): once a security finding reaches the runtime
verification stage (``dynamic_verified``), its evidence commitment — an
existing non-empty ``artifact_path`` whose SHA-256 matches the declared
``artifact_sha256`` — must keep being enforced on every subsequent forward
promotion, exactly as it is on the transition INTO stage 2.

Bug (src/srsmem/store.py:800): inside ``validate()``, the artifact-existence,
artifact-hash-match and quote-binding checks live under
``if need == stage2 and f["status"] != stage2:``.  The ``need == stage2``
conjunct makes them fire ONLY when the promotion TARGET is stage 2 itself.
For any later target (stage 3 ``disclosed``, terminal ``fixed``/``published``)
the whole block is skipped, so a finding already at ``dynamic_verified`` can be
promoted onward even after its artifact was deleted or silently replaced: the
declared hash no longer matches the bytes it supposedly commits to, yet
``promote()`` succeeds.  A corrupted evidence commitment therefore never blocks
disclosure, contradicting the stage-2 gate that just certified it.

The fix must evaluate the artifact/hash checks whenever ``need in need_s2``
(i.e. for every target at or beyond stage 2) instead of only when
``need == stage2``.  These tests FAIL on unmodified src/ and pass once the
gate covers post-stage-2 transitions.
"""

import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from srsmem.store import GateError, Store


def _setup(tmp: Path):
    eng_dir = tmp / "sec-edge"
    eng_dir.mkdir(parents=True)
    ev_file = eng_dir / "trial.log"
    ev_file.write_text("MARKER=EDGE_PROBE_OK status=200\n", encoding="utf-8")
    poc_file = eng_dir / "poc.py"
    poc_file.write_text("print('repro')\n", encoding="utf-8")
    art_file = eng_dir / "artifact.txt"
    art_file.write_text("MARKER=EDGE_PROBE_OK\n", encoding="utf-8")

    store = Store(eng_dir / "store.sqlite")
    store.init_engagement(
        "sec-edge",
        domain="security",
        target="Edge App",
        min_trials=2,
    )
    fid = store.add_finding(
        "sec-edge",
        title="Auth bypass on export endpoint",
        component="api",
        category="CAT-AUTH",
        severity="high",
        classification="dynamic",
        source_ref="api/export.py:42",
        context_model="unauthenticated caller",
        preconditions="default config",
        description="Calling export returns `MARKER=EDGE_PROBE_OK` without a session.",
        impact="Exposes records.",
        poc_path=str(poc_file),
        artifact_path=str(art_file),
        artifact_sha256=hashlib.sha256(art_file.read_bytes()).hexdigest(),
    )
    store.add_trial("sec-edge", fid, group_name="g1", trial=1,
                    result="verified_dynamic", evidence_path=str(ev_file))
    store.add_trial("sec-edge", fid, group_name="g1", trial=2,
                    result="verified_dynamic", evidence_path=str(ev_file))
    return store, eng_dir, art_file, fid


class PostStage2ArtifactGateTest(unittest.TestCase):
    def test_stage2_entry_still_enforces_artifact_hash(self):
        # Control: the existing gate on the INTO-stage-2 transition must keep
        # working after the fix (guards against an over-broad rewrite).
        with tempfile.TemporaryDirectory() as tmp:
            store, eng_dir, art_file, fid = _setup(Path(tmp))
            try:
                store.update_finding("sec-edge", fid, artifact_sha256="0" * 64)
                with self.assertRaisesRegex(GateError, "artifact_sha256 does not match"):
                    store.promote("sec-edge", fid, "dynamic_verified", base_dir=eng_dir)
            finally:
                store.close()

    def test_corrupted_artifact_blocks_promotion_past_stage2(self):
        # Attack: after the finding is AT stage 2, silently replace the
        # artifact bytes.  Promoting onward to stage 3 must not bless a stale
        # artifact_sha256 commitment.
        with tempfile.TemporaryDirectory() as tmp:
            store, eng_dir, art_file, fid = _setup(Path(tmp))
            try:
                res = store.promote("sec-edge", fid, "dynamic_verified", base_dir=eng_dir)
                self.assertTrue(res["promoted"])

                # Evidence commitment silently broken after certification.
                art_file.write_text("TAMPERED PAYLOAD\n", encoding="utf-8")

                with self.assertRaisesRegex(GateError, "artifact_sha256 does not match"):
                    store.promote("sec-edge", fid, "disclosed", base_dir=eng_dir)
                self.assertEqual(store.finding("sec-edge", fid)["status"], "dynamic_verified")
            finally:
                store.close()

    def test_missing_artifact_blocks_promotion_past_stage2(self):
        # Attack variant: artifact file deleted outright after stage 2.  The
        # same skip means the existence check is bypassed too.
        with tempfile.TemporaryDirectory() as tmp:
            store, eng_dir, art_file, fid = _setup(Path(tmp))
            try:
                store.promote("sec-edge", fid, "dynamic_verified", base_dir=eng_dir)
                art_file.unlink()

                res = store.validate("sec-edge", fid, target="disclosed", base_dir=eng_dir)
                self.assertFalse(
                    res["ok"],
                    "validate(target='disclosed') accepted a finding whose artifact_path no longer exists",
                )
                self.assertTrue(
                    any("artifact" in i for i in res["issues"]),
                    f"expected an artifact issue, got {res['issues']}",
                )
            finally:
                store.close()


if __name__ == "__main__":
    unittest.main()
