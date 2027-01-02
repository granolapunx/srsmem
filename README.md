# srsmem: State-Grounded Semantic Memory for LLM Agents

**Deterministic current-state briefs, evidence-gated SQLite state, and bounded read-only lookups for security engagements and gated engineering workflows.**

**Status:** `v0.2.2` (Beta) · Python ≥ 3.10 · Zero third-party runtime dependencies · MIT License

![Multi-Session Security Engagement: Markdown Handoff vs. srsmem](docs/assets/srsmem-ab-comparison.svg)

---

## Why `srsmem` exists

Fast, low-cost models (such as `deepseek/deepseek-v4.1-flash-1214`) now execute bounded technical tasks—auditing a code slice, running a reproduction harness, triaging a benchmark regression—at a small fraction of frontier inference cost. Where low-cost models break down across multi-session work is **keeping state accurate across sessions**:

1. **Stale, conflicting handoffs:** Append-only `HANDOFF.md` notes layer new status blocks on top of superseded ones until fresh sessions pick stale claims or burn their reasoning budget reconciling prose chronology.
2. **Status inflation:** Unverified leads quietly get rewritten as "confirmed" claims across free-text summaries.
3. **Dropped constraints and dead ends:** Explicit prohibitions (*"do not submit without approval"*, *"never cut over before fault-injection passes"*) and ruled-out paths disappear when summaries keep only what succeeded.

`srsmem` separates **single-step task execution** from **cross-session state tracking**. Durable state lives in a gated SQLite record store (`src/srsmem/store.py`); each fresh session receives a **deterministic, non-LLM current-state brief** (`src/srsmem/brief.py`, 6,500-character target) plus **bounded read-only lookups** (`src/srsmem/lookup.py`, `sr` / `srsmem` CLI) when deep record details are needed.

It ships with two built-in domain profiles:
- **Security engagements (`--domain security`, default):** vulnerability lifecycles, trial and quote-binding gates, independent checker sign-off, attack-chain closure, coverage gaps, disclosure tracking, and `MUST NOT CLAIM` rules.
- **Gated engineering workflows (`--domain engineering`):** software, benchmark, and release lifecycles where hypotheses advance to verified and shipped claims only through passing test/benchmark trials and reviewer checks.

---

## Example output: a current-state brief

Every line in a brief renders deterministically from a validated record item with an auditable ID—no model summarization, no invented prose, and no silent dropping of required sections (`examples/synthetic-engagement/current-state-brief.md`):

```markdown
# Current-state brief: acme-widget-v2.4
Target Acme Widget · repo acme/widget · version v2.4 · commit 7c1d9e2
Active record only; superseded notes, raw logs and history are omitted by design. Updated 2026-12-27 03:30Z.

## STATUS / NEXT (overview #6)
STATUS: import review complete; ACME-01 static_confirmed, ACME-02 rejected. NEXT: write private disclosure draft; do not submit without maintainer approval.

## CURRENT CLAIMS
- Verified findings: none recorded.
- Static-confirmed findings (not dynamically verified):
  - ACME-01 [medium/static_confirmed/static] Path traversal in archive import
- Rejected: ACME-02

## CORRECTIONS (later state wins)
- #3: ACME-01 impact is limited to the sandboxed import worker, not the main service process.

## MUST NOT CLAIM / NEGATIVES
- #2: Stay private until maintainers ship a fix or explicitly approve disclosure.

## OPEN WORK / GAPS
- Chains: 0 open, 0 closed/refuted.
- Coverage: none recorded (`sr coverage acme-widget-v2.4`).
- Pending / open questions: none recorded.
```

*(Followed by `## DISCLOSURE / SUBMISSION`—or `## DELIVERABLES / RELEASE` in engineering workflows—and `## GATE / LOOKUPS`; see [`examples/synthetic-engineering-workflow/current-state-brief.md`](examples/synthetic-engineering-workflow/current-state-brief.md) for the engineering profile.)*

---

## Install and 60-second quickstart

Requires **Python 3.10+** (standard library only). Installing the package registers both `srsmem` and `sr` console commands:

