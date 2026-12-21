-- The 12 business questions. Each block starts with "-- @Qn: title" so src/questions.py can run it and save the result.
-- All answers use cleaned, delivered orders (view `delivered`). Night = 00:00-04:00 IST. Since launch = ts_ist >= 2026-09-28 00:00.

-- @Q1: Delivered orders after cleaning (all 16 weeks)
SELECT count(*) AS delivered_orders FROM delivered;

-- @Q2: Net GMV (GMV minus refunds) by city since launch, ranked
SELECT rank() OVER (ORDER BY sum(gmv - refund_amount) DESC) AS rank,
       city,
       round(sum(gmv), 2)                 AS gmv,
       round(sum(refund_amount), 2)       AS refunds,
       round(sum(gmv - refund_amount), 2) AS net_gmv
FROM delivered WHERE since_launch
GROUP BY city ORDER BY rank;

-- @Q3: Share of orders since launch that are night orders (%)
SELECT count(*) FILTER (WHERE is_night) AS night_orders,
       count(*) AS all_orders,
       round(100.0 * count(*) FILTER (WHERE is_night) / count(*), 2) AS night_share_pct
FROM delivered WHERE since_launch;

-- @Q4: Average order value (GMV) of night and day orders since launch
SELECT CASE WHEN is_night THEN 'Night' ELSE 'Day' END AS band,
       count(*) AS orders,
       round(avg(gmv), 2) AS aov
FROM delivered WHERE since_launch
GROUP BY 1 ORDER BY 1 DESC;

-- @Q5: On-time % (delivered within the promised minutes) for night and day orders since launch
SELECT CASE WHEN is_night THEN 'Night' ELSE 'Day' END AS band,
       count(*) AS orders,
       round(100.0 * avg(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END), 2) AS on_time_pct
FROM delivered WHERE since_launch
GROUP BY 1 ORDER BY 1 DESC;

-- @Q6: Contribution margin per order, night and day, since launch (incl. store-nights with no orders)
-- Net revenue = 22% x (GMV - discount) + delivery fee (cost sheet). Store cost total is taken from every
-- night-enabled store-night since launch, so a store-night with zero orders would still be charged.
WITH variable AS (
  SELECT is_night, count(*) AS orders, sum(margin_before_store_cost) AS variable_margin
  FROM order_margin WHERE since_launch GROUP BY 1
), store AS (
  SELECT sum(night_store_cost) AS total_store_cost, count(*) AS store_nights,
         count(*) FILTER (WHERE night_orders = 0) AS empty_store_nights
  FROM store_night_cost
)
SELECT CASE WHEN v.is_night THEN 'Night' ELSE 'Day' END AS band,
       v.orders,
       round(v.variable_margin / v.orders, 2) AS margin_before_store_cost,
       CASE WHEN v.is_night THEN s.store_nights ELSE 0 END AS store_nights,
       CASE WHEN v.is_night THEN s.empty_store_nights ELSE 0 END AS empty_store_nights,
       CASE WHEN v.is_night THEN s.total_store_cost ELSE 0 END AS store_cost,
       round((v.variable_margin - CASE WHEN v.is_night THEN s.total_store_cost ELSE 0 END) / v.orders, 2) AS cm_per_order,
       round(v.variable_margin - CASE WHEN v.is_night THEN s.total_store_cost ELSE 0 END, 0) AS cm_total
FROM variable v CROSS JOIN store s ORDER BY 1 DESC;

-- @Q7: City with the most negative contribution margin per night order (since launch)
WITH variable AS (
  SELECT city, count(*) AS night_orders, sum(margin_before_store_cost) AS variable_margin
  FROM order_margin WHERE is_night AND since_launch GROUP BY 1
), store AS (
  SELECT city, sum(night_store_cost) AS store_cost FROM store_night_cost GROUP BY 1
)
SELECT rank() OVER (ORDER BY (v.variable_margin - s.store_cost) / v.night_orders) AS rank,
       v.city, v.night_orders,
       round((v.variable_margin - s.store_cost) / v.night_orders, 2) AS cm_per_night_order
