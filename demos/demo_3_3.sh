#@ titre: Démo 3.3 - Le catalogue OpenMetadata
#@ question: OpenMetadata 2.1.1 ingère-t-il les artefacts de dbt-core 1.12.8 (tables, lignage, descriptions, propriétaire, tests) ? Peut-il porter les métriques de la couche ?
#@ claims: C61, C62
#@ prérequis: ./demo.sh governance (OpenMetadata, Oxigraph, ingestion et projection) ; curl et jq sur l'hôte
#@ services: postgres, cube, om-server (avec om-mysql et om-elasticsearch), oxigraph
#@ en-service: om-server oxigraph cube
#@ accès: OpenMetadata - http://localhost:8585 - admin@cslab.org / admin ; les tables sont rangées sous le service cslab_warehouse
#@ sortie: output/demo_3_3_ingestion_dbt.json
#@ sortie: output/demo_3_3_metric_entity.json
#@ validation: ./validate.sh 3.3

# region: runs
# 1. Le code de sortie des deux ingestions (0 : réussie)
cat output/demo_3_3_ingestion_runs.json
# endregion: runs

# region: tables
# 2. Les tables de la gold dans le catalogue et leurs étiquettes, qui sont les politiques RLS de PostgreSQL (API REST, mot de passe admin encodé en base64)
TOKEN=$(curl -s http://localhost:8585/api/v1/users/login -H 'Content-Type: application/json' \
  --data '{"email": "admin@cslab.org", "password": "YWRtaW4="}' | jq -r .accessToken) && \
  curl -s -H "Authorization: Bearer $TOKEN" 'http://localhost:8585/api/v1/tables?limit=100&fields=tags' \
  | jq -c '.data[] | select(.fullyQualifiedName | contains(".gold.")) | {table: .fullyQualifiedName, tags: [.tags[]?.tagFQN]}'
# endregion: tables

# region: test
# 3. Les deux tests de la démo : l'ingestion de dbt relue dans le catalogue, puis une entité Metric créée, lue et supprimée
docker compose --profile governance run --rm -T tests python -m pytest -p no:cacheprovider -v tests/test_demo_3_3_ingestion_dbt.py tests/test_demo_3_3_metric_entity.py
# endregion: test
