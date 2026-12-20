#@ titre: Préparer la gouvernance - OpenMetadata, Oxigraph, ingestion et projection
#@ question: arrêter les outils de BI, démarrer le catalogue et le graphe, ingérer PostgreSQL et dbt dans OpenMetadata, projeter le modèle Cube et les contrats dans Oxigraph
#@ prérequis: ./demo.sh setup, étapes 1 à 4 (l'entrepôt) ; environ 6 Gio de mémoire libre pour OpenMetadata
#@ services: postgres, cube, om-mysql, om-elasticsearch, om-server, oxigraph
#@ accès: OpenMetadata - http://localhost:8585 - admin@cslab.org / admin
#@ accès: Oxigraph, SPARQL - http://localhost:7878/query
#@ sortie: output/demo_3_3_ingestion_runs.json
#@ sortie: output/demo_3_3_ingest_postgres.log
#@ sortie: output/demo_3_3_ingest_dbt.log
#@ sortie: output/demos/governance.log

# region: stop_bi
# 1. Arrêter les outils de BI et les serveurs MCP (sans effet s'ils ne tournent pas) : OpenMetadata a besoin de leur mémoire
docker compose --profile semantic --profile semantic-preagg --profile bi-superset --profile bi-metabase --profile bi-streamlit --profile mcp-postgres --profile mcp-cube --profile mcp-contracts stop superset metabase streamlit dbhub mcp-cube mcp-contracts cube-preagg cube-rollup-only cubestore
# endregion: stop_bi

# region: start
# 2. Démarrer Cube (la Démo 3.5 l'interroge), puis OpenMetadata et Oxigraph
docker compose --profile semantic up -d --wait cube
docker compose --profile governance up -d --wait om-server oxigraph
# endregion: start

# region: ingest
# 3. Ingérer la base puis les artefacts dbt dans OpenMetadata (code de sortie de chaque ingestion)
docker compose --profile governance-run run --rm om-ingest
# endregion: ingest

# region: sync
# 4. Charger l'ontologie et projeter le modèle Cube, les contrats et les remboursements partiels dans Oxigraph
docker compose --profile governance-run run --rm --no-deps --entrypoint python om-ingest /lab/governance/sync_to_oxigraph.py
# endregion: sync
