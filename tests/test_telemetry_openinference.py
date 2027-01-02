"""Failing acceptance tests for the OpenInference/Phoenix telemetry slice."""
import contextlib
import importlib
import importlib.util
import io
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from srsmem.store import GateError, Store
from srsmem.telemetry import (
    InMemorySpanRecorder,
    TracedStore,
    _sanitize_attr_value,
    configure_phoenix_tracer,
)


def _attrs(span):
    if isinstance(span, dict):
        return span.get("attributes") or {}
    return span.attributes or {}


def _status(span):
    if isinstance(span, dict):
        return span.get("status_code")
    return span.status_code


def _name(span):
    if isinstance(span, dict):
        return span.get("name")
    return span.name


def _parent(span):
    if isinstance(span, dict):
        return span.get("parent_span_id")
    return span.parent_span_id


def _span_id(span):
    if isinstance(span, dict):
        return span.get("span_id")
    return span.span_id


def _find_by_tool(spans, tool_name):
    return [s for s in spans if _attrs(s).get("tool.name") == tool_name]


def _find_by_kind(spans, kind):
    return [s for s in spans if _attrs(s).get("openinference.span.kind") == kind]


def _load_demo_module():
    path = ROOT / "examples" / "arize_phoenix_3step_demo.py"
    spec = importlib.util.spec_from_file_location("arize_phoenix_3step_demo", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class _StoreBase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.work = Path(self._tmp.name)
        self.store = Store(self.work / "store.sqlite")
        self.addCleanup(self.store.close)
        self.slug = "trace-demo"
        self.store.init_engagement(self.slug, domain="engineering")
        self.fid = self.store.add_finding(
            self.slug,
            title="Blocked promotion test",
            severity="high",
            classification="benchmark",
            description="A test claim about blocked promotion",
            component="bench",
            context_model="test",
            preconditions="none",
        )


class SanitizerTest(unittest.TestCase):
    def test_preserves_json_primitives_and_nonfinite_floats(self):
        self.assertIs(_sanitize_attr_value(True), True)
        self.assertIsInstance(_sanitize_attr_value(True), bool)
        self.assertEqual(_sanitize_attr_value(7), 7)
        self.assertIsInstance(_sanitize_attr_value(7), int)
        self.assertEqual(_sanitize_attr_value(1.25), 1.25)
        self.assertIsInstance(_sanitize_attr_value(1.25), float)

        for bad in (float("nan"), float("inf"), float("-inf")):
            value = _sanitize_attr_value(bad)
            self.assertIsInstance(value, str)
            # Strict JSON must serialize the sanitized value without NaN/Infinity tokens.
            json.dumps({"value": value}, allow_nan=False)
        obj_value = _sanitize_attr_value(object())
        self.assertIsInstance(obj_value, str)

    def test_clamps_long_strings(self):
        long_text = "a" * 10000
        self.assertLessEqual(len(_sanitize_attr_value(long_text, max_chars=100)), 100)
        # The minimum clamp is 64 characters even when max_chars is smaller.
        self.assertLessEqual(len(_sanitize_attr_value("b" * 500, max_chars=10)), 64)
        self.assertEqual(_sanitize_attr_value("c" * 50, max_chars=100), "c" * 50)

    def test_scrubs_lone_utf16_surrogates(self):
        value = _sanitize_attr_value("pre\ud800post")
        self.assertNotIn("\ud800", value)
        self.assertEqual(value, "pre\ufffdpost")
        value.encode("utf-8")


class ConfigurePhoenixTracerTest(unittest.TestCase):
    def test_uses_supplied_tracer_provider(self):
        sentinel = object()
        names = []

        class Provider:
            def get_tracer(self, name, *args, **kwargs):
                names.append(name)
                return sentinel

        got = configure_phoenix_tracer(project_name="demo", tracer_provider=Provider())
        self.assertIs(got, sentinel)
        self.assertEqual(names, ["srsmem"])


class TracedStoreNestingTest(_StoreBase):
    def test_nested_spans_and_context_restoration_after_gate_error(self):
        recorder = InMemorySpanRecorder()
        traced = TracedStore(self.store, tracer=recorder)

        with traced.step_span("outer-step", session_id="sess-1", input_value="go") as outer:
            with self.assertRaises(GateError) as cm:
                with traced.step_span("inner-step", session_id="sess-1") as inner:
                    traced.promote(self.slug, self.fid, "verified")
            with traced.step_span("sibling-step", session_id="sess-1") as sibling:
                pass

        with traced.step_span("later-top", session_id="sess-1") as later:
            pass

        self.assertIsInstance(cm.exception, GateError)
        self.assertEqual(_attrs(outer).get("openinference.span.kind"), "CHAIN")
        self.assertEqual(_attrs(outer).get("session.id"), "sess-1")
        self.assertEqual(_attrs(outer).get("input.value"), "go")
        self.assertEqual(_status(outer), "OK")
        self.assertEqual(_status(inner), "ERROR")
        self.assertEqual(_parent(inner), _span_id(outer))
        self.assertEqual(_parent(sibling), _span_id(outer))
        self.assertNotEqual(_parent(sibling), _span_id(inner))
        self.assertIsNone(_parent(later))
        self.assertTrue(inner.exceptions)

        promote_spans = _find_by_tool(recorder.spans, "srsmem.promote")
        self.assertEqual(len(promote_spans), 1)
        promote_span = promote_spans[0]
        attrs = _attrs(promote_span)
        self.assertEqual(_status(promote_span), "ERROR")
        self.assertEqual(_parent(promote_span), _span_id(inner))
        self.assertIs(attrs.get("srsmem.gate_passed"), False)
        self.assertEqual(attrs.get("srsmem.gate_error"), str(cm.exception))
        self.assertEqual(attrs.get("srsmem.slug"), self.slug)
        self.assertEqual(attrs.get("srsmem.fid"), self.fid)
        self.assertEqual(attrs.get("srsmem.target_status"), "verified")

        span_ids = [_span_id(s) for s in recorder.spans]
        self.assertLess(span_ids.index(_span_id(outer)), span_ids.index(_span_id(inner)))
        self.assertLess(span_ids.index(_span_id(inner)), span_ids.index(_span_id(promote_span)))
        self.assertLess(span_ids.index(_span_id(promote_span)), span_ids.index(_span_id(sibling)))
        self.assertLess(span_ids.index(_span_id(sibling)), span_ids.index(_span_id(later)))
        for span in recorder.spans:
            self.assertGreaterEqual(span.end_ns, span.start_ns)
            self.assertIsInstance(span.attributes, dict)

        dicts = recorder.to_openinference_dicts()
        self.assertIsInstance(dicts, list)
        self.assertEqual(len(dicts), len(recorder.spans))
        self.assertTrue(all(isinstance(d, dict) for d in dicts))


class ReadonlyFindTelemetryTest(_StoreBase):
    def test_readonly_find_propagates_gate_error_and_closes_handle(self):
        import srsmem.store as store_mod
        import srsmem.telemetry as telemetry

        recorder = InMemorySpanRecorder()
        traced = TracedStore(self.store, tracer=recorder)
        opened = []
        real_store = store_mod.Store

        class TrackingStore(real_store):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                opened.append(self)

        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(store_mod, "Store", TrackingStore))
            if hasattr(telemetry, "Store"):
                stack.enter_context(mock.patch.object(telemetry, "Store", TrackingStore))
            with self.assertRaises(GateError):
                traced.readonly_find(self.slug, "")

        self.assertEqual(len(opened), 1)
        ro_store = opened[0]
        self.assertTrue(ro_store.readonly)
        with self.assertRaises(sqlite3.ProgrammingError):
            ro_store.conn.execute("SELECT 1")

        retriever_spans = _find_by_kind(recorder.spans, "RETRIEVER")
        self.assertEqual(len(retriever_spans), 1)
        span = retriever_spans[0]
        attrs = _attrs(span)
        self.assertEqual(_status(span), "ERROR")
        self.assertIs(attrs.get("srsmem.readonly"), True)
        self.assertEqual(attrs.get("srsmem.slug"), self.slug)
        self.assertEqual(attrs.get("input.value"), "")
        self.assertTrue(span.exceptions)

    def test_readonly_find_success_emits_retriever_span(self):
        recorder = InMemorySpanRecorder()
        traced = TracedStore(self.store, tracer=recorder)
        result = traced.readonly_find(self.slug, "Blocked", limit=2, width=120)
        self.assertIsInstance(result, str)
        self.assertIn("Blocked", result)
        retriever_spans = _find_by_kind(recorder.spans, "RETRIEVER")
        self.assertEqual(len(retriever_spans), 1)
        span = retriever_spans[0]
        attrs = _attrs(span)
        self.assertEqual(_status(span), "OK")
        self.assertIs(attrs.get("srsmem.readonly"), True)
        self.assertEqual(attrs.get("srsmem.slug"), self.slug)
        self.assertEqual(attrs.get("input.value"), "Blocked")
        self.assertEqual(attrs.get("output.value"), result)


