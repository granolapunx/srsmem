"""Adversarial regression tests: the read-only gate must cover EVERY write path.

Invariant: Store(path, readonly=True) opens SQLite with ``?mode=ro``, and every
mutating helper (including internal ``_set_status``) must fail closed with
``GateError`` instead of leaking raw ``sqlite3.OperationalError`` and without
modifying the DB file bytes.
"""

import hashlib
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from srsmem.store import GateError, Store


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


class ReadonlyWriteGateTest(unittest.TestCase):
    def _rejected_store(self, td: str, slug: str = "gate-demo") -> tuple[Path, str]:
        p = Path(td) / "store.sqlite"
        ev = Path(td) / "reject-evidence.txt"
        ev.write_text("repro output\n", encoding="utf-8")
        with Store(p) as s:
            s.init_engagement(slug, domain="security", title="gate demo")
            fid = s.add_finding(slug, title="buffer overread", severity="high")
            s.reject(
                slug,
                fid,
                reason="not reproducible on this host",
                evidence=str(ev),
                commit="deadbeef",
            )
        return p, fid

    def test_readonly_set_status_raises_gate_error_not_sqlite_error(self):
        """_set_status must check _require_writable() instead of leaking OperationalError."""
        with tempfile.TemporaryDirectory() as td:
            p, fid = self._rejected_store(td)
            sha_before = _sha(p)
            with Store(p, readonly=True) as ro:
                try:
                    ro._set_status("gate-demo", fid, "lead")
                except GateError:
                    pass
                except sqlite3.OperationalError as exc:
                    self.fail(
                        f"readonly _set_status leaked raw OperationalError: {exc}"
                    )
                else:
                    self.fail("readonly _set_status must raise GateError")
            self.assertEqual(_sha(p), sha_before)

    def test_readonly_reopen_raises_gate_error_and_leaves_db_untouched(self):
        with tempfile.TemporaryDirectory() as td:
            p, fid = self._rejected_store(td)
            sha_before = _sha(p)
            with Store(p, readonly=True) as ro:
                with self.assertRaises(GateError):
                    ro.reopen("gate-demo", fid, reason="new evidence")
                self.assertEqual(len(ro.notes("gate-demo")), 1)
                self.assertEqual(ro.finding("gate-demo", fid)["status"], "rejected")
            self.assertEqual(_sha(p), sha_before)

    def test_readonly_event_and_notes_raise_gate_error(self):
        with tempfile.TemporaryDirectory() as td:
            p, _fid = self._rejected_store(td)
            with Store(p, readonly=True) as ro:
                with self.assertRaises(GateError):
                    ro.event("gate-demo", "mutation-attempt")
                with self.assertRaises(GateError):
                    ro.add_note("gate-demo", "context", "note text")
                nid = ro.notes("gate-demo")[0]["id"]
                with self.assertRaises(GateError):
                    ro.close_note("gate-demo", nid, "closing on ro")

    def test_writable_reopen_still_succeeds(self):
        with tempfile.TemporaryDirectory() as td:
            p, fid = self._rejected_store(td)
            with Store(p) as s:
                s.reopen("gate-demo", fid, reason="new evidence")
                f = s.finding("gate-demo", fid)
                self.assertEqual(f["status"], "lead")
                self.assertEqual(s.notes("gate-demo"), [])
                actions = [
                    r["action"]
                    for r in s.conn.execute(
                        "SELECT action FROM events WHERE engagement='gate-demo' ORDER BY id"
                    )
                ]
                self.assertIn("reopen", actions)


if __name__ == "__main__":
    unittest.main()
