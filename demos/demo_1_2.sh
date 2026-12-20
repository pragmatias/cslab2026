#@ titre: Démo 1.2 - La règle écrite une fois dans Cube
#@ question: une même requête SQL, envoyée par deux utilisateurs de la SQL API, rend-elle la vérité terrain de son périmètre ?
#@ claims: aucun en propre (la concordance des huit chemins est C06, la politique d'accès C70)
#@ prérequis: ./demo.sh setup, étapes 1 à 4 (l'entrepôt)
#@ services: postgres, cube
#@ accès: Cube, SQL API - localhost:15432, base cube - cube_global ou cube_manager_fr, mots de passe dans .env
#@ sortie: output/demo_1_2_rule_once.json
#@ validation: ./validate.sh 1.2

# region: start
# 1. Démarrer Cube (sans effet s'il tourne déjà)
docker compose --profile semantic up -d --wait cube
# endregion: start

# region: run
# 2. Lire la vue commerce_metrics sous cube_global puis sous cube_manager_fr, et lister ses membres
docker compose --profile semantic run --rm -T tests python examples/demo_1_2_rule_once.py
# endregion: run

# region: test
# 3. Les tests de la démo : chaque utilisateur lit la vérité terrain de son périmètre
docker compose --profile semantic run --rm -T tests python -m pytest -p no:cacheprovider -v tests/test_demo_1_2_rule_once.py
# endregion: test

# region: further
# 4. Pour aller plus loin, à la main, hors de --run (mots de passe CUBE_SQL_GLOBAL_PASSWORD puis CUBE_SQL_MANAGER_FR_PASSWORD de .env) : la même requête par psql, comme un outil de BI
#$ docker compose exec postgres psql -h localhost -p 15432 -U cube_global cube -c "SELECT MEASURE(net_revenue) AS net_revenue, MEASURE(aov_net) AS aov_net FROM commerce_metrics"
#$ docker compose exec postgres psql -h localhost -p 15432 -U cube_manager_fr cube -c "SELECT MEASURE(net_revenue) AS net_revenue, MEASURE(aov_net) AS aov_net FROM commerce_metrics"
# endregion: further
