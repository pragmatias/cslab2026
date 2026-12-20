#@ titre: Démo 4.4 - Le banc de quinze questions
#@ question: Claude Code, piloté par l'humain, répond-il juste aux quinze questions du banc par DBHub (SQL sur la gold ou la silver) et par le serveur MCP Cube ?
#@ claims: C64, C76, C77
#@ prérequis: ./demo.sh setup, étapes 1 à 4 (l'entrepôt) ; jq sur l'hôte ; pour rejouer une session : Claude Code sur l'hôte, un modèle, le serveur du bras démarré
#@ services: postgres (notation) ; dbhub ou cube et mcp-cube (sessions)
#@ accès: transcriptions déposées par l'humain - output/demo_4_4_transcripts/claude-code/<bras>/Qnn.txt ; autres exécutions d'un bras - output/demo_4_4_transcripts/_runs/<bras>/<exécution>/Qnn.txt ; sessions rejouées - output/replay/demo_4_4/<bras>/Qnn.txt ; protocole - bench/PROTOCOL.md
#@ sortie: output/demo_4_4_bench.json
#@ sortie: output/demo_4_4_runs.json
#@ sortie: output/demo_4_4_protocol_silver.json
#@ validation: ./validate.sh 4.4

# region: score
# 1. Noter les transcriptions déposées pour un bras (ici mcp-cube) contre la vérité terrain
docker compose --profile data run --rm -T tests python /lab/bench/score.py /lab/output/demo_4_4_transcripts/claude-code/mcp-cube \
  | jq -c '{exact: [to_entries[] | select(.value.exact) | .key], not_exact: [to_entries[] | select(.value.exact | not) | .key]}'
# endregion: score

# region: test
# 2. Les tests de la démo : la notation de chaque bras déposé, celle des autres exécutions d'un bras, puis la sonde du bras silver
docker compose --profile data run --rm -T tests python -m pytest -p no:cacheprovider -v tests/test_demo_4_4_bench.py
# endregion: test

# region: runs
# 3. Les trois exécutions du bras mcp-cube, notées par le test : score par exécution, puis les questions dont la réponse change d'une exécution à l'autre
jq -c '.["mcp-cube"] | (.runs | to_entries[] | {run: .key, date: .value.meta.date, claude_code: .value.meta.claude_code, model: .value.meta.model, exact: .value.exact, not_exact: [.value.questions | to_entries[] | select(.value.exact | not) | .key]}), {different_answer: .different_answer}' output/demo_4_4_runs.json
# endregion: runs

# region: session
# 4. À la main, hors de --run (une session par question, payante, écrite dans output/replay/, à côté des transcriptions du dépôt) :
#$ docker compose --profile mcp-postgres up -d --wait dbhub    # bras SQL (mcp-postgres, mcp-silver et leurs variantes sans règles)
#$ docker compose --profile semantic --profile mcp-cube up -d --wait cube mcp-cube    # bras mcp-cube
#$ bench/run_arm.sh mcp-cube    # Haiku par défaut (MODEL=<modèle> pour en changer)
#$ docker compose --profile data run --rm -T tests python /lab/bench/score.py /lab/output/replay/demo_4_4/mcp-cube | jq -c '{exact: [to_entries[] | select(.value.exact) | .key], not_exact: [to_entries[] | select(.value.exact | not) | .key]}'
# endregion: session
