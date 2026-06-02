"""Exercise the API without starting a server."""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ["DISABLE_LLM"] = "1"

from backend.app import create_app  # noqa: E402


def main() -> None:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        app = create_app({"TESTING": True, "RECORDS_DB": str(Path(tmp) / "records.db")})
        client = app.test_client()

        cast_resp = client.post("/api/cast", json={"method": "coins"})
        assert cast_resp.status_code == 200, cast_resp.get_data(as_text=True)
        cast_data = cast_resp.get_json()

        interpret_resp = client.post(
            "/api/interpret",
            json={
                "question": "我该不该接受这个 offer？",
                "category": "事业",
                "code": cast_data["code"],
                "changing": cast_data["changing"],
            },
        )
        assert interpret_resp.status_code == 200, interpret_resp.get_data(as_text=True)
        interpret_data = interpret_resp.get_json()

        rate_resp = client.post(
            "/api/rate",
            json={"record_id": interpret_data["record_id"], "rating": 4},
        )
        assert rate_resp.status_code == 200, rate_resp.get_data(as_text=True)

        export_resp = client.get("/api/export.csv")
        assert export_resp.status_code == 200, export_resp.get_data(as_text=True)
        assert "我该不该接受这个 offer" in export_resp.get_data(as_text=True)

    print("smoke test passed")


if __name__ == "__main__":
    main()
