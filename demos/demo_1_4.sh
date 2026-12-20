#@ titre: Démo 1.4 - La part du total sous filtre
#@ question: que vaut la part d'une catégorie ou d'un pays quand on filtre sur cette catégorie ou ce pays ?
#@ claims: C73
#@ prérequis: ./demo.sh setup, étapes 1 à 4 (l'entrepôt)
#@ services: postgres, cube
#@ sortie: output/demo_1_4_share_of_total.json
#@ validation: ./validate.sh 1.4

# region: start
# 1. Démarrer Cube (sans effet s'il tourne déjà)
docker compose --profile semantic up -d --wait cube
# endregion: start

# region: run
# 2. Les parts des catégories et des pays, sans filtre puis sous filtre, face à truth.py
docker compose --profile semantic run --rm -T tests python examples/demo_1_4_share_of_total.py
# endregion: run

# region: test
# 3. Les tests de la démo (C73) : la part sous filtre, face à truth.py
docker compose --profile semantic run --rm -T tests python -m pytest -p no:cacheprovider -v tests/test_demo_1_4_share_of_total.py
# endregion: test
