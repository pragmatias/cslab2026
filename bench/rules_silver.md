# Règles métier de la boutique (serveur mcp-postgres, schéma silver)

Ces définitions sont les mêmes que celles du modèle Cube (`cube/model/`). La base est `warehouse`,
schéma `silver` : `stg_orders` (une ligne par commande), `stg_order_items` (une par ligne de commande),
`stg_payments` (une par paiement), `stg_customers`, `stg_products`.

- **Règle générale** : les commandes annulées (`is_cancelled`) et les commandes de test internes
  (`is_internal_test`) sont exclues de toute mesure, sauf exception écrite dans la définition de la mesure.
- **Chaque mesure vit à son grain** : le revenu de livraison au grain commande, le revenu brut et la marge
  au grain ligne de commande, les montants payés et remboursés au grain paiement. Une commande a une à
  plusieurs lignes et zéro à deux paiements.
- **Revenu de livraison** : somme de `shipping_amount` au grain commande.
- **Commande nette** : commande ni annulée ni de test interne.
- **Chiffre d'affaires net** : somme de (`paid_amount` − `refunded_amount`) au grain paiement, commandes de test internes exclues.
- **Panier moyen net** : chiffre d'affaires net divisé par le nombre de commandes nettes (ratio de sommes, jamais une moyenne de moyennes).
- **Revenu brut articles** : somme de `quantity` × `unit_price` au grain ligne de commande.
- **Taux de marge brute** : somme(revenu brut − coût) / somme(revenu brut), coût = `quantity` × `unit_cost`.
- **Client actif** (règle v1) : client ayant au moins 1 commande non annulée sur les 30 derniers jours, **commandes de test internes comprises** (exception à la règle générale). Date de référence : 2026-11-30 23:59:59.
- **Part du chiffre d'affaires net** : chiffre d'affaires net du périmètre divisé par le chiffre d'affaires net total de tous les pays.
