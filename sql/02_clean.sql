-- Cleaning. Order of steps: tests out, duplicates out, refunds pulled aside and netted onto their parent order.

-- Step 1: test orders (is_test flag, QA customer and T-prefixed id all agree).
CREATE OR REPLACE TABLE stg_no_test AS
SELECT * FROM stg_orders WHERE NOT is_test;

-- Step 2: duplicates. Same order_id twice, either from the same system or logged by both app (IST) and legacy_pos (UTC).
-- Keep one row per order_id, preferring the app row (native IST timestamp).
CREATE OR REPLACE TABLE stg_dedup AS
SELECT * EXCLUDE (rn) FROM (
  SELECT *, row_number() OVER (
    PARTITION BY order_id
    ORDER BY CASE source_system WHEN 'app' THEN 0 ELSE 1 END, created_at_raw
  ) AS rn
  FROM stg_no_test
) WHERE rn = 1;

-- Step 3: refunds are not orders. They are negative rows with id <order_id>-R, stamped about 6 hours after the order.
CREATE OR REPLACE TABLE refunds AS
SELECT parent_order_id AS order_id, -gmv AS refund_amount, ts_ist AS refund_ts_ist
FROM stg_dedup WHERE is_refund_row;

-- Step 4: one row per real order, refund netted on, refund booked at the parent's hour.
CREATE OR REPLACE TABLE orders_clean AS
SELECT
  o.order_id,
  o.customer_id,
  o.store_id,
  o.rider_id,
  o.city,
  o.source_system,
  o.ts_ist,
  CAST(o.ts_ist AS DATE)                                          AS order_date,
  hour(o.ts_ist)                                                  AS hour_ist,
  hour(o.ts_ist) < 4                                              AS is_night,
  o.ts_ist >= TIMESTAMP '2026-09-28 00:00:00'                     AS since_launch,
  CAST(floor(date_diff('day', DATE '2026-08-03', CAST(o.ts_ist AS DATE)) / 7) + 1 AS INTEGER) AS week_no,
  CASE
    WHEN hour(o.ts_ist) < 4  THEN 'Night 00-04'
    WHEN hour(o.ts_ist) < 6  THEN 'Dawn 04-06'
    WHEN hour(o.ts_ist) < 12 THEN 'Morning 06-12'
    WHEN hour(o.ts_ist) < 17 THEN 'Afternoon 12-17'
    WHEN hour(o.ts_ist) < 22 THEN 'Evening 17-22'
    ELSE 'Late 22-24'
  END                                                             AS hour_band,
  o.status,
  o.gmv,
  o.discount,
  o.delivery_fee,
  o.promo_code,
  o.promised_minutes,
  o.delivered_minutes,
  coalesce(r.refund_amount, 0)                                    AS refund_amount,
  r.refund_amount IS NOT NULL                                     AS was_refunded,
  e.experiment_group,
  s.night_enabled
FROM stg_dedup o
LEFT JOIN refunds r     ON r.order_id = o.order_id
LEFT JOIN experiment e  ON e.customer_id = o.customer_id
LEFT JOIN stores s      ON s.store_id = o.store_id
WHERE NOT o.is_refund_row;

CREATE OR REPLACE VIEW delivered AS
SELECT * FROM orders_clean WHERE status = 'DELIVERED';
