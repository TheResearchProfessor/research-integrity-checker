"""Explicit table-summary and statistical checks with row-level evidence."""

import numpy as np
import pandas as pd
from scipy import stats

from .models import Finding
from .numbers import compare_reported, finite_number


def _text(value, default=""):
    return default if value is None or pd.isna(value) else str(value).strip()


def _group(source, group, *, value_column, group_column, id_column, missing_policy):
    frame = source.frame
    if not {value_column, group_column, id_column}.issubset(frame):
        raise ValueError("Raw data lack the declared value, group or identifier column")
    positions = np.flatnonzero(frame[group_column].map(_text).to_numpy() == str(group).strip())
    if not len(positions):
        raise ValueError(f"No source rows for group {group!r}")
    selected = frame.iloc[positions]
    ids = selected[id_column].map(_text)
    if ids.eq("").any() or ids.duplicated().any():
        raise ValueError(
            "Missing or repeated identifiers within group; define independent units first"
        )
    original = selected[value_column]
    missing = original.isna() | original.map(lambda v: isinstance(v, str) and not v.strip())
    numeric = pd.to_numeric(original, errors="coerce").to_numpy(dtype=float, na_value=np.nan)
    if np.any(~missing.to_numpy() & ~np.isfinite(numeric)):
        raise ValueError(
            "Source contains invalid numeric text or infinity; no rows silently removed"
        )
    if missing_policy not in {"error", "omit"}:
        raise ValueError("missing_policy must be error or omit")
    if missing.any() and missing_policy == "error":
        raise ValueError("Missing source values require an explicit missing_policy='omit'")
    keep = ~missing.to_numpy()
    if not keep.any():
        raise ValueError("No usable observations")
    return numeric[keep], positions[keep], ids.to_numpy()[keep], positions[~keep]


def audit_summaries(
    raw,
    claims,
    *,
    value_column="value",
    group_column="group",
    id_column="sample_id",
    unit_column="unit",
    missing_policy="error",
):
    """Claims columns: claim_id, group, metric, reported, unit, decimals.

    n counts usable independent IDs; SD uses ddof=1, SEM=SD/sqrt(n). Percentage
    requires an explicit numeric event_value and uses usable rows as denominator.
    Raw units must match reported units; this tool never guesses a conversion.
    """
    required = {"claim_id", "group", "metric", "reported", "unit", "decimals"}
    if not required.issubset(claims.frame):
        raise ValueError(f"Claims require columns: {sorted(required)}")
    ids = claims.frame.claim_id.map(_text)
    if ids.eq("").any() or ids.duplicated().any():
        raise ValueError("Every claim requires a unique nonempty claim_id")
    findings = []
    for position, row in claims.frame.iterrows():
        cid = _text(row.claim_id)
        evidence = [claims.evidence([position], sorted(required))]
        candidate_rows = (
            np.flatnonzero(raw.frame[group_column].map(_text).to_numpy() == _text(row.group))
            if group_column in raw.frame
            else []
        )
        evidence.append(raw.evidence(candidate_rows))
        try:
            metric = _text(row.metric).lower()
            if metric not in {
                "n",
                "mean",
                "median",
                "sd",
                "sem",
                "min",
                "max",
                "percentage",
                "event_count",
            }:
                raise ValueError(f"Unsupported metric: {metric}")
            values, rows, _, omitted = _group(
                raw,
                row.group,
                value_column=value_column,
                group_column=group_column,
                id_column=id_column,
                missing_policy=missing_policy,
            )
            details = {
                "metric": metric,
                "group": _text(row.group),
                "n_used": len(values),
                "missing_policy": missing_policy,
                "used_data_rows": (rows + 1).tolist(),
                "omitted_data_rows": (omitted + 1).tolist(),
            }
            unit = _text(row.unit)
            expected_unit = (
                "count"
                if metric in {"n", "event_count"}
                else "%"
                if metric == "percentage"
                else None
            )
            if expected_unit is None:
                if unit_column not in raw.frame:
                    raise ValueError("Raw measurement units are missing")
                source_units = raw.frame.iloc[rows][unit_column].map(_text).unique()
                if len(source_units) != 1 or not source_units[0]:
                    raise ValueError("Source units are missing or mixed")
                expected_unit = source_units[0]
            if unit != expected_unit:
                findings.append(
                    Finding(
                        cid,
                        "review",
                        "Unit labels differ; numeric equivalence was not evaluated",
                        _text(row.reported),
                        None,
                        evidence,
                        {**details, "source_unit": expected_unit, "reported_unit": unit},
                    )
                )
                continue
            if metric in {"sd", "sem"} and len(values) < 2:
                raise ValueError("SD/SEM require at least two independent values")
            if metric in {"percentage", "event_count"}:
                event = finite_number(row.get("event_value"), "event_value")
                count = int(np.sum(values == event))
                computed = count / len(values) * 100 if metric == "percentage" else count
                details.update(
                    {"event_value": event, "numerator": count, "denominator": len(values)}
                )
            else:
                computed = {
                    "n": lambda v: len(v),
                    "mean": np.mean,
                    "median": np.median,
                    "sd": lambda v: np.std(v, ddof=1),
                    "sem": lambda v: np.std(v, ddof=1) / np.sqrt(len(v)),
                    "min": np.min,
                    "max": np.max,
                }[metric](values)
            comparison = compare_reported(computed, row.reported, decimals=row.decimals)
            if metric in {"n", "event_count"}:
                comparison["matches"] = float(computed) == comparison["reported_number"]
                comparison["rounding_half_width"] = 0.0
            findings.append(
                Finding(
                    cid,
                    "match" if comparison["matches"] else "mismatch",
                    "Compared with supplied source data under the declared mapping",
                    _text(row.reported),
                    float(computed),
                    evidence,
                    {**details, **comparison},
                )
            )
        except (ValueError, TypeError, KeyError, OverflowError) as exc:
            findings.append(
                Finding(cid, "unverifiable", str(exc), _text(row.reported), evidence=evidence)
            )
    return findings


