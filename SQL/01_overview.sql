-- KPI 1 : Total Revenue
SELECT ROUND(SUM(payment_value),2) AS total_revenue
FROM order_payments;

-- KPI 2 : Total Orders
SELECT COUNT(DISTINCT order_id) AS total_orders
FROM orders;

-- KPI 3 : Average Order Value
SELECT ROUND(SUM(payment_value)/COUNT(DISTINCT order_id),2) AS average_order_value
FROM order_payments;

-- KPI 4 : Total Customers
SELECT COUNT(DISTINCT customer_unique_id) AS total_customers
FROM customers;

-- KPI 5 : Average Review Score
SELECT ROUND(AVG(review_score),2) AS average_review_score
FROM order_reviews;

-- Monthly Revenue Trend (Line and Clustered Column Chart)
SELECT DATE_TRUNC('month',o.order_purchase_timestamp) AS month,
ROUND(SUM(op.payment_value),2) AS revenue, COUNT(DISTINCT o.order_id) AS orders
FROM orders o
JOIN order_payments op
ON o.order_id=op.order_id
GROUP BY month
ORDER BY month;

-- Revenue by Customer State (Treemap)
SELECT c.customer_state, ROUND(SUM(op.payment_value),2) AS revenue
FROM customers c
JOIN orders o
ON c.customer_id=o.customer_id
JOIN order_payments op
ON o.order_id=op.order_id
GROUP BY c.customer_state
ORDER BY revenue DESC;

-- Revenue by Payment Method (Donut)
SELECT payment_type, ROUND(SUM(payment_value),2) AS revenue
FROM order_payments
GROUP BY payment_type
ORDER BY revenue DESC;

-- Top Product Categories by Revenue (Clustered Bar Chart)
SELECT pct.product_category_name_english, ROUND(SUM(oi.total_value),2) AS revenue
FROM order_items oi
JOIN products p
ON oi.product_id=p.product_id
JOIN product_category_name_translation pct
ON p.product_category_name=pct.product_category_name
GROUP BY pct.product_category_name_english
ORDER BY revenue DESC
LIMIT 10;