from unittest.mock import MagicMock, patch

from database import execute
from test_app import SETTINGS


def test_execute_uses_read_only_transaction_timeout_and_row_cap():
    settings = SETTINGS.__class__(**{**SETTINGS.__dict__, "max_rows": 1})
    connection = MagicMock()
    cursor = MagicMock()
    cursor.description = [MagicMock(name="description")]
    cursor.description[0].name = "revenue"
    cursor.fetchmany.return_value = [(90,), (20,)]
    connection.cursor.return_value.__enter__.return_value = cursor
    with patch("database.psycopg.connect") as connect:
        connect.return_value.__enter__.return_value = connection
        columns, rows, truncated = execute(settings, "SELECT 1")
    assert connection.execute.call_args_list[0].args == ("SET TRANSACTION READ ONLY",)
    assert connection.execute.call_args_list[1].args == (
        "SELECT pg_catalog.set_config('statement_timeout', %s, true)", ("30s",)
    )
    cursor.fetchmany.assert_called_once_with(2)
    assert (columns, rows, truncated) == (["revenue"], [(90,)], True)
