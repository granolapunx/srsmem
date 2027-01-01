"""Adversarial regression tests: slug traversal pre-creates stores (charter: path/traversal).

Invariant under attack (charter category: path/traversal):
    A store command whose slug fails the slug grammar must be rejected WITHOUT
    touching the filesystem.  Nothing may be created at ``--root/<slug>/`` -- and
    especially not outside ``--root`` -- for a slug that the record gates would
    refuse anyway.

Bug (src/srsmem/cli.py:_open_store -> Store.__init__): the slug is interpolated
into ``Path(root) / slug / "store.sqlite"`` and a WRITABLE ``Store`` is opened
before ``init_engagement()`` ever validates the slug.  ``Store.__init__`` runs
``self.path.parent.mkdir(parents=True, exist_ok=True)`` and ``sqlite3.connect``
so, on unmodified HEAD:
  * ``sr --root R init ../escaped`` creates ``R/../escaped/store.sqlite`` and
    THEN fails with "slug must match" -- an arbitrary directory + SQLite file
    materialised outside the records root;
  * an ABSOLUTE slug (``/tmp/x``) discards ``--root`` entirely, because
    ``Path(root) / "/tmp/x"`` is ``/tmp/x``;
  * any lookup run with ``--reason`` (writable open, to log the lookup) has the
    same side effect, so a read-looking command also writes outside the root.
The slug check exists (``SLUG_RE`` in record.py, enforced in
``init_engagement``/``validate_record``); it simply runs too late.
"""

import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
import io
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from srsmem.cli import main

ENG_RECORD = ROOT / "examples" / "synthetic-engineering-workflow" / "record.json"


def _run_cli(argv: list[str]) -> tuple[int, str, str]:
    out = io.StringIO()
    err = io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = main(argv)
    return rc, out.getvalue(), err.getvalue()


class SlugTraversalPrecreateTest(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.addCleanup(self._td.cleanup)
        self.tmp = Path(self._td.name)
        self.root = self.tmp / "records"

    def _run(self, *argv: str) -> tuple[int, str, str]:
        return _run_cli(["--root", str(self.root), *argv])

    # ---- attacks: must fail on unmodified HEAD ----

    def test_dotdot_slug_init_creates_nothing_outside_root(self):
        outside = self.tmp / "escaped"
        rc, _, err = self._run("init", "../escaped")
        self.assertEqual(rc, 2, err)
        self.assertIn("must match", err)
        self.assertFalse(
            outside.exists(),
            "init with slug '../escaped' created a store directory outside --root",
        )

    def test_absolute_slug_init_creates_nothing_anywhere(self):
        target = self.tmp / "abs-escape" / "deep"
        rc, _, err = self._run("init", str(target))
        self.assertEqual(rc, 2, err)
        self.assertIn("must match", err)
        self.assertFalse(
            (self.tmp / "abs-escape").exists(),
            "an absolute slug discarded --root and created a store at that path",
        )
        self.assertFalse(self.root.exists(), "a rejected slug must not create --root either")

    def test_deep_traversal_slug_init_creates_no_intermediate_paths(self):
        victim = self.tmp / "victim"
        victim.mkdir()
        rc, _, err = self._run("init", "../victim/nested")
        self.assertEqual(rc, 2, err)
        self.assertEqual(sorted(p.name for p in victim.iterdir()), [])

    def test_invalid_character_slug_init_leaves_no_artifact(self):
        rc, _, err = self._run("init", "bad slug!")
        self.assertEqual(rc, 2, err)
        self.assertIn("must match", err)
        self.assertFalse((self.root / "bad slug!").exists())

    def test_reason_logged_lookup_with_traversal_slug_creates_nothing(self):
        """A lookup with --reason opens the store writable; it must not write outside root."""
        rc, _, err = self._run("init", "eng1", "--domain", "engineering")
        self.assertEqual(rc, 0, err)
        outside = self.tmp / "lookup-escape"
        rc, _, err = self._run("find", "../lookup-escape", "latency", "--reason", "audit trail")
        self.assertEqual(rc, 2, err)
        self.assertIn("must match", err)
        self.assertFalse(
            outside.exists(),
            "`find --reason` with a traversal slug created a store outside --root",
        )

    def test_readonly_lookup_with_traversal_slug_is_rejected(self):
        rc, _, err = self._run("show", "../elsewhere", "ENG-01")
        self.assertEqual(rc, 2, err)
        self.assertIn("must match", err)

    def test_db_override_rejects_bad_slug_before_creating_db_file(self):
        db_path = self.tmp / "custom" / "my_store.sqlite"
        rc, _, err = _run_cli(["--db", str(db_path), "init", "../nope"])
        self.assertEqual(rc, 2, err)
        self.assertIn("must match", err)
        self.assertFalse(db_path.exists(), "a rejected slug still created the --db SQLite file")

    # ---- controls: behaviour that must be preserved by the fix ----

    def test_valid_slug_lifecycle_still_works(self):
        slug = "demo.v2_1-x"
        rc, _, err = self._run("init", slug, "--domain", "engineering")
        self.assertEqual(rc, 0, err)
        self.assertTrue((self.root / slug / "store.sqlite").is_file())
        rc, _, err = self._run(
            "note", "add", slug, "--kind", "overview", "--source", "test",
            "--text", "STATUS: started. NEXT: verify brief.",
        )
        self.assertEqual(rc, 0, err)
        rc, brief, err = self._run("brief", slug)
        self.assertEqual(rc, 0, err)
        self.assertIn(f"# Current-state brief: {slug}", brief)
        rc, _, err = self._run("find", slug, "verify", "--reason", "checking")
        self.assertEqual(rc, 0, err)

    def test_record_path_targets_are_not_slug_checked(self):
        rc, out, err = _run_cli(["hash", str(ENG_RECORD)])
        self.assertEqual(rc, 0, err)
        self.assertIn("canonical_record_sha256", out)
        rc, brief, err = _run_cli(["brief", str(ENG_RECORD)])
        self.assertEqual(rc, 0, err)
        self.assertIn("# Current-state brief: acme-storage-migration-2026", brief)

    def test_db_override_with_valid_slug_still_works(self):
        db_path = self.tmp / "custom" / "my_store.sqlite"
        rc, _, err = _run_cli(["--db", str(db_path), "init", "db-demo", "--domain", "engineering"])
        self.assertEqual(rc, 0, err)
        self.assertTrue(db_path.is_file())


if __name__ == "__main__":
    unittest.main()
