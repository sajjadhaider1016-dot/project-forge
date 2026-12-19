import sqlite3


def connect(path: str = "audit.db") -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE IF NOT EXISTS events (ts TEXT, actor TEXT, action TEXT)")
    return conn
