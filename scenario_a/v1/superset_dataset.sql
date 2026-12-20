-- active_customers v1
SELECT count(*) AS active_customers FROM (
  SELECT customer_id FROM gold.fct_orders
  WHERE NOT is_cancelled
    AND order_ts > TIMESTAMP '2026-11-30 23:59:59' - INTERVAL '30 days' AND order_ts <= TIMESTAMP '2026-11-30 23:59:59'
  GROUP BY customer_id
  HAVING count(*) >= 1
) t
