"""`forgecheck ask` / `forgecheck chat`: retrieval, secret handling, providers (against local fake servers)."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from forge.chat.context import RepoIndex, is_sensitive, terms
from forge.chat.providers import (
    GeminiProvider,
    OpenAICompatibleProvider,
    ProviderError,
    detect_provider,
    resolve_provider,
)

KEY_ENV = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY")
FAKE_AWS = "AKIA" + "ABCDEFGHIJKLMNOP"


@pytest.fixture(autouse=True)
def _no_keys(monkeypatch, tmp_path):
    for name in (*KEY_ENV, "FORGE_CHAT_PROVIDER", "FORGE_CHAT_MODEL", "FORGE_CHAT_BASE_URL", "OPENAI_BASE_URL"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("FORGE_CHAT_SETTINGS", str(tmp_path / "no-saved-settings.json"))
    monkeypatch.setenv("NO_PROXY", "127.0.0.1,localhost")
    monkeypatch.setenv("no_proxy", "127.0.0.1,localhost")


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "auth.py").write_text(
        "def login(user, password):\n    token = make_session_token(user)\n    return token\n\n"
        "def make_session_token(user):\n    return 'tok-' + user\n",
        encoding="utf-8",
    )
    (tmp_path / "src" / "billing.py").write_text("def charge(amount):\n    return amount * 100\n", encoding="utf-8")
    (tmp_path / "src" / "settings.py").write_text(f'AWS_KEY = "{FAKE_AWS}"\nDEBUG = True\n', encoding="utf-8")
    (tmp_path / ".env").write_text("PASSWORD=hunter2-login\n", encoding="utf-8")
    (tmp_path / "README.md").write_text("# Demo\nA demo service with login and billing.\n", encoding="utf-8")
    return tmp_path


# --------------------------------------------------------------------------- context


def test_terms_split_identifiers():
    got = terms("Where is makeSessionToken and parse_config used?")
    assert {"makesessiontoken", "make", "session", "token", "parse_config", "parse", "config"} <= set(got)
    assert "where" not in got and "is" not in got


@pytest.mark.parametrize(
    "rel,sensitive",
    [
        (".env", True),
        ("app/.env.production", True),
        (".env.example", False),
        ("deploy/server.pem", True),
        ("home/id_rsa", True),
        ("package-lock.json", True),
        ("src/app.py", False),
        ("logo.png", True),
    ],
)
def test_sensitive_files(rel, sensitive):
    assert is_sensitive(rel) is sensitive


def test_select_ranks_relevant_file_first_and_never_reads_env(repo):
    idx = RepoIndex(repo)
    assert ".env" not in idx.paths and ".env" in idx.skipped_sensitive
    sel = idx.select("how does login create the session token?")
    assert sel.paths[0] == "src/auth.py"
    assert ".env" not in sel.paths
    assert "hunter2" not in sel.render()
    assert "5| def make_session_token(user):" in sel.render()  # numbered lines for path:line citations


def test_secrets_are_redacted_before_sending(repo):
    sel = RepoIndex(repo).select("what is in settings AWS_KEY?")
    assert "src/settings.py" in sel.paths
    assert FAKE_AWS not in sel.render()
    assert sel.redactions >= 1


def test_pinned_files_and_budget(repo):
    idx = RepoIndex(repo)
    sel = idx.select("login", budget_chars=10, pinned=["src/billing.py"])
    assert sel.paths == ["src/billing.py"]  # pinned always included, nothing else fits
    assert idx.resolve("billing.py") == "src/billing.py"
    assert idx.resolve("src\\billing.py") == "src/billing.py"
    assert idx.resolve(".env") is None


def test_question_without_matches_falls_back_to_readme(repo):
    sel = RepoIndex(repo).select("??")
    assert sel.paths == ["README.md"]


def test_large_file_sends_excerpts_around_matches(tmp_path):
    lines = [f"x_{i} = {i}" for i in range(3000)]
    lines[1500] = "def needle_function():"
    (tmp_path / "big.py").write_text("\n".join(lines), encoding="utf-8")
    sel = RepoIndex(tmp_path).select("needle_function")
    snip = sel.snippets[0]
    assert not snip.whole and "1501| def needle_function():" in snip.text and "x_10 = 10" not in snip.text


# --------------------------------------------------------------------------- provider selection


def test_no_provider_gives_setup_help():
    with pytest.raises(ProviderError, match="no AI provider is set up"):
        resolve_provider()


def test_detection_order(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    monkeypatch.setenv("GROQ_API_KEY", "q")
    assert detect_provider() == "groq"
    monkeypatch.delenv("GROQ_API_KEY")
    assert detect_provider() == "gemini"
    monkeypatch.setenv("OPENAI_API_KEY", "o")
    assert detect_provider() == "openai"
    monkeypatch.setenv("ANTHROPIC_API_KEY", "a")
    assert detect_provider() == "anthropic"


def test_openai_needs_a_model(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "o")
    with pytest.raises(ProviderError, match="needs a model"):
        resolve_provider()
    p = resolve_provider(model="some-model")
    assert isinstance(p, OpenAICompatibleProvider) and p.api_key == "o"


def test_gemini_default_model(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    p = resolve_provider()
    assert isinstance(p, GeminiProvider) and p.model == "gemini-flash-latest"


def test_unknown_provider():
    with pytest.raises(ProviderError, match="unknown provider"):
        resolve_provider("nope", "m")


# --------------------------------------------------------------------------- fake servers


class FakeServer:
    def __init__(self, handler_body):
        self.requests: list[dict] = []
        self.models: list[str] | None = ["whisper-large-v3", "llama-3.3-70b-versatile", "openai/gpt-oss-120b"]
        outer = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                outer.requests.append({"path": self.path, "headers": dict(self.headers), "body": None})
                body = json.dumps({"object": "list", "data": [{"id": m} for m in outer.models or []]}).encode()
                code = 401 if outer.models is None else 200
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])) or b"{}")
                outer.requests.append({"path": self.path, "headers": dict(self.headers), "body": body})
                status, events = handler_body(self.path, body)
                self.send_response(status)
                self.send_header("Content-Type", "text/event-stream" if status == 200 else "application/json")
                self.end_headers()
                if status != 200:
                    self.wfile.write(json.dumps({"error": {"message": "bad key"}}).encode())
                    return
                for name, ev in events:
                    if name:
                        self.wfile.write(f"event: {name}\n".encode())
                    data = ev if isinstance(ev, str) else json.dumps(ev)
                    self.wfile.write(f"data: {data}\n\n".encode())

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self):
        self.httpd.shutdown()


def _openai_events(_path, _body):
    chunks = ["The login ", "is in src/auth.py:1."]
    return 200, [(None, {"choices": [{"delta": {"content": c}, "finish_reason": None}]}) for c in chunks] + [
        (None, {"choices": [{"delta": {}, "finish_reason": "stop"}]}),
        (None, "[DONE]"),
    ]


@pytest.fixture
def openai_server():
    s = FakeServer(_openai_events)
    yield s
    s.close()


def test_openai_compatible_streams_and_sends_context(openai_server, repo):
    p = OpenAICompatibleProvider("ollama", "llama", openai_server.url + "/v1", None)
    seen: list[str] = []
    reply = p.reply("SYS", [{"role": "user", "content": "Q"}], seen.append)
    assert reply.text == "The login is in src/auth.py:1." and seen == ["The login ", "is in src/auth.py:1."]
    req = openai_server.requests[0]
    assert req["path"] == "/v1/chat/completions"
    assert req["body"]["messages"][0] == {"role": "system", "content": "SYS"}
    assert "Authorization" not in req["headers"]


def test_http_error_is_reported_without_key(repo):
    s = FakeServer(lambda _p, _b: (401, []))
    try:
        p = OpenAICompatibleProvider("openai", "m", s.url, "sk-secret-value")
        with pytest.raises(ProviderError) as exc:
            p.reply("S", [{"role": "user", "content": "Q"}])
        assert "401" in str(exc.value) and "sk-secret-value" not in str(exc.value)
    finally:
        s.close()


def test_gemini_request_shape():
    def events(_path, _body):
        return 200, [
            (None, {"candidates": [{"content": {"parts": [{"text": "thinking", "thought": True}, {"text": "Hi"}]}}]}),
            (None, {"candidates": [{"content": {"parts": [{"text": " there"}]}, "finishReason": "STOP"}]}),
        ]

    s = FakeServer(events)
    try:
        p = GeminiProvider("gem", "gk", s.url)
        reply = p.reply(
            "SYS",
            [{"role": "user", "content": "a"}, {"role": "assistant", "content": "b"}, {"role": "user", "content": "c"}],
        )
        assert reply.text == "Hi there" and reply.stop_reason == "STOP"
        req = s.requests[0]
        assert req["path"] == "/models/gem:streamGenerateContent?alt=sse"
        assert {k.lower(): v for k, v in req["headers"].items()}["x-goog-api-key"] == "gk"
        assert [c["role"] for c in req["body"]["contents"]] == ["user", "model", "user"]
        assert req["body"]["systemInstruction"]["parts"][0]["text"] == "SYS"
    finally:
        s.close()


def test_anthropic_provider_uses_sdk_streaming(monkeypatch):
    anthropic = pytest.importorskip("anthropic")
    from forge.chat.providers import AnthropicProvider

    def events(_path, _body):
        msg = {
            "id": "msg_1",
            "type": "message",
            "role": "assistant",
            "model": "claude-opus-5-5",
            "content": [],
            "stop_reason": None,
            "stop_sequence": None,
            "usage": {"input_tokens": 10, "output_tokens": 0},
        }
        return 200, [
            ("message_start", {"type": "message_start", "message": msg}),
            (
                "content_block_start",
                {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}},
            ),
            (
                "content_block_delta",
                {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": "Answer "}},
            ),
            (
                "content_block_delta",
                {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": "here"}},
            ),
            ("content_block_stop", {"type": "content_block_stop", "index": 0}),
            (
                "message_delta",
                {
                    "type": "message_delta",
                    "delta": {"stop_reason": "end_turn", "stop_sequence": None},
                    "usage": {"output_tokens": 2},
                },
            ),
            ("message_stop", {"type": "message_stop"}),
        ]

    s = FakeServer(events)
    try:
        monkeypatch.setenv("ANTHROPIC_BASE_URL", s.url)
        monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
        p = AnthropicProvider("claude-opus-5-5")
        seen: list[str] = []
        reply = p.reply("SYS", [{"role": "user", "content": "Q"}], seen.append)
        assert reply.text == "Answer here" and seen == ["Answer ", "here"] and reply.stop_reason == "end_turn"
        req = s.requests[0]
        assert req["path"].startswith("/v1/messages")
        assert req["body"]["model"] == "claude-opus-5-5" and req["body"]["stream"] is True
        assert req["body"]["fallbacks"] == "default"
        assert "server-side-fallback-2026-07-01" in req["headers"].get("anthropic-beta", "")
    finally:
        s.close()
    assert anthropic  # imported only to skip when missing


# --------------------------------------------------------------------------- CLI


def test_ask_dry_run_json_needs_no_key(cli, repo):
    r = cli("ask", "--dry-run", "--json", "-C", repo, "where", "is", "login?")
    assert r.code == 0, r.err
    data = r.json()
    assert data["provider"] is None
    assert data["files"][0]["path"] == "src/auth.py"
    assert "<question>\nwhere is login?\n</question>" in data["message"]
    assert "hunter2" not in json.dumps(data)


def test_ask_without_provider_explains_setup(cli, repo):
    r = cli("ask", "-C", repo, "where is login?")
    assert r.code == 3 and "ANTHROPIC_API_KEY" in r.err


def test_ask_with_local_server(cli, repo, openai_server):
    r = cli(
        "ask",
        "-C",
        repo,
        "--provider",
        "ollama",
        "--model",
        "llama",
        "--base-url",
        openai_server.url,
        "where is login?",
    )
    assert r.code == 0, r.err
    assert "The login is in src/auth.py:1." in r.out
    assert "sources: src/auth.py" in r.err
    sent = openai_server.requests[0]["body"]["messages"]
    assert "<repository_overview>" in sent[0]["content"] and "src/auth.py" in sent[1]["content"]


def test_ask_json_and_pinned_file(cli, repo, openai_server):
    r = cli(
        "ask",
        "--json",
        "-C",
        repo,
        "--provider",
        "ollama",
        "--model",
        "m",
        "--base-url",
        openai_server.url,
        "--file",
        "billing.py",
        "login",
    )
    assert r.code == 0, r.err
    data = r.json()
    assert data["answer"].startswith("The login") and data["sources"][0] == "src/billing.py"


def test_ask_rejects_unknown_pinned_file(cli, repo, openai_server):
    r = cli(
        "ask",
        "-C",
        repo,
        "--provider",
        "ollama",
        "--model",
        "m",
        "--base-url",
        openai_server.url,
        "--file",
        ".env",
        "q",
    )
    assert r.code == 2 and "not found" in r.err


def test_chat_repl_commands_and_history(cli, repo, openai_server):
    script = "/help\n/add billing.py\nwhere is login?\n/files\nand the token?\n/clear\n/bogus\n/exit\n"
    r = cli("chat", repo, "--provider", "ollama", "--model", "m", "--base-url", openai_server.url, stdin=script)
    assert r.code == 0, r.err
    assert "/add PATH" in r.out and "pinned src/billing.py" in r.out
    assert r.out.count("The login is in src/auth.py:1.") == 2
    assert "conversation cleared" in r.out and "unknown command /bogus" in r.out
    second = openai_server.requests[1]["body"]["messages"]
    roles = [m["role"] for m in second]
    assert roles == ["system", "user", "assistant", "user"]
    assert "<repository_files>" not in second[1]["content"]  # earlier turns keep only the question


def test_chat_ends_on_eof(cli, repo, openai_server):
    r = cli("chat", repo, "--provider", "ollama", "--model", "m", "--base-url", openai_server.url, stdin="")
    assert r.code == 0


def test_evidence_is_included(cli, repo, openai_server, tmp_path):
    ev = tmp_path / "ev.json"
    assert cli("inspect", repo, "--evidence-out", ev).code == 0
    r = cli(
        "ask",
        "--dry-run",
        "--json",
        "-C",
        repo,
        "--evidence",
        ev,
        "what did forge find?",
    )
    assert r.code == 0, r.err
    assert "<forge_evidence>" in r.json()["system"]


# --------------------------------------------------------------------------- chat window


@pytest.fixture
def window(repo, openai_server):
    import http.client

    from forge.chat.session import ChatSession
    from forge.chat.web import ChatServer

    provider = OpenAICompatibleProvider("ollama", "m", openai_server.url, None)
    server = ChatServer(ChatSession(repo, provider))
    server.start_in_thread()

    def request(method, path, body=None, token=True, host=None):
        conn = http.client.HTTPConnection("127.0.0.1", server.port, timeout=10)
        headers = {"Host": host or f"127.0.0.1:{server.port}"}
        if token:
            headers["X-Forge-Token"] = server.token if token is True else token
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        conn.request(method, path, body=data, headers=headers)
        resp = conn.getresponse()
        return resp.status, dict(resp.getheaders()), resp.read().decode()

    yield server, request
    server.close()


def test_window_page_needs_the_token(window):
    server, request = window
    code, headers, body = request("GET", f"/?t={server.token}", token=False)
    assert code == 200 and "Ask about your code" in body
    assert "nonce-" in headers["Content-Security-Policy"] and "{{NONCE}}" not in body
    assert "default-src 'none'" in headers["Content-Security-Policy"]
    assert request("GET", "/?t=wrong", token=False)[0] == 403
    assert request("GET", "/", token=False)[0] == 403


def test_window_rejects_other_hosts_and_bad_tokens(window):
    server, request = window
    # DNS rebinding: a hostile page reaching 127.0.0.1 under its own name sends its own Host header.
    assert request("GET", f"/?t={server.token}", token=False, host="evil.example")[0] == 403
    assert request("POST", "/api/ask", {"question": "q"}, host=f"evil.example:{server.port}")[0] == 403
    assert request("POST", "/api/ask", {"question": "q"}, token="nope")[0] == 403
    assert request("POST", "/api/ask", {"question": "q"}, token=False)[0] == 403
    assert request("GET", "/api/state", token=False)[0] == 403


def test_window_state_pin_ask_clear(window, openai_server):
    _server, request = window
    code, _, body = request("GET", "/api/state")
    state = json.loads(body)
    assert code == 200 and state["provider"].startswith("ollama (m)") and state["pinned"] == [] and "repo" not in state

    code, _, body = request("POST", "/api/pin", {"path": "billing.py"})
    assert code == 200 and json.loads(body)["pinned"] == ["src/billing.py"]
    assert request("POST", "/api/pin", {"path": ".env"})[0] == 404

    code, headers, body = request("POST", "/api/ask", {"question": "where is login?"})
    assert code == 200 and headers["Content-Type"].startswith("application/x-ndjson")
    events = [json.loads(line) for line in body.splitlines()]
    assert "".join(e["text"] for e in events if e["type"] == "text") == "The login is in src/auth.py:1."
    done = events[-1]
    assert done["type"] == "done" and done["sources"][0] == "src/billing.py" and "src/auth.py" in done["sources"]

    request("POST", "/api/ask", {"question": "and the token?"})
    assert len(openai_server.requests[-1]["body"]["messages"]) == 4  # system + first turn + new question
    assert request("POST", "/api/clear", {})[0] == 200
    request("POST", "/api/ask", {"question": "again"})
    assert len(openai_server.requests[-1]["body"]["messages"]) == 2

    code, _, body = request("POST", "/api/unpin", {"path": "src/billing.py"})
    assert json.loads(body)["pinned"] == []


def test_window_reports_provider_errors(repo):
    from forge.chat.session import ChatSession
    from forge.chat.web import ChatServer

    s = FakeServer(lambda _p, _b: (401, []))
    server = ChatServer(ChatSession(repo, OpenAICompatibleProvider("openai", "m", s.url, "k")))
    server.start_in_thread()
    try:
        import http.client

        conn = http.client.HTTPConnection("127.0.0.1", server.port, timeout=10)
        conn.request(
            "POST",
            "/api/ask",
            body=json.dumps({"question": "q"}),
            headers={"X-Forge-Token": server.token, "Content-Type": "application/json"},
        )
        events = [json.loads(line) for line in conn.getresponse().read().decode().splitlines()]
        assert events == [{"type": "error", "message": events[0]["message"]}] and "401" in events[0]["message"]
    finally:
        server.close()
        s.close()


def test_window_rejects_bad_bodies(window):
    _server, request = window
    assert request("POST", "/api/ask", {"question": "  "})[0] == 400
    assert request("POST", "/api/nothing", {})[0] == 404


def test_chat_no_browser_prints_link_and_stops_on_ctrl_c(cli, repo, openai_server, monkeypatch):
    from forge.chat import web

    def fake_serve(self):
        raise KeyboardInterrupt

    monkeypatch.setattr(web.ChatServer, "serve_forever", fake_serve)
    opened: list[str] = []
    monkeypatch.setattr(web, "open_window", lambda url: opened.append(url) or True)
    r = cli("chat", repo, "--provider", "ollama", "--model", "m", "--base-url", openai_server.url, "--no-browser")
    assert r.code == 0, r.err
    assert "Open this link in your browser:" in r.out and "http://127.0.0.1:" in r.out and "?t=" in r.out
    assert opened == [] and "chat stopped" in r.out


def test_window_page_inserts_model_text_safely():
    page = (Path(__file__).resolve().parents[1] / "src" / "forge" / "chat" / "window.html").read_text(encoding="utf-8")
    assert "innerHTML" not in page and "insertAdjacentHTML" not in page and "eval(" not in page
    assert " on" + "click=" not in page.lower()  # no inline handlers: the CSP allows only nonce'd scripts


# --------------------------------------------------------------------------- cloud setup from the window


@pytest.fixture
def settings(tmp_path, monkeypatch):
    path = tmp_path / "cfg" / "chat.json"
    monkeypatch.setenv("FORGE_CHAT_SETTINGS", str(path))
    return path


def test_saved_settings_are_used_after_env(settings, monkeypatch):
    from forge.chat.providers import load_settings, save_settings

    save_settings("gemini", "saved-key", None)
    assert load_settings() == {"provider": "gemini", "api_key": "saved-key"}
    p = resolve_provider()
    assert isinstance(p, GeminiProvider) and p.api_key == "saved-key"
    monkeypatch.setenv("OPENAI_API_KEY", "env-key")
    p = resolve_provider(model="m")
    assert isinstance(p, OpenAICompatibleProvider) and p.api_key == "env-key"  # environment wins
    import os

    if os.name != "nt":
        assert (settings.stat().st_mode & 0o777) == 0o600


def test_ollama_is_never_chosen_automatically(settings):
    with pytest.raises(ProviderError) as exc:
        resolve_provider()
    assert "ollama" not in str(exc.value).lower()


@pytest.fixture
def empty_window(repo, settings):
    import http.client

    from forge.chat.session import ChatSession
    from forge.chat.web import ChatServer

    server = ChatServer(ChatSession(repo, None))
    server.start_in_thread()

    def request(method, path, body=None):
        conn = http.client.HTTPConnection("127.0.0.1", server.port, timeout=10)
        headers = {"X-Forge-Token": server.token, "Content-Type": "application/json"}
        conn.request(method, path, body=None if body is None else json.dumps(body), headers=headers)
        resp = conn.getresponse()
        return resp.status, json.loads(resp.read().decode() or "{}")

    yield server, request
    server.close()


def test_window_without_provider_shows_cloud_setup(empty_window):
    _server, request = empty_window
    code, state = request("GET", "/api/state")
    assert code == 200 and state["needs_setup"] and state["provider"] is None
    assert [p["id"] for p in state["providers"]] == ["groq", "anthropic", "openai", "gemini"]
    assert request("POST", "/api/ask", {"question": "hi"})[0] == 409


def test_window_setup_switches_provider_and_remembers(empty_window, settings):
    server, request = empty_window
    code, data = request("POST", "/api/setup", {"provider": "gemini", "api_key": "gk-123", "remember": True})
    assert code == 200 and data["ok"] and not data["needs_setup"] and data["provider"].startswith("gemini")
    assert "gk-123" not in json.dumps(data)  # the key is never sent back to the page
    assert json.loads(settings.read_text())["api_key"] == "gk-123"
    assert isinstance(server.session.provider, GeminiProvider)

    code, data = request("POST", "/api/setup", {"provider": "openai", "api_key": "ok-1", "remember": False})
    assert code == 400 and "model" in data["error"]
    code, data = request(
        "POST", "/api/setup", {"provider": "openai", "api_key": "ok-1", "model": "m1", "remember": False}
    )
    assert code == 200 and data["provider"].startswith("openai (m1)")
    assert not settings.exists()  # unticking "remember" forgets the saved key


@pytest.mark.parametrize(
    "body",
    [
        {"provider": "ollama", "api_key": "x"},
        {"provider": "gemini", "api_key": ""},
        {"provider": "gemini", "api_key": "has space"},
        {"provider": "gemini", "api_key": "x" * 600},
    ],
)
def test_window_setup_rejects_bad_input(empty_window, body):
    _server, request = empty_window
    code, data = request("POST", "/api/setup", body)
    assert code == 400 and not data["ok"]


def test_chat_window_starts_without_any_key(cli, repo, settings, monkeypatch):
    from forge.chat import web

    monkeypatch.setattr(web.ChatServer, "serve_forever", lambda self: (_ for _ in ()).throw(KeyboardInterrupt))
    r = cli("chat", repo, "--no-browser")
    assert r.code == 0, r.err
    assert "choose an AI provider in the window" in r.out and repo.name not in r.out


def test_chat_terminal_without_key_explains_setup(cli, repo, settings):
    r = cli("chat", repo, "--terminal", stdin="")
    assert r.code == 3 and "forgecheck chat" in r.err and "ollama" not in r.err.lower()


# --------------------------------------------------------------------------- Groq


@pytest.mark.parametrize(
    "ids,want",
    [
        (
            ["whisper-large-v3", "llama-3.3-70b-versatile", "openai/gpt-oss-120b", "openai/gpt-oss-20b"],
            "openai/gpt-oss-120b",
        ),
        (
            ["moonshotai/kimi-k2-instruct", "moonshotai/kimi-k2-instruct-0905", "llama-guard-4-12b"],
            "moonshotai/kimi-k2-instruct-0905",
        ),
        (["llama-3.1-8b-instant", "playai-tts"], "llama-3.1-8b-instant"),
        (["some-new-model", "whisper-large-v3-turbo"], "some-new-model"),
        (["whisper-large-v3", "groq/compound"], None),
    ],
)
def test_pick_groq_model(ids, want):
    from forge.chat.providers import pick_groq_model

    assert pick_groq_model(ids) == want


def test_groq_picks_model_from_its_list_and_chats(openai_server, monkeypatch, repo):
    monkeypatch.setenv("GROQ_API_KEY", "gsk-test")
    monkeypatch.setenv("FORGE_CHAT_BASE_URL", openai_server.url)
    p = resolve_provider()
    assert p.name == "groq" and p.model == "openai/gpt-oss-120b"
    listing = openai_server.requests[0]
    assert listing["path"] == "/models" and listing["headers"]["Authorization"] == "Bearer gsk-test"
    assert p.reply("S", [{"role": "user", "content": "q"}]).text.startswith("The login")


def test_groq_bad_key_is_reported(openai_server, monkeypatch):
    openai_server.models = None  # the fake answers 401
    monkeypatch.setenv("GROQ_API_KEY", "bad")
    monkeypatch.setenv("FORGE_CHAT_BASE_URL", openai_server.url)
    with pytest.raises(ProviderError, match="401"):
        resolve_provider()


def test_window_setup_with_groq(empty_window, settings, openai_server, monkeypatch):
    monkeypatch.setenv("FORGE_CHAT_BASE_URL", openai_server.url)
    server, request = empty_window
    code, data = request("POST", "/api/setup", {"provider": "groq", "api_key": "gsk-1", "remember": True})
    assert code == 200 and data["provider"].startswith("groq (openai/gpt-oss-120b)")
    assert json.loads(settings.read_text()) == {"provider": "groq", "api_key": "gsk-1"}
    openai_server.models = None
    code, data = request("POST", "/api/setup", {"provider": "groq", "api_key": "wrong", "remember": True})
    assert code == 400 and "401" in data["error"]
    assert server.session.provider.name == "groq"  # a failed attempt keeps the working provider
