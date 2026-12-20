#@ titre: Démo 2.4 - Ossie : exporter la définition
#@ question: dbt-core 1.12.8 relit-il un document Ossie écrit à la main et l'exporte-t-il ? Les expressions écrites et exportées s'exécutent-elles sur la gold ?
#@ claims: C22
#@ prérequis: ./demo.sh setup, étapes 1 à 4 (l'entrepôt : le pipeline dbt écrit l'export dans data/dbt-artifacts/) ; jq sur l'hôte
#@ services: postgres
#@ accès: document écrit - dbt/project/osi/cslab_commerce.json ; document exporté par dbt - data/dbt-artifacts/osi_document.json
#@ sortie: output/demo_2_4_export_ossie.json
#@ sortie: output/demo_2_4_osi_document.json
#@ validation: ./validate.sh 2.4

# region: written
# 1. La version, les datasets et l'expression de net_revenue du document écrit
jq '{version, datasets: [.semantic_model[0].datasets[].name], net_revenue: (.semantic_model[0].metrics[] | select(.name == "net_revenue") | .expression.dialects[0].expression)}' dbt/project/osi/cslab_commerce.json
# endregion: written

# region: exported
# 2. Les mêmes champs dans le document que dbt a exporté
jq '{version, datasets: [.semantic_model[0].datasets[].name], net_revenue: (.semantic_model[0].metrics[] | select(.name == "net_revenue") | .expression.dialects[0].expression)}' data/dbt-artifacts/osi_document.json
# endregion: exported

# region: test
# 3. Le test de la démo : chaque expression, écrite puis exportée, exécutée telle quelle sur la gold
docker compose --profile data run --rm -T tests python -m pytest -p no:cacheprovider -v tests/test_demo_2_4_export_ossie.py
# endregion: test
