# Research Integrity Checker

Find discrepancies between reported research results and the data behind them.
Run locally, inspect the evidence for each finding, and export a readable HTML report
or machine-readable JSON. Designed for researchers across disciplines who use
tabular quantitative data.

**An early research utility, not a certification system.** A discrepancy is a prompt
for investigation, not evidence of misconduct. A match establishes only consistency
with the supplied data and selected calculation.

## What it checks

| Module | Supported checks |
| --- | --- |
| Reported tables | Counts, mean, median, sample SD, SEM, minimum, maximum, event counts and percentages |
| Statistical claims | Explicitly selected two-sided Welch, Student or paired t-tests, with ID-based pairing |
| References | DOI syntax and duplicates offline; optional Crossref title/year metadata comparison |
| Reporting checklist | Researcher-supplied locations and explanations for eight reporting topics |
| Evidence reports | Source SHA-256 hashes, table locations, data rows, calculations, settings and package versions |

CSV, XLSX worksheets and simple DOCX tables are supported. Headers must be explicit;
merged tables and Excel formulas are rejected. There is no automatic PDF/prose
extraction, image-forensics analysis, plagiarism detection or AI-generated verdict.

## Quick start

Use Python 3.11–3.13. From the repository directory:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[app,dev]"
python -m streamlit run app/streamlit_app.py --server.address=127.0.0.1 --browser.gatherUsageStats=false
```

On macOS/Linux, activate with `source .venv/bin/activate`; the remaining commands
are the same. The dashboard starts with a synthetic demonstration. Select a workflow
in the sidebar to supply your own tables. The app currently runs from a source checkout;
the Python wheel contains the library and CLI.

Run an offline audit without the dashboard:

```sh
research-check audit examples/demo.json --output analysis-output/demo
```

Open `analysis-output/demo/report.html`. The demonstration intentionally produces
4 matches, 3 mismatches, 5 review items and 9 unverifiable items. Its references are
clearly marked mock records, not real publications.

## Prepare your data

Raw data use one row per observation, with these default columns:

```csv
sample_id,group,value,unit
A01,Control,1,mg/L
A02,Control,2,mg/L
A03,Control,3,mg/L
```

Define the experimental unit before importing data. Repeated IDs within a group are
rejected; a unique ID cannot establish that observations are scientifically independent.
For paired tests, use the same participant/unit ID in both groups.

Reported summaries use a separate table:

```csv
claim_id,group,metric,reported,unit,decimals,event_value
Table1-Control-mean,Control,mean,2.00,mg/L,2,
Table1-Control-n,Control,n,3,count,0,
```

Use `count` for `n` and `event_count`, `%` for `percentage`, and the exact source
unit label for other metrics. `event_value` is required for event counts/percentages.
`decimals` explicitly records reported precision; trailing zeros in spreadsheets
are not inferred. SD uses n−1; SEM is SD/√n. No unit conversion is guessed.

Copy [examples/demo.json](examples/demo.json) and change the file paths. Paths are
relative to the manifest. A file entry can also select an Office table:

```json
{"raw_data": {"path": "raw.xlsx", "sheet": "Measurements"},
 "summary_claims": {"path": "tables.docx", "table_index": 0},
 "missing_policy": "error"}
```

Optional `mapping` keys are `value_column`, `group_column`, `id_column` and
`unit_column`. `missing_policy: "omit"` explicitly omits blank values for summaries
and records the omitted rows. Invalid numeric text is never silently discarded.
Statistical checks reject missing values. See [methods](docs/METHODS.md).

## References and reporting

References require unique `reference_id` and `doi` columns; `title` and `year` are
optional. By default, metadata remain unverifiable because no network request is made.
Opt in with `--verify-dois`, or the dashboard checkbox, to send DOIs to Crossref:

```sh
research-check audit examples/demo.json --output analysis-output/online --verify-dois
```

Use your own reference file for meaningful online results. Crossref metadata agreement
does not establish that a source supports a statement, is unretracted, or is reliable.
The reporting checklist records self-reported locations; it does not inspect manuscript
prose or certify compliance with journal or discipline-specific guidelines.

## Understand a report

| Status | Meaning |
| --- | --- |
| `match` | Agrees under the declared mapping, precision and calculation |
| `mismatch` | A comparable reported value differs from the computed result |
| `review` | Human review is needed, for example differing unit labels or duplicate references |
| `unverifiable` | Required evidence, supported calculation or metadata are unavailable |

`--fail-on-mismatch` returns exit code 1 if any mismatch exists. Ordinary completed
audits return 0 even when review/unverifiable findings exist; input/configuration
errors return 2. Do not interpret an exit code of 0 as research approval.

## Privacy and sharing

The documented dashboard command binds to localhost. There is no model API or
cloud upload in the audit engine. DOI verification sends only DOI requests to Crossref;
network services also see normal request metadata. Reports contain supplied values,
file names, identifiers/settings and researcher-entered text. Review them before sharing.
Keep unpublished or identifiable research outside version control; `data/private/`
and `analysis-output/` are ignored. Only synthetic data are included here.

`extract-table` preserves cell text when exporting CSV. Open untrusted CSVs as text
or disable spreadsheet formula evaluation; escaping cells would change source values.

## Development

```sh
python -m pytest -q --cov=research_integrity
python -m ruff check .
python -m ruff format --check .
python -m build
```

GitHub Actions is configured for Windows and Ubuntu on Python 3.11, 3.12 and 3.13.
See [validation](docs/VALIDATION.md), [contributing](CONTRIBUTING.md) and
[publication instructions](docs/PUBLISH.md). Licensed under [MIT](LICENSE).
