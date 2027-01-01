"""Adversarial repro: `sr results` must fail closed on non-strict summary JSON.

Invariant under attack (docs/cli-reference.md:19-24): malformed or
non-canonical input to ``sr results`` is a fail-closed condition that exits
``2`` with an ``error:`` message -- exit ``1`` is reserved for a *successful*
comparison that found the Markdown out of date.

Two distinct leaks on unmodified HEAD (5ba20595):

1. ``src/srsmem/results.py:291-292`` -- ``load_summary`` calls bare
   ``json.loads`` with no ``parse_constant`` hook, unlike its sibling
   ``src/srsmem/record.py:292`` (``_reject_json_constant``). Non-standard JSON
   constants (``NaN``, ``Infinity``, ``-Infinity``) parse silently, render as
   ``nan``/``inf`` into the Markdown, and are then blessed by
   ``results --check`` with exit 0.

2. ``src/srsmem/cli.py:710`` -- the fail-closed catch-all in ``main()`` catches
   only ``(RecordError, ValueError, OSError)``. A JSON document whose top level
   is a scalar (e.g. ``null``, ``5``) passes through ``load_summary`` and dies
   inside ``render_summary``'s ``key not in data`` membership test with an
   uncaught ``TypeError``: raw traceback and Python exit code 1, colliding with
   the documented out-of-date-Markdown code.

Every helper here must return a value on HEAD -- assertions fail cleanly, no
fixture errors.
"""
from __future__ import annotations

import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from srsmem.cli import main  # noqa: E402
from srsmem.results import load_summary, render_summary  # noqa: E402

SUMMARY_JSON = ROOT / "results" / "test13-summary.json"


def _run_results_cli(argv: list[str]) -> tuple[int, str]:
    """Run `sr results <argv>` in a subprocess and return (exit code, stderr).

    Never raises for a domain-level failure: an uncaught non-ValueError/OSError
    exception in main() surfaces as exit 1 with a traceback on stderr, which is
    exactly the leak under test.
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


class SummaryStrictJsonTest(unittest.TestCase):
    def setUp(self) -> None:
        self.data = load_summary(SUMMARY_JSON)

    # -- baseline sanity: these must pass on HEAD and after the fix ----------

    def test_valid_summary_renders_on_head(self) -> None:
        text = render_summary(copy.deepcopy(self.data))
        self.assertIn("Aggregate results", text)

    def test_check_of_generated_markdown_exits_zero(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            md = Path(tmp) / "gen.md"
            rc, err = _run_results_cli([str(SUMMARY_JSON), "--out", str(md)])
            self.assertEqual(rc, 0, f"--out run leaked: rc={rc} stderr={err!r}")
            self.assertTrue(md.is_file(), "--out did not write the Markdown")
            rc, err = _run_results_cli([str(SUMMARY_JSON), "--check", str(md)])
            self.assertEqual(rc, 0, f"fresh --check failed: rc={rc} stderr={err!r}")

    def test_out_of_date_check_still_exits_one(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            md = Path(tmp) / "stale.md"
            md.write_text("# stale\n", encoding="utf-8")
            rc, err = _run_results_cli([str(SUMMARY_JSON), "--check", str(md)])
            self.assertEqual(rc, 1, f"stale --check must exit 1, got {rc}")
            self.assertIn("out of date", err)

    # -- the bug: non-standard JSON constants must fail closed (exit 2) ------

    def test_load_summary_rejects_nan_constant(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "nan-summary.json"
            raw = SUMMARY_JSON.read_text(encoding="utf-8")
            mutated = raw.replace('"cost_usd": 0.556245', '"cost_usd": NaN', 1)
            self.assertNotEqual(mutated, raw)
            p.write_text(mutated, encoding="utf-8")
            with self.assertRaises(ValueError):
                load_summary(p)

    def test_load_summary_rejects_infinity_constant(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "inf-summary.json"
            p.write_text(
                SUMMARY_JSON.read_text(encoding="utf-8").replace(
                    '"latency_s_sum": 6314.3', '"latency_s_sum": Infinity', 1
                ),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                load_summary(p)

    def test_cli_results_with_nan_summary_exits_2(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "nan-summary.json"
            raw = SUMMARY_JSON.read_text(encoding="utf-8")
            mutated = raw.replace('"cost_usd": 0.556245', '"cost_usd": NaN', 1)
            self.assertNotEqual(mutated, raw)
            p.write_text(mutated, encoding="utf-8")
            rc, err = _run_results_cli([str(p)])
            self.assertEqual(
                rc, 2, f"expected fail-closed exit 2, got {rc} (stderr={err!r})"
            )
            self.assertIn("error:", err)

    def test_cli_results_check_with_nan_summary_exits_2_not_0(self) -> None:
        # On HEAD the NaN leaks into BOTH sides of --check, so a garbage
        # document "matches" its own garbage rendering and exits 0.
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "nan-summary.json"
            raw = SUMMARY_JSON.read_text(encoding="utf-8")
            p.write_text(
                raw.replace('"cost_usd": 0.556245', '"cost_usd": NaN', 1),
                encoding="utf-8",
            )
            md = Path(tmp) / "gen.md"
            rc, _ = _run_results_cli([str(SUMMARY_JSON), "--out", str(md)])
            self.assertEqual(rc, 0, f"--out run leaked: rc={rc}")
            rc, err = _run_results_cli([str(p), "--check", str(md)])
            self.assertNotEqual(
                rc, 0, "NaN summary must not be blessed as matching (exit 0)"
            )
            self.assertEqual(rc, 2, f"expected fail-closed exit 2, got {rc} ({err!r})")

    def test_cli_results_with_infinity_summary_exits_2(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "inf-summary.json"
            raw = SUMMARY_JSON.read_text(encoding="utf-8")
            mutated = raw.replace('"latency_s_sum": 6314.3', '"latency_s_sum": Infinity', 1)
            self.assertNotEqual(mutated, raw)
            p.write_text(mutated, encoding="utf-8")
            rc, err = _run_results_cli([str(p)])
            self.assertEqual(
                rc, 2, f"expected fail-closed exit 2, got {rc} (stderr={err!r})"
            )

    # -- the bug: scalar top-level JSON must be a clean GateError exit 2 -----

    def test_cli_results_with_null_top_level_exits_2(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "null-summary.json"
            p.write_text("null\n", encoding="utf-8")
            rc, err = _run_results_cli([str(p)])
            self.assertEqual(
                rc, 2, f"expected fail-closed exit 2, got {rc} (stderr={err!r})"
            )
            self.assertNotIn("Traceback", err)

    def test_render_summary_rejects_scalar_top_level(self) -> None:
        for bad in (None, 5, True, "config"):
            with self.assertRaises(
                (ValueError, TypeError),
                msg=f"scalar top level {bad!r} must raise a catchable error",
            ):
                render_summary(bad)


if __name__ == "__main__":
    unittest.main()
