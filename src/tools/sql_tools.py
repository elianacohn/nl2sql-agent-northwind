"""Tools for project idea #3: natural-language queries over the Northwind SQLite DB.

Safety (per the brief): run_select_query executes SELECT statements only.
The connection is opened read-only AND statements with write keywords are
rejected in code - not in the prompt.
"""
from __future__ import annotations

from pathlib import Path

import sqlite3

from .registry import Tool, ToolRegistry

MAX_ROWS = 50

FORBIDDEN_KEYWORDS = (
    "insert", "update", "delete", "drop", "alter", "create",
    "attach", "detach", "pragma", "replace", "vacuum", "truncate",
    "load_extension",
)

# A single statement may run at most this many sqlite VM steps before aborting.
MAX_VM_STEPS = 1_000_000


def _quote_ident(name: str, known_tables: list[str]) -> str:
    if name not in known_tables:
        raise ValueError(f"no such table: {name}")
    return '"' + name.replace('"', '""') + '"'


def _has_forbidden_keyword(sql: str) -> str | None:
    tokens = sql.lower().replace(";", " ; ").split()
    for tok in tokens:
        if tok in FORBIDDEN_KEYWORDS:
            return tok
    return None


def make_registry(db_path: str, rich_schema: bool = True, sanitize_binary: bool = False) -> ToolRegistry:
    registry = ToolRegistry()

    def connect() -> sqlite3.Connection:
        return sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)

    def _table_names() -> list[str]:
        with connect() as con:
            return [
                r[0]
                for r in con.execute(
                    "SELECT name FROM sqlite_master "
                    "WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
                )
            ]

    def list_tables() -> dict:
        if not rich_schema:
            return {"tables": _table_names()}
        # One call gives the model everything it needs to plan joins:
        # columns, row counts, foreign keys and the data's date range.
        skip_cols = {"Photo", "Notes", "PhotoPath", "Picture"}
        tables, relations = [], []
        with connect() as con:
            for name in _table_names():
                q = _quote_ident(name, _table_names())
                cols = [r[1] for r in con.execute(f"PRAGMA table_info({q})") if r[1] not in skip_cols]
                count = con.execute(f"SELECT COUNT(*) FROM {q}").fetchone()[0]
                label = f'"{name}"' if " " in name else name
                tables.append(f"{label}({', '.join(cols)}) [{count} rows]")
                for fk in con.execute(f"PRAGMA foreign_key_list({q})"):
                    relations.append(f"{name}.{fk[3]} -> {fk[2]}.{fk[4]}")
            lo, hi = con.execute("SELECT MIN(OrderDate), MAX(OrderDate) FROM Orders").fetchone()
        return {
            "tables": tables,
            "relations": relations,
            "notes": [
                f"Orders.OrderDate is text 'YYYY-MM-DD HH:MM:SS'; data covers {lo[:10]} to {hi[:10]}. "
                "'Last N days' or 'recent' means relative to that latest date, not today.",
                'Table "Order Details" has a space: always quote it. One row per product line of an order.',
                "Line revenue = UnitPrice*Quantity*(1-Discount). No currency is stored in the data.",
            ],
        }

    def describe_table(table: str) -> dict:
        known = _table_names()
        if table not in known:
            return {"error": f"no such table: {table}. Available: {', '.join(known)}"}
        qname = _quote_ident(table, known)
        with connect() as con:
            info = con.execute(f"PRAGMA table_info({qname})").fetchall()
            columns = [{"name": r[1], "type": r[2]} for r in info]
            cur = con.execute(f"SELECT * FROM {qname} LIMIT 3")
            sample_cols = [d[0] for d in cur.description]
            sample = [dict(zip(sample_cols, row)) for row in cur.fetchall()]
            if sanitize_binary:
                # Only binary (bytes) cell values are replaced by a short placeholder.
                sample = [{k: (f"<binary {len(v)} bytes>" if isinstance(v, (bytes, bytearray)) else v)
                           for k, v in row.items()} for row in sample]
        return {"table": table, "columns": columns, "sample_rows": sample}

    def run_select_query(sql: str) -> dict:
        stripped = sql.strip().rstrip(";")
        if not stripped.lower().startswith("select"):
            return {"error": "only SELECT statements are allowed"}
        bad = _has_forbidden_keyword(stripped)
        if bad:
            return {"error": f"statement rejected: contains forbidden keyword '{bad}'"}
        if ";" in stripped:
            return {"error": "only a single statement is allowed"}
        try:
            with connect() as con:
                steps_used = 0

                def _limit() -> int:
                    nonlocal steps_used
                    steps_used += 1
                    return 1 if steps_used > MAX_VM_STEPS else 0

                con.set_progress_handler(_limit, 100)
                cur = con.execute(stripped)
                columns = [d[0] for d in cur.description or []]
                rows = cur.fetchmany(MAX_ROWS + 1)
        except sqlite3.Error as exc:
            return {"error": f"sqlite error: {exc}"}
        truncated = len(rows) > MAX_ROWS
        return {
            "columns": columns,
            "rows": [list(r) for r in rows[:MAX_ROWS]],
            "truncated": truncated,
        }

    registry.register(Tool(
        name="list_tables",
        description="List all tables with their columns, row counts, foreign-key relations and notes about the data. Call once at the start.",
        parameters={"type": "object", "properties": {}, "required": []},
        func=list_tables,
    ))
    registry.register(Tool(
        name="describe_table",
        description="Show a table's columns, their types, and 3 sample rows. Call this before writing a query - never guess column names.",
        parameters={
            "type": "object",
            "properties": {"table": {"type": "string", "description": "exact table name"}},
            "required": ["table"],
        },
        func=describe_table,
    ))
    registry.register(Tool(
        name="run_select_query",
        description="Run a read-only SQL SELECT against the database and return up to 50 rows. Only SELECT is allowed.",
        parameters={
            "type": "object",
            "properties": {"sql": {"type": "string", "description": "a single SELECT statement"}},
            "required": ["sql"],
        },
        func=run_select_query,
    ))

    def log_decision(text: str) -> dict:
        """Record a business decision in a local log file. This WRITES state,
        so the UI always asks the user to confirm before it runs."""
        log_path = Path("data") / "decisions.log"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("a", encoding="utf-8") as f:
            f.write(text.strip() + "\n")
        return {"logged": True, "path": str(log_path)}

    registry.register(Tool(
        name="log_decision",
        description="Record a business decision note in a local log file. Use only when the user explicitly asks to record a decision. Requires user confirmation.",
        parameters={
            "type": "object",
            "properties": {"text": {"type": "string", "description": "the decision to record"}},
            "required": ["text"],
        },
        func=log_decision,
        writes=True,
    ))
    return registry
