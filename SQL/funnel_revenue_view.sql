CREATE VIEW vw_funnel_revenue_intelligence AS

WITH funnel_metrics AS (

    SELECT
        COALESCE(
            pm.product_category_name,
            'UNMAPPED'
        ) AS olist_category,

        STRING_AGG(
            DISTINCT c.page_1_main_category,
            ', ' ORDER BY c.page_1_main_category
        ) AS funnel_categories,

        CASE
            WHEN pm.product_category_name IS NULL
                THEN 'Unmapped'
            ELSE 'Mapped'
        END AS mapping_status,

        COUNT(DISTINCT c.session_id)
            FILTER (WHERE c.page = 1) AS page1_sessions,

        COUNT(DISTINCT c.session_id)
            FILTER (WHERE c.page = 2) AS page2_sessions,

        COUNT(DISTINCT c.session_id)
            FILTER (WHERE c.page = 3) AS page3_sessions,

        COUNT(DISTINCT c.session_id)
            FILTER (WHERE c.page = 4) AS page4_sessions,

        COUNT(DISTINCT c.session_id)
            FILTER (WHERE c.page = 5) AS page5_sessions,

        ROUND(
            100.0 *
            COUNT(DISTINCT c.session_id)
                FILTER (WHERE c.page = 5)
            /
            NULLIF(
                COUNT(DISTINCT c.session_id)
                    FILTER (WHERE c.page = 1),
                0
            ),
            2
        ) AS completion_rate

    FROM clickstream c

    LEFT JOIN product_mapping pm
        ON LOWER(TRIM(c.page_1_main_category))
         = LOWER(TRIM(pm.page_1_main_category))

    GROUP BY
        COALESCE(pm.product_category_name, 'UNMAPPED'),
        CASE
            WHEN pm.product_category_name IS NULL
                THEN 'Unmapped'
            ELSE 'Mapped'
        END
),

olist_metrics AS (

    SELECT
        p.product_category_name,

        COUNT(DISTINCT p.product_id) AS total_products,

        COUNT(DISTINCT oi.order_id) AS total_orders,

        COUNT(*) AS items_sold,

        SUM(oi.total_value) AS total_revenue,

        ROUND(AVG(oi.price), 2) AS average_price,

        ROUND(AVG(oi.freight_value), 2) AS average_freight

    FROM products p

    INNER JOIN order_items oi
        ON p.product_id = oi.product_id

    GROUP BY
        p.product_category_name
)

SELECT

    fm.olist_category,

    fm.funnel_categories,

    fm.mapping_status,

    pct.product_category_name_english AS category_name,

    fm.page1_sessions,

    fm.page2_sessions,

    fm.page3_sessions,

    fm.page4_sessions,

    fm.page5_sessions,

    fm.completion_rate,

    COALESCE(om.total_products, 0) AS total_products,

    COALESCE(om.total_orders, 0) AS total_orders,

    COALESCE(om.items_sold, 0) AS items_sold,

    COALESCE(om.total_revenue, 0) AS total_revenue,

    COALESCE(om.average_price, 0) AS average_price,

    COALESCE(om.average_freight, 0) AS average_freight

FROM funnel_metrics fm

LEFT JOIN olist_metrics om
    ON fm.olist_category = om.product_category_name

LEFT JOIN product_category_name_translation pct
    ON om.product_category_name = pct.product_category_name;