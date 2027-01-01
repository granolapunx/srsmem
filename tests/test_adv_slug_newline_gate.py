"""Adversarial repro (r6, record-canonical): trailing-newline slug gate.

``SLUG_RE`` is ``^[A-Za-z0-9][A-Za-z0-9._-]*$`` and is applied with
``re.match``. In Python, ``$`` matches *before a trailing newline*, so
``"acme\\n"`` passes the slug gate in ``validate_record`` even though it is
not a legal slug. Unlike ``fid``/``cid``, the slug has no explicit
newline/CR gate (record.py:154-155 vs record.py:175, record.py:234), and
the slug is joined directly into filesystem paths (cli.py) and used as a
SQLite key — so a newline-bearing slug silently corrupts path joins and
digest identity.

Fix spec (see .night_slice_spec.md): reject any slug containing ``\\n`` or
``\\r`` with ``RecordError``, mirroring the fid/cid one-line gates, while
keeping canonical_record_sha256 deterministic for valid records.
"""

import unittest

from srsmem.record import (
    RecordError,
    canonical_record_sha256,
    validate_record,
)


def _base_record(slug: str) -> dict:
    return {
        "schema_version": "srsmem-record/v1",
        "domain": "security",
        "slug": slug,
        "engagement": {"target": "svc", "repo": "acme/svc"},
        "findings": [
            {
                "fid": "F-1",
                "title": "Missing auth on admin route",
                "severity": "high",
                "status": "lead",
            }
        ],
        "notes": [
            {"id": 1, "kind": "overview", "text": "NEXT: fuzz the parser"}
        ],
    }


class SlugNewlineGateTests(unittest.TestCase):
    def test_valid_slug_baseline(self):
        """Sanity: a clean slug passes validation (test harness works)."""
        rec = validate_record(_base_record("acme"))
        self.assertEqual(rec["slug"], "acme")

    def test_trailing_newline_slug_is_rejected(self):
        """BUG: 'acme\\n' passes SLUG_RE because '$' matches before a
        trailing newline; the slug must be refused like fid/cid are."""
        with self.assertRaises(RecordError):
            validate_record(_base_record("acme\n"))

    def test_trailing_carriage_return_slug_is_rejected(self):
        with self.assertRaises(RecordError):
            validate_record(_base_record("acme\r"))

    def test_interior_newline_slug_is_rejected(self):
        with self.assertRaises(RecordError):
            validate_record(_base_record("ac\nme"))

    def test_valid_records_keep_deterministic_digest(self):
        """Fix must not break digest determinism for valid records."""
        a = canonical_record_sha256(_base_record("acme"))
        b = canonical_record_sha256(_base_record("acme"))
        self.assertEqual(a, b)
        self.assertEqual(len(a), 64)


if __name__ == "__main__":
    unittest.main()
