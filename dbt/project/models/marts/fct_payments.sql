{{ config(post_hook=gold_access()) }}
-- Grain: one row per payment (1:M with orders).
select p.payment_id, p.order_id, o.country, o.order_date, p.payment_method,
       p.paid_amount, p.refunded_amount, p.payment_timestamp, o.is_cancelled, o.is_internal_test
from {{ ref('stg_payments') }} p
join {{ ref('fct_orders') }} o using (order_id)