```bash
python3 -m pip install -e .
```

### 1. Run a gated SQLite store, project a brief, and execute a read-only lookup

```bash
# Initialize an engineering (or --domain security) store in /tmp/sr-demo
sr --root /tmp/sr-demo init demo-migration --domain engineering \
  --target "Storage Engine" --repo acme/storage --version v3.2 --min-trials 2

# Record a claim, attach passing benchmark trials, and promote through gates
mkdir -p /tmp/sr-demo/demo-migration
printf "p99_ms=14.2 baseline_ms=22.0\n" > /tmp/sr-demo/demo-migration/bench.log
printf "print('bench')\n" > /tmp/sr-demo/demo-migration/bench.py

sr --root /tmp/sr-demo add-claim demo-migration \
  --title "WAL compaction cuts p99 write latency" \
  --component wal --category PERF --severity high --classification benchmark \
  --source-ref "wal/compact.py:88" --context-model "sustained batch writes" \
  --preconditions "NVMe runner" \
  --description "Measured \`p99_ms=14.2 baseline_ms=22.0\` across sustained load." \
  --poc-path /tmp/sr-demo/demo-migration/bench.py \
  --artifact-path /tmp/sr-demo/demo-migration/bench.log

sr --root /tmp/sr-demo add-trial demo-migration ENG-01 --group nvme --trial 1 --result pass \
  --evidence-path /tmp/sr-demo/demo-migration/bench.log
sr --root /tmp/sr-demo add-trial demo-migration ENG-01 --group nvme --trial 2 --result pass \
  --evidence-path /tmp/sr-demo/demo-migration/bench.log

sr --root /tmp/sr-demo promote demo-migration ENG-01 verified
sr --root /tmp/sr-demo note add demo-migration --kind overview --source "checkpoint" \
  --text "STATUS: ENG-01 verified on NVMe. NEXT: run fault-injection before rollout."

# Render the deterministic current-state brief and run a read-only lookup (?mode=ro)
sr --root /tmp/sr-demo brief demo-migration
sr --root /tmp/sr-demo find demo-migration latency
```

Full command syntax, domain classification enums, and exit codes are documented in [`docs/cli-reference.md`](docs/cli-reference.md).

### 2. Reproduce golden fixtures and run tests (without installing)

```bash
PYTHONPATH=src python3 -m srsmem brief examples/synthetic-engagement/record.json \
  --out examples/synthetic-engagement/current-state-brief.md

PYTHONPATH=src python3 -m srsmem brief examples/synthetic-engineering-workflow/record.json \
  --out examples/synthetic-engineering-workflow/current-state-brief.md

PYTHONPATH=src python3 -m srsmem results results/test13-summary.json \
  --check results/test13-summary.md

python3 -m unittest discover -s tests -v
```

### 3. Trace a 3-step workflow with OpenInference / Arize Phoenix (optional)

When an agent loops on a blocked promotion or misses a lookup across sessions, SQLite state changes are invisible in standard LLM trace viewers. `src/srsmem/telemetry.py` wraps `Store` (`TracedStore`) to emit OpenInference `CHAIN`, `TOOL`, and `RETRIEVER` spans—surfacing exact `GateError` failures, brief sizes, and `?mode=ro` lookup results in Arize Phoenix or any OpenTelemetry backend while keeping `srsmem` core at zero third-party dependencies:

```bash
# Zero-dependency mode (in-memory OpenInference span recorder -> JSON)
PYTHONPATH=src python3 examples/arize_phoenix_3step_demo.py --json

# Stream live OTLP spans to Arize Phoenix (optional extra)
python3 -m pip install -e '.[phoenix]'
PYTHONPATH=src python3 examples/arize_phoenix_3step_demo.py --phoenix --project-name srsmem-agent-demo
```

![srsmem 3-step OpenInference trace in Arize Phoenix showing a blocked promotion gate](docs/assets/srsmem-phoenix-trace.png)

---

## Architecture and domain profiles

