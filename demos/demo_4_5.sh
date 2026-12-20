#@ titre: Démo 4.5 - Lire un contrat : le graphe de connaissances est remplacé par des agents
#@ question: le serveur MCP des contrats expose-t-il trois outils en lecture seule, et le texte des contrats porte-t-il ce que demandent les cinq questions ? Que répond Claude Code dans les sessions que l'humain a déposées ?
#@ claims: C75
#@ prérequis: aucun service de données ; jq sur l'hôte ; pour rejouer une session : Claude Code sur l'hôte, un modèle
#@ services: mcp-contracts
#@ accès: MCP contrats, HTTP - http://localhost:8082/mcp ; les contrats - data/unstructured_docs/contrat_*.md ; transcriptions - output/demo_4_5_transcripts/<client>/mcp-contracts/Knn.txt ; sessions rejouées - output/replay/demo_4_5/<client>/Knn.txt
#@ sortie: output/demo_4_5_protocol.json
#@ sortie: output/demo_4_5_bench.json
#@ validation: ./validate.sh 4.5

# region: start
# 1. Démarrer le serveur MCP des contrats
docker compose --profile mcp-contracts up -d --wait mcp-contracts
# endregion: start

# region: cap
# 2. L'article 2 d'un contrat : le plafond de remboursement partiel, écrit en texte
sed -n '/^## Article 2/,/^## Article 3/p' data/unstructured_docs/contrat_SLA-72H.md
# endregion: cap

# region: score
# 3. Noter les transcriptions déposées pour Claude Code
docker compose --profile mcp-contracts run --rm -T tests python /lab/bench/contracts.py /lab/output/demo_4_5_transcripts/claude-code/mcp-contracts \
  | jq -c '{exact: [to_entries[] | select(.value.exact) | .key], not_exact: [to_entries[] | select(.value.exact | not) | .key]}'
# endregion: score

# region: test
# 4. Les tests de la démo : le protocole avant toute session, puis la notation des transcriptions déposées
docker compose --profile mcp-contracts run --rm -T tests python -m pytest -p no:cacheprovider -v tests/test_demo_4_5_contracts.py
# endregion: test

# region: session
# 5. À la main, hors de --run (une session par question, payante, écrite dans output/replay/, à côté des transcriptions du dépôt) :
#$ bench/run_contracts.sh claude-code    # Haiku par défaut (MODEL=<modèle> pour en changer)
#$ docker compose --profile mcp-contracts run --rm -T tests python /lab/bench/contracts.py /lab/output/replay/demo_4_5/claude-code | jq -c '{exact: [to_entries[] | select(.value.exact) | .key], not_exact: [to_entries[] | select(.value.exact | not) | .key]}'
# endregion: session
