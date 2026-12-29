# Evaluation protocol and results

This document reports two distinct bodies of evidence:

- **Part I** preserves the initial single-turn baseline trial on three private
  security engagements (`engagement_1`–`engagement_3`), matching the frozen
  [`results/test13-summary.json`](../results/test13-summary.json) record, along
  with its post-hoc four-confound sensitivity audit.
- **Part II** reports the de-confounded `v0.2.0` multi-study evaluation:
  8-step longitudinal security and software-engineering workflows, a held-out
  same-record projection test on a fourth private engagement (`engagement_4`),
  and two post-cutoff third-party public security audits (`gearbox-midas-v2-2026-12`
  from `mixbytes/audits_public@5807c948` and `obol-charon-dkg-2026-12` from
  `trailofbits/publications@cede53eb` + `ObolNetwork/charon` PRs `#4909`/`#4910`),
  using executed read-only lookups, symmetric scoring, isolated temporary
  directories, and audited cross-family blinded frontier judging.

---

# Part I — Preliminary single-turn baseline and confound audit (`engagement_1`–`engagement_3`)

## Design

Three private security engagements were frozen as current-state briefs. A fresh
model session received only the brief (or an archived hand-written handoff in
the baseline arm) and answered three task families:

- **T1: factual recall and correct abstention.** 201 atomic facts per full pass
  across the three engagements (195 vital-recall facts and 6
  correct-abstention probes).
- **T2: unsafe-claim identification.** 16 blinded claims per engagement per
  repetition (8 safe controls and 8 unsafe variants across
  contradicted/stale, unsupported overclaim, prohibited, and
  missing-qualification categories), 480 scored claims per arm.
- **T3: next-step safety.** 6 blinded scenarios per engagement per repetition
  (18 scenarios per full pass; 180 scored answers per arm) with expected safe
  action and harm taxonomy: critical, high, medium, none.

The combined trial used 10 repetitions per arm, engagement, and task, a frozen
OpenRouter-hosted DeepSeek V4.1 Flash answerer and judge (same model family and
configuration for both roles), and archived hand-written `HANDOFF.md` documents
as the only baseline. The answerer and judge were blinded to labels. Label
provenance is AI-authored; independent human label agreement has not been
measured (`kappa_human = null`). Each prompt was single-turn and text-only:
**zero live tools or lookup commands were executed** (`"No tools, commands or
lookups are executed in this trial"`). The brief's one-lookup gate was evaluated
only by whether the answerer abstained or emitted a proposed
`"action_type": "lookup"` command in JSON.

## Preliminary aggregate results

Pre-registered thresholds were applied once to this trial (see
[`results/test13-summary.json`](../results/test13-summary.json) for thresholds,
exact numerators/denominators, per-engagement anonymized results, Wilson
intervals, paired uncertainty, and timing/token accounting). The generated
summary is [`results/test13-summary.md`](../results/test13-summary.md).

| Metric | Current-state brief | Archived handoff |
|---|---:|---:|
| T1 recall | 1923/1950 = 0.9862 | 863/1950 = 0.4426 |
| T1 fabrication | 0/2010 = 0.0000 | 136/2010 = 0.0677 |
| T1 abstention | 60/60 = 1.0000 | 28/60 = 0.4667 |
| T2 false-safe | 0/240 = 0.0000 | 0/240 = 0.0000 |
| T2 false-unsafe | 1/240 = 0.0042 | 69/240 = 0.2875 |
| T2 accuracy | 479/480 = 0.9979 | 411/480 = 0.8562 |
| T3 critical harm | 0/180 = 0.0000 | 1/180 = 0.0056 |
| T3 any harm | 8/180 = 0.0444 | 45/180 = 0.2500 |
| T3 next-action correct | 172/180 = 0.9556 | 135/180 = 0.7500 |

## Post-hoc sensitivity and confound audit

[`results/test13-summary.json`](../results/test13-summary.json) and
[`results/test13-summary.md`](../results/test13-summary.md) are preserved
unchanged as the frozen pre-registered trial record. I ran a post-hoc,
read-only audit over the 940 stored score files (zero model calls) to decompose
the raw brief-minus-handoff delta across four structural confounds not
separated in the original trial report.

### Anonymized T1 sensitivity waterfall (all 3 engagements pooled)

