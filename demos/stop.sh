#@ titre: Arrêter le lab
#@ question: arrêter tous les services du lab, de toutes les parties, en gardant les données
#@ sortie: output/demos/stop.log

# region: stop
# 1. Arrêter et supprimer les conteneurs ; le volume PostgreSQL et ses données restent
docker compose --profile data --profile semantic --profile semantic-preagg --profile bi-superset --profile bi-metabase --profile bi-streamlit --profile mcp-postgres --profile mcp-cube --profile mcp-contracts --profile governance --profile governance-run down
# endregion: stop
