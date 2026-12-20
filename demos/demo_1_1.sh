#@ titre: Démo 1.1 - Quatre requêtes plausibles, une règle oubliée chacune
#@ question: quatre requêtes SQL plausibles sur la gold rendent-elles le chiffre d'affaires net et le panier moyen de la référence ?
#@ claims: aucun (illustration du scénario A)
#@ prérequis: ./demo.sh setup, étapes 1 à 4 (l'entrepôt)
#@ services: postgres
#@ accès: PostgreSQL - localhost:5432, base warehouse - role_global, mot de passe PG_GLOBAL_PASSWORD dans .env
#@ sortie: output/demo_1_1_divergence.json
#@ validation: ./validate.sh 1.1

# region: run
# 1. Lancer les quatre requêtes sur la gold (role_global) et les comparer à truth.py
docker compose --profile data run --rm -T tests python examples/demo_1_1_divergence.py
# endregion: run

# region: test
# 2. Le test de la démo : chaque requête s'écarte de la référence sur au moins un des deux indicateurs
docker compose --profile data run --rm -T tests python -m pytest -p no:cacheprovider -v tests/test_demo_1_1_divergence.py::test_every_naive_query_drifts
# endregion: test

# region: further
# 3. Pour aller plus loin, à la main, hors de --run (session interactive, mot de passe PG_GLOBAL_PASSWORD de .env) : la gold en role_global, pour y coller une requête de examples/demo_1_1_divergence.py et la corriger
#$ docker compose exec postgres psql -h localhost -U role_global warehouse
# endregion: further
