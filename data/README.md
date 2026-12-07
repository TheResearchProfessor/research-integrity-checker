# Synthetic examples with intentional errors

All sample values, claims, identifiers and references in this directory are
synthetic teaching/test fixtures. They do not represent real experiments or papers.
The intentionally DOI-shaped `10.99999/synthetic-example` is a **mock identifier**,
not a claimed registered DOI or a source supporting any scientific statement.
Run examples offline; online verification is intended for user-supplied real references.

Control values: 1,2,3,4,5,6 mg/L. Treatment: 3,4,5,6,7,8 mg/L.
Each group has six independent synthetic IDs. Correct means are 3.5 and 5.5;
sample SD is sqrt(3.5) for both. Claims intentionally report Treatment n=8 and
mean=5.8, an incompatible unit, an absent group and an unsupported p<0.001.
The reference table demonstrates duplicate and invalid identifier handling.

Column `decimals` declares reporting precision; `unit` uses exact labels.
CSV row locators count data records starting at 1, excluding the header.
Store private datasets outside the repository or in gitignored `data/private/`.
