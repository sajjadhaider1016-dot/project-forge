"""Network probes: HTTP endpoint verification, DNS resolution, TLS inspection.

Probes only run against targets the user names explicitly. They never send
repository content. Response bodies are not stored beyond a short, redacted
snippet.
"""

from __future__ import annotations

import socket
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import UTC, datetime
from typing import Any

from forge import __version__
from forge.redaction import redact_text
from forge.states import Status

USER_AGENT = f"project-forge/{__version__} (+endpoint verification)"
SAFE_HEADERS = (
    "content-type",
    "server",
    "cache-control",
    "strict-transport-security",
    "location",
    "content-length",
    "x-frame-options",
    "content-security-policy",
)


class ProbeInputError(ValueError):
    pass


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


def _status_matches(code: int, expect: list[int] | None) -> bool:
    if expect:
        return code in expect
    return 200 <= code < 400


def probe_http(
    url: str,
    *,
    expect_status: list[int] | None = None,
    contains: str | None = None,
    timeout: float = 10.0,
    method: str = "GET",
    follow_redirects: bool = True,
    max_body: int = 1024 * 1024,
    expect_headers: dict[str, str | None] | None = None,
    expect_final_url: str | None = None,
) -> dict[str, Any]:
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ProbeInputError(f"only absolute http(s) URLs are supported: {url!r}")
    if parsed.username or parsed.password:
        raise ProbeInputError("URLs with embedded credentials are refused (they would be recorded in evidence)")
    if method not in ("GET", "HEAD"):
        raise ProbeInputError("only GET and HEAD are allowed (probes must not change server state)")
    result: dict[str, Any] = {"url": url, "method": method, "expect_status": expect_status or "200-399"}
    handlers: list[Any] = [] if follow_redirects else [_NoRedirect()]
    if parsed.hostname in ("localhost", "127.0.0.1", "::1"):
        handlers.append(urllib.request.ProxyHandler({}))  # loopback traffic never goes through a proxy
    opener = urllib.request.build_opener(*handlers)
    req = urllib.request.Request(url, method=method, headers={"User-Agent": USER_AGENT, "Accept": "*/*"})  # noqa: S310
    start = time.monotonic()
    body = b""
    try:
        with opener.open(req, timeout=timeout) as resp:
            code = resp.status
            headers = {k.lower(): v for k, v in resp.headers.items()}
            final_url = resp.geturl()
            if method == "GET":
                body = resp.read(max_body)
    except urllib.error.HTTPError as exc:
        code = exc.code
        headers = {k.lower(): v for k, v in (exc.headers or {}).items()}
        final_url = exc.geturl() or url
        try:
            body = exc.read(max_body) if method == "GET" else b""
        except OSError:
            body = b""
    except urllib.error.URLError as exc:
        reason = exc.reason
        result["elapsed_ms"] = round((time.monotonic() - start) * 1000, 1)
        if isinstance(reason, ssl.SSLCertVerificationError):
            result.update(
                status=Status.FAIL.value,
                category="tls",
                detail=f"TLS certificate verification failed: {reason.verify_message}",
            )
        elif isinstance(reason, socket.gaierror):
            result.update(status=Status.FAIL.value, category="dns", detail=f"host name did not resolve: {reason}")
        elif isinstance(reason, ConnectionRefusedError):
            result.update(status=Status.FAIL.value, category="connect", detail="connection refused")
        elif isinstance(reason, TimeoutError | socket.timeout):
            result.update(
                status=Status.INCONCLUSIVE.value,
                category="timeout",
                detail=f"no response within {timeout:g}s (endpoint failure and local network restrictions are indistinguishable)",
            )
        else:
            result.update(status=Status.ERROR.value, category="network", detail=f"request failed: {reason}")
        return result
    except TimeoutError:
        result.update(
            status=Status.INCONCLUSIVE.value,
            category="timeout",
            detail=f"no response within {timeout:g}s",
            elapsed_ms=round((time.monotonic() - start) * 1000, 1),
        )
        return result
    except (OSError, ValueError) as exc:
        result.update(status=Status.ERROR.value, category="network", detail=f"request failed: {exc}")
        return result
    elapsed = round((time.monotonic() - start) * 1000, 1)
    text = body.decode("utf-8", errors="replace")
    result.update(
        status_code=code,
        final_url=final_url,
        redirected=final_url != url,
        elapsed_ms=elapsed,
        headers={k: redact_text(v)[0] for k, v in headers.items() if k in SAFE_HEADERS},
        body_bytes=len(body),
        body_snippet=redact_text(text[:300])[0],
    )
    problems = []
    if not _status_matches(code, expect_status):
        problems.append(f"status {code} not in expected {expect_status or '200-399'}")
    if contains is not None and method == "GET" and contains not in text:
        problems.append(f"response body does not contain {contains!r}")
    header_results: dict[str, str] = {}
    for name, want in (expect_headers or {}).items():
        got = headers.get(name.lower())
        if got is None:
            header_results[name] = "missing"
            problems.append(f"header {name} is missing")
        elif want is not None and want.lower() not in got.lower():
            header_results[name] = "mismatch"
            problems.append(f"header {name} does not contain {want!r}")
        else:
            header_results[name] = "ok"
    if header_results:
        # Values of headers outside SAFE_HEADERS are never recorded; only whether they matched.
        result["expected_headers"] = header_results
    if expect_final_url is not None and final_url.rstrip("/") != expect_final_url.rstrip("/"):
        problems.append(f"final URL {final_url} is not the expected {expect_final_url}")
    if parsed.scheme == "https" and "strict-transport-security" not in headers:
        result["notes"] = ["no Strict-Transport-Security header (informational)"]
    result["status"] = Status.FAIL.value if problems else Status.PASS.value
    result["detail"] = "; ".join(problems) if problems else f"HTTP {code} in {elapsed} ms"
    return result


