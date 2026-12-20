#@ titre: Démo 3.1 - Où écrire la règle d'accès
#@ question: le profil manager FR ne voit-il que la France, sans le coût unitaire et avec l'e-mail masqué, quand la règle est dans PostgreSQL (scénario A) puis dans Cube (scénario B) ? Le garde-fou readonly de DBHub suffit-il à empêcher une écriture ?
#@ claims: C69, C70, C71
#@ prérequis: ./demo.sh setup, étapes 1 à 4 (l'entrepôt) ; curl et jq sur l'hôte
#@ services: postgres, cube, streamlit, dbhub
#@ accès: PostgreSQL - localhost:5432, base warehouse - role_manager_fr ou role_global, mots de passe dans .env
#@ accès: Cube, API REST - localhost:4000, jeton JWT global ou manager_fr signé par le conteneur de tests
#@ accès: DBHub, MCP sur HTTP - http://localhost:8080/mcp, outils execute_sql_gold_ro (garde-fou actif) et execute_sql_gold_open (garde-fou coupé)
#@ accès: Streamlit - http://localhost:8501, profil global ou manager_fr dans la barre latérale
#@ sortie: output/demo_3_1_rls_postgres.json
#@ sortie: output/demo_3_1_access_policy.json
#@ sortie: output/demo_3_1_dbhub_readonly.json
#@ sortie: output/demo_3_1_streamlit_profiles.json
#@ validation: ./validate.sh 3.1

# region: start
# 1. Démarrer Cube, Streamlit et DBHub (sans effet s'ils tournent déjà)
docker compose --profile semantic --profile bi-streamlit --profile mcp-postgres up -d --wait cube streamlit dbhub
# endregion: start

# region: rls
# 2. Scénario A : la gold lue en role_manager_fr, sans filtre dans la requête ; le coût unitaire ; la vue masquée
printf '%s\n' "SELECT country, count(*) FROM gold.fct_orders GROUP BY country;" \
  "SELECT unit_cost FROM gold.fct_order_items LIMIT 1;" \
  "SELECT customer_email, count(*) FROM gold.v_customers_masked GROUP BY 1;" \
  | docker compose exec -T postgres sh -c 'PGPASSWORD="$PG_MANAGER_FR_PASSWORD" psql -h localhost -U role_manager_fr -d warehouse -e'
# endregion: rls

# region: access_policy
# 3. Scénario B : les commandes nettes par pays, demandées à Cube avec le jeton manager_fr, puis le coût unitaire
TOKEN=$(docker compose --profile semantic run --rm -T tests python -c "import clients; print(clients.cube_token('manager_fr'))") && \
  curl -s -G -H "Authorization: $TOKEN" http://localhost:4000/cubejs-api/v1/load \
  --data-urlencode 'query={"measures": ["commerce_metrics.net_order_count"], "dimensions": ["commerce_metrics.country"]}' \
  | jq '.data // .'
TOKEN=$(docker compose --profile semantic run --rm -T tests python -c "import clients; print(clients.cube_token('manager_fr'))") && \
  curl -s -G -H "Authorization: $TOKEN" http://localhost:4000/cubejs-api/v1/load \
  --data-urlencode 'query={"dimensions": ["commerce_metrics.unit_cost"], "limit": 1}' \
  | jq '{error}'
# endregion: access_policy

# region: dbhub
# 4. Un DELETE envoyé à DBHub par le protocole MCP : garde-fou actif, puis garde-fou coupé (PostgreSQL refuse)
for tool in execute_sql_gold_ro execute_sql_gold_open; do \
  curl -s http://localhost:8080/mcp -H 'Content-Type: application/json' -H 'Accept: application/json, text/event-stream' \
  --data "{\"jsonrpc\": \"2.0\", \"id\": 1, \"method\": \"tools/call\", \"params\": {\"name\": \"$tool\", \"arguments\": {\"sql\": \"delete from gold.fct_orders\"}}}" \
  | sed -n 's/^data: //p' | jq -r '.result.content[0].text' | jq -c "{tool: \"$tool\", success, code, error}"; \
done
# endregion: dbhub

# region: test
# 5. Les quatre tests de la démo : sécurité par ligne de PostgreSQL, politique d'accès de Cube, DBHub, profils Streamlit
docker compose --profile semantic --profile mcp-postgres run --rm -T tests python -m pytest -p no:cacheprovider -v tests/test_demo_3_1_rls_postgres.py tests/test_demo_3_1_access_policy.py tests/test_demo_3_1_dbhub_readonly.py tests/test_demo_3_1_streamlit_profiles.py
# endregion: test
