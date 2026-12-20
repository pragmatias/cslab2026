#!/bin/sh
# The one validation command of the cslab lab, run from its root.
#   ./validate.sh            every claim (default, same as ./validate.sh all)
#   ./validate.sh 2          the demos of one part (1 to 4)
#   ./validate.sh 1.3        one demo (1.1 to 4.5)
#   ./validate.sh --list     the demos and the tests each one runs
#   add --keep after the target to leave the services up at the end and open the tools by hand.
# From scratch every time: the Postgres volume is dropped, the dataset regenerated, gold rebuilt.
# A part or a demo starts only the services its tests need.
# Exit code 0 only if every selected test passes, i.e. every selected claim is in its expected state.
set -eu
cd "$(dirname "$0")"
P="--profile data --profile semantic --profile semantic-preagg --profile bi-superset --profile bi-metabase --profile bi-streamlit --profile mcp-postgres --profile mcp-cube --profile mcp-contracts --profile governance --profile governance-run"
GOV="tests/test_demo_3_3_ingestion_dbt.py tests/test_demo_3_3_metric_entity.py tests/test_demo_3_4_ontology.py tests/test_demo_3_5_sparql_dependencies.py tests/test_demo_3_5_contract_gap.py"

# Tests of each demo: every demo has its own, named tests/test_demo_<n>_*.py.
demo_tests() {
  case "$1" in
    1.1) echo "tests/test_demo_1_1_divergence.py::test_every_naive_query_drifts" ;;
    1.2) echo "tests/test_demo_1_2_rule_once.py" ;;
    1.3) echo "tests/test_demo_1_3_average_of_averages.py::test_runs tests/test_demo_1_3_ratio_cube.py" ;;
    1.4) echo "tests/test_demo_1_4_share_of_total.py" ;;
    1.5) echo "tests/test_demo_1_5_bi_sql_api.py" ;;
    1.6) echo "tests/test_demo_1_6_concordance.py" ;;
    2.1) echo "tests/test_demo_2_1_cube_model.py" ;;
    2.2) echo "tests/test_demo_2_2_fan_out.py" ;;
    2.3) echo "tests/test_demo_2_3_pre_aggregation.py tests/test_demo_2_3_latency.py" ;;
    2.4) echo "tests/test_demo_2_4_export_ossie.py" ;;
    3.1) echo "tests/test_demo_3_1_rls_postgres.py tests/test_demo_3_1_access_policy.py tests/test_demo_3_1_dbhub_readonly.py tests/test_demo_3_1_streamlit_profiles.py" ;;
    3.2) echo "tests/test_demo_3_2_propagation.py" ;;
    3.3) echo "tests/test_demo_3_3_ingestion_dbt.py tests/test_demo_3_3_metric_entity.py" ;;
    3.4) echo "tests/test_demo_3_4_ontology.py" ;;
    3.5) echo "tests/test_demo_3_5_sparql_dependencies.py tests/test_demo_3_5_contract_gap.py" ;;
    4.1) echo "tests/test_demo_4_1_protocol.py" ;;
    4.2) echo "tests/test_demo_4_2_mcp_server.py" ;;
    4.3) echo "tests/test_demo_4_3_mcp_cube.py" ;;
    4.4) echo "tests/test_demo_4_4_bench.py" ;;
    4.5) echo "tests/test_demo_4_5_contracts.py" ;;
    *) return 1 ;;
  esac
}

part_demos() {
  case "$1" in
    1) echo "1.1 1.2 1.3 1.4 1.5 1.6" ;;
    2) echo "2.1 2.2 2.3 2.4" ;;
    3) echo "3.1 3.2 3.3 3.4 3.5" ;;
    4) echo "4.1 4.2 4.3 4.4 4.5" ;;
  esac
}

# Tests a part runs on top of its demos (part 1: the shape of the dataset, section "Le jeu de données").
part_extra() {
  case "$1" in
    1) echo "tests/test_part_1_dataset.py" ;;
    *) echo "" ;;
  esac
}

# Services a test needs besides postgres.
services_for() {
  case "$1" in
    *test_demo_1_5_bi_sql_api*|*test_demo_1_6_concordance*|*test_demo_3_2_propagation*) echo "cube superset metabase streamlit" ;;
    *test_demo_2_3_latency*|*test_demo_2_3_pre_aggregation*) echo "cube cubestore cube-preagg cube-rollup-only" ;;
    *test_demo_1_2_rule_once*|*test_demo_2_1_cube_model*|*test_demo_1_3_ratio_cube*|*test_demo_2_2_fan_out*|*test_demo_1_4_share_of_total*|*test_demo_3_1_access_policy*|*test_demo_3_1_streamlit_profiles*) echo "cube" ;;
    *test_demo_3_1_dbhub_readonly*) echo "dbhub" ;;
    *test_demo_4_2_mcp_server*|*test_demo_4_3_mcp_cube*) echo "cube mcp-cube" ;;
    *test_demo_4_5_contracts*) echo "mcp-contracts" ;;
    *test_demo_3_3_ingestion_dbt*|*test_demo_3_3_metric_entity*|*test_demo_3_5_sparql_dependencies*|*test_demo_3_5_contract_gap*) echo "cube" ;;
    *) echo "" ;;
  esac
}

