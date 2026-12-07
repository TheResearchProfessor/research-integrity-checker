"""Local interface; streamlit run app/streamlit_app.py."""

from pathlib import Path

import pandas as pd
import streamlit as st

from research_integrity import __version__
from research_integrity.checklist import ITEMS, audit_checklist
from research_integrity.checks import audit_summaries, audit_ttest
from research_integrity.inputs import load_table
from research_integrity.references import audit_references
from research_integrity.reporting import make_report, to_html, to_json
from research_integrity.runner import run_audit

ROOT = Path(__file__).resolve().parents[1]
st.set_page_config(page_title="Research Integrity Checker", page_icon="🔎", layout="wide")
st.title("Research Integrity Checker")
st.caption(f"v{__version__} · Evidence-linked consistency checks · Local-first analysis")
st.info(
    "A discrepancy is a reason to investigate—not an allegation of misconduct. Matches do not certify scientific validity."
)
page = st.sidebar.radio(
    "Workspace",
    [
        "Demonstration",
        "Table Consistency",
        "Statistical Claim",
        "Reference Check",
        "Reporting Checklist",
    ],
)
st.sidebar.caption(
    "Offline by default. Optional DOI lookup sends only DOI identifiers to Crossref."
)


def input_table(label, demo_name, key):
    uploaded = st.file_uploader(label, type=["csv", "xlsx", "docx"], key=key)
    if uploaded is None:
        st.caption("SYNTHETIC demonstration input")
        table = load_table(ROOT / "data" / demo_name)
    else:
        suffix = Path(uploaded.name).suffix.lower()
        sheet = (
            st.text_input("Worksheet name (blank = first)", key=key + "sheet")
            if suffix == ".xlsx"
            else None
        )
        index = (
            st.number_input("Word table index (0 = first)", min_value=0, value=0, key=key + "index")
            if suffix == ".docx"
            else 0
        )
        table = load_table(uploaded, sheet=sheet or None, table_index=index)
    st.dataframe(table.frame, hide_index=True)
    st.caption(f"Source: {table.name} · {table.location} · SHA256: {table.sha256}")
    return table


def show_report(report):
    st.subheader("Audit findings")
    columns = st.columns(4)
    for column, status in zip(columns, ["match", "mismatch", "review", "unverifiable"]):
        column.metric(status.capitalize(), report["counts"].get(status, 0))
    rows = [
        {k: f[k] for k in ["check_id", "status", "message", "reported", "computed"]}
        for f in report["findings"]
    ]
    # Text display avoids Arrow mixed-type conversion while preserving original JSON values.
    st.dataframe(pd.DataFrame(rows).astype(str), hide_index=True)
    for finding in report["findings"]:
        with st.expander(f"{finding['check_id']} — {finding['status']}"):
            st.json(finding)
    st.download_button(
        "Download HTML evidence report", to_html(report), "audit-report.html", "text/html"
    )
    st.download_button(
        "Download JSON evidence report", to_json(report), "audit-report.json", "application/json"
    )


