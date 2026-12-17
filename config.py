import os
from collections import ChainMap
from collections.abc import Mapping
from dataclasses import dataclass

from dotenv import find_dotenv
from dotenv.main import DotEnv


def required(values: Mapping[str, str], name: str) -> str:
    value = values.get(name, "").strip()
    if not value:
        raise ValueError(f"Set {name} in the environment or .env.")
    return value


def positive_int(values: Mapping[str, str], name: str, default: int) -> int:
    value = int(values.get(name, str(default)))
    if value < 1:
        raise ValueError(f"{name} must be a positive integer.")
    return value


@dataclass(frozen=True)
class Settings:
    source_dsn: str
    catalog_dsn: str
    schemas: tuple[str, ...]
    timeout: int
    catalog: str
    metadata_file: str
    endpoint: str
    api_key: str
    api_version: str
    chat_deployment: str
    embedding_deployment: str
    dimensions: int
    retrieval_tables: int
    max_rows: int

    @classmethod
    def from_env(cls) -> "Settings":
        file_values = DotEnv(find_dotenv(), override=False).dict()
        values = ChainMap(os.environ, {key: value for key, value in file_values.items() if value is not None})
        schemas = tuple(x.strip() for x in values.get("SOURCE_SCHEMAS", "healthcare,automobile").split(",") if x.strip())
        if not schemas:
            raise ValueError("SOURCE_SCHEMAS must contain at least one schema.")
        return cls(
            source_dsn=required(values, "SOURCE_DATABASE_DSN"),
            catalog_dsn=required(values, "CATALOG_DATABASE_DSN"),
            schemas=schemas,
            timeout=positive_int(values, "QUERY_TIMEOUT_SECONDS", 30),
            catalog=required(values, "CATALOG_NAME"),
            metadata_file=values.get("METADATA_FILE", "metadata.json"),
            endpoint=required(values, "AZURE_OPENAI_ENDPOINT"),
            api_key=required(values, "AZURE_OPENAI_API_KEY"),
            api_version=values.get("AZURE_OPENAI_API_VERSION", "2024-10-21"),
            chat_deployment=required(values, "AZURE_OPENAI_CHAT_DEPLOYMENT"),
            embedding_deployment=required(values, "AZURE_OPENAI_EMBEDDING_DEPLOYMENT"),
            dimensions=positive_int(values, "EMBEDDING_DIMENSIONS", 1536),
            retrieval_tables=positive_int(values, "RETRIEVAL_TABLES", 8),
            max_rows=positive_int(values, "MAX_RESULT_ROWS", 100),
        )