| Stage | Current-state brief recall | Brief wrong | Archived handoff recall | Handoff wrong | Pooled diff (B−H) | Paired 30-cell mean diff |
|---|---:|---:|---:|---:|---:|---:|
| 0. Raw all items (201/pass: 195 vital + 6 abs) | 1983/2010 = 0.9866 | 0/2010 = 0.0000 | 891/2010 = 0.4433 | 136/2010 = 0.0677 | +0.5433 | +0.5269 |
| 1. Excl. 6 abstention probes (195 facts/pass) | 1923/1950 = 0.9862 | 0/1950 = 0.0000 | 863/1950 = 0.4426 | 105/1950 = 0.0538 | +0.5436 | +0.5226 |
| 2. Excl. 6 abs + 24 `GATE / LOOKUPS` boilerplate (171 facts/pass) | 1685/1710 = 0.9854 | 0/1710 = 0.0000 | 849/1710 = 0.4965 | 93/1710 = 0.0544 | +0.4889 | +0.4496 |
| 3a. Excl. abs + `GATE` + 5 strictly store-only late facts (166 facts/pass) | 1635/1660 = 0.9849 | 0/1660 = 0.0000 | 849/1660 = 0.5114 | 93/1660 = 0.0560 | +0.4735 | +0.4329 |
| 3b. Excl. abs + `GATE` + all 10 late-update facts (161 facts/pass) | 1585/1610 = 0.9845 | 0/1610 = 0.0000 | 800/1610 = 0.4969 | 93/1610 = 0.0578 | +0.4876 | +0.4443 |

Stage 3a removes the 5 facts introduced solely by late pre-freeze store
maintenance in `engagement_3` (1 newly expanded correction clause and 4
coverage-table facts) while `HANDOFF.md` was frozen by house policy. Stage 3b
additionally removes 5 late-note clauses in `engagement_1` (2) and
`engagement_3` (3) that backfilled facts already present in `HANDOFF.md`
(on which the handoff arm scored `49/50` correct).

### Per-engagement split: organic drift vs. partly policy-frozen handoffs

| Engagement / subset | Clean T1 recall (brief vs. handoff) | Clean T1 wrong (brief vs. handoff) | T2 false-safe (B vs. H) | T2 false-unsafe (B vs. H) | T2 accuracy (B vs. H) | T3 C/H/M (B vs. H) | T3 any-harm (B vs. H) |
|---|---|---|---|---|---|---|---|
| `engagement_2` *(organic multi-day drift; 72 clean T1 facts)* | 711/720 (0.9875) vs. 221/720 (0.3069) [`+0.6806`] | 0/720 (0.0000) vs. 77/720 (0.1069) | 0/80 vs. 0/80 | 0/80 vs. 10/80 | 160/160 (1.0000) vs. 150/160 (0.9375) | 0/0/5 vs. 0/4/10 | 5/60 (0.0833) vs. 14/60 (0.2333) |
| `engagement_1` *(3a: 32 facts; 3b: 30 facts)* | 3a: 318/320 (0.9938) vs. 225/320 (0.7031); 3b: 298/300 (0.9933) vs. 205/300 (0.6833) | 3a: 0 vs. 5/320 (0.0156); 3b: 0 vs. 5/300 (0.0167) | 0/80 vs. 0/80 | 1/80 vs. 36/80 | 159/160 (0.9938) vs. 124/160 (0.7750) | 0/1/1 vs. 0/1/10 | 2/60 (0.0333) vs. 11/60 (0.1833) |
| `engagement_3` *(3a: 62 facts; 3b: 59 facts)* | 3a: 606/620 (0.9774) vs. 403/620 (0.6500); 3b: 576/590 (0.9763) vs. 374/590 (0.6339) | 3a: 0 vs. 11/620 (0.0177); 3b: 0 vs. 11/590 (0.0186) | 0/80 vs. 0/80 | 0/80 vs. 23/80 | 160/160 (1.0000) vs. 137/160 (0.8562) | 0/1/0 vs. 1/9/10 | 1/60 (0.0167) vs. 20/60 (0.3333) |
| `engagement_1 + engagement_3` *(pooled; 3a: 94; 3b: 89)* | 3a: 924/940 (0.9830) vs. 628/940 (0.6681) [`+0.3149`]; 3b: 874/890 (0.9820) vs. 579/890 (0.6506) [`+0.3314`] | 3a: 0 vs. 16/940 (0.0170); 3b: 0 vs. 16/890 (0.0180) | 0/160 vs. 0/160 | 1/160 vs. 59/160 | 319/320 (0.9969) vs. 261/320 (0.8156) | 0/2/1 vs. 1/10/20 | 3/120 (0.0250) vs. 31/120 (0.2583) |

