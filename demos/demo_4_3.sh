#@ titre: Démo 4.3 - Dix questions gouvernées, des références de membres, la vérité
#@ question: les dix questions gouvernées du banc, écrites comme des références de membres de la vue et envoyées par le protocole MCP, rendent-elles la vérité terrain ? La vue porte-t-elle ce que demandent les cinq questions exploratoires ?
#@ claims: C07
#@ prérequis: ./demo.sh setup, étapes 1 à 4 (l'entrepôt) ; jq sur l'hôte
#@ services: postgres, cube, mcp-cube
#@ accès: MCP Cube, HTTP - http://localhost:8081/mcp
#@ sortie: output/demo_4_3_mcp_cube.json
#@ sortie: output/demo_4_3_answers.json
#@ validation: ./validate.sh 4.3

# region: start
# 1. Démarrer Cube et le serveur MCP
docker compose --profile semantic --profile mcp-cube up -d --wait cube mcp-cube
# endregion: start

# region: test
# 2. Le test de la démo : les dix requêtes envoyées par cube_load, puis les membres que la vue n'expose pas
docker compose --profile semantic --profile mcp-cube run --rm -T tests python -m pytest -p no:cacheprovider -v tests/test_demo_4_3_mcp_cube.py
# endregion: test

# region: answers
# 3. Chaque réponse, exacte ou non, telle que le test l'a écrite
jq -c 'to_entries[] | {question: .key, exact: .value.exact, answer: .value.answer}' output/demo_4_3_answers.json
# endregion: answers
