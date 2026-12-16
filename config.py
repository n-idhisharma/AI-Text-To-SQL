import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


def required(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise ValueError(f"Set {name} in the environment or .env.")
    return value


def positive_int(name: str, default: int) -> int:
    value = int(os.getenv(name, str(default)))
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
        schemas = tuple(x.strip() for x in os.getenv("SOURCE_SCHEMAS", "healthcare,automobile").split(",") if x.strip())
        if not schemas:
            raise ValueError("SOURCE_SCHEMAS must contain at least one schema.")
        return cls(
            source_dsn=required("SOURCE_DATABASE_DSN"),
            catalog_dsn=required("CATALOG_DATABASE_DSN"),
            schemas=schemas,
            timeout=positive_int("QUERY_TIMEOUT_SECONDS", 30),
            catalog=required("CATALOG_NAME"),
            metadata_file=os.getenv("METADATA_FILE", "metadata.json"),
            endpoint=required("AZURE_OPENAI_ENDPOINT"),
            api_key=required("AZURE_OPENAI_API_KEY"),
            api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2024-10-21"),
            chat_deployment=required("AZURE_OPENAI_CHAT_DEPLOYMENT"),
            embedding_deployment=required("AZURE_OPENAI_EMBEDDING_DEPLOYMENT"),
            dimensions=positive_int("EMBEDDING_DIMENSIONS", 1536),
            retrieval_tables=positive_int("RETRIEVAL_TABLES", 8),
            max_rows=positive_int("MAX_RESULT_ROWS", 100),
        )
