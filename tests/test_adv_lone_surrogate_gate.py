"""Adversarial regression (r2 shard, record-canonical): lone-surrogate gate.

Invariant: validation and canonical serialization must fail closed with
``RecordError`` for any string containing lone UTF-16 surrogates (U+D800..U+DFFF),
never leaking a raw ``UnicodeEncodeError`` at digest or brief write time.
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from srsmem import RecordError, canonical_json, canonical_record_sha256
from srsmem.record import load_record, validate_record


def base_record():
    return {
        "schema_version": "srsmem-record/v1",
        "domain": "security",
        "slug": "acme-q4",
        "engagement": {"target": "https://acme.example", "local_only": False},
        "findings": [
            {
                "fid": "F-1",
                "title": "Open admin console",
                "severity": "high",
                "status": "lead",
                "classification": "dynamic",
            }
        ],
        "notes": [],
        "chains": [],
    }


def surrogate_raw(fid_json='"\\ud800"'):
    raw = json.dumps(base_record())
    assert '"F-1"' in raw
    return raw.replace('"F-1"', fid_json)


class LoneSurrogateGateTest(unittest.TestCase):
    def test_load_record_rejects_lone_surrogate_with_record_error(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "rec.json"
            p.write_text(surrogate_raw(), encoding="utf-8")
            with self.assertRaises(RecordError) as cm:
                load_record(p)
        self.assertIn("findings[0].fid", str(cm.exception))

    def test_validate_record_rejects_lone_surrogate(self):
        rec = json.loads(surrogate_raw())
        with self.assertRaises(RecordError) as cm:
            validate_record(rec)
        self.assertIn("findings[0].fid", str(cm.exception))

    def test_canonical_json_and_digest_refuse_lone_surrogate_with_record_error(self):
        """Even bypassing validate_record, canonical emitter + digest fail closed with RecordError."""
        with self.assertRaises(RecordError):
            canonical_json({"title": "\ud800"})
        with self.assertRaises(RecordError):
            canonical_record_sha256({"title": "\ud800"})

    def test_low_surrogate_in_note_text_is_rejected(self):
        rec = base_record()
        rec["notes"] = [{"id": 1, "kind": "decision", "text": "note \udfff end",
                         "status": "active"}]
        with self.assertRaises(RecordError) as cm:
            validate_record(rec)
        self.assertIn("notes[0].text", str(cm.exception))

    def test_surrogate_in_dict_key_is_rejected(self):
        rec = base_record()
        rec["engagement"]["\ud800badkey"] = "v"
        with self.assertRaises(RecordError):
            validate_record(rec)

    def test_wellformed_non_surrogate_unicode_still_passes(self):
        """Anti-overcorrection guard: BMP + astral emoji (decoded surrogate pairs) remain valid."""
        rec = json.loads(surrogate_raw('"F-\ufe0f\U0001f600"'))
        validated = validate_record(rec)
        self.assertEqual(
            canonical_record_sha256(validated),
            canonical_record_sha256(json.loads(surrogate_raw('"F-\ufe0f\U0001f600"'))),
        )


if __name__ == "__main__":
    unittest.main()
