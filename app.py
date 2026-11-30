"""HTTP endpoint that returns the merged client JSON."""

import json
import logging
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from crm_merge.service import build_live_result, load_token

logger = logging.getLogger("crm_merge")
_PUBLIC_PATHS = {"/", "/clients.json"}


class MergeHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/health":
            self._send(200, {"status": "ok"})
            return
        if path not in _PUBLIC_PATHS:
            self._send(404, {"error": "not found"})
            return
        try:
            payload = build_live_result(load_token())
        except Exception:
            logger.exception("failed to build merged clients")
            self._send(502, {"error": "failed to build merged clients"})
            return
        self._send(200, payload)

    def _send(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt: str, *args) -> None:
        logger.info("%s - %s", self.address_string(), fmt % args)


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    port = int(os.environ.get("PORT", "8080"))
    server = ThreadingHTTPServer(("0.0.0.0", port), MergeHandler)
    logger.info("listening on %s", port)
    server.serve_forever()


if __name__ == "__main__":
    main()
