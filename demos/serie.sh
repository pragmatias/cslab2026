#@ titre: Rejouer toute la série
#@ question: les tests des parties 1 à 4 passent-ils tous, sur un lab reconstruit de zéro ?
#@ sortie: output/demos/serie.log

# region: serie
# 1. Lister les démos et les tests que chacune lance
./validate.sh --list
# 2. Tout reconstruire de zéro et lancer tous les tests ; les services s'arrêtent à la fin
./validate.sh
# endregion: serie
