# PostgreSQL Text-to-SQL with RAG

This Streamlit app discovers PostgreSQL table schemas, descriptions and foreign keys, embeds them with Azure OpenAI, stores them in PostgreSQL/pgvector, retrieves relevant metadata, and generates and validates PostgreSQL SQL. It displays the generated SQL for review before executing it with a separate read-only database role.

The included `sample_data.sql` creates two **fictional** domains, `healthcare` and `automobile`, in one PostgreSQL database. The sample contains no real patient information. Healthcare charges are not the same as payments; automobile revenue is the sum of completed sale prices.

## Architecture

```mermaid
flowchart LR
    U[User] <--> UI[Streamlit app]
    ENV[.env settings] --> UI
    META[Optional metadata overlay] --> UI

    subgraph Docker["Docker: PostgreSQL + pgvector"]
        DB[(Source tables)]
        CAT[(Schema catalog + embeddings)]
    end

    UI -->|rag_reader: discover and query| DB
    UI -->|rag_catalog: store and retrieve| CAT
    UI <-->|Schema or question embeddings| EMB[Azure OpenAI embedding model]
    UI <-->|Question + relevant schema / SQL| LLM[Azure OpenAI chat model]
```

The included Docker setup hosts source data and the catalog in the same PostgreSQL database, using separate roles. They can also be hosted in separate databases.

## Application flow

```mermaid
flowchart TD
    A[Load settings] --> B{User action}

    B -->|Refresh catalog| C[Discover tables, columns and relationships]
    C --> D[Merge optional metadata descriptions]
    D --> E[Generate schema embeddings]
    E --> F[Replace catalog entries in pgvector]

    B -->|Generate SQL| G[Embed user question]
    G --> H[Retrieve relevant schema by similarity]
    H --> I[Check schema against live database]
    I --> J[Generate SQL with chat model]
    J --> K[Validate SQL and referenced tables/columns]
    K --> L[Show SQL for user review]

    L -->|User clicks Execute SQL| M[Recheck metadata and SQL]
    M --> N[Run using read-only database role]
    N --> O[Display results]
```

Questions and schema metadata are sent to Azure OpenAI; query results remain in the app.

![alt text](image.png)


## Prerequisites

- Python 3.10–3.13; PostgreSQL with the pgvector extension installed and available.
- Azure OpenAI chat and embedding deployments and an API key. The embedding deployment must support the configured `dimensions` parameter (for example, `text-embedding-3-small` with 1536 dimensions).
- Docker Desktop for the container setup below; alternatively, use a dedicated PostgreSQL database with administrative access. The source and vector catalog can use the same database or separate ones.

## Docker setup

Install and start Docker Desktop with Linux containers. In PowerShell, from this project directory:

```powershell
Copy-Item .docker.env.example .docker.env
# Edit .docker.env and set three different strong passwords (letters and digits).
docker compose --env-file .docker.env up -d --wait
docker compose --env-file .docker.env exec postgres psql -U postgres -d rag_demo -c "SELECT extname, extversion FROM pg_extension WHERE extname = 'vector';"
```

The container listens only on `127.0.0.1:55432`, leaving an existing PostgreSQL server on port 5432 untouched. On its **first initialization**, it creates `rag_demo`, enables pgvector, loads the healthcare and automobile sample schemas, and creates `rag_reader` and `rag_catalog` roles. Data persists in a Docker volume. Initialization runs only for an empty volume: changing `.docker.env` later does not change existing database passwords, and a failed initialization must be repaired before reuse. Do not remove the volume unless you intend to delete its data.

Copy `.env.example` to `.env` and set `SOURCE_DATABASE_DSN` to `postgresql://rag_reader:<reader-password>@localhost:55432/rag_demo` and `CATALOG_DATABASE_DSN` to `postgresql://rag_catalog:<catalog-password>@localhost:55432/rag_demo`, using the corresponding passwords from `.docker.env`. URL-encode special characters in passwords if you use them. Both files contain credentials and must stay private; neither should be committed. Set the Azure OpenAI values in `.env`, then follow **Configure and run**.

Stop the container without deleting data using `docker compose --env-file .docker.env stop`; restart it with `docker compose --env-file .docker.env up -d --wait`.

## Alternative: existing PostgreSQL server

