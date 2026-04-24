"""Build and manage table dependency graphs based on foreign keys."""
from __future__ import annotations

from typing import Any, Optional


def build_dependency_graph(schema_data: dict) -> dict[str, set[str]]:
    """
    Build a map of table_name -> set of tables it depends on (via FK).
    
    For example, if EMPLOYEES has an FK to DEPARTMENTS, then:
    dependencies["EMPLOYEES"] = {"DEPARTMENTS"}
    
    This means DEPARTMENTS must exist before EMPLOYEES, and EMPLOYEES
    must be deleted before DEPARTMENTS.
    """
    dependencies: dict[str, set[str]] = {}
    
    for table_name, table_meta in schema_data["tables"].items():
        dependencies[table_name] = set()
        
        for fk in table_meta.get("foreign_keys", []):
            parent_table = fk.get("references_table")
            if parent_table:
                dependencies[table_name].add(parent_table)
    
    return dependencies


def get_topological_order(
    schema_data: dict,
    operation: str = "insert"
) -> list[str]:
    """
    Return tables in topological order for the given operation.
    
    For INSERT: parents first (e.g., DEPARTMENTS before EMPLOYEES)
    For DELETE: children first (e.g., EMPLOYEES before DEPARTMENTS)
    """
    dependencies = build_dependency_graph(schema_data)
    
    # Kahn's algorithm for topological sort
    in_degree = {t: len(deps) for t, deps in dependencies.items()}
    queue = [t for t in in_degree if in_degree[t] == 0]
    result = []
    
    while queue:
        table = queue.pop(0)
        result.append(table)
        
        # Find all tables that depend on this one
        for other, deps in dependencies.items():
            if table in deps:
                in_degree[other] -= 1
                if in_degree[other] == 0:
                    queue.append(other)
    
    if operation == "delete":
        result.reverse()
    
    return result


def get_safe_table_for_operation(
    schema_data: dict,
    operation: str,
    attempted_tables: Optional[set[str]] = None,
    conn=None,
    schema_owner: str = "",
) -> Optional[str]:
    """
    Return a table name that is safe for the given operation,
    respecting foreign key dependencies.
    
    For INSERT: prefer tables with few/no dependencies
    For DELETE: prefer leaf tables (no tables depend on them)
    """
    import random
    
    if attempted_tables is None:
        attempted_tables = set()
    
    dependencies = build_dependency_graph(schema_data)
    
    if operation == "insert":
        candidates = [t for t in dependencies if t not in attempted_tables]
        if not candidates:
            return None

        # Prefer tables whose FK parent tables already have rows.
        ready_tables = [
            table for table in candidates
            if _dependencies_satisfied_for_insert(conn, schema_owner, dependencies, table)
        ]
        if ready_tables:
            return random.choice(ready_tables)

        # Fallback: roots first when no table is ready yet.
        root_tables = [t for t in candidates if not dependencies[t]]
        if root_tables:
            return random.choice(root_tables)

        return random.choice(candidates)
    
    elif operation == "delete":
        # Find leaf tables (no other table depends on them)
        leaf_tables = []
        for table in schema_data["tables"]:
            # Check if any other table depends on this one
            depends_on_this = False
            for other, deps in dependencies.items():
                if other != table and table in deps:
                    depends_on_this = True
                    break
            if not depends_on_this:
                leaf_tables.append(table)
        
        if leaf_tables:
            candidates = [t for t in leaf_tables if t not in attempted_tables]
            return random.choice(candidates) if candidates else None
        
        # Fallback: any table not yet attempted
        candidates = [t for t in schema_data["tables"] if t not in attempted_tables]
        return random.choice(candidates) if candidates else None
    
    return None


def has_child_records(
    conn,
    schema_owner: str,
    table_name: str,
    schema_data: dict,
) -> bool:
    """
    Check if any other table has foreign key references to this table.
    """
    dependencies = build_dependency_graph(schema_data)
    
    # Find tables that depend on this one
    for other_table, deps in dependencies.items():
        if table_name in deps:
            # This table has a child; check if any rows exist
            try:
                sql = f"SELECT 1 FROM {schema_owner}.{other_table} WHERE ROWNUM <= 1"
                with conn.cursor() as cur:
                    cur.execute(sql)
                    if cur.fetchone():
                        return True
            except Exception:
                pass
    
    return False


def _dependencies_satisfied_for_insert(conn, schema_owner: str, dependencies: dict[str, set[str]], table_name: str) -> bool:
    deps = dependencies.get(table_name, set())
    if not deps:
        return True
    if conn is None or not schema_owner:
        return False

    for parent_table in deps:
        if not _table_has_rows(conn, schema_owner, parent_table):
            return False
    return True


def _table_has_rows(conn, schema_owner: str, table_name: str) -> bool:
    try:
        sql = f"SELECT 1 FROM {schema_owner}.{table_name} WHERE ROWNUM <= 1"
        with conn.cursor() as cur:
            cur.execute(sql)
            return cur.fetchone() is not None
    except Exception:
        return False
