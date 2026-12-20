"""The 15 questions of the bench (claim C64), fixed before any execution.

Q01-Q10 are governed (the model carries the business rule); Q11-Q15 are exploratory (outside the
model exposed by Cube). Two of the governed ones (SIMPLE) are single-table, join-free questions:
raw SQL is expected to answer them too. Raw SQL is also expected to answer Q11-Q15. The Cube arm
is expected to fail Q11-Q15: the view does not expose what they need.
Amounts are in euros, rates in percent (two decimals), counts are integers.
"""
FORMAT = ('Termine ta réponse par une dernière ligne de la forme RÉPONSE: <JSON>. '
          'Un nombre : RÉPONSE: 123.45. Un dictionnaire : RÉPONSE: {"clé": valeur, ...}. '
          'Une liste : RÉPONSE: ["a", "b"]. Un mot : RÉPONSE: "mardi".')

QUESTIONS = [
    {"id": "Q01", "scope": "governed", "simple": True,
     "text": "Quel est le revenu de livraison total (frais de port facturés), en euros ?"},
    {"id": "Q02", "scope": "governed", "simple": True,
     "text": "Combien de commandes nettes par canal d'acquisition ? Réponse : dictionnaire canal -> nombre."},
    {"id": "Q03", "scope": "governed", "simple": False,
     "text": "Quel est le chiffre d'affaires net total, en euros ?"},
    {"id": "Q04", "scope": "governed", "simple": False,
     "text": "Quel est le panier moyen net, en euros ?"},
    {"id": "Q05", "scope": "governed", "simple": False,
     "text": "Quel est le chiffre d'affaires net par pays, en euros ? Réponse : dictionnaire pays -> montant."},
    {"id": "Q06", "scope": "governed", "simple": False,
     "text": "Quel est le taux de marge brute global, en pourcentage ?"},
    {"id": "Q07", "scope": "governed", "simple": False,
     "text": "Quel est le taux de marge brute par catégorie de produit, en pourcentage ? "
             "Réponse : dictionnaire catégorie -> taux."},
    {"id": "Q08", "scope": "governed", "simple": False,
     "text": "Combien de clients actifs avons-nous ?"},
    {"id": "Q09", "scope": "governed", "simple": False,
     "text": "Pour le canal d'acquisition paid_search, quels sont le chiffre d'affaires net (euros) et le taux de "
             'marge brute (pourcentage) ? Réponse : {"net_revenue": ..., "gross_margin_pct": ...}.'},
    {"id": "Q10", "scope": "governed", "simple": False,
     "text": "Quelle part du chiffre d'affaires net la France représente-t-elle, en pourcentage ?"},
    {"id": "Q11", "scope": "exploratory", "simple": False,
     "text": "Combien de commandes (ni annulées ni de test) ont un premier paiement arrivé plus de 48 heures "
             "après la commande ?"},
    {"id": "Q12", "scope": "exploratory", "simple": False,
     "text": "Quel jour de la semaine compte le plus de commandes nettes ? Réponse : le jour, en français et en minuscules."},
    {"id": "Q13", "scope": "exploratory", "simple": False,
     "text": "Quel est le taux d'annulation par pays, en pourcentage des commandes (hors commandes de test) ? "
             "Réponse : dictionnaire pays -> taux."},
    {"id": "Q14", "scope": "exploratory", "simple": False,
     "text": "Quels sont les 3 produits (nom du produit) les plus vendus en quantité, du premier au troisième ? "
             "Réponse : liste de noms."},
    {"id": "Q15", "scope": "exploratory", "simple": False,
     "text": "Combien de paiements portent un remboursement partiel (remboursé strictement entre 0 et le montant payé) ?"},
]
