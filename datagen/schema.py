"""Oracle schema extraction via ALL_* dictionary views."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from datagen.profile import make_connection, save_schema


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def extract_schema(profile: dict) -> dict:
    """
    Connect to Oracle, introspect ALL_TABLES / ALL_TAB_COLUMNS /
    ALL_CONSTRAINTS / ALL_CONS_COLUMNS for the target schema, and return
    a schema dict.  Also persists the result to schema.json.
    """
    schema_owner = profile["schema"].upper()
    conn = make_connection(profile)
    try:
        tables = _fetch_tables(conn, schema_owner)
        columns = _fetch_columns(conn, schema_owner)
        pks = _fetch_primary_keys(conn, schema_owner)
        fks = _fetch_foreign_keys(conn, schema_owner)
    finally:
        conn.close()

    schema_data: dict[str, Any] = {
        "extracted_at": datetime.utcnow().isoformat(),
        "owner": schema_owner,
        "tables": {},
    }

    for table_name in tables:
        schema_data["tables"][table_name] = {
            "columns": columns.get(table_name, []),
            "primary_keys": pks.get(table_name, []),
            "foreign_keys": fks.get(table_name, []),
        }

    save_schema(profile["name"], schema_data)
    return schema_data


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _fetch_tables(conn, owner: str) -> list[str]:
    sql = """
        SELECT TABLE_NAME
        FROM ALL_TABLES
        WHERE OWNER = :owner
        ORDER BY TABLE_NAME
    """
    with conn.cursor() as cur:
        cur.execute(sql, owner=owner)
        return [row[0] for row in cur.fetchall()]


def _fetch_columns(conn, owner: str) -> dict[str, list[dict]]:
    sql = """
        SELECT TABLE_NAME, COLUMN_NAME, DATA_TYPE,
               DATA_LENGTH, DATA_PRECISION, DATA_SCALE, NULLABLE, COLUMN_ID
        FROM ALL_TAB_COLUMNS
        WHERE OWNER = :owner
        ORDER BY TABLE_NAME, COLUMN_ID
    """
    result: dict[str, list[dict]] = {}
    with conn.cursor() as cur:
        cur.execute(sql, owner=owner)
        for row in cur.fetchall():
            tbl, col, dtype, dlen, prec, scale, nullable, col_id = row
            result.setdefault(tbl, []).append({
                "name": col,
                "type": dtype,
                "length": dlen,
                "precision": prec,
                "scale": scale,
                "nullable": nullable == "Y",
                "column_id": col_id,
            })
    return result


def _fetch_primary_keys(conn, owner: str) -> dict[str, list[str]]:
    sql = """
        SELECT cc.TABLE_NAME, cc.COLUMN_NAME
        FROM ALL_CONSTRAINTS c
        JOIN ALL_CONS_COLUMNS cc
          ON c.OWNER = cc.OWNER
         AND c.CONSTRAINT_NAME = cc.CONSTRAINT_NAME
        WHERE c.OWNER = :owner
          AND c.CONSTRAINT_TYPE = 'P'
        ORDER BY cc.TABLE_NAME, cc.POSITION
    """
    result: dict[str, list[str]] = {}
    with conn.cursor() as cur:
        cur.execute(sql, owner=owner)
        for table_name, col_name in cur.fetchall():
            result.setdefault(table_name, []).append(col_name)
    return result


def _fetch_foreign_keys(conn, owner: str) -> dict[str, list[dict]]:
    sql = """
        SELECT cc.TABLE_NAME, cc.COLUMN_NAME,
               rc.TABLE_NAME AS REF_TABLE, rcc.COLUMN_NAME AS REF_COLUMN
        FROM ALL_CONSTRAINTS c
        JOIN ALL_CONS_COLUMNS cc
          ON c.OWNER = cc.OWNER AND c.CONSTRAINT_NAME = cc.CONSTRAINT_NAME
        JOIN ALL_CONSTRAINTS rc
          ON c.R_OWNER = rc.OWNER AND c.R_CONSTRAINT_NAME = rc.CONSTRAINT_NAME
        JOIN ALL_CONS_COLUMNS rcc
          ON rc.OWNER = rcc.OWNER
         AND rc.CONSTRAINT_NAME = rcc.CONSTRAINT_NAME
         AND cc.POSITION = rcc.POSITION
        WHERE c.OWNER = :owner
          AND c.CONSTRAINT_TYPE = 'R'
        ORDER BY cc.TABLE_NAME, cc.COLUMN_NAME
    """
    result: dict[str, list[dict]] = {}
    with conn.cursor() as cur:
        cur.execute(sql, owner=owner)
        for tbl, col, ref_tbl, ref_col in cur.fetchall():
            result.setdefault(tbl, []).append({
                "column": col,
                "references_table": ref_tbl,
                "references_column": ref_col,
            })
    return result
