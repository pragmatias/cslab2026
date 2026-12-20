select customer_id, lower(customer_email) as customer_email, country, acquisition_channel, sla_code, created_at
from {{ source('raw', 'customers') }}