def probe_dns(host: str, timeout: float = 5.0) -> dict[str, Any]:
    if not host or "/" in host or " " in host:
        raise ProbeInputError(f"invalid host name: {host!r}")
    old = socket.getdefaulttimeout()
    socket.setdefaulttimeout(timeout)
    start = time.monotonic()
    try:
        infos = socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP)
    except socket.gaierror as exc:
        return {
            "host": host,
            "status": Status.FAIL.value,
            "detail": f"resolution failed: {exc}",
            "elapsed_ms": round((time.monotonic() - start) * 1000, 1),
        }
    except OSError as exc:
        return {"host": host, "status": Status.ERROR.value, "detail": f"resolver error: {exc}"}
    finally:
        socket.setdefaulttimeout(old)
    addrs = sorted({str(i[4][0]) for i in infos})
    return {
        "host": host,
        "status": Status.PASS.value,
        "addresses": addrs,
        "ipv4": [a for a in addrs if ":" not in a],
        "ipv6": [a for a in addrs if ":" in a],
        "elapsed_ms": round((time.monotonic() - start) * 1000, 1),
        "detail": f"{len(addrs)} address(es)",
        "note": "Resolved via the system resolver; DNSSEC and record types other than A/AAAA are not checked.",
    }


def _parse_cert_time(value: str) -> datetime:
    return datetime.fromtimestamp(ssl.cert_time_to_seconds(value), tz=UTC)


def probe_tls(host: str, port: int = 443, timeout: float = 10.0, warn_days: int = 21) -> dict[str, Any]:
    if not host or "/" in host:
        raise ProbeInputError(f"invalid host name: {host!r}")
    ctx = ssl.create_default_context()
    result: dict[str, Any] = {"host": host, "port": port}
    try:
        with (
            socket.create_connection((host, port), timeout=timeout) as sock,
            ctx.wrap_socket(sock, server_hostname=host) as tls,
        ):
            cert = tls.getpeercert() or {}
            result["protocol"] = tls.version()
            result["cipher"] = (tls.cipher() or ("",))[0]
    except ssl.SSLCertVerificationError as exc:
        result.update(status=Status.FAIL.value, detail=f"certificate verification failed: {exc.verify_message}")
        return result
    except ssl.SSLError as exc:
        result.update(status=Status.FAIL.value, detail=f"TLS handshake failed: {exc.reason or exc}")
        return result
    except socket.gaierror as exc:
        result.update(status=Status.FAIL.value, detail=f"host name did not resolve: {exc}")
        return result
    except TimeoutError:
        result.update(status=Status.INCONCLUSIVE.value, detail=f"no TLS handshake within {timeout:g}s")
        return result
    except OSError as exc:
        result.update(status=Status.FAIL.value, detail=f"connection failed: {exc.strerror or exc}")
        return result
    c: dict[str, Any] = dict(cert)
    not_after = _parse_cert_time(str(c["notAfter"])) if "notAfter" in c else None
    not_before = _parse_cert_time(str(c["notBefore"])) if "notBefore" in c else None
    subject = {str(x[0][0]): str(x[0][1]) for x in c.get("subject", ()) if x}
    issuer = {str(x[0][0]): str(x[0][1]) for x in c.get("issuer", ()) if x}
    sans = [str(v) for k, v in c.get("subjectAltName", ()) if k == "DNS"]
    now = datetime.now(UTC)
    days_left = (not_after - now).days if not_after else None
    result.update(
        subject_cn=subject.get("commonName"),
        issuer_o=issuer.get("organizationName"),
        issuer_cn=issuer.get("commonName"),
        not_before=not_before.isoformat() if not_before else None,
        not_after=not_after.isoformat() if not_after else None,
        days_remaining=days_left,
        san_count=len(sans),
        san_sample=sans[:10],
    )
    if result.get("protocol") in ("TLSv1", "TLSv1.1", "SSLv3"):
        result.update(status=Status.FAIL.value, detail=f"obsolete protocol negotiated: {result['protocol']}")
    elif days_left is not None and days_left < warn_days:
        result.update(status=Status.FAIL.value, detail=f"certificate expires in {days_left} day(s)")
    else:
        result.update(
            status=Status.PASS.value,
            detail=f"valid certificate, {days_left} day(s) remaining, {result.get('protocol')}",
        )
    return result
