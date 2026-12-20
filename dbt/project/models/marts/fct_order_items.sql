{{ config(post_hook=gold_access(['order_item_id', 'order_id', 'product_id', 'category', 'country', 'order_date',
    'quantity', 'unit_price', 'line_gross_amount', 'is_cancelled', 'is_internal_test'])) }}
-- Grain: one row per order line; order flags and the product category are copied onto the line.
select i.order_item_id, i.order_id, i.product_id, p.category, o.country, o.order_date,
       i.quantity, i.unit_price, i.unit_cost, i.line_gross_amount, i.line_cost_amount,
       o.is_cancelled, o.is_internal_test
from {{ ref('stg_order_items') }} i
join {{ ref('stg_products') }} p using (product_id)
join {{ ref('fct_orders') }} o using (order_id)
