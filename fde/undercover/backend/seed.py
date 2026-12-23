"""Rebuild the database from the business data: uv run -m backend.seed."""

import json
from contextlib import closing
from pathlib import Path
from typing import Any

from backend.db import SCHEMA, connect

DATA = Path(__file__).parent.parent / "data"


def load(name: str) -> Any:
    """Read one of the JSON files in data/."""
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))


def seed() -> int:
    """Rebuild every table and return the number of claims."""
    claims = load("claims")
    with closing(connect()) as connection, connection:
        connection.executescript(SCHEMA)
        connection.executemany(
            "INSERT INTO policies VALUES (?, ?)",
            [(row["policy_id"], json.dumps(row)) for row in load("policies")],
        )
        connection.executemany(
            "INSERT INTO customers VALUES (?, ?)",
            [(row["customer_id"], json.dumps(row)) for row in load("customers")],
        )
        connection.executemany(
            "INSERT INTO handlers VALUES (?, ?)",
            [(row["handler_id"], json.dumps(row)) for row in load("handlers")],
        )
        connection.executemany(
            "INSERT INTO claims (claim_id, policy_id, customer_id, record)"
            " VALUES (?, ?, ?, ?)",
            [
                (row["claim_id"], row["policy_id"], row["customer_id"], json.dumps(row))
                for row in claims
            ],
        )
    return len(claims)


def seed_if_empty() -> None:
    """Seed a database that has no tables yet, or the pilot's tables only."""
    with closing(connect()) as connection:
        seeded = connection.execute(
            "SELECT 1 FROM sqlite_master WHERE name = 'runs'"
        ).fetchone()
    if not seeded:
        seed()


if __name__ == "__main__":
    print(f"Loaded {seed()} claims, all waiting.")
