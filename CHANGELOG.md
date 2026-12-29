# Changelog

All notable changes to the public `srsmem` package are documented here.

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

### Planned for `v0.2.1` / `v0.3.0`
- `sr chain replace` / `sr chain update` to avoid proactive step-1 chain-ID
  collisions.
- Claim-linked correction supersession / compaction guidance to bound
  `## CORRECTIONS` growth on 10+ step workflows without silently dropping
  reversals.
- Domain `--classification` and target-status enum hints directly in CLI
  `--help` output.
