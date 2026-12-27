"""Zero-dependency Python web server for the Daily Expense Calculator."""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
import re
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from database import DEFAULT_DB_PATH, ExpenseDatabase

STATIC_DIR = Path(__file__).resolve().parent / "static"

EXPENSE_ID_RE = re.compile(r"^/api/expenses/(\d+)$")
CATEGORY_ID_RE = re.compile(r"^/api/categories/(\d+)$")


class ExpenseHandler(BaseHTTPRequestHandler):
    db: ExpenseDatabase

    def log_message(self, format: str, *args: Any) -> None:
        # Keep console output concise
        sys.stderr.write(f"[http] {self.address_string()} - {format % args}\n")

    def _send_json(self, payload: Any, status: int = HTTPStatus.OK) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_error_json(self, message: str, status: int = HTTPStatus.BAD_REQUEST) -> None:
        self._send_json({"error": message}, status=status)

    def _read_json_body(self) -> dict[str, Any]:
        length_raw = self.headers.get("Content-Length", "0")
        try:
            length = int(length_raw)
        except ValueError as exc:
            raise ValueError("Invalid Content-Length header.") from exc
        if length > 1_048_576:
            raise ValueError("Request payload is too large.")
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("Invalid JSON request body.") from exc
        if not isinstance(data, dict):
            raise ValueError("JSON body must be an object.")
        return data

    def _serve_static(self, req_path: str) -> None:
        relative = "index.html" if req_path in ("/", "/index.html") else req_path.lstrip("/")
        candidate = (STATIC_DIR / relative).resolve()
        try:
            candidate.relative_to(STATIC_DIR.resolve())
        except ValueError:
            self._send_error_json("Forbidden", status=HTTPStatus.FORBIDDEN)
            return

        if not candidate.is_file():
            self._send_error_json("Not found", status=HTTPStatus.NOT_FOUND)
            return

        content_type, _ = mimetypes.guess_type(str(candidate))
        if not content_type:
            content_type = "application/octet-stream"
        if content_type.startswith("text/") or content_type in ("application/javascript", "application/json"):
            content_type = f"{content_type}; charset=utf-8"

        data = candidate.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(data)

    @staticmethod
    def _first(qs: dict[str, list[str]], key: str, default: str | None = None) -> str | None:
        values = qs.get(key)
        return values[0] if values and values[0] != "" else default

    @staticmethod
    def _parse_int(value: str | None) -> int | None:
        if value is None or value == "":
            return None
        return int(value)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        try:
            if path == "/api/health":
                self._send_json({"status": "ok"})
                return

            if path == "/api/dashboard":
                period = self._first(qs, "period", "monthly") or "monthly"
                anchor = self._first(qs, "date")
                cat_raw = self._first(qs, "category_id")
                category_id = self._parse_int(cat_raw) if cat_raw else None
                query = self._first(qs, "q")
                data = self.db.get_dashboard(
                    period=period,
                    anchor_date=anchor,
                    category_id=category_id,
                    query=query,
                )
                self._send_json(data)
                return

            if path == "/api/expenses":
                cat_raw = self._first(qs, "category_id")
                rows = self.db.list_expenses(
                    start_date=self._first(qs, "start"),
                    end_date=self._first(qs, "end"),
                    category_id=self._parse_int(cat_raw) if cat_raw else None,
                    query=self._first(qs, "q"),
                )
                self._send_json({"expenses": rows})
                return

            if path == "/api/categories":
                self._send_json({"categories": self.db.list_categories()})
                return

            if path == "/api/settings":
                self._send_json(self.db.get_settings())
                return

            if path == "/api/export":
                cat_raw = self._first(qs, "category_id")
                start_date = self._first(qs, "start")
                end_date = self._first(qs, "end")
                csv_text = self.db.export_csv(
                    start_date=start_date,
                    end_date=end_date,
                    category_id=self._parse_int(cat_raw) if cat_raw else None,
                )
                payload = csv_text.encode("utf-8-sig")
                suffix = f"{start_date}_to_{end_date}" if (start_date and end_date) else "all"
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/csv; charset=utf-8")
                self.send_header("Content-Disposition", f'attachment; filename="expenses_{suffix}.csv"')
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                return

            if path.startswith("/api/"):
                self._send_error_json("API endpoint not found.", status=HTTPStatus.NOT_FOUND)
                return

            self._serve_static(path)
        except ValueError as exc:
            self._send_error_json(str(exc), status=HTTPStatus.BAD_REQUEST)
        except LookupError as exc:
            self._send_error_json(str(exc), status=HTTPStatus.NOT_FOUND)
        except Exception as exc:  # pragma: no cover - defensive fallback
            self._send_error_json(f"Server error: {exc}", status=HTTPStatus.INTERNAL_SERVER_ERROR)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        try:
            body = self._read_json_body()

            if path == "/api/expenses":
                created = self.db.create_expense(body)
                self._send_json(created, status=HTTPStatus.CREATED)
                return

            if path == "/api/categories":
                created = self.db.create_category(
                    name=str(body.get("name", "")),
                    color=str(body.get("color", "#0f766e")),
                    icon=str(body.get("icon", "tag")),
                )
                self._send_json(created, status=HTTPStatus.CREATED)
                return

            if path == "/api/seed":
                count = self.db.seed_sample_data(anchor_date=body.get("anchor_date"))
                self._send_json({"seeded": count})
                return

            if path == "/api/reset":
                removed = self.db.clear_expenses()
                self._send_json({"removed": removed})
                return

            self._send_error_json("API endpoint not found.", status=HTTPStatus.NOT_FOUND)
        except ValueError as exc:
            self._send_error_json(str(exc), status=HTTPStatus.BAD_REQUEST)
        except LookupError as exc:
            self._send_error_json(str(exc), status=HTTPStatus.NOT_FOUND)
        except Exception as exc:  # pragma: no cover
            self._send_error_json(f"Server error: {exc}", status=HTTPStatus.INTERNAL_SERVER_ERROR)

    def do_PUT(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        try:
            body = self._read_json_body()

            exp_match = EXPENSE_ID_RE.match(path)
            if exp_match:
                updated = self.db.update_expense(int(exp_match.group(1)), body)
                self._send_json(updated)
                return

            cat_match = CATEGORY_ID_RE.match(path)
            if cat_match:
                updated = self.db.update_category(int(cat_match.group(1)), body)
                self._send_json(updated)
                return

            if path == "/api/settings":
                settings = self.db.update_settings(body)
                self._send_json(settings)
                return

            self._send_error_json("API endpoint not found.", status=HTTPStatus.NOT_FOUND)
        except ValueError as exc:
            self._send_error_json(str(exc), status=HTTPStatus.BAD_REQUEST)
        except LookupError as exc:
            self._send_error_json(str(exc), status=HTTPStatus.NOT_FOUND)
        except Exception as exc:  # pragma: no cover
            self._send_error_json(f"Server error: {exc}", status=HTTPStatus.INTERNAL_SERVER_ERROR)

    def do_DELETE(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        try:
            exp_match = EXPENSE_ID_RE.match(path)
            if exp_match:
                self.db.delete_expense(int(exp_match.group(1)))
                self._send_json({"deleted": True})
                return

            cat_match = CATEGORY_ID_RE.match(path)
            if cat_match:
                reassign_raw = self._first(qs, "reassign_to")
                reassign_to = int(reassign_raw) if reassign_raw else None
                self.db.delete_category(int(cat_match.group(1)), reassign_to=reassign_to)
                self._send_json({"deleted": True})
                return

            self._send_error_json("API endpoint not found.", status=HTTPStatus.NOT_FOUND)
        except ValueError as exc:
            self._send_error_json(str(exc), status=HTTPStatus.BAD_REQUEST)
        except LookupError as exc:
            self._send_error_json(str(exc), status=HTTPStatus.NOT_FOUND)
        except Exception as exc:  # pragma: no cover
            self._send_error_json(f"Server error: {exc}", status=HTTPStatus.INTERNAL_SERVER_ERROR)


def create_server(host: str = "127.0.0.1", port: int = 8000, db_path: str | Path = DEFAULT_DB_PATH) -> ThreadingHTTPServer:
    db = ExpenseDatabase(db_path)

    class BoundHandler(ExpenseHandler):
        pass

    BoundHandler.db = db
    return ThreadingHTTPServer((host, port), BoundHandler)


def main() -> None:
    default_host = os.environ.get("HOST") or ("0.0.0.0" if "PORT" in os.environ else "127.0.0.1")
    default_port = int(os.environ.get("PORT", "8000"))
    default_db = os.environ.get("EXPENSE_DB_PATH", str(DEFAULT_DB_PATH))

    parser = argparse.ArgumentParser(description="Daily Expense Calculator web app")
    parser.add_argument("--host", default=default_host, help="Host address to bind (default: 127.0.0.1, or 0.0.0.0 when PORT is set)")
    parser.add_argument("--port", type=int, default=default_port, help="Port to listen on (default: 8000 or $PORT)")
    parser.add_argument("--db", default=default_db, help="Path to SQLite database file")
    args = parser.parse_args()

    server = create_server(host=args.host, port=args.port, db_path=args.db)
    print(f"Daily Expense Calculator running at http://{args.host}:{args.port}")
    print(f"Database stored at: {Path(args.db).resolve()}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
