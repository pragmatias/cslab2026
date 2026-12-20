#@ titre: Démo 1.6 - La sonde : huit lectures, une valeur
#@ question: net_revenue et aov_net lus par huit chemins (SQL sur la gold, SQL API et API REST de Cube, Superset, Metabase, trois modes de Streamlit) rendent-ils la même valeur que la vérité terrain ?
#@ claims: C06
#@ prérequis: ./demo.sh setup (entrepôt, Cube et les outils de BI)
#@ services: postgres, cube, superset, metabase, streamlit
#@ accès: Streamlit - http://localhost:8501
#@ sortie: output/demo_1_6_concordance.json
#@ validation: ./validate.sh 1.6

# region: start
# 1. Démarrer Cube, Superset, Metabase et Streamlit, puis créer l'administrateur de Metabase (sans effet si c'est déjà fait)
docker compose --profile semantic --profile bi-superset --profile bi-metabase --profile bi-streamlit up -d --wait cube superset metabase streamlit
docker compose --profile semantic run --rm -T tests python /lab/metabase/init_metabase.py
# endregion: start

# region: run
# 2. Les huit lectures, chacune comparée à truth.py
docker compose --profile semantic run --rm -T tests python -m pytest -p no:cacheprovider -v tests/test_demo_1_6_concordance.py
# endregion: run
