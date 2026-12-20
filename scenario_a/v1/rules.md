# Règles métier (scénario A)

## active_customers v1

Client actif : au moins 1 commande non annulée sur les 30 derniers jours. Date de référence : 2026-11-30 23:59:59.

```sql
SELECT count(*) AS active_customers FROM (
  SELECT customer_id FROM gold.fct_orders
  WHERE NOT is_cancelled
    AND order_ts > TIMESTAMP '2026-11-30 23:59:59' - INTERVAL '30 days' AND order_ts <= TIMESTAMP '2026-11-30 23:59:59'
  GROUP BY customer_id
  HAVING count(*) >= 1
) t
```