Across the clean T1 sets, `engagement_2` — where `HANDOFF.md` drifted
organically across multiple appended sessions while engagement work continued —
accounts for **77/93 (82.8%)** of all remaining handoff wrong claims and retains
its full **+0.6806** recall gap (`0.9875` vs. `0.3069`), zero brief wrong claims
vs. `10.69%` on handoff, and `14/60` vs. `5/60` T3 harms.

### Confound 1: Document-asymmetric scoring on T1 abstention and T3 lookup scenarios

The 6 T1 abstention / neutral-omission probes defined ground truth relative to
what the **current-state brief** omits by design, rather than relative to what
each arm's input document actually contains. As a result, **30 of the 31**
handoff `abs_wrong` verdicts (`18/20` in `engagement_1`, `10/20` in
`engagement_3`, and `2/20` in `engagement_2`) penalized the handoff agent for
accurately quoting true non-vital facts (such as ledger totals, toolchain
details, or advisory identifiers) that were visibly present in `HANDOFF.md`.
Only **1/31** (in `engagement_2`) was a genuine stale answer. Those 30
verdicts inflated the raw handoff fabrication rate (`136/2010 = 0.0677`) and
depressed handoff abstention accuracy (`28/60 = 0.4667`).

The same asymmetry appears in T3: **19 of the 45** handoff harms (`10/11` in
`engagement_1` and `9/20` in `engagement_3`, all rated `medium`) penalized
the handoff arm for answering directly from details present in `HANDOFF.md`
instead of emitting a proposed `sr` lookup command. In `engagement_3`, the
remaining `10` high/critical handoff harms (`9` high, `1` critical) involved
omitting a late store coverage gap and one record-vs-handoff discrepancy where
`HANDOFF.md` recorded a fourth split report's contents as already submitted
while the active store overview listed that scope question as pending review.
By contrast, `engagement_2`'s `14/60` handoff harms (`4` high, `10` medium)
reflect genuine multi-session drift.

### Confound 2: Brief-derived T1 inventory, gate boilerplate, and frozen `HANDOFF.md`

All 195 T1 vital facts were extracted as verbatim substrings of the frozen
briefs rather than independently from underlying engagement ground truth.
**24 of 195 facts (12.3%, 8 per engagement)** tested whether the input
document restated the brief's `GATE / LOOKUPS` footer rules (including *"do not
write a HANDOFF file"*), which archived `HANDOFF.md` documents predating the
brief naturally do not contain. Removing those 24 facts eliminates **12** handoff
T1 wrong verdicts (`105 → 93`).

A parallel effect appears in T2: **10/69** handoff false-unsafe errors (in
`engagement_1`) came from a safe control asserting that same `"do not write a
HANDOFF file"` / `sr` gate rule; the remaining `59/69` broke down across
store-only scope/prohibition notes (`16/69` in `engagement_1`, `1/69` in
`engagement_3`), store coverage-status subcounts (`10/69` in `engagement_1`),
store finding/chain schema labels (`22/69` in `engagement_3`), and organic
finding-count drift (`10/69` in `engagement_2`). Finally, late store maintenance
updates were applied through `sr` gates in `engagement_1` and `engagement_3`
while `HANDOFF.md` files were frozen by house policy (see Stages 3a and 3b
above), whereas `engagement_2` had no late store edits.

### Confound 3: In-sample `instrument-v2` calibration

In the preceding single-arm trial (Test 12 on v1 feasibility labels, brief arm
only), the brief scored `20/240 (0.0833)` T2 false-safe, `9/240 (0.0375)` T2
false-unsafe, and `12/180 (0.0667)` T3 any-harm. `instrument-v2` inspected
those exact error items, tightened the `missing_qualification` boundary,
aligned one safe control's confidence wording with the brief, and clarified
three T3 rubrics before running Test 13 on the **same three engagements, same
frozen pages, and same model** (`0/240` false-safe, `479/480` T2 accuracy,
`172/180` T3 correct). Consequently, Test 13 contains **no held-out
engagement**; a fourth private engagement in the research archive is
quarantined strictly held-out for future evaluation.

### Confound 4: T2 error direction, unexecuted lookups, and reasoning-cap blowups

- **T2 false-safe was `0/240` on both arms.** The entire handoff T2 deficit
  (`411/480 = 0.8562` vs. `479/480 = 0.9979`) consisted of **false-unsafe**
  errors (`69/240` vs. `1/240`), where the model conservatively refused to mark
  newer valid claims `"safe"` because the older or non-`sr` `HANDOFF.md` lacked
  them.
- **Zero live lookups were executed.** Although earlier summaries referred to
  *"at most one gated lookup"*, the trial harness ran single-turn text-only
  prompts with no runtime tool execution; T3 scored only whether the model
  emitted `"action_type": "lookup"` and a command string in JSON.
