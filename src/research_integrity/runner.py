"""Manifest-based audit orchestration. Input paths are explicit; no manuscript inference."""

import json
from pathlib import Path

from .checklist import audit_checklist
from .checks import audit_summaries, audit_ttest
from .inputs import load_table
from .references import audit_references
from .reporting import make_report


def run_audit(manifest_path, *, verify_dois=False):
    path = Path(manifest_path)
    manifest = json.loads(path.read_text(encoding="utf-8"))
    allowed = {
        "raw_data",
        "summary_claims",
        "references",
        "mapping",
        "missing_policy",
        "statistical_claims",
        "reporting_checklist",
    }
    if not isinstance(manifest, dict) or not manifest or set(manifest) - allowed:
        raise ValueError("Manifest is empty or contains unknown fields")

    def load(entry):
        if isinstance(entry, str):
            return load_table(path.parent / entry)
        if (
            not isinstance(entry, dict)
            or set(entry) - {"path", "sheet", "table_index"}
            or "path" not in entry
        ):
            raise ValueError("Input entry must be a path or {path, sheet, table_index}")
        return load_table(
            path.parent / entry["path"],
            sheet=entry.get("sheet"),
            table_index=entry.get("table_index", 0),
        )

    findings = []
    raw = load(manifest["raw_data"]) if "raw_data" in manifest else None
    mapping = manifest.get("mapping", {})
    if set(mapping) - {"value_column", "group_column", "id_column", "unit_column"}:
        raise ValueError("Unknown mapping field")
    if "summary_claims" in manifest:
        if raw is None:
            raise ValueError("Summary claims require raw_data")
        findings.extend(
            audit_summaries(
                raw,
                load(manifest["summary_claims"]),
                missing_policy=manifest.get("missing_policy", "error"),
                **mapping,
            )
        )
    for spec in manifest.get("statistical_claims", []):
        if raw is None:
            raise ValueError("Statistical claims require raw_data")
        findings.append(audit_ttest(raw, spec, **mapping))
    if "references" in manifest:
        findings.extend(audit_references(load(manifest["references"]), online=verify_dois))
    if "reporting_checklist" in manifest:
        findings.extend(audit_checklist(manifest["reporting_checklist"]))
    if not findings:
        raise ValueError("No checks were requested")
    return make_report(
        findings, settings={"manifest": manifest, "doi_network_verification": verify_dois}
    )
