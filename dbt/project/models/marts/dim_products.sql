{{ config(post_hook="GRANT SELECT ON {{ this }} TO role_global, role_manager_fr, cube_reader") }}
select * from {{ ref('stg_products') }}
