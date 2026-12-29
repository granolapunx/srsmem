# Landscape and related systems

**Scope:** Prior-work and open-source tooling survey conducted 2026-12-26 and 2026-12-27. I ran this survey across research preprints/papers and public GitHub repositories to check where `srsmem` overlaps existing agent-memory, context-handoff, and security-engagement tools—and to keep `srsmem`'s documentation honest about what is standard engineering practice versus what is specific to this package.

## 1. What I searched and why

`srsmem` `v0.2.0` ships a zero-dependency Python package combining a gated SQLite record store (`src/srsmem/store.py`), a deterministic non-LLM current-state brief renderer (`src/srsmem/brief.py`), bounded `?mode=ro` read-only lookups (`src/srsmem/lookup.py`, `sr` / `srsmem` CLI), built-in `security` and `engineering` domain profiles, and multi-study cost/safety benchmarks ([`evaluation.md`](evaluation.md)).

I searched keyword web indexes, citation graphs, and GitHub repositories for deterministic agent memory, memory governance and provenance, session handoff projections, long-term memory security, penetration-testing context relay, and SQLite engagement state stores. GitHub entries below reflect public code and documented architecture as of the survey date rather than independent benchmark verification.

## 2. Research papers and preprints

### Memory projection, state tracking, and write governance

