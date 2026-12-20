#@ titre: Démo 2.1 - Cubes et vues YAML sur la gold dbt
#@ question: les membres de la vue commerce_metrics, demandés par leur nom, rendent-ils la vérité terrain, chaque mesure avec le filtre de son grain ?
#@ claims: aucun en propre (les huit chemins sont C06, la démultiplication des jointures C57)
#@ prérequis: ./demo.sh setup, étapes 1 à 4 (l'entrepôt) ; curl et jq sur l'hôte
#@ services: postgres, cube
#@ accès: Cube, API REST - localhost:4000, jeton JWT signé avec CUBEJS_API_SECRET (le conteneur de tests le signe)
#@ sortie: output/demo_2_1_cube_model.json
#@ validation: ./validate.sh 2.1

# region: start
# 1. Démarrer Cube (sans effet s'il tourne déjà)
docker compose --profile semantic up -d --wait cube
# endregion: start

# region: meta
# 2. Lister les membres de la vue commerce_metrics et leur description (API REST, /meta)
TOKEN=$(docker compose --profile semantic run --rm -T tests python -c "import clients; print(clients.cube_token())") && \
  curl -s -H "Authorization: $TOKEN" http://localhost:4000/cubejs-api/v1/meta \
  | jq -c '.cubes[] | select(.name == "commerce_metrics") | (.measures + .dimensions)[] | {name, description}'
# endregion: meta

# region: run
# 3. Demander par leur nom le CA net par pays et quatre mesures de deux grains, face à la vérité terrain
docker compose --profile semantic run --rm -T tests python examples/demo_2_1_cube_model.py
# endregion: run

# region: sql
# 4. Le SQL que Cube écrit pour shipping_revenue (grain commande) : le filtre de la mesure y figure
TOKEN=$(docker compose --profile semantic run --rm -T tests python -c "import clients; print(clients.cube_token())") && \
  curl -s -G -H "Authorization: $TOKEN" http://localhost:4000/cubejs-api/v1/sql \
  --data-urlencode 'query={"measures": ["commerce_metrics.shipping_revenue"]}' | jq -r '.sql.sql[0]'
# endregion: sql

# region: test
# 5. Le test de la démo
docker compose --profile semantic run --rm -T tests python -m pytest -p no:cacheprovider -v tests/test_demo_2_1_cube_model.py
# endregion: test