class DemoThreeStepTest(unittest.TestCase):
    def test_three_step_traced_demo(self):
        demo = _load_demo_module()
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / "demo-run"
            recorder = InMemorySpanRecorder()
            session_id = "srsmem-phoenix-demo-01"
            result = demo.run_3step_demo(work, tracer=recorder, session_id=session_id)

            for key in (
                "slug",
                "fid",
                "blocked_step1_error",
                "final_brief",
                "lookup_output",
                "spans",
            ):
                self.assertIn(key, result)
            self.assertEqual(result["slug"], "wal-compaction-eval")
            self.assertEqual(result["fid"], "ENG-01")
            self.assertTrue(str(result["blocked_step1_error"]).strip())
            self.assertIsInstance(result["lookup_output"], str)
            self.assertTrue(result["lookup_output"].strip())

            eng_dir = work / "wal-compaction-eval"
            self.assertTrue((eng_dir / "bench.py").is_file())
            self.assertTrue((eng_dir / "bench.log").is_file())
            self.assertTrue((eng_dir / "store.sqlite").is_file())

            conn = sqlite3.connect(
                "file:" + str((eng_dir / "store.sqlite").resolve()) + "?mode=ro",
                uri=True,
            )
            try:
                row = conn.execute(
                    "SELECT status FROM findings WHERE engagement=? AND fid=?",
                    ("wal-compaction-eval", "ENG-01"),
                ).fetchone()
                self.assertIsNotNone(row)
                self.assertEqual(row[0], "verified")
                trial_count = conn.execute(
                    "SELECT COUNT(*) FROM trials t JOIN findings f ON f.pk=t.finding_pk "
                    "WHERE f.engagement=? AND f.fid=?",
                    ("wal-compaction-eval", "ENG-01"),
                ).fetchone()[0]
                self.assertGreaterEqual(trial_count, 1)
            finally:
                conn.close()

            brief = result["final_brief"]
            self.assertIn("ENG-01", brief)
            self.assertIn("Verified", brief)
            self.assertIn("NVMe", brief)
            self.assertIn("MUST NOT", brief)

            spans = result["spans"]
            self.assertIsInstance(spans, list)
            self.assertEqual(len(spans), len(recorder.spans))
            self.assertTrue(spans)
            self.assertTrue(all(isinstance(s, dict) for s in spans))

            kinds = {_attrs(s).get("openinference.span.kind") for s in spans}
            self.assertTrue({"CHAIN", "TOOL", "RETRIEVER"}.issubset(kinds))

            chain_spans = _find_by_kind(spans, "CHAIN")
            self.assertGreaterEqual(len(chain_spans), 3)
            for span in chain_spans:
                self.assertEqual(_attrs(span).get("session.id"), session_id)
            self.assertTrue(any(_attrs(s).get("session.id") == session_id for s in spans))

            promote_spans = _find_by_tool(spans, "srsmem.promote")
            self.assertGreaterEqual(len(promote_spans), 2)
            failed = [s for s in promote_spans if _status(s) == "ERROR"]
            passed = [
                s
                for s in promote_spans
                if _attrs(s).get("srsmem.gate_passed") is True
            ]
            self.assertTrue(failed)
            self.assertTrue(passed)
            for span in failed:
                attrs = _attrs(span)
                self.assertIs(attrs.get("srsmem.gate_passed"), False)
                self.assertTrue(str(attrs.get("srsmem.gate_error") or "").strip())
            for span in passed:
                self.assertEqual(_status(span), "OK")
                self.assertEqual(_attrs(span).get("srsmem.fid"), "ENG-01")

            retriever_spans = _find_by_kind(spans, "RETRIEVER")
            self.assertGreaterEqual(len(retriever_spans), 2)

    def test_cli_json_runs_without_optional_dependencies(self):
        example = ROOT / "examples" / "arize_phoenix_3step_demo.py"
        self.assertTrue(example.is_file())
        env = dict(os.environ)
        existing = env.get("PYTHONPATH")
        env["PYTHONPATH"] = (
            str(ROOT / "src") + (os.pathsep + existing if existing else "")
        )
        proc = subprocess.run(
            [sys.executable, str(example), "--json"],
            cwd=str(ROOT),
            env=env,
            capture_output=True,
            text=True,
            timeout=180,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertEqual(payload.get("slug"), "wal-compaction-eval")
        self.assertEqual(payload.get("fid"), "ENG-01")
        self.assertIn("final_brief", payload)
        self.assertIn("ENG-01", payload["final_brief"])
        self.assertIn("spans", payload)

    def test_cli_phoenix_json_redirects_register_banner_to_stderr(self):
        demo = importlib.import_module("examples.arize_phoenix_3step_demo")
        telemetry = importlib.import_module("srsmem.telemetry")
        recorder = telemetry.InMemorySpanRecorder()

        def noisy_configure(**_kwargs):
            print("Phoenix banner noise on stdout")
            return recorder

        stdout_buf = io.StringIO()
        stderr_buf = io.StringIO()
        with (
            mock.patch.object(demo, "configure_phoenix_tracer", side_effect=noisy_configure),
            contextlib.redirect_stdout(stdout_buf),
            contextlib.redirect_stderr(stderr_buf),
        ):
            rc = demo.main(["--phoenix", "--json"])
        self.assertEqual(rc, 0)
        payload = json.loads(stdout_buf.getvalue())
        self.assertEqual(payload.get("slug"), "wal-compaction-eval")
        self.assertIn("Phoenix banner noise on stdout", stderr_buf.getvalue())


if __name__ == "__main__":
    unittest.main()
