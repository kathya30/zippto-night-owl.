-- Data-quality log: one row per issue, with rows affected and what was done. Every count is computed, none typed in.

CREATE OR REPLACE TABLE dq_log AS
WITH
dup_groups AS (
  SELECT order_id, count(*) AS n, count(DISTINCT source_system) AS systems
  FROM stg_no_test GROUP BY 1 HAVING count(*) > 1
),
dup_disagree AS (
  -- after city mapping and UTC->IST, do duplicate copies disagree on anything?
  SELECT count(*) AS n FROM (
    SELECT order_id FROM stg_no_test GROUP BY 1
    HAVING count(*) > 1 AND (
      count(DISTINCT city) > 1 OR count(DISTINCT ts_ist) > 1 OR count(DISTINCT gmv) > 1 OR
      count(DISTINCT discount) > 1 OR count(DISTINCT delivery_fee) > 1 OR count(DISTINCT status) > 1 OR
      count(DISTINCT customer_id) > 1 OR count(DISTINCT store_id) > 1 OR
      count(DISTINCT coalesce(delivered_minutes, -1)) > 1)
  )
),
cross_gap AS (
  -- cross-system pairs: raw clocks differ by exactly 5h30, converted clocks are identical
  SELECT count(*) AS pairs,
         count(*) FILTER (WHERE raw_gap_min = 330) AS gap_330,
         count(*) FILTER (WHERE ist_gap_min = 0)   AS gap_0
  FROM (
    SELECT order_id,
           abs(date_diff('minute',
               max(CAST(replace(replace(created_at_raw, 'T', ' '), 'Z', '') AS TIMESTAMP)),
               min(CAST(replace(replace(created_at_raw, 'T', ' '), 'Z', '') AS TIMESTAMP)))) AS raw_gap_min,
           date_diff('minute', min(ts_ist), max(ts_ist)) AS ist_gap_min
    FROM stg_no_test WHERE order_id IN (SELECT order_id FROM dup_groups WHERE systems > 1)
    GROUP BY 1
  )
),
tz_shift AS (
  -- rows whose night/day bucket would be wrong if the UTC clock were read as IST
  SELECT count(*) AS n,
         count(*) FILTER (WHERE hour(ts_ist) < 4) AS true_night_lost,
         count(*) FILTER (WHERE hour(ts_ist) >= 4) AS fake_night_added
  FROM stg_dedup
  WHERE is_utc AND NOT is_refund_row
    AND (hour(CAST(replace(replace(created_at_raw, 'T', ' '), 'Z', '') AS TIMESTAMP)) < 4) <> (hour(ts_ist) < 4)
),
refund_lag AS (
  SELECT count(*) AS n,
         round(median(date_diff('minute', o.ts_ist, r.refund_ts_ist)) / 60.0, 2) AS median_lag_h,
         count(*) FILTER (WHERE (hour(o.ts_ist) < 4) <> (hour(r.refund_ts_ist) < 4)) AS band_flips
  FROM refunds r JOIN stg_dedup o ON o.order_id = r.order_id AND NOT o.is_refund_row
)
SELECT * FROM (VALUES
 (1, 'Test orders', 'is_test=True, customer C_TEST_QA, order id T..., GMV Rs 1; all three flags agree',
     (SELECT count(*) FROM stg_orders WHERE is_test), 'Removed'),
 (2, 'Test-flag agreement', 'rows where the three test signals disagree',
     (SELECT count(*) FROM stg_orders WHERE NOT (flag_is_test = flag_test_customer AND flag_test_customer = flag_test_id)), 'None found, so no judgement call needed'),
 (3, 'Same-system duplicates', 'same order_id twice from the same source system (rows removed)',
     (SELECT CAST(coalesce(sum(n - 1), 0) AS BIGINT) FROM dup_groups WHERE systems = 1), 'Kept one row per order_id'),
 (4, 'Cross-system duplicates', 'same order logged by app (IST) and legacy_pos (UTC) (rows removed)',
     (SELECT CAST(coalesce(sum(n - 1), 0) AS BIGINT) FROM dup_groups WHERE systems > 1), 'Kept the app row'),
 (5, 'Cross-system clock check', 'cross-system pairs 5h30 apart in raw clocks and identical after +5:30',
     (SELECT gap_0 FROM cross_gap), 'Confirms legacy_pos is UTC'),
 (6, 'Duplicate copies that disagree', 'duplicate groups that differ on any value after the fixes',
     (SELECT n FROM dup_disagree), 'Dropping copies loses nothing'),
 (7, 'City spellings', 'rows whose raw city is not one of the 4 canonical names (13 raw variants)',
     (SELECT count(*) FROM stg_orders WHERE city_raw <> city), 'Mapped to 4 cities'),
 (8, 'City vs store prefix', 'cleaned rows whose city disagrees with the store city',
     (SELECT count(*) FROM stg_dedup o JOIN stores s USING (store_id) WHERE o.city <> s.city), 'None found; mapping verified'),
 (9, 'UTC timestamps', 'raw rows stamped in UTC (all legacy_pos rows, ending in Z)',
     (SELECT count(*) FROM stg_orders WHERE is_utc), 'Converted to IST (+5:30)'),
 (10, 'UTC rows that would change bucket', 'clean orders whose night/day flag flips without the fix',
     (SELECT n FROM tz_shift), 'Fixed by item 9'),
 (11, 'Refund rows', 'status REFUNDED, id <order>-R, negative GMV (after dedup)',
     (SELECT count(*) FROM refunds), 'Not orders; amount netted onto the parent order'),
 (12, 'Refund timing', 'refunds whose own timestamp falls in a different night/day bucket than the parent order',
     (SELECT band_flips FROM refund_lag), 'Refund booked at the parent order''s hour'),
 (13, 'Orphan refunds', 'refund rows with no parent order',
     (SELECT count(*) FROM refunds r LEFT JOIN orders_clean o USING (order_id) WHERE o.order_id IS NULL), 'None found'),
 (14, 'Cancelled orders', 'no delivery time, no revenue',
     (SELECT count(*) FROM orders_clean WHERE status = 'CANCELLED'), 'Kept for cancel rate; excluded from GMV and margin'),
 (15, 'Night-time rows at non-night stores', '00:00-04:00 IST rows at stores without night service (after dedup)',
     (SELECT count(*) FROM stg_dedup o JOIN stores s USING (store_id) WHERE hour(o.ts_ist) < 4 AND NOT s.night_enabled),
     'All are refund rows stamped 6h after day orders (' ||
     (SELECT count(*) FROM stg_dedup o JOIN stores s USING (store_id) WHERE hour(o.ts_ist) < 4 AND NOT s.night_enabled AND o.is_refund_row)
     || ' refund rows); fixed by item 12, 0 delivered orders left'),
 (16, 'Night-time rows before launch', '00:00-04:00 IST rows dated before 28 Sep (after dedup)',
     (SELECT count(*) FROM stg_dedup WHERE hour(ts_ist) < 4 AND ts_ist < TIMESTAMP '2026-09-28'),
     'All are refund rows (' ||
     (SELECT count(*) FROM stg_dedup WHERE hour(ts_ist) < 4 AND ts_ist < TIMESTAMP '2026-09-28' AND is_refund_row)
     || '); fixed by item 12, 0 delivered orders left'),
 (17, 'Delivered orders missing a delivery time', 'DELIVERED rows with no delivered_minutes',
     (SELECT count(*) FROM delivered WHERE delivered_minutes IS NULL), 'None found'),
 (18, 'Customers missing from experiment', 'clean orders whose customer has no experiment assignment',
     (SELECT count(*) FROM orders_clean WHERE experiment_group IS NULL), 'None found')
) t(item, issue, detail, rows_affected, action);

CREATE OR REPLACE TABLE reconciliation AS
SELECT * FROM (VALUES
 (1, 'Raw rows',                              (SELECT count(*) FROM stg_orders)),
 (2, 'minus test rows',                       -(SELECT count(*) FROM stg_orders WHERE is_test)),
 (3, 'minus duplicate rows',                  -((SELECT count(*) FROM stg_no_test) - (SELECT count(*) FROM stg_dedup))),
 (4, 'minus refund rows (netted onto orders)', -(SELECT count(*) FROM refunds)),
 (5, '= real orders',                         (SELECT count(*) FROM orders_clean)),
 (6, '  of which cancelled',                  (SELECT count(*) FROM orders_clean WHERE status = 'CANCELLED')),
 (7, '  of which delivered',                  (SELECT count(*) FROM delivered))
) t(step, label, rows);
