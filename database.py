import json
from collections import defaultdict
from pathlib import Path

import psycopg

from config import Settings


def discover(settings: Settings) -> list[dict]:
    with psycopg.connect(settings.source_dsn) as connection:
        rows = connection.execute(
            """SELECT n.nspname, c.relname, a.attname,
                      pg_catalog.format_type(a.atttypid, a.atttypmod),
                      NOT a.attnotnull, pg_catalog.obj_description(c.oid, 'pg_class'),
                      pg_catalog.col_description(c.oid, a.attnum)
               FROM pg_catalog.pg_class c
               JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
               JOIN pg_catalog.pg_attribute a ON a.attrelid = c.oid
               WHERE n.nspname = ANY(%s) AND c.relkind IN ('r', 'p', 'v', 'm')
                 AND a.attnum > 0 AND NOT a.attisdropped
                 AND pg_catalog.has_column_privilege(c.oid, a.attnum, 'SELECT')
               ORDER BY n.nspname, c.relname, a.attnum""",
            (list(settings.schemas),),
        ).fetchall()
        foreign_keys = connection.execute(
            """SELECT n1.nspname, c1.relname, n2.nspname, c2.relname,
                      pg_catalog.pg_get_constraintdef(k.oid)
               FROM pg_catalog.pg_constraint k
               JOIN pg_catalog.pg_class c1 ON c1.oid = k.conrelid
               JOIN pg_catalog.pg_namespace n1 ON n1.oid = c1.relnamespace
               JOIN pg_catalog.pg_class c2 ON c2.oid = k.confrelid
               JOIN pg_catalog.pg_namespace n2 ON n2.oid = c2.relnamespace
               WHERE k.contype = 'f' AND n1.nspname = ANY(%s) AND n2.nspname = ANY(%s)""",
            (list(settings.schemas), list(settings.schemas)),
        ).fetchall()

    tables: dict[str, dict] = {}
    for schema, table, column, data_type, nullable, table_description, description in rows:
        name = f"{schema}.{table}"
        if name not in tables:
            tables[name] = {"schema": schema, "name": table, "description": table_description or "",
                            "columns": [], "relationships": []}
        tables[name]["columns"].append({"name": column, "type": data_type, "nullable": nullable,
                                         "description": description or ""})
    if not tables:
        raise ValueError("No accessible columns found in the configured PostgreSQL schemas.")
    relationships: dict[str, list[str]] = defaultdict(list)
    for s1, t1, s2, t2, definition in foreign_keys:
        left, right = f"{s1}.{t1}", f"{s2}.{t2}"
        if left in tables and right in tables:
            text = f"{left} -> {right}: {definition}"
            for name in {left, right}:
                relationships[name].append(text)
    for name, table in tables.items():
        table["relationships"] = sorted(relationships[name])

    path = Path(settings.metadata_file)
    if path.exists():
        overlay = json.loads(path.read_text(encoding="utf-8"))
        for name, descriptions in overlay.get("tables", {}).items():
            if name not in tables:
                raise ValueError(f"Metadata references unknown table {name}.")
            tables[name]["description"] = descriptions.get("description", tables[name]["description"])
            columns = {column["name"]: column for column in tables[name]["columns"]}
            for column_name, description in descriptions.get("columns", {}).items():
                if column_name not in columns:
                    raise ValueError(f"Metadata references unknown column {name}.{column_name}.")
                columns[column_name]["description"] = description
        for relationship in overlay.get("relationships", []):
            endpoints = []
            for key in ("from", "to"):
                parts = relationship[key].split(".")
                if len(parts) != 3 or ".".join(parts[:2]) not in tables:
                    raise ValueError(f"Invalid relationship endpoint: {relationship[key]}")
                table = tables[".".join(parts[:2])]
                if parts[2] not in {column["name"] for column in table["columns"]}:
                    raise ValueError(f"Invalid relationship endpoint: {relationship[key]}")
                endpoints.append(".".join(parts[:2]))
            text = f'{relationship["from"]} -> {relationship["to"]}: {relationship.get("description", "")}'
            for endpoint in sorted(set(endpoints)):
                tables[endpoint]["relationships"].append(text)
    return list(tables.values())


def execute(settings: Settings, sql: str) -> tuple[list[str], list[tuple], bool]:
    with psycopg.connect(settings.source_dsn) as connection:
        connection.execute("SET TRANSACTION READ ONLY")
        connection.execute("SELECT pg_catalog.set_config('statement_timeout', %s, true)", (f"{settings.timeout}s",))
        with connection.cursor() as cursor:
            cursor.execute(sql)
            if not cursor.description:
                raise ValueError("The query did not return a result set.")
            columns = [column.name for column in cursor.description]
            rows = cursor.fetchmany(settings.max_rows + 1)
            return columns, rows[:settings.max_rows], len(rows) > settings.max_rows
