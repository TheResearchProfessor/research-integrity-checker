import json
from pathlib import Path

import pytest
from docx import Document
from openpyxl import Workbook

from research_integrity.cli import main
from research_integrity.inputs import load_table
from research_integrity.models import Finding
from research_integrity.reporting import make_report, to_html, to_json
from research_integrity.runner import run_audit

ROOT = Path(__file__).resolve().parents[1]


def test_csv_precision_and_duplicate_headers(tmp_path):
    p = tmp_path / "table.csv"
    p.write_text("reported,unit\n1.230,mg/L\n", encoding="utf-8")
    assert load_table(p).frame.reported.iloc[0] == "1.230"
    p.write_text("x,x\n1,2\n", encoding="utf-8")
    with pytest.raises(ValueError, match="unique"):
        load_table(p)
    p.write_text("x,y\n1,2,3\n", encoding="utf-8")
    with pytest.raises(ValueError, match="column counts"):
        load_table(p)


def test_xlsx_sheet_and_formula_rejection(tmp_path):
    workbook = Workbook()
    ws = workbook.active
    ws.title = "Results"
    ws.append(["value", "unit"])
    ws.append([2, "mg/L"])
    p = tmp_path / "table.xlsx"
    workbook.save(p)
    assert load_table(p, sheet="Results").frame.value.iloc[0] == 2
    with pytest.raises(ValueError):
        load_table(p, sheet="absent")
    ws["A2"] = "=1+1"
    workbook.save(p)
    with pytest.raises(ValueError, match="Formula"):
        load_table(p)


def test_docx_simple_table_and_merged_rejection(tmp_path):
    document = Document()
    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "value"
    table.cell(0, 1).text = "unit"
    table.cell(1, 0).text = "2.30"
    table.cell(1, 1).text = "mg/L"
    p = tmp_path / "table.docx"
    document.save(p)
    source = load_table(p)
    assert source.frame.value.iloc[0] == "2.30"
    assert "DOCX table 1" in source.location
    with pytest.raises(ValueError):
        load_table(p, table_index=1)
    table.cell(1, 0).merge(table.cell(1, 1))
    document.save(p)
    with pytest.raises(ValueError, match="Merged"):
        load_table(p)


def test_report_escapes_untrusted_html_and_has_provenance():
    findings = [Finding("<script>alert(1)</script>", "review", "<img src=x onerror=alert(1)>")]
    report = make_report(findings, settings={"precision": 2})
    output = to_html(report)
    assert "<script>" not in output and "<img" not in output
    assert "&lt;script&gt;" in output
    assert len(report["audit_payload_sha256"]) == 64
    assert json.loads(to_json(report))["counts"] == {"review": 1}


def test_demo_expected_findings_and_cli(tmp_path):
    report = run_audit(ROOT / "examples/demo.json")
    assert report["counts"] == {"match": 4, "mismatch": 3, "review": 5, "unverifiable": 9}
    main(["audit", str(ROOT / "examples/demo.json"), "--output", str(tmp_path / "out")])
    assert (tmp_path / "out/report.html").is_file()
    assert (tmp_path / "out/report.json").is_file()
    with pytest.raises(SystemExit) as exc:
        main(
            [
                "audit",
                str(ROOT / "examples/demo.json"),
                "--output",
                str(tmp_path / "out"),
                "--fail-on-mismatch",
            ]
        )
    assert exc.value.code == 1


def test_manifest_unknown_fields(tmp_path):
    p = tmp_path / "manifest.json"
    p.write_text('{"invented_feature": true}', encoding="utf-8")
    with pytest.raises(ValueError):
        run_audit(p)
