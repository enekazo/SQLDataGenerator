"""Rate-limited DML worker — runs as a background loop."""
from __future__ import annotations

import logging
import random
import time
from typing import Any

from datagen.dependency import get_safe_table_for_operation, has_child_records
from datagen.generator import generate_row, generate_value_for_column, _sample_fk
from datagen.profile import make_connection, load_schema

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Public entry point (called by service.py in the forked process)
# ---------------------------------------------------------------------------

def run_worker(profile: dict) -> None:
    """
    Infinite loop that generates DML at the configured rate.
    Exits cleanly on KeyboardInterrupt or SIGTERM.
    """
    changes_per_minute: int = profile.get("changes_per_minute", 60)
    weights: dict = profile.get("dml_weights", {"insert": 0.5, "update": 0.3, "delete": 0.2})
    sleep_seconds: float = 60.0 / max(changes_per_minute, 1)

    schema_owner = profile["schema"].upper()
    schema_data = load_schema(profile["name"])
    if not schema_data:
        raise RuntimeError(
            f"No schema found for profile '{profile['name']}'. "
            "Run: datagen schema extract"
        )

    tables = list(schema_data["tables"].keys())
    if not tables:
        raise RuntimeError("Schema contains no tables.")

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s  %(levelname)s  %(message)s",
    )
    logger.info(
        "Worker started: profile=%s, rate=%d/min, sleep=%.2fs",
        profile["name"], changes_per_minute, sleep_seconds,
    )

    conn = make_connection(profile)
    try:
        failed_attempts = 0
        max_retries = 3
        
        while True:
            operation = _pick_operation(weights)
            table_name = get_safe_table_for_operation(
                schema_data,
                operation,
                attempted_tables=set(),
                conn=conn,
                schema_owner=schema_owner,
            )
            if not table_name:
                table_name = random.choice(tables)
            
            table_meta = schema_data["tables"][table_name]

            try:
                _execute_dml(conn, schema_owner, table_name, table_meta, operation, schema_data)
                conn.commit()
                logger.info("%-6s %s.%s", operation.upper(), schema_owner, table_name)
                failed_attempts = 0
            except Exception as exc:
                conn.rollback()
                error_msg = str(exc)
                
                # Check if it's an FK constraint violation
                is_fk_error = "ORA-02291" in error_msg or "ORA-02292" in error_msg or "ORA-02290" in error_msg
                
                logger.warning("DML failed (%s %s): %s", operation, table_name, exc)
                
                # If we hit FK errors repeatedly, skip this table/operation combo
                if is_fk_error:
                    failed_attempts += 1
                    if failed_attempts > max_retries:
                        failed_attempts = 0
                
                # Reconnect if the connection was lost
                conn = _ensure_connection(conn, profile)

            time.sleep(sleep_seconds)
    except (KeyboardInterrupt, SystemExit):
        logger.info("Worker stopping.")
    finally:
        try:
            conn.close()
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _pick_operation(weights: dict) -> str:
    ops = list(weights.keys())
    probs = [weights[o] for o in ops]
    return random.choices(ops, weights=probs, k=1)[0]


def _execute_dml(conn, schema_owner: str, table_name: str, table_meta: dict, operation: str, schema_data: dict = None) -> None:
    full_table = f"{schema_owner}.{table_name}"
    pk_cols: list[str] = table_meta.get("primary_keys", [])

    if operation == "insert":
        row = generate_row(table_meta, conn, schema_owner)
        _do_insert(conn, full_table, row)

    elif operation == "update":
        pk_values = _fetch_random_pk(conn, full_table, pk_cols)
        if not pk_values:
            return  # table is empty
        update_cols = [
            c for c in table_meta["columns"]
            if c["name"] not in pk_cols
        ]
        if not update_cols:
            return
        col = random.choice(update_cols)
        fk_map: dict[str, dict] = {
            fk["column"]: fk for fk in table_meta.get("foreign_keys", [])
        }
        fk_info = fk_map.get(col["name"])

        # For FK columns, sample an existing parent value to preserve referential integrity.
        if fk_info:
            value = _sample_fk(
                conn,
                schema_owner,
                fk_info["references_table"],
                fk_info["references_column"],
            )
            if value is None:
                return
        else:
            value = generate_value_for_column(col)
        _do_update(conn, full_table, col["name"], value, pk_cols, pk_values)

    elif operation == "delete":
        # Check if this table has child records via FK
        if schema_data and has_child_records(conn, schema_owner, table_name, schema_data):
            raise RuntimeError(f"Cannot delete from {table_name}: has dependent child records")
        
        pk_values = _fetch_random_pk(conn, full_table, pk_cols)
        if not pk_values:
            return
        _do_delete(conn, full_table, pk_cols, pk_values)


def _do_insert(conn, full_table: str, row: dict) -> None:
    cols = list(row.keys())
    placeholders = [f":{i+1}" for i in range(len(cols))]
    sql = f"INSERT INTO {full_table} ({', '.join(cols)}) VALUES ({', '.join(placeholders)})"
    values = [row[c] for c in cols]
    with conn.cursor() as cur:
        cur.execute(sql, values)


def _do_update(conn, full_table: str, col_name: str, value: Any, pk_cols: list[str], pk_values: dict) -> None:
    set_clause = f"{col_name} = :1"
    where_clause = " AND ".join(f"{c} = :{i+2}" for i, c in enumerate(pk_cols))
    sql = f"UPDATE {full_table} SET {set_clause} WHERE {where_clause}"
    params = [value] + [pk_values[c] for c in pk_cols]
    with conn.cursor() as cur:
        cur.execute(sql, params)


def _do_delete(conn, full_table: str, pk_cols: list[str], pk_values: dict) -> None:
    where_clause = " AND ".join(f"{c} = :{i+1}" for i, c in enumerate(pk_cols))
    sql = f"DELETE FROM {full_table} WHERE {where_clause}"
    params = [pk_values[c] for c in pk_cols]
    with conn.cursor() as cur:
        cur.execute(sql, params)


def _fetch_random_pk(conn, full_table: str, pk_cols: list[str]) -> dict | None:
    if not pk_cols:
        return None
    cols_expr = ", ".join(pk_cols)
    sql = f"""
        SELECT {cols_expr} FROM (
            SELECT {cols_expr} FROM {full_table}
            ORDER BY DBMS_RANDOM.VALUE
        ) WHERE ROWNUM <= 1
    """
    with conn.cursor() as cur:
        cur.execute(sql)
        row = cur.fetchone()
        if not row:
            return None
        return dict(zip(pk_cols, row))


def _ensure_connection(conn, profile: dict):
    try:
        conn.ping()
        return conn
    except Exception:
        try:
            conn.close()
        except Exception:
            pass
        return make_connection(profile)
