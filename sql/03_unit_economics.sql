-- Unit economics from cost_sheet.json and cost_rider_by_hour.csv.
-- Net revenue = 22% x (GMV - discount) + delivery fee            (cost sheet, verbatim)
-- Contribution margin = net revenue - rider cost(hour) - packaging - night store cost share
-- Night store cost: Rs 2,300 per night-enabled store, every night since launch, spread over that store-night's delivered orders.

CREATE OR REPLACE TABLE params AS
SELECT gross_margin_on_goods AS gm, packaging_cost_per_order AS pack,
       night_store_cost_per_store_per_night_inr AS store_night_cost
FROM cost_sheet;

-- Every night-enabled store x every night since launch, whether it had orders or not.
CREATE OR REPLACE TABLE store_nights AS
WITH nights AS (
  SELECT CAST(d AS DATE) AS night_date
  FROM range(DATE '2026-09-28', (SELECT max(order_date) FROM delivered) + INTERVAL 1 DAY, INTERVAL 1 DAY) t(d)
)
SELECT s.store_id, s.city, n.night_date
FROM stores s CROSS JOIN nights n
WHERE s.night_enabled;

CREATE OR REPLACE TABLE store_night_cost AS
SELECT sn.store_id, sn.city, sn.night_date,
       count(d.order_id)                       AS night_orders,
       (SELECT store_night_cost FROM params)   AS night_store_cost
FROM store_nights sn
LEFT JOIN delivered d
  ON d.store_id = sn.store_id AND d.order_date = sn.night_date AND d.is_night
GROUP BY ALL;

CREATE OR REPLACE TABLE order_margin AS
SELECT
  d.*,
  p.gm * (d.gmv - d.discount)                                     AS goods_margin,
  p.gm * (d.gmv - d.discount) + d.delivery_fee                    AS net_revenue,
  rc.rider_cost_per_order                                         AS rider_cost,
  p.pack                                                          AS packaging_cost,
  CASE WHEN d.is_night AND d.since_launch AND snc.night_orders > 0
       THEN snc.night_store_cost / snc.night_orders ELSE 0 END    AS store_cost_alloc,
  p.gm * (d.gmv - d.discount) + d.delivery_fee
    - rc.rider_cost_per_order - p.pack                            AS margin_before_store_cost,
  p.gm * (d.gmv - d.discount) + d.delivery_fee
    - rc.rider_cost_per_order - p.pack
    - CASE WHEN d.is_night AND d.since_launch AND snc.night_orders > 0
           THEN snc.night_store_cost / snc.night_orders ELSE 0 END AS contribution_margin,
  -- Sensitivities on how a refund hits margin (the cost sheet is silent on refunds)
  p.gm * d.refund_amount                                          AS refund_hit_goods_margin,
  d.refund_amount                                                 AS refund_hit_full_cash
FROM delivered d
CROSS JOIN params p
JOIN rider_cost rc ON rc.hour = d.hour_ist
LEFT JOIN store_night_cost snc
  ON snc.store_id = d.store_id AND snc.night_date = d.order_date;

-- Band summary since launch. Store cost total comes from store_night_cost so empty store-nights are counted.
CREATE OR REPLACE TABLE ue_by_band AS
SELECT hour_band,
       count(*)                                       AS orders,
       round(avg(gmv), 2)                             AS aov,
       round(avg(discount), 2)                        AS discount_per_order,
       round(avg(delivery_fee), 2)                    AS fee_per_order,
       round(avg(net_revenue), 2)                     AS net_revenue_per_order,
       round(avg(rider_cost), 2)                      AS rider_per_order,
       round(avg(packaging_cost), 2)                  AS packaging_per_order,
       round(avg(store_cost_alloc), 2)                AS store_cost_per_order,
       round(avg(contribution_margin), 2)             AS cm_per_order,
       round(sum(contribution_margin), 0)             AS cm_total
FROM order_margin WHERE since_launch
GROUP BY 1 ORDER BY min(hour_ist);

CREATE OR REPLACE TABLE ue_by_city_band AS
WITH v AS (
  SELECT city, is_night, count(*) AS orders, sum(margin_before_store_cost) AS vm
  FROM order_margin WHERE since_launch GROUP BY 1, 2
), s AS (SELECT city, sum(night_store_cost) AS sc FROM store_night_cost GROUP BY 1)
SELECT v.city, CASE WHEN v.is_night THEN 'Night' ELSE 'Day' END AS band, v.orders,
       round(v.vm / v.orders, 2) AS margin_before_store_cost,
       round((v.vm - CASE WHEN v.is_night THEN s.sc ELSE 0 END) / v.orders, 2) AS cm_per_order,
       round(v.vm - CASE WHEN v.is_night THEN s.sc ELSE 0 END, 0) AS cm_total
FROM v JOIN s USING (city) ORDER BY 1, 2 DESC;

-- Store-night density and break-even
CREATE OR REPLACE TABLE density_by_city AS
WITH vm AS (
  SELECT city, experiment_group, avg(margin_before_store_cost) AS vm_per_order
  FROM order_margin WHERE is_night AND since_launch GROUP BY 1, 2
)
SELECT snc.city,
       round(avg(snc.night_orders), 1)                AS orders_per_store_night,
       min(snc.night_orders)                          AS min_orders,
       max(snc.night_orders)                          AS max_orders,
       count(*) FILTER (WHERE snc.night_orders = 0)   AS empty_store_nights,
       round(max(vm.vm_per_order) FILTER (WHERE vm.experiment_group = 'control'), 2)       AS vm_per_order_fee25,
       round(max(vm.vm_per_order) FILTER (WHERE vm.experiment_group = 'free_delivery'), 2) AS vm_per_order_free,
       round(2300 / max(vm.vm_per_order) FILTER (WHERE vm.experiment_group = 'control'), 1)       AS breakeven_orders_fee25,
       round(2300 / max(vm.vm_per_order) FILTER (WHERE vm.experiment_group = 'free_delivery'), 1) AS breakeven_orders_free
FROM store_night_cost snc JOIN vm ON vm.city = snc.city
GROUP BY 1 ORDER BY 1;
