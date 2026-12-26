"""Verify OpenAPI 3.1 schema coverage and drift against registered Flask routes."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OPENAPI_PATH = ROOT / "docs" / "openapi.json"


def _flask_to_openapi_path(rule: str) -> str:
    return re.sub(r"<(?:[^:>]+:)?([^>]+)>", r"{\1}", rule)


def test_openapi_covers_all_api_routes_and_matches_exported_file(client):
    live = client.get("/api/openapi.json")
    assert live.status_code == 200
    spec = live.json
    assert spec["openapi"].startswith("3.")

    docs = client.get("/api/docs")
    assert docs.status_code == 200
    assert "swagger-ui" in docs.get_data(as_text=True).lower()

    skip = {"/api/openapi.json", "/api/docs"}
    registered = set()
    for rule in client.application.url_map.iter_rules():
        if not rule.rule.startswith("/api/") or rule.rule in skip:
            continue
        oa_path = _flask_to_openapi_path(rule.rule)
        for method in rule.methods:
            if method in {"GET", "POST", "PUT", "DELETE", "PATCH"}:
                registered.add((oa_path, method.lower()))

    documented = set()
    for oa_path, ops in spec["paths"].items():
        for method, op in ops.items():
            documented.add((oa_path, method.lower()))
            assert op.get("tags"), f"Missing tags on {method.upper()} {oa_path}"
            assert op.get("summary"), f"Missing summary on {method.upper()} {oa_path}"

    missing = registered - documented
    assert not missing, f"Undocumented API routes: {sorted(missing)}"

    assert OPENAPI_PATH.is_file(), "Run python tools/export_openapi.py"
    stored = json.loads(OPENAPI_PATH.read_text(encoding="utf-8"))
    assert stored == spec, "docs/openapi.json is out of date; re-run tools/export_openapi.py"
