# Methods and scope

## Numerical comparisons

Continuous summaries match when the absolute difference is at most half a unit in
the explicitly declared last decimal place, plus a small floating-point tolerance
(8 machine epsilons times the larger magnitude or 1). Ties at that boundary match;
this is a consistency interval, not a reconstruction of a journal's rounding rule.
Precision must be an integer from 0 through 12. Counts require exact equality.
Strict and non-strict p-value inequalities use their stated comparison operators,
without rounding tolerance. All numerical inputs must be finite.

Sample SD uses n−1; SEM divides that SD by √n. The count is the number of usable
values, not the total number enrolled. An event is exact numeric equality to the
declared event value; the percentage denominator is the usable values in that group.
If missing values are explicitly omitted, evidence records their data rows.

## Statistical claims

Only two-sided Welch, pooled-variance Student and paired t-tests are supported.
The researcher must select the method/design and explicitly confirm assumptions.
This confirmation is recorded, not independently verified. At least three units per
group or complete pairs are required by this implementation. Independent groups must
have disjoint IDs; paired groups must have identical ID sets and are joined by ID.
Missing values, inconsistent units and zero sampling variance prevent calculation.

SciPy computes p, t, degrees of freedom, and a 95% interval for the mean difference
(group A minus group B). See its [independent t-test documentation](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.ttest_ind.html)
and [paired t-test documentation](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.ttest_rel.html).
The software does not infer normality, independence, equal variance, the experimental
unit, transformations, multiplicity corrections or a suitable study design. It does
not currently support regression, survival, clustered or longitudinal models.

## DOI metadata

DOI normalization removes an explicit resolver/doi prefix, percent-decodes and
case-folds the identifier. Syntax recognition is a heuristic, not proof of registration.
Trailing punctuation is retained rather than guessed away. Duplicate normalized
identifiers generate review items.

With explicit opt-in, the fixed Crossref `/works/{doi}` endpoint supplies metadata.
Returned identifiers must match. Titles are normalized for case, punctuation and
whitespace; year comparisons accept available published/print/online dates. Failed
requests and missing records are unverifiable, not proof of an invalid reference.
See [Crossref REST API documentation](https://github.com/CrossRef/rest-api-doc).
No automated citation-support or retraction determination is made.

## Provenance and limitations

File hashes cover original bytes. In-memory table hashes cover their canonical CSV
serialization. Data rows are 1-based records excluding the header, not physical CSV
line numbers. DOCX table selection is 0-based in configuration and 1-based in reports.
The report includes package versions, UTC generation time and a hash of its audit
payload. Hashes identify content; they do not prove authenticity or immutability.

This first release is validated on synthetic fixtures, not an externally validated
misconduct-detection dataset. Missing checks, incorrect raw data or an inappropriate
declared method can yield apparently consistent results. Human scientific review
remains necessary, and discipline-specific reporting requirements remain out of scope.
