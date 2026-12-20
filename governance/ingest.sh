#!/bin/sh
# Runs inside the OpenMetadata ingestion image (no Airflow): log in as the lab admin, then run the
# workflows in order, recording the exit code of each in output/demo_3_3_ingestion_runs.json.
# Usage: docker compose --profile governance-run run --rm om-ingest
set -u
JWT=$(python - <<'PY'
import base64, json, urllib.request
body = json.dumps({"email": "admin@cslab.org", "password": base64.b64encode(b"admin").decode()}).encode()
req = urllib.request.Request("http://localhost:8585/api/v1/users/login", body, {"Content-Type": "application/json"})
print(json.load(urllib.request.urlopen(req))["accessToken"])
PY
)
OUT=/lab/output
{
  printf '{'
  first=1
  for wf in postgres dbt; do
    sed "s#__JWT__#$JWT#; s#__PGPASS__#$PG_GLOBAL_PASSWORD#" "/lab/governance/workflows/$wf.yaml" > "/tmp/$wf.yaml"
    metadata ingest -c "/tmp/$wf.yaml" > "$OUT/demo_3_3_ingest_$wf.log" 2>&1
    code=$?
    [ $first = 1 ] || printf ','
    first=0
    printf '"%s": %s' "$wf" "$code"
  done
  printf '}\n'
} > "$OUT/demo_3_3_ingestion_runs.json"
cat "$OUT/demo_3_3_ingestion_runs.json"
