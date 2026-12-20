#@ titre: Préparer le lab - l'entrepôt, puis Cube et les outils de BI
#@ question: construire raw, silver et gold à partir du jeu de données, puis démarrer Cube, Superset, Metabase et Streamlit
#@ services: postgres, cube, superset, metabase, streamlit
#@ accès: Superset - http://localhost:8088 - admin / admin
#@ accès: Metabase - http://localhost:3000 - admin@cslab.org / admin
#@ accès: Streamlit - http://localhost:8501
#@ accès: Cube, SQL API - localhost:15432, base cube - cube_global ou cube_manager_fr, mots de passe dans .env
#@ accès: PostgreSQL - localhost:5432, base warehouse - role_global ou role_manager_fr, mots de passe dans .env
#@ sortie: output/demos/setup.log

# region: warehouse
# 1. Créer le fichier .env (mots de passe du lab) et les dossiers
sh ./init_dirs.sh

# 2. Construire les images des profils data, semantic, bi-superset, bi-metabase et bi-streamlit
docker compose --profile data --profile semantic --profile bi-superset --profile bi-metabase --profile bi-streamlit build

# 3. Démarrer PostgreSQL, l'entrepôt
docker compose up -d --wait postgres

# 4. Générer le jeu de données, le charger dans raw, construire silver et gold (dbt build)
docker compose --profile data run --rm dbt-pipeline
# endregion: warehouse

# region: consumers
# 5. Démarrer Cube, Superset, Metabase et Streamlit
docker compose --profile semantic --profile bi-superset --profile bi-metabase --profile bi-streamlit up -d --wait cube superset metabase streamlit

# 6. Créer le compte administrateur de Metabase (sans effet s'il existe déjà)
docker compose --profile semantic run --rm -T tests python /lab/metabase/init_metabase.py
# endregion: consumers
