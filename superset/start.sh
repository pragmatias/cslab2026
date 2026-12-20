#!/bin/sh
# Initialise the metadata database (postgres superset_meta), create the admin user, serve on :8088.
set -e
superset db upgrade
superset fab create-admin --username admin --firstname Lab --lastname Admin \
  --email admin@cslab.org --password "$SUPERSET_ADMIN_PASSWORD" || true  # already exists on a restart
superset init
exec gunicorn -b 0.0.0.0:8088 --workers 2 --timeout 180 "superset.app:create_app()"
