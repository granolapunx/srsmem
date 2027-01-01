"""Adversarial repro: `sr results` must fail closed on numeric-overflow JSON.

Invariant under attack (docs/cli-reference.md:19-24): any non-strict-JSON
summary input is a fail-closed condition exiting ``2`` with an ``error:``
message; exit ``1`` is reserved for a *successful* comparison that found the
Markdown out of date.

The r4 strict-JSON gate (``load_summary`` passes ``parse_constant=
_reject_json_constant``, src/srsmem/results.py:297-300) only sees the literal
tokens ``NaN``/``Infinity``/``-Infinity`` (src/srsmem/record.py:105-107). A
finite-looking magnitude literal such as ``1e400`` is *not* a parse_constant
token, so it slips through the gate and ``json.loads`` converts it to ``inf``.

Distinct unfixed defect on HEAD 9ae2f9e:

1. ``load_summary`` returns a dict containing ``float('inf')`` with no error --
   the strict-JSON invariant is silently bypassed by exponent overflow.

2. The ``inf`` renders into the Markdown (``inf``/``nan`` text) and
   ``results --check`` blesses the garbage document with exit 0.

3. At the CLI level the overflow document exits 0 instead of the documented
   fail-closed 2, colliding with the exit-code contract.

The sibling gate in record.py (``_reject_nonfinite``, used by r2's canonical
NaN gate) already rejects non-finite floats *anywhere* in a record;
results.py has no equivalent sweep for summaries. This test asserts only the
observable contract (exit codes / ValueError), not a specific exception type.
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from srsmem.results import load_summary  # noqa: E402

SUMMARY_JSON = ROOT / "results" / "test13-summary.json"

# Anchor literal in the frozen summary; replaced with an overflow magnitude.
OVERFLOW_ANCHOR = '"cost_usd": 0.556245'


def _run_results_cli(argv: list[str]) -> tuple[int, str]:
    """Run `sr results <argv>` in a subprocess and return (exit code, stderr).

    Never raises for a domain-level failure so exit-code assertions observe
    whatever the CLI actually produced.
    """
    driver = (
        "import sys; sys.path.insert(0, sys.argv[1]);"
        "from srsmem.cli import main;"
        "sys.exit(main(['results'] + sys.argv[2:]))"
    )
    proc = subprocess.run(
        [sys.executable, "-c", driver, str(ROOT / "src"), *argv],
        capture_output=True,
        text=True,
    )
    return proc.returncode, proc.stderr


def _overflow_file(tmp: Path) -> Path:
    raw = SUMMARY_JSON.read_text(encoding="utf-8")
    mutated = raw.replace(OVERFLOW_ANCHOR, '"cost_usd": 1e400', 1)
    assert mutated != raw, f"anchor {OVERFLOW_ANCHOR!r} not found in summary"
    p = tmp / "overflow-summary.json"
    p.write_text(mutated, encoding="utf-8")
    return p


class SummaryOverflowGateTest(unittest.TestCase):
    # -- baseline sanity: must pass on HEAD and after the fix ----------------

    def test_valid_summary_loads_with_finite_cost(self) -> None:
        import math

        data = load_summary(SUMMARY_JSON)
        self.assertTrue(
            math.isfinite(data["usage"]["billing_total"]["cost_usd"])
        )

    # -- the bug: 1e400 parses to inf and must fail closed -------------------

    def test_load_summary_rejects_exponent_overflow(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = _overflow_file(Path(tmp))
            with self.assertRaises(ValueError):
                load_summary(p)

    def test_cli_results_with_overflow_summary_exits_2(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = _overflow_file(Path(tmp))
            rc, err = _run_results_cli([str(p)])
            self.assertEqual(
                rc, 2, f"expected fail-closed exit 2, got {rc} (stderr={err!r})"
            )
            self.assertIn("error:", err)

    def test_cli_results_check_with_overflow_summary_exits_2_not_0(self) -> None:
        # On HEAD the inf leaks into BOTH sides of --check, so the garbage
        # document "matches" its own garbage rendering and exits 0.
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            p = _overflow_file(tmp_path)
            md = tmp_path / "gen.md"
            rc, err = _run_results_cli([str(SUMMARY_JSON), "--out", str(md)])
            self.assertEqual(rc, 0, f"--out run leaked: rc={rc} stderr={err!r}")
            self.assertTrue(md.is_file(), "--out did not write the Markdown")
            rc, err = _run_results_cli([str(p), "--check", str(md)])
            self.assertNotEqual(
                rc, 0, "overflow (inf) summary must not be blessed as matching"
            )
            self.assertEqual(rc, 2, f"expected fail-closed exit 2, got {rc} ({err!r})")


if __name__ == "__main__":
    unittest.main()
