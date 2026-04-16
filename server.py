from __future__ import annotations

import argparse
import json
import mimetypes
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from smart_traffic import PredictionStore, SmartTrafficService


BASE_DIR = Path(__file__).resolve().parent
WEB_DIR = BASE_DIR / "web"
SERVICE = SmartTrafficService(BASE_DIR)
STORE = PredictionStore(BASE_DIR / "server_data" / "predictions.sqlite3")


class SmartTrafficHandler(BaseHTTPRequestHandler):
    service = SERVICE
    store = STORE
    web_dir = WEB_DIR

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        route = parsed.path

        if route in {"/", "/index.html"}:
            self._serve_file(self.web_dir / "index.html")
            return

        if route.startswith("/static/"):
            relative_path = route.removeprefix("/static/")
            self._serve_file(self.web_dir / relative_path)
            return

        if route == "/api/metadata":
            self._write_json({"ok": True, "data": self.service.metadata()})
            return

        if route == "/api/history":
            query = parse_qs(parsed.query)
            limit = int(query.get("limit", ["20"])[0])
            self._write_json({"ok": True, "data": self.store.list_predictions(limit)})
            return

        if route == "/health":
            self._write_json({"ok": True, "status": "ready"})
            return

        self._write_json({"ok": False, "error": "Not found"}, status=HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:
        route = urlparse(self.path).path

        if route == "/api/predict/traffic":
            self._handle_prediction("traffic", self.service.predict_traffic)
            return

        if route == "/api/predict/bus":
            self._handle_prediction("bus", self.service.predict_bus)
            return

        if route == "/api/predict/metro":
            self._handle_prediction("metro", self.service.predict_metro)
            return

        self._write_json({"ok": False, "error": "Not found"}, status=HTTPStatus.NOT_FOUND)

    def _handle_prediction(self, mode: str, predictor) -> None:
        try:
            payload = self._read_json()
            result = predictor(payload)
            saved = self.store.save_prediction(
                mode=mode,
                summary=result["summary"],
                inputs=result["inputs"],
                prediction_value=result["prediction"],
                unit=result["unit"],
            )
        except ValueError as error:
            self._write_json({"ok": False, "error": str(error)}, status=HTTPStatus.BAD_REQUEST)
            return
        except json.JSONDecodeError:
            self._write_json({"ok": False, "error": "Request body must be valid JSON."}, status=HTTPStatus.BAD_REQUEST)
            return
        except Exception as error:  # pragma: no cover
            self._write_json({"ok": False, "error": f"Server error: {error}"}, status=HTTPStatus.INTERNAL_SERVER_ERROR)
            return

        response = {**result, **saved}
        self._write_json({"ok": True, "data": response}, status=HTTPStatus.CREATED)

    def _serve_file(self, file_path: Path) -> None:
        if not file_path.exists() or not file_path.is_file():
            self._write_json({"ok": False, "error": "Not found"}, status=HTTPStatus.NOT_FOUND)
            return

        content_type = mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
        data = file_path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _read_json(self) -> dict:
        content_length = int(self.headers.get("Content-Length", "0"))
        if content_length <= 0:
            return {}
        raw_body = self.rfile.read(content_length)
        return json.loads(raw_body.decode("utf-8"))

    def _write_json(self, payload: dict, status: HTTPStatus = HTTPStatus.OK) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args) -> None:
        print(f"{self.address_string()} - {format % args}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the Smart Traffic web application.")
    parser.add_argument("--host", default="127.0.0.1", help="Hostname to bind the server to.")
    parser.add_argument("--port", default=8000, type=int, help="Port to bind the server to.")
    arguments = parser.parse_args()

    server = ThreadingHTTPServer((arguments.host, arguments.port), SmartTrafficHandler)
    print(f"Smart Traffic web app running at http://{arguments.host}:{arguments.port}")
    print("Press Ctrl+C to stop the server.")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping server...")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
