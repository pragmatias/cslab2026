select payment_id, order_id, payment_method, paid_amount, refunded_amount, payment_timestamp
from {{ source('raw', 'payments') }}
