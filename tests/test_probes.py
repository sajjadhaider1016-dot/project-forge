import http.server
import socket
import threading
import time

import pytest

from forge.probes import ProbeInputError, probe_dns, probe_http, probe_tls


class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/slow":
            time.sleep(3)
        if self.path == "/redirect":
            self.send_response(302)
            self.send_header("Location", "/ok")
            self.end_headers()
            return
        code = 503 if self.path == "/health" else 200
        body = b"database unavailable" if code == 503 else b"all good token=abcdef0123456789"
        self.send_response(code)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("X-Internal-Token", "secret-session-value")
        self.end_headers()
        self.wfile.write(body)

    def do_HEAD(self):
        self.send_response(200)
        self.end_headers()

    def log_message(self, *a):
        pass


@pytest.fixture(scope="module")
def server():
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


def test_pass(server):
    r = probe_http(server + "/ok", contains="all good")
    assert r["status"] == "PASS" and r["status_code"] == 200


def test_body_snippet_redacted(server):
    assert "abcdef0123456789" not in probe_http(server + "/ok")["body_snippet"]


def test_503_fails(server):
    r = probe_http(server + "/health", expect_status=[200])
    assert r["status"] == "FAIL" and r["status_code"] == 503


def test_contains_missing_fails(server):
    assert probe_http(server + "/ok", contains="nope")["status"] == "FAIL"


def test_redirect_followed_and_not(server):
    assert probe_http(server + "/redirect")["final_url"].endswith("/ok")
    assert probe_http(server + "/redirect", follow_redirects=False, expect_status=[302])["status"] == "PASS"


def test_head(server):
    assert probe_http(server + "/ok", method="HEAD")["status"] == "PASS"


def test_timeout_inconclusive(server):
    r = probe_http(server + "/slow", timeout=0.5)
    assert r["status"] == "INCONCLUSIVE"


def test_connection_refused_fails():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    r = probe_http(f"http://127.0.0.1:{port}/")
    assert r["status"] in ("FAIL", "ERROR")


@pytest.mark.parametrize("url", ["ftp://x", "file:///etc/passwd", "localhost/health", "https://user:pw@example.com/"])
def test_bad_urls(url):
    with pytest.raises(ProbeInputError):
        probe_http(url)


def test_post_refused():
    with pytest.raises(ProbeInputError):
        probe_http("http://127.0.0.1/", method="POST")


def test_dns_input_validation():
    with pytest.raises(ProbeInputError):
        probe_dns("bad host/name")


def test_dns_localhost():
    r = probe_dns("localhost")
    assert r["status"] == "PASS" and r["addresses"]


def test_dns_unresolvable():
    assert probe_dns("does-not-exist.invalid")["status"] in ("FAIL", "ERROR")


def test_tls_against_plain_http_fails(server):
    port = int(server.rsplit(":", 1)[1])
    r = probe_tls("127.0.0.1", port, timeout=3)
    assert r["status"] in ("FAIL", "INCONCLUSIVE")


@pytest.mark.network
def test_real_tls():
    r = probe_tls("pypi.org")
    assert r["status"] == "PASS" and r["days_remaining"] > 0


def test_expected_headers(server):
    ok = probe_http(server + "/ok", expect_headers={"X-Frame-Options": "deny", "Content-Length": None})
    assert ok["status"] == "PASS" and ok["expected_headers"] == {"X-Frame-Options": "ok", "Content-Length": "ok"}
    bad = probe_http(
        server + "/ok", expect_headers={"Strict-Transport-Security": None, "X-Frame-Options": "SAMEORIGIN"}
    )
    assert bad["status"] == "FAIL"
    assert bad["expected_headers"] == {"Strict-Transport-Security": "missing", "X-Frame-Options": "mismatch"}


def test_expected_header_values_outside_safe_list_are_not_recorded(server):
    r = probe_http(server + "/ok", expect_headers={"X-Internal-Token": "secret"})
    assert r["status"] == "PASS" and "secret-session-value" not in str(r)


def test_expected_final_url(server):
    assert probe_http(server + "/redirect", expect_final_url=server + "/ok")["status"] == "PASS"
    r = probe_http(server + "/redirect", expect_final_url=server + "/elsewhere")
    assert r["status"] == "FAIL" and "final URL" in r["detail"]


def test_cli_expect_header_validation(cli, server):
    res = cli("probe", "http", server + "/ok", "--expect-header", "bad header=x")
    assert res.code == 2
    res = cli("probe", "http", server + "/ok", "--expect-header", "X-Frame-Options=DENY", "--json")
    assert res.code == 0
