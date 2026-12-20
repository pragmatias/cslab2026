{{ config(post_hook=gold_access(['order_date', 'country', 'acquisition_channel', 'net_orders', 'net_revenue', 'aov_net'])) }}
-- region: daily_sales
-- Daily gold table, grain: day x country x acquisition channel. The ratios are computed per row:
-- they are right for that row, and wrong as soon as a tool averages them over several rows.
select order_date, country, acquisition_channel,
       count(*) filter (where not is_cancelled and not is_internal_test)            as net_orders,
       sum(paid_amount - refunded_amount) filter (where not is_internal_test)       as net_revenue,
       round(sum(paid_amount - refunded_amount) filter (where not is_internal_test)
             / nullif(count(*) filter (where not is_cancelled and not is_internal_test), 0), 2) as aov_net,
       sum(items_gross_amount) filter (where not is_cancelled and not is_internal_test)                      as items_gross_revenue,
       sum(items_cost_amount)  filter (where not is_cancelled and not is_internal_test)                      as items_cost,
       round((sum(items_gross_amount - items_cost_amount) filter (where not is_cancelled and not is_internal_test))
             / nullif(sum(items_gross_amount) filter (where not is_cancelled and not is_internal_test), 0), 4) as gross_margin_pct
from {{ ref('fct_orders') }}
group by order_date, country, acquisition_channel
-- endregion: daily_sales
