-- Staging: load every raw row as text, then type it. Nothing is dropped here.
CREATE OR REPLACE TABLE raw_orders AS
SELECT * FROM read_csv('data/raw/orders.csv', all_varchar = true);

CREATE OR REPLACE TABLE city_map AS
SELECT * FROM (VALUES
  ('bengaluru', 'Bengaluru'), ('bangalore', 'Bengaluru'), ('blr', 'Bengaluru'),
  ('mumbai', 'Mumbai'), ('bombay', 'Mumbai'),
  ('gurugram', 'Gurugram'), ('gurgaon', 'Gurugram'),
  ('hyderabad', 'Hyderabad'), ('hyd', 'Hyderabad')
) AS t(city_key, city);

CREATE OR REPLACE TABLE stg_orders AS
SELECT
  r.order_id,
  regexp_replace(r.order_id, '-R$', '')                         AS parent_order_id,
  r.customer_id,
  r.store_id,
  r.rider_id,
  r.city                                                        AS city_raw,
  m.city                                                        AS city,
  r.created_at                                                  AS created_at_raw,
  r.source_system,
  r.created_at LIKE '%Z'                                        AS is_utc,
  CASE WHEN r.created_at LIKE '%Z'
       THEN CAST(replace(replace(r.created_at, 'T', ' '), 'Z', '') AS TIMESTAMP) + INTERVAL 330 MINUTE
       ELSE CAST(r.created_at AS TIMESTAMP)
  END                                                           AS ts_ist,
  r.status,
  CAST(r.gmv AS DOUBLE)                                         AS gmv,
  CAST(r.discount AS DOUBLE)                                    AS discount,
  CAST(r.delivery_fee AS DOUBLE)                                AS delivery_fee,
  r.promo_code,
  CAST(r.promised_minutes AS INTEGER)                           AS promised_minutes,
  CAST(r.delivered_minutes AS DOUBLE)                           AS delivered_minutes,
  (r.is_test = 'True' OR r.customer_id = 'C_TEST_QA' OR r.order_id LIKE 'T%') AS is_test,
  r.is_test = 'True'                                            AS flag_is_test,
  r.customer_id = 'C_TEST_QA'                                   AS flag_test_customer,
  r.order_id LIKE 'T%'                                          AS flag_test_id,
  r.status = 'REFUNDED'                                         AS is_refund_row
FROM raw_orders r
LEFT JOIN city_map m ON m.city_key = lower(trim(r.city));

CREATE OR REPLACE TABLE stores AS SELECT * FROM read_csv('data/raw/stores.csv');
CREATE OR REPLACE TABLE customers AS SELECT * FROM read_csv('data/raw/customers.csv');
CREATE OR REPLACE TABLE riders AS SELECT * FROM read_csv('data/raw/riders.csv');
CREATE OR REPLACE TABLE experiment AS SELECT * FROM read_csv('data/raw/experiment_assignment.csv');
CREATE OR REPLACE TABLE rider_cost AS SELECT * FROM read_csv('data/raw/cost_rider_by_hour.csv');
CREATE OR REPLACE TABLE cost_sheet AS SELECT * FROM read_json_auto('data/raw/cost_sheet.json');
