#@ titre: Démo 2.2 - Pièges de jointure : trois grains, une question
#@ question: trois montants de trois grains (lignes, commandes, paiements), croisés par catégorie et moyen de paiement : la jointure naïve et Cube rendent-ils la vérité terrain ?
#@ claims: C57
#@ prérequis: ./demo.sh setup, étapes 1 à 4 (l'entrepôt) ; curl et jq sur l'hôte
#@ services: postgres, cube
#@ accès: PostgreSQL - localhost:5432, base warehouse, rôle role_global (mot de passe dans .env)
#@ accès: Cube, API REST - localhost:4000, jeton JWT signé par le conteneur de tests
#@ sortie: output/demo_2_2_fan_out.json
#@ validation: ./validate.sh 2.2

# region: start
# 1. Démarrer Cube (sans effet s'il tourne déjà)
docker compose --profile semantic up -d --wait cube
# endregion: start

# region: naive_total
# 2. Les trois totaux par la jointure naïve, sur la gold (role_global)
printf '%s\n' "SELECT sum(i.line_gross_amount) FILTER (WHERE NOT o.is_cancelled AND NOT o.is_internal_test) AS items_gross_revenue, \
         sum(o.shipping_amount)   FILTER (WHERE NOT o.is_cancelled AND NOT o.is_internal_test) AS shipping_revenue, \
         sum(p.paid_amount)       FILTER (WHERE NOT o.is_internal_test) AS collected_amount \
  FROM gold.fct_orders o \
  JOIN gold.fct_order_items i ON i.order_id = o.order_id \
  JOIN gold.fct_payments p ON p.order_id = o.order_id;" \
  | docker compose exec -T postgres sh -c 'PGPASSWORD="$PG_GLOBAL_PASSWORD" psql -h localhost -U role_global -d warehouse'
# endregion: naive_total

# region: cube_total
# 3. Les mêmes trois totaux demandés à Cube par le nom des mesures
TOKEN=$(docker compose --profile semantic run --rm -T tests python -c "import clients; print(clients.cube_token())") && \
  curl -s -G -H "Authorization: $TOKEN" http://localhost:4000/cubejs-api/v1/load \
  --data-urlencode 'query={"measures": ["commerce_metrics.items_gross_revenue", "commerce_metrics.shipping_revenue", "commerce_metrics.collected_amount"]}' \
  | jq '.data // .'
# endregion: cube_total

# region: test
# 4. Le test de la démo : les douze cellules et les trois totaux, naïf et Cube, face à la vérité terrain
docker compose --profile semantic run --rm -T tests python -m pytest -p no:cacheprovider -v tests/test_demo_2_2_fan_out.py
# endregion: test
