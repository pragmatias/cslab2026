{{ config(post_hook=gold_access(['order_date', 'country', 'acquisition_channel', 'category', 'items_gross_revenue', 'gross_margin_pct'])) }}
-- Daily gold table, grain: day x country x acquisition channel x category (lines of orders neither cancelled nor internal tests).
select l.order_date, l.country, o.acquisition_channel, l.category,
       sum(l.line_gross_amount) as items_gross_revenue,
       sum(l.line_cost_amount)  as items_cost,
       round(sum(l.line_gross_amount - l.line_cost_amount) / nullif(sum(l.line_gross_amount), 0), 4) as gross_margin_pct
from {{ ref('fct_order_items') }} l
join {{ ref('fct_orders') }} o using (order_id)
where not l.is_cancelled and not l.is_internal_test
group by l.order_date, l.country, o.acquisition_channel, l.category
