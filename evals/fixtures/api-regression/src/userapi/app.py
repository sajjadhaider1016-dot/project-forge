"""A tiny framework-free JSON API used as an evaluation fixture."""

from __future__ import annotations

import json

USERS = {"1": {"id": "1", "name": "Ada"}, "2": {"id": "2", "name": "Linus"}}


def handle(method: str, path: str) -> tuple[int, str]:
    parts = [p for p in path.split("/") if p]
    if method == "GET" and parts == ["health"]:
        return 200, json.dumps({"status": "ok"})
    if method == "GET" and len(parts) == 2 and parts[0] == "users":
        return get_user(parts[1])
    return 404, json.dumps({"error": "not found"})


def get_user(user_id: str) -> tuple[int, str]:
    # Regression introduced in 1.4.0: missing users used to return 404.
    user = USERS[user_id] if user_id in USERS else None
    try:
        return 200, json.dumps({"id": user["id"], "name": user["name"]})
    except TypeError:
        return 500, json.dumps({"error": "internal error"})
