/* D2C Skincare analytics | Snowflake
Load the 6 raw CSVs straight from this public GitHub repo using Snowflake's
Git integration (no local upload, no cloud bucket).
Run as ACCOUNTADMIN (or a role that can create integrations), then run 01_analysis.sql. */

CREATE DATABASE IF NOT EXISTS SKINCARE_ANALYTICS;
CREATE SCHEMA IF NOT EXISTS SKINCARE_ANALYTICS.RAW;
USE SCHEMA SKINCARE_ANALYTICS.RAW;

CREATE OR REPLACE API INTEGRATION github_public_api
  API_PROVIDER = git_https_api
  API_ALLOWED_PREFIXES = ('https://github.com/sohamasutkar07-spec')
  ENABLED = TRUE;

CREATE OR REPLACE GIT REPOSITORY d2c_repo
  API_INTEGRATION = github_public_api
  ORIGIN = 'https://github.com/sohamasutkar07-spec/d2c-skincare-ecommerce-analytics.git';

ALTER GIT REPOSITORY d2c_repo FETCH;
LS @d2c_repo/branches/main/data/;

CREATE OR REPLACE FILE FORMAT csv_header
  TYPE = CSV SKIP_HEADER = 1 FIELD_OPTIONALLY_ENCLOSED_BY = '"' TRIM_SPACE = TRUE EMPTY_FIELD_AS_NULL = TRUE;

/* Raw tables mirror sql/01_create_staging_tables.sql: dates stay as DD-MM-YYYY text. */
CREATE OR REPLACE TABLE customer_raw AS
SELECT $1::VARCHAR customer_id, $2::VARCHAR customer_name, $3::VARCHAR city, $4::VARCHAR state,
       $5::VARCHAR gender, $6::VARCHAR age_group, $7::VARCHAR signup_date, $8::VARCHAR acquisition_channel
FROM @d2c_repo/branches/main/data/Customers.csv (FILE_FORMAT => 'csv_header');

CREATE OR REPLACE TABLE orders_raw AS
SELECT $1::VARCHAR order_id, $2::VARCHAR customer_id, $3::VARCHAR order_date, $4::VARCHAR order_status,
       $5::VARCHAR payment_method, $6::VARCHAR sales_channel, $7::NUMBER(10,2) gross_amount,
       $8::NUMBER(10,2) discount_amount, $9::NUMBER(10,2) shipping_fee, $10::NUMBER(10,2) final_amount,
       $11::VARCHAR delivered_date
FROM @d2c_repo/branches/main/data/Orders.csv (FILE_FORMAT => 'csv_header');

CREATE OR REPLACE TABLE products_raw AS
SELECT $1::VARCHAR product_id, $2::VARCHAR product_name, $3::VARCHAR category, $4::VARCHAR concern,
       $5::VARCHAR skin_type, $6::VARCHAR key_ingredient, $7::VARCHAR size, $8::NUMBER(10,2) mrp,
       $9::NUMBER(10,2) cost_price, $10::INTEGER stock_qty, $11::VARCHAR launch_date
FROM @d2c_repo/branches/main/data/Products.csv (FILE_FORMAT => 'csv_header');

CREATE OR REPLACE TABLE order_items_raw AS
SELECT $1::VARCHAR order_item_id, $2::VARCHAR order_id, $3::VARCHAR product_id, $4::INTEGER quantity,
       $5::NUMBER(10,2) unit_price, $6::NUMBER(10,2) discount_pct, $7::NUMBER(10,2) item_total
FROM @d2c_repo/branches/main/data/Order_Items.csv (FILE_FORMAT => 'csv_header');

CREATE OR REPLACE TABLE returns_raw AS
SELECT $1::VARCHAR return_id, $2::VARCHAR order_id, $3::VARCHAR product_id, $4::VARCHAR return_date,
       $5::VARCHAR return_reason, $6::VARCHAR refund_status
FROM @d2c_repo/branches/main/data/Returns.csv (FILE_FORMAT => 'csv_header');

CREATE OR REPLACE TABLE reviews_raw AS
SELECT $1::VARCHAR review_id, $2::VARCHAR customer_id, $3::VARCHAR product_id, $4::VARCHAR order_id,
       $5::INTEGER rating, $6::VARCHAR review_date
FROM @d2c_repo/branches/main/data/Reviews.csv (FILE_FORMAT => 'csv_header');

/* Row counts. Expected 500 / 1250 / 28 / 2042 / 79 / 494 */
SELECT 'customer_raw' t, COUNT(*) n FROM customer_raw UNION ALL
SELECT 'orders_raw', COUNT(*) FROM orders_raw UNION ALL
SELECT 'products_raw', COUNT(*) FROM products_raw UNION ALL
SELECT 'order_items_raw', COUNT(*) FROM order_items_raw UNION ALL
SELECT 'returns_raw', COUNT(*) FROM returns_raw UNION ALL
SELECT 'reviews_raw', COUNT(*) FROM reviews_raw;
