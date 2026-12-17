import pandas as pd
import streamlit as st

from catalog import generate_sql, identity, refresh, retrieve
from config import Settings
from database import discover, execute
from validation import validate_sql

st.set_page_config(page_title="PostgreSQL Text-to-SQL", layout="wide")
st.title("PostgreSQL Text-to-SQL")
st.caption("Ask questions about the configured database.")

try:
    settings = Settings.from_env()
except (ValueError, TypeError) as exc:
    st.error(str(exc))
    st.stop()

st.sidebar.write(f"Catalog: **{settings.catalog}**")
st.sidebar.write(f"Source schemas: **{', '.join(settings.schemas)}**")
st.sidebar.warning("Use a read-only PostgreSQL role. Do not enter sensitive patient information in questions.")

if st.sidebar.button("Refresh metadata catalog"):
    try:
        with st.spinner("Reading PostgreSQL metadata and embedding schema..."):
            metadata = discover(settings)
            st.sidebar.success(f"Discovered {len(metadata)} tables and views.")    
            refresh(settings, metadata)
        st.sidebar.success(f"Indexed {len(metadata)} tables and views.")
        st.session_state.pop("candidate", None)
    except Exception as exc:
        st.sidebar.error(f"Catalog refresh failed: {exc}")

question = st.text_area("Question", placeholder="For example: How many records are there?")
if st.button("Generate SQL", type="primary"):
    st.session_state.pop("candidate", None)
    if not question.strip():
        st.error("Enter a question.")
    else:
        try:
            with st.spinner("Retrieving schema and generating SQL..."):
                retrieved = retrieve(settings, question.strip())
                current = {f'{table["schema"]}.{table["name"]}': table for table in discover(settings)}
                for table in retrieved:
                    name = f'{table["schema"]}.{table["name"]}'
                    if current.get(name) != table:
                        raise ValueError(f"Metadata for {name} has changed. Refresh the catalog.")
                sql = validate_sql(generate_sql(settings, question.strip(), retrieved), retrieved)
                st.session_state["candidate"] = {
                    "sql": sql, "tables": retrieved, "identity": identity(settings), "catalog": settings.catalog
                }
        except Exception as exc:
            st.error(f"SQL generation failed: {exc}")

candidate = st.session_state.get("candidate")
if candidate and (candidate["identity"] != identity(settings) or candidate["catalog"] != settings.catalog):
    st.session_state.pop("candidate", None)
    candidate = None
    st.info("Configuration changed. Generate SQL again.")
if candidate:
    st.subheader("Generated SQL")
    st.code(candidate["sql"], language="sql")
    st.caption("Review the SQL before executing. Results are limited in the app, not in the database scan.")
    if st.button("Execute SQL"):
        try:
            if candidate["identity"] != identity(settings) or candidate["catalog"] != settings.catalog:
                raise ValueError("Configuration changed. Generate SQL again.")
            with st.spinner("Checking current metadata and querying PostgreSQL..."):
                current = {f'{table["schema"]}.{table["name"]}': table for table in discover(settings)}
                for table in candidate["tables"]:
                    name = f'{table["schema"]}.{table["name"]}'
                    if current.get(name) != table:
                        raise ValueError(f"Metadata for {name} has changed. Refresh the catalog and regenerate SQL.")
                sql = validate_sql(candidate["sql"], candidate["tables"])
                columns, rows, truncated = execute(settings, sql)
            st.dataframe(pd.DataFrame(rows, columns=columns), use_container_width=True)
            if truncated:
                st.warning(f"Showing the first {settings.max_rows} rows; additional rows were returned.")
        except Exception as exc:
            st.error(f"Query execution failed: {exc}")
