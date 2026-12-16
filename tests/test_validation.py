import pytest

from validation import ValidationError, validate_sql


TABLES = [
    {"schema": "automobile", "name": "sales", "columns": [
        {"name": "dealership_id", "type": "integer"}, {"name": "sale_price", "type": "numeric"}
    ]},
    {"schema": "automobile", "name": "dealerships", "columns": [
        {"name": "dealership_id", "type": "integer"}, {"name": "dealership_name", "type": "text"}
    ]},
]


def test_aggregate_join_and_cte():
    sql = """WITH totals AS (
        SELECT dealership_id, SUM(sale_price) AS total FROM automobile.sales GROUP BY dealership_id
    )
    SELECT d.dealership_name, t.total FROM automobile.dealerships AS d
    JOIN totals AS t ON d.dealership_id = t.dealership_id ORDER BY t.total DESC LIMIT 1"""
    assert validate_sql(sql, TABLES) == sql


@pytest.mark.parametrize("sql", [
    "DELETE FROM automobile.sales",
    "SELECT * FROM automobile.sales; DELETE FROM automobile.sales",
    "SELECT * INTO automobile.copy FROM automobile.sales",
    "SELECT * FROM otherdb.automobile.sales",
    "SELECT * FROM automobile.unknown",
    "SELECT s.unknown FROM automobile.sales AS s",
    "SELECT unknown FROM automobile.sales",
    "SELECT d.sale_price FROM automobile.dealerships AS d",
    "SELECT * FROM pg_read_file('/etc/passwd')",
    "SELECT pg_sleep(10) FROM automobile.sales",
    "SELECT 1",
    "WITH x AS (DELETE FROM automobile.sales RETURNING *) SELECT * FROM x",
    "SELECT * FROM automobile.sales FOR UPDATE",
])
def test_reject_unsafe_or_invalid_sql(sql):
    with pytest.raises(ValidationError):
        validate_sql(sql, TABLES)


def test_reject_unknown_cte_output():
    sql = "WITH s AS (SELECT sale_price FROM automobile.sales) SELECT s.missing FROM s"
    with pytest.raises(ValidationError):
        validate_sql(sql, TABLES)


def test_reject_ambiguous_column():
    tables = TABLES + [{"schema": "automobile", "name": "other", "columns": [{"name": "sale_price", "type": "integer"}]}]
    with pytest.raises(ValidationError):
        validate_sql("SELECT sale_price FROM automobile.sales s JOIN automobile.other o ON s.sale_price = o.sale_price", tables)
