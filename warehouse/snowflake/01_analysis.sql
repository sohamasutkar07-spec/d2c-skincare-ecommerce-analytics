/* D2C Skincare analytics | Snowflake SQL
Port of sql/02-05 (MySQL). Run after 00_load_from_github.sql. */
USE DATABASE SKINCARE_ANALYTICS;
USE SCHEMA RAW;

/* ---------- 1. Clean tables (sql/02) ---------- */
CREATE OR REPLACE TABLE customers_clean AS
SELECT TRIM(customer_id) AS customer_id, TRIM(customer_name) AS customer_name,
       TRIM(city) AS city, TRIM(state) AS state, TRIM(gender) AS gender,
       TRIM(age_group) AS age_group, TO_DATE(TRIM(signup_date), 'DD-MM-YYYY') AS signup_date,
       TRIM(acquisition_channel) AS acquisition_channel
FROM customer_raw;

CREATE OR REPLACE TABLE orders_clean AS
SELECT TRIM(order_id) AS order_id, TRIM(customer_id) AS customer_id,
       TO_DATE(TRIM(order_date), 'DD-MM-YYYY') AS order_date, TRIM(order_status) AS order_status,
       TRIM(payment_method) AS payment_method, TRIM(sales_channel) AS sales_channel,
       gross_amount, discount_amount, shipping_fee, final_amount,
       TRY_TO_DATE(NULLIF(TRIM(delivered_date), ''), 'DD-MM-YYYY') AS delivered_date
FROM orders_raw;

/* Q01 Row counts. Expected 500 / 1250 / 28 / 2042 / 79 / 494 */
SELECT
  (SELECT COUNT(*) FROM customers_clean) AS customers,
  (SELECT COUNT(*) FROM orders_clean)    AS orders,
  (SELECT COUNT(*) FROM products_raw)    AS products,
  (SELECT COUNT(*) FROM order_items_raw) AS order_items,
  (SELECT COUNT(*) FROM returns_raw)     AS returns,
  (SELECT COUNT(*) FROM reviews_raw)     AS reviews;

/* Q02 Reconciliation for delivered orders. Expected 1020, 0, 0, 0 */
WITH item_totals AS (
  SELECT order_id, SUM(item_total) AS item_total_sum
  FROM order_items_raw GROUP BY order_id
)
SELECT
  COUNT(*) AS delivered_orders,
  COUNT_IF(it.order_id IS NULL) AS orders_without_items,
  COUNT_IF(ABS(o.gross_amount - it.item_total_sum) > 0.01) AS merchandise_total_mismatches,
  COUNT_IF(ABS(o.final_amount - (o.gross_amount + o.shipping_fee)) > 0.01) AS final_amount_mismatches
FROM orders_clean AS o
LEFT JOIN item_totals AS it ON o.order_id = it.order_id
WHERE o.order_status = 'Delivered';

/* ---------- 2. Sales and orders (sql/03) ---------- */
/* Q03 Orders by status with share. Expected Delivered 1020 (81.60%) */
SELECT order_status, COUNT(*) AS total_order,
       ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS percentage_of_order
FROM orders_clean
GROUP BY order_status
ORDER BY total_order DESC;

/* Q04 Delivered order value and AOV. Expected 981950.65 and 962.70 */
SELECT SUM(final_amount) AS total_amount, ROUND(AVG(final_amount), 2) AS average_amount
FROM orders_clean
WHERE order_status = 'Delivered';

/* Q05 Monthly delivered order value */
SELECT TO_CHAR(order_date, 'YYYY-MM') AS sales_month, COUNT(*) AS delivered_order,
       ROUND(SUM(final_amount), 2) AS monthly_revenue
FROM orders_clean
WHERE order_status = 'Delivered'
GROUP BY sales_month
ORDER BY sales_month DESC;

/* Q06 October YoY. Expected 75502.25 -> 65772.75, -12.89% */
SELECT
  ROUND(SUM(CASE WHEN TO_CHAR(order_date, 'YYYY-MM') = '2024-10' THEN final_amount ELSE 0 END), 2) AS revenue_oct_2024,
  ROUND(SUM(CASE WHEN TO_CHAR(order_date, 'YYYY-MM') = '2025-10' THEN final_amount ELSE 0 END), 2) AS revenue_oct_2025,
  ROUND((SUM(CASE WHEN TO_CHAR(order_date, 'YYYY-MM') = '2025-10' THEN final_amount ELSE 0 END)
       - SUM(CASE WHEN TO_CHAR(order_date, 'YYYY-MM') = '2024-10' THEN final_amount ELSE 0 END))
       / NULLIF(SUM(CASE WHEN TO_CHAR(order_date, 'YYYY-MM') = '2024-10' THEN final_amount ELSE 0 END), 0) * 100, 2) AS revenue_change_pct
FROM orders_clean
WHERE order_status = 'Delivered';

/* ---------- 3. Product performance (sql/04) ---------- */
/* Q07 Top 10 products by delivered merchandise revenue. Expected #1 Alpha Arbutin 2% Serum 76549.55 */
SELECT p.product_id, p.product_name,
       ROUND(SUM(oi.item_total), 2) AS product_revenue,
       ROUND(SUM(oi.item_total) * 100.0 / NULLIF(SUM(SUM(oi.item_total)) OVER (), 0), 2) AS revenue_contribution_pct
