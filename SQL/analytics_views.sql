-- Revenue and order performance by product
CREATE VIEW vw_product_revenue AS
SELECT oi.product_id, p.product_category_name, SUM(oi.total_value) AS revenue, COUNT(DISTINCT oi.order_id) AS total_orders
FROM order_items oi
JOIN products p
ON oi.product_id = p.product_id
GROUP BY oi.product_id, p.product_category_name;

SELECT * FROM vw_product_revenue;

-- Revenue performance by product category
CREATE VIEW vw_category_revenue AS
SELECT p.product_category_name, SUM(oi.total_value) AS revenue, COUNT(DISTINCT oi.order_id) AS total_orders
FROM products p
JOIN order_items oi
ON p.product_id = oi.product_id
GROUP BY p.product_category_name;

SELECT * FROM vw_category_revenue;

-- Customer purchasing and revenue behavior
CREATE VIEW vw_customer_revenue AS
SELECT c.customer_id, c.customer_state, COUNT(DISTINCT o.order_id) AS total_orders, SUM(oi.total_value) AS revenue
FROM customers c
JOIN orders o
ON c.customer_id = o.customer_id
JOIN order_items oi
ON o.order_id = oi.order_id
GROUP BY c.customer_id, c.customer_state;

SELECT * FROM vw_customer_revenue;

-- Monthly revenue trend
CREATE VIEW vw_monthly_revenue AS
SELECT DATE_TRUNC('month', o.order_purchase_timestamp) AS month, SUM(oi.total_value) AS revenue, COUNT(DISTINCT o.order_id) AS orders
FROM orders o
JOIN order_items oi
ON o.order_id = oi.order_id
GROUP BY month;

SELECT * FROM vw_monthly_revenue;

-- Revenue contribution by customer state
CREATE VIEW vw_state_revenue AS
SELECT c.customer_state, SUM(oi.total_value) AS revenue, COUNT(DISTINCT o.order_id) AS orders
FROM customers c
JOIN orders o
ON c.customer_id = o.customer_id
JOIN order_items oi
ON o.order_id = oi.order_id
GROUP BY c.customer_state;

SELECT * FROM vw_state_revenue;

-- Seller revenue performance
CREATE VIEW vw_seller_performance AS
SELECT s.seller_id, s.seller_state, SUM(oi.total_value) AS revenue, COUNT(DISTINCT oi.order_id) AS orders
FROM sellers s
JOIN order_items oi
ON s.seller_id = oi.seller_id
GROUP BY s.seller_id, s.seller_state;

SELECT * FROM vw_seller_performance;

-- Delivery efficiency metrics
CREATE VIEW vw_delivery_performance AS
SELECT order_status, ROUND(AVG(delivery_days),2) AS avg_delivery_days, ROUND(AVG(delivery_delay),2) AS avg_delivery_delay, COUNT(*) AS orders
FROM orders
GROUP BY order_status;

SELECT * FROM vw_delivery_performance;

-- Customer satisfaction metrics
CREATE VIEW vw_review_analysis AS
SELECT review_score, COUNT(*) AS review_count, ROUND(AVG(response_time_hours),2) AS avg_response_time
FROM order_reviews
GROUP BY review_score;

SELECT * FROM vw_review_analysis;

-- Payment behavior analysis
CREATE VIEW vw_payment_analysis AS
SELECT payment_type, COUNT(*) AS transactions, SUM(payment_value) AS total_payment_value, ROUND(AVG(payment_installments),2) AS avg_installments
FROM order_payments
GROUP BY payment_type;

SELECT * FROM vw_payment_analysis;

-- Revenue attributed to clickstream categories
CREATE VIEW vw_funnel_revenue AS
SELECT pm.page_1_main_category, SUM(oi.total_value) AS revenue, COUNT(DISTINCT oi.order_id) AS orders
FROM product_mapping pm
JOIN products p
ON pm.product_category_name = p.product_category_name
JOIN order_items oi
ON p.product_id = oi.product_id
GROUP BY pm.page_1_main_category;

SELECT * FROM vw_funnel_revenue;

-- Clickstream engagement metrics
CREATE VIEW vw_funnel_engagement AS
SELECT page_1_main_category, COUNT(*) AS clicks, COUNT(DISTINCT session_id) AS sessions
FROM clickstream
GROUP BY page_1_main_category;

SELECT * FROM vw_funnel_engagement;

-- Funnel conversion metrics connecting clickstream engagement to revenue-generating orders
CREATE VIEW vw_funnel_conversion AS
SELECT c.page_1_main_category, COUNT(DISTINCT c.session_id) AS sessions, COUNT(DISTINCT oi.order_id) AS orders,
    ROUND(COUNT(DISTINCT oi.order_id)::NUMERIC / NULLIF(COUNT(DISTINCT c.session_id), 0),6) AS conversion_ratio
FROM clickstream c
LEFT JOIN product_mapping pm
    ON c.page_1_main_category = pm.page_1_main_category
LEFT JOIN products p
    ON pm.product_category_name = p.product_category_name
LEFT JOIN order_items oi
    ON p.product_id = oi.product_id
GROUP BY c.page_1_main_category;

SELECT * FROM vw_funnel_conversion;

-- Executive dashboard KPIs
CREATE VIEW vw_executive_kpis AS
SELECT
    (SELECT SUM(total_value) FROM order_items) AS total_revenue,
    (SELECT COUNT(*) FROM orders) AS total_orders,
    (SELECT COUNT(*) FROM customers) AS total_customers,
    (SELECT ROUND(AVG(review_score),2) FROM order_reviews) AS avg_review_score,
    (SELECT ROUND(AVG(delivery_days),2) FROM orders) AS avg_delivery_days,
    (SELECT ROUND(SUM(total_value) / NULLIF(COUNT(DISTINCT order_id),0), 2) FROM order_items) AS avg_order_value;

SELECT * FROM vw_executive_kpis;