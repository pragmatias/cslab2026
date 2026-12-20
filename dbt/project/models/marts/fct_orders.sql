{{ config(post_hook=gold_access(['order_id', 'customer_id', 'country', 'acquisition_channel', 'order_ts', 'order_date',
    'status', 'is_cancelled', 'is_internal_test', 'shipping_amount', 'items_gross_amount', 'line_count',
    'paid_amount', 'refunded_amount', 'payment_count', 'first_payment_ts'])) }}
-- Grain: one row per order. Line and payment amounts are summed at their own grain first.
with items as (
    select order_id, sum(line_gross_amount) as items_gross_amount,
           sum(line_cost_amount) as items_cost_amount, count(*) as line_count
    from {{ ref('stg_order_items') }} group by order_id
), pay as (
    select order_id, sum(paid_amount) as paid_amount, sum(refunded_amount) as refunded_amount,
           count(*) as payment_count, min(payment_timestamp) as first_payment_ts
    from {{ ref('stg_payments') }} group by order_id
)
select o.order_id, o.customer_id, c.country, c.acquisition_channel,
       o.order_ts, o.order_ts::date as order_date, o.status, o.is_cancelled, o.is_internal_test,
       o.shipping_amount, i.items_gross_amount, i.items_cost_amount, i.line_count,
       coalesce(p.paid_amount, 0) as paid_amount, coalesce(p.refunded_amount, 0) as refunded_amount,
       coalesce(p.payment_count, 0) as payment_count, p.first_payment_ts
from {{ ref('stg_orders') }} o
join {{ ref('stg_customers') }} c using (customer_id)
join items i using (order_id)
left join pay p using (order_id)
