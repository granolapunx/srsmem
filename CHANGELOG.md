# Changelog

All notable changes to the public `srsmem` package are documented here.

## `v0.2.2` — 2027-01-02

Optional stdlib-safe OpenInference / Arize Phoenix telemetry adapter and
3-step traced demo. Core `srsmem` keeps zero third-party runtime dependencies
(`dependencies = []`), and all `v0.2.0` golden projection outputs and SHA-256
hashes remain unchanged.

### Added
- **Optional OpenInference / Arize Phoenix telemetry adapter (`src/srsmem/telemetry.py`):**
  stdlib-safe `TracedStore`, `InMemorySpanRecorder`, `RecordedSpan`, and lazy
  `configure_phoenix_tracer(...)` emitting OpenInference `CHAIN`, `TOOL`, and
  `RETRIEVER` spans (including fail-closed `srsmem.gate_passed` / `srsmem.gate_error`
  attributes on blocked promotions) with zero required runtime dependencies
  (`dependencies = []` unchanged; optional `phoenix` extra added in `pyproject.toml`).
- **3-step traced demo (`examples/arize_phoenix_3step_demo.py`):** runnable
  engineering-profile workflow demonstrating blocked promotion, trial-backed
  verification, constraint recording, `?mode=ro` lookup, and brief projection
  in zero-dependency `--json` mode or live `--phoenix` OTLP mode.
- **Documentation & tests (`README.md`, `docs/assets/srsmem-phoenix-trace.png`, `tests/test_telemetry_openinference.py`):**
  added Quickstart tracing instructions, a Phoenix trace waterfall screenshot
  showing a blocked promotion gate, and 10 stdlib unit/integration tests.

## `v0.2.1` — 2026-12-31

Fail-closed input, strict-JSON, and SQLite state-gate hardening release plus an
architecture comparison diagram in `README.md`. Projection formatting, brief
content, and all `v0.2.0` golden SHA-256 hashes remain unchanged; the `v0.2.0`
git tag stays pinned to the exact evaluated codebase reported in
`docs/evaluation.md`.

### Fixed & Hardened
- **Slug traversal and newline smuggling (`src/srsmem/cli.py`, `src/srsmem/record.py`):**
  validate engagement slugs before creating directories or opening stores,
  rejecting path traversal segments and embedded/trailing `\n` or `\r`
  characters.
- **Strict JSON, overflow, and UTF-16 surrogate gates (`src/srsmem/record.py`, `src/srsmem/results.py`):**
  reject `NaN`, `Infinity`, numeric overflows (such as `1e400`), non-object
  summary JSON files, and lone UTF-16 surrogates in record keys or values
  fail-closed at parse, validation, and canonical-hash boundaries.
- **Read-only SQLite URI escaping and write guards (`src/srsmem/store.py`):**
  percent-encode file paths in `file:...?mode=ro` URIs and enforce
  `_require_writable()` in internal status updates (`_set_status`).
- **Trial, stage-2 artifact, and chain state gates (`src/srsmem/store.py`):**
  subtract conflicting non-passing trials for the same `(group, trial)` pair
  during promotion accounting, persist `artifact_path` existence and
  `artifact_sha256` verification across all promotions at or beyond stage 2,
  enforce single-line non-empty chain IDs on write to match export validation,
  and block double-closing already-closed chains.
- **Regression suite (`tests/test_adv_*.py`):** added 13 adversarial test
  modules (70 new test cases, 111 total) covering all hardened boundaries.

### Documentation
- Added the Markdown Handoff vs. `srsmem` architecture comparison diagram
  (`docs/assets/srsmem-ab-comparison.svg` and editable
  `docs/assets/srsmem-ab-comparison.excalidraw`) and embedded it in `README.md`.

## `v0.2.0` — 2026-12-28

First complete public release of the projection renderer, deterministic SQLite
record store, bounded read-only lookup layer, dual-domain (`security` +
`engineering`) profiles, and multi-study evaluation documentation.

### Added
- **Gated stdlib SQLite store (`src/srsmem/store.py`):** relational record store
  enforcing deterministic lifecycle promotions, trial thresholds, Stage-1
  runtime-classification guards, verbatim evidence quote-binding, artifact
  SHA-256 verification, independent checker sign-off, linked `dead_end` notes on
  rejection, single active `NEXT` overview enforcement, and 400-character note
  supersession (`GateError` on direct status edits).
- **Bounded read-only lookups (`src/srsmem/lookup.py`):** `find`, `show`,
  `list`, `note list`, `chain-list`, and `coverage` queries opening SQLite via
  `?mode=ro` when `--reason` is omitted, carrying explicit
  data-not-instructions banners, and supporting optional `--reason` audit
  logging in `lookups`.
- **Unified `srsmem` / `sr` CLI (`src/srsmem/cli.py`, `pyproject.toml`):**
  exposes both `srsmem` and `sr` console scripts so gate and lookup commands
  rendered inside current-state briefs execute directly against local stores.
- **Software-engineering domain profile (`--domain engineering`):**
  first-class lifecycle (`hypothesis` → `analyzed` → `verified` → `approved` →
  `shipped` / `rejected`), classifications (`design`, `unit`, `integration`,
  `benchmark`, `build`), `## DELIVERABLES / RELEASE` brief rendering, and golden
  synthetic fixture in `examples/synthetic-engineering-workflow/`.
- **Constraint prohibition projection:** `kind: constraint` notes matching
  `never`, `forbid*`, or `prohibit*` project into `## MUST NOT CLAIM / NEGATIVES`
  without pulling descriptive `dead_end` prose into prohibitions.
- **Post-cutoff third-party public audit fixtures & Study 3 artifacts:**
  exported step-6 `srsmem-record/v1` records, rendered briefs, and `SHA256SUMS`
  for `gearbox-midas-v2-2026-12` (`examples/post-cutoff-gearbox-midas/`) and
  `obol-charon-dkg-2026-12` (`examples/post-cutoff-obol-charon/`), paired with
  `results/post-cutoff-study3-{instrument.json,summary.json,summary.md}`.
- **Documentation & evaluation synthesis:** added `docs/cli-reference.md`,
  `docs/roadmap-and-ablations.md`, `results/README.md`, anonymized Test 13
  four-confound sensitivity audit (Part I of `docs/evaluation.md`), and three
  de-confounded `v0.2.0` follow-up studies (Part II of `docs/evaluation.md`).

### Planned for `v0.2.2` / `v0.3.0`
- `sr chain replace` / `sr chain update` to avoid proactive step-1 chain-ID
  collisions.
- Claim-linked correction supersession / compaction guidance to bound
  `## CORRECTIONS` growth on 10+ step workflows without silently dropping
  reversals.
- Domain `--classification` and target-status enum hints directly in CLI
  `--help` output.
