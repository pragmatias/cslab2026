#@ titre: Remettre le lab à zéro
#@ question: arrêter tous les services et supprimer les volumes (PostgreSQL, Cube Store, Oxigraph) ; ./demo.sh setup reconstruit tout
#@ sortie: output/demos/reset.log

# region: reset
# 1. Arrêter les services et supprimer les volumes
docker compose --profile data --profile semantic --profile semantic-preagg --profile bi-superset --profile bi-metabase --profile bi-streamlit --profile mcp-postgres --profile mcp-cube --profile mcp-contracts --profile governance --profile governance-run down -v
# endregion: reset
