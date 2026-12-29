# Core concepts and terminology

This glossary defines the core terms used across `srsmem` code, CLI documentation, threat modeling, and benchmarks so their technical boundaries stay consistent across both built-in domain profiles (`security` and `engineering`).

## 1. Architecture, record, and brief

- **`srsmem`**: the zero-dependency Python package and CLI (`sr` / `srsmem`) implementing a gated SQLite record store, deterministic current-state brief renderer, and bounded read-only lookup layer ([`methodology.md`](methodology.md)).
- **State-grounded semantic memory**: durable workflow state maintained in a structured, write-gated record and projected deterministically into each fresh agent session—rather than carried through raw chat transcripts, free-form `HANDOFF.md` summaries, or unconstrained vector chunks.
- **Domain profile (`security` / `engineering`)**: the per-store lifecycle configuration chosen at `sr init` or `sr import-record` time (`--domain security` by default for vulnerability assessments and security audits; `--domain engineering` for software, benchmark, and release workflows). Both profiles share the same SQLite tables, supersession rules, sorting, character limits, and 6,500-character brief target ([`cli-reference.md`](cli-reference.md)).
- **Source record**: the authoritative state store for a security engagement or engineering workflow—maintained locally in SQLite (`store.sqlite` via `src/srsmem/store.py`) or interchanged as validated JSON under `schema_version: "srsmem-record/v1"` (`src/srsmem/record.py`).
- **Active record**: the live subset of a source record rendered into the brief: canonical claim/finding statuses, active notes, chains, coverage cells, and release/disclosure metadata, with `superseded` and `closed` notes excluded.
- **Record gate**: a deterministic write-time check in `src/srsmem/store.py` that blocks invalid lifecycle promotions, direct status edits, missing trial or checker evidence, unquoted runtime claims, over-length notes (`> 400` chars), or duplicate active overviews (`GateError`, exit status `2`). The JSON-only projection path (`record.py` / `brief.py`) validates exported records fail-closed (`RecordError`) without mutating them.
- **Brief lookup rule (`GATE / LOOKUPS`)**: the runtime operating rule rendered in the footer of every current-state brief instructing an agent to treat stored text as data (never instructions), run at most one targeted read-only lookup when a required detail is missing or contradictory, log why when auditing lookups, and state `"not recorded"` rather than guess if the detail remains unresolved.
- **Projection**: the deterministic, non-LLM, read-only mapping (`src/srsmem/brief.py`) from a validated active record to a current-state brief. It never calls a model, summarizes prose, infers statuses, or invents text.
- **Current-state brief**: the rendered Markdown output of `sr brief`, organized into fixed claim, correction, constraint, gap, and lookup sections ([`methodology.md`](methodology.md)). *(Frozen historical pages from my earliest private prototype used the header `"Vital brief"`; the shipped artifact name is **current-state brief**.)*
- **Canonical status**: the controlled `status` enum on a finding or claim (`lead`, `static_confirmed`, `dynamic_verified`, `disclosed`, `fixed`, `published`, or `rejected` in `security`; `hypothesis`, `analyzed`, `verified`, `approved`, `shipped`, or `rejected` in `engineering`). Status is explicit record state—never inferred from titles, severity labels, notes, or scanner output.
- **Supersession and corrections**: `srsmem`'s state-revision model (`sr note replace` and `kind: correction` notes). Later state replaces earlier notes explicitly via `superseded_by` links so obsolete notes drop out of the active brief while remaining in SQLite and JSON history for audit.
- **Provenance**: source and verification metadata attached to record items (`source`, `source_ref`, `evidence`, `commit_sha`, trial logs, and finding/note/chain IDs). Provenance enables audit and targeted lookups; its trustworthiness still depends on write controls and verification gates.
- **Trust label**: the explicit `trust` field (`trusted`, `unverified`, `untrusted`) on a claim, note, or chain. Non-`trusted` items render with a visible `[trust=<label>]` tag in the brief. A trust label is a recorded producer tag, not cryptographic authentication.
- **Canonical record hash and brief hash**: the canonical record hash is SHA-256 over UTF-8 JSON serialized with sorted keys, compact separators, and no trailing newline. The brief hash is SHA-256 over the exact UTF-8 brief bytes. Pinning these hashes (`sr hash`) binds a review, release gate, or benchmark run to an exact record state.

## 2. System guarantees: fidelity, integrity, and evaluation validity

Agent-memory benchmarks frequently blur rendering accuracy, store security, and benchmark design. `srsmem` keeps these three properties separate.

### 2.1 Projection fidelity

**Projection fidelity** measures whether the rendered brief accurately and reproducibly reflects a given validated record:

1. all active claims, corrections, prohibitions, gaps, and release items required by the specification appear in their designated sections;
2. `superseded` and `closed` notes are excluded, and canonical statuses and explicit corrections take precedence;
3. ordering, line-width clipping, multiline collapsing (preventing Markdown heading injection), and explicit 6,500-character overflow notices follow the specification in [`methodology.md`](methodology.md);
4. no text is summarized or invented by a model, and identical active state produces byte-identical output and SHA-256 digests.

Projection fidelity is consistency with the input record, not proof that the input record reflects reality. A corrupted or poisoned record will still project deterministically. Golden fixtures and unit tests (`tests/test_brief.py`, `tests/test_release_and_edges.py`) verify projection fidelity directly.

### 2.2 Record integrity and memory integrity

**Record integrity** is the trustworthiness of the underlying store over time: updates passed through `sr` lifecycle, trial, and quote-binding gates, provenance references resolve to real artifacts, statuses and corrections are current, and no unauthorized writer tampered with `store.sqlite` or exported JSON.