# Words in first-seen order, without duplicates.
uniq_words() { printf '%s\n' "$@" | awk 'NF && !seen[$0]++' | tr '\n' ' '; }
is_gov() { case " $GOV " in *" ${1%%::*} "*) return 0 ;; esac; return 1; }

list() {
  for part in 1 2 3 4; do
    for d in $(part_demos "$part"); do echo "$d    $(demo_tests "$d")"; done
    extra="$(part_extra "$part")"
    [ -z "$extra" ] || echo "$part      (part $part only) $extra"
  done
}

usage() { echo "usage: ./validate.sh [all | 1-4 | 1.1-4.5 | --list] [--keep]" >&2; exit 2; }

TARGET="${1:-all}"
KEEP=""
case "${2:-}" in
  "") ;;
  --keep) KEEP=1 ;;
  *) usage ;;
esac
[ $# -le 2 ] || usage
if [ "$TARGET" = "--keep" ]; then TARGET=all; KEEP=1; fi

case "$TARGET" in
  --list) list; exit 0 ;;
  -h|--help) usage ;;
  all) ;;
  [1-4]) SEL="$(part_extra "$TARGET")"
         for d in $(part_demos "$TARGET"); do SEL="$SEL $(demo_tests "$d")"; done ;;
  [1-4].[1-9]) SEL="$(demo_tests "$TARGET")" || usage ;;
  *) usage ;;
esac

if [ "$TARGET" = all ]; then
  SERVICES="cube cubestore cube-preagg cube-rollup-only superset metabase streamlit dbhub mcp-cube mcp-contracts"
  STOP="superset metabase streamlit dbhub mcp-cube mcp-contracts cube-preagg cube-rollup-only cubestore"
  NONGOV="tests"
  for f in $GOV; do NONGOV="$NONGOV --ignore=$f"; done
  GOVSEL="$GOV"
else
  NONGOV=""; GOVSEL=""; SERVICES=""
  for t in $(uniq_words $SEL); do
    if is_gov "$t"; then GOVSEL="$GOVSEL $t"; else NONGOV="$NONGOV $t"; fi
    SERVICES="$SERVICES $(services_for "$t")"
  done
  SERVICES="$(uniq_words $SERVICES)"
  # Before governance, everything but Cube stops (C63 asks Cube).
  STOP="$(printf '%s\n' $SERVICES | awk 'NF && $0 != "cube"' | tr '\n' ' ')"
  echo "== target $TARGET: postgres $SERVICES"
  echo "   tests: $NONGOV $GOVSEL"
fi

sh ./init_dirs.sh

echo "== reset"
docker compose $P down -v --remove-orphans
docker compose $P build

echo "== data: generate, load raw, dbt build"
docker compose up -d --wait postgres
docker compose --profile data run --rm dbt-pipeline

if [ -n "${SERVICES## }" ]; then
  echo "== services: ${SERVICES# }"
  docker compose $P up -d --wait $SERVICES
  case " $SERVICES " in
    *" metabase "*) docker compose --profile semantic run --rm -T tests python /lab/metabase/init_metabase.py ;;
  esac
fi

status=0
if [ -n "${NONGOV## }" ]; then
  echo "== tests (outside governance)"
  docker compose $P run --rm -T tests python -m pytest -p no:cacheprovider -v $NONGOV || status=$?
fi

if [ -n "${GOVSEL## }" ]; then
  echo "== governance: OpenMetadata needs about 6 GiB, so the BI services stop first (Cube stays for demo 3.5)"
  [ -z "${STOP## }" ] || docker compose $P stop $STOP
  docker compose $P up -d --wait om-server oxigraph
  docker compose $P run --rm om-ingest
  docker compose $P run --rm --no-deps --entrypoint python om-ingest /lab/governance/sync_to_oxigraph.py
  docker compose $P run --rm -T tests python -m pytest -p no:cacheprovider -v $GOVSEL || status=$?
fi

if [ -n "$KEEP" ]; then
  echo "== services left up (--keep); stop them with: docker compose $P down"
else
  echo "== down"
  docker compose $P down
fi
echo "validate.sh: exit $status"
exit $status
