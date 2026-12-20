#@ titre: Démo 2.3 - Pré-agrégations et Cube Store
#@ question: une requête couverte par un rollup est-elle servie par lui, avec les chiffres de la vérité terrain ? Le mode rollup-only refuse-t-il une requête non couverte ? Combien coûte chaque chemin, à titre indicatif ?
#@ claims: C59, C08
#@ prérequis: ./demo.sh setup, étapes 1 à 4 (l'entrepôt) ; curl et jq sur l'hôte
#@ services: postgres, cube, cubestore, cube-preagg, cube-rollup-only
#@ accès: Cube sans pré-agrégation - localhost:4000 ; cube-preagg (construit les rollups) - localhost:4001 ; cube-rollup-only (Cube Store seul) - localhost:4002
#@ sortie: output/demo_2_3_pre_aggregation.json
#@ sortie: output/demo_2_3_latency.json
#@ validation: ./validate.sh 2.3

# region: start
# 1. Démarrer Cube, Cube Store et les deux instances qui le lisent
docker compose --profile semantic --profile semantic-preagg up -d --wait cube cubestore cube-preagg cube-rollup-only
# endregion: start

# region: build
# 2. La requête couverte (CA net par pays et par mois) sur cube-preagg, qui construit le rollup dans Cube Store (« Continue wait » pendant la construction) puis le sert
TOKEN=$(docker compose --profile semantic run --rm -T tests python -c "import clients; print(clients.cube_token())") && \
  for i in $(seq 60); do \
    R=$(curl -s -G -H "Authorization: $TOKEN" http://localhost:4001/cubejs-api/v1/load --data-urlencode 'query={"measures": ["commerce_metrics.net_revenue"], "dimensions": ["commerce_metrics.country"], "timeDimensions": [{"dimension": "commerce_metrics.order_ts", "granularity": "month", "dateRange": ["2020-01-01", "2030-12-31"]}]}'); \
    [ "$(printf '%s' "$R" | jq -r '.error // empty')" = "Continue wait" ] || break; sleep 2; \
  done; \
  printf '%s' "$R" \
  | jq '{usedPreAggregations: ((.usedPreAggregations // {}) | keys), rows: (.data | length), error}'
# endregion: build

# region: covered
# 3. La même requête sur cube-rollup-only, qui ne construit rien et n'interroge jamais PostgreSQL : servie par Cube Store
TOKEN=$(docker compose --profile semantic run --rm -T tests python -c "import clients; print(clients.cube_token())") && \
  curl -s -G -H "Authorization: $TOKEN" http://localhost:4002/cubejs-api/v1/load \
  --data-urlencode 'query={"measures": ["commerce_metrics.net_revenue"], "dimensions": ["commerce_metrics.country"], "timeDimensions": [{"dimension": "commerce_metrics.order_ts", "granularity": "month", "dateRange": ["2020-01-01", "2030-12-31"]}]}' \
  | jq '{usedPreAggregations: ((.usedPreAggregations // {}) | keys), rows: (.data | length), error}'
# endregion: covered

# region: uncovered
# 4. La requête non couverte (CA net par canal d'acquisition) sur cube-rollup-only : refusée
TOKEN=$(docker compose --profile semantic run --rm -T tests python -c "import clients; print(clients.cube_token())") && \
  curl -s -G -H "Authorization: $TOKEN" http://localhost:4002/cubejs-api/v1/load \
  --data-urlencode 'query={"measures": ["commerce_metrics.net_revenue"], "dimensions": ["commerce_metrics.acquisition_channel"]}' \
  | jq '{error}'
# endregion: uncovered

# region: test
# 5. Les tests de la démo : rollup et mode rollup-only (C59), puis latence indicative des trois chemins (C08)
docker compose --profile semantic-preagg run --rm -T tests python -m pytest -p no:cacheprovider -v tests/test_demo_2_3_pre_aggregation.py tests/test_demo_2_3_latency.py
# endregion: test
