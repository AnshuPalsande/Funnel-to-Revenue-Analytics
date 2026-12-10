-- KPI 1 : Average Delivery Days
SELECT ROUND(AVG(delivery_days), 2)::INT AS average_delivery_days
FROM orders;

-- KPI 2 : On-Time Delivery Rate
SELECT ROUND(COUNT(*) FILTER (WHERE late_days <= 0) * 100.0 / COUNT(*),2) AS on_time_delivery_rate
FROM orders;

-- KPI 3 : Late Delivery Rate
SELECT ROUND(COUNT(*) FILTER (WHERE late_days > 0) * 100.0 / COUNT(*),2) AS late_delivery_rate
FROM orders;

-- KPI 4: Average Early Delivery Days
SELECT ROUND(AVG(early_days), 2) AS avg_early_delivery_days
FROM orders;

-- KPI 5: Average Late Delivery Days
SELECT ROUND(AVG(late_days), 2) AS avg_late_delivery_days
FROM orders;

-- Delivery Status Distribution (Donut Chart)
SELECT delivery_status, COUNT(*) AS total_orders, ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS percentage
FROM orders
GROUP BY delivery_status
ORDER BY total_orders DESC;

-- Average Delivery Days by Seller State


-- Average Delivery Days by Month (Line Chart)
SELECT TO_CHAR(order_purchase_timestamp,'Mon') AS month, EXTRACT(MONTH FROM order_purchase_timestamp) AS month_no,
    ROUND(AVG(delivery_days),2)::INT AS avg_delivery_days
FROM orders
GROUP BY month, month_no
ORDER BY month_no;

-- Delivery Performance by Month (Ribbon Chart)
SELECT TO_CHAR(order_purchase_timestamp,'Mon') AS month, EXTRACT(MONTH FROM order_purchase_timestamp) AS month_no,
    delivery_status, COUNT(*) AS total_orders
FROM orders
GROUP BY month, month_no, delivery_status
ORDER BY month_no;