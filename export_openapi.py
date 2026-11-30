"""Write the OpenAPI spec of the app to openapi.json."""
import json
from pathlib import Path

from app.main import app

out = Path(__file__).resolve().parent / "openapi.json"
with out.open("w", encoding="utf-8") as f:
    json.dump(app.openapi(), f, ensure_ascii=False, indent=2)
print(f"Wrote {out}")