FROM order_items_raw AS oi
JOIN orders_clean AS o ON oi.order_id = o.order_id
JOIN products_raw AS p ON oi.product_id = p.product_id
WHERE o.order_status = 'Delivered'
GROUP BY p.product_id, p.product_name
ORDER BY product_revenue DESC
LIMIT 10;

/* Q08 Top 10 products by estimated gross profit. Expected Alpha Arbutin 38589.55 at 50.41% */
SELECT p.product_id, p.product_name,
       ROUND(SUM(oi.item_total), 2) AS product_revenue,
       ROUND(SUM(oi.quantity * p.cost_price), 2) AS estimated_cogs,
       ROUND(SUM(oi.item_total) - SUM(oi.quantity * p.cost_price), 2) AS estimated_gross_profit,
       ROUND((SUM(oi.item_total) - SUM(oi.quantity * p.cost_price)) * 100.0
             / NULLIF(SUM(oi.item_total), 0), 2) AS estimated_gross_margin_pct
FROM order_items_raw AS oi
JOIN orders_clean AS o ON oi.order_id = o.order_id
JOIN products_raw AS p ON oi.product_id = p.product_id
WHERE o.order_status = 'Delivered'
GROUP BY p.product_id, p.product_name
ORDER BY estimated_gross_profit DESC
LIMIT 10;

/* ---------- 4. Returns and reviews (sql/05) ---------- */
/* Q09 Return reasons. Expected Skin irritation 28 (35.44%) */
SELECT return_reason, COUNT(*) AS total_returns,
       ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS percentage_of_returns
FROM returns_raw
GROUP BY return_reason
ORDER BY total_returns DESC;

/* Q10 Recorded resolution status */
SELECT refund_status, COUNT(*) AS total_returns,
       ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS percentage_of_returns
FROM returns_raw
GROUP BY refund_status
ORDER BY total_returns DESC;

/* Q11 Product ratings, at least 5 reviews. Expected lowest Body Wash 3.25, highest Vitamin B5 4.50 */
SELECT p.product_id, p.product_name, p.category,
       COUNT(r.review_id) AS review_count, ROUND(AVG(r.rating), 2) AS average_rating
FROM reviews_raw AS r
JOIN products_raw AS p ON r.product_id = p.product_id
GROUP BY p.product_id, p.product_name, p.category
HAVING COUNT(r.review_id) >= 5
ORDER BY average_rating ASC, review_count DESC;

/* Q12 One-screen KPI check: every headline number from the MySQL project, recomputed here. */
WITH d AS (SELECT * FROM orders_clean WHERE order_status = 'Delivered'),
prod AS (
  SELECT p.product_name, SUM(oi.item_total) AS rev, SUM(oi.item_total) - SUM(oi.quantity * p.cost_price) AS gp
  FROM order_items_raw oi JOIN d ON oi.order_id = d.order_id JOIN products_raw p ON oi.product_id = p.product_id
  GROUP BY p.product_name
),
oct AS (
  SELECT SUM(CASE WHEN TO_CHAR(order_date, 'YYYY-MM') = '2024-10' THEN final_amount END) AS o24,
         SUM(CASE WHEN TO_CHAR(order_date, 'YYYY-MM') = '2025-10' THEN final_amount END) AS o25 FROM d
)
SELECT 1 AS n, 'Total orders' AS metric, CAST((SELECT COUNT(*) FROM orders_clean) AS VARCHAR) AS value, '1250' AS mysql_result
UNION ALL SELECT 2, 'Delivered share %', CAST(ROUND((SELECT COUNT(*) FROM d) * 100.0 / (SELECT COUNT(*) FROM orders_clean), 2) AS VARCHAR), '81.60'
UNION ALL SELECT 3, 'Delivered order value', CAST((SELECT SUM(final_amount) FROM d) AS VARCHAR), '981950.65'
UNION ALL SELECT 4, 'Average delivered order value', CAST((SELECT ROUND(AVG(final_amount), 2) FROM d) AS VARCHAR), '962.70'
UNION ALL SELECT 5, 'Oct 2025 vs Oct 2024 %', CAST((SELECT ROUND((o25 - o24) / o24 * 100, 2) FROM oct) AS VARCHAR), '-12.89'
UNION ALL SELECT 6, 'Top product revenue (Alpha Arbutin)', CAST((SELECT ROUND(MAX(rev), 2) FROM prod) AS VARCHAR), '76549.55'
UNION ALL SELECT 7, 'Alpha Arbutin est. gross margin %', CAST((SELECT ROUND(gp * 100 / rev, 2) FROM prod ORDER BY rev DESC LIMIT 1) AS VARCHAR), '50.41'
UNION ALL SELECT 8, 'Skin irritation share of returns %', CAST((SELECT ROUND(COUNT_IF(return_reason = 'Skin irritation') * 100.0 / COUNT(*), 2) FROM returns_raw) AS VARCHAR), '35.44'
ORDER BY n;
