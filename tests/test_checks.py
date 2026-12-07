import numpy as np
import pandas as pd
import pytest
from scipy import stats

from research_integrity.checks import audit_summaries, audit_ttest
from research_integrity.inputs import source_from_frame
from research_integrity.numbers import compare_reported


def raw(values=(1, 2, 3, 4), units=None):
    return source_from_frame(
        {
            "sample_id": [f"A{i}" for i in range(len(values))],
            "group": ["A"] * len(values),
            "value": values,
            "unit": units or ["mg/L"] * len(values),
        },
        "raw.csv",
    )


def claim(metric="mean", reported="2.50", unit="mg/L", **extra):
    return source_from_frame(
        [
            {
                "claim_id": "Table1-row1",
                "group": "A",
                "metric": metric,
                "reported": reported,
                "unit": unit,
                "decimals": 2,
                **extra,
            }
        ],
        "claims.csv",
    )


@pytest.mark.parametrize(
    "metric,reported",
    [
        ("n", "4"),
        ("mean", "2.50"),
        ("median", "2.50"),
        ("sd", "1.29"),
        ("sem", ".65"),
        ("min", "1.00"),
        ("max", "4.00"),
    ],
)
def test_known_summary_values(metric, reported):
    f = audit_summaries(raw(), claim(metric, reported, "count" if metric == "n" else "mg/L"))[0]
    assert f.status == "match"
    assert f.evidence[1]["data_rows"] == [1, 2, 3, 4]
    assert len(f.evidence[1]["sha256"]) == 64


def test_discrepancy_unit_and_bad_group():
    assert audit_summaries(raw(), claim(reported=3))[0].status == "mismatch"
    assert audit_summaries(raw(), claim(unit="ug/L"))[0].status == "review"
    assert audit_summaries(raw(), claim(group="absent"))[0].status == "unverifiable"
    assert audit_summaries(raw(), claim("n", 4.1, "count"))[0].status == "mismatch"
    assert (
        audit_summaries(raw(units=["mg/L", "g/L", "mg/L", "mg/L"]), claim())[0].status
        == "unverifiable"
    )


def test_percentages_use_declared_event_and_denominator():
    f = audit_summaries(raw([0, 1, 1, 0]), claim("percentage", 50, "%", event_value=1))[0]
    assert f.status == "match"
    assert f.details["numerator"] == 2 and f.details["denominator"] == 4
    assert audit_summaries(raw(), claim("percentage", 50, "%"))[0].status == "unverifiable"


def test_missing_invalid_ids_and_no_mutation():
    source = raw([1, np.nan, 3, 4])
    before = source.frame.copy(deep=True)
    assert audit_summaries(source, claim())[0].status == "unverifiable"
    result = audit_summaries(source, claim(reported="2.67"), missing_policy="omit")[0]
    assert result.status == "match" and result.details["omitted_data_rows"] == [2]
    pd.testing.assert_frame_equal(source.frame, before)
    source.frame.loc[1, "sample_id"] = source.frame.loc[0, "sample_id"]
    assert audit_summaries(source, claim(), missing_policy="omit")[0].status == "unverifiable"
    assert audit_summaries(raw([1, "bad", 3]), claim())[0].status == "unverifiable"


def test_precision_and_inequality_boundaries():
    assert compare_reported(1.2344, "1.23", decimals=2)["matches"]
    assert not compare_reported(1.2351, "1.23", decimals=2)["matches"]
    assert not compare_reported(0.05, 0.05, operator="<")["matches"]
    assert compare_reported(0.05, 0.05, operator="<=")["matches"]
    for decimals in [-1, 13, 1.5, "bad"]:
        with pytest.raises(ValueError):
            compare_reported(1, 1, decimals=decimals)


def stats_source(paired=False):
    a = [1, 2, 4, 6]
    b = [2, 4, 5, 8]
    return (
        source_from_frame(
            {
                "sample_id": ["s1", "s2", "s3", "s4"]
                + (["s1", "s2", "s3", "s4"] if paired else ["t1", "t2", "t3", "t4"]),
                "group": ["A"] * 4 + ["B"] * 4,
                "value": a + b,
                "unit": ["mg/L"] * 8,
            }
        ),
        a,
        b,
    )


@pytest.mark.parametrize("method", ["welch", "student", "paired_t"])
def test_stats_reference_and_pair_matching(method):
    source, a, b = stats_source(method == "paired_t")
    reference = (
        stats.ttest_rel(a, b)
        if method == "paired_t"
        else stats.ttest_ind(a, b, equal_var=method == "student")
    )
    spec = {
        "group_a": "A",
        "group_b": "B",
        "method": method,
        "design": "paired" if method == "paired_t" else "independent",
        "assumptions_confirmed": True,
        "reported_p": str(reference.pvalue),
        "decimals": 8,
    }
    # Row order must not define pairing.
    source.frame = source.frame.sample(frac=1, random_state=42).reset_index(drop=True)
    result = audit_ttest(source, spec)
    assert result.status == "match"
    assert result.computed == pytest.approx(reference.pvalue)
    spec["assumptions_confirmed"] = False
    assert audit_ttest(source, spec).status == "unverifiable"


def test_independence_and_pairing_guards():
    source, _, _ = stats_source(True)
    spec = {
        "group_a": "A",
        "group_b": "B",
        "method": "welch",
        "design": "independent",
        "reported_p": 0.05,
        "assumptions_confirmed": True,
    }
    assert audit_ttest(source, spec).status == "unverifiable"
    spec.update(method="paired_t", design="paired")
    source.frame.loc[7, "sample_id"] = "missing-partner"
    assert audit_ttest(source, spec).status == "unverifiable"
