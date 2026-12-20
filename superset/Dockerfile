# Superset 6.1.0 ships no PostgreSQL driver (psycopg2/psycopg absent from the image venv).
# The metadata database and Cube's SQL API both speak the Postgres protocol: psycopg2-binary, pinned.
FROM apache/superset:6.1.0
USER root
RUN uv pip install --python /app/.venv/bin/python psycopg2-binary==2.9.13
USER superset
