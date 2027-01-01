"""Adversarial regression: a (group_name, trial) pair that carries BOTH a passing
and a failing result must not count toward the distinct-passing-trials gate.

Invariant under test: for the stage2 (dynamic_verified / verified) promotion gate,
every distinct (group_name, trial) counted in passing_distinct must have no
conflicting non-passing result recorded for the same pair on the same finding.
"""

import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from srsmem.store import GateError, Store


def _stage2_ready(store: Store, slug: str, fid: str, tmp: Path) -> None:
    """Make fid eligible for stage2 except for the trial-count gate."""
    poc = tmp / f"{fid}-poc.py"
    poc.write_text("print('quoted evidence span')\n", encoding="utf-8")
    art = tmp / f"{fid}-summary.json"
    art.write_text('{"oracle": "dynamic"}\n', encoding="utf-8")
    art_sha = hashlib.sha256(art.read_bytes()).hexdigest()
    store.update_finding(
        slug,
        fid,
        component="store",
        classification="dynamic",
        poc_path=str(poc),
        artifact_path=str(art),
        artifact_sha256=art_sha,
        description='repro says "quoted evidence span"',
    )


class ConflictingTrialGateTest(unittest.TestCase):
    def test_conflicting_result_on_same_pair_blocks_stage2(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            store = Store(tmp / "db.sqlite")
            self.addCleanup(store.close)
            store.init_engagement("adv-conflict", domain="security", min_trials=2)
            fid = store.add_finding(
                "adv-conflict",
                title="contradictory trial evidence passes gate",
                component="store",
                severity="high",
                category="edge-case",
                description="one experiment, two contradictory results",
                context_model="single process",
                preconditions="fresh db",
                file_lines="src/srsmem/store.py:173",
            )
            _stage2_ready(store, "adv-conflict", fid, tmp)

            # Trial 1 is clean, trial 2 is contested (both passing and failing rows).
            store.add_trial("adv-conflict", fid, group_name="g1", trial=1,
                            result="verified_dynamic", evidence_text="quoted evidence span")
            store.add_trial("adv-conflict", fid, group_name="g1", trial=2,
                            result="verified_dynamic", evidence_text="quoted evidence span")
            store.add_trial("adv-conflict", fid, group_name="g1", trial=2,
                            result="not_reproduced", evidence_text="quoted evidence span")

            res = store.validate("adv-conflict", fid, target="dynamic_verified")
            self.assertFalse(
                res["ok"],
                "validate() must not accept a contested (group,trial) pair as a "
                f"clean passing trial; issues={res['issues']}",
            )
            with self.assertRaisesRegex(GateError, "distinct passing trials"):
                store.promote("adv-conflict", fid, "dynamic_verified")

    def test_clean_distinct_trials_still_promote(self):
        """Anti-overcorrection guard: uncontested passing trials promote cleanly."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            store = Store(tmp / "db.sqlite")
            self.addCleanup(store.close)
            store.init_engagement("adv-clean", domain="security", min_trials=2)
            fid = store.add_finding(
                "adv-clean",
                title="two clean trials promote fine",
                component="store",
                severity="high",
                category="edge-case",
                description="control case",
                context_model="single process",
                preconditions="fresh db",
                file_lines="src/srsmem/store.py:173",
            )
            _stage2_ready(store, "adv-clean", fid, tmp)
            store.add_trial("adv-clean", fid, group_name="g1", trial=1,
                            result="verified_dynamic", evidence_text="quoted evidence span")
            store.add_trial("adv-clean", fid, group_name="g1", trial=2,
                            result="verified_dynamic", evidence_text="quoted evidence span")

            res = store.validate("adv-clean", fid, target="dynamic_verified")
            self.assertTrue(res["ok"], res["issues"])
            store.promote("adv-clean", fid, "dynamic_verified")
            self.assertEqual(store.finding("adv-clean", fid)["status"], "dynamic_verified")


if __name__ == "__main__":
    unittest.main()
