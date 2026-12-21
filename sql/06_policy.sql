-- Policy model: night P&L per city per 8 weeks for each fee policy and each night-store count (1 to 4).
-- Orders per user come from the randomised groups, so the demand effect of the fee is causal.
-- "long_run" uses the control group's demand for both policies, because the free-delivery lift decays to zero by week 8.
-- Assumption, stated in the memo as the first risk: consolidated stores keep the city's night demand.

CREATE OR REPLACE TABLE policy_grid AS
WITH users AS (
  SELECT c.city, e.experiment_group, count(*) AS users
  FROM experiment e JOIN customers c USING (customer_id) GROUP BY 1, 2
),
city_users AS (SELECT city, sum(users) AS city_users FROM users GROUP BY 1),
night AS (
  SELECT city, experiment_group, count(*) AS orders, sum(margin_before_store_cost) AS vm
  FROM order_margin WHERE is_night AND since_launch GROUP BY 1, 2
),
rates AS (
  SELECT n.city, n.experiment_group, n.orders / u.users AS orders_per_user, n.vm / n.orders AS vm_per_order
  FROM night n JOIN users u USING (city, experiment_group)
),
nights AS (SELECT count(DISTINCT night_date) AS n FROM store_night_cost),
policy AS (
  SELECT * FROM (VALUES
    ('fee_25',        'as_tested', 'control',       'control'),
    ('free_delivery', 'as_tested', 'free_delivery', 'free_delivery'),
    ('fee_25',        'long_run',  'control',       'control'),
    ('free_delivery', 'long_run',  'control',       'free_delivery')
  ) t(policy, demand_case, demand_grp, margin_grp)
),
stores_opt AS (SELECT * FROM range(1, 5) t(stores))
SELECT d.city, p.policy, p.demand_case, so.stores,
       round(d.orders_per_user * cu.city_users) AS night_orders_8w,
       round(d.orders_per_user * cu.city_users / (so.stores * nt.n), 1) AS orders_per_store_night,
       round(m.vm_per_order, 2) AS vm_per_order,
       round(2300 / m.vm_per_order, 1) AS breakeven_orders_per_store_night,
       round(d.orders_per_user * cu.city_users * m.vm_per_order - so.stores * nt.n * 2300) AS night_pnl_8w
FROM policy p
JOIN rates d ON d.experiment_group = p.demand_grp
JOIN rates m ON m.experiment_group = p.margin_grp AND m.city = d.city
JOIN city_users cu ON cu.city = d.city
CROSS JOIN stores_opt so
CROSS JOIN nights nt
ORDER BY 1, 2, 3, 4;

-- Today's actual night P&L (mixed 50/50 test, 4 stores everywhere) vs the recommended plan
CREATE OR REPLACE TABLE policy_by_city AS
WITH actual AS (
  SELECT city, round(sum(cm_total)) AS actual_night_pnl_8w
  FROM ue_by_city_band WHERE band = 'Night' GROUP BY 1
),
rec AS (
  -- fee kept, as many stores as keep each one at or above break-even density (at least 1, at most 4)
  SELECT city, max(stores) AS rec_stores
  FROM policy_grid
  WHERE policy = 'fee_25' AND demand_case = 'as_tested'
    AND (orders_per_store_night >= breakeven_orders_per_store_night OR stores = 1)
  GROUP BY 1
)
SELECT a.city, a.actual_night_pnl_8w, r.rec_stores,
       g.orders_per_store_night AS rec_orders_per_store_night,
       g.night_pnl_8w AS rec_night_pnl_8w,
       g4.night_pnl_8w AS fee_25_4_stores_pnl_8w,
       f.night_pnl_8w AS free_delivery_rec_stores_long_run_pnl_8w
FROM actual a
JOIN rec r USING (city)
JOIN policy_grid g  ON g.city = a.city  AND g.policy = 'fee_25' AND g.demand_case = 'as_tested' AND g.stores = r.rec_stores
JOIN policy_grid g4 ON g4.city = a.city AND g4.policy = 'fee_25' AND g4.demand_case = 'as_tested' AND g4.stores = 4
JOIN policy_grid f  ON f.city = a.city  AND f.policy = 'free_delivery' AND f.demand_case = 'long_run' AND f.stores = r.rec_stores
ORDER BY 1;
