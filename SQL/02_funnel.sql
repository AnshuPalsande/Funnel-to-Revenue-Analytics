-- KPI 1 : Total Sessions
SELECT COUNT(DISTINCT session_id) AS total_sessions
FROM clickstream;

-- KPI 2 : Total Clicks
SELECT COUNT(*) AS total_clicks
FROM clickstream;

-- KPI 3 : Overall Funnel Completion 
SELECT 
    ROUND(COUNT(DISTINCT CASE WHEN page = 5 THEN session_id END)::numeric* 100/
    NULLIF(COUNT(DISTINCT CASE WHEN page = 1 THEN session_id END), 0),2) AS overall_funnel_completion_percent
FROM clickstream;

-- KPI 4 : Avg Pages Visited
SELECT ROUND(AVG(page))::INT AS average_pages_visited
FROM clickstream;

-- KPI 5 : Avg Click Per Session
SELECT ROUND(COUNT(*)*1.0/COUNT(DISTINCT session_id),2) AS avg_clicks_per_session
FROM clickstream;

-- Category Engagement Funnel (Funnel Chart)
SELECT page, COUNT(DISTINCT session_id) AS sessions
FROM clickstream
WHERE page BETWEEN 1 AND 5
GROUP BY page
ORDER BY page;

-- Drop off Analysis
SELECT page, COUNT(DISTINCT session_id) AS sessions,
ROUND(COUNT(DISTINCT session_id) * 100.0 /(SELECT COUNT(DISTINCT session_id) FROM clickstream WHERE page = 1),2) AS conversion_from_prev_page
FROM clickstream WHERE page BETWEEN 1 AND 5
GROUP BY page ORDER BY page;

-- Page Location Analysis (Treemap)
SELECT location, COUNT(DISTINCT session_id) AS unique_sessions
FROM clickstream
GROUP BY location
ORDER BY unique_sessions DESC;

-- Category Engagement (Clustered Bar Chart)
SELECT page_1_main_category, COUNT(DISTINCT session_id) AS sessions
FROM clickstream
GROUP BY page_1_main_category
ORDER BY sessions DESC;

-- Product Photography Preference by Category (Stacked Column Chart)
SELECT page_1_main_category AS category, model_photography, COUNT(DISTINCT session_id) AS sessions,
    ROUND(COUNT(DISTINCT session_id) * 100.0 / SUM(COUNT(DISTINCT session_id)) OVER (PARTITION BY page_1_main_category),2) AS percentage
FROM clickstream
GROUP BY page_1_main_category, model_photography
ORDER BY page_1_main_category, model_photography;

-- Customer Preference by Product Price (Donut Chart)
SELECT CASE WHEN price_2 = 'yes' THEN 'Above Average Price' ELSE 'Below Average Price' END AS price_category,
    COUNT(*) AS total_clicks, ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (),2) AS percentage
FROM clickstream
GROUP BY price_category
ORDER BY total_clicks DESC;