#!/bin/sh
# Profile `data`: generate the dataset, load it into raw, then build silver and gold with dbt
# (models, tests, RLS post-hooks). Run by: docker compose --profile data run --rm dbt-pipeline
set -eu
python /dbt/scripts/generate_data.py
python /dbt/scripts/load_raw.py
cd /dbt/project
dbt build --profiles-dir . --target-path /tmp/dbt-target --log-path /tmp/dbt-logs
# catalog.json for the OpenMetadata ingestion (profile governance); manifest.json and run_results.json come from the build.
dbt docs generate --no-compile --profiles-dir . --target-path /tmp/dbt-target --log-path /tmp/dbt-logs
# The Ossie export written by dbt (osi/ in, target/osi_document.json out) is kept for tests/test_demo_2_4_export_ossie.py.
mkdir -p /data/dbt-artifacts
cp /tmp/dbt-target/osi_document.json /data/dbt-artifacts/osi_document.json
cp /tmp/dbt-target/manifest.json /tmp/dbt-target/catalog.json /tmp/dbt-target/run_results.json /data/dbt-artifacts/