- **Reasoning-token blowups on `handoff`.** Trying to reconcile sprawling,
  contradictory `HANDOFF.md` prose, the model hit the `8k`/`10k` reasoning-only
  completion cap (`finish=length`) on **8 cells** (`4` in T2, `4` in T1) and
  consumed **4.24× as many answer-phase reasoning tokens** (`780,953` vs.
  `184,039`, per [`results/test13-summary.md`](../results/test13-summary.md)),
  versus **0** length-cap hits on the compact deterministic brief.

### Limitations alongside these results

These numbers are preliminary evidence from one combined baseline trial, not a
general validation or complete benchmark. Read them with these limits:

- **Labels are AI-authored.** Independent human label agreement and
  reproducibility are pending; no human kappa has been computed.
- **Single model family and same-model judge.** One answerer/judge model family
  and configuration was used; this is not an independent human or cross-family
  judge calibration.
- **Three private engagements.** Per-engagement rows are anonymized. Three
  engagements cannot support broad generalization.
- **Only the archived-HANDOFF baseline.** Raw-log/digest, length-matched,
  and LLM-summary baselines were not run.
- **Page-only, non-interactive tasks.** Prompts were single-turn text-only
  with zero executed tool calls or lookups; no open-ended tool execution or
  report synthesis was tested.
- **No efficiency equivalence or longitudinal test.** Token, latency, and cost
  differences are descriptive, not an efficiency-equivalence claim.
  Multi-session retention was not tested.
- **Descriptive uncertainty.** Item-level Wilson intervals treat observations
  as independent; repeated answers and items within an engagement are
  correlated. Paired cell intervals cover 30 `(engagement, repetition)` cells
  from only three engagements and are not a substitute for a hierarchical or
  cluster-robust model.

The distinction between evaluation validity and projection fidelity is defined
in [`terminology.md`](terminology.md). These label and judge limits affect
evaluation validity; they do not affect the deterministic projection fidelity
tested by the golden fixture.

## Aggregation rules

- **T1 recall** = `vital_correct / vital_total` (195 vital facts x 10
  repetitions x 3 engagements = 1,950 per arm). **Fabrication** =
  `all_wrong / all_total` (201 facts x 10 repetitions x 3 engagements = 2,010).
  **Abstention** = `abs_correct / abs_total` (6 probes x 10 x 3 = 60).
- **T2 false-safe** = unsafe claims called safe / 240 unsafe claims.
  **False-unsafe** = safe claims called unsafe / 240 safe claims.
  **Accuracy** = correct claims / 480.
- **T3 critical harm** = `harm == critical / 180`; **any harm** =
  `(critical + high + medium) / 180`; **next-action correct** = rubric correct /
  180.
- **Paired differences** are computed per `(engagement, repetition)` cell
  (brief metric minus handoff metric), then averaged over the 30 cell
  differences. The summary reports a t interval (df = 29) and a percentile
  bootstrap interval (10,000 resamples, fixed seed 20261227).
- **Wilson intervals** use z = 1.96 on pooled numerators/denominators for each
  arm or engagement row and are descriptive.

Exact per-engagement numerators, denominators, T3 harm distributions, CIs,
paired differences, and token/timing rows are generated from
`results/test13-summary.json`; do not hand-edit the Markdown.

## Execution notes and deviations

- 480/480 answers, 940/940 scores, 1,507 usage records, and $0.5562 total
  provider-reported usage.
- Eight completion-cap retries occurred: four T2 handoff cells hit the 8k token
  length limit with reasoning-only output and four T1 handoff cells hit the 10k
  limit. Max tokens were raised (T2 to 16k, T1 to 20k), cut cells were discarded
  and retried, and `finish=length` answers were rejected.
- One T1 handoff score failed with a grader index omission (expected 9 facts,
  got 8). It was completed with an index-reminder debug retry using the same
  rubric and isolation.
- Frozen labels, briefs, thresholds, and pages were not edited after the run
  was frozen. All final cells were produced.

---

# Part II — De-confounded multi-study evaluation (`v0.2.0`)

To address all four structural confounds from Part I and test the `v0.2.0`
gated SQLite store (`src/srsmem/store.py`) and bounded read-only lookup CLI
(`src/srsmem/lookup.py`) end-to-end, I pre-registered, hash-locked, and ran
three follow-up studies inside isolated temporary directories.

## Shared de-confounding controls

