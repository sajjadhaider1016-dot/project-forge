"""The chat window: a small local web page served from this machine only.

`forgecheck chat` starts this server on 127.0.0.1 and opens the page in the default browser.
Every request must carry a random per-run token, and the Host header must be the loopback
address, so other websites open in the same browser cannot talk to it. The page has no external
resources, and the model's answers are inserted as text, never as HTML.
"""

from __future__ import annotations

import json
import secrets
import threading
import webbrowser
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

from forge.chat.providers import ProviderError
from forge.chat.session import ChatSession

MAX_BODY = 64 * 1024
PAGE = (Path(__file__).with_name("window.html")).read_text(encoding="utf-8")


class ChatServer:
    def __init__(self, session: ChatSession, port: int = 0) -> None:
        self.session = session
        self.token = secrets.token_urlsafe(24)
        self.lock = threading.Lock()
        self.httpd = ThreadingHTTPServer(("127.0.0.1", port), _handler(self))
        self.httpd.daemon_threads = True
        self.port = int(self.httpd.server_address[1])
        self._serving = False

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}/?t={self.token}"

    def state(self) -> dict[str, Any]:
        provider = self.session.provider
        return {
            "repo": self.session.root.name,
            "provider": provider.describe() if provider else None,
            "provider_name": provider.name if provider else None,
            "pinned": list(self.session.pinned),
            "files": len(self.session.index.paths),
            "max_context_kb": self.session.budget_chars // 1024,
        }

    def serve_forever(self) -> None:
        self._serving = True
        try:
            self.httpd.serve_forever(poll_interval=0.2)
        finally:
            self._serving = False

    def start_in_thread(self) -> threading.Thread:
        t = threading.Thread(target=self.serve_forever, daemon=True)
        t.start()
        return t

    def close(self) -> None:
        if self._serving:  # shutdown() waits for a running serve_forever loop, so only call it then
            self.httpd.shutdown()
        self.httpd.server_close()


def open_window(url: str) -> bool:
    try:
        return bool(webbrowser.open(url, new=1))
    except webbrowser.Error:
        return False


def _handler(server: ChatServer) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        server_version = "forgecheck-chat"
        sys_version = ""

        def log_message(self, format: str, *args: Any) -> None:
            pass

        # -- helpers ------------------------------------------------------------------

        def _host_ok(self) -> bool:
            # Blocks DNS-rebinding: a hostile page's name resolving to 127.0.0.1 sends its own Host.
            return self.headers.get("Host", "") in {f"127.0.0.1:{server.port}", f"localhost:{server.port}"}

        def _token_ok(self) -> bool:
            sent = self.headers.get("X-Forge-Token", "")
            return secrets.compare_digest(sent.encode(), server.token.encode())

        def _send(self, code: int, body: bytes, ctype: str, extra: dict[str, str] | None = None) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def _json(self, code: int, payload: Any) -> None:
            self._send(code, json.dumps(payload).encode("utf-8"), "application/json; charset=utf-8")

        def _body(self) -> dict[str, Any] | None:
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                return None
            if length < 0 or length > MAX_BODY:
                return None
            try:
                data = json.loads(self.rfile.read(length) or b"{}")
            except ValueError:
                return None
            return data if isinstance(data, dict) else None

        # -- routes -------------------------------------------------------------------

        def do_GET(self) -> None:
            if not self._host_ok():
                self._send(403, b"forbidden", "text/plain")
                return
            parts = urlsplit(self.path)
            if parts.path == "/":
                token = (parse_qs(parts.query).get("t") or [""])[0]
                if not secrets.compare_digest(token.encode(), server.token.encode()):
                    self._send(403, b"Open the link printed by forgecheck chat.", "text/plain; charset=utf-8")
                    return
                nonce = secrets.token_urlsafe(16)
                csp = (
                    f"default-src 'none'; script-src 'nonce-{nonce}'; style-src 'nonce-{nonce}'; "
                    "connect-src 'self'; img-src data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
                )
                page = PAGE.replace("{{NONCE}}", nonce)
                self._send(200, page.encode("utf-8"), "text/html; charset=utf-8", {"Content-Security-Policy": csp})
                return
            if parts.path == "/api/state":
                if not self._token_ok():
                    self._json(403, {"error": "bad token"})
                    return
                self._json(200, server.state())
                return
            self._send(404, b"not found", "text/plain")

        def do_POST(self) -> None:
            if not self._host_ok() or not self._token_ok():
                self._json(403, {"error": "forbidden"})
                return
            data = self._body()
            if data is None:
                self._json(400, {"error": "bad request"})
                return
            route = urlsplit(self.path).path
            actions: dict[str, Callable[[dict[str, Any]], None]] = {
                "/api/ask": self._ask,
                "/api/pin": self._pin,
                "/api/unpin": self._unpin,
                "/api/clear": self._clear,
            }
            action = actions.get(route)
            if action is None:
                self._json(404, {"error": "not found"})
                return
            action(data)

        def _pin(self, data: dict[str, Any]) -> None:
            with server.lock:
                rel = server.session.pin(str(data.get("path", "")))
            if rel:
                self._json(200, {"ok": True, "path": rel, **server.state()})
            else:
                self._json(404, {"ok": False, "error": "file not found (or not readable for chat)"})

        def _unpin(self, data: dict[str, Any]) -> None:
            with server.lock:
                rel = server.session.unpin(str(data.get("path", "")))
            self._json(200, {"ok": bool(rel), "path": rel, **server.state()})

        def _clear(self, _data: dict[str, Any]) -> None:
            with server.lock:
                server.session.clear()
            self._json(200, {"ok": True})

        def _ask(self, data: dict[str, Any]) -> None:
            question = str(data.get("question", "")).strip()
            if not question:
                self._json(400, {"error": "empty question"})
                return
            # Stream newline-delimited JSON events; the connection closes when the answer is done.
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.close_connection = True

            def emit(event: dict[str, Any]) -> None:
                try:
                    self.wfile.write((json.dumps(event) + "\n").encode("utf-8"))
                    self.wfile.flush()
                except OSError:
                    pass  # the window was closed mid-answer

            with server.lock:
                try:
                    turn = server.session.ask(question, lambda chunk: emit({"type": "text", "text": chunk}))
                except ProviderError as exc:
                    emit({"type": "error", "message": str(exc)})
                    return
            emit(
                {
                    "type": "done",
                    "sources": turn.selection.paths,
                    "redactions": turn.selection.redactions,
                    "stop_reason": turn.reply.stop_reason,
                }
            )

    return Handler
