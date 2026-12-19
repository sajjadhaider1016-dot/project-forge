import sqlite3


def connect(path: str = ":memory:") -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE IF NOT EXISTS users (name TEXT PRIMARY KEY, role TEXT)")
    return conn


def add_user(conn: sqlite3.Connection, name: str, role: str) -> None:
    conn.execute("INSERT INTO users (name, role) VALUES (?, ?)", (name, role))


def find_user(conn: sqlite3.Connection, name: str):
    """Return (name, role) or None."""
    return conn.execute("SELECT name, role FROM users WHERE name = ?", (name,)).fetchone()


def search_users(conn: sqlite3.Connection, prefix: str) -> list[str]:
    """Names starting with ``prefix``, sorted. Wildcards in ``prefix`` match literally."""
    escaped = prefix.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    rows = conn.execute(
        "SELECT name FROM users WHERE name LIKE ? ESCAPE '\\' ORDER BY name", (escaped + "%",)
    ).fetchall()
    return [r[0] for r in rows]
