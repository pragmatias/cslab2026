#@ titre: Démo 1.5 - Superset et Metabase lisent Cube comme une base
#@ question: deux outils de BI branchés sur la SQL API de Cube, comme sur une base PostgreSQL, rendent-ils la vérité terrain ? Que répond Cube à une connexion refusée ?
#@ claims: C56
#@ prérequis: ./demo.sh setup (entrepôt, Cube, Superset, Metabase)
#@ services: postgres, cube, superset, metabase
#@ accès: Superset - http://localhost:8088 - admin / admin
#@ accès: Metabase - http://localhost:3000 - admin@cslab.org / admin
#@ sortie: output/demo_1_5_bi_sql_api.json
#@ validation: ./validate.sh 1.5

# region: start
# 1. Démarrer Cube, Superset et Metabase, puis créer l'administrateur de Metabase (sans effet si c'est déjà fait)
docker compose --profile semantic --profile bi-superset --profile bi-metabase up -d --wait cube superset metabase
docker compose --profile semantic run --rm -T tests python /lab/metabase/init_metabase.py
# endregion: start

# region: run
# 2. Créer la connexion cube-sql-api dans chaque outil, lire net_revenue, tenter deux connexions refusées
docker compose --profile semantic run --rm -T tests python -m pytest -p no:cacheprovider -v tests/test_demo_1_5_bi_sql_api.py
# endregion: run