Run these commands as an administrator in `psql`; use your own secure credentials when prompted. Use a dedicated demo database, not an existing production database. PostgreSQL authentication and connection settings depend on your server.

```sql
CREATE DATABASE rag_demo;
CREATE ROLE rag_reader LOGIN PASSWORD 'replace-with-a-strong-password';
CREATE ROLE rag_catalog LOGIN PASSWORD 'replace-with-a-different-strong-password';
```

Connect `psql` to `rag_demo` as the administrator and run `\i sample_data.sql` from this project directory, or run `psql -d rag_demo -f sample_data.sql` from PowerShell. Then run the following in `rag_demo`:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT CONNECT ON DATABASE rag_demo TO rag_reader, rag_catalog;
GRANT USAGE ON SCHEMA healthcare, automobile TO rag_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA healthcare, automobile TO rag_reader;
GRANT USAGE, CREATE ON SCHEMA public TO rag_catalog;
```

Grant `rag_reader` no write, object-creation, superuser, elevated built-in roles, or privileged function permissions. Audit inherited and `PUBLIC` privileges; verify it cannot write or access unauthorized data. Keep catalog credentials separate. The source role must see the relevant metadata. For another database, grant equivalent permissions only on its approved schemas. The sample script adds rows idempotently; it does not overwrite existing rows.

## Configure and run

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
streamlit run app.py
```

If the Windows `py` launcher is unavailable and `uv` is installed, create the environment with `uv venv --python 3.12 .venv`, then install dependencies with `uv pip install --python .venv\Scripts\python.exe -r requirements.txt`. Activate it and run Streamlit as above.

Set `SOURCE_DATABASE_DSN` to the read-only role and `CATALOG_DATABASE_DSN` to the catalog role. Set the Azure OpenAI endpoint, key and deployment names in `.env`. On first use click **Refresh metadata catalog**, then ask e.g. “Which dealership generated the highest revenue?” or “How many visits did each department have?” Review the SQL and click **Execute SQL**. For the sample sales data, South Auto has the highest revenue: 90,000 USD.

`SOURCE_SCHEMAS` is a comma-separated allowlist. You may instead point the app at an existing healthcare or automobile PostgreSQL database and set its schemas. Use a distinct `CATALOG_NAME` per database/domain. Changing a source, role, schema list or embedding deployment requires a catalog refresh. Metadata is checked against the live database before generation and execution.

Settings in `.env` are re-read when Streamlit reruns (for example, when you click **Refresh metadata catalog**) and take precedence over environment variables. Settings absent from `.env` fall back to environment variables. After changing schemas, refresh the catalog.

Table and column PostgreSQL `COMMENT`s and declared foreign keys are discovered automatically. Optionally copy `metadata.example.json` to `metadata.json` to add or replace descriptions or add verified business relationships; remove entries outside the configured schemas or that do not exist. Don't include real patient information, credentials or sensitive data in descriptions.

## Security and operations

This is a demo, not a production-ready patient-data service. Add application authentication, user-specific authorization, audit logging, encryption, network restrictions, retention and healthcare compliance controls before deployment. Streamlit has no built-in access control here: anyone who can reach the app can query data accessible to its source role. Never expose it publicly.

Questions and schema metadata are sent to Azure OpenAI; schema documents and embeddings are stored in PostgreSQL. Query results are displayed in Streamlit but not sent to Azure OpenAI. Avoid sensitive values in questions and metadata. Restrict and encrypt catalog access and follow your organization's data-processing rules.

SQLGlot checks a single read-only SELECT/set query against retrieved schema-qualified tables and columns. It conservatively rejects unsupported functions and SQL constructs. Queries are also executed in a PostgreSQL read-only transaction with a statement timeout. **None of these replaces database authorization**: a role that can invoke privileged functions or access unrelated data is unsafe. The row cap limits returned results, not the work PostgreSQL performs. Schema changes can occur after validation, and stale or incomplete business definitions can lead to incorrect SQL. Human review remains essential.

Refresh replaces one named catalog transactionally after generating embeddings. Similarity search uses exact pgvector cosine distance. Increase `RETRIEVAL_TABLES` when a question needs more related tables.

## Tests

Run `python -m pytest -q`. Live PostgreSQL/pgvector and Azure OpenAI integration require your own services and credentials.
