# Contributing to srsmem

Contributions are welcome: specification or documentation fixes,
projection/store/lookup improvements, tests, and reproducible synthetic
examples.

## Ground rules

- Do not include real engagement records, private findings, vulnerability
  details, prompts, labels, raw answers, credentials, personal environment
  files, or logs. Use fabricated synthetic data only.
- Keep the package deterministic and standard-library-only unless a documented
  need justifies an optional dependency.
- Keep changes focused and update [`docs/methodology.md`](docs/methodology.md)
  and [`docs/cli-reference.md`](docs/cli-reference.md) when projection, gate,
  schema, or CLI behavior changes.
- Do not add AI attribution trailers to commits, pull requests, issues, or
  comments.
- Report security issues privately as described in [`SECURITY.md`](SECURITY.md).
  Do not include private engagement data in public issues.

## Development setup

Requires Python 3.10 or newer. There are no third-party runtime dependencies.
Install in editable mode to register the `srsmem` and `sr` console commands:

```bash
python3 -m pip install -e .
sr brief examples/synthetic-engagement/record.json \
  --out examples/synthetic-engagement/current-state-brief.md
sr brief examples/synthetic-engineering-workflow/record.json \
  --out examples/synthetic-engineering-workflow/current-state-brief.md
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v
```

## Changing a synthetic fixture or golden output

1. Edit `record.json` inside `examples/synthetic-engagement/` or
   `examples/synthetic-engineering-workflow/`.
2. Regenerate `current-state-brief.md` with `sr brief` as shown above.
3. Update that fixture's `SHA256SUMS`:

   ```bash
   (cd examples/synthetic-engagement && sha256sum record.json current-state-brief.md > SHA256SUMS)
   (cd examples/synthetic-engineering-workflow && sha256sum record.json current-state-brief.md > SHA256SUMS)
   ```

   Update the expected canonical record and brief hashes in `tests/` and the
   fixture's `README.md` if they changed.
4. Run the full test suite (`python3 -m unittest discover -s tests -v`).

## Changing evaluation results

`results/test13-summary.md` is generated from `results/test13-summary.json` and
is frozen as the historical Part I trial record. When adding new public summary
files or checking existing generated output, run:

```bash
PYTHONPATH=src python3 -m srsmem results results/test13-summary.json \
  --check results/test13-summary.md
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v
```

Keep limitations beside result tables and preserve exact numerators and
denominators.

## Documentation and terminology links

Defined terms live in [`docs/terminology.md`](docs/terminology.md). Link to
that document once near the top of a document and, where useful, at a term's
first substantive use in a section. Do not hyperlink every repeated occurrence.
The test suite automatically checks every relative Markdown file link and
heading anchor across the repository.

## License

By contributing, you agree that your contributions are licensed under the MIT
License in [`LICENSE`](LICENSE).
