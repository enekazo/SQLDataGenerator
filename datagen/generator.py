"""Faker-based dummy value generator mapped to Oracle data types."""
from __future__ import annotations

import random
import string
from typing import Any, Optional

from faker import Faker

_faker = Faker()


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def generate_row(table_meta: dict, conn=None, schema_owner: str = "") -> dict:
    """
    Generate a dict of {column_name: value} for an INSERT, respecting
    column types, lengths, and foreign key references.
    """
    columns: list[dict] = table_meta["columns"]
    pk_cols: set[str] = set(table_meta.get("primary_keys", []))
    fk_map: dict[str, dict] = {
        fk["column"]: fk for fk in table_meta.get("foreign_keys", [])
    }

    row: dict[str, Any] = {}
    for col in columns:
        name = col["name"]
        value = _generate_value(col, name in pk_cols, fk_map.get(name), conn, schema_owner)
        row[name] = value
    return row


def generate_value_for_column(col: dict) -> Any:
    """Generate a single update value for a non-PK, non-FK column."""
    return _generate_value(col, is_pk=False, fk_info=None, conn=None, schema_owner="")


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _generate_value(
    col: dict,
    is_pk: bool,
    fk_info: Optional[dict],
    conn,
    schema_owner: str,
) -> Any:
    dtype = col["type"].upper()
    nullable = col.get("nullable", True)

    # Occasionally emit NULL for nullable non-PK columns
    if nullable and not is_pk and random.random() < 0.05:
        return None

    # Foreign key — sample an existing PK value from the parent table
    if fk_info and conn:
        val = _sample_fk(conn, schema_owner, fk_info["references_table"], fk_info["references_column"])
        if val is not None:
            return val

    # Dispatch by data type
    if dtype in ("VARCHAR2", "NVARCHAR2", "CHAR", "NCHAR"):
        return _varchar(col)
    if dtype == "NUMBER":
        return _number(col)
    if dtype in ("FLOAT", "BINARY_FLOAT", "BINARY_DOUBLE"):
        return round(random.uniform(0.0, 1_000_000.0), 4)
    if dtype in ("DATE",):
        return _faker.date_time_between(start_date="-5y", end_date="now")
    if dtype in ("TIMESTAMP", "TIMESTAMP WITH TIME ZONE", "TIMESTAMP WITH LOCAL TIME ZONE"):
        return _faker.date_time_between(start_date="-5y", end_date="now")
    if dtype in ("CLOB", "NCLOB"):
        return _faker.paragraph(nb_sentences=5)
    if dtype in ("BLOB", "RAW", "LONG RAW"):
        return bytes(random.getrandbits(8) for _ in range(16))
    if dtype in ("XMLTYPE",):
        return f"<root><id>{random.randint(1, 99999)}</id></root>"
    if dtype in ("INTERVAL YEAR TO MONTH",):
        return f"{random.randint(0, 10)}-{random.randint(0, 11)}"
    if dtype in ("INTERVAL DAY TO SECOND",):
        return f"{random.randint(0, 30)} {random.randint(0,23)}:{random.randint(0,59)}:{random.randint(0,59)}"

    # Fallback — return a short random string
    return "".join(random.choices(string.ascii_letters, k=8))


def _varchar(col: dict) -> str:
    max_len: int = col.get("length") or 255
    max_len = max(1, min(max_len, 4000))

    # Pick a realistic Faker value and cap to max_len
    candidates = [
        _faker.name(),
        _faker.word(),
        _faker.sentence(nb_words=4),
        _faker.email(),
        _faker.company(),
        _faker.city(),
        _faker.phone_number(),
    ]
    value = random.choice(candidates)
    return value[:max_len]


def _number(col: dict) -> Any:
    precision = col.get("precision")
    scale = col.get("scale")

    if scale and scale > 0:
        # Decimal number
        max_val = 10 ** ((precision or 10) - scale) - 1
        return round(random.uniform(0.0, float(max_val)), scale)
    else:
        # Integer
        max_val = 10 ** (precision or 9) - 1
        return random.randint(0, min(max_val, 2_147_483_647))


def _sample_fk(conn, schema_owner: str, ref_table: str, ref_col: str) -> Optional[Any]:
    """Pick a random existing value from the referenced PK column."""
    try:
        sql = f"""
            SELECT {ref_col} FROM (
                SELECT {ref_col} FROM {schema_owner}.{ref_table}
                ORDER BY DBMS_RANDOM.VALUE
            ) WHERE ROWNUM <= 1
        """
        with conn.cursor() as cur:
            cur.execute(sql)
            row = cur.fetchone()
            return row[0] if row else None
    except Exception:
        return None
