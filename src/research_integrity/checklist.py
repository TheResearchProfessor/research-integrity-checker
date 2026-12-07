"""A transparent self-reported checklist, not an automated reporting certification."""

from .models import Finding

ITEMS = {
    "experimental_unit": "Define the independent experimental unit and technical replicates",
    "sample_size": "Report sample size per analysis and how it was chosen",
    "missing_data": "Describe exclusions, missing data and their handling",
    "statistical_methods": "Name tests, assumptions, sidedness and multiplicity handling",
    "uncertainty": "Report effect estimates, units and appropriate uncertainty intervals",
    "data_provenance": "Identify raw data, transformations and analysis software versions",
    "ethics_if_applicable": "Identify applicable ethics/consent requirements or justify not applicable",
    "data_availability": "State data/code access and any sharing restrictions",
}


def audit_checklist(responses):
    results = []
    for key, description in ITEMS.items():
        answer = responses.get(key, {})
        status = answer.get("status", "not_checked")
        location = str(answer.get("location", "")).strip()
        rationale = str(answer.get("rationale", "")).strip()
        if status not in {"present", "missing", "not_applicable", "not_checked"}:
            raise ValueError(f"Unknown checklist response for {key}")
        if status == "present" and location:
            finding_status, message = (
                "review",
                "Researcher reports this item is present; content has not been independently verified",
            )
        elif status == "not_applicable" and rationale:
            finding_status, message = (
                "review",
                "Researcher marks not applicable; review the stated rationale",
            )
        else:
            finding_status, message = (
                "unverifiable",
                "Reporting item is missing, unchecked or lacks a location/rationale",
            )
        results.append(
            Finding(
                f"reporting:{key}",
                finding_status,
                description + ". " + message,
                evidence=[
                    {"source": "researcher checklist", "location": location, "rationale": rationale}
                ],
                details={"declared_status": status},
            )
        )
    return results
