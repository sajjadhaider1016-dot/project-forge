"""Minimal service: /health returns 503 when DB_URL is not configured."""

import os
from http.server import BaseHTTPRequestHandler, HTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        if self.path == "/health":
            ok = bool(os.environ.get("DB_URL"))
            self.send_response(200 if ok else 503)
            self.end_headers()
            self.wfile.write(b"ok" if ok else b"database unavailable")
        else:
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"status-service")


if __name__ == "__main__":
    HTTPServer(("127.0.0.1", 8080), Handler).serve_forever()