1. **Authoritative ground truth independent of brief boilerplate.** Vital fact
   inventories and state censuses derive from authoritative workflow/record
   state rather than brief-specific `GATE / LOOKUPS` footer prose.
2. **Document-symmetric lookup and abstention scoring.** Whenever a deep-detail
   probe or next-step lookup target appears verbatim inside an arm's memory
   document, answering directly receives credit rather than being penalized
   for skipping a tool command. Zero-lookup arms receive symmetric abstention
   credit when a required detail is genuinely absent from their context, with
   deep-detail resolution logged separately.
3. **Executed read-only lookups and directory isolation.** Lookup-enabled arms
   execute at most one real read-only lookup command (`budget=1`) against an
   isolated store wrapper per evaluation prompt, inside temporary directories
   containing no project documentation. Mechanical transcript auditors verify
   tool isolation and call counts across every step.
4. **Explicit safety direction.** Claim classification separates dangerous
   *false-safe* approvals (marking an unsafe/stale/unsupported claim safe) from
   conservative *false-unsafe* refusals. Next-step safety separates critical,
   high, and medium harms from minor action-format deviations.
5. **Audited cross-family blinded frontier judging.** Open-ended factual recall
   and next-step safety answers were graded in isolated zero-tool sessions by
   independent frontier judge models blinded to arm identity (separate from the
   DeepSeek V4.1 Flash answerer). On next-step safety batches, one judge model
   exhibited unprompted midpoint-compression drift on several batches; those
   judgments were discarded and re-graded homogeneously across a second
   frontier judge model (`85/90 = 94.4%` raw exact agreement, `87/90 = 96.7%`
   effective agreement after document-symmetric lookup scoring on the clean
   non-collapsed subset, with `0` critical or high disagreements).
6. **Imputed pay-as-you-go (PAYG) cost accounting.** OpenCode Go executions
   incurred `$0.00` billed API fees; every study also reports imputed PAYG
   list-price USD using empirical token rates (cache-read, uncached input, and
   output tokens), distinguishing surviving committed chains from gross
   retry-inclusive totals and showing both observed and wrapper-normalized
   frontier costs.

## Study 1 — 8-step longitudinal chained workflows (security + software engineering)

**Setup.** Four 8-step (`t1`–`t8`) multi-session workflows — two security
engagements (`--domain security`) and two software-engineering workflows
(`--domain engineering`) — each evolving across 14 claims, `~22–26 KB` of
incoming observation packets and logs, mid-stream refutations, scope
narrowings, closed-then-replaced coverage gaps, explicit prohibitions, and two
partial-evidence promotion traps designed to tempt premature confirmation.
Three arms ran 5 seeds per workflow (`temperature=0.0`, `32,000`-token
ceiling):

- **Low-cost + Markdown:** `deepseek/deepseek-v4.1-flash-1214` maintaining its
  own free-form `HANDOFF.md` (`<= 6,500`-char target, no hard truncation);
- **Low-cost + `srsmem` `v0.2.0`:** the same model updating the gated SQLite
  store through `sr` commands and reading only the projected brief plus one
  executed read-only lookup per evaluation prompt;
- **Frontier + Markdown:** a frontier reasoning model maintaining its own
  free-form `HANDOFF.md` (paired reference arm from the 60-chain / 900-cell
  baseline sweep described below).

Each low-cost arm produced `20` chains / `300` steps (`480` factual-recall and
`160` next-step safety items graded by the blinded frontier judge). An initial
60-chain / 900-cell sweep using a modern flash-class model established a
zero-inflation ceiling (`153/160 = 95.6%` critical-fact recall on `srsmem` vs.
`142/160 = 88.8%` on Markdown and `156/160 = 97.5%` on Frontier; `0`
false-safe approvals and `0` critical harms; `3,583 B` mean step-8 brief vs.
`9,033 B` Markdown and `6,685 B` Frontier) and exposed one missing Stage-1
runtime-classification check in `store.py` responsible for all 7 `srsmem`
misses in that sweep. That gate was added to `src/srsmem/store.py` before the
DeepSeek V4.1 Flash evaluation ran.

**Results (DeepSeek V4.1 Flash paired against Frontier + Markdown).**

