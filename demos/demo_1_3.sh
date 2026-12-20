#@ titre: Démo 1.3 - Le ratio non additif
#@ question: la moyenne des paniers moyens d'une table agrégée rend-elle le panier moyen ? Et Cube, sous cinq filtres ?
#@ claims: C25
#@ prérequis: ./demo.sh setup, étapes 1 à 4 (l'entrepôt)
#@ services: postgres, cube
#@ accès: PostgreSQL - localhost:5432, base warehouse - role_global, mot de passe PG_GLOBAL_PASSWORD dans .env
#@ accès: Cube, SQL API - localhost:15432, base cube - cube_global, mot de passe CUBE_SQL_GLOBAL_PASSWORD dans .env
#@ sortie: output/demo_1_3_average_of_averages.json
#@ sortie: output/demo_1_3_ratio_cube.json
#@ validation: ./validate.sh 1.3

# region: start
# 1. Démarrer Cube (sans effet s'il tourne déjà)
docker compose --profile semantic up -d --wait cube
# endregion: start

# region: average_of_averages
# 2. Moyenne des lignes de gold.daily_sales et gold.daily_category_margin, face au ratio global
docker compose --profile data run --rm -T tests python examples/demo_1_3_average_of_averages.py
# endregion: average_of_averages

# region: ratio_cube
# 3. Les mêmes ratios sous cinq filtres : vérité terrain, Cube, moyenne des lignes
docker compose --profile semantic run --rm -T tests python -m pytest -p no:cacheprovider -v tests/test_demo_1_3_ratio_cube.py
# endregion: ratio_cube

# region: further
# 4. Pour aller plus loin, à la main, hors de --run (mots de passe PG_GLOBAL_PASSWORD puis CUBE_SQL_GLOBAL_PASSWORD de .env) : le filtre country=FR, moyenne des lignes de la gold puis ratio de Cube
#$ docker compose exec postgres psql -h localhost -U role_global warehouse -c "SELECT avg(aov_net) FROM gold.daily_sales WHERE net_orders > 0 AND country = 'FR'"
#$ docker compose exec postgres psql -h localhost -p 15432 -U cube_global cube -c "SELECT MEASURE(aov_net) AS aov_net FROM commerce_metrics WHERE country = 'FR'"
# endregion: further
