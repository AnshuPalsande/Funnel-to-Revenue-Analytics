-- Connect orders to customers
ALTER TABLE orders
ADD CONSTRAINT fk_orders_customers
FOREIGN KEY (customer_id)
REFERENCES customers(customer_id);

-- Connect order items to orders
ALTER TABLE order_items
ADD CONSTRAINT fk_order_items_orders
FOREIGN KEY (order_id)
REFERENCES orders(order_id);

-- Connect order items to products
ALTER TABLE order_items
ADD CONSTRAINT fk_order_items_products
FOREIGN KEY (product_id)
REFERENCES products(product_id);

-- Connect order items to sellers
ALTER TABLE order_items
ADD CONSTRAINT fk_order_items_sellers
FOREIGN KEY (seller_id)
REFERENCES sellers(seller_id);

-- Connect payments to orders
ALTER TABLE order_payments
ADD CONSTRAINT fk_order_payments_orders
FOREIGN KEY (order_id)
REFERENCES orders(order_id);

-- Connect reviews to orders
ALTER TABLE order_reviews
ADD CONSTRAINT fk_order_reviews_orders
FOREIGN KEY (order_id)
REFERENCES orders(order_id);

-- Identify product categories missing from translation table
SELECT DISTINCT p.product_category_name
FROM products p
LEFT JOIN product_category_name_translation t
ON p.product_category_name = t.product_category_name
WHERE t.product_category_name IS NULL;

-- Insert missing categories required for foreign key creation
INSERT INTO product_category_name_translation (product_category_name, product_category_name_english)
VALUES
('pc_gamer', 'PC Gamer'),
('portateis_cozinha_e_preparadores_de_alimentos',
 'Portable Kitchen and Food Preparation Appliances'),
('unknown', 'Unknown');

-- Connect products to category translation table
ALTER TABLE products
ADD CONSTRAINT fk_products_category
FOREIGN KEY (product_category_name)
REFERENCES product_category_name_translation(product_category_name);

-- Connect clickstream-to-Olist category mapping to translation table
ALTER TABLE product_mapping
ADD CONSTRAINT fk_product_mapping_category
FOREIGN KEY (product_category_name)
REFERENCES product_category_name_translation(product_category_name);

-- clickstream is linked analytically through product_mapping, not via foreign keys
-- geolocation is used as a lookup table and does not require foreign keys