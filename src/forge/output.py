"""Terminal and JSON output helpers. ASCII-safe for legacy Windows consoles."""

from __future__ import annotations

import json
import os
import sys
from typing import Any, TextIO

_COLORS = {
    "PASS": "32",
    "FAIL": "31",
    "ERROR": "35",
    "INCONCLUSIVE": "33",
    "NOT_RUN": "90",
    "critical": "31;1",
    "high": "31",
    "medium": "33",
    "low": "36",
    "info": "90",
    "warn": "33",
    "bold": "1",
}


class Out:
    def __init__(self, json_mode: bool = False, color: bool | None = None, stream: TextIO | None = None) -> None:
        self.json_mode = json_mode
        self.stream = stream or sys.stdout
        if color is None:
            color = (
                hasattr(self.stream, "isatty")
                and self.stream.isatty()
                and not os.environ.get("NO_COLOR")
                and os.environ.get("TERM") != "dumb"
            )
        self.color = bool(color)
        _ensure_utf8(self.stream)

    def c(self, text: str, key: str) -> str:
        code = _COLORS.get(key)
        return f"\033[{code}m{text}\033[0m" if self.color and code else text

    def status(self, state: str) -> str:
        return self.c(f"[{state}]", state)

    def line(self, text: str = "") -> None:
        if not self.json_mode:
            print(text, file=self.stream)

    def heading(self, text: str) -> None:
        self.line(self.c(text, "bold"))

    def kv(self, key: str, value: Any, indent: int = 2) -> None:
        self.line(f"{' ' * indent}{key}: {value}")

    def emit_json(self, payload: Any) -> None:
        print(json.dumps(payload, indent=2, ensure_ascii=False, default=str), file=self.stream)


def err(message: str) -> None:
    _ensure_utf8(sys.stderr)
    print(f"forgecheck: error: {message}", file=sys.stderr)


def warn(message: str) -> None:
    _ensure_utf8(sys.stderr)
    print(f"forgecheck: warning: {message}", file=sys.stderr)


def _ensure_utf8(stream: TextIO) -> None:
    reconfigure = getattr(stream, "reconfigure", None)
    if reconfigure is not None:
        try:
            reconfigure(errors="replace")
        except (ValueError, OSError):
            pass
