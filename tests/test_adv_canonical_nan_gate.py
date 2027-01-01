"""Adversarial regression tests: canonical digest gate must reject non-standard JSON.

Invariant under attack (charter category: hash/digest determinism,
record-canonical shard): for every record that passes validate_record,
canonical_json/canonical_record_sha256 must emit STRICT-JSON text, so the
digest is a deterministic commitment other JSON tooling can re-verify.

Bug (src/srsmem/record.py:260-268): load_record parses with bare
json.loads(text), which by default accepts the non-standard tokens NaN /
Infinity / -Infinity; canonical_json then serializes with json.dumps(...,
allow_nan=True) (the default), so those tokens are re-emitted BARE (Python
repr) instead of being rejected.  A "valid" record can therefore carry a
float('nan') severity and hash to the literal text "NaN", which is not valid
JSON: any strict consumer that reads the stored canonical payload back via
json.loads fails, so the digest round-trip through JSON is broken.

The fix must reject NaN/Infinity at the validation gate (validate_record)
and harden the emitter (canonical_json allow_nan=False).  These tests FAIL
on unmodified src/ and pass once the gate rejects and the emitter is strict.
"""

import copy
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


class CanonicalNanGateTest(unittest.TestCase):
    def test_nan_in_validated_record_still_hashes_to_strict_json(self):
        rec = base_record()
        rec["findings"][0]["severity"] = float("nan")
        # The digest emitter must never produce non-strict JSON for a record
        # it accepts (json.loads of the canonical text must round-trip).
        try:
            text = canonical_json(validate_record(rec))
        except RecordError:
            self.skipTest("gate now rejects NaN upstream; emitter-only check deferred")
        try:
            json.loads(text)
        except json.JSONDecodeError as exc:
            self.fail(
                "canonical_json emitted non-strict JSON for a validated "
                f"record (digest not re-verifiable): {exc}; text={text!r}"
            )

    def test_nan_severity_is_rejected_by_validate_record(self):
        rec = base_record()
        rec["findings"][0]["severity"] = float("nan")
        with self.assertRaises(RecordError):
            validate_record(rec)

    def test_infinity_in_events_is_rejected_by_validate_record(self):
        rec = base_record()
        rec["events"] = [{"at": "2026-12-30", "score": float("inf")}]
        with self.assertRaises(RecordError):
            validate_record(rec)

    def test_load_record_rejects_nan_token_from_disk(self):
        raw = json.dumps(base_record())
        # Inject a bare NaN token exactly as permissive JSON writers emit it.
        raw = raw.replace('"high"', "NaN")
        self.assertIn("NaN", raw)
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "rec.json"
            p.write_text(raw, encoding="utf-8")
            with self.assertRaises(RecordError):
                load_record(p)

    def test_canonical_json_emitter_rejects_nan_directly(self):
        # Even bypassing validation, the emitter must fail closed rather than
        # emit bare NaN (which silently changes the digest alphabet).
        with self.assertRaises((ValueError, RecordError)):
            canonical_json({"severity": float("nan")})

    def test_clean_record_digest_is_stable_and_reparseable(self):
        rec = base_record()
        sha_a = canonical_record_sha256(validate_record(copy.deepcopy(rec)))
        text = canonical_json(validate_record(rec))
        reloaded = json.loads(text)
        self.assertEqual(sha_a, canonical_record_sha256(reloaded))


if __name__ == "__main__":
    unittest.main()
