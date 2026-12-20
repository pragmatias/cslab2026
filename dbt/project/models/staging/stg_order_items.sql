select order_item_id, order_id, product_id, quantity, unit_price, unit_cost,
       quantity * unit_price as line_gross_amount,
       quantity * unit_cost  as line_cost_amount
from {{ source('raw', 'order_items') }}
