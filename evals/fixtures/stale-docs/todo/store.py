"""JSON-file storage for todos (single local user)."""

from __future__ import annotations

import json
from pathlib import Path


class Store:
    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self) -> list[dict]:
        if not self.path.exists():
            return []
        return json.loads(self.path.read_text(encoding="utf-8"))

    def save(self, todos: list[dict]) -> None:
        self.path.write_text(json.dumps(todos, indent=2), encoding="utf-8")

    def add(self, text: str) -> dict:
        todos = self.load()
        item = {"id": len(todos) + 1, "text": text, "done": False}
        todos.append(item)
        self.save(todos)
        return item
