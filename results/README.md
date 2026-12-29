# Public evaluation artifacts

`srsmem` reports two bodies of empirical evidence, documented in full in
[`../docs/evaluation.md`](../docs/evaluation.md):

1. **Part I — Frozen initial single-turn baseline (in this directory):**
   - [`test13-summary.json`](test13-summary.json): frozen single-source JSON
     summary of the initial single-turn baseline trial across three anonymized
     private security engagements (`engagement_1`–`engagement_3`, 10 repetitions
     per arm and task, archived `HANDOFF.md` comparator).
   - [`test13-summary.md`](test13-summary.md): deterministic Markdown report
     generated from `test13-summary.json` via
     `PYTHONPATH=src python3 -m srsmem results results/test13-summary.json --out results/test13-summary.md`
     and verified in CI via `--check`.
   - These two files are kept **strictly frozen** as the pre-registered trial
     record; see [Part I of `docs/evaluation.md`](../docs/evaluation.md#post-hoc-sensitivity-and-confound-audit)
     for the post-hoc four-confound sensitivity waterfall (`161–166` clean
     facts/pass).

2. **Part II — De-confounded `v0.2.0` multi-study evaluation:**
   - **Study 1 & Study 2 (summarized in [`../docs/evaluation.md`](../docs/evaluation.md#part-ii--de-confounded-multi-study-evaluation-v020)):**
     8-step longitudinal `--domain security` and `--domain engineering`
     chained workflows (5 seeds) and the held-out same-record projection test on
     sealed `engagement_4` (`3,300 B` deterministic brief = `12.0×` compression
     vs. length-matched frontier LLM summary and `39,603 B` raw JSON, 5 reps).
   - **Study 3 — Post-cutoff third-party public security audits (released in this directory):**
     - [`post-cutoff-study3-instrument.json`](post-cutoff-study3-instrument.json):
       locked 6-step (`t1`–`t6`) longitudinal trajectory and probe instrument
       built from MixBytes' Gearbox Protocol Midas Integration Update
       (`mixbytes/audits_public@5807c948`, `2026-12-21`) and Trail of Bits'
       Obol / DV Labs Charon Pedersen DKG review
       (`trailofbits/publications@cede53eb` + `ObolNetwork/charon` PRs
       `#4909`/`#4910`, `2026-12-16..21`), including the 8 pre-trial zero-memory
       prior probes (`0/8` hits on both models).
     - [`post-cutoff-study3-summary.json`](post-cutoff-study3-summary.json) and
       [`post-cutoff-study3-summary.md`](post-cutoff-study3-summary.md):
       complete pooled, per-trajectory, and per-`cutoff_stratum` results,
       10,000-resample paired cluster bootstrap CIs, byte distributions,
       `GateError` breakdown, and PAYG cost accounting.
     - Exported step-6 oracle `srsmem-record/v1` records and rendered briefs live
       in [`../examples/post-cutoff-gearbox-midas/`](../examples/post-cutoff-gearbox-midas/)
       and [`../examples/post-cutoff-obol-charon/`](../examples/post-cutoff-obol-charon/).

Private engagement records (`engagement_1`–`engagement_4`), unpublished
vulnerability details, raw trial transcripts, and private workflow runners
remain withheld as described in [`../DATA_AVAILABILITY.md`](../DATA_AVAILABILITY.md).