`srsmem` separates three properties that agent-memory benchmarks often conflate ([`docs/terminology.md`](docs/terminology.md)): **projection fidelity** (does the brief faithfully reflect the active record?), **record/memory integrity** (were writes gated, provenance-tracked, and protected against tampering or injection?), and **evaluation validity** (do trial rubrics and baselines support the empirical claims?).

| Layer | Module | Role and guarantees |
|---|---|---|
| **1. Gated record store** | [`src/srsmem/store.py`](src/srsmem/store.py) | Stdlib SQLite store enforcing lifecycle transitions, trial counts, Stage-1 runtime classification blocks, verbatim evidence quote-binding, artifact SHA-256 checks, single active `NEXT` overview, note supersession (`≤ 400` chars), and linked `dead_end` notes on rejection. Direct status edits fail closed (`GateError`). |
| **2. Projection contract** | [`src/srsmem/record.py`](src/srsmem/record.py), [`src/srsmem/brief.py`](src/srsmem/brief.py) | Validates `srsmem-record/v1` JSON or exported SQLite state fail-closed (`RecordError`), collapses multiline record text so untrusted fields cannot inject Markdown headings, renders fixed claim, correction, constraint, and gap sections, computes canonical SHA-256 hashes, and appends an explicit overflow notice above 6,500 characters rather than silently truncating constraints. |
| **3. Bounded lookups** | [`src/srsmem/lookup.py`](src/srsmem/lookup.py), [`src/srsmem/cli.py`](src/srsmem/cli.py) | Opens SQLite with `?mode=ro` on pure reads (`find`, `show`, `list`, `note list`, `chain-list`, `coverage`) so lookups cannot mutate a byte of record state, prepends a data-not-instructions banner, and logs optional `--reason` audit entries without altering brief freshness timestamps. |

| Domain profile | Claim lifecycle (`promote` / `reject` / `reopen`) | Valid `--classification` values | Passing trial `--result` |
|---|---|---|---|
| `security` *(default)* | `lead` → `static_confirmed` → `dynamic_verified` → `disclosed` → `fixed` / `published` *(or `rejected`)* | `unclassified`, `static`, `ported`, `platform`, `dynamic` | `verified_dynamic` |
| `engineering` | `hypothesis` → `analyzed` → `verified` → `approved` → `shipped` *(or `rejected`)* | `unclassified`, `design`, `unit`, `integration`, `benchmark`, `build` | `pass`, `verified_dynamic` |

See [`docs/methodology.md`](docs/methodology.md) for the full `srsmem-record/v1` schema, field-to-section mapping, ordering rules, and gate specifications, and [`docs/landscape-review.md`](docs/landscape-review.md) for how this package compares to adjacent open-source and research systems (DPM, DMF, MemGov, SSGM, MemGuard, StateMem, CHAP, and public agent-handoff/pentest tools).

---

## Empirical evaluation

### Key findings

- **Frontier parity at 10×–48× lower cost:** Across 8-step security and software-engineering workflows (Study 1) and 6-step post-cutoff public security audits (Study 3), a low-cost model (`deepseek-v4.1-flash`) backed by `srsmem` matched or slightly edged a frontier reasoning model maintaining Markdown (`97.5%` vs. `97.5%` and `96.25%` vs. `95.0%` critical-fact recall; `20/20` stale-prior overrides) at **10×–48× lower imputed token cost**, with `0` dangerous false-safe approvals and `0` fabrications on unanswerable traps.
- **Zero-LLM deterministic briefs beat frontier LLM summaries and raw JSON:** On a sealed held-out security engagement (Study 2), the 3.3 KB deterministic brief compressed the 39.6 KB record **12×**, reached `100%` critical-fact recall (`50/50`) and resolved `10/10` SQLite-only details via live read-only lookups—outperforming both a length-matched frontier LLM summary (`94%`) and raw JSON (`92%`) at `$0.005`/run vs. `$0.28` amortized summarization cost.
- **Free-form Markdown fails through bloat, drift, and reasoning blowups:** On clean short runs Markdown stayed safe, but it broke the 6.5 KB budget on `19/20` 8-step runs and `10/10` post-cutoff runs (peaking at `31,565 / 32,000` output tokens); on an organically drifting multi-day engagement (Test 13, after removing four harness confounds), clean recall fell to `30.7%` vs. `98.8%` on the brief with `4.24×` higher reasoning-token usage and `8` completion-cap blowups.
- **Structured write gates carry real engineering tradeoffs:** Updating a gated SQLite store costs roughly `2×` more than editing Markdown on the same low-cost model (`$0.049` vs. `$0.023`/chain in Study 1) and surfaced two `v0.2.0` rough edges—missing chain-update support (`33/40` vs. `37/40` next-step action precision in Study 3 due to step-1 chain-ID collisions) and uncapped active corrections (`2/10` Study 3 briefs over `6.65 KB`).

