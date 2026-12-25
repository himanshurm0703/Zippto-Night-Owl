-- 1 Delivered orders, 16 weeks
SELECT count(*) AS delivered FROM d;
-- 2 Net GMV since launch (INR)
SELECT rank() OVER (ORDER BY sum(net) DESC) AS position, city, round(sum(net),2) AS net_gmv FROM post GROUP BY city ORDER BY position;
-- 3 Night share (%)
SELECT round(100*avg((band='Night')::INT),5) AS night_pct FROM post;
-- 4 AOV (INR)
SELECT band, round(avg(gmv),4) AS aov FROM post GROUP BY band ORDER BY band;
-- 5 On time (%)
SELECT band, round(100*avg(ontime),4) AS on_time_pct FROM post GROUP BY band ORDER BY band;
-- 6 Contribution per order (INR)
SELECT band, round(avg(cm),5) AS margin FROM post GROUP BY band ORDER BY band;
-- 7 Lowest night margin (INR/order)
SELECT city, round(avg(cm),5) AS margin FROM nights GROUP BY city ORDER BY avg(cm) LIMIT 1;
-- 8 Night repeat (%)
SELECT round(100*avg((orders>=2)::INT),5) AS repeat_pct FROM (SELECT customer_id,count(*) AS orders FROM nights GROUP BY customer_id);
-- 9 Refunds as share of GMV (%)
SELECT band,round(100*sum(refund)/sum(gmv),5) AS refund_pct FROM post GROUP BY band ORDER BY band;
-- 10 Duplicate records removed
SELECT count(*)-count(DISTINCT order_id) AS duplicates FROM raw;
-- 11 Raw UTC records
SELECT count(*) AS utc_rows FROM raw WHERE ends_with(created_at,'Z');
-- 12 Night frequency and lift (%)
WITH rates AS (SELECT experiment_group, count(order_id)*1.0/count(DISTINCT u.customer_id) AS rate FROM users u LEFT JOIN nights n USING(customer_id) GROUP BY experiment_group), arms AS (SELECT max(rate) FILTER (WHERE experiment_group='free_delivery') AS free, max(rate) FILTER (WHERE experiment_group='control') AS control FROM rates) SELECT free,control,100*(free/control-1) AS lift_pct FROM arms;
