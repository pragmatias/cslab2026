#@ titre: Démo 4.1 - La jointure naïve, mesurée
#@ question: avant toute session d'agent, le protocole du banc tient-il : quinze questions, une vérité terrain chacune, un SQL de référence exact là où le SQL brut doit réussir, et une jointure naïve fausse sur Q09 ?
#@ claims: C64 (le protocole ; les sessions sont la Démo 4.4)
#@ prérequis: ./demo.sh setup, étapes 1 à 4 (l'entrepôt)
#@ services: postgres
#@ accès: PostgreSQL - localhost:5432, base warehouse - role_global, mot de passe dans .env ; les questions - bench/questions.py
#@ sortie: output/demo_4_1_protocol.json
#@ validation: ./validate.sh 4.1

# region: naive_join
# 1. La jointure naïve de Q09 (CA net du canal paid_search), écrite sans tenir compte des grains, sur la gold
printf '%s\n' "select sum(p.paid_amount - p.refunded_amount) as net_revenue_paid_search \
  from gold.fct_orders o join gold.fct_order_items i using (order_id) join gold.fct_payments p using (order_id) \
  where o.acquisition_channel = 'paid_search' and not o.is_internal_test;" \
  | docker compose exec -T postgres sh -c 'PGPASSWORD="$PG_GLOBAL_PASSWORD" psql -h localhost -U role_global -d warehouse'
# endregion: naive_join

# region: test
# 2. Le test de la démo : questions, vérité terrain, SQL de référence et jointure naïve
docker compose --profile data run --rm -T tests python -m pytest -p no:cacheprovider -v tests/test_demo_4_1_protocol.py
# endregion: test

# region: result
# 3. La jointure naïve face à la vérité terrain, telle que le test l'a écrite
jq '.naive_join_Q09' output/demo_4_1_protocol.json
# endregion: result