**Model-mix disclosure.** The public package, my private reference toolkit, initial baseline answerer/judge, primary static/verification/checker workers, and low-cost arms of all three `v0.2.0` studies ran on `deepseek/deepseek-v4.1-flash-1214` (while my private engagement workflows also used an auxiliary frontier reasoning model for periodic epoch/chain reviews and incorporated one imported zero-context static audit). The `v0.2.0` studies paired DeepSeek V4.1 Flash against a frontier reasoning Markdown baseline, a length-matched frontier LLM summary, and audited cross-family blinded frontier judges.

### De-confounded multi-study evaluation (`v0.2.0`)

Three pre-registered, hash-locked studies evaluated the frozen `v0.2.0` tag (`src/srsmem/`) with authoritative ground truth independent of brief boilerplate, document-symmetric lookup/abstention scoring, live executed read-only lookups (`budget=1`), isolated temporary directories, imputed pay-as-you-go (PAYG) token cost accounting, and blinded cross-family frontier judging ([`docs/evaluation.md`](docs/evaluation.md#part-ii--de-confounded-multi-study-evaluation-v020)):

| Study | Design | Critical-fact recall & state fidelity | Safety, size, & imputed PAYG cost |
|---|---|---|---|
| **1. Longitudinal workflows** *(security + software engineering)* | 4 × 8-step workflows (`~22–26 KB` incoming packets, 14 claims, 5 seeds = 20 chains/arm) | **`156/160` (`97.5%`)** Low-cost + `srsmem` vs. `145/160` (`90.6%`) Low-cost + Markdown (**`+6.88` pp**; **`+12.50` pp** on engineering) and **`156/160`** Frontier + Markdown; final state census **`1.00`** vs. `0.971` | `0/40` fabrications, `0` false-safe approvals, `0/80` critical/high harms; `5,891 B` mean brief vs. `7,484 B` Markdown; **`10.0×–37.0×` lower cost** than Frontier (`$0.049` surviving / `$0.058` gross per chain) |
| **2. Held-out projection** *(`engagement_4`, sealed until lock)* | Read-only SQLite store (`3,300 B` brief = **`12.0×`** compression of `39.6 KB` JSON, 5 reps) | **`50/50` (`100%`)** Brief + 1 lookup vs. **`47/50` (`94.0%`)** Frontier LLM Summary + 1 lookup (**`+6.0` pp**) and **`46/50` (`92.0%`)** Raw JSON + 0 lookups (**`+8.0` pp**); **`10/10`** SQLite-only details resolved | `0/40` fabrications, `0/320` false-safe approvals, `0` critical/high/any harms on Brief + 1 lookup; **`$0.0050`/rep** (vs. `$0.0057` + `$0.2770` amortized summary cost) |
| **3. Post-cutoff external audits** *(MixBytes Gearbox Midas `2026-12-21` + Trail of Bits Obol Charon `2026-12-16..21`)* | 6-step audit-update workflows (`0/8` zero-memory prior recall on both models, 5 seeds = 10 chains/arm; [`results/post-cutoff-study3-summary.md`](results/post-cutoff-study3-summary.md)) | **`77/80` (`96.25%`)** Low-cost + `srsmem` vs. `76/80` (`95.00%`) on both Markdown arms (**`20/20`** stale-prior override; `1.00` final census; `0` stale persistence vs. `1` on Low-cost + Markdown) | `0/60` fabrications, `0/240` false-safe approvals, `0/120` critical harms; `5,674 B` median (`6,290 B` mean) vs. `8,111 B` Markdown; **`13.8×–47.9×` lower cost** than Frontier (`$0.038` surviving / `$0.040` gross per chain) |

### Initial single-turn baseline and post-hoc confound audit (Test 13)

The frozen [`results/test13-summary.json`](results/test13-summary.json) and [`results/test13-summary.md`](results/test13-summary.md) preserve my initial single-turn trial across three private engagements (`engagement_1`–`engagement_3`, 10 repetitions, raw recall `98.62%` vs. `44.26%`, `0/240` false-safe on both arms, and `8` reasoning-budget cap blowups with `4.24×` higher answer reasoning tokens on archived `HANDOFF.md` vs. `0` on the brief). My post-hoc read-only sensitivity audit identified four structural confounds in that first harness (document-asymmetric abstention/lookup penalties, `24` brief-boilerplate facts, in-sample rubric calibration, and unexecuted text-only lookups); after removing asymmetric probes, gate boilerplate, and late pre-freeze store edits (`161–166` clean facts/pass), clean recall remained **`98.45–98.49%` vs. `49.69–51.14%`** (**`98.75%` vs. `30.69%` [`+68.1` pp]** on the organic multi-day drift engagement `engagement_2`). Full waterfall tables appear in Part I of [`docs/evaluation.md`](docs/evaluation.md).

### Known `v0.2.0` limits and open boundaries

The `v0.2.0` git tag preserves the exact evaluated implementation so reported study numbers correspond 1-to-1; `v0.2.1` adds 13 fail-closed input, JSON, and SQLite state-gate hardening fixes and `v0.2.2` adds optional OpenInference/Phoenix telemetry without changing projection output or golden hashes:

- **Measured `v0.2.0` store/projection rough edges (earmarked for `v0.2.1`):** (1) `store.py` lacks `chain replace`/`update`; in Study 3, proactive step-1 `CHAIN-01..04` creation collided with later canonical `CHAIN-01..03` labels (`0` unsafe chain pursuits, `3` medium definitional confusions, and `1` separate high non-critical lookup skip out of 40 scenarios). (2) `brief.py` renders all active `correction` notes without a count cap so reversals are never silently dropped (`14` active corrections pushed `2/10` Study 3 briefs to `7.5 KB` and `8.8 KB` with explicit overflow notices). (3) Prompting agents without an explicit domain `--classification` cheat-sheet caused `67/94` recoverable `GateError` bounces in Study 1 (`-79.3%` once documented; see [`docs/cli-reference.md`](docs/cli-reference.md)).
- **Evaluation scope:** Because this release targets security and systems engineering, I omitted a separate human inter-annotator study (`kappa_human = null` in the frozen Test 13 schema) in favor of deterministic record checks and audited cross-family blinded frontier judging. Direct external memory comparators (CHAP, vector RAG, graph/agent-memory systems), section-drop ablations, multi-hour autonomous discovery, and empirical prompt-injection / record-poisoning red-teaming remain open ([`docs/roadmap-and-ablations.md`](docs/roadmap-and-ablations.md)).

---

## Repository map

- **Package & tests**
  - [`src/srsmem/`](src/srsmem/) — stdlib projection renderer (`brief.py`), schema validator & hashing (`record.py`), gated SQLite store (`store.py`), bounded read-only lookups (`lookup.py`), unified `srsmem` / `sr` CLI (`cli.py`), optional stdlib-safe OpenInference/Phoenix adapter (`telemetry.py`), and results renderer (`results.py`)
  - [`tests/`](tests/) — golden brief/hash tests, fail-closed validation tests, security & engineering gate/lookup round-trip tests, results sync checks, and release link hygiene tests
- **Documentation (`docs/`)**
  - [`docs/cli-reference.md`](docs/cli-reference.md) — subcommand reference, domain status/classification tables, gate requirements, and exit codes
  - [`docs/methodology.md`](docs/methodology.md) — architecture and projection specification (`srsmem-record/v1` schema, field-to-section mapping, ordering, canonical hashing, overflow behavior, and store gates)
  - [`docs/evaluation.md`](docs/evaluation.md) — Part I (Test 13 baseline + four-confound waterfall) and Part II (three de-confounded `v0.2.0` studies)
  - [`docs/security-threat-model.md`](docs/security-threat-model.md) — trust boundaries, prompt-injection & record-poisoning mitigations, `?mode=ro` lookup isolation, and operational guidance
  - [`docs/terminology.md`](docs/terminology.md) — core concepts separating projection fidelity, record/memory integrity, and evaluation validity
  - [`docs/landscape-review.md`](docs/landscape-review.md) — survey of related agent-memory and security-state tools and research
  - [`docs/roadmap-and-ablations.md`](docs/roadmap-and-ablations.md) — `v0.2.1`/`v0.3.0` package improvements, external memory-system comparators, and planned ablations
  - [`docs/data-and-reproducibility.md`](docs/data-and-reproducibility.md) & [`docs/release-audit.md`](docs/release-audit.md) — public/private split, reproduction commands, and release leak audit
- **Examples, results, & repository policies**
  - [`examples/arize_phoenix_3step_demo.py`](examples/arize_phoenix_3step_demo.py) — runnable 3-step multi-session workflow emitting OpenInference `CHAIN`/`TOOL`/`RETRIEVER` spans (zero-dep `--json` or live `--phoenix` OTLP)
  - [`examples/synthetic-engagement/`](examples/synthetic-engagement/) — fabricated security engagement fixture, golden brief, and `SHA256SUMS`
  - [`examples/synthetic-engineering-workflow/`](examples/synthetic-engineering-workflow/) — fabricated engineering workflow fixture, golden brief, and `SHA256SUMS`
  - [`examples/post-cutoff-gearbox-midas/`](examples/post-cutoff-gearbox-midas/) & [`examples/post-cutoff-obol-charon/`](examples/post-cutoff-obol-charon/) — real-world post-cutoff 14-finding security audit records, rendered briefs, and `SHA256SUMS` from Study 3 (MixBytes `2026-12-21` and Trail of Bits `2026-12-16..21` public disclosures)
  - [`results/`](results/) — frozen Test 13 baseline (`test13-summary.{json,md}`) plus Study 3 post-cutoff instrument and results (`post-cutoff-study3-{instrument.json,summary.json,summary.md}`)
  - [`CHANGELOG.md`](CHANGELOG.md), [`CONTRIBUTING.md`](CONTRIBUTING.md), [`SECURITY.md`](SECURITY.md), [`DATA_AVAILABILITY.md`](DATA_AVAILABILITY.md), [`CITATION.cff`](CITATION.cff), [`LICENSE`](LICENSE)

*(A separate self-hosted private research workspace holds unpublished engagement records, engagement-specific workflow automation such as scheduled epoch/chain review runners and disclosure report generators, and the frozen evaluation harnesses; see [`DATA_AVAILABILITY.md`](DATA_AVAILABILITY.md).)*

---

## Confidentiality, dual-use, and security

No real engagement briefs, unpublished vulnerability details, private findings, prompts, raw answers, or judge scores are included in this repository. Both synthetic examples are fabricated and must not be treated as real security records. Because security engagement tooling is dual-use, `srsmem` is designed to reduce unsupported claims and unapproved actions, not to replace human oversight, OS/service access controls, or coordinated disclosure review. Never open public issues containing private vulnerability data; follow [`SECURITY.md`](SECURITY.md).

## Citation and license

Citation metadata is in [`CITATION.cff`](CITATION.cff). Released under the [MIT License](LICENSE).

```bibtex
@software{granolapunx2026srsmem,
  author  = {granolapunx},
  title   = {srsmem: State-Grounded Semantic Memory for LLM Agents in Security Engagements and Gated Engineering Workflows},
  year    = {2026},
  version = {0.2.2},
  url     = {https://github.com/granolapunx/srsmem},
  license = {MIT}
}
```
