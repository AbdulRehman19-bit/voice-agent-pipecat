"""Database MCP server: get_customer_record over an in-memory SQLite table
of mock customer accounts.
"""

import sqlite3

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("database")

_CUSTOMERS = [
    (1, "Alice Johnson", "active", 0.00, "2026-06-12"),
    (2, "Bob Martinez", "active", 45.50, "2026-07-01"),
    (3, "Carla Nguyen", "past_due", 129.99, "2026-05-20"),
    (4, "David Kim", "active", 0.00, "2026-07-15"),
    (5, "Elena Rossi", "suspended", 300.00, "2026-04-02"),
    (6, "Frank Osei", "active", 12.00, "2026-07-20"),
]

_conn = sqlite3.connect(":memory:", check_same_thread=False)
_conn.execute(
    """
    CREATE TABLE customers (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL,
        account_status TEXT NOT NULL,
        balance_due REAL NOT NULL,
        last_visit TEXT NOT NULL
    )
    """
)
_conn.executemany("INSERT INTO customers VALUES (?, ?, ?, ?, ?)", _CUSTOMERS)
_conn.commit()


@mcp.tool()
def get_customer_record(identifier: str) -> str:
    """Look up a customer's account record by customer ID or name.

    Args:
        identifier: The customer's numeric ID (e.g. "3") or full/partial name
            (e.g. "Carla" or "Carla Nguyen").
    """
    cursor = _conn.cursor()

    if identifier.strip().isdigit():
        cursor.execute("SELECT * FROM customers WHERE id = ?", (int(identifier),))
    else:
        cursor.execute(
            "SELECT * FROM customers WHERE name LIKE ?",
            (f"%{identifier.strip()}%",),
        )

    row = cursor.fetchone()
    if row is None:
        return f"No customer record found for '{identifier}'."

    customer_id, name, status, balance_due, last_visit = row
    return (
        f"Customer #{customer_id}: {name}. Account status: {status}. "
        f"Balance due: ${balance_due:.2f}. Last visit: {last_visit}."
    )


if __name__ == "__main__":
    mcp.run(transport="stdio")
