from urllib.error import HTTPError

import pytest

from research_integrity.checklist import audit_checklist
from research_integrity.inputs import source_from_frame
from research_integrity.references import audit_references, normalize_doi


def refs():
    return source_from_frame(
        {
            "reference_id": ["r1", "r2"],
            "doi": ["10.99999/test", "https://doi.org/10.99999/TEST"],
            "title": ["Synthetic title", "Different title"],
            "year": [2020, 2022],
        }
    )


def test_doi_normalization_and_offline_no_calls():
    assert normalize_doi(" DOI: 10.99999/TEST ") == "10.99999/test"
    assert normalize_doi("https://doi.org/10.99999%2FTEST") == "10.99999/test"
    with pytest.raises(ValueError):
        normalize_doi("not a doi")
    result = audit_references(refs())
    assert [r.status for r in result] == ["unverifiable", "review", "unverifiable"]


def test_mock_metadata_agreement_differences_and_cache():
    calls = []

    def lookup(doi):
        calls.append(doi)
        return {"DOI": doi, "title": ["Synthetic title"], "published": {"date-parts": [[2020]]}}

    result = audit_references(refs(), online=True, lookup=lookup)
    assert [r.status for r in result] == ["match", "review", "review"]
    assert len(calls) == 1
    assert "Title differs" in result[-1].message


def test_missing_crossref_record_is_not_invalid_doi():
    def unavailable(doi):
        raise HTTPError("https://api.crossref.org", 404, "not found", {}, None)

    result = audit_references(refs(), online=True, lookup=unavailable)
    assert result[0].status == "unverifiable"
    assert "does not prove" in result[0].message


def test_checklist_never_certifies_user_declaration():
    result = audit_checklist(
        {"sample_size": {"status": "present", "location": "Methods paragraph 2"}}
    )
    assert len(result) == 8
    assert not any(item.status == "match" for item in result)
    assert next(r for r in result if r.check_id == "reporting:sample_size").status == "review"
