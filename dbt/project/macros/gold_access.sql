{#
  Post-hook of every gold table that carries a `country` column (scenario A security).
  RLS: role_global and cube_reader see every row, role_manager_fr sees FR only.
  manager_columns: the column list granted to role_manager_fr (none = every column).
#}
-- region: gold_access
{% macro gold_access(manager_columns=none) %}
ALTER TABLE {{ this }} ENABLE ROW LEVEL SECURITY;
CREATE POLICY all_countries ON {{ this }} FOR SELECT TO role_global, cube_reader USING (true);
CREATE POLICY manager_fr ON {{ this }} FOR SELECT TO role_manager_fr USING (country = 'FR');
GRANT SELECT ON {{ this }} TO role_global, cube_reader;
{% if manager_columns is none -%}
GRANT SELECT ON {{ this }} TO role_manager_fr;
{%- else -%}
GRANT SELECT ({{ manager_columns | join(', ') }}) ON {{ this }} TO role_manager_fr;
{%- endif %}
{% endmacro %}
-- endregion: gold_access
