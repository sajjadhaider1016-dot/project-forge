"""Repository content must not be able to drive the user's terminal.

A file or test output can contain escape sequences that clear the screen, retitle the window,
conceal text, or bidirectional overrides that reorder a line. Forge shows them escaped instead.
"""

from __future__ import annotations

import json

from forge.output import printable

HOSTILE = "\x1b]0;PWNED\x07\x1b[2J\x1b[8mhidden\x1b[0m \u202eevil\x9b"


def test_printable_escapes_controls_and_bidi():
    out = printable(HOSTILE + "\ttab\nnext")
    assert "\x1b" not in out and "\x07" not in out and "\u202e" not in out and "\x9b" not in out
    assert "\\x1b]0;PWNED\\x07" in out and "\\u202e" in out
    assert "\ttab\nnext" in out  # tabs and newlines are layout, not attacks


def test_printable_keeps_only_forges_own_colour_when_asked():
    own = "\x1b[31m[FAIL]\x1b[0m"
    assert printable(own, keep_own_colour=True) == own
    assert "\x1b" not in printable(own)
    assert "\x1b" not in printable("\x1b[8mconceal", keep_own_colour=True)


def test_secret_scan_output_shows_escapes_instead_of_running_them(cli, tmp_path):
    (tmp_path / "bad.py").write_text(f'api_key = "{HOSTILE}AKIAZZZZZZZZZZZZZZZZ"\n', encoding="utf-8")
    r = cli("scan", "secrets", str(tmp_path), cwd=tmp_path)
    assert r.code == 1
    assert "\x1b" not in r.out and "\u202e" not in r.out
    assert "\\x1b]0;PWNED" in r.out


def test_markdown_report_from_hostile_evidence_is_inert(cli, tmp_path):
    from forge.evidence.record import Evidence

    ev = Evidence("verify")
    ev.check("test", "tests " + HOSTILE, "FAIL", "detail " + HOSTILE, kind="test")
    path = tmp_path / "ev.json"
    path.write_text(json.dumps(ev.to_dict()), encoding="utf-8")
    for fmt in ("md", "text"):
        r = cli("report", str(path), "--format", fmt, cwd=tmp_path)
        assert r.code == 0, r.err  # rendering succeeded; a usage error here would make the test vacuous
        assert "PWNED" in r.out, fmt
        assert "\x1b" not in r.out and "\u202e" not in r.out, fmt
