#@ titre: Démo 3.2 - Quand la règle change : la propagation de « client actif »
#@ question: la définition de « client actif » passe de v1 à v2 : combien d'artefacts changent dans le scénario A et dans le scénario B, et au bout de combien de temps chaque consommateur rend-il la vérité v2 ?
#@ claims: C72
#@ prérequis: ./demo.sh setup, étapes 1 à 4 (l'entrepôt) ; curl et jq sur l'hôte
#@ services: postgres, cube, superset, metabase, streamlit
#@ accès: la règle v1 - cube/model/cubes/customers.yml ; la règle v2 - cube/versions/customers.v2.yml ; le scénario A - scenario_a/v1 et scenario_a/v2
#@ accès: Superset - http://localhost:8088 - admin / admin ; Metabase - http://localhost:3000 - admin@cslab.org / admin
#@ sortie: output/demo_3_2_propagation.json
#@ validation: ./validate.sh 3.2

# region: start
# 1. Démarrer Cube et les outils de BI, puis créer l'administrateur de Metabase (sans effet si c'est déjà fait)
docker compose --profile semantic --profile bi-superset --profile bi-metabase --profile bi-streamlit up -d --wait cube superset metabase streamlit
docker compose --profile semantic run --rm -T tests python /lab/metabase/init_metabase.py
# endregion: start

# region: rule
# 2. La mesure active_customers dans le modèle en place (v1) et dans la version 2
grep -n -A10 'name: active_customers' cube/model/cubes/customers.yml cube/versions/customers.v2.yml
# endregion: rule

# region: value
# 3. Le nombre de clients actifs que Cube rend avant le changement (règle v1)
TOKEN=$(docker compose --profile semantic run --rm -T tests python -c "import clients; print(clients.cube_token())") && \
  curl -s -G -H "Authorization: $TOKEN" http://localhost:4000/cubejs-api/v1/load \
  --data-urlencode 'query={"measures": ["commerce_metrics.active_customers"]}' | jq '.data // .'
# endregion: value

# region: test
# 4. Le test de la démo : passe à v2, mesure la propagation dans A et dans B, puis remet v1 quel que soit le résultat
docker compose --profile semantic run --rm -T tests python -m pytest -p no:cacheprovider -v tests/test_demo_3_2_propagation.py
# endregion: test
