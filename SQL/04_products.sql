-- KPI 1 : Total Products
SELECT COUNT(DISTINCT product_id) AS total_products
FROM products;

-- KPI 2 : Products Sold
SELECT COUNT(*) AS products_sold
FROM order_items;

-- KPI 3 : Average Product Price
SELECT ROUND(AVG(price),2) AS average_product_price
FROM order_items;

-- KPI 4 : Average Freight Cost
SELECT ROUND(AVG(freight_value),2) AS average_freight_cost
FROM order_items;

-- KPI 5 : Average Products per Order
SELECT ROUND(COUNT(*) * 1.0 /COUNT(DISTINCT order_id),2) AS avg_products_per_order
FROM order_items;

-- Top 10 Categories by Product Sold (Clustered Bar Chart)
SELECT pct.product_category_name_english, COUNT(*) AS products_sold
FROM order_items oi
JOIN products p
    ON oi.product_id = p.product_id
JOIN product_category_name_translation pct
    ON p.product_category_name = pct.product_category_name
GROUP BY pct.product_category_name_english
ORDER BY products_sold DESC
LIMIT 10;

-- Top 10 Categories by Average Product Price (Treemap)
SELECT pct.product_category_name_english, ROUND(AVG(oi.price),2) AS average_price
FROM order_items oi
JOIN products p
    ON oi.product_id = p.product_id
JOIN product_category_name_translation pct
    ON p.product_category_name = pct.product_category_name
GROUP BY pct.product_category_name_english
ORDER BY average_price DESC
LIMIT 10;

-- Top 10 Categories by Average Freight Cost (Clustered Bar Chart)
SELECT pct.product_category_name_english, ROUND(AVG(oi.freight_value),2) AS average_freight_cost
FROM order_items oi
JOIN products p
    ON oi.product_id = p.product_id
JOIN product_category_name_translation pct
    ON p.product_category_name = pct.product_category_name
GROUP BY pct.product_category_name_english
ORDER BY average_freight_cost DESC
LIMIT 10;