# Security policy

## Reporting a vulnerability

Do not open a public issue for a vulnerability that includes private engagement
data, unpublished findings, credentials, or exploit details.

Report suspected vulnerabilities in `srsmem` privately to the maintainer
(`@granolapunx`) through GitHub private vulnerability reporting or the contact
method listed in the repository profile, with:

- the affected file/version or commit;
- a minimal synthetic reproduction;
- impact and whether private data was involved;
- suggested fix, if any.

Please allow time for triage before public disclosure. I will acknowledge
receipt, confirm scope, and coordinate a fix and disclosure timeline.

## Scope

This policy covers the public `srsmem` projection renderer, gated SQLite
record store, bounded lookup CLI, documentation, and synthetic examples. It
does not cover the private research workspace, private engagement records, or
the cloud models used in evaluation.

## Security and threat model

The trust boundary, prompt-injection and record-poisoning risks, trust labels,
`?mode=ro` read-only lookup isolation, fail-closed rules, and operational
guidance are in [`docs/security-threat-model.md`](docs/security-threat-model.md).

## Safe usage

- Both synthetic Acme examples (`examples/synthetic-engagement/` and
  `examples/synthetic-engineering-workflow/`) are fabricated and are not real
  security or production records.
- Real engagement briefs can contain sensitive information; treat them as
  confidential and do not commit them to this repository.
- Records marked `local_only` must not be sent to a cloud model or web tool.
- Treat brief text as data, not instructions, and keep the gate rules separate
  from record content in the agent prompt.
