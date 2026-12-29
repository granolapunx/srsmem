# CLI and gate reference (`srsmem` / `sr`)

Installing the package (`python3 -m pip install -e .`) registers two identical
console commands—`srsmem` and `sr`—backed by `src/srsmem/cli.py`. Without
installation, every command also runs via `PYTHONPATH=src python3 -m srsmem ...`.

---

## 1. Global options and exit codes

```text
sr [--root ROOT] [--db DB] <command> ...
```

- `--root ROOT`: parent directory holding `<slug>/store.sqlite` and relative
  evidence artifacts (defaults to `$SRSMEM_ROOT`, or `./records` if unset).
- `--db DB`: explicit SQLite database path (overrides `--root/<slug>/store.sqlite`;
  relative evidence paths resolve against `DB`'s parent directory).
- **Exit codes:**
  - `0` — command succeeded (or `validate` / `results --check` passed).
  - `1` — `validate` found blocking gate issues, or `results --check` detected
    out-of-date generated Markdown.
  - `2` — fail-closed `RecordError` / `GateError`, invalid CLI argument, or I/O
    error (no partial brief or partial status mutation occurs).

---

## 2. Domain profiles, statuses, and classifications

Every store has a `domain` (`security` by default, or `engineering`) chosen at
`init` or `import-record` time. Passing an unrecognized `--classification` or
target status raises `GateError` (exit `2`).

| Property | `--domain security` *(default)* | `--domain engineering` |
|---|---|---|
| Auto-generated ID prefix | `CLAIM-01`, `CLAIM-02`, … *(override via `--prefix` or `--fid`)* | `ENG-01`, `ENG-02`, … *(override via `--prefix` or `--fid`)* |
| Initial unverified status | `lead` | `hypothesis` |
| Stage 1 (static / design) | `static_confirmed` | `analyzed` |
| Stage 2 (runtime verified) | `dynamic_verified` | `verified` |
| Stage 3 (reviewed / signed off) | `disclosed` | `approved` |
| Terminal release status | `fixed`, `published` | `shipped` |
| Ruled-out status (`reject`) | `rejected` | `rejected` |
| Non-runtime `--classification` | `static`, `ported` *(plus initial `unclassified`)* | `design` *(plus initial `unclassified`)* |
| Runtime `--classification` | `dynamic`, `platform` | `unit`, `integration`, `benchmark`, `build` |
| Passing `add-trial --result` | `verified_dynamic` | `pass`, `verified_dynamic` |
| Brief release section heading | `## DISCLOSURE / SUBMISSION` | `## DELIVERABLES / RELEASE` |

Valid `--severity` values (both domains): `critical` (`crit`), `high`, `medium`
(`med`, `moderate`), `low`, `info` (`informational`).  
Valid `--trust` values: `trusted` (default), `unverified`, `untrusted`.

---

## 3. Deterministic promotion gate checklist

Direct status edits (`update-finding --status ...` or `update-claim --status ...`)
always fail closed. Before `sr promote <slug> <fid> <to>` succeeds, `validate`
checks all cumulative requirements up to `<to>`:

1. **Base metadata (all promotions):** non-empty `title`, `component`,
   `severity`, `category`, `description`, `context_model`, `preconditions`, and
   at least one of `source_ref` or `file_lines`.
2. **Stage 1 (`static_confirmed` / `analyzed`):**
   - `classification` must be set (cannot remain `unclassified`).
   - At least one evidence link (`source_ref`, `trials`, or existing
     `evidence_dir`).
   - **Runtime-classification guard:** if `classification` is a runtime class
     (`dynamic`/`platform` or `unit`/`integration`/`benchmark`/`build`), Stage 1
     is blocked unless the claim already has `min_trials` distinct passing
     trials or a passing independent check (`pass` / `pass_with_caveats`). Keep
     incomplete runtime claims at `lead` / `hypothesis`.
3. **Stage 2 (`dynamic_verified` / `verified`):**
   - `classification` must be a runtime class.
   - At least `min_trials` (default `10`, set via `init --min-trials`) distinct
     passing `(group, trial)` rows, each carrying non-empty `--evidence-text` or
     an existing `--evidence-path`.
   - `--poc-path` must point to an existing file, and `--artifact-path` must
     point to an existing non-empty file (matching `--artifact-sha256` if set).
   - **Verbatim quote binding:** at least one quoted (`"..."`, `'...'`, `` `...` ``)
     or fenced code span of `≥ 6` characters inside `description`, `impact`,
     `context_model`, or `preconditions`—and *every* non-template quoted span—must
     appear verbatim (whitespace-normalized) inside the cited trial/evidence/source
     files. Avoid wrapping file paths or prose paraphrases in backticks unless
     that exact string appears inside the evidence log.
4. **Stage 3 (`disclosed` / `approved`):** latest `check-record` verdict must be
   `pass` or `pass_with_caveats`, and `--disclosure-ref` must be set.
5. **Terminal (`fixed`/`published` or `shipped`):** claim must already be at
   Stage 3 (or terminal), and `--fix-version` or `--advisory-url` must be set.

---

## 4. Subcommand reference

### Store initialization and JSON interchange

- `sr init <slug> [--domain security|engineering] [--title T] [--target T] [--repo R] [--version V] [--commit SHA] [--min-trials N] [--local-only] [--notes TEXT]`  
  Create `<root>/<slug>/store.sqlite`. `--local-only` emits the cloud-exfiltration
  warning banner in generated briefs.
- `sr import-record <record.json>`  
  Populate a new SQLite store from a validated `srsmem-record/v1` JSON file.
- `sr export <slug> [--out record.json]`  
  Export SQLite state to validated `srsmem-record/v1` JSON.

### Claims / findings and lifecycle gates

- `sr add-finding <slug> --title TEXT [options]` *(alias: `sr add-claim`)*  
  Create a claim at `lead` (`security`) or `hypothesis` (`engineering`).
  Optional flags: `--fid`, `--prefix`, `--component`, `--surface`, `--category`,
  `--severity`, `--confidence`, `--classification`, `--source`, `--source-ref`,
  `--file-lines`, `--context-model`, `--preconditions`, `--description`,
  `--impact`, `--remediation`, `--poc-path`, `--evidence-dir`, `--artifact-path`,
  `--artifact-sha256`, `--disclosure-ref`, `--fix-version`, `--advisory-url`,
  `--trust`.
- `sr update-finding <slug> <fid> [options]` *(alias: `sr update-claim`)*  
  Update metadata or evidence paths on `<fid>`. (`--status` is forbidden.)
- `sr add-trial <slug> <fid> --trial INT --result RESULT [--group NAME] [--method M] [--evidence-path PATH] [--evidence-text TEXT]`  
  Record a verification or benchmark trial (`UNIQUE(finding, group, trial, result)`).
- `sr check-record <slug> <fid> --verdict pass|pass_with_caveats|fail|needs_work [--checker NAME] [--notes TEXT]`  
  Record an independent review/checker verdict.
- `sr validate <slug> <fid> [--target STATUS]`  
  Print JSON gate diagnostics (`ok`, `issues`, `metrics`); exits `0` if valid,
  `1` if blocked.
- `sr promote <slug> <fid> <to>`  
  Validate and advance `<fid>` to status `<to>`.
- `sr reject <slug> <fid> --reason TEXT --evidence PATH_OR_URI [--commit SHA]`  
  Record a linked `dead_end` note (requiring an existing evidence file or URI
  plus a commit/version reference) and set `<fid>` to `rejected`.
- `sr reopen <slug> <fid> --reason TEXT`  
  Close linked `dead_end` notes and return `<fid>` from `rejected` to
  `lead` / `hypothesis`.

### Durable notes and supersession

Note text is normalized to single spaces and capped at **400 characters**. Valid
`--kind` values: `overview`, `constraint`, `correction`, `decision`, `dead_end`,
`question`, `setup`.

- `sr note add <slug> --kind KIND --text TEXT [--source SRC] [--evidence PATH_OR_URI] [--commit SHA] [--fid FID] [--trust LABEL]`  
  - `overview`, `constraint`, `correction`, `decision`, and `setup` require `--source`.
  - `overview` must contain `NEXT` (case-insensitive), and only one active
    `overview` may exist at a time.
  - `dead_end` requires `--evidence` (existing file or URI) and `--commit`
    (falls back to engagement `commit_sha` / `version`).
- `sr note replace <slug> <id> --text TEXT [--source SRC] [--evidence PATH_OR_URI] [--commit SHA] [--trust LABEL]`  
  Create a new active note of the same kind and mark note `<id>` as `superseded`
  with `superseded_by` pointing to the new ID. Use this to advance `STATUS / NEXT`
  overviews and revise earlier corrections.
- `sr note close <slug> <id> --reason TEXT`  
  Mark active note `<id>` as `closed` so it leaves the active brief while
  remaining in audit history.
- `sr note list <slug> [--all] [--json] [--reason WHY]`  
  List active notes (or all notes with `--all`).

### Dependency / attack chains and coverage matrix

- `sr chain add <slug> --steps "STEP1,STEP2,..." [--cid CHAIN-01] [--title TEXT] [--goal TEXT] [--impact TEXT] [--precondition-check TEXT] [--confidence high|medium|low] [--status proposed|open|blocked|rejected|refuted|closed] [--trust LABEL]`  
  Add a multi-step chain. Any chain whose step names a `rejected` finding—or is
  marked closed/refuted in an active `dead_end` note—automatically projects as
  `closed/refuted` in the brief. *(Note: `v0.2.0` has no `chain replace`; pick
  non-colliding `--cid` labels or close obsolete chains with `chain close`.)*
- `sr chain close <slug> <cid> --reason TEXT [--status closed|refuted|rejected]`  
  Close, refute, or reject an existing chain.
- `sr chain-list <slug> [--json] [--reason WHY]` *(alias: `sr chain list`)*  
  List chains in `<slug>`.
- `sr coverage <slug> [--set --component COMP --status STATUS] [--surface S] [--entry-point E] [--harness H] [--model M] [--finding-fids FIDS] [--notes TEXT] [--json] [--reason WHY]`  
  Without `--set`, performs a read-only coverage listing. With `--set`, upserts
  a coverage cell (any status containing `GAP`, such as `GAP`, projects under
  `OPEN WORK / GAPS`).

### Bounded read-only lookups (`?mode=ro`)

When `--reason` is omitted, lookup commands open SQLite in strict read-only URI
mode (`?mode=ro`) and cannot mutate the database file. Passing `--reason WHY`
records one row in the `lookups` audit table without changing `events` or brief
freshness timestamps.

- `sr find <slug> <word> [<word> ...] [--limit 6] [--width 220] [--reason WHY]`  
  Word-scored search across notes, findings, checks, chains, coverage, and
  events (`--limit` clamped to `1..20`, `--width` to `80..1000`).
- `sr show <slug> <id> [--reason WHY]`  
  Print structured JSON for a finding (`ENG-01`), chain (`CHAIN-01`), or note
  (`#3` or `3`), including trials, checks, and live gate validation for findings.
- `sr list <slug> [--status STATUS] [--json] [--reason WHY]`  
  Tabular or JSON listing of findings/claims in `<slug>`.
- `sr lookups <slug> [--json]`  
  Inspect logged `--reason` lookup entries.

### Brief projection, canonical hashing, and results verification

- `sr brief <record.json | slug> [--out PATH] [--max-chars 6500] [--sha256]`  
  Render the deterministic current-state brief from a JSON file or SQLite slug.
- `sr hash <record.json | slug> [--brief BRIEF_PATH]`  
  Print canonical record SHA-256 (plus raw file SHA-256s when given file paths).
- `sr results <summary.json> [--out summary.md] [--check summary.md]`  
  Render or verify the single-source Test 13 evaluation summary Markdown.
