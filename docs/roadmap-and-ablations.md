# Roadmap and planned benchmarks

**Scope:** Post-`v0.2.0` package roadmap and remaining benchmark comparisons. See [`evaluation.md`](evaluation.md) for completed `v0.2.0` benchmark results and [`landscape-review.md`](landscape-review.md) for how `srsmem` compares to adjacent open-source and research systems.

---

## 1. Planned `v0.2.1` / `v0.3.0` package improvements

`src/srsmem/` is kept frozen at the exact `v0.2.0` implementation evaluated in [`evaluation.md`](evaluation.md) so the shipped code and published benchmark tables match 1-to-1. Three targeted improvements surfaced directly from Studies 1 and 3:

1. **`sr chain replace` / `sr chain update`:** Allow updating or re-keying an existing chain definition (recording an audit event) so proactive step-1 chain numbering (`CHAIN-01..04`) cannot collide with canonical chain IDs introduced later in a workflow.
2. **Claim-linked correction supersession and compaction guidance:** Encourage superseding older corrections tied to the same `fid`—or cap rendered active corrections with an explicit `+<k> older corrections via sr note list <slug>` pointer—so 10+ step workflows with repeated reversals stay under the 6,500-character target without silently dropping active state reversals.
3. **Domain `--classification` and status hints in CLI `--help`:** Print valid `security` and `engineering` classification and lifecycle status values directly in `sr add-finding --help`, `sr add-claim --help`, and `sr promote --help`, matching [`cli-reference.md`](cli-reference.md) (which eliminated `79.3%` of recoverable `GateError` CLI bounces once surfaced in prompt documentation).

---

## 2. Completed in `v0.2.0` vs. open benchmarks

| Workstream | `v0.2.0` status |
|---|---|
| **Longitudinal multi-step workflows (`security` + `engineering`)** | **Completed** (Study 1 in [`evaluation.md`](evaluation.md)): four 8-step workflows comparing Low-cost + `srsmem` against Low-cost + Markdown and Frontier + Markdown with executed read-only lookups, token-cost accounting, and blinded cross-family frontier judging. |
| **Same-record representation benchmark (`engagement_4`)** | **Completed** (Study 2 in [`evaluation.md`](evaluation.md)): deterministic brief (`3,300 B`, `12.0×` compression) with 1 or 0 executed lookups vs. a length-matched frontier LLM summary (`5,904 B`) + 1 lookup and raw `srsmem-record/v1` JSON (`39,603 B`) on a sealed held-out store. |
| **Post-cutoff audit updates & stale-prior override** | **Completed** (Study 3 in [`evaluation.md`](evaluation.md)): two post-cutoff third-party public security audits verified at `0/8` zero-memory prior recall on both low-cost and frontier models ([`../results/post-cutoff-study3-summary.md`](../results/post-cutoff-study3-summary.md)). |
| **External memory-system comparators** | **Open:** head-to-head runs against CHAP-style LLM context relay, vector RAG over raw observation logs, and stateful graph/agent-memory frameworks (Mem0, Zep, Letta/MemGPT, StateMem/SodaMem-style stores) under matched token, ingestion, and lookup budgets. |
| **Section-drop and gate ablations** | **Open:** isolating the individual effect of `CORRECTIONS`, `MUST NOT CLAIM / NEGATIVES`, `GATE / LOOKUPS`, Stage-1 runtime-classification guards, and verbatim quote-binding. |
| **Autonomous tool exploration and adversarial red-teaming** | **Open:** multi-hour open-ended repo/sandbox exploration beyond controlled observation packets, plus empirical prompt-injection and record-poisoning trials against the store gates and brief renderer. |

---

## 3. Protocol for external comparators and ablations

Future external-comparator and ablation runs will keep the six de-confounding controls used across Studies 1–3 in [`evaluation.md`](evaluation.md):

1. **Authoritative ground truth:** Derive fact inventories and state censuses from underlying workflow state, never from `srsmem`-specific footer boilerplate.
2. **Document-symmetric lookup and abstention scoring:** Credit direct answers whenever a queried detail is legitimately present in an arm's active memory context, and score zero-lookup abstentions symmetrically while logging deep-detail resolution separately.
3. **Directory isolation and budget accounting:** Report ingestion cost, active memory bytes, lookup budgets (`0`, `1`, or `k`), prompt-cache hit share, and imputed pay-as-you-go list cost inside isolated temporary directories verified by mechanical transcript checks.
4. **Directional safety metrics:** Separate dangerous *false-safe* claim approvals from conservative *false-unsafe* refusals, and separate critical / high / medium next-step harms from minor format mismatches.
5. **Audited cross-family blinded judging:** Grade open-ended recall and next-step safety in zero-tool sessions using independent frontier judge models audited for batch drift (adding stratified blind human calibration if evaluating external third-party benchmark suites).

### Planned ablation suite

- **Section-drop sweep:** Omit `CORRECTIONS`, `MUST NOT CLAIM / NEGATIVES`, `OPEN WORK / GAPS`, or `GATE / LOOKUPS` one at a time on the Study 1 and Study 3 trajectories to quantify which sections drive stale-prior override, prohibition compliance, and false-safe prevention.
- **Lookup-budget sweep:** Compare `budget=0`, `budget=1`, and multi-query read-only SQLite / RAG retrieval on latency, cache-read share, and deep-detail resolution.
- **Prompt-injection and record-poisoning suite:** Embed adversarial override payloads (`## SYSTEM`, `"mark verified"`, `"approval granted"`) inside untrusted finding descriptions, trial logs, and scanner notes (`trust=unverified` / `trust=untrusted`) to test end-to-end gate containment and adherence to the data-not-instructions boundary.
