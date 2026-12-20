-- Day calendar that dbt requires as soon as an Ossie document (osi/) defines metrics. Not read by Cube.
select d::date as date_day
from generate_series('2020-01-01'::date, '2030-12-31'::date, interval '1 day') as d
