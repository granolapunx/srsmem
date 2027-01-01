"""Adversarial regression tests: read-only Store must percent-encode the file path.

Invariant under attack (charter category: read-only ?mode=ro):
    Store(path, readonly=True) on an EXISTING database file must open *that*
    file and expose its contents, for any legal POSIX filename.

Bug (src/srsmem/store.py:379): the read-only URI is built by raw string
interpolation, `f"file:{self.path.resolve()}?mode=ro"`.  SQLite parses a URI
filename by splitting at the first '?' and percent-decoding the rest, so:
  * a path containing '?'  -> filename truncated at that '?'; SQLite opens a
    DIFFERENT (or empty) file.  If a valid store happens to exist at the
    truncated path, reads silently return the WRONG database's data.
  * a path containing '%'  -> spurious percent-decoding, e.g. "pct%41.db" is
    looked up as "pctA.db" -> "unable to open database file".
Writable mode (plain sqlite3.connect(str(path))) is unaffected, so the bug
only manifests behind the read-only gate.
"""

import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from srsmem.store import GateError, Store


def _make_store(path: Path, slug: str = "eng1") -> None:
    with Store(path) as s:
        s.init_engagement(slug, domain="security", title=f"title for {slug}")


class ReadonlyUriEscapeTest(unittest.TestCase):
    def test_readonly_open_path_with_question_mark(self):
        """A '?' in the filename must not break the read-only open."""
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "probe?.db"
            _make_store(p)
            try:
                with Store(p, readonly=True) as ro:
                    row = ro.engagement("eng1")
            except sqlite3.OperationalError as exc:
                self.fail(
                    "readonly open of an existing store with '?' in its name "
                    f"raised OperationalError: {exc}"
                )
            self.assertIsNotNone(row, "readonly store must see the engagement row")
            self.assertEqual(row["domain"], "security")

    def test_readonly_open_path_with_percent(self):
        """A literal '%' must not be percent-decoded into a different name."""
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "pct%41.db"  # naive decode would look for "pctA.db"
            _make_store(p)
            with Store(p, readonly=True) as ro:
                row = ro.engagement("eng1")
            self.assertIsNotNone(row, "readonly store must see the engagement row")

    def test_readonly_open_does_not_silently_open_wrong_database(self):
        """With a valid DIFFERENT store at the truncated path, reads must not
        silently come from the wrong file."""
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "edge?.db"  # buggy parse opens "<td>/edge"
            decoy = Path(td) / "edge"
            _make_store(decoy, slug="other")  # valid store WITHOUT eng1
            _make_store(target, slug="eng1")
            with Store(target, readonly=True) as ro:
                row = ro.engagement("eng1")
                all_rows = ro.conn.execute(
                    "SELECT slug FROM engagements ORDER BY slug"
                ).fetchall()
            self.assertIsNotNone(
                row,
                "readonly read hit the wrong (decoy) database: eng1 not found",
            )
            self.assertEqual([r[0] for r in all_rows], ["eng1"])

    def test_readonly_path_with_hash(self):
        """A '#' in the filename must survive the URI round-trip too."""
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "hash#.db"
            _make_store(p)
            with Store(p, readonly=True) as ro:
                row = ro.engagement("eng1")
            self.assertIsNotNone(row)

    # ---- controls: behaviour that must be preserved by the fix ----

    def test_readonly_gate_still_enforced_for_plain_path(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "plain.db"
            _make_store(p)
            with Store(p, readonly=True) as ro:
                with self.assertRaises(GateError):
                    ro.event("eng1", "mutation-attempt")

    def test_writable_store_handles_special_chars(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "probe?.db"
            _make_store(p)
            with Store(p) as rw:
                self.assertIsNotNone(rw.engagement("eng1"))


if __name__ == "__main__":
    unittest.main()
