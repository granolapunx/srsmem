#!/usr/bin/env python3
"""Runnable 3-step srsmem demo emitting OpenInference spans for Arize Phoenix.

Run with no optional dependencies:

    PYTHONPATH=src python3 examples/arize_phoenix_3step_demo.py --json

Stream live spans to Arize Phoenix (requires the optional extra):

    pip install 'srsmem[phoenix]'
    PYTHONPATH=src python3 examples/arize_phoenix_3step_demo.py --phoenix
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

try:
    from srsmem.store import GateError, Store
    from srsmem.telemetry import (
        InMemorySpanRecorder,
        TracedStore,
        configure_phoenix_tracer,
    )
except ImportError:  # pragma: no cover - convenience when run without PYTHONPATH
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    from srsmem.store import GateError, Store
    from srsmem.telemetry import (
        InMemorySpanRecorder,
        TracedStore,
        configure_phoenix_tracer,
    )

SLUG = "wal-compaction-eval"
SESSION_ID = "srsmem-phoenix-demo-01"

BENCH_PY = '''"""Deterministic WAL compaction benchmark harness for the srsmem demo."""

DEVICE = "/dev/nvme0n1"
PAYLOAD_MB = 256


def run_benchmark(payload_mb: int = PAYLOAD_MB) -> dict:
    """Return the benchmark configuration recorded by the traced demo."""
    return {"device": DEVICE, "payload_mb": payload_mb, "wal": "enabled"}
'''

BENCH_LOG = """2025-01-15T00:00:00Z device=/dev/nvme0n1 fs=ext4 payload_mb=256
wal_compaction_ms p99 182.4 -> 766.1
write_amplification 2.1 -> 3.4
result: compaction stall observed after 4.2x p99 regression
"""


def run_3step_demo(
    work_dir: Path | str,
    *,
    tracer: Any = None,
    session_id: str = SESSION_ID,
) -> dict[str, Any]:
    """Execute the exact 3-step traced multi-session agent workflow."""
    work_path = Path(work_dir)
    eng_dir = work_path / SLUG
    eng_dir.mkdir(parents=True, exist_ok=True)
    (eng_dir / "bench.py").write_text(BENCH_PY, encoding="utf-8")
    (eng_dir / "bench.log").write_text(BENCH_LOG, encoding="utf-8")
    artifact_sha256 = hashlib.sha256(BENCH_LOG.encode("utf-8")).hexdigest()

    active_tracer = tracer if tracer is not None else InMemorySpanRecorder()

    with Store(eng_dir / "store.sqlite") as store:
        traced = TracedStore(store, tracer=active_tracer)

        # Step 1: seed the engagement + claim, then hit the blocked promotion gate.
        with traced.step_span(
            "step1-seed-claim-and-blocked-promotion",
            session_id=session_id,
            input_value="Record ENG-01 and attempt promotion before evidence",
        ) as step1:
            traced.init_engagement(
                SLUG,
                domain="engineering",
                title="WAL compaction evaluation",
                target="local NVMe ext4 benchmark",
                repo="srsmem/bench",
                version="0.1.0",
                min_trials=3,
            )
            fid = traced.add_finding(
                SLUG,
                title="WAL compaction p99 latency regresses under NVMe flush pressure",
                component="wal-compaction",
                category="performance",
                severity="high",
                classification="benchmark",
                description=(
                    'Benchmark log records "wal_compaction_ms p99 182.4 -> 766.1" '
                    "on the NVMe test device."
                ),
                context_model="bench-wal-compaction",
                preconditions=(
                    "NVMe-backed ext4 filesystem with a 256 MB WAL payload"
                ),
                source_ref="bench.py:1",
                file_lines="bench.py:1-10",
                poc_path="bench.py",
                artifact_path="bench.log",
                artifact_sha256=artifact_sha256,
                evidence_dir=".",
            )
            blocked_step1_error = ""
            try:
                traced.promote(SLUG, fid, "verified")
            except GateError as exc:
                blocked_step1_error = str(exc)
            brief1 = traced.project_brief(SLUG, eng_dir=eng_dir)
            traced.set_span_output(step1, brief1)

        # Step 2: attach passing trials + NVMe correction, then promote verified.
        with traced.step_span(
            "step2-trials-and-verified-promotion",
            session_id=session_id,
            input_value="Attach 3 NVMe trials, record correction, promote ENG-01",
        ) as step2:
            for trial in (1, 2, 3):
                traced.add_trial(
                    SLUG,
                    fid,
                    group_name="wal-compaction-nvme",
                    trial=trial,
                    result="pass",
                    method="python bench.py --payload-mb 256",
                    evidence_path="bench.log",
                    evidence_text="wal_compaction_ms p99 182.4 -> 766.1",
                )
            traced.add_note(
                SLUG,
                "correction",
                "Correction: the regression reproduces on the NVMe device; "
                "the earlier SATA p99 baseline is invalid for this claim.",
                source="bench.log",
                fid=fid,
            )
            traced.promote(SLUG, fid, "verified")
            brief2 = traced.project_brief(SLUG, eng_dir=eng_dir)
            traced.set_span_output(step2, brief2)

        # Step 3: record the MUST NOT constraint, run a bounded read-only lookup,
        # and render the final deterministic brief.
        with traced.step_span(
            "step3-constraint-and-readonly-lookup",
            session_id=session_id,
            input_value="Record constraint, lookup NVMe records, render final brief",
        ) as step3:
            traced.add_note(
                SLUG,
                "constraint",
                "MUST NOT claim the WAL compaction fix is shipped until a clean "
                "NVMe rerun passes.",
                source="bench.log",
            )
            lookup_output = traced.readonly_find(
                SLUG, "NVMe compaction", limit=4, width=200
            )
            final_brief = traced.project_brief(SLUG, eng_dir=eng_dir)
            traced.set_span_output(step3, final_brief)

    spans: list[dict[str, Any]] = (
        active_tracer.to_openinference_dicts()
        if isinstance(active_tracer, InMemorySpanRecorder)
        else []
    )
    return {
        "slug": SLUG,
        "fid": fid,
        "blocked_step1_error": blocked_step1_error,
        "final_brief": final_brief,
        "lookup_output": lookup_output,
        "spans": spans,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="3-step srsmem demo with OpenInference/Phoenix spans"
    )
    parser.add_argument(
        "--phoenix",
        action="store_true",
        help="stream live spans to Arize Phoenix (requires srsmem[phoenix])",
    )
    parser.add_argument(
        "--project-name",
        default="srsmem-agent-demo",
        help="Phoenix project name (default: srsmem-agent-demo)",
    )
    parser.add_argument(
        "--endpoint",
        default=None,
        help="Phoenix collector endpoint (optional)",
    )
    parser.add_argument(
        "--work-dir",
        default=None,
        help="Directory for the demo store (default: temporary directory)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="emit the demo result as JSON",
    )
    parser.add_argument(
        "--session-id",
        default=SESSION_ID,
        help=f"OpenInference session.id (default: {SESSION_ID})",
    )
    args = parser.parse_args(argv)

    tmp: Any = None
    if args.work_dir:
        work_dir = Path(args.work_dir)
    else:
        tmp = tempfile.TemporaryDirectory()
        work_dir = Path(tmp.name) / "demo-run"

    try:
        if args.phoenix:
            try:
                cm = (
                    contextlib.redirect_stdout(sys.stderr)
                    if args.json
                    else contextlib.nullcontext()
                )
                with cm:
                    tracer: Any = configure_phoenix_tracer(
                        project_name=args.project_name,
                        endpoint=args.endpoint,
                    )
            except RuntimeError as exc:
                sys.stderr.write(f"{exc}\n")
                return 1
        else:
            tracer = InMemorySpanRecorder()
        result = run_3step_demo(
            work_dir,
            tracer=tracer,
            session_id=args.session_id,
        )
    finally:
        if tmp is not None:
            tmp.cleanup()

    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True, default=str, allow_nan=False))
    else:
        sys.stdout.write(result["final_brief"])
        print("\n--- read-only lookup ---")
        sys.stdout.write(result["lookup_output"])
        if result["spans"]:
            print(f"\ncaptured {len(result['spans'])} OpenInference spans")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
