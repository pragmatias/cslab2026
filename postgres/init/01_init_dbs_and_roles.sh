#!/bin/sh
# First start of the postgres container only (docker-entrypoint-initdb.d).
# Three databases: warehouse (raw, silver, gold), superset_meta, metabase_meta.
# Every login role is NOSUPERUSER NOBYPASSRLS: row-level security applies to all of them.
# Passwords come from .env (lab only, never for production).
set -eu
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres <<SQL
-- region: roles
CREATE ROLE dbt_owner       LOGIN NOSUPERUSER NOBYPASSRLS PASSWORD '${DBT_PASSWORD}';
CREATE ROLE role_global     LOGIN NOSUPERUSER NOBYPASSRLS PASSWORD '${PG_GLOBAL_PASSWORD}';
CREATE ROLE role_manager_fr LOGIN NOSUPERUSER NOBYPASSRLS PASSWORD '${PG_MANAGER_FR_PASSWORD}';
CREATE ROLE cube_reader     LOGIN NOSUPERUSER NOBYPASSRLS PASSWORD '${CUBE_DB_PASSWORD}';
-- endregion: roles
CREATE ROLE superset_app    LOGIN NOSUPERUSER PASSWORD '${SUPERSET_DB_PASSWORD}';
CREATE ROLE metabase_app    LOGIN NOSUPERUSER PASSWORD '${METABASE_DB_PASSWORD}';
-- Bench role (revision 4 of bench/PROTOCOL.md): reads the silver schema only, never gold or raw.
-- Same lab password as role_global, so .env needs no new entry.
CREATE ROLE role_bench_silver LOGIN NOSUPERUSER NOBYPASSRLS PASSWORD '${PG_GLOBAL_PASSWORD}';
CREATE DATABASE warehouse     OWNER dbt_owner;
CREATE DATABASE superset_meta OWNER superset_app;
CREATE DATABASE metabase_meta OWNER metabase_app;
REVOKE ALL ON DATABASE warehouse FROM PUBLIC;
GRANT CONNECT ON DATABASE warehouse TO role_global, role_manager_fr, cube_reader, role_bench_silver;
SQL
