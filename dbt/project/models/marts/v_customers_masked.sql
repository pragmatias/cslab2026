{{ config(materialized='view', post_hook=[
    "ALTER VIEW {{ this }} SET (security_invoker = true)",
    "GRANT SELECT ON {{ this }} TO role_global, role_manager_fr"]) }}
-- Customers with a masked e-mail. security_invoker: the caller's RLS policies and column
-- privileges apply to dim_customers, not those of the view owner.
select customer_id, '***@redacted' as customer_email, country, acquisition_channel, sla_code, created_at
from {{ ref('dim_customers') }}
