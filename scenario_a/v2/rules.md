# Règles métier (scénario A)

## active_customers v2

Client actif : au moins 2 commandes distinctes non annulées sur les 90 derniers jours, net payé − remboursé > 0, hors commandes de test internes. Date de référence : 2026-11-30 23:59:59.

```sql
SELECT count(*) AS active_customers FROM (
  SELECT customer_id FROM gold.fct_orders
  WHERE NOT is_cancelled AND NOT is_internal_test
    AND order_ts > TIMESTAMP '2026-11-30 23:59:59' - INTERVAL '90 days' AND order_ts <= TIMESTAMP '2026-11-30 23:59:59'
  GROUP BY customer_id
  HAVING count(*) >= 2 AND sum(paid_amount - refunded_amount) > 0
) t
```
