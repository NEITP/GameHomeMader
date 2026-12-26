"""Export Games Traders OpenAPI 3.1 schema to docs/openapi.json."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from server.openapi import build_openapi_spec  # noqa: E402


def main() -> None:
    out = ROOT / "docs" / "openapi.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    spec = build_openapi_spec()
    out.write_text(json.dumps(spec, indent=2, sort_keys=True, ensure_ascii=False) + "\n", "utf-8")
    print(f"Exported {len(spec['paths'])} paths to {out}")


if __name__ == "__main__":
    main()