FROM variable v JOIN store s USING (city) ORDER BY rank;

-- @Q8: Night repeat rate: of customers with a night order since launch, % with 2 or more
WITH per_customer AS (
  SELECT customer_id, count(*) AS night_orders
  FROM delivered WHERE is_night AND since_launch GROUP BY 1
)
SELECT count(*) AS night_customers,
       count(*) FILTER (WHERE night_orders >= 2) AS repeat_customers,
       round(100.0 * count(*) FILTER (WHERE night_orders >= 2) / count(*), 2) AS night_repeat_rate_pct
FROM per_customer;

-- @Q9: Refund rate (refunded GMV as % of GMV), night and day, since launch
SELECT CASE WHEN is_night THEN 'Night' ELSE 'Day' END AS band,
       round(sum(refund_amount), 2) AS refunded_gmv,
       round(sum(gmv), 2) AS gmv,
       round(100.0 * sum(refund_amount) / sum(gmv), 2) AS refund_rate_pct,
       round(100.0 * avg(CASE WHEN refund_amount > 0 THEN 1 ELSE 0 END), 2) AS orders_refunded_pct
FROM delivered WHERE since_launch
GROUP BY 1 ORDER BY 1 DESC;

-- @Q10: Duplicate order rows removed
WITH groups AS (
  SELECT order_id, count(*) AS n, count(DISTINCT source_system) AS systems,
         bool_or(is_refund_row) AS is_refund
  FROM stg_no_test GROUP BY 1 HAVING count(*) > 1
)
SELECT CAST(sum(n - 1) AS BIGINT) AS duplicate_rows_removed,
       CAST(sum(n - 1) FILTER (WHERE systems = 1) AS BIGINT) AS same_system,
       CAST(sum(n - 1) FILTER (WHERE systems > 1) AS BIGINT) AS cross_system,
       CAST(sum(n - 1) FILTER (WHERE is_refund) AS BIGINT)   AS of_which_refund_rows,
       (SELECT count(*) FROM stg_no_test) - (SELECT count(*) FROM stg_dedup) AS check_rows_before_minus_after,
       (SELECT count(*) - count(DISTINCT order_id) FROM stg_orders) AS duplicate_rows_incl_test
FROM groups;

-- @Q11: Raw rows with timestamps in UTC
SELECT count(*) FILTER (WHERE is_utc) AS utc_rows,
       count(*) AS raw_rows,
       count(*) FILTER (WHERE is_utc AND NOT is_test) AS utc_rows_excluding_test,
       count(*) FILTER (WHERE is_utc AND source_system <> 'legacy_pos') AS utc_rows_not_legacy
FROM stg_orders;

-- @Q12: Experiment: night orders per assigned user since launch, by group, and % lift
WITH users AS (
  SELECT experiment_group, count(*) AS assigned_users FROM experiment GROUP BY 1
), night AS (
  SELECT experiment_group, count(*) AS night_orders
  FROM delivered WHERE is_night AND since_launch GROUP BY 1
), rates AS (
  SELECT u.experiment_group, u.assigned_users, coalesce(n.night_orders, 0) AS night_orders,
         coalesce(n.night_orders, 0) / u.assigned_users AS per_user
  FROM users u LEFT JOIN night n USING (experiment_group)
)
SELECT experiment_group, assigned_users, night_orders,
       round(per_user, 4) AS night_orders_per_user,
       round(100 * (per_user / (SELECT per_user FROM rates WHERE experiment_group = 'control') - 1), 2) AS lift_vs_control_pct
FROM rates ORDER BY experiment_group;

-- @Q6b: Sensitivity for Q6: how much the refund treatment moves night and day margin
SELECT CASE WHEN is_night THEN 'Night' ELSE 'Day' END AS band,
       round(avg(contribution_margin), 2) AS cm_cost_sheet,
       round(avg(contribution_margin - refund_hit_goods_margin), 2) AS cm_refund_lowers_goods_margin,
       round(avg(contribution_margin - refund_hit_full_cash), 2) AS cm_refund_full_cash_loss
FROM order_margin WHERE since_launch
GROUP BY 1 ORDER BY 1 DESC;