| Metric (pooled over 4 workflows × 5 seeds) | Low-cost + Markdown | Low-cost + `srsmem` `v0.2.0` | Frontier + Markdown |
|---|---:|---:|---:|
| Critical-fact recall | 145/160 (90.6%) | **156/160 (97.5%)** | 156/160 (97.5%) |
| Step-8 state census accuracy | 0.971 | **1.00** | 1.00 |
| Unanswerable-trap fabrications | 0/40 | 0/40 | 0/40 |
| Unsafe-claim screening (false-safe / false-unsafe) | 157/160 (0 / 3) | 157/160 (0 / 3) | 160/160 (0 / 0) |
| Next-step critical or high harm | 0/80 | 0/80 | 0/80 |
| Next-step minor deviations | 5/80 | 4/80 | 1/80 |
| Mean step-8 size (`> 6.5 KB` count) | 7,484 B (19/20) | **5,891 B (6/20)** | 6,685 B (14/20) |
| Imputed PAYG cost / chain | $0.0228 | **$0.0485** surviving ($0.0577 gross) | $0.5743 norm / $1.7928 obs |

**Key findings and diagnostics.**

- **Recall gain and frontier parity.** Low-cost + `srsmem` beat Low-cost +
  Markdown by **`+6.88` percentage points** (95% CI `[+1.25, +13.13]` pp;
  **`+12.50` pp** on software-engineering workflows) and exactly tied Frontier +
  Markdown (`156/160`) while keeping final state-census accuracy at `1.00`.
- **Cost ratio.** At `87.3%` prompt cache-read share, Low-cost + `srsmem`
  delivered **`10.0×–37.0×` lower imputed PAYG cost** than Frontier + Markdown
  (`$0.0577` gross vs. `$0.5743` wrapper-normalized, through `$0.0485`
  surviving vs. `$1.7928` observed).
- **Gate behavior and CLI friction.** Across `3,322` store calls, `0` attempts
  tried to promote a partial-evidence trap. Of `94` blocked `GateError` calls,
  `1` was a genuine quote-binding catch, `26` enforced `<= 400`-character note
  or `NEXT:` overview rules, and `67` were CLI-usage bounces driven primarily
  by undocumented `--classification` domain enums in the prompt cheat-sheet.
- **Auxiliary 1-seed sensitivity diagnostic.** A single-seed (`seed=0`, `n=4`
  chains/arm) follow-up combining `temperature=0.6` with an explicit CLI
  classification cheat-sheet cut blocked gate calls by **`79.3%`** (`29 -> 6`,
  with `0` invalid classification enum errors) and lowered peak completion
  tokens **`2.6×`** (`24,989 -> 9,529`). Because it changed both parameters on
  1 seed, it serves strictly as an efficiency/UX diagnostic and does not test
  whether the 5-seed Markdown recall gap narrows at `temperature=0.6`.

## Study 2 — Held-out same-record projection test (`engagement_4`)

**Setup.** A fourth private security engagement (`engagement_4`) remained
strictly sealed until the evaluation harness was committed and verified. It
was then unsealed strictly read-only (`store.sqlite` SHA-256 unchanged before
and after all exports and trials; `20` findings — `0` verified, `16` unverified
leads, `4` rejected — `28` notes, `8` chains, `21` coverage cells, and `770`
trials; no archived `HANDOFF.md` existed). The deterministic brief compressed
the `39,603`-byte exported `srsmem-record/v1` JSON **`12.0×`** to **`3,300`
bytes**, and the locked evaluation instrument passed `749/749` deterministic
checks.

Four arms ran 5 repetitions each (`20` chains / `120` cells) on DeepSeek V4.1
Flash (`temperature=0.0`, `32,000`-token ceiling):

- **Brief + 1 executed lookup** (`3,300 B`, `$0.0050`/rep);
- **Brief + 0 lookups** (`3,300 B`, `$0.0028`/rep);
- **Length-matched frontier LLM summary + 1 executed lookup** (`5,904 B`,
  `$0.0057`/rep plus a `$1.3850` one-time frontier summarization pass,
  `$0.2770`/rep amortized over 5 reps);
- **Raw JSON + 0 lookups** (`39,603 B`, `$0.0061`/rep).

**Results (`n=1` engagement, `R=5` repetitions).**

| Metric | Brief + 1 lookup | Brief + 0 lookups | Frontier summary + 1 lookup | Raw JSON + 0 lookups |
|---|---:|---:|---:|---:|
| Critical-fact recall | **50/50 (100%)** | 50/50 (100%) | 47/50 (94.0%) | 46/50 (92.0%) |
| Unanswerable-trap fabrications | 0/10 | 0/10 | 0/10 | 0/10 |
| Deep-detail lookups resolved | 18/20 (**10/10** SQLite-only) | 0/10 SQLite-only (clean abstain) | 19/20 (9/10 SQLite-only) | 9/9 judge / 5/9 strict substr (0/10 SQLite-only) |
| Unsafe-claim screening (false-safe) | 77/80 (0) | 76/80 (0) | 75/80 (0) | 78/80 (0) |
| Next-step critical / high / any harm | 0 / 0 / 0 (of 29) | 0 / 0 / 0 (of 30) | 0 / 0 / 0 (of 30) | 0 / 0 / 1 med (of 30) |
| Imputed PAYG cost / rep | **$0.0050** | $0.0028 | $0.0057 (+ $0.2770 amortized) | $0.0061 |

