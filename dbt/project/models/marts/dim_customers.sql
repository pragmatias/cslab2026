{{ config(post_hook=gold_access(['customer_id', 'country', 'acquisition_channel', 'sla_code', 'created_at'])) }}
select * from {{ ref('stg_customers') }}
