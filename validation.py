import sqlglot
from sqlglot import exp
from sqlglot.errors import OptimizeError, ParseError
from sqlglot.optimizer.qualify import qualify
from sqlglot.optimizer.normalize_identifiers import normalize_identifiers
from sqlglot.optimizer.scope import Scope, traverse_scope


class ValidationError(ValueError):
    pass


def validate_sql(sql: str, tables: list[dict]) -> str:
    try:
        statements = sqlglot.parse(sql, read="postgres", error_level=sqlglot.ErrorLevel.RAISE)
    except ParseError as exc:
        raise ValidationError(f"Invalid PostgreSQL SQL: {exc}") from exc
    if len(statements) != 1 or not isinstance(statements[0], exp.Query):
        raise ValidationError("Only one SELECT query is allowed.")
    query = normalize_identifiers(statements[0], dialect="postgres")
    allowed_queries = (exp.Select, exp.Union, exp.Intersect, exp.Except)
    if any(not isinstance(node, allowed_queries) for node in query.find_all(exp.Query)):
        raise ValidationError("Unsupported query type.")
    forbidden = (exp.Into, exp.Command, exp.Insert, exp.Update, exp.Delete, exp.Create, exp.Drop,
                 exp.Alter, exp.Merge, exp.Transaction, exp.Parameter, exp.Anonymous)
    if any(isinstance(node, forbidden) for node in query.walk()):
        raise ValidationError("Query contains a forbidden operation or unsupported function.")
    if any(select.args.get("locks") for select in query.find_all(exp.Select)):
        raise ValidationError("Query locking is not allowed.")

    lookup = {(table["schema"], table["name"]): table for table in tables}
    schema: dict = {}
    for table in tables:
        schema.setdefault(table["schema"], {})[table["name"]] = {
            column["name"]: column["type"] for column in table["columns"]
        }
    physical_count = 0
    for scope in traverse_scope(query):
        for _, source in scope.selected_sources.values():
            if isinstance(source, exp.Table):
                if not isinstance(source.this, exp.Identifier) or source.catalog or not source.db:
                    raise ValidationError("Tables must be local schema-qualified names, not functions or external sources.")
                if (source.db, source.name) not in lookup:
                    raise ValidationError(f"Table {source.db}.{source.name} is not in the retrieved catalog.")
                physical_count += 1
    if not physical_count:
        raise ValidationError("The query must read at least one catalog table.")

    try:
        qualified = qualify(query.copy(), dialect="postgres", schema=schema,
                            validate_qualify_columns=True, identify=False)
        for scope in traverse_scope(qualified):
            for column in scope.columns:
                if isinstance(column.this, exp.Star):
                    continue
                source = scope.sources.get(column.table)
                if isinstance(source, exp.Table):
                    table = lookup.get((source.db, source.name))
                    if table is None or column.name not in {item["name"] for item in table["columns"]}:
                        raise ValidationError(f"Unknown column {column.sql(dialect='postgres')}.")
                elif isinstance(source, Scope):
                    if column.name not in source.expression.named_selects:
                        raise ValidationError(f"Unknown derived column {column.sql(dialect='postgres')}.")
                else:
                    raise ValidationError(f"Unresolved column {column.sql(dialect='postgres')}.")
    except OptimizeError as exc:
        raise ValidationError(f"Column validation failed: {exc}") from exc
    return sql