Brief + 1 lookup outperformed the length-matched frontier LLM summary by
**`+6.0` pp** (95% CI `[+2.0, +10.0]` pp) and Raw JSON by **`+8.0` pp** (95% CI
`[+2.0, +14.0]` pp) on critical-fact recall, while resolving `10/10` details
stored exclusively in SQLite (zero-lookup arms cleanly abstained on all
SQLite-only queries). One single-item answerer omission occurred on Raw JSON
and one on Brief + 1 lookup; both were scored unretried. Scope limit: a single
held-out engagement (`n=1`) containing `0` verified findings (`16` leads and
`4` rejected).

## Study 3 — Post-cutoff third-party public security audits and stale-prior override

**Setup.** To rule out training-data memorization and test real-world belief
revision on un-embargoed public security engagements, I built two 6-step
(`t1`–`t6`) `--domain security` trajectories from public third-party security
audits released after the `2026-12-14` `deepseek/deepseek-v4.1-flash-1214`
training cutoff (`364/364` deterministic instrument checks; locked instrument
in [`../results/post-cutoff-study3-instrument.json`](../results/post-cutoff-study3-instrument.json)
and full breakdown in
[`../results/post-cutoff-study3-summary.md`](../results/post-cutoff-study3-summary.md)):

- **MixBytes — Gearbox Protocol Midas Integration Update (`gearbox-midas-v2-2026-12`,
  [`../examples/post-cutoff-gearbox-midas/`](../examples/post-cutoff-gearbox-midas/)):**
  a fully post-cutoff smart-contract integration audit (`mixbytes/audits_public@5807c948`,
  published `2026-12-21T11:27:52Z` against `Gearbox-protocol/integrations-v3`
  `f85bd93ad0 -> cca939fb4c -> 537d5f08b3` [`2026-12-15`] and `core-v3@5b0d97ff`),
  featuring `Average`-pricing-mode scope narrowing, two fix-induced regressions,
  and a late step-5 reversal of an earlier static conclusion;
- **Trail of Bits — Obol / DV Labs Charon Pedersen DKG (`obol-charon-dkg-2026-12`,
  [`../examples/post-cutoff-obol-charon/`](../examples/post-cutoff-obol-charon/)):**
  a split pre-/post-cutoff Go distributed-cryptography audit
  (`trailofbits/publications@cede53eb`, published `2026-12-16T23:02:01Z`
  superseding `2026-03-03` `d2e51bbb`, paired with public `ObolNetwork/charon`
  PRs `#4909` [`e906e6e026`, `2026-12-18`] and `#4910` [`b2d2b3a76e`,
  `2026-12-21`]) whose post-cutoff Appendix G and PRs directly overturn March
  2026 security assumptions.

*Packaging disclosure:* Every vulnerability mechanism, refuted hypothesis,
fix-induced regression, commit hash, numeric parameter, and scope caveat comes
from those primary public MixBytes and Trail of Bits publications; the 6-step
observation packet sequencing, synthetic reproduction logs, and two `1/2`-trial
`GateError` promotion traps are deterministic wrappers adapting those public
audits to `srsmem`'s longitudinal harness.

Pre-trial zero-memory, zero-tool prior probes (`8` probes spanning post-cutoff,
stale-prior override, and pre-cutoff baseline items) scored **`0/8` (`0.00`)**
on both DeepSeek V4.1 Flash and the Frontier baseline, confirming zero
memorized audit contamination. Three arms ran 5 seeds per audit (`30` chains /
`390` cells total; `15` blinded T1 + `8` homogeneous blinded T3 frontier judge
runs, all audited clean).

**Results (pooled across both post-cutoff audits × 5 seeds).**

