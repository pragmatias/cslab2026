#@ titre: Rejouer toute la série
#@ question: les claims de type test des parties 1 à 4 sont-ils tous dans l'état attendu, sur un lab reconstruit de zéro ?
#@ sortie: output/demos/serie.log

# region: serie
# 1. Lister les démos et les tests que chacune lance
./validate.sh --list
# 2. Tout reconstruire de zéro et lancer tous les tests ; les services s'arrêtent à la fin
./validate.sh
# endregion: serie