def audit_ttest(
    raw,
    specification,
    *,
    value_column="value",
    group_column="group",
    id_column="sample_id",
    unit_column="unit",
):
    """Recompute one explicit two-sided t-test p-value; never choose a method.

    Missing values are rejected. Paired data are aligned by ID; independent groups
    must have disjoint IDs. Assumptions require explicit researcher confirmation.
    """
    spec = dict(specification)
    cid = str(spec.get("check_id", "statistical-claim"))
    evidence = [{"source": "explicit test specification", "specification": spec}]
    try:
        if spec.get("assumptions_confirmed") is not True:
            raise ValueError("Design and test assumptions have not been confirmed")
        method = spec.get("method")
        if method not in {"welch", "student", "paired_t"}:
            raise ValueError("Choose welch, student or paired_t explicitly")
        if spec.get("design") != ("paired" if method == "paired_t" else "independent"):
            raise ValueError("Method and design are incompatible")
        if spec["group_a"] == spec["group_b"]:
            raise ValueError("Two different groups are required")
        a, ra, ia, _ = _group(
            raw,
            spec["group_a"],
            value_column=value_column,
            group_column=group_column,
            id_column=id_column,
            missing_policy="error",
        )
        b, rb, ib, _ = _group(
            raw,
            spec["group_b"],
            value_column=value_column,
            group_column=group_column,
            id_column=id_column,
            missing_policy="error",
        )
        evidence.extend([raw.evidence(ra), raw.evidence(rb)])
        if min(len(a), len(b)) < 3:
            raise ValueError("At least three independent units or complete pairs required here")
        if unit_column not in raw.frame:
            raise ValueError("Declare source unit labels before comparing groups")
        labels = raw.frame.iloc[np.r_[ra, rb]][unit_column].map(_text).unique()
        if len(labels) != 1 or not labels[0]:
            raise ValueError("Group units are missing or inconsistent")
        if method == "paired_t":
            if set(ia) != set(ib):
                raise ValueError("Paired groups must contain exactly the same identifiers")
            lookup = dict(zip(ib, b))
            b = np.array([lookup[i] for i in ia])
            if np.var(a - b, ddof=1) == 0:
                raise ValueError("Paired differences have zero variance")
            test = stats.ttest_rel(a, b)
        else:
            if set(ia) & set(ib):
                raise ValueError("Independent groups have overlapping identifiers")
            if np.var(a, ddof=1) + np.var(b, ddof=1) == 0:
                raise ValueError("Groups have zero sampling variance")
            test = stats.ttest_ind(a, b, equal_var=method == "student")
        reported = finite_number(spec["reported_p"], "reported_p")
        if not 0 <= reported <= 1:
            raise ValueError("Reported p-value must be in [0,1]")
        comparison = compare_reported(
            test.pvalue,
            reported,
            decimals=spec.get("decimals", 3),
            operator=spec.get("operator", "="),
        )
        ci = test.confidence_interval(confidence_level=0.95)
        details = {
            **comparison,
            "method": method,
            "alternative": "two-sided",
            "n_a": len(a),
            "n_b": len(b),
            "t": float(test.statistic),
            "df": float(test.df),
            "mean_difference_a_minus_b": float(np.mean(a) - np.mean(b)),
            "difference_ci_95": [float(ci.low), float(ci.high)],
            "note": "Reproduces the specified calculation; does not validate design, assumptions, multiplicity or causal interpretation.",
        }
        return Finding(
            cid,
            "match" if comparison["matches"] else "mismatch",
            "Recomputed explicit statistical claim",
            reported,
            float(test.pvalue),
            evidence,
            details,
        )
    except (ValueError, KeyError, TypeError) as exc:
        return Finding(cid, "unverifiable", str(exc), spec.get("reported_p"), evidence=evidence)
