# Validation record

Local verification: Windows, Python 3.12.8, version 0.1.0.

- 34 pytest cases passed; core-library statement coverage 85% (479 statements).
- Ruff lint and formatting checks passed.
- Wheel and source distribution built successfully.
- Library loaded from the built wheel and ran the synthetic CLI audit successfully.
- Temporary localhost dashboard returned HTTP 200 for health and HTML endpoints;
  it was stopped after the check.
- Streamlit AppTest exercises all five pages, report actions and the statistical
  assumptions gate as part of the pytest suite.
- Synthetic demonstration produced 4 match, 3 mismatch, 5 review and 9 unverifiable
  findings, as expected. CLI mismatch-exit behavior is tested.

Fixtures cover known summaries, precision boundaries, missing values, mixed units,
duplicate identifiers, explicit event denominators, three t-test variants with
shuffled pairs, CSV/XLSX/DOCX parsing, formula/merged-cell rejection, report HTML
escaping, DOI normalization, mocked Crossref responses/failures, and checklist limits.

Live Crossref access is not part of these tests. This is synthetic validation, not
external validation on a corpus of real manuscripts. Coverage is a measure of tested
code execution, not scientific accuracy. The six-job GitHub Actions matrix must be
checked after upload; no remote CI result is asserted by this local record.