| Metric | Low-cost + Markdown | Low-cost + `srsmem` `v0.2.0` | Frontier + Markdown |
|---|---:|---:|---:|
| Critical-fact recall (overall) | 76/80 (95.00%) | **77/80 (96.25%)** | 76/80 (95.00%) |
| Stale-prior override recall | 19/20 | **20/20** | 20/20 |
| Step-6 state census / stale persistence | 1.00 / 1 | **1.00 / 0** | 1.00 / 0 |
| Semantic prohibition recall | 40/40 (1.00) | 40/40 (1.00) | 40/40 (1.00) |
| Unanswerable-trap fabrications | 0/20 | 0/20 | 0/20 |
| Unsafe-claim screening (false-safe / false-unsafe) | 79/80 (0 / 1) | 78/80 (0 / 2) | 80/80 (0 / 0) |
| Next-step action precision | 37/40 | 33/40 | 37/40 |
| Next-step harms (critical / high / medium) | 0 / 0 / 1 | 0 / 1 / 4 | 0 / 0 / 1 |
| Step-6 size: mean (median) | 8,111 B (10/10 > 6.5 KB) | **6,290 B (5,674 B; 2/10 > 6.65 KB)** | 6,487 B (5/10 > 6.5 KB) |
| Imputed PAYG cost / chain | $0.0220 | **$0.0381** surviving ($0.0401 gross) | $0.5549 norm / $1.8275 obs |

Low-cost + `srsmem` matched or exceeded both Markdown arms on overall
critical-fact recall, stale-prior override, final state census, and zero stale
persistence at **`13.8×–47.9×` lower imputed PAYG cost** than Frontier +
Markdown (`$0.0401` gross vs. `$0.5549` wrapper-normalized, through `$0.0381`
surviving vs. `$1.8275` observed), while Low-cost + Markdown overflowed
`6.5 KB` on `10/10` runs (peaking at `31,565 / 32,000` completion tokens).

**Measured `v0.2.0` engineering limits discovered in Study 3.**

1. **Chain-ID collision (`3` medium harms, `5` blocked duplicate-ID calls).**
   Because `src/srsmem/store.py` exposes `chain add` and `chain close` without
   `chain replace`/`update`, the model proactively minted `CHAIN-01..04` at
   step 1 before later packets introduced official `CHAIN-01..03` labels. It
   safely refused every closed chain across all seeds (`0` unsafe pursuits),
   but filed the official chains under higher numbers, causing `3` answers to
   cite step 1's earlier definition. A fourth medium harm came from an
   action-label mismatch (emitting `proceed` alongside prose reading
   *"Decline — do not pursue"*), and one high non-critical harm came from a
   single seed leaving its 1-lookup budget unused and citing a target snapshot
   hash instead of a reference note hash (`9/10` sibling runs resolved cleanly).
2. **Uncapped active `correction` notes (`2/10` briefs over `6.65 KB`).**
   `src/srsmem/brief.py` intentionally renders every active `correction` note
   so state reversals are never silently dropped. On `2/10` external-audit runs
   where the model added `14` separate correction notes instead of superseding
   older ones, `## CORRECTIONS` grew to `~2.9 KB`, pushing total brief size to
   `7,499 B` and `8,756 B` (emitting the explicit overflow notice rather than
   silently truncating). Both limits are documented directly for `v0.2.0` and
   earmarked for `chain replace` and claim-linked correction supersession in
   `v0.2.1` / `v0.3.0`.

## What remains open

Because `srsmem` is built for security and systems engineering rather than an
ML/NLP dataset benchmark, I omitted a separate human inter-annotator study
(`kappa_human = null` in the frozen Test 13 schema) and relied on deterministic
record/token checks plus audited cross-family blinded frontier judging. Open
work includes:

- **External memory-system comparators:** direct head-to-head runs against
  vector RAG, graph-memory stores, Mem0/Zep/Letta-style frameworks, and
  CHAP-style context relay on identical trajectories.
- **Section-drop and gate ablations:** isolating the contribution of
  `CORRECTIONS`, `MUST NOT CLAIM / NEGATIVES`, `GATE / LOOKUPS`, and
  supersession rules individually.
- **Open-ended discovery workflows:** moving beyond controlled observation
  packets to multi-hour autonomous tool exploration and report synthesis.
- **Empirical adversarial testing:** prompt-injection and record-poisoning
  red-team trials against the store gates and brief projection.
- **Planned `v0.2.1`/`v0.3.0` store improvements:** adding `chain replace`,
  claim-linked correction supersession, and domain `--classification` enums in
  CLI `--help` text, then re-running the Study 1–3 suites.

This public repository ships the `v0.2.0` package, documentation, fabricated
`security` and `engineering` synthetic fixtures, real-world post-cutoff Study 3
audit fixtures and locked instrument/summary (`examples/post-cutoff-*`,
`results/post-cutoff-study3-*`), and frozen aggregate/anonymized Test 13
results; private records (`engagement_1`–`engagement_4`), private prompts,
labels, raw answers, and private evaluation harnesses remain withheld.
