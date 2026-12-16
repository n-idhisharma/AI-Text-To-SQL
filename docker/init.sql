\set ON_ERROR_STOP on
\getenv reader_password RAG_READER_PASSWORD
\getenv catalog_password RAG_CATALOG_PASSWORD

CREATE EXTENSION IF NOT EXISTS vector;
CREATE ROLE rag_reader LOGIN PASSWORD :'reader_password';
CREATE ROLE rag_catalog LOGIN PASSWORD :'catalog_password';
ALTER ROLE rag_reader SET default_transaction_read_only = on;
REVOKE ALL ON DATABASE rag_demo FROM PUBLIC;
GRANT CONNECT ON DATABASE rag_demo TO rag_reader, rag_catalog;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;

\i /seed/sample_data.sql

GRANT USAGE ON SCHEMA healthcare, automobile TO rag_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA healthcare, automobile TO rag_reader;
GRANT USAGE, CREATE ON SCHEMA public TO rag_catalog;
