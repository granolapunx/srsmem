import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from srsmem.cli import main
from srsmem.results import load_summary, render_summary

SUMMARY_JSON = ROOT / "results" / "test13-summary.json"
SUMMARY_MD = ROOT / "results" / "test13-summary.md"


class ResultsSummaryTest(unittest.TestCase):
    def test_generated_markdown_matches_source_json(self):
        data = load_summary(SUMMARY_JSON)
        rendered = render_summary(data)
        self.assertEqual(rendered, SUMMARY_MD.read_text(encoding="utf-8"))
        self.assertEqual(main(["results", str(SUMMARY_JSON), "--check", str(SUMMARY_MD)]), 0)

    def test_required_audit_content_present(self):
        text = render_summary(load_summary(SUMMARY_JSON))
        for needle in [
            "Scope and limitations (read before the tables)",
            "AI-authored",
            "human kappa",
            "same model family",
            "three private engagements",
            "archived hand-written handoff",
            "page-only",
            "1923/1950 = 0.9862",
            "863/1950 = 0.4426",
            "479/480 = 0.9979",
            "411/480 = 0.8562",
            "172/180 = 0.9556",
            "135/180 = 0.7500",
            "engagement_1",
            "engagement_2",
            "engagement_3",
            "Paired differences (current-state brief minus archived handoff)",
            "95% t CI",
            "95% bootstrap CI",
            "Aggregation rules",
            "Execution, timing, and token accounting",
            "1507",
            "$0.5562",
            "Prompt tokens",
        ]:
            self.assertIn(needle, text)

    def test_markdown_changes_when_json_changes(self):
        data = load_summary(SUMMARY_JSON)
        mutated = copy.deepcopy(data)
        mutated["per_arm"]["vital"]["overall"]["T1"]["vital_recall"]["numerator"] = 1924
        rendered = render_summary(mutated)
        self.assertIn("1924/1950 = 0.9862", rendered)
        self.assertNotEqual(rendered, render_summary(data))

    def test_missing_required_key_fails(self):
        data = load_summary(SUMMARY_JSON)
        bad = copy.deepcopy(data)
        del bad["usage"]
        with self.assertRaisesRegex(ValueError, "usage"):
            render_summary(bad)


if __name__ == "__main__":
    unittest.main()
