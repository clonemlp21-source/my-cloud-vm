"""HTTP API cho Codespaces. Lắng nghe 0.0.0.0:8080.

GET  /health
POST /analyze   {"fen": "<fen>"}
"""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from server.uci import EngineError, from_env

ENGINE = from_env()
PORT = 8080
LATEST: dict[str, str] = {"fen": "", "best": "", "second": "", "best_score": "", "second_score": ""}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        path = self.path.split("?", 1)[0]
        if path == "/health":
            self._send(200, {"ok": True, "service": "chess-analyst"})
            return
        if path == "/latest":
            self._send(200, LATEST)
            return
        self._send(404, {"error": "not found"})

    def do_POST(self) -> None:
        if self.path.split("?", 1)[0] != "/analyze":
            self._send(404, {"error": "not found"})
            return
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length).decode("utf-8", "replace")
        try:
            body = json.loads(raw or "{}")
            fen = str(body.get("fen", "")).strip()
        except json.JSONDecodeError:
            self._send(400, {"error": "JSON không hợp lệ"})
            return
        if fen.count("/") < 7:
            self._send(400, {"error": "Thiếu FEN"})
            return
        if fen == LATEST.get("fen") and LATEST.get("best"):
            self._send(200, LATEST)
            return
        try:
            result = ENGINE.analyze(fen)
        except EngineError as error:
            self._send(503, {"error": str(error)})
            return
        LATEST.clear()
        LATEST.update(result)
        LATEST["fen"] = fen
        self._send(200, LATEST)

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self._cors()
        self.end_headers()

    def _send(self, status: int, payload: dict) -> None:
        data = json.dumps(payload).encode()
        self.send_response(status)
        self._cors()
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _cors(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")

    def log_message(self, fmt: str, *args) -> None:
        print(f"{self.address_string()} {fmt % args}", flush=True)


def main() -> None:
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    print(f"listening {PORT}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
