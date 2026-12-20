#@ titre: Démo 3.4 - L'ontologie du lab
#@ question: Oxigraph tient-il exactement le vocabulaire de governance/ontology.ttl, et la projection du modèle Cube et des contrats n'emploie-t-elle que ce vocabulaire ?
#@ claims: aucun en propre (les réponses du graphe sont C63 et C68, Démo 3.5)
#@ prérequis: ./demo.sh governance (la synchronisation charge l'ontologie et la projection) ; curl et jq sur l'hôte
#@ services: postgres, oxigraph
#@ en-service: oxigraph
#@ accès: Oxigraph, SPARQL - http://localhost:7878/query ; l'ontologie - governance/ontology.ttl
#@ sortie: output/demo_3_4_ontology.json
#@ validation: ./validate.sh 3.4

# region: count
# 1. Le nombre de nœuds de la projection par classe de l'ontologie
curl -s http://localhost:7878/query -H 'Content-Type: application/sparql-query' -H 'Accept: application/sparql-results+json' \
  --data-binary 'SELECT ?class (COUNT(?node) AS ?n) WHERE { ?node a ?class . FILTER(STRSTARTS(STR(?node), "https://cslab.example/data/")) } GROUP BY ?class' \
  | jq -c '.results.bindings[] | {class: .class.value, n: .n.value}'
# endregion: count

# region: run
# 2. Le vocabulaire du fichier face à celui d'Oxigraph, les classes et propriétés qu'emploie la projection
docker compose --profile governance run --rm -T tests python examples/demo_3_4_ontology.py
# endregion: run

# region: test
# 3. Le test de la démo
docker compose --profile governance run --rm -T tests python -m pytest -p no:cacheprovider -v tests/test_demo_3_4_ontology.py
# endregion: test
