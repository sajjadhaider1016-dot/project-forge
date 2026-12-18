import sqlite3


def find_orders(conn: sqlite3.Connection, customer_id: int) -> list[tuple]:
    return conn.execute("SELECT id, total FROM orders WHERE customer_id = ?", (customer_id,)).fetchall()
