# Cloud Warehouse Re-run: Snowflake + BigQuery

**Snowflake | BigQuery | SQL dialect translation**

The original analysis ran in MySQL 8.0 (`sql/`). Here the same 6 tables were loaded into two cloud warehouses on their free tiers and the queries were re-run, to check that every headline number holds outside MySQL.

## Result

All 8 headline numbers match MySQL exactly in both warehouses (query `Q12` in each `01_analysis.sql`):

| Metric | MySQL | Snowflake | BigQuery |
|---|---:|---:|---:|
| Total orders | 1,250 | 1,250 | 1,250 |
| Delivered share | 81.60% | 81.60% | 81.6% |
| Delivered order value | 981,950.65 | 981,950.65 | 981,950.65 |
| Average delivered order value | 962.70 | 962.70 | 962.7 |
| Oct 2025 vs Oct 2024 | -12.89% | -12.89% | -12.89% |
| Top product revenue (Alpha Arbutin 2% Serum) | 76,549.55 | 76,549.55 | 76,549.55 |
| Alpha Arbutin est. gross margin | 50.41% | 50.41% | 50.41% |
| Skin irritation share of returns | 35.44% | 35.44% | 35.44% |

(BigQuery drops trailing zeros when it casts a number to text.)

![Snowflake KPI check](screenshots/snowflake_worksheet.jpg)
![BigQuery KPI check](screenshots/bigquery_kpi_check.jpg)

## How the data was loaded

| | Snowflake | BigQuery (sandbox) |
|---|---|---|
| Loader | `snowflake/00_load_from_github.sql` | `build_load_sql.py` writes `bigquery/00_load_raw_tables.generated.sql` |
| Method | Snowflake **Git integration**: the repo is attached as a Git repository stage and each CSV is read with `SELECT $1, $2 ... FROM @d2c_repo/branches/main/data/X.csv` | The free sandbox has no billing and no DML, so each table is built with `CREATE TABLE ... AS SELECT * FROM UNNEST(ARRAY<STRUCT<...>>[...])` |
| Analysis | `snowflake/01_analysis.sql` | `bigquery/01_analysis.sql` |

Both analysis files are the same 12 queries as `sql/02`-`sql/05`, translated per dialect.

## MySQL to warehouse translation notes

| MySQL | Snowflake | BigQuery |
|---|---|---|
| `STR_TO_DATE(x, '%d-%m-%Y')` | `TO_DATE(x, 'DD-MM-YYYY')` | `PARSE_DATE('%d-%m-%Y', x)` |
| `DATE_FORMAT(d, '%Y-%m')` | `TO_CHAR(d, 'YYYY-MM')` | `FORMAT_DATE('%Y-%m', d)` |
| `SUM(cond)` on a boolean | `COUNT_IF(cond)` | `COUNTIF(cond)` |
| `DECIMAL(10,2)` | `NUMBER(10,2)` | `NUMERIC` |
| `USE db;` | `USE SCHEMA db.schema;` | dataset-qualified names (`skincare_analytics.table`) |

## Run it yourself

**Snowflake (free trial):** open a SQL worksheet as ACCOUNTADMIN, run `snowflake/00_load_from_github.sql`, then `snowflake/01_analysis.sql`.

**BigQuery (free sandbox):**
```bash
python warehouse/build_load_sql.py
```
Paste `bigquery/00_load_raw_tables.generated.sql` into the BigQuery console and run it, then run `bigquery/01_analysis.sql`. Sandbox tables expire after 60 days.