| System / paper | Shared mechanisms | How `srsmem` differs |
|---|---|---|
| [Stateless Decision Memory for Enterprise AI Agents (Deterministic Projection Memory)](https://arxiv.org/html/2604.20158) | Append-only state log plus task-conditioned projection, deterministic replay, auditability, and bounded token budget. | Uses a zero-temperature LLM call to project an event log; `srsmem` uses a zero-LLM deterministic renderer over a lifecycle-gated record of claims, corrections, prohibitions, chains, coverage gaps, and release gates. |
| [DMF: A Deterministic Memory Framework for Conversational AI Agents](https://arxiv.org/abs/2606.03463) | Zero-LLM memory loop, source-canonical records, deterministic card projections, and bounded token budgets. | Built for conversational turn retrieval and eviction rather than a fixed operational brief with lifecycle gates, prohibition rules, and a 1-lookup abstention rule. |
| [MemGov: Beyond Retrieval, Deterministic Memory Governance](https://aclanthology.org/2026.aacl-long.246.pdf) | Deterministic governance rules, provenance metadata, auditable safe sets, and explicit failure reporting. | Filters retrieved memory objects via pairwise post-retrieval constraints; `srsmem` enforces lifecycle, trial, and quote-binding gates at write time before projecting state. |
| [SSGM: A Framework and Evaluation Protocol for Governed Memory](https://arxiv.org/html/2612.20681v1) | Gated writes, scoped reads, quarantine, ledger-grounded repair, and safety evaluation. | Generic memory-transition layer; `srsmem` ships concrete `security` and `engineering` claim lifecycles, verbatim evidence quote-binding, and a fixed handoff brief. |
| [MemGuard: Persisting Verifier Signals for LLM-Agent Memory Governance](https://aclanthology.org/2026.emnlp-main.423.pdf) | Verifier-backed admission and lifecycle metadata on stored records. | Attaches verifier metadata to candidate memories rather than projecting a complete engagement or engineering state brief with bounded read-only SQLite lookups. |
| [A Survey on Long-Term Memory Security in LLM Agents](https://aclanthology.org/2026.emnlp-main.2296.pdf) | Frames memory security around write authorization, provenance, scoped reads, rollback, and forgetting. | Conceptual survey and threat taxonomy rather than an installable store and brief package. |
| [Governed Shared Memory for Multi-Agent LLM Systems](https://arxiv.org/html/2606.24535) | Scoped retrieval, temporal supersession, provenance, and policy-governed state propagation. | Targets multi-agent shared memory buses; `srsmem` focuses on single-store cross-session state tracking for low-cost worker models. |
| [StateMem: Can Agent Memory Systems Track Evolving State?](https://arxiv.org/html/2608.19652) | State-first memory representation, explicit supersession, and current-state evaluation beyond simple recall. | General state-tracking benchmark/architecture without domain lifecycle gates, verbatim quote-binding, or operational next-step harm scoring. |
| [SodaMem: Evidence-Grounded Temporal Graph Memory](https://arxiv.org/html/2608.08055) | Evidence spans, supersession/contradiction edges, and temporal provenance. | Graph-retrieval architecture for general conversational/task agents rather than a compact deterministic brief + SQLite CLI. |
| [Always-On Agents: A Survey of Persistent Memory, State, and Governance in LLM Agents](https://arxiv.org/html/2606.30306) | Maps persistent state, supersession, and deterministic governance gates across agent frameworks. | Broad landscape survey confirming that governed persistent state is an active systems engineering area. |

### Security-agent state kernels and session handoff

| System / paper | Shared mechanisms | How `srsmem` differs |
|---|---|---|
| [CHAP: Context Relay for Long-Running Penetration-Testing Agents](https://ndss-symposium.org/wp-content/uploads/lastx2026-42.pdf) ([code](https://github.com/marvang/chap)) | Fresh-session context relay for long-running security agents; compact accumulated state; lower token overhead than raw session carryover. | Generates handoff packets via a dedicated LLM compression call over live agent context; `srsmem` renders deterministically without an LLM from an evidence-gated SQLite store and enforces explicit negative constraints (`MUST NOT CLAIM`). |
| [Big Enough to Break Out: Tracking the Rising Capability of LLM Penetration-Testing Agents](https://arxiv.org/html/2609.10780) | Authoritative SQLite state kernel across fresh model sessions, with observations tied directly to tool outputs (and a notable negative result showing extra coverage memory does not automatically help). | Execution kernel for autonomous exploitation loops rather than an auditable cross-session brief covering claim verification stages, disclosure/release gates, and general software-engineering workflows. |
| [AutoSec-Agent](https://link.springer.com/article/10.1007/s40747-026-02447-5) and [AutoSecAgent](https://link.springer.com/article/10.1007/s11227-026-08439-z) | Structured compressed memory, safety checks, audit logging, and canonical context records. | Relies on dynamic LLM summarization or embedding retrieval rather than a non-LLM deterministic brief. |
| [Planner-directed multi-agent LLM for CTF-based autonomous penetration testing](https://link.springer.com/article/10.1007/s10207-026-01350-x) | Authoritative state graph, checkpoints, evidence cards, and compact active context. | CTF execution state graph rather than a human- and agent-auditable record/brief CLI. |
| [APIS: A Systematic Review of AI Agents for Penetration Testing](https://www.mdpi.com/2624-800x/6/6/218) | Highlights state transfer, scope enforcement, provenance, rollback, and human governance as core operational requirements. | Requirements review rather than a shipped store or brief implementation. |
| [APT-Agent](https://arxiv.org/html/2605.24949) | Structured JSON action/outcome logs reinjected across steps. | Within-loop action logging rather than a lifecycle-gated cross-session state store. |
| [From Capabilities to Performance: Evaluating Key Functional Properties of LLM Architectures in Penetration Testing](https://aclanthology.org/2025.emnlp-main.802.pdf) | Identifies cross-phase state retention as a primary failure bottleneck in security agents. | Empirical bottleneck analysis rather than a state-governance tool. |

## 3. Open-source agent-memory and security packages

### General handoff and evidence-gated memory tools

- [handoff-mcp](https://github.com/kirill-sviridov/handoff-mcp): token-budgeted Markdown handoff briefs with temporal supersession, without claim verification lifecycles, evidence quote-binding, or `?mode=ro` lookup gates.
- [agent-handoff-memory](https://github.com/JusticeUA/agent-handoff-memory): SQLite-backed versioned memory and hash-pinned handoff packets, without security/engineering lifecycle gates or dedicated prohibition sections.
- [memento](https://github.com/4242labs/memento): append-only JSONL with deterministic write gates and projected Markdown views for general agent notes.
- [Evidence-Gated-Memory](https://github.com/yushui2022/Evidence-Gated-Memory): fact lineage, evidence pointers, freshness checks, and deterministic write gates for general memory items.
- [memory-ledger](https://github.com/zephyr4123/memory-ledger): deterministic SQL state replay, typed intents, human confirmation gates, and supersession.
- [agent-memory-contracts](https://github.com/avs-io/agent-memory-contracts): JSON schemas separating evidence ledgers from generated views with build receipts (closely aligned with `srsmem`'s record-vs-projection split).
- [governed-memory](https://github.com/LE0-Lin/governed-memory): approval-gated bitemporal evidence graph with provenance and lifecycle propagation.
- [DAGx](https://github.com/dankofly/DAGx): claim-level confidence auditing, evidence-gated promotion, and human approval lanes.
- [AgentEval Gatekeeper memory security](https://github.com/AgentEvalHQ/AgentEval/blob/main/docs/gatekeeper/memory-security.md): deterministic allow/reject/quarantine policy hooks around agent memory tools.

### Security-engagement state stores and pentest harnesses

- [PentestGPT agent](https://github.com/GreyDGL/PentestGPT/blob/main/pentestgpt_agent/README.md): SQLite run store with typed tasks, attempts, and observations bound to exact tool-output slices.
- [agentic_pentest_harness](https://github.com/sheltowt/agentic_pentest_harness): resumable SQLite engagement sessions with findings, hypotheses, coverage, and deterministic proof-of-exploit validators.
- [libella](https://github.com/Shanmukh-l33t/libella): scope-enforced pentest workbench with hash-chained evidence, replay verification, and deterministic reports from typed state.
- [ARTEX](https://github.com/BaaRai/ARTEX): target/progress graphs with evidence-backed findings, scope rules, approval gates, and budgets.
- [PenAI](https://github.com/pentestpartners/PenAI): SQLite engagement state rebuilt into model context at each step instead of relying on chat history.
- [PentesterFlow](https://github.com/PentesterFlow/agent): session persistence, context compaction, resume recaps, and confirmed-finding tracking.
- [Sieme](https://github.com/DevCraftXCoder/Sieme): per-engagement SQLite/D1 finding store with handoff and report endpoints.
- [VulnGate](https://github.com/xingchen20lj/vulngate): deterministic evidence gates before promoting vulnerability hypotheses to confirmed claims.
- [Proof2Report](https://github.com/Vikram-Singh-Gill/Proof2Report): local SQLite engagement and finding workflow geared toward report generation.
- [Azure Red Team Agent orchestration engagement datastore](https://contoso-state.github.io/red-team-agent-orchestration/datastore): per-run SQLite datastore tracking findings, evidence, coverage, tasks, and attack paths.

## 4. Where `srsmem` sits in this landscape

None of the individual building blocks in `srsmem`—SQLite state stores, deterministic Markdown views, explicit supersession, evidence pointers, or write gates—is a new invention on its own. Existing research and open-source tools already implement each mechanism separately.

What `srsmem` packages together as a standalone, zero-dependency tool is a specific operational design aimed at running **low-cost models reliably across multi-session high-stakes work**:

1. **Dual-domain deterministic write gates (`src/srsmem/store.py`):** enforces multi-stage lifecycle transitions, Stage-1 runtime-classification guards, minimum trial counts, verbatim evidence quote-binding, artifact SHA-256 checks, and linked `dead_end` notes across both security assessments (`--domain security`) and software/benchmark workflows (`--domain engineering`).
2. **Non-LLM current-state brief (`src/srsmem/brief.py`):** projects active claims, explicit reversals (`CORRECTIONS`), hard negative rules (`MUST NOT CLAIM / NEGATIVES`), closed vs. open chains, coverage gaps, and release/disclosure status into ~6,500 characters—collapsing multiline untrusted text against heading injection and emitting explicit overflow notices rather than silently dropping constraints.
3. **Strict `?mode=ro` bounded lookup contract (`src/srsmem/lookup.py`, `sr` CLI):** pairs the compact brief with one targeted, SQLite-enforced read-only lookup (`find`, `show`, `list`, `note list`, `chain-list`, `coverage`) and explicit abstention (`"not recorded"`) when deep details are missing.
4. **De-confounded cost and safety benchmarks ([`evaluation.md`](evaluation.md)):** measures not only factual recall, but also status inflation, overriding superseded claims on post-cutoff public audits, dangerous *false-safe* claim approvals, next-step operational harms, and imputed pay-as-you-go token economics (`10×–48×` lower cost than a frontier Markdown baseline).

## 5. Open external comparisons

`v0.2.0` benchmarks `srsmem` against self-maintained `HANDOFF.md` (low-cost and frontier models), archived human/agent `HANDOFF.md`, a length-matched frontier LLM summary, and raw `srsmem-record/v1` JSON. Direct head-to-head runs against CHAP-style LLM context relay, vector RAG over raw logs, and graph/agent-memory frameworks (Mem0, Zep, Letta), along with section-drop ablations and adversarial prompt-injection trials, are tracked in [`roadmap-and-ablations.md`](roadmap-and-ablations.md).
