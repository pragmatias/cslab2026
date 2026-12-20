select order_id, customer_id, order_timestamp as order_ts, status,
       status = 'cancelled' as is_cancelled, is_internal_test, shipping_amount
from {{ source('raw', 'orders') }}
