"""Portable JSON and escaped, self-contained HTML evidence reports."""

import hashlib
import html
import json
import platform
from collections import Counter
from datetime import UTC, datetime
from importlib.metadata import version

import numpy as np

from . import __version__


def _clean(value):
    if isinstance(value, dict):
        return {str(k): _clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, np.ndarray)):
        return [_clean(v) for v in value]
    if isinstance(value, (np.integer, np.bool_)):
        return value.item()
    if isinstance(value, (float, np.floating)):
        return float(value) if np.isfinite(value) else None
    return value


def make_report(findings, *, settings=None):
    rows = [f.to_dict() for f in findings]
    settings = settings or {}
    payload = json.dumps(
        _clean({"findings": rows, "settings": settings}), sort_keys=True, allow_nan=False
    ).encode()
    return _clean(
        {
            "software": "research-integrity-checker",
            "version": __version__,
            "generated_utc": datetime.now(UTC).isoformat(),
            "environment": {
                "python": platform.python_version(),
                "numpy": version("numpy"),
                "scipy": version("scipy"),
                "pandas": version("pandas"),
            },
            "audit_payload_sha256": hashlib.sha256(payload).hexdigest(),
            "counts": dict(Counter(row["status"] for row in rows)),
            "settings": settings,
            "findings": rows,
            "scope": "Consistency checks against supplied evidence, not misconduct detection, authorship verification or certification of scientific validity.",
        }
    )


def to_json(report):
    return json.dumps(_clean(report), indent=2, ensure_ascii=False, allow_nan=False)


def to_html(report):
    esc = lambda v: html.escape(str(v), quote=True)
    blocks = []
    for finding in report["findings"]:
        evidence = esc(json.dumps(finding["evidence"], indent=2, ensure_ascii=False))
        details = esc(json.dumps(finding["details"], indent=2, ensure_ascii=False))
        blocks.append(
            f'<article class="{esc(finding["status"])}"><h2>{esc(finding["check_id"])} · {esc(finding["status"])}</h2>'
            f"<p>{esc(finding['message'])}</p><p>Reported: <strong>{esc(finding['reported'])}</strong> · Computed: <strong>{esc(finding['computed'])}</strong></p>"
            f"<details><summary>Evidence and calculation settings</summary><pre>{evidence}</pre><pre>{details}</pre></details></article>"
        )
    return (
        '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
        "<title>Research Integrity — Evidence Report</title><style>body{font:16px system-ui;max-width:1050px;margin:3rem auto;padding:0 1rem;color:#17313d;background:#f5f8fa}"
        "h1{font-size:2rem}article{background:white;border-left:5px solid #70808a;padding:1rem 1.4rem;margin:1rem 0;border-radius:8px}"
        ".match{border-color:#16816b}.mismatch{border-color:#c74534}.review{border-color:#af7807}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:.85rem}summary{cursor:pointer}</style>"
        f"<h1>Research Integrity — Evidence Report</h1><p>{esc(report['scope'])}</p><p>{esc(report['counts'])}</p>"
        f"<p>Version {esc(report['version'])} · {esc(report['generated_utc'])}</p>"
        + "".join(blocks)
        + f"<footer><p>Audit payload SHA256: {esc(report['audit_payload_sha256'])}</p><details><summary>Run settings and environment</summary><pre>{esc(json.dumps({'settings': report['settings'], 'environment': report['environment']}, indent=2))}</pre></details></footer></html>"
    )
