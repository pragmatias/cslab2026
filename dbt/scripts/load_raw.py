"""Load the generated CSV files into warehouse.raw with COPY (psycopg2), as the dbt owner role.

The raw schema is recreated at every run: the pipeline is idempotent.
"""
import os
from pathlib import Path

import psycopg2

RAW_DIR = Path(os.environ.get("CSLAB_RAW_DIR", "/data/raw"))
DDL = """
DROP SCHEMA IF EXISTS raw CASCADE;
CREATE SCHEMA raw;
CREATE TABLE raw.customers (customer_id uuid, customer_email text, country text,
  acquisition_channel text, sla_code text, created_at timestamp);
CREATE TABLE raw.products (product_id uuid, product_name text, category text,
  list_price numeric(12,2), unit_cost numeric(12,2));
CREATE TABLE raw.orders (order_id uuid, customer_id uuid, order_timestamp timestamp,
  status text, is_internal_test boolean, shipping_amount numeric(12,2));
CREATE TABLE raw.order_items (order_item_id uuid, order_id uuid, product_id uuid,
  quantity integer, unit_price numeric(12,2), unit_cost numeric(12,2));
CREATE TABLE raw.payments (payment_id uuid, order_id uuid, payment_method text,
  paid_amount numeric(12,2), refunded_amount numeric(12,2), payment_timestamp timestamp);
"""


def main() -> None:
    conn = psycopg2.connect(host=os.environ["PGHOST"], port=os.environ.get("PGPORT", "5432"),
                            dbname="warehouse", user=os.environ["DBT_USER"], password=os.environ["DBT_PASSWORD"])
    with conn, conn.cursor() as cur:
        cur.execute(DDL)
        for name in ["customers", "products", "orders", "order_items", "payments"]:
            with (RAW_DIR / f"{name}.csv").open(encoding="utf-8") as fh:
                cur.copy_expert(f"COPY raw.{name} FROM STDIN WITH (FORMAT csv, HEADER true)", fh)
            cur.execute(f"SELECT count(*) FROM raw.{name}")
            print(f"raw.{name}: {cur.fetchone()[0]} rows")
    conn.close()


if __name__ == "__main__":
    main()