try:
    if page == "Demonstration":
        st.markdown("""### Inspect a complete synthetic audit
The example deliberately contains incorrect sample sizes, a mean discrepancy, a unit
mismatch, an absent source group, a statistical claim discrepancy and duplicate references.
Expand a finding to see the input file hash, table rows and calculation settings.

**Match:** agrees within declared precision. **Mismatch:** differs under the specified
calculation. **Review:** needs context, such as units or metadata differences.
**Unverifiable:** required evidence or assumptions are unavailable.
""")
        show_report(run_audit(ROOT / "examples/demo.json"))
    elif page == "Table Consistency":
        raw = input_table("Source observations", "synthetic_raw.csv", "raw")
        claims = input_table("Reported summary table", "synthetic_claims.csv", "claims")
        st.caption(
            "Claims require claim_id, group, metric, reported, unit, decimals. Percentages/event counts additionally require event_value."
        )
        value_column = st.selectbox(
            "Raw measurement column",
            list(raw.frame),
            index=list(raw.frame).index("value") if "value" in raw.frame else 0,
        )
        group_column = st.selectbox(
            "Raw group column",
            list(raw.frame),
            index=list(raw.frame).index("group") if "group" in raw.frame else 0,
        )
        id_column = st.selectbox(
            "Raw independent-unit ID",
            list(raw.frame),
            index=list(raw.frame).index("sample_id") if "sample_id" in raw.frame else 0,
        )
        unit_column = st.selectbox(
            "Raw unit column",
            list(raw.frame),
            index=list(raw.frame).index("unit") if "unit" in raw.frame else 0,
        )
        policy = st.selectbox("Missing numeric values", ["error", "omit"])
        mapping = {
            "value_column": value_column,
            "group_column": group_column,
            "id_column": id_column,
            "unit_column": unit_column,
        }
        if st.button("Check reported table"):
            show_report(
                make_report(
                    audit_summaries(raw, claims, missing_policy=policy, **mapping),
                    settings={"mapping": mapping, "missing_policy": policy},
                )
            )
    elif page == "Statistical Claim":
        raw = input_table(
            "Source observations (sample_id, group, value, unit)", "synthetic_raw.csv", "statsraw"
        )
        if "group" not in raw.frame:
            raise ValueError(
                "Statistical page expects sample_id, group, value and unit; use the manifest API for custom names"
            )
        groups = list(raw.frame.group.dropna().astype(str).unique())
        if len(groups) < 2:
            raise ValueError("At least two groups required")
        a = st.selectbox("Group A", groups)
        b = st.selectbox("Group B", groups, index=1)
        method = st.selectbox("Reported method", ["welch", "student", "paired_t"])
        design = st.selectbox("Experimental design", ["independent", "paired"])
        operator = st.selectbox("Reported p-value operator", ["=", "<", "<=", ">", ">="])
        reported = st.number_input(
            "Reported p-value or boundary", min_value=0.0, max_value=1.0, value=0.001, format="%.6f"
        )
        decimals = st.number_input("Declared decimal places", min_value=0, max_value=12, value=3)
        confirmed = st.checkbox(
            "I reviewed experimental units, distribution/variance assumptions, pairing and sidedness"
        )
        st.caption(
            "Two-sided t-tests only. Paired IDs are matched explicitly; technical replicates must be resolved before checking."
        )
        if st.button("Recompute statistical claim"):
            spec = {
                "check_id": "statistical-claim",
                "group_a": a,
                "group_b": b,
                "method": method,
                "design": design,
                "reported_p": reported,
                "operator": operator,
                "decimals": decimals,
                "assumptions_confirmed": confirmed,
            }
            show_report(make_report([audit_ttest(raw, spec)], settings=spec))
    elif page == "Reference Check":
        references = input_table(
            "References (reference_id, doi; optional title/year)",
            "synthetic_references.csv",
            "references",
        )
        online = st.checkbox(
            "Send DOI identifiers to Crossref for metadata lookup (requires internet)"
        )
        st.caption(
            "Offline checks recognize syntax and duplicates only. Crossref absence does not prove invalidity. Metadata agreement does not establish citation support or retraction status."
        )
        if st.button("Check references"):
            show_report(
                make_report(
                    audit_references(references, online=online),
                    settings={"doi_network_verification": online},
                )
            )
    else:
        st.caption(
            "Self-reported locations and rationale. This checklist does not replace a journal-specific reporting guideline."
        )
        responses = {}
        for key, description in ITEMS.items():
            status = st.selectbox(
                description, ["not_checked", "present", "missing", "not_applicable"], key=key
            )
            location = (
                st.text_input("Section/table/paragraph location", key=key + "location")
                if status == "present"
                else ""
            )
            rationale = (
                st.text_input("Reason not applicable", key=key + "reason")
                if status == "not_applicable"
                else ""
            )
            responses[key] = {"status": status, "location": location, "rationale": rationale}
        if st.button("Compile checklist"):
            show_report(
                make_report(
                    audit_checklist(responses), settings={"method": "researcher self-report"}
                )
            )
except (ValueError, OSError, KeyError, TypeError) as exc:
    st.error(f"Audit could not run: {exc}")
