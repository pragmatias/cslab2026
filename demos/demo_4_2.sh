#@ titre: Démo 4.2 - Un serveur MCP à deux outils, sans SQL
#@ question: le serveur MCP du lab n'expose-t-il que cube_meta et cube_load, sans SQL ni identité en argument, relaie-t-il les descriptions du modèle Cube et répond-il sous le profil qu'il tient de son environnement ?
#@ claims: aucun en propre (les dix réponses gouvernées sont C07, Démo 4.3)
#@ prérequis: ./demo.sh setup, étapes 1 à 4 (l'entrepôt) ; pour la session à la main, Claude Code sur l'hôte
#@ services: postgres, cube, mcp-cube
#@ accès: MCP Cube, HTTP - http://localhost:8081/mcp ; configuration pour Claude Code - bench/mcp-cube.json ; profil de sécurité - CUBE_PROFILE dans compose.yaml (global)
#@ sortie: output/demo_4_2_mcp_server.json
#@ validation: ./validate.sh 4.2

# region: start
# 1. Démarrer Cube et le serveur MCP
docker compose --profile semantic --profile mcp-cube up -d --wait cube mcp-cube
# endregion: start

# region: run
# 2. Interroger le serveur par le protocole MCP : la liste des outils, cube_meta, un appel à cube_load
docker compose --profile semantic --profile mcp-cube run --rm -T tests python examples/demo_4_2_mcp_server.py
# endregion: run

# region: test
# 3. Le test de la démo
docker compose --profile semantic --profile mcp-cube run --rm -T tests python -m pytest -p no:cacheprovider -v tests/test_demo_4_2_mcp_server.py
# endregion: test

# region: session
# 4. À la main, hors de --run (session interactive) : Claude Code branché sur ce seul serveur, Haiku par défaut (MODEL=<modèle> pour en changer), outils intégrés coupés : seul le MCP répond
#    Questions à poser (bench/questions.py) :
#    - Q03 « Quel est le chiffre d'affaires net total, en euros ? » : une mesure de la vue ; la vérité est celle de la commande n°2 (74608735.31)
#    - Q07 « Quel est le taux de marge brute par catégorie de produit, en pourcentage ? » : une mesure et une dimension de la vue
#    - Q12 « Quel jour de la semaine compte le plus de commandes nettes ? » : la vue n'expose pas le jour de la semaine (Démo 4.3)
#$ claude --model "${MODEL:-claude-haiku-5-5}" --tools "" --strict-mcp-config --mcp-config bench/mcp-cube.json
# endregion: session
