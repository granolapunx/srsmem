"""Adversarial regression tests: chain cid write-gate parity with validate_record.

Invariant under attack (charter category: SQLite state-gate / export invariant):
    Every write ``Store`` accepts must still export a record that passes
    ``validate_record``.  A gated write must never poison later reads.

Bug (src/srsmem/store.py, ``Store.add_chain``): the caller-supplied ``cid`` is
stored verbatim.  ``add_finding`` validates its ``fid`` (non-empty single-line
string), but ``add_chain`` has no equivalent check, so these are ACCEPTED:
  * ``cid="   "``            -> whitespace-only id is persisted
  * ``cid="CHAIN-01\\nX"``   -> multi-line id is persisted
  * ``cid=123``              -> non-string id is persisted
``export_record`` feeds those rows to ``validate_record``, which rejects them
("chains[0].cid must not be empty" / "must be one line" / "must be a string").
There is no chain delete or rename command, so one accepted write permanently
breaks ``export``, ``brief`` and ``hash`` for the whole engagement (exit 2).

The fix rejects such cids with ``GateError`` at the write gate, before the
INSERT.  These tests FAIL on unmodified src/ and pass once the gate is added.
"""

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from srsmem.brief import render_brief
from srsmem.cli import main
from srsmem.record import validate_record
from srsmem.store import GateError, Store

SLUG = "cid-parity-demo"


def _run_cli(argv: list[str]) -> tuple[int, str, str]:
    out = io.StringIO()
    err = io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = main(argv)
    return rc, out.getvalue(), err.getvalue()


BAD_CIDS = [
    ("whitespace-only", "   "),
    ("tab-only", "\t"),
    ("embedded newline", "CHAIN-01\nFORGED"),
    ("embedded carriage return", "CHAIN-01\rX"),
    ("non-string int", 123),
]


class ChainCidWriteGateParityTest(unittest.TestCase):
    def _store(self, td: str) -> Store:
        store = Store(Path(td) / "store.sqlite")
        store.init_engagement(SLUG, domain="security")
        return store

    def test_bad_cids_are_rejected_at_write_gate(self):
        for label, bad in BAD_CIDS:
            with self.subTest(label):
                with tempfile.TemporaryDirectory() as td, self._store(td) as store:
                    with self.assertRaises(GateError) as ctx:
                        store.add_chain(SLUG, ["parse", "validate"], cid=bad)
                    self.assertIn("chain cid", str(ctx.exception))
                    self.assertEqual(store.chains(SLUG), [], "rejected cid must not be persisted")

    def test_rejected_cid_does_not_poison_export_or_brief(self):
        with tempfile.TemporaryDirectory() as td, self._store(td) as store:
            ok_cid = store.add_chain(SLUG, ["parse", "validate"], cid="CHAIN-01")
            self.assertEqual(ok_cid, "CHAIN-01")
            for label, bad in BAD_CIDS:
                with self.subTest(label):
                    with self.assertRaises(GateError):
                        store.add_chain(SLUG, ["pivot", "sink"], cid=bad)
            # The engagement must remain fully readable after refused writes.
            record = store.export_record(SLUG)
            validate_record(record)
            self.assertEqual([c["cid"] for c in record["chains"]], ["CHAIN-01"])
            self.assertIn("CHAIN-01", render_brief(record))

    def test_whitespace_cid_does_not_shadow_auto_numbering(self):
        """A blank cid must not be stored as a distinct row next to CHAIN-01."""
        with tempfile.TemporaryDirectory() as td, self._store(td) as store:
            store.add_chain(SLUG, ["a"], cid="CHAIN-01")
            with self.assertRaises(GateError):
                store.add_chain(SLUG, ["b"], cid="   ")
            self.assertEqual(store.next_cid(SLUG), "CHAIN-02")
            self.assertEqual(len(store.chains(SLUG)), 1)

    # ---- controls: behaviour that must be preserved by the fix ----

    def test_valid_custom_cid_and_auto_cid_still_accepted(self):
        with tempfile.TemporaryDirectory() as td, self._store(td) as store:
            self.assertEqual(store.add_chain(SLUG, ["a"]), "CHAIN-01")
            # An explicitly empty cid keeps its documented fallback (auto-number),
            # exactly like an empty fid in add_finding.
            self.assertEqual(store.add_chain(SLUG, ["b"], cid=""), "CHAIN-02")
            self.assertEqual(store.add_chain(SLUG, ["c"], cid="ALT-9"), "ALT-9")
            self.assertEqual(
                [c["cid"] for c in store.export_record(SLUG)["chains"]],
                ["CHAIN-01", "CHAIN-02", "ALT-9"],
            )

    def test_cli_rejects_blank_cid_and_brief_stays_clean(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "records"
            rc, _, err = _run_cli(["--root", str(root), "init", SLUG])
            self.assertEqual(rc, 0, err)
            rc, _, err = _run_cli(
                ["--root", str(root), "chain", "add", SLUG, "--steps", "a,b", "--cid", "   "]
            )
            self.assertEqual(rc, 2)
            self.assertIn("chain cid must be a non-empty single-line string", err)
            rc, _, err = _run_cli(
                ["--root", str(root), "chain", "add", SLUG, "--steps", "a,b", "--cid", "CHAIN-1\nX"]
            )
            self.assertEqual(rc, 2)
            self.assertIn("chain cid must be a non-empty single-line string", err)
            # Before the fix the second command exited 0 and this failed with
            # "chains[0].cid must be one line".
            rc, brief, err = _run_cli(["--root", str(root), "brief", SLUG])
            self.assertEqual(rc, 0, err)
            self.assertIn("- Chains: 0 open, 0 closed/refuted.", brief)
            rc, exported, err = _run_cli(["--root", str(root), "export", SLUG])
            self.assertEqual(rc, 0, err)
            validate_record(json.loads(exported))


if __name__ == "__main__":
    unittest.main()
