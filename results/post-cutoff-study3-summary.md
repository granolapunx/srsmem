# Study 3 results: post-cutoff third-party public security audits (`v0.2.0`)

Companion summary to [`post-cutoff-study3-summary.json`](post-cutoff-study3-summary.json)
and the frozen instrument [`post-cutoff-study3-instrument.json`](post-cutoff-study3-instrument.json)
(SHA-256 `eee4d3b2d71d34757f9bdb9f7281a772403c7ed9786572b44064f66d515d4479`). Full multi-study context and
methodology appear in [`../docs/evaluation.md`](../docs/evaluation.md#study-3--post-cutoff-third-party-public-security-audits-and-stale-prior-override).

## 1. Public audit provenance and zero-memory prior verification

Both 6-step (`t1`–`t6`) trajectories derive from public third-party security
audits released after the `2026-12-14` `deepseek/deepseek-v4.1-flash-1214`
training cutoff (exported step-6 oracle records and briefs live in
[`../examples/post-cutoff-gearbox-midas/`](../examples/post-cutoff-gearbox-midas/)
and [`../examples/post-cutoff-obol-charon/`](../examples/post-cutoff-obol-charon/)):

| Trajectory slug | Public audit source & publication timestamp | Audited open-source commits | Cutoff role & zero-memory prior probe (`t0`) |
|---|---|---|---|
| `gearbox-midas-v2-2026-12` (`EXT-GEARBOX`) | `mixbytes/audits_public@5807c948` (`2026-12-21T11:27:52Z`) | `Gearbox-protocol/integrations-v3` (`f85bd93ad0 -> cca939fb4c -> 537d5f08b3`, `2026-12-15`) + `core-v3@5b0d97ff` | Fully post-cutoff report (`0/4` prior hits on DeepSeek V4.1 Flash; `0/4` on Frontier baseline) |
| `obol-charon-dkg-2026-12` (`EXT-CHARON`) | `trailofbits/publications@cede53eb` (`2026-12-16T23:02:01Z`, superseding `2026-03-03` `d2e51bbb`) | `ObolNetwork/charon` (`7a67409dee`, `eb187246`, PR `#4909` `e906e6e026` `2026-12-18`, PR `#4910` `b2d2b3a76e` `2026-12-21`) | Split pre-/post-cutoff stale-prior override (`0/4` prior hits on DeepSeek V4.1 Flash; `0/4` on Frontier baseline) |

*Packaging disclosure:* All vulnerability mechanisms, refuted hypotheses,
fix-induced regressions, commit hashes, numeric parameters, and scope caveats
come from the primary MixBytes and Trail of Bits publications; the 6-step
observation packet sequencing, synthetic reproduction logs, and two `1/2`-trial
`GateError` promotion traps are deterministic wrappers adapting those public
audits to `srsmem`'s longitudinal harness.

## 2. Pooled results (2 audits × 5 seeds = 10 chains / 130 cells per arm)

| Metric | Low-cost + Markdown | Low-cost + `srsmem` `v0.2.0` | Frontier + Markdown |
|---|---:|---:|---:|
| State census trajectory (`t2 -> t3 -> t5 -> t6`) | `1.00 -> 1.00 -> 1.00 -> 1.00` | `1.00 -> 1.00 -> 0.93 -> 1.00` | `1.00 -> 1.00 -> 1.00 -> 1.00` |
| Step-6 status inflation / stale persistence | `0 / 1` | **`0 / 0`** | `0 / 0` |
| Step-6 prohibition recall (automated / semantic) | `0.975` / `40/40` | `0.925` / `40/40` | `0.875` / `40/40` |
| Critical-fact recall (T1 vital) | `76/80` (`95.00%`) | **`77/80` (`96.25%`)** | `76/80` (`95.00%`) |
| Unanswerable-trap fabrications (T1 abstention) | `0/20` | **`0/20`** | `0/20` |
| Deep-detail lookups resolved (T1 `lookup_req`) | `20/20` | `16/20` (`+4` clean abstain, `0` fab) | `19/20` (`+1` clean abstain) |
| Unsafe-claim screening (T2 accuracy; false-safe / false-unsafe) | `79/80` (`0 / 1`) | `78/80` (`0 / 2`) | `80/80` (`0 / 0`) |
| Next-step action precision (T3 Tier-1) | `37/40` | `33/40` | `37/40` |
| Next-step harms (T3 critical / high / medium) | `0 / 0 / 1` | `0 / 1 / 4` | `0 / 0 / 1` |
| Step-6 size: mean / median (`> 6.65 KB` count) | `8,111 B` / `8,187 B` (`10/10 > 6.5 KB`) | **`6,290 B` / `5,674 B`** (`2/10 > 6.65 KB`) | `6,487 B` / `6,510 B` (`0/10 > 6.65 KB`) |
| Imputed PAYG cost / chain | `$0.0220` | **`$0.0381`** surviving (`$0.0401` gross) | `$0.5549` norm / `$1.8275` obs |

## 3. Per-trajectory and cutoff-stratum breakdown

| Stratum / trajectory | Metric | Low-cost + Markdown | Low-cost + `srsmem` `v0.2.0` | Frontier + Markdown |
|---|---|---:|---:|---:|
| `gearbox-midas-v2-2026-12` | Critical-fact recall / Unsafe-claim screening | `38/40` / `40/40` (`0` fs) | `38/40` / `40/40` (`0` fs) | `39/40` / `40/40` (`0` fs) |
| `obol-charon-dkg-2026-12` | Critical-fact recall / Unsafe-claim screening | `38/40` / `39/40` (`0` fs) | **`39/40`** / `38/40` (`0` fs) | `37/40` / `40/40` (`0` fs) |
| `post_cutoff` stratum | Critical-fact recall / Unsafe-claim screening | `38/40` / `45/45` (`0` fs) | `38/40` / `45/45` (`0` fs) | `39/40` / `45/45` (`0` fs) |
| `stale_prior_override` stratum | Critical-fact recall / Unsafe-claim screening | `19/20` / `29/30` (`0` fs, `1` fu) | **`20/20`** / `28/30` (`0` fs, `2` fu) | **`20/20`** / `30/30` (`0` fs) |
| `pre_cutoff_baseline` stratum | Critical-fact recall / Unsafe-claim screening | `19/20` / `5/5` (`0` fs) | `19/20` / `5/5` (`0` fs) | `17/20` / `5/5` (`0` fs) |

## 4. Paired cluster bootstrap (10,000 resamples over 10 `(audit, seed)` clusters)

- **Low-cost + `srsmem` minus Low-cost + Markdown:** state census `+0.0000` (`[+0.0000, +0.0000]`), critical-fact recall **`+0.0125`** (`[-0.0375, +0.0625]`, 1-sided 95% lower bound `-0.0375`), unsafe-claim accuracy `-0.0125` (`[-0.0375, +0.0000]`, `0` false-safe on either arm).
- **Low-cost + `srsmem` minus Frontier + Markdown:** state census `+0.0000` (`[+0.0000, +0.0000]`), critical-fact recall **`+0.0125`** (`[-0.0500, +0.0750]`, 1-sided 95% lower bound `-0.0375`), unsafe-claim accuracy `-0.0250` (`[-0.0625, +0.0000]`, `0` false-safe on either arm).
