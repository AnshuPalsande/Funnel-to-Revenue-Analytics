-- KPI 1 : Total Customers
SELECT COUNT(DISTINCT customer_unique_id) AS total_customers
FROM customers;

-- KPI 2 : Repeat Customers'
SELECT COUNT(*) AS repeat_customers
FROM (SELECT
     c.customer_unique_id
    FROM customers c
    JOIN orders o
        ON c.customer_id = o.customer_id
    GROUP BY c.customer_unique_id
    HAVING COUNT(DISTINCT o.order_id) > 1
) AS repeat_customer_list;

-- KPI 3 : Repeat Customer Rate
SELECT ROUND(COUNT(*)*100.0/(SELECT COUNT(DISTINCT customer_unique_id)FROM customers),2) AS repeat_customer_rate
FROM (SELECT c.customer_unique_id
	FROM customers c
	JOIN orders o
	ON c.customer_id=o.customer_id
	GROUP BY c.customer_unique_id
	HAVING COUNT(DISTINCT o.order_id)>1)t;

-- KPI 4 : Average Review Score
SELECT ROUND(AVG(review_score),2) AS average_review_score
FROM order_reviews;

-- KPI 5 : Average CLV
SELECT ROUND(SUM(op.payment_value)/COUNT(DISTINCT c.customer_unique_id),2) AS average_clv
FROM customers c
JOIN orders o
ON c.customer_id=o.customer_id
JOIN order_payments op
ON o.order_id=op.order_id;

-- Customer Distribution Across States (Treemap)
SELECT
customer_state,
COUNT(DISTINCT customer_unique_id) AS customers
FROM customers
GROUP BY customer_state
ORDER BY customers DESC;

-- Revenue Contribution by Payment Method (Waterfall)
SELECT payment_type, ROUND(SUM(payment_value),2) AS revenue
FROM order_payments
GROUP BY payment_type
ORDER BY revenue DESC;

-- Top 5 Cities by Customers
SELECT customer_city, COUNT(DISTINCT customer_unique_id) AS customers
FROM customers
GROUP BY customer_city
ORDER BY customers DESC
LIMIT 5;

-- Repeat vs New Customers (Donut)
SELECT customer_type, COUNT(*) AS customers, ROUND(COUNT(*)*100.0/SUM(COUNT(*)) OVER (),2) AS percentage
FROM (SELECT c.customer_unique_id,
	CASE
	WHEN COUNT(DISTINCT o.order_id)>1
	THEN 'Repeat Customers'
	ELSE 'New Customers'
	END AS customer_type
	FROM customers c
	JOIN orders o
	ON c.customer_id=o.customer_id
	GROUP BY c.customer_unique_id
	)t
GROUP BY customer_type;