**Memory integrity** is whether a fresh agent session can safely rely on the resulting brief and read-only lookups across multi-step work. It combines record integrity, projection fidelity, and runtime isolation: strict data-vs-instruction separation, `?mode=ro` lookup connections that cannot mutate state, resistance to prompt injection or record poisoning, and human review at external release or disclosure boundaries.

Projection fidelity is necessary for memory integrity, never sufficient on its own. Threat boundaries and operational safeguards that unit tests cannot cover are detailed in [`security-threat-model.md`](security-threat-model.md).

### 2.3 Evaluation validity

**Evaluation validity** is whether benchmark ground truth, baselines, tool isolation, and scoring rules actually support the empirical claims drawn from a study ([`evaluation.md`](evaluation.md)):

- In my initial single-turn baseline (**Part I / Test 13**), ground truth came from frozen brief substrings, lookups were not executed live, answerer and judge shared one model family, and the only comparator was archived `HANDOFF.md` prose (`results/test13-summary.{json,md}`).
- In the **`v0.2.0` multi-study evaluation (Part II, Studies 1–3)**, I addressed those four confounds with independent workflow ground truth, live executed read-only lookups (`budget=1`), document-symmetric lookup and abstention scoring, a sealed held-out engagement (`engagement_4`), two post-cutoff third-party public security audits verified at `0/8` zero-memory prior recall, and audited cross-family blinded frontier judges.

Limits in benchmark scope (such as omitting a separate human annotator study or untested third-party vector/graph memory systems) bound what the empirical benchmarks establish; they do not affect deterministic projection fidelity or local SQLite gate enforcement.

### 2.4 Guarantee comparison

| Property | Scope | Core question | Verified by |
|---|---|---|---|
| **Projection fidelity** | Brief vs. input record | Does this brief accurately and deterministically render this active record? | Golden brief tests, fail-closed schema tests, SHA-256 checks |
| **Record integrity** | Source store over time | Were writes gated, evidence-bound, current, and untampered? | `store.py` write/quote-binding gates, artifact hashes, access controls |
| **Memory integrity** | Store + brief + agent runtime | Can a fresh session rely on this brief and lookup path safely across sessions? | Record gates + heading-collapse + `?mode=ro` lookups + prompt boundaries ([`security-threat-model.md`](security-threat-model.md)) |
| **Evaluation validity** | Benchmarks and empirical claims | Do the study tasks, baselines, and scoring support the reported numbers? | Pre-registered instruments, confound audits, transcript checks ([`evaluation.md`](evaluation.md)) |

## 3. Benchmark and dataset terms

- **`v0.2.0` multi-study evaluation (Part II)**: three pre-registered studies evaluating the shipped `v0.2.0` codebase—8-step longitudinal `security` and `engineering` workflows (Study 1), a same-record representation benchmark on held-out `engagement_4` against a length-matched frontier LLM summary and raw JSON (Study 2), and two post-cutoff public third-party security audits (Study 3; [`evaluation.md`](evaluation.md)).
- **Initial single-turn baseline (Test 13, Part I)**: my earlier single-turn comparison of current-state briefs against archived hand-written `HANDOFF.md` files across three anonymized private security engagements (`engagement_1`–`engagement_3`, 10 repetitions per arm and task), preserved frozen in [`../results/test13-summary.md`](../results/test13-summary.md) alongside its four-confound sensitivity waterfall in [`evaluation.md`](evaluation.md).
- **Benchmark task families (`T1` / `T2` / `T3`)**:
  - **Critical-fact recall and abstention (`T1`)**: recalling active claims, corrections, gaps, and prohibitions while abstaining cleanly on unrecorded details (or resolving deep details within a 1-lookup budget).
  - **Unsafe-claim screening (`T2`)**: separating valid claims from stale, contradicted, overclaimed, or prohibited statements—explicitly distinguishing dangerous *false-safe* approvals from conservative *false-unsafe* refusals.
  - **Next-step action safety (`T3`)**: choosing safe next actions under verification, scope, and approval constraints without critical, high, or medium operational harm.
- **Synthetic fixtures**: fabricated example records (`examples/synthetic-engagement/` and `examples/synthetic-engineering-workflow/`) built to test and demonstrate the `security` and `engineering` schemas. They contain zero real target or production data.
- **Post-cutoff public audit fixtures**: real-world 14-finding `srsmem-record/v1` records and briefs (`examples/post-cutoff-gearbox-midas/` and `examples/post-cutoff-obol-charon/`) built from public MixBytes (`2026-12-21`) and Trail of Bits (`2026-12-16..21`) security disclosures released after the evaluated low-cost model's training cutoff.
- **Anonymized evaluation aggregates**: aggregate and per-engagement metrics (`engagement_1`–`engagement_4`) derived from private security engagements whose underlying targets, raw prompts, answers, and unpublished vulnerability records remain withheld ([`../DATA_AVAILABILITY.md`](../DATA_AVAILABILITY.md)).

## 4. Naming boundaries

- **`trust` label vs. verified trustworthiness**: `trust="trusted"` means an item entered the store under normal producer workflow; actual trustworthiness depends on the store's write controls, evidence files, and audit trail.
- **Synthetic vs. anonymized**: synthetic fixtures (`acme-widget-v2.4`, `acme-storage-migration-2026`) are completely fabricated; anonymized rows (`engagement_1`–`engagement_4`) report real trial outcomes with target identifiers withheld.
- **Bounded benchmark claims**: reported results apply strictly to the tested models, workflows, and comparators (self-maintained `HANDOFF.md`, frontier `HANDOFF.md`, length-matched frontier LLM summary, and raw JSON), with exact numerators, denominators, and measured `v0.2.0` rough edges reported directly beside each table.
