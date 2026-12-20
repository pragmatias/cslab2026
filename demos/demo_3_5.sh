#@ titre: Démo 3.5 - Projeter la couche dans RDF
#@ question: une requête SPARQL sur le modèle Cube projeté dit-elle quelles métriques dépendent des paiements, comme Cube lui-même ? Trouve-t-elle les remboursements partiels qui dépassent le plafond écrit dans le contrat ?
#@ claims: C63, C68
#@ prérequis: ./demo.sh governance (Cube, Oxigraph et la projection) ; curl et jq sur l'hôte
#@ services: postgres, cube, oxigraph
#@ en-service: cube oxigraph
#@ accès: Oxigraph, SPARQL - http://localhost:7878/query ; les requêtes - governance/queries/*.rq
#@ sortie: output/demo_3_5_sparql_dependencies.json
#@ sortie: output/demo_3_5_contract_gap.json
#@ validation: ./validate.sh 3.5

# region: dependencies
# 1. Question 1 : les métriques qui dépendent du cube payments, directement ou par une autre métrique
curl -s http://localhost:7878/query -H 'Content-Type: application/sparql-query' -H 'Accept: application/sparql-results+json' \
  --data-binary @governance/queries/metrics_depending_on_payments.rq \
  | jq -r '.results.bindings[].metric.value'
# endregion: dependencies

# region: breaches
# 2. Question 2 : les remboursements partiels au-delà du plafond du contrat, comptés par code SLA
curl -s http://localhost:7878/query -H 'Content-Type: application/sparql-query' -H 'Accept: application/sparql-results+json' \
  --data-binary @governance/queries/refund_cap_breaches.rq \
  | jq -c '[.results.bindings[].sla.value] | group_by(.) | map({sla: .[0], orders: length})'
# endregion: breaches

# region: test
# 3. Les deux tests de la démo : la réponse 1 face au SQL que Cube génère, la réponse 2 face à la vérité terrain
docker compose --profile governance --profile semantic run --rm -T tests python -m pytest -p no:cacheprovider -v tests/test_demo_3_5_sparql_dependencies.py tests/test_demo_3_5_contract_gap.py
# endregion: test
