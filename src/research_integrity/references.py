"""DOI syntax/duplicate checks and opt-in Crossref metadata verification."""

import json
import re
import unicodedata
from datetime import UTC, datetime
from urllib.error import HTTPError, URLError
from urllib.parse import quote, unquote
from urllib.request import Request, urlopen

from .models import Finding


def normalize_doi(value):
    text = str(value).strip()
    text = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", text, flags=re.IGNORECASE)
    text = re.sub(r"^doi:\s*", "", text, flags=re.IGNORECASE)
    text = unquote(text).casefold()
    if not re.fullmatch(r"10\.\d{4,9}/\S+", text) or any(ord(c) < 32 for c in text):
        raise ValueError("DOI syntax is unrecognized; check the supplied identifier")
    return text


def _title_key(value):
    return " ".join(
        "".join(
            c if c.isalnum() else " " for c in unicodedata.normalize("NFKC", str(value)).casefold()
        ).split()
    )


def crossref_lookup(doi):
    """Only the DOI is sent to api.crossref.org; no manuscript or raw data upload."""
    normalized = normalize_doi(doi)
    url = "https://api.crossref.org/works/" + quote(normalized, safe="")
    request = Request(
        url,
        headers={"User-Agent": "research-integrity-checker/0.1.0", "Accept": "application/json"},
    )
    with urlopen(request, timeout=10) as response:
        payload = response.read(2_000_001)
    if len(payload) > 2_000_000:
        raise ValueError("Metadata response exceeds 2 MB")
    record = json.loads(payload)
    if record.get("status") != "ok" or not isinstance(record.get("message"), dict):
        raise ValueError("Unexpected Crossref response")
    return record["message"]


def audit_references(source, *, online=False, lookup=None):
    """Reference table requires reference_id, doi; title/year optional.

    Metadata disagreements require review; matching metadata does not establish that
    a cited paper supports a claim. A Crossref 404 does not prove a DOI is invalid.
    """
    frame = source.frame
    if not {"reference_id", "doi"}.issubset(frame):
        raise ValueError("Reference table requires reference_id and doi")
    if (
        frame.reference_id.isna().any()
        or frame.reference_id.astype(str).str.strip().eq("").any()
        or frame.reference_id.astype(str).duplicated().any()
    ):
        raise ValueError("Reference IDs must be unique and nonempty")
    if lookup is not None and not online:
        raise ValueError("A metadata lookup requires explicit online=True")
    lookup = lookup or crossref_lookup
    seen, cache, results = {}, {}, []
    for position, row in frame.iterrows():
        identifier = str(row.reference_id)
        evidence = [source.evidence([position])]
        try:
            doi = normalize_doi(row.doi)
        except ValueError as exc:
            results.append(Finding(identifier, "review", str(exc), str(row.doi), evidence=evidence))
            continue
        if doi in seen:
            results.append(
                Finding(
                    identifier + ":duplicate",
                    "review",
                    "Repeated normalized DOI",
                    doi,
                    evidence=evidence + [source.evidence([seen[doi]])],
                )
            )
        else:
            seen[doi] = position
        if not online:
            results.append(
                Finding(
                    identifier,
                    "unverifiable",
                    "DOI syntax recognized; external metadata not checked (offline mode)",
                    doi,
                    evidence=evidence,
                )
            )
            continue
        try:
            if doi not in cache:
                try:
                    cache[doi] = lookup(doi)
                except (HTTPError, URLError, TimeoutError, ValueError, OSError) as exc:
                    cache[doi] = exc
            metadata = cache[doi]
            if isinstance(metadata, Exception):
                raise metadata
            if normalize_doi(metadata.get("DOI", "")) != doi:
                raise ValueError("Returned metadata DOI does not match the requested identifier")
            titles = metadata.get("title", [])
            title = titles[0] if isinstance(titles, list) and titles else ""
            years = set()
            for key in ("published", "published-print", "published-online"):
                parts = metadata.get(key, {}).get("date-parts", [])
                if parts and parts[0]:
                    years.add(str(parts[0][0]))
            differences, checked = [], []
            supplied_title = row.get("title")
            if isinstance(supplied_title, str) and supplied_title.strip():
                checked.append("title")
                if not title or _title_key(supplied_title) != _title_key(title):
                    differences.append(
                        "Title differs from Crossref metadata or metadata title is absent"
                    )
            supplied_year = row.get("year")
            if supplied_year is not None and str(supplied_year).strip() not in {"", "nan", "<NA>"}:
                checked.append("year")
                if str(supplied_year).strip().removesuffix(".0") not in years:
                    differences.append(
                        "Year differs from registered publication years or metadata year is absent"
                    )
            evidence.append(
                {
                    "source": "Crossref REST API",
                    "url": "https://api.crossref.org/works/" + quote(doi, safe=""),
                    "retrieved_utc": datetime.now(UTC).isoformat(),
                    "doi": doi,
                    "title": title,
                    "publication_years": sorted(years),
                }
            )
            results.append(
                Finding(
                    identifier,
                    "review" if differences else "match",
                    "; ".join(differences)
                    if differences
                    else "DOI metadata retrieved; supplied metadata fields agree",
                    doi,
                    evidence=evidence,
                    details={
                        "checked_fields": checked,
                        "note": "Metadata agreement is not citation-support, retraction, peer-review or scientific-validity verification.",
                    },
                )
            )
        except (HTTPError, URLError, TimeoutError, ValueError, OSError, TypeError, KeyError) as exc:
            results.append(
                Finding(
                    identifier,
                    "unverifiable",
                    f"Metadata unavailable: {type(exc).__name__}. A missing Crossref record does not prove an invalid DOI.",
                    doi,
                    evidence=evidence,
                )
            )
    return results
