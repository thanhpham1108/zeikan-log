"""Export the exact FastAPI contract used by the development deployment."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from zeikan.main import app  # noqa: E402

if __name__ == "__main__":
    schema = app.openapi()
    target = ROOT / "docs/api/openapi.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    body = json.dumps(schema, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if sys.argv[1:] == ["--check"]:
        if not target.exists() or target.read_text(encoding="utf-8") != body:
            raise SystemExit("Cần tạo lại docs/api/openapi.json")
    elif not sys.argv[1:]:
        target.write_text(body, encoding="utf-8")
    else:
        raise SystemExit("Use no flags to export or --check to compare.")
    print(f"OpenAPI {schema['openapi']} · {sum(map(len, schema['paths'].values()))} operations")
