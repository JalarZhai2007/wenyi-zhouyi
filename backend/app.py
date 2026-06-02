"""Flask API for the AI Zhouyi divination backend."""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path
from typing import Any

from flask import Flask, Response, jsonify, request, send_from_directory

try:
    from .cast import cast_by_numbers, cast_by_time, cast_coins
    from .db import export_csv_text, init_db, insert_record, update_rating
    from .gua_table import GuaTable, GuaTableError, coerce_changing, coerce_code, public_gua
    from .interpret import generate_interpretation
except ImportError:  # Allows `python app.py` from the backend directory.
    from cast import cast_by_numbers, cast_by_time, cast_coins
    from db import export_csv_text, init_db, insert_record, update_rating
    from gua_table import GuaTable, GuaTableError, coerce_changing, coerce_code, public_gua
    from interpret import generate_interpretation


BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DATA_PATH = BASE_DIR / "data" / "guas.json"
DEFAULT_DB_PATH = BASE_DIR / "records.db"
FRONTEND_DIR = BASE_DIR.parent / "frontend"
ALLOWED_CATEGORIES = {"事业", "感情", "学业", "健康", "财运", "其他"}


def create_app(config: dict[str, Any] | None = None) -> Flask:
    app = Flask(__name__)
    app.config.update(
        GUA_DATA_PATH=os.getenv("GUA_DATA_PATH", str(DEFAULT_DATA_PATH)),
        RECORDS_DB=os.getenv("RECORDS_DB", str(DEFAULT_DB_PATH)),
    )
    if config:
        app.config.update(config)

    table = GuaTable.load(app.config["GUA_DATA_PATH"])
    init_db(app.config["RECORDS_DB"])

    @app.before_request
    def handle_options() -> Response | None:
        if request.method == "OPTIONS":
            return Response(status=204)
        return None

    @app.after_request
    def add_cors_headers(response: Response) -> Response:
        response.headers["Access-Control-Allow-Origin"] = os.getenv("CORS_ORIGIN", "*")
        response.headers["Access-Control-Allow-Headers"] = "Content-Type"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
        return response

    @app.get("/api/health")
    def health() -> Response:
        return jsonify({"ok": True, "guas": len(table.guas)})

    @app.post("/api/cast")
    def cast() -> Response:
        payload = request.get_json(silent=True) or {}
        method = payload.get("method", "coins")
        detail: dict[str, Any] = {"method": method}

        try:
            if method == "coins":
                code, changing = cast_coins()
            elif method == "number":
                n1, n2 = parse_two_numbers(payload)
                code, changing, detail = cast_by_numbers(n1, n2)
            elif method == "time":
                code, changing, detail = cast_by_time(datetime.now())
            else:
                return json_error(f"unsupported method: {method}", 400)
        except ValueError as exc:
            return json_error(str(exc), 400)

        ben = table.find_gua(code)
        zhi = table.to_zhi_gua(code, changing)
        return jsonify(
            {
                "code": code,
                "changing": changing,
                "ben": public_gua(ben),
                "zhi": public_gua(zhi),
                "n_changing": len(changing),
                "cast_detail": detail,
            }
        )

    @app.post("/api/interpret")
    def interpret() -> Response:
        payload = request.get_json(silent=True) or {}
        try:
            question = clean_question(payload.get("question"))
            category = clean_category(payload.get("category"))
            code = coerce_code(payload.get("code"))
            changing = coerce_changing(payload.get("changing"))
            ben = table.find_gua(code)
            zhi = table.to_zhi_gua(code, changing)
            selected = table.select_texts(code, changing)
        except (GuaTableError, ValueError) as exc:
            return json_error(str(exc), 400)

        interpretation = generate_interpretation(
            category=category,
            question=question,
            ben=ben,
            zhi=zhi,
            selected=selected,
        )
        record_id = insert_record(
            app.config["RECORDS_DB"],
            question=question,
            category=category,
            ben_gua=ben["full_name"],
            zhi_gua=zhi["full_name"] if zhi else "",
            n_changing=selected["n_changing"],
        )

        ben_response = public_gua(ben, include_text=True) or {}
        ben_response["key_texts"] = selected["prompt_lines"]

        return jsonify(
            {
                "record_id": record_id,
                "ben": ben_response,
                "zhi": public_gua(zhi, include_text=True),
                "rule": selected["rule"],
                **interpretation,
            }
        )

    @app.post("/api/rate")
    def rate() -> Response:
        payload = request.get_json(silent=True) or {}
        try:
            record_id = int(payload.get("record_id"))
            rating = int(payload.get("rating"))
        except (TypeError, ValueError):
            return json_error("record_id and rating must be integers", 400)
        if not 1 <= rating <= 5:
            return json_error("rating must be between 1 and 5", 400)

        updated = update_rating(app.config["RECORDS_DB"], record_id, rating)
        if not updated:
            return json_error("record not found", 404)
        return jsonify({"ok": True})

    @app.get("/api/export.csv")
    def export_csv() -> Response:
        csv_text = export_csv_text(app.config["RECORDS_DB"])
        return Response(
            csv_text,
            mimetype="text/csv; charset=utf-8",
            headers={"Content-Disposition": "attachment; filename=records.csv"},
        )

    # —— 前端静态托管（与 API 同源，免去跨域；缺少 frontend 目录时退回纯 API 服务）——
    @app.get("/")
    def index() -> Response:
        if not (FRONTEND_DIR / "index.html").exists():
            return jsonify({"ok": True, "service": "ai-zhouyi-backend"})
        return send_from_directory(FRONTEND_DIR, "index.html")

    @app.get("/<path:filename>")
    def frontend_asset(filename: str) -> Response:
        if filename.startswith("api/"):
            return json_error("not found", 404)
        if not (FRONTEND_DIR / filename).is_file():
            return json_error("not found", 404)
        return send_from_directory(FRONTEND_DIR, filename)

    return app


def clean_question(value: Any) -> str:
    question = str(value or "").strip()
    if not question:
        raise ValueError("question is required")
    if len(question) > 500:
        raise ValueError("question must be 500 characters or fewer")
    return question


def clean_category(value: Any) -> str:
    category = str(value or "其他").strip()
    if category not in ALLOWED_CATEGORIES:
        category = "其他"
    return category


def parse_two_numbers(payload: dict[str, Any]) -> tuple[int, int]:
    nums = payload.get("numbers")
    if isinstance(nums, list) and len(nums) >= 2:
        raw_a, raw_b = nums[0], nums[1]
    else:
        raw_a, raw_b = payload.get("n1"), payload.get("n2")
    try:
        a, b = int(raw_a), int(raw_b)
    except (TypeError, ValueError):
        raise ValueError("报数起卦需要两个整数")
    if not (1 <= a <= 99999 and 1 <= b <= 99999):
        raise ValueError("报数需在 1 到 99999 之间")
    return a, b


def json_error(message: str, status: int) -> Response:
    response = jsonify({"ok": False, "error": message})
    response.status_code = status
    return response


app = create_app()


if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    app.run(host=os.getenv("HOST", "127.0.0.1"), port=port, debug=os.getenv("FLASK_DEBUG") == "1")